"""Two processes, one automation Chrome: `owner` launches and holds it, `attach` connects and runs steps.
Run with FLOWHANDS_PROFILE / FLOWHANDS_CDP_PORT pointing to a throwaway profile for testing."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import web_core  # noqa: E402

URL = (Path(__file__).resolve().parent / "web_test.html").as_uri()
mode = sys.argv[1]
b = web_core.Browser()
t = time.perf_counter()
if mode == "owner":
    b.ensure()
    b.run([{"goto": URL}])
    print(json.dumps({"mode": mode, "attached": b.attached, "launch_ms": int((time.perf_counter() - t) * 1000)}), flush=True)
    time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 20)
    alive = not b._closed
    b.close()
    print(json.dumps({"mode": mode, "still_open_before_close": alive}), flush=True)
else:
    r = b.run([{"goto": URL}, {"type": "共有 テスト", "into": "お名前"}, {"check": "利用規約に同意する"},
               {"click": "注文を確定する", "expect": {"text": "注文完了：共有 テスト 様"}}])
    print(json.dumps({"mode": mode, "attached": b.attached, "ok": r["ok"], "total_ms": r["total_ms"],
                      "connect_plus_run_ms": int((time.perf_counter() - t) * 1000)}, ensure_ascii=False), flush=True)
    b.close()
