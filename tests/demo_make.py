"""Build docs/demo.mp4 and docs/demo.gif from the frames recorded by tests/demo_record.py.

  python tests/demo_make.py <frames_dir> <out_dir> <real_ms>
Needs ffmpeg on PATH. Title cards and captions are drawn with Pillow (Japanese font from C:\\Windows\\Fonts).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

src, dst, real_ms = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
W, H = 1280, 800
work = dst / "_work"
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
FONT = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
if not Path(FONT).exists():
    FONT = "C:/Windows/Fonts/meiryo.ttc"


def font(size):
    return ImageFont.truetype(FONT, size)


NAVY, WHITE, GREEN, GRAY = (36, 71, 107), (255, 255, 255), (47, 125, 79), (200, 210, 222)
items = []   # (png path, seconds)


def card(lines, secs, bg=NAVY):
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    total = sum(s + 22 for _, s, _ in lines)
    y = (H - total) // 2
    for text, size, color in lines:
        f = font(size)
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=color)
        y += size + 22
    p = work / f"card{len(items):03d}.png"
    im.save(p)
    items.append((p, secs))


def banner(im, text, sub=None):
    d = ImageDraw.Draw(im, "RGBA")
    h = 92 if sub else 64
    d.rectangle([0, H - h, W, H], fill=(20, 30, 45, 225))
    d.text((32, H - h + 14), text, font=font(28), fill=WHITE)
    if sub:
        d.text((32, H - h + 54), sub, font=font(20), fill=GRAY)
    return im


def clip(run, text, sub=None, tail=0.0, slow=1.0):
    frames = json.loads((src / run / "frames.json").read_text())
    for i, (name, ts) in enumerate(frames):
        nxt = frames[i + 1][1] if i + 1 < len(frames) else ts + 0.8
        im = Image.open(src / run / name).convert("RGB").resize((W, H))
        p = work / f"{run}_{i:05d}.png"
        banner(im, text, sub).save(p)
        items.append((p, max(0.04, (nxt - ts) * slow) + (tail if i + 1 == len(frames) else 0)))


card([("ai-hands", 76, WHITE),
      ("AI に Windows の画面操作を「まとめて」速くさせる", 34, WHITE),
      ("Batched GUI & browser automation for Claude Code / Codex (MCP)", 22, GRAY)], 3.0)
card([("従来：スクショ → AI が考える → 1手 … を10回", 34, GRAY),
      ("ai-hands：画面を1回読む → 10手を1回で実行", 40, WHITE),
      ("Usual: screenshot → think → 1 action, ×10    ai-hands: read once → run 10 actions in one call", 20, GRAY)], 3.5)
card([("デモ：架空の経費精算フォーム（10手）", 38, WHITE),
      ("表を読む・入力・選択・チェック・絵だけのボタン・申請・結果の確認", 26, GRAY),
      ("Demo: a fictional expense form — read, type, select, check, a canvas-only button, submit, verify", 20, GRAY)], 3.0)
clip("slow", "見やすくするため、1手ごとに 0.6 秒待っています",
     "「承認」の印は絵だけなので、初回は画像（Claude Haiku）で探して約 5 秒。場所は覚えて次から使います", tail=1.0)
card([("実際の速さで、もう一度", 46, WHITE), ("Now at real speed", 24, GRAY)], 2.0)
clip("real", f"実際の速さ：10手で {real_ms / 1000:.2f} 秒（実測）",
     f"Real speed: 10 actions in {real_ms / 1000:.2f} s — the stamp position is reused from the first run", tail=3.0)
card([("ai-hands", 60, WHITE),
      ("github.com/Digital-twin-creator/ai-hands", 32, WHITE),
      ("MIT License  ·  Windows  ·  Claude Code / Codex / any MCP client", 22, GRAY)], 3.5)

lst = work / "list.txt"
with lst.open("w", encoding="utf-8") as f:
    for p, s in items:
        f.write(f"file '{p.as_posix()}'\nduration {s:.3f}\n")
    f.write(f"file '{items[-1][0].as_posix()}'\n")
dst.mkdir(parents=True, exist_ok=True)
mp4, gif = dst / "demo.mp4", dst / "demo.gif"
common = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst)]
subprocess.run(common + ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-preset", "slow",
                         "-movflags", "+faststart", str(mp4)], check=True)
subprocess.run(common + ["-vf", "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
                         "[b][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
shutil.rmtree(work)
print(json.dumps({"mp4": str(mp4), "mp4_mb": round(mp4.stat().st_size / 2**20, 2),
                  "gif": str(gif), "gif_mb": round(gif.stat().st_size / 2**20, 2),
                  "seconds": round(sum(s for _, s in items), 1)}))
