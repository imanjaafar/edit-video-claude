#!/usr/bin/env python3
"""Affiliate edit: pool hammock float, POV "max 100kg pun boleh tampung".

Landscape action-cam footage -> 1080x1920: footage band in the middle (panned to follow the
subject) over a blurred fill. The man's knee-to-waist area is covered by a mosaic copy of the
footage clipped to a polygon that follows his hips/knees (MediaPipe pose track in
data/pose_track.json, plus hand-placed keys where pose detection failed).

    python3 build.py && npx hyperframes check
"""
import json, math, sys, pathlib

ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT.parent / "fxlib"))
from hfx import FX, FONT_LINKS, esc, r3  # noqa: E402

SRC = "assets/source.mp4"
SW, SH = 1920, 1072                      # source frame
FG_H = 1150
FG_W = round(SW * FG_H / SH)             # 2060
FG_TOP = 460
HOLD = 1.2                               # freeze on the last frame for the CTA

CUTS = [
    {"id": "hook",   "in": 8.80,  "out": 10.85, "cx": (0.52, 0.56), "mask": "auto"},
    {"id": "produk", "in": 18.30, "out": 21.20, "cx": (0.64, 0.60), "mask": None},
    {"id": "chill",  "in": 4.60,  "out": 7.80,  "cx": (0.54, 0.52), "mask": "auto"},
    {"id": "float",  "in": 13.00, "out": 15.40, "cx": (0.66, 0.62), "mask": "manual"},
    {"id": "end",    "in": 22.70, "out": 24.10, "cx": (0.55, 0.55), "mask": None},
]

# hand-placed keys where pose detection failed: t -> (waist x,y), (knee x,y)  [normalised source coords]
MANUAL = {
    13.0: ((0.64, 0.55), (0.99, 0.82)),
    13.3: ((0.62, 0.47), (1.00, 0.80)),
    13.6: ((0.59, 0.49), (0.94, 0.71)),
    13.9: ((0.56, 0.52), (0.89, 0.68)),
    14.2: ((0.54, 0.49), (0.85, 0.62)),
    14.5: ((0.53, 0.52), (0.80, 0.61)),
    14.8: ((0.50, 0.54), (0.77, 0.59)),
    15.1: ((0.55, 0.54), (0.78, 0.54)),
    15.4: ((0.62, 0.56), (0.82, 0.56)),
}

t = 0.0
for c in CUTS:
    c["at"], c["dur"] = r3(t), r3(c["out"] - c["in"])
    t += c["dur"]
EDIT_END = r3(t)
TOTAL = r3(t + HOLD)


def o(src):
    for c in CUTS:
        if c["in"] - 1e-6 <= src <= c["out"] + 1e-6:
            return r3(c["at"] + src - c["in"])
    raise ValueError(src)


# ------------------------------------------------------------------ mask geometry
def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cross(o_, a, b):
        return (a[0] - o_[0]) * (b[1] - o_[1]) - (a[1] - o_[1]) * (b[0] - o_[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def radial(poly, n=24):
    """resample a convex polygon to n vertices at fixed angles (so GSAP can tween between shapes)"""
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        dx, dy = math.cos(a), math.sin(a)
        best = 0
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            ex, ey = q[0] - p[0], q[1] - p[1]
            den = dx * ey - dy * ex
            if abs(den) < 1e-9:
                continue
            s = ((p[0] - cx) * ey - (p[1] - cy) * ex) / den
            u = ((p[0] - cx) * dy - (p[1] - cy) * dx) / den
            if s > 0 and -1e-6 <= u <= 1 + 1e-6:
                best = max(best, s)
        out.append((cx + dx * best, cy + dy * best))
    return out


def blob(points, r, n_circle=14):
    pts = []
    for (x, y) in points:
        for k in range(n_circle):
            a = 2 * math.pi * k / n_circle
            pts.append((round(x + r * math.cos(a), 1), round(y + r * math.sin(a), 1)))
    return radial(hull(pts))


def poly_css(poly):
    return "polygon(" + ",".join(f"{x / SW * 100:.2f}% {y / SH * 100:.2f}%" for x, y in poly) + ")"


TRACK = {float(k): v for k, v in json.loads((ROOT / "data/pose_track.json").read_text()).items()}


def auto_points(tt):
    """hips/knees in source px at time tt (linear fill + 3-tap smoothing)"""
    def raw(t_):
        ks = sorted(TRACK)
        if t_ in TRACK:
            p = TRACK[t_]
        else:
            lo = max([k for k in ks if k < t_], default=None)
            hi = min([k for k in ks if k > t_], default=None)
            if lo is None or hi is None:
                p = TRACK[lo if hi is None else hi]
            else:
                w = (t_ - lo) / (hi - lo)
                p = {j: [TRACK[lo][j][0] * (1 - w) + TRACK[hi][j][0] * w, TRACK[lo][j][1] * (1 - w) + TRACK[hi][j][1] * w]
                     for j in ("lhip", "rhip", "lknee", "rknee")}
        return {j: (p[j][0] * SW, p[j][1] * SH) for j in ("lhip", "rhip", "lknee", "rknee")}
    taps = [raw(round(tt + d, 1)) for d in (-0.1, 0.0, 0.1)]
    return {j: (sum(tp[j][0] for tp in taps) / 3, sum(tp[j][1] for tp in taps) / 3) for j in taps[0]}


def auto_poly(tt):
    p = auto_points(tt)
    hip = ((p["lhip"][0] + p["rhip"][0]) / 2, (p["lhip"][1] + p["rhip"][1]) / 2)
    knee = ((p["lknee"][0] + p["rknee"][0]) / 2, (p["lknee"][1] + p["rknee"][1]) / 2)
    L = math.dist(hip, knee) or 100
    up = (hip[0] + (hip[0] - knee[0]) * 0.28, hip[1] + (hip[1] - knee[1]) * 0.28 - L * 0.12)   # toward the waist
    kx = [(k[0] + (k[0] - h[0]) * 0.12, k[1] + (k[1] - h[1]) * 0.12) for h, k in ((p["lhip"], p["lknee"]), (p["rhip"], p["rknee"]))]
    return blob([p["lhip"], p["rhip"], up, p["lknee"], p["rknee"], *kx], max(70, L * 0.36))


def manual_poly(tt):
    ks = sorted(MANUAL)
    lo = max([k for k in ks if k <= tt + 1e-6], default=ks[0])
    hi = min([k for k in ks if k >= tt - 1e-6], default=ks[-1])
    w = 0 if hi == lo else (tt - lo) / (hi - lo)
    (wx, wy), (kx, ky) = [((MANUAL[lo][i][0] * (1 - w) + MANUAL[hi][i][0] * w) * SW,
                           (MANUAL[lo][i][1] * (1 - w) + MANUAL[hi][i][1] * w) * SH) for i in (0, 1)]
    L = math.hypot(kx - wx, ky - wy)
    ext = (kx + (kx - wx) * 0.1, ky + (ky - wy) * 0.1)
    back = (wx - (kx - wx) * 0.08, wy - (ky - wy) * 0.08 - L * 0.05)
    return blob([back, (wx, wy), ((wx + kx) / 2, (wy + ky) / 2), (kx, ky), ext], max(80, L * 0.30))


# ------------------------------------------------------------------ composition
fx = FX(theme="pop")
captions = []   # (id, start, dur, html, top)


def cap(text, at, dur, top=210, size=60, hl=()):
    cid = f"cap{len(captions)}"
    words = " ".join(f'<span class="hl">{esc(w)}</span>' if w in hl else esc(w) for w in text.split(" "))
    captions.append((cid, r3(at), r3(dur), words, top, size))


vids, js, sfx = [], [], []
for c in CUTS:
    i_, at, dur = c["id"], c["at"], c["dur"]
    x0 = r3(540 - c["cx"][0] * FG_W)
    x1 = r3(540 - c["cx"][1] * FG_W)
    clamp = lambda v: max(1080 - FG_W, min(0, v))  # noqa: E731
    x0, x1 = clamp(x0), clamp(x1)
    vids.append(f'<video id="bg-{i_}" class="clip bg" data-layout-allow-occlusion src="{SRC}" data-start="{at}" data-duration="{dur}" data-media-start="{c["in"]}" '
                f'muted playsinline data-color-grading=\'{{"effects":{{"blur":1}},"adjust":{{"exposure":-0.35,"saturation":0.1}}}}\'></video>')
    layers = (f'<video id="fg-{i_}" class="clip fgv" src="{SRC}" data-start="{at}" data-duration="{dur}" data-media-start="{c["in"]}" '
              f'data-has-audio="true" data-volume="0.55" data-fade-in="0.08" data-fade-out="0.08" playsinline></video>')
    if c["mask"]:
        layers += (f'<video id="mk-{i_}" class="clip fgv mosaic" src="{SRC}" data-start="{at}" data-duration="{dur}" data-media-start="{c["in"]}" '
                   f'muted playsinline data-color-grading=\'{{"effects":{{"pixelate":0.78}}}}\'></video>')
    vids.append(f'<div class="fgwrap" id="w-{i_}">{layers}</div>')
    js.append(f'tl.set("#w-{i_}", {{x: {x0}}}, {at});')
    js.append(f'tl.to("#w-{i_}", {{x: {x1}, duration: {dur}, ease: "sine.inOut"}}, {at});')
    if c["mask"]:
        step = 0.1
        n = int(round(dur / step))
        for k in range(n + 1):
            st = round(c["in"] + k * step, 2)
            if st > c["out"]:
                st = c["out"]
            poly = auto_poly(round(st, 1)) if c["mask"] == "auto" else manual_poly(st)
            if k == 0:
                js.append(f'tl.set("#mk-{i_}", {{clipPath: "{poly_css(poly)}"}}, {at});')
            else:
                js.append(f'tl.to("#mk-{i_}", {{clipPath: "{poly_css(poly)}", duration: {step}, ease: "none"}}, {r3(at + (k - 1) * step)});')
    if c is not CUTS[0]:
        sfx.append(("whoosh", r3(at - 0.18), 0.22))
        js.append(f'tl.fromTo("#w-{i_}", {{scale: 1.06}}, {{scale: 1, duration: 0.35, ease: "power2.out", immediateRender: false}}, {at});')

# ---- story --------------------------------------------------------------------
H, P, C, F, E = CUTS
fx.kinetic_hook(H["at"] + 0.05, ["POV:", "100KG PUN", "BOLEH TAMPUNG"], dur=H["dur"] - 0.05, top=66, size=96)
fx.giant_caption(P["at"] + 0.1, "MAX 100KG", "tetap steady.", dur=P["dur"] - 0.15, top=130, size=118)
cap("baring je… terus lupa dunia 🫠", C["at"] + 0.1, 1.6, hl=("lupa", "dunia"))
cap("takde rasa nak tenggelam langsung 👌", C["at"] + 1.7, C["dur"] - 1.75, hl=("tenggelam",))
fx.gravity_drop(F["at"] + 0.05, "rasa macam", "CUTI-CUTI", dur=F["dur"] - 0.1, top=150, size=150)
fx.comment_cta(E["at"] + 0.05, "NAK", reply="Link kat bawah ya 🛒", replier="admin", dur=TOTAL - E["at"] - 0.05, top=150)
cap("pelampung hammock 🛒 link kat bawah", EDIT_END - 0.6, TOTAL - EDIT_END + 0.6, top=1630, size=50, hl=("link",))

for name, at, vol in sfx:
    fx.sound(name, at, vol)
for c_ in captions:
    js.append(f'tl.fromTo("#{c_[0]} .ci", {{y: 24, opacity: 0, scale: 0.92}}, {{y: 0, opacity: 1, scale: 1, duration: 0.25, ease: "back.out(2)"}}, {c_[1]});')
    fx.sound("pop", c_[1], 0.3)
fx_css, fx_html, fx_js = fx.render()

cap_html = "\n".join(
    f'<div id="{cid}" class="clip cap" data-start="{s}" data-duration="{d}" data-track-index="50" style="top:{top}px">'
    f'<div class="ci" style="font-size:{size}px">{inner}</div></div>' for cid, s, d, inner, top, size in captions)

last = CUTS[-1]
hold_html = (f'<img id="hold" class="clip" src="assets/endframe.jpg" alt="" data-start="{EDIT_END}" data-duration="{HOLD}" '
             f'data-track-index="2" style="position:absolute;left:0;top:{FG_TOP}px;width:{FG_W}px;height:{FG_H}px;'
             f'transform:translateX({r3(max(1080 - FG_W, min(0, 540 - last["cx"][1] * FG_W)))}px)" />')
music = f'<audio id="music" class="clip" src="assets/music.wav" data-start="0" data-duration="{TOTAL}" data-volume="0.32" data-fade-out="0.8" data-track-index="60"></audio>'

doc = f"""<!doctype html>
<html lang="ms" data-resolution="portrait">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
{FONT_LINKS}
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#0b1d2a; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; font-family:"Montserrat",sans-serif; }}
.bg {{ position:absolute; left:50%; top:0; height:1920px; width:{round(SW * 1920 / SH)}px; margin-left:-{round(SW * 1920 / SH) / 2}px; object-fit:cover; }}
.fgwrap {{ position:absolute; left:0; top:{FG_TOP}px; width:{FG_W}px; height:{FG_H}px; transform-origin:{FG_W / 2}px 50%; }}
.fgv {{ position:absolute; inset:0; width:100%; height:100%; object-fit:fill; }}
.fgband {{ position:absolute; left:0; right:0; top:{FG_TOP}px; height:{FG_H}px; box-shadow:0 0 0 3px rgba(255,255,255,.85), 0 20px 60px rgba(0,0,0,.45);
  pointer-events:none; z-index:5; }}
.cap {{ position:absolute; left:40px; right:40px; display:flex; justify-content:center; z-index:20; }}
.ci {{ text-align:center; font-weight:800; color:#fff; line-height:1.15; padding:14px 26px; border-radius:22px;
  background:rgba(0,0,0,.42); text-shadow:0 2px 8px rgba(0,0,0,.35); }}
.ci .hl {{ color:#ffe600; }}
{fx_css}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1920" data-fps="30">
{chr(10).join(vids)}
{hold_html}
<div class="fgband"></div>
{fx_html}
{cap_html}
{music}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
{fx_js}
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""
(ROOT / "index.html").write_text(doc)
(ROOT / "edl.json").write_text(json.dumps({"total": TOTAL, "cuts": [{k: c[k] for k in ("id", "in", "out", "at", "dur", "mask")} for c in CUTS]}, indent=1))
print(f"index.html: {len(CUTS)} cuts, total {TOTAL}s, {len(fx.sounds)} sfx")
