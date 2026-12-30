"""Saare sound effects aur background score code se bante hain (koi copyright nahi)."""
import wave

import numpy as np

SR = 48000
rng = np.random.default_rng()


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _band(x, lo, hi):
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(spec, len(x))


def _noise(sec, lo, hi):
    y = _band(rng.standard_normal(int(sec * SR)), lo, hi)
    return y / (np.abs(y).max() + 1e-9)


def _norm(x, peak):
    return x / (np.abs(x).max() + 1e-9) * peak


def _place(parts, sec):
    out = np.zeros(int(sec * SR))
    for at, sound in parts:
        add(out, sound, at)
    return out


def add(track, sound, at, gain=1.0):
    a = max(int(at * SR), 0)
    b = min(a + len(sound), len(track))
    if b > a:
        track[a:b] += sound[:b - a] * gain


def knock():
    def hit():
        t = _t(0.25)
        return (np.sin(2 * np.pi * 110 * t) + 0.8 * _noise(0.25, 200, 1800)) * np.exp(-t * 28)
    return _norm(_place([(0, hit()), (0.38, hit()), (0.76, hit())], 1.3), 0.8)


def creak():
    t = _t(1.6)
    freq = 380 + 160 * np.sin(2 * np.pi * 0.7 * t) + 50 * _noise(1.6, 1, 25)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    grain = (np.sin(2 * np.pi * np.cumsum(28 + 18 * t) / SR) > 0.2).astype(float)
    return _norm(_band(np.sign(np.sin(phase)) * grain * np.sin(np.pi * t / 1.6), 300, 3000), 0.35)


def heartbeat():
    def thump(f):
        t = _t(0.22)
        return np.sin(2 * np.pi * f * t) * np.exp(-t * 20)
    beats = []
    for k in range(4):
        beats += [(k * 0.8, thump(55)), (k * 0.8 + 0.24, thump(45) * 0.7)]
    return _norm(_place(beats, 3.4), 0.85)


def thunder():
    t = _t(3.0)
    roll = _noise(3.0, 20, 300) * (0.6 + 0.4 * _noise(3.0, 1, 8)) * np.exp(-t * 1.1)
    crack = _noise(3.0, 500, 5000) * np.exp(-t * 14)
    return _norm(roll + 0.5 * crack, 0.85)


def footsteps():
    def step():
        t = _t(0.18)
        return (_noise(0.18, 80, 900) + np.sin(2 * np.pi * 70 * t)) * np.exp(-t * 25)
    return _norm(_place([(k * 0.55, step() * (0.5 + 0.12 * k)) for k in range(5)], 3.0), 0.6)


def whisper():
    t = _t(2.2)
    syllables = np.clip(np.sin(2 * np.pi * 3.3 * t + 3 * _noise(2.2, 0.5, 3)), 0, 1) ** 0.7
    return _norm(_noise(2.2, 1500, 6500) * syllables * np.sin(np.pi * t / 2.2), 0.28)


def phone():
    t = _t(0.8)
    ring = (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t)) * (np.sin(2 * np.pi * 22 * t) > 0)
    return _norm(_place([(0, ring), (1.1, ring)], 1.9), 0.3)


def boom():
    t = _t(2.2)
    sub = np.sin(2 * np.pi * np.cumsum(38 + 90 * np.exp(-t * 9)) / SR) * np.exp(-t * 2.2)
    return _norm(sub + 0.6 * _noise(2.2, 60, 2500) * np.exp(-t * 7), 0.95)


def riser():
    t = _t(1.8)
    up = t / 1.8
    tone = sum(np.sin(2 * np.pi * np.cumsum(f * (1 + 2.2 * up ** 2)) / SR) for f in (220, 233, 311))
    return _norm((tone / 3 + _noise(1.8, 800, 7000)) * up ** 3, 0.5)


def glitch():
    x = _noise(0.5, 200, 9000)
    gate = np.repeat(rng.integers(0, 2, 25), len(x) // 25 + 1)[:len(x)]
    return _norm(np.round(x * gate * 6) / 6, 0.4)


def drip():
    def drop():
        t = _t(0.12)
        return np.sin(2 * np.pi * np.cumsum(900 + 9000 * t) / SR) * np.exp(-t * 35)
    return _norm(_place([(0, drop()), (0.9, drop()), (1.55, drop())], 2.0), 0.3)


def wind():
    t = _t(3.0)
    gust = 0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * t)
    return _norm(_noise(3.0, 250, 1100) * gust * np.sin(np.pi * t / 3.0), 0.3)


EFFECTS = {f.__name__: f for f in (knock, creak, heartbeat, thunder, footsteps, whisper,
                                   phone, boom, riser, glitch, drip, wind)}


def score(sec):
    """Poori video ka daraavna music bed: bass drone + besure strings + hawa."""
    t = _t(sec)
    drone = sum(np.sin(2 * np.pi * f * t) for f in (41.2, 43.6, 61.7))
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.09 * t)
    strings = sum(np.sin(2 * np.pi * f * t + 2 * np.sin(2 * np.pi * v * t))
                  for f, v in ((311, 4.6), (330, 5.2), (466, 3.9)))
    grow = np.clip(t / sec, 0, 1) ** 2  # tension dheere dheere badhti hai
    return (_norm(drone * swell, 0.16) + _norm(strings, 0.05) * grow
            + _noise(sec, 150, 700) * 0.035)


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768


def write_wav(path, x):
    x = np.tanh(x * 1.1) / np.tanh(1.1) * 0.95  # soft limiter
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
