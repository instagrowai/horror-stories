"""Gemini se horror "screenplay" likhwata hai: awaazein, shots aur sound effects ke saath."""
import json
import os
import time
from pathlib import Path

import requests

HISTORY = Path(__file__).resolve().parent.parent / "history.json"
MODELS = list(dict.fromkeys(m for m in (
    os.getenv("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-3.6-flash",
    "gemini-3.5-flash-lite", "gemini-3.1-flash-lite") if m))
SETTINGS = ("house", "forest", "graveyard", "road", "door")
SPEAKERS = ("narrator", "woman", "man", "child", "ghost")
SFX = ("knock", "creak", "heartbeat", "thunder", "footsteps", "whisper",
       "phone", "boom", "riser", "glitch", "drip", "wind")

PROMPT = """You write and direct very short Hindi horror films for Instagram Reels.
Make ONE completely original, fictional, genuinely frightening story.

Story rules:
- Hindi in Devanagari, natural spoken language, short punchy sentences.
- Structure: an impossible situation in the first 3 seconds (hook), then confusion, then the main character
  remembers one tiny everyday detail (clue), then that clue reveals something even worse (twist).
- Set it inside an ordinary Indian home, with 2 or 3 characters.
- 7 to 9 scenes. EVERY scene's "text" is 12 to 18 words (2 short sentences), 100 to 150 words in total.
  One speaker per scene.
- Scene 1 hooks in the first 3 words. Tension rises every scene. The last scene is a chilling twist.
- Mostly narrator, plus 2 to 4 scenes of direct dialogue by characters.
- Suspense, not gore. No violence against children, no self-harm, no religion, no real people or places.
- Do not reuse the idea of these earlier titles: {titles}

Direction rules:
- "hero": English description fixing EVERY character's look (age, face, hair, clothes) and the location,
  so every image matches.
- "roman": the same line as "text" written in Hinglish (Latin letters), for subtitles.
- "shots": exactly 2 English image prompts per scene, very detailed: subject, action, expression,
  camera angle, lens, lighting, atmosphere. Vary wide, close-up, over-the-shoulder, low angle.
  No text or writing in the image.
- "motion": exactly 2 English sentences, one per shot: what visibly MOVES during 3 seconds. One clear, slow,
  simple physical action the subject does (turns head, hand reaches the latch, shadow slides across the wall),
  plus one background movement (curtain, smoke, lamp). It must start from what the shot shows.
- "sfx": 0 to 2 sounds from: {sfx}

Return only JSON:
{{"title": "short Hindi title", "hero": "...",
  "scenes": [{{"speaker": "narrator|woman|man|child|ghost", "text": "Hindi line", "roman": "Hinglish line",
              "mood": "English: how to act the line", "shots": ["...", "..."], "motion": ["...", "..."],
              "sfx": ["knock"], "setting": "house|forest|graveyard|road|door"}}],
  "caption": "1-2 line Hindi caption ending with a question",
  "hashtags": ["#horrorstory"]}}"""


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
    if not 5 <= len(scenes) <= 10 or not 55 <= words <= 220:
        raise ValueError(f"kahani ka size galat: {len(scenes)} scenes, {words} words")
    for s in scenes:
        if s.get("speaker") not in SPEAKERS:
            s["speaker"] = "narrator"
        if s.get("setting") not in SETTINGS:
            s["setting"] = "house"
        s["sfx"] = [x for x in s.get("sfx", []) if x in SFX][:2]
        s["shots"] = [str(x) for x in s.get("shots", []) if str(x).strip()][:2]
        if not s["shots"]:
            raise ValueError("scene mein shot nahi hai")
        motion = s.get("motion")
        s["motion"] = [str(x) for x in motion][:2] if isinstance(motion, list) else []
        s["mood"] = str(s.get("mood", "tense, slow"))
        s["roman"] = str(s.get("roman") or s["text"])
    data["scenes"] = scenes
    data["hero"] = str(data.get("hero", ""))
    data["title"] = str(data["title"]).strip()
    data["hashtags"] = [str(h) for h in data.get("hashtags", [])][:8]
    data["caption"] = str(data.get("caption", data["title"]))
    return data


def generate():
    key = os.environ["GEMINI_API_KEY"]
    prompt = PROMPT.format(titles=", ".join(past_titles()[-60:]) or "none", sfx=", ".join(SFX))
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 1.1, "responseMimeType": "application/json"},
    }
    errors, note = [], ""
    for round_no in range(2):
        for model in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            body["contents"][0]["parts"][0]["text"] = prompt + note
            try:
                print(f"Gemini se kahani maang rahe hain: {model}, daur {round_no + 1}")
                r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=75)
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
                parts = r.json()["candidates"][0]["content"]["parts"]
                return validate(json.loads("".join(p.get("text", "") for p in parts)))
            except ValueError as e:  # jawab aaya par galat: model ko batao
                errors.append(f"{model}: {e}")
                note = ("\n\nYour last answer was rejected. Every scene \"text\" must be 12 to 18 "
                        "Hindi words, 100 to 150 words in total, 7 to 9 scenes, 2 shots each.")
            except Exception as e:
                errors.append(f"{model}: {e}")
            print(f"Gemini fail: {errors[-1][:300]}")
            time.sleep(5)
        time.sleep(45)
    raise RuntimeError("Kahani nahi ban payi:\n" + "\n".join(errors))
