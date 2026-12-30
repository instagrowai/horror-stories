"""Gemini se nayi horror kahani likhwata hai."""
import json
import os
import time
from pathlib import Path

import requests

HISTORY = Path(__file__).resolve().parent.parent / "history.json"
MODELS = [os.getenv("GEMINI_MODEL") or "gemini-3.8-flash", "gemini-3.5-flash-lite"]
SETTINGS = ("house", "forest", "graveyard", "road", "door")

PROMPT = """You write very short Hindi horror stories for Instagram Reels.
Write ONE completely original, fictional story.

Rules:
- Hindi in Devanagari script, simple spoken language.
- 110 to 150 words in total, split into 5 to 7 scenes.
- The first sentence must hook the listener immediately.
- End with a chilling twist.
- Suspense, not gore. No violence against children, no self-harm, no religion,
  no real people, no real places, no claim that it is a true story.
- Do not reuse the idea of any of these earlier titles: {titles}

Return only JSON:
{{"title": "short Hindi title",
  "scenes": [{{"text": "narration", "setting": "one of: house, forest, graveyard, road, door"}}],
  "caption": "1-2 line Hindi caption ending with a question for viewers",
  "hashtags": ["#horrorstory", "..."]}}"""


def past_titles():
    if HISTORY.exists():
        return [h["title"] for h in json.loads(HISTORY.read_text(encoding="utf-8"))]
    return []


def remember(title, media_id):
    items = json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else []
    items.append({"title": title, "media_id": media_id, "time": int(time.time())})
    HISTORY.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def validate(data):
    scenes = [s for s in data["scenes"] if str(s.get("text", "")).strip()]
    words = sum(len(s["text"].split()) for s in scenes)
    if not 3 <= len(scenes) <= 9 or not 60 <= words <= 220:
        raise ValueError(f"kahani ka size galat: {len(scenes)} scenes, {words} words")
    for s in scenes:
        if s.get("setting") not in SETTINGS:
            s["setting"] = "house"
    data["scenes"] = scenes
    data["title"] = str(data["title"]).strip()
    data["hashtags"] = [str(h) for h in data.get("hashtags", [])][:8]
    data["caption"] = str(data.get("caption", data["title"]))
    return data


def generate():
    key = os.environ["GEMINI_API_KEY"]
    prompt = PROMPT.format(titles=", ".join(past_titles()[-60:]) or "none")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 1.1, "responseMimeType": "application/json"},
    }
    errors = []
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(3):
            try:
                print(f"Gemini se kahani maang rahe hain: {model}, koshish {attempt + 1}")
                r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=90)
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
                parts = r.json()["candidates"][0]["content"]["parts"]
                return validate(json.loads("".join(p.get("text", "") for p in parts)))
            except Exception as e:  # agli koshish / agla model
                errors.append(f"{model}: {e}")
                print(f"Gemini fail: {errors[-1][:400]}")
                time.sleep(15 * (attempt + 1))
    raise RuntimeError("Kahani nahi ban payi:\n" + "\n".join(errors))
