"""Tasveeron ko asli animation banwata hai (Modal GPU). Jo clip na bane, us shot par depth effect lagta hai."""
import math
import os
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image

WIDTH, HEIGHT, FPS = 704, 1280, 24  # gpu.py jaisa hi
MAX_FRAMES = 121                    # model ek baar mein ~5 sec banata hai
STYLE = ("Hand-drawn 2D animated film, same characters, clothes, colours and art style as the first frame, "
         "smooth natural motion, blinking eyes, hair and cloth moving, flickering light. {motion} {shot}")


def available():
    return bool(os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_TOKEN_SECRET"))


def frame_count(seconds):
    return min(4 * math.ceil(seconds * FPS / 4) + 1, MAX_FRAMES)  # model ko 4k+1 chahiye


def make_clips(jobs):
    """jobs: [(png, shot, motion, seconds)] -> {png: mp4}. Kabhi exception nahi deta."""
    done = {}
    if not jobs or not available():
        return done
    # time khatam ho to bhi twist aur hook zaroor animate hon
    jobs = [jobs[-1]] + jobs[:-1]
    minutes = float(os.getenv("ANIMATE_MINUTES") or 25)  # free credit bachane ki limit
    began = time.time()
    try:
        from . import gpu
        with gpu.app.run():
            results = gpu.Animator().clip.map(
                [Path(j[0]).read_bytes() for j in jobs],
                [STYLE.format(motion=j[2], shot=j[1]) for j in jobs],
                [frame_count(j[3]) for j in jobs], return_exceptions=True)
            for n, (job, result) in enumerate(zip(jobs, results), 1):
                spent = time.time() - began
                if isinstance(result, Exception):
                    print(f"Animation {n}/{len(jobs)} fail: {type(result).__name__}: {str(result)[:300]}")
                else:
                    path = Path(job[0]).with_suffix(".mp4")
                    path.write_bytes(result)
                    done[job[0]] = path
                    print(f"Animation {n}/{len(jobs)} tayyar ({spent:.0f}s)")
                if spent > minutes * 60:
                    print("Animation ka time khatam, baaki shots par depth effect")
                    break
    except Exception as e:  # GPU na mile to bhi reel bane
        print(f"Animation band ({type(e).__name__}: {str(e)[:300]})")
    return done


class Clip:
    """Clip ke saare frames; at(p) 0..1 par frame deta hai."""

    def __init__(self, path):
        raw = subprocess.check_output(
            ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf",
             f"scale={WIDTH}:{HEIGHT},unsharp=5:5:0.5", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        self.frames = np.frombuffer(raw, np.uint8).reshape(-1, HEIGHT, WIDTH, 3)

    def at(self, p):
        return Image.fromarray(self.frames[round(p * (len(self.frames) - 1))])
