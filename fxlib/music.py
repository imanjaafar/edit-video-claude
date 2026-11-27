"""Original background-music generator (no samples): a relaxed tropical strum loop.

    python3 fxlib/music.py out.wav --seconds 16 --bpm 96 --mood santai

Karplus-Strong plucked strings strum a I-vi-IV-V progression over a soft kick and shaker.
"""
import argparse, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(3)


def pluck(freq, dur, bright=0.5, decay=0.996):
    n = int(SR * dur)
    period = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, period)
    buf = np.convolve(buf, np.ones(3) / 3, mode="same") * (0.6 + 0.4 * bright)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = decay * 0.5 * (buf[i % period] + buf[(i + 1) % period])
    env = np.minimum(1, np.arange(n) / (SR * 0.003))
    return out * env


def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


CHORDS = {  # C major, ukulele-ish voicings (midi)
    "C": [67, 72, 76, 79], "Am": [69, 72, 76, 81], "F": [69, 72, 77, 81], "G": [67, 71, 74, 79],
    "Em": [67, 71, 76, 79], "Dm": [69, 74, 77, 81],
}
BASS = {"C": 48, "Am": 45, "F": 41, "G": 43, "Em": 40, "Dm": 38}


def render(seconds=16.0, bpm=96, prog=("C", "Am", "F", "G"), seed=3):
    global rng
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    total = int(SR * (seconds + 2))
    mix = np.zeros(total)

    def add(sig, t, gain):
        s = int(t * SR)
        e = min(total, s + len(sig))
        if s < total:
            mix[s:e] += sig[: e - s] * gain

    # island strum pattern per bar (8 eighths): D - D U - U D U
    pattern = [(0, "D", 1.0), (2, "D", 0.8), (3, "U", 0.55), (5, "U", 0.55), (6, "D", 0.75), (7, "U", 0.5)]
    bar = 4 * beat
    n_bars = int(np.ceil(seconds / bar)) + 1
    for b in range(n_bars):
        ch = prog[b % len(prog)]
        t0 = b * bar
        for step, direction, g in pattern:
            notes = CHORDS[ch] if direction == "D" else CHORDS[ch][::-1]
            for k, m in enumerate(notes):
                add(pluck(note(m), 1.2, bright=0.7 if direction == "U" else 0.5), t0 + step * beat / 2 + k * 0.012, 0.16 * g)
        # bass on 1 and 3
        for bt in (0, 2):
            f = note(BASS[ch])
            tt = np.arange(int(SR * beat * 1.6)) / SR
            add(np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.2) * np.minimum(1, tt / 0.01), t0 + bt * beat, 0.30)
        # soft kick on 1, 3
        for bt in (0, 2.5):
            tt = np.arange(int(SR * 0.3)) / SR
            ph = 2 * np.pi * np.cumsum(90 * np.exp(-tt * 18) + 45) / SR
            add(np.sin(ph) * np.exp(-tt * 14), t0 + bt * beat, 0.45)
        # shaker on every eighth, accent off-beats
        for e8 in range(8):
            tt = np.arange(int(SR * 0.07)) / SR
            nz = rng.standard_normal(len(tt))
            nz = np.diff(np.concatenate([[0], nz]))  # brighten
            add(nz * np.exp(-tt * 60) * (0.06 if e8 % 2 else 0.035), t0 + e8 * beat / 2, 1.0)

    mix = mix[: int(SR * seconds)]
    # gentle fade in/out
    fi, fo = int(SR * 0.4), int(SR * 1.2)
    mix[:fi] *= np.linspace(0, 1, fi)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.tanh(mix * 1.2)
    return mix / (np.max(np.abs(mix)) or 1) * 0.85


def save(path, x):
    st = np.stack([x, x], 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=16)
    ap.add_argument("--bpm", type=float, default=96)
    ap.add_argument("--prog", default="C,Am,F,G")
    a = ap.parse_args()
    save(a.out, render(a.seconds, a.bpm, tuple(a.prog.split(","))))
    print("wrote", a.out)
