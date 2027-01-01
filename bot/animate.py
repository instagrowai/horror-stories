"""Tasveeron ko asli animation banwata hai: Hugging Face ke free GPU (ZeroGPU) par Wan 2.2 14B.

Free account ko roz ~5 minute GPU milta hai, isliye pehle sabse zaroori shots. Baaki par depth effect.
"""
import os
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image

WIDTH, HEIGHT, FPS = 704, 1280, 24
STYLE = ("Hand-drawn 2D animated horror film, same characters, clothes and art style as the first frame. "
         "{motion} Eyes blink, hair and cloth move naturally, light flickers. Static camera. {shot}")


def _wan(picture, prompt, seconds):
    return dict(input_image=picture, prompt=prompt, steps=4, duration_seconds=min(max(seconds, 1.5), 3.5),
                seed=7, randomize_seed=False, api_name="/generate_video")


def _ltx(picture, prompt, seconds):
    return dict(input_image=picture, prompt=prompt, duration=min(max(seconds, 1.5), 3.5), enhance_prompt=False,
                seed=7, randomize_seed=False, height=1024, width=576, api_name="/generate_video")


SPACES = [("linoyts/wan2-2-i2v-rCM", _wan), ("Lightricks/LTX-2-3", _ltx)]  # pehla band ho to doosra


def available():
    return bool(os.getenv("HF_TOKEN"))


def priority(count):
    """Twist, hook, phir har scene ka pehla shot, phir baaki."""
    order = [count - 1, 0] + list(range(2, count, 2)) + list(range(1, count, 2))
    return list(dict.fromkeys(i for i in order if 0 <= i < count))


def _one(clients, job, out):
    from gradio_client import Client, handle_file
    path, shot, motion, seconds = job
    error = None
    for space, arguments in SPACES:
        try:
            if space not in clients:
                clients[space] = Client(space, token=os.environ["HF_TOKEN"], verbose=False, download_files=str(out))
            call = clients[space].submit(**arguments(handle_file(str(path)),
                                                     STYLE.format(motion=motion, shot=shot), seconds))
            result = call.result(timeout=300)
            video = result[0] if isinstance(result, (tuple, list)) else result
            video = video["video"] if isinstance(video, dict) else video
            target = Path(path).with_suffix(".mp4")
            shutil.copy(video, target)
            return target
        except Exception as e:
            error = e
            print(f"Animation fail ({space}): {type(e).__name__}: {str(e)[:200]}")
            if "quota" in str(e).lower():
                break
    raise error


def make_clips(jobs):
    """jobs: [(png, shot, motion, seconds)] -> {png: mp4}. Kabhi exception nahi deta."""
    done = {}
    if not jobs or not available():
        return done
    limit = 60 * float(os.getenv("ANIMATE_MINUTES") or 20)
    began, fails, clients = time.time(), 0, {}
    out = Path(jobs[0][0]).parent / "hf"
    for i in priority(len(jobs)):
        if time.time() - began > limit:
            print("Animation ka time khatam")
            break
        try:
            done[jobs[i][0]] = _one(clients, jobs[i], out)
            print(f"Animation: shot {i + 1} tayyar ({time.time() - began:.0f}s)")
        except Exception as e:
            fails += 1
            if "quota" in str(e).lower():
                print("Aaj ka free GPU khatam, baaki shots par depth effect")
                break
            if fails == 3:
                print("Baar baar fail, baaki shots par depth effect")
                break
    return done


class Clip:
    """Clip ke saare frames; at(p) 0..1 par frame deta hai. 16 fps ki clip ko smooth 24 fps banata hai."""

    def __init__(self, path):
        raw = subprocess.check_output(
            ["ffmpeg", "-loglevel", "error", "-i", str(path), "-an", "-vf",
             f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1,"
             f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
             f"crop={WIDTH}:{HEIGHT},unsharp=5:5:0.7",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        self.frames = np.frombuffer(raw, np.uint8).reshape(-1, HEIGHT, WIDTH, 3)

    def at(self, p):
        return Image.fromarray(self.frames[round(p * (len(self.frames) - 1))])
