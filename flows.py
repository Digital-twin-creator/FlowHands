"""Saved, named procedures ("flows"). Re-running a saved flow needs no AI thinking at all.

flows/<name>.json:
  {"kind": "web" | "desktop", "description": "...", "params": {"query": "default value"},
   "steps": [ ... steps; "{{query}}" inside any string is replaced by the parameter ... ],
   "created": "...", "last_ok": "...", "runs": 3}
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import gui_core as g
from gui_core import GuiError

FLOW_DIR = g.BASE / "flows"
_NAME = re.compile(r"^[\w\-\u3040-\u30ff\u4e00-\u9fff]{1,60}$")


def _path(name: str) -> Path:
    if not _NAME.match(name):
        raise GuiError("bad_name", "flow name: letters, digits, _ - or Japanese, up to 60 chars")
    return FLOW_DIR / f"{name}.json"


def list_flows() -> dict:
    FLOW_DIR.mkdir(exist_ok=True)
    out = []
    for p in sorted(FLOW_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"name": p.stem, "kind": d.get("kind"), "description": d.get("description", ""),
                        "params": d.get("params", {}), "steps": len(d.get("steps", [])),
                        "last_ok": d.get("last_ok"), "runs": d.get("runs", 0)})
        except Exception as e:
            out.append({"name": p.stem, "error": str(e)})
    return {"ok": True, "flows": out}


def save_flow(name: str, kind: str, steps: list[dict], description: str = "",
              params: dict | None = None) -> dict:
    if kind not in ("web", "desktop"):
        raise GuiError("bad_kind", "kind must be 'web' or 'desktop'")
    FLOW_DIR.mkdir(exist_ok=True)
    p = _path(name)
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if p.exists():
        p.with_suffix(".json.bak").write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    d = {"kind": kind, "description": description or old.get("description", ""), "params": params or {},
         "steps": steps, "created": old.get("created") or time.strftime("%Y-%m-%d %H:%M"),
         "updated": time.strftime("%Y-%m-%d %H:%M"), "runs": old.get("runs", 0), "last_ok": old.get("last_ok")}
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "saved": str(p), "steps": len(steps)}


def _fill(obj: Any, params: dict) -> Any:
    if isinstance(obj, str):
        def rep(m):
            k = m.group(1)
            if k not in params:
                raise GuiError("missing_param", f"flow needs parameter {k!r}")
            return str(params[k])
        return re.sub(r"\{\{(\w+)\}\}", rep, obj)
    if isinstance(obj, list):
        return [_fill(x, params) for x in obj]
    if isinstance(obj, dict):
        return {k: _fill(v, params) for k, v in obj.items()}
    return obj


def run_flow(name: str, params: dict | None = None, browser=None, dry_run: bool = False) -> dict:
    p = _path(name)
    if not p.exists():
        raise GuiError("flow_not_found", f"no flow named {name!r}", available=[f["name"] for f in list_flows()["flows"]])
    d = json.loads(p.read_text(encoding="utf-8"))
    merged = {**d.get("params", {}), **(params or {})}
    steps = _fill(d["steps"], merged)
    if d["kind"] == "web":
        own = browser is None
        if own:
            import web_core
            browser = web_core.Browser()
        try:
            r = browser.run(steps, dry_run=dry_run)
        finally:
            if own:
                browser.close()
    else:
        r = g.run(steps, dry_run=dry_run)
    if r.get("ok") and not dry_run:
        d["runs"] = d.get("runs", 0) + 1
        d["last_ok"] = time.strftime("%Y-%m-%d %H:%M")
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    r["flow"] = name
    return r
