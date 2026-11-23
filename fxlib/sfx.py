"""Synthesize the original sound-effect set used by fxlib (no samples, no licences).

    python3 fxlib/sfx.py fxlib/sfx
"""
import numpy as np, wave, sys, os
SR = 48000
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "sfx")
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)

def save(name, x):
    x = np.asarray(x, dtype=np.float64)
    peak = np.max(np.abs(x)) or 1
    x = x / peak * 0.89
    st = np.stack([x, x], 1)
    with wave.open(os.path.join(out, name + ".wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())

def t(d): return np.arange(int(SR * d)) / SR

def onepole_lp(x, fc):
    # time-varying one-pole low-pass, fc array or scalar
    fc = np.broadcast_to(fc, x.shape)
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.zeros_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a[i]) * x[i] + a[i] * s; y[i] = s
    return y

def bandish(x, lo, hi):
    return onepole_lp(x, hi) - onepole_lp(x, lo)

# whoosh: noise swept through band, swell then fade
d = 0.55; tt = t(d); n = rng.standard_normal(len(tt))
env = np.sin(np.pi * np.clip(tt / d, 0, 1)) ** 2.2
fc = 400 + 5200 * np.sin(np.pi * tt / d) ** 2
save("whoosh", bandish(n, fc * 0.35, fc) * env)

# swoosh fast (for 360 spin): two quick swells
d = 0.7; tt = t(d); n = rng.standard_normal(len(tt))
env = (np.sin(np.pi * np.clip(tt / 0.35, 0, 1)) ** 2) * 1.0 + (np.sin(np.pi * np.clip((tt - 0.3) / 0.4, 0, 1)) ** 2) * 0.8
fc = 600 + 4500 * np.abs(np.sin(2 * np.pi * tt / d))
save("swirl", bandish(n, fc * 0.4, fc) * env)

# pop: short sine with fast pitch drop
d = 0.14; tt = t(d)
f = 900 * np.exp(-tt * 28) + 380
ph = 2 * np.pi * np.cumsum(f) / SR
save("pop", np.sin(ph) * np.exp(-tt * 38) * (1 - np.exp(-tt * 2000)))

# ding: bell partials
d = 1.2; tt = t(d)
parts = [(1568, 1.0, 3.2), (3136 * 1.003, 0.45, 5), (4704 * 1.01, 0.25, 7), (2093, 0.3, 4)]
x = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt * k) for f, a, k in parts)
save("ding", x * (1 - np.exp(-tt * 3000)))

# impact / boom: low sine drop + noise thump
d = 0.9; tt = t(d)
f = 110 * np.exp(-tt * 5) + 38
ph = 2 * np.pi * np.cumsum(f) / SR
body = np.sin(ph) * np.exp(-tt * 4.5)
thump = onepole_lp(rng.standard_normal(len(tt)), 900) * np.exp(-tt * 30) * 2.5
save("impact", np.tanh(1.6 * (body + thump)))

# metal clang: inharmonic partials
d = 1.0; tt = t(d)
parts = [(523, 1.0, 5), (1371, 0.7, 7), (2217, 0.55, 9), (3010, 0.4, 12), (4130, 0.3, 15), (887, 0.5, 6)]
x = sum(a * np.sin(2 * np.pi * f * tt + i) * np.exp(-tt * k) for i, (f, a, k) in enumerate(parts))
hit = rng.standard_normal(len(tt)) * np.exp(-tt * 120) * 0.8
save("clang", x + hit)

# click (ratchet-ish): 3 quick clicks
d = 0.32; tt = t(d); x = np.zeros_like(tt)
for i, off in enumerate([0.0, 0.1, 0.2]):
    s = int(off * SR); L = int(0.03 * SR); tl = np.arange(L) / SR
    burst = bandish(rng.standard_normal(L), 1500, 7000) * np.exp(-tl * 260) + np.sin(2 * np.pi * 2400 * tl) * np.exp(-tl * 300) * 0.6
    x[s:s + L] += burst * (1 - 0.15 * i)
save("click", x)

# ka-ching: noise burst + two bright bells
d = 1.3; tt = t(d)
burst = bandish(rng.standard_normal(len(tt)), 2500, 9000) * np.exp(-tt * 25) * 0.7
def bell(f0, start):
    tl = np.clip(tt - start, 0, None); on = (tt >= start)
    return on * sum(a * np.sin(2 * np.pi * f0 * m * tl) * np.exp(-tl * k) for m, a, k in [(1, 1, 3.5), (2.01, 0.5, 5), (2.98, 0.3, 7)])
save("kaching", burst + 0.7 * bell(2637, 0.07) + 0.7 * bell(3520, 0.16))

# riser: noise + rising tone into the hook
d = 1.0; tt = t(d)
f = 200 + 1400 * (tt / d) ** 2
ph = 2 * np.pi * np.cumsum(f) / SR
env = (tt / d) ** 2.5
n = bandish(rng.standard_normal(len(tt)), 800 + 3000 * tt / d, 3000 + 6000 * tt / d)
save("riser", (0.5 * np.sin(ph) + n) * env)
# keytap: tiny bright click for typing
d = 0.05; tt = t(d)
x = bandish(rng.standard_normal(len(tt)), 2500, 9000) * np.exp(-tt * 180) + 0.5 * np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt * 250)
save("keytap", x)

# thud: soft low drop / landing
d = 0.35; tt = t(d)
f = 160 * np.exp(-tt * 14) + 55
ph = 2 * np.pi * np.cumsum(f) / SR
x = np.sin(ph) * np.exp(-tt * 12) + onepole_lp(rng.standard_normal(len(tt)), 600) * np.exp(-tt * 40) * 1.5
save("thud", np.tanh(1.4 * x))

# swipe: short airy swish for slides/scrolls
d = 0.3; tt = t(d); n = rng.standard_normal(len(tt))
env = np.sin(np.pi * np.clip(tt / d, 0, 1)) ** 1.6
fc = 1500 + 6000 * (tt / d)
save("swipe", bandish(n, fc * 0.5, fc) * env)

# send: rising two-note blip (message sent)
d = 0.28; tt = t(d)
x = np.where(tt < 0.1, np.sin(2 * np.pi * 880 * tt), np.sin(2 * np.pi * 1320 * tt)) * np.exp(-((tt % 0.1) * 18)) * (tt < 0.26)
save("send", x)

# strike: scratchy swipe for crossing things out
d = 0.22; tt = t(d)
x = bandish(rng.standard_normal(len(tt)), 1200, 5000) * np.exp(-((tt - 0.07) ** 2) / 0.003)
save("strike", x)
print("ok")
