"""Build docs/demo.mp4 / docs/demo.gif: the two runs of tests/demo_compare.py side by side.

  python tests/demo_compare_make.py <cmp_dir> <out_dir>
Each side shows its recorded page, a running timer (real seconds) and the saved frames as they appeared.
Playback is sped up (shown on screen); the timers always show the real elapsed time.
"""
import bisect
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
W, H, FPS = 1600, 900, 10
FONT_B = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
FONT_R = "C:/Windows/Fonts/BIZ-UDGothicR.ttc"
NAVY, WHITE, GRAY, INK, GREEN, ORANGE = (31, 59, 87), (255, 255, 255), (200, 210, 222), (29, 39, 51), (47, 125, 79), (190, 95, 30)
work = dst / "_cmp_work"
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)


def font(size, bold=True):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def load(side):
    run = json.loads((src / side / "run.json").read_text(encoding="utf-8"))
    frames = json.loads((src / side / "screen" / "frames.json").read_text())
    ts = [f[1] - run["t0"] for f in frames]
    shots = [(name, t) for name, t in run["shots"]]
    return {"run": run, "frames": frames, "ts": ts, "shots": shots, "end": run["seconds"],
            "thumbs": {}}


L, R = load("left"), load("right")
PROMPT = R["run"]["prompt"]
MODEL = {"opus": "Claude Opus", "sonnet": "Claude Sonnet", "haiku": "Claude Haiku"}.get(R["run"]["model"], R["run"]["model"])
assert R["run"]["model"] == L["run"]["model"], "the two runs must use the same model"
assert PROMPT == L["run"]["prompt"], "the two runs must use the same prompt"


def thumb(S, side, name):
    if name not in S["thumbs"]:
        S["thumbs"][name] = Image.open(src / side / name).convert("RGB").resize((70, 39))
    return S["thumbs"][name]


def wrap(d, text, f, width):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    return lines + [cur]


def pane(im, d, x0, S, side, t, title, color):
    d.rectangle([x0 + 10, 96, x0 + 790, H - 12], fill=WHITE)
    d.text((x0 + 26, 106), title, font=font(26), fill=color)
    done = t >= S["end"]
    shown = sum(1 for _, st in S["shots"] if st <= t)
    tt = min(t, S["end"])
    d.text((x0 + 26, 146), f"経過 {tt:6.1f} 秒", font=font(34), fill=INK)
    d.text((x0 + 300, 154), f"保存 {shown:2d} / 40 枚", font=font(26, False), fill=INK)
    if done:
        d.rounded_rectangle([x0 + 560, 146, x0 + 770, 190], 8, fill=color)
        d.text((x0 + 590, 152), "完了", font=font(28), fill=WHITE)
    i = max(0, bisect.bisect_right(S["ts"], t) - 1)
    fr = Image.open(src / side / "screen" / S["frames"][i][0]).convert("RGB").crop((0, 0, 720, 450)).resize((760, 475))
    im.paste(fr, (x0 + 20, 202))
    gx, gy = x0 + 24, 690
    for k, (name, st) in enumerate(S["shots"][:40]):
        if st > t:
            break
        im.paste(thumb(S, side, name), (gx + (k % 10) * 76, gy + (k // 10) * 47))
    return done


def caption_frame(t, speed):
    im = Image.new("RGB", (W, H), (234, 238, 243))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 86], fill=NAVY)
    d.text((24, 12), f"依頼（左右とも同じ文・同じ AI：{MODEL}）", font=font(20, False), fill=GRAY)
    lines = wrap(d, "「" + PROMPT.replace("http://127.0.0.1:8765/", "") + "」", font(22), W - 260)
    for n, ln in enumerate(lines[:2]):
        d.text((24, 38 + n * 24), ln, font=font(22), fill=WHITE)
    d.rounded_rectangle([W - 210, 22, W - 24, 66], 10, fill=(70, 100, 130))
    d.text((W - 190, 28), f"×{speed} 早送り", font=font(26), fill=WHITE)
    pane(im, d, 0, L, "left", t, "1回の呼び出しで1手ずつ（普通の操作の形）", ORANGE)
    pane(im, d, 800, R, "right", t, "ai-hands：まとめて実行", GREEN)
    return im


def card(lines, secs, items):
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    y = (H - sum(s + 24 for _, s, _ in lines)) // 2
    for text, size, color in lines:
        f = font(size)
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=color)
        y += size + 24
    p = work / f"c{len(items):05d}.png"
    im.save(p)
    items.append((p, secs))


items = []
card([("ai-hands", 80, WHITE), ("同じ依頼を、同じ AI に、2つのやり方でやらせました", 36, WHITE),
      (f"AI はどちらも {MODEL}。左は ai-hands を「1回の呼び出しで1手まで」に制限、右はそのまま", 26, GRAY),
      ("時間はどちらも実測。映像は合成、ページは架空です", 24, GRAY)], 4.0, items)

# timeline: real seconds -> video seconds. Slow while the right side works, faster afterwards.
end = max(L["end"], R["end"]) + 2
phase1 = R["end"] + 2
sp1, sp2 = 4, max(4, int(round((end - phase1) / 25 / 4)) * 4 or 4)   # left remainder in about 25 s
t, k = 0.0, 0
while t <= end:
    speed = sp1 if t < phase1 else sp2
    p = work / f"f{k:05d}.png"
    caption_frame(t, speed).save(p)
    items.append((p, 1 / FPS))
    t += speed / FPS
    k += 1
items[-1] = (items[-1][0], 3.0)

lc, rc = L["run"]["tool_calls"], R["run"]["tool_calls"]
card([("結果（実測）", 44, WHITE),
      (f"1手ずつ：{L['end']:.0f} 秒・AI の呼び出し {lc} 回", 38, (255, 205, 170)),
      (f"ai-hands：{R['end']:.0f} 秒・AI の呼び出し {rc} 回", 38, (180, 235, 195)),
      ("違いは道具だけ。AI が考える回数が減るほど速くなります", 26, GRAY),
      ("新しい会話からの測定。作業中の長い会話では、1回考える時間がもっと長くなります", 22, GRAY)], 6.0, items)
card([("ai-hands", 60, WHITE), ("github.com/Digital-twin-creator/ai-hands", 32, WHITE),
      ("MIT License  ·  Windows  ·  Claude Code / Codex / any MCP client", 22, GRAY)], 3.5, items)

lst = work / "list.txt"
with lst.open("w", encoding="utf-8") as f:
    for p, s in items:
        f.write(f"file '{p.as_posix()}'\nduration {s:.3f}\n")
    f.write(f"file '{items[-1][0].as_posix()}'\n")
dst.mkdir(parents=True, exist_ok=True)
mp4, gif = dst / "demo.mp4", dst / "demo.gif"
common = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst)]
subprocess.run(common + ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "21", "-preset", "slow",
                         "-movflags", "+faststart", str(mp4)], check=True)
subprocess.run(common + ["-vf", "fps=8,scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
                         "[b][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
shutil.rmtree(work)
print(json.dumps({"mp4_mb": round(mp4.stat().st_size / 2**20, 2), "gif_mb": round(gif.stat().st_size / 2**20, 2),
                  "seconds": round(sum(s for _, s in items), 1), "speed_after": sp2}))
