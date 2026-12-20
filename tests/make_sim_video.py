"""Make the synthetic demo video (no real footage): a red dot runs 100 m along a track in 20 s.

  python tests/make_sim_video.py            -> tests/assets/sim_run.webm
Needs ffmpeg on PATH. The dot speeds up, holds, then fades a little, so each start time gives different numbers.
"""
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SECS = 640, 360, 30, 20
X0, X1, Y = 40, 600, 200          # track from 0 m (X0) to 100 m (X1)
out = Path(__file__).resolve().parent / "assets" / "sim_run.webm"
out.parent.mkdir(exist_ok=True)
font = ImageFont.truetype("C:/Windows/Fonts/meiryo.ttc", 16)


def dist(t: float) -> float:
    """metres at time t: accelerate (0-5 s), cruise, then slow down slightly (15-20 s)."""
    if t < 5:
        return 0.5 * 1.4 * t * t                 # 0 -> 17.5 m, 7 m/s at 5 s
    if t < 15:
        return 17.5 + 7.0 * (t - 5)              # -> 87.5 m
    return 87.5 + 7.0 * (t - 15) - 0.24 * (t - 15) ** 2   # -> 116.5 - 6 = 110.5, clipped below


with tempfile.TemporaryDirectory() as tmp:
    for i in range(FPS * SECS):
        t = i / FPS
        im = Image.new("RGB", (W, H), (34, 92, 52))
        d = ImageDraw.Draw(im)
        d.rectangle([0, Y - 40, W, Y + 40], fill=(186, 140, 92))
        for m in range(0, 101, 10):
            x = X0 + (X1 - X0) * m / 100
            d.line([x, Y - 40, x, Y + 40], fill=(240, 240, 240), width=1)
            d.text((x - 10, Y + 46), f"{m}m", font=font, fill=(235, 245, 235))
        x = X0 + (X1 - X0) * min(dist(t), 100) / 100
        d.ellipse([x - 9, Y - 9, x + 9, Y + 9], fill=(229, 57, 53))
        d.text((12, 10), f"合成映像（デモ用）  t = {t:5.2f} s", font=font, fill=(255, 255, 255))
        im.save(f"{tmp}/{i:05d}.png")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-framerate", str(FPS), "-i",
                    f"{tmp}/%05d.png", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36", "-row-mt", "1",
                    "-pix_fmt", "yuv420p", str(out)], check=True)
print(out, round(out.stat().st_size / 1024), "KB")
