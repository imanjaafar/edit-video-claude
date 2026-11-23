#!/usr/bin/env python3
"""Generate index.html (HyperFrames composition) from cuts.json + the edit plan below.

All times in CAPTIONS / BADGES / SFX are SOURCE times (seconds in the original
recording). They are mapped onto the edited timeline automatically, so changing a
cut in cuts.json moves everything that belongs to it.

    python3 build.py && npx hyperframes check
"""
import json, html, pathlib

ROOT = pathlib.Path(__file__).parent
CUTS = json.loads((ROOT / "cuts.json").read_text())
SRC = "assets/source.mp4"
W, H, FPS = 1080, 1920, 30

# ---- edited timeline ---------------------------------------------------------
t = 0.0
for c in CUTS:
    c["at"] = round(t, 3)
    c["dur"] = round(c["out"] - c["in"], 3)
    t += c["dur"]
TOTAL = round(t, 3)
HOLD = 0.8  # freeze the last frame so the CTA can be read before the loop
END = round(TOTAL + HOLD, 3)


def o(src):
    """source time -> edited-timeline time"""
    for c in CUTS:
        if c["in"] - 1e-6 <= src <= c["out"] + 1e-6:
            return round(c["at"] + src - c["in"], 3)
    raise ValueError(f"source time {src} falls inside a removed part")


def seg_end(src):
    for c in CUTS:
        if c["in"] - 1e-6 <= src <= c["out"] + 1e-6:
            return round(c["at"] + c["dur"], 3)


# ---- captions: (src_start, text, highlighted words) ---------------------------
# A caption stays up until the next one starts (or its segment ends).
CAPTIONS = [
    (7.16, "YA ALLAH,", []),
    (7.60, "FUNCTION WEH!", ["FUNCTION"]),
    (8.36, "BOLEH PUSING-PUSING", ["PUSING-PUSING"]),
    (0.00, "BUAT KERJA", []),
    (0.52, "PAKAI iPAD KE,", ["iPAD"]),
    (1.38, "PAKAI TABLET KE,", ["TABLET"]),
    (2.30, "MACAM IMEL KAN?", []),
    (3.30, "KORANG TENGOK NI", []),
    (4.25, "IMEL PUNYA", []),
    (5.08, "STAND iPAD", ["STAND"]),
    (5.94, "ATAU TABLET NI", []),
    (9.66, "LEPAS TU MATERIAL DIA", []),
    (11.06, "BUKAN MATERIAL", []),
    (11.62, "BIASA-BIASA", []),
    (12.18, "MATERIAL BESI TEBAL TAU!", ["BESI", "TEBAL"]),
    (14.78, "SO BILA KITA", []),
    (15.82, "LETAK iPAD KE TABLET", []),
    (16.96, "DIA TAKKAN JATUH!", ["TAKKAN", "JATUH!"]),
    (17.68, "LEPAS TU KAT BAWAH NI", []),
    (18.68, "DIA ADA", []),
    (19.34, "ANTI-SLIP", ["ANTI-SLIP"]),
    (22.70, "LETAK JE MACAM NI", []),
    (23.66, "HAA, NAMPAK TAK?", []),
    (25.08, "BOLEH PUSING-PUSING", ["PUSING-PUSING"]),
    (26.02, "LAGI TU", []),
    (26.54, "360 DARJAH!", ["360"]),
    (27.75, "HAA,", []),
    (28.30, "SENANG NAK BUAT KERJA", ["SENANG"]),
    (30.34, "DIA PUNYA KAKI KAN", ["KAKI"]),
    (31.30, "KITA BOLEH ADJUST", ["ADJUST"]),
    (32.54, "NAK TENGOK iPAD MACAM MANA", []),
    (37.30, "KALAU TENGOK MOVIE KE,", ["MOVIE"]),
    (38.40, "NAK BUAT KERJA KE,", ["KERJA"]),
    (39.32, "MEMANG OKAY SANGAT-SANGAT", ["OKAY"]),
    (40.80, "PAKAI JE STAND MACAM NI", []),
    (44.19, "SIAPA NAK NI", []),
    (44.78, "BOLEH GRAB KAT LINK BAWAH", ["LINK"]),
    (45.76, "HARGA MURAH SANGAT!", ["MURAH"]),
]

# ---- badges / callouts: (id, src_start, src_end, html, style class) ----------
BADGES = [
    ("b-besi", 12.40, 14.03, '<span class="shine"></span><span class="ico">🔩</span>BESI TEBAL', "steel"),
    ("b-jatuh", 17.20, 20.28, '<span class="ico">✅</span>TAKKAN JATUH', "green"),
    ("b-slip", 19.36, 20.28, '<span class="ico">🛡️</span>ANTI-SLIP', "yellow"),
    ("b-adjust", 31.95, 33.84, '<span class="ico">📐</span>BOLEH ADJUST', "yellow"),
    ("b-movie", 37.85, 42.05, '<span class="ico">🎬</span>MOVIE', "chip"),
    ("b-kerja", 38.65, 42.05, '<span class="ico">💻</span>KERJA', "chip"),
    ("b-murah", 45.90, 46.80, '<span class="ico">💸</span>MURAH!', "red"),
]

# ---- sound effects: (file, src_time, volume) ---------------------------------
SFX = [
    ("impact", 7.13, 0.55),
    ("whoosh", None, 0.45),   # placed at the hook -> intro cut (computed below)
    ("clang", 12.40, 0.35),
    ("ding", 17.20, 0.35),
    ("pop", 19.36, 0.55),
    ("swirl", 26.45, 0.45),
    ("click", 31.95, 0.55),
    ("pop", 37.85, 0.45),
    ("pop", 38.65, 0.45),
    ("whoosh", None, 0.35),   # into the CTA (computed below)
    ("pop", 44.80, 0.45),
    ("kaching", 45.90, 0.45),
]
SFX_LEN = {"impact": 0.9, "whoosh": 0.55, "clang": 1.0, "ding": 1.2, "pop": 0.14,
           "swirl": 0.7, "click": 0.32, "kaching": 1.3, "riser": 1.0}

# Video framing per cut: (scale, y-shift px). Alternating punch-ins hide jump cuts.
FRAMING = {
    "hook": (1.14, 40), "intro": (1.0, 0), "besi": (1.08, 30), "jatuh": (1.0, 0),
    "letak": (1.1, -40), "spin360": (1.0, 0), "kaki": (1.08, -30), "guna": (1.0, 0),
    "cta": (1.06, 0),
}


def caption_html():
    caps = []
    seq = sorted(CAPTIONS, key=lambda c: o(c[0]))
    for i, (src, text, hl) in enumerate(seq):
        start = o(src)
        end = seg_end(src)
        if i + 1 < len(seq):
            end = min(end, o(seq[i + 1][0]))
        else:
            end = END
        words = []
        for wd in text.split(" "):
            cls = ' class="hl"' if wd in hl else ""
            words.append(f"<span{cls}>{html.escape(wd)}</span>")
        caps.append((f"cap{i}", start, round(end - start, 3), " ".join(words)))
    return caps


def main():
    caps = caption_html()
    # computed sfx times
    hook = CUTS[0]
    cta = next(c for c in CUTS if c["id"] == "cta")
    sfx = []
    for name, src, vol in SFX:
        if src is None:
            at = (hook["at"] + hook["dur"] - 0.28) if not any(s[0] == "whoosh" for s in sfx) else (cta["at"] - 0.3)
        else:
            at = o(src)
        sfx.append((name, round(max(at, 0), 3), vol))

    vids = []
    for c in CUTS:
        vids.append(
            f'      <div class="vwrap" id="w-{c["id"]}"><video id="v-{c["id"]}" class="clip src" src="{SRC}" '
            f'data-start="{c["at"]}" data-duration="{c["dur"]}" data-media-start="{c["in"]}" '
            f'data-has-audio="true" data-fade-in="0.015" data-fade-out="0.03" data-track-index="0" playsinline></video></div>'
        )
    cap_els = [
        f'      <div id="{cid}" class="clip cap" data-start="{s}" data-duration="{d}" data-track-index="2"><div class="capin">{inner}</div></div>'
        for cid, s, d, inner in caps
    ]
    badge_els = []
    for bid, a, b, inner, kind in BADGES:
        s, e = o(a), (END if b >= CUTS[-1]["out"] - 1e-6 else o(b))
        badge_els.append(
            f'      <div id="{bid}" class="clip badge {kind}" data-start="{s}" data-duration="{round(e - s, 3)}" data-track-index="3"><div class="bin">{inner}</div></div>'
        )
    sfx_els = [
        f'      <audio id="sfx{i}" class="clip" src="assets/sfx/{n}.wav" data-start="{at}" data-duration="{SFX_LEN[n]}" data-volume="{v}" data-track-index="{5 + i % 3}"></audio>'
        for i, (n, at, v) in enumerate(sfx)
    ]

    hook_end = hook["dur"]
    spin_at = o(26.50)
    cta_at = cta["at"]

    gsap = []
    # framing per cut (set at each cut start so seeking anywhere is correct)
    for c in CUTS:
        sc, y = FRAMING.get(c["id"], (1.0, 0))
        gsap.append(f'tl.set("#w-{c["id"]}", {{scale: {sc}, y: {y}}}, 0);')
    # hook: punch-in settle + micro shake
    gsap.append('tl.fromTo("#w-hook", {scale: 1.3}, {scale: 1.14, duration: 0.35, ease: "power3.out"}, 0);')
    gsap.append('tl.fromTo("#w-hook", {x: 0}, {x: 0, keyframes: {x: [0, -14, 12, -8, 6, 0]}, duration: 0.3, ease: "none"}, 0.02);')
    # hook title
    gsap.append('tl.fromTo("#hooktitle .l1", {scale: 2.2, opacity: 0}, {scale: 1, opacity: 1, duration: 0.3, ease: "back.out(2.2)"}, 0.02);')
    gsap.append('tl.fromTo("#hooktitle .l2", {y: 60, opacity: 0}, {y: 0, opacity: 1, duration: 0.3, ease: "back.out(2)"}, 0.35);')
    gsap.append(f'tl.to("#hooktitle", {{scale: 1.06, duration: 0.6, yoyo: true, repeat: 2, ease: "sine.inOut"}}, 0.7);')
    gsap.append(f'tl.to("#hooktitle", {{opacity: 0, y: -40, duration: 0.2, ease: "power2.in"}}, {hook_end - 0.2});')
    # flash on hook -> intro cut
    gsap.append(f'tl.fromTo("#flash", {{opacity: 0.85}}, {{opacity: 0, duration: 0.25, ease: "power2.out", immediateRender: false}}, {hook_end});')
    gsap.append(f'tl.fromTo("#w-intro", {{scale: 1.12}}, {{scale: 1.0, duration: 0.4, ease: "power3.out", immediateRender: false}}, {hook_end});')
    # captions pop
    for cid, s, d, _ in caps:
        gsap.append(f'tl.fromTo("#{cid} .capin", {{scale: 0.6, opacity: 0, y: 20}}, {{scale: 1, opacity: 1, y: 0, duration: 0.16, ease: "back.out(2.5)"}}, {s});')
    # badges
    for bid, a, b, _, kind in BADGES:
        s, e = o(a), (END if b >= CUTS[-1]["out"] - 1e-6 else o(b))
        gsap.append(f'tl.fromTo("#{bid} .bin", {{scale: 0, rotation: -12, opacity: 0}}, {{scale: 1, rotation: 0, opacity: 1, duration: 0.35, ease: "back.out(2.4)"}}, {s});')
        if e - s > 1.0:
            gsap.append(f'tl.to("#{bid} .bin", {{scale: 0.85, opacity: 0, duration: 0.15, ease: "power2.in"}}, {round(e - 0.15, 3)});')
    gsap.append(f'tl.fromTo("#b-besi .shine", {{x: -500}}, {{x: 700, duration: 0.7, ease: "power2.inOut"}}, {o(12.6)});')
    # 360 spinner
    gsap.append(f'tl.fromTo("#spin360", {{scale: 0, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.3, ease: "back.out(2)"}}, {spin_at});')
    gsap.append(f'tl.fromTo("#spin360 .ring", {{rotation: 0}}, {{rotation: 720, duration: 1.1, ease: "power2.inOut"}}, {spin_at});')
    gsap.append(f'tl.to("#spin360", {{scale: 0.8, opacity: 0, duration: 0.2}}, {round(o(27.62) - 0.2, 3)});')
    # CTA arrow bounce
    gsap.append(f'tl.fromTo("#ctabox", {{y: 120, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35, ease: "back.out(2)"}}, {o(44.78)});')
    gsap.append(f'tl.to("#ctabox .arrow", {{y: 26, duration: 0.25, yoyo: true, repeat: 11, ease: "sine.inOut"}}, {o(44.95)});')
    gsap.append(f'tl.fromTo("#w-cta", {{scale: 1.0}}, {{scale: 1.1, duration: {cta["dur"]}, ease: "none"}}, {cta_at});')

    spin_dur = round(o(27.62) - spin_at, 3)
    cta_dur = round(END - o(44.78), 3)

    doc = TEMPLATE.format(
        W=W, H=H, TOTAL=END, FPS=FPS, HOLD_AT=TOTAL, HOLD=HOLD,
        videos="\n".join(vids), captions="\n".join(cap_els), badges="\n".join(badge_els),
        sfx="\n".join(sfx_els), gsap="\n      ".join(gsap), hook_end=hook_end,
        spin_at=spin_at, spin_dur=spin_dur, cta_at=o(44.78), cta_dur=cta_dur,
    )
    (ROOT / "index.html").write_text(doc)
    edl = [{k: c[k] for k in ("id", "in", "out", "at", "dur", "text")} for c in CUTS]
    (ROOT / "edl.json").write_text(json.dumps({"total": END, "cuts": edl, "sfx": sfx}, indent=1, ensure_ascii=False))
    print(f"index.html written - {len(CUTS)} cuts, {len(caps)} captions, {len(sfx)} sfx, total {END}s (incl. {HOLD}s end hold)")


TEMPLATE = """<!doctype html>
<html lang="ms" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@800;900&display=block" rel="stylesheet" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root {{
        --ink: #ffffff;
        --stroke: #111111;
        --hl: #ffe600;
        --accent: #ff3b5c;
        --font-display: "Montserrat", "Inter", sans-serif;
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: var(--font-display); }}
      .vwrap {{ position: absolute; inset: 0; transform-origin: 50% 38%; }}
      .vwrap video {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
      #flash {{ position: absolute; inset: 0; background: #fff; opacity: 0; pointer-events: none; z-index: 5; }}

      /* captions */
      .cap {{ position: absolute; left: 60px; right: 60px; top: 1150px; display: flex; justify-content: center; z-index: 10; }}
      .capin {{ text-align: center; font-weight: 900; font-size: 84px; line-height: 1.05; letter-spacing: -0.01em;
               color: var(--ink); -webkit-text-stroke: 14px var(--stroke); paint-order: stroke fill;
               text-shadow: 0 8px 18px rgba(0,0,0,0.45); text-transform: none; }}
      .capin .hl {{ color: var(--hl); }}

      /* hook title */
      #hooktitle {{ position: absolute; left: 0; right: 0; top: 170px; text-align: center; z-index: 12; }}
      #hooktitle .l1 {{ display: inline-block; background: var(--accent); color: #fff; font-weight: 900; font-size: 74px;
                       padding: 14px 34px; border-radius: 22px; transform: rotate(-2deg); box-shadow: 0 10px 0 #a3132e; }}
      #hooktitle .l2 {{ display: block; margin-top: 26px; color: var(--hl); font-weight: 900; font-size: 92px;
                       -webkit-text-stroke: 16px var(--stroke); paint-order: stroke fill; }}

      /* badges */
      .badge {{ position: absolute; left: 0; right: 0; top: 190px; display: flex; justify-content: center; z-index: 11; }}
      .bin {{ position: relative; overflow: hidden; display: inline-flex; align-items: center; gap: 18px; font-weight: 900; font-size: 64px;
              padding: 18px 38px; border-radius: 999px; border: 6px solid #111; box-shadow: 0 10px 0 #111; }}
      .bin .ico {{ font-size: 60px; line-height: 1; }}
      .steel .bin {{ background: linear-gradient(180deg, #f4f6f8, #aeb6bf 55%, #7d8791); color: #111; }}
      .green .bin {{ background: #22c55e; color: #fff; -webkit-text-stroke: 0; }}
      .yellow .bin {{ background: var(--hl); color: #111; }}
      .red .bin {{ background: var(--accent); color: #fff; }}
      #b-slip {{ top: 330px; }}
      #b-jatuh {{ top: 190px; }}
      .chip .bin {{ background: #fff; color: #111; font-size: 56px; padding: 14px 30px; }}
      #b-movie {{ justify-content: flex-start; padding-left: 70px; }}
      #b-kerja {{ justify-content: flex-end; padding-right: 70px; }}
      .shine {{ position: absolute; top: -20px; bottom: -20px; width: 90px; background: linear-gradient(90deg, transparent, rgba(255,255,255,0.95), transparent);
                transform: skewX(-20deg); }}

      /* 360 */
      #spin360 {{ position: absolute; left: 50%; top: 150px; width: 300px; height: 300px; margin-left: -150px; z-index: 11; }}
      #spin360 .ring {{ position: absolute; inset: 0; }}
      #spin360 .num {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
                      font-weight: 900; font-size: 92px; color: #fff; -webkit-text-stroke: 12px #111; paint-order: stroke fill; }}

      /* CTA */
      #ctabox {{ position: absolute; left: 0; right: 0; top: 1420px; display: flex; flex-direction: column; align-items: center; z-index: 12; }}
      #ctabox .pill {{ background: var(--hl); color: #111; font-weight: 900; font-size: 60px; padding: 16px 40px; border-radius: 999px;
                      border: 6px solid #111; box-shadow: 0 10px 0 #111; }}
      #ctabox .arrow {{ margin-top: 18px; font-size: 90px; line-height: 1; color: #fff; -webkit-text-stroke: 10px #111; paint-order: stroke fill; font-weight: 900; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}" data-fps="{FPS}">
{videos}
      <div class="vwrap" id="w-hold" style="transform: scale(1.1)"><img id="endframe" class="clip" src="assets/endframe.jpg" data-start="{HOLD_AT}" data-duration="{HOLD}" data-track-index="1" alt="" style="width:100%;height:100%;object-fit:cover;display:block" /></div>
      <div id="flash"></div>
      <div id="hooktitle" class="clip" data-start="0" data-duration="{hook_end}" data-track-index="4">
        <div class="l1">STAND iPAD BESI 🔥</div>
        <div class="l2">PUSING 360°!</div>
      </div>
      <div id="spin360" class="clip" data-start="{spin_at}" data-duration="{spin_dur}" data-track-index="4">
        <svg class="ring" viewBox="0 0 300 300">
          <circle cx="150" cy="150" r="128" fill="rgba(0,0,0,0.35)" stroke="#111" stroke-width="26" />
          <path d="M150 22 A128 128 0 1 1 30 105" fill="none" stroke="#ffe600" stroke-width="18" stroke-linecap="round" />
          <path d="M8 100 L34 132 L58 92 Z" fill="#ffe600" stroke="#111" stroke-width="4" />
        </svg>
        <div class="num">360°</div>
      </div>
      <div id="ctabox" class="clip" data-start="{cta_at}" data-duration="{cta_dur}" data-track-index="4">
        <div class="pill">🛒 GRAB KAT LINK BAWAH</div>
        <div class="arrow">⬇</div>
      </div>
{badges}
{captions}
{sfx}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {gsap}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""

if __name__ == "__main__":
    main()
