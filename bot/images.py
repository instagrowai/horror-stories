"""Cloudflare Workers AI (FLUX) se cinematic tasveerein. Free: 10,000 neurons/din."""
import base64
import io
import os
import time

import requests
from PIL import Image

from . import art

STYLE = ("hand-drawn 2D Indian graphic novel illustration, bold black ink outlines, "
         "textured watercolor shading, expressive eyes, muted slate-blue night palette, "
         "red accents, soft moonlight shafts, highly detailed background, "
         "vertical composition, no text, no watermark")


def available():
    return bool(os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_API_TOKEN"))


def _call(model, **kwargs):
    url = (f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}"
           f"/ai/run/{model}")
    headers = {"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"}
    r = requests.post(url, headers=headers, timeout=120, **kwargs)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    body = r.json()
    data = (body.get("result") or body)["image"]
    return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")


def _klein(prompt):
    # multipart form; portrait size milta hai
    fields = {"prompt": (None, prompt), "width": (None, "768"), "height": (None, "1344")}
    return _call("@cf/black-forest-labs/flux-2-klein-4b", files=fields)


def _schnell(prompt):
    # backup: sirf square, baad mein beech se crop hota hai
    return _call("@cf/black-forest-labs/flux-1-schnell", json={"prompt": prompt[:2000], "steps": 8})


def make(prompt, hero, path, setting="house", seed="x"):
    if not available():
        art.make_scene(setting, seed, path)
        return
    full = f"{prompt}. {hero} {STYLE}"
    errors = []
    for model in (_klein, _schnell):
        for attempt in range(2):
            try:
                model(full).save(path)
                return
            except Exception as e:
                errors.append(f"{model.__name__}: {e}")
                print(f"Image fail: {errors[-1][:300]}")
                time.sleep(5)
    raise RuntimeError("AI image nahi ban payi:\n" + "\n".join(errors))
