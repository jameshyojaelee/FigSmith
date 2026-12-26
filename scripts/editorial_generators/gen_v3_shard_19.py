#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 19:
Scientific Data Visualization Primitives, Multi-Omics Plots & Statistical Diagrams.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (`fs_ed_dt3_*`) across 40 genuinely distinct, scientifically accurate geometric
archetype renderers (40 archetypes x 25 domain-parameterized variants):

  - Differential & Genomic Association Plots (a01–a04):
      Volcano, MA Dispersion, Manhattan GWAS Skyline, Q-Q Genomic Inflation
  - Clinical, Survival & Diagnostic Plots (a05–a11):
      Kaplan-Meier Survival, Forest Meta-Analysis, Bland-Altman Agreement,
      ROC AUC, Precision-Recall AUC, Waterfall Tumor Response, Swimmer Timeline
  - Multi-Omics Matrix, Set & Relational Flow Diagrams (a12–a19):
      OncoPrint Mutation Grid, UpSet Intersection Matrix, Venn/Euler Overlap,
      Sankey/Alluvial Flow, Chord Interaction Ribbons, Circos Genomic Rings,
      Clustered Heatmap + Dendrograms, Single-Cell Dot Plot
  - Distribution, Density & High-Dimensional Embedding Plots (a20–a26):
      Split Violin + Swarm, Raincloud, Ridgeline/Joyplot, Beeswarm + Sig Brackets,
      2D Contour/Flow-Cytometry Quadrant Gating, PCA/UMAP Biplot, Scree + Elbow
  - Regression, Kinetics, Dynamical Systems & Causal/Spatial Graphs (a27–a36):
      LOESS/GAM + CI Ribbon, 4PL Hill Dose-Response (IC50/EC50), Michaelis-Menten,
      Lineweaver-Burk, Phase-Plane Vector Field/Nullclines, Bifurcation Stability,
      Causal DAG, Force-Directed PPI Hub-Module Network, Pathway Flux Stoichiometry,
      Spatial Moran's I / Semivariogram
  - Machine Learning Evaluation, Explainability & Time-Series Grids (a37–a40):
      Confusion Matrix Grid, Calibration Reliability Curve, SHAP Beeswarm Summary,
      Small-Multiples / Sparkline / Horizon Time-Series Grid

Quality gates enforced before writing output via `zstd -11`:
  - Exact 1,000 icons, prefix `fs_ed_dt3_`, zero ID collisions across corpus
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - 8..50 primitives per icon, painted bounds strictly inside [14, 14, 114, 114]
  - Strictly uses the 6 Editorial Flat palettes (24 hex colors)
  - 1,000/1,000 unique full, comment-stripped, AND colorless geometry hashes
  - 0 trademark leaks (`ingest_common.check_trademark` + extended dataviz firewall)

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_19.jsonl.zst
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
REPO_ROOT = GEN_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(GEN_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
import svg_kit as kit
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    VALID_ID_RE,
    circle,
    ellipse,
    fmt,
    line,
    lint_svg_str,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)

SHARD_INDEX = 19
PREFIX = "fs_ed_dt3_"
TARGET_COUNT = 1000
DOMAIN_TITLE = "Scientific Data Visualization Primitives, Multi-Omics Plots & Statistical Diagrams"
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_19.jsonl.zst"

P = PALETTES
PG = P["lab_graphite"]

PALETTE_NAMES: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

SECONDARY_PAL: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "dusty_plum",
    "terracotta": "slate_blue",
    "muted_ochre": "sage_teal",
    "dusty_plum": "muted_ochre",
    "lab_graphite": "slate_blue",
}

TERTIARY_PAL: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "muted_ochre",
    "terracotta": "muted_ochre",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "terracotta",
}

ALLOWED_PALETTE_HEXES = frozenset(
    c.upper() for pal in PALETTES.values() for c in pal.values()
)

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
ID_PATTERN_RE = re.compile(r"^fs_ed_dt3_[a-z0-9_]+$")
_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvQqCcSsTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")

# Domain-specific software / commercial trademark firewall
DATAVIZ_TRADEMARK_RE = re.compile(
    r"(?:\bggplot\w*|\bplotly\b|\btableau\b|\bgraphpad\b|\bprism\b|\bbiorender\b|"
    r"\bmatlab\b|\bspss\b|\bstata\b|\bpowerbi\b|\bspotfire\b|\bflowjo\b|"
    r"\bcytoscape\b|\bseurat\b|\bscanpy\b|\brstudio\b|\btidyverse\b|\bseaborn\b|"
    r"\bmatplotlib\b|\bbokeh\b|\bhighcharts\b|\bminitab\b|\boriginpro\b|"
    r"\bsigmaplot\b|\billumina\b|\bvisium\b|\bxenium\b|\bcosmx\b|\bgeomx\b|"
    r"\bnanostring\b|\b10x[\s_-]*genomics\b|\bchromium\b|\bbioconductor\b|\bexcel\b|"
    r"\balphafold\b|\bfacs\b)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Strict Geometry, Math & Batched SVG Helpers (clamped within [16, 112])
# ---------------------------------------------------------------------------

def cl(v: float, lo: float = 16.5, hi: float = 111.5) -> float:
    return max(lo, min(hi, float(v)))


def cpt(x: float, y: float, lo: float = 16.5, hi: float = 111.5) -> Tuple[float, float]:
    return (cl(x, lo, hi), cl(y, lo, hi))


def rng_for(key: str) -> random.Random:
    seed = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def poly_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    p0 = cpt(pts[0][0], pts[0][1])
    out = [f"M {fmt(p0[0])} {fmt(p0[1])}"]
    for x, y in pts[1:]:
        px, py = cpt(x, y)
        out.append(f"L {fmt(px)} {fmt(py)}")
    if closed:
        out.append("Z")
    return " ".join(out)


def smooth_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if len(pts) < 2:
        return ""
    cpts = [cpt(x, y) for x, y in pts]
    if len(cpts) == 2:
        return f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])} L {fmt(cpts[1][0])} {fmt(cpts[1][1])}"
    if closed:
        n = len(cpts)
        mids = [
            (0.5 * (cpts[i][0] + cpts[(i + 1) % n][0]), 0.5 * (cpts[i][1] + cpts[(i + 1) % n][1]))
            for i in range(n)
        ]
        cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
        for i in range(n):
            cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
        cmds.append("Z")
        return " ".join(cmds)
    cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    for i in range(1, len(cpts) - 1):
        mx = 0.5 * (cpts[i][0] + cpts[i + 1][0])
        my = 0.5 * (cpts[i][1] + cpts[i + 1][1])
        cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mx)} {fmt(my)}")
    cmds.append(f"L {fmt(cpts[-1][0])} {fmt(cpts[-1][1])}")
    return " ".join(cmds)


def batch_dots(
    centers: Sequence[Tuple[float, float, float]],
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.9,
    role: str = "detail",
) -> str:
    """Batch multiple `(cx, cy, r)` circles into one clean `<path>`."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        rr = max(0.8, min(float(r), 8.5))
        x = cl(cx, 16.5 + rr, 111.5 - rr)
        y = cl(cy, 16.5 + rr, 111.5 - rr)
        rs = fmt(rr)
        r2s = fmt(2.0 * rr)
        cmds.append(f"M {fmt(x - rr)} {fmt(y)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


def batch_segments_d(segs: Sequence[Tuple[float, float, float, float]]) -> str:
    cmds: List[str] = []
    for x1, y1, x2, y2 in segs:
        ax1, ay1 = cpt(x1, y1)
        ax2, ay2 = cpt(x2, y2)
        cmds.append(f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)}")
    return " ".join(cmds)


def batch_rects_d(boxes: Sequence[Tuple[float, float, float, float]]) -> str:
    """Batch multiple `(x, y, w, h)` axis-aligned rectangles into one `<path>`."""
    cmds: List[str] = []
    for x, y, w, h in boxes:
        if w <= 0.1 or h <= 0.1:
            continue
        x0 = cl(x)
        y0 = cl(y)
        x1 = cl(x + w)
        y1 = cl(y + h)
        if x1 <= x0 or y1 <= y0:
            continue
        cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y0)} L {fmt(x1)} {fmt(y1)} L {fmt(x0)} {fmt(y1)} Z")
    return " ".join(cmds)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.5) -> str:
    ax1, ay1 = cpt(x1, y1)
    ax2, ay2 = cpt(x2, y2)
    dx, dy = ax2 - ax1, ay2 - ay1
    if math.hypot(dx, dy) < 1e-4:
        return ""
    ang = math.atan2(dy, dx)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1 = cpt(ax2 + head * math.cos(a1), ay2 + head * math.sin(a1))
    p2 = cpt(ax2 + head * math.cos(a2), ay2 + head * math.sin(a2))
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(ax2)} {fmt(ay2)} L {fmt(p2[0])} {fmt(p2[1])}"
    )


def batch_arrows_d(vecs: Sequence[Tuple[float, float, float, float]], head: float = 2.4) -> str:
    return " ".join(s for x1, y1, x2, y2 in vecs if (s := arrow_d(x1, y1, x2, y2, head=head)))


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    n_xticks: int = 4,
    n_yticks: int = 4,
    grid: bool = False,
    boxed: bool = False,
) -> List[str]:
    """Clean editorial L-axes (or boxed frame) with batched tick marks and optional grid."""
    els: List[str] = []
    ax0, ay0 = cpt(x0, y0)
    ax1, ay1 = cpt(x1, y1)
    if grid:
        gsegs: List[Tuple[float, float, float, float]] = []
        for i in range(1, n_yticks + 1):
            gy = ay1 - (ay1 - ay0) * i / (n_yticks + 1)
            gsegs.append((ax0 + 0.8, gy, ax1 - 0.5, gy))
        if gsegs:
            els.append(path(batch_segments_d(gsegs), fill="none", stroke=PG["tint"], sw=0.9, role="detail"))
    if boxed:
        els.append(rect(ax0, ay0, ax1 - ax0, ay1 - ay0, fill="none", stroke=PG["stroke"], sw=1.3, role="contour"))
    else:
        els.append(
            path(
                f"M {fmt(ax0)} {fmt(ay0)} L {fmt(ax0)} {fmt(ay1)} L {fmt(ax1)} {fmt(ay1)}",
                fill="none",
                stroke=PG["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    tsegs: List[Tuple[float, float, float, float]] = []
    for i in range(1, n_xticks + 1):
        tx = ax0 + (ax1 - ax0) * i / (n_xticks + 1)
        tsegs.append((tx, ay1, tx, min(111.5, ay1 + 2.5)))
    for i in range(1, n_yticks + 1):
        ty = ay1 - (ay1 - ay0) * i / (n_yticks + 1)
        tsegs.append((max(16.5, ax0 - 2.5), ty, ax0, ty))
    if tsegs:
        els.append(path(batch_segments_d(tsegs), fill="none", stroke=PG["stroke"], sw=0.95, role="detail"))
    return els


def arc_pts(
    cx: float,
    cy: float,
    r: float,
    a0_deg: float,
    a1_deg: float,
    steps: int = 16,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * i / steps)
        pts.append(cpt(cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def annular_sector_d(
    cx: float,
    cy: float,
    r_in: float,
    r_out: float,
    a0_deg: float,
    a1_deg: float,
    steps: int = 12,
) -> str:
    outer = arc_pts(cx, cy, r_out, a0_deg, a1_deg, steps=steps)
    inner = list(reversed(arc_pts(cx, cy, r_in, a0_deg, a1_deg, steps=steps)))
    return poly_d(outer + inner, closed=True)


def ellipse_pts(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    rot_deg: float = 0.0,
    steps: int = 24,
) -> List[Tuple[float, float]]:
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    pts: List[Tuple[float, float]] = []
    for i in range(steps):
        th = 2.0 * math.pi * i / steps
        lx = rx * math.cos(th)
        ly = ry * math.sin(th)
        pts.append(cpt(cx + lx * cr - ly * sr, cy + lx * sr + ly * cr))
    return pts


def cubic_ribbon_d(
    x0: float,
    y0a: float,
    y0b: float,
    x1: float,
    y1a: float,
    y1b: float,
) -> str:
    mx = 0.5 * (x0 + x1)
    return (
        f"M {fmt(cl(x0))} {fmt(cl(y0a))} "
        f"C {fmt(cl(mx))} {fmt(cl(y0a))} {fmt(cl(mx))} {fmt(cl(y1a))} {fmt(cl(x1))} {fmt(cl(y1a))} "
        f"L {fmt(cl(x1))} {fmt(cl(y1b))} "
        f"C {fmt(cl(mx))} {fmt(cl(y1b))} {fmt(cl(mx))} {fmt(cl(y0b))} {fmt(cl(x0))} {fmt(cl(y0b))} Z"
    )


def normal_pdf(x: float, mu: float = 0.0, sigma: float = 1.0) -> float:
    z = (x - mu) / max(1e-4, sigma)
    return math.exp(-0.5 * z * z) / (max(1e-4, sigma) * math.sqrt(2.0 * math.pi))


def hill_4pl(x: float, bottom: float, top: float, ic50: float, slope: float) -> float:
    z = max(-20.0, min(20.0, slope * (x - ic50)))
    return bottom + (top - bottom) / (1.0 + math.exp(z))


# ---------------------------------------------------------------------------
# 40 Scientific Data Visualization Archetype Renderers
# ---------------------------------------------------------------------------

# 01. Volcano Plot (Symmetric log2FC vs -log10p thresholds + up/down tail clusters)
def a01_volcano_plot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a01_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 19.0, 109.0, 104.0
    xc = 65.0 + cfg.get("x_shift", 0.0)
    fc_half = 11.5 + (v % 4) * 2.1 + cfg.get("fc_off", 0.0)
    y_thr = 71.0 - (v % 5) * 3.0 + cfg.get("p_off", 0.0)
    skew = cfg.get("skew", 0.0)  # >0 up-heavy, <0 down-heavy

    # Subtle shaded significance corner quadrants
    els.append(rect(x0 + 0.8, y0 + 0.8, (xc - fc_half) - x0 - 0.8, y_thr - y0 - 0.8, fill=p["tint"], stroke="none"))
    els.append(rect(xc + fc_half, y0 + 0.8, x1 - (xc + fc_half) - 0.8, y_thr - y0 - 0.8, fill=p2["tint"], stroke="none"))

    # Axes & significance dashed thresholds
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=5, n_yticks=4, grid=False))
    thr_segs = [
        (x0 + 1.0, y_thr, x1 - 1.0, y_thr),
        (xc - fc_half, y0 + 1.0, xc - fc_half, y1 - 1.0),
        (xc + fc_half, y0 + 1.0, xc + fc_half, y1 - 1.0),
    ]
    els.append(path(batch_segments_d(thr_segs), fill="none", stroke=PG["shade"], sw=1.0, dash="3 2", role="detail"))
    # Central zero-FC guide
    els.append(line(xc, y0 + 2.0, xc, y1 - 1.0, stroke=PG["base"], sw=0.9, dash="1.5 2.5", role="detail"))

    # Non-significant central volcano base cloud
    ns_pts: List[Tuple[float, float, float]] = []
    for _ in range(28 + (v % 5) * 2):
        dx = rng.gauss(0.0, 10.5)
        px = cl(xc + dx, x0 + 3.0, x1 - 3.0)
        py = cl(y1 - 3.5 - abs(dx) * 0.65 - rng.uniform(0.0, 22.0), y_thr + 2.5, y1 - 3.0)
        ns_pts.append((px, py, 1.55))
    els.append(batch_dots(ns_pts, fill=PG["base"], stroke=PG["shade"], sw=0.75))

    # Downregulated left-tail wing cluster
    n_down = max(8, int(14 - skew * 5 + (v % 3) * 2))
    down_pts: List[Tuple[float, float, float]] = []
    for i in range(n_down):
        u = (i + 0.5) / n_down
        dx = fc_half + 3.0 + (u ** 1.1) * 22.0 + rng.uniform(-2.0, 2.0)
        px = cl(xc - dx, x0 + 3.5, xc - fc_half - 2.2)
        py = cl(y_thr - 3.5 - (u ** 1.25) * (y_thr - y0 - 9.0) + rng.uniform(-3.0, 3.0), y0 + 4.0, y_thr - 2.5)
        down_pts.append((px, py, 2.05 if i >= n_down - 2 else 1.75))
    els.append(batch_dots(down_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))

    # Upregulated right-tail wing cluster
    n_up = max(8, int(14 + skew * 5 + ((v + 1) % 3) * 2))
    up_pts: List[Tuple[float, float, float]] = []
    for i in range(n_up):
        u = (i + 0.5) / n_up
        dx = fc_half + 3.0 + (u ** 1.1) * 22.0 + rng.uniform(-2.0, 2.0)
        px = cl(xc + dx, xc + fc_half + 2.2, x1 - 3.5)
        py = cl(y_thr - 3.5 - (u ** 1.25) * (y_thr - y0 - 9.0) + rng.uniform(-3.0, 3.0), y0 + 4.0, y_thr - 2.5)
        up_pts.append((px, py, 2.05 if i >= n_up - 2 else 1.75))
    els.append(batch_dots(up_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.85))

    # Top-hit highlight rings & optional leader ticks
    top_l = min(down_pts, key=lambda t: t[1])
    top_r = min(up_pts, key=lambda t: t[1])
    els.append(circle(top_l[0], top_l[1], 4.0, fill="none", stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(circle(top_r[0], top_r[1], 4.0, fill="none", stroke=p2["stroke"], sw=1.1, role="contour"))
    # Short callout marker lines (text-free editorial annotation glyphs)
    els.append(line(top_l[0] + 4.2, top_l[1] - 1.5, cl(top_l[0] + 11.5), top_l[1] - 1.5, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(line(top_r[0] - 4.2, top_r[1] - 1.5, cl(top_r[0] - 11.5), top_r[1] - 1.5, stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


# 02. MA (Mean-Average) Dispersion Plot
def a02_ma_dispersion_plot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a02_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    ym = 62.0 + cfg.get("bias", 0.0)
    fc_band = 10.0 + (v % 4) * 1.8

    # Trumpet variance envelope (wide at low mean expression, tight at high expression)
    top_env: List[Tuple[float, float]] = []
    bot_env: List[Tuple[float, float]] = []
    for k in range(15):
        u = k / 14.0
        gx = x0 + 3.0 + u * (x1 - x0 - 6.0)
        spread = 22.0 * math.exp(-1.9 * u) + 5.5 + (v % 3) * 1.2
        top_env.append((gx, cl(ym - spread, y0 + 4.0, ym - 3.0)))
        bot_env.append((gx, cl(ym + spread, ym + 3.0, y1 - 4.0)))
    els.append(path(poly_d(top_env + list(reversed(bot_env)), closed=True), fill=PG["tint"], stroke="none"))

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False))
    # Zero logFC midline + fold-change threshold bands
    els.append(line(x0 + 1.0, ym, x1 - 1.0, ym, stroke=PG["stroke"], sw=1.25, role="contour"))
    els.append(
        path(
            batch_segments_d([(x0 + 1.0, ym - fc_band, x1 - 1.0, ym - fc_band), (x0 + 1.0, ym + fc_band, x1 - 1.0, ym + fc_band)]),
            fill="none",
            stroke=PG["shade"],
            sw=0.95,
            dash="3 2",
            role="detail",
        )
    )

    # Background non-DE scatter points concentrated along trumpet
    bg_pts: List[Tuple[float, float, float]] = []
    for _ in range(36 + (v % 4) * 3):
        u = rng.random() ** 0.85
        px = x0 + 4.0 + u * (x1 - x0 - 8.0)
        sig = 12.0 * math.exp(-1.8 * u) + 3.2
        py = cl(ym + rng.gauss(0.0, sig), ym - fc_band + 1.8, ym + fc_band - 1.8)
        bg_pts.append((px, py, 1.55))
    els.append(batch_dots(bg_pts, fill=PG["base"], stroke=PG["shade"], sw=0.75))

    # Significant up & down wing features at moderate-to-high mean expression
    up_pts: List[Tuple[float, float, float]] = []
    dn_pts: List[Tuple[float, float, float]] = []
    for i in range(11 + (v % 3) * 2):
        u = 0.18 + 0.78 * rng.random()
        px = x0 + 4.0 + u * (x1 - x0 - 8.0)
        py_u = cl(ym - fc_band - 3.0 - rng.uniform(0.0, 21.0 * (0.4 + 0.6 * u)), y0 + 3.5, ym - fc_band - 2.2)
        up_pts.append((px, py_u, 1.9))
    for i in range(10 + ((v + 1) % 3) * 2):
        u = 0.18 + 0.78 * rng.random()
        px = x0 + 4.0 + u * (x1 - x0 - 8.0)
        py_d = cl(ym + fc_band + 3.0 + rng.uniform(0.0, 21.0 * (0.4 + 0.6 * u)), ym + fc_band + 2.2, y1 - 3.5)
        dn_pts.append((px, py_d, 1.9))
    els.append(batch_dots(up_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    els.append(batch_dots(dn_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))

    # Optional LOESS bias / shrinkage drift trendline
    drift = cfg.get("drift", 0.0)
    trend_pts = [
        (x0 + 4.0 + (k / 10.0) * (x1 - x0 - 8.0), cl(ym + drift * math.sin(math.pi * (k / 10.0) + v * 0.25), y0 + 12.0, y1 - 12.0))
        for k in range(11)
    ]
    els.append(path(smooth_d(trend_pts), fill="none", stroke=p3["stroke"], sw=1.3, role="contour"))
    return els


# 03. Manhattan GWAS Chromosome Skyline + Significance Threshold Line
def a03_manhattan_gwas(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a03_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 20.0, 20.0, 110.0, 103.0
    n_chr = cfg.get("n_chr", 8 + (v % 3) * 2)  # 8, 10, or 12 chromosome blocks
    y_gws = 44.0 + (v % 4) * 2.5
    y_sug = y_gws + 15.0

    # Alternating chromosome background bands
    chr_w = (x1 - x0 - 4.0) / n_chr
    band_boxes = [(x0 + 2.0 + c * chr_w, y0 + 1.0, chr_w, y1 - y0 - 2.0) for c in range(0, n_chr, 2)]
    els.append(path(batch_rects_d(band_boxes), fill=PG["tint"], stroke="none"))

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=min(6, n_chr), n_yticks=4, grid=False))
    # Genome-wide significance (5e-8) and suggestive (1e-5) dashed lines
    els.append(line(x0 + 1.0, y_gws, x1 - 1.0, y_gws, stroke=p2["stroke"], sw=1.2, dash="3.5 2", role="contour"))
    els.append(line(x0 + 1.0, y_sug, x1 - 1.0, y_sug, stroke=PG["shade"], sw=0.95, dash="2 2.5", role="detail"))

    # Select 2–4 sentinel GWAS peak chromosomes
    n_peaks = cfg.get("n_peaks", 2 + (v % 3))
    peak_chrs = sorted(rng.sample(range(n_chr), min(n_peaks, n_chr)))
    even_pts: List[Tuple[float, float, float]] = []
    odd_pts: List[Tuple[float, float, float]] = []
    hit_pts: List[Tuple[float, float, float]] = []
    peak_tops: List[Tuple[float, float]] = []

    for c in range(n_chr):
        cx_l = x0 + 2.5 + c * chr_w
        cx_r = cx_l + chr_w - 1.0
        target = even_pts if c % 2 == 0 else odd_pts
        # Background baseline dots across chromosome
        for _ in range(5):
            px = rng.uniform(cx_l + 0.8, cx_r - 0.8)
            py = y1 - 3.0 - rng.uniform(0.0, 26.0)
            target.append((px, py, 1.4))
        # Stacked skyscraper LD tower on sentinel chromosomes
        if c in peak_chrs:
            px_peak = 0.5 * (cx_l + cx_r) + rng.uniform(-1.5, 1.5)
            top_y = y0 + 5.0 + rng.uniform(0.0, 14.0)
            peak_tops.append((px_peak, top_y))
            for k in range(6):
                frac = k / 5.0
                py = y1 - 16.0 - frac * (y1 - 16.0 - top_y)
                jx = rng.uniform(-1.8, 1.8) * (1.0 - 0.65 * frac)
                if py <= y_gws:
                    hit_pts.append((px_peak + jx, py, 2.0 if k == 5 else 1.7))
                else:
                    target.append((px_peak + jx, py, 1.55))

    els.append(batch_dots(even_pts, fill=p["base"], stroke=p["stroke"], sw=0.75))
    els.append(batch_dots(odd_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.75))
    if hit_pts:
        els.append(batch_dots(hit_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="contour"))

    # Highlight diamond / ring on lead SNPs above threshold
    for px, py in peak_tops[:3]:
        els.append(circle(px, py, 3.6, fill="none", stroke=p2["stroke"], sw=1.15, role="contour"))
    return els


# 04. Q-Q (Quantile-Quantile) Genomic Inflation Curve with CI Ribbon
def a04_qq_genomic_inflation(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    W, H = x1 - x0, y1 - y0
    inflation = cfg.get("inflation", 0.08 + (v % 5) * 0.045)
    lift_start = cfg.get("lift_start", 0.42 + (v % 4) * 0.07)
    heavy_tail = cfg.get("heavy_tail", 0.25 + (v % 3) * 0.12)
    # Distinct sample-size CI width, diagonal slope scale & empirical quantile grid per variant
    slope_frac = 0.68 + (v % 5) * 0.032
    ci_scale = 0.72 + ((v // 5) % 5) * 0.16
    n_pts = 16 + (v % 5) * 2
    tail_exp = 1.45 + ((v * 3) % 5) * 0.22

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True))

    # 95% pointwise Beta CI ribbon widening smoothly along the diagonal null line
    upper_ci: List[Tuple[float, float]] = []
    lower_ci: List[Tuple[float, float]] = []
    n_s = 18
    for i in range(n_s + 1):
        u = i / n_s
        ex = x0 + 3.0 + u * (W - 6.0)
        ey = y1 - 3.0 - u * (H * slope_frac)
        band = (1.5 + 7.5 * (u ** 1.45)) * ci_scale
        upper_ci.append(cpt(ex, max(y0 + 3.0, ey - band)))
        lower_ci.append(cpt(ex, min(y1 - 2.0, ey + band * 0.72)))
    els.append(path(poly_d(upper_ci + list(reversed(lower_ci)), closed=True), fill=p["tint"], stroke="none"))
    els.append(path(poly_d(upper_ci), fill="none", stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))
    els.append(path(poly_d(lower_ci), fill="none", stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))

    # Diagonal null expectation line y = x
    els.append(line(x0 + 3.0, y1 - 3.0, x1 - 3.0, y1 - 3.0 - H * slope_frac, stroke=PG["stroke"], sw=1.25, dash="4 2.5", role="detail"))

    # Observed ordered quantiles peeling above null & CI envelope
    obs_norm: List[Tuple[float, float, float]] = []
    obs_sig: List[Tuple[float, float, float]] = []
    curve_pts: List[Tuple[float, float]] = []
    rng = rng_for(f"a04_{v}")
    for i in range(n_pts):
        u = (i + 0.5) / n_pts
        ex = x0 + 3.0 + u * (W - 6.0)
        ey_null = y1 - 3.0 - u * (H * slope_frac)
        infl_shift = inflation * u * 26.0
        tail_shift = 0.0 if u < lift_start else heavy_tail * (((u - lift_start) / (1.0 - lift_start)) ** tail_exp) * 34.0
        empirical_wave = math.sin(u * math.pi * 2.0 + v * 0.7) * 1.6 * u + rng.uniform(-0.8, 0.8) * u
        oy = cl(ey_null - infl_shift - tail_shift - empirical_wave, y0 + 4.0, y1 - 3.0)
        curve_pts.append((ex, oy))
        if u >= lift_start + 0.14:
            obs_sig.append((ex, oy, 2.05))
        else:
            obs_norm.append((ex, oy, 1.65))

    els.append(path(smooth_d(curve_pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots(obs_norm, fill=p["base"], stroke=p["stroke"], sw=0.85))
    if obs_sig:
        els.append(batch_dots(obs_sig, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="contour"))
        els.append(circle(obs_sig[-1][0], obs_sig[-1][1], 4.2, fill="none", stroke=p2["stroke"], sw=1.1, role="contour"))
    return els


# 05. Kaplan-Meier Survival Curves with Censor Tick Marks & Risk-Band Shading
def a05_kaplan_meier_survival(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    W, H = x1 - x0 - 4.0, y1 - y0 - 6.0
    n_arms = cfg.get("arms", 2 if v % 3 != 2 else 3)
    cross = cfg.get("crossing", False)

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=5, n_yticks=4, grid=True))

    def step_poly(drops: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
        pts = [(x0 + 1.5, y0 + 4.0)]
        cur_y = y0 + 4.0
        for u, surv in drops:
            nx = x0 + 1.5 + u * W
            ny = y1 - 2.0 - surv * (H - 2.0)
            pts.append((nx, cur_y))
            pts.append((nx, ny))
            cur_y = ny
        pts.append((x1 - 2.0, cur_y))
        return pts

    # Arm 1 & Arm 2 event schedules with distinct hazard profiles & step timing per variant
    rng = rng_for(f"a05_{v}_{n_arms}_{cross}")
    t1 = sorted(rng.uniform(0.08 + 0.16 * k, 0.21 + 0.16 * k) for k in range(5))
    t2 = sorted(rng.uniform(0.07 + 0.16 * k, 0.20 + 0.16 * k) for k in range(5))
    s1_end = 0.44 + (v % 5) * 0.065 + rng.uniform(-0.02, 0.02)
    s2_end = 0.12 + ((v // 5) % 5) * 0.045 + rng.uniform(-0.02, 0.02)
    arm1_drops = []
    cur1 = 1.0
    for k, u in enumerate(t1):
        step_d = (1.0 - s1_end) * (0.14 + 0.12 * rng.random())
        cur1 = max(s1_end, cur1 - step_d) if k < 4 else s1_end
        arm1_drops.append((u, cur1))
    if cross:
        arm2_drops = [
            (t2[0], cl(0.95 - rng.uniform(0.01, 0.04), 0.88, 0.98)),
            (t2[1], cl(0.87 - rng.uniform(0.01, 0.06), 0.78, 0.94)),
            (t2[2], cl(0.68 - rng.uniform(0.02, 0.08), 0.56, 0.78)),
            (t2[3], cl(0.45 - rng.uniform(0.02, 0.08), 0.32, 0.56)),
            (t2[4], cl(0.24 - rng.uniform(0.02, 0.08), 0.12, 0.36)),
        ]
    else:
        arm2_drops = []
        cur2 = 1.0
        for k, u in enumerate(t2):
            step_d = (1.0 - s2_end) * (0.16 + 0.10 * rng.random())
            cur2 = max(s2_end, cur2 - step_d) if k < 4 else s2_end
            arm2_drops.append((u, cur2))

    arms = [(arm1_drops, p), (arm2_drops, p2)]
    if n_arms == 3:
        t3 = sorted(rng.uniform(0.09 + 0.16 * k, 0.22 + 0.16 * k) for k in range(5))
        s3_end = 0.5 * (s1_end + s2_end) + rng.uniform(-0.04, 0.04)
        arm3_drops = []
        cur3 = 1.0
        for k, u in enumerate(t3):
            cur3 = max(s3_end, cur3 - (1.0 - s3_end) * (0.15 + 0.10 * rng.random())) if k < 4 else s3_end
            arm3_drops.append((u, cur3))
        arms.append((arm3_drops, p3))

    # Draw 95% CI risk-band envelopes around primary two arms
    for idx_a, (drops, pal) in enumerate(arms[:2]):
        spts = step_poly(drops)
        band = 4.2 + idx_a * 0.6
        top_b = [(x, cl(y - band, y0 + 2.0, y1 - 3.0)) for x, y in spts]
        bot_b = [(x, cl(y + band, y0 + 2.0, y1 - 2.0)) for x, y in reversed(spts)]
        els.append(path(poly_d(top_b + bot_b, closed=True), fill=pal["tint"], stroke="none"))

    # Median survival dashed 50% line
    y_med = y1 - 2.0 - 0.50 * (H - 2.0)
    els.append(line(x0 + 1.0, y_med, x1 - 2.0, y_med, stroke=PG["shade"], sw=0.95, dash="3 2", role="detail"))

    # Step curves + right-censoring vertical tick marks
    for idx_a, (drops, pal) in enumerate(arms):
        spts = step_poly(drops)
        els.append(path(poly_d(spts), fill="none", stroke=pal["stroke"], sw=1.5, role="contour"))
        ticks: List[Tuple[float, float, float, float]] = []
        for k in range(1, len(spts) - 1, 2):
            mx = 0.5 * (spts[k][0] + spts[k + 1][0])
            my = spts[k][1]
            if k + 2 < len(spts):
                mx = 0.5 * (spts[k + 1][0] + spts[k + 2][0])
                my = spts[k + 1][1]
            ticks.append((mx, my - 2.6, mx, my + 2.6))
        els.append(path(batch_segments_d(ticks), fill="none", stroke=pal["stroke"], sw=1.1, role="detail"))
    return els


# 06. Forest Plot (Meta-Analysis Odds-Ratio Squares + 95% CI Whiskers + Summary Diamond)
def a06_forest_meta_analysis(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a06_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 19.0, 108.0, 105.0
    x_null = 58.0 + cfg.get("null_shift", 0.0)
    n_studies = cfg.get("n_studies", 6 + (v % 3))
    favor_right = cfg.get("favor_right", (v % 2 == 0))

    # Bottom x-axis & vertical line of no effect (OR/HR = 1)
    els.append(line(x0, y1 - 8.0, x1, y1 - 8.0, stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(line(x_null, y0 + 2.0, x_null, y1 - 8.0, stroke=PG["stroke"], sw=1.15, dash="3 2", role="detail"))

    # Horizontal divider above pooled summary diamond
    y_div = y1 - 24.0
    els.append(line(x0, y_div, x1, y_div, stroke=PG["base"], sw=1.0, role="detail"))

    # Individual study rows: 95% CI whiskers + weight-proportional squares
    whiskers: List[Tuple[float, float, float, float]] = []
    sq_boxes_p: List[Tuple[float, float, float, float]] = []
    sq_boxes_p2: List[Tuple[float, float, float, float]] = []
    eff_xs: List[float] = []
    row_span = (y_div - y0 - 10.0) / max(1, n_studies - 1)
    direction = 1.0 if favor_right else -1.0

    for i in range(n_studies):
        ry = y0 + 6.0 + i * row_span
        # Study row stub on far left
        whiskers.append((x0, ry, x0 + 9.0, ry))
        eff = x_null + direction * rng.uniform(5.0, 22.0) + rng.uniform(-5.0, 5.0)
        eff = cl(eff, x0 + 18.0, x1 - 12.0)
        eff_xs.append(eff)
        half_ci = rng.uniform(6.5, 16.5)
        lo_x = cl(eff - half_ci, x0 + 12.0, eff - 3.0)
        hi_x = cl(eff + half_ci, eff + 3.0, x1 - 2.0)
        whiskers.append((lo_x, ry, hi_x, ry))
        whiskers.append((lo_x, ry - 2.0, lo_x, ry + 2.0))
        whiskers.append((hi_x, ry - 2.0, hi_x, ry + 2.0))
        sz = 3.8 + (i % 3) * 1.4
        crosses_null = (lo_x <= x_null <= hi_x)
        box = (eff - 0.5 * sz, ry - 0.5 * sz, sz, sz)
        if crosses_null:
            sq_boxes_p2.append(box)
        else:
            sq_boxes_p.append(box)

    els.append(path(batch_segments_d(whiskers), fill="none", stroke=PG["stroke"], sw=1.1, role="detail"))
    if sq_boxes_p:
        els.append(path(batch_rects_d(sq_boxes_p), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    if sq_boxes_p2:
        els.append(path(batch_rects_d(sq_boxes_p2), fill=p3["tint"], stroke=p3["stroke"], sw=1.05, role="contour"))

    # Pooled summary effect diamond + vertical pooled dashed projection
    pool_x = sum(eff_xs) / len(eff_xs)
    pool_y = y_div + 8.5
    d_hw = 8.5 + (v % 3) * 1.5
    d_hh = 4.6
    els.append(line(pool_x, y0 + 3.0, pool_x, pool_y - d_hh, stroke=p2["base"], sw=0.95, dash="2 2", role="detail"))
    diamond = [
        cpt(pool_x - d_hw, pool_y),
        cpt(pool_x, pool_y - d_hh),
        cpt(pool_x + d_hw, pool_y),
        cpt(pool_x, pool_y + d_hh),
    ]
    els.append(polygon(diamond, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    # Axis tick marks along bottom
    ticks = [(x0 + 12.0 + k * 21.0, y1 - 8.0, x0 + 12.0 + k * 21.0, y1 - 5.2) for k in range(5)]
    els.append(path(batch_segments_d(ticks), fill="none", stroke=PG["stroke"], sw=0.95, role="detail"))
    return els


# 07. Bland-Altman Agreement Bias / Limits of Agreement (LoA) Plot
def a07_bland_altman_agreement(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a07_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    y_zero = 62.0
    bias = cfg.get("bias", -4.0 + (v % 5) * 2.2)
    y_mean = y_zero + bias
    loa = 18.0 + (v % 4) * 2.4
    y_up = cl(y_mean - loa, y0 + 8.0, y_mean - 10.0)
    y_dn = cl(y_mean + loa, y_mean + 10.0, y1 - 8.0)
    prop_slope = cfg.get("prop_slope", 0.0)

    # Shaded ±1.96 SD limits-of-agreement corridor
    els.append(rect(x0 + 1.0, y_up, x1 - x0 - 2.0, y_dn - y_up, fill=p["tint"], stroke="none"))
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False))

    # Zero-difference faint line, solid mean bias line, dashed ±1.96 SD LoA lines
    els.append(line(x0 + 1.0, y_zero, x1 - 1.0, y_zero, stroke=PG["base"], sw=0.95, dash="1.5 2", role="detail"))
    els.append(line(x0 + 1.0, y_mean, x1 - 1.0, y_mean, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(
        path(
            batch_segments_d([(x0 + 1.0, y_up, x1 - 1.0, y_up), (x0 + 1.0, y_dn, x1 - 1.0, y_dn)]),
            fill="none",
            stroke=p2["stroke"],
            sw=1.2,
            dash="4 2.5",
            role="contour",
        )
    )

    # Scattered paired measurement differences (inliers + 2-3 outside-LoA outliers)
    in_pts: List[Tuple[float, float, float]] = []
    out_pts: List[Tuple[float, float, float]] = []
    for _ in range(28 + (v % 4) * 2):
        u = rng.uniform(0.05, 0.95)
        px = x0 + 3.0 + u * (x1 - x0 - 6.0)
        py = y_mean + prop_slope * (u - 0.5) * 26.0 + rng.gauss(0.0, loa * 0.44)
        py = cl(py, y0 + 3.5, y1 - 3.5)
        if py < y_up - 1.0 or py > y_dn + 1.0:
            out_pts.append((px, py, 2.2))
        else:
            in_pts.append((px, py, 1.85))
    # Guarantee at least 2 clear outlier dots outside LoA for diagnostic richness
    if len(out_pts) < 2:
        out_pts.append((x0 + 26.0 + (v % 4) * 8.0, max(y0 + 3.5, y_up - 4.5), 2.2))
        out_pts.append((x1 - 22.0 - (v % 3) * 6.0, min(y1 - 3.5, y_dn + 4.5), 2.2))

    els.append(batch_dots(in_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
    els.append(batch_dots(out_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="contour"))
    # Mean CI bracket on right edge
    els.append(path(batch_segments_d([(x1 - 3.0, y_mean - 4.0, x1 - 3.0, y_mean + 4.0)]), fill="none", stroke=p3["stroke"], sw=1.3, role="detail"))
    return els


# 08. ROC AUC Curve with Baseline Diagonal & Operating Point
def a08_roc_auc_curve(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 106.0, 104.0
    W, H = x1 - x0, y1 - y0
    k1 = cfg.get("k1", 0.14 + (v % 5) * 0.045)  # smaller = higher AUC
    k2 = cfg.get("k2", 0.38 + (v % 4) * 0.06)
    n_curves = cfg.get("n_curves", 2 if v % 3 != 2 else 3)

    def roc_pts(exp_k: float) -> List[Tuple[float, float]]:
        pts = []
        for i in range(19):
            fpr = i / 18.0
            tpr = fpr ** exp_k
            pts.append((x0 + fpr * W, y1 - tpr * H))
        return pts

    c1 = roc_pts(k1)
    c2 = roc_pts(k2)
    # Shaded AUC under primary curve
    auc_poly = c1 + [(x1, y1), (x0, y1)]
    els.append(path(poly_d(auc_poly, closed=True), fill=p["tint"], stroke="none"))

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True, boxed=True))
    # Random classifier baseline diagonal
    els.append(line(x0, y1, x1, y0, stroke=PG["shade"], sw=1.15, dash="3.5 2.5", role="detail"))

    # Secondary & optional tertiary comparator curves
    els.append(path(smooth_d(c2), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    if n_curves >= 3:
        c3 = roc_pts(min(0.82, k2 + 0.22))
        els.append(path(smooth_d(c3), fill="none", stroke=p3["stroke"], sw=1.25, dash="4 2", role="detail"))

    # Primary high-AUC curve
    els.append(path(smooth_d(c1), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Optimal Youden-J knee point + perpendicular drop guides
    best_pt = max(c1[1:-1], key=lambda pt: (y1 - pt[1]) / H - (pt[0] - x0) / W)
    els.append(
        path(
            batch_segments_d([(best_pt[0], best_pt[1], best_pt[0], y1), (x0, best_pt[1], best_pt[0], best_pt[1])]),
            fill="none",
            stroke=p["shade"],
            sw=0.9,
            dash="2 2",
            role="detail",
        )
    )
    els.append(circle(best_pt[0], best_pt[1], 3.4, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    # Compact legend swatches in bottom-right corner
    els.append(rect(x1 - 24.0, y1 - 19.0, 20.0, 15.0, rx=2.0, fill=PG["tint"], stroke=PG["base"], sw=0.9, role="detail"))
    els.append(line(x1 - 21.0, y1 - 14.0, x1 - 7.0, y1 - 14.0, stroke=p["stroke"], sw=1.45, role="detail"))
    els.append(line(x1 - 21.0, y1 - 9.0, x1 - 7.0, y1 - 9.0, stroke=p2["stroke"], sw=1.3, role="detail"))
    return els


# 09. Precision-Recall (PR-AUC) Curve with Prevalence Baseline & F1 Iso-Contours
def a09_precision_recall_curve(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 106.0, 104.0
    W, H = x1 - x0, y1 - y0
    prev = cl(cfg.get("prevalence", 0.14) + ((v % 5) - 2) * 0.025, 0.06, 0.32)
    y_base = y1 - prev * H
    pow1 = cl(cfg.get("pow1", 3.4) + ((v // 5) - 2) * 0.32, 2.5, 5.6)
    pow2 = cl(cfg.get("pow2", 1.7) + (((v * 2) % 5) - 2) * 0.18, 1.15, 2.7)
    gamma1 = 0.70 + (v % 4) * 0.11

    def pr_pts(pw: float, gm: float) -> List[Tuple[float, float]]:
        pts = []
        for i in range(19):
            rec = i / 18.0
            prec = prev + (1.0 - prev) * (1.0 - rec ** pw) ** gm
            pts.append((x0 + rec * W, y1 - prec * H))
        return pts

    c1 = pr_pts(pow1, gamma1)
    c2 = pr_pts(pow2, 0.88)
    els.append(path(poly_d(c1 + [(x1, y_base), (x0, y_base)], closed=True), fill=p["tint"], stroke="none"))
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False, boxed=True))

    # F1 iso-contour arcs (F1 = 0.4, 0.7)
    for f1_val in (0.45, 0.72):
        fpts = []
        for k in range(12):
            rec = f1_val * 0.52 + (1.0 - f1_val * 0.52) * (k / 11.0)
            denom = 2.0 * rec - f1_val
            if denom > 0.05:
                prec = (f1_val * rec) / denom
                if 0.04 <= prec <= 0.99:
                    fpts.append((x0 + rec * W, y1 - prec * H))
        if len(fpts) >= 3:
            els.append(path(smooth_d(fpts), fill="none", stroke=PG["base"], sw=0.85, dash="2 2.5", role="detail"))

    # Horizontal class-prevalence no-skill baseline
    els.append(line(x0, y_base, x1, y_base, stroke=PG["stroke"], sw=1.15, dash="3.5 2", role="detail"))
    els.append(path(smooth_d(c2), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(path(smooth_d(c1), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Max-F1 operating point on primary PR curve
    best = max(c1[2:-2], key=lambda pt: (2.0 * ((pt[0] - x0) / W) * ((y1 - pt[1]) / H)) / max(1e-4, ((pt[0] - x0) / W) + ((y1 - pt[1]) / H)))
    els.append(circle(best[0], best[1], 3.3, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
    return els


# 10. Waterfall Tumor-Response Bar Chart (RECIST +20% / -30% Cutoffs)
def a10_waterfall_tumor_response(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 19.0, 109.0, 105.0
    y_zero = 52.0 + cfg.get("zero_off", 0.0) + ((v % 5) - 2) * 1.9
    n_bars = cfg.get("n_bars", 14 + (v % 4) * 2)  # 14, 16, 18, 20 patients
    resp_rate = cl(cfg.get("resp_rate", 0.48 + (v % 5) * 0.07) + ((v // 5) - 2) * 0.025, 0.22, 0.84)
    pd_exp = 1.15 + (v % 4) * 0.22
    pr_exp = 0.95 + ((v // 3) % 4) * 0.18

    # Sorted descending tumor burden % change: +60% (left) to -95% (right)
    vals: List[float] = []
    for i in range(n_bars):
        u = i / max(1, n_bars - 1)
        # Sigmoidal / linear sorted response profile
        if u < (1.0 - resp_rate):
            t = u / max(0.08, 1.0 - resp_rate)
            val = (0.52 + (v % 3) * 0.06) * ((1.0 - t) ** pd_exp) - 0.12 * t
        else:
            t = (u - (1.0 - resp_rate)) / max(0.08, resp_rate)
            val = -0.14 - (0.76 + ((v + 1) % 3) * 0.06) * (t ** pr_exp)
        vals.append(val)
    vals.sort(reverse=True)

    # Axes frame (left y-axis + zero baseline)
    els.append(line(x0, y0, x0, y1, stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(line(x0, y_zero, x1, y_zero, stroke=PG["stroke"], sw=1.3, role="contour"))

    # RECIST dashed cutoffs: +20% PD (above) and -30% PR (below)
    y_pd = cl(y_zero - 10.5, y0 + 5.0, y_zero - 5.0)
    y_pr = cl(y_zero + 15.5, y_zero + 7.0, y1 - 12.0)
    els.append(
        path(
            batch_segments_d([(x0 + 1.0, y_pd, x1, y_pd), (x0 + 1.0, y_pr, x1, y_pr)]),
            fill="none",
            stroke=PG["shade"],
            sw=1.0,
            dash="3 2",
            role="detail",
        )
    )

    # Batch bars by response category: PD (>+20%), SD (-30%..+20%), PR/CR (<-30%)
    bw = (x1 - x0 - 4.0) / n_bars
    gap = max(0.9, bw * 0.18)
    pd_boxes: List[Tuple[float, float, float, float]] = []
    sd_boxes: List[Tuple[float, float, float, float]] = []
    pr_boxes: List[Tuple[float, float, float, float]] = []
    cr_stars: List[Tuple[float, float, float]] = []

    for i, val in enumerate(vals):
        bx = x0 + 2.5 + i * bw
        w = max(1.6, bw - gap)
        if val >= 0.0:
            h = min(y_zero - y0 - 2.0, val * 50.0)
            box = (bx, y_zero - h, w, max(1.2, h))
        else:
            h = min(y1 - y_zero - 3.0, (-val) * 50.0)
            box = (bx, y_zero, w, max(1.2, h))
        if val >= 0.20:
            pd_boxes.append(box)
        elif val <= -0.30:
            pr_boxes.append(box)
            if val <= -0.82:
                cr_stars.append((bx + 0.5 * w, cl(y_zero + h + 3.0, y_zero + 8.0, y1 - 2.5), 1.6))
        else:
            sd_boxes.append(box)

    if pd_boxes:
        els.append(path(batch_rects_d(pd_boxes), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="contour"))
    if sd_boxes:
        els.append(path(batch_rects_d(sd_boxes), fill=PG["tint"], stroke=PG["stroke"], sw=0.9, role="contour"))
    if pr_boxes:
        els.append(path(batch_rects_d(pr_boxes), fill=p["base"], stroke=p["stroke"], sw=0.9, role="contour"))
    if cr_stars:
        els.append(batch_dots(cr_stars, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    # Y-axis ticks
    yt = [(x0 - 2.4, y0 + 6.0 + k * 21.0, x0, y0 + 6.0 + k * 21.0) for k in range(5)]
    els.append(path(batch_segments_d(yt), fill="none", stroke=PG["stroke"], sw=0.95, role="detail"))
    return els


# 11. Swimmer Patient-Trajectory Timeline Chart
def a11_swimmer_patient_trajectory(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a11_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    n_lanes = cfg.get("n_lanes", 7 + (v % 3))  # 7, 8, or 9 patient lanes
    lane_h = (y1 - y0 - 8.0) / n_lanes
    bar_h = max(3.6, lane_h * 0.54)

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=5, n_yticks=0, grid=False))
    # Vertical clinical milestone landmark (e.g., 12-month assessment)
    x_land = x0 + 36.0 + (v % 4) * 5.0
    els.append(line(x_land, y0 + 1.0, x_land, y1 - 1.0, stroke=PG["shade"], sw=1.0, dash="3 2", role="detail"))

    # Generate sorted descending duration lanes
    durs = sorted([rng.uniform(22.0, 76.0) for _ in range(n_lanes)], reverse=True)
    arm_a_boxes: List[Tuple[float, float, float, float]] = []
    arm_b_boxes: List[Tuple[float, float, float, float]] = []
    onset_pts: List[Tuple[float, float, float]] = []
    prog_pts: List[Tuple[float, float, float]] = []
    ongoing_arrows: List[Tuple[float, float, float, float]] = []

    for i, dur in enumerate(durs):
        cy = y0 + 4.5 + (i + 0.5) * lane_h
        box = (x0 + 1.2, cy - 0.5 * bar_h, dur, bar_h)
        if i % 3 == 0:
            arm_b_boxes.append(box)
        else:
            arm_a_boxes.append(box)
        # Response onset marker inside lane
        if dur > 34.0:
            onset_pts.append((x0 + 1.2 + dur * rng.uniform(0.24, 0.45), cy, 2.25))
        # Ongoing censored arrowhead vs progression/off-study dot
        if i < (3 + (v % 2)) and dur > 48.0:
            ongoing_arrows.append((x0 + 1.2 + dur + 0.8, cy, min(x1 - 1.5, x0 + 1.2 + dur + 8.0), cy))
        else:
            prog_pts.append((x0 + 1.2 + dur - 2.0, cy, 2.1))

    if arm_a_boxes:
        els.append(path(batch_rects_d(arm_a_boxes), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="contour"))
    if arm_b_boxes:
        els.append(path(batch_rects_d(arm_b_boxes), fill=p3["tint"], stroke=p3["stroke"], sw=1.0, role="contour"))
    if onset_pts:
        els.append(batch_dots(onset_pts, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
    if prog_pts:
        els.append(batch_dots(prog_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="contour"))
    if ongoing_arrows:
        els.append(path(batch_arrows_d(ongoing_arrows, head=3.2), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# 12. OncoPrint Mutation Tile Grid with Marginal Bar Histograms
def a12_oncoprint_mutation_grid(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a12_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    # Main grid region + top TMB bar histogram + right gene-frequency bar histogram
    gx0, gy0, gx1, gy1 = 20.0, 38.0, 90.0, 106.0
    n_cols = cfg.get("n_cols", 10 + (v % 3) * 2)  # 10, 12, or 14 samples
    n_rows = cfg.get("n_rows", 6 + (v % 2))        # 6 or 7 driver genes
    cw = (gx1 - gx0) / n_cols
    rh = (gy1 - gy0) / n_rows

    # Generate mutually-exclusive / sorted OncoPrint matrix (0=WT, 1=missense, 2=truncating, 3=CNA amp)
    mat = [[0] * n_cols for _ in range(n_rows)]
    col_counts = [0] * n_cols
    row_counts = [0] * n_rows
    for r in range(n_rows):
        prob = max(0.14, 0.72 - r * 0.11 + (v % 3) * 0.04)
        for c in range(n_cols):
            # Sort bias: higher mutation density toward left columns
            eff_p = prob * (1.28 - 0.65 * (c / max(1, n_cols - 1)))
            if rng.random() < eff_p:
                mtype = 1 if rng.random() < 0.56 else (2 if rng.random() < 0.6 else 3)
                mat[r][c] = mtype
                col_counts[c] += 1
                row_counts[r] += 1

    wt_boxes: List[Tuple[float, float, float, float]] = []
    mis_boxes: List[Tuple[float, float, float, float]] = []
    tru_boxes: List[Tuple[float, float, float, float]] = []
    amp_boxes: List[Tuple[float, float, float, float]] = []

    for r in range(n_rows):
        for c in range(n_cols):
            x = gx0 + c * cw + 0.7
            y = gy0 + r * rh + 0.9
            w = max(1.8, cw - 1.4)
            h = max(3.0, rh - 1.8)
            wt_boxes.append((x, y, w, h))
            m = mat[r][c]
            if m == 1:
                mis_boxes.append((x, y, w, h))
            elif m == 2:
                # Truncating mutation inner horizontal bar glyph
                tru_boxes.append((x + 0.3, y + 0.32 * h, max(1.0, w - 0.6), max(1.4, 0.36 * h)))
            elif m == 3:
                # Amplification / deletion nested tall stripe
                amp_boxes.append((x + 0.15 * w, y + 0.1 * h, max(1.0, 0.7 * w), max(1.8, 0.8 * h)))

    els.append(path(batch_rects_d(wt_boxes), fill=PG["tint"], stroke="none"))
    if mis_boxes:
        els.append(path(batch_rects_d(mis_boxes), fill=p["base"], stroke=p["stroke"], sw=0.8, role="contour"))
    if amp_boxes:
        els.append(path(batch_rects_d(amp_boxes), fill=p2["base"], stroke=p2["stroke"], sw=0.8, role="contour"))
    if tru_boxes:
        els.append(path(batch_rects_d(tru_boxes), fill=p3["stroke"], stroke="none"))

    # Top marginal TMB bar histogram
    max_cc = max(1, max(col_counts))
    top_bars: List[Tuple[float, float, float, float]] = []
    for c in range(n_cols):
        bh = 2.0 + (col_counts[c] / max_cc) * 14.5
        top_bars.append((gx0 + c * cw + 0.8, gy0 - 3.0 - bh, max(1.6, cw - 1.6), bh))
    els.append(path(batch_rects_d(top_bars), fill=PG["base"], stroke=PG["stroke"], sw=0.8, role="detail"))
    els.append(line(gx0, gy0 - 3.0, gx1, gy0 - 3.0, stroke=PG["stroke"], sw=1.1, role="contour"))

    # Right marginal gene mutation-frequency horizontal bar histogram
    max_rc = max(1, max(row_counts))
    right_bars: List[Tuple[float, float, float, float]] = []
    for r in range(n_rows):
        bw = 2.5 + (row_counts[r] / max_rc) * 14.0
        right_bars.append((gx1 + 3.0, gy0 + r * rh + 1.4, bw, max(2.2, rh - 2.8)))
    els.append(path(batch_rects_d(right_bars), fill=p["shade"], stroke=p["stroke"], sw=0.8, role="detail"))
    els.append(line(gx1 + 3.0, gy0, gx1 + 3.0, gy1, stroke=PG["stroke"], sw=1.1, role="contour"))
    return els


# 13. UpSet Set-Intersection Matrix + Connected Dot Plot
def a13_upset_intersection_plot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Top intersection bar chart [42..108, 19..60], bottom dot matrix [42..108, 66..104], left set-size bars [18..38, 66..104]
    n_sets = cfg.get("n_sets", 4 if v % 3 != 2 else 5)
    n_cols = cfg.get("n_cols", 7 + (v % 3))
    mx0, mx1 = 43.0, 108.0
    my0, my1 = 67.0, 104.0
    by0, by1 = 20.0, 61.0

    # Define realistic descending intersection counts & membership masks
    rng = rng_for(f"a13_{v}_{n_sets}")
    masks: List[Tuple[int, List[int]]] = []
    seen_m: set[Tuple[int, ...]] = set()
    # Always include full intersection and pairwise/single sets
    base_patterns = [
        [1] * n_sets,
        [1 if i < 2 else 0 for i in range(n_sets)],
        [1 if i in (0, 2) else 0 for i in range(n_sets)],
        [1 if i == 0 else 0 for i in range(n_sets)],
        [1 if i == 1 else 0 for i in range(n_sets)],
        [1 if i >= n_sets - 2 else 0 for i in range(n_sets)],
        [1 if i in (0, 1, 2) else 0 for i in range(n_sets)],
        [1 if i == 2 else 0 for i in range(n_sets)],
        [1 if i in (1, 3 % n_sets) else 0 for i in range(n_sets)],
    ]
    for pat in base_patterns:
        tp = tuple(pat)
        if tp not in seen_m and sum(pat) > 0:
            seen_m.add(tp)
            masks.append((rng.randint(14, 96), pat))
        if len(masks) >= n_cols:
            break
    masks.sort(key=lambda t: t[0], reverse=True)

    # Alternating row shading in dot matrix
    rh = (my1 - my0) / n_sets
    cw = (mx1 - mx0) / n_cols
    stripe_boxes = [(mx0 - 1.0, my0 + r * rh, mx1 - mx0 + 2.0, rh) for r in range(0, n_sets, 2)]
    els.append(path(batch_rects_d(stripe_boxes), fill=PG["tint"], stroke="none"))

    # Top vertical intersection-size bars
    max_cnt = max(m[0] for m in masks)
    els.append(path(f"M {fmt(mx0 - 1.0)} {fmt(by0)} L {fmt(mx0 - 1.0)} {fmt(by1)} L {fmt(mx1)} {fmt(by1)}", fill="none", stroke=PG["stroke"], sw=1.25, role="contour"))
    bar_boxes_hi: List[Tuple[float, float, float, float]] = []
    bar_boxes_std: List[Tuple[float, float, float, float]] = []
    active_dots: List[Tuple[float, float, float]] = []
    inactive_dots: List[Tuple[float, float, float]] = []
    spines: List[Tuple[float, float, float, float]] = []

    for c, (cnt, pat) in enumerate(masks):
        cx = mx0 + (c + 0.5) * cw
        bh = max(4.0, (cnt / max_cnt) * (by1 - by0 - 4.0))
        bw = max(3.2, cw * 0.58)
        box = (cx - 0.5 * bw, by1 - bh, bw, bh)
        if sum(pat) == n_sets or c == 0:
            bar_boxes_hi.append(box)
        else:
            bar_boxes_std.append(box)

        active_ys: List[float] = []
        for r in range(n_sets):
            cy = my0 + (r + 0.5) * rh
            if pat[r]:
                active_dots.append((cx, cy, 2.5))
                active_ys.append(cy)
            else:
                inactive_dots.append((cx, cy, 1.9))
        if len(active_ys) >= 2:
            spines.append((cx, min(active_ys), cx, max(active_ys)))

    if bar_boxes_std:
        els.append(path(batch_rects_d(bar_boxes_std), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
    if bar_boxes_hi:
        els.append(path(batch_rects_d(bar_boxes_hi), fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
    if inactive_dots:
        els.append(batch_dots(inactive_dots, fill=PG["base"], stroke="none"))
    if spines:
        els.append(path(batch_segments_d(spines), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    if active_dots:
        els.append(batch_dots(active_dots, fill=p["stroke"], stroke=p["stroke"], sw=0.85, role="contour"))

    # Left horizontal set-size bars (growing leftward from x=38)
    set_sizes = [sum(cnt for cnt, pat in masks if pat[r]) for r in range(n_sets)]
    max_s = max(1, max(set_sizes))
    left_bars: List[Tuple[float, float, float, float]] = []
    for r in range(n_sets):
        cy = my0 + (r + 0.5) * rh
        bw = 4.0 + (set_sizes[r] / max_s) * 15.5
        bh = max(2.6, rh * 0.52)
        left_bars.append((38.0 - bw, cy - 0.5 * bh, bw, bh))
    els.append(line(38.0, my0, 38.0, my1, stroke=PG["stroke"], sw=1.2, role="contour"))
    els.append(path(batch_rects_d(left_bars), fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="contour"))
    return els


# 14. Venn / Euler 2-Way & 3-Way Area-Proportional Overlap Diagrams
def a14_venn_euler_diagram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", ("venn3", "venn2", "euler_nested", "euler_asym")[v % 4])

    def lens_poly(c1: Tuple[float, float, float], c2: Tuple[float, float, float]) -> List[Tuple[float, float]]:
        # Exact geometric intersection polygon of two circles (cx, cy, r)
        x1, y1, r1 = c1
        x2, y2, r2 = c2
        d = math.hypot(x2 - x1, y2 - y1)
        if d >= r1 + r2 - 0.5 or d <= abs(r1 - r2) + 0.5:
            return []
        a = (r1 * r1 - r2 * r2 + d * d) / (2.0 * d)
        h = math.sqrt(max(0.0, r1 * r1 - a * a))
        xm = x1 + a * (x2 - x1) / d
        ym = y1 + a * (y2 - y1) / d
        rx = -(y2 - y1) * (h / d)
        ry = (x2 - x1) * (h / d)
        p_top = (xm + rx, ym + ry)
        p_bot = (xm - rx, ym - ry)

        def short_arc(cx: float, cy: float, r: float, pa: Tuple[float, float], pb: Tuple[float, float], toward: Tuple[float, float]) -> List[Tuple[float, float]]:
            a0 = math.degrees(math.atan2(pa[1] - cy, pa[0] - cx))
            a1 = math.degrees(math.atan2(pb[1] - cy, pb[0] - cx))
            diff = (a1 - a0) % 360.0
            cand1 = a0 + 0.5 * diff
            cand2 = a0 - 0.5 * (360.0 - diff)
            m1 = (cx + r * math.cos(math.radians(cand1)), cy + r * math.sin(math.radians(cand1)))
            m2 = (cx + r * math.cos(math.radians(cand2)), cy + r * math.sin(math.radians(cand2)))
            d1 = math.hypot(m1[0] - toward[0], m1[1] - toward[1])
            d2 = math.hypot(m2[0] - toward[0], m2[1] - toward[1])
            if d1 <= d2:
                return arc_pts(cx, cy, r, a0, a0 + diff, steps=12)
            return arc_pts(cx, cy, r, a0, a0 - (360.0 - diff), steps=12)

        arc1 = short_arc(x1, y1, r1, p_top, p_bot, (x2, y2))
        arc2 = short_arc(x2, y2, r2, p_bot, p_top, (x1, y1))
        return arc1 + arc2[1:]

    if mode == "venn2":
        r1 = 26.0 + (v % 7) * 0.85
        r2 = 23.0 + ((v * 3 + 2) % 7) * 0.90
        sep = 21.0 + (v % 9) * 1.45
        c1 = (64.0 - 0.48 * sep, 64.0 + ((v % 5) - 2) * 0.9, r1)
        c2 = (64.0 + 0.52 * sep, 64.0 - ((v % 5) - 2) * 0.9, r2)
        els.append(circle(c1[0], c1[1], c1[2], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(c2[0], c2[1], c2[2], fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        lp = lens_poly(c1, c2)
        if lp:
            els.append(path(poly_d(lp, closed=True), fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="detail"))
        # Re-stroke outer contours crisply on top + center count markers
        els.append(circle(c1[0], c1[1], c1[2], fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(c2[0], c2[1], c2[2], fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(c1[0] - r1 * 0.42, c1[1], 2.5, fill=p["stroke"], stroke="none"))
        els.append(circle(c2[0] + r2 * 0.42, c2[1], 2.5, fill=p2["stroke"], stroke="none"))
        els.append(circle(0.5 * (c1[0] + c2[0]), 64.0, 2.8, fill=PG["tint"], stroke=p3["stroke"], sw=1.0, role="detail"))
    elif mode == "euler_nested":
        # Area-proportional nested Euler hierarchy (superset -> subset -> core overlap)
        r_big = 39.5 - (v % 6) * 0.75
        r_mid = 23.0 + (v % 7) * 0.85
        r_sm = 11.5 + ((v * 2 + 1) % 6) * 0.75
        off_x = 6.0 + (v % 7) * 0.95
        off_y = -5.0 + (v % 5) * 2.2
        sat_y = 28.0 + (v % 7) * 2.1
        els.append(circle(60.0, 64.0, r_big, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(60.0, 64.0, r_big - 4.0, fill="none", stroke=p["base"], sw=0.85, role="detail"))
        els.append(circle(60.0 + off_x, 64.0 + off_y, r_mid, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(circle(60.0 + off_x + 4.0, 64.0 + off_y + 1.8, r_sm, fill=p3["base"], stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(circle(60.0 + off_x + 4.0, 64.0 + off_y + 1.8, r_sm * 0.42, fill=p3["tint"], stroke=p3["stroke"], sw=0.95, role="detail"))
        # Detached minor satellite set + dotted bridge + cardinality dots (9 primitives total)
        els.append(circle(25.5, sat_y, 7.2, fill=PG["tint"], stroke=PG["stroke"], sw=1.2, role="contour"))
        els.append(circle(25.5, sat_y, 2.4, fill=PG["base"], stroke="none"))
        els.append(line(32.8, sat_y + 1.0, 41.0, sat_y + 7.5, stroke=PG["shade"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(batch_dots([(37.0, 64.0, 2.2), (60.0 + off_x - 10.5, 64.0 + off_y, 2.2)], fill=PG["stroke"], stroke="none"))
    else:
        # 3-way Venn or asymmetric area-proportional Euler triangle
        asym = (mode == "euler_asym")
        r1 = 22.0 + (v % 7) * 1.15
        r2 = (18.2 if asym else 21.5) + ((v * 2 + 1) % 7) * 1.05
        r3 = (20.2 if asym else 21.5) + ((v * 3 + 2) % 7) * 1.05
        rad = 12.8 + (v % 8) * 1.05
        rot = math.radians(((v % 9) - 4) * 6.5)
        def _rot(dx: float, dy: float) -> Tuple[float, float]:
            return (64.0 + dx * math.cos(rot) - dy * math.sin(rot), 64.0 + dx * math.sin(rot) + dy * math.cos(rot))
        p1 = _rot(0.0, -rad)
        p2c = _rot(-rad * 0.92, rad * 0.62)
        p3c = _rot(rad * 0.92, rad * 0.62)
        c1 = (p1[0], p1[1], r1)
        c2 = (p2c[0], p2c[1], r2)
        c3 = (p3c[0], p3c[1], r3)
        els.append(circle(c1[0], c1[1], c1[2], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(c2[0], c2[1], c2[2], fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(circle(c3[0], c3[1], c3[2], fill=p3["tint"], stroke=p3["stroke"], sw=1.4, role="contour"))
        for ca, cb, col in ((c1, c2, p["base"]), (c2, c3, p2["base"]), (c1, c3, p3["base"])):
            lp = lens_poly(ca, cb)
            if lp:
                els.append(path(poly_d(lp, closed=True), fill=col, stroke="none"))
        # Central triple-intersection marker & clean outer strokes
        els.append(circle(64.0, 64.0 + 1.2, 6.2, fill=PG["tint"], stroke=PG["stroke"], sw=1.15, role="contour"))
        els.append(circle(c1[0], c1[1], c1[2], fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(c2[0], c2[1], c2[2], fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(c3[0], c3[1], c3[2], fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
    return els


# 15. Sankey / Alluvial Flow Diagram Ribbons
def a15_sankey_alluvial_flow(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_cols = cfg.get("cols", 3 if v % 3 != 2 else 4)
    col_xs = [20.0, 60.0, 100.0] if n_cols == 3 else [19.0, 46.0, 74.0, 101.0]
    nw = 7.5
    rng = rng_for(f"a15_{v}_{n_cols}")

    # Create 3 nodes per column with clean vertical partitions summing to ~80 px
    col_nodes: List[List[Tuple[float, float]]] = []
    for c in range(n_cols):
        weights = [rng.uniform(0.22, 0.45) for _ in range(3)]
        tot = sum(weights)
        hs = [w / tot * 74.0 for w in weights]
        y_cur = 22.0
        nodes = []
        for h in hs:
            nodes.append((y_cur, y_cur + h))
            y_cur += h + 5.0
        col_nodes.append(nodes)

    pals = (p, p2, p3)
    # Draw smooth cubic-Bezier alluvial ribbons between consecutive columns
    for c in range(n_cols - 1):
        src_nodes = col_nodes[c]
        dst_nodes = col_nodes[c + 1]
        src_off = [y0 for y0, _ in src_nodes]
        dst_off = [y0 for y0, _ in dst_nodes]
        # Connect each source node to 2 target nodes (primary straight + secondary cross)
        for si, (sy0, sy1) in enumerate(src_nodes):
            sh = sy1 - sy0
            t1 = si
            t2 = (si + 1 + (v % 2)) % 3
            frac = 0.62 + (v % 3) * 0.06
            for ti, fr in ((t1, frac), (t2, 1.0 - frac)):
                w_src = sh * fr
                # Proportionally consume target slot without overflowing
                dst_rem = dst_nodes[ti][1] - dst_off[ti]
                w_dst = min(dst_rem, max(2.2, w_src * 0.85))
                if w_dst < 1.8:
                    continue
                d = cubic_ribbon_d(
                    col_xs[c] + nw,
                    src_off[si],
                    src_off[si] + w_src,
                    col_xs[c + 1],
                    dst_off[ti],
                    dst_off[ti] + w_dst,
                )
                pal_r = pals[si % 3]
                els.append(path(d, fill=pal_r["tint"], stroke=pal_r["base"], sw=0.9, role="detail"))
                src_off[si] += w_src
                dst_off[ti] += w_dst

    # Crisp vertical node blocks on top
    for c in range(n_cols):
        for ni, (ny0, ny1) in enumerate(col_nodes[c]):
            pal_n = pals[(ni + (0 if c == 0 else (c % 2))) % 3]
            els.append(rect(col_xs[c], ny0, nw, ny1 - ny0, rx=1.8, fill=pal_n["base"], stroke=pal_n["stroke"], sw=1.2, role="contour"))
    return els


# 16. Chord Circular Interaction Ribbons
def a16_chord_interaction_ribbons(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cx, cy = 64.0, 64.0
    r_out = 43.0
    r_in = 36.5
    n_sec = cfg.get("n_sectors", 5 + (v % 3))  # 5, 6, or 7 sectors
    rot0 = (v * 17) % 360
    gap = 6.0
    span = (360.0 - n_sec * gap) / n_sec
    pals = (p, p2, p3, PG)

    sec_ranges: List[Tuple[float, float]] = []
    for i in range(n_sec):
        a0 = rot0 + i * (span + gap)
        a1 = a0 + span
        sec_ranges.append((a0, a1))

    # Draw inward quadratic-Bezier chord ribbons linking pairs of sectors
    n_chords = min(7, n_sec + 1)
    for k in range(n_chords):
        i = k % n_sec
        j = (i + 2 + (k % max(1, n_sec - 3))) % n_sec
        if i == j:
            continue
        ai0, ai1 = sec_ranges[i]
        aj0, aj1 = sec_ranges[j]
        w_ang = min(span * 0.42, 11.0 + (k % 3) * 3.0)
        ia = ai0 + 0.18 * span + (k % 2) * (0.25 * span)
        ib = min(ai1 - 2.0, ia + w_ang)
        ja = aj0 + 0.18 * span + ((k + 1) % 2) * (0.25 * span)
        jb = min(aj1 - 2.0, ja + w_ang * 0.85)
        p_ia = cpt(cx + r_in * math.cos(math.radians(ia)), cy + r_in * math.sin(math.radians(ia)))
        p_ib = cpt(cx + r_in * math.cos(math.radians(ib)), cy + r_in * math.sin(math.radians(ib)))
        p_ja = cpt(cx + r_in * math.cos(math.radians(ja)), cy + r_in * math.sin(math.radians(ja)))
        p_jb = cpt(cx + r_in * math.cos(math.radians(jb)), cy + r_in * math.sin(math.radians(jb)))
        arc_i = arc_pts(cx, cy, r_in, ia, ib, steps=5)
        arc_j = arc_pts(cx, cy, r_in, ja, jb, steps=5)
        pull = 0.14 + (k % 3) * 0.05
        qx = cx + (p_ia[0] + p_ja[0] - 2.0 * cx) * pull
        qy = cy + (p_ia[1] + p_ja[1] - 2.0 * cy) * pull
        d_parts = [f"M {fmt(arc_i[0][0])} {fmt(arc_i[0][1])}"]
        d_parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in arc_i[1:])
        d_parts.append(f"Q {fmt(cl(qx))} {fmt(cl(qy))} {fmt(arc_j[0][0])} {fmt(arc_j[0][1])}")
        d_parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in arc_j[1:])
        d_parts.append(f"Q {fmt(cl(cx))} {fmt(cl(cy))} {fmt(arc_i[0][0])} {fmt(arc_i[0][1])} Z")
        pal_c = pals[i % 3]
        els.append(path(" ".join(d_parts), fill=pal_c["tint"], stroke=pal_c["base"], sw=0.9, role="detail"))

    # Outer ideogram/sector arc blocks on top
    for i, (a0, a1) in enumerate(sec_ranges):
        pal_s = pals[i % len(pals)]
        els.append(path(annular_sector_d(cx, cy, r_in, r_out, a0, a1, steps=10), fill=pal_s["base"], stroke=pal_s["stroke"], sw=1.25, role="contour"))
    return els


# 17. Circos Genomic Track Rings (Ideogram + Scatter/Histogram + Link Chords)
def a17_circos_genomic_rings(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a17_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    cx, cy = 64.0, 64.0
    n_chr = cfg.get("n_chr", 6 + (v % 3))  # 6, 7, or 8 ideogram chromosomes
    gap = 4.5
    span = (360.0 - n_chr * gap) / n_chr
    rot0 = -90.0 + (v * 13) % 60
    pals = (p, p2, p3, PG)

    # Outer chromosome ideogram ring (r=38..44)
    for i in range(n_chr):
        a0 = rot0 + i * (span + gap)
        a1 = a0 + span
        pal_c = pals[i % len(pals)]
        els.append(path(annular_sector_d(cx, cy, 38.5, 44.0, a0, a1, steps=9), fill=pal_c["base"], stroke=pal_c["stroke"], sw=1.15, role="contour"))

    # Concentric track baseline rings (r=34.5 scatter track, r=26.5 histogram track)
    els.append(circle(cx, cy, 34.5, fill="none", stroke=PG["base"], sw=0.85, role="detail"))
    els.append(circle(cx, cy, 26.5, fill=PG["tint"], stroke=PG["base"], sw=0.85, role="detail"))
    els.append(circle(cx, cy, 21.0, fill="none", stroke=PG["shade"], sw=0.9, role="detail"))

    # Radial histogram ticks on track 2 (r=26.5..33.5)
    hist_segs: List[Tuple[float, float, float, float]] = []
    scatter_pts: List[Tuple[float, float, float]] = []
    for k in range(36):
        ang = math.radians(rot0 + k * 10.0)
        amp = 2.0 + rng.uniform(0.5, 5.8)
        hist_segs.append((cx + 26.8 * math.cos(ang), cy + 26.8 * math.sin(ang), cx + (26.8 + amp) * math.cos(ang), cy + (26.8 + amp) * math.sin(ang)))
        if k % 2 == 0:
            rr = 31.0 + rng.uniform(0.0, 5.2)
            scatter_pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang), 1.35))
    els.append(path(batch_segments_d(hist_segs), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(batch_dots(scatter_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.75))

    # Innermost structural-variant / translocation link chords (inside r=20.5)
    n_links = 5 + (v % 3)
    for k in range(n_links):
        a1 = math.radians(rot0 + rng.uniform(0, 360))
        a2 = a1 + math.radians(rng.uniform(75.0, 210.0))
        x1, y1 = cx + 20.5 * math.cos(a1), cy + 20.5 * math.sin(a1)
        x2, y2 = cx + 20.5 * math.cos(a2), cy + 20.5 * math.sin(a2)
        pal_l = p2 if k < 2 else p
        els.append(
            path(
                f"M {fmt(cl(x1))} {fmt(cl(y1))} Q {fmt(cx)} {fmt(cy)} {fmt(cl(x2))} {fmt(cl(y2))}",
                fill="none",
                stroke=pal_l["stroke"],
                sw=1.25 if k < 2 else 1.0,
                role="contour" if k < 2 else "detail",
            )
        )
    return els


# 18. Clustered Hierarchical Heatmap + Top & Left Dendrograms
def a18_clustered_heatmap_dendrogram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a18_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    # Matrix box [36..108, 36..108], top dendrogram [36..108, 18..33], left dendrogram [18..33, 36..108]
    gx0, gy0, gx1, gy1 = 37.0, 37.0, 108.0, 108.0
    n_r = cfg.get("rows", 6 + (v % 2))
    n_c = cfg.get("cols", 6 + ((v + 1) % 2))
    cw = (gx1 - gx0) / n_c
    rh = (gy1 - gy0) / n_r

    # 4-level diverging color buckets: strong low (p.base), mild low (p.tint), mild high (p2.tint), strong high (p2.base)
    b_lo2: List[Tuple[float, float, float, float]] = []
    b_lo1: List[Tuple[float, float, float, float]] = []
    b_hi1: List[Tuple[float, float, float, float]] = []
    b_hi2: List[Tuple[float, float, float, float]] = []

    split_r = n_r // 2
    split_c = n_c // 2
    invert = (v % 2 == 1)
    for r in range(n_r):
        for c in range(n_c):
            same_block = (r < split_r) == (c < split_c)
            val = (1.0 if same_block else -1.0) * (-1.0 if invert else 1.0) + rng.uniform(-0.65, 0.65)
            box = (gx0 + c * cw + 0.45, gy0 + r * rh + 0.45, cw - 0.9, rh - 0.9)
            if val >= 0.55:
                b_hi2.append(box)
            elif val >= 0.0:
                b_hi1.append(box)
            elif val >= -0.55:
                b_lo1.append(box)
            else:
                b_lo2.append(box)

    if b_lo2:
        els.append(path(batch_rects_d(b_lo2), fill=p["base"], stroke="none"))
    if b_lo1:
        els.append(path(batch_rects_d(b_lo1), fill=p["tint"], stroke="none"))
    if b_hi1:
        els.append(path(batch_rects_d(b_hi1), fill=p2["tint"], stroke="none"))
    if b_hi2:
        els.append(path(batch_rects_d(b_hi2), fill=p2["base"], stroke="none"))
    # Clean outer matrix border
    els.append(rect(gx0, gy0, gx1 - gx0, gy1 - gy0, fill="none", stroke=PG["stroke"], sw=1.25, role="contour"))

    # Top orthogonal hierarchical dendrogram tree
    def top_dendro_segs(xs: List[float], y_bot: float, y_top: float) -> List[Tuple[float, float, float, float]]:
        segs: List[Tuple[float, float, float, float]] = []
        # Pairwise leaf merges
        mids: List[Tuple[float, float]] = []
        i = 0
        while i < len(xs):
            if i + 1 < len(xs):
                yh = y_bot - 5.5 - (i % 3) * 1.8
                segs.extend([(xs[i], y_bot, xs[i], yh), (xs[i + 1], y_bot, xs[i + 1], yh), (xs[i], yh, xs[i + 1], yh)])
                mids.append((0.5 * (xs[i] + xs[i + 1]), yh))
                i += 2
            else:
                mids.append((xs[i], y_bot))
                i += 1
        # Merge intermediate pairs toward root
        lvl = 1
        while len(mids) > 1:
            nxt: List[Tuple[float, float]] = []
            j = 0
            while j < len(mids):
                if j + 1 < len(mids):
                    (x_a, y_a), (x_b, y_b) = mids[j], mids[j + 1]
                    yh = max(y_top, min(y_a, y_b) - 4.2 - lvl * 0.8)
                    segs.extend([(x_a, y_a, x_a, yh), (x_b, y_b, x_b, yh), (x_a, yh, x_b, yh)])
                    nxt.append((0.5 * (x_a + x_b), yh))
                    j += 2
                else:
                    nxt.append(mids[j])
                    j += 1
            mids = nxt
            lvl += 1
        return segs

    col_centers = [gx0 + (c + 0.5) * cw for c in range(n_c)]
    row_centers = [gy0 + (r + 0.5) * rh for r in range(n_r)]
    t_segs = top_dendro_segs(col_centers, gy0 - 1.5, 18.0)
    # Left dendrogram by transposing top dendrogram coordinates
    l_raw = top_dendro_segs(row_centers, gx0 - 1.5, 18.0)
    l_segs = [(y1, x1, y2, x2) for (x1, y1, x2, y2) in l_raw]
    els.append(path(batch_segments_d(t_segs), fill="none", stroke=PG["stroke"], sw=1.15, role="contour"))
    els.append(path(batch_segments_d(l_segs), fill="none", stroke=PG["stroke"], sw=1.15, role="contour"))
    # Top cluster color annotation strip
    els.append(rect(gx0, gy0 - 4.2, split_c * cw - 0.5, 2.5, fill=p["shade"], stroke="none"))
    els.append(rect(gx0 + split_c * cw + 0.5, gy0 - 4.2, (n_c - split_c) * cw - 0.5, 2.5, fill=p2["shade"], stroke="none"))
    return els


# 19. Single-Cell Dot Plot (Expression Magnitude Fill + Percent-Expressed Radius Sizing)
def a19_single_cell_dotplot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a19_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    gx0, gy0, gx1, gy1 = 22.0, 20.0, 96.0, 94.0
    n_r = cfg.get("rows", 5 + (v % 2))  # cell types
    n_c = cfg.get("cols", 6 + ((v + 1) % 2))  # marker genes
    cw = (gx1 - gx0) / n_c
    rh = (gy1 - gy0) / n_r

    # Subtle grid lines + outer frame
    gsegs: List[Tuple[float, float, float, float]] = []
    for r in range(n_r):
        cy = gy0 + (r + 0.5) * rh
        gsegs.append((gx0, cy, gx1, cy))
    for c in range(n_c):
        cx = gx0 + (c + 0.5) * cw
        gsegs.append((cx, gy0, cx, gy1))
    els.append(path(batch_segments_d(gsegs), fill="none", stroke=PG["tint"], sw=0.85, role="detail"))
    els.append(rect(gx0, gy0, gx1 - gx0, gy1 - gy0, fill="none", stroke=PG["stroke"], sw=1.25, role="contour"))

    # 3 expression intensity tiers: high (p2.base), medium (p.base), low (p.tint)
    hi_dots: List[Tuple[float, float, float]] = []
    md_dots: List[Tuple[float, float, float]] = []
    lo_dots: List[Tuple[float, float, float]] = []

    max_r = min(cw, rh) * 0.40
    for r in range(n_r):
        for c in range(n_c):
            cx = gx0 + (c + 0.5) * cw
            cy = gy0 + (r + 0.5) * rh
            # Diagonal marker enrichment signature (each cell type expresses its marker block)
            diag_dist = abs((r / max(1, n_r - 1)) - (c / max(1, n_c - 1)))
            if diag_dist < 0.22:
                rad = max_r * rng.uniform(0.76, 0.98)
                hi_dots.append((cx, cy, rad))
            elif diag_dist < 0.45 and rng.random() < 0.65:
                rad = max_r * rng.uniform(0.45, 0.72)
                md_dots.append((cx, cy, rad))
            else:
                rad = max_r * rng.uniform(0.20, 0.42)
                lo_dots.append((cx, cy, rad))

    if lo_dots:
        els.append(batch_dots(lo_dots, fill=p["tint"], stroke=p["base"], sw=0.8))
    if md_dots:
        els.append(batch_dots(md_dots, fill=p["base"], stroke=p["stroke"], sw=0.9))
    if hi_dots:
        els.append(batch_dots(hi_dots, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))

    # Right compact percent-expressed size legend (3 nested/stacked dots) & bottom expression bar
    lx = 104.5
    els.append(circle(lx, 32.0, 2.0, fill=PG["tint"], stroke=PG["stroke"], sw=0.9, role="detail"))
    els.append(circle(lx, 44.0, 3.6, fill=PG["base"], stroke=PG["stroke"], sw=0.95, role="detail"))
    els.append(circle(lx, 59.0, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
    # Bottom 3-step expression colorbar strip
    els.append(rect(28.0, 102.0, 20.0, 5.0, rx=1.2, fill=p["tint"], stroke=PG["stroke"], sw=0.85, role="detail"))
    els.append(rect(48.0, 102.0, 20.0, 5.0, rx=1.2, fill=p["base"], stroke=PG["stroke"], sw=0.85, role="detail"))
    els.append(rect(68.0, 102.0, 20.0, 5.0, rx=1.2, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


# 20. Split Violin + Jittered Swarm / Beeswarm Plot
def a20_split_violin_swarm(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a20_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    n_groups = cfg.get("groups", 2 if v % 3 == 0 else 3)
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=n_groups, n_yticks=4, grid=True))

    span = (x1 - x0 - 8.0) / n_groups
    max_hw = min(14.5, span * 0.42)
    swarm_l: List[Tuple[float, float, float]] = []
    swarm_r: List[Tuple[float, float, float]] = []
    iqr_segs: List[Tuple[float, float, float, float]] = []
    med_dots: List[Tuple[float, float, float]] = []

    for g in range(n_groups):
        gx = x0 + 4.0 + (g + 0.5) * span
        # Left condition KDE (possibly bimodal) & Right condition shifted KDE
        mu_l = 0.42 + (g % 2) * 0.14 + (v % 3) * 0.04
        mu_r = 0.60 - (g % 2) * 0.12 + ((v + 1) % 3) * 0.04
        left_pts: List[Tuple[float, float]] = [(gx, y1 - 5.0)]
        right_pts: List[Tuple[float, float]] = [(gx, y1 - 5.0)]
        for k in range(17):
            u = k / 16.0
            py = y1 - 5.0 - u * (y1 - y0 - 10.0)
            dl = normal_pdf(u, mu_l, 0.16) + 0.35 * normal_pdf(u, cl(mu_l + 0.25, 0.15, 0.85), 0.11)
            dr = normal_pdf(u, mu_r, 0.15) + 0.25 * normal_pdf(u, cl(mu_r - 0.22, 0.15, 0.85), 0.10)
            wl = min(max_hw, dl * max_hw * 0.36)
            wr = min(max_hw, dr * max_hw * 0.36)
            left_pts.append((gx - wl, py))
            right_pts.append((gx + wr, py))
        left_pts.append((gx, y0 + 5.0))
        right_pts.append((gx, y0 + 5.0))

        els.append(path(poly_d(left_pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(poly_d(right_pts, closed=True), fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))

        # Center quartile bars + medians
        yl_m = y1 - 5.0 - mu_l * (y1 - y0 - 10.0)
        yr_m = y1 - 5.0 - mu_r * (y1 - y0 - 10.0)
        iqr_segs.append((gx - 1.6, yl_m - 9.0, gx - 1.6, yl_m + 9.0))
        iqr_segs.append((gx + 1.6, yr_m - 9.0, gx + 1.6, yr_m + 9.0))
        med_dots.append((gx - 1.6, yl_m, 1.85))
        med_dots.append((gx + 1.6, yr_m, 1.85))

        # Jittered swarm dots nestled inside each half-violin
        for _ in range(5):
            ul = cl(rng.gauss(mu_l, 0.14), 0.10, 0.90)
            ur = cl(rng.gauss(mu_r, 0.14), 0.10, 0.90)
            swarm_l.append((gx - rng.uniform(2.5, max_hw * 0.62), y1 - 5.0 - ul * (y1 - y0 - 10.0), 1.35))
            swarm_r.append((gx + rng.uniform(2.5, max_hw * 0.62), y1 - 5.0 - ur * (y1 - y0 - 10.0), 1.35))

    els.append(path(batch_segments_d(iqr_segs), fill="none", stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(batch_dots(swarm_l, fill=p["base"], stroke=p["stroke"], sw=0.7))
    els.append(batch_dots(swarm_r, fill=p2["base"], stroke=p2["stroke"], sw=0.7))
    els.append(batch_dots(med_dots, fill=p3["base"], stroke=PG["stroke"], sw=0.85, role="contour"))
    return els


# 21. Raincloud Plot (Half-Violin Density + IQR Boxplot + Raw Dot Strip)
def a21_raincloud_plot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a21_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    n_groups = cfg.get("groups", 2 if v % 3 == 0 else 3)
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=n_groups, grid=False))

    pals = (p, p2, p3)
    lane_h = (y1 - y0 - 6.0) / n_groups
    W = x1 - x0 - 8.0

    for g in range(n_groups):
        pal = pals[g % 3]
        base_y = y0 + 4.0 + (g + 0.54) * lane_h
        mu = 0.36 + g * 0.16 + ((v % 4) - 1.5) * 0.04
        sig = 0.12 + (g % 2) * 0.03
        cloud_h = lane_h * 0.44

        # Top half-violin density "cloud"
        cpts: List[Tuple[float, float]] = [(x0 + 4.0, base_y)]
        for k in range(19):
            u = k / 18.0
            px = x0 + 4.0 + u * W
            dens = normal_pdf(u, mu, sig) + 0.25 * normal_pdf(u, cl(mu + 0.18, 0.15, 0.88), sig * 0.8)
            h = min(cloud_h, dens * cloud_h * 0.34)
            cpts.append((px, base_y - h))
        cpts.append((x1 - 4.0, base_y))
        els.append(path(poly_d(cpts, closed=True), fill=pal["tint"], stroke=pal["stroke"], sw=1.2, role="contour"))

        # Compact horizontal IQR boxplot + whiskers just beneath baseline
        box_y = base_y + 2.2
        box_h = max(3.0, lane_h * 0.13)
        q1 = x0 + 4.0 + cl(mu - 0.11, 0.08, 0.72) * W
        q3 = x0 + 4.0 + cl(mu + 0.12, 0.24, 0.90) * W
        xm = x0 + 4.0 + cl(mu, 0.16, 0.82) * W
        w_lo = max(x0 + 5.0, q1 - 11.0)
        w_hi = min(x1 - 5.0, q3 + 12.0)
        els.append(
            path(
                batch_segments_d([
                    (w_lo, box_y + 0.5 * box_h, q1, box_y + 0.5 * box_h),
                    (q3, box_y + 0.5 * box_h, w_hi, box_y + 0.5 * box_h),
                    (xm, box_y, xm, box_y + box_h),
                ]),
                fill="none",
                stroke=pal["stroke"],
                sw=1.15,
                role="detail",
            )
        )
        els.append(rect(q1, box_y, max(4.0, q3 - q1), box_h, rx=1.0, fill=pal["base"], stroke=pal["stroke"], sw=1.05, role="contour"))

        # Raw jittered "rain" dot strip underneath boxplot
        rain_y = box_y + box_h + 2.6
        rain_pts: List[Tuple[float, float, float]] = []
        for _ in range(11):
            ux = cl(rng.gauss(mu, sig), 0.06, 0.94)
            px = x0 + 4.0 + ux * W
            py = cl(rain_y + rng.uniform(0.0, max(2.2, lane_h * 0.20)), box_y + box_h + 1.5, y1 - 3.0)
            rain_pts.append((px, py, 1.35))
        els.append(batch_dots(rain_pts, fill=pal["base"], stroke=pal["stroke"], sw=0.7))
    return els


# 22. Ridgeline / Joyplot Stacked Density Waves
def a22_ridgeline_joyplot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 20.0, 21.0, 108.0, 104.0
    n_ridges = cfg.get("ridges", 5 + (v % 2))  # 5 or 6 overlapping ridges
    W = x1 - x0
    step_y = (y1 - y0 - 18.0) / max(1, n_ridges - 1)
    pals = (p, p2, p3)
    bimodal = cfg.get("bimodal", (v % 3 == 1))
    shift_dir = 1.0 if (v % 2 == 0) else -1.0

    # Bottom x-axis baseline with ticks
    els.append(line(x0, y1, x1, y1, stroke=PG["stroke"], sw=1.3, role="contour"))
    xt = [(x0 + (k + 1) * W / 5.0, y1, x0 + (k + 1) * W / 5.0, y1 + 2.4) for k in range(4)]
    els.append(path(batch_segments_d(xt), fill="none", stroke=PG["stroke"], sw=0.95, role="detail"))

    # Draw from top ridge downward so foreground ridges cleanly occlude background crests
    for r in range(n_ridges):
        by = y0 + 18.0 + r * step_y
        pal = pals[r % 3] if cfg.get("multi_pal", True) else p
        frac = r / max(1, n_ridges - 1)
        mu1 = cl(0.50 + shift_dir * (frac - 0.5) * (0.36 + (v % 7) * 0.025) + ((v - 12.0) * 0.008), 0.18, 0.82)
        sig1 = 0.085 + ((r + v) % 5) * 0.011
        amp = 18.0 + ((r + v) % 4) * 1.45

        pts: List[Tuple[float, float]] = [(x0, by)]
        for k in range(25):
            u = k / 24.0
            px = x0 + u * W
            val = normal_pdf(u, mu1, sig1)
            if bimodal or (r % 2 == 1):
                mu2 = cl(mu1 + (0.24 if mu1 < 0.55 else -0.24), 0.18, 0.82)
                val += 0.58 * normal_pdf(u, mu2, 0.085)
            h = min(21.0, val * amp * 0.24)
            pts.append((px, cl(by - h, 17.5, by)))
        pts.append((x1, by))

        fill_col = pal["tint"] if r % 2 == 0 else pal["base"]
        els.append(path(poly_d(pts, closed=True), fill=fill_col, stroke=pal["stroke"], sw=1.3, role="contour"))
        # Median drop-tick inside each ridge
        mx = x0 + mu1 * W
        els.append(line(mx, by - 7.5, mx, by, stroke=pal["stroke"], sw=0.95, role="detail"))
    return els


# 23. Beeswarm + Statistical Significance Bracket Comparison
def a23_beeswarm_sig_brackets(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a23_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    n_grp = cfg.get("groups", 3 if v % 3 != 2 else 4)
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=n_grp, n_yticks=4, grid=True))

    pals = (PG, p, p2, p3)
    span = (x1 - x0 - 8.0) / n_grp
    means_y: List[float] = []
    xs_grp: List[float] = []
    err_segs: List[Tuple[float, float, float, float]] = []

    for g in range(n_grp):
        gx = x0 + 4.0 + (g + 0.5) * span
        xs_grp.append(gx)
        # Increasing or biphasic group effect
        if cfg.get("biphasic", False):
            my = 85.0 - (24.0 if g == 1 else (12.0 if g == 2 else 4.0)) - (v % 5) * 2.4
        else:
            my = 88.0 - g * (14.5 if n_grp == 3 else 11.0) - (v % 5) * 2.2
        my = cl(my, 43.0, 92.0)
        means_y.append(my)

        # Symmetric quasi-beeswarm dot stack around group center
        dots: List[Tuple[float, float, float]] = []
        offsets = [(-5.0, -3.5), (0.0, -6.5), (5.0, -3.0), (-3.5, 0.5), (3.5, 1.0), (-6.5, 3.5), (0.0, 4.5), (6.5, 4.0), (-2.5, 8.5), (2.5, 9.0)]
        for ox, oy in offsets:
            dx = ox * (0.82 if n_grp == 4 else 1.0) + rng.uniform(-1.4, 1.4)
            dy = oy + rng.uniform(-1.8, 1.8)
            dots.append((gx + dx, cl(my + dy, y0 + 16.0, y1 - 3.5), 1.95))
        pal = pals[g % len(pals)]
        els.append(batch_dots(dots, fill=pal["base"], stroke=pal["stroke"], sw=0.85))
        # Mean horizontal crossbar + SD vertical error bar
        err_segs.extend([
            (gx - 6.5, my, gx + 6.5, my),
            (gx, my - 9.5, gx, my + 9.5),
            (gx - 3.2, my - 9.5, gx + 3.2, my - 9.5),
            (gx - 3.2, my + 9.5, gx + 3.2, my + 9.5),
        ])

    els.append(path(batch_segments_d(err_segs), fill="none", stroke=PG["stroke"], sw=1.3, role="contour"))

    # Tiered statistical significance brackets overhead + asterisk-dot badges
    b_segs: List[Tuple[float, float, float, float]] = []
    star_dots: List[Tuple[float, float, float]] = []
    yb1 = 34.0
    b_segs.extend([(xs_grp[0], yb1 + 4.0, xs_grp[0], yb1), (xs_grp[0], yb1, xs_grp[1], yb1), (xs_grp[1], yb1, xs_grp[1], yb1 + 4.0)])
    mx1 = 0.5 * (xs_grp[0] + xs_grp[1])
    star_dots.extend([(mx1 - 2.4, yb1 - 3.2, 1.25), (mx1 + 2.4, yb1 - 3.2, 1.25)])

    yb2 = 24.5
    b_segs.extend([(xs_grp[0], yb2 + 4.0, xs_grp[0], yb2), (xs_grp[0], yb2, xs_grp[-1], yb2), (xs_grp[-1], yb2, xs_grp[-1], yb2 + 4.0)])
    mx2 = 0.5 * (xs_grp[0] + xs_grp[-1])
    star_dots.extend([(mx2 - 4.0, yb2 - 3.2, 1.25), (mx2, yb2 - 3.2, 1.25), (mx2 + 4.0, yb2 - 3.2, 1.25)])

    els.append(path(batch_segments_d(b_segs), fill="none", stroke=PG["stroke"], sw=1.2, role="contour"))
    els.append(batch_dots(star_dots, fill=p2["stroke"], stroke="none"))
    return els


# 24. 2D Contour / Kernel Density / Flow-Cytometry Quadrant Gating Plot
def a24_flow_cytometry_quadrant_contour(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a24_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 107.0, 104.0
    qx = 59.0 + ((v % 5) - 2) * 3.0
    qy = 61.0 + (((v + 2) % 5) - 2) * 3.0
    gate_style = cfg.get("gate", ("quadrant", "polygon", "ellipse")[v % 3])

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False, boxed=True))
    # Orthogonal quadrant gating crosshairs splitting Q1..Q4
    els.append(
        path(
            batch_segments_d([(qx, y0, qx, y1), (x0, qy, x1, qy)]),
            fill="none",
            stroke=PG["stroke"],
            sw=1.15,
            dash="3.5 2.5",
            role="contour",
        )
    )

    # 3 nested 2D KDE contour populations (double-negative Q3, single-positive Q1/Q4, double-positive Q2)
    pops = [
        (x0 + 18.0, y1 - 17.0, 12.5, 9.5, -18.0, PG),
        (x1 - 21.0, y0 + 21.0, 15.0, 11.5, 28.0 + (v % 3) * 6.0, p),
        (x0 + 19.0, y0 + 20.0, 10.5, 8.0, -12.0, p2),
    ]
    if v % 2 == 1:
        pops[2] = (x1 - 20.0, y1 - 19.0, 11.0, 8.5, 16.0, p3)

    core_dots: List[Tuple[float, float, float]] = []
    for cx, cy, rx, ry, rot, pal in pops:
        # 3 concentric KDE contour rings (outermost tinted, middle base-stroked, inner dense)
        for lvl, sc in enumerate((1.0, 0.68, 0.38)):
            pts = ellipse_pts(cx, cy, rx * sc, ry * sc, rot_deg=rot, steps=20)
            fl = pal["tint"] if lvl == 0 else (pal["base"] if lvl == 2 else "none")
            els.append(path(poly_d(pts, closed=True), fill=fl, stroke=pal["stroke"], sw=1.1 if lvl == 0 else 0.95, role="contour" if lvl == 0 else "detail"))
        # Scatter cells around population cloud
        for _ in range(7):
            core_dots.append((cl(cx + rng.gauss(0.0, rx * 0.45), x0 + 3.0, x1 - 3.0), cl(cy + rng.gauss(0.0, ry * 0.45), y0 + 3.0, y1 - 3.0), 1.25))

    els.append(batch_dots(core_dots, fill=PG["shade"], stroke="none"))

    # Highlighted FACS polygon or elliptical target gate in Q2
    gx, gy = pops[1][0], pops[1][1]
    if gate_style == "polygon":
        gpoly = [
            cpt(gx - 17.5, gy - 12.0),
            cpt(gx + 14.0, gy - 16.0),
            cpt(gx + 18.5, gy + 11.0),
            cpt(gx - 12.0, gy + 15.0),
        ]
        els.append(polygon(gpoly, fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    elif gate_style == "ellipse":
        gpts = ellipse_pts(gx, gy, 18.0, 14.0, rot_deg=26.0, steps=24)
        els.append(path(poly_d(gpts, closed=True), fill="none", stroke=p2["stroke"], sw=1.45, dash="4 2", role="contour"))
    else:
        # Corner quadrant selection bracket in Q2
        els.append(rect(qx + 2.5, y0 + 2.5, x1 - qx - 5.0, qy - y0 - 5.0, rx=2.5, fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


# 25. PCA / t-SNE / UMAP Biplot with Loading Arrows & Cluster Ellipses
def a25_pca_umap_biplot(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a25_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 108.0, 104.0
    ox, oy = 64.0, 62.0
    show_loadings = cfg.get("loadings", True)

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False, boxed=True))
    # Origin crosshair axes PC1=0, PC2=0
    els.append(
        path(
            batch_segments_d([(ox, y0 + 1.0, ox, y1 - 1.0), (x0 + 1.0, oy, x1 - 1.0, oy)]),
            fill="none",
            stroke=PG["base"],
            sw=0.95,
            dash="2.5 2.5",
            role="detail",
        )
    )

    # 3 distinct sample clusters with tilted 95% covariance ellipses
    angle_shift = (v % 6) * 22.0
    clusters = [
        (ox - 20.0, oy - 15.0, 15.5, 9.5, -24.0 + angle_shift * 0.2, p),
        (ox + 21.0, oy - 11.0, 14.0, 10.5, 20.0 - angle_shift * 0.15, p2),
        (ox + 2.0, oy + 22.0, 16.5, 9.0, 8.0 + angle_shift * 0.1, p3),
    ]
    for cx, cy, rx, ry, rot, pal in clusters:
        cx_c = cl(cx + ((v % 3) - 1) * 3.0, x0 + 16.0, x1 - 16.0)
        cy_c = cl(cy + (((v + 1) % 3) - 1) * 2.5, y0 + 14.0, y1 - 14.0)
        epts = ellipse_pts(cx_c, cy_c, rx, ry, rot_deg=rot, steps=22)
        els.append(path(poly_d(epts, closed=True), fill=pal["tint"], stroke=pal["stroke"], sw=1.15, dash="3.5 2", role="detail"))
        cpts: List[Tuple[float, float, float]] = []
        rad = math.radians(rot)
        cr, sr = math.cos(rad), math.sin(rad)
        for _ in range(9):
            lx = rng.gauss(0.0, rx * 0.45)
            ly = rng.gauss(0.0, ry * 0.45)
            px = cl(cx_c + lx * cr - ly * sr, x0 + 3.0, x1 - 3.0)
            py = cl(cy_c + lx * sr + ly * cr, y0 + 3.0, y1 - 3.0)
            cpts.append((px, py, 1.8))
        els.append(batch_dots(cpts, fill=pal["base"], stroke=pal["stroke"], sw=0.85))

    # Origin-centered feature loading vectors (biplot arrows)
    if show_loadings:
        n_vec = 4 + (v % 2)
        vecs: List[Tuple[float, float, float, float]] = []
        tips: List[Tuple[float, float, float]] = []
        for k in range(n_vec):
            ang = math.radians(25.0 + k * (360.0 / n_vec) + (v % 5) * 11.0)
            L = 22.0 + (k % 3) * 5.0
            tx, ty = cl(ox + L * math.cos(ang), x0 + 5.0, x1 - 5.0), cl(oy + L * math.sin(ang), y0 + 5.0, y1 - 5.0)
            vecs.append((ox, oy, tx, ty))
            tips.append((tx, ty, 1.5))
        els.append(path(batch_arrows_d(vecs, head=3.6), fill="none", stroke=PG["stroke"], sw=1.4, role="contour"))
        els.append(circle(ox, oy, 2.2, fill=PG["stroke"], stroke="none"))
    return els


# 26. Scree Plot & Cumulative Variance Elbow Curve
def a26_scree_cumulative_variance(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 107.0, 104.0
    n_pcs = cfg.get("n_pcs", 7 + (v % 3))  # 7, 8, or 9 principal components
    decay = cl(cfg.get("decay", 0.56) + ((v % 7) - 3) * 0.032, 0.36, 0.80)
    elbow_idx = cfg.get("elbow", 2 if v % 2 == 0 else 3)
    rng = rng_for(f"a26_{v}_{n_pcs}_{elbow_idx}")

    # Dual-axis frame (left y-axis = % variance, right y-axis = cumulative %)
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=n_pcs, n_yticks=4, grid=True))
    els.append(line(x1, y0, x1, y1, stroke=p2["stroke"], sw=1.25, role="contour"))

    # Compute exponentially decaying eigenvalues with distinct spectral shoulder per variant
    shoulder = 0.06 * ((v // 5) - 2)
    raw_eigs = [max(0.04, (decay ** k) * (1.0 + shoulder * (1.0 if k == 1 else (-0.5 if k == 2 else 0.0)) + rng.uniform(-0.04, 0.04))) for k in range(n_pcs)]
    raw_eigs.sort(reverse=True)
    tot = sum(raw_eigs)
    eigs = [e / tot for e in raw_eigs]
    cums: List[float] = []
    acc = 0.0
    for e in eigs:
        acc += e
        cums.append(acc)

    # 80%-90% cumulative variance dashed horizontal threshold
    y_85 = y1 - (0.78 + (v % 5) * 0.025) * (y1 - y0 - 6.0)
    els.append(line(x0 + 1.0, y_85, x1 - 1.0, y_85, stroke=PG["shade"], sw=0.95, dash="3 2", role="detail"))

    # Eigenvalue scree bars (highlighting retained PCs up to elbow)
    W = x1 - x0 - 6.0
    step = W / n_pcs
    bw = max(4.2, step * 0.62)
    ret_bars: List[Tuple[float, float, float, float]] = []
    tail_bars: List[Tuple[float, float, float, float]] = []
    cum_pts: List[Tuple[float, float]] = []
    eig_pts: List[Tuple[float, float]] = []

    max_e = max(eigs)
    for k in range(n_pcs):
        cx = x0 + 3.0 + (k + 0.5) * step
        bh = max(3.5, (eigs[k] / max_e) * (y1 - y0 - 14.0) * 0.78)
        box = (cx - 0.5 * bw, y1 - bh, bw, bh)
        if k <= elbow_idx:
            ret_bars.append(box)
        else:
            tail_bars.append(box)
        eig_pts.append((cx, y1 - bh))
        cum_pts.append((cx, y1 - cums[k] * (y1 - y0 - 8.0)))

    els.append(path(batch_rects_d(ret_bars), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
    els.append(path(batch_rects_d(tail_bars), fill=PG["tint"], stroke=PG["stroke"], sw=0.95, role="contour"))

    # Scree bar-top elbow polyline & upper cumulative variance curve
    els.append(path(poly_d(eig_pts), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(path(poly_d(cum_pts), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    els.append(batch_dots([(x, y, 2.2) for x, y in cum_pts], fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="contour"))

    # Highlighted elbow inflection ring + vertical cutoff drop-line
    ex, ey = eig_pts[elbow_idx]
    els.append(line(ex, y0 + 2.0, ex, y1, stroke=p3["stroke"], sw=1.0, dash="2.5 2", role="detail"))
    els.append(circle(ex, ey, 4.3, fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
    return els


# 27. LOESS / GAM Nonlinear Regression Curve with 95% CI Ribbon
def a27_loess_gam_regression(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a27_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    W, H = x1 - x0 - 6.0, y1 - y0 - 10.0
    shape = cfg.get("shape", ("wave", "hump", "concave", "cubic")[v % 4])

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True))

    def f_curve(u: float) -> float:
        phase = (v % 4) * 0.25
        if shape == "hump":
            return 0.18 + 0.66 * math.exp(-((u - 0.52) / 0.24) ** 2)
        if shape == "concave":
            return 0.15 + 0.72 * (1.0 - math.exp(-3.2 * u)) + 0.06 * math.sin(6.0 * u + phase)
        if shape == "cubic":
            z = 2.0 * u - 1.0
            return 0.50 + 0.34 * (z ** 3 - 0.55 * z)
        return 0.46 + 0.28 * math.sin(1.85 * math.pi * u + phase) + 0.12 * (u - 0.5)

    # Shaded 95% CI ribbon (widening slightly at boundary extrapolation ends)
    mid_pts: List[Tuple[float, float]] = []
    top_pts: List[Tuple[float, float]] = []
    bot_pts: List[Tuple[float, float]] = []
    for k in range(21):
        u = k / 20.0
        px = x0 + 3.0 + u * W
        py = cl(y1 - 5.0 - f_curve(u) * H, y0 + 10.0, y1 - 10.0)
        ci = 6.2 + 5.8 * ((2.0 * u - 1.0) ** 2) + (v % 3) * 0.9
        mid_pts.append((px, py))
        top_pts.append((px, cl(py - ci, y0 + 2.5, y1 - 3.0)))
        bot_pts.append((px, cl(py + ci, y0 + 3.0, y1 - 2.5)))

    els.append(path(poly_d(top_pts + list(reversed(bot_pts)), closed=True), fill=p["tint"], stroke="none"))
    els.append(path(smooth_d(top_pts), fill="none", stroke=p["base"], sw=0.85, dash="2.5 2", role="detail"))
    els.append(path(smooth_d(bot_pts), fill="none", stroke=p["base"], sw=0.85, dash="2.5 2", role="detail"))

    # Noisy raw observations scattered around nonlinear trend
    obs: List[Tuple[float, float, float]] = []
    for _ in range(30 + (v % 4) * 2):
        u = rng.uniform(0.02, 0.98)
        px = x0 + 3.0 + u * W
        py = cl(y1 - 5.0 - f_curve(u) * H + rng.gauss(0.0, 6.8), y0 + 3.5, y1 - 3.5)
        obs.append((px, py, 1.65))
    els.append(batch_dots(obs, fill=p2["base"], stroke=p2["stroke"], sw=0.75))

    # Bold smooth GAM/LOESS centerline + spline knot rug ticks along x-axis
    els.append(path(smooth_d(mid_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    knots = [(x0 + 3.0 + (k / 5.0) * W, y1 - 3.2, x0 + 3.0 + (k / 5.0) * W, y1) for k in range(1, 5)]
    els.append(path(batch_segments_d(knots), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
    return els


# 28. Dose-Response 4PL Sigmoidal Hill Curve (IC50 / EC50 Inflection)
def a28_dose_response_4pl_hill(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    W, H = x1 - x0 - 6.0, y1 - y0 - 10.0
    agonist = cfg.get("agonist", (v % 2 == 1))  # True = EC50 rising, False = IC50 inhibiting
    ic50 = cfg.get("ic50", 0.44 + (v % 4) * 0.05)
    slope = cfg.get("slope", 9.0 + (v % 4) * 1.8) * (-1.0 if agonist else 1.0)
    two_curves = cfg.get("two_curves", (v % 3 != 0))

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=5, n_yticks=4, grid=True))
    # Upper & lower 4PL asymptote dashed guides
    y_top = y0 + 8.0
    y_bot = y1 - 8.0
    els.append(
        path(
            batch_segments_d([(x0 + 1.0, y_top, x1 - 1.0, y_top), (x0 + 1.0, y_bot, x1 - 1.0, y_bot)]),
            fill="none",
            stroke=PG["base"],
            sw=0.9,
            dash="2 2.5",
            role="detail",
        )
    )

    def make_hill(x_mid: float, slp: float, b_off: float = 0.0) -> List[Tuple[float, float]]:
        pts = []
        for k in range(25):
            u = k / 24.0
            val = hill_4pl(u, 0.08 + b_off, 0.92, x_mid, slp)
            pts.append((x0 + 3.0 + u * W, y1 - 5.0 - val * H))
        return pts

    c1 = make_hill(ic50, slope)
    if two_curves:
        c2 = make_hill(cl(ic50 + 0.16, 0.25, 0.80), slope * 0.82, b_off=0.06)
        els.append(path(smooth_d(c2), fill="none", stroke=p2["stroke"], sw=1.35, dash="4 2", role="contour"))

    els.append(path(smooth_d(c1), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Replicate mean dots + vertical SEM error bars at 7 serial-dilution doses
    doses = [0.06, 0.20, 0.34, ic50, 0.62, 0.77, 0.92]
    d_pts: List[Tuple[float, float, float]] = []
    e_segs: List[Tuple[float, float, float, float]] = []
    for i, u in enumerate(doses):
        val = hill_4pl(u, 0.08, 0.92, ic50, slope)
        px = x0 + 3.0 + u * W
        py = y1 - 5.0 - val * H
        err = 3.2 + (i % 3) * 1.1
        d_pts.append((px, py, 2.2))
        e_segs.extend([(px, cl(py - err, y0 + 2.0, y1 - 2.0), px, cl(py + err, y0 + 2.0, y1 - 2.0)), (px - 2.2, cl(py - err, y0 + 2.0, y1 - 2.0), px + 2.2, cl(py - err, y0 + 2.0, y1 - 2.0)), (px - 2.2, cl(py + err, y0 + 2.0, y1 - 2.0), px + 2.2, cl(py + err, y0 + 2.0, y1 - 2.0))])
    els.append(path(batch_segments_d(e_segs), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    els.append(batch_dots(d_pts, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="contour"))

    # Highlighted IC50 / EC50 inflection crosshair drop-lines + dot
    x_ic = x0 + 3.0 + ic50 * W
    y_ic = y1 - 5.0 - 0.50 * H
    els.append(
        path(
            batch_segments_d([(x_ic, y_ic, x_ic, y1), (x0, y_ic, x_ic, y_ic)]),
            fill="none",
            stroke=p3["stroke"],
            sw=1.15,
            dash="3 2",
            role="detail",
        )
    )
    els.append(circle(x_ic, y_ic, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
    return els


# 29. Enzyme Michaelis-Menten Saturation Kinetics Plot
def a29_michaelis_menten_saturation(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    W, H = x1 - x0 - 6.0, y1 - y0 - 10.0
    km = cl(cfg.get("km", 0.16) + ((v % 7) - 3) * 0.028, 0.07, 0.44)
    vmax = cl(cfg.get("vmax", 0.90) - (v // 5) * 0.035, 0.72, 0.96)
    inhib = cfg.get("inhib", ("competitive", "noncompetitive", "allosteric")[v % 3])
    inh_strength = 1.9 + ((v * 3) % 5) * 0.35

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True))

    # Horizontal dashed Vmax asymptote
    y_vmax = y1 - 4.0 - vmax * H
    els.append(line(x0 + 1.0, y_vmax, x1 - 1.0, y_vmax, stroke=p["shade"], sw=1.1, dash="3.5 2", role="detail"))

    # Native Michaelis-Menten hyperbola v = Vmax * [S] / (Km + [S])
    mm_pts: List[Tuple[float, float]] = []
    inh_pts: List[Tuple[float, float]] = []
    for k in range(25):
        s = k / 24.0
        px = x0 + 3.0 + s * W
        rate = vmax * s / (km + s) if (km + s) > 1e-6 else 0.0
        mm_pts.append((px, y1 - 4.0 - rate * H))
        if inhib == "competitive":
            r2 = vmax * s / (km * inh_strength + s)
        elif inhib == "noncompetitive":
            r2 = (vmax * cl(0.68 - (v % 4) * 0.07, 0.44, 0.70)) * s / (km + s)
        else:
            # Sigmoidal Hill/allosteric cooperative kinetics
            n_h = 2.0 + (v % 4) * 0.55
            r2 = vmax * (s ** n_h) / ((km * (1.35 + (v % 3) * 0.25)) ** n_h + s ** n_h)
        inh_pts.append((px, y1 - 4.0 - r2 * H))

    # Subtle fill under primary saturation curve
    els.append(path(poly_d(mm_pts + [(x1 - 3.0, y1 - 2.0), (x0 + 3.0, y1 - 2.0)], closed=True), fill=p["tint"], stroke="none"))
    els.append(path(smooth_d(inh_pts), fill="none", stroke=p2["stroke"], sw=1.35, dash="4 2", role="contour"))
    els.append(path(smooth_d(mm_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Experimental initial-velocity dots along native curve
    s_off = ((v % 5) - 2) * 0.015
    exp_s = [cl(s + s_off, 0.04, 0.95) for s in (0.06, 0.16, 0.30, 0.49, 0.70, 0.91)]
    exp_dots = [(x0 + 3.0 + s * W, y1 - 4.0 - (vmax * s / (km + s)) * H, 2.15) for s in exp_s]
    els.append(batch_dots(exp_dots, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))

    # Half-maximal velocity Vmax/2 -> Km drop-lines + highlight node
    x_km = x0 + 3.0 + km * W
    y_half = y1 - 4.0 - 0.5 * vmax * H
    els.append(
        path(
            batch_segments_d([(x0, y_half, x_km, y_half), (x_km, y_half, x_km, y1)]),
            fill="none",
            stroke=p3["stroke"],
            sw=1.15,
            dash="2.5 2",
            role="detail",
        )
    )
    els.append(circle(x_km, y_half, 3.4, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
    return els


# 30. Lineweaver-Burk Double-Reciprocal Enzyme Kinetics Plot
def a30_lineweaver_burk_double_reciprocal(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Four-quadrant axes with origin at (ox, oy) so -1/Km lies cleanly on negative x-axis
    x0, y0, x1, y1 = 19.0, 20.0, 109.0, 104.0
    ox = 50.0 + (v % 7) * 1.35
    oy = 88.0 - (v // 10) * 1.2
    mode = cfg.get("mode", ("competitive", "noncompetitive", "uncompetitive", "mixed")[v % 4])

    # Quadrant axes with arrows
    els.append(path(arrow_d(x0, oy, x1, oy, head=3.5), fill="none", stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(path(arrow_d(ox, y1, ox, y0, head=3.5), fill="none", stroke=PG["stroke"], sw=1.35, role="contour"))
    # Subtle ticks along positive axes
    tsegs = [(ox + k * 14.0, oy, ox + k * 14.0, oy + 2.6) for k in range(1, 4)] + [
        (ox - 2.6, oy - k * 16.0, ox, oy - k * 16.0) for k in range(1, 4)
    ]
    els.append(path(batch_segments_d(tsegs), fill="none", stroke=PG["stroke"], sw=0.95, role="detail"))

    # Native line: y = y_int - slope * (x - ox)  (screen y decreases upward)
    y_int0 = oy - 16.0 - (v % 9) * 0.95
    m0 = 0.46 + (v * 0.011)

    if mode == "competitive":
        # Shared y-intercept (1/Vmax), steeper slope with inhibitor
        lines_spec = [(y_int0, m0, p), (y_int0, m0 * 1.55, p2), (y_int0, m0 * 2.05, p3)]
    elif mode == "noncompetitive":
        # Shared negative x-intercept (-1/Km), higher y-intercept with inhibitor
        x_int = ox - (oy - y_int0) / m0
        m1 = m0 * 1.45
        m2 = m0 * 1.90
        lines_spec = [(y_int0, m0, p), (oy - m1 * (ox - x_int), m1, p2), (oy - m2 * (ox - x_int), m2, p3)]
    elif mode == "uncompetitive":
        # Parallel lines (equal slope), shifted y-intercept upward
        lines_spec = [(y_int0, m0, p), (y_int0 - 11.0, m0, p2), (y_int0 - 22.0, m0, p3)]
    else:
        # Mixed inhibition: intersect in 2nd quadrant
        ix = ox - 11.0
        iy = y_int0 + m0 * (ox - ix)
        lines_spec = [(y_int0, m0, p), (iy - (m0 * 1.5) * (ox - ix), m0 * 1.5, p2), (iy - (m0 * 2.0) * (ox - ix), m0 * 2.0, p3)]

    def clip_line(y_int: float, slope: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        # Line passes through (ox, y_int) with screen slope -slope
        # Find intersections with [x0+2, x1-3] and [y0+4, oy+8]
        xa = x0 + 3.0
        ya = y_int + slope * (ox - xa)
        if ya > oy + 8.0:
            ya = oy + 8.0
            xa = ox - (ya - y_int) / max(1e-4, slope)
        xb = x1 - 4.0
        yb = y_int - slope * (xb - ox)
        if yb < y0 + 5.0:
            yb = y0 + 5.0
            xb = ox + (y_int - yb) / max(1e-4, slope)
        return cpt(xa, ya), cpt(xb, yb)

    int_dots: List[Tuple[float, float, float]] = []
    for idx_l, (yi, slp, pal) in enumerate(lines_spec):
        pa, pb = clip_line(yi, slp)
        # Solid in 1st quadrant, dashed extrapolation into 2nd quadrant
        px_axis = (ox, cl(yi, y0 + 4.0, oy - 3.0))
        els.append(line(pa[0], pa[1], px_axis[0], px_axis[1], stroke=pal["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(line(px_axis[0], px_axis[1], pb[0], pb[1], stroke=pal["stroke"], sw=1.45 if idx_l == 0 else 1.25, role="contour"))
        # Sample data dots on 1st quadrant line
        q1_dots = [(ox + (pb[0] - ox) * u, px_axis[1] + (pb[1] - px_axis[1]) * u, 1.85) for u in (0.28, 0.58, 0.85)]
        els.append(batch_dots(q1_dots, fill=pal["base"], stroke=pal["stroke"], sw=0.8))
        # Mark x-intercept (-1/Km) and y-intercept (1/Vmax)
        x_ic = ox - (oy - yi) / max(1e-4, slp)
        if x0 + 2.0 <= x_ic <= ox - 2.0:
            int_dots.append((x_ic, oy, 2.2))
        int_dots.append((ox, cl(yi, y0 + 4.0, oy - 3.0), 2.2))

    els.append(batch_dots(int_dots, fill=PG["tint"], stroke=PG["stroke"], sw=1.05, role="contour"))
    return els


# 31. Phase-Plane Vector Field & Attractor Nullclines
def a31_phase_plane_vector_field(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    cx = 60.0 + (v % 9) * 1.1
    cy = 58.0 + ((v * 3) % 9) * 1.05
    sys_type = cfg.get("system", ("spiral", "saddle", "limit_cycle", "toggle")[v % 4])

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False, boxed=True))

    def field(u: float, w: float) -> Tuple[float, float]:
        # Normalized coords in [-1, 1]
        if sys_type == "saddle":
            return (0.9 * u + 0.15 * w, -0.85 * w + 0.1 * u)
        if sys_type == "limit_cycle":
            r2 = u * u + w * w
            return (-w + u * (0.36 - r2), u + w * (0.36 - r2))
        if sys_type == "toggle":
            return (0.8 / (1.0 + (1.8 * (w + 1.1)) ** 2) - 0.45 * (u + 0.6), 0.8 / (1.0 + (1.8 * (u + 1.1)) ** 2) - 0.45 * (w + 0.6))
        # Damped stable spiral attractor
        return (-0.38 * u - 0.85 * w, 0.85 * u - 0.38 * w)

    # 5x5 slope-field vector grid batched in 1 path
    vecs: List[Tuple[float, float, float, float]] = []
    for ix in range(5):
        for iy in range(5):
            gx = x0 + 9.0 + ix * ((x1 - x0 - 18.0) / 4.0)
            gy = y0 + 9.0 + iy * ((y1 - y0 - 18.0) / 4.0)
            u = (gx - cx) / 38.0
            w = -(gy - cy) / 36.0
            du, dw = field(u, w)
            mag = math.hypot(du, dw)
            if mag > 1e-4:
                sc = 6.2 / mag
                vecs.append((gx - 0.45 * du * sc, gy + 0.45 * dw * sc, gx + 0.55 * du * sc, gy - 0.55 * dw * sc))
    els.append(path(batch_arrows_d(vecs, head=2.3), fill="none", stroke=PG["base"], sw=0.95, role="detail"))

    # Two intersecting nullclines (dx/dt = 0 and dy/dt = 0)
    if sys_type == "toggle":
        nc1 = [(x0 + 6.0 + (k / 14.0) * 76.0, cl(y1 - 8.0 - 68.0 / (1.0 + (k / 5.5) ** 2.6), y0 + 5.0, y1 - 5.0)) for k in range(15)]
        nc2 = [(cl(x0 + 8.0 + 68.0 / (1.0 + (k / 5.5) ** 2.6), x0 + 5.0, x1 - 5.0), y1 - 6.0 - (k / 14.0) * 72.0) for k in range(15)]
    else:
        nc1 = [(x0 + 5.0 + (k / 12.0) * 78.0, cl(cy + 26.0 * math.sin(1.4 * ((k / 12.0) - 0.5)), y0 + 5.0, y1 - 5.0)) for k in range(13)]
        nc2 = [(cl(cx + 22.0 * ((k / 12.0) - 0.5), x0 + 5.0, x1 - 5.0), y0 + 5.0 + (k / 12.0) * 74.0) for k in range(13)]
    els.append(path(smooth_d(nc1), fill="none", stroke=p2["stroke"], sw=1.25, dash="3.5 2", role="detail"))
    els.append(path(smooth_d(nc2), fill="none", stroke=p3["stroke"], sw=1.25, dash="3.5 2", role="detail"))

    # Bold integrated phase trajectories spiraling or approaching attractor (>= 9 primitives total)
    if sys_type == "limit_cycle":
        rx_lc = 22.0 + (v % 5) * 1.1
        ry_lc = 19.0 + ((v + 2) % 5) * 1.0
        lc_pts = ellipse_pts(cx, cy, rx_lc, ry_lc, rot_deg=8.0 + (v % 7) * 4.0, steps=28)
        els.append(path(poly_d(lc_pts, closed=True), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Inward spiral approaching limit cycle + outer relaxation trajectory
        sp = [(cx + (5.0 + k * 0.85) * math.cos(k * 0.42 + v * 0.2), cy - (4.5 + k * 0.74) * math.sin(k * 0.42 + v * 0.2)) for k in range(21)]
        els.append(path(smooth_d(sp), fill="none", stroke=p["base"], sw=1.2, role="detail"))
        els.append(circle(sp[0][0], sp[0][1], 2.0, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(circle(cx, cy, 3.3, fill=PG["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    else:
        # Two paired trajectories into stable equilibrium (or hyperbolic saddle branches)
        if sys_type == "saddle":
            for sgn in (-1.0, 1.0):
                branch = [(cl(cx + sgn * (7.0 + (v % 5) * 0.8 + 25.0 * abs(t)), x0 + 4.0, x1 - 4.0), cl(cy - 30.0 * t, y0 + 4.0, y1 - 4.0)) for t in (-0.95, -0.5, -0.15, 0.0, 0.15, 0.5, 0.95)]
                els.append(path(smooth_d(branch), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(circle(cx - 18.0, cy - 16.0, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        else:
            ang0 = (v * 0.37) % (2.0 * math.pi)
            tpts1 = [cpt(cx + (33.0 * math.exp(-2.05 * (k / 27.0))) * math.cos(4.4 * math.pi * (k / 27.0) + ang0), cy + (28.0 * math.exp(-2.05 * (k / 27.0))) * math.sin(4.4 * math.pi * (k / 27.0) + ang0), x0 + 3.0, x1 - 3.0) for k in range(28)]
            tpts2 = [cpt(cx + (30.0 * math.exp(-2.15 * (k / 24.0))) * math.cos(4.2 * math.pi * (k / 24.0) + ang0 + math.pi), cy + (26.0 * math.exp(-2.15 * (k / 24.0))) * math.sin(4.2 * math.pi * (k / 24.0) + ang0 + math.pi), x0 + 3.0, x1 - 3.0) for k in range(25)]
            els.append(path(smooth_d(tpts1), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
            els.append(path(smooth_d(tpts2), fill="none", stroke=p["base"], sw=1.2, role="detail"))
            els.append(batch_dots([(tpts1[0][0], tpts1[0][1], 2.1), (tpts2[0][0], tpts2[0][1], 2.0)], fill=p3["base"], stroke=p3["stroke"], sw=0.85, role="detail"))
        # Stable fixed point solid circle (or hollow unstable saddle)
        els.append(circle(cx, cy, 3.6, fill=p["base"] if sys_type != "saddle" else PG["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# 32. Bifurcation / Catastrophe Stability Diagram
def a32_bifurcation_stability_diagram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    btype = cfg.get("type", ("hysteresis", "pitchfork", "hopf", "saddle_node")[v % 4])
    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True))

    if btype == "pitchfork":
        xb = 46.0 + (v % 9) * 1.85
        ym = 60.0 + ((v % 5) - 2) * 1.4
        amp = 26.0 + (v % 6) * 1.3
        # Stable pre-bifurcation stem + dashed unstable continuation
        els.append(line(x0 + 3.0, ym, xb, ym, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(xb, ym, x1 - 4.0, ym, stroke=p2["stroke"], sw=1.25, dash="3.5 2", role="detail"))
        # Symmetric upper & lower stable pitchfork branches
        up = [(xb + (k / 14.0) * (x1 - xb - 4.0), cl(ym - amp * math.sqrt(k / 14.0), y0 + 4.0, ym)) for k in range(15)]
        dn = [(xb + (k / 14.0) * (x1 - xb - 4.0), cl(ym + amp * math.sqrt(k / 14.0), ym, y1 - 4.0)) for k in range(15)]
        els.append(path(smooth_d(up), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(smooth_d(dn), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Critical bifurcation vertical drop + node
        els.append(line(xb, y0 + 2.0, xb, y1, stroke=PG["shade"], sw=0.95, dash="2.5 2", role="detail"))
        els.append(circle(xb, ym, 3.8, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))
    elif btype == "hopf":
        xb = 45.0 + (v % 9) * 1.9
        ym = 61.0 + ((v % 5) - 2) * 1.3
        amp = 27.0 + (v % 6) * 1.2
        # Shaded oscillatory limit-cycle amplitude envelope emerging at Hopf point
        env_top = [(xb + (k / 14.0) * (x1 - xb - 4.0), cl(ym - amp * math.sqrt(k / 14.0), y0 + 4.0, ym)) for k in range(15)]
        env_bot = [(xb + (k / 14.0) * (x1 - xb - 4.0), cl(ym + amp * math.sqrt(k / 14.0), ym, y1 - 4.0)) for k in range(15)]
        els.append(path(poly_d(env_top + list(reversed(env_bot)), closed=True), fill=p["tint"], stroke="none"))
        els.append(line(x0 + 3.0, ym, xb, ym, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(xb, ym, x1 - 4.0, ym, stroke=p2["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(path(smooth_d(env_top), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(smooth_d(env_bot), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Sinusoidal oscillation trace inside envelope
        osc = [(xb + 4.0 + (k / 20.0) * (x1 - xb - 10.0), cl(ym - (amp - 5.0) * math.sqrt((k + 1) / 21.0) * math.sin(k * (1.05 + (v % 4) * 0.08)), y0 + 5.0, y1 - 5.0)) for k in range(21)]
        els.append(path(smooth_d(osc), fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
        els.append(circle(xb, ym, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif btype == "saddle_node":
        # Fold / tipping point parabola opening rightward
        xf = 42.0 + (v % 9) * 2.1
        ym = 60.0 + ((v % 5) - 2) * 1.4
        amp = 28.0 + (v % 5) * 1.3
        up = [(xf + (k / 14.0) * (x1 - xf - 4.0), cl(ym - amp * math.sqrt(k / 14.0), y0 + 4.0, ym)) for k in range(15)]
        dn = [(xf + (k / 14.0) * (x1 - xf - 4.0), cl(ym + amp * math.sqrt(k / 14.0), ym, y1 - 4.0)) for k in range(15)]
        els.append(path(smooth_d(up), fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path(smooth_d(dn), fill="none", stroke=p2["stroke"], sw=1.35, dash="3.5 2", role="contour"))
        els.append(line(xf, y0 + 2.0, xf, y1, stroke=PG["shade"], sw=0.95, dash="2.5 2", role="detail"))
        els.append(circle(xf, ym, 3.8, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))
        # Vertical stability flow arrows
        els.append(path(batch_arrows_d([(xf + 22.0, ym + 12.0, xf + 22.0, ym - 12.0), (xf + 38.0, ym + 26.0, xf + 38.0, ym + 34.0)], head=3.0), fill="none", stroke=PG["stroke"], sw=1.15, role="detail"))
    else:
        # S-shaped bistable hysteresis fold catastrophe curve
        x_lo = 43.0 + (v % 7) * 1.9
        x_hi = 86.0 - ((v * 2) % 7) * 1.7
        y_top_f = 38.0 + (v % 5) * 1.6
        y_bot_f = 86.0 - (v % 5) * 1.5
        # Shaded bistable window between fold points
        els.append(rect(x_lo, y0 + 2.0, x_hi - x_lo, y1 - y0 - 4.0, fill=p["tint"], stroke="none"))
        lower = [(x0 + 3.0, min(97.0, y_bot_f + 9.0)), (x_lo, min(95.0, y_bot_f + 7.0)), (x_hi, y_bot_f)]
        middle = [(x_hi, y_bot_f), (0.5 * (x_lo + x_hi), 0.5 * (y_top_f + y_bot_f)), (x_lo, y_top_f)]
        upper = [(x_lo, y_top_f), (x_hi, max(26.0, y_top_f - 7.0)), (x1 - 3.0, max(23.0, y_top_f - 10.0))]
        els.append(path(smooth_d(lower), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(smooth_d(upper), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(smooth_d(middle), fill="none", stroke=p2["stroke"], sw=1.3, dash="3.5 2", role="detail"))
        # Hysteresis jump arrows (up at x_hi, down at x_lo)
        els.append(path(arrow_d(x_hi, y_bot_f - 3.0, x_hi, y_top_f - 2.0, head=3.4), fill="none", stroke=p3["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(x_lo, y_top_f + 3.0, x_lo, y_bot_f + 2.0, head=3.4), fill="none", stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(circle(x_hi, y_bot_f, 3.3, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        els.append(circle(x_lo, y_top_f, 3.3, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    return els


# 33. Directed Acyclic Graph (DAG) Causal Inference Network
def a33_dag_causal_inference(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    motif = cfg.get("motif", ("confounder", "mediator", "collider", "iv_mr")[v % 4])
    dx_v = ((v % 7) - 3) * 1.15
    dy = ((v % 5) - 2) * 1.65
    dr = ((v // 5) - 2) * 0.35

    # Define canonical causal graph nodes: (x, y, r, pal, conditioned_box)
    if motif == "mediator":
        nodes = [
            (27.0 + dx_v * 0.4, 73.0 + dy, 9.2 + dr, p, False),   # Exposure X
            (64.0 + dx_v, 43.0 + dy, 8.8 + dr, p3, False),        # Mediator M
            (101.0 - dx_v * 0.4, 73.0 + dy, 9.2 + dr, p2, False), # Outcome Y
            (64.0 - dx_v * 0.6, 94.0, 7.2 + dr * 0.5, PG, True),  # Covariate C (adjusted box)
        ]
        edges = [(0, 1, p3["stroke"], False), (1, 2, p3["stroke"], False), (0, 2, p["stroke"], False), (3, 0, PG["stroke"], True), (3, 2, PG["stroke"], True)]
    elif motif == "collider":
        nodes = [
            (29.0 + dx_v * 0.4, 41.0 + dy, 9.2 + dr, p, False),   # Cause A
            (99.0 - dx_v * 0.4, 41.0 + dy, 9.2 + dr, p2, False),  # Cause B
            (64.0 + dx_v, 81.0 + dy, 9.6 + dr, p3, True),         # Conditioned Collider S (boxed)
            (64.0 - dx_v * 0.5, 25.0, 7.0 + dr * 0.5, PG, False), # Shared ancestor U
        ]
        edges = [(0, 2, p["stroke"], False), (1, 2, p2["stroke"], False), (3, 0, PG["stroke"], True), (3, 1, PG["stroke"], True)]
    elif motif == "iv_mr":
        # Mendelian Randomization / Instrumental Variable DAG: Z -> X -> Y with unobserved U -> X, U -> Y
        nodes = [
            (26.5 + dx_v * 0.3, 74.0 + dy, 8.6 + dr, p3, False),  # Instrument Z (genotype)
            (60.0 + dx_v * 0.7, 74.0 + dy, 9.0 + dr, p, False),   # Exposure X
            (100.0 - dx_v * 0.3, 74.0 + dy, 9.0 + dr, p2, False), # Outcome Y
            (80.0 - dx_v * 0.6, 33.0 + dy, 8.0 + dr, PG, False),  # Unmeasured confounder U (dashed)
        ]
        edges = [(0, 1, p3["stroke"], False), (1, 2, p["stroke"], False), (3, 1, PG["shade"], True), (3, 2, PG["shade"], True)]
    else:
        # Classic Confounding + Backdoor Adjustment DAG: Z -> X, Z -> Y, X -> Y, plus M mediator
        nodes = [
            (29.0 + dx_v * 0.4, 77.0 + dy, 9.0 + dr, p, False),   # Exposure X
            (99.0 - dx_v * 0.4, 77.0 + dy, 9.0 + dr, p2, False),  # Outcome Y
            (64.0 + dx_v, 33.0 + dy, 8.8 + dr, p3, True),         # Confounder Z (conditioned box)
            (64.0 - dx_v * 0.6, 95.0, 7.0 + dr * 0.5, PG, False), # Auxiliary mediator / descendant
        ]
        edges = [(2, 0, p3["stroke"], False), (2, 1, p3["stroke"], False), (0, 1, p["stroke"], False), (0, 3, PG["stroke"], False), (3, 1, PG["stroke"], False)]

    # Draw directed causal edges shortened to node perimeter
    for i, j, col, is_dash in edges:
        x1, y1, r1, _, _ = nodes[i]
        x2, y2, r2, _, _ = nodes[j]
        dx, dy_e = x2 - x1, y2 - y1
        L = max(1e-4, math.hypot(dx, dy_e))
        sx = x1 + dx / L * (r1 + 2.0)
        sy = y1 + dy_e / L * (r1 + 2.0)
        ex = x2 - dx / L * (r2 + 2.5)
        ey = y2 - dy_e / L * (r2 + 2.5)
        els.append(path(arrow_d(sx, sy, ex, ey, head=4.0), fill="none", stroke=col, sw=1.4 if not is_dash else 1.15, dash="3.5 2" if is_dash else None, role="contour" if not is_dash else "detail"))

    # Optional curved bidirected unobserved-confounding arc at top
    if motif == "confounder" and v % 2 == 1:
        els.append(path(f"M {fmt(nodes[0][0])} {fmt(nodes[0][1] - 11.0)} Q 64 18 {fmt(nodes[1][0])} {fmt(nodes[1][1] - 11.0)}", fill="none", stroke=PG["shade"], sw=1.0, dash="2.5 2", role="detail"))

    # Draw causal nodes (circles, with square conditioning box when adjusted)
    for idx_n, (nx, ny, nr, pal, boxed) in enumerate(nodes):
        if boxed:
            bx0, by0 = nx - nr - 3.0, ny - nr - 3.0
            bx1, by1 = nx + nr + 3.0, ny + nr + 3.0
            els.append(path(poly_d([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], closed=True), fill="none", stroke=pal["stroke"], sw=1.15, dash="3 2", role="detail"))
        is_unobs = (motif == "iv_mr" and idx_n == 3)
        els.append(circle(nx, ny, nr, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(nx, ny, nr * (0.38 if not is_unobs else 0.25), fill=pal["base"] if not is_unobs else "none", stroke=pal["stroke"] if is_unobs else "none", sw=1.0, role="detail"))
    return els


# 34. Force-Directed PPI Hub-and-Module Network
def a34_ppi_hub_module_network(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a34_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    n_mods = cfg.get("modules", 2 if v % 3 == 0 else 3)
    rot_off = (v % 6) * 18.0

    if n_mods == 2:
        centers = [(42.0, 62.0, 21.0, p), (86.0, 66.0, 21.0, p2)]
    else:
        centers = [(42.0, 44.0, 18.5, p), (87.0, 46.0, 18.0, p2), (64.0, 87.0, 18.5, p3)]

    # Soft shaded functional community module hulls
    hubs: List[Tuple[float, float, Dict[str, str]]] = []
    mod_nodes: List[List[Tuple[float, float]]] = []
    for cx, cy, hr, pal in centers:
        hull = ellipse_pts(cx, cy, hr + 2.5, hr - 1.0, rot_deg=rot_off, steps=20)
        els.append(path(poly_d(hull, closed=True), fill=pal["tint"], stroke=pal["base"], sw=1.0, dash="3 2", role="detail"))
        hubs.append((cx, cy, pal))
        sat: List[Tuple[float, float]] = []
        n_sat = 4 + (v % 2)
        for k in range(n_sat):
            ang = math.radians(rot_off + k * (360.0 / n_sat) + rng.uniform(-12.0, 12.0))
            rr = hr * rng.uniform(0.58, 0.78)
            sat.append(cpt(cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        mod_nodes.append(sat)

    # Inter-module bridge edges (dashed/bold) + intra-module hub-spoke & clique edges
    bridge_segs: List[Tuple[float, float, float, float]] = []
    for i in range(len(centers)):
        j = (i + 1) % len(centers)
        if i < j:
            bridge_segs.append((hubs[i][0], hubs[i][1], hubs[j][0], hubs[j][1]))
            bridge_segs.append((mod_nodes[i][0][0], mod_nodes[i][0][1], mod_nodes[j][0][0], mod_nodes[j][0][1]))
    els.append(path(batch_segments_d(bridge_segs), fill="none", stroke=PG["stroke"], sw=1.25, dash="3 2", role="detail"))

    for idx_m, (cx, cy, pal) in enumerate(hubs):
        sat = mod_nodes[idx_m]
        esegs = [(cx, cy, sx, sy) for sx, sy in sat]
        # Ring edges among neighbors inside module
        for k in range(len(sat)):
            if k % 2 == 0:
                nx, ny = sat[(k + 1) % len(sat)]
                esegs.append((sat[k][0], sat[k][1], nx, ny))
        els.append(path(batch_segments_d(esegs), fill="none", stroke=pal["shade"], sw=1.05, role="detail"))
        # Satellite peripheral nodes
        els.append(batch_dots([(sx, sy, 3.0) for sx, sy in sat], fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="contour"))
        # High-degree central hub node
        els.append(circle(cx, cy, 6.2, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 2.3, fill=pal["tint"], stroke="none"))
    return els


# 35. Pathway Flux Stoichiometry Graph (Weighted Flux Ribbons + Cofactor / Feedback)
def a35_pathway_flux_stoichiometry(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    split_ratio = cl(cfg.get("split", 0.65) + ((v % 7) - 3) * 0.032, 0.22, 0.82)  # fraction going to upper branch
    has_feedback = cfg.get("feedback", (v % 2 == 0))

    # Metabolite nodes: Input A -> Branch Node B -> Upper C -> Product D1 / Lower E -> Product D2
    y_mid = 63.0 + ((v % 5) - 2) * 2.6
    na = (24.0, y_mid)
    nb = (47.0 + ((v // 5) % 5) * 2.4, y_mid)
    y_spread = 19.5 + ((v * 2) % 6) * 2.3
    nc = (77.0 + ((v % 3) - 1) * 2.5, cl(y_mid - y_spread, 30.0, 48.0))
    ne = (77.0 - ((v % 3) - 1) * 2.5, cl(y_mid + y_spread, 78.0, 96.0))
    nd1 = (103.0, nc[1])
    nd2 = (103.0, ne[1])

    # Flux-proportional tapered ribbons connecting metabolites
    w_in = 6.2
    w_up = max(2.2, w_in * split_ratio)
    w_dn = max(2.2, w_in * (1.0 - split_ratio))

    els.append(path(cubic_ribbon_d(na[0] + 6.0, na[1] - w_in, na[1] + w_in, nb[0] - 6.0, nb[1] - w_in, nb[1] + w_in), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(path(cubic_ribbon_d(nb[0] + 5.0, nb[1] - w_in, nb[1] - w_in + 2.0 * w_up, nc[0] - 6.0, nc[1] - w_up, nc[1] + w_up), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(path(cubic_ribbon_d(nb[0] + 5.0, nb[1] + w_in - 2.0 * w_dn, nb[1] + w_in, ne[0] - 6.0, ne[1] - w_dn, ne[1] + w_dn), fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="contour"))
    els.append(path(cubic_ribbon_d(nc[0] + 6.0, nc[1] - w_up * 0.9, nc[1] + w_up * 0.9, nd1[0] - 6.0, nd1[1] - w_up * 0.9, nd1[1] + w_up * 0.9), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    els.append(path(cubic_ribbon_d(ne[0] + 6.0, ne[1] - w_dn * 0.9, ne[1] + w_dn * 0.9, nd2[0] - 6.0, nd2[1] - w_dn * 0.9, nd2[1] + w_dn * 0.9), fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))

    # Cofactor stoichiometry arc (ATP/NADH coupling loop on upper branch)
    cof_top = max(18.0, nc[1] - 19.0)
    cof_base = max(24.0, nc[1] - 10.5)
    els.append(path(f"M {fmt(nc[0] - 8.0)} {fmt(cof_base)} Q {fmt(nc[0])} {fmt(cof_top)} {fmt(nc[0] + 9.0)} {fmt(cof_base)}", fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
    els.append(circle(nc[0], max(19.5, 0.5 * (cof_top + cof_base) - 1.0), 2.5, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))

    # Allosteric feedback inhibition dashed loop with T-bar from Product D1 back to branch enzyme
    if has_feedback:
        els.append(path(f"M {fmt(nd1[0])} {fmt(nd1[1] - 8.0)} Q 76 17 {fmt(nb[0])} {fmt(nb[1] - 12.0)}", fill="none", stroke=p2["stroke"], sw=1.15, dash="3 2", role="detail"))
        els.append(line(nb[0] - 4.0, nb[1] - 12.0, nb[0] + 4.0, nb[1] - 12.0, stroke=p2["stroke"], sw=1.4, role="contour"))

    # Metabolite nodes on top
    for (mx, my), pal, rad in ((na, PG, 6.8), (nb, p3, 7.2), (nc, p, 6.2), (ne, p2, 6.2), (nd1, p, 6.6), (nd2, p2, 6.6)):
        els.append(circle(mx, my, rad, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(mx, my, 2.3, fill=pal["base"], stroke="none"))
    return els


# 36. Spatial Moran's I / Semivariogram Autocorrelation Curve
def a36_spatial_moran_variogram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a36_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 21.0, 20.0, 109.0, 104.0
    W, H = x1 - x0 - 6.0, y1 - y0 - 10.0
    mode = cfg.get("mode", "variogram" if v % 2 == 0 else "moran_scatter")

    if mode == "moran_scatter":
        # Moran's I spatial lag scatter plot (z vs Wz) with quadrant axes & regression slope
        ox, oy = 65.0, 62.0
        els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=False, boxed=True))
        els.append(
            path(
                batch_segments_d([(ox, y0, ox, y1), (x0, oy, x1, oy)]),
                fill="none",
                stroke=PG["shade"],
                sw=1.0,
                dash="3 2",
                role="detail",
            )
        )
        slope = cfg.get("moran_i", 0.55 + (v % 4) * 0.10) * (-1.0 if cfg.get("negative", False) else 1.0)
        # HH / LL positive spatial-autocorrelation quadrants lightly tinted
        els.append(rect(ox + 0.8, y0 + 0.8, x1 - ox - 1.6, oy - y0 - 1.6, fill=p["tint"], stroke="none"))
        els.append(rect(x0 + 0.8, oy + 0.8, ox - x0 - 1.6, y1 - oy - 1.6, fill=p3["tint"], stroke="none"))
        # Regression slope line (slope = Moran's I)
        dx = 36.0
        els.append(line(ox - dx, cl(oy + dx * slope, y0 + 5.0, y1 - 5.0), ox + dx, cl(oy - dx * slope, y0 + 5.0, y1 - 5.0), stroke=p2["stroke"], sw=1.55, role="contour"))
        # Spatial units scatter cloud
        hh_pts: List[Tuple[float, float, float]] = []
        ll_pts: List[Tuple[float, float, float]] = []
        for _ in range(30):
            zx = rng.gauss(0.0, 17.5)
            zy = -zx * slope + rng.gauss(0.0, 8.5)
            px = cl(ox + zx, x0 + 3.5, x1 - 3.5)
            py = cl(oy + zy, y0 + 3.5, y1 - 3.5)
            if px >= ox:
                hh_pts.append((px, py, 1.85))
            else:
                ll_pts.append((px, py, 1.85))
        els.append(batch_dots(hh_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(batch_dots(ll_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    else:
        # Empirical Semivariogram: nugget + rising spherical model -> sill plateau + range drop-line
        els.extend(axes_frame(x0, y0, x1, y1, n_xticks=5, n_yticks=4, grid=True))
        nugget = 0.14 + (v % 3) * 0.05
        sill = 0.84 - (v % 3) * 0.04
        rng_a = 0.56 + (v % 4) * 0.06

        def sph_vario(u: float) -> float:
            if u <= 1e-6:
                return nugget
            if u >= rng_a:
                return sill
            r = u / rng_a
            return nugget + (sill - nugget) * (1.5 * r - 0.5 * (r ** 3))

        v_pts = [(x0 + 3.0 + (k / 24.0) * W, y1 - 4.0 - sph_vario(k / 24.0) * H) for k in range(25)]
        # Sill horizontal plateau & Range vertical drop-line
        y_sill = y1 - 4.0 - sill * H
        x_rng = x0 + 3.0 + rng_a * W
        y_nug = y1 - 4.0 - nugget * H
        els.append(
            path(
                batch_segments_d([(x0 + 1.0, y_sill, x1 - 1.0, y_sill), (x_rng, y_sill, x_rng, y1), (x0 + 1.0, y_nug, x0 + 14.0, y_nug)]),
                fill="none",
                stroke=PG["shade"],
                sw=1.0,
                dash="3 2",
                role="detail",
            )
        )
        els.append(path(smooth_d(v_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Binned empirical semivariance points with mild scatter
        emp_pts = []
        for k in range(9):
            u = 0.06 + k * 0.105
            val = cl(sph_vario(u) + rng.uniform(-0.06, 0.06), 0.06, 0.96)
            emp_pts.append((x0 + 3.0 + u * W, y1 - 4.0 - val * H, 2.25))
        els.append(batch_dots(emp_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="contour"))
        # Highlighted range knee & nugget markers
        els.append(circle(x_rng, y_sill, 3.4, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        els.append(circle(x0 + 3.0, y_nug, 2.6, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
    return els


# 37. Confusion Matrix Tile Grid with Proportional Cell Magnitude & Marginal Recall
def a37_confusion_matrix_grid(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a37_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    n_cls = cfg.get("classes", 3 if v % 2 == 0 else 4)
    gx0, gy0, gx1, gy1 = 20.0, 20.0, 92.0, 92.0
    cell = (gx1 - gx0) / n_cls

    diag_hi: List[Tuple[float, float, float, float]] = []
    diag_md: List[Tuple[float, float, float, float]] = []
    off_err: List[Tuple[float, float, float, float]] = []
    off_zero: List[Tuple[float, float, float, float]] = []
    cell_dots: List[Tuple[float, float, float]] = []
    recalls: List[float] = []

    for r in range(n_cls):
        rec = rng.uniform(0.68, 0.96)
        recalls.append(rec)
        for c in range(n_cls):
            x = gx0 + c * cell + 0.8
            y = gy0 + r * cell + 0.8
            w = cell - 1.6
            if r == c:
                if rec >= 0.80:
                    diag_hi.append((x, y, w, w))
                else:
                    diag_md.append((x, y, w, w))
                cell_dots.append((x + 0.5 * w, y + 0.5 * w, w * 0.25 * rec))
            else:
                if rng.random() < 0.42:
                    off_err.append((x, y, w, w))
                    cell_dots.append((x + 0.5 * w, y + 0.5 * w, w * 0.11))
                else:
                    off_zero.append((x, y, w, w))

    if off_zero:
        els.append(path(batch_rects_d(off_zero), fill=PG["tint"], stroke=PG["base"], sw=0.85, role="detail"))
    if off_err:
        els.append(path(batch_rects_d(off_err), fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
    if diag_md:
        els.append(path(batch_rects_d(diag_md), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    if diag_hi:
        els.append(path(batch_rects_d(diag_hi), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(gx0, gy0, gx1 - gx0, gy1 - gy0, fill="none", stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots(cell_dots, fill=PG["tint"], stroke=PG["stroke"], sw=0.85, role="detail"))

    # Right marginal per-class Recall bars
    r_bars: List[Tuple[float, float, float, float]] = []
    for r, rec in enumerate(recalls):
        ry = gy0 + r * cell + cell * 0.24
        bh = cell * 0.52
        r_bars.append((gx1 + 4.0, ry, max(3.5, rec * 13.0), bh))
    els.append(line(gx1 + 4.0, gy0, gx1 + 4.0, gy1, stroke=PG["stroke"], sw=1.1, role="contour"))
    els.append(path(batch_rects_d(r_bars), fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="contour"))

    # Bottom marginal precision mini-bars
    b_bars: List[Tuple[float, float, float, float]] = []
    for c in range(n_cls):
        prec = rng.uniform(0.66, 0.95)
        cx = gx0 + c * cell + cell * 0.24
        bw = cell * 0.52
        bh = max(3.5, prec * 12.0)
        b_bars.append((cx, gy1 + 4.0, bw, bh))
    els.append(line(gx0, gy1 + 4.0, gx1, gy1 + 4.0, stroke=PG["stroke"], sw=1.1, role="contour"))
    els.append(path(batch_rects_d(b_bars), fill=p["shade"], stroke=p["stroke"], sw=0.9, role="contour"))
    return els


# 38. Calibration Reliability Curve & Predicted-Probability Histogram
def a38_calibration_reliability_curve(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Top calibration square [21..107, 19..83], bottom probability histogram [21..107, 89..106]
    x0, y0, x1, y1 = 22.0, 19.0, 106.0, 83.0
    W, H = x1 - x0, y1 - y0
    cal_type = cfg.get("cal_type", ("overconfident", "underconfident", "well_calibrated", "recalibrated")[v % 4])

    els.extend(axes_frame(x0, y0, x1, y1, n_xticks=4, n_yticks=4, grid=True, boxed=True))
    # Perfect calibration diagonal
    els.append(line(x0, y1, x1, y0, stroke=PG["shade"], sw=1.15, dash="3.5 2.5", role="detail"))

    # Reliability bin points
    n_bins = 7
    cal_pts: List[Tuple[float, float]] = []
    diag_pts: List[Tuple[float, float]] = []
    ci_segs: List[Tuple[float, float, float, float]] = []
    for k in range(n_bins):
        pred = (k + 0.5) / n_bins
        dv = ((v % 7) - 3) * 0.028
        if cal_type == "overconfident":
            obs = cl(0.5 + (pred - 0.5) * (0.48 + (v % 6) * 0.055) + dv, 0.06, 0.94)
        elif cal_type == "underconfident":
            obs = cl(1.0 / (1.0 + math.exp(-(3.8 + (v % 6) * 0.65) * (pred - 0.5))) + dv * 0.8, 0.04, 0.96)
        elif cal_type == "recalibrated":
            obs = cl(pred + (0.04 + (v % 5) * 0.022) * math.sin(2.0 * math.pi * pred + v * 0.65) + dv * 0.4, 0.04, 0.96)
        else:
            obs = cl(pred + (0.055 + (v % 5) * 0.024) * math.sin(math.pi * pred * (1.0 + (v % 3) * 0.4) + v * 0.55) - 0.02 + dv * 0.6, 0.05, 0.95)
        px = x0 + pred * W
        py = y1 - obs * H
        py_d = y1 - pred * H
        cal_pts.append((px, py))
        diag_pts.append((px, py_d))
        err = 3.2 + (1.0 - abs(pred - 0.5)) * 2.5
        ci_segs.append((px, cl(py - err, y0 + 2.0, y1 - 2.0), px, cl(py + err, y0 + 2.0, y1 - 2.0)))

    # Shaded ECE calibration gap polygon between reliability curve and diagonal
    gap_poly = cal_pts + list(reversed(diag_pts))
    els.append(path(poly_d(gap_poly, closed=True), fill=p2["tint"], stroke="none"))
    els.append(path(batch_segments_d(ci_segs), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    els.append(path(poly_d(cal_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(batch_dots([(x, y, 2.3) for x, y in cal_pts], fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))

    # Bottom predicted-probability distribution histogram
    hy0, hy1 = 89.0, 106.0
    els.append(line(x0, hy1, x1, hy1, stroke=PG["stroke"], sw=1.2, role="contour"))
    h_bars: List[Tuple[float, float, float, float]] = []
    bw = W / n_bins
    for k in range(n_bins):
        u = (k + 0.5) / n_bins
        # U-shaped bimodal forecast histogram (typical of strong classifiers)
        freq = 0.25 + 0.75 * ((2.0 * u - 1.0) ** 2) + (0.15 if k == (v % n_bins) else 0.0)
        bh = min(hy1 - hy0 - 1.0, freq * (hy1 - hy0 - 2.0))
        h_bars.append((x0 + k * bw + 1.4, hy1 - bh, bw - 2.8, bh))
    els.append(path(batch_rects_d(h_bars), fill=p3["tint"], stroke=p3["stroke"], sw=0.95, role="contour"))
    return els


# 39. SHAP Feature-Attribution Beeswarm Summary Plot
def a39_shap_beeswarm_summary(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a39_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    x_zero = 64.0 + ((v % 3) - 1) * 2.5
    n_feat = cfg.get("features", 5 if v % 2 == 0 else 6)
    row_h = (y1 - y0 - 8.0) / n_feat

    # Horizontal feature guide tracks & vertical zero-SHAP dashed centerline
    gsegs = [(x0, y0 + 4.0 + (r + 0.5) * row_h, x1, y0 + 4.0 + (r + 0.5) * row_h) for r in range(n_feat)]
    els.append(path(batch_segments_d(gsegs), fill="none", stroke=PG["tint"], sw=1.0, role="detail"))
    els.append(line(x0, y1, x1, y1, stroke=PG["stroke"], sw=1.3, role="contour"))
    els.append(line(x_zero, y0, x_zero, y1, stroke=PG["stroke"], sw=1.25, dash="3 2", role="contour"))

    # Left feature-importance stub ticks
    stubs = [(18.0, y0 + 4.0 + (r + 0.5) * row_h, x0 - 1.0, y0 + 4.0 + (r + 0.5) * row_h) for r in range(n_feat)]
    els.append(path(batch_segments_d(stubs), fill="none", stroke=PG["shade"], sw=1.2, role="detail"))

    # Ordered feature beeswarms: top features have widest SHAP impact; color encodes feature value (low=p, mid=p3, high=p2)
    low_dots: List[Tuple[float, float, float]] = []
    mid_dots: List[Tuple[float, float, float]] = []
    hi_dots: List[Tuple[float, float, float]] = []

    for r in range(n_feat):
        cy = y0 + 4.0 + (r + 0.5) * row_h
        spread = (36.0 - r * 4.5) * (0.9 + (v % 3) * 0.06)
        # Positive or negative correlation between feature value and SHAP value
        flip = -1.0 if ((r + v) % 3 == 1) else 1.0
        for k in range(14):
            u = (k / 13.0) * 2.0 - 1.0  # -1..+1 feature value
            sx = cl(x_zero + flip * u * spread + rng.gauss(0.0, 3.2), x0 + 2.5, x1 - 2.5)
            # Beeswarm vertical packing thicker near center
            jy = rng.uniform(-1.0, 1.0) * (row_h * 0.30) * (1.0 - 0.35 * abs(u))
            py = cl(cy + jy, y0 + 2.5, y1 - 3.0)
            if u < -0.32:
                low_dots.append((sx, py, 1.7))
            elif u > 0.32:
                hi_dots.append((sx, py, 1.7))
            else:
                mid_dots.append((sx, py, 1.65))

    els.append(batch_dots(mid_dots, fill=p3["base"], stroke=p3["stroke"], sw=0.7))
    els.append(batch_dots(low_dots, fill=p["base"], stroke=p["stroke"], sw=0.8))
    els.append(batch_dots(hi_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.8))

    # Compact feature-value vertical colorbar on far right (high top, low bottom)
    els.append(rect(104.5, 24.0, 4.0, 22.0, rx=1.0, fill=p2["base"], stroke=p2["stroke"], sw=0.8, role="detail"))
    els.append(rect(104.5, 46.0, 4.0, 22.0, rx=1.0, fill=p3["base"], stroke=p3["stroke"], sw=0.8, role="detail"))
    els.append(rect(104.5, 68.0, 4.0, 22.0, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=0.8, role="detail"))
    return els


# 40. Small-Multiples / Sparkline / Horizon Time-Series Grid
def a40_small_multiples_horizon_grid(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    rng = rng_for(f"a40_{v}_{cfg.get('mode', '')}")
    els: List[str] = []
    mode = cfg.get("mode", "horizon" if v % 2 == 1 else "small_multiples")

    if mode == "horizon":
        # 4 stacked Horizon time-series strips with folded positive (p) and negative (p2) intensity bands
        x0, x1 = 19.0, 109.0
        n_strips = 4
        sh = 17.5
        gap = 5.5
        W = x1 - x0
        for s in range(n_strips):
            sy0 = 19.0 + s * (sh + gap)
            sy1 = sy0 + sh
            els.append(rect(x0, sy0, W, sh, rx=1.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.05, role="contour"))
            # Generate smooth time series with distinct frequency, phase & harmonic per variant (no 2pi wrap)
            f1 = 0.44 + (v % 5) * 0.075
            f2 = 0.26 + ((v // 5) % 5) * 0.06
            ph = s * 1.15 + v * 0.93
            vals = [math.sin(f1 * k + ph) + 0.55 * math.cos(f2 * k - s * 0.8 + v * 0.47) for k in range(19)]
            pos1: List[Tuple[float, float]] = [(x0, sy1)]
            pos2: List[Tuple[float, float]] = [(x0, sy1)]
            neg1: List[Tuple[float, float]] = [(x0, sy0)]
            for k, val in enumerate(vals):
                px = x0 + (k / 18.0) * W
                if val >= 0.0:
                    h1 = min(sh * 0.92, val * sh * 0.65)
                    pos1.append((px, sy1 - h1))
                    h2 = max(0.0, (val - 0.75) * sh * 0.75)
                    pos2.append((px, sy1 - min(sh * 0.7, h2)))
                    neg1.append((px, sy0))
                else:
                    pos1.append((px, sy1))
                    pos2.append((px, sy1))
                    hn = min(sh * 0.85, (-val) * sh * 0.65)
                    neg1.append((px, sy0 + hn))
            pos1.append((x1, sy1))
            pos2.append((x1, sy1))
            neg1.append((x1, sy0))
            els.append(path(poly_d(pos1, closed=True), fill=p["tint"], stroke=p["base"], sw=0.85, role="detail"))
            els.append(path(poly_d(pos2, closed=True), fill=p["base"], stroke=p["stroke"], sw=0.9, role="contour"))
            els.append(path(poly_d(neg1, closed=True), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    else:
        # 2x3 or 3x2 Small-Multiples / Sparkline Lattice with synchronized area curves & peak dots
        rows, cols = (3, 2) if (v % 4 == 2) else (2, 3)
        gx0, gy0, gx1, gy1 = 18.5, 20.0, 109.5, 104.0
        gap_x, gap_y = 5.5, 7.0
        cw = (gx1 - gx0 - (cols - 1) * gap_x) / cols
        ch = (gy1 - gy0 - (rows - 1) * gap_y) / rows
        pals = (p, p2, p3)
        end_dots: List[Tuple[float, float, float]] = []

        for r in range(rows):
            for c in range(cols):
                idx = r * cols + c
                pal = pals[idx % 3]
                bx = gx0 + c * (cw + gap_x)
                by = gy0 + r * (ch + gap_y)
                els.append(rect(bx, by, cw, ch, rx=2.0, fill=PG["tint"], stroke=PG["base"], sw=0.95, role="detail"))
                # Synchronized miniature trend sparkline
                spts: List[Tuple[float, float]] = []
                phase = idx * 0.95 + v * 0.35
                slope = ((idx % 3) - 1) * 0.25
                for k in range(9):
                    u = k / 8.0
                    yv = cl(0.48 + slope * (u - 0.5) + 0.28 * math.sin(4.4 * u + phase) + rng.uniform(-0.04, 0.04), 0.12, 0.90)
                    spts.append((bx + 2.0 + u * (cw - 4.0), by + ch - 2.5 - yv * (ch - 5.5)))
                area = spts + [(bx + cw - 2.0, by + ch - 1.5), (bx + 2.0, by + ch - 1.5)]
                els.append(path(poly_d(area, closed=True), fill=pal["tint"], stroke="none"))
                els.append(path(smooth_d(spts), fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
                end_dots.append((spts[-1][0], spts[-1][1], 1.85))
        els.append(batch_dots(end_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="contour"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "volcano_plot": a01_volcano_plot,
    "ma_dispersion_plot": a02_ma_dispersion_plot,
    "manhattan_gwas": a03_manhattan_gwas,
    "qq_genomic_inflation": a04_qq_genomic_inflation,
    "kaplan_meier_survival": a05_kaplan_meier_survival,
    "forest_meta_analysis": a06_forest_meta_analysis,
    "bland_altman_agreement": a07_bland_altman_agreement,
    "roc_auc_curve": a08_roc_auc_curve,
    "precision_recall_curve": a09_precision_recall_curve,
    "waterfall_tumor_response": a10_waterfall_tumor_response,
    "swimmer_patient_trajectory": a11_swimmer_patient_trajectory,
    "oncoprint_mutation_grid": a12_oncoprint_mutation_grid,
    "upset_intersection_plot": a13_upset_intersection_plot,
    "venn_euler_diagram": a14_venn_euler_diagram,
    "sankey_alluvial_flow": a15_sankey_alluvial_flow,
    "chord_interaction_ribbons": a16_chord_interaction_ribbons,
    "circos_genomic_rings": a17_circos_genomic_rings,
    "clustered_heatmap_dendrogram": a18_clustered_heatmap_dendrogram,
    "single_cell_dotplot": a19_single_cell_dotplot,
    "split_violin_swarm": a20_split_violin_swarm,
    "raincloud_plot": a21_raincloud_plot,
    "ridgeline_joyplot": a22_ridgeline_joyplot,
    "beeswarm_sig_brackets": a23_beeswarm_sig_brackets,
    "flow_cytometry_quadrant_contour": a24_flow_cytometry_quadrant_contour,
    "pca_umap_biplot": a25_pca_umap_biplot,
    "scree_cumulative_variance": a26_scree_cumulative_variance,
    "loess_gam_regression": a27_loess_gam_regression,
    "dose_response_4pl_hill": a28_dose_response_4pl_hill,
    "michaelis_menten_saturation": a29_michaelis_menten_saturation,
    "lineweaver_burk_double_reciprocal": a30_lineweaver_burk_double_reciprocal,
    "phase_plane_vector_field": a31_phase_plane_vector_field,
    "bifurcation_stability_diagram": a32_bifurcation_stability_diagram,
    "dag_causal_inference": a33_dag_causal_inference,
    "ppi_hub_module_network": a34_ppi_hub_module_network,
    "pathway_flux_stoichiometry": a35_pathway_flux_stoichiometry,
    "spatial_moran_variogram": a36_spatial_moran_variogram,
    "confusion_matrix_grid": a37_confusion_matrix_grid,
    "calibration_reliability_curve": a38_calibration_reliability_curve,
    "shap_beeswarm_summary": a39_shap_beeswarm_summary,
    "small_multiples_horizon_grid": a40_small_multiples_horizon_grid,
}


# ---------------------------------------------------------------------------
# 40 x 25 = 1,000 Domain-Parameterized Scientific Data Visualization Catalog
# ---------------------------------------------------------------------------

# Format per archetype:
# (arch_key, id_stem, category, base_tags, ontology, variants_list_of_25)
# Each variant tuple: (slug_suffix, title, extra_tags, palette, cfg_dict)

CATALOG_PART_A: List[Tuple[str, str, str, List[str], List[str], List[Tuple[str, str, List[str], str, Dict[str, Any]]]]] = [
    (
        "volcano_plot", "volcano", "dna-rna-crispr",
        ["volcano-plot", "differential-expression", "log2fc", "fdr"],
        ["EDAM:operation_3223", "STATO:0000175"],
        [
            ("bulk_rnaseq_deg", "Bulk RNA-Seq Differential Expression Volcano Plot", ["rnaseq", "deg"], "slate_blue", {"skew": 0.0, "mode": "bulk"}),
            ("pseudobulk_scrna", "Pseudobulk Single-Cell RNA-Seq Volcano Plot", ["scrna", "pseudobulk"], "sage_teal", {"skew": 0.3, "fc_off": 1.2, "mode": "pb"}),
            ("upregulated_bias", "Upregulated Gene-Enriched Volcano Plot", ["upregulated", "activation"], "terracotta", {"skew": 0.85, "x_shift": -3.0, "mode": "up"}),
            ("downregulated_bias", "Downregulated Gene-Enriched Volcano Plot", ["downregulated", "repression"], "slate_blue", {"skew": -0.85, "x_shift": 3.0, "mode": "dn"}),
            ("strict_bonferroni", "Strict Bonferroni Threshold Volcano Plot", ["bonferroni", "fwer"], "dusty_plum", {"p_off": -7.0, "mode": "bonf"}),
            ("relaxed_exploratory", "Exploratory Nominal-FDR Volcano Plot", ["exploratory", "screening"], "muted_ochre", {"p_off": 5.5, "fc_off": -2.0, "mode": "exp"}),
            ("proteomics_lfq", "Label-Free Quantitative Proteomics Volcano Plot", ["proteomics", "lfq"], "sage_teal", {"fc_off": -1.5, "p_off": -2.0, "mode": "prot"}),
            ("phosphoproteomics", "Phosphoproteomics Differential Site Volcano Plot", ["phosphoproteomics", "kinase"], "dusty_plum", {"skew": 0.5, "mode": "phos"}),
            ("metabolomics_lcms", "Untargeted Metabolomics Fold-Change Volcano Plot", ["metabolomics", "lcms"], "muted_ochre", {"skew": -0.3, "fc_off": 2.0, "mode": "met"}),
            ("lipidomics_class", "Differential Lipidomics Volcano Plot", ["lipidomics", "species"], "terracotta", {"skew": 0.4, "p_off": 2.0, "mode": "lip"}),
            ("atacseq_dar", "Chromatin Accessibility ATAC-Seq DAR Volcano Plot", ["atacseq", "chromatin"], "slate_blue", {"skew": 0.6, "mode": "atac"}),
            ("chipseq_diffbind", "Differential Histone ChIP-Seq Binding Volcano Plot", ["chipseq", "epigenetics"], "dusty_plum", {"skew": -0.45, "mode": "chip"}),
            ("methylation_dmr", "DNA Methylation Beta-Difference Volcano Plot", ["methylation", "dmr"], "sage_teal", {"x_shift": 1.5, "fc_off": -1.0, "mode": "meth"}),
            ("crispr_ko_screen", "Pooled CRISPR Knockout Screen Gene Volcano Plot", ["crispr", "essentiality"], "terracotta", {"skew": -0.75, "p_off": -4.0, "mode": "crisp"}),
            ("crispri_repress", "CRISPRi Perturbation Screen Volcano Plot", ["crispri", "perturbation"], "slate_blue", {"skew": -0.5, "mode": "crisi"}),
            ("crispra_activate", "CRISPRa Activation Screen Volcano Plot", ["crispra", "gain-of-function"], "muted_ochre", {"skew": 0.75, "mode": "crisa"}),
            ("cytokine_panel", "Multiplex Cytokine Differential Volcano Plot", ["cytokines", "immunology"], "terracotta", {"skew": 0.65, "fc_off": 1.5, "mode": "cyto"}),
            ("spatial_domain_de", "Spatial Transcriptomics Domain DE Volcano Plot", ["spatial", "niche"], "sage_teal", {"p_off": -3.0, "mode": "spat"}),
            ("isoform_splicing", "Alternative Splicing Delta-PSI Volcano Plot", ["splicing", "isoform"], "dusty_plum", {"fc_off": -2.2, "mode": "splic"}),
            ("microbiome_da", "Microbiome Differential Abundance Volcano Plot", ["microbiome", "taxa"], "muted_ochre", {"skew": -0.25, "mode": "micro"}),
            ("drug_perturbation", "Small-Molecule Transcriptomic Response Volcano Plot", ["pharmacology", "response"], "slate_blue", {"skew": -0.6, "p_off": 1.5, "mode": "drug"}),
            ("tumor_vs_normal", "Tumor Versus Adjacent Normal Volcano Plot", ["oncology", "biomarker"], "terracotta", {"skew": 0.45, "p_off": -5.0, "mode": "tum"}),
            ("cell_cycle_reg", "Cell-Cycle Phase Differential Volcano Plot", ["cell-cycle", "mitosis"], "sage_teal", {"skew": 0.2, "x_shift": -1.5, "mode": "cyc"}),
            ("shrinkage_lfc", "Bayesian LFC-Shrunk Differential Volcano Plot", ["shrinkage", "empirical-bayes"], "lab_graphite", {"fc_off": -1.8, "p_off": -1.5, "mode": "shrk"}),
            ("multi_cohort_meta", "Meta-Analyzed Differential Effect Volcano Plot", ["meta-analysis", "consensus"], "dusty_plum", {"p_off": -6.0, "fc_off": 1.0, "mode": "meta"}),
        ],
    ),
    (
        "ma_dispersion_plot", "ma_plot", "dna-rna-crispr",
        ["ma-plot", "mean-average", "fold-change", "dispersion"],
        ["EDAM:operation_3223", "STATO:0000185"],
        [
            ("rnaseq_unshrunk", "Unshrunk RNA-Seq Mean-Average (MA) Plot", ["rnaseq", "unshrunk"], "slate_blue", {"drift": 0.0, "mode": "unsh"}),
            ("rnaseq_shrunk_lfc", "Empirical-Bayes Shrunk LFC MA Plot", ["shrinkage", "lfc"], "sage_teal", {"drift": 0.5, "bias": -1.0, "mode": "shrk"}),
            ("low_count_funnel", "Low-Count Heteroscedastic Trumpet MA Plot", ["low-counts", "variance"], "terracotta", {"drift": -1.2, "mode": "lowc"}),
            ("tmm_normalized", "TMM-Normalized Library Size MA Plot", ["normalization", "tmm"], "slate_blue", {"drift": 0.2, "bias": 0.5, "mode": "tmm"}),
            ("loess_intensity_bias", "Intensity-Dependent LOESS Drift MA Plot", ["loess", "dye-bias"], "muted_ochre", {"drift": 5.5, "mode": "loess"}),
            ("quantile_norm_qc", "Post-Quantile Normalization QC MA Plot", ["quantile", "qc"], "sage_teal", {"drift": -0.4, "bias": 1.0, "mode": "qnorm"}),
            ("spikein_ercc_shift", "External Spike-In Global Shift MA Plot", ["spike-in", "global-shift"], "terracotta", {"bias": -6.0, "drift": 1.5, "mode": "spik"}),
            ("proteomics_tmt", "Isobaric TMT Proteomics Ratio-Intensity MA Plot", ["proteomics", "tmt"], "dusty_plum", {"drift": -2.0, "mode": "tmt"}),
            ("microarray_two_color", "Two-Channel Microarray M-vs-A Plot", ["microarray", "ratio"], "muted_ochre", {"drift": 4.2, "bias": 2.0, "mode": "arr"}),
            ("chipseq_peak_diff", "ChIP-Seq Differential Peak Intensity MA Plot", ["chipseq", "peaks"], "slate_blue", {"bias": -2.5, "mode": "chip"}),
            ("atacseq_accessibility", "ATAC-Seq Mean Accessibility Fold-Change MA Plot", ["atacseq", "open-chromatin"], "sage_teal", {"bias": 2.0, "drift": 1.8, "mode": "atac"}),
            ("scrna_pseudobulk_ma", "Single-Cell Pseudobulk Expression MA Plot", ["scrna", "pseudobulk"], "dusty_plum", {"drift": -1.5, "mode": "scpb"}),
            ("metabolomics_drift", "Metabolomics Ion-Abundance Drift MA Plot", ["metabolomics", "abundance"], "muted_ochre", {"drift": 3.5, "mode": "met"}),
            ("ribosome_profiling", "Ribosome Profiling Translation Efficiency MA Plot", ["riboseq", "translation"], "terracotta", {"bias": 1.5, "mode": "ribo"}),
            ("cut_and_run_diff", "CUT-and-RUN Differential Signal MA Plot", ["cut-and-run", "chromatin"], "slate_blue", {"drift": -2.6, "mode": "cnr"}),
            ("mirna_abundance", "Small Non-Coding RNA Differential MA Plot", ["mirna", "small-rna"], "dusty_plum", {"bias": -3.0, "mode": "mir"}),
            ("replicate_agreement", "Technical Replicate Concordance MA Plot", ["replicates", "qc"], "lab_graphite", {"drift": 0.0, "bias": 0.0, "mode": "rep"}),
            ("batch_pre_correction", "Pre-Batch Correction Skewed MA Plot", ["batch-effect", "skew"], "terracotta", {"drift": -5.0, "bias": 4.5, "mode": "bpre"}),
            ("batch_post_correction", "Post-Batch Correction Centered MA Plot", ["batch-effect", "corrected"], "sage_teal", {"drift": 0.3, "bias": -0.5, "mode": "bpst"}),
            ("crispr_guide_counts", "CRISPR sgRNA Count Fold-Change MA Plot", ["crispr", "sgrna"], "slate_blue", {"bias": -3.5, "mode": "sgrn"}),
            ("methylation_mval", "Methylation M-Value Mean-Difference MA Plot", ["methylation", "m-value"], "dusty_plum", {"drift": 2.4, "mode": "mval"}),
            ("hic_contact_diff", "Differential Chromatin Contact Intensity MA Plot", ["hi-c", "contacts"], "muted_ochre", {"drift": -3.2, "mode": "hic"}),
            ("spatial_spot_de", "Spatial Transcriptomics Spot-Mean MA Plot", ["spatial", "spots"], "sage_teal", {"bias": 1.8, "mode": "spot"}),
            ("cell_line_drug_ma", "Compound Dose Transcriptomic Shift MA Plot", ["drug-response", "perturbation"], "terracotta", {"drift": 2.8, "bias": -2.0, "mode": "cmpd"}),
            ("multi_tissue_ma", "Cross-Tissue Expression Dispersion MA Plot", ["tissue", "dispersion"], "lab_graphite", {"drift": -1.8, "mode": "tiss"}),
        ],
    ),
    (
        "manhattan_gwas", "manhattan", "dna-rna-crispr",
        ["manhattan-plot", "gwas", "genetics", "p-value"],
        ["EDAM:operation_3197", "EFO:0001444"],
        [
            ("human_autosome_gwas", "Human Autosomal GWAS Manhattan Skyline Plot", ["autosomes", "snp"], "slate_blue", {"n_chr": 10, "n_peaks": 3, "mode": "auto"}),
            ("polygenic_multi_loci", "Highly Polygenic Trait Multi-Locus Manhattan Plot", ["polygenic", "loci"], "sage_teal", {"n_chr": 12, "n_peaks": 4, "mode": "poly"}),
            ("mhc_dominant_peak", "MHC-Dominant Autoimmune GWAS Manhattan Plot", ["mhc", "autoimmune"], "terracotta", {"n_chr": 10, "n_peaks": 2, "mode": "mhc"}),
            ("rare_variant_burden", "Exome Rare-Variant Burden Manhattan Plot", ["exome", "rare-variant"], "dusty_plum", {"n_chr": 8, "n_peaks": 3, "mode": "rare"}),
            ("eqtl_trans_skyline", "Trans-eQTL Genomic Association Manhattan Plot", ["eqtl", "transcriptome"], "muted_ochre", {"n_chr": 10, "n_peaks": 4, "mode": "eqtl"}),
            ("pqtl_proteome_gwas", "Plasma Proteome pQTL Manhattan Skyline Plot", ["pqtl", "proteomics"], "slate_blue", {"n_chr": 12, "n_peaks": 3, "mode": "pqtl"}),
            ("ewas_methylation", "Epigenome-Wide Methylation EWAS Manhattan Plot", ["ewas", "cpg"], "sage_teal", {"n_chr": 10, "n_peaks": 3, "mode": "ewas"}),
            ("phewas_phenome", "Phenome-Wide Association (PheWAS) Manhattan Plot", ["phewas", "clinical"], "terracotta", {"n_chr": 8, "n_peaks": 4, "mode": "phew"}),
            ("twasa_gene_level", "Transcriptome-Wide TWAS Gene Manhattan Plot", ["twas", "imputed"], "dusty_plum", {"n_chr": 10, "n_peaks": 2, "mode": "twas"}),
            ("metabolite_mgwas", "Metabolite mGWAS Association Manhattan Plot", ["mgwas", "metabolism"], "muted_ochre", {"n_chr": 12, "n_peaks": 3, "mode": "mgwa"}),
            ("biobank_meta_gwas", "Multi-Biobank Meta-Analysis GWAS Manhattan Plot", ["meta-gwas", "biobank"], "slate_blue", {"n_chr": 12, "n_peaks": 4, "mode": "meta"}),
            ("multi_ancestry_gwas", "Cross-Ancestry Fine-Mapped GWAS Manhattan Plot", ["multi-ancestry", "fine-mapping"], "sage_teal", {"n_chr": 10, "n_peaks": 3, "mode": "anc"}),
            ("cnv_association", "Copy-Number Variation GWAS Manhattan Plot", ["cnv", "structural-variant"], "terracotta", {"n_chr": 8, "n_peaks": 2, "mode": "cnv"}),
            ("pharmacogenomics_gwas", "Pharmacogenomics Drug-Response Manhattan Plot", ["pharmacogenomics", "adme"], "dusty_plum", {"n_chr": 10, "n_peaks": 2, "mode": "pgx"}),
            ("plant_crop_gwas", "Crop Agronomic Trait GWAS Manhattan Plot", ["plant-genetics", "qtl"], "muted_ochre", {"n_chr": 8, "n_peaks": 3, "mode": "crop"}),
            ("livestock_selection", "Genomic Selection Sweep Fst Manhattan Plot", ["selection-sweep", "fst"], "sage_teal", {"n_chr": 10, "n_peaks": 3, "mode": "fst"}),
            ("microbial_gwas", "Bacterial Pangenome GWAS Manhattan Plot", ["microbial-gwas", "amr"], "terracotta", {"n_chr": 8, "n_peaks": 3, "mode": "bac"}),
            ("somatic_hotspot", "Cancer Somatic Driver Recurrence Manhattan Plot", ["somatic", "oncology"], "slate_blue", {"n_chr": 12, "n_peaks": 4, "mode": "som"}),
            ("brain_imaging_gwas", "Neuroimaging Endophenotype GWAS Manhattan Plot", ["neuroimaging", "genetics"], "dusty_plum", {"n_chr": 10, "n_peaks": 3, "mode": "img"}),
            ("sex_stratified_gwas", "Sex-Stratified Interaction GWAS Manhattan Plot", ["interaction", "stratified"], "muted_ochre", {"n_chr": 10, "n_peaks": 2, "mode": "sex"}),
            ("gene_environment_gxe", "Gene-by-Environment GxE GWAS Manhattan Plot", ["gxe", "environment"], "sage_teal", {"n_chr": 8, "n_peaks": 2, "mode": "gxe"}),
            ("chromatin_caqtl", "Chromatin Accessibility caQTL Manhattan Plot", ["caqtl", "regulatory"], "slate_blue", {"n_chr": 12, "n_peaks": 3, "mode": "caq"}),
            ("splicing_sqtl", "RNA Splicing sQTL Genomic Manhattan Plot", ["sqtl", "splicing"], "dusty_plum", {"n_chr": 10, "n_peaks": 3, "mode": "sqtl"}),
            ("longevity_survival", "Time-to-Event Survival GWAS Manhattan Plot", ["survival-gwas", "longevity"], "terracotta", {"n_chr": 8, "n_peaks": 2, "mode": "surv"}),
            ("single_cell_eqtl", "Cell-Type-Specific sc-eQTL Manhattan Plot", ["sc-eqtl", "single-cell"], "lab_graphite", {"n_chr": 10, "n_peaks": 4, "mode": "sceq"}),
        ],
    ),
    (
        "qq_genomic_inflation", "qq_plot", "dna-rna-crispr",
        ["qq-plot", "quantile-quantile", "genomic-inflation", "p-value"],
        ["STATO:0000240", "EDAM:operation_2238"],
        [
            ("gwas_polygenic_tail", "GWAS Polygenic Tail Departure Q-Q Plot", ["gwas", "polygenic"], "slate_blue", {"inflation": 0.05, "lift_start": 0.50, "heavy_tail": 0.35}),
            ("well_calibrated_null", "Well-Calibrated Null Uniformity Q-Q Plot", ["null", "calibrated"], "sage_teal", {"inflation": 0.01, "lift_start": 0.72, "heavy_tail": 0.10}),
            ("genomic_inflation_hi", "Population-Stratified Inflated Lambda Q-Q Plot", ["inflation", "stratification"], "terracotta", {"inflation": 0.24, "lift_start": 0.30, "heavy_tail": 0.42}),
            ("gc_corrected_qq", "Genomic-Control Corrected GWAS Q-Q Plot", ["genomic-control", "corrected"], "slate_blue", {"inflation": 0.02, "lift_start": 0.58, "heavy_tail": 0.28}),
            ("lmm_kinship_qq", "Linear Mixed-Model Kinship-Adjusted Q-Q Plot", ["lmm", "kinship"], "sage_teal", {"inflation": 0.03, "lift_start": 0.54, "heavy_tail": 0.30}),
            ("rare_variant_skat", "Rare-Variant SKAT Burden Test Q-Q Plot", ["skat", "rare-variant"], "dusty_plum", {"inflation": 0.06, "lift_start": 0.62, "heavy_tail": 0.24}),
            ("eqtl_cis_enrichment", "Cis-eQTL Enriched Association Q-Q Plot", ["eqtl", "enrichment"], "muted_ochre", {"inflation": 0.14, "lift_start": 0.38, "heavy_tail": 0.40}),
            ("ewas_epigenome_qq", "EWAS Epigenome-Wide Association Q-Q Plot", ["ewas", "methylation"], "dusty_plum", {"inflation": 0.11, "lift_start": 0.44, "heavy_tail": 0.32}),
            ("rnaseq_wald_qq", "Differential Expression Wald Test Q-Q Plot", ["rnaseq", "wald"], "slate_blue", {"inflation": 0.16, "lift_start": 0.36, "heavy_tail": 0.38}),
            ("residual_normality", "Linear Model Residual Normality Q-Q Plot", ["residuals", "normality"], "lab_graphite", {"inflation": 0.02, "lift_start": 0.68, "heavy_tail": 0.16}),
            ("heavy_tailed_t", "Heavy-Tailed Student-t Quantile Q-Q Plot", ["heavy-tail", "t-distribution"], "terracotta", {"inflation": 0.09, "lift_start": 0.46, "heavy_tail": 0.45}),
            ("permutation_null_qq", "Empirical Permutation Null Calibration Q-Q Plot", ["permutation", "calibration"], "sage_teal", {"inflation": 0.015, "lift_start": 0.70, "heavy_tail": 0.12}),
            ("case_control_imbal", "Case-Control Saddlepoint Approximation Q-Q Plot", ["saddlepoint", "imbalanced"], "muted_ochre", {"inflation": 0.04, "lift_start": 0.60, "heavy_tail": 0.22}),
            ("meta_analysis_qq", "Fixed-Effects Meta-Analysis GWAS Q-Q Plot", ["meta-analysis", "gwas"], "slate_blue", {"inflation": 0.08, "lift_start": 0.48, "heavy_tail": 0.36}),
            ("interaction_gxe_qq", "Gene-Environment Interaction Test Q-Q Plot", ["gxe", "interaction"], "dusty_plum", {"inflation": 0.07, "lift_start": 0.56, "heavy_tail": 0.25}),
            ("single_cell_de_qq", "Single-Cell Pseudobulk Null Control Q-Q Plot", ["single-cell", "type-i-error"], "sage_teal", {"inflation": 0.035, "lift_start": 0.64, "heavy_tail": 0.18}),
            ("pseudorep_inflated", "Cell-Level Pseudoreplication Inflated Q-Q Plot", ["pseudoreplication", "bias"], "terracotta", {"inflation": 0.28, "lift_start": 0.26, "heavy_tail": 0.46}),
            ("spatial_autocorr_qq", "Spatial Autocorrelation Corrected Q-Q Plot", ["spatial", "autocorrelation"], "muted_ochre", {"inflation": 0.055, "lift_start": 0.52, "heavy_tail": 0.27}),
            ("chi_square_df1", "Chi-Square 1-df Test Statistic Q-Q Plot", ["chi-square", "goodness-of-fit"], "lab_graphite", {"inflation": 0.045, "lift_start": 0.55, "heavy_tail": 0.31}),
            ("ldsc_intercept_qq", "LD-Score Regression Intercept Diagnostic Q-Q Plot", ["ldsc", "heritability"], "slate_blue", {"inflation": 0.12, "lift_start": 0.40, "heavy_tail": 0.39}),
            ("proteome_pqtl_qq", "Proteome-Wide pQTL Discovery Q-Q Plot", ["pqtl", "proteomics"], "sage_teal", {"inflation": 0.10, "lift_start": 0.42, "heavy_tail": 0.37}),
            ("metabolome_qq", "Metabolome-Wide Association Q-Q Plot", ["metabolomics", "association"], "muted_ochre", {"inflation": 0.085, "lift_start": 0.47, "heavy_tail": 0.33}),
            ("phewas_clinical_qq", "PheWAS Clinical Diagnosis Association Q-Q Plot", ["phewas", "ehr"], "terracotta", {"inflation": 0.13, "lift_start": 0.43, "heavy_tail": 0.34}),
            ("somatic_driver_qq", "Somatic Mutation Recurrence Driver Q-Q Plot", ["somatic", "oncology"], "dusty_plum", {"inflation": 0.065, "lift_start": 0.59, "heavy_tail": 0.41}),
            ("crispr_screen_qq", "CRISPR Essentiality Gene-Score Q-Q Plot", ["crispr", "screen"], "slate_blue", {"inflation": 0.075, "lift_start": 0.51, "heavy_tail": 0.35}),
        ],
    ),
    (
        "kaplan_meier_survival", "kaplan_meier", "clinical-medical",
        ["kaplan-meier", "survival-analysis", "censored", "hazard-ratio"],
        ["STATO:0000237", "NCIT:C17177"],
        [
            ("os_two_arm_rct", "Two-Arm Overall Survival Kaplan-Meier Curve", ["overall-survival", "rct"], "slate_blue", {"arms": 2, "crossing": False}),
            ("pfs_oncology_trial", "Progression-Free Survival Kaplan-Meier Curve", ["pfs", "oncology"], "sage_teal", {"arms": 2, "crossing": False}),
            ("three_arm_dose", "Three-Arm Dose-Stratified Kaplan-Meier Curve", ["three-arm", "dose"], "slate_blue", {"arms": 3, "crossing": False}),
            ("delayed_immunotherapy", "Delayed-Separation Immunotherapy Survival Curve", ["immunotherapy", "delayed-effect"], "terracotta", {"arms": 2, "crossing": True}),
            ("biomarker_high_low", "Biomarker High-vs-Low Survival Stratification", ["biomarker", "prognostic"], "dusty_plum", {"arms": 2, "crossing": False}),
            ("biomarker_tertiles", "Biomarker Tertile Three-Group Survival Curve", ["tertiles", "stratification"], "muted_ochre", {"arms": 3, "crossing": False}),
            ("dfs_adjuvant_trial", "Disease-Free Survival Adjuvant Therapy Curve", ["dfs", "adjuvant"], "sage_teal", {"arms": 2, "crossing": False}),
            ("rfs_post_resection", "Recurrence-Free Post-Resection Survival Curve", ["rfs", "surgery"], "slate_blue", {"arms": 2, "crossing": False}),
            ("mace_cardiology", "Cardiovascular Event-Free Survival Curve", ["cardiology", "mace"], "terracotta", {"arms": 2, "crossing": False}),
            ("graft_survival_tx", "Allograft Organ Transplant Survival Curve", ["transplant", "allograft"], "sage_teal", {"arms": 3, "crossing": False}),
            ("preclinical_mouse", "Preclinical Murine Xenograft Survival Curve", ["preclinical", "xenograft"], "dusty_plum", {"arms": 3, "crossing": False}),
            ("genetic_ko_lifespan", "Genetic Knockout Organism Lifespan Curve", ["aging", "lifespan"], "muted_ochre", {"arms": 2, "crossing": False}),
            ("crossing_hazards", "Non-Proportional Crossing-Hazards Survival Curve", ["non-proportional", "rmst"], "terracotta", {"arms": 2, "crossing": True}),
            ("cure_fraction_plateau", "Long-Term Tail-Plateau Survival Curve", ["cure-fraction", "plateau"], "slate_blue", {"arms": 2, "crossing": False}),
            ("subpopulation_stage", "Tumor Stage I-III Stratified Survival Curve", ["staging", "oncology"], "dusty_plum", {"arms": 3, "crossing": False}),
            ("antibiotic_clearance", "Infection Time-to-Clearance Survival Curve", ["infectious-disease", "clearance"], "sage_teal", {"arms": 2, "crossing": False}),
            ("vaccine_efficacy_km", "Vaccine Cumulative Event-Free Survival Curve", ["vaccine", "efficacy"], "slate_blue", {"arms": 2, "crossing": False}),
            ("renal_esrd_free", "Renal Failure-Free Clinical Survival Curve", ["nephrology", "esrd"], "muted_ochre", {"arms": 2, "crossing": False}),
            ("neuro_disability_free", "Neurological Disability-Free Survival Curve", ["neurology", "progression"], "dusty_plum", {"arms": 3, "crossing": False}),
            ("cart_remission_dur", "CAR-T Durability of Remission Survival Curve", ["cell-therapy", "remission"], "terracotta", {"arms": 2, "crossing": False}),
            ("competing_risk_cif", "Competing-Risk Event-Free Survival Curve", ["competing-risk", "cif"], "lab_graphite", {"arms": 2, "crossing": True}),
            ("landmark_6mo_km", "Landmark-Conditioned Survival Curve", ["landmark", "immortal-time"], "slate_blue", {"arms": 2, "crossing": False}),
            ("heavy_censoring_km", "Heavily Right-Censored Interim Survival Curve", ["interim-analysis", "censored"], "sage_teal", {"arms": 2, "crossing": False}),
            ("molecular_subtype_km", "Molecular Subtype Prognostic Survival Curve", ["subtypes", "genomics"], "dusty_plum", {"arms": 3, "crossing": False}),
            ("meta_ipd_survival", "Individual-Patient Pooled Survival Curve", ["ipd-meta", "pooled"], "muted_ochre", {"arms": 2, "crossing": False}),
        ],
    ),
    (
        "forest_meta_analysis", "forest_plot", "clinical-medical",
        ["forest-plot", "meta-analysis", "odds-ratio", "confidence-interval"],
        ["STATO:0000462", "NCIT:C17886"],
        [
            ("random_effects_or", "Random-Effects Meta-Analysis Odds Ratio Forest Plot", ["random-effects", "or"], "slate_blue", {"n_studies": 7, "favor_right": False, "mode": "re_or"}),
            ("fixed_effect_rr", "Fixed-Effect Meta-Analysis Risk Ratio Forest Plot", ["fixed-effect", "risk-ratio"], "sage_teal", {"n_studies": 6, "favor_right": False, "mode": "fe_rr"}),
            ("hazard_ratio_os", "Overall Survival Hazard Ratio Forest Plot", ["hazard-ratio", "oncology"], "terracotta", {"n_studies": 8, "favor_right": False, "mode": "hr_os"}),
            ("subgroup_biomarker", "Clinical Trial Subgroup Interaction Forest Plot", ["subgroup", "rct"], "slate_blue", {"n_studies": 7, "favor_right": True, "mode": "subg"}),
            ("gwas_cohort_meta", "Multi-Cohort GWAS Effect-Size Forest Plot", ["gwas", "cohort"], "dusty_plum", {"n_studies": 6, "favor_right": True, "mode": "gwas"}),
            ("smd_hedges_g", "Standardized Mean Difference Forest Plot", ["smd", "hedges-g"], "muted_ochre", {"n_studies": 7, "favor_right": True, "mode": "smd"}),
            ("diagnostic_dor", "Diagnostic Odds Ratio Meta-Analysis Forest Plot", ["diagnostic", "dor"], "sage_teal", {"n_studies": 6, "favor_right": True, "mode": "dor"}),
            ("network_meta_nma", "Network Meta-Analysis Treatment Contrast Forest Plot", ["network-meta", "nma"], "slate_blue", {"n_studies": 8, "favor_right": False, "mode": "nma"}),
            ("mr_snp_walds", "Mendelian Randomization SNP Wald Forest Plot", ["mendelian-randomization", "iv"], "dusty_plum", {"n_studies": 7, "favor_right": True, "mode": "mr"}),
            ("cox_multivariable", "Multivariable Cox Regression Hazard Forest Plot", ["cox", "multivariable"], "terracotta", {"n_studies": 6, "favor_right": True, "mode": "cox"}),
            ("logistic_risk_factors", "Clinical Risk-Factor Adjusted OR Forest Plot", ["logistic", "epidemiology"], "slate_blue", {"n_studies": 8, "favor_right": True, "mode": "logr"}),
            ("vaccine_efficacy_ve", "Multi-Site Vaccine Efficacy Forest Plot", ["vaccine", "efficacy"], "sage_teal", {"n_studies": 6, "favor_right": False, "mode": "vax"}),
            ("adverse_event_safety", "Treatment Safety Adverse-Event Risk Forest Plot", ["safety", "pharmacovigilance"], "terracotta", {"n_studies": 7, "favor_right": True, "mode": "ae"}),
            ("preclinical_animal", "Preclinical Systematic Review Forest Plot", ["preclinical", "systematic-review"], "muted_ochre", {"n_studies": 7, "favor_right": False, "mode": "anim"}),
            ("eqtl_multi_tissue", "Multi-Tissue eQTL Effect-Size Forest Plot", ["eqtl", "tissues"], "dusty_plum", {"n_studies": 8, "favor_right": True, "mode": "eqtl"}),
            ("high_heterogeneity", "High-Heterogeneity I-Squared Meta Forest Plot", ["heterogeneity", "i-squared"], "terracotta", {"n_studies": 7, "null_shift": -4.0, "favor_right": True, "mode": "het"}),
            ("null_consensus", "Null-Effect Consensus Meta-Analysis Forest Plot", ["null-effect", "equivalence"], "lab_graphite", {"n_studies": 6, "null_shift": 3.0, "favor_right": False, "mode": "null"}),
            ("leave_one_out_sens", "Leave-One-Out Sensitivity Forest Plot", ["sensitivity", "leave-one-out"], "slate_blue", {"n_studies": 7, "favor_right": False, "mode": "loo"}),
            ("cumulative_chrono", "Chronological Cumulative Meta-Analysis Forest Plot", ["cumulative", "chronological"], "sage_teal", {"n_studies": 8, "favor_right": False, "mode": "cum"}),
            ("dose_stratified_meta", "Dose-Response Stratified Meta Forest Plot", ["dose-response", "stratified"], "muted_ochre", {"n_studies": 6, "favor_right": False, "mode": "dose"}),
            ("biomarker_validation", "External Cohort Biomarker Validation Forest Plot", ["validation", "biomarker"], "dusty_plum", {"n_studies": 7, "favor_right": True, "mode": "val"}),
            ("microbiome_meta", "Cross-Study Microbiome Association Forest Plot", ["microbiome", "cross-study"], "sage_teal", {"n_studies": 6, "favor_right": True, "mode": "mic"}),
            ("omics_pathway_meta", "Cross-Cohort Pathway Enrichment Forest Plot", ["pathway", "multi-cohort"], "slate_blue", {"n_studies": 8, "favor_right": True, "mode": "path"}),
            ("surgical_outcome", "Surgical Intervention Trial Meta Forest Plot", ["surgery", "clinical-trial"], "terracotta", {"n_studies": 6, "favor_right": False, "mode": "surg"}),
            ("diagnostic_sens_spec", "Pooled Assay Sensitivity Meta Forest Plot", ["assay", "sensitivity"], "lab_graphite", {"n_studies": 7, "null_shift": -6.0, "favor_right": True, "mode": "sens"}),
        ],
    ),
    (
        "bland_altman_agreement", "bland_altman", "clinical-medical",
        ["bland-altman", "agreement", "bias", "limits-of-agreement"],
        ["STATO:0000463", "OBI:0000175"],
        [
            ("clinical_assay_comp", "Clinical Assay Method-Comparison Bland-Altman Plot", ["assay-validation", "clinical"], "slate_blue", {"bias": -2.0, "prop_slope": 0.0, "mode": "clin"}),
            ("zero_bias_tight", "Zero-Bias High-Concordance Bland-Altman Plot", ["zero-bias", "concordance"], "sage_teal", {"bias": 0.0, "prop_slope": 0.0, "mode": "zero"}),
            ("positive_sys_bias", "Positive Systematic Bias Bland-Altman Plot", ["systematic-bias", "positive"], "terracotta", {"bias": -9.0, "prop_slope": 0.0, "mode": "posb"}),
            ("negative_sys_bias", "Negative Systematic Bias Bland-Altman Plot", ["systematic-bias", "negative"], "dusty_plum", {"bias": 8.5, "prop_slope": 0.0, "mode": "negb"}),
            ("proportional_bias_up", "Upward Proportional-Bias Bland-Altman Plot", ["proportional-bias", "slope"], "terracotta", {"bias": -1.5, "prop_slope": -0.85, "mode": "pbu"}),
            ("proportional_bias_dn", "Downward Proportional-Bias Bland-Altman Plot", ["proportional-bias", "heteroscedastic"], "muted_ochre", {"bias": 2.0, "prop_slope": 0.85, "mode": "pbd"}),
            ("inter_rater_radiology", "Inter-Rater Radiology Measurement Bland-Altman Plot", ["inter-rater", "imaging"], "slate_blue", {"bias": -3.0, "prop_slope": -0.2, "mode": "rad"}),
            ("wearable_sensor_val", "Biosensor Versus Reference Standard Bland-Altman Plot", ["biosensor", "validation"], "sage_teal", {"bias": 3.5, "prop_slope": 0.15, "mode": "wear"}),
            ("poct_glucose_loa", "Point-of-Care Analyzer LoA Bland-Altman Plot", ["point-of-care", "diagnostics"], "muted_ochre", {"bias": -4.0, "prop_slope": 0.0, "mode": "poct"}),
            ("echocardiography_ef", "Cardiac Ejection-Fraction Agreement Bland-Altman Plot", ["cardiology", "ultrasound"], "terracotta", {"bias": 1.5, "prop_slope": -0.25, "mode": "echo"}),
            ("mri_volumetry_rep", "MRI Brain Volumetry Repeatability Bland-Altman Plot", ["mri", "repeatability"], "dusty_plum", {"bias": -1.0, "prop_slope": 0.0, "mode": "mri"}),
            ("lcms_vs_elisa", "LC-MS Versus Immunoassay Agreement Bland-Altman Plot", ["lcms", "immunoassay"], "slate_blue", {"bias": -6.0, "prop_slope": -0.4, "mode": "lcms"}),
            ("qpcr_vs_ddpcr", "qPCR Versus Digital PCR Agreement Bland-Altman Plot", ["qpcr", "digital-pcr"], "sage_teal", {"bias": 2.5, "prop_slope": 0.1, "mode": "pcr"}),
            ("rnaseq_vs_targeted", "RNA-Seq Versus Targeted Panel Bland-Altman Plot", ["rnaseq", "targeted"], "dusty_plum", {"bias": -3.5, "prop_slope": 0.3, "mode": "rna"}),
            ("spirometry_fev1", "Spirometry Reproducibility Bland-Altman Plot", ["pulmonary", "reproducibility"], "lab_graphite", {"bias": 0.8, "prop_slope": 0.0, "mode": "spir"}),
            ("bp_cuff_calibration", "Arterial Blood Pressure Method Bland-Altman Plot", ["hemodynamics", "calibration"], "terracotta", {"bias": 5.0, "prop_slope": -0.15, "mode": "bp"}),
            ("pathology_ki67_score", "Digital Pathology Scoring Agreement Bland-Altman Plot", ["pathology", "scoring"], "muted_ochre", {"bias": -5.0, "prop_slope": 0.35, "mode": "path"}),
            ("batch_retest_qc", "Test-Retest Instrument Drift Bland-Altman Plot", ["test-retest", "qc"], "lab_graphite", {"bias": 4.0, "prop_slope": 0.25, "mode": "qc"}),
            ("log_ratio_loa", "Log-Transformed Ratio-Limits Bland-Altman Plot", ["log-ratio", "multiplicative"], "slate_blue", {"bias": -2.5, "prop_slope": 0.0, "mode": "logr"}),
            ("percent_diff_ba", "Percentage-Difference Agreement Bland-Altman Plot", ["percent-difference", "loa"], "sage_teal", {"bias": 1.2, "prop_slope": -0.1, "mode": "pct"}),
            ("metabolite_kit_comp", "Metabolite Quantification Kit Bland-Altman Plot", ["metabolomics", "kit-comparison"], "muted_ochre", {"bias": -4.5, "prop_slope": 0.2, "mode": "mkit"}),
            ("cell_counter_comp", "Automated Versus Manual Cell-Count Bland-Altman Plot", ["hematology", "cell-counting"], "dusty_plum", {"bias": 3.0, "prop_slope": -0.3, "mode": "cell"}),
            ("single_cell_deconv", "Bulk Deconvolution Versus Ground-Truth Bland-Altman", ["deconvolution", "benchmark"], "slate_blue", {"bias": -1.8, "prop_slope": 0.22, "mode": "decv"}),
            ("pharmacokinetic_auc", "Bioequivalence PK Exposure Agreement Bland-Altman", ["pharmacokinetics", "bioequivalence"], "sage_teal", {"bias": 0.5, "prop_slope": 0.0, "mode": "pk"}),
            ("spatial_stain_norm", "Stain-Normalization Concordance Bland-Altman Plot", ["histology", "normalization"], "lab_graphite", {"bias": -2.2, "prop_slope": -0.12, "mode": "stai"}),
        ],
    ),
    (
        "roc_auc_curve", "roc_auc", "clinical-medical",
        ["roc-curve", "auc", "sensitivity", "specificity"],
        ["STATO:0000274", "EDAM:data_2048"],
        [
            ("high_auc_diagnostic", "High-AUC Diagnostic Classifier ROC Curve", ["diagnostic", "classifier"], "slate_blue", {"k1": 0.12, "k2": 0.38, "n_curves": 2}),
            ("multi_model_bench", "Three-Model Benchmark Comparison ROC Curve", ["benchmark", "multi-model"], "sage_teal", {"k1": 0.15, "k2": 0.34, "n_curves": 3}),
            ("youden_cutoff_roc", "Optimal Youden-Index Operating Point ROC Curve", ["youden-j", "threshold"], "terracotta", {"k1": 0.18, "k2": 0.45, "n_curves": 2}),
            ("biomarker_panel_roc", "Multi-Biomarker Signature ROC AUC Curve", ["biomarker", "signature"], "dusty_plum", {"k1": 0.14, "k2": 0.42, "n_curves": 3}),
            ("liquid_biopsy_ctdna", "Liquid Biopsy ctDNA Early-Detection ROC Curve", ["liquid-biopsy", "ctdna"], "slate_blue", {"k1": 0.16, "k2": 0.48, "n_curves": 2}),
            ("radiomics_imaging", "Medical Imaging Radiomics Classifier ROC Curve", ["radiomics", "imaging"], "sage_teal", {"k1": 0.20, "k2": 0.44, "n_curves": 2}),
            ("polygenic_risk_roc", "Polygenic Risk Score Clinical Utility ROC Curve", ["prs", "genomics"], "muted_ochre", {"k1": 0.32, "k2": 0.58, "n_curves": 3}),
            ("sepsis_early_warn", "ICU Sepsis Early-Warning Predictor ROC Curve", ["sepsis", "clinical-ai"], "terracotta", {"k1": 0.19, "k2": 0.40, "n_curves": 2}),
            ("variant_pathogenicity", "Variant Pathogenicity Predictor ROC AUC Curve", ["variant-effect", "genomics"], "dusty_plum", {"k1": 0.11, "k2": 0.32, "n_curves": 3}),
            ("drug_target_binding", "Virtual Screening Compound Enrichment ROC Curve", ["virtual-screening", "drug-discovery"], "slate_blue", {"k1": 0.13, "k2": 0.36, "n_curves": 2}),
            ("epitope_mhc_bind", "Peptide-MHC Epitope Binding ROC AUC Curve", ["immunology", "epitope"], "sage_teal", {"k1": 0.17, "k2": 0.41, "n_curves": 2}),
            ("pathology_wsi_ai", "Whole-Slide Histopathology Classifier ROC Curve", ["pathology", "deep-learning"], "terracotta", {"k1": 0.10, "k2": 0.30, "n_curves": 3}),
            ("protein_ppi_pred", "Protein-Protein Interaction Predictor ROC Curve", ["ppi", "structural-bio"], "dusty_plum", {"k1": 0.22, "k2": 0.46, "n_curves": 2}),
            ("microbiome_disease", "Gut Microbiome Disease Classifier ROC Curve", ["microbiome", "diagnostics"], "muted_ochre", {"k1": 0.26, "k2": 0.52, "n_curves": 2}),
            ("external_val_drop", "Internal Versus External Validation ROC Curve", ["external-validation", "generalization"], "slate_blue", {"k1": 0.16, "k2": 0.35, "n_curves": 2}),
            ("time_dependent_roc", "Time-Dependent Survival Predictor ROC Curve", ["time-dependent", "survival"], "sage_teal", {"k1": 0.24, "k2": 0.49, "n_curves": 3}),
            ("splice_site_pred", "Splice-Disrupting Variant Classifier ROC Curve", ["splicing", "genomics"], "dusty_plum", {"k1": 0.14, "k2": 0.39, "n_curves": 2}),
            ("toxicity_herg_roc", "Cardiotoxicity Screening Classifier ROC Curve", ["toxicology", "safety"], "terracotta", {"k1": 0.21, "k2": 0.43, "n_curves": 2}),
            ("cell_type_annot_roc", "Single-Cell Reference Classifier ROC Curve", ["single-cell", "annotation"], "slate_blue", {"k1": 0.09, "k2": 0.28, "n_curves": 2}),
            ("crispr_offtarget_roc", "CRISPR Off-Target Cleavage Predictor ROC Curve", ["crispr", "off-target"], "muted_ochre", {"k1": 0.15, "k2": 0.37, "n_curves": 3}),
            ("clinical_triage_roc", "Emergency Triage Risk-Score ROC AUC Curve", ["triage", "risk-score"], "terracotta", {"k1": 0.23, "k2": 0.50, "n_curves": 2}),
            ("metabolomic_screen", "Newborn Metabolic Screening ROC AUC Curve", ["metabolomics", "screening"], "sage_teal", {"k1": 0.11, "k2": 0.33, "n_curves": 2}),
            ("antibiotic_amr_roc", "Antimicrobial Resistance Genomic ROC Curve", ["amr", "microbiology"], "dusty_plum", {"k1": 0.13, "k2": 0.40, "n_curves": 3}),
            ("cross_val_fold_roc", "Cross-Validated Ensemble Model ROC Curve", ["cross-validation", "ensemble"], "lab_graphite", {"k1": 0.18, "k2": 0.36, "n_curves": 3}),
            ("partial_auc_highspec", "High-Specificity Screening ROC AUC Curve", ["high-specificity", "partial-auc"], "slate_blue", {"k1": 0.14, "k2": 0.47, "n_curves": 2}),
        ],
    ),
    (
        "precision_recall_curve", "pr_auc", "signaling-arrows",
        ["precision-recall", "pr-auc", "imbalanced-classification", "f1-score"],
        ["STATO:0000416", "EDAM:data_2048"],
        [
            ("rare_disease_pr", "Rare-Disease Imbalanced Classifier PR-AUC Curve", ["rare-disease", "imbalanced"], "slate_blue", {"prevalence": 0.12, "pow1": 4.0, "pow2": 1.8}),
            ("enhancer_promoter_pr", "Enhancer-Promoter Link Predictor PR-AUC Curve", ["enhancer", "genomics"], "sage_teal", {"prevalence": 0.15, "pow1": 3.6, "pow2": 1.7}),
            ("somatic_variant_call", "Low-VAF Somatic Variant Caller PR-AUC Curve", ["variant-calling", "somatic"], "terracotta", {"prevalence": 0.10, "pow1": 4.6, "pow2": 2.1}),
            ("tf_binding_chip_pr", "Transcription Factor ChIP Peak Predictor PR Curve", ["tf-binding", "epigenetics"], "dusty_plum", {"prevalence": 0.18, "pow1": 3.4, "pow2": 1.6}),
            ("virtual_hit_screen", "Ultra-Large Library Hit Discovery PR-AUC Curve", ["hit-discovery", "screening"], "muted_ochre", {"prevalence": 0.08, "pow1": 4.2, "pow2": 1.9}),
            ("ppi_interface_pr", "Residue-Level Interface Contact PR-AUC Curve", ["protein-interface", "structural"], "slate_blue", {"prevalence": 0.16, "pow1": 3.8, "pow2": 2.0}),
            ("neoantigen_mhc_pr", "Tumor Neoantigen Presentation PR-AUC Curve", ["neoantigen", "immunology"], "terracotta", {"prevalence": 0.11, "pow1": 3.9, "pow2": 1.6}),
            ("grn_edge_recovery", "Gene Regulatory Network Edge Recovery PR Curve", ["grn", "network-inference"], "sage_teal", {"prevalence": 0.14, "pow1": 3.1, "pow2": 1.5}),
            ("splice_junction_pr", "Cryptic Splice-Site Detection PR-AUC Curve", ["splicing", "rna"], "dusty_plum", {"prevalence": 0.13, "pow1": 4.4, "pow2": 2.2}),
            ("drug_repurposing_pr", "Drug-Indication Repurposing Link PR-AUC Curve", ["drug-repurposing", "pharmacology"], "muted_ochre", {"prevalence": 0.09, "pow1": 3.5, "pow2": 1.7}),
            ("rare_cell_detection", "Rare Cell-State Detection PR-AUC Curve", ["single-cell", "rare-population"], "slate_blue", {"prevalence": 0.12, "pow1": 4.1, "pow2": 1.8}),
            ("adverse_drug_rxn", "Pharmacovigilance Signal Detection PR-AUC Curve", ["pharmacovigilance", "safety"], "terracotta", {"prevalence": 0.15, "pow1": 3.3, "pow2": 1.6}),
            ("anomaly_qc_pr", "Sequencing Artifact Anomaly Detection PR Curve", ["anomaly-detection", "qc"], "lab_graphite", {"prevalence": 0.10, "pow1": 4.5, "pow2": 2.0}),
            ("clinical_readmit_pr", "Hospital Readmission Risk Predictor PR-AUC Curve", ["clinical-ai", "readmission"], "sage_teal", {"prevalence": 0.22, "pow1": 3.2, "pow2": 1.8}),
            ("structural_var_pr", "Long-Read Structural Variant Caller PR-AUC Curve", ["structural-variants", "long-read"], "dusty_plum", {"prevalence": 0.14, "pow1": 4.8, "pow2": 2.3}),
            ("crispr_essential_pr", "Essential Gene Classification PR-AUC Curve", ["crispr", "essentiality"], "muted_ochre", {"prevalence": 0.20, "pow1": 4.3, "pow2": 2.1}),
            ("active_site_pred_pr", "Enzyme Catalytic Site Prediction PR-AUC Curve", ["enzyme", "active-site"], "slate_blue", {"prevalence": 0.11, "pow1": 4.0, "pow2": 1.9}),
            ("pathogen_detect_pr", "Metagenomic Pathogen Detection PR-AUC Curve", ["metagenomics", "pathogen"], "terracotta", {"prevalence": 0.13, "pow1": 4.6, "pow2": 2.0}),
            ("cell_seg_nuclei_pr", "Microscopy Nuclei Detection PR-AUC Curve", ["microscopy", "segmentation"], "sage_teal", {"prevalence": 0.24, "pow1": 4.2, "pow2": 2.2}),
            ("methylation_dmr_pr", "Differential Methylation Region Caller PR Curve", ["methylation", "epigenetics"], "dusty_plum", {"prevalence": 0.17, "pow1": 3.7, "pow2": 1.8}),
            ("peptide_id_fdr_pr", "Mass-Spec Peptide Identification PR-AUC Curve", ["proteomics", "psm"], "muted_ochre", {"prevalence": 0.19, "pow1": 4.5, "pow2": 2.1}),
            ("seizure_detect_pr", "EEG Seizure Event Detection PR-AUC Curve", ["neuroscience", "eeg"], "terracotta", {"prevalence": 0.09, "pow1": 3.8, "pow2": 1.7}),
            ("chromatin_loop_pr", "Chromatin Loop Caller Precision-Recall Curve", ["hi-c", "chromatin-loops"], "slate_blue", {"prevalence": 0.12, "pow1": 3.4, "pow2": 1.6}),
            ("biomarker_triage_pr", "High-Precision Biomarker Triage PR-AUC Curve", ["biomarker", "triage"], "sage_teal", {"prevalence": 0.16, "pow1": 3.9, "pow2": 1.9}),
            ("multi_label_go_pr", "Protein Gene-Ontology Function PR-AUC Curve", ["function-prediction", "ontology"], "lab_graphite", {"prevalence": 0.14, "pow1": 3.6, "pow2": 1.8}),
        ],
    ),
    (
        "waterfall_tumor_response", "waterfall", "clinical-medical",
        ["waterfall-plot", "tumor-response", "recist", "oncology"],
        ["NCIT:C49164", "STATO:0000166"],
        [
            ("recist_phase2_trial", "RECIST Tumor Burden Change Waterfall Plot", ["phase-2", "solid-tumor"], "slate_blue", {"n_bars": 16, "resp_rate": 0.56}),
            ("high_orr_targeted", "High-Response Targeted Therapy Waterfall Plot", ["targeted-therapy", "orr"], "sage_teal", {"n_bars": 18, "resp_rate": 0.74}),
            ("immunotherapy_ici", "Immune Checkpoint Inhibitor Response Waterfall Plot", ["immunotherapy", "ici"], "terracotta", {"n_bars": 16, "resp_rate": 0.44}),
            ("biomarker_enriched", "Biomarker-Selected Cohort Tumor Waterfall Plot", ["biomarker", "precision-oncology"], "dusty_plum", {"n_bars": 14, "resp_rate": 0.68}),
            ("resistant_cohort", "Refractory Disease Cohort Tumor Waterfall Plot", ["refractory", "resistance"], "muted_ochre", {"n_bars": 16, "resp_rate": 0.28}),
            ("adc_payload_trial", "Antibody-Drug Conjugate Response Waterfall Plot", ["adc", "biologics"], "slate_blue", {"n_bars": 18, "resp_rate": 0.64}),
            ("cart_hematologic", "Cell-Therapy Lesion Reduction Waterfall Plot", ["cell-therapy", "remission"], "sage_teal", {"n_bars": 14, "resp_rate": 0.78}),
            ("pdx_mouse_screen", "Patient-Derived Xenograft Screen Waterfall Plot", ["pdx", "preclinical"], "dusty_plum", {"n_bars": 20, "resp_rate": 0.52}),
            ("organoid_drug_resp", "Patient Tumor Organoid Sensitivity Waterfall Plot", ["organoid", "drug-screen"], "muted_ochre", {"n_bars": 16, "resp_rate": 0.60}),
            ("neoadjuvant_shrink", "Neoadjuvant Pathologic Shrinkage Waterfall Plot", ["neoadjuvant", "surgery"], "slate_blue", {"n_bars": 14, "resp_rate": 0.66}),
            ("ctdna_clearance_wf", "Circulating Tumor DNA Log-Change Waterfall Plot", ["ctdna", "liquid-biopsy"], "sage_teal", {"n_bars": 16, "resp_rate": 0.70}),
            ("psa_decline_prostate", "Prostate Biomarker Decline Waterfall Plot", ["psa", "urology"], "terracotta", {"n_bars": 18, "resp_rate": 0.58}),
            ("combo_synergy_wf", "Combination Therapy Tumor Shrinkage Waterfall", ["combination", "synergy"], "dusty_plum", {"n_bars": 16, "resp_rate": 0.72}),
            ("dose_escalation_wf", "Phase I Dose-Escalation Response Waterfall Plot", ["phase-1", "dose-escalation"], "muted_ochre", {"n_bars": 14, "resp_rate": 0.42}),
            ("liver_fat_reduction", "Hepatic Steatosis Reduction Waterfall Plot", ["hepatology", "steatosis"], "sage_teal", {"n_bars": 16, "resp_rate": 0.62, "zero_off": -4.0}),
            ("weight_loss_trial", "Metabolic Weight-Change Trial Waterfall Plot", ["metabolism", "obesity"], "slate_blue", {"n_bars": 18, "resp_rate": 0.76, "zero_off": -6.0}),
            ("ldl_cholesterol_wf", "Lipid-Lowering Biomarker Change Waterfall Plot", ["cardiology", "lipids"], "sage_teal", {"n_bars": 16, "resp_rate": 0.68, "zero_off": -5.0}),
            ("lung_fev1_change", "Pulmonary Function Change Waterfall Plot", ["pulmonary", "clinical-trial"], "dusty_plum", {"n_bars": 14, "resp_rate": 0.50, "zero_off": 2.0}),
            ("radiotherapy_lesion", "Stereotactic Radiotherapy Response Waterfall", ["radiotherapy", "lesion"], "terracotta", {"n_bars": 16, "resp_rate": 0.64}),
            ("cns_brain_met_wf", "Intracranial Metastasis Response Waterfall Plot", ["neuro-oncology", "cns"], "slate_blue", {"n_bars": 14, "resp_rate": 0.54}),
            ("melanoma_cohort_wf", "Cutaneous Oncology Best-Response Waterfall Plot", ["melanoma", "response"], "muted_ochre", {"n_bars": 18, "resp_rate": 0.61}),
            ("crc_msi_high_wf", "Microsatellite-Unstable Cohort Waterfall Plot", ["msi-high", "colorectal"], "sage_teal", {"n_bars": 16, "resp_rate": 0.71}),
            ("sarcoma_stable_wf", "Disease-Stabilization Predominant Waterfall Plot", ["sarcoma", "stable-disease"], "lab_graphite", {"n_bars": 16, "resp_rate": 0.36, "zero_off": 3.0}),
            ("pediatric_basket_wf", "Basket Trial Multi-Histology Waterfall Plot", ["basket-trial", "multi-tumor"], "dusty_plum", {"n_bars": 20, "resp_rate": 0.55}),
            ("real_world_resp_wf", "Real-World Oncology Registry Waterfall Plot", ["rwe", "registry"], "lab_graphite", {"n_bars": 18, "resp_rate": 0.48}),
        ],
    ),
    (
        "swimmer_patient_trajectory", "swimmer", "clinical-medical",
        ["swimmer-plot", "patient-trajectory", "longitudinal", "clinical-trial"],
        ["NCIT:C17177", "STATO:0000166"],
        [
            ("oncology_dor_swim", "Oncology Duration-of-Response Swimmer Plot", ["duration-of-response", "oncology"], "slate_blue", {"n_lanes": 8, "mode": "dor"}),
            ("immunotherapy_swim", "Durable Immunotherapy Ongoing-Response Swimmer", ["immunotherapy", "ongoing"], "sage_teal", {"n_lanes": 7, "mode": "ici"}),
            ("cart_longitudinal", "Cell-Therapy Remission Trajectory Swimmer Plot", ["cell-therapy", "remission"], "dusty_plum", {"n_lanes": 8, "mode": "cart"}),
            ("dose_cohort_swim", "Dose-Cohort Stratified Clinical Swimmer Plot", ["dose-cohort", "phase-1"], "muted_ochre", {"n_lanes": 9, "mode": "dose"}),
            ("treatment_switch", "Sequenced Therapy Switch Clinical Swimmer Plot", ["treatment-switch", "lines"], "terracotta", {"n_lanes": 7, "mode": "swit"}),
            ("biopsy_landmark_swim", "Serial Tumor Biopsy Timeline Swimmer Plot", ["biopsy", "longitudinal"], "slate_blue", {"n_lanes": 8, "mode": "biop"}),
            ("ctdna_relapse_swim", "Molecular ctDNA Relapse Lead-Time Swimmer Plot", ["ctdna", "relapse"], "sage_teal", {"n_lanes": 8, "mode": "ctd"}),
            ("transplant_engraft", "Stem-Cell Engraftment & Recovery Swimmer Plot", ["hematology", "transplant"], "dusty_plum", {"n_lanes": 7, "mode": "eng"}),
            ("autoimmune_flare", "Autoimmune Remission & Flare Swimmer Timeline", ["autoimmune", "flare"], "terracotta", {"n_lanes": 8, "mode": "flar"}),
            ("infectious_shedding", "Viral Shedding & Clearance Patient Swimmer Plot", ["virology", "clearance"], "muted_ochre", {"n_lanes": 9, "mode": "shed"}),
            ("icu_stay_trajectory", "Critical-Care Hospitalization Swimmer Timeline", ["icu", "critical-care"], "lab_graphite", {"n_lanes": 8, "mode": "icu"}),
            ("biomarker_pos_swim", "Biomarker-Positive Cohort Swimmer Timeline", ["biomarker", "cohort"], "slate_blue", {"n_lanes": 7, "mode": "bpos"}),
            ("adverse_event_swim", "Immune-Related Adverse Event Timing Swimmer", ["safety", "irae"], "terracotta", {"n_lanes": 8, "mode": "irae"}),
            ("neoadjuvant_path", "Neoadjuvant-to-Surgery Milestone Swimmer Plot", ["neoadjuvant", "milestone"], "sage_teal", {"n_lanes": 7, "mode": "neo"}),
            ("gene_therapy_dur", "Gene Therapy Durability Follow-Up Swimmer Plot", ["gene-therapy", "durability"], "dusty_plum", {"n_lanes": 8, "mode": "gth"}),
            ("radiotherapy_boost", "Chemoradiation Milestone Swimmer Timeline", ["radiotherapy", "milestone"], "muted_ochre", {"n_lanes": 7, "mode": "rad"}),
            ("rare_disease_ert", "Enzyme Replacement Longitudinal Swimmer Plot", ["rare-disease", "ert"], "slate_blue", {"n_lanes": 8, "mode": "ert"}),
            ("microbiome_fmt_swim", "Microbiome Engraftment Longitudinal Swimmer", ["microbiome", "engraftment"], "sage_teal", {"n_lanes": 9, "mode": "fmt"}),
            ("clinical_crossover", "Trial Arm Crossover Trajectory Swimmer Plot", ["crossover", "rct"], "terracotta", {"n_lanes": 8, "mode": "xovr"}),
            ("pediatric_leukemia", "Minimal Residual Disease Negative Swimmer Plot", ["mrd", "hematology"], "dusty_plum", {"n_lanes": 7, "mode": "mrd"}),
            ("neuro_rehab_swim", "Stroke Functional Recovery Milestone Swimmer", ["neurology", "recovery"], "muted_ochre", {"n_lanes": 8, "mode": "stke"}),
            ("heart_failure_hosp", "Heart Failure Event-Free Patient Swimmer Plot", ["cardiology", "hospitalization"], "slate_blue", {"n_lanes": 8, "mode": "hf"}),
            ("vaccine_challenge", "Controlled Challenge Protection Swimmer Plot", ["vaccine", "challenge"], "sage_teal", {"n_lanes": 7, "mode": "chal"}),
            ("real_world_ehr_swim", "Electronic Health Record Treatment Swimmer Plot", ["ehr", "real-world"], "lab_graphite", {"n_lanes": 9, "mode": "ehr"}),
            ("maintenance_therapy", "Maintenance-Phase Continuation Swimmer Plot", ["maintenance", "oncology"], "dusty_plum", {"n_lanes": 8, "mode": "main"}),
        ],
    ),
    (
        "oncoprint_mutation_grid", "oncoprint", "dna-rna-crispr",
        ["oncoprint", "somatic-mutations", "cancer-genomics", "tmb"],
        ["EDAM:operation_3227", "NCIT:C18060"],
        [
            ("pancancer_drivers", "Pan-Cancer Driver Mutation OncoPrint Grid", ["drivers", "pan-cancer"], "slate_blue", {"n_cols": 12, "n_rows": 6, "mode": "pan"}),
            ("luad_rtk_pathway", "Lung Adenocarcinoma Mutual-Exclusivity OncoPrint", ["mutual-exclusivity", "rtk"], "sage_teal", {"n_cols": 12, "n_rows": 7, "mode": "luad"}),
            ("brca_hrd_panel", "Homologous Recombination Deficiency OncoPrint", ["hrd", "dna-repair"], "dusty_plum", {"n_cols": 10, "n_rows": 6, "mode": "hrd"}),
            ("crc_wnt_mapk", "Colorectal Signaling Alterations OncoPrint Grid", ["colorectal", "signaling"], "terracotta", {"n_cols": 14, "n_rows": 6, "mode": "crc"}),
            ("aml_clonal_heme", "Myeloid Leukemia Clonal Driver OncoPrint Grid", ["leukemia", "clonal"], "muted_ochre", {"n_cols": 12, "n_rows": 7, "mode": "aml"}),
            ("glioma_idh_ter", "Glioma Subtype Genomic Alteration OncoPrint", ["glioma", "neuro-oncology"], "slate_blue", {"n_cols": 10, "n_rows": 6, "mode": "glio"}),
            ("hypermutator_tmb", "High-TMB Hypermutator Cohort OncoPrint Grid", ["hypermutator", "tmb"], "terracotta", {"n_cols": 14, "n_rows": 7, "mode": "tmb"}),
            ("cna_amp_del_grid", "Copy-Number Amplification-Deletion OncoPrint", ["cna", "amplification"], "dusty_plum", {"n_cols": 12, "n_rows": 6, "mode": "cna"}),
            ("fusion_structural", "Kinase Fusion & Structural Variant OncoPrint", ["gene-fusion", "sv"], "sage_teal", {"n_cols": 10, "n_rows": 6, "mode": "fus"}),
            ("ctdna_liquid_panel", "Liquid Biopsy Targeted Panel OncoPrint Grid", ["ctdna", "targeted-panel"], "slate_blue", {"n_cols": 12, "n_rows": 6, "mode": "ctd"}),
            ("immunotherapy_resp", "Checkpoint Response Genomic Biomarker OncoPrint", ["immunotherapy", "biomarkers"], "muted_ochre", {"n_cols": 14, "n_rows": 6, "mode": "ici"}),
            ("epigenetic_mod_grid", "Chromatin Remodeler Mutation OncoPrint Grid", ["epigenetics", "chromatin"], "dusty_plum", {"n_cols": 12, "n_rows": 7, "mode": "epi"}),
            ("germline_predisp", "Hereditary Cancer Predisposition OncoPrint", ["germline", "hereditary"], "sage_teal", {"n_cols": 10, "n_rows": 6, "mode": "germ"}),
            ("drug_resistance_mut", "Acquired Resistance Mutation OncoPrint Grid", ["resistance", "evolution"], "terracotta", {"n_cols": 12, "n_rows": 6, "mode": "res"}),
            ("metastatic_paired", "Primary-Metastasis Paired Cohort OncoPrint", ["metastasis", "paired"], "slate_blue", {"n_cols": 14, "n_rows": 7, "mode": "met"}),
            ("pediatric_solid", "Pediatric Embryonal Tumor OncoPrint Grid", ["pediatric", "oncology"], "muted_ochre", {"n_cols": 10, "n_rows": 6, "mode": "ped"}),
            ("melanoma_uv_sig", "UV-Mutagenesis Melanoma Cohort OncoPrint Grid", ["melanoma", "mutational-signature"], "terracotta", {"n_cols": 12, "n_rows": 7, "mode": "mel"}),
            ("prostate_ar_path", "Androgen-Receptor Pathway OncoPrint Grid", ["prostate", "pathway"], "slate_blue", {"n_cols": 12, "n_rows": 6, "mode": "prad"}),
            ("ovarian_tp53_grid", "High-Grade Serous Tumor Alteration OncoPrint", ["ovarian", "genomic-instability"], "dusty_plum", {"n_cols": 10, "n_rows": 7, "mode": "ov"}),
            ("pdx_model_catalog", "Xenograft Model Genomic Characterization OncoPrint", ["pdx", "preclinical"], "sage_teal", {"n_cols": 14, "n_rows": 6, "mode": "pdx"}),
            ("organoid_biobank", "Tumor Organoid Biobank Mutation OncoPrint Grid", ["organoid", "biobank"], "muted_ochre", {"n_cols": 12, "n_rows": 6, "mode": "org"}),
            ("splicing_factor_mut", "Spliceosome Factor Co-Mutation OncoPrint Grid", ["spliceosome", "co-mutation"], "dusty_plum", {"n_cols": 10, "n_rows": 6, "mode": "spl"}),
            ("bacterial_amr_grid", "Microbial Resistance Gene Presence OncoPrint", ["amr", "pangenome"], "sage_teal", {"n_cols": 14, "n_rows": 7, "mode": "amr"}),
            ("crispr_screen_hits", "Multi-Lineage Dependency Hit Matrix OncoPrint", ["crispr", "dependency"], "terracotta", {"n_cols": 12, "n_rows": 6, "mode": "dep"}),
            ("multiomic_alter", "Multi-Omic Alteration Summary OncoPrint Grid", ["multi-omics", "integrated"], "lab_graphite", {"n_cols": 14, "n_rows": 7, "mode": "mul"}),
        ],
    ),
    (
        "upset_intersection_plot", "upset", "signaling-arrows",
        ["upset-plot", "set-intersection", "combinatorics", "multi-omics"],
        ["STATO:0000166", "EDAM:operation_2436"],
        [
            ("deg_four_cohort", "Four-Cohort Differential Gene UpSet Plot", ["deg", "cohorts"], "slate_blue", {"n_sets": 4, "n_cols": 8}),
            ("multiomics_overlap", "Five-Assay Multi-Omics Feature UpSet Plot", ["multi-omics", "five-set"], "sage_teal", {"n_sets": 5, "n_cols": 9}),
            ("variant_caller_cons", "Variant Caller Consensus Benchmark UpSet Plot", ["variant-calling", "consensus"], "terracotta", {"n_sets": 4, "n_cols": 7}),
            ("chipseq_tf_cobind", "Transcription Factor Co-Binding Peak UpSet Plot", ["chipseq", "co-binding"], "dusty_plum", {"n_sets": 5, "n_cols": 8}),
            ("pathway_gene_share", "Shared Pathway Gene-Set Membership UpSet Plot", ["pathways", "gene-sets"], "muted_ochre", {"n_sets": 4, "n_cols": 8}),
            ("cell_type_markers", "Cell-Type Marker Specificity UpSet Plot", ["single-cell", "markers"], "slate_blue", {"n_sets": 5, "n_cols": 9}),
            ("drug_target_overlap", "Compound Target Polypharmacology UpSet Plot", ["pharmacology", "targets"], "terracotta", {"n_sets": 4, "n_cols": 7}),
            ("pangenome_ortholog", "Bacterial Pangenome Ortholog UpSet Plot", ["pangenome", "orthologs"], "sage_teal", {"n_sets": 5, "n_cols": 8}),
            ("clinical_comorbid", "Clinical Comorbidity Pattern UpSet Plot", ["comorbidity", "epidemiology"], "dusty_plum", {"n_sets": 4, "n_cols": 8}),
            ("atac_tissue_peaks", "Multi-Tissue Open Chromatin Peak UpSet Plot", ["atacseq", "tissues"], "muted_ochre", {"n_sets": 5, "n_cols": 9}),
            ("proteomics_methods", "Proteomics Identification Engine UpSet Plot", ["proteomics", "search-engines"], "slate_blue", {"n_sets": 4, "n_cols": 7}),
            ("crispr_hit_compare", "Multi-Screen CRISPR Hit Overlap UpSet Plot", ["crispr", "hits"], "terracotta", {"n_sets": 4, "n_cols": 8}),
            ("spatial_niche_degs", "Spatial Niche Enriched Transcript UpSet Plot", ["spatial", "niches"], "sage_teal", {"n_sets": 5, "n_cols": 8}),
            ("metabolite_library", "Spectral Library Compound Coverage UpSet Plot", ["metabolomics", "libraries"], "muted_ochre", {"n_sets": 4, "n_cols": 7}),
            ("splicing_events_up", "Condition-Shared Splicing Event UpSet Plot", ["splicing", "isoforms"], "dusty_plum", {"n_sets": 4, "n_cols": 8}),
            ("gwas_pleiotropy", "Cross-Trait GWAS Pleiotropic Loci UpSet Plot", ["gwas", "pleiotropy"], "slate_blue", {"n_sets": 5, "n_cols": 9}),
            ("methylation_tissue", "Tissue-Specific Methylation DMR UpSet Plot", ["methylation", "dmr"], "sage_teal", {"n_sets": 4, "n_cols": 8}),
            ("assay_qc_filters", "Quality-Control Filter Exclusion UpSet Plot", ["qc", "filtering"], "lab_graphite", {"n_sets": 4, "n_cols": 7}),
            ("missing_data_upset", "Cohort Missingness Pattern UpSet Matrix Plot", ["missing-data", "imputation"], "lab_graphite", {"n_sets": 5, "n_cols": 8}),
            ("receptor_ligand_up", "Cell-Cell Signaling Interaction UpSet Plot", ["cell-communication", "ligands"], "terracotta", {"n_sets": 4, "n_cols": 8}),
            ("antibody_epitope", "Monoclonal Antibody Cross-Reactivity UpSet Plot", ["immunology", "antibodies"], "dusty_plum", {"n_sets": 5, "n_cols": 8}),
            ("structural_dom_up", "Protein Domain Architecture Co-Occurrence UpSet", ["protein-domains", "evolution"], "muted_ochre", {"n_sets": 4, "n_cols": 7}),
            ("biobank_modality", "Biobank Multi-Modal Sample Availability UpSet", ["biobank", "cohort"], "slate_blue", {"n_sets": 5, "n_cols": 9}),
            ("timepoint_de_upset", "Longitudinal Timepoint DEG Persistence UpSet", ["time-series", "transcriptomics"], "sage_teal", {"n_sets": 4, "n_cols": 8}),
            ("model_error_upset", "Ensemble Classifier Error-Overlap UpSet Plot", ["machine-learning", "error-analysis"], "terracotta", {"n_sets": 4, "n_cols": 7}),
        ],
    ),
    (
        "venn_euler_diagram", "venn_euler", "signaling-arrows",
        ["venn-diagram", "euler-diagram", "set-overlap", "area-proportional"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("venn3_symmetric", "Three-Way Symmetric Venn Overlap Diagram", ["three-way", "symmetric"], "slate_blue", {"mode": "venn3"}),
            ("venn2_pairwise", "Two-Way Pairwise Venn Intersection Diagram", ["two-way", "pairwise"], "sage_teal", {"mode": "venn2"}),
            ("euler_nested_sub", "Nested Subset Area-Proportional Euler Diagram", ["euler", "nested-subset"], "dusty_plum", {"mode": "euler_nested"}),
            ("euler_asym_3way", "Three-Way Area-Proportional Euler Overlap", ["euler", "area-proportional"], "terracotta", {"mode": "euler_asym"}),
            ("deg_two_cond", "Two-Condition Differential Gene Venn Diagram", ["deg", "rnaseq"], "slate_blue", {"mode": "venn2"}),
            ("multiomic_triad", "Transcriptome-Proteome-Metabolome 3-Way Venn", ["multi-omics", "triad"], "sage_teal", {"mode": "venn3"}),
            ("core_accessory_eu", "Core Versus Pan-Genome Nested Euler Diagram", ["pangenome", "core-genome"], "muted_ochre", {"mode": "euler_nested"}),
            ("variant_trio_venn", "Somatic-Germline-RNA Variant 3-Way Venn", ["variants", "genomics"], "terracotta", {"mode": "venn3"}),
            ("cell_subset_euler", "Immune Cell Subpopulation Nested Euler Diagram", ["immunology", "subsets"], "dusty_plum", {"mode": "euler_nested"}),
            ("drug_cohort_euler", "Asymmetric Cohort Exposure Euler Diagram", ["epidemiology", "cohorts"], "slate_blue", {"mode": "euler_asym"}),
            ("chip_atac_overlap", "ChIP-Seq and ATAC-Seq Peak 2-Way Venn Diagram", ["epigenetics", "peaks"], "sage_teal", {"mode": "venn2"}),
            ("three_species_orth", "Three-Species Conserved Ortholog Venn Diagram", ["comparative-genomics", "orthologs"], "muted_ochre", {"mode": "venn3"}),
            ("clinical_triad_eu", "Clinical Syndrome Phenotype Overlap Euler", ["clinical", "phenotypes"], "terracotta", {"mode": "euler_asym"}),
            ("crispr_essential_eu", "Essential-Gene Context Subset Euler Diagram", ["crispr", "essentiality"], "dusty_plum", {"mode": "euler_nested"}),
            ("spatial_domain_v2", "Adjacent Spatial Niche Marker 2-Way Venn", ["spatial", "markers"], "slate_blue", {"mode": "venn2"}),
            ("pathway_crosstalk", "Three-Pathway Shared Gene Crosstalk Venn", ["pathways", "crosstalk"], "sage_teal", {"mode": "venn3"}),
            ("assay_detect_euler", "Assay Sensitivity Coverage Nested Euler", ["diagnostics", "coverage"], "lab_graphite", {"mode": "euler_nested"}),
            ("biomarker_val_v2", "Discovery-Validation Biomarker 2-Way Venn", ["biomarkers", "validation"], "muted_ochre", {"mode": "venn2"}),
            ("microbiome_3site", "Three-Body-Site Microbiome Taxa Venn Diagram", ["microbiome", "ecology"], "sage_teal", {"mode": "venn3"}),
            ("offtarget_euler", "Guide RNA On- and Off-Target Euler Diagram", ["crispr", "specificity"], "terracotta", {"mode": "euler_asym"}),
            ("protein_complex_eu", "Subunit Protein-Complex Membership Euler", ["proteomics", "complexes"], "dusty_plum", {"mode": "euler_asym"}),
            ("splicing_tissue_v2", "Tissue-Shared Splicing Isoform 2-Way Venn", ["splicing", "isoforms"], "slate_blue", {"mode": "venn2"}),
            ("drug_synergy_v3", "Triple-Combination Target Overlap Venn Diagram", ["pharmacology", "combination"], "terracotta", {"mode": "venn3"}),
            ("qc_pass_nested", "Multi-Stage Quality-Control Nested Euler", ["qc", "pipeline"], "lab_graphite", {"mode": "euler_nested"}),
            ("feature_select_eu", "Multi-Method Feature Selection Euler Diagram", ["feature-selection", "ml"], "muted_ochre", {"mode": "euler_asym"}),
        ],
    ),
    (
        "sankey_alluvial_flow", "sankey_alluvial", "signaling-arrows",
        ["sankey-diagram", "alluvial-diagram", "flow-ribbons", "transitions"],
        ["EDAM:data_2884", "STATO:0000166"],
        [
            ("cell_fate_alluvial", "Single-Cell Fate Transition Alluvial Diagram", ["cell-fate", "differentiation"], "slate_blue", {"cols": 3}),
            ("clinical_pathway_4c", "Four-Stage Clinical Treatment Pathway Sankey", ["clinical-pathway", "treatment"], "sage_teal", {"cols": 4}),
            ("cluster_remap_sank", "Cross-Method Cell Cluster Remapping Alluvial", ["clustering", "reconciliation"], "dusty_plum", {"cols": 3}),
            ("energy_mass_sankey", "Bioprocess Mass & Energy Balance Sankey Flow", ["mass-balance", "bioprocess"], "muted_ochre", {"cols": 3}),
            ("metagenome_tax_4c", "Metagenomic Taxonomic Hierarchy Alluvial Flow", ["metagenomics", "taxonomy"], "sage_teal", {"cols": 4}),
            ("patient_consort_sk", "Trial Recruitment & Attrition Flow Sankey", ["clinical-trial", "attrition"], "slate_blue", {"cols": 4}),
            ("gene_to_pathway_sk", "Gene-to-Pathway-to-Phenotype Alluvial Flow", ["multi-omics", "pathways"], "terracotta", {"cols": 3}),
            ("chromatin_state_al", "Developmental Chromatin State Switch Alluvial", ["epigenetics", "chromatin-states"], "dusty_plum", {"cols": 3}),
            ("ligand_rec_tf_sk", "Ligand-Receptor-TF Signaling Cascade Sankey", ["signaling", "cascade"], "terracotta", {"cols": 3}),
            ("read_qc_pipeline", "Sequencing Read Filtering & Alignment Sankey", ["bioinformatics", "qc"], "lab_graphite", {"cols": 4}),
            ("drug_repurp_flow", "Target-Drug-Indication Alluvial Mapping Flow", ["pharmacology", "repurposing"], "muted_ochre", {"cols": 3}),
            ("clonal_evolution", "Longitudinal Tumor Clonal Shift Alluvial Flow", ["clonal-evolution", "oncology"], "terracotta", {"cols": 4}),
            ("spatial_niche_flow", "Tissue Niche-to-Cell-Type Alluvial Diagram", ["spatial", "tissue-architecture"], "sage_teal", {"cols": 3}),
            ("carbon_flux_sankey", "Central Carbon Metabolic Flux Sankey Diagram", ["metabolism", "flux"], "muted_ochre", {"cols": 3}),
            ("disease_stage_prog", "Chronic Disease Stage Progression Alluvial", ["epidemiology", "progression"], "slate_blue", {"cols": 4}),
            ("splicing_isoform_sk", "Exon-to-Isoform-to-Domain Alluvial Diagram", ["splicing", "proteoforms"], "dusty_plum", {"cols": 3}),
            ("antibody_isotype", "B-Cell Class-Switch Recombination Alluvial", ["immunology", "antibodies"], "slate_blue", {"cols": 3}),
            ("diagnostic_triage", "Diagnostic Biomarker Triage Flow Sankey", ["diagnostics", "triage"], "sage_teal", {"cols": 4}),
            ("ecological_trophic", "Ecosystem Trophic Energy Transfer Sankey Flow", ["ecology", "food-web"], "muted_ochre", {"cols": 3}),
            ("gwas_eqtl_trait", "Variant-eQTL-Disease Causal Flow Sankey", ["gwas", "eqtl"], "dusty_plum", {"cols": 3}),
            ("hospital_transfer", "Patient Care-Unit Transfer Alluvial Diagram", ["healthcare", "operations"], "lab_graphite", {"cols": 4}),
            ("protein_subcell_al", "Protein Subcellular Trafficking Alluvial Flow", ["cell-biology", "trafficking"], "sage_teal", {"cols": 3}),
            ("vaccine_seroconv", "Longitudinal Seroconversion State Alluvial", ["immunology", "vaccine"], "slate_blue", {"cols": 4}),
            ("chem_synthesis_sk", "Synthetic Route Yield-Split Sankey Diagram", ["chemistry", "yield"], "terracotta", {"cols": 3}),
            ("model_predict_al", "True-Label to Predicted-Class Alluvial Flow", ["classification", "evaluation"], "lab_graphite", {"cols": 3}),
        ],
    ),
    (
        "chord_interaction_ribbons", "chord_diagram", "signaling-arrows",
        ["chord-diagram", "circular-ribbons", "interaction-matrix", "network"],
        ["EDAM:data_2600", "STATO:0000166"],
        [
            ("cell_cell_comm", "Cell-Cell Ligand-Receptor Chord Diagram", ["cell-communication", "scrna"], "slate_blue", {"n_sectors": 6}),
            ("brain_connectome", "Cortical Region Functional Connectome Chord", ["neuroscience", "connectome"], "dusty_plum", {"n_sectors": 7}),
            ("immune_crosstalk", "Tumor Microenvironment Immune Crosstalk Chord", ["immunology", "tme"], "terracotta", {"n_sectors": 6}),
            ("microbiome_cooccur", "Microbial Guild Co-Occurrence Chord Diagram", ["microbiome", "interactions"], "sage_teal", {"n_sectors": 5}),
            ("chrom_transloc_ch", "Inter-Chromosomal Translocation Chord Diagram", ["genomics", "translocation"], "muted_ochre", {"n_sectors": 7}),
            ("pathway_crosstalk_c", "Signaling Pathway Crosstalk Chord Ribbons", ["pathways", "crosstalk"], "slate_blue", {"n_sectors": 5}),
            ("drug_drug_interact", "Polypharmacy Drug-Drug Interaction Chord", ["pharmacology", "ddi"], "terracotta", {"n_sectors": 6}),
            ("protein_domain_ch", "Protein Domain Co-Interaction Chord Diagram", ["structural-bio", "domains"], "dusty_plum", {"n_sectors": 6}),
            ("spatial_neighbor_ch", "Spatial Tissue Niche Adjacency Chord Diagram", ["spatial", "adjacency"], "sage_teal", {"n_sectors": 5}),
            ("gene_flow_migrat", "Population Migration Gene-Flow Chord Diagram", ["population-genetics", "migration"], "muted_ochre", {"n_sectors": 6}),
            ("metabolite_exch_ch", "Cross-Feeding Metabolite Exchange Chord", ["metabolism", "syntrophy"], "sage_teal", {"n_sectors": 5}),
            ("cytokine_network_ch", "Cytokine-Cell Target Signaling Chord Diagram", ["cytokines", "immunology"], "terracotta", {"n_sectors": 7}),
            ("epistasis_gene_ch", "Genetic Epistasis Pairwise Interaction Chord", ["epistasis", "genetics"], "slate_blue", {"n_sectors": 6}),
            ("multi_organ_axis", "Multi-Organ Endocrine Axis Crosstalk Chord", ["physiology", "endocrine"], "dusty_plum", {"n_sectors": 5}),
            ("host_pathogen_ch", "Host-Pathogen Protein Interaction Chord", ["virology", "host-pathogen"], "terracotta", {"n_sectors": 6}),
            ("ecotype_pollinator", "Plant-Pollinator Interaction Chord Diagram", ["ecology", "mutualism"], "muted_ochre", {"n_sectors": 7}),
            ("clinical_comorb_ch", "Multimorbidity Disease Co-Occurrence Chord", ["epidemiology", "comorbidity"], "lab_graphite", {"n_sectors": 6}),
            ("rna_rna_interact", "RNA-RNA Base-Pairing Interaction Chord", ["rna-biology", "interactome"], "slate_blue", {"n_sectors": 5}),
            ("hic_interchrom_ch", "Inter-Chromosomal Hi-C Contact Chord Diagram", ["hi-c", "3d-genome"], "dusty_plum", {"n_sectors": 7}),
            ("neurotransmitter_ch", "Neurotransmitter-Receptor Mapping Chord", ["neuroscience", "receptors"], "sage_teal", {"n_sectors": 6}),
            ("tcr_epitope_ch", "T-Cell Receptor Epitope Cross-Reactivity Chord", ["tcr", "immunology"], "terracotta", {"n_sectors": 5}),
            ("disease_gene_bipart", "Disease-Module Shared Gene Chord Diagram", ["systems-medicine", "modules"], "muted_ochre", {"n_sectors": 6}),
            ("enzyme_substrate_ch", "Promiscuous Enzyme-Substrate Chord Diagram", ["biochemistry", "enzymes"], "slate_blue", {"n_sectors": 5}),
            ("cohort_transition_c", "Longitudinal Health-State Transition Chord", ["longitudinal", "transitions"], "lab_graphite", {"n_sectors": 6}),
            ("multiomic_corr_ch", "Cross-Omic Feature Block Correlation Chord", ["multi-omics", "correlation"], "sage_teal", {"n_sectors": 7}),
        ],
    ),
    (
        "circos_genomic_rings", "circos", "dna-rna-crispr",
        ["circos-plot", "genomic-tracks", "ideogram", "structural-variants"],
        ["EDAM:operation_0564", "SO:0000340"],
        [
            ("cancer_wgs_circos", "Whole-Genome Cancer Rearrangement Circos Plot", ["wgs", "rearrangements"], "slate_blue", {"n_chr": 7, "mode": "wgs"}),
            ("chromothripsis_cir", "Chromothripsis Shattered-Locus Circos Ring", ["chromothripsis", "sv"], "terracotta", {"n_chr": 6, "mode": "chrm"}),
            ("cna_sv_integrated", "Copy-Number & Translocation Multi-Track Circos", ["cna", "translocation"], "dusty_plum", {"n_chr": 8, "mode": "cnasv"}),
            ("synteny_comparative", "Cross-Species Genomic Synteny Circos Ring", ["synteny", "comparative"], "sage_teal", {"n_chr": 6, "mode": "synt"}),
            ("bacterial_chrom_cir", "Circular Bacterial Chromosome Multi-Track Plot", ["microbiology", "gc-skew"], "muted_ochre", {"n_chr": 6, "mode": "bac"}),
            ("mitochondrial_cir", "Mitochondrial Genome Annotation Circos Plot", ["mitochondria", "mtdna"], "terracotta", {"n_chr": 6, "mode": "mito"}),
            ("plasmid_vector_cir", "Engineered Plasmid Feature-Track Circos Plot", ["plasmid", "synthetic-biology"], "sage_teal", {"n_chr": 7, "mode": "plas"}),
            ("multiomic_chr_ring", "Methylation-Expression-CNA Multi-Omic Circos", ["multi-omics", "epigenetics"], "slate_blue", {"n_chr": 8, "mode": "momi"}),
            ("hic_3d_genome_cir", "3D Genome Long-Range Contact Circos Plot", ["hi-c", "chromatin-loops"], "dusty_plum", {"n_chr": 7, "mode": "hic"}),
            ("plant_polyploid_cir", "Polyploid Plant Homeolog Synteny Circos Plot", ["plant-genomics", "polyploidy"], "muted_ochre", {"n_chr": 8, "mode": "poly"}),
            ("viral_integration", "Viral Genome Integration-Site Circos Plot", ["virology", "integration"], "terracotta", {"n_chr": 6, "mode": "vir"}),
            ("eqtl_trans_circos", "Genome-Wide Trans-eQTL Regulatory Circos Plot", ["eqtl", "regulatory"], "slate_blue", {"n_chr": 8, "mode": "eqtl"}),
            ("methylome_ring", "Whole-Genome Bisulfite Methylation Circos Plot", ["methylation", "wgbs"], "sage_teal", {"n_chr": 7, "mode": "wgbs"}),
            ("gwas_multi_trait", "Multi-Trait Concentric GWAS Circos Plot", ["gwas", "multi-trait"], "dusty_plum", {"n_chr": 8, "mode": "gwas"}),
            ("somatic_mut_dens", "Somatic Mutation Density Track Circos Plot", ["somatic", "mutation-density"], "terracotta", {"n_chr": 7, "mode": "mutd"}),
            ("telomere_to_telom", "Complete Genome Assembly Coverage Circos Plot", ["assembly", "coverage"], "lab_graphite", {"n_chr": 8, "mode": "asm"}),
            ("ec_dna_amplicon", "Extrachromosomal Circular DNA Amplicon Circos", ["ecdna", "amplicon"], "muted_ochre", {"n_chr": 6, "mode": "ecdn"}),
            ("chromatin_states_c", "Genome-Wide Chromatin State Track Circos Plot", ["chromatin", "histones"], "slate_blue", {"n_chr": 7, "mode": "chst"}),
            ("chloroplast_genome", "Chloroplast Plastome Feature Circos Plot", ["chloroplast", "plastome"], "sage_teal", {"n_chr": 6, "mode": "chlo"}),
            ("crispr_lib_cover", "Genome-Wide CRISPR Library Coverage Circos", ["crispr", "library"], "dusty_plum", {"n_chr": 8, "mode": "clib"}),
            ("fusion_transcript_c", "Recurrent RNA Fusion Arc Circos Plot", ["gene-fusion", "rnaseq"], "terracotta", {"n_chr": 7, "mode": "rfus"}),
            ("phased_haplotype_c", "Phased Diploid Haplotype Track Circos Plot", ["haplotype", "phasing"], "slate_blue", {"n_chr": 6, "mode": "hapl"}),
            ("microbiome_meta_cir", "Metagenome-Assembled Genome Bin Circos Plot", ["metagenomics", "mag"], "muted_ochre", {"n_chr": 6, "mode": "mag"}),
            ("evolution_dupl_cir", "Whole-Genome Duplication Paralog Circos Plot", ["evolution", "paralogs"], "sage_teal", {"n_chr": 8, "mode": "para"}),
            ("single_cell_cnv_cir", "Single-Cell Clonal CNV Profile Circos Ring", ["single-cell", "cnv"], "lab_graphite", {"n_chr": 7, "mode": "sccn"}),
        ],
    ),
    (
        "clustered_heatmap_dendrogram", "clustered_heatmap", "labware-assays",
        ["heatmap", "hierarchical-clustering", "dendrogram", "expression-matrix"],
        ["EDAM:operation_0531", "STATO:0000166"],
        [
            ("rnaseq_zscore_hm", "Z-Scored RNA-Seq Clustered Expression Heatmap", ["rnaseq", "z-score"], "slate_blue", {"rows": 6, "cols": 6, "mode": "zsc"}),
            ("corr_matrix_dendro", "Hierarchical Correlation Matrix Heatmap", ["correlation", "similarity"], "sage_teal", {"rows": 7, "cols": 7, "mode": "corr"}),
            ("drug_ic50_matrix", "Compound-by-Cell-Line Sensitivity Heatmap", ["pharmacology", "ic50"], "terracotta", {"rows": 6, "cols": 7, "mode": "ic50"}),
            ("phospho_kinase_hm", "Phosphosite Kinase-Activity Clustered Heatmap", ["phosphoproteomics", "kinase"], "dusty_plum", {"rows": 7, "cols": 6, "mode": "phos"}),
            ("cytokine_patient_hm", "Patient-by-Cytokine Immune Profile Heatmap", ["immunology", "cytokines"], "muted_ochre", {"rows": 6, "cols": 6, "mode": "cyto"}),
            ("methylation_beta_hm", "Differentially Methylated CpG Clustered Heatmap", ["methylation", "cpg"], "slate_blue", {"rows": 7, "cols": 7, "mode": "meth"}),
            ("metabolomics_hm", "Metabolite Abundance Clustered Heatmap", ["metabolomics", "pathways"], "sage_teal", {"rows": 6, "cols": 7, "mode": "met"}),
            ("lipid_class_hm", "Tissue Lipidome Clustered Profile Heatmap", ["lipidomics", "tissues"], "terracotta", {"rows": 7, "cols": 6, "mode": "lip"}),
            ("single_cell_pb_hm", "Pseudobulk Marker Gene Clustered Heatmap", ["single-cell", "markers"], "dusty_plum", {"rows": 6, "cols": 6, "mode": "scpb"}),
            ("spatial_domain_hm", "Spatial Transcriptomics Niche Signature Heatmap", ["spatial", "niches"], "sage_teal", {"rows": 7, "cols": 6, "mode": "spat"}),
            ("chromatin_motif_hm", "Transcription Factor Motif Activity Heatmap", ["atacseq", "motifs"], "muted_ochre", {"rows": 6, "cols": 7, "mode": "mot"}),
            ("tumor_subtype_hm", "Molecular Tumor Subtype Consensus Heatmap", ["oncology", "subtypes"], "terracotta", {"rows": 7, "cols": 7, "mode": "sub"}),
            ("microbiome_genus_hm", "Microbiome Genus Abundance Clustered Heatmap", ["microbiome", "abundance"], "slate_blue", {"rows": 6, "cols": 7, "mode": "mic"}),
            ("crispr_genetic_int", "Genetic Interaction Epistasis Clustered Heatmap", ["crispr", "epistasis"], "dusty_plum", {"rows": 7, "cols": 7, "mode": "epi"}),
            ("time_series_wave_hm", "Circadian Phase-Ordered Expression Heatmap", ["circadian", "time-series"], "muted_ochre", {"rows": 6, "cols": 6, "mode": "circ"}),
            ("sample_dist_qc_hm", "Sample-to-Sample Euclidean Distance Heatmap", ["qc", "distance-matrix"], "lab_graphite", {"rows": 6, "cols": 6, "mode": "dist"}),
            ("pathway_gsva_hm", "Single-Sample Pathway Enrichment GSVA Heatmap", ["gsva", "pathways"], "sage_teal", {"rows": 7, "cols": 6, "mode": "gsva"}),
            ("antibody_titer_hm", "Serological Antibody Panel Clustered Heatmap", ["serology", "antibodies"], "slate_blue", {"rows": 6, "cols": 7, "mode": "sero"}),
            ("proteomics_tmt_hm", "TMT Quantitative Proteome Clustered Heatmap", ["proteomics", "tmt"], "terracotta", {"rows": 7, "cols": 7, "mode": "tmt"}),
            ("hic_tad_contact_hm", "Chromatin TAD Interaction Block Heatmap", ["hi-c", "tad"], "dusty_plum", {"rows": 6, "cols": 6, "mode": "tad"}),
            ("imaging_morph_hm", "Cell-Painting Morphological Profile Heatmap", ["cell-painting", "imaging"], "muted_ochre", {"rows": 7, "cols": 6, "mode": "morf"}),
            ("toxicogenomics_hm", "Toxicogenomics Dose-Time Response Heatmap", ["toxicology", "gene-expression"], "terracotta", {"rows": 6, "cols": 7, "mode": "tox"}),
            ("splicing_psi_hm", "Alternative Exon PSI Clustered Heatmap", ["splicing", "psi"], "slate_blue", {"rows": 7, "cols": 6, "mode": "psi"}),
            ("vaccine_transcript", "Post-Vaccination Innate Module Heatmap", ["vaccine", "innate-immunity"], "sage_teal", {"rows": 6, "cols": 6, "mode": "vax"}),
            ("multi_cohort_batch", "Batch-Corrected Integrated Expression Heatmap", ["batch-correction", "integration"], "lab_graphite", {"rows": 7, "cols": 7, "mode": "int"}),
        ],
    ),
    (
        "single_cell_dotplot", "sc_dotplot", "labware-assays",
        ["dot-plot", "single-cell", "marker-genes", "percent-expressed"],
        ["EDAM:data_2884", "OBI:0002631"],
        [
            ("pbmc_lineage_dot", "PBMC Immune Lineage Marker Single-Cell Dot Plot", ["pbmc", "immunology"], "slate_blue", {"rows": 5, "cols": 6, "mode": "pbmc"}),
            ("tme_celltype_dot", "Tumor Microenvironment Cell-Type Dot Plot", ["tme", "oncology"], "terracotta", {"rows": 6, "cols": 7, "mode": "tme"}),
            ("cortex_neuron_dot", "Cortical Neuron Subtype Marker Dot Plot", ["neuroscience", "cortex"], "dusty_plum", {"rows": 5, "cols": 7, "mode": "cort"}),
            ("embryo_germ_dot", "Embryonic Germ-Layer Marker Dot Plot", ["development", "embryogenesis"], "sage_teal", {"rows": 6, "cols": 6, "mode": "embr"}),
            ("liver_zonation_dot", "Hepatic Zonation Hepatocyte Marker Dot Plot", ["liver", "zonation"], "muted_ochre", {"rows": 5, "cols": 6, "mode": "liv"}),
            ("kidney_nephron_dot", "Nephron Segment Marker Single-Cell Dot Plot", ["kidney", "nephron"], "slate_blue", {"rows": 6, "cols": 7, "mode": "kid"}),
            ("lung_epithelium_dot", "Airway Epithelial Lineage Marker Dot Plot", ["lung", "epithelium"], "sage_teal", {"rows": 5, "cols": 6, "mode": "lung"}),
            ("gut_crypt_villus", "Intestinal Crypt-Villus Marker Dot Plot", ["gut", "stem-cells"], "terracotta", {"rows": 6, "cols": 6, "mode": "gut"}),
            ("heart_cardio_dot", "Cardiac Cell-Type Canonical Marker Dot Plot", ["cardiology", "myocytes"], "dusty_plum", {"rows": 5, "cols": 7, "mode": "hrt"}),
            ("pancreas_islet_dot", "Pancreatic Islet Endocrine Marker Dot Plot", ["pancreas", "islets"], "muted_ochre", {"rows": 5, "cols": 6, "mode": "panc"}),
            ("tcell_exhaust_dot", "T-Cell Activation & Exhaustion Marker Dot Plot", ["t-cells", "exhaustion"], "terracotta", {"rows": 6, "cols": 7, "mode": "texh"}),
            ("macrophage_pol_dot", "Macrophage Polarization State Marker Dot Plot", ["macrophages", "myeloid"], "sage_teal", {"rows": 5, "cols": 6, "mode": "mac"}),
            ("spatial_niche_dot", "Spatial Transcriptomics Niche Marker Dot Plot", ["spatial", "niches"], "slate_blue", {"rows": 6, "cols": 6, "mode": "spat"}),
            ("cite_surface_dot", "CITE-Seq Surface Protein Marker Dot Plot", ["cite-seq", "surface-proteins"], "dusty_plum", {"rows": 5, "cols": 7, "mode": "cite"}),
            ("atac_gene_act_dot", "scATAC-Seq Gene-Activity Score Dot Plot", ["scatac", "chromatin"], "muted_ochre", {"rows": 6, "cols": 6, "mode": "atac"}),
            ("ligand_rec_dot", "Ligand-Receptor Interaction Strength Dot Plot", ["cell-communication", "receptors"], "terracotta", {"rows": 5, "cols": 7, "mode": "lr"}),
            ("pathway_enrich_dot", "Pathway Gene-Ratio & FDR Bubble Dot Plot", ["pathway-enrichment", "ora"], "slate_blue", {"rows": 6, "cols": 6, "mode": "ora"}),
            ("go_term_bubble_dot", "Gene Ontology Biological Process Dot Plot", ["go-terms", "enrichment"], "sage_teal", {"rows": 5, "cols": 6, "mode": "go"}),
            ("perturb_seq_dot", "Perturb-Seq Guide Target Module Dot Plot", ["perturb-seq", "crispr"], "dusty_plum", {"rows": 6, "cols": 7, "mode": "pert"}),
            ("organoid_diff_dot", "Brain Organoid Differentiation Marker Dot Plot", ["organoid", "neurodevelopment"], "muted_ochre", {"rows": 5, "cols": 6, "mode": "org"}),
            ("bone_marrow_hsc", "Hematopoietic Progenitor Lineage Dot Plot", ["hematopoiesis", "hsc"], "terracotta", {"rows": 6, "cols": 7, "mode": "hsc"}),
            ("retina_cell_dot", "Retinal Photoreceptor & Glia Marker Dot Plot", ["retina", "vision"], "slate_blue", {"rows": 5, "cols": 6, "mode": "ret"}),
            ("skin_keratino_dot", "Epidermal Keratinocyte Differentiation Dot Plot", ["skin", "dermatology"], "sage_teal", {"rows": 6, "cols": 6, "mode": "skin"}),
            ("plant_root_sc_dot", "Plant Root Meristem Cell-Type Dot Plot", ["plant-biology", "meristem"], "muted_ochre", {"rows": 5, "cols": 7, "mode": "root"}),
            ("cross_species_dot", "Cross-Species Conserved Cell-Type Dot Plot", ["evolution", "comparative"], "lab_graphite", {"rows": 6, "cols": 6, "mode": "xsp"}),
        ],
    ),
    (
        "split_violin_swarm", "split_violin", "signaling-arrows",
        ["violin-plot", "split-violin", "beeswarm", "distribution"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("case_ctrl_scrna", "Case Versus Control Split Violin-Swarm Plot", ["case-control", "scrna"], "slate_blue", {"groups": 3, "mode": "cc"}),
            ("treated_untreated", "Drug-Treated Versus Vehicle Split Violin Plot", ["drug-response", "perturbation"], "sage_teal", {"groups": 2, "mode": "trt"}),
            ("sex_stratified_vl", "Sex-Stratified Biomarker Split Violin Plot", ["sex-stratified", "biomarker"], "dusty_plum", {"groups": 3, "mode": "sex"}),
            ("pre_post_therapy", "Pre- Versus Post-Therapy Split Violin Plot", ["paired", "therapy"], "terracotta", {"groups": 3, "mode": "pre"}),
            ("wildtype_knockout", "Wild-Type Versus Knockout Split Violin Plot", ["knockout", "genetics"], "muted_ochre", {"groups": 2, "mode": "ko"}),
            ("young_aged_tissue", "Young Versus Aged Tissue Expression Split Violin", ["aging", "transcriptomics"], "slate_blue", {"groups": 3, "mode": "age"}),
            ("responder_nonresp", "Responder Versus Non-Responder Split Violin", ["immunotherapy", "response"], "terracotta", {"groups": 3, "mode": "rsp"}),
            ("primary_met_violin", "Primary Versus Metastatic Tumor Split Violin", ["oncology", "metastasis"], "dusty_plum", {"groups": 2, "mode": "met"}),
            ("spatial_core_edge", "Tumor Core Versus Margin Split Violin Plot", ["spatial", "margin"], "sage_teal", {"groups": 3, "mode": "edge"}),
            ("batch_before_after", "Pre- Versus Post-Integration QC Split Violin", ["qc", "integration"], "lab_graphite", {"groups": 3, "mode": "qc"}),
            ("bimodal_bistable", "Bimodal Bistable Expression Split Violin Plot", ["bimodal", "stochasticity"], "muted_ochre", {"groups": 2, "mode": "bim"}),
            ("atac_rna_modal", "Paired Accessibility-Expression Split Violin", ["multi-omics", "atac"], "slate_blue", {"groups": 3, "mode": "mod"}),
            ("allele_specific_vl", "Maternal Versus Paternal Allele Split Violin", ["imprinting", "ase"], "dusty_plum", {"groups": 2, "mode": "ase"}),
            ("mito_pct_qc_vl", "Cell-Cluster Mitochondrial Fraction Split Violin", ["single-cell", "mito-qc"], "lab_graphite", {"groups": 3, "mode": "mito"}),
            ("cytokine_stim_vl", "Unstimulated Versus Stimulated Split Violin", ["immunology", "stimulation"], "terracotta", {"groups": 3, "mode": "stim"}),
            ("microbiome_diet_vl", "Diet-Intervention Taxon Abundance Split Violin", ["microbiome", "nutrition"], "sage_teal", {"groups": 2, "mode": "diet"}),
            ("metabolite_fed_fast", "Fed Versus Fasted Metabolite Split Violin Plot", ["metabolism", "fasting"], "muted_ochre", {"groups": 3, "mode": "fast"}),
            ("electrophys_firing", "Neuron Firing-Rate Condition Split Violin Plot", ["neuroscience", "electrophysiology"], "dusty_plum", {"groups": 3, "mode": "fire"}),
            ("cell_morph_area_vl", "Nuclear Area Morphometry Split Violin Plot", ["imaging", "morphometry"], "slate_blue", {"groups": 2, "mode": "area"}),
            ("methylation_enh_vl", "Promoter Versus Enhancer Methylation Split Violin", ["methylation", "regulatory"], "sage_teal", {"groups": 3, "mode": "enh"}),
            ("protein_turn_vl", "Protein Half-Life Condition Split Violin Plot", ["proteomics", "turnover"], "terracotta", {"groups": 2, "mode": "turn"}),
            ("crispr_eff_split", "On-Target Efficiency Split Violin-Swarm Plot", ["crispr", "editing"], "muted_ochre", {"groups": 3, "mode": "edit"}),
            ("organoid_donor_vl", "Donor-Matched Organoid Phenotype Split Violin", ["organoid", "donor"], "slate_blue", {"groups": 3, "mode": "don"}),
            ("sleep_wake_cort", "Circadian Light-Dark Expression Split Violin", ["circadian", "physiology"], "dusty_plum", {"groups": 2, "mode": "circ"}),
            ("model_train_test", "Train Versus Validation Error Split Violin Plot", ["machine-learning", "diagnostics"], "lab_graphite", {"groups": 3, "mode": "ml"}),
        ],
    ),
]


CATALOG_PART_B: List[Tuple[str, str, str, List[str], List[str], List[Tuple[str, str, List[str], str, Dict[str, Any]]]]] = [
    (
        "raincloud_plot", "raincloud", "signaling-arrows",
        ["raincloud-plot", "half-violin", "boxplot", "distribution"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("three_arm_trial", "Three-Arm Clinical Endpoint Raincloud Plot", ["clinical-trial", "endpoint"], "slate_blue", {"groups": 3, "mode": "tri"}),
            ("two_group_effect", "Two-Group Effect Distribution Raincloud Plot", ["two-group", "effect-size"], "sage_teal", {"groups": 2, "mode": "two"}),
            ("biomarker_stages", "Disease-Stage Biomarker Raincloud Plot", ["staging", "biomarker"], "terracotta", {"groups": 3, "mode": "stg"}),
            ("rt_cognitive_task", "Reaction-Time Psychophysics Raincloud Plot", ["neuroscience", "psychophysics"], "dusty_plum", {"groups": 3, "mode": "rt"}),
            ("assay_plate_qc", "Multi-Plate Assay Signal Raincloud Plot", ["assay-qc", "plates"], "lab_graphite", {"groups": 3, "mode": "plt"}),
            ("drug_dose_tiers", "Low-Mid-High Dose Response Raincloud Plot", ["dose-tiers", "pharmacology"], "muted_ochre", {"groups": 3, "mode": "dos"}),
            ("single_cell_umi", "Single-Cell UMI Depth Raincloud QC Plot", ["single-cell", "umi"], "slate_blue", {"groups": 3, "mode": "umi"}),
            ("proteomics_cv_rc", "Proteomics Technical CV Raincloud Plot", ["proteomics", "precision"], "sage_teal", {"groups": 2, "mode": "cv"}),
            ("genotype_eqtl_rc", "Allelic Genotype AA-AB-BB eQTL Raincloud Plot", ["eqtl", "genotype"], "dusty_plum", {"groups": 3, "mode": "geno"}),
            ("microbiome_alpha", "Alpha-Diversity Shannon Index Raincloud Plot", ["microbiome", "diversity"], "sage_teal", {"groups": 3, "mode": "alph"}),
            ("cell_stiffness_afm", "AFM Cell Elasticity Modulus Raincloud Plot", ["biophysics", "afm"], "terracotta", {"groups": 2, "mode": "afm"}),
            ("tumor_volume_rc", "Preclinical Tumor Volume Raincloud Plot", ["oncology", "xenograft"], "terracotta", {"groups": 3, "mode": "tvol"}),
            ("synapse_amp_rc", "Miniature EPSC Amplitude Raincloud Plot", ["synapse", "electrophysiology"], "dusty_plum", {"groups": 2, "mode": "epsc"}),
            ("telomere_len_rc", "Cohort Telomere Length Raincloud Plot", ["aging", "telomeres"], "muted_ochre", {"groups": 3, "mode": "telo"}),
            ("metabolite_conc_rc", "Plasma Metabolite Concentration Raincloud", ["metabolomics", "plasma"], "slate_blue", {"groups": 3, "mode": "met"}),
            ("crispr_indel_rc", "CRISPR Editing Indel Frequency Raincloud Plot", ["crispr", "indels"], "sage_teal", {"groups": 3, "mode": "indl"}),
            ("antibody_affin_rc", "Antibody Binding Affinity Kd Raincloud Plot", ["antibodies", "affinity"], "dusty_plum", {"groups": 2, "mode": "kd"}),
            ("imaging_intens_rc", "Fluorescence Intensity Per-Cell Raincloud", ["microscopy", "fluorescence"], "muted_ochre", {"groups": 3, "mode": "fluo"}),
            ("soil_carbon_eco", "Ecosystem Soil Carbon Flux Raincloud Plot", ["ecology", "biogeochemistry"], "sage_teal", {"groups": 3, "mode": "soil"}),
            ("sleep_latency_rc", "Sleep-Onset Latency Clinical Raincloud Plot", ["sleep", "physiology"], "slate_blue", {"groups": 2, "mode": "slp"}),
            ("blood_glucose_rc", "Postprandial Glucose Excursion Raincloud Plot", ["metabolism", "glucose"], "terracotta", {"groups": 3, "mode": "gluc"}),
            ("read_length_lr", "Long-Read Sequencing Length Raincloud Plot", ["long-read", "qc"], "lab_graphite", {"groups": 2, "mode": "lrd"}),
            ("enzyme_kcat_rc", "Mutant Library Catalytic Rate Raincloud Plot", ["enzyme-engineering", "kcat"], "muted_ochre", {"groups": 3, "mode": "kcat"}),
            ("model_latency_rc", "Inference Latency Benchmark Raincloud Plot", ["benchmark", "latency"], "lab_graphite", {"groups": 3, "mode": "lat"}),
            ("bootstrap_ci_rc", "Bootstrap Parameter Estimate Raincloud Plot", ["bootstrap", "resampling"], "slate_blue", {"groups": 2, "mode": "boot"}),
        ],
    ),
    (
        "ridgeline_joyplot", "ridgeline", "signaling-arrows",
        ["ridgeline-plot", "joyplot", "stacked-density", "distribution"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("pseudotime_waves", "Single-Cell Pseudotime Expression Ridgeline", ["pseudotime", "single-cell"], "slate_blue", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("gsea_pathway_ridge", "GSEA Enriched Pathway Core-Gene Ridgeline", ["gsea", "pathways"], "sage_teal", {"ridges": 5, "bimodal": True, "multi_pal": True}),
            ("flow_hist_stack", "Flow Cytometry Marker Shift Ridgeline Plot", ["flow-cytometry", "shift"], "terracotta", {"ridges": 6, "bimodal": False, "multi_pal": False}),
            ("temporal_shift_rg", "Longitudinal Timepoint Shift Ridgeline Plot", ["longitudinal", "time-series"], "dusty_plum", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("dose_progression", "Dose-Escalation Response Shift Ridgeline", ["dose-escalation", "pharmacology"], "muted_ochre", {"ridges": 5, "bimodal": False, "multi_pal": False}),
            ("age_decade_dist", "Age-Decade Biomarker Distribution Ridgeline", ["epidemiology", "aging"], "slate_blue", {"ridges": 6, "bimodal": True, "multi_pal": True}),
            ("tissue_atlas_ridge", "Multi-Tissue Gene Expression Ridgeline Plot", ["tissue-atlas", "transcriptomics"], "sage_teal", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("cell_cycle_dna_rg", "Cell-Cycle DNA Content Progression Ridgeline", ["cell-cycle", "ploidy"], "terracotta", {"ridges": 5, "bimodal": True, "multi_pal": False}),
            ("chromatin_frag_rg", "ATAC-Seq Fragment-Size Periodicity Ridgeline", ["atacseq", "nucleosome"], "dusty_plum", {"ridges": 5, "bimodal": True, "multi_pal": True}),
            ("mcmc_posterior_rg", "Bayesian MCMC Posterior Parameter Ridgeline", ["bayesian", "posterior"], "slate_blue", {"ridges": 6, "bimodal": False, "multi_pal": False}),
            ("seasonal_temp_rg", "Monthly Climate Anomaly Density Ridgeline", ["climate", "seasonality"], "muted_ochre", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("protein_rmsd_rg", "Molecular Dynamics Conformation RMSD Ridgeline", ["md-simulation", "rmsd"], "sage_teal", {"ridges": 5, "bimodal": True, "multi_pal": True}),
            ("methylation_chr_rg", "Chromosome-Wise Methylation Density Ridgeline", ["methylation", "epigenetics"], "dusty_plum", {"ridges": 6, "bimodal": True, "multi_pal": False}),
            ("ribosome_pause_rg", "Codon Occupancy Dwell-Time Ridgeline Plot", ["translation", "riboseq"], "terracotta", {"ridges": 5, "bimodal": False, "multi_pal": True}),
            ("neural_tuning_rg", "Cortical Layer Firing-Rate Density Ridgeline", ["neuroscience", "layers"], "slate_blue", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("microbiome_ph_rg", "pH-Gradient Microbial Abundance Ridgeline", ["microbiome", "gradient"], "sage_teal", {"ridges": 5, "bimodal": False, "multi_pal": False}),
            ("drug_ic50_lineage", "Cancer Lineage Drug-Sensitivity Ridgeline", ["oncology", "lineages"], "terracotta", {"ridges": 6, "bimodal": True, "multi_pal": True}),
            ("spatial_depth_rg", "Cortical Depth Marker Density Ridgeline Plot", ["spatial", "cortical-depth"], "dusty_plum", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("read_qual_cycle_rg", "Sequencing Cycle Base-Quality Ridgeline Plot", ["sequencing", "qc"], "lab_graphite", {"ridges": 5, "bimodal": False, "multi_pal": False}),
            ("metabolite_diurn", "Diurnal Circadian Metabolite Ridgeline Plot", ["circadian", "metabolomics"], "muted_ochre", {"ridges": 6, "bimodal": False, "multi_pal": True}),
            ("antibody_somatic", "Somatic Hypermutation Load Ridgeline Plot", ["b-cells", "repertoire"], "slate_blue", {"ridges": 5, "bimodal": True, "multi_pal": True}),
            ("crispr_zscore_rg", "Screen Replicate Gene-Score Ridgeline Plot", ["crispr", "replicates"], "sage_teal", {"ridges": 5, "bimodal": False, "multi_pal": False}),
            ("cell_size_growth", "Cell-Size Division-Cycle Density Ridgeline", ["cell-growth", "biophysics"], "terracotta", {"ridges": 6, "bimodal": True, "multi_pal": True}),
            ("spectral_rt_ridge", "Chromatographic Retention-Time Ridgeline", ["chromatography", "mass-spec"], "lab_graphite", {"ridges": 5, "bimodal": False, "multi_pal": False}),
            ("attention_layer_rg", "Transformer Layer Activation Ridgeline Plot", ["deep-learning", "activations"], "dusty_plum", {"ridges": 6, "bimodal": True, "multi_pal": True}),
        ],
    ),
    (
        "beeswarm_sig_brackets", "beeswarm_sig", "signaling-arrows",
        ["beeswarm-plot", "significance-brackets", "group-comparison", "anova"],
        ["STATO:0000175", "STATO:0000166"],
        [
            ("anova_3grp_tukey", "Three-Group ANOVA Tukey-Bracket Beeswarm Plot", ["anova", "tukey"], "slate_blue", {"groups": 3, "biphasic": False}),
            ("kruskal_4grp_dunn", "Four-Group Kruskal-Wallis Beeswarm Plot", ["kruskal-wallis", "nonparametric"], "sage_teal", {"groups": 4, "biphasic": False}),
            ("vehicle_dose_cmp", "Vehicle Versus Escalating-Dose Beeswarm Plot", ["vehicle-control", "dose"], "terracotta", {"groups": 4, "biphasic": False}),
            ("rescue_biphasic_bs", "Knockout & Genetic-Rescue Beeswarm Plot", ["genetic-rescue", "knockout"], "dusty_plum", {"groups": 3, "biphasic": True}),
            ("elisa_cytokine_bs", "Cytokine ELISA Replicate Beeswarm Comparison", ["elisa", "cytokines"], "muted_ochre", {"groups": 3, "biphasic": False}),
            ("qpcr_fold_change", "RT-qPCR Relative Expression Beeswarm Plot", ["qpcr", "fold-change"], "slate_blue", {"groups": 4, "biphasic": False}),
            ("western_densit_bs", "Immunoblot Densitometry Ratio Beeswarm Plot", ["immunoblot", "quantification"], "lab_graphite", {"groups": 3, "biphasic": True}),
            ("tumor_weight_end", "Endpoint Tumor-Weight Treatment Beeswarm", ["oncology", "preclinical"], "terracotta", {"groups": 4, "biphasic": False}),
            ("if_puncta_count", "Immunofluorescence Puncta-Count Beeswarm", ["microscopy", "puncta"], "sage_teal", {"groups": 3, "biphasic": False}),
            ("donor_pseudobulk", "Donor-Level Pseudobulk Gene Beeswarm Plot", ["pseudobulk", "replicates"], "dusty_plum", {"groups": 3, "biphasic": False}),
            ("behavior_maze_bs", "Behavioral Assay Group-Comparison Beeswarm", ["neuroscience", "behavior"], "muted_ochre", {"groups": 4, "biphasic": True}),
            ("titer_neutralize", "Neutralizing Antibody Titer Beeswarm Plot", ["serology", "vaccine"], "slate_blue", {"groups": 4, "biphasic": False}),
            ("metabolic_ocr_bs", "Mitochondrial Oxygen-Consumption Beeswarm", ["bioenergetics", "metabolism"], "sage_teal", {"groups": 3, "biphasic": True}),
            ("colony_cfu_bs", "Bacterial CFU Log-Reduction Beeswarm Plot", ["microbiology", "antimicrobial"], "terracotta", {"groups": 4, "biphasic": False}),
            ("organoid_diam_bs", "Organoid Diameter Growth-Assay Beeswarm", ["organoids", "morphometry"], "dusty_plum", {"groups": 3, "biphasic": False}),
            ("cell_viab_assay", "Cell-Viability Perturbation Beeswarm Plot", ["viability", "cytotoxicity"], "muted_ochre", {"groups": 4, "biphasic": False}),
            ("wound_scratch_bs", "Cell-Migration Scratch-Closure Beeswarm Plot", ["cell-migration", "assay"], "slate_blue", {"groups": 3, "biphasic": True}),
            ("clinical_crp_bs", "Inflammatory Biomarker Cohort Beeswarm Plot", ["clinical", "inflammation"], "terracotta", {"groups": 3, "biphasic": False}),
            ("eqtl_genotype_bs", "Three-Genotype Cis-eQTL Beeswarm Comparison", ["eqtl", "genetics"], "sage_teal", {"groups": 3, "biphasic": False}),
            ("transfection_eff", "Vector Transfection Efficiency Beeswarm Plot", ["gene-delivery", "vectors"], "dusty_plum", {"groups": 4, "biphasic": False}),
            ("synaptic_spine_bs", "Dendritic Spine-Density Beeswarm Comparison", ["neuroscience", "dendrites"], "muted_ochre", {"groups": 3, "biphasic": True}),
            ("fibrosis_area_bs", "Histological Fibrosis-Area Beeswarm Plot", ["histology", "fibrosis"], "terracotta", {"groups": 4, "biphasic": False}),
            ("enzyme_activity", "Specific Enzyme-Activity Mutant Beeswarm", ["biochemistry", "mutagenesis"], "slate_blue", {"groups": 4, "biphasic": True}),
            ("soil_yield_trial", "Agronomic Treatment Yield Beeswarm Plot", ["agronomy", "field-trial"], "sage_teal", {"groups": 3, "biphasic": False}),
            ("ablation_study_bs", "Model Ablation Cross-Fold Beeswarm Comparison", ["ablation", "benchmark"], "lab_graphite", {"groups": 4, "biphasic": False}),
        ],
    ),
    (
        "flow_cytometry_quadrant_contour", "flow_contour", "labware-assays",
        ["flow-cytometry", "quadrant-gating", "2d-contour", "kde"],
        ["OBI:0000916", "EDAM:data_2884"],
        [
            ("cd4_cd8_quadrant", "CD4 Versus CD8 T-Cell Quadrant Gating Plot", ["t-cells", "immunophenotyping"], "slate_blue", {"gate": "quadrant", "mode": "cd48"}),
            ("annexin_pi_apopt", "Apoptosis Early-Late Quadrant Contour Plot", ["apoptosis", "viability"], "terracotta", {"gate": "quadrant", "mode": "apop"}),
            ("fsc_ssc_polygon", "Forward-Versus-Side Scatter Polygon Gate Plot", ["fsc-ssc", "singlet"], "sage_teal", {"gate": "polygon", "mode": "fsc"}),
            ("bcell_memory_ell", "Memory B-Cell Elliptical Contour Gate Plot", ["b-cells", "memory"], "dusty_plum", {"gate": "ellipse", "mode": "bcel"}),
            ("cytokine_ics_quad", "Intracellular Cytokine Staining Quadrant Plot", ["ics", "cytokines"], "muted_ochre", {"gate": "quadrant", "mode": "ics"}),
            ("treg_foxp3_poly", "Regulatory T-Cell Polygon Gating Contour", ["treg", "immunology"], "slate_blue", {"gate": "polygon", "mode": "treg"}),
            ("nk_cd56_cd16", "NK-Cell Subset 2D Density Contour Plot", ["nk-cells", "innate"], "sage_teal", {"gate": "ellipse", "mode": "nk"}),
            ("myeloid_m1_m2", "Macrophage Surface-Marker Quadrant Gate Plot", ["macrophages", "myeloid"], "terracotta", {"gate": "quadrant", "mode": "mac"}),
            ("stem_cd34_cd38", "Hematopoietic Stem-Cell Polygon Gate Contour", ["hsc", "bone-marrow"], "dusty_plum", {"gate": "polygon", "mode": "hsc"}),
            ("cell_cycle_edu", "EdU-DAPI S-Phase Cell-Cycle Contour Plot", ["cell-cycle", "proliferation"], "muted_ochre", {"gate": "polygon", "mode": "edu"}),
            ("phospho_flow_kde", "Phospho-Flow Signaling Activation Contour", ["phospho-flow", "signaling"], "slate_blue", {"gate": "ellipse", "mode": "pflo"}),
            ("cite_seq_adt_gate", "CITE-Seq Dual Surface-Protein Quadrant Plot", ["cite-seq", "adt"], "sage_teal", {"gate": "quadrant", "mode": "adt"}),
            ("crispr_gfp_sort", "Fluorescent Reporter Flow-Sorting Gate Plot", ["cell-sorting", "reporter"], "terracotta", {"gate": "polygon", "mode": "gfp"}),
            ("tetramer_antigen", "Antigen-Specific MHC-Multimer Contour Gate", ["tetramer", "tcr"], "dusty_plum", {"gate": "ellipse", "mode": "tetr"}),
            ("mito_jc1_pot", "Mitochondrial Membrane-Potential Quadrant", ["mitochondria", "bioenergetics"], "muted_ochre", {"gate": "quadrant", "mode": "jc1"}),
            ("ros_oxidative_kde", "Oxidative Stress Dual-Dye Density Contour", ["ros", "stress"], "terracotta", {"gate": "ellipse", "mode": "ros"}),
            ("platelets_activ", "Platelet Activation Dual-Marker Quadrant", ["hematology", "platelets"], "slate_blue", {"gate": "quadrant", "mode": "plt"}),
            ("microbe_live_dead", "Microbial Live-Dead Viability Contour Gate", ["microbiology", "viability"], "sage_teal", {"gate": "polygon", "mode": "live"}),
            ("yeast_display_sort", "Yeast Surface-Display Affinity Sorting Gate", ["protein-engineering", "display"], "dusty_plum", {"gate": "polygon", "mode": "yst"}),
            ("bivariate_kde_gen", "Bivariate Kernel Density Iso-Contour Plot", ["kde", "bivariate"], "lab_graphite", {"gate": "ellipse", "mode": "kde"}),
            ("posterior_2d_hpd", "2D Bayesian Posterior Credible Contour Plot", ["bayesian", "hpd-region"], "slate_blue", {"gate": "ellipse", "mode": "hpd"}),
            ("ramachandran_kde", "Protein Backbone Torsion Angle Contour Plot", ["structural-bio", "torsion"], "muted_ochre", {"gate": "quadrant", "mode": "rama"}),
            ("spectral_unmix_qc", "Spectral Flow Compensation QC Quadrant Plot", ["compensation", "qc"], "lab_graphite", {"gate": "quadrant", "mode": "comp"}),
            ("droplet_ddpcr_2d", "Multiplex Digital PCR 2D Amplitude Quadrant", ["ddpcr", "droplets"], "sage_teal", {"gate": "quadrant", "mode": "ddp"}),
            ("spatial_coexpr_2d", "Dual-Gene Spatial Co-Expression Contour Plot", ["spatial", "co-expression"], "dusty_plum", {"gate": "ellipse", "mode": "coex"}),
        ],
    ),
    (
        "pca_umap_biplot", "pca_umap_biplot", "signaling-arrows",
        ["pca", "umap", "biplot", "dimensionality-reduction"],
        ["EDAM:operation_2939", "STATO:0000166"],
        [
            ("pca_rnaseq_biplot", "RNA-Seq Sample PCA Biplot with Gene Loadings", ["rnaseq", "loadings"], "slate_blue", {"loadings": True, "mode": "rna"}),
            ("umap_scrna_atlas", "Single-Cell UMAP Cluster-Ellipse Embedding", ["umap", "single-cell"], "sage_teal", {"loadings": False, "mode": "umap"}),
            ("tsne_immune_atlas", "Immune Subpopulation t-SNE Cluster Embedding", ["tsne", "immunology"], "dusty_plum", {"loadings": False, "mode": "tsne"}),
            ("plsda_metabolomics", "Metabolomics PLS-DA Biplot with Loadings", ["pls-da", "metabolomics"], "muted_ochre", {"loadings": True, "mode": "pls"}),
            ("pcoa_microbiome", "Microbiome Beta-Diversity PCoA Ellipse Plot", ["pcoa", "microbiome"], "sage_teal", {"loadings": True, "mode": "pcoa"}),
            ("cca_ecological", "Ecological Canonical Correspondence Biplot", ["cca", "ecology"], "muted_ochre", {"loadings": True, "mode": "cca"}),
            ("rda_env_gradient", "Redundancy Analysis Environmental Vector Biplot", ["rda", "environment"], "slate_blue", {"loadings": True, "mode": "rda"}),
            ("pca_pop_ancestry", "Population Genetics Ancestry PCA Cluster Plot", ["ancestry", "genetics"], "terracotta", {"loadings": False, "mode": "anc"}),
            ("pca_proteomics_qc", "Proteomics Batch-QC PCA Ellipses & Loadings", ["proteomics", "qc"], "lab_graphite", {"loadings": True, "mode": "prot"}),
            ("nmf_factor_embed", "Non-Negative Matrix Factorization Embedding", ["nmf", "latent-factors"], "dusty_plum", {"loadings": True, "mode": "nmf"}),
            ("lda_discriminant", "Linear Discriminant Analysis Biplot Ellipses", ["lda", "classification"], "terracotta", {"loadings": True, "mode": "lda"}),
            ("mofa_multiomics", "Multi-Omics Factor Analysis Latent Biplot", ["multi-omics", "factor-analysis"], "slate_blue", {"loadings": True, "mode": "mofa"}),
            ("atac_lsi_umap", "scATAC-Seq LSI-UMAP Chromatin State Embedding", ["scatac", "lsi"], "dusty_plum", {"loadings": False, "mode": "lsi"}),
            ("chem_space_umap", "Chemical Fingerprint Space UMAP Clustering", ["cheminformatics", "chemical-space"], "muted_ochre", {"loadings": False, "mode": "chem"}),
            ("protein_esm_umap", "Protein Language Embedding Family UMAP Plot", ["protein-lm", "embeddings"], "sage_teal", {"loadings": False, "mode": "plm"}),
            ("morph_cellpaint_pc", "Cell-Painting Morphology PCA Feature Biplot", ["cell-painting", "morphology"], "terracotta", {"loadings": True, "mode": "morf"}),
            ("methylation_pca", "Tumor Methylation Subtype PCA Ellipse Plot", ["methylation", "subtypes"], "slate_blue", {"loadings": False, "mode": "meth"}),
            ("lipidome_biplot", "Lipid Class Covariance PCA Loading Biplot", ["lipidomics", "covariance"], "muted_ochre", {"loadings": True, "mode": "lip"}),
            ("phate_trajectory", "Manifold Diffusion Potential Embedding Plot", ["manifold", "trajectory"], "sage_teal", {"loadings": False, "mode": "phat"}),
            ("spectral_raman_pca", "Raman Spectroscopy Tissue Classification PCA", ["spectroscopy", "raman"], "dusty_plum", {"loadings": True, "mode": "ram"}),
            ("clinical_pheno_pca", "Patient Phenotype Clustering PCA Biplot", ["clinical-phenotypes", "clustering"], "terracotta", {"loadings": True, "mode": "phen"}),
            ("drug_moa_biplot", "Drug Mechanism-of-Action Signature Biplot", ["pharmacology", "moa"], "slate_blue", {"loadings": True, "mode": "moa"}),
            ("neural_pop_pca", "Neural Population State-Space PCA Biplot", ["neuroscience", "state-space"], "dusty_plum", {"loadings": True, "mode": "neur"}),
            ("soil_geochem_bipl", "Geochemical Compositional CLR-PCA Biplot", ["geochemistry", "compositional"], "muted_ochre", {"loadings": True, "mode": "clr"}),
            ("batch_harm_umap", "Batch-Harmonized Integrated UMAP Embedding", ["integration", "harmonization"], "lab_graphite", {"loadings": False, "mode": "harm"}),
        ],
    ),
    (
        "scree_cumulative_variance", "scree_elbow", "signaling-arrows",
        ["scree-plot", "elbow-curve", "eigenvalues", "variance-explained"],
        ["STATO:0000166", "EDAM:operation_2939"],
        [
            ("pca_variance_elbow", "PCA Eigenvalue Scree & Cumulative Variance Plot", ["pca", "cumulative-variance"], "slate_blue", {"n_pcs": 8, "decay": 0.56, "elbow": 2}),
            ("scrna_pc_select", "Single-Cell PCA Dimension-Selection Scree Plot", ["single-cell", "pc-selection"], "sage_teal", {"n_pcs": 9, "decay": 0.62, "elbow": 3}),
            ("kmeans_wcss_elbow", "K-Means Within-Cluster Sum-of-Squares Elbow", ["clustering", "k-selection"], "terracotta", {"n_pcs": 7, "decay": 0.52, "elbow": 2}),
            ("svd_rank_trunc", "SVD Low-Rank Matrix Truncation Scree Plot", ["svd", "low-rank"], "dusty_plum", {"n_pcs": 8, "decay": 0.48, "elbow": 2}),
            ("factor_parallel", "Factor Analysis Parallel-Threshold Scree Plot", ["factor-analysis", "parallel"], "muted_ochre", {"n_pcs": 8, "decay": 0.64, "elbow": 3}),
            ("nmf_rank_elbow", "NMF Cophenetic & Reconstruction Scree Curve", ["nmf", "rank-selection"], "slate_blue", {"n_pcs": 7, "decay": 0.58, "elbow": 2}),
            ("pls_ncomp_scree", "PLS Latent-Component Variance Scree Plot", ["pls", "chemometrics"], "sage_teal", {"n_pcs": 7, "decay": 0.54, "elbow": 2}),
            ("mca_inertia_scree", "Multiple Correspondence Inertia Scree Plot", ["mca", "inertia"], "dusty_plum", {"n_pcs": 8, "decay": 0.66, "elbow": 3}),
            ("popgen_eigen_scree", "Population Structure Tracy-Widom Scree Plot", ["population-genetics", "eigenvalues"], "terracotta", {"n_pcs": 9, "decay": 0.60, "elbow": 3}),
            ("md_essential_dyn", "Molecular Dynamics Essential-Modes Scree Plot", ["md-simulation", "modes"], "muted_ochre", {"n_pcs": 8, "decay": 0.50, "elbow": 2}),
            ("spectral_eof_scree", "Climate Empirical Orthogonal Function Scree", ["eof", "climate"], "slate_blue", {"n_pcs": 9, "decay": 0.68, "elbow": 3}),
            ("eeg_ica_variance", "EEG Independent Component Variance Scree Plot", ["eeg", "ica"], "dusty_plum", {"n_pcs": 8, "decay": 0.55, "elbow": 2}),
            ("multiomic_mofa_var", "Multi-Omics Factor Variance-Explained Scree", ["multi-omics", "factors"], "sage_teal", {"n_pcs": 8, "decay": 0.61, "elbow": 3}),
            ("metabolomics_pca_s", "Metabolomics PCA Component Scree-Elbow Plot", ["metabolomics", "pca"], "muted_ochre", {"n_pcs": 7, "decay": 0.53, "elbow": 2}),
            ("atac_lsi_depth", "scATAC LSI Component Depth-Variance Scree", ["scatac", "lsi"], "slate_blue", {"n_pcs": 9, "decay": 0.65, "elbow": 3}),
            ("kaiser_eig1_scree", "Kaiser Criterion Eigenvalue-Cutoff Scree Plot", ["kaiser-criterion", "psychometrics"], "lab_graphite", {"n_pcs": 8, "decay": 0.57, "elbow": 2}),
            ("tensor_cp_rank", "Tensor CP-Decomposition Rank Scree Curve", ["tensor", "decomposition"], "terracotta", {"n_pcs": 7, "decay": 0.51, "elbow": 2}),
            ("hyperspectral_pca", "Hyperspectral Imaging Band-Reduction Scree", ["hyperspectral", "imaging"], "sage_teal", {"n_pcs": 9, "decay": 0.46, "elbow": 2}),
            ("sparse_pca_scree", "Sparse-PCA Explained-Variance Scree Plot", ["sparse-pca", "regularization"], "dusty_plum", {"n_pcs": 8, "decay": 0.63, "elbow": 3}),
            ("pca_whitening_spec", "Covariance Eigenspectrum Decay Scree Plot", ["covariance", "eigenspectrum"], "lab_graphite", {"n_pcs": 9, "decay": 0.59, "elbow": 3}),
            ("graph_laplacian_sp", "Graph Laplacian Spectral Gap Scree Plot", ["spectral-clustering", "graph"], "slate_blue", {"n_pcs": 8, "decay": 0.54, "elbow": 2}),
            ("proteome_svd_scree", "Quantitative Proteome SVD Variance Scree", ["proteomics", "svd"], "muted_ochre", {"n_pcs": 7, "decay": 0.58, "elbow": 2}),
            ("clinical_risk_dim", "Clinical Feature Reduction Cumulative Scree", ["clinical-ai", "feature-reduction"], "terracotta", {"n_pcs": 8, "decay": 0.62, "elbow": 3}),
            ("fmri_bold_pca", "fMRI Resting-State Component Scree Plot", ["fmri", "neuroimaging"], "dusty_plum", {"n_pcs": 9, "decay": 0.67, "elbow": 3}),
            ("kernel_pca_scree", "Nonlinear Kernel-PCA Eigenvalue Scree Plot", ["kernel-pca", "nonlinear"], "sage_teal", {"n_pcs": 8, "decay": 0.52, "elbow": 2}),
        ],
    ),
    (
        "loess_gam_regression", "loess_gam", "signaling-arrows",
        ["loess", "gam", "nonlinear-regression", "confidence-ribbon"],
        ["STATO:0000107", "STATO:0000196"],
        [
            ("loess_smooth_ci", "LOESS Local Polynomial Regression 95% CI Ribbon", ["loess", "local-regression"], "slate_blue", {"shape": "wave", "mode": "loes"}),
            ("gam_cubic_spline", "Generalized Additive Model Cubic-Spline Curve", ["gam", "splines"], "sage_teal", {"shape": "cubic", "mode": "gam"}),
            ("pseudotime_gene_tr", "Single-Cell Pseudotime Gene-Trend GAM Curve", ["pseudotime", "gene-trend"], "dusty_plum", {"shape": "hump", "mode": "pseu"}),
            ("age_biomarker_gam", "Nonlinear Age-Biomarker Trajectory GAM Curve", ["aging", "trajectory"], "terracotta", {"shape": "concave", "mode": "age"}),
            ("circadian_cosinor", "Circadian Harmonic Nonlinear Trend CI Ribbon", ["circadian", "rhythms"], "muted_ochre", {"shape": "wave", "mode": "circ"}),
            ("growth_allometry", "Allometric Growth Saturation Smooth CI Curve", ["growth-curve", "allometry"], "sage_teal", {"shape": "concave", "mode": "grow"}),
            ("thermal_perf_curve", "Thermal Performance Unimodal Hump GAM Curve", ["ecology", "thermal-performance"], "terracotta", {"shape": "hump", "mode": "thrm"}),
            ("gp_posterior_ci", "Gaussian Process Posterior Mean & 95% Ribbon", ["gaussian-process", "uncertainty"], "slate_blue", {"shape": "wave", "mode": "gp"}),
            ("restricted_spline", "Restricted Cubic-Spline Cox-Hazard Curve", ["rcs", "epidemiology"], "dusty_plum", {"shape": "cubic", "mode": "rcs"}),
            ("env_exposure_gam", "Environmental Exposure-Response GAM Ribbon", ["epidemiology", "exposure"], "muted_ochre", {"shape": "concave", "mode": "env"}),
            ("gc_content_bias", "Sequencing GC-Content LOESS Bias Curve", ["sequencing", "gc-bias"], "lab_graphite", {"shape": "hump", "mode": "gc"}),
            ("mean_var_trend", "RNA-Seq Mean-Variance Dispersion LOESS Curve", ["rnaseq", "dispersion"], "slate_blue", {"shape": "concave", "mode": "mvt"}),
            ("longitudinal_lmm", "Longitudinal Mixed-Effects Smooth Trajectory", ["longitudinal", "mixed-model"], "sage_teal", {"shape": "cubic", "mode": "lmm"}),
            ("vaccine_waning_ci", "Antibody Waning Nonlinear Decay CI Ribbon", ["immunology", "waning"], "terracotta", {"shape": "concave", "mode": "wan"}),
            ("learning_curve_ci", "Model Sample-Size Learning Curve CI Ribbon", ["learning-curve", "ml"], "lab_graphite", {"shape": "concave", "mode": "lrn"}),
            ("hormetic_biphasic", "Hormetic Biphasic Dose-Trend GAM Curve", ["toxicology", "hormesis"], "dusty_plum", {"shape": "hump", "mode": "horm"}),
            ("cell_cycle_expr", "Cell-Cycle Phase Expression Spline Ribbon", ["cell-cycle", "spline"], "muted_ochre", {"shape": "wave", "mode": "cyc"}),
            ("spatial_gradient", "Spatial Tissue-Axis Expression Gradient GAM", ["spatial", "gradient"], "sage_teal", {"shape": "cubic", "mode": "grad"}),
            ("neural_psth_ci", "Peristimulus Neural Firing-Rate Smooth Ribbon", ["neuroscience", "psth"], "slate_blue", {"shape": "hump", "mode": "psth"}),
            ("chromatog_baseline", "Baseline Drift Correction LOESS Smooth Curve", ["chromatography", "baseline"], "lab_graphite", {"shape": "wave", "mode": "base"}),
            ("tumor_growth_spline", "Preclinical Tumor Growth Nonlinear CI Ribbon", ["oncology", "growth"], "terracotta", {"shape": "cubic", "mode": "tum"}),
            ("microbiome_age_gam", "Infant Microbiome Maturation Smooth Curve", ["microbiome", "maturation"], "sage_teal", {"shape": "concave", "mode": "mat"}),
            ("metabolite_postpr", "Postprandial Metabolic Excursion GAM Ribbon", ["metabolism", "excursion"], "muted_ochre", {"shape": "hump", "mode": "post"}),
            ("quantile_reg_ci", "Nonlinear Quantile-Regression Trend Ribbon", ["quantile-regression", "robust"], "dusty_plum", {"shape": "cubic", "mode": "qreg"}),
            ("kalman_smooth_ci", "State-Space Smoother Posterior 95% CI Band", ["kalman-filter", "time-series"], "slate_blue", {"shape": "wave", "mode": "kalm"}),
        ],
    ),
    (
        "dose_response_4pl_hill", "dose_response_4pl", "labware-assays",
        ["dose-response", "4pl-hill", "ic50", "ec50"],
        ["OBI:0001190", "STATO:0000107"],
        [
            ("ic50_inhibitor", "4PL Sigmoidal Inhibitor IC50 Dose-Response Curve", ["ic50", "inhibition"], "slate_blue", {"agonist": False, "ic50": 0.48, "slope": 10.5, "two_curves": False}),
            ("ec50_agonist", "4PL Sigmoidal Agonist EC50 Dose-Response Curve", ["ec50", "activation"], "sage_teal", {"agonist": True, "ic50": 0.46, "slope": 10.0, "two_curves": False}),
            ("wt_vs_mutant_shift", "Wild-Type Versus Resistance-Shift IC50 Curves", ["resistance", "ic50-shift"], "terracotta", {"agonist": False, "ic50": 0.40, "slope": 11.0, "two_curves": True}),
            ("partial_agonist", "Full Versus Partial Agonist EC50 Comparison", ["partial-agonist", "gpcr"], "dusty_plum", {"agonist": True, "ic50": 0.42, "slope": 9.5, "two_curves": True}),
            ("steep_hill_coop", "High-Hill-Slope Cooperative Dose-Response Curve", ["cooperativity", "hill-slope"], "slate_blue", {"agonist": False, "ic50": 0.50, "slope": 16.0, "two_curves": False}),
            ("shallow_hill_het", "Shallow-Slope Heterogeneous Binding 4PL Curve", ["shallow-slope", "heterogeneity"], "muted_ochre", {"agonist": False, "ic50": 0.52, "slope": 6.5, "two_curves": False}),
            ("cytotoxicity_ld50", "Cell-Viability Cytotoxicity LD50 Sigmoid Curve", ["cytotoxicity", "viability"], "terracotta", {"agonist": False, "ic50": 0.54, "slope": 11.5, "two_curves": True}),
            ("elisa_standard_4pl", "Immunoassay 4PL Calibration Standard Curve", ["elisa", "standard-curve"], "sage_teal", {"agonist": True, "ic50": 0.50, "slope": 9.0, "two_curves": False}),
            ("neutralize_nt50", "Viral Neutralization Assay NT50 Sigmoid Curve", ["virology", "neutralization"], "slate_blue", {"agonist": False, "ic50": 0.45, "slope": 10.0, "two_curves": True}),
            ("antibiotic_mic_4pl", "Antimicrobial Growth-Inhibition MIC Curve", ["antibiotic", "mic"], "muted_ochre", {"agonist": False, "ic50": 0.47, "slope": 14.0, "two_curves": False}),
            ("radioligand_ki", "Competitive Radioligand Displacement Ki Curve", ["binding", "displacement"], "dusty_plum", {"agonist": False, "ic50": 0.44, "slope": 9.2, "two_curves": True}),
            ("thermal_melt_tm", "Protein Thermal Denaturation Melt-Curve (Tm)", ["dsf", "melting-temp"], "terracotta", {"agonist": True, "ic50": 0.52, "slope": 13.5, "two_curves": True}),
            ("ph_titration_pka", "Acid-Base pH Titration Inflection pKa Curve", ["titration", "pka"], "sage_teal", {"agonist": True, "ic50": 0.50, "slope": 12.0, "two_curves": False}),
            ("ion_channel_patch", "Ion-Channel Patch-Clamp Blockade IC50 Curve", ["electrophysiology", "ion-channel"], "slate_blue", {"agonist": False, "ic50": 0.43, "slope": 10.8, "two_curves": True}),
            ("allosteric_pam_ec", "Positive Allosteric Modulator EC50 Left-Shift", ["allosteric", "pam"], "dusty_plum", {"agonist": True, "ic50": 0.38, "slope": 9.8, "two_curves": True}),
            ("protac_degrad_dc50", "Targeted Protein Degradation DC50 Curve", ["protac", "dc50"], "terracotta", {"agonist": False, "ic50": 0.41, "slope": 11.2, "two_curves": False}),
            ("organoid_ic50_pair", "Patient Organoid Drug-Sensitivity IC50 Curves", ["organoid", "precision-medicine"], "sage_teal", {"agonist": False, "ic50": 0.46, "slope": 8.8, "two_curves": True}),
            ("adc_bystander_ic50", "ADC Potency Dual Cell-Line IC50 Comparison", ["adc", "potency"], "slate_blue", {"agonist": False, "ic50": 0.39, "slope": 12.5, "two_curves": True}),
            ("tox_bmd_ecotox", "Ecotoxicology Benchmark-Dose 4PL Curve", ["ecotoxicology", "bmd"], "muted_ochre", {"agonist": False, "ic50": 0.56, "slope": 9.5, "two_curves": False}),
            ("crispri_titration", "CRISPRi Guide-Mismatch Expression Titration", ["crispri", "titration"], "dusty_plum", {"agonist": True, "ic50": 0.49, "slope": 8.2, "two_curves": False}),
            ("inducer_promoter", "Synthetic Inducible-Promoter Transfer Function", ["synthetic-biology", "promoter"], "sage_teal", {"agonist": True, "ic50": 0.44, "slope": 13.0, "two_curves": True}),
            ("spr_steady_kd", "Equilibrium Binding Saturation Kd Sigmoid", ["biophysics", "kd"], "lab_graphite", {"agonist": True, "ic50": 0.47, "slope": 8.5, "two_curves": False}),
            ("synergy_combo_shf", "Drug-Combination Potency Shift IC50 Curves", ["synergy", "combination"], "terracotta", {"agonist": False, "ic50": 0.37, "slope": 10.2, "two_curves": True}),
            ("psychometric_50", "Sensory Psychometric Threshold 50% Sigmoid", ["psychophysics", "threshold"], "slate_blue", {"agonist": True, "ic50": 0.51, "slope": 11.0, "two_curves": False}),
            ("herg_safety_ic50", "Cardiac Safety-Margin IC50 Dose-Response Curve", ["cardiac-safety", "toxicology"], "muted_ochre", {"agonist": False, "ic50": 0.58, "slope": 10.0, "two_curves": True}),
        ],
    ),
    (
        "michaelis_menten_saturation", "michaelis_menten", "labware-assays",
        ["michaelis-menten", "enzyme-kinetics", "vmax", "km"],
        ["SBO:0000028", "EDAM:data_2884"],
        [
            ("classic_hyperbola", "Classic Michaelis-Menten Hyperbolic Saturation", ["saturation", "biochemistry"], "slate_blue", {"km": 0.16, "vmax": 0.90, "inhib": "competitive"}),
            ("competitive_shift", "Competitive Inhibition Apparent-Km Shift Plot", ["competitive", "inhibition"], "terracotta", {"km": 0.14, "vmax": 0.92, "inhib": "competitive"}),
            ("noncomp_vmax_drop", "Non-Competitive Inhibition Vmax-Drop Kinetics", ["noncompetitive", "vmax-drop"], "dusty_plum", {"km": 0.18, "vmax": 0.90, "inhib": "noncompetitive"}),
            ("allosteric_sigmoid", "Cooperative Allosteric Sigmoidal Kinetics Plot", ["allosteric", "cooperativity"], "sage_teal", {"km": 0.20, "vmax": 0.88, "inhib": "allosteric"}),
            ("high_affinity_km", "Low-Km High-Affinity Enzyme Kinetics Curve", ["high-affinity", "low-km"], "slate_blue", {"km": 0.10, "vmax": 0.92, "inhib": "noncompetitive"}),
            ("low_affinity_km", "High-Km Low-Affinity Metabolic Enzyme Curve", ["low-affinity", "glucokinase"], "muted_ochre", {"km": 0.32, "vmax": 0.90, "inhib": "competitive"}),
            ("mutant_wt_compare", "Wild-Type Versus Active-Site Mutant Kinetics", ["mutagenesis", "catalysis"], "sage_teal", {"km": 0.15, "vmax": 0.90, "inhib": "noncompetitive"}),
            ("membrane_transport", "Facilitated-Diffusion Transporter Saturation", ["transporter", "uptake"], "slate_blue", {"km": 0.22, "vmax": 0.86, "inhib": "competitive"}),
            ("receptor_scatchard", "Ligand-Receptor Specific Binding Saturation", ["receptor-binding", "bmax"], "dusty_plum", {"km": 0.17, "vmax": 0.89, "inhib": "noncompetitive"}),
            ("cyp450_clearance", "Hepatic CYP450 Intrinsic-Clearance Kinetics", ["dmpk", "cyp450"], "terracotta", {"km": 0.24, "vmax": 0.88, "inhib": "competitive"}),
            ("protease_cleavage", "Fluorogenic Protease Initial-Velocity Kinetics", ["protease", "assay"], "muted_ochre", {"km": 0.19, "vmax": 0.91, "inhib": "noncompetitive"}),
            ("kinase_atp_km", "Protein Kinase ATP-Saturation Kinetics Curve", ["kinase", "atp"], "slate_blue", {"km": 0.13, "vmax": 0.92, "inhib": "competitive"}),
            ("monod_microbial", "Monod Microbial Specific-Growth Kinetics Curve", ["monod", "bioprocess"], "sage_teal", {"km": 0.21, "vmax": 0.87, "inhib": "allosteric"}),
            ("langmuir_adsorp", "Langmuir Surface-Adsorption Isotherm Curve", ["langmuir", "adsorption"], "lab_graphite", {"km": 0.18, "vmax": 0.90, "inhib": "competitive"}),
            ("oxygen_hemoglobin", "Myoglobin Hyperbolic vs Hemoglobin Sigmoidal", ["oxygen-binding", "hemoglobin"], "terracotta", {"km": 0.15, "vmax": 0.91, "inhib": "allosteric"}),
            ("ph_optima_shift", "pH-Dependent Enzyme Catalytic Velocity Curve", ["ph-effect", "enzyme"], "dusty_plum", {"km": 0.20, "vmax": 0.89, "inhib": "noncompetitive"}),
            ("cofactor_saturate", "Coenzyme NAD-Saturation Michaelis-Menten Curve", ["cofactor", "nad"], "muted_ochre", {"km": 0.16, "vmax": 0.90, "inhib": "competitive"}),
            ("crispr_cas_turn", "Cas Nuclease Substrate Turnover Kinetics", ["crispr", "nuclease"], "slate_blue", {"km": 0.14, "vmax": 0.88, "inhib": "noncompetitive"}),
            ("polymerase_dntp", "DNA Polymerase dNTP Incorporation Kinetics", ["polymerase", "replication"], "sage_teal", {"km": 0.12, "vmax": 0.91, "inhib": "competitive"}),
            ("photosyn_light", "Photosynthetic Light-Response Saturation Curve", ["photosynthesis", "plant-phys"], "sage_teal", {"km": 0.25, "vmax": 0.88, "inhib": "allosteric"}),
            ("immobilized_enz", "Immobilized Biocatalyst Apparent-Km Kinetics", ["biocatalysis", "immobilized"], "lab_graphite", {"km": 0.26, "vmax": 0.86, "inhib": "competitive"}),
            ("drug_efflux_pgp", "Efflux-Pump Substrate Saturation Kinetics", ["efflux", "transporter"], "terracotta", {"km": 0.23, "vmax": 0.87, "inhib": "noncompetitive"}),
            ("directed_evol_k", "Directed-Evolution Improved-kcat Kinetics", ["directed-evolution", "kcat"], "dusty_plum", {"km": 0.15, "vmax": 0.93, "inhib": "noncompetitive"}),
            ("ribosome_elong", "Ribosome Translation-Rate Substrate Curve", ["ribosome", "translation"], "muted_ochre", {"km": 0.19, "vmax": 0.89, "inhib": "allosteric"}),
            ("holling_type2", "Ecological Holling Type-II Functional Response", ["ecology", "predation"], "slate_blue", {"km": 0.27, "vmax": 0.86, "inhib": "allosteric"}),
        ],
    ),
    (
        "lineweaver_burk_double_reciprocal", "lineweaver_burk", "labware-assays",
        ["lineweaver-burk", "double-reciprocal", "enzyme-inhibition", "kinetics"],
        ["SBO:0000028", "EDAM:data_2884"],
        [
            ("competitive_yint", "Competitive Inhibition Shared-Y-Intercept Plot", ["competitive", "y-intercept"], "slate_blue", {"mode": "competitive"}),
            ("noncomp_xint", "Non-Competitive Inhibition Shared-X-Intercept", ["noncompetitive", "x-intercept"], "terracotta", {"mode": "noncompetitive"}),
            ("uncomp_parallel", "Uncompetitive Inhibition Parallel-Lines Plot", ["uncompetitive", "parallel"], "sage_teal", {"mode": "uncompetitive"}),
            ("mixed_q2_inter", "Mixed Inhibition Second-Quadrant Intersection", ["mixed-inhibition", "kinetics"], "dusty_plum", {"mode": "mixed"}),
            ("kinase_atp_comp", "ATP-Competitive Kinase Inhibitor Reciprocal", ["kinase", "competitive"], "slate_blue", {"mode": "competitive"}),
            ("allosteric_nonc", "Allosteric Non-Competitive Reciprocal Plot", ["allosteric", "noncompetitive"], "terracotta", {"mode": "noncompetitive"}),
            ("es_complex_uncomp", "ES-Complex Uncompetitive Inhibitor Diagnostic", ["es-complex", "uncompetitive"], "sage_teal", {"mode": "uncompetitive"}),
            ("mixed_ki_kprime", "Mixed-Mode Ki vs Ki-Prime Diagnostic Plot", ["mixed-mode", "ki"], "dusty_plum", {"mode": "mixed"}),
            ("protease_comp_lb", "Active-Site Protease Inhibitor Lineweaver-Burk", ["protease", "active-site"], "muted_ochre", {"mode": "competitive"}),
            ("cyp_mechanism_lb", "CYP450 Reversible Inhibition Reciprocal Plot", ["cyp450", "dmpk"], "slate_blue", {"mode": "noncompetitive"}),
            ("ping_pong_parallel", "Ping-Pong Bi-Bi Parallel Lineweaver-Burk Plot", ["ping-pong", "bi-bi"], "sage_teal", {"mode": "uncompetitive"}),
            ("sequential_bisub", "Sequential Bi-Substrate Intersecting Reciprocal", ["bi-substrate", "sequential"], "dusty_plum", {"mode": "mixed"}),
            ("statin_hmgcr_lb", "Competitive Transition-State Analog Reciprocal", ["transition-state", "competitive"], "terracotta", {"mode": "competitive"}),
            ("heavy_metal_nonc", "Non-Competitive Metal-Ion Inhibition Plot", ["toxicology", "noncompetitive"], "lab_graphite", {"mode": "noncompetitive"}),
            ("lithium_uncomp", "Uncompetitive Phosphatase Inhibition Reciprocal", ["phosphatase", "uncompetitive"], "muted_ochre", {"mode": "uncompetitive"}),
            ("multi_conc_comp", "Multi-Dose Competitive Ki Determination Plot", ["dose-series", "ki"], "slate_blue", {"mode": "competitive"}),
            ("multi_conc_mixed", "Multi-Dose Mixed-Inhibition Reciprocal Series", ["dose-series", "mixed"], "dusty_plum", {"mode": "mixed"}),
            ("transporter_comp", "Membrane Transporter Competitive Block Plot", ["transporter", "competitive"], "sage_teal", {"mode": "competitive"}),
            ("b_lactamase_lb", "Beta-Lactamase Inhibitor Mechanism Reciprocal", ["amr", "beta-lactamase"], "terracotta", {"mode": "noncompetitive"}),
            ("polymerase_nrti", "Nucleoside Analog Competitive Reciprocal Plot", ["polymerase", "antiviral"], "slate_blue", {"mode": "competitive"}),
            ("dehydrogenase_lb", "Dehydrogenase Cofactor-Competition Reciprocal", ["dehydrogenase", "cofactor"], "muted_ochre", {"mode": "mixed"}),
            ("esterase_uncomp", "Esterase Uncompetitive Substrate-Lock Plot", ["esterase", "uncompetitive"], "sage_teal", {"mode": "uncompetitive"}),
            ("pesticide_ache_lb", "Acetylcholinesterase Inhibition Diagnostic Plot", ["neurotoxicology", "ache"], "terracotta", {"mode": "noncompetitive"}),
            ("ph_shift_lb", "pH-Modulated Apparent Km/Vmax Reciprocal Plot", ["ph-dependence", "kinetics"], "lab_graphite", {"mode": "mixed"}),
            ("temp_arrhenius_lb", "Temperature-Series Enzyme Reciprocal Plot", ["thermodynamics", "kinetics"], "dusty_plum", {"mode": "noncompetitive"}),
        ],
    ),
    (
        "phase_plane_vector_field", "phase_plane", "signaling-arrows",
        ["phase-plane", "vector-field", "nullclines", "dynamical-systems"],
        ["SBO:0000064", "EDAM:data_2884"],
        [
            ("damped_spiral", "Damped Stable Spiral Attractor Phase Plane", ["spiral-attractor", "stability"], "slate_blue", {"system": "spiral"}),
            ("saddle_separatrix", "Hyperbolic Saddle Point & Separatrix Plane", ["saddle-point", "separatrix"], "terracotta", {"system": "saddle"}),
            ("limit_cycle_osc", "Self-Sustained Limit-Cycle Oscillator Plane", ["limit-cycle", "oscillator"], "sage_teal", {"system": "limit_cycle"}),
            ("toggle_switch_nc", "Genetic Toggle-Switch Mutual-Repression Plane", ["toggle-switch", "bistability"], "dusty_plum", {"system": "toggle"}),
            ("lotka_volterra", "Predator-Prey Lotka-Volterra Phase Portrait", ["predator-prey", "ecology"], "muted_ochre", {"system": "limit_cycle"}),
            ("fitzhugh_nagumo", "FitzHugh-Nagumo Excitable Neuron Phase Plane", ["excitable", "neuroscience"], "slate_blue", {"system": "limit_cycle"}),
            ("sir_epidemic_pp", "Epidemic SIR Compartmental Phase Portrait", ["epidemiology", "sir-model"], "terracotta", {"system": "spiral"}),
            ("cell_cycle_cdk", "CDK-APC Cell-Cycle Oscillator Phase Plane", ["cell-cycle", "oscillation"], "sage_teal", {"system": "limit_cycle"}),
            ("circadian_clock", "Circadian Transcriptional Loop Phase Plane", ["circadian", "clock"], "dusty_plum", {"system": "limit_cycle"}),
            ("stem_fate_toggle", "Lineage-Commitment Bistable Nullcline Plane", ["cell-fate", "differentiation"], "muted_ochre", {"system": "toggle"}),
            ("glycolytic_osc", "Glycolytic Metabolic Oscillator Phase Plane", ["glycolysis", "metabolism"], "sage_teal", {"system": "limit_cycle"}),
            ("damped_pendulum", "Damped Nonlinear Oscillator Attractor Plane", ["mechanics", "damping"], "lab_graphite", {"system": "spiral"}),
            ("chemostat_comp", "Microbial Chemostat Competition Phase Plane", ["chemostat", "competition"], "slate_blue", {"system": "saddle"}),
            ("tumor_immune_pp", "Tumor-Immune Interaction Saddle Phase Plane", ["tumor-immune", "oncology"], "terracotta", {"system": "saddle"}),
            ("calcium_burst_pp", "Intracellular Calcium Oscillation Phase Plane", ["calcium-signaling", "oscillator"], "dusty_plum", {"system": "limit_cycle"}),
            ("mapk_bistable_pp", "MAPK Cascade Bistable Nullcline Phase Plane", ["mapk", "signaling"], "muted_ochre", {"system": "toggle"}),
            ("nfkb_damped_pp", "NF-kB Damped Feedback Oscillation Phase Plane", ["nfkb", "inflammation"], "slate_blue", {"system": "spiral"}),
            ("p53_mdm2_pulse", "p53-MDM2 DNA-Damage Pulse Phase Portrait", ["p53", "dna-damage"], "terracotta", {"system": "limit_cycle"}),
            ("repressilator_proj", "Synthetic Repressilator 2D Phase Projection", ["synthetic-biology", "repressilator"], "sage_teal", {"system": "limit_cycle"}),
            ("quorum_toggle_pp", "Quorum-Sensing Autoinducer Switch Phase Plane", ["quorum-sensing", "microbiology"], "dusty_plum", {"system": "toggle"}),
            ("gradient_descent", "Loss-Landscape Saddle Vector-Field Portrait", ["optimization", "saddle"], "lab_graphite", {"system": "saddle"}),
            ("homeostasis_sink", "Physiological Homeostasis Stable Sink Plane", ["homeostasis", "feedback"], "slate_blue", {"system": "spiral"}),
            ("insulin_glucose_pp", "Glucose-Insulin Feedback Spiral Phase Plane", ["endocrinology", "glucose"], "muted_ochre", {"system": "spiral"}),
            ("lac_operon_pp", "Lac-Operon All-or-None Bistable Phase Plane", ["lac-operon", "gene-regulation"], "sage_teal", {"system": "toggle"}),
            ("van_der_pol_osc", "Relaxation Van der Pol Oscillator Phase Plane", ["relaxation-oscillator", "nonlinear"], "terracotta", {"system": "limit_cycle"}),
        ],
    ),
    (
        "bifurcation_stability_diagram", "bifurcation", "signaling-arrows",
        ["bifurcation-diagram", "catastrophe", "hysteresis", "tipping-point"],
        ["SBO:0000064", "EDAM:data_2884"],
        [
            ("s_curve_hysteresis", "S-Shaped Bistable Hysteresis Fold Diagram", ["hysteresis", "bistability"], "slate_blue", {"type": "hysteresis"}),
            ("pitchfork_symm", "Supercritical Pitchfork Symmetry-Breaking Plot", ["pitchfork", "symmetry-breaking"], "sage_teal", {"type": "pitchfork"}),
            ("hopf_osc_onset", "Supercritical Hopf Oscillation-Onset Diagram", ["hopf", "oscillation"], "terracotta", {"type": "hopf"}),
            ("saddle_node_tip", "Saddle-Node Critical Tipping-Point Diagram", ["saddle-node", "tipping-point"], "dusty_plum", {"type": "saddle_node"}),
            ("cell_fate_pitch", "Waddington Cell-Fate Pitchfork Bifurcation", ["cell-fate", "waddington"], "sage_teal", {"type": "pitchfork"}),
            ("emt_hysteresis", "Epithelial-Mesenchymal Hysteresis Switch Plot", ["emt", "oncology"], "terracotta", {"type": "hysteresis"}),
            ("ecosystem_collapse", "Ecological Regime-Shift Catastrophe Fold Plot", ["ecology", "regime-shift"], "muted_ochre", {"type": "hysteresis"}),
            ("climate_tipping", "Climate Albedo Saddle-Node Tipping Diagram", ["climate", "tipping-point"], "slate_blue", {"type": "saddle_node"}),
            ("neuron_spiking_hp", "Neural Tonic-Spiking Hopf Bifurcation Plot", ["neuroscience", "spiking"], "dusty_plum", {"type": "hopf"}),
            ("lac_hysteresis", "Bacterial Operon Induction Hysteresis Curve", ["operon", "memory"], "sage_teal", {"type": "hysteresis"}),
            ("apoptosis_switch", "Irreversible Apoptosis Commitment Fold Plot", ["apoptosis", "bistable"], "terracotta", {"type": "hysteresis"}),
            ("mitotic_cdk_hyst", "Mitotic Entry CDK1 Hysteresis Bifurcation", ["mitosis", "cell-cycle"], "slate_blue", {"type": "hysteresis"}),
            ("epidemic_r0_bif", "Epidemic R0 Transcritical-Threshold Diagram", ["epidemiology", "r0"], "muted_ochre", {"type": "pitchfork"}),
            ("cardiac_alternans", "Cardiac Action-Potential Alternans Bifurcation", ["cardiology", "arrhythmia"], "terracotta", {"type": "hopf"}),
            ("phase_sep_llps", "Biomolecular Condensate Phase-Separation Fork", ["llps", "condensates"], "dusty_plum", {"type": "pitchfork"}),
            ("synbio_toggle_hyst", "Synthetic Gene-Circuit Hysteresis Diagram", ["synthetic-biology", "memory"], "sage_teal", {"type": "hysteresis"}),
            ("circadian_hopf", "Circadian Core-Clock Hopf Bifurcation Plot", ["circadian", "oscillator"], "slate_blue", {"type": "hopf"}),
            ("antibiotic_persis", "Bacterial Persistence Bistable Switch Diagram", ["persistence", "microbiology"], "muted_ochre", {"type": "hysteresis"}),
            ("microbiome_dysb", "Gut Microbiome Dysbiosis Tipping-Point Curve", ["microbiome", "dysbiosis"], "terracotta", {"type": "saddle_node"}),
            ("turing_pattern_bf", "Morphogen Pattern-Formation Pitchfork Diagram", ["morphogen", "development"], "dusty_plum", {"type": "pitchfork"}),
            ("laser_threshold", "Coherent Threshold Stability Bifurcation Plot", ["physics", "threshold"], "lab_graphite", {"type": "pitchfork"}),
            ("bioreactor_wash", "Bioreactor Dilution Washout Saddle-Node Plot", ["bioprocess", "washout"], "sage_teal", {"type": "saddle_node"}),
            ("enzyme_osc_hopf", "Allosteric Enzyme Feedback Hopf Envelope", ["biochemistry", "oscillation"], "muted_ochre", {"type": "hopf"}),
            ("immune_tolerance", "Immune Activation vs Tolerance Hysteresis", ["immunology", "tolerance"], "slate_blue", {"type": "hysteresis"}),
            ("critical_slowing", "Early-Warning Critical-Slowing Fold Diagram", ["early-warning", "resilience"], "lab_graphite", {"type": "saddle_node"}),
        ],
    ),
    (
        "dag_causal_inference", "causal_dag", "signaling-arrows",
        ["causal-dag", "causal-inference", "confounding", "mendelian-randomization"],
        ["STATO:0000465", "EDAM:data_2600"],
        [
            ("confounder_backdr", "Classic Confounding & Backdoor Adjustment DAG", ["confounder", "backdoor"], "slate_blue", {"motif": "confounder"}),
            ("mediation_direct", "Direct & Indirect Mediation Pathway Causal DAG", ["mediation", "indirect-effect"], "sage_teal", {"motif": "mediator"}),
            ("collider_bias_dag", "Conditioned Collider Selection-Bias Causal DAG", ["collider-bias", "selection-bias"], "terracotta", {"motif": "collider"}),
            ("mendelian_rand_iv", "Mendelian Randomization Instrumental-Var DAG", ["mendelian-randomization", "instrument"], "dusty_plum", {"motif": "iv_mr"}),
            ("rct_random_iv", "Randomized Trial Intent-to-Treat IV Causal DAG", ["rct", "compliance"], "slate_blue", {"motif": "iv_mr"}),
            ("unmeasured_conf", "Unmeasured Confounding Bidirected-Arc DAG", ["unmeasured-confounding", "sensitivity"], "terracotta", {"motif": "confounder"}),
            ("biomarker_mediat", "Biomarker Surrogate-Endpoint Mediation DAG", ["surrogate-endpoint", "mediation"], "sage_teal", {"motif": "mediator"}),
            ("hospital_collider", "Berkson Hospital-Admission Collider Bias DAG", ["berkson-bias", "epidemiology"], "muted_ochre", {"motif": "collider"}),
            ("eqtl_coloc_dag", "Variant-Expression-Trait Causal Mediation DAG", ["eqtl", "colocalization"], "dusty_plum", {"motif": "mediator"}),
            ("pleiotropy_mr_dag", "Horizontal Pleiotropy Violation MR Causal DAG", ["pleiotropy", "gwas"], "terracotta", {"motif": "iv_mr"}),
            ("time_varying_conf", "Time-Varying Treatment-Confounder Causal DAG", ["longitudinal", "g-methods"], "slate_blue", {"motif": "confounder"}),
            ("frontdoor_med_dag", "Front-Door Criterion Causal Identification DAG", ["front-door", "identification"], "sage_teal", {"motif": "mediator"}),
            ("index_event_coll", "Index-Event Survival Selection Collider DAG", ["index-event", "survival"], "terracotta", {"motif": "collider"}),
            ("propensity_adj", "Propensity-Score Covariate Adjustment DAG", ["propensity-score", "observational"], "slate_blue", {"motif": "confounder"}),
            ("negative_ctrl_dag", "Negative-Control Exposure Calibration DAG", ["negative-control", "bias"], "lab_graphite", {"motif": "confounder"}),
            ("drug_target_mr", "Cis-pQTL Drug-Target Mendelian Randomization", ["drug-target", "pqtl"], "dusty_plum", {"motif": "iv_mr"}),
            ("microbiome_med", "Diet-Microbiome-Host Metabolite Mediation DAG", ["microbiome", "mediation"], "sage_teal", {"motif": "mediator"}),
            ("missing_mar_dag", "Missingness-Mechanism Selection Causal DAG", ["missing-data", "selection"], "lab_graphite", {"motif": "collider"}),
            ("env_health_conf", "Environmental Exposure Confounding DAG", ["environmental-health", "confounding"], "muted_ochre", {"motif": "confounder"}),
            ("crispr_pert_dag", "Genetic Perturbation Causal Regulatory DAG", ["crispr", "regulatory"], "dusty_plum", {"motif": "iv_mr"}),
            ("spillover_interf", "Interference & Indirect-Effect Mediation DAG", ["vaccine", "spillover"], "sage_teal", {"motif": "mediator"}),
            ("m_bias_collider", "Pre-Treatment M-Bias Collider Structure DAG", ["m-bias", "collider"], "terracotta", {"motif": "collider"}),
            ("immortal_time_dag", "Immortal-Time Bias Conditioning Causal DAG", ["immortal-time", "pharmacoepi"], "muted_ochre", {"motif": "collider"}),
            ("multiomic_causal", "Epigenome-to-Transcriptome Causal Relay DAG", ["multi-omics", "epigenetics"], "slate_blue", {"motif": "mediator"}),
            ("policy_iv_dag", "Natural-Experiment Policy Instrument DAG", ["natural-experiment", "policy"], "lab_graphite", {"motif": "iv_mr"}),
        ],
    ),
    (
        "ppi_hub_module_network", "ppi_network", "signaling-arrows",
        ["ppi-network", "force-directed", "hub-nodes", "modules"],
        ["EDAM:data_2600", "MI:0915"],
        [
            ("ppi_three_modules", "Three-Module Force-Directed PPI Hub Network", ["three-module", "interactome"], "slate_blue", {"modules": 3, "mode": "m3"}),
            ("ppi_two_complexes", "Bipartite Dual-Complex PPI Bridge Network", ["protein-complex", "bridge"], "sage_teal", {"modules": 2, "mode": "m2"}),
            ("wgcna_coexpr_mod", "Gene Co-Expression WGCNA Module Hub Network", ["co-expression", "wgcna"], "dusty_plum", {"modules": 3, "mode": "wgc"}),
            ("tf_regulon_hubs", "Master Transcription-Factor Regulon Network", ["regulon", "transcription-factor"], "terracotta", {"modules": 3, "mode": "reg"}),
            ("kinase_substrate", "Kinase-Substrate Phospho-Signaling Network", ["kinase", "signaling"], "muted_ochre", {"modules": 2, "mode": "kin"}),
            ("host_virus_ppi", "Host-Pathogen Viral Target Hub PPI Network", ["virology", "host-pathogen"], "terracotta", {"modules": 2, "mode": "vir"}),
            ("cancer_driver_net", "Oncogenic Driver Co-Mutation Module Network", ["oncology", "drivers"], "slate_blue", {"modules": 3, "mode": "onc"}),
            ("immune_signaling", "Innate-Adaptive Immune Crosstalk Hub Network", ["immunology", "crosstalk"], "sage_teal", {"modules": 3, "mode": "imm"}),
            ("synaptic_scaffold", "Post-Synaptic Density Protein Hub Network", ["neuroscience", "synapse"], "dusty_plum", {"modules": 2, "mode": "syn"}),
            ("drug_target_mod", "Polypharmacology Drug-Target Module Network", ["pharmacology", "targets"], "muted_ochre", {"modules": 3, "mode": "drg"}),
            ("microbiome_coocc", "Microbial Ecological Co-Occurrence Network", ["microbiome", "guilds"], "sage_teal", {"modules": 3, "mode": "mic"}),
            ("metabolite_corr", "Metabolite Partial-Correlation Module Network", ["metabolomics", "correlation"], "slate_blue", {"modules": 3, "mode": "met"}),
            ("disease_diseasome", "Human Disease-Gene Shared Module Network", ["diseasome", "systems-medicine"], "terracotta", {"modules": 3, "mode": "dis"}),
            ("chromatin_hub_net", "3D Enhancer-Promoter Contact Hub Network", ["chromatin", "enhancers"], "dusty_plum", {"modules": 2, "mode": "chr"}),
            ("crispr_epistasis", "Synthetic-Lethal Genetic Interaction Network", ["synthetic-lethality", "crispr"], "terracotta", {"modules": 2, "mode": "synl"}),
            ("spatial_cell_graph", "Spatial Tissue Cell-Adjacency Module Graph", ["spatial", "cell-graph"], "sage_teal", {"modules": 3, "mode": "spat"}),
            ("proteasome_complex", "Macromolecular Subunit Assembly PPI Network", ["macromolecule", "assembly"], "lab_graphite", {"modules": 2, "mode": "asm"}),
            ("rna_binding_net", "RBP-Target Post-Transcriptional Hub Network", ["rna-binding", "rbp"], "muted_ochre", {"modules": 3, "mode": "rbp"}),
            ("epigenetic_writer", "Chromatin-Modifier Complex Module Network", ["epigenetics", "complexes"], "dusty_plum", {"modules": 2, "mode": "epi"}),
            ("citation_knowledge", "Biomedical Knowledge-Graph Entity Modules", ["knowledge-graph", "literature"], "lab_graphite", {"modules": 3, "mode": "kg"}),
            ("cell_comm_hub", "Paracrine Cell-Type Communication Hub Graph", ["cell-communication", "paracrine"], "slate_blue", {"modules": 3, "mode": "comm"}),
            ("gwas_gene_net", "GWAS Prioritized Risk-Gene Module Network", ["gwas", "prioritization"], "muted_ochre", {"modules": 3, "mode": "gwas"}),
            ("aging_hallmark_net", "Aging Biomarker Co-Regulation Hub Network", ["aging", "co-regulation"], "sage_teal", {"modules": 2, "mode": "age"}),
            ("amr_plasmid_net", "Plasmid Mobility & Resistance Gene Network", ["amr", "plasmids"], "terracotta", {"modules": 2, "mode": "amr"}),
            ("multiomic_snf_net", "Similarity-Network-Fusion Patient Modules", ["patient-stratification", "snf"], "slate_blue", {"modules": 3, "mode": "snf"}),
        ],
    ),
    (
        "pathway_flux_stoichiometry", "pathway_flux", "signaling-arrows",
        ["metabolic-flux", "stoichiometry", "fba", "pathway-branch"],
        ["SBO:0000613", "EDAM:data_2600"],
        [
            ("glycolysis_ppp_sp", "Glycolysis vs Pentose-Phosphate Flux Split", ["glycolysis", "ppp"], "slate_blue", {"split": 0.68, "feedback": True}),
            ("tca_anaplerosis", "TCA Cycle & Anaplerotic Branch Flux Graph", ["tca-cycle", "anaplerosis"], "sage_teal", {"split": 0.56, "feedback": True}),
            ("warburg_lactate", "Warburg Aerobic-Glycolysis Overflow Flux", ["warburg", "oncology"], "terracotta", {"split": 0.78, "feedback": False}),
            ("fba_optimal_route", "Flux-Balance Analysis Optimal Yield Pathway", ["fba", "optimization"], "muted_ochre", {"split": 0.72, "feedback": False}),
            ("c13_mfa_tracing", "13C-Isotope Metabolic Flux-Tracing Split", ["13c-mfa", "isotopomers"], "dusty_plum", {"split": 0.62, "feedback": True}),
            ("amino_acid_branch", "Branched Amino-Acid Biosynthesis Feedback", ["amino-acids", "allostery"], "slate_blue", {"split": 0.48, "feedback": True}),
            ("lipid_acetyl_coa", "Acetyl-CoA Lipogenesis vs Ketogenesis Split", ["lipid-metabolism", "acetyl-coa"], "muted_ochre", {"split": 0.60, "feedback": True}),
            ("nucleotide_de_novo", "Purine-Pyrimidine Feedback Flux Stoichiometry", ["nucleotides", "feedback"], "dusty_plum", {"split": 0.54, "feedback": True}),
            ("fermentation_split", "Microbial Ethanol vs Biomass Flux Partition", ["fermentation", "bioprocess"], "sage_teal", {"split": 0.70, "feedback": False}),
            ("cofactor_nadh_bal", "Redox Cofactor NADH/NADPH Coupled Flux Split", ["redox", "cofactors"], "terracotta", {"split": 0.58, "feedback": True}),
            ("knockout_reroute", "Gene-Knockout Metabolic Flux Rerouting Graph", ["metabolic-engineering", "rerouting"], "slate_blue", {"split": 0.30, "feedback": False}),
            ("photosyn_calvin", "Calvin-Benson vs Photorespiration Flux Split", ["photosynthesis", "rubisco"], "sage_teal", {"split": 0.74, "feedback": True}),
            ("nitrogen_assim", "Nitrogen Assimilation GS-GOGAT Flux Branch", ["nitrogen", "assimilation"], "muted_ochre", {"split": 0.64, "feedback": True}),
            ("one_carbon_folate", "One-Carbon Folate-Methionine Cycle Flux", ["one-carbon", "methylation"], "dusty_plum", {"split": 0.52, "feedback": True}),
            ("drug_metabolism_ph", "Phase-I/II Hepatic Drug Biotransformation Flux", ["dmpk", "biotransformation"], "terracotta", {"split": 0.66, "feedback": False}),
            ("signaling_amp_flx", "Kinase Signal Amplification Stoichiometry", ["signaling", "amplification"], "slate_blue", {"split": 0.60, "feedback": True}),
            ("mitochondria_etc", "Electron-Transport Chain Proton-Flux Coupling", ["bioenergetics", "etc"], "sage_teal", {"split": 0.72, "feedback": False}),
            ("autophagy_proteas", "Protein Turnover Autophagy-Proteasome Split", ["proteostasis", "turnover"], "dusty_plum", {"split": 0.44, "feedback": True}),
            ("biorefinery_c5_c6", "Lignocellulosic Sugar Co-Utilization Flux", ["biorefinery", "green-biotech"], "muted_ochre", {"split": 0.66, "feedback": False}),
            ("secondary_pks_flx", "Precursor Malonyl-CoA Polyketide Flux Pull", ["natural-products", "pks"], "terracotta", {"split": 0.38, "feedback": True}),
            ("urea_ornithine", "Urea-Cycle Ammonia Detoxification Flux Graph", ["hepatology", "urea-cycle"], "slate_blue", {"split": 0.62, "feedback": True}),
            ("heme_porphyrin", "Heme Biosynthesis Feedback-Regulated Flux", ["hematology", "heme"], "terracotta", {"split": 0.58, "feedback": True}),
            ("steroidogenesis", "Cholesterol Steroidogenic Branch Flux Graph", ["endocrinology", "steroids"], "muted_ochre", {"split": 0.50, "feedback": True}),
            ("carbon_capture_c1", "Engineered C1-Fixation Pathway Flux Graph", ["c1-fixation", "synthetic-biology"], "sage_teal", {"split": 0.76, "feedback": False}),
            ("compartment_exch", "Cytosol-Mitochondria Shuttle Stoichiometry", ["compartmentation", "shuttle"], "lab_graphite", {"split": 0.55, "feedback": True}),
        ],
    ),
    (
        "spatial_moran_variogram", "spatial_autocorr", "signaling-arrows",
        ["spatial-autocorrelation", "morans-i", "variogram", "geostatistics"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("spherical_variog", "Empirical & Fitted Spherical Semivariogram", ["semivariogram", "kriging"], "slate_blue", {"mode": "variogram"}),
            ("moran_i_positive", "Positive Spatial-Autocorrelation Moran's I Plot", ["morans-i", "clustering"], "sage_teal", {"mode": "moran_scatter", "moran_i": 0.68}),
            ("spatial_svg_vario", "Spatially Variable Gene (SVG) Semivariogram", ["spatial-transcriptomics", "svg"], "dusty_plum", {"mode": "variogram"}),
            ("spatial_svg_moran", "Spatial Transcriptomics Moran's I Lag Plot", ["spatial-transcriptomics", "moran"], "terracotta", {"mode": "moran_scatter", "moran_i": 0.74}),
            ("moran_i_negative", "Checkerboard Negative Moran's I Dispersion Plot", ["dispersion", "negative-autocorr"], "muted_ochre", {"mode": "moran_scatter", "moran_i": 0.58, "negative": True}),
            ("tumor_niche_vario", "Tumor Microenvironment Correlation-Length Curve", ["tme", "range"], "terracotta", {"mode": "variogram"}),
            ("cortical_moran_i", "Cortical Layer Gene-Gradient Moran's I Plot", ["neuroscience", "cortex"], "slate_blue", {"mode": "moran_scatter", "moran_i": 0.80}),
            ("soil_nutrient_vg", "Soil Geostatistical Nutrient Semivariogram", ["geostatistics", "soil"], "muted_ochre", {"mode": "variogram"}),
            ("epidemic_moran", "Regional Disease Incidence Moran's I Scatter", ["spatial-epidemiology", "clusters"], "terracotta", {"mode": "moran_scatter", "moran_i": 0.64}),
            ("nugget_noise_vg", "High-Nugget Measurement-Noise Semivariogram", ["nugget-effect", "kriging"], "lab_graphite", {"mode": "variogram"}),
            ("anisotropic_vg", "Directional Anisotropic Tissue Semivariogram", ["anisotropy", "histology"], "dusty_plum", {"mode": "variogram"}),
            ("lisa_hh_ll_moran", "Local LISA High-High / Low-Low Moran Plot", ["lisa", "hotspots"], "slate_blue", {"mode": "moran_scatter", "moran_i": 0.72}),
            ("microbiome_eco_vg", "Biogeographic Distance-Decay Semivariogram", ["biogeography", "microbiome"], "sage_teal", {"mode": "variogram"}),
            ("remote_sensing_vg", "Satellite Canopy-Reflectance Semivariogram", ["remote-sensing", "ecology"], "sage_teal", {"mode": "variogram"}),
            ("immune_infil_mi", "Spatial Immune-Infiltration Moran's I Plot", ["immunology", "infiltration"], "terracotta", {"mode": "moran_scatter", "moran_i": 0.66}),
            ("air_quality_vg", "Air-Pollution Kriging Range Semivariogram", ["environmental-health", "kriging"], "muted_ochre", {"mode": "variogram"}),
            ("brain_fmri_moran", "fMRI Spatial-Smoothness Moran's I Diagnostic", ["fmri", "smoothness"], "dusty_plum", {"mode": "moran_scatter", "moran_i": 0.78}),
            ("chromatin_1d_vg", "Genomic 1D Methylation Autocorrelation Curve", ["epigenetics", "autocorrelation"], "slate_blue", {"mode": "variogram"}),
            ("spatial_prot_vg", "Multiplex Imaging Spatial Proteomics Variogram", ["spatial-proteomics", "imaging"], "dusty_plum", {"mode": "variogram"}),
            ("crop_yield_moran", "Precision Agriculture Yield Moran's I Plot", ["agronomy", "spatial"], "sage_teal", {"mode": "moran_scatter", "moran_i": 0.62}),
            ("marine_plankton_vg", "Oceanographic Plankton Patchiness Variogram", ["oceanography", "patchiness"], "slate_blue", {"mode": "variogram"}),
            ("residual_moran_qc", "Regression Spatial-Residual Moran's I Check", ["residuals", "diagnostics"], "lab_graphite", {"mode": "moran_scatter", "moran_i": 0.24}),
            ("cryo_em_corr_vg", "Micrograph Spatial Correlation-Length Curve", ["microscopy", "correlation-length"], "lab_graphite", {"mode": "variogram"}),
            ("ligand_range_vg", "Paracrine Cytokine Diffusion-Range Variogram", ["paracrine", "diffusion"], "terracotta", {"mode": "variogram"}),
            ("genetic_ibd_vg", "Isolation-by-Distance Genetic Semivariogram", ["population-genetics", "ibd"], "muted_ochre", {"mode": "variogram"}),
        ],
    ),
    (
        "confusion_matrix_grid", "confusion_matrix", "signaling-arrows",
        ["confusion-matrix", "classification", "recall", "precision"],
        ["STATO:0000416", "EDAM:data_2048"],
        [
            ("multiclass_3x3_cm", "Three-Class Diagnostic Confusion Matrix Grid", ["three-class", "diagnostics"], "slate_blue", {"classes": 3, "mode": "c3"}),
            ("multiclass_4x4_cm", "Four-Class Cell-Type Confusion Matrix Grid", ["four-class", "single-cell"], "sage_teal", {"classes": 4, "mode": "c4"}),
            ("cancer_subtype_cm", "Molecular Tumor Subtype Confusion Matrix", ["oncology", "subtypes"], "terracotta", {"classes": 4, "mode": "sub"}),
            ("pathology_grade_cm", "Histopathology Tumor-Grade Confusion Matrix", ["pathology", "grading"], "dusty_plum", {"classes": 4, "mode": "grd"}),
            ("sleep_stage_cm", "Polysomnography Sleep-Stage Confusion Matrix", ["sleep", "eeg"], "slate_blue", {"classes": 4, "mode": "slp"}),
            ("ecg_arrhythmia_cm", "ECG Cardiac Arrhythmia Confusion Matrix", ["cardiology", "ecg"], "terracotta", {"classes": 4, "mode": "ecg"}),
            ("variant_class_cm", "Variant Pathogenicity Tier Confusion Matrix", ["genomics", "acmg"], "muted_ochre", {"classes": 3, "mode": "var"}),
            ("protein_subloc_cm", "Subcellular Localization Confusion Matrix", ["proteomics", "localization"], "sage_teal", {"classes": 4, "mode": "loc"}),
            ("triage_acuity_cm", "Clinical Triage Acuity-Level Confusion Matrix", ["triage", "clinical-ai"], "terracotta", {"classes": 3, "mode": "tri"}),
            ("microbe_species_cm", "MALDI-TOF Microbial Species Confusion Matrix", ["microbiology", "diagnostics"], "sage_teal", {"classes": 4, "mode": "mic"}),
            ("imaging_mri_cm", "Brain MRI Lesion-Type Confusion Matrix Grid", ["neuroimaging", "mri"], "dusty_plum", {"classes": 4, "mode": "mri"}),
            ("cell_cycle_cls_cm", "Cell-Cycle Phase Classifier Confusion Matrix", ["cell-cycle", "scrna"], "muted_ochre", {"classes": 3, "mode": "cyc"}),
            ("drug_moa_cls_cm", "Drug Mechanism-of-Action Confusion Matrix", ["pharmacology", "moa"], "slate_blue", {"classes": 4, "mode": "moa"}),
            ("chromatin_state_cm", "Chromatin-State Segmentation Confusion Matrix", ["epigenetics", "segmentation"], "dusty_plum", {"classes": 4, "mode": "chr"}),
            ("behavior_etho_cm", "Animal Behavior Ethogram Confusion Matrix", ["neuroscience", "ethogram"], "muted_ochre", {"classes": 4, "mode": "eth"}),
            ("clinical_stage_cm", "Chronic Disease Stage Classifier Matrix", ["staging", "clinical"], "slate_blue", {"classes": 3, "mode": "stg"}),
            ("inter_rater_kappa", "Inter-Rater Cohen-Kappa Agreement Matrix", ["inter-rater", "kappa"], "lab_graphite", {"classes": 3, "mode": "kap"}),
            ("sec_struct_ss3_cm", "Protein Secondary-Structure Q3 Confusion Matrix", ["structural-bio", "secondary-structure"], "sage_teal", {"classes": 3, "mode": "ss3"}),
            ("tissue_origin_cm", "Primary Tumor Tissue-of-Origin Matrix Grid", ["oncology", "liquid-biopsy"], "terracotta", {"classes": 4, "mode": "too"}),
            ("toxicity_tier_cm", "Hepatotoxicity Severity Tier Confusion Matrix", ["toxicology", "dili"], "muted_ochre", {"classes": 3, "mode": "tox"}),
            ("spatial_domain_cm", "Spatial Tissue-Domain Annotation Matrix", ["spatial", "annotation"], "dusty_plum", {"classes": 4, "mode": "spa"}),
            ("cryo_em_class_cm", "Cryo-EM Particle Conformation Confusion Matrix", ["cryo-em", "classification"], "lab_graphite", {"classes": 3, "mode": "cry"}),
            ("promoter_enh_cm", "Regulatory Element Class Confusion Matrix", ["genomics", "regulatory"], "slate_blue", {"classes": 3, "mode": "reg"}),
            ("cross_cohort_cm", "External-Cohort Generalization Matrix Grid", ["external-validation", "ml"], "sage_teal", {"classes": 4, "mode": "ext"}),
            ("error_mode_audit", "Class-Imbalance Misclassification Matrix Grid", ["error-analysis", "imbalanced"], "terracotta", {"classes": 3, "mode": "err"}),
        ],
    ),
    (
        "calibration_reliability_curve", "calibration_curve", "signaling-arrows",
        ["calibration-curve", "reliability-diagram", "ece", "brier-score"],
        ["STATO:0000416", "EDAM:data_2048"],
        [
            ("overconfident_nn", "Overconfident Neural-Network Reliability Curve", ["overconfidence", "deep-learning"], "terracotta", {"cal_type": "overconfident"}),
            ("underconfident_rf", "Underconfident Ensemble Reliability Diagram", ["underconfidence", "random-forest"], "slate_blue", {"cal_type": "underconfident"}),
            ("well_calibrated_lr", "Well-Calibrated Logistic Risk Reliability Curve", ["well-calibrated", "clinical-risk"], "sage_teal", {"cal_type": "well_calibrated"}),
            ("temp_scaled_post", "Post-Temperature-Scaling Reliability Curve", ["temperature-scaling", "recalibration"], "dusty_plum", {"cal_type": "recalibrated"}),
            ("isotonic_recal_crv", "Isotonic-Regression Recalibrated Curve", ["isotonic", "calibration"], "sage_teal", {"cal_type": "recalibrated"}),
            ("platt_scaling_crv", "Platt-Scaled Classifier Reliability Diagram", ["platt-scaling", "probabilities"], "slate_blue", {"cal_type": "recalibrated"}),
            ("cvd_risk_score_cal", "Cardiovascular 10-Year Risk Calibration Plot", ["cardiology", "risk-score"], "terracotta", {"cal_type": "well_calibrated"}),
            ("sepsis_prob_cal", "ICU Sepsis Probability Reliability Diagram", ["sepsis", "clinical-ai"], "terracotta", {"cal_type": "overconfident"}),
            ("survival_5yr_cal", "5-Year Oncology Survival Calibration Curve", ["survival", "prognosis"], "slate_blue", {"cal_type": "well_calibrated"}),
            ("prs_absolute_cal", "Polygenic Risk Score Absolute-Risk Calibration", ["prs", "genomics"], "dusty_plum", {"cal_type": "underconfident"}),
            ("variant_post_cal", "Variant Posterior Probability Calibration Plot", ["genomics", "bayesian"], "muted_ochre", {"cal_type": "well_calibrated"}),
            ("structure_plddt_cal", "Structure Confidence Score Calibration Curve", ["structural-bio", "confidence"], "sage_teal", {"cal_type": "well_calibrated"}),
            ("radiology_ai_cal", "Diagnostic Radiology AI Reliability Curve", ["radiology", "clinical-ai"], "terracotta", {"cal_type": "overconfident"}),
            ("external_drift_cal", "Domain-Shift External-Site Calibration Curve", ["domain-shift", "monitoring"], "muted_ochre", {"cal_type": "overconfident"}),
            ("subgroup_fair_cal", "Subgroup Fairness Probability Calibration Plot", ["fairness", "equity"], "dusty_plum", {"cal_type": "underconfident"}),
            ("brier_skill_diag", "Brier-Score Forecast Reliability Histogram", ["brier-score", "forecasting"], "slate_blue", {"cal_type": "well_calibrated"}),
            ("epidemic_forecast", "Infectious Outbreak Forecast Calibration Plot", ["epidemiology", "forecasting"], "sage_teal", {"cal_type": "underconfident"}),
            ("drug_tox_prob_cal", "Toxicity Risk Probability Reliability Curve", ["toxicology", "safety"], "terracotta", {"cal_type": "recalibrated"}),
            ("peptide_fdr_cal", "Proteomics Posterior Error Probability Calibration", ["proteomics", "pep"], "lab_graphite", {"cal_type": "well_calibrated"}),
            ("single_cell_prob", "Single-Cell Label-Transfer Calibration Curve", ["single-cell", "label-transfer"], "dusty_plum", {"cal_type": "overconfident"}),
            ("conformal_cov_cal", "Conformal Prediction Coverage Reliability Plot", ["conformal-prediction", "uncertainty"], "sage_teal", {"cal_type": "recalibrated"}),
            ("weather_ens_cal", "Ensemble Probabilistic Forecast Reliability", ["ensemble", "meteorology"], "slate_blue", {"cal_type": "well_calibrated"}),
            ("diagnostic_ppv_cal", "Diagnostic Assay Post-Test Calibration Curve", ["diagnostics", "ppv"], "muted_ochre", {"cal_type": "recalibrated"}),
            ("ece_gap_audit", "Expected Calibration Error (ECE) Gap Diagram", ["ece", "audit"], "terracotta", {"cal_type": "overconfident"}),
            ("bayesian_dl_cal", "Bayesian Deep-Ensemble Uncertainty Calibration", ["bayesian-dl", "uncertainty"], "lab_graphite", {"cal_type": "recalibrated"}),
        ],
    ),
    (
        "shap_beeswarm_summary", "shap_beeswarm", "signaling-arrows",
        ["shap-plot", "feature-attribution", "explainable-ai", "beeswarm"],
        ["EDAM:data_2048", "STATO:0000166"],
        [
            ("clinical_risk_shap", "Clinical Mortality Risk SHAP Beeswarm Plot", ["clinical-ai", "mortality"], "slate_blue", {"features": 6, "mode": "clin"}),
            ("biomarker_imp_shap", "Multi-Biomarker Diagnostic SHAP Summary Plot", ["biomarkers", "diagnostics"], "sage_teal", {"features": 5, "mode": "bio"}),
            ("genomic_seq_shap", "Regulatory Sequence Motif SHAP Attribution Plot", ["genomics", "motifs"], "dusty_plum", {"features": 6, "mode": "seq"}),
            ("drug_admet_shap", "ADMET Molecular-Descriptor SHAP Beeswarm Plot", ["admet", "cheminformatics"], "muted_ochre", {"features": 5, "mode": "adm"}),
            ("oncology_resp_shap", "Immunotherapy Response Predictor SHAP Summary", ["oncology", "immunotherapy"], "terracotta", {"features": 6, "mode": "ici"}),
            ("scrna_gene_shap", "Single-Cell Classifier Top-Gene SHAP Beeswarm", ["single-cell", "genes"], "slate_blue", {"features": 6, "mode": "scr"}),
            ("proteomics_shap", "Plasma Proteome Aging-Clock SHAP Summary Plot", ["proteomics", "aging-clock"], "sage_teal", {"features": 5, "mode": "age"}),
            ("metabolomics_shap", "Metabolic Syndrome Predictor SHAP Beeswarm", ["metabolomics", "risk"], "muted_ochre", {"features": 6, "mode": "met"}),
            ("microbiome_shap", "Microbiome Taxa Feature-Attribution SHAP Plot", ["microbiome", "taxa"], "sage_teal", {"features": 5, "mode": "mic"}),
            ("radiomics_shap", "Radiomics Texture Feature SHAP Beeswarm Plot", ["radiomics", "imaging"], "dusty_plum", {"features": 6, "mode": "rad"}),
            ("sepsis_ehr_shap", "EHR Vital-Sign Sepsis Predictor SHAP Summary", ["ehr", "sepsis"], "terracotta", {"features": 6, "mode": "sep"}),
            ("variant_eff_shap", "Missense Variant Feature-Impact SHAP Beeswarm", ["variant-effect", "protein"], "slate_blue", {"features": 5, "mode": "var"}),
            ("crispr_guide_shap", "CRISPR Guide-Activity Feature SHAP Summary", ["crispr", "guide-design"], "dusty_plum", {"features": 6, "mode": "gde"}),
            ("protein_stab_shap", "Protein Thermostability ddG Feature SHAP Plot", ["protein-engineering", "stability"], "muted_ochre", {"features": 5, "mode": "ddg"}),
            ("toxicity_qsar_shap", "QSAR Toxicity Structural-Alert SHAP Beeswarm", ["qsar", "toxicology"], "terracotta", {"features": 6, "mode": "tox"}),
            ("spatial_niche_shap", "Spatial Microenvironment Neighborhood SHAP", ["spatial", "niche"], "sage_teal", {"features": 5, "mode": "spa"}),
            ("survival_rsf_shap", "Survival Random-Forest Predictor SHAP Summary", ["survival", "random-forest"], "slate_blue", {"features": 6, "mode": "rsf"}),
            ("battery_soh_shap", "Electrochemical Degradation Feature SHAP Plot", ["materials", "degradation"], "lab_graphite", {"features": 5, "mode": "mat"}),
            ("bioprocess_titer", "Bioreactor Titer-Optimization SHAP Beeswarm", ["bioprocess", "titer"], "sage_teal", {"features": 6, "mode": "bio2"}),
            ("epigenetic_clock", "DNA Methylation Epigenetic-Clock SHAP Summary", ["methylation", "clock"], "dusty_plum", {"features": 5, "mode": "epi"}),
            ("cardiac_hf_shap", "Heart-Failure Readmission Feature SHAP Plot", ["cardiology", "readmission"], "terracotta", {"features": 6, "mode": "hf"}),
            ("crop_yield_shap", "Genomic Selection Trait Predictor SHAP Plot", ["agronomy", "genomic-selection"], "muted_ochre", {"features": 5, "mode": "crp"}),
            ("splicing_cis_shap", "Cis-Regulatory Splicing Feature SHAP Beeswarm", ["splicing", "cis-elements"], "slate_blue", {"features": 6, "mode": "spl"}),
            ("drug_synergy_shap", "Combination Drug-Synergy Predictor SHAP Plot", ["synergy", "pharmacology"], "dusty_plum", {"features": 5, "mode": "syn"}),
            ("model_audit_shap", "Fairness & Drift Feature-Importance SHAP Plot", ["model-audit", "interpretability"], "lab_graphite", {"features": 6, "mode": "aud"}),
        ],
    ),
    (
        "small_multiples_horizon_grid", "small_multiples", "signaling-arrows",
        ["small-multiples", "sparklines", "horizon-chart", "time-series"],
        ["STATO:0000166", "EDAM:data_2884"],
        [
            ("gene_panel_spark", "Six-Gene Expression Small-Multiples Sparklines", ["gene-panel", "transcriptomics"], "slate_blue", {"mode": "small_multiples"}),
            ("horizon_multi_ch", "Four-Channel Folded Horizon Time-Series Chart", ["horizon", "multichannel"], "sage_teal", {"mode": "horizon"}),
            ("icu_vitals_spark", "Patient Vital-Sign Small-Multiples Grid", ["icu", "telemetry"], "terracotta", {"mode": "small_multiples"}),
            ("eeg_band_horizon", "Cortical EEG Rhythm-Band Horizon Chart", ["eeg", "neuroscience"], "dusty_plum", {"mode": "horizon"}),
            ("plate_kinetic_grid", "Microplate Kinetic Growth-Curve Small-Multiples", ["microplate", "growth-curves"], "sage_teal", {"mode": "small_multiples"}),
            ("circadian_horizon", "Multi-Tissue Circadian Phase Horizon Strips", ["circadian", "rhythms"], "muted_ochre", {"mode": "horizon"}),
            ("cohort_biomark_sm", "Longitudinal Biomarker Cohort Small-Multiples", ["longitudinal", "biomarkers"], "slate_blue", {"mode": "small_multiples"}),
            ("genomic_cov_horiz", "Multi-Sample Genomic Coverage Horizon Tracks", ["genomics", "coverage"], "slate_blue", {"mode": "horizon"}),
            ("organoid_panel_sm", "Drug-Panel Organoid Growth Small-Multiples", ["organoids", "screening"], "dusty_plum", {"mode": "small_multiples"}),
            ("epidemic_reg_horz", "Regional Outbreak Wave Horizon Time-Series", ["epidemiology", "surveillance"], "terracotta", {"mode": "horizon"}),
            ("bioreactor_sens_sm", "Bioreactor Process-Sensor Small-Multiples Grid", ["bioprocess", "sensors"], "lab_graphite", {"mode": "small_multiples"}),
            ("metabolite_horz", "Metabolic Flux Deviation Horizon Chart", ["metabolomics", "deviation"], "muted_ochre", {"mode": "horizon"}),
            ("calcium_roi_spark", "Neuronal Calcium-Imaging ROI Sparkline Grid", ["calcium-imaging", "rois"], "sage_teal", {"mode": "small_multiples"}),
            ("climate_anom_horz", "Multi-Station Climate Anomaly Horizon Strips", ["climate", "anomalies"], "terracotta", {"mode": "horizon"}),
            ("pk_patient_sm", "Individual Pharmacokinetic Curve Small-Multiples", ["pharmacokinetics", "patients"], "slate_blue", {"mode": "small_multiples"}),
            ("chromatin_chip_hz", "Histone-Mark Enrichment Horizon Track Stack", ["chipseq", "tracks"], "dusty_plum", {"mode": "horizon"}),
            ("cell_lineage_sm", "Lineage-Specific Gene Trend Small-Multiples", ["single-cell", "lineages"], "muted_ochre", {"mode": "small_multiples"}),
            ("qc_instrument_hz", "Mass-Spec Instrument Drift Horizon Monitor", ["mass-spec", "qc-monitoring"], "lab_graphite", {"mode": "horizon"}),
            ("tumor_subclone_sm", "Clonal Frequency Trajectory Small-Multiples", ["clonal-evolution", "oncology"], "terracotta", {"mode": "small_multiples"}),
            ("microbiome_dyn_hz", "Longitudinal Microbiome Taxa Horizon Chart", ["microbiome", "dynamics"], "sage_teal", {"mode": "horizon"}),
            ("vaccine_ab_sm", "Multi-Antigen Antibody Kinetics Small-Multiples", ["vaccine", "serology"], "slate_blue", {"mode": "small_multiples"}),
            ("wearable_hrv_hz", "Circadian Heart-Rate Variability Horizon Chart", ["wearables", "cardiology"], "dusty_plum", {"mode": "horizon"}),
            ("enzyme_screen_sm", "Enzyme Variant Kinetic Trace Small-Multiples", ["enzyme-screen", "kinetics"], "muted_ochre", {"mode": "small_multiples"}),
            ("pipeline_loss_hz", "Multi-Task Optimization Metric Horizon Strips", ["deep-learning", "optimization"], "lab_graphite", {"mode": "horizon"}),
            ("eco_phenology_sm", "Multi-Species Ecological Phenology Sparklines", ["ecology", "phenology"], "sage_teal", {"mode": "small_multiples"}),
        ],
    ),
]

FULL_CATALOG = CATALOG_PART_A + CATALOG_PART_B


def build_specs() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    for arch_key, stem, category, base_tags, ontology, variants in FULL_CATALOG:
        assert arch_key in ARCHETYPE_RENDERERS, f"Unknown archetype: {arch_key}"
        assert len(variants) == 25, f"Archetype {arch_key} has {len(variants)} variants != 25"
        for v_idx, (suffix, title, extra_tags, palette, cfg) in enumerate(variants):
            iid = f"{PREFIX}{stem}_{suffix}"
            # Deduplicate tags preserving order
            tags = list(dict.fromkeys([*base_tags, *extra_tags]))
            specs.append({
                "id": iid,
                "title": title,
                "category": category,
                "palette": palette,
                "arch": arch_key,
                "v": v_idx,
                "cfg": dict(cfg),
                "tags": tags,
                "ontology": list(ontology),
            })
    return specs


# ---------------------------------------------------------------------------
# Strict Geometric, Bounds, Palette, Hash & Trademark Verification Engine
# ---------------------------------------------------------------------------

def _path_bbox(d: str) -> Tuple[float, float, float, float]:
    xs: List[float] = []
    ys: List[float] = []
    tokens = [m.group(0) for m in _PATH_TOKEN_RE.finditer(d)]
    i = 0
    cmd = ""
    cx = cy = 0.0
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L", "T"):
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd in ("m", "l", "t"):
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "H":
            cx = float(tokens[i]); xs.append(cx); i += 1
        elif cmd == "h":
            cx += float(tokens[i]); xs.append(cx); i += 1
        elif cmd == "V":
            cy = float(tokens[i]); ys.append(cy); i += 1
        elif cmd == "v":
            cy += float(tokens[i]); ys.append(cy); i += 1
        elif cmd in ("Q", "S"):
            x1, y1, x2, y2 = map(float, tokens[i:i + 4])
            xs.extend([x1, x2]); ys.extend([y1, y2])
            cx, cy = x2, y2
            i += 4
        elif cmd in ("q", "s"):
            x1, y1, x2, y2 = map(float, tokens[i:i + 4])
            xs.extend([cx + x1, cx + x2]); ys.extend([cy + y1, cy + y2])
            cx += x2; cy += y2
            i += 4
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i:i + 6])
            xs.extend([x1, x2, x3]); ys.extend([y1, y2, y3])
            cx, cy = x3, y3
            i += 6
        elif cmd == "c":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i:i + 6])
            xs.extend([cx + x1, cx + x2, cx + x3]); ys.extend([cy + y1, cy + y2, cy + y3])
            cx += x3; cy += y3
            i += 6
        elif cmd == "A":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            xs.extend([cx, x, mx - rx, mx + rx])
            ys.extend([cy, y, my - ry, my + ry])
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            mx, my = cx + 0.5 * dx, cy + 0.5 * dy
            xs.extend([cx, cx + dx, mx - rx, mx + rx])
            ys.extend([cy, cy + dy, my - ry, my + ry])
            cx += dx; cy += dy
            i += 7
        else:
            i += 1
    if not xs:
        return (64.0, 64.0, 64.0, 64.0)
    return (min(xs), min(ys), max(xs), max(ys))


def check_svg_geometry_and_palette(svg_text: str) -> Tuple[int, Tuple[float, float, float, float], List[str]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    bad_colors: List[str] = []
    for el in root.iter():
        tag = el.tag.split("}", 1)[-1].lower()
        for attr in ("fill", "stroke"):
            val = (el.attrib.get(attr) or "").strip()
            if val and val.lower() != "none":
                if val.upper() not in ALLOWED_PALETTE_HEXES:
                    bad_colors.append(f"{attr}={val}")
        if tag not in ("path", "rect", "circle", "ellipse", "line", "polygon", "polyline"):
            continue
        prims += 1
        sw = float(el.attrib.get("stroke-width", "0") or 0) * 0.5
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["rx"]), float(el.attrib["ry"])
            rm = max(rx, ry) if el.attrib.get("transform") else rx
            rym = max(rx, ry) if el.attrib.get("transform") else ry
            bx0, by0, bx1, by1 = cx - rm - sw, cy - rym - sw, cx + rm + sw, cy + rym + sw
        elif tag == "rect":
            x, y, w, h = float(el.attrib["x"]), float(el.attrib["y"]), float(el.attrib["width"]), float(el.attrib["height"])
            bx0, by0, bx1, by1 = x - sw, y - sw, x + w + sw, y + h + sw
        elif tag == "line":
            x1, y1, x2, y2 = float(el.attrib["x1"]), float(el.attrib["y1"]), float(el.attrib["x2"]), float(el.attrib["y2"])
            bx0, by0, bx1, by1 = min(x1, x2) - sw, min(y1, y2) - sw, max(x1, x2) + sw, max(y1, y2) + sw
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(el.attrib.get("points", ""))]
            xs, ys = nums[0::2], nums[1::2]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
        else:
            bx0, by0, bx1, by1 = _path_bbox(el.attrib.get("d", ""))
            bx0 -= sw; by0 -= sw; bx1 += sw; by1 += sw
        min_x = min(min_x, bx0); min_y = min(min_y, by0)
        max_x = max(max_x, bx1); max_y = max(max_y, by1)
    return prims, (min_x, min_y, max_x, max_y), bad_colors


def load_existing_corpus_ids() -> set[str]:
    existing: set[str] = set()
    bible_path = kit.EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
    if bible_path.exists():
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        for b in bible.get("batches", []):
            for ic in b.get("icons", []):
                existing.add(ic["id"])
    for shard_dir in (kit.EXPANSION_50K_DIR, EXPANSION_V3_DIR):
        if shard_dir.exists():
            for zf in sorted(shard_dir.glob("*.jsonl.zst")):
                if zf.resolve() == OUT_ZST.resolve():
                    continue
                raw = subprocess.run(["zstd", "-d", "-c", str(zf)], check=True, capture_output=True).stdout
                for line_b in raw.splitlines():
                    if not line_b:
                        continue
                    rec = json.loads(line_b)
                    existing.add(rec["id"])
    return existing


def generate_and_validate() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    specs = build_specs()
    assert len(specs) == TARGET_COUNT, f"Expected {TARGET_COUNT} specs, got {len(specs)}"
    used_archs = {s["arch"] for s in specs}
    assert len(used_archs) == len(ARCHETYPE_RENDERERS) and len(used_archs) >= 36, (
        f"Expected >= 36 archetypes (all 40 used), got {len(used_archs)}"
    )

    existing_ids = load_existing_corpus_ids()
    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}
    cat_counts: Counter[str] = Counter()
    pal_counts: Counter[str] = Counter()

    errors: List[str] = []
    records: List[Dict[str, Any]] = []
    min_prims, max_prims = 999, 0
    g_x0, g_y0, g_x1, g_y1 = 128.0, 128.0, 0.0, 0.0

    for s in specs:
        iid = s["id"]
        title = s["title"]
        cat = s["category"]
        pal_name = s["palette"]

        if not ID_PATTERN_RE.match(iid) or not VALID_ID_RE.match(iid):
            errors.append(f"invalid id format: {iid}")
        if iid in seen_ids:
            errors.append(f"duplicate shard id: {iid}")
        if iid in existing_ids:
            errors.append(f"collision with existing corpus id: {iid}")
        seen_ids.add(iid)

        if cat not in VALID_VISUAL_CATEGORIES:
            errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[pal_name] += 1

        tm = check_trademark(iid, title, "FigSmith Editorial")
        if tm:
            errors.append(f"{iid} ({title}): ingest_common trademark '{tm}'")
        tm_tags = check_trademark(iid, " ".join(s["tags"]), "FigSmith Editorial")
        if tm_tags:
            errors.append(f"{iid} ({title}): ingest_common tag trademark '{tm_tags}'")
        norm_hay = re.sub(r"[_\-/]+", " ", f"{iid} {title} {' '.join(s['tags'])}")
        m_dv = DATAVIZ_TRADEMARK_RE.search(norm_hay)
        if m_dv:
            errors.append(f"{iid} ({title}): dataviz trademark leak '{m_dv.group(0)}'")

        p = PALETTES[pal_name]
        p2 = PALETTES[SECONDARY_PAL[pal_name]]
        p3 = PALETTES[TERTIARY_PAL[pal_name]]
        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(p, p2, p3, s["v"], s["cfg"])
        svg_text = svg_doc(f"{iid} | {title} ({s['arch']})", els)

        l_errs = lint_svg_str(svg_text)
        if l_errs:
            errors.append(f"{iid}: lint_svg_str errors: {'; '.join(l_errs)}")

        prims, (x0, y0, x1, y1), bad_colors = check_svg_geometry_and_palette(svg_text)
        min_prims = min(min_prims, prims)
        max_prims = max(max_prims, prims)
        g_x0 = min(g_x0, x0); g_y0 = min(g_y0, y0)
        g_x1 = max(g_x1, x1); g_y1 = max(g_y1, y1)

        if not (8 <= prims <= 50):
            errors.append(f"{iid} ({s['arch']}): prim_count={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            errors.append(f"{iid} ({s['arch']}): bounds=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}) outside [14,14,114,114]")
        if bad_colors:
            errors.append(f"{iid}: non-palette colors {bad_colors[:4]}")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        colorless = HEX_COLOR_RE.sub("#HEX", geom_only)
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            errors.append(f"duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            errors.append(f"duplicate comment-stripped geometry: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless in seen_colorless:
            errors.append(f"duplicate colorless geometry: {iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        records.append({
            "id": iid,
            "title": title,
            "category": cat,
            "collection": DOMAIN_TITLE,
            "palette": pal_name,
            "license": "CC0-1.0",
            "tags": list(s["tags"]),
            "ontology": list(s["ontology"]),
            "svg": svg_text,
        })

    if errors:
        raise AssertionError(f"Validation failed with {len(errors)} errors:\n" + "\n".join(errors[:40]))

    assert len(records) == TARGET_COUNT
    assert len(seen_ids) == TARGET_COUNT
    assert len(seen_full) == TARGET_COUNT
    assert len(seen_geom) == TARGET_COUNT
    assert len(seen_colorless) == TARGET_COUNT

    metrics = {
        "shard_index": SHARD_INDEX,
        "prefix": PREFIX,
        "icons": len(records),
        "archetypes": len(used_archs),
        "existing_corpus_ids_checked": len(existing_ids),
        "id_collisions": 0,
        "lint_failures": 0,
        "trademark_leaks": 0,
        "unique_full_svg": len(seen_full),
        "unique_comment_stripped_svg": len(seen_geom),
        "unique_colorless_geometry": len(seen_colorless),
        "primitive_count_range": [min_prims, max_prims],
        "global_painted_bounds": [round(g_x0, 2), round(g_y0, 2), round(g_x1, 2), round(g_y1, 2)],
        "category_counts": dict(sorted(cat_counts.items())),
        "palette_counts": dict(sorted(pal_counts.items())),
    }
    return records, metrics


def write_v3_shard(records: List[Dict[str, Any]]) -> Tuple[int, int]:
    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records]
    raw_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_bytes,
        check=True,
    )
    assert proc.returncode == 0
    return len(raw_bytes), OUT_ZST.stat().st_size


def main() -> int:
    records, metrics = generate_and_validate()
    raw_bytes, zst_bytes = write_v3_shard(records)
    metrics["output_path"] = str(OUT_ZST)
    metrics["raw_mb"] = round(raw_bytes / (1024 * 1024), 3)
    metrics["zst_kb"] = round(zst_bytes / 1024.0, 1)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
