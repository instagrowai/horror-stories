"""
python -m bot.main make       -> out/reel.mp4 aur out/story.json
python -m bot.main make --sample  -> bina Gemini key ke test
python -m bot.main publish    -> VIDEO_URL wali reel Instagram par daalta hai
"""
import json
import sys
from pathlib import Path

OUT = Path("out")

SAMPLE = {
    "title": "आख़िरी दस्तक",
    "scenes": [
        {"text": "रात के ठीक तीन बजे किसी ने मेरे दरवाज़े पर दस्तक दी।", "setting": "door"},
        {"text": "बाहर से माँ की आवाज़ आई, बेटा दरवाज़ा खोलो।", "setting": "house"},
        {"text": "मैं उठने ही वाला था कि मेरा फ़ोन बज उठा।", "setting": "door"},
        {"text": "फ़ोन पर माँ थी। वो बोली, मैं आज शहर से बाहर हूँ।", "setting": "road"},
        {"text": "तभी दरवाज़े के पीछे से धीमी हँसी आई, और कुंडी अपने आप खुलने लगी।", "setting": "door"},
    ],
    "caption": "अगर आप होते, तो क्या दरवाज़ा खोलते?",
    "hashtags": ["#horrorstory", "#hindihorror", "#horrorreels"],
}


def make(sample=False):
    from . import story as writer, video
    data = SAMPLE if sample else writer.generate()
    reel = video.build(data, OUT)
    (OUT / "story.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Reel tayyar: {reel} ({video.duration(reel):.0f}s) - {data['title']}")


def publish():
    import os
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
