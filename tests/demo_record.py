"""Record the privacy-safe demo: synthetic video + fictional page, headless Chrome, page content only.

  python tests/demo_record.py <out_dir>

The page (tests/demo_sim.html) plays a synthetic video, measures the red dot in each frame and pushes the
numbers to a second animation in real time. One saved flow (start time as a parameter) is run:
  "real": 3 times back to back at real speed (start 3 s, 8 s, 13 s)
  "slow": once more with a short pause between steps, so it can be followed by eye
Frames come from Chrome's DevTools screencast (tests/screencast.py): nothing outside the page is captured.
The page is served from tests/ on 127.0.0.1 only while recording (canvas pixel reads need http, not file://).
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
out = Path(sys.argv[1]).resolve()
CDP = os.environ.get("DEMO_PORT", "9561")

# the saved flow: what an agent would store after the first successful run
FLOW = [
    {"type": "{{start}}", "into": "開始時刻（秒）"},
    {"click": "移動", "role": "button", "expect": {"text": "時刻 {{start}} 秒"}},
    {"click": "再生", "role": "button"},
    {"wait": 1.5},
    {"click": "停止", "role": "button", "expect": {"text": "同期済み"}},
    {"read": "シミュレーションの記録", "role": "table"},
]
STARTS = ["3.00", "8.00", "13.00"]


def fill(steps, start):
    return json.loads(json.dumps(steps, ensure_ascii=False).replace("{{start}}", start))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


http_port = free_port()
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(http_port), "--bind", "127.0.0.1",
                        "-d", str(ROOT / "tests")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
URL = f"http://127.0.0.1:{http_port}/demo_sim.html"
profile = tempfile.mkdtemp(prefix="aihands_demo_")
os.environ.update(FLOWHANDS_PROFILE=profile, FLOWHANDS_CDP_PORT=CDP)
import gui_core as g  # noqa: E402
g.CFG["web_headless"] = True
g.CFG["web_viewport"] = (1280, 800)
import web_core  # noqa: E402


def record(b, label, runs, pause):
    d = out / label
    shutil.rmtree(d, ignore_errors=True)
    r0 = b.run([{"goto": URL, "expect": {"title_contains": "動画の計測"}}, {"wait": 0.5}])
    assert r0["ok"], r0
    rec = subprocess.Popen([sys.executable, str(ROOT / "tests" / "screencast.py"), CDP, str(d)])
    while not (d / "READY").exists():
        time.sleep(0.05)
    b.run([{"wait": 1.0}])
    t_load = time.time()
    rl = b.run([{"click": "動画を取り込む", "role": "button", "expect": {"text": "取り込み完了"}}, {"wait": 0.8}])
    assert rl["ok"], rl
    res = [{"start": "load", "ok": True, "t0": t_load, "t1": time.time(), "total_ms": rl["total_ms"]}]
    for start in runs:
        steps = []
        for st in fill(FLOW, start):
            steps.append(st)
            if pause and "wait" not in st:
                steps.append({"wait": pause})
        t0 = time.time()
        r = b.run(steps)
        acts = [s for s in r["steps"] if s.get("action") != "wait"]
        waited = sum(s.get("step_ms", 0) for s in r["steps"] if s.get("action") == "wait")
        res.append({"start": start, "ok": r["ok"], "t0": t0, "t1": time.time(), "total_ms": r["total_ms"],
                    "ops_ms": r["total_ms"] - waited,
                    "steps": [[s.get("action"), s.get("ok"), s.get("step_ms"), s.get("error")] for s in acts],
                    "table": next((s.get("text") for s in acts if s.get("action") == "read"), None)})
    b.run([{"wait": 2.0}])
    (d / "STOP").write_text("1")
    rec.wait(30)
    (d / "runs.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return {"label": label, "runs": res}


b = web_core.Browser()
try:
    out_all = [record(b, "real", STARTS, 0), record(b, "slow", ["8.00"], 0.6)]
finally:
    b.close()
    if b.pw:
        b.pw.stop()
    srv.terminate()
    shutil.rmtree(profile, ignore_errors=True)
print(json.dumps(out_all, ensure_ascii=False))
