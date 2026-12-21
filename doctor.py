"""FlowHands self check: `python flowhands.py doctor` (also run at the end of install.ps1).

Checks each part on its own and says in plain words what to fix. Exit code 0 = everything needed works.
"""
from __future__ import annotations

import ctypes
import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def _ja() -> bool:
    try:
        return (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x11
    except Exception:
        return False


JA = _ja()


def t(ja: str, en: str) -> str:
    return ja if JA else en


def chrome_path() -> str | None:
    for root in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if root:
            p = Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if p.exists():
                return str(p)
    return None


def checks() -> list[dict]:
    res = []

    def add(name, ok, need, msg, fix=""):
        res.append({"check": name, "ok": bool(ok), "required": need, "detail": msg, "fix": fix})

    v = sys.version_info
    add("python", v >= (3, 10), True, f"Python {v.major}.{v.minor}.{v.micro}",
        t("Python 3.11 以上を入れてから install.cmd をもう一度実行", "install Python 3.11+, then run install.cmd again"))
    for mod, need, label in (("uiautomation", True, "Windows UI Automation"), ("pyautogui", True, "mouse/keyboard"),
                             ("mss", True, "screen capture"), ("PIL", True, "Pillow"), ("mcp", True, "MCP server"),
                             ("playwright", True, "browser control"),
                             ("winrt.windows.media.ocr", False, "Windows OCR (optional layer)")):
        try:
            importlib.import_module(mod)
            add(mod, True, need, label)
        except Exception as e:
            add(mod, False, need, f"{label}: {type(e).__name__}",
                t("install.cmd をもう一度実行（ライブラリを入れ直す）", "run install.cmd again (reinstalls libraries)"))
    try:
        import uiautomation as auto
        n = len(auto.GetRootControl().GetChildren())
        add("desktop", n > 0, True, t(f"画面の窓を {n} 個読めた", f"read {n} top-level windows"))
    except Exception as e:
        add("desktop", False, True, f"{type(e).__name__}: {e}",
            t("Windows にログインした状態で実行する（リモートの切断中などは不可）",
              "run it in a logged-in Windows desktop session"))
    cp = chrome_path()
    add("chrome", cp, False, cp or t("見つからない", "not found"),
        t("Web 操作には Google Chrome が必要：https://www.google.com/chrome/ から入れる",
          "web steps need Google Chrome: install it from https://www.google.com/chrome/"))
    claude = shutil.which("claude.cmd") or shutil.which("claude")
    add("claude_cli", claude, False, claude or t("見つからない", "not found"),
        t("画像で探す層（絵だけのボタンなど）は Claude Code が必要。なくても他の層は動く",
          "the vision layer (picture-only buttons) uses Claude Code; everything else works without it"))
    cfg = {}
    try:
        if (BASE / "config.json").exists():
            cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
        add("config", True, False, t("config.json：", "config.json: ") + (", ".join(cfg) or t("既定のまま", "defaults")))
    except Exception as e:
        add("config", False, True, f"config.json: {e}",
            t("config.json の書き方が壊れている。直すか消す（消すと既定に戻る）",
              "config.json is not valid JSON: fix or delete it (defaults are used)"))
    add("vision", True, False,
        t("画像を外の AI に見せる：", "screen images to an outside AI: ") + (t("オン（標準。見つからない時だけ、画面の切り抜きを送る）", "on (default; crops sent only when other layers fail)") if cfg.get("vision", True) else t("オフ", "off")))
    add("eval_mode", True, False,
        t("ページ内のプログラム：", "page JavaScript (eval): ") + (t("オン", "ON") if cfg.get("web_allow_eval") else t("オフ（標準）", "off (default)")))
    return res


def registrations() -> dict:
    out = {}
    claude = shutil.which("claude.cmd") or shutil.which("claude")
    if claude:
        try:
            p = subprocess.run([claude, "mcp", "list"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60)
            out["claude_code"] = "mcp_server.py" in p.stdout and str(BASE).lower() in p.stdout.lower()
        except Exception:
            out["claude_code"] = None
    toml = Path.home() / ".codex" / "config.toml"
    if toml.exists():
        out["codex"] = str(BASE / "mcp_server.py").lower().replace("\\", "/") in \
            toml.read_text(encoding="utf-8", errors="replace").lower().replace("\\\\", "/").replace("\\", "/")
    return out


def main(ascii_: bool = False) -> int:
    res = checks()
    reg = registrations()
    bad = [r for r in res if r["required"] and not r["ok"]]
    warn = [r for r in res if not r["required"] and not r["ok"]]
    print(t("FlowHands の自己診断", "FlowHands self check"), f"({BASE})")
    for r in res:
        mark = "OK " if r["ok"] else ("NG " if r["required"] else "-- ")
        print(f"  {mark} {r['check']:<24} {r['detail']}")
        if not r["ok"] and r["fix"]:
            print(f"       -> {r['fix']}")
    for k, v in reg.items():
        name = {"claude_code": "Claude Code", "codex": "Codex"}[k]
        state = t("登録済み", "registered") if v else (t("未登録", "not registered") if v is False else "?")
        print(f"  {'OK ' if v else '-- '} {name + t(' への登録', ' registration'):<24} {state}")
    if bad:
        print(t(f"\n必要な部分で {len(bad)} 件の問題があります。上の -> の通りに直してください。",
                f"\n{len(bad)} required check(s) failed. Fix them as shown after ->."))
        return 1
    print(t("\n使える状態です。", "\nReady to use.") + (t("（いくつかの任意の機能は使えません）", " (some optional parts are missing)") if warn else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
