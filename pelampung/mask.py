"""Knee-to-waist privacy mask geometry for the pool-float footage.

poly_at(src_t) -> convex polygon (source px, 1920x1072) covering the man's knee-to-waist area,
or None outside the masked ranges. Built from the MediaPipe pose track (data/pose_track.json)
plus hand-placed keys where pose detection failed.
"""
import json, math, pathlib

ROOT = pathlib.Path(__file__).parent
SW, SH = 1920, 1072
AUTO_RANGES = [(4.6, 7.8), (8.3, 10.3)]
MANUAL_RANGE = (13.0, 15.4)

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


TRACK = {float(k): v for k, v in json.loads((ROOT / "data/pose_track.json").read_text()).items()}


JOINTS = ("lhip", "rhip", "lknee", "rknee", "lank", "rank")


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
                     for j in JOINTS}
        return {j: (p[j][0] * SW, p[j][1] * SH) for j in JOINTS}
    taps = [raw(round(tt + d, 1)) for d in (-0.1, 0.0, 0.1)]
    return {j: (sum(tp[j][0] for tp in taps) / 3, sum(tp[j][1] for tp in taps) / 3) for j in taps[0]}


def auto_poly(tt):
    """cover each thigh from above the hip to just past the knee.

    Pose knees on bent/foreshortened legs often sit too close to the hip, so each knee is
    pushed out to at least 64% of the hip->ankle line before extending past it.
    """
    p = auto_points(tt)
    hip = ((p["lhip"][0] + p["rhip"][0]) / 2, (p["lhip"][1] + p["rhip"][1]) / 2)
    pts, lens = [], []
    for side in ("l", "r"):
        h, k, a = p[side + "hip"], p[side + "knee"], p[side + "ank"]
        ha = (a[0] - h[0], a[1] - h[1])
        la = math.hypot(*ha) or 1
        proj = ((k[0] - h[0]) * ha[0] + (k[1] - h[1]) * ha[1]) / la
        if proj < 0.64 * la:            # knee detected too close to the hip
            f = 0.64
            k = (h[0] + ha[0] * f, h[1] + ha[1] * f)
        L = math.dist(h, k) or 100
        lens.append(L)
        past = (k[0] + (k[0] - h[0]) * 0.22, k[1] + (k[1] - h[1]) * 0.22)
        pts += [h, k, past]
    L = max(lens)
    # toward the waist: back along the thigh direction and a little "up"
    kmid = ((pts[1][0] + pts[4][0]) / 2, (pts[1][1] + pts[4][1]) / 2)
    up = (hip[0] + (hip[0] - kmid[0]) * 0.30, hip[1] + (hip[1] - kmid[1]) * 0.30 - L * 0.15)
    return blob(pts + [up], max(90, L * 0.40))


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




def poly_at(t):
    t = round(t, 3)
    if MANUAL_RANGE[0] - 1e-6 <= t <= MANUAL_RANGE[1] + 1e-6:
        return manual_poly(t)
    for a, b_ in AUTO_RANGES:
        if a - 1e-6 <= t <= b_ + 1e-6:
            return auto_poly_t(t)
    return None


def auto_poly_t(t):
    """auto polygon at any time: blend the two nearest 0.1 s keys"""
    lo = math.floor(t * 10 + 1e-9) / 10
    hi = round(lo + 0.1, 1)
    w = (t - lo) / 0.1
    a, b_ = auto_poly(round(lo, 1)), auto_poly(hi)
    return [(pa[0] * (1 - w) + pb[0] * w, pa[1] * (1 - w) + pb[1] * w) for pa, pb in zip(a, b_)]
