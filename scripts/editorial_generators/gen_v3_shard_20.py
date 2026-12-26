#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 20: Model Organisms, Developmental Atlases,
Comparative Anatomy & Preclinical Assays (1,000 icons).

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (prefix `fs_ed_an3_`) across 40 genuinely distinct, scientifically accurate
geometric archetype renderers (25 structurally distinct variants per archetype):
  - Group A (01-08): Rodent Models, Behavioral Phenotyping & Preclinical Delivery (200)
  - Group B (09-16): Non-Mammalian Model Organisms & Invertebrate Systems (200)
  - Group C (17-24): Regeneration, Non-Model, Large-Animal & Comparative Anatomy (200)
  - Group D (25-32): Neuroanatomy Atlases, Histology, Clearing & Preclinical Imaging (200)
  - Group E (33-40): Developmental Biology & Morphogenesis Mechanisms (200)

Quality gates asserted 100% pass before writing `shard_v3_20.jsonl.zst` via `zstd -11`:
  - Exact 1,000 icons, prefix `fs_ed_an3_`, zero ID collisions across corpus
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, pure-black strokes)
  - Strict primitive count 8..50 and painted bounds cleanly within [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry SHA-256 hashes
  - 0 trademark leaks (`ingest_common.check_trademark` + V3 brand denylist)

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_20.jsonl.zst
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
REPO_ROOT = GEN_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(GEN_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    PRIMITIVE_TAGS,
    TISSUE_HEXES,
    VALID_ID_RE,
    WHITE_LUMEN,
    circle,
    ellipse,
    fmt,
    line,
    lint_svg_str,
    local_name,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)

PREFIX = "fs_ed_an3_"
SHARD_INDEX = 20
TARGET_COUNT = 1000
DOMAIN_TITLE = "Model Organisms, Developmental Atlases, Comparative Anatomy & Preclinical Assays"
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_20.jsonl.zst"

PALETTE_ORDER: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)
TISSUE_LIGHT, TISSUE_DARK = TISSUE_HEXES
WHITE = WHITE_LUMEN

ALLOWED_HEXES = frozenset(
    [c.upper() for pal in PALETTES.values() for c in pal.values()]
    + [c.upper() for c in TISSUE_HEXES]
    + [WHITE_LUMEN.upper()]
)

ID_PATTERN_RE = re.compile(r"^fs_ed_an3_[a-z0-9_]+$")
HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
COLOR_ATTR_RE = re.compile(r'\s(?:fill|stroke)="[^"]*"', re.IGNORECASE)
_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvQqCcSsTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ROT_RE = re.compile(
    r"rotate\(\s*([+-]?\d*\.?\d+)(?:[\s,]+([+-]?\d*\.?\d+)[\s,]+([+-]?\d*\.?\d+))?\s*\)"
)

# Strictly block commercial hardware/reagent/software brand names in preclinical/anatomy domain
V3_TRADEMARK_RE = re.compile(
    r"(?:biorender|ivis|perkinelmer|revvity|alzet|matrigel|bruker|siemens|ge[\s_-]*healthcare|"
    r"philips|leica|zeiss|nikon|olympus|lavision|miltenyi|illumina|10x[\s_-]*genomics|"
    r"jackson[\s_-]*lab|charles[\s_-]*river|taconic|envigo|harlan|sable[\s_-]*systems|"
    r"columbus[\s_-]*instruments|tse[\s_-]*systems|plexon|neuropixels|inscopix|dorics?|"
    r"harvard[\s_-]*apparatus|stoelting|kopf|braintree|dsi[\s_-]*telemetry|clearity|"
    r"thermo[\s_-]*fisher|agilent|bio[\s_-]*rad|eppendorf|roche|novartis|pfizer|"
    r"\bcd[\s_-]*1\b|\bnsg\b|\balphafold\b|\bnanostring\b|\bfacs\b)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Reusable Geometry Helpers (authored cleanly inside [16.5, 111.5] safe frame)
# ---------------------------------------------------------------------------

def cl(v: float, lo: float = 16.5, hi: float = 111.5) -> float:
    return max(lo, min(hi, float(v)))


def sec_pal(pal_name: str, step: int = 1) -> Dict[str, str]:
    idx = PALETTE_ORDER.index(pal_name)
    return PALETTES[PALETTE_ORDER[(idx + step) % len(PALETTE_ORDER)]]


def poly_d(pts: Sequence[Tuple[float, float]], closed: bool = True) -> str:
    if not pts:
        return ""
    cmds = [f"M {fmt(cl(pts[0][0]))} {fmt(cl(pts[0][1]))}"]
    for x, y in pts[1:]:
        cmds.append(f"L {fmt(cl(x))} {fmt(cl(y))}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def smooth_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if len(pts) < 2:
        return ""
    cpts = [(cl(x), cl(y)) for x, y in pts]
    if len(cpts) == 2:
        return f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])} L {fmt(cpts[1][0])} {fmt(cpts[1][1])}"
    cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    for i in range(1, len(cpts) - 1):
        mx = 0.5 * (cpts[i][0] + cpts[i + 1][0])
        my = 0.5 * (cpts[i][1] + cpts[i + 1][1])
        cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mx)} {fmt(my)}")
    cmds.append(f"L {fmt(cpts[-1][0])} {fmt(cpts[-1][1])}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def circles_d(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rr = max(0.75, min(float(r), 8.0))
    rs = fmt(rr)
    r2s = fmt(2.0 * rr)
    cmds: List[str] = []
    for cx, cy in centers:
        ccx = cl(cx, 17.0 + rr, 111.0 - rr)
        ccy = cl(cy, 17.0 + rr, 111.0 - rr)
        cmds.append(
            f"M {fmt(ccx - rr)} {fmt(ccy)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def dots_d(items: Sequence[Tuple[float, float, float]]) -> str:
    cmds: List[str] = []
    for cx, cy, r in items:
        rr = max(0.75, min(float(r), 8.0))
        rs = fmt(rr)
        r2s = fmt(2.0 * rr)
        ccx = cl(cx, 17.0 + rr, 111.0 - rr)
        ccy = cl(cy, 17.0 + rr, 111.0 - rr)
        cmds.append(
            f"M {fmt(ccx - rr)} {fmt(ccy)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.2) -> str:
    ax1, ay1, ax2, ay2 = cl(x1), cl(y1), cl(x2), cl(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    a1 = ang + math.radians(146.0)
    a2 = ang - math.radians(146.0)
    p1x, p1y = cl(ax2 + head * math.cos(a1)), cl(ay2 + head * math.sin(a1))
    p2x, p2y = cl(ax2 + head * math.cos(a2)), cl(ay2 + head * math.sin(a2))
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(p1x)} {fmt(p1y)} L {fmt(ax2)} {fmt(ay2)} L {fmt(p2x)} {fmt(p2y)}"
    )


def double_arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.0) -> str:
    ax1, ay1, ax2, ay2 = cl(x1), cl(y1), cl(x2), cl(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    b1, b2 = ang + math.radians(146.0), ang - math.radians(146.0)
    f1, f2 = ang + math.radians(34.0), ang - math.radians(34.0)
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(cl(ax2 + head * math.cos(b1)))} {fmt(cl(ay2 + head * math.sin(b1)))} "
        f"L {fmt(ax2)} {fmt(ay2)} "
        f"L {fmt(cl(ax2 + head * math.cos(b2)))} {fmt(cl(ay2 + head * math.sin(b2)))} "
        f"M {fmt(cl(ax1 + head * math.cos(f1)))} {fmt(cl(ay1 + head * math.sin(f1)))} "
        f"L {fmt(ax1)} {fmt(ay1)} "
        f"L {fmt(cl(ax1 + head * math.cos(f2)))} {fmt(cl(ay1 + head * math.sin(f2)))}"
    )


def wave_pts(
    x0: float,
    x1: float,
    y_mid: float,
    amp: float,
    cycles: float,
    n: int = 24,
    phase: float = 0.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        x = x0 + u * (x1 - x0)
        y = y_mid + amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((cl(x), cl(y)))
    return pts


def dashed_circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.1,
    dash: str = "3 2",
) -> str:
    rr = min(r, cx - 17.0, 111.0 - cx, cy - 17.0, 111.0 - cy)
    d = (
        f"M {fmt(cx - rr)} {fmt(cy)} "
        f"A {fmt(rr)} {fmt(rr)} 0 1 0 {fmt(cx + rr)} {fmt(cy)} "
        f"A {fmt(rr)} {fmt(rr)} 0 1 0 {fmt(cx - rr)} {fmt(cy)}"
    )
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


def syringe_els(
    tip_x: float,
    tip_y: float,
    angle_deg: float,
    p: Dict[str, str],
    g: Dict[str, str],
    barrel_len: float = 20.0,
    needle_len: float = 12.0,
    fill_frac: float = 0.55,
) -> List[str]:
    """Draw a clean scientific syringe pointing toward (tip_x, tip_y) along angle_deg."""
    rad = math.radians(angle_deg)
    ux, uy = math.cos(rad), math.sin(rad)  # points from tip back toward plunger
    nx, ny = -uy, ux
    hx = cl(tip_x + needle_len * ux)
    hy = cl(tip_y + needle_len * uy)
    bx = cl(hx + barrel_len * ux)
    by = cl(hy + barrel_len * uy)
    px = cl(bx + 7.5 * ux)
    py = cl(by + 7.5 * uy)
    hw = 3.2
    fl = barrel_len * max(0.2, min(0.85, fill_frac))
    fx = cl(hx + fl * ux)
    fy = cl(hy + fl * uy)

    b_pts = [
        (hx + hw * nx, hy + hw * ny),
        (bx + hw * nx, by + hw * ny),
        (bx - hw * nx, by - hw * ny),
        (hx - hw * nx, hy - hw * ny),
    ]
    liq_pts = [
        (hx + (hw - 0.7) * nx, hy + (hw - 0.7) * ny),
        (fx + (hw - 0.7) * nx, fy + (hw - 0.7) * ny),
        (fx - (hw - 0.7) * nx, fy - (hw - 0.7) * ny),
        (hx - (hw - 0.7) * nx, hy - (hw - 0.7) * ny),
    ]
    flange = f"M {fmt(cl(bx + 5.2 * nx))} {fmt(cl(by + 5.2 * ny))} L {fmt(cl(bx - 5.2 * nx))} {fmt(cl(by - 5.2 * ny))}"
    thumb = f"M {fmt(cl(px + 4.4 * nx))} {fmt(cl(py + 4.4 * ny))} L {fmt(cl(px - 4.4 * nx))} {fmt(cl(py - 4.4 * ny))}"
    stem = f"M {fmt(fx)} {fmt(fy)} L {fmt(px)} {fmt(py)}"
    return [
        line(cl(tip_x), cl(tip_y), hx, hy, stroke=g["stroke"], sw=1.15, role="detail"),
        polygon([(cl(x), cl(y)) for x, y in b_pts], fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"),
        polygon([(cl(x), cl(y)) for x, y in liq_pts], fill=p["base"], stroke="none"),
        path(f"{stem} {flange} {thumb}", fill="none", stroke=g["stroke"], sw=1.2, role="detail"),
    ]


def mouse_lateral_els(
    cx: float,
    cy: float,
    scale: float,
    p: Dict[str, str],
    accent: Dict[str, str],
    *,
    tail_lift: float = 0.0,
    ear_shift: float = 0.0,
    facing_right: bool = True,
    patch: bool = False,
) -> List[str]:
    """Reusable anatomical lateral laboratory mouse silhouette centered near (cx, cy)."""
    s = scale
    sgn = 1.0 if facing_right else -1.0

    def pt(dx: float, dy: float) -> Tuple[float, float]:
        return (cl(cx + sgn * dx * s), cl(cy + dy * s))

    # Tail curving behind rump
    t0 = pt(-18.0, 5.0)
    t1 = pt(-30.0, 7.0 - tail_lift)
    t2 = pt(-38.0, -2.0 - tail_lift * 1.4)
    t3 = pt(-34.0, -10.0 - tail_lift)
    tail_d = (
        f"M {fmt(t0[0])} {fmt(t0[1])} "
        f"C {fmt(t1[0])} {fmt(t1[1])} {fmt(t2[0])} {fmt(t2[1])} {fmt(t3[0])} {fmt(t3[1])}"
    )

    # Dorsal hunched mouse trunk + tapering snout
    body_pts = [
        pt(-19.0, 6.0),
        pt(-17.0, -5.0),
        pt(-7.0, -12.0),
        pt(6.0, -10.5),
        pt(16.0, -5.0),
        pt(25.0, 0.5),
        pt(27.0, 3.0),
        pt(22.0, 6.0),
        pt(12.0, 8.0),
        pt(-2.0, 9.0),
        pt(-14.0, 8.5),
    ]
    ear_c = pt(12.0, -9.5 + ear_shift)
    eye_c = pt(20.0, -0.5)
    nose_c = pt(26.5, 2.2)
    hleg = [pt(-12.0, 7.5), pt(-15.0, 12.5), pt(-7.0, 12.5)]
    fleg = [pt(9.0, 7.5), pt(12.0, 12.5), pt(17.5, 12.0)]

    els = [
        path(tail_d, fill="none", stroke=accent["shade"], sw=1.45, role="contour"),
        path(smooth_d(body_pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
        ellipse(ear_c[0], ear_c[1], max(2.2, 4.6 * s), max(2.5, 5.4 * s), fill=accent["tint"], stroke=p["stroke"], sw=1.2, role="contour"),
        circle(eye_c[0], eye_c[1], max(1.1, 1.6 * s), fill=p["stroke"], stroke="none"),
        circle(nose_c[0], nose_c[1], max(1.0, 1.3 * s), fill=accent["base"], stroke="none"),
        path(poly_d(hleg, closed=False) + " " + poly_d(fleg, closed=False), fill="none", stroke=p["stroke"], sw=1.25, role="detail"),
    ]
    if patch:
        els.append(ellipse(cl(cx - sgn * 4.0 * s), cl(cy - 2.0 * s), max(3.5, 8.5 * s), max(2.5, 5.5 * s), fill=p["base"], stroke="none"))
    return els


# ===========================================================================
# GROUP A: RODENT MODELS, BEHAVIORAL PHENOTYPING & PRECLINICAL DELIVERY (01-08)
# ===========================================================================

# 01. Laboratory Mouse Postures & Strain Silhouettes
def render_01_mouse_postures(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:lateral_strain, 1:dorsal_silhouette, 2:stereotaxic_headfixed, 3:transgenic_embryo, 4:rearing_exploratory
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Lateral laboratory mouse posture with strain coat variations, whiskers & scale bar
        els.extend(mouse_lateral_els(
            66.0, 66.0 - sub * 0.8, 1.05, p, q,
            tail_lift=(sub - 2) * 4.2, ear_shift=(sub % 3 - 1) * 1.1,
            facing_right=(sub % 2 == 0), patch=(sub in (1, 3)),
        ))
        sgn = 1.0 if (sub % 2 == 0) else -1.0
        wx = cl(66.0 + sgn * 28.0)
        wy = cl(68.0 - sub * 0.8)
        whisk = (
            f"M {fmt(wx)} {fmt(wy)} L {fmt(cl(wx + sgn * 7.5))} {fmt(wy - 2.8)} "
            f"M {fmt(wx)} {fmt(wy + 1.0)} L {fmt(cl(wx + sgn * 8.0))} {fmt(wy + 1.2)} "
            f"M {fmt(wx)} {fmt(wy + 2.0)} L {fmt(cl(wx + sgn * 7.0))} {fmt(wy + 4.8)}"
        )
        els.append(path(whisk, fill="none", stroke=g["shade"], sw=0.95, role="detail"))
        els.append(line(24.0, 86.0, 104.0, 86.0, stroke=g["base"], sw=1.0, role="detail"))
        # Strain genotype badge dot cluster
        dots = [(32.0 + k * 7.0, 95.0, 2.2) for k in range(3 + (sub % 3))]
        els.append(path(dots_d(dots), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 1:
        # Dorsal top-down laboratory mouse silhouette with ear tags & spine landmarks
        yb = 56.0 + (sub - 2) * 1.8
        # Curved tail
        t_sway = (sub - 2) * 7.5
        els.append(path(
            f"M 64 {fmt(yb + 22)} Q {fmt(64 + t_sway)} {fmt(yb + 36)} {fmt(cl(64 - t_sway * 0.8))} {fmt(cl(yb + 48))}",
            fill="none", stroke=q["shade"], sw=1.5, role="contour",
        ))
        # Rounded dorsal torso & tapering rostrum
        els.append(path(
            f"M 64 {fmt(yb - 28)} C 72 {fmt(yb - 22)} 78 {fmt(yb - 10)} 79 {fmt(yb + 5)} "
            f"C 80 {fmt(yb + 18)} 73 {fmt(yb + 24)} 64 {fmt(yb + 24)} "
            f"C 55 {fmt(yb + 24)} 48 {fmt(yb + 18)} 49 {fmt(yb + 5)} "
            f"C 50 {fmt(yb - 10)} 56 {fmt(yb - 22)} 64 {fmt(yb - 28)} Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        # Twin dorsal ears
        ear_y = yb - 16.0
        els.append(ellipse(52.0, ear_y, 5.2, 3.6, fill=q["tint"], stroke=p["stroke"], sw=1.2, transform=f"rotate(-28 52 {fmt(ear_y)})", role="contour"))
        els.append(ellipse(76.0, ear_y, 5.2, 3.6, fill=q["tint"], stroke=p["stroke"], sw=1.2, transform=f"rotate(28 76 {fmt(ear_y)})", role="contour"))
        # Four splayed paws
        paws = [(47.0, yb - 4.0), (81.0, yb - 4.0), (46.0, yb + 15.0), (82.0, yb + 15.0)]
        els.append(path(circles_d(paws, 2.7), fill=q["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Eyes & nose
        els.append(path(circles_d([(59.5, yb - 21.0), (68.5, yb - 21.0)], 1.4), fill=p["stroke"], stroke="none"))
        els.append(circle(64.0, yb - 27.2, 1.5, fill=r["base"], stroke="none"))
        # Dorsal midline spine dashed axis + ear-tag ring
        els.append(line(64.0, yb - 14.0, 64.0, yb + 20.0, stroke=p["shade"], sw=1.0, dash="3 2", role="detail"))
        els.append(circle(79.5, ear_y - 1.5, 2.0, fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif mode == 2:
        # Stereotaxic head-fixed awake mouse on running wheel/frame
        # Running wheel disc below
        els.append(circle(62.0, 88.0, 19.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(circle(62.0, 88.0, 5.0, fill=WHITE, stroke=g["stroke"], sw=1.15, role="detail"))
        # Spokes rotated by sub
        spokes = []
        for k in range(6):
            a = math.radians(k * 60.0 + sub * 11.0)
            spokes.append(f"M {fmt(62 + 5 * math.cos(a))} {fmt(88 + 5 * math.sin(a))} L {fmt(62 + 18.5 * math.cos(a))} {fmt(88 + 18.5 * math.sin(a))}")
        els.append(path(" ".join(spokes), fill="none", stroke=g["shade"], sw=0.95, role="detail"))
        # Mouse perched atop wheel
        els.extend(mouse_lateral_els(62.0, 61.0, 0.85, p, q, tail_lift=3.0 - sub * 1.5, facing_right=True))
        # Stereotaxic vertical ear-bar / headbar gantry + objective/probe above skull
        els.append(path("M 22 30 L 106 30 M 30 30 L 30 105 M 98 30 L 98 105", fill="none", stroke=g["stroke"], sw=1.4, role="contour"))
        head_x = 76.0
        els.append(rect(head_x - 7.0, 44.0, 14.0, 5.0, rx=1.5, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
        els.append(line(head_x, 30.0, head_x, 44.0, stroke=r["stroke"], sw=1.3, role="contour"))
        # Cranial imaging/probe cone descending toward headplate
        els.append(polygon([(head_x - 4.0, 30.0), (head_x + 4.0, 30.0), (head_x + 1.5, 44.0), (head_x - 1.5, 44.0)], fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    elif mode == 3:
        # Curled E12.5-E15.5 transgenic mouse embryo inside yolk sac + placenta disc
        els.append(circle(64.0, 64.0, 42.0, fill=TISSUE_LIGHT, stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(dashed_circle(64.0, 64.0, 36.0, stroke=q["shade"], sw=1.0, dash="3 2"))
        # Placental vascular disc on right-bottom
        els.append(ellipse(91.0, 82.0, 11.0, 6.5, fill=r["base"], stroke=r["stroke"], sw=1.25, transform="rotate(-38 91 82)", role="contour"))
        # Umbilical cord linking embryo to placenta
        els.append(path("M 66 72 Q 78 74 86 78", fill="none", stroke=r["stroke"], sw=1.35, role="detail"))
        # C-shaped embryonic body (forebrain bulge, somite spine, limb buds, curled tail)
        ang_shift = (sub - 2) * 2.2
        emb_d = (
            f"M 56 {fmt(36 + ang_shift)} C 72 {fmt(32 + ang_shift)} 82 44 80 58 "
            f"C 78 74 68 86 52 86 C 40 86 35 76 42 68 C 48 62 56 64 56 71 "
            f"C 56 76 64 74 66 64 C 68 54 62 49 52 50 C 44 50 42 40 56 {fmt(36 + ang_shift)} Z"
        )
        els.append(path(emb_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Somite segmentation ticks along dorsal convex back
        n_som = 6 + (sub % 3)
        som_pts = []
        for k in range(n_som):
            a = math.radians(-50.0 + k * (120.0 / max(1, n_som - 1)))
            som_pts.append((60.0 + 17.0 * math.cos(a), 60.0 + 18.0 * math.sin(a), 1.6))
        els.append(path(dots_d(som_pts), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        # Pigmented optic cup & heart bulge
        els.append(circle(53.0, 44.0 + ang_shift * 0.5, 3.0, fill=p["stroke"], stroke=WHITE, sw=0.9, role="detail"))
        els.append(circle(56.0, 58.0, 4.2, fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
    else:
        # Rearing / exploratory vertical laboratory mouse silhouette
        lean = (sub - 2) * 2.6
        els.append(line(22.0, 102.0, 106.0, 102.0, stroke=g["stroke"], sw=1.35, role="contour"))
        # Tail counterbalancing backward on floor
        els.append(path(
            f"M 54 96 Q 38 {fmt(98 - sub * 1.5)} 22 {fmt(90 - sub * 2.0)}",
            fill="none", stroke=q["shade"], sw=1.5, role="contour",
        ))
        # Upright rearing torso & elevated head sniffing upward
        rearing_d = (
            f"M 52 98 C 44 84 46 62 56 46 C {fmt(60 + lean)} 36 {fmt(69 + lean)} 28 {fmt(77 + lean)} 26 "
            f"C {fmt(82 + lean)} 26 {fmt(84 + lean)} 31 {fmt(79 + lean)} 38 "
            f"C {fmt(75 + lean)} 46 74 60 72 78 C 71 92 66 100 58 100 Z"
        )
        els.append(path(rearing_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(cl(61.0 + lean), 34.0, 4.5, 5.8, fill=q["tint"], stroke=p["stroke"], sw=1.2, transform=f"rotate(-22 {fmt(cl(61.0 + lean))} 34)", role="contour"))
        els.append(circle(cl(74.0 + lean), 31.0, 1.5, fill=p["stroke"], stroke="none"))
        els.append(circle(cl(81.0 + lean), 28.5, 1.4, fill=r["base"], stroke="none"))
        # Forepaws raised + hindfoot planted
        els.append(path(
            f"M {fmt(cl(72 + lean * 0.6))} 52 L {fmt(cl(84 + lean * 0.6))} 48 M {fmt(cl(71 + lean * 0.6))} 58 L {fmt(cl(83 + lean * 0.6))} 56 "
            f"M 60 100 L 74 100",
            fill="none", stroke=p["stroke"], sw=1.35, role="detail",
        ))
        # Olfactory cue ripples near snout
        for k in range(2):
            els.append(dashed_circle(cl(88.0 + lean * 0.5), 24.0 + k * 2.0, 4.5 + k * 4.5, stroke=r["base"], sw=0.95, dash="2 2"))
    return els


# 02. Laboratory Rat & Behavioral Phenotyping Mazes
def render_02_behavioral_mazes(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:open_field, 1:elevated_plus_maze, 2:morris_water_maze, 3:rotarod, 4:y_maze_or_3chamber
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Open-field behavioral arena (outer wall, center anxiety zone, locomotor trajectory)
        els.append(rect(20.0, 20.0, 88.0, 88.0, rx=3.5, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        # Inner center-zone dashed square
        csz = 40.0 + (sub % 3) * 4.0
        c0 = 64.0 - csz * 0.5
        els.append(rect(c0, c0, csz, csz, rx=1.5, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
        # Locomotor tracking path (thigmotaxis vs center exploration controlled by sub)
        pts = []
        for k in range(15):
            u = k / 14.0
            rad = (35.0 - sub * 3.8) + 8.0 * math.sin(u * 9.0 + sub)
            ang = u * 2.4 * math.pi + sub * 0.6
            pts.append((cl(64.0 + rad * math.cos(ang), 25.0, 103.0), cl(64.0 + rad * math.sin(ang), 25.0, 103.0)))
        els.append(path(smooth_d(pts), fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        # Start & current rodent position markers + tracking grid ticks
        els.append(circle(pts[0][0], pts[0][1], 3.0, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(pts[-1][0], pts[-1][1], 4.8, 2.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(cl(pts[-1][0] + 4.0, 23.0, 105.0), pts[-1][1], 1.3, fill=p["stroke"], stroke="none"))
        # Corner quadrant ticks + overhead camera tracking cross
        els.append(path("M 64 20 L 64 25 M 64 103 L 64 108 M 20 64 L 25 64 M 103 64 L 108 64", fill="none", stroke=g["shade"], sw=1.0, role="detail"))
        els.append(circle(26.0, 26.0, 2.0, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(102.0, 102.0, 2.0, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
    elif mode == 1:
        # Elevated Plus Maze (2 horizontal open arms + 2 vertical enclosed walled arms)
        # Open arms (horizontal)
        els.append(rect(18.0, 56.0, 92.0, 16.0, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Closed arms (vertical) with thick protective side walls
        els.append(rect(56.0, 18.0, 16.0, 92.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        # Heavy side wall bars along closed north & south arms
        els.append(rect(53.0, 18.0, 3.0, 38.0, fill=g["shade"], stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(rect(72.0, 18.0, 3.0, 38.0, fill=g["shade"], stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(rect(53.0, 72.0, 3.0, 38.0, fill=g["shade"], stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(rect(72.0, 72.0, 3.0, 38.0, fill=g["shade"], stroke=g["stroke"], sw=0.95, role="detail"))
        # Center square junction
        els.append(rect(56.0, 56.0, 16.0, 16.0, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        # Exploration trace entering open or closed arm depending on sub
        arm_x = 28.0 + sub * 18.0
        els.append(path(
            f"M 64 30 L 64 64 L {fmt(cl(arm_x, 22.0, 106.0))} 64",
            fill="none", stroke=r["stroke"], sw=1.35, dash="3 2", role="detail",
        ))
        els.append(circle(cl(arm_x, 24.0, 104.0), 64.0, 3.4, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
    elif mode == 2:
        # Morris Water Maze circular pool, 4 quadrants, submerged platform & swim path
        els.append(circle(64.0, 64.0, 44.0, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.5, role="contour"))
        # Quadrant crosshairs
        els.append(line(20.0, 64.0, 108.0, 64.0, stroke=PALETTES["slate_blue"]["base"], sw=0.95, dash="3 2", role="detail"))
        els.append(line(64.0, 20.0, 64.0, 108.0, stroke=PALETTES["slate_blue"]["base"], sw=0.95, dash="3 2", role="detail"))
        # Submerged hidden escape platform in target quadrant (rotated by sub)
        q_ang = math.radians(-45.0 + sub * 90.0)
        px = cl(64.0 + 22.0 * math.cos(q_ang))
        py = cl(64.0 + 22.0 * math.sin(q_ang))
        els.append(circle(px, py, 7.5, fill=WHITE, stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(dashed_circle(px, py, 4.5, stroke=q["base"], sw=0.95, dash="2 1.5"))
        # Swim trajectory from release edge to platform
        sx = cl(64.0 - 34.0 * math.cos(q_ang))
        sy = cl(64.0 - 34.0 * math.sin(q_ang))
        m1x = cl(64.0 + 14.0 * math.sin(q_ang + sub * 0.4))
        m1y = cl(64.0 - 14.0 * math.cos(q_ang + sub * 0.4))
        els.append(path(
            f"M {fmt(sx)} {fmt(sy)} Q {fmt(m1x)} {fmt(m1y)} {fmt(px)} {fmt(py)}",
            fill="none", stroke=r["stroke"], sw=1.4, role="contour",
        ))
        els.append(circle(sx, sy, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Distal visual cue cards around tank rim
        cues = [(64.0, 17.5), (110.5, 64.0), (64.0, 110.5), (17.5, 64.0)]
        els.append(path(circles_d(cues, 2.0), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    elif mode == 3:
        # Rotarod motor coordination grooved drum + lane dividers + side uprights
        els.append(rect(20.0, 32.0, 9.0, 74.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(99.0, 32.0, 9.0, 74.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(line(18.0, 106.0, 110.0, 106.0, stroke=g["stroke"], sw=1.5, role="contour"))
        # Grooved rotating rod cylinder
        rod_y = 66.0
        els.append(rect(29.0, rod_y - 9.0, 70.0, 18.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Longitudinal traction grooves
        grooves = [f"M 31 {fmt(rod_y - 5 + k * 3.3)} L 97 {fmt(rod_y - 5 + k * 3.3)}" for k in range(4)]
        els.append(path(" ".join(grooves), fill="none", stroke=p["base"], sw=0.9, role="detail"))
        # Vertical lane divider discs & speed calibration ticks
        n_lanes = 2 + (sub % 3)
        for k in range(1, n_lanes):
            dx = 29.0 + k * (70.0 / n_lanes)
            els.append(rect(dx - 2.0, 40.0, 4.0, 44.0, rx=1.2, fill=g["base"], stroke=g["stroke"], sw=1.05, role="contour"))
        # Rodent balancing on lane shifted by sub
        mx = 29.0 + (0.5 + (sub % n_lanes)) * (70.0 / n_lanes)
        els.append(ellipse(mx, rod_y - 14.5, 8.0, 5.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(circle(cl(mx + 6.5, 34.0, 95.0), rod_y - 16.0, 2.8, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        # Rotation direction arrow & fall-latency sensor bar below drum
        els.append(path(arrow_d(80.0 - sub * 2.0, 41.0, 92.0, 49.0 + sub * 1.2, head=3.0), fill="none", stroke=r["stroke"], sw=1.3, role="detail"))
        els.append(rect(34.0, 96.0, 60.0, 5.5, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        if sub < 3:
            # Y-maze spontaneous alternation 120-degree three-arm apparatus
            arms_pts = []
            for k in range(3):
                ang = math.radians(-90.0 + k * 120.0 + sub * 10.0)
                nx, ny = -math.sin(ang), math.cos(ang)
                x_out = cl(64.0 + 42.0 * math.cos(ang))
                y_out = cl(64.0 + 42.0 * math.sin(ang))
                # Draw each rectangular arm rotated cleanly as a polygon
                p0 = (cl(64.0 + 8.0 * math.cos(ang) + 8.5 * nx), cl(64.0 + 8.0 * math.sin(ang) + 8.5 * ny))
                p1 = (cl(x_out + 8.5 * nx), cl(y_out + 8.5 * ny))
                p2 = (cl(x_out - 8.5 * nx), cl(y_out - 8.5 * ny))
                p3 = (cl(64.0 + 8.0 * math.cos(ang) - 8.5 * nx), cl(64.0 + 8.0 * math.sin(ang) - 8.5 * ny))
                els.append(polygon([p0, p1, p2, p3], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
                arms_pts.append((cl(64.0 + 30.0 * math.cos(ang)), cl(64.0 + 30.0 * math.sin(ang))))
            els.append(circle(64.0, 64.0, 10.5, fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(path(
                f"M {fmt(arms_pts[0][0])} {fmt(arms_pts[0][1])} L 64 64 L {fmt(arms_pts[1][0])} {fmt(arms_pts[1][1])}",
                fill="none", stroke=r["stroke"], sw=1.35, dash="3 2", role="detail",
            ))
            els.append(circle(arms_pts[0][0], arms_pts[0][1], 2.8, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
            els.append(circle(arms_pts[1][0], arms_pts[1][1], 3.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
            els.append(circle(arms_pts[2][0], arms_pts[2][1], 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        else:
            # Three-Chamber Sociability Box with twin wire stimulus cups & partition doors
            els.append(rect(18.0, 32.0, 92.0, 64.0, rx=4.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
            # Two internal partition walls with central doorway gaps
            for wx in (49.0, 79.0):
                els.append(path(f"M {fmt(wx)} 32 L {fmt(wx)} 56 M {fmt(wx)} 72 L {fmt(wx)} 96", fill="none", stroke=g["stroke"], sw=1.45, role="contour"))
            # Left wire stimulus cup (conspecific stranger) & right cup (novel object / stranger 2)
            els.append(circle(33.5, 64.0, 10.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(dashed_circle(33.5, 64.0, 6.5, stroke=p["stroke"], sw=0.95, dash="2 1.5"))
            els.append(circle(94.5, 64.0, 10.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
            els.append(dashed_circle(94.5, 64.0, 6.5, stroke=q["stroke"], sw=0.95, dash="2 1.5"))
            # Subject mouse in center chamber approaching left or right social cup
            tx = 39.0 if sub == 3 else 89.0
            els.append(path(arrow_d(64.0, 64.0, tx, 64.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.35, role="detail"))
            els.append(ellipse(64.0, 64.0, 5.5, 3.4, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
    return els


# 03. Preclinical Dosing & Injection Routes
def render_03_preclinical_dosing(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:iv_tail_vein, 1:ip_abdominal, 2:sc_dorsal_tent, 3:oral_gavage, 4:icv_intranasal_ro
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Intravenous lateral tail-vein injection (closeup tail cross-section + vein + syringe)
        els.append(path(
            "M 20 62 C 42 57 74 58 106 66 L 106 76 C 74 70 42 71 20 77 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        # Lateral tail vein running inside tail
        els.append(path("M 21 69 C 45 64 75 64 105 71", fill="none", stroke=PALETTES["slate_blue"]["base"], sw=1.65, role="contour"))
        tx = 54.0 + (sub - 2) * 5.0
        els.extend(syringe_els(tx, 65.5, -142.0 - sub * 3.0, p, g, barrel_len=22.0, needle_len=13.0, fill_frac=0.65 - sub * 0.08))
        # Bolus dispersion ring along vein
        els.append(circle(tx - 6.0, 66.5, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(tx - 10.0, 67.0, tx - 26.0, 69.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif mode == 1:
        # Intraperitoneal (IP) injection into lower abdominal quadrant of supine mouse
        els.append(ellipse(58.0, 66.0, 24.0, 34.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        # Peritoneal cavity inner contour + quadrant divider crosshairs
        els.append(ellipse(58.0, 74.0, 17.0, 18.0, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(line(42.0, 74.0, 74.0, 74.0, stroke=q["shade"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(line(58.0, 56.0, 58.0, 92.0, stroke=q["shade"], sw=0.9, dash="2.5 2", role="detail"))
        # Angled syringe entering lower-right abdominal quadrant
        ix, iy = 66.0 + (sub % 2) * 2.5, 81.0 + (sub - 2) * 1.4
        els.extend(syringe_els(ix, iy, -30.0 - sub * 5.0, p, g, barrel_len=21.0, needle_len=12.0, fill_frac=0.55))
        els.append(circle(ix - 3.0, iy - 1.5, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == 2:
        # Subcutaneous (SC) injection into tented dorsal skin fold over muscle layer
        # Underlying muscle bed
        els.append(rect(20.0, 80.0, 88.0, 22.0, rx=3.5, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        # Tented dorsal epidermis/dermis fold
        peak_x = 58.0 + (sub - 2) * 4.5
        els.append(path(
            f"M 20 80 L 34 80 Q {fmt(peak_x - 10)} 56 {fmt(peak_x)} 46 Q {fmt(peak_x + 12)} 56 84 80 L 108 80",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        # Subcutaneous depot bleb under tented fold
        els.append(ellipse(peak_x, 70.0, 12.0, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(syringe_els(peak_x + 6.0, 69.0, -18.0 - sub * 4.0, p, g, barrel_len=21.0, needle_len=11.0, fill_frac=0.6))
        els.append(path(arrow_d(peak_x, 32.0, peak_x, 42.0, head=2.8), fill="none", stroke=g["shade"], sw=1.1, role="detail"))
    elif mode == 3:
        # Oral gavage (PO): curved ball-tip feeding needle entering esophagus -> stomach
        # Mouse head/torso sagittal cutaway outline
        els.append(path(
            "M 34 26 C 48 22 66 26 72 38 C 76 48 76 66 80 86 C 82 98 72 106 56 106 "
            "C 40 106 32 94 34 78 C 36 62 32 48 28 38 C 25 32 28 28 34 26 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        # Esophagus & J-shaped stomach pouch
        els.append(path("M 44 36 L 48 72 Q 52 88 64 88 Q 72 86 69 75 Q 64 68 54 70", fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        # Curved ball-tip gavage needle from top syringe down esophagus
        depth = 66.0 + sub * 2.5
        els.append(path(f"M 44 20 L 44 38 L 48 {fmt(depth)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(48.0, depth, 2.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        # Syringe barrel above mouth + anatomical ear/eye + intestinal exit loop
        els.append(rect(40.0, 18.0, 8.0, 11.0, rx=1.2, fill=p["tint"], stroke=g["stroke"], sw=1.15, role="contour"))
        els.append(line(44.0, 18.0, 44.0, 23.0, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(58.0, 32.0, 3.2, fill=TISSUE_DARK, stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(circle(40.0, 31.0, 1.4, fill=g["stroke"], stroke="none"))
        # Bolus droplets entering stomach
        els.append(path(circles_d([(54.0, 77.0), (60.0, 80.0), (57.0, 84.0)], 2.1), fill=p["base"], stroke="none"))
    else:
        # Stereotaxic ICV cannula (sub 0,1), Intranasal delivery (sub 2,3), Retro-orbital (sub 4)
        # Mouse sagittal head profile + ear + skull suture
        els.append(path(
            "M 24 72 C 28 50 48 38 72 42 C 88 45 100 56 104 66 C 106 72 98 80 84 82 C 62 86 38 86 24 72 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        els.append(ellipse(38.0, 45.0, 5.2, 6.5, fill=TISSUE_DARK, stroke=g["stroke"], sw=1.15, transform="rotate(-18 38 45)", role="contour"))
        els.append(ellipse(58.0, 58.0, 21.0, 12.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(circle(102.5, 67.0, 1.5, fill=r["base"], stroke="none"))
        if sub < 2:
            # ICV stereotaxic vertical guide cannula into lateral ventricle
            cx_c = 54.0 + sub * 6.0
            els.append(rect(cx_c - 3.5, 22.0, 7.0, 19.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
            els.append(line(cx_c, 41.0, cx_c, 57.0, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(cx_c, 58.5, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(dashed_circle(cx_c, 58.5, 8.0, stroke=r["base"], sw=0.95, dash="2 2"))
            els.append(line(32.0, 34.0, 88.0, 34.0, stroke=g["base"], sw=0.95, dash="3 2", role="detail"))
        elif sub < 4:
            # Intranasal droplet pipette aimed at olfactory epithelium (distinct angle/drop spacing for sub 2 vs 3)
            dx = (sub - 2) * 3.5
            els.append(polygon([(102.0 - dx, 28.0), (108.0 - dx, 33.0), (98.0, 55.0), (95.0, 53.0)], fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
            els.append(path(circles_d([(95.0, 61.0), (88.0 - dx * 0.6, 60.5), (80.0 - dx, 58.5)], 2.2), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(path(arrow_d(96.0, 62.0, 74.0 - dx, 57.5, head=2.8), fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 1.5", role="detail"))
            els.append(ellipse(80.0, 57.5, 6.0, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(81.0, 51.0, 2.0, fill=g["stroke"], stroke="none"))
        else:
            # Retro-orbital venous plexus route behind globe
            els.append(circle(81.0, 58.0, 5.2, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
            els.append(circle(82.5, 58.0, 2.2, fill=g["stroke"], stroke="none"))
            els.extend(syringe_els(76.0, 60.0, -52.0, p, g, barrel_len=19.0, needle_len=11.0, fill_frac=0.6))
    return els


# 04. Patient-Derived Xenograft (PDX) & Humanized Mouse Engraftment
def render_04_pdx_humanized(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:flank_pdx_caliper, 1:orthotopic_graft, 2:cd34_humanized_bm, 3:serial_passage_p0_p2, 4:metastatic_mapping
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Subcutaneous flank PDX tumor nodule on mouse with caliper measurement axes
        els.extend(mouse_lateral_els(64.0, 68.0, 1.0, g, p, tail_lift=sub * 2.0, facing_right=True))
        tr = 7.5 + sub * 1.1
        tx, ty = 56.0, 57.0
        els.append(ellipse(tx, ty, tr, tr * 0.78, fill=r["base"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path(circles_d([(tx - 2.5, ty - 1.0), (tx + 2.8, ty + 1.2)], 1.8), fill=r["tint"], stroke="none"))
        # Vernier caliper jaws measuring tumor diameter
        els.append(path(
            f"M {fmt(tx - tr - 1.5)} 34 L {fmt(tx + tr + 1.5)} 34 "
            f"M {fmt(tx - tr - 1.5)} 34 L {fmt(tx - tr - 1.5)} {fmt(ty - 1)} "
            f"M {fmt(tx + tr + 1.5)} 34 L {fmt(tx + tr + 1.5)} {fmt(ty - 1)}",
            fill="none", stroke=p["stroke"], sw=1.35, role="contour",
        ))
        els.append(path(double_arrow_d(tx - tr, 28.0, tx + tr, 28.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == 1:
        # Orthotopic visceral tumor engraftment inside mouse silhouette (liver/pancreas/brain/lung)
        els.extend(mouse_lateral_els(64.0, 66.0, 1.05, g, q, tail_lift=(sub - 2) * 3.0, facing_right=True))
        sites = [(62.0, 64.0), (54.0, 66.0), (79.0, 60.0), (68.0, 62.0), (50.0, 63.0)]
        ox, oy = sites[sub]
        els.append(ellipse(ox, oy, 9.5, 6.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
        els.append(circle(ox + 1.5, oy, 4.2, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(dashed_circle(ox + 1.5, oy, 11.5, stroke=r["base"], sw=0.95, dash="2.5 2"))
        els.append(path(arrow_d(ox + 1.5, 24.0, ox + 1.5, oy - 6.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    elif mode == 2:
        # Humanized mouse: human CD34+ HSPC infusion -> bone marrow / spleen hematopoiesis
        els.extend(mouse_lateral_els(66.0, 74.0, 0.95, g, p, tail_lift=-2.0 + sub * 2.0, facing_right=True))
        # Human donor cell cluster above with infusion arrow to tail/circulation
        c_pts = [(30.0 + k * 6.5, 30.0 + (k % 2) * 5.0) for k in range(3 + (sub % 3))]
        els.append(circle(38.0, 32.0, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(circles_d(c_pts, 2.4), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(path(arrow_d(46.0, 42.0, 56.0, 64.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Engrafted immune foci inside spleen, femur marrow, and thymus
        foci = [(54.0, 74.0, 3.6), (68.0, 72.0, 3.0), (74.0, 69.0, 2.5)]
        els.append(path(dots_d(foci), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
    elif mode == 3:
        # Serial PDX passaging workflow: Donor Tumor -> P0 -> P1 -> P2 cohort expansion
        # Patient biopsy nodule on left
        els.append(circle(26.0, 64.0, 9.0, fill=r["base"], stroke=r["stroke"], sw=1.35, role="contour"))
        # P0 primary recipient mouse (middle)
        els.append(ellipse(58.0, 64.0, 13.0, 8.5, fill=g["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(circle(56.0, 62.0, 3.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(path(arrow_d(36.0, 64.0, 44.0, 64.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        # P1/P2 expanded cohort mice on right (unique layout/tumor sizing per sub 0..4)
        ys_map = [[34.0, 64.0, 94.0], [42.0, 86.0], [30.0, 64.0, 98.0], [46.0, 82.0], [36.0, 64.0, 92.0]]
        ys = ys_map[sub]
        for k_y, yk in enumerate(ys):
            els.append(path(arrow_d(72.0, 64.0, 83.0, yk, head=2.6), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(ellipse(96.0, yk, 11.5, 7.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(95.0, yk - 1.0, 2.8 + sub * 0.35 + k_y * 0.2, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        # Passage timeline bar + tick dots
        els.append(line(24.0, 104.0, 104.0, 104.0, stroke=g["shade"], sw=1.0, dash="3 2", role="detail"))
        els.append(circle(26.0 + sub * 18.0, 104.0, 2.2, fill=r["base"], stroke="none"))
    else:
        # Metastatic dissemination mapping (primary flank tumor -> lung & liver lesions)
        els.extend(mouse_lateral_els(64.0, 66.0, 1.05, g, q, tail_lift=(sub - 2) * 2.5, facing_right=True))
        # Primary lesion
        els.append(circle(50.0, 69.0, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        # Distant metastatic nodules (lung, liver, brain)
        mets = [(71.0, 61.0, 2.8), (64.0, 67.0, 3.1), (82.0, 58.0, 2.2)][: 2 + (sub % 2)]
        els.append(path(dots_d(mets), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        for mx, my, _ in mets:
            els.append(path(arrow_d(54.0, 67.0, mx - 2.5, my + 1.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.05, dash="2.5 1.5", role="detail"))
    return els


# 05. Parabiosis Shared-Circulation Surgical Model
def render_05_parabiosis(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:isochronic_conjoined, 1:heterochronic_contrast, 2:vascular_anastomosis_zoom, 3:tracer_equilibration, 4:sham_separated
    sub = idx % 5
    els: List[str] = []

    if mode == 2:
        # Closeup surgical flank microvascular anastomosis capillary bridge
        els.append(rect(18.0, 24.0, 38.0, 80.0, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(72.0, 24.0, 38.0, 80.0, rx=8.0, fill=q["tint"], stroke=q["stroke"], sw=1.45, role="contour"))
        # Surgical suture line down midline
        els.append(line(64.0, 24.0, 64.0, 104.0, stroke=g["stroke"], sw=1.25, dash="4 3", role="detail"))
        # Anastomosing arterial & venous capillary bridges crossing suture line (3..7 unique per sub)
        n_v = 3 + sub
        for k in range(n_v):
            vy = 32.0 + k * (64.0 / max(1, n_v - 1))
            col = r["stroke"] if k % 2 == 0 else PALETTES["slate_blue"]["stroke"]
            amp = (4.5 + sub * 0.6) if k % 2 == 0 else -(4.5 + sub * 0.6)
            els.append(path(f"M 34 {fmt(vy)} Q 64 {fmt(vy + amp)} 94 {fmt(vy)}", fill="none", stroke=col, sw=1.45, role="contour"))
            els.append(circle(64.0, vy + amp * 0.5, 2.3, fill=WHITE, stroke=col, sw=1.0, role="detail"))
        els.append(path(double_arrow_d(42.0, 20.0, 86.0, 20.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        return els

    # Dorsal paired mice (left & right partners; heterochronic mode 1 gives aged partner wider dorsal silhouette)
    gap = 10.0 if mode == 4 else 0.0
    lx, rx = 47.0 - gap * 0.5, 81.0 + gap * 0.5
    right_pal = q if mode in (1, 3) else p
    for cx_m, mp, sign, w_fac in ((lx, p, -1.0, 1.0), (rx, right_pal, 1.0, 1.18 if mode == 1 else 1.0)):
        # Tail
        ts = sign * (6.0 + sub * 1.5)
        els.append(path(f"M {fmt(cx_m)} 86 Q {fmt(cl(cx_m + ts))} 98 {fmt(cl(cx_m + ts * 0.4))} 108", fill="none", stroke=mp["shade"], sw=1.35, role="contour"))
        # Dorsal body
        w1 = 9.0 * w_fac; w2 = 14.0 * w_fac; w3 = 8.0 * w_fac
        els.append(path(
            f"M {fmt(cx_m)} 24 C {fmt(cl(cx_m + w1))} 30 {fmt(cl(cx_m + w2))} 45 {fmt(cl(cx_m + w2))} 64 "
            f"C {fmt(cl(cx_m + w2))} 80 {fmt(cl(cx_m + w3))} 88 {fmt(cx_m)} 88 "
            f"C {fmt(cl(cx_m - w3))} 88 {fmt(cl(cx_m - w2))} 80 {fmt(cl(cx_m - w2))} 64 "
            f"C {fmt(cl(cx_m - w2))} 45 {fmt(cl(cx_m - w1))} 30 {fmt(cx_m)} 24 Z",
            fill=mp["tint"], stroke=mp["stroke"], sw=1.4, role="contour",
        ))
        # Ears & eyes
        els.append(circle(cl(cx_m - 8.5 * w_fac), 36.0, 3.2, fill=mp["base"], stroke=mp["stroke"], sw=1.0, role="detail"))
        els.append(circle(cl(cx_m + 8.5 * w_fac), 36.0, 3.2, fill=mp["base"], stroke=mp["stroke"], sw=1.0, role="detail"))
        els.append(path(circles_d([(cx_m - 3.2, 30.5), (cx_m + 3.2, 30.5)], 1.2), fill=mp["stroke"], stroke="none"))
    if mode == 1:
        # Age-contrast dorsal spine marker on aged partner
        els.append(line(rx, 42.0, rx, 78.0, stroke=right_pal["shade"], sw=1.1, dash="2.5 2", role="detail"))

    if mode != 4:
        # Conjoined surgical suture stitches between partners
        n_st = 4 + (sub % 3)
        stitch_cmds = []
        for k in range(n_st):
            sy = 46.0 + k * (30.0 / max(1, n_st - 1))
            stitch_cmds.append(f"M 59 {fmt(sy)} L 69 {fmt(sy)}")
        els.append(path(" ".join(stitch_cmds), fill="none", stroke=g["stroke"], sw=1.25, role="detail"))
        # Shared cross-circulation exchange arrows
        els.append(path(arrow_d(50.0, 56.0, 78.0, 56.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(path(arrow_d(78.0, 70.0, 50.0, 70.0, head=3.0), fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.3, role="contour"))
        if mode == 3:
            # Fluorescent tracer cells equilibrating from left to right
            tdots = [(47.0 + k * 8.5, 63.0 + ((k + sub) % 2 - 0.5) * 4.0, 2.0) for k in range(5)]
            els.append(path(dots_d(tdots), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
    else:
        # Sham control vertical barrier line separating non-joined mice
        els.append(line(64.0, 24.0, 64.0, 96.0, stroke=g["shade"], sw=1.2, dash="3 2.5", role="detail"))
    return els


# 06. Germ-Free Gnotobiotic Isolator Chamber
def render_06_gnotobiotic_isolator(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:flexible_film_gloves, 1:transfer_port_lock, 2:hepa_positive_pressure, 3:mono_colonization, 4:stacked_rack_isolator
    sub = idx % 5
    els: List[str] = []

    # Base stand table
    els.append(rect(18.0, 86.0, 92.0, 7.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
    els.append(path("M 26 93 L 26 108 M 102 93 L 102 108", fill="none", stroke=g["stroke"], sw=1.5, role="contour"))

    # Flexible clear vinyl dome canopy (inflated curve varies monotonically with sub)
    arch = 26.0 - sub * 1.5
    els.append(path(
        f"M 22 86 L 22 46 Q 22 {fmt(arch)} 40 {fmt(arch)} L 88 {fmt(arch)} Q 106 {fmt(arch)} 106 46 L 106 86 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
    ))

    # Internal sterile mouse cage + water bottle inside isolator
    els.append(rect(40.0, 65.0, 38.0, 19.0, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(55.0, 76.0, 8.5, 4.5, fill=TISSUE_DARK, stroke=g["stroke"], sw=1.05, role="detail"))
    els.append(rect(67.0, 56.0, 6.0, 11.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))

    if mode == 0:
        # Twin front circular glove ports with long-sleeve sterile gloves reaching inward
        for gx, dir_x in ((36.0, 1.0), (88.0, -1.0)):
            els.append(circle(gx, 52.0, 7.5, fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour"))
            els.append(path(
                f"M {fmt(gx)} 48 Q {fmt(gx + dir_x * 12)} 50 {fmt(gx + dir_x * 16)} {fmt(58 + sub * 1.2)}",
                fill="none", stroke=q["stroke"], sw=1.45, role="contour",
            ))
            els.append(circle(cl(gx + dir_x * 16.0), cl(58.0 + sub * 1.2), 3.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == 1:
        # Cylindrical side autoclave transfer port cylinder + outer cap
        els.append(rect(88.0, 44.0, 21.0, 26.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(98.0, 44.0, 98.0, 70.0, stroke=g["shade"], sw=1.1, dash="2.5 2", role="detail"))
        els.append(path(arrow_d(106.0, 57.0, 84.0, 57.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.3, role="detail"))
        els.append(circle(36.0, 52.0, 6.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    elif mode == 2:
        # HEPA intake/exhaust filter drums + positive pressure airflow arrows
        els.append(rect(18.0, 28.0, 10.0, 24.0, rx=2.5, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(rect(100.0, 28.0, 10.0, 24.0, rx=2.5, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(29.0, 40.0, 48.0, 40.0, head=2.8) + " " + arrow_d(78.0, 40.0, 99.0, 40.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        # Pressure manometer dial atop dome
        els.append(circle(64.0, 38.0, 6.5, fill=WHITE, stroke=g["stroke"], sw=1.15, role="contour"))
        els.append(line(64.0, 38.0, 64.0 + 4.2 * math.cos(math.radians(-120 + sub * 35)), 38.0 + 4.2 * math.sin(math.radians(-120 + sub * 35)), stroke=r["stroke"], sw=1.15, role="detail"))
    elif mode == 3:
        # Gnotobiotic defined-microbiota mono-colonization flora introduction
        els.append(circle(38.0, 44.0, 9.5, fill=WHITE, stroke=q["stroke"], sw=1.2, role="contour"))
        bact = [(35.0, 42.0, 1.8), (41.0, 44.0, 2.0), (37.0, 48.0, 1.7)][: 2 + (sub % 2)]
        els.append(path(dots_d(bact), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(46.0, 50.0, 54.0, 68.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, dash="2.5 1.5", role="detail"))
        els.append(circle(88.0, 52.0, 6.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    else:
        # Multi-tier double-cage gnotobiotic rack inside isolator
        els.append(rect(40.0, 40.0, 38.0, 19.0, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(55.0, 51.0, 8.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(91.0, 54.0, 7.0, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(circle(30.0, 54.0, 5.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    return els


# 07. Metabolic Cage (Indirect Calorimetry VO2/VCO2 + Food/Water Intake)
def render_07_metabolic_cage(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:calorimetry_gas_manifold, 1:food_water_loadcell, 2:ir_beam_locomotion, 3:urine_feces_funnel, 4:rer_waveform_cage
    sub = idx % 5
    els: List[str] = []

    # Sealed cylindrical/acrylic metabolic chamber body
    els.append(rect(24.0, 34.0, 62.0, 50.0, rx=5.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
    # Top airtight lid with gas sampling manifold ports
    els.append(rect(22.0, 28.0, 66.0, 7.5, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
    # Mouse silhouette inside chamber
    els.append(ellipse(52.0, 72.0, 13.0, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(64.0, 69.0, 3.8, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(path("M 39 74 Q 31 76 28 70", fill="none", stroke=p["shade"], sw=1.2, role="detail"))

    if mode == 0:
        # O2 inflow & CO2 exhaust gas-analyzer manifold tubes + sensor module on right
        els.append(path("M 36 28 L 36 18 L 96 18 L 96 38", fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.35, role="contour"))
        els.append(path("M 74 28 L 74 22 L 90 22 L 90 48", fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(rect(88.0, 38.0, 22.0, 44.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        wpts = wave_pts(91.0, 107.0, 56.0, 5.0 + (sub % 3), 1.5, n=14, phase=sub * 0.8)
        els.append(path(smooth_d(wpts), fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(46.0, 18.0, 62.0, 18.0, head=2.6), fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.1, role="detail"))
    elif mode == 1:
        # Hanging mass-sensor food hopper & water sipper load cells
        els.append(rect(34.0, 36.0, 11.0, 20.0, rx=2.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="contour"))
        els.append(rect(68.0, 36.0, 8.0, 22.0, rx=2.5, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.2, role="contour"))
        els.append(line(72.0, 58.0, 68.0, 64.0, stroke=g["stroke"], sw=1.2, role="detail"))
        # Load-cell mass sensor blocks atop lid
        els.append(rect(35.0, 19.0, 9.0, 9.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(rect(68.0, 19.0, 8.0, 9.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Readout bar meter on right
        bh = 16.0 + sub * 4.5
        els.append(rect(92.0, 36.0, 16.0, 48.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(rect(95.0, 81.0 - bh, 10.0, bh, rx=1.2, fill=q["base"], stroke="none"))
    elif mode == 2:
        # Horizontal & vertical infrared beam-break locomotor tracking array
        n_b = 3 + sub
        b_cmds = []
        for k in range(n_b):
            by = 41.0 + k * (36.0 / max(1, n_b - 1))
            b_cmds.append(f"M 25 {fmt(by)} L 85 {fmt(by)}")
        els.append(path(" ".join(b_cmds), fill="none", stroke=r["base"], sw=0.95, dash="2.5 2", role="detail"))
        # IR emitter/receiver rails flanking cage
        els.append(rect(18.0, 38.0, 4.5, 42.0, rx=1.5, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
        els.append(rect(87.5, 38.0, 4.5, 42.0, rx=1.5, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
        els.append(rect(96.0, 40.0, 13.0, 38.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
    elif mode == 3:
        # Urine & feces separation funnel cone beneath wire mesh floor
        els.append(line(24.0, 80.0, 86.0, 80.0, stroke=g["stroke"], sw=1.2, dash="2 2", role="detail"))
        els.append(polygon([(28.0, 84.0), (82.0, 84.0), (62.0, 99.0), (48.0, 99.0)], fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        # Separation deflector cone + dual collection vials with varied fill meniscus
        els.append(polygon([(55.0, 91.0), (47.0, 99.0), (63.0, 99.0)], fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(rect(34.0, 96.0, 11.0, 14.0, rx=2.0, fill=WHITE, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        uf = 4.0 + sub * 1.6
        els.append(rect(35.0, 109.0 - uf, 9.0, uf, rx=1.0, fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(rect(65.0, 96.0, 11.0, 14.0, rx=2.0, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(rect(92.0, 44.0, 16.0, 34.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
    else:
        # Circadian RER (VCO2/VO2) light/dark cycle waveform panel below chamber
        els.append(rect(22.0, 88.0, 86.0, 22.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour"))
        # Dark-phase shaded band
        els.append(rect(58.0, 89.0, 32.0, 20.0, fill=g["tint"], stroke="none"))
        w1 = wave_pts(25.0, 105.0, 99.0, 6.0, 1.5, n=18, phase=sub * 0.7)
        w2 = wave_pts(25.0, 105.0, 99.0, 4.5, 1.5, n=18, phase=sub * 0.7 + 0.9)
        els.append(path(smooth_d(w1), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(smooth_d(w2), fill="none", stroke=r["stroke"], sw=1.15, dash="3 1.5", role="detail"))
        els.append(rect(92.0, 34.0, 16.0, 48.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
    return els


# 08. Implantable Osmotic Minipump & Wireless Telemetry Probe
def render_08_minipump_telemetry(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:osmotic_cutaway, 1:pump_brain_catheter, 2:wireless_ecg_telemetry, 3:rf_transponder, 4:optogenetic_ferrule
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Cylindrical implantable osmotic minipump longitudinal cutaway
        # Outer semi-permeable membrane casing
        els.append(rect(22.0, 44.0, 68.0, 40.0, rx=18.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        # Osmotic salt engine sleeve
        els.append(rect(27.0, 49.0, 56.0, 30.0, rx=13.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
        # Inner collapsible impermeable drug reservoir (fill varies monotonically with sub)
        res_w = 24.0 + sub * 5.0
        els.append(rect(33.0, 55.0, res_w, 18.0, rx=8.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Stainless flow moderator flange, delivery portal & released solute droplets
        els.append(rect(86.0, 56.0, 14.0, 16.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(line(52.0, 64.0, 106.0, 64.0, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(circle(106.0, 64.0, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(circle(102.0, 52.0, 1.6, fill=q["base"], stroke="none"))
        # Osmotic water influx arrows across outer shell
        els.append(path(
            arrow_d(46.0, 30.0, 46.0, 42.0, head=2.6) + " " + arrow_d(66.0, 30.0, 66.0, 42.0, head=2.6) + " "
            + arrow_d(46.0, 98.0, 46.0, 86.0, head=2.6) + " " + arrow_d(66.0, 98.0, 66.0, 86.0, head=2.6),
            fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.1, role="detail",
        ))
    elif mode == 1:
        # Subcutaneous osmotic pump connected via coiled catheter to brain cannula
        els.append(rect(20.0, 62.0, 34.0, 22.0, rx=10.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(26.0, 67.0, 20.0, 12.0, rx=5.0, fill=p["base"], stroke="none"))
        els.append(rect(52.0, 69.0, 5.0, 8.0, rx=1.2, fill=g["base"], stroke=g["stroke"], sw=1.0, role="detail"))
        # Flexible catheter tubing arching up to stereotaxic brain infusion kit
        arch_y = 32.0 + sub * 2.5
        els.append(path(f"M 57 73 C 70 73 66 {fmt(arch_y)} 88 {fmt(arch_y)} L 94 {fmt(arch_y)}", fill="none", stroke=q["stroke"], sw=1.4, role="contour"))
        # Brain infusion L-cannula & pedestal
        els.append(rect(88.0, arch_y - 4.0, 14.0, 10.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(line(95.0, arch_y + 6.0, 95.0, 82.0, stroke=r["stroke"], sw=1.45, role="contour"))
        # Target brain parenchyma region + diffusion halo
        els.append(ellipse(95.0, 86.0, 13.0, 10.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.2, role="detail"))
        els.append(circle(95.0, 82.0, 3.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(95.0, 82.0, 7.2, stroke=r["base"], sw=0.9, dash="2 1.5"))
    elif mode == 2:
        # Implantable wireless telemetry capsule with twin helical biopotential leads + RF waves
        els.append(rect(24.0, 46.0, 38.0, 36.0, rx=14.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        # Internal battery & micro-coil
        els.append(circle(43.0, 64.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(43.0, 64.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Twin coiled biopotential sensor leads (ECG/EEG/BP)
        lead1 = wave_pts(62.0, 104.0, 54.0 - sub * 2.4, 3.2, 4.0, n=20, phase=sub * 0.5)
        lead2 = wave_pts(62.0, 104.0, 74.0 + sub * 2.4, 3.2, 4.0, n=20, phase=1.5 + sub * 0.5)
        els.append(path(smooth_d(lead1), fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(path(smooth_d(lead2), fill="none", stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(circle(104.0, 54.0 - sub * 2.4, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(circle(104.0, 74.0 + sub * 2.4, 3.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        # Wireless RF emission arcs above capsule
        for k in range(3):
            rr = 7.0 + k * 5.0
            els.append(path(f"M {fmt(43 - rr * 0.7)} {fmt(42 - rr * 0.6)} A {fmt(rr)} {fmt(rr)} 0 0 1 {fmt(43 + rr * 0.7)} {fmt(42 - rr * 0.6)}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == 3:
        # Subcutaneous RFID glass-encapsulated temperature/activity microchip transponder
        els.append(rect(22.0, 52.0, 84.0, 24.0, rx=12.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(28.0, 59.0, 34.0, 10.0, rx=3.0, fill=g["tint"], stroke=g["shade"], sw=0.95, role="detail"))
        # Ferrite antenna coil windings on left (4..8 distinct windings by sub)
        coils = [f"M {fmt(31 + k * 4.0)} 56 L {fmt(31 + k * 4.0)} 72" for k in range(4 + sub)]
        els.append(path(" ".join(coils), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        # Silicon ASIC die & bond wires on right
        els.append(rect(72.0, 58.0, 18.0, 12.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(line(62.0, 64.0, 72.0, 64.0, stroke=g["stroke"], sw=1.1, role="detail"))
        # RF interrogation arcs top & bottom
        for k in range(2):
            off = 10.0 + k * 6.5
            els.append(path(f"M 46 {fmt(48 - off)} Q 64 {fmt(40 - off)} 82 {fmt(48 - off)}", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
            els.append(path(f"M 46 {fmt(80 + off)} Q 64 {fmt(88 + off)} 82 {fmt(80 + off)}", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    else:
        # Implantable optical fiber ferrule & cranial headcap with light cone
        els.append(rect(54.0, 20.0, 20.0, 26.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(58.0, 24.0, 12.0, 6.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Dental cement cranial headcap dome + skull bone plate
        els.append(path("M 36 58 Q 64 42 92 58 L 92 64 L 36 64 Z", fill=TISSUE_DARK, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(24.0, 64.0, 104.0, 64.0, stroke=g["stroke"], sw=1.25, role="detail"))
        # Optical fiber descending into brain tissue
        depth = 84.0 + sub * 2.5
        els.append(rect(61.5, 46.0, 5.0, depth - 46.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # ChR2 / blue-or-amber optogenetic illumination cone at fiber tip
        els.append(polygon([(62.0, depth), (66.0, depth), (79.0, 106.0), (49.0, 106.0)], fill=q["tint"], stroke=q["base"], sw=1.05, role="detail"))
        # Illuminated neuron somas inside cone + anchor screws
        els.append(path(circles_d([(58.0, 99.0), (65.0, 101.0), (71.0, 98.0)], 2.2), fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(path(circles_d([(44.0, 60.0), (84.0, 60.0)], 2.0), fill=g["base"], stroke=g["stroke"], sw=0.85, role="detail"))
    return els


# ===========================================================================
# GROUP B: NON-MAMMALIAN MODEL ORGANISMS & INVERTEBRATE SYSTEMS (09-16)
# ===========================================================================

# 09. Zebrafish (Danio rerio) Adult Anatomy & Caudal Fin Regeneration
def render_09_zebrafish_adult(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:wildtype_striped, 1:caudal_fin_regen, 2:lateral_line_neuromasts, 3:transparent_casper_viscera, 4:vascular_trunk_zoom
    sub = idx % 5
    els: List[str] = []

    if mode == 4:
        # Dorsal-ventral trunk transgenic vascular plexus (dorsal aorta, cardinal vein, intersegmental vessels)
        els.append(rect(18.0, 34.0, 92.0, 60.0, rx=10.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.4, role="contour"))
        # Dorsal longitudinal anastomotic vessel (DLAV)
        els.append(line(22.0, 44.0, 106.0, 44.0, stroke=q["stroke"], sw=1.4, role="contour"))
        # Dorsal aorta (DA) & posterior cardinal vein (PCV)
        els.append(line(22.0, 74.0, 106.0, 74.0, stroke=r["stroke"], sw=1.6, role="contour"))
        els.append(line(22.0, 82.0, 106.0, 82.0, stroke=PALETTES["slate_blue"]["stroke"], sw=1.6, role="contour"))
        # Chevron intersegmental vessels (ISVs) sprouting dorsally (5..9 unique by sub)
        n_isv = 5 + sub
        isv_cmds = []
        tips = []
        for k in range(n_isv):
            ix = 26.0 + k * (76.0 / max(1, n_isv - 1))
            isv_cmds.append(f"M {fmt(ix)} 74 L {fmt(ix - 3.5)} 59 L {fmt(ix)} 44")
            tips.append((ix, 44.0))
        els.append(path(" ".join(isv_cmds), fill="none", stroke=q["base"], sw=1.3, role="contour"))
        els.append(path(circles_d(tips, 1.8), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        # Notochord dashed band & dorsal neural tube
        els.append(rect(22.0, 64.0, 84.0, 7.0, rx=2.0, fill=WHITE, stroke=g["shade"], sw=0.95, role="detail"))
        els.append(rect(22.0, 50.0, 84.0, 6.0, rx=2.0, fill=p["tint"], stroke=p["base"], sw=0.9, role="detail"))
        els.append(path(arrow_d(28.0, 74.0, 48.0, 74.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        return els

    # Adult lateral Danio rerio fuselage (head right, forked caudal fin left)
    bend = (sub - 2) * 2.4
    # Dorsal, anal, pelvic fins
    els.append(polygon([(52.0, 50.0), (42.0, 35.0 + bend), (64.0, 45.0)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(polygon([(48.0, 76.0), (38.0, 88.0 - bend), (60.0, 79.0)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Forked caudal fin (or amputated regenerating fin in mode 1)
    if mode == 1:
        # Stump + amputation plane + regenerating translucent blastema rays
        els.append(polygon([(34.0, 58.0), (26.0, 48.0), (26.0, 78.0), (34.0, 69.0)], fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(26.0, 44.0, 26.0, 84.0, stroke=r["stroke"], sw=1.3, dash="3 2", role="detail"))
        reg_w = 5.0 + sub * 1.8
        els.append(polygon([(26.0, 50.0), (cl(26.0 - reg_w), 46.0), (cl(26.0 - reg_w * 0.6), 63.0), (cl(26.0 - reg_w), 80.0), (26.0, 76.0)], fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
    else:
        els.append(polygon([(35.0, 58.0), (18.0, 42.0 + bend), (25.0, 64.0), (18.0, 85.0 - bend), (35.0, 69.0)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Fusiform fish body
    body_fill = WHITE if mode == 3 else p["tint"]
    els.append(path(
        f"M 34 60 C 46 47 72 45 94 55 C 104 59 109 63 108 66 C 106 71 94 78 72 80 C 52 81 42 74 34 68 Z",
        fill=body_fill, stroke=p["stroke"], sw=1.5, role="contour",
    ))
    # Operculum gill curve & eye
    els.append(path("M 86 55 Q 81 65 86 76", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(circle(97.0, 62.0, 3.6, fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(circle(97.8, 62.0, 1.7, fill=p["stroke"], stroke="none"))

    if mode in (0, 1):
        # Iconic horizontal Danio longitudinal stripes
        n_st = 3 + (sub % 2)
        st_cmds = []
        for k in range(n_st):
            sy = 57.0 + k * 5.2
            st_cmds.append(f"M 36 {fmt(sy)} Q 62 {fmt(sy - 1.5)} 83 {fmt(sy)}")
        els.append(path(" ".join(st_cmds), fill="none", stroke=p["shade"], sw=1.35, role="detail"))
    elif mode == 2:
        # Lateral line neuromast sensory rosettes along trunk + supraorbital head line
        nm = [(40.0 + k * 8.5, 62.0 + math.sin(k * 0.7 + sub) * 1.6) for k in range(6)]
        els.append(path(smooth_d(nm), fill="none", stroke=q["base"], sw=0.95, dash="2 2", role="detail"))
        els.append(path(circles_d(nm, 2.1), fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
    elif mode == 3:
        # Transparent casper mutant showing bilobed swim bladder, heart, and gut coil
        els.append(ellipse(63.0, 60.0, 7.0, 3.8, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(74.0, 61.0, 5.5, 3.4, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(circle(82.0, 70.0, 3.4, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(path("M 78 72 Q 66 76 54 73", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="detail"))
    return els


# 10. Zebrafish Developmental Stages (1-cell -> Shield -> 24 hpf -> 48 hpf -> 5 dpf)
def render_10_zebrafish_embryo(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:1cell_cleavage, 1:shield_epiboly, 2:24hpf_somites, 3:48hpf_hatching, 4:5dpf_larva
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Chorion sphere enclosing spherical yolk + 1-to-8 cell blastodisc cap at animal pole
        els.append(circle(64.0, 64.0, 44.0, fill=WHITE, stroke=g["base"], sw=1.25, role="contour"))
        els.append(dashed_circle(64.0, 64.0, 39.0, stroke=g["base"], sw=0.85, dash="3 2.5"))
        els.append(circle(64.0, 72.0, 26.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4, role="contour"))
        n_cells = [1, 2, 4, 6, 8][sub]
        if n_cells == 1:
            els.append(ellipse(64.0, 44.0, 15.0, 10.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(64.0, 44.0, 4.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        else:
            span = 26.0
            for k in range(n_cells):
                cx_c = 64.0 - span * 0.5 + (k + 0.5) * (span / n_cells)
                cy_c = 45.0 - 4.0 * math.sin(math.pi * (k + 0.5) / n_cells)
                els.append(circle(cx_c, cy_c, max(3.5, 11.0 / math.sqrt(n_cells)), fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Yolk syncytial layer & cytoplasmic streaming arrows upward into blastodisc
        els.append(path("M 44 56 Q 64 60 84 56", fill="none", stroke=PALETTES["muted_ochre"]["shade"], sw=1.1, role="detail"))
        els.append(path(circles_d([(54.0, 74.0), (64.0, 78.0), (74.0, 74.0)], 2.2), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(path(arrow_d(56.0, 76.0, 58.0, 56.0, head=2.4) + " " + arrow_d(72.0, 76.0, 70.0, 56.0, head=2.4), fill="none", stroke=q["stroke"], sw=1.0, role="detail"))
    elif mode == 1:
        # 50%-75% Epiboly & embryonic shield dorsal organizer stage
        els.append(circle(64.0, 64.0, 43.0, fill=WHITE, stroke=g["base"], sw=1.15, role="contour"))
        els.append(circle(64.0, 66.0, 28.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        ep_y = 60.0 + sub * 3.5
        els.append(path(
            f"M 36 {fmt(ep_y)} A 28 28 0 0 1 92 {fmt(ep_y)} Q 64 {fmt(ep_y + 5)} 36 {fmt(ep_y)} Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour",
        ))
        # Germ ring margin band + yolk syncytial nuclei + thickened dorsal embryonic shield
        els.append(path(f"M 36 {fmt(ep_y)} Q 64 {fmt(ep_y + 5)} 92 {fmt(ep_y)}", fill="none", stroke=p["stroke"], sw=1.5, role="detail"))
        els.append(path(circles_d([(48.0, ep_y + 5.0), (64.0, ep_y + 7.0), (80.0, ep_y + 5.0)], 1.6), fill=PALETTES["muted_ochre"]["stroke"], stroke="none"))
        els.append(ellipse(88.0, ep_y - 3.0, 5.5, 8.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(circle(88.0, ep_y - 3.0, 2.2, fill=r["tint"], stroke="none"))
        els.append(path(arrow_d(46.0, 50.0, 42.0, ep_y + 6.0, head=2.6) + " " + arrow_d(82.0, 50.0, 86.0, ep_y + 6.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # 24 hpf pharyngula curved embryo wrapping around spherical yolk with chevron somites
        els.append(circle(64.0, 64.0, 44.0, fill=WHITE, stroke=g["base"], sw=1.15, role="contour"))
        els.append(circle(62.0, 69.0, 19.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        els.append(path(
            f"M 84 62 C 88 44 74 30 56 32 C 36 34 26 52 28 70 C 30 88 46 98 66 {fmt(96 - sub * 1.5)} "
            f"L 65 {fmt(90 - sub * 1.5)} C 49 91 37 82 36 68 C 35 54 44 42 58 41 C 70 40 78 50 76 62 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        els.append(circle(81.0, 54.0, 4.2, fill=p["stroke"], stroke=WHITE, sw=0.95, role="detail"))
        els.append(circle(81.0, 54.0, 1.5, fill=WHITE, stroke="none"))
        els.append(circle(72.0, 41.0, 2.4, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(74.0, 62.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        n_s = 6 + sub
        som = []
        for k in range(n_s):
            a = math.radians(115.0 + k * (135.0 / max(1, n_s - 1)))
            x1, y1 = 58.0 + 22.0 * math.cos(a), 64.0 + 23.0 * math.sin(a)
            x2, y2 = 58.0 + 27.5 * math.cos(a), 64.0 + 28.5 * math.sin(a)
            som.append(f"M {fmt(cl(x1))} {fmt(cl(y1))} L {fmt(cl(x2))} {fmt(cl(y2))}")
        els.append(path(" ".join(som), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    elif mode == 3:
        # 48 hpf hatching-stage straightened embryo with yolk sac + protruding beating heart
        els.append(path(
            f"M 18 66 L 78 54 C 92 50 104 54 106 62 C 107 69 98 74 86 73 L 18 70 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        els.append(ellipse(76.0, 77.0, 15.0 - sub * 0.8, 10.5 - sub * 0.4, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        els.append(path("M 64 73 L 40 72 L 42 75 L 64 78 Z", fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="detail"))
        els.append(circle(98.0, 61.0, 4.2, fill=p["stroke"], stroke=WHITE, sw=0.95, role="detail"))
        els.append(circle(98.5, 61.0, 1.5, fill=WHITE, stroke="none"))
        els.append(circle(89.0, 72.0, 3.2 + sub * 0.35, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(circle(88.0, 58.0, 2.0, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(line(22.0, 66.0, 84.0, 61.0, stroke=p["shade"], sw=1.0, dash="2.5 2", role="detail"))
        mels = [(28.0 + k * 8.0, 59.0 - k * 0.5, 1.4) for k in range(4 + sub)]
        els.append(path(dots_d(mels), fill=g["stroke"], stroke="none"))
    else:
        # 5 dpf free-swimming zebrafish larva (inflated swim bladder, jaw, pectoral fins, fin fold)
        els.append(path(
            "M 20 64 C 24 50 48 48 76 52 L 76 76 C 48 80 24 78 20 64 Z",
            fill=WHITE, stroke=g["base"], sw=1.05, role="detail",
        ))
        els.append(path(
            f"M 22 64 L 78 55 C 90 52 104 54 108 61 C 109 66 102 72 90 72 L 76 71 L 22 66 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        els.append(ellipse(72.0 + sub * 2.0, 64.0, 6.2 + sub * 0.9, 3.8, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(circle(99.0, 60.0, 4.4, fill=p["stroke"], stroke=WHITE, sw=0.95, role="detail"))
        els.append(circle(99.5, 60.0, 1.6, fill=WHITE, stroke="none"))
        els.append(circle(89.0, 59.0, 2.1, fill=WHITE, stroke=g["stroke"], sw=0.9, role="detail"))
        els.append(polygon([(86.0, 68.0), (77.0 + sub * 1.8, 79.0 + sub * 1.2), (89.0, 77.0)], fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(52.0, 69.0, 82.0, 69.0, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="detail"))
        els.append(line(26.0, 64.0, 74.0, 62.0, stroke=p["shade"], sw=0.95, dash="2.5 2", role="detail"))
    return els


# 11. Drosophila melanogaster Life Cycle
def render_11_drosophila_lifecycle(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:egg_dorsal_appendages, 1:3rd_instar_larva, 2:puparium, 3:adult_fruit_fly, 4:circular_4stage_cycle
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Chorionated Drosophila egg with twin anterior dorsal respiratory appendages & micropyle
        els.append(ellipse(66.0, 66.0, 32.0, 16.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(66.0, 66.0, 27.0, 12.0, fill=WHITE, stroke=p["base"], sw=0.95, role="detail"))
        spread = 8.0 + sub * 2.2
        els.append(path(f"M 38 58 Q 28 {fmt(50 - spread)} 20 {fmt(46 - spread * 0.5)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 38 62 Q 26 {fmt(56 - spread * 0.4)} 18 {fmt(56 - spread * 0.2)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(34.0, 65.0), (28.0, 68.0), (35.0, 70.0)], fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        nuc = [(46.0 + k * 8.0, 56.0 + (k % 2) * 1.5, 1.5) for k in range(6)] + [(46.0 + k * 8.0, 76.0 - (k % 2) * 1.5, 1.5) for k in range(6)]
        els.append(path(dots_d(nuc), fill=p["base"], stroke="none"))
        # Posterior pole-plasm germ cells & anterior Bicoid gradient arc
        els.append(path(circles_d([(93.0, 63.0), (94.0, 66.0), (93.0, 69.0)], 1.6), fill=r["base"], stroke="none"))
        els.append(line(42.0, 66.0, 86.0, 66.0, stroke=q["base"], sw=0.95, dash="3 2", role="detail"))
    elif mode == 1:
        # Segmented 3rd-instar crawling Drosophila larva with dark mouth hooks & posterior spiracles
        arch = (sub - 2) * 3.6
        els.append(path(
            f"M 21 68 C 30 {fmt(46 + arch)} 66 {fmt(44 + arch)} 99 54 C 105 58 105 74 99 79 C 66 {fmt(86 + arch)} 30 {fmt(84 + arch)} 21 68 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        seg_cmds = []
        for k in range(8):
            sx = 31.0 + k * 8.2
            seg_cmds.append(f"M {fmt(sx)} {fmt(51 + arch * 0.6)} Q {fmt(sx + 2.5)} {fmt(66 + arch * 0.6)} {fmt(sx)} {fmt(81 + arch * 0.6)}")
        els.append(path(" ".join(seg_cmds), fill="none", stroke=g["shade"], sw=1.0, role="detail"))
        els.append(path("M 26 66 L 19 69 M 26 69 L 20 74", fill="none", stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(path("M 101 60 L 109 56 M 101 73 L 109 77", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.5, role="contour"))
        # Dorsal tracheal trunks, CNS brain lobes, and salivary gland pair
        els.append(line(28.0, 59.0 + arch * 0.5, 99.0, 59.0, stroke=p["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(line(28.0, 73.0 + arch * 0.5, 99.0, 73.0, stroke=p["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(circle(36.0, 66.0 + arch * 0.4, 3.6, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(49.0, 66.0 + arch * 0.5, 7.0, 3.2, fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif mode == 2:
        # Barrel-shaped brown puparium with anterior operculum spiracles & developing wing pads
        els.append(ellipse(64.0, 64.0, 22.0, 38.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.5, role="contour"))
        els.append(path("M 56 28 L 51 20 M 72 28 L 77 20 M 58 100 L 55 107 M 70 100 L 73 107", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        # Operculum seam arc + pharate adult compound eyes & folded wing pads (varied monotonically by sub)
        els.append(path("M 48 36 Q 64 32 80 36", fill="none", stroke=PALETTES["muted_ochre"]["shade"], sw=1.05, dash="2.5 1.5", role="detail"))
        er = 3.2 + sub * 0.4
        els.append(circle(56.0, 44.0, er, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(circle(72.0, 44.0, er, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        wl = 10.0 + sub * 1.4
        els.append(ellipse(51.0, 64.0, 4.8, wl, fill=p["tint"], stroke=p["stroke"], sw=1.05, transform="rotate(10 51 64)", role="detail"))
        els.append(ellipse(77.0, 64.0, 4.8, wl, fill=p["tint"], stroke=p["stroke"], sw=1.05, transform="rotate(-10 77 64)", role="detail"))
        bands = [f"M 47 {fmt(74 + k * 5.2)} L 81 {fmt(74 + k * 5.2)}" for k in range(3 + (sub % 3))]
        els.append(path(" ".join(bands), fill="none", stroke=PALETTES["muted_ochre"]["shade"], sw=1.0, role="detail"))
    elif mode == 3:
        # Adult Drosophila melanogaster dorsal silhouette (compound red eyes, thorax, striped abdomen, venated wings)
        w_ang = 20.0 + sub * 6.0
        # Spread translucent wings with longitudinal L2-L5 wing veins rotating with wing spread
        els.append(ellipse(42.0, 68.0, 12.0, 26.0, fill=WHITE, stroke=g["stroke"], sw=1.25, transform=f"rotate({fmt(w_ang)} 42 68)", role="contour"))
        els.append(ellipse(86.0, 68.0, 12.0, 26.0, fill=WHITE, stroke=g["stroke"], sw=1.25, transform=f"rotate({fmt(-w_ang)} 86 68)", role="contour"))
        # Wing longitudinal vein lines tracking wing spread angle
        rad_w = math.radians(w_ang)
        vx_off = 22.0 * math.sin(rad_w)
        vy_off = 22.0 * math.cos(rad_w)
        els.append(line(54.0, 56.0, cl(42.0 - vx_off), cl(68.0 + vy_off), stroke=g["base"], sw=0.9, role="detail"))
        els.append(line(74.0, 56.0, cl(86.0 + vx_off), cl(68.0 + vy_off), stroke=g["base"], sw=0.9, role="detail"))
        # Head + bright compound eyes (terracotta)
        els.append(ellipse(64.0, 33.0, 8.5, 6.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(55.5, 33.0, 4.2, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
        els.append(ellipse(72.5, 33.0, 4.2, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
        # Thorax + striped tergite abdomen
        els.append(ellipse(64.0, 50.0, 11.5, 13.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0, 78.0, 10.5, 18.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4, role="contour"))
        terg = [f"M 54.5 {fmt(68 + k * 5.2)} L 73.5 {fmt(68 + k * 5.2)}" for k in range(4)]
        els.append(path(" ".join(terg), fill="none", stroke=g["stroke"], sw=1.35, role="detail"))
        # Six jointed legs
        legs = "M 54 44 L 40 36 M 74 44 L 88 36 M 53 54 L 38 56 M 75 54 L 90 56 M 55 62 L 44 82 M 73 62 L 84 82"
        els.append(path(legs, fill="none", stroke=g["stroke"], sw=1.15, role="detail"))
    else:
        # Circular 4-stage holometabolous life cycle diagram (Egg -> Larva -> Pupa -> Adult)
        els.append(dashed_circle(64.0, 64.0, 34.0, stroke=g["base"], sw=1.2, dash="4 3"))
        rot = sub * 15.0
        stages = [(-90.0, p), (0.0, q), (90.0, PALETTES["muted_ochre"]), (180.0, r)]
        for k, (ang0, sp_pal) in enumerate(stages):
            a = math.radians(ang0 + rot)
            sx, sy = cl(64.0 + 34.0 * math.cos(a), 26.0, 102.0), cl(64.0 + 34.0 * math.sin(a), 26.0, 102.0)
            els.append(circle(sx, sy, 12.0, fill=sp_pal["tint"], stroke=sp_pal["stroke"], sw=1.3, role="contour"))
            if k == 0:
                els.append(ellipse(sx, sy, 6.0, 3.2, fill=WHITE, stroke=sp_pal["stroke"], sw=1.0, role="detail"))
            elif k == 1:
                els.append(path(f"M {fmt(sx - 6)} {fmt(sy + 2)} Q {fmt(sx)} {fmt(sy - 4)} {fmt(sx + 6)} {fmt(sy + 2)}", fill="none", stroke=sp_pal["stroke"], sw=1.6, role="detail"))
            elif k == 2:
                els.append(ellipse(sx, sy, 4.2, 6.5, fill=sp_pal["base"], stroke=sp_pal["stroke"], sw=1.0, role="detail"))
            else:
                els.append(ellipse(sx, sy, 3.5, 5.5, fill=sp_pal["base"], stroke=sp_pal["stroke"], sw=1.0, role="detail"))
                els.append(path(f"M {fmt(sx - 2)} {fmt(sy - 1)} L {fmt(sx - 7)} {fmt(sy + 4)} M {fmt(sx + 2)} {fmt(sy - 1)} L {fmt(sx + 7)} {fmt(sy + 4)}", fill="none", stroke=sp_pal["stroke"], sw=1.1, role="detail"))
            # Connecting clockwise arrow
            a_arr = math.radians(ang0 + 45.0 + rot)
            ax1, ay1 = cl(64.0 + 34.0 * math.cos(a_arr - 0.18)), cl(64.0 + 34.0 * math.sin(a_arr - 0.18))
            ax2, ay2 = cl(64.0 + 34.0 * math.cos(a_arr + 0.18)), cl(64.0 + 34.0 * math.sin(a_arr + 0.18))
            els.append(path(arrow_d(ax1, ay1, ax2, ay2, head=2.6), fill="none", stroke=g["stroke"], sw=1.2, role="detail"))
    return els


# 12. Drosophila Imaginal Discs & Polytene Salivary Chromosomes
def render_12_imaginal_polytene(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:wing_imaginal_disc, 1:eye_antennal_disc, 2:leg_imaginal_disc, 3:polytene_chromosome, 4:karyotype_balancers
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Wing imaginal disc (tear-drop notum + hinge epithelial folds + oval wing pouch + A/P & D/V axes)
        els.append(path(
            "M 64 20 C 82 22 92 42 94 64 C 96 88 82 106 64 106 C 46 106 32 88 34 64 C 36 42 46 22 64 20 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Central oval wing pouch (Dpp/Wg morphogen domain)
        els.append(ellipse(64.0, 76.0, 21.0, 17.5, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        # Concentric hinge epithelial folds above pouch (3 folds) + peripodial stalk
        for k in range(3):
            fy = 44.0 + k * 6.0
            els.append(path(f"M {fmt(41 + k * 2)} {fmt(fy)} Q 64 {fmt(fy + 6)} {fmt(87 - k * 2)} {fmt(fy)}", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        # Orthogonal A/P (vertical Engrailed/Hh) & D/V (horizontal Wingless) compartment boundaries
        ap_x = 64.0 + (sub - 2) * 2.2
        els.append(line(ap_x, 22.0, ap_x, 104.0, stroke=r["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(line(43.0, 76.0, 85.0, 76.0, stroke=p["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(circle(ap_x, 76.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(ellipse(64.0, 30.0, 8.0, 4.5, fill=WHITE, stroke=p["base"], sw=0.95, role="detail"))
    elif mode == 1:
        # Eye-antennal imaginal disc (twin bilobed disc with advancing morphogenetic furrow & ommatidia)
        els.append(ellipse(38.0, 64.0, 18.0, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(38.0, 64.0, 9.0, fill=WHITE, stroke=p["shade"], sw=1.05, role="detail"))
        els.append(circle(38.0, 64.0, 4.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(80.0, 64.0, 28.0, 30.0, fill=q["tint"], stroke=q["stroke"], sw=1.45, role="contour"))
        # Optic stalk exiting posteriorly on right
        els.append(rect(105.0, 60.0, 6.0, 8.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        fx = 68.0 + sub * 3.8
        els.append(path(f"M {fmt(fx)} 37 Q {fmt(fx - 5)} 64 {fmt(fx)} 91", fill="none", stroke=r["stroke"], sw=1.5, role="contour"))
        els.append(path(arrow_d(fx + 5.0, 44.0, fx - 6.0, 44.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        omm = []
        for col in range(3):
            ox = fx + 6.5 + col * 7.2
            if ox > 103.0:
                continue
            for rw in range(-2, 3):
                oy = 64.0 + rw * 8.5 + (col % 2) * 3.5
                if (ox - 80.0) ** 2 / 650.0 + (oy - 64.0) ** 2 / 750.0 < 0.88:
                    omm.append((ox, oy))
        if omm:
            els.append(path(circles_d(omm, 2.2), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 2:
        # Leg imaginal disc concentric telescoping tarsal/tibia/femur rings
        radii = [40.0, 31.0, 22.0, 13.5, 6.0]
        fills = [p["tint"], WHITE, q["tint"], WHITE, r["base"]]
        for k, (rr, fl) in enumerate(zip(radii, fills)):
            els.append(circle(64.0, 64.0, rr - sub * 0.4, fill=fl, stroke=p["stroke"] if k < 4 else r["stroke"], sw=1.3 if k == 0 else 1.1, role="contour" if k == 0 else "detail"))
        ang_w = math.radians(90.0 + (sub - 2) * 10.0)
        els.append(line(64.0, 64.0, cl(64.0 + 39.0 * math.cos(ang_w)), cl(64.0 + 39.0 * math.sin(ang_w)), stroke=r["stroke"], sw=1.35, role="detail"))
        els.append(line(64.0, 64.0, cl(64.0 - 39.0 * math.cos(ang_w)), cl(64.0 - 39.0 * math.sin(ang_w)), stroke=q["stroke"], sw=1.35, role="detail"))
        els.append(circle(64.0, 64.0, 2.2, fill=WHITE, stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        # Giant banded polytene salivary chromosome arms radiating from chromocenter with transcription puffs
        els.append(circle(64.0, 64.0, 8.5, fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))
        arm_angles = [-145.0, -55.0, 15.0, 105.0, 165.0]
        for k, a0 in enumerate(arm_angles):
            a = math.radians(a0 + sub * 8.0)
            ax1, ay1 = 64.0 + 8.0 * math.cos(a), 64.0 + 8.0 * math.sin(a)
            ax2, ay2 = cl(64.0 + 42.0 * math.cos(a), 20.0, 108.0), cl(64.0 + 42.0 * math.sin(a), 20.0, 108.0)
            mx, my = cl(64.0 + 25.0 * math.cos(a + 0.16)), cl(64.0 + 25.0 * math.sin(a + 0.16))
            col = p["stroke"] if k % 2 == 0 else q["stroke"]
            els.append(path(f"M {fmt(ax1)} {fmt(ay1)} Q {fmt(mx)} {fmt(my)} {fmt(ax2)} {fmt(ay2)}", fill="none", stroke=col, sw=1.65, role="contour"))
            # Transverse polytene banding ticks along arm
            nx, ny = -math.sin(a), math.cos(a)
            ticks = []
            for t in (0.35, 0.55, 0.78):
                tx = ax1 + t * (ax2 - ax1)
                ty = ay1 + t * (ay2 - ay1)
                ticks.append(f"M {fmt(cl(tx - 3.0 * nx))} {fmt(cl(ty - 3.0 * ny))} L {fmt(cl(tx + 3.0 * nx))} {fmt(cl(ty + 3.0 * ny))}")
            els.append(path(" ".join(ticks), fill="none", stroke=g["stroke"], sw=1.0, role="detail"))
            if k == (sub % 5):
                # Active ecdysone transcription puff bulge
                els.append(circle(mx, my, 5.2, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
    else:
        # Drosophila 4-chromosome karyotype (X, II, III metacentric + dot IV) & inversion balancer loop
        els.append(rect(24.0, 32.0, 8.0, 48.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(28.0, 74.0, 2.2, fill=p["base"], stroke="none"))
        els.append(path("M 46 34 L 54 64 L 62 34 M 46 92 L 54 64 L 62 92", fill="none", stroke=q["stroke"], sw=1.6, role="contour"))
        els.append(circle(54.0, 64.0, 3.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(path("M 74 32 L 82 64 L 90 32 M 74 94 L 82 64 L 90 94", fill="none", stroke=r["stroke"], sw=1.6, role="contour"))
        els.append(circle(82.0, 64.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(path(circles_d([(101.0, 58.0), (101.0, 68.0)], 3.2), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="contour"))
        # Inversion balancer pairing loop highlight shifted by sub
        lx = 54.0 if sub % 2 == 0 else 82.0
        els.append(dashed_circle(lx, 46.0 + sub * 3.8, 9.0, stroke=p["stroke"], sw=1.1, dash="2.5 1.5"))
    return els


# 13. Caenorhabditis elegans Hermaphrodite Anatomy & Life Stages
def render_13_celegans(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:adult_hermaphrodite, 1:pharynx_pumping_zoom, 2:dauer_larva, 3:locomotion_omega_track, 4:embryo_cleavage_pretzel
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Full sinusoidal C. elegans adult hermaphrodite showing pharynx, reflexed U-gonads, oocytes & vulva
        amp = 15.0 + (sub - 2) * 2.4
        spine = wave_pts(20.0, 108.0, 64.0, amp, 0.90, n=24, phase=sub * 0.45)
        upper = [(x, cl(y - 8.2 * math.sin(math.pi * i / 24.0))) for i, (x, y) in enumerate(spine)]
        lower = [(x, cl(y + 8.2 * math.sin(math.pi * i / 24.0))) for i, (x, y) in enumerate(spine)]
        els.append(path(smooth_d(upper + list(reversed(lower)), closed=True), fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        # Anterior bilobed muscular pharynx (left)
        els.append(circle(31.0, spine[4][1], 2.8, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(circle(39.0, spine[6][1], 3.4, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        # Reflexed anterior & posterior U-shaped gonad arms + developing oocytes
        els.append(path(f"M 46 {fmt(spine[9][1] - 3)} L 60 {fmt(spine[12][1] - 3)} Q 63 {fmt(spine[12][1])} 60 {fmt(spine[12][1] + 3)} L 48 {fmt(spine[9][1] + 3)}", fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(f"M 84 {fmt(spine[17][1] - 3)} L 68 {fmt(spine[13][1] - 3)} Q 65 {fmt(spine[13][1])} 68 {fmt(spine[13][1] + 3)} L 82 {fmt(spine[17][1] + 3)}", fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        # Mid-body ventral vulva notch + eggs + nerve ring & tail spike
        vy = spine[12][1] + 8.2
        els.append(polygon([(61.0, cl(vy)), (64.0, cl(vy + 4.5)), (67.0, cl(vy))], fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(path(circles_d([(56.0, spine[11][1]), (64.0, spine[12][1]), (72.0, spine[14][1])], 2.0), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(line(35.0, cl(spine[5][1] - 5.0), 35.0, cl(spine[5][1] + 5.0), stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 1:
        # Closeup bilobed C. elegans muscular pharynx (procorpus, metacorpus, isthmus, terminal bulb grinder)
        els.append(path("M 18 44 L 110 44 M 18 84 L 110 84", fill="none", stroke=g["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(rect(22.0, 58.0, 22.0, 12.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(48.0, 64.0, 9.0 + sub * 1.1, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(57.0, 60.0, 22.0, 8.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(88.0, 64.0, 11.5 + sub * 1.4, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(20.0, 64.0, 86.0, 64.0, stroke=p["stroke"], sw=1.2, role="detail"))
        gr = 3.5 + sub * 1.65
        els.append(path(f"M {fmt(88 - gr)} 59 L 93 64 L {fmt(88 - gr)} 69 M 93 64 L 98 64", fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(path(arrow_d(88.0, 38.0 - sub * 0.8, 88.0, 47.0 - sub * 0.8, head=2.4) + " " + arrow_d(88.0, 90.0 + sub * 0.8, 88.0, 81.0 + sub * 0.8, head=2.4), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    elif mode == 2:
        # Arrested stress-resistant dauer larva (slender profile, sealed buccal plug, longitudinal lateral alae)
        els.append(path(
            f"M 20 64 C 36 {fmt(58 - sub * 1.2)} 92 {fmt(58 - sub * 1.2)} 108 64 C 92 {fmt(70 + sub * 1.2)} 36 {fmt(70 + sub * 1.2)} 20 64 Z",
            fill=q["tint"], stroke=q["stroke"], sw=1.5, role="contour",
        ))
        els.append(line(28.0, 61.5, 100.0, 61.5, stroke=q["shade"], sw=1.05, role="detail"))
        els.append(line(28.0, 66.5, 100.0, 66.5, stroke=q["shade"], sw=1.05, role="detail"))
        els.append(circle(21.5, 64.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(ellipse(33.0, 64.0, 5.0, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        drops = [(43.0 + k * 8.5, 64.0, 2.1) for k in range(4 + sub)]
        els.append(path(dots_d(drops), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        # Outer radial stress/diapause shield arc ticks
        els.append(path("M 42 46 Q 64 40 86 46", fill="none", stroke=q["base"], sw=1.0, dash="3 2", role="detail"))
        els.append(path("M 42 82 Q 64 88 86 82", fill="none", stroke=q["base"], sw=1.0, dash="3 2", role="detail"))
    elif mode == 3:
        # Agar plate crawling sinusoidal & omega-turn chemotaxis track
        els.append(circle(64.0, 64.0, 44.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(circle(64.0, 64.0, 40.0, fill=TISSUE_LIGHT, stroke=g["base"], sw=0.85, role="detail"))
        els.append(line(64.0, 22.0, 64.0, 106.0, stroke=g["base"], sw=0.85, dash="3 2", role="detail"))
        els.append(circle(89.0, 56.0, 6.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(dashed_circle(89.0, 56.0, 13.0, stroke=q["base"], sw=0.9, dash="2.5 2"))
        els.append(circle(36.0, 72.0, 4.0, fill=g["tint"], stroke=g["shade"], sw=0.95, role="detail"))
        tr = wave_pts(28.0, 82.0, 66.0 + (sub - 2) * 3.0, 7.5, 2.5, n=26, phase=sub * 0.7)
        els.append(path(smooth_d(tr), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(tr[-2][0], tr[-2][1], 5.5, 2.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
    else:
        # C. elegans oval chitinous eggshell: asymmetric P0->AB/P1 division or pretzel-stage larva
        els.append(ellipse(64.0, 64.0, 38.0, 24.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64.0, 64.0, 34.0, 20.5, fill=TISSUE_LIGHT, stroke=g["base"], sw=0.85, role="detail"))
        if sub < 3:
            els.append(circle(49.0, 64.0, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(78.0, 64.0, 11.8, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
            els.append(circle(49.0, 64.0, 4.2, fill=p["base"], stroke="none"))
            els.append(circle(78.0, 64.0, 3.4, fill=q["base"], stroke="none"))
            els.append(line(49.0, 64.0, 78.0, 64.0, stroke=g["shade"], sw=0.95, dash="2 2", role="detail"))
            pg = [(86.0, 57.0 + k * 3.2, 1.4) for k in range(3 + sub)]
            els.append(path(dots_d(pg), fill=r["base"], stroke="none"))
        else:
            # 3-fold pretzel larva coiled inside eggshell (distinct head/coil phase for sub 3 vs 4)
            dx = (sub - 3) * 4.5
            els.append(path(
                f"M {fmt(36 + dx)} 64 C 36 48 92 48 92 60 C 92 70 40 70 40 62 C 40 56 86 58 86 72 C 86 80 42 80 42 72",
                fill="none", stroke=p["stroke"], sw=1.65, role="contour",
            ))
            els.append(circle(36.0 + dx, 64.0, 3.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
            els.append(circle(48.0 + dx, 55.0, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
            els.append(circle(80.0 - dx, 72.0, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
            els.append(line(44.0, 64.0, 84.0, 64.0, stroke=p["base"], sw=0.95, dash="2 2", role="detail"))
            els.append(circle(92.0, 60.0, 2.0, fill=p["base"], stroke="none"))
    return els


# 14. Xenopus laevis Frog & Classical Embryology (Cleavage / Gastrula / Neurula)
def render_14_xenopus(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:adult_frog_dorsal, 1:cleavage_embryo, 2:gastrula_organizer, 3:neurula_folds, 4:swimming_tadpole
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Dorsal Xenopus laevis aquatic clawed frog silhouette with webbed hindfeet
        # Forelimbs reaching forward
        els.append(path("M 50 48 L 34 38 L 28 32 M 34 38 L 32 28 M 78 48 L 94 38 L 100 32 M 94 38 L 96 28", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Folded muscular hindlegs & webbed feet
        els.append(path("M 48 76 L 30 78 L 40 94 L 26 102 M 40 94 L 36 106 M 80 76 L 98 78 L 88 94 L 102 102 M 88 94 L 92 106", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(polygon([(26.0, 102.0), (40.0, 94.0), (36.0, 106.0)], fill=q["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(polygon([(102.0, 102.0), (88.0, 94.0), (92.0, 106.0)], fill=q["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Flattened pear-shaped dorsal torso + pointed snout
        els.append(path(
            "M 64 26 C 74 30 82 44 82 64 C 82 82 74 90 64 90 C 54 90 46 82 46 64 C 46 44 54 30 64 26 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Dorsal protruding eyes + lateral-line stitch marks (count varied 2..6 by sub)
        els.append(path(circles_d([(58.0, 36.0), (70.0, 36.0)], 2.4), fill=p["stroke"], stroke=WHITE, sw=0.85, role="detail"))
        els.append(line(64.0, 38.0, 64.0, 84.0, stroke=p["shade"], sw=0.95, dash="3 2", role="detail"))
        spots = [(56.0, 48.0 + k * 7.5, 2.0) for k in range(2 + sub)] + [(72.0, 50.0 + k * 7.5, 2.0) for k in range(2 + sub)]
        els.append(path(dots_d(spots), fill=p["base"], stroke="none"))
    elif mode == 1:
        # Holoblastic radial cleavage embryo (pigmented dark animal hemisphere + pale yolky vegetal pole)
        els.append(circle(64.0, 64.0, 40.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 24 64 A 40 40 0 0 1 104 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(dashed_circle(64.0, 64.0, 44.0, stroke=g["base"], sw=0.85, dash="3 2.5"))
        # Meridional & equatorial cleavage furrows (2-, 4-, 8-, 16-, 32-cell)
        els.append(line(64.0, 24.0, 64.0, 104.0, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(52.0, 44.0, 2.4, fill=p["base"], stroke="none"))
        els.append(circle(76.0, 44.0, 2.4, fill=p["base"], stroke="none"))
        els.append(path("M 28 64 Q 64 68 100 64", fill="none", stroke=p["shade"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(circle(64.0, 26.0, 2.0, fill=r["base"], stroke="none"))
        if sub >= 1:
            els.append(line(24.0, 58.0, 104.0, 58.0, stroke=p["stroke"], sw=1.25, role="contour"))
        if sub >= 2:
            els.append(path("M 42 29 Q 48 64 42 99 M 86 29 Q 80 64 86 99", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        if sub >= 3:
            els.append(line(26.0, 42.0, 102.0, 42.0, stroke=p["shade"], sw=1.0, role="detail"))
        if sub >= 4:
            els.append(line(28.0, 78.0, 100.0, 78.0, stroke=p["shade"], sw=1.0, role="detail"))
    elif mode == 2:
        # Gastrula sagittal cutaway: blastocoel, involuting dorsal blastopore lip (Spemann organizer) & archenteron
        els.append(circle(64.0, 64.0, 41.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 26 52 Q 64 24 102 52", fill="none", stroke=p["shade"], sw=1.3, role="detail"))
        els.append(ellipse(54.0, 48.0, 18.0, 12.0, fill=WHITE, stroke=p["base"], sw=1.15, role="detail"))
        depth = 18.0 + sub * 4.0
        els.append(path(
            f"M 101 70 C 90 66 78 58 {fmt(cl(84 - depth))} 58 C 76 62 84 72 99 76 Z",
            fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour",
        ))
        els.append(circle(95.0, 66.0, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(path(arrow_d(96.0, 52.0, 82.0, 62.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        # Vegetal endoderm yolk-plug cells & ventral lip marker
        els.append(path(circles_d([(56.0, 82.0), (68.0, 86.0), (78.0, 82.0)], 3.0), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
        els.append(circle(93.0, 78.0, 2.5, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        # Dorsal neurula: keyhole neural plate & elevating neural folds closing into neural tube
        els.append(ellipse(64.0, 64.0, 34.0, 42.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
        pinch = 4.0 + sub * 2.8
        els.append(path(
            f"M 64 28 C 82 28 84 44 74 52 C {fmt(74 - pinch)} 62 {fmt(72 - pinch)} 80 68 96 "
            f"L 60 96 C {fmt(56 + pinch)} 80 {fmt(54 + pinch)} 62 54 52 C 44 44 46 28 64 28 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        els.append(line(64.0, 34.0, 64.0, 94.0, stroke=p["shade"], sw=1.15, dash="3 2", role="detail"))
        els.append(path(arrow_d(38.0, 66.0, 50.0, 66.0, head=2.6) + " " + arrow_d(90.0, 66.0, 78.0, 66.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        # Anterior cement gland, blastopore slit & flanking neural crest ridge dots
        els.append(ellipse(64.0, 26.0, 5.5, 2.0, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(64.0, 99.0, 2.2, fill=g["stroke"], stroke="none"))
        els.append(path(circles_d([(51.0, 56.0), (77.0, 56.0), (52.0, 76.0), (76.0, 76.0)], 1.8), fill=r["base"], stroke="none"))
        els.append(ellipse(64.0, 38.0, 8.0, 5.0, fill=WHITE, stroke=p["base"], sw=0.9, role="detail"))
    else:
        # Swimming Xenopus tadpole with globular head, coiled gut, external gills & muscular myotome tail
        els.append(path("M 66 54 C 44 46 26 52 18 64 C 26 76 44 82 66 74 Z", fill=WHITE, stroke=g["base"], sw=1.1, role="detail"))
        els.append(path(
            f"M 22 64 L 66 57 C 78 46 100 48 106 60 C 109 68 102 78 86 79 C 74 80 68 74 66 70 L 22 65 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(82.0, 70.0, 6.2, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
        els.append(circle(82.0, 70.0, 2.8, fill=WHITE, stroke=q["base"], sw=0.9, role="detail"))
        els.append(circle(97.0, 59.0, 3.6, fill=p["stroke"], stroke=WHITE, sw=0.9, role="detail"))
        els.append(circle(97.5, 59.0, 1.4, fill=WHITE, stroke="none"))
        els.append(line(24.0, 64.0, 68.0, 63.0, stroke=p["shade"], sw=0.95, dash="2.5 2", role="detail"))
        # Chevron tail myotomes (3..7 unique by sub)
        m_cmds = [f"M {fmt(27 + k * 5.8)} 60 L {fmt(30 + k * 5.8)} 64 L {fmt(27 + k * 5.8)} 68" for k in range(3 + sub)]
        els.append(path(" ".join(m_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    return els


# 15. Chick (Gallus gallus) Hamburger-Hamilton Stages & CAM Vascular Assay
def render_15_chick_cam(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:hh4_primitive_streak, 1:hh20_curved_embryo, 2:windowed_egg_cam, 3:ex_ovo_cam_dish, 4:extraembryonic_membranes
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # HH4 Chick blastoderm: area opaca, pear-shaped area pellucida, primitive streak & Hensen's node
        els.append(circle(64.0, 64.0, 44.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        els.append(dashed_circle(64.0, 64.0, 37.0, stroke=PALETTES["muted_ochre"]["base"], sw=0.95, dash="3 2"))
        els.append(path(
            "M 64 32 C 80 32 88 46 84 64 C 81 80 72 94 64 94 C 56 94 47 80 44 64 C 40 46 48 32 64 32 Z",
            fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour",
        ))
        ny = 48.0 + (2 - sub) * 3.5
        els.append(line(64.0, 90.0, 64.0, ny, stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(circle(64.0, ny, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(circle(64.0, ny, 1.8, fill=WHITE, stroke="none"))
        # Koller's sickle posterior crescent + epiblast Polonaise flow arrows
        els.append(path("M 54 90 Q 64 96 74 90", fill="none", stroke=p["shade"], sw=1.25, role="detail"))
        els.append(path(arrow_d(48.0, 74.0, 60.0, 68.0, head=2.4) + " " + arrow_d(80.0, 74.0, 68.0, 68.0, head=2.4), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
    elif mode == 1:
        # HH14-HH24 curved chick embryo (optic cup, pharyngeal arches, looped heart, somites, limb buds)
        els.append(path(
            f"M 68 28 C 86 28 96 42 94 60 C 92 80 76 98 52 100 C 36 101 28 92 34 82 "
            f"C 40 74 52 78 58 72 C 66 64 62 52 50 50 C 40 48 42 28 68 28 Z",
            fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(53.0, 39.0, 6.2, fill=p["stroke"], stroke=WHITE, sw=1.0, role="contour"))
        els.append(circle(53.0, 39.0, 2.4, fill=WHITE, stroke="none"))
        els.append(circle(52.0, 62.0, 6.5, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(circle(68.0, 38.0, 2.5, fill=q["tint"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(path("M 56 50 L 63 50 M 56 54 L 62 54", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        n_s = 6 + sub
        spts = []
        for k in range(n_s):
            a = math.radians(-30.0 + k * (125.0 / max(1, n_s - 1)))
            spts.append((64.0 + 22.0 * math.cos(a), 64.0 + 24.0 * math.sin(a), 2.1))
        els.append(path(dots_d(spts), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        # Wing & leg limb bud projections growing monotonically with HH stage (sub)
        els.append(ellipse(76.0, 68.0, 4.2 + sub * 0.7, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(58.0, 86.0, 3.8 + sub * 0.5, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == 2:
        # Windowed hen eggshell showing branching CAM angiogenesis vessels & tumor/hydrogel graft ring
        els.append(ellipse(64.0, 64.0, 35.0, 44.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64.0, 62.0, 23.0, 28.0, fill=r["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        v_cmds = [
            "M 64 88 L 64 56 L 52 44 M 64 56 L 76 44 M 64 70 L 48 62 M 64 70 L 80 62",
            f"M 52 44 L 46 38 M 76 44 L 82 38 M 48 62 L 43 {fmt(56 + sub * 1.5)} M 80 62 L 85 {fmt(56 + sub * 1.5)}",
        ]
        els.append(path(" ".join(v_cmds), fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(path("M 64 88 Q 54 78 46 74 M 64 88 Q 74 78 82 74", fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.0, role="detail"))
        els.append(circle(64.0, 58.0, 7.5, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64.0, 58.0, 3.6 + sub * 0.55, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(64.0, 58.0, 11.5, stroke=p["base"], sw=0.9, dash="2.5 2"))
        els.append(path("M 42 96 Q 64 102 86 96", fill="none", stroke=g["base"], sw=0.95, role="detail"))
    elif mode == 3:
        # Ex-ovo shell-less culture weigh-boat dish CAM assay
        els.append(rect(18.0, 26.0, 92.0, 76.0, rx=14.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 64.0, 31.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        for k in range(5 + sub):
            a = math.radians(k * (360.0 / (5 + sub)) + sub * 12.0)
            els.append(line(64.0 + 9.0 * math.cos(a), 64.0 + 9.0 * math.sin(a), 64.0 + 29.0 * math.cos(a), 64.0 + 29.0 * math.sin(a), stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(circle(64.0, 64.0, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 64.0, 4.0, fill=p["base"], stroke="none"))
    else:
        # Amniote egg extraembryonic membranes cutaway (chorion, amnion, allantois, yolk sac, air cell)
        els.append(ellipse(64.0, 64.0, 44.0, 33.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64.0, 64.0, 40.0, 29.0, fill="none", stroke=g["base"], sw=0.9, role="detail"))
        # Blunt-end air cell on left (smooth quadratic curve cleanly inside [20, 108])
        els.append(path("M 26 48 Q 33 64 26 80 Q 19 64 26 48 Z", fill=g["tint"], stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(64.0, 76.0, 20.0, 12.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(83.0 - sub * 1.4, 52.0, 12.0 + sub * 1.4, 9.0 + sub * 0.6, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(54.0 + sub * 1.8, 54.0, 12.0 + sub * 1.6, 9.5 + sub * 0.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M {fmt(48 + sub * 1.8)} 54 Q {fmt(54 + sub * 1.8)} 46 {fmt(60 + sub * 1.8)} 54 Q {fmt(56 + sub * 1.8)} 61 {fmt(50 + sub * 1.8)} 58", fill="none", stroke=p["stroke"], sw=1.45, role="detail"))
        els.append(line(62.0, 60.0, 74.0, 54.0, stroke=r["stroke"], sw=1.1, role="detail"))
    return els


# 16. Hydra & Planarian (Schmidtea mediterranea) Bipolar Regeneration
def render_16_hydra_planarian(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:hydra_budding_polyp, 1:planarian_intact, 2:planarian_transverse_cuts, 3:bipolar_wnt_gradient, 4:double_head_ectopic
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Freshwater Hydra polyp: basal foot disc, gastric column, budding daughter polyp & tentacle crown
        els.append(line(26.0, 106.0, 102.0, 106.0, stroke=g["shade"], sw=1.2, role="detail"))
        # Basal disc + slender tubular body column
        els.append(path(
            "M 52 106 C 56 96 57 74 56 46 C 56 40 60 37 64 37 C 68 37 72 40 72 46 C 71 74 72 96 76 106 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        # Lateral asexual bud polyp sprouting on right
        by = 68.0 + (sub - 2) * 2.5
        els.append(path(f"M 72 {fmt(by + 5)} Q 84 {fmt(by + 2)} 88 {fmt(by - 8)} Q 83 {fmt(by - 10)} 72 {fmt(by - 2)}", fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(path(f"M 88 {fmt(by - 8)} L 96 {fmt(by - 14)} M 88 {fmt(by - 8)} L 98 {fmt(by - 6)}", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
        # Crown of 5-7 waving cnidocyte tentacles from hypostome
        n_t = 5 + (sub % 3)
        for k in range(n_t):
            ang = math.radians(-165.0 + k * (150.0 / max(1, n_t - 1)))
            tx = cl(64.0 + 30.0 * math.cos(ang), 20.0, 108.0)
            ty = cl(38.0 + 24.0 * math.sin(ang), 18.0, 62.0)
            mx = cl(64.0 + 16.0 * math.cos(ang + 0.15))
            my = cl(38.0 + 12.0 * math.sin(ang - 0.15))
            els.append(path(f"M 64 38 Q {fmt(mx)} {fmt(my)} {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    elif mode == 1:
        # Intact planarian (Schmidtea mediterranea) with triangular auricles, eyespots & triclad gut
        els.append(path(
            "M 64 19 L 78 31 L 74 37 C 79 54 78 82 64 108 C 50 82 49 54 54 37 L 50 31 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Twin crossed-pigment eyespots (ocelli)
        els.append(circle(59.0, 32.0, 2.8, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(69.0, 32.0, 2.8, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path(circles_d([(59.6, 32.0), (68.4, 32.0)], 1.2), fill=p["stroke"], stroke="none"))
        # Branched triclad gastrovascular gut + cephalic ganglia + ventral nerve cords
        gut = (
            "M 64 42 L 64 60 L 58 92 M 64 60 L 70 92 "
            "M 64 48 L 57 46 M 64 48 L 71 46 M 59 74 L 54 76 M 69 74 L 74 76"
        )
        els.append(path(gut, fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
        els.append(line(56.0, 40.0, 56.0, 90.0, stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(line(72.0, 40.0, 72.0, 90.0, stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(ellipse(64.0, 66.0 + (sub - 2) * 2.6, 3.8, 7.5, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # Planarian transverse amputation into 3 fragments regenerating head & tail blastemas
        br = 2.4 + sub * 1.6
        els.append(path("M 64 18 L 78 29 L 74 36 L 54 36 L 50 29 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(circles_d([(60.0, 29.0), (68.0, 29.0)], 1.4), fill=p["stroke"], stroke="none"))
        els.append(ellipse(64.0, 38.0 + br * 0.4, 7.0 + sub * 0.8, br, fill=WHITE, stroke=r["stroke"], sw=1.05, role="detail"))
        els.append(line(36.0, 44.0, 92.0, 44.0, stroke=r["stroke"], sw=1.15, dash="3 2", role="detail"))
        els.append(rect(53.0, 52.0, 22.0, 22.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0, 51.0 - br * 0.25, 8.0 + sub * 0.8, br, fill=WHITE, stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(ellipse(64.0, 75.0 + br * 0.25, 8.0 + sub * 0.8, br, fill=WHITE, stroke=r["stroke"], sw=1.05, role="detail"))
        els.append(line(36.0, 82.0, 92.0, 82.0, stroke=r["stroke"], sw=1.15, dash="3 2", role="detail"))
        els.append(path("M 54 88 L 74 88 L 64 110 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0, 87.0 - br * 0.25, 7.0 + sub * 0.8, br, fill=WHITE, stroke=q["stroke"], sw=1.05, role="detail"))
    elif mode == 3:
        # Anterior Notum vs Posterior Wnt/beta-catenin opposing morphogen gradient on planarian
        els.append(path("M 20 64 L 32 50 L 38 54 C 56 48 84 50 108 64 C 84 78 56 80 38 74 L 32 78 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(circles_d([(32.0, 60.0), (32.0, 68.0)], 1.5), fill=p["stroke"], stroke="none"))
        els.append(ellipse(62.0, 64.0, 7.0, 3.2, fill=WHITE, stroke=p["base"], sw=0.95, role="detail"))
        els.append(polygon([(26.0, 38.0), (102.0, 38.0), (26.0, 22.0 + sub * 1.5)], fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(26.0, 90.0), (102.0, 90.0), (102.0, 106.0 - sub * 1.5)], fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(path(arrow_d(30.0, 64.0, 98.0, 64.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.2, dash="3 2", role="detail"))
        els.append(circle(32.0, 32.0, 2.4, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(96.0, 96.0, 2.4, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    else:
        # Ectopic double-headed bipolar regeneration phenotype (beta-catenin RNAi)
        els.append(path(
            "M 64 18 L 79 30 L 74 37 L 74 91 L 79 98 L 64 110 L 49 98 L 54 91 L 54 37 L 49 30 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        eyes = [(59.0, 31.0), (69.0, 31.0), (59.0, 97.0), (69.0, 97.0)]
        els.append(path(circles_d(eyes, 2.2), fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path(circles_d(eyes, 1.0), fill=p["stroke"], stroke="none"))
        els.append(path(arrow_d(64.0, 56.0, 64.0, 41.0, head=3.0) + " " + arrow_d(64.0, 72.0, 64.0, 87.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.35, role="detail"))
        els.append(circle(64.0, 64.0, 3.0 + sub * 1.65, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(line(56.0, 42.0, 56.0, 86.0, stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(line(72.0, 42.0, 72.0, 86.0, stroke=p["base"], sw=0.9, dash="2.5 2", role="detail"))
        els.append(dashed_circle(64.0, 64.0, 8.0 + sub * 1.9, stroke=r["base"], sw=0.9, dash="2 1.5"))
    return els


# ===========================================================================
# GROUP C: REGENERATION, NON-MODEL, LARGE-ANIMAL & COMPARATIVE ANATOMY (17-24)
# ===========================================================================

# 17. Axolotl (Ambystoma mexicanum) & Limb Blastema Regeneration
def render_17_axolotl_blastema(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:axolotl_neotenic_lateral, 1:blastema_cone_aec, 2:palette_digit_condensation, 3:skeletal_forelimb_regen, 4:tail_cord_regen
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Neotenic axolotl lateral silhouette with 3 pairs of feathery external gills & dorsal tail fin
        # Translucent dorsal-caudal fin fold
        els.append(path(
            "M 20 66 C 28 48 56 48 80 54 L 78 74 C 54 78 28 76 20 66 Z",
            fill=p["tint"], stroke=p["base"], sw=1.05, role="detail",
        ))
        # Axolotl torso & wide smiling head
        els.append(path(
            "M 24 66 C 42 56 68 55 88 53 C 99 52 108 57 108 64 C 108 71 98 76 86 75 C 66 74 42 74 24 66 Z",
            fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Three feathery external gill rami fanning backward behind head
        g_spread = (sub - 2) * 6.5
        for k, ang_d in enumerate((-138.0, -112.0, -84.0)):
            a = math.radians(ang_d + g_spread)
            gx, gy = cl(86.0 + 19.0 * math.cos(a)), cl(55.0 + 19.0 * math.sin(a))
            els.append(line(86.0, 55.0, gx, gy, stroke=r["stroke"], sw=1.5, role="contour"))
            els.append(circle(gx, gy, 2.3, fill=r["base"], stroke="none"))
        # Forelimb & hindlimb + eye
        els.append(path("M 78 74 L 82 86 L 87 86 M 54 74 L 50 86 L 56 86", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(99.0, 61.0, 2.2, fill=p["stroke"], stroke="none"))
        els.append(path("M 101 67 Q 105 68 107 65", fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
    elif mode == 1:
        # Forelimb amputation plane -> wound epidermis / AEC -> cone-shaped mesenchymal blastema
        # Proximal stump limb with humerus bone core
        els.append(path("M 20 50 L 62 50 L 62 78 L 20 78 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(24.0, 59.0, 34.0, 10.0, rx=4.0, fill=WHITE, stroke=g["stroke"], sw=1.2, role="detail"))
        # Dashed amputation line
        els.append(line(62.0, 38.0, 62.0, 90.0, stroke=r["stroke"], sw=1.25, dash="3 2", role="detail"))
        # Protruding conical blastema & thickened Apical Epidermal Cap (AEC)
        bl_len = 22.0 + sub * 4.5
        els.append(path(
            f"M 62 50 Q {fmt(62 + bl_len * 0.7)} 51 {fmt(cl(62 + bl_len))} 64 Q {fmt(62 + bl_len * 0.7)} 77 62 78 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        # Thickened distal AEC crescent cap
        tip_x = cl(62.0 + bl_len)
        els.append(path(f"M {fmt(tip_x - 7)} 56 Q {fmt(tip_x + 3)} 64 {fmt(tip_x - 7)} 72", fill="none", stroke=r["stroke"], sw=1.7, role="contour"))
        # Proliferating dedifferentiated mesenchymal blastema cells + nerve axons + bone marrow core
        cpts = [(68.0 + (k % 3) * 6.0, 58.0 + (k // 3) * 6.0 + (sub % 2) * 1.5, 1.8) for k in range(6)]
        els.append(path(dots_d(cpts), fill=p["base"], stroke="none"))
        els.append(line(24.0, 54.0, cl(60.0 + bl_len * 0.7), 60.0, stroke=q["stroke"], sw=1.05, dash="2.5 2", role="detail"))
        els.append(line(24.0, 74.0, cl(60.0 + bl_len * 0.7), 68.0, stroke=q["stroke"], sw=1.05, dash="2.5 2", role="detail"))
    elif mode == 2:
        # Palette & early-digit chondrogenic regeneration stage (cartilage condensations forming 4 digits)
        els.append(path(
            "M 20 54 L 58 52 C 74 44 96 42 104 54 C 109 64 104 78 92 84 C 76 86 64 78 58 76 L 20 74 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Proximal radius/ulna + 4 radiating distal digit cartilage condensations
        els.append(rect(24.0, 57.0, 30.0, 5.5, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(rect(24.0, 66.0, 30.0, 5.5, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        d_len = 16.0 + sub * 2.2
        for k, ang_d in enumerate((-28.0, -9.0, 10.0, 29.0)):
            a = math.radians(ang_d)
            x1, y1 = 68.0, 64.0 + (k - 1.5) * 4.5
            x2, y2 = cl(x1 + d_len * math.cos(a), 72.0, 102.0), cl(y1 + d_len * math.sin(a), 44.0, 84.0)
            els.append(line(x1, y1, x2, y2, stroke=q["stroke"], sw=1.65, role="contour"))
            els.append(circle(x2, y2, 2.3, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        # Skeletal forelimb pattern comparison (stylopod humerus -> zeugopod radius/ulna -> autopod carpals/4 digits)
        els.append(line(20.0, 64.0, 44.0, 64.0, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path("M 46 60 Q 60 54 74 59 M 46 68 Q 60 74 74 69", fill="none", stroke=q["stroke"], sw=1.6, role="contour"))
        # Carpal cluster
        carp = [(78.0, 60.0), (78.0, 68.0), (83.0, 64.0)]
        els.append(path(circles_d(carp, 2.4), fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
        # 4 articulated digits with phalangeal joints
        for k, dy in enumerate((-15.0, -5.0, 5.0, 15.0)):
            ex = 101.0 - abs(k - 1.5) * 3.0 + (sub - 2) * 2.4
            els.append(line(85.0, 64.0 + dy * 0.4, cl(ex), 64.0 + dy, stroke=r["stroke"], sw=1.45, role="contour"))
            els.append(circle(cl(ex), 64.0 + dy, 2.0, fill=r["base"], stroke="none"))
        # Positional memory zone divider ticks
        els.append(path("M 45 36 L 45 92 M 75 36 L 75 92", fill="none", stroke=g["base"], sw=1.0, dash="3 2", role="detail"))
    else:
        # Spinal cord & tail regeneration with ependymal radial glial tube extending into blastema
        els.append(path("M 20 42 L 66 48 L 66 80 L 20 86 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(line(66.0, 36.0, 66.0, 92.0, stroke=r["stroke"], sw=1.25, dash="3 2", role="detail"))
        tlen = 26.0 + sub * 3.5
        els.append(path(f"M 66 48 Q {fmt(66 + tlen * 0.6)} 52 {fmt(cl(66 + tlen))} 64 Q {fmt(66 + tlen * 0.6)} 76 66 80 Z", fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
        # Central spinal cord & extending ependymal ampulla tube
        els.append(rect(22.0, 56.0, 44.0, 6.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(66.0, 59.0, cl(62.0 + tlen), 63.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cl(62.0 + tlen), 63.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Notochord ventral rod + regenerating dorsal myotome ticks + tail tip bud
        els.append(rect(22.0, 66.0, 44.0, 7.0, rx=2.0, fill=WHITE, stroke=g["shade"], sw=1.0, role="detail"))
        els.append(path("M 30 48 L 30 55 M 42 49 L 42 55 M 54 50 L 54 55", fill="none", stroke=g["shade"], sw=0.95, role="detail"))
        els.append(path(arrow_d(68.0, 44.0, cl(62.0 + tlen), 44.0, head=2.4), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
    return els


# 18. Comparative Non-Model Organisms (Naked Mole-Rat, Bat, Octopus, Tardigrade, Killifish)
def render_18_nonmodel_organisms(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:naked_mole_rat, 1:bat_wing_patagium, 2:octopus_cephalopod, 3:tardigrade_water_bear, 4:killifish_spiny_mouse
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Naked mole-rat (Heterocephalus glaber): cylindrical wrinkled hairless body, protruding incisors, tiny eyes
        els.append(path("M 26 70 Q 20 74 18 68", fill="none", stroke=q["shade"], sw=1.5, role="contour"))
        els.append(path(
            "M 26 68 C 28 52 54 48 80 54 C 92 56 102 60 104 66 C 105 72 98 78 84 79 C 60 80 34 80 26 68 Z",
            fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Iconic protruding upper & lower digging incisors outside lips
        els.append(path("M 102 68 L 109 73 M 100 72 L 107 77", fill="none", stroke=WHITE, sw=1.7, role="contour"))
        els.append(path("M 102 68 L 109 73 M 100 72 L 107 77", fill="none", stroke=g["stroke"], sw=1.05, role="detail"))
        # Wrinkled loose skin folds across dorsum (3..7 unique per sub) + burrow tunnel floor
        n_w = 3 + sub
        wr = [f"M {fmt(36 + k * 7.8)} 54 Q {fmt(34 + k * 7.8)} 65 {fmt(36 + k * 7.8)} 76" for k in range(n_w)]
        els.append(path(" ".join(wr), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(94.0, 62.0, 1.3, fill=p["stroke"], stroke="none"))
        els.append(path("M 40 78 L 36 86 L 44 86 M 78 78 L 82 86 L 88 86", fill="none", stroke=p["stroke"], sw=1.35, role="detail"))
        els.append(line(20.0, 88.0, 108.0, 88.0, stroke=g["base"], sw=1.05, dash="3 2", role="detail"))
    elif mode == 1:
        # Echolocating bat (Chiroptera) dorsal outstretched patagium wings with elongated metacarpal digits
        flap = (sub - 2) * 3.5
        # Left & right scalloped wing membranes (patagium)
        els.append(path(
            f"M 56 56 L 20 {fmt(40 + flap)} Q 28 60 26 76 Q 38 72 44 82 Q 52 74 56 76 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        els.append(path(
            f"M 72 56 L 108 {fmt(40 + flap)} Q 100 60 102 76 Q 90 72 84 82 Q 76 74 72 76 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
        ))
        # Elongated chiropteran finger bones (digits II-V) radiating from carpal wrist joint
        bones = (
            f"M 42 {fmt(48 + flap * 0.6)} L 20 {fmt(40 + flap)} M 42 {fmt(48 + flap * 0.6)} L 26 76 M 42 {fmt(48 + flap * 0.6)} L 44 82 "
            f"M 86 {fmt(48 + flap * 0.6)} L 108 {fmt(40 + flap)} M 86 {fmt(48 + flap * 0.6)} L 102 76 M 86 {fmt(48 + flap * 0.6)} L 84 82"
        )
        els.append(path(bones, fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        # Central body, pointed ears & echolocation sonar arcs
        els.append(ellipse(64.0, 66.0, 8.5, 16.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(58.0, 52.0), (55.0, 42.0), (62.0, 49.0)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon([(70.0, 52.0), (73.0, 42.0), (66.0, 49.0)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        for k in range(2):
            els.append(path(f"M {fmt(54 - k * 4)} {fmt(36 - k * 6)} Q 64 {fmt(30 - k * 6)} {fmt(74 + k * 4)} {fmt(36 - k * 6)}", fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # Cephalopod Octopus: bulbous mantle, horizontal rectangular pupils & 8 radiating suckered arms
        els.append(ellipse(64.0, 42.0, 21.0, 23.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Head & characteristic horizontal-slit cephalopod eyes
        els.append(circle(55.0, 56.0, 4.5, fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(73.0, 56.0, 4.5, fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(52.5, 56.0, 57.5, 56.0, stroke=p["stroke"], sw=1.4, role="detail"))
        els.append(line(70.5, 56.0, 75.5, 56.0, stroke=p["stroke"], sw=1.4, role="detail"))
        # 8 curling arms fanning downward & outward
        arm_cmds = []
        for k in range(8):
            u = (k - 3.5) / 3.5
            x0 = 64.0 + u * 16.0
            xm = cl(64.0 + u * 36.0 + math.sin(sub + k) * 3.0, 20.0, 108.0)
            xe = cl(64.0 + u * 44.0, 18.0, 110.0)
            ye = 98.0 + (1.0 - abs(u)) * 10.0 - (sub % 2) * 2.0
            arm_cmds.append(f"M {fmt(x0)} 63 Q {fmt(xm)} 82 {fmt(xe)} {fmt(cl(ye))}")
        els.append(path(" ".join(arm_cmds), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Suction cup dots along inner arms + mantle siphon & chromatophore speckles
        suck = [(42.0, 86.0, 1.5), (54.0, 96.0, 1.5), (74.0, 96.0, 1.5), (86.0, 86.0, 1.5)]
        els.append(path(dots_d(suck), fill=q["base"], stroke="none"))
        els.append(path(circles_d([(56.0, 36.0), (66.0, 32.0), (72.0, 40.0)], 2.2), fill=p["base"], stroke="none"))
    elif mode == 3:
        # Tardigrade (Hypsibius exemplaris) plump 4-segmented water bear with 4 pairs of clawed lobopods
        els.append(path(
            "M 24 64 C 24 44 46 38 68 40 C 90 42 104 50 104 62 C 104 74 90 80 68 80 C 46 80 24 78 24 64 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        folds = [f"M {fmt(42 + k * 16)} 42 Q {fmt(39 + k * 16)} 60 {fmt(42 + k * 16)} 78" for k in range(3)]
        els.append(path(" ".join(folds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        for k, lx in enumerate((34.0, 52.0, 70.0, 88.0)):
            shift = ((k + sub) % 3 - 1.0) * 3.2 + (sub - 2) * 1.4
            els.append(path(f"M {fmt(lx)} 78 L {fmt(lx - 3 + shift)} 92 L {fmt(lx + 4 + shift)} 92 L {fmt(lx + 5)} 78", fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(96.0, 62.0, 3.6 + sub * 0.8, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(circle(94.0, 53.0, 1.4, fill=p["stroke"], stroke="none"))
    else:
        # Turquoise killifish (Nothobranchius furzeri) rapid-aging vertebrate model silhouette
        els.append(polygon([(36.0, 56.0), (18.0, 44.0), (22.0, 64.0), (18.0, 84.0), (36.0, 72.0)], fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(50.0, 48.0), (36.0, 34.0 + sub * 1.0), (66.0, 46.0)], fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(50.0, 80.0), (38.0, 92.0 - sub * 1.0), (66.0, 82.0)], fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(path(
            "M 34 58 C 48 44 76 44 98 54 C 107 58 110 62 108 66 C 104 74 88 82 68 82 C 50 82 40 76 34 70 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(path("M 86 54 Q 82 64 86 76", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(97.0, 61.0, 3.8, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(97.8, 61.0, 1.8, fill=p["stroke"], stroke="none"))
        bars = [f"M {fmt(46 + k * 8.5)} 52 L {fmt(43 + k * 8.5)} 76" for k in range(3 + sub)]
        els.append(path(" ".join(bars), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    return els


# 19. Non-Human Primate (Macaca / Marmoset) Brain & Experimental Silhouettes
def render_19_nhp_primate(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:macaque_gyrencephalic_brain, 1:marmoset_tufted_lissencephalic, 2:nhp_coronal_cortex, 3:primate_recording_chamber, 4:gaze_fixation_cone
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Rhesus macaque lateral gyrencephalic cortex (frontal, arcuate, central, superior temporal & lunate sulci)
        els.append(path(
            "M 24 68 C 22 44 40 28 66 28 C 90 28 106 42 106 62 C 106 78 92 88 76 88 "
            "C 66 88 60 82 52 84 C 36 88 26 82 24 68 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Cerebellum tucked inferiorly-posteriorly
        els.append(ellipse(38.0, 88.0, 14.0, 9.5, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        # Brainstem descending
        els.append(path("M 54 84 L 50 104 L 62 104 L 64 86", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.25, role="contour"))
        # Key macaque sulci: central, arcuate, principal, lateral/Sylvian, STS, lunate
        sulci = (
            f"M 64 30 Q 60 48 64 62 M 84 42 Q 78 52 88 58 M 96 52 L 86 52 "
            f"M 46 72 Q 62 64 80 68 M 36 42 Q 38 56 32 68"
        )
        els.append(path(sulci, fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Highlighted cortical area (V1, PFC, M1, IT, FEF) + cerebellar folia & corpus callosum dash
        areas = [(32.0, 56.0), (92.0, 50.0), (66.0, 44.0), (60.0, 74.0), (80.0, 48.0)]
        ax, ay = areas[sub]
        els.append(circle(ax, ay, 5.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(dashed_circle(ax, ay, 9.0, stroke=r["base"], sw=0.9, dash="2 1.5"))
        els.append(path("M 28 86 L 48 86 M 30 90 L 46 90", fill="none", stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(path("M 50 56 Q 66 48 82 56", fill="none", stroke=p["shade"], sw=1.0, dash="2.5 2", role="detail"))
    elif mode == 1:
        # Common marmoset (Callithrix jacchus) iconic tufted-ear silhouette + smooth lissencephalic brain inset
        # Tufted ear fan left & right
        els.append(polygon([(34.0, 46.0), (19.0, 34.0), (22.0, 52.0), (30.0, 56.0)], fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(94.0, 46.0), (109.0, 34.0), (106.0, 52.0), (98.0, 56.0)], fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        # Rounded marmoset head silhouette
        els.append(circle(64.0, 56.0, 27.0, fill=TISSUE_DARK, stroke=g["stroke"], sw=1.5, role="contour"))
        # White frontal blaze & expressive eyes
        els.append(polygon([(64.0, 36.0), (59.0, 48.0), (69.0, 48.0)], fill=WHITE, stroke="none"))
        els.append(path(circles_d([(54.0, 55.0), (74.0, 55.0)], 3.0), fill=g["stroke"], stroke=WHITE, sw=0.9, role="detail"))
        els.append(ellipse(64.0, 68.0, 9.0, 5.5, fill=TISSUE_LIGHT, stroke=g["shade"], sw=1.0, role="detail"))
        # Smooth lissencephalic marmoset brain outline badge below
        els.append(ellipse(64.0, 96.0, 15.0 + sub * 2.1, 9.5 + (sub % 2) * 1.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M {fmt(56 - sub)} 96 Q 64 {fmt(92 + sub * 0.6)} {fmt(74 + sub)} 96", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    elif mode == 2:
        # NHP bilateral coronal hemisphere atlas slice (gyral folding, corpus callosum, caudate/putamen, ventricles)
        els.append(path(
            "M 64 26 C 78 24 96 32 104 48 C 109 62 105 82 92 92 C 80 100 68 94 64 84 "
            "C 60 94 48 100 36 92 C 23 82 19 62 24 48 C 32 32 50 24 64 26 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Inner white-matter gyral arborization contour
        els.append(path(
            "M 64 38 C 76 36 90 44 94 58 C 96 72 88 82 76 82 L 64 70 L 52 82 C 40 82 32 72 34 58 C 38 44 52 36 64 38 Z",
            fill=WHITE, stroke=p["base"], sw=1.1, role="detail",
        ))
        # Lateral ventricles & bilateral basal ganglia / thalamic nuclei
        els.append(ellipse(57.0, 54.0, 3.8, 7.0, fill=g["tint"], stroke=g["stroke"], sw=1.0, transform="rotate(-18 57 54)", role="detail"))
        els.append(ellipse(71.0, 54.0, 3.8, 7.0, fill=g["tint"], stroke=g["stroke"], sw=1.0, transform="rotate(18 71 54)", role="detail"))
        els.append(circle(48.0, 64.0 + (sub - 2) * 2.6, 5.0, fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(circle(80.0, 64.0 + (sub - 2) * 2.6, 5.0, fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(line(64.0, 26.0, 64.0, 84.0, stroke=p["shade"], sw=0.95, dash="3 2", role="detail"))
        els.append(path("M 48 44 Q 64 38 80 44", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 3:
        # Primate cranial recording chamber & multi-channel microdrive array descending into cortex
        els.append(path("M 22 68 Q 64 52 106 68 L 106 106 L 22 106 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Cranial skull bone arch
        els.append(path("M 22 62 Q 64 46 106 62", fill="none", stroke=TISSUE_DARK, sw=1.7, role="contour"))
        # Cylindrical titanium recording well chamber
        els.append(rect(48.0, 32.0, 32.0, 24.0, rx=3.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(44.0, 26.0, 40.0, 7.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        # Multi-channel recording microelectrodes descending into cortical layers
        n_el = 3 + (sub % 3)
        for k in range(n_el):
            ex = 54.0 + k * (20.0 / max(1, n_el - 1))
            ey = 84.0 + ((k + sub) % 2) * 7.0
            els.append(line(ex, 33.0, ex, ey, stroke=r["stroke"], sw=1.25, role="contour"))
            els.append(circle(ex, ey, 1.8, fill=r["base"], stroke="none"))
    else:
        # Macaque head silhouette with binocular gaze-fixation cone & visual stimulus target screen
        els.append(path(
            "M 24 84 C 22 64 28 46 44 42 C 56 40 62 50 64 60 L 69 68 L 62 76 C 58 84 48 92 36 92 Z",
            fill=TISSUE_DARK, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(55.0, 58.0, 2.5, fill=g["stroke"], stroke="none"))
        # Visual fixation cone fanning out to screen on right
        els.append(polygon([(58.0, 58.0), (102.0, 32.0), (102.0, 84.0)], fill=p["tint"], stroke=p["base"], sw=1.05, role="detail"))
        els.append(rect(101.0, 28.0, 6.0, 60.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        # Target saccade fixation spot shifted by sub
        ty = 40.0 + sub * 9.0
        els.append(circle(96.0, ty, 3.6, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(line(58.0, 58.0, 92.0, ty, stroke=r["stroke"], sw=1.2, dash="3 2", role="detail"))
        els.append(circle(36.0, 56.0, 4.5, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(line(101.0, 58.0, 107.0, 58.0, stroke=g["stroke"], sw=1.0, role="detail"))
    return els


# 20. Translational Large-Animal Anatomy (Porcine, Ovine, Canine, Rabbit)
def render_20_large_animal(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:porcine_coronary, 1:ovine_orthopedic_fetal, 2:canine_cardiopulm, 3:rabbit_ear_vein, 4:translational_organ_scale
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Porcine (Sus scrofa) translational lateral silhouette with coronary heart & visceral zone
        # Barrel-chested pig silhouette with flat snout disc & curled tail
        els.append(path(
            "M 26 56 C 34 40 66 38 86 46 L 96 42 L 94 52 L 106 58 L 106 66 L 96 68 "
            "C 90 76 80 78 74 78 L 74 96 L 67 96 L 65 78 L 44 78 L 42 96 L 35 96 L 35 76 C 28 74 24 66 26 56 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(path("M 25 56 Q 18 52 21 47 Q 25 45 24 50", fill="none", stroke=g["stroke"], sw=1.25, role="detail"))
        els.append(circle(94.0, 56.0, 1.5, fill=g["stroke"], stroke="none"))
        ox = 72.0 - sub * 6.5
        els.append(ellipse(ox, 61.0, 8.5, 6.2, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(circle(ox, 61.0, 2.8, fill=r["base"], stroke="none"))
        els.append(dashed_circle(ox, 61.0, 12.0, stroke=r["base"], sw=0.9, dash="2.5 2"))
        els.append(line(26.0, 98.0, 102.0, 98.0, stroke=g["base"], sw=1.0, role="detail"))
        els.append(path("M 42 52 Q 62 46 82 52", fill="none", stroke=g["shade"], sw=0.95, dash="3 2", role="detail"))
    elif mode == 1:
        # Ovine (Ovis aries) lateral silhouette with scalloped wool outline & orthopedic/placental focus
        els.append(path(
            "M 26 56 C 30 42 46 40 58 42 C 68 40 80 42 84 48 L 96 42 L 106 49 L 104 56 L 90 58 "
            "C 86 68 82 76 74 76 L 74 98 L 68 98 L 66 76 L 44 76 L 42 98 L 36 98 L 35 74 C 28 72 24 64 26 56 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(96.0, 49.0, 1.5, fill=g["stroke"], stroke="none"))
        els.append(line(26.0, 100.0, 102.0, 100.0, stroke=g["base"], sw=1.0, role="detail"))
        els.append(path("M 36 52 Q 46 48 56 52 Q 66 48 76 52", fill="none", stroke=g["base"], sw=0.95, role="detail"))
        if sub < 2:
            els.append(line(40.0, 74.0, 39.0, 94.0, stroke=p["stroke"], sw=1.65, role="contour"))
            els.append(circle(39.5, 81.0 + sub * 5.0, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(path(circles_d([(39.5, 76.0), (39.5, 90.0)], 1.6), fill=r["base"], stroke="none"))
            els.append(dashed_circle(39.5, 81.0 + sub * 5.0, 7.5, stroke=p["base"], sw=0.9, dash="2 1.5"))
        else:
            els.append(ellipse(55.0, 62.0, 11.5, 7.5, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
            els.append(circle(55.0 + (sub - 3) * 2.5, 62.0, 3.5, fill=q["base"], stroke="none"))
            els.append(dashed_circle(55.0, 62.0, 14.5, stroke=q["base"], sw=0.9, dash="2.5 2"))
            els.append(line(46.0, 62.0, 64.0, 62.0, stroke=q["shade"], sw=0.9, role="detail"))
    elif mode == 2:
        # Canine (Canis lupus familiaris) translational lateral silhouette with cardiopulmonary & vascular landmarks
        els.append(path(
            "M 22 48 L 32 56 C 44 48 68 48 80 50 L 90 36 L 104 42 L 104 48 L 92 52 "
            "C 88 64 82 76 76 76 L 78 100 L 72 100 L 68 74 C 58 76 48 72 42 74 L 38 100 L 32 100 L 34 72 L 22 54 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(ellipse(68.0, 61.0, 11.0, 7.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
        els.append(circle(72.0 + (sub - 2) * 2.8, 65.0, 4.2, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(circle(95.0, 42.0, 1.5, fill=p["stroke"], stroke="none"))
        els.append(path("M 74 62 L 86 48 M 68 62 L 48 60", fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(line(24.0, 102.0, 100.0, 102.0, stroke=g["base"], sw=1.0, role="detail"))
        els.append(ellipse(86.0, 40.0, 3.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(72.0 + (sub - 2) * 2.8, 65.0, 7.5, stroke=r["base"], sw=0.85, dash="2 1.5"))
    elif mode == 3:
        # Rabbit (Oryctolagus cuniculus) lateral posture with upright ears & marginal auricular vein
        # Twin long upright ears with visible marginal ear vein
        els.append(ellipse(76.0, 34.0, 4.5, 16.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.35, transform="rotate(-12 76 34)", role="contour"))
        els.append(ellipse(84.0, 34.0, 4.5, 16.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.35, transform="rotate(8 84 34)", role="contour"))
        # Prominent marginal ear vein & central auricular artery
        els.append(line(75.0, 22.0, 77.0, 46.0, stroke=PALETTES["slate_blue"]["stroke"], sw=1.25, role="detail"))
        els.append(line(84.0, 22.0, 83.0, 46.0, stroke=r["stroke"], sw=1.15, role="detail"))
        # Rounded rabbit body, cotton tail & curled hindfoot
        els.append(path(
            "M 34 80 C 34 60 54 50 74 52 C 88 50 100 56 102 64 C 102 72 92 76 82 76 "
            "C 76 86 60 92 42 90 C 36 88 34 84 34 80 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(31.0, 76.0, 5.5, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(circle(93.0, 61.0, 2.0, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Cannulation/sampling arrow aimed at marginal ear vein
        els.append(path(arrow_d(54.0, 30.0 + sub * 2.5, 71.0, 30.0 + sub * 2.5, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    else:
        # Translational cross-species allometric scaling bars (Mouse -> Rat -> Rabbit -> Pig -> Human)
        els.append(line(20.0, 96.0, 108.0, 96.0, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(line(20.0, 24.0, 20.0, 96.0, stroke=g["stroke"], sw=1.4, role="contour"))
        hs = [12.0, 22.0, 35.0, 54.0, 66.0]
        pals_bar = [g, q, p, PALETTES["muted_ochre"], r]
        for k, (bh, bp) in enumerate(zip(hs, pals_bar)):
            bx = 27.0 + k * 16.0
            bh_adj = bh * (0.9 + sub * 0.04)
            els.append(rect(bx, 96.0 - bh_adj, 11.0, bh_adj, rx=2.0, fill=bp["base"] if k == sub else bp["tint"], stroke=bp["stroke"], sw=1.2, role="contour"))
        # Allometric power-law curve connecting bar tops
        cpts = [(32.5 + k * 16.0, 96.0 - hs[k] * (0.9 + sub * 0.04) - 3.0) for k in range(5)]
        els.append(path(smooth_d(cpts), fill="none", stroke=r["stroke"], sw=1.3, dash="3 2", role="detail"))
    return els


# 21. Human Whole-Body Anatomical Silhouettes (Coronal, Sagittal, Circulatory, Lymphatic, PNS)
def render_21_human_silhouettes(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:coronal_viscera, 1:sagittal_profile, 2:circulatory_system, 3:lymphatic_nodes, 4:peripheral_nervous
    sub = idx % 5
    els: List[str] = []

    if mode == 1:
        # Human lateral sagittal silhouette with craniospinal axis & thoracic/abdominal cavities
        els.append(circle(62.0, 28.0, 9.5, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(path(
            "M 56 38 L 68 38 C 76 46 78 62 74 78 L 72 108 L 62 108 L 60 80 L 52 108 L 44 108 L 50 76 C 48 60 48 46 56 38 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        # Cranial brain + descending spinal cord column
        els.append(circle(60.0, 27.0, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path("M 58 32 Q 55 52 57 74", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Thoracic heart/lung & abdominal cavity landmark + diaphragm + vertebral ticks
        els.append(ellipse(67.0, 51.0 + (sub - 2) * 2.4, 5.0, 7.0, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(65.0, 70.0 + (sub - 2) * 1.8, 6.0, 7.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(line(56.0, 60.0, 73.0, 60.0, stroke=g["shade"], sw=0.95, dash="2 1.5", role="detail"))
        els.append(line(32.0, 108.0, 96.0, 108.0, stroke=g["base"], sw=1.0, role="detail"))
        return els

    # Anterior standing human silhouette (used cleanly across modes 0, 2, 3, 4)
    els.append(circle(64.0, 25.0, 7.8, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(path(
        "M 52 36 L 76 36 C 82 36 86 42 88 52 L 93 74 L 87 76 L 82 54 L 79 54 L 77 74 "
        "L 79 108 L 71 108 L 66 78 L 62 78 L 57 108 L 49 108 L 51 74 L 49 54 L 46 54 L 41 76 L 35 74 L 40 52 C 42 42 46 36 52 36 Z",
        fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
    ))

    if mode == 0:
        # Coronal visceral organ landmarks (lungs, heart, liver, stomach, intestines)
        els.append(ellipse(58.0, 48.0, 4.5, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(70.0, 48.0, 4.5, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(65.0, 51.0, 3.4, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
        els.append(polygon([(55.0, 58.0), (68.0, 58.0), (55.0, 64.0)], fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.95, role="detail"))
        els.append(rect(55.0, 65.0, 18.0, 9.0, rx=3.5, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
        # Highlighted focus organ ring shifted by sub
        foci = [(64.0, 25.0), (64.0, 49.0), (60.0, 60.0), (64.0, 69.0), (70.0, 50.0)]
        els.append(dashed_circle(foci[sub][0], foci[sub][1], 9.0, stroke=r["stroke"], sw=1.0, dash="2.5 2"))
    elif mode == 2:
        # Systemic arterial (terracotta) & venous (slate_blue) vascular tree inside silhouette
        els.append(circle(65.0, 49.0, 3.8, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        art = "M 65 45 L 65 32 M 65 52 L 65 74 L 74 104 M 65 74 L 54 104 M 65 46 L 84 68 M 65 46 L 44 68"
        ven = "M 62 45 L 62 32 M 62 52 L 62 74 L 72 104 M 62 74 L 56 104 M 62 47 L 82 70 M 62 47 L 46 70"
        els.append(path(art, fill="none", stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(path(ven, fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.1, role="detail"))
        # Pulse wave indicator badge on left + aortic arch & capillary bed markers
        wpts = wave_pts(20.0, 36.0, 42.0 + sub * 4.0, 4.0, 1.5, n=12)
        els.append(path(smooth_d(wpts), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        els.append(circle(64.0, 24.0, 2.5, fill=r["tint"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(line(26.0, 108.0, 102.0, 108.0, stroke=g["base"], sw=0.95, role="detail"))
    elif mode == 3:
        # Lymphatic vessels & cervical, axillary, thoracic duct, mesenteric & inguinal lymph nodes
        lym = "M 64 34 L 64 74 M 64 42 L 50 46 L 42 68 M 64 42 L 78 46 L 86 68 M 64 74 L 54 98 M 64 74 L 74 98"
        els.append(path(lym, fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
        nodes = [
            (59.0, 35.0), (69.0, 35.0),
            (51.0, 46.0), (77.0, 46.0),
            (64.0, 58.0),
            (57.0, 74.0), (71.0, 74.0),
        ]
        els.append(path(circles_d(nodes, 2.3 + (sub % 2) * 0.4), fill=q["base"], stroke=q["stroke"], sw=0.9, role="contour"))
        hx, hy = nodes[sub % len(nodes)]
        els.append(dashed_circle(hx, hy, 5.5, stroke=r["stroke"], sw=0.95, dash="2 1.5"))
        # Thymus & spleen secondary lymphoid organs
        els.append(ellipse(64.0, 43.0, 4.0, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(72.0, 62.0, 3.0, fill=r["tint"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(line(26.0, 108.0, 102.0, 108.0, stroke=g["base"], sw=0.95, role="detail"))
    else:
        # Central + Peripheral Nervous System (brain, spinal cord, brachial & sciatic plexuses)
        els.append(circle(64.0, 24.0, 5.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="contour"))
        pns = (
            "M 64 29 L 64 74 "
            "M 64 40 L 48 45 L 38 72 M 64 40 L 80 45 L 90 72 "
            "M 64 72 L 54 80 L 53 105 M 64 72 L 74 80 L 75 105 "
            "M 64 52 L 54 54 M 64 52 L 74 54 M 64 62 L 55 64 M 64 62 L 73 64"
        )
        els.append(path(pns, fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        imp = [(64.0, 40.0), (44.0, 56.0), (84.0, 56.0), (53.0, 92.0), (75.0, 92.0)][sub]
        els.append(circle(imp[0], imp[1], 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(imp[0], imp[1], 6.5, stroke=r["base"], sw=0.85, dash="2 1.5"))
        els.append(path(circles_d([(58.0, 46.0), (70.0, 46.0), (58.0, 60.0), (70.0, 60.0)], 1.4), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(line(26.0, 108.0, 102.0, 108.0, stroke=g["base"], sw=0.95, role="detail"))
    return els


# 22. Organoid-to-Host Transplantation & Kidney-Capsule Engraftment
def render_22_organoid_transplant(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:kidney_capsule_engraft, 1:cortical_organoid_brain, 2:intestinal_mucosal, 3:hepatic_portal_infusion, 4:subcutaneous_hydrogel_plug
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Kidney subcapsular pocket lifted to receive vascularized organoid graft
        els.append(path(
            "M 56 26 C 78 24 94 42 94 64 C 94 86 78 104 56 102 C 42 100 36 86 44 74 "
            "C 48 68 48 60 44 54 C 36 42 42 28 56 26 Z",
            fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour",
        ))
        # Renal hilum vessels (artery/vein/ureter) exiting left
        els.append(path("M 45 60 L 20 58 M 45 66 L 20 68 M 45 72 Q 32 76 28 96", fill="none", stroke=g["stroke"], sw=1.35, role="detail"))
        # Lifted transparent fibrous renal capsule pocket on lateral convex border
        els.append(path("M 84 40 Q 106 52 104 68 Q 102 82 84 88", fill="none", stroke=p["stroke"], sw=1.3, dash="3 2", role="contour"))
        # Vascularized multi-lobed organoid graft nestled under capsule
        gx, gy = 91.0, 64.0 + (sub - 2) * 2.5
        els.append(circle(gx, gy, 9.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(path(circles_d([(gx - 2.5, gy - 2.0), (gx + 2.8, gy - 1.5), (gx, gy + 3.0)], 2.2), fill=q["base"], stroke="none"))
        # Renal medullary pyramids & host angiogenic capillaries sprouting into organoid
        els.append(path("M 66 42 L 56 54 L 68 54 Z M 66 86 L 56 74 L 68 74 Z", fill=r["base"], stroke="none"))
        els.append(path(f"M 80 {fmt(gy - 4)} L {fmt(gx - 5)} {fmt(gy - 2)} M 80 {fmt(gy + 4)} L {fmt(gx - 5)} {fmt(gy + 2)}", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(dashed_circle(gx, gy, 12.5, stroke=q["base"], sw=0.85, dash="2 1.5"))
    elif mode == 1:
        # Human cerebral/cortical organoid engrafted into rodent somatosensory cortex cavity
        els.append(path("M 20 76 C 24 44 48 34 76 38 C 96 42 106 56 106 76 C 106 94 92 100 64 100 C 36 100 20 92 20 76 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(path("M 28 74 Q 64 62 98 74", fill="none", stroke=g["base"], sw=1.0, dash="3 2", role="detail"))
        ox = 62.0 + (sub - 2) * 3.5
        els.append(circle(ox, 50.0, 14.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(ox - 4.0, 48.0, 3.8, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(ox + 4.5, 52.0, 3.2, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path(
            f"M {fmt(ox - 6)} 64 Q {fmt(ox - 12)} 78 {fmt(ox - 20)} 86 "
            f"M {fmt(ox + 6)} 64 Q {fmt(ox + 12)} 78 {fmt(ox + 20)} 86",
            fill="none", stroke=r["stroke"], sw=1.25, role="detail",
        ))
        els.append(path(circles_d([(ox - 20.0, 86.0), (ox + 20.0, 86.0)], 2.2), fill=r["base"], stroke="none"))
        els.append(path(arrow_d(ox, 20.0, ox, 33.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
    elif mode == 2:
        # Intestinal crypt-villus organoid orthotopic mucosal engraftment
        els.append(path(
            "M 18 76 Q 28 60 38 76 Q 48 92 58 76 L 70 76 Q 80 92 90 76 Q 100 60 110 76 L 110 102 L 18 102 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        els.append(line(18.0, 94.0, 110.0, 94.0, stroke=r["base"], sw=1.1, role="detail"))
        cy = 58.0 + sub * 2.5
        els.append(circle(64.0, cy, 11.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        buds = [(54.0, cy - 4.0), (74.0, cy - 4.0), (64.0, cy + 11.0)]
        els.append(path(circles_d(buds, 4.2), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(circle(64.0, cy, 5.0, fill=WHITE, stroke=q["shade"], sw=0.95, role="detail"))
        els.append(path(circles_d([(28.0, 80.0), (100.0, 80.0)], 2.0), fill=p["base"], stroke="none"))
        els.append(dashed_circle(64.0, cy, 16.0, stroke=q["base"], sw=0.85, dash="2.5 2"))
        els.append(path(arrow_d(64.0, 22.0, 64.0, cy - 13.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 3:
        # Hepatic / pancreatic islet organoid portal-vein infusion into liver lobes
        els.append(path(
            "M 24 62 C 26 42 54 32 82 36 C 100 39 108 50 104 62 C 98 76 74 72 58 80 C 40 88 22 80 24 62 Z",
            fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour",
        ))
        els.append(line(62.0, 36.0, 58.0, 74.0, stroke=r["shade"], sw=1.0, dash="3 2", role="detail"))
        els.append(path("M 64 106 L 64 70 L 44 58 M 64 70 L 84 54 M 64 70 L 66 48", fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.5, role="contour"))
        # Infused organoid spheres lodging in sinusoidal branches (unique count/coords per sub)
        all_orgs = [(44.0, 58.0), (66.0, 48.0), (84.0, 54.0), (54.0, 64.0), (76.0, 62.0), (48.0, 48.0)]
        orgs = all_orgs[: 2 + sub]
        els.append(path(circles_d(orgs, 3.6 + sub * 0.2), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(circle(orgs[0][0], orgs[0][1], 1.5, fill=WHITE, stroke="none"))
        els.append(ellipse(76.0, 78.0, 6.0, 3.8, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(64.0, 102.0, 64.0, 82.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(64.0, 96.0, 2.2, fill=q["base"], stroke="none"))
    else:
        # Subcutaneous hydrogel matrix organoid plug with host neovascularization ingrowth
        els.append(rect(18.0, 74.0, 92.0, 26.0, rx=4.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(line(18.0, 88.0, 110.0, 88.0, stroke=r["base"], sw=1.0, dash="3 2", role="detail"))
        els.append(path("M 28 74 C 28 36 100 36 100 74 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        all_cpts = [(46.0, 58.0, 5.2), (65.0, 49.0, 5.8), (82.0, 59.0, 5.0), (61.0, 65.0, 4.4), (74.0, 64.0, 4.0), (52.0, 48.0, 4.0)]
        cpts = all_cpts[: 2 + sub]
        els.append(path(dots_d(cpts), fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(circle(65.0, 49.0, 2.2, fill=WHITE, stroke="none"))
        vessels = "M 42 86 Q 44 74 48 64 M 64 88 Q 64 74 64 60 M 84 86 Q 82 74 80 65"
        els.append(path(vessels, fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(32.0, 95.0, 42.0, 82.0, head=2.2) + " " + arrow_d(96.0, 95.0, 86.0, 82.0, head=2.2), fill="none", stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(dashed_circle(64.0, 58.0, 20.0, stroke=p["base"], sw=0.85, dash="3 2"))
    return els


# 23. Comparative Vertebrate Circulatory Systems (2-, 3-, and 4-Chamber Hearts)
def render_23_comparative_hearts(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = PALETTES["terracotta"]
    b = PALETTES["slate_blue"]
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:fish_2chamber, 1:amphibian_3chamber, 2:reptile_partial_septum, 3:mammal_4chamber, 4:evolution_2_3_4_strip
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Fish 2-chamber single-circuit heart (Sinus venosus -> Atrium -> Ventricle -> Gill bed -> Systemic bed)
        # Gill capillary loop at top
        els.append(ellipse(64.0, 28.0, 22.0, 8.5, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        # Systemic body capillary loop at bottom
        els.append(ellipse(64.0, 100.0, 24.0, 8.5, fill=b["tint"], stroke=b["stroke"], sw=1.35, role="contour"))
        # Single-circuit vascular loop left (deoxygenated into heart) & right (oxygenated to body)
        els.append(path("M 42 28 C 24 28 24 100 40 100", fill="none", stroke=b["stroke"], sw=1.5, role="contour"))
        els.append(path("M 86 28 C 104 28 104 100 88 100", fill="none", stroke=r["stroke"], sw=1.5, role="contour"))
        # 2-chamber heart (Atrium below, Ventricle above) on left limb + sinus venosus & bulbus arteriosus
        els.append(circle(30.0, 76.0 - sub * 1.6, 7.5 + sub * 1.1, fill=b["tint"], stroke=b["stroke"], sw=1.4, role="contour"))
        els.append(circle(30.0, 49.0 + sub * 1.1, 8.8 + sub * 1.0, fill=b["base"], stroke=b["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 50 28 L 78 28 M 50 100 L 78 100", fill="none", stroke=g["shade"], sw=0.95, dash="2.5 2", role="detail"))
        els.append(path(arrow_d(52.0, 22.0, 76.0, 22.0, head=2.6) + " " + arrow_d(76.0, 106.0, 52.0, 106.0, head=2.6), fill="none", stroke=g["stroke"], sw=1.15, role="detail"))
        els.append(path(arrow_d(96.0, 50.0 + sub * 2.0, 96.0, 70.0 + sub * 2.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    elif mode == 1:
        # Amphibian 3-chamber double-circuit heart (Right Atrium + Left Atrium -> Single Mixed Ventricle)
        # Pulmocutaneous bed top, systemic bed bottom
        els.append(ellipse(64.0, 25.0, 20.0, 7.5, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64.0, 103.0, 22.0, 7.5, fill=b["tint"], stroke=b["stroke"], sw=1.3, role="contour"))
        # Right atrium (deoxygenated blue), Left atrium (oxygenated red), Shared single ventricle (dusty_plum mixed!)
        els.append(circle(50.0, 52.0, 10.5, fill=b["tint"], stroke=b["stroke"], sw=1.4, role="contour"))
        els.append(circle(78.0, 52.0, 10.5, fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 64 Q 64 92 86 64 Q 64 56 42 64 Z", fill=PALETTES["dusty_plum"]["tint"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.5, role="contour"))
        # Mixing swirl arrows inside single ventricle
        els.append(path(arrow_d(54.0, 64.0, 66.0, 70.0 + sub * 2.2, head=2.4) + " " + arrow_d(74.0, 64.0, 62.0, 70.0 + sub * 2.2, head=2.4), fill="none", stroke=PALETTES["dusty_plum"]["stroke"], sw=1.1, role="detail"))
        # Vessel loops
        els.append(path("M 44 25 C 24 25 24 52 40 52 M 84 25 C 104 25 104 52 88 52", fill="none", stroke=g["stroke"], sw=1.3, role="detail"))
        els.append(path("M 42 103 C 24 103 24 72 44 72 M 86 103 C 104 103 104 72 84 72", fill="none", stroke=g["stroke"], sw=1.3, role="detail"))
    elif mode == 2:
        # Reptilian 3-chamber heart with partial muscular ventricular septum & twin aortic arches
        els.append(path(
            "M 64 34 C 84 30 98 44 96 64 C 94 84 78 102 64 104 C 50 102 34 84 32 64 C 30 44 44 30 64 34 Z",
            fill=PALETTES["dusty_plum"]["tint"], stroke=g["stroke"], sw=1.5, role="contour",
        ))
        # Left & right atria upper lobes
        els.append(ellipse(49.0, 48.0, 11.0, 10.0, fill=b["tint"], stroke=b["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(79.0, 48.0, 11.0, 10.0, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        # Partial interventricular muscular ridge (leaves incomplete gap at top of ventricle)
        sep_top = 78.0 - sub * 3.0
        els.append(line(64.0, 102.0, 64.0, sep_top, stroke=g["stroke"], sw=1.7, role="contour"))
        # Twin left & right systemic aortic arches crossing superiorly + pulmonary trunk & AV valves
        els.append(path("M 58 36 C 58 20 76 18 82 28 M 70 36 C 70 20 52 18 46 28", fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path(double_arrow_d(54.0, sep_top - 4.0, 74.0, sep_top - 4.0, head=2.4), fill="none", stroke=PALETTES["dusty_plum"]["stroke"], sw=1.1, dash="2 1.5", role="detail"))
        els.append(line(42.0, 58.0, 56.0, 58.0, stroke=b["stroke"], sw=1.15, role="detail"))
        els.append(line(72.0, 58.0, 86.0, 58.0, stroke=r["stroke"], sw=1.15, role="detail"))
    elif mode == 3:
        # Mammalian/Avian 4-chamber complete double-circuit heart (RA/RV deoxygenated slate_blue | LA/LV oxygenated terracotta)
        # Right half (deoxygenated)
        els.append(path("M 64 30 C 44 28 30 44 32 66 C 34 86 48 100 64 104 Z", fill=b["tint"], stroke=b["stroke"], sw=1.5, role="contour"))
        # Left half (oxygenated)
        els.append(path("M 64 30 C 84 28 98 44 96 66 C 94 86 80 100 64 104 Z", fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour"))
        # Complete interatrial + interventricular septum & AV valve plane
        els.append(line(64.0, 30.0, 64.0, 104.0, stroke=g["stroke"], sw=1.7, role="contour"))
        els.append(line(33.0, 60.0, 95.0, 60.0, stroke=g["stroke"], sw=1.3, dash="4 2.5", role="detail"))
        # Great vessels: Aortic arch & Pulmonary artery + Vena cava
        els.append(path("M 72 31 C 72 18 88 18 90 28", fill="none", stroke=r["stroke"], sw=1.6, role="contour"))
        els.append(path("M 54 31 C 54 20 38 20 36 29", fill="none", stroke=b["stroke"], sw=1.6, role="contour"))
        # Blood flow arrows down through AV valves
        dy = (sub - 2) * 2.8
        els.append(path(arrow_d(48.0, 48.0 + dy, 48.0, 76.0 + dy, head=2.8), fill="none", stroke=b["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(80.0, 48.0 + dy, 80.0, 76.0 + dy, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
    else:
        # Side-by-side evolutionary 2 -> 3 -> 4 chamber heart progression strip
        xs = [28.0, 64.0, 100.0]
        # 2-chamber (Fish)
        els.append(circle(xs[0], 54.0, 9.0, fill=b["tint"], stroke=b["stroke"], sw=1.3, role="contour"))
        els.append(circle(xs[0], 72.0, 9.0, fill=b["base"], stroke=b["stroke"], sw=1.3, role="contour"))
        # 3-chamber (Amphibian/Reptile)
        els.append(circle(xs[1] - 6.0, 53.0, 7.2, fill=b["tint"], stroke=b["stroke"], sw=1.25, role="contour"))
        els.append(circle(xs[1] + 6.0, 53.0, 7.2, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(xs[1], 72.0, 11.5, 9.5, fill=PALETTES["dusty_plum"]["tint"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.3, role="contour"))
        # 4-chamber (Mammal/Bird)
        els.append(rect(xs[2] - 11.0, 46.0, 11.0, 15.0, rx=3.0, fill=b["tint"], stroke=b["stroke"], sw=1.2, role="contour"))
        els.append(rect(xs[2], 46.0, 11.0, 15.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(rect(xs[2] - 11.0, 62.0, 11.0, 18.0, rx=3.0, fill=b["base"], stroke=b["stroke"], sw=1.2, role="contour"))
        els.append(rect(xs[2], 62.0, 11.0, 18.0, rx=3.0, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))
        # Evolutionary arrows between hearts
        els.append(path(arrow_d(40.0, 64.0, 49.0, 64.0, head=2.6) + " " + arrow_d(78.0, 64.0, 86.0, 64.0, head=2.6), fill="none", stroke=g["stroke"], sw=1.25, role="detail"))
        # Highlight bracket under selected evolutionary stage
        hx = xs[sub % 3]
        els.append(line(hx - 10.0, 90.0 + (sub // 3) * 4.0, hx + 10.0, 90.0 + (sub // 3) * 4.0, stroke=p["stroke"], sw=1.5, role="contour"))
    return els


# 24. Comparative Vertebrate Respiratory & Digestive Systems
def render_24_comp_resp_digest(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:fish_gill_countercurrent, 1:avian_air_sacs, 2:mammalian_alveolar_tree, 3:ruminant_4stomach, 4:hindgut_cecum_gut
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Fish countercurrent gill arch + primary filaments + secondary capillary lamellae (3..7 unique by sub)
        els.append(path("M 26 24 Q 44 64 26 104 L 36 104 Q 54 64 36 24 Z", fill=TISSUE_DARK, stroke=g["stroke"], sw=1.45, role="contour"))
        n_fil = 3 + sub
        for k in range(n_fil):
            fy = 30.0 + k * (68.0 / max(1, n_fil - 1))
            els.append(rect(44.0, fy - 4.0, 56.0, 8.0, rx=4.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
            els.append(line(52.0, fy, 92.0, fy, stroke=PALETTES["slate_blue"]["stroke"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(path(arrow_d(98.0, 20.0, 52.0, 20.0, head=2.8), fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(52.0, 108.0, 98.0, 108.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
    elif mode == 1:
        # Avian unidirectional respiratory system: trachea -> parabronchial lung + anterior & posterior air sacs
        els.append(line(20.0, 48.0, 54.0, 48.0, stroke=g["stroke"], sw=1.6, role="contour"))
        els.append(rect(52.0, 36.0, 28.0, 24.0, rx=4.0, fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        para = [f"M 56 {fmt(41 + k * 4.5)} L 76 {fmt(41 + k * 4.5)}" for k in range(4)]
        els.append(path(" ".join(para), fill="none", stroke=r["stroke"], sw=1.0, role="detail"))
        # Anterior (left-bottom) & Posterior (right) compliant air sacs varied monotonically with sub
        els.append(circle(36.0, 74.0, 10.0 + sub * 1.7, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(92.0, 68.0, 16.5 - sub * 1.6, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(path("M 48 48 L 40 62 M 80 48 L 88 56 M 48 76 Q 66 86 80 76", fill="none", stroke=g["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(76.0, 30.0, 56.0, 30.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(24.0, 42.0, 42.0, 42.0, head=2.4), fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # Mammalian dichotomous bronchial tree & terminal grape-like alveolar sac clusters
        els.append(line(64.0, 20.0, 64.0, 44.0, stroke=g["stroke"], sw=1.7, role="contour"))
        els.append(path("M 64 44 L 44 60 L 34 74 M 44 60 L 50 76 M 64 44 L 84 60 L 94 74 M 84 60 L 78 76", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        clusters = [(34.0, 84.0 - sub * 1.6), (50.0, 86.0 - sub * 1.6), (78.0, 86.0 - sub * 1.6), (94.0, 84.0 - sub * 1.6)]
        for cx_a, cy_a in clusters:
            els.append(circle(cx_a, cy_a, 6.8 + sub * 1.5, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
            els.append(path(circles_d([(cx_a - 2.8, cy_a - 2.0), (cx_a + 2.8, cy_a - 2.0), (cx_a, cy_a + 2.8)], 2.3), fill=WHITE, stroke=r["base"], sw=0.85, role="detail"))
        tr = [f"M 60 {fmt(24 + k * 4.5)} L 68 {fmt(24 + k * 4.5)}" for k in range(4)]
        els.append(path(" ".join(tr), fill="none", stroke=g["shade"], sw=1.0, role="detail"))
    elif mode == 3:
        # Ruminant 4-chambered foregut stomach (Rumen, Reticulum, Omasum, Abomasum)
        els.append(line(18.0, 44.0, 38.0, 50.0, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(46.0, 58.0, 22.0, 24.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(36.0, 84.0, 11.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(circle(78.0, 52.0, 12.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        els.append(path("M 78 65 C 94 65 104 78 96 92 C 88 102 68 96 66 82 Z", fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(46.0, 62.0, 68.0, 54.0, head=2.6) + " " + arrow_d(80.0, 60.0, 84.0, 76.0, head=2.6), fill="none", stroke=g["stroke"], sw=1.15, role="detail"))
        ch = [(46.0, 56.0), (36.0, 84.0), (78.0, 52.0), (84.0, 82.0), (62.0, 68.0)][sub]
        els.append(circle(ch[0], ch[1], 3.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(ch[0], ch[1], 7.0, stroke=p["stroke"], sw=0.9, dash="2 1.5"))
    else:
        # Comparative monogastric stomach + enlarged hindgut-fermenter cecum & coiled colon
        els.append(path("M 42 26 L 44 40 C 32 42 30 56 44 60 C 56 62 62 54 62 46", fill=r["tint"], stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(line(42.0, 22.0, 42.0, 32.0, stroke=g["stroke"], sw=1.3, role="detail"))
        coil = wave_pts(34.0, 82.0, 72.0, 4.0 + sub * 2.0, 2.5, n=24, phase=sub * 0.5)
        els.append(path(smooth_d(coil), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.55, role="contour"))
        els.append(path(
            "M 82 54 C 98 50 108 64 104 82 C 100 96 84 100 76 90 C 72 82 76 62 82 54 Z",
            fill=q["tint"], stroke=q["stroke"], sw=1.5, role="contour",
        ))
        h_cmds = [f"M 84 {fmt(60 + k * 7.5)} Q 92 {fmt(62 + k * 7.5)} 98 {fmt(60 + k * 7.5)}" for k in range(3 + sub % 3)]
        els.append(path(" ".join(h_cmds), fill="none", stroke=q["shade"], sw=1.05, role="detail"))
        # Cecal fermentation microbe dots & descending colon exit
        els.append(path(circles_d([(88.0, 72.0), (94.0, 78.0), (88.0, 85.0)], 2.0), fill=q["base"], stroke="none"))
        els.append(path("M 78 92 L 62 104 L 44 104", fill="none", stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(path(arrow_d(54.0, 52.0, 68.0, 62.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.05, role="detail"))
    return els


# ===========================================================================
# GROUP D: NEUROANATOMY ATLASES, HISTOLOGY, CLEARING & IMAGING (25-32)
# ===========================================================================

# 25. Human & Mouse Sagittal Brain Atlas Slices
def render_25_sagittal_brain(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:mouse_midsagittal, 1:human_midsagittal, 2:parasagittal_striatum, 3:dopamine_tract_overlay, 4:stereotaxic_ap_dv_grid
    sub = idx % 5
    els: List[str] = []

    if mode == 1:
        # Human mid-sagittal gyrencephalic brain (neocortex, corpus callosum, thalamus, brainstem, arbor vitae cerebellum)
        els.append(path(
            "M 24 62 C 22 36 42 20 68 22 C 92 24 108 40 106 62 C 104 76 92 84 78 82 "
            "C 66 80 56 76 48 80 C 34 86 24 76 24 62 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Corpus callosum C-arch
        els.append(path("M 44 54 C 52 40 76 40 84 52 C 74 47 54 47 44 54 Z", fill=WHITE, stroke=p["stroke"], sw=1.25, role="contour"))
        # Thalamus oval + brainstem (midbrain/pons/medulla)
        els.append(ellipse(64.0, 59.0, 11.0, 7.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(path("M 58 68 C 66 72 68 82 62 90 L 58 106 L 48 106 L 52 72 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.35, role="contour"))
        # Foliated cerebellum (arbor vitae) posterior-inferior
        els.append(circle(38.0, 84.0, 13.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(path("M 38 84 L 30 78 M 38 84 L 29 86 M 38 84 L 34 94", fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        # Highlighted sagittal structure + anterior cingulate sulcus & pituitary gland
        hl = [(92.0, 48.0), (64.0, 44.0), (64.0, 59.0), (38.0, 84.0), (59.0, 82.0)][sub]
        els.append(circle(hl[0], hl[1], 3.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(hl[0], hl[1], 7.0, stroke=r["base"], sw=0.9, dash="2 1.5"))
        els.append(circle(72.0, 74.0, 2.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
        return els

    # Mouse sagittal brain silhouette (olfactory bulb right, smooth lissencephalic cortex, foliated cerebellum left)
    els.append(path(
        "M 36 52 C 44 38 72 36 92 46 L 106 54 C 109 58 107 66 98 68 L 88 70 "
        "C 78 82 54 86 36 80 L 22 76 L 20 62 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
    ))
    # Foliated cerebellum on left
    els.append(ellipse(32.0, 56.0, 12.0, 13.5, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
    els.append(path("M 26 52 L 36 54 M 25 58 L 36 58 M 27 64 L 35 62", fill="none", stroke=q["stroke"], sw=1.0, role="detail"))
    # Corpus callosum & curved C-shaped Hippocampus arch
    els.append(path("M 48 52 Q 66 42 84 52", fill="none", stroke=WHITE, sw=1.7, role="contour"))
    els.append(path("M 50 56 C 56 48 68 48 66 60 C 64 66 56 64 52 59 Z", fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
    # Thalamus / Striatum oval
    if mode == 2:
        els.append(ellipse(76.0, 62.0, 10.0, 8.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        els.append(circle(62.0, 74.0, 5.0, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
    else:
        els.append(ellipse(62.0, 68.0, 10.5, 7.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.1, role="detail"))

    if mode == 3:
        # Mesolimbic / Nigrostriatal dopaminergic axonal projection tract (VTA/SNc -> Striatum/mPFC)
        els.append(circle(50.0, 73.0, 3.6, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        targets = [(78.0, 62.0), (92.0, 52.0), (62.0, 55.0), (84.0, 66.0), (74.0, 50.0)]
        tx, ty = targets[sub]
        els.append(path(f"M 52 72 Q 66 68 {fmt(tx)} {fmt(ty)}", fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(circle(tx, ty, 3.4, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif mode == 4:
        # Stereotaxic AP / DV coordinate grid & descending micro-injector needle
        els.append(path("M 20 30 L 108 30 M 64 20 L 64 98", fill="none", stroke=g["base"], sw=0.95, dash="3 2", role="detail"))
        nx = 54.0 + sub * 7.5
        els.append(line(nx, 20.0, nx, 60.0, stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(circle(nx, 60.0, 3.0, fill=r["base"], stroke="none"))
    else:
        # Highlighted landmark region dot + olfactory glomeruli & brainstem axis for mode 0 / 2
        lm = [(100.0, 60.0), (60.0, 55.0), (74.0, 44.0), (32.0, 56.0), (62.0, 68.0)][sub]
        els.append(circle(lm[0], lm[1], 3.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(dashed_circle(lm[0], lm[1], 6.2, stroke=r["base"], sw=0.85, dash="2 1.5"))
    return els


# 26. Coronal Mouse Brain Bregma Stereotaxic Atlas Sections
def render_26_coronal_bregma(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:bregma_p1_9_pfc, 1:bregma_p0_9_striatum, 2:bregma_m1_8_hippo, 3:bregma_m3_2_midbrain, 4:bregma_m6_0_cerebellum
    sub = idx % 5
    els: List[str] = []

    # Stereotaxic ML/DV coordinate crosshair frame
    els.append(line(64.0, 18.0, 64.0, 110.0, stroke=g["base"], sw=0.95, dash="3 2", role="detail"))
    els.append(line(18.0, 64.0, 110.0, 64.0, stroke=g["base"], sw=0.95, dash="3 2", role="detail"))

    if mode == 0:
        # Bregma +1.9 mm: Prefrontal cortex (mPFC, prelimbic, infralimbic, forceps minor)
        els.append(path(
            "M 64 28 C 82 28 94 42 94 64 C 94 84 82 96 64 94 C 46 96 34 84 34 64 C 34 42 46 28 64 28 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(ellipse(50.0, 58.0, 6.0, 12.0, fill=WHITE, stroke=p["base"], sw=1.1, role="detail"))
        els.append(ellipse(78.0, 58.0, 6.0, 12.0, fill=WHITE, stroke=p["base"], sw=1.1, role="detail"))
        els.append(rect(59.0, 38.0 + sub * 3.0, 10.0, 22.0, rx=2.5, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(50.0, 82.0, 7.0, 4.5, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(78.0, 82.0, 7.0, 4.5, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == 1:
        # Bregma +0.9 mm: Caudoputamen (striatum), Nucleus Accumbens, Corpus Callosum & Lateral Ventricles
        els.append(path(
            "M 64 26 C 88 26 104 42 104 66 C 104 88 86 98 64 96 C 42 98 24 88 24 66 C 24 42 40 26 64 26 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Corpus callosum arch + lateral ventricle crescents
        els.append(path("M 36 52 Q 64 36 92 52", fill="none", stroke=WHITE, sw=1.7, role="contour"))
        els.append(path("M 56 44 Q 54 54 58 62 M 72 44 Q 74 54 70 62", fill="none", stroke=g["stroke"], sw=1.4, role="contour"))
        # Bilateral caudoputamen (CPu) & ventral NAc
        els.append(ellipse(45.0, 64.0, 11.0, 13.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(83.0, 64.0, 11.0, 13.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(path(circles_d([(50.0, 82.0), (78.0, 82.0)], 4.5), fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
    elif mode == 2:
        # Bregma -1.8 mm: Dorsal Hippocampus (CA1/CA3/DG), Thalamus, Hypothalamus & BLA amygdala
        els.append(path(
            "M 64 26 C 90 26 106 42 106 66 C 106 88 88 100 64 98 C 40 100 22 88 22 66 C 22 42 38 26 64 26 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Iconic bilateral interlocking C-shaped Hippocampus (CA1-CA3 & Dentate Gyrus)
        els.append(path("M 36 52 C 44 40 58 42 60 52 C 56 58 44 58 38 54 Z", fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(path("M 92 52 C 84 40 70 42 68 52 C 72 58 84 58 90 54 Z", fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        # Central Thalamus oval & ventral 3rd ventricle + Hypothalamus
        els.append(ellipse(64.0, 68.0, 18.0, 11.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(line(64.0, 76.0, 64.0, 94.0, stroke=g["stroke"], sw=1.35, role="detail"))
        # Bilateral Basolateral Amygdala (BLA) nuclei
        els.append(path(circles_d([(37.0, 82.0), (91.0, 82.0)], 4.8), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="detail"))
    elif mode == 3:
        # Bregma -3.2 mm: Midbrain (Superior Colliculus, PAG, Aqueduct, VTA, Substantia Nigra pars compacta)
        els.append(path(
            "M 64 28 C 88 26 104 44 102 68 C 100 88 84 98 64 96 C 44 98 28 88 26 68 C 24 44 40 26 64 28 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Cerebral aqueduct & surrounding Periaqueductal Gray (PAG)
        els.append(circle(64.0, 54.0, 8.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(circle(64.0, 54.0, 2.8, fill=WHITE, stroke=g["stroke"], sw=1.0, role="detail"))
        # Ventral VTA + winged bilateral Substantia Nigra (SNc/SNr) + Superior Colliculus domes
        els.append(ellipse(64.0, 76.0, 6.0, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(path("M 42 78 Q 52 74 58 78 M 86 78 Q 76 74 70 78", fill="none", stroke=r["stroke"], sw=1.7, role="contour"))
        els.append(ellipse(50.0, 38.0, 9.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(78.0, 38.0, 9.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Bregma -6.0 mm: Coronal foliated Cerebellum lobules, 4th Ventricle & Pons/Brainstem
        els.append(path(
            "M 24 62 C 24 38 42 26 64 26 C 86 26 104 38 104 62 L 94 70 L 34 70 Z",
            fill=q["tint"], stroke=q["stroke"], sw=1.5, role="contour",
        ))
        fol = [f"M {fmt(30 + k * 4)} {fmt(38 + k * 8)} Q 64 {fmt(34 + k * 8)} {fmt(98 - k * 4)} {fmt(38 + k * 8)}" for k in range(3)]
        els.append(path(" ".join(fol), fill="none", stroke=q["shade"], sw=1.05, role="detail"))
        els.append(path("M 32 70 L 96 70 C 94 92 80 100 64 100 C 48 100 34 92 32 70 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64.0, 64.0), (74.0, 70.0), (64.0, 75.0), (54.0, 70.0)], fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        # Deep cerebellar nuclei (fastigial/interposed/dentate) & pontine nuclei
        els.append(path(circles_d([(48.0, 56.0), (80.0, 56.0)], 3.2), fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(ellipse(64.0, 86.0, 14.0, 5.5, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Stereotaxic targeted cannula/fiber track descending to hemisphere (varied by sub)
    if sub > 0:
        tx = 46.0 + (sub - 1) * 12.0
        ty = 48.0 + (sub % 3) * 12.0
        els.append(line(tx, 18.0, tx, ty, stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(circle(tx, ty, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    return els


# 27. Spinal Cord Transverse Butterfly-Horn Rexed Laminae
def render_27_spinal_cord(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:transverse_butterfly, 1:rexed_laminae_I_X, 2:ascending_descending_tracts, 3:drg_sensory_motor_roots, 4:hemisection_lesion
    sub = idx % 5
    els: List[str] = []

    # Transverse oval spinal cord white-matter outer funiculi with anterior median fissure
    rx_cord = 42.0 if mode != 3 else 33.0
    ry_cord = 31.0 if mode != 3 else 25.0
    els.append(ellipse(64.0, 64.0, rx_cord, ry_cord, fill=WHITE, stroke=g["stroke"], sw=1.55, role="contour"))
    # Dorsal median septum & ventral median fissure
    els.append(line(64.0, 64.0 - ry_cord, 64.0, 56.0, stroke=g["shade"], sw=1.05, role="detail"))
    els.append(line(64.0, 72.0, 64.0, 64.0 + ry_cord, stroke=g["stroke"], sw=1.35, role="detail"))

    # Symmetrical H-shaped butterfly gray matter (slender dorsal horns + broad ventral motor horns)
    sc = 0.8 if mode == 3 else 1.0
    bfly_d = (
        f"M {fmt(64 - 22 * sc)} {fmt(64 - 21 * sc)} C {fmt(64 - 14 * sc)} {fmt(64 - 20 * sc)} {fmt(64 - 12 * sc)} {fmt(64 - 6 * sc)} {fmt(64 - 6 * sc)} {fmt(64 - 5 * sc)} "
        f"L {fmt(64 + 6 * sc)} {fmt(64 - 5 * sc)} C {fmt(64 + 12 * sc)} {fmt(64 - 6 * sc)} {fmt(64 + 14 * sc)} {fmt(64 - 20 * sc)} {fmt(64 + 22 * sc)} {fmt(64 - 21 * sc)} "
        f"C {fmt(64 + 26 * sc)} {fmt(64 - 16 * sc)} {fmt(64 + 22 * sc)} {fmt(64 - 2 * sc)} {fmt(64 + 26 * sc)} {fmt(64 + 12 * sc)} "
        f"C {fmt(64 + 28 * sc)} {fmt(64 + 21 * sc)} {fmt(64 + 16 * sc)} {fmt(64 + 23 * sc)} {fmt(64 + 10 * sc)} {fmt(64 + 14 * sc)} "
        f"L {fmt(64 + 6 * sc)} {fmt(64 + 5 * sc)} L {fmt(64 - 6 * sc)} {fmt(64 + 5 * sc)} "
        f"L {fmt(64 - 10 * sc)} {fmt(64 + 14 * sc)} C {fmt(64 - 16 * sc)} {fmt(64 + 23 * sc)} {fmt(64 - 28 * sc)} {fmt(64 + 21 * sc)} {fmt(64 - 26 * sc)} {fmt(64 + 12 * sc)} "
        f"C {fmt(64 - 22 * sc)} {fmt(64 - 2 * sc)} {fmt(64 - 26 * sc)} {fmt(64 - 16 * sc)} {fmt(64 - 22 * sc)} {fmt(64 - 21 * sc)} Z"
    )
    els.append(path(bfly_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Central ependymal canal
    els.append(circle(64.0, 64.0, 2.5, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))

    if mode == 0:
        # Motor neuron somas in ventral horn + dorsal interneuron dots + cervical/thoracic/lumbar horn scale
        mn = [(44.0, 72.0 + sub * 2.0), (50.0, 77.0), (78.0, 77.0), (84.0, 72.0 + sub * 2.0)]
        els.append(path(circles_d(mn, 1.8 + sub * 0.35), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(path(circles_d([(44.0, 48.0), (84.0, 48.0)], 1.8), fill=r["base"], stroke="none"))
        els.append(path("M 38 64 L 46 64 M 82 64 L 90 64", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(dashed_circle(64.0, 64.0, 7.5 + sub * 2.0, stroke=p["base"], sw=0.85, dash="2 1.5"))
    elif mode == 1:
        # Rexed laminae I-VI stratified horizontal bands across right dorsal horn + VII-IX ventral pools
        lam_ys = [46.0, 50.0, 54.0, 58.0, 62.0]
        l_cmds = [f"M 76 {fmt(y)} L 88 {fmt(y)}" for y in lam_ys]
        els.append(path(" ".join(l_cmds), fill="none", stroke=r["stroke"], sw=1.05, role="detail"))
        # Highlighted Rexed lamina band shifted by sub
        hy = lam_ys[sub]
        els.append(rect(76.0, hy - 2.0, 12.0, 4.0, rx=1.0, fill=r["base"], stroke="none"))
        els.append(circle(81.0, 76.0, 4.5, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == 2:
        # White-matter ascending (dorsal columns, spinothalamic) & descending (corticospinal) tract zones
        # Dorsal column (gracilis/cuneatus)
        els.append(ellipse(57.0, 44.0, 4.5, 6.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(ellipse(71.0, 44.0, 4.5, 6.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
        # Lateral corticospinal tracts
        els.append(circle(33.0, 58.0 + (sub - 2) * 2.5, 5.2, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(circle(95.0, 58.0 + (sub - 2) * 2.5, 5.2, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
        # Ventral spinothalamic tracts
        els.append(ellipse(42.0, 86.0, 6.0, 3.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(86.0, 86.0, 6.0, 3.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="detail"))
    elif mode == 3:
        # Dorsal Root Ganglion (DRG) sensory afferent & ventral motor efferent nerve roots uniting into spinal nerve
        # Dorsal sensory root + DRG swelling (left & right)
        els.append(path("M 46 46 Q 32 42 20 56 M 82 46 Q 96 42 108 56", fill="none", stroke=q["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(30.0, 47.0, 5.5, 3.8, fill=q["base"], stroke=q["stroke"], sw=1.1, transform="rotate(-24 30 47)", role="contour"))
        els.append(ellipse(98.0, 47.0, 5.5, 3.8, fill=q["base"], stroke=q["stroke"], sw=1.1, transform="rotate(24 98 47)", role="contour"))
        # Ventral motor root exiting to join mixed spinal nerve
        els.append(path("M 44 76 Q 32 80 20 62 M 84 76 Q 96 80 108 62", fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        # Direction arrows showing sensory in / motor out
        els.append(path(arrow_d(100.0, 32.0 + sub * 2.0, 88.0, 36.0 + sub * 2.0, head=2.4) + " " + arrow_d(88.0, 88.0 - sub * 1.8, 100.0, 82.0 - sub * 1.8, head=2.4), fill="none", stroke=g["stroke"], sw=1.1, role="detail"))
    else:
        # Unilateral hemisection / contusion spinal cord injury cavity + reactive astroglial scar rim
        lx = 84.0 - (sub % 2) * 20.0
        ly = 62.0 + (sub - 2) * 3.0
        els.append(ellipse(lx, ly, 14.0, 12.0, fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(dashed_circle(lx, ly, 16.0, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, dash="2.5 2"))
        els.append(path(f"M {fmt(lx - 6)} {fmt(ly - 5)} L {fmt(lx + 6)} {fmt(ly + 5)} M {fmt(lx + 6)} {fmt(ly - 5)} L {fmt(lx - 6)} {fmt(ly + 5)}", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
    return els


# 28. Multi-Organ Tissue Microarray (TMA) Paraffin Block & Microtome Ribbon
def render_28_tma_microtome(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:tma_paraffin_block, 1:microtome_ribbon, 2:water_bath_pickup, 3:tissue_punch_trephine, 4:tma_glass_slide
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Paraffin embedding cassette block housing 4x4 to 5x4 cylindrical TMA core array
        els.append(rect(20.0, 26.0, 88.0, 76.0, rx=5.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(28.0, 34.0, 72.0, 60.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour"))
        cols = 4 + (sub % 2)
        rows = 4
        c1, c2, c3 = [], [], []
        for rw in range(rows):
            for cl_i in range(cols):
                cx = 37.0 + cl_i * (54.0 / max(1, cols - 1))
                cy = 43.0 + rw * 14.0
                if (rw + cl_i + sub) % 3 == 0:
                    c1.append((cx, cy))
                elif (rw + cl_i + sub) % 3 == 1:
                    c2.append((cx, cy))
                else:
                    c3.append((cx, cy))
        if c1:
            els.append(path(circles_d(c1, 4.0), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        if c2:
            els.append(path(circles_d(c2, 4.0), fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        if c3:
            els.append(path(circles_d(c3, 4.0), fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Orientation fiducial offset core + cassette grip ridges & barcode lines
        els.append(circle(24.0, 38.0, 2.2, fill=r["stroke"], stroke="none"))
        els.append(path("M 26 29 L 102 29 M 26 99 L 102 99", fill="none", stroke=g["shade"], sw=0.95, role="detail"))
        els.append(rect(24.0, 88.0, 4.0, 10.0, rx=1.0, fill=g["base"], stroke="none"))
    elif mode == 1:
        # Rotary microtome blade slicing continuous translucent paraffin ribbon of tissue sections
        # Paraffin chuck block on left
        els.append(rect(20.0, 42.0, 22.0, 44.0, rx=3.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(31.0, 64.0, 6.5, 11.0, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="detail"))
        # Angled steel microtome knife blade wedge
        els.append(polygon([(44.0, 24.0), (52.0, 24.0), (46.0, 56.0), (42.0, 56.0)], fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        # Continuous undulating paraffin section ribbon extending to the right (3-4 serial sections)
        n_sec = 3 + (sub % 2)
        for k in range(n_sec):
            sx = 47.0 + k * 15.5
            sy = 54.0 + math.sin(k * 1.1 + sub * 0.5) * 4.0
            els.append(rect(sx, sy, 15.0, 22.0, rx=1.0, fill=WHITE, stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(sx + 7.5, sy + 11.0, 4.2, 6.2, fill=r["tint"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(path(arrow_d(31.0, 26.0, 31.0, 38.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 2:
        # Paraffin ribbon floating on warm histology water bath with angled glass slide pickup
        els.append(rect(18.0, 56.0, 92.0, 46.0, rx=5.0, fill=PALETTES["slate_blue"]["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        # Floating serial ribbon sections on water meniscus
        rib_dx = (sub - 2) * 2.2
        for k in range(3):
            sx = cl(30.0 + rib_dx + k * 17.0, 20.0, 88.0)
            els.append(rect(sx, 50.0, 16.0, 10.0, rx=1.2, fill=WHITE, stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(sx + 8.0, 55.0, 2.5, fill=r["base"], stroke="none"))
        # Angled glass microscope slide dipping into bath to mount ribbon
        ang = -32.0 + (sub - 2) * 4.5
        els.append(rect(68.0, 28.0, 36.0, 14.0, rx=1.5, fill=WHITE, stroke=g["stroke"], sw=1.3, transform=f"rotate({fmt(ang)} 86 35)", role="contour"))
        els.append(path(arrow_d(84.0 + rib_dx * 0.5, 46.0, 92.0 + rib_dx * 0.5, 24.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
    elif mode == 3:
        # Hollow core-punch trephine transferring donor paraffin core into recipient TMA block
        els.append(rect(18.0, 68.0, 38.0, 32.0, rx=3.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(72.0, 68.0, 38.0, 32.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        # Donor tissue embedded in left block & recipient core sockets in right block
        els.append(ellipse(37.0, 84.0, 12.0, 8.0, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="detail"))
        els.append(path(circles_d([(82.0, 78.0), (96.0, 78.0), (82.0, 90.0), (96.0, 90.0)], 3.5), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        px = 58.0 + (sub - 2) * 3.0
        els.append(rect(px - 3.0, 22.0, 6.0, 34.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(rect(px - 6.0, 20.0, 12.0, 5.0, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.05, role="contour"))
        els.append(rect(px - 2.0, 48.0, 4.0, 10.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(path("M 37 64 Q 64 46 89 64", fill="none", stroke=p["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(circle(37.0, 84.0, 3.2, fill=WHITE, stroke=r["stroke"], sw=0.95, role="detail"))
    else:
        # H&E stained multi-tissue TMA glass microscope slide with frosted label end
        els.append(rect(18.0, 38.0, 92.0, 52.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(18.0, 38.0, 22.0, 52.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(path("M 23 50 L 35 50 M 23 58 L 33 58 M 23 66 L 35 66", fill="none", stroke=g["shade"], sw=1.05, role="detail"))
        els.append(rect(45.0, 43.0, 60.0, 42.0, rx=1.5, fill=PALETTES["dusty_plum"]["tint"], stroke=g["base"], sw=1.0, role="detail"))
        # Distinct TMA array grid dimensions per sub (4x3, 5x3, 5x4, 6x3, 4x4)
        dims = [(4, 3), (5, 3), (5, 4), (6, 3), (4, 4)][sub]
        g_cols, g_rows = dims
        cores_a, cores_b = [], []
        for rw in range(g_rows):
            for cl_i in range(g_cols):
                cx = 52.0 + cl_i * (46.0 / max(1, g_cols - 1))
                cy = 50.0 + rw * (28.0 / max(1, g_rows - 1))
                if (rw + cl_i) % 2 == 0:
                    cores_a.append((cx, cy))
                else:
                    cores_b.append((cx, cy))
        els.append(path(circles_d(cores_a, 2.8), fill=PALETTES["dusty_plum"]["base"], stroke=PALETTES["dusty_plum"]["stroke"], sw=0.85, role="detail"))
        els.append(path(circles_d(cores_b, 2.8), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(circle(29.0, 78.0, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(line(45.0, 88.0, 105.0, 88.0, stroke=g["base"], sw=0.9, role="detail"))
    return els


# 29. Cryostat OCT Embedding & Fresh-Frozen Sectioning
def render_29_cryostat_oct(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:oct_cryomold_chuck, 1:cryostat_blade_antiroll, 2:isopentane_snap_freeze, 3:pap_pen_fresh_slide, 4:serial_cryosection_stack
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Cryomold block filled with opaque white-blue OCT compound surrounding frozen tissue on metal specimen chuck
        els.append(rect(34.0, 82.0, 60.0, 10.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(56.0, 92.0, 16.0, 14.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(rect(38.0, 36.0, 52.0, 46.0, rx=4.0, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.5, role="contour"))
        els.append(rect(42.0, 40.0, 44.0, 38.0, rx=2.5, fill=WHITE, stroke=PALETTES["slate_blue"]["base"], sw=0.95, role="detail"))
        els.append(ellipse(64.0, 59.0 + (sub - 2) * 2.4, 15.0, 11.0, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(circle(64.0, 59.0 + (sub - 2) * 2.4, 4.0, fill=r["tint"], stroke="none"))
        els.append(line(42.0, 87.0, 86.0, 87.0, stroke=WHITE, sw=1.0, dash="3 2", role="detail"))
        els.append(path("M 96 26 L 106 26 M 101 21 L 101 31 M 97.5 22.5 L 104.5 29.5 M 104.5 22.5 L 97.5 29.5", fill="none", stroke=PALETTES["slate_blue"]["stroke"], sw=1.15, role="detail"))
    elif mode == 1:
        # Chilled cryostat chamber cutaway with specimen chuck advancing against steel knife + glass anti-roll plate
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=PALETTES["slate_blue"]["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(88.0, 26.0, 16.0, 10.0, rx=2.0, fill=WHITE, stroke=g["stroke"], sw=1.0, role="detail"))
        cy = 50.0 + sub * 3.0
        els.append(rect(28.0, cy, 24.0, 26.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(circle(40.0, cy + 13.0, 6.0, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(polygon([(58.0, 66.0), (88.0, 94.0), (74.0, 98.0), (54.0, 72.0)], fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(56.0, 52.0, 82.0, 76.0, stroke=p["stroke"], sw=1.3, dash="3 1.5", role="detail"))
        els.append(rect(60.0, 64.0, 16.0, 5.0, rx=1.0, fill=r["tint"], stroke=r["stroke"], sw=1.0, transform="rotate(42 68 66)", role="detail"))
        els.append(path(arrow_d(40.0, 28.0, 40.0, cy - 3.0, head=2.6), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 2:
        # Liquid-nitrogen Dewar bath chilling inner isopentane beaker for artifact-free snap-freezing
        els.append(rect(22.0, 38.0, 84.0, 68.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(26.0, 56.0, 76.0, 46.0, rx=3.0, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["base"], sw=1.1, role="detail"))
        els.append(rect(42.0, 44.0, 44.0, 46.0, rx=3.5, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(rect(44.0, 60.0, 40.0, 28.0, rx=2.0, fill=q["tint"], stroke=q["base"], sw=1.0, role="detail"))
        els.append(path("M 58 20 L 62 66 M 70 20 L 66 66", fill="none", stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(rect(56.0, 66.0 + sub * 1.5, 16.0, 12.0, rx=2.0, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(circle(64.0, 72.0 + sub * 1.5, 3.0, fill=r["base"], stroke="none"))
        wpts = wave_pts(30.0, 96.0, 30.0, 3.0, 2.5, n=16, phase=sub * 0.7)
        els.append(path(smooth_d(wpts), fill="none", stroke=PALETTES["slate_blue"]["base"], sw=1.1, role="detail"))
    elif mode == 3:
        # Fresh-frozen cryosection mounted on positively charged glass slide with hydrophobic PAP barrier ring
        els.append(rect(18.0, 38.0, 92.0, 52.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(18.0, 38.0, 20.0, 52.0, rx=2.5, fill=PALETTES["slate_blue"]["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(path("M 23 50 L 33 50 M 23 58 L 33 58 M 23 66 L 31 66", fill="none", stroke=g["shade"], sw=1.0, role="detail"))
        bx = 74.0 + (sub - 2) * 3.0
        els.append(path(
            f"M {fmt(bx - 22.0)} 64 A 22 18 0 1 0 {fmt(bx + 22.0)} 64 A 22 18 0 1 0 {fmt(bx - 22.0)} 64",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, dash="4 2", role="contour",
        ))
        els.append(ellipse(bx, 64.0, 12.0, 9.0, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(path(circles_d([(bx - 4.0, 62.0), (bx + 4.5, 65.0), (bx, 67.5)], 1.8), fill=q["base"], stroke="none"))
        els.append(circle(bx, 64.0, 3.2, fill=WHITE, stroke=r["base"], sw=0.85, role="detail"))
        els.append(line(42.0, 84.0, 104.0, 84.0, stroke=g["base"], sw=0.85, role="detail"))
    else:
        # Isometric serial cryosection stack (unique slice count & offset per sub 0..4)
        n_st = [3, 4, 5, 4, 5][sub]
        dx_s = (sub - 2) * 1.6
        for k in range(n_st):
            yo = 92.0 - k * (56.0 / max(1, n_st - 1))
            spal = p if k % 2 == 0 else q
            els.append(polygon([(cl(26.0 + dx_s), yo), (64.0, yo - 11.0), (cl(102.0 + dx_s), yo), (64.0, yo + 11.0)], fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour"))
            els.append(ellipse(64.0 + dx_s * 0.5, yo, 16.0 - k * 1.1, 5.8 - k * 0.25, fill=spal["tint"], stroke=spal["stroke"], sw=1.15, role="detail"))
        els.append(path(arrow_d(21.0, 92.0, 21.0, 32.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(circle(64.0 + dx_s * 0.5, 92.0, 2.5, fill=r["base"], stroke="none"))
    return els


# 30. Whole-Mount Tissue Clearing & Light-Sheet Transparency Chamber
def render_30_tissue_clearing(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:opaque_vs_cleared_grid, 1:lightsheet_orthogonal_chamber, 2:dual_sided_lightsheet, 3:electrophoretic_hydrogel, 4:3d_cleared_zstack
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Before/After refractive index matching: opaque tissue (left) vs transparent cleared brain over alignment grid (right)
        els.append(rect(66.0, 30.0, 42.0, 68.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour"))
        g_cmds = [f"M {fmt(74 + k * 8)} 30 L {fmt(74 + k * 8)} 98" for k in range(4)] + [f"M 66 {fmt(40 + k * 12)} L 108 {fmt(40 + k * 12)}" for k in range(5)]
        els.append(path(" ".join(g_cmds), fill="none", stroke=g["base"], sw=0.9, role="detail"))
        els.append(ellipse(38.0, 64.0, 17.0, 22.0, fill=TISSUE_DARK, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(line(38.0, 44.0, 38.0, 84.0, stroke=g["shade"], sw=1.1, role="detail"))
        els.append(ellipse(38.0, 89.0, 9.0, 5.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(87.0, 64.0, 17.0, 22.0, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(dashed_circle(87.0, 64.0 + (sub - 2) * 1.5, 9.0, stroke=q["stroke"], sw=1.05, dash="2.5 2"))
        els.append(path(arrow_d(53.0, 64.0, 67.0, 64.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    elif mode == 1:
        # Orthogonal light-sheet fluorescence microscopy (LSFM) immersion cuvette chamber
        els.append(rect(34.0, 36.0, 60.0, 62.0, rx=4.0, fill=p["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(line(64.0, 18.0, 64.0, 52.0, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(58.0, 18.0, 12.0, 6.0, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(64.0, 66.0, 13.0, 15.0, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18.0, 58.0, 14.0, 16.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        sy = 66.0 + (sub - 2) * 3.0
        els.append(polygon([(32.0, sy - 6.0), (64.0, sy - 1.5), (94.0, sy - 6.0), (94.0, sy + 6.0), (64.0, sy + 1.5), (32.0, sy + 6.0)], fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(rect(56.0, 99.0, 16.0, 11.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(64.0, sy + 4.0, 64.0, 97.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
    elif mode == 2:
        # Dual-sided bilateral light-sheet excitation eliminating shadowing across large cleared specimen
        els.append(rect(34.0, 34.0, 60.0, 60.0, rx=4.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(18.0, 56.0, 13.0, 16.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(rect(97.0, 56.0, 13.0, 16.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        waist = 64.0 + (sub - 2) * 3.0
        els.append(polygon([(31.0, 58.0), (waist, 63.0), (waist, 65.0), (31.0, 70.0)], fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(polygon([(97.0, 58.0), (waist, 63.0), (waist, 65.0), (97.0, 70.0)], fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(circle(64.0, 64.0, 15.0, fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(circle(waist, 64.0, 3.0, fill=r["base"], stroke="none"))
        els.append(rect(56.0, 96.0, 16.0, 10.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.15, role="contour"))
    elif mode == 3:
        # Active electrophoretic hydrogel tissue-clearing chamber with Pt electrodes & lipid micelle extraction
        els.append(rect(22.0, 32.0, 84.0, 64.0, rx=5.0, fill=p["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(rect(28.0, 40.0, 5.0, 48.0, rx=1.5, fill=PALETTES["slate_blue"]["base"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.15, role="contour"))
        els.append(rect(95.0, 40.0, 5.0, 48.0, rx=1.5, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(circle(64.0, 64.0, 16.0, fill=WHITE, stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(dashed_circle(64.0, 64.0, 21.0, stroke=q["base"], sw=0.9, dash="3 2"))
        m_pts = [(75.0 + k * 4.0 + (sub - 2) * 2.0, 54.0 + (k % 3) * 10.0 + (sub - 2) * 2.2, 2.0) for k in range(4)]
        els.append(path(dots_d(m_pts), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(40.0, 25.0, 88.0, 25.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.3, role="detail"))
        els.append(line(36.0, 90.0, 92.0, 90.0, stroke=p["base"], sw=1.0, dash="2.5 2", role="detail"))
    else:
        # 3D optical Z-stack planes slicing through cleared fluorescent vasculature/axons (unique curve/count per sub)
        n_pl = [3, 4, 3, 4, 5][sub]
        for k in range(n_pl):
            yo = 92.0 - k * (54.0 / max(1, n_pl - 1))
            els.append(polygon([(24.0, yo), (64.0, yo - 11.0), (104.0, yo), (64.0, yo + 11.0)], fill=p["tint"] if k == 0 else WHITE, stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(path(f"M 46 {fmt(yo)} Q 64 {fmt(yo - 6 + (k + sub) * 1.4)} 82 {fmt(yo)}", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(path(arrow_d(107.0, 92.0, 107.0, 32.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.3, role="detail"))
        els.append(circle(64.0, 92.0, 2.2, fill=q["base"], stroke="none"))
    return els


# 31. Generic Whole-Body Bioluminescence / Fluorescence Optical Imaging (Zero Trademarks!)
def render_31_optical_biolum(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = PALETTES["terracotta"]
    y = PALETTES["muted_ochre"]
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:supine_biolum_contours, 1:light_tight_cabinet, 2:dual_spectral_fluor, 3:longitudinal_radiance, 4:ex_vivo_organ_dish
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Supine mouse silhouette on dark imaging stage with concentric photon-flux radiance contour rings
        els.append(rect(20.0, 18.0, 88.0, 92.0, rx=5.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        # Dorsal/supine mouse body outline centered
        els.append(path(
            "M 64 26 C 72 32 78 46 78 64 C 78 80 72 88 64 88 C 56 88 50 80 50 64 C 50 46 56 32 64 26 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour",
        ))
        els.append(path("M 64 88 Q 68 98 62 106", fill="none", stroke=g["shade"], sw=1.35, role="detail"))
        els.append(path(circles_d([(54.0, 37.0), (74.0, 37.0)], 3.2), fill=WHITE, stroke=g["stroke"], sw=1.05, role="detail"))
        # Bioluminescent luciferase radiance hotspot concentric contour bands (site varied by sub)
        sites = [(64.0, 56.0), (64.0, 70.0), (57.0, 64.0), (70.0, 62.0), (64.0, 36.0)]
        hx, hy = sites[sub]
        els.append(circle(hx, hy, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(hx, hy, 7.5, fill=y["base"], stroke=y["stroke"], sw=1.0, role="detail"))
        els.append(circle(hx, hy, 3.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
        # Right-side radiance calibration color-bar scale
        els.append(rect(96.0, 30.0, 6.0, 18.0, fill=r["base"], stroke=g["stroke"], sw=0.85, role="detail"))
        els.append(rect(96.0, 48.0, 6.0, 18.0, fill=y["base"], stroke=g["stroke"], sw=0.85, role="detail"))
        els.append(rect(96.0, 66.0, 6.0, 18.0, fill=p["base"], stroke=g["stroke"], sw=0.85, role="detail"))
    elif mode == 1:
        # Light-tight optical imaging cabinet cutaway: cooled CCD camera lens, filter wheel & heated stage
        els.append(rect(22.0, 22.0, 84.0, 86.0, rx=5.0, fill=g["tint"], stroke=g["stroke"], sw=1.55, role="contour"))
        # Cooled CCD camera housing & objective lens at top
        els.append(rect(48.0, 26.0, 32.0, 14.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(polygon([(56.0, 40.0), (72.0, 40.0), (68.0, 48.0), (60.0, 48.0)], fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        # Optical field-of-view cone onto heated anesthesia stage
        els.append(polygon([(60.0, 48.0), (68.0, 48.0), (96.0, 88.0), (32.0, 88.0)], fill=y["tint"], stroke=y["base"], sw=1.0, role="detail"))
        els.append(rect(28.0, 88.0, 72.0, 8.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        # Mouse on stage emitting photons upward
        mx = 64.0 + (sub - 2) * 4.0
        els.append(ellipse(mx, 83.0, 13.0, 5.0, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(circle(mx, 82.0, 3.2, fill=r["base"], stroke="none"))
        els.append(path(arrow_d(mx, 78.0, 64.0, 52.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 1.5", role="detail"))
    elif mode == 2:
        # Dual-channel near-infrared fluorescence excitation & Stokes-shifted emission paths
        els.append(rect(20.0, 22.0, 88.0, 84.0, rx=5.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        # Excitation lamp (left) -> specimen -> emission bandpass filter & detector (right)
        els.append(rect(26.0, 30.0, 16.0, 12.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(86.0, 30.0, 16.0, 12.0, rx=2.0, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(64.0, 84.0, 22.0, 11.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0 + (sub - 2) * 3.5, 83.0, 4.8, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(38.0, 44.0, 60.0, 78.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(68.0, 78.0, 90.0, 44.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        # Bandpass optical filter element in emission path
        els.append(rect(76.0, 52.0, 14.0, 4.5, rx=1.2, fill=y["base"], stroke=y["stroke"], sw=0.95, transform="rotate(-30 83 54)", role="detail"))
    elif mode == 3:
        # Longitudinal 3-timepoint bioluminescent tumor burden radiance progression (Day 7 -> Day 14 -> Day 21)
        radii = [3.2, 6.0, 9.2] if sub < 3 else [8.8, 5.5, 2.8]  # progression vs therapy regression
        for k, (cx_m, rr) in enumerate(zip((32.0, 64.0, 96.0), radii)):
            els.append(ellipse(cx_m, 64.0, 11.5, 24.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.3, role="contour"))
            els.append(circle(cx_m, 64.0 + (sub - 2) * 1.5, rr, fill=r["base"] if k == 2 else y["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(44.0, 64.0, 51.0, 64.0, head=2.4) + " " + arrow_d(76.0, 64.0, 83.0, 64.0, head=2.4), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(22.0, 98.0, 106.0, 98.0, stroke=g["stroke"], sw=1.25, role="detail"))
    else:
        # Ex-vivo excised multi-organ bioluminescence petri dish biodistribution assay
        els.append(circle(64.0, 64.0, 43.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 64.0, 38.0, fill=WHITE, stroke=g["base"], sw=1.0, role="detail"))
        organs = [(48.0, 48.0), (80.0, 48.0), (48.0, 78.0), (80.0, 78.0), (64.0, 63.0)]
        for k, (ox, oy) in enumerate(organs):
            hot = (k == sub or k == (sub + 2) % 5)
            els.append(ellipse(ox, oy, 8.5, 6.0, fill=r["base"] if hot else TISSUE_DARK, stroke=r["stroke"] if hot else g["stroke"], sw=1.15, role="contour"))
            if hot:
                els.append(circle(ox, oy, 3.0, fill=y["base"], stroke="none"))
    return els


# 32. Micro-CT / Micro-PET / Small-Animal MRI Bore Gantry
def render_32_small_animal_imaging(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:mri_bore_cradle, 1:microct_gantry, 2:pet_coincidence_ring, 3:fused_pet_ct_tomogram, 4:microct_trabecular_bone
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Superconducting preclinical MRI cylindrical bore gantry with sliding heated animal cradle & RF coil
        els.append(circle(58.0, 58.0, 34.0, fill=g["tint"], stroke=g["stroke"], sw=1.55, role="contour"))
        els.append(circle(58.0, 58.0, 18.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        # Base pedestal
        els.append(rect(28.0, 88.0, 60.0, 14.0, rx=3.0, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        # Sliding small-animal cradle bed extending out right
        slide = sub * 2.5
        els.append(rect(46.0 + slide, 62.0, 52.0 - slide * 0.4, 7.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Mouse + surface RF saddle coil inside bore
        els.append(ellipse(60.0 + slide * 0.5, 57.5, 9.0, 4.5, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(path(f"M {fmt(52 + slide * 0.5)} 56 Q {fmt(60 + slide * 0.5)} 46 {fmt(68 + slide * 0.5)} 56", fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        # B0 magnetic field lines + cryogenic helium port dome
        els.append(path(arrow_d(46.0, 20.0, 72.0, 20.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(rect(52.0, 24.0, 12.0, 5.0, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.0, role="detail"))
    elif mode == 1:
        # Rotating micro-CT X-ray tube source + cone beam + flat-panel detector around mouse bed
        els.append(dashed_circle(64.0, 64.0, 40.0, stroke=g["base"], sw=1.15, dash="4 3"))
        rot = math.radians(-20.0 + sub * 18.0)
        sx, sy = cl(64.0 - 38.0 * math.cos(rot)), cl(64.0 - 38.0 * math.sin(rot))
        dx, dy = cl(64.0 + 38.0 * math.cos(rot)), cl(64.0 + 38.0 * math.sin(rot))
        nx, ny = -math.sin(rot), math.cos(rot)
        els.append(polygon([(sx, sy), (cl(dx + 14.0 * nx), cl(dy + 14.0 * ny)), (cl(dx - 14.0 * nx), cl(dy - 14.0 * ny))], fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["base"], sw=1.0, role="detail"))
        els.append(circle(sx, sy, 6.5, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(circle(sx, sy, 2.4, fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(line(cl(dx + 16.0 * nx), cl(dy + 16.0 * ny), cl(dx - 16.0 * nx), cl(dy - 16.0 * ny), stroke=p["stroke"], sw=1.7, role="contour"))
        els.append(circle(64.0, 64.0, 11.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 64.0, 4.0, fill=WHITE, stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(52.0, 22.0, 76.0, 22.0, head=2.6), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    elif mode == 2:
        # Micro-PET scintillator detector ring with 511 keV opposing gamma-ray coincidence lines of response (LOR)
        n_det = 12
        for k in range(n_det):
            a = math.radians(k * (360.0 / n_det))
            bx, by = cl(64.0 + 40.0 * math.cos(a)), cl(64.0 + 40.0 * math.sin(a))
            hit = (k in (sub % 6, (sub % 6) + 6))
            els.append(circle(bx, by, 4.6, fill=r["base"] if hit else g["tint"], stroke=r["stroke"] if hit else g["stroke"], sw=1.15, role="contour"))
        # Central positron annihilation hotspot & back-to-back 180-deg coincidence photon rays
        els.append(circle(64.0, 64.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        a_hit = math.radians((sub % 6) * 30.0)
        x1, y1 = cl(64.0 + 35.0 * math.cos(a_hit)), cl(64.0 + 35.0 * math.sin(a_hit))
        x2, y2 = cl(64.0 - 35.0 * math.cos(a_hit)), cl(64.0 - 35.0 * math.sin(a_hit))
        els.append(line(x1, y1, x2, y2, stroke=r["stroke"], sw=1.4, dash="3 2", role="contour"))
        els.append(circle(64.0, 64.0, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
    elif mode == 3:
        # Fused PET/CT coronal small-animal tomogram slice (grayscale skeletal ribs + FDG metabolic hotspots)
        els.append(rect(22.0, 18.0, 84.0, 92.0, rx=5.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
        # Coronal body contour + spine & ribcage
        els.append(ellipse(64.0, 64.0, 24.0, 38.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(64.0, 32.0, 64.0, 96.0, stroke=g["shade"], sw=1.4, role="detail"))
        ribs = [f"M 50 {fmt(46 + k * 7)} Q 64 {fmt(43 + k * 7)} 78 {fmt(46 + k * 7)}" for k in range(4)]
        els.append(path(" ".join(ribs), fill="none", stroke=g["base"], sw=1.0, role="detail"))
        # FDG PET hypermetabolic uptake foci + calibration SUV scale bar on right
        foci = [(64.0, 36.0, 4.5), (67.0, 54.0, 5.0), (64.0, 86.0, 4.2), (52.0, 68.0 + (sub - 2) * 2.5, 4.8)]
        els.append(path(dots_d(foci), fill=r["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="contour"))
        els.append(rect(95.0, 30.0, 5.0, 20.0, fill=r["base"], stroke=g["stroke"], sw=0.85, role="detail"))
        els.append(rect(95.0, 50.0, 5.0, 20.0, fill=PALETTES["muted_ochre"]["base"], stroke=g["stroke"], sw=0.85, role="detail"))
        els.append(rect(95.0, 70.0, 5.0, 20.0, fill=p["base"], stroke=g["stroke"], sw=0.85, role="detail"))
    else:
        # High-resolution micro-CT trabecular bone porosity cross-section (cortical shell + spongy trabecular lattice)
        els.append(circle(64.0, 64.0, 42.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.6, role="contour"))
        els.append(circle(64.0, 64.0, 31.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(dashed_circle(64.0, 64.0, 36.5, stroke=g["base"], sw=0.85, dash="3 2.5"))
        n_tr = 7 - (sub % 4)
        for k in range(n_tr):
            a1 = math.radians(k * (360.0 / n_tr) + sub * 11.0)
            a2 = math.radians((k + 2) * (360.0 / n_tr) + sub * 11.0)
            els.append(path(
                f"M {fmt(64 + 30 * math.cos(a1))} {fmt(64 + 30 * math.sin(a1))} Q {fmt(64 + 8 * math.cos(a1 + 0.5))} {fmt(64 + 8 * math.sin(a1 + 0.5))} {fmt(64 + 30 * math.cos(a2))} {fmt(64 + 30 * math.sin(a2))}",
                fill="none", stroke=p["stroke"], sw=1.35, role="contour",
            ))
        els.append(circle(64.0, 64.0, 8.0 + sub * 1.1, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
    return els


# ===========================================================================
# GROUP E: DEVELOPMENTAL BIOLOGY & MORPHOGENESIS MECHANISMS (33-40)
# ===========================================================================

# 33. Developmental Hox Collinearity & Body-Axis Segmentation Map
def render_33_hox_collinearity(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    hox_cols = [
        PALETTES["slate_blue"],
        PALETTES["sage_teal"],
        PALETTES["muted_ochre"],
        PALETTES["terracotta"],
        PALETTES["dusty_plum"],
    ]
    mode = idx // 5  # 0:linear_3p_5p_collinearity, 1:drosophila_parasegments, 2:mammalian_4cluster_spine, 3:temporal_chromatin_wave, 4:homeotic_shift
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # 3'->5' Hox chromosomal locus boxes aligned directly to anterior->posterior embryo expression domains
        els.append(line(18.0, 36.0, 110.0, 36.0, stroke=g["stroke"], sw=1.4, role="contour"))
        n_g = 5
        for k in range(n_g):
            hp = hox_cols[k]
            bx = 22.0 + k * 17.5
            # Gene box on chromosome (top)
            els.append(rect(bx, 28.0, 14.0, 15.0, rx=2.5, fill=hp["base"], stroke=hp["stroke"], sw=1.2, role="contour"))
            # Nested anterior-posterior expression bar in embryo (bottom)
            dy = 64.0 + k * 7.5
            bx_bar = cl(bx + (sub - 2) * 2.2, 18.0, 96.0)
            els.append(rect(bx_bar, dy, 108.0 - bx_bar, 6.0, rx=2.0, fill=hp["tint"], stroke=hp["stroke"], sw=1.05, role="detail"))
            # Vertical collinearity projection tie-line
            els.append(line(bx + 7.0, 43.0, bx + 7.0, dy, stroke=hp["base"], sw=0.9, dash="2 2", role="detail"))
    elif mode == 1:
        # Segmented Drosophila embryonic body (head, T1-T3 thorax, A1-A8 abdomen) mapped to ANT-C & BX-C clusters
        els.append(ellipse(64.0, 78.0, 44.0, 18.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        for k in range(5):
            hp = hox_cols[k]
            sx = 28.0 + k * 15.0
            els.append(rect(sx, 63.0, 14.0, 30.0, rx=2.0, fill=hp["tint"], stroke=hp["stroke"], sw=1.1, role="detail"))
            # Corresponding ANT-C / BX-C cluster gene box above
            els.append(rect(sx, 26.0 + (sub % 2) * 2.0, 13.0, 12.0, rx=2.0, fill=hp["base"], stroke=hp["stroke"], sw=1.1, role="contour"))
            els.append(line(sx + 6.5, 40.0, sx + 6.5, 62.0, stroke=hp["base"], sw=0.9, dash="2 2", role="detail"))
        # Break separating ANT-C and BX-C + active parasegment highlight dot shifted by sub
        els.append(line(64.0, 22.0, 64.0, 46.0, stroke=g["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(circle(35.0 + sub * 15.0, 102.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 2:
        # Mammalian 4 paralogous Hox clusters (HoxA/B/C/D) stacked above vertebral column (C/T/L/S)
        # Authentic distinct paralog loss patterns per sub
        loss_sets = [
            {(0, 3), (2, 1)},
            {(1, 2), (3, 0)},
            {(0, 1), (2, 4), (3, 1)},
            {(1, 4), (2, 0)},
            {(0, 2), (1, 0), (3, 3)},
        ]
        lost = loss_sets[sub]
        for row in range(4):
            ry = 24.0 + row * 12.5
            els.append(line(20.0, ry + 4.0, 108.0, ry + 4.0, stroke=g["base"], sw=1.0, role="detail"))
            for col in range(5):
                if (row, col) in lost:
                    continue
                hp = hox_cols[col]
                els.append(rect(24.0 + col * 17.0, ry, 11.0, 8.0, rx=1.8, fill=hp["base"], stroke=hp["stroke"], sw=0.95, role="contour"))
        els.append(path("M 22 86 Q 64 78 106 88", fill="none", stroke=g["stroke"], sw=1.5, role="contour"))
        for k in range(5):
            hp = hox_cols[k]
            els.append(rect(24.0 + k * 16.5, 92.0, 14.5, 11.0, rx=2.5, fill=hp["tint"], stroke=hp["stroke"], sw=1.15, role="contour"))
    elif mode == 3:
        # Temporal collinearity: 3' active open euchromatin TAD expanding progressively into 5' condensed Polycomb TAD
        split_x = 40.0 + sub * 11.0
        els.append(rect(20.0, 26.0, split_x - 20.0, 34.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(rect(split_x + 2.0, 26.0, 106.0 - split_x, 34.0, rx=4.0, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        # Chromatin fiber & active vs silenced gene boxes
        els.append(line(20.0, 43.0, 108.0, 43.0, stroke=g["stroke"], sw=1.35, role="detail"))
        for k in range(5):
            gx = 26.0 + k * 16.0
            active = gx + 6.0 < split_x
            hp = hox_cols[k]
            els.append(rect(gx, 37.0, 11.0, 12.0, rx=2.0, fill=hp["base"] if active else g["base"], stroke=hp["stroke"] if active else g["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(24.0, 74.0, cl(split_x + 10.0, 40.0, 104.0), 74.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        # Histone activation wave trace
        els.append(path(f"M 22 96 L {fmt(split_x)} 96 L {fmt(cl(split_x + 6))} 84 L 106 84", fill="none", stroke=q["stroke"], sw=1.35, role="detail"))
    else:
        # Homeotic anterior/posterior boundary shift perturbation (loss-of-function vs gain-of-function)
        # Wild-type axial domain row (top)
        for k in range(4):
            hp = hox_cols[k]
            els.append(rect(22.0 + k * 21.0, 32.0, 20.0, 18.0, rx=2.5, fill=hp["tint"], stroke=hp["stroke"], sw=1.25, role="contour"))
        # Mutant shifted domain row (bottom) — segment k expanded anteriorly or posteriorly
        shift = (sub - 2) * 5.0
        bounds = [22.0, cl(43.0 + shift, 30.0, 56.0), cl(64.0 + shift, 50.0, 78.0), cl(85.0 + shift, 72.0, 96.0), 106.0]
        for k in range(4):
            hp = hox_cols[k]
            els.append(rect(bounds[k], 76.0, max(6.0, bounds[k + 1] - bounds[k] - 1.0), 18.0, rx=2.5, fill=hp["base"] if k == 2 else hp["tint"], stroke=hp["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(64.0, 54.0, cl(64.0 + shift * 1.4, 34.0, 94.0), 72.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
    return els


# 34. Neural Crest Delamination & Migration Streams
def render_34_neural_crest(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:neural_tube_emt_streams, 1:cranial_crest_streams, 2:trunk_rostral_somite, 3:enteric_gut_wave, 4:multipotent_lineage
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Transverse neural tube + notochord + overlying ectoderm with delaminating dorsal neural crest streams
        # Dorsal surface ectoderm arch
        els.append(path("M 18 38 Q 64 26 110 38", fill="none", stroke=g["stroke"], sw=1.45, role="contour"))
        # Hollow oval neural tube + ventral circular notochord
        els.append(ellipse(64.0, 58.0, 12.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64.0, 58.0, 4.0, 10.0, fill=WHITE, stroke=p["base"], sw=1.0, role="detail"))
        els.append(circle(64.0, 88.0, 7.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        # Flanking somites
        els.append(ellipse(32.0, 76.0, 12.0, 15.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(96.0, 76.0, 12.0, 15.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.25, role="contour"))
        # Dorsolateral & ventromedial migrating neural crest cell streams (terracotta/accent dots + paths)
        els.append(path("M 58 40 Q 38 40 24 52 M 70 40 Q 90 40 104 52", fill="none", stroke=r["stroke"], sw=1.25, dash="2.5 2", role="detail"))
        els.append(path("M 56 44 Q 44 62 46 88 M 72 44 Q 84 62 82 88", fill="none", stroke=q["stroke"], sw=1.25, dash="2.5 2", role="detail"))
        nc_cells = [
            (46.0 - sub * 1.5, 42.0), (34.0 - sub * 1.2, 47.0),
            (82.0 + sub * 1.5, 42.0), (94.0 + sub * 1.2, 47.0),
            (48.0, 62.0 + sub * 2.0), (80.0, 62.0 + sub * 2.0),
        ]
        els.append(path(circles_d(nc_cells, 2.5), fill=r["base"], stroke=r["stroke"], sw=0.85, role="contour"))
    elif mode == 1:
        # Cranial neural crest streams (trigeminal r1-r2, hyoid r4, branchial r6) migrating into pharyngeal arches
        # Hindbrain rhombomere column on top
        for k in range(6):
            rx = 22.0 + k * 14.0
            els.append(rect(rx, 24.0, 13.0, 16.0, rx=2.5, fill=p["tint"] if k % 2 == 0 else WHITE, stroke=p["stroke"], sw=1.2, role="contour"))
        # Three separated cranial neural crest migration streams (separated by crest-free r3/r5 zones)
        stream_xs = [32.0, 62.0, 90.0]
        stream_pals = [r, q, PALETTES["muted_ochre"]]
        for k, (sx, sp_p) in enumerate(zip(stream_xs, stream_pals)):
            dx = (sub - 2) * 1.5
            els.append(path(f"M {fmt(sx)} 40 Q {fmt(sx + 4 + dx)} 62 {fmt(sx + 2)} 80", fill="none", stroke=sp_p["stroke"], sw=1.55, role="contour"))
            els.append(ellipse(sx + 2.0, 92.0, 11.0, 9.0, fill=sp_p["tint"], stroke=sp_p["stroke"], sw=1.3, role="contour"))
            els.append(path(circles_d([(sx + 1.0, 54.0), (sx + 3.0, 68.0)], 2.3), fill=sp_p["base"], stroke="none"))
    elif mode == 2:
        # Trunk neural crest migrating exclusively through permissive rostral somite halves (ephrin-repelled caudal halves)
        els.append(rect(18.0, 22.0, 92.0, 14.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        n_som = 3 + (sub % 2)
        sw_w = 88.0 / n_som
        depth_y = 84.0 + sub * 4.0
        for k in range(n_som):
            sx = 20.0 + k * sw_w
            els.append(rect(sx, 50.0, sw_w * 0.48, 36.0, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
            els.append(rect(sx + sw_w * 0.48, 50.0, sw_w * 0.46, 36.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
            mx = sx + sw_w * 0.24
            els.append(path(arrow_d(mx, 37.0, mx, depth_y, head=2.6), fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
            els.append(path(circles_d([(mx, 58.0 + sub * 1.2), (mx, 72.0 + sub * 1.2)], 2.4), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        # Enteric vagal neural crest colonization wavefront migrating along developing gut tube (8-node path)
        gut_pts = [(22.0, 44.0), (38.0, 40.0), (56.0, 45.0), (74.0, 56.0), (86.0, 74.0), (74.0, 90.0), (50.0, 93.0), (28.0, 88.0)]
        els.append(path(smooth_d(gut_pts), fill="none", stroke=TISSUE_DARK, sw=1.7, role="contour"))
        els.append(path(smooth_d(gut_pts), fill="none", stroke=g["stroke"], sw=1.3, role="contour"))
        n_adv = 3 + sub  # 3, 4, 5, 6, 7 (always strictly unique!)
        adv_pts = gut_pts[:n_adv]
        els.append(path(smooth_d(adv_pts), fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(path(circles_d(adv_pts, 3.2), fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
        # Leading wavefront halo + mesentery vascular support + vagal entry cue
        lead = adv_pts[-1]
        els.append(dashed_circle(lead[0], lead[1], 7.0, stroke=r["stroke"], sw=0.95, dash="2 1.5"))
        els.append(circle(22.0, 44.0, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(arrow_d(24.0, 26.0, 46.0, 32.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
        els.append(line(56.0, 68.0, 74.0, 56.0, stroke=q["base"], sw=0.95, dash="2.5 2", role="detail"))
    else:
        # Multipotent neural crest stem cell radial lineage tree (Melanocyte, Schwann, DRG, Cartilage)
        els.append(circle(64.0, 32.0, 11.0 + (sub == 4) * 2.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(dashed_circle(64.0, 32.0, 15.0 + sub * 0.7, stroke=p["base"], sw=0.9, dash="2.5 2"))
        targets = [(26.0, 88.0, q), (51.0, 92.0, r), (77.0, 92.0, PALETTES["muted_ochre"]), (102.0, 88.0, p)]
        for k, (tx, ty, tp) in enumerate(targets):
            els.append(path(f"M 64 43 Q {fmt(0.5 * (64 + tx))} 66 {fmt(tx)} {fmt(ty - 10)}", fill="none", stroke=tp["stroke"], sw=1.35, role="contour"))
            els.append(circle(tx, ty, 8.5 + (1.6 if k == sub else 0.0), fill=tp["tint"], stroke=tp["stroke"], sw=1.3, role="contour"))
            els.append(circle(tx, ty, 3.2, fill=tp["base"], stroke="none"))
    return els


# 35. Pharyngeal Arch Comparative Vertebrate Evolution
def render_35_pharyngeal_arches(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    arch_pals = [PALETTES["terracotta"], PALETTES["muted_ochre"], PALETTES["sage_teal"], PALETTES["slate_blue"]]
    mode = idx // 5  # 0:pharyngula_arches_1_4, 1:fish_vs_tetrapod_homology, 2:arch_core_anatomy, 3:pouch_organ_derivatives, 4:aortic_arch_remodeling
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Pharyngula-stage vertebrate embryo profile showing color-coded Pharyngeal Arches 1-4 & optic/otic landmarks
        els.append(path(
            "M 44 26 C 68 20 92 32 94 56 C 96 78 84 96 64 104 C 48 106 34 94 36 80 "
            "C 42 74 52 74 56 64 C 46 60 32 52 34 38 C 36 30 40 27 44 26 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(circle(50.0, 40.0, 5.5, fill=g["stroke"], stroke=WHITE, sw=1.0, role="detail"))
        els.append(circle(50.0, 40.0, 2.0, fill=WHITE, stroke="none"))
        els.append(circle(68.0, 44.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
        # Dorsal somite dots along embryo back
        els.append(path(circles_d([(84.0, 46.0), (87.0, 58.0), (85.0, 70.0), (79.0, 82.0)], 2.0), fill=p["base"], stroke="none"))
        for k in range(4):
            ap = arch_pals[k]
            ay = 56.0 + k * 9.5
            aw = 24.0 - k * 3.0 + (4.2 if k == sub else (2.1 if sub == 4 else 0.0))
            els.append(rect(46.0 + k * 2.0, ay, aw, 7.0, rx=3.5, fill=ap["base"], stroke=ap["stroke"], sw=1.15, role="contour"))
    elif mode == 1:
        # Evolutionary homology comparison: Fish gill arches (left) -> Tetrapod jaw, hyoid, middle ear ossicles (right)
        for k in range(4):
            ap = arch_pals[k]
            ly = 28.0 + k * 19.0
            # Fish gill arch curved bar on left
            els.append(path(f"M 24 {fmt(ly)} Q 38 {fmt(ly + 6)} 46 {fmt(ly + 12)}", fill="none", stroke=ap["stroke"], sw=1.7, role="contour"))
            els.append(circle(35.0, ly + 6.0, 3.8, fill=ap["tint"], stroke=ap["stroke"], sw=1.0, role="detail"))
            # Homology correspondence dashed line
            els.append(line(48.0, ly + 6.0, 74.0, ly + 6.0 + (sub - 2) * 2.4, stroke=ap["base"], sw=1.0, dash="2.5 2", role="detail"))
            # Tetrapod derived structure block on right (jaw, ear ossicle, hyoid, larynx)
            els.append(rect(76.0, cl(ly + (sub - 2) * 1.8, 18.0, 98.0), 26.0 - k * 2.0, 12.0, rx=3.5, fill=ap["tint"], stroke=ap["stroke"], sw=1.25, role="contour"))
    elif mode == 2:
        # Single pharyngeal arch transverse cross-section: ectoderm cleft, endoderm pouch, cartilage rod, nerve, artery
        els.append(path("M 26 30 C 44 22 84 22 102 30 C 106 54 106 74 102 98 C 84 106 44 106 26 98 C 22 74 22 54 26 30 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour"))
        # Outer ectoderm cleft notch (left) & inner endoderm pouch pocket (right)
        els.append(path("M 24 44 L 38 64 L 24 84", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 104 44 L 90 64 L 104 84", fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        # Central aortic arch artery (red), cranial nerve (ochre), cartilage bar (teal) & mesoderm core
        off = (sub - 2) * 2.4
        els.append(circle(64.0, 46.0 + off, 7.5, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(circle(64.0, 46.0 + off, 3.0, fill=r["tint"], stroke="none"))
        els.append(circle(53.0, 68.0, 7.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(circle(75.0, 68.0, 6.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.append(circle(64.0, 84.0 - off, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == 3:
        # Pharyngeal endodermal pouch sequence (Pouches 1-4) budding into middle ear, tonsil, thymus & parathyroid
        els.append(rect(22.0, 22.0, 24.0, 84.0, rx=4.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        for k in range(4):
            ap = arch_pals[k]
            py = 33.0 + k * 20.0
            pouch_x = 74.0 if k != sub else 78.0
            els.append(path(f"M 46 {fmt(py - 5)} Q 66 {fmt(py - 5)} {fmt(pouch_x)} {fmt(py)} Q 66 {fmt(py + 5)} 46 {fmt(py + 5)}", fill=ap["tint"], stroke=ap["stroke"], sw=1.3, role="contour"))
            rad_k = 9.5 if k == sub else (8.5 if sub == 4 else 6.8)
            cx_k = 94.0 if (k == sub or sub == 4) else 91.0
            els.append(circle(cx_k, py, rad_k, fill=ap["base"], stroke=ap["stroke"], sw=1.15, role="contour"))
            els.append(path(arrow_d(pouch_x + 2.0, py, cx_k - rad_k - 1.5, py, head=2.4), fill="none", stroke=ap["stroke"], sw=1.1, role="detail"))
    else:
        # Embryonic bilateral aortic arch ladder (Arches III, IV, VI) remodeling into carotid, aorta & pulmonary trunk
        # Distinct asymmetric remodeling curvature & persistent/regressed lumen geometry per sub 0..4
        bow_l = [0.0, -4.5, -7.0, 3.0, 0.0][sub]
        bow_r = [6.0, 0.0, 7.0, -5.0, 0.0][sub]
        els.append(path(f"M 32 24 Q {fmt(32 + bow_l)} 60 32 96", fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 96 24 Q {fmt(96 + bow_r)} 60 96 96", fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(path("M 32 96 Q 64 106 96 96", fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(line(64.0, 30.0, 64.0, 92.0, stroke=g["stroke"], sw=1.4, role="contour"))
        reg_patterns = [
            {(1, "R")},
            {(2, "R")},
            {(1, "R"), (2, "R")},
            {(0, "L"), (2, "R")},
            set(),
        ]
        reg = reg_patterns[sub]
        arch_ys = [
            (38.0, 58.0, 78.0),
            (34.0, 58.0, 80.0),
            (38.0, 54.0, 78.0),
            (40.0, 60.0, 74.0),
            (36.0, 58.0, 82.0),
        ][sub]
        for k, y_r in enumerate(arch_ys):
            ap = arch_pals[k]
            rl = (k, "L") in reg
            rr = (k, "R") in reg
            # Persistent arches arch superiorly; regressed arches retract inward as dashed remnant cords
            if rl:
                els.append(line(40.0, y_r, 58.0, y_r, stroke=g["base"], sw=1.05, dash="3 2", role="detail"))
            else:
                els.append(path(f"M 32 {fmt(y_r)} Q 48 {fmt(y_r - 5.5 - (2.5 if sub == k else 0.0))} 64 {fmt(y_r)}", fill="none", stroke=ap["stroke"], sw=1.5, role="contour"))
            if rr:
                els.append(line(70.0, y_r, 88.0, y_r, stroke=g["base"], sw=1.05, dash="3 2", role="detail"))
            else:
                els.append(path(f"M 64 {fmt(y_r)} Q 80 {fmt(y_r - 5.5 - (2.5 if sub == k else 0.0))} 96 {fmt(y_r)}", fill="none", stroke=ap["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 96.0, 5.5 + sub * 0.45, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
    return els


# 36. Limb-Bud Apical Ectodermal Ridge (AER) & ZPA Shh Gradient
def render_36_limb_bud(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:aer_zpa_shh_gradient, 1:3axis_patterning, 2:zpa_graft_mirror_digits, 3:proximo_distal_zones, 4:interdigital_bmp_webbing
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Protruding limb bud with thickened distal FGF-secreting AER rim & posterior Shh-secreting ZPA zone
        # Embryonic flank wall on left
        els.append(line(24.0, 22.0, 24.0, 106.0, stroke=g["stroke"], sw=1.55, role="contour"))
        # Paddle-shaped limb bud projecting right
        els.append(path(
            "M 24 38 C 48 36 74 30 92 42 C 106 52 106 76 92 86 C 74 98 48 92 24 90 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        # Thickened distal Apical Ectodermal Ridge (AER - FGF8) arc on distal tip
        els.append(path("M 92 40 C 108 50 108 78 92 88", fill="none", stroke=p["stroke"], sw=1.8, role="contour"))
        # Posterior Zone of Polarizing Activity (ZPA - Shh) oval at posterior-distal margin
        els.append(ellipse(72.0, 84.0, 12.0, 7.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        # Concentric posterior-to-anterior Shh morphogen diffusion arcs radiating from ZPA (varied cleanly with sub)
        for k in range(3):
            rr = 11.0 + sub * 2.4 + k * 9.5
            els.append(path(f"M {fmt(cl(72 - rr * 0.8, 28.0, 96.0))} {fmt(cl(84 - rr * 0.4, 34.0, 86.0))} Q 72 {fmt(cl(84 - rr, 34.0, 84.0))} {fmt(cl(72 + rr * 0.5, 28.0, 98.0))} {fmt(cl(84 - rr * 0.5, 34.0, 86.0))}", fill="none", stroke=r["stroke"], sw=1.05, dash="3 2", role="detail"))
        # FGF signaling feedback arrow from AER inward
        els.append(path(arrow_d(96.0, 64.0, 76.0 - sub * 2.5, 64.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 1:
        # Orthogonal 3-axis limb patterning signaling vectors (PD: FGF/RA, AP: Shh, DV: Wnt7a/En1)
        els.append(path("M 24 44 C 54 36 86 38 100 54 C 106 64 100 78 86 84 C 66 90 42 88 24 84 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(24.0, 26.0, 24.0, 102.0, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(path(double_arrow_d(28.0, 64.0, 96.0, 64.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(62.0, 84.0, 62.0, 40.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path(double_arrow_d(46.0 + sub * 2.0, 48.0, 78.0 + sub * 2.0, 80.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(circle(62.0, 64.0, 3.8, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(circle(98.0, 64.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(62.0, 86.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 2:
        # Classic Saunders-Gasseling ZPA anterior graft experiment yielding mirror-image digit duplication (4-3-2-2-3-4)
        els.append(path("M 22 46 C 48 34 86 28 102 48 C 110 64 102 84 86 92 C 62 98 38 92 22 82 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
        # Native posterior ZPA (bottom) + ectopic grafted anterior ZPA (top)
        els.append(circle(66.0, 86.0, 6.5, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(circle(62.0 + sub * 2.4, 42.0, 6.5, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        # 6 symmetrical mirror-image radiating digits (4-3-2-2-3-4)
        lens = [24.0, 19.0, 14.0, 14.0, 19.0, 24.0]
        for k, dl in enumerate(lens):
            ang = math.radians(-38.0 + k * 15.2 + (sub - 2) * 3.0)
            x2 = cl(68.0 + dl * 1.35 * math.cos(ang), 68.0, 104.0)
            y2 = cl(64.0 + dl * 1.35 * math.sin(ang), 34.0, 94.0)
            els.append(line(68.0, 64.0, x2, y2, stroke=p["stroke"], sw=1.6, role="contour"))
    elif mode == 3:
        # Proximo-distal stylopod (Hoxa9/10), zeugopod (Hoxa11) & autopod (Hoxa13) skeletal condensation zones
        # 3 sequential colored proximo-distal compartments inside limb outline
        els.append(rect(20.0, 44.0, 26.0, 40.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(48.0, 40.0, 28.0, 48.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(92.0, 64.0, 16.0, 26.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        # 1 bone (stylopod) -> 2 parallel bones (zeugopod) -> 5 digit rays (autopod)
        els.append(rect(24.0, 60.0, 18.0, 8.0, rx=3.5, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(52.0, 52.0, 20.0, 6.0, rx=2.5, fill=WHITE, stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(rect(52.0, 70.0, 20.0, 6.0, rx=2.5, fill=WHITE, stroke=q["stroke"], sw=1.1, role="detail"))
        for k in range(5):
            dy = -16.0 + k * 8.0
            els.append(line(82.0, 64.0 + dy * 0.4, cl(94.0 + sub * 2.4 - abs(k - 2) * 2.0), 64.0 + dy, stroke=r["stroke"], sw=1.45, role="contour"))
    else:
        # Interdigital BMP-mediated apoptotic webbing regression sculpting free digits from handplate
        web = 88.0 - sub * 5.0
        els.append(path(
            f"M 24 48 L 54 44 C 66 34 86 30 100 38 L {fmt(web)} 47 L 104 54 L {fmt(web)} 61 "
            f"L 106 68 L {fmt(web)} 75 L 102 82 L {fmt(web)} 89 L 94 94 C 78 96 62 90 54 84 L 24 80 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour",
        ))
        apop = [(web - 2.0, 47.0), (web - 2.0, 61.0), (web - 2.0, 75.0), (web - 2.0, 88.0)]
        els.append(path(circles_d(apop, 2.3), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(rect(28.0, 56.0, 24.0, 16.0, rx=4.0, fill=WHITE, stroke=g["shade"], sw=0.95, role="detail"))
        for k, dy in enumerate((38.0, 54.0, 68.0, 82.0, 92.0)):
            els.append(line(62.0, 64.0 + (dy - 64.0) * 0.5, 96.0, dy, stroke=p["stroke"], sw=1.35, role="detail"))
    return els


# 37. Somitogenesis Segmentation Clock & Determination Wavefront
def render_37_somitogenesis(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:psm_clock_stripes, 1:fgf_ra_wavefront, 2:notch_hes7_oscillator, 3:somite_dermomyotome, 4:perturbed_clock_fusion
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Bilateral anterior epithelialized somite pairs + posterior presomitic mesoderm (PSM) & tailbud with cyclic waves
        # Central midline neural tube / notochord rod
        els.append(rect(61.0, 20.0, 6.0, 84.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        # 3 pairs of segmented anterior chevron somites (top)
        for k in range(3):
            sy = 24.0 + k * 14.0
            els.append(rect(34.0, sy, 22.0, 11.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(72.0, sy, 22.0, 11.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Unsegmented posterior PSM & tailbud U-loop (bottom)
        els.append(path("M 34 68 L 34 92 C 34 108 94 108 94 92 L 94 68 L 72 68 L 72 90 C 72 96 56 96 56 90 L 56 68 Z", fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.4, role="contour"))
        # Sweeping cyclic Notch/Hes7 wave stripe moving anteriorly through PSM (phase shifted by sub)
        wy = 94.0 - sub * 5.0
        els.append(rect(36.0, wy, 18.0, 5.5, rx=2.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(rect(74.0, wy, 18.0, 5.5, rx=2.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Determination wavefront dashed line
        els.append(line(22.0, 66.0, 106.0, 66.0, stroke=q["stroke"], sw=1.2, dash="3 2", role="detail"))
    elif mode == 1:
        # Opposing gradients: Anterior Retinoic Acid (RA) vs Posterior FGF8/Wnt3a defining Determination Front
        # Axis frame
        els.append(path("M 20 22 L 20 74 L 108 74", fill="none", stroke=g["stroke"], sw=1.4, role="contour"))
        # Anterior RA decreasing curve (sage_teal) & Posterior FGF/Wnt increasing curve (terracotta)
        front_x = 54.0 + (sub - 2) * 5.0
        els.append(path(f"M 22 28 Q {fmt(front_x - 8)} 42 {fmt(front_x + 18)} 72", fill="none", stroke=q["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 106 28 Q {fmt(front_x + 8)} 42 {fmt(front_x - 18)} 72", fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        # Determination front vertical dashed line & intersection marker
        els.append(line(front_x, 22.0, front_x, 104.0, stroke=p["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(circle(front_x, 51.0, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        # Resulting somite blocks forming anterior to front_x
        sx = 22.0
        while sx + 10.0 <= front_x:
            els.append(rect(sx, 82.0, 10.0, 16.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            sx += 12.0
        els.append(rect(front_x + 2.0, 82.0, 106.0 - front_x, 16.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
    elif mode == 2:
        # Molecular segmentation clock oscillation (Hes7/Lfng negative-feedback waveform paired with periodic somites)
        # Sinusoidal clock waveform top
        wpts = wave_pts(20.0, 108.0, 44.0, 14.0, 3.0, n=32, phase=sub * 0.9)
        els.append(line(20.0, 44.0, 108.0, 44.0, stroke=g["base"], sw=0.95, dash="2.5 2", role="detail"))
        els.append(path(smooth_d(wpts), fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        # Periodic somite cleavage blocks synchronized with oscillation peaks below
        for k in range(4):
            bx = 24.0 + k * 21.0
            els.append(rect(bx, 74.0, 17.0, 22.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(line(bx + 8.5, 58.0, bx + 8.5, 72.0, stroke=r["base"], sw=1.0, dash="2 2", role="detail"))
    elif mode == 3:
        # Epithelialized somite differentiation into Sclerotome (ventromedial), Myotome (central) & Dermatome (dorsal)
        els.append(path("M 28 50 C 38 28 90 28 100 50 L 90 56 C 82 40 46 40 38 56 Z", fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(path("M 36 58 C 48 46 80 46 92 58 L 88 70 C 76 62 52 62 40 70 Z", fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 88.0, 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Migrating mesenchymal sclerotome cells + overlying dorsal ectoderm & ventral notochord reference
        sp_r = 4.2 + sub * 2.0
        sc_cells = [(64.0 - sp_r, 86.0), (64.0, 91.0 + sub * 1.1), (64.0 + sp_r, 86.0), (64.0, 81.0 - sub * 1.0)]
        els.append(path(circles_d(sc_cells, 2.2), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(64.0, 66.0, 64.0, 77.0, head=2.4), fill="none", stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(path("M 22 30 Q 64 18 106 30", fill="none", stroke=g["base"], sw=1.0, dash="3 2", role="detail"))
        els.append(circle(32.0, 88.0, 5.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="detail"))
        els.append(path(arrow_d(48.0, 88.0, 38.0, 88.0, head=2.4), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Perturbed segmentation clock phenotype (irregular/fused somite boundaries vs wild-type reference)
        # Wild-type regular somites row (top)
        for k in range(5):
            els.append(rect(20.0 + k * 17.5, 28.0, 15.0, 20.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Mutant fused / irregular somites row (bottom)
        widths = [[32.0, 12.0, 28.0, 10.0], [10.0, 36.0, 12.0, 24.0], [22.0, 22.0, 10.0, 28.0], [38.0, 14.0, 30.0], [16.0, 42.0, 24.0]][sub]
        xcur = 20.0
        for wi in widths:
            els.append(rect(xcur, 72.0, wi, 22.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
            xcur += wi + 2.5
        els.append(line(20.0, 60.0, 108.0, 60.0, stroke=g["shade"], sw=1.0, dash="3 2", role="detail"))
    return els


# 38. Heart Looping Morphogenesis (Linear Tube -> C-Loop -> S-Loop -> 4-Chamber)
def render_38_heart_looping(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = PALETTES["terracotta"]
    b = PALETTES["slate_blue"]
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:linear_heart_tube, 1:c_loop_dextral, 2:s_loop_morphogenesis, 3:septation_cushions, 4:3step_loop_progression
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Symmetric midline linear heart tube (outflow tract top -> ventricle -> atrium -> inflow horns bottom)
        els.append(path("M 56 28 L 40 20 M 72 28 L 88 20 M 54 96 L 34 108 M 74 96 L 94 108", fill="none", stroke=r["stroke"], sw=1.5, role="contour"))
        w_adj = (sub - 2) * 2.4
        els.append(path(
            f"M 55 28 L 73 28 C {fmt(78 + w_adj)} 46 {fmt(80 + w_adj)} 60 {fmt(75 + w_adj)} 72 "
            f"C 79 82 78 92 74 98 L 54 98 C 50 92 49 82 53 72 C {fmt(48 - w_adj)} 60 {fmt(50 - w_adj)} 46 55 28 Z",
            fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour",
        ))
        els.append(line(64.0, 94.0, 64.0, 34.0, stroke=b["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(path(arrow_d(64.0, 82.0, 64.0, 44.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.35, role="detail"))
        # Myocardial/endocardial boundary rings + pericardial cavity border
        els.append(line(52.0, 72.0, 76.0, 72.0, stroke=r["shade"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(line(55.0, 44.0, 73.0, 44.0, stroke=r["shade"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(circle(64.0, 58.0, 4.0, fill=r["base"], stroke="none"))
        els.append(dashed_circle(64.0, 63.0, 26.0, stroke=g["base"], sw=0.9, dash="3 2.5"))
    elif mode == 1:
        # Dextral rightward C-shaped cardiac looping (left-right Nodal/Pitx2 asymmetry)
        bow = 16.0 + sub * 2.5
        els.append(path(
            f"M 56 22 C {fmt(64 + bow)} 38 {fmt(70 + bow)} 74 56 104 L 44 98 C {fmt(56 + bow * 0.7)} 72 {fmt(52 + bow * 0.7)} 44 44 28 Z",
            fill=r["tint"], stroke=r["stroke"], sw=1.55, role="contour",
        ))
        els.append(ellipse(cl(64.0 + bow * 0.75, 40.0, 96.0), 62.0, 8.5, 13.0, fill=r["base"], stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(path(arrow_d(32.0, 62.0, 46.0, 62.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(50.0, 20.0, 50.0, 108.0, stroke=g["base"], sw=0.95, dash="3 2", role="detail"))
        els.append(circle(50.0, 24.0, 4.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(circle(50.0, 101.0, 4.5, fill=b["tint"], stroke=b["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(30.0, 44.0, 44.0, 48.0, head=2.4), fill="none", stroke=p["base"], sw=1.0, role="detail"))
        els.append(path(arrow_d(30.0, 80.0, 44.0, 76.0, head=2.4), fill="none", stroke=p["base"], sw=1.0, role="detail"))
    elif mode == 2:
        # S-shaped looped embryonic heart bringing dorsal atrium superior to ventral trabeculated ventricle
        shift = (sub - 2) * 1.8
        els.append(path(
            f"M 52 22 C 42 40 30 62 38 82 C 46 98 72 100 84 84 C 94 70 86 48 76 42 C 66 36 58 46 60 58",
            fill="none", stroke=r["stroke"], sw=1.75, role="contour",
        ))
        els.append(ellipse(58.0 + shift, 82.0, 20.0, 14.0, fill=r["tint"], stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(76.0 - shift, 44.0, 16.0, 12.0, fill=b["tint"], stroke=b["stroke"], sw=1.4, role="contour"))
        els.append(rect(44.0, 22.0, 12.0, 22.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(path(arrow_d(76.0, 50.0, 62.0, 76.0, head=2.8), fill="none", stroke=g["stroke"], sw=1.2, role="detail"))
        # Endocardial AV canal constriction & trabecular ridges inside ventricle
        els.append(circle(68.0, 64.0, 3.8, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(path("M 48 82 Q 58 88 68 82", fill="none", stroke=r["shade"], sw=1.0, role="detail"))
        els.append(path(arrow_d(50.0, 68.0, 50.0, 46.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.05, role="detail"))
    elif mode == 3:
        # Cardiac septation stage: endocardial AV cushions, muscular interventricular septum & aorticopulmonary spiral septum
        els.append(ellipse(64.0, 66.0, 34.0, 36.0, fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour"))
        gap = 7.2 - sub * 1.75
        els.append(ellipse(64.0, 56.0 - gap, 10.0, 5.0, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(64.0, 66.0 + gap, 10.0, 5.0, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(line(64.0, 102.0, 64.0, 72.0 + gap, stroke=r["stroke"], sw=1.7, role="contour"))
        els.append(line(64.0, 30.0, 64.0, 50.0 - gap, stroke=b["stroke"], sw=1.55, role="contour"))
        els.append(path("M 54 32 Q 64 24 74 18 M 74 32 Q 64 24 54 18", fill="none", stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(circle(46.0, 54.0, 4.5, fill=b["tint"], stroke=b["stroke"], sw=0.95, role="detail"))
        els.append(circle(82.0, 54.0, 4.5, fill=WHITE, stroke=r["stroke"], sw=0.95, role="detail"))
    else:
        # 3-step sequential morphogenesis strip (Linear Tube -> S-Loop -> 4-Chamber Heart)
        # Step 1: Linear tube (x=28)
        els.append(rect(23.0, 42.0, 10.0, 44.0, rx=5.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        # Step 2: Looped tube (x=62)
        els.append(path("M 58 40 C 76 46 76 76 58 88 C 48 82 52 56 62 60", fill="none", stroke=r["stroke"], sw=1.7, role="contour"))
        els.append(circle(64.0, 74.0, 7.5, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="detail"))
        # Step 3: 4-Chambered heart (x=96)
        els.append(circle(96.0, 64.0, 14.0, fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(line(96.0, 50.0, 96.0, 78.0, stroke=g["stroke"], sw=1.3, role="detail"))
        els.append(line(82.0, 64.0, 110.0, 64.0, stroke=g["stroke"], sw=1.15, dash="2.5 2", role="detail"))
        # Stage transition arrows & highlight dot
        els.append(path(arrow_d(37.0, 64.0, 48.0, 64.0, head=2.6) + " " + arrow_d(74.0, 64.0, 81.0, 64.0, head=2.6), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        hx = [28.0, 62.0, 96.0][sub % 3]
        els.append(circle(hx, 98.0 - (sub // 3) * 4.0, 3.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# 39. Kidney Branching Ureteric Bud & Nephrogenesis
def render_39_kidney_branching(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:ub_invasion_gdnf, 1:fractal_collecting_tree, 2:cap_mesenchyme_s_body, 3:mature_nephron_loop, 4:branching_gen_strip
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Wolffian duct budding ureteric bud (Ret+) invading metanephric mesenchyme (GDNF+)
        els.append(rect(24.0, 22.0, 10.0, 84.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(29.0, 26.0, 29.0, 102.0, stroke=p["base"], sw=1.0, dash="3 2", role="detail"))
        els.append(ellipse(80.0, 64.0, 26.0, 34.0, fill=q["tint"], stroke=q["stroke"], sw=1.45, role="contour"))
        depth = 66.0 + sub * 2.8
        els.append(path(f"M 34 64 L {fmt(depth)} 64 M {fmt(depth)} 64 L {fmt(depth + 9)} 52 M {fmt(depth)} 64 L {fmt(depth + 9)} 76", fill="none", stroke=p["stroke"], sw=1.7, role="contour"))
        els.append(circle(cl(depth + 9.0), 52.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(circle(cl(depth + 9.0), 76.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(path(circles_d([(92.0, 42.0), (96.0, 64.0), (92.0, 86.0)], 2.2), fill=q["base"], stroke="none"))
        els.append(path(arrow_d(96.0, 48.0, cl(depth + 14.0), 52.0, head=2.4) + " " + arrow_d(96.0, 80.0, cl(depth + 14.0), 76.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    elif mode == 1:
        # Iterative dichotomous collecting-duct branching tree inside bean-shaped metanephric kidney rudiment
        els.append(path(
            "M 52 20 C 80 18 102 38 102 64 C 102 90 80 110 52 108 C 36 106 30 90 38 76 "
            "C 42 68 42 60 38 52 C 30 38 36 22 52 20 Z",
            fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.5, role="contour",
        ))
        els.append(path("M 54 28 C 76 26 94 42 94 64 C 94 86 76 102 54 100", fill="none", stroke=g["base"], sw=0.95, dash="3 2", role="detail"))
        # Ureter stem + primary/secondary branches + progressive generation tips (4..8 unique by sub)
        els.append(line(20.0, 64.0, 54.0, 64.0, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 54 64 L 68 46 M 54 64 L 68 82", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 68 46 L 82 36 M 68 46 L 84 54 M 68 82 L 84 74 M 68 82 L 82 92", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        extra_branches = [
            "M 82 36 L 91 31",
            "M 82 36 L 92 42",
            "M 82 92 L 91 97",
            "M 82 92 L 92 86",
        ][:sub]
        if extra_branches:
            els.append(path(" ".join(extra_branches), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        else:
            els.append(circle(54.0, 64.0, 2.4, fill=p["base"], stroke="none"))
        tips = [(82.0, 36.0), (84.0, 54.0), (84.0, 74.0), (82.0, 92.0)] + [(91.0, 31.0), (92.0, 42.0), (91.0, 97.0), (92.0, 86.0)][:sub]
        els.append(path(circles_d(tips, 2.8), fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(line(20.0, 59.0, 40.0, 59.0, stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(line(20.0, 69.0, 40.0, 69.0, stroke=PALETTES["slate_blue"]["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # Single ureteric bud tip surrounded by Six2+ cap mesenchyme inducing renal vesicle -> comma -> S-shaped body
        els.append(path("M 64 106 L 64 56 M 64 56 Q 50 48 40 50 M 64 56 Q 78 48 88 50", fill="none", stroke=p["stroke"], sw=1.75, role="contour"))
        els.append(path("M 26 52 C 30 28 98 28 102 52 C 94 42 78 40 64 44 C 50 40 34 42 26 52 Z", fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(path(circles_d([(44.0, 38.0), (64.0, 36.0), (84.0, 38.0)], 2.2), fill=q["base"], stroke="none"))
        els.append(circle(42.0, 72.0 + (sub - 2) * 1.5, 8.5, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(circle(42.0, 72.0 + (sub - 2) * 1.5, 3.5, fill=WHITE, stroke=r["base"], sw=0.95, role="detail"))
        els.append(path("M 86 60 C 98 62 96 74 84 74 C 74 74 74 88 88 90 C 98 92 98 82 90 80", fill="none", stroke=r["stroke"], sw=1.7, role="contour"))
        els.append(circle(86.0, 86.0, 3.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(50.0, 50.0, 44.0, 62.0, head=2.2) + " " + arrow_d(78.0, 50.0, 84.0, 58.0, head=2.2), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == 3:
        # Mature functional nephron: Glomerular capillary tuft, Bowman's capsule, PCT, Loop of Henle, DCT & Collecting Duct
        els.append(circle(34.0, 38.0, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(33.0, 38.0, 6.2, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(path("M 18 34 L 27 36 M 18 42 L 27 40", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        loop_d = 98.0 + (sub - 2) * 2.0
        neph_d = (
            f"M 46 38 Q 54 30 60 38 Q 64 46 58 54 L 58 {fmt(cl(loop_d))} Q 64 {fmt(cl(loop_d + 6))} 70 {fmt(cl(loop_d))} "
            f"L 70 50 Q 76 34 86 42 L 96 42"
        )
        els.append(path(neph_d, fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.55, role="contour"))
        els.append(rect(95.0, 24.0, 8.0, 82.0, rx=3.5, fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(line(20.0, 64.0, 106.0, 64.0, stroke=g["base"], sw=1.0, dash="3 2", role="detail"))
        els.append(path(arrow_d(99.0, 54.0, 99.0, 84.0, head=2.5), fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(path(circles_d([(58.0, 74.0), (70.0, 74.0)], 1.8), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
    else:
        # Branching morphogenesis generation progression (T-bud -> Bifurcated -> Multi-tip tree)
        els.append(path("M 28 84 L 28 54 M 28 54 L 20 44 M 28 54 L 36 44", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(circles_d([(20.0, 44.0), (36.0, 44.0)], 2.4), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(path("M 64 84 L 64 60 L 54 48 L 49 38 M 54 48 L 59 38 M 64 60 L 74 48 L 69 38 M 74 48 L 79 38", fill="none", stroke=q["stroke"], sw=1.45, role="contour"))
        els.append(path(circles_d([(49.0, 38.0), (59.0, 38.0), (69.0, 38.0), (79.0, 38.0)], 2.2), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(path("M 98 84 L 98 64 L 90 52 L 86 42 M 90 52 L 94 42 M 98 64 L 106 52 L 102 42 M 106 52 L 110 42", fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(path(circles_d([(86.0, 42.0), (94.0, 42.0), (102.0, 42.0), (110.0, 42.0)], 2.0), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(40.0, 64.0, 48.0, 64.0, head=2.5) + " " + arrow_d(76.0, 64.0, 84.0, 64.0, head=2.5), fill="none", stroke=g["stroke"], sw=1.15, role="detail"))
        hx = [28.0, 64.0, 98.0][sub % 3]
        els.append(line(hx - 10.0, 94.0 + (sub // 3) * 4.0, hx + 10.0, 94.0 + (sub // 3) * 4.0, stroke=p["stroke"], sw=1.5, role="contour"))
    return els


# 40. Comparative Early Embryonic Cleavage, Blastocyst & Trilaminar Gastrulation
def render_40_early_embryo(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:mammalian_blastocyst, 1:trilaminar_embryonic_disc, 2:holoblastic_vs_meroblastic, 3:archenteron_invagination, 4:chorionic_implantation
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        # Mammalian cavitated blastocyst (zona pellucida, outer trophectoderm ring, inner cell mass ICM, blastocoel)
        els.append(dashed_circle(64.0, 64.0, 43.0, stroke=g["base"], sw=1.1, dash="3 2"))
        els.append(circle(64.0, 64.0, 36.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 72.0, 17.5 + sub * 1.9, fill=WHITE, stroke=p["base"], sw=1.1, role="detail"))
        te = [(64.0 + 32.0 * math.cos(math.radians(k * 30.0)), 64.0 + 32.0 * math.sin(math.radians(k * 30.0))) for k in range(12)]
        els.append(path(circles_d(te, 3.0), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        icm = [(56.0, 44.0), (64.0, 41.0), (72.0, 44.0), (60.0, 49.0), (68.0, 49.0)]
        els.append(path(circles_d(icm, 4.0 + sub * 0.35), fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
        els.append(path(f"M 52 54 Q 64 {fmt(60 - sub * 1.6)} 76 54", fill="none", stroke=q["stroke"], sw=1.55, role="contour"))
        # Polar body & embryonic-abembryonic axis line
        els.append(circle(86.0, 32.0, 3.0, fill=g["tint"], stroke=g["stroke"], sw=0.9, role="detail"))
        els.append(line(64.0, 24.0, 64.0, 104.0, stroke=g["base"], sw=0.85, dash="2.5 2.5", role="detail"))
    elif mode == 1:
        # Trilaminar embryonic disc gastrulation cross-section (Ectoderm blue, ingressing Mesoderm red, Endoderm ochre)
        els.append(path("M 20 42 L 56 42 L 64 50 L 72 42 L 108 42 L 108 52 L 70 52 L 64 58 L 58 52 L 20 52 Z", fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.4, role="contour"))
        spread = 30.0 + sub * 3.0
        els.append(rect(64.0 - spread, 62.0, spread * 2.0, 12.0, rx=5.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(rect(20.0, 82.0, 88.0, 11.0, rx=3.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(50.0, 32.0, 62.0, 60.0, head=2.5) + " " + arrow_d(78.0, 32.0, 66.0, 60.0, head=2.5), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(path(arrow_d(58.0, 68.0, 32.0, 68.0, head=2.5) + " " + arrow_d(70.0, 68.0, 96.0, 68.0, head=2.5), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        # Notochord rod + epithelial nuclei markers in ectoderm & endoderm
        els.append(circle(64.0, 68.0, 3.8, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(path(circles_d([(32.0, 47.0), (46.0, 47.0), (82.0, 47.0), (96.0, 47.0)], 1.6), fill=PALETTES["slate_blue"]["base"], stroke="none"))
        els.append(path(circles_d([(32.0, 87.5), (52.0, 87.5), (76.0, 87.5), (96.0, 87.5)], 1.6), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
    elif mode == 2:
        # Side-by-side Holoblastic equal cleavage (left) vs Meroblastic discoidal yolk-rich cleavage (right)
        els.append(circle(38.0, 64.0, 20.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 38 44 L 38 84 M 18 64 L 58 64 M 24 50 L 52 78 M 52 50 L 24 78", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(circles_d([(31.0, 56.0), (45.0, 56.0), (31.0, 72.0), (45.0, 72.0)], 2.0), fill=p["base"], stroke="none"))
        els.append(circle(88.0, 68.0, 20.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        els.append(path("M 72 56 Q 88 38 104 56 Z", fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        # Blastodisc cleavage furrows varied 2..6 uniquely by sub
        n_c = 2 + sub
        cuts = [f"M {fmt(76 + k * (24.0 / max(1, n_c - 1)))} 47 L {fmt(76 + k * (24.0 / max(1, n_c - 1)))} 56" for k in range(n_c)]
        els.append(path(" ".join(cuts), fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
        els.append(path(circles_d([(82.0, 72.0), (94.0, 72.0), (88.0, 78.0)], 2.2), fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(line(64.0, 32.0, 64.0, 96.0, stroke=g["base"], sw=1.0, dash="3 2", role="detail"))
    elif mode == 3:
        # Echinoderm / sea-urchin blastula vegetal plate invagination forming blind-ended archenteron gut tube
        inv_y = 66.0 - sub * 5.0
        els.append(path(
            f"M 52 102 C 30 96 22 76 24 56 C 28 32 46 22 64 22 C 82 22 100 32 104 56 "
            f"C 106 76 98 96 76 102 L 74 {fmt(inv_y)} Q 64 {fmt(inv_y - 10)} 54 {fmt(inv_y)} Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        els.append(dashed_circle(64.0, 60.0, 34.0, stroke=p["base"], sw=0.85, dash="3 2.5"))
        pmcs = [(42.0, 74.0), (86.0, 74.0), (46.0, 56.0), (82.0, 56.0)]
        els.append(path(circles_d(pmcs, 2.5), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        # Secondary mesenchyme filopodia extending from archenteron tip toward animal pole
        els.append(path(f"M 60 {fmt(inv_y - 6)} L 52 {fmt(cl(inv_y - 18, 28.0, 80.0))} M 68 {fmt(inv_y - 6)} L 76 {fmt(cl(inv_y - 18, 28.0, 80.0))}", fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(circle(64.0, cl(inv_y - 6.0, 30.0, 90.0), 3.0, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(64.0, 26.0, 2.4, fill=p["stroke"], stroke="none"))
        els.append(path(arrow_d(64.0, 102.0, 64.0, inv_y + 4.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(line(52.0, 102.0, 76.0, 102.0, stroke=r["stroke"], sw=1.15, dash="2.5 2", role="detail"))
    else:
        # Mammalian placental implantation interface: maternal endometrium + branching chorionic villi + yolk sac
        els.append(rect(18.0, 72.0, 92.0, 32.0, rx=4.0, fill=r["tint"], stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(path("M 24 96 Q 64 90 104 96", fill="none", stroke=r["shade"], sw=1.15, dash="3 2", role="detail"))
        els.append(path(
            "M 24 72 C 26 42 44 26 64 26 C 84 26 102 42 104 72 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
        ))
        # Branching chorionic villi (3..7 unique by sub)
        n_vil = 3 + sub
        villi = [f"M {fmt(30 + k * (68.0 / max(1, n_vil - 1)))} 72 L {fmt(27 + k * (68.0 / max(1, n_vil - 1)))} 88 M {fmt(30 + k * (68.0 / max(1, n_vil - 1)))} 72 L {fmt(34 + k * (68.0 / max(1, n_vil - 1)))} 86" for k in range(n_vil)]
        els.append(path(" ".join(villi), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 44.0, 8.5 + sub * 0.35, fill=WHITE, stroke=q["stroke"], sw=1.2, role="detail"))
        els.append(circle(64.0, 59.0, 7.2, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="detail"))
        # Bilayered embryonic disc between amniotic cavity & yolk sac + maternal spiral lacunae
        els.append(line(56.0, 52.0, 72.0, 52.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(circles_d([(32.0, 96.0), (64.0, 94.0), (96.0, 96.0)], 2.2), fill=r["base"], stroke="none"))
    return els


# ===========================================================================
# ARCHETYPE RENDERER REGISTRY (40 genuinely distinct geometric renderers)
# ===========================================================================

ARCHETYPE_RENDERERS: Dict[str, Callable[[str, int, Dict[str, Any]], List[str]]] = {
    "mouse_postures_strains": render_01_mouse_postures,
    "rat_behavioral_mazes": render_02_behavioral_mazes,
    "preclinical_dosing_routes": render_03_preclinical_dosing,
    "pdx_humanized_engraftment": render_04_pdx_humanized,
    "parabiosis_surgical_model": render_05_parabiosis,
    "gnotobiotic_isolator": render_06_gnotobiotic_isolator,
    "metabolic_cage_calorimetry": render_07_metabolic_cage,
    "minipump_telemetry_implant": render_08_minipump_telemetry,
    "zebrafish_adult_anatomy": render_09_zebrafish_adult,
    "zebrafish_embryo_stages": render_10_zebrafish_embryo,
    "drosophila_life_cycle": render_11_drosophila_lifecycle,
    "drosophila_imaginal_polytene": render_12_imaginal_polytene,
    "celegans_hermaphrodite": render_13_celegans,
    "xenopus_frog_embryology": render_14_xenopus,
    "chick_embryo_cam_assay": render_15_chick_cam,
    "hydra_planarian_regeneration": render_16_hydra_planarian,
    "axolotl_limb_blastema": render_17_axolotl_blastema,
    "comparative_nonmodel_organisms": render_18_nonmodel_organisms,
    "nhp_primate_neuro_model": render_19_nhp_primate,
    "large_animal_translational": render_20_large_animal,
    "human_body_silhouettes": render_21_human_silhouettes,
    "organoid_host_transplantation": render_22_organoid_transplant,
    "comparative_circulatory_hearts": render_23_comparative_hearts,
    "comparative_respiratory_digestive": render_24_comp_resp_digest,
    "sagittal_brain_atlas": render_25_sagittal_brain,
    "coronal_mouse_brain_bregma": render_26_coronal_bregma,
    "spinal_cord_rexed_laminae": render_27_spinal_cord,
    "tma_paraffin_microtome": render_28_tma_microtome,
    "cryostat_oct_fresh_frozen": render_29_cryostat_oct,
    "tissue_clearing_lightsheet": render_30_tissue_clearing,
    "optical_bioluminescence_imaging": render_31_optical_biolum,
    "small_animal_ct_pet_mri": render_32_small_animal_imaging,
    "hox_collinearity_body_axis": render_33_hox_collinearity,
    "neural_crest_migration": render_34_neural_crest,
    "pharyngeal_arch_evolution": render_35_pharyngeal_arches,
    "limb_bud_aer_zpa_shh": render_36_limb_bud,
    "somitogenesis_clock_wavefront": render_37_somitogenesis,
    "heart_looping_morphogenesis": render_38_heart_looping,
    "kidney_branching_nephrogenesis": render_39_kidney_branching,
    "embryo_cleavage_gastrulation": render_40_early_embryo,
}


# ===========================================================================
# CURATED 1,000-ICON CATALOG (40 archetypes x 25 distinct scientific icons)
# ===========================================================================

ARCHETYPE_CATALOG: List[Tuple[str, str, str, Tuple[str, ...], Tuple[str, ...], List[Tuple[str, str]]]] = [
    # 01. Mouse Postures & Strains
    (
        "mouse_postures_strains", "animals-anatomy", "slate_blue",
        ("mus-musculus", "laboratory-mouse", "rodent-model"), ("NCBITaxon:10090", "UBERON:0000468"),
        [
            ("c57bl6_lateral_walk", "C57BL/6 Laboratory Mouse Lateral Posture"),
            ("balbc_albino_patched", "BALB/c Albino Mouse Lateral Silhouette"),
            ("outbred_albino_gait", "Outbred Albino Laboratory Mouse Walking Posture"),
            ("nod_scid_immunodeficient", "Immunodeficient Mouse Lateral Strain Silhouette"),
            ("fvb_transgenic_stance", "FVB/N Transgenic Mouse Standing Posture"),
            ("dorsal_c57bl6_silhouette", "Laboratory Mouse Dorsal Top-Down Silhouette"),
            ("dorsal_ear_tagged_female", "Ear-Tagged Female Mouse Dorsal Tracking View"),
            ("dorsal_behavioral_centroid", "Mouse Dorsal Silhouette with Spine Axis"),
            ("dorsal_agouti_strain", "Agouti Strain Mouse Dorsal Silhouette"),
            ("dorsal_juvenile_weanling", "Weanling Mouse Dorsal Body Outline"),
            ("stereotaxic_wheel_awake", "Awake Head-Fixed Mouse on Running Wheel"),
            ("stereotaxic_two_photon_rig", "Head-Fixed Mouse Two-Photon Imaging Setup"),
            ("stereotaxic_neuromodulation", "Stereotaxic Head-Fixed Mouse Probe Frame"),
            ("stereotaxic_treadmill_gait", "Head-Fixed Mouse Motorized Wheel Paradigm"),
            ("stereotaxic_cranial_window", "Head-Fixed Mouse Cranial Window Mount"),
            ("embryo_e10_5_yolk_sac", "Mouse Embryo E10.5 in Yolk Sac"),
            ("embryo_e12_5_transgenic", "Transgenic Mouse Embryo E12.5 with Placenta"),
            ("embryo_e13_5_somite_stage", "Mouse Embryo E13.5 Somite & Limb Bud View"),
            ("embryo_e14_5_fetal_atlas", "Mouse Embryo E14.5 Developmental Atlas Silhouette"),
            ("embryo_e15_5_umbilical", "Mouse Fetus E15.5 with Umbilical Vasculature"),
            ("rearing_exploratory_sniff", "Laboratory Mouse Upright Rearing Posture"),
            ("rearing_olfactory_cue", "Mouse Olfactory Investigation Rearing Pose"),
            ("rearing_vertical_activity", "Mouse Vertical Exploratory Activity Silhouette"),
            ("rearing_anxiety_vigilance", "Mouse Vigilant Bipedal Rearing Stance"),
            ("rearing_enrichment_forage", "Mouse Foraging & Sniffing Upright Pose"),
        ],
    ),
    # 02. Rat & Behavioral Phenotyping Mazes
    (
        "rat_behavioral_mazes", "labware-assays", "sage_teal",
        ("behavioral-phenotyping", "rodent-maze", "neurobehavior"), ("OBI:0000070", "EFO:0004338"),
        [
            ("open_field_thigmotaxis", "Open-Field Arena Thigmotaxis Track"),
            ("open_field_center_explore", "Open-Field Arena Center-Zone Exploration"),
            ("open_field_hyperlocomotion", "Open-Field Locomotor Activity Tracking Box"),
            ("open_field_anxiolysis", "Open-Field Anxiolytic Center Entry Path"),
            ("open_field_rat_arena", "Laboratory Rat Open-Field Behavioral Arena"),
            ("elevated_plus_closed_arm", "Elevated Plus Maze Closed-Arm Preference"),
            ("elevated_plus_open_entry", "Elevated Plus Maze Open-Arm Entry Track"),
            ("elevated_plus_center_zone", "Elevated Plus Maze Central Decision Zone"),
            ("elevated_plus_anxiety_test", "Elevated Plus Maze Rodent Anxiety Assay"),
            ("elevated_plus_rat_platform", "Elevated Plus Maze Apparatus Top View"),
            ("morris_water_ne_quadrant", "Morris Water Maze Hidden Platform NE Quadrant"),
            ("morris_water_se_probe", "Morris Water Maze Spatial Probe Trial SE"),
            ("morris_water_sw_acquisition", "Morris Water Maze Acquisition Swim Path SW"),
            ("morris_water_nw_reversal", "Morris Water Maze Reversal Learning NW"),
            ("morris_water_cue_navigation", "Morris Water Maze Distal Cue Navigation"),
            ("rotarod_2lane_constant", "Rotarod Two-Lane Constant-Speed Motor Assay"),
            ("rotarod_3lane_accelerating", "Rotarod Accelerating Drum Coordination Test"),
            ("rotarod_4lane_cohort", "Rotarod Four-Lane Preclinical Motor Cohort"),
            ("rotarod_ataxia_latency", "Rotarod Fall-Latency Ataxia Phenotyping"),
            ("rotarod_motor_learning", "Rotarod Grooved Drum Motor Learning Assay"),
            ("y_maze_spontaneous_alt", "Y-Maze Spontaneous Alternation Working Memory"),
            ("y_maze_novel_arm_pref", "Y-Maze Novel-Arm Recognition Exploration"),
            ("y_maze_spatial_forced", "Y-Maze Spatial Reference Memory Track"),
            ("three_chamber_sociability", "Three-Chamber Sociability Stranger Preference"),
            ("three_chamber_social_novelty", "Three-Chamber Social Novelty Recognition Box"),
        ],
    ),
    # 03. Preclinical Dosing & Injection Routes
    (
        "preclinical_dosing_routes", "clinical-medical", "terracotta",
        ("preclinical-dosing", "drug-administration", "in-vivo-route"), ("OBI:0000944", "EFO:0000727"),
        [
            ("iv_tail_vein_bolus", "Intravenous Lateral Tail Vein Bolus Injection"),
            ("iv_tail_vein_infusion", "Intravenous Tail Vein Slow Infusion Route"),
            ("iv_tail_vein_aav_vector", "Intravenous Tail Vein Viral Vector Delivery"),
            ("iv_tail_vein_cell_transfer", "Intravenous Tail Vein Adoptive Cell Transfer"),
            ("iv_tail_vein_tracer", "Intravenous Tail Vein Imaging Tracer Dosing"),
            ("ip_lower_right_quadrant", "Intraperitoneal Lower-Right Quadrant Injection"),
            ("ip_anesthesia_dosing", "Intraperitoneal Preclinical Anesthetic Dosing"),
            ("ip_tamoxifen_induction", "Intraperitoneal Tamoxifen Cre-Induction Route"),
            ("ip_biolum_luciferin", "Intraperitoneal Substrate Bolus Administration"),
            ("ip_repeated_pharmacokinetics", "Intraperitoneal Systemic Pharmacokinetic Dosing"),
            ("sc_dorsal_scruff_tent", "Subcutaneous Dorsal Skin-Fold Tent Injection"),
            ("sc_flank_depot_bleb", "Subcutaneous Flank Slow-Release Depot Bleb"),
            ("sc_vaccine_adjuvant", "Subcutaneous Vaccine Immunization Delivery"),
            ("sc_biologic_monoclonal", "Subcutaneous Monoclonal Antibody Dosing"),
            ("sc_hydration_bolus", "Subcutaneous Perioperative Fluid Support"),
            ("po_oral_gavage_balltip", "Oral Gavage Ball-Tip Needle Esophageal Route"),
            ("po_oral_gavage_stomach", "Intragastric Oral Gavage Bolus Administration"),
            ("po_oral_gavage_smallmol", "Oral Gavage Small-Molecule Bioavailability Dose"),
            ("po_oral_gavage_microbiome", "Oral Gavage Fecal Microbiota Transplantation"),
            ("po_oral_gavage_fasted", "Fasted Preclinical Oral Gavage Dosing"),
            ("icv_stereotaxic_ventricle", "Stereotaxic Intracerebroventricular ICV Injection"),
            ("icv_aso_cns_infusion", "Intracerebroventricular CNS Oligonucleotide Route"),
            ("intranasal_olfactory_drop", "Intranasal Olfactory Epithelium Droplet Delivery"),
            ("intranasal_respiratory_vax", "Intranasal Mucosal Respiratory Dosing Route"),
            ("retro_orbital_venous_sinus", "Retro-Orbital Venous Sinus Intravenous Route"),
        ],
    ),
    # 04. PDX & Humanized Mouse Engraftment
    (
        "pdx_humanized_engraftment", "clinical-medical", "dusty_plum",
        ("pdx", "xenograft", "humanized-mouse", "oncology-model"), ("EFO:0003942", "NCIT:C122936"),
        [
            ("pdx_flank_early_nodule", "Subcutaneous Flank PDX Tumor Engraftment"),
            ("pdx_flank_caliper_measure", "PDX Subcutaneous Tumor Vernier Caliper Sizing"),
            ("pdx_flank_exponential", "PDX Flank Xenograft Exponential Growth Stage"),
            ("pdx_flank_drug_response", "PDX Flank Tumor Therapy Response Assessment"),
            ("pdx_flank_biopsy_endpoint", "PDX Flank Xenograft Endpoint Resection"),
            ("orthotopic_hepatic_graft", "Orthotopic Liver Tumor Xenograft Engraftment"),
            ("orthotopic_pancreatic_graft", "Orthotopic Pancreatic Xenograft Model"),
            ("orthotopic_intracranial_gbm", "Orthotopic Intracranial Glioblastoma Xenograft"),
            ("orthotopic_pulmonary_graft", "Orthotopic Pulmonary Xenograft Engraftment"),
            ("orthotopic_renal_subcapsular", "Orthotopic Renal Capsule Tumor Engraftment"),
            ("humanized_cd34_hspc_iv", "CD34+ Hematopoietic Stem Cell Humanized Mouse"),
            ("humanized_pbmc_engraft", "Human PBMC Engrafted Immuno-Oncology Mouse"),
            ("humanized_bone_marrow_niche", "Humanized Mouse Bone Marrow Reconstitution"),
            ("humanized_splenic_tcells", "Humanized Mouse Splenic T-Cell Repopulation"),
            ("humanized_thymic_selection", "Humanized Mouse Thymic Immune Engraftment"),
            ("pdx_serial_passage_p0_p2", "Serial PDX Tumor Passaging P0 to P2 Expansion"),
            ("pdx_biobank_cohort_split", "PDX Biobank Twin-Cohort Drug Trial Split"),
            ("pdx_clonal_evolution_pass", "Serial PDX Clonal Evolution Passage Workflow"),
            ("pdx_cryopreserved_revival", "Cryopreserved PDX Fragment Re-Engraftment"),
            ("pdx_co_clinical_avatar", "Co-Clinical Patient Avatar PDX Cohort"),
            ("metastatic_lung_liver_seed", "Primary Flank Tumor to Lung-Liver Metastasis"),
            ("metastatic_multiorgan_spread", "Systemic Multi-Organ Metastatic Dissemination"),
            ("metastatic_hematogenous_track", "Hematogenous Metastatic Seeding Mouse Map"),
            ("metastatic_brain_tropism", "CNS-Tropic Metastatic Colonization Model"),
            ("metastatic_dormant_niche", "Pre-Metastatic Niche Colonization Silhouette"),
        ],
    ),
    # 05. Parabiosis Shared-Circulation Surgical Model
    (
        "parabiosis_surgical_model", "animals-anatomy", "terracotta",
        ("parabiosis", "shared-circulation", "heterochronic", "aging-model"), ("OBI:0000070", "NCBITaxon:10090"),
        [
            ("parabiosis_isochronic_young", "Isochronic Young-Young Parabiosis Pair"),
            ("parabiosis_isochronic_aged", "Isochronic Aged-Aged Parabiosis Pair"),
            ("parabiosis_dorsal_suture", "Parabiosis Dorsal Flank Surgical Anastomosis"),
            ("parabiosis_paired_recovery", "Post-Operative Conjoined Parabiosis Model"),
            ("parabiosis_longitudinal_pair", "Longitudinal Shared-Circulation Mouse Pair"),
            ("parabiosis_heterochronic_pair", "Heterochronic Young-Old Parabiosis Model"),
            ("parabiosis_rejuvenation_flow", "Heterochronic Systemic Factor Exchange Pair"),
            ("parabiosis_progeric_contrast", "Heterochronic Aging Contrast Circulation"),
            ("parabiosis_immune_chimerism", "Parabiosis Circulating Immune Chimerism Pair"),
            ("parabiosis_metabolic_cross", "Heterochronic Metabolic Cross-Circulation"),
            ("anastomosis_microvessel_3", "Flank Microvascular Anastomosis Capillary Bridge"),
            ("anastomosis_arteriovenous", "Cross-Circulation Arteriovenous Anastomosis"),
            ("anastomosis_neovascular_5", "Dense Neovascular Anastomosis Suture Plane"),
            ("anastomosis_endothelial_join", "Surgical Flank Endothelial Capillary Fusion"),
            ("anastomosis_blood_exchange", "Bidirectional Shared-Circulation Vascular Seam"),
            ("tracer_gfp_equilibration", "Parabiosis GFP+ Cell Equilibration Gradient"),
            ("tracer_dye_cross_circulation", "Vascular Fluorescent Dye Equilibration Assay"),
            ("tracer_plasma_proteome", "Circulating Plasma Proteome Transfer Model"),
            ("tracer_cd45_congenic_mix", "CD45.1/CD45.2 Congenic Chimerism Verification"),
            ("tracer_evans_blue_confirm", "Cross-Circulation Vascular Patency Confirmation"),
            ("sham_parabiosis_control", "Sham-Operated Separated Control Mouse Pair"),
            ("sham_parabiosis_unjoined", "Unjoined Littermate Control Pair Housing"),
            ("sham_surgical_baseline", "Surgical Incision Sham-Parabiosis Control"),
            ("parabiosis_detachment_post", "Post-Parabiosis Surgical Separation Recovery"),
            ("parabiosis_barrier_control", "Non-Anastomosed Control Comparison Pair"),
        ],
    ),
    # 06. Germ-Free Gnotobiotic Isolator Chamber
    (
        "gnotobiotic_isolator", "labware-assays", "slate_blue",
        ("gnotobiotic", "germ-free", "microbiome-isolator", "sterile-housing"), ("OBI:0000968", "EFO:0007874"),
        [
            ("isolator_flexible_vinyl_dome", "Flexible-Film Germ-Free Gnotobiotic Isolator"),
            ("isolator_twin_glove_ports", "Gnotobiotic Isolator Twin Neoprene Glove Ports"),
            ("isolator_sterile_handling", "Sterile Germ-Free Mouse Handling Isolator"),
            ("isolator_positive_dome", "Positive-Pressure Vinyl Barrier Isolator"),
            ("isolator_breeding_colony", "Germ-Free Axenic Breeding Colony Isolator"),
            ("isolator_transfer_port_lock", "Gnotobiotic Isolator Autoclave Transfer Port"),
            ("isolator_supply_cylinder", "Sterile Supply Cylinder Transfer Lock"),
            ("isolator_peracetic_port", "Chemical Sterilant Transfer Port Chamber"),
            ("isolator_diet_entry_lock", "Autoclaved Chow & Bedding Entry Port"),
            ("isolator_sample_export", "Aseptic Fecal Sample Export Port Lock"),
            ("isolator_hepa_blower_flow", "HEPA-Filtered Positive-Pressure Airflow Isolator"),
            ("isolator_manometer_gauge", "Isolator Differential Pressure Manometer Monitor"),
            ("isolator_dual_hepa_exhaust", "Dual HEPA Intake & Exhaust Isolator System"),
            ("isolator_airflow_integrity", "Positive-Pressure Barrier Integrity Chamber"),
            ("isolator_biocontainment_hepa", "Negative-Pressure Biosafety Gnotobiotic Unit"),
            ("gnotobiotic_monocolonization", "Gnotobiotic Single-Strain Mono-Colonization"),
            ("gnotobiotic_defined_consortium", "Defined Synthetic Microbiota Colonization Unit"),
            ("gnotobiotic_human_fmt_chamber", "Humanized-Microbiota Gnotobiotic Isolator"),
            ("gnotobiotic_pathobiont_iso", "Defined Pathobiont Challenge Isolator"),
            ("gnotobiotic_metabolite_flora", "Microbial Metabolite Gnotobiotic Study Unit"),
            ("isolator_double_tier_rack", "Multi-Tier Double-Cage Gnotobiotic Rack"),
            ("isolator_cohort_housing", "Stacked Germ-Free Cohort Housing Isolator"),
            ("isolator_ivc_hermetic_rack", "Hermetic Gnotobiotic Ventilated Cage Rack"),
            ("isolator_high_density_axenic", "High-Density Axenic Mouse Isolator"),
            ("isolator_dual_cohort_unit", "Dual-Cage Parallel Gnotobiotic Experimental Unit"),
        ],
    ),
    # 07. Metabolic Cage (Indirect Calorimetry VO2/VCO2)
    (
        "metabolic_cage_calorimetry", "labware-assays", "sage_teal",
        ("metabolic-cage", "indirect-calorimetry", "vo2-vco2", "energy-expenditure"), ("OBI:0000070", "EFO:0004340"),
        [
            ("calorimetry_vo2_vco2_manifold", "Indirect Calorimetry O2/CO2 Gas Manifold Cage"),
            ("calorimetry_open_circuit", "Open-Circuit Respirometry Metabolic Chamber"),
            ("calorimetry_energy_expend", "Mouse Energy Expenditure Gas Analyzer Cage"),
            ("calorimetry_thermoneutral", "Thermoneutral Indirect Calorimetry Chamber"),
            ("calorimetry_cold_exposure", "Cold-Induced Thermogenesis Metabolic Cage"),
            ("metabolic_food_water_loadcell", "Metabolic Cage Food & Water Mass Load Cells"),
            ("metabolic_meal_pattern", "High-Resolution Meal Pattern Intake Cage"),
            ("metabolic_drinking_bout", "Automated Water Sipper Intake Sensor Cage"),
            ("metabolic_pair_feeding", "Restricted Access Pair-Feeding Metabolic Cage"),
            ("metabolic_high_fat_intake", "Caloric Intake Mass-Balance Phenotyping Cage"),
            ("metabolic_ir_beam_grid", "Infrared Beam-Break Locomotor Metabolic Cage"),
            ("metabolic_xy_activity_array", "XY-Plane Infrared Activity Monitoring Cage"),
            ("metabolic_rearing_z_beam", "XYZ Infrared Rearing & Ambulation Cage"),
            ("metabolic_circadian_activity", "Circadian Locomotor Beam-Break Home Cage"),
            ("metabolic_sedentary_profile", "Home-Cage Spontaneous Activity Photobeam Array"),
            ("metabolic_urine_feces_funnel", "Urine & Feces Separation Funnel Metabolic Cage"),
            ("metabolic_renal_clearance", "24-Hour Urine Collection Renal Metabolic Cage"),
            ("metabolic_fecal_calorimetry", "Fecal Energy Absorption Collection Cage"),
            ("metabolic_electrolyte_balance", "Renal Electrolyte Balance Separation Cage"),
            ("metabolic_pk_excretion", "Drug Excretion Mass-Balance Metabolic Cage"),
            ("metabolic_rer_circadian_wave", "Respiratory Exchange Ratio Circadian Waveform"),
            ("metabolic_lipid_oxidation", "Low-RER Lipid Oxidation Metabolic Profile"),
            ("metabolic_carb_oxidation", "High-RER Carbohydrate Oxidation Cycle Cage"),
            ("metabolic_dark_phase_peak", "Nocturnal Dark-Phase Energy Expenditure Trace"),
            ("metabolic_fasting_refeed", "Fasting-to-Refeeding RER Transition Cage"),
        ],
    ),
    # 08. Implantable Osmotic Minipump & Wireless Telemetry Probe
    (
        "minipump_telemetry_implant", "clinical-medical", "muted_ochre",
        ("osmotic-minipump", "wireless-telemetry", "preclinical-implant"), ("OBI:0000968", "EFO:0000727"),
        [
            ("osmotic_pump_cutaway_7d", "Implantable Osmotic Minipump 7-Day Cutaway"),
            ("osmotic_pump_cutaway_28d", "Implantable Osmotic Minipump 28-Day Cutaway"),
            ("osmotic_pump_salt_sleeve", "Osmotic Minipump Semi-Permeable Salt Engine"),
            ("osmotic_pump_zero_order", "Zero-Order Constant-Rate Osmotic Minipump"),
            ("osmotic_pump_flow_moderator", "Osmotic Minipump Flow Moderator Reservoir"),
            ("osmotic_pump_icv_catheter", "Osmotic Minipump with Brain ICV Infusion Kit"),
            ("osmotic_pump_intrathecal", "Osmotic Minipump Intrathecal Catheter Delivery"),
            ("osmotic_pump_portal_infuse", "Osmotic Minipump Vascular Catheter Coupling"),
            ("osmotic_pump_chronic_ang2", "Chronic Systemic Peptide Infusion Minipump"),
            ("osmotic_pump_stereotaxic", "Subcutaneous Minipump to Cranial Cannula"),
            ("telemetry_ecg_biopotential", "Implantable Wireless ECG Biopotential Probe"),
            ("telemetry_eeg_emg_sleep", "Wireless EEG/EMG Sleep-Architecture Telemetry"),
            ("telemetry_blood_pressure", "Implantable Radiotelemetry Arterial Pressure Probe"),
            ("telemetry_dual_lead_cardiac", "Twin-Lead Wireless Cardiac Telemetry Capsule"),
            ("telemetry_chronic_awake", "Freely Moving Rodent Wireless Telemetry Unit"),
            ("rfid_subcut_temp_chip", "Subcutaneous RFID Core Temperature Transponder"),
            ("rfid_animal_id_microchip", "Glass-Encapsulated RFID Identification Microchip"),
            ("rfid_activity_interrogator", "Wireless RFID Home-Cage Activity Transponder"),
            ("rfid_thermoregulation_tag", "Subcutaneous Brown-Fat Thermogenesis Sensor"),
            ("rfid_cohort_tracking_tag", "Group-Housed RFID Phenotyping Transponder"),
            ("optogenetic_fiber_ferrule", "Implantable Optical Fiber Ferrule & Headcap"),
            ("optogenetic_chr2_blue_cone", "Implantable Optogenetic Activation Light Cone"),
            ("optogenetic_photometry_tip", "Fiber Photometry Calcium Recording Implant"),
            ("optogenetic_deep_striatal", "Deep-Brain Optical Fiber Stereotaxic Ferrule"),
            ("optogenetic_wireless_led", "Cranial Cement Headcap Optical Stimulation Probe"),
        ],
    ),
    # 09. Zebrafish Adult Anatomy & Caudal Fin Regeneration
    (
        "zebrafish_adult_anatomy", "animals-anatomy", "slate_blue",
        ("danio-rerio", "zebrafish", "teleost-model", "fin-regeneration"), ("NCBITaxon:7955", "UBERON:0000468"),
        [
            ("zebrafish_ab_wildtype", "Adult Zebrafish (Danio rerio) Wild-Type Lateral"),
            ("zebrafish_tu_striped", "Adult Zebrafish Longitudinal Melanophore Stripes"),
            ("zebrafish_male_slender", "Adult Male Zebrafish Lateral Silhouette"),
            ("zebrafish_female_gravid", "Adult Female Zebrafish Lateral Silhouette"),
            ("zebrafish_dorsal_anal_fins", "Adult Zebrafish Fin Ray Anatomical Silhouette"),
            ("zebrafish_fin_amputation_0dpa", "Zebrafish Caudal Fin Amputation Plane 0 dpa"),
            ("zebrafish_fin_blastema_2dpa", "Zebrafish Caudal Fin Wound Epidermis 2 dpa"),
            ("zebrafish_fin_outgrowth_4dpa", "Zebrafish Caudal Fin Blastema Outgrowth 4 dpa"),
            ("zebrafish_fin_rays_7dpa", "Zebrafish Caudal Fin Lepidotrichia Regrowth 7 dpa"),
            ("zebrafish_fin_complete_14dpa", "Zebrafish Caudal Fin Complete Regeneration"),
            ("zebrafish_lateral_line_trunk", "Zebrafish Posterior Lateral Line Neuromasts"),
            ("zebrafish_neuromast_rosettes", "Zebrafish Mechanosensory Neuromast Array"),
            ("zebrafish_hair_cell_assay", "Zebrafish Lateral Line Ototoxicity Assay"),
            ("zebrafish_supraorbital_line", "Zebrafish Cranial & Trunk Neuromast Pattern"),
            ("zebrafish_flow_sensing", "Zebrafish Hydrodynamic Lateral Line System"),
            ("zebrafish_casper_transparent", "Transparent Casper Mutant Zebrafish Viscera"),
            ("zebrafish_swim_bladder", "Adult Zebrafish Bilobed Swim Bladder Anatomy"),
            ("zebrafish_internal_organs", "Optically Clear Zebrafish Heart & Gut View"),
            ("zebrafish_melanoma_graft", "Transparent Adult Zebrafish Xenograft Model"),
            ("zebrafish_crystal_mutant", "Pigmentless Mutant Zebrafish Internal View"),
            ("zebrafish_isv_angiogenesis", "Zebrafish Trunk Intersegmental Vessel Plexus"),
            ("zebrafish_da_pcv_axial", "Zebrafish Dorsal Aorta & Cardinal Vein Axial View"),
            ("zebrafish_dlav_sprouting", "Zebrafish DLAV Angiogenic Sprouting Trunk"),
            ("zebrafish_lymphatic_thoracic", "Zebrafish Trunk Vascular & Thoracic Duct View"),
            ("zebrafish_flk1_vasculature", "Transgenic Zebrafish Trunk Angiogenesis Assay"),
        ],
    ),
    # 10. Zebrafish Embryo Developmental Stages
    (
        "zebrafish_embryo_stages", "animals-anatomy", "muted_ochre",
        ("danio-rerio", "zebrafish-embryo", "developmental-staging"), ("NCBITaxon:7955", "ZFS:0000001"),
        [
            ("zf_1cell_zygote_chorion", "Zebrafish 1-Cell Zygote Inside Chorion (0.2 hpf)"),
            ("zf_2cell_cleavage_stage", "Zebrafish 2-Cell Meroblastic Cleavage (0.75 hpf)"),
            ("zf_4cell_cleavage_stage", "Zebrafish 4-Cell Blastomere Cleavage (1 hpf)"),
            ("zf_8cell_cleavage_stage", "Zebrafish 8-Cell Early Cleavage Stage (1.25 hpf)"),
            ("zf_16cell_blastodisc", "Zebrafish Multi-Cell Blastodisc Cap (1.5 hpf)"),
            ("zf_50pct_epiboly_germring", "Zebrafish 50% Epiboly Germ Ring Stage (5.3 hpf)"),
            ("zf_shield_organizer", "Zebrafish Embryonic Shield Organizer Stage (6 hpf)"),
            ("zf_75pct_epiboly_gastrula", "Zebrafish 75% Epiboly Gastrulation (8 hpf)"),
            ("zf_90pct_epiboly_yolkplug", "Zebrafish 90% Epiboly Yolk Plug Stage (9 hpf)"),
            ("zf_bud_stage_tailbud", "Zebrafish Tailbud Epiboly Completion (10 hpf)"),
            ("zf_24hpf_pharyngula_somites", "Zebrafish 24 hpf Pharyngula Chevron Somites"),
            ("zf_24hpf_optic_otic_vesicle", "Zebrafish 24 hpf Optic Cup & Otic Vesicle"),
            ("zf_18somite_segmentation", "Zebrafish 18-Somite Segmentation Embryo"),
            ("zf_prim5_tail_extension", "Zebrafish Prim-5 Curled Embryo in Chorion"),
            ("zf_24hpf_pigmentation_onset", "Zebrafish 24 hpf Retinal Pigment Onset"),
            ("zf_48hpf_hatching_heart", "Zebrafish 48 hpf Hatching Stage Beating Heart"),
            ("zf_48hpf_yolk_extension", "Zebrafish 48 hpf Yolk Extension & Melanophores"),
            ("zf_48hpf_pectoral_fin_bud", "Zebrafish 48 hpf Pectoral Fin Bud Stage"),
            ("zf_48hpf_cardiac_loop", "Zebrafish 48 hpf Cardiac Looping Embryo"),
            ("zf_72hpf_protruding_mouth", "Zebrafish 72 hpf Protruding Mouth Larva"),
            ("zf_5dpf_free_swimming", "Zebrafish 5 dpf Free-Swimming Larva"),
            ("zf_5dpf_swim_bladder", "Zebrafish 5 dpf Inflated Swim Bladder Larva"),
            ("zf_5dpf_fin_fold_lateral", "Zebrafish 5 dpf Continuous Fin-Fold Larva"),
            ("zf_5dpf_drug_screen_larva", "Zebrafish 5 dpf High-Throughput Screening Larva"),
            ("zf_6dpf_feeding_larva", "Zebrafish 6 dpf Exogenous Feeding Larva"),
        ],
    ),
    # 11. Drosophila melanogaster Life Cycle
    (
        "drosophila_life_cycle", "animals-anatomy", "muted_ochre",
        ("drosophila-melanogaster", "fruit-fly", "metamorphosis"), ("NCBITaxon:7227", "FBdv:00005259"),
        [
            ("dros_egg_dorsal_appendages", "Drosophila Chorionated Egg Dorsal Appendages"),
            ("dros_egg_syncytial_blastoderm", "Drosophila Syncytial Blastoderm Egg Stage"),
            ("dros_egg_micropyle_anterior", "Drosophila Egg Anterior Micropyle & Chorion"),
            ("dros_egg_cellular_blastoderm", "Drosophila Cellular Blastoderm Embryo"),
            ("dros_egg_microinjection", "Drosophila Syncytial Embryo Germ-Line Stage"),
            ("dros_larva_3rd_instar", "Drosophila 3rd-Instar Wandering Larva"),
            ("dros_larva_mouth_hooks", "Drosophila Larva Cephalopharyngeal Mouth Hooks"),
            ("dros_larva_tracheal_trunks", "Drosophila Larva Dorsal Tracheal System"),
            ("dros_larva_denticle_belts", "Drosophila Segmented Larval Denticle Belts"),
            ("dros_larva_crawling_posture", "Drosophila Crawling 3rd-Instar Larva Profile"),
            ("dros_puparium_white_prepupa", "Drosophila White Prepupa Barrel Case"),
            ("dros_puparium_anterior_horn", "Drosophila Puparium Anterior Respiratory Horns"),
            ("dros_puparium_pharate_adult", "Drosophila Pharate Adult Inside Puparium"),
            ("dros_puparium_eye_pigment", "Drosophila Late Pupa Pigmented Compound Eyes"),
            ("dros_puparium_wing_pads", "Drosophila Pupal Developing Wing Pads"),
            ("dros_adult_wildtype_dorsal", "Adult Drosophila melanogaster Dorsal Silhouette"),
            ("dros_adult_female_tergites", "Adult Female Drosophila Striped Abdomen"),
            ("dros_adult_male_melanized", "Adult Male Drosophila Dorsal Morphology"),
            ("dros_adult_wing_venation", "Adult Drosophila L2-L5 Longitudinal Wing Veins"),
            ("dros_adult_red_compound_eye", "Adult Drosophila Compound Eye & Thorax"),
            ("dros_lifecycle_complete_ring", "Drosophila Complete 4-Stage Life Cycle Diagram"),
            ("dros_lifecycle_egg_to_adult", "Drosophila Holometabolous Metamorphosis Cycle"),
            ("dros_lifecycle_25c_10day", "Drosophila 10-Day Developmental Cycle Schematic"),
            ("dros_lifecycle_instar_pupa", "Drosophila Embryo-Larva-Pupa-Adult Ring"),
            ("dros_lifecycle_genetics_loop", "Drosophila Genetic Cross Generation Cycle"),
        ],
    ),
    # 12. Drosophila Imaginal Discs & Polytene Salivary Chromosomes
    (
        "drosophila_imaginal_polytene", "animals-anatomy", "dusty_plum",
        ("imaginal-disc", "polytene-chromosome", "drosophila-genetics"), ("NCBITaxon:7227", "FBbt:00001760"),
        [
            ("wing_disc_ap_dv_axes", "Drosophila Wing Imaginal Disc A/P & D/V Axes"),
            ("wing_disc_pouch_notum", "Wing Imaginal Disc Pouch, Hinge & Notum"),
            ("wing_disc_dpp_boundary", "Wing Imaginal Disc Dpp Compartment Organizer"),
            ("wing_disc_wg_margin", "Wing Imaginal Disc Wingless Margin Stripe"),
            ("wing_disc_epithelial_folds", "Wing Imaginal Disc Concentric Hinge Folds"),
            ("eye_antennal_morphogenetic", "Eye-Antennal Imaginal Disc Morphogenetic Furrow"),
            ("eye_antennal_ommatidia_rows", "Eye Imaginal Disc Ommatidial Photoreceptor Rows"),
            ("eye_antennal_furrow_advance", "Eye Disc Advancing Furrow Differentiation Wave"),
            ("eye_antennal_bilobed_disc", "Bilobed Eye-Antennal Imaginal Disc Anatomy"),
            ("eye_antennal_r8_founder", "Eye Imaginal Disc R8 Founder Cluster Pattern"),
            ("leg_disc_concentric_rings", "Leg Imaginal Disc Concentric Tarsal Rings"),
            ("leg_disc_wg_dpp_distal", "Leg Imaginal Disc Ventral Wg & Dorsal Dpp"),
            ("leg_disc_telescoping_tip", "Leg Imaginal Disc Distal Claw Primordium"),
            ("leg_disc_proximal_coxa", "Leg Imaginal Disc Coxa-Trochanter-Femur Zones"),
            ("leg_disc_dll_dac_rings", "Leg Imaginal Disc Nested Gene Expression Rings"),
            ("polytene_chromocenter_arms", "Drosophila Polytene Salivary Chromosome Spread"),
            ("polytene_ecdysone_puff_2l", "Polytene Chromosome Active Ecdysone Puff 2L"),
            ("polytene_band_interband", "Polytene Chromatin Dark Band & Interband Pattern"),
            ("polytene_heat_shock_puff", "Polytene Salivary Chromosome Heat-Shock Puff"),
            ("polytene_x_dosage_comp", "Polytene X-Chromosome Dosage Compensation Arm"),
            ("dros_karyotype_4chrom", "Drosophila 4-Chromosome Karyotype Spread"),
            ("dros_balancer_cyo_loop", "Drosophila CyO Chromosome II Inversion Balancer"),
            ("dros_balancer_tm3_loop", "Drosophila TM3 Chromosome III Inversion Loop"),
            ("dros_dot_chrom4_heterochrom", "Drosophila Metacentric & Dot Chromosome IV"),
            ("dros_synapsed_homologs", "Drosophila Somatic Homolog Pairing Karyotype"),
        ],
    ),
    # 13. Caenorhabditis elegans Hermaphrodite Anatomy & Life Stages
    (
        "celegans_hermaphrodite", "animals-anatomy", "sage_teal",
        ("caenorhabditis-elegans", "nematode", "hermaphrodite"), ("NCBITaxon:6239", "WBbt:0007833"),
        [
            ("celegans_adult_hermaphrodite", "C. elegans Adult Hermaphrodite Full Anatomy"),
            ("celegans_reflexed_gonads", "C. elegans U-Shaped Anterior & Posterior Gonads"),
            ("celegans_vulva_oocytes", "C. elegans Ventral Vulva & Oocyte Maturation"),
            ("celegans_sinusoidal_posture", "C. elegans Sinusoidal Undulatory Body Plan"),
            ("celegans_gravid_embryos", "C. elegans Gravid Uterus with Embryos"),
            ("celegans_pharynx_bilobed", "C. elegans Bilobed Muscular Pharynx Anatomy"),
            ("celegans_terminal_bulb", "C. elegans Terminal Bulb Y-Shaped Grinder"),
            ("celegans_pharyngeal_pumping", "C. elegans Pharyngeal Pumping Contraction Cycle"),
            ("celegans_procorpus_isthmus", "C. elegans Procorpus, Metacorpus & Isthmus"),
            ("celegans_bacterial_grinding", "C. elegans Pharyngeal Grinder Feeding Assay"),
            ("celegans_dauer_diapause", "C. elegans Stress-Arrested Dauer Larva"),
            ("celegans_dauer_buccal_plug", "C. elegans Dauer Sealed Buccal Plug & Alae"),
            ("celegans_dauer_lipid_stores", "C. elegans Dauer Intestinal Lipid Droplets"),
            ("celegans_dauer_longevity", "C. elegans Insulin/DAF-16 Dauer Diapause Stage"),
            ("celegans_dauer_cuticle", "C. elegans Slender Remodeled Dauer Cuticle"),
            ("celegans_chemotaxis_plate", "C. elegans Agar Plate Chemotaxis Track"),
            ("celegans_odorant_gradient", "C. elegans Sinusoidal Odorant Attraction Path"),
            ("celegans_omega_turn_track", "C. elegans Foraging Locomotion & Reversal Track"),
            ("celegans_lawn_exploration", "C. elegans Bacterial Lawn Chemotaxis Assay"),
            ("celegans_thermotaxis_path", "C. elegans Plate Migration Behavior Trajectory"),
            ("celegans_ab_p1_asymmetric", "C. elegans Asymmetric AB/P1 First Cleavage"),
            ("celegans_p_granules_posterior", "C. elegans Posterior P-Granule Segregation"),
            ("celegans_par_polarity_egg", "C. elegans PAR Anterior-Posterior Polarity Egg"),
            ("celegans_3fold_pretzel", "C. elegans 3-Fold Pretzel-Stage Embryo"),
            ("celegans_prehatch_coiled", "C. elegans Coiled Pre-Hatching Larva in Eggshell"),
        ],
    ),
    # 14. Xenopus laevis Frog & Classical Embryology
    (
        "xenopus_frog_embryology", "animals-anatomy", "sage_teal",
        ("xenopus-laevis", "amphibian-embryology", "spemann-organizer"), ("NCBITaxon:8355", "XAO:0003000"),
        [
            ("xenopus_adult_dorsal", "Adult Xenopus laevis Aquatic Frog Silhouette"),
            ("xenopus_webbed_hindfeet", "Xenopus laevis Clawed Webbed Hindfeet View"),
            ("xenopus_tropicalis_diploid", "Xenopus tropicalis Diploid Frog Dorsal Profile"),
            ("xenopus_lateral_line_skin", "Xenopus laevis Dorsal Lateral-Line Stitch Marks"),
            ("xenopus_oocyte_donor", "Adult Female Xenopus laevis Oocyte Model"),
            ("xenopus_2cell_meridional", "Xenopus 2-Cell Meridional Cleavage Embryo"),
            ("xenopus_4cell_animal_vegetal", "Xenopus 4-Cell Pigmented Animal-Vegetal Pole"),
            ("xenopus_8cell_equatorial", "Xenopus 8-Cell Holoblastic Cleavage Stage"),
            ("xenopus_16cell_morula", "Xenopus 16-Cell Radial Cleavage Blastomeres"),
            ("xenopus_32cell_blastula", "Xenopus 32-Cell Early Blastula Stage"),
            ("xenopus_gastrula_dorsal_lip", "Xenopus Gastrula Dorsal Blastopore Lip Cutaway"),
            ("xenopus_spemann_organizer", "Spemann-Mangold Dorsal Organizer Involution"),
            ("xenopus_archenteron_expand", "Xenopus Archenteron Expansion & Blastocoel"),
            ("xenopus_epiboly_yolk_plug", "Xenopus Gastrula Epiboly & Mesoderm Migration"),
            ("xenopus_bottle_cell_invag", "Xenopus Blastopore Bottle-Cell Invagination"),
            ("xenopus_neurula_plate_open", "Xenopus Early Neurula Keyhole Neural Plate"),
            ("xenopus_neurula_elevating", "Xenopus Mid-Neurula Elevating Neural Folds"),
            ("xenopus_neurula_converging", "Xenopus Late Neurula Neural Fold Convergence"),
            ("xenopus_neurula_zippering", "Xenopus Neural Tube Closure Zippering Stage"),
            ("xenopus_neurula_closed_tube", "Xenopus Closed Dorsal Neural Tube Embryo"),
            ("xenopus_tadpole_stage40", "Xenopus Stage-40 Swimming Tadpole Lateral"),
            ("xenopus_tadpole_myotomes", "Xenopus Tadpole Chevron Tail Myotomes"),
            ("xenopus_tadpole_spiral_gut", "Xenopus Transparent Tadpole Coiled Gut"),
            ("xenopus_tadpole_fin_fold", "Xenopus Tadpole Dorsal-Ventral Tail Fin"),
            ("xenopus_tadpole_regen_model", "Xenopus Swimming Tadpole Regeneration Model"),
        ],
    ),
    # 15. Chick (Gallus gallus) Hamburger-Hamilton Stages & CAM Assay
    (
        "chick_embryo_cam_assay", "animals-anatomy", "terracotta",
        ("gallus-gallus", "chick-embryo", "cam-assay", "angiogenesis"), ("NCBITaxon:9031", "UBERON:0003106"),
        [
            ("chick_hh2_initial_streak", "Chick HH2 Initial Primitive Streak Blastoderm"),
            ("chick_hh3_mid_streak", "Chick HH3 Elongating Primitive Streak"),
            ("chick_hh4_hensens_node", "Chick HH4 Definitive Streak & Hensen's Node"),
            ("chick_hh5_head_process", "Chick HH5 Hensen's Node & Notochordal Process"),
            ("chick_hh4_polonaise_flow", "Chick Blastoderm Epiblast Polonaise Movement"),
            ("chick_hh14_flexion_heart", "Chick HH14 Cervical Flexion & Looped Heart"),
            ("chick_hh18_optic_somites", "Chick HH18 Curved Embryo Optic Cup & Somites"),
            ("chick_hh20_pharyngeal_arch", "Chick HH20 Pharyngeal Arches & Wing Bud"),
            ("chick_hh22_limb_outgrowth", "Chick HH22 Limb Bud Outgrowth Embryo"),
            ("chick_hh24_vascular_embryo", "Chick HH24 Developmental Atlas Silhouette"),
            ("chick_cam_windowed_egg", "Windowed Hen Eggshell CAM Angiogenesis Assay"),
            ("chick_cam_tumor_xenograft", "Chick CAM Silicone O-Ring Tumor Graft Assay"),
            ("chick_cam_proangiogenic", "Chick CAM Pro-Angiogenic Vessel Sprouting"),
            ("chick_cam_antiangiogenic", "Chick CAM Anti-Angiogenic Drug Screening"),
            ("chick_cam_hydrogel_pellet", "Chick CAM Growth-Factor Hydrogel Pellet"),
            ("chick_ex_ovo_dish_cam", "Ex-Ovo Shell-Less Culture Dish CAM Assay"),
            ("chick_ex_ovo_radial_vessels", "Ex-Ovo Radial Angiogenic Capillary Convergence"),
            ("chick_ex_ovo_live_imaging", "Ex-Ovo Optical Access CAM Intravital Assay"),
            ("chick_ex_ovo_graft_screen", "Ex-Ovo Multi-Site Vascular Graft Screening"),
            ("chick_ex_ovo_nanoparticle", "Ex-Ovo CAM Microvascular Delivery Assay"),
            ("chick_amniote_membranes", "Amniote Egg Extraembryonic Membranes Cutaway"),
            ("chick_allantois_gas_exchange", "Avian Allantois & Chorion Respiratory Interface"),
            ("chick_amnion_yolk_sac", "Chick Amniotic Cavity & Yolk Sac Cutaway"),
            ("chick_air_cell_embryo", "Avian Egg Air Cell & Extraembryonic Vascularity"),
            ("chick_chorioallantoic_fuse", "Fused Chorioallantoic Membrane Egg Cross-Section"),
        ],
    ),
    # 16. Hydra & Planarian Bipolar Regeneration
    (
        "hydra_planarian_regeneration", "animals-anatomy", "sage_teal",
        ("hydra", "planarian", "schmidtea-mediterranea", "regeneration"), ("NCBITaxon:6085", "NCBITaxon:79327"),
        [
            ("hydra_polyp_budding", "Hydra Freshwater Polyp with Asexual Daughter Bud"),
            ("hydra_tentacle_crown", "Hydra Hypostome Organizer & Tentacle Crown"),
            ("hydra_basal_foot_disc", "Hydra Basal Foot Disc & Gastric Body Column"),
            ("hydra_cnidocyte_arms", "Hydra Six-Tentacle Cnidocyte Feeding Polyp"),
            ("hydra_head_organizer", "Hydra Apical Wnt Head Organizer Polyp"),
            ("planarian_intact_ocelli", "Intact Planarian (Schmidtea) Auricles & Eyespots"),
            ("planarian_triclad_gut", "Planarian Branched Triclad Gastrovascular Gut"),
            ("planarian_central_pharynx", "Planarian Muscular Pharynx & Head Ganglia"),
            ("planarian_neoblast_body", "Planarian Pluripotent Neoblast Body Plan"),
            ("planarian_dorsal_anatomy", "Planarian Dorsal Flatworm Anatomical Silhouette"),
            ("planarian_3fragment_cut", "Planarian Transverse Amputation 3-Fragment Model"),
            ("planarian_head_blastema", "Planarian Unpigmented Anterior Head Blastema"),
            ("planarian_trunk_bipolar", "Planarian Trunk Fragment Bipolar Regeneration"),
            ("planarian_tail_regrowth", "Planarian Tail Fragment Anterior Regrowth"),
            ("planarian_amputation_planes", "Planarian Dual Transverse Amputation Assay"),
            ("planarian_wnt_notum_axis", "Planarian Anterior Notum vs Posterior Wnt Gradient"),
            ("planarian_beta_catenin_grad", "Planarian Posterior Beta-Catenin Polarity Axis"),
            ("planarian_ap_morphogen_map", "Planarian Anterior-Posterior Morphogen Map"),
            ("planarian_positional_control", "Planarian Muscle Positional Control Gene Axis"),
            ("planarian_polarity_reset", "Planarian Wound-Induced Polarity Gradient"),
            ("planarian_double_head_rnai", "Planarian Double-Headed Bipolar Phenotype"),
            ("planarian_ectopic_posterior", "Beta-Catenin RNAi Ectopic Posterior Head"),
            ("planarian_symmetric_ocelli", "Bipolar Two-Headed Planarian Symmetrical Eyespots"),
            ("planarian_wnt_loss_phenotype", "Planarian Wnt-Knockdown Bipolar Axis Inversion"),
            ("planarian_janus_regeneration", "Janus Double-Headed Planarian Regeneration Model"),
        ],
    ),
    # 17. Axolotl (Ambystoma mexicanum) & Limb Blastema Regeneration
    (
        "axolotl_limb_blastema", "animals-anatomy", "terracotta",
        ("axolotl", "ambystoma-mexicanum", "blastema", "limb-regeneration"), ("NCBITaxon:8296", "GO:0031100"),
        [
            ("axolotl_neotenic_lateral", "Neotenic Axolotl (Ambystoma mexicanum) Lateral"),
            ("axolotl_external_gill_rami", "Axolotl Feathery External Gill Rami Silhouette"),
            ("axolotl_leucistic_model", "Leucistic Axolotl Laboratory Model Silhouette"),
            ("axolotl_dorsal_fin_tail", "Axolotl Aquatic Tail Fin & Limbs Profile"),
            ("axolotl_paedomorphic_adult", "Paedomorphic Adult Axolotl Lateral Anatomy"),
            ("axolotl_blastema_wound_epi", "Axolotl Limb Stump Wound Epidermis Stage"),
            ("axolotl_blastema_early_cone", "Axolotl Early-Bud Conical Limb Blastema"),
            ("axolotl_blastema_aec_cap", "Axolotl Limb Blastema Apical Epidermal Cap"),
            ("axolotl_blastema_mid_bud", "Axolotl Mid-Bud Mesenchymal Blastema Proliferation"),
            ("axolotl_blastema_late_cone", "Axolotl Late-Bud Elongating Forelimb Blastema"),
            ("axolotl_palette_stage_limb", "Axolotl Regenerating Limb Palette Stage"),
            ("axolotl_early_digit_cartilage", "Axolotl Early-Digit Chondrogenic Condensations"),
            ("axolotl_4digit_outgrowth", "Axolotl Four-Digit Forelimb Regeneration Stage"),
            ("axolotl_notch_digit_pattern", "Axolotl Interdigital Notch Digit Patterning"),
            ("axolotl_repatterned_hand", "Axolotl Regenerating Autopod Cartilage Rays"),
            ("axolotl_skeletal_forelimb", "Axolotl Forelimb Stylopod-Zeugopod-Autopod Bones"),
            ("axolotl_positional_memory", "Axolotl Proximo-Distal Positional Memory Map"),
            ("axolotl_proximal_amp_level", "Axolotl Upper-Arm Humerus Regeneration Axis"),
            ("axolotl_distal_amp_level", "Axolotl Lower-Arm Radius-Ulna Regeneration Axis"),
            ("axolotl_4digit_skeletal", "Axolotl Articulated 4-Digit Forelimb Skeleton"),
            ("axolotl_tail_cord_blastema", "Axolotl Tail Spinal Cord & Notochord Regeneration"),
            ("axolotl_ependymal_ampulla", "Axolotl Extending Ependymal Radial Glial Tube"),
            ("axolotl_tail_fin_regrowth", "Axolotl Tail Fin & Myotome Blastema Outgrowth"),
            ("axolotl_spinal_gap_bridge", "Axolotl Scar-Free Spinal Cord Regeneration"),
            ("axolotl_caudal_regen_axis", "Axolotl Caudal Neural-Skeletal Regeneration"),
        ],
    ),
    # 18. Comparative Non-Model Organisms
    (
        "comparative_nonmodel_organisms", "animals-anatomy", "dusty_plum",
        ("non-model-organism", "comparative-biology", "evo-devo"), ("NCBITaxon:10181", "NCBITaxon:37653"),
        [
            ("naked_mole_rat_lateral", "Naked Mole-Rat (Heterocephalus glaber) Silhouette"),
            ("naked_mole_rat_incisors", "Naked Mole-Rat Protruding Digging Incisors"),
            ("naked_mole_rat_longevity", "Naked Mole-Rat Extreme Longevity Model"),
            ("naked_mole_rat_hypoxia", "Naked Mole-Rat Subterranean Hypoxia-Tolerant Model"),
            ("naked_mole_rat_cancer_res", "Naked Mole-Rat Cancer-Resistance Research Model"),
            ("bat_patagium_wing_spread", "Echolocating Bat Outstretched Patagium Wings"),
            ("bat_elongated_metacarpals", "Chiropteran Elongated Metacarpal Wing Skeleton"),
            ("bat_echolocation_sonar", "Bat Ultrasonic Echolocation Wave Silhouette"),
            ("bat_immune_tolerance_model", "Bat Antiviral Immune-Tolerance Research Model"),
            ("bat_flight_evo_devo", "Bat Forelimb Wing Evo-Devo Comparative Silhouette"),
            ("octopus_mantle_8arms", "Cephalopod Octopus Mantle & Eight Suckered Arms"),
            ("octopus_horizontal_pupil", "Octopus Horizontal-Slit Camera Eye & Arms"),
            ("octopus_neural_cognition", "Octopus Distributed Arm-Ganglia Model"),
            ("octopus_rna_editing_model", "Cephalopod RNA-Editing Neurobiology Model"),
            ("octopus_camouflage_body", "Octopus bimaculoides Comparative Silhouette"),
            ("tardigrade_water_bear_4pair", "Tardigrade (Hypsibius) 8-Legged Water Bear"),
            ("tardigrade_anhydrobiosis", "Tardigrade Extremophile Desiccation-Tolerance Model"),
            ("tardigrade_lobopod_claws", "Tardigrade Cuticular Plates & Clawed Lobopods"),
            ("tardigrade_radiation_resist", "Tardigrade Radiation-Resistance Research Model"),
            ("tardigrade_buccal_stylet", "Tardigrade Pharyngeal Stylet & Body Plan"),
            ("killifish_nothobranchius", "Turquoise Killifish (Nothobranchius) Aging Model"),
            ("killifish_rapid_senescence", "African Turquoise Killifish Short-Lifespan Model"),
            ("killifish_diapause_vertebrate", "Killifish Vertebrate Diapause & Aging Silhouette"),
            ("killifish_iridescent_bars", "Killifish Lateral Scale Chevron Morphology"),
            ("killifish_organ_aging", "Killifish Translational Gerontology Model"),
        ],
    ),
    # 19. Non-Human Primate (Macaca / Marmoset) Brain & Experimental Silhouettes
    (
        "nhp_primate_neuro_model", "animals-anatomy", "slate_blue",
        ("non-human-primate", "macaque", "marmoset", "primate-neuroscience"), ("NCBITaxon:9544", "NCBITaxon:9483"),
        [
            ("macaque_brain_v1_visual", "Rhesus Macaque Gyrencephalic Brain V1 Focus"),
            ("macaque_brain_pfc_sulcus", "Macaque Prefrontal Cortex Principal Sulcus"),
            ("macaque_brain_m1_central", "Macaque Primary Motor Cortex Central Sulcus"),
            ("macaque_brain_it_temporal", "Macaque Inferotemporal Cortex STS Anatomy"),
            ("macaque_brain_fef_arcuate", "Macaque Frontal Eye Field Arcuate Sulcus"),
            ("marmoset_tufted_head", "Common Marmoset (Callithrix jacchus) Silhouette"),
            ("marmoset_lissencephalic_brain", "Marmoset Smooth Lissencephalic Brain Inset"),
            ("marmoset_transgenic_nhp", "Transgenic Common Marmoset Neurobiology Model"),
            ("marmoset_vocal_auditory", "Marmoset Auditory & Vocal Communication Model"),
            ("marmoset_frontal_blaze", "Common Marmoset Cranial & Brain Silhouette"),
            ("nhp_coronal_prefrontal", "NHP Coronal Prefrontal Hemisphere Atlas Slice"),
            ("nhp_coronal_striatum_bg", "NHP Coronal Caudate-Putamen Basal Ganglia Slice"),
            ("nhp_coronal_ventricle_cc", "NHP Coronal Corpus Callosum & Ventricle Atlas"),
            ("nhp_coronal_thalamus", "NHP Coronal Thalamic & Insular Cortex Slice"),
            ("nhp_coronal_gyral_white", "NHP Coronal Gyral Gray-White Matter Arborization"),
            ("primate_recording_chamber", "Primate Cranial Titanium Recording Chamber"),
            ("primate_multi_microdrive", "NHP Multi-Channel Cortical Microdrive Array"),
            ("primate_laminar_probe", "Primate Laminar Cortical Electrophysiology Well"),
            ("primate_chronic_utah_well", "Primate Chronic Intracortical Recording Chamber"),
            ("primate_deep_subcortical", "Primate Deep Subcortical Electrode Trajectory"),
            ("macaque_gaze_fixation_top", "Macaque Visual Gaze Fixation Upper Target"),
            ("macaque_saccade_mid_upper", "Macaque Oculomotor Saccade Task Cone"),
            ("macaque_foveal_center", "Macaque Binocular Foveal Fixation Paradigm"),
            ("macaque_saccade_mid_lower", "Macaque Visual Attention Receptive Field Cone"),
            ("macaque_peripheral_cue", "Macaque Peripheral Visual Stimulus Paradigm"),
        ],
    ),
    # 20. Translational Large-Animal Anatomy (Porcine, Ovine, Canine, Rabbit)
    (
        "large_animal_translational", "animals-anatomy", "terracotta",
        ("large-animal-model", "porcine", "ovine", "canine", "translational"), ("NCBITaxon:9823", "NCBITaxon:9940"),
        [
            ("porcine_coronary_heart", "Porcine (Sus scrofa) Coronary Heart Model"),
            ("porcine_hepatic_portal", "Porcine Translational Liver & Portal Model"),
            ("porcine_gastrointestinal", "Porcine Gastrointestinal Absorption Model"),
            ("porcine_renal_transplant", "Porcine Renal Allograft & Surgical Model"),
            ("porcine_xenotransplant", "Gene-Edited Porcine Translational Anatomy"),
            ("ovine_orthopedic_femur", "Ovine (Ovis aries) Orthopedic Femur Implant"),
            ("ovine_bone_healing_rod", "Ovine Long-Bone Fracture Fixation Model"),
            ("ovine_fetal_placental", "Ovine Fetal-Placental Perinatal Physiology Model"),
            ("ovine_cardiovascular_valve", "Ovine Translational Heart-Valve Testing Model"),
            ("ovine_reproductive_uterus", "Ovine Gestational Uterine Physiology Silhouette"),
            ("canine_cardiopulmonary", "Canine (Canis familiaris) Cardiopulmonary Model"),
            ("canine_dmd_neuromuscular", "Canine Translational Neuromuscular Model"),
            ("canine_pk_safety_pharm", "Canine Preclinical Safety Pharmacology Silhouette"),
            ("canine_cardiac_arrhythmia", "Canine Cardiac Electrophysiology Thorax Model"),
            ("canine_pulmonary_vascular", "Canine Pulmonary Hemodynamics Anatomy"),
            ("rabbit_marginal_ear_vein", "Rabbit (Oryctolagus) Marginal Ear Vein Access"),
            ("rabbit_auricular_artery", "Rabbit Central Auricular Artery Cannulation"),
            ("rabbit_antibody_immunize", "Rabbit Polyclonal Antibody Immunization Model"),
            ("rabbit_atherosclerosis", "Rabbit Cardiovascular & Lipid Research Silhouette"),
            ("rabbit_ocular_ophthalmic", "New Zealand White Rabbit Translational Posture"),
            ("allometric_mouse_scale", "Cross-Species Allometric Scaling: Mouse Focus"),
            ("allometric_rat_scale", "Cross-Species Allometric Scaling: Rat Focus"),
            ("allometric_rabbit_scale", "Cross-Species Allometric Scaling: Rabbit Focus"),
            ("allometric_porcine_scale", "Cross-Species Allometric Scaling: Porcine Focus"),
            ("allometric_human_dose", "Preclinical-to-Human Allometric Dose Scaling"),
        ],
    ),
    # 21. Human Whole-Body Anatomical Silhouettes
    (
        "human_body_silhouettes", "animals-anatomy", "slate_blue",
        ("human-anatomy", "whole-body-silhouette", "organ-systems"), ("NCBITaxon:9606", "UBERON:0000468"),
        [
            ("human_coronal_cns_focus", "Human Whole-Body Coronal Silhouette: Cranial Focus"),
            ("human_coronal_thoracic", "Human Coronal Silhouette: Cardiopulmonary Viscera"),
            ("human_coronal_hepatic", "Human Coronal Silhouette: Hepatobiliary Focus"),
            ("human_coronal_abdominal", "Human Coronal Silhouette: Gastrointestinal Tract"),
            ("human_coronal_pulmonary", "Human Coronal Whole-Body Visceral Landmarks"),
            ("human_sagittal_craniospinal", "Human Sagittal Profile: Craniospinal Axis"),
            ("human_sagittal_thorax", "Human Lateral Sagittal Thoracic Cavity View"),
            ("human_sagittal_visceral", "Human Lateral Sagittal Body Cavity Landmarks"),
            ("human_sagittal_posture", "Human Sagittal Anatomical Reference Silhouette"),
            ("human_sagittal_cns_viscera", "Human Sagittal Brain, Spine & Trunk Viscera"),
            ("human_circulatory_systemic", "Human Systemic Arterial-Venous Circulatory Tree"),
            ("human_circulatory_aorta", "Human Aortic & Vena Cava Vascular Silhouette"),
            ("human_circulatory_peripheral", "Human Peripheral Limb Vascular Silhouette"),
            ("human_circulatory_cardiac", "Human Cardiovascular Pulse & Vascular Map"),
            ("human_circulatory_hemodyn", "Human Whole-Body Hemodynamic Circulation Map"),
            ("human_lymphatic_cervical", "Human Lymphatic System: Cervical Node Chain"),
            ("human_lymphatic_axillary", "Human Lymphatic System: Axillary Lymph Nodes"),
            ("human_lymphatic_thoracic", "Human Lymphatic System: Thoracic Duct & Nodes"),
            ("human_lymphatic_inguinal", "Human Lymphatic System: Inguinal Lymph Nodes"),
            ("human_lymphatic_wholebody", "Human Whole-Body Lymphatic Vessel Network"),
            ("human_pns_cervical_cord", "Human Nervous System: Brain & Cervical Cord"),
            ("human_pns_brachial_left", "Human Peripheral Nervous System: Left Brachial Plexus"),
            ("human_pns_brachial_right", "Human Peripheral Nervous System: Right Brachial Plexus"),
            ("human_pns_sciatic_left", "Human Peripheral Nervous System: Left Sciatic Nerve"),
            ("human_pns_wholebody_nerves", "Human Central & Peripheral Nervous System Map"),
        ],
    ),
    # 22. Organoid-to-Host Transplantation & Kidney-Capsule Engraftment
    (
        "organoid_host_transplantation", "clinical-medical", "sage_teal",
        ("organoid-transplant", "kidney-capsule", "in-vivo-engraftment"), ("UBERON:0002113", "CL:0000000"),
        [
            ("kidney_capsule_organoid_graft", "Renal Subcapsular Organoid Transplantation"),
            ("kidney_capsule_islet_graft", "Kidney-Capsule Pancreatic Islet Organoid Graft"),
            ("kidney_capsule_neovascular", "Vascularized Kidney-Capsule Organoid Pocket"),
            ("kidney_capsule_renal_organoid", "Human Kidney Organoid Subcapsular Maturation"),
            ("kidney_capsule_endocrine_graft", "Subcapsular Endocrine Organoid Engraftment"),
            ("cortical_organoid_s1_graft", "Human Cortical Organoid Somatosensory Engraftment"),
            ("cortical_organoid_vascular", "Vascularized Cerebral Organoid Brain Implant"),
            ("cortical_organoid_circuit", "Engrafted Cortical Organoid Host Axon Integration"),
            ("cortical_organoid_rosettes", "Transplanted Neural-Rosette Organoid in Cortex"),
            ("cortical_organoid_visual", "Cerebral Organoid Host Cortex Functional Graft"),
            ("intestinal_organoid_mucosa", "Intestinal Organoid Orthotopic Mucosal Engraftment"),
            ("intestinal_organoid_crypt", "Colonic Organoid Denuded Crypt Repopulation"),
            ("intestinal_organoid_budding", "Budding Enteroid Host Epithelial Integration"),
            ("intestinal_organoid_colitis", "Organoid Regenerative Therapy in Colitis Niche"),
            ("intestinal_organoid_lumen", "Orthotopic Gut Organoid Lumen Restoration"),
            ("hepatic_organoid_portal_vein", "Hepatic Organoid Portal-Vein Sinusoidal Infusion"),
            ("islet_organoid_portal_liver", "Islet Organoid Intraportal Liver Engraftment"),
            ("cholangiocyte_organoid_bile", "Biliary Organoid Intrahepatic Ductal Engraftment"),
            ("liver_bud_vascular_graft", "Vascularized Liver-Bud Organoid Host Implant"),
            ("hepatocyte_spheroid_portal", "Portal-Vein Spheroid Liver Repopulation Assay"),
            ("subcut_hydrogel_organoid", "Subcutaneous Hydrogel Matrix Organoid Plug"),
            ("subcut_angiogenic_organoid", "Host Capillary Ingrowth into Organoid Hydrogel"),
            ("subcut_tumor_organoid_pdo", "Patient-Derived Tumor Organoid Subcutaneous Plug"),
            ("subcut_vascularized_construct", "Subcutaneous Engineered Tissue Organoid Plug"),
            ("subcut_ectopic_maturation", "Ectopic Subcutaneous Organoid Vascularization"),
        ],
    ),
    # 23. Comparative Vertebrate Circulatory Systems (2-, 3-, 4-Chamber Hearts)
    (
        "comparative_circulatory_hearts", "animals-anatomy", "terracotta",
        ("comparative-circulatory", "vertebrate-heart", "evolutionary-anatomy"), ("UBERON:0000948", "UBERON:0004535"),
        [
            ("heart_2chamber_teleost", "Fish 2-Chamber Single-Circuit Heart Diagram"),
            ("heart_2chamber_gill_bed", "Teleost Atrium-Ventricle to Gill Capillary Loop"),
            ("heart_2chamber_low_pressure", "Single-Circuit Vertebrate Circulatory Schematic"),
            ("heart_2chamber_sinus_venosus", "Fish 2-Chamber Heart Venous-Arterial Flow"),
            ("heart_2chamber_systemic_bed", "Piscine Gill-to-Systemic Single-Loop Circulation"),
            ("heart_3chamber_amphibian", "Amphibian 3-Chamber Double-Circuit Heart"),
            ("heart_3chamber_mixed_ventr", "Amphibian Two-Atria Single-Ventricle Mixing"),
            ("heart_3chamber_pulmocutaneous", "Frog Pulmocutaneous & Systemic Double Loop"),
            ("heart_3chamber_spiral_valve", "Amphibian 3-Chamber Ventricular Blood Mixing"),
            ("heart_3chamber_anuran_flow", "Anuran Double-Circuit Circulatory Schematic"),
            ("heart_reptile_partial_septum", "Reptilian 3-Chamber Heart Partial Septum"),
            ("heart_reptile_twin_aortae", "Reptilian Twin Left & Right Systemic Aortic Arches"),
            ("heart_reptile_shunt_flow", "Reptilian Intracardiac Right-Left Shunt Flow"),
            ("heart_reptile_squamate", "Squamate Partial Interventricular Muscular Ridge"),
            ("heart_reptile_diver_shunt", "Diving Reptile Pulmonary-Systemic Shunt Heart"),
            ("heart_4chamber_mammalian", "Mammalian 4-Chamber Complete Double-Circuit Heart"),
            ("heart_4chamber_complete_sept", "Avian & Mammalian Complete Septal Separation"),
            ("heart_4chamber_high_pressure", "High-Pressure Systemic vs Pulmonary 4-Chamber Heart"),
            ("heart_4chamber_av_valves", "4-Chamber Heart Deoxygenated Right / Oxygenated Left"),
            ("heart_4chamber_endotherm", "Endotherm 4-Chamber Oxygen-Segregated Heart"),
            ("heart_evo_progression_2ch", "Vertebrate Heart Evolution 2->3->4: Piscine Focus"),
            ("heart_evo_progression_3ch", "Vertebrate Heart Evolution 2->3->4: Amphibian Focus"),
            ("heart_evo_progression_4ch", "Vertebrate Heart Evolution 2->3->4: Mammalian Focus"),
            ("heart_evo_septation_strip", "Comparative Vertebrate Cardiac Septation Strip"),
            ("heart_evo_double_circuit", "Evolution of Double-Circuit Circulation Progression"),
        ],
    ),
    # 24. Comparative Vertebrate Respiratory & Digestive Systems
    (
        "comparative_respiratory_digestive", "animals-anatomy", "sage_teal",
        ("comparative-respiratory", "comparative-digestive", "vertebrate-physiology"), ("UBERON:0001004", "UBERON:0001007"),
        [
            ("gill_countercurrent_4fil", "Fish Countercurrent Gill Arch & Primary Filaments"),
            ("gill_countercurrent_5fil", "Teleost Gill Lamellae Countercurrent O2 Exchange"),
            ("gill_countercurrent_6fil", "High-Efficiency Piscine Countercurrent Gill"),
            ("gill_water_blood_oppose", "Opposing Water-to-Blood Gill Gas Exchange"),
            ("gill_arch_respiratory", "Comparative Aquatic Gill Arch Anatomy"),
            ("avian_air_sac_unidirectional", "Avian Unidirectional Parabronchial Lung & Air Sacs"),
            ("avian_posterior_air_sac", "Avian Posterior & Anterior Compliant Air Sacs"),
            ("avian_parabronchi_exchange", "Avian Cross-Current Parabronchial Gas Exchange"),
            ("avian_two_cycle_breath", "Avian Two-Cycle Continuous Airflow Respiratory Map"),
            ("avian_flight_respiration", "High-Altitude Avian Air-Sac Respiratory System"),
            ("mammal_bronchial_alveoli", "Mammalian Dichotomous Bronchial Tree & Alveoli"),
            ("mammal_tidal_lung_acini", "Mammalian Tidal Alveolar Sac Gas Exchange"),
            ("mammal_tracheal_rings", "Mammalian Cartilaginous Trachea & Bronchioles"),
            ("mammal_alveolar_surface", "Mammalian Branching Conductive-Respiratory Zone"),
            ("mammal_pulmonary_lobules", "Mammalian Terminal Alveolar Cluster Schematic"),
            ("ruminant_rumen_focus", "Ruminant 4-Chamber Stomach: Rumen Fermentation"),
            ("ruminant_reticulum_focus", "Ruminant 4-Chamber Stomach: Honeycomb Reticulum"),
            ("ruminant_omasum_focus", "Ruminant 4-Chamber Stomach: Lamellar Omasum"),
            ("ruminant_abomasum_focus", "Ruminant 4-Chamber Stomach: True Acidic Abomasum"),
            ("ruminant_foregut_ferment", "Foregut-Fermenting Ruminant Digestive System"),
            ("hindgut_enlarged_cecum", "Hindgut-Fermenter Enlarged Sacculated Cecum"),
            ("monogastric_vs_hindgut", "Monogastric Stomach & Coiled Small Intestine"),
            ("hindgut_haustra_ferment", "Herbivore Cecal Microbial Fermentation Pouch"),
            ("rodent_cecum_digestive", "Rodent Monogastric Stomach & Large Cecum Map"),
            ("comparative_gut_coiling", "Comparative Vertebrate Stomach-Intestine-Cecum"),
        ],
    ),
    # 25. Human & Mouse Sagittal Brain Atlas Slices
    (
        "sagittal_brain_atlas", "animals-anatomy", "slate_blue",
        ("brain-atlas", "sagittal-slice", "neuroanatomy"), ("UBERON:0000955", "MBA:997"),
        [
            ("mouse_sagittal_olfactory", "Mouse Mid-Sagittal Brain Atlas: Olfactory Bulb"),
            ("mouse_sagittal_hippocampus", "Mouse Mid-Sagittal Brain Atlas: Hippocampus"),
            ("mouse_sagittal_neocortex", "Mouse Mid-Sagittal Brain Atlas: Neocortex"),
            ("mouse_sagittal_cerebellum", "Mouse Mid-Sagittal Brain Atlas: Foliated Cerebellum"),
            ("mouse_sagittal_thalamus", "Mouse Mid-Sagittal Brain Atlas: Thalamus & Brainstem"),
            ("human_sagittal_pfc_cortex", "Human Mid-Sagittal Brain Atlas: Prefrontal Cortex"),
            ("human_sagittal_callosum", "Human Mid-Sagittal Brain Atlas: Corpus Callosum"),
            ("human_sagittal_thalamus", "Human Mid-Sagittal Brain Atlas: Thalamus"),
            ("human_sagittal_arbor_vitae", "Human Mid-Sagittal Brain Atlas: Arbor Vitae Cerebellum"),
            ("human_sagittal_pons_stem", "Human Mid-Sagittal Brain Atlas: Pons & Brainstem"),
            ("mouse_parasagittal_striatum", "Mouse Parasagittal Atlas: Dorsal Striatum"),
            ("mouse_parasagittal_amygdala", "Mouse Parasagittal Atlas: Amygdala & Hippocampus"),
            ("mouse_parasagittal_snc", "Mouse Parasagittal Atlas: Substantia Nigra"),
            ("mouse_parasagittal_caudoput", "Mouse Parasagittal Atlas: Caudoputamen & Cortex"),
            ("mouse_parasagittal_lateral", "Mouse Lateral Parasagittal Brain Slice"),
            ("sagittal_nigrostriatal_da", "Sagittal Brain Nigrostriatal Dopaminergic Tract"),
            ("sagittal_mesocortical_da", "Sagittal Brain Mesocortical VTA-to-PFC Pathway"),
            ("sagittal_hippocampal_proj", "Sagittal Brain Subcortical-Hippocampal Projection"),
            ("sagittal_mesolimbic_nac", "Sagittal Brain Mesolimbic Reward Pathway"),
            ("sagittal_thalamocortical", "Sagittal Brain Thalamocortical Projection Map"),
            ("sagittal_stereotaxic_ap_1", "Sagittal Mouse Brain Stereotaxic Grid AP -3.0"),
            ("sagittal_stereotaxic_ap_2", "Sagittal Mouse Brain Stereotaxic Grid AP -1.8"),
            ("sagittal_stereotaxic_ap_3", "Sagittal Mouse Brain Stereotaxic Grid AP 0.0"),
            ("sagittal_stereotaxic_ap_4", "Sagittal Mouse Brain Stereotaxic Grid AP +1.0"),
            ("sagittal_stereotaxic_ap_5", "Sagittal Mouse Brain Stereotaxic Grid AP +2.0"),
        ],
    ),
    # 26. Coronal Mouse Brain Bregma Stereotaxic Atlas Sections
    (
        "coronal_mouse_brain_bregma", "animals-anatomy", "dusty_plum",
        ("coronal-brain-atlas", "bregma-coordinates", "stereotaxic-mouse"), ("UBERON:0000955", "MBA:997"),
        [
            ("coronal_bregma_p1_9_atlas", "Mouse Coronal Atlas Bregma +1.9 mm (mPFC)"),
            ("coronal_bregma_p1_9_pl", "Coronal Bregma +1.9 mm Prelimbic Target Track"),
            ("coronal_bregma_p1_9_il", "Coronal Bregma +1.9 mm Infralimbic Probe Track"),
            ("coronal_bregma_p1_9_ofc", "Coronal Bregma +1.9 mm Orbitofrontal Target"),
            ("coronal_bregma_p1_9_acc", "Coronal Bregma +1.9 mm Anterior Cingulate Target"),
            ("coronal_bregma_p0_9_atlas", "Mouse Coronal Atlas Bregma +0.9 mm (Striatum/NAc)"),
            ("coronal_bregma_p0_9_dls", "Coronal Bregma +0.9 mm Dorsolateral Striatum Track"),
            ("coronal_bregma_p0_9_dms", "Coronal Bregma +0.9 mm Dorsomedial Striatum Track"),
            ("coronal_bregma_p0_9_nac", "Coronal Bregma +0.9 mm Nucleus Accumbens Target"),
            ("coronal_bregma_p0_9_m1", "Coronal Bregma +0.9 mm Motor Cortex Cannula"),
            ("coronal_bregma_m1_8_atlas", "Mouse Coronal Atlas Bregma -1.8 mm (Hippocampus)"),
            ("coronal_bregma_m1_8_ca1", "Coronal Bregma -1.8 mm Dorsal CA1 Stereotaxic Track"),
            ("coronal_bregma_m1_8_dg", "Coronal Bregma -1.8 mm Dentate Gyrus Target"),
            ("coronal_bregma_m1_8_bla", "Coronal Bregma -1.8 mm Basolateral Amygdala Track"),
            ("coronal_bregma_m1_8_thal", "Coronal Bregma -1.8 mm Thalamic Relay Target"),
            ("coronal_bregma_m3_2_atlas", "Mouse Coronal Atlas Bregma -3.2 mm (Midbrain/VTA)"),
            ("coronal_bregma_m3_2_vta", "Coronal Bregma -3.2 mm VTA Dopamine Probe Track"),
            ("coronal_bregma_m3_2_snc", "Coronal Bregma -3.2 mm Substantia Nigra Target"),
            ("coronal_bregma_m3_2_pag", "Coronal Bregma -3.2 mm Periaqueductal Gray Track"),
            ("coronal_bregma_m3_2_sc", "Coronal Bregma -3.2 mm Superior Colliculus Target"),
            ("coronal_bregma_m6_0_atlas", "Mouse Coronal Atlas Bregma -6.0 mm (Cerebellum)"),
            ("coronal_bregma_m6_0_vermis", "Coronal Bregma -6.0 mm Cerebellar Vermis Track"),
            ("coronal_bregma_m6_0_dcn", "Coronal Bregma -6.0 mm Deep Cerebellar Nuclei"),
            ("coronal_bregma_m6_0_4v", "Coronal Bregma -6.0 mm Fourth Ventricle Section"),
            ("coronal_bregma_m6_0_pons", "Coronal Bregma -6.0 mm Pontine Nuclei Track"),
        ],
    ),
    # 27. Spinal Cord Transverse Butterfly-Horn Rexed Laminae
    (
        "spinal_cord_rexed_laminae", "animals-anatomy", "slate_blue",
        ("spinal-cord", "rexed-laminae", "butterfly-horn", "neuroanatomy"), ("UBERON:0002240", "UBERON:0016578"),
        [
            ("spinal_thoracic_butterfly", "Spinal Cord Transverse Butterfly Gray Horn"),
            ("spinal_lumbar_motor_pools", "Lumbar Spinal Cord Ventral Motor Neuron Pools"),
            ("spinal_cervical_enlargement", "Cervical Spinal Cord Transverse Cross-Section"),
            ("spinal_sacral_central_canal", "Spinal Cord Ependymal Central Canal & Horns"),
            ("spinal_dorsal_ventral_gray", "Spinal Cord Dorsal Sensory & Ventral Motor Horns"),
            ("rexed_lamina_i_marginal", "Spinal Cord Rexed Lamina I Marginal Zone"),
            ("rexed_lamina_ii_substantia", "Spinal Cord Rexed Lamina II Substantia Gelatinosa"),
            ("rexed_lamina_iii_iv_proper", "Spinal Cord Rexed Laminae III-IV Nucleus Proprius"),
            ("rexed_lamina_v_neck", "Spinal Cord Rexed Lamina V Dorsal Horn Neck"),
            ("rexed_lamina_vi_ix_map", "Spinal Cord Rexed Laminae I-X Complete Atlas"),
            ("spinal_tracts_dcml_cst", "Spinal Cord Dorsal Column & Corticospinal Tracts"),
            ("spinal_tracts_spinothalamic", "Spinal Cord Anterolateral Spinothalamic Tracts"),
            ("spinal_tracts_lateral_cst", "Spinal Cord Lateral Corticospinal Motor Tract"),
            ("spinal_tracts_ascending_map", "Spinal Cord Ascending Sensory White Funiculi"),
            ("spinal_tracts_descending_map", "Spinal Cord Descending Motor White Funiculi"),
            ("spinal_drg_sensory_root", "Spinal Cord Dorsal Root Ganglion Afferent Arc"),
            ("spinal_ventral_motor_root", "Spinal Cord Ventral Motor Efferent Rootlets"),
            ("spinal_reflex_arc_roots", "Spinal Cord Mixed Nerve & DRG Transverse View"),
            ("spinal_nociceptor_drg", "DRG Nociceptor Entry into Dorsal Horn"),
            ("spinal_alpha_motor_exit", "Alpha Motor Neuron Ventral Root Exit"),
            ("spinal_hemisection_right", "Spinal Cord Unilateral Right Hemisection Injury"),
            ("spinal_contusion_dorsal", "Spinal Cord Dorsal Column Contusion Cavity"),
            ("spinal_glial_scar_rim", "Spinal Cord Injury Reactive Astroglial Scar"),
            ("spinal_hemisection_left", "Spinal Cord Left Lateral Hemisection Model"),
            ("spinal_chronic_lesion_cyst", "Chronic Spinal Cord Post-Traumatic Cystic Lesion"),
        ],
    ),
    # 28. Multi-Organ Tissue Microarray (TMA) Paraffin Block & Microtome Ribbon
    (
        "tma_paraffin_microtome", "labware-assays", "dusty_plum",
        ("tissue-microarray", "ffpe-paraffin", "microtome", "histopathology"), ("OBI:0001977", "EFO:0002773"),
        [
            ("tma_block_4x4_multiorgan", "Multi-Organ 4x4 Tissue Microarray Paraffin Block"),
            ("tma_block_5x4_cohort", "High-Density 5x4 Tumor TMA Paraffin Block"),
            ("tma_block_fiducial_core", "TMA Paraffin Cassette with Orientation Core"),
            ("tma_block_normal_tumor", "Paired Tumor-Normal TMA Paraffin Block"),
            ("tma_block_ffpe_archive", "FFPE Biobank Multi-Core TMA Block"),
            ("microtome_ribbon_3sec", "Rotary Microtome Paraffin Section Ribbon (3x)"),
            ("microtome_ribbon_4sec", "Continuous Serial Paraffin Ribbon Cutting (4x)"),
            ("microtome_blade_wedge", "Steel Microtome Knife Slicing FFPE Block"),
            ("microtome_5um_histology", "5-Micron Histopathology Ribbon Sectioning"),
            ("microtome_serial_depth", "Serial-Section Paraffin Ribbon Generation"),
            ("waterbath_ribbon_float", "Floating Paraffin Ribbon on Warm Water Bath"),
            ("waterbath_slide_pickup", "Charged Glass Slide Water-Bath Section Pickup"),
            ("waterbath_wrinkle_flatten", "Histology Water Bath Section Flattening"),
            ("waterbath_angled_mount", "Angled Slide Mounting of Serial FFPE Ribbon"),
            ("waterbath_tma_transfer", "TMA Ribbon Floating & Glass Slide Transfer"),
            ("tma_punch_trephine_1mm", "Hollow Biopsy Trephine Extracting 1mm TMA Core"),
            ("tma_punch_donor_to_recip", "Donor-to-Recipient TMA Core Array Transfer"),
            ("tma_punch_0_6mm_needle", "Fine 0.6mm TMA Core Punch Arraying Stylus"),
            ("tma_punch_2mm_macrocore", "Large 2mm Multi-Region TMA Punch Trephine"),
            ("tma_punch_automated_array", "Recipient Block TMA Core Arraying Workflow"),
            ("tma_slide_he_stained", "H&E Stained Multi-Organ TMA Microscope Slide"),
            ("tma_slide_ihc_cohort", "IHC Stained Tissue Microarray Cohort Slide"),
            ("tma_slide_multiplex_if", "Multiplex Immunofluorescence TMA Glass Slide"),
            ("tma_slide_spatial_array", "Spatial Profiling Multi-Core TMA Slide"),
            ("tma_slide_digital_scan", "Whole-Slide Digital Pathology TMA Glass Slide"),
        ],
    ),
    # 29. Cryostat OCT Embedding & Fresh-Frozen Sectioning
    (
        "cryostat_oct_fresh_frozen", "labware-assays", "slate_blue",
        ("cryostat", "oct-embedding", "fresh-frozen", "cryosection"), ("OBI:0000968", "EFO:0002773"),
        [
            ("oct_cryomold_metal_chuck", "OCT-Embedded Fresh-Frozen Tissue on Metal Chuck"),
            ("oct_cryomold_brain_block", "OCT Frozen Mouse Brain Cryomold Block"),
            ("oct_cryomold_frost_minus20", "Cryostat -20C Frozen OCT Embedding Cube"),
            ("oct_cryomold_oriented_core", "Oriented Fresh-Frozen Specimen in OCT Block"),
            ("oct_cryomold_spatial_block", "Spatial Transcriptomics OCT Cryomold Block"),
            ("cryostat_antiroll_chamber", "Cryostat Chamber Steel Blade & Anti-Roll Plate"),
            ("cryostat_chuck_advance", "Cryostat Specimen Chuck Vertical Cutting Stroke"),
            ("cryostat_10um_flat_section", "Anti-Roll Guided Flat 10um Cryosection"),
            ("cryostat_chilled_stage", "Chilled Cryostat Cabinet Sectioning Schematic"),
            ("cryostat_uncurled_ribbon", "Uncurled Fresh-Frozen Section on Cryostat Stage"),
            ("isopentane_ln2_dewar_bath", "LN2-Cooled Isopentane Snap-Freezing Bath"),
            ("isopentane_forceps_dip", "Forceps Immersion Snap-Freezing in Isopentane"),
            ("isopentane_artifact_free", "Ice-Crystal-Free Rapid OCT Snap-Freezing"),
            ("isopentane_cryo_vapor", "Liquid Nitrogen Dewar Cryogenic Freezing Setup"),
            ("isopentane_fresh_biopsy", "Fresh-Frozen Clinical Biopsy Isopentane Bath"),
            ("fresh_slide_pap_barrier", "Fresh-Frozen Cryosection with Hydrophobic PAP Ring"),
            ("fresh_slide_if_antibody", "PAP-Pen Confined Antibody Staining Cryosection"),
            ("fresh_slide_rna_fish", "RNA-FISH Mounted Fresh-Frozen Glass Slide"),
            ("fresh_slide_charged_mount", "Positively Charged Slide Thaw-Mounted Cryosection"),
            ("fresh_slide_enzyme_assay", "In-Situ Enzymatic Activity Fresh-Frozen Slide"),
            ("cryosection_serial_stack_3", "3-Layer Serial Cryosection Z-Stack Assembly"),
            ("cryosection_serial_stack_4", "4-Layer Serial Fresh-Frozen Section Stack"),
            ("cryosection_serial_stack_5", "5-Layer 3D Reconstruction Cryosection Stack"),
            ("cryosection_multi_omic_adj", "Adjacent Serial Cryosections for Multi-Omics"),
            ("cryosection_atlas_series", "Serial Coronal Brain Cryosection Stack"),
        ],
    ),
    # 30. Whole-Mount Tissue Clearing & Light-Sheet Transparency Chamber
    (
        "tissue_clearing_lightsheet", "labware-assays", "sage_teal",
        ("tissue-clearing", "light-sheet", "whole-mount", "refractive-index"), ("OBI:0002112", "EFO:0008498"),
        [
            ("clearing_opaque_to_clear", "Opaque vs Optically Cleared Brain Over Grid"),
            ("clearing_ri_matching_grid", "Refractive Index Matching Transparency Check"),
            ("clearing_solvent_delipid", "Organic Solvent Whole-Brain Delipidation"),
            ("clearing_aqueous_hyperhydr", "Aqueous Hyperhydration Tissue Transparency"),
            ("clearing_whole_organ_grid", "Whole-Organ Optical Clearing Alignment Proof"),
            ("lightsheet_orthogonal_cuvette", "Orthogonal Light-Sheet Immersion Cuvette"),
            ("lightsheet_cylindrical_lens", "Cylindrical-Lens Light-Sheet Optical Sectioning"),
            ("lightsheet_z_plane_low", "Light-Sheet Fluorescence Imaging Ventral Plane"),
            ("lightsheet_z_plane_high", "Light-Sheet Fluorescence Imaging Dorsal Plane"),
            ("lightsheet_ri_immersion", "Refractive-Index Matched Light-Sheet Chamber"),
            ("lightsheet_dual_sided_center", "Dual-Sided Bilateral Light-Sheet Excitation"),
            ("lightsheet_shadow_free_left", "Bilateral Light-Sheet Waist Left Offset"),
            ("lightsheet_shadow_free_right", "Bilateral Light-Sheet Waist Right Offset"),
            ("lightsheet_large_organoid", "Dual-Beam Light-Sheet Cleared Organoid Chamber"),
            ("lightsheet_whole_embryo", "Bilateral Light-Sheet Whole-Embryo Imaging"),
            ("clearing_electrophoretic_box", "Electrophoretic Hydrogel Tissue-Clearing Chamber"),
            ("clearing_sds_micelle_flux", "SDS Lipid Micelle Electrophoretic Extraction"),
            ("clearing_pt_electrode_bath", "Platinum-Electrode Active Clearing Tank"),
            ("clearing_hydrogel_mesh", "Hydrogel-Crosslinked Active Delipidation Cell"),
            ("clearing_rapid_brain_bath", "Active Electric-Field Brain Clearing Chamber"),
            ("cleared_3d_vascular_zstack", "Cleared Whole-Organ 3D Vascular Z-Stack"),
            ("cleared_3d_axonal_tract", "Cleared Whole-Brain 3D Axonal Z-Stack Planes"),
            ("cleared_3d_immunolabel", "Whole-Mount Immunolabeled 3D Optical Stack"),
            ("cleared_3d_tumor_microenv", "Cleared 3D Tumor Microenvironment Z-Stack"),
            ("cleared_3d_lymphatic_map", "Cleared 3D Organ Lymphatic Optical Z-Stack"),
        ],
    ),
    # 31. Generic Whole-Body Bioluminescence / Fluorescence Optical Imaging (Zero Trademarks!)
    (
        "optical_bioluminescence_imaging", "labware-assays", "muted_ochre",
        ("bioluminescence-imaging", "optical-imaging", "in-vivo-radiance", "fluorescence"), ("OBI:0000185", "EFO:0004340"),
        [
            ("biolum_thoracic_hotspot", "Whole-Body Bioluminescence Thoracic Radiance Map"),
            ("biolum_abdominal_hotspot", "Whole-Body Bioluminescence Abdominal Radiance Map"),
            ("biolum_left_flank_tumor", "Whole-Body Bioluminescence Left Flank Contour"),
            ("biolum_hepatic_signal", "Whole-Body Bioluminescence Hepatic Flux Contour"),
            ("biolum_cranial_luciferase", "Whole-Body Bioluminescence Cranial Luciferase Map"),
            ("optical_cabinet_cooled_ccd", "Light-Tight Optical Imaging Cabinet & Cooled CCD"),
            ("optical_cabinet_heated_stage", "Anesthetized Mouse Optical Imaging Stage Cutaway"),
            ("optical_cabinet_filter_wheel", "Spectral Filter-Wheel Optical Imaging Chamber"),
            ("optical_cabinet_fov_cone", "Wide-Field Preclinical Optical Imaging Cone"),
            ("optical_cabinet_photon_flux", "Dark-Box In-Vivo Photon-Flux Acquisition System"),
            ("nir_fluor_excitation_emit", "Near-Infrared Whole-Body Fluorescence Imaging"),
            ("nir_fluor_stokes_shift", "Dual-Channel Excitation-Emission Optical Path"),
            ("nir_fluor_icg_perfusion", "Near-Infrared Dye Vascular Perfusion Imaging"),
            ("nir_fluor_probe_targeting", "Targeted Fluorescent Probe In-Vivo Readout"),
            ("nir_fluor_deep_tissue", "Deep-Tissue Far-Red Optical Fluorescence Setup"),
            ("longitudinal_tumor_grow_1", "Longitudinal Bioluminescence Tumor Growth (d7-d21)"),
            ("longitudinal_tumor_grow_2", "Serial In-Vivo Luciferase Burden Progression"),
            ("longitudinal_metastasis_3pt", "Three-Timepoint Metastatic Radiance Expansion"),
            ("longitudinal_therapy_regress", "Longitudinal Bioluminescence Therapy Regression"),
            ("longitudinal_complete_resp", "Preclinical Tumor Clearance Optical Time-Course"),
            ("ex_vivo_organ_dish_spleen", "Ex-Vivo Multi-Organ Bioluminescence Dish: Organ 1"),
            ("ex_vivo_organ_dish_liver", "Ex-Vivo Multi-Organ Bioluminescence Dish: Organ 2"),
            ("ex_vivo_organ_dish_lung", "Ex-Vivo Multi-Organ Bioluminescence Dish: Organ 3"),
            ("ex_vivo_organ_dish_kidney", "Ex-Vivo Multi-Organ Bioluminescence Dish: Organ 4"),
            ("ex_vivo_organ_dish_tumor", "Ex-Vivo Excised Organ Biodistribution Assay"),
        ],
    ),
    # 32. Micro-CT / Micro-PET / Small-Animal MRI Bore Gantry
    (
        "small_animal_ct_pet_mri", "labware-assays", "lab_graphite",
        ("micro-ct", "micro-pet", "small-animal-mri", "preclinical-imaging"), ("OBI:0002985", "EFO:0004340"),
        [
            ("mri_bore_cradle_loading", "Small-Animal MRI Superconducting Bore & Cradle"),
            ("mri_bore_rf_surface_coil", "Preclinical MRI Bore with Cranial RF Coil"),
            ("mri_bore_7t_gantry", "High-Field Preclinical MRI Sliding Bed Gantry"),
            ("mri_bore_cardiac_gated", "Small-Animal Cardiac-Gated MRI Bore System"),
            ("mri_bore_diffusion_dti", "Preclinical Diffusion Tensor MRI Bore Assembly"),
            ("microct_gantry_0deg", "Micro-CT Rotating X-Ray Tube & Flat-Panel Gantry"),
            ("microct_gantry_cone_beam", "Small-Animal Cone-Beam Micro-CT Scanner"),
            ("microct_gantry_rot_45", "Micro-CT Angled Tomographic Projection Sweep"),
            ("microct_gantry_angiography", "Contrast-Enhanced Micro-CT Vascular Scanner"),
            ("microct_gantry_lung_gated", "Respiratory-Gated Micro-CT Preclinical Gantry"),
            ("micropet_ring_lor_0", "Micro-PET Scintillator Ring 511 keV Coincidence"),
            ("micropet_ring_lor_30", "Micro-PET Back-to-Back Gamma Annihilation Ray"),
            ("micropet_ring_lor_60", "Micro-PET Line-of-Response Tomographic Ring"),
            ("micropet_ring_fdg_trace", "Small-Animal FDG-PET Annihilation Detector Ring"),
            ("micropet_ring_neuroreceptor", "Preclinical Neuroreceptor PET Ring Scanner"),
            ("pet_ct_fused_coronal_1", "Fused Micro-PET/CT Whole-Body Coronal Tomogram"),
            ("pet_ct_fused_fdg_heart", "PET/CT Fused Metabolic Brain & Heart Uptake"),
            ("pet_ct_fused_flank_tumor", "PET/CT Fused Flank Tumor Hypermetabolism Slice"),
            ("pet_ct_fused_biodist", "PET/CT Preclinical Radiotracer Biodistribution"),
            ("pet_ct_fused_skeleton", "Coregistered Skeletal CT & Metabolic PET Slice"),
            ("microct_trabecular_healthy", "Micro-CT Dense Healthy Trabecular Bone Section"),
            ("microct_trabecular_mild", "Micro-CT Cortical & Trabecular Bone Porosity"),
            ("microct_trabecular_osteo", "Micro-CT Osteoporotic Trabecular Thinning Slice"),
            ("microct_femur_midshaft", "Micro-CT Femur Cortical Thickness Cross-Section"),
            ("microct_bone_morphometry", "Micro-CT 3D Bone Volume Fraction Morphometry"),
        ],
    ),
    # 33. Developmental Hox Collinearity & Body-Axis Segmentation Map
    (
        "hox_collinearity_body_axis", "dna-rna-crispr", "slate_blue",
        ("hox-genes", "collinearity", "body-axis", "evo-devo"), ("GO:0009952", "SO:0000704"),
        [
            ("hox_3p_5p_spatial_map", "Hox 3'-to-5' Spatial Collinearity Body-Axis Map"),
            ("hox_nested_domains_ap", "Nested Anterior-Posterior Hox Expression Domains"),
            ("hox_posterior_prevalence", "Hox Posterior Prevalence Axial Patterning Map"),
            ("hox_cluster_to_somites", "Linear Hox Locus Alignment to Axial Domains"),
            ("hox_bilaterian_axis", "Conserved Bilaterian Hox Body-Axis Collinearity"),
            ("hox_drosophila_antc_bxc", "Drosophila ANT-C & BX-C Parasegment Map"),
            ("hox_drosophila_lab_abd", "Drosophila Labial-to-Abd-B Segment Identity"),
            ("hox_drosophila_thorax_t1_t3", "Drosophila Thoracic T1-T3 Hox Patterning"),
            ("hox_drosophila_split_cluster", "Split Drosophila Homeotic Gene Complex Map"),
            ("hox_drosophila_germband", "Drosophila Segmented Embryo Hox Collinearity"),
            ("hox_mammal_4clusters_abcd", "Mammalian HoxA/B/C/D Four-Cluster Spine Map"),
            ("hox_vertebral_cervical_sacral", "Vertebral Column Hox Paralog Identity Code"),
            ("hox_paralog_gene_loss", "Vertebrate 2R Whole-Genome Duplication Hox Map"),
            ("hox_thoracic_rib_code", "Thoracic-Lumbar Vertebral Hox Combinatorial Code"),
            ("hox_tetrapod_axial_formula", "Tetrapod Regionalized Spine Hox Paralog Grid"),
            ("hox_temporal_early_3p", "Temporal Hox Collinearity: Early 3' TAD Opening"),
            ("hox_temporal_mid_wave", "Temporal Hox Collinearity: Progressive Chromatin Wave"),
            ("hox_temporal_polycomb", "Polycomb-to-Trithorax Hox TAD Transition"),
            ("hox_temporal_late_5p", "Temporal Hox Collinearity: Late 5' Posterior Activation"),
            ("hox_temporal_chromatin_clock", "Progressive 3'-to-5' Hox Chromatin Activation"),
            ("hox_homeotic_anterior_shift", "Homeotic Anterior-Boundary Expansion Shift"),
            ("hox_homeotic_posterior_shift", "Homeotic Posterior-Boundary Transformation"),
            ("hox_homeotic_lof_phenotype", "Hox Loss-of-Function Anterior Transformation"),
            ("hox_homeotic_gof_phenotype", "Hox Gain-of-Function Posterior Transformation"),
            ("hox_boundary_perturbation", "Axial Segment Boundary Homeotic Perturbation"),
        ],
    ),
    # 34. Neural Crest Delamination & Migration Streams
    (
        "neural_crest_migration", "animals-anatomy", "terracotta",
        ("neural-crest", "emt-migration", "embryology"), ("UBERON:0002342", "GO:0001755"),
        [
            ("nc_dorsal_tube_emt", "Neural Crest Dorsal Neural Tube EMT Delamination"),
            ("nc_dorsolateral_melanoblast", "Neural Crest Dorsolateral Melanoblast Migration"),
            ("nc_ventromedial_ganglia", "Neural Crest Ventromedial Sympathoadrenal Stream"),
            ("nc_transverse_somite_paths", "Transverse Neural Tube Bilateral Crest Streams"),
            ("nc_notochord_delamination", "Neural Crest EMT Flanking Neural Tube & Notochord"),
            ("nc_cranial_trigeminal_r1r2", "Cranial Neural Crest Trigeminal r1-r2 Stream"),
            ("nc_cranial_hyoid_r4", "Cranial Neural Crest Hyoid r4 Migration Stream"),
            ("nc_cranial_branchial_r6", "Cranial Neural Crest Branchial r6 Stream"),
            ("nc_rhombomere_segregation", "Hindbrain Rhombomere r3/r5 Crest-Free Boundaries"),
            ("nc_craniofacial_arches", "Cranial Neural Crest Streams into Pharyngeal Arches"),
            ("nc_trunk_rostral_somite_3", "Trunk Neural Crest Rostral Somite-Half Migration"),
            ("nc_trunk_ephrin_repulsion", "Ephrin-Repelled Caudal Somite Crest Exclusion"),
            ("nc_trunk_segmental_drg", "Segmental Trunk Neural Crest Forming DRG Chains"),
            ("nc_trunk_4somite_streams", "Periodic Rostral-Half Trunk Neural Crest Streams"),
            ("nc_trunk_permissive_corridor", "Permissive Rostral vs Repulsive Caudal Somite"),
            ("nc_enteric_vagal_onset", "Enteric Vagal Neural Crest Foregut Entry"),
            ("nc_enteric_midgut_wave", "Enteric Neural Crest Midgut Colonization Wave"),
            ("nc_enteric_hindgut_advance", "Enteric Neuroblast Chain Advancing to Hindgut"),
            ("nc_enteric_aganglionosis", "Incomplete Enteric Crest Colonization Phenotype"),
            ("nc_enteric_plexus_complete", "Complete Enteric Nervous System Gut Colonization"),
            ("nc_lineage_melanocyte", "Multipotent Neural Crest Tree: Melanocyte Fate"),
            ("nc_lineage_schwann_glia", "Multipotent Neural Crest Tree: Schwann Cell Fate"),
            ("nc_lineage_sensory_drg", "Multipotent Neural Crest Tree: DRG Neuron Fate"),
            ("nc_lineage_cranio_cartilage", "Multipotent Neural Crest Tree: Chondrocyte Fate"),
            ("nc_lineage_multipotent_stem", "Multipotent Neural Crest Stem Cell Lineage Map"),
        ],
    ),
    # 35. Pharyngeal Arch Comparative Vertebrate Evolution
    (
        "pharyngeal_arch_evolution", "animals-anatomy", "muted_ochre",
        ("pharyngeal-arches", "evo-devo", "vertebrate-evolution"), ("UBERON:0002539", "UBERON:0004363"),
        [
            ("pharyngula_arch1_mandibular", "Pharyngula Embryo: Mandibular Arch 1 Focus"),
            ("pharyngula_arch2_hyoid", "Pharyngula Embryo: Hyoid Arch 2 Focus"),
            ("pharyngula_arch3_glossophar", "Pharyngula Embryo: Pharyngeal Arch 3 Focus"),
            ("pharyngula_arch4_laryngeal", "Pharyngula Embryo: Pharyngeal Arch 4 Focus"),
            ("pharyngula_conserved_stage", "Vertebrate Conserved Pharyngula Stage Arches 1-4"),
            ("arch_homology_jaw_origin", "Fish Gill Arch to Tetrapod Jaw Evolutionary Map"),
            ("arch_homology_ear_ossicles", "Pharyngeal Arch to Mammalian Middle-Ear Ossicles"),
            ("arch_homology_hyoid_larynx", "Branchial Arch to Hyoid & Laryngeal Cartilage"),
            ("arch_homology_branchial_4", "Comparative Fish vs Tetrapod Pharyngeal Arches"),
            ("arch_homology_gnathostome", "Gnathostome Jaw & Hyoid Arch Homology Diagram"),
            ("arch_core_aortic_artery", "Pharyngeal Arch Cross-Section: Aortic Arch Artery"),
            ("arch_core_cartilage_bar", "Pharyngeal Arch Cross-Section: Cartilage Rod"),
            ("arch_core_cranial_nerve", "Pharyngeal Arch Cross-Section: Cranial Nerve"),
            ("arch_core_cleft_pouch", "Pharyngeal Arch Ectoderm Cleft & Endoderm Pouch"),
            ("arch_core_crest_mesenchyme", "Pharyngeal Arch Neural Crest & Mesoderm Core"),
            ("pouch_1_middle_ear_tube", "Pharyngeal Pouch 1 Derivative: Auditory Tube"),
            ("pouch_2_palatine_tonsil", "Pharyngeal Pouch 2 Derivative: Palatine Tonsil"),
            ("pouch_3_thymus_parathyroid", "Pharyngeal Pouch 3 Derivative: Thymus & Parathyroid"),
            ("pouch_4_ultimobranchial", "Pharyngeal Pouch 4 Derivative: Parathyroid & C-Cells"),
            ("pouch_endodermal_organs", "Pharyngeal Endodermal Pouches 1-4 Organ Map"),
            ("aortic_arch_remodel_mammal", "Mammalian Asymmetric Aortic Arch Remodeling"),
            ("aortic_arch_carotid_iii", "Aortic Arch III Remodeling into Carotid Arteries"),
            ("aortic_arch_systemic_iv", "Left Aortic Arch IV Forming Systemic Aortic Arch"),
            ("aortic_arch_pulmonary_vi", "Aortic Arch VI Forming Pulmonary & Ductus Arteriosus"),
            ("aortic_arch_symmetric_base", "Embryonic Paired Aortic Arch Remodeling Ladder"),
        ],
    ),
    # 36. Limb-Bud Apical Ectodermal Ridge (AER) & ZPA Shh Gradient
    (
        "limb_bud_aer_zpa_shh", "signaling-arrows", "terracotta",
        ("limb-bud", "aer-fgf", "zpa-shh", "morphogen-gradient"), ("UBERON:0004347", "GO:0035108"),
        [
            ("limb_bud_aer_zpa_classic", "Vertebrate Limb Bud AER (FGF) & ZPA (Shh) Gradient"),
            ("limb_bud_shh_diffusion", "Posterior ZPA Sonic Hedgehog Morphogen Diffusion"),
            ("limb_bud_fgf8_feedback", "AER-ZPA Positive Feedback Loop (FGF8-Gremlin-Shh)"),
            ("limb_bud_outgrowth_paddle", "Outgrowing Limb Bud Paddle Polarizing Gradient"),
            ("limb_bud_anterior_posterior", "Limb Bud Anterior-Posterior Shh Concentration Arcs"),
            ("limb_3axis_pd_ap_dv", "Limb Bud Orthogonal 3-Axis Patterning Coordinates"),
            ("limb_3axis_fgf_ra_oppose", "Limb Proximo-Distal Opposing RA vs FGF8 Signals"),
            ("limb_3axis_wnt7a_en1_dv", "Limb Dorso-Ventral Wnt7a/Lmx1b vs En1 Axis"),
            ("limb_3axis_coordinated", "Integrated 3D Limb-Bud Signaling Coordinate Map"),
            ("limb_3axis_morphogen_hub", "Limb Bud Three-Axis Morphogen Intersection"),
            ("zpa_graft_mirror_432234", "Anterior ZPA Graft Mirror-Image Digit Duplication"),
            ("zpa_graft_ectopic_shh", "Ectopic Anterior Shh Bead Polydactyly Experiment"),
            ("zpa_graft_saunders_assay", "Saunders-Gasseling ZPA Polarizing Graft Assay"),
            ("zpa_graft_bipolar_digits", "Bipolar Twin-ZPA Six-Digit Limb Phenotype"),
            ("zpa_graft_shh_threshold", "Shh Morphogen Threshold Digit-Identity Assay"),
            ("limb_pd_stylopod_zeugopod", "Limb Proximo-Distal Stylopod-Zeugopod-Autopod"),
            ("limb_pd_hoxa9_11_13", "Nested Hoxa9/Hoxa11/Hoxa13 Limb Segment Map"),
            ("limb_pd_progress_zone", "Limb Bud Proximo-Distal Skeletal Condensation"),
            ("limb_pd_pentadactyl_rays", "Pentadactyl Autopod Five-Digit Ray Specification"),
            ("limb_pd_early_specification", "Three-Segment Vertebrate Limb Skeletal Blueprint"),
            ("interdigital_web_intact", "Embryonic Handplate Intact Interdigital Webbing"),
            ("interdigital_bmp_onset", "Interdigital BMP4 Apoptotic Cell Death Onset"),
            ("interdigital_web_regress_mid", "Progressive Interdigital Webbing Regression"),
            ("interdigital_digit_sculpt", "Apoptotic Sculpting of Separated Free Digits"),
            ("interdigital_syndactyly_ctrl", "Completed Interdigital Regression Pentadactyl Paw"),
        ],
    ),
    # 37. Somitogenesis Segmentation Clock & Determination Wavefront
    (
        "somitogenesis_clock_wavefront", "signaling-arrows", "slate_blue",
        ("somitogenesis", "segmentation-clock", "wavefront", "presomitic-mesoderm"), ("GO:0001756", "UBERON:0002329"),
        [
            ("somite_psm_wave_phase1", "Somitogenesis PSM Tailbud Clock Wave Phase 1"),
            ("somite_psm_wave_phase2", "Somitogenesis Cyclic Gene Stripe Sweeping Anteriorly"),
            ("somite_psm_wave_phase3", "Somitogenesis Determination Front Boundary Cleavage"),
            ("somite_psm_wave_phase4", "Bilateral Epithelialized Somite Pairs & PSM"),
            ("somite_psm_wave_phase5", "Tailbud Segmentation Clock & Newly Formed Somite"),
            ("wavefront_fgf_ra_anterior", "Opposing RA vs FGF8/Wnt Determination Wavefront"),
            ("wavefront_determination_mid", "Clock-and-Wavefront Somite Boundary Intersection"),
            ("wavefront_fgf_recession", "Posteriorly Regressing FGF8/Wnt Determination Front"),
            ("wavefront_ra_opposing", "Anterior Retinoic Acid Maturation Gradient"),
            ("wavefront_segment_sizing", "Wavefront Velocity Controlling Somite Length"),
            ("clock_hes7_oscillation_1", "Notch/Hes7 Molecular Segmentation Clock Waveform"),
            ("clock_lfng_periodic_peaks", "Lunatic Fringe Cyclic Oscillation & Somite Cleavage"),
            ("clock_delayed_feedback", "Delayed Negative-Feedback Transcriptional Oscillator"),
            ("clock_phase_coupled", "Cell-Synchronized Notch-Delta Segmentation Clock"),
            ("clock_periodicity_trace", "Segmentation Clock Period Mapped to Somite Pairs"),
            ("somite_dermomyotome_diff", "Somite Differentiation: Dermatome, Myotome, Sclerotome"),
            ("somite_sclerotome_emt", "Ventromedial Sclerotome EMT Toward Notochord"),
            ("somite_myotome_epaxial", "Central Myotome Skeletal Muscle Precursor Band"),
            ("somite_dermatome_dorsal", "Dorsal Dermatome & Dermomyotome Epithelial Lip"),
            ("somite_compartment_map", "Tripartite Differentiating Somite Cross-Section"),
            ("clock_mutant_fused_1", "Perturbed Segmentation Clock: Fused Somite Phenotype"),
            ("clock_mutant_hes7_loss", "Hes7 Clock-Mutant Irregular Somite Boundaries"),
            ("clock_mutant_short_period", "Accelerated Clock Shortened Somite Periodicity"),
            ("clock_mutant_notch_defect", "Notch-Pathway Desynchronized Somite Fusion"),
            ("clock_mutant_wt_vs_ko", "Wild-Type vs Perturbed Somite Periodicity Comparison"),
        ],
    ),
    # 38. Heart Looping Morphogenesis (Linear Tube -> C-Loop -> S-Loop -> 4-Chamber)
    (
        "heart_looping_morphogenesis", "animals-anatomy", "terracotta",
        ("heart-looping", "cardiac-morphogenesis", "embryonic-heart"), ("GO:0001947", "UBERON:0000948"),
        [
            ("heart_linear_tube_e8", "Embryonic Straight Linear Heart Tube (E8.0)"),
            ("heart_linear_inflow_outflow", "Linear Heart Tube Venous Inflow & Arterial Outflow"),
            ("heart_linear_endocardial", "Linear Heart Tube Endocardial Peristaltic Flow"),
            ("heart_linear_shf_addition", "Linear Heart Tube Second Heart Field Elongation"),
            ("heart_linear_symmetric", "Bilateral Fusion into Midline Linear Heart Tube"),
            ("heart_cloop_dextral_onset", "Dextral Rightward C-Looping Cardiac Onset"),
            ("heart_cloop_nodal_pitx2", "Left-Right Nodal/Pitx2 Asymmetric Cardiac C-Loop"),
            ("heart_cloop_outer_curve", "C-Loop Outer Curvature Ventricular Ballooning"),
            ("heart_cloop_torque_bend", "Rightward Cardiac Looping Axial Torque Schematic"),
            ("heart_cloop_e8_5_flexion", "Embryonic E8.5 Dextral C-Shaped Heart Loop"),
            ("heart_sloop_atrial_lift", "S-Shaped Looped Heart: Superior Atrial Positioning"),
            ("heart_sloop_conotruncus", "S-Loop Conotruncal Outflow & Trabeculated Ventricle"),
            ("heart_sloop_av_canal", "S-Shaped Heart Atrioventricular Canal Alignment"),
            ("heart_sloop_e9_5_chambers", "Embryonic E9.5 S-Looped Primitive Heart Chambers"),
            ("heart_sloop_hemodynamics", "S-Loop Embryonic Intracardiac Flow Trajectory"),
            ("heart_septation_cushions", "Cardiac Septation: Endocardial AV Cushions"),
            ("heart_septation_iv_septum", "Ascending Muscular Interventricular Septation"),
            ("heart_septation_atrial", "Septum Primum & Atrioventricular Cushion Fusion"),
            ("heart_septation_spiral_oft", "Aorticopulmonary Spiral Outflow Tract Septation"),
            ("heart_septation_4ch_close", "Completed 4-Chamber Cardiac Septation Stage"),
            ("heart_morph_strip_linear", "Cardiac Morphogenesis Strip: Linear Tube Focus"),
            ("heart_morph_strip_loop", "Cardiac Morphogenesis Strip: S-Loop Focus"),
            ("heart_morph_strip_4ch", "Cardiac Morphogenesis Strip: 4-Chamber Focus"),
            ("heart_morph_timeline_1", "Linear Tube to S-Loop to 4-Chamber Progression"),
            ("heart_morph_timeline_2", "Three-Stage Embryonic Heart Looping Sequence"),
        ],
    ),
    # 39. Kidney Branching Ureteric Bud & Nephrogenesis
    (
        "kidney_branching_nephrogenesis", "animals-anatomy", "sage_teal",
        ("kidney-development", "ureteric-bud", "nephrogenesis", "branching-morphogenesis"), ("GO:0001657", "UBERON:0000084"),
        [
            ("kidney_ub_budding_wolffian", "Ureteric Bud Outgrowth from Wolffian Duct"),
            ("kidney_ub_gdnf_ret_signal", "Reciprocal GDNF/Ret Ureteric Bud Induction"),
            ("kidney_ub_t_bifurcation", "First T-Shaped Ureteric Bud Bifurcation in Blastema"),
            ("kidney_ub_mesenchyme_invade", "Ureteric Bud Invasion into Metanephric Mesenchyme"),
            ("kidney_ub_ampulla_swell", "Ureteric Bud Tip Ampulla Branching Initiation"),
            ("kidney_branch_gen2_tree", "Metanephric Kidney Early Collecting Duct Tree"),
            ("kidney_branch_gen3_tree", "Dichotomous 3-Generation Ureteric Collecting Tree"),
            ("kidney_branch_gen4_fractal", "Iterative Fractal 4-Generation Kidney Branching"),
            ("kidney_branch_cortical_tips", "Peripheral Cortical Ureteric Tip Patterning"),
            ("kidney_branch_metanephros", "Whole-Mount Embryonic Metanephros Branching Map"),
            ("nephron_cap_mesenchyme", "Six2+ Cap Mesenchyme Enveloping Ureteric Tip"),
            ("nephron_renal_vesicle", "Mesenchymal-to-Epithelial Renal Vesicle Induction"),
            ("nephron_comma_s_body", "Comma-Shaped to S-Shaped Nephron Primordium"),
            ("nephron_tip_niche_progen", "Nephron Progenitor Niche & Collecting Duct Fusion"),
            ("nephron_distal_connection", "S-Shaped Body Fusion with Ureteric Bud Tip"),
            ("nephron_mature_glomerulus", "Mature Nephron Glomerulus, Loop of Henle & Duct"),
            ("nephron_bowman_filtration", "Bowman's Capsule Glomerular Tuft & Proximal Tubule"),
            ("nephron_juxtamedullary", "Long-Loop Juxtamedullary Nephron Concentrating Axis"),
            ("nephron_cortical_loop", "Cortical Nephron & Medullary Collecting Duct"),
            ("nephron_corticomedullary", "Nephron Corticomedullary Osmotic Gradient Layout"),
            ("kidney_gen_strip_g1", "Kidney Branching Generations Strip: T-Bud G1"),
            ("kidney_gen_strip_g3", "Kidney Branching Generations Strip: Bifurcated G3"),
            ("kidney_gen_strip_g5", "Kidney Branching Generations Strip: Multi-Tip G5"),
            ("kidney_gen_progression_a", "Iterative Dichotomous Kidney Branching Sequence"),
            ("kidney_gen_progression_b", "Three-Stage Ureteric Arborization Progression"),
        ],
    ),
    # 40. Comparative Early Embryonic Cleavage, Blastocyst & Trilaminar Gastrulation
    (
        "embryo_cleavage_gastrulation", "animals-anatomy", "dusty_plum",
        ("blastocyst", "gastrulation", "cleavage", "early-embryology"), ("UBERON:0000358", "GO:0007369"),
        [
            ("blastocyst_e3_5_cavitated", "Mammalian E3.5 Cavitated Blastocyst (ICM & TE)"),
            ("blastocyst_zona_pellucida", "Blastocyst Inside Zona Pellucida with Blastocoel"),
            ("blastocyst_epiblast_pre", "Blastocyst Epiblast & Primitive Endoderm Sorting"),
            ("blastocyst_trophectoderm", "Polar vs Mural Trophectoderm Blastocyst Ring"),
            ("blastocyst_e4_5_hatching", "Expanded E4.5 Pre-Implantation Blastocyst"),
            ("gastrula_trilaminar_disc", "Trilaminar Embryonic Disc: Ecto-Meso-Endoderm"),
            ("gastrula_primitive_groove", "Epiblast EMT Ingression Through Primitive Streak"),
            ("gastrula_mesoderm_wings", "Lateral Mesoderm Migration Between Germ Layers"),
            ("gastrula_axial_ingression", "Amniote Gastrulation Cross-Section Germ Layers"),
            ("gastrula_three_germ_layers", "Definitive Ectoderm, Mesoderm & Endoderm Sheet"),
            ("cleavage_holo_vs_mero_1", "Holoblastic Equal vs Meroblastic Discoidal Cleavage"),
            ("cleavage_yolk_constraint", "Comparative Yolk-Poor vs Yolk-Rich Cleavage"),
            ("cleavage_morula_blastodisc", "Mammalian Morula vs Avian/Teleost Blastodisc"),
            ("cleavage_radial_discoidal", "Evolutionary Cleavage Geometry Comparison"),
            ("cleavage_embryo_polarity", "Holoblastic vs Meroblastic Blastomere Cleavage"),
            ("gastrula_archenteron_early", "Vegetal Plate Invagination Early Archenteron"),
            ("gastrula_pmc_ingression", "Primary Mesenchyme Cell Ingression & Blastopore"),
            ("gastrula_archenteron_mid", "Elongating Blind-Ended Archenteron Gut Tube"),
            ("gastrula_deuterostome_invag", "Deuterostome Blastopore Invagination Cutaway"),
            ("gastrula_late_archenteron", "Late Gastrula Archenteron Reaching Animal Pole"),
            ("implantation_trophoblast", "Mammalian Blastocyst Uterine Wall Implantation"),
            ("implantation_chorionic_villi", "Branching Chorionic Villi Anchoring in Decidua"),
            ("implantation_amniotic_yolk", "Implanted Embryo Amniotic Cavity & Yolk Sac"),
            ("implantation_maternal_blood", "Trophoblast-Endometrium Placental Interface"),
            ("implantation_bilayer_sac", "Early Post-Implantation Placental Villi Cutaway"),
        ],
    ),
]


def build_catalog() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    for arch, default_cat, default_pal, base_tags, ontology, items in ARCHETYPE_CATALOG:
        assert len(items) == 25, f"Archetype {arch} has {len(items)} items != 25"
        for idx, (slug, title) in enumerate(items):
            # Vary palette harmonically across variants while keeping domain-appropriate defaults
            pal = default_pal if (idx % 3 == 0) else PALETTE_ORDER[(PALETTE_ORDER.index(default_pal) + (idx % 3)) % len(PALETTE_ORDER)]
            slug_tokens = [t for t in slug.split("_") if len(t) >= 2]
            tags = list(dict.fromkeys(list(base_tags) + slug_tokens[:5]))
            specs.append({
                "id": f"{PREFIX}{slug}",
                "arch": arch,
                "idx": idx,
                "title": title,
                "category": default_cat,
                "palette": pal,
                "tags": tags,
                "ontology": list(ontology),
            })
    return specs


# ===========================================================================
# STRICT VALIDATION ENGINE (bounds, primitives, palette, hashes, trademarks)
# ===========================================================================

def _path_bbox(d: str) -> Tuple[float, float, float, float]:
    tokens = _PATH_TOKEN_RE.findall(d or "")
    xs: List[float] = []
    ys: List[float] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    i = 0
    cmd = ""
    while i < len(tokens):
        tk = tokens[i]
        if tk.isalpha():
            cmd = tk
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
            continue
        if cmd == "M":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            sx, sy = cx, cy
            xs.append(cx); ys.append(cy)
            cmd = "L"
            i += 2
        elif cmd == "m":
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            sx, sy = cx, cy
            xs.append(cx); ys.append(cy)
            cmd = "l"
            i += 2
        elif cmd == "L":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "l":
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
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([x1, x2]); ys.extend([y1, y2])
            cx, cy = x2, y2
            i += 4
        elif cmd in ("q", "s"):
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([cx + x1, cx + x2]); ys.extend([cy + y1, cy + y2])
            cx += x2; cy += y2
            i += 4
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([x1, x2, x3]); ys.extend([y1, y2, y3])
            cx, cy = x3, y3
            i += 6
        elif cmd == "c":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([cx + x1, cx + x2, cx + x3]); ys.extend([cy + y1, cy + y2, cy + y3])
            cx += x3; cy += y3
            i += 6
        elif cmd == "A":
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            xs.extend([cx, x, mx - rx, mx + rx])
            ys.extend([cy, y, my - ry, my + ry])
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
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


def _rot_box_pts(pts: Sequence[Tuple[float, float]], tf: str | None) -> List[Tuple[float, float]]:
    if not tf:
        return list(pts)
    m = _ROT_RE.search(tf)
    if not m:
        return list(pts)
    ang = math.radians(float(m.group(1)))
    rx = float(m.group(2)) if m.group(2) is not None else 0.0
    ry = float(m.group(3)) if m.group(3) is not None else 0.0
    ca, sa = math.cos(ang), math.sin(ang)
    out = []
    for x, y in pts:
        dx, dy = x - rx, y - ry
        out.append((rx + dx * ca - dy * sa, ry + dx * sa + dy * ca))
    return out


def check_svg_geometry_and_palette(svg_text: str) -> Tuple[int, Tuple[float, float, float, float], List[str]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    bad_colors: List[str] = []
    for el in root.iter():
        tag = local_name(el.tag)
        for attr in ("fill", "stroke"):
            val = (el.attrib.get(attr) or "").strip()
            if val and val.lower() != "none":
                if val.upper() not in ALLOWED_HEXES:
                    bad_colors.append(f"{attr}={val}")
        if tag not in PRIMITIVE_TAGS:
            continue
        prims += 1
        stroke_val = (el.attrib.get("stroke") or "").strip().lower()
        sw = (float(el.attrib.get("stroke-width", "0") or 0) * 0.5) if (stroke_val and stroke_val != "none") else 0.0
        tf = el.attrib.get("transform")
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["rx"]), float(el.attrib["ry"])
            if tf:
                m = _ROT_RE.search(tf)
                if m:
                    ang = math.radians(float(m.group(1)))
                    # Exact rotated ellipse half-extents
                    hx = math.hypot(rx * math.cos(ang), ry * math.sin(ang))
                    hy = math.hypot(rx * math.sin(ang), ry * math.cos(ang))
                    rcx, rcy = _rot_box_pts([(cx, cy)], tf)[0]
                    bx0, by0, bx1, by1 = rcx - hx - sw, rcy - hy - sw, rcx + hx + sw, rcy + hy + sw
                else:
                    rm = max(rx, ry)
                    bx0, by0, bx1, by1 = cx - rm - sw, cy - rm - sw, cx + rm + sw, cy + rm + sw
            else:
                bx0, by0, bx1, by1 = cx - rx - sw, cy - ry - sw, cx + rx + sw, cy + ry + sw
        elif tag == "rect":
            x, y, w, h = float(el.attrib["x"]), float(el.attrib["y"]), float(el.attrib["width"]), float(el.attrib["height"])
            corners = _rot_box_pts([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], tf)
            xs = [c[0] for c in corners]; ys = [c[1] for c in corners]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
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
    for shard_dir in (kit.EXPANSION_50K_DIR, kit.EDITORIAL_DIR / "expansion_v3"):
        if not shard_dir.exists():
            continue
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
    specs = build_catalog()
    assert len(specs) == TARGET_COUNT, f"Expected {TARGET_COUNT} specs, got {len(specs)}"
    used_archs = {s["arch"] for s in specs}
    assert len(used_archs) == len(ARCHETYPE_RENDERERS) and len(used_archs) >= 36, (
        f"Expected >= 36 archetypes (all 40 used), got {len(used_archs)}"
    )

    existing_ids = load_existing_corpus_ids()
    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless_hex: Dict[str, str] = {}
    seen_colorless_attr: Dict[str, str] = {}

    errors: List[str] = []
    records: List[Dict[str, Any]] = []
    min_prims, max_prims = 999, 0
    g_x0, g_y0, g_x1, g_y1 = 128.0, 128.0, 0.0, 0.0
    cat_counts: Dict[str, int] = {}

    for s in specs:
        iid = s["id"]
        title = s["title"]
        cat = s["category"]

        if not ID_PATTERN_RE.match(iid) or not VALID_ID_RE.match(iid):
            errors.append(f"invalid id format: {iid}")
        if iid in seen_ids:
            errors.append(f"duplicate shard id: {iid}")
        if iid in existing_ids:
            errors.append(f"collision with existing corpus id: {iid}")
        seen_ids.add(iid)

        if cat not in VALID_VISUAL_CATEGORIES:
            errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

        tm = check_trademark(iid, title, "FigSmith Editorial")
        if tm:
            errors.append(f"{iid} ({title}): ingest_common trademark '{tm}'")
        tm_tags = check_trademark(iid, " ".join(s["tags"]), "FigSmith Editorial")
        if tm_tags:
            errors.append(f"{iid} ({title}): ingest_common tag trademark '{tm_tags}'")
        norm_hay = re.sub(r"[_\-/]+", " ", f"{iid} {title} {' '.join(s['tags'])}")
        m_v3 = V3_TRADEMARK_RE.search(norm_hay)
        if m_v3:
            errors.append(f"{iid} ({title}): V3 trademark leak '{m_v3.group(0)}'")

        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(s["palette"], s["idx"], s)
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
            errors.append(f"{iid} ({s['arch']} idx={s['idx']}): prim_count={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            errors.append(
                f"{iid} ({s['arch']} idx={s['idx']}): bounds=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}) outside [14,14,114,114]"
            )
        if bad_colors:
            errors.append(f"{iid}: non-kit colors {bad_colors[:4]}")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        colorless_hex = HEX_COLOR_RE.sub("#HEX", geom_only)
        h_colorless_hex = hashlib.sha256(colorless_hex.encode("utf-8")).hexdigest()
        colorless_attr = COLOR_ATTR_RE.sub("", geom_only)
        h_colorless_attr = hashlib.sha256(colorless_attr.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            errors.append(f"duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            errors.append(f"duplicate comment-stripped geometry: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless_hex in seen_colorless_hex:
            errors.append(f"duplicate colorless(hex) geometry: {iid} == {seen_colorless_hex[h_colorless_hex]}")
        else:
            seen_colorless_hex[h_colorless_hex] = iid
        if h_colorless_attr in seen_colorless_attr:
            errors.append(f"duplicate colorless(attr) geometry: {iid} == {seen_colorless_attr[h_colorless_attr]}")
        else:
            seen_colorless_attr[h_colorless_attr] = iid

        records.append({
            "id": iid,
            "title": title,
            "category": cat,
            "collection": DOMAIN_TITLE,
            "palette": s["palette"],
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
    assert len(seen_colorless_hex) == TARGET_COUNT
    assert len(seen_colorless_attr) == TARGET_COUNT

    metrics = {
        "shard": SHARD_INDEX,
        "prefix": PREFIX,
        "icons": len(records),
        "archetypes": len(used_archs),
        "existing_corpus_ids_checked": len(existing_ids),
        "id_collisions": 0,
        "lint_failures": 0,
        "trademark_leaks": 0,
        "unique_full_svg": len(seen_full),
        "unique_comment_stripped_svg": len(seen_geom),
        "unique_colorless_hex_geometry": len(seen_colorless_hex),
        "unique_colorless_attr_geometry": len(seen_colorless_attr),
        "primitive_count_range": [min_prims, max_prims],
        "global_painted_bounds": [round(g_x0, 2), round(g_y0, 2), round(g_x1, 2), round(g_y1, 2)],
        "category_counts": dict(sorted(cat_counts.items())),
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
