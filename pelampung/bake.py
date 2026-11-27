#!/usr/bin/env python3
"""Bake the privacy mosaic (and the blurred fill) into the footage with ffmpeg, so the
HyperFrames render only has to draw text/effects on top.

    python3 bake.py            # -> assets/masked.mp4, assets/bg_blur.mp4

Mask frames come from mask.poly_at() at 30 fps (drawn with PIL at half size, feathered a little).
"""
import subprocess, sys, pathlib
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT))
from mask import poly_at, SW, SH  # noqa: E402

SRC = ROOT / "assets/source.mp4"
OUT = ROOT / "assets/masked.mp4"
BG = ROOT / "assets/bg_blur.mp4"
FPS = 30
MW, MH = SW // 2, SH // 2
BLOCK = 30  # mosaic cell size in source px

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(SRC)],
                           capture_output=True, text=True, check=True).stdout)
n = int(dur * FPS)

ff = subprocess.Popen([
    "ffmpeg", "-y", "-v", "error",
    "-i", str(SRC),
    "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{MW}x{MH}", "-r", str(FPS), "-i", "-",
    "-filter_complex",
    f"[0:v]split=2[a][b];[b]scale=iw/{BLOCK}:ih/{BLOCK}:flags=area,scale={SW}:{SH}:flags=neighbor[px];"
    f"[1:v]scale={SW}:{SH}:flags=bilinear,gblur=sigma=4,format=gray[m];[px][m]alphamerge[pm];"
    f"[a][pm]overlay=format=auto,format=yuv420p[v]",
    "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "15",
    "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)

masked = 0
for i in range(n):
    t = i / FPS
    im = Image.new("L", (MW, MH), 0)
    poly = poly_at(t)
    if poly:
        ImageDraw.Draw(im).polygon([(x / 2, y / 2) for x, y in poly], fill=255)
        masked += 1
    ff.stdin.write(im.tobytes())
ff.stdin.close()
if ff.wait():
    sys.exit("ffmpeg failed")
print(f"{OUT.name}: {n} frames, {masked} with mask")

subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(OUT), "-an",
                "-vf", "scale=480:268,gblur=sigma=10,eq=brightness=-0.10:saturation=1.1,format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-g", "15", "-movflags", "+faststart", str(BG)], check=True)
print(f"{BG.name}: written")
