#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 17:
Electrochemistry, Photochemistry, Catalysis, Energy Materials & Green Chemistry.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (`fs_ed_el3_*`) across 40 genuinely distinct, scientifically accurate geometric
archetype renderers (40 archetypes x 25 physically parameterized domain variants):
  - Section I:   Electrochemistry & Analytical Electrochemistry (10 archetypes = 250 icons)
  - Section II:  Energy Conversion, Storage & Electrocatalysis  (10 archetypes = 250 icons)
  - Section III: Photochemistry & Catalysis                     (12 archetypes = 300 icons)
  - Section IV:  Green Chemistry, Non-Conventional Reactors & Circularity (8 archetypes = 200 icons)

Quality gates enforced before writing output:
  - Exact 1,000 icons, prefix `fs_ed_el3_`, zero ID collisions, valid visual categories
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, pure-black strokes)
  - Strict primitive count 8..50 per icon
  - Painted geometric bounds strictly inside [14, 14, 114, 114] (including stroke half-width)
  - 1,000/1,000 unique full, comment-stripped, AND colorless geometry hashes
  - 0 trademark leaks (`ingest_common.check_trademark`)

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_17.jsonl.zst (zstd -11)
"""
from __future__ import annotations

import hashlib
import json
import math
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
import svg_kit as sk
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    TISSUE_HEXES,
    VALID_ID_RE,
    WHITE_LUMEN,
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

SHARD_INDEX = 17
PREFIX = "fs_ed_el3_"
TARGET_COUNT = 1000
DOMAIN_TITLE = "Electrochemistry, Photochemistry, Catalysis, Energy Materials & Green Chemistry"
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_17.jsonl.zst"

P = PALETTES
TISSUE_LIGHT, TISSUE_DARK = TISSUE_HEXES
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
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "sage_teal",
    "dusty_plum": "muted_ochre",
    "lab_graphite": "slate_blue",
}

TERTIARY_PAL: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "terracotta",
}


# ---------------------------------------------------------------------------
# Strict Geometry & Scientific Drawing Primitives (clamped inside [16, 112])
# ---------------------------------------------------------------------------

def cl(v: float, lo: float = 16.5, hi: float = 111.5) -> float:
    return max(lo, min(hi, float(v)))


def cpt(x: float, y: float, lo: float = 16.5, hi: float = 111.5) -> Tuple[float, float]:
    return (cl(x, lo, hi), cl(y, lo, hi))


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
            ((cpts[i][0] + cpts[(i + 1) % n][0]) * 0.5, (cpts[i][1] + cpts[(i + 1) % n][1]) * 0.5)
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
    sw: float = 0.95,
    role: str = "detail",
) -> str:
    """Batch multiple `(cx, cy, r)` circles into one clean `<path>`."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        rr = max(0.75, min(float(r), 9.0))
        x = cl(cx, 16.5 + rr, 111.5 - rr)
        y = cl(cy, 16.5 + rr, 111.5 - rr)
        rs = fmt(rr)
        r2s = fmt(2.0 * rr)
        cmds.append(f"M {fmt(x - rr)} {fmt(y)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.8) -> str:
    ax1, ay1 = cpt(x1, y1)
    ax2, ay2 = cpt(x2, y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1 = cpt(ax2 + head * math.cos(a1), ay2 + head * math.sin(a1))
    p2 = cpt(ax2 + head * math.cos(a2), ay2 + head * math.sin(a2))
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(ax2)} {fmt(ay2)} L {fmt(p2[0])} {fmt(p2[1])}"
    )


def arrow_head_poly(
    x: float,
    y: float,
    dx: float,
    dy: float,
    size: float,
    fill: str,
    stroke: str,
    sw: float = 0.95,
) -> str:
    L = math.hypot(dx, dy)
    if L < 1e-6:
        dx, dy = 1.0, 0.0
    else:
        dx, dy = dx / L, dy / L
    nx, ny = -dy, dx
    tx, ty = cpt(x, y, 17.5, 110.5)
    bx, by = tx - dx * size, ty - dy * size
    pts = [
        (tx, ty),
        cpt(bx + nx * size * 0.52, by + ny * size * 0.52),
        cpt(bx - nx * size * 0.52, by - ny * size * 0.52),
    ]
    return polygon(pts, fill=fill, stroke=stroke, sw=sw, role="detail")


def wavy_photon_d(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    waves: int = 3,
    amp: float = 2.6,
    head: float = 3.6,
) -> str:
    """Crisp sinusoidal photon wave arrow (h-nu) from (x1,y1) to (x2,y2)."""
    ax1, ay1 = cpt(x1, y1)
    ax2, ay2 = cpt(x2, y2)
    dx, dy = ax2 - ax1, ay2 - ay1
    L = max(1e-5, math.hypot(dx, dy))
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    n_pts = max(14, waves * 8)
    pts: List[Tuple[float, float]] = []
    for i in range(n_pts + 1):
        u = i / n_pts
        env = 1.0 if i not in (0, n_pts) else 0.0
        if u > 0.86:
            env = max(0.0, (1.0 - u) / 0.14)
        off = amp * math.sin(2.0 * math.pi * waves * u) * env
        pts.append(cpt(ax1 + u * dx + off * nx, ay1 + u * dy + off * ny))
    ang = math.atan2(dy, dx)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1 = cpt(ax2 + head * math.cos(a1), ay2 + head * math.sin(a1))
    p2 = cpt(ax2 + head * math.cos(a2), ay2 + head * math.sin(a2))
    return (
        poly_d(pts, closed=False)
        + f" M {fmt(p1[0])} {fmt(p1[1])} L {fmt(ax2)} {fmt(ay2)} L {fmt(p2[0])} {fmt(p2[1])}"
    )


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    pal_ax: Dict[str, str],
    *,
    nx: int = 4,
    ny: int = 4,
    grid: bool = True,
    box: bool = False,
) -> List[str]:
    x0, y0 = cpt(x0, y0, 19.0, 108.0)
    x1, y1 = cpt(x1, y1, 20.0, 110.0)
    els: List[str] = [rect(x0, y0, x1 - x0, y1 - y0, rx=1.2, fill=WHITE_LUMEN, stroke="none")]
    if grid:
        gcmds: List[str] = []
        for i in range(1, nx):
            gx = x0 + (x1 - x0) * i / nx
            gcmds.append(f"M {fmt(gx)} {fmt(y0)} L {fmt(gx)} {fmt(y1)}")
        for j in range(1, ny):
            gy = y0 + (y1 - y0) * j / ny
            gcmds.append(f"M {fmt(x0)} {fmt(gy)} L {fmt(x1)} {fmt(gy)}")
        if gcmds:
            els.append(path(" ".join(gcmds), fill="none", stroke=pal_ax["tint"], sw=0.9, role="detail"))
    if box:
        els.append(rect(x0, y0, x1 - x0, y1 - y0, rx=1.0, fill="none", stroke=pal_ax["stroke"], sw=1.35, role="contour"))
    else:
        els.append(polyline([(x0, y0), (x0, y1), (x1, y1)], stroke=pal_ax["stroke"], sw=1.35, role="contour"))
    tcmds: List[str] = []
    for i in range(1, nx + 1):
        tx = x0 + (x1 - x0) * i / nx
        tcmds.append(f"M {fmt(tx)} {fmt(y1)} L {fmt(tx)} {fmt(cl(y1 + 2.4, 16.5, 111.5))}")
    for j in range(0, ny):
        ty = y0 + (y1 - y0) * j / ny
        tcmds.append(f"M {fmt(cl(x0 - 2.4, 16.5, 111.5))} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    els.append(path(" ".join(tcmds), fill="none", stroke=pal_ax["shade"], sw=0.95, role="detail"))
    return els


def arc_pts(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    deg_start: float,
    deg_end: float,
    steps: int = 20,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / steps)
        pts.append(cpt(cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
    return pts


def rot_rect_pts(
    cx: float, cy: float, w: float, h: float, deg: float
) -> List[Tuple[float, float]]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    hw, hh = w * 0.5, h * 0.5
    corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    return [cpt(cx + x * c - y * s, cy + x * s + y * c) for x, y in corners]


# ===========================================================================
# SECTION I: ELECTROCHEMISTRY & ANALYTICAL ELECTROCHEMISTRY (Archetypes 1-10)
# ===========================================================================

# 1. Three-Electrode Electrochemical Cell (WE / RE + Luggin Capillary / CE)
def r01_three_electrode_cell(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    liq_y = 50.0 + (v % 5) * 2.2
    we_style = cfg.get("we_style", "disk")  # disk | foil | rod | mesh | micro
    ce_style = cfg.get("ce_style", "coil")  # coil | mesh | rod | flag
    luggin_gap = 4.0 + (v % 4) * 1.4
    purge_on = bool(cfg.get("purge", True))
    stir_bar = bool(cfg.get("stir", v % 2 == 0))
    vessel_w = 68.0 + (v % 3) * 3.0
    vx0 = 64.0 - vessel_w * 0.5
    vx1 = 64.0 + vessel_w * 0.5

    # Glass cell body + electrolyte fill
    els.append(rect(vx0, 32.0, vessel_w, 74.0, rx=8.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(
        path(
            f"M {fmt(vx0 + 1.2)} {fmt(liq_y)} Q 64 {fmt(liq_y + 2.5)} {fmt(vx1 - 1.2)} {fmt(liq_y)} "
            f"L {fmt(vx1 - 1.2)} 99 Q {fmt(vx1 - 1.2)} 104.8 {fmt(vx1 - 7.0)} 104.8 "
            f"L {fmt(vx0 + 7.0)} 104.8 Q {fmt(vx0 + 1.2)} 104.8 {fmt(vx0 + 1.2)} 99 Z",
            fill=p["tint"],
            stroke="none",
        )
    )
    els.append(
        path(
            f"M {fmt(vx0 + 1.5)} {fmt(liq_y)} Q 64 {fmt(liq_y + 2.5)} {fmt(vx1 - 1.5)} {fmt(liq_y)}",
            fill="none",
            stroke=p["base"],
            sw=1.15,
            role="detail",
        )
    )
    # PTFE multi-port cap at top
    els.append(rect(vx0 - 2.5, 28.0, vessel_w + 5.0, 7.5, rx=3.0, fill=PG["tint"], stroke=PG["stroke"], sw=1.35, role="contour"))

    # Potentiostat bus bar connecting WE, RE, CE at top
    els.append(polyline([(44.0, 28.0), (44.0, 19.0), (85.0, 19.0), (85.0, 28.0)], stroke=PG["shade"], sw=1.05, role="detail"))
    els.append(line(64.0, 19.0, 64.0, 28.0, stroke=p2["stroke"], sw=1.05, role="detail"))
    els.append(rect(57.5, 16.5, 13.0, 5.2, rx=1.8, fill=PG["base"], stroke=PG["stroke"], sw=1.05, role="detail"))

    # Working Electrode (WE, center-left at x=44)
    we_x = 44.0 + (v % 3) * 1.2
    we_bot = 82.0 + (v % 4) * 2.0
    els.append(rect(we_x - 3.0, 25.0, 6.0, we_bot - 25.0, rx=1.8, fill=PG["base"], stroke=PG["stroke"], sw=1.25, role="contour"))
    if we_style == "disk":
        els.append(ellipse(we_x, we_bot, 4.6, 2.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif we_style == "foil":
        els.append(rect(we_x - 5.2, we_bot - 14.0, 10.4, 15.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif we_style == "mesh":
        els.append(rect(we_x - 5.0, we_bot - 14.0, 10.0, 14.5, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(
            path(
                f"M {fmt(we_x - 5)} {fmt(we_bot - 10)} L {fmt(we_x + 5)} {fmt(we_bot - 10)} "
                f"M {fmt(we_x - 5)} {fmt(we_bot - 5)} L {fmt(we_x + 5)} {fmt(we_bot - 5)} "
                f"M {fmt(we_x)} {fmt(we_bot - 14)} L {fmt(we_x)} {fmt(we_bot)}",
                fill="none",
                stroke=p["stroke"],
                sw=0.9,
                role="detail",
            )
        )
    elif we_style == "micro":
        els.append(polygon([(we_x - 3.0, we_bot - 8.0), (we_x + 3.0, we_bot - 8.0), (we_x, we_bot + 3.0)], fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    else:  # rod
        els.append(rect(we_x - 2.2, we_bot - 13.0, 4.4, 15.0, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Reference Electrode (RE, center x=64) with Luggin capillary bending toward WE
    re_x = 64.0
    els.append(rect(re_x - 3.2, 25.0, 6.4, 41.0, rx=2.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    # Internal Ag/AgCl wire inside RE
    els.append(line(re_x, 26.5, re_x, 59.0, stroke=p2["stroke"], sw=1.2, role="detail"))
    # Luggin capillary J-tip pointing to WE surface
    lug_tip_x = we_x + 4.0 + luggin_gap
    lug_tip_y = we_bot - 2.5
    els.append(
        path(
            f"M {fmt(re_x)} 66.0 L {fmt(re_x)} {fmt(lug_tip_y - 4.0)} "
            f"Q {fmt(re_x)} {fmt(lug_tip_y)} {fmt(lug_tip_x)} {fmt(lug_tip_y)}",
            fill="none",
            stroke=p2["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    els.append(circle(lug_tip_x, lug_tip_y, 1.8, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))

    # Counter Electrode (CE, right x=85)
    ce_x = 85.0 - (v % 2) * 1.2
    els.append(line(ce_x, 25.0, ce_x, 62.0, stroke=p3["stroke"], sw=1.35, role="contour"))
    if ce_style == "coil":
        c_pts: List[Tuple[float, float]] = []
        for k in range(15):
            ang = k * math.pi * 0.85
            c_pts.append((ce_x + 4.4 * math.sin(ang), 62.0 + k * 1.75))
        els.append(path(smooth_d(c_pts), fill="none", stroke=p3["stroke"], sw=1.3, role="contour"))
    elif ce_style == "mesh":
        els.append(rect(ce_x - 4.8, 62.0, 9.6, 22.0, rx=1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
        els.append(
            path(
                f"M {fmt(ce_x - 4.8)} 69 L {fmt(ce_x + 4.8)} 69 M {fmt(ce_x - 4.8)} 77 L {fmt(ce_x + 4.8)} 77 "
                f"M {fmt(ce_x)} 62 L {fmt(ce_x)} 84",
                fill="none",
                stroke=p3["stroke"],
                sw=0.9,
                role="detail",
            )
        )
    elif ce_style == "flag":
        els.append(rect(ce_x - 4.5, 64.0, 9.0, 18.0, rx=1.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
    else:  # graphite rod
        els.append(rect(ce_x - 2.6, 56.0, 5.2, 30.0, rx=1.6, fill=PG["shade"], stroke=PG["stroke"], sw=1.2, role="contour"))

    # Optional gas purge frit + rising bubbles
    if purge_on:
        px = vx0 + 9.0
        els.append(line(px, 28.0, px, 90.0, stroke=p["shade"], sw=1.1, role="detail"))
        bpts = [(px + ((k % 2) * 2.2 - 1.0), 86.0 - k * 6.5, 1.4 + (k % 2) * 0.45) for k in range(5)]
        els.append(batch_dots(bpts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))

    # Optional PTFE magnetic stir bar at bottom
    if stir_bar:
        els.append(rect(55.5, 97.5, 17.0, 4.6, rx=2.3, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.1, role="detail"))
    return els


# 2. Cyclic Voltammetry (CV) Duck-Shaped Curves (Reversible, Irreversible, Catalytic, Multi-Scan)
def r02_cyclic_voltammetry(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "reversible")  # reversible | irreversible | quasirev | multiscan | catalytic | adsorbed | two_electron | stripping
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=True))
    y_zero = 62.0 + ((v % 3) - 1) * 2.5
    els.append(line(x0, y_zero, x1, y_zero, stroke=PG["shade"], sw=0.95, role="detail", dash="3 2"))

    def duck_curve(amp: float, e_half: float, sep: float, rev_ratio: float, asym: float = 0.0) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]]]:
        fwd: List[Tuple[float, float]] = []
        rev: List[Tuple[float, float]] = []
        epa = e_half + sep * 0.5
        epc = e_half - sep * 0.5
        for i in range(29):
            u = i / 28.0
            x = x0 + 5.0 + u * (x1 - x0 - 10.0)
            # Anodic forward sweep (oxidation peak above y_zero)
            z = (u - epa) / (0.11 + asym * 0.04)
            peak = math.exp(-0.5 * z * z)
            tail = 0.44 / (1.0 + math.exp(-5.0 * (u - epa - 0.05))) * (1.0 - 0.25 * max(0.0, u - epa))
            i_an = amp * (peak + tail * (1.0 - 0.35 * peak))
            fwd.append((x, cl(y_zero - i_an, y0 + 4.0, y1 - 4.0)))
            # Cathodic reverse sweep (reduction peak below y_zero)
            zc = (u - epc) / (0.11 + asym * 0.04)
            pk_c = rev_ratio * math.exp(-0.5 * zc * zc)
            tail_c = rev_ratio * 0.36 / (1.0 + math.exp(5.0 * (u - epc + 0.05)))
            cap_base = 0.22 * amp * (1.0 - u)
            i_cat = amp * (pk_c + tail_c) - (0.35 * amp * math.exp(-3.0 * (1.0 - u))) - cap_base * 0.15
            rev.append((x, cl(y_zero + i_cat, y0 + 4.0, y1 - 4.0)))
        # Join seamlessly at switching potential
        rev[-1] = fwd[-1]
        return fwd, list(reversed(rev))

    e_half = 0.48 + ((v % 5) - 2) * 0.035
    amp = 25.0 + (v % 4) * 2.5

    if mode == "multiscan":
        for k, sc in enumerate((0.52, 0.78, 1.06)):
            col = p["base"] if k == 0 else (p["shade"] if k == 1 else p["stroke"])
            fwd, rev = duck_curve(amp * sc, e_half, 0.14 + k * 0.02, 0.92)
            els.append(path(smooth_d(fwd + rev, closed=False), fill="none", stroke=col, sw=1.15 + k * 0.2, role="contour"))
    elif mode == "catalytic":
        # Sigmoidal EC' electrocatalytic wave + baseline duck
        fwd0, rev0 = duck_curve(amp * 0.45, e_half, 0.14, 0.9)
        els.append(path(smooth_d(fwd0 + rev0), fill="none", stroke=PG["base"], sw=1.05, dash="3 2", role="detail"))
        s_pts = []
        for i in range(29):
            u = i / 28.0
            x = x0 + 5.0 + u * (x1 - x0 - 10.0)
            y = y_zero - (amp * 1.25) / (1.0 + math.exp(-13.0 * (u - e_half)))
            s_pts.append((x, cl(y, y0 + 4.0, y1 - 4.0)))
        els.append(path(smooth_d(s_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(s_pts[14][0], s_pts[14][1], 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
    elif mode == "adsorbed":
        # Surface-confined symmetric mirror-image Gaussian peaks (Delta Ep ~ 0)
        top_pts, bot_pts = [], []
        for i in range(29):
            u = i / 28.0
            x = x0 + 5.0 + u * (x1 - x0 - 10.0)
            g = math.exp(-0.5 * ((u - e_half) / 0.085) ** 2)
            top_pts.append((x, cl(y_zero - 3.0 - amp * g, y0 + 4.0, y1 - 4.0)))
            bot_pts.append((x, cl(y_zero + 3.0 + amp * 0.95 * g, y0 + 4.0, y1 - 4.0)))
        els.append(path(smooth_d(top_pts + list(reversed(bot_pts)), closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(top_pts[14][0], y0 + 6.0, top_pts[14][0], y1 - 6.0, stroke=p2["stroke"], sw=1.0, dash="2.5 2", role="detail"))
    elif mode == "two_electron":
        # Sequential 2-step redox duck (E1, E2)
        fwd, rev = [], []
        for i in range(33):
            u = i / 32.0
            x = x0 + 5.0 + u * (x1 - x0 - 10.0)
            a1 = 0.72 * math.exp(-0.5 * ((u - 0.36) / 0.07) ** 2)
            a2 = 0.95 * math.exp(-0.5 * ((u - 0.68) / 0.07) ** 2)
            c1 = 0.65 * math.exp(-0.5 * ((u - 0.28) / 0.07) ** 2)
            c2 = 0.85 * math.exp(-0.5 * ((u - 0.60) / 0.07) ** 2)
            fwd.append((x, cl(y_zero - amp * (a1 + a2 + 0.15 * u), y0 + 4.0, y1 - 4.0)))
            rev.append((x, cl(y_zero + amp * (c1 + c2 + 0.10 * (1.0 - u)), y0 + 4.0, y1 - 4.0)))
        rev[-1] = fwd[-1]
        els.append(path(smooth_d(fwd + list(reversed(rev))), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(batch_dots([(x0 + 5 + 0.36 * 76, y_zero - amp * 0.78, 2.5), (x0 + 5 + 0.68 * 76, y_zero - amp * 1.02, 2.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.0))
    elif mode == "stripping":
        # Sharp anodic stripping voltammetry peak
        pts = []
        for i in range(31):
            u = i / 30.0
            x = x0 + 5.0 + u * (x1 - x0 - 10.0)
            pk = amp * 1.35 * math.exp(-0.5 * ((u - e_half) / 0.045) ** 2)
            pts.append((x, cl(y_zero + 10.0 - pk, y0 + 4.0, y1 - 4.0)))
        els.append(path(poly_d(pts + [(pts[-1][0], y_zero + 10.0), (pts[0][0], y_zero + 10.0)], closed=True), fill=p["tint"], stroke="none"))
        els.append(path(smooth_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    else:
        sep = 0.14 if mode == "reversible" else (0.30 if mode == "quasirev" else 0.24)
        rev_r = 0.94 if mode == "reversible" else (0.72 if mode == "quasirev" else 0.06)
        asym = 0.0 if mode == "reversible" else 0.85
        fwd, rev = duck_curve(amp, e_half, sep, rev_r, asym)
        els.append(path(smooth_d(fwd + rev), fill=p["tint"] if mode == "reversible" else "none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Peak markers Epa and Epc + Delta Ep callout bar
        pa_pt = min(fwd, key=lambda q: q[1])
        pc_pt = max(rev, key=lambda q: q[1])
        els.append(circle(pa_pt[0], pa_pt[1], 2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
        if rev_r > 0.3:
            els.append(circle(pc_pt[0], pc_pt[1], 2.6, fill=p3["base"], stroke=p3["stroke"], sw=1.05, role="detail"))
            els.append(line(pc_pt[0], y0 + 7.5, pa_pt[0], y0 + 7.5, stroke=p2["stroke"], sw=1.1, role="detail"))
            els.append(line(pa_pt[0], y0 + 7.5, pa_pt[0], pa_pt[1] - 2.8, stroke=p2["shade"], sw=0.9, dash="2 2", role="detail"))
            els.append(line(pc_pt[0], y0 + 7.5, pc_pt[0], pc_pt[1] - 2.8, stroke=p3["shade"], sw=0.9, dash="2 2", role="detail"))

    # Sweep direction chevron arrow
    els.append(path(arrow_d(x0 + 10.0, y_zero - 7.5, x0 + 23.0, y_zero - 7.5, head=3.0), fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


# 3. EIS Nyquist & Bode Plots (Randles Semicircles + Warburg 45-deg Tail + Bode Phase)
def r03_eis_nyquist_bode(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "randles_warburg")  # randles_warburg | dual_semi | bode | depressed_cpe | inductive | blocking | family
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=True, box=(mode == "bode")))

    if mode == "bode":
        # Bode magnitude (descending S-curve) + Bode phase bell curve
        mag_pts, ph_pts = [], []
        f0 = 0.45 + ((v % 5) - 2) * 0.05
        for i in range(27):
            u = i / 26.0
            x = x0 + 4.0 + u * (x1 - x0 - 8.0)
            mag = 0.16 + 0.72 / (1.0 + math.exp(10.0 * (u - f0)))
            ph = math.exp(-0.5 * ((u - f0) / (0.14 + (v % 3) * 0.02)) ** 2)
            mag_pts.append((x, cl(y1 - 6.0 - mag * 68.0, y0 + 5.0, y1 - 5.0)))
            ph_pts.append((x, cl(y1 - 6.0 - ph * 62.0, y0 + 5.0, y1 - 5.0)))
        els.append(path(smooth_d(ph_pts + [(ph_pts[-1][0], y1 - 2.0), (ph_pts[0][0], y1 - 2.0)], closed=True), fill=p2["tint"], stroke="none"))
        els.append(path(smooth_d(mag_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(smooth_d(ph_pts), fill="none", stroke=p2["stroke"], sw=1.45, dash="3.5 2", role="contour"))
        pk = min(ph_pts, key=lambda q: q[1])
        els.append(circle(pk[0], pk[1], 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
        return els

    rs_x = x0 + 8.0 + (v % 4) * 2.5
    if mode == "randles_warburg":
        r_semi = 20.0 + (v % 4) * 2.5
        cx = rs_x + r_semi
        semi = arc_pts(cx, y1, r_semi, r_semi * 0.96, 180.0, 345.0, steps=22)
        wx0, wy0 = semi[-1]
        tail_len = min(x1 - 5.0 - wx0, wy0 - y0 - 5.0)
        warb = [(wx0 + tail_len * k / 5.0, wy0 - tail_len * k / 5.0) for k in range(1, 6)]
        pts = semi + warb
        els.append(path(smooth_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # 45-degree Warburg reference guide
        els.append(line(wx0, y1, wx0 + tail_len, y1 - tail_len, stroke=p2["shade"], sw=0.95, dash="2.5 2", role="detail"))
        # Rs and Rct diameter markers
        els.append(circle(rs_x, y1, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(cx + r_semi, y1, 2.5, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
        # Mini Randles circuit glyph inset (top-left)
        els.append(rect(x0 + 6.0, y0 + 6.0, 34.0, 18.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(
            path(
                f"M {fmt(x0 + 8)} {fmt(y0 + 15)} L {fmt(x0 + 13)} {fmt(y0 + 15)} "
                f"L {fmt(x0 + 15)} {fmt(y0 + 12)} L {fmt(x0 + 17)} {fmt(y0 + 18)} L {fmt(x0 + 19)} {fmt(y0 + 15)} "
                f"L {fmt(x0 + 23)} {fmt(y0 + 15)} M {fmt(x0 + 23)} {fmt(y0 + 11)} L {fmt(x0 + 34)} {fmt(y0 + 11)} "
                f"M {fmt(x0 + 23)} {fmt(y0 + 19)} L {fmt(x0 + 34)} {fmt(y0 + 19)} M {fmt(x0 + 34)} {fmt(y0 + 11)} L {fmt(x0 + 34)} {fmt(y0 + 19)}",
                fill="none",
                stroke=p["stroke"],
                sw=0.95,
                role="detail",
            )
        )
    elif mode == "dual_semi":
        # High-freq SEI semicircle + mid-freq charge-transfer semicircle + diffusion tail
        r1 = 12.5 + (v % 3) * 1.6
        r2 = 19.0 + (v % 3) * 1.8
        s1 = arc_pts(rs_x + r1, y1, r1, r1 * 0.92, 180.0, 352.0, steps=16)
        s2 = arc_pts(rs_x + 2 * r1 + r2 - 2.0, y1, r2, r2 * 0.92, 188.0, 348.0, steps=18)
        wx0, wy0 = s2[-1]
        tl = max(6.0, min(x1 - 5.0 - wx0, wy0 - y0 - 8.0))
        pts = s1 + s2 + [(wx0 + tl, wy0 - tl)]
        els.append(path(smooth_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(rs_x, y1, 2.3, fill=PG["base"], stroke=PG["stroke"], sw=0.95, role="detail"))
        els.append(circle(rs_x + r1, y1 - r1 * 0.92, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(rs_x + 2 * r1 + r2 - 2.0, y1 - r2 * 0.92, 2.6, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(rs_x + 6.0, y0 + 14.0, rs_x + 36.0, y0 + 14.0, head=3.0), fill="none", stroke=p2["shade"], sw=1.05, dash="3 2", role="detail"))
    elif mode == "depressed_cpe":
        # Ideal semicircle (dashed) vs depressed CPE semicircle with phase depression angle
        r_s = 26.0 + (v % 5) * 1.4
        cx = rs_x + r_s
        depr_f = 0.58 + ((v // 5) % 5) * 0.05
        ideal = arc_pts(cx, y1, r_s, r_s, 180.0, 360.0, steps=22)
        depr = arc_pts(cx, y1, r_s, r_s * depr_f, 180.0, 360.0, steps=22)
        els.append(path(smooth_d(ideal), fill="none", stroke=PG["base"], sw=1.15, dash="3 2", role="detail"))
        els.append(path(smooth_d(depr), fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(rs_x, y1, cx, y1 - r_s * depr_f * 0.65, stroke=p2["stroke"], sw=1.05, role="detail"))
        els.append(circle(rs_x, y1, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(cx, y1 - r_s * depr_f, 2.6, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
    elif mode == "inductive":
        # Semicircle dipping below Z''=0 into inductive low-frequency loop
        ym = 76.0 + ((v % 3) - 1) * 2.0
        els.append(line(x0, ym, x1, ym, stroke=PG["shade"], sw=1.0, dash="3 2", role="detail"))
        r_s = 20.0 + (v % 4) * 1.8
        top_s = arc_pts(rs_x + r_s, ym, r_s, r_s * 0.94, 180.0, 360.0, steps=20)
        bot_l = arc_pts(rs_x + r_s * 1.42, ym, r_s * 0.54, 11.0 + ((v // 4) % 4) * 2.2, 0.0, 175.0, steps=16)
        els.append(path(smooth_d(top_s + bot_l), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(rs_x, ym, 2.3, fill=PG["base"], stroke=PG["stroke"], sw=0.95, role="detail"))
        els.append(circle(bot_l[8][0], bot_l[8][1], 2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    elif mode == "blocking":
        # Ideal supercapacitor blocking electrode: tiny ESR arc + steep vertical capacitive tail
        r_s = 7.5 + (v % 3) * 1.4
        s1 = arc_pts(rs_x + r_s, y1, r_s, r_s * 0.85, 180.0, 330.0, steps=12)
        wx0, wy0 = s1[-1]
        steep = [(wx0 + 2.5, wy0 - 12.0), (wx0 + 4.5, wy0 - 34.0), (wx0 + 5.8 + (v % 3) * 1.8, y0 + 7.0)]
        els.append(path(smooth_d(s1 + steep), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(wx0 + 5.0, y0 + 8.0, wx0 + 5.0, y1, stroke=p3["shade"], sw=0.95, dash="2.5 2", role="detail"))
        els.append(circle(rs_x, y1, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(wx0, wy0, 2.4, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
        els.append(path(arrow_d(wx0 + 14.0, y1 - 14.0, wx0 + 14.0, y0 + 16.0, head=3.0), fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
    else:  # family of potential-dependent Nyquist arcs
        for k, r_k in enumerate((15.0, 23.0, 31.0)):
            col = p2["stroke"] if k == 0 else (p["shade"] if k == 1 else p["stroke"])
            arc = arc_pts(rs_x + r_k, y1, r_k, r_k * (0.92 - k * 0.04), 180.0, 360.0, steps=20)
            els.append(path(smooth_d(arc), fill="none", stroke=col, sw=1.2 + k * 0.15, role="contour"))
        els.append(path(arrow_d(rs_x + 42.0, y1 - 36.0, rs_x + 26.0, y1 - 18.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
    return els


# 4. Tafel Polarization Plots & Butler-Volmer Kinetics
def r04_tafel_butler_volmer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "tafel_v")  # tafel_v | butler_volmer | evans_corrosion | mass_limit | dual_catalyst
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=True))

    if mode == "butler_volmer":
        # Linear j vs eta exponential S-curve with anodic & cathodic partial currents
        xm = 64.0 + ((v % 5) - 2) * 2.4
        ym = 62.0 + (((v // 5) % 3) - 1) * 2.5
        els.append(line(x0, ym, x1, ym, stroke=PG["shade"], sw=0.95, dash="3 2", role="detail"))
        els.append(line(xm, y0, xm, y1, stroke=PG["shade"], sw=0.95, dash="3 2", role="detail"))
        alpha = 0.36 + (v % 7) * 0.045
        tot, an, cat = [], [], []
        for i in range(29):
            u = -1.0 + 2.0 * i / 28.0
            x = xm + u * 36.0
            ja = 12.0 * math.exp(2.2 * alpha * u)
            jc = -12.0 * math.exp(-2.2 * (1.0 - alpha) * u)
            jt = ja + jc
            tot.append((x, cl(ym - jt, y0 + 4.0, y1 - 4.0)))
            an.append((x, cl(ym - ja, y0 + 4.0, y1 - 4.0)))
            cat.append((x, cl(ym - jc, y0 + 4.0, y1 - 4.0)))
        els.append(path(smooth_d(an), fill="none", stroke=p2["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(path(smooth_d(cat), fill="none", stroke=p3["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(path(smooth_d(tot), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(xm, ym, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
    elif mode == "evans_corrosion":
        # Mixed-potential Evans diagram: anodic metal dissolution vs cathodic O2/H+ reduction intersecting at (Ecorr, icorr)
        ex, ey = 62.0 + ((v % 7) - 3) * 3.0, 58.0 + (((v // 5) % 5) - 2) * 3.2
        els.append(line(x0 + 8.0, y1 - 10.0, x1 - 8.0, y0 + 10.0 + (v % 3) * 3.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(x0 + 8.0, y0 + 14.0 + (v % 4) * 2.0, x1 - 8.0, y1 - 12.0, stroke=p2["stroke"], sw=1.5, role="contour"))
        # Intersecting coordinates
        els.append(line(x0, ey, ex, ey, stroke=p3["shade"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(line(ex, ey, ex, y1, stroke=p3["shade"], sw=1.0, dash="2.5 2", role="detail"))
        els.append(circle(ex, ey, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
    elif mode == "dual_catalyst":
        # Two Tafel slope lines comparing benchmark vs high-activity catalyst (lower overpotential & smaller slope)
        s1 = 0.48 + (v % 5) * 0.06
        s2 = 0.86 + ((v // 5) % 5) * 0.055
        c1 = [(x0 + 8.0 + k * 14.0, cl(y1 - 10.0 - k * 14.0 * s1, y0 + 6.0, y1 - 6.0)) for k in range(6)]
        c2 = [(x0 + 8.0 + k * 14.0, cl(y1 - 24.0 - k * 14.0 * s2, y0 + 6.0, y1 - 6.0)) for k in range(6)]
        els.append(path(smooth_d(c2), fill="none", stroke=PG["stroke"], sw=1.4, dash="3.5 2", role="contour"))
        els.append(path(smooth_d(c1), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Slope triangle on lower curve
        tx0, ty0 = c1[2]
        tx1, ty1 = c1[4]
        els.append(polygon([(tx0, ty0), (tx1, ty0), (tx1, ty1)], fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="detail"))
        els.append(batch_dots([(c1[2][0], c1[2][1], 2.2), (c1[4][0], c1[4][1], 2.2)], fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:
        # Classic V-shaped Tafel curve (log|j| vs eta) with linear Tafel extrapolations meeting at log(j0)
        e_eq_y = 62.0 + (((v // 5) % 5) - 2) * 2.6
        j0_x = 44.0 + (v % 7) * 2.6
        slope_a = 0.68 + (v % 4) * 0.07
        slope_c = 0.64 + ((v + 1) % 4) * 0.07
        upper, lower = [], []
        for i in range(18):
            du = (i + 1) / 18.0
            eta = du * 36.0
            j_an = math.log(max(0.05, math.exp(2.8 * du) - math.exp(-2.8 * du)))
            xa = cl(j0_x + j_an * 14.5 / slope_a, x0 + 4.0, x1 - 6.0)
            if mode == "mass_limit" and xa > x1 - 14.0:
                xa = x1 - 14.0 + (xa - (x1 - 14.0)) * 0.12
            upper.append((xa, cl(e_eq_y - eta, y0 + 5.0, y1 - 5.0)))
            xc = cl(j0_x + j_an * 14.5 / slope_c, x0 + 4.0, x1 - 6.0)
            lower.append((xc, cl(e_eq_y + eta, y0 + 5.0, y1 - 5.0)))
        els.append(path(smooth_d(list(reversed(lower)) + upper), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Linear Tafel tangents extrapolating back to (j0_x, e_eq_y)
        els.append(line(j0_x, e_eq_y, upper[-2][0], upper[-2][1], stroke=p2["stroke"], sw=1.1, dash="3 2", role="detail"))
        els.append(line(j0_x, e_eq_y, lower[-2][0], lower[-2][1], stroke=p2["stroke"], sw=1.1, dash="3 2", role="detail"))
        els.append(line(j0_x, e_eq_y, j0_x, y1, stroke=p3["shade"], sw=0.95, dash="2 2", role="detail"))
        els.append(circle(j0_x, e_eq_y, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    return els


# 5. Rotating Disk / Ring-Disk Electrode (RDE / RRDE) Hydrodynamic Flow
def r05_rde_rrde_hydrodynamic(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    is_rrde = bool(cfg.get("rrde", v % 2 == 0))
    view = cfg.get("view", "side")  # side | bottom | kl_coupled
    omega_dir = 1.0 if v % 2 == 0 else -1.0

    if view == "bottom":
        # Bottom-up coaxial view of glassy carbon disk + insulating PTFE gap + Pt collection ring
        cx, cy = 64.0, 64.0
        r_shroud = 42.0 - (v % 3) * 1.5
        r_ring_out = 31.0 + (v % 3) * 1.2
        r_ring_in = 23.0 + (v % 3) * 0.8
        r_disk = 17.5 + (v % 3) * 0.8
        els.append(circle(cx, cy, r_shroud, fill=PG["tint"], stroke=PG["stroke"], sw=1.5, role="contour"))
        if is_rrde:
            els.append(circle(cx, cy, r_ring_out, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, cy, r_ring_in, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.1, role="detail"))
        els.append(circle(cx, cy, r_disk, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Spiral laminar radial outflow streamlines sweeping from disk across ring
        for k in range(6):
            a0 = math.radians(k * 60.0 + (v * 13) % 30)
            s_pts = [
                cpt(cx + (r_disk * 0.55 + t * 24.0) * math.cos(a0 + omega_dir * t * 0.72),
                    cy + (r_disk * 0.55 + t * 24.0) * math.sin(a0 + omega_dir * t * 0.72))
                for t in (0.0, 0.33, 0.66, 1.0)
            ]
            els.append(path(smooth_d(s_pts), fill="none", stroke=p3["stroke"], sw=1.1, role="detail"))
        return els

    # Side cross-section showing rotating shaft, PTFE shroud, disk, optional ring, & Von Karman flow
    tip_y = 64.0 + (v % 5) * 1.8 + ((v // 5) % 3) * 0.9
    shroud_hw = 21.0 + (v % 4) * 1.5
    # Rotating spindle shaft + curved angular velocity arrow at top
    els.append(rect(57.5, 18.0, 13.0, 22.0, rx=1.8, fill=PG["base"], stroke=PG["stroke"], sw=1.35, role="contour"))
    rot_arc = arc_pts(64.0, 27.0, 16.5 + (v % 3) * 1.2, 5.2, 200.0, 345.0, steps=16)
    els.append(path(smooth_d(rot_arc), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    els.append(arrow_head_poly(rot_arc[-1][0], rot_arc[-1][1], 1.0, 0.25, 4.0, p2["base"], p2["stroke"]))

    # Insulating PTFE cylindrical body
    els.append(rect(64.0 - shroud_hw, 38.0, shroud_hw * 2.0, tip_y - 38.0, rx=3.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.45, role="contour"))
    # Central active disk electrode flush at bottom face
    disk_hw = 9.0 + ((v // 3) % 4) * 0.9
    els.append(rect(64.0 - disk_hw, tip_y - 6.5, disk_hw * 2.0, 6.5, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    if is_rrde:
        # Concentric Pt ring flanking the central disk
        ring_in = disk_hw + 3.0
        ring_w = 5.0
        els.append(rect(64.0 - ring_in - ring_w, tip_y - 6.5, ring_w, 6.5, rx=0.8, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(rect(64.0 + ring_in, tip_y - 6.5, ring_w, 6.5, rx=0.8, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))

    # Stagnation-point diffusion boundary layer dashed zone
    els.append(rect(64.0 - shroud_hw + 2.0, tip_y + 1.5, (shroud_hw - 2.0) * 2.0, 6.0, rx=2.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))

    # Von Karman hydrodynamic streamlines: upward axial suction turning radially outward
    for side in (-1.0, 1.0):
        for off in (4.0, 11.5):
            s_pts = [
                cpt(64.0 + side * off, 108.0),
                cpt(64.0 + side * off, tip_y + 16.0),
                cpt(64.0 + side * (off + 11.0), tip_y + 9.0),
                cpt(64.0 + side * (shroud_hw + 18.0 + off * 0.4), tip_y + 7.5 + (off - 4.0) * 0.6),
            ]
            els.append(path(smooth_d(s_pts), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
            els.append(arrow_head_poly(s_pts[-1][0], s_pts[-1][1], side, 0.0, 3.8, p3["base"], p3["stroke"]))
    return els


# 6. Scanning Electrochemical Microscopy (SECM) Microelectrode Probe
def r06_secm_microelectrode(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "positive_feedback")  # positive_feedback | negative_feedback | sg_tc | tg_sc | approach_curve
    tip_gap = 10.0 + (v % 5) * 2.4
    sub_y = 86.0 + (v % 3) * 1.5
    tip_y = sub_y - tip_gap
    tip_x = 64.0 + ((v % 5) - 2) * 3.5

    # Substrate stage (conductive metal vs insulating dielectric vs active catalyst spot)
    sub_fill = p2["base"] if mode == "positive_feedback" else (PG["tint"] if mode == "negative_feedback" else p3["tint"])
    sub_stroke = p2["stroke"] if mode == "positive_feedback" else (PG["stroke"] if mode == "negative_feedback" else p3["stroke"])
    els.append(rect(19.0, sub_y, 90.0, 20.0, rx=3.5, fill=sub_fill, stroke=sub_stroke, sw=1.45, role="contour"))
    if mode in ("sg_tc", "tg_sc"):
        # Active micro-catalyst island on insulating substrate
        els.append(rect(tip_x - 15.0, sub_y - 2.0, 30.0, 7.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))

    # Tapered borosilicate glass sheath of UME probe
    sheath_pts = [
        cpt(tip_x - 13.0, 18.0),
        cpt(tip_x + 13.0, 18.0),
        cpt(tip_x + 7.5, tip_y),
        cpt(tip_x - 7.5, tip_y),
    ]
    els.append(polygon(sheath_pts, fill=PG["tint"], stroke=PG["stroke"], sw=1.4, role="contour"))
    # Internal Pt/C ultramicroelectrode core wire
    wire_pts = [
        cpt(tip_x - 3.0, 18.0),
        cpt(tip_x + 3.0, 18.0),
        cpt(tip_x + 2.5, tip_y),
        cpt(tip_x - 2.5, tip_y),
    ]
    els.append(polygon(wire_pts, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Piezo raster scan bidirectional arrow at top
    els.append(path(arrow_d(tip_x - 24.0, 26.0, tip_x - 15.5, 26.0, head=3.0), fill="none", stroke=PG["stroke"], sw=1.1, role="detail"))
    els.append(path(arrow_d(tip_x + 15.5, 26.0, tip_x + 24.0, 26.0, head=3.0), fill="none", stroke=PG["stroke"], sw=1.1, role="detail"))

    # Hemispherical mediator diffusion zone & feedback flux arrows
    if mode == "positive_feedback":
        # Rapid redox regeneration loop cycling between UME tip and conducting substrate
        els.append(ellipse(tip_x, 0.5 * (tip_y + sub_y), 13.0, max(3.5, tip_gap * 0.52), fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
        for side in (-1.0, 1.0):
            loop = [
                cpt(tip_x + side * 3.0, tip_y + 1.5),
                cpt(tip_x + side * 12.0, 0.5 * (tip_y + sub_y)),
                cpt(tip_x + side * 4.0, sub_y - 1.5),
            ]
            els.append(path(smooth_d(loop), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
            els.append(arrow_head_poly(loop[0][0], loop[0][1] + 2.0, -side * 0.5, -1.0, 3.2, p["base"], p["stroke"]))
    elif mode == "negative_feedback":
        # Hindered lateral diffusion squeezed around insulating glass RG sheath
        for side in (-1.0, 1.0):
            hind = [
                cpt(tip_x + side * 28.0, sub_y - 4.0),
                cpt(tip_x + side * 15.0, sub_y - 4.5),
                cpt(tip_x + side * 5.0, tip_y + 2.5),
            ]
            els.append(path(smooth_d(hind), fill="none", stroke=p3["stroke"], sw=1.2, dash="3 2", role="detail"))
            els.append(arrow_head_poly(hind[-1][0], hind[-1][1], -side, -0.5, 3.2, p3["base"], p3["stroke"]))
    elif mode == "sg_tc":
        # Substrate Generation / Tip Collection plume rising from catalyst island to UME
        for dx in (-8.0, 0.0, 8.0):
            els.append(path(arrow_d(tip_x + dx, sub_y - 3.0, tip_x + dx * 0.35, tip_y + 2.0, head=3.0), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(batch_dots([(tip_x - 6, sub_y - 8, 1.7), (tip_x + 5, sub_y - 7, 1.7), (tip_x, sub_y - 11, 1.9)], fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    else:
        # Tip Generation / Substrate Collection plume descending from UME to substrate
        for dx in (-7.0, 0.0, 7.0):
            els.append(path(arrow_d(tip_x + dx * 0.35, tip_y + 2.0, tip_x + dx, sub_y - 3.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(batch_dots([(tip_x - 4, tip_y + 6, 1.7), (tip_x + 4, tip_y + 7, 1.7), (tip_x, tip_y + 10, 1.8)], fill=p["base"], stroke=p["stroke"], sw=0.85))
    return els


# 7. Pourbaix pH-Potential Stability Diagram
def r07_pourbaix_diagram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=False, box=True))

    ph_cut = x0 + 30.0 + (v % 5) * 5.2
    ph_hi = cl(ph_cut + 28.0 + (v % 3) * 4.0, x0 + 54.0, x1 - 6.0)
    e_imm = y1 - 24.0 - (v % 4) * 3.5
    e_ox = y0 + 26.0 + (v % 4) * 3.2
    amphoteric = bool(cfg.get("amphoteric", v % 3 == 0))

    # Immunity domain (bottom metallic region)
    els.append(
        polygon(
            [(x0 + 0.8, e_imm), (ph_cut, e_imm), (x1 - 0.8, e_imm + 11.0), (x1 - 0.8, y1 - 0.8), (x0 + 0.8, y1 - 0.8)],
            fill=p["tint"],
            stroke="none",
        )
    )
    # Passivation oxide/hydroxide domain (middle-right polygon)
    pass_poly = [
        (ph_cut, e_ox + 8.0),
        (ph_hi if amphoteric else x1 - 0.8, e_ox + 18.0),
        (ph_hi if amphoteric else x1 - 0.8, e_imm + 8.0),
        (ph_cut, e_imm),
    ]
    els.append(polygon(pass_poly, fill=p2["tint"], stroke="none"))
    # Acidic corrosion domain (left-top)
    els.append(
        polygon(
            [(x0 + 0.8, y0 + 0.8), (ph_cut, y0 + 0.8), (ph_cut, e_imm), (x0 + 0.8, e_imm)],
            fill=p3["tint"],
            stroke="none",
        )
    )
    if amphoteric:
        # Alkaline soluble oxyanion corrosion strip at high pH
        els.append(
            polygon(
                [(ph_hi, e_ox + 18.0), (x1 - 0.8, e_ox + 22.0), (x1 - 0.8, e_imm + 11.0), (ph_hi, e_imm + 8.0)],
                fill=p3["tint"],
                stroke="none",
            )
        )

    # Thermodynamic phase boundary lines (vertical hydrolysis + horizontal E0 + sloped Nernstian)
    bcmds = [
        f"M {fmt(x0)} {fmt(e_imm)} L {fmt(ph_cut)} {fmt(e_imm)} L {fmt(x1)} {fmt(e_imm + 11.0)}",
        f"M {fmt(ph_cut)} {fmt(y0)} L {fmt(ph_cut)} {fmt(e_imm)}",
        f"M {fmt(ph_cut)} {fmt(e_ox + 8.0)} L {fmt(x1)} {fmt(e_ox + 22.0)}",
        f"M {fmt(x0)} {fmt(e_ox)} L {fmt(ph_cut)} {fmt(e_ox + 8.0)}",
    ]
    if amphoteric:
        bcmds.append(f"M {fmt(ph_hi)} {fmt(e_ox + 18.0)} L {fmt(ph_hi)} {fmt(e_imm + 8.0)}")
    els.append(path(" ".join(bcmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Water stability window dashed -59 mV/pH lines (O2/H2O top, H+/H2 bottom)
    els.append(line(x0 + 2.0, y0 + 15.0, x1 - 2.0, y0 + 42.0, stroke=p2["stroke"], sw=1.25, dash="4 2.5", role="detail"))
    els.append(line(x0 + 2.0, y0 + 48.0, x1 - 2.0, y0 + 75.0, stroke=p2["stroke"], sw=1.25, dash="4 2.5", role="detail"))

    # Operating point marker (pH, E)
    op_x = cl(x0 + 14.0 + ((v * 11) % 58), x0 + 8.0, x1 - 8.0)
    op_y = cl(y0 + 20.0 + ((v * 13) % 52), y0 + 10.0, y1 - 10.0)
    els.append(circle(op_x, op_y, 3.2, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
    return els


# 8. Marcus Electron-Transfer Free-Energy Parabolas
def r08_marcus_electron_transfer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    regime = cfg.get("regime", "normal")  # normal | activationless | inverted | adiabatic | inner_sphere
    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=True))

    q_r = 42.0 + (v % 5) * 1.5
    q_p = 82.0 - ((v // 5) % 5) * 1.5
    k_curv = 0.052 + (v % 6) * 0.004
    y_r0 = 76.0 - ((v // 4) % 4) * 1.8
    if regime == "normal":
        dg = 12.0 + (v % 4) * 2.8
    elif regime == "activationless":
        dg = k_curv * (q_p - q_r) ** 2 * 0.42
    elif regime == "inverted":
        dg = k_curv * (q_p - q_r) ** 2 * 0.68
    else:
        dg = 16.0 + (v % 3) * 3.0
    y_p0 = cl(y_r0 + dg * 0.45, 78.0, y1 - 6.0)
    y_r_min = cl(y_p0 - dg * 0.72, 42.0, 82.0)

    r_pts, p_pts = [], []
    for i in range(33):
        x = x0 + 4.0 + (x1 - x0 - 8.0) * i / 32.0
        yr = y_r_min - k_curv * (x - q_r) ** 2
        yp = y_p0 - k_curv * (x - q_p) ** 2
        if yr >= y0 + 3.0:
            r_pts.append((x, cl(yr, y0 + 3.0, y1 - 3.0)))
        if yp >= y0 + 3.0:
            p_pts.append((x, cl(yp, y0 + 3.0, y1 - 3.0)))

    els.append(path(smooth_d(r_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(smooth_d(p_pts), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))

    # Exact crossing point q* where yr == yp
    denom = 2.0 * k_curv * (q_p - q_r)
    q_star = (y_p0 - y_r_min + k_curv * (q_r ** 2 - q_p ** 2)) / denom
    y_star = y_r_min - k_curv * (q_star - q_r) ** 2
    q_star_c = cl(q_star, x0 + 6.0, x1 - 6.0)
    y_star_c = cl(y_star, y0 + 6.0, y1 - 6.0)

    if regime == "adiabatic":
        # Avoided crossing electronic coupling gap 2*H_AB
        els.append(circle(q_star_c, y_star_c - 4.0, 2.3, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.1, role="detail"))
        els.append(circle(q_star_c, y_star_c + 4.0, 2.3, fill=p3["base"], stroke=p3["stroke"], sw=1.1, role="detail"))
        els.append(line(q_star_c, y_star_c - 2.0, q_star_c, y_star_c + 2.0, stroke=p3["stroke"], sw=1.2, role="detail"))
    else:
        els.append(circle(q_star_c, y_star_c, 3.0, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))

    # Reorganization energy lambda (vertical arrow from product curve at q_r to reactant min)
    y_p_at_qr = cl(y_p0 - k_curv * (q_r - q_p) ** 2, y0 + 5.0, y1 - 5.0)
    els.append(line(q_r, y_r_min, q_r, y_p_at_qr, stroke=p3["stroke"], sw=1.1, dash="2.5 2", role="detail"))
    # Driving force Delta G0 bracket on right
    els.append(line(q_p + 12.0, y_r_min, q_p + 12.0, y_p0, stroke=p2["shade"], sw=1.1, role="detail"))
    els.append(line(q_r, y_r_min, q_p + 14.0, y_r_min, stroke=PG["base"], sw=0.9, dash="2 2", role="detail"))
    els.append(line(q_p, y_p0, q_p + 14.0, y_p0, stroke=PG["base"], sw=0.9, dash="2 2", role="detail"))
    # Reactant and product minima dots
    els.append(circle(q_r, y_r_min, 2.6, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    els.append(circle(q_p, y_p0, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
    return els


# 9. Operando Spectroelectrochemistry Cell (XAS / Raman / ATR-FTIR / UV-Vis)
def r09_spectroelectrochemistry(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    modality = cfg.get("modality", "raman")  # raman | xas | atr_ftir | uvvis_thin
    v_row = v // 5
    v_col = v % 5
    cell_y = 38.0 if modality == "uvvis_thin" else (46.0 + (v_row % 3) * 1.4)
    cell_h = 56.0

    # Machined PEEK / PTFE operando cell body
    els.append(rect(24.0, cell_y, 80.0, cell_h, rx=5.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.45, role="contour"))
    # Internal electrolyte chamber
    els.append(rect(34.0, cell_y + 8.0, 60.0, 38.0, rx=3.5, fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
    # Optical / X-ray window at top (quartz / polyimide / CaF2 / Si prism)
    if modality == "atr_ftir":
        # Trapezoidal Si / ZnSe ATR crystal prism inverted at top
        pw = 18.0 + v_col * 1.4
        els.append(polygon([(64.0 - pw, cell_y - 8.0), (64.0 + pw, cell_y - 8.0), (64.0 + pw * 0.65, cell_y + 9.0), (64.0 - pw * 0.65, cell_y + 9.0)], fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Evanescent internal reflection beam path
        b_y = 22.0 + v_row * 1.4
        els.append(polyline([(24.0 + v_col * 1.5, b_y), (58.0, cell_y + 8.0), (70.0, cell_y + 8.0), (104.0 - v_col * 1.5, b_y)], stroke=p3["stroke"], sw=1.45, role="contour"))
        els.append(arrow_head_poly(104.0 - v_col * 1.5, b_y, 1.0, -0.9, 4.0, p3["base"], p3["stroke"]))
    elif modality == "xas":
        # Polyimide X-ray window + grazing synchrotron X-ray incident & fluorescence detector beam
        win_w = 36.0 + v_col * 2.0
        els.append(rect(64.0 - win_w * 0.5, cell_y - 2.0, win_w, 6.0, rx=1.8, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        inc_y = 19.0 + v_row * 2.0
        els.append(path(wavy_photon_d(18.0, inc_y, 61.0, cell_y + 20.0, waves=3 + (v_col % 2), amp=2.0, head=3.5), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
        det_x = 100.0 + (v_col % 3) * 2.0
        det_y = 22.0 + v_row * 1.8
        els.append(path(arrow_d(66.0, cell_y + 20.0, det_x - 2.0, det_y + 3.0, head=3.8), fill="none", stroke=p2["stroke"], sw=1.35, dash="3.5 2", role="contour"))
        # Fluorescence SDD detector block at top-right
        els.append(polygon(rot_rect_pts(det_x + 2.0, det_y, 11.0, 8.0, -45.0), fill=PG["base"], stroke=PG["stroke"], sw=1.2, role="contour"))
    elif modality == "uvvis_thin":
        # Centered thin-layer transmission cell with quartz windows, top spectrometer cap & optical beam through mesh WE
        els.append(rect(44.0, 22.0, 40.0, 16.0, rx=3.0, fill=PG["base"], stroke=PG["stroke"], sw=1.3, role="contour"))
        els.append(rect(52.0, 26.0, 24.0, 8.0, rx=1.8, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.05, role="detail"))
        beam_y = cell_y + 25.0 + (v_col - 2) * 2.0
        els.append(rect(30.0, cell_y + 13.0, 4.5, 26.0, rx=1.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
        els.append(rect(93.5, cell_y + 13.0, 4.5, 26.0, rx=1.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
        els.append(path(arrow_d(17.0, beam_y, 110.0, beam_y, head=4.0), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
    else:
        # Confocal operando Raman objective lens above quartz window
        obj_w = 22.0 + v_col * 1.6
        els.append(rect(45.0 - v_row * 0.8, cell_y - 2.0, 38.0 + v_row * 1.6, 5.5, rx=1.6, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(64.0 - obj_w * 0.5, 18.0), (64.0 + obj_w * 0.5, 18.0), (64.0 + obj_w * 0.3, 34.0), (64.0 - obj_w * 0.3, 34.0)], fill=PG["base"], stroke=PG["stroke"], sw=1.35, role="contour"))
        # Converging laser cone to WE surface
        els.append(polygon([(59.0, 34.0), (69.0, 34.0), (64.0, cell_y + 22.0)], fill=p3["tint"], stroke=p3["stroke"], sw=1.15, role="detail"))

    # Catalyst-coated Working Electrode disk + bottom electrical contact pin
    we_w = 22.0 + v_col * 2.2
    we_y = cell_y + 22.0
    els.append(rect(64.0 - we_w * 0.5, we_y, we_w, 7.0, rx=1.6, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(60.5, we_y + 7.0, 7.0, 108.0 - (we_y + 7.0), rx=1.5, fill=PG["shade"], stroke=PG["stroke"], sw=1.25, role="contour"))
    # Side electrolyte inlet / outlet ports + RE/CE leads
    port_y = cell_y + 34.0 + (v_row % 3) * 2.0
    els.append(line(17.0, port_y, 34.0, port_y, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(94.0, port_y, 111.0, port_y, stroke=p["stroke"], sw=1.35, role="contour"))
    # Operando catalyst nanoparticles on WE surface
    n_np = 3 + ((v_col + v_row) % 5)
    np_pts = [(64.0 - we_w * 0.36 + k * (we_w * 0.72) / max(1, n_np - 1), we_y - 1.8, 1.9 + (v_row % 2) * 0.25) for k in range(n_np)]
    els.append(batch_dots(np_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    return els


# 10. Divided H-Cell Membrane Electrolyzer
def r10_h_cell_electrolyzer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mem_type = cfg.get("mem", "cem")  # cem | aem | bipolar | frit
    v_col, v_row = v % 5, v // 5
    liq_l = 44.0 + v_col * 2.4
    liq_r = 44.0 + ((v_col + v_row + 1) % 5) * 2.4
    ion_dir = 1.0 if mem_type in ("cem", "bipolar") else -1.0
    elec_h = 54.0 + v_row * 2.4

    # Twin glass H-cell chambers + horizontal flanged bridge
    els.append(rect(18.0, 32.0, 33.0, 74.0, rx=6.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(rect(77.0, 32.0, 33.0, 74.0, rx=6.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(rect(50.0, 56.0, 28.0, 26.0, rx=1.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.35, role="contour"))

    # Catholyte (left) and Anolyte (right) fills
    els.append(rect(19.5, liq_l, 30.0, 104.5 - liq_l, rx=4.5, fill=p["tint"], stroke="none"))
    els.append(rect(78.5, liq_r, 30.0, 104.5 - liq_r, rx=4.5, fill=p2["tint"], stroke="none"))
    els.append(rect(50.5, 57.5, 13.0, 23.0, rx=0.5, fill=p["tint"], stroke="none"))
    els.append(rect(64.5, 57.5, 13.0, 23.0, rx=0.5, fill=p2["tint"], stroke="none"))

    # Central ion-exchange membrane clamped between bridge flanges
    mem_col = p3["base"] if mem_type != "bipolar" else p["base"]
    mem_w = 4.6 + (v_row % 3) * 0.7
    els.append(rect(64.0 - mem_w * 0.5, 50.0, mem_w, 38.0, rx=1.4, fill=mem_col, stroke=p3["stroke"], sw=1.35, role="contour"))
    if mem_type == "bipolar":
        els.append(rect(64.0, 50.0, mem_w * 0.5, 38.0, rx=0.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Left cathode & right anode immersed rods + external DC power supply bridge
    els.append(rect(31.0, 26.0, 7.0, elec_h, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(90.0, 26.0, 7.0, elec_h, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    els.append(polyline([(34.5, 26.0), (34.5, 20.5), (93.5, 20.5), (93.5, 26.0)], stroke=PG["stroke"], sw=1.2, role="detail"))
    els.append(circle(64.0, 20.5, 3.8, fill=PG["tint"], stroke=PG["stroke"], sw=1.15, role="detail"))

    # Ion migration arrow across membrane bridge
    if ion_dir > 0:
        els.append(path(arrow_d(53.0, 69.0, 75.0, 69.0, head=3.6), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
    else:
        els.append(path(arrow_d(75.0, 69.0, 53.0, 69.0, head=3.6), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))

    # Gas evolution bubbles rising from cathode (H2/CO) and anode (O2)
    b_l = [(26.5 + (k % 2) * 3.8, 86.0 - k * 7.5 - v_row * 0.8, 1.45 + (k % 2) * 0.4) for k in range(3 + (v_col % 3))]
    b_r = [(99.0 + (k % 2) * 3.2, 86.0 - k * 8.0 - v_col * 0.7, 1.45 + (k % 2) * 0.35) for k in range(3 + (v_row % 3))]
    els.append(batch_dots(b_l, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(batch_dots(b_r, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=0.95, role="detail"))

    # Headspace gas outlet tubes
    els.append(polyline([(24.0, 32.0), (24.0, 23.0), (18.0, 23.0)], stroke=p["shade"], sw=1.15, role="detail"))
    els.append(polyline([(104.0, 32.0), (104.0, 23.0), (110.0, 23.0)], stroke=p2["shade"], sw=1.15, role="detail"))
    return els


# ===========================================================================
# SECTION II: ENERGY CONVERSION, STORAGE & ELECTROCATALYSIS (Archetypes 11-20)
# ===========================================================================

# 11. PEM Water Electrolyzer & Proton-Exchange Fuel Cell MEA Stack
def r11_pem_electrolyzer_fuel_cell(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "electrolyzer")  # electrolyzer | fuel_cell | stack_3cell | aemwe
    v_col, v_row = v % 5, v // 5
    n_ch = 3 + (v_col % 4)

    if mode == "stack_3cell":
        # Multi-cell bipolar MEA stack (3 repeating units clamped by endplates)
        ep_w = 7.0 + (v_col % 3) * 0.9
        els.append(rect(18.0, 24.0, ep_w, 80.0, rx=2.5, fill=PG["shade"], stroke=PG["stroke"], sw=1.4, role="contour"))
        els.append(rect(110.0 - ep_w, 24.0, ep_w, 80.0, rx=2.5, fill=PG["shade"], stroke=PG["stroke"], sw=1.4, role="contour"))
        for k in range(3):
            x0 = 28.0 + k * 24.5
            mem_h = 74.0 + (v_row % 3) * 1.8
            my = 64.0 - mem_h * 0.5
            els.append(rect(x0, 28.0, 6.0, 72.0, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(rect(x0 + 6.5, my, 5.5, mem_h, rx=1.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
            els.append(rect(x0 + 12.5, 28.0, 6.0, 72.0, rx=1.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
            if k < 2:
                els.append(rect(x0 + 19.5, 25.0, 4.0, 78.0, rx=0.8, fill=PG["base"], stroke=PG["stroke"], sw=1.15, role="contour"))
        # Top/bottom tie-rods & manifold arrows
        els.append(line(17.0, 21.0, 111.0, 21.0, stroke=PG["stroke"], sw=1.35, role="contour"))
        els.append(line(17.0, 107.0, 111.0, 107.0, stroke=PG["stroke"], sw=1.35, role="contour"))
        ay = 58.0 + v_col * 3.0
        els.append(path(arrow_d(34.0, ay, 94.0, ay, head=4.0), fill="none", stroke=p3["stroke"], sw=1.4, role="contour"))
        return els

    # Single detailed 7-layer MEA: Bipolar plates -> Flow channels -> GDL -> Catalyst Layers -> PEM
    mem_w = 10.5 + v_row * 1.4
    xm0 = 64.0 - mem_w * 0.5
    xm1 = 64.0 + mem_w * 0.5
    cl_w = 4.6 + (v_col % 3) * 0.7
    gdl_w = 10.0 + ((v_col + v_row) % 3) * 1.1
    # Central Proton-Exchange Membrane
    els.append(rect(xm0, 28.0, mem_w, 72.0, rx=1.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.45, role="contour"))
    # Anode & Cathode Catalyst Layers (thin dark active layers)
    els.append(rect(xm0 - cl_w, 30.0, cl_w, 68.0, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(xm1, 30.0, cl_w, 68.0, rx=1.0, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    # Porous Gas Diffusion Layers (GDL / PTL)
    els.append(rect(xm0 - cl_w - gdl_w, 30.0, gdl_w, 68.0, rx=1.4, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
    els.append(rect(xm1 + cl_w, 30.0, gdl_w, 68.0, rx=1.4, fill=p2["tint"], stroke=p2["shade"], sw=1.1, role="detail"))
    # Left & Right Bipolar Flow-Field Plates with ribbed channels
    b_l = max(21.0, xm0 - cl_w - gdl_w - 12.5)
    b_r = min(94.5, xm1 + cl_w + gdl_w)
    bp_w = 12.5
    els.append(rect(b_l, 26.0, bp_w, 76.0, rx=2.2, fill=PG["base"], stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(rect(b_r, 26.0, bp_w, 76.0, rx=2.2, fill=PG["base"], stroke=PG["stroke"], sw=1.35, role="contour"))
    # Flow channel notches on inner bipolar plate faces
    ch_cmds: List[str] = []
    for k in range(n_ch):
        cy = 34.0 + k * (60.0 / max(1, n_ch - 1))
        ch_cmds.append(f"M {fmt(b_l + 6.0)} {fmt(cy - 2.8)} L {fmt(b_l + bp_w)} {fmt(cy - 2.8)} L {fmt(b_l + bp_w)} {fmt(cy + 2.8)} L {fmt(b_l + 6.0)} {fmt(cy + 2.8)} Z")
        ch_cmds.append(f"M {fmt(b_r)} {fmt(cy - 2.8)} L {fmt(b_r + 6.5)} {fmt(cy - 2.8)} L {fmt(b_r + 6.5)} {fmt(cy + 2.8)} L {fmt(b_r)} {fmt(cy + 2.8)} Z")
    els.append(path(" ".join(ch_cmds), fill=WHITE_LUMEN, stroke=PG["stroke"], sw=0.95, role="detail"))

    # External electron circuit loop at top
    els.append(polyline([(b_l + 6.0, 26.0), (b_l + 6.0, 20.5), (b_r + 6.5, 20.5), (b_r + 6.5, 26.0)], stroke=PG["stroke"], sw=1.25, role="contour"))
    els.append(circle(64.0, 20.5, 3.8, fill=p2["tint"] if mode == "fuel_cell" else p["tint"], stroke=PG["stroke"], sw=1.15, role="detail"))

    # Proton (H+) or OH- ion transport arrows across membrane
    ion_dir = -1.0 if mode == "aemwe" else 1.0
    ion_span = 14.0 + (v_col % 3) * 3.0
    for iy in (64.0 - ion_span, 64.0, 64.0 + ion_span):
        if ion_dir > 0:
            els.append(path(arrow_d(xm0 - 2.0, iy, xm1 + 2.0, iy, head=3.2), fill="none", stroke=p3["stroke"], sw=1.25, role="detail"))
        else:
            els.append(path(arrow_d(xm1 + 2.0, iy, xm0 - 2.0, iy, head=3.2), fill="none", stroke=p3["stroke"], sw=1.25, role="detail"))
    # Inlet / outlet gas flow arrows flanking outer plates
    els.append(path(arrow_d(18.0, 38.0, 18.0, 90.0, head=3.5), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    els.append(path(arrow_d(110.0, 90.0, 110.0, 38.0, head=3.5), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    return els


# 12. Solid-Oxide Electrolyzer / Fuel Cell (SOEC / SOFC)
def r12_soec_sofc_ceramic(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    geom = cfg.get("geom", "planar")  # planar | tubular | reversible
    is_soec = bool(cfg.get("soec", v % 2 == 0))
    v_col, v_row = v % 5, v // 5

    if geom == "tubular":
        # Concentric tubular SOFC/SOEC cross-section: inner fuel channel -> Ni-YSZ -> dense YSZ -> LSCF air electrode
        cx, cy = 64.0, 64.0
        r_out = 37.5 + v_col * 0.9
        r_ysz = 28.0 + (v_row % 4) * 0.9
        r_an = 19.5 + (v_col % 3) * 0.9
        r_in = 11.0 + (v_row % 3) * 0.8
        els.append(circle(cx, cy, r_out, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, r_ysz, fill=p3["base"], stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, r_an, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, cy, r_in, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.2, role="detail"))
        # Radial O2- ion transport arrows across dense ceramic ring
        for k in range(6):
            ang = math.radians(k * 60.0 + v * 7.0)
            r0, r1 = (r_an + 1.5, r_ysz - 1.5) if is_soec else (r_ysz - 1.5, r_an + 1.5)
            els.append(path(arrow_d(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang), cx + r1 * math.cos(ang), cy + r1 * math.sin(ang), head=2.8), fill="none", stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        # Outer thermal glow wave ticks (700-900 C operation)
        w_cmds = []
        for k in range(4):
            a = math.radians(45.0 + k * 90.0)
            wx, wy = cx + (r_out + 5.0) * math.cos(a), cy + (r_out + 5.0) * math.sin(a)
            w_cmds.append(f"M {fmt(wx - 2.2)} {fmt(wy - 2.2)} Q {fmt(wx)} {fmt(wy + 2.5)} {fmt(wx + 2.2)} {fmt(wy - 2.2)}")
        els.append(path(" ".join(w_cmds), fill="none", stroke=P["terracotta"]["stroke"], sw=1.15, role="detail"))
        return els

    # Planar ceramic trilayer cell: Porous Fuel Electrode | Dense YSZ Ceramic | Porous Air Electrode
    ym = 64.0 + (v_row - 2) * 1.8
    ysz_h = 11.5 + v_col * 1.2
    el_h = 16.5 + (v_row % 3) * 1.2
    # Dense YSZ electrolyte slab (middle horizontal ceramic bar)
    els.append(rect(20.0, ym - ysz_h * 0.5, 88.0, ysz_h, rx=2.0, fill=p3["base"], stroke=p3["stroke"], sw=1.45, role="contour"))
    # Top porous Ni-YSZ fuel electrode (with granular cermet pores)
    els.append(rect(20.0, ym - ysz_h * 0.5 - el_h, 88.0, el_h, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Bottom porous LSM/LSCF air electrode
    els.append(rect(20.0, ym + ysz_h * 0.5, 88.0, el_h, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    # Porous ceramic grain dots inside both electrodes
    n_gr = 6 + (v_col % 3)
    top_grains = [(27.0 + k * (74.0 / max(1, n_gr - 1)), ym - ysz_h * 0.5 - el_h * 0.5 + ((k + v_row) % 2) * 3.4 - 1.7, 2.2) for k in range(n_gr)]
    bot_grains = [(27.0 + k * (74.0 / max(1, n_gr - 1)), ym + ysz_h * 0.5 + el_h * 0.5 + ((k + v_col) % 2) * 3.4 - 1.7, 2.2) for k in range(n_gr)]
    els.append(batch_dots(top_grains, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(batch_dots(bot_grains, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))

    # O2- oxide ion vertical migration arrows through YSZ
    ox_span = 22.0 + (v_row % 3) * 3.5
    for ox in (64.0 - ox_span, 64.0, 64.0 + ox_span):
        if is_soec:
            els.append(path(arrow_d(ox, ym - ysz_h * 0.5 - 3.0, ox, ym + ysz_h * 0.5 + 3.0, head=3.2), fill="none", stroke=WHITE_LUMEN, sw=1.3, role="detail"))
        else:
            els.append(path(arrow_d(ox, ym + ysz_h * 0.5 + 3.0, ox, ym - ysz_h * 0.5 - 3.0, head=3.2), fill="none", stroke=WHITE_LUMEN, sw=1.3, role="detail"))

    # Top fuel/steam & bottom air flow streams + high-temp thermal ripples
    els.append(path(arrow_d(22.0, 24.0, 104.0, 24.0, head=3.8), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    els.append(path(arrow_d(104.0, 102.0, 22.0, 102.0, head=3.8), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    # High-temperature heat waves below bottom flow
    hcmds = [
        f"M {fmt(34 + k * 24)} 109 Q {fmt(39 + k * 24)} 105 {fmt(44 + k * 24)} 109 Q {fmt(49 + k * 24)} 112 {fmt(54 + k * 24)} 109"
        for k in range(3)
    ]
    els.append(path(" ".join(hcmds), fill="none", stroke=P["terracotta"]["stroke"], sw=1.1, role="detail"))
    return els


# 13. CO2 Electroreduction (CO2RR) Gas Diffusion Electrode (GDE) Triple-Phase Boundary
def r13_co2rr_gde_triple_phase(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    product = cfg.get("product", "c2h4")  # co | hcooh | c2h4 | ch4 | etoh | tandem
    flood_x = 64.0 + ((v % 5) - 2) * 3.0

    # Left: CO2 gas plenum & hydrophobic PTFE/carbon fiber GDL backing
    els.append(rect(18.0, 22.0, 24.0, 84.0, rx=3.0, fill=PG["tint"], stroke=PG["stroke"], sw=1.35, role="contour"))
    # Carbon fiber woven crosshatch inside GDL
    fib = []
    for k in range(5):
        fy = 30.0 + k * 16.0
        fib.append(f"M 20 {fmt(fy)} L 40 {fmt(fy + 8.0)} M 20 {fmt(fy + 8.0)} L 40 {fmt(fy)}")
    els.append(path(" ".join(fib), fill="none", stroke=PG["shade"], sw=0.95, role="detail"))

    # Middle: Microporous catalyst layer (Cu/Ag/Sn/Bi nanoparticles)
    els.append(rect(42.0, 22.0, 22.0, 84.0, rx=1.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))

    # Right: Liquid alkaline/neutral electrolyte with curved meniscus wetting catalyst boundary
    men_d = (
        f"M {fmt(flood_x)} 22 L 110 22 L 110 106 L {fmt(flood_x)} 106 "
        f"Q {fmt(flood_x - 6.0)} 85 {fmt(flood_x + 2.0)} 64 "
        f"Q {fmt(flood_x - 6.0)} 43 {fmt(flood_x)} 22 Z"
    )
    els.append(path(men_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Catalyst nanoparticles straddling the triple-phase boundary (gas + solid + liquid)
    n_cat = 5 + (v % 3)
    cat_pts = [(flood_x - 3.5 + ((k % 2) * 3.5), 31.0 + k * (66.0 / max(1, n_cat - 1)), 4.6 - (v % 2) * 0.4) for k in range(n_cat)]
    els.append(batch_dots(cat_pts, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
    if product == "tandem":
        # Secondary Ag/Cu tandem cocatalyst nanoparticles nested alongside primary sites
        co_pts = [(flood_x - 9.5, 39.0 + k * 16.0, 3.0) for k in range(4)]
        els.append(batch_dots(co_pts, fill=p3["base"], stroke=p3["stroke"], sw=1.05, role="detail"))

    # Highlighted Triple-Phase Boundary (TPB) zoomed reaction ring
    tpb_y = 64.0 + ((v % 3) - 1) * 8.0
    els.append(circle(flood_x, tpb_y, 9.5, fill="none", stroke=p3["stroke"], sw=1.25, role="contour"))

    # CO2 gas inflow arrows from left gas chamber into TPB
    for gy in (40.0, 64.0, 88.0):
        els.append(path(arrow_d(20.0, gy, flood_x - 10.0, gy, head=3.2), fill="none", stroke=PG["stroke"], sw=1.2, role="detail"))

    # C1 / C2+ product bubbles & OH-/H+ electrolyte ions emerging into right compartment
    if product in ("c2h4", "etoh"):
        # Paired C-C coupled dimer product glyphs
        for k in range(3):
            by = 38.0 + k * 24.0
            bx = 84.0 + (k % 2) * 6.0
            els.append(line(bx - 3.2, by, bx + 3.2, by, stroke=p3["stroke"], sw=1.4, role="contour"))
            els.append(batch_dots([(bx - 3.8, by, 2.5), (bx + 3.8, by, 2.5)], fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    else:
        bpts = [(82.0 + (k % 3) * 8.5, 34.0 + k * 12.5, 2.2 + (k % 2) * 0.7) for k in range(5)]
        els.append(batch_dots(bpts, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.05, role="detail"))
    return els


# 14. Lithium-Ion Intercalation Cathode / Anode & Mosaic SEI Layer
def r14_li_ion_intercalation_sei(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = cfg.get("state", "charging")  # charging | discharging | sei_growth | olivine_lfp | silicon_anode
    v_col, v_row = v % 5, v // 5
    n_layers = 4 + (v_col % 3)

    # Left current collector (Cu) + Graphite layered anode
    els.append(rect(18.0, 26.0, 5.0, 76.0, rx=1.2, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.2, role="contour"))
    # Right current collector (Al) + Layered oxide cathode (NMC/LCO)
    els.append(rect(105.0, 26.0, 5.0, 76.0, rx=1.2, fill=PG["base"], stroke=PG["stroke"], sw=1.2, role="contour"))

    # Layered graphene sheets on anode (left x=23..47)
    an_cmds = []
    for k in range(n_layers):
        ly = 33.0 + (v_row % 3) * 1.2 + k * (58.0 / max(1, n_layers - 1))
        an_cmds.append(f"M 24 {fmt(ly)} L 46 {fmt(ly)}")
        if state == "silicon_anode":
            an_cmds.append(f"M 27 {fmt(ly - 2.0)} L 43 {fmt(ly + 2.0)}")
    els.append(path(" ".join(an_cmds), fill="none", stroke=PG["stroke"], sw=1.5, role="contour"))

    # Mosaic Solid Electrolyte Interphase (SEI) passivation crust on anode surface (x=47..53)
    sei_w = 4.6 + (3.2 if state == "sei_growth" else 0.0) + v_col * 0.65
    sei_pts = [(47.0, 28.0)]
    for k in range(7):
        sy = 28.0 + k * 12.0
        sei_pts.append((47.0 + sei_w + (1.8 if (k + v_row) % 2 == 0 else -1.1), sy))
    sei_pts.append((47.0, 100.0))
    els.append(polygon(sei_pts, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))

    # Central porous polymer separator (x=61..67)
    sep_x = 61.0 + (v_row % 3) * 0.8
    els.append(rect(sep_x, 26.0, 5.0, 76.0, rx=1.2, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.1, role="detail"))
    els.append(line(sep_x + 2.5, 29.0, sep_x + 2.5, 99.0, stroke=PG["base"], sw=1.0, dash="3 2.5", role="detail"))

    # Cathode intercalation host blocks (right x=79..104)
    if state == "olivine_lfp":
        # Olivine 1D channel rectangular polyhedra
        for k in range(3):
            cy = 31.0 + (v_row % 3) * 1.2 + k * 23.0
            els.append(rect(79.0, cy, 25.0, 13.5 + (v_col % 3) * 0.8, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    else:
        # Layered transition-metal oxide MO2 slabs
        for k in range(n_layers):
            ly = 30.0 + (v_row % 3) * 1.2 + k * (56.0 / max(1, n_layers - 1))
            els.append(rect(79.0, ly, 25.0, 5.5, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))

    # Intercalated Li+ ions in anode/cathode galleries + migrating ions across separator
    li_pts: List[Tuple[float, float, float]] = []
    if state == "charging":
        for k in range(min(4, n_layers - 1)):
            ly = 33.0 + (v_row % 3) * 1.2 + (k + 0.5) * (58.0 / max(1, n_layers - 1))
            li_pts.append((30.0 + (v_col % 3) * 1.2, ly, 2.3))
            li_pts.append((40.0 + (v_row % 2) * 1.2, ly, 2.3))
        li_pts.extend([(57.0, 46.0 + v_col * 1.4, 2.5), (71.5, 74.0 + v_row * 1.4, 2.5)])
        els.append(path(arrow_d(76.0, 46.0 + v_col * 1.4, 52.0, 46.0 + v_col * 1.4, head=3.4), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path(arrow_d(76.0, 74.0 + v_row * 1.4, 52.0, 74.0 + v_row * 1.4, head=3.4), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    else:
        for k in range(min(4, n_layers - 1)):
            ly = 33.0 + (v_row % 3) * 1.2 + (k + 0.5) * (56.0 / max(1, n_layers - 1))
            li_pts.append((85.5 + (v_col % 3) * 1.0, ly + 1.5, 2.3))
            li_pts.append((96.0 + (v_row % 2) * 1.0, ly + 1.5, 2.3))
        ay = 60.0 + v_col * 2.0
        li_pts.extend([(56.5, ay, 2.5), (71.5, ay, 2.5)])
        els.append(path(arrow_d(52.0, ay, 76.0, ay, head=3.4), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots(li_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # External electron circuit at top
    els.append(polyline([(20.5, 26.0), (20.5, 20.5), (107.5, 20.5), (107.5, 26.0)], stroke=PG["stroke"], sw=1.2, role="detail"))
    els.append(circle(64.0, 20.5, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


# 15. Solid-State Electrolyte & Lithium Dendrite Suppression
def r15_solid_state_dendrite(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "suppressed")  # suppressed | unmitigated | grain_boundary | interlayer | polymer_ceramic
    v_col, v_row = v % 5, v // 5
    # Bottom Li metal anode foil (y=88..108)
    els.append(rect(18.0, 88.0, 92.0, 19.0, rx=3.0, fill=PG["base"], stroke=PG["stroke"], sw=1.45, role="contour"))
    # Top composite cathode (y=19..34)
    els.append(rect(18.0, 19.0, 92.0, 15.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Central dense ceramic/sulfide solid electrolyte slab (y=34..88)
    els.append(rect(18.0, 34.0, 92.0, 54.0, rx=1.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Ceramic Voronoi-like polycrystal grain boundaries inside solid electrolyte
    gb_shift = (v_col - 2) * 2.4
    gb_y1 = 52.0 + v_row * 1.6
    gb_y2 = 70.0 + (v_col % 3) * 1.5
    gb_cmds = [
        f"M 38 34 L {fmt(42 + gb_shift)} {fmt(gb_y1)} L 34 {fmt(gb_y2)} L 40 88",
        f"M 66 34 L {fmt(62 - gb_shift * 0.5)} {fmt(gb_y1 + 4)} L 70 {fmt(gb_y2 + 2)} L 64 88",
        f"M 90 34 L 86 {fmt(gb_y1 + 2)} L 94 {fmt(gb_y2)} L 88 88",
        f"M 18 {fmt(gb_y1)} L {fmt(42 + gb_shift)} {fmt(gb_y1)} L {fmt(62 - gb_shift * 0.5)} {fmt(gb_y1 + 4)} L 86 {fmt(gb_y1 + 2)} L 110 {fmt(gb_y1 + 4)}",
        f"M 18 {fmt(gb_y2)} L 34 {fmt(gb_y2)} L 70 {fmt(gb_y2 + 2)} L 94 {fmt(gb_y2)} L 110 {fmt(gb_y2 + 1)}",
    ]
    els.append(path(" ".join(gb_cmds), fill="none", stroke=p2["shade"], sw=1.0, role="detail"))

    if mode == "unmitigated":
        # Branched Li dendrite piercing through grain boundaries toward cathode
        t1y = 38.0 + v_col * 1.5
        t2y = 41.0 + v_row * 1.6
        dend = [
            f"M 40 88 L 36 {fmt(gb_y2 + 1)} L 43 {fmt(gb_y1 + 2)} L 39 {fmt(t1y)}",
            f"M 36 {fmt(gb_y2 + 1)} L 28 {fmt(gb_y2 - 7)} M 43 {fmt(gb_y1 + 2)} L 52 {fmt(gb_y1 - 6)}",
            f"M 64 88 L 69 {fmt(gb_y2 + 1)} L 62 {fmt(gb_y1 + 3)} L 67 {fmt(t2y)}",
            f"M 69 {fmt(gb_y2 + 1)} L 78 {fmt(gb_y2 - 6)}",
        ]
        els.append(path(" ".join(dend), fill="none", stroke=p3["stroke"], sw=1.6, role="contour"))
        els.append(circle(39.0, t1y, 2.5, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
        els.append(circle(67.0, t2y, 2.5, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
        els.append(path(arrow_d(96.0, 42.0, 96.0, 78.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.2, dash="3 2", role="detail"))
        els.append(line(24.0, 98.0, 104.0, 98.0, stroke=PG["tint"], sw=1.0, role="detail"))
    else:
        # Engineered lithiophilic protective interlayer (Ag-C / Li3N / Al2O3) at Li|SE interface
        il_h = 6.5 + v_col * 0.9 + (v_row % 2) * 0.6
        els.append(rect(18.0, 88.0 - il_h, 92.0, il_h, rx=1.2, fill=p3["base"], stroke=p3["stroke"], sw=1.3, role="contour"))
        # Uniform planar Li+ flux arrows + flattened suppressed nucleation bumps
        n_fl = 3 + (v_row % 3)
        for k in range(n_fl):
            fx = 28.0 + k * (72.0 / max(1, n_fl - 1))
            els.append(path(arrow_d(fx, 40.0, fx, 78.0 - il_h, head=3.2), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        if mode == "polymer_ceramic":
            # Dispersed ceramic filler particles inside polymer-ceramic hybrid matrix
            fpts = [(26.0 + k * 14.0 + (v_col % 3) * 1.2, 44.0 + ((k + v_row) % 2) * 15.0, 3.2) for k in range(6)]
            els.append(batch_dots(fpts, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        else:
            # Flat uniform Li plating band below interlayer
            els.append(rect(22.0, 88.0, 84.0, 4.5 + (v_col % 3) * 0.8, rx=1.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.0, role="detail"))
    return els


# 16. Redox Flow Battery (RFB) Dual-Tank Stack
def r16_redox_flow_battery(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    v_col, v_row = v % 5, v // 5
    soc_l = 0.22 + v_col * 0.14
    soc_r = 0.22 + ((v_col + v_row + 1) % 5) * 0.14
    tank_w = 24.0
    tank_h = 46.0
    ty0 = 56.0
    # Left anolyte tank & right catholyte tank
    els.append(rect(18.0, ty0, tank_w, tank_h, rx=4.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.4, role="contour"))
    els.append(rect(86.0, ty0, tank_w, tank_h, rx=4.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.4, role="contour"))
    fl_l = 16.0 + soc_l * 22.0
    fl_r = 16.0 + soc_r * 22.0
    els.append(rect(19.5, ty0 + tank_h - fl_l, tank_w - 3.0, fl_l - 1.5, rx=3.0, fill=p["tint"], stroke="none"))
    els.append(rect(87.5, ty0 + tank_h - fl_r, tank_w - 3.0, fl_r - 1.5, rx=3.0, fill=p2["tint"], stroke="none"))
    els.append(line(19.5, ty0 + tank_h - fl_l, 40.5, ty0 + tank_h - fl_l, stroke=p["base"], sw=1.1, role="detail"))
    els.append(line(87.5, ty0 + tank_h - fl_r, 108.5, ty0 + tank_h - fl_r, stroke=p2["base"], sw=1.1, role="detail"))

    # Central electrochemical membrane stack (x=50..78, y=26..66)
    st_h = 36.0 + v_row * 1.8
    els.append(rect(50.0, 26.0, 28.0, st_h, rx=3.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(rect(52.0, 28.0, 10.0, st_h - 4.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(rect(66.0, 28.0, 10.0, st_h - 4.0, rx=1.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
    els.append(rect(62.2, 26.5, 3.6, st_h - 1.0, rx=0.8, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))

    # Left & Right circulation loops with pumps
    ret_y = 50.0 + (v_row % 3) * 2.5
    els.append(polyline([(25.0, ty0), (25.0, 34.0), (50.0, 34.0)], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polyline([(50.0, ret_y), (35.0, ret_y), (35.0, ty0)], stroke=p["shade"], sw=1.2, role="detail"))
    els.append(polyline([(103.0, ty0), (103.0, 34.0), (78.0, 34.0)], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(polyline([(78.0, ret_y), (93.0, ret_y), (93.0, ty0)], stroke=p2["shade"], sw=1.2, role="detail"))

    # Circulation pump circles on intake lines
    py_p = 42.0 + (v_col % 3) * 2.0
    els.append(circle(25.0, py_p, 4.6, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(polygon([(23.5, py_p - 2.5), (27.5, py_p), (23.5, py_p + 2.5)], fill=p["base"], stroke="none"))
    els.append(circle(103.0, py_p, 4.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
    els.append(polygon([(104.5, py_p - 2.5), (100.5, py_p), (104.5, py_p + 2.5)], fill=p2["base"], stroke="none"))

    # External power bus at top + ion crossover arrow
    els.append(polyline([(57.0, 26.0), (57.0, 18.5), (71.0, 18.5), (71.0, 26.0)], stroke=PG["stroke"], sw=1.25, role="detail"))
    ay = 26.0 + st_h * 0.5
    if v_row % 2 == 0:
        els.append(path(arrow_d(56.0, ay, 72.0, ay, head=3.2), fill="none", stroke=WHITE_LUMEN, sw=1.3, role="detail"))
    else:
        els.append(path(arrow_d(72.0, ay, 56.0, ay, head=3.2), fill="none", stroke=WHITE_LUMEN, sw=1.3, role="detail"))
    # Redox species dots inside tanks
    n_dots = 3 + (v_col % 3)
    d_l = [(24.0 + (k % 2) * 8.0 + (k // 2) * 2.0, 96.0 - k * 4.5, 1.9) for k in range(n_dots)]
    d_r = [(93.0 + (k % 2) * 8.0 + (k // 2) * 1.5, 96.0 - k * 4.5, 1.9) for k in range(3 + (v_row % 3))]
    els.append(batch_dots(d_l, fill=p["base"], stroke=p["stroke"], sw=0.85))
    els.append(batch_dots(d_r, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    return els


# 17. Supercapacitor Electric Double-Layer (EDLC / Stern-Gouy-Chapman)
def r17_edlc_supercapacitor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "stern_profile")  # stern_profile | nanopore | symmetric_cell | pseudocap
    v_col, v_row = v % 5, v // 5
    if mode == "nanopore":
        # Sub-nanometer porous carbon slit pore with desolvated counter-ions entering confined pore
        els.append(rect(18.0, 22.0, 92.0, 20.0, rx=3.5, fill=PG["base"], stroke=PG["stroke"], sw=1.45, role="contour"))
        els.append(rect(18.0, 86.0, 92.0, 20.0, rx=3.5, fill=PG["base"], stroke=PG["stroke"], sw=1.45, role="contour"))
        # Slit pore throat narrowing toward right
        throat_y = 46.0 + v_col * 1.4
        px0 = 44.0 + v_row * 1.8
        els.append(rect(px0, 42.0, 110.0 - px0, throat_y - 42.0, rx=1.5, fill=PG["shade"], stroke=PG["stroke"], sw=1.2, role="contour"))
        els.append(rect(px0, 128.0 - throat_y, 110.0 - px0, throat_y - 42.0, rx=1.5, fill=PG["shade"], stroke=PG["stroke"], sw=1.2, role="contour"))
        # Solvated ion outside pore (left) with hydration shell ring
        els.append(circle(30.0, 64.0, 9.5 + (v_row % 3) * 0.8, fill=p["tint"], stroke=p["base"], sw=1.1, role="detail"))
        els.append(circle(30.0, 64.0, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Partially & fully desolvated counter-ions lined single-file inside micropore
        n_in = 3 + ((v_col + v_row) % 3)
        in_ions = [(px0 + 10.0 + k * ((96.0 - px0) / max(1, n_in - 1)), 64.0 + ((k % 2) - 0.5) * 3.0, 4.1 - (v_col % 2) * 0.4) for k in range(n_in)]
        els.append(batch_dots(in_ions, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(40.5, 64.0, px0 + 4.0, 64.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.25, role="detail"))
        return els

    # Stern-Gouy-Chapman Electrical Double Layer + Potential Decay Curve psi(x)
    elec_x = 29.0 + (v_row % 3) * 1.0
    ihp_x = elec_x + 10.0 + v_col * 1.2
    ohp_x = ihp_x + 12.0 + (v_row % 4) * 1.4
    # Polarized electrode slab (left)
    els.append(rect(18.0, 20.0, elec_x - 18.0, 88.0, rx=2.5, fill=PG["base"], stroke=PG["stroke"], sw=1.45, role="contour"))
    # Helmholtz (Stern) compact zone + Gouy-Chapman diffuse zone shading
    els.append(rect(elec_x, 20.0, ohp_x - elec_x, 54.0, rx=0.5, fill=p["tint"], stroke="none"))
    els.append(rect(ohp_x, 20.0, 110.0 - ohp_x, 54.0, rx=0.5, fill=p2["tint"], stroke="none"))
    # Vertical IHP & OHP dashed planes
    els.append(line(ihp_x, 20.0, ihp_x, 108.0, stroke=p["shade"], sw=1.0, dash="2.5 2", role="detail"))
    els.append(line(ohp_x, 20.0, ohp_x, 108.0, stroke=p2["shade"], sw=1.0, dash="3 2", role="detail"))

    # Compact Stern layer counter-ions with solvation rings along OHP
    n_stern = 4 + (v_col % 3)
    s_centers = [(ohp_x - 3.5, 26.0 + k * (41.0 / max(1, n_stern - 1)), 4.4) for k in range(n_stern)]
    s_cores = [(cx, cy, 2.2) for cx, cy, _ in s_centers]
    els.append(batch_dots(s_centers, fill=WHITE_LUMEN, stroke=p["base"], sw=0.95, role="detail"))
    els.append(batch_dots(s_cores, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))

    # Diffuse Gouy-Chapman cloud of mixed counter-ions & co-ions
    diff_pos = [(ohp_x + 10.0 + v_row, 29.0, 2.4), (ohp_x + 21.0, 44.0 + v_col, 2.4), (ohp_x + 14.0, 61.0, 2.4), (ohp_x + 34.0, 38.0, 2.4)]
    diff_neg = [(ohp_x + 26.0, 28.0 + v_row, 2.1), (ohp_x + 32.0, 56.0, 2.1), (ohp_x + 41.0, 48.0, 2.1)]
    els.append(batch_dots(diff_pos, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(batch_dots(diff_neg, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))

    # Bottom potential decay profile psi(x): linear drop across Stern layer -> exponential decay in diffuse layer
    els.append(polyline([(elec_x, 78.0), (elec_x, 108.0), (110.0, 108.0)], stroke=PG["stroke"], sw=1.25, role="contour"))
    psi_pts = [(elec_x, 81.0), (ohp_x, 90.0 + v_col * 1.4)]
    decay = 0.28 + v_row * 0.045
    for k in range(1, 10):
        ux = ohp_x + (108.0 - ohp_x) * k / 9.0
        uy = 107.0 - (107.0 - psi_pts[1][1]) * math.exp(-decay * k)
        psi_pts.append((ux, uy))
    els.append(path(smooth_d(psi_pts), fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
    els.append(circle(ohp_x, psi_pts[1][1], 2.4, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    return els


# 18. Electrocatalytic Nitrogen Reduction (NRR) & Haber-Bosch Surface Dissociation
def r18_nrr_haber_bosch(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pathway = cfg.get("pathway", "distal")  # distal | alternating | dissociative | enzymatic | mvk
    v_col, v_row = v % 5, v // 5
    # Stepped transition-metal crystal slab (Fe/Ru/Mo B5 step site)
    slab_y = 80.0 + (v_row % 4) * 1.4
    els.append(rect(18.0, slab_y, 92.0, 107.0 - slab_y, rx=3.0, fill=PG["tint"], stroke=PG["stroke"], sw=1.4, role="contour"))
    # Top terrace step atoms
    step_atoms = [(26.0 + k * 11.0, slab_y, 4.6) for k in range(8)]
    if pathway == "dissociative":
        # B5 raised step terrace on right for Haber-Bosch N2 cleavage
        step_atoms.extend([(70.0 + k * 11.0, slab_y - 8.5, 4.6) for k in range(4)])
    els.append(batch_dots(step_atoms, fill=PG["base"], stroke=PG["stroke"], sw=1.1, role="contour"))

    # Active adsorption complex across 3 reaction progression stations (left -> center -> right)
    if pathway == "dissociative":
        # Left: intact N2 approaching; Center: stretched transition-state N...N on B5 step; Right: dissociated 2*N + NH3 desorbing
        n2_y = 39.0 + v_col * 1.8
        els.append(line(32.0, n2_y, 42.0, n2_y, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(batch_dots([(32.0, n2_y, 3.8), (42.0, n2_y, 3.8)], fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(line(58.0, slab_y - 15.0, 72.0, slab_y - 20.0, stroke=p["stroke"], sw=1.2, dash="2.5 2", role="detail"))
        els.append(batch_dots([(58.0, slab_y - 15.0, 3.8), (72.0, slab_y - 20.0, 3.8)], fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Desorbing NH3 tripod at top-right
        nh_y = 32.0 + (v_row % 3) * 2.0
        els.append(circle(94.0, nh_y, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(batch_dots([(88.0, nh_y + 6.0, 2.2), (94.0, nh_y + 8.0, 2.2), (100.0, nh_y + 6.0, 2.2)], fill=p3["tint"], stroke=p3["stroke"], sw=0.95))
        els.append(path(arrow_d(88.0, slab_y - 22.0, 93.0, nh_y + 10.0, head=3.2), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    elif pathway == "enzymatic":
        # Side-on horizontal *N2 bridging two surface metal centers
        bx = 54.0 + v_col * 1.4
        by = slab_y - 15.0
        els.append(line(bx, by, bx + 16.0, by, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(bx, by, bx + 2.0, slab_y - 4.0, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(bx + 16.0, by, bx + 14.0, slab_y - 4.0, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(batch_dots([(bx, by, 4.2), (bx + 16.0, by, 4.2)], fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(batch_dots([(bx - 4.0, by - 11.0, 2.3), (bx + 20.0, by - 11.0, 2.3)], fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        els.append(path(arrow_d(30.0, 42.0 + v_row * 1.6, bx - 4.0, by - 7.0, head=3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(path(arrow_d(bx + 20.0, by - 7.0, 98.0, 36.0 + v_col * 1.4, head=3.2), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    else:
        # End-on vertical *N=N -> *N-NH2 -> NH3 sequential PCET stations
        stem_h = 15.0 + (v_col % 3) * 1.6
        for k, sx in enumerate((34.0, 64.0, 94.0)):
            # Vertical N-N or N-H bond stem anchored to slab
            ny_bot = slab_y - stem_h
            els.append(line(sx, slab_y - 4.0, sx, ny_bot, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(sx, ny_bot, 3.9, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            if k < 2:
                ny_top = ny_bot - 15.0
                els.append(line(sx, ny_bot - 4.0, sx, ny_top, stroke=p["stroke"], sw=1.45, role="contour"))
                els.append(circle(sx, ny_top, 3.9, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
                if k == 1:
                    # Protonated distal/alternating H atoms
                    h_y = (ny_top - 7.0) if pathway == "distal" else (ny_bot - 7.0)
                    els.append(batch_dots([(sx - 6.0, h_y, 2.2), (sx + 6.0, h_y, 2.2)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
            else:
                # Liberated NH3 product rising upward
                nh_y = 33.0 + v_col * 1.4
                els.append(circle(sx, nh_y, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
                els.append(batch_dots([(sx - 5.5, nh_y + 6.0, 2.1), (sx, nh_y + 8.0, 2.1), (sx + 5.5, nh_y + 6.0, 2.1)], fill=p3["base"], stroke=p3["stroke"], sw=0.85))
                els.append(path(arrow_d(sx, ny_bot - 6.0, sx, nh_y + 10.0, head=3.0), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        # Sequential PCET horizontal progression arrows
        arr_y = slab_y - stem_h - 8.0
        els.append(path(arrow_d(43.0, arr_y, 55.0, arr_y, head=3.0), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
        els.append(path(arrow_d(73.0, arr_y, 85.0, arr_y, head=3.0), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))

    # Proton-electron feed curve at top-left
    els.append(path(arrow_d(22.0 + v_col * 2.8, 21.0 + v_row * 1.2, 46.0 + v_row * 1.2, 34.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.15, dash="3 2", role="detail"))
    return els


# 19. Dye-Sensitized (DSSC) & Perovskite Solar Cell Layered Band Alignment
def r19_solar_cell_band_alignment(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    arch = cfg.get("arch", "perovskite_nip")  # perovskite_nip | perovskite_pin | dssc | tandem
    v_col, v_row = v % 5, v // 5
    # 5 vertical device band columns: FTO | ETL | Absorber | HTL | Metal Contact
    dx_abs = (v_row - 2) * 1.6
    xs = [18.0, 29.0, 47.0 + dx_abs, 75.0 - dx_abs, 93.0, 109.0]
    # Vertical background column guides
    els.append(rect(xs[0], 22.0, xs[1] - xs[0], 84.0, rx=1.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.2, role="contour"))
    els.append(rect(xs[4], 22.0, xs[5] - xs[4], 84.0, rx=1.5, fill=PG["base"], stroke=PG["stroke"], sw=1.2, role="contour"))

    # Staggered energy band blocks (CB/LUMO top, VB/HOMO bottom)
    shift = v_col * 1.7
    gap_d = (v_row % 3) * 1.6
    if arch == "perovskite_pin":
        # Inverted p-i-n band cascade (holes go left, electrons go right)
        cb_ys = [36.0 + shift, 30.0 + shift - gap_d, 44.0 + shift]
        vb_ys = [78.0 - shift, 84.0 - shift + gap_d, 92.0 - shift]
    elif arch == "tandem":
        # Dual-junction tandem absorber (wide-gap top + narrow-gap bottom)
        cb_ys = [42.0 + shift, 31.0 + shift - gap_d, 46.0 + shift]
        vb_ys = [84.0 - shift, 74.0 - shift + gap_d, 88.0 - shift]
    else:
        # Standard n-i-p perovskite or DSSC cascade (e- flows left to ETL, h+ flows right to HTL)
        cb_ys = [46.0 + shift, 34.0 + shift - gap_d, 28.0 + shift]
        vb_ys = [90.0 - shift, 80.0 - shift + gap_d, 70.0 - shift]

    # ETL, Absorber, HTL band gap rectangles
    cols = [(p2["tint"], p2["stroke"]), (p["tint"], p["stroke"]), (p3["tint"], p3["stroke"])]
    for i in range(3):
        bx = xs[i + 1] + 1.5
        bw = xs[i + 2] - xs[i + 1] - 3.0
        els.append(rect(bx, cb_ys[i], bw, vb_ys[i] - cb_ys[i], rx=2.0, fill=cols[i][0], stroke=cols[i][1], sw=1.35, role="contour"))
        # Bold CB and VB band edges
        els.append(line(bx, cb_ys[i], bx + bw, cb_ys[i], stroke=cols[i][1], sw=1.55, role="contour"))
        els.append(line(bx, vb_ys[i], bx + bw, vb_ys[i], stroke=cols[i][1], sw=1.55, role="contour"))

    # Incident solar photon wavy arrows entering absorber from top-left
    els.append(path(wavy_photon_d(34.0, 17.5, 58.0, 32.0, waves=3, amp=2.0, head=3.2), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.3, role="contour"))
    # Vertical photoexcitation arrow inside absorber (VB -> CB)
    ax_mid = 61.0
    els.append(path(arrow_d(ax_mid, vb_ys[1] - 3.0, ax_mid, cb_ys[1] + 3.0, head=3.5), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))

    # Separated electron (solid dot) & hole (open ring) extraction cascade arrows
    e_y = cb_ys[1] + 4.0
    h_y = vb_ys[1] - 4.0
    els.append(circle(ax_mid, e_y, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
    els.append(circle(ax_mid, h_y, 2.8, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.2, role="detail"))
    if arch == "perovskite_pin":
        els.append(path(arrow_d(ax_mid + 3.0, e_y, xs[4] - 2.0, cb_ys[2] + 4.0, head=3.2), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
        els.append(path(arrow_d(ax_mid - 3.0, h_y, xs[1] + 2.0, vb_ys[0] - 4.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.3, role="detail"))
    else:
        els.append(path(arrow_d(ax_mid - 3.0, e_y, xs[1] + 2.0, cb_ys[0] + 4.0, head=3.2), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
        els.append(path(arrow_d(ax_mid + 3.0, h_y, xs[4] - 2.0, vb_ys[2] - 4.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.3, role="detail"))

    if arch == "dssc":
        # Dye monolayer dots anchored at ETL/absorber interface
        dpts = [(47.0, 42.0 + k * 10.0, 2.4) for k in range(4)]
        els.append(batch_dots(dpts, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
    return els


# 20. Photocatalytic Z-Scheme & Semiconductor Heterojunction (CB/VB e-/h+ Separation)
def r20_photocatalytic_z_scheme(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    scheme = cfg.get("scheme", "z_scheme")  # z_scheme | s_scheme | type2 | schottky | cocatalyst
    v_col, v_row = v % 5, v // 5
    dy1 = v_col * 1.8
    dy2 = v_row * 1.8

    # Left Semiconductor I (PS-I, higher CB) & Right Semiconductor II (PS-II, lower VB)
    sc1_x, sc1_w = 22.0, 31.0 + (v_row % 3) * 1.2
    sc2_w = 31.0 + (v_col % 3) * 1.2
    sc2_x = 106.0 - sc2_w
    cb1, vb1 = 29.0 + dy1, 73.0 + dy1
    cb2, vb2 = 46.0 + dy2, 92.0 + dy2

    els.append(rect(sc1_x, cb1, sc1_w, vb1 - cb1, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(sc2_x, cb2, sc2_w, vb2 - cb2, rx=3.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    # Distinct CB / VB bold borders
    els.append(line(sc1_x, cb1, sc1_x + sc1_w, cb1, stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(line(sc1_x, vb1, sc1_x + sc1_w, vb1, stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(line(sc2_x, cb2, sc2_x + sc2_w, cb2, stroke=p2["stroke"], sw=1.6, role="contour"))
    els.append(line(sc2_x, vb2, sc2_x + sc2_w, vb2, stroke=p2["stroke"], sw=1.6, role="contour"))

    # Dual upward photoexcitation arrows + photon waves
    els.append(path(wavy_photon_d(20.0, 17.5, 36.0, cb1 - 2.0, waves=2, amp=1.9, head=3.0), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.2, role="detail"))
    els.append(path(wavy_photon_d(82.0, 17.5, 90.0, cb2 - 2.0, waves=3, amp=1.9, head=3.0), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.2, role="detail"))
    els.append(path(arrow_d(38.0, vb1 - 4.0, 38.0, cb1 + 4.0, head=3.4), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(arrow_d(90.0, vb2 - 4.0, 90.0, cb2 + 4.0, head=3.4), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))

    if scheme in ("z_scheme", "s_scheme"):
        # Diagonal Z-path recombination: CB(SC-II) electrons recombine with VB(SC-I) holes via solid mediator
        els.append(circle(64.0, 0.5 * (cb2 + vb1), 5.0, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
        els.append(path(arrow_d(74.0, cb2 + 3.0, 54.0, vb1 - 3.0, head=3.6), fill="none", stroke=p3["stroke"], sw=1.5, role="contour"))
        # Strong reduction out from high CB1 (top-left) & strong oxidation out from deep VB2 (bottom-right)
        els.append(path(arrow_d(28.0, cb1, 20.0, cb1 - 9.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(100.0, vb2, 108.0, vb2 + 8.0, head=3.0), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    elif scheme == "type2":
        # Type-II staggered transfer: e- drops from CB1 -> CB2, h+ rises from VB2 -> VB1
        els.append(path(arrow_d(54.0, cb1 + 4.0, 74.0, cb2 + 4.0, head=3.5), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(74.0, vb2 - 4.0, 54.0, vb1 - 4.0, head=3.5), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    else:
        # Schottky junction / plasmonic cocatalyst electron sink bar bridging SC1 and SC2
        els.append(rect(55.0, cb1 + 8.0, 18.0, 26.0, rx=3.0, fill=PG["base"], stroke=PG["stroke"], sw=1.3, role="contour"))
        els.append(path(arrow_d(50.0, cb1 + 5.0, 62.0, cb1 + 16.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(path(arrow_d(78.0, cb2 + 4.0, 66.0, cb1 + 24.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))

    # Electron & hole carrier dots
    els.append(batch_dots([(38.0, cb1 + 4.0, 2.5), (90.0, cb2 + 4.0, 2.5)], fill=p["base"], stroke=p["stroke"], sw=0.95))
    els.append(batch_dots([(38.0, vb1 - 4.0, 2.5), (90.0, vb2 - 4.0, 2.5)], fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.15))
    return els


# ===========================================================================
# SECTION III: PHOTOCHEMISTRY & CATALYSIS (Archetypes 21-32)
# ===========================================================================

# 21. Photoredox Catalytic Cycle (Oxidative/Reductive Quenching + LED Photoreactor + Dual Ni)
def r21_photoredox_cycle(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "reductive_quench")  # reductive_quench | oxidative_quench | dual_ni | led_vial | energy_transfer
    v_col, v_row = v % 5, v // 5
    cx, cy = (48.0, 66.0) if mode == "dual_ni" else (64.0, 66.0)
    rad = (21.5 + v_col * 0.9) if mode == "dual_ni" else (26.5 + v_col * 1.3)

    if mode == "led_vial":
        # Benchtop blue-LED photoreactor vial with cooling fan base & radial LED array
        vial_w = 34.0 + (v_row % 3) * 2.0
        vx0 = 64.0 - vial_w * 0.5
        els.append(rect(vx0, 26.0, vial_w, 64.0, rx=5.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
        liq_y = 46.0 + v_col * 2.6
        els.append(rect(vx0 + 2.0, liq_y, vial_w - 4.0, 88.0 - liq_y, rx=3.5, fill=p["tint"], stroke="none"))
        els.append(rect(52.0, 19.0, 24.0, 8.0, rx=2.2, fill=PG["base"], stroke=PG["stroke"], sw=1.3, role="contour"))
        # Flanking blue/purple LED emitter banks
        for lx, dir_x in ((20.0, 1.0), (98.0, -1.0)):
            els.append(rect(lx, 38.0, 10.0, 48.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
            for ly in (45.0 + (v_row % 3), 62.0, 79.0 - (v_row % 3)):
                els.append(path(wavy_photon_d(lx + (10.0 if dir_x > 0 else 0.0), ly, 64.0 - dir_x * (vial_w * 0.5), ly, waves=2 + (v_col % 2), amp=1.6, head=2.8), fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        # Stir bar & cooling base
        els.append(rect(57.0, 82.0, 14.0, 4.0, rx=2.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.0))
        els.append(rect(34.0, 93.0, 60.0, 12.0, rx=3.0, fill=PG["tint"], stroke=PG["stroke"], sw=1.35, role="contour"))
        return els

    # Central 3-node catalytic photoredox loop (PC ground -> PC* excited -> PC radical ion)
    rot_off = (v_row - 2) * 7.5
    angles = [270.0 + rot_off, 30.0 + rot_off, 150.0 + rot_off] if mode != "oxidative_quench" else [270.0 + rot_off, 150.0 + rot_off, 30.0 + rot_off]
    nodes = [(cx + rad * math.cos(math.radians(a)), cy + rad * math.sin(math.radians(a))) for a in angles]
    # Curved connecting arc segments around circle
    for k in range(3):
        a_start = angles[k] + (20.0 if mode != "oxidative_quench" else -20.0)
        a_end = angles[(k + 1) % 3] + (-20.0 if mode != "oxidative_quench" else 20.0)
        if mode != "oxidative_quench" and a_end < a_start:
            a_end += 360.0
        if mode == "oxidative_quench" and a_end > a_start:
            a_end -= 360.0
        pts = arc_pts(cx, cy, rad, rad, a_start, a_end, steps=14)
        els.append(path(smooth_d(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        els.append(arrow_head_poly(pts[-1][0], pts[-1][1], dx, dy, 3.8, p["base"], p["stroke"]))

    # Three catalytic state nodes (PC, PC*, PC+/-)
    node_cols = [p["tint"], p2["base"], p3["tint"]]
    node_str = [p["stroke"], p2["stroke"], p3["stroke"]]
    for k, (nx, ny) in enumerate(nodes):
        els.append(circle(nx, ny, 7.2 if k != 1 else 8.0, fill=node_cols[k], stroke=node_str[k], sw=1.35, role="contour"))
    # Excited-state sunburst rays around PC* (node 1)
    ex, ey = nodes[1]
    els.append(circle(ex, ey, 3.2, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.0, role="detail"))

    # Incident LED photon wavy arrow hitting excitation arc
    els.append(path(wavy_photon_d(18.0, 22.0, cx - 10.0, cy - rad + 4.0, waves=3, amp=2.0, head=3.4), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.35, role="contour"))

    if mode == "dual_ni":
        # Interlocking secondary Nickel cross-coupling catalytic cycle on right
        cx2, cy2, r2 = 88.0, 66.0, 19.0
        els.append(path(poly_d(arc_pts(cx2, cy2, r2, r2, 0.0, 360.0, steps=24), closed=True), fill="none", stroke=p3["stroke"], sw=1.4, dash="4 2", role="contour"))
        for ang in (0.0, 120.0, 240.0):
            nx2, ny2 = cx2 + r2 * math.cos(math.radians(ang)), cy2 + r2 * math.sin(math.radians(ang))
            els.append(circle(nx2, ny2, 5.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.15, role="contour"))
        # Single-electron transfer bridge between PC cycle and Ni cycle
        els.append(path(arrow_d(cx + rad - 2.0, cy, cx2 - r2 + 2.0, cy2, head=3.2), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    else:
        # Substrate SET input & radical product exit curved tangents
        els.append(path(arrow_d(108.0, 44.0, 94.0, 56.0, head=3.4), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(94.0, 76.0, 108.0, 88.0, head=3.4), fill="none", stroke=p3["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(20.0, 88.0, 34.0, 76.0, head=3.4), fill="none", stroke=p["shade"], sw=1.2, role="detail"))
    return els


# 22. Continuous-Flow Microchannel Photoreactor
def r22_microchannel_photoreactor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    v_col, v_row = v % 5, v // 5
    n_passes = 3 + (v_col % 4)
    style = cfg.get("style", "serpentine")  # serpentine | coil | falling_film | slug_flow

    # Glass / quartz microfluidic chip plate
    chip_w = 74.0 + v_row * 1.8
    cx0 = 64.0 - chip_w * 0.5
    els.append(rect(cx0, 32.0, chip_w, 62.0, rx=5.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    els.append(rect(cx0 + 4.0, 36.0, chip_w - 8.0, 54.0, rx=3.5, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))

    # Top collimated LED array bar radiating downward onto microchannel
    n_leds = 4 + (v_row % 3)
    els.append(rect(30.0, 18.0, 68.0, 8.0, rx=2.5, fill=PG["base"], stroke=PG["stroke"], sw=1.3, role="contour"))
    led_xs = [38.0 + k * (52.0 / max(1, n_leds - 1)) for k in range(n_leds)]
    els.append(batch_dots([(lx, 26.0, 2.2) for lx in led_xs], fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    # Downward photon wave rays from LED bank
    for lx in led_xs[::2]:
        els.append(path(wavy_photon_d(lx, 28.5, lx, 38.0, waves=2 + (v_col % 2), amp=1.5, head=2.6), fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))

    # Serpentine microchannel path inside glass chip
    dy = 42.0 / max(1, n_passes - 1)
    ch_l = cx0 + 10.0
    ch_r = cx0 + chip_w - 10.0
    ch_pts: List[Tuple[float, float]] = [(17.0, 42.0)]
    for k in range(n_passes):
        yc = 42.0 + k * dy
        if k % 2 == 0:
            ch_pts.extend([(ch_l, yc), (ch_r, yc)])
        else:
            ch_pts.extend([(ch_r, yc), (ch_l, yc)])
    end_x = 111.0 if (n_passes % 2 == 1) else 17.0
    end_y = 42.0 + (n_passes - 1) * dy
    ch_pts.append((end_x, end_y))
    els.append(path(poly_d(ch_pts, closed=False), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Dual reagent inlet T-mixer (left) & Back-Pressure Regulator (BPR) valve (outlet)
    els.append(line(17.0, 34.0, 22.0, 42.0, stroke=p3["stroke"], sw=1.3, role="contour"))
    els.append(circle(22.0, 42.0, 2.8, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
    bpr_x = 107.0 if end_x > 64.0 else 21.0
    els.append(circle(bpr_x, end_y, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))

    if style == "slug_flow":
        # Gas-liquid Taylor segmented slug bubbles spaced along microchannels
        n_slugs = 5 + ((v_col + v_row) % 4)
        slugs = [(ch_l + 8.0 + (k % 3) * 16.0 + v_row * 1.1, 42.0 + (k % n_passes) * dy, 2.1) for k in range(n_slugs)]
        els.append(batch_dots(slugs, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=0.95, role="detail"))
    else:
        # Bottom heat-exchanger cooling fins
        n_fins = 5 + v_col
        els.append(rect(34.0, 96.0, 60.0, 9.0, rx=2.2, fill=PG["tint"], stroke=PG["stroke"], sw=1.2, role="contour"))
        fcmds = [f"M {fmt(39 + k * (50.0 / max(1, n_fins - 1)))} 96 L {fmt(39 + k * (50.0 / max(1, n_fins - 1)))} 105" for k in range(n_fins)]
        els.append(path(" ".join(fcmds), fill="none", stroke=PG["shade"], sw=0.95, role="detail"))
    return els


# 23. Heterogeneous Nanoparticle Catalyst on Porous Support & Sabatier Volcano Plot
def r23_sabatier_volcano_catalyst(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "volcano")  # volcano | supported_np | split_view | sms_interface
    if mode == "volcano":
        x0, y0, x1, y1 = 22.0, 20.0, 108.0, 104.0
        els.extend(axes_frame(x0, y0, x1, y1, PG, nx=4, ny=4, grid=True))
        peak_x = 62.0 + ((v % 5) - 2) * 3.8
        peak_y = 28.0 + (v % 4) * 2.5
        # Sabatier volcano asymmetric triangle-curve (strong binding left leg, weak binding right leg)
        v_pts = []
        for i in range(29):
            u = i / 28.0
            x = x0 + 6.0 + u * (x1 - x0 - 12.0)
            dist = (x - peak_x) / (30.0 if x < peak_x else 26.0)
            y = peak_y + 68.0 * (1.0 - math.exp(-1.15 * abs(dist)))
            v_pts.append((x, cl(y, y0 + 5.0, y1 - 4.0)))
        els.append(path(poly_d(v_pts + [(v_pts[-1][0], y1 - 1.0), (v_pts[0][0], y1 - 1.0)], closed=True), fill=p["tint"], stroke="none"))
        els.append(path(smooth_d(v_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Vertical optimal binding energy dashed line
        els.append(line(peak_x, peak_y, peak_x, y1, stroke=p2["stroke"], sw=1.05, dash="3 2", role="detail"))
        # Catalyst series scatter points along volcano legs + apex optimum star/ring
        pts_cat = [v_pts[4], v_pts[8], v_pts[11], v_pts[19], v_pts[23]]
        els.append(batch_dots([(x, y, 2.7) for x, y in pts_cat], fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        els.append(circle(peak_x, peak_y, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        return els

    # Supported metal nanoparticle anchored on mesoporous oxide support (Al2O3/CeO2/SiO2/TiO2)
    sup_y = 70.0 + (v % 3) * 2.0
    # Curved porous oxide support grain
    els.append(
        path(
            f"M 18 106 L 18 {fmt(sup_y + 10)} Q 40 {fmt(sup_y - 4)} 64 {fmt(sup_y)} "
            f"Q 88 {fmt(sup_y - 4)} 110 {fmt(sup_y + 10)} L 110 106 Z",
            fill=PG["tint"],
            stroke=PG["stroke"],
            sw=1.45,
            role="contour",
        )
    )
    # Mesopore cavities inside oxide support
    pores = [(32.0, 94.0, 4.2), (54.0, 96.0, 4.8), (76.0, 93.0, 4.0), (95.0, 96.0, 3.8), (44.0, 82.0, 3.0), (85.0, 82.0, 3.2)]
    els.append(batch_dots(pores, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.0, role="detail"))

    # Faceted hemispherical metal catalyst nanoparticle (Wulff construction polygon)
    np_r = 19.0 + (v % 4) * 1.5
    np_cx = 64.0 + ((v % 3) - 1) * 3.0
    wulff = [
        cpt(np_cx - np_r, sup_y + 1.0),
        cpt(np_cx - np_r * 0.88, sup_y - np_r * 0.55),
        cpt(np_cx - np_r * 0.44, sup_y - np_r * 0.96),
        cpt(np_cx + np_r * 0.44, sup_y - np_r * 0.96),
        cpt(np_cx + np_r * 0.88, sup_y - np_r * 0.55),
        cpt(np_cx + np_r, sup_y + 1.0),
    ]
    els.append(polygon(wulff, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Internal atomic packing facet lines
    els.append(line(wulff[1][0], wulff[1][1], wulff[4][0], wulff[4][1], stroke=p["tint"], sw=1.0, role="detail"))
    els.append(line(wulff[2][0], wulff[2][1], np_cx - np_r * 0.3, sup_y, stroke=p["shade"], sw=0.95, role="detail"))
    els.append(line(wulff[3][0], wulff[3][1], np_cx + np_r * 0.3, sup_y, stroke=p["shade"], sw=0.95, role="detail"))

    if mode == "sms_interface":
        # Strong Metal-Support Interaction (SMSI) thin oxide overlayer creeping onto nanoparticle edges
        els.append(path(f"M {fmt(np_cx - np_r - 2)} {fmt(sup_y + 1)} Q {fmt(np_cx - np_r * 0.8)} {fmt(sup_y - np_r * 0.6)} {fmt(np_cx - np_r * 0.5)} {fmt(sup_y - np_r * 0.8)}", fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M {fmt(np_cx + np_r + 2)} {fmt(sup_y + 1)} Q {fmt(np_cx + np_r * 0.8)} {fmt(sup_y - np_r * 0.6)} {fmt(np_cx + np_r * 0.5)} {fmt(sup_y - np_r * 0.8)}", fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))

    # Adsorbed surface intermediates (*A, *B) + incoming/desorbing turnover arrows
    ads = [(np_cx - 8.0, sup_y - np_r - 3.5, 3.0), (np_cx + 8.0, sup_y - np_r - 3.5, 3.0)]
    els.append(batch_dots(ads, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
    els.append(path(arrow_d(24.0, 32.0, np_cx - 14.0, sup_y - np_r - 2.0, head=3.2), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    els.append(path(arrow_d(np_cx + 14.0, sup_y - np_r - 2.0, 104.0, 30.0, head=3.2), fill="none", stroke=p3["stroke"], sw=1.25, role="detail"))
    return els


# 24. Single-Atom Catalyst (M-N4 Graphene Coordination Site)
def r24_single_atom_catalyst_mn4(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    coord = cfg.get("coord", "mn4")  # mn4 | mn3 | mn4_axial | dual_atom | mn2s2
    cx, cy = 64.0, 64.0
    a = 12.2 + (v % 3) * 0.55

    # Hexagonal graphene honeycomb lattice surrounding central divacancy
    hex_cmds: List[str] = []
    dx_h = a * 1.5
    dy_h = a * math.sqrt(3.0)
    for col in range(-2, 3):
        for row in range(-2, 3):
            if col == 0 and row == 0:
                continue  # central divacancy cavity
            hx = cx + col * dx_h
            hy = cy + row * dy_h + (dy_h * 0.5 if col % 2 != 0 else 0.0)
            if 22.0 <= hx <= 106.0 and 22.0 <= hy <= 106.0:
                pts = regular_polygon_pts(hx, hy, a * 0.96, 6, rot_deg=0.0)
                if all(17.0 <= px <= 111.0 and 17.0 <= py <= 111.0 for px, py in pts):
                    hex_cmds.append(poly_d(pts, closed=True))
    els.append(path(" ".join(hex_cmds), fill=PG["tint"], stroke=PG["stroke"], sw=1.15, role="detail"))

    # Central divacancy open cavity halo
    els.append(circle(cx, cy, 17.0, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.0, role="detail"))

    # Coordinating N (or N/S) donor atoms around central metal atom
    if coord == "mn3":
        n_ang = [90.0, 210.0, 330.0]
    elif coord == "dual_atom":
        n_ang = [30.0, 150.0, 210.0, 330.0, 90.0, 270.0]
    else:
        n_ang = [45.0, 135.0, 225.0, 315.0]

    r_n = 14.5 + (v % 3) * 0.7
    n_pts = [(cx + r_n * math.cos(math.radians(ang + (v % 4) * 4.0)), cy + r_n * math.sin(math.radians(ang + (v % 4) * 4.0))) for ang in n_ang]

    if coord == "dual_atom":
        # Binuclear M1-M2 dual-atom site (Fe-Co / Ni-Fe) bridged inside N6 cavity
        m1, m2 = (cx - 6.0, cy), (cx + 6.0, cy)
        b_cmds = [f"M {fmt(m1[0])} {fmt(m1[1])} L {fmt(m2[0])} {fmt(m2[1])}"]
        for nx, ny in n_pts:
            t = m1 if nx < cx else m2
            b_cmds.append(f"M {fmt(t[0])} {fmt(t[1])} L {fmt(nx)} {fmt(ny)}")
        els.append(path(" ".join(b_cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for nx, ny in n_pts:
            els.append(circle(nx, ny, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        els.append(circle(m1[0], m1[1], 6.4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(m2[0], m2[1], 6.4, fill=p3["base"], stroke=p3["stroke"], sw=1.35, role="contour"))
    else:
        # Coordination bonds from central M to N4 (or N3 / N2S2)
        b_cmds = [f"M {fmt(cx)} {fmt(cy)} L {fmt(nx)} {fmt(ny)}" for nx, ny in n_pts]
        els.append(path(" ".join(b_cmds), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Electronic spin-density coordination ring halo
        els.append(path(poly_d(arc_pts(cx, cy, 11.4, 11.4, 0.0, 360.0, steps=20), closed=True), fill="none", stroke=p["base"], sw=0.95, dash="2.5 2", role="detail"))
        if coord == "mn2s2":
            for k_n, (nx, ny) in enumerate(n_pts):
                if k_n % 2 == 0:
                    els.append(circle(nx, ny, 4.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
                else:
                    els.append(circle(nx, ny, 4.8, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        else:
            for nx, ny in n_pts:
                els.append(circle(nx, ny, 4.6, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Central single transition-metal atom
        els.append(circle(cx, cy, 7.6, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 3.0, fill=p["tint"], stroke="none"))
        if coord == "mn4_axial":
            # Axial O2 / CO2 / OH ligand bound atop the central M atom
            els.append(line(cx, cy - 7.6, cx, cy - 23.0, stroke=p3["stroke"], sw=1.35, dash="2.5 2", role="detail"))
            els.append(circle(cx, cy - 26.0, 4.8, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
            els.append(circle(cx + 7.5, cy - 31.0, 3.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.1, role="detail"))
            els.append(line(cx + 3.5, cy - 28.5, cx + 5.0, cy - 29.5, stroke=p3["stroke"], sw=1.2))
    return els


# 25. Zeolite Microporous Cage Shape-Selective Catalysis
def r25_zeolite_shape_selective(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sel_mode = cfg.get("mode", "reactant")  # reactant | product | transition_state | sodalite_cage
    cx, cy = 64.0, 64.0

    # Aluminosilicate 10- or 12-membered oxygen ring zeolite channel framework
    v_col, v_row = v % 5, v // 5
    n_ring = 10 if v % 2 == 0 else 12
    r_out = 35.0 + v_col * 1.1
    r_in = 20.5 + v_row * 0.9
    rot_z = -90.0 + (v_col * 3 + v_row * 5) * 1.8
    out_poly = regular_polygon_pts(cx, cy, r_out, n_ring, rot_deg=rot_z)
    in_poly = regular_polygon_pts(cx, cy, r_in, n_ring, rot_deg=rot_z)
    els.append(polygon(out_poly, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(polygon(in_poly, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))

    # Tetrahedral Si/Al T-site struts linking outer & inner rings
    t_cmds = [f"M {fmt(out_poly[i][0])} {fmt(out_poly[i][1])} L {fmt(in_poly[i][0])} {fmt(in_poly[i][1])}" for i in range(n_ring)]
    els.append(path(" ".join(t_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    # Oxygen bridge nodes around pore aperture
    els.append(batch_dots([(x, y, 2.3) for x, y in in_poly], fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Active Bronsted acid site (Al-O(H)-Si) highlighted inside pore wall
    acid_pt = in_poly[0]
    els.append(circle(acid_pt[0], acid_pt[1], 3.8, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))

    if sel_mode == "reactant":
        # Linear n-alkane / para-isomer passing cleanly through central pore + bulky branched isomer bounced outside
        els.append(polyline([(50.0, 64.0), (57.0, 60.0), (64.0, 64.0), (71.0, 60.0), (78.0, 64.0)], stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(batch_dots([(50.0, 64.0, 2.5), (64.0, 64.0, 2.5), (78.0, 64.0, 2.5)], fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        # Bulky excluded branched molecule at bottom-left bouncing off pore rim
        els.append(circle(24.0, 96.0, 5.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
        els.append(batch_dots([(19.0, 91.0, 2.6), (29.0, 91.0, 2.6), (24.0, 102.5, 2.6)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
        els.append(path("M 31 89 L 37 83 M 31 83 L 37 89", fill="none", stroke=p3["stroke"], sw=1.35, role="detail"))
    elif sel_mode == "product":
        # Linear para-product diffusing out right while bulky ortho-isomer trapped inside cage
        els.append(path(arrow_d(66.0, 64.0, 108.0, 64.0, head=3.6), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(100.0, 64.0, 5.5, 6), fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
        els.append(polygon(regular_polygon_pts(58.0, 64.0, 7.5, 6), fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
    else:
        # Transition-state confinement inside supercage cavity
        els.append(ellipse(cx, cy, 13.0, 7.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(line(cx - 10.0, cy, cx + 10.0, cy, stroke=p2["stroke"], sw=1.2, dash="2.5 2", role="detail"))
        els.append(batch_dots([(cx - 8.5, cy, 3.0), (cx + 8.5, cy, 3.0)], fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(line(acid_pt[0], acid_pt[1] + 4.0, cx, cy - 7.5, stroke=p3["stroke"], sw=1.15, dash="2 2", role="detail"))
    return els


# 26. Metal-Organic Framework (MOF) & Covalent Organic Framework (COF) Reticular Topologies
def r26_mof_cof_reticular(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    net = cfg.get("net", "sql")  # sql | hcb | kagome | pcu_3d | cof_star
    cx, cy = 64.0, 64.0
    v_col, v_row = v % 5, v // 5

    if net == "sql":
        # 2D square-grid MOF/COF (3x3 SBU nodes joined by rigid organic dicarboxylate linkers)
        step = 28.0 + v_col * 1.6
        sbu_r = 5.0 + v_row * 0.45
        pore_f = 0.24 + ((v_col + v_row) % 4) * 0.03
        nodes = [(cx + ix * step, cy + iy * step) for ix in (-1, 0, 1) for iy in (-1, 0, 1)]
        l_cmds = []
        for ix in (-1, 0, 1):
            for iy in (-1, 0, 1):
                x0, y0 = cx + ix * step, cy + iy * step
                if ix < 1:
                    l_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x0 + step)} {fmt(y0)}")
                if iy < 1:
                    l_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y0 + step)}")
        # Encapsulated catalytic pore cavities (4 square pores)
        for px in (cx - step * 0.5, cx + step * 0.5):
            for py in (cy - step * 0.5, cy + step * 0.5):
                els.append(circle(px, py, step * pore_f, fill=p3["tint"], stroke=p3["base"], sw=0.95, role="detail"))
        els.append(path(" ".join(l_cmds), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        # Octahedral Zr6 / Cu2 paddlewheel SBU metal clusters at vertices
        for nx, ny in nodes:
            els.append(polygon(regular_polygon_pts(nx, ny, sbu_r, 4, rot_deg=45.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif net == "hcb":
        # Hexagonal honeycomb 2D COF (C3-symmetric triazine/boroxine nodes + linear phenylene linkers)
        r_ring = 20.5 + v_col * 1.0
        rot_h = (v_row - 2) * 5.0
        centers = [(cx, cy)] + [(cx + r_ring * 1.732 * math.cos(math.radians(30 + rot_h + 60 * k)), cy + r_ring * 1.732 * math.sin(math.radians(30 + rot_h + 60 * k))) for k in range(6)]
        ring_cmds = []
        v_set: List[Tuple[float, float]] = []
        for hx, hy in centers:
            pts = regular_polygon_pts(hx, hy, r_ring, 6, rot_deg=rot_h)
            if all(17.5 <= x <= 110.5 and 17.5 <= y <= 110.5 for x, y in pts):
                ring_cmds.append(poly_d(pts, closed=True))
                v_set.extend(pts)
        # Central pore void + guest molecule + pore-diameter gauge
        els.append(circle(cx, cy, r_ring * (0.62 + v_row * 0.03), fill=p3["tint"], stroke=p3["base"], sw=1.05, role="detail"))
        els.append(path(" ".join(ring_cmds), fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        # Central hexagonal C3-node core markers
        c_pts = regular_polygon_pts(cx, cy, r_ring, 6, rot_deg=rot_h)
        for vx, vy in c_pts:
            els.append(circle(vx, vy, 3.3 + (v_row % 3) * 0.35, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        # Guest catalytic molecule centered in hexagonal COF pore
        els.append(circle(cx, cy, 3.8 + (v_col % 3) * 0.5, fill=p3["base"], stroke=p3["stroke"], sw=1.05, role="detail"))
        els.append(line(cx - r_ring * 0.52, cy, cx + r_ring * 0.52, cy, stroke=p3["shade"], sw=0.9, dash="2 2", role="detail"))
    elif net == "kagome":
        # Dual-pore Kagome MOF/COF (central large hex pore flanked by 6 triangular micropores)
        r1 = 18.5 + v_col * 1.0
        r2 = 36.5 + v_row * 1.0
        rot_k = (v_col - 2) * 5.5
        inner = regular_polygon_pts(cx, cy, r1, 6, rot_deg=rot_k)
        outer = regular_polygon_pts(cx, cy, r2, 6, rot_deg=30.0 + rot_k)
        els.append(circle(cx, cy, r1 * 0.70, fill=p3["tint"], stroke=p3["base"], sw=1.0, role="detail"))
        els.append(polygon(inner, fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        for i in range(6):
            p_a, p_b, p_o = inner[i], inner[(i + 1) % 6], outer[i]
            els.append(polygon([p_a, p_o, p_b], fill=p["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(batch_dots([(x, y, 3.6 + (v_row % 2) * 0.4) for x, y in inner + outer], fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(cx, cy, 4.0 + (v_row % 3) * 0.5, fill=p3["base"], stroke=p3["stroke"], sw=1.1, role="detail"))
    else:  # pcu_3d (MOF-5 / UiO-66 isometric 3D cubic unit cell cage with central yellow pore sphere)
        d = 19.5 + v_col * 1.0
        ox, oy = 11.0 + v_row * 1.1, -9.5 - (v_row % 4) * 1.0
        front = [(cx - d - ox * 0.5, cy - d - oy * 0.5), (cx + d - ox * 0.5, cy - d - oy * 0.5), (cx + d - ox * 0.5, cy + d - oy * 0.5), (cx - d - ox * 0.5, cy + d - oy * 0.5)]
        back = [(x + ox, y + oy) for x, y in front]
        # Back struts (dashed depth)
        els.append(polygon(back, fill="none", stroke=p2["base"], sw=1.2, role="detail"))
        b_links = " ".join(f"M {fmt(front[i][0])} {fmt(front[i][1])} L {fmt(back[i][0])} {fmt(back[i][1])}" for i in range(4))
        els.append(path(b_links, fill="none", stroke=p2["shade"], sw=1.25, role="detail"))
        # Central large spherical pore void + internal guest highlight ring
        els.append(circle(cx, cy, d * (0.62 + (v_row % 3) * 0.04), fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, d * 0.30, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
        # Front struts
        els.append(polygon(front, fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        # 8 SBU metal-oxo cluster vertices (individual octahedral front nodes)
        els.append(batch_dots([(x, y, 4.0) for x, y in back], fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        for fx, fy in front:
            els.append(polygon(regular_polygon_pts(fx, fy, 5.2, 4, rot_deg=45.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


# 27. Homogeneous Organometallic Cross-Coupling Catalytic Cycle (OA -> TM -> RE)
def r27_organometallic_cross_coupling(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_steps = 3 if cfg.get("steps", 3) == 3 else 4
    v_col, v_row = v % 5, v // 5
    cx, cy = 64.0, 64.0
    rad = 27.5 + v_col * 1.15
    rot0 = -90.0 + (v_row - 2) * 7.0

    # Curved clockwise catalytic cycle arcs (Oxidative Addition -> Transmetallation -> Reductive Elimination)
    angles = [rot0 + k * (360.0 / n_steps) for k in range(n_steps)]
    for k in range(n_steps):
        a0 = angles[k] + 22.0
        a1 = angles[(k + 1) % n_steps] - 22.0
        if a1 < a0:
            a1 += 360.0
        pts = arc_pts(cx, cy, rad, rad, a0, a1, steps=14)
        els.append(path(smooth_d(pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(arrow_head_poly(pts[-1][0], pts[-1][1], pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1], 4.0, p["base"], p["stroke"]))

    # Organometallic complex intermediates at each vertex showing changing coordination geometry
    for k, ang in enumerate(angles):
        nx = cx + rad * math.cos(math.radians(ang))
        ny = cy + rad * math.sin(math.radians(ang))
        # Metal center disk (M(0) vs square-planar M(II))
        if k == 0:
            # Linear L-M(0)-L active catalyst
            els.append(line(nx - 11.0, ny, nx + 11.0, ny, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(batch_dots([(nx - 11.0, ny, 2.8), (nx + 11.0, ny, 2.8)], fill=PG["tint"], stroke=PG["stroke"], sw=0.95))
            els.append(circle(nx, ny, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        elif k == 1:
            # Square-planar oxidative addition adduct R-M(II)(L2)-X
            els.append(polygon(regular_polygon_pts(nx, ny, 9.5, 4, rot_deg=45.0), fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
            els.append(circle(nx, ny, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(nx + 7.5, ny - 6.0, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        elif k == 2:
            # Transmetallated R-M(II)(L2)-R' cis-intermediate ready for reductive elimination
            els.append(polygon(regular_polygon_pts(nx, ny, 9.5, 4, rot_deg=45.0), fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
            els.append(circle(nx, ny, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(batch_dots([(nx - 7.0, ny - 6.0, 2.6), (nx + 7.0, ny - 6.0, 2.6)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
        else:
            # 4th isomerization / beta-hydride elimination intermediate
            els.append(circle(nx, ny, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(nx, ny, 3.0, fill=p2["base"], stroke="none"))

    # Substrate R-X entry (top-right), R'-M' entry (bottom), coupled product R-R' exit (top-left)
    els.append(path(arrow_d(107.0, 32.0, 92.0, 44.0, head=3.3), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    els.append(path(arrow_d(36.0, 44.0, 20.0, 30.0, head=3.5), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots([(20.0, 24.0, 2.8), (27.0, 24.0, 2.8)], fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    els.append(line(20.0, 24.0, 27.0, 24.0, stroke=p3["stroke"], sw=1.3))
    # Central ligand-sphere badge
    els.append(circle(cx, cy, 5.2, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    return els


# 28. Asymmetric Chiral Ligand Pocket & Enantioselective Transition State
def r28_chiral_ligand_pocket(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    hand = 1.0 if cfg.get("enantiomer", "R") == "R" else -1.0
    v_col, v_row = v % 5, v // 5
    cx, cy = 64.0, 62.0

    # C2-symmetric quadrant diagram backdrop (steric quadrants: two blocked diagonal quadrants, two open quadrants)
    els.append(line(22.0, cy, 106.0, cy, stroke=PG["base"], sw=1.0, dash="3 2", role="detail"))
    els.append(line(cx, 20.0, cx, 104.0, stroke=PG["base"], sw=1.0, dash="3 2", role="detail"))

    # Two protruding chiral ligand steric blocker quadrants (C2-symmetric diagonal pair)
    q_size = 22.0 + v_col * 1.8
    ring_n = 5 if (v_row % 2 == 1) else 6
    ring_rot = -90.0 + v_row * 14.0
    ring_r = 6.4 + (v_col % 3) * 0.7
    if hand > 0:
        # Blocked: top-left & bottom-right
        els.append(rect(cx - q_size - 6.0, cy - q_size - 6.0, q_size, q_size, rx=7.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(cx + 6.0, cy + 6.0, q_size, q_size, rx=7.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Steric aryl-ring bulk inside blocked quadrants
        els.append(polygon(regular_polygon_pts(cx - q_size * 0.5 - 6.0, cy - q_size * 0.5 - 6.0, ring_r, ring_n, rot_deg=ring_rot), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon(regular_polygon_pts(cx + q_size * 0.5 + 6.0, cy + q_size * 0.5 + 6.0, ring_r, ring_n, rot_deg=ring_rot), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Enantiomeric mirror: blocked top-right & bottom-left
        els.append(rect(cx + 6.0, cy - q_size - 6.0, q_size, q_size, rx=7.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(cx - q_size - 6.0, cy + 6.0, q_size, q_size, rx=7.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(cx + q_size * 0.5 + 6.0, cy - q_size * 0.5 - 6.0, ring_r, ring_n, rot_deg=ring_rot), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon(regular_polygon_pts(cx - q_size * 0.5 - 6.0, cy + q_size * 0.5 + 6.0, ring_r, ring_n, rot_deg=ring_rot), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Chiral backbone U-arch chelating the central metal / organocatalyst atom
    arch_d = 42.0 + v_row * 1.4
    els.append(path(f"M {fmt(cx - 18.0)} {fmt(cy + 26.0)} Q {fmt(cx)} {fmt(cy + arch_d)} {fmt(cx + 18.0)} {fmt(cy + 26.0)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    donor_dx = 12.5 + (v_col % 3) * 1.4
    els.append(line(cx - donor_dx, cy + 16.0, cx, cy, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(cx + donor_dx, cy + 16.0, cx, cy, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots([(cx - donor_dx, cy + 16.0, 3.8), (cx + donor_dx, cy + 16.0, 3.8)], fill=p["base"], stroke=p["stroke"], sw=1.1))

    # Central catalytic metal center
    els.append(circle(cx, cy, 6.4 + (v_row % 3) * 0.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Prochiral substrate docked diagonally into the TWO OPEN quadrants (favored TS)
    ang_off = (v_row - 2) * 3.5
    ang_fav = math.radians((-45.0 + ang_off) if hand > 0 else (-135.0 - ang_off))
    sub_len = 20.0 + v_col * 1.1
    sx1, sy1 = cx + sub_len * math.cos(ang_fav), cy + sub_len * math.sin(ang_fav)
    sx2, sy2 = cx - sub_len * math.cos(ang_fav), cy - sub_len * math.sin(ang_fav)
    els.append(line(sx1, sy1, sx2, sy2, stroke=p3["stroke"], sw=1.55, role="contour"))
    els.append(circle(sx1, sy1, 5.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
    els.append(circle(sx2, sy2, 3.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.1, role="detail"))

    # Favored Re/Si face attack trajectory arrow into open quadrant
    ax_s = cx + (38.0 if hand > 0 else -38.0)
    els.append(path(arrow_d(ax_s, 22.0 + (v_col % 3) * 1.5, cx + (14.0 if hand > 0 else -14.0), cy - 14.0, head=3.6), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    return els


# 29. Biocatalytic Enzyme Cascade & Cofactor Regeneration Loop
def r29_biocatalytic_enzyme_cascade(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_enz = 2 if cfg.get("steps", 2) == 2 else 3
    v_col, v_row = v % 5, v // 5
    y_main = 39.0 + v_col * 1.8

    # Linear multi-enzyme cascade substrates -> intermediates -> chiral product along top row
    xs = [36.0, 92.0] if n_enz == 2 else [29.0, 64.0, 99.0]
    for i, ex in enumerate(xs):
        # Globular enzyme Pac-Man cleft silhouette
        r_e = (10.8 + (v_row % 3) * 0.6) if n_enz == 2 else (8.8 + (v_row % 3) * 0.45)
        jaw = 30.0 + (v_col % 4) * 4.0
        cleft_pts = arc_pts(ex, y_main, r_e, r_e * 0.92, jaw, 360.0 - jaw, steps=18)
        cleft_pts.append((ex + 1.5, y_main))
        col_e = p if i == 0 else (p2 if i == 1 else p3)
        els.append(path(poly_d(cleft_pts, closed=True), fill=col_e["tint"], stroke=col_e["stroke"], sw=1.4, role="contour"))
        # Docked substrate wedge inside active site cleft
        els.append(circle(ex + r_e * 0.55, y_main, 2.7, fill=col_e["base"], stroke=col_e["stroke"], sw=0.95, role="detail"))

    # Cascade flow arrows between enzymes
    els.append(path(arrow_d(17.0, y_main, xs[0] - 12.5, y_main, head=3.0), fill="none", stroke=PG["stroke"], sw=1.25, role="detail"))
    for i in range(len(xs) - 1):
        els.append(path(arrow_d(xs[i] + 12.5, y_main, xs[i + 1] - 12.5, y_main, head=3.2), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(arrow_d(xs[-1] + 11.5, y_main, 111.0, y_main, head=3.2), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))

    # Orthogonal Cofactor Regeneration Cycle (NAD+/NADH or ATP/ADP) coupled below E1/E2
    cy_cof = 80.0 + v_row * 1.4
    rx_c, ry_c = 20.5 + v_col * 1.2, 14.5 + (v_row % 3) * 1.0
    top_arc = arc_pts(64.0, cy_cof, rx_c, ry_c, 200.0, 340.0, steps=14)
    bot_arc = arc_pts(64.0, cy_cof, rx_c, ry_c, 20.0, 160.0, steps=14)
    els.append(path(smooth_d(top_arc), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    els.append(arrow_head_poly(top_arc[-1][0], top_arc[-1][1], 1.0, 0.4, 3.6, p2["base"], p2["stroke"]))
    els.append(path(smooth_d(bot_arc), fill="none", stroke=p3["stroke"], sw=1.4, role="contour"))
    els.append(arrow_head_poly(bot_arc[-1][0], bot_arc[-1][1], -1.0, -0.4, 3.6, p3["base"], p3["stroke"]))

    # Reduced cofactor (left node) & oxidized cofactor (right node)
    els.append(circle(64.0 - rx_c, cy_cof, 6.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(circle(64.0 + rx_c, cy_cof, 6.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
    # Regeneration auxiliary enzyme (GDH/FDH/PPK) at bottom
    aux_w = 20.0 + (v_col % 4) * 1.5
    els.append(rect(64.0 - aux_w * 0.5, cy_cof + ry_c - 4.0, aux_w, 10.5, rx=4.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.25, role="contour"))
    # Vertical coupling connector from cofactor arc up to primary cascade enzyme
    els.append(line(64.0, y_main + 10.0, 64.0, cy_cof - ry_c, stroke=p2["shade"], sw=1.1, dash="2.5 2", role="detail"))
    return els


# 30. Catalytic Surface Adsorption / Desorption (Langmuir-Hinshelwood vs Eley-Rideal)
def r30_surface_adsorption_mechanism(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mech = cfg.get("mech", "lh")  # lh | er | mvk_vacancy | spillover
    v_col, v_row = v % 5, v // 5
    slab_y = 78.0 + v_row * 1.4

    # Two-layer FCC/HCP close-packed catalytic metal slab
    row1 = [(24.0 + k * 11.4, slab_y, 5.2) for k in range(8)]
    row2 = [(29.7 + k * 11.4, slab_y + 9.5, 5.2) for k in range(7)]
    els.append(rect(18.0, slab_y + 12.0, 92.0, 107.0 - (slab_y + 12.0), rx=2.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.25, role="contour"))
    els.append(batch_dots(row2, fill=PG["shade"], stroke=PG["stroke"], sw=1.0, role="detail"))
    if mech == "mvk_vacancy":
        # Remove central surface lattice oxygen to create Mars-van Krevelen oxygen vacancy
        vac_idx = 3 + (v_col % 2)
        els.append(batch_dots(row1[:vac_idx] + row1[vac_idx + 1:], fill=PG["base"], stroke=PG["stroke"], sw=1.1, role="contour"))
        vac_x = row1[vac_idx][0]
        els.append(circle(vac_x, slab_y, 5.0, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.25, role="contour"))
        # Oxidized product leaving with lattice oxygen + gas O2 refilling vacancy
        py_top = 26.0 + v_col * 1.6
        els.append(path(arrow_d(vac_x, slab_y - 6.0, vac_x + 20.0, py_top + 4.0, head=3.5), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path(arrow_d(vac_x - 22.0, py_top + 4.0, vac_x - 2.0, slab_y - 6.0, head=3.5), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots([(vac_x + 23.0, py_top, 3.8), (vac_x + 30.0, py_top, 3.2)], fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        els.append(batch_dots([(vac_x - 26.0, py_top, 3.5), (vac_x - 19.0, py_top, 3.5)], fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif mech == "er":
        # Eley-Rideal: gas-phase reactant B strikes chemisorbed *A directly without pre-adsorbing
        els.append(batch_dots(row1, fill=PG["base"], stroke=PG["stroke"], sw=1.1, role="contour"))
        ax = 55.0 + v_col * 2.5
        els.append(line(ax, slab_y - 5.0, ax, slab_y - 17.0, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(ax, slab_y - 19.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Incoming gas projectile curving from top-left directly onto *A, rebounding as A-B top-right
        in_y = 24.0 + v_row * 1.8
        els.append(path(smooth_d([(22.0, in_y), (38.0, in_y + 14.0), (ax - 5.0, slab_y - 24.0)]), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(arrow_head_poly(ax - 5.0, slab_y - 24.0, 1.0, 0.7, 3.6, p2["base"], p2["stroke"]))
        els.append(circle(24.0, in_y, 4.6, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(path(smooth_d([(ax + 5.0, slab_y - 24.0), (82.0, 40.0), (102.0, 26.0 + (v_col % 3) * 1.5)]), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
        els.append(arrow_head_poly(102.0, 26.0 + (v_col % 3) * 1.5, 1.0, -0.7, 3.6, p3["base"], p3["stroke"]))
        els.append(batch_dots([(98.0, 24.0 + (v_col % 3) * 1.5, 3.6), (105.0, 24.0 + (v_col % 3) * 1.5, 3.2)], fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    else:
        # Langmuir-Hinshelwood: both *A and *B chemisorb, diffuse laterally across terrace, couple & desorb
        els.append(batch_dots(row1, fill=PG["base"], stroke=PG["stroke"], sw=1.1, role="contour"))
        a_x, b_x = 35.0 + v_col * 2.2, 93.0 - v_col * 2.2
        els.append(line(a_x, slab_y - 5.0, a_x, slab_y - 16.0, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(b_x, slab_y - 5.0, b_x, slab_y - 16.0, stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(a_x, slab_y - 19.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(b_x, slab_y - 19.0, 5.0, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Lateral surface-hopping diffusion arrows converging at center
        hop_h = 28.0 + (v_row % 3) * 2.2
        els.append(path(smooth_d([(a_x + 5.0, slab_y - 21.0), (50.0, slab_y - hop_h), (59.0, slab_y - 22.0)]), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(path(smooth_d([(b_x - 5.0, slab_y - 21.0), (78.0, slab_y - hop_h), (69.0, slab_y - 22.0)]), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        # Coupled A-B product desorbing straight upward
        prod_y = 24.0 + (v_col % 3) * 2.0
        els.append(path(arrow_d(64.0, slab_y - 24.0, 64.0, prod_y + 7.0, head=3.8), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
        els.append(line(59.0, prod_y, 69.0, prod_y, stroke=p3["stroke"], sw=1.4, role="contour"))
        els.append(circle(58.5, prod_y, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(69.5, prod_y, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
    return els


# 31. Facet-Engineered & Core-Shell / Hollow Nanoframe Electrocatalyst
def r31_core_shell_facet_nanocatalyst(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    morph = cfg.get("morph", "core_shell_octa")  # core_shell_octa | hollow_nanoframe | nanocube_100 | decahedron | yolk_shell
    v_col, v_row = v % 5, v // 5
    cx, cy = 64.0, 64.0
    r = 34.0 + v_col * 1.15
    rot = (v_row - 2) * 5.5 + v_col * 2.0

    if morph == "core_shell_octa":
        # Faceted Pt-skin core-shell octahedron with inner M-core and compressive strain arrows
        core_f = 0.54 + v_row * 0.035
        out_hex = regular_polygon_pts(cx, cy, r, 6, rot_deg=-90.0 + rot)
        in_hex = regular_polygon_pts(cx, cy, r * core_f, 6, rot_deg=-90.0 + rot)
        els.append(polygon(out_hex, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Shaded octahedral (111) triangular facets
        els.append(polygon([out_hex[0], out_hex[1], out_hex[2], (cx, cy)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon([out_hex[2], out_hex[3], out_hex[4], (cx, cy)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon(in_hex, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 4.5, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # Compressive lattice-strain inward arrows across shell
        els.append(path(arrow_d(out_hex[0][0], out_hex[0][1] - 4.5, in_hex[0][0], in_hex[0][1] - 2.0, head=2.8), fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
        # Epitaxial active-corner adatoms
        for x, y in out_hex[:4]:
            els.append(circle(x, y, 2.7, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
    elif morph == "hollow_nanoframe":
        # Open 3D Pt3Ni rhombic-dodecahedral / octahedral hollow nanoframe with etched interior
        in_f = 0.50 + v_row * 0.03
        out_p = regular_polygon_pts(cx, cy, r, 6, rot_deg=-90.0 + rot)
        in_p = regular_polygon_pts(cx, cy, r * in_f, 6, rot_deg=-90.0 + rot)
        els.append(polygon(out_p, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(polygon(in_p, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        for i in range(6):
            els.append(line(out_p[i][0], out_p[i][1], in_p[i][0], in_p[i][1], stroke=p["stroke"], sw=1.45, role="contour"))
        # Accessible interior reactant molecules diffusing through open frame windows
        els.append(circle(cx, cy, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(batch_dots([(cx - 8.5, cy + 5.0, 2.4), (cx + 8.5, cy - 5.0, 2.4)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    elif morph == "yolk_shell":
        # Mesoporous hollow carbon/silica nanoreactor shell enclosing mobile catalyst yolk core
        els.append(circle(cx, cy, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, r * 0.72, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="detail"))
        # Mesopore channels piercing the shell wall
        p_cmds = []
        for k in range(8):
            a = math.radians(k * 45.0 + rot)
            p_cmds.append(f"M {fmt(cx + r * 0.72 * math.cos(a))} {fmt(cy + r * 0.72 * math.sin(a))} L {fmt(cx + r * math.cos(a))} {fmt(cy + r * math.sin(a))}")
        els.append(path(" ".join(p_cmds), fill="none", stroke=WHITE_LUMEN, sw=1.6, role="detail"))
        # Active faceted yolk nanoparticle inside void + diffusing reactant/product arrows
        yx = cx + (v_row - 2) * 1.8
        els.append(polygon(regular_polygon_pts(yx, cy, r * 0.36, 6, rot_deg=rot), fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(circle(yx, cy, 4.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(path(arrow_d(cx - r - 6.0, cy, cx - r * 0.45, cy, head=3.0), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
        els.append(path(arrow_d(cx + r * 0.45, cy, cx + r + 6.0, cy, head=3.0), fill="none", stroke=p3["stroke"], sw=1.2, role="detail"))
        els.append(circle(cx - r * 0.56, cy - 8.0, 2.3, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))
        els.append(circle(cx + r * 0.56, cy + 8.0, 2.3, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))
    else:  # nanocube_100 / decahedron
        # Isometric faceted nanocube exposing (100) faces & stepped high-index (hkl) edges
        pts = regular_polygon_pts(cx, cy, r, 6, rot_deg=-90.0 + (v_row - 2) * 3.0)
        # Top, Left, Right rhombic (100) faces of isometric cube
        els.append(polygon([pts[0], pts[1], (cx, cy), pts[5]], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([pts[5], (cx, cy), pts[3], pts[4]], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([pts[1], pts[2], pts[3], (cx, cy)], fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Atomic terrace grid lines on (100) faces
        els.append(line(0.5 * (pts[0][0] + pts[5][0]), 0.5 * (pts[0][1] + pts[5][1]), 0.5 * (pts[1][0] + cx), 0.5 * (pts[1][1] + cy), stroke=p["shade"], sw=0.95, role="detail"))
        els.append(line(0.5 * (pts[0][0] + pts[1][0]), 0.5 * (pts[0][1] + pts[1][1]), 0.5 * (pts[5][0] + cx), 0.5 * (pts[5][1] + cy), stroke=p["shade"], sw=0.95, role="detail"))
        # Selective facet-adsorbed capping agent / active site dots on top (100) terrace
        for ax, ay in ((cx, cy - r * 0.5), (cx - 10.0, cy - r * 0.34), (cx + 10.0, cy - r * 0.34)):
            els.append(circle(ax, ay, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(path(arrow_d(cx, cy - r - 6.0, cx, cy - r * 0.62, head=2.8), fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
    return els


# 32. Solar Photocatalytic Water-Splitting Panel & Slurry Reactor
def r32_solar_water_splitting_reactor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    style = cfg.get("style", "panel")  # panel | slurry | dual_bed
    v_col, v_row = v % 5, v // 5
    # Solar photon rays coming from upper-left sun arc
    sun_x = 24.0 + v_row * 1.6
    els.append(circle(sun_x, 25.0, 5.8 + (v_col % 3) * 0.4, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour"))
    for rx, ry in ((38.0 + v_col, 38.0), (54.0 + v_col, 36.0), (70.0 + v_col, 38.0)):
        els.append(path(wavy_photon_d(rx - 10.0, ry - 14.0, rx, ry + 8.0, waves=2, amp=1.6, head=2.8), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.15, role="detail"))

    if style == "panel":
        # Inclined flat-panel photocatalytic water-splitting sheet reactor (SrTiO3:Al sheet)
        tilt = 12.0 + v_col * 1.9 + v_row * 0.7
        glass_pts = [(22.0, 88.0), (104.0, 88.0 - tilt * 2.1), (108.0, 98.0 - tilt * 2.1), (26.0, 98.0)]
        sheet_pts = [(26.0, 86.0), (100.0, 86.0 - tilt * 2.0), (102.0, 91.0 - tilt * 2.0), (28.0, 91.0)]
        els.append(polygon(glass_pts, fill=p["tint"], stroke=PG["stroke"], sw=1.4, role="contour"))
        els.append(polygon(sheet_pts, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        # Support stand legs
        els.append(line(32.0, 98.0, 32.0, 108.0, stroke=PG["stroke"], sw=1.35, role="contour"))
        els.append(line(94.0, 98.0 - tilt * 1.85, 94.0, 108.0, stroke=PG["stroke"], sw=1.35, role="contour"))
        els.append(line(24.0, 108.0, 104.0, 108.0, stroke=PG["shade"], sw=1.15, role="detail"))
        # Evolving H2 & O2 micro-bubbles rising off illuminated photocatalyst sheet
        n_b = 3 + (v_row % 3)
        b_h2 = [(36.0 + k * 14.0, 74.0 - k * 6.5 - v_col, 2.0) for k in range(n_b)]
        b_o2 = [(46.0 + k * 14.0, 68.0 - k * 6.0, 2.6) for k in range(3)]
        els.append(batch_dots(b_h2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))
        els.append(batch_dots(b_o2, fill=p3["tint"], stroke=p3["stroke"], sw=0.95))
    else:
        # Quartz-windowed particulate suspension / dual-bed photoreactor vessel
        els.append(rect(24.0, 44.0, 80.0, 60.0, rx=7.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
        liq_y = 53.0 + v_col * 1.8
        els.append(rect(26.0, liq_y, 76.0, 102.0 - liq_y, rx=5.5, fill=p["tint"], stroke="none"))
        if style == "dual_bed":
            sep_x = 64.0 + (v_row - 2) * 2.5
            els.append(line(sep_x, 44.0, sep_x, 104.0, stroke=p3["stroke"], sw=1.45, dash="3.5 2", role="contour"))
            cat_l = [(34.0 + k * 8.0, 76.0 + ((k + v_col) % 2) * 8.0, 2.8) for k in range(3 + (v_row % 2))]
            cat_r = [(sep_x + 10.0 + k * 8.0, 76.0 + ((k + v_row) % 2) * 8.0, 2.8) for k in range(3 + (v_col % 2))]
            els.append(batch_dots(cat_l, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
            els.append(batch_dots(cat_r, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        else:
            # Suspended cocatalyst-decorated semiconductor particles + stir bar
            n_cat = 5 + (v_row % 3)
            cat_s = [(34.0 + k * (58.0 / max(1, n_cat - 1)), 67.0 + ((k * 7 + v) % 4) * 6.0, 2.8) for k in range(n_cat)]
            els.append(batch_dots(cat_s, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
            els.append(rect(54.0, 95.0, 20.0, 4.5, rx=2.2, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.0))
        # Gas manifold outlet tubes
        els.append(polyline([(42.0, 44.0), (42.0, 32.0), (54.0, 24.0)], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polyline([(86.0, 44.0), (86.0, 32.0), (98.0, 24.0)], stroke=p3["stroke"], sw=1.2, role="detail"))
    return els


# ===========================================================================
# SECTION IV: GREEN CHEMISTRY, NON-CONVENTIONAL REACTORS & CIRCULARITY (33-40)
# ===========================================================================

# 33. Mechanochemical Ball-Mill Grinder Reactor (Mixer Mill & Planetary Mill)
def r33_mechanochemical_ball_mill(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mill = cfg.get("mill", "mixer")  # mixer | planetary | twin_screw
    v_col, v_row = v % 5, v // 5
    if mill == "planetary":
        # Top-down planetary ball mill: sun wheel rotating CW, milling jar rotating CCW with cascading grinding media
        cx, cy = 64.0, 64.0
        r_out = 40.5 + (v_col % 3) * 0.9
        els.append(circle(cx, cy, r_out, fill=PG["tint"], stroke=PG["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, r_out - 8.0, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.15, role="detail"))
        # Curved planetary orbit arrows (CW outer sun-wheel + CCW inner jar counter-rotation)
        orb = arc_pts(cx, cy, r_out + 2.5, r_out + 2.5, 205.0 + v_row * 4.0, 320.0 + v_row * 4.0, steps=14)
        els.append(path(smooth_d(orb), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        els.append(arrow_head_poly(orb[-1][0], orb[-1][1], 1.0, 0.5, 3.6, p2["base"], p2["stroke"]))
        inner_orb = arc_pts(cx, cy, r_out - 12.5, r_out - 12.5, 345.0, 235.0, steps=12)
        els.append(path(smooth_d(inner_orb), fill="none", stroke=p["shade"], sw=1.05, dash="3 2", role="detail"))
        # Powder bed crescent along inner jar wall
        els.append(path(smooth_d(arc_pts(cx, cy, r_out - 12.0, r_out - 12.0, 20.0, 170.0, steps=14)), fill="none", stroke=p3["base"], sw=1.65, role="contour"))
        # Cascading zirconia / stainless milling balls colliding inside jar
        n_balls = 5 + (v_col % 3)
        balls = [(cx + (11.5 + (k % 3) * 4.8) * math.cos(math.radians(k * 58.0 + v * 17.0)),
                  cy + (11.5 + (k % 3) * 4.8) * math.sin(math.radians(k * 58.0 + v * 17.0)),
                  5.0 - (k % 2) * 0.6) for k in range(n_balls)]
        els.append(batch_dots(balls, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Impact shockwave star lines + central drive hub
        els.append(path("M 56 58 L 62 62 M 64 54 L 64 60 M 72 58 L 66 62", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        els.append(circle(cx, cy, 3.4, fill=PG["base"], stroke=PG["stroke"], sw=1.0, role="detail"))
        return els

    # Horizontal vibratory mixer-mill stainless / zirconia capsule jar
    jar_tilt = (v_col - 2) * 2.5
    # Outer sealed capsule milling jar
    els.append(rect(22.0, 38.0 + jar_tilt * 0.4, 84.0, 52.0, rx=24.0, fill=PG["tint"], stroke=PG["stroke"], sw=1.55, role="contour"))
    # Inner milling cavity wall
    els.append(rect(28.0, 44.0 + jar_tilt * 0.4, 72.0, 40.0, rx=18.5, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.15, role="detail"))
    # Powder bed mound at bottom of jar
    els.append(
        path(
            f"M 34 {fmt(78 + jar_tilt * 0.4)} Q 64 {fmt(65 - v_row * 0.8 + jar_tilt * 0.4)} 94 {fmt(78 + jar_tilt * 0.4)} "
            f"Q 64 {fmt(86 + jar_tilt * 0.4)} 34 {fmt(78 + jar_tilt * 0.4)} Z",
            fill=p3["tint"],
            stroke=p3["stroke"],
            sw=1.1,
            role="detail",
        )
    )
    # High-energy milling balls impacting right wall & powder bed
    bx1 = 44.0 + v_col * 2.8
    bx2 = 79.0 - v_row * 2.2
    els.append(circle(bx1, 61.0 + jar_tilt * 0.4, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(bx2, 65.0 + jar_tilt * 0.4, 7.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Kinetic shock / impact arcs between balls and jar end-cap
    els.append(path(f"M {fmt(bx2 + 9.2)} 58 Q {fmt(bx2 + 12.2)} 64 {fmt(bx2 + 9.2)} 70", fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    # Bidirectional high-frequency oscillation arrows above & below jar
    els.append(path(arrow_d(34.0, 24.0, 94.0, 24.0, head=3.6), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(path(arrow_d(94.0, 104.0, 34.0, 104.0, head=3.6), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


# 34. Microwave & Sonochemical Cavitation Reactors
def r34_microwave_sonochemical(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "sonochemical")  # sonochemical | microwave
    v_col, v_row = v % 5, v // 5
    if mode == "microwave":
        # Pressurized borosilicate microwave vial inside metallic waveguide cavity with standing EM waves
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=5.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.45, role="contour"))
        els.append(rect(23.0, 27.0, 82.0, 74.0, rx=3.5, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.1, role="detail"))
        # Central sealed pressurized reaction tube
        vw = 24.0 + (v_row % 3) * 2.0
        vx0 = 64.0 - vw * 0.5
        els.append(rect(vx0, 32.0, vw, 62.0, rx=6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        liq_y = 53.0 + v_col * 2.4
        els.append(rect(vx0 + 2.0, liq_y, vw - 4.0, 92.0 - liq_y, rx=4.0, fill=p["tint"], stroke="none"))
        els.append(rect(54.0, 26.0, 20.0, 7.0, rx=2.0, fill=PG["base"], stroke=PG["stroke"], sw=1.2, role="contour"))
        # Standing microwave sinusoidal waves entering from left & right magnetron waveguides
        w_amp = 1.8 + (v_row % 3) * 0.5
        for wy in (47.0 + (v_row % 3), 65.0, 83.0 - (v_row % 3)):
            els.append(path(wavy_photon_d(25.0, wy, vx0 - 2.0, wy, waves=2 + (v_col % 2), amp=w_amp, head=2.8), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
            els.append(path(wavy_photon_d(103.0, wy, vx0 + vw + 2.0, wy, waves=2 + (v_col % 2), amp=w_amp, head=2.8), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        # Rotating dielectric dipole micro-arrows inside heated liquid
        els.append(batch_dots([(60.0, 70.0 + v_col, 2.2), (68.0, 78.0, 2.2), (63.0, 85.0 - v_row * 0.6, 2.2)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
        return els

    # Sonochemical ultrasonic horn probe immersed in liquid reaction vessel with cavitation bubbles
    # Outer glass reaction vessel
    els.append(rect(24.0, 42.0, 80.0, 64.0, rx=8.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    liq_y = 52.0 + v_col * 2.0
    els.append(rect(26.0, liq_y, 76.0, 104.0 - liq_y, rx=6.0, fill=p["tint"], stroke="none"))
    els.append(line(26.0, liq_y, 102.0, liq_y, stroke=p["base"], sw=1.15, role="detail"))

    # Piezoelectric transducer & tapered titanium ultrasonic horn descending into liquid
    horn_bot = 62.0 + v_row * 1.6
    els.append(rect(49.0, 18.0, 30.0, 15.0, rx=3.0, fill=PG["base"], stroke=PG["stroke"], sw=1.35, role="contour"))
    els.append(polygon([(55.0, 33.0), (73.0, 33.0), (69.0, horn_bot), (59.0, horn_bot)], fill=PG["shade"], stroke=PG["stroke"], sw=1.35, role="contour"))

    # Concentric acoustic pressure wave arcs radiating beneath horn tip
    for k, r_w in enumerate((9.0, 16.0, 23.0)):
        w_arc = arc_pts(64.0, horn_bot + 2.0, r_w, r_w * 0.72, 22.0, 158.0, steps=14)
        els.append(path(smooth_d(w_arc), fill="none", stroke=p["stroke"], sw=1.25 - k * 0.12, dash="3 2" if k == 2 else None, role="detail"))

    # Collapsing acoustic cavitation hot-spot microbubbles (implosion star + microjets)
    bubs = [(42.0 + v_col, 82.0, 3.2), (86.0 - v_row, 80.0, 3.0), (50.0 + v_row, 94.0, 2.6), (78.0 - v_col, 93.0, 2.8)]
    els.append(batch_dots(bubs, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.05, role="detail"))
    # Imploding hot-spot core bubble at center-bottom
    hx, hy = 64.0 + (v_col - 2) * 3.0, 89.0 + (v_row % 3) * 1.4
    els.append(circle(hx, hy, 5.2, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))
    els.append(circle(hx, hy, 2.2, fill=WHITE_LUMEN, stroke="none"))
    return els


# 35. Supercritical CO2 Extraction / Reaction Vessel
def r35_supercritical_co2_vessel(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "autoclave")  # autoclave | phase_inset | continuous_sc
    v_col, v_row = v % 5, v // 5
    # Thick-walled high-pressure stainless steel autoclave body with bolted flange lid
    els.append(rect(34.0, 36.0, 60.0, 68.0, rx=10.0, fill=PG["base"], stroke=PG["stroke"], sw=1.55, role="contour"))
    # Top bolted pressure flange cap
    els.append(rect(28.0, 28.0, 72.0, 10.0, rx=3.0, fill=PG["shade"], stroke=PG["stroke"], sw=1.4, role="contour"))
    els.append(batch_dots([(34.0, 33.0, 2.0), (94.0, 33.0, 2.0)], fill=WHITE_LUMEN, stroke=PG["stroke"], sw=0.9))

    # Inner supercritical fluid chamber / sapphire sight-glass window
    els.append(rect(42.0, 44.0, 44.0, 52.0, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Internal porous extraction basket with botanical/polymer substrate pellets
    bk_top = 60.0 + v_row * 1.8
    els.append(rect(48.0, bk_top, 32.0, 90.0 - bk_top, rx=3.0, fill=p2["tint"], stroke="none"))
    els.append(path(f"M 48 {fmt(bk_top)} L 80 {fmt(bk_top)} L 80 90 L 48 90 Z", fill="none", stroke=p2["stroke"], sw=1.2, dash="3 2", role="detail"))
    n_p = 4 + (v_col % 4)
    pellets = [(54.0 + (k % 3) * 9.5, bk_top + 7.5 + (k // 3) * 9.5, 2.8) for k in range(n_p)]
    els.append(batch_dots(pellets, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # Dense supercritical CO2 swirling streamlines above/through basket
    swirl = arc_pts(64.0, bk_top - 8.5, 13.5, 4.8, 155.0 + v_col * 8.0, 365.0 + v_col * 8.0, steps=16)
    els.append(path(smooth_d(swirl), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))

    # Top pressure gauge dial + left CO2 compressor inlet + right back-pressure expansion outlet
    els.append(line(64.0, 28.0, 64.0, 22.0, stroke=PG["stroke"], sw=1.25))
    els.append(circle(64.0, 21.0, 4.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.2, role="contour"))
    needle_ang = math.radians(-50.0 + v * 9.5)
    els.append(line(64.0, 21.0, 64.0 + 3.2 * math.cos(needle_ang), 21.0 + 3.2 * math.sin(needle_ang), stroke=p3["stroke"], sw=1.1))

    # High-pressure CO2 feed arrow (left) & expanded extract cyclone separator outlet (right)
    in_y = 54.0 + v_col * 2.2
    out_y = 48.0 + v_row * 2.2
    els.append(path(arrow_d(17.0, in_y, 33.0, in_y, head=3.4), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(arrow_d(95.0, out_y, 111.0, out_y, head=3.4), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
    # Mini P-T critical point badge on bottom-left outside wall
    if mode == "phase_inset":
        els.append(rect(18.0, 78.0, 22.0, 22.0, rx=2.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.05, role="detail"))
        els.append(path("M 21 97 L 28 91 L 34 84 M 28 91 L 30 81", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(34.0, 84.0, 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    return els


# 36. Direct Air Capture (DAC) Amine Sorbent Contactor
def r36_direct_air_capture(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "solid_sorbent")  # solid_sorbent | liquid_koh | swing_regen
    v_col, v_row = v % 5, v // 5
    n_fins = 4 + (v_col % 4)

    # Modular DAC contactor housing frame
    els.append(rect(34.0, 24.0, 58.0, 64.0, rx=4.5, fill=PG["tint"], stroke=PG["stroke"], sw=1.45, role="contour"))
    # Structured honeycomb / monolithic amine sorbent bed plates inside housing
    bed_h = 52.0 / n_fins
    for k in range(n_fins):
        by = 30.0 + k * bed_h
        els.append(rect(40.0, by, 46.0, max(3.5, bed_h - 3.2), rx=1.4, fill=p["base"] if k % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))

    # Left air-intake turbine fan bank drawing ambient 420 ppm CO2 air streams
    els.append(circle(24.0, 56.0, 8.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.3, role="contour"))
    for k in range(3):
        a = math.radians(k * 120.0 + v * 11.0)
        els.append(line(24.0, 56.0, 24.0 + 6.5 * math.cos(a), 56.0 + 6.5 * math.sin(a), stroke=PG["stroke"], sw=1.3, role="detail"))
    # Ambient air streamline arrows entering contactor from left & CO2-depleted clean air exiting right
    for ay in (38.0, 56.0, 74.0):
        els.append(path(arrow_d(92.0, ay, 110.0, ay, head=3.2), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    els.append(path(arrow_d(18.0, 38.0, 33.0, 38.0, head=3.0), fill="none", stroke=PG["shade"], sw=1.15, role="detail"))
    els.append(path(arrow_d(18.0, 74.0, 33.0, 74.0, head=3.0), fill="none", stroke=PG["shade"], sw=1.15, role="detail"))

    # Bottom desorption / concentrated CO2 collection manifold (TVSA thermal/vacuum swing)
    man_w = 38.0 + v_row * 2.2
    els.append(rect(63.0 - man_w * 0.5, 88.0, man_w, 12.0, rx=3.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
    els.append(path(arrow_d(63.0, 88.0, 63.0, 108.0, head=3.6), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
    # Captured CO2 gas dots exiting bottom header
    n_cd = 3 + (v_row % 3)
    els.append(batch_dots([(63.0 - (man_w * 0.34) + k * (man_w * 0.68 / max(1, n_cd - 1)), 94.0, 2.1) for k in range(n_cd)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    if mode == "swing_regen":
        # Thermal regeneration heat-wave arcs on top of contactor
        h_cmds = [f"M {fmt(46 + k * 14)} 21 Q {fmt(49 + k * 14)} 17 {fmt(52 + k * 14)} 21" for k in range(3)]
        els.append(path(" ".join(h_cmds), fill="none", stroke=P["terracotta"]["stroke"], sw=1.2, role="detail"))
    return els


# 37. Plastic Depolymerization & Closed-Loop Chemical Upcycling
def r37_plastic_upcycling_loop(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    v_col, v_row = v % 5, v // 5
    cx, cy = 64.0, 64.0
    rad = 30.5 + v_col * 1.1
    rot0 = (v_row - 2) * 7.0 + v_col * 1.5

    # Closed 3-stage circular upcycling loop (Waste Polymer -> Catalytic Cleavage -> Pure Monomers -> Repolymerization)
    for k, col in enumerate((p, p2, p3)):
        a0 = -90.0 + rot0 + k * 120.0 + 18.0
        a1 = -90.0 + rot0 + (k + 1) * 120.0 - 18.0
        pts = arc_pts(cx, cy, rad, rad, a0, a1, steps=16)
        els.append(path(smooth_d(pts), fill="none", stroke=col["stroke"], sw=1.55, role="contour"))
        els.append(arrow_head_poly(pts[-1][0], pts[-1][1], pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1], 4.2, col["base"], col["stroke"]))

    # Station 1 (Top): Polymer macromolecular chain ribbon (4..5 linked bead repeat units)
    n_u = 4 + (v_row % 2)
    poly_pts = [(46.0 + k * (36.0 / max(1, n_u - 1)), 28.0 + (k % 2) * (4.5 + v_col * 0.4)) for k in range(n_u)]
    els.append(polyline(poly_pts, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(batch_dots([(x, y, 3.8) for x, y in poly_pts], fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))

    # Station 2 (Bottom-Right): Catalytic cleavage / depolymerization scissor-bond break into free monomers
    mx, my = 91.0, 81.0
    els.append(circle(mx, my, 12.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(batch_dots([(mx - 4.5, my - 3.5, 3.0), (mx + 4.5, my - 3.5, 3.0), (mx, my + 5.0, 3.0)], fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    # Bond cleavage dashed shear line
    els.append(line(mx - 6.0, my + 2.0, mx + 6.0, my - 6.0, stroke=p3["stroke"], sw=1.2, dash="2.2 1.8", role="detail"))

    # Station 3 (Bottom-Left): Purified repolymerization monomer pool / virgin resin pellet
    rx, ry = 37.0, 81.0
    els.append(polygon(regular_polygon_pts(rx, ry, 11.2, 6, rot_deg=rot0), fill=p3["tint"], stroke=p3["stroke"], sw=1.35, role="contour"))
    els.append(polygon(regular_polygon_pts(rx, ry, 5.6, 6, rot_deg=rot0), fill=p3["base"], stroke=p3["stroke"], sw=1.05, role="detail"))

    # Central catalytic star / upcycling hub
    els.append(circle(cx, cy, 8.2, fill=PG["tint"], stroke=PG["stroke"], sw=1.2, role="contour"))
    els.append(polygon(regular_polygon_pts(cx, cy, 4.4, 4, rot_deg=45.0 + rot0), fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    return els


# 38. LCA Cradle-to-Grave / Cradle-to-Cradle Circularity Wheel
def r38_lca_circularity_wheel(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    v_col, v_row = v % 5, v // 5
    n_seg = 4 + (v_col % 3)  # 4, 5, or 6 life-cycle stages
    cx, cy = 64.0, 64.0
    r_out = 39.0 + (v_row % 4) * 1.0
    r_in = 22.0 + (v_col % 3) * 0.9
    gap_deg = 7.0
    span = 360.0 / n_seg
    rot_w = -90.0 + v_row * 9.0
    seg_pals = [p, p2, p3, P["muted_ochre"], P["dusty_plum"], PG]

    # Segmented concentric annular circularity wheel wedges
    for k in range(n_seg):
        a0 = rot_w + k * span + gap_deg * 0.5
        a1 = rot_w + (k + 1) * span - gap_deg * 0.5
        outer_arc = arc_pts(cx, cy, r_out, r_out, a0, a1, steps=12)
        inner_arc = list(reversed(arc_pts(cx, cy, r_in, r_in, a0, a1, steps=12)))
        col = seg_pals[k % len(seg_pals)]
        els.append(path(poly_d(outer_arc + inner_arc, closed=True), fill=col["tint"], stroke=col["stroke"], sw=1.35, role="contour"))
        # Directional arrowhead along midpoint of each annular segment
        amid = math.radians(0.5 * (a0 + a1))
        rm = 0.5 * (r_out + r_in)
        ax, ay = cx + rm * math.cos(amid), cy + rm * math.sin(amid)
        els.append(arrow_head_poly(ax, ay, -math.sin(amid), math.cos(amid), 4.0, col["base"], col["stroke"]))

    # Central circularity index gauge (inner ring + circularity fraction arc + center node)
    els.append(circle(cx, cy, r_in - 4.5, fill=WHITE_LUMEN, stroke=PG["shade"], sw=1.15, role="detail"))
    circ_frac = 0.50 + v * 0.018
    g_arc = arc_pts(cx, cy, r_in - 8.5, r_in - 8.5, -90.0, -90.0 + 360.0 * circ_frac, steps=20)
    els.append(path(smooth_d(g_arc), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(circle(cx, cy, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))

    # Optional linear-to-waste exit stub for cradle-to-grave vs zero-waste closed loop
    if cfg.get("grave_leak", v % 3 == 0):
        els.append(path(arrow_d(cx + r_out - 2.0, cy + 16.0, 110.0, 96.0, head=3.2), fill="none", stroke=PG["shade"], sw=1.15, dash="3 2", role="detail"))
    return els


# 39. Atom Economy & E-Factor Green Metrics Balance
def r39_atom_economy_efactor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ae_frac = 0.46 + v * 0.020  # 25 distinct atom economy fractions 46%..94%
    tilt_deg = -18.0 * (ae_frac - 0.5)  # beam tilts toward heavier desired product pan on left

    # Precision analytical balance pillar & base
    els.append(polygon([(48.0, 106.0), (80.0, 106.0), (72.0, 97.0), (56.0, 97.0)], fill=PG["base"], stroke=PG["stroke"], sw=1.4, role="contour"))
    els.append(line(64.0, 97.0, 64.0, 44.0, stroke=PG["stroke"], sw=1.55, role="contour"))
    els.append(polygon([(59.0, 44.0), (69.0, 44.0), (64.0, 36.0)], fill=PG["shade"], stroke=PG["stroke"], sw=1.2, role="contour"))

    # Tilted balance beam
    rad = math.radians(tilt_deg)
    beam_hw = 32.0 + (v % 3) * 1.4
    bx_l, by_l = 64.0 - beam_hw * math.cos(rad), 42.0 - beam_hw * math.sin(rad)
    bx_r, by_r = 64.0 + beam_hw * math.cos(rad), 42.0 + beam_hw * math.sin(rad)
    els.append(line(bx_l, by_l, bx_r, by_r, stroke=PG["stroke"], sw=1.6, role="contour"))
    els.append(circle(64.0, 42.0, 3.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.2, role="contour"))

    # Left pan (Desired Green Product — larger stack of green/teal blocks)
    pan_l_y = cl(by_l + 24.0, 52.0, 86.0)
    els.append(polyline([(bx_l - 11.0, pan_l_y), (bx_l, by_l), (bx_l + 11.0, pan_l_y)], stroke=PG["shade"], sw=1.05, role="detail"))
    els.append(path(f"M {fmt(bx_l - 13.0)} {fmt(pan_l_y)} Q {fmt(bx_l)} {fmt(pan_l_y + 7.5)} {fmt(bx_l + 13.0)} {fmt(pan_l_y)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Desired product molecule cluster on left pan
    n_prod = 3 + (v % 4)
    prod_pts = [(bx_l - 6.0 + k * (12.0 / max(1, n_prod - 1)), pan_l_y - 4.0 - (k % 2) * 4.5, 3.0) for k in range(n_prod)]
    els.append(batch_dots(prod_pts, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))

    # Right pan (Byproduct / Waste E-factor load — smaller light stack)
    pan_r_y = cl(by_r + 24.0, 52.0, 86.0)
    els.append(polyline([(bx_r - 11.0, pan_r_y), (bx_r, by_r), (bx_r + 11.0, pan_r_y)], stroke=PG["shade"], sw=1.05, role="detail"))
    els.append(path(f"M {fmt(bx_r - 13.0)} {fmt(pan_r_y)} Q {fmt(bx_r)} {fmt(pan_r_y + 7.5)} {fmt(bx_r + 13.0)} {fmt(pan_r_y)} Z", fill=p3["tint"], stroke=p3["stroke"], sw=1.35, role="contour"))
    waste_n = 1 if ae_frac > 0.78 else (2 if ae_frac > 0.60 else 3)
    waste_pts = [(bx_r + (k - 0.5 * (waste_n - 1)) * 5.6, pan_r_y - 3.6, 2.4) for k in range(waste_n)]
    els.append(batch_dots(waste_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))

    # Top horizontal Atom Economy / PMI fractional stacked bar gauge (green product vs waste fraction)
    bar_w = 82.0
    green_w = bar_w * ae_frac
    els.append(rect(23.0, 18.0, green_w, 9.5, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(23.0 + green_w, 18.0, bar_w - green_w, 9.5, rx=2.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
    return els


# 40. Green Solvent Nanofiltration Membrane & Biphasic Catalyst Recovery
def r40_green_solvent_separation(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "nanofiltration")  # nanofiltration | biphasic | pervaporation
    v_col, v_row = v % 5, v // 5
    if mode == "biphasic":
        # Biphasic green solvent decanter (aqueous/ionic-liquid catalyst phase + upper clean organic product phase)
        els.append(rect(28.0, 26.0, 56.0, 74.0, rx=9.0, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.5, role="contour"))
        split_y = 58.0 + v_col * 2.2
        top_y = 35.0 + v_row * 1.4
        # Upper product organic/scCO2/bio-solvent layer
        els.append(rect(30.0, top_y, 52.0, split_y - top_y, rx=2.0, fill=p2["tint"], stroke="none"))
        # Lower immobilized catalyst ionic-liquid / aqueous phase
        els.append(rect(30.0, split_y, 52.0, 98.0 - split_y, rx=6.0, fill=p["tint"], stroke="none"))
        els.append(line(30.0, split_y, 82.0, split_y, stroke=p["stroke"], sw=1.35, role="contour"))
        # Retained homogeneous catalyst complexes in lower phase
        n_c = 3 + (v_row % 3)
        cat_pts = [(38.0 + k * (36.0 / max(1, n_c - 1)), split_y + 11.0 + (k % 2) * 9.0, 3.4) for k in range(n_c)]
        els.append(batch_dots(cat_pts, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        # Extracted pure product droplets in upper phase
        n_pr = 3 + (v_col % 3)
        prod_pts = [(39.0 + k * (34.0 / max(1, n_pr - 1)), top_y + 9.0 + (k % 2) * 5.0, 2.4) for k in range(n_pr)]
        els.append(batch_dots(prod_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        # Product take-off stream (top-right) & catalyst recycle loop back to feed (bottom-right -> left)
        els.append(path(arrow_d(84.0, top_y + 10.0, 110.0, top_y + 10.0, head=3.5), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(polyline([(56.0, 100.0), (56.0, 108.0), (19.0, 108.0), (19.0, split_y - 2.0), (28.0, split_y - 2.0)], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(arrow_head_poly(28.0, split_y - 2.0, 1.0, 0.0, 3.6, p["base"], p["stroke"]))
        return els

    # Organic Solvent Nanofiltration (OSN) / Pervaporation cross-flow membrane module
    els.append(rect(22.0, 30.0, 84.0, 58.0, rx=5.5, fill=WHITE_LUMEN, stroke=PG["stroke"], sw=1.45, role="contour"))
    mem_y = 55.0 + v_col * 2.2
    # Retentate upper channel & permeate lower channel
    els.append(rect(24.0, 32.0, 80.0, mem_y - 34.0, rx=3.5, fill=p["tint"], stroke="none"))
    els.append(rect(24.0, mem_y + 4.0, 80.0, 82.0 - mem_y, rx=3.5, fill=p2["tint"], stroke="none"))
    # Selective nanofiltration membrane sheet with sub-nm pore slits
    els.append(rect(22.0, mem_y - 2.0, 84.0, 5.5, rx=1.2, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))

    # Large catalyst molecules retained & recycled in retentate vs small solvent/product passing into permeate
    n_big = 3 + (v_row % 3)
    n_sm = 3 + ((v_col + v_row) % 3)
    big_cat = [(34.0 + k * (56.0 / max(1, n_big - 1)), mem_y - 11.5 - (k % 2) * 4.5, 4.2) for k in range(n_big)]
    small_perm = [(36.0 + k * (52.0 / max(1, n_sm - 1)), mem_y + 13.0 + (k % 2) * 3.8, 2.2) for k in range(n_sm)]
    els.append(batch_dots(big_cat, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(batch_dots(small_perm, fill=p2["base"], stroke=p2["stroke"], sw=0.95))

    # Cross-flow retentate arrow + downward selective permeation arrows + solvent recovery return loop
    els.append(path(arrow_d(16.5, mem_y - 13.0, 111.0, mem_y - 13.0, head=3.5), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    for px in (42.0 + v_row * 1.2, 64.0, 86.0 - v_row * 1.2):
        els.append(path(arrow_d(px, mem_y - 5.0, px, mem_y + 11.0, head=2.8), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    # Recovered green solvent recycle loop along bottom
    els.append(polyline([(88.0 - v_col, 88.0), (88.0 - v_col, 104.0), (32.0 + v_row, 104.0), (32.0 + v_row, 88.0)], stroke=p2["stroke"], sw=1.3, dash="3.5 2", role="detail"))
    els.append(arrow_head_poly(32.0 + v_row, 89.0, 0.0, -1.0, 3.6, p2["base"], p2["stroke"]))
    return els


# Registry of all 40 genuinely distinct scientific archetype renderers
ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "three_electrode_cell": r01_three_electrode_cell,
    "cyclic_voltammetry": r02_cyclic_voltammetry,
    "eis_nyquist_bode": r03_eis_nyquist_bode,
    "tafel_butler_volmer": r04_tafel_butler_volmer,
    "rde_rrde_hydrodynamic": r05_rde_rrde_hydrodynamic,
    "secm_microelectrode": r06_secm_microelectrode,
    "pourbaix_diagram": r07_pourbaix_diagram,
    "marcus_electron_transfer": r08_marcus_electron_transfer,
    "spectroelectrochemistry": r09_spectroelectrochemistry,
    "h_cell_electrolyzer": r10_h_cell_electrolyzer,
    "pem_electrolyzer_fuel_cell": r11_pem_electrolyzer_fuel_cell,
    "soec_sofc_ceramic": r12_soec_sofc_ceramic,
    "co2rr_gde_triple_phase": r13_co2rr_gde_triple_phase,
    "li_ion_intercalation_sei": r14_li_ion_intercalation_sei,
    "solid_state_dendrite": r15_solid_state_dendrite,
    "redox_flow_battery": r16_redox_flow_battery,
    "edlc_supercapacitor": r17_edlc_supercapacitor,
    "nrr_haber_bosch": r18_nrr_haber_bosch,
    "solar_cell_band_alignment": r19_solar_cell_band_alignment,
    "photocatalytic_z_scheme": r20_photocatalytic_z_scheme,
    "photoredox_cycle": r21_photoredox_cycle,
    "microchannel_photoreactor": r22_microchannel_photoreactor,
    "sabatier_volcano_catalyst": r23_sabatier_volcano_catalyst,
    "single_atom_catalyst_mn4": r24_single_atom_catalyst_mn4,
    "zeolite_shape_selective": r25_zeolite_shape_selective,
    "mof_cof_reticular": r26_mof_cof_reticular,
    "organometallic_cross_coupling": r27_organometallic_cross_coupling,
    "chiral_ligand_pocket": r28_chiral_ligand_pocket,
    "biocatalytic_enzyme_cascade": r29_biocatalytic_enzyme_cascade,
    "surface_adsorption_mechanism": r30_surface_adsorption_mechanism,
    "core_shell_facet_nanocatalyst": r31_core_shell_facet_nanocatalyst,
    "solar_water_splitting_reactor": r32_solar_water_splitting_reactor,
    "mechanochemical_ball_mill": r33_mechanochemical_ball_mill,
    "microwave_sonochemical": r34_microwave_sonochemical,
    "supercritical_co2_vessel": r35_supercritical_co2_vessel,
    "direct_air_capture": r36_direct_air_capture,
    "plastic_upcycling_loop": r37_plastic_upcycling_loop,
    "lca_circularity_wheel": r38_lca_circularity_wheel,
    "atom_economy_efactor": r39_atom_economy_efactor,
    "green_solvent_separation": r40_green_solvent_separation,
}


# ===========================================================================
# CURATED 1,000-ICON SCIENTIFIC CATALOG (40 Archetypes x 25 Domain Variants)
# Each entry: (slug_suffix, title, cfg_overrides, palette_override_or_None)
# ===========================================================================

ARCHETYPE_META: Dict[str, Tuple[str, str, List[str], List[str]]] = {
    # archetype: (default_category, default_palette, base_tags, base_ontology)
    "three_electrode_cell": ("labware-assays", "slate_blue", ["electrochemistry", "three_electrode_cell", "luggin_capillary", "potentiostat"], ["CHMO:0000001", "NCIT:C49927"]),
    "cyclic_voltammetry": ("labware-assays", "slate_blue", ["cyclic_voltammetry", "voltammetry", "redox_kinetics", "electroanalysis"], ["CHMO:0000015", "FIX:0000090"]),
    "eis_nyquist_bode": ("labware-assays", "dusty_plum", ["impedance_spectroscopy", "nyquist_plot", "bode_plot", "randles_circuit"], ["CHMO:0000037", "FIX:0000091"]),
    "tafel_butler_volmer": ("labware-assays", "terracotta", ["tafel_plot", "butler_volmer", "overpotential", "electrokinetics"], ["FIX:0000092", "CHMO:0000002"]),
    "rde_rrde_hydrodynamic": ("labware-assays", "slate_blue", ["rde", "rrde", "hydrodynamic_voltammetry", "koutecky_levich"], ["CHMO:0000027", "NCIT:C49927"]),
    "secm_microelectrode": ("labware-assays", "dusty_plum", ["secm", "ultramicroelectrode", "scanning_probe", "electrochemical_microscopy"], ["CHMO:0000127", "NCIT:C17814"]),
    "pourbaix_diagram": ("labware-assays", "sage_teal", ["pourbaix_diagram", "potential_ph", "thermodynamic_stability", "corrosion"], ["FIX:0000094", "CHEBI:33250"]),
    "marcus_electron_transfer": ("signaling-arrows", "dusty_plum", ["marcus_theory", "electron_transfer", "reorganization_energy", "inverted_region"], ["MOP:0000592", "FIX:0000095"]),
    "spectroelectrochemistry": ("labware-assays", "dusty_plum", ["spectroelectrochemistry", "operando_cell", "in_situ_spectroscopy"], ["CHMO:0000228", "CHMO:0000656"]),
    "h_cell_electrolyzer": ("labware-assays", "slate_blue", ["h_cell", "membrane_electrolyzer", "divided_cell", "electrosynthesis"], ["CHMO:0000001", "NCIT:C49927"]),
    "pem_electrolyzer_fuel_cell": ("receptors-membranes", "slate_blue", ["pem_electrolyzer", "pemfc", "mea_stack", "proton_exchange_membrane"], ["CHEBI:18276", "NCIT:C62230"]),
    "soec_sofc_ceramic": ("receptors-membranes", "terracotta", ["soec", "sofc", "solid_oxide", "ysz_ceramic"], ["CHEBI:15379", "NCIT:C62230"]),
    "co2rr_gde_triple_phase": ("receptors-membranes", "terracotta", ["co2rr", "gas_diffusion_electrode", "triple_phase_boundary", "co2_reduction"], ["CHEBI:16526", "MOP:0000592"]),
    "li_ion_intercalation_sei": ("receptors-membranes", "lab_graphite", ["lithium_ion_battery", "intercalation", "sei_layer", "energy_storage"], ["CHEBI:49713", "NCIT:C62230"]),
    "solid_state_dendrite": ("receptors-membranes", "lab_graphite", ["solid_state_battery", "lithium_dendrite", "ceramic_electrolyte", "interlayer"], ["CHEBI:49713", "NCIT:C62230"]),
    "redox_flow_battery": ("labware-assays", "slate_blue", ["redox_flow_battery", "grid_storage", "dual_tank_stack", "electrolyte_flow"], ["CHMO:0000001", "NCIT:C62230"]),
    "edlc_supercapacitor": ("receptors-membranes", "lab_graphite", ["supercapacitor", "edlc", "electric_double_layer", "stern_gouy_chapman"], ["FIX:0000096", "NCIT:C62230"]),
    "nrr_haber_bosch": ("proteins-molecules", "sage_teal", ["nitrogen_reduction", "nrr", "haber_bosch", "ammonia_synthesis"], ["CHEBI:17997", "CHEBI:16134"]),
    "solar_cell_band_alignment": ("signaling-arrows", "muted_ochre", ["perovskite_solar_cell", "dssc", "band_alignment", "photovoltaics"], ["FIX:0000097", "NCIT:C62230"]),
    "photocatalytic_z_scheme": ("signaling-arrows", "muted_ochre", ["photocatalysis", "z_scheme", "heterojunction", "charge_separation"], ["MOP:0000592", "FIX:0000098"]),
    "photoredox_cycle": ("signaling-arrows", "muted_ochre", ["photoredox", "catalytic_cycle", "single_electron_transfer", "led_photoreactor"], ["MOP:0000592", "CHEBI:35223"]),
    "microchannel_photoreactor": ("labware-assays", "muted_ochre", ["flow_photochemistry", "microchannel_photoreactor", "continuous_flow", "led_array"], ["CHMO:0002798", "NCIT:C49927"]),
    "sabatier_volcano_catalyst": ("proteins-molecules", "terracotta", ["heterogeneous_catalysis", "sabatier_volcano", "supported_nanoparticle", "adsorption_energy"], ["CHEBI:35223", "FIX:0000099"]),
    "single_atom_catalyst_mn4": ("proteins-molecules", "dusty_plum", ["single_atom_catalyst", "m_n4_site", "graphene_coordination", "electrocatalysis"], ["CHEBI:35223", "CHEBI:36973"]),
    "zeolite_shape_selective": ("proteins-molecules", "sage_teal", ["zeolite", "shape_selective_catalysis", "microporous_cage", "bronsted_acid"], ["CHEBI:35223", "CHEBI:33579"]),
    "mof_cof_reticular": ("proteins-molecules", "sage_teal", ["mof", "cof", "reticular_chemistry", "porous_framework"], ["CHEBI:35223", "NCIT:C62230"]),
    "organometallic_cross_coupling": ("signaling-arrows", "dusty_plum", ["cross_coupling", "organometallic_catalysis", "oxidative_addition", "reductive_elimination"], ["MOP:0000543", "CHEBI:35223"]),
    "chiral_ligand_pocket": ("proteins-molecules", "dusty_plum", ["asymmetric_catalysis", "chiral_ligand", "enantioselective", "transition_state"], ["CHEBI:35223", "MOP:0000543"]),
    "biocatalytic_enzyme_cascade": ("signaling-arrows", "sage_teal", ["biocatalysis", "enzyme_cascade", "cofactor_regeneration", "green_synthesis"], ["GO:0003824", "CHEBI:35223"]),
    "surface_adsorption_mechanism": ("signaling-arrows", "terracotta", ["surface_catalysis", "langmuir_hinshelwood", "eley_rideal", "chemisorption"], ["MOP:0000592", "CHEBI:35223"]),
    "core_shell_facet_nanocatalyst": ("proteins-molecules", "terracotta", ["nanocatalyst", "core_shell", "facet_engineering", "nanoframe"], ["CHEBI:35223", "NCIT:C62230"]),
    "solar_water_splitting_reactor": ("labware-assays", "muted_ochre", ["solar_hydrogen", "water_splitting", "photocatalytic_reactor", "artificial_photosynthesis"], ["CHEBI:18276", "CHEBI:15377"]),
    "mechanochemical_ball_mill": ("labware-assays", "lab_graphite", ["mechanochemistry", "ball_mill", "solvent_free_synthesis", "green_chemistry"], ["CHMO:0002798", "NCIT:C49927"]),
    "microwave_sonochemical": ("labware-assays", "terracotta", ["microwave_reactor", "sonochemistry", "acoustic_cavitation", "process_intensification"], ["CHMO:0002798", "NCIT:C49927"]),
    "supercritical_co2_vessel": ("labware-assays", "sage_teal", ["supercritical_co2", "high_pressure_extraction", "green_solvent", "autoclave"], ["CHEBI:16526", "CHMO:0002798"]),
    "direct_air_capture": ("labware-assays", "sage_teal", ["direct_air_capture", "dac", "amine_sorbent", "carbon_removal"], ["CHEBI:16526", "NCIT:C62230"]),
    "plastic_upcycling_loop": ("signaling-arrows", "sage_teal", ["plastic_upcycling", "chemical_depolymerization", "closed_loop_recycling", "circular_polymers"], ["CHEBI:60027", "NCIT:C62230"]),
    "lca_circularity_wheel": ("signaling-arrows", "sage_teal", ["life_cycle_assessment", "lca", "circular_economy", "cradle_to_cradle"], ["NCIT:C62230", "MeSH:D004784"]),
    "atom_economy_efactor": ("labware-assays", "sage_teal", ["atom_economy", "e_factor", "green_chemistry_metrics", "process_mass_intensity"], ["NCIT:C62230", "FIX:0000099"]),
    "green_solvent_separation": ("receptors-membranes", "sage_teal", ["organic_solvent_nanofiltration", "biphasic_catalysis", "catalyst_recovery", "green_separation"], ["CHEBI:35223", "CHMO:0002798"]),
}

CATALOG_SPECS: Dict[str, List[Tuple[str, str, Dict[str, Any], str | None]]] = {
    "three_electrode_cell": [
        ("3elec_gc_agcl_pt_coil", "Three-electrode glassy carbon cell with Ag/AgCl Luggin capillary and Pt coil", {"we_style": "disk", "ce_style": "coil", "purge": True, "stir": True}, "slate_blue"),
        ("3elec_pt_disk_rhe_mesh", "Three-electrode Pt disk cell with reversible hydrogen reference and Pt mesh", {"we_style": "disk", "ce_style": "mesh", "purge": True, "stir": False}, "slate_blue"),
        ("3elec_au_foil_sce_rod", "Three-electrode Au foil cell with saturated calomel electrode and graphite rod", {"we_style": "foil", "ce_style": "rod", "purge": True, "stir": True}, "muted_ochre"),
        ("3elec_ito_glass_ag_wire", "Three-electrode ITO photoanode cell with pseudo-reference and Pt flag", {"we_style": "foil", "ce_style": "flag", "purge": False, "stir": True}, "sage_teal"),
        ("3elec_cu_foil_co2_purge", "Three-electrode Cu foil CO2-purged electrochemical reduction cell", {"we_style": "foil", "ce_style": "mesh", "purge": True, "stir": True}, "terracotta"),
        ("3elec_ni_foam_hg_hgo", "Three-electrode Ni foam alkaline OER cell with Hg/HgO Luggin reference", {"we_style": "mesh", "ce_style": "coil", "purge": True, "stir": False}, "sage_teal"),
        ("3elec_carbon_cloth_ce_rod", "Three-electrode carbon cloth biofilm cell with graphite counter rod", {"we_style": "mesh", "ce_style": "rod", "purge": False, "stir": True}, "lab_graphite"),
        ("3elec_pt_ume_micro_cell", "Three-electrode Pt ultramicroelectrode low-volume electrochemical cell", {"we_style": "micro", "ce_style": "coil", "purge": True, "stir": False}, "dusty_plum"),
        ("3elec_bdd_boron_diamond", "Three-electrode boron-doped diamond wide-window electrochemical cell", {"we_style": "disk", "ce_style": "flag", "purge": True, "stir": True}, "lab_graphite"),
        ("3elec_nonaqueous_ag_no3", "Three-electrode non-aqueous acetonitrile cell with Ag/Ag+ Luggin probe", {"we_style": "rod", "ce_style": "coil", "purge": True, "stir": True}, "dusty_plum"),
        ("3elec_h2so4_acid_her", "Three-electrode acidic H2SO4 HER cell with close-coupled Luggin tip", {"we_style": "disk", "ce_style": "rod", "purge": True, "stir": False}, "slate_blue"),
        ("3elec_koh_alkaline_oer", "Three-electrode alkaline KOH OER cell with PTFE vessel and Luggin capillary", {"we_style": "mesh", "ce_style": "flag", "purge": True, "stir": True}, "sage_teal"),
        ("3elec_co2_khco3_buffer", "Three-electrode KHCO3 bicarbonate cell with CO2 sparger and Ag/AgCl", {"we_style": "foil", "ce_style": "coil", "purge": True, "stir": True}, "terracotta"),
        ("3elec_ionic_liquid_micro", "Three-electrode ionic liquid microcell with Pt microdisk working electrode", {"we_style": "micro", "ce_style": "flag", "purge": False, "stir": False}, "dusty_plum"),
        ("3elec_jacketed_thermostated", "Thermostated three-electrode electrochemical cell with magnetic stirring", {"we_style": "disk", "ce_style": "mesh", "purge": True, "stir": True}, "slate_blue"),
        ("3elec_glovebox_li_ref", "Anhydrous glovebox three-electrode cell with Li metal reference electrode", {"we_style": "foil", "ce_style": "rod", "purge": False, "stir": True}, "lab_graphite"),
        ("3elec_fep_lined_hf", "Corrosion-resistant three-electrode cell with Luggin salt bridge", {"we_style": "rod", "ce_style": "mesh", "purge": True, "stir": False}, "muted_ochre"),
        ("3elec_oxygen_saturated_orr", "O2-saturated three-electrode oxygen reduction reaction analytical cell", {"we_style": "disk", "ce_style": "coil", "purge": True, "stir": True}, "slate_blue"),
        ("3elec_argon_deaerated", "Ar-deaerated three-electrode voltammetry cell with gas blanket", {"we_style": "rod", "ce_style": "flag", "purge": True, "stir": False}, "sage_teal"),
        ("3elec_screen_printed_strip", "Three-electrode planar strip sensor immersed in stirred electrolyte cell", {"we_style": "foil", "ce_style": "rod", "purge": False, "stir": True}, "dusty_plum"),
        ("3elec_ti_mesh_ir_anode", "Three-electrode IrOx-coated Ti mesh anode electrochemical test cell", {"we_style": "mesh", "ce_style": "coil", "purge": True, "stir": True}, "terracotta"),
        ("3elec_fe_nc_catalyst_ink", "Three-electrode drop-cast Fe-N-C catalyst ink glassy carbon cell", {"we_style": "disk", "ce_style": "rod", "purge": True, "stir": False}, "lab_graphite"),
        ("3elec_mercury_drop_hmde", "Three-electrode hanging drop microelectrode trace voltammetry cell", {"we_style": "micro", "ce_style": "mesh", "purge": True, "stir": True}, "slate_blue"),
        ("3elec_molten_salt_high_t", "High-temperature three-electrode molten salt electrolysis cell", {"we_style": "rod", "ce_style": "coil", "purge": False, "stir": False}, "terracotta"),
        ("3elec_biosensor_enzyme_we", "Three-electrode enzyme-modified bioelectrocatalysis cell with stirrer", {"we_style": "disk", "ce_style": "flag", "purge": True, "stir": True}, "sage_teal"),
    ],
    "cyclic_voltammetry": [
        ("cv_reversible_ferrocene", "Reversible one-electron ferrocene/ferrocenium duck cyclic voltammogram", {"mode": "reversible"}, "slate_blue"),
        ("cv_reversible_ferricyanide", "Reversible aqueous ferricyanide/ferrocyanide Randles-Sevcik CV curve", {"mode": "reversible"}, "sage_teal"),
        ("cv_quasireversible_wide_ep", "Quasi-reversible cyclic voltammogram with widened peak separation Delta Ep", {"mode": "quasirev"}, "dusty_plum"),
        ("cv_irreversible_oxidation", "Chemically irreversible anodic oxidation cyclic voltammogram", {"mode": "irreversible"}, "terracotta"),
        ("cv_irreversible_reduction", "Irreversible cathodic reductive cleavage cyclic voltammogram", {"mode": "irreversible"}, "muted_ochre"),
        ("cv_multiscan_randles_sevcik", "Multi-scan-rate nested cyclic voltammogram family for diffusion scaling", {"mode": "multiscan"}, "slate_blue"),
        ("cv_multiscan_capacitive", "Multi-scan-rate cyclic voltammogram distinguishing diffusion vs surface control", {"mode": "multiscan"}, "sage_teal"),
        ("cv_catalytic_ec_prime_wave", "Electrocatalytic EC-prime S-shaped sigmoidal cyclic voltammogram", {"mode": "catalytic"}, "terracotta"),
        ("cv_catalytic_her_molecular", "Molecular HER electrocatalysis S-wave cyclic voltammogram with foot-of-wave", {"mode": "catalytic"}, "slate_blue"),
        ("cv_catalytic_co2rr_onset", "Homogeneous CO2RR catalytic wave overlay on blank redox CV", {"mode": "catalytic"}, "muted_ochre"),
        ("cv_adsorbed_monolayer_sym", "Surface-confined redox monolayer symmetric mirror-image cyclic voltammogram", {"mode": "adsorbed"}, "dusty_plum"),
        ("cv_pt_hupd_adsorption", "Surface-adsorbed hydrogen underpotential deposition symmetric CV peaks", {"mode": "adsorbed"}, "slate_blue"),
        ("cv_two_electron_quinone", "Two-electron sequential quinone/semiquinone/hydroquinone double-wave CV", {"mode": "two_electron"}, "sage_teal"),
        ("cv_two_electron_viologen", "Two-step reversible viologen dication cyclic voltammogram", {"mode": "two_electron"}, "dusty_plum"),
        ("cv_anodic_stripping_asv", "Anodic stripping voltammetry sharp trace-metal oxidation peak", {"mode": "stripping"}, "terracotta"),
        ("cv_co_stripping_ecsa", "CO-stripping voltammetry peak for electrochemically active surface area", {"mode": "stripping"}, "lab_graphite"),
        ("cv_ec_mechanism_followup", "EC mechanism cyclic voltammogram with attenuated return reduction peak", {"mode": "quasirev"}, "muted_ochre"),
        ("cv_ece_disproportionation", "ECE multi-electron cascade cyclic voltammogram with secondary wave", {"mode": "two_electron"}, "terracotta"),
        ("cv_iupac_convention_duck", "IUPAC-convention positive-anodic reversible cyclic voltammogram", {"mode": "reversible"}, "slate_blue"),
        ("cv_us_convention_cathodic", "Cathodic-initial reversible cyclic voltammogram with Delta Ep callout", {"mode": "reversible"}, "dusty_plum"),
        ("cv_protein_film_pfv", "Protein film voltammetry surface-bound metalloenzyme redox CV", {"mode": "adsorbed"}, "sage_teal"),
        ("cv_redox_flow_vanadium", "Vanadium V(IV)/V(V) quasi-reversible redox couple cyclic voltammogram", {"mode": "quasirev"}, "slate_blue"),
        ("cv_organic_radical_cation", "Organic photoredox donor radical-cation reversible CV measurement", {"mode": "reversible"}, "muted_ochre"),
        ("cv_li_plating_stripping", "Lithium metal plating and sharp anodic stripping coulombic efficiency CV", {"mode": "stripping"}, "lab_graphite"),
        ("cv_multiscan_high_rate", "Fast-scan cyclic voltammogram series at ultramicroelectrode", {"mode": "multiscan"}, "dusty_plum"),
    ],
    "eis_nyquist_bode": [
        ("eis_randles_warburg_std", "Randles circuit EIS Nyquist semicircle with 45-degree Warburg diffusion tail", {"mode": "randles_warburg"}, "dusty_plum"),
        ("eis_randles_battery_ct", "Lithium-ion charge-transfer Nyquist semicircle and solid-state Warburg line", {"mode": "randles_warburg"}, "slate_blue"),
        ("eis_randles_low_rct", "High-activity electrocatalyst Nyquist plot with small charge-transfer arc", {"mode": "randles_warburg"}, "sage_teal"),
        ("eis_randles_high_rs", "High solution-resistance Ohmic shift Randles Nyquist spectrum", {"mode": "randles_warburg"}, "terracotta"),
        ("eis_dual_semicircle_sei", "Dual-semicircle EIS Nyquist plot resolving SEI resistance and Rct", {"mode": "dual_semi"}, "lab_graphite"),
        ("eis_dual_semi_grain_bulk", "Solid-state electrolyte Nyquist plot separating bulk and grain-boundary arcs", {"mode": "dual_semi"}, "dusty_plum"),
        ("eis_dual_semi_coating", "Organic barrier coating degradation two-time-constant Nyquist spectrum", {"mode": "dual_semi"}, "terracotta"),
        ("eis_dual_semi_perovskite", "Perovskite solar cell dual-arc Nyquist recombination impedance plot", {"mode": "dual_semi"}, "muted_ochre"),
        ("eis_bode_magnitude_phase", "Bode EIS dual plot showing impedance magnitude step and phase bell peak", {"mode": "bode"}, "slate_blue"),
        ("eis_bode_rc_time_const", "Bode phase-angle peak identifying dominant RC relaxation time constant", {"mode": "bode"}, "dusty_plum"),
        ("eis_bode_corrosion_pass", "Passivated alloy Bode impedance plateau and broad capacitive phase window", {"mode": "bode"}, "sage_teal"),
        ("eis_bode_fuel_cell_hf", "PEM fuel cell high-frequency Ohmic and low-frequency mass-transport Bode plot", {"mode": "bode"}, "terracotta"),
        ("eis_depressed_cpe_porous", "Depressed constant-phase-element Nyquist semicircle for porous electrode", {"mode": "depressed_cpe"}, "dusty_plum"),
        ("eis_depressed_cpe_rough", "Surface-heterogeneity CPE depressed arc compared against ideal capacitor", {"mode": "depressed_cpe"}, "slate_blue"),
        ("eis_depressed_cpe_biofilm", "Microbial anode depressed CPE Nyquist impedance spectrum", {"mode": "depressed_cpe"}, "sage_teal"),
        ("eis_inductive_adsorption", "Low-frequency inductive loop Nyquist plot for adsorbed reaction intermediate", {"mode": "inductive"}, "terracotta"),
        ("eis_inductive_pitting", "Localized metal pitting corrosion Nyquist spectrum with inductive tail", {"mode": "inductive"}, "muted_ochre"),
        ("eis_inductive_pemfc_co", "CO-poisoned PEMFC anode Nyquist plot with low-frequency inductive loop", {"mode": "inductive"}, "dusty_plum"),
        ("eis_blocking_edlc_cap", "Supercapacitor blocking-electrode Nyquist plot with steep vertical capacitance", {"mode": "blocking"}, "lab_graphite"),
        ("eis_blocking_ion_cond", "Ionic conductivity measurement blocking-electrode Nyquist spike", {"mode": "blocking"}, "sage_teal"),
        ("eis_blocking_polymer_mem", "Proton-exchange membrane through-plane blocking-electrode impedance plot", {"mode": "blocking"}, "slate_blue"),
        ("eis_potential_family_oer", "Potential-dependent OER Nyquist semicircle contraction series", {"mode": "family"}, "terracotta"),
        ("eis_potential_family_her", "Overpotential-driven HER charge-transfer resistance decay Nyquist family", {"mode": "family"}, "slate_blue"),
        ("eis_temp_arrhenius_arcs", "Temperature-dependent solid-electrolyte Nyquist arc shrinkage family", {"mode": "family"}, "muted_ochre"),
        ("eis_aging_growth_arcs", "Battery cycle-aging impedance growth Nyquist semicircle series", {"mode": "family"}, "lab_graphite"),
    ],
    "tafel_butler_volmer": [
        ("tafel_symmetric_v_curve", "Symmetric Tafel polarization V-plot with anodic and cathodic extrapolations", {"mode": "tafel_v"}, "terracotta"),
        ("tafel_asymmetric_alpha", "Asymmetric Tafel plot illustrating transfer coefficient alpha != 0.5", {"mode": "tafel_v"}, "slate_blue"),
        ("tafel_exchange_j0_extr", "Tafel extrapolation to zero overpotential determining exchange current j0", {"mode": "tafel_v"}, "dusty_plum"),
        ("tafel_her_volmer_heyrovsky", "Hydrogen evolution Tafel plot distinguishing Volmer and Heyrovsky slopes", {"mode": "tafel_v"}, "sage_teal"),
        ("tafel_oer_high_overpot", "Oxygen evolution Tafel polarization branch with iridium oxide slope", {"mode": "tafel_v"}, "terracotta"),
        ("tafel_mass_transport_lim", "Tafel polarization curve bending into mass-transport limiting current plateau", {"mode": "mass_limit"}, "slate_blue"),
        ("tafel_orr_diffusion_lim", "Oxygen reduction Tafel plot transitioning to diffusion-limited current", {"mode": "mass_limit"}, "sage_teal"),
        ("tafel_co2rr_mass_limit", "CO2 electroreduction Tafel curve with boundary-layer depletion plateau", {"mode": "mass_limit"}, "muted_ochre"),
        ("tafel_electrowinning_lim", "Metal electrodeposition Tafel curve showing limiting current onset", {"mode": "mass_limit"}, "lab_graphite"),
        ("bv_symmetric_linear_j", "Butler-Volmer current-overpotential S-curve with partial anodic/cathodic branches", {"mode": "butler_volmer"}, "terracotta"),
        ("bv_high_j0_reversible", "Fast kinetics Butler-Volmer curve with steep near-equilibrium slope", {"mode": "butler_volmer"}, "slate_blue"),
        ("bv_sluggish_kinetics", "Sluggish electron-transfer Butler-Volmer curve with wide flat dead-zone", {"mode": "butler_volmer"}, "dusty_plum"),
        ("bv_asymmetric_transfer", "Asymmetric Butler-Volmer kinetics curve with skewed symmetry factor beta", {"mode": "butler_volmer"}, "muted_ochre"),
        ("bv_battery_intercalation", "Lithium intercalation Butler-Volmer exchange-current kinetics curve", {"mode": "butler_volmer"}, "lab_graphite"),
        ("evans_corrosion_mixed_e", "Evans mixed-potential corrosion diagram intersecting at Ecorr and icorr", {"mode": "evans_corrosion"}, "terracotta"),
        ("evans_cathodic_protection", "Evans polarization diagram for sacrificial-anode cathodic protection", {"mode": "evans_corrosion"}, "slate_blue"),
        ("evans_inhibitor_shift", "Corrosion inhibitor Evans diagram lowering exchange current density", {"mode": "evans_corrosion"}, "sage_teal"),
        ("evans_galvanic_couple", "Bimetallic galvanic corrosion Evans mixed-potential intersection diagram", {"mode": "evans_corrosion"}, "muted_ochre"),
        ("evans_acid_steel_dissol", "Iron dissolution and proton reduction Evans mixed-potential diagram", {"mode": "evans_corrosion"}, "lab_graphite"),
        ("tafel_dual_her_pt_vs_mos2", "Comparative HER Tafel slope plot: Pt benchmark versus MoS2 catalyst", {"mode": "dual_catalyst"}, "slate_blue"),
        ("tafel_dual_oer_ni_fe", "Comparative OER Tafel slope plot: NiFe-LDH versus IrO2 benchmark", {"mode": "dual_catalyst"}, "sage_teal"),
        ("tafel_dual_orr_pt_fenc", "Comparative ORR Tafel slope plot: Fe-N-C single-atom vs Pt/C", {"mode": "dual_catalyst"}, "dusty_plum"),
        ("tafel_dual_co2rr_cu_ag", "Comparative CO2RR Tafel slope plot highlighting rate-determining step", {"mode": "dual_catalyst"}, "terracotta"),
        ("tafel_dual_ir_corrected", "iR-compensated versus uncompensated Tafel slope comparison plot", {"mode": "dual_catalyst"}, "muted_ochre"),
        ("tafel_dual_nrr_selectivity", "Tafel slope comparison between nitrogen reduction and competing HER", {"mode": "dual_catalyst"}, "lab_graphite"),
    ],
    "rde_rrde_hydrodynamic": [
        ("rde_side_laminar_flow", "Rotating disk electrode side cross-section with Von Karman streamlines", {"rrde": False, "view": "side"}, "slate_blue"),
        ("rrde_side_pt_ring_disk", "Rotating ring-disk electrode cross-section with concentric Pt collection ring", {"rrde": True, "view": "side"}, "slate_blue"),
        ("rrde_side_orr_h2o2_detect", "RRDE hydrodynamic flow sweeping peroxide intermediate from disk to ring", {"rrde": True, "view": "side"}, "terracotta"),
        ("rde_side_koutecky_levich", "RDE stagnation-point diffusion boundary layer under laminar rotation", {"rrde": False, "view": "side"}, "sage_teal"),
        ("rrde_side_oer_dissolution", "RRDE ring collection of dissolved catalyst ions during OER polarization", {"rrde": True, "view": "side"}, "dusty_plum"),
        ("rde_side_high_rpm_thin_bl", "High-RPM rotating disk electrode with compressed Nernst diffusion layer", {"rrde": False, "view": "side"}, "muted_ochre"),
        ("rrde_side_co2rr_co_ring", "RRDE gold ring detection of CO evolved at Cu disk electrode", {"rrde": True, "view": "side"}, "terracotta"),
        ("rde_side_catalyst_ink_film", "Thin-film catalyst-coated glassy carbon rotating disk electrode", {"rrde": False, "view": "side"}, "lab_graphite"),
        ("rrde_side_alkaline_orr", "Alkaline ORR rotating ring-disk electrode four-electron selectivity setup", {"rrde": True, "view": "side"}, "sage_teal"),
        ("rde_side_acid_her_hor", "Acidic hydrogen oxidation/evolution hydrodynamic RDE streamline profile", {"rrde": False, "view": "side"}, "slate_blue"),
        ("rrde_side_methanol_mor", "Methanol electro-oxidation RRDE intermediate formaldehyde detection", {"rrde": True, "view": "side"}, "dusty_plum"),
        ("rde_side_ptfe_shroud_seal", "PTFE-shrouded replaceable-tip rotating disk electrode assembly", {"rrde": False, "view": "side"}, "lab_graphite"),
        ("rrde_side_dual_potentiostat", "Bipotentiostat-driven rotating ring-disk electrode hydrodynamic collection", {"rrde": True, "view": "side"}, "slate_blue"),
        ("rde_bottom_gc_disk_spiral", "Bottom view of rotating disk electrode with spiral radial outflow", {"rrde": False, "view": "bottom"}, "slate_blue"),
        ("rrde_bottom_coaxial_ring", "Bottom coaxial view of glassy carbon disk and concentric Pt ring", {"rrde": True, "view": "bottom"}, "terracotta"),
        ("rrde_bottom_au_ring_gap", "Bottom view of RRDE with narrow PTFE insulating gap and Au ring", {"rrde": True, "view": "bottom"}, "muted_ochre"),
        ("rrde_bottom_collection_eff", "RRDE geometric collection-efficiency coaxial disk-ring projection", {"rrde": True, "view": "bottom"}, "dusty_plum"),
        ("rde_bottom_pt_poly_disk", "Polycrystalline Pt rotating disk bottom face with laminar shear spirals", {"rrde": False, "view": "bottom"}, "lab_graphite"),
        ("rrde_bottom_cw_rotation", "Clockwise-rotating RRDE radial streamline trajectory across collector ring", {"rrde": True, "view": "bottom"}, "sage_teal"),
        ("rrde_bottom_ccw_rotation", "Counterclockwise-rotating RRDE spiral mass-transfer streamlines", {"rrde": True, "view": "bottom"}, "slate_blue"),
        ("rde_bottom_single_crystal", "Single-crystal Pt(111) hanging-meniscus rotating disk face", {"rrde": False, "view": "bottom"}, "dusty_plum"),
        ("rrde_side_h2o2_2e_synthesis", "Selective 2-electron H2O2 electrosynthesis RRDE collection geometry", {"rrde": True, "view": "side"}, "sage_teal"),
        ("rrde_side_chlorine_cer", "Chlorine evolution vs OER selectivity RRDE hydrodynamic probe", {"rrde": True, "view": "side"}, "muted_ochre"),
        ("rde_side_bioelectrocatalysis", "Enzyme-immobilized rotating disk electrode mass-transport control", {"rrde": False, "view": "side"}, "sage_teal"),
        ("rrde_bottom_carbon_ring", "All-carbon rotating ring-disk electrode coaxial face geometry", {"rrde": True, "view": "bottom"}, "lab_graphite"),
    ],
    "secm_microelectrode": [
        ("secm_positive_feedback_cond", "SECM positive feedback redox mediator regeneration over conductive metal", {"mode": "positive_feedback"}, "dusty_plum"),
        ("secm_negative_feedback_ins", "SECM negative feedback hindered diffusion over insulating glass substrate", {"mode": "negative_feedback"}, "slate_blue"),
        ("secm_sg_tc_catalyst_spot", "SECM substrate-generation tip-collection mapping active catalyst island", {"mode": "sg_tc"}, "terracotta"),
        ("secm_tg_sc_local_deposition", "SECM tip-generation substrate-collection localized micro-patterning", {"mode": "tg_sc"}, "sage_teal"),
        ("secm_pos_fb_corrosion_pit", "SECM positive feedback imaging active pitting site on passivated alloy", {"mode": "positive_feedback"}, "terracotta"),
        ("secm_neg_fb_sei_mapping", "SECM negative feedback probing insulating SEI passivation film on graphite", {"mode": "negative_feedback"}, "lab_graphite"),
        ("secm_sg_tc_her_nanoisland", "SECM SG/TC hydrogen plume collection above single Pt nanoparticle", {"mode": "sg_tc"}, "slate_blue"),
        ("secm_sg_tc_oer_oxide_grain", "SECM SG/TC localized oxygen evolution mapping on oxide catalyst grain", {"mode": "sg_tc"}, "muted_ochre"),
        ("secm_tg_sc_orr_kinetic", "SECM TG/SC oxygen generation at tip for local ORR catalyst screening", {"mode": "tg_sc"}, "dusty_plum"),
        ("secm_pos_fb_graphene_edge", "SECM positive feedback resolving fast electron transfer at graphene edges", {"mode": "positive_feedback"}, "lab_graphite"),
        ("secm_neg_fb_live_cell", "SECM constant-height negative feedback topography over biological cell", {"mode": "negative_feedback"}, "sage_teal"),
        ("secm_sg_tc_single_cell_ros", "SECM SG/TC detecting reactive oxygen species efflux from cellular surface", {"mode": "sg_tc"}, "dusty_plum"),
        ("secm_tg_sc_enzymatic_spot", "SECM TG/SC mediator delivery probing immobilized oxidoreductase array", {"mode": "tg_sc"}, "sage_teal"),
        ("secm_pos_fb_pt_ume_small_rg", "Low-RG tapered borosilicate Pt ultramicroelectrode in positive feedback", {"mode": "positive_feedback"}, "slate_blue"),
        ("secm_neg_fb_thick_rg", "High-RG glass-sheathed SECM probe maximizing hindered diffusion contrast", {"mode": "negative_feedback"}, "dusty_plum"),
        ("secm_sg_tc_co2rr_local_ph", "SECM SG/TC potentiometric tip sensing local interfacial pH during CO2RR", {"mode": "sg_tc"}, "terracotta"),
        ("secm_tg_sc_etching_micro", "SECM tip-generated etchant localized semiconductor micromachining", {"mode": "tg_sc"}, "terracotta"),
        ("secm_pos_fb_battery_cathode", "SECM positive feedback mapping conductive carbon-binder domain on NMC", {"mode": "positive_feedback"}, "lab_graphite"),
        ("secm_neg_fb_membrane_pore", "SECM hindered diffusion scanning ion-exchange membrane non-porous domain", {"mode": "negative_feedback"}, "muted_ochre"),
        ("secm_sg_tc_photocatalyst", "Photo-SECM SG/TC collecting photogenerated O2 from photoexcited BiVO4", {"mode": "sg_tc"}, "muted_ochre"),
        ("secm_tg_sc_redox_competition", "SECM redox-competition mode measuring local O2 consumption by catalyst", {"mode": "tg_sc"}, "slate_blue"),
        ("secm_pos_fb_nanoelectrode", "Nano-SECM sub-micron carbon nanoelectrode tip in positive feedback", {"mode": "positive_feedback"}, "sage_teal"),
        ("secm_neg_fb_coating_defect", "SECM negative feedback over intact polymer barrier coating", {"mode": "negative_feedback"}, "terracotta"),
        ("secm_sg_tc_li_dissolution", "SECM SG/TC sensing localized transition-metal dissolution from cathode", {"mode": "sg_tc"}, "lab_graphite"),
        ("secm_tg_sc_surface_interrog", "Surface-interrogation SECM titrating adsorbed catalyst oxide intermediates", {"mode": "tg_sc"}, "dusty_plum"),
    ],
    "pourbaix_diagram": [
        ("pourbaix_fe_h2o_corrosion", "Iron-water Pourbaix diagram with immunity, corrosion, and Fe2O3 passivation", {"amphoteric": False}, "terracotta"),
        ("pourbaix_cu_h2o_co2rr", "Copper-water Pourbaix stability diagram for CO2RR oxide reduction", {"amphoteric": True}, "terracotta"),
        ("pourbaix_ni_h2o_oer", "Nickel-water Pourbaix diagram highlighting Ni(OH)2/NiOOH OER window", {"amphoteric": False}, "sage_teal"),
        ("pourbaix_co_h2o_catalyst", "Cobalt-water Pourbaix diagram showing CoOOH active passivation phase", {"amphoteric": False}, "slate_blue"),
        ("pourbaix_mn_h2o_oxides", "Manganese-water Pourbaix diagram spanning Mn2+, MnO2, and MnO4-", {"amphoteric": True}, "dusty_plum"),
        ("pourbaix_al_amphoteric", "Aluminum-water amphoteric Pourbaix diagram with acidic and alkaline corrosion", {"amphoteric": True}, "lab_graphite"),
        ("pourbaix_zn_amphoteric_bat", "Zinc-water amphoteric Pourbaix diagram for aqueous Zn-ion batteries", {"amphoteric": True}, "slate_blue"),
        ("pourbaix_ti_passivation", "Titanium-water Pourbaix diagram showing wide TiO2 passive immunity", {"amphoteric": False}, "lab_graphite"),
        ("pourbaix_cr_stainless", "Chromium-water Pourbaix diagram with Cr2O3 passive film and transpassivity", {"amphoteric": True}, "sage_teal"),
        ("pourbaix_ir_oer_stability", "Iridium-water Pourbaix diagram mapping IrO2 acidic OER stability", {"amphoteric": False}, "dusty_plum"),
        ("pourbaix_ru_dissolution", "Ruthenium-water Pourbaix diagram showing RuO4 high-potential dissolution", {"amphoteric": True}, "terracotta"),
        ("pourbaix_pt_noble_window", "Platinum-water Pourbaix diagram illustrating wide metallic immunity", {"amphoteric": False}, "lab_graphite"),
        ("pourbaix_au_noble_oxide", "Gold-water Pourbaix stability diagram with high-potential Au2O3 boundary", {"amphoteric": False}, "muted_ochre"),
        ("pourbaix_v_redox_flow", "Vanadium-water Pourbaix diagram spanning V2+/V3+/VO2+/VO2+ battery states", {"amphoteric": True}, "dusty_plum"),
        ("pourbaix_mo_her_sulfide", "Molybdenum-water Pourbaix diagram for acid-stable HER catalysts", {"amphoteric": True}, "slate_blue"),
        ("pourbaix_w_electrochromic", "Tungsten-water Pourbaix diagram showing WO3 acidic stability domain", {"amphoteric": True}, "slate_blue"),
        ("pourbaix_sn_co2_formate", "Tin-water amphoteric Pourbaix diagram for CO2-to-formate SnO2/Sn boundary", {"amphoteric": True}, "sage_teal"),
        ("pourbaix_bi_co2rr", "Bismuth-water Pourbaix stability diagram for Bi/Bi2O3 electroreduction", {"amphoteric": False}, "dusty_plum"),
        ("pourbaix_pb_acid_battery", "Lead-water Pourbaix diagram mapping Pb/PbO2 battery redox boundaries", {"amphoteric": True}, "lab_graphite"),
        ("pourbaix_ag_reference_agcl", "Silver-water Pourbaix stability diagram for Ag/Ag2O and Ag+ equilibria", {"amphoteric": False}, "muted_ochre"),
        ("pourbaix_n_h2o_ammonia", "Nitrogen-water Pourbaix diagram linking N2, NH4+, NO2-, and NO3-", {"amphoteric": False}, "sage_teal"),
        ("pourbaix_s_h2o_polysulfide", "Sulfur-water Pourbaix diagram spanning H2S, elemental S, and SO4^2-", {"amphoteric": False}, "muted_ochre"),
        ("pourbaix_cl_h2o_bleach", "Chlorine-water Pourbaix diagram separating Cl-, HOCl, and Cl2 gas", {"amphoteric": False}, "slate_blue"),
        ("pourbaix_surface_pcet_oer", "Surface Pourbaix diagram for *OH/*O/*OOH proton-coupled electron transfers", {"amphoteric": False}, "terracotta"),
        ("pourbaix_bivo4_photoanode", "Multinary BiVO4 photoanode self-passivation Pourbaix stability map", {"amphoteric": True}, "muted_ochre"),
    ],
    "marcus_electron_transfer": [
        ("marcus_normal_region_et", "Marcus normal-region free-energy parabolas with activation barrier Delta G*", {"regime": "normal"}, "dusty_plum"),
        ("marcus_activationless_opt", "Marcus activationless electron transfer where driving force equals lambda", {"regime": "activationless"}, "sage_teal"),
        ("marcus_inverted_region", "Marcus inverted-region parabolas showing rising barrier at high driving force", {"regime": "inverted"}, "terracotta"),
        ("marcus_adiabatic_splitting", "Adiabatic Marcus parabolas with electronic coupling avoided-crossing 2HAB", {"regime": "adiabatic"}, "slate_blue"),
        ("marcus_nonadiabatic_diab", "Non-adiabatic weak-coupling diabatic Marcus electron-transfer crossing", {"regime": "normal"}, "dusty_plum"),
        ("marcus_self_exchange_sym", "Symmetric self-exchange Marcus parabolas with zero driving force Delta G0=0", {"regime": "normal"}, "slate_blue"),
        ("marcus_photoredox_cr_inv", "Photoredox charge recombination slowed inside Marcus inverted region", {"regime": "inverted"}, "muted_ochre"),
        ("marcus_photosynthesis_rc", "Photosynthetic reaction-center charge separation near activationless peak", {"regime": "activationless"}, "sage_teal"),
        ("marcus_hush_electrode_et", "Marcus-Hush-Chidsey interfacial electrode-to-redox free-energy crossing", {"regime": "normal"}, "slate_blue"),
        ("marcus_pcet_coupled_well", "Proton-coupled electron transfer vibronic Marcus free-energy parabolas", {"regime": "adiabatic"}, "dusty_plum"),
        ("marcus_inner_sphere_reorg", "High inner-sphere reorganization energy lambda shifted Marcus parabolas", {"regime": "normal"}, "terracotta"),
        ("marcus_outer_sphere_solv", "Outer-sphere solvent dielectric reorganization Marcus energy landscape", {"regime": "normal"}, "sage_teal"),
        ("marcus_exergonic_quench", "Exergonic oxidative quenching Marcus parabolas approaching barrierless limit", {"regime": "activationless"}, "muted_ochre"),
        ("marcus_inverted_triplet_cr", "Inverted-region back-electron transfer suppression in donor-acceptor dyad", {"regime": "inverted"}, "dusty_plum"),
        ("marcus_mixed_valence_robin", "Class II mixed-valence Creutz-Taube adiabatic double-well Marcus curve", {"regime": "adiabatic"}, "terracotta"),
        ("marcus_metalloprotein_cu", "Blue-copper protein low-reorganization-energy Marcus electron transfer", {"regime": "activationless"}, "slate_blue"),
        ("marcus_perovskite_inj", "Interfacial electron injection across TiO2-dye junction Marcus parabolas", {"regime": "normal"}, "muted_ochre"),
        ("marcus_battery_polaron", "Small-polaron hopping adiabatic Marcus double well in LiFePO4 cathode", {"regime": "adiabatic"}, "lab_graphite"),
        ("marcus_nuclear_tunneling", "Low-temperature Marcus inverted-region nuclear vibrational tunneling", {"regime": "inverted"}, "dusty_plum"),
        ("marcus_asymmetric_curv", "Unequal force-constant asymmetric Marcus electron-transfer parabolas", {"regime": "normal"}, "terracotta"),
        ("marcus_concerted_cp_et", "Concerted electron-proton transfer activationless Marcus transition state", {"regime": "activationless"}, "sage_teal"),
        ("marcus_dssc_dye_regen", "Dye regeneration by iodide mediator in Marcus normal kinetics regime", {"regime": "normal"}, "muted_ochre"),
        ("marcus_organic_oled_ct", "Thermally activated charge-transfer state adiabatic Marcus crossing", {"regime": "adiabatic"}, "dusty_plum"),
        ("marcus_electrochem_overpot", "Cathodic overpotential-shifted Marcus parabolas lowering barrier Delta G*", {"regime": "activationless"}, "slate_blue"),
        ("marcus_deep_inverted_decay", "Deep Marcus inverted-region parabola intersection above reactant minimum", {"regime": "inverted"}, "terracotta"),
    ],
    "spectroelectrochemistry": [
        ("spec_operando_raman_cell", "Operando confocal electrochemical Raman cell with quartz window", {"modality": "raman"}, "dusty_plum"),
        ("spec_sers_co2rr_cu", "Operando SERS cell detecting *CO intermediates on nanostructured Cu", {"modality": "raman"}, "terracotta"),
        ("spec_shiner_pt_oer", "Shell-isolated nanoparticle-enhanced Raman spectroelectrochemistry cell", {"modality": "raman"}, "slate_blue"),
        ("spec_operando_xas_polyimide", "Operando synchrotron XAS fluorescence cell with polyimide X-ray window", {"modality": "xas"}, "muted_ochre"),
        ("spec_xanes_fe_n4_orr", "Operando XANES cell tracking Fe(II)/Fe(III) oxidation state in Fe-N4", {"modality": "xas"}, "dusty_plum"),
        ("spec_exafs_cu_reconstruct", "Operando EXAFS cell monitoring Cu-Cu coordination during CO2RR", {"modality": "xas"}, "terracotta"),
        ("spec_xas_battery_nmc", "Operando XAS coin-window cell probing Ni/Co/Mn redox in NMC cathode", {"modality": "xas"}, "lab_graphite"),
        ("spec_atr_seiras_ftir_si", "Operando ATR-SEIRAS FTIR spectroelectrochemical cell with Si prism", {"modality": "atr_ftir"}, "sage_teal"),
        ("spec_atr_ftir_co2_cooh", "Operando ATR-FTIR cell tracking *COOH and *OCCO bands on Cu film", {"modality": "atr_ftir"}, "terracotta"),
        ("spec_atr_ftir_water_edl", "Operando ATR-SEIRAS cell probing interfacial water orientation at EDL", {"modality": "atr_ftir"}, "slate_blue"),
        ("spec_atr_ftir_znse_nonaq", "Non-aqueous ATR-FTIR ZnSe prism cell probing SEI carbonate decomposition", {"modality": "atr_ftir"}, "lab_graphite"),
        ("spec_uvvis_thin_layer_mesh", "Thin-layer optically transparent mesh UV-Vis spectroelectrochemistry cell", {"modality": "uvvis_thin"}, "slate_blue"),
        ("spec_uvvis_viologen_ec", "Electrochromic viologen switching thin-layer UV-Vis transmission cell", {"modality": "uvvis_thin"}, "dusty_plum"),
        ("spec_uvvis_metalloporphyrin", "Metalloporphyrin Soret-band shift thin-layer UV-Vis spectroelectrochemistry", {"modality": "uvvis_thin"}, "muted_ochre"),
        ("spec_uvvis_conducting_poly", "Conducting polymer polaron/bipolaron UV-Vis-NIR thin-layer cell", {"modality": "uvvis_thin"}, "sage_teal"),
        ("spec_raman_nife_ooh", "Operando Raman cell resolving NiOOH/FeOOH active bands during OER", {"modality": "raman"}, "sage_teal"),
        ("spec_raman_graphite_stage", "Operando Raman cell tracking graphite G-band staging during Li intercalation", {"modality": "raman"}, "lab_graphite"),
        ("spec_xas_soft_xray_o_k", "Soft-X-ray operando O K-edge XAS cell for lattice-oxygen OER mechanism", {"modality": "xas"}, "slate_blue"),
        ("spec_xas_ir_oxide_val", "Operando Ir L3-edge XAS cell tracking Ir(IV)/Ir(V) valence shift", {"modality": "xas"}, "dusty_plum"),
        ("spec_atr_ftir_nrr_nhx", "Operando ATR-FTIR cell identifying *N2Hy intermediates in NRR", {"modality": "atr_ftir"}, "sage_teal"),
        ("spec_raman_sulfide_lps", "Operando Raman cell monitoring polysulfide shuttling in Li-S battery", {"modality": "raman"}, "muted_ochre"),
        ("spec_uvvis_photocatalyst", "Transient absorption spectroelectrochemistry thin-layer optical cell", {"modality": "uvvis_thin"}, "terracotta"),
        ("spec_xas_grazing_gixrd", "Operando grazing-incidence X-ray scattering electrochemical cell", {"modality": "xas"}, "lab_graphite"),
        ("spec_atr_ftir_methanol", "Operando ATR-FTIR cell tracking linear vs bridge-bonded CO on Pt", {"modality": "atr_ftir"}, "slate_blue"),
        ("spec_raman_single_atom", "Operando Raman cell probing axial *OOH adsorption on Co-N4 SAC", {"modality": "raman"}, "dusty_plum"),
    ],
    "h_cell_electrolyzer": [
        ("hcell_cem_co2rr_cu", "Divided H-cell electrolyzer with cation-exchange membrane for CO2RR", {"mem": "cem"}, "slate_blue"),
        ("hcell_aem_alkaline_co2", "Divided H-cell with anion-exchange membrane transporting OH-/HCO3-", {"mem": "aem"}, "sage_teal"),
        ("hcell_bipolar_mem_ph", "Bipolar-membrane H-cell maintaining acidic catholyte and alkaline anolyte", {"mem": "bipolar"}, "dusty_plum"),
        ("hcell_glass_frit_org", "Glass-frit divided H-cell for paired organic electrosynthesis", {"mem": "frit"}, "muted_ochre"),
        ("hcell_nrr_ammonia_cem", "Cation-exchange H-cell electrolyzer for electrocatalytic N2-to-NH3", {"mem": "cem"}, "sage_teal"),
        ("hcell_water_splitting_h2", "Divided H-cell water electrolyzer separating H2 and O2 evolution streams", {"mem": "cem"}, "slate_blue"),
        ("hcell_nitrate_to_ammonia", "Divided H-cell for electrocatalytic nitrate reduction to ammonia", {"mem": "aem"}, "terracotta"),
        ("hcell_hmf_paired_her", "Paired H-cell coupling cathodic HER with anodic HMF biomass oxidation", {"mem": "aem"}, "sage_teal"),
        ("hcell_glycerol_paired_co2", "Paired H-cell combining cathodic CO2RR with anodic glycerol oxidation", {"mem": "bipolar"}, "terracotta"),
        ("hcell_h2o2_two_electron", "Divided H-cell for continuous cathodic 2-electron H2O2 electrosynthesis", {"mem": "cem"}, "slate_blue"),
        ("hcell_alkene_epoxidation", "Mediated Br- H-cell electrolyzer for selective alkene epoxidation", {"mem": "cem"}, "dusty_plum"),
        ("hcell_kolbe_decarboxyl", "Divided H-cell for Kolbe anodic radical decarboxylative coupling", {"mem": "frit"}, "muted_ochre"),
        ("hcell_birch_electro_red", "Divided non-aqueous H-cell for electrochemical Birch arene reduction", {"mem": "frit"}, "dusty_plum"),
        ("hcell_seawater_direct", "Bipolar-membrane H-cell for direct seawater splitting without Cl2 evolution", {"mem": "bipolar"}, "slate_blue"),
        ("hcell_ch4_partial_ox", "Divided H-cell for ambient electrochemical methane partial oxidation", {"mem": "cem"}, "terracotta"),
        ("hcell_urea_co_reduction", "Divided H-cell co-reducing CO2 and nitrate to green urea", {"mem": "aem"}, "sage_teal"),
        ("hcell_acetylene_semihyd", "Divided H-cell for electrochemical acetylene semi-hydrogenation to ethylene", {"mem": "cem"}, "muted_ochre"),
        ("hcell_lignin_depolym", "Divided H-cell for oxidative lignin C-O bond electrochemical cleavage", {"mem": "aem"}, "terracotta"),
        ("hcell_microbial_mec", "Divided H-cell microbial electrolysis cell for bio-hydrogen production", {"mem": "cem"}, "sage_teal"),
        ("hcell_chloro_alkali_lab", "Benchtop divided H-cell chlor-alkali brine electrolysis demonstration", {"mem": "cem"}, "lab_graphite"),
        ("hcell_li_recovery_brine", "Selective-membrane H-cell for electrochemical lithium extraction from brine", {"mem": "cem"}, "slate_blue"),
        ("hcell_bipolar_ocean_dac", "Bipolar-membrane H-cell acidifying seawater for direct ocean carbon capture", {"mem": "bipolar"}, "sage_teal"),
        ("hcell_organic_disulfide", "Divided H-cell for anodic S-S coupling and cathodic disulfide cleavage", {"mem": "frit"}, "dusty_plum"),
        ("hcell_formate_crossover", "AEM-divided H-cell studying formate crossover balance in CO2RR", {"mem": "aem"}, "terracotta"),
        ("hcell_deuteration_d2o", "Divided H-cell using D2O electrolyte for selective electro-deuteration", {"mem": "cem"}, "dusty_plum"),
    ],
    "pem_electrolyzer_fuel_cell": [
        ("pem_water_electrolyzer_mea", "PEM water electrolyzer 7-layer MEA with IrOx anode and Pt/C cathode", {"mode": "electrolyzer"}, "slate_blue"),
        ("pemfc_hydrogen_fuel_cell", "Proton-exchange membrane fuel cell MEA converting H2 and O2 to power", {"mode": "fuel_cell"}, "sage_teal"),
        ("pem_bipolar_3cell_stack", "Three-cell bipolar PEM electrolyzer stack clamped by endplates", {"mode": "stack_3cell"}, "slate_blue"),
        ("aemwe_alkaline_mea", "Anion-exchange membrane water electrolyzer MEA with OH- transport", {"mode": "aemwe"}, "sage_teal"),
        ("pemfc_ptco_alloy_cathode", "Low-Pt alloy cathode PEM fuel cell MEA with serpentine flow fields", {"mode": "fuel_cell"}, "terracotta"),
        ("pemwe_low_ir_ptl", "Low-iridium porous transport layer PEM water electrolyzer cell", {"mode": "electrolyzer"}, "dusty_plum"),
        ("pemfc_3cell_automotive", "Multi-cell automotive PEM fuel cell stack with bipolar flow plates", {"mode": "stack_3cell"}, "lab_graphite"),
        ("aemfc_pgm_free_fuel_cell", "PGM-free anion-exchange membrane fuel cell with OH- conduction", {"mode": "aemwe"}, "muted_ochre"),
        ("pem_co2_zero_gap_mea", "Zero-gap MEA CO2 electrolyzer with cathode GDL and ionomer membrane", {"mode": "aemwe"}, "terracotta"),
        ("pem_reversible_unitized", "Unitized regenerative PEM fuel cell / electrolyzer reversible MEA", {"mode": "electrolyzer"}, "dusty_plum"),
        ("dmfc_direct_methanol_mea", "Direct methanol PEM fuel cell MEA with Ru-Pt anode catalyst layer", {"mode": "fuel_cell"}, "muted_ochre"),
        ("pem_ht_pbi_phosphoric", "High-temperature phosphoric-acid-doped PBI PEM fuel cell MEA", {"mode": "fuel_cell"}, "terracotta"),
        ("pemwe_high_pressure_h2", "Differential high-pressure PEM water electrolyzer MEA architecture", {"mode": "electrolyzer"}, "lab_graphite"),
        ("pem_stack_green_h2_mw", "Modular multi-cell PEM green-hydrogen electrolyzer bipolar stack", {"mode": "stack_3cell"}, "sage_teal"),
        ("aemwe_nife_non_pgm", "Earth-abundant NiFe anode anion-exchange water electrolyzer MEA", {"mode": "aemwe"}, "slate_blue"),
        ("pemfc_fenc_cathode_mea", "PGM-free Fe-N-C cathode proton-exchange membrane fuel cell MEA", {"mode": "fuel_cell"}, "dusty_plum"),
        ("pem_water_management_gdl", "Hydrophobic microporous-layer GDL water-management PEMFC cross-section", {"mode": "fuel_cell"}, "slate_blue"),
        ("pemwe_ti_felt_anode_ptl", "Sintered titanium-felt anode porous transport layer PEMWE cell", {"mode": "electrolyzer"}, "lab_graphite"),
        ("pem_hydrogen_pump_comp", "Electrochemical PEM hydrogen compressor and purification MEA cell", {"mode": "electrolyzer"}, "sage_teal"),
        ("pem_ammonia_cracker_fc", "Cracked-ammonia-fed multi-cell PEM fuel cell power stack", {"mode": "stack_3cell"}, "muted_ochre"),
        ("aem_zero_gap_co2_co", "Zero-gap AEM CO2-to-CO membrane electrode assembly electrolyzer", {"mode": "aemwe"}, "terracotta"),
        ("pem_formic_acid_fc", "Direct formic acid PEM fuel cell MEA with Pd anode catalyst", {"mode": "fuel_cell"}, "dusty_plum"),
        ("pemwe_graded_catalyst", "Graded-porosity catalyst-coated membrane PEM water electrolyzer", {"mode": "electrolyzer"}, "slate_blue"),
        ("pem_stack_backup_power", "Stationary 3-cell bipolar PEM fuel cell stack with tie-rod compression", {"mode": "stack_3cell"}, "terracotta"),
        ("aemwe_seawater_alkaline", "Alkaline AEM water electrolyzer MEA with selective OH- barrier", {"mode": "aemwe"}, "sage_teal"),
    ],
    "soec_sofc_ceramic": [
        ("soec_planar_ysz_steam", "Planar solid-oxide steam electrolyzer with dense YSZ ceramic slab", {"geom": "planar", "soec": True}, "terracotta"),
        ("sofc_planar_ni_ysz_h2", "Planar solid-oxide hydrogen fuel cell with O2- ion transport across YSZ", {"geom": "planar", "soec": False}, "muted_ochre"),
        ("soec_co_electrolysis_syngas", "High-temperature SOEC co-electrolyzing H2O and CO2 into syngas", {"geom": "planar", "soec": True}, "terracotta"),
        ("sofc_methane_internal_ref", "Direct internal-reforming methane planar SOFC with Ni-YSZ cermet anode", {"geom": "planar", "soec": False}, "slate_blue"),
        ("soec_tubular_ceramic_cell", "Concentric tubular solid-oxide electrolyzer cell with radial O2- flux", {"geom": "tubular", "soec": True}, "terracotta"),
        ("sofc_tubular_micro_cell", "Micro-tubular solid-oxide fuel cell cross-section with outer air cathode", {"geom": "tubular", "soec": False}, "muted_ochre"),
        ("r_soc_reversible_planar", "Reversible solid-oxide cell switching between SOEC and SOFC modes", {"geom": "planar", "soec": True}, "dusty_plum"),
        ("pcec_protonic_ceramic", "Protonic ceramic electrolysis cell using BaZrCeY oxide electrolyte", {"geom": "planar", "soec": True}, "sage_teal"),
        ("pcfc_protonic_fuel_cell", "Intermediate-temperature protonic ceramic fuel cell planar trilayer", {"geom": "planar", "soec": False}, "sage_teal"),
        ("sofc_ammonia_direct_fed", "Direct ammonia-fed solid-oxide fuel cell operating at 750 C", {"geom": "planar", "soec": False}, "slate_blue"),
        ("soec_co2_dry_electrolysis", "Dry CO2-to-CO solid-oxide ceramic electrolyzer with LSCF oxygen electrode", {"geom": "planar", "soec": True}, "terracotta"),
        ("sofc_anode_supported_thin", "Anode-supported thin-film YSZ solid-oxide fuel cell cross-section", {"geom": "planar", "soec": False}, "lab_graphite"),
        ("soec_exsolved_ni_nanopart", "Perovskite fuel electrode with exsolved Ni nanoparticles in SOEC", {"geom": "planar", "soec": True}, "dusty_plum"),
        ("sofc_gdc_barrier_layer", "Gadolinia-doped ceria interlayer solid-oxide fuel cell ceramic stack", {"geom": "planar", "soec": False}, "muted_ochre"),
        ("soec_tubular_syngas_mod", "Tubular co-electrolysis SOEC ceramic module with internal fuel bore", {"geom": "tubular", "soec": True}, "slate_blue"),
        ("sofc_tubular_biogas_chp", "Biogas-fed tubular SOFC combined heat-and-power ceramic tube", {"geom": "tubular", "soec": False}, "sage_teal"),
        ("soec_tubular_r_soc_grid", "Reversible tubular solid-oxide ceramic energy storage cell", {"geom": "tubular", "soec": True}, "dusty_plum"),
        ("sofc_tubular_thermal_shock", "Thermal-shock-resistant micro-tubular SOFC with porous cathode shell", {"geom": "tubular", "soec": False}, "lab_graphite"),
        ("soec_metal_supported_cell", "Metal-supported solid-oxide electrolyzer cell for rapid thermal cycling", {"geom": "planar", "soec": True}, "lab_graphite"),
        ("sofc_lsm_ysz_composite", "Composite LSM-YSZ triple-phase air electrode planar SOFC", {"geom": "planar", "soec": False}, "terracotta"),
        ("soec_nuclear_waste_heat", "Heat-integrated high-temperature SOEC steam splitting cell", {"geom": "planar", "soec": True}, "muted_ochre"),
        ("sofc_solid_carbon_dc_fc", "Direct-carbon solid-oxide fuel cell ceramic anode interface", {"geom": "planar", "soec": False}, "lab_graphite"),
        ("soec_oxygen_pump_sep", "Ceramic YSZ electrochemical oxygen-separation membrane pump", {"geom": "tubular", "soec": True}, "terracotta"),
        ("sofc_syngas_igfc_cell", "Syngas-fueled planar SOFC ceramic electrolyte cell", {"geom": "planar", "soec": False}, "slate_blue"),
        ("soec_tubular_ammonia_syn", "Protonic tubular ceramic cell for high-temperature NH3 electrosynthesis", {"geom": "tubular", "soec": True}, "sage_teal"),
    ],
    "co2rr_gde_triple_phase": [
        ("co2rr_gde_cu_ethylene", "Copper gas diffusion electrode CO2RR triple-phase boundary for ethylene", {"product": "c2h4"}, "terracotta"),
        ("co2rr_gde_ag_co_stream", "Silver nanoparticle GDE CO2-to-CO triple-phase boundary interface", {"product": "co"}, "slate_blue"),
        ("co2rr_gde_sn_formate", "Tin oxide GDE triple-phase boundary for selective CO2-to-formate", {"product": "hcooh"}, "sage_teal"),
        ("co2rr_gde_bi_nanosheet", "Bismuth nanosheet GDE converting CO2 to formate at high current density", {"product": "hcooh"}, "dusty_plum"),
        ("co2rr_gde_cu_ethanol", "Oxide-derived Cu GDE triple-phase C-C coupling to ethanol", {"product": "etoh"}, "terracotta"),
        ("co2rr_gde_cu_methane", "Single-site Cu GDE triple-phase boundary favoring CH4 methanation", {"product": "ch4"}, "muted_ochre"),
        ("co2rr_gde_tandem_ag_cu", "Tandem Ag-Cu cascade GDE channeling *CO to Cu C2+ coupling sites", {"product": "tandem"}, "terracotta"),
        ("co2rr_gde_tandem_ni_cu", "Tandem Ni-N-C and Cu bilayer GDE for high-rate ethylene production", {"product": "tandem"}, "dusty_plum"),
        ("co2rr_gde_ptfe_hydrophobic", "PTFE-backed hydrophobic GDE preventing electrolyte flooding in CO2RR", {"product": "c2h4"}, "lab_graphite"),
        ("co2rr_gde_au_co_high_fe", "Gold nanoparticle GDE triple-phase CO2 reduction to CO", {"product": "co"}, "muted_ochre"),
        ("co2rr_gde_ni_sac_co", "Ni-N4 single-atom GDE triple-phase boundary for industrial CO production", {"product": "co"}, "dusty_plum"),
        ("co2rr_gde_acidic_cation", "Acidic-electrolyte Cu GDE leveraging alkali cation layer for C2H4", {"product": "c2h4"}, "slate_blue"),
        ("co2rr_gde_alkaline_koh", "Alkaline KOH flow-cell Cu GDE achieving amp-per-cm2 C2+ current", {"product": "c2h4"}, "terracotta"),
        ("co2rr_gde_ionomer_coating", "Ionomer-modified Cu GDE tuning local CO2/H2O ratio at triple-phase site", {"product": "etoh"}, "sage_teal"),
        ("co2rr_gde_pulsed_potential", "Pulsed-potential Cu GDE stabilizing Cu+/Cu0 interface for ethanol", {"product": "etoh"}, "terracotta"),
        ("co2rr_gde_cor_co_feed", "Direct CO-fed tandem Cu GDE avoiding carbonate salt precipitation", {"product": "tandem"}, "slate_blue"),
        ("co2rr_gde_bicarbonate_fed", "Bicarbonate-fed reactive-capture GDE converting captured CO2 in situ", {"product": "co"}, "sage_teal"),
        ("co2rr_gde_cu_n_propanol", "Nanocavity Cu GDE promoting C3 n-propanol coupling at triple-phase zone", {"product": "etoh"}, "dusty_plum"),
        ("co2rr_gde_pd_formate_low_v", "Palladium hydride GDE near-thermoneutral CO2 reduction to formate", {"product": "hcooh"}, "lab_graphite"),
        ("co2rr_gde_zn_dendrite_co", "Porous Zn GDE triple-phase boundary for earth-abundant CO generation", {"product": "co"}, "slate_blue"),
        ("co2rr_gde_hollow_fiber", "Porous metallic hollow-fiber GDE triple-phase CO2 electroreduction", {"product": "c2h4"}, "terracotta"),
        ("co2rr_gde_tandem_au_cu", "Tandem Au-Cu core-shell GDE cascade for C2+ oxygenate synthesis", {"product": "tandem"}, "muted_ochre"),
        ("co2rr_gde_salt_mitigation", "Water-flushed hydrophobic GDE mitigating KHCO3 salt crystallization", {"product": "co"}, "sage_teal"),
        ("co2rr_gde_cu_acetate", "High-pH Cu GDE pathway channeling *OCCO toward acetate production", {"product": "etoh"}, "dusty_plum"),
        ("co2rr_gde_flue_gas_direct", "Dilute flue-gas tolerant tandem GDE for direct CO2 electroconversion", {"product": "tandem"}, "lab_graphite"),
    ],
    "li_ion_intercalation_sei": [
        ("li_ion_nmc_graphite_chg", "Lithium-ion NMC cathode and graphite anode charging with mosaic SEI", {"state": "charging"}, "lab_graphite"),
        ("li_ion_nmc_graphite_dis", "Lithium-ion NMC/graphite full cell discharging Li+ into layered oxide", {"state": "discharging"}, "slate_blue"),
        ("li_ion_sei_passivation", "Organic/inorganic mosaic SEI passivation layer growth on graphite anode", {"state": "sei_growth"}, "muted_ochre"),
        ("li_ion_lfp_olivine_cell", "Olivine LiFePO4 cathode and graphite anode intercalation cell", {"state": "olivine_lfp"}, "sage_teal"),
        ("li_ion_silicon_composite", "High-capacity silicon-graphite composite anode Li-ion intercalation cell", {"state": "silicon_anode"}, "dusty_plum"),
        ("li_ion_lco_layered_chg", "Layered LiCoO2 cathode charging Li+ across microporous separator", {"state": "charging"}, "slate_blue"),
        ("li_ion_nca_high_ni_dis", "High-nickel NCA layered cathode discharging lithium-ion cell", {"state": "discharging"}, "terracotta"),
        ("li_ion_nmc811_sei_fec", "FEC-additive stabilized thin LiF-rich SEI on graphite anode", {"state": "sei_growth"}, "sage_teal"),
        ("li_ion_lfp_fast_charge", "Fast-charging LiFePO4 olivine channel cathode battery architecture", {"state": "olivine_lfp"}, "slate_blue"),
        ("li_ion_si_c_yolk_anode", "Silicon-carbon expansion-buffered anode with elastic SEI coating", {"state": "silicon_anode"}, "lab_graphite"),
        ("li_ion_lto_zero_strain", "Zero-strain Li4Ti5O12 anode paired with layered oxide cathode", {"state": "charging"}, "dusty_plum"),
        ("li_ion_lmno_high_volt", "High-voltage 5V spinel cathode and CEI/SEI-stabilized full cell", {"state": "discharging"}, "terracotta"),
        ("na_ion_hard_carbon_chg", "Sodium-ion hard-carbon anode and layered NaMO2 cathode charging cell", {"state": "charging"}, "muted_ochre"),
        ("na_ion_prussian_blue", "Sodium-ion framework cathode discharging Na+ through porous separator", {"state": "discharging"}, "slate_blue"),
        ("li_ion_sei_aging_thick", "Aged thickened SEI layer consuming active lithium inventory", {"state": "sei_growth"}, "terracotta"),
        ("li_ion_lmfp_manganese", "Olivine LiMnFePO4 high-energy cathode lithium-ion intercalation cell", {"state": "olivine_lfp"}, "dusty_plum"),
        ("li_ion_siox_prelithiated", "Prelithiated SiOx/graphite blended anode lithium-ion full cell", {"state": "silicon_anode"}, "terracotta"),
        ("li_ion_localized_hce", "Localized high-concentration electrolyte forming uniform inorganic SEI", {"state": "sei_growth"}, "slate_blue"),
        ("li_ion_single_crystal_nmc", "Single-crystal crack-free NMC cathode charging Li+ into graphite", {"state": "charging"}, "lab_graphite"),
        ("li_ion_co_free_lnmo", "Cobalt-free layered cathode discharging Li+ across ceramic-coated separator", {"state": "discharging"}, "sage_teal"),
        ("li_ion_lfp_low_temp", "Low-temperature electrolyte LiFePO4 battery cell intercalation dynamics", {"state": "olivine_lfp"}, "lab_graphite"),
        ("li_ion_si_nanowire_anode", "Silicon nanowire anode with conformal SEI shell during lithiation", {"state": "silicon_anode"}, "muted_ochre"),
        ("k_ion_graphite_staging", "Potassium-ion graphite intercalation cell with KFSI-derived SEI", {"state": "charging"}, "dusty_plum"),
        ("li_ion_overdischarge_sei", "SEI dissolution and reformation instability during deep cycling", {"state": "sei_growth"}, "muted_ochre"),
        ("li_ion_thick_electrode", "Low-tortuosity thick layered cathode rapid Li+ transport cell", {"state": "discharging"}, "slate_blue"),
    ],
    "solid_state_dendrite": [
        ("ssb_llzo_dendrite_suppr", "Garnet LLZO solid-state electrolyte with lithiophilic interlayer blocking dendrites", {"mode": "suppressed"}, "lab_graphite"),
        ("ssb_unmitigated_dendrite", "Unmitigated lithium dendrite piercing ceramic grain boundaries toward cathode", {"mode": "unmitigated"}, "terracotta"),
        ("ssb_lpscl_argyrodite_il", "Argyrodite Li6PS5Cl sulfide solid electrolyte with Ag-C protective interlayer", {"mode": "interlayer"}, "sage_teal"),
        ("ssb_polymer_ceramic_hyb", "Composite polymer-ceramic solid electrolyte suppressing Li filament growth", {"mode": "polymer_ceramic"}, "slate_blue"),
        ("ssb_al2o3_ald_coating", "Ultrathin ALD Al2O3 lithiophilic interface ensuring planar Li plating", {"mode": "suppressed"}, "dusty_plum"),
        ("ssb_grain_boundary_crack", "Intergranular Li filament crack propagation through polycrystalline LLZO", {"mode": "unmitigated"}, "terracotta"),
        ("ssb_li3n_artificial_sei", "Ion-conductive Li3N artificial interlayer homogenizing solid-state Li+ flux", {"mode": "interlayer"}, "sage_teal"),
        ("ssb_peo_llzo_nanofiber", "PEO-LLZO ceramic-in-polymer hybrid electrolyte solid-state cell", {"mode": "polymer_ceramic"}, "muted_ochre"),
        ("ssb_anode_free_ag_c", "Anode-free solid-state lithium metal battery with Ag-C seed layer", {"mode": "suppressed"}, "lab_graphite"),
        ("ssb_halide_li3incl6", "Halide Li3InCl6 solid electrolyte with high-voltage cathode stability", {"mode": "interlayer"}, "slate_blue"),
        ("ssb_void_stripping_fail", "Interfacial void formation triggering current constriction and dendrite growth", {"mode": "unmitigated"}, "muted_ochre"),
        ("ssb_stack_pressure_planar", "Stack-pressure-assisted planar Li creep and dendrite-free solid interface", {"mode": "suppressed"}, "slate_blue"),
        ("ssb_li_in_alloy_anode", "Li-In alloy interlayer eliminating metallic lithium filament nucleation", {"mode": "interlayer"}, "dusty_plum"),
        ("ssb_pvdf_latp_composite", "LATP ceramic filler dispersed in fluorinated polymer solid electrolyte", {"mode": "polymer_ceramic"}, "sage_teal"),
        ("ssb_soft_short_dendrite", "Internal soft-short dendritic bridge across ceramic solid electrolyte", {"mode": "unmitigated"}, "terracotta"),
        ("ssb_zn_alloy_lithiophilic", "Lithiophilic ZnO-converted alloy interlayer wetting garnet LLZO", {"mode": "suppressed"}, "muted_ochre"),
        ("ssb_biphasic_janus_se", "Bilayer sulfide-halide solid electrolyte combining anode and cathode stability", {"mode": "interlayer"}, "lab_graphite"),
        ("ssb_3d_ceramic_scaffold", "3D porous garnet ceramic scaffold filled with polymer electrolyte", {"mode": "polymer_ceramic"}, "dusty_plum"),
        ("ssb_grain_boundary_dop", "Ta-doped grain-boundary-engineered LLZO resisting electronic leakage", {"mode": "suppressed"}, "sage_teal"),
        ("ssb_na_beta_alumina", "Sodium-metal beta-alumina solid ceramic electrolyte with planar Na wetting", {"mode": "interlayer"}, "slate_blue"),
        ("ssb_high_ccd_pulse", "High critical-current-density solid electrolyte withstanding rapid cycling", {"mode": "suppressed"}, "slate_blue"),
        ("ssb_electronic_leak_fail", "Isolated Li nucleation inside ceramic pores caused by electronic conductivity", {"mode": "unmitigated"}, "lab_graphite"),
        ("ssb_gel_polymer_quasi", "Quasi-solid gel-polymer ceramic hybrid electrolyte dendrite barrier", {"mode": "polymer_ceramic"}, "terracotta"),
        ("ssb_lif_li3n_dual_il", "Dual LiF/Li3N electronically insulating high-modulus solid-state interlayer", {"mode": "interlayer"}, "sage_teal"),
        ("ssb_silicon_solid_anode", "All-solid-state micro-silicon anode eliminating metallic dendrite risk", {"mode": "suppressed"}, "dusty_plum"),
    ],
    "redox_flow_battery": [
        ("rfb_all_vanadium_vrfb", "All-vanadium redox flow battery dual-tank stack with proton membrane", {}, "slate_blue"),
        ("rfb_iron_chromium_fe_cr", "Iron-chromium aqueous redox flow battery dual-reservoir stack", {}, "terracotta"),
        ("rfb_zinc_bromine_hybrid", "Zinc-bromine hybrid redox flow battery with circulating electrolyte tanks", {}, "muted_ochre"),
        ("rfb_aqueous_quinone_org", "Aqueous organic anthraquinone-ferrocyanide redox flow battery stack", {}, "sage_teal"),
        ("rfb_tempo_viologen_neutral", "Neutral-pH TEMPO/viologen organic redox flow battery system", {}, "dusty_plum"),
        ("rfb_all_iron_low_cost", "All-iron earth-abundant grid-scale redox flow battery dual tanks", {}, "terracotta"),
        ("rfb_polysulfide_bromide", "Polysulfide-bromide dual-tank grid energy storage flow battery", {}, "muted_ochre"),
        ("rfb_zinc_iron_alkaline", "Alkaline zinc-iron high-voltage redox flow battery stack", {}, "slate_blue"),
        ("rfb_nonaqueous_high_v", "Non-aqueous high-voltage organic redox flow battery dual-tank circuit", {}, "dusty_plum"),
        ("rfb_phenazine_alkaline", "Alkaline hydroxyphenazine organic anolyte redox flow battery", {}, "sage_teal"),
        ("rfb_ferrocene_aorfb", "Water-soluble ferrocene catholyte neutral redox flow battery", {}, "terracotta"),
        ("rfb_hydrogen_bromine_h2br", "Hydrogen-bromine gas-liquid hybrid redox flow battery stack", {}, "muted_ochre"),
        ("rfb_hydrogen_vanadium", "Hydrogen-vanadium hybrid flow battery decoupling power and energy", {}, "slate_blue"),
        ("rfb_polyoxometalate_pom", "Multi-electron polyoxometalate high-energy redox flow battery", {}, "dusty_plum"),
        ("rfb_copper_all_cu", "All-copper chloride aqueous redox flow battery dual-tank stack", {}, "terracotta"),
        ("rfb_manganese_vanadium", "Vanadium-manganese high-potential redox flow battery circulation loop", {}, "dusty_plum"),
        ("rfb_polymer_size_excl", "Redox-active polymer macromolecule size-exclusion dialysis flow battery", {}, "sage_teal"),
        ("rfb_semi_solid_slurry", "Semi-solid lithium suspension flow battery dual-tank pumping loop", {}, "lab_graphite"),
        ("rfb_solar_integrated_srfb", "Photoelectrochemically charged solar redox flow battery storage tanks", {}, "muted_ochre"),
        ("rfb_symmetric_bipolar_mol", "Symmetric bifunctional organic molecule crossover-tolerant flow battery", {}, "sage_teal"),
        ("rfb_zinc_iodide_high_e", "Zinc-polyiodide high-energy-density aqueous redox flow battery", {}, "dusty_plum"),
        ("rfb_cerium_zinc_high_v", "Zinc-cerium high-cell-voltage dual-electrolyte flow battery", {}, "slate_blue"),
        ("rfb_alloxazine_bio_org", "Bio-inspired vitamin-B2 alloxazine organic redox flow battery", {}, "sage_teal"),
        ("rfb_microgrid_long_dur", "Long-duration renewable microgrid dual-tank redox flow battery", {}, "lab_graphite"),
        ("rfb_thermal_balanced_v", "Electrolyte-rebalanced all-vanadium redox flow battery circulation stack", {}, "slate_blue"),
    ],
    "edlc_supercapacitor": [
        ("edlc_stern_gouy_chapman", "Electric double-layer Stern-Gouy-Chapman model with potential decay psi(x)", {"mode": "stern_profile"}, "lab_graphite"),
        ("edlc_ihp_ohp_solvated", "Inner and outer Helmholtz plane solvated counter-ion adsorption profile", {"mode": "stern_profile"}, "slate_blue"),
        ("edlc_diffuse_debye_len", "Gouy-Chapman exponential diffuse layer and Debye screening length profile", {"mode": "stern_profile"}, "sage_teal"),
        ("edlc_ionic_liquid_crowd", "Ionic-liquid overscreening and crowding electric double-layer interface", {"mode": "stern_profile"}, "dusty_plum"),
        ("edlc_high_conc_compressed", "Compressed high-ionic-strength Stern double layer steep potential drop", {"mode": "stern_profile"}, "terracotta"),
        ("edlc_low_conc_extended", "Dilute electrolyte extended Gouy-Chapman diffuse double layer", {"mode": "stern_profile"}, "slate_blue"),
        ("edlc_pzc_neutral_surface", "Near potential-of-zero-charge symmetric interfacial ion distribution", {"mode": "stern_profile"}, "lab_graphite"),
        ("edlc_carbon_slit_pore", "Sub-nanometer porous carbon slit micropore desolvating counter-ions", {"mode": "nanopore"}, "lab_graphite"),
        ("edlc_cdc_carbide_pore", "Carbide-derived carbon micropore anomalous capacitance confinement", {"mode": "nanopore"}, "slate_blue"),
        ("edlc_graphene_slit_ion", "Layered reduced-graphene-oxide slit micropore supercapacitor channel", {"mode": "nanopore"}, "sage_teal"),
        ("edlc_mxene_intercalation", "Ti3C2Tx MXene 2D interlayer confined-ion supercapacitor channel", {"mode": "nanopore"}, "dusty_plum"),
        ("edlc_cof_pore_channel", "Redox-active COF 1D nanochannel ion transport supercapacitor", {"mode": "nanopore"}, "terracotta"),
        ("edlc_mof_conductive_pore", "Conductive Ni3(HITP)2 MOF micropore double-layer supercapacitor", {"mode": "nanopore"}, "sage_teal"),
        ("edlc_activated_carbon_mic", "Hierarchical activated-carbon mesopore-to-micropore ion desolvation", {"mode": "nanopore"}, "lab_graphite"),
        ("edlc_cation_size_matching", "Pore-size-matched bare cation confinement maximizing volumetric capacitance", {"mode": "nanopore"}, "muted_ochre"),
        ("edlc_water_in_salt_edl", "Water-in-salt superconcentrated electrolyte widened voltage window EDL", {"mode": "stern_profile"}, "slate_blue"),
        ("edlc_pseudocap_ruo2_edl", "Surface redox pseudocapacitive Helmholtz layer with proton transfer", {"mode": "stern_profile"}, "terracotta"),
        ("edlc_mno2_interfacial", "Aqueous MnO2 surface-adsorbed Na+ pseudocapacitive double layer", {"mode": "stern_profile"}, "muted_ochre"),
        ("edlc_asymmetric_hybrid", "Asymmetric hybrid capacitor polarized double-layer potential profile", {"mode": "stern_profile"}, "dusty_plum"),
        ("edlc_organic_teabf4_acn", "Organic TEABF4/acetonitrile 2.7V double-layer supercapacitor interface", {"mode": "stern_profile"}, "lab_graphite"),
        ("edlc_cnt_forest_channel", "Aligned carbon-nanotube forest fast ion-accessible nanochannel", {"mode": "nanopore"}, "lab_graphite"),
        ("edlc_biocarbon_hierarchical", "Biomass-derived hierarchical porous carbon ion-sieving micropore", {"mode": "nanopore"}, "sage_teal"),
        ("edlc_desalination_cdi", "Capacitive deionization double-layer ion-adsorption carbon pore", {"mode": "nanopore"}, "slate_blue"),
        ("edlc_solid_polymer_edl", "Solid-state gel-electrolyte double-layer interface for flexible micro-SC", {"mode": "stern_profile"}, "dusty_plum"),
        ("edlc_thermal_self_dischg", "Double-layer ion redistribution profile during supercapacitor self-discharge", {"mode": "stern_profile"}, "terracotta"),
    ],
    "nrr_haber_bosch": [
        ("nrr_distal_pcet_pathway", "Electrocatalytic NRR end-on distal proton-coupled electron transfer pathway", {"pathway": "distal"}, "sage_teal"),
        ("nrr_alternating_hydrazine", "Electrocatalytic NRR alternating *NH-NH2 pathway on metal surface", {"pathway": "alternating"}, "slate_blue"),
        ("nrr_dissociative_hb_b5", "Haber-Bosch dissociative N2 triple-bond cleavage at Fe/Ru B5 step site", {"pathway": "dissociative"}, "terracotta"),
        ("nrr_enzymatic_side_on", "Side-on enzymatic-like *N2 bridging adsorption on bimetallic surface", {"pathway": "enzymatic"}, "dusty_plum"),
        ("nrr_ru_step_haber_bosch", "Promoted Ru(0001) B5 step site dissociative ammonia synthesis", {"pathway": "dissociative"}, "lab_graphite"),
        ("nrr_fe_k_promoter_hb", "Potassium-promoted iron(111) Haber-Bosch N2 dissociation surface", {"pathway": "dissociative"}, "terracotta"),
        ("nrr_mo_single_atom_dist", "Mo-based catalyst end-on N2 activation via distal *NNH formation", {"pathway": "distal"}, "dusty_plum"),
        ("nrr_bi_p_block_her_supp", "p-Block bismuth surface suppressing HER during NRR distal hydrogenation", {"pathway": "distal"}, "slate_blue"),
        ("nrr_li_mediated_cycle", "Lithium-mediated electrochemical N2 dissociation to Li3N and NH3", {"pathway": "dissociative"}, "lab_graphite"),
        ("nrr_nitrogenase_femo_side", "Bio-inspired FeMo-cofactor side-on N2 bridging activation geometry", {"pathway": "enzymatic"}, "sage_teal"),
        ("nrr_nitride_mvk_surface", "Transition-metal nitride Mars-van Krevelen alternating N-vacancy NRR", {"pathway": "alternating"}, "terracotta"),
        ("nrr_au_nanorod_distal", "High-index gold nanorod end-on N2 electroreduction distal cascade", {"pathway": "distal"}, "muted_ochre"),
        ("nrr_co_mo_bimetallic_hb", "Co3Mo3N bimetallic Haber-Bosch low-pressure N2 cleavage surface", {"pathway": "dissociative"}, "slate_blue"),
        ("nrr_ti_mxene_side_on", "Ti3C2Tx MXene edge site side-on N2 back-donation elongation", {"pathway": "enzymatic"}, "dusty_plum"),
        ("nrr_boron_metal_free", "Metal-free boron-doped carbon pull-push end-on N2 activation", {"pathway": "distal"}, "sage_teal"),
        ("nrr_fe_sa_alternating", "Single-atom Fe site alternating protonation of adsorbed *N2H2", {"pathway": "alternating"}, "terracotta"),
        ("nrr_hydride_electride_hb", "Ru/C12A7 electride catalyst low-barrier Haber-Bosch N2 dissociation", {"pathway": "dissociative"}, "muted_ochre"),
        ("nrr_cu_nitrate_to_nh3", "Electrochemical nitrate-to-ammonia stepped reduction on Cu terrace", {"pathway": "distal"}, "terracotta"),
        ("nrr_plasma_catalytic_ni", "Plasma-activated vibrationally excited N2 dissociation on Ni terrace", {"pathway": "dissociative"}, "dusty_plum"),
        ("nrr_dual_atom_fe_mo_side", "Fe-Mo dual-atom bridge stabilizing side-on *N2 pi-backbonding", {"pathway": "enzymatic"}, "sage_teal"),
        ("nrr_ionic_liquid_n2_sol", "High-N2-solubility fluorinated electrolyte interface for distal NRR", {"pathway": "distal"}, "slate_blue"),
        ("nrr_pd_hydride_alt", "Alpha-PdH surface facilitating alternating hydrogenation of N2", {"pathway": "alternating"}, "lab_graphite"),
        ("nrr_v_nitride_surface", "Vanadium nitride surface-lattice nitrogen reduction to ammonia", {"pathway": "alternating"}, "dusty_plum"),
        ("nrr_photocatalytic_ov_bi", "Oxygen-vacancy BiOBr side-on N2 chemisorption for solar NH3 synthesis", {"pathway": "enzymatic"}, "muted_ochre"),
        ("nrr_co_hydride_b5_step", "Cobalt-hydride stepped surface low-temperature ammonia synthesis", {"pathway": "dissociative"}, "slate_blue"),
    ],
    "solar_cell_band_alignment": [
        ("solar_perovskite_nip_std", "Regular n-i-p halide perovskite solar cell layered band alignment", {"arch": "perovskite_nip"}, "muted_ochre"),
        ("solar_perovskite_pin_inv", "Inverted p-i-n perovskite solar cell staggered band cascade", {"arch": "perovskite_pin"}, "dusty_plum"),
        ("solar_dssc_tio2_ru_dye", "Dye-sensitized solar cell mesoporous TiO2 and Ru-dye band alignment", {"arch": "dssc"}, "terracotta"),
        ("solar_tandem_perov_si", "Perovskite-silicon monolithic tandem solar cell dual-gap alignment", {"arch": "tandem"}, "slate_blue"),
        ("solar_perovskite_sno2_etl", "SnO2 electron-transport-layer FAPbI3 perovskite n-i-p band diagram", {"arch": "perovskite_nip"}, "sage_teal"),
        ("solar_perovskite_niox_htl", "NiOx hole-transport-layer inverted p-i-n perovskite band diagram", {"arch": "perovskite_pin"}, "lab_graphite"),
        ("solar_dssc_cobalt_redox", "Cobalt-complex-mediator high-Voc dye-sensitized solar cell bands", {"arch": "dssc"}, "slate_blue"),
        ("solar_dssc_copper_indoor", "Copper-bipyridine ambient-light DSSC layered band alignment", {"arch": "dssc"}, "terracotta"),
        ("solar_tandem_all_perov", "All-perovskite wide-gap/narrow-gap Pb-Sn tandem band cascade", {"arch": "tandem"}, "muted_ochre"),
        ("solar_perovskite_2d_3d", "2D/3D passivated perovskite heterojunction electron-blocking alignment", {"arch": "perovskite_nip"}, "dusty_plum"),
        ("solar_perovskite_sam_pin", "Self-assembled-monolayer carbazole HTL inverted p-i-n band cascade", {"arch": "perovskite_pin"}, "sage_teal"),
        ("solar_dssc_organic_d_pi_a", "Metal-free donor-pi-acceptor organic dye DSSC energy alignment", {"arch": "dssc"}, "dusty_plum"),
        ("solar_perovskite_c60_etl", "C60 fullerene ETL inverted perovskite fast electron extraction", {"arch": "perovskite_pin"}, "lab_graphite"),
        ("solar_tandem_perov_cigs", "Flexible perovskite-CIGS thin-film tandem solar cell band diagram", {"arch": "tandem"}, "sage_teal"),
        ("solar_perovskite_lead_free", "Lead-free tin FASnI3 perovskite solar cell band alignment", {"arch": "perovskite_pin"}, "terracotta"),
        ("solar_perovskite_cs_inorg", "All-inorganic CsPbI3 thermally stable perovskite n-i-p band cascade", {"arch": "perovskite_nip"}, "terracotta"),
        ("solar_quantum_dot_pb_s", "Colloidal PbS quantum-dot solar cell graded band alignment", {"arch": "perovskite_nip"}, "lab_graphite"),
        ("solar_organic_bhj_nfa", "Non-fullerene acceptor organic solar cell donor-acceptor band cascade", {"arch": "perovskite_pin"}, "dusty_plum"),
        ("solar_dssc_solid_spiro", "Solid-state spiro-OMeTAD dye-sensitized solar cell energy levels", {"arch": "dssc"}, "muted_ochre"),
        ("solar_tandem_triple_junc", "Triple-junction perovskite-perovskite-Si cascade band alignment", {"arch": "tandem"}, "dusty_plum"),
        ("solar_perovskite_carbon_bk", "Hole-transport-free carbon-electrode printable perovskite band stack", {"arch": "perovskite_nip"}, "lab_graphite"),
        ("solar_dssc_cosensitized", "Co-sensitized panchromatic dye DSSC interfacial electron injection", {"arch": "dssc"}, "sage_teal"),
        ("solar_perovskite_bcp_buf", "BCP hole-blocking buffer layer inverted perovskite band cascade", {"arch": "perovskite_pin"}, "slate_blue"),
        ("solar_tandem_perov_opv", "Perovskite-organic hybrid tandem solar cell energy alignment", {"arch": "tandem"}, "terracotta"),
        ("solar_pec_tandem_pv_ec", "Integrated PV-electrolysis tandem absorber band alignment for H2", {"arch": "tandem"}, "sage_teal"),
    ],
    "photocatalytic_z_scheme": [
        ("photo_z_scheme_all_solid", "All-solid-state photocatalytic Z-scheme with conductive Au/C mediator", {"scheme": "z_scheme"}, "muted_ochre"),
        ("photo_s_scheme_step", "Direct step-scheme (S-scheme) semiconductor heterojunction charge separation", {"scheme": "s_scheme"}, "slate_blue"),
        ("photo_type2_staggered", "Type-II staggered semiconductor heterojunction e-/h+ spatial transfer", {"scheme": "type2"}, "sage_teal"),
        ("photo_schottky_pt_tio2", "Metal-semiconductor Schottky junction trapping photoelectrons at cocatalyst", {"scheme": "schottky"}, "lab_graphite"),
        ("photo_z_scheme_g_c3n4_wo3", "g-C3N4 / WO3 direct Z-scheme photocatalyst for overall water splitting", {"scheme": "z_scheme"}, "terracotta"),
        ("photo_z_scheme_bivo4_rh", "Rh-doped SrTiO3 / BiVO4 Z-scheme sheet for solar H2 and O2 evolution", {"scheme": "z_scheme"}, "sage_teal"),
        ("photo_s_scheme_tio2_cds", "TiO2 / CdS S-scheme heterojunction preserving high redox potentials", {"scheme": "s_scheme"}, "muted_ochre"),
        ("photo_s_scheme_co2_red", "S-scheme CO2 photoreduction heterojunction with built-in electric field", {"scheme": "s_scheme"}, "terracotta"),
        ("photo_type2_zno_tio2", "ZnO / TiO2 Type-II heterojunction cascading electrons across interface", {"scheme": "type2"}, "slate_blue"),
        ("photo_type2_mos2_cds", "MoS2 / CdS Type-II heterojunction for visible-light H2 generation", {"scheme": "type2"}, "dusty_plum"),
        ("photo_schottky_au_lspr", "Plasmonic Au/TiO2 hot-electron injection across Schottky barrier", {"scheme": "schottky"}, "muted_ochre"),
        ("photo_schottky_mxene_sink", "Ti3C2 MXene electron-sink Schottky heterojunction suppressing recombination", {"scheme": "schottky"}, "lab_graphite"),
        ("photo_z_scheme_redox_fe", "Redox-mediator Fe3+/Fe2+ liquid Z-scheme dual-semiconductor water splitting", {"scheme": "z_scheme"}, "slate_blue"),
        ("photo_z_scheme_cof_mof", "COF-MOF reticular Z-scheme heterojunction for artificial photosynthesis", {"scheme": "z_scheme"}, "sage_teal"),
        ("photo_s_scheme_bi2wo6", "Bi2WO6 / g-C3N4 2D/2D S-scheme heterojunction for pollutant oxidation", {"scheme": "s_scheme"}, "dusty_plum"),
        ("photo_type2_cu2o_tio2", "p-n Cu2O / TiO2 Type-II heterojunction driven by depletion field", {"scheme": "type2"}, "terracotta"),
        ("photo_schottky_ni_phosph", "Ni2P non-noble cocatalyst Schottky junction for solar H2 evolution", {"scheme": "schottky"}, "sage_teal"),
        ("photo_z_scheme_perovskite", "Halide perovskite / oxide Z-scheme heterojunction for CO2 photoreduction", {"scheme": "z_scheme"}, "muted_ochre"),
        ("photo_s_scheme_h2o2_syn", "S-scheme polymeric photocatalyst for solar O2-to-H2O2 production", {"scheme": "s_scheme"}, "slate_blue"),
        ("photo_type2_fe2o3_bivo4", "Hematite / BiVO4 Type-II tandem photoanode heterojunction", {"scheme": "type2"}, "terracotta"),
        ("photo_schottky_dual_cocat", "Dual-cocatalyst selective facet separation on semiconductor absorber", {"scheme": "schottky"}, "dusty_plum"),
        ("photo_z_scheme_n2_fix", "Z-scheme BiOBr / g-C3N4 heterojunction for photocatalytic N2 fixation", {"scheme": "z_scheme"}, "sage_teal"),
        ("photo_s_scheme_plastic_ref", "S-scheme photoreforming heterojunction converting plastic waste to H2", {"scheme": "s_scheme"}, "terracotta"),
        ("photo_type2_graphene_br", "Graphene-bridged Type-II semiconductor charge-extraction cascade", {"scheme": "type2"}, "lab_graphite"),
        ("photo_z_scheme_carbon_dot", "Carbon-quantum-dot mediated Z-scheme full-spectrum photocatalyst", {"scheme": "z_scheme"}, "dusty_plum"),
    ],
}


CATALOG_SPECS.update({
    "photoredox_cycle": [
        ("predox_reductive_quench", "Photoredox reductive quenching catalytic cycle with visible-light excitation", {"mode": "reductive_quench"}, "muted_ochre"),
        ("predox_oxidative_quench", "Photoredox oxidative quenching cycle generating oxidized photocatalyst", {"mode": "oxidative_quench"}, "slate_blue"),
        ("predox_dual_ni_sp2_sp3", "Metallaphotoredox dual Ir/Ni catalytic cycle for C(sp2)-C(sp3) coupling", {"mode": "dual_ni"}, "dusty_plum"),
        ("predox_led_vial_reactor", "Benchtop 450 nm blue-LED photoreactor vial with radial cooling manifold", {"mode": "led_vial"}, "slate_blue"),
        ("predox_ru_bpy3_red_q", "Ru(bpy)3(2+) reductive quenching photoredox cycle with amine donor", {"mode": "reductive_quench"}, "terracotta"),
        ("predox_ir_ppy3_ox_q", "fac-Ir(ppy)3 strongly reducing oxidative quenching photoredox cycle", {"mode": "oxidative_quench"}, "sage_teal"),
        ("predox_4czipn_organo_pc", "Metal-free 4CzIPN organic donor-acceptor photoredox catalytic cycle", {"mode": "reductive_quench"}, "muted_ochre"),
        ("predox_acridinium_ox_cat", "Mes-Acr+ Fukuzumi acridinium strongly oxidizing photoredox cycle", {"mode": "reductive_quench"}, "terracotta"),
        ("predox_dual_ni_decarbox", "Dual photoredox-nickel decarboxylative arylation interlocking cycles", {"mode": "dual_ni"}, "sage_teal"),
        ("predox_dual_ni_c_n_coup", "Dual photoredox-nickel C-N cross-coupling catalytic cycle", {"mode": "dual_ni"}, "slate_blue"),
        ("predox_dual_ni_c_o_ether", "Dual photoredox-nickel C-O esterification and etherification cycle", {"mode": "dual_ni"}, "terracotta"),
        ("predox_dual_cu_trifluorm", "Dual photoredox-copper radical trifluoromethylation catalytic cycle", {"mode": "dual_ni"}, "muted_ochre"),
        ("predox_dual_hat_thiol", "Photoredox-HAT synergistic hydrogen-atom-transfer alkylation cycle", {"mode": "dual_ni"}, "dusty_plum"),
        ("predox_eosin_y_green_led", "Green-LED Eosin-Y organic photoredox oxidative quenching cycle", {"mode": "oxidative_quench"}, "sage_teal"),
        ("predox_led_vial_365nm_uv", "365 nm UV-LED photoreactor vial for decatungstate HAT C-H activation", {"mode": "led_vial"}, "dusty_plum"),
        ("predox_led_vial_red_660", "Deep-red 660 nm LED photoreactor vial with Os(II) triplet photosensitizer", {"mode": "led_vial"}, "terracotta"),
        ("predox_led_vial_green_525", "525 nm green-LED benchtop photoreactor for Eosin-Y radical synthesis", {"mode": "led_vial"}, "sage_teal"),
        ("predox_led_vial_amber_590", "Amber-LED mild visible-light photoreactor vial with stir bar", {"mode": "led_vial"}, "muted_ochre"),
        ("predox_conpet_two_photon", "Consecutive photoinduced electron transfer (conPET) two-photon cycle", {"mode": "reductive_quench"}, "dusty_plum"),
        ("predox_electro_photocat", "Electrophotocatalytic radical-ion excitation cycle combining bias and light", {"mode": "oxidative_quench"}, "slate_blue"),
        ("predox_triplet_enet_2plus2", "Dexter triplet energy-transfer [2+2] photocycloaddition catalytic cycle", {"mode": "reductive_quench"}, "sage_teal"),
        ("predox_singlet_o2_rose_b", "Rose Bengal visible-light singlet-oxygen photooxygenation cycle", {"mode": "oxidative_quench"}, "terracotta"),
        ("predox_pcet_amide_n_rad", "Photoredox multisite-PCET amidyl radical cyclization catalytic cycle", {"mode": "reductive_quench"}, "slate_blue"),
        ("predox_giese_radical_add", "Photoredox Giese conjugate radical addition redox-neutral cycle", {"mode": "oxidative_quench"}, "muted_ochre"),
        ("predox_dual_pd_c_h_aryl", "Dual photoredox-palladium room-temperature C-H arylation cycle", {"mode": "dual_ni"}, "lab_graphite"),
    ],
    "microchannel_photoreactor": [
        ("mphoto_serpentine_glass", "Glass serpentine microchannel flow photoreactor under blue LED array", {"style": "serpentine"}, "muted_ochre"),
        ("mphoto_pfa_capillary_coil", "FEP/PFA fluoropolymer microcapillary continuous-flow photoreactor", {"style": "serpentine"}, "slate_blue"),
        ("mphoto_taylor_slug_o2", "Gas-liquid Taylor slug-flow microchannel photoreactor for photooxidation", {"style": "slug_flow"}, "sage_teal"),
        ("mphoto_slug_co2_carboxyl", "CO2 gas-liquid segmented slug-flow microchannel photocarboxylation", {"style": "slug_flow"}, "terracotta"),
        ("mphoto_uv_365_decatung", "365 nm UV-LED microchannel flow photoreactor for C(sp3)-H functionalization", {"style": "serpentine"}, "dusty_plum"),
        ("mphoto_high_press_bpr", "High-pressure back-pressure-regulated continuous-flow photoreactor chip", {"style": "serpentine"}, "lab_graphite"),
        ("mphoto_biphasic_slug_cf3", "Biphasic gas-liquid trifluoromethylation slug-flow microphotoreactor", {"style": "slug_flow"}, "muted_ochre"),
        ("mphoto_singlet_o2_artem", "Continuous-flow singlet-oxygen microchannel photoreactor for endoperoxides", {"style": "slug_flow"}, "terracotta"),
        ("mphoto_dual_ni_flow_chip", "Metallaphotoredox continuous-flow serpentine microreactor with T-mixer", {"style": "serpentine"}, "dusty_plum"),
        ("mphoto_cryo_cooled_chip", "Heat-exchanger-cooled microfluidic photoreactor maintaining isothermal T", {"style": "serpentine"}, "slate_blue"),
        ("mphoto_green_led_chip", "525 nm green-LED continuous-flow microchannel organic photoreactor", {"style": "serpentine"}, "sage_teal"),
        ("mphoto_h2_gas_slug_red", "H2 gas-liquid Taylor slug-flow photocatalytic hydrogenation chip", {"style": "slug_flow"}, "slate_blue"),
        ("mphoto_scaleup_numbering", "Numbered-up parallel microchannel photochemical flow synthesis plate", {"style": "serpentine"}, "lab_graphite"),
        ("mphoto_solid_slurry_slug", "Gas-segmented heterogeneous photocatalyst slurry flow microreactor", {"style": "slug_flow"}, "muted_ochre"),
        ("mphoto_2plus2_cyclobutane", "High-throughput [2+2] photocycloaddition continuous microreactor", {"style": "serpentine"}, "dusty_plum"),
        ("mphoto_azide_nitrene_flow", "Safe microchannel photochemical azide-to-nitrene continuous reactor", {"style": "serpentine"}, "terracotta"),
        ("mphoto_chlorination_cl2", "On-demand photochlorination gas-liquid slug-flow microreactor", {"style": "slug_flow"}, "sage_teal"),
        ("mphoto_pet_raft_polymer", "PET-RAFT living photopolymerization continuous microchannel reactor", {"style": "serpentine"}, "dusty_plum"),
        ("mphoto_electro_photo_flow", "Integrated continuous-flow photoelectrochemical microfluidic chip", {"style": "serpentine"}, "slate_blue"),
        ("mphoto_red_led_deep_pen", "Red-LED long-pathlength microchannel photoreactor for scale-up", {"style": "serpentine"}, "terracotta"),
        ("mphoto_o2_air_aerobic_ox", "Aerobic air-segmented Taylor slug-flow photocatalytic alcohol oxidation", {"style": "slug_flow"}, "sage_teal"),
        ("mphoto_diazo_carbene_flow", "Blue-LED continuous-flow diazo photolysis carbene insertion reactor", {"style": "serpentine"}, "muted_ochre"),
        ("mphoto_biocatalytic_photo", "Photoenzymatic continuous-flow microchannel reactor with LED bank", {"style": "serpentine"}, "sage_teal"),
        ("mphoto_co_carbonylation", "CO gas-liquid slug-flow photo-carbonylation microchannel reactor", {"style": "slug_flow"}, "lab_graphite"),
        ("mphoto_inline_nmr_pat", "Process-analytical continuous-flow microchannel photoreactor loop", {"style": "serpentine"}, "slate_blue"),
    ],
    "sabatier_volcano_catalyst": [
        ("sabatier_volcano_her_pt", "Sabatier HER volcano plot with Pt near optimal thermoneutral Delta GH=0", {"mode": "volcano"}, "slate_blue"),
        ("sabatier_volcano_orr_pt3ni", "Sabatier ORR activity volcano plot peaking near Pt3Ni alloy binding", {"mode": "volcano"}, "terracotta"),
        ("sabatier_volcano_oer_ruo2", "Sabatier OER scaling-relation volcano plot vs (*O - *OH) descriptor", {"mode": "volcano"}, "dusty_plum"),
        ("sabatier_volcano_ammonia", "Sabatier Haber-Bosch ammonia synthesis volcano plot vs N-binding energy", {"mode": "volcano"}, "sage_teal"),
        ("sabatier_volcano_co2rr_cu", "Sabatier CO2RR volcano plot positioning Cu at optimal *CO binding apex", {"mode": "volcano"}, "terracotta"),
        ("sabatier_volcano_co_ox", "Sabatier CO oxidation volcano plot balancing CO and O2 chemisorption", {"mode": "volcano"}, "muted_ochre"),
        ("sabatier_volcano_hds_mos2", "Hydrodesulfurization Sabatier volcano plot vs metal-sulfur bond strength", {"mode": "volcano"}, "lab_graphite"),
        ("sabatier_volcano_methanat", "CO2 methanation Sabatier volcano plot peaking over Ru and Ni catalysts", {"mode": "volcano"}, "sage_teal"),
        ("sabatier_volcano_nrr_lim", "Electrochemical NRR Sabatier volcano plot highlighting scaling limits", {"mode": "volcano"}, "dusty_plum"),
        ("sabatier_volcano_formate", "CO2-to-formate Sabatier volcano plot versus *OCHO binding strength", {"mode": "volcano"}, "slate_blue"),
        ("sabatier_volcano_wgs_cu", "Water-gas shift reaction Sabatier volcano plot peaking on Cu and Pt", {"mode": "volcano"}, "terracotta"),
        ("sabatier_volcano_alkyne", "Selective alkyne semi-hydrogenation Sabatier volcano near Pd alloys", {"mode": "volcano"}, "muted_ochre"),
        ("hetcat_pt_al2o3_support", "Faceted Pt Wulff nanoparticle supported on mesoporous gamma-Al2O3", {"mode": "supported_np"}, "terracotta"),
        ("hetcat_au_ceo2_perimeter", "Gold nanoparticle on reducible CeO2 support with active perimeter sites", {"mode": "supported_np"}, "muted_ochre"),
        ("hetcat_cu_zno_methanol", "Cu/ZnO/Al2O3 industrial methanol synthesis supported nanoparticle catalyst", {"mode": "supported_np"}, "terracotta"),
        ("hetcat_pd_carbon_hydrog", "Palladium nanoparticle anchored on mesoporous carbon hydrogenation support", {"mode": "supported_np"}, "lab_graphite"),
        ("hetcat_ni_sio2_reforming", "Nickel nanoparticle on mesoporous SiO2 for dry methane reforming", {"mode": "supported_np"}, "slate_blue"),
        ("hetcat_ru_mgo_ammonia", "Ruthenium nanoparticle on basic MgO support for ammonia catalysis", {"mode": "supported_np"}, "sage_teal"),
        ("hetcat_rh_tio2_smsi", "Strong metal-support interaction TiOx overlayer encapsulating Rh/TiO2", {"mode": "sms_interface"}, "terracotta"),
        ("hetcat_pt_ceo2_smsi_ox", "SMSI reducible CeO2 thin overlayer stabilizing Pt nanoparticle edges", {"mode": "sms_interface"}, "muted_ochre"),
        ("hetcat_au_tio2_smsi_co", "SMSI TiO2-encapsulated Au nanocatalyst resisting high-temp sintering", {"mode": "sms_interface"}, "dusty_plum"),
        ("hetcat_ni_tio2_smsi_co2", "SMSI TiOx-decorated Ni nanoparticle tuning CO2 methanation selectivity", {"mode": "sms_interface"}, "sage_teal"),
        ("hetcat_co_zro2_fischer", "Cobalt nanoparticle on porous ZrO2 for Fischer-Tropsch C-C chain growth", {"mode": "supported_np"}, "slate_blue"),
        ("hetcat_ag_al2o3_epox", "Silver nanoparticle on alpha-Al2O3 for ethylene epoxidation catalysis", {"mode": "supported_np"}, "lab_graphite"),
        ("hetcat_pd_ceo2_smsi_auto", "Three-way automotive exhaust Pd/CeO2 SMSI oxygen-storage catalyst", {"mode": "sms_interface"}, "terracotta"),
    ],
    "single_atom_catalyst_mn4": [
        ("sac_fe_n4_graphene_orr", "Fe-N4 single-atom catalyst coordinated in graphene divacancy for ORR", {"coord": "mn4"}, "dusty_plum"),
        ("sac_ni_n4_co2_to_co", "Ni-N4 pyridinic single-atom catalyst for high-FE CO2-to-CO reduction", {"coord": "mn4"}, "sage_teal"),
        ("sac_co_n4_h2o2_select", "Co-N4 single-atom catalyst selective for 2-electron H2O2 production", {"coord": "mn4"}, "slate_blue"),
        ("sac_cu_n4_nitrate_nh3", "Cu-N4 single-atom catalyst on N-doped carbon for nitrate reduction", {"coord": "mn4"}, "terracotta"),
        ("sac_pt_n4_her_ultra_low", "Pt-N4 single-atom catalyst maximizing atomic utilization for acidic HER", {"coord": "mn4"}, "lab_graphite"),
        ("sac_mn_n4_fenton_like", "Mn-N4 single-atom catalyst activating peroxymonosulfate oxidation", {"coord": "mn4"}, "dusty_plum"),
        ("sac_ru_n4_oer_acid", "Ru-N4 graphene-embedded single-atom catalyst for acidic water oxidation", {"coord": "mn4"}, "slate_blue"),
        ("sac_zn_n4_co2_epoxide", "Zn-N4 Lewis-acidic single-atom catalyst for CO2 cycloaddition", {"coord": "mn4"}, "sage_teal"),
        ("sac_fe_n4_axial_o2", "Fe-N4 single-atom site with axial end-on *O2 adsorption intermediate", {"coord": "mn4_axial"}, "terracotta"),
        ("sac_fe_n4_axial_oh_tune", "Fe-N4-OH five-coordinate site with axial ligand electronic modulation", {"coord": "mn4_axial"}, "dusty_plum"),
        ("sac_co_n4_axial_ooh", "Co-N4 single-atom catalyst binding axial *OOH intermediate in ORR", {"coord": "mn4_axial"}, "slate_blue"),
        ("sac_ni_n4_axial_cooh", "Ni-N4 single-atom site stabilizing axial *COOH during CO2RR", {"coord": "mn4_axial"}, "sage_teal"),
        ("sac_cu_n4_axial_no3", "Cu-N4 site with axial *NO3 coordination for electrocatalytic NH3", {"coord": "mn4_axial"}, "terracotta"),
        ("sac_fe_n3_unsat_site", "Coordinatively unsaturated Fe-N3 trigonal single-atom graphene site", {"coord": "mn3"}, "terracotta"),
        ("sac_ni_n3_vacancy_co2", "Low-coordinate Ni-N3-V single-atom site lowering *COOH formation barrier", {"coord": "mn3"}, "sage_teal"),
        ("sac_co_n3_pyridinic", "Trigonal Co-N3 single-atom site on edge-rich N-doped graphene", {"coord": "mn3"}, "slate_blue"),
        ("sac_mo_n3_nrr_site", "Mo-N3 single-atom graphene site activating dinitrogen triple bond", {"coord": "mn3"}, "dusty_plum"),
        ("sac_fe_co_dual_atom_n6", "Binuclear Fe-Co dual-atom N6 graphene site enabling O-O bridge cleavage", {"coord": "dual_atom"}, "terracotta"),
        ("sac_ni_fe_dual_atom_oer", "Ni-Fe dual-atom catalyst in graphene divacancy for bifunctional OER/ORR", {"coord": "dual_atom"}, "sage_teal"),
        ("sac_cu_cu_dual_c2_coup", "Cu-Cu diatomic site on N-doped carbon promoting C-C coupling in CO2RR", {"coord": "dual_atom"}, "terracotta"),
        ("sac_pt_ru_dual_atom_her", "Pt-Ru dual-atom dimer site accelerating alkaline water dissociation", {"coord": "dual_atom"}, "slate_blue"),
        ("sac_fe_n2s2_asym_coord", "Asymmetric Fe-N2S2 sulfur-doped single-atom catalyst tuning d-band center", {"coord": "mn2s2"}, "muted_ochre"),
        ("sac_co_n2s2_p_doped", "Heteroatom-coordinated Co-N2S2 single-atom site with charge polarization", {"coord": "mn2s2"}, "dusty_plum"),
        ("sac_ni_n2s2_alkaline", "Ni-N2S2 asymmetric coordination site optimizing *H adsorption energy", {"coord": "mn2s2"}, "sage_teal"),
        ("sac_cu_n2s2_co2_formate", "Cu-N2S2 sulfur-modulated single-atom catalyst for selective CO2RR", {"coord": "mn2s2"}, "muted_ochre"),
    ],
    "zeolite_shape_selective": [
        ("zeo_zsm5_reactant_sel", "MFI ZSM-5 10-ring zeolite channel excluding branched alkanes", {"mode": "reactant"}, "sage_teal"),
        ("zeo_zsm5_para_xylene", "ZSM-5 product shape-selective diffusion favoring para-xylene over ortho", {"mode": "product"}, "slate_blue"),
        ("zeo_mfi_ts_confinement", "Zeolite microporous cage transition-state shape selectivity at Bronsted site", {"mode": "transition_state"}, "dusty_plum"),
        ("zeo_fau_y_fcc_cracking", "FAU zeolite-Y 12-membered-ring supercage for fluid catalytic cracking", {"mode": "transition_state"}, "terracotta"),
        ("zeo_sapo34_mto_olefin", "CHA SAPO-34 cage methanol-to-olefins product-selective ethylene exit", {"mode": "product"}, "sage_teal"),
        ("zeo_beta_alkylation", "BEA zeolite-beta 12-ring pore shape-selective benzene alkylation", {"mode": "reactant"}, "slate_blue"),
        ("zeo_mordenite_carbonyla", "MOR mordenite side-pocket confinement for dimethyl ether carbonylation", {"mode": "transition_state"}, "muted_ochre"),
        ("zeo_cu_ssz13_nh3_scr", "Cu-SSZ-13 chabazite zeolite cage for selective NOx NH3-SCR reduction", {"mode": "transition_state"}, "slate_blue"),
        ("zeo_ts1_ti_epoxidation", "Titanium silicalite TS-1 MFI zeolite pore for H2O2 alkene epoxidation", {"mode": "reactant"}, "sage_teal"),
        ("zeo_sn_beta_glucose", "Lewis-acidic Sn-Beta zeolite pocket catalyzing glucose-to-fructose shift", {"mode": "transition_state"}, "muted_ochre"),
        ("zeo_lta_4a_mol_sieve", "LTA molecular-sieve zeolite aperture excluding bulky branched hydrocarbons", {"mode": "reactant"}, "lab_graphite"),
        ("zeo_ferrierite_isomer", "FER ferrierite 10-ring channel selectively forming isobutene product", {"mode": "product"}, "terracotta"),
        ("zeo_mww_mcm22_ethylb", "MWW MCM-22 supercage pocket suppressing bulky polyalkylated side products", {"mode": "transition_state"}, "dusty_plum"),
        ("zeo_fe_zsm5_n2o_ch4", "Fe-ZSM-5 alpha-oxygen micropore oxidizing methane to methanol", {"mode": "transition_state"}, "terracotta"),
        ("zeo_pt_zsm5_hydroisom", "Bifunctional Pt/ZSM-5 zeolite channel for linear alkane hydroisomerization", {"mode": "reactant"}, "lab_graphite"),
        ("zeo_hierarchical_meso", "Hierarchical micro-mesoporous ZSM-5 accelerating para-isomer egress", {"mode": "product"}, "sage_teal"),
        ("zeo_ga_zsm5_aromatiz", "Ga-ZSM-5 microporous cage propane-to-aromatics cyclization", {"mode": "product"}, "dusty_plum"),
        ("zeo_pd_cha_passive_nox", "Pd-chabazite zeolite pore trapping cold-start NOx at ion-exchange site", {"mode": "transition_state"}, "slate_blue"),
        ("zeo_usy_hydrocracking", "Ultrastable Y zeolite 12-ring cage hydrocracking heavy polyolefins", {"mode": "reactant"}, "terracotta"),
        ("zeo_mfi_toluene_dispr", "Toluene disproportionation inside ZSM-5 channel yielding para-xylene", {"mode": "product"}, "slate_blue"),
        ("zeo_al_pairing_acid", "Paired framework Al Bronsted acid sites inside zeolite 10-ring window", {"mode": "transition_state"}, "dusty_plum"),
        ("zeo_bio_oil_upgrading", "Shape-selective ZSM-5 catalytic fast pyrolysis upgrading biomass oxygenates", {"mode": "product"}, "sage_teal"),
        ("zeo_silicalite_adsorp", "Hydrophobic all-silica silicalite-1 molecular-sieving alkane separation", {"mode": "reactant"}, "lab_graphite"),
        ("zeo_co2_methanation_ni", "Zeolite-encapsulated Ni nanocluster preventing sintering during CO2 capture", {"mode": "transition_state"}, "terracotta"),
        ("zeo_plastic_cracking", "ZSM-5 10-ring pore selectively cracking polyethylene into light olefins", {"mode": "product"}, "muted_ochre"),
    ],
    "mof_cof_reticular": [
        ("mof_sql_paddlewheel_2d", "2D square-grid (sql) Cu-paddlewheel MOF nanosheet with catalytic pores", {"net": "sql"}, "sage_teal"),
        ("mof_pcu_3d_mof5_cage", "3D primitive cubic (pcu) MOF-5 Zn4O unit cell enclosing spherical pore", {"net": "pcu_3d"}, "slate_blue"),
        ("cof_hcb_honeycomb_imine", "2D honeycomb (hcb) imine-linked covalent organic framework sheet", {"net": "hcb"}, "muted_ochre"),
        ("cof_kagome_dual_pore", "Dual-pore Kagome-topology 2D COF with hexagonal and triangular channels", {"net": "kagome"}, "dusty_plum"),
        ("mof_uio66_zr6_pcu", "Zr6-oxo cluster UiO-66 reticular cubic framework with open defect pore", {"net": "pcu_3d"}, "sage_teal"),
        ("mof_hkust1_cu_open_site", "Open-metal-site Cu-BTC reticular cage for Lewis-acid catalysis", {"net": "pcu_3d"}, "slate_blue"),
        ("mof_zif8_sodalite_cage", "ZIF-8 imidazolate reticular cage with hydrophobic gas-selective aperture", {"net": "pcu_3d"}, "dusty_plum"),
        ("mof_porphyrin_pcn222", "Metalloporphyrin-linked 2D square-grid MOF electrocatalytic framework", {"net": "sql"}, "terracotta"),
        ("mof_ni3_hitp2_cond_hcb", "Electrically conductive 2D Ni3(HITP)2 honeycomb MOF electrocatalyst", {"net": "hcb"}, "lab_graphite"),
        ("mof_mil101_cr_mesopore", "Mesoporous reticular Cr-terephthalate MOF cage hosting guest catalyst", {"net": "kagome"}, "sage_teal"),
        ("cof_triazine_ctf_photo", "Covalent triazine framework (CTF) hcb sheet for visible photocatalysis", {"net": "hcb"}, "muted_ochre"),
        ("cof_boroxine_cof5_hcb", "Boronate-ester COF-5 2D hexagonal honeycomb reticular porosity", {"net": "hcb"}, "slate_blue"),
        ("cof_sp2_carbon_conj", "Fully conjugated sp2-carbon-linked 2D square-grid COF semiconductor", {"net": "sql"}, "terracotta"),
        ("cof_beta_ketoenamine", "Acid-stable beta-ketoenamine TpPa COF honeycomb photocatalytic net", {"net": "hcb"}, "sage_teal"),
        ("cof_kagome_star_co2", "Star-shaped dual-pore Kagome COF hosting Co-porphyrin CO2RR sites", {"net": "kagome"}, "terracotta"),
        ("mof_nu1000_zr_kagome", "Zr6-based NU-1000 Kagome MOF with mesopore and triangular micropore", {"net": "kagome"}, "slate_blue"),
        ("mof_mof74_open_mg_co2", "Open-metal-site Mg-MOF-74 honeycomb channel for flue-gas CO2 capture", {"net": "hcb"}, "sage_teal"),
        ("mof_mof808_water_harv", "Hydrophilic Zr-MOF reticular cage for atmospheric water harvesting", {"net": "pcu_3d"}, "slate_blue"),
        ("mof_sql_co_salen_chiral", "Chiral Co-salen square-grid 2D MOF for asymmetric epoxide ring-opening", {"net": "sql"}, "dusty_plum"),
        ("mof_pcu_isoreticular", "Isoreticular expanded-linker cubic MOF maximizing gravimetric H2 uptake", {"net": "pcu_3d"}, "muted_ochre"),
        ("cof_sql_pyrene_photo", "Pyrene-node 2D sql COF harvesting visible photons for H2O2 production", {"net": "sql"}, "muted_ochre"),
        ("cof_kagome_proton_cond", "Sulfonated Kagome COF dual-channel anhydrous proton conductor", {"net": "kagome"}, "slate_blue"),
        ("mof_bio_enzyme_encap", "Mesoporous MOF reticular cage encapsulating stabilized biocatalytic enzyme", {"net": "pcu_3d"}, "sage_teal"),
        ("mof_post_synth_metal", "Post-synthetically metalated bipyridine MOF catalytic framework", {"net": "sql"}, "dusty_plum"),
        ("cof_redox_anthraquinone", "Anthraquinone-linked hcb COF pseudocapacitive battery cathode net", {"net": "hcb"}, "terracotta"),
    ],
    "organometallic_cross_coupling": [
        ("xcoup_suzuki_miyaura_pd", "Pd-catalyzed Suzuki-Miyaura cross-coupling cycle (OA -> TM -> RE)", {"steps": 3}, "dusty_plum"),
        ("xcoup_buchwald_hartwig", "Pd-catalyzed Buchwald-Hartwig C-N amination catalytic cycle", {"steps": 3}, "slate_blue"),
        ("xcoup_negishi_organozn", "Pd/Ni-catalyzed Negishi organozinc cross-coupling catalytic cycle", {"steps": 3}, "sage_teal"),
        ("xcoup_stille_organostan", "Pd-catalyzed Stille organotin cross-coupling catalytic cycle", {"steps": 3}, "terracotta"),
        ("xcoup_sonogashira_cu_pd", "Pd/Cu Sonogashira sp2-sp alkyne cross-coupling catalytic cycle", {"steps": 3}, "muted_ochre"),
        ("xcoup_kumada_grignard", "Ni-catalyzed Kumada-Corriu Grignard cross-coupling cycle", {"steps": 3}, "sage_teal"),
        ("xcoup_hiyama_organosil", "Fluoride-activated Hiyama organosilane Pd cross-coupling cycle", {"steps": 3}, "slate_blue"),
        ("xcoup_mizoroki_heck_4st", "Mizoroki-Heck alkene arylation 4-step cycle with beta-hydride elimination", {"steps": 4}, "dusty_plum"),
        ("xcoup_ni_reductive_xec", "Ni-catalyzed cross-electrophile reductive coupling 4-step cycle", {"steps": 4}, "terracotta"),
        ("xcoup_ullmann_cu_cn", "Cu(I)/Cu(III) Ullmann-Goldberg aryl C-N/C-O coupling catalytic cycle", {"steps": 3}, "terracotta"),
        ("xcoup_chan_lam_cu_o2", "Aerobic Cu-catalyzed Chan-Lam oxidative boronic-acid coupling cycle", {"steps": 4}, "sage_teal"),
        ("xcoup_tsuji_trost_allyl", "Pd-catalyzed Tsuji-Trost pi-allyl nucleophilic substitution cycle", {"steps": 3}, "muted_ochre"),
        ("xcoup_wilkinson_rh_hyd", "Rh(I)/Rh(III) Wilkinson homogeneous alkene hydrogenation 4-step cycle", {"steps": 4}, "slate_blue"),
        ("xcoup_hydroformylation", "Rh-catalyzed oxo hydroformylation CO-insertion 4-step catalytic cycle", {"steps": 4}, "muted_ochre"),
        ("xcoup_olefin_metathesis", "Ru-carbene Chauvin metallacyclobutane olefin metathesis catalytic cycle", {"steps": 4}, "sage_teal"),
        ("xcoup_c_h_activation_pd", "Pd(II)/Pd(IV) directed C-H activation and functionalization cycle", {"steps": 3}, "dusty_plum"),
        ("xcoup_ir_c_h_borylation", "Ir(III)/Ir(V) sterically controlled arene C-H borylation cycle", {"steps": 3}, "slate_blue"),
        ("xcoup_wacker_oxidation", "Pd(II)/Cu(II) Wacker aerobic ethylene-to-acetaldehyde 4-step cycle", {"steps": 4}, "terracotta"),
        ("xcoup_rh_methanol_carb", "Rh-catalyzed methanol carbonylation to acetic acid cycle", {"steps": 4}, "lab_graphite"),
        ("xcoup_fe_catalyzed_cc", "Earth-abundant Fe-catalyzed cross-coupling catalytic cycle", {"steps": 3}, "terracotta"),
        ("xcoup_co_hydrofunctional", "Co-catalyzed Markovnikov alkene hydrofunctionalization cycle", {"steps": 4}, "slate_blue"),
        ("xcoup_pd_carbonylation", "Pd-catalyzed alkoxycarbonylation inserting CO prior to elimination", {"steps": 4}, "muted_ochre"),
        ("xcoup_au_alkyne_cycliz", "Au(I)/Au(III) redox cross-coupling catalytic cycle", {"steps": 3}, "muted_ochre"),
        ("xcoup_ni_chain_walking", "Ni-hydride chain-walking remote C(sp3)-H arylation 4-step cycle", {"steps": 4}, "dusty_plum"),
        ("xcoup_pd_decarboxylative", "Pd-catalyzed decarboxylative biaryl coupling eliminating CO2", {"steps": 3}, "sage_teal"),
    ],
    "chiral_ligand_pocket": [
        ("chiral_binap_ru_r_ts", "C2-symmetric (R)-BINAP chiral ligand quadrant pocket guiding Si-face attack", {"enantiomer": "R"}, "dusty_plum"),
        ("chiral_binap_ru_s_ts", "C2-symmetric (S)-BINAP enantiomeric ligand pocket favoring Re-face attack", {"enantiomer": "S"}, "slate_blue"),
        ("chiral_box_cu_cycloprop", "Bis(oxazoline) Cu(I) chiral quadrant pocket for asymmetric cyclopropanation", {"enantiomer": "R"}, "terracotta"),
        ("chiral_pybox_lanthanide", "PyBOX tridentate chiral pocket sterically shielding opposite quadrants", {"enantiomer": "S"}, "sage_teal"),
        ("chiral_jacobsen_salen", "Mn-salen chiral ligand pocket steering asymmetric alkene epoxidation", {"enantiomer": "R"}, "dusty_plum"),
        ("chiral_bisphospholane_rh", "Bis(phospholane) rigid C2-chiral pocket for enamide hydrogenation", {"enantiomer": "S"}, "slate_blue"),
        ("chiral_ferrocenyl_diphos", "Ferrocenyl diphosphine asymmetric ligand pocket for imine hydrogenation", {"enantiomer": "R"}, "muted_ochre"),
        ("chiral_cpa_binol_organo", "Chiral phosphoric acid (CPA) BINOL confined pocket activating imine", {"enantiomer": "S"}, "dusty_plum"),
        ("chiral_proline_enamine", "MacMillan/proline organocatalytic chiral steric shield for aldol TS", {"enantiomer": "R"}, "sage_teal"),
        ("chiral_cinchona_thiourea", "Bifunctional cinchona-thiourea H-bonding chiral transition-state pocket", {"enantiomer": "S"}, "terracotta"),
        ("chiral_trost_dppba_allyl", "Trost modular chiral pocket controlling asymmetric allylic alkylation", {"enantiomer": "R"}, "slate_blue"),
        ("chiral_noyori_diamine", "Noyori Ru-DPEN bifunctional chiral pocket for asymmetric transfer hydrogenation", {"enantiomer": "S"}, "sage_teal"),
        ("chiral_sharpless_det", "Sharpless tartrate-Ti chiral pocket directing allylic alcohol epoxidation", {"enantiomer": "R"}, "muted_ochre"),
        ("chiral_nhc_carbene_ts", "Chiral N-heterocyclic carbene (NHC) steric quadrant Breslow intermediate", {"enantiomer": "S"}, "dusty_plum"),
        ("chiral_phosphoramidite", "Feringa phosphoramidite Cu chiral pocket for conjugate addition", {"enantiomer": "R"}, "terracotta"),
        ("chiral_spiro_spinol_ir", "Rigid spiro-SPINOL chiral ligand pocket for ketone hydrogenation", {"enantiomer": "S"}, "slate_blue"),
        ("chiral_photoredox_lewis", "Chiral Lewis-acid pocket steering enantioselective radical trapping", {"enantiomer": "R"}, "muted_ochre"),
        ("chiral_biaryl_diphos_cu", "Narrow-dihedral biaryl diphosphine chiral pocket for Cu-H hydroamination", {"enantiomer": "S"}, "terracotta"),
        ("chiral_imidodiphosphor", "Confined IDPi superacid chiral pocket mimicking enzyme active site", {"enantiomer": "R"}, "dusty_plum"),
        ("chiral_phase_transfer", "Quaternary ammonium cinchona phase-transfer chiral ion-pair pocket", {"enantiomer": "S"}, "sage_teal"),
        ("chiral_oxazaborolidine", "CBS oxazaborolidine chiral pocket controlling ketone borane reduction", {"enantiomer": "R"}, "slate_blue"),
        ("chiral_rh_diene_conjug", "Chiral diene Rh(I) quadrant pocket for asymmetric 1,4-arylation", {"enantiomer": "S"}, "dusty_plum"),
        ("chiral_pd_spiro_heck", "Enantioselective intramolecular Heck chiral diphosphine transition state", {"enantiomer": "R"}, "terracotta"),
        ("chiral_ni_bisox_xec", "Enantioselective Ni-BOX chiral pocket for radical cross-electrophile coupling", {"enantiomer": "S"}, "sage_teal"),
        ("chiral_kinetic_resolut", "Asymmetric kinetic resolution chiral pocket discriminating R/S enantiomers", {"enantiomer": "R"}, "muted_ochre"),
    ],
    "biocatalytic_enzyme_cascade": [
        ("biocat_kred_gdh_nadph", "Ketoreductase (KRED) asymmetric reduction with GDH NADPH regeneration loop", {"steps": 2}, "sage_teal"),
        ("biocat_transaminase_plp", "Transaminase chiral amine synthesis coupled to LDH/GDH cofactor recycling", {"steps": 2}, "slate_blue"),
        ("biocat_p450_monoox_nadph", "Engineered P450 C-H hydroxylation with formate-dehydrogenase NADH loop", {"steps": 2}, "dusty_plum"),
        ("biocat_3step_islatravir", "Three-enzyme biocatalytic cascade with ATP/PPK polyphosphate regeneration", {"steps": 3}, "sage_teal"),
        ("biocat_ired_imine_red", "Imine reductase (IRED) biocatalytic cascade with glucose cofactor loop", {"steps": 2}, "terracotta"),
        ("biocat_ene_reductase_fmn", "Old Yellow Enzyme ene-reductase cascade with GDH NAD(P)H recycling", {"steps": 2}, "muted_ochre"),
        ("biocat_baeyer_villiger", "Baeyer-Villiger monooxygenase lactone cascade with NADPH regeneration", {"steps": 2}, "slate_blue"),
        ("biocat_3step_nylon_monom", "Three-enzyme one-pot cyclohexane-to-caprolactone redox-neutral cascade", {"steps": 3}, "sage_teal"),
        ("biocat_3step_amino_acid", "Three-enzyme chemoenzymatic alpha-amino acid synthesis with NADH loop", {"steps": 3}, "dusty_plum"),
        ("biocat_alcohol_ox_cat", "Galactose oxidase and catalase coupled cascade with O2/H2O2 turnover", {"steps": 2}, "sage_teal"),
        ("biocat_hydrogen_borrowing", "Dual ADH-AmDH redox-self-sufficient hydrogen-borrowing amination loop", {"steps": 2}, "slate_blue"),
        ("biocat_peroxygenase_upo", "Unspecific peroxygenase (UPO) oxyfunctionalization with in situ H2O2 loop", {"steps": 2}, "terracotta"),
        ("biocat_3step_co2_starch", "Cell-free multi-enzyme artificial CO2-to-starch cascade with ATP recycling", {"steps": 3}, "sage_teal"),
        ("biocat_3step_nucleoside", "Three-enzyme kinase/phosphorylase nucleoside cascade with ATP regeneration", {"steps": 3}, "dusty_plum"),
        ("biocat_halogenase_fad", "Flavin-dependent halogenase regioselective C-H chlorination with Fre loop", {"steps": 2}, "muted_ochre"),
        ("biocat_methyltransf_sam", "Methyltransferase biocatalytic cascade with enzymatic SAM regeneration", {"steps": 2}, "dusty_plum"),
        ("biocat_photoenzymatic", "Photoenzymatic ene-reductase radical cyclization with cofactor turnover", {"steps": 2}, "muted_ochre"),
        ("biocat_electroenzymatic", "Electro-biocatalytic enzyme cascade with cathodic NADH regeneration", {"steps": 2}, "slate_blue"),
        ("biocat_lipase_dkr_ru", "Chemoenzymatic lipase-Ru dynamic kinetic resolution cascade", {"steps": 2}, "terracotta"),
        ("biocat_3step_terpene_syn", "Three-enzyme cell-free terpene biosynthesis with ATP/NADPH loops", {"steps": 3}, "sage_teal"),
        ("biocat_petase_mhetase", "Dual PETase / MHETase enzymatic plastic depolymerization cascade", {"steps": 2}, "sage_teal"),
        ("biocat_3step_bio_fdca", "Three-enzyme HMF-to-FDCA bio-polymer monomer oxidation cascade", {"steps": 3}, "muted_ochre"),
        ("biocat_nitrile_hydratase", "Nitrile hydratase / amidase green aqueous hydration biocatalytic loop", {"steps": 2}, "slate_blue"),
        ("biocat_carboxylase_co2", "Decarboxylase-reverse CO2 fixation cascade coupled to ATP recycling", {"steps": 2}, "terracotta"),
        ("biocat_3step_glycosyl", "Three-enzyme glycosyltransferase oligosaccharide cascade with UDP loop", {"steps": 3}, "dusty_plum"),
    ],
    "surface_adsorption_mechanism": [
        ("surf_lh_co_oxidation", "Langmuir-Hinshelwood coadsorbed *CO + *O surface diffusion and CO2 desorption", {"mech": "lh"}, "terracotta"),
        ("surf_er_direct_impact", "Eley-Rideal direct gas-phase collision onto chemisorbed surface *A", {"mech": "er"}, "slate_blue"),
        ("surf_mvk_oxygen_vacancy", "Mars-van Krevelen lattice-oxygen consumption and O2 vacancy healing", {"mech": "mvk_vacancy"}, "muted_ochre"),
        ("surf_lh_alkene_horiuti", "Horiuti-Polanyi Langmuir-Hinshelwood coadsorbed *H and alkene hydrogenation", {"mech": "lh"}, "sage_teal"),
        ("surf_lh_co2_cc_coupling", "Langmuir-Hinshelwood *CO-*CO surface dimerization on Cu(100) terrace", {"mech": "lh"}, "terracotta"),
        ("surf_lh_her_tafel_step", "Langmuir-Hinshelwood Tafel recombination of two adsorbed *H atoms to H2", {"mech": "lh"}, "slate_blue"),
        ("surf_er_heyrovsky_her", "Eley-Rideal Heyrovsky proton attack on adsorbed *H evolving H2 gas", {"mech": "er"}, "slate_blue"),
        ("surf_er_epoxidation_ag", "Eley-Rideal gas-phase ethylene attack on electrophilic surface *O on Ag", {"mech": "er"}, "sage_teal"),
        ("surf_er_co2_formate_h", "Eley-Rideal CO2 insertion into surface metal-hydride *H forming formate", {"mech": "er"}, "muted_ochre"),
        ("surf_mvk_ceo2_co_ox", "Mars-van Krevelen CeO2 lattice-oxygen CO oxidation and vacancy refill", {"mech": "mvk_vacancy"}, "terracotta"),
        ("surf_mvk_v2o5_selective", "Mars-van Krevelen V2O5 selective alkane partial oxidation via lattice O", {"mech": "mvk_vacancy"}, "dusty_plum"),
        ("surf_mvk_oer_lom_oxide", "Lattice-oxygen-mediated (LOM) OER generating surface oxygen vacancy", {"mech": "mvk_vacancy"}, "slate_blue"),
        ("surf_mvk_ch4_oxid_coup", "Mars-van Krevelen oxidative coupling of methane over doped metal oxide", {"mech": "mvk_vacancy"}, "terracotta"),
        ("surf_lh_fischer_tropsch", "Langmuir-Hinshelwood *CH2 surface polymerization in Fischer-Tropsch", {"mech": "lh"}, "lab_graphite"),
        ("surf_lh_nh3_synthesis", "Langmuir-Hinshelwood surface recombination of *N and *H intermediates", {"mech": "lh"}, "sage_teal"),
        ("surf_lh_nox_reduction", "Langmuir-Hinshelwood *NO + *CO dissociation and N2 recombination on Rh", {"mech": "lh"}, "dusty_plum"),
        ("surf_er_h_abstraction", "Eley-Rideal gas-phase radical abstraction from chemisorbed surface layer", {"mech": "er"}, "terracotta"),
        ("surf_er_plasma_nh3", "Eley-Rideal plasma-excited N2/H radical collision on metal terrace", {"mech": "er"}, "dusty_plum"),
        ("surf_mvk_nitride_nrr", "Mars-van Krevelen transition-metal nitride nitrogen-vacancy NRR cycle", {"mech": "mvk_vacancy"}, "sage_teal"),
        ("surf_mvk_sulfide_hds", "Mars-van Krevelen MoS2 sulfur-vacancy creation and organosulfur cleavage", {"mech": "mvk_vacancy"}, "lab_graphite"),
        ("surf_lh_methanol_synth", "Langmuir-Hinshelwood *HCOO hydrogenation to methanol on Cu terrace", {"mech": "lh"}, "muted_ochre"),
        ("surf_lh_dry_reforming", "Langmuir-Hinshelwood *CHx + *O coupling suppressing carbon coking", {"mech": "lh"}, "lab_graphite"),
        ("surf_er_o2_singlet_quen", "Eley-Rideal gas-phase oxygen reaction with surface-bound organic radical", {"mech": "er"}, "muted_ochre"),
        ("surf_mvk_perovskite_cl", "Chemical-looping perovskite lattice-oxygen release and air reoxidation", {"mech": "mvk_vacancy"}, "terracotta"),
        ("surf_lh_hydrogen_spill", "Langmuir-Hinshelwood interfacial *H spillover across metal-oxide boundary", {"mech": "lh"}, "sage_teal"),
    ],
    "core_shell_facet_nanocatalyst": [
        ("nano_pt_ni_core_shell", "Pt-skin core-shell octahedron exposing compressive-strained (111) facets", {"morph": "core_shell_octa"}, "terracotta"),
        ("nano_pt3ni_hollow_frame", "Hollow Pt3Ni rhombic-dodecahedral nanoframe with 3D interior access", {"morph": "hollow_nanoframe"}, "slate_blue"),
        ("nano_cu_100_nanocube", "Facet-engineered Cu(100) nanocube selectively promoting CO2RR C-C coupling", {"morph": "nanocube_100"}, "terracotta"),
        ("nano_yolk_shell_reactor", "Mesoporous silica/carbon yolk-shell nanoreactor enclosing mobile catalyst", {"morph": "yolk_shell"}, "sage_teal"),
        ("nano_pd_pt_core_shell", "Pd@Pt core-shell octahedron minimizing noble-metal loading for ORR", {"morph": "core_shell_octa"}, "slate_blue"),
        ("nano_au_pd_core_shell", "Au@Pd core-shell nanocatalyst tuning ligand effect for H2O2 synthesis", {"morph": "core_shell_octa"}, "muted_ochre"),
        ("nano_ru_pt_core_shell", "Ru@Pt core-shell electrocatalyst resisting CO poisoning in HOR", {"morph": "core_shell_octa"}, "dusty_plum"),
        ("nano_cu_ag_core_shell", "Cu@Ag bimetallic core-shell octahedron suppressing HER in CO2RR", {"morph": "core_shell_octa"}, "terracotta"),
        ("nano_ir_ni_hollow_frame", "Hollow IrNi oxide nanoframe for ultra-high mass-activity acidic OER", {"morph": "hollow_nanoframe"}, "dusty_plum"),
        ("nano_pt_cu_hollow_cage", "Etched hollow PtCu nanocage exposing dual inner and outer active walls", {"morph": "hollow_nanoframe"}, "terracotta"),
        ("nano_pd_ag_hollow_frame", "Open PdAg hollow nanoframe accelerating formic-acid electro-oxidation", {"morph": "hollow_nanoframe"}, "sage_teal"),
        ("nano_au_ag_nanobox", "Galvanic-replacement hollow AuAg plasmonic catalytic nanobox", {"morph": "hollow_nanoframe"}, "muted_ochre"),
        ("nano_pt_100_nanocube", "Single-crystal Pt(100) nanocube optimizing ammonia electro-oxidation", {"morph": "nanocube_100"}, "lab_graphite"),
        ("nano_pd_100_nanocube", "Pd(100) faceted nanocube enhancing selective alkyne hydrogenation", {"morph": "nanocube_100"}, "slate_blue"),
        ("nano_ceo2_100_nanocube", "Ceria CeO2(100) oxygen-vacancy-rich nanocube for water-gas shift", {"morph": "nanocube_100"}, "muted_ochre"),
        ("nano_cu2o_100_octa_cube", "Facet-controlled Cu2O nanocube photocatalyst separating e-/h+ faces", {"morph": "nanocube_100"}, "terracotta"),
        ("nano_au_sio2_yolk_shell", "Sinter-resistant Au@void@SiO2 yolk-shell nanocatalyst for high-T CO ox", {"morph": "yolk_shell"}, "muted_ochre"),
        ("nano_ni_c_yolk_shell", "Ni@void@C yolk-shell nanoreactor for anti-coking methane reforming", {"morph": "yolk_shell"}, "lab_graphite"),
        ("nano_co_mof_yolk_shell", "Co-nanoparticle@MOF yolk-shell tandem size-selective catalyst", {"morph": "yolk_shell"}, "sage_teal"),
        ("nano_pd_zsm5_yolk_shell", "Pd@hollow-zeolite yolk-shell nanoreactor combining metal and shape gating", {"morph": "yolk_shell"}, "dusty_plum"),
        ("nano_fe_pt_intermetallic", "Ordered L10-FePt intermetallic core-shell octahedron for durable PEMFC", {"morph": "core_shell_octa"}, "lab_graphite"),
        ("nano_pt_co_nanoframe", "Acid-leached PtCo open hollow nanoframe maximizing ECSA utilization", {"morph": "hollow_nanoframe"}, "slate_blue"),
        ("nano_rh_100_nanocube", "Rh(100) nanocube catalyst promoting ethanol C-C bond scission", {"morph": "nanocube_100"}, "dusty_plum"),
        ("nano_pt_tio2_yolk_shell", "Pt@void@TiO2 photocatalytic yolk-shell nanoreactor for solar H2", {"morph": "yolk_shell"}, "slate_blue"),
        ("nano_high_entropy_alloy", "High-entropy-alloy faceted octahedral nanocatalyst with multi-site synergy", {"morph": "core_shell_octa"}, "dusty_plum"),
    ],
    "solar_water_splitting_reactor": [
        ("sws_srtio3_panel_sheet", "Inclined Al-doped SrTiO3 flat-panel solar water-splitting sheet reactor", {"style": "panel"}, "muted_ochre"),
        ("sws_zscheme_sheet_panel", "Particulate Z-scheme photocatalyst sheet panel evolving H2 and O2", {"style": "panel"}, "sage_teal"),
        ("sws_slurry_quartz_batch", "Stirred quartz-windowed photocatalytic suspension water-splitting reactor", {"style": "slurry"}, "slate_blue"),
        ("sws_dual_bed_membrane", "Membrane-separated dual-bed solar H2 and O2 evolution photoreactor", {"style": "dual_bed"}, "terracotta"),
        ("sws_tio2_pt_panel", "Pt-cocatalyst TiO2 UV solar hydrogen flat-panel sheet reactor", {"style": "panel"}, "slate_blue"),
        ("sws_g_c3n4_panel_vis", "Visible-light polymeric g-C3N4 sheet solar water-splitting panel", {"style": "panel"}, "muted_ochre"),
        ("sws_bi_vo4_panel_o2", "Mo-doped BiVO4 photoactive panel for solar oxygen evolution", {"style": "panel"}, "terracotta"),
        ("sws_gan_in_nanowire", "InGaN/GaN nanowire flat-panel solar thermal-assisted water splitter", {"style": "panel"}, "dusty_plum"),
        ("sws_cof_sheet_panel", "2D covalent-organic-framework thin-film solar H2 generation panel", {"style": "panel"}, "sage_teal"),
        ("sws_cds_slurry_sacrif", "Visible-light CdS/MoS2 slurry photoreactor for sacrificial H2 evolution", {"style": "slurry"}, "muted_ochre"),
        ("sws_perovskite_hbr_slurry", "Halide-perovskite dynamic-equilibrium slurry HI/HBr splitting reactor", {"style": "slurry"}, "terracotta"),
        ("sws_plastic_photoreform", "Solar photoreforming slurry reactor converting PET waste to green H2", {"style": "slurry"}, "sage_teal"),
        ("sws_biomass_photoreform", "Biomass cellulose photoreforming slurry reactor producing H2 and formate", {"style": "slurry"}, "sage_teal"),
        ("sws_h2o2_slurry_o2", "O2-purged polymeric photocatalyst slurry reactor generating solar H2O2", {"style": "slurry"}, "slate_blue"),
        ("sws_co2_syngas_slurry", "Aqueous suspension photoreactor converting CO2 and H2O into solar syngas", {"style": "slurry"}, "terracotta"),
        ("sws_dual_bed_fe_shuttle", "Dual-bed Z-scheme reactor with Fe3+/Fe2+ redox shuttle separating H2/O2", {"style": "dual_bed"}, "slate_blue"),
        ("sws_dual_bed_i_io3", "Dual-compartment I-/IO3- redox-mediated solar water-splitting reactor", {"style": "dual_bed"}, "dusty_plum"),
        ("sws_dual_bed_floating", "Floating hydrogel-supported dual-bed solar hydrogen evaporator reactor", {"style": "dual_bed"}, "sage_teal"),
        ("sws_dual_bed_seawater", "Membrane-divided dual-bed direct solar seawater-splitting reactor", {"style": "dual_bed"}, "slate_blue"),
        ("sws_dual_bed_co2_o2", "Dual-compartment artificial leaf separating CO2 reduction and O2 evolution", {"style": "dual_bed"}, "terracotta"),
        ("sws_panel_concentrated", "Concentrated-sunlight inclined photocatalyst panel operating at 70 C", {"style": "panel"}, "terracotta"),
        ("sws_panel_vapor_phase", "Humidity-fed vapor-phase photocatalytic panel avoiding bubble pinning", {"style": "panel"}, "slate_blue"),
        ("sws_slurry_n2_ammonia", "N2-purged photocatalytic slurry reactor for solar ammonia synthesis", {"style": "slurry"}, "sage_teal"),
        ("sws_dual_bed_bio_hybrid", "Semiconductor-hydrogenase biohybrid dual-bed solar H2 photoreactor", {"style": "dual_bed"}, "dusty_plum"),
        ("sws_panel_farm_module", "Scalable tilted flat-panel solar hydrogen farm module with gas manifold", {"style": "panel"}, "lab_graphite"),
    ],
    "mechanochemical_ball_mill": [
        ("mech_mixer_mill_solventf", "Vibratory mixer ball-mill stainless capsule for solvent-free synthesis", {"mill": "mixer"}, "lab_graphite"),
        ("mech_planetary_sun_wheel", "Planetary ball-mill sun-wheel jar with cascading zirconia grinding balls", {"mill": "planetary"}, "slate_blue"),
        ("mech_lag_liquid_assisted", "Liquid-assisted grinding (LAG) mixer ball mill with trace catalytic solvent", {"mill": "mixer"}, "sage_teal"),
        ("mech_mof_mechanosynth", "Solvent-free mechanochemical ball-mill synthesis of ZIF-8 and HKUST-1 MOFs", {"mill": "mixer"}, "sage_teal"),
        ("mech_cof_solid_state", "Mechanochemical planetary ball-mill synthesis of crystalline 2D COFs", {"mill": "planetary"}, "dusty_plum"),
        ("mech_pd_cross_coupling", "Solid-state Pd-catalyzed Suzuki cross-coupling in vibratory ball mill", {"mill": "mixer"}, "dusty_plum"),
        ("mech_ammonia_fe_ballmill", "Low-temperature mechanochemical ammonia synthesis over iron balls", {"mill": "planetary"}, "terracotta"),
        ("mech_pet_depolymerization", "Mechanochemical ball-mill depolymerization of solid PET plastic flakes", {"mill": "mixer"}, "sage_teal"),
        ("mech_battery_cathode_syn", "Planetary ball-mill dry synthesis of solid-state argyrodite Li6PS5Cl", {"mill": "planetary"}, "lab_graphite"),
        ("mech_battery_black_mass", "Mechanochemical leaching-free battery cathode recycling in planetary mill", {"mill": "planetary"}, "slate_blue"),
        ("mech_perovskite_dry_mill", "Solvent-free mechanochemical synthesis of halide perovskite powders", {"mill": "mixer"}, "muted_ochre"),
        ("mech_zirconia_metal_free", "Yttria-stabilized zirconia ball-mill jar for metal-free organocatalysis", {"mill": "mixer"}, "sage_teal"),
        ("mech_copper_jar_direct", "Direct copper-vessel mechanocatalysis using jar walls as active catalyst", {"mill": "mixer"}, "terracotta"),
        ("mech_nickel_ball_cat", "Nickel-ball mechanocatalytic cycloaddition without added soluble catalyst", {"mill": "planetary"}, "lab_graphite"),
        ("mech_cryo_mill_polymer", "Cryogenic vibratory ball mill for brittle polymer scission and blending", {"mill": "mixer"}, "slate_blue"),
        ("mech_gas_solid_co2_mill", "Pressurized gas-solid ball mill capturing CO2 into solid carbonate salts", {"mill": "planetary"}, "sage_teal"),
        ("mech_biomass_lignin_mill", "Mechanocatalytic planetary milling depolymerizing lignocellulosic biomass", {"mill": "planetary"}, "muted_ochre"),
        ("mech_piezo_batio3_redox", "Piezocatalytic BaTiO3 ball-mill mechanical-to-redox organic coupling", {"mill": "mixer"}, "dusty_plum"),
        ("mech_in_situ_raman_jar", "Translucent PMMA mixer-mill capsule for operando Raman monitoring", {"mill": "mixer"}, "slate_blue"),
        ("mech_peptide_amide_bond", "Solvent-free mechanochemical amide and peptide coupling in vibratory mill", {"mill": "mixer"}, "dusty_plum"),
        ("mech_high_entropy_oxide", "High-energy planetary ball milling of nanocrystalline high-entropy oxides", {"mill": "planetary"}, "terracotta"),
        ("mech_grignard_air_toler", "Air-tolerant solid-state mechanochemical Grignard generation in ball mill", {"mill": "mixer"}, "sage_teal"),
        ("mech_sac_pyrolysis_prec", "Ball-milled metal-phenanthroline precursor for single-atom catalysts", {"mill": "planetary"}, "dusty_plum"),
        ("mech_pharmaceutical_cocry", "Green mechanochemical pharmaceutical cocrystal grinding in mixer mill", {"mill": "mixer"}, "slate_blue"),
        ("mech_tungsten_carbide_jar", "High-density tungsten-carbide planetary ball mill for refractory carbides", {"mill": "planetary"}, "lab_graphite"),
    ],
    "microwave_sonochemical": [
        ("sono_horn_cavitation_std", "Ultrasonic titanium horn sonochemical reactor with acoustic cavitation bubbles", {"mode": "sonochemical"}, "slate_blue"),
        ("mw_waveguide_press_vial", "Pressurized microwave-assisted synthesis vessel inside EM waveguide cavity", {"mode": "microwave"}, "terracotta"),
        ("sono_hotspot_radical_oh", "Acoustic cavitation hot-spot implosion generating *OH radicals in water", {"mode": "sonochemical"}, "dusty_plum"),
        ("sono_nanocatalyst_exfol", "Ultrasonic horn liquid-phase exfoliation of 2D MoS2/graphene nanosheets", {"mode": "sonochemical"}, "lab_graphite"),
        ("sono_mof_rapid_nucleat", "Sonochemical cavitation rapid room-temperature MOF nanocrystal synthesis", {"mode": "sonochemical"}, "sage_teal"),
        ("sono_pt_nanoparticle_red", "Sonochemical reduction depositing uniform Pt nanoparticles on carbon", {"mode": "sonochemical"}, "slate_blue"),
        ("sono_pfas_mineralization", "High-frequency acoustic cavitation sonolysis mineralizing aqueous PFAS", {"mode": "sonochemical"}, "sage_teal"),
        ("sono_emulsion_polymeriz", "Surfactant-free miniemulsion polymerization driven by ultrasonic horn", {"mode": "sonochemical"}, "dusty_plum"),
        ("sono_electro_sonochem", "Sonoelectrochemical acoustic jet thinning electrode diffusion boundary", {"mode": "sonochemical"}, "slate_blue"),
        ("sono_biomass_delignif", "Ultrasonic cavitation biomass pretreatment disrupting lignocellulose", {"mode": "sonochemical"}, "muted_ochre"),
        ("sono_biodiesel_transest", "Cavitation-intensified green biodiesel transesterification sonoreactor", {"mode": "sonochemical"}, "sage_teal"),
        ("sono_core_shell_alloy", "Sonochemical synthesis of bimetallic core-shell electrocatalyst particles", {"mode": "sonochemical"}, "terracotta"),
        ("mw_dielectric_dipole_rot", "Microwave dielectric heating accelerating polar-solvent cross-coupling", {"mode": "microwave"}, "terracotta"),
        ("mw_sic_susceptor_nonpol", "Silicon-carbide susceptor microwave vessel heating non-polar reactions", {"mode": "microwave"}, "lab_graphite"),
        ("mw_zeolite_hydrothermal", "Rapid microwave hydrothermal crystallization of uniform ZSM-5 zeolite", {"mode": "microwave"}, "sage_teal"),
        ("mw_mof_solvothermal", "Pressurized microwave solvothermal synthesis of high-surface-area MOFs", {"mode": "microwave"}, "slate_blue"),
        ("mw_pet_glycolysis_rapid", "Microwave-assisted catalytic PET glycolysis depolymerization in minutes", {"mode": "microwave"}, "sage_teal"),
        ("mw_solid_phase_peptide", "High-efficiency microwave-assisted peptide coupling in sealed vessel", {"mode": "microwave"}, "dusty_plum"),
        ("mw_plastic_pyrolysis_fe", "Microwave-susceptor iron-catalyst plastic-to-H2 and carbon nanotubes", {"mode": "microwave"}, "terracotta"),
        ("mw_biomass_hmf_dehydr", "Pressurized microwave dehydration of fructose to platform chemical HMF", {"mode": "microwave"}, "muted_ochre"),
        ("mw_battery_cathode_calc", "Rapid microwave solid-state calcination of LiFePO4 cathode material", {"mode": "microwave"}, "lab_graphite"),
        ("mw_graphene_shock_pulse", "Ultra-fast microwave thermal shock synthesizing single-atom catalysts", {"mode": "microwave"}, "dusty_plum"),
        ("mw_carbon_capture_desorb", "Selective microwave regeneration of CO2-loaded amine sorbent bed", {"mode": "microwave"}, "sage_teal"),
        ("mw_c_h_activation_sealed", "High-temperature sealed-vial microwave C-H activation synthesis", {"mode": "microwave"}, "terracotta"),
        ("sono_piezo_catalytic_h2", "Ultrasound-driven piezocatalytic water splitting and dye degradation", {"mode": "sonochemical"}, "muted_ochre"),
    ],
    "supercritical_co2_vessel": [
        ("scco2_autoclave_extract", "High-pressure bolted supercritical CO2 extraction autoclave vessel", {"mode": "autoclave"}, "sage_teal"),
        ("scco2_pt_critical_inset", "Supercritical CO2 reactor with P-T phase diagram critical point inset", {"mode": "phase_inset"}, "slate_blue"),
        ("scco2_botanical_terpene", "Solvent-free supercritical CO2 extraction of botanical essential oils", {"mode": "autoclave"}, "sage_teal"),
        ("scco2_decaffeination", "Industrial supercritical CO2 green decaffeination extraction basket", {"mode": "autoclave"}, "muted_ochre"),
        ("scco2_aerogel_drying", "Zero-surface-tension supercritical CO2 drying of silica/MOF aerogels", {"mode": "phase_inset"}, "slate_blue"),
        ("scco2_mof_activation", "Gentle supercritical CO2 pore activation preventing MOF framework collapse", {"mode": "autoclave"}, "sage_teal"),
        ("scco2_hydrogenation_cat", "Homogeneous catalytic hydrogenation in single-phase supercritical CO2", {"mode": "phase_inset"}, "dusty_plum"),
        ("scco2_polymer_foaming", "Microcellular polymer foaming and impregnation in supercritical CO2", {"mode": "autoclave"}, "lab_graphite"),
        ("scco2_dyeing_waterless", "Waterless textile dyeing autoclave using supercritical CO2 solvent", {"mode": "autoclave"}, "dusty_plum"),
        ("scco2_battery_electrol", "Supercritical CO2 extraction recovering carbonate electrolytes from Li-ion", {"mode": "phase_inset"}, "lab_graphite"),
        ("scco2_lipase_biocatalys", "Supercritical CO2 immobilized-lipase green esterification reactor", {"mode": "autoclave"}, "sage_teal"),
        ("scco2_hydroformylation", "Supercritical CO2 biphasic Rh-catalyzed hydroformylation autoclave", {"mode": "phase_inset"}, "terracotta"),
        ("scco2_nanoparticle_ress", "Rapid expansion of supercritical solutions (RESS) nanoparticle reactor", {"mode": "autoclave"}, "slate_blue"),
        ("scco2_cosolvent_ethanol", "Ethanol-modified supercritical CO2 polar natural-product extraction", {"mode": "autoclave"}, "muted_ochre"),
        ("scco2_plastic_additive", "Supercritical CO2 solvent-extraction stripping additives from waste plastic", {"mode": "phase_inset"}, "sage_teal"),
        ("scco2_wafer_cleaning", "Microelectronics nanostructure drying and cleaning in supercritical CO2", {"mode": "autoclave"}, "lab_graphite"),
        ("scco2_cyclic_carbonate", "Supercritical CO2 serving as both solvent and reagent for cyclic carbonates", {"mode": "phase_inset"}, "terracotta"),
        ("scco2_lignin_fraction", "Supercritical CO2/water fractionation of biorefinery lignin polymers", {"mode": "autoclave"}, "muted_ochre"),
        ("scco2_perfluoropolymer", "Fluorosurfactant-stabilized dispersion polymerization in scCO2", {"mode": "phase_inset"}, "slate_blue"),
        ("scco2_chromatography_sfc", "Preparative supercritical fluid extraction and chiral separation vessel", {"mode": "autoclave"}, "dusty_plum"),
        ("scco2_catalytic_epox", "Green catalytic alkene epoxidation inside sapphire-window scCO2 cell", {"mode": "phase_inset"}, "sage_teal"),
        ("scco2_microalgae_lipid", "Supercritical CO2 lipid extraction from microalgae biofuel biomass", {"mode": "autoclave"}, "sage_teal"),
        ("scco2_metal_deposition", "Supercritical fluid deposition of conformal Pt nanocatalysts in pores", {"mode": "phase_inset"}, "terracotta"),
        ("scco2_sterilization_med", "Low-temperature supercritical CO2 biomaterial sterilization vessel", {"mode": "autoclave"}, "slate_blue"),
        ("scco2_closed_recompress", "Closed-loop recompressed supercritical CO2 zero-emission extractor", {"mode": "phase_inset"}, "sage_teal"),
    ],
    "direct_air_capture": [
        ("dac_solid_amine_monolith", "Direct air capture (DAC) modular solid-amine honeycomb sorbent contactor", {"mode": "solid_sorbent"}, "sage_teal"),
        ("dac_tvsa_thermal_regen", "Temperature-vacuum swing adsorption (TVSA) DAC contactor with heat regen", {"mode": "swing_regen"}, "terracotta"),
        ("dac_liquid_koh_packing", "Liquid-alkali KOH structured-packing direct air capture contactor tower", {"mode": "liquid_koh"}, "slate_blue"),
        ("dac_mof_diamine_bed", "Diamine-appended Mg2(dobpdc) MOF cooperative CO2 step-adsorption DAC", {"mode": "solid_sorbent"}, "sage_teal"),
        ("dac_moisture_swing_resin", "Humidity-driven moisture-swing anion-exchange resin DAC contactor", {"mode": "solid_sorbent"}, "slate_blue"),
        ("dac_electroswing_esa", "Electro-swing adsorption (ESA) quinone-electrode direct air capture unit", {"mode": "solid_sorbent"}, "dusty_plum"),
        ("dac_ph_swing_bipolar", "Electrochemical pH-swing direct air capture and CO2 desorption module", {"mode": "swing_regen"}, "slate_blue"),
        ("dac_steam_assisted_tvsa", "Low-grade waste-heat steam-assisted TVSA solid-sorbent DAC collector", {"mode": "swing_regen"}, "terracotta"),
        ("dac_zeolite_13x_dry", "Dry-climate low-humidity zeolite-13X direct air capture contactor bank", {"mode": "solid_sorbent"}, "lab_graphite"),
        ("dac_polyamine_silica", "Mesoporous silica-supported polyethylenimine (PEI) DAC sorbent bed", {"mode": "solid_sorbent"}, "sage_teal"),
        ("dac_guanidine_crystal", "Aqueous bis-iminoguanidine carbonate crystallization DAC process", {"mode": "liquid_koh"}, "dusty_plum"),
        ("dac_amino_acid_salt", "Non-volatile potassium-glycinate amino-acid-salt DAC scrubber contactor", {"mode": "liquid_koh"}, "sage_teal"),
        ("dac_joule_heated_fiber", "Direct ohmic Joule-heated carbon-fiber amine monolith DAC module", {"mode": "swing_regen"}, "terracotta"),
        ("dac_solar_thermal_regen", "Solar-thermal heated amine-sorbent DAC collector with vacuum manifold", {"mode": "swing_regen"}, "muted_ochre"),
        ("dac_mineralization_basalt", "DAC contactor feeding purified CO2 directly to basalt mineralization", {"mode": "solid_sorbent"}, "lab_graphite"),
        ("dac_reactive_capture_co", "Integrated reactive DAC-CO2RR unit converting captured CO2 into syngas", {"mode": "swing_regen"}, "terracotta"),
        ("dac_e_fuels_methanol", "Direct air capture collector supplying green CO2 for e-methanol synthesis", {"mode": "solid_sorbent"}, "sage_teal"),
        ("dac_geothermal_powered", "Geothermal-heat-driven solid-sorbent TVSA direct air capture collector", {"mode": "swing_regen"}, "muted_ochre"),
        ("dac_passive_wind_cont", "Passive wind-driven natural-draft structured amine DAC contactor", {"mode": "solid_sorbent"}, "slate_blue"),
        ("dac_alkaline_calciner", "Liquid KOH DAC contactor coupled to calcium-looping regeneration", {"mode": "liquid_koh"}, "lab_graphite"),
        ("dac_ionic_liquid_mem", "Supported ionic-liquid facilitated-transport membrane DAC contactor", {"mode": "solid_sorbent"}, "dusty_plum"),
        ("dac_hollow_fiber_sorb", "Amine-functionalized porous hollow-fiber DAC contactor bundle", {"mode": "solid_sorbent"}, "sage_teal"),
        ("dac_point_source_flue", "Modular post-combustion flue-gas amine contactor with thermal swing", {"mode": "swing_regen"}, "terracotta"),
        ("dac_cryogenic_desubl", "Hybrid membrane-cryogenic low-temperature CO2 air-capture unit", {"mode": "swing_regen"}, "slate_blue"),
        ("dac_indoor_hvac_capture", "Distributed building-HVAC integrated modular amine DAC sorbent filter", {"mode": "solid_sorbent"}, "sage_teal"),
    ],
    "plastic_upcycling_loop": [
        ("upcyc_pet_closed_loop", "Closed-loop PET chemical glycolysis depolymerization and repolymerization", {}, "sage_teal"),
        ("upcyc_hdpe_hydrogenol", "Catalytic HDPE polyolefin hydrogenolysis into clean wax and lubricants", {}, "slate_blue"),
        ("upcyc_pet_enzymatic_loop", "Enzymatic PETase closed-loop depolymerization to TPA/EG and virgin PET", {}, "sage_teal"),
        ("upcyc_polycarbonate_bpa", "Chemical alcoholysis closed-loop upcycling of waste polycarbonate", {}, "dusty_plum"),
        ("upcyc_polystyrene_arom", "Catalytic oxidative depolymerization of polystyrene to benzoic acid", {}, "terracotta"),
        ("upcyc_pp_cross_metath", "Tandem dehydrogenation/metathesis upcycling polypropylene to fuels", {}, "muted_ochre"),
        ("upcyc_nylon6_caprolactam", "Closed-loop catalytic depolymerization of Nylon-6 to pure caprolactam", {}, "slate_blue"),
        ("upcyc_polyurethane_glyc", "Chemical glycolysis recycling of polyurethane foams back to polyols", {}, "dusty_plum"),
        ("upcyc_pe_alkylaromatics", "Pt/Al2O3 tandem hydrogenolysis-aromatization of PE to alkylaromatics", {}, "terracotta"),
        ("upcyc_vitrimer_dynamic", "Dynamic covalent vitrimer polymer reprocessing closed-loop network", {}, "sage_teal"),
        ("upcyc_pdk_acid_cleave", "Polydiketoenamine (PDK) circular plastic acid-triggered monomer recovery", {}, "dusty_plum"),
        ("upcyc_pla_lactide_loop", "Chemical depolymerization of biobased PLA back to optical lactide monomer", {}, "sage_teal"),
        ("upcyc_pef_bio_circular", "Biobased PEF furandicarboxylate closed-loop chemical recycling cycle", {}, "muted_ochre"),
        ("upcyc_pvc_electro_dechl", "Electrochemical PVC dechlorination and chlorinated-arene upcycling", {}, "slate_blue"),
        ("upcyc_photocat_pe_acid", "Photocatalytic aerobic cleavage of polyethylene into dicarboxylic acids", {}, "muted_ochre"),
        ("upcyc_zeolite_olefins", "Zeolite-catalyzed polyolefin cracking back into ethylene/propylene monomers", {}, "terracotta"),
        ("upcyc_hydroformyl_pe", "Tandem ethenolysis and hydroformylation upcycling PE to alcohols", {}, "slate_blue"),
        ("upcyc_mixed_waste_diss", "Solvent-targeted selective dissolution-precipitation of multilayer plastics", {}, "sage_teal"),
        ("upcyc_epoxy_composite", "Catalytic C-N cleavage recovering carbon fibers and monomers from epoxy", {}, "lab_graphite"),
        ("upcyc_tire_rubber_devulc", "Selective S-S devulcanization upcycling waste elastomer rubber loop", {}, "lab_graphite"),
        ("upcyc_polyester_textile", "Closed-loop chemical separation and recycling of cotton-polyester textiles", {}, "dusty_plum"),
        ("upcyc_ring_opening_poly", "Thermodynamically reversible ring-opening circular polymer loop", {}, "sage_teal"),
        ("upcyc_supercrit_hydro", "Supercritical water/methanol solvolysis closed-loop PET recycling", {}, "slate_blue"),
        ("upcyc_co2_polycarbonate", "CO2-derived aliphatic polycarbonate closed-loop monomer-to-polymer cycle", {}, "sage_teal"),
        ("upcyc_biological_funnel", "Chemo-biological funneling converting mixed plastic oxidation products", {}, "muted_ochre"),
    ],
    "lca_circularity_wheel": [
        ("lca_cradle_to_cradle_5", "Five-stage cradle-to-cradle circular chemistry LCA wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_cradle_to_grave_leak", "Cradle-to-grave linear-leakage LCA wheel showing end-of-life waste stream", {"grave_leak": True}, "terracotta"),
        ("lca_battery_circular_6", "Six-stage lithium-ion battery circularity LCA wheel (mine to direct recycle)", {"grave_leak": False}, "lab_graphite"),
        ("lca_green_h2_well_wheel", "Green hydrogen electrolytic well-to-wheel life-cycle circularity wheel", {"grave_leak": False}, "slate_blue"),
        ("lca_co2_ccu_carbon_loop", "Carbon capture and utilization (CCU) closed-carbon-cycle LCA wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_pharma_solvent_loop", "Pharmaceutical manufacturing closed-loop solvent recovery LCA wheel", {"grave_leak": False}, "dusty_plum"),
        ("lca_polymer_packaging", "Circular plastic packaging cradle-to-cradle LCA material-flow wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_catalyst_pgm_recov", "Precious-metal catalyst (Pt/Pd/Ir) closed-loop refining circularity wheel", {"grave_leak": False}, "muted_ochre"),
        ("lca_solar_pv_module_eol", "Photovoltaic module glass/Si/Ag circular recovery LCA wheel", {"grave_leak": False}, "muted_ochre"),
        ("lca_biorefinery_lignin", "Integrated lignocellulosic biorefinery zero-waste circularity LCA wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_fossil_linear_grave", "Fossil-feedstock cradle-to-grave chemical process LCA with emissions exit", {"grave_leak": True}, "lab_graphite"),
        ("lca_scope123_emissions", "Scope 1, 2, and 3 chemical supply-chain carbon-footprint LCA wheel", {"grave_leak": True}, "terracotta"),
        ("lca_ammonia_green_fert", "Green electrolytic ammonia fertilizer closed nitrogen-cycle LCA wheel", {"grave_leak": False}, "slate_blue"),
        ("lca_electrofuel_saf", "Power-to-liquid sustainable aviation fuel (e-SAF) closed-carbon LCA wheel", {"grave_leak": False}, "slate_blue"),
        ("lca_water_reclamation", "Zero-liquid-discharge industrial chemical water circularity LCA wheel", {"grave_leak": False}, "slate_blue"),
        ("lca_rare_earth_magnet", "Rare-earth magnet extraction and closed-loop recycling LCA wheel", {"grave_leak": False}, "dusty_plum"),
        ("lca_concrete_co2_cure", "CO2-mineralized low-carbon cement circular construction LCA wheel", {"grave_leak": False}, "lab_graphite"),
        ("lca_chemical_leasing", "Performance-based chemical-leasing circular business model LCA wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_bio_based_monomer", "Renewable biomass-to-biopolymer cradle-to-cradle LCA circularity wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_energy_payback_epbt", "Solar/electrolyzer energy-payback-time (EPBT) life-cycle balance wheel", {"grave_leak": False}, "muted_ochre"),
        ("lca_critical_minerals", "Critical mineral (Li/Co/Ni) circular supply-chain resilience LCA wheel", {"grave_leak": False}, "dusty_plum"),
        ("lca_waste_incineration", "End-of-life landfill/incineration leakage cradle-to-grave LCA diagram", {"grave_leak": True}, "terracotta"),
        ("lca_electrified_cracker", "Renewable-electrified steam cracker decarbonization LCA wheel", {"grave_leak": False}, "slate_blue"),
        ("lca_safe_by_design_ssbd", "Safe-and-sustainable-by-design (SSbD) chemical lifecycle assessment wheel", {"grave_leak": False}, "sage_teal"),
        ("lca_net_zero_carbon_bal", "Net-zero chemical plant carbon-neutrality circularity gauge wheel", {"grave_leak": False}, "sage_teal"),
    ],
    "atom_economy_efactor": [
        ("gmet_atom_economy_92pct", "High atom-economy (92%) catalytic addition balance vs minimal waste", {}, "sage_teal"),
        ("gmet_efactor_low_bulk", "Low E-factor (<1) bulk catalytic chemical process mass balance", {}, "slate_blue"),
        ("gmet_pmi_pharma_opt", "Process Mass Intensity (PMI) green pharmaceutical optimization balance", {}, "dusty_plum"),
        ("gmet_solvent_recovery_90", "90% solvent-recovery fractional mass gauge and waste reduction balance", {}, "sage_teal"),
        ("gmet_diels_alder_100ae", "100% theoretical atom-economy cycloaddition green chemistry balance", {}, "sage_teal"),
        ("gmet_hydroformyl_high_ae", "Atom-economical catalytic hydroformylation mass-efficiency balance", {}, "slate_blue"),
        ("gmet_wittig_high_efact", "Stoichiometric reagent high-waste vs catalytic green-metric balance", {}, "terracotta"),
        ("gmet_catalytic_vs_stoich", "Catalytic hydrogenation replacing stoichiometric hydride mass balance", {}, "sage_teal"),
        ("gmet_carbon_efficiency", "Carbon-efficiency green metric weighing incorporated vs lost carbon", {}, "muted_ochre"),
        ("gmet_reaction_mass_eff", "Reaction Mass Efficiency (RME) product-to-reactants analytical balance", {}, "slate_blue"),
        ("gmet_biocatalysis_aq_ef", "Aqueous biocatalytic low-organic-waste E-factor balance gauge", {}, "sage_teal"),
        ("gmet_electrochem_reagent", "Reagentless electron-driven electrosynthesis atom-economy balance", {}, "slate_blue"),
        ("gmet_photoredox_redox_n", "Redox-neutral photoredox synthesis zero-sacrificial-waste balance", {}, "muted_ochre"),
        ("gmet_mechanochem_no_solv", "Solvent-free mechanochemistry dramatic PMI reduction mass balance", {}, "lab_graphite"),
        ("gmet_one_pot_telescoped", "Telescoped one-pot cascade eliminating intermediate workup waste", {}, "dusty_plum"),
        ("gmet_continuous_flow_pmi", "Continuous-flow process intensification lowering solvent-to-product ratio", {}, "slate_blue"),
        ("gmet_c_h_activation_ae", "Direct C-H activation bypassing pre-functionalized halide waste", {}, "dusty_plum"),
        ("gmet_aerobic_o2_oxidant", "Molecular O2 oxidant generating benign H2O byproduct atom economy", {}, "sage_teal"),
        ("gmet_h2o2_green_oxidant", "Hydrogen-peroxide catalytic oxidation high-atom-economy balance", {}, "slate_blue"),
        ("gmet_co2_incorporation", "CO2-incorporation carboxylation 100% atom-efficient carbon balance", {}, "sage_teal"),
        ("gmet_renew_carbon_index", "Renewable Carbon Index (RCI) bio-feedstock vs fossil-waste balance", {}, "muted_ochre"),
        ("gmet_catalyst_ton_tof", "High turnover-number (TON) trace-catalyst mass-intensity balance", {}, "terracotta"),
        ("gmet_water_intensity_wmi", "Water Mass Intensity (WMI) aqueous recycling efficiency balance", {}, "slate_blue"),
        ("gmet_energy_intensity_ei", "Green chemistry thermal-vs-ambient catalytic energy efficiency balance", {}, "terracotta"),
        ("gmet_twelve_principles", "Twelve Principles of Green Chemistry quantitative mass-efficiency balance", {}, "sage_teal"),
    ],
    "green_solvent_separation": [
        ("gsep_osn_catalyst_retent", "Organic solvent nanofiltration (OSN) retaining homogeneous Pd catalyst", {"mode": "nanofiltration"}, "sage_teal"),
        ("gsep_biphasic_ionic_liq", "Biphasic ionic-liquid decanter recycling immobilized transition-metal catalyst", {"mode": "biphasic"}, "dusty_plum"),
        ("gsep_aqueous_tppts_rh", "Aqueous/organic Ruhrchemie-Rhone-Poulenc biphasic Rh-TPPTS catalyst loop", {"mode": "biphasic"}, "slate_blue"),
        ("gsep_pervaporation_dehyd", "Hydrophilic pervaporation membrane dehydrating bio-ethanol azeotrope", {"mode": "pervaporation"}, "sage_teal"),
        ("gsep_osn_solvent_swap", "Continuous membrane solvent-exchange eliminating energy-intensive distillation", {"mode": "nanofiltration"}, "slate_blue"),
        ("gsep_osn_dendrimer_cat", "Dendrimer-enlarged chiral catalyst retained by cross-flow OSN membrane", {"mode": "nanofiltration"}, "dusty_plum"),
        ("gsep_osn_pegt_recovery", "Polymer-supported organocatalyst continuous OSN membrane recovery loop", {"mode": "nanofiltration"}, "muted_ochre"),
        ("gsep_biphasic_fluorous", "Thermomorphic fluorous biphasic separation recycling perfluorinated catalyst", {"mode": "biphasic"}, "slate_blue"),
        ("gsep_biphasic_deep_eut", "Deep eutectic solvent (DES) biphasic biocatalyst retention decanter", {"mode": "biphasic"}, "sage_teal"),
        ("gsep_biphasic_scco2_il", "Supercritical CO2 / ionic-liquid biphasic continuous catalyst extraction", {"mode": "biphasic"}, "terracotta"),
        ("gsep_biphasic_peg_water", "PEG-400 / bio-solvent biphasic homogeneous catalyst recovery vessel", {"mode": "biphasic"}, "muted_ochre"),
        ("gsep_osn_bio_2methf", "Bio-derived 2-MeTHF green solvent recovery via cross-flow nanofiltration", {"mode": "nanofiltration"}, "sage_teal"),
        ("gsep_osn_cyrene_recycle", "Cellulose-derived Cyrene dipolar-aprotic solvent membrane recycling loop", {"mode": "nanofiltration"}, "dusty_plum"),
        ("gsep_osn_api_purify", "Pharmaceutical API impurity purging and solvent recycling OSN cascade", {"mode": "nanofiltration"}, "slate_blue"),
        ("gsep_pervap_ester_water", "Membrane-assisted esterification removing H2O via pervaporation to drive yield", {"mode": "pervaporation"}, "sage_teal"),
        ("gsep_pervap_butanol_bio", "Organophilic pervaporation recovering bio-butanol from fermentation broth", {"mode": "pervaporation"}, "muted_ochre"),
        ("gsep_biphasic_micellar", "Aqueous designer-surfactant micellar catalysis biphasic product decant", {"mode": "biphasic"}, "sage_teal"),
        ("gsep_biphasic_switchable", "CO2-switchable hydrophilicity solvent biphasic separation and recycling", {"mode": "biphasic"}, "slate_blue"),
        ("gsep_osn_mof_mixed_mat", "MOF mixed-matrix nanofiltration membrane separating chiral catalyst", {"mode": "nanofiltration"}, "terracotta"),
        ("gsep_osn_cof_ultrathin", "Ultrathin 2D COF nanofiltration membrane for ultrafast green solvent reuse", {"mode": "nanofiltration"}, "dusty_plum"),
        ("gsep_biphasic_enzyme_atps", "Aqueous two-phase system (ATPS) retaining enzyme while extracting product", {"mode": "biphasic"}, "sage_teal"),
        ("gsep_osn_oligomer_purify", "Size-selective OSN membrane separating monomers from oligomers in upcycling", {"mode": "nanofiltration"}, "lab_graphite"),
        ("gsep_pervap_dmc_methanol", "Pervaporation membrane breaking dimethyl-carbonate/methanol azeotrope", {"mode": "pervaporation"}, "terracotta"),
        ("gsep_biphasic_thermomorph", "Single-phase-hot / biphasic-cold thermomorphic catalyst recovery loop", {"mode": "biphasic"}, "terracotta"),
        ("gsep_osn_zero_waste_loop", "Closed-loop membrane nanofiltration recovering both catalyst and green solvent", {"mode": "nanofiltration"}, "sage_teal"),
    ],
})


# ===========================================================================
# ---------------------------------------------------------------------------
# Exact Painted Bounding-Box, Trademark Firewall & Colorless Geometry Engine
# ---------------------------------------------------------------------------

ELECTROCHEM_TRADEMARK_RE = re.compile(
    r"(?:\bkapton\b|\bnafion\b|\bteflon\b|\bcelgard\b|\btoray\b|\bsigracet\b|\bvulcan[\s_-]*xc\b|"
    r"\bmonsanto\b|\bduphos\b|\bjosiphos\b|\bsegphos\b|\baquivion\b|\bfumasep\b|\bsustainion\b|"
    r"\bpiperion\b|\bzirfon\b|\bamberlite\b|\bamberlyst\b|\bdowex\b|\bdegussa\b|\bevonik\b|"
    r"\bkessil\b|\bvapourtec\b|\bthalesnano\b|\bswagelok\b|\bmetrohm\b|\bautolab\b|\bgamry\b|"
    r"\bivium\b|\bzahner\b|\bsolartron\b|\bakta\b|\bcytiva\b|\bsartorius\b|\beppendorf\b|"
    r"\bmillipore\b|\bbiostat\b|\bambr\b|\bginkgo\b|\bzymergen\b|\bbiorender\b|\btecan\b|\bhamilton\b)",
    re.IGNORECASE,
)

PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
ATTR_COLOR_RE = re.compile(r'\b(fill|stroke)="(?!none")([^"]+)"')
PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}


def _local(tag: str) -> str:
    return tag.split("}", 1)[1].lower() if "}" in tag else tag.lower()


def _f(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    return float(val)


def _update_box(box: List[float], x: float, y: float, pad: float = 0.0) -> None:
    if x - pad < box[0]:
        box[0] = x - pad
    if y - pad < box[1]:
        box[1] = y - pad
    if x + pad > box[2]:
        box[2] = x + pad
    if y + pad > box[3]:
        box[3] = y + pad


def _path_bbox(d: str, pad: float, box: List[float]) -> None:
    tokens = PATH_TOKEN_RE.findall(d)
    i = 0
    n = len(tokens)
    cmd = ""
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    while i < n:
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
            continue
        if cmd in ("M", "L", "T"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            cx, cy = x, y
            if cmd == "M":
                sx, sy = cx, cy
                cmd = "L"
            _update_box(box, cx, cy, pad)
        elif cmd in ("m", "l", "t"):
            dx, dy = float(tokens[i]), float(tokens[i + 1])
            i += 2
            cx, cy = cx + dx, cy + dy
            if cmd == "m":
                sx, sy = cx, cy
                cmd = "l"
            _update_box(box, cx, cy, pad)
        elif cmd == "H":
            cx = float(tokens[i])
            i += 1
            _update_box(box, cx, cy, pad)
        elif cmd == "h":
            cx += float(tokens[i])
            i += 1
            _update_box(box, cx, cy, pad)
        elif cmd == "V":
            cy = float(tokens[i])
            i += 1
            _update_box(box, cx, cy, pad)
        elif cmd == "v":
            cy += float(tokens[i])
            i += 1
            _update_box(box, cx, cy, pad)
        elif cmd in ("Q", "S"):
            x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            i += 4
            _update_box(box, x1, y1, pad)
            _update_box(box, x2, y2, pad)
            cx, cy = x2, y2
        elif cmd in ("q", "s"):
            x1, y1 = cx + float(tokens[i]), cy + float(tokens[i + 1])
            x2, y2 = cx + float(tokens[i + 2]), cy + float(tokens[i + 3])
            i += 4
            _update_box(box, x1, y1, pad)
            _update_box(box, x2, y2, pad)
            cx, cy = x2, y2
        elif cmd == "C":
            x1, y1 = float(tokens[i]), float(tokens[i + 1])
            x2, y2 = float(tokens[i + 2]), float(tokens[i + 3])
            x3, y3 = float(tokens[i + 4]), float(tokens[i + 5])
            i += 6
            _update_box(box, x1, y1, pad)
            _update_box(box, x2, y2, pad)
            _update_box(box, x3, y3, pad)
            cx, cy = x3, y3
        elif cmd == "c":
            x1, y1 = cx + float(tokens[i]), cy + float(tokens[i + 1])
            x2, y2 = cx + float(tokens[i + 2]), cy + float(tokens[i + 3])
            x3, y3 = cx + float(tokens[i + 4]), cy + float(tokens[i + 5])
            i += 6
            _update_box(box, x1, y1, pad)
            _update_box(box, x2, y2, pad)
            _update_box(box, x3, y3, pad)
            cx, cy = x3, y3
        elif cmd in ("A", "a"):
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            # xrot, large, sweep = tokens[i+2..i+4]
            ex, ey = float(tokens[i + 5]), float(tokens[i + 6])
            i += 7
            if cmd == "a":
                nx, ny = cx + ex, cy + ey
            else:
                nx, ny = ex, ey
            mx, my = 0.5 * (cx + nx), 0.5 * (cy + ny)
            _update_box(box, cx, cy, pad)
            _update_box(box, nx, ny, pad)
            # Conservative circle/arc extrema envelope for our semicircular/circular arc subpaths
            _update_box(box, mx, my - ry, pad)
            _update_box(box, mx, my + ry, pad)
            cx, cy = nx, ny
        else:
            i += 1


def inspect_svg_geometry(svg_text: str) -> Tuple[int, Tuple[float, float, float, float]]:
    """Return `(primitive_count, (xmin, ymin, xmax, ymax))` including stroke half-width."""
    root = ET.fromstring(svg_text)
    box = [1e9, 1e9, -1e9, -1e9]
    prim_count = 0
    for elem in root.iter():
        tag = _local(elem.tag)
        if tag not in PRIMITIVE_TAGS:
            continue
        prim_count += 1
        stroke = (elem.attrib.get("stroke") or "none").strip().lower()
        sw = _f(elem.attrib.get("stroke-width"), 0.0) if stroke != "none" else 0.0
        pad = 0.5 * sw

        if tag == "rect":
            x, y = _f(elem.attrib.get("x")), _f(elem.attrib.get("y"))
            w, h = _f(elem.attrib.get("width")), _f(elem.attrib.get("height"))
            _update_box(box, x, y, pad)
            _update_box(box, x + w, y + h, pad)
        elif tag == "circle":
            cx, cy, r = _f(elem.attrib.get("cx")), _f(elem.attrib.get("cy")), _f(elem.attrib.get("r"))
            _update_box(box, cx - r, cy - r, pad)
            _update_box(box, cx + r, cy + r, pad)
        elif tag == "ellipse":
            cx, cy = _f(elem.attrib.get("cx")), _f(elem.attrib.get("cy"))
            rx, ry = _f(elem.attrib.get("rx")), _f(elem.attrib.get("ry"))
            _update_box(box, cx - rx, cy - ry, pad)
            _update_box(box, cx + rx, cy + ry, pad)
        elif tag == "line":
            _update_box(box, _f(elem.attrib.get("x1")), _f(elem.attrib.get("y1")), pad)
            _update_box(box, _f(elem.attrib.get("x2")), _f(elem.attrib.get("y2")), pad)
        elif tag in ("polygon", "polyline"):
            nums = [float(m) for m in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)", elem.attrib.get("points") or "")]
            for k in range(0, len(nums) - 1, 2):
                _update_box(box, nums[k], nums[k + 1], pad)
        elif tag == "path":
            _path_bbox(elem.attrib.get("d") or "", pad, box)

    return prim_count, (round(box[0], 2), round(box[1], 2), round(box[2], 2), round(box[3], 2))


def colorless_svg_signature(svg_text: str) -> str:
    """Strip XML comments and normalize ALL non-'none' fill/stroke colors and hex codes."""
    s = COMMENT_RE.sub("", svg_text).strip()
    s = ATTR_COLOR_RE.sub(r'\1="_C_"', s)
    s = HEX_COLOR_RE.sub("_H_", s)
    return re.sub(r"\s+", " ", s)


def build_records() -> List[Dict[str, Any]]:
    assert len(ARCHETYPE_RENDERERS) == 40, f"Expected 40 archetypes, got {len(ARCHETYPE_RENDERERS)}"
    assert set(CATALOG_SPECS.keys()) == set(ARCHETYPE_RENDERERS.keys()), "Catalog/renderer key mismatch"

    records: List[Dict[str, Any]] = []
    for arch_idx, (arch_name, renderer) in enumerate(ARCHETYPE_RENDERERS.items()):
        specs = CATALOG_SPECS[arch_name]
        assert len(specs) == 25, f"Archetype {arch_name} has {len(specs)} specs != 25"
        default_cat, default_pal, base_tags, base_onto = ARCHETYPE_META[arch_name]

        for v, (slug, title, cfg, pal_override) in enumerate(specs):
            iid = f"{PREFIX}{slug}"
            pal_name = pal_override or default_pal
            p1 = P[pal_name]
            p2 = P[SECONDARY_PAL[pal_name]]
            p3 = P[TERTIARY_PAL[pal_name]]

            els = renderer(p1, p2, p3, v, cfg)
            svg_text = svg_doc(f"{title} ({arch_name})", els)

            # Compose domain tags cleanly without duplicates
            extra_tags = [tok for tok in slug.split("_") if len(tok) >= 3][:3]
            tags = list(dict.fromkeys([*base_tags, arch_name, *extra_tags]))

            records.append(
                {
                    "id": iid,
                    "title": title,
                    "category": default_cat,
                    "collection": DOMAIN_TITLE,
                    "palette": pal_name,
                    "license": "CC0-1.0",
                    "tags": tags,
                    "ontology": list(base_onto),
                    "svg": svg_text,
                }
            )
    return records


def validate_and_write(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_stripped: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    lint_errors: List[str] = []
    bounds_errors: List[str] = []
    prim_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    id_errors: List[str] = []
    dup_errors: List[str] = []

    min_prim, max_prim = 999, 0
    global_xmin, global_ymin = 999.0, 999.0
    global_xmax, global_ymax = -999.0, -999.0
    cat_counts: Counter[str] = Counter()
    pal_counts: Counter[str] = Counter()

    jsonl_lines: List[str] = []
    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[rec["palette"]] += 1

        tm = check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm is not None:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")
        m_tm = ELECTROCHEM_TRADEMARK_RE.search(f"{iid} {rec['title']} {' '.join(rec['tags'])}")
        if m_tm is not None:
            tm_errors.append(f"{iid} ({rec['title']}): domain trademark '{m_tm.group(0)}'")
        if rec.get("license") != "CC0-1.0":
            id_errors.append(f"{iid}: invalid license '{rec.get('license')}'")

        svg_text = rec["svg"]
        l_errs = lint_svg_str(svg_text)
        if l_errs:
            lint_errors.append(f"{iid}: {'; '.join(l_errs)}")

        prim_n, (xmin, ymin, xmax, ymax) = inspect_svg_geometry(svg_text)
        min_prim = min(min_prim, prim_n)
        max_prim = max(max_prim, prim_n)
        global_xmin = min(global_xmin, xmin)
        global_ymin = min(global_ymin, ymin)
        global_xmax = max(global_xmax, xmax)
        global_ymax = max(global_ymax, ymax)

        if not (8 <= prim_n <= 50):
            prim_errors.append(f"{iid}: prim_count={prim_n} outside [8, 50]")
        if xmin < 14.0 or ymin < 14.0 or xmax > 114.0 or ymax > 114.0:
            bounds_errors.append(f"{iid}: bounds=({xmin}, {ymin}, {xmax}, {ymax}) outside [14, 14, 114, 114]")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        h_strip = hashlib.sha256(COMMENT_RE.sub("", svg_text).strip().encode("utf-8")).hexdigest()
        h_colorless = hashlib.sha256(colorless_svg_signature(svg_text).encode("utf-8")).hexdigest()

        if h_full in seen_full:
            dup_errors.append(f"dup full: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_strip in seen_stripped:
            dup_errors.append(f"dup stripped: {iid} == {seen_stripped[h_strip]}")
        else:
            seen_stripped[h_strip] = iid
        if h_colorless in seen_colorless:
            dup_errors.append(f"dup colorless: {iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        jsonl_lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))

    failures: List[str] = []
    for label, err_list in (
        ("ID", id_errors),
        ("Category", cat_errors),
        ("Trademark", tm_errors),
        ("Lint", lint_errors),
        ("Primitive count", prim_errors),
        ("Painted bounds", bounds_errors),
        ("Uniqueness", dup_errors),
    ):
        if err_list:
            failures.append(f"{label} errors ({len(err_list)}): {err_list[:8]}")
    if failures:
        raise AssertionError("Quality gate FAILED:\n" + "\n".join(failures))

    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    raw_bytes = ("\n".join(jsonl_lines) + "\n").encode("utf-8")
    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_bytes,
        check=True,
    )

    # Read-back verification via zstd -dc
    dec_bytes = subprocess.run(
        ["zstd", "-dc", str(OUT_ZST)],
        check=True,
        capture_output=True,
    ).stdout
    assert dec_bytes == raw_bytes, "zstd -dc round-trip byte mismatch!"
    dec_rows = [json.loads(line_s) for line_s in dec_bytes.decode("utf-8").splitlines() if line_s.strip()]
    assert len(dec_rows) == TARGET_COUNT

    return {
        "shard_index": SHARD_INDEX,
        "output_path": str(OUT_ZST),
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "archetypes": len(ARCHETYPE_RENDERERS),
        "icons": len(dec_rows),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_stripped),
        "unique_colorless_geometry_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "primitive_count_range": [min_prim, max_prim],
        "painted_bounds_envelope": [global_xmin, global_ymin, global_xmax, global_ymax],
        "raw_jsonl_mb": round(len(raw_bytes) / (1024.0 * 1024.0), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
        "categories": dict(sorted(cat_counts.items())),
        "palettes": dict(sorted(pal_counts.items())),
    }


def main() -> int:
    records = build_records()
    summary = validate_and_write(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
