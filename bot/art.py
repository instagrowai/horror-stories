"""Har scene ke liye daraavni tasveer khud banata hai (koi copyright jhanjhat nahi)."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
BLACK = (3, 3, 6)
SKIES = [
    ((6, 10, 24), (46, 62, 90)),    # neela
    ((14, 4, 8), (92, 26, 30)),     # laal
    ((4, 14, 12), (34, 72, 58)),    # hara
    ((10, 6, 20), (66, 46, 92)),    # baingani
]


def _sky(top, bottom):
    strip = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / H
        strip.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return strip.resize((W, H))


def _glow(img, x, y, r, color, strength=150):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((x - r, y - r, x + r, y + r), fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(r / 2))
    img.paste(Image.new("RGB", (W, H), color), (0, 0), mask)


def _tree(d, x, y, length, angle, width, rng):
    if length < 28 or width < 1:
        return
    x2 = x + length * math.sin(angle)
    y2 = y - length * math.cos(angle)
    d.line((x, y, x2, y2), fill=BLACK, width=int(width))
    for side in (-1, 1):
        _tree(d, x2, y2, length * rng.uniform(0.62, 0.8),
              angle + side * rng.uniform(0.25, 0.75), width * 0.65, rng)


def _ground(d, rng, y):
    pts = [(0, H)] + [(x, y + rng.randint(-25, 25)) for x in range(0, W + 90, 90)] + [(W, H)]
    d.polygon(pts, fill=BLACK)


def _figure(d, x, y, s):
    d.ellipse((x - 22 * s, y - 210 * s, x + 22 * s, y - 165 * s), fill=BLACK)
    d.polygon([(x - 20 * s, y - 168 * s), (x + 20 * s, y - 168 * s),
               (x + 52 * s, y), (x - 52 * s, y)], fill=BLACK)
    for dx in (-8, 8):
        d.ellipse((x + dx * s - 3, y - 192 * s - 3, x + dx * s + 3, y - 192 * s + 3),
                  fill=(225, 230, 210))


def _house(img, d, rng):
    _ground(d, rng, 1500)
    d.rectangle((270, 1050, 810, 1520), fill=BLACK)
    d.polygon([(230, 1060), (540, 780), (850, 1060)], fill=BLACK)
    d.rectangle((670, 830, 730, 1000), fill=BLACK)
    wx, wy = rng.choice([(340, 1130), (650, 1130), (340, 1320), (650, 1320)])
    _glow(img, wx + 45, wy + 60, 130, (255, 176, 60), 110)
    d = ImageDraw.Draw(img)
    d.rectangle((wx, wy, wx + 90, wy + 120), fill=(250, 190, 80))
    _figure(d, wx + 45, wy + 120, 0.45)
    _tree(d, 110, 1520, 220, 0.1, 30, rng)


def _forest(img, d, rng):
    for x in (60, 250, 860, 1040):
        _tree(d, x + rng.randint(-40, 40), 1640, rng.randint(260, 360),
              rng.uniform(-0.15, 0.15), 44, rng)
    _ground(d, rng, 1600)
    _figure(d, 540 + rng.randint(-130, 130), 1610, rng.uniform(0.9, 1.5))


def _graveyard(img, d, rng):
    _ground(d, rng, 1420)
    for i in range(9):
        x = 80 + i * 115 + rng.randint(-30, 30)
        y = 1440 + rng.randint(-20, 200)
        h = rng.randint(120, 220)
        if rng.random() < 0.4:
            d.rectangle((x - 12, y - h, x + 12, y), fill=BLACK)
            d.rectangle((x - 50, y - h + 40, x + 50, y - h + 66), fill=BLACK)
        else:
            d.rounded_rectangle((x - 45, y - h, x + 45, y + 30), radius=42, fill=BLACK)
    _tree(d, 940, 1440, 300, -0.2, 40, rng)


def _road(img, d, rng):
    d.polygon([(0, 1150), (W, 1150), (W, H), (0, H)], fill=BLACK)
    d.polygon([(500, 1150), (580, 1150), (1000, H), (80, H)], fill=(22, 22, 28))
    for i in range(6):
        y = 1190 + i * i * 24
        d.polygon([(537, y), (543, y), (548 + i * 3, y + 40 + i * 14),
                   (532 - i * 3, y + 40 + i * 14)], fill=(120, 120, 110))
    _figure(d, 540, 1230, 0.8)
    for x in (130, 950):
        _tree(d, x, 1260, 210, 0.0, 26, rng)


def _door(img, d, rng):
    d.rectangle((0, 0, W, H), fill=(8, 7, 10))
    _glow(img, 540, 1100, 380, (150, 120, 80), 90)
    d = ImageDraw.Draw(img)
    d.rectangle((330, 620, 750, 1560), fill=(2, 2, 3))
    gap = rng.randint(60, 150)
    d.polygon([(750 - gap, 620), (750, 620), (750, 1560), (750 - gap, 1560)], fill=(176, 142, 92))
    d.polygon([(750 - gap, 1560), (750, 1560), (930, H), (470, H)], fill=(58, 46, 34))
    _figure(d, 750 - gap // 2, 1560, gap / 130 + 0.6)


DRAW = {"house": _house, "forest": _forest, "graveyard": _graveyard,
        "road": _road, "door": _door}


def make_scene(setting, seed, path):
    rng = random.Random(seed)
    img = _sky(*rng.choice(SKIES))
    if setting != "door":
        mx, my = rng.randint(220, 860), rng.randint(280, 520)
        _glow(img, mx, my, 210, (200, 205, 190), 110)
        ImageDraw.Draw(img).ellipse((mx - 90, my - 90, mx + 90, my + 90), fill=(226, 226, 208))
    DRAW[setting](img, ImageDraw.Draw(img), rng)
    # dhundh (fog)
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for _ in range(26):
        x, y = rng.randint(-200, W), rng.randint(1250, 1800)
        md.ellipse((x, y, x + rng.randint(250, 600), y + rng.randint(60, 160)),
                   fill=rng.randint(20, 55))
    img.paste(Image.new("RGB", (W, H), (150, 160, 170)), (0, 0),
              mask.filter(ImageFilter.GaussianBlur(45)))
    img.save(path)
