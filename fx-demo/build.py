#!/usr/bin/env python3
"""Showcase of every fxlib effect on the stand-review footage, one after another,
each labelled with its name. Run:  python3 build.py && npx hyperframes check
"""
import sys, pathlib
ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT.parent / "fxlib"))
from hfx import FX, FONT_LINKS, extract_frames, palette_from_frame, waveform, r3  # noqa: E402

SRC = "assets/source.mp4"
VID = str(ROOT / SRC)
TOTAL = 46.8
SLOT = 2.42
T0 = 0.15

thumbs = [p.replace(str(ROOT) + "/", "") for p in
          extract_frames(VID, [1.0, 8.0, 12.5, 19.5, 26.0, 32.0, 39.0, 45.5], str(ROOT / "assets/thumbs"), 300)]
pal = palette_from_frame(str(ROOT / thumbs[5]), 5)
wave = waveform(VID, 16.0, 26.0, 70)

fx = FX(theme="pop")
names = []


def slot(i):
    return r3(T0 + i * SLOT)


def ms(t):  # footage plays straight through, so media time == output time
    return r3(t)


plan = [
    ("Kinetic Hook", lambda a: fx.kinetic_hook(a, ["STAND", "BESI 360°"], dur=SLOT)),
    ("Gravity Drop", lambda a: fx.gravity_drop(a, "confirm", "TAKKAN JATUH", dur=SLOT, size=130)),
    ("Giant Captions", lambda a: fx.giant_caption(a, "360°", "pusing.", dur=SLOT)),
    ("Prompt Bar", lambda a: fx.prompt_bar(a, "stand ipad yang tak goyang", label="CARI", dur=SLOT)),
    ("Storyboard Deck", lambda a: fx.storyboard_deck(a, thumbs[:5], dur=SLOT)),
    ("Icon Strike", lambda a: fx.icon_strike(a, [("🧴", "PLASTIK"), ("🪵", "KAYU"), ("📚", "BUKU")], word="bukan biasa-biasa.", dur=SLOT)),
    ("File Drop", lambda a: fx.file_drop(a, "review_stand.mp4", "00:46 · 1080×1920", thumb=thumbs[0], dur=SLOT)),
    ("NLE Timeline", lambda a: fx.nle_timeline(a, thumbs, wave, dur=SLOT, timecode_from=16.0)),
    ("Jiggle Delete", lambda a: fx.jiggle_delete(a, dur=SLOT)),
    ("Grade Slider", lambda a: fx.grade_slider(a, SRC, ms(a), dur=SLOT, before="ASAL", after="CERAH")),
    ("Eyedropper Grade", lambda a: fx.eyedropper_grade(a, SRC, ms(a), pal, dur=SLOT)),
    ("Film Look", lambda a: fx.film_look(a, SRC, ms(a), dur=SLOT, label="SINEMATIK")),
    ("Title Card", lambda a: fx.title_card(a, ["Kaki", "Adjust"], kicker="BAHAGIAN 2", dur=SLOT)),
    ("Playing Grid", lambda a: fx.playing_grid(a, SRC, [2, 9, 14, 20, 27, 40], dur=SLOT, label="SEMUA ANGLE")),
    ("Reel Feed", lambda a: fx.reel_feed(a, SRC, [5, 25, 41], ["@iman.review", "@iman.review", "@iman.review"],
                                          ["Stand iPad besi 360°", "Takkan jatuh!", "Link kat bawah 🛒"], dur=SLOT)),
    ("Video Card", lambda a: fx.video_card(a, SRC, 30.5, "Stand iPad Besi", "Review penuh · 46s", dur=SLOT)),
    ("Checklist", lambda a: fx.checklist(a, ["Besi tebal", "Anti-slip", "Pusing 360°", "Kaki adjust"],
                                         [a + 0.4, a + 0.9, a + 1.4, a + 1.9], dur=SLOT)),
    ("Comment CTA", lambda a: fx.comment_cta(a, "NAK", dur=SLOT)),
    ("Comment Drop", lambda a: fx.comment_drop(a, "NAK", dur=TOTAL - (T0 + 18 * SLOT))),
]

for i, (name, make) in enumerate(plan):
    a = slot(i)
    make(a)
    names.append((i + 1, name, a))

fx_css, fx_html, fx_js = fx.render()

tags = "\n".join(
    f'<div id="tag{i}" class="clip tag" data-start="{a}" data-duration="{SLOT if i < len(plan) else 2}" data-track-index="60">'
    f'<span>{i:02d}</span>{name.upper()}</div>' for i, name, a in names)
tag_js = "\n".join(f'tl.fromTo("#tag{i} span", {{scale: 0}}, {{scale: 1, duration: 0.25, ease: "back.out(3)"}}, {a});' for i, _, a in names)

doc = f"""<!doctype html>
<html lang="ms" data-resolution="portrait">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
{FONT_LINKS}
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#000; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; }}
#bg {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
.tag {{ position:absolute; left:0; right:0; bottom:120px; text-align:center; z-index:80; font-family:"Montserrat",sans-serif;
  font-weight:900; font-size:46px; color:#fff; letter-spacing:.06em; -webkit-text-stroke:10px #111; paint-order:stroke fill; }}
.tag span {{ display:inline-block; margin-right:16px; background:#ffe600; color:#111; -webkit-text-stroke:0; padding:4px 16px; border-radius:12px; }}
{fx_css}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1920" data-fps="30">
<video id="bg" class="clip" src="{SRC}" data-start="0" data-duration="{TOTAL}" data-media-start="0" data-has-audio="true" data-volume="0.35" data-track-index="0" playsinline></video>
{fx_html}
{tags}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{fx_js}
{tag_js}
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""
(ROOT / "index.html").write_text(doc)
print("fx-demo/index.html written:", len(plan), "effects,", len(fx.sounds), "sfx; palette", pal)
for i, n, a in names:
    print(f"  {i:02d} {n:18s} @ {a:5.2f}s")
