"""Record a privacy-safe demo: only the page inside a headless Chrome (fresh temporary profile, fictional data).

  python tests/demo_record.py <out_dir>

Run "slow" = easy to watch: the same steps with a short pause between them (labelled as such in the video).
Run "real" = real speed: no pauses; the vision target is already cached from the first run.
Frames come from Chrome's DevTools screencast (tests/screencast.py), so nothing outside the page is captured.
Prints JSON with the timings; frames land in <out_dir>/<run>/.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
out = Path(sys.argv[1]).resolve()
PORT = os.environ.get("DEMO_PORT", "9561")

STEPS = [
    {"goto": "tests/demo_expense.html", "expect": {"title_contains": "経費精算"}},
    {"read": "領収書の一覧", "role": "table"},
    {"type": "山田 太郎", "into": "申請者"},
    {"select": "開発部", "into": "部署"},
    {"type": "8,860", "into": "合計金額（円）"},
    {"select": "給与と一緒に振込", "into": "精算方法"},
    {"type": "12月分の交通費・書籍代・打ち合わせ費", "into": "備考"},
    {"check": "内容に間違いがないことを確認しました"},
    {"click": "絵の中の「承認」と書かれた赤い丸い印"},
    {"click": "申請する", "role": "button",
     "expect": {"text": "申請完了：山田 太郎／開発部／8,860 円／給与と一緒に振込"}},
]

profile = tempfile.mkdtemp(prefix="aihands_demo_")
os.environ.update(AI_HANDS_PROFILE=profile, AI_HANDS_CDP_PORT=PORT)
import gui_core as g  # noqa: E402
g.CFG["web_headless"] = True
g.CFG["web_viewport"] = (1280, 800)
import web_core  # noqa: E402


def run(b, label: str, pause: float) -> dict:
    d = out / label
    shutil.rmtree(d, ignore_errors=True)
    b.run([{"goto": "about:blank"}])
    rec = subprocess.Popen([sys.executable, str(ROOT / "tests" / "screencast.py"), PORT, str(d)])
    while not (d / "READY").exists():
        time.sleep(0.05)
    steps = []
    for st in STEPS:
        steps.append(st)
        if pause:
            steps.append({"wait": pause})
    t0 = time.time()
    r = b.run(steps)
    took = time.time() - t0
    b.run([{"wait": 1.5}])                 # hold the final screen
    (d / "STOP").write_text("1")
    rec.wait(30)
    acts = [s for s in r["steps"] if s.get("action") != "wait"]
    return {"label": label, "ok": r["ok"], "total_ms": r["total_ms"], "wall_s": round(took, 2),
            "action_ms": sum(s.get("step_ms", 0) for s in acts),
            "steps": [[s.get("action"), s.get("ok"), s.get("step_ms"), s.get("layer"), s.get("error")] for s in acts]}


b = web_core.Browser()
try:
    res = [run(b, "slow", 0.6), run(b, "real", 0)]
finally:
    b.close()
    if b.pw:
        b.pw.stop()
    shutil.rmtree(profile, ignore_errors=True)
print(json.dumps(res, ensure_ascii=False))
