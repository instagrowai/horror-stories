"""Awaaz + tasveer + subtitle jod kar 1080x1920 Reel banata hai."""
import asyncio
import os
import subprocess
from pathlib import Path

import edge_tts

from . import art

VOICE = os.getenv("VOICE") or "hi-IN-MadhurNeural"
FPS = 30
TAIL = 0.6  # har scene ke baad thoda sannata (seconds)


def run(args, cwd):
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *args],
                   cwd=cwd, check=True, timeout=600)


def duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)])
    return float(out)


async def speak(text, path, tries=5):
    """TTS service kabhi kabhi connection tod deti hai, isliye dobara koshish."""
    for attempt in range(1, tries + 1):
        try:
            return await asyncio.wait_for(_speak_once(text, path), timeout=60)
        except Exception as e:
            if attempt == tries:
                raise
            print(f"Awaaz fail ({type(e).__name__}), dobara koshish {attempt}")
            await asyncio.sleep(5 * attempt)


async def _speak_once(text, path):
    """Awaaz save karta hai aur har shabd ka time lautata hai."""
    tts = edge_tts.Communicate(text, VOICE, rate="-6%", pitch="-10Hz", boundary="WordBoundary")
    words = []
    with open(path, "wb") as f:
        async for chunk in tts.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7  # 100ns units
                words.append((start, start + chunk["duration"] / 1e7, chunk["text"]))
    return words


def stamp(t):
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def write_subs(path, events, title):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Noto Sans Devanagari,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,2,5,90,90,0,1
Style: Title,Noto Sans Devanagari,96,&H002020E0,&H002020E0,&H00FFFFFF,&H80000000,1,0,0,0,100,100,0,0,1,4,2,8,80,80,190,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    clean = lambda s: s.replace("{", "").replace("}", "").replace("\n", " ")
    lines = [f"Dialogue: 0,{stamp(0)},{stamp(3)},Title,,0,0,0,,{clean(title)}"]
    lines += [f"Dialogue: 0,{stamp(a)},{stamp(b)},Sub,,0,0,0,,{clean(t)}" for a, b, t in events]
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


def build(story, out_dir):
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    events, clips, clock = [], [], 0.0

    for i, scene in enumerate(story["scenes"]):
        voice, image, clip = f"v{i}.mp3", f"s{i}.png", f"c{i}.mp4"
        print(f"Scene {i + 1}/{len(story['scenes'])}: awaaz")
        words = asyncio.run(speak(scene["text"], out / voice))
        frames = int((duration(out / voice) + TAIL) * FPS) + 1
        length = frames / FPS
        print(f"Scene {i + 1}: video ({length:.1f}s)")

        art.make_scene(scene["setting"], f"{story['title']}-{i}", out / image)
        zoom = "1+0.14*on/{n}" if i % 2 == 0 else "1.14-0.14*on/{n}"
        vf = (f"scale=2160:3840,zoompan=z='{zoom.format(n=frames)}':d={frames}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={FPS},"
              "noise=alls=4:allf=t,vignette=PI/4,"
              f"fade=t=in:d=0.3,fade=t=out:st={length - 0.3:.2f}:d=0.3,format=yuv420p")
        run(["-i", image, "-i", voice, "-filter_complex",
             f"[0:v]{vf}[v];[1:a]apad,aresample=48000[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-ac", "2", clip], out)

        for j in range(0, len(words), 4):
            group = words[j:j + 4]
            events.append((clock + group[0][0], clock + group[-1][1] + 0.1,
                           " ".join(w[2] for w in group)))
        if not words:
            events.append((clock, clock + length - TAIL, scene["text"]))
        clips.append(clip)
        clock += duration(out / clip)

    print(f"Sab scenes jod rahe hain ({clock:.0f}s)")
    write_subs(out / "subs.ass", events, story["title"])
    (out / "list.txt").write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")

    # Daraavna background sound ffmpeg se hi banta hai
    drone = (f"anoisesrc=color=brown:amplitude=0.35:d={clock:.2f}:r=48000[n];"
             f"sine=frequency=55:sample_rate=48000:d={clock:.2f},volume=2,tremolo=f=0.2:d=0.8[s];"
             "[n][s]amix=inputs=2:normalize=0,lowpass=f=300,volume=0.35[bg];"
             "[0:a][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
    run(["-f", "concat", "-safe", "0", "-i", "list.txt",
         "-filter_complex", f"[0:v]subtitles=subs.ass[v];{drone}",
         "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-g", "60",
         "-maxrate", "6M", "-bufsize", "12M",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
         "-movflags", "+faststart", "reel.mp4"], out)
    return out / "reel.mp4"
