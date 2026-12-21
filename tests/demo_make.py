"""Build docs/demo.mp4 and docs/demo.gif from the frames recorded by tests/demo_record.py.

  python tests/demo_make.py <frames_dir> <out_dir>
Needs ffmpeg on PATH. Title cards and captions are drawn with Pillow (Japanese font from C:\\Windows\\Fonts).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
W, H = 1280, 800
work = dst / "_work"
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
FONT = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
if not Path(FONT).exists():
    FONT = "C:/Windows/Fonts/meiryo.ttc"
NAVY, WHITE, GRAY = (31, 59, 87), (255, 255, 255), (200, 210, 222)
items = []   # (png, seconds)


def font(size):
    return ImageFont.truetype(FONT, size)


def card(lines, secs):
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    y = (H - sum(s + 22 for _, s, _ in lines)) // 2
    for text, size, color in lines:
        f = font(size)
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=color)
        y += size + 22
    p = work / f"card{len(items):04d}.png"
    im.save(p)
    items.append((p, secs))


def banner(im, text, sub=None):
    d = ImageDraw.Draw(im, "RGBA")
    h = 96 if sub else 66
    d.rectangle([0, H - h, W, H], fill=(16, 26, 40, 230))
    d.text((32, H - h + 14), text, font=font(30), fill=WHITE)
    if sub:
        d.text((32, H - h + 58), sub, font=font(21), fill=GRAY)
    return im


def clip(run, caption, tail=0.0):
    frames = json.loads((src / run / "frames.json").read_text())
    runs = json.loads((src / run / "runs.json").read_text(encoding="utf-8"))
    for i, (name, ts) in enumerate(frames):
        nxt = frames[i + 1][1] if i + 1 < len(frames) else ts + 0.5
        im = Image.open(src / run / name).convert("RGB").resize((W, H))
        p = work / f"{run}_{i:05d}.png"
        banner(im, *caption(ts, runs)).save(p)
        items.append((p, max(0.02, nxt - ts) + (tail if i + 1 == len(frames) else 0)))


def real_caption(ts, runs):
    sims = [r for r in runs if r["start"] != "load"]
    ops = sum(r["ops_ms"] for r in sims) / len(sims) / 1000
    if ts < runs[0]["t0"]:
        return ("実際の速さです（早送りなし）", None)
    if ts < sims[0]["t0"]:
        return ("動画を取り込む", "合成映像を読み込み、ページの中で1コマずつ計測します")
    for n, r in enumerate(sims, 1):
        if ts < r["t1"] + 0.05:
            return (f"{n}回目：{float(r['start']):.0f} 秒から ／ 操作 {r['ops_ms'] / 1000:.2f} 秒 ＋ 再生 1.5 秒",
                    "保存した手順に開始時刻だけ渡して実行。計測値が右のアニメーションにリアルタイムで反映")
    return (f"3回のシミュレーション完了：操作は1回あたり約 {ops:.1f} 秒（実測）",
            "待ち時間は動画を再生している 1.5 秒だけ。どの回も「同期済み」を自動で確かめています")


def slow_caption(ts, runs):
    return ("見やすくするため、1手ごとに 0.6 秒待っています",
            "開始時刻を入力 → 移動 → 再生 → 停止 → 反映を確認（同期済み）→ 記録を読む")


card([("FlowHands", 76, WHITE),
      ("動画を取り込み → 計測 → 別のアニメーションへリアルタイム反映", 32, WHITE),
      ("保存した手順を、開始時刻だけ変えて 3 回くり返します（映像は合成、画面は架空）", 22, GRAY)], 3.0)
clip("real", real_caption, tail=2.5)
card([("1回分を、ゆっくりもう一度", 44, WHITE),
      ("The same flow, slowed down so it can be followed", 22, GRAY)], 2.2)
clip("slow", slow_caption, tail=1.5)
card([("AI が1手ずつ操作：1回のシミュレーションに数分（目安）", 32, GRAY),
      ("FlowHands：保存した手順に値を渡すだけ。操作は約 0.2 秒", 38, WHITE),
      ("過去の動画で何度もシミュレーションする開発・検証に向いています", 24, GRAY)], 4.0)
card([("FlowHands", 60, WHITE),
      ("github.com/Digital-twin-creator/FlowHands", 32, WHITE),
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
print(json.dumps({"mp4_mb": round(mp4.stat().st_size / 2**20, 2), "gif_mb": round(gif.stat().st_size / 2**20, 2),
                  "seconds": round(sum(s for _, s in items), 1)}))
