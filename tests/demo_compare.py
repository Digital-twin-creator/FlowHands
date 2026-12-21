"""Measure the same request done two ways by the same model, for the README demo.

  python tests/demo_compare.py <out_dir> left|right [model]

left  = FlowHands limited to ONE step per web_run call (FLOWHANDS_ONE_STEP=1): like a usual browser tool
right = FlowHands as shipped (batches, repeat)
Both get the identical PROMPT through `claude -p` (the user's Claude Code login), the same page and video.
Chrome runs headless with a temporary profile; the page is recorded with the DevTools screencast
(page content only) and every saved frame's file time is kept, so the demo can show them as they appeared.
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
out_dir, side = Path(sys.argv[1]).resolve() / sys.argv[2], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 else "haiku"
PORT_HTTP, PORT_CDP = 8765, 9591 if side == "left" else 9592
PROMPT = ("ブラウザで http://127.0.0.1:8765/demo_frames.html を開いて、ページの動画を 0 秒から 0.5 秒ごとに"
          "撮って（全部で 40 コマ）、shots/frames/ に frame_00.jpg から順に保存して。"
          "呼び出しが多くなっても、途中で止めずに最後までやって。終わったら保存した枚数だけ教えて。")
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")

shutil.rmtree(out_dir, ignore_errors=True)
out_dir.mkdir(parents=True)
frames_dir = ROOT / "shots" / "frames"
shutil.rmtree(frames_dir, ignore_errors=True)
profile = tempfile.mkdtemp(prefix="aihands_cmp_")
srv = subprocess.Popen([PY, "-m", "http.server", str(PORT_HTTP), "--bind", "127.0.0.1", "-d", str(ROOT / "tests")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

from playwright.sync_api import sync_playwright  # noqa: E402

pw = sync_playwright().start()
ctx = pw.chromium.launch_persistent_context(
    profile, channel="chrome", headless=True, viewport={"width": 1280, "height": 800},
    args=[f"--remote-debugging-port={PORT_CDP}", "--remote-debugging-address=127.0.0.1"])
page = ctx.pages[0] if ctx.pages else ctx.new_page()
page.set_content("<html><body style='background:#eef1f5;font:20px Meiryo;padding:40px'>（待機中）</body></html>")

rec_dir = out_dir / "screen"
rec = subprocess.Popen([PY, str(ROOT / "tests" / "screencast.py"), str(PORT_CDP), str(rec_dir)])
while not (rec_dir / "READY").exists():
    time.sleep(0.05)

cfg = out_dir / "mcp.json"
env_srv = {"FLOWHANDS_CDP_PORT": str(PORT_CDP), "FLOWHANDS_PROFILE": profile, "FLOWHANDS_WEB_HEADLESS": "1",
           "PYTHONIOENCODING": "utf-8"}
if side == "left":
    env_srv["FLOWHANDS_ONE_STEP"] = "1"
cfg.write_text(json.dumps({"mcpServers": {"aihands": {"command": PY, "args": [str(ROOT / "mcp_server.py")],
                                                     "env": env_srv}}}), encoding="utf-8")
exe = shutil.which("claude.cmd") or shutil.which("claude")
cmd = [exe, "-p", PROMPT, "--model", model, "--mcp-config", str(cfg), "--strict-mcp-config",
       "--allowedTools", "mcp__aihands__web_run", "mcp__aihands__web_dump", "mcp__aihands__steps_help", "mcp__aihands__flow_list",
       "--output-format", "stream-json", "--verbose", "--max-turns", "200"]
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE") and k != "CLAUDECODE"}
events = []
t0 = time.time()
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=tempfile.gettempdir(), env=env,
                     text=True, encoding="utf-8", errors="replace")
for line in p.stdout:
    line = line.strip()
    if not line:
        continue
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    events.append([time.time() - t0, ev])
p.wait(timeout=1800)
t1 = time.time()
time.sleep(0.8)
(rec_dir / "STOP").write_text("1")
rec.wait(30)

shots = []
if frames_dir.exists():
    for f in sorted(frames_dir.iterdir()):
        shots.append([f.name, f.stat().st_mtime - t0])
        shutil.copy2(f, out_dir / f.name)
calls, text = [], ""
for ts, ev in events:
    if ev.get("type") == "assistant":
        for c in ev["message"].get("content", []):
            if c.get("type") == "tool_use":
                calls.append([round(ts, 2), c["name"].split("__")[-1], json.dumps(c["input"], ensure_ascii=False)[:160]])
            if c.get("type") == "text":
                text = c["text"]
result = next((ev for _, ev in events if ev.get("type") == "result"), {})
summary = {"side": side, "model": model, "prompt": PROMPT, "t0": t0, "seconds": round(t1 - t0, 2),
           "tool_calls": len(calls), "shots": shots, "final_text": text[:500],
           "result": {k: result.get(k) for k in ("subtype", "num_turns", "duration_ms", "is_error")},
           "calls": calls}
(out_dir / "run.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
ctx.close()
pw.stop()
srv.terminate()
shutil.rmtree(profile, ignore_errors=True)
shutil.rmtree(frames_dir, ignore_errors=True)
print(json.dumps({k: summary[k] for k in ("side", "seconds", "tool_calls", "final_text", "result")}
                 | {"n_shots": len(shots)}, ensure_ascii=False))
