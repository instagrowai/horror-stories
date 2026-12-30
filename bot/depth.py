"""2.5D effect: Depth Anything V2 (free, Apache-2.0) se gehraai, phir paas/door cheezein alag hilti hain."""
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageFilter

URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"
MODEL = Path.home() / ".cache" / "horror-bot" / "depth-anything-v2-small.onnx"
_session = None


def _load():
    global _session
    if _session is None:
        import onnxruntime as ort
        if not MODEL.exists():
            print("Depth model download ho raha hai")
            MODEL.parent.mkdir(parents=True, exist_ok=True)
            part = MODEL.with_suffix(".part")
            with requests.get(URL, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            part.replace(MODEL)
        _session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    return _session


def estimate(img):
    """PIL tasveer -> chhoti depth map ('F' image, 1 = sabse paas). Fail ho to None."""
    try:
        session = _load()
        x = np.asarray(img.resize((392, 700), Image.BICUBIC), np.float32) / 255
        x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
        x = x.transpose(2, 0, 1)[None].astype(np.float32)
        d = session.run(None, {session.get_inputs()[0].name: x})[0].squeeze()
    except Exception as e:  # effect na bane to bhi reel bane
        print(f"Depth effect band ({type(e).__name__}: {e})")
        return None
    lo, hi = np.percentile(d, (2, 98))
    d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
    # thoda phaila kar naram karo, warna kinare phatte hain
    soft = Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7))
    soft = soft.filter(ImageFilter.GaussianBlur(9))
    return Image.fromarray(np.asarray(soft, np.float32) / 255, mode="F")


def warp(frame, d, swing, push, breathe):
    """frame (H,W,3), d (H,W) 0..1. swing: daayein-baayein, push: andar jaana, breathe: saans."""
    h, w = d.shape
    near = d - 0.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = xx - near * swing - (xx - w / 2) * near * push
    sy = yy - (yy - h / 2) * near * push - np.clip(near, 0, None) * breathe
    sx = np.clip(sx + 0.5, 0, w - 1).astype(np.int32)
    sy = np.clip(sy + 0.5, 0, h - 1).astype(np.int32)
    return frame[sy, sx]
