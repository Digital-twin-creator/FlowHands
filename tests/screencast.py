"""Record frames of the page in the automation Chrome via the DevTools screencast (page content only).

  python tests/screencast.py <cdp_port> <out_dir>
Writes out_dir/NNNNN.jpg and out_dir/frames.json ([[file, timestamp], ...]); stops when out_dir/STOP exists.
Talks raw DevTools protocol (not a second Playwright), so it does not touch dialogs or download settings.
"""
import base64
import json
import sys
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

port, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list"))
page = next(t for t in targets if t.get("type") == "page")
frames, n = [], 0
with connect(page["webSocketDebuggerUrl"], max_size=None) as ws:
    def send(method, params=None):
        global n
        n += 1
        ws.send(json.dumps({"id": n, "method": method, "params": params or {}}))

    send("Page.startScreencast", {"format": "jpeg", "quality": 90, "maxWidth": 1280, "maxHeight": 800,
                                  "everyNthFrame": 1})
    (out / "READY").write_text("1")
    while not (out / "STOP").exists():
        try:
            msg = json.loads(ws.recv(timeout=0.05))
        except TimeoutError:
            continue
        if msg.get("method") == "Page.screencastFrame":
            ev = msg["params"]
            name = f"{len(frames):05d}.jpg"
            (out / name).write_bytes(base64.b64decode(ev["data"]))
            frames.append([name, ev["metadata"]["timestamp"]])
            send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
    send("Page.stopScreencast")
(out / "frames.json").write_text(json.dumps(frames))
print(len(frames))
