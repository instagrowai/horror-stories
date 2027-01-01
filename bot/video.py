"""Film jaisa render: camera moves, baarish/dhundh/dhool, bijli, shake, glitch, captions."""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from . import animate, depth, images, sfx, voice

W, H, FPS = 1080, 1920, 24  # animation clips bhi 24 fps ki hain
MARGIN = 1.18      # camera ko hilne ki jagah
LEAD, TAIL = 0.25, 0.45
XFADE = 0.25
rng = np.random.default_rng()


def duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)])
    return float(out)


# ---------- layers ----------

def _cover(path):
    img = Image.open(path).convert("RGB")
    bw, bh = int(W * MARGIN), int(H * MARGIN)
    k = max(bw / img.width, bh / img.height)
    img = img.resize((int(img.width * k) + 1, int(img.height * k) + 1), Image.LANCZOS)
    x, y = (img.width - bw) // 2, (img.height - bh) // 2
    return img.crop((x, y, x + bw, y + bh)).filter(ImageFilter.UnsharpMask(2, 60, 3))


def _fog_layer():
    small = rng.random((7, 6)) * 255
    fog = Image.fromarray(small.astype(np.uint8)).resize((W, H // 2), Image.BICUBIC)
    a = np.asarray(fog, dtype=np.float32) / 255
    a = np.clip(a - 0.35, 0, 1) * (np.linspace(0, 1, H // 2) ** 1.5)[:, None]
    return np.concatenate([a, a[:, ::-1]], axis=1) * 0.4      # seamless scroll


def _rain_layer():
    a = np.zeros((H, W), np.float32)
    for x, y, n in zip(rng.integers(0, W, 650), rng.integers(0, H, 650), rng.integers(25, 80, 650)):
        ys = (y + np.arange(n)) % H
        a[ys, (x + np.arange(n) // 7) % W] = rng.uniform(0.15, 0.45)
    return a


def _vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((x - W / 2) / (W * 0.72)) ** 2 + ((y - H / 2) / (H * 0.68)) ** 2
    return np.clip(1.12 - d * 0.75, 0.15, 1)[..., None]


class Layers:
    def __init__(self):
        self.fog = _fog_layer()
        self.rain = _rain_layer()
        self.vig = _vignette()
        self.grain = [(rng.standard_normal((H // 2, W // 2)) * 7).astype(np.float32)
                      .repeat(2, 0).repeat(2, 1)[..., None] for _ in range(6)]
        n = 90
        self.dust = np.stack([rng.uniform(0, W, n), rng.uniform(0, H, n),
                              rng.uniform(-14, 14, n), rng.uniform(-30, -6, n),
                              rng.uniform(2, 5, n)], axis=1)


# ---------- camera ----------

MOVES = [  # (zoom start, zoom end, x start, x end, y start, y end)
    (1.00, 1.14, .5, .5, .5, .42),   # dheere paas
    (1.14, 1.02, .5, .5, .45, .55),  # door
    (1.10, 1.10, .1, .9, .5, .5),    # pan
    (1.02, 1.16, .5, .6, .6, .3),    # upar ki taraf push
    (1.10, 1.10, .9, .1, .5, .45),
]


CLIP_MOVE = (1.00, 1.05, .5, .5, .5, .47)  # clip khud hilti hai, camera halka


def camera(layer, move, p, t, shake):
    if isinstance(layer, animate.Clip):
        base, dmap, move = layer.at(p), None, CLIP_MOVE
    else:
        base, dmap = layer
    unit = base.width / (W * MARGIN)  # clip chhoti hoti hai, jhatke usi hisaab se
    z0, z1, x0, x1, y0, y1 = move
    e = p * p * (3 - 2 * p)  # smooth
    zoom = z0 + (z1 - z0) * e + 0.05 * shake
    cw, ch = base.width / MARGIN / zoom * 1.06, base.height / MARGIN / zoom * 1.06
    cw, ch = min(cw, base.width), min(ch, base.height)
    free_x, free_y = base.width - cw, base.height - ch
    # handheld jhatke + saans
    jx = unit * (5 * np.sin(t * 1.7) + 3 * np.sin(t * 3.1) + shake * rng.uniform(-35, 35))
    jy = unit * (4 * np.sin(t * 1.3 + 1) + shake * rng.uniform(-35, 35))
    x = np.clip(free_x * (x0 + (x1 - x0) * e) + jx, 0, free_x)
    y = np.clip(free_y * (y0 + (y1 - y0) * e) + jy, 0, free_y)
    img = base.resize((W, H), Image.BILINEAR, box=(x, y, x + cw, y + ch))
    frame = np.asarray(img, dtype=np.float32)
    if dmap is None:
        return frame
    k = dmap.width / base.width
    d = dmap.resize((W, H), Image.BILINEAR, box=(x * k, y * k, (x + cw) * k, (y + ch) * k))
    swing = 34 * (2 * e - 1) * (1 if x1 >= x0 else -1)
    return depth.warp(frame, np.asarray(d, np.float32), swing, 0.09 * e, 7 * np.sin(t * 2.2))


def effects(frame, layers, t, n, rain, flicker, flash, glitch, red):
    shift = int(t * 45) % W
    fog = layers.fog[:, shift:shift + W, None]
    low = frame[H // 2:]
    low += (np.float32([150, 165, 180]) - low) * fog
    if rain:
        a = np.roll(layers.rain, int(t * 2300) % H, axis=0)[..., None]
        frame += (210 - frame) * a * 0.55
    for x, y, vx, vy, r in layers.dust:
        px, py, r = int((x + vx * t) % (W - 6)), int((y + vy * t) % (H - 6)), int(r)
        frame[py:py + r, px:px + r] += 55
    frame *= layers.vig
    frame *= flicker
    if red:
        frame *= np.float32([1 + 0.35 * red, 1 - 0.3 * red, 1 - 0.3 * red])
    if flash:
        frame += (np.float32([215, 225, 255]) - frame) * flash
    if glitch:
        for y in rng.integers(0, H - 90, 9):
            band = slice(y, y + rng.integers(8, 90))
            frame[band] = np.roll(frame[band], rng.integers(-90, 90), axis=1)
        frame[..., 0] = np.roll(frame[..., 0], 18, axis=1)
    frame += layers.grain[n % len(layers.grain)]
    return np.clip(frame, 0, 255).astype(np.uint8)


# ---------- captions ----------

def stamp(t):
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def write_subs(path, lines, title):
    """lines: (start, end, hinglish text). 2-3 shabd ek saath, safed aur peela baari baari."""
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,80,100,0,0,1,7,3,2,70,70,440,1
Style: Title,Noto Sans Devanagari,112,&H002020E0,&H002020E0,&H00FFFFFF,&H80000000,1,0,0,0,100,100,0,0,1,4,3,8,80,80,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    clean = lambda s: s.replace("{", "").replace("}", "").replace("\n", " ")
    events = [f"Dialogue: 1,{stamp(0)},{stamp(2.6)},Title,,0,0,0,,{{\\fad(150,400)}}{clean(title)}"]
    count = 0
    for start, end, text in lines:
        words = clean(text).split()
        total = sum(len(w) + 2 for w in words)
        clock = start
        for i in range(0, len(words), 3):
            group = words[i:i + 3]
            length = (end - start) * sum(len(w) + 2 for w in group) / total  # lambai se andaza
            colour = "{\\c&H33C8FF&}" if count % 3 == 2 else ""
            events.append(f"Dialogue: 0,{stamp(clock)},{stamp(clock + length)},Sub,,0,0,0,,"
                          f"{colour}{' '.join(group).upper()}")
            clock += length
            count += 1
    path.write_text(head + "\n".join(events) + "\n", encoding="utf-8")


# ---------- build ----------

def build(story, out_dir):
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scenes = story["scenes"]
    voices = voice.speak_all(scenes, out)

    lines, shots, jobs, cues, voice_at, clock = [], [], [], [], [], 0.0
    for i, (scene, wav) in enumerate(zip(scenes, voices)):
        speech = duration(wav)
        length = LEAD + speech + TAIL + (1.2 if i == len(scenes) - 1 else 0)
        voice_at.append((clock + LEAD, wav))
        lines.append((clock + LEAD, clock + LEAD + speech, scene["roman"]))

        pair = scene["shots"] if length > 3.2 else scene["shots"][:1]
        for k, prompt in enumerate(pair):
            print(f"Image: scene {i + 1}, shot {k + 1}")
            path = out / f"s{i}_{k}.png"
            images.make(prompt, story.get("hero", ""), path, scene["setting"], f"{story['title']}-{i}-{k}")
            start = clock + k * length / len(pair)
            shots.append((start, length / len(pair), path, i))
            motion = (scene.get("motion") or [""])[min(k, len(scene.get("motion") or [""]) - 1)]
            jobs.append((path, prompt, motion, length / len(pair)))
        for name in scene["sfx"]:
            impact = name in ("boom", "thunder", "knock", "glitch")
            cues.append((clock + (0.05 if impact else 0.2), name))
        clock += length
    total = clock
    twist = shots[-1][0]
    clips = animate.make_clips(jobs)
    print(f"Asli animation: {len(clips)}/{len(shots)} shots")
    cues += [(max(twist - 1.8, 0), "riser"), (twist, "boom"), (0.0, "boom")]

    # ---- audio mix ----
    print("Sound mix")
    speech_track = np.zeros(int(total * sfx.SR))
    for at, wav in voice_at:
        sfx.add(speech_track, sfx.read_wav(wav), at)
    effect_track = np.zeros_like(speech_track)
    for at, name in cues:
        sfx.add(effect_track, sfx.EFFECTS[name](), at)
    # awaaz ke waqt music/sfx halka (ducking)
    win = sfx.SR // 5
    level = np.convolve((np.abs(speech_track) > 0.02).astype(float), np.ones(win) / win, "same")
    duck = 1 - 0.55 * np.clip(level * 2, 0, 1)
    bed = sfx.score(total)[:len(speech_track)]
    sfx.write_wav(out / "mix.wav", speech_track + (bed + effect_track * 0.75) * duck)
    write_subs(out / "subs.ass", lines, story["title"])

    # ---- picture ----
    layers = Layers()
    rain = any("thunder" in s["sfx"] for s in scenes)
    hits = {name: [at for at, n in cues if n == name] for name in ("boom", "thunder", "knock", "glitch")}
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", "mix.wav", "-vf", "subtitles=subs.ass,format=yuv420p",
         "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-maxrate", "8M", "-bufsize", "16M",
         "-g", "60", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-shortest", "reel.mp4"], cwd=out, stdin=subprocess.PIPE)

    since = lambda t, name: min((t - a for a in hits[name] if t >= a), default=99)
    total_frames = int(total * FPS)
    index, base, prev = -1, None, None
    for n in range(total_frames):
        t = n / FPS
        while index + 1 < len(shots) and t >= shots[index + 1][0]:
            index += 1
            prev = (base, shots[index - 1]) if base is not None else None
            if shots[index][2] in clips:
                base = animate.Clip(clips[shots[index][2]])
            else:
                picture_base = _cover(shots[index][2])
                # AI tasveer par hi depth; placeholder art par nahi
                base = (picture_base, depth.estimate(picture_base) if images.available() else None)
            if index % 3 == 0:
                print(f"Render: {100 * n // total_frames}%")
        start, length, _, scene_no = shots[index]
        shake = max(np.exp(-since(t, "boom") * 5), 0.7 * np.exp(-since(t, "thunder") * 4),
                    0.4 * np.exp(-since(t, "knock") * 3) * (since(t, "knock") < 1.1))
        shake = 0 if shake < 0.03 else float(shake)
        move = MOVES[index % len(MOVES)]
        frame = camera(base, move, min((t - start) / length, 1), t, shake)
        if prev and t - start < XFADE:  # crossfade
            a = (t - start) / XFADE
            old = camera(prev[0], MOVES[(index - 1) % len(MOVES)], 1.0, t, shake)
            frame = frame * a + old * (1 - a)
        th = since(t, "thunder")
        flash = 0.75 * np.exp(-th * 7) * (1 if int(th * 18) % 2 == 0 else 0.35) if th < 0.8 else 0
        flicker = 1 + 0.035 * np.sin(t * 23) + (rng.uniform(-0.45, 0) if rng.random() < 0.015 else 0)
        glitch = since(t, "glitch") < 0.35 or (0 <= t - twist < 0.2)
        red = 0.6 * np.exp(-max(t - twist, 0) * 0.6) if t >= twist else 0
        picture = effects(frame, layers, t, n, rain, float(flicker), float(flash), glitch, float(red))
        if t > total - 0.6:
            picture = (picture * max((total - t) / 0.6, 0)).astype(np.uint8)
        encoder.stdin.write(picture.tobytes())
    encoder.stdin.close()
    if encoder.wait(timeout=600) != 0:
        raise RuntimeError("ffmpeg encode fail")
    return out / "reel.mp4"
