"""Record frames of the page in the automation Chrome via the DevTools screencast (page content only).

  python tests/screencast.py <cdp_port> <out_dir>
Writes out_dir/NNNNN.jpg and out_dir/frames.json ([[file, timestamp], ...]); stops when out_dir/STOP exists.
"""
import base64
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

port, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
frames = []
with sync_playwright() as p:
    br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
    page = br.contexts[0].pages[0]
    cdp = br.contexts[0].new_cdp_session(page)

    def on_frame(ev):
        name = f"{len(frames):05d}.jpg"
        (out / name).write_bytes(base64.b64decode(ev["data"]))
        frames.append([name, ev["metadata"]["timestamp"]])
        cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

    cdp.on("Page.screencastFrame", on_frame)
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 90, "maxWidth": 1280, "maxHeight": 800,
                                      "everyNthFrame": 1})
    (out / "READY").write_text("1")
    while not (out / "STOP").exists():
        page.wait_for_timeout(30)
    cdp.send("Page.stopScreencast")
(out / "frames.json").write_text(json.dumps(frames))
print(len(frames))
