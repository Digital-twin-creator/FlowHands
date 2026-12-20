"""web_core: browser automation for AI agents with the same step language as gui_core (desktop).

Uses the installed Google Chrome (channel="chrome") with a dedicated persistent profile
(browser_profile/), so a site the user logged into once stays logged in. Claude never types passwords:
logins are done by the user in the opened window (see the `wait_for_user` step).

Locating, in order:  aria ref / css  ->  role+name, label, placeholder, text, title, alt (all frames)
                     ->  pixel cache  ->  vision (Claude Haiku via `claude -p`, same as desktop).
"""
from __future__ import annotations

import io
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import gui_core as g
from gui_core import GuiError, now_ms

import os as _os

PROFILE_DIR = Path(g.env("PROFILE") or (g.BASE / "browser_profile"))
# Chrome cannot open one profile twice. The first user (Claude's MCP server, Codex's, or the CLI) starts
# Chrome with a DevTools port on 127.0.0.1; later users attach to that same Chrome instead of launching.
CDP_PORT = int(g.env("CDP_PORT") or g.CFG.get("web_cdp_port", 9333))
SNAPSHOT_MAX = 8000

_KEYS = {"ctrl": "Control", "control": "Control", "alt": "Alt", "shift": "Shift", "win": "Meta", "meta": "Meta",
         "cmd": "Meta", "enter": "Enter", "return": "Enter", "esc": "Escape", "escape": "Escape", "tab": "Tab",
         "space": "Space", "backspace": "Backspace", "delete": "Delete", "del": "Delete", "up": "ArrowUp",
         "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight", "home": "Home", "end": "End",
         "pageup": "PageUp", "pagedown": "PageDown", "insert": "Insert"}

CLICK_ROLES = ("button", "link", "menuitem", "tab", "checkbox", "radio", "option", "switch", "treeitem")
TYPE_ROLES = ("textbox", "searchbox", "combobox", "spinbutton")


def _pw_key(combo: str) -> str:
    parts = []
    for k in combo.split("+"):
        k = k.strip()
        lk = k.lower()
        if lk in _KEYS:
            parts.append(_KEYS[lk])
        elif re.fullmatch(r"f\d{1,2}", lk):
            parts.append(lk.upper())
        else:
            parts.append(k if len(k) == 1 else k.capitalize())
    return "+".join(parts)


class Browser:
    """One Chrome window with a persistent profile, reused across calls (keep one per process/thread)."""

    def __init__(self):
        self.pw = None
        self.ctx = None
        self.page = None
        self._closed = True
        self.attached = False   # True = using a Chrome that another process started

    # ---------------------------------------------------------------- lifecycle
    def ensure(self):
        if self.ctx is not None and not self._closed:
            try:
                if self.page is None or self.page.is_closed():
                    pages = [p for p in self.ctx.pages if not p.is_closed()]
                    self.page = pages[-1] if pages else self.ctx.new_page()
                return self.page
            except Exception:
                self._closed = True
        from playwright.sync_api import sync_playwright
        if self.pw is None:
            self.pw = sync_playwright().start()
        try:
            browser = self.pw.chromium.connect_over_cdp(f"http://127.0.0.1:{CDP_PORT}", timeout=2000)
            self.ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            self.attached = True
        except Exception:
            PROFILE_DIR.mkdir(parents=True, exist_ok=True)
            try:
                headless = bool(g.CFG.get("web_headless", False))
                # Headless has no window to size the page by, so give it a real viewport (vision needs pixels).
                vw, vh = g.CFG.get("web_viewport") or (1366, 900)
                size = {"no_viewport": True} if not headless else {"viewport": {"width": vw, "height": vh}}
                self.ctx = self.pw.chromium.launch_persistent_context(
                    str(PROFILE_DIR), channel="chrome", headless=headless, accept_downloads=True, **size,
                    args=["--start-maximized", f"--remote-debugging-port={CDP_PORT}",
                          "--remote-debugging-address=127.0.0.1"])
            except Exception as e:
                if "closed" in str(e).lower() or "lock" in str(e).lower():
                    raise GuiError("profile_in_use", "the automation Chrome profile is already open in a Chrome "
                                   "without the shared port (started by an older ai-hands / win_gui). Close that Chrome "
                                   "window, or restart the app that opened it, then retry.",
                                   detail=str(e).splitlines()[0][:300]) from None
                raise
            self.attached = False
        self._closed = False
        self.ctx.on("close", lambda *_: setattr(self, "_closed", True))
        self.ctx.on("page", lambda p: setattr(self, "page", p))
        pages = self.ctx.pages
        self.page = pages[-1] if pages else self.ctx.new_page()
        return self.page

    def close(self):
        """Owner: closes Chrome. Attached: only disconnects (the owner's Chrome stays open)."""
        try:
            if self.ctx is not None and not self.attached:
                self.ctx.close()
        finally:
            self.ctx, self._closed = None, True
            if self.pw is not None:
                self.pw.stop()
                self.pw = None

    # ---------------------------------------------------------------- locate
    def _scopes(self, page):
        yield page
        for f in page.frames:
            if f != page.main_frame:
                yield f

    def _candidates(self, scope, text, role, purpose):
        if role:
            yield scope.get_by_role(role, name=text) if text else scope.get_by_role(role)
            return
        if not text:
            return
        if purpose == "type":
            for r in TYPE_ROLES:
                yield scope.get_by_role(r, name=text)
            yield scope.get_by_label(text)
            yield scope.get_by_placeholder(text)
            return
        for r in CLICK_ROLES:
            yield scope.get_by_role(r, name=text, exact=True)
        for r in ("button", "link", "menuitem", "tab"):
            yield scope.get_by_role(r, name=text)
        yield scope.get_by_label(text)
        yield scope.get_by_text(text, exact=True)
        yield scope.get_by_text(text)
        yield scope.get_by_title(text)
        yield scope.get_by_alt_text(text)

    def find(self, text=None, role=None, ref=None, css=None, nth=0, purpose="click", timeout=5.0):
        """Return a visible Locator or raise element_not_found (waits up to `timeout` s)."""
        page = self.ensure()
        deadline = time.perf_counter() + timeout
        while True:
            if ref:
                loc = page.locator(f"aria-ref={ref}")
                if loc.count():
                    return loc.first
            elif css:
                loc = page.locator(css).filter(visible=True)
                if loc.count() > nth:
                    return loc.nth(nth)
            else:
                for scope in self._scopes(page):
                    for loc in self._candidates(scope, text, role, purpose):
                        try:
                            v = loc.filter(visible=True)
                            if v.count() > nth:
                                return v.nth(nth)
                        except Exception:
                            continue
            if time.perf_counter() >= deadline:
                raise GuiError("element_not_found", f"no visible element matches text={text!r} role={role} "
                               f"ref={ref} css={css}")
            time.sleep(0.1)

    # ---------------------------------------------------------------- vision fallback
    def _shot(self):
        from PIL import Image
        page = self.ensure()
        img = Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB")
        vw, vh = page.evaluate("[window.innerWidth, window.innerHeight]")
        return img, img.width / max(1, vw), (vw, vh)

    def _ckey(self, text, role):
        u = urlparse(self.ensure().url)
        return f"web|{u.netloc}{u.path}|{g.norm(text)}|{role or ''}|px"

    def vision_click(self, text, role=None, button="left", double=False, use_cache=True, dry_run=False):
        page = self.ensure()
        img, scale, vp = self._shot()
        ckey = self._ckey(text, role)
        if use_cache:
            hit = g.cache_get(ckey)
            if hit and hit.get("vp") == list(vp):
                px, py = int(hit["css"][0] * scale), int(hit["css"][1] * scale)
                if g._hamming(g._ahash(img, px, py, int(12 * scale)), hit["hash"]) <= 8:
                    if not dry_run:
                        page.mouse.click(hit["css"][0], hit["css"][1], button=button, click_count=2 if double else 1)
                    return {"layer": "cache", "point": hit["css"], "source": "vlm"}
        x, y, meta = g.vlm_point(img, text, "a web page in a browser")
        cx, cy = x / scale, y / scale
        g.cache_put(ckey, {"layer": "vlm", "css": [cx, cy], "vp": list(vp),
                           "hash": g._ahash(img, int(x), int(y), int(12 * scale))})
        if not dry_run:
            page.mouse.click(cx, cy, button=button, click_count=2 if double else 1)
        return {"layer": "vlm", "point": [round(cx), round(cy)], "vlm": meta}

    # ---------------------------------------------------------------- read
    def snapshot(self, max_chars: int = SNAPSHOT_MAX) -> str:
        page = self.ensure()
        try:
            s = page.locator("body").aria_snapshot(mode="ai")
        except Exception:
            s = page.locator("body").aria_snapshot()
        return s if len(s) <= max_chars else s[:max_chars] + f"\n… (truncated, {len(s)} chars)"

    def dump(self, url: str | None = None, max_chars: int = SNAPSHOT_MAX) -> dict:
        t0 = time.perf_counter()
        page = self.ensure()
        if url:
            page.goto(url, wait_until="domcontentloaded")
        return {"ok": True, "url": page.url, "title": page.title(), "snapshot": self.snapshot(max_chars),
                "ms": now_ms(t0)}

    # ---------------------------------------------------------------- expect
    def check(self, cond: dict) -> tuple[bool, str]:
        page = self.ensure()
        if "url_contains" in cond:
            return cond["url_contains"] in page.url, f"url contains {cond['url_contains']!r} (now {page.url})"
        if "title_contains" in cond:
            t = page.title()
            return cond["title_contains"] in t, f"title contains {cond['title_contains']!r} (now {t!r})"
        if "text" in cond or "no_text" in cond:
            key = "text" if "text" in cond else "no_text"
            n = sum(s.get_by_text(cond[key]).filter(visible=True).count() for s in self._scopes(page))
            return (n > 0) if key == "text" else (n == 0), f"{key} {cond[key]!r}"
        if "element" in cond or "no_element" in cond:
            key = "element" if "element" in cond else "no_element"
            try:
                self.find(cond[key], cond.get("role"), timeout=0)
                present = True
            except GuiError:
                present = False
            return present if key == "element" else not present, f"{key} {cond[key]!r}"
        if "value" in cond:
            loc = self.find(cond.get("of"), cond.get("role"), purpose="type", timeout=0)
            v = loc.input_value()
            ok = (cond["value"] in v) if cond.get("contains", True) else v == cond["value"]
            return ok, f"value of {cond.get('of')!r} has {cond['value']!r} (now {v[:60]!r})"
        raise GuiError("bad_expect", f"unknown web expect condition: {cond}")

    def wait_until(self, cond: dict, timeout: float = 5.0, interval: float = 0.1) -> dict:
        t0 = time.perf_counter()
        desc = ""
        while True:
            try:
                ok, desc = self.check(cond)
            except GuiError as e:
                ok, desc = False, str(e)
            if ok:
                return {"ok": True, "expect": desc, "ms": now_ms(t0)}
            if time.perf_counter() - t0 >= timeout:
                raise GuiError("expect_failed", f"timed out after {timeout}s waiting for: {desc}")
            time.sleep(interval)

    # ---------------------------------------------------------------- steps
    def step(self, st: dict, dry_run=False, use_cache=True) -> dict:
        page = self.ensure()
        to = float(st.get("timeout", 5))
        if "goto" in st:
            if not dry_run:
                url = st["goto"]
            if "://" not in url and not url.startswith(("about:", "data:")):
                # A relative file path (e.g. "tests/web_test.html") is resolved from the ai-hands folder
                p = Path(url) if Path(url).is_absolute() else g.BASE / url
                if p.exists():
                    url = p.resolve().as_uri()
            page.goto(url, wait_until=st.get("wait_until", "domcontentloaded"))
            return {"ok": True, "action": "goto", "url": page.url}
        if "click" in st:
            text, role, via = st.get("click"), st.get("role"), st.get("via", "auto")
            button = st.get("button", "left")
            double = bool(st.get("double"))
            # A pixel-cache entry exists only for targets the DOM could not provide before: try it first.
            if via == "auto" and use_cache and text and not (st.get("ref") or st.get("css")):
                hit = g.cache_get(self._ckey(text, role))
                if hit:
                    img, scale, vp = self._shot()
                    if hit.get("vp") == list(vp):
                        px, py = int(hit["css"][0] * scale), int(hit["css"][1] * scale)
                        if g._hamming(g._ahash(img, px, py, int(12 * scale)), hit["hash"]) <= 8:
                            if not dry_run:
                                page.mouse.click(hit["css"][0], hit["css"][1], button=button,
                                                 click_count=2 if double else 1)
                            return {"ok": True, "action": "click", "target": text, "layer": "cache",
                                    "point": [round(v) for v in hit["css"]], "source": "vlm"}
            if via != "vlm":
                try:
                    loc = self.find(text, role, st.get("ref"), st.get("css"), st.get("nth", 0),
                                    timeout=to if via == "dom" else min(to, 2.0))
                    if not dry_run:
                        if double:
                            loc.dblclick(timeout=to * 1000)
                        else:
                            loc.click(button=button, timeout=to * 1000)
                    return {"ok": True, "action": "click", "layer": "dom", "target": text,
                            "how": "dry_run" if dry_run else "click"}
                except GuiError:
                    if via == "dom" or not text or st.get("ref") or st.get("css"):
                        raise
            r = self.vision_click(text, role, button, double, use_cache, dry_run)
            return {"ok": True, "action": "click", "target": text, **r}
        if "type" in st:
            loc = self.find(st.get("into"), st.get("role"), st.get("ref"), st.get("css"), st.get("nth", 0),
                            purpose="type", timeout=to) if (st.get("into") or st.get("ref") or st.get("css")) \
                else None
            if loc is not None and loc.evaluate(
                    "e => (e.type||'').toLowerCase()==='password' || (e.autocomplete||'').includes('password')"):
                raise GuiError("password_field", "refusing to type into a password field; the user must enter it")
            text = st["type"]
            if not dry_run:
                if loc is None:
                    page.keyboard.insert_text(text)
                elif st.get("replace", True):
                    loc.fill(text, timeout=to * 1000)
                else:
                    loc.press_sequentially(text)
                if st.get("enter"):
                    (loc.press("Enter") if loc is not None else page.keyboard.press("Enter"))
            return {"ok": True, "action": "type", "chars": len(text), "enter": bool(st.get("enter"))}
        if "key" in st:
            if not dry_run:
                for combo in st["key"].split():
                    page.keyboard.press(_pw_key(combo))
            return {"ok": True, "action": "key", "keys": st["key"]}
        if "select" in st:
            loc = self.find(st.get("into"), st.get("role") or "combobox", st.get("ref"), st.get("css"), timeout=to)
            if not dry_run:
                loc.select_option(label=st["select"])
            return {"ok": True, "action": "select", "value": st["select"]}
        if "check" in st or "uncheck" in st:
            key = "check" if "check" in st else "uncheck"
            loc = self.find(st[key], st.get("role"), st.get("ref"), st.get("css"), timeout=to)
            if not dry_run:
                loc.set_checked(key == "check")
            return {"ok": True, "action": key}
        if "hover" in st:
            loc = self.find(st["hover"], st.get("role"), st.get("ref"), st.get("css"), timeout=to)
            if not dry_run:
                loc.hover()
            return {"ok": True, "action": "hover"}
        if "scroll" in st:
            v = st["scroll"]
            if v in ("down", "up"):
                page.mouse.wheel(0, (1 if v == "down" else -1) * int(st.get("amount", 800)))
            else:
                self.find(v, st.get("role"), timeout=to).scroll_into_view_if_needed()
            return {"ok": True, "action": "scroll"}
        if "read" in st:
            if st["read"] or st.get("role") or st.get("css") or st.get("ref"):
                loc = self.find(st["read"], st.get("role"), st.get("ref"), st.get("css"), timeout=to)
            else:
                loc = page.locator("main").first if page.locator("main").count() else page.locator("body")
            text = loc.inner_text()
            n = int(st.get("max_chars", 3000))
            return {"ok": True, "action": "read", "text": text[:n], "truncated": len(text) > n}
        if "tab" in st:
            if st["tab"] == "new":
                self.page = self.ctx.new_page()
            else:
                self.page = self.ctx.pages[int(st["tab"])]
                self.page.bring_to_front()
            return {"ok": True, "action": "tab", "url": self.page.url}
        if "back" in st:
            page.go_back()
            return {"ok": True, "action": "back", "url": page.url}
        if "reload" in st:
            page.reload()
            return {"ok": True, "action": "reload"}
        if "wait" in st:
            time.sleep(float(st["wait"]))
            return {"ok": True, "action": "wait"}
        if "wait_for" in st:
            r = self.wait_until(st["wait_for"], to)
            r["action"] = "wait_for"
            return r
        if "wait_for_user" in st:
            # The user does something by hand in the browser (e.g. logs in); we only wait for the result.
            page.bring_to_front()
            r = self.wait_until(st["until"], float(st.get("timeout", 300)), interval=0.5)
            r.update(action="wait_for_user", message=st["wait_for_user"])
            return r
        if "expect" in st:
            return {"ok": True, "action": "expect"}
        raise GuiError("bad_step", f"unknown web step: {st}")

    def run(self, steps: list[dict], dry_run=False, use_cache=True, stop_on_error=True) -> dict:
        t0 = time.perf_counter()
        report = []
        for i, st in enumerate(steps):
            ts = time.perf_counter()
            try:
                r = self.step(st, dry_run, use_cache)
                if "expect" in st and not dry_run:
                    r["expect"] = self.wait_until(st["expect"], float(st.get("timeout", 5)))
                r.update(step=i, step_ms=now_ms(ts))
                report.append(r)
                g.log_action({k: v for k, v in r.items() if k not in ("ok", "text")} | {"web": True})
            except Exception as e:
                err = e.to_dict() if isinstance(e, GuiError) else {"ok": False, "error": type(e).__name__,
                                                                    "message": str(e).split("\n")[0][:300]}
                err.update(step=i, step_def=st, step_ms=now_ms(ts))
                report.append(err)
                if st.get("optional"):
                    err["optional"] = True
                    continue
                if stop_on_error:
                    ctx: dict[str, Any]
                    try:
                        page = self.ensure()
                        ctx = {"url": page.url, "title": page.title(), "snapshot": self.snapshot(6000)}
                    except Exception as e2:
                        ctx = {"error": str(e2)}
                    res = {"ok": False, "failed_step": i, "steps": report, "context": ctx,
                           "total_ms": now_ms(t0)}
                    g.log_run("web", steps, res)
                    return res
        res = {"ok": all(r.get("ok") or r.get("optional") for r in report), "steps": report,
               "total_ms": now_ms(t0)}
        g.log_run("web", steps, res)
        return res


WEB_STEP_HELP = """Web steps (same style as desktop steps):
  {"goto": "https://example.com"}
  {"click": "ログイン", "role": "button"}   {"click": null, "ref": "e12"}   {"click": null, "css": "#submit"}
     via: auto (dom -> cache -> vision) | dom | vlm ;  "double": true, "button": "right", "nth": 1
  {"type": "検索語", "into": "検索", "enter": true}   (no "into" = insert at the focused field)
  {"select": "東京", "into": "都道府県"}   {"check": "同意する"}   {"uncheck": "..."}   {"hover": "メニュー"}
  {"key": "ctrl+a"}   {"key": "tab tab enter"}   {"scroll": "down"}   {"scroll": "<element text>"}
  {"read": null} (main text)   {"read": "結果", "role": "region"}   -> returns "text"
  {"tab": "new"} {"tab": 0} {"back": true} {"reload": true} {"wait": 0.5}
  {"wait_for": {"text": "完了"}, "timeout": 10}
  {"wait_for_user": "ブラウザでログインしてください", "until": {"url_contains": "/home"}, "timeout": 300}
  expect: {"url_contains"} {"title_contains"} {"text"} {"no_text"} {"element", "role"} {"no_element"}
          {"value": "...", "of": "<field>"}
"""
