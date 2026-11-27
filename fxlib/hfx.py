"""hfx - reusable HyperFrames effect library (original implementation).

Every effect is generated at build time as static HTML + one paused GSAP timeline,
so it is seek-safe and deterministic (no Math.random, no Date.now).

Usage (inside a project's build.py):

    import sys; sys.path.insert(0, "../fxlib")
    from hfx import FX
    fx = FX(theme="pop")
    fx.kinetic_hook(at=0.2, lines=["STAND", "BESI"])
    fx.comment_cta(at=30, keyword="NAK")
    css, html, js = fx.render()      # paste into the composition

`at` / `dur` are seconds on the OUTPUT timeline. Effects that show footage take
`src` (project-relative video path) and `media_start` (seconds into that file).
See EFFECTS.md for the catalogue and when to use each one.
"""
from __future__ import annotations

import html as _html
import json
import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

W, H = 1080, 1920

THEMES = {
    # bright TikTok/affiliate look: white + yellow on black outlines
    "pop": {"ink": "#ffffff", "accent": "#ffe600", "hot": "#ff3b5c", "panel": "#111111",
            "paper": "#ffffff", "muted": "#8a8a8a", "good": "#22c55e"},
    # calm editorial look: forest green + cream
    "editorial": {"ink": "#f4efe3", "accent": "#d9c27a", "hot": "#e0523f", "panel": "#1f3a2c",
                  "paper": "#f6f2e8", "muted": "#9aa79c", "good": "#4fae6e"},
}

DEFAULT_SFX = {
    "kinetic_hook": [("impact", 0.0, 0.5), ("whoosh", 0.25, 0.3)],
    "gravity_drop": [("thud", 0.55, 0.6)],
    "giant_caption": [("whoosh", 0.0, 0.35), ("pop", 0.45, 0.4)],
    "prompt_bar": [("swipe", 0.0, 0.35)],
    "storyboard_deck": [("swipe", 0.05, 0.35)],
    "icon_strike": [("strike", 0.55, 0.5)],
    "file_drop": [("thud", 0.6, 0.5), ("ding", 1.2, 0.25)],
    "nle_timeline": [("swipe", 0.0, 0.35)],
    "jiggle_delete": [("pop", 0.6, 0.45)],
    "grade_slider": [("whoosh", 0.1, 0.3)],
    "eyedropper_grade": [("click", 0.45, 0.45)],
    "film_look": [("riser", 0.0, 0.25)],
    "title_card": [("whoosh", 0.0, 0.4), ("impact", 0.35, 0.3)],
    "playing_grid": [("pop", 0.0, 0.4)],
    "reel_feed": [("swipe", 0.0, 0.4)],
    "video_card": [("swipe", 0.0, 0.4)],
    "checklist": [("pop", 0.0, 0.35)],
    "comment_cta": [("send", 1.05, 0.45), ("ding", 1.55, 0.3)],
    "comment_drop": [("thud", 0.55, 0.5), ("send", 1.1, 0.4)],
}
SFX_LEN = {"impact": 0.9, "whoosh": 0.55, "clang": 1.0, "ding": 1.2, "pop": 0.14, "swirl": 0.7,
           "click": 0.32, "kaching": 1.3, "riser": 1.0, "keytap": 0.05, "thud": 0.35, "swipe": 0.3,
           "send": 0.28, "strike": 0.22}

FONT_LINKS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
    '<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@600;800;900'
    '&family=Playfair+Display:ital,wght@0,500;0,700;1,500;1,700&display=block" rel="stylesheet" />'
)


def esc(s: str) -> str:
    return _html.escape(str(s))


def r3(x: float) -> float:
    return round(float(x), 3)


def letters(text: str, cls: str = "hfx-ch") -> str:
    """wrap every character in a span (spaces kept as non-breaking)"""
    out = []
    for ch in text:
        out.append(f'<span class="{cls}">{"&nbsp;" if ch == " " else esc(ch)}</span>')
    return "".join(out)


class Rand:
    """tiny deterministic PRNG for build-time variation"""

    def __init__(self, seed: int = 7):
        self.s = seed & 0xFFFFFFFF

    def __call__(self) -> float:
        self.s = (1664525 * self.s + 1013904223) & 0xFFFFFFFF
        return self.s / 2 ** 32

    def rng(self, a, b):
        return a + (b - a) * self()


# ---------------------------------------------------------------- media helpers
def extract_frames(video: str, times: list[float], out_dir: str, width: int = 360, prefix: str = "thumb") -> list[str]:
    """save JPEG stills at `times` (seconds into `video`) and return their paths"""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    paths = []
    for i, t in enumerate(times):
        p = str(Path(out_dir) / f"{prefix}{i:02d}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-q:v", "3", p], check=True)
        paths.append(p)
    return paths


def palette_from_frame(image: str, k: int = 5) -> list[str]:
    """dominant colours of a still (simple k-means on a tiny thumbnail)"""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", image, "-vf", "scale=48:48", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
    px = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(float)
    order = np.argsort(px.sum(1))
    cent = px[order[np.linspace(0, len(px) - 1, k).astype(int)]].copy()
    for _ in range(12):
        lab = np.argmin(((px[:, None, :] - cent[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (lab == j).any():
                cent[j] = px[lab == j].mean(0)
    cent = cent[np.argsort(cent.sum(1))]
    return ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in cent]


def waveform(video: str, t0: float, t1: float, bars: int = 60) -> list[float]:
    """normalised loudness bars (0..1) of a stretch of audio"""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-t", str(t1 - t0), "-i", video, "-vn", "-ac", "1",
                          "-ar", "8000", "-f", "s16le", "-"], check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype="<i2").astype(float) / 32768
    if len(x) < bars:
        return [0.2] * bars
    ch = np.array_split(x, bars)
    v = np.array([np.sqrt(np.mean(c ** 2)) for c in ch])
    v = v / (v.max() or 1)
    return [round(float(max(0.08, a)), 3) for a in v]


# ---------------------------------------------------------------- the library
@dataclass
class FX:
    theme: str = "pop"
    sfx: bool = True
    sfx_dir: str = "assets/sfx"
    seed: int = 11
    html: list = field(default_factory=list)
    js: list = field(default_factory=list)
    sounds: list = field(default_factory=list)
    n: int = 0

    def __post_init__(self):
        self.rand = Rand(self.seed)

    # -- plumbing ---------------------------------------------------------------
    def _id(self, p: str) -> str:
        self.n += 1
        return f"fx-{p}-{self.n}"

    def _box(self, fid, at, dur, inner, cls="", style="", track=20):
        self.html.append(
            f'<div id="{fid}" class="clip hfx {cls}" data-start="{r3(at)}" data-duration="{r3(dur)}" '
            f'data-track-index="{track}" style="{style}">{inner}</div>')

    def _gbox(self, fid, at, dur, inner, cls="", style=""):
        """container WITHOUT data-start (it holds timed <video>s); shown/hidden by the timeline"""
        self.html.append(f'<div id="{fid}" class="hfx {cls}" style="visibility:hidden;{style}">{inner}</div>')
        self._t(f'tl.set("#{fid}", {{visibility: "hidden"}}, 0);')
        self._t(f'tl.set("#{fid}", {{visibility: "visible"}}, {r3(at)});')
        self._t(f'tl.set("#{fid}", {{visibility: "hidden"}}, {r3(at + dur)});')

    def _vid(self, vid, src, at, dur, media_start, cls="", extra=""):
        return (f'<video id="{vid}" class="clip {cls}" src="{esc(src)}" data-start="{r3(at)}" data-duration="{r3(dur)}" '
                f'data-media-start="{r3(media_start)}" muted playsinline {extra}></video>')

    def _t(self, line: str):
        self.js.append(line)

    def _sfx(self, kind, at, extra=None):
        if not self.sfx:
            return
        for name, off, vol in (extra if extra is not None else DEFAULT_SFX.get(kind, [])):
            self.sounds.append((name, r3(at + off), vol))

    def sound(self, name: str, at: float, vol: float = 0.4):
        """place any sfx manually"""
        self.sounds.append((name, r3(at), vol))

    # -- 01 kinetic hook -------------------------------------------------------
    def kinetic_hook(self, at, lines=("KINETIC", "HOOK"), dur=2.2, top=180, size=150, sfx=True):
        """typed first line + letters rising out of a mask on the following lines; exits by dropping"""
        fid = self._id("hook")
        rows = []
        for i, ln in enumerate(lines):
            cls = "hfx-hook-typed" if i == 0 else "hfx-hook-rise"
            rows.append(f'<div class="hfx-hook-row {cls}"><span class="hfx-mask" data-layout-allow-overflow>{letters(ln)}</span>'
                        + ('<span class="hfx-caret">_</span>' if i == 0 else "") + "</div>")
        self._box(fid, at, dur, "".join(rows), "hfx-hook", f"top:{top}px;--sz:{size}px")
        n0 = len(lines[0])
        self._t(f'tl.set("#{fid} .hfx-hook-typed .hfx-ch", {{opacity: 0}}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-hook-typed .hfx-ch", {{opacity: 1, duration: 0.01, stagger: 0.045}}, {r3(at + 0.02)});')
        self._t(f'tl.fromTo("#{fid} .hfx-caret", {{opacity: 1}}, {{opacity: 0, duration: 0.12, repeat: 5, yoyo: true, ease: "steps(1)"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-caret", {{opacity: 0}}, {r3(at + 0.02 + n0 * 0.045 + 0.3)});')
        self._t(f'tl.fromTo("#{fid} .hfx-hook-rise .hfx-ch", {{yPercent: 110}}, {{yPercent: 0, duration: 0.42, stagger: 0.035, ease: "power4.out"}}, {r3(at + 0.02 + n0 * 0.045)});')
        self._t(f'tl.to("#{fid} .hfx-ch", {{yPercent: 120, opacity: 0, duration: 0.3, stagger: 0.015, ease: "power2.in"}}, {r3(at + dur - 0.38)});')
        if sfx:
            self._sfx("kinetic_hook", at)
        return fid

    # -- 02 gravity drop -------------------------------------------------------
    def gravity_drop(self, at, small="gravity", big="DROP", dur=2.2, top=170, size=190, sfx=True):
        """small italic word floats in, then the big word's letters fall in with a bounce"""
        fid = self._id("grav")
        size = min(size, int(960 / max(1, len(big) * 0.7)))
        inner = (f'<div class="hfx-grav-small">{esc(small)}</div>'
                 f'<div class="hfx-grav-big" data-layout-allow-overflow>{letters(big)}</div>')
        self._box(fid, at, dur, inner, "hfx-grav", f"top:{top}px;--sz:{size}px")
        self._t(f'tl.fromTo("#{fid} .hfx-grav-small", {{opacity: 0, y: -20, filter: "blur(10px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", duration: 0.35, ease: "power2.out"}}, {r3(at)});')
        rots = ",".join(str(round(self.rand.rng(-35, 35))) for _ in big)
        self._t(f'tl.fromTo("#{fid} .hfx-grav-big .hfx-ch", {{y: -900, rotation: (i) => [{rots}][i]}}, {{y: 0, rotation: 0, duration: 0.75, stagger: 0.07, ease: "bounce.out"}}, {r3(at + 0.25)});')
        self._t(f'tl.to("#{fid}", {{opacity: 0, y: 40, duration: 0.25, ease: "power2.in"}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("gravity_drop", at)
        return fid

    # -- 03 giant captions -----------------------------------------------------
    def giant_caption(self, at, big="GIANT", small="captions.", dur=2.0, top=150, size=150, sfx=True):
        """a heavy word on a solid slab wipes in, an italic serif word writes in under it"""
        fid = self._id("giant")
        inner = (f'<div class="hfx-giant-slab"><span class="hfx-giant-big">{esc(big)}</span>'
                 f'<span class="hfx-giant-small">{letters(small)}</span></div>')
        self._box(fid, at, dur, inner, "hfx-giant", f"top:{top}px;--sz:{size}px")
        self._t(f'tl.fromTo("#{fid} .hfx-giant-slab", {{clipPath: "inset(0% 100% 0% 0%)"}}, {{clipPath: "inset(0% 0% 0% 0%)", duration: 0.35, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-giant-big", {{scale: 1.35}}, {{scale: 1, duration: 0.45, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-giant-small .hfx-ch", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.25, stagger: 0.04, ease: "back.out(2)"}}, {r3(at + 0.4)});')
        self._t(f'tl.to("#{fid} .hfx-giant-slab", {{clipPath: "inset(0% 0% 0% 100%)", duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if sfx:
            self._sfx("giant_caption", at)
        return fid

    # -- 04 prompt bar ---------------------------------------------------------
    def prompt_bar(self, at, text="cari stand iPad", label="PROMPT", dur=2.4, top=200, sfx=True):
        """an input bar slides in, the text types out with a caret, the send button fires"""
        fid = self._id("prompt")
        inner = (f'<div class="hfx-bar"><div class="hfx-bar-label">{esc(label)}</div>'
                 f'<div class="hfx-bar-text">{letters(text)}<span class="hfx-bar-caret"></span></div>'
                 f'<div class="hfx-bar-send">{ARROW_UP}</div></div>')
        self._box(fid, at, dur, inner, "hfx-prompt", f"top:{top}px")
        step = min(0.06, 1.1 / max(1, len(text)))
        self._t(f'tl.fromTo("#{fid} .hfx-bar", {{y: -60, opacity: 0, scale: 0.92}}, {{y: 0, opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.8)"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-bar-text .hfx-ch", {{display: "none"}}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-bar-text .hfx-ch", {{display: "inline", duration: 0.001, stagger: {r3(step)}}}, {r3(at + 0.3)});')
        t_send = at + 0.3 + step * len(text) + 0.15
        self._t(f'tl.fromTo("#{fid} .hfx-bar-send", {{scale: 1}}, {{scale: 1.25, duration: 0.12, yoyo: true, repeat: 1, ease: "power2.out"}}, {r3(t_send)});')
        self._t(f'tl.to("#{fid} .hfx-bar", {{y: -40, opacity: 0, duration: 0.25, ease: "power2.in"}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("prompt_bar", at)
            for i in range(0, len(text), 2):
                self.sounds.append(("keytap", r3(at + 0.3 + i * step), 0.25))
            self.sounds.append(("send", r3(t_send), 0.35))
        return fid

    # -- 05 storyboard deck ----------------------------------------------------
    def storyboard_deck(self, at, images, dur=2.4, top=1330, card_w=170, sfx=True):
        """thumbnail cards start as a stack and deal out into a fanned row"""
        fid = self._id("deck")
        n = len(images)
        gap = min(card_w + 20, (W - 80) / max(1, n))
        x0 = (W - (gap * (n - 1) + card_w)) / 2
        cards = []
        for i, img in enumerate(images):
            cards.append(f'<div class="hfx-card" style="left:{r3(x0 + i * gap)}px;width:{card_w}px">'
                         f'<img src="{esc(img)}" alt="" /></div>')
        self._box(fid, at, dur, "".join(cards), "hfx-deck", f"top:{top}px")
        stack_x = ",".join(str(r3(80 - (x0 + i * gap))) for i in range(n))
        rot = ",".join(str(round(self.rand.rng(-10, 10), 1)) for _ in range(n))
        fan = ",".join(str(round((i - (n - 1) / 2) * 3, 1)) for i in range(n))
        self._t(f'tl.fromTo("#{fid} .hfx-card", {{x: (i) => [{stack_x}][i], y: 120, rotation: (i) => [{rot}][i], opacity: 0}}, '
                f'{{x: (i) => [{stack_x}][i], y: 0, opacity: 1, duration: 0.25, stagger: 0.03, ease: "power2.out"}}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-card", {{x: 0, rotation: (i) => [{fan}][i], duration: 0.55, stagger: 0.07, ease: "back.out(1.4)"}}, {r3(at + 0.35)});')
        self._t(f'tl.to("#{fid} .hfx-card", {{y: 260, opacity: 0, duration: 0.3, stagger: 0.03, ease: "power2.in"}}, {r3(at + dur - 0.4)});')
        if sfx:
            self._sfx("storyboard_deck", at)
        return fid

    # -- 06 icon strike --------------------------------------------------------
    def icon_strike(self, at, items=(("🪵", "KAYU"), ("🧴", "PLASTIK")), word="strike.", dur=2.4, top=150, sfx=True):
        """icon tiles pop in, a red stroke crosses each out, the tiles fall away"""
        fid = self._id("strike")
        tiles = "".join(f'<div class="hfx-tile"><div class="hfx-tile-ico">{ic}</div><div class="hfx-tile-lbl">{esc(lb)}</div>'
                        f'<svg class="hfx-strike-line" viewBox="0 0 250 250"><line x1="30" y1="220" x2="220" y2="30" stroke="#fff" stroke-width="34" stroke-linecap="round"/><line x1="30" y1="220" x2="220" y2="30" stroke="var(--fx-hot)" stroke-width="20" stroke-linecap="round"/></svg></div>' for ic, lb in items)
        inner = f'<div class="hfx-tiles">{tiles}</div>' + (f'<div class="hfx-strike-word">{esc(word)}</div>' if word else "")
        self._box(fid, at, dur, inner, "hfx-strike", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-tile", {{scale: 0, rotation: -15}}, {{scale: 1, rotation: 0, duration: 0.35, stagger: 0.08, ease: "back.out(2.2)"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-strike-line line", {{attr: {{"stroke-dasharray": "0 400"}}}}, {{attr: {{"stroke-dasharray": "400 0"}}, duration: 0.18, stagger: 0.06, ease: "power2.out"}}, {r3(at + 0.55)});')
        if word:
            self._t(f'tl.fromTo("#{fid} .hfx-strike-word", {{opacity: 0, y: 20}}, {{opacity: 1, y: 0, duration: 0.3}}, {r3(at + 0.9)});')
        self._t(f'tl.to("#{fid} .hfx-tile", {{y: 1700, rotation: (i) => (i % 2 ? 40 : -35), duration: 0.6, stagger: 0.08, ease: "power2.in"}}, {r3(at + dur - 0.75)});')
        self._t(f'tl.to("#{fid} .hfx-strike-word", {{opacity: 0, duration: 0.2}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("icon_strike", at, [("pop", 0.0, 0.4)] + [("strike", 0.55 + 0.12 * i, 0.45) for i in range(len(items))])
        return fid

    # -- 07 file drop ----------------------------------------------------------
    def file_drop(self, at, filename="review_stand.mp4", meta="00:46 · 1080×1920", thumb=None,
                  label="Drop raw footage", dur=2.4, top=150, sfx=True):
        """a dashed drop zone appears; a file card falls into it and an upload bar fills"""
        fid = self._id("drop")
        th = f'<img src="{esc(thumb)}" alt="" />' if thumb else '<div class="hfx-file-ph"></div>'
        inner = (f'<div class="hfx-zone"><div class="hfx-zone-hint">{DOWNLOAD_ICON}<div>{esc(label)}</div></div>'
                 f'<div class="hfx-file">{th}<div class="hfx-file-txt"><b>{esc(filename)}</b><span>{esc(meta)}</span>'
                 f'<div class="hfx-file-bar"><i></i></div></div></div></div>')
        self._box(fid, at, dur, inner, "hfx-drop", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-zone", {{scale: 0.85, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.3, ease: "back.out(1.6)"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-file", {{y: -700, rotation: -8, opacity: 0}}, {{y: 0, rotation: 0, opacity: 1, duration: 0.45, ease: "back.out(1.3)"}}, {r3(at + 0.2)});')
        self._t(f'tl.to("#{fid} .hfx-zone-hint", {{opacity: 0, duration: 0.15}}, {r3(at + 0.55)});')
        self._t(f'tl.fromTo("#{fid} .hfx-zone", {{borderColor: "rgba(255,255,255,0.45)"}}, {{borderColor: "var(--fx-accent)", duration: 0.2}}, {r3(at + 0.6)});')
        self._t(f'tl.fromTo("#{fid} .hfx-file-bar i", {{scaleX: 0}}, {{scaleX: 1, duration: 0.7, ease: "power1.inOut"}}, {r3(at + 0.65)});')
        self._t(f'tl.to("#{fid}", {{opacity: 0, scale: 0.95, duration: 0.25, ease: "power2.in"}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("file_drop", at)
        return fid

    # -- 08 NLE timeline -------------------------------------------------------
    def nle_timeline(self, at, thumbs, wave, dur=2.4, top=1380, timecode_from=0.0, title="Timeline", sfx=True):
        """an editor timeline slides up: thumbnail track, waveform track, moving playhead and timecode"""
        fid = self._id("nle")
        tw = 960
        clip_w = tw / max(1, len(thumbs))
        vtrack = "".join(f'<div class="hfx-nle-clip" style="width:{r3(clip_w)}px"><img src="{esc(t)}" alt="" /></div>' for t in thumbs)
        bw = tw / len(wave)
        bars = "".join(f'<i style="left:{r3(i * bw)}px;width:{r3(bw * 0.6)}px;height:{r3(8 + 60 * v)}px"></i>' for i, v in enumerate(wave))
        ticks = "".join(f'<span style="left:{r3(i * tw / 8)}px">{i:02d}s</span>' for i in range(9))
        inner = (f'<div class="hfx-nle"><div class="hfx-nle-head"><b>{esc(title)}</b><span class="hfx-nle-tc">00:00:00:00</span>'
                 f'<span class="hfx-nle-btns">◀ ▶ ✂</span></div><div class="hfx-nle-ruler">{ticks}</div>'
                 f'<div class="hfx-nle-track v"><em>V1</em><div class="hfx-nle-row">{vtrack}</div></div>'
                 f'<div class="hfx-nle-track a"><em>A1</em><div class="hfx-nle-row wave">{bars}</div></div>'
                 f'<div class="hfx-nle-head-line"></div></div>')
        self._box(fid, at, dur, inner, "hfx-nlebox", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-nle", {{y: 500, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.4, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-nle-clip", {{scaleX: 0}}, {{scaleX: 1, duration: 0.3, stagger: 0.05, ease: "power2.out"}}, {r3(at + 0.25)});')
        self._t(f'tl.fromTo("#{fid} .hfx-nle-head-line", {{x: 0}}, {{x: {tw}, duration: {r3(dur - 0.6)}, ease: "none"}}, {r3(at + 0.3)});')
        self._t(f'tl.fromTo({{v: 0}}, {{v: 0}}, {{v: {r3((dur - 0.6) * 4)}, duration: {r3(dur - 0.6)}, ease: "none", onUpdate: function () {{ '
                f'const s = {timecode_from} + this.targets()[0].v; const f = Math.floor((s % 1) * 30); const ss = Math.floor(s) % 60; const mm = Math.floor(s / 60); '
                f'document.querySelector("#{fid} .hfx-nle-tc").textContent = "00:" + String(mm).padStart(2, "0") + ":" + String(ss).padStart(2, "0") + ":" + String(f).padStart(2, "0"); }} }}, {r3(at + 0.3)});')
        self._t(f'tl.to("#{fid} .hfx-nle", {{y: 500, opacity: 0, duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if sfx:
            self._sfx("nle_timeline", at)
        return fid

    # -- 09 jiggle delete ------------------------------------------------------
    def jiggle_delete(self, at, items=(("📚", "Buku"), ("🥫", "Tin"), ("📦", "Kotak"), ("🔩", "Stand")), delete=(0, 1, 2),
                      title="EDIT MODE", dur=2.6, top=1300, sfx=True):
        """phone-style edit mode: tiles jiggle, minus badges appear, chosen tiles get deleted"""
        fid = self._id("jig")
        n = len(items)
        tile_w = 190
        gap = (900 - n * tile_w) / max(1, n - 1) if n > 1 else 0
        tiles = []
        for i, (ic, lb) in enumerate(items):
            tiles.append(f'<div class="hfx-app" style="left:{r3(40 + i * (tile_w + gap))}px"><div class="hfx-app-ico">{ic}'
                         f'<span class="hfx-app-minus">–</span></div><div class="hfx-app-lbl">{esc(lb)}</div></div>')
        keep = [i for i in range(n) if i not in delete]
        inner = (f'<div class="hfx-jig"><div class="hfx-jig-head"><b>{esc(title)}</b>'
                 f'<span class="hfx-jig-count"><span class="a">{n} item</span><span class="b">{len(keep)} item</span></span></div>'
                 f'<div class="hfx-jig-row">{"".join(tiles)}</div></div>')
        self._box(fid, at, dur, inner, "hfx-jigbox", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-jig", {{y: 300, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35, ease: "back.out(1.4)"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-app-ico", {{rotation: -3}}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-app-ico", {{rotation: 3, duration: 0.09, repeat: {int((dur - 0.6) / 0.09)}, yoyo: true, ease: "sine.inOut", stagger: 0.02}}, {r3(at + 0.2)});')
        self._t(f'tl.fromTo("#{fid} .hfx-app-minus", {{scale: 0}}, {{scale: 1, duration: 0.2, stagger: 0.05, ease: "back.out(3)"}}, {r3(at + 0.35)});')
        for k, i in enumerate(delete):
            self._t(f'tl.to("#{fid} .hfx-app:nth-child({i + 1})", {{scale: 0, opacity: 0, duration: 0.22, ease: "back.in(2)"}}, {r3(at + 0.65 + k * 0.28)});')
            if sfx:
                self.sounds.append(("pop", r3(at + 0.65 + k * 0.28), 0.45))
        t_slide = at + 0.65 + len(delete) * 0.28
        for slot, i in enumerate(keep):
            dx = (slot - i) * (tile_w + gap)
            if dx:
                self._t(f'tl.to("#{fid} .hfx-app:nth-child({i + 1})", {{x: {r3(dx)}, duration: 0.3, ease: "power3.out"}}, {r3(t_slide)});')
        self._t(f'tl.fromTo("#{fid} .hfx-jig-count .a", {{opacity: 1}}, {{opacity: 0, duration: 0.01}}, {r3(t_slide)});')
        self._t(f'tl.fromTo("#{fid} .hfx-jig-count .b", {{opacity: 0}}, {{opacity: 1, duration: 0.01}}, {r3(t_slide)});')
        self._t(f'tl.to("#{fid} .hfx-jig", {{y: 300, opacity: 0, duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        return fid

    # -- 10 grade slider -------------------------------------------------------
    def grade_slider(self, at, src, media_start, dur=2.4, grading=None, before="BEFORE", after="AFTER", sfx=True,
                     frame_style=""):
        """the same footage with a grade on top; a wipe line + handle sweeps to reveal before/after"""
        fid = self._id("grade")
        g = grading_attr(grading or {"preset": "bright-pop", "intensity": 1,
                                     "adjust": {"exposure": 0.22, "contrast": 0.15, "vibrance": 0.35, "saturation": 0.15, "temperature": 0.08}})
        inner = (self._vid(f"{fid}-v", src, at, dur, media_start, "hfx-full", f"data-color-grading='{g}' style=\"{frame_style}\"")
                 + f'<div class="hfx-wipe-line"><div class="hfx-wipe-knob">‹ ›</div>'
                 f'<span class="hfx-wipe-tag l">{esc(before)}</span><span class="hfx-wipe-tag r">{esc(after)}</span></div>')
        self._gbox(fid, at, dur, inner, "hfx-gradebox")
        self._t(f'tl.fromTo("#{fid}-v", {{clipPath: "inset(0% 0% 0% 100%)"}}, {{clipPath: "inset(0% 0% 0% 15%)", duration: 0.8, ease: "power2.inOut"}}, {r3(at + 0.1)});')
        self._t(f'tl.to("#{fid}-v", {{clipPath: "inset(0% 0% 0% 50%)", duration: 0.6, ease: "power2.inOut"}}, {r3(at + 0.95)});')
        self._t(f'tl.fromTo("#{fid} .hfx-wipe-line", {{x: {W}}}, {{x: {r3(W * 0.15)}, duration: 0.8, ease: "power2.inOut"}}, {r3(at + 0.1)});')
        self._t(f'tl.to("#{fid} .hfx-wipe-line", {{x: {r3(W * 0.5)}, duration: 0.6, ease: "power2.inOut"}}, {r3(at + 0.95)});')
        self._t(f'tl.fromTo("#{fid} .hfx-wipe-tag", {{opacity: 0}}, {{opacity: 1, duration: 0.2}}, {r3(at + 1.4)});')
        self._t(f'tl.to("#{fid}", {{opacity: 0, duration: 0.25}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("grade_slider", at)
        return fid

    # -- 11 eyedropper grade ---------------------------------------------------
    def eyedropper_grade(self, at, src, media_start, colors, dur=2.6, grading=None, top=760, sfx=True):
        """an eyedropper samples the frame, a palette strip fills with swatches + hex codes, then the grade lands"""
        fid = self._id("eye")
        g = grading_attr(grading or {"preset": "warm-daylight", "intensity": 1,
                                     "adjust": {"temperature": 0.3, "exposure": 0.1, "vibrance": 0.25, "contrast": 0.1}})
        sw = "".join(f'<div class="hfx-swatch"><i style="background:{c}"></i><span>{c.upper()}</span></div>' for c in colors)
        inner = (self._vid(f"{fid}-v", src, at, dur, media_start, "hfx-full", f"data-color-grading='{g}'")
                 + f'<div class="hfx-eye-tool">{EYEDROPPER}</div>'
                 f'<div class="hfx-pal" style="top:{top}px"><div class="hfx-pal-head"><b>SAMPLED</b><span>{len(colors)} colours</span></div>'
                 f'<div class="hfx-pal-row">{sw}</div></div>')
        self._gbox(fid, at, dur, inner, "hfx-eyebox")
        self._t(f'tl.fromTo("#{fid}-v", {{opacity: 0}}, {{opacity: 1, duration: 0.5, ease: "power1.inOut"}}, {r3(at + 1.3)});')
        self._t(f'tl.fromTo("#{fid} .hfx-eye-tool", {{x: 900, y: 300, rotation: 30, opacity: 0}}, {{x: 560, y: 520, rotation: 0, opacity: 1, duration: 0.4, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-eye-tool", {{scale: 0.85, duration: 0.08, yoyo: true, repeat: 1}}, {r3(at + 0.45)});')
        self._t(f'tl.fromTo("#{fid} .hfx-pal", {{scaleX: 0.2, opacity: 0}}, {{scaleX: 1, opacity: 1, duration: 0.35, ease: "back.out(1.5)"}}, {r3(at + 0.5)});')
        self._t(f'tl.fromTo("#{fid} .hfx-swatch", {{y: 20, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.2, stagger: 0.1, ease: "back.out(2)"}}, {r3(at + 0.75)});')
        self._t(f'tl.to("#{fid} .hfx-eye-tool", {{opacity: 0, duration: 0.2}}, {r3(at + 1.3)});')
        self._t(f'tl.to("#{fid} .hfx-pal", {{y: 40, opacity: 0, duration: 0.25, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        self._t(f'tl.to("#{fid}-v", {{opacity: 0, duration: 0.25}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("eyedropper_grade", at, [("click", 0.45, 0.45)] + [("pop", 0.75 + 0.1 * i, 0.25) for i in range(len(colors))])
        return fid

    # -- 12 film look ----------------------------------------------------------
    def film_look(self, at, src, media_start, dur=2.4, grading=None, bars=True, label=None, sfx=True):
        """graded footage with grain + vignette fades in, letterbox bars slide in"""
        fid = self._id("film")
        g = grading_attr(grading or {"preset": "vintage-wash", "intensity": 1,
                                     "adjust": {"temperature": 0.2, "contrast": 0.12, "saturation": -0.2},
                                     "details": {"grain": 0.6, "vignette": 0.6}})
        lab = f'<div class="hfx-film-label">{esc(label)}</div>' if label else ""
        inner = (self._vid(f"{fid}-v", src, at, dur, media_start, "hfx-full", f"data-color-grading='{g}'")
                 + ('<div class="hfx-lb t"></div><div class="hfx-lb b"></div>' if bars else "") + lab)
        self._gbox(fid, at, dur, inner, "hfx-filmbox")
        self._t(f'tl.fromTo("#{fid}-v", {{opacity: 0}}, {{opacity: 1, duration: 0.35}}, {r3(at)});')
        if bars:
            self._t(f'tl.fromTo("#{fid} .hfx-lb", {{scaleY: 0}}, {{scaleY: 1, duration: 0.4, ease: "power3.out"}}, {r3(at)});')
            self._t(f'tl.to("#{fid} .hfx-lb", {{scaleY: 0, duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if label:
            self._t(f'tl.fromTo("#{fid} .hfx-film-label", {{opacity: 0, scale: 1.15}}, {{opacity: 1, scale: 1, duration: 0.6, ease: "power2.out"}}, {r3(at + 0.3)});')
        self._t(f'tl.to("#{fid}-v", {{opacity: 0, duration: 0.3}}, {r3(at + dur - 0.3)});')
        if sfx:
            self._sfx("film_look", at)
        return fid

    # -- 13 title card ---------------------------------------------------------
    def title_card(self, at, lines=("TITLE", "CARD"), kicker=None, dur=1.8, timecode_from=0.0, sfx=True):
        """full-frame card wipes up: ticking timecode, serif title rises line by line, rule draws"""
        fid = self._id("title")
        rows = "".join(f'<div class="hfx-tc-line"><span>{esc(l)}</span></div>' for l in lines)
        k = f'<div class="hfx-tc-kicker">{esc(kicker)}</div>' if kicker else ""
        inner = (f'<div class="hfx-tc"><div class="hfx-tc-time">00:00:00:00</div>{k}<div class="hfx-tc-title">{rows}</div>'
                 f'<div class="hfx-tc-rule"></div></div>')
        self._box(fid, at, dur, inner, "hfx-titlebox", "", track=21)
        self._t(f'tl.fromTo("#{fid} .hfx-tc", {{clipPath: "inset(100% 0% 0% 0%)"}}, {{clipPath: "inset(0% 0% 0% 0%)", duration: 0.35, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-tc-line span", {{yPercent: 110}}, {{yPercent: 0, duration: 0.5, stagger: 0.1, ease: "power4.out"}}, {r3(at + 0.2)});')
        self._t(f'tl.fromTo("#{fid} .hfx-tc-rule", {{scaleX: 0}}, {{scaleX: 1, duration: 0.5, ease: "power2.out"}}, {r3(at + 0.55)});')
        if kicker:
            self._t(f'tl.fromTo("#{fid} .hfx-tc-kicker", {{opacity: 0}}, {{opacity: 1, duration: 0.3}}, {r3(at + 0.4)});')
        self._t(f'tl.fromTo({{v: 0}}, {{v: 0}}, {{v: {r3(dur)}, duration: {r3(dur)}, ease: "none", onUpdate: function () {{ '
                f'const s = {timecode_from} + this.targets()[0].v; const f = Math.floor((s % 1) * 30); '
                f'document.querySelector("#{fid} .hfx-tc-time").textContent = "00:00:" + String(Math.floor(s) % 60).padStart(2, "0") + ":" + String(f).padStart(2, "0"); }} }}, {r3(at)});')
        self._t(f'tl.to("#{fid} .hfx-tc", {{clipPath: "inset(0% 0% 100% 0%)", duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if sfx:
            self._sfx("title_card", at)
        return fid

    # -- 14 playing grid -------------------------------------------------------
    def playing_grid(self, at, src, starts, dur=2.4, cols=3, top=170, label=None, sfx=True):
        """a grid of tiles, each playing a different moment of the footage, pops in"""
        fid = self._id("grid")
        rows = math.ceil(len(starts) / cols)
        tw, gap = 300, 24
        th = round(tw * 16 / 9)
        x0 = (W - (cols * tw + (cols - 1) * gap)) / 2
        tiles = []
        for i, ms in enumerate(starts):
            c, r = i % cols, i // cols
            tiles.append(f'<div class="hfx-gtile" style="left:{r3(x0 + c * (tw + gap))}px;top:{r * (th + gap)}px;width:{tw}px;height:{th}px">'
                         + self._vid(f"{fid}-v{i}", src, at, dur, ms) + '</div>')
        lab = f'<div class="hfx-grid-label" style="top:{rows * (th + gap) + 10}px">{esc(label)}</div>' if label else ""
        self._gbox(fid, at, dur, "".join(tiles) + lab, "hfx-grid", f"top:{top}px")
        rot = ",".join(str(round(self.rand.rng(-8, 8), 1)) for _ in starts)
        self._t(f'tl.fromTo("#{fid} .hfx-gtile", {{scale: 0, rotation: (i) => [{rot}][i]}}, {{scale: 1, rotation: 0, duration: 0.4, stagger: 0.07, ease: "back.out(1.8)"}}, {r3(at)});')
        if label:
            self._t(f'tl.fromTo("#{fid} .hfx-grid-label", {{opacity: 0, y: 20}}, {{opacity: 1, y: 0, duration: 0.3}}, {r3(at + 0.5)});')
        self._t(f'tl.to("#{fid} .hfx-gtile", {{scale: 0, duration: 0.25, stagger: 0.04, ease: "back.in(1.6)"}}, {r3(at + dur - 0.45)});')
        if sfx:
            self._sfx("playing_grid", at, [("pop", 0.07 * i, 0.3) for i in range(len(starts))])
        return fid

    # -- 15 reel feed ----------------------------------------------------------
    def reel_feed(self, at, src, starts, handles=None, captions=None, dur=2.6, sfx=True):
        """full-screen short-video feed that swipes from one clip to the next (generic UI, no brand)"""
        fid = self._id("feed")
        handles = handles or [f"@pengguna{i + 1}" for i in range(len(starts))]
        captions = captions or [""] * len(starts)
        tiles = []
        for i, ms in enumerate(starts):
            tiles.append(f'<div class="hfx-reel" style="top:{i * H}px">' + self._vid(f"{fid}-v{i}", src, at, dur, ms)
                         + f'<div class="hfx-reel-shade"></div><div class="hfx-reel-meta"><b>{esc(handles[i])}</b><span>{esc(captions[i])}</span></div>'
                         f'<div class="hfx-reel-rail">{RAIL_ICONS}</div></div>')
        inner = f'<div class="hfx-reel-col">{"".join(tiles)}</div>'
        self._gbox(fid, at, dur, inner, "hfx-feed")
        self._t(f'tl.fromTo("#{fid}", {{opacity: 0, scale: 1.06}}, {{opacity: 1, scale: 1, duration: 0.25, ease: "power2.out"}}, {r3(at)});')
        n = len(starts)
        hold = (dur - 0.5) / n
        for k in range(1, n):
            t = at + 0.25 + k * hold - 0.3
            self._t(f'tl.to("#{fid} .hfx-reel-col", {{y: {-k * H}, duration: 0.32, ease: "power3.inOut"}}, {r3(t)});')
            if sfx:
                self.sounds.append(("swipe", r3(t), 0.4))
        self._t(f'tl.to("#{fid}", {{opacity: 0, duration: 0.25}}, {r3(at + dur - 0.25)});')
        return fid

    # -- 16 video card ---------------------------------------------------------
    def video_card(self, at, src, media_start, title="Video card", subtitle="Tonton penuh", dur=2.4, top=150, sfx=True):
        """a card with a playing video inset slides down; play button pulses; serif title + subtitle"""
        fid = self._id("vcard")
        inner = (f'<div class="hfx-vc"><div class="hfx-vc-media">' + self._vid(f"{fid}-v", src, at, dur, media_start)
                 + f'<div class="hfx-vc-play">▶</div><div class="hfx-vc-prog"><i></i></div></div>'
                 f'<div class="hfx-vc-txt"><b>{esc(title)}</b><span>{esc(subtitle)}</span></div></div>')
        self._gbox(fid, at, dur, inner, "hfx-vcbox", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-vc", {{y: -420, opacity: 0, rotation: -3}}, {{y: 0, opacity: 1, rotation: 0, duration: 0.45, ease: "back.out(1.3)"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-vc-play", {{scale: 0}}, {{scale: 1, duration: 0.25, ease: "back.out(3)"}}, {r3(at + 0.35)});')
        self._t(f'tl.to("#{fid} .hfx-vc-play", {{scale: 1.6, opacity: 0, duration: 0.35, ease: "power2.out"}}, {r3(at + 0.9)});')
        self._t(f'tl.fromTo("#{fid} .hfx-vc-prog i", {{scaleX: 0}}, {{scaleX: 1, duration: {r3(dur - 0.6)}, ease: "none"}}, {r3(at + 0.3)});')
        self._t(f'tl.fromTo("#{fid} .hfx-vc-txt > *", {{opacity: 0, y: 15}}, {{opacity: 1, y: 0, duration: 0.3, stagger: 0.1}}, {r3(at + 0.4)});')
        self._t(f'tl.to("#{fid} .hfx-vc", {{y: -420, opacity: 0, duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if sfx:
            self._sfx("video_card", at)
        return fid

    # -- 17 checklist tracker --------------------------------------------------
    def checklist(self, at, items, marks, dur=None, title="CIRI-CIRI", top=160, right=24, sfx=True):
        """a side panel listing points; each mark time ticks the next item and moves the highlight"""
        fid = self._id("check")
        dur = dur or (marks[-1] - at + 1.2)
        li = "".join(f'<li><span class="n">{i + 1:02d}</span><span class="t">{esc(x)}</span><span class="k">✓</span></li>' for i, x in enumerate(items))
        inner = (f'<div class="hfx-ck"><div class="hfx-ck-head"><b>{esc(title)}</b><span class="hfx-ck-count">00 / {len(items):02d}</span></div>'
                 f'<ul>{li}</ul><div class="hfx-ck-hl"></div></div>')
        self._box(fid, at, dur, inner, "hfx-ckbox", f"top:{top}px;right:{right}px")
        self._t(f'tl.fromTo("#{fid} .hfx-ck", {{x: 420, opacity: 0}}, {{x: 0, opacity: 1, duration: 0.35, ease: "power3.out"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-ck-hl", {{opacity: 0, y: 0}}, {r3(at)});')
        for i, m in enumerate(marks[:len(items)]):
            self._t(f'tl.to("#{fid} .hfx-ck-hl", {{opacity: 1, y: {i * 56}, duration: 0.22, ease: "power2.out"}}, {r3(m)});')
            self._t(f'tl.to("#{fid} li:nth-child({i + 1})", {{color: "#111", duration: 0.15}}, {r3(m)});')
            if i:
                self._t(f'tl.to("#{fid} li:nth-child({i})", {{color: "rgba(255,255,255,0.55)", duration: 0.15}}, {r3(m)});')
                self._t(f'tl.fromTo("#{fid} li:nth-child({i}) .k", {{scale: 0}}, {{scale: 1, duration: 0.2, ease: "back.out(3)"}}, {r3(m)});')
            self._t(f'tl.fromTo({{v: {i}}}, {{v: {i}}}, {{v: {i + 1}, duration: 0.01, onUpdate: function () {{ '
                    f'document.querySelector("#{fid} .hfx-ck-count").textContent = String(Math.round(this.targets()[0].v)).padStart(2, "0") + " / {len(items):02d}"; }} }}, {r3(m)});')
            if sfx:
                self.sounds.append(("pop", r3(m), 0.3))
        self._t(f'tl.to("#{fid} .hfx-ck", {{x: 420, opacity: 0, duration: 0.3, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        return fid

    # -- 18 comment CTA --------------------------------------------------------
    def comment_cta(self, at, keyword="NAK", user="kamu", reply="Link dah hantar! Check DM 📩", replier="admin",
                    placeholder="Tambah komen...", dur=2.8, top=170, sfx=True):
        """a comment box types the keyword, posts it, the heart fills, and a reply bubble pops under it"""
        fid = self._id("cta")
        inner = (f'<div class="hfx-cm"><div class="hfx-av"></div><div class="hfx-cm-body">'
                 f'<div class="hfx-cm-ph">{esc(placeholder)}</div><div class="hfx-cm-user">{esc(user)} · baru</div>'
                 f'<div class="hfx-cm-text">{letters(keyword)}<span class="hfx-bar-caret"></span></div></div>'
                 f'<div class="hfx-cm-send">{ARROW_UP}</div><div class="hfx-cm-heart">{HEART}</div></div>'
                 f'<div class="hfx-reply"><div class="hfx-av s"></div><div><div class="hfx-cm-user">{esc(replier)} · baru</div>'
                 f'<div class="hfx-reply-text">{esc(reply)}</div></div></div>')
        self._box(fid, at, dur, inner, "hfx-ctabox", f"top:{top}px")
        step = 0.12
        self._t(f'tl.fromTo("#{fid} .hfx-cm", {{y: -80, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.3, ease: "back.out(1.6)"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-cm-text .hfx-ch, #{fid} .hfx-cm-user", {{display: "none"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-cm-ph", {{display: "block"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-cm-ph", {{display: "none"}}, {r3(at + 0.4)});')
        self._t(f'tl.to("#{fid} .hfx-cm-text .hfx-ch", {{display: "inline", duration: 0.001, stagger: {step}}}, {r3(at + 0.4)});')
        t_post = at + 0.4 + step * len(keyword) + 0.25
        self._t(f'tl.to("#{fid} .hfx-cm-send", {{scale: 1.3, duration: 0.1, yoyo: true, repeat: 1}}, {r3(t_post - 0.15)});')
        self._t(f'tl.set("#{fid} .hfx-cm-user", {{display: "block"}}, {r3(t_post)});')
        self._t(f'tl.set("#{fid} .hfx-cm-send, #{fid} .hfx-bar-caret", {{display: "none"}}, {r3(t_post)});')
        self._t(f'tl.set("#{fid} .hfx-cm-heart", {{display: "flex"}}, {r3(t_post)});')
        self._t(f'tl.fromTo("#{fid} .hfx-cm-heart path", {{fill: "rgba(0,0,0,0)"}}, {{fill: "var(--fx-hot)", duration: 0.15}}, {r3(t_post + 0.3)});')
        self._t(f'tl.fromTo("#{fid} .hfx-cm-heart", {{scale: 1}}, {{scale: 1.4, duration: 0.12, yoyo: true, repeat: 1}}, {r3(t_post + 0.3)});')
        self._t(f'tl.fromTo("#{fid} .hfx-reply", {{y: -30, opacity: 0, scale: 0.9}}, {{y: 0, opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2)"}}, {r3(t_post + 0.5)});')
        self._t(f'tl.to("#{fid} .hfx-cm, #{fid} .hfx-reply", {{y: -60, opacity: 0, duration: 0.25, stagger: 0.05, ease: "power2.in"}}, {r3(at + dur - 0.3)});')
        if sfx:
            for i in range(len(keyword)):
                self.sounds.append(("keytap", r3(at + 0.4 + i * step), 0.3))
            self.sounds.append(("send", r3(t_post), 0.4))
            self.sounds.append(("pop", r3(t_post + 0.3), 0.35))
            self.sounds.append(("ding", r3(t_post + 0.5), 0.25))
        return fid

    # -- 19 comment drop -------------------------------------------------------
    def comment_drop(self, at, keyword="NAK", user="kamu", placeholder="Tambah komen...", dur=2.4, top=420, size=200, sfx=True):
        """giant letters of the keyword fall into the comment box, which then posts it"""
        fid = self._id("cdrop")
        inner = (f'<div class="hfx-big-word" style="--sz:{size}px" data-layout-allow-overflow>{letters(keyword)}</div>'
                 f'<div class="hfx-cm"><div class="hfx-av"></div><div class="hfx-cm-body"><div class="hfx-cm-ph">{esc(placeholder)}</div>'
                 f'<div class="hfx-cm-user">{esc(user)} · baru</div><div class="hfx-cm-text">{letters(keyword, "hfx-ch2")}</div></div>'
                 f'<div class="hfx-cm-post">Post</div><div class="hfx-cm-heart">{HEART}</div></div>')
        self._box(fid, at, dur, inner, "hfx-cdrop", f"top:{top}px")
        self._t(f'tl.fromTo("#{fid} .hfx-cm", {{y: 40, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.25}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-ch2, #{fid} .hfx-cm-user", {{display: "none"}}, {r3(at)});')
        self._t(f'tl.set("#{fid} .hfx-cm-ph", {{display: "block"}}, {r3(at)});')
        self._t(f'tl.fromTo("#{fid} .hfx-big-word .hfx-ch", {{y: -500, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35, stagger: 0.06, ease: "back.out(1.5)"}}, {r3(at + 0.05)});')
        t_in = at + 0.55
        self._t(f'tl.to("#{fid} .hfx-big-word .hfx-ch", {{y: 300, scale: 0.15, opacity: 0, duration: 0.3, stagger: 0.06, ease: "power3.in"}}, {r3(t_in)});')
        self._t(f'tl.set("#{fid} .hfx-cm-ph", {{display: "none"}}, {r3(t_in + 0.25)});')
        self._t(f'tl.to("#{fid} .hfx-ch2", {{display: "inline", duration: 0.001, stagger: 0.06}}, {r3(t_in + 0.25)});')
        t_post = t_in + 0.35 + 0.06 * len(keyword)
        self._t(f'tl.to("#{fid} .hfx-cm-post", {{scale: 1.2, duration: 0.1, yoyo: true, repeat: 1}}, {r3(t_post - 0.15)});')
        self._t(f'tl.set("#{fid} .hfx-cm-post", {{display: "none"}}, {r3(t_post)});')
        self._t(f'tl.set("#{fid} .hfx-cm-user", {{display: "block"}}, {r3(t_post)});')
        self._t(f'tl.set("#{fid} .hfx-cm-heart", {{display: "flex"}}, {r3(t_post)});')
        self._t(f'tl.to("#{fid} .hfx-cm", {{y: -40, opacity: 0, duration: 0.25, ease: "power2.in"}}, {r3(at + dur - 0.25)});')
        if sfx:
            self._sfx("comment_drop", at, [("pop", 0.05 + 0.06 * i, 0.25) for i in range(len(keyword))] + [("thud", 0.75, 0.45), ("send", t_post - at, 0.4)])
        return fid

    # -- output ----------------------------------------------------------------
    def sfx_html(self, track0=40):
        out = []
        for i, (name, at, vol) in enumerate(sorted(self.sounds, key=lambda s: s[1])):
            out.append(f'<audio id="fxs{i}" class="clip" src="{self.sfx_dir}/{name}.wav" data-start="{at}" '
                       f'data-duration="{SFX_LEN.get(name, 0.5)}" data-volume="{vol}" data-track-index="{track0 + i % 4}"></audio>')
        return "\n".join(out)

    def css(self):
        t = THEMES[self.theme]
        root = ";".join(f"--fx-{k}:{v}" for k, v in t.items())
        return f":root{{{root}}}\n" + FX_CSS

    def render(self):
        """-> (css, html, js) to paste into the composition"""
        return self.css(), "\n".join(self.html) + "\n" + self.sfx_html(), "\n".join(self.js)


def grading_attr(grading) -> str:
    """data-color-grading JSON; a string means a preset id"""
    if grading is None:
        return ""
    if isinstance(grading, str):
        grading = {"preset": grading, "intensity": 1}
    return json.dumps(grading, separators=(",", ":"))


# ---------------------------------------------------------------- icons (inline SVG, original)
ARROW_UP = '<svg viewBox="0 0 24 24" width="34" height="34"><path d="M12 19V6M6 11l6-6 6 6" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
HEART = '<svg viewBox="0 0 24 24" width="40" height="40"><path d="M12 21s-7.5-4.6-9.6-9.2C.9 8.3 3 4.5 6.6 4.5c2.1 0 3.6 1.2 5.4 3.2 1.8-2 3.3-3.2 5.4-3.2 3.6 0 5.7 3.8 4.2 7.3C19.5 16.4 12 21 12 21z" fill="rgba(0,0,0,0)" stroke="var(--fx-hot)" stroke-width="2.2"/></svg>'
DOWNLOAD_ICON = '<svg viewBox="0 0 24 24" width="56" height="56"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
EYEDROPPER = '<svg viewBox="0 0 64 64" width="120" height="120"><path d="M46 6l12 12-8 8-3-3-22 22-9 3 3-9 22-22-3-3z" fill="#fff" stroke="#111" stroke-width="3" stroke-linejoin="round"/><circle cx="12" cy="52" r="5" fill="var(--fx-accent)" stroke="#111" stroke-width="2"/></svg>'
RAIL_ICONS = (
    '<div><svg viewBox="0 0 24 24" width="64" height="64"><path d="M12 21s-7.5-4.6-9.6-9.2C.9 8.3 3 4.5 6.6 4.5c2.1 0 3.6 1.2 5.4 3.2 1.8-2 3.3-3.2 5.4-3.2 3.6 0 5.7 3.8 4.2 7.3C19.5 16.4 12 21 12 21z" fill="#fff"/></svg><span>12.4K</span></div>'
    '<div><svg viewBox="0 0 24 24" width="62" height="62"><path d="M4 5h16v11H9l-5 4z" fill="#fff"/></svg><span>318</span></div>'
    '<div><svg viewBox="0 0 24 24" width="62" height="62"><path d="M5 4h14v17l-7-5-7 5z" fill="#fff"/></svg><span>2.1K</span></div>'
    '<div><svg viewBox="0 0 24 24" width="62" height="62"><path d="M14 4l7 7-7 7v-4c-6 0-9 2-11 6 1-6 4-10 11-11z" fill="#fff"/></svg><span>Kongsi</span></div>'
)

# ---------------------------------------------------------------- styles
FX_CSS = r"""
.hfx { position:absolute; left:0; right:0; z-index:30; font-family:"Montserrat",sans-serif; }
.hfx .hfx-ch, .hfx .hfx-ch2 { display:inline-block; }
.hfx-full { position:absolute; left:0; top:0; width:1080px; height:1920px; object-fit:cover; }
.hfx-mask { display:inline-block; overflow:hidden; vertical-align:bottom; padding:0 4px; }

/* 01 kinetic hook */
.hfx-hook { left:60px; right:60px; }
.hfx-hook-row { font-weight:900; font-size:var(--sz); line-height:.92; letter-spacing:-.02em; color:var(--fx-ink);
  -webkit-text-stroke:14px var(--fx-panel); paint-order:stroke fill; white-space:nowrap; }
.hfx-hook-rise { color:var(--fx-accent); }
.hfx-caret { color:var(--fx-accent); }

/* 02 gravity drop */
.hfx-grav { text-align:center; }
.hfx-grav-small { font-family:"Playfair Display",serif; font-style:italic; font-size:calc(var(--sz)*.42); color:var(--fx-accent);
  text-shadow:0 4px 16px rgba(0,0,0,.5); }
.hfx-grav-big { white-space:nowrap; font-family:"Playfair Display",serif; font-weight:700; font-size:var(--sz); line-height:1; color:var(--fx-ink);
  text-shadow:0 10px 30px rgba(0,0,0,.45); }

/* 03 giant captions */
.hfx-giant { left:50px; }
.hfx-giant-slab { display:inline-flex; flex-direction:column; background:var(--fx-panel); padding:18px 36px 22px; }
.hfx-giant-big { font-weight:900; font-size:var(--sz); line-height:.9; color:var(--fx-ink); transform-origin:left center; }
.hfx-giant-small { font-family:"Playfair Display",serif; font-style:italic; font-size:calc(var(--sz)*.62); line-height:1.05; color:var(--fx-accent); }

/* 04 prompt bar + shared caret */
.hfx-prompt { display:flex; justify-content:center; }
.hfx-bar { width:900px; background:var(--fx-paper); border-radius:40px; padding:22px 30px 26px; display:grid;
  grid-template-columns:1fr 80px; grid-template-rows:auto auto; box-shadow:0 14px 40px rgba(0,0,0,.35); color:#111; }
.hfx-bar-label { grid-column:1; font-size:24px; font-weight:800; letter-spacing:.2em; color:var(--fx-muted); }
.hfx-bar-text { grid-column:1; font-size:52px; font-weight:600; white-space:nowrap; overflow:hidden; }
.hfx-bar-send { grid-column:2; grid-row:1/3; align-self:center; justify-self:end; width:72px; height:72px; border-radius:50%;
  background:var(--fx-panel); color:#fff; display:flex; align-items:center; justify-content:center; }
.hfx-bar-caret { display:inline-block; width:4px; height:.95em; background:currentColor; vertical-align:-6px; margin-left:3px; }

/* 05 storyboard deck */
.hfx-card { position:absolute; top:0; aspect-ratio:9/16; border-radius:14px; overflow:hidden; border:6px solid #fff;
  box-shadow:0 12px 30px rgba(0,0,0,.45); background:#222; }
.hfx-card img { width:100%; height:100%; object-fit:cover; display:block; }

/* 06 icon strike */
.hfx-strike { text-align:center; }
.hfx-tiles { display:flex; justify-content:center; gap:40px; }
.hfx-tile { position:relative; width:210px; height:210px; border-radius:44px; background:var(--fx-paper); display:flex; flex-direction:column;
  align-items:center; justify-content:center; box-shadow:0 12px 30px rgba(0,0,0,.4); color:#111; }
.hfx-tile-ico { font-size:110px; line-height:1; }
.hfx-tile-lbl { position:absolute; left:-30px; right:-30px; top:225px; font-size:36px; font-weight:900; color:var(--fx-ink);
  -webkit-text-stroke:9px var(--fx-panel); paint-order:stroke fill; }
.hfx-strike-line { position:absolute; left:-20px; top:-20px; width:250px; height:250px; overflow:visible; }
.hfx-strike-word { margin-top:80px; font-family:"Playfair Display",serif; font-style:italic; font-size:90px; color:var(--fx-ink);
  text-shadow:0 4px 20px rgba(0,0,0,.5); }

/* 07 file drop */
.hfx-drop { display:flex; justify-content:center; }
.hfx-zone { position:relative; width:820px; height:520px; border:5px dashed rgba(255,255,255,.45); border-radius:36px;
  background:color-mix(in srgb, var(--fx-panel) 88%, transparent); display:flex; align-items:center; justify-content:center; }
.hfx-zone-hint { color:var(--fx-ink); text-align:center; font-size:40px; font-weight:700; }
.hfx-file { position:absolute; left:40px; right:40px; top:150px; height:220px; border-radius:24px; background:var(--fx-paper); color:#111;
  display:flex; gap:26px; align-items:center; padding:20px; box-shadow:0 16px 40px rgba(0,0,0,.45); }
.hfx-file img, .hfx-file-ph { width:110px; height:180px; object-fit:cover; border-radius:12px; background:#ccc; }
.hfx-file-txt { flex:1; display:flex; flex-direction:column; gap:8px; }
.hfx-file-txt b { font-size:38px; } .hfx-file-txt span { font-size:28px; color:#666; font-weight:600; }
.hfx-file-bar { height:14px; border-radius:7px; background:#e5e5e5; overflow:hidden; margin-top:8px; }
.hfx-file-bar i { display:block; height:100%; background:var(--fx-good); transform-origin:left; }

/* 08 NLE timeline */
.hfx-nlebox { display:flex; justify-content:center; }
.hfx-nle { position:relative; width:1040px; background:#15171a; border-radius:22px; padding:18px 20px 22px; box-shadow:0 -10px 40px rgba(0,0,0,.4);
  color:#cfd3d8; font-family:"JetBrains Mono",monospace; }
.hfx-nle-head { display:flex; justify-content:space-between; align-items:center; font-size:26px; margin-bottom:10px; }
.hfx-nle-head b { font-family:"Montserrat",sans-serif; color:#fff; } .hfx-nle-tc { color:var(--fx-accent); font-size:30px; }
.hfx-nle-ruler { position:relative; height:28px; margin-left:60px; font-size:16px; color:#7d848c; }
.hfx-nle-ruler span { position:absolute; top:0; }
.hfx-nle-track { display:flex; align-items:center; gap:12px; margin-top:10px; }
.hfx-nle-track em { width:48px; font-style:normal; font-size:20px; color:#7d848c; }
.hfx-nle-row { position:relative; width:960px; height:110px; display:flex; gap:4px; }
.hfx-nle-row.wave { height:80px; background:#1e2a22; border-radius:8px; }
.hfx-nle-row.wave i { position:absolute; bottom:50%; transform:translateY(50%); background:#5fd38a; border-radius:3px; }
.hfx-nle-clip { height:110px; border-radius:8px; overflow:hidden; border:3px solid var(--fx-accent); transform-origin:left; flex:none; }
.hfx-nle-clip img { width:100%; height:100%; object-fit:cover; display:block; }
.hfx-nle-head-line { position:absolute; left:80px; top:70px; bottom:16px; width:4px; background:var(--fx-hot); border-radius:2px; }
.hfx-nle-head-line::before { content:""; position:absolute; top:-10px; left:-10px; border:12px solid transparent; border-top-color:var(--fx-hot); }

/* 09 jiggle delete */
.hfx-jigbox { display:flex; justify-content:center; }
.hfx-jig { position:relative; width:980px; height:360px; background:color-mix(in srgb, var(--fx-paper) 92%, transparent); border-radius:40px;
  box-shadow:0 14px 40px rgba(0,0,0,.4); color:#111; }
.hfx-jig-head { display:flex; justify-content:space-between; padding:26px 40px 0; font-size:24px; letter-spacing:.15em; color:var(--fx-hot); }
.hfx-jig-count { position:relative; color:#888; letter-spacing:0; }
.hfx-jig-count .b { position:absolute; right:0; top:0; white-space:nowrap; }
.hfx-jig-row { position:relative; height:280px; }
.hfx-app { position:absolute; top:40px; width:190px; text-align:center; }
.hfx-app-ico { position:relative; width:170px; height:170px; margin:0 auto; border-radius:40px; background:#fff; border:3px solid #e3e3e3;
  display:flex; align-items:center; justify-content:center; font-size:96px; box-shadow:0 6px 14px rgba(0,0,0,.15); }
.hfx-app-minus { position:absolute; left:-14px; top:-14px; width:50px; height:50px; border-radius:50%; background:#777; color:#fff;
  font-size:44px; line-height:44px; font-weight:900; }
.hfx-app-lbl { font-size:28px; font-weight:700; margin-top:10px; }

/* 10/11/12 graded footage overlays */
.hfx-gradebox, .hfx-eyebox, .hfx-filmbox { top:0; height:1920px; z-index:25; }
.hfx-wipe-line { position:absolute; left:0; top:0; width:6px; height:1920px; margin-left:-3px; background:#fff; box-shadow:0 0 20px rgba(0,0,0,.4); }
.hfx-wipe-knob { position:absolute; top:880px; left:-42px; width:90px; height:90px; border-radius:50%; background:#fff; color:#111;
  display:flex; align-items:center; justify-content:center; font-size:40px; font-weight:900; box-shadow:0 6px 20px rgba(0,0,0,.4); }
.hfx-wipe-tag { position:absolute; top:1000px; font-family:"JetBrains Mono",monospace; font-size:30px; color:#fff; background:rgba(0,0,0,.55);
  padding:8px 16px; border-radius:8px; letter-spacing:.15em; white-space:nowrap; }
.hfx-wipe-tag.l { right:30px; } .hfx-wipe-tag.r { left:30px; }
.hfx-eye-tool { position:absolute; left:0; top:0; filter:drop-shadow(0 8px 14px rgba(0,0,0,.4)); }
.hfx-pal { position:absolute; left:50px; right:50px; background:var(--fx-paper); border-radius:28px; padding:20px 26px; color:#111;
  box-shadow:0 14px 40px rgba(0,0,0,.4); transform-origin:center; }
.hfx-pal-head { display:flex; justify-content:space-between; font-size:22px; letter-spacing:.15em; color:#888; margin-bottom:12px; }
.hfx-pal-row { display:flex; gap:14px; }
.hfx-swatch { flex:1; display:flex; align-items:center; gap:10px; font-family:"JetBrains Mono",monospace; font-size:20px; font-weight:700; }
.hfx-swatch i { width:54px; height:54px; border-radius:12px; border:3px solid #111; flex:none; }
.hfx-lb { position:absolute; left:0; right:0; height:210px; background:#000; }
.hfx-lb.t { top:0; transform-origin:top; } .hfx-lb.b { bottom:0; transform-origin:bottom; }
.hfx-film-label { position:absolute; left:0; right:0; bottom:80px; text-align:center; color:#fff; font-family:"JetBrains Mono",monospace;
  font-size:30px; letter-spacing:.25em; }

/* 13 title card */
.hfx-titlebox { top:0; height:1920px; z-index:40; }
.hfx-tc { position:absolute; inset:0; background:var(--fx-panel); display:flex; flex-direction:column; align-items:center; justify-content:center; }
.hfx-tc-time { position:absolute; top:520px; font-family:"JetBrains Mono",monospace; font-size:34px; letter-spacing:.2em; color:var(--fx-accent); }
.hfx-tc-kicker { font-size:34px; font-weight:800; letter-spacing:.3em; color:var(--fx-accent); margin-bottom:30px; }
.hfx-tc-title { text-align:center; }
.hfx-tc-line { overflow:hidden; font-family:"Playfair Display",serif; font-weight:500; font-size:190px; line-height:1.02; color:var(--fx-ink); }
.hfx-tc-line span { display:inline-block; }
.hfx-tc-rule { width:220px; height:5px; background:var(--fx-accent); margin-top:44px; transform-origin:center; }

/* 14 playing grid */
.hfx-gtile { position:absolute; border-radius:22px; overflow:hidden; border:6px solid #fff; box-shadow:0 12px 30px rgba(0,0,0,.45); }
.hfx-gtile video { width:100%; height:100%; object-fit:cover; display:block; }
.hfx-grid-label { position:absolute; left:0; right:0; text-align:center; font-weight:900; font-size:64px; color:var(--fx-ink);
  -webkit-text-stroke:12px var(--fx-panel); paint-order:stroke fill; }

/* 15 reel feed */
.hfx-feed { top:0; height:1920px; overflow:hidden; z-index:40; background:#000; }
.hfx-reel-col { position:absolute; left:0; top:0; width:1080px; }
.hfx-reel { position:absolute; left:0; width:1080px; height:1920px; overflow:hidden; }
.hfx-reel video { width:100%; height:100%; object-fit:cover; display:block; }
.hfx-reel-shade { position:absolute; inset:0; background:linear-gradient(180deg, transparent 60%, rgba(0,0,0,.6)); }
.hfx-reel-meta { position:absolute; left:40px; right:200px; bottom:230px; color:#fff; display:flex; flex-direction:column; gap:10px; }
.hfx-reel-meta b { font-size:40px; } .hfx-reel-meta span { font-size:34px; font-weight:600; }
.hfx-reel-rail { position:absolute; right:30px; bottom:320px; display:flex; flex-direction:column; gap:34px; align-items:center; color:#fff;
  font-size:26px; font-weight:700; filter:drop-shadow(0 2px 6px rgba(0,0,0,.5)); }
.hfx-reel-rail div { display:flex; flex-direction:column; align-items:center; gap:4px; }

/* 16 video card */
.hfx-vcbox { display:flex; justify-content:center; }
.hfx-vc { width:900px; background:var(--fx-panel); border-radius:30px; overflow:hidden; box-shadow:0 16px 44px rgba(0,0,0,.45); }
.hfx-vc-media { position:relative; height:506px; overflow:hidden; }
.hfx-vc-media video { width:100%; height:100%; object-fit:cover; display:block; }
.hfx-vc-play { position:absolute; left:50%; top:50%; width:130px; height:130px; margin:-65px 0 0 -65px; border-radius:50%;
  background:rgba(255,255,255,.9); color:#111; font-size:56px; display:flex; align-items:center; justify-content:center; padding-left:10px; }
.hfx-vc-prog { position:absolute; left:0; right:0; bottom:0; height:10px; background:rgba(255,255,255,.3); }
.hfx-vc-prog i { display:block; height:100%; background:var(--fx-hot); transform-origin:left; }
.hfx-vc-txt { padding:26px 34px 30px; display:flex; flex-direction:column; gap:8px; }
.hfx-vc-txt b { font-family:"Playfair Display",serif; font-weight:500; font-size:62px; color:var(--fx-ink); line-height:1; }
.hfx-vc-txt span { font-size:28px; font-weight:700; letter-spacing:.12em; color:var(--fx-accent); text-transform:uppercase; }

/* 17 checklist */
.hfx-ckbox { left:auto; width:400px; }
.hfx-ck { position:relative; background:color-mix(in srgb, var(--fx-panel) 92%, transparent); border-radius:22px; padding:20px 18px 18px;
  box-shadow:0 12px 30px rgba(0,0,0,.4); color:rgba(255,255,255,.55); }
.hfx-ck-head { display:flex; justify-content:space-between; font-size:20px; letter-spacing:.18em; color:var(--fx-accent); margin-bottom:10px; padding:0 8px; }
.hfx-ck-count { font-family:"JetBrains Mono",monospace; letter-spacing:0; color:#fff; }
.hfx-ck ul { list-style:none; position:relative; z-index:2; }
.hfx-ck li { display:flex; align-items:center; gap:12px; height:56px; padding:0 12px; font-size:28px; font-weight:800; }
.hfx-ck li .n { font-family:"JetBrains Mono",monospace; font-size:20px; opacity:.7; } .hfx-ck li .t { flex:1; }
.hfx-ck li .k { color:var(--fx-good); transform:scale(0); }
.hfx-ck-hl { position:absolute; left:18px; right:18px; top:62px; height:56px; background:var(--fx-accent); border-radius:12px; z-index:1; }

/* 18/19 comments */
.hfx-ctabox, .hfx-cdrop { display:flex; flex-direction:column; align-items:center; gap:18px; }
.hfx-cm { width:900px; min-height:120px; background:var(--fx-paper); border-radius:60px; padding:18px 26px; display:flex; align-items:center; gap:22px;
  box-shadow:0 14px 40px rgba(0,0,0,.35); color:#111; }
.hfx-av { width:80px; height:80px; border-radius:50%; background:linear-gradient(135deg, var(--fx-accent), var(--fx-hot)); flex:none; }
.hfx-av.s { width:64px; height:64px; background:linear-gradient(135deg, #7dd3fc, #6366f1); }
.hfx-cm-body { flex:1; }
.hfx-cm-ph { font-size:40px; color:#9a9a9a; font-weight:600; }
.hfx-cm-user { font-size:24px; color:#888; font-weight:700; }
.hfx-cm-text { font-size:54px; font-weight:900; letter-spacing:.02em; }
.hfx-cm-send { width:76px; height:76px; border-radius:50%; background:var(--fx-panel); color:#fff; display:flex; align-items:center; justify-content:center; }
.hfx-cm-post { font-size:34px; font-weight:800; color:#fff; background:#c9c9c9; padding:12px 24px; border-radius:30px; }
.hfx-cm-heart { display:none; width:76px; height:76px; align-items:center; justify-content:center; }
.hfx-reply { width:820px; margin-left:80px; background:#fff; border-radius:34px; padding:18px 24px; display:flex; gap:18px; align-items:center;
  box-shadow:0 10px 30px rgba(0,0,0,.3); color:#111; }
.hfx-reply-text { font-size:38px; font-weight:800; }
.hfx-big-word { font-weight:900; font-size:var(--sz); line-height:1; color:var(--fx-ink); -webkit-text-stroke:16px var(--fx-panel); paint-order:stroke fill; }
"""
