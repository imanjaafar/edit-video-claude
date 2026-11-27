#!/usr/bin/env python3
"""Cover the man's aurat (knee to navel) in the original pool-float clip with a tracked mosaic.

No other edits: full length, original resolution, frame rate and audio.

    python3 cover.py <input.mp4> <output.mp4>

Mask keys:
  - "auto"  4.5-10.2 s: MediaPipe pose track (../pelampung/data/pose_track.json) via pelampung/mask.py
  - "wk"    waist + knee points (normalised), buffered along the thigh
  - "hull"  outline points (normalised) of the region, slightly buffered
Between keys the polygons are blended linearly (all are resampled to 24 vertices at fixed angles).
"""
import math, subprocess, sys, pathlib
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "pelampung"))
import mask as M  # noqa: E402

SW, SH = M.SW, M.SH

WK = {  # t: (waist, knee) — far/medium shots
    0.0: ((0.44, 0.58), (0.50, 0.55)),
    0.5: ((0.47, 0.62), (0.55, 0.58)),
    **{t: v for t, v in M.MANUAL.items()},          # 13.0-15.4 floating away
}
def _d(tile, pts):
    """outline drawn on the 1.0-4.0 s debug sheet (crop x500 y350 1200x600, shown at 1/2.4)"""
    tx, ty = tile
    return [((500 + (x - tx) * 2.4) / SW, (350 + (y - ty) * 2.4) / SH) for x, y in pts]


HULL = {  # t: outline — medium shots 1-4 s, close-ups and getting off the float
    1.0: _d((0, 0), [(180, 118), (250, 116), (312, 122), (324, 150), (304, 178), (230, 182), (182, 166)]),
    1.5: _d((500, 0), [(688, 122), (762, 116), (818, 136), (820, 172), (762, 188), (698, 182)]),
    2.0: _d((1000, 0), [(1176, 100), (1252, 90), (1326, 96), (1342, 140), (1326, 174), (1250, 176), (1182, 162)]),
    2.5: _d((1500, 0), [(1686, 80), (1772, 64), (1864, 70), (1888, 120), (1876, 176), (1790, 180), (1696, 154)]),
    3.0: _d((0, 250), [(176, 314), (262, 304), (354, 314), (396, 360), (388, 416), (300, 418), (196, 386)]),
    3.5: _d((500, 250), [(626, 314), (762, 308), (886, 326), (908, 372), (896, 426), (780, 428), (646, 394)]),
    4.0: _d((1000, 250), [(1146, 310), (1262, 304), (1376, 316), (1408, 366), (1396, 416), (1270, 418), (1156, 384)]),
    10.3: [(0.40, 0.28), (0.52, 0.26), (0.64, 0.31), (0.80, 0.44), (0.77, 0.57), (0.66, 0.68), (0.51, 0.62), (0.43, 0.50)],
    10.6: [(0.45, 0.28), (0.61, 0.26), (0.80, 0.35), (0.86, 0.51), (0.76, 0.70), (0.62, 0.80), (0.51, 0.63), (0.45, 0.48)],
    10.9: [(0.41, 0.23), (0.61, 0.23), (0.86, 0.34), (0.94, 0.56), (0.84, 0.94), (0.69, 0.97), (0.57, 0.67), (0.43, 0.56)],
    11.2: [(0.37, 0.08), (0.59, 0.10), (0.83, 0.18), (0.92, 0.38), (0.80, 0.64), (0.62, 0.82), (0.47, 0.72), (0.36, 0.46)],
    11.5: [(0.29, 0.03), (0.61, 0.06), (0.83, 0.16), (0.95, 0.40), (0.86, 0.72), (0.50, 0.76), (0.31, 0.57), (0.26, 0.30)],
    11.8: [(0.41, 0.13), (0.63, 0.13), (0.90, 0.30), (1.00, 0.55), (1.00, 0.88), (0.60, 0.78), (0.43, 0.63)],
    12.1: [(0.39, 0.23), (0.63, 0.23), (0.88, 0.34), (0.98, 0.58), (0.86, 0.78), (0.55, 0.82), (0.41, 0.61)],
    12.4: [(0.51, 0.38), (0.71, 0.38), (0.89, 0.46), (0.94, 0.63), (0.81, 0.74), (0.61, 0.74), (0.51, 0.59)],
    12.7: [(0.54, 0.40), (0.79, 0.42), (0.98, 0.53), (1.00, 0.73), (0.85, 0.82), (0.61, 0.76), (0.53, 0.61)],
    15.6: [(0.61, 0.49), (0.85, 0.51), (0.86, 0.63), (0.61, 0.69)],
    15.9: [(0.63, 0.49), (0.85, 0.52), (0.85, 0.67), (0.63, 0.69)],
    16.2: [(0.61, 0.47), (0.81, 0.49), (0.81, 0.65), (0.61, 0.69)],
    16.5: [(0.54, 0.49), (0.81, 0.53), (0.81, 0.67), (0.54, 0.67)],
    16.8: [(0.61, 0.54), (0.87, 0.57), (0.87, 0.73), (0.61, 0.73)],
    17.1: [(0.58, 0.43), (0.82, 0.43), (0.82, 0.62), (0.58, 0.62)],
    17.4: [(0.57, 0.44), (0.89, 0.44), (0.89, 0.66), (0.57, 0.66)],
    17.7: [(0.69, 0.38), (0.99, 0.38), (0.99, 0.72), (0.69, 0.72)],
    18.0: [(0.83, 0.20), (1.00, 0.20), (1.00, 0.52), (0.83, 0.52)],
    18.2: [(0.84, 0.22), (1.00, 0.22), (1.00, 0.55), (0.84, 0.55)],
    18.4: [(0.92, 0.22), (1.00, 0.22), (1.00, 0.48), (0.92, 0.48)],
}
AUTO = (4.5, 10.2)
END = 18.5


def wk_poly(w, k):
    (wx, wy), (kx, ky) = (w[0] * SW, w[1] * SH), (k[0] * SW, k[1] * SH)
    L = math.hypot(kx - wx, ky - wy) or 100
    ext = (kx + (kx - wx) * 0.15, ky + (ky - wy) * 0.15)
    back = (wx - (kx - wx) * 0.10, wy - (ky - wy) * 0.10 - L * 0.06)
    return M.blob([back, (wx, wy), ((wx + kx) / 2, (wy + ky) / 2), (kx, ky), ext], max(70, L * 0.34))


def hull_poly(pts):
    return M.blob([(x * SW, y * SH) for x, y in pts], 70)


KEYS = {}
for t, (w, k) in WK.items():
    KEYS[round(t, 2)] = wk_poly(w, k)
for t, pts in HULL.items():
    KEYS[round(t, 2)] = hull_poly(pts)
t = AUTO[0]
while t <= AUTO[1] + 1e-6:
    KEYS[round(t, 2)] = M.auto_poly(round(t, 1))
    t = round(t + 0.1, 2)
TIMES = sorted(KEYS)


def poly_at(t):
    if t < TIMES[0] - 1e-6 or t > END:
        return None
    lo = max((k for k in TIMES if k <= t + 1e-9), default=TIMES[0])
    hi = min((k for k in TIMES if k >= t - 1e-9), default=TIMES[-1])
    if hi == lo:
        return KEYS[lo]
    w = (t - lo) / (hi - lo)
    return [(a[0] * (1 - w) + b[0] * w, a[1] * (1 - w) + b[1] * w) for a, b in zip(KEYS[lo], KEYS[hi])]


def main(src, out):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,nb_frames",
                            "-show_entries", "format=duration", "-of", "default=nw=1", src], capture_output=True, text=True, check=True).stdout
    info = dict(l.split("=", 1) for l in probe.split() if "=" in l)
    num, den = map(int, info["r_frame_rate"].split("/"))
    fps = num / den
    n = int(float(info["duration"]) * fps + 0.5)
    mw, mh = SW // 2, SH // 2
    block = 56
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error", "-i", src,
        "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{mw}x{mh}", "-r", f"{num}/{den}", "-i", "-",
        "-filter_complex",
        f"[0:v]split=2[a][b];[b]scale=iw/{block}:ih/{block}:flags=area,scale={SW}:{SH}:flags=neighbor[px];"
        f"[1:v]scale={SW}:{SH}:flags=bilinear,gblur=sigma=3,format=gray[m];[px][m]alphamerge[pm];"
        f"[a][pm]overlay=format=auto:shortest=1,format=yuv420p[v]",
        "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
        "-c:a", "copy", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    masked = 0
    for i in range(n + 2):
        im = Image.new("L", (mw, mh), 0)
        p = poly_at(i / fps)
        if p:
            ImageDraw.Draw(im).polygon([(x / 2, y / 2) for x, y in p], fill=255)
            masked += 1
        try:
            ff.stdin.write(im.tobytes())
        except BrokenPipeError:
            break
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    print(f"{out}: {n} frames @ {fps:g} fps, {masked} masked")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
