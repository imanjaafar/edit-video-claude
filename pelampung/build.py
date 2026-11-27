#!/usr/bin/env python3
"""Affiliate edit: pool hammock float, POV "max 100kg pun boleh tampung".

Landscape action-cam footage -> 1080x1920: footage band in the middle (panned to follow the
subject) over a blurred fill. The man's knee-to-waist mosaic is baked into assets/masked.mp4 by
bake.py (polygon from mask.py: MediaPipe pose track + hand-placed keys).

    python3 bake.py && python3 build.py && npx hyperframes check
"""
import json, math, sys, pathlib

ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT.parent / "fxlib"))
from hfx import FX, FONT_LINKS, esc, r3  # noqa: E402

SRC = "assets/masked.mp4"
BG_SRC = "assets/bg_blur.mp4"
SW, SH = 1920, 1072                      # source frame
FG_H = 1150
FG_W = round(SW * FG_H / SH)             # 2060
FG_TOP = 460
HOLD = 1.8                               # freeze on the last frame for the CTA

CUTS = [
    {"id": "hook",   "in": 8.30,  "out": 10.30, "cx": (0.52, 0.56), "mask": "auto"},
    {"id": "produk", "in": 18.30, "out": 21.20, "cx": (0.64, 0.60), "mask": None},
    {"id": "chill",  "in": 4.60,  "out": 7.80,  "cx": (0.54, 0.52), "mask": "auto"},
    {"id": "float",  "in": 13.00, "out": 15.40, "cx": (0.66, 0.62), "mask": "manual"},
    {"id": "end",    "in": 23.15, "out": 24.08, "cx": (0.47, 0.48), "mask": None},
]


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
    vids.append(f'<video id="bg-{i_}" class="clip bg" data-layout-allow-occlusion src="{BG_SRC}" data-start="{at}" data-duration="{dur}" data-media-start="{c["in"]}" '
                f'muted playsinline></video>')
    layers = (f'<video id="fg-{i_}" class="clip fgv" src="{SRC}" data-start="{at}" data-duration="{dur}" data-media-start="{c["in"]}" '
              f'data-has-audio="true" data-volume="0.55" data-fade-in="0.08" data-fade-out="0.08" playsinline></video>')
    vids.append(f'<div class="fgwrap" id="w-{i_}">{layers}</div>')
    js.append(f'tl.set("#w-{i_}", {{x: {x0}}}, {at});')
    js.append(f'tl.to("#w-{i_}", {{x: {x1}, duration: {dur}, ease: "sine.inOut"}}, {at});')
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
hold_html = (f'<img id="hold-bg" class="clip bg" data-layout-allow-occlusion src="assets/endframe_bg.jpg" alt="" data-start="{EDIT_END}" data-duration="{HOLD}" data-track-index="1" />'
             f'<img id="hold" class="clip" src="assets/endframe.jpg" alt="" data-start="{EDIT_END}" data-duration="{HOLD}" '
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
