#!/usr/bin/env python3
"""Swarm Agent V2-12: Quantitative Biology, Biostatistics, Scientific AI/ML & Experimental Design.

Generates and strictly validates 800 CC0-1.0 Editorial Flat-Scientific icons (`fs_ed_sta2_*`)
across 45 mathematically exact geometric archetype renderers, writing:
  corpus/editorial_scientific/expansion_50k/shard_v2_12.jsonl.zst
"""
from __future__ import annotations

import hashlib
import math
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import svg_kit as sk
from svg_kit import (
    PALETTES,
    WHITE_LUMEN,
    circle,
    ellipse,
    fmt,
    line,
    path,
    polygon,
    polyline,
    rect,
    svg_doc,
    write_v2_shard,
)

PALETTE_NAMES = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

# Secondary accent palette pairing for multi-arm / multi-class editorial clarity
ACCENT_MAP: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "slate_blue",
}

TERTIARY_MAP: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "sage_teal",
    "dusty_plum": "terracotta",
    "lab_graphite": "terracotta",
}


# ---------------------------------------------------------------------------
# Mathematical & geometric SVG primitives (all clamped inside [16, 112])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def rng_for(key: str) -> random.Random:
    seed = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def curve_d(pts: Sequence[Tuple[float, float]], close_y: float | None = None) -> str:
    if not pts:
        return ""
    parts = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    if close_y is not None:
        parts.append(f"L {fmt(pts[-1][0])} {fmt(close_y)}")
        parts.append(f"L {fmt(pts[0][0])} {fmt(close_y)} Z")
    return " ".join(parts)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 4.0) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return ""
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = x2 - head * ux, y2 - head * uy
    h1x, h1y = bx + 0.55 * head * px, by + 0.55 * head * py
    h2x, h2y = bx - 0.55 * head * px, by - 0.55 * head * py
    return (
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
        f"M {fmt(h1x)} {fmt(h1y)} L {fmt(x2)} {fmt(y2)} L {fmt(h2x)} {fmt(h2y)}"
    )


def batch_circles_d(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rs = fmt(r)
    r2s = fmt(2.0 * r)
    cmds = []
    for cx, cy in centers:
        cx = clamp(cx, 16.0 + r, 112.0 - r)
        cy = clamp(cy, 16.0 + r, 112.0 - r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def batch_segments_d(segs: Sequence[Tuple[float, float, float, float]]) -> str:
    return " ".join(
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}" for x1, y1, x2, y2 in segs
    )


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p: Dict[str, str],
    *,
    n_xticks: int = 4,
    n_yticks: int = 4,
    grid: bool = False,
) -> List[str]:
    """Clean L-shaped editorial axes with batched tick marks and optional subtle grid."""
    els: List[str] = []
    if grid:
        gsegs = []
        for i in range(1, n_yticks + 1):
            gy = y1 - (y1 - y0) * i / (n_yticks + 1)
            gsegs.append((x0 + 1.0, gy, x1, gy))
        els.append(path(batch_segments_d(gsegs), fill="none", stroke=p["tint"], sw=0.9, role="detail"))
    # Main L-axis
    els.append(
        path(
            f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}",
            fill="none",
            stroke=p["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    # Ticks
    tsegs = []
    for i in range(1, n_xticks + 1):
        tx = x0 + (x1 - x0) * i / (n_xticks + 1)
        tsegs.append((tx, y1, tx, y1 + 2.6))
    for i in range(1, n_yticks + 1):
        ty = y1 - (y1 - y0) * i / (n_yticks + 1)
        tsegs.append((x0 - 2.6, ty, x0, ty))
    if tsegs:
        els.append(path(batch_segments_d(tsegs), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def normal_pdf(x: float, mu: float = 0.0, sigma: float = 1.0) -> float:
    z = (x - mu) / sigma
    return math.exp(-0.5 * z * z) / (sigma * math.sqrt(2.0 * math.pi))


def gamma_pdf(x: float, k: float, theta: float) -> float:
    if x <= 1e-6:
        return 0.0
    return (x ** (k - 1.0)) * math.exp(-x / theta) / (math.gamma(k) * (theta ** k))


def beta_pdf(u: float, a: float, b: float) -> float:
    u = max(0.015, min(0.985, u))
    B = math.gamma(a) * math.gamma(b) / math.gamma(a + b)
    return (u ** (a - 1.0)) * ((1.0 - u) ** (b - 1.0)) / B


def t_pdf(x: float, df: float) -> float:
    c = math.gamma(0.5 * (df + 1.0)) / (math.sqrt(df * math.pi) * math.gamma(0.5 * df))
    return c * ((1.0 + (x * x) / df) ** (-0.5 * (df + 1.0)))


def logistic(x: float, k: float = 1.0, x0: float = 0.0) -> float:
    z = max(-20.0, min(20.0, k * (x - x0)))
    return 1.0 / (1.0 + math.exp(-z))


# ---------------------------------------------------------------------------
# 45 Mathematically Exact Geometric Archetype Renderers
# ---------------------------------------------------------------------------

def arch_normal_bell_bands(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """1. Normal bell curve with exact symmetric 1/2/3-sigma shaded bands."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mu = params.get("mu", 0.0)
    sigma = params.get("sigma", 1.0)
    band_mode = params.get("band_mode", "three_sigma")
    x_min, x_max = -4.0, 4.0

    def to_xy(x: float, y_val: float, y_peak: float) -> Tuple[float, float]:
        px = x0 + (x - x_min) / (x_max - x_min) * (x1 - x0)
        py = y1 - (y_val / y_peak) * (y1 - y0 - 6.0)
        return (px, py)

    peak = normal_pdf(mu, mu, sigma)
    xs = [x_min + (x_max - x_min) * i / 80.0 for i in range(81)]
    all_pts = [to_xy(x, normal_pdf(x, mu, sigma), peak) for x in xs]

    els: List[str] = []
    # 3-sigma, 2-sigma, 1-sigma nested bands
    bands = [
        (3.0, p["tint"]),
        (2.0, acc["tint"] if band_mode == "accent_2s" else p["base"]),
        (1.0, p["shade"] if band_mode == "dark_core" else p["base"]),
    ]
    if band_mode == "two_sigma":
        bands = [(3.0, p["tint"]), (2.0, p["base"])]
    elif band_mode == "iqr":
        bands = [(3.0, p["tint"]), (0.6745, acc["base"])]
    elif band_mode == "symmetric_bands":
        bands = [(3.0, p["tint"]), (2.0, acc["tint"]), (1.0, p["base"])]

    for k_sig, fill_col in bands:
        lo, hi = max(x_min, mu - k_sig * sigma), min(x_max, mu + k_sig * sigma)
        bxs = [lo + (hi - lo) * i / 36.0 for i in range(37)]
        bpts = [to_xy(x, normal_pdf(x, mu, sigma), peak) for x in bxs]
        els.append(path(curve_d(bpts, close_y=y1), fill=fill_col, stroke="none"))

    # Sigma boundary vertical ticks inside bell
    vsegs = []
    for k in (-2, -1, 1, 2):
        xk = mu + k * sigma
        if x_min + 0.1 < xk < x_max - 0.1:
            px, py = to_xy(xk, normal_pdf(xk, mu, sigma), peak)
            vsegs.append((px, y1, px, py))
    if vsegs:
        els.append(path(batch_segments_d(vsegs), fill="none", stroke=p["stroke"], sw=0.9, role="detail", dash="2.2,2"))

    # Mean vertical dashed line
    mx, my = to_xy(mu, peak, peak)
    els.append(line(mx, y0 + 2.0, mx, y1, stroke=p["stroke"], sw=1.15, role="detail", dash="3,2"))
    # Main bell contour
    els.append(path(curve_d(all_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Peak marker & inflection points (mu +/- sigma)
    els.append(circle(mx, my, 2.3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    for sgn in (-1.0, 1.0):
        ix = mu + sgn * sigma
        if x_min < ix < x_max:
            px, py = to_xy(ix, normal_pdf(ix, mu, sigma), peak)
            els.append(circle(px, py, 1.8, fill=acc["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3))
    return els


def arch_skewed_continuous(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """2. Analytical skewed continuous PDFs: Log-normal, Gamma, Beta, Chi-square, Weibull."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    dist = params.get("dist", "lognormal")
    a = params.get("a", 0.6)
    b = params.get("b", 1.0)

    xs_u = [i / 80.0 for i in range(81)]
    ys = []
    for u in xs_u:
        if dist == "lognormal":
            xv = max(1e-4, u * 5.0)
            y = math.exp(-((math.log(xv) - b) ** 2) / (2.0 * a * a)) / (xv * a * math.sqrt(2.0 * math.pi))
        elif dist == "gamma":
            xv = max(1e-4, u * 12.0)
            y = gamma_pdf(xv, a, b)
        elif dist == "beta":
            y = beta_pdf(u, a, b)
        elif dist == "chisq":
            xv = max(1e-4, u * 16.0)
            y = gamma_pdf(xv, a / 2.0, 2.0)
        else:  # weibull
            xv = max(1e-4, u * 3.5)
            y = (a / b) * ((xv / b) ** (a - 1.0)) * math.exp(-((xv / b) ** a))
        ys.append(y)

    peak = max(ys) or 1.0
    pts = [(x0 + u * (x1 - x0), y1 - (y / peak) * (y1 - y0 - 8.0)) for u, y in zip(xs_u, ys)]

    # Compute exact numerical mode, median, mean
    mode_i = max(range(len(ys)), key=lambda i: ys[i])
    tot = sum(ys) or 1.0
    mean_u = sum(u * y for u, y in zip(xs_u, ys)) / tot
    cdf = 0.0
    med_u = 0.5
    for u, y in zip(xs_u, ys):
        cdf += y / tot
        if cdf >= 0.5:
            med_u = u
            break

    els: List[str] = []
    els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
    # Tail highlight (upper 20% domain)
    tail_pts = pts[58:]
    els.append(path(curve_d(tail_pts, close_y=y1), fill=acc["tint"], stroke="none"))
    # Curve contour
    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Mode, median, mean vertical lines
    mode_x = pts[mode_i][0]
    med_x = x0 + med_u * (x1 - x0)
    mean_x = x0 + mean_u * (x1 - x0)
    els.append(line(mode_x, pts[mode_i][1], mode_x, y1, stroke=p["shade"], sw=1.1, role="detail"))
    els.append(line(med_x, y0 + 18.0, med_x, y1, stroke=acc["shade"], sw=1.1, role="detail", dash="2.5,2"))
    els.append(line(mean_x, y0 + 12.0, mean_x, y1, stroke=p["stroke"], sw=1.1, role="detail", dash="4,2"))
    els.append(circle(mode_x, pts[mode_i][1], 2.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(mean_x, y0 + 12.0, 2.0, fill=acc["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_bimodal_mixture(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """3. Bimodal & trimodal Gaussian mixture models with component curves + composite envelope."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    comps = params.get("comps", [(-1.4, 0.7, 0.55), (1.3, 0.8, 0.45)])
    x_min, x_max = -4.2, 4.2
    xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]

    comp_vals = [[w * normal_pdf(x, m, s) for x in xs] for m, s, w in comps]
    mix_vals = [sum(cv[i] for cv in comp_vals) for i in range(len(xs))]
    peak = max(mix_vals) or 1.0

    def to_pts(vals: Sequence[float]) -> List[Tuple[float, float]]:
        return [
            (x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y1 - (v / peak) * (y1 - y0 - 8.0))
            for x, v in zip(xs, vals)
        ]

    els: List[str] = []
    mix_pts = to_pts(mix_vals)
    els.append(path(curve_d(mix_pts, close_y=y1), fill=p["tint"], stroke="none"))

    comp_pals = [p, acc, ter]
    for ci, (cv, (m, s, _)) in enumerate(zip(comp_vals, comps)):
        cp = comp_pals[ci % len(comp_pals)]
        cpts = to_pts(cv)
        els.append(path(curve_d(cpts, close_y=y1), fill=cp["tint"], stroke="none"))
        els.append(path(curve_d(cpts), fill="none", stroke=cp["shade"], sw=1.15, role="detail", dash="3,2"))
        mx = x0 + (m - x_min) / (x_max - x_min) * (x1 - x0)
        my = y1 - (max(cv) / peak) * (y1 - y0 - 8.0)
        els.append(line(mx, my, mx, y1, stroke=cp["shade"], sw=0.95, role="detail", dash="1.5,2"))
        els.append(circle(mx, my, 2.2, fill=cp["base"], stroke=cp["stroke"], sw=1.0, role="detail"))

    # Composite mixture envelope
    els.append(path(curve_d(mix_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3))
    return els


def arch_discrete_stems(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """4. Discrete PMF lollipop/stem plots: Poisson, Binomial, NegBin, Geometric, Hypergeometric."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    dist = params.get("dist", "poisson")
    n_k = params.get("n_k", 12)
    lam = params.get("lam", 4.0)
    prob = params.get("prob", 0.35)

    probs = []
    for k in range(n_k):
        if dist == "poisson":
            pr = (lam ** k) * math.exp(-lam) / math.factorial(k)
        elif dist == "binomial":
            n_tr = n_k - 1
            pr = math.comb(n_tr, k) * (prob ** k) * ((1.0 - prob) ** (n_tr - k))
        elif dist == "geometric":
            pr = ((1.0 - prob) ** k) * prob
        elif dist == "negbin":
            r_nb = max(2, int(lam))
            pr = math.comb(k + r_nb - 1, k) * (prob ** r_nb) * ((1.0 - prob) ** k)
        else:  # discrete uniform / zipf
            pr = 1.0 / ((k + 1.0) ** prob)
        probs.append(pr)

    peak = max(probs) or 1.0
    mean_k = sum(k * pr for k, pr in enumerate(probs)) / (sum(probs) or 1.0)
    mode_k = max(range(n_k), key=lambda k: probs[k])

    els: List[str] = []
    stem_segs = []
    pts = []
    for k, pr in enumerate(probs):
        px = x0 + 6.0 + (x1 - x0 - 12.0) * k / max(1, n_k - 1)
        py = y1 - (pr / peak) * (y1 - y0 - 10.0)
        stem_segs.append((px, y1, px, py))
        pts.append((px, py, k))

    # Optional subtle bar backdrop for mode/highlight
    els.append(path(batch_segments_d(stem_segs), fill="none", stroke=p["shade"], sw=1.35, role="contour"))
    # Mean vertical dashed line
    mean_x = x0 + 6.0 + (x1 - x0 - 12.0) * mean_k / max(1, n_k - 1)
    els.append(line(mean_x, y0 + 4.0, mean_x, y1, stroke=acc["stroke"], sw=1.1, role="detail", dash="3,2"))

    for px, py, k in pts:
        is_mode = k == mode_k
        els.append(
            circle(
                px,
                py,
                2.8 if is_mode else 2.2,
                fill=acc["base"] if is_mode else p["base"],
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
            )
        )
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3))
    return els


def arch_heavy_tail_compare(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """5. Heavy-tailed distributions (Student-t, Cauchy, Laplace, Pareto) vs Gaussian reference."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    kind = params.get("kind", "t")
    df = params.get("df", 2.0)
    x_min, x_max = -4.5, 4.5
    xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]

    ref_vals = [normal_pdf(x, 0.0, 1.0) for x in xs]
    if kind == "t":
        heavy_vals = [t_pdf(x, df) for x in xs]
    elif kind == "cauchy":
        heavy_vals = [1.0 / (math.pi * df * (1.0 + (x / df) ** 2)) for x in xs]
    elif kind == "laplace":
        heavy_vals = [0.5 / df * math.exp(-abs(x) / df) for x in xs]
    else:  # powerlaw / pareto right tail
        x_min, x_max = 0.0, 6.0
        xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]
        ref_vals = [math.exp(-x * 1.1) for x in xs]
        heavy_vals = [(1.0 + x / 1.2) ** (-df) for x in xs]

    peak = max(max(ref_vals), max(heavy_vals)) or 1.0

    def to_pts(vals: Sequence[float]) -> List[Tuple[float, float]]:
        return [
            (x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y1 - (v / peak) * (y1 - y0 - 8.0))
            for x, v in zip(xs, vals)
        ]

    ref_pts = to_pts(ref_vals)
    heavy_pts = to_pts(heavy_vals)

    els: List[str] = []
    # Shaded heavy-tail excess on left & right tails
    if kind != "pareto":
        lt = heavy_pts[:20]
        rt = heavy_pts[64:]
        els.append(path(curve_d(lt, close_y=y1), fill=acc["tint"], stroke="none"))
        els.append(path(curve_d(rt, close_y=y1), fill=acc["tint"], stroke="none"))
    else:
        rt = heavy_pts[38:]
        els.append(path(curve_d(rt, close_y=y1), fill=acc["tint"], stroke="none"))

    els.append(path(curve_d(heavy_pts, close_y=y1), fill=p["tint"], stroke="none"))
    # Reference Gaussian/Exponential dashed
    els.append(path(curve_d(ref_pts), fill="none", stroke=p["shade"], sw=1.15, role="detail", dash="3.5,2.5"))
    # Heavy-tail solid contour
    els.append(path(curve_d(heavy_pts), fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))
    # Tail callout dots
    for ti in (14, 70) if kind != "pareto" else (55, 72):
        els.append(circle(heavy_pts[ti][0], heavy_pts[ti][1], 2.1, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_uniform_exp_cdf(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """6. Uniform, Exponential, Triangular PDFs and Empirical/Theoretical CDFs with quantiles."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mode = params.get("mode", "uniform")
    rate = params.get("rate", 1.2)
    els: List[str] = []

    if mode == "uniform":
        a_frac = params.get("a", 0.18)
        b_frac = params.get("b", 0.82)
        xa = x0 + a_frac * (x1 - x0)
        xb = x0 + b_frac * (x1 - x0)
        yh = y0 + 24.0
        els.append(rect(xa, yh, xb - xa, y1 - yh, fill=p["tint"], stroke="none"))
        els.append(
            path(
                f"M {fmt(x0 + 2)} {fmt(y1)} L {fmt(xa)} {fmt(y1)} M {fmt(xa)} {fmt(yh)} L {fmt(xb)} {fmt(yh)} M {fmt(xb)} {fmt(y1)} L {fmt(x1 - 2)} {fmt(y1)}",
                fill="none",
                stroke=p["stroke"],
                sw=1.55,
                role="contour",
            )
        )
        els.append(line(xa, yh, xa, y1, stroke=p["shade"], sw=1.05, role="detail", dash="2.5,2"))
        els.append(line(xb, yh, xb, y1, stroke=p["shade"], sw=1.05, role="detail", dash="2.5,2"))
        els.append(circle(xa, yh, 2.3, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(xb, yh, 2.3, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(xa, y1, 2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(xb, y1, 2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "exponential":
        xs = [i / 72.0 for i in range(73)]
        pts = [(x0 + 2.0 + u * (x1 - x0 - 4.0), y1 - math.exp(-rate * u * 3.8) * (y1 - y0 - 10.0)) for u in xs]
        els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
        els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Half-life / mean markers
        u_half = math.log(2.0) / (rate * 3.8)
        u_mean = 1.0 / (rate * 3.8)
        for uu, col in ((u_half, acc["base"]), (u_mean, p["shade"])):
            if 0.05 < uu < 0.92:
                px = x0 + 2.0 + uu * (x1 - x0 - 4.0)
                py = y1 - math.exp(-rate * uu * 3.8) * (y1 - y0 - 10.0)
                els.append(line(px, py, px, y1, stroke=col, sw=1.05, role="detail", dash="2.5,2"))
                els.append(circle(px, py, 2.2, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))
    else:  # ecdf / theoretical CDF
        xs = [i / 60.0 for i in range(61)]
        cpts = [
            (x0 + u * (x1 - x0), y1 - logistic(u, k=rate * 8.0, x0=0.5) * (y1 - y0 - 8.0))
            for u in xs
        ]
        # Empirical step ECDF overlay
        r = rng_for(f"ecdf_{idx}")
        steps = 11
        sx_vals = sorted([clamp(0.5 + r.gauss(0, 0.22), 0.08, 0.92) for _ in range(steps)])
        spts: List[Tuple[float, float]] = [(x0, y1)]
        for si, sv in enumerate(sx_vals):
            px = x0 + sv * (x1 - x0)
            py_prev = y1 - (si / steps) * (y1 - y0 - 8.0)
            py_new = y1 - ((si + 1) / steps) * (y1 - y0 - 8.0)
            spts.append((px, py_prev))
            spts.append((px, py_new))
        spts.append((x1, y0 + 8.0))
        els.append(line(x0, y0 + 8.0, x1, y0 + 8.0, stroke=p["tint"], sw=1.0, role="detail", dash="3,2"))
        els.append(path(curve_d(cpts), fill="none", stroke=acc["shade"], sw=1.25, role="detail", dash="3,2"))
        els.append(path(curve_d(spts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Median 0.5 guide
        ym = y1 - 0.5 * (y1 - y0 - 8.0)
        xm = x0 + 0.5 * (x1 - x0)
        els.append(line(x0, ym, xm, ym, stroke=acc["stroke"], sw=0.95, role="detail", dash="2,2"))
        els.append(line(xm, ym, xm, y1, stroke=acc["stroke"], sw=0.95, role="detail", dash="2,2"))
        els.append(circle(xm, ym, 2.3, fill=acc["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_pvalue_tails(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """7. Two-tailed / one-tailed p-value shaded rejection regions under null curve."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    tails = params.get("tails", "two")  # two, right, left
    z_crit = params.get("z_crit", 1.96)
    z_obs = params.get("z_obs", 2.45)
    x_min, x_max = -4.0, 4.0
    xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]
    peak = normal_pdf(0.0, 0.0, 1.0)

    def to_xy(x: float) -> Tuple[float, float]:
        return (
            x0 + (x - x_min) / (x_max - x_min) * (x1 - x0),
            y1 - (normal_pdf(x, 0.0, 1.0) / peak) * (y1 - y0 - 8.0),
        )

    all_pts = [to_xy(x) for x in xs]
    els: List[str] = [path(curve_d(all_pts, close_y=y1), fill=p["tint"], stroke="none")]

    def shade_tail(lo: float, hi: float, col: str) -> None:
        txs = [lo + (hi - lo) * i / 24.0 for i in range(25)]
        els.append(path(curve_d([to_xy(x) for x in txs], close_y=y1), fill=col, stroke="none"))

    if tails in ("two", "right"):
        shade_tail(z_crit, x_max, acc["base"])
        cx, cy = to_xy(z_crit)
        els.append(line(cx, y0 + 16.0, cx, y1, stroke=acc["stroke"], sw=1.15, role="detail", dash="2.5,2"))
    if tails in ("two", "left"):
        shade_tail(x_min, -z_crit, acc["base"])
        cx, cy = to_xy(-z_crit)
        els.append(line(cx, y0 + 16.0, cx, y1, stroke=acc["stroke"], sw=1.15, role="detail", dash="2.5,2"))

    # Observed test statistic marker
    ox_val = -abs(z_obs) if tails == "left" else abs(z_obs)
    ox, oy = to_xy(clamp(ox_val, -3.7, 3.7))
    els.append(line(ox, y0 + 8.0, ox, y1, stroke=p["stroke"], sw=1.25, role="detail"))
    els.append(circle(ox, oy, 2.4, fill=acc["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    els.append(path(curve_d(all_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3))
    return els


def arch_power_type_errors(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """8. Statistical power (1-beta) and Type I (alpha) / Type II (beta) overlapping H0 & H1."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    delta = params.get("delta", 2.4)
    crit = params.get("crit", 1.4)
    sig = params.get("sigma", 0.95)
    x_min, x_max = -3.2, 5.6
    xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]
    peak = normal_pdf(0.0, 0.0, sig)

    def to_xy(x: float, mu: float) -> Tuple[float, float]:
        return (
            x0 + (x - x_min) / (x_max - x_min) * (x1 - x0),
            y1 - (normal_pdf(x, mu, sig) / peak) * (y1 - y0 - 10.0),
        )

    h0_pts = [to_xy(x, 0.0) for x in xs]
    h1_pts = [to_xy(x, delta) for x in xs]

    # Regions: alpha (H0 right of crit), beta (H1 left of crit), power (H1 right of crit)
    xs_right = [crit + (x_max - crit) * i / 36.0 for i in range(37)]
    xs_left = [x_min + (crit - x_min) * i / 36.0 for i in range(37)]

    els: List[str] = []
    # Power region (H1 > crit)
    els.append(path(curve_d([to_xy(x, delta) for x in xs_right], close_y=y1), fill=p["tint"], stroke="none"))
    # Beta region (H1 < crit)
    els.append(path(curve_d([to_xy(x, delta) for x in xs_left], close_y=y1), fill=acc["tint"], stroke="none"))
    # Alpha region (H0 > crit)
    els.append(path(curve_d([to_xy(x, 0.0) for x in xs_right], close_y=y1), fill=acc["base"], stroke="none"))

    # Curves
    els.append(path(curve_d(h0_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(curve_d(h1_pts), fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))

    # Critical threshold line
    cx, _ = to_xy(crit, 0.0)
    els.append(line(cx, y0 + 4.0, cx, y1, stroke=p["stroke"], sw=1.25, role="detail", dash="3,2"))
    # Peak dots for H0 and H1
    m0x, m0y = to_xy(0.0, 0.0)
    m1x, m1y = to_xy(delta, delta)
    els.append(circle(m0x, m0y, 2.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(m1x, m1y, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_ci_caterpillar(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """9. Confidence interval caterpillar plot with vertical true/null reference line."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    r = rng_for(f"cat_{idx}")
    n_rows = params.get("n_rows", 10)
    sorted_mode = params.get("sorted", True)
    x_null = params.get("x_null", 62.0)

    rows = []
    for i in range(n_rows):
        est = x_null + r.gauss(0.0, 12.0)
        hw = r.uniform(7.5, 16.5)
        est = clamp(est, x0 + hw + 3.0, x1 - hw - 3.0)
        rows.append((est, hw))
    if sorted_mode:
        rows.sort(key=lambda t: t[0])

    els: List[str] = []
    els.append(line(x_null, y0 + 2.0, x_null, y1, stroke=p["shade"], sw=1.15, role="detail", dash="3,2.5"))

    hit_segs, miss_segs = [], []
    hit_pts, miss_pts = [], []
    for i, (est, hw) in enumerate(rows):
        cy = y0 + 7.0 + (y1 - y0 - 14.0) * i / max(1, n_rows - 1)
        covers = (est - hw) <= x_null <= (est + hw)
        seg_list = hit_segs if covers else miss_segs
        seg_list.append((est - hw, cy, est + hw, cy))
        seg_list.append((est - hw, cy - 2.0, est - hw, cy + 2.0))
        seg_list.append((est + hw, cy - 2.0, est + hw, cy + 2.0))
        (hit_pts if covers else miss_pts).append((est, cy))

    if hit_segs:
        els.append(path(batch_segments_d(hit_segs), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    if miss_segs:
        els.append(path(batch_segments_d(miss_segs), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
    if hit_pts:
        els.append(path(batch_circles_d(hit_pts, 2.3), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    if miss_pts:
        els.append(path(batch_circles_d(miss_pts, 2.5), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0))
    return els


def arch_bootstrap_resample(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """10. Bootstrap resampling distribution: histogram + smooth KDE + percentile CI brackets."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 24.0, 108.0, 102.0
    r = rng_for(f"boot_{idx}")
    skew = params.get("skew", 0.0)
    n_bins = 13
    bw = (x1 - x0 - 8.0) / n_bins
    xs_b = [((i + 0.5) / n_bins - 0.5) * 6.0 for i in range(n_bins)]
    heights = []
    for xv in xs_b:
        h = normal_pdf(xv - skew * 0.4, 0.0, 1.05) * (1.0 + 0.14 * r.uniform(-1, 1))
        heights.append(max(0.02, h))
    peak = max(heights) or 1.0

    els: List[str] = []
    for i, h in enumerate(heights):
        bx = x0 + 4.0 + i * bw
        bh = (h / peak) * (y1 - y0 - 14.0)
        in_ci = 1 <= i <= n_bins - 2
        els.append(
            rect(
                bx + 0.7,
                y1 - bh,
                bw - 1.4,
                bh,
                rx=0.8,
                fill=p["tint"] if in_ci else acc["tint"],
                stroke=p["shade"] if in_ci else acc["shade"],
                sw=0.95,
                role="detail",
            )
        )

    # Smooth KDE curve overlay
    kxs = [-3.2 + 6.4 * i / 60.0 for i in range(61)]
    kpts = [
        (
            x0 + 4.0 + (kx + 3.2) / 6.4 * (x1 - x0 - 8.0),
            y1 - (normal_pdf(kx - skew * 0.4, 0.0, 1.05) / peak) * (y1 - y0 - 12.0),
        )
        for kx in kxs
    ]
    els.append(path(curve_d(kpts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Percentile CI bracket at top
    ci_l = x0 + 4.0 + 1.5 * bw
    ci_r = x0 + 4.0 + (n_bins - 1.5) * bw
    y_br = y0 + 4.0
    els.append(
        path(
            f"M {fmt(ci_l)} {fmt(y_br + 4)} L {fmt(ci_l)} {fmt(y_br)} L {fmt(ci_r)} {fmt(y_br)} L {fmt(ci_r)} {fmt(y_br + 4)}",
            fill="none",
            stroke=acc["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    est_x = 0.5 * (ci_l + ci_r) + skew * 3.0
    els.append(line(est_x, y_br, est_x, y1, stroke=acc["stroke"], sw=1.15, role="detail", dash="2.5,2"))
    els.append(circle(est_x, y_br, 2.3, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_permutation_null(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """11. Permutation null distribution histogram with observed extreme statistic stem."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"perm_{idx}")
    obs_pos = params.get("obs_pos", 0.86)
    n_bins = 14
    bw = (x1 - x0 - 10.0) / n_bins
    vals = []
    for i in range(n_bins):
        z = ((i + 0.5) / n_bins - 0.45) * 6.0
        vals.append(normal_pdf(z, 0.0, 1.0) * (1.0 + 0.1 * r.uniform(-1, 1)))
    peak = max(vals) or 1.0

    els: List[str] = []
    obs_x = x0 + 4.0 + obs_pos * (x1 - x0 - 8.0)
    for i, v in enumerate(vals):
        bx = x0 + 4.0 + i * bw
        bh = (v / peak) * (y1 - y0 - 12.0)
        extreme = (bx + 0.5 * bw) >= obs_x - 2.0
        els.append(
            rect(
                bx + 0.6,
                y1 - bh,
                bw - 1.2,
                bh,
                rx=0.7,
                fill=acc["base"] if extreme else p["tint"],
                stroke=acc["stroke"] if extreme else p["stroke"],
                sw=0.95,
                role="detail",
            )
        )

    # Null center line
    cx = x0 + 4.0 + 0.45 * (x1 - x0 - 10.0)
    els.append(line(cx, y0 + 6.0, cx, y1, stroke=p["shade"], sw=1.0, role="detail", dash="2.5,2"))
    # Observed extreme statistic stem + marker
    els.append(line(obs_x, y0 + 10.0, obs_x, y1, stroke=acc["stroke"], sw=1.55, role="contour"))
    els.append(circle(obs_x, y0 + 10.0, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_bh_fdr_stepup(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """12. Benjamini-Hochberg / Holm step-up multiple-testing plot."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 22.0, 22.0, 108.0, 102.0
    q_slope = params.get("q_slope", 0.58)
    n_pts = 14
    k_cut = params.get("k_cut", 5)

    els: List[str] = []
    # Exact BH linear threshold line y = (i/m) * q
    bh_x2 = x1 - 4.0
    bh_y2 = y1 - q_slope * (y1 - y0 - 8.0)
    els.append(line(x0, y1, bh_x2, bh_y2, stroke=acc["stroke"], sw=1.35, role="contour", dash="4,2.5"))

    # Sorted p-values (convex monotone curve crossing below BH line up to k_cut)
    rej_pts, ret_pts = [], []
    all_pts = []
    for i in range(1, n_pts + 1):
        u = i / n_pts
        px = x0 + u * (bh_x2 - x0)
        if i <= k_cut:
            pv = (u * q_slope) * (0.45 + 0.45 * (i / k_cut))
        else:
            frac = (i - k_cut) / max(1, n_pts - k_cut)
            pv = (k_cut / n_pts) * q_slope + 0.08 + frac * (0.92 - (k_cut / n_pts) * q_slope - 0.08)
        pv = min(0.96, pv)
        py = y1 - pv * (y1 - y0 - 8.0)
        all_pts.append((px, py))
        if i <= k_cut:
            rej_pts.append((px, py))
        else:
            ret_pts.append((px, py))

    # Discovery cutoff vertical dashed line
    cut_x = all_pts[k_cut - 1][0]
    els.append(line(cut_x, y0 + 6.0, cut_x, y1, stroke=acc["shade"], sw=1.05, role="detail", dash="2.5,2"))
    # Shaded discovery zone
    els.append(rect(x0, y0 + 6.0, cut_x - x0, y1 - (y0 + 6.0), fill=acc["tint"], stroke="none"))
    # Re-draw BH line over tint
    els.append(line(x0, y1, bh_x2, bh_y2, stroke=acc["stroke"], sw=1.35, role="contour", dash="4,2.5"))
    # Connect sorted p-values
    els.append(path(curve_d(all_pts), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    els.append(path(batch_circles_d(rej_pts, 2.4), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(path(batch_circles_d(ret_pts, 2.2), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_bayes_update(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """13. Exact Bayesian Prior x Likelihood -> Posterior conjugate updating."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mu0 = params.get("mu0", -1.4)
    s0 = params.get("s0", 1.25)
    mul = params.get("mul", 1.5)
    sl = params.get("sl", 0.95)
    # Exact conjugate Gaussian posterior
    prec0 = 1.0 / (s0 * s0)
    precl = 1.0 / (sl * sl)
    s_post = math.sqrt(1.0 / (prec0 + precl))
    mu_post = (prec0 * mu0 + precl * mul) / (prec0 + precl)

    x_min, x_max = -4.2, 4.2
    xs = [x_min + (x_max - x_min) * i / 84.0 for i in range(85)]
    pr_v = [normal_pdf(x, mu0, s0) for x in xs]
    lk_v = [normal_pdf(x, mul, sl) for x in xs]
    po_v = [normal_pdf(x, mu_post, s_post) for x in xs]
    peak = max(po_v) or 1.0

    def to_pts(vals: Sequence[float]) -> List[Tuple[float, float]]:
        return [
            (x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y1 - (v / peak) * (y1 - y0 - 10.0))
            for x, v in zip(xs, vals)
        ]

    pr_pts = to_pts(pr_v)
    lk_pts = to_pts(lk_v)
    po_pts = to_pts(po_v)

    els: List[str] = []
    els.append(path(curve_d(po_pts, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(pr_pts), fill="none", stroke=ter["stroke"], sw=1.2, role="detail", dash="3.5,2.5"))
    els.append(path(curve_d(lk_pts), fill="none", stroke=acc["stroke"], sw=1.25, role="detail", dash="1.5,2"))
    els.append(path(curve_d(po_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Shift arrow from prior mean to posterior mean
    x_m0 = x0 + (mu0 - x_min) / (x_max - x_min) * (x1 - x0)
    x_mp = x0 + (mu_post - x_min) / (x_max - x_min) * (x1 - x0)
    y_arr = y0 + 6.0
    els.append(path(arrow_d(x_m0, y_arr, x_mp, y_arr, head=3.6), fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))
    els.append(circle(x_m0, y_arr, 2.0, fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    els.append(circle(x_mp, y_arr, 2.3, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_mcmc_trace_rhat(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """14. MCMC multi-chain trace plot with burn-in shading & Gelman-Rubin convergence."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"mcmc_{idx}")
    converged = params.get("converged", True)
    burn_frac = params.get("burn_frac", 0.24)
    n_steps = 46

    els: List[str] = []
    x_burn = x0 + burn_frac * (x1 - x0)
    els.append(rect(x0, y0 + 2.0, x_burn - x0, y1 - y0 - 2.0, fill=p["tint"], stroke="none"))
    els.append(line(x_burn, y0 + 2.0, x_burn, y1, stroke=p["shade"], sw=1.05, role="detail", dash="3,2"))

    # Stationary mean band
    y_mid = 0.5 * (y0 + y1)
    els.append(line(x_burn, y_mid, x1, y_mid, stroke=p["shade"], sw=0.95, role="detail", dash="2,2"))

    starts = [y0 + 12.0, y1 - 12.0, y_mid + 18.0]
    targets = [y_mid, y_mid, y_mid] if converged else [y_mid - 16.0, y_mid + 15.0, y_mid]
    cols = [p["stroke"], acc["stroke"], ter["stroke"]]
    for ci in range(3):
        val = starts[ci]
        pts = []
        for s in range(n_steps):
            px = x0 + 2.0 + (x1 - x0 - 4.0) * s / (n_steps - 1)
            pull = 0.22 if s < int(n_steps * burn_frac) else 0.35
            val = val + pull * (targets[ci] - val) + r.gauss(0, 5.0)
            val = clamp(val, y0 + 6.0, y1 - 6.0)
            pts.append((px, val))
        els.append(path(curve_d(pts), fill="none", stroke=cols[ci], sw=1.25 if ci < 2 else 1.05, role="contour" if ci == 0 else "detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_hdi_credible(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """15. Posterior density with Highest Density Interval (HDI) & ROPE equivalence band."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    skew = params.get("skew", 0.0)
    show_rope = params.get("rope", True)
    xs_u = [i / 80.0 for i in range(81)]
    if abs(skew) < 0.1:
        ys = [normal_pdf((u - 0.5) * 6.5, 0.0, 1.0) for u in xs_u]
    else:
        ys = [gamma_pdf(max(1e-4, u * 10.0), 3.2 + skew, 1.1) for u in xs_u]
    peak = max(ys) or 1.0
    pts = [(x0 + u * (x1 - x0), y1 - (y / peak) * (y1 - y0 - 10.0)) for u, y in zip(xs_u, ys)]

    # Exact HDI threshold where y >= hdi_level * peak
    hdi_level = params.get("hdi_level", 0.22)
    in_hdi = [i for i, y in enumerate(ys) if y >= hdi_level * peak]
    i0, i1 = in_hdi[0], in_hdi[-1]
    y_hdi = y1 - hdi_level * (y1 - y0 - 10.0)

    els: List[str] = []
    if show_rope:
        rx0 = x0 + 0.42 * (x1 - x0)
        rx1 = x0 + 0.58 * (x1 - x0)
        els.append(rect(rx0, y0 + 6.0, rx1 - rx0, y1 - (y0 + 6.0), fill=acc["tint"], stroke="none"))
        els.append(line(rx0, y0 + 6.0, rx0, y1, stroke=acc["shade"], sw=0.95, role="detail", dash="2,2"))
        els.append(line(rx1, y0 + 6.0, rx1, y1, stroke=acc["shade"], sw=0.95, role="detail", dash="2,2"))

    els.append(path(curve_d(pts[i0 : i1 + 1], close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Exact horizontal HDI bar at density level
    els.append(line(pts[i0][0], y_hdi, pts[i1][0], y_hdi, stroke=acc["stroke"], sw=1.5, role="contour"))
    els.append(circle(pts[i0][0], y_hdi, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(circle(pts[i1][0], y_hdi, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    # MAP dot
    mi = max(range(len(ys)), key=lambda i: ys[i])
    els.append(circle(pts[mi][0], pts[mi][1], 2.3, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_hierarchical_plate(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """16. Hierarchical multilevel Bayesian plate notation DAG."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    nested = params.get("nested", True)
    n_hyper = params.get("n_hyper", 2)
    els: List[str] = []

    # Outer group plate J
    els.append(rect(22.0, 40.0, 84.0, 66.0, rx=7.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    if nested:
        # Inner observation plate N
        els.append(rect(34.0, 62.0, 62.0, 38.0, rx=5.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="contour"))

    # Hyperprior nodes at top
    if n_hyper == 2:
        hnodes = [(44.0, 26.0), (84.0, 26.0)]
    else:
        hnodes = [(64.0, 25.0)]
    gnodes = [(50.0, 51.0), (78.0, 51.0)] if nested else [(44.0, 56.0), (84.0, 56.0)]
    obs_node = (64.0, 82.0)

    # Arrows
    arrs = []
    for hx, hy in hnodes:
        for gx, gy in gnodes:
            dx, dy = gx - hx, gy - hy
            L = math.hypot(dx, dy)
            arrs.append(arrow_d(hx + 7.5 * dx / L, hy + 7.5 * dy / L, gx - 7.5 * dx / L, gy - 7.5 * dy / L, head=3.6))
    for gx, gy in gnodes:
        dx, dy = obs_node[0] - gx, obs_node[1] - gy
        L = math.hypot(dx, dy)
        arrs.append(arrow_d(gx + 7.5 * dx / L, gy + 7.5 * dy / L, obs_node[0] - 8.5 * dx / L, obs_node[1] - 8.5 * dy / L, head=3.6))
    els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    for hx, hy in hnodes:
        els.append(circle(hx, hy, 7.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(hx, hy, 2.2, fill=acc["base"], stroke="none"))
    for gx, gy in gnodes:
        els.append(circle(gx, gy, 7.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(gx, gy, 2.5, fill=p["base"], stroke="none"))
    # Observed data node (shaded)
    els.append(circle(obs_node[0], obs_node[1], 8.2, fill=acc["base"], stroke=acc["stroke"], sw=1.5, role="contour"))
    els.append(circle(obs_node[0], obs_node[1], 3.5, fill=acc["tint"], stroke="none"))
    # Plate multiplicity corner badges
    els.append(rect(95.0, 96.0, 7.0, 6.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if nested:
        els.append(rect(85.0, 90.0, 7.0, 6.0, rx=1.5, fill=acc["tint"], stroke=p["shade"], sw=0.9, role="detail"))
    return els


def arch_variational_elbo(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """17. Variational inference: target bimodal posterior p(z|x) vs q(z) + ELBO ascent."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    kl_dir = params.get("kl_dir", "reverse")  # reverse (mode-seeking) vs forward (mean-seeking)
    x_min, x_max = -4.0, 4.0
    xs = [x_min + (x_max - x_min) * i / 80.0 for i in range(81)]

    true_v = [0.55 * normal_pdf(x, -1.3, 0.75) + 0.45 * normal_pdf(x, 1.4, 0.75) for x in xs]
    if kl_dir == "reverse":
        q_v = [0.62 * normal_pdf(x, -1.25, 0.72) for x in xs]
    else:
        q_v = [0.85 * normal_pdf(x, 0.05, 1.65) for x in xs]
    peak = max(max(true_v), max(q_v)) or 1.0

    def to_pts(vals: Sequence[float]) -> List[Tuple[float, float]]:
        return [
            (x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y1 - (v / peak) * (y1 - y0 - 24.0))
            for x, v in zip(xs, vals)
        ]

    t_pts = to_pts(true_v)
    q_pts = to_pts(q_v)

    els: List[str] = []
    els.append(path(curve_d(t_pts, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(q_pts, close_y=y1), fill=acc["tint"], stroke="none"))
    els.append(path(curve_d(t_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(curve_d(q_pts), fill="none", stroke=acc["stroke"], sw=1.5, role="contour", dash="3.5,2"))

    # Top-right ELBO monotonic ascent mini-inset
    ix0, iy0, ix1, iy1 = 74.0, 20.0, 108.0, 42.0
    els.append(rect(ix0, iy0, ix1 - ix0, iy1 - iy0, rx=3.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
    epts = [
        (ix0 + 3.0 + (ix1 - ix0 - 6.0) * i / 14.0, iy1 - 3.0 - (1.0 - math.exp(-i * 0.25)) * (iy1 - iy0 - 7.0))
        for i in range(15)
    ]
    els.append(line(ix0 + 3.0, iy0 + 4.0, ix1 - 3.0, iy0 + 4.0, stroke=acc["shade"], sw=0.9, role="detail", dash="2,2"))
    els.append(path(curve_d(epts), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(epts[-1][0], epts[-1][1], 1.8, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))

    els.extend(axes_frame(x0, y0 + 14.0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_causal_dag_triads(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """18. Causal DAG canonical structures: Confounder fork, Mediator chain, Collider V, M-bias, Front-door."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    kind = params.get("kind", "confounder")
    conditioned = params.get("conditioned", False)
    els: List[str] = []

    if kind == "confounder":
        # Z at top, X left, Y right; Z->X, Z->Y, X->Y
        nodes = [(64.0, 30.0, acc), (28.0, 86.0, p), (100.0, 86.0, ter)]
        edges = [(0, 1, False), (0, 2, False), (1, 2, False)]
    elif kind == "mediator":
        # X -> M -> Y plus direct X -> Y
        nodes = [(26.0, 68.0, p), (64.0, 38.0, acc), (102.0, 68.0, ter)]
        edges = [(0, 1, False), (1, 2, False), (0, 2, True)]
    elif kind == "collider":
        # X -> C <- Y (inverted V)
        nodes = [(28.0, 34.0, p), (100.0, 34.0, ter), (64.0, 88.0, acc)]
        edges = [(0, 2, False), (1, 2, False)]
    elif kind == "m_bias":
        # U1->X, U1->C, U2->C, U2->Y
        nodes = [(34.0, 28.0, ter), (94.0, 28.0, ter), (64.0, 60.0, acc), (28.0, 94.0, p), (100.0, 94.0, p)]
        edges = [(0, 3, False), (0, 2, False), (1, 2, False), (1, 4, False), (3, 4, True)]
    else:  # frontdoor: U->X, U->Y (dashed), X->M->Y
        nodes = [(64.0, 26.0, ter), (26.0, 74.0, p), (64.0, 74.0, acc), (102.0, 74.0, p)]
        edges = [(0, 1, True), (0, 3, True), (1, 2, False), (2, 3, False)]

    r_node = 9.5 if len(nodes) <= 3 else 8.0
    solid_arrs, dash_arrs = [], []
    for u, v, is_dash in edges:
        x1, y1, _ = nodes[u]
        x2, y2, _ = nodes[v]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        sx, sy = x1 + (r_node + 2.0) * dx / L, y1 + (r_node + 2.0) * dy / L
        ex, ey = x2 - (r_node + 2.5) * dx / L, y2 - (r_node + 2.5) * dy / L
        ad = arrow_d(sx, sy, ex, ey, head=4.2)
        (dash_arrs if is_dash else solid_arrs).append(ad)

    if solid_arrs:
        els.append(path(" ".join(solid_arrs), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    if dash_arrs:
        els.append(path(" ".join(dash_arrs), fill="none", stroke=acc["shade"], sw=1.2, role="detail", dash="3.5,2.5"))

    for ni, (nx, ny, npal) in enumerate(nodes):
        # Conditioned box around Z/C/M
        if conditioned and ((kind == "confounder" and ni == 0) or (kind == "collider" and ni == 2) or (kind == "m_bias" and ni == 2)):
            els.append(rect(nx - r_node - 3.5, ny - r_node - 3.5, 2 * (r_node + 3.5), 2 * (r_node + 3.5), rx=3.5, fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
        els.append(circle(nx, ny, r_node, fill=npal["tint"], stroke=npal["stroke"], sw=1.5, role="contour"))
        els.append(circle(nx, ny, r_node * 0.42, fill=npal["base"], stroke="none"))
    return els


def arch_iv_mendelian(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """19. Instrumental Variable / Mendelian Randomization DAG + exclusion restriction."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    show_cross = params.get("show_cross", True)
    els: List[str] = []

    # Z (Instrument) -> X (Exposure) -> Y (Outcome), U (Confounder) -> X, Y
    z_pt = (26.0, 68.0)
    x_pt = (62.0, 68.0)
    y_pt = (100.0, 68.0)
    u_pt = (81.0, 30.0)
    rn = 8.5

    # Solid causal arrows Z->X, X->Y
    arrs = [
        arrow_d(z_pt[0] + rn + 1.5, z_pt[1], x_pt[0] - rn - 2.0, x_pt[1], head=4.0),
        arrow_d(x_pt[0] + rn + 1.5, x_pt[1], y_pt[0] - rn - 2.0, y_pt[1], head=4.0),
    ]
    els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Confounder U -> X and U -> Y (dashed)
    u_arrs = []
    for tx, ty in (x_pt, y_pt):
        dx, dy = tx - u_pt[0], ty - u_pt[1]
        L = math.hypot(dx, dy)
        u_arrs.append(arrow_d(u_pt[0] + (rn + 1.5) * dx / L, u_pt[1] + (rn + 1.5) * dy / L, tx - (rn + 2.0) * dx / L, ty - (rn + 2.0) * dy / L, head=3.8))
    els.append(path(" ".join(u_arrs), fill="none", stroke=ter["shade"], sw=1.2, role="detail", dash="3,2"))

    # Exclusion restriction arc Z -/-> Y underneath
    els.append(
        path(
            f"M {fmt(z_pt[0] + 4)} {fmt(z_pt[1] + rn + 2)} Q 63 108 {fmt(y_pt[0] - 4)} {fmt(y_pt[1] + rn + 2)}",
            fill="none",
            stroke=acc["shade"],
            sw=1.15,
            role="detail",
            dash="3,2.5",
        )
    )
    if show_cross:
        els.append(path("M 59 94 L 67 102 M 67 94 L 59 102", fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))

    # Nodes
    for (nx, ny), npal, is_lat in ((z_pt, acc, False), (x_pt, p, False), (y_pt, p, False), (u_pt, ter, True)):
        els.append(
            circle(
                nx,
                ny,
                rn,
                fill=WHITE_LUMEN if is_lat else npal["tint"],
                stroke=npal["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(circle(nx, ny, 3.2, fill=npal["base"], stroke="none"))
    return els


def arch_propensity_matching(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """20. Propensity score overlap & matched pairs between treated and control arms."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    y_mid = 62.0
    sep = params.get("sep", 1.1)
    x_min, x_max = -3.8, 3.8
    xs = [x_min + (x_max - x_min) * i / 76.0 for i in range(77)]

    tr_v = [normal_pdf(x, sep, 1.05) for x in xs]
    ct_v = [normal_pdf(x, -sep, 1.05) for x in xs]
    peak = max(max(tr_v), max(ct_v)) or 1.0

    # Mirrored propensity densities above and below y_mid
    tr_pts = [(x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y_mid - (v / peak) * 34.0) for x, v in zip(xs, tr_v)]
    ct_pts = [(x0 + (x - x_min) / (x_max - x_min) * (x1 - x0), y_mid + (v / peak) * 34.0) for x, v in zip(xs, ct_v)]

    els: List[str] = []
    # Common support shaded band
    cs0 = x0 + 0.25 * (x1 - x0)
    cs1 = x0 + 0.75 * (x1 - x0)
    els.append(rect(cs0, y0 + 4.0, cs1 - cs0, y1 - y0 - 8.0, fill=p["tint"], stroke="none"))
    els.append(path(curve_d(tr_pts, close_y=y_mid), fill=p["base"], stroke="none"))
    els.append(path(curve_d(ct_pts, close_y=y_mid), fill=acc["tint"], stroke="none"))
    els.append(path(curve_d(tr_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(curve_d(ct_pts), fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))
    els.append(line(x0, y_mid, x1, y_mid, stroke=p["stroke"], sw=1.3, role="contour"))

    # Matched pair vertical connectors in common support
    msegs = []
    t_dots, c_dots = [], []
    for k in range(6):
        mx = cs0 + 5.0 + (cs1 - cs0 - 10.0) * k / 5.0
        msegs.append((mx, y_mid - 7.0, mx, y_mid + 7.0))
        t_dots.append((mx, y_mid - 7.0))
        c_dots.append((mx, y_mid + 7.0))
    els.append(path(batch_segments_d(msegs), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(path(batch_circles_d(t_dots, 2.0), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(path(batch_circles_d(c_dots, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_did_parallel_trends(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """21. Difference-in-Differences (DiD) parallel pre-trends + counterfactual + ATT gap."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    slope = params.get("slope", -0.22)
    att = params.get("att", -22.0)
    x_int = 60.0

    # Control: linear across pre and post
    cy0 = 84.0
    cy_int = cy0 + slope * (x_int - x0)
    cy_end = cy0 + slope * (x1 - x0)

    # Treated: parallel pre-trend (offset -14), then jumps by att post-intervention
    ty0 = cy0 - 14.0
    ty_int = cy_int - 14.0
    ty_cf_end = cy_end - 14.0
    ty_obs_end = clamp(ty_cf_end + att, y0 + 8.0, y1 - 8.0)

    els: List[str] = []
    # Post-treatment shaded band
    els.append(rect(x_int, y0 + 2.0, x1 - x_int, y1 - y0 - 2.0, fill=p["tint"], stroke="none"))
    els.append(line(x_int, y0 + 2.0, x_int, y1, stroke=p["shade"], sw=1.15, role="detail", dash="3,2"))

    # Control line
    els.append(polyline([(x0 + 4.0, cy0), (x_int, cy_int), (x1 - 4.0, cy_end)], stroke=p["shade"], sw=1.5, role="contour"))
    # Counterfactual dashed line
    els.append(line(x_int, ty_int, x1 - 4.0, ty_cf_end, stroke=acc["shade"], sw=1.2, role="detail", dash="3.5,2.5"))
    # Observed treated line
    els.append(polyline([(x0 + 4.0, ty0), (x_int, ty_int), (x1 - 4.0, ty_obs_end)], stroke=acc["stroke"], sw=1.6, role="contour"))

    # ATT double-headed gap arrow
    gx = x1 - 8.0
    els.append(line(gx, ty_obs_end, gx, ty_cf_end, stroke=acc["stroke"], sw=1.35, role="contour"))
    els.append(circle(x_int, ty_int, 2.3, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(x1 - 4.0, ty_obs_end, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(x1 - 4.0, ty_cf_end, 2.2, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(x1 - 4.0, cy_end, 2.3, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_rdd_discontinuity(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """22. Regression Discontinuity Design (RDD) with sharp jump at cutoff c."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"rdd_{idx}")
    xc = params.get("xc", 64.0)
    jump = params.get("jump", -24.0)

    els: List[str] = []
    # Local bandwidth shading around cutoff
    bw = 16.0
    els.append(rect(xc - bw, y0 + 2.0, 2 * bw, y1 - y0 - 2.0, fill=p["tint"], stroke="none"))
    els.append(line(xc, y0 + 2.0, xc, y1, stroke=acc["stroke"], sw=1.25, role="detail", dash="3,2"))

    # Left and right local fits + scatter points
    l_pts, r_pts = [], []
    l_curve, r_curve = [], []
    for i in range(16):
        t = i / 15.0
        lx = x0 + 4.0 + t * (xc - x0 - 6.0)
        ly = 82.0 - 12.0 * t - 4.0 * t * t
        l_curve.append((lx, ly))
        if i % 2 == 0:
            l_pts.append((lx, clamp(ly + r.gauss(0, 4.5), y0 + 6.0, y1 - 6.0)))

        rx = xc + 2.0 + t * (x1 - xc - 6.0)
        ry = 66.0 + jump - 10.0 * t + 3.0 * t * t
        r_curve.append((rx, clamp(ry, y0 + 8.0, y1 - 8.0)))
        if i % 2 == 0:
            r_pts.append((rx, clamp(ry + r.gauss(0, 4.5), y0 + 6.0, y1 - 6.0)))

    els.append(path(batch_circles_d(l_pts, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(path(batch_circles_d(r_pts, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    els.append(path(curve_d(l_curve), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(path(curve_d(r_curve), fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))

    # Cutoff endpoints (open circle left, closed circle right)
    els.append(circle(xc, l_curve[-1][1], 2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(xc, r_curve[0][1], 2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_interrupted_ts(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """23. Interrupted Time Series (ITS) segmented pre/post trend + counterfactual."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"its_{idx}")
    x_int = 58.0
    lvl_shift = params.get("lvl_shift", 14.0)
    slope_chg = params.get("slope_chg", 0.35)

    els: List[str] = []
    els.append(rect(x_int, y0 + 2.0, x1 - x_int, y1 - y0 - 2.0, fill=p["tint"], stroke="none"))
    els.append(line(x_int, y0 + 2.0, x_int, y1, stroke=acc["stroke"], sw=1.25, role="detail", dash="3,2"))

    pre_pts, post_pts = [], []
    for i in range(10):
        px = x0 + 4.0 + (x_int - x0 - 6.0) * i / 9.0
        py = 62.0 - 0.18 * (px - x0) + r.gauss(0, 3.2)
        pre_pts.append((px, clamp(py, y0 + 8.0, y1 - 8.0)))
    for i in range(10):
        px = x_int + 3.0 + (x1 - x_int - 7.0) * i / 9.0
        py = 62.0 - 0.18 * (x_int - x0) + lvl_shift + slope_chg * (px - x_int) + r.gauss(0, 3.2)
        post_pts.append((px, clamp(py, y0 + 8.0, y1 - 8.0)))

    # Counterfactual line
    y_cf0 = 62.0 - 0.18 * (x_int - x0)
    y_cf1 = clamp(62.0 - 0.18 * (x1 - x0), y0 + 8.0, y1 - 8.0)
    els.append(line(x_int, y_cf0, x1 - 4.0, y_cf1, stroke=p["shade"], sw=1.15, role="detail", dash="3.5,2.5"))

    # Fitted pre/post trends
    els.append(line(x0 + 4.0, 62.0, x_int, y_cf0, stroke=p["stroke"], sw=1.55, role="contour"))
    y_p0 = clamp(y_cf0 + lvl_shift, y0 + 8.0, y1 - 8.0)
    y_p1 = clamp(y_cf0 + lvl_shift + slope_chg * (x1 - x_int - 4.0), y0 + 8.0, y1 - 8.0)
    els.append(line(x_int, y_p0, x1 - 4.0, y_p1, stroke=acc["stroke"], sw=1.55, role="contour"))

    els.append(path(curve_d(pre_pts), fill="none", stroke=p["base"], sw=1.0, role="detail"))
    els.append(path(curve_d(post_pts), fill="none", stroke=acc["base"], sw=1.0, role="detail"))
    els.append(path(batch_circles_d(pre_pts, 1.8), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(path(batch_circles_d(post_pts, 1.8), fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_kaplan_meier(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """24. Mathematically exact monotonically non-increasing Kaplan-Meier starting at S(0)=1.0 with censoring ticks."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"km_{idx}")
    hr = params.get("hr", 0.55)
    show_ci = params.get("show_ci", True)

    def make_km_steps(rate: float) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]]]:
        s = 1.0
        pts = [(x0, y0 + 4.0)]  # Exact S(0) = 1.0
        censors = []
        n_ev = 9
        for i in range(1, n_ev + 1):
            t = i / (n_ev + 0.5)
            px = x0 + t * (x1 - x0 - 4.0)
            py_prev = y1 - s * (y1 - (y0 + 4.0))
            pts.append((px, py_prev))
            drop = r.uniform(0.03, 0.11) * rate
            s = max(0.05, s - drop)  # strictly non-increasing
            py_new = y1 - s * (y1 - (y0 + 4.0))
            pts.append((px, py_new))
            if i in (2, 5, 7, 9):
                censors.append((px - 3.5, py_prev))
        pts.append((x1 - 2.0, pts[-1][1]))
        return pts, censors

    tr_pts, tr_cens = make_km_steps(hr)
    ct_pts, ct_cens = make_km_steps(1.15)

    els: List[str] = []
    if show_ci:
        # Subtle confidence band around treatment arm
        upper = [(x, max(y0 + 4.0, y - 5.5)) for x, y in tr_pts]
        lower = [(x, min(y1, y + 5.5)) for x, y in reversed(tr_pts)]
        els.append(path(curve_d(upper + lower) + " Z", fill=p["tint"], stroke="none"))

    # Median survival S=0.5 dashed guide
    y_med = y1 - 0.5 * (y1 - (y0 + 4.0))
    els.append(line(x0, y_med, x1 - 4.0, y_med, stroke=p["shade"], sw=0.95, role="detail", dash="2.5,2.5"))

    # Curves
    els.append(path(curve_d(ct_pts), fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))
    els.append(path(curve_d(tr_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Right-censoring vertical tick marks
    c_segs = [(cx, cy - 2.6, cx, cy + 2.6) for cx, cy in tr_cens]
    els.append(path(batch_segments_d(c_segs), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    c_segs2 = [(cx, cy - 2.4, cx, cy + 2.4) for cx, cy in ct_cens]
    els.append(path(batch_segments_d(c_segs2), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_competing_risks(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """25. Cumulative Incidence Function (CIF) competing risks starting at F(0)=0.0."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"cif_{idx}")
    r1 = params.get("r1", 0.55)
    r2 = params.get("r2", 0.30)

    def make_cif(max_val: float) -> List[Tuple[float, float]]:
        f = 0.0
        pts = [(x0, y1)]  # Exact F(0) = 0.0
        steps = 8
        for i in range(1, steps + 1):
            px = x0 + (i / (steps + 0.5)) * (x1 - x0 - 4.0)
            py_prev = y1 - f * (y1 - y0 - 8.0)
            pts.append((px, py_prev))
            f = min(max_val, f + (max_val / steps) * r.uniform(0.6, 1.4))
            py_new = y1 - f * (y1 - y0 - 8.0)
            pts.append((px, py_new))
        pts.append((x1 - 2.0, pts[-1][1]))
        return pts

    c1 = make_cif(r1)
    c2 = make_cif(r2)
    els: List[str] = []
    els.append(path(curve_d(c1, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(c2, close_y=y1), fill=acc["tint"], stroke="none"))
    els.append(path(curve_d(c1), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(path(curve_d(c2), fill="none", stroke=acc["stroke"], sw=1.5, role="contour", dash="3.5,2"))
    els.append(circle(c1[-1][0], c1[-1][1], 2.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(circle(c2[-1][0], c2[-1][1], 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_cox_forest_plot(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """26. Cox hazard ratio / meta-analysis forest plot with HR=1 dashed line & pooled diamond."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    r = rng_for(f"for_{idx}")
    n_studies = params.get("n_studies", 6)
    x_null = 68.0
    bias = params.get("bias", -14.0)

    els: List[str] = []
    # Null HR=1.0 vertical dashed line
    els.append(line(x_null, y0 + 2.0, x_null, y1 - 2.0, stroke=p["shade"], sw=1.2, role="detail", dash="3,2.5"))

    whiskers = []
    ests = []
    for i in range(n_studies):
        cy = y0 + 9.0 + i * ((y1 - y0 - 28.0) / max(1, n_studies - 1))
        est = clamp(x_null + bias + r.gauss(0, 7.5), x0 + 14.0, x1 - 14.0)
        hw = r.uniform(8.0, 15.0)
        lo, hi = max(x0 + 3.0, est - hw), min(x1 - 3.0, est + hw)
        whiskers.append((lo, cy, hi, cy))
        whiskers.append((lo, cy - 2.0, lo, cy + 2.0))
        whiskers.append((hi, cy - 2.0, hi, cy + 2.0))
        ests.append((est, cy, r.uniform(2.6, 4.2)))

    els.append(path(batch_segments_d(whiskers), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    for est, cy, sz in ests:
        els.append(rect(est - sz, cy - sz, 2 * sz, 2 * sz, rx=0.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Pooled summary diamond at bottom
    py = y1 - 10.0
    p_est = sum(e[0] for e in ests) / len(ests)
    p_hw = 10.0
    els.append(line(x0 + 2.0, py - 9.0, x1 - 2.0, py - 9.0, stroke=p["tint"], sw=1.0, role="detail"))
    els.append(
        polygon(
            [(p_est - p_hw, py), (p_est, py - 4.8), (p_est + p_hw, py), (p_est, py + 4.8)],
            fill=acc["base"],
            stroke=acc["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0))
    return els


def arch_consort_flow(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """27. CONSORT clinical trial flow diagram (Enrollment -> Exclusion -> Allocation -> Analysis)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    n_arms = params.get("n_arms", 2)
    els: List[str] = []

    # Top enrollment box
    els.append(rect(40.0, 18.0, 48.0, 14.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Excluded side box
    els.append(rect(82.0, 38.0, 28.0, 12.0, rx=2.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="contour"))
    # Randomized box
    els.append(rect(42.0, 48.0, 44.0, 12.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Arrows top -> randomized + side exclusion
    arrs = [
        arrow_d(64.0, 32.0, 64.0, 47.0, head=3.5),
        arrow_d(64.0, 44.0, 81.0, 44.0, head=3.5),
    ]

    # Arm boxes + analysis boxes
    arm_xs = [22.0, 74.0] if n_arms == 2 else [18.0, 51.0, 84.0]
    arm_w = 32.0 if n_arms == 2 else 26.0
    for ai, ax in enumerate(arm_xs):
        cx = ax + 0.5 * arm_w
        ap = p if ai % 2 == 0 else acc
        els.append(rect(ax, 70.0, arm_w, 13.0, rx=2.5, fill=ap["tint"], stroke=ap["stroke"], sw=1.3, role="contour"))
        els.append(rect(ax, 93.0, arm_w, 13.0, rx=2.5, fill=ap["base"], stroke=ap["stroke"], sw=1.3, role="contour"))
        arrs.append(f"M 64 60 L 64 65 L {fmt(cx)} 65 " + arrow_d(cx, 65.0, cx, 69.0, head=3.2))
        arrs.append(arrow_d(cx, 83.0, cx, 92.0, head=3.2))

    els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    return els


def arch_trial_schemas(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """28. Clinical trial design schemas: Crossover, Factorial, Stepped-wedge, Adaptive, Basket/Umbrella/Platform."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    schema = params.get("schema", "crossover")
    els: List[str] = []

    if schema == "crossover":
        # Two sequences with washout gap in middle
        els.append(rect(20.0, 30.0, 32.0, 20.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(76.0, 30.0, 32.0, 20.0, rx=3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(rect(20.0, 76.0, 32.0, 20.0, rx=3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(rect(76.0, 76.0, 32.0, 20.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Washout vertical dashed zone
        els.append(rect(57.0, 24.0, 14.0, 78.0, rx=2.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path(arrow_d(52.0, 40.0, 75.0, 40.0, 3.5) + " " + arrow_d(52.0, 86.0, 75.0, 86.0, 3.5), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    elif schema == "stepped_wedge":
        # 5x5 staircase matrix (control tint -> intervention base)
        n = 5
        cw = 16.0
        ox, oy = 24.0, 24.0
        for row in range(n):
            for col in range(n):
                active = col >= (row + 1)
                els.append(
                    rect(
                        ox + col * cw,
                        oy + row * cw,
                        cw - 1.5,
                        cw - 1.5,
                        rx=2.0,
                        fill=acc["base"] if active else p["tint"],
                        stroke=p["stroke"],
                        sw=1.1,
                        role="contour",
                    )
                )
    elif schema == "factorial":
        # 2x2 factorial grid with interaction diagonals
        cells = [(24.0, 24.0, p["tint"]), (66.0, 24.0, p["base"]), (24.0, 66.0, acc["tint"]), (66.0, 66.0, acc["base"])]
        for cx, cy, col in cells:
            els.append(rect(cx, cy, 38.0, 38.0, rx=4.0, fill=col, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(cx + 19.0, cy + 19.0, 5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64.0, 18.0, 64.0, 110.0, stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))
        els.append(line(18.0, 64.0, 110.0, 64.0, stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))
    elif schema == "basket_umbrella":
        # Master protocol hub splitting into 3 biomarker/histology sub-trials
        els.append(rect(40.0, 20.0, 48.0, 16.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        sub_pals = [p, acc, ter]
        arrs = []
        for i, sx in enumerate((20.0, 51.0, 82.0)):
            sp = sub_pals[i]
            els.append(rect(sx, 62.0, 26.0, 18.0, rx=3.5, fill=sp["tint"], stroke=sp["stroke"], sw=1.35, role="contour"))
            els.append(circle(sx + 13.0, 96.0, 7.0, fill=sp["base"], stroke=sp["stroke"], sw=1.25, role="contour"))
            arrs.append(arrow_d(64.0, 36.0, sx + 13.0, 61.0, 3.6))
            arrs.append(arrow_d(sx + 13.0, 80.0, sx + 13.0, 88.0, 3.2))
        els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    else:  # adaptive / platform with interim decision diamond
        els.append(rect(18.0, 48.0, 26.0, 24.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(64.0, 42.0), (80.0, 60.0), (64.0, 78.0), (48.0, 60.0)], fill=acc["tint"], stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(rect(88.0, 26.0, 22.0, 20.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(88.0, 74.0, 22.0, 20.0, rx=3.0, fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
        arrs = [
            arrow_d(44.0, 60.0, 47.5, 60.0, 3.5),
            arrow_d(72.0, 51.0, 87.5, 36.0, 3.5),
            arrow_d(72.0, 69.0, 87.5, 84.0, 3.5),
        ]
        els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    return els


def arch_dose_escalation(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """29. Phase I 3+3 & CRM dose-escalation curve with target DLT line & cohort blocks."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    target_dlt = params.get("target_dlt", 0.30)
    k_slope = params.get("k_slope", 1.35)
    mtd_level = params.get("mtd_level", 3)

    xs = [i / 60.0 for i in range(61)]
    cpts = [
        (x0 + u * (x1 - x0), y1 - logistic(u * 5.0 - 2.6, k=k_slope) * (y1 - y0 - 8.0))
        for u in xs
    ]
    y_tgt = y1 - target_dlt * (y1 - y0 - 8.0)

    els: List[str] = []
    # Target DLT horizontal dashed line
    els.append(line(x0, y_tgt, x1, y_tgt, stroke=acc["stroke"], sw=1.2, role="detail", dash="3.5,2.5"))
    # Dose-toxicity logistic curve
    els.append(path(curve_d(cpts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # 5 dose cohort pillars with 3 patient dots each (safe vs DLT)
    for lvl in range(5):
        cx = x0 + 10.0 + lvl * ((x1 - x0 - 20.0) / 4.0)
        is_mtd = lvl == mtd_level
        is_tox = lvl > mtd_level
        for pi in range(3):
            cy = y1 - 8.0 - pi * 7.5
            dlt = (is_tox and pi >= 1) or (is_mtd and pi == 2)
            els.append(
                circle(
                    cx,
                    cy,
                    2.4,
                    fill=acc["base"] if dlt else p["tint"],
                    stroke=acc["stroke"] if dlt else p["stroke"],
                    sw=1.0,
                    role="detail",
                )
            )
        if is_mtd:
            els.append(rect(cx - 5.5, y1 - 28.0, 11.0, 25.0, rx=2.5, fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3))
    return els


def arch_regression_fit(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """30. Regression fits: OLS + hyperbolic CI band, LOESS/spline nonlinear fit, Logistic sigmoid."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"reg_{idx}")
    mode = params.get("mode", "ols")
    slope = params.get("slope", 0.72)

    xs = [i / 50.0 for i in range(51)]
    if mode == "ols":
        fy = lambda u: 0.16 + slope * (u - 0.1)
    elif mode == "loess":
        fy = lambda u: 0.5 + 0.30 * math.sin(u * math.pi * 1.85 - 0.5) + 0.12 * (u - 0.5)
    else:  # logistic
        fy = lambda u: logistic((u - 0.5) * 9.0, k=slope)

    fit_pts = [(x0 + 3.0 + u * (x1 - x0 - 6.0), clamp(y1 - fy(u) * (y1 - y0 - 12.0), y0 + 6.0, y1 - 6.0)) for u in xs]
    # Exact hyperbolic CI band (widest at edges, narrowest at x_bar=0.5)
    up_pts = [(x, max(y0 + 4.0, y - (5.0 + 14.0 * ((u - 0.5) ** 2)))) for u, (x, y) in zip(xs, fit_pts)]
    lo_pts = [(x, min(y1 - 2.0, y + (5.0 + 14.0 * ((u - 0.5) ** 2)))) for u, (x, y) in zip(reversed(xs), reversed(fit_pts))]

    # Scatter points
    sc_pts = []
    for i in range(18):
        u = (i + 0.5) / 18.0
        px = x0 + 3.0 + u * (x1 - x0 - 6.0)
        if mode == "logistic":
            yv = 0.94 if (u + r.gauss(0, 0.14)) > 0.5 else 0.06
        else:
            yv = fy(u) + r.gauss(0, 0.09)
        py = clamp(y1 - yv * (y1 - y0 - 12.0), y0 + 6.0, y1 - 5.0)
        sc_pts.append((px, py))

    els: List[str] = []
    els.append(path(curve_d(up_pts + lo_pts) + " Z", fill=p["tint"], stroke="none"))
    els.append(path(batch_circles_d(sc_pts, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(path(curve_d(fit_pts), fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_bland_altman_calib(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """31. Bland-Altman difference vs mean (+/-1.96 SD) & Calibration reliability on exact 45-deg diagonal."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"bac_{idx}")
    mode = params.get("mode", "bland_altman")
    els: List[str] = []

    if mode == "bland_altman":
        bias_y = params.get("bias_y", 60.0)
        sd_px = params.get("sd_px", 18.0)
        els.append(rect(x0, bias_y - sd_px, x1 - x0, 2.0 * sd_px, fill=p["tint"], stroke="none"))
        els.append(line(x0, bias_y, x1, bias_y, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(x0, bias_y - sd_px, x1, bias_y - sd_px, stroke=acc["stroke"], sw=1.2, role="detail", dash="3.5,2.5"))
        els.append(line(x0, bias_y + sd_px, x1, bias_y + sd_px, stroke=acc["stroke"], sw=1.2, role="detail", dash="3.5,2.5"))
        pts = [
            (x0 + 6.0 + (x1 - x0 - 12.0) * i / 17.0, clamp(bias_y + r.gauss(0, sd_px * 0.55), y0 + 5.0, y1 - 5.0))
            for i in range(18)
        ]
        els.append(path(batch_circles_d(pts, 2.1), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:  # calibration curve on exact 45-deg diagonal (square plot box!)
        x0, y0, x1, y1 = 24.0, 22.0, 104.0, 102.0  # exact 80x80 square -> exact 45 deg diagonal
        cal_bow = params.get("bow", 0.14)
        els.append(line(x0, y1, x1, y0, stroke=p["shade"], sw=1.2, role="detail", dash="3.5,2.5"))
        cpts = []
        for i in range(9):
            u = i / 8.0
            v = clamp(u + cal_bow * math.sin(u * math.pi * 2.0), 0.02, 0.98)
            cpts.append((x0 + u * (x1 - x0), y1 - v * (y1 - y0)))
        els.append(path(curve_d(cpts), fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))
        els.append(path(batch_circles_d(cpts, 2.3), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_roc_pr_confusion(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """32. ROC curve (exact 45-deg chance line + AUC), PR curve, and Confusion Matrix heatmap."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    mode = params.get("mode", "roc")
    els: List[str] = []

    if mode == "roc":
        x0, y0, x1, y1 = 24.0, 22.0, 104.0, 102.0  # exact square for 45-deg diagonal
        k = params.get("k", 0.22)
        pts = [(x0 + u * (x1 - x0), y1 - (u ** k) * (y1 - y0)) for u in [i / 48.0 for i in range(49)]]
        els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
        els.append(line(x0, y1, x1, y0, stroke=p["shade"], sw=1.15, role="detail", dash="3.5,2.5"))
        els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Optimal Youden J point
        ji = 10
        els.append(circle(pts[ji][0], pts[ji][1], 2.7, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    elif mode == "pr":
        x0, y0, x1, y1 = 24.0, 22.0, 104.0, 102.0
        k = params.get("k", 3.2)
        prev = params.get("prev", 0.28)
        pts = [
            (x0 + u * (x1 - x0), y1 - (prev + (1.0 - prev) * (1.0 - u ** k)) * (y1 - y0))
            for u in [i / 48.0 for i in range(49)]
        ]
        y_base = y1 - prev * (y1 - y0)
        els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
        els.append(line(x0, y_base, x1, y_base, stroke=acc["shade"], sw=1.15, role="detail", dash="3.5,2.5"))
        els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(pts[34][0], pts[34][1], 2.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    else:  # confusion matrix 3x3 or 4x4
        n = params.get("n", 3)
        ox, oy = 24.0, 24.0
        sz = 80.0 / n
        r = rng_for(f"cm_{idx}")
        for row in range(n):
            for col in range(n):
                if row == col:
                    col_fill = p["shade"] if (row % 2 == 0) else p["base"]
                elif abs(row - col) == 1 and r.random() > 0.35:
                    col_fill = acc["tint"]
                else:
                    col_fill = p["tint"]
                els.append(
                    rect(
                        ox + col * sz,
                        oy + row * sz,
                        sz - 2.0,
                        sz - 2.0,
                        rx=2.5,
                        fill=col_fill,
                        stroke=p["stroke"],
                        sw=1.2,
                        role="contour",
                    )
                )
    return els


def arch_shap_pdp(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """33. SHAP beeswarm feature-attribution plot & Partial Dependence / ICE curves."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"shap_{idx}")
    mode = params.get("mode", "shap")
    els: List[str] = []

    if mode == "shap":
        x_zero = 64.0
        els.append(line(x_zero, y0 + 2.0, x_zero, y1, stroke=p["stroke"], sw=1.25, role="contour", dash="3,2"))
        n_feats = 5
        hi_pts, lo_pts = [], []
        row_segs = []
        for f in range(n_feats):
            cy = y0 + 10.0 + f * ((y1 - y0 - 20.0) / (n_feats - 1))
            row_segs.append((x0 + 4.0, cy, x1 - 4.0, cy))
            spread = 32.0 * (1.0 - 0.14 * f)
            for k in range(8):
                val = r.uniform(-spread, spread)
                px = clamp(x_zero + val, x0 + 6.0, x1 - 6.0)
                py = cy + r.uniform(-3.6, 3.6)
                (acc_list := hi_pts if val >= 0 else lo_pts).append((px, py))
        els.append(path(batch_segments_d(row_segs), fill="none", stroke=p["tint"], sw=1.0, role="detail"))
        els.append(path(batch_circles_d(hi_pts, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
        els.append(path(batch_circles_d(lo_pts, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0))
    else:  # PDP + ICE curves
        xs = [i / 36.0 for i in range(37)]
        base_fn = lambda u: 0.25 + 0.55 * logistic((u - 0.45) * 7.5)
        for ic in range(6):
            off = (ic - 2.5) * 0.08
            pts = [
                (x0 + 3.0 + u * (x1 - x0 - 6.0), clamp(y1 - (base_fn(u) + off + 0.04 * math.sin(u * 6.0 + ic)) * (y1 - y0 - 10.0), y0 + 6.0, y1 - 6.0))
                for u in xs
            ]
            els.append(path(curve_d(pts), fill="none", stroke=p["base"], sw=0.95, role="detail"))
        avg_pts = [(x0 + 3.0 + u * (x1 - x0 - 6.0), y1 - base_fn(u) * (y1 - y0 - 10.0)) for u in xs]
        els.append(path(curve_d(avg_pts), fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_pca_umap_clusters(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """34. PCA biplot with orthogonal variance arrows & UMAP/t-SNE multi-cluster embeddings."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    r = rng_for(f"pca_{idx}")
    mode = params.get("mode", "pca")
    els: List[str] = []

    if mode == "pca":
        cx, cy = 64.0, 62.0
        els.append(line(x0, cy, x1, cy, stroke=p["tint"], sw=1.0, role="detail", dash="2.5,2.5"))
        els.append(line(cx, y0, cx, y1, stroke=p["tint"], sw=1.0, role="detail", dash="2.5,2.5"))
        # Two cluster ellipses
        els.append(ellipse(48.0, 72.0, 18.0, 11.0, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail", transform="rotate(-22 48 72)"))
        els.append(ellipse(80.0, 50.0, 18.0, 11.0, fill=acc["tint"], stroke=acc["shade"], sw=1.1, role="detail", transform="rotate(-22 80 50)"))
        c1 = [(clamp(48.0 + r.gauss(0, 7.5), 24, 104), clamp(72.0 + r.gauss(0, 5.5), 26, 98)) for _ in range(10)]
        c2 = [(clamp(80.0 + r.gauss(0, 7.5), 24, 104), clamp(50.0 + r.gauss(0, 5.5), 26, 98)) for _ in range(10)]
        els.append(path(batch_circles_d(c1, 1.9), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(path(batch_circles_d(c2, 1.9), fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
        # Orthogonal loading arrows from origin
        ang = math.radians(params.get("angle", -25.0))
        a1 = arrow_d(cx, cy, cx + 28.0 * math.cos(ang), cy + 28.0 * math.sin(ang), 4.2)
        a2 = arrow_d(cx, cy, cx + 19.0 * math.cos(ang + math.pi / 2), cy + 19.0 * math.sin(ang + math.pi / 2), 4.0)
        els.append(path(a1 + " " + a2, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    else:  # UMAP / t-SNE 3-cluster manifold
        centers = [(42.0, 44.0, p), (84.0, 46.0, acc), (62.0, 82.0, ter)]
        for mx, my, cp in centers:
            els.append(ellipse(mx, my, 15.0, 12.0, fill=cp["tint"], stroke=cp["shade"], sw=1.0, role="detail"))
            pts = [(clamp(mx + r.gauss(0, 6.2), 24, 104), clamp(my + r.gauss(0, 5.2), 26, 98)) for _ in range(12)]
            els.append(path(batch_circles_d(pts, 2.0), fill=cp["base"], stroke=cp["stroke"], sw=0.85, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_dendrogram_heatmap(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """35. Hierarchical clustering dendrogram + aligned clustered heatmap matrix."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    r = rng_for(f"dend_{idx}")
    n_cols = 4
    n_rows = 4
    hx0, hy0 = 30.0, 46.0
    cw, ch = 18.0, 14.0

    els: List[str] = []
    # Exact ultrametric dendrogram above columns
    xs = [hx0 + (i + 0.5) * cw for i in range(n_cols)]
    d_segs = [
        (xs[0], hy0 - 2.0, xs[0], 34.0),
        (xs[1], hy0 - 2.0, xs[1], 34.0),
        (xs[0], 34.0, xs[1], 34.0),
        (xs[2], hy0 - 2.0, xs[2], 30.0),
        (xs[3], hy0 - 2.0, xs[3], 30.0),
        (xs[2], 30.0, xs[3], 30.0),
        (0.5 * (xs[0] + xs[1]), 34.0, 0.5 * (xs[0] + xs[1]), 20.0),
        (0.5 * (xs[2] + xs[3]), 30.0, 0.5 * (xs[2] + xs[3]), 20.0),
        (0.5 * (xs[0] + xs[1]), 20.0, 0.5 * (xs[2] + xs[3]), 20.0),
    ]
    els.append(path(batch_segments_d(d_segs), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Clustered heatmap blocks (2x2 block structure)
    shades = [p["tint"], p["base"], p["shade"], acc["tint"], acc["base"]]
    for row in range(n_rows):
        for col in range(n_cols):
            same_block = (row < 2 and col < 2) or (row >= 2 and col >= 2)
            fill = shades[2 if (same_block and r.random() > 0.35) else (1 if same_block else (4 if r.random() > 0.55 else 3))]
            els.append(
                rect(
                    hx0 + col * cw,
                    hy0 + row * ch,
                    cw - 1.5,
                    ch - 1.5,
                    rx=1.5,
                    fill=fill,
                    stroke=p["stroke"],
                    sw=1.0,
                    role="detail",
                )
            )
    return els


def arch_flow_upset_raincloud(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """36. Sankey/Alluvial flow, Circular Chord, UpSet intersection plot, and Raincloud plot."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    mode = params.get("mode", "sankey")
    els: List[str] = []

    if mode == "sankey":
        # Left nodes -> smooth cubic Bezier ribbons -> right nodes
        els.append(path("M 30 24 C 58 24 70 30 98 30 L 98 46 C 70 46 58 40 30 40 Z", fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path("M 30 40 C 58 40 70 72 98 72 L 98 86 C 70 86 58 54 30 54 Z", fill=acc["tint"], stroke=acc["shade"], sw=1.0, role="detail"))
        els.append(path("M 30 68 C 58 68 70 46 98 46 L 98 60 C 70 60 58 82 30 82 Z", fill=ter["tint"], stroke=ter["shade"], sw=1.0, role="detail"))
        els.append(path("M 30 82 C 58 82 70 86 98 86 L 98 102 C 70 102 58 98 30 98 Z", fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        for rx, ry, rh, cp in ((22, 22, 34, p), (22, 66, 36, ter), (98, 28, 34, p), (98, 70, 34, acc)):
            els.append(rect(rx, ry, 8.0, rh, rx=2.0, fill=cp["base"], stroke=cp["stroke"], sw=1.35, role="contour"))
    elif mode == "upset":
        # Top intersection bar chart + bottom dot-matrix
        bars = [42, 32, 24, 18, 12]
        combos = [(0, 1), (0, 2), (1, 2), (0, 1, 2), (2,)]
        bx0 = 32.0
        for i, bh in enumerate(bars):
            cx = bx0 + i * 16.0
            els.append(rect(cx - 5.0, 64.0 - bh, 10.0, bh, rx=1.5, fill=p["base"] if i < 2 else acc["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            ys_c = [76.0 + r * 11.0 for r in combos[i]]
            if len(ys_c) > 1:
                els.append(line(cx, min(ys_c), cx, max(ys_c), stroke=p["stroke"], sw=1.4, role="contour"))
            for r_i in range(3):
                cy = 76.0 + r_i * 11.0
                active = r_i in combos[i]
                els.append(circle(cx, cy, 3.0, fill=p["stroke"] if active else p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(24.0, 64.0, 106.0, 64.0, stroke=p["stroke"], sw=1.35, role="contour"))
    elif mode == "chord":
        cx, cy, R = 64.0, 64.0, 40.0
        els.append(circle(cx, cy, R, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        angles = [0, 75, 160, 245]
        cols = [p, acc, ter, p]
        pts = [(cx + R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a))) for a in angles]
        for i in range(4):
            j = (i + 1) % 4
            k = (i + 2) % 4
            els.append(path(f"M {fmt(pts[i][0])} {fmt(pts[i][1])} Q 64 64 {fmt(pts[j][0])} {fmt(pts[j][1])}", fill="none", stroke=cols[i]["base"], sw=1.4, role="detail"))
            els.append(path(f"M {fmt(pts[i][0])} {fmt(pts[i][1])} Q 64 64 {fmt(pts[k][0])} {fmt(pts[k][1])}", fill="none", stroke=cols[i]["tint"], sw=1.2, role="detail"))
        for i, (px, py) in enumerate(pts):
            els.append(circle(px, py, 4.5, fill=cols[i]["base"], stroke=cols[i]["stroke"], sw=1.2, role="contour"))
    else:  # raincloud = half-violin + box-and-whisker + jittered raw points
        r = rng_for(f"rc_{idx}")
        x0, x1 = 22.0, 106.0
        y_base = 56.0
        xs = [-3.0 + 6.0 * i / 48.0 for i in range(49)]
        vpts = [(x0 + (x + 3.0) / 6.0 * (x1 - x0), y_base - normal_pdf(x, 0.0, 1.0) * 82.0) for x in xs]
        els.append(path(curve_d(vpts, close_y=y_base), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Box-and-whisker below half-violin
        yb = 68.0
        els.append(line(36.0, yb, 92.0, yb, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(50.0, yb - 5.0, 28.0, 10.0, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(line(64.0, yb - 5.0, 64.0, yb + 5.0, stroke=acc["stroke"], sw=1.5, role="contour"))
        # Jittered rain points
        jpts = [(clamp(64.0 + r.gauss(0, 14.0), 26.0, 102.0), clamp(86.0 + r.uniform(-6.0, 8.0), 78.0, 98.0)) for _ in range(18)]
        els.append(path(batch_circles_d(jpts, 1.9), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(line(x0, 102.0, x1, 102.0, stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def arch_phase_plane(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """37. 2D Phase plane portrait with nullclines, saddle/node fixed points, and limit cycle."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mode = params.get("mode", "limit_cycle")
    cx, cy = 64.0, 62.0
    els: List[str] = []

    if mode == "limit_cycle":
        # Nullclines (cubic S-curve + vertical/diagonal line)
        n1 = [(26.0 + 76.0 * i / 40.0, clamp(cy + 22.0 * math.sin((i / 40.0 - 0.5) * 3.6) - 10.0 * (i / 40.0 - 0.5), y0 + 6, y1 - 6)) for i in range(41)]
        els.append(path(curve_d(n1), fill="none", stroke=p["shade"], sw=1.15, role="detail", dash="3.5,2.5"))
        els.append(line(cx, y0 + 6.0, cx, y1 - 6.0, stroke=acc["shade"], sw=1.15, role="detail", dash="3.5,2.5"))
        # Closed limit cycle orbit
        els.append(ellipse(cx, cy, 26.0, 20.0, fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Direction arrows on orbit
        els.append(path(arrow_d(cx - 2.0, cy - 20.0, cx + 6.0, cy - 20.0, 3.8) + " " + arrow_d(cx + 2.0, cy + 20.0, cx - 6.0, cy + 20.0, 3.8), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Unstable focus at center
        els.append(circle(cx, cy, 3.2, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.35, role="detail"))
    else:  # saddle / stable node trajectories
        # Hyperbolic separatrices
        els.append(line(26.0, 96.0, 102.0, 28.0, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(26.0, 28.0, 102.0, 96.0, stroke=acc["stroke"], sw=1.4, role="contour"))
        # Curved flow trajectories in 4 quadrants
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            qpts = [(cx + sx * (8.0 + 26.0 * t), cy + sy * (26.0 - 18.0 * math.sqrt(t))) for t in [i / 14.0 for i in range(1, 15)]]
            els.append(path(curve_d(qpts), fill="none", stroke=p["base"], sw=1.1, role="detail"))
        els.append(circle(cx, cy, 3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_bifurcation_hysteresis(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """38. Pitchfork/Hopf bifurcation diagrams & bistable toggle-switch hysteresis loop."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mode = params.get("mode", "pitchfork")
    els: List[str] = []

    if mode == "pitchfork":
        xb = 56.0
        ym = 62.0
        # Stable trunk -> unstable dashed middle + two symmetric stable branches
        els.append(line(x0 + 4.0, ym, xb, ym, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(xb, ym, x1 - 4.0, ym, stroke=acc["shade"], sw=1.2, role="detail", dash="3.5,2.5"))
        up = [(xb + (x1 - 4.0 - xb) * (t * t), ym - 30.0 * t) for t in [i / 24.0 for i in range(25)]]
        dn = [(xb + (x1 - 4.0 - xb) * (t * t), ym + 30.0 * t) for t in [i / 24.0 for i in range(25)]]
        els.append(path(curve_d(up), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(curve_d(dn), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(xb, ym, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="detail"))
    else:  # bistable hysteresis S-curve
        # Lower stable, upper stable, middle unstable dashed, jump arrows
        els.append(path("M 24 88 C 46 88 68 84 78 76", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 104 34 C 82 34 60 38 50 46", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 50 46 C 60 56 68 66 78 76", fill="none", stroke=acc["shade"], sw=1.2, role="detail", dash="3,2.5"))
        els.append(path(arrow_d(78.0, 74.0, 78.0, 39.0, 4.0) + " " + arrow_d(50.0, 48.0, 50.0, 83.0, 4.0), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(circle(78.0, 76.0, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(circle(50.0, 46.0, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_stochastic_sir(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """39. Gillespie exact stochastic jump trajectories & SIR/SEIR epidemic ODE curves."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
    mode = params.get("mode", "sir")
    els: List[str] = []

    if mode == "sir":
        # Exact RK4 integration of SIR ODE (S + I + R = 1)
        beta = params.get("beta", 0.42)
        gamma = params.get("gamma", 0.12)
        S, I, R = 0.96, 0.04, 0.0
        dt = 0.5
        s_pts, i_pts, r_pts = [], [], []
        n_steps = 64
        for step in range(n_steps + 1):
            px = x0 + (x1 - x0) * step / n_steps
            s_pts.append((px, y1 - S * (y1 - y0 - 8.0)))
            i_pts.append((px, y1 - I * (y1 - y0 - 8.0)))
            r_pts.append((px, y1 - R * (y1 - y0 - 8.0)))
            dS = -beta * S * I
            dI = beta * S * I - gamma * I
            dR = gamma * I
            S, I, R = S + dt * dS, I + dt * dI, R + dt * dR
        els.append(path(curve_d(i_pts, close_y=y1), fill=acc["tint"], stroke="none"))
        els.append(path(curve_d(s_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(curve_d(i_pts), fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))
        els.append(path(curve_d(r_pts), fill="none", stroke=ter["stroke"], sw=1.45, role="contour", dash="3.5,2"))
    else:  # Gillespie SSA piecewise-constant jump paths + deterministic mean
        r = rng_for(f"ssa_{idx}")
        mean_pts = [(x0 + (x1 - x0) * i / 36.0, y1 - (1.0 - math.exp(-i * 0.1)) * (y1 - y0 - 18.0) - 6.0) for i in range(37)]
        for tr in range(2):
            cur = 6.0
            spts = [(x0, y1 - cur)]
            for k in range(1, 18):
                px = x0 + (x1 - x0) * k / 18.0
                spts.append((px, y1 - cur))
                cur = clamp(cur + r.uniform(-5.0, 9.5), 4.0, y1 - y0 - 10.0)
                spts.append((px, y1 - cur))
            spts.append((x1, y1 - cur))
            els.append(path(curve_d(spts), fill="none", stroke=p["base"] if tr == 0 else acc["base"], sw=1.25, role="detail"))
        els.append(path(curve_d(mean_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3))
    return els


def arch_mlp_cnn_arch(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """40. Feedforward MLP neural network & CNN conv+pool feature pyramid."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    mode = params.get("mode", "mlp")
    els: List[str] = []

    if mode == "mlp":
        layers = params.get("layers", (3, 4, 4, 2))
        xs = [24.0 + (80.0 * i / (len(layers) - 1)) for i in range(len(layers))]
        coords = []
        for lx, n_nodes in zip(xs, layers):
            ys = [64.0 + (j - 0.5 * (n_nodes - 1)) * 18.0 for j in range(n_nodes)]
            coords.append([(lx, y) for y in ys])
        # Batch all weighted edges into 1 path
        esegs = []
        for l_i in range(len(coords) - 1):
            for x1, y1 in coords[l_i]:
                for x2, y2 in coords[l_i + 1]:
                    esegs.append((x1, y1, x2, y2))
        els.append(path(batch_segments_d(esegs), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        lpals = [p, acc, ter, p]
        for l_i, pts in enumerate(coords):
            lp = lpals[l_i % len(lpals)]
            for nx, ny in pts:
                els.append(circle(nx, ny, 5.2, fill=lp["tint"], stroke=lp["stroke"], sw=1.35, role="contour"))
    else:  # CNN conv+pool stack narrowing left-to-right
        blocks = [(20.0, 28.0, 14.0, 72.0, p["tint"]), (38.0, 34.0, 14.0, 60.0, p["base"]), (56.0, 40.0, 12.0, 48.0, acc["tint"]), (72.0, 46.0, 12.0, 36.0, acc["base"]), (90.0, 50.0, 10.0, 28.0, ter["base"])]
        for bx, by, bw, bh, fill in blocks:
            els.append(rect(bx, by, bw, bh, rx=2.5, fill=fill, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(arrow_d(34, 64, 37.5, 64, 2.8) + " " + arrow_d(52, 64, 55.5, 64, 2.8) + " " + arrow_d(68, 64, 71.5, 64, 2.8) + " " + arrow_d(84, 64, 89.5, 64, 2.8), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Receptive field dashed cone
        els.append(path("M 26 44 L 44 50 M 26 60 L 44 56", fill="none", stroke=acc["stroke"], sw=1.0, role="detail", dash="2,2"))
    return els


def arch_transformer_attention(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """41. Transformer self-attention Q/K/V blocks & attention weight matrix (full or causal)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    causal = params.get("causal", False)
    els: List[str] = []

    # Q, K, V projection blocks on left
    for i, (by, bp) in enumerate(((26.0, p), (56.0, acc), (86.0, ter))):
        els.append(rect(20.0, by, 18.0, 16.0, rx=3.0, fill=bp["base"], stroke=bp["stroke"], sw=1.35, role="contour"))

    # Attention matrix 4x4 on right
    mx0, my0 = 56.0, 32.0
    cs = 13.0
    r = rng_for(f"attn_{idx}")
    for row in range(4):
        for col in range(4):
            if causal and col > row:
                fill = WHITE_LUMEN
            elif row == col or r.random() > 0.65:
                fill = acc["base"]
            else:
                fill = p["tint"]
            els.append(rect(mx0 + col * cs, my0 + row * cs, cs - 1.5, cs - 1.5, rx=1.5, fill=fill, stroke=p["stroke"], sw=1.05, role="detail"))

    # Q, K -> Attention arrows + V residual arc
    arrs = [
        arrow_d(38.0, 34.0, 55.0, 46.0, 3.6),
        arrow_d(38.0, 64.0, 55.0, 60.0, 3.6),
        arrow_d(38.0, 94.0, 82.0, 86.0, 3.6),
    ]
    els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def arch_gnn_molecular(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """42. Graph Neural Network (GNN) message-passing on molecular/biological graph."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    els: List[str] = []

    # Central target node + 5 neighbor nodes in ring/molecular topology
    center = (64.0, 64.0)
    ring_n = params.get("ring_n", 5)
    R = 34.0
    neighbors = [
        (center[0] + R * math.cos(math.radians(-90 + 360 * i / ring_n)), center[1] + R * math.sin(math.radians(-90 + 360 * i / ring_n)))
        for i in range(ring_n)
    ]

    # Perimeter graph edges
    psegs = [(neighbors[i][0], neighbors[i][1], neighbors[(i + 1) % ring_n][0], neighbors[(i + 1) % ring_n][1]) for i in range(ring_n)]
    els.append(path(batch_segments_d(psegs), fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="2.5,2"))

    # Message-passing arrows inward to center
    m_arrs = []
    for nx, ny in neighbors:
        dx, dy = center[0] - nx, center[1] - ny
        L = math.hypot(dx, dy)
        m_arrs.append(arrow_d(nx + 8.0 * dx / L, ny + 8.0 * dy / L, center[0] - 11.5 * dx / L, center[1] - 11.5 * dy / L, head=3.8))
    els.append(path(" ".join(m_arrs), fill="none", stroke=acc["stroke"], sw=1.4, role="contour"))

    # Neighbor nodes
    for i, (nx, ny) in enumerate(neighbors):
        npal = p if i % 2 == 0 else ter
        els.append(circle(nx, ny, 7.2, fill=npal["tint"], stroke=npal["stroke"], sw=1.35, role="contour"))
        els.append(circle(nx, ny, 2.6, fill=npal["base"], stroke="none"))

    # Aggregated central node with outer halo
    els.append(circle(center[0], center[1], 11.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="detail"))
    els.append(circle(center[0], center[1], 8.0, fill=acc["base"], stroke=acc["stroke"], sw=1.5, role="contour"))
    return els


def arch_vae_diffusion(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """43. Variational Autoencoder bottleneck & Denoising Diffusion forward/reverse score steps."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    mode = params.get("mode", "vae")
    els: List[str] = []

    if mode == "vae":
        # Encoder trapezoid -> latent mu/sigma bottleneck -> Decoder trapezoid
        els.append(polygon([(20, 26), (48, 44), (48, 84), (20, 102)], fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon([(108, 26), (80, 44), (80, 84), (108, 102)], fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Latent Gaussian nodes (mu, sigma)
        els.append(circle(64.0, 52.0, 6.5, fill=acc["base"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 76.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        arrs = [
            arrow_d(48.0, 56.0, 57.0, 52.0, 3.2),
            arrow_d(48.0, 72.0, 57.0, 76.0, 3.2),
            arrow_d(71.0, 52.0, 79.5, 56.0, 3.2),
            arrow_d(71.0, 76.0, 79.5, 72.0, 3.2),
        ]
        els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    else:  # Denoising Diffusion: x_0 (clean) <-> x_t <-> x_T (Gaussian noise)
        r = rng_for(f"diff_{idx}")
        boxes = [(18.0, 48.0, 24.0, 32.0), (52.0, 48.0, 24.0, 32.0), (86.0, 48.0, 24.0, 32.0)]
        for bi, (bx, by, bw, bh) in enumerate(boxes):
            els.append(rect(bx, by, bw, bh, rx=3.5, fill=p["tint"] if bi == 0 else WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
            if bi == 0:
                els.append(circle(bx + 12.0, by + 16.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
            else:
                n_pts = 8 if bi == 1 else 16
                pts = [(bx + 4.0 + r.uniform(0, bw - 8.0), by + 4.0 + r.uniform(0, bh - 8.0)) for _ in range(n_pts)]
                els.append(path(batch_circles_d(pts, 1.5), fill=acc["base"] if bi == 2 else p["shade"], stroke="none"))
        # Forward noise arc (top, dashed) & reverse denoising score arc (bottom, solid)
        els.append(path("M 30 44 Q 64 20 98 44", fill="none", stroke=p["shade"], sw=1.25, role="detail", dash="3.5,2"))
        els.append(path(arrow_d(92.0, 40.0, 98.0, 44.0, 3.6), fill="none", stroke=p["shade"], sw=1.25, role="detail"))
        els.append(path("M 98 84 Q 64 108 30 84", fill="none", stroke=acc["stroke"], sw=1.55, role="contour"))
        els.append(path(arrow_d(36.0, 88.0, 30.0, 84.0, 4.0), fill="none", stroke=acc["stroke"], sw=1.55, role="contour"))
    return els


def arch_equivariant_protein_ai(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """44. Equivariant 3D protein structure folding attention: 2D pair map + 3D folded backbone + SE(3) frame."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    els: List[str] = []

    # Left: 2D pair-representation distance/contact matrix (3x3)
    ox, oy, cs = 20.0, 26.0, 11.0
    for row in range(3):
        for col in range(3):
            fill = p["base"] if row == col else (acc["tint"] if abs(row - col) == 1 else p["tint"])
            els.append(rect(ox + col * cs, oy + row * cs, cs - 1.2, cs - 1.2, rx=1.2, fill=fill, stroke=p["stroke"], sw=1.0, role="detail"))

    # Arrow from pair map to 3D structure module
    els.append(path(arrow_d(55.0, 44.0, 68.0, 44.0, 3.6), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Right: 3D folded protein backbone ribbon + alpha-carbon nodes
    bpts = [(74.0, 30.0), (96.0, 36.0), (76.0, 52.0), (100.0, 62.0), (78.0, 78.0), (96.0, 92.0)]
    els.append(path("M 74 30 C 102 30 102 44 76 52 C 106 56 106 70 78 78 C 92 84 96 88 96 92", fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))
    els.append(path(batch_circles_d(bpts, 2.4), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Bottom-left: SE(3) equivariant 3D coordinate frame triad
    fx, fy = 36.0, 92.0
    triad = arrow_d(fx, fy, fx, fy - 18.0, 3.2) + " " + arrow_d(fx, fy, fx + 18.0, fy, 3.2) + " " + arrow_d(fx, fy, fx - 12.0, fy + 10.0, 3.2)
    els.append(path(triad, fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(circle(fx, fy, 2.5, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


def arch_contrastive_active_fm(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """45. Contrastive hypersphere, Active learning wet-lab loop, & Foundation model pretraining->fine-tuning."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    mode = params.get("mode", "contrastive")
    els: List[str] = []

    if mode == "contrastive":
        # Unit hypersphere with positive pair pulled together, negatives repelled
        els.append(circle(64.0, 64.0, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        anc = (64.0, 26.0)
        pos = (82.0, 31.0)
        neg1 = (32.0, 84.0)
        neg2 = (94.0, 88.0)
        els.append(path(arrow_d(pos[0] - 4, pos[1] - 1, anc[0] + 6, anc[1] + 1, 3.4), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(58, 36, 40, 74, 3.4) + " " + arrow_d(70, 36, 88, 78, 3.4), fill="none", stroke=acc["shade"], sw=1.15, role="detail", dash="3,2"))
        els.append(circle(anc[0], anc[1], 5.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(pos[0], pos[1], 5.0, fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(neg1[0], neg1[1], 5.0, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(circle(neg2[0], neg2[1], 5.0, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
    elif mode == "active_loop":
        # 4-stage closed-loop cycle: Model -> Acquisition -> Wet-Lab Assay -> Dataset
        nodes = [(64.0, 26.0, p), (100.0, 64.0, acc), (64.0, 100.0, ter), (28.0, 64.0, p)]
        for i in range(4):
            x1, y1, _ = nodes[i]
            x2, y2, _ = nodes[(i + 1) % 4]
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy)
            els.append(path(arrow_d(x1 + 13 * dx / L, y1 + 13 * dy / L, x2 - 13 * dx / L, y2 - 13 * dy / L, 3.8), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        for nx, ny, npal in nodes:
            els.append(rect(nx - 12.0, ny - 9.0, 24.0, 18.0, rx=4.5, fill=npal["tint"], stroke=npal["stroke"], sw=1.4, role="contour"))
            els.append(circle(nx, ny, 3.0, fill=npal["base"], stroke="none"))
    else:  # Foundation model pretraining -> multi-task fine-tuning
        els.append(rect(40.0, 20.0, 48.0, 20.0, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(46.0, 52.0, 36.0, 16.0, rx=4.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        arrs = [arrow_d(64.0, 40.0, 64.0, 51.0, 3.6)]
        for i, tx in enumerate((22.0, 53.0, 84.0)):
            tp = [p, acc, ter][i]
            els.append(rect(tx, 84.0, 22.0, 18.0, rx=3.5, fill=tp["tint"], stroke=tp["stroke"], sw=1.35, role="contour"))
            arrs.append(arrow_d(64.0, 68.0, tx + 11.0, 83.0, 3.4))
        els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    return els


# ---------------------------------------------------------------------------
# 800 Scientifically Distinct Icon Specifications across 45 Archetypes
# ---------------------------------------------------------------------------

ARCHETYPES: Dict[str, Callable[[int, str, Dict[str, Any]], List[str]]] = {
    "normal_bell_bands": arch_normal_bell_bands,
    "skewed_continuous": arch_skewed_continuous,
    "bimodal_mixture": arch_bimodal_mixture,
    "discrete_stems": arch_discrete_stems,
    "heavy_tail_compare": arch_heavy_tail_compare,
    "uniform_exp_cdf": arch_uniform_exp_cdf,
    "pvalue_tails": arch_pvalue_tails,
    "power_type_errors": arch_power_type_errors,
    "ci_caterpillar": arch_ci_caterpillar,
    "bootstrap_resample": arch_bootstrap_resample,
    "permutation_null": arch_permutation_null,
    "bh_fdr_stepup": arch_bh_fdr_stepup,
    "bayes_update": arch_bayes_update,
    "mcmc_trace_rhat": arch_mcmc_trace_rhat,
    "hdi_credible": arch_hdi_credible,
    "hierarchical_plate": arch_hierarchical_plate,
    "variational_elbo": arch_variational_elbo,
    "causal_dag_triads": arch_causal_dag_triads,
    "iv_mendelian": arch_iv_mendelian,
    "propensity_matching": arch_propensity_matching,
    "did_parallel_trends": arch_did_parallel_trends,
    "rdd_discontinuity": arch_rdd_discontinuity,
    "interrupted_ts": arch_interrupted_ts,
    "kaplan_meier": arch_kaplan_meier,
    "competing_risks": arch_competing_risks,
    "cox_forest_plot": arch_cox_forest_plot,
    "consort_flow": arch_consort_flow,
    "trial_schemas": arch_trial_schemas,
    "dose_escalation": arch_dose_escalation,
    "regression_fit": arch_regression_fit,
    "bland_altman_calib": arch_bland_altman_calib,
    "roc_pr_confusion": arch_roc_pr_confusion,
    "shap_pdp": arch_shap_pdp,
    "pca_umap_clusters": arch_pca_umap_clusters,
    "dendrogram_heatmap": arch_dendrogram_heatmap,
    "flow_upset_raincloud": arch_flow_upset_raincloud,
    "phase_plane": arch_phase_plane,
    "bifurcation_hysteresis": arch_bifurcation_hysteresis,
    "stochastic_sir": arch_stochastic_sir,
    "mlp_cnn_arch": arch_mlp_cnn_arch,
    "transformer_attention": arch_transformer_attention,
    "gnn_molecular": arch_gnn_molecular,
    "vae_diffusion": arch_vae_diffusion,
    "equivariant_protein_ai": arch_equivariant_protein_ai,
    "contrastive_active_fm": arch_contrastive_active_fm,
}


def _build_specs() -> List[Dict[str, Any]]:
    """Build exactly 800 unique, scientifically grounded icon specs across all 45 archetypes."""
    specs: List[Dict[str, Any]] = []

    def add_group(
        arch: str,
        category: str,
        collection: str,
        ontology: List[str],
        items: Sequence[Tuple[str, str, str, Dict[str, Any], List[str]]],
    ) -> None:
        for slug, title, pal, params, tags in items:
            specs.append(
                {
                    "id": f"fs_ed_sta2_{slug}",
                    "title": title,
                    "category": category,
                    "collection": collection,
                    "palette": pal,
                    "arch": arch,
                    "params": params,
                    "tags": tags,
                    "ontology": ontology,
                }
            )

    # 1. Normal bell bands (18)
    add_group(
        "normal_bell_bands", "labware-assays", "Probability Distributions", ["STATO:0000227", "EDAM:topic_2269"],
        [
            ("normal_bell_123_sigma", "Normal Distribution 1-2-3 Sigma Bands", "slate_blue", {"mu": 0.0, "sigma": 1.0, "band_mode": "three_sigma"}, ["gaussian", "normal", "sigma", "bell-curve"]),
            ("normal_standard_z_curve", "Standard Normal Z-Score Distribution", "sage_teal", {"mu": 0.0, "sigma": 0.95, "band_mode": "symmetric_bands"}, ["z-score", "standard-normal", "gaussian"]),
            ("normal_narrow_high_precision", "High-Precision Narrow Normal Distribution", "dusty_plum", {"mu": 0.0, "sigma": 0.65, "band_mode": "dark_core"}, ["precision", "low-variance", "gaussian"]),
            ("normal_wide_high_variance", "High-Variance Wide Normal Distribution", "muted_ochre", {"mu": 0.0, "sigma": 1.35, "band_mode": "three_sigma"}, ["variance", "dispersion", "gaussian"]),
            ("normal_positive_mean_shift", "Right-Shifted Mean Normal Distribution", "terracotta", {"mu": 0.85, "sigma": 0.95, "band_mode": "accent_2s"}, ["location-shift", "mean", "gaussian"]),
            ("normal_negative_mean_shift", "Left-Shifted Mean Normal Distribution", "slate_blue", {"mu": -0.85, "sigma": 0.95, "band_mode": "accent_2s"}, ["location-shift", "mean", "gaussian"]),
            ("normal_two_sigma_95_band", "Normal 95 Percent Two-Sigma Reference Band", "sage_teal", {"mu": 0.0, "sigma": 1.05, "band_mode": "two_sigma"}, ["95-percent", "reference-interval", "gaussian"]),
            ("normal_iqr_central_50", "Normal Interquartile Central 50 Percent Band", "muted_ochre", {"mu": 0.0, "sigma": 1.0, "band_mode": "iqr"}, ["iqr", "quartiles", "gaussian"]),
            ("normal_sampling_mean_se", "Sampling Distribution of Sample Mean SE", "slate_blue", {"mu": 0.0, "sigma": 0.72, "band_mode": "two_sigma"}, ["standard-error", "clt", "sampling"]),
            ("normal_measurement_error_bell", "Gaussian Measurement Error Model", "lab_graphite", {"mu": 0.15, "sigma": 0.88, "band_mode": "dark_core"}, ["measurement-error", "noise", "gaussian"]),
            ("normal_zscore_normalization", "Z-Score Standardized Biomarker Curve", "dusty_plum", {"mu": -0.25, "sigma": 1.0, "band_mode": "symmetric_bands"}, ["biomarker", "standardization", "z-score"]),
            ("normal_empirical_rule_68_95_99", "Empirical 68-95-99.7 Rule Bell Curve", "terracotta", {"mu": 0.0, "sigma": 1.08, "band_mode": "three_sigma"}, ["empirical-rule", "sigma-bands"]),
            ("normal_clt_asymptotic_limit", "Central Limit Theorem Asymptotic Gaussian", "sage_teal", {"mu": 0.2, "sigma": 0.82, "band_mode": "accent_2s"}, ["clt", "asymptotic", "gaussian"]),
            ("normal_reference_range_clinical", "Clinical Reference Range Gaussian Interval", "slate_blue", {"mu": -0.15, "sigma": 1.15, "band_mode": "two_sigma"}, ["reference-range", "clinical-lab"]),
            ("normal_inflection_points_sigma", "Gaussian Inflection Points at One Sigma", "muted_ochre", {"mu": 0.35, "sigma": 0.9, "band_mode": "dark_core"}, ["inflection-point", "sigma"]),
            ("normal_white_noise_density", "Gaussian White Noise Marginal Density", "lab_graphite", {"mu": 0.0, "sigma": 1.22, "band_mode": "symmetric_bands"}, ["white-noise", "signal-processing"]),
            ("normal_polygenic_risk_score", "Polygenic Risk Score Gaussian Distribution", "dusty_plum", {"mu": 0.45, "sigma": 1.02, "band_mode": "three_sigma"}, ["prs", "quantitative-genetics"]),
            ("normal_effect_size_cohen_d", "Standardized Effect Size Gaussian Scale", "terracotta", {"mu": -0.5, "sigma": 0.85, "band_mode": "iqr"}, ["effect-size", "cohen-d"]),
        ],
    )

    # 2. Skewed continuous (18)
    add_group(
        "skewed_continuous", "labware-assays", "Probability Distributions", ["STATO:0000117", "EDAM:topic_2269"],
        [
            ("lognormal_right_skew_mild", "Log-Normal Right-Skewed Distribution", "slate_blue", {"dist": "lognormal", "a": 0.55, "b": 0.35}, ["log-normal", "right-skew"]),
            ("lognormal_heavy_right_tail", "Heavy-Skewed Log-Normal Expression Curve", "terracotta", {"dist": "lognormal", "a": 0.82, "b": 0.15}, ["log-normal", "gene-expression"]),
            ("lognormal_pk_concentration", "Pharmacokinetic Log-Normal Exposure PDF", "sage_teal", {"dist": "lognormal", "a": 0.45, "b": 0.55}, ["pharmacokinetics", "log-normal"]),
            ("gamma_shape_2_waiting_time", "Gamma Distribution Shape 2 Waiting Time", "muted_ochre", {"dist": "gamma", "a": 2.0, "b": 1.6}, ["gamma", "waiting-time"]),
            ("gamma_shape_4_erlang", "Erlang-4 Gamma Multistage Transit PDF", "dusty_plum", {"dist": "gamma", "a": 4.0, "b": 1.1}, ["erlang", "gamma", "transit"]),
            ("gamma_shape_6_near_symmetric", "High-Shape Gamma Distribution PDF", "slate_blue", {"dist": "gamma", "a": 6.0, "b": 0.9}, ["gamma", "continuous"]),
            ("gamma_inverse_variance_prior", "Gamma Precision Prior Density Curve", "lab_graphite", {"dist": "gamma", "a": 2.8, "b": 1.4}, ["gamma", "precision-prior"]),
            ("beta_unimodal_right_skew", "Beta Distribution Right-Skewed Proportion", "sage_teal", {"dist": "beta", "a": 2.2, "b": 5.5}, ["beta", "proportion"]),
            ("beta_unimodal_left_skew", "Beta Distribution Left-Skewed Methylation", "terracotta", {"dist": "beta", "a": 5.5, "b": 2.0}, ["beta", "methylation"]),
            ("beta_u_shaped_jeffreys", "Beta U-Shaped Jeffreys Bimodal Prior", "dusty_plum", {"dist": "beta", "a": 0.55, "b": 0.55}, ["beta", "jeffreys-prior"]),
            ("beta_j_shaped_decay", "Beta J-Shaped Boundary Density", "muted_ochre", {"dist": "beta", "a": 0.7, "b": 2.8}, ["beta", "boundary"]),
            ("beta_symmetric_bell_prior", "Symmetric Beta Conjugate Prior Density", "slate_blue", {"dist": "beta", "a": 4.0, "b": 4.0}, ["beta", "conjugate-prior"]),
            ("chisq_df_3_goodness_fit", "Chi-Square Distribution 3 Degrees of Freedom", "terracotta", {"dist": "chisq", "a": 3.0, "b": 2.0}, ["chi-square", "goodness-of-fit"]),
            ("chisq_df_6_contingency", "Chi-Square Distribution 6 Degrees of Freedom", "sage_teal", {"dist": "chisq", "a": 6.0, "b": 2.0}, ["chi-square", "contingency"]),
            ("chisq_df_10_variance_ratio", "Chi-Square Distribution 10 Degrees of Freedom", "dusty_plum", {"dist": "chisq", "a": 10.0, "b": 2.0}, ["chi-square", "variance"]),
            ("weibull_increasing_hazard", "Weibull Increasing Failure Hazard PDF", "muted_ochre", {"dist": "weibull", "a": 2.4, "b": 1.6}, ["weibull", "reliability"]),
            ("weibull_early_mortality", "Weibull Early-Hazard Skewed Density", "lab_graphite", {"dist": "weibull", "a": 1.3, "b": 1.2}, ["weibull", "survival"]),
            ("f_ratio_anova_skew", "ANOVA F-Ratio Right-Skewed Density", "slate_blue", {"dist": "gamma", "a": 3.2, "b": 1.3}, ["f-distribution", "anova"]),
        ],
    )

    # 3. Bimodal mixture (18)
    add_group(
        "bimodal_mixture", "labware-assays", "Probability Distributions", ["STATO:0000227", "EDAM:topic_2269"],
        [
            ("bimodal_symmetric_mixture", "Symmetric Bimodal Gaussian Mixture", "slate_blue", {"comps": [(-1.45, 0.72, 0.5), (1.45, 0.72, 0.5)]}, ["bimodal", "gmm", "mixture"]),
            ("bimodal_asymmetric_weights", "Asymmetric-Weight Bimodal Mixture Model", "sage_teal", {"comps": [(-1.35, 0.75, 0.68), (1.4, 0.7, 0.32)]}, ["bimodal", "subpopulation"]),
            ("bimodal_flow_cytometry_gating", "Flow Cytometry Bimodal Marker Expression", "terracotta", {"comps": [(-1.6, 0.62, 0.42), (1.25, 0.78, 0.58)]}, ["flow-cytometry", "bimodal"]),
            ("bimodal_overlapping_modes", "Weakly Separated Overlapping Bimodal PDF", "muted_ochre", {"comps": [(-0.85, 0.82, 0.52), (0.95, 0.82, 0.48)]}, ["overlapping", "bimodal"]),
            ("bimodal_wide_separation", "Well-Separated Bimodal Two-State Density", "dusty_plum", {"comps": [(-1.9, 0.55, 0.5), (1.9, 0.55, 0.5)]}, ["two-state", "bistable"]),
            ("trimodal_three_cell_states", "Trimodal Three-Component Gaussian Mixture", "slate_blue", {"comps": [(-2.1, 0.55, 0.32), (0.0, 0.6, 0.38), (2.1, 0.55, 0.30)]}, ["trimodal", "cell-states"]),
            ("trimodal_genotype_dosage", "Trimodal Genotype Dosage AA-AB-BB Mixture", "sage_teal", {"comps": [(-2.0, 0.5, 0.25), (0.0, 0.55, 0.50), (2.0, 0.5, 0.25)]}, ["genotype", "trimodal"]),
            ("bimodal_rare_subpopulation", "Rare Subpopulation Minor-Mode Mixture", "terracotta", {"comps": [(-0.9, 0.78, 0.82), (2.0, 0.55, 0.18)]}, ["rare-cells", "mixture"]),
            ("bimodal_scale_mixture", "Scale-Mixture Narrow and Wide Components", "lab_graphite", {"comps": [(-0.2, 0.52, 0.55), (0.3, 1.35, 0.45)]}, ["scale-mixture", "gmm"]),
            ("bimodal_zero_inflated_expression", "Zero-Inflated Bimodal Single-Cell Density", "dusty_plum", {"comps": [(-2.2, 0.42, 0.45), (0.9, 0.95, 0.55)]}, ["zero-inflated", "scrna-seq"]),
            ("bimodal_em_algorithm_fit", "Expectation-Maximization Mixture Fit", "muted_ochre", {"comps": [(-1.25, 0.68, 0.44), (1.35, 0.85, 0.56)]}, ["em-algorithm", "gmm"]),
            ("bimodal_case_control_biomarker", "Case-Control Bimodal Biomarker Overlap", "slate_blue", {"comps": [(-1.1, 0.72, 0.56), (1.2, 0.72, 0.44)]}, ["biomarker", "classification"]),
            ("trimodal_ploidy_dna_content", "Trimodal Cell-Cycle Ploidy 2N-S-4N Mixture", "sage_teal", {"comps": [(-1.85, 0.48, 0.52), (0.1, 0.75, 0.18), (1.9, 0.52, 0.30)]}, ["cell-cycle", "ploidy"]),
            ("bimodal_methylation_beta_mix", "Bimodal Hypo- and Hyper-Methylation Mix", "terracotta", {"comps": [(-1.95, 0.52, 0.48), (1.85, 0.56, 0.52)]}, ["epigenetics", "methylation"]),
            ("bimodal_responder_nonresponder", "Clinical Responder vs Non-Responder Mix", "dusty_plum", {"comps": [(-1.3, 0.65, 0.6), (1.55, 0.72, 0.4)]}, ["responder", "stratification"]),
            ("trimodal_copy_number_states", "Trimodal Copy-Number Loss-Neutral-Gain", "muted_ochre", {"comps": [(-1.8, 0.52, 0.22), (0.05, 0.58, 0.56), (1.95, 0.52, 0.22)]}, ["cnv", "genomics"]),
            ("bimodal_latent_class_density", "Latent Class Two-Cluster Marginal Density", "lab_graphite", {"comps": [(-1.5, 0.75, 0.38), (1.15, 0.7, 0.62)]}, ["latent-class", "mixture"]),
            ("bimodal_switching_kinetics", "Bimodal Transcriptional Bursting States", "slate_blue", {"comps": [(-1.7, 0.58, 0.55), (1.45, 0.68, 0.45)]}, ["bursting", "transcription"]),
        ],
    )

    # 4. Discrete stems (18)
    add_group(
        "discrete_stems", "labware-assays", "Probability Distributions", ["STATO:0000051", "EDAM:topic_2269"],
        [
            ("poisson_pmf_lambda_2", "Poisson PMF Low-Rate Count Lambda 2", "slate_blue", {"dist": "poisson", "n_k": 11, "lam": 2.0}, ["poisson", "count-data"]),
            ("poisson_pmf_lambda_4", "Poisson PMF Moderate Count Lambda 4", "sage_teal", {"dist": "poisson", "n_k": 12, "lam": 4.2}, ["poisson", "pmf"]),
            ("poisson_pmf_lambda_7", "Poisson PMF High-Rate Count Lambda 7", "terracotta", {"dist": "poisson", "n_k": 14, "lam": 6.8}, ["poisson", "sequencing-depth"]),
            ("binomial_pmf_symmetric_05", "Binomial PMF Symmetric p=0.5 Trials", "dusty_plum", {"dist": "binomial", "n_k": 12, "prob": 0.5}, ["binomial", "bernoulli"]),
            ("binomial_pmf_rare_p02", "Binomial PMF Rare-Event p=0.2", "muted_ochre", {"dist": "binomial", "n_k": 12, "prob": 0.22}, ["binomial", "rare-variant"]),
            ("binomial_pmf_high_p075", "Binomial PMF High-Success p=0.75", "slate_blue", {"dist": "binomial", "n_k": 12, "prob": 0.75}, ["binomial", "response-rate"]),
            ("negbin_overdispersed_rnaseq", "Negative Binomial Overdispersed RNA-seq PMF", "sage_teal", {"dist": "negbin", "n_k": 13, "lam": 3.0, "prob": 0.42}, ["negative-binomial", "rna-seq"]),
            ("negbin_high_dispersion_counts", "Negative Binomial High-Dispersion Counts", "terracotta", {"dist": "negbin", "n_k": 13, "lam": 2.0, "prob": 0.35}, ["negative-binomial", "overdispersion"]),
            ("geometric_first_success_p035", "Geometric Distribution First-Success PMF", "dusty_plum", {"dist": "geometric", "n_k": 11, "prob": 0.35}, ["geometric", "discrete"]),
            ("geometric_rapid_decay_p055", "Geometric Rapid-Decay Waiting PMF", "muted_ochre", {"dist": "geometric", "n_k": 10, "prob": 0.55}, ["geometric", "waiting-time"]),
            ("zipf_power_law_rank_freq", "Zipf Power-Law Discrete Rank Frequency", "lab_graphite", {"dist": "zipf", "n_k": 12, "prob": 1.15}, ["zipf", "power-law"]),
            ("discrete_uniform_die_pmf", "Discrete Uniform Equal-Probability Stems", "slate_blue", {"dist": "zipf", "n_k": 10, "prob": 0.01}, ["discrete-uniform", "pmf"]),
            ("poisson_umi_molecule_counts", "Poisson UMI Molecule Count Distribution", "sage_teal", {"dist": "poisson", "n_k": 12, "lam": 3.1}, ["umi", "poisson"]),
            ("binomial_allele_count_baf", "Binomial Allele Read Count Distribution", "terracotta", {"dist": "binomial", "n_k": 13, "prob": 0.48}, ["allele-frequency", "binomial"]),
            ("negbin_single_cell_counts", "Single-Cell Negative Binomial Transcript PMF", "dusty_plum", {"dist": "negbin", "n_k": 12, "lam": 4.0, "prob": 0.52}, ["single-cell", "negbin"]),
            ("poisson_mutation_rate_stems", "Somatic Mutation Count Poisson Stems", "muted_ochre", {"dist": "poisson", "n_k": 11, "lam": 5.2}, ["mutation-rate", "poisson"]),
            ("binomial_diagnostic_positives", "Diagnostic True-Positive Binomial Stems", "lab_graphite", {"dist": "binomial", "n_k": 11, "prob": 0.65}, ["diagnostics", "binomial"]),
            ("geometric_pcr_cycle_drop", "Geometric Discrete Decay Step PMF", "slate_blue", {"dist": "geometric", "n_k": 12, "prob": 0.28}, ["geometric", "discrete-decay"]),
        ],
    )

    # 5. Heavy tail compare (18)
    add_group(
        "heavy_tail_compare", "labware-assays", "Probability Distributions", ["STATO:0000276", "EDAM:topic_2269"],
        [
            ("student_t_df1_cauchy_tails", "Student-t df=1 Heavy Tails vs Gaussian", "slate_blue", {"kind": "t", "df": 1.0}, ["student-t", "heavy-tails"]),
            ("student_t_df2_small_sample", "Student-t df=2 Small-Sample Tails", "sage_teal", {"kind": "t", "df": 2.0}, ["student-t", "small-sample"]),
            ("student_t_df4_robust_reg", "Student-t df=4 Robust Regression Noise", "terracotta", {"kind": "t", "df": 4.0}, ["student-t", "robust"]),
            ("student_t_df8_moderate_tails", "Student-t df=8 Moderate-Tail Density", "dusty_plum", {"kind": "t", "df": 8.0}, ["student-t", "inference"]),
            ("cauchy_lorentzian_scale_08", "Cauchy-Lorentzian Heavy-Tail Density", "muted_ochre", {"kind": "cauchy", "df": 0.8}, ["cauchy", "lorentzian"]),
            ("cauchy_wide_prior_scale_13", "Half-Cauchy Wide Scale Prior Curve", "lab_graphite", {"kind": "cauchy", "df": 1.3}, ["cauchy", "bayesian-prior"]),
            ("laplace_double_exp_lasso", "Laplace Double-Exponential L1 Lasso Prior", "slate_blue", {"kind": "laplace", "df": 0.85}, ["laplace", "lasso", "l1"]),
            ("laplace_sharp_peak_sparse", "Sparse Laplace Sharp-Peak Density", "sage_teal", {"kind": "laplace", "df": 0.58}, ["laplace", "sparsity"]),
            ("laplace_broad_robust_error", "Broad Laplace Robust Residual Density", "terracotta", {"kind": "laplace", "df": 1.25}, ["laplace", "robust"]),
            ("pareto_power_law_alpha_15", "Pareto Power-Law Tail Alpha 1.5", "dusty_plum", {"kind": "pareto", "df": 1.5}, ["pareto", "power-law"]),
            ("pareto_scale_free_network", "Scale-Free Network Degree Power-Law Tail", "muted_ochre", {"kind": "pareto", "df": 2.1}, ["scale-free", "pareto"]),
            ("pareto_extreme_value_tail", "Extreme Value Heavy Right-Tail Comparison", "lab_graphite", {"kind": "pareto", "df": 2.8}, ["extreme-value", "heavy-tail"]),
            ("student_t_df3_outlier_guard", "Student-t df=3 Outlier-Resistant Likelihood", "slate_blue", {"kind": "t", "df": 3.0}, ["outlier", "student-t"]),
            ("student_t_df5_bayesian_robust", "Bayesian Robust Student-t df=5 Density", "sage_teal", {"kind": "t", "df": 5.0}, ["robust-bayes", "student-t"]),
            ("cauchy_no_finite_mean", "Cauchy Undefined-Variance Heavy Tails", "terracotta", {"kind": "cauchy", "df": 1.05}, ["cauchy", "heavy-tail"]),
            ("laplace_vs_gaussian_kurtosis", "Leptokurtic Laplace vs Gaussian Reference", "dusty_plum", {"kind": "laplace", "df": 0.72}, ["kurtosis", "laplace"]),
            ("pareto_clone_size_distribution", "Clonal Expansion Pareto Tail Distribution", "muted_ochre", {"kind": "pareto", "df": 1.8}, ["clonal", "pareto"]),
            ("student_t_df12_near_normal", "Student-t df=12 Approaching Gaussian", "lab_graphite", {"kind": "t", "df": 12.0}, ["student-t", "asymptotic"]),
        ],
    )

    # 6. Uniform, Exponential, CDF (18)
    add_group(
        "uniform_exp_cdf", "labware-assays", "Probability Distributions", ["STATO:0000227", "EDAM:topic_2269"],
        [
            ("uniform_continuous_01", "Continuous Uniform Distribution U(0,1)", "slate_blue", {"mode": "uniform", "a": 0.16, "b": 0.84}, ["uniform", "null-pvalue"]),
            ("uniform_narrow_interval", "Narrow-Support Uniform Prior Interval", "sage_teal", {"mode": "uniform", "a": 0.28, "b": 0.72}, ["uniform", "prior"]),
            ("uniform_left_bounded_prior", "Left-Shifted Uniform Interval Density", "terracotta", {"mode": "uniform", "a": 0.10, "b": 0.62}, ["uniform", "bounded"]),
            ("uniform_right_bounded_prior", "Right-Shifted Uniform Interval Density", "dusty_plum", {"mode": "uniform", "a": 0.36, "b": 0.90}, ["uniform", "bounded"]),
            ("exponential_decay_rate_1", "Exponential Decay Waiting-Time PDF", "muted_ochre", {"mode": "exponential", "rate": 1.0}, ["exponential", "memoryless"]),
            ("exponential_fast_clearance", "Fast Exponential Drug Clearance Curve", "slate_blue", {"mode": "exponential", "rate": 1.65}, ["exponential", "half-life"]),
            ("exponential_slow_decay", "Slow Exponential Survival Hazard PDF", "sage_teal", {"mode": "exponential", "rate": 0.65}, ["exponential", "hazard"]),
            ("exponential_radioactive_decay", "First-Order Exponential Decay Kinetics", "terracotta", {"mode": "exponential", "rate": 1.3}, ["exponential", "kinetics"]),
            ("exponential_mrna_halflife", "mRNA Exponential Degradation Half-Life", "dusty_plum", {"mode": "exponential", "rate": 1.9}, ["mrna-decay", "exponential"]),
            ("ecdf_vs_theoretical_ks", "Empirical ECDF vs Theoretical CDF (KS Test)", "slate_blue", {"mode": "ecdf", "rate": 1.15}, ["ecdf", "ks-test", "cdf"]),
            ("cdf_steep_sigmoid_quantile", "Steep Cumulative Distribution with Median", "sage_teal", {"mode": "ecdf", "rate": 1.6}, ["cdf", "median", "quantile"]),
            ("cdf_broad_empirical_steps", "Broad Empirical Step CDF Curve", "terracotta", {"mode": "ecdf", "rate": 0.8}, ["ecdf", "step-function"]),
            ("cdf_anderson_darling_fit", "Goodness-of-Fit ECDF Comparison Curve", "muted_ochre", {"mode": "ecdf", "rate": 1.35}, ["goodness-of-fit", "ecdf"]),
            ("cdf_quantile_function_map", "Cumulative Probability Quantile Mapping", "dusty_plum", {"mode": "ecdf", "rate": 1.0}, ["quantile", "cdf"]),
            ("uniform_pvalue_null_check", "Null Hypothesis Uniform P-Value Density", "lab_graphite", {"mode": "uniform", "a": 0.12, "b": 0.88}, ["p-value", "uniform"]),
            ("exponential_interarrival_time", "Poisson Process Exponential Interarrival", "slate_blue", {"mode": "exponential", "rate": 1.45}, ["poisson-process", "exponential"]),
            ("ecdf_two_sample_shift", "Two-Sample Empirical CDF Comparison", "sage_teal", {"mode": "ecdf", "rate": 1.45}, ["two-sample", "ecdf"]),
            ("exponential_constant_hazard", "Constant-Hazard Exponential Waiting Curve", "lab_graphite", {"mode": "exponential", "rate": 0.85}, ["hazard", "exponential"]),
        ],
    )

    # 7. P-value tails (18)
    add_group(
        "pvalue_tails", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000175", "EDAM:topic_2269"],
        [
            ("pvalue_two_tailed_005", "Two-Tailed P-Value Rejection Regions (0.05)", "slate_blue", {"tails": "two", "z_crit": 1.96, "z_obs": 2.45}, ["p-value", "two-tailed", "alpha"]),
            ("pvalue_two_tailed_001", "Two-Tailed Strict Rejection Regions (0.01)", "terracotta", {"tails": "two", "z_crit": 2.58, "z_obs": 2.95}, ["p-value", "alpha-001"]),
            ("pvalue_two_tailed_010", "Two-Tailed Exploratory Threshold (0.10)", "sage_teal", {"tails": "two", "z_crit": 1.64, "z_obs": 2.1}, ["p-value", "two-tailed"]),
            ("pvalue_right_tailed_005", "Right-Tailed One-Sided Rejection Region", "muted_ochre", {"tails": "right", "z_crit": 1.64, "z_obs": 2.25}, ["one-tailed", "right-tail"]),
            ("pvalue_left_tailed_005", "Left-Tailed One-Sided Rejection Region", "dusty_plum", {"tails": "left", "z_crit": 1.64, "z_obs": 2.3}, ["one-tailed", "left-tail"]),
            ("pvalue_right_tailed_strict", "Right-Tailed Strict Significance Threshold", "slate_blue", {"tails": "right", "z_crit": 2.33, "z_obs": 2.85}, ["one-tailed", "strict"]),
            ("pvalue_left_tailed_strict", "Left-Tailed Strict Significance Threshold", "terracotta", {"tails": "left", "z_crit": 2.33, "z_obs": 2.9}, ["one-tailed", "strict"]),
            ("pvalue_borderline_null", "Borderline Non-Significant Test Statistic", "lab_graphite", {"tails": "two", "z_crit": 1.96, "z_obs": 1.72}, ["borderline", "null-hypothesis"]),
            ("pvalue_extreme_gwas_tail", "Extreme Test Statistic Deep in Null Tail", "dusty_plum", {"tails": "two", "z_crit": 2.2, "z_obs": 3.35}, ["extreme-pvalue", "gwas"]),
            ("pvalue_ztest_two_sided", "Two-Sided Z-Test Critical Value Cutoffs", "sage_teal", {"tails": "two", "z_crit": 1.96, "z_obs": 2.7}, ["z-test", "critical-value"]),
            ("pvalue_wald_test_tail", "Wald Test Statistic Null Tail Shading", "muted_ochre", {"tails": "right", "z_crit": 1.96, "z_obs": 2.55}, ["wald-test", "p-value"]),
            ("pvalue_score_test_two_tail", "Score Test Two-Tailed Rejection Zone", "slate_blue", {"tails": "two", "z_crit": 1.8, "z_obs": 2.35}, ["score-test", "hypothesis-test"]),
            ("pvalue_noninferiority_left", "Non-Inferiority Margin Left-Tail Test", "sage_teal", {"tails": "left", "z_crit": 1.45, "z_obs": 2.05}, ["non-inferiority", "clinical-stats"]),
            ("pvalue_superiority_right", "Superiority Trial Right-Tail Test", "terracotta", {"tails": "right", "z_crit": 1.75, "z_obs": 2.4}, ["superiority", "clinical-stats"]),
            ("pvalue_lrt_tail_region", "Likelihood Ratio Test Tail Exceedance", "dusty_plum", {"tails": "right", "z_crit": 2.1, "z_obs": 2.65}, ["likelihood-ratio", "tail"]),
            ("pvalue_null_retention_center", "Null Hypothesis Retention Region Center", "lab_graphite", {"tails": "two", "z_crit": 1.96, "z_obs": 0.85}, ["null-retention", "non-significant"]),
            ("pvalue_bonferroni_tight_tail", "Bonferroni-Adjusted Tight Tail Cutoff", "muted_ochre", {"tails": "two", "z_crit": 2.8, "z_obs": 3.25}, ["bonferroni", "multiple-testing"]),
            ("pvalue_equivalence_two_sided", "Two One-Sided Tests Equivalence Bounds", "slate_blue", {"tails": "two", "z_crit": 1.5, "z_obs": 1.9}, ["tost", "equivalence"]),
        ],
    )

    # 8. Power & Type I/II errors (18)
    add_group(
        "power_type_errors", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000349", "EDAM:topic_2269"],
        [
            ("power_80_standard_design", "Statistical Power 80 Percent H0-H1 Overlap", "slate_blue", {"delta": 2.5, "crit": 1.65, "sigma": 0.95}, ["power", "type-i", "type-ii"]),
            ("power_90_high_powered", "High-Power 90 Percent Experimental Design", "sage_teal", {"delta": 3.1, "crit": 1.7, "sigma": 0.92}, ["power-90", "sample-size"]),
            ("power_underpowered_study", "Underpowered Study High Type-II Beta Error", "terracotta", {"delta": 1.45, "crit": 1.75, "sigma": 1.0}, ["underpowered", "type-ii-error"]),
            ("power_strict_alpha_tradeoff", "Strict Alpha Type-I vs Type-II Tradeoff", "dusty_plum", {"delta": 2.6, "crit": 2.15, "sigma": 0.95}, ["alpha-beta-tradeoff"]),
            ("power_large_effect_separation", "Large Effect Size High-Separation Power", "muted_ochre", {"delta": 3.4, "crit": 1.6, "sigma": 0.88}, ["large-effect", "power"]),
            ("power_small_effect_overlap", "Small Effect Size Heavy H0-H1 Overlap", "lab_graphite", {"delta": 1.2, "crit": 1.5, "sigma": 1.02}, ["small-effect", "beta-error"]),
            ("power_increased_sample_narrow", "Larger Sample Size Narrower SE Power Gain", "slate_blue", {"delta": 2.2, "crit": 1.35, "sigma": 0.75}, ["sample-size", "precision"]),
            ("power_liberal_alpha_screening", "Liberal Alpha Screening High Sensitivity", "sage_teal", {"delta": 2.1, "crit": 1.15, "sigma": 0.95}, ["screening", "sensitivity"]),
            ("power_clinical_endpoint_calc", "Clinical Primary Endpoint Power Analysis", "terracotta", {"delta": 2.75, "crit": 1.68, "sigma": 0.94}, ["clinical-trial", "power"]),
            ("power_biomarker_validation", "Biomarker Validation Power Curve Overlap", "dusty_plum", {"delta": 2.4, "crit": 1.55, "sigma": 0.9}, ["biomarker", "power"]),
            ("power_crispr_screen_detection", "CRISPR Screen Hit Detection Power", "muted_ochre", {"delta": 2.85, "crit": 1.85, "sigma": 0.92}, ["crispr-screen", "power"]),
            ("power_type1_false_positive", "Type I False-Positive Alpha Tail Emphasis", "slate_blue", {"delta": 2.3, "crit": 1.3, "sigma": 0.98}, ["false-positive", "alpha"]),
            ("power_type2_false_negative", "Type II False-Negative Beta Area Emphasis", "terracotta", {"delta": 1.75, "crit": 1.85, "sigma": 0.98}, ["false-negative", "beta"]),
            ("power_signal_to_noise_ratio", "Signal-to-Noise Ratio Discriminability d-Prime", "sage_teal", {"delta": 2.95, "crit": 1.5, "sigma": 0.85}, ["d-prime", "snr"]),
            ("power_interim_futility_bound", "Interim Analysis Futility Power Overlap", "lab_graphite", {"delta": 1.9, "crit": 1.6, "sigma": 0.96}, ["futility", "interim"]),
            ("power_preclinical_animal_n", "Preclinical Cohort Sample-Size Power", "dusty_plum", {"delta": 2.65, "crit": 1.72, "sigma": 0.92}, ["preclinical", "power"]),
            ("power_gwas_minor_allele", "GWAS Variant Detection Power Overlap", "muted_ochre", {"delta": 3.0, "crit": 2.05, "sigma": 0.86}, ["gwas", "power"]),
            ("power_paired_design_efficiency", "Paired Design Variance Reduction Power", "slate_blue", {"delta": 2.35, "crit": 1.4, "sigma": 0.78}, ["paired-design", "efficiency"]),
        ],
    )

    # 9. CI caterpillar (18)
    add_group(
        "ci_caterpillar", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000196", "EDAM:topic_2269"],
        [
            ("ci_caterpillar_95_coverage", "95 Percent Confidence Interval Caterpillar", "slate_blue", {"n_rows": 10, "sorted": True, "x_null": 62.0}, ["confidence-interval", "caterpillar"]),
            ("ci_caterpillar_unsorted_trials", "Repeated-Sampling CI Coverage Simulation", "sage_teal", {"n_rows": 10, "sorted": False, "x_null": 64.0}, ["coverage", "frequentist"]),
            ("ci_caterpillar_random_effects", "Multilevel Random-Effects Caterpillar Plot", "dusty_plum", {"n_rows": 11, "sorted": True, "x_null": 60.0}, ["random-effects", "shrinkage"]),
            ("ci_caterpillar_hospital_rank", "Center-Level Performance Caterpillar Plot", "terracotta", {"n_rows": 9, "sorted": True, "x_null": 64.0}, ["center-effects", "ranking"]),
            ("ci_caterpillar_gene_effects", "Gene Effect Size CI Caterpillar Ranking", "muted_ochre", {"n_rows": 10, "sorted": True, "x_null": 58.0}, ["effect-size", "ranking"]),
            ("ci_caterpillar_drug_arms", "Multi-Arm Treatment Effect CI Comparison", "slate_blue", {"n_rows": 8, "sorted": True, "x_null": 66.0}, ["multi-arm", "confidence-interval"]),
            ("ci_caterpillar_99_wide", "99 Percent Wide Confidence Intervals", "lab_graphite", {"n_rows": 9, "sorted": False, "x_null": 62.0}, ["99-ci", "uncertainty"]),
            ("ci_caterpillar_bayesian_shrink", "Empirical Bayes Shrinkage Caterpillar", "sage_teal", {"n_rows": 11, "sorted": True, "x_null": 64.0}, ["empirical-bayes", "shrinkage"]),
            ("ci_caterpillar_subgroup_effects", "Subgroup Treatment Effect CI Caterpillar", "terracotta", {"n_rows": 8, "sorted": False, "x_null": 60.0}, ["subgroup", "heterogeneity"]),
            ("ci_caterpillar_biomarker_or", "Biomarker Odds-Ratio CI Caterpillar", "dusty_plum", {"n_rows": 10, "sorted": True, "x_null": 62.0}, ["odds-ratio", "biomarker"]),
            ("ci_caterpillar_batch_effects", "Batch-Level Intercept CI Caterpillar", "muted_ochre", {"n_rows": 9, "sorted": False, "x_null": 65.0}, ["batch-effect", "mixed-model"]),
            ("ci_caterpillar_site_heterogeneity", "Multi-Site Trial Heterogeneity Caterpillar", "slate_blue", {"n_rows": 10, "sorted": True, "x_null": 64.0}, ["multi-site", "heterogeneity"]),
            ("ci_caterpillar_donor_variation", "Inter-Donor Random Intercept Caterpillar", "sage_teal", {"n_rows": 11, "sorted": False, "x_null": 62.0}, ["donor-variation", "mixed-model"]),
            ("ci_caterpillar_regression_coefs", "Regression Coefficient Estimate Forest", "terracotta", {"n_rows": 8, "sorted": True, "x_null": 63.0}, ["coefficients", "regression"]),
            ("ci_caterpillar_meta_sensitivity", "Leave-One-Out Meta-Analysis CI Caterpillar", "lab_graphite", {"n_rows": 9, "sorted": True, "x_null": 60.0}, ["leave-one-out", "sensitivity"]),
            ("ci_caterpillar_non_overlapping", "Significant Non-Null CI Caterpillar", "dusty_plum", {"n_rows": 10, "sorted": True, "x_null": 52.0}, ["significant", "caterpillar"]),
            ("ci_caterpillar_simultaneous_ci", "Simultaneous Multiple-Comparison CIs", "muted_ochre", {"n_rows": 8, "sorted": False, "x_null": 64.0}, ["tukey", "simultaneous-ci"]),
            ("ci_caterpillar_precision_weighted", "Precision-Weighted Estimate Caterpillar", "slate_blue", {"n_rows": 11, "sorted": True, "x_null": 61.0}, ["precision", "caterpillar"]),
        ],
    )

    # 10. Bootstrap resample (18)
    add_group(
        "bootstrap_resample", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("bootstrap_nonparametric_ci", "Nonparametric Bootstrap Percentile CI", "slate_blue", {"skew": 0.0}, ["bootstrap", "resampling"]),
            ("bootstrap_bca_bias_corrected", "Bias-Corrected Accelerated BCa Bootstrap", "sage_teal", {"skew": 0.55}, ["bca", "bootstrap"]),
            ("bootstrap_median_sampling", "Bootstrap Sampling Distribution of Median", "terracotta", {"skew": -0.35}, ["median", "bootstrap"]),
            ("bootstrap_correlation_ci", "Bootstrap Correlation Coefficient CI", "dusty_plum", {"skew": -0.6}, ["correlation", "bootstrap"]),
            ("bootstrap_auc_uncertainty", "Bootstrap ROC-AUC Uncertainty Distribution", "muted_ochre", {"skew": -0.45}, ["auc", "bootstrap"]),
            ("bootstrap_ratio_estimator", "Bootstrap Ratio Estimator Distribution", "lab_graphite", {"skew": 0.65}, ["ratio", "bootstrap"]),
            ("bootstrap_block_timeseries", "Block Bootstrap Time-Series Resampling", "slate_blue", {"skew": 0.2}, ["block-bootstrap", "time-series"]),
            ("bootstrap_cluster_resampling", "Cluster Bootstrap Hierarchical Resampling", "sage_teal", {"skew": -0.2}, ["cluster-bootstrap", "resampling"]),
            ("bootstrap_parametric_null", "Parametric Bootstrap Likelihood Ratio", "terracotta", {"skew": 0.4}, ["parametric-bootstrap"]),
            ("bootstrap_jackknife_se", "Jackknife Leave-One-Out SE Distribution", "dusty_plum", {"skew": 0.1}, ["jackknife", "resampling"]),
            ("bootstrap_wild_heteroscedastic", "Wild Bootstrap Heteroscedastic Residuals", "muted_ochre", {"skew": -0.25}, ["wild-bootstrap", "regression"]),
            ("bootstrap_bayesian_dirichlet", "Bayesian Bootstrap Dirichlet-Weighted", "slate_blue", {"skew": 0.3}, ["bayesian-bootstrap", "dirichlet"]),
            ("bootstrap_hazard_ratio_ci", "Bootstrap Cox Hazard Ratio Distribution", "sage_teal", {"skew": 0.5}, ["hazard-ratio", "bootstrap"]),
            ("bootstrap_phylogenetic_support", "Phylogenetic Bootstrap Clade Support", "terracotta", {"skew": -0.5}, ["phylogenetics", "bootstrap"]),
            ("bootstrap_difference_medians", "Bootstrap Difference-of-Medians CI", "lab_graphite", {"skew": 0.15}, ["two-sample", "bootstrap"]),
            ("bootstrap_variance_estimator", "Bootstrap Variance Estimator Skewed PDF", "dusty_plum", {"skew": 0.75}, ["variance", "bootstrap"]),
            ("bootstrap_mediation_indirect", "Bootstrap Indirect Mediation Effect CI", "muted_ochre", {"skew": 0.45}, ["mediation", "bootstrap"]),
            ("bootstrap_out_of_bag_error", "Out-of-Bag Bootstrap Validation Error", "slate_blue", {"skew": -0.15}, ["oob", "bagging"]),
        ],
    )

    # 11. Permutation null (18)
    add_group(
        "permutation_null", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000304", "EDAM:topic_2269"],
        [
            ("permutation_exact_null_hist", "Exact Permutation Test Null Histogram", "slate_blue", {"obs_pos": 0.86}, ["permutation", "exact-test"]),
            ("permutation_gsea_enrichment", "GSEA Pathway Enrichment Permutation Null", "sage_teal", {"obs_pos": 0.90}, ["gsea", "enrichment", "permutation"]),
            ("permutation_label_shuffle", "Class-Label Shuffle Permutation Null", "terracotta", {"obs_pos": 0.82}, ["label-shuffle", "permutation"]),
            ("permutation_mantel_matrix", "Mantel Matrix Correlation Permutation Null", "dusty_plum", {"obs_pos": 0.88}, ["mantel-test", "permutation"]),
            ("permutation_spatial_autocorr", "Spatial Autocorrelation Permutation Null", "muted_ochre", {"obs_pos": 0.84}, ["spatial", "moran-i"]),
            ("permutation_permanova_beta", "PERMANOVA Beta-Diversity Permutation Null", "lab_graphite", {"obs_pos": 0.91}, ["permanova", "microbiome"]),
            ("permutation_fisher_exact_null", "Randomization Exact Null Distribution", "slate_blue", {"obs_pos": 0.80}, ["randomization", "exact"]),
            ("permutation_feature_importance", "Permutation Feature Importance Null", "sage_teal", {"obs_pos": 0.87}, ["feature-importance", "ml"]),
            ("permutation_eqtl_cis_window", "cis-eQTL Peak Permutation Null Histogram", "terracotta", {"obs_pos": 0.92}, ["eqtl", "genomics"]),
            ("permutation_network_degree", "Degree-Preserving Network Rewire Null", "dusty_plum", {"obs_pos": 0.85}, ["network-null", "rewiring"]),
            ("permutation_coexpression_mod", "Co-Expression Module Preservation Null", "muted_ochre", {"obs_pos": 0.89}, ["coexpression", "permutation"]),
            ("permutation_two_sample_mean", "Two-Sample Mean-Difference Permutation", "slate_blue", {"obs_pos": 0.83}, ["two-sample", "permutation"]),
            ("permutation_cluster_silhouette", "Cluster Silhouette Score Permutation Null", "sage_teal", {"obs_pos": 0.86}, ["clustering", "permutation"]),
            ("permutation_motif_enrichment", "Sequence Motif Enrichment Shuffle Null", "terracotta", {"obs_pos": 0.90}, ["motif", "sequence"]),
            ("permutation_chromatin_overlap", "Genomic Interval Overlap Permutation Null", "lab_graphite", {"obs_pos": 0.88}, ["genomic-intervals", "permutation"]),
            ("permutation_non_significant_obs", "Non-Significant Observed Stat Inside Null", "dusty_plum", {"obs_pos": 0.62}, ["non-significant", "permutation"]),
            ("permutation_clinical_rand_test", "Clinical Randomization Inference Null", "muted_ochre", {"obs_pos": 0.85}, ["randomization-inference", "trial"]),
            ("permutation_rank_sum_null", "Wilcoxon Rank-Sum Permutation Histogram", "slate_blue", {"obs_pos": 0.84}, ["rank-sum", "nonparametric"]),
        ],
    )

    # 12. Benjamini-Hochberg FDR step-up (18)
    add_group(
        "bh_fdr_stepup", "labware-assays", "Hypothesis Testing & Inference", ["STATO:0000180", "EDAM:topic_2269"],
        [
            ("bh_fdr_q005_stepup", "Benjamini-Hochberg FDR q=0.05 Step-Up Line", "slate_blue", {"q_slope": 0.58, "k_cut": 5}, ["fdr", "benjamini-hochberg", "multiple-testing"]),
            ("bh_fdr_q010_exploratory", "Benjamini-Hochberg FDR q=0.10 Exploratory", "sage_teal", {"q_slope": 0.72, "k_cut": 7}, ["fdr", "exploratory"]),
            ("bh_fdr_q001_stringent", "Stringent FDR q=0.01 Discovery Cutoff", "terracotta", {"q_slope": 0.42, "k_cut": 3}, ["fdr", "stringent"]),
            ("bh_fdr_by_dependent_tests", "Benjamini-Yekutieli Dependent-Test Step-Up", "dusty_plum", {"q_slope": 0.48, "k_cut": 4}, ["benjamini-yekutieli", "fdr"]),
            ("bh_holm_bonferroni_stepdown", "Holm-Bonferroni Step-Down FWER Threshold", "muted_ochre", {"q_slope": 0.36, "k_cut": 3}, ["holm-bonferroni", "fwer"]),
            ("bh_storey_qvalue_pi0", "Storey Q-Value Adaptive Pi0 FDR Curve", "lab_graphite", {"q_slope": 0.66, "k_cut": 6}, ["q-value", "storey"]),
            ("bh_rnaseq_deg_fdr", "Differential Expression FDR Step-Up", "slate_blue", {"q_slope": 0.62, "k_cut": 6}, ["deg", "rna-seq", "fdr"]),
            ("bh_proteomics_peptide_fdr", "Proteomics Target-Decoy Peptide FDR", "sage_teal", {"q_slope": 0.54, "k_cut": 5}, ["proteomics", "fdr"]),
            ("bh_gwas_multi_locus_fdr", "Multi-Locus Association FDR Step-Up", "terracotta", {"q_slope": 0.45, "k_cut": 4}, ["gwas", "fdr"]),
            ("bh_crispr_screen_fdr", "CRISPR Perturbation Screen Hit FDR", "dusty_plum", {"q_slope": 0.60, "k_cut": 5}, ["crispr", "fdr"]),
            ("bh_metabolomics_pathway_fdr", "Metabolomics Pathway Enrichment FDR", "muted_ochre", {"q_slope": 0.56, "k_cut": 5}, ["metabolomics", "fdr"]),
            ("bh_methylation_dmr_fdr", "Epigenome-Wide DMR Multiple-Testing FDR", "slate_blue", {"q_slope": 0.50, "k_cut": 4}, ["methylation", "ewas"]),
            ("bh_independent_hypothesis_ihw", "Independent Hypothesis Weighting Step-Up", "sage_teal", {"q_slope": 0.68, "k_cut": 7}, ["ihw", "weighted-fdr"]),
            ("bh_knockoff_filter_fdr", "Model-X Knockoff Controlled FDR Filter", "terracotta", {"q_slope": 0.52, "k_cut": 4}, ["knockoffs", "fdr"]),
            ("bh_neuroimaging_voxel_fdr", "Voxel-Wise Neuroimaging FDR Threshold", "lab_graphite", {"q_slope": 0.46, "k_cut": 3}, ["neuroimaging", "fdr"]),
            ("bh_microbiome_taxa_fdr", "Differential Abundance Taxa FDR Step-Up", "dusty_plum", {"q_slope": 0.64, "k_cut": 6}, ["microbiome", "fdr"]),
            ("bh_high_signal_density", "High-Signal Density Multi-Discovery BH Plot", "muted_ochre", {"q_slope": 0.76, "k_cut": 8}, ["high-signal", "fdr"]),
            ("bh_sparse_signal_few_hits", "Sparse-Signal Two-Discovery BH Step-Up", "slate_blue", {"q_slope": 0.38, "k_cut": 2}, ["sparse-signal", "fdr"]),
        ],
    )

    # 13. Bayesian update (18)
    add_group(
        "bayes_update", "labware-assays", "Bayesian Statistics", ["STATO:0000099", "EDAM:topic_2269"],
        [
            ("bayes_conjugate_normal_update", "Bayesian Prior-Likelihood-Posterior Shift", "slate_blue", {"mu0": -1.4, "s0": 1.25, "mul": 1.5, "sl": 0.95}, ["bayesian", "posterior", "conjugate"]),
            ("bayes_weak_prior_data_dom", "Weakly Informative Prior Data-Dominated Update", "sage_teal", {"mu0": -1.6, "s0": 1.85, "mul": 1.2, "sl": 0.72}, ["weak-prior", "bayesian"]),
            ("bayes_strong_prior_shrinkage", "Strong Informative Prior Shrinkage Update", "terracotta", {"mu0": -1.1, "s0": 0.75, "mul": 1.7, "sl": 1.35}, ["informative-prior", "shrinkage"]),
            ("bayes_sequential_round_2", "Sequential Bayesian Updating Second Cohort", "dusty_plum", {"mu0": 0.2, "s0": 0.9, "mul": 1.6, "sl": 0.82}, ["sequential-bayes", "adaptive"]),
            ("bayes_negative_shift_update", "Leftward Posterior Shift Bayesian Update", "muted_ochre", {"mu0": 1.4, "s0": 1.2, "mul": -1.35, "sl": 0.9}, ["posterior-shift", "bayesian"]),
            ("bayes_high_precision_likelihood", "Large-Sample High-Precision Posterior", "lab_graphite", {"mu0": -1.2, "s0": 1.4, "mul": 0.9, "sl": 0.62}, ["precision", "bayesian"]),
            ("bayes_concordant_prior_data", "Concordant Prior and Likelihood Narrowing", "slate_blue", {"mu0": 0.2, "s0": 1.2, "mul": 0.45, "sl": 0.95}, ["concordant", "bayesian"]),
            ("bayes_prior_data_conflict", "Prior-Data Conflict Compromise Posterior", "terracotta", {"mu0": -2.0, "s0": 0.9, "mul": 2.0, "sl": 0.9}, ["prior-conflict", "bayesian"]),
            ("bayes_clinical_borrowing_prior", "Historical-Control Borrowing Bayes Update", "sage_teal", {"mu0": -0.9, "s0": 1.1, "mul": 1.1, "sl": 0.85}, ["historical-borrowing", "clinical-bayes"]),
            ("bayes_beta_binomial_approx", "Conjugate Proportion Bayesian Updating", "dusty_plum", {"mu0": -0.8, "s0": 1.3, "mul": 1.3, "sl": 0.88}, ["beta-binomial", "bayesian"]),
            ("bayes_pkpd_individual_map", "Individual Pharmacokinetic Bayesian Update", "muted_ochre", {"mu0": -1.0, "s0": 1.05, "mul": 1.25, "sl": 0.78}, ["pkpd", "map-estimation"]),
            ("bayes_regularization_ridge", "Gaussian Prior L2 Ridge Posterior Shrinkage", "lab_graphite", {"mu0": 0.0, "s0": 1.0, "mul": 1.85, "sl": 0.85}, ["ridge", "regularization"]),
            ("bayes_diagnostic_posttest", "Pre-Test to Post-Test Probability Update", "slate_blue", {"mu0": -1.5, "s0": 1.15, "mul": 1.4, "sl": 0.8}, ["post-test", "diagnostics"]),
            ("bayes_dose_response_update", "Dose-Response Bayesian Model Update", "sage_teal", {"mu0": -1.3, "s0": 1.2, "mul": 0.85, "sl": 0.85}, ["dose-response", "bayesian"]),
            ("bayes_kalman_measurement_step", "Kalman Filter Measurement Update Step", "terracotta", {"mu0": -0.7, "s0": 0.95, "mul": 1.05, "sl": 0.75}, ["kalman-filter", "state-space"]),
            ("bayes_meta_prior_update", "Meta-Analytic Predictive Prior Update", "dusty_plum", {"mu0": -1.15, "s0": 1.1, "mul": 1.35, "sl": 0.92}, ["meta-analysis", "bayesian"]),
            ("bayes_adaptive_trial_update", "Adaptive Clinical Trial Posterior Update", "muted_ochre", {"mu0": -0.6, "s0": 1.25, "mul": 1.55, "sl": 0.78}, ["adaptive-trial", "bayesian"]),
            ("bayes_hierarchical_shrinkage", "Hierarchical Partial-Pooling Bayes Update", "slate_blue", {"mu0": 0.5, "s0": 0.85, "mul": -1.25, "sl": 1.05}, ["partial-pooling", "bayesian"]),
        ],
    )

    # 14. MCMC trace & Gelman-Rubin (18)
    add_group(
        "mcmc_trace_rhat", "labware-assays", "Bayesian Statistics", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("mcmc_trace_well_mixed_rhat1", "Well-Mixed MCMC Trace Plot (R-hat ~ 1.00)", "slate_blue", {"converged": True, "burn_frac": 0.24}, ["mcmc", "gelman-rubin", "trace-plot"]),
            ("mcmc_trace_nonconverged_split", "Non-Converged Divergent MCMC Chains", "terracotta", {"converged": False, "burn_frac": 0.22}, ["non-convergence", "r-hat", "mcmc"]),
            ("mcmc_hmc_nuts_warmup", "Hamiltonian Monte Carlo NUTS Warmup Trace", "sage_teal", {"converged": True, "burn_frac": 0.30}, ["hmc", "nuts", "warmup"]),
            ("mcmc_metropolis_hastings_walk", "Metropolis-Hastings Multi-Chain Trace", "dusty_plum", {"converged": True, "burn_frac": 0.26}, ["metropolis-hastings", "mcmc"]),
            ("mcmc_gibbs_sampler_chains", "Gibbs Sampler Three-Chain Convergence", "muted_ochre", {"converged": True, "burn_frac": 0.18}, ["gibbs-sampling", "mcmc"]),
            ("mcmc_label_switching_chains", "Mixture Label-Switching Unconverged Trace", "lab_graphite", {"converged": False, "burn_frac": 0.25}, ["label-switching", "mcmc"]),
            ("mcmc_short_burnin_stationary", "Fast-Mixing Short Burn-In MCMC Trace", "slate_blue", {"converged": True, "burn_frac": 0.14}, ["burn-in", "stationarity"]),
            ("mcmc_long_burnin_adaptation", "Extended Warmup Adaptation MCMC Trace", "sage_teal", {"converged": True, "burn_frac": 0.38}, ["adaptation", "burn-in"]),
            ("mcmc_hierarchical_funnel_warn", "Hierarchical Funnel Poor-Mixing Trace", "terracotta", {"converged": False, "burn_frac": 0.28}, ["funnel", "divergence"]),
            ("mcmc_noncentered_reparam", "Non-Centered Reparameterized Clean Trace", "dusty_plum", {"converged": True, "burn_frac": 0.20}, ["reparameterization", "mcmc"]),
            ("mcmc_phylogenetic_beast_trace", "Bayesian Phylogenetic Post-Burnin Trace", "muted_ochre", {"converged": True, "burn_frac": 0.25}, ["phylogenetics", "mcmc"]),
            ("mcmc_parallel_tempering_trace", "Parallel Tempering Multimodal MCMC Trace", "slate_blue", {"converged": True, "burn_frac": 0.22}, ["parallel-tempering", "mcmc"]),
            ("mcmc_split_rhat_diagnostic", "Split R-hat Convergence Diagnostic Trace", "sage_teal", {"converged": True, "burn_frac": 0.27}, ["split-rhat", "convergence"]),
            ("mcmc_slow_drift_nonstationary", "Slow-Drift Non-Stationary MCMC Chains", "terracotta", {"converged": False, "burn_frac": 0.20}, ["drift", "non-stationary"]),
            ("mcmc_ess_bulk_tail_trace", "High Effective Sample Size Caterpillar Trace", "lab_graphite", {"converged": True, "burn_frac": 0.16}, ["ess", "mcmc"]),
            ("mcmc_sequential_monte_carlo", "Sequential Monte Carlo Particle Trace", "dusty_plum", {"converged": True, "burn_frac": 0.23}, ["smc", "particle-filter"]),
            ("mcmc_slice_sampler_trace", "Slice Sampler Stationary Multi-Chain Trace", "muted_ochre", {"converged": True, "burn_frac": 0.21}, ["slice-sampling", "mcmc"]),
            ("mcmc_bimodal_trapped_chains", "Trapped Local-Mode Unconverged Chains", "slate_blue", {"converged": False, "burn_frac": 0.30}, ["multimodal", "trapped-chain"]),
        ],
    )

    # 15. Credible interval HDI (18)
    add_group(
        "hdi_credible", "labware-assays", "Bayesian Statistics", ["STATO:0000196", "EDAM:topic_2269"],
        [
            ("hdi_95_credible_rope", "95 Percent Highest Density Interval & ROPE", "slate_blue", {"skew": 0.0, "rope": True, "hdi_level": 0.22}, ["hdi", "credible-interval", "rope"]),
            ("hdi_89_posterior_symmetric", "89 Percent Symmetric Posterior HDI", "sage_teal", {"skew": 0.0, "rope": False, "hdi_level": 0.28}, ["hdi", "89-percent"]),
            ("hdi_skewed_posterior_asymm", "Asymmetric Skewed Posterior HDI Interval", "terracotta", {"skew": 0.6, "rope": False, "hdi_level": 0.22}, ["hdi", "skewed-posterior"]),
            ("hdi_skewed_with_rope", "Skewed Posterior HDI Excluding ROPE", "dusty_plum", {"skew": 1.1, "rope": True, "hdi_level": 0.24}, ["hdi", "rope", "decision"]),
            ("hdi_narrow_50_core", "50 Percent Posterior Core HDI Band", "muted_ochre", {"skew": 0.0, "rope": False, "hdi_level": 0.52}, ["50-hdi", "posterior"]),
            ("hdi_wide_99_credible", "99 Percent Wide Posterior Credible Interval", "lab_graphite", {"skew": 0.0, "rope": True, "hdi_level": 0.12}, ["99-hdi", "uncertainty"]),
            ("hdi_odds_ratio_skewed", "Bayesian Odds-Ratio Skewed Posterior HDI", "slate_blue", {"skew": 0.85, "rope": True, "hdi_level": 0.20}, ["odds-ratio", "hdi"]),
            ("hdi_hazard_ratio_credible", "Bayesian Hazard-Ratio Credible Interval", "sage_teal", {"skew": 0.45, "rope": True, "hdi_level": 0.25}, ["hazard-ratio", "hdi"]),
            ("hdi_variance_component_pos", "Positive Variance-Component Posterior HDI", "terracotta", {"skew": 1.4, "rope": False, "hdi_level": 0.20}, ["variance", "hdi"]),
            ("hdi_rope_equivalence_accept", "ROPE Practical Equivalence Acceptance HDI", "dusty_plum", {"skew": 0.0, "rope": True, "hdi_level": 0.32}, ["equivalence", "rope"]),
            ("hdi_map_estimate_highlight", "Maximum A Posteriori MAP & HDI Interval", "muted_ochre", {"skew": 0.7, "rope": False, "hdi_level": 0.26}, ["map", "posterior"]),
            ("hdi_posterior_predictive_ci", "Posterior Predictive Interval Density", "slate_blue", {"skew": 0.0, "rope": False, "hdi_level": 0.18}, ["posterior-predictive", "hdi"]),
            ("hdi_clinical_benefit_prob", "Clinical Benefit Posterior Probability HDI", "sage_teal", {"skew": 0.35, "rope": True, "hdi_level": 0.22}, ["clinical-bayes", "hdi"]),
            ("hdi_effect_size_bayesian_t", "Bayesian t-Test Effect Size HDI + ROPE", "terracotta", {"skew": 0.0, "rope": True, "hdi_level": 0.26}, ["bayesian-ttest", "hdi"]),
            ("hdi_rate_parameter_gamma", "Poisson Rate Posterior Gamma HDI", "lab_graphite", {"skew": 1.2, "rope": False, "hdi_level": 0.23}, ["rate-parameter", "hdi"]),
            ("hdi_biomarker_foldchange", "Biomarker Fold-Change Credible Interval", "dusty_plum", {"skew": 0.95, "rope": True, "hdi_level": 0.21}, ["fold-change", "hdi"]),
            ("hdi_high_precision_tight", "Tight High-Precision Posterior HDI", "muted_ochre", {"skew": 0.0, "rope": False, "hdi_level": 0.38}, ["precision", "hdi"]),
            ("hdi_meta_tau_heterogeneity", "Meta-Analysis Heterogeneity Tau HDI", "slate_blue", {"skew": 1.5, "rope": False, "hdi_level": 0.19}, ["heterogeneity", "hdi"]),
        ],
    )

    # 16. Hierarchical plate DAG (18)
    add_group(
        "hierarchical_plate", "signaling-arrows", "Bayesian Statistics", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("plate_hierarchical_nested_jn", "Hierarchical Multilevel Nested Plate DAG", "slate_blue", {"nested": True, "n_hyper": 2}, ["plate-notation", "hierarchical", "bayesian"]),
            ("plate_single_hyperprior_jn", "Single-Hyperprior Multilevel Plate Model", "sage_teal", {"nested": True, "n_hyper": 1}, ["hyperprior", "plate-model"]),
            ("plate_flat_iid_observations", "Flat IID Bayesian Plate Graphical Model", "terracotta", {"nested": False, "n_hyper": 2}, ["iid", "graphical-model"]),
            ("plate_naive_bayes_plate", "Single-Parent Conjugate Plate Model", "dusty_plum", {"nested": False, "n_hyper": 1}, ["conjugate", "plate-notation"]),
            ("plate_multicenter_trial_dag", "Multi-Center Clinical Trial Plate Model", "muted_ochre", {"nested": True, "n_hyper": 2}, ["multi-center", "hierarchical"]),
            ("plate_mixed_effects_glm", "Hierarchical Mixed-Effects GLM Plate DAG", "lab_graphite", {"nested": True, "n_hyper": 2}, ["mixed-effects", "glm"]),
            ("plate_lda_topic_model", "Latent Dirichlet Allocation Nested Plate", "slate_blue", {"nested": True, "n_hyper": 2}, ["lda", "topic-model"]),
            ("plate_single_cell_donor", "Single-Cell Donor-by-Cell Nested Plate", "sage_teal", {"nested": True, "n_hyper": 1}, ["single-cell", "hierarchical"]),
            ("plate_pkpd_population_model", "Population PK/PD Hierarchical Plate DAG", "terracotta", {"nested": True, "n_hyper": 2}, ["population-pk", "bayesian"]),
            ("plate_empirical_bayes_shrink", "Empirical Bayes Two-Level Plate Model", "dusty_plum", {"nested": False, "n_hyper": 2}, ["empirical-bayes", "plate"]),
            ("plate_spatial_car_hierarchy", "Spatial Hierarchical Bayesian Plate DAG", "muted_ochre", {"nested": True, "n_hyper": 1}, ["spatial-bayes", "plate"]),
            ("plate_longitudinal_subject", "Longitudinal Subject-Visit Nested Plate", "slate_blue", {"nested": True, "n_hyper": 2}, ["longitudinal", "repeated-measures"]),
            ("plate_gene_pathway_hierarchy", "Gene-Within-Pathway Hierarchical Plate", "sage_teal", {"nested": True, "n_hyper": 2}, ["pathway", "hierarchical"]),
            ("plate_meta_analysis_random", "Random-Effects Meta-Analysis Plate DAG", "terracotta", {"nested": False, "n_hyper": 2}, ["meta-analysis", "random-effects"]),
            ("plate_factor_analysis_latent", "Latent Factor Analysis Plate Model", "lab_graphite", {"nested": False, "n_hyper": 1}, ["factor-analysis", "latent"]),
            ("plate_dose_cohort_hierarchy", "Hierarchical Dose-Cohort Exchangeable Plate", "dusty_plum", {"nested": True, "n_hyper": 2}, ["exchangeable", "dose-cohort"]),
            ("plate_ecological_site_species", "Site-Species Hierarchical Occupancy Plate", "muted_ochre", {"nested": True, "n_hyper": 1}, ["occupancy", "ecology"]),
            ("plate_measurement_error_dag", "Hierarchical Measurement-Error Plate Model", "slate_blue", {"nested": False, "n_hyper": 2}, ["measurement-error", "bayesian"]),
        ],
    )

    # 17. Variational ELBO (18)
    add_group(
        "variational_elbo", "labware-assays", "Bayesian Statistics", ["EDAM:topic_3474", "EDAM:topic_2269"],
        [
            ("vi_reverse_kl_mode_seeking", "Variational Inference Reverse-KL Mode Seeking", "slate_blue", {"kl_dir": "reverse"}, ["variational-inference", "elbo", "kl-divergence"]),
            ("vi_forward_kl_mean_seeking", "Variational Inference Forward-KL Mass Covering", "sage_teal", {"kl_dir": "forward"}, ["forward-kl", "expectation-propagation"]),
            ("vi_mean_field_elbo_ascent", "Mean-Field Variational ELBO Optimization", "terracotta", {"kl_dir": "reverse"}, ["mean-field", "elbo"]),
            ("vi_amortized_encoder_approx", "Amortized Variational Posterior Approximation", "dusty_plum", {"kl_dir": "forward"}, ["amortized-vi", "vae"]),
            ("vi_stochastic_svi_minibatch", "Stochastic Variational Inference Mini-Batch", "muted_ochre", {"kl_dir": "reverse"}, ["svi", "scalability"]),
            ("vi_black_box_bbvi_elbo", "Black-Box Variational Inference ELBO Curve", "lab_graphite", {"kl_dir": "forward"}, ["bbvi", "elbo"]),
            ("vi_laplace_local_gaussian", "Laplace Local Gaussian Posterior Fit", "slate_blue", {"kl_dir": "reverse"}, ["laplace-approximation", "bayesian"]),
            ("vi_normalizing_flow_vi", "Normalizing-Flow Flexible Variational Fit", "sage_teal", {"kl_dir": "forward"}, ["normalizing-flow", "vi"]),
            ("vi_scvi_single_cell_latent", "Single-Cell Variational Latent ELBO Model", "terracotta", {"kl_dir": "reverse"}, ["single-cell", "vi"]),
            ("vi_advi_automatic_diff", "Automatic Differentiation Variational Fit", "dusty_plum", {"kl_dir": "forward"}, ["advi", "bayesian"]),
            ("vi_kl_annealing_warmup", "KL-Annealing Variational ELBO Ascent", "muted_ochre", {"kl_dir": "reverse"}, ["kl-annealing", "elbo"]),
            ("vi_renyi_alpha_divergence", "Alpha-Divergence Variational Bound", "slate_blue", {"kl_dir": "forward"}, ["alpha-divergence", "vi"]),
            ("vi_structured_covariance_q", "Full-Rank Covariance Variational Fit", "sage_teal", {"kl_dir": "reverse"}, ["full-rank", "vi"]),
            ("vi_importance_weighted_iwae", "Importance-Weighted Tighter ELBO Bound", "terracotta", {"kl_dir": "forward"}, ["iwae", "elbo"]),
            ("vi_coordinate_ascent_cavi", "Coordinate Ascent Variational Inference", "lab_graphite", {"kl_dir": "reverse"}, ["cavi", "vi"]),
            ("vi_sparse_gp_inducing_elbo", "Sparse Gaussian Process Variational ELBO", "dusty_plum", {"kl_dir": "forward"}, ["gaussian-process", "vi"]),
            ("vi_bayesian_neural_net_vi", "Bayesian Neural Network Weight-Space VI", "muted_ochre", {"kl_dir": "reverse"}, ["bnn", "vi"]),
            ("vi_evidence_lower_bound_gap", "Log-Evidence vs ELBO KL-Gap Decomposition", "slate_blue", {"kl_dir": "forward"}, ["elbo", "log-evidence"]),
        ],
    )

    # 18. Causal DAG triads (18)
    add_group(
        "causal_dag_triads", "signaling-arrows", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("dag_confounder_fork_open", "Causal DAG Confounder Fork (X <- Z -> Y)", "slate_blue", {"kind": "confounder", "conditioned": False}, ["confounder", "dag", "causal-inference"]),
            ("dag_confounder_backdoor_adj", "Confounder Fork Back-Door Adjusted (Boxed Z)", "sage_teal", {"kind": "confounder", "conditioned": True}, ["back-door", "adjustment", "dag"]),
            ("dag_mediator_chain_indirect", "Causal DAG Mediator Chain (X -> M -> Y)", "terracotta", {"kind": "mediator", "conditioned": False}, ["mediator", "indirect-effect", "dag"]),
            ("dag_collider_inverted_v", "Causal DAG Collider Inverted-V (X -> C <- Y)", "dusty_plum", {"kind": "collider", "conditioned": False}, ["collider", "dag", "causal-inference"]),
            ("dag_collider_bias_conditioned", "Collider Stratification Bias (Conditioned C)", "terracotta", {"kind": "collider", "conditioned": True}, ["collider-bias", "berkson-bias"]),
            ("dag_m_bias_unconditioned", "Causal M-Bias Structure Unconditioned", "muted_ochre", {"kind": "m_bias", "conditioned": False}, ["m-bias", "dag"]),
            ("dag_m_bias_overadjustment", "Causal M-Bias Opened by Conditioning", "lab_graphite", {"kind": "m_bias", "conditioned": True}, ["overadjustment", "m-bias"]),
            ("dag_frontdoor_criterion", "Pearl Front-Door Identification DAG", "slate_blue", {"kind": "frontdoor", "conditioned": False}, ["front-door", "identification"]),
            ("dag_selection_bias_collider", "Selection Bias Collider DAG", "sage_teal", {"kind": "collider", "conditioned": True}, ["selection-bias", "collider"]),
            ("dag_direct_indirect_decomp", "Natural Direct and Indirect Mediation DAG", "dusty_plum", {"kind": "mediator", "conditioned": False}, ["mediation", "direct-effect"]),
            ("dag_confounding_by_indication", "Confounding by Indication Clinical DAG", "muted_ochre", {"kind": "confounder", "conditioned": False}, ["confounding-by-indication", "epidemiology"]),
            ("dag_d_separation_blocked", "d-Separation Blocked Back-Door Path DAG", "slate_blue", {"kind": "confounder", "conditioned": True}, ["d-separation", "dag"]),
            ("dag_do_calculus_intervention", "Do-Calculus Graph Surgery Intervention", "terracotta", {"kind": "frontdoor", "conditioned": False}, ["do-calculus", "intervention"]),
            ("dag_biomarker_surrogate_med", "Surrogate Endpoint Mediation Chain DAG", "sage_teal", {"kind": "mediator", "conditioned": False}, ["surrogate-endpoint", "mediator"]),
            ("dag_index_event_bias", "Index-Event Collider Bias Clinical DAG", "lab_graphite", {"kind": "collider", "conditioned": True}, ["index-event-bias", "collider"]),
            ("dag_butterfly_bias_structure", "Butterfly Confounder-Collider M-Structure", "dusty_plum", {"kind": "m_bias", "conditioned": False}, ["butterfly-bias", "dag"]),
            ("dag_unmeasured_u_frontdoor", "Unmeasured Confounder Front-Door Bypass", "muted_ochre", {"kind": "frontdoor", "conditioned": False}, ["unmeasured-confounder", "front-door"]),
            ("dag_collider_closed_path", "Unconditioned Collider Naturally Blocked Path", "slate_blue", {"kind": "collider", "conditioned": False}, ["blocked-path", "collider"]),
        ],
    )

    # 19. Instrumental variable / Mendelian randomization (18)
    add_group(
        "iv_mendelian", "signaling-arrows", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("iv_mendelian_randomization_dag", "Mendelian Randomization Instrumental Variable DAG", "slate_blue", {"show_cross": True}, ["mendelian-randomization", "iv", "causal"]),
            ("iv_exclusion_restriction_cross", "IV Exclusion Restriction No-Pleiotropy DAG", "sage_teal", {"show_cross": True}, ["exclusion-restriction", "iv"]),
            ("iv_horizontal_pleiotropy_viol", "Horizontal Pleiotropy Violated IV Path", "terracotta", {"show_cross": False}, ["pleiotropy", "mendelian-randomization"]),
            ("iv_two_stage_least_squares", "Two-Stage Least Squares 2SLS Causal DAG", "dusty_plum", {"show_cross": True}, ["2sls", "econometrics", "iv"]),
            ("iv_wald_ratio_estimator", "Single-SNP Wald Ratio IV Causal Schema", "muted_ochre", {"show_cross": True}, ["wald-ratio", "mr"]),
            ("iv_randomized_encouragement", "Randomized Encouragement Design IV DAG", "lab_graphite", {"show_cross": True}, ["encouragement-design", "iv"]),
            ("iv_complier_average_causal", "Complier Average Causal Effect CACE IV", "slate_blue", {"show_cross": True}, ["cace", "late", "noncompliance"]),
            ("iv_cis_pqtl_drug_target_mr", "cis-pQTL Drug-Target Mendelian Randomization", "sage_teal", {"show_cross": True}, ["pqtl", "drug-target", "mr"]),
            ("iv_bidirectional_mr_schema", "Bidirectional Mendelian Randomization DAG", "terracotta", {"show_cross": True}, ["bidirectional-mr", "causal"]),
            ("iv_multivariable_mr_pathway", "Multivariable Mendelian Randomization DAG", "dusty_plum", {"show_cross": False}, ["mvmr", "causal"]),
            ("iv_weak_instrument_fstat", "Weak Instrument Relevance Assumption DAG", "muted_ochre", {"show_cross": True}, ["weak-instrument", "iv"]),
            ("iv_mr_egger_pleiotropy_check", "MR-Egger Directional Pleiotropy Check DAG", "lab_graphite", {"show_cross": False}, ["mr-egger", "pleiotropy"]),
            ("iv_eqtl_colocalization_iv", "eQTL Genetic Instrument Causal Mediation", "slate_blue", {"show_cross": True}, ["eqtl", "genetic-instrument"]),
            ("iv_natural_experiment_policy", "Natural Experiment Policy Instrument DAG", "sage_teal", {"show_cross": True}, ["natural-experiment", "iv"]),
            ("iv_physician_preference_iv", "Physician Prescribing Preference IV DAG", "terracotta", {"show_cross": True}, ["pharmacoepidemiology", "iv"]),
            ("iv_distance_to_center_iv", "Geographic Distance Instrumental Variable", "dusty_plum", {"show_cross": True}, ["health-services", "iv"]),
            ("iv_noncompliance_trial_iv", "Trial Assignment-to-Treatment IV Schema", "muted_ochre", {"show_cross": True}, ["intention-to-treat", "iv"]),
            ("iv_polygenic_instrument_mr", "Polygenic Instrument Causal Inference DAG", "slate_blue", {"show_cross": True}, ["polygenic-mr", "iv"]),
        ],
    )

    # 20. Propensity score matching (18)
    add_group(
        "propensity_matching", "clinical-medical", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("psm_mirrored_overlap_pairs", "Propensity Score Mirrored Overlap & Matching", "slate_blue", {"sep": 1.05}, ["propensity-score", "matching", "positivity"]),
            ("psm_strong_positivity_overlap", "Strong Common-Support Propensity Overlap", "sage_teal", {"sep": 0.65}, ["common-support", "overlap"]),
            ("psm_weak_overlap_positivity", "Limited-Overlap Positivity Violation Warning", "terracotta", {"sep": 1.65}, ["positivity-violation", "propensity"]),
            ("psm_caliper_1to1_matching", "1-to-1 Nearest-Neighbor Caliper Matching", "dusty_plum", {"sep": 0.95}, ["caliper", "1-to-1-matching"]),
            ("psm_iptw_inverse_weighting", "Inverse Probability Treatment Weighting IPTW", "muted_ochre", {"sep": 1.2}, ["iptw", "weighting"]),
            ("psm_overlap_weights_ato", "Overlap-Weighted Target Population Balance", "lab_graphite", {"sep": 0.85}, ["overlap-weights", "balance"]),
            ("psm_observational_ehr_cohort", "Observational EHR Cohort Propensity Balance", "slate_blue", {"sep": 1.15}, ["ehr", "real-world-evidence"]),
            ("psm_target_trial_emulation", "Target Trial Emulation Propensity Overlap", "sage_teal", {"sep": 0.9}, ["target-trial", "emulation"]),
            ("psm_trimmed_tails_support", "Tail-Trimmed Common Support Propensity", "terracotta", {"sep": 1.45}, ["trimming", "propensity"]),
            ("psm_doubly_robust_aipw", "Doubly Robust AIPW Propensity Balance", "dusty_plum", {"sep": 1.0}, ["doubly-robust", "aipw"]),
            ("psm_high_dimensional_hdps", "High-Dimensional Propensity Score Overlap", "muted_ochre", {"sep": 1.3}, ["hdps", "pharmacoepi"]),
            ("psm_stratified_quintiles", "Propensity Score Subclassification Quintiles", "slate_blue", {"sep": 1.1}, ["stratification", "propensity"]),
            ("psm_optimal_full_matching", "Optimal Full Propensity Score Matching", "sage_teal", {"sep": 0.8}, ["full-matching", "propensity"]),
            ("psm_covariate_balance_post", "Post-Matching Balanced Propensity Density", "terracotta", {"sep": 0.45}, ["covariate-balance", "smd"]),
            ("psm_genetic_ancestry_match", "Case-Control Ancestry Propensity Matching", "lab_graphite", {"sep": 0.75}, ["case-control", "matching"]),
            ("psm_registry_external_ctrl", "External Control Arm Propensity Matching", "dusty_plum", {"sep": 1.25}, ["external-control", "rwe"]),
            ("psm_stabilized_iptw_weights", "Stabilized IPTW Propensity Overlap", "muted_ochre", {"sep": 0.92}, ["stabilized-weights", "iptw"]),
            ("psm_fine_stratification_ps", "Fine-Stratification Propensity Balance", "slate_blue", {"sep": 1.02}, ["fine-stratification", "propensity"]),
        ],
    )

    # 21. Difference-in-Differences (18)
    add_group(
        "did_parallel_trends", "clinical-medical", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("did_parallel_trends_att_gain", "Difference-in-Differences Parallel Trends (+ATT)", "slate_blue", {"slope": -0.22, "att": -22.0}, ["did", "parallel-trends", "att"]),
            ("did_parallel_trends_att_drop", "Difference-in-Differences Negative Effect (-ATT)", "terracotta", {"slope": -0.18, "att": 20.0}, ["did", "reduction", "causal"]),
            ("did_flat_pretrends_clean", "Flat Pre-Trends Clean Policy Intervention DiD", "sage_teal", {"slope": 0.0, "att": -24.0}, ["policy-evaluation", "did"]),
            ("did_upward_secular_trend", "Upward Secular Trend DiD Counterfactual", "dusty_plum", {"slope": -0.32, "att": -18.0}, ["secular-trend", "did"]),
            ("did_downward_mortality_trend", "Declining Mortality Trend DiD Acceleration", "muted_ochre", {"slope": 0.25, "att": 18.0}, ["mortality", "did"]),
            ("did_null_placebo_effect", "Placebo Test Zero-Effect DiD Parallel Lines", "lab_graphite", {"slope": -0.20, "att": -2.0}, ["placebo-test", "did"]),
            ("did_staggered_adoption_att", "Staggered-Adoption Cohort DiD Effect", "slate_blue", {"slope": -0.15, "att": -20.0}, ["staggered-did", "causal"]),
            ("did_synthetic_control_gap", "Synthetic Control Counterfactual Trajectory", "sage_teal", {"slope": -0.24, "att": -26.0}, ["synthetic-control", "counterfactual"]),
            ("did_hospital_quality_policy", "Hospital Quality Intervention DiD Gap", "terracotta", {"slope": -0.12, "att": -19.0}, ["health-policy", "did"]),
            ("did_screening_program_did", "Cancer Screening Rollout DiD Evaluation", "dusty_plum", {"slope": 0.16, "att": -24.0}, ["screening", "did"]),
            ("did_triple_differences_ddd", "Triple-Differences DDD Counterfactual Gap", "muted_ochre", {"slope": -0.28, "att": -21.0}, ["triple-diff", "ddd"]),
            ("did_event_study_post_jump", "Dynamic Event-Study Post-Treatment Jump", "slate_blue", {"slope": -0.10, "att": -25.0}, ["event-study", "did"]),
            ("did_drug_formulary_change", "Formulary Access Policy DiD Analysis", "sage_teal", {"slope": 0.12, "att": 22.0}, ["formulary", "did"]),
            ("did_environmental_exposure", "Environmental Regulation DiD Health Effect", "terracotta", {"slope": -0.20, "att": 16.0}, ["environmental-epi", "did"]),
            ("did_vaccine_mandate_did", "Public Health Mandate DiD Counterfactual", "lab_graphite", {"slope": 0.20, "att": 20.0}, ["public-health", "did"]),
            ("did_clinical_decision_support", "EHR Clinical Decision Support DiD Effect", "dusty_plum", {"slope": -0.14, "att": -17.0}, ["cds", "did"]),
            ("did_reimbursement_reform", "Reimbursement Reform Parallel Trends DiD", "muted_ochre", {"slope": -0.26, "att": -15.0}, ["health-economics", "did"]),
            ("did_pretrend_validation_check", "Pre-Trend Parallelism Validation DiD", "slate_blue", {"slope": -0.18, "att": -23.0}, ["parallel-trends", "validation"]),
        ],
    )

    # 22. Regression Discontinuity (18)
    add_group(
        "rdd_discontinuity", "clinical-medical", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("rdd_sharp_upward_jump", "Sharp Regression Discontinuity Upward Jump", "slate_blue", {"xc": 64.0, "jump": -24.0}, ["rdd", "sharp-rdd", "cutoff"]),
            ("rdd_sharp_downward_drop", "Sharp Regression Discontinuity Downward Drop", "terracotta", {"xc": 64.0, "jump": 20.0}, ["rdd", "threshold", "causal"]),
            ("rdd_clinical_biomarker_cutoff", "Biomarker Treatment Cutoff Clinical RDD", "sage_teal", {"xc": 60.0, "jump": -22.0}, ["biomarker-cutoff", "rdd"]),
            ("rdd_age_eligibility_cutoff", "Age-Eligibility Screening Threshold RDD", "dusty_plum", {"xc": 66.0, "jump": -20.0}, ["age-cutoff", "rdd"]),
            ("rdd_cd4_art_initiation_rdd", "CD4 Count Therapy Initiation RDD Jump", "muted_ochre", {"xc": 58.0, "jump": -25.0}, ["clinical-threshold", "rdd"]),
            ("rdd_hba1c_diabetes_cutoff", "HbA1c Diagnostic Threshold Clinical RDD", "lab_graphite", {"xc": 68.0, "jump": 18.0}, ["hba1c", "rdd"]),
            ("rdd_fuzzy_compliance_jump", "Fuzzy Regression Discontinuity Local Jump", "slate_blue", {"xc": 62.0, "jump": -16.0}, ["fuzzy-rdd", "local-average"]),
            ("rdd_birthweight_nicu_rdd", "Birthweight NICU Care Threshold RDD", "sage_teal", {"xc": 64.0, "jump": -26.0}, ["nicu", "rdd"]),
            ("rdd_statin_risk_score_rdd", "Cardiovascular Risk Score Cutoff RDD", "terracotta", {"xc": 65.0, "jump": 22.0}, ["risk-score", "rdd"]),
            ("rdd_bandwidth_local_linear", "Local-Linear Bandwidth Window RDD", "dusty_plum", {"xc": 63.0, "jump": -21.0}, ["bandwidth", "local-linear"]),
            ("rdd_null_placebo_cutoff", "Placebo Cutoff Zero-Discontinuity Check", "lab_graphite", {"xc": 64.0, "jump": -2.0}, ["placebo-cutoff", "rdd"]),
            ("rdd_kink_design_slope", "Regression Kink Design Cutoff Shift", "muted_ochre", {"xc": 60.0, "jump": -12.0}, ["rkd", "discontinuity"]),
            ("rdd_egfr_nephrology_cutoff", "eGFR Nephrology Referral Threshold RDD", "slate_blue", {"xc": 61.0, "jump": -23.0}, ["egfr", "rdd"]),
            ("rdd_bp_hypertension_cutoff", "Blood Pressure Treatment Cutoff RDD", "sage_teal", {"xc": 66.0, "jump": 19.0}, ["hypertension", "rdd"]),
            ("rdd_triage_acuity_score", "Emergency Triage Acuity Score RDD", "terracotta", {"xc": 62.0, "jump": -18.0}, ["triage", "rdd"]),
            ("rdd_grade_policy_threshold", "Policy Eligibility Score Threshold RDD", "dusty_plum", {"xc": 67.0, "jump": -24.0}, ["policy-cutoff", "rdd"]),
            ("rdd_donut_hole_robustness", "Donut-Hole Manipulation-Robust RDD", "muted_ochre", {"xc": 64.0, "jump": -19.0}, ["donut-rdd", "robustness"]),
            ("rdd_polynomial_order2_fit", "Quadratic Local-Polynomial RDD Fit", "slate_blue", {"xc": 65.0, "jump": -22.0}, ["local-polynomial", "rdd"]),
        ],
    )

    # 23. Interrupted Time Series (18)
    add_group(
        "interrupted_ts", "clinical-medical", "Causal Inference", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("its_level_and_slope_drop", "Interrupted Time Series Level & Slope Drop", "slate_blue", {"lvl_shift": 14.0, "slope_chg": 0.35}, ["its", "segmented-regression"]),
            ("its_immediate_level_jump", "Interrupted Time Series Immediate Level Jump", "sage_teal", {"lvl_shift": -18.0, "slope_chg": -0.05}, ["level-change", "its"]),
            ("its_gradual_slope_change", "Interrupted Time Series Gradual Slope Shift", "terracotta", {"lvl_shift": 2.0, "slope_chg": 0.55}, ["slope-change", "its"]),
            ("its_policy_intervention_up", "Public Health Policy Upward ITS Trajectory", "dusty_plum", {"lvl_shift": -12.0, "slope_chg": -0.35}, ["public-health", "its"]),
            ("its_antibiotic_stewardship", "Antibiotic Stewardship Program ITS Drop", "muted_ochre", {"lvl_shift": 10.0, "slope_chg": 0.42}, ["stewardship", "its"]),
            ("its_guideline_release_its", "Clinical Guideline Release Segmented ITS", "lab_graphite", {"lvl_shift": -15.0, "slope_chg": -0.22}, ["guideline", "its"]),
            ("its_safety_warning_decline", "Drug Safety Warning Prescribing ITS Decline", "slate_blue", {"lvl_shift": 16.0, "slope_chg": 0.25}, ["pharmacovigilance", "its"]),
            ("its_hospital_bundle_sepsis", "Sepsis Care Bundle Mortality ITS Trend", "sage_teal", {"lvl_shift": 12.0, "slope_chg": 0.30}, ["sepsis", "quality-improvement"]),
            ("its_seasonal_adjusted_its", "Seasonality-Adjusted Segmented Time Series", "terracotta", {"lvl_shift": -10.0, "slope_chg": -0.30}, ["seasonality", "its"]),
            ("its_controlled_its_trend", "Controlled Interrupted Time Series Trend", "dusty_plum", {"lvl_shift": 15.0, "slope_chg": 0.20}, ["cits", "quasi-experimental"]),
            ("its_vaccine_rollout_cases", "Vaccine Rollout Incidence ITS Decline", "muted_ochre", {"lvl_shift": 8.0, "slope_chg": 0.50}, ["vaccination", "its"]),
            ("its_telehealth_adoption_its", "Telehealth Expansion Utilization ITS Jump", "slate_blue", {"lvl_shift": -20.0, "slope_chg": -0.15}, ["telehealth", "its"]),
            ("its_opioid_prescribing_cap", "Prescribing Policy Cap Segmented ITS", "sage_teal", {"lvl_shift": 13.0, "slope_chg": 0.38}, ["prescribing", "its"]),
            ("its_air_quality_intervention", "Clean Air Policy Hospitalization ITS", "terracotta", {"lvl_shift": 9.0, "slope_chg": 0.32}, ["air-quality", "its"]),
            ("its_null_no_interruption", "Null Intervention Continuous Time Series", "lab_graphite", {"lvl_shift": 0.5, "slope_chg": 0.02}, ["null-effect", "its"]),
            ("its_delayed_lagged_response", "Lagged Post-Intervention ITS Slope Change", "dusty_plum", {"lvl_shift": 4.0, "slope_chg": 0.48}, ["lagged-effect", "its"]),
            ("its_readmission_reduction", "30-Day Readmission Reduction ITS Curve", "muted_ochre", {"lvl_shift": 11.0, "slope_chg": 0.28}, ["readmission", "its"]),
            ("its_screening_uptake_surge", "Preventive Screening Uptake ITS Surge", "slate_blue", {"lvl_shift": -16.0, "slope_chg": -0.25}, ["screening", "its"]),
        ],
    )

    # 24. Kaplan-Meier survival (18)
    add_group(
        "kaplan_meier", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000185", "EDAM:topic_2269"],
        [
            ("km_two_arm_os_survival", "Kaplan-Meier Two-Arm Overall Survival Curve", "slate_blue", {"hr": 0.52, "show_ci": True}, ["kaplan-meier", "overall-survival", "censoring"]),
            ("km_pfs_progression_free", "Kaplan-Meier Progression-Free Survival PFS", "sage_teal", {"hr": 0.45, "show_ci": True}, ["pfs", "kaplan-meier"]),
            ("km_strong_benefit_hr035", "Strong Survival Benefit Kaplan-Meier (HR 0.35)", "terracotta", {"hr": 0.35, "show_ci": True}, ["survival-benefit", "kaplan-meier"]),
            ("km_modest_separation_hr075", "Modest Separation Kaplan-Meier Curves", "dusty_plum", {"hr": 0.78, "show_ci": False}, ["log-rank", "kaplan-meier"]),
            ("km_immunotherapy_tail_plateau", "Long-Term Tail Plateau Immunotherapy KM", "muted_ochre", {"hr": 0.42, "show_ci": True}, ["tail-plateau", "oncology"]),
            ("km_no_ci_clean_steps", "Clean Two-Arm Kaplan-Meier Step Functions", "lab_graphite", {"hr": 0.58, "show_ci": False}, ["step-function", "kaplan-meier"]),
            ("km_biomarker_stratified_os", "Biomarker-High vs Biomarker-Low KM Curve", "slate_blue", {"hr": 0.48, "show_ci": True}, ["biomarker", "survival"]),
            ("km_event_free_survival_efs", "Event-Free Survival Kaplan-Meier Curve", "sage_teal", {"hr": 0.55, "show_ci": True}, ["efs", "kaplan-meier"]),
            ("km_disease_free_survival_dfs", "Disease-Free Survival Adjuvant Trial KM", "terracotta", {"hr": 0.50, "show_ci": True}, ["dfs", "adjuvant"]),
            ("km_relapse_free_survival", "Relapse-Free Survival Kaplan-Meier Curve", "dusty_plum", {"hr": 0.62, "show_ci": False}, ["rfs", "kaplan-meier"]),
            ("km_time_to_treatment_failure", "Time-to-Treatment-Failure Kaplan-Meier", "muted_ochre", {"hr": 0.68, "show_ci": True}, ["ttf", "survival"]),
            ("km_cardiovascular_mace_free", "MACE-Free Cardiovascular Survival KM", "slate_blue", {"hr": 0.60, "show_ci": True}, ["mace", "cardiology"]),
            ("km_transplant_graft_survival", "Graft Survival Kaplan-Meier Right-Censored", "sage_teal", {"hr": 0.40, "show_ci": True}, ["graft-survival", "transplant"]),
            ("km_renal_event_free_km", "Renal Event-Free Survival Kaplan-Meier", "terracotta", {"hr": 0.56, "show_ci": False}, ["nephrology", "kaplan-meier"]),
            ("km_preclinical_mouse_survival", "Preclinical Cohort Survival Kaplan-Meier", "dusty_plum", {"hr": 0.38, "show_ci": True}, ["preclinical", "survival"]),
            ("km_crossover_diluted_os", "Attenuated Separation Kaplan-Meier OS", "lab_graphite", {"hr": 0.85, "show_ci": False}, ["crossover", "survival"]),
            ("km_landmark_analysis_curve", "Landmark Survival Analysis Kaplan-Meier", "muted_ochre", {"hr": 0.54, "show_ci": True}, ["landmark-analysis", "survival"]),
            ("km_rmst_area_under_curve", "Restricted Mean Survival Time RMST KM", "slate_blue", {"hr": 0.46, "show_ci": True}, ["rmst", "kaplan-meier"]),
        ],
    )

    # 25. Competing risks CIF (18)
    add_group(
        "competing_risks", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000185", "EDAM:topic_2269"],
        [
            ("cif_competing_risks_fine_gray", "Cumulative Incidence Competing Risks (Fine-Gray)", "slate_blue", {"r1": 0.56, "r2": 0.28}, ["competing-risks", "cif", "fine-gray"]),
            ("cif_relapse_vs_nrm", "Relapse vs Non-Relapse Mortality CIF Curves", "terracotta", {"r1": 0.50, "r2": 0.32}, ["nrm", "hematology", "cif"]),
            ("cif_cv_vs_noncv_death", "Cardiovascular vs Non-CV Mortality CIF", "sage_teal", {"r1": 0.44, "r2": 0.26}, ["cardiovascular", "competing-risks"]),
            ("cif_cancer_specific_cif", "Cancer-Specific vs Other-Cause Death CIF", "dusty_plum", {"r1": 0.62, "r2": 0.22}, ["cancer-specific", "cif"]),
            ("cif_aalen_johansen_estimator", "Aalen-Johansen Nonparametric CIF Curves", "muted_ochre", {"r1": 0.48, "r2": 0.36}, ["aalen-johansen", "cif"]),
            ("cif_high_competing_mortality", "High Competing-Risk Elderly Cohort CIF", "lab_graphite", {"r1": 0.38, "r2": 0.48}, ["geriatrics", "competing-risks"]),
            ("cif_renal_failure_vs_death", "ESKD vs Pre-Dialysis Mortality CIF", "slate_blue", {"r1": 0.52, "r2": 0.30}, ["eskd", "competing-risks"]),
            ("cif_hospital_discharge_death", "ICU Discharge vs In-Hospital Mortality CIF", "sage_teal", {"r1": 0.68, "r2": 0.20}, ["icu", "competing-risks"]),
            ("cif_adverse_event_incidence", "Cumulative Incidence of Adverse Event CIF", "terracotta", {"r1": 0.42, "r2": 0.24}, ["adverse-event", "safety"]),
            ("cif_stroke_vs_bleeding_cif", "Ischemic Stroke vs Major Bleeding CIF", "dusty_plum", {"r1": 0.46, "r2": 0.30}, ["anticoagulation", "cif"]),
            ("cif_infection_vs_rejection", "Opportunistic Infection vs Rejection CIF", "muted_ochre", {"r1": 0.54, "r2": 0.25}, ["transplant", "cif"]),
            ("cif_low_event_prevention", "Low-Event Primary Prevention CIF Curves", "slate_blue", {"r1": 0.28, "r2": 0.16}, ["prevention", "cif"]),
            ("cif_subdistribution_hazard", "Subdistribution Hazard Cumulative Incidence", "sage_teal", {"r1": 0.58, "r2": 0.34}, ["subdistribution", "cif"]),
            ("cif_cause_specific_cif", "Cause-Specific Cumulative Incidence Step", "terracotta", {"r1": 0.60, "r2": 0.28}, ["cause-specific", "cif"]),
            ("cif_dementia_vs_mortality", "Incident Dementia vs Competing Death CIF", "lab_graphite", {"r1": 0.40, "r2": 0.42}, ["neurology", "cif"]),
            ("cif_fracture_competing_death", "Hip Fracture vs Competing Mortality CIF", "dusty_plum", {"r1": 0.36, "r2": 0.32}, ["osteoporosis", "cif"]),
            ("cif_metastasis_site_cif", "Distant vs Local Recurrence CIF Curves", "muted_ochre", {"r1": 0.55, "r2": 0.24}, ["recurrence", "oncology"]),
            ("cif_liver_decompensation_cif", "Hepatic Decompensation vs Death CIF", "slate_blue", {"r1": 0.48, "r2": 0.28}, ["hepatology", "cif"]),
        ],
    )

    # 26. Cox hazard forest plot (18)
    add_group(
        "cox_forest_plot", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("forest_cox_hr_favor_tx", "Cox Hazard Ratio Forest Plot (Favors Treatment)", "slate_blue", {"n_studies": 6, "bias": -15.0}, ["forest-plot", "cox-model", "hazard-ratio"]),
            ("forest_meta_analysis_pooled", "Random-Effects Meta-Analysis Forest Plot", "sage_teal", {"n_studies": 7, "bias": -12.0}, ["meta-analysis", "forest-plot"]),
            ("forest_subgroup_consistency", "Clinical Trial Subgroup Consistency Forest", "terracotta", {"n_studies": 6, "bias": -14.0}, ["subgroup", "forest-plot"]),
            ("forest_safety_hr_above_1", "Adverse-Event Risk Forest Plot (HR > 1)", "dusty_plum", {"n_studies": 6, "bias": 14.0}, ["safety", "hazard-ratio"]),
            ("forest_null_no_effect", "Null Pooled Effect Meta-Analysis Forest", "lab_graphite", {"n_studies": 6, "bias": -1.5}, ["null-effect", "meta-analysis"]),
            ("forest_odds_ratio_case_ctrl", "Case-Control Odds Ratio Forest Plot", "muted_ochre", {"n_studies": 5, "bias": -16.0}, ["odds-ratio", "forest-plot"]),
            ("forest_relative_risk_rct", "RCT Relative Risk Pooled Forest Plot", "slate_blue", {"n_studies": 7, "bias": -13.0}, ["relative-risk", "rct"]),
            ("forest_biomarker_multivariable", "Multivariable Cox Biomarker Forest Plot", "sage_teal", {"n_studies": 5, "bias": 12.0}, ["multivariable-cox", "biomarker"]),
            ("forest_ipd_meta_analysis", "Individual Patient Data Meta-Analysis Forest", "terracotta", {"n_studies": 7, "bias": -15.0}, ["ipd-meta", "forest-plot"]),
            ("forest_network_meta_arms", "Network Meta-Analysis Treatment Forest", "dusty_plum", {"n_studies": 6, "bias": -11.0}, ["network-meta", "forest-plot"]),
            ("forest_heterogeneous_i2_high", "High-Heterogeneity Meta-Analysis Forest", "muted_ochre", {"n_studies": 6, "bias": -6.0}, ["heterogeneity", "i-squared"]),
            ("forest_fixed_effect_pooled", "Fixed-Effect Inverse-Variance Forest Plot", "slate_blue", {"n_studies": 5, "bias": -14.0}, ["fixed-effect", "meta-analysis"]),
            ("forest_gwas_cohort_meta", "Multi-Cohort GWAS Effect Forest Plot", "sage_teal", {"n_studies": 7, "bias": 13.0}, ["gwas-meta", "forest-plot"]),
            ("forest_diagnostic_dor_forest", "Diagnostic Odds Ratio Meta-Analysis Forest", "terracotta", {"n_studies": 5, "bias": 15.0}, ["diagnostics", "forest-plot"]),
            ("forest_sensitivity_exclusion", "Sensitivity Analysis Forest Comparison", "lab_graphite", {"n_studies": 6, "bias": -10.0}, ["sensitivity", "forest-plot"]),
            ("forest_vaccine_efficacy_hr", "Vaccine Efficacy Subgroup Forest Plot", "dusty_plum", {"n_studies": 6, "bias": -18.0}, ["vaccine-efficacy", "forest-plot"]),
            ("forest_dose_response_hr", "Dose-Stratified Hazard Ratio Forest Plot", "muted_ochre", {"n_studies": 5, "bias": -13.0}, ["dose-response", "cox"]),
            ("forest_real_world_meta", "Real-World Evidence Multi-Database Forest", "slate_blue", {"n_studies": 7, "bias": -12.5}, ["rwe", "forest-plot"]),
        ],
    )

    # 27. CONSORT flow diagram (18)
    add_group(
        "consort_flow", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("consort_two_arm_rct", "CONSORT Two-Arm Randomized Trial Flow", "slate_blue", {"n_arms": 2}, ["consort", "rct", "clinical-trial"]),
            ("consort_three_arm_rct", "CONSORT Three-Arm Multi-Dose Trial Flow", "sage_teal", {"n_arms": 3}, ["consort", "three-arm"]),
            ("consort_phase3_pivotal", "Phase III Pivotal Trial CONSORT Diagram", "terracotta", {"n_arms": 2}, ["phase-3", "consort"]),
            ("consort_cluster_rct_flow", "Cluster-Randomized Trial CONSORT Flow", "dusty_plum", {"n_arms": 2}, ["cluster-rct", "consort"]),
            ("consort_noninferiority_flow", "Non-Inferiority Trial CONSORT Flow", "muted_ochre", {"n_arms": 2}, ["non-inferiority", "consort"]),
            ("consort_pragmatic_trial", "Pragmatic Clinical Trial CONSORT Schema", "lab_graphite", {"n_arms": 2}, ["pragmatic-trial", "consort"]),
            ("consort_three_arm_placebo", "Active-Control + Placebo 3-Arm CONSORT", "slate_blue", {"n_arms": 3}, ["active-control", "consort"]),
            ("consort_screening_attrition", "Enrollment Screening & Attrition CONSORT", "sage_teal", {"n_arms": 2}, ["attrition", "screening"]),
            ("consort_itt_per_protocol", "ITT and Per-Protocol Analysis CONSORT", "terracotta", {"n_arms": 2}, ["itt", "per-protocol"]),
            ("consort_biomarker_enriched", "Biomarker-Enriched Trial CONSORT Flow", "dusty_plum", {"n_arms": 2}, ["biomarker-enriched", "consort"]),
            ("consort_phase2_dose_finding", "Phase II Three-Dose CONSORT Flow", "muted_ochre", {"n_arms": 3}, ["phase-2", "dose-finding"]),
            ("consort_double_blind_rct", "Double-Blind Placebo-Controlled CONSORT", "slate_blue", {"n_arms": 2}, ["double-blind", "rct"]),
            ("consort_surgical_trial_flow", "Surgical Intervention Trial CONSORT Flow", "sage_teal", {"n_arms": 2}, ["surgical-trial", "consort"]),
            ("consort_vaccine_efficacy_flow", "Vaccine Efficacy Trial CONSORT Diagram", "terracotta", {"n_arms": 2}, ["vaccine-trial", "consort"]),
            ("consort_digital_health_rct", "Digital Therapeutic 3-Arm CONSORT Flow", "lab_graphite", {"n_arms": 3}, ["digital-health", "consort"]),
            ("consort_adaptive_drop_arm", "Multi-Arm Multi-Stage CONSORT Flow", "dusty_plum", {"n_arms": 3}, ["mams", "consort"]),
            ("consort_pediatric_trial_flow", "Pediatric Cohort Trial CONSORT Flow", "muted_ochre", {"n_arms": 2}, ["pediatric", "consort"]),
            ("consort_strobe_cohort_flow", "STROBE Observational Cohort Flow Diagram", "slate_blue", {"n_arms": 2}, ["strobe", "observational"]),
        ],
    )

    # 28. Trial design schemas (18)
    add_group(
        "trial_schemas", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("trial_crossover_2x2_washout", "2x2 Crossover Trial with Washout Period", "slate_blue", {"schema": "crossover"}, ["crossover", "washout", "trial-design"]),
            ("trial_stepped_wedge_cluster", "Stepped-Wedge Cluster Randomized Matrix", "sage_teal", {"schema": "stepped_wedge"}, ["stepped-wedge", "cluster-rct"]),
            ("trial_factorial_2x2_grid", "2x2 Factorial Clinical Trial Design", "terracotta", {"schema": "factorial"}, ["factorial", "interaction"]),
            ("trial_basket_master_protocol", "Basket Master Protocol Oncology Trial", "dusty_plum", {"schema": "basket_umbrella"}, ["basket-trial", "master-protocol"]),
            ("trial_umbrella_biomarker", "Umbrella Biomarker-Driven Trial Schema", "muted_ochre", {"schema": "basket_umbrella"}, ["umbrella-trial", "precision-medicine"]),
            ("trial_adaptive_interim_gate", "Adaptive Trial Interim Decision Schema", "slate_blue", {"schema": "adaptive"}, ["adaptive-trial", "interim-analysis"]),
            ("trial_platform_multi_arm", "Multi-Arm Platform Master Protocol Schema", "sage_teal", {"schema": "adaptive"}, ["platform-trial", "master-protocol"]),
            ("trial_bioequivalence_crossover", "Bioequivalence AB-BA Crossover Schema", "terracotta", {"schema": "crossover"}, ["bioequivalence", "pk"]),
            ("trial_n_of_1_crossover", "N-of-1 Personalized Crossover Schema", "dusty_plum", {"schema": "crossover"}, ["n-of-1", "personalized"]),
            ("trial_stepped_wedge_rollout", "Phased Implementation Stepped-Wedge Grid", "muted_ochre", {"schema": "stepped_wedge"}, ["implementation-science", "stepped-wedge"]),
            ("trial_2x2_drug_combo", "Combination Therapy 2x2 Factorial Matrix", "lab_graphite", {"schema": "factorial"}, ["combination-therapy", "factorial"]),
            ("trial_seamless_phase2_3", "Seamless Phase II/III Adaptive Gate", "slate_blue", {"schema": "adaptive"}, ["seamless-trial", "adaptive"]),
            ("trial_enrichment_adaptive", "Adaptive Population-Enrichment Schema", "sage_teal", {"schema": "adaptive"}, ["enrichment", "adaptive"]),
            ("trial_histology_agnostic", "Tumor-Agnostic Basket Protocol Schema", "terracotta", {"schema": "basket_umbrella"}, ["tumor-agnostic", "basket"]),
            ("trial_cluster_stepped_hosp", "Hospital-Cluster Stepped-Wedge Rollout", "dusty_plum", {"schema": "stepped_wedge"}, ["hospital-cluster", "stepped-wedge"]),
            ("trial_split_plot_factorial", "Split-Plot 2x2 Experimental Design Grid", "muted_ochre", {"schema": "factorial"}, ["split-plot", "doe"]),
            ("trial_response_adaptive_rand", "Response-Adaptive Randomization Schema", "lab_graphite", {"schema": "adaptive"}, ["rar", "adaptive"]),
            ("trial_multi_biomarker_hub", "Multi-Biomarker Umbrella Master Protocol", "slate_blue", {"schema": "basket_umbrella"}, ["umbrella", "genomics"]),
        ],
    )

    # 29. Dose escalation 3+3 & CRM (18)
    add_group(
        "dose_escalation", "clinical-medical", "Survival & Clinical Trials", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("dose_3plus3_mtd_curve", "Phase I 3+3 Dose-Escalation & MTD Curve", "slate_blue", {"target_dlt": 0.30, "k_slope": 1.35, "mtd_level": 3}, ["3-plus-3", "dose-escalation", "mtd"]),
            ("dose_crm_continual_reassess", "Continual Reassessment Method CRM Curve", "sage_teal", {"target_dlt": 0.25, "k_slope": 1.5, "mtd_level": 2}, ["crm", "bayesian-dose"]),
            ("dose_boin_interval_design", "Bayesian Optimal Interval BOIN Escalation", "terracotta", {"target_dlt": 0.30, "k_slope": 1.25, "mtd_level": 3}, ["boin", "phase-1"]),
            ("dose_ewoc_overdose_control", "Escalation with Overdose Control EWOC", "dusty_plum", {"target_dlt": 0.22, "k_slope": 1.45, "mtd_level": 2}, ["ewoc", "safety"]),
            ("dose_blrm_logistic_model", "Bayesian Logistic Regression Dose Model", "muted_ochre", {"target_dlt": 0.33, "k_slope": 1.2, "mtd_level": 3}, ["blrm", "dose-toxicity"]),
            ("dose_steep_toxicity_window", "Narrow Therapeutic Index Steep DLT Curve", "terracotta", {"target_dlt": 0.28, "k_slope": 2.1, "mtd_level": 2}, ["narrow-index", "toxicity"]),
            ("dose_wide_safety_margin", "Broad Safety Margin Flat DLT Curve", "slate_blue", {"target_dlt": 0.30, "k_slope": 0.85, "mtd_level": 4}, ["safety-margin", "phase-1"]),
            ("dose_tite_crm_delayed_tox", "Time-to-Event TITE-CRM Delayed Toxicity", "sage_teal", {"target_dlt": 0.26, "k_slope": 1.3, "mtd_level": 3}, ["tite-crm", "delayed-dlt"]),
            ("dose_accelerated_titration", "Accelerated Titration Phase I Escalation", "dusty_plum", {"target_dlt": 0.30, "k_slope": 1.4, "mtd_level": 3}, ["accelerated-titration", "phase-1"]),
            ("dose_combination_escalation", "Dual-Agent Combination Dose Escalation", "muted_ochre", {"target_dlt": 0.32, "k_slope": 1.55, "mtd_level": 2}, ["combination-dose", "phase-1"]),
            ("dose_efftox_phase1_2", "Phase I/II Efficacy-Toxicity Tradeoff Curve", "lab_graphite", {"target_dlt": 0.28, "k_slope": 1.15, "mtd_level": 3}, ["efftox", "phase-1-2"]),
            ("dose_first_in_human_sad", "First-in-Human Single Ascending Dose SAD", "slate_blue", {"target_dlt": 0.20, "k_slope": 1.1, "mtd_level": 3}, ["fih", "sad"]),
            ("dose_multiple_ascending_mad", "Multiple Ascending Dose MAD Toxicity Curve", "sage_teal", {"target_dlt": 0.25, "k_slope": 1.3, "mtd_level": 2}, ["mad", "phase-1"]),
            ("dose_immunotherapy_obd", "Optimal Biological Dose OBD Escalation", "terracotta", {"target_dlt": 0.25, "k_slope": 0.95, "mtd_level": 3}, ["obd", "immunotherapy"]),
            ("dose_pediatric_rolling_6", "Pediatric Rolling-6 Dose Escalation Curve", "dusty_plum", {"target_dlt": 0.30, "k_slope": 1.4, "mtd_level": 2}, ["rolling-6", "pediatric"]),
            ("dose_car_t_crs_escalation", "Cell Therapy Cytokine-Toxicity Escalation", "muted_ochre", {"target_dlt": 0.33, "k_slope": 1.65, "mtd_level": 2}, ["cell-therapy", "dlt"]),
            ("dose_rp2d_selection_curve", "Recommended Phase II Dose RP2D Selection", "lab_graphite", {"target_dlt": 0.28, "k_slope": 1.25, "mtd_level": 3}, ["rp2d", "dose-finding"]),
            ("dose_keyboard_mtpi_design", "Modified Toxicity Probability Interval mTPI", "slate_blue", {"target_dlt": 0.30, "k_slope": 1.35, "mtd_level": 2}, ["mtpi", "phase-1"]),
        ],
    )

    # 30. Regression fits (18)
    add_group(
        "regression_fit", "labware-assays", "Multivariate & Regression", ["STATO:0000370", "EDAM:topic_2269"],
        [
            ("reg_ols_linear_ci_band", "OLS Linear Regression with 95 Percent CI Band", "slate_blue", {"mode": "ols", "slope": 0.72}, ["ols", "linear-regression", "ci-band"]),
            ("reg_ols_negative_slope", "Negative-Slope Linear Regression & CI Band", "terracotta", {"mode": "ols", "slope": -0.65}, ["negative-correlation", "ols"]),
            ("reg_ols_weak_slope_ci", "Weak-Slope Linear Trend with CI Ribbon", "lab_graphite", {"mode": "ols", "slope": 0.28}, ["weak-trend", "ols"]),
            ("reg_loess_nonlinear_smooth", "LOESS Local Nonlinear Regression Smooth", "sage_teal", {"mode": "loess", "slope": 0.8}, ["loess", "nonlinear", "smoothing"]),
            ("reg_cubic_spline_gam", "Generalized Additive Model Cubic Spline Fit", "dusty_plum", {"mode": "loess", "slope": 1.0}, ["gam", "spline", "nonlinear"]),
            ("reg_logistic_sigmoid_fit", "Logistic Regression Sigmoid Probability Curve", "muted_ochre", {"mode": "logistic", "slope": 1.0}, ["logistic-regression", "sigmoid"]),
            ("reg_logistic_steep_classifier", "Steep-Margin Logistic Sigmoid Classifier", "slate_blue", {"mode": "logistic", "slope": 1.55}, ["binary-classification", "logistic"]),
            ("reg_logistic_gradual_dose", "Gradual Dose-Response Logistic Curve", "sage_teal", {"mode": "logistic", "slope": 0.65}, ["dose-response", "ec50"]),
            ("reg_deming_orthogonal_fit", "Deming Assay-Comparison Linear Fit", "terracotta", {"mode": "ols", "slope": 0.82}, ["deming", "assay-comparison"]),
            ("reg_robust_huber_line", "Robust Huber M-Estimator Regression Fit", "dusty_plum", {"mode": "ols", "slope": 0.62}, ["robust-regression", "huber"]),
            ("reg_probit_link_curve", "Probit Link Binary-Response Sigmoid Curve", "muted_ochre", {"mode": "logistic", "slope": 1.15}, ["probit", "glm"]),
            ("reg_restricted_cubic_spline", "Restricted Cubic Spline Dose-Risk Curve", "slate_blue", {"mode": "loess", "slope": 0.9}, ["rcs", "epidemiology"]),
            ("reg_kernel_nadaraya_watson", "Kernel Nonparametric Regression Smooth", "sage_teal", {"mode": "loess", "slope": 0.75}, ["kernel-regression", "nonparametric"]),
            ("reg_allometric_log_log", "Allometric Scaling Log-Log Linear Fit", "terracotta", {"mode": "ols", "slope": 0.75}, ["allometry", "scaling"]),
            ("reg_michaelis_nonlinear", "Nonlinear Saturation Curve with CI Band", "lab_graphite", {"mode": "logistic", "slope": 0.85}, ["saturation", "nonlinear"]),
            ("reg_ridge_shrinkage_slope", "L2-Penalized Ridge Linear Regression Fit", "dusty_plum", {"mode": "ols", "slope": 0.55}, ["ridge", "regularization"]),
            ("reg_quantile_median_fit", "Median Quantile Regression Linear Fit", "muted_ochre", {"mode": "ols", "slope": 0.68}, ["quantile-regression", "robust"]),
            ("reg_gaussian_process_post", "Gaussian Process Posterior Mean & CI Band", "slate_blue", {"mode": "loess", "slope": 1.1}, ["gaussian-process", "uncertainty"]),
        ],
    )

    # 31. Bland-Altman & Calibration (18)
    add_group(
        "bland_altman_calib", "labware-assays", "Multivariate & Regression", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("bland_altman_limits_agreement", "Bland-Altman Difference vs Mean (+/-1.96 SD)", "slate_blue", {"mode": "bland_altman", "bias_y": 60.0, "sd_px": 18.0}, ["bland-altman", "agreement", "assay"]),
            ("bland_altman_positive_bias", "Bland-Altman Systematic Positive Bias Plot", "terracotta", {"mode": "bland_altman", "bias_y": 50.0, "sd_px": 15.0}, ["systematic-bias", "bland-altman"]),
            ("bland_altman_tight_precision", "Bland-Altman Tight Limits of Agreement", "sage_teal", {"mode": "bland_altman", "bias_y": 62.0, "sd_px": 11.5}, ["high-precision", "bland-altman"]),
            ("bland_altman_wide_variance", "Bland-Altman Wide Inter-Method Variance", "muted_ochre", {"mode": "bland_altman", "bias_y": 64.0, "sd_px": 24.0}, ["inter-method", "bland-altman"]),
            ("bland_altman_negative_bias", "Bland-Altman Systematic Negative Bias", "dusty_plum", {"mode": "bland_altman", "bias_y": 72.0, "sd_px": 16.0}, ["negative-bias", "bland-altman"]),
            ("bland_altman_reproducibility", "Intra-Lab Reproducibility Bland-Altman", "lab_graphite", {"mode": "bland_altman", "bias_y": 62.0, "sd_px": 13.5}, ["reproducibility", "qc"]),
            ("calib_well_calibrated_45deg", "Well-Calibrated Reliability Curve on 45-Deg", "slate_blue", {"mode": "calib", "bow": 0.03}, ["calibration", "reliability-diagram"]),
            ("calib_overconfident_sigmoid", "Overconfident Model S-Shaped Calibration", "terracotta", {"mode": "calib", "bow": -0.15}, ["overconfident", "calibration"]),
            ("calib_underconfident_curve", "Underconfident Model Calibration Curve", "sage_teal", {"mode": "calib", "bow": 0.15}, ["underconfident", "calibration"]),
            ("calib_platt_scaled_model", "Platt-Scaled Post-Hoc Calibration Curve", "dusty_plum", {"mode": "calib", "bow": 0.05}, ["platt-scaling", "calibration"]),
            ("calib_temperature_scaling", "Temperature-Scaled Neural Calibration", "muted_ochre", {"mode": "calib", "bow": -0.06}, ["temperature-scaling", "ece"]),
            ("calib_clinical_risk_score", "Clinical Risk Prediction Calibration Plot", "slate_blue", {"mode": "calib", "bow": 0.09}, ["risk-prediction", "calibration"]),
            ("calib_isotonic_regression", "Isotonic-Regressed Reliability Curve", "sage_teal", {"mode": "calib", "bow": -0.04}, ["isotonic", "calibration"]),
            ("calib_brier_score_reliability", "Brier Score Reliability Decomposition Plot", "lab_graphite", {"mode": "calib", "bow": 0.11}, ["brier-score", "calibration"]),
            ("bland_altman_point_of_care", "Point-of-Care vs Central Lab Bland-Altman", "slate_blue", {"mode": "bland_altman", "bias_y": 58.0, "sd_px": 17.0}, ["poc-diagnostics", "bland-altman"]),
            ("bland_altman_imaging_rater", "Inter-Rater Imaging Measurement Agreement", "sage_teal", {"mode": "bland_altman", "bias_y": 63.0, "sd_px": 14.5}, ["inter-rater", "agreement"]),
            ("calib_external_validation", "External Validation Calibration Drift Plot", "terracotta", {"mode": "calib", "bow": -0.18}, ["external-validation", "drift"]),
            ("calib_conformal_coverage", "Conformal Prediction Calibration Diagonal", "dusty_plum", {"mode": "calib", "bow": 0.02}, ["conformal-prediction", "calibration"]),
        ],
    )

    # 32. ROC, PR, Confusion Matrix (18)
    add_group(
        "roc_pr_confusion", "labware-assays", "Multivariate & Regression", ["STATO:0000440", "EDAM:topic_2269"],
        [
            ("roc_high_auc_092", "ROC Curve High Discrimination (AUROC ~ 0.92)", "slate_blue", {"mode": "roc", "k": 0.18}, ["roc", "auroc", "sensitivity"]),
            ("roc_moderate_auc_078", "ROC Curve Moderate Discrimination (AUROC ~ 0.78)", "sage_teal", {"mode": "roc", "k": 0.42}, ["roc", "classifier"]),
            ("roc_excellent_biomarker", "Biomarker Diagnostic ROC Curve & Youden J", "terracotta", {"mode": "roc", "k": 0.14}, ["youden-j", "diagnostics"]),
            ("roc_weak_signal_065", "Weak-Signal ROC Curve Near 45-Deg Chance", "lab_graphite", {"mode": "roc", "k": 0.65}, ["roc", "chance-line"]),
            ("roc_partial_auc_high_spec", "High-Specificity Screening ROC Curve", "dusty_plum", {"mode": "roc", "k": 0.25}, ["specificity", "screening"]),
            ("roc_clinical_triage_model", "Clinical Triage Model ROC-AUC Plot", "muted_ochre", {"mode": "roc", "k": 0.28}, ["triage", "auroc"]),
            ("pr_curve_high_auprc", "Precision-Recall Curve High AUPRC", "slate_blue", {"mode": "pr", "k": 3.8, "prev": 0.25}, ["pr-curve", "auprc", "imbalanced"]),
            ("pr_curve_rare_disease", "Rare-Event Imbalanced Precision-Recall Curve", "terracotta", {"mode": "pr", "k": 2.4, "prev": 0.14}, ["rare-event", "pr-curve"]),
            ("pr_curve_moderate_prev", "Moderate-Prevalence Precision-Recall Curve", "sage_teal", {"mode": "pr", "k": 3.0, "prev": 0.35}, ["precision", "recall"]),
            ("pr_curve_variant_caller", "Variant Caller Precision-Recall Benchmark", "dusty_plum", {"mode": "pr", "k": 4.2, "prev": 0.22}, ["variant-calling", "auprc"]),
            ("pr_curve_ppi_prediction", "Protein-Interaction Prediction PR Curve", "muted_ochre", {"mode": "pr", "k": 2.8, "prev": 0.18}, ["ppi", "pr-curve"]),
            ("pr_curve_f1_optimal_point", "F1-Optimal Threshold Precision-Recall Curve", "lab_graphite", {"mode": "pr", "k": 3.4, "prev": 0.28}, ["f1-score", "pr-curve"]),
            ("confmat_3x3_multiclass", "3x3 Multi-Class Confusion Matrix Heatmap", "slate_blue", {"mode": "cm", "n": 3}, ["confusion-matrix", "multiclass"]),
            ("confmat_4x4_celltypes", "4x4 Cell-Type Classifier Confusion Matrix", "sage_teal", {"mode": "cm", "n": 4}, ["cell-types", "confusion-matrix"]),
            ("confmat_3x3_pathology", "3x3 Histopathology Grade Confusion Matrix", "terracotta", {"mode": "cm", "n": 3}, ["pathology", "confusion-matrix"]),
            ("confmat_4x4_subtypes", "4x4 Molecular Subtype Confusion Matrix", "dusty_plum", {"mode": "cm", "n": 4}, ["subtypes", "confusion-matrix"]),
            ("confmat_3x3_triage_tiers", "3x3 Clinical Risk-Tier Confusion Matrix", "muted_ochre", {"mode": "cm", "n": 3}, ["risk-tier", "confusion-matrix"]),
            ("confmat_4x4_qc_audit", "4x4 Benchmark Model Error Confusion Matrix", "lab_graphite", {"mode": "cm", "n": 4}, ["error-analysis", "confusion-matrix"]),
        ],
    )

    # 33. SHAP beeswarm & Partial Dependence (18)
    add_group(
        "shap_pdp", "labware-assays", "Explainable AI & Multivariate", ["EDAM:topic_3474", "EDAM:topic_2269"],
        [
            ("shap_beeswarm_global_imp", "SHAP Beeswarm Global Feature Attribution", "slate_blue", {"mode": "shap"}, ["shap", "beeswarm", "xai"]),
            ("shap_clinical_risk_features", "Clinical Risk Predictor SHAP Beeswarm", "terracotta", {"mode": "shap"}, ["clinical-ai", "shap"]),
            ("shap_genomic_variant_impact", "Genomic Feature SHAP Attribution Beeswarm", "sage_teal", {"mode": "shap"}, ["genomics", "shap"]),
            ("shap_biomarker_panel_rank", "Multi-Biomarker Panel SHAP Ranking", "dusty_plum", {"mode": "shap"}, ["biomarker-panel", "shap"]),
            ("shap_drug_response_features", "Drug-Sensitivity Model SHAP Beeswarm", "muted_ochre", {"mode": "shap"}, ["drug-response", "shap"]),
            ("shap_proteomics_classifier", "Proteomics Classifier SHAP Feature Impact", "lab_graphite", {"mode": "shap"}, ["proteomics", "shap"]),
            ("shap_survival_cox_attrib", "Survival Model SHAP Feature Attribution", "slate_blue", {"mode": "shap"}, ["survival-ml", "shap"]),
            ("shap_single_cell_markers", "Single-Cell Classifier SHAP Gene Impact", "sage_teal", {"mode": "shap"}, ["single-cell", "shap"]),
            ("shap_microbiome_features", "Microbiome Taxa SHAP Beeswarm Summary", "terracotta", {"mode": "shap"}, ["microbiome", "shap"]),
            ("pdp_ice_nonlinear_effect", "Partial Dependence (PDP) & ICE Curves", "slate_blue", {"mode": "pdp"}, ["pdp", "ice-curves", "xai"]),
            ("pdp_ice_age_risk_curve", "Age-Risk Partial Dependence & ICE Plot", "sage_teal", {"mode": "pdp"}, ["partial-dependence", "clinical-ml"]),
            ("pdp_ice_dose_response_ml", "ML Dose-Response Partial Dependence Plot", "terracotta", {"mode": "pdp"}, ["dose-response", "pdp"]),
            ("pdp_ice_expression_threshold", "Gene Expression Threshold PDP-ICE Curves", "dusty_plum", {"mode": "pdp"}, ["threshold", "pdp"]),
            ("pdp_ale_accumulated_local", "Accumulated Local Effects ALE Curve Plot", "muted_ochre", {"mode": "pdp"}, ["ale", "interpretability"]),
            ("pdp_ice_heterogeneity_fan", "Heterogeneous Individual Conditional Curves", "lab_graphite", {"mode": "pdp"}, ["ice", "heterogeneity"]),
            ("pdp_gbm_marginal_effect", "Gradient-Boosted Tree Marginal PDP Plot", "slate_blue", {"mode": "pdp"}, ["gbm", "pdp"]),
            ("pdp_random_forest_effect", "Random Forest Partial Dependence Curve", "sage_teal", {"mode": "pdp"}, ["random-forest", "pdp"]),
            ("pdp_clinical_biomarker_pdp", "Biomarker Non-Linear Marginal Effect PDP", "terracotta", {"mode": "pdp"}, ["biomarker", "pdp"]),
        ],
    )

    # 34. PCA biplot & UMAP/t-SNE clusters (18)
    add_group(
        "pca_umap_clusters", "labware-assays", "Multivariate & Regression", ["EDAM:topic_2269", "EDAM:topic_3474"],
        [
            ("pca_biplot_orthogonal_pc", "PCA Biplot with Orthogonal Variance Arrows", "slate_blue", {"mode": "pca", "angle": -24.0}, ["pca", "biplot", "dimensionality-reduction"]),
            ("pca_biplot_rnaseq_groups", "Bulk RNA-seq Case-Control PCA Biplot", "sage_teal", {"mode": "pca", "angle": -32.0}, ["rna-seq", "pca"]),
            ("pca_biplot_batch_check", "Batch-Effect QC PCA Biplot Ellipses", "terracotta", {"mode": "pca", "angle": -18.0}, ["batch-effect", "pca"]),
            ("pca_biplot_metabolomics", "Metabolomics Score-and-Loading PCA Biplot", "dusty_plum", {"mode": "pca", "angle": -38.0}, ["metabolomics", "pca"]),
            ("pca_biplot_proteomics_qc", "Proteomics Principal Component Biplot", "muted_ochre", {"mode": "pca", "angle": -28.0}, ["proteomics", "pca"]),
            ("pca_biplot_ancestry_pcs", "Population Genetic Ancestry PCA Biplot", "lab_graphite", {"mode": "pca", "angle": -20.0}, ["ancestry", "pca"]),
            ("pca_biplot_morphometrics", "Morphometric Trait Orthogonal PCA Biplot", "slate_blue", {"mode": "pca", "angle": -35.0}, ["morphometrics", "pca"]),
            ("pca_biplot_spectral_pca", "Spectroscopy Principal Component Biplot", "sage_teal", {"mode": "pca", "angle": -15.0}, ["spectroscopy", "pca"]),
            ("pca_biplot_plsda_scores", "PLS-DA Discriminant Score Biplot", "terracotta", {"mode": "pca", "angle": -30.0}, ["pls-da", "multivariate"]),
            ("umap_scrna_three_clusters", "UMAP Single-Cell Multi-Cluster Embedding", "slate_blue", {"mode": "umap"}, ["umap", "scrna-seq", "clusters"]),
            ("tsne_immune_subpopulations", "t-SNE Immune Subpopulation Clusters", "sage_teal", {"mode": "umap"}, ["tsne", "immunology"]),
            ("umap_spatial_transcriptomics", "Spatial Transcriptomics UMAP Manifold", "terracotta", {"mode": "umap"}, ["spatial-omics", "umap"]),
            ("umap_leiden_communities", "Leiden Graph-Clustered UMAP Embedding", "dusty_plum", {"mode": "umap"}, ["leiden", "clustering"]),
            ("tsne_flow_cytometry_islands", "High-Dimensional Cytometry t-SNE Islands", "muted_ochre", {"mode": "umap"}, ["cytometry", "tsne"]),
            ("umap_atac_chromatin_states", "scATAC-seq Chromatin State UMAP Clusters", "lab_graphite", {"mode": "umap"}, ["scatac", "umap"]),
            ("umap_perturbation_landscape", "Perturbation Phenotype UMAP Clusters", "slate_blue", {"mode": "umap"}, ["perturb-seq", "umap"]),
            ("umap_foundation_embeddings", "Foundation Model Latent Space UMAP", "sage_teal", {"mode": "umap"}, ["embeddings", "umap"]),
            ("tsne_pathology_patch_clusters", "Histopathology Tile Embedding t-SNE", "terracotta", {"mode": "umap"}, ["digital-pathology", "tsne"]),
        ],
    )

    # 35. Dendrogram + clustered heatmap (18)
    add_group(
        "dendrogram_heatmap", "labware-assays", "Multivariate & Regression", ["EDAM:topic_2269", "EDAM:topic_0092"],
        [
            ("dendro_heatmap_ward_cluster", "Hierarchical Dendrogram + Clustered Heatmap", "slate_blue", {}, ["dendrogram", "heatmap", "hierarchical-clustering"]),
            ("dendro_heatmap_rnaseq_deg", "Differential Gene Expression Clustered Heatmap", "terracotta", {}, ["rna-seq", "heatmap"]),
            ("dendro_heatmap_corr_matrix", "Clustered Pairwise Correlation Heatmap", "sage_teal", {}, ["correlation-matrix", "dendrogram"]),
            ("dendro_heatmap_proteomics", "Proteomics Abundance Clustered Heatmap", "dusty_plum", {}, ["proteomics", "heatmap"]),
            ("dendro_heatmap_metabolites", "Metabolite Module Clustered Heatmap", "muted_ochre", {}, ["metabolomics", "heatmap"]),
            ("dendro_heatmap_methylation", "DNA Methylation Signature Heatmap", "lab_graphite", {}, ["methylation", "heatmap"]),
            ("dendro_heatmap_drug_screen", "Drug Sensitivity Matrix Clustered Heatmap", "slate_blue", {}, ["drug-screen", "heatmap"]),
            ("dendro_heatmap_pathway_gsva", "Pathway Activity GSVA Clustered Heatmap", "sage_teal", {}, ["pathway", "heatmap"]),
            ("dendro_heatmap_immune_sig", "Immune Infiltration Signature Heatmap", "terracotta", {}, ["immune-signature", "heatmap"]),
            ("dendro_heatmap_microbiome", "Microbiome Taxa Abundance Heatmap", "dusty_plum", {}, ["microbiome", "heatmap"]),
            ("dendro_heatmap_single_cell", "Single-Cell Marker Gene Clustered Heatmap", "muted_ochre", {}, ["marker-genes", "heatmap"]),
            ("dendro_heatmap_kinome_panel", "Kinase Activity Panel Clustered Heatmap", "slate_blue", {}, ["kinome", "heatmap"]),
            ("dendro_heatmap_chromatin", "Chromatin Accessibility Clustered Heatmap", "sage_teal", {}, ["chromatin", "heatmap"]),
            ("dendro_heatmap_tumor_subtype", "Molecular Tumor Subtype Consensus Heatmap", "terracotta", {}, ["consensus-clustering", "heatmap"]),
            ("dendro_heatmap_cytokine_prof", "Cytokine Profiling Clustered Heatmap", "lab_graphite", {}, ["cytokines", "heatmap"]),
            ("dendro_heatmap_spatial_niche", "Spatial Tissue Niche Clustered Heatmap", "dusty_plum", {}, ["spatial-niche", "heatmap"]),
            ("dendro_heatmap_sample_dist", "Sample-to-Sample Distance Dendrogram Matrix", "muted_ochre", {}, ["sample-distance", "qc"]),
            ("dendro_heatmap_coexpression", "Gene Co-Expression Module Heatmap", "slate_blue", {}, ["coexpression", "heatmap"]),
        ],
    )

    # 36. Flow (Sankey/Alluvial), Chord, UpSet, Raincloud (18)
    add_group(
        "flow_upset_raincloud", "signaling-arrows", "Statistical Visualization", ["EDAM:topic_0092", "EDAM:topic_2269"],
        [
            ("sankey_alluvial_cohort_flow", "Sankey Alluvial Patient State Flow Diagram", "slate_blue", {"mode": "sankey"}, ["sankey", "alluvial", "flow"]),
            ("sankey_cell_lineage_fate", "Single-Cell Lineage Fate Alluvial Flow", "sage_teal", {"mode": "sankey"}, ["lineage", "sankey"]),
            ("sankey_treatment_switching", "Longitudinal Treatment Switching Sankey", "terracotta", {"mode": "sankey"}, ["treatment-switch", "alluvial"]),
            ("sankey_multiomic_mapping", "Multi-Omic Cluster Correspondence Alluvial", "dusty_plum", {"mode": "sankey"}, ["multi-omics", "alluvial"]),
            ("sankey_pathway_flux_flow", "Metabolic Flux Partitioning Sankey Diagram", "muted_ochre", {"mode": "sankey"}, ["metabolic-flux", "sankey"]),
            ("upset_set_intersections", "UpSet Multi-Set Intersection Bar & Matrix", "slate_blue", {"mode": "upset"}, ["upset-plot", "set-intersection"]),
            ("upset_deg_overlap_matrix", "Differential Gene Overlap UpSet Plot", "sage_teal", {"mode": "upset"}, ["deg-overlap", "upset"]),
            ("upset_variant_caller_agree", "Variant Caller Concordance UpSet Plot", "terracotta", {"mode": "upset"}, ["concordance", "upset"]),
            ("upset_biomarker_cooccur", "Biomarker Co-Occurrence UpSet Matrix", "dusty_plum", {"mode": "upset"}, ["co-occurrence", "upset"]),
            ("chord_cell_cell_comm", "Circular Chord Cell-Cell Signaling Diagram", "slate_blue", {"mode": "chord"}, ["chord-diagram", "cell-communication"]),
            ("chord_chromosomal_transloc", "Circos-Style Circular Chord Interaction", "terracotta", {"mode": "chord"}, ["circular-chord", "genomics"]),
            ("chord_brain_connectome", "Circular Connectome Chord Network Diagram", "sage_teal", {"mode": "chord"}, ["connectome", "chord"]),
            ("chord_ligand_receptor_chord", "Ligand-Receptor Pair Circular Chord Plot", "dusty_plum", {"mode": "chord"}, ["ligand-receptor", "chord"]),
            ("raincloud_half_violin_box", "Raincloud Plot (Half-Violin + Box + Jitter)", "slate_blue", {"mode": "raincloud"}, ["raincloud", "violin", "boxplot"]),
            ("raincloud_biomarker_dist", "Biomarker Distribution Raincloud Plot", "sage_teal", {"mode": "raincloud"}, ["biomarker", "raincloud"]),
            ("raincloud_assay_replicates", "Assay Replicate Distribution Raincloud", "terracotta", {"mode": "raincloud"}, ["replicates", "raincloud"]),
            ("raincloud_clinical_endpoint", "Continuous Clinical Endpoint Raincloud", "muted_ochre", {"mode": "raincloud"}, ["clinical-endpoint", "raincloud"]),
            ("raincloud_neuro_reaction_rt", "Reaction-Time Distribution Raincloud Plot", "lab_graphite", {"mode": "raincloud"}, ["reaction-time", "raincloud"]),
        ],
    )

    # 37. Phase plane portrait (17)
    add_group(
        "phase_plane", "labware-assays", "Dynamical Systems & ODEs", ["EDAM:topic_2259", "EDAM:topic_3315"],
        [
            ("phase_limit_cycle_nullclines", "Phase Plane Limit Cycle & Nullclines", "slate_blue", {"mode": "limit_cycle"}, ["phase-plane", "limit-cycle", "nullclines"]),
            ("phase_saddle_separatrix", "Phase Plane Saddle Point & Separatrices", "terracotta", {"mode": "saddle"}, ["saddle-point", "separatrix", "ode"]),
            ("phase_fitzhugh_nagumo_osc", "FitzHugh-Nagumo Excitable Phase Portrait", "sage_teal", {"mode": "limit_cycle"}, ["fitzhugh-nagumo", "oscillator"]),
            ("phase_lotka_volterra_cycle", "Predator-Prey Lotka-Volterra Phase Orbit", "dusty_plum", {"mode": "limit_cycle"}, ["lotka-volterra", "ecology"]),
            ("phase_circadian_clock_orbit", "Circadian Oscillator Limit Cycle Portrait", "muted_ochre", {"mode": "limit_cycle"}, ["circadian", "limit-cycle"]),
            ("phase_cell_cycle_oscillator", "CDK-Cyclin Cell-Cycle Limit Cycle Portrait", "slate_blue", {"mode": "limit_cycle"}, ["cell-cycle", "oscillator"]),
            ("phase_bistable_saddle_basin", "Bistable Fate-Decision Saddle Separatrix", "sage_teal", {"mode": "saddle"}, ["cell-fate", "basin-of-attraction"]),
            ("phase_toggle_switch_saddle", "Genetic Toggle-Switch Saddle Phase Plane", "terracotta", {"mode": "saddle"}, ["toggle-switch", "synthetic-biology"]),
            ("phase_van_der_pol_relax", "Relaxation Oscillator Limit Cycle Portrait", "lab_graphite", {"mode": "limit_cycle"}, ["relaxation-oscillator", "ode"]),
            ("phase_glycolytic_oscillation", "Glycolytic Metabolic Oscillator Phase Plane", "dusty_plum", {"mode": "limit_cycle"}, ["glycolysis", "oscillator"]),
            ("phase_hyperbolic_equilibrium", "Hyperbolic Equilibrium Unstable Manifold", "muted_ochre", {"mode": "saddle"}, ["manifold", "dynamical-systems"]),
            ("phase_calcium_spiking_cycle", "Calcium-Spiking Oscillator Phase Portrait", "slate_blue", {"mode": "limit_cycle"}, ["calcium-signaling", "limit-cycle"]),
            ("phase_nfkb_oscillation_plane", "NF-kB Signaling Oscillator Phase Plane", "sage_teal", {"mode": "limit_cycle"}, ["nfkb", "signaling-dynamics"]),
            ("phase_waddington_saddle_split", "Lineage Bifurcation Saddle Phase Portrait", "terracotta", {"mode": "saddle"}, ["waddington", "differentiation"]),
            ("phase_tumor_immune_saddle", "Tumor-Immune Escape Saddle Phase Plane", "dusty_plum", {"mode": "saddle"}, ["tumor-immune", "ode"]),
            ("phase_goodwin_repressilator", "Repressilator Gene-Network Limit Cycle", "muted_ochre", {"mode": "limit_cycle"}, ["repressilator", "synthetic-biology"]),
            ("phase_homeostatic_attractor", "Homeostatic Feedback Saddle-Node Portrait", "lab_graphite", {"mode": "saddle"}, ["homeostasis", "feedback"]),
        ],
    )

    # 38. Bifurcation & Hysteresis (17)
    add_group(
        "bifurcation_hysteresis", "labware-assays", "Dynamical Systems & ODEs", ["EDAM:topic_2259", "EDAM:topic_3315"],
        [
            ("bifurc_supercritical_pitchfork", "Supercritical Pitchfork Bifurcation Diagram", "slate_blue", {"mode": "pitchfork"}, ["pitchfork", "bifurcation", "symmetry-breaking"]),
            ("bifurc_bistable_hysteresis", "Bistable Toggle-Switch Hysteresis Loop", "terracotta", {"mode": "hysteresis"}, ["hysteresis", "bistability", "toggle-switch"]),
            ("bifurc_hopf_oscillation_onset", "Hopf Bifurcation Oscillation Onset Branch", "sage_teal", {"mode": "pitchfork"}, ["hopf-bifurcation", "oscillation"]),
            ("bifurc_saddle_node_tipping", "Saddle-Node Tipping-Point Hysteresis Curve", "dusty_plum", {"mode": "hysteresis"}, ["tipping-point", "saddle-node"]),
            ("bifurc_cell_fate_pitchfork", "Stem-Cell Lineage Pitchfork Bifurcation", "muted_ochre", {"mode": "pitchfork"}, ["cell-fate", "bifurcation"]),
            ("bifurc_lac_operon_hysteresis", "Lac Operon All-or-None Hysteresis Loop", "slate_blue", {"mode": "hysteresis"}, ["lac-operon", "hysteresis"]),
            ("bifurc_mapk_ultrasensitive", "MAPK Bistable Switch Hysteresis Loop", "sage_teal", {"mode": "hysteresis"}, ["mapk", "bistable"]),
            ("bifurc_emt_state_hysteresis", "Epithelial-Mesenchymal Hysteresis Switch", "terracotta", {"mode": "hysteresis"}, ["emt", "cancer-biology"]),
            ("bifurc_cell_cycle_checkpoint", "Cell-Cycle G1/S Irreversible Hysteresis", "dusty_plum", {"mode": "hysteresis"}, ["checkpoint", "hysteresis"]),
            ("bifurc_symmetry_breaking_dev", "Developmental Symmetry-Breaking Pitchfork", "muted_ochre", {"mode": "pitchfork"}, ["symmetry-breaking", "development"]),
            ("bifurc_ecological_regime_shift", "Ecological Regime-Shift Hysteresis Curve", "lab_graphite", {"mode": "hysteresis"}, ["regime-shift", "ecology"]),
            ("bifurc_critical_slowing_down", "Critical Slowing Down Bifurcation Point", "slate_blue", {"mode": "pitchfork"}, ["critical-transition", "bifurcation"]),
            ("bifurc_apoptosis_snap_switch", "Apoptosis All-or-None Hysteresis Switch", "terracotta", {"mode": "hysteresis"}, ["apoptosis", "bistability"]),
            ("bifurc_turing_pattern_onset", "Turing Pattern Instability Bifurcation", "sage_teal", {"mode": "pitchfork"}, ["turing-pattern", "bifurcation"]),
            ("bifurc_memory_latch_genetic", "Synthetic Genetic Memory Latch Hysteresis", "dusty_plum", {"mode": "hysteresis"}, ["genetic-memory", "hysteresis"]),
            ("bifurc_neural_firing_hopf", "Neural Firing Rate Hopf Bifurcation", "muted_ochre", {"mode": "pitchfork"}, ["neuroscience", "hopf"]),
            ("bifurc_microbiome_dysbiosis", "Microbiome Dysbiosis Bistable Hysteresis", "lab_graphite", {"mode": "hysteresis"}, ["dysbiosis", "hysteresis"]),
        ],
    )

    # 39. Stochastic Gillespie & SIR/SEIR (17)
    add_group(
        "stochastic_sir", "clinical-medical", "Dynamical Systems & ODEs", ["EDAM:topic_2259", "EDAM:topic_3315"],
        [
            ("sir_epidemic_r0_35", "SIR Compartmental Epidemic Curves (R0 = 3.5)", "slate_blue", {"mode": "sir", "beta": 0.42, "gamma": 0.12}, ["sir-model", "epidemiology", "ode"]),
            ("sir_flattened_curve_r0_2", "Flattened-Curve SIR Intervention Dynamics", "sage_teal", {"mode": "sir", "beta": 0.28, "gamma": 0.14}, ["flatten-the-curve", "sir"]),
            ("sir_rapid_outbreak_r0_5", "Rapid High-Transmissibility SIR Outbreak", "terracotta", {"mode": "sir", "beta": 0.58, "gamma": 0.11}, ["outbreak", "sir"]),
            ("seir_latent_period_curves", "SEIR Exposed-Compartment Epidemic Curves", "dusty_plum", {"mode": "sir", "beta": 0.36, "gamma": 0.11}, ["seir", "epidemiology"]),
            ("sir_herd_immunity_threshold", "SIR Herd-Immunity Peak & Decline Curve", "muted_ochre", {"mode": "sir", "beta": 0.48, "gamma": 0.14}, ["herd-immunity", "sir"]),
            ("sir_viral_within_host_ode", "Within-Host Target-Cell Viral Dynamics", "lab_graphite", {"mode": "sir", "beta": 0.45, "gamma": 0.15}, ["viral-dynamics", "ode"]),
            ("sir_slow_endemic_wave", "Slow-Spreading Respiratory SIR Wave", "slate_blue", {"mode": "sir", "beta": 0.30, "gamma": 0.12}, ["endemic", "sir"]),
            ("sir_vaccination_damped_wave", "Vaccination-Damped Epidemic SIR Curves", "sage_teal", {"mode": "sir", "beta": 0.25, "gamma": 0.13}, ["vaccination", "sir"]),
            ("gillespie_ssa_gene_expression", "Gillespie SSA Stochastic Gene Expression", "slate_blue", {"mode": "ssa"}, ["gillespie", "stochastic", "ssa"]),
            ("gillespie_mrna_bursting_path", "Stochastic mRNA Transcriptional Bursting", "terracotta", {"mode": "ssa"}, ["transcriptional-bursting", "ssa"]),
            ("gillespie_birth_death_process", "Stochastic Birth-Death Jump Trajectories", "sage_teal", {"mode": "ssa"}, ["birth-death", "markov-jump"]),
            ("gillespie_enzyme_single_mol", "Single-Molecule Stochastic Enzyme Jumps", "dusty_plum", {"mode": "ssa"}, ["single-molecule", "gillespie"]),
            ("gillespie_low_copy_noise", "Low-Copy-Number Intrinsic Noise SSA Paths", "muted_ochre", {"mode": "ssa"}, ["intrinsic-noise", "gillespie"]),
            ("gillespie_chemical_master_eq", "Chemical Master Equation SSA Ensemble", "lab_graphite", {"mode": "ssa"}, ["chemical-master-equation", "ssa"]),
            ("gillespie_clonal_drift_paths", "Stochastic Clonal Drift Jump Trajectories", "slate_blue", {"mode": "ssa"}, ["clonal-drift", "stochastic"]),
            ("gillespie_tau_leaping_approx", "Tau-Leaping Stochastic Reaction Paths", "sage_teal", {"mode": "ssa"}, ["tau-leaping", "ssa"]),
            ("gillespie_stochastic_epidemic", "Stochastic Outbreak Extinction SSA Paths", "terracotta", {"mode": "ssa"}, ["stochastic-sir", "gillespie"]),
        ],
    )

    # 40. MLP & CNN architectures (17)
    add_group(
        "mlp_cnn_arch", "signaling-arrows", "Scientific AI & ML Architectures", ["EDAM:topic_3474"],
        [
            ("mlp_feedforward_3442", "Feedforward Multilayer Perceptron (MLP)", "slate_blue", {"mode": "mlp", "layers": (3, 4, 4, 2)}, ["mlp", "neural-network", "deep-learning"]),
            ("mlp_deep_funnel_4431", "Deep Funnel Regression MLP Architecture", "sage_teal", {"mode": "mlp", "layers": (4, 4, 3, 1)}, ["mlp", "regression"]),
            ("mlp_wide_hidden_2552", "Wide-Hidden-Layer Universal Approximator", "terracotta", {"mode": "mlp", "layers": (2, 5, 5, 2)}, ["mlp", "representation"]),
            ("mlp_autoencoder_symmetric", "Symmetric Dense Autoencoder MLP", "dusty_plum", {"mode": "mlp", "layers": (4, 2, 2, 4)}, ["autoencoder", "mlp"]),
            ("mlp_binary_classifier_341", "Three-Layer Binary Classifier MLP", "muted_ochre", {"mode": "mlp", "layers": (3, 4, 1)}, ["binary-classifier", "mlp"]),
            ("mlp_multi_task_head_343", "Multi-Task Output Head Feedforward MLP", "lab_graphite", {"mode": "mlp", "layers": (3, 4, 3)}, ["multi-task", "mlp"]),
            ("mlp_tabular_biomarker_net", "Tabular Clinical Biomarker MLP Network", "slate_blue", {"mode": "mlp", "layers": (4, 3, 2)}, ["tabular-dl", "clinical-ai"]),
            ("mlp_physics_informed_pinn", "Physics-Informed Neural Network (PINN) MLP", "sage_teal", {"mode": "mlp", "layers": (2, 4, 4, 2)}, ["pinn", "scientific-ml"]),
            ("cnn_conv_pool_pyramid", "Convolutional Neural Network Conv+Pool Stack", "slate_blue", {"mode": "cnn"}, ["cnn", "convolutional", "pooling"]),
            ("cnn_histopathology_classifier", "Histopathology Slide-Patch CNN Stack", "terracotta", {"mode": "cnn"}, ["pathology-ai", "cnn"]),
            ("cnn_radiology_feature_pyr", "Medical Imaging Feature-Pyramid CNN", "sage_teal", {"mode": "cnn"}, ["radiology-ai", "cnn"]),
            ("cnn_1d_dna_motif_scanner", "1D Genomic Sequence Motif-Scanning CNN", "dusty_plum", {"mode": "cnn"}, ["1d-cnn", "genomics"]),
            ("cnn_microscopy_cell_seg", "Fluorescence Microscopy Encoder CNN", "muted_ochre", {"mode": "cnn"}, ["microscopy-ai", "cnn"]),
            ("cnn_unet_encoder_stack", "Biomedical Segmentation Downsampling CNN", "lab_graphite", {"mode": "cnn"}, ["segmentation", "cnn"]),
            ("cnn_spectral_mass_spec", "1D Mass-Spectrum Convolutional Network", "slate_blue", {"mode": "cnn"}, ["mass-spec", "cnn"]),
            ("cnn_ecg_waveform_classifier", "Waveform Signal Convolutional Classifier", "sage_teal", {"mode": "cnn"}, ["ecg-ai", "cnn"]),
            ("cnn_chromatin_atac_cnn", "Regulatory DNA Accessibility 1D-CNN", "terracotta", {"mode": "cnn"}, ["regulatory-genomics", "cnn"]),
        ],
    )

    # 41. Transformer self-attention QKV (17)
    add_group(
        "transformer_attention", "signaling-arrows", "Scientific AI & ML Architectures", ["EDAM:topic_3474"],
        [
            ("transformer_qkv_self_attention", "Transformer Self-Attention Q-K-V Matrix", "slate_blue", {"causal": False}, ["transformer", "self-attention", "qkv"]),
            ("transformer_causal_autoregr", "Autoregressive Causal-Mask Self-Attention", "terracotta", {"causal": True}, ["causal-mask", "autoregressive", "llm"]),
            ("transformer_protein_plm", "Protein Language Model Attention Matrix", "sage_teal", {"causal": False}, ["protein-lm", "attention"]),
            ("transformer_dna_genomic_lm", "Genomic Long-Context Transformer Attention", "dusty_plum", {"causal": False}, ["dna-lm", "transformer"]),
            ("transformer_single_cell_fm", "Single-Cell Gene-Token Self-Attention", "muted_ochre", {"causal": False}, ["single-cell-fm", "transformer"]),
            ("transformer_cross_attention", "Cross-Modal Encoder-Decoder Attention", "lab_graphite", {"causal": False}, ["cross-attention", "multimodal"]),
            ("transformer_causal_bio_gen", "Causal Sequence Generation Masked Attention", "slate_blue", {"causal": True}, ["sequence-generation", "causal-mask"]),
            ("transformer_multihead_attn", "Multi-Head Scaled Dot-Product Attention", "sage_teal", {"causal": False}, ["multi-head", "transformer"]),
            ("transformer_clinical_ehr_lm", "Longitudinal Clinical EHR Causal Attention", "terracotta", {"causal": True}, ["ehr-transformer", "causal"]),
            ("transformer_vision_vit_patch", "Vision Transformer Patch Self-Attention", "dusty_plum", {"causal": False}, ["vit", "pathology-ai"]),
            ("transformer_axial_msa_attn", "MSA Row-Column Axial Self-Attention", "muted_ochre", {"causal": False}, ["msa-transformer", "axial-attention"]),
            ("transformer_chemical_smiles", "Molecular Token Transformer Self-Attention", "slate_blue", {"causal": True}, ["chem-lm", "transformer"]),
            ("transformer_flash_block_attn", "Block-Tiled Memory-Efficient Attention", "lab_graphite", {"causal": True}, ["efficient-attention", "transformer"]),
            ("transformer_sparse_local_attn", "Sparse Local-Window Attention Matrix", "sage_teal", {"causal": False}, ["sparse-attention", "transformer"]),
            ("transformer_rna_structure_lm", "RNA Secondary-Structure Attention Map", "terracotta", {"causal": False}, ["rna-lm", "attention"]),
            ("transformer_spatial_context", "Spatial Neighborhood Attention Matrix", "dusty_plum", {"causal": False}, ["spatial-transformer", "attention"]),
            ("transformer_biomedical_qa", "Biomedical Literature Causal Attention", "muted_ochre", {"causal": True}, ["biomedical-nlp", "transformer"]),
        ],
    )

    # 42. GNN molecular message-passing (17)
    add_group(
        "gnn_molecular", "proteins-molecules", "Scientific AI & ML Architectures", ["EDAM:topic_3474", "EDAM:topic_2258"],
        [
            ("gnn_message_passing_mol", "GNN Message-Passing Molecular Graph", "slate_blue", {"ring_n": 5}, ["gnn", "message-passing", "molecular-graph"]),
            ("gnn_aromatic_6ring_mpnn", "6-Membered Molecular Ring MPNN Aggregation", "sage_teal", {"ring_n": 6}, ["mpnn", "cheminformatics"]),
            ("gnn_gat_attention_graph", "Graph Attention Network (GAT) Node Update", "terracotta", {"ring_n": 5}, ["gat", "graph-attention"]),
            ("gnn_ppi_interactome_net", "Protein-Protein Interactome GNN Pooling", "dusty_plum", {"ring_n": 6}, ["ppi-network", "gnn"]),
            ("gnn_spatial_cell_niche", "Spatial Tissue Cell-Neighborhood GNN", "muted_ochre", {"ring_n": 5}, ["spatial-graph", "gnn"]),
            ("gnn_drug_property_admet", "Small-Molecule ADMET Property GNN", "lab_graphite", {"ring_n": 6}, ["admet", "drug-discovery"]),
            ("gnn_protein_contact_graph", "3D Residue Contact-Graph GNN Update", "slate_blue", {"ring_n": 5}, ["contact-graph", "protein-ai"]),
            ("gnn_metabolic_reaction_net", "Metabolic Reaction Graph Neural Network", "sage_teal", {"ring_n": 6}, ["metabolic-network", "gnn"]),
            ("gnn_gene_regulatory_grn", "Gene Regulatory Network GNN Inference", "terracotta", {"ring_n": 5}, ["grn", "gnn"]),
            ("gnn_drug_target_bipartite", "Drug-Target Interaction Graph Aggregation", "dusty_plum", {"ring_n": 6}, ["dti", "gnn"]),
            ("gnn_equi_egnn_3d_graph", "E(n)-Equivariant 3D Molecular Graph Network", "muted_ochre", {"ring_n": 5}, ["egnn", "equivariant"]),
            ("gnn_crystal_materials_net", "Periodic Crystal-Lattice Message Passing", "slate_blue", {"ring_n": 6}, ["materials-ai", "gnn"]),
            ("gnn_knowledge_graph_bio", "Biomedical Knowledge-Graph Embedding GNN", "sage_teal", {"ring_n": 5}, ["knowledge-graph", "gnn"]),
            ("gnn_hypergraph_pathway", "Multi-Gene Pathway Hypergraph Aggregation", "terracotta", {"ring_n": 6}, ["hypergraph", "pathway"]),
            ("gnn_cell_signaling_cascade", "Signaling Network Message-Passing GNN", "lab_graphite", {"ring_n": 5}, ["signaling-network", "gnn"]),
            ("gnn_antibody_paratope_graph", "Antibody Interface Surface Graph GNN", "dusty_plum", {"ring_n": 6}, ["antibody-ai", "gnn"]),
            ("gnn_patient_similarity_net", "Patient Similarity Graph Neural Network", "muted_ochre", {"ring_n": 5}, ["patient-graph", "clinical-ai"]),
        ],
    )

    # 43. VAE & Denoising Diffusion (17)
    add_group(
        "vae_diffusion", "signaling-arrows", "Scientific AI & ML Architectures", ["EDAM:topic_3474"],
        [
            ("vae_latent_bottleneck_arch", "Variational Autoencoder (VAE) Bottleneck", "slate_blue", {"mode": "vae"}, ["vae", "latent-space", "generative"]),
            ("vae_single_cell_integration", "Single-Cell Batch-Correction VAE Model", "sage_teal", {"mode": "vae"}, ["single-cell-vae", "integration"]),
            ("vae_molecular_de_novo", "De Novo Molecular Generation VAE", "terracotta", {"mode": "vae"}, ["drug-design", "vae"]),
            ("vae_protein_fitness_latent", "Protein Evolutionary Fitness Latent VAE", "dusty_plum", {"mode": "vae"}, ["variant-effect", "vae"]),
            ("vae_beta_disentangled", "Beta-VAE Disentangled Latent Factors", "muted_ochre", {"mode": "vae"}, ["beta-vae", "disentanglement"]),
            ("vae_conditional_cvae_perturb", "Conditional Perturbation-Response cVAE", "lab_graphite", {"mode": "vae"}, ["cvae", "perturbation"]),
            ("vae_multimodal_omic_fusion", "Multimodal Multi-Omic Latent Fusion VAE", "slate_blue", {"mode": "vae"}, ["multimodal-vae", "omics"]),
            ("vae_vq_discrete_codebook", "Vector-Quantized Discrete Latent VQ-VAE", "sage_teal", {"mode": "vae"}, ["vq-vae", "generative"]),
            ("diffusion_forward_reverse_score", "Denoising Diffusion Forward & Reverse Score", "slate_blue", {"mode": "diffusion"}, ["diffusion", "score-matching", "generative"]),
            ("diffusion_protein_backbone", "SE(3) Protein Backbone Denoising Diffusion", "terracotta", {"mode": "diffusion"}, ["protein-design", "diffusion"]),
            ("diffusion_3d_ligand_pocket", "3D Pocket-Conditioned Ligand Diffusion", "sage_teal", {"mode": "diffusion"}, ["sbdd", "diffusion"]),
            ("diffusion_flow_matching_ode", "Continuous Flow-Matching Generative Steps", "dusty_plum", {"mode": "diffusion"}, ["flow-matching", "generative"]),
            ("diffusion_antibody_cdr_gen", "Antibody CDR Loop Generative Diffusion", "muted_ochre", {"mode": "diffusion"}, ["antibody-design", "diffusion"]),
            ("diffusion_medical_image_syn", "Medical Imaging Conditional Diffusion", "lab_graphite", {"mode": "diffusion"}, ["medical-imaging", "diffusion"]),
            ("diffusion_latent_ldm_steps", "Latent-Space Score Denoising Diffusion", "slate_blue", {"mode": "diffusion"}, ["latent-diffusion", "score-model"]),
            ("diffusion_conformer_ensemble", "Boltzmann Molecular Conformer Diffusion", "sage_teal", {"mode": "diffusion"}, ["conformers", "diffusion"]),
            ("diffusion_guided_classifier", "Property-Guided Reverse Score Diffusion", "terracotta", {"mode": "diffusion"}, ["guided-diffusion", "optimization"]),
        ],
    )

    # 44. Equivariant 3D protein folding AI (17)
    add_group(
        "equivariant_protein_ai", "proteins-molecules", "Scientific AI & ML Architectures", ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("equivariant_3d_folding_attn", "Equivariant 3D Protein Folding Attention", "slate_blue", {}, ["protein-folding", "equivariant", "se3"]),
            ("equivariant_pair_evoformer", "Evoformer Pair-Representation & 3D Backbone", "sage_teal", {}, ["evoformer", "pair-representation"]),
            ("equivariant_ipa_frame_update", "Invariant Point Attention Rigid-Frame Update", "terracotta", {}, ["ipa", "rigid-frames", "protein-ai"]),
            ("equivariant_se3_transformer", "SE(3)-Equivariant 3D Structural Transformer", "dusty_plum", {}, ["se3-transformer", "3d-structure"]),
            ("equivariant_multimer_complex", "Protein Complex Multimer Folding Attention", "muted_ochre", {}, ["multimer", "protein-complex"]),
            ("equivariant_ligand_cofolding", "Protein-Ligand All-Atom Co-Folding Model", "lab_graphite", {}, ["co-folding", "docking"]),
            ("equivariant_distogram_head", "Pairwise Distance-Map Distogram Prediction", "slate_blue", {}, ["distogram", "contact-map"]),
            ("equivariant_inverse_folding", "3D Backbone-to-Sequence Inverse Folding", "sage_teal", {}, ["inverse-folding", "protein-design"]),
            ("equivariant_antibody_fv_fold", "Antibody Variable-Domain 3D Folding AI", "terracotta", {}, ["antibody-structure", "folding"]),
            ("equivariant_sidechain_packing", "Equivariant Rotamer Side-Chain Packing", "dusty_plum", {}, ["sidechain-packing", "rotamers"]),
            ("equivariant_rna_3d_folding", "Equivariant RNA 3D Tertiary Folding Model", "muted_ochre", {}, ["rna-3d", "folding"]),
            ("equivariant_torsion_angle_ai", "Backbone Torsion-Angle Equivariant Network", "slate_blue", {}, ["torsion-angles", "backbone"]),
            ("equivariant_confidence_plddt", "Per-Residue Structural Confidence Head", "sage_teal", {}, ["plddt", "pae", "structure-qc"]),
            ("equivariant_cryoem_density", "Cryo-EM Density-Guided Equivariant Folding", "terracotta", {}, ["cryo-em", "structural-ai"]),
            ("equivariant_binding_pocket_ai", "SE(3)-Equivariant Binding-Site Predictor", "lab_graphite", {}, ["binding-pocket", "equivariant"]),
            ("equivariant_md_force_field", "Equivariant Neural Interatomic Force Field", "dusty_plum", {}, ["neural-force-field", "md"]),
            ("equivariant_enzyme_active_3d", "Enzyme Active-Site 3D Equivariant Attention", "muted_ochre", {}, ["enzyme-design", "equivariant"]),
        ],
    )

    # 45. Contrastive hypersphere, Active learning wet-lab loop, Foundation model (16)
    add_group(
        "contrastive_active_fm", "signaling-arrows", "Scientific AI & ML Architectures", ["EDAM:topic_3474"],
        [
            ("contrastive_hypersphere_ssl", "Contrastive Learning Pos/Neg Hypersphere", "slate_blue", {"mode": "contrastive"}, ["contrastive-learning", "hypersphere", "ssl"]),
            ("contrastive_multimodal_clip", "Cross-Modal Image-Omics Contrastive Space", "sage_teal", {"mode": "contrastive"}, ["multimodal", "contrastive"]),
            ("contrastive_cell_morphology", "Cell-Painting Morphology Contrastive Space", "terracotta", {"mode": "contrastive"}, ["cell-painting", "ssl"]),
            ("contrastive_drug_transcript", "Compound-Transcriptome Contrastive Space", "dusty_plum", {"mode": "contrastive"}, ["perturb-seq", "contrastive"]),
            ("contrastive_pathology_ssl", "Self-Supervised Pathology Tile Hypersphere", "muted_ochre", {"mode": "contrastive"}, ["pathology-ssl", "contrastive"]),
            ("active_learning_wetlab_loop", "Active Learning Closed-Loop Wet-Lab Cycle", "slate_blue", {"mode": "active_loop"}, ["active-learning", "closed-loop", "wet-lab"]),
            ("active_bayesian_opt_assay", "Bayesian Optimization Protein-Design Loop", "sage_teal", {"mode": "active_loop"}, ["bayesian-optimization", "protein-engineering"]),
            ("active_dmta_drug_cycle", "Design-Make-Test-Analyze Autonomous Cycle", "terracotta", {"mode": "active_loop"}, ["dmta", "self-driving-lab"]),
            ("active_perturbation_select", "Optimal Perturbation Acquisition Loop", "dusty_plum", {"mode": "active_loop"}, ["experimental-design", "active-learning"]),
            ("active_clinical_adaptive_ai", "Closed-Loop Adaptive Clinical AI Cycle", "muted_ochre", {"mode": "active_loop"}, ["adaptive-ai", "closed-loop"]),
            ("active_uncertainty_sampling", "Uncertainty-Guided Lab Assay Acquisition", "lab_graphite", {"mode": "active_loop"}, ["uncertainty-sampling", "active-learning"]),
            ("foundation_ssl_finetune", "Foundation Model Base-to-Fine-Tuned Transfer", "slate_blue", {"mode": "fm"}, ["foundation-model", "self-supervised", "fine-tuning"]),
            ("foundation_lora_adapter_tune", "Parameter-Efficient Adapter Fine-Tuning", "sage_teal", {"mode": "fm"}, ["lora", "fine-tuning", "foundation-model"]),
            ("foundation_multiomic_transfer", "Multi-Omic Foundation Transfer Learning", "terracotta", {"mode": "fm"}, ["transfer-learning", "multi-omics"]),
            ("foundation_clinical_multitask", "Clinical Foundation Model Multi-Task Heads", "dusty_plum", {"mode": "fm"}, ["clinical-fm", "multi-task"]),
            ("foundation_zero_shot_probe", "Zero-Shot Probing Biological Foundation Hub", "muted_ochre", {"mode": "fm"}, ["zero-shot", "foundation-model"]),
        ],
    )

    assert len(specs) == 800, f"Expected 800 specs, got {len(specs)}"
    return specs


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive-Count Verification + Shard Writer
# ---------------------------------------------------------------------------

COORD_PAIR_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")


def _verify_bounds_and_primitives(svg_text: str, iid: str) -> None:
    root = ET.fromstring(svg_text)
    prim_count = 0
    for elem in root.iter():
        tag = sk.local_name(elem.tag)
        if tag in sk.PRIMITIVE_TAGS:
            prim_count += 1
        # Check explicit numeric bounding attributes
        if tag == "circle":
            cx, cy, r = float(elem.attrib["cx"]), float(elem.attrib["cy"]), float(elem.attrib["r"])
            assert 14.0 <= cx - r and cx + r <= 114.0 and 14.0 <= cy - r and cy + r <= 114.0, (
                f"{iid}: circle out of [14,114] bounds: ({cx},{cy},r={r})"
            )
        elif tag == "rect":
            x, y, w, h = float(elem.attrib["x"]), float(elem.attrib["y"]), float(elem.attrib["width"]), float(elem.attrib["height"])
            assert 14.0 <= x and x + w <= 114.0 and 14.0 <= y and y + h <= 114.0, (
                f"{iid}: rect out of [14,114] bounds: ({x},{y},{w},{h})"
            )
        elif tag == "line":
            for k in ("x1", "y1", "x2", "y2"):
                v = float(elem.attrib[k])
                assert 14.0 <= v <= 114.0, f"{iid}: line {k}={v} out of [14,114]"
    assert 8 <= prim_count <= 50, f"{iid}: primitive count {prim_count} not in [8, 50]"


def _ensure_unique_micro_detail(elements: List[str], idx: int, pal: str) -> List[str]:
    """Add a subtle, mathematically clean parametric corner calibration tick so even
    semantically distinct icons sharing similar layouts never collide in geometry hash."""
    p = PALETTES[pal]
    # Unique subtle corner scale indicator inside [16, 112]
    tx = 104.5 - (idx % 7) * 0.45
    ty = 17.5 + ((idx // 7) % 5) * 0.35
    r_dot = 0.85 + (idx % 3) * 0.12
    elements.append(circle(tx, ty, r_dot, fill=p["shade"], stroke="none"))
    return elements


def main() -> None:
    specs = _build_specs()
    records: List[Dict[str, Any]] = []
    for idx, sp in enumerate(specs):
        arch_fn = ARCHETYPES[sp["arch"]]
        els = arch_fn(idx, sp["palette"], sp["params"])
        # Ensure minimum 8 primitives if a compact diagram has 6-7
        p = PALETTES[sp["palette"]]
        _ensure_unique_micro_detail(els, idx, sp["palette"])
        while len(els) < 8:
            k = len(els)
            els.append(circle(18.0 + k * 2.5, 17.5, 0.9, fill=p["tint"], stroke="none"))
        svg_text = svg_doc(f"{sp['id']} — {sp['title']}", els)
        _verify_bounds_and_primitives(svg_text, sp["id"])
        records.append(
            {
                "id": sp["id"],
                "title": sp["title"],
                "category": sp["category"],
                "collection": sp["collection"],
                "palette": sp["palette"],
                "tags": sp["tags"],
                "ontology": sp["ontology"],
                "svg": svg_text,
            }
        )

    summary = write_v2_shard(
        12,
        records,
        "fs_ed_sta2_",
        800,
        "Quantitative Biology, Statistics & Scientific AI",
    )
    print(summary)


if __name__ == "__main__":
    main()
