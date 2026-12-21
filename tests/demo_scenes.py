"""Record short use-case scenes for the demo video (fictional pages, headless Chrome, page content only).

  python tests/demo_scenes.py <out_dir>
Each scene is one web_run batch (what an agent sends after reading the page once, or a saved flow).
Picture-only buttons are located once before recording (vision), so the scenes show the cached click.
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
CDP = "9562"
s = socket.socket()
s.bind(("127.0.0.1", 0))
HTTP = s.getsockname()[1]
s.close()
U = f"http://127.0.0.1:{HTTP}/"
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(HTTP), "--bind", "127.0.0.1", "-d", str(ROOT / "tests")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
profile = tempfile.mkdtemp(prefix="aihands_scn_")
os.environ.update(FLOWHANDS_PROFILE=profile, FLOWHANDS_CDP_PORT=CDP, FLOWHANDS_WEB_HEADLESS="1")
import gui_core as g  # noqa: E402
g.CFG["web_viewport"] = (1280, 800)
import web_core  # noqa: E402

SCENES = [
    {"key": "dev", "title": "開発のくり返し確認", "what": "入力 → 送信 → 結果の確認 → 絵のボタン",
     "load": [{"goto": U + "web_test.html", "expect": {"title_contains": "練習ページ"}}],
     "steps": [{"type": "伊藤 五郎", "into": "お名前"}, {"select": "北海道", "into": "都道府県"},
               {"type": "2", "into": "数量"}, {"check": "利用規約に同意する"},
               {"click": "注文を確定する", "expect": {"text": "注文完了：伊藤 五郎 様／北海道／2 個"}},
               {"click": "絵の中の赤い丸のボタン", "expect": {"text": "絵のボタン：赤い丸"}}, {"read": None}]},
    {"key": "form", "title": "Web フォームへの入力", "what": "表を読む → 入力・選択 → 承認の印 → 申請",
     "load": [{"goto": U + "demo_expense.html", "expect": {"title_contains": "経費精算"}}],
     "steps": [{"table": "領収書の一覧", "role": "table"}, {"type": "山田 太郎", "into": "申請者"},
               {"select": "開発部", "into": "部署"}, {"type": "8,860", "into": "合計金額（円）"},
               {"select": "給与と一緒に振込", "into": "精算方法"},
               {"type": "12月分の交通費・書籍代・打ち合わせ費", "into": "備考"},
               {"check": "内容に間違いがないことを確認しました"},
               {"click": "絵の中の「承認」と書かれた赤い丸い印"},
               {"click": "申請する", "role": "button",
                "expect": {"text": "申請完了：山田 太郎／開発部／8,860 円／給与と一緒に振込"}}]},
    {"key": "video", "title": "動画のチェック", "what": "0.5 秒ごとに 40 コマ撮って保存（くり返し）",
     "msg": "40 コマ・81 手を {sec} 秒で完了",
     "load": [{"goto": U + "demo_frames.html", "expect": {"text": "読み込み完了"}}],
     "steps": [{"media": "pause"},
               {"repeat": {"from": 0, "to": 19.5, "step": 0.5}, "as": "t", "steps": [
                   {"media": "seek", "value": "{{t}}"}, {"shot": "demo_scene/frame_{{i:02d}}.jpg", "of": "合成映像"}]}]},
    {"key": "files", "title": "ファイルと表", "what": "ファイルを渡す → ダウンロード → 表を読む → 確認の窓に OK",
     "load": [{"goto": U + "web_extra_test.html", "expect": {"title_contains": "追加機能"}}],
     "steps": [{"upload": "tests/assets/sim_run.webm", "into": "動画ファイル", "expect": {"text": "選択：sim_run.webm"}},
               {"download": "demo_scene/", "click": "CSVをダウンロード"}, {"table": "売上表", "role": "table"},
               {"dialog": "accept"}, {"click": "記録を削除", "role": "button", "expect": {"text": "削除しました"}}]},
]

b = web_core.Browser()
res = []
try:
    for sc in SCENES:     # warm-up: locates picture-only buttons once (vision), like an earlier run would
        r = b.run(sc["load"] + sc["steps"])
        assert r["ok"], (sc["key"], r)
    for sc in SCENES:
        d = out / sc["key"]
        shutil.rmtree(d, ignore_errors=True)
        assert b.run(sc["load"] + [{"wait": 0.6}])["ok"]
        rec = subprocess.Popen([sys.executable, str(ROOT / "tests" / "screencast.py"), CDP, str(d)])
        while not (d / "READY").exists():
            time.sleep(0.05)
        b.run([{"wait": 0.8}])
        t0 = time.time()
        r = b.run(sc["steps"])
        t1 = time.time()
        b.run([{"wait": 1.2}])
        (d / "STOP").write_text("1")
        rec.wait(30)
        layers = [x.get("layer") for x in r["steps"] if x.get("action") == "click"]
        res.append({k: sc[k] for k in ("key", "title", "what")} | {"ok": r["ok"], "ms": r["total_ms"], "t0": t0,
                                                                     "t1": t1, "steps": len(sc["steps"]),
                                                                     "click_layers": layers}
                   | ({"msg": sc["msg"].format(sec=f"{r['total_ms'] / 1000:.2f}")} if "msg" in sc else {}))
finally:
    b.close()
    srv.terminate()
    shutil.rmtree(profile, ignore_errors=True)
    shutil.rmtree(ROOT / "shots" / "demo_scene", ignore_errors=True)
    shutil.rmtree(ROOT / "downloads" / "demo_scene", ignore_errors=True)
(out / "scenes.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False))
