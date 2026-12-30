"""Voice pack: har kirdaar ki alag awaaz. Pehle Gemini TTS, fail ho to edge-tts."""
import asyncio
import base64
import os
import subprocess
import time
import wave

import edge_tts
import requests

GEMINI_MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]

# kirdaar: (Gemini voice, acting style, edge voice, rate, pitch)
PACK = {
    "narrator": ("Algenib", "deep, slow, whispery horror storyteller with tense pauses",
                 "hi-IN-MadhurNeural", "-8%", "-14Hz"),
    "man": ("Charon", "frightened adult man, breathing hard", "hi-IN-MadhurNeural", "+4%", "+2Hz"),
    "woman": ("Sulafat", "frightened woman, trembling voice", "hi-IN-SwaraNeural", "+0%", "-2Hz"),
    "child": ("Leda", "small child, soft and innocent but eerie", "hi-IN-SwaraNeural", "-4%", "+35Hz"),
    "ghost": ("Gacrux", "cold, slow, menacing whisper of a spirit", "hi-IN-SwaraNeural", "-22%", "-30Hz"),
}
# ffmpeg effects
FX = {
    "narrator": "bass=g=4,aecho=0.8:0.5:40:0.18",
    "man": "anull",
    "woman": "anull",
    "child": "aecho=0.8:0.6:90:0.25",
    "ghost": "asetrate=48000*0.9,aresample=48000,atempo=1.06,aecho=0.8:0.8:120|260:0.45|0.3",
}


def _find_audio(node):
    if isinstance(node, dict):
        if node.get("type") == "audio" and node.get("data"):
            return node["data"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _find_audio(child)
            if found:
                return found
    return None


def _gemini(text, speaker, mood, path):
    voice, style = PACK[speaker][:2]
    errors = []
    for model in GEMINI_MODELS:
        body = {
            "model": model,
            "input": [{"type": "user_input", "content": [{
                "type": "text", "text": text,
                "annotations": [{"type": "speech_metadata", "style": f"{style}; {mood}"}]}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        }
        for attempt in range(3):
            r = requests.post("https://generativelanguage.googleapis.com/v1beta/interactions",
                              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                              json=body, timeout=90)
            if r.status_code == 200 and _find_audio(r.json()):
                raw = base64.b64decode(_find_audio(r.json()))
                if raw[:4] == b"RIFF":
                    path.write_bytes(raw)
                else:  # kachcha 24kHz mono PCM
                    with wave.open(str(path), "wb") as w:
                        w.setnchannels(1)
                        w.setsampwidth(2)
                        w.setframerate(24000)
                        w.writeframes(raw)
                return
            errors.append(f"{model}: HTTP {r.status_code} {r.text[:200]}")
            if r.status_code not in (429, 500, 503):
                break
            time.sleep(20 * (attempt + 1))  # free tier rate limit
    raise RuntimeError("; ".join(errors[-2:]))


async def _edge(text, speaker, path):
    _, _, voice, rate, pitch = PACK[speaker]
    tts = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await asyncio.wait_for(tts.save(str(path)), timeout=60)


def _edge_retry(text, speaker, path, tries=5):
    for attempt in range(1, tries + 1):
        try:
            return asyncio.run(_edge(text, speaker, path))
        except Exception as e:
            if attempt == tries:
                raise
            print(f"Awaaz fail ({type(e).__name__}), dobara koshish {attempt}")
            time.sleep(5 * attempt)


def _finish(src, speaker, out):
    """Effect lagao, shuru/aakhir ka sannata kaato, 48k mono WAV."""
    trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
    chain = f"aresample=48000,{trim}{trim.rstrip(',')},{FX[speaker]},loudnorm=I=-16:TP=-2,aresample=48000"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(src),
                    "-af", chain, "-ac", "1", str(out)], check=True, timeout=300)


def speak_all(scenes, out_dir):
    """Har scene ki WAV banata hai. Beech mein awaaz na badle, isliye fail hone par sab edge se."""
    use_gemini = bool(os.getenv("GEMINI_API_KEY"))
    while True:
        paths = []
        try:
            for i, s in enumerate(scenes):
                print(f"Awaaz {i + 1}/{len(scenes)}: {s['speaker']} ({'Gemini' if use_gemini else 'edge'})")
                out = out_dir / f"v{i}.wav"
                if use_gemini:
                    raw = out_dir / f"raw{i}.wav"
                    _gemini(s["text"], s["speaker"], s["mood"], raw)
                else:
                    raw = out_dir / f"raw{i}.mp3"
                    _edge_retry(s["text"], s["speaker"], raw)
                _finish(raw, s["speaker"], out)
                paths.append(out)
            return paths
        except Exception as e:
            if not use_gemini:
                raise
            print(f"Gemini awaaz fail, edge-tts par ja rahe hain: {str(e)[:400]}")
            use_gemini = False
