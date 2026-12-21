"""Build docs/demo.mp4 / docs/demo.gif: the two runs of tests/demo_compare.py side by side,
then (optional) short use-case scenes recorded by tests/demo_scenes.py, at real speed.

  python tests/demo_compare_make.py <cmp_dir> <out_dir> [<scenes_dir>]
Comparison playback is sped up (shown on screen); the timers always show the real elapsed time.
"""
import bisect
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
scn = Path(sys.argv[3]) if len(sys.argv) > 3 else None
# optional 4th arg: a folder with left/right run.json of the same request on Claude Haiku
HK = None
if len(sys.argv) > 4:
    _h = [json.loads((Path(sys.argv[4]) / s / "run.json").read_text(encoding="utf-8")) for s in ("left", "right")]
    assert all(r.get("model") == "haiku" and len(r.get("shots", [])) == 40 for r in _h), "Haiku runs incomplete"
    HK = (_h[0]["seconds"], _h[1]["seconds"])
W, H, FPS = 1600, 900, 10
FONT_B = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
FONT_R = "C:/Windows/Fonts/BIZ-UDGothicR.ttc"
NAVY, WHITE, GRAY, INK, GREEN, ORANGE = (31, 59, 87), (255, 255, 255), (200, 210, 222), (29, 39, 51), (47, 125, 79), (190, 95, 30)
BG = (234, 238, 243)
work = dst / "_cmp_work"
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
_fonts = {}


def font(size, bold=True):
    if (size, bold) not in _fonts:
        _fonts[(size, bold)] = ImageFont.truetype(FONT_B if bold else FONT_R, size)
    return _fonts[(size, bold)]


def load(side):
    run = json.loads((src / side / "run.json").read_text(encoding="utf-8"))
    frames = json.loads((src / side / "screen" / "frames.json").read_text())
    ts = [f[1] - run["t0"] for f in frames]
    return {"run": run, "frames": frames, "ts": ts, "shots": [(n, t) for n, t in run["shots"]],
            "end": run["seconds"], "thumbs": {}}


L, R = load("left"), load("right")
PROMPT = R["run"]["prompt"]
MODEL = {"opus": "Claude Opus", "sonnet": "Claude Sonnet", "haiku": "Claude Haiku"}.get(R["run"]["model"], R["run"]["model"])
assert R["run"]["model"] == L["run"]["model"], "the two runs must use the same model"
assert PROMPT == L["run"]["prompt"], "the two runs must use the same prompt"
SHORT = PROMPT.replace("http://127.0.0.1:8765/", "").split("呼び出しが多くなっても")[0].strip()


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
    d.rectangle([x0 + 10, 122, x0 + 790, H - 10], fill=WHITE)
    d.text((x0 + 26, 130), title, font=font(32), fill=color)
    done = t >= S["end"]
    shown = sum(1 for _, st in S["shots"] if st <= t)
    tt = min(t, S["end"])
    d.text((x0 + 26, 176), f"経過 {tt:5.1f} 秒", font=font(44), fill=INK)
    d.text((x0 + 370, 186), f"保存 {shown:2d}/40 枚", font=font(32), fill=INK)
    if done:
        d.rounded_rectangle([x0 + 650, 174, x0 + 776, 228], 8, fill=color)
        d.text((x0 + 675, 180), "完了", font=font(38), fill=WHITE)
    i = max(0, bisect.bisect_right(S["ts"], t) - 1)
    fr = Image.open(src / side / "screen" / S["frames"][i][0]).convert("RGB").crop((0, 0, 720, 450)).resize((704, 440))
    im.paste(fr, (x0 + 48, 240))
    gx, gy = x0 + 24, 696
    for k, (name, st) in enumerate(S["shots"][:40]):
        if st > t:
            break
        im.paste(thumb(S, side, name), (gx + (k % 10) * 76, gy + (k // 10) * 48))


def compare_frame(t, speed):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 114], fill=NAVY)
    d.text((24, 8), f"依頼（左右とも同じ文・同じ AI：{MODEL}）", font=font(24, False), fill=GRAY)
    for n, ln in enumerate(wrap(d, "「" + SHORT + "」", font(30), W - 300)[:2]):
        d.text((24, 42 + n * 36), ln, font=font(30), fill=WHITE)
    d.rounded_rectangle([W - 250, 30, W - 24, 84], 10, fill=(70, 100, 130))
    d.text((W - 230, 37), f"×{speed} 早送り", font=font(34), fill=WHITE)
    pane(im, d, 0, L, "left", t, "1回の呼び出しで1手ずつ", ORANGE)
    pane(im, d, 800, R, "right", t, "FlowHands：まとめて実行", GREEN)
    return im


def add(items, im, secs):
    p = work / f"i{len(items):05d}.png"
    im.save(p)
    items.append((p, secs))


def card(lines, secs, items):
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    y = (H - sum(s + 28 for _, s, _ in lines)) // 2
    for text, size, color in lines:
        f = font(size)
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=color)
        y += size + 28
    add(items, im, secs)


def scene_frame(sc, k, total, page, elapsed, done):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 132], fill=NAVY)
    d.text((28, 14), f"使い方 {k}/{total}　{sc['title']}", font=font(46), fill=WHITE)
    d.text((28, 76), sc["what"], font=font(32, False), fill=GRAY)
    d.text((W - 360, 20), "実際の速さ", font=font(30), fill=GRAY)
    d.text((W - 360, 60), f"{elapsed:5.2f} 秒", font=font(52), fill=WHITE)
    pw, ph = page.size
    sc_ = min(1500 / pw, 600 / ph)
    pg = page.resize((int(pw * sc_), int(ph * sc_)), Image.LANCZOS)
    d.rectangle([(W - pg.width) // 2 - 6, 144, (W + pg.width) // 2 + 6, 156 + pg.height], fill=WHITE)
    im.paste(pg, ((W - pg.width) // 2, 150))
    if done:
        msg = sc.get("msg") or f"{sc['steps']} 手を {sc['ms'] / 1000:.2f} 秒で完了"
        f = font(48)
        w = d.textlength(msg, font=f)
        d.rounded_rectangle([(W - w) / 2 - 30, 776, (W + w) / 2 + 30, 856], 14, fill=GREEN)
        d.text(((W - w) / 2, 788), msg, font=f, fill=WHITE)
    return im


def scenes(items):
    data = json.loads((scn / "scenes.json").read_text(encoding="utf-8"))
    card([("ほかの使い方", 64, WHITE), ("どれも実際の速さ（早送りなし）・架空のページ", 38, GRAY),
          ("AI が書いた手順、または保存した手順を、1回で実行するところ", 34, GRAY),
          ("（AI が手順を考える時間は含みません）", 30, GRAY)], 4.0, items)
    for k, sc in enumerate(data, 1):
        frames = json.loads((scn / sc["key"] / "frames.json").read_text())
        imgs = [(Image.open(scn / sc["key"] / n).convert("RGB"), ts) for n, ts in frames]
        box = None                           # crop to where the page has content (all frames), 16:10-ish
        for im_, _ in imgs:
            bg = Image.new("RGB", im_.size, im_.getpixel((im_.width - 2, im_.height - 2)))
            b = ImageChops.difference(im_, bg).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
            if b:
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        x0, y0, x1, y1 = box or (0, 0, imgs[0][0].width, imgs[0][0].height)
        x0, y0 = max(0, x0 - 16), max(0, y0 - 16)
        x1, y1 = min(imgs[0][0].width, x1 + 16), min(imgs[0][0].height, y1 + 16)
        imgs = [(im_.crop((x0, y0, x1, y1)), ts) for im_, ts in imgs]
        stamps = [ts for _, ts in imgs]

        def page_at(wall):
            return imgs[max(0, bisect.bisect_right(stamps, wall) - 1)][0]
        add(items, scene_frame(sc, k, len(data), page_at(sc["t0"] - 0.05), 0.0, False), 1.2)
        dur = sc["t1"] - sc["t0"]
        t = 0.0
        while t < dur:                       # real time, 30 fps
            add(items, scene_frame(sc, k, len(data), page_at(sc["t0"] + t), t, False), 1 / 30)
            t += 1 / 30
        add(items, scene_frame(sc, k, len(data), page_at(sc["t1"] + 0.3), dur, True), 2.6)


items = []
card([("FlowHands", 96, WHITE), ("同じ依頼を、同じ AI に、2つのやり方で", 48, WHITE),
      (f"AI はどちらも {MODEL}。左は「1回の呼び出しで1手まで」に制限", 34, GRAY),
      ("時間は「依頼してから、完了の返事が来るまで」の実測", 34, GRAY),
      ("測定：ノート PC（Core i5-12450H・メモリ 32GB・Windows 11）  映像は合成、ページは架空です", 30, GRAY)], 5.0, items)

# timeline: one constant speed (no hidden speed change); stop when the right side has finished.
SPEED = 2
end = R["end"]
t = 0.0
while t < end:
    add(items, compare_frame(t, SPEED), 1 / FPS)
    t += SPEED / FPS
im = compare_frame(end, SPEED)
d = ImageDraw.Draw(im)
left_now = sum(1 for _, st in L["shots"] if st <= end)
msg = f"FlowHands は完了。このとき左はまだ {left_now} / 40 枚"
f = font(50)
w = d.textlength(msg, font=f)
d.rounded_rectangle([(W - w) / 2 - 36, 400, (W + w) / 2 + 36, 492], 16, fill=NAVY)
d.text(((W - w) / 2, 418), msg, font=f, fill=WHITE)
add(items, im, 3.5)

lc, rc = L["run"]["tool_calls"], R["run"]["tool_calls"]
card([("依頼から完了の返事まで（実測）", 50, WHITE),
      (f"1手ずつ：{L['end']:.0f} 秒（道具の呼び出し {lc} 回）", 48, (255, 205, 170)),
      (f"（左が最後まで終わったのは {L['end']:.0f} 秒後。上の映像はここまで映していません）", 28, GRAY),
      (f"FlowHands：{R['end']:.0f} 秒（道具の呼び出し {rc} 回）", 48, (180, 235, 195)),
      *([(f"Claude Haiku でも：1手ずつ {HK[0]:.0f} 秒 → FlowHands {HK[1]:.0f} 秒", 34, WHITE)] if HK else []),
      ("呼び出しが減るほど速くなります（呼ぶたびに AI が考えるため）", 32, GRAY),
      ("新しい会話で各1回測定。長い作業の途中なら、差はさらに開く見込み", 28, GRAY)], 6.5, items)
if scn:
    scenes(items)
card([("FlowHands", 80, WHITE), ("github.com/Digital-twin-creator/FlowHands", 40, WHITE),
      ("MIT License  ·  Windows  ·  Claude Code / Codex / any MCP client", 30, GRAY)], 4.0, items)

lst = work / "list.txt"
with lst.open("w", encoding="utf-8") as f:
    for p, s in items:
        f.write(f"file '{p.as_posix()}'\nduration {s:.4f}\n")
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
                  "seconds": round(sum(s for _, s in items), 1), "speed": SPEED}))
