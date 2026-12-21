"""FlowHands CLI - one shell command per call, JSON out. Same engine as the MCP server.

  python flowhands.py windows
  python flowhands.py dump  -w "メモ帳" [--compact] [--max 300] [--all]
  python flowhands.py find  "保存" -w "メモ帳" [--role Button]
  python flowhands.py click "保存" -w "メモ帳" [--role Button] [--via auto|uia|ocr|vlm|mouse] [--double] [--right]
  python flowhands.py type  "こんにちは" -w "メモ帳" [--into "検索"] [--enter] [--append]
  python flowhands.py key   "ctrl+s" [-w "メモ帳"]
  python flowhands.py wait  '{"window":"名前を付けて保存"}' [--timeout 5]
  python flowhands.py run   steps.json | - (stdin) | '[{...}]'   ← use this for multi-step work
  python flowhands.py ocr   -w "電卓" [--passes 3]
  python flowhands.py shot  -w "電卓" -o out.jpg
  python flowhands.py launch notepad.exe [--wait-window "メモ帳"]
  python flowhands.py vision [on|off]        (screen images to an outside AI; on by default)
Global: --dry-run (resolve only, no action)  --no-cache  --ascii (escape non-ASCII in JSON)
Exit code 0 = ok, 1 = failed (JSON has "error" and, for run, "context" with the current UI).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

T_START = time.perf_counter()


def out(obj: dict, ascii_: bool) -> None:
    obj = {k: v for k, v in obj.items() if k != "jpeg"}
    s = json.dumps(obj, ensure_ascii=ascii_, indent=None, separators=(",", ":"))
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(s)


def _load_steps(g, src: str) -> list:
    if src == "-":
        text = sys.stdin.read()
    elif src.lstrip().startswith("["):
        text = src
    else:
        with open(src, encoding="utf-8-sig") as f:
            text = f.read()
    try:
        steps = json.loads(text)
    except json.JSONDecodeError as e:
        raise g.GuiError("bad_json", f"steps are not valid JSON ({e}). Windows PowerShell 5.1 strips "
                         "double quotes from inline arguments and pipes stdin as ASCII: write the steps "
                         "to a UTF-8 .json file and pass its path (or use the MCP tools).")
    if isinstance(steps, dict) and "steps" in steps:   # a saved flow file
        steps = steps["steps"]
    return steps


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)  # global flags accepted before OR after the command
    common.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)
    common.add_argument("--no-cache", action="store_true", default=argparse.SUPPRESS)
    common.add_argument("--ascii", action="store_true", default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(prog="flowhands", description=__doc__, parents=[common],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser
    sub.add_parser = lambda *a, **k: _add(*a, parents=[common], **k)  # type: ignore[method-assign]

    def w(p):
        p.add_argument("-w", "--window", help="title substring | re:<regex> | exe:name.exe | pid:N (default: foreground)")
        return p

    w(sub.add_parser("windows"))
    p = w(sub.add_parser("dump")); p.add_argument("--max", type=int, default=300)
    p.add_argument("--depth", type=int); p.add_argument("--all", action="store_true")
    p.add_argument("--compact", action="store_true", help="one line per element (fewer tokens)")
    for name in ("find", "click"):
        p = w(sub.add_parser(name)); p.add_argument("target", nargs="?")
        p.add_argument("--role"); p.add_argument("--aid"); p.add_argument("--path")
        p.add_argument("--nth", type=int, default=0)
        if name == "click":
            p.add_argument("--via", default="auto", choices=["auto", "uia", "ocr", "vlm", "mouse"])
            p.add_argument("--double", action="store_true"); p.add_argument("--right", action="store_true")
    p = w(sub.add_parser("type")); p.add_argument("text")
    p.add_argument("--into"); p.add_argument("--role"); p.add_argument("--aid"); p.add_argument("--path")
    p.add_argument("--enter", action="store_true"); p.add_argument("--append", action="store_true")
    p.add_argument("--method", default="auto", choices=["auto", "value", "paste", "keys"])
    p = w(sub.add_parser("key")); p.add_argument("keys")
    p = w(sub.add_parser("wait")); p.add_argument("cond"); p.add_argument("--timeout", type=float, default=5)
    p = w(sub.add_parser("run")); p.add_argument("steps", help="file path, '-' for stdin, or inline JSON")
    p.add_argument("--continue", dest="cont", action="store_true", help="do not stop at first failure")
    p = w(sub.add_parser("ocr")); p.add_argument("--passes", type=int, default=4)
    p = w(sub.add_parser("shot")); p.add_argument("-o", "--output", default="shot.jpg")
    p.add_argument("--max-side", type=int, default=1280)
    p = sub.add_parser("launch"); p.add_argument("command"); p.add_argument("--wait-window")
    p.add_argument("--timeout", type=float, default=10)
    sub.add_parser("steps-help")
    p = sub.add_parser("web-dump"); p.add_argument("url", nargs="?"); p.add_argument("--max-chars", type=int, default=8000)
    p = sub.add_parser("web-run"); p.add_argument("steps", help="UTF-8 .json file path (or inline JSON from bash)")
    p.add_argument("--continue", dest="cont", action="store_true")
    p.add_argument("--keep-open", action="store_true", help="leave Chrome open until Enter is pressed")
    p = sub.add_parser("vision", help="turn screen images to an outside AI (layer 4) on/off"); p.add_argument("state", nargs="?", choices=["on", "off"])
    p = sub.add_parser("eval-mode", help="turn page JavaScript (web step eval) on/off"); p.add_argument("state", nargs="?", choices=["on", "off"])
    sub.add_parser("doctor", help="self check: what works, what to fix")
    sub.add_parser("flow-list")
    p = sub.add_parser("flow-run"); p.add_argument("name")
    p.add_argument("--param", action="append", default=[], help="key=value (repeatable)")
    p = sub.add_parser("flow-save"); p.add_argument("name"); p.add_argument("--kind", required=True, choices=["web", "desktop"])
    p.add_argument("--file", required=True, help="steps JSON file"); p.add_argument("--desc", default="")
    p.add_argument("--param", action="append", default=[], help="key=default (repeatable)")
    a = ap.parse_args(argv)
    a.dry_run = getattr(a, "dry_run", False)
    a.no_cache = getattr(a, "no_cache", False)
    a.ascii = getattr(a, "ascii", False) or any(os.environ.get(p + "ASCII") for p in ("FLOWHANDS_", "AI_HANDS_", "WIN_GUI_"))

    if a.cmd == "doctor":       # before importing gui_core: it must work even when libraries are missing
        import doctor
        return doctor.main(a.ascii)
    import gui_core as g  # imported after arg parsing so --help is instant
    import_ms = int((time.perf_counter() - T_START) * 1000)
    cache = not a.no_cache
    try:
        if a.cmd == "windows":
            r = {"ok": True, "windows": g.list_windows()}
        elif a.cmd == "dump":
            r = g.dump(a.window, a.max, a.depth, a.all)
            if a.compact:
                r["items"] = g.compact(r["items"])
        elif a.cmd == "find":
            win = g.find_window(a.window)
            c, path, score = g.find_element(win, a.target, a.role, a.aid, a.path, a.nth, cache)
            r = {"ok": True, "element": g.element_info(c, path), "score": score}
        elif a.cmd == "click":
            r = g.click(a.target, a.window, a.role, a.aid, a.path, a.nth, a.via,
                        "right" if a.right else "left", a.double, a.dry_run, cache)
        elif a.cmd == "type":
            r = g.type_text(a.text, a.window, a.into, a.role, a.aid, a.path, a.enter,
                            not a.append, a.method, a.dry_run)
        elif a.cmd == "key":
            r = g.press(a.keys, a.window, a.dry_run)
        elif a.cmd == "wait":
            r = g.wait_until(json.loads(a.cond), a.window, a.timeout)
        elif a.cmd == "run":
            r = g.run(_load_steps(g, a.steps), a.window, a.dry_run, cache, not a.cont)
        elif a.cmd == "ocr":
            r = g.ocr(a.window, a.passes)
        elif a.cmd == "shot":
            r = g.screenshot(a.window, a.max_side, a.output)
        elif a.cmd == "launch":
            r = g.launch(a.command, a.wait_window, a.timeout)
        elif a.cmd == "steps-help":
            import web_core
            print(g.STEP_HELP + "\n" + web_core.WEB_STEP_HELP)
            return 0
        elif a.cmd == "web-dump":
            import web_core
            b = web_core.Browser()
            try:
                r = b.dump(a.url, a.max_chars)
            finally:
                b.close()
        elif a.cmd == "web-run":
            import web_core
            steps = _load_steps(g, a.steps)
            b = web_core.Browser()
            try:
                r = b.run(steps, a.dry_run, cache, not a.cont)
                if a.keep_open:
                    out(r, a.ascii)
                    input("Enter to close the browser...")
            finally:
                b.close()
        elif a.cmd == "vision":
            cfg = json.loads(g.CONFIG_FILE.read_text(encoding="utf-8")) if g.CONFIG_FILE.exists() else {}
            if a.state:
                cfg["vision"] = a.state == "on"
                g.CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            r = {"ok": True, "vision": bool(cfg.get("vision", True)),
                 "means": "screen crops may be sent to Claude (claude -p) or Gemini to find elements"
                 if cfg.get("vision", True) else "no screen image leaves this PC"}
        elif a.cmd == "eval-mode":
            cfg = json.loads(g.CONFIG_FILE.read_text(encoding="utf-8")) if g.CONFIG_FILE.exists() else {}
            if a.state:
                cfg["web_allow_eval"] = a.state == "on"
                g.CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            r = {"ok": True, "web_allow_eval": bool(cfg.get("web_allow_eval"))}
        elif a.cmd == "flow-list":
            import flows
            r = flows.list_flows()
        elif a.cmd == "flow-run":
            import flows
            r = flows.run_flow(a.name, dict(kv.split("=", 1) for kv in a.param), dry_run=a.dry_run)
        elif a.cmd == "flow-save":
            import flows
            r = flows.save_flow(a.name, a.kind, _load_steps(g, a.file), a.desc,
                                dict(kv.split("=", 1) for kv in a.param))
        else:
            raise SystemExit(2)
    except g.GuiError as e:
        r = e.to_dict()
    except g.pyautogui.FailSafeException:
        r = {"ok": False, "error": "failsafe", "message": "aborted: mouse moved to a screen corner"}
    r["startup_ms"] = import_ms
    out(r, a.ascii)
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
