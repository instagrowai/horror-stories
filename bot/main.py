"""
python -m bot.main make           -> out/reel.mp4 aur out/story.json
python -m bot.main make --sample  -> bina kisi key ke test
python -m bot.main publish        -> VIDEO_URL wali reel Instagram par daalta hai
"""
import json
import os
import sys
from pathlib import Path

OUT = Path("out")


def _scene(speaker, text, roman, setting, sfx, shot):
    return {"speaker": speaker, "text": text, "roman": roman, "setting": setting, "sfx": sfx,
            "mood": "tense", "shots": [shot, "extreme close-up, " + shot]}


HERO = "A 25 year old Indian man with short black hair, grey t-shirt, old family house at night."
SAMPLE = {
    "title": "आख़िरी दस्तक",
    "hero": HERO,
    "scenes": [
        _scene("narrator", "रात के ठीक तीन बजे, किसी ने मेरा दरवाज़ा खटखटाया।",
               "Raat ke theek teen baje, kisi ne mera darwaza khatkhataya.", "door",
               ["knock"], "old wooden door in a dark hallway, light leaking underneath"),
        _scene("woman", "बेटा... दरवाज़ा खोलो। मैं हूँ, माँ।",
               "Beta... darwaza kholo. Main hoon, Maa.", "house",
               ["heartbeat"], "man sitting up in bed, terrified, staring at the bedroom door"),
        _scene("narrator", "मैं कुंडी खोलने ही वाला था, कि मेरा फ़ोन बज उठा।",
               "Main kundi kholne hi wala tha, ki mera phone baj utha.", "door",
               ["phone"], "trembling hand on a rusty door latch, phone glowing"),
        _scene("woman", "बेटा, मैं आज घर नहीं आऊँगी। दरवाज़ा मत खोलना!",
               "Beta, main aaj ghar nahi aaungi. Darwaza mat kholna!", "road",
               ["thunder"], "man reading a phone, face lit by the screen, horror in eyes"),
        _scene("child", "भैया... वो अंदर आ चुकी है।",
               "Bhaiya... wo andar aa chuki hai.", "house",
               ["creak", "whisper"], "small shadow standing behind the man in a dark room"),
        _scene("ghost", "अब पीछे मुड़कर देखो।",
               "Ab peeche mudkar dekho.", "door",
               ["glitch"], "pale long-haired figure right behind the man, glowing eyes"),
    ],
    "caption": "अगर आप होते, तो क्या दरवाज़ा खोलते?",
    "hashtags": ["#horrorstory", "#hindihorror", "#horrorreels"],
}


def make(sample=False):
    from . import images, story as writer, video
    if not sample and not images.available():
        sys.exit("CF_ACCOUNT_ID / CF_API_TOKEN secrets nahi hain. AI images ke bina reel nahi banegi.")
    data = SAMPLE if sample else writer.generate()
    reel = video.build(data, OUT)
    (OUT / "story.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Reel tayyar: {reel} ({video.duration(reel):.0f}s) - {data['title']}")


def publish():
    from . import instagram, story as writer
    data = json.loads((OUT / "story.json").read_text(encoding="utf-8"))
    caption = f"{data['title']}\n\n{data['caption']}\n\n{' '.join(data['hashtags'])}"
    media_id = instagram.publish_reel(os.environ["VIDEO_URL"], caption)
    writer.remember(data["title"], media_id)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)  # GitHub log mein turant dikhe
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "make":
        make("--sample" in sys.argv)
    elif command == "publish":
        publish()
    else:
        sys.exit(__doc__)
