"""Voice pack: har kirdaar ki alag awaaz. Pehle ElevenLabs (key ho to), phir Gemini, phir edge-tts."""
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
# kirdaar: (ElevenLabs voice id, stability, style). Kam stability = zyada emotion.
ELEVEN = {
    "narrator": ("nPczCjzI2devNBz1zQrb", 0.40, 0.35),  # Brian: gehri
    "man": ("N2lVS1w4EtoT3dr4eOWO", 0.35, 0.45),       # Callum: husky
    "woman": ("EXAVITQu4vr4xnSDxMaL", 0.35, 0.45),     # Sarah
    "child": ("cgSgspJ2msm6clMCkdW9", 0.45, 0.30),     # Jessica
    "ghost": ("pFZP5JQG7iQjIQuC4Bku", 0.30, 0.55),     # Lily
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


def _eleven_voice(speaker):
    """ELEVEN_VOICES="narrator=ID,woman=ID" se default awaaz badli ja sakti hai."""
    for pair in os.getenv("ELEVEN_VOICES", "").split(","):
        name, _, voice = pair.partition("=")
        if name.strip() == speaker and voice.strip():
            return voice.strip()
    return ELEVEN[speaker][0]


def _eleven(text, speaker, path):
    _, stability, style = ELEVEN[speaker]
    for attempt in range(3):
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{_eleven_voice(speaker)}",
                          params={"output_format": "mp3_44100_128"},
                          headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                          json={"text": text, "model_id": "eleven_multilingual_v2",
                                "voice_settings": {"stability": stability, "similarity_boost": 0.8,
                                                   "style": style, "use_speaker_boost": True}},
                          timeout=90)
        if r.status_code == 200 and r.content:
            path.write_bytes(r.content)
            return
        if r.status_code not in (429, 500, 502, 503) or attempt == 2:
            raise RuntimeError(f"HTTP {r.status_code} {r.text[:300]}")
        time.sleep(10 * (attempt + 1))
    raise RuntimeError("ElevenLabs se khaali audio aayi")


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


def _speak(engine, scene, out_dir, i):
    if engine == "ElevenLabs":
        raw = out_dir / f"raw{i}.mp3"
        _eleven(scene["text"], scene["speaker"], raw)
    elif engine == "Gemini":
        raw = out_dir / f"raw{i}.wav"
        _gemini(scene["text"], scene["speaker"], scene["mood"], raw)
    else:
        raw = out_dir / f"raw{i}.mp3"
        _edge_retry(scene["text"], scene["speaker"], raw)
    return raw


def speak_all(scenes, out_dir):
    """Har scene ki WAV. Beech mein awaaz na badle, isliye fail hone par poori reel agle engine se."""
    engines = [name for name, key in (("ElevenLabs", "ELEVENLABS_API_KEY"), ("Gemini", "GEMINI_API_KEY"))
               if os.getenv(key)] + ["edge"]
    for engine in engines:
        paths = []
        try:
            for i, s in enumerate(scenes):
                print(f"Awaaz {i + 1}/{len(scenes)}: {s['speaker']} ({engine})")
                out = out_dir / f"v{i}.wav"
                _finish(_speak(engine, s, out_dir, i), s["speaker"], out)
                paths.append(out)
            return paths
        except Exception as e:
            if engine == "edge":
                raise
            print(f"{engine} awaaz fail, agla tareeka: {str(e)[:400]}")
