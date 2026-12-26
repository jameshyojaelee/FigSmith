#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 13:
3D Chromatin Architecture, Epigenetics & Non-Coding Genome (1,000 icons).

Generates 1,000 net-new CC0-1.0 Editorial Flat-Scientific SVG icons (prefix `fs_ed_ep3_`)
across 40 genuinely distinct, scientifically accurate geometric archetype renderers
and writes:
  corpus/editorial_scientific/expansion_v3/shard_v3_13.jsonl.zst

Strict quality gates asserted before writing:
  - Exact 1,000 icons, prefix `fs_ed_ep3_`, zero ID collisions
  - 0 `lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - Strict 8..50 primitives per icon, painted bounds strictly within [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry SHA-256 hashes
  - 0 trademark leaks, 100% valid visual categories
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

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    TISSUE_HEXES,
    VALID_ID_RE,
    WHITE_LUMEN,
    bdna_helix,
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

PREFIX = "fs_ed_ep3_"
DOMAIN_TITLE = "3D Chromatin Architecture, Epigenetics & Non-Coding Genome"
SHARD_INDEX = 13
TARGET_COUNT = 1000
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_13.jsonl.zst"
PALETTE_NAMES: Tuple[str, ...] = tuple(PALETTES.keys())
HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{3,8}\b")


# ===========================================================================
# Reusable Scientific Vector Helpers (all strictly bounded inside [16, 112])
# ===========================================================================

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return re.sub(r"_+", "_", s)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 4.0,
    dash: str | None = None,
    inhib: bool = False,
) -> List[str]:
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    els = [line(x1, y1, x2, y2, stroke=stroke, sw=sw, role="detail", dash=dash)]
    if inhib:
        els.append(
            line(
                clamp(x2 - nx * head * 0.85),
                clamp(y2 - ny * head * 0.85),
                clamp(x2 + nx * head * 0.85),
                clamp(y2 + ny * head * 0.85),
                stroke=stroke,
                sw=min(1.55, sw + 0.2),
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (clamp(bx + nx * head * 0.56), clamp(by + ny * head * 0.56))
        p2 = (clamp(bx - nx * head * 0.56), clamp(by - ny * head * 0.56))
        els.append(
            path(
                f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
                fill="none",
                stroke=stroke,
                sw=sw,
                role="contour",
            )
        )
    return els


def dashed_ellipse(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.05,
    dash: str = "3.2 2.2",
) -> str:
    cx, cy = clamp(cx, 17.0 + rx, 111.0 - rx), clamp(cy, 17.0 + ry, 111.0 - ry)
    d = (
        f"M {fmt(cx - rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx + rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx - rx)} {fmt(cy)} Z"
    )
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


def ctcf_chevron(
    cx: float,
    cy: float,
    direction: int,
    size: float,
    pal: Dict[str, str],
) -> str:
    """Directional CTCF motif chevron (+1 pointing right, -1 pointing left)."""
    s = size
    d_dir = 1.0 if direction >= 0 else -1.0
    pts = [
        (clamp(cx - d_dir * s * 0.75), clamp(cy - s * 0.75)),
        (clamp(cx + d_dir * s * 0.15), clamp(cy - s * 0.75)),
        (clamp(cx + d_dir * s * 0.95), clamp(cy)),
        (clamp(cx + d_dir * s * 0.15), clamp(cy + s * 0.75)),
        (clamp(cx - d_dir * s * 0.75), clamp(cy + s * 0.75)),
        (clamp(cx - d_dir * s * 0.30), clamp(cy)),
    ]
    return polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="contour")


def ptm_badge(
    cx: float,
    cy: float,
    kind: str,
    pal: Dict[str, str],
    r: float = 3.2,
) -> List[str]:
    """Geometrically distinct PTM mark shapes (ac, me1, me2, me3, ub, ph, cr, la, 5mc, 5hmc, 5fc, 5cac)."""
    cx, cy = clamp(cx, 18.0, 110.0), clamp(cy, 18.0, 110.0)
    if kind == "ac":
        pts = regular_polygon_pts(cx, cy, r * 1.12, 3, rot_deg=-90.0)
        return [polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail")]
    if kind == "me1":
        pts = regular_polygon_pts(cx, cy, r * 1.05, 4, rot_deg=0.0)
        return [polygon(pts, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail")]
    if kind == "me2":
        pts = regular_polygon_pts(cx, cy, r * 1.1, 4, rot_deg=0.0)
        return [
            polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"),
            circle(cx, cy, r * 0.35, fill=WHITE_LUMEN, stroke="none"),
        ]
    if kind == "me3":
        pts = regular_polygon_pts(cx, cy, r * 1.18, 6, rot_deg=0.0)
        return [
            polygon(pts, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"),
            circle(cx, cy, r * 0.42, fill=pal["tint"], stroke="none"),
        ]
    if kind == "ub":
        pts = regular_polygon_pts(cx, cy, r * 1.15, 5, rot_deg=-90.0)
        return [polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail")]
    if kind == "ph":
        pts: List[Tuple[float, float]] = []
        for i in range(8):
            ang = math.radians(i * 45.0)
            rad = r * 1.25 if i % 2 == 0 else r * 0.52
            pts.append((clamp(cx + rad * math.cos(ang)), clamp(cy + rad * math.sin(ang))))
        return [polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail")]
    if kind in ("cr", "la"):
        w = r * 1.9
        h = r * 1.25
        return [
            rect(clamp(cx - w * 0.5), clamp(cy - h * 0.5), w, h, rx=1.4, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail")
        ]
    if kind == "5mc":
        return [circle(cx, cy, r, fill=pal["shade"], stroke=pal["stroke"], sw=1.05, role="detail")]
    if kind == "5hmc":
        return [
            circle(cx, cy, r, fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail"),
            circle(cx, cy, r * 0.42, fill=pal["shade"], stroke="none"),
        ]
    if kind == "5fc":
        return [
            rect(clamp(cx - r * 0.85), clamp(cy - r * 0.85), r * 1.7, r * 1.7, rx=0.8, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail")
        ]
    if kind == "5cac":
        pts = regular_polygon_pts(cx, cy, r * 1.15, 4, rot_deg=0.0)
        return [polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail")]
    # Unmethylated open circle default
    return [circle(cx, cy, r * 0.92, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.05, role="detail")]


def nucleosome_mini(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    core_p: Dict[str, str],
    dna_p: Dict[str, str],
    *,
    show_gyres: int = 2,
    tilted_deg: float = 0.0,
) -> List[str]:
    """Compact nucleosome disk with wrapped front DNA gyre bands (3-4 primitives)."""
    cx = clamp(cx, 17.5 + rx, 110.5 - rx)
    cy = clamp(cy, 17.5 + ry, 110.5 - ry)
    tf = f"rotate({fmt(tilted_deg)} {fmt(cx)} {fmt(cy)})" if abs(tilted_deg) > 0.5 else None
    els = [
        ellipse(cx, cy, rx, ry, fill=core_p["tint"], stroke=core_p["stroke"], sw=1.25, role="contour", transform=tf),
        ellipse(cx, cy, rx * 0.62, ry * 0.58, fill=core_p["base"], stroke="none", transform=tf),
    ]
    if show_gyres >= 1:
        y_off = ry * 0.28 if show_gyres >= 2 else 0.0
        d1 = (
            f"M {fmt(cx - rx * 0.96)} {fmt(cy - y_off - ry * 0.14)} "
            f"Q {fmt(cx)} {fmt(cy - y_off + ry * 0.38)} {fmt(cx + rx * 0.96)} {fmt(cy - y_off - ry * 0.14)}"
        )
        if show_gyres >= 2:
            d2 = (
                f" M {fmt(cx - rx * 0.94)} {fmt(cy + y_off - ry * 0.08)} "
                f"Q {fmt(cx)} {fmt(cy + y_off + ry * 0.42)} {fmt(cx + rx * 0.94)} {fmt(cy + y_off - ry * 0.08)}"
            )
            d1 += d2
        els.append(path(d1, fill="none", stroke=dna_p["stroke"], sw=1.35, role="contour"))
    return els


def cohesin_ring_el(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    p: Dict[str, str],
    sec: Dict[str, str],
    *,
    open_gate: bool = False,
    with_nipbl: bool = False,
) -> List[str]:
    """Tripartite Cohesin ring (SMC1/SMC3 coiled-coil ring + kleisin RAD21 latch)."""
    cx = clamp(cx, 18.0 + rx, 110.0 - rx)
    cy = clamp(cy, 18.0 + ry, 110.0 - ry)
    els: List[str] = []
    if open_gate:
        # Open ring with release gap on top-right
        d = (
            f"M {fmt(cx + rx * 0.45)} {fmt(cy - ry * 0.88)} "
            f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx + rx * 0.92)} {fmt(cy - ry * 0.25)}"
        )
        els.append(path(d, fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        els.append(circle(cx - rx, cy, 2.5, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    else:
        els.append(ellipse(cx, cy, rx, ry, fill=sec["tint"], stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(cx, cy, rx * 0.56, ry * 0.54, fill=WHITE_LUMEN, stroke=sec["shade"], sw=0.95, role="detail"))
        # Kleisin / ATPase heads at bottom + hinge at top
        els.append(circle(cx, cy - ry, 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        els.append(rect(clamp(cx - 3.6), clamp(cy + ry - 2.0), 7.2, 3.8, rx=1.4, fill=sec["shade"], stroke=sec["stroke"], sw=0.9, role="detail"))
    if with_nipbl:
        els.append(ellipse(clamp(cx + rx + 4.5), cy, 4.2, 5.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    return els


def smooth_curve_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    cpts = [(clamp(x), clamp(y)) for x, y in pts]
    if len(cpts) < 2:
        return ""
    if not closed:
        cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
        for i in range(1, len(cpts) - 1):
            mx = 0.5 * (cpts[i][0] + cpts[i + 1][0])
            my = 0.5 * (cpts[i][1] + cpts[i + 1][1])
            cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mx)} {fmt(my)}")
        cmds.append(f"L {fmt(cpts[-1][0])} {fmt(cpts[-1][1])}")
        return " ".join(cmds)
    n = len(cpts)
    mids = [(0.5 * (cpts[i][0] + cpts[(i + 1) % n][0]), 0.5 * (cpts[i][1] + cpts[(i + 1) % n][1])) for i in range(n)]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def closed_blob_d(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    n: int = 12,
    wobble: float = 0.08,
    freq: int = 3,
    phase: float = 0.0,
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase)
        pts.append((clamp(cx + rx * mod * math.cos(th)), clamp(cy + ry * mod * math.sin(th))))
    return smooth_curve_d(pts, closed=True)


def wavy_rna_d(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float = 3.2,
    waves: float = 3.5,
    phase: float = 0.0,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    steps = max(12, int(waves * 8))
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * waves * u + phase)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])


# ===========================================================================
# 40 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 1. Cohesin Ring Loop Extrusion & Convergent CTCF Anchors ---------------
def arch_cohesin_loop_extrusion(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "convergent")
    n_loops = sp.get("loops", 1)
    asym = float(sp.get("asym", 0.0))
    loop_h = float(sp.get("loop_h", 52.0))
    open_gate = bool(sp.get("open_gate", False))
    with_nipbl = bool(sp.get("nipbl", False))
    ctcf_dirs = sp.get("ctcf_dirs", (1, -1))
    show_arrows = bool(sp.get("arrows", True))
    extra_ring = bool(sp.get("double_ring", False))

    base_y = 80.0 if (n_loops == 1 and loop_h < 40.0) else 92.0
    # Baseline chromatin fiber
    els.append(line(18.0, base_y, 110.0, base_y, stroke=p["shade"], sw=1.45, role="contour"))

    if n_loops == 1:
        cx = 64.0 + asym * 8.0
        span = 26.0 + float(sp.get("span_d", 0.0))
        top_y = clamp(base_y - loop_h, 20.0, 62.0)
        # Extruded loop curve
        d_loop = (
            f"M {fmt(cx - 8)} {fmt(base_y)} "
            f"C {fmt(cx - span)} {fmt(base_y - loop_h * 0.25)} "
            f"{fmt(cx - span * 0.9)} {fmt(top_y)} {fmt(cx)} {fmt(top_y)} "
            f"C {fmt(cx + span * 0.9)} {fmt(top_y)} "
            f"{fmt(cx + span)} {fmt(base_y - loop_h * 0.25)} {fmt(cx + 8)} {fmt(base_y)}"
        )
        els.append(path(d_loop, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Inner chromatin sheen line
        d_in = (
            f"M {fmt(cx - 5)} {fmt(base_y - 4)} "
            f"C {fmt(cx - span * 0.72)} {fmt(base_y - loop_h * 0.30)} "
            f"{fmt(cx - span * 0.68)} {fmt(top_y + 6)} {fmt(cx)} {fmt(top_y + 6)} "
            f"C {fmt(cx + span * 0.68)} {fmt(top_y + 6)} "
            f"{fmt(cx + span * 0.72)} {fmt(base_y - loop_h * 0.30)} {fmt(cx + 5)} {fmt(base_y - 4)}"
        )
        els.append(path(d_in, fill="none", stroke=p["base"], sw=1.0, role="detail", dash="3 2.5"))
        # Cohesin ring at base
        els.extend(cohesin_ring_el(cx, base_y - 4.0, 11.5, 8.5, p, sec, open_gate=open_gate, with_nipbl=with_nipbl))
        if extra_ring:
            els.extend(cohesin_ring_el(cx, base_y - 20.0, 9.0, 6.2, sec, p, open_gate=False))
        # CTCF chevrons flanking cohesin
        if ctcf_dirs:
            els.append(ctcf_chevron(clamp(cx - 23.0), base_y, ctcf_dirs[0], 5.6, sec))
            els.append(ctcf_chevron(clamp(cx + 23.0), base_y, ctcf_dirs[1], 5.6, sec))
        if show_arrows:
            els.extend(arrow_seg(cx - 34, base_y - 10, cx - 22, base_y - 18, p["stroke"], sw=1.1, head=3.5))
            els.extend(arrow_seg(cx + 34, base_y - 10, cx + 22, base_y - 18, p["stroke"], sw=1.1, head=3.5))
        if mode == "stalled":
            # Stalling T-bar against CTCF
            els.extend(arrow_seg(cx - 10, base_y + 11, cx - 21, base_y + 11, sec["stroke"], sw=1.15, head=3.5, inhib=True))
            els.extend(arrow_seg(cx + 10, base_y + 11, cx + 21, base_y + 11, sec["stroke"], sw=1.15, head=3.5, inhib=True))
        elif mode == "wapl_unload":
            els.extend(arrow_seg(cx + 9, base_y - 11, cx + 24, base_y - 26, sec["stroke"], sw=1.15, head=3.8, dash="2.5 2"))
        elif mode == "pds5":
            els.append(ellipse(clamp(cx - 15.0), base_y - 12.0, 4.5, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif n_loops == 2:
        # Two adjacent or nested loops (rosette / collision / butterfly)
        for idx, lx in enumerate((44.0, 84.0)):
            h_i = loop_h * (1.0 if idx == 0 else (0.78 + asym * 0.25))
            top_y = clamp(base_y - h_i, 20.0, 66.0)
            d_l = (
                f"M {fmt(lx - 6)} {fmt(base_y)} "
                f"C {fmt(lx - 18)} {fmt(base_y - h_i * 0.35)} {fmt(lx - 16)} {fmt(top_y)} {fmt(lx)} {fmt(top_y)} "
                f"C {fmt(lx + 16)} {fmt(top_y)} {fmt(lx + 18)} {fmt(base_y - h_i * 0.35)} {fmt(lx + 6)} {fmt(base_y)}"
            )
            els.append(path(d_l, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.extend(cohesin_ring_el(lx, base_y - 3.0, 8.2, 6.2, p, sec, open_gate=(open_gate and idx == 1)))
        els.append(ctcf_chevron(22.0, base_y, ctcf_dirs[0], 4.8, sec))
        els.append(ctcf_chevron(64.0, base_y, -1 if mode == "collision" else 1, 4.8, p))
        els.append(ctcf_chevron(106.0, base_y, ctcf_dirs[1], 4.8, sec))
        if show_arrows:
            els.extend(arrow_seg(44, base_y - loop_h - 4 if base_y - loop_h > 24 else 22, 44, base_y - loop_h + 7 if base_y - loop_h > 24 else 33, sec["stroke"], sw=1.1, head=3.2))
    else:
        # 3-loop rosette flower hub around central cohesin/CTCF cluster
        cx, cy = 64.0, 68.0
        for k in range(3):
            ang = math.radians(-90.0 + k * 120.0 + asym * 18.0)
            tx = clamp(cx + 36.0 * math.cos(ang))
            ty = clamp(cy + 34.0 * math.sin(ang))
            nx, ny = -math.sin(ang) * 18.0, math.cos(ang) * 18.0
            d_r = (
                f"M {fmt(cx)} {fmt(cy)} "
                f"C {fmt(clamp(cx + nx))} {fmt(clamp(cy + ny))} {fmt(clamp(tx + nx * 0.7))} {fmt(clamp(ty + ny * 0.7))} {fmt(tx)} {fmt(ty)} "
                f"C {fmt(clamp(tx - nx * 0.7))} {fmt(clamp(ty - ny * 0.7))} {fmt(clamp(cx - nx))} {fmt(clamp(cy - ny))} {fmt(cx)} {fmt(cy)}"
            )
            els.append(path(d_r, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(cohesin_ring_el(cx, cy, 10.5, 9.5, p, sec, open_gate=open_gate))
        els.append(ctcf_chevron(cx - 14.0, cy + 12.0, 1, 4.6, sec))
        els.append(ctcf_chevron(cx + 14.0, cy + 12.0, -1, 4.6, sec))
    return els


# --- 2. CTCF Zinc-Finger Motif Orientation & Chromatin Insulator Barrier ----
def arch_ctcf_insulator_barrier(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "barrier")
    n_zf = int(sp.get("n_zf", 5))
    methylated = bool(sp.get("methylated", False))
    hijack = bool(sp.get("hijack", False))
    dirs = sp.get("dirs", (1, -1))
    shift = float(sp.get("shift", 0.0))

    y_dna = 82.0 + shift
    # Chromatin DNA axis with enhancers on left and promoter on right
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    # Left enhancer box
    els.append(rect(20.0, y_dna - 5.5, 16.0, 11.0, rx=3.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    # Right promoter TSS bent arrow
    els.append(path(f"M 92 {fmt(y_dna)} L 92 {fmt(y_dna - 15)} L 106 {fmt(y_dna - 15)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M 102 {fmt(y_dna - 18.5)} L 106 {fmt(y_dna - 15)} L 102 {fmt(y_dna - 11.5)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    if mode == "barrier":
        # Central vertical insulator shield with stacked CTCF zinc-finger domains
        bx = 64.0
        els.append(rect(bx - 4.5, 24.0, 9.0, y_dna - 26.0, rx=4.2, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for i in range(n_zf):
            zy = 30.0 + i * ((y_dna - 38.0) / max(1, n_zf - 1))
            els.append(circle(bx, zy, 3.3, fill=sec["base"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ctcf_chevron(bx, y_dna, dirs[0], 5.8, sec))
        if hijack:
            # Enhancer bypasses broken insulator to activate promoter
            els.append(path(f"M 28 {fmt(y_dna - 6)} Q 64 18 96 {fmt(y_dna - 16)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour", dash="3.5 2"))
            els.append(path(f"M 91 {fmt(y_dna - 19)} L 96 {fmt(y_dna - 16)} L 92 {fmt(y_dna - 12)}", fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
        else:
            # Blocked enhancer arc hitting insulator wall with T-bar
            els.append(path(f"M 28 {fmt(y_dna - 6)} Q 42 36 55 48", fill="none", stroke=sec["stroke"], sw=1.25, role="detail", dash="3 2"))
            els.extend(arrow_seg(52, 45, 57, 50, sec["stroke"], sw=1.2, head=4.2, inhib=True))
    elif mode == "zf_array":
        # Close-up of 11-zinc-finger CTCF binding major groove of B-DNA
        els = []
        els.extend(bdna_helix(20.0, 84.0, 108.0, 84.0, 6.2, 3.0, p, n_rungs=11))
        # ZF finger loops docking into DNA major grooves
        for i in range(n_zf):
            zx = 28.0 + i * (72.0 / max(1, n_zf - 1))
            zy = 52.0 - (6.0 if i % 2 == 1 else 0.0)
            els.append(rect(zx - 3.8, zy, 7.6, 22.0, rx=3.6, fill=sec["tint"] if i % 2 == 0 else sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(zx, zy + 4.5, 1.9, fill=p["shade"], stroke="none"))  # Zn2+ ion
        # Connecting backbone arc above ZFs
        els.append(path(f"M 28 46 Q 64 {fmt(30.0 + shift)} 100 46", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        if methylated:
            els.extend(ptm_badge(64.0, 74.0, "5mc", p, r=3.5))
            els.extend(arrow_seg(64, 42, 64, 24, sec["stroke"], sw=1.25, head=4.0))
    else:
        # Tandem / convergent / divergent motif pair
        els.append(ctcf_chevron(48.0, y_dna, dirs[0], 6.0, sec))
        els.append(ctcf_chevron(78.0, y_dna, dirs[1], 6.0, sec))
        if methylated:
            els.extend(ptm_badge(48.0, y_dna - 15.0, "5mc", p, r=3.4))
            els.append(line(48.0, y_dna - 6.0, 48.0, y_dna - 11.5, stroke=p["stroke"], sw=1.1, role="detail"))
            els.extend(ptm_badge(78.0, y_dna - 15.0, "5mc", p, r=3.4))
            els.append(line(78.0, y_dna - 6.0, 78.0, y_dna - 11.5, stroke=p["stroke"], sw=1.1, role="detail"))
        # Boundary chromatin state shading (left heterochromatin, right euchromatin)
        els.append(rect(20.0, 32.0, 26.0, 26.0, rx=4.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(82.0, 32.0, 26.0, 26.0, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(line(63.0, 24.0, 63.0, y_dna - 10.0, stroke=sec["stroke"], sw=1.3, role="detail", dash="4 2.5"))
        if hijack:
            els.append(path("M 28 74 Q 64 22 98 66", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
    return els


# --- 3. Hi-C / Micro-C Triangular Contact Matrix with TADs & Corner Dots ----
def arch_hic_contact_matrix(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_tads = int(sp.get("tads", 2))
    corner_dots = sp.get("dots", (0, 1))
    stripe = sp.get("stripe", None)  # None, "left", "right", "both"
    show_diag = bool(sp.get("show_diag", True))
    invert = bool(sp.get("invert", False))
    sub_grid = int(sp.get("grid", 6))
    track_peaks = sp.get("peaks", (0.4, 0.9, 0.5, 0.85, 0.35))

    x0, x1, y_base = 18.0, 110.0, 86.0
    width = x1 - x0
    peak_y = y_base - width * 0.5  # 45 deg triangle apex = 40.0

    # Outer Hi-C contact triangle
    tri_pts = [(x0, y_base), (x1, y_base), (0.5 * (x0 + x1), peak_y)]
    els.append(polygon(tri_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))

    # TAD sub-triangles along diagonal
    tad_splits: List[float] = sp.get("splits") or [i / n_tads for i in range(n_tads + 1)]
    for idx in range(len(tad_splits) - 1):
        fa, fb = tad_splits[idx], tad_splits[idx + 1]
        xa = x0 + fa * width
        xb = x0 + fb * width
        xm = 0.5 * (xa + xb)
        ym = y_base - 0.5 * (xb - xa)
        fill_c = sec["tint"] if (invert and idx % 2 == 1) else p["tint"]
        els.append(polygon([(xa, y_base), (xb, y_base), (xm, ym)], fill=fill_c, stroke=p["shade"], sw=1.15, role="contour"))
        # Inner intensified core sub-triangle
        if (xb - xa) >= 20.0:
            xm_in = xm
            ym_in = y_base - 0.32 * (xb - xa)
            els.append(
                polygon(
                    [(xa + 0.16 * (xb - xa), y_base), (xb - 0.16 * (xb - xa), y_base), (xm_in, ym_in)],
                    fill=p["base"] if idx % 2 == 0 else sec["base"],
                    stroke="none",
                )
            )
        # Corner loop dot at TAD apex
        if idx in corner_dots:
            els.append(circle(xm, ym + 2.5, 3.2, fill=sec["stroke"], stroke=WHITE_LUMEN, sw=0.95, role="detail"))

    # Architectural stripe inside Hi-C triangle
    if stripe in ("left", "both"):
        els.append(line(x0 + 4.0, y_base - 4.0, 0.5 * (x0 + x1) - 1.5, peak_y + 4.5, stroke=sec["shade"], sw=1.65, role="contour"))
    if stripe in ("right", "both"):
        els.append(line(x1 - 4.0, y_base - 4.0, 0.5 * (x0 + x1) + 1.5, peak_y + 4.5, stroke=sec["shade"], sw=1.65, role="contour"))

    # Inter-TAD corner dot (merged/nested loop)
    if sp.get("meta_dot", False):
        els.append(circle(0.5 * (x0 + x1), peak_y + 5.0, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
    if n_tads == 1:
        els.append(ctcf_chevron(x0 + 4.0, y_base + 5.0, 1, 3.4, sec))
        els.append(ctcf_chevron(x1 - 4.0, y_base + 5.0, -1, 3.4, sec))

    # Batched diagonal bin grid lines inside triangle (or distance-decay contours)
    if show_diag:
        g_cmds: List[str] = []
        for k in range(1, sub_grid):
            f = k / sub_grid
            gx = x0 + f * width
            # Up-right diagonal to right edge
            rx = 0.5 * (gx + x1)
            ry = y_base - 0.5 * (x1 - gx)
            g_cmds.append(f"M {fmt(gx)} {fmt(y_base)} L {fmt(rx)} {fmt(ry)}")
            # Up-left diagonal to left edge
            lx = 0.5 * (x0 + gx)
            ly = y_base - 0.5 * (gx - x0)
            g_cmds.append(f"M {fmt(gx)} {fmt(y_base)} L {fmt(lx)} {fmt(ly)}")
        els.append(path(" ".join(g_cmds), fill="none", stroke=p["base"], sw=0.75, role="detail"))
    else:
        # Polymer distance-decay P(s) iso-contact contour tiers parallel to diagonal
        for frac in (0.28, 0.54, 0.76):
            yd = y_base - frac * (y_base - peak_y)
            xl = x0 + frac * 0.5 * width
            xr = x1 - frac * 0.5 * width
            els.append(line(xl, yd, xr, yd, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))

    # 1D Insulation score / CTCF boundary track underneath
    y_trk = 104.0
    els.append(line(x0, y_trk, x1, y_trk, stroke=p["stroke"], sw=1.1, role="detail"))
    # TAD boundary ticks
    b_cmds: List[str] = []
    for f in tad_splits[1:-1]:
        bx = x0 + f * width
        b_cmds.append(f"M {fmt(bx)} {fmt(y_base + 1)} L {fmt(bx)} {fmt(y_trk + 2)}")
    if b_cmds:
        els.append(path(" ".join(b_cmds), fill="none", stroke=sec["stroke"], sw=1.15, role="detail", dash="2 1.8"))

    # Signal profile polyline below matrix
    p_pts: List[Tuple[float, float]] = [(x0, y_trk)]
    n_pk = len(track_peaks)
    for i, amp in enumerate(track_peaks):
        px = x0 + (i + 0.5) * width / n_pk
        py = y_trk - amp * 13.0
        p_pts.append((px, py))
    p_pts.append((x1, y_trk))
    els.append(polyline(p_pts, fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
    return els


# --- 4. Nested Sub-TADs, Architectural Stripes & Chromatin Fountains --------
def arch_subtad_stripe_fountain(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "fountain")  # fountain, stripe, nested, hub
    lean = float(sp.get("lean", 0.0))
    n_arcs = int(sp.get("arcs", 4))
    seed = int(sp.get("seed", 1))

    y_base = 96.0
    els.append(line(18.0, y_base, 110.0, y_base, stroke=p["stroke"], sw=1.5, role="contour"))

    if mode == "fountain":
        # Bidirectional chromatin fountain / jet plume emanating from cohesin loading enhancer
        cx = 64.0 + lean * 10.0
        # Outer plume envelope
        plume_d = (
            f"M {fmt(cx - 5)} {fmt(y_base)} "
            f"Q {fmt(cx - 10)} 62 {fmt(clamp(cx - 28 + lean * 8))} 28 "
            f"Q {fmt(cx)} 22 {fmt(clamp(cx + 28 + lean * 8))} 28 "
            f"Q {fmt(cx + 10)} 62 {fmt(cx + 5)} {fmt(y_base)} Z"
        )
        els.append(path(plume_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Inner nested fountain contact contours
        for k in range(1, n_arcs + 1):
            frac = k / (n_arcs + 1)
            w_k = 6.0 + frac * 22.0
            y_k = y_base - frac * 62.0
            d_k = (
                f"M {fmt(clamp(cx - w_k))} {fmt(y_k)} "
                f"Q {fmt(cx)} {fmt(clamp(y_k - 7.0))} {fmt(clamp(cx + w_k))} {fmt(y_k)}"
            )
            els.append(path(d_k, fill="none", stroke=sec["shade"] if k % 2 == 0 else p["shade"], sw=1.15, role="detail"))
        # Cohesin loading center at fountain base
        els.extend(cohesin_ring_el(cx, y_base - 4.0, 7.8, 5.8, p, sec))
        els.extend(arrow_seg(cx, y_base - 14, cx, 34, sec["stroke"], sw=1.2, head=4.0))
    elif mode == "stripe":
        # 1D architectural extrusion stripe: one anchored end sweeping across multiple targets
        anchor_x = 26.0 if lean <= 0 else 102.0
        els.append(ctcf_chevron(anchor_x, y_base, 1 if lean <= 0 else -1, 5.8, sec))
        for k in range(n_arcs):
            tx = (46.0 + k * (58.0 / max(1, n_arcs - 1))) if lean <= 0 else (82.0 - k * (58.0 / max(1, n_arcs - 1)))
            h_k = 24.0 + k * (44.0 / max(1, n_arcs - 1))
            mx = 0.5 * (anchor_x + tx)
            d_a = f"M {fmt(anchor_x)} {fmt(y_base - 3)} Q {fmt(mx)} {fmt(clamp(y_base - h_k))} {fmt(tx)} {fmt(y_base - 3)}"
            els.append(path(d_a, fill="none", stroke=p["stroke"] if k == n_arcs - 1 else p["shade"], sw=1.35 if k == n_arcs - 1 else 1.1, role="contour" if k == n_arcs - 1 else "detail"))
            els.append(circle(tx, y_base, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # Highlighted stripe band above anchor
        els.append(rect(anchor_x - 3.5, 28.0, 7.0, 26.0, rx=3.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    elif mode == "nested":
        # Nested sub-TAD hierarchy: outer macro-TAD containing 2-3 nested sub-TAD pyramids
        els.append(polygon([(20, y_base), (108, y_base), (64, 30)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        sub_count = max(2, min(4, n_arcs))
        span = 88.0 / sub_count
        for i in range(sub_count):
            xa = 20.0 + i * span
            xb = xa + span
            xm = 0.5 * (xa + xb)
            ym = y_base - span * 0.58 - (4.0 if (i + seed) % 2 == 0 else 0.0)
            els.append(polygon([(xa, y_base), (xb, y_base), (xm, ym)], fill=sec["tint"] if i % 2 == 0 else p["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.append(circle(xm, ym + 2.5, 2.6, fill=p["stroke"], stroke="none"))
        els.append(circle(64.0, 34.0, 3.6, fill=sec["stroke"], stroke=WHITE_LUMEN, sw=0.95, role="detail"))
        els.append(ctcf_chevron(22.0, y_base, 1, 4.4, sec))
        els.append(ctcf_chevron(106.0, y_base, -1, 4.4, sec))
    else:
        # Multi-way chromatin loop hub (3-5 distal loci converging at a central anchor hub)
        hub_x, hub_y = 64.0 + lean * 6.0, 44.0
        els.append(circle(hub_x, hub_y, 9.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(hub_x, hub_y, 4.5, fill=sec["base"], stroke="none"))
        for i in range(n_arcs):
            lx = 22.0 + i * (84.0 / max(1, n_arcs - 1))
            ctrl_x = 0.5 * (lx + hub_x) + (6.0 if lx < hub_x else -6.0)
            els.append(path(f"M {fmt(lx)} {fmt(y_base)} Q {fmt(ctrl_x)} 68 {fmt(hub_x)} {fmt(hub_y + 8)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(lx - 3.5, y_base - 3.5, 7.0, 7.0, rx=1.8, fill=p["base"] if i % 2 == 0 else sec["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# --- 5. A/B Euchromatin-Heterochromatin Compartments & Eigenvector ----------
def arch_ab_nuclear_compartments(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "nucleus")  # nucleus, checkerboard, switch, inverted
    n_islands = int(sp.get("islands", 4))
    seed = int(sp.get("seed", 1))
    show_ev = bool(sp.get("eigenvector", True))

    if mode in ("nucleus", "inverted", "switch"):
        cy = 56.0 if show_ev else 64.0
        r_nuc = 36.0 if show_ev else 42.0
        # Nuclear envelope outer & inner rings
        bg_fill = p["shade"] if mode == "nucleus" else sec["tint"]
        els.append(circle(64.0, cy, r_nuc, fill=bg_fill, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64.0, cy, r_nuc - 5.5, fill=p["tint"] if mode != "inverted" else sec["base"], stroke=p["shade"], sw=1.05, role="detail"))

        if mode == "inverted":
            # Rod photoreceptor inverted nucleus: dense B heterochromatin core, peripheral A euchromatin
            els.append(path(closed_blob_d(64.0, cy, r_nuc * 0.48, r_nuc * 0.44, n=10, wobble=0.10, phase=seed * 0.7), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            for i in range(n_islands):
                ang = 2.0 * math.pi * i / n_islands + seed * 0.4
                ix = 64.0 + (r_nuc - 10.5) * math.cos(ang)
                iy = cy + (r_nuc - 10.5) * math.sin(ang)
                els.append(circle(ix, iy, 4.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
        else:
            # Conventional nucleus: peripheral B-compartment rim + interior active A-compartment islands
            for i in range(n_islands):
                ang = 2.0 * math.pi * i / n_islands + seed * 0.55
                rad = r_nuc * 0.42
                ix = 64.0 + rad * math.cos(ang)
                iy = cy + rad * math.sin(ang)
                rx = 8.5 + (i % 2) * 2.2
                ry = 6.8 + ((i + 1) % 2) * 2.0
                els.append(path(closed_blob_d(ix, iy, rx, ry, n=8, wobble=0.11, phase=i + seed), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
            # Central nucleolus with perinucleolar B-heterochromatin ring
            els.append(circle(64.0, cy, 7.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
            if mode == "switch":
                # B-to-A or A-to-B compartment switching arrow
                els.extend(arrow_seg(34.0, cy + 16.0, 56.0, cy - 8.0, sec["stroke"], sw=1.35, head=4.2))
        if show_ev:
            # PC1 eigenvector track along bottom (+A up, -B down)
            y0 = 103.0
            els.append(line(20.0, y0, 108.0, y0, stroke=p["stroke"], sw=1.0, role="detail"))
            bars = sp.get("ev_bars", (1, 1, -1, -1, 1, -1, 1))
            bw = 84.0 / len(bars)
            for i, v in enumerate(bars):
                bx = 22.0 + i * bw
                h = 6.8 if abs(v) >= 1 else 4.2
                if v > 0:
                    els.append(rect(bx, y0 - h, bw - 2.0, h, rx=1.0, fill=sec["base"], stroke=sec["stroke"], sw=0.85, role="detail"))
                else:
                    els.append(rect(bx, y0, bw - 2.0, h, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))
        else:
            # Nuclear pore complexes embedded along cross-section envelope
            for ang_deg in (30.0, 150.0, 270.0):
                ang = math.radians(ang_deg + seed * 15.0)
                px = 64.0 + (r_nuc - 2.5) * math.cos(ang)
                py = cy + (r_nuc - 2.5) * math.sin(ang)
                els.append(circle(px, py, 2.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Hi-C A/B plaid checkerboard correlation matrix (4x4 or 5x5)
        n = max(4, min(5, n_islands))
        x0, y0, size = 24.0, 22.0, 72.0
        cell = size / n
        pattern = sp.get("plaid", [1 if (i + seed) % 2 == 0 else -1 for i in range(n)])
        for r in range(n):
            for c in range(n):
                same = (pattern[r] == pattern[c])
                fill_c = sec["base"] if (same and pattern[r] > 0) else (p["shade"] if same else p["tint"])
                els.append(rect(x0 + c * cell, y0 + r * cell, cell - 0.8, cell - 0.8, fill=fill_c, stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(rect(x0, y0, size, size, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # PC1 eigenvector bar below
        ye = 104.0
        els.append(line(x0, ye, x0 + size, ye, stroke=p["stroke"], sw=1.0, role="detail"))
        for c, v in enumerate(pattern):
            bx = x0 + c * cell + 1.5
            if v > 0:
                els.append(rect(bx, ye - 6.5, cell - 3.5, 6.5, fill=sec["base"], stroke=sec["stroke"], sw=0.85, role="detail"))
            else:
                els.append(rect(bx, ye, cell - 3.5, 6.5, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


# --- 6. Lamina-Associated Domains (LADs) & Nuclear Lamina Tethering --------
def arch_lad_nuclear_lamina(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_tethers = int(sp.get("tethers", 3))
    n_pores = int(sp.get("pores", 2))
    detach = bool(sp.get("detach", False))
    curve_h = float(sp.get("curve_h", 14.0))
    seed = int(sp.get("seed", 1))

    # Curved double-membrane nuclear envelope at top
    y_outer = 24.0
    y_inner = 33.0
    els.append(path(f"M 18 {fmt(y_outer + 8)} Q 64 {fmt(y_outer - 6 + curve_h * 0.25)} 110 {fmt(y_outer + 8)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(f"M 18 {fmt(y_inner + 8)} Q 64 {fmt(y_inner - 6 + curve_h * 0.25)} 110 {fmt(y_inner + 8)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    # Nuclear lamina filamentous mesh (Lamin A/C/B1) just beneath inner membrane
    els.append(path(f"M 20 {fmt(y_inner + 13)} Q 64 {fmt(y_inner + curve_h * 0.25)} 108 {fmt(y_inner + 13)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour", dash="5 2.5"))

    # Nuclear pore complexes (NPCs) with open active euchromatin zone underneath
    pore_xs = [36.0, 92.0] if n_pores == 2 else ([64.0] if n_pores == 1 else [30.0, 64.0, 98.0])
    for px in pore_xs:
        py = y_outer + 7.5 + (0.0 if abs(px - 64.0) < 10 else 3.5)
        els.append(rect(px - 5.5, py - 3.5, 11.0, 11.0, rx=2.5, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(line(px, py - 2.0, px, py + 6.5, stroke=sec["base"], sw=1.0, role="detail", dash="1.8 1.5"))

    # LAD chromatin domains tethered to lamina + iLAD active loops extending down
    tether_xs = [24.0 + i * (80.0 / max(1, n_tethers - 1)) for i in range(n_tethers)]
    # Ensure LAD tethers avoid exact overlap with single pore
    if n_pores == 1 and n_tethers == 2:
        tether_xs = [32.0, 96.0]
    chrom_pts: List[Tuple[float, float]] = []
    for idx, tx in enumerate(tether_xs):
        ty_lam = 46.0 + (4.0 if abs(tx - 64.0) > 25 else 0.0)
        ty_lad = ty_lam + (18.0 if detach else 4.0)
        # Tether protein (LBR / Emerin / LAP2beta)
        if not detach:
            els.append(rect(tx - 2.6, ty_lam - 5.5, 5.2, 8.5, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        else:
            els.extend(arrow_seg(tx, ty_lam + 2, tx, ty_lad - 3, sec["stroke"], sw=1.1, head=3.2, dash="2 1.8"))
        # Condensed LAD chromatin blob with H3K9me2/3 mark
        els.append(ellipse(tx, ty_lad + 4.0, 8.5, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(ptm_badge(tx, ty_lad + 4.0, "me2" if (idx + seed) % 2 == 0 else "me3", sec, r=2.6))
        chrom_pts.append((tx, ty_lad + 8.0))
        if idx < len(tether_xs) - 1:
            mx = 0.5 * (tx + tether_xs[idx + 1])
            my = 96.0 - (idx % 2) * 8.0
            chrom_pts.append((mx, my))
            # Open active iLAD loop badge
            els.append(circle(mx, my - 4.0, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))

    # Continuous chromatin fiber alternating LADs and interior iLAD loops
    els.append(path(smooth_curve_d(chrom_pts, closed=False), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    return els


# --- 7. Nucleosome Octamer Core (1.65 Turns DNA + Histone Tails + PTMs) -----
def arch_nucleosome_octamer_ptm(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ptms: Sequence[str] = sp.get("ptms", ("ac", "me3"))
    view = sp.get("view", "side")  # side, top_disc, asymmetric
    n_tails = int(sp.get("tails", len(ptms)))
    unwrap = float(sp.get("unwrap", 0.0))
    tilt = float(sp.get("tilt", 0.0))

    cx, cy = 64.0, 64.0
    if view == "top_disc":
        # Axial top-down view showing 1.65 turns of superhelical DNA around 8-subunit histone wheel
        r_core = 24.0
        els.append(circle(cx, cy, r_core, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # 4 internal histone dimer wedges (H3-H4 x2, H2A-H2B x2)
        for k in range(4):
            ang = math.radians(k * 90.0 + tilt)
            wx = cx + 11.5 * math.cos(ang)
            wy = cy + 11.5 * math.sin(ang)
            els.append(circle(wx, wy, 7.8, fill=p["base"] if k % 2 == 0 else sec["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # 1.65 turns wrapped superhelical DNA ring + entry/exit arms
        els.append(circle(cx, cy, r_core + 4.8, fill="none", stroke=sec["stroke"], sw=1.65, role="contour"))
        els.append(path(f"M {fmt(cx - 28)} {fmt(cy + 16)} L {fmt(cx - 42)} {fmt(cy + 28)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M {fmt(cx + 28)} {fmt(cy + 16)} L {fmt(cx + 42)} {fmt(cy + 28)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        # Protruding histone tails + PTM badges radially
        for i in range(max(1, min(4, n_tails))):
            ang = math.radians(-135.0 + i * (270.0 / max(1, n_tails - 1 if n_tails > 1 else 1)) + tilt * 0.5)
            x0 = cx + (r_core + 2.0) * math.cos(ang)
            y0 = cy + (r_core + 2.0) * math.sin(ang)
            x1 = clamp(cx + (r_core + 18.0) * math.cos(ang), 20.0, 108.0)
            y1 = clamp(cy + (r_core + 18.0) * math.sin(ang), 20.0, 108.0)
            els.append(line(x0, y0, x1, y1, stroke=p["stroke"], sw=1.2, role="detail"))
            els.extend(ptm_badge(x1, y1, ptms[i % len(ptms)], sec if i % 2 == 0 else p, r=3.8))
    else:
        # Classic side/oblique cylinder view: histone octamer + 1.65 DNA gyres + entry/exit linkers
        cy = 72.0 if n_tails <= 2 else 64.0
        rx, ry = 24.0, 18.5
        # Back linker DNA entry/exit arms
        left_y = clamp(cy + 12.0 - unwrap * 16.0)
        right_y = clamp(cy + 12.0 + unwrap * 10.0)
        els.append(path(f"M 18 {fmt(left_y)} Q 32 {fmt(cy + 8)} {fmt(cx - rx + 2)} {fmt(cy + 6)}", fill="none", stroke=sec["shade"], sw=1.55, role="contour"))
        els.append(path(f"M {fmt(cx + rx - 2)} {fmt(cy + 6)} Q 96 {fmt(cy + 8)} 110 {fmt(right_y)}", fill="none", stroke=sec["shade"], sw=1.55, role="contour"))
        # Histone octamer core cylinder (4 visible subunit ovals inside)
        els.append(ellipse(cx, cy, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for dx, dy, col in ((-9.0, -5.0, p["base"]), (9.0, -5.0, p["base"]), (-8.5, 5.5, sec["tint"]), (8.5, 5.5, sec["tint"])):
            els.append(ellipse(cx + dx, cy + dy, 7.2, 5.2, fill=col, stroke=p["shade"], sw=0.9, role="detail"))
        # 2 front superhelical DNA gyres wrapping across the octamer face
        gyre1 = f"M {fmt(cx - rx - 1)} {fmt(cy - 6)} C {fmt(cx - 10)} {fmt(cy + 3)} {fmt(cx + 10)} {fmt(cy + 3)} {fmt(cx + rx + 1)} {fmt(cy - 6)}"
        gyre2 = f"M {fmt(cx - rx - 1)} {fmt(cy + 5)} C {fmt(cx - 10)} {fmt(cy + 15)} {fmt(cx + 10)} {fmt(cy + 15)} {fmt(cx + rx + 1)} {fmt(cy + 5)}"
        els.append(path(gyre1, fill="none", stroke=sec["stroke"], sw=1.7, role="contour"))
        els.append(path(gyre2, fill="none", stroke=sec["stroke"], sw=1.7, role="contour"))
        # Protruding curved N-terminal histone tails with PTM badges
        top_ty = 34.0 if n_tails <= 2 else 26.0
        tail_anchors = [
            (cx - 14.0, cy - ry + 2.0, cx - 28.0, top_ty + tilt),
            (cx + 14.0, cy - ry + 2.0, cx + 28.0, top_ty - tilt),
            (cx - 16.0, cy + ry - 2.0, cx - 32.0, 100.0),
            (cx + 16.0, cy + ry - 2.0, cx + 32.0, 100.0),
        ]
        for i in range(max(1, min(4, n_tails))):
            x0, y0, tx, ty = tail_anchors[i]
            mx = 0.5 * (x0 + tx) + (6.0 if i % 2 == 0 else -6.0)
            my = 0.5 * (y0 + ty)
            els.append(path(f"M {fmt(x0)} {fmt(y0)} Q {fmt(mx)} {fmt(my)} {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
            els.extend(ptm_badge(tx, ty, ptms[i % len(ptms)], sec if i % 2 == 0 else p, r=4.0))
    return els


# --- 8. Histone Variant Nucleosome & Sub-Nucleosome (Hexasome/Tetrasome) ---
def arch_histone_variant_hexasome(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    variant = sp.get("variant", "h2az")  # h2az, h33, cenpa, macroh2a, hexasome, tetrasome, overlapping, breathing
    asym = float(sp.get("asym", 0.0))
    badge_kind = sp.get("badge", None)

    cx, cy = 64.0, 66.0
    if variant == "overlapping":
        # Colliding overlapping dinucleosome (147 bp + 103 bp)
        els.append(line(18.0, 80.0, 110.0, 80.0, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.extend(nucleosome_mini(50.0, 68.0, 19.0, 14.5, p, sec, show_gyres=2))
        els.extend(nucleosome_mini(76.0, 70.0 + asym * 4.0, 16.5, 13.0, sec, p, show_gyres=2))
        els.extend(arrow_seg(50.0, 44.0, 62.0, 44.0, p["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(76.0, 44.0, 64.0, 44.0, sec["stroke"], sw=1.2, head=3.5))
        return els

    if variant == "hexasome":
        # Missing one H2A-H2B dimer: asymmetric 6-subunit core with unwrapped right DNA
        els.append(path("M 18 76 Q 34 74 44 68", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 76 58 Q 92 {fmt(40 + asym * 10)} 108 {fmt(36 + asym * 8)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(58.0, cy, 20.0, 16.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Dashed ghost vacancy for evicted H2A-H2B dimer
        els.append(dashed_ellipse(82.0, cy + 4.0, 9.0, 8.0, stroke=sec["shade"], sw=1.1, dash="2.8 2"))
        els.append(ellipse(50.0, cy - 3.0, 7.0, 5.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(64.0, cy - 3.0, 7.0, 5.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(50.0, cy + 6.0, 6.5, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(path("M 38 62 Q 58 72 78 60", fill="none", stroke=sec["stroke"], sw=1.65, role="contour"))
        els.extend(arrow_seg(82.0, cy - 8.0, 96.0, cy - 22.0, sec["stroke"], sw=1.15, head=3.5))
        return els

    if variant == "tetrasome":
        # Minimal H3-H4 tetramer wrapping ~0.8 turn of DNA
        els.append(path(f"M 18 82 Q 36 80 48 68 C 56 54 72 54 80 68 Q 92 80 110 {fmt(82 - asym * 10)}", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        els.append(ellipse(56.0, cy, 11.0, 12.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(72.0, cy, 11.0, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Distinct H3 / H4 dimer sub-cores + protruding N-terminal histone tails
        els.append(circle(54.0, cy - 3.0, 4.2, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        els.append(circle(74.0, cy - 3.0, 4.2, fill=p["base"], stroke=p["shade"], sw=0.95, role="detail"))
        els.append(path("M 48 54 Q 40 42 36 34", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path("M 80 54 Q 88 42 92 34", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path("M 45 64 Q 64 74 83 64", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        if badge_kind:
            els.extend(ptm_badge(64.0, 36.0, badge_kind, sec, r=4.2))
            els.append(line(64.0, 52.0, 64.0, 41.0, stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    # Octamer variants (H2A.Z, H3.3, CENP-A, macroH2A, gammaH2AX, breathing)
    rx = 27.0 if variant == "cenpa" else 23.0
    ry = 14.5 if variant == "cenpa" else 17.5
    # Entry/exit DNA (extra splayed for CENP-A or breathing)
    splay = 22.0 if variant in ("cenpa", "breathing") else 8.0
    els.append(path(f"M 18 {fmt(cy + splay)} Q 32 {fmt(cy + splay * 0.4)} {fmt(cx - rx + 2)} {fmt(cy + 4)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
    els.append(path(f"M {fmt(cx + rx - 2)} {fmt(cy + 4)} Q 96 {fmt(cy + splay * 0.4)} 110 {fmt(cy + splay - asym * 8)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
    els.append(ellipse(cx, cy, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Variant-specific internal subunit highlight
    if variant == "h2az":
        els.append(polygon(regular_polygon_pts(cx - 10, cy + 3, 6.2, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(polygon(regular_polygon_pts(cx + 10, cy + 3, 6.2, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    elif variant == "h33":
        els.append(ellipse(cx - 7.5, cy - 4.0, 7.2, 6.0, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.append(ellipse(cx + 7.5, cy - 4.0, 7.2, 6.0, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
    elif variant == "cenpa":
        # Centromeric CATD loop protrusion + wider DNA entry
        els.append(rect(cx - 15.0, cy - 6.0, 30.0, 12.0, rx=5.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(path(f"M {fmt(cx - 8)} {fmt(cy - ry)} Q {fmt(cx)} {fmt(cy - ry - 12)} {fmt(cx + 8)} {fmt(cy - ry)}", fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    elif variant == "macroh2a":
        # Bulky C-terminal macrodomain globular lobe tethered to H2A
        els.append(line(cx + 14.0, cy - 8.0, cx + 28.0, cy - 22.0, stroke=sec["stroke"], sw=1.35, role="detail"))
        els.append(circle(clamp(cx + 32.0), clamp(cy - 26.0), 10.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(clamp(cx + 32.0), clamp(cy - 26.0), 4.8, fill=sec["tint"], stroke="none"))
    elif variant == "breathing":
        # Double-headed transient DNA breathing arrow at entry arm
        els.extend(arrow_seg(26.0, cy - 8.0, 26.0, cy + 16.0, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(26.0, cy + 16.0, 26.0, cy - 8.0, sec["stroke"], sw=1.15, head=3.2))

    # Front wrapped gyres
    els.append(path(f"M {fmt(cx - rx)} {fmt(cy - 4)} Q {fmt(cx)} {fmt(cy + 6)} {fmt(cx + rx)} {fmt(cy - 4)}", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
    els.append(path(f"M {fmt(cx - rx)} {fmt(cy + 5)} Q {fmt(cx)} {fmt(cy + 14)} {fmt(cx + rx)} {fmt(cy + 5)}", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
    if badge_kind:
        els.append(line(cx - 12.0, cy - ry, cx - 22.0, cy - ry - 14.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.extend(ptm_badge(cx - 22.0, cy - ry - 14.0, badge_kind, sec, r=4.0))
        els.append(line(cx + 12.0, cy - ry, cx + 22.0, cy - ry - 14.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.extend(ptm_badge(cx + 22.0, cy - ry - 14.0, badge_kind, sec, r=4.0))
    else:
        # Unmodified protruding N-terminal histone tails
        els.append(path(f"M {fmt(cx - 12)} {fmt(cy - ry + 1)} Q {fmt(cx - 22)} {fmt(cy - ry - 10)} {fmt(cx - 28)} {fmt(cy - ry - 8)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(f"M {fmt(cx + 12)} {fmt(cy - ry + 1)} Q {fmt(cx + 22)} {fmt(cy - ry - 10)} {fmt(cx + 28)} {fmt(cy - ry - 8)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


# --- 9. 10-nm Beads-on-a-String Open Euchromatin Fiber ----------------------
def arch_chromatin_10nm_beads(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_beads = int(sp.get("beads", 5))
    layout = sp.get("layout", "wave")  # wave, s_curve, nfr_gap, arch
    ptm = sp.get("ptm", "ac")
    amp = float(sp.get("amp", 18.0))
    phase = float(sp.get("phase", 0.0))

    pts: List[Tuple[float, float]] = []
    if layout == "wave":
        for i in range(n_beads):
            u = i / max(1, n_beads - 1)
            bx = 24.0 + u * 80.0
            by = 64.0 + amp * math.sin(u * 2.0 * math.pi + phase)
            pts.append((bx, by))
    elif layout == "s_curve":
        # Two-row S-meander beads-on-a-string
        coords = [(26, 36), (54, 34), (82, 42), (96, 66), (76, 88), (48, 92), (26, 86)]
        pts = coords[: max(4, min(7, n_beads))]
    elif layout == "nfr_gap":
        # Positioned nucleosomes flanking an open Nucleosome-Free Region (NFR)
        pts = [(24.0, 66.0), (40.0, 62.0), (88.0, 62.0), (104.0, 66.0)]
        # Open NFR DNA highlighted in center
        els.append(rect(50.0, 56.0, 28.0, 12.0, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.extend(arrow_seg(64.0, 32.0, 64.0, 52.0, sec["stroke"], sw=1.25, head=3.8))
    else:
        # Open arch loop of beads
        for i in range(n_beads):
            ang = math.radians(170.0 - i * (160.0 / max(1, n_beads - 1)))
            pts.append((clamp(64.0 + 40.0 * math.cos(ang)), clamp(90.0 - 44.0 * math.sin(ang) + phase * 4.0)))

    # Linker DNA path running through beads
    els.append(path(smooth_curve_d(pts, closed=False), fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    # Draw nucleosome beads along path
    rx = 7.4 if n_beads <= 5 else 6.2
    ry = 6.2 if (layout == "wave" and amp < 8.0) else (5.6 if n_beads <= 5 else 4.8)
    for idx, (bx, by) in enumerate(pts):
        els.extend(nucleosome_mini(bx, by, rx, ry, p, sec, show_gyres=1))
        if ptm and (idx % 2 == 0 or n_beads <= 4):
            els.extend(ptm_badge(bx, clamp(by - ry - 5.5), ptm, sec, r=2.7))
        elif layout == "wave" and amp < 8.0:
            # Protruding histone tail whiskers for extended unmodified 10-nm fiber
            dy_t = -11.5 if idx % 2 == 0 else 11.5
            els.append(line(bx, by + (ry if dy_t > 0 else -ry), bx + (4.0 if idx % 2 == 0 else -4.0), by + dy_t, stroke=p["shade"], sw=1.0, role="detail"))
    return els


# --- 10. 30-nm Solenoid vs Zig-Zag Chromatin Fiber & H1 Linker Histone ------
def arch_chromatin_30nm_zigzag(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    model = sp.get("model", "zigzag")  # zigzag, solenoid, h1_condense, decondense
    n_rows = int(sp.get("rows", 4))
    with_h1 = bool(sp.get("h1", True))
    spread = float(sp.get("spread", 18.0))
    tilt = float(sp.get("tilt", 12.0))

    y_top, y_bot = 24.0, 102.0
    if model == "zigzag":
        # Two-start zig-zag crossed-linker fiber
        left_pts = [(64.0 - spread, y_top + i * (y_bot - y_top) / max(1, n_rows - 1)) for i in range(n_rows)]
        right_pts = [(64.0 + spread, y_top + 6.0 + i * (y_bot - y_top - 10.0) / max(1, n_rows - 1)) for i in range(n_rows)]
        # Crisscrossing straight linker DNA rungs batched in one path
        l_cmds: List[str] = []
        for i in range(n_rows):
            l_cmds.append(f"M {fmt(left_pts[i][0])} {fmt(left_pts[i][1])} L {fmt(right_pts[i][0])} {fmt(right_pts[i][1])}")
            if i + 1 < n_rows:
                l_cmds.append(f"M {fmt(right_pts[i][0])} {fmt(right_pts[i][1])} L {fmt(left_pts[i + 1][0])} {fmt(left_pts[i + 1][1])}")
        els.append(path(" ".join(l_cmds), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
        for i in range(n_rows):
            els.extend(nucleosome_mini(left_pts[i][0], left_pts[i][1], 9.0, 5.2, p, sec, show_gyres=1, tilted_deg=-tilt))
            els.extend(nucleosome_mini(right_pts[i][0], right_pts[i][1], 9.0, 5.2, p, sec, show_gyres=1, tilted_deg=tilt))
            if with_h1:
                my = 0.5 * (left_pts[i][1] + right_pts[i][1])
                els.append(polygon(regular_polygon_pts(64.0, my, 3.6, 3, rot_deg=90.0 if i % 2 == 0 else -90.0), fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    elif model == "solenoid":
        # One-start helical solenoid stack of radially packed nucleosomes
        els.append(rect(40.0, 22.0, 48.0, 84.0, rx=16.0, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
        for i in range(n_rows):
            ry = 30.0 + i * (68.0 / max(1, n_rows - 1))
            els.append(path(f"M 38 {fmt(ry - 3)} Q 64 {fmt(ry + 9)} 90 {fmt(ry - 3)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
            for dx in (-14.0, 0.0, 14.0):
                els.append(ellipse(64.0 + dx, ry, 6.2, 4.4, fill=p["base"] if dx == 0 else p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
        if with_h1:
            els.append(line(64.0, 26.0, 64.0, 100.0, stroke=sec["shade"], sw=1.4, role="detail", dash="3 2"))
    else:
        # Transition: 10-nm open (left) <-> 30-nm compact with H1 (right)
        # Left open 10nm chain
        l_pts = [(26.0, 28.0), (34.0, 52.0), (26.0, 76.0), (34.0, 98.0)]
        els.append(path(smooth_curve_d(l_pts), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        for lx, ly in l_pts:
            els.extend(nucleosome_mini(lx, ly, 6.4, 4.6, p, sec, show_gyres=1))
        # Central transition arrow
        if model == "decondense":
            els.extend(arrow_seg(68.0, 64.0, 50.0, 64.0, sec["stroke"], sw=1.4, head=4.2))
        else:
            els.extend(arrow_seg(48.0, 64.0, 68.0, 64.0, sec["stroke"], sw=1.4, head=4.2))
        # Right compact 30nm stack
        for i in range(4):
            ry = 34.0 + i * 19.0
            els.extend(nucleosome_mini(86.0, ry, 7.6, 4.5, p, sec, show_gyres=1, tilted_deg=-10))
            els.extend(nucleosome_mini(100.0, ry + 5.0, 7.6, 4.5, p, sec, show_gyres=1, tilted_deg=10))
            if with_h1:
                els.append(circle(93.0, ry + 2.5, 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.85, role="detail"))
    return els


# --- 11. ATP-Dependent Chromatin Remodelers (SWI/SNF, ISWI, CHD, INO80) -----
def arch_chromatin_remodeler_sliding(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    family = sp.get("family", "swisnf")  # swisnf, iswi, chd, ino80
    action = sp.get("action", "slide")  # slide, evict, space, exchange
    slide_dir = int(sp.get("dir", 1))
    atp = bool(sp.get("atp", True))
    v = int(sp.get("_v", 0))

    y_dna = 80.0 if action == "exchange" else 76.0
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.5, role="contour"))

    if action == "space":
        # ISWI / CHD molecular ruler spacing 3 nucleosomes symmetrically
        gap = 32.0 if family == "iswi" else (35.0 if family == "chd" else 30.0)
        for nx in (64.0 - gap, 64.0, 64.0 + gap):
            els.extend(nucleosome_mini(nx, y_dna - 4.0, 10.5, 7.8, p, sec, show_gyres=1))
        # Remodeler bridge spanning linker (ISWI bar vs CHD twin-chromodomain lobes)
        if family == "chd":
            els.append(ellipse(50.0, 42.0, 13.0, 8.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(ellipse(78.0, 42.0, 13.0, 8.0, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        else:
            els.append(rect(42.0, 34.0, 44.0, 16.0, rx=7.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(line(48.0, 50.0, 64.0 - gap + 8.0, 66.0, stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(line(80.0, 50.0, 64.0 + gap - 8.0, 66.0, stroke=sec["stroke"], sw=1.25, role="detail"))
        if slide_dir > 0:
            els.extend(arrow_seg(46.0, 94.0, 32.0, 94.0, p["stroke"], sw=1.2, head=3.5))
            els.extend(arrow_seg(82.0, 94.0, 96.0, 94.0, p["stroke"], sw=1.2, head=3.5))
        else:
            els.extend(arrow_seg(32.0, 94.0, 46.0, 94.0, p["stroke"], sw=1.2, head=3.5))
            els.extend(arrow_seg(96.0, 94.0, 82.0, 94.0, p["stroke"], sw=1.2, head=3.5))
    elif action == "evict":
        # SWI/SNF BAF / CHD / RSC complex ejecting nucleosome upward off DNA
        eject_dx = ((v % 3) - 1) * 7.0
        ej_x = 64.0 + eject_dx
        if family == "chd":
            els.append(ellipse(64.0, 58.0, 26.0, 14.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(circle(44.0, 64.0, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
            els.append(circle(84.0, 64.0, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        else:
            els.append(path("M 36 80 C 34 38 94 38 92 80 L 82 80 C 82 52 46 52 46 80 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            if v % 2 == 1:
                els.append(ellipse(64.0, 48.0, 9.0, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(nucleosome_mini(ej_x, 34.0, 13.5, 9.5, p, sec, show_gyres=2))
        els.extend(arrow_seg(64.0, 68.0, ej_x, 47.0, sec["stroke"], sw=1.35, head=4.2))
        els.append(dashed_ellipse(64.0, y_dna - 2.0, 13.0, 8.5, stroke=p["shade"], sw=1.05, dash="2.8 2"))
    elif action == "exchange":
        # INO80 / SWR1 exchanging H2A-H2B <-> H2A.Z-H2B dimer
        els.extend(nucleosome_mini(64.0, 72.0, 17.5, 13.0, p, sec, show_gyres=2))
        els.append(path("M 42 58 C 42 34 86 34 86 58", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(circle(34.0, 38.0, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(polygon(regular_polygon_pts(94.0, 38.0, 6.8, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(42.0, 42.0, 54.0, 54.0, p["stroke"], sw=1.15, head=3.4))
        els.extend(arrow_seg(74.0, 54.0, 86.0, 42.0, sec["stroke"], sw=1.15, head=3.4))
    else:
        # Nucleosome sliding with DNA bulge loop
        nx = 54.0 if slide_dir > 0 else 74.0
        ghost_x = 80.0 if slide_dir > 0 else 48.0
        # Ghost target position
        els.append(dashed_ellipse(ghost_x, y_dna - 4.0, 13.0, 9.5, stroke=p["shade"], sw=1.0, dash="2.8 2"))
        # Remodeler C-clamp tailored by family
        if family == "swisnf":
            clamp_d = f"M {fmt(nx - 22)} 68 C {fmt(nx - 26)} 32 {fmt(nx + 26)} 32 {fmt(nx + 22)} 68 C {fmt(nx + 14)} 48 {fmt(nx - 14)} 48 {fmt(nx - 22)} 68 Z"
            els.append(path(clamp_d, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        elif family == "chd":
            els.append(ellipse(nx, 42.0, 16.0, 9.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(circle(nx - 12.0, 50.0, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.append(circle(nx + 12.0, 50.0, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        elif family == "ino80":
            # INO80 RuvB-like AAA+ hexamer ring motor sitting atop nucleosome
            els.append(polygon(regular_polygon_pts(nx, 42.0, 13.5, 6), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(circle(nx, 42.0, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        else:
            els.append(rect(nx - 16.0, 36.0, 32.0, 14.0, rx=6.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        # Nucleosome + DNA translocation bulge
        els.extend(nucleosome_mini(nx, y_dna - 4.0, 14.5, 10.5, p, sec, show_gyres=2))
        els.append(path(f"M {fmt(nx - 6)} {fmt(y_dna + 7)} Q {fmt(nx)} {fmt(y_dna + 19)} {fmt(nx + 6)} {fmt(y_dna + 7)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        # Sliding direction arrow
        els.extend(arrow_seg(nx + slide_dir * 16.0, 96.0, ghost_x + slide_dir * 4.0, 96.0, sec["stroke"], sw=1.35, head=4.0))

    if atp:
        # ATP hydrolysis starburst badge in upper corner
        els.extend(ptm_badge(26.0 if slide_dir > 0 else 102.0, 26.0, "ph", sec, r=5.0))
    return els


# --- 12. Polycomb PRC2 (EZH2/EED/SUZ12) H3K27me3 Spreading -----------------
def arch_polycomb_prc2_spreading(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_nuc = int(sp.get("nucs", 3))
    marks = sp.get("marks", ("me3", "me2", "me1"))
    sub_type = sp.get("subtype", "prc2_2")  # prc2_2, prc2_1, oncohistone, allosteric
    spread_dir = int(sp.get("dir", 1))

    y_chrom = 82.0
    els.append(line(18.0, y_chrom, 110.0, y_chrom, stroke=p["stroke"], sw=1.5, role="contour"))
    xs = [30.0 + i * (68.0 / max(1, n_nuc - 1)) for i in range(n_nuc)]
    for i, nx in enumerate(xs):
        els.extend(nucleosome_mini(nx, y_chrom - 3.0, 10.0 if n_nuc <= 3 else 8.2, 7.4 if n_nuc <= 3 else 6.2, p, sec, show_gyres=1))
        m_k = marks[i % len(marks)]
        if m_k:
            els.append(line(nx, y_chrom - 10.5, nx, y_chrom - 19.0, stroke=p["stroke"], sw=1.1, role="detail"))
            els.extend(ptm_badge(nx, y_chrom - 22.0, m_k, sec, r=3.3))

    # PRC2 3-lobe complex (EED reader cage + SUZ12 bridge + EZH2 SET writer) bridging nucleosome 0 -> 1
    cx = 54.0 if spread_dir > 0 else 74.0
    # SUZ12 central scaffold
    els.append(ellipse(cx, 38.0, 16.0, 10.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
    # EED reader subunit docking onto existing H3K27me3
    eed_x = cx - 14.0 * spread_dir
    els.append(circle(eed_x, 47.0, 7.6, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    # EZH2 catalytic SET writer depositing new H3K27me3
    ezh_x = cx + 14.0 * spread_dir
    els.append(polygon(regular_polygon_pts(ezh_x, 47.0, 8.2, 5, rot_deg=-90.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    if sub_type == "prc2_2":
        # Accessory JARID2/AEBP2 lobe on top
        els.append(rect(cx - 8.0, 21.0, 16.0, 7.5, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
    elif sub_type == "prc2_1":
        # PCL/EPOP wing
        els.append(ellipse(clamp(cx - 22.0 * spread_dir), 32.0, 6.2, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif sub_type == "oncohistone":
        # H3K27M poisoning T-bar blocking EZH2 catalytic pocket
        els.extend(arrow_seg(ezh_x, 62.0, ezh_x, 55.0, sec["stroke"], sw=1.35, head=4.2, inhib=True))
    else:
        # Allosteric read-write activation arc from EED -> EZH2
        els.append(path(f"M {fmt(eed_x)} 38 Q {fmt(cx)} 22 {fmt(ezh_x)} 38", fill="none", stroke=sec["stroke"], sw=1.25, role="detail", dash="2.8 2"))

    # Spreading direction arrow along chromatin bottom
    if spread_dir > 0:
        els.extend(arrow_seg(30.0, 100.0, 96.0, 100.0, sec["stroke"], sw=1.3, head=4.0))
    else:
        els.extend(arrow_seg(96.0, 100.0, 30.0, 100.0, sec["stroke"], sw=1.3, head=4.0))
    return els


# --- 13. Polycomb PRC1 (RING1A/B) H2AK119ub1 Compaction & Bodies -----------
def arch_polycomb_prc1_compaction(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cprc1")  # cprc1, vprc1, body, bridge
    n_nucs = int(sp.get("nucs", 4))
    seed = int(sp.get("seed", 1))

    if mode == "body":
        # Compacted Polycomb body droplet containing clustered H2AK119ub1 nucleosomes
        els.append(dashed_ellipse(64.0, 64.0, 42.0, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, dash="4 2.5"))
        pts: List[Tuple[float, float]] = []
        for i in range(max(3, min(5, n_nucs))):
            ang = 2.0 * math.pi * i / max(3, min(5, n_nucs)) + seed * 0.45
            nx = 64.0 + 21.0 * math.cos(ang)
            ny = 64.0 + 18.0 * math.sin(ang)
            pts.append((nx, ny))
        els.append(path(smooth_curve_d(pts, closed=True), fill="none", stroke=sec["shade"], sw=1.35, role="detail"))
        for nx, ny in pts:
            els.extend(nucleosome_mini(nx, ny, 8.2, 6.0, p, sec, show_gyres=1))
            els.extend(ptm_badge(nx + 7.0, ny - 6.0, "ub", sec, r=2.8))
        # Central PHC SAM oligomer ring
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 8.5, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    elif mode == "bridge":
        # Long-range Polycomb chromatin loop brought together by cPRC1 PHC/CBX bridge
        apex_y = 24.0 + (seed % 5) * 4.5
        neck_y = 72.0 + ((seed % 3) - 1) * 4.0
        n_phc = 2 + (seed % 3)
        els.append(path(f"M 22 96 C 22 {fmt(apex_y)} 106 {fmt(apex_y)} 106 96", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.extend(nucleosome_mini(36.0, neck_y, 10.5, 7.6, p, sec, show_gyres=1))
        els.extend(nucleosome_mini(92.0, neck_y, 10.5, 7.6, p, sec, show_gyres=1))
        els.extend(ptm_badge(36.0, neck_y - 14.0, "me3", p, r=3.2))
        els.extend(ptm_badge(92.0, neck_y - 14.0, "ub", sec, r=3.2))
        # PHC polymer helical bridge across loop neck
        for k in range(n_phc):
            bx = 50.0 + k * (28.0 / max(1, n_phc - 1)) if n_phc > 1 else 64.0
            els.append(rect(bx - 5.2, neck_y - 5.0, 10.4, 10.0, rx=3.5, fill=sec["base"] if k % 2 == 1 else sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        if seed >= 4:
            els.append(dashed_ellipse(64.0, apex_y + 18.0, 14.0, 9.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, dash="2.8 2"))
    else:
        # cPRC1 (CBX+PHC+RING1B+BMI1) vs vPRC1 (RYBP+KDM2B+RING1B) depositing H2AK119ub1
        y_dna = 86.0
        els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.5, role="contour"))
        dx_s = ((seed % 4) - 1.5) * 3.2
        nx1 = clamp(42.0 + dx_s, 30.0, 50.0)
        nx2 = clamp(86.0 - dx_s, 78.0, 96.0)
        els.extend(nucleosome_mini(nx1, y_dna - 4.0, 12.5, 9.0, p, sec, show_gyres=2))
        els.extend(nucleosome_mini(nx2, y_dna - 4.0, 12.5, 9.0, p, sec, show_gyres=2))
        # RING1A/B + PCGF catalytic dimer
        cy_c = 42.0 + (seed % 3) * 3.5
        els.append(ellipse(58.0, cy_c, 12.0, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(76.0, cy_c, 10.5, 7.8, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        if mode == "cprc1":
            # CBX reader + PHC oligomerization tail (distinct CBX2/7/8/MEL18 architectures)
            els.append(polygon(regular_polygon_pts(42.0, cy_c + 4.0, 7.5, 4 + (seed % 3)), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.extend(ptm_badge(nx1, 64.0, "me3", p, r=3.3))
            if seed >= 3:
                # CBX2 phase-condensate or PHC oligomer beads
                for j in range(min(3, seed - 2)):
                    els.append(circle(46.0 + j * 14.0, 26.0, 3.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        else:
            # vPRC1 RYBP + KDM2B/PCGF1/3/5/6/BAP1 architectures
            els.append(rect(34.0, cy_c - 2.0, 13.0, 11.0, rx=3.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.append(line(40.5, cy_c + 9.0, 26.0, y_dna - 2.0, stroke=sec["stroke"], sw=1.2, role="detail"))
            els.extend(ptm_badge(26.0, y_dna - 6.0, "open", p, r=2.8))
            if seed == 5:
                # BAP1 PR-DUB deubiquitination reverse arrow
                els.extend(arrow_seg(nx2, 62.0, 74.0, cy_c + 8.0, p["stroke"], sw=1.25, head=3.6))
                els.extend(ptm_badge(nx2, 66.0, "ub", sec, r=3.8))
                return els
            if seed >= 2:
                els.append(ellipse(94.0, 32.0 + (seed % 3) * 5.0, 7.5, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Ubiquitin deposition arrow + H2AK119ub1 pentagon badge
        els.extend(arrow_seg(74.0, cy_c + 8.0, nx2 - 2.0, 63.0, sec["stroke"], sw=1.25, head=3.6))
        els.extend(ptm_badge(nx2, 66.0, "ub", sec, r=3.8))
    return els


# --- 14. HP1 Phase-Separated H3K9me3 Constitutive Heterochromatin -----------
def arch_hp1_phase_droplet(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "droplet")  # droplet, fusion, bridge, pericentromere
    n_hp1 = int(sp.get("hp1", 3))
    seed = int(sp.get("seed", 1))
    sw_size = float(sp.get("size", 38.0))

    if mode == "fusion":
        # Two liquid-like HP1 droplets coalescing (LLPS fusion)
        els.append(path(closed_blob_d(46.0, 64.0, 25.0, 27.0, n=10, wobble=0.06, phase=seed), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(closed_blob_d(82.0, 64.0, 25.0, 27.0, n=10, wobble=0.06, phase=seed + 1.2), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Chromatin strands inside each droplet
        els.append(path("M 30 74 Q 46 54 62 66 Q 78 78 96 56", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for nx, ny in ((38, 66), (56, 62), (74, 68), (90, 60)):
            els.append(circle(nx, ny, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.extend(ptm_badge(nx, ny - 8.0, "me3", sec, r=2.6))
        els.extend(arrow_seg(48.0, 26.0, 60.0, 26.0, sec["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(80.0, 26.0, 68.0, 26.0, sec["stroke"], sw=1.2, head=3.4))
    elif mode == "bridge":
        # HP1 dimer (CD-hinge-CSD) physically cross-linking two parallel H3K9me3 nucleosome fibers
        v = int(sp.get("_v", 0))
        y_gap = 20.0 + (v % 3) * 3.0
        for yf in (64.0 - y_gap, 64.0 + y_gap):
            els.append(line(18.0, yf, 110.0, yf, stroke=p["stroke"], sw=1.45, role="contour"))
            for nx in (36.0, 64.0, 92.0):
                els.extend(nucleosome_mini(nx, yf, 9.0, 6.2, p, sec, show_gyres=1))
        for i in range(max(1, min(3, n_hp1))):
            hx = 36.0 + i * 28.0 if n_hp1 == 3 else (46.0 + i * 36.0 if n_hp1 == 2 else 64.0)
            tilt_dx = 5.0 if (v % 2 == 1) else 0.0
            # Dumbbell HP1 dimer bridging top & bottom H3K9me3 marks
            els.append(line(hx - tilt_dx, 64.0 - y_gap + 8.0, hx + tilt_dx, 64.0 + y_gap - 8.0, stroke=sec["stroke"], sw=1.5, role="contour"))
            els.append(circle(hx - tilt_dx, 64.0 - y_gap + 11.0, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
            els.append(circle(hx, 64.0, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(hx + tilt_dx, 64.0 + y_gap - 11.0, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
    else:
        # Single phase-separated HP1 droplet enclosing compacted H3K9me3 heterochromatin
        rx = sw_size
        ry = sw_size * (0.88 if mode == "droplet" else 0.78)
        els.append(dashed_ellipse(64.0, 64.0, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.45, dash="4.5 2.5"))
        # Condensed zig-zag chromatin inside droplet
        c_pts = [(34, 72), (48, 50), (64, 74), (80, 52), (94, 70)]
        els.append(path(smooth_curve_d(c_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for idx, (nx, ny) in enumerate(c_pts[1:-1]):
            els.extend(nucleosome_mini(nx, ny, 8.0, 5.8, p, sec, show_gyres=1))
            els.extend(ptm_badge(nx, ny - 9.0, "me3", sec, r=2.8))
        # HP1 dimer dumbbells floating & cross-linking inside droplet
        for i in range(max(2, min(4, n_hp1))):
            ang = 2.0 * math.pi * i / max(2, min(4, n_hp1)) + seed * 0.6
            hx = clamp(64.0 + 20.0 * math.cos(ang), 28.0, 100.0)
            hy = clamp(64.0 + 16.0 * math.sin(ang), 28.0, 100.0)
            els.append(line(hx - 4.5, hy, hx + 4.5, hy, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(circle(hx - 4.5, hy, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(circle(hx + 4.5, hy, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    return els


# --- 15. Epigenetic Writer-Reader-Eraser Catalytic Triad --------------------
def arch_epigenetic_writer_reader_eraser(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    focus = sp.get("focus", "triad")  # triad, writer, reader, eraser, inhibitor
    mark = sp.get("mark", "ac")
    inhib_target = sp.get("inhib_target", "writer")
    seed = int(sp.get("seed", 1))

    # Histone tail substrate arc along bottom
    y_sub = 90.0
    els.append(path(f"M 18 {fmt(y_sub)} Q 64 {fmt(y_sub - 10)} 110 {fmt(y_sub)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.extend(nucleosome_mini(28.0, y_sub - 2.0, 9.5, 6.8, p, sec, show_gyres=1))
    els.extend(ptm_badge(64.0, y_sub - 14.0, mark, sec, r=4.2))
    els.append(line(64.0, y_sub - 5.0, 64.0, y_sub - 9.8, stroke=p["stroke"], sw=1.2, role="detail"))

    if focus == "triad":
        # Writer (left), Reader (top center), Eraser (right) in catalytic triangle
        # Writer (rounded trapezoid/pentagon)
        els.append(polygon([(22, 48), (44, 48), (48, 62), (18, 62)], fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(38.0, 63.0, 58.0, 74.0, sec["stroke"], sw=1.2, head=3.6))
        # Reader (notched C-pocket hovering over mark)
        els.append(path("M 50 28 C 50 18 78 18 78 28 L 78 44 L 70 44 L 70 36 L 58 36 L 58 44 L 50 44 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64.0, 46.0, 64.0, 68.0, p["stroke"], sw=1.15, head=3.4, dash="2.5 2"))
        # Eraser (pacman/scissors wedge)
        els.append(path("M 84 48 L 108 48 L 108 62 L 84 62 L 90 55 Z", fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(70.0, 74.0, 88.0, 63.0, p["stroke"], sw=1.2, head=3.6))
    elif focus == "inhibitor":
        # Small-molecule epidrug hexagon blocking writer/reader/eraser pocket
        els.append(path("M 42 36 C 42 22 86 22 86 36 L 86 56 L 74 56 L 74 44 L 54 44 L 54 56 L 42 56 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(regular_polygon_pts(64.0, 50.0, 7.6, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        tx = 64.0 if inhib_target == "reader" else (48.0 if inhib_target == "writer" else 80.0)
        els.extend(arrow_seg(tx, 60.0, tx, 70.0, sec["stroke"], sw=1.35, head=4.2, inhib=True))
    else:
        # Enlarged single enzyme class (writer / reader / eraser) docked to tail
        if focus == "writer":
            els.append(ellipse(54.0, 44.0, 22.0, 14.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
            els.append(circle(44.0, 44.0, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))  # cofactor (SAM / Ac-CoA)
            els.extend(arrow_seg(60.0, 58.0, 64.0, 70.0, sec["stroke"], sw=1.35, head=4.0))
        elif focus == "reader":
            els.append(path("M 40 34 C 40 20 88 20 88 34 L 88 58 L 74 58 L 74 46 L 54 46 L 54 58 L 40 58 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(ellipse(64.0, 34.0, 11.0, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.extend(arrow_seg(64.0, 62.0, 64.0, 71.0, p["stroke"], sw=1.2, head=3.5))
        else:
            els.append(ellipse(74.0, 44.0, 22.0, 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(polygon(regular_polygon_pts(82.0, 44.0, 5.8, 3, rot_deg=180.0), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.extend(arrow_seg(64.0, 70.0, 70.0, 58.0, sec["stroke"], sw=1.35, head=4.0))
    if seed % 2 == 0:
        els.append(circle(98.0 - (seed % 4) * 3.0, 28.0 + (seed % 3) * 4.0, 4.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    elif seed >= 3:
        els.append(polygon(regular_polygon_pts(26.0 + (seed % 3) * 4.0, 28.0 + (seed % 4) * 3.0, 4.2, 4), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# --- 16. CpG Island DNA Methylation (5mC) & DNMT1/3A/3B Tracks -------------
def arch_cpg_methylation_track(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pattern: Sequence[int] = sp.get("pattern", (0, 0, 0, 1, 1, 1, 1))
    mode = sp.get("mode", "island")  # island, dnmt1_maint, dnmt3_denovo, shore
    tss_active = bool(sp.get("tss_active", True))
    double_strand = bool(sp.get("double_strand", False))

    y_dna = 82.0 if mode == "dnmt3_denovo" else (76.0 if not double_strand else 72.0)
    # CpG island highlight bar
    if mode in ("island", "shore"):
        x_bar = 22.0 if mode == "island" else 34.0
        w_bar = 54.0 if mode == "island" else 36.0
        els.append(rect(x_bar, y_dna - 4.0, w_bar, 8.0, rx=3.5, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    # DNA backbone line(s)
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    if double_strand:
        els.append(line(18.0, y_dna + 10.0, 110.0, y_dna + 10.0, stroke=p["shade"], sw=1.35, role="contour"))

    # Promoter TSS bent arrow + exon block on right
    if mode in ("island", "shore"):
        els.append(rect(86.0, y_dna - 5.0, 22.0, 10.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path(f"M 82 {fmt(y_dna)} L 82 {fmt(y_dna - 16)} L 96 {fmt(y_dna - 16)}", fill="none", stroke=sec["stroke"] if tss_active else p["shade"], sw=1.35, role="contour"))
        if tss_active:
            els.append(path(f"M 92 {fmt(y_dna - 19.5)} L 96 {fmt(y_dna - 16)} L 92 {fmt(y_dna - 12.5)}", fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
        else:
            # Red/terracotta X cross over repressed TSS
            els.append(line(88.0, y_dna - 21.0, 96.0, y_dna - 11.0, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(line(96.0, y_dna - 21.0, 88.0, y_dna - 11.0, stroke=sec["stroke"], sw=1.35, role="contour"))

    # Lollipop CpG stems & 5mC/unmethylated heads
    n = len(pattern)
    x_end = 78.0 if mode in ("island", "shore") else 104.0
    stem_cmds: List[str] = []
    for i, m in enumerate(pattern):
        lx = 23.0 + i * ((x_end - 23.0) / max(1, n - 1))
        stem_h = 18.0 + (4.0 if i % 2 == 1 else 0.0)
        stem_cmds.append(f"M {fmt(lx)} {fmt(y_dna - 1)} L {fmt(lx)} {fmt(y_dna - stem_h)}")
        if m == 1:
            els.extend(ptm_badge(lx, y_dna - stem_h - 3.2, "5mc", sec, r=3.4))
        elif m == 2:
            els.extend(ptm_badge(lx, y_dna - stem_h - 3.2, "5hmc", sec, r=3.4))
        else:
            els.extend(ptm_badge(lx, y_dna - stem_h - 3.2, "open", p, r=3.2))
        if double_strand:
            stem_cmds.append(f"M {fmt(lx)} {fmt(y_dna + 11)} L {fmt(lx)} {fmt(y_dna + 23)}")
            # Hemimethylated vs symmetrically methylated bottom strand
            bot_kind = "5mc" if (m == 1 and mode != "dnmt1_maint") else "open"
            els.extend(ptm_badge(lx, y_dna + 26.0, bot_kind, sec if bot_kind == "5mc" else p, r=3.0))
    els.append(path(" ".join(stem_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    if mode == "dnmt1_maint":
        # DNMT1 + UHRF1 maintenance clamp copying 5mC to nascent bottom strand
        els.append(ellipse(64.0, 32.0, 18.0, 10.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(48.0, 36.0, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))  # UHRF1 SRA
        els.extend(arrow_seg(64.0, 44.0, 64.0, 66.0, sec["stroke"], sw=1.25, head=3.6))
    elif mode == "dnmt3_denovo":
        # DNMT3A-DNMT3L tetramer dimer complex
        els.append(ellipse(50.0, 32.0, 12.0, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(78.0, 32.0, 12.0, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(rect(56.0, 26.0, 16.0, 12.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.extend(arrow_seg(50.0, 42.0, 50.0, 52.0, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(78.0, 42.0, 78.0, 52.0, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 17. TET Active DNA Demethylation Cascade (5mC->5hmC->5fC->5caC->BER) ---
def arch_tet_demethylation_cascade(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cascade")  # cascade, enzyme_focus, ber_tdg, passive_dilute
    stage = int(sp.get("stage", 4))  # 1..4 oxidative intermediates shown
    with_helix = bool(sp.get("helix", True))
    v = int(sp.get("_v", 0))

    if mode == "cascade":
        # 4-stage oxidative progression across DNA duplex
        if with_helix:
            els.extend(bdna_helix(18.0, 88.0, 110.0, 88.0, 5.2, 2.8 + (v % 3) * 0.35, p, n_rungs=9 + (v % 3)))
        else:
            els.append(line(18.0, 86.0, 110.0, 86.0, stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(line(18.0, 92.0, 110.0, 92.0, stroke=p["shade"], sw=1.3, role="contour"))
        kinds = ("5mc", "5hmc", "5fc", "5cac", "open")[: max(3, min(5, stage + 1))]
        n = len(kinds)
        xs = [24.0 + i * (80.0 / max(1, n - 1)) for i in range(n)]
        for i, k in enumerate(kinds):
            kx = xs[i]
            stem_y = 54.0 + (i % 2) * (3.0 if v % 2 == 1 else 0.0)
            els.append(line(kx, 82.0, kx, stem_y + 4.0, stroke=p["stroke"], sw=1.15, role="detail"))
            els.extend(ptm_badge(kx, stem_y, k, sec if i < n - 1 else p, r=4.6))
            if i < n - 1:
                els.extend(arrow_seg(kx + 6.5, 53.0, xs[i + 1] - 6.5, 53.0, p["stroke"], sw=1.15, head=3.2))
        # TET dioxygenase catalytic dome hovering over active oxidation step
        tx = clamp(xs[min(stage - 1, len(xs) - 2)] + 0.5 * (xs[1] - xs[0]) + ((v % 3) - 1) * 4.5, 34.0, 94.0)
        els.append(ellipse(tx, 29.0, 15.0 + (v % 3) * 1.5, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(tx, 29.0, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))  # Fe(II) core
        if v >= 12:
            # Cofactor (Vit-C / alpha-KG / 2-HG block) accessory badge flanking TET
            els.append(polygon(regular_polygon_pts(clamp(tx + 22.0, 24.0, 104.0), 28.0, 4.8, 3 + (v % 4)), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "ber_tdg":
        # TDG glycosylase excising 5fC/5caC creating abasic AP site + Pol beta repair
        els.extend(bdna_helix(18.0, 78.0, 110.0, 78.0, 5.5, 2.6 + (v % 5) * 0.22, p, n_rungs=9 + (v % 4)))
        # TDG glycosylase clamp above center
        tdg_x = 48.0 + (v % 5) * 3.0
        els.append(ellipse(tdg_x, 40.0, 15.5, 11.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(ptm_badge(tdg_x, 58.0, "5cac" if stage % 2 == 0 else "5fc", sec, r=4.0))
        els.extend(arrow_seg(tdg_x, 68.0, tdg_x, 62.5, sec["stroke"], sw=1.2, head=3.2))
        # Excised base flying off + fresh C insertion via BER
        els.extend(arrow_seg(tdg_x + 18.0, 42.0, 92.0, 26.0 + (v % 4) * 3.0, sec["stroke"], sw=1.15, head=3.4, dash="2.5 2"))
        els.extend(ptm_badge(96.0, 24.0 + (v % 4) * 3.0, "5cac" if stage % 2 == 0 else "5fc", sec, r=3.5))
        els.extend(ptm_badge(86.0, 62.0, "open", p, r=4.0))
        els.extend(arrow_seg(86.0, 54.0, 86.0, 70.0, p["stroke"], sw=1.2, head=3.4))
        if v >= 16:
            # GADD45A repair scaffold bridge linking TDG to BER machinery
            els.append(rect(22.0, 32.0, 12.0, 14.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(28.0, 54.0, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        elif v % 2 == 1:
            els.append(rect(22.0, 32.0, 12.0, 14.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Passive replication-coupled 5mC/5hmC dilution across cell divisions
        # Parent duplex at top -> 2 daughter duplexes below
        y_par = 28.0 + (v % 3) * 2.5
        els.append(line(34.0, y_par, 94.0, y_par, stroke=p["stroke"], sw=1.45, role="contour"))
        for lx in (44.0, 64.0, 84.0):
            els.extend(ptm_badge(lx, y_par - 7.0, "5mc", sec, r=3.0))
        els.extend(arrow_seg(52.0, y_par + 6.0, 38.0, 56.0, p["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(76.0, y_par + 6.0, 90.0, 56.0, p["stroke"], sw=1.2, head=3.5))
        # Distinct daughter dilution mark patterns per biological context
        patterns = [
            (("5mc", "open", "open"), ("open", "5hmc", "open")),
            (("5hmc", "open", "open"), ("open", "open", "5hmc")),
            (("open", "5mc", "open"), ("open", "open", "open")),
            (("5mc", "open", "5hmc"), ("open", "open", "open")),
            (("open", "open", "open"), ("open", "5hmc", "open")),
        ]
        m_left, m_right = patterns[v % len(patterns)]
        for dx, marks in ((38.0, m_left), (90.0, m_right)):
            els.append(line(dx - 18.0, 70.0, dx + 18.0, 70.0, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(line(dx - 18.0, 76.0, dx + 18.0, 76.0, stroke=sec["shade"], sw=1.2, role="detail", dash="3 2"))
            for i, mk in enumerate(marks):
                els.extend(ptm_badge(dx - 12.0 + i * 12.0, 63.0, mk, sec if mk != "open" else p, r=2.8))
        # Second-division dilution arrow(s)
        if stage >= 3:
            els.extend(arrow_seg(38.0, 82.0, 38.0, 102.0, sec["stroke"], sw=1.2, head=3.6))
            els.extend(arrow_seg(90.0, 82.0, 90.0, 102.0, sec["stroke"], sw=1.2, head=3.6))
        else:
            els.extend(arrow_seg(64.0, 84.0, 64.0, 102.0, sec["stroke"], sw=1.2, head=3.6))
    return els


# --- 18. Genomic Imprinting Control Region (ICR) & Allele-Specific Looping --
def arch_imprinting_icr_alleles(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    maternal_meth = bool(sp.get("mat_meth", False))
    n_enh = int(sp.get("enhancers", 2))
    shift = float(sp.get("shift", 0.0))
    show_lnc = bool(sp.get("lnc", False))

    # Top allele (Maternal) and Bottom allele (Paternal)
    for row, (y_al, is_meth) in enumerate(((46.0, maternal_meth), (90.0, not maternal_meth))):
        pal_row = p if row == 0 else sec
        alt_row = sec if row == 0 else p
        els.append(line(18.0, y_al, 110.0, y_al, stroke=pal_row["stroke"], sw=1.5, role="contour"))
        # Left gene (H19 / gene A) and right gene (IGF2 / gene B)
        els.append(rect(22.0, y_al - 4.0, 16.0, 8.0, rx=2.2, fill=pal_row["base"] if not is_meth else pal_row["tint"], stroke=pal_row["stroke"], sw=1.15, role="contour"))
        els.append(rect(88.0, y_al - 4.0, 18.0, 8.0, rx=2.2, fill=alt_row["base"] if is_meth else pal_row["tint"], stroke=pal_row["stroke"], sw=1.15, role="contour"))
        # Central ICR box
        icr_x = 58.0 + shift
        els.append(rect(icr_x - 7.0, y_al - 4.5, 14.0, 9.0, rx=1.8, fill=alt_row["shade"] if is_meth else WHITE_LUMEN, stroke=pal_row["stroke"], sw=1.2, role="contour"))
        # Distal enhancer circle(s)
        for e in range(min(2, n_enh)):
            ex = 30.0 + e * 9.0 if row == 0 else 30.0 + e * 9.0
            els.append(circle(ex, y_al + 9.5, 3.0, fill=alt_row["base"], stroke=alt_row["stroke"], sw=0.95, role="detail"))

        if is_meth:
            # Methylated ICR: 5mC lollipops block CTCF -> enhancer loops across ICR to activate right gene
            for dx in (-4.0, 0.0, 4.0):
                els.extend(ptm_badge(icr_x + dx, y_al - 11.0, "5mc", alt_row, r=2.4))
            els.append(path(f"M 32 {fmt(y_al - 5)} Q {fmt(icr_x + 4)} {fmt(y_al - 24)} 94 {fmt(y_al - 5)}", fill="none", stroke=alt_row["stroke"], sw=1.3, role="contour"))
            els.append(path(f"M 90 {fmt(y_al - 9)} L 94 {fmt(y_al - 5)} L 89 {fmt(y_al - 3)}", fill="none", stroke=alt_row["stroke"], sw=1.15, role="contour"))
        else:
            # Unmethylated ICR: CTCF binds and insulates -> enhancer activates left gene only
            els.append(ctcf_chevron(icr_x, y_al - 10.0, 1 if row == 0 else -1, 4.8, pal_row))
            els.append(path(f"M 34 {fmt(y_al - 5)} Q 38 {fmt(y_al - 18)} 28 {fmt(y_al - 5)}", fill="none", stroke=pal_row["stroke"], sw=1.3, role="contour"))
            if show_lnc:
                els.append(path(wavy_rna_d(24.0, y_al - 10.0, 46.0, y_al - 18.0, amp=2.2, waves=2.5), fill="none", stroke=alt_row["stroke"], sw=1.15, role="detail"))
    return els


# --- 19. Enhancer-Promoter Looping with Mediator & Pol II Condensate --------
def arch_enhancer_promoter_mediator(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    condensate = bool(sp.get("condensate", True))
    n_tfs = int(sp.get("tfs", 2))
    nascent_rna = bool(sp.get("rna", True))
    loop_dir = int(sp.get("dir", 1))  # 1 left-enhancer, -1 right-enhancer
    cohesin_ring = bool(sp.get("cohesin", False))

    # Chromatin fiber looping enhancer (upper left/right) down to core promoter (bottom)
    if loop_dir >= 0:
        chrom_d = "M 18 92 L 110 92 M 50 92 C 18 88 18 32 52 34 C 74 35 76 62 66 92"
        enh_x, enh_y = 34.0, 44.0
        pol_x, pol_y = 74.0, 84.0
    else:
        chrom_d = "M 18 92 L 110 92 M 78 92 C 110 88 110 32 76 34 C 54 35 52 62 62 92"
        enh_x, enh_y = 94.0, 44.0
        pol_x, pol_y = 54.0, 84.0

    # Transcriptional condensate dashed cloud enclosing Mediator + Pol II + TFs
    if condensate:
        els.append(dashed_ellipse(64.0, 60.0, 38.0, 32.0, fill=p["tint"], stroke=p["shade"], sw=1.1, dash="4 2.5"))

    els.append(path(chrom_d, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Enhancer DNA element highlight
    els.append(rect(enh_x - 8.0, enh_y - 4.5, 16.0, 9.0, rx=3.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    # Activating transcription factor dimer bound at enhancer
    for k in range(max(1, min(3, n_tfs))):
        tx = enh_x + (k - 0.5 * (n_tfs - 1)) * 9.0
        els.append(circle(clamp(tx), enh_y + 9.5, 4.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="contour"))

    # Multi-subunit Mediator bridge (Tail-Middle-Head crescent connecting TF to Pol II)
    med_x = 58.0 if loop_dir >= 0 else 70.0
    els.append(ellipse(med_x, 62.0, 14.0, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(ellipse(med_x - 6.0 * loop_dir, 56.0, 6.2, 5.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(ellipse(med_x + 6.0 * loop_dir, 68.0, 6.2, 5.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))

    # RNA Pol II holoenzyme at core promoter
    els.append(ellipse(pol_x, pol_y, 12.0, 8.2, fill=sec["base"], stroke=sec["stroke"], sw=1.45, role="contour"))
    els.append(circle(pol_x + 5.0 * loop_dir, pol_y - 2.0, 3.0, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=0.95, role="detail"))

    # Promoter TSS arrow
    els.append(path(f"M {fmt(pol_x + 14 * loop_dir)} 92 L {fmt(pol_x + 14 * loop_dir)} 104 L {fmt(clamp(pol_x + 26 * loop_dir))} 104", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    if cohesin_ring:
        els.extend(cohesin_ring_el(58.0 if loop_dir >= 0 else 70.0, 92.0, 8.0, 5.5, p, sec))

    if nascent_rna:
        rx1 = pol_x + 10.0 * loop_dir
        rx2 = clamp(pol_x + 30.0 * loop_dir, 20.0, 108.0)
        els.append(path(wavy_rna_d(rx1, pol_y - 4.0, rx2, pol_y - 22.0, amp=2.8, waves=3.0), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
    return els


# --- 20. Super-Enhancer Cluster & BRD4/p300 Occupancy -----------------------
def arch_super_enhancer_cluster(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_const = int(sp.get("constituents", 4))
    disrupted = bool(sp.get("disrupted", False))
    mode = sp.get("mode", "condensate")  # condensate, rose_curve, linear_array
    seed = int(sp.get("seed", 1))
    v = int(sp.get("_v", 0))

    if mode == "rose_curve":
        # Hockey-stick ROSE super-enhancer rank plot (enhancer rank vs H3K27ac ChIP-seq signal)
        els.append(line(24.0, 96.0, 106.0, 96.0, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(24.0, 96.0, 24.0, 22.0, stroke=p["stroke"], sw=1.35, role="contour"))
        # Hockey-stick inflection curve tailored by seed/variant
        inf_x = 76.0 + (seed % 5) * 2.5
        top_x = clamp(96.0 + (seed % 4) * 2.2, 94.0, 104.0)
        curve_d = f"M 26 93 Q {fmt(inf_x - 14.0)} 91 {fmt(inf_x)} 74 Q {fmt(inf_x + 11.0)} 56 {fmt(top_x)} 24"
        els.append(path(curve_d, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Inflection threshold dashed line
        els.append(line(inf_x, 96.0, inf_x, 24.0, stroke=sec["stroke"], sw=1.15, role="detail", dash="3 2"))
        # Shaded super-enhancer call zone
        els.append(rect(inf_x, 24.0, 106.0 - inf_x, 72.0, fill=sec["tint"], stroke="none"))
        # Highlighted super-enhancer rank dots along steep arm
        for i in range(max(3, min(5, n_const))):
            u = i / max(1, n_const - 1)
            dx = inf_x + 2.0 + u * (top_x - inf_x - 2.0)
            dy = 72.0 - u * 46.0
            els.append(circle(dx, dy, 3.3, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        return els

    # Condensate or linear constituent super-enhancer cluster
    y_dna = 86.0
    if not disrupted and mode == "condensate":
        rx_c = 42.0 + (seed % 3) * 1.5
        ry_c = 32.0 + ((seed + v) % 3) * 2.0
        els.append(dashed_ellipse(64.0, 56.0, rx_c, ry_c, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, dash="4.5 2.5"))
    elif mode == "linear_array":
        # Linear stitched enhancer span bracket underneath DNA
        els.append(path(f"M 22 98 L 22 103 L 106 103 L 106 98", fill="none", stroke=p["shade"], sw=1.15, role="detail"))

    # Chromatin backbone with stitched constituent enhancers
    wave_y = 74.0 + (seed % 4) * 3.0 if mode == "condensate" else y_dna
    els.append(path(f"M 18 {fmt(y_dna)} Q 42 {fmt(wave_y)} 64 {fmt(y_dna)} Q 86 {fmt(wave_y)} 110 {fmt(y_dna)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    for i in range(max(3, min(5, n_const))):
        ex = 26.0 + i * (76.0 / max(1, n_const - 1))
        ey = y_dna - ((4.0 + (seed % 3) * 1.5) if i % 2 == 1 else 0.0)
        els.append(rect(ex - 6.5, ey - 4.0, 13.0, 8.0, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        # H3K27ac triangle peak above each constituent
        els.extend(ptm_badge(ex, ey - 11.0, "ac", p, r=3.1))
        # BRD4 double-bromodomain / p300 cluster
        by = 46.0 + (i % 2) * (6.0 + (seed % 3) * 2.0) - (14.0 if disrupted else 0.0)
        els.append(circle(ex - 2.6, clamp(by), 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(ex + 2.6, clamp(by), 3.6, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Central p300/CBP & MED1 hub
    if not disrupted:
        hub_rx = 14.0 + (seed % 4) * 2.0
        els.append(ellipse(64.0, 32.0 - (seed % 2) * 2.0, hub_rx, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        if seed >= 3:
            # Core regulatory circuit TF feedback arc
            els.append(path("M 42 32 Q 64 19 86 32", fill="none", stroke=sec["stroke"], sw=1.1, role="detail", dash="2.8 2"))
    else:
        # BET inhibitor JQ1 / PROTAC / 1,6-hexanediol dispersing BRD4 condensate
        els.append(polygon(regular_polygon_pts(64.0, 56.0 + (seed % 3) * 2.5, 7.2, 4 + (v % 3)), fill=sec["shade"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(54.0, 52.0, 34.0 - (v % 3) * 3.0, 32.0, sec["stroke"], sw=1.15, head=3.5, dash="2.5 2"))
        els.extend(arrow_seg(74.0, 52.0, 94.0 + (v % 3) * 3.0, 32.0, sec["stroke"], sw=1.15, head=3.5, dash="2.5 2"))
    return els


# --- 21. Pioneer Transcription Factor Engaging Nucleosomal DNA --------------
def arch_pioneer_tf_nucleosome(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "engage")  # engage, displace_h1, open_settler, scan
    tf_shape = sp.get("tf_shape", "winged")  # winged (FOXA1), pou_hmg (OCT4-SOX2), znf (KLF4/GATA3)
    side = int(sp.get("side", 0))  # -1 left gyre, 0 dyad, 1 right gyre

    cx, cy = 64.0, 74.0
    # Nucleosome core with wrapped DNA gyres
    els.append(path(f"M 18 {fmt(cy + 14)} Q 32 {fmt(cy + 10)} 42 {fmt(cy + 4)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(f"M 86 {fmt(cy + 4)} Q 96 {fmt(cy + 10)} 110 {fmt(cy + 14 if stage != 'open_settler' else cy - 6)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(ellipse(cx, cy, 23.0, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(cx, cy, 13.5, 9.5, fill=p["base"], stroke="none"))
    els.append(path(f"M 41 {fmt(cy - 5)} Q 64 {fmt(cy + 5)} 87 {fmt(cy - 5)}", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
    els.append(path(f"M 41 {fmt(cy + 4)} Q 64 {fmt(cy + 14)} 87 {fmt(cy + 4)}", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))

    # Partial motif highlight notch on nucleosomal DNA gyre
    tx = cx + side * 14.0
    els.append(rect(tx - 5.0, cy - 9.0, 10.0, 4.8, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))

    # Pioneer TF docked directly onto closed nucleosomal DNA
    if tf_shape == "winged":
        # Winged-helix FOXA1 (H1-mimicking butterfly wings)
        d_tf = (
            f"M {fmt(tx)} {fmt(cy - 10)} "
            f"C {fmt(tx - 16)} {fmt(cy - 22)} {fmt(tx - 16)} {fmt(cy - 44)} {fmt(tx - 4)} {fmt(cy - 36)} "
            f"Q {fmt(tx)} {fmt(cy - 46)} {fmt(tx + 4)} {fmt(cy - 36)} "
            f"C {fmt(tx + 16)} {fmt(cy - 44)} {fmt(tx + 16)} {fmt(cy - 22)} {fmt(tx)} {fmt(cy - 10)} Z"
        )
        els.append(path(d_tf, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(tx, cy - 26.0, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    elif tf_shape == "pou_hmg":
        # Heterodimer pioneer complex (e.g. OCT4 POU + SOX2 HMG wedge)
        els.append(ellipse(tx - 8.0, cy - 26.0, 8.5, 11.0, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(tx + 8.0, cy - 24.0, 8.5, 10.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    else:
        # Zinc-finger / GATA pioneer clamp
        els.append(rect(tx - 11.0, cy - 38.0, 22.0, 14.0, rx=5.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        for dx in (-6.0, 0.0, 6.0):
            els.append(rect(tx + dx - 2.2, cy - 24.0, 4.4, 12.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))

    if stage == "displace_h1":
        # Displaced H1 linker histone ejected to top-right
        els.append(polygon(regular_polygon_pts(98.0, 32.0, 6.8, 3, rot_deg=30.0), fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(78.0, 54.0, 92.0, 39.0, sec["stroke"], sw=1.2, head=3.6, dash="2.5 2"))
    elif stage == "open_settler":
        # Recruited non-pioneer settler TF binding newly exposed linker DNA
        els.append(polygon(regular_polygon_pts(98.0, 56.0, 7.2, 5, rot_deg=-90.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(78.0, 46.0, 91.0, 52.0, sec["stroke"], sw=1.15, head=3.4))
    elif stage == "scan":
        # Rotational scanning arc around nucleosome dyad
        els.append(path(f"M {fmt(cx - 24)} 40 Q {fmt(cx)} 22 {fmt(cx + 24)} 40", fill="none", stroke=sec["stroke"], sw=1.2, role="detail", dash="3 2"))
    return els


# --- 22. RNA Pol II Promoter-Proximal Pausing (NELF/DSIF) & P-TEFb Release --
def arch_pol2_promoter_pausing(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = sp.get("state", "paused")  # paused, release, premature_term, productive
    n_phos = int(sp.get("phos", 2))
    pos_shift = float(sp.get("shift", 0.0))

    y_dna = 82.0
    # DNA template with TSS bent arrow on left
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(f"M 24 {fmt(y_dna)} L 24 {fmt(y_dna - 15)} L 36 {fmt(y_dna - 15)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M 32 {fmt(y_dna - 18)} L 36 {fmt(y_dna - 15)} L 32 {fmt(y_dna - 12)}", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))

    # RNA Pol II core enzyme + CTD tail
    pol_x = (52.0 if state == "paused" else (74.0 if state == "productive" else 62.0)) + pos_shift
    els.append(ellipse(pol_x, y_dna - 10.0, 15.0, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(pol_x + 5.0, y_dna - 12.0, 3.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Flexible C-terminal domain (CTD) tail curving back with Ser5P/Ser2P badges
    ctd_x0, ctd_y0 = pol_x - 13.0, y_dna - 15.0
    ctd_x1, ctd_y1 = clamp(pol_x - 28.0, 20.0, 60.0), 42.0
    els.append(path(f"M {fmt(ctd_x0)} {fmt(ctd_y0)} Q {fmt(ctd_x0 - 10)} 56 {fmt(ctd_x1)} {fmt(ctd_y1)}", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    for k in range(max(1, min(3, n_phos))):
        u = (k + 1) / (max(1, min(3, n_phos)) + 1)
        px = ctd_x0 + u * (ctd_x1 - ctd_x0)
        py = ctd_y0 + u * (ctd_y1 - ctd_y0)
        els.extend(ptm_badge(px, py, "ph", sec if state != "paused" else p, r=3.1))

    # Nascent RNA emerging from Pol II exit channel
    rna_len = 16.0 if state == "paused" else 30.0
    els.append(path(wavy_rna_d(pol_x - 4.0, y_dna - 20.0, clamp(pol_x - rna_len, 20.0, 106.0), clamp(y_dna - 20.0 - rna_len * 0.6, 22.0, 56.0), amp=2.3, waves=2.5), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))

    if state == "paused":
        # NELF (front brake) + DSIF (top clamp) + +1 nucleosome barrier
        els.append(rect(pol_x + 12.0, y_dna - 19.0, 9.0, 14.0, rx=2.8, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))  # NELF
        els.append(ellipse(pol_x + 4.0, y_dna - 24.0, 9.0, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))  # DSIF
        els.extend(nucleosome_mini(98.0, y_dna - 4.0, 9.5, 7.2, p, sec, show_gyres=1))
        els.extend(arrow_seg(pol_x + 2.0, 96.0, pol_x + 18.0, 96.0, sec["stroke"], sw=1.25, head=4.0, inhib=True))
    elif state == "release":
        # P-TEFb (CDK9/CycT1) docking & phosphorylating -> NELF evicted upward
        els.append(ellipse(pol_x + 10.0, 34.0, 13.0, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))  # P-TEFb
        els.extend(arrow_seg(pol_x + 6.0, 43.0, pol_x - 4.0, 56.0, sec["stroke"], sw=1.25, head=3.6))
        # Evicted NELF flying away
        els.append(rect(92.0, 26.0, 8.5, 11.5, rx=2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.extend(arrow_seg(pol_x + 18.0, 58.0, 90.0, 38.0, sec["stroke"], sw=1.15, head=3.4, dash="2.5 2"))
        els.extend(arrow_seg(pol_x + 10.0, 96.0, 104.0, 96.0, p["stroke"], sw=1.35, head=4.2))
    elif state == "premature_term":
        # Integrator complex cleaving nascent RNA for premature termination
        els.append(polygon(regular_polygon_pts(pol_x - 12.0, 36.0, 9.5, 6), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(pol_x - 10.0, 46.0, pol_x - 10.0, 54.0, sec["stroke"], sw=1.25, head=3.4))
        els.append(line(pol_x - 18.0, 50.0, pol_x - 2.0, 58.0, stroke=sec["stroke"], sw=1.3, role="contour"))
    else:
        # Productive elongation with PAF1C + SPT6 + H3K36me3 deposition behind Pol II
        els.append(ellipse(pol_x - 4.0, y_dna - 24.0, 10.5, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(nucleosome_mini(36.0, y_dna - 3.0, 9.0, 6.8, p, sec, show_gyres=1))
        els.extend(ptm_badge(36.0, y_dna - 15.0, "me3", sec, r=3.0))
        els.extend(arrow_seg(pol_x + 14.0, 96.0, 108.0, 96.0, sec["stroke"], sw=1.4, head=4.2))
    return els


# --- 23. Bidirectional eRNA Transcription & Divergent Promoter Bubble -------
def arch_bidirectional_erna_bubble(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    asym = float(sp.get("asym", 0.0))
    exosome = bool(sp.get("exosome", False))
    n_tf = int(sp.get("tfs", 2))
    show_nucs = bool(sp.get("nucs", True))

    y_mid = 76.0
    # DNA duplex opening into central transcription bubble
    els.append(path(f"M 18 {fmt(y_mid - 2.5)} L 36 {fmt(y_mid - 2.5)} Q 64 {fmt(y_mid - 16)} 92 {fmt(y_mid - 2.5)} L 110 {fmt(y_mid - 2.5)}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(f"M 18 {fmt(y_mid + 2.5)} L 36 {fmt(y_mid + 2.5)} Q 64 {fmt(y_mid + 16)} 92 {fmt(y_mid + 2.5)} L 110 {fmt(y_mid + 2.5)}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(f"M 36 {fmt(y_mid - 2.5)} Q 64 {fmt(y_mid - 15)} 92 {fmt(y_mid - 2.5)} Q 64 {fmt(y_mid + 15)} 36 {fmt(y_mid - 2.5)} Z", fill=p["tint"], stroke="none"))

    # Back-to-back divergent RNA Pol II complexes moving left (antisense/eRNA-) and right (sense/eRNA+)
    els.append(ellipse(48.0, y_mid - 8.0, 9.5, 6.8, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(80.0, y_mid + 8.0, 9.5, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Divergent wavy eRNA transcripts
    left_len = 24.0 - asym * 6.0
    right_len = 24.0 + asym * 6.0
    els.append(path(wavy_rna_d(46.0, y_mid - 16.0, clamp(46.0 - left_len, 18.0, 50.0), 30.0, amp=2.6, waves=3.0), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(path(wavy_rna_d(82.0, y_mid - 14.0, clamp(82.0 + right_len, 78.0, 110.0), 30.0, amp=2.6, waves=3.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Divergent direction arrows above bubble
    els.extend(arrow_seg(58.0, 32.0, 36.0, 32.0, sec["stroke"], sw=1.25, head=3.6))
    els.extend(arrow_seg(70.0, 32.0, 92.0, 32.0, p["stroke"], sw=1.25, head=3.6))

    # Central enhancer TF motifs
    for k in range(max(1, min(3, n_tf))):
        tx = 64.0 + (k - 0.5 * (n_tf - 1)) * 9.0
        els.append(circle(tx, y_mid, 3.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))

    if show_nucs:
        els.extend(nucleosome_mini(25.0, y_mid, 7.2, 5.2, p, sec, show_gyres=1))
        els.extend(nucleosome_mini(103.0, y_mid, 7.2, 5.2, p, sec, show_gyres=1))
    if exosome:
        # Nuclear RNA exosome barrel degrading upstream antisense eRNA
        els.append(rect(18.0, 20.0, 12.0, 14.0, rx=3.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


# --- 24. R-Loop DNA:RNA Hybrid & RNase H / Helicase Resolution --------------
def arch_rloop_hybrid_resolution(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "canonical")  # canonical, rnase_h, helicase, aid_damage, collision
    loop_h = float(sp.get("loop_h", 26.0))
    n_rungs = int(sp.get("rungs", 7))

    y_mid = 72.0
    # Left & right flanking B-DNA duplexes
    els.extend(bdna_helix(18.0, y_mid, 36.0, y_mid, 4.2, 1.0, p, n_rungs=3, sw=1.35))
    els.extend(bdna_helix(92.0, y_mid, 110.0, y_mid, 4.2, 1.0, p, n_rungs=3, sw=1.35))

    # Displaced non-template ssDNA looping UPWARD as a clean single-stranded arc
    els.append(path(f"M 36 {fmt(y_mid - 3)} C 44 {fmt(y_mid - loop_h - 14)} 84 {fmt(y_mid - loop_h - 14)} 92 {fmt(y_mid - 3)}", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Template DNA bottom strand
    els.append(path(f"M 36 {fmt(y_mid + 3)} Q 64 {fmt(y_mid + 12)} 92 {fmt(y_mid + 3)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Hybridized nascent RNA strand base-paired to template DNA (thick accent strand + tail)
    els.append(path(f"M 38 {fmt(y_mid - 2)} Q 64 {fmt(y_mid + 6)} 90 {fmt(y_mid - 2)}", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
    # Free 5' RNA tail emerging to the left
    els.append(path(wavy_rna_d(38.0, y_mid - 2.0, 22.0, 96.0, amp=2.4, waves=2.5), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))

    # Batched DNA:RNA Watson-Crick base-pair rungs inside the hybrid
    rung_cmds: List[str] = []
    for i in range(max(4, min(10, n_rungs))):
        u = (i + 0.5) / max(4, min(10, n_rungs))
        rx = 39.0 + u * 50.0
        bulge = 4.0 * u * (1.0 - u)
        y_rna = (y_mid - 2.0) + bulge * 8.0
        y_dna = (y_mid + 3.0) + bulge * 9.0
        rung_cmds.append(f"M {fmt(rx)} {fmt(y_rna)} L {fmt(rx)} {fmt(y_dna)}")
    els.append(path(" ".join(rung_cmds), fill="none", stroke=sec["shade"], sw=1.05, role="detail"))

    if mode == "rnase_h":
        # RNase H1/H2 nuclease cleaving RNA strand of DNA:RNA hybrid
        els.append(ellipse(64.0, 96.0, 14.0, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64.0, 87.0, 64.0, 79.0, sec["stroke"], sw=1.25, head=3.5))
        els.append(line(59.0, 74.0, 69.0, 80.0, stroke=sec["stroke"], sw=1.3, role="contour"))
    elif mode == "helicase":
        # Senataxin (SETX) / DHX9 ring helicase unwinding RNA off template
        els.append(polygon(regular_polygon_pts(86.0, 56.0, 8.5, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(80.0, 56.0, 58.0, 56.0, sec["stroke"], sw=1.25, head=3.6))
    elif mode == "aid_damage":
        # AID cytosine deamination / DSB lightning wedge hitting exposed displaced ssDNA
        els.append(polygon([(62, 22), (70, 22), (65, 32), (72, 32), (59, 46), (63, 34), (57, 34)], fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    elif mode == "collision":
        # Head-on replisome colliding with Pol II R-loop
        els.append(ellipse(94.0, y_mid - 14.0, 9.5, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(84.0, y_mid - 14.0, 68.0, y_mid - 14.0, sec["stroke"], sw=1.35, head=4.0))
        els.extend(ptm_badge(64.0, y_mid - 14.0, "ph", sec, r=4.2))
    else:
        # Trailing RNA Pol II at right edge of R-loop
        els.append(ellipse(90.0, y_mid - 11.0, 9.5, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
    return els


# --- 25. G-Quadruplex (G4) Stacked Hoogsteen G-Tetrad Structures ------------
def arch_g_quadruplex_tetrad(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_tiers = int(sp.get("tiers", 3))  # 2, 3, or 4 stacked G-quartets
    topo = sp.get("topo", "parallel")  # parallel, antiparallel, hybrid, ligand, helicase
    cation = bool(sp.get("cation", True))
    skew = float(sp.get("skew", 8.0))

    # Tier y positions
    y_top, y_bot = 36.0, 90.0
    tier_ys = [y_top + i * ((y_bot - y_top) / max(1, n_tiers - 1)) for i in range(n_tiers)]
    w = 24.0
    h = 9.0

    # Vertical 4 G-tract phosphate columns connecting stacked guanines
    corners = [(-w + skew, -h), (w + skew, -h), (w - skew, h), (-w - skew, h)]
    col_cmds: List[str] = []
    for dx, dy in corners:
        col_cmds.append(f"M {fmt(64.0 + dx)} {fmt(tier_ys[0] + dy)} L {fmt(64.0 + dx)} {fmt(tier_ys[-1] + dy)}")
    els.append(path(" ".join(col_cmds), fill="none", stroke=p["shade"], sw=1.35, role="contour"))

    # Stacked planar Hoogsteen G-tetrad parallelograms (bottom to top)
    for idx, ty in enumerate(reversed(tier_ys)):
        pts = [(64.0 + dx, ty + dy) for dx, dy in corners]
        els.append(polygon(pts, fill=p["tint"] if idx % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # 4 guanine vertices as crisp small circles
        for gx, gy in pts:
            els.append(circle(gx, gy, 2.7, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # Central coordinating K+ / Na+ cation sphere between quartets
        if cation and idx < n_tiers - 1:
            els.append(circle(64.0, ty - 0.5 * (tier_ys[1] - tier_ys[0]), 4.0, fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))

    # Connecting backbone loops distinguishing topology
    if topo == "parallel":
        # Propeller side loops running from bottom of one column to top of next
        els.append(path(f"M {fmt(64 - w - skew)} {fmt(y_bot + h)} C 20 {fmt(y_bot)} 20 {fmt(y_top)} {fmt(64 - w + skew)} {fmt(y_top - h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M {fmt(64 + w - skew)} {fmt(y_bot + h)} C 108 {fmt(y_bot)} 108 {fmt(y_top)} {fmt(64 + w + skew)} {fmt(y_top - h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    elif topo == "antiparallel":
        # Lateral edgewise & diagonal top/bottom arches
        els.append(path(f"M {fmt(64 - w + skew)} {fmt(y_top - h)} Q 64 16 {fmt(64 + w + skew)} {fmt(y_top - h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M {fmt(64 - w - skew)} {fmt(y_bot + h)} Q 64 111 {fmt(64 + w - skew)} {fmt(y_bot + h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    elif topo == "hybrid":
        # 3+1 Hybrid: one propeller loop + two lateral loops
        els.append(path(f"M {fmt(64 - w - skew)} {fmt(y_bot + h)} C 20 {fmt(y_bot)} 20 {fmt(y_top)} {fmt(64 - w + skew)} {fmt(y_top - h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M {fmt(64 - w + skew)} {fmt(y_top - h)} Q 64 17 {fmt(64 + w + skew)} {fmt(y_top - h)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M {fmt(64 + w - skew)} {fmt(y_bot + h)} Q 78 109 {fmt(64 - w - skew)} {fmt(y_bot + h)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    elif topo == "ligand":
        # Planar G4-stabilizing small-molecule ligand (e.g. pyridostatin/TMPyP4) end-stacking on top quartet
        l_pts = [(64.0 + dx * 0.78, y_top - 14.0 + dy * 0.72) for dx, dy in corners]
        els.append(polygon(l_pts, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(path(f"M {fmt(64 + w - skew)} {fmt(y_bot + h)} C 108 {fmt(y_bot)} 108 {fmt(y_top)} {fmt(64 + w + skew)} {fmt(y_top - h)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        # BLM / WRN / DHX36 G4-resolving helicase pulling 3' strand out
        els.append(polygon(regular_polygon_pts(98.0, 32.0, 9.0, 6), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(84.0, 36.0, 95.0, 33.0, sec["stroke"], sw=1.25, head=3.5))
        els.append(path(f"M {fmt(64 + w + skew)} {fmt(y_top - h)} Q 88 26 108 22", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    return els


# --- 26. i-Motif Intercalated C:C+ Tetraplex --------------------------------
def arch_i_motif_tetraplex(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_pairs = int(sp.get("pairs", 6))  # intercalated C:C+ base pairs
    mode = sp.get("mode", "canonical")  # canonical, acid_shift, paired_g4, protein_bound
    width = float(sp.get("width", 18.0))

    cx = 49.0 if mode in ("paired_g4", "protein_bound") else 64.0
    y_top, y_bot = 32.0, 94.0
    # Four parallel-intercalated C-rich backbone rails (2 outer + 2 inner zipped)
    els.append(line(cx - width, y_top, cx - width, y_bot, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(line(cx + width, y_top, cx + width, y_bot, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(line(cx - width * 0.42, y_top + 4.0, cx - width * 0.42, y_bot - 4.0, stroke=sec["stroke"], sw=1.45, role="contour"))
    els.append(line(cx + width * 0.42, y_top + 4.0, cx + width * 0.42, y_bot - 4.0, stroke=sec["stroke"], sw=1.45, role="contour"))

    # Alternating intercalated C:C+ hemiprotonated rungs (outer pair, inner pair, outer pair...)
    for i in range(max(4, min(8, n_pairs))):
        ry = y_top + 6.0 + i * ((y_bot - y_top - 12.0) / max(1, n_pairs - 1))
        if i % 2 == 0:
            els.append(line(cx - width, ry, cx + width, ry, stroke=p["shade"], sw=1.25, role="detail"))
            els.append(circle(cx, ry, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))  # H+ bridge
        else:
            els.append(line(cx - width * 0.42, ry, cx + width * 0.42, ry, stroke=sec["shade"], sw=1.25, role="detail"))
            els.append(circle(cx, ry, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.85, role="detail"))

    # Top and bottom connecting loop hairpins
    els.append(path(f"M {fmt(cx - width)} {fmt(y_top)} Q {fmt(cx)} 17 {fmt(cx + width * 0.42)} {fmt(y_top + 4)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(cx - width * 0.42)} {fmt(y_top + 4)} Q {fmt(cx)} 21 {fmt(cx + width)} {fmt(y_top)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(cx - width)} {fmt(y_bot)} Q {fmt(cx)} 110 {fmt(cx - width * 0.42)} {fmt(y_bot - 4)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(cx + width * 0.42)} {fmt(y_bot - 4)} Q {fmt(cx)} 110 {fmt(cx + width)} {fmt(y_bot)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))

    if mode == "acid_shift":
        # H+ protonation trigger badges flanking i-motif
        for hx, hy in ((28.0, 46.0), (28.0, 74.0), (100.0, 60.0)):
            els.append(circle(hx, hy, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
            els.append(line(hx - 2.4, hy, hx + 2.4, hy, stroke=sec["stroke"], sw=1.0, role="detail"))
            els.append(line(hx, hy - 2.4, hx, hy + 2.4, stroke=sec["stroke"], sw=1.0, role="detail"))
    elif mode == "paired_g4":
        # Complementary G4 mini-stack on opposite strand to the right
        els.append(rect(82.0, 48.0, 16.0, 30.0, rx=3.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(line(84.0, 56.0, 96.0, 56.0, stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(84.0, 63.0, 96.0, 63.0, stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(84.0, 70.0, 96.0, 70.0, stroke=sec["stroke"], sw=1.1, role="detail"))
    elif mode == "protein_bound":
        # hnRNP LL / iMab recognition domain docked on lateral loop
        els.append(ellipse(88.0, 64.0, 11.0, 15.0, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    return els


# --- 27. Left-Handed Z-DNA Zig-Zag Duplex & B-to-Z Junction ----------------
def arch_zdna_lefthanded_junction(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "bz_junction")  # bz_junction, pure_zdna, zalpha_bound, supercoil
    turns_z = float(sp.get("turns", 2.5))
    zigzag = float(sp.get("zigzag", 0.34))
    orient = sp.get("orient", "horizontal")  # horizontal, vertical

    if orient == "vertical":
        if mode == "pure_zdna":
            els.extend(bdna_helix(64.0, 20.0, 64.0, 108.0, 12.0, turns_z, sec, left_handed=True, zigzag=zigzag, n_rungs=12, sw=1.55))
            # Alternating syn-purine / anti-pyrimidine zig-zag phosphate nodes + left-handed twist indicator
            for k in range(4):
                ny = 30.0 + k * 22.0
                nx = 52.0 if k % 2 == 0 else 76.0
                els.append(circle(nx, ny, 2.7, fill=p["base"] if k % 2 == 0 else sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(path("M 86 52 C 96 58 96 70 86 76", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(path("M 89 72 L 86 76 L 91 77", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        else:
            # Top B-DNA transitioning through B-Z junction into bottom left-handed Z-DNA
            els.extend(bdna_helix(64.0, 18.0, 64.0, 58.0, 11.5, 1.4, p, left_handed=False, n_rungs=6, sw=1.45))
            els.extend(bdna_helix(64.0, 66.0, 64.0, 108.0, 9.0, turns_z * 0.7, sec, left_handed=True, zigzag=zigzag, n_rungs=7, sw=1.5))
            # Flipped-out extruded A/T base pair at B-Z junction
            els.append(line(52.0, 62.0, 36.0, 62.0, stroke=sec["stroke"], sw=1.3, role="contour"))
            els.append(polygon(regular_polygon_pts(32.0, 62.0, 4.2, 5), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.append(line(76.0, 62.0, 92.0, 62.0, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(polygon(regular_polygon_pts(96.0, 62.0, 4.2, 6), fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        if mode == "pure_zdna":
            els.extend(bdna_helix(20.0, 64.0, 108.0, 64.0, 12.0, turns_z, sec, left_handed=True, zigzag=zigzag, n_rungs=12, sw=1.55))
            # Alternating syn-purine / anti-pyrimidine zig-zag phosphate nodes + left-handed twist indicator
            for k in range(4):
                nx = 30.0 + k * 22.0
                ny = 52.0 if k % 2 == 0 else 76.0
                els.append(circle(nx, ny, 2.7, fill=p["base"] if k % 2 == 0 else sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(path("M 52 40 C 58 30 70 30 76 40", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(path("M 72 37 L 76 40 L 77 35", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        else:
            # Horizontal B-DNA (left) -> B-Z junction (center) -> left-handed Z-DNA (right)
            els.extend(bdna_helix(18.0, 64.0, 56.0, 64.0, 11.5, 1.4, p, left_handed=False, n_rungs=6, sw=1.45))
            els.extend(bdna_helix(66.0, 64.0, 110.0, 64.0, 9.0, turns_z * 0.7, sec, left_handed=True, zigzag=zigzag, n_rungs=7, sw=1.5))
            # Extruded flipped-out bases at B-Z junction
            els.append(line(61.0, 54.0, 61.0, 36.0, stroke=sec["stroke"], sw=1.3, role="contour"))
            els.append(polygon(regular_polygon_pts(61.0, 32.0, 4.4, 5), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.append(line(61.0, 74.0, 61.0, 92.0, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(polygon(regular_polygon_pts(61.0, 96.0, 4.4, 6), fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    if mode == "zalpha_bound":
        # Zalpha winged-helix domain (ADAR1 / ZBP1) recognizing zig-zag Z-DNA backbone
        els.append(ellipse(88.0, 34.0, 14.0, 9.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(88.0, 44.0, 88.0, 53.0, sec["stroke"], sw=1.2, head=3.4))
    elif mode == "supercoil":
        # Negative supercoiling torque curved arrows driving B->Z transition
        els.append(path("M 26 36 C 36 24 54 24 62 36", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(path("M 58 34 L 62 36 L 61 31", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    return els


# --- 28. Cruciform Inverted-Repeat Hairpin & Holliday-Like Extrusion --------
def arch_cruciform_hairpin_dna(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cruciform")  # cruciform, single_hairpin, resolvase, asymmetric
    stem_h = float(sp.get("stem_h", 26.0))
    n_rungs = int(sp.get("rungs", 5))
    asym = float(sp.get("asym", 0.0))

    cy = 78.0 if mode == "single_hairpin" else 64.0
    # Flanking horizontal B-DNA arms (left and right)
    els.extend(bdna_helix(18.0, cy, 52.0, cy, 4.5, 1.2, p, n_rungs=4, sw=1.4))
    els.extend(bdna_helix(76.0, cy, 110.0, cy, 4.5, 1.2, p, n_rungs=4, sw=1.4))

    # Top hairpin stem-loop extruded from inverted repeat
    top_y = clamp(cy - 8.0 - stem_h, 22.0, 56.0)
    els.append(
        path(
            f"M 56 {fmt(cy - 4)} L 56 {fmt(top_y + 7)} C 56 {fmt(top_y - 6)} 72 {fmt(top_y - 6)} 72 {fmt(top_y + 7)} L 72 {fmt(cy - 4)}",
            fill=sec["tint"],
            stroke=sec["stroke"],
            sw=1.5,
            role="contour",
        )
    )
    # Stem base-pair rungs (top)
    t_cmds: List[str] = []
    for i in range(max(3, min(7, n_rungs))):
        ry = (cy - 7.0) - i * ((cy - 14.0 - top_y) / max(1, n_rungs - 1))
        t_cmds.append(f"M 57 {fmt(ry)} L 71 {fmt(ry)}")
    els.append(path(" ".join(t_cmds), fill="none", stroke=sec["shade"], sw=1.05, role="detail"))

    if mode != "single_hairpin":
        # Bottom complementary hairpin stem-loop (full 4-way cruciform)
        bot_h = clamp(stem_h + asym * 8.0, 16.0, 34.0)
        bot_y = clamp(cy + 8.0 + bot_h, 82.0, 106.0)
        els.append(
            path(
                f"M 56 {fmt(cy + 4)} L 56 {fmt(bot_y - 7)} C 56 {fmt(bot_y + 6)} 72 {fmt(bot_y + 6)} 72 {fmt(bot_y - 7)} L 72 {fmt(cy + 4)}",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        b_cmds: List[str] = []
        for i in range(max(3, min(7, n_rungs))):
            ry = (cy + 7.0) + i * ((bot_y - 14.0 - cy) / max(1, n_rungs - 1))
            b_cmds.append(f"M 57 {fmt(ry)} L 71 {fmt(ry)}")
        els.append(path(" ".join(b_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    else:
        # Unpaired complementary lower strand bowed gently beneath junction
        els.append(path(f"M 52 {fmt(cy + 4.5)} Q 64 {fmt(cy + 13.0)} 76 {fmt(cy + 4.5)}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))

    # Central 4-way junction core diamond
    els.append(polygon(regular_polygon_pts(64.0, cy, 5.2, 4), fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.15, role="detail"))

    if mode == "resolvase":
        # Structure-specific endonuclease (GEN1 / MUS81) cleavage arrows across junction
        els.extend(arrow_seg(46.0, 46.0, 58.0, 58.0, sec["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(82.0, 82.0, 70.0, 70.0, sec["stroke"], sw=1.25, head=3.5))
    return els


# --- 29. H-DNA Intramolecular Triplex & Slipped-Strand DNA Repeat Loop ------
def arch_hdna_triplex_slipped(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "hdna")  # hdna, slipped_loop, sticky_dna, triplex_oligo
    n_rungs = int(sp.get("rungs", 6))
    loop_size = float(sp.get("loop_size", 20.0))

    if mode == "slipped_loop":
        # Trinucleotide repeat slipped-strand DNA (CAG / CGG / GAA) bulging out of duplex
        y_mid = 76.0
        els.extend(bdna_helix(18.0, y_mid, 46.0, y_mid, 4.5, 1.1, p, n_rungs=4, sw=1.4))
        els.extend(bdna_helix(82.0, y_mid, 110.0, y_mid, 4.5, 1.1, p, n_rungs=4, sw=1.4))
        # Continuous template bottom strand
        els.append(line(46.0, y_mid + 3.5, 82.0, y_mid + 3.5, stroke=p["stroke"], sw=1.5, role="contour"))
        # Slipped repeat hairpin bulging upward with mismatched bulge bumps
        top_y = clamp(y_mid - 16.0 - loop_size, 22.0, 48.0)
        d_slip = (
            f"M 46 {fmt(y_mid - 3.5)} L 56 {fmt(y_mid - 3.5)} "
            f"C 52 {fmt(y_mid - 18)} 52 {fmt(top_y + 10)} 56 {fmt(top_y + 4)} "
            f"C 58 {fmt(top_y - 6)} 70 {fmt(top_y - 6)} 72 {fmt(top_y + 4)} "
            f"C 76 {fmt(top_y + 10)} 76 {fmt(y_mid - 18)} 72 {fmt(y_mid - 3.5)} L 82 {fmt(y_mid - 3.5)}"
        )
        els.append(path(d_slip, fill=sec["tint"], stroke=sec["stroke"], sw=1.5, role="contour"))
        # Repeat unit beads inside slipped stem
        for i in range(max(3, min(6, n_rungs))):
            ry = (y_mid - 10.0) - i * ((y_mid - 18.0 - top_y) / max(1, n_rungs - 1))
            els.append(line(56.0, ry, 72.0, ry, stroke=sec["shade"], sw=1.0, role="detail"))
            if i % 2 == 1:
                els.append(circle(64.0, ry, 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.85, role="detail"))  # A-A mismatch
    else:
        # H-DNA intramolecular triplex: Hoogsteen third strand folded back into major groove
        y_mid = 68.0
        # Left B-DNA duplex leading into triplex stem
        els.extend(bdna_helix(18.0, y_mid, 52.0, y_mid, 5.5, 1.3, p, n_rungs=5, sw=1.45))
        # Triplex triple-rail core (two Watson-Crick + third Hoogsteen strand)
        els.append(line(52.0, y_mid - 5.0, 92.0, y_mid - 5.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(52.0, y_mid + 5.0, 92.0, y_mid + 5.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(52.0, y_mid - 12.0, 92.0, y_mid - 12.0, stroke=sec["stroke"], sw=1.55, role="contour"))
        # Fold-back hairpin turn on right connecting strand into Hoogsteen groove
        els.append(path(f"M 92 {fmt(y_mid - 5)} C 106 {fmt(y_mid - 5)} 106 {fmt(y_mid - 12)} 92 {fmt(y_mid - 12)}", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
        # Unpaired single-stranded complement looping underneath
        els.append(path(f"M 52 {fmt(y_mid + 5)} C 62 {fmt(clamp(y_mid + 12 + loop_size))} 96 {fmt(clamp(y_mid + 12 + loop_size))} 106 {fmt(y_mid + 4)}", fill=p["tint"], stroke=p["shade"], sw=1.35, role="contour"))
        # Hoogsteen dotted triple-bond + Watson-Crick solid rungs
        wc_cmds: List[str] = []
        hg_cmds: List[str] = []
        for i in range(max(4, min(7, n_rungs))):
            rx = 56.0 + i * (32.0 / max(1, n_rungs - 1))
            wc_cmds.append(f"M {fmt(rx)} {fmt(y_mid - 5)} L {fmt(rx)} {fmt(y_mid + 5)}")
            hg_cmds.append(f"M {fmt(rx)} {fmt(y_mid - 12)} L {fmt(rx)} {fmt(y_mid - 5)}")
        els.append(path(" ".join(wc_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path(" ".join(hg_cmds), fill="none", stroke=sec["stroke"], sw=1.05, role="detail", dash="1.5 1.5"))
        if mode == "triplex_oligo":
            # Exogenous TFO (triplex-forming oligonucleotide) docking badge
            els.extend(arrow_seg(72.0, 32.0, 72.0, 50.0, sec["stroke"], sw=1.25, head=3.6))
            els.append(rect(56.0, 22.0, 32.0, 8.0, rx=3.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    return els


# --- 30. Telomere T-Loop / D-Loop & Shelterin Cap ---------------------------
def arch_telomere_tloop_shelterin(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "tloop")  # tloop, shelterin_detail, uncapped_ddr, alt_recomb
    loop_r = float(sp.get("loop_r", 24.0))
    n_trf = int(sp.get("trf", 3))

    if mode == "uncapped_ddr":
        # Linear critically short uncapped telomere triggering ATM/ATR DDR foci
        v = int(sp.get("_v", 0))
        end_x = 76.0 + (v % 3) * 4.0
        els.extend(bdna_helix(18.0, 68.0, end_x, 68.0, 5.5, 1.9 + (v % 3) * 0.25, p, n_rungs=7 + (v % 3), sw=1.45))
        # Exposed 3' G-overhang single strand (varies across TRF2 loss / POT1-RPA / Hayflick / 8-oxoG)
        ov_amp = 6.0 + (v % 4) * 2.5
        els.append(path(f"M {fmt(end_x)} 64 Q {fmt(end_x + 12)} {fmt(64 - ov_amp)} 108 64", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        # DNA damage focus rings (gammaH2AX / 53BP1 TIF)
        fx = clamp(end_x + 12.0, 82.0, 95.0)
        els.append(dashed_ellipse(fx, 64.0, 15.0 + (v % 3) * 1.5, 16.0 + (v % 2) * 2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, dash="3 2"))
        els.extend(ptm_badge(fx, 38.0, "ph", sec, r=4.6))
        els.extend(arrow_seg(fx, 44.0, fx, 54.0, sec["stroke"], sw=1.25, head=3.5))
        # Variant-specific DDR hallmark below telomere end
        if v % 5 == 1:
            # TRF2 loss end-to-end NHEJ fusion threat bracket
            els.append(rect(fx - 7.0, 84.0, 14.0, 7.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        elif v % 5 == 2:
            # POT1 loss RPA beads coating ssDNA overhang
            for rbx in (end_x + 7.0, end_x + 15.0, end_x + 23.0):
                els.append(circle(clamp(rbx, 76.0, 106.0), 64.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        elif v % 5 == 3:
            # Hayflick senescence p53/p21 downstream signaling bar
            els.extend(arrow_seg(fx, 82.0, fx, 95.0, p["stroke"], sw=1.2, head=3.4))
        elif v % 5 == 4:
            # Oxidative 8-oxoG lesion diamond along G-rich repeat
            els.append(polygon(regular_polygon_pts(end_x - 10.0, 86.0, 4.4, 4), fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))
        return els

    # Canonical Lasso T-loop: horizontal dsDNA telomere stem on left invading into circular T-loop on right
    lx_c, ly_c = 76.0, 60.0
    # Stem dsDNA entering from left
    els.append(line(18.0, 78.0, 54.0, 78.0, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(line(18.0, 84.0, 54.0, 84.0, stroke=p["shade"], sw=1.45, role="contour"))
    # Outer T-loop duplex lasso circle
    els.append(circle(lx_c, ly_c, loop_r, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(circle(lx_c, ly_c, loop_r - 5.2, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="detail"))

    # D-loop invasion bubble at stem-loop junction (3' G-overhang invading duplex)
    jx, jy = lx_c - loop_r * 0.72, ly_c + loop_r * 0.65
    els.append(ellipse(jx, jy, 11.0, 6.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour", transform=f"rotate(-30 {fmt(jx)} {fmt(jy)})"))
    # Invading 3' strand inside D-loop
    els.append(path(f"M {fmt(jx - 8)} {fmt(jy + 3)} Q {fmt(jx)} {fmt(jy - 2)} {fmt(jx + 9)} {fmt(jy - 4)}", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))

    # Shelterin complex subunits (TRF1, TRF2, RAP1, TIN2, TPP1, POT1)
    if mode == "shelterin_detail":
        # Show all 6 shelterin subunits bridged around D-loop
        sub_coords = [
            (32.0, 72.0, 5.2, p["base"]),   # TRF1
            (46.0, 68.0, 5.4, sec["base"]), # TRF2
            (46.0, 55.0, 4.2, sec["tint"]), # RAP1
            (58.0, 58.0, 4.5, p["shade"]),  # TIN2
            (66.0, 64.0, 4.2, p["tint"]),   # TPP1
            (jx + 2.0, jy + 10.0, 5.0, sec["shade"]),  # POT1 on ssDNA
        ]
        for sx, sy, sr, col in sub_coords:
            els.append(circle(sx, sy, sr, fill=col, stroke=p["stroke"], sw=1.05, role="contour"))
    else:
        # TRF2 dimers positioned along T-loop + POT1 cap on D-loop
        for i in range(max(2, min(4, n_trf))):
            ang = math.radians(-110.0 + i * 75.0)
            tx = clamp(lx_c + (loop_r - 2.5) * math.cos(ang))
            ty = clamp(ly_c + (loop_r - 2.5) * math.sin(ang))
            els.append(rect(tx - 4.2, ty - 4.2, 8.4, 8.4, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="contour"))
        els.append(circle(jx, jy + 9.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))  # POT1

    if mode == "alt_recomb":
        # Extrachromosomal C-circle (ALT pathway hallmark) floating top-left
        els.append(circle(32.0, 34.0, 11.0, fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(dashed_ellipse(32.0, 34.0, 7.2, 7.2, fill="none", stroke=p["shade"], sw=1.05, dash="3 2"))
    return els


# --- 31. Telomerase RNP (TERT + TERC Template) 3' Extension -----------------
def arch_telomerase_rnp_extension(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "elongate")  # align, elongate, translocate, dyskerin
    n_added = int(sp.get("added", 4))
    shift = float(sp.get("shift", 0.0))

    # TERT catalytic reverse transcriptase (classic right-hand palm/fingers/thumb crescent shell)
    tert_d = (
        "M 30 56 C 24 24 88 20 96 48 C 102 68 92 92 70 96 "
        "C 56 98 46 92 48 82 C 58 84 78 82 80 62 C 82 44 50 42 44 56 Z"
    )
    els.append(path(tert_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Catalytic active-site lobe inside palm
    els.append(ellipse(76.0, 46.0, 10.0, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # TERC RNA subunit (template region + pseudoknot + H/ACA hairpin)
    els.append(path("M 38 42 Q 56 32 72 48 L 78 66 L 42 66", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
    # TERC pseudoknot loop at top-left
    els.append(circle(38.0, 34.0, 7.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))

    # Incoming 3' telomeric G-strand DNA entering active site from left and pairing with TERC template
    y_dna = 74.0
    els.append(line(18.0, y_dna, 74.0 + shift, y_dna, stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(line(18.0, y_dna + 7.0, 44.0, y_dna + 7.0, stroke=p["shade"], sw=1.4, role="contour"))  # shorter C-strand

    # Hybrid DNA:TERC template base-pair rungs inside catalytic cleft
    r_cmds: List[str] = []
    for i in range(max(3, min(6, n_added))):
        rx = 46.0 + i * 5.8
        r_cmds.append(f"M {fmt(rx)} 66 L {fmt(rx)} {fmt(y_dna)}")
    els.append(path(" ".join(r_cmds), fill="none", stroke=sec["shade"], sw=1.1, role="detail"))

    # Incoming dNTP nucleotide beads being added to 3' end
    if stage == "elongate":
        els.extend(arrow_seg(98.0, 74.0, 82.0, 74.0, sec["stroke"], sw=1.3, head=3.8))
        els.append(circle(103.0, 74.0, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
    elif stage == "translocate":
        # Translocation reset curved arrow shifting RNA template relative to extended DNA
        els.append(path("M 74 86 C 64 106 40 106 32 88", fill="none", stroke=sec["stroke"], sw=1.35, role="contour", dash="3 2"))
        els.append(path("M 29 92 L 32 88 L 36 91", fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
    elif stage == "dyskerin":
        # H/ACA dyskerin-NOP10-NHP2-GAR1 + TCAB1 holoenzyme lobe at top-right
        els.append(circle(98.0, 34.0, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(circle(104.0, 46.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    else:
        # Alignment / shelterin TPP1 TEL-patch recruitment tether
        els.append(ellipse(28.0, 96.0, 10.5, 6.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(28.0, 89.0, 36.0, 80.0, sec["stroke"], sw=1.15, head=3.4))
    return els


# --- 32. lncRNA Chromatin-Scaffolding Ribonucleoprotein Complex -------------
def arch_lncrna_chromatin_scaffold(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    arch_mode = sp.get("mode", "scaffold")  # scaffold (HOTAIR), guide, decoy, paraspeckle (NEAT1)
    n_hairpins = int(sp.get("hairpins", 3))
    seed = int(sp.get("seed", 1))

    if arch_mode == "paraspeckle":
        # Architectural NEAT1 lncRNA core-shell paraspeckle condensate
        els.append(dashed_ellipse(64.0, 64.0, 42.0, 36.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, dash="4 2.5"))
        els.append(circle(64.0, 64.0, 19.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="detail"))
        # Radial NEAT1_2 RNA folded hairpins spanning core to shell
        for i in range(max(4, min(6, n_hairpins + 2))):
            ang = 2.0 * math.pi * i / max(4, min(6, n_hairpins + 2)) + seed * 0.4
            x0, y0 = 64.0 + 9.0 * math.cos(ang), 64.0 + 9.0 * math.sin(ang)
            x1, y1 = 64.0 + 34.0 * math.cos(ang), 64.0 + 29.0 * math.sin(ang)
            els.append(path(wavy_rna_d(x0, y0, x1, y1, amp=2.2, waves=2.0), fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
            els.append(circle(x1, y1, 3.6, fill=p["base"] if i % 2 == 0 else sec["base"], stroke=p["stroke"], sw=0.95, role="detail"))  # NONO/SFPQ
        return els

    # Chromatin fiber along bottom
    y_dna = 92.0
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    els.extend(nucleosome_mini(36.0, y_dna - 3.0, 9.5, 6.8, p, sec, show_gyres=1))
    els.extend(nucleosome_mini(92.0, y_dna - 3.0, 9.5, 6.8, p, sec, show_gyres=1))

    # Folded multi-domain lncRNA backbone (horizontal spine + folded stem-loop hairpins)
    y_rna = 56.0 + ((seed % 3) - 1) * 2.5
    bend = 5.0 + (seed % 4) * 2.0
    els.append(path(f"M 22 {fmt(y_rna)} Q 42 {fmt(y_rna + bend)} 64 {fmt(y_rna)} Q 86 {fmt(y_rna - bend)} 106 {fmt(y_rna)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
    for i in range(max(2, min(4, n_hairpins))):
        hx = 32.0 + i * (64.0 / max(1, n_hairpins - 1))
        up = -1.0 if (i + (seed % 2)) % 2 == 0 else 1.0
        hp_len = (22.0 + ((seed + i) % 3) * 2.2) if up < 0 else (16.0 + ((seed + i) % 3) * 1.8)
        hy = clamp(y_rna + up * hp_len, 24.0, 82.0)
        els.append(path(f"M {fmt(hx - 4)} {fmt(y_rna)} L {fmt(hx - 4)} {fmt(hy)} C {fmt(hx - 4)} {fmt(clamp(hy + up * 7, 18.0, 86.0))} {fmt(hx + 4)} {fmt(clamp(hy + up * 7, 18.0, 86.0))} {fmt(hx + 4)} {fmt(hy)} L {fmt(hx + 4)} {fmt(y_rna)}", fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))

    if arch_mode == "scaffold":
        # Two distinct chromatin modifiers tethered to 5' and 3' modules (e.g. PRC2 left + LSD1/MLL right)
        lx = 32.0 + (seed % 3) * 3.5
        rx = 96.0 - ((seed // 2) % 3) * 3.5
        els.append(ellipse(lx, 31.0 + (seed % 3) * 2.0, 12.0, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(rx, 33.0 + ((seed + 1) % 3) * 2.0, 9.5, 5 + (seed % 3)), fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(lx, 68.0, 36.0, 82.0, p["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(rx, 68.0, 92.0, 82.0, sec["stroke"], sw=1.2, head=3.4))
    elif arch_mode == "guide":
        # lncRNA forming RNA:DNA triplex tether guiding single effector complex to target locus
        gx = 58.0 + (seed % 4) * 4.0
        els.append(ellipse(gx, 30.0, 14.0 + (seed % 3) * 1.5, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(gx, y_rna, gx, 88.0, stroke=sec["stroke"], sw=1.35, role="detail", dash="2.5 2"))
        els.extend(ptm_badge(gx, 82.0, "me3" if seed % 2 == 1 else "ac", sec, r=3.5))
    else:
        # Decoy lncRNA sequestering TF/chromatin factor away from chromatin
        dx_f = 58.0 + (seed % 4) * 4.0
        els.append(ellipse(dx_f, 30.0 + (seed % 3) * 2.0, 13.0 + (seed % 2) * 2.0, 9.2, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(dx_f, 64.0, dx_f, 82.0, sec["stroke"], sw=1.25, head=4.0, inhib=True))
    return els


# --- 33. Xist lncRNA Cis-Spreading & X-Chromosome Inactivation (Barr Body) --
def arch_xist_x_inactivation(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "coating")  # initiation, coating, barr_body, escapee
    coat_frac = float(sp.get("coat", 0.7))
    seed = int(sp.get("seed", 1))

    if stage == "barr_body":
        # Compacted bipartite mega-domain Xi (Barr body) tethered to nuclear periphery
        # Curved nuclear envelope on right
        els.append(path("M 98 18 Q 112 64 98 110", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 92 20 Q 106 64 92 108", fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="4 2"))
        # Two bipartite super-domains (DXZ4 hinge separating top and bottom lobes)
        els.append(path(closed_blob_d(58.0, 44.0, 26.0, 19.0, n=10, wobble=0.09, phase=seed), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(closed_blob_d(58.0, 84.0, 26.0, 19.0, n=10, wobble=0.09, phase=seed + 1.5), fill=p["shade"], stroke=p["stroke"], sw=1.45, role="contour"))
        # DXZ4 macrosatellite boundary hinge
        els.append(line(32.0, 64.0, 84.0, 64.0, stroke=sec["stroke"], sw=1.35, role="detail", dash="3 2"))
        # Xist cloud strands coating both lobes
        for cy_l in (44.0, 84.0):
            els.append(path(wavy_rna_d(38.0, cy_l, 78.0, cy_l, amp=3.5, waves=3.0), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        # LBR tether to lamina
        els.append(rect(84.0, 58.0, 10.0, 12.0, rx=3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        return els

    # X-chromosome silhouette (distinctive X-shaped paired chromatid outline)
    x_d = (
        "M 42 22 C 34 22 34 32 42 42 L 54 60 L 40 86 C 34 96 36 106 44 106 "
        "C 52 106 55 96 60 82 L 64 72 L 68 82 C 73 96 76 106 84 106 "
        "C 92 106 94 96 88 86 L 74 60 L 86 42 C 94 32 94 22 86 22 "
        "C 78 22 74 32 68 44 L 64 52 L 60 44 C 54 32 50 22 42 22 Z"
    )
    els.append(path(x_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # XIC (X-inactivation center) origin node on q-arm
    els.append(circle(64.0, 74.0, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Spreading Xist RNA ribbons coating cis along chromosome arms proportional to coat_frac
    n_ribbons = max(3, int(round(coat_frac * 7)))
    for i in range(n_ribbons):
        ry = 74.0 - (i - 1) * (50.0 / max(1, n_ribbons))
        ry = clamp(ry, 26.0, 100.0)
        span = 14.0 if abs(ry - 62.0) < 12.0 else 22.0
        els.append(path(wavy_rna_d(64.0 - span, ry, 64.0 + span, ry, amp=2.2, waves=2.5, phase=i + seed), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))

    if stage == "initiation":
        # Tsix antisense repression arrow vs Xist activation at XIC
        els.extend(arrow_seg(64.0, 74.0, 96.0, 56.0, sec["stroke"], sw=1.25, head=3.8))
        els.extend(arrow_seg(30.0, 74.0, 54.0, 74.0, p["stroke"], sw=1.2, head=3.6, inhib=True))
    elif stage == "escapee":
        # Active escapee gene loop protruding outside the repressive Xist coat
        els.append(path("M 82 38 C 106 24 112 52 84 52", fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(ptm_badge(102.0, 40.0, "ac", sec, r=3.4))
    else:
        # SPEN/HDAC3 + PRC2 silencing badges along coated Xi
        els.extend(ptm_badge(30.0, 40.0, "me3", sec, r=3.5))
        els.extend(ptm_badge(98.0, 40.0, "ub", p, r=3.5))
        els.extend(ptm_badge(98.0, 88.0, "me3", sec, r=3.5))
    return els


# --- 34. ChIP-seq / CUT&Tag / ATAC-seq Genome Browser Peak Tracks -----------
def arch_epigenome_browser_tracks(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_tracks = int(sp.get("tracks", 3))
    track_styles: Sequence[str] = sp.get("styles", ("narrow", "broad", "atac"))
    show_arcs = bool(sp.get("arcs", False))
    seed = int(sp.get("seed", 1))

    x0, x1 = 20.0, 108.0
    width = x1 - x0
    top_start = 26.0 if not show_arcs else 42.0
    track_h = (82.0 - top_start) / max(1, n_tracks)

    # Optional Hi-C / enhancer-promoter interaction arcs at top of browser
    if show_arcs:
        els.append(path("M 34 38 Q 62 17 90 38", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path("M 48 38 Q 69 24 90 38", fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="2.8 2"))

    # Stacked signal tracks
    for t_idx in range(n_tracks):
        style = track_styles[t_idx % len(track_styles)]
        y_base = top_start + (t_idx + 1) * track_h - 3.0
        amp_max = max(8.0, track_h - 6.0)
        pal_t = p if t_idx % 2 == 0 else sec
        # Track baseline
        els.append(line(x0, y_base, x1, y_base, stroke=pal_t["shade"], sw=0.95, role="detail"))

        if style == "narrow":
            # Sharp ChIP-seq / CUT&Tag TF or H3K4me3 peaks
            pks = [(0.22 + (seed % 3) * 0.04, 0.92), (0.64 - (t_idx % 2) * 0.06, 0.78)]
            pts = [(x0, y_base)]
            for cx_f, h_f in pks:
                cx = x0 + cx_f * width
                pts.extend([(cx - 8.0, y_base), (cx - 3.5, y_base - amp_max * h_f * 0.5), (cx, y_base - amp_max * h_f), (cx + 3.5, y_base - amp_max * h_f * 0.5), (cx + 8.0, y_base)])
            pts.append((x1, y_base))
            d_pk = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]) + " Z"
            els.append(path(d_pk, fill=pal_t["base"], stroke=pal_t["stroke"], sw=1.15, role="contour"))
        elif style == "broad":
            # Broad repressive H3K27me3 / H3K36me3 / H3K9me3 domain plateau
            bx0 = x0 + (0.14 + (t_idx * 0.08)) * width
            bx1 = x0 + (0.86 - (seed % 2) * 0.10) * width
            pts = [(bx0, y_base)]
            steps = 8
            for k in range(steps + 1):
                u = k / steps
                px = bx0 + u * (bx1 - bx0)
                h = amp_max * (0.58 + 0.28 * math.sin(u * 3.0 * math.pi + seed))
                pts.append((px, y_base - h))
            pts.append((bx1, y_base))
            d_br = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]) + " Z"
            els.append(path(d_br, fill=pal_t["tint"], stroke=pal_t["stroke"], sw=1.15, role="contour"))
        elif style == "footprint":
            # ATAC-seq / DNase-seq TF footprint: tall flanking shoulder peaks with sharp central dip
            cx = x0 + (0.50 + ((seed % 3) - 1) * 0.12) * width
            pts = [
                (x0, y_base),
                (cx - 16.0, y_base),
                (cx - 8.5, y_base - amp_max * 0.95),
                (cx - 3.0, y_base - amp_max * 0.22),
                (cx + 3.0, y_base - amp_max * 0.22),
                (cx + 8.5, y_base - amp_max * 0.95),
                (cx + 16.0, y_base),
                (x1, y_base),
            ]
            d_fp = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]) + " Z"
            els.append(path(d_fp, fill=pal_t["base"], stroke=pal_t["stroke"], sw=1.15, role="contour"))
        else:
            # ATAC-seq multi-summit accessibility or WGBS methylation bars
            b_cmds: List[str] = []
            for k in range(10):
                bx = x0 + 4.0 + k * ((width - 8.0) / 9.0)
                h = amp_max * (0.25 + 0.7 * (0.5 + 0.5 * math.sin(k * 1.15 + seed + t_idx)))
                b_cmds.append(f"M {fmt(bx)} {fmt(y_base)} L {fmt(bx)} {fmt(y_base - h)}")
            els.append(path(" ".join(b_cmds), fill="none", stroke=pal_t["stroke"], sw=1.55, role="contour"))

    # Gene model track (exons + intron chevrons + TSS) along bottom
    y_gene = 98.0
    els.append(line(x0, y_gene, x1, y_gene, stroke=p["stroke"], sw=1.2, role="detail"))
    for ex, ew in ((26.0, 12.0), (52.0, 16.0), (86.0, 18.0)):
        els.append(rect(ex, y_gene - 4.2, ew, 8.4, rx=1.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
    # Intron direction arrow tick
    els.append(path(f"M 44 {fmt(y_gene - 3)} L 47 {fmt(y_gene)} L 44 {fmt(y_gene + 3)} M 76 {fmt(y_gene - 3)} L 79 {fmt(y_gene)} L 76 {fmt(y_gene + 3)}", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    if n_tracks == 1:
        # Genomic scale ruler bar above single high-res track
        els.append(line(20.0, 22.0, 44.0, 22.0, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(20.0, 19.5, 20.0, 24.5, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(line(44.0, 19.5, 44.0, 24.5, stroke=p["shade"], sw=1.0, role="detail"))
    return els


# --- 35. ATAC-seq Tn5 Transposase Tagmentation & Fragment Periodicity -------
def arch_atac_tn5_tagmentation(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "tagment")  # tagment, periodicity, single_cell, cut_tag
    n_peaks = int(sp.get("peaks", 4))
    seed = int(sp.get("seed", 1))

    if mode == "periodicity":
        # Classic ATAC-seq nucleosomal fragment-size periodicity curve (NFR, mono, di, tri-nucleosome)
        els.append(line(20.0, 96.0, 108.0, 96.0, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(20.0, 96.0, 20.0, 22.0, stroke=p["stroke"], sw=1.4, role="contour"))
        # 4 decaying peaks: NFR (~50bp), 1N (~200bp), 2N (~400bp), 3N (~600bp)
        base_peaks = [(32.0, 68.0), (54.0, 50.0), (76.0, 32.0), (96.0, 18.0)][: max(3, min(4, n_peaks))]
        # Distinct biologically realistic QC profiles (open-NFR high, mono-rich, overtagmented, cfDNA)
        profiles = [
            (1.00, 0.74, 0.48, 0.28),
            (0.95, 0.65, 0.38, 0.20),
            (1.00, 0.50, 0.28, 0.16),
            (0.65, 0.98, 0.44, 0.24),
            (0.55, 0.92, 0.60, 0.34),
            (0.98, 0.36, 0.18, 0.12),
            (0.42, 0.96, 0.52, 0.26),
        ]
        prof = profiles[seed % len(profiles)]
        peaks = [(px + ((seed % 3) - 1) * 1.5, 68.0 * prof[idx]) for idx, (px, _) in enumerate(base_peaks)]
        pts: List[Tuple[float, float]] = [(21.0, 96.0)]
        for idx, (px, ph) in enumerate(peaks):
            pts.extend([(px - 8.5, 96.0 - ph * 0.12), (px - 3.8, 96.0 - ph * 0.75), (px, 96.0 - ph), (px + 3.8, 96.0 - ph * 0.75), (px + 8.5, 96.0 - ph * 0.12)])
        pts.append((107.0, 96.0))
        d_c = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]) + " Z"
        els.append(path(d_c, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Highlighted peak summit dots + dashed nucleosomal periodicity guides
        for px, ph in peaks:
            els.append(line(px, 96.0, px, 96.0 - ph * 0.9, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
            els.append(circle(px, 96.0 - ph * 0.9, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        return els

    # Chromatin with flanking nucleosomes and central open NFR being cleaved by Tn5 homodimer
    y_dna = 82.0
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    els.extend(nucleosome_mini(28.0, y_dna - 3.0, 9.5, 7.0, p, sec, show_gyres=1))
    els.extend(nucleosome_mini(100.0, y_dna - 3.0, 9.5, 7.0, p, sec, show_gyres=1))

    # Tn5 transposase butterfly homodimer descending into open NFR
    ty = (44.0 + (seed % 4) * 3.0) if mode != "cut_tag" else (52.0 + (seed % 3) * 3.0)
    tn_dx = ((seed % 3) - 1) * 2.5
    els.append(ellipse(55.0 + tn_dx, ty, 10.5, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(73.0 + tn_dx, ty, 10.5, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    # Pre-loaded sequencing adapter overhangs (P5 left, P7 right)
    els.append(path(f"M {fmt(46 + tn_dx)} {fmt(ty + 6)} L {fmt(46 + tn_dx)} {fmt(y_dna - 4)} L {fmt(38 + tn_dx)} {fmt(y_dna - 10)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(82 + tn_dx)} {fmt(ty + 6)} L {fmt(82 + tn_dx)} {fmt(y_dna - 4)} L {fmt(90 + tn_dx)} {fmt(y_dna - 10)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    # Insertion arrows
    els.extend(arrow_seg(56.0 + tn_dx, ty + 10.0, 56.0 + tn_dx, y_dna - 4.0, sec["stroke"], sw=1.2, head=3.4))
    els.extend(arrow_seg(72.0 + tn_dx, ty + 10.0, 72.0 + tn_dx, y_dna - 4.0, p["stroke"], sw=1.2, head=3.4))

    if mode == "cut_tag":
        # Antibody Y + Protein A-Tn5 tether docking onto histone PTM on nucleosome
        marks_ct = ("me3", "ac", "me3", "me2", "ub", "me1")
        mk = marks_ct[(seed - 1) % len(marks_ct)]
        if seed % 2 == 1:
            els.extend(ptm_badge(28.0, 66.0, mk, sec, r=3.2))
            els.append(path(f"M 28 62 L 28 {fmt(ty - 6)} L {fmt(46 + tn_dx)} {fmt(ty - 6)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path("M 22 52 L 28 46 L 34 52", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        else:
            els.extend(ptm_badge(100.0, 66.0, mk, sec, r=3.2))
            els.append(path(f"M 100 62 L 100 {fmt(ty - 6)} L {fmt(82 + tn_dx)} {fmt(ty - 6)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path("M 94 52 L 100 46 L 106 52", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        if seed >= 5:
            # Dual-epitope / single-cell CUT&Tag extra barcode tag below
            els.append(rect(52.0, 94.0, 24.0, 6.5, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "single_cell":
        # Droplet / combinatorial barcode ring enclosing nucleus + tagmented fragments
        els.append(dashed_ellipse(64.0, 64.0, 44.0 - (seed % 3) * 1.5, 40.0 - (seed % 2) * 2.0, fill="none", stroke=p["shade"], sw=1.15, dash="4 2.5"))
        n_bc = 1 + (seed % 3)
        for j in range(n_bc):
            bx = 44.0 + j * (32.0 / max(1, n_bc - 1)) if n_bc > 1 else 64.0
            els.append(rect(bx - 8.0, 95.0, 16.0, 6.5, rx=2.2, fill=sec["base"] if j % 2 == 0 else p["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        if seed >= 3:
            # Multiome RNA / spatial pixel / surface oligo badge at top
            els.append(path(wavy_rna_d(46.0, 28.0 + (seed % 3) * 2.0, 82.0, 28.0 + (seed % 3) * 2.0, amp=2.2, waves=2.5), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    else:
        # Tagged excised DNA fragment below (varied fragment length & adapter geometry)
        flen = 34.0 + (seed % 4) * 5.0
        fx0, fx1 = 64.0 - flen * 0.5, 64.0 + flen * 0.5
        els.append(line(fx0, 98.0, fx1, 98.0, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(fx0 - 6.0, 95.0, 8.0, 6.0, rx=1.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(rect(fx1 - 2.0, 95.0, 8.0, 6.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        if seed == 5:
            # Fiber-seq m6A methylation stamps along open NFR
            for mx in (48.0, 64.0, 80.0):
                els.extend(ptm_badge(mx, 74.0, "me1", sec, r=2.4))
    return els


# --- 36. Transposable Elements (LINE-1, Alu, LTR, DNA Transposon) & TPRT ----
def arch_retrotransposon_element(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    te_class = sp.get("te_class", "line1")  # line1, alu, ltr, dna_te, tprt
    active = bool(sp.get("active", True))
    seed = int(sp.get("seed", 1))

    y_mid = 74.0 if te_class != "tprt" else 84.0
    els.append(line(18.0, y_mid, 110.0, y_mid, stroke=p["stroke"], sw=1.45, role="contour"))

    if te_class == "line1":
        # LINE-1: TSD arrows + 5'UTR + ORF1 + ORF2 (EN/RT) + 3'UTR + poly(A) tail
        els.append(ctcf_chevron(22.0, y_mid, 1, 3.8, p))
        if not active and seed >= 5:
            # 5'-truncated dead LINE-1 copy (missing 5'UTR + part of ORF1)
            els.append(rect(44.0, y_mid - 7.5, 16.0, 15.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        else:
            els.append(rect(28.0, y_mid - 7.5, 11.0, 15.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))  # 5'UTR
            els.append(rect(41.0, y_mid - 9.0, 19.0, 18.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))  # ORF1
        els.append(rect(62.0, y_mid - 9.0, 30.0, 18.0, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))  # ORF2
        els.append(line(74.0 + (seed % 3) * 2.0, y_mid - 8.5, 74.0 + (seed % 3) * 2.0, y_mid + 8.5, stroke=sec["stroke"], sw=1.0, role="detail"))  # EN|RT split
        els.append(path(wavy_rna_d(93.0, y_mid, 105.0, y_mid, amp=2.2, waves=2.5), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))  # polyA
        els.append(ctcf_chevron(107.0, y_mid, 1, 3.8, p))
    elif te_class == "alu":
        # SINE / Alu bipartite left-right monomer with A-rich linker + polyA tail
        els.append(ctcf_chevron(22.0, y_mid, 1, 3.8, p))
        w_left = 22.0 + (seed % 3) * 2.0
        els.append(rect(28.0, y_mid - 8.5, w_left, 17.0, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(rect(28.0 + w_left + 2.0, y_mid - 4.0, 10.0, 8.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(28.0 + w_left + 14.0, y_mid - 8.5, 24.0, 17.0, rx=4.0, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(wavy_rna_d(92.0, y_mid, 101.0, y_mid, amp=2.0, waves=2.0), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(ctcf_chevron(105.0, y_mid, 1, 3.8, p))
        # Folded 7SL-like Alu RNA secondary structure loop above
        top_a = 30.0 + (seed % 4) * 3.5
        els.append(path(f"M 42 {fmt(y_mid - 11)} C 36 {fmt(top_a)} 58 {fmt(top_a - 4)} 64 {fmt(top_a + 14)} C 70 {fmt(top_a - 4)} 92 {fmt(top_a)} 86 {fmt(y_mid - 11)}", fill="none", stroke=sec["stroke"], sw=1.3, role="detail"))
        if active and seed >= 3:
            # Trans-mobilizing ORF2p or splice-site exonization marker
            els.append(circle(64.0, top_a + 6.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        if not active and seed >= 5:
            # SVA composite VNTR repeat ticks underneath
            els.append(rect(42.0, y_mid + 12.0, 44.0, 6.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif te_class == "ltr":
        # ERV / LTR retrotransposon: flanking LTR triangles + gag / pol / env
        if not active and seed >= 5:
            # Solo-LTR exapted enhancer (recombined out internal gag/pol/env)
            els.append(polygon([(48, y_mid - 12), (82, y_mid), (48, y_mid + 12)], fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.extend(ptm_badge(64.0, y_mid - 20.0, "ac", p, r=3.8))
            els.extend(arrow_seg(74.0, y_mid - 14.0, 96.0, y_mid - 14.0, sec["stroke"], sw=1.2, head=3.6))
        else:
            els.append(polygon([(22, y_mid - 10), (35, y_mid), (22, y_mid + 10)], fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
            els.append(rect(37.0, y_mid - 8.5, 16.0, 17.0, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(rect(55.0, y_mid - 8.5, 19.0, 17.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(rect(76.0, y_mid - 8.5, 16.0, 17.0, rx=2.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.append(polygon([(94, y_mid - 10), (107, y_mid), (94, y_mid + 10)], fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    elif te_class == "dna_te":
        # DNA transposon cut-and-paste: inverted TIR arrowheads + transposase ORF
        els.append(ctcf_chevron(26.0, y_mid, 1, 5.2, sec))
        els.append(rect(36.0, y_mid - 9.0, 56.0, 18.0, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64.0, y_mid, 12.0 + (seed % 3) * 2.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ctcf_chevron(102.0, y_mid, -1, 5.2, sec))
        # Target site duplication flanking markers + variant-specific cut-and-paste / rolling-circle arc
        els.append(circle(20.0, y_mid - 8.0, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(108.0, y_mid - 8.0, 2.2, fill=p["shade"], stroke="none"))
        if seed == 5:
            # Helitron rolling-circle peel-off loop
            els.append(circle(64.0, 42.0, 15.0, fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
            els.extend(arrow_seg(79.0, 42.0, 79.0, 58.0, sec["stroke"], sw=1.2, head=3.6))
        else:
            arc_h = 26.0 + (seed % 4) * 5.0
            dest_x = 92.0 + (seed % 3) * 4.0 if active else 34.0
            els.append(path(f"M 64 {fmt(y_mid - 12)} C 52 {fmt(arc_h)} 86 {fmt(arc_h)} {fmt(dest_x)} {fmt(y_mid - 16)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour", dash="3.5 2"))
            els.append(path(f"M {fmt(dest_x - 4)} {fmt(y_mid - 19)} L {fmt(dest_x)} {fmt(y_mid - 16)} L {fmt(dest_x + 3)} {fmt(y_mid - 20)}", fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
            if not active:
                # RAG1/2 domesticated V(D)J recombinase cleavage scissors cross
                els.append(polygon(regular_polygon_pts(64.0, 38.0, 5.5, 4), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    else:
        # Target-Primed Reverse Transcription (TPRT) insertion cycle
        els.append(line(18.0, y_mid + 6.0, 110.0, y_mid + 6.0, stroke=p["shade"], sw=1.35, role="contour"))
        # Nicked target DNA + ORF2p RT synthesizing cDNA from L1 RNA
        rt_x = 54.0 + (seed % 5) * 5.0
        els.append(ellipse(rt_x, 58.0, 15.0 + (seed % 3) * 1.5, 11.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(path(wavy_rna_d(24.0, 30.0 + (seed % 3) * 3.0, 100.0, 30.0 + (seed % 3) * 3.0, amp=2.8, waves=3.5 + (seed % 3) * 0.5), fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(rt_x, 38.0, rt_x, 46.0, sec["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(rt_x, 70.0, rt_x, 82.0, p["stroke"], sw=1.3, head=3.8))
        # PolyA / cDNA junction
        els.append(line(rt_x - 8.0, 70.0, rt_x - 8.0, 84.0, stroke=sec["stroke"], sw=1.45, role="contour"))
        if seed >= 3:
            # Second-strand nick / Alu hijacking / replication coupling badge
            els.append(circle(clamp(rt_x + 22.0, 24.0, 104.0), 58.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))

    # Copy-paste retrotransposition arc if active (non-tprt)
    if active and te_class in ("line1", "ltr"):
        arc_top = 26.0 + (seed % 4) * 3.5
        els.append(path(f"M 46 {fmt(y_mid - 12)} C 46 {fmt(arc_top)} 86 {fmt(arc_top)} 86 {fmt(y_mid - 15 + (seed % 3) * 2)}", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M 82 {fmt(y_mid - 19)} L 86 {fmt(y_mid - 14)} L 90 {fmt(y_mid - 19)}", fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(path(wavy_rna_d(32.0, arc_top + 6.0, 96.0, arc_top + 6.0, amp=2.2, waves=3.0 + (seed % 3) * 0.5), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    elif not active and te_class in ("line1", "ltr", "alu"):
        # Epigenetically silenced methylated TE with 5mC badges
        for mx in (36.0, 56.0, 76.0, 92.0):
            els.extend(ptm_badge(mx, y_mid - 17.0, "5mc", sec, r=3.0))
    return els


# --- 37. piRNA-PIWI & KRAB-ZFP / KAP1 / SETDB1 TE Silencing -----------------
def arch_te_silencing_krab_pirna(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pathway = sp.get("pathway", "krab")  # krab, pirna_nuc, ping_pong, hush
    n_marks = int(sp.get("marks", 3))
    seed = int(sp.get("seed", 1))

    if pathway == "ping_pong":
        # Cytoplasmic piRNA ping-pong amplification cycle (Aub/PIWIL2 <-> Ago3/PIWIL4)
        rad = 30.0 + (seed % 3) * 2.5
        els.append(dashed_ellipse(64.0, 64.0, rad, rad, fill="none", stroke=p["shade"], sw=1.2, dash="4 2.5"))
        # Top Aub/PIWIL2 complex + antisense piRNA
        els.append(ellipse(64.0, 64.0 - rad, 17.0, 10.5, fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(path(wavy_rna_d(46.0, 64.0 - rad, 82.0, 64.0 - rad, amp=2.0, waves=2.0 + (seed % 3) * 0.5), fill="none", stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        # Bottom Ago3/PIWIL4 complex + sense piRNA
        els.append(ellipse(64.0, 64.0 + rad, 17.0, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(wavy_rna_d(46.0, 64.0 + rad, 82.0, 64.0 + rad, amp=2.0, waves=2.0 + (seed % 3) * 0.5), fill="none", stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        # Cyclic arrows left & right
        els.extend(arrow_seg(64.0 + rad, 46.0, 64.0 + rad, 80.0, sec["stroke"], sw=1.35, head=4.0))
        els.extend(arrow_seg(64.0 - rad, 80.0, 64.0 - rad, 46.0, p["stroke"], sw=1.35, head=4.0))
        # Central cleaved transposon mRNA fragments (shifted cut position + Tudor/Nuage scaffold variants)
        cut_x = 60.0 + (seed % 4) * 3.0
        els.append(line(46.0, 64.0, cut_x - 3.0, 64.0, stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(line(cut_x + 3.0, 64.0, 82.0, 64.0, stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(line(cut_x - 2.0, 58.0, cut_x + 2.0, 70.0, stroke=p["stroke"], sw=1.25, role="detail"))
        if seed >= 4:
            # Nuage / Tudor-domain scaffold ring around central cleavage
            els.append(circle(64.0, 64.0, 11.0 + (seed % 2) * 3.0, fill="none", stroke=sec["shade"], sw=1.0, role="detail"))
        return els

    # Chromatin TE locus along bottom
    y_dna = 88.0
    els.append(line(18.0, y_dna, 110.0, y_dna, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(rect(44.0, y_dna - 4.5, 40.0, 9.0, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    for i in range(max(2, min(4, n_marks))):
        mx = 24.0 + i * (80.0 / max(1, n_marks - 1))
        els.extend(ptm_badge(mx, y_dna + 11.0, "me3" if i % 2 == 0 else "5mc", sec, r=3.0))

    if pathway == "krab":
        # KRAB-ZFP zinc fingers docked on TE DNA + KRAB domain -> KAP1/TRIM28 -> SETDB1 + HP1 + NuRD
        zf_xs = (-10.0, -3.5, 3.5, 10.0) if seed % 2 == 1 else (-12.0, -6.0, 0.0, 6.0, 12.0)
        for dx in zf_xs:
            els.append(rect(64.0 + dx - 2.0, 70.0, 4.0, 14.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # KAP1 / TRIM28 central scaffold
        els.append(rect(44.0, 49.0 + (seed % 3) * 1.5, 40.0, 17.0, rx=6.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        # SETDB1 (H3K9me3 writer, left), HP1 (top), NuRD/DNMT3A (right)
        els.append(circle(34.0 + (seed % 3) * 2.0, 35.0, 8.8, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 27.0 + (seed % 3) * 1.5, 7.8, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(94.0 - (seed % 3) * 2.0, 35.0, 8.8, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(41.0, 42.0, 48.0, 50.0, stroke=sec["stroke"], sw=1.15, role="detail"))
        els.append(line(87.0, 42.0, 80.0, 50.0, stroke=p["stroke"], sw=1.15, role="detail"))
    elif pathway == "pirna_nuc":
        # Nuclear PIWI-piRNA complex base-pairing to nascent TE transcript -> Panoramix/SFiNX -> SETDB1
        px_c = 44.0 + (seed % 3) * 4.0
        els.append(path(wavy_rna_d(64.0, y_dna - 4.0, 64.0, 42.0 + (seed % 3) * 4.0, amp=3.0, waves=3.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(px_c, 54.0, 15.0, 10.5, fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))  # Nuclear PIWI
        els.append(line(px_c - 6.0, 54.0, 62.0, 54.0, stroke=WHITE_LUMEN, sw=1.3, role="detail"))  # piRNA guide
        # Co-transcriptional silencing effectors (SETDB1 / Panoramix / SPOCD1-DNMT3C)
        els.append(ellipse(88.0, 42.0 + (seed % 3) * 4.0, 13.0, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(88.0, 54.0, 88.0, 78.0, sec["stroke"], sw=1.25, head=3.6))
        if seed >= 3:
            els.append(circle(64.0, 30.0, 5.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))
    else:
        # HUSH complex (TASOR + MPP8 + Periphilin) silencing intronless LINE-1 / retrovirus
        hy = 44.0 + (seed % 3) * 3.0
        els.append(ellipse(64.0, hy, 18.0, 10.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))  # TASOR
        els.append(circle(40.0, hy + 10.0, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))  # MPP8
        els.append(circle(88.0, hy + 10.0, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))  # Periphilin
        els.append(polygon(regular_polygon_pts(64.0, 26.0, 7.5, 5 + (seed % 3)), fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))  # MORC2 ATPase
        els.extend(arrow_seg(40.0, hy + 19.0, 40.0, 82.0, sec["stroke"], sw=1.2, head=3.4))
        if seed >= 5:
            # Lentiviral Vpx degradation wedge targeting TASOR
            els.extend(arrow_seg(98.0, 28.0, 82.0, hy - 4.0, sec["stroke"], sw=1.2, head=3.5, dash="2.5 2"))
    if seed % 2 == 0:
        els.extend(arrow_seg(64.0, 70.0, 64.0, 80.0, sec["stroke"], sw=1.2, head=3.5, inhib=True))
    return els


# --- 38. DNA Replication Fork, MCM2-7 Helicase & Okazaki Fragments ----------
def arch_replication_fork_mcm(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "canonical")  # canonical, stalled, origin_fire, rpa_loop
    n_okazaki = int(sp.get("okazaki", 3))
    flip = bool(sp.get("flip", False))
    v = int(sp.get("_v", 0))

    if mode == "origin_fire":
        # Bidirectional replication bubble firing from licensed MCM2-7 double hexamer
        bw = 26.0 + (n_okazaki - 2) * 5.0
        bh = 22.0 + (n_okazaki - 2) * 4.5 + (3.0 if flip else 0.0)
        xl, xr = 64.0 - bw, 64.0 + bw
        els.extend(bdna_helix(18.0, 64.0, xl, 64.0, 4.2, 0.9, p, n_rungs=3, sw=1.35))
        els.extend(bdna_helix(xr, 64.0, 110.0, 64.0, 4.2, 0.9, p, n_rungs=3, sw=1.35))
        # Bubble parental strands
        els.append(path(f"M {fmt(xl)} 62 C {fmt(xl + 10)} {fmt(64 - bh)} {fmt(xr - 10)} {fmt(64 - bh)} {fmt(xr)} 62", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(f"M {fmt(xl)} 66 C {fmt(xl + 10)} {fmt(64 + bh)} {fmt(xr - 10)} {fmt(64 + bh)} {fmt(xr)} 66", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Bidirectional CMG helicases at left & right forks
        els.append(polygon(regular_polygon_pts(xl + 3.0, 64.0, 7.0, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(polygon(regular_polygon_pts(xr - 3.0, 64.0, 7.0, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # Leading strands inside bubble (flip reverses converging vs diverging direction)
        if not flip:
            els.extend(arrow_seg(64.0, 64.0 - bh * 0.55, xl + 12.0, 64.0 - bh * 0.35, sec["stroke"], sw=1.3, head=3.5))
            els.extend(arrow_seg(64.0, 64.0 + bh * 0.55, xr - 12.0, 64.0 + bh * 0.35, sec["stroke"], sw=1.3, head=3.5))
        else:
            els.extend(arrow_seg(xl + 12.0, 64.0 - bh * 0.45, 64.0, 64.0 - bh * 0.45, sec["stroke"], sw=1.3, head=3.5))
            els.extend(arrow_seg(xr - 12.0, 64.0 + bh * 0.45, 64.0, 64.0 + bh * 0.45, sec["stroke"], sw=1.3, head=3.5))
        # Origin center marker
        els.append(circle(64.0, 64.0, 4.2 + (v % 3) * 0.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Y-shaped replication fork: parental B-DNA on left (or right if flipped), bifurcating into leading (top) & lagging (bottom)
    if not flip:
        els.extend(bdna_helix(18.0, 64.0, 52.0, 64.0, 5.2, 1.4, p, n_rungs=5, sw=1.45))
        # Leading template (top) & lagging template (bottom)
        els.append(path("M 52 60 Q 70 36 108 32", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 52 68 Q 70 92 108 96", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Continuous leading strand (Pol epsilon)
        els.append(path("M 106 39 Q 72 42 58 58", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path("M 62 56 L 58 58 L 59 53", fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
        # Pol epsilon + PCNA ring on leading strand
        els.append(ellipse(70.0, 46.0, 6.2, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        if v >= 18:
            # PCNA sliding clamp ring docked beside Pol epsilon
            els.append(circle(84.0, 41.0, 4.4, fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))
        # Discontinuous lagging strand Okazaki fragments with RNA primer caps
        for i in range(max(2, min(4, n_okazaki))):
            ox0 = 60.0 + i * (44.0 / max(2, min(4, n_okazaki)))
            ox1 = ox0 + (34.0 / max(2, min(4, n_okazaki)))
            oy = 76.0 + i * (13.0 / max(1, n_okazaki - 1))
            els.append(line(ox0, oy, ox1, oy + 2.0, stroke=sec["stroke"], sw=1.45, role="contour"))
            els.append(circle(ox0, oy, 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))  # RNA primer
        # CMG / MCM2-7 hexameric helicase ring at fork vertex
        els.append(polygon(regular_polygon_pts(52.0, 64.0, 8.8, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(52.0, 64.0, 3.6, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=0.95, role="detail"))
    else:
        # Mirrored right-to-left fork
        els.extend(bdna_helix(76.0, 64.0, 110.0, 64.0, 5.2, 1.4, p, n_rungs=5, sw=1.45))
        els.append(path("M 76 60 Q 58 36 20 32", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 76 68 Q 58 92 20 96", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 22 39 Q 56 42 70 58", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        if v >= 18:
            # Top1 supercoil relief enzyme ahead of leftward fork
            els.append(ellipse(96.0, 44.0, 7.5, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
            els.append(path("M 92 52 Q 96 58 100 52", fill="none", stroke=sec["stroke"], sw=1.05, role="detail"))
        for i in range(max(2, min(4, n_okazaki))):
            ox0 = 68.0 - i * (44.0 / max(2, min(4, n_okazaki)))
            ox1 = ox0 - (34.0 / max(2, min(4, n_okazaki)))
            oy = 76.0 + i * (13.0 / max(1, n_okazaki - 1))
            els.append(line(ox0, oy, ox1, oy + 2.0, stroke=sec["stroke"], sw=1.45, role="contour"))
            els.append(circle(ox0, oy, 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(polygon(regular_polygon_pts(76.0, 64.0, 8.8, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(76.0, 64.0, 3.6, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=0.95, role="detail"))

    if mode == "stalled":
        # Replication stress / fork reversal chicken-foot lesion block
        els.extend(ptm_badge(52.0 if not flip else 76.0, 44.0, "ph", sec, r=4.2))
        els.append(polygon(regular_polygon_pts(36.0 if not flip else 92.0, 64.0, 5.2, 4), fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))
    elif mode == "rpa_loop":
        # RPA heterotrimer beads coating lagging ssDNA trombone loop
        for rx, ry in ((72.0, 86.0), (80.0, 91.0), (88.0, 94.0)):
            els.append(circle(rx, ry, 3.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# --- 39. Replication-Coupled Histone Recycling & Epigenetic Inheritance -----
def arch_replication_histone_recycling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "symmetric")  # symmetric, asymmetric, caf1_de_novo, restoration
    mark = sp.get("mark", "me3")
    v = int(sp.get("_v", 0))

    # Replication fork splitting parental chromatin (left) into leading (top-right) & lagging (bottom-right) daughters
    els.append(line(18.0, 64.0, 52.0, 64.0, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path("M 52 64 Q 68 38 110 38", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path("M 52 64 Q 68 90 110 90", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))

    # Parental modified nucleosome ahead of fork
    els.extend(nucleosome_mini(30.0, 64.0, 9.5, 7.2, sec, p, show_gyres=1))
    els.extend(ptm_badge(30.0, 51.0, mark, sec, r=3.2))

    # Central MCM2-ASF1 / POLE3-4 histone chaperone splitter at fork vertex
    els.append(polygon(regular_polygon_pts(52.0, 64.0, 7.8, 6), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.extend(arrow_seg(44.0, 56.0, 68.0, 44.0, sec["stroke"], sw=1.15, head=3.2, dash="2.5 2"))
    els.extend(arrow_seg(44.0, 72.0, 68.0, 84.0, sec["stroke"], sw=1.15, head=3.2, dash="2.5 2"))

    # Daughter chromatid nucleosomes (parental=sec filled + mark, nascent=p tint unmarked)
    if mode == "symmetric":
        # Both daughters receive alternating parental (marked) + new (unmarked) nucleosomes
        swap = (v % 3 == 1)
        nx_top_old = 96.0 if swap else 76.0
        nx_top_new = 76.0 if swap else 98.0
        nx_bot_old = 76.0 if (v % 3 == 2) else 98.0
        nx_bot_new = 98.0 if (v % 3 == 2) else 76.0
        els.extend(nucleosome_mini(nx_top_old, 38.0, 8.8, 6.4, sec, p, show_gyres=1))
        els.extend(ptm_badge(nx_top_old, 26.0, mark, sec, r=2.9))
        els.extend(nucleosome_mini(nx_top_new, 38.0, 8.8, 6.4, p, p, show_gyres=1))

        els.extend(nucleosome_mini(nx_bot_new, 90.0, 8.8, 6.4, p, p, show_gyres=1))
        els.extend(nucleosome_mini(nx_bot_old, 90.0, 8.8, 6.4, sec, p, show_gyres=1))
        els.extend(ptm_badge(nx_bot_old, 78.0, mark, sec, r=2.9))
    elif mode == "asymmetric":
        # Biased segregation: parental histones preferentially onto leading daughter (e.g. stem cell asymmetry)
        for nx in (76.0, 98.0):
            els.extend(nucleosome_mini(nx, 38.0, 8.8, 6.4, sec, p, show_gyres=1))
            els.extend(ptm_badge(nx, 26.0, mark, sec, r=2.9))
        for nx in (76.0, 98.0):
            els.extend(nucleosome_mini(nx, 90.0, 8.8, 6.4, p, p, show_gyres=1))
    elif mode == "caf1_de_novo":
        # CAF-1 chaperone depositing newly synthesized H3.1-H4 behind PCNA
        els.append(ellipse(76.0, 64.0, 11.0, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))  # CAF-1
        els.extend(arrow_seg(76.0, 56.0, 86.0, 44.0, p["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(76.0, 72.0, 86.0, 84.0, p["stroke"], sw=1.2, head=3.4))
        els.extend(nucleosome_mini(94.0, 38.0, 9.0, 6.6, p, sec, show_gyres=1))
        els.extend(nucleosome_mini(94.0, 90.0, 9.0, 6.6, p, sec, show_gyres=1))
    else:
        # Post-replication read-write restoration copying mark from parental to nascent neighbor
        els.extend(nucleosome_mini(76.0, 38.0, 8.8, 6.4, sec, p, show_gyres=1))
        els.extend(ptm_badge(76.0, 26.0, mark, sec, r=2.9))
        els.extend(nucleosome_mini(98.0, 38.0, 8.8, 6.4, p, p, show_gyres=1))
        els.append(path("M 80 24 Q 88 18 96 24", fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
        els.extend(ptm_badge(98.0, 26.0, mark, sec, r=2.9))
        if v % 2 == 1:
            # Bidirectional read-write writer lobe restoring lower daughter as well
            els.extend(nucleosome_mini(76.0, 90.0, 8.8, 6.4, sec, p, show_gyres=1))
            els.extend(ptm_badge(76.0, 78.0, mark, sec, r=2.9))
            els.extend(nucleosome_mini(98.0, 90.0, 8.8, 6.4, p, p, show_gyres=1))
            els.append(path("M 80 76 Q 88 70 96 76", fill="none", stroke=sec["stroke"], sw=1.2, role="detail"))
        else:
            els.extend(nucleosome_mini(86.0, 90.0, 8.8, 6.4, sec, p, show_gyres=1))
            els.extend(ptm_badge(86.0, 78.0, mark, sec, r=2.9))
    return els


# --- 40. Mitotic Chromosome Condensin I/II Helical Loop Scaffold ------------
def arch_mitotic_condensin_scaffold(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = sp.get("view", "axis")  # axis, cross_section, sister_pair, bottle_brush
    n_loops = int(sp.get("loops", 5))
    nested_c1 = bool(sp.get("condensin1", True))
    seed = int(sp.get("seed", 1))

    if view == "cross_section":
        # Radial rosette cross-section of mitotic chromatid: central TopoII/Condensin axis + radial chromatin petals
        els.append(circle(64.0, 64.0, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(64.0, 64.0, 4.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
        petals = max(5, min(8, n_loops + 2))
        for i in range(petals):
            ang = 2.0 * math.pi * i / petals + seed * 0.35
            ox = clamp(64.0 + 38.0 * math.cos(ang))
            oy = clamp(64.0 + 38.0 * math.sin(ang))
            nx, ny = -math.sin(ang) * 11.0, math.cos(ang) * 11.0
            sx, sy = 64.0 + 9.0 * math.cos(ang), 64.0 + 9.0 * math.sin(ang)
            d_p = (
                f"M {fmt(sx)} {fmt(sy)} "
                f"C {fmt(clamp(sx + nx))} {fmt(clamp(sy + ny))} {fmt(clamp(ox + nx * 0.8))} {fmt(clamp(oy + ny * 0.8))} {fmt(ox)} {fmt(oy)} "
                f"C {fmt(clamp(ox - nx * 0.8))} {fmt(clamp(oy - ny * 0.8))} {fmt(clamp(sx - nx))} {fmt(clamp(sy - ny))} {fmt(sx)} {fmt(sy)}"
            )
            els.append(path(d_p, fill=p["tint"] if i % 2 == 0 else WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        if nested_c1:
            els.append(dashed_ellipse(64.0, 64.0, 21.0, 21.0, fill="none", stroke=sec["stroke"], sw=1.1, dash="3 2"))
        return els

    if view == "sister_pair":
        # Paired mitotic sister chromatids with variant-specific centromere / arm cohesin / kinetochore / TopoII motifs
        splay = 15.0 + (seed % 4) * 2.5
        for idx_s, sx in enumerate((64.0 - splay, 64.0 + splay)):
            # Chromatid cylinder silhouette
            d_c = (
                f"M {fmt(sx - 10)} 26 C {fmt(sx - 10)} 18 {fmt(sx + 10)} 18 {fmt(sx + 10)} 26 "
                f"L {fmt(sx + 10)} 56 Q {fmt(sx + 5)} 64 {fmt(sx + 10)} 72 "
                f"L {fmt(sx + 10)} 102 C {fmt(sx + 10)} 110 {fmt(sx - 10)} 110 {fmt(sx - 10)} 102 "
                f"L {fmt(sx - 10)} 72 Q {fmt(sx - 5)} 64 {fmt(sx - 10)} 56 Z"
            )
            els.append(path(d_c, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
            # Internal helical condensin axis inside each sister
            els.append(path(wavy_rna_d(sx, 24.0, sx, 104.0, amp=3.8, waves=3.5 + (seed % 3) * 0.5), fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        # Centromeric cohesin ring + kinetochore plates at waist
        els.append(rect(64.0 - splay - 4.0, 59.0, 2.0 * splay + 8.0, 10.0, rx=4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(rect(64.0 - splay - 14.0, 58.0, 4.5, 12.0, rx=1.5, fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(rect(64.0 + splay + 9.5, 58.0, 4.5, 12.0, rx=1.5, fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Variant-specific mitotic regulatory features (guarantees >=9 prims & genuine biological distinction)
        if seed == 1:
            # Arm + centromeric cohesin bands
            els.append(line(64.0 - splay + 10.0, 40.0, 64.0 + splay - 10.0, 40.0, stroke=sec["stroke"], sw=1.25, role="detail"))
            els.append(line(64.0 - splay + 10.0, 88.0, 64.0 + splay - 10.0, 88.0, stroke=sec["stroke"], sw=1.25, role="detail"))
        elif seed == 2:
            # Shugoshin (SGO1-PP2A) protective shield dome over centromere
            els.append(circle(64.0, 64.0, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(64.0, 64.0, 2.6, fill=WHITE_LUMEN, stroke="none"))
        elif seed == 3:
            # Bi-oriented spindle microtubules pulling left & right kinetochores
            els.extend(arrow_seg(20.0, 64.0, 64.0 - splay - 14.5, 64.0, sec["stroke"], sw=1.2, head=3.2))
            els.extend(arrow_seg(108.0, 64.0, 64.0 + splay + 14.5, 64.0, sec["stroke"], sw=1.2, head=3.2))
        elif seed == 4:
            # Prophase pathway clearing arm cohesin (outward release arrows on arms)
            els.extend(arrow_seg(64.0, 38.0, 64.0, 24.0, sec["stroke"], sw=1.15, head=3.2, dash="2.5 2"))
            els.extend(arrow_seg(64.0, 90.0, 64.0, 104.0, sec["stroke"], sw=1.15, head=3.2, dash="2.5 2"))
        elif seed == 5:
            # Separase cleavage scissors targeting centromeric cohesin waist
            els.extend(arrow_seg(64.0, 42.0, 64.0, 58.0, sec["stroke"], sw=1.3, head=3.8))
            els.append(polygon(regular_polygon_pts(64.0, 36.0, 4.8, 3, rot_deg=180.0), fill=sec["shade"], stroke=sec["stroke"], sw=1.0, role="detail"))
        elif seed == 6:
            # TopoIIalpha decatenation link between lower chromatid arms
            els.append(ellipse(64.0, 86.0, 8.0, 5.0, fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
            els.append(ellipse(64.0, 42.0, 8.0, 5.0, fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        else:
            # Meiotic REC8-cohesin synaptonemal transverse rungs along full length
            for ry in (36.0, 48.0, 80.0, 92.0):
                els.append(line(64.0 - splay + 10.0, ry, 64.0 + splay - 10.0, ry, stroke=sec["shade"], sw=1.1, role="detail", dash="2 1.8"))
        return els

    # Longitudinal helical bottle-brush condensin II (outer loops) + condensin I (nested inner loops) on TopoII axis
    # Central helical protein scaffold spine
    els.append(path(wavy_rna_d(64.0, 20.0, 64.0, 108.0, amp=4.5, waves=2.5, phase=seed), fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
    for i in range(max(4, min(6, n_loops))):
        ly = 26.0 + i * (76.0 / max(1, n_loops - 1))
        # Left & right outer Condensin II chromatin loops
        els.append(path(f"M 62 {fmt(ly - 3)} C 22 {fmt(ly - 10)} 22 {fmt(ly + 10)} 62 {fmt(ly + 3)}", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M 66 {fmt(ly - 3)} C 106 {fmt(ly - 10)} 106 {fmt(ly + 10)} 66 {fmt(ly + 3)}", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Condensin ring anchor dot on axis
        els.append(circle(64.0, ly, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        if nested_c1 and i % 2 == 0:
            # Nested inner Condensin I sub-loops
            els.append(path(f"M 62 {fmt(ly - 1.5)} C 40 {fmt(ly - 6)} 40 {fmt(ly + 6)} 62 {fmt(ly + 1.5)}", fill="none", stroke=sec["shade"], sw=1.0, role="detail"))
            els.append(path(f"M 66 {fmt(ly - 1.5)} C 88 {fmt(ly - 6)} 88 {fmt(ly + 6)} 66 {fmt(ly + 1.5)}", fill="none", stroke=sec["shade"], sw=1.0, role="detail"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "cohesin_loop_extrusion": arch_cohesin_loop_extrusion,
    "ctcf_insulator_barrier": arch_ctcf_insulator_barrier,
    "hic_contact_matrix": arch_hic_contact_matrix,
    "subtad_stripe_fountain": arch_subtad_stripe_fountain,
    "ab_nuclear_compartments": arch_ab_nuclear_compartments,
    "lad_nuclear_lamina": arch_lad_nuclear_lamina,
    "nucleosome_octamer_ptm": arch_nucleosome_octamer_ptm,
    "histone_variant_hexasome": arch_histone_variant_hexasome,
    "chromatin_10nm_beads": arch_chromatin_10nm_beads,
    "chromatin_30nm_zigzag": arch_chromatin_30nm_zigzag,
    "chromatin_remodeler_sliding": arch_chromatin_remodeler_sliding,
    "polycomb_prc2_spreading": arch_polycomb_prc2_spreading,
    "polycomb_prc1_compaction": arch_polycomb_prc1_compaction,
    "hp1_phase_droplet": arch_hp1_phase_droplet,
    "epigenetic_writer_reader_eraser": arch_epigenetic_writer_reader_eraser,
    "cpg_methylation_track": arch_cpg_methylation_track,
    "tet_demethylation_cascade": arch_tet_demethylation_cascade,
    "imprinting_icr_alleles": arch_imprinting_icr_alleles,
    "enhancer_promoter_mediator": arch_enhancer_promoter_mediator,
    "super_enhancer_cluster": arch_super_enhancer_cluster,
    "pioneer_tf_nucleosome": arch_pioneer_tf_nucleosome,
    "pol2_promoter_pausing": arch_pol2_promoter_pausing,
    "bidirectional_erna_bubble": arch_bidirectional_erna_bubble,
    "rloop_hybrid_resolution": arch_rloop_hybrid_resolution,
    "g_quadruplex_tetrad": arch_g_quadruplex_tetrad,
    "i_motif_tetraplex": arch_i_motif_tetraplex,
    "zdna_lefthanded_junction": arch_zdna_lefthanded_junction,
    "cruciform_hairpin_dna": arch_cruciform_hairpin_dna,
    "hdna_triplex_slipped": arch_hdna_triplex_slipped,
    "telomere_tloop_shelterin": arch_telomere_tloop_shelterin,
    "telomerase_rnp_extension": arch_telomerase_rnp_extension,
    "lncrna_chromatin_scaffold": arch_lncrna_chromatin_scaffold,
    "xist_x_inactivation": arch_xist_x_inactivation,
    "epigenome_browser_tracks": arch_epigenome_browser_tracks,
    "atac_tn5_tagmentation": arch_atac_tn5_tagmentation,
    "retrotransposon_element": arch_retrotransposon_element,
    "te_silencing_krab_pirna": arch_te_silencing_krab_pirna,
    "replication_fork_mcm": arch_replication_fork_mcm,
    "replication_histone_recycling": arch_replication_histone_recycling,
    "mitotic_condensin_scaffold": arch_mitotic_condensin_scaffold,
}


# ===========================================================================
# CURATED 1,000-ICON CATALOG (40 Archetypes x 25 Scientifically Distinct Concepts)
# ===========================================================================

# Each group: (arch_key, category, base_tags, base_ontology, list_of_25_(slug, title, state_tag, params))
CATALOG_GROUPS_A: List[Tuple[str, str, Tuple[str, ...], Tuple[str, ...], List[Tuple[str, str, str, Dict[str, Any]]]]] = [
    # 1. cohesin_loop_extrusion (25)
    (
        "cohesin_loop_extrusion",
        "dna-rna-crispr",
        ("cohesin", "loop_extrusion", "ctcf", "3d_genome", "tad"),
        ("GO:0008278", "GO:0006325"),
        [
            ("cohesin_convergent_ctcf_loop", "Cohesin Loop Extrusion at Convergent CTCF Anchors", "structural", {"mode": "convergent", "loops": 1, "loop_h": 54, "ctcf_dirs": (1, -1)}),
            ("cohesin_symmetric_extrusion", "Symmetric Bidirectional Cohesin Loop Extrusion", "dynamic", {"mode": "convergent", "loops": 1, "loop_h": 46, "span_d": 4, "ctcf_dirs": (1, -1)}),
            ("cohesin_asymmetric_left_stall", "Asymmetric Cohesin Extrusion Stalled at Left CTCF", "dynamic", {"mode": "stalled", "loops": 1, "asym": -0.7, "loop_h": 50, "ctcf_dirs": (1, -1)}),
            ("cohesin_asymmetric_right_stall", "Asymmetric Cohesin Extrusion Stalled at Right CTCF", "dynamic", {"mode": "stalled", "loops": 1, "asym": 0.7, "loop_h": 50, "ctcf_dirs": (1, -1)}),
            ("cohesin_nipbl_mau2_loading", "NIPBL-MAU2 Cohesin Loader Complex on Chromatin", "active", {"mode": "convergent", "loops": 1, "loop_h": 34, "nipbl": True, "ctcf_dirs": None}),
            ("cohesin_wapl_unloading_gate", "WAPL-Mediated Cohesin Ring Opening and Unloading", "dynamic", {"mode": "wapl_unload", "loops": 1, "loop_h": 48, "open_gate": True, "ctcf_dirs": (1, -1)}),
            ("cohesin_pds5_stabilized_anchor", "PDS5-Stabilized Cohesin Loop Anchor Complex", "structural", {"mode": "pds5", "loops": 1, "loop_h": 56, "ctcf_dirs": (1, -1)}),
            ("cohesin_smc3_acetylation_lock", "ESCO1-Mediated SMC3 Acetylation Locking Extruded Loop", "structural", {"mode": "stalled", "loops": 1, "loop_h": 58, "span_d": -3, "ctcf_dirs": (1, -1)}),
            ("cohesin_tandem_forward_ctcf", "Cohesin Loop Bypass at Tandem Forward CTCF Sites", "dynamic", {"mode": "convergent", "loops": 1, "loop_h": 52, "ctcf_dirs": (1, 1)}),
            ("cohesin_tandem_reverse_ctcf", "Cohesin Loop Bypass at Tandem Reverse CTCF Sites", "dynamic", {"mode": "convergent", "loops": 1, "loop_h": 52, "ctcf_dirs": (-1, -1)}),
            ("cohesin_divergent_ctcf_pair", "Divergent CTCF Anchor Pair Permitting Loop Pass-Through", "dynamic", {"mode": "convergent", "loops": 1, "loop_h": 44, "ctcf_dirs": (-1, 1)}),
            ("cohesin_double_ring_handcuff", "Double Cohesin Ring Handcuff Extrusion Complex", "structural", {"mode": "convergent", "loops": 1, "loop_h": 56, "double_ring": True, "ctcf_dirs": (1, -1)}),
            ("cohesin_early_nascent_loop", "Nascent Early-Stage Cohesin Chromatin Loop", "active", {"mode": "convergent", "loops": 1, "loop_h": 28, "span_d": -6, "ctcf_dirs": (1, -1)}),
            ("cohesin_extended_mega_loop", "Long-Range Extended Cohesin Chromatin Loop", "structural", {"mode": "convergent", "loops": 1, "loop_h": 64, "span_d": 8, "ctcf_dirs": (1, -1)}),
            ("cohesin_stag1_boundary_loop", "STAG1-Cohesin Persistent TAD Boundary Loop", "structural", {"mode": "stalled", "loops": 1, "loop_h": 60, "span_d": 5, "ctcf_dirs": (1, -1)}),
            ("cohesin_stag2_enhancer_loop", "STAG2-Cohesin Dynamic Enhancer-Promoter Loop", "active", {"mode": "convergent", "loops": 1, "loop_h": 42, "nipbl": True, "ctcf_dirs": (1, -1)}),
            ("cohesin_two_loop_adjacent_tads", "Adjacent Dual Cohesin Loops Forming Twin TADs", "structural", {"mode": "convergent", "loops": 2, "loop_h": 52, "ctcf_dirs": (1, -1)}),
            ("cohesin_traffic_jam_collision", "Head-On Cohesin Loop Extruder Traffic Jam Collision", "dynamic", {"mode": "collision", "loops": 2, "loop_h": 46, "asym": 0.4, "ctcf_dirs": (1, -1)}),
            ("cohesin_dual_wapl_release", "Asymmetric WAPL Release on Twin Extruded Loops", "dynamic", {"mode": "convergent", "loops": 2, "loop_h": 54, "open_gate": True, "ctcf_dirs": (1, -1)}),
            ("cohesin_uneven_tandem_loops", "Uneven Sister Extrusion Loops with Central Anchor", "structural", {"mode": "convergent", "loops": 2, "loop_h": 58, "asym": -0.5, "ctcf_dirs": (1, -1)}),
            ("cohesin_rosette_three_loop_hub", "Three-Loop Chromatin Rosette at Central Cohesin Hub", "structural", {"mode": "rosette", "loops": 3, "asym": 0.0}),
            ("cohesin_rosette_rotated_hub", "Asymmetric Multi-Loop Cohesin Chromatin Flower", "active", {"mode": "rosette", "loops": 3, "asym": 0.8}),
            ("cohesin_rosette_dissolving", "Dissolving Multi-Loop Chromatin Hub on Ring Opening", "dynamic", {"mode": "rosette", "loops": 3, "asym": -0.6, "open_gate": True}),
            ("cohesin_atpase_power_stroke", "Cohesin SMC1-SMC3 ATPase Loop-Extrusion Power Stroke", "active", {"mode": "convergent", "loops": 1, "loop_h": 49, "double_ring": True, "arrows": True, "ctcf_dirs": None}),
            ("cohesin_depletion_loop_loss", "Cohesin Loss and Chromatin Loop Collapse State", "repressed", {"mode": "wapl_unload", "loops": 1, "loop_h": 26, "open_gate": True, "arrows": False, "ctcf_dirs": (1, -1)}),
        ],
    ),
    # 2. ctcf_insulator_barrier (25)
    (
        "ctcf_insulator_barrier",
        "dna-rna-crispr",
        ("ctcf", "insulator", "zinc_finger", "tad_boundary", "enhancer_blocking"),
        ("GO:0006325", "GO:0045892"),
        [
            ("ctcf_enhancer_blocking_wall", "CTCF Chromatin Insulator Blocking Enhancer-Promoter Loop", "structural", {"mode": "barrier", "n_zf": 5, "dirs": (1, -1)}),
            ("ctcf_reverse_insulator_wall", "Reverse-Oriented CTCF Insulator Barrier", "structural", {"mode": "barrier", "n_zf": 5, "dirs": (-1, 1)}),
            ("ctcf_enhancer_hijacking_bypass", "CTCF Boundary Deletion Causing Enhancer Hijacking", "active", {"mode": "barrier", "n_zf": 4, "hijack": True, "dirs": (1, -1)}),
            ("ctcf_tall_zf_insulator_stack", "Multi-Zinc-Finger CTCF Insulator Complex", "structural", {"mode": "barrier", "n_zf": 6, "shift": 4, "dirs": (1, -1)}),
            ("ctcf_compact_core_barrier", "Core 4-Finger CTCF Insulator Partition", "structural", {"mode": "barrier", "n_zf": 4, "shift": -4, "dirs": (1, -1)}),
            ("ctcf_11zf_major_groove_binding", "CTCF 11-Zinc-Finger Array Bound to DNA Major Groove", "structural", {"mode": "zf_array", "n_zf": 6, "shift": 0}),
            ("ctcf_zf_methylation_eviction", "CpG Methylation Evicting CTCF Zinc-Finger Array", "repressed", {"mode": "zf_array", "n_zf": 6, "methylated": True, "shift": 2}),
            ("ctcf_zf_core_motif_docking", "CTCF Core Fingers ZF4-ZF7 Motif Recognition", "active", {"mode": "zf_array", "n_zf": 4, "shift": -3}),
            ("ctcf_zf_upstream_motif_clamp", "CTCF Extended Upstream Motif Zinc-Finger Clamp", "structural", {"mode": "zf_array", "n_zf": 7, "shift": 4}),
            ("ctcf_zf_boris_paralog_binding", "BORIS-CTCFL Germline Paralog Zinc-Finger Binding", "active", {"mode": "zf_array", "n_zf": 5, "shift": -5}),
            ("ctcf_zf_idh_hypermethylation", "IDH-Mutant Hypermethylation Blocking CTCF Binding", "repressed", {"mode": "zf_array", "n_zf": 5, "methylated": True, "shift": -2}),
            ("ctcf_chromatin_barrier_domain", "CTCF Barrier Separating Heterochromatin and Euchromatin", "structural", {"mode": "pair", "dirs": (1, -1), "shift": 0}),
            ("ctcf_convergent_boundary_pair", "Convergent CTCF Boundary Pair Flanking TAD Border", "structural", {"mode": "pair", "dirs": (1, -1), "shift": 4}),
            ("ctcf_divergent_boundary_pair", "Divergent CTCF Boundary Pair at Inter-TAD Spacer", "structural", {"mode": "pair", "dirs": (-1, 1), "shift": 0}),
            ("ctcf_tandem_forward_cluster", "Tandem Forward CTCF Insulator Motif Cluster", "structural", {"mode": "pair", "dirs": (1, 1), "shift": 2}),
            ("ctcf_tandem_reverse_cluster", "Tandem Reverse CTCF Insulator Motif Cluster", "structural", {"mode": "pair", "dirs": (-1, -1), "shift": -2}),
            ("ctcf_methylated_pair_silenced", "Biallelic Methylated CTCF Sites Abolishing Insulation", "repressed", {"mode": "pair", "dirs": (1, -1), "methylated": True, "shift": 0}),
            ("ctcf_methylated_hijack_loop", "Methylation-Induced CTCF Loss Driving Enhancer Hijacking", "active", {"mode": "pair", "dirs": (1, -1), "methylated": True, "hijack": True}),
            ("ctcf_inverted_motif_rewiring", "CTCF Motif Inversion Rewiring Chromatin Boundary", "dynamic", {"mode": "pair", "dirs": (-1, -1), "hijack": True, "shift": 3}),
            ("ctcf_hox_cluster_boundary", "Hox Cluster CTCF Chromatin Domain Boundary", "poised", {"mode": "barrier", "n_zf": 6, "shift": -2, "dirs": (-1, 1)}),
            ("ctcf_protocadherin_anchor", "Protocadherin Promoter-Choice CTCF Anchor", "active", {"mode": "barrier", "n_zf": 5, "hijack": True, "shift": 4, "dirs": (-1, 1)}),
            ("ctcf_globin_lcr_insulator", "Beta-Globin HS5 CTCF Chromatin Insulator", "structural", {"mode": "barrier", "n_zf": 6, "shift": 2, "dirs": (1, -1)}),
            ("ctcf_zf_rna_binding_loop", "CTCF RNA-Binding Zinc-Finger Stabilized Anchor", "active", {"mode": "zf_array", "n_zf": 7, "shift": -4}),
            ("ctcf_mitotic_bookmarking_site", "Mitotic Bookmarking CTCF Site Retained on Chromatin", "poised", {"mode": "zf_array", "n_zf": 5, "shift": 5}),
            ("ctcf_heterochromatin_spread_stop", "CTCF Barrier Halting H3K27me3 Heterochromatin Spread", "repressed", {"mode": "pair", "dirs": (-1, 1), "shift": -4}),
        ],
    ),
    # 3. hic_contact_matrix (25)
    (
        "hic_contact_matrix",
        "signaling-arrows",
        ("hi_c", "micro_c", "tad", "contact_matrix", "corner_dot", "3d_genome"),
        ("GO:0006325",),
        [
            ("hic_twin_tad_corner_dots", "Hi-C Triangular Contact Matrix with Twin TADs and Corner Dots", "structural", {"tads": 2, "dots": (0, 1), "grid": 6, "peaks": (0.3, 0.9, 0.25, 0.85, 0.3)}),
            ("hic_single_macro_tad_loop", "Hi-C Single Macro-TAD with Prominent Corner Loop Dot", "structural", {"tads": 1, "dots": (0,), "grid": 6, "peaks": (0.2, 0.5, 0.95, 0.5, 0.2)}),
            ("hic_triple_tad_boundaries", "Hi-C Multi-TAD Landscape with Three Insulated Domains", "structural", {"tads": 3, "dots": (0, 1, 2), "grid": 6, "peaks": (0.8, 0.2, 0.85, 0.25, 0.9)}),
            ("hic_asymmetric_tad_partition", "Asymmetric Hi-C TAD Partition with Unequal Domain Sizes", "structural", {"splits": [0.0, 0.35, 1.0], "dots": (0, 1), "grid": 6, "peaks": (0.9, 0.3, 0.6, 0.8, 0.4)}),
            ("hic_left_architectural_stripe", "Hi-C Contact Matrix Showing Left Architectural Extrusion Stripe", "dynamic", {"tads": 1, "dots": (0,), "stripe": "left", "grid": 6, "peaks": (0.95, 0.6, 0.4, 0.3, 0.2)}),
            ("hic_right_architectural_stripe", "Hi-C Contact Matrix Showing Right Architectural Extrusion Stripe", "dynamic", {"tads": 1, "dots": (0,), "stripe": "right", "grid": 6, "peaks": (0.2, 0.3, 0.4, 0.6, 0.95)}),
            ("hic_bidirectional_flame_stripes", "Hi-C Bidirectional Double-Stripe TAD Contact Map", "dynamic", {"tads": 1, "dots": (0,), "stripe": "both", "grid": 6, "peaks": (0.9, 0.4, 0.3, 0.4, 0.9)}),
            ("hic_merged_neo_tad_deletion", "Boundary Deletion Causing TAD Fusion and Neo-TAD Formation", "active", {"tads": 2, "dots": (0, 1), "meta_dot": True, "grid": 6, "peaks": (0.4, 0.7, 0.85, 0.7, 0.4)}),
            ("hic_microc_highres_nucleosome", "Micro-C High-Resolution Sub-Kilobase Contact Matrix", "active", {"tads": 3, "dots": (0, 2), "grid": 8, "peaks": (0.7, 0.9, 0.3, 0.85, 0.6, 0.9)}),
            ("hic_microc_ep_micro_loop", "Micro-C Enhancer-Promoter Fine-Scale Loop Contact Dot", "active", {"splits": [0.0, 0.42, 0.72, 1.0], "dots": (1,), "grid": 8, "peaks": (0.2, 0.9, 0.9, 0.3, 0.2)}),
            ("hic_differential_contact_gain", "Differential Hi-C Map Showing De Novo Loop Contact Gain", "active", {"tads": 2, "dots": (0, 1), "invert": True, "meta_dot": True, "grid": 6, "peaks": (0.3, 0.8, 0.95, 0.8, 0.3)}),
            ("hic_differential_contact_loss", "Differential Hi-C Map Showing Cohesin-Depletion Loop Loss", "repressed", {"tads": 2, "dots": (), "invert": True, "grid": 6, "peaks": (0.2, 0.25, 0.2, 0.25, 0.2)}),
            ("hic_insulation_score_valley", "Hi-C Matrix Paired with Insulation Score Boundary Valley", "structural", {"tads": 2, "dots": (0, 1), "show_diag": False, "peaks": (0.85, 0.75, 0.1, 0.75, 0.85)}),
            ("hic_directionality_index_shift", "Hi-C Directionality Index Transition Across TAD Border", "structural", {"splits": [0.0, 0.55, 1.0], "dots": (0,), "grid": 5, "peaks": (0.2, 0.3, 0.95, 0.8, 0.3)}),
            ("hic_quad_subtad_cascade", "Four-Domain Sub-TAD Contact Cascade on Hi-C Map", "structural", {"tads": 4, "dots": (0, 1, 2, 3), "grid": 8, "peaks": (0.8, 0.7, 0.8, 0.7, 0.8)}),
            ("hic_polycomb_long_range_dot", "Hi-C Inter-TAD Polycomb Long-Range Contact Dot", "repressed", {"tads": 2, "dots": (), "meta_dot": True, "grid": 6, "peaks": (0.85, 0.2, 0.2, 0.2, 0.85)}),
            ("hic_super_enhancer_contact_hub", "Hi-C Super-Enhancer Multi-Dot Contact Hub", "active", {"splits": [0.0, 0.3, 0.65, 1.0], "dots": (0, 1, 2), "meta_dot": True, "grid": 6, "peaks": (0.9, 0.8, 0.95, 0.7, 0.4)}),
            ("hic_inversion_shuffled_tad", "Genomic Inversion Shuffling TAD Boundaries in Hi-C", "dynamic", {"splits": [0.0, 0.62, 1.0], "dots": (0, 1), "invert": True, "stripe": "left", "grid": 6, "peaks": (0.8, 0.5, 0.2, 0.9, 0.6)}),
            ("hic_duplication_neo_tad", "Tandem Duplication Creating Insulated Neo-TAD", "dynamic", {"splits": [0.0, 0.28, 0.72, 1.0], "dots": (1,), "invert": True, "grid": 6, "peaks": (0.3, 0.9, 0.9, 0.3)}),
            ("hic_capture_c_viewpoint_map", "Capture-C / Promoter Capture Hi-C Target Contact Profile", "active", {"tads": 1, "dots": (0,), "stripe": "left", "show_diag": False, "peaks": (0.95, 0.4, 0.75, 0.2, 0.65)}),
            ("hic_single_cell_sparse_map", "Single-Cell Hi-C Sparse Contact Matrix Snapshot", "dynamic", {"tads": 2, "dots": (1,), "grid": 4, "peaks": (0.15, 0.8, 0.15, 0.6, 0.2)}),
            ("hic_plac_seq_h3k4me3_loops", "PLAC-seq / HiChIP H3K4me3 Anchored Loop Matrix", "active", {"splits": [0.0, 0.45, 1.0], "dots": (0, 1), "stripe": "right", "grid": 6, "peaks": (0.7, 0.9, 0.3, 0.9, 0.5)}),
            ("hic_inter_tad_meta_loop", "Ultra-Long-Range Meta-TAD Corner Contact Matrix", "structural", {"tads": 3, "dots": (0, 2), "meta_dot": True, "grid": 6, "peaks": (0.9, 0.3, 0.4, 0.3, 0.9)}),
            ("hic_smooth_contact_decay", "Cohesin-Independent Polymer Distance Contact Decay Map", "structural", {"tads": 1, "dots": (), "show_diag": False, "grid": 5, "peaks": (0.4, 0.42, 0.45, 0.42, 0.4)}),
            ("hic_asymmetric_three_tad_stripe", "Asymmetric Three-TAD Hi-C Map with Flanking Stripe", "dynamic", {"splits": [0.0, 0.25, 0.60, 1.0], "dots": (1, 2), "stripe": "left", "grid": 6, "peaks": (0.9, 0.5, 0.8, 0.4, 0.7)}),
        ],
    ),
    # 4. subtad_stripe_fountain (25)
    (
        "subtad_stripe_fountain",
        "dna-rna-crispr",
        ("subtad", "chromatin_stripe", "chromatin_fountain", "jet", "3d_genome"),
        ("GO:0006325",),
        [
            ("chromatin_fountain_symmetric", "Symmetric Chromatin Fountain from Bidirectional Cohesin Loading", "active", {"mode": "fountain", "lean": 0.0, "arcs": 4}),
            ("chromatin_fountain_left_lean", "Left-Leaning Asymmetric Chromatin Fountain Jet", "dynamic", {"mode": "fountain", "lean": -0.8, "arcs": 4}),
            ("chromatin_fountain_right_lean", "Right-Leaning Asymmetric Chromatin Fountain Jet", "dynamic", {"mode": "fountain", "lean": 0.8, "arcs": 4}),
            ("chromatin_fountain_dense_plume", "High-Flux Enhancer Cohesin Loading Fountain Plume", "active", {"mode": "fountain", "lean": 0.0, "arcs": 5}),
            ("chromatin_fountain_nascent_jet", "Early Nascent Chromatin Jet Extrusion Plume", "active", {"mode": "fountain", "lean": 0.3, "arcs": 3}),
            ("chromatin_fountain_zebrafish_jet", "Developmental Enhancer Chromatin Fountain", "active", {"mode": "fountain", "lean": -0.4, "arcs": 5}),
            ("architectural_stripe_left_anchor", "Left-Anchored Architectural Chromatin Stripe", "structural", {"mode": "stripe", "lean": -1.0, "arcs": 4}),
            ("architectural_stripe_right_anchor", "Right-Anchored Architectural Chromatin Stripe", "structural", {"mode": "stripe", "lean": 1.0, "arcs": 4}),
            ("architectural_stripe_dense_sweep", "Multi-Target Architectural Stripe Sweeping Across TAD", "active", {"mode": "stripe", "lean": -1.0, "arcs": 5}),
            ("architectural_stripe_reverse_sweep", "Reverse-Anchored Multi-Promoter Chromatin Stripe", "active", {"mode": "stripe", "lean": 1.0, "arcs": 5}),
            ("architectural_stripe_short_range", "Short-Range Promoter-Anchored Extrusion Stripe", "structural", {"mode": "stripe", "lean": -1.0, "arcs": 3}),
            ("architectural_stripe_igh_recomb", "Immunoglobulin Locus V(D)J Recombination Stripe", "dynamic", {"mode": "stripe", "lean": 1.0, "arcs": 3}),
            ("nested_subtad_bipartite", "Nested Bipartite Sub-TADs Inside Macro-TAD", "structural", {"mode": "nested", "arcs": 2, "seed": 1}),
            ("nested_subtad_tripartite", "Nested Tripartite Sub-TAD Hierarchy", "structural", {"mode": "nested", "arcs": 3, "seed": 2}),
            ("nested_subtad_quad_domains", "Quadruple Nested Sub-TAD Compartmentalization", "structural", {"mode": "nested", "arcs": 4, "seed": 3}),
            ("nested_subtad_asymmetric_pair", "Asymmetric Nested Sub-TADs Within Macro-Domain", "structural", {"mode": "nested", "arcs": 2, "seed": 4}),
            ("nested_subtad_developmental_split", "Lineage-Specific Sub-TAD Splitting During Differentiation", "dynamic", {"mode": "nested", "arcs": 3, "seed": 5}),
            ("nested_subtad_celltype_remodel", "Cell-Type Specific Nested Sub-TAD Remodeling", "active", {"mode": "nested", "arcs": 4, "seed": 6}),
            ("multiway_chromatin_hub_three", "Three-Way Chromatin Interaction Hub (SPRITE/GAM)", "active", {"mode": "hub", "arcs": 3, "lean": 0.0}),
            ("multiway_chromatin_hub_four", "Four-Way Multi-Enhancer Chromatin Loop Hub", "active", {"mode": "hub", "arcs": 4, "lean": 0.0}),
            ("multiway_chromatin_hub_five", "Five-Way Regulatory Chromatin Clique Hub", "active", {"mode": "hub", "arcs": 5, "lean": 0.0}),
            ("multiway_hub_left_skew", "Asymmetric Left-Skewed Multi-Way Chromatin Hub", "structural", {"mode": "hub", "arcs": 4, "lean": -0.9}),
            ("multiway_hub_right_skew", "Asymmetric Right-Skewed Multi-Way Chromatin Hub", "structural", {"mode": "hub", "arcs": 4, "lean": 0.9}),
            ("multiway_transcription_factory", "Co-Regulated Gene Cluster Transcription Factory Hub", "active", {"mode": "hub", "arcs": 5, "lean": -0.5}),
            ("multiway_polycomb_repressive_hub", "Multi-Way Repressive Polycomb Loop Cluster Hub", "repressed", {"mode": "hub", "arcs": 3, "lean": 0.7}),
        ],
    ),
    # 5. ab_nuclear_compartments (25)
    (
        "ab_nuclear_compartments",
        "organelles",
        ("ab_compartments", "euchromatin", "heterochromatin", "nucleus", "eigenvector"),
        ("GO:0006325", "GO:0031507"),
        [
            ("ab_compartment_canonical_nucleus", "Canonical A/B Nuclear Chromatin Compartmentalization", "structural", {"mode": "nucleus", "islands": 4, "seed": 1, "eigenvector": True}),
            ("ab_compartment_dense_a_islands", "Expanded Active A-Compartment Euchromatin Islands", "active", {"mode": "nucleus", "islands": 5, "seed": 2, "eigenvector": True}),
            ("ab_compartment_compact_b_rim", "Expanded Peripheral B-Compartment Heterochromatin Rim", "repressed", {"mode": "nucleus", "islands": 3, "seed": 3, "eigenvector": True}),
            ("ab_compartment_no_ev_cross_sec", "Nuclear Cross-Section of Segregated A and B Compartments", "structural", {"mode": "nucleus", "islands": 4, "seed": 4, "eigenvector": False}),
            ("ab_compartment_six_active_hubs", "Six Interior A-Compartment Transcriptionally Active Hubs", "active", {"mode": "nucleus", "islands": 6, "seed": 5, "eigenvector": False}),
            ("ab_compartment_inverted_rod_nuc", "Inverted Nuclear Architecture (Central B, Peripheral A)", "structural", {"mode": "inverted", "islands": 5, "seed": 1, "eigenvector": True}),
            ("ab_compartment_inverted_lbr_loss", "LBR-Loss Inverted Heterochromatin Core Nucleus", "repressed", {"mode": "inverted", "islands": 6, "seed": 2, "eigenvector": False}),
            ("ab_compartment_inverted_photoreceptor", "Nocturnal Rod Photoreceptor Inverted Chromatin Nucleus", "structural", {"mode": "inverted", "islands": 4, "seed": 3, "eigenvector": True}),
            ("ab_compartment_b_to_a_switch", "B-to-A Chromatin Compartment Activation Switch", "active", {"mode": "switch", "islands": 4, "seed": 1, "eigenvector": True, "ev_bars": (-1, 1, 1, 1, -1, 1, 1)}),
            ("ab_compartment_a_to_b_silencing", "A-to-B Chromatin Compartment Repression Switch", "repressed", {"mode": "switch", "islands": 3, "seed": 2, "eigenvector": True, "ev_bars": (1, -1, -1, -1, 1, -1, -1)}),
            ("ab_compartment_differentiation_shift", "Lineage Differentiation A/B Compartment Rewiring", "dynamic", {"mode": "switch", "islands": 5, "seed": 3, "eigenvector": True, "ev_bars": (1, 1, -1, 1, -1, -1, 1)}),
            ("ab_compartment_senescence_sahf", "Senescence-Associated Heterochromatin Foci Reorganization", "repressed", {"mode": "inverted", "islands": 3, "seed": 4, "eigenvector": True}),
            ("ab_compartment_plaid_4x4", "Hi-C A/B Compartment Plaid Checkerboard Matrix (4x4)", "structural", {"mode": "checkerboard", "islands": 4, "seed": 1, "plaid": [1, -1, 1, -1]}),
            ("ab_compartment_plaid_5x5", "Hi-C A/B Compartment Plaid Correlation Matrix (5x5)", "structural", {"mode": "checkerboard", "islands": 5, "seed": 2, "plaid": [1, -1, 1, -1, 1]}),
            ("ab_compartment_plaid_block_ab", "Block-Segregated A/B Compartment Correlation Matrix", "structural", {"mode": "checkerboard", "islands": 4, "seed": 3, "plaid": [1, 1, -1, -1]}),
            ("ab_compartment_plaid_subcompartments", "A1/A2 and B1/B2/B3 Subcompartment Checkerboard", "structural", {"mode": "checkerboard", "islands": 5, "seed": 4, "plaid": [1, 1, -1, 1, -1]}),
            ("ab_compartment_plaid_cohesin_loss", "Strengthened A/B Plaid Compartments on Cohesin Loss", "dynamic", {"mode": "checkerboard", "islands": 5, "seed": 5, "plaid": [-1, 1, -1, 1, -1]}),
            ("ab_compartment_plaid_b_dominant", "Heterochromatin-Dominated B-Compartment Plaid Map", "repressed", {"mode": "checkerboard", "islands": 5, "seed": 6, "plaid": [-1, -1, 1, -1, -1]}),
            ("ab_compartment_plaid_a_dominant", "Euchromatin-Dominated A-Compartment Plaid Map", "active", {"mode": "checkerboard", "islands": 5, "seed": 7, "plaid": [1, 1, -1, 1, 1]}),
            ("ab_compartment_pc1_positive_bias", "Positive PC1 Eigenvector Active A1 Subcompartment", "active", {"mode": "nucleus", "islands": 5, "seed": 6, "eigenvector": True, "ev_bars": (1, 1, 1, -1, 1, 1, 1)}),
            ("ab_compartment_pc1_negative_bias", "Negative PC1 Eigenvector Inactive B3 Subcompartment", "repressed", {"mode": "nucleus", "islands": 3, "seed": 7, "eigenvector": True, "ev_bars": (-1, -1, 1, -1, -1, -1, 1)}),
            ("ab_compartment_speckle_a1_core", "Nuclear Speckle-Associated A1 Active Compartment", "active", {"mode": "nucleus", "islands": 6, "seed": 8, "eigenvector": True}),
            ("ab_compartment_nad_perinucleolar", "Nucleolus-Associated Domain (NAD) B-Compartment Ring", "repressed", {"mode": "nucleus", "islands": 4, "seed": 9, "eigenvector": False}),
            ("ab_compartment_intermediate_i", "Intermediate Poised I-Compartment Transition State", "poised", {"mode": "switch", "islands": 4, "seed": 5, "eigenvector": False}),
            ("ab_compartment_plaid_asymmetric", "Asymmetric Chromosomal Arm A/B Plaid Map", "structural", {"mode": "checkerboard", "islands": 4, "seed": 8, "plaid": [-1, 1, 1, -1]}),
        ],
    ),
    # 6. lad_nuclear_lamina (25)
    (
        "lad_nuclear_lamina",
        "organelles",
        ("lad", "nuclear_lamina", "nuclear_envelope", "heterochromatin", "npc"),
        ("GO:0005637", "GO:0006325", "GO:0031507"),
        [
            ("lad_canonical_lamina_tethering", "Lamina-Associated Domains (LADs) Tethered to Nuclear Lamina", "repressed", {"tethers": 3, "pores": 2, "curve_h": 14, "seed": 1}),
            ("lad_dense_constitutive_clad", "Constitutive LADs (cLADs) Tightly Anchored at Periphery", "repressed", {"tethers": 4, "pores": 2, "curve_h": 10, "seed": 2}),
            ("lad_facultative_flad_detach", "Facultative LAD (fLAD) Detachment During Gene Activation", "active", {"tethers": 3, "pores": 2, "detach": True, "curve_h": 14, "seed": 1}),
            ("lad_single_npc_euchromatin_gate", "Nuclear Pore Complex Open Euchromatin Gateway Between LADs", "active", {"tethers": 2, "pores": 1, "curve_h": 16, "seed": 3}),
            ("lad_triple_npc_active_corridors", "Multiple Nuclear Pore Active Corridors Flanking LADs", "active", {"tethers": 3, "pores": 3, "curve_h": 12, "seed": 4}),
            ("lad_lbr_tether_complex", "Lamin B Receptor (LBR) Anchoring H3K9me2 LAD Chromatin", "repressed", {"tethers": 3, "pores": 1, "curve_h": 18, "seed": 5}),
            ("lad_emerin_lap2b_anchor", "Emerin-LAP2beta Inner Nuclear Membrane LAD Tether", "repressed", {"tethers": 4, "pores": 1, "curve_h": 12, "seed": 6}),
            ("lad_lamin_a_c_meshwork", "Lamin A/C Filamentous Meshwork Supporting Peripheral LADs", "structural", {"tethers": 3, "pores": 2, "curve_h": 20, "seed": 7}),
            ("lad_lamin_b1_damid_profile", "Lamin B1-Associated Constitutive Heterochromatin Domain", "repressed", {"tethers": 4, "pores": 3, "curve_h": 14, "seed": 8}),
            ("lad_progerin_lamina_disruption", "Laminopathy Progerin Disruption Detaching Peripheral LADs", "dynamic", {"tethers": 4, "pores": 2, "detach": True, "curve_h": 8, "seed": 2}),
            ("lad_ilad_active_interior_loop", "Inter-LAD (iLAD) Active Chromatin Loop Extending Inward", "active", {"tethers": 2, "pores": 2, "curve_h": 14, "seed": 9}),
            ("lad_h3k9me2_broad_anchor", "H3K9me2-Enriched Broad Peripheral LAD Anchor", "repressed", {"tethers": 3, "pores": 2, "curve_h": 6, "seed": 10}),
            ("lad_h3k9me3_lock_domain", "H3K9me3-Locked Deep Constitutive LAD", "repressed", {"tethers": 4, "pores": 2, "curve_h": 18, "seed": 11}),
            ("lad_cec4_chromodomain_tether", "Chromodomain Membrane Tether Anchoring H3K9me LAD", "structural", {"tethers": 3, "pores": 3, "curve_h": 18, "seed": 12}),
            ("lad_senescence_detachment", "Oncogene-Induced Senescence Global LAD Detachment", "dynamic", {"tethers": 3, "pores": 1, "detach": True, "curve_h": 16, "seed": 3}),
            ("lad_mitotic_reestablishment", "Post-Mitotic G1 LAD Re-Tethering to Nuclear Lamina", "dynamic", {"tethers": 2, "pores": 1, "detach": True, "curve_h": 12, "seed": 4}),
            ("lad_border_ctcf_transition", "LAD-to-iLAD Transition Zone Flanking Nuclear Pore", "structural", {"tethers": 2, "pores": 3, "curve_h": 14, "seed": 13}),
            ("lad_prr14_hp1_bridge", "PRR14-HP1 Bridge Tethering Heterochromatin to Lamin A/C", "repressed", {"tethers": 3, "pores": 2, "curve_h": 22, "seed": 14}),
            ("lad_hdac3_lap2b_silencing", "LAP2beta-HDAC3 Periphery-Coupled Gene Silencing", "repressed", {"tethers": 4, "pores": 1, "curve_h": 16, "seed": 15}),
            ("lad_nuclear_basket_gene_gating", "NPC Basket Gene Gating of Transcribed iLAD Locus", "active", {"tethers": 2, "pores": 2, "curve_h": 20, "seed": 16}),
            ("lad_partial_release_poised", "Poised Facultative LAD Partial Lamina Release", "poised", {"tethers": 2, "pores": 2, "detach": True, "curve_h": 14, "seed": 5}),
            ("lad_flat_envelope_segment", "Planar Nuclear Envelope Segment with Tethered LADs", "structural", {"tethers": 4, "pores": 3, "curve_h": 4, "seed": 17}),
            ("lad_curved_nuclear_pole", "High-Curvature Nuclear Envelope Pole with Compact LADs", "structural", {"tethers": 3, "pores": 1, "curve_h": 24, "seed": 18}),
            ("lad_triple_detach_activation", "Multi-Locus fLAD Release into Active Interior", "active", {"tethers": 3, "pores": 3, "detach": True, "curve_h": 10, "seed": 6}),
            ("lad_quad_detach_lamin_ko", "Lamin-Null Quadruple LAD Detachment Phenotype", "dynamic", {"tethers": 4, "pores": 1, "detach": True, "curve_h": 14, "seed": 7}),
        ],
    ),
    # 7. nucleosome_octamer_ptm (25)
    (
        "nucleosome_octamer_ptm",
        "dna-rna-crispr",
        ("nucleosome", "histone", "octamer", "histone_ptm", "chromatin"),
        ("GO:0000786", "GO:0016570"),
        [
            ("nuc_canonical_unmodified_octamer", "Canonical Nucleosome Octamer (1.65 Turns Wrapped DNA)", "structural", {"view": "side", "ptms": ("open", "open"), "tails": 2, "tilt": 0}),
            ("nuc_h3k4me3_active_promoter", "H3K4me3 Active Promoter Trimethylated Nucleosome", "active", {"view": "side", "ptms": ("me3", "me3"), "tails": 2, "tilt": 4}),
            ("nuc_h3k27ac_active_enhancer", "H3K27ac Acetylated Active Enhancer Nucleosome", "active", {"view": "side", "ptms": ("ac", "ac"), "tails": 2, "tilt": -4}),
            ("nuc_h3k4me1_primed_enhancer", "H3K4me1 Primed Enhancer Monomethylated Nucleosome", "poised", {"view": "side", "ptms": ("me1", "me1"), "tails": 2, "tilt": 2}),
            ("nuc_h3k27me3_polycomb_repressed", "H3K27me3 Polycomb Facultative Heterochromatin Nucleosome", "repressed", {"view": "side", "ptms": ("me3", "me3", "me3", "me3"), "tails": 4, "tilt": 0}),
            ("nuc_h3k9me3_constitutive_rep", "H3K9me3 Constitutive Heterochromatin Nucleosome", "repressed", {"view": "side", "ptms": ("me3", "me3", "me2"), "tails": 3, "tilt": -3}),
            ("nuc_h3k36me3_elongation_body", "H3K36me3 Transcribed Gene-Body Nucleosome", "active", {"view": "side", "ptms": ("me3", "ac"), "tails": 2, "tilt": 6}),
            ("nuc_bivalent_h3k4me3_h3k27me3", "Bivalent Poised Nucleosome (H3K4me3 + H3K27me3)", "poised", {"view": "side", "ptms": ("me3", "ac", "me3", "me1"), "tails": 4, "tilt": 5}),
            ("nuc_h4k16ac_decondensation", "H4K16ac Fiber-Decondensing Acetylated Nucleosome", "active", {"view": "side", "ptms": ("ac", "ac", "ac", "ac"), "tails": 4, "tilt": -5, "unwrap": 0.4}),
            ("nuc_h2ak119ub1_prc1_marked", "H2AK119ub1 PRC1 Monoubiquitinated Nucleosome", "repressed", {"view": "side", "ptms": ("ub", "ub"), "tails": 2, "tilt": -2}),
            ("nuc_h2bk120ub1_active_crosstalk", "H2BK120ub1 Transcription-Coupled Ubiquitinated Nucleosome", "active", {"view": "side", "ptms": ("ub", "me3", "ub"), "tails": 3, "tilt": 3}),
            ("nuc_h3s10ph_mitotic_phospho", "H3S10ph Mitotic Phosphorylated Nucleosome", "dynamic", {"view": "side", "ptms": ("ph", "ph"), "tails": 2, "tilt": 0}),
            ("nuc_h3s10ph_h3k14ac_phosphoac", "H3S10ph-H3K14ac Phospho-Acetyl Switch Nucleosome", "active", {"view": "side", "ptms": ("ph", "ac", "ph", "ac"), "tails": 4, "tilt": 4}),
            ("nuc_h3k79me2_dot1l_core_mark", "H3K79me2 DOT1L Globular-Core Methylated Nucleosome", "active", {"view": "side", "ptms": ("me2", "me2"), "tails": 2, "tilt": -6}),
            ("nuc_h3k18la_histone_lactylation", "H3K18la Metabolic Histone Lactylation Nucleosome", "active", {"view": "side", "ptms": ("la", "la"), "tails": 2, "tilt": 3}),
            ("nuc_h3k9cr_histone_crotonylation", "H3K9cr Histone Crotonylation Active Nucleosome", "active", {"view": "side", "ptms": ("cr", "ac", "cr"), "tails": 3, "tilt": -4}),
            ("nuc_hyperacetylated_open_dna", "Hyperacetylated Partially Unwrapped Nucleosome", "active", {"view": "side", "ptms": ("ac", "ac", "ac", "ac"), "tails": 4, "unwrap": 0.85}),
            ("nuc_asymmetric_ptm_sister_tails", "Asymmetrically Modified Heterotypic Histone Tail Nucleosome", "poised", {"view": "side", "ptms": ("ac", "me3"), "tails": 2, "unwrap": 0.5, "tilt": 7}),
            ("nuc_top_disc_octamer_wheel", "Axial Top-View Nucleosome Core Particle (1.65 DNA Turns)", "structural", {"view": "top_disc", "ptms": ("ac", "ac"), "tails": 2, "tilt": 0}),
            ("nuc_top_disc_four_tail_ptms", "Axial Top-View Hypermodified Four-Tail Nucleosome", "active", {"view": "top_disc", "ptms": ("ac", "me3", "ub", "ph"), "tails": 4, "tilt": 15}),
            ("nuc_top_disc_repressed_me3", "Axial Top-View Trimethylated Repressive Nucleosome", "repressed", {"view": "top_disc", "ptms": ("me3", "me3", "me3"), "tails": 3, "tilt": 30}),
            ("nuc_top_disc_bivalent_disc", "Axial Top-View Bivalent Promoter Nucleosome", "poised", {"view": "top_disc", "ptms": ("me3", "me1", "ac", "me3"), "tails": 4, "tilt": 45}),
            ("nuc_top_disc_ub_h2a_disc", "Axial Top-View H2A-Ubiquitinated Nucleosome Disc", "repressed", {"view": "top_disc", "ptms": ("ub", "ub"), "tails": 2, "tilt": 25}),
            ("nuc_h4k20me3_pericentromeric", "H4K20me3 Pericentromeric Heterochromatin Nucleosome", "repressed", {"view": "side", "ptms": ("me3", "me3", "me3"), "tails": 3, "tilt": 5}),
            ("nuc_h3k4me2_h3k27ac_enhancer", "Dual-Marked H3K4me2 and H3K27ac Active Enhancer Nucleosome", "active", {"view": "side", "ptms": ("me2", "ac", "me2", "ac"), "tails": 4, "tilt": -3}),
        ],
    ),
    # 8. histone_variant_hexasome (25)
    (
        "histone_variant_hexasome",
        "dna-rna-crispr",
        ("histone_variant", "h2az", "h3_3", "cenpa", "macroh2a", "hexasome"),
        ("GO:0000786", "GO:0034728"),
        [
            ("var_h2az_promoter_nucleosome", "H2A.Z Variant Nucleosome at +1 Transcription Start Site", "active", {"variant": "h2az", "asym": 0.0, "badge": "ac"}),
            ("var_h2az_unmodified_fragile", "Unmodified Fragile H2A.Z Promoter Nucleosome", "poised", {"variant": "h2az", "asym": 0.5, "badge": None}),
            ("var_h2az_ubiquitinated_rep", "Ubiquitinated H2A.Zub Facultative Repressive Nucleosome", "repressed", {"variant": "h2az", "asym": -0.5, "badge": "ub"}),
            ("var_h33_active_turnover", "H3.3 Replication-Independent Turnover Nucleosome", "active", {"variant": "h33", "asym": 0.0, "badge": "me3"}),
            ("var_h33_h2az_double_variant", "Labile H3.3/H2A.Z Double-Variant Enhancer Nucleosome", "active", {"variant": "h33", "asym": 0.8, "badge": "ac"}),
            ("var_h33_telomeric_atrx_daxx", "ATRX-DAXX Deposited Telomeric H3.3 Nucleosome", "structural", {"variant": "h33", "asym": -0.6, "badge": None}),
            ("var_cenpa_centromeric_octamer", "CENP-A Centromeric Histone Variant Nucleosome", "structural", {"variant": "cenpa", "asym": 0.0, "badge": None}),
            ("var_cenpa_phospho_mitotic", "Phosphorylated Mitotic CENP-A Kinetochore Nucleosome", "dynamic", {"variant": "cenpa", "asym": 0.4, "badge": "ph"}),
            ("var_cenpa_splayed_dna_ends", "CENP-A Nucleosome with Splayed Flexible DNA Entry Ends", "structural", {"variant": "cenpa", "asym": -0.8, "badge": "me1"}),
            ("var_macroh2a_xi_repressive", "macroH2A Large-Domain Inactive X Nucleosome", "repressed", {"variant": "macroh2a", "asym": 0.0, "badge": None}),
            ("var_macroh2a_polycomb_marked", "macroH2A Co-Enriched with H3K27me3 Repressive Mark", "repressed", {"variant": "macroh2a", "asym": 0.5, "badge": "me3"}),
            ("var_macroh2a_adp_ribose_bind", "macroH2A1.1 PAR-Binding Macrodomain Nucleosome", "dynamic", {"variant": "macroh2a", "asym": -0.5, "badge": "ph"}),
            ("var_gamma_h2ax_dsb_foci", "Gamma-H2AX Ser139 Phosphorylated DNA-Damage Nucleosome", "dynamic", {"variant": "h2az", "asym": 0.2, "badge": "ph"}),
            ("var_h2ax_ubiquitin_rnf168", "RNF168-Ubiquitinated H2AX DNA-Repair Nucleosome", "dynamic", {"variant": "h33", "asym": 0.3, "badge": "ub"}),
            ("sub_hexasome_asymmetric_loss", "Hexasome Sub-Nucleosome Missing One H2A-H2B Dimer", "dynamic", {"variant": "hexasome", "asym": 0.0}),
            ("sub_hexasome_pol2_passage", "Transcription-Induced Hexasome Behind RNA Pol II", "active", {"variant": "hexasome", "asym": 0.8}),
            ("sub_hexasome_ino80_substrate", "INO80-Targeted Unwrapped Hexasome Intermediate", "dynamic", {"variant": "hexasome", "asym": -0.8}),
            ("sub_tetrasome_h3h4_core", "H3-H4 Tetrasome Chromatin Assembly Intermediate", "structural", {"variant": "tetrasome", "asym": 0.0, "badge": None}),
            ("sub_tetrasome_acetylation_new", "Newly Deposited H4K5/12ac H3-H4 Tetrasome", "active", {"variant": "tetrasome", "asym": 0.6, "badge": "ac"}),
            ("sub_tetrasome_parental_me3", "Recycled Parental H3K27me3-Marked H3-H4 Tetrasome", "repressed", {"variant": "tetrasome", "asym": -0.6, "badge": "me3"}),
            ("sub_overlapping_dinucleosome", "Overlapping Colliding Dinucleosome (250 bp Footprint)", "dynamic", {"variant": "overlapping", "asym": 0.0}),
            ("sub_overlapping_swisnf_push", "SWI/SNF-Induced Overlapping Dinucleosome Collision", "dynamic", {"variant": "overlapping", "asym": 1.0}),
            ("sub_dna_breathing_unwrapping", "Spontaneous Nucleosomal DNA End-Breathing State", "dynamic", {"variant": "breathing", "asym": 0.0, "badge": None}),
            ("sub_dna_breathing_acetylated", "Acetylation-Enhanced Nucleosomal DNA Breathing", "active", {"variant": "breathing", "asym": 0.7, "badge": "ac"}),
            ("sub_dna_breathing_phospho", "H3Y41ph-Promoted DNA Entry Unwrapping State", "active", {"variant": "breathing", "asym": -0.7, "badge": "ph"}),
        ],
    ),
    # 9. chromatin_10nm_beads (25)
    (
        "chromatin_10nm_beads",
        "dna-rna-crispr",
        ("10nm_fiber", "beads_on_a_string", "euchromatin", "nucleosome_array", "nfr"),
        ("GO:0000786", "GO:0006325"),
        [
            ("fiber_10nm_canonical_wave", "10-nm Beads-on-a-String Open Euchromatin Fiber", "active", {"beads": 5, "layout": "wave", "ptm": "ac", "amp": 18, "phase": 0.0}),
            ("fiber_10nm_unmodified_string", "Unmodified 10-nm Nucleosome Array on Linker DNA", "structural", {"beads": 5, "layout": "wave", "ptm": None, "amp": 15, "phase": 0.6}),
            ("fiber_10nm_short_four_bead", "Open 4-Nucleosome Active Promoter Array", "active", {"beads": 4, "layout": "wave", "ptm": "ac", "amp": 20, "phase": 1.0}),
            ("fiber_10nm_long_six_bead", "Extended 6-Nucleosome Open Chromatin Fiber", "active", {"beads": 6, "layout": "wave", "ptm": "ac", "amp": 16, "phase": -0.5}),
            ("fiber_10nm_h3k4me3_array", "H3K4me3-Marked Open Promoter Nucleosome Array", "active", {"beads": 5, "layout": "wave", "ptm": "me3", "amp": 22, "phase": 0.4}),
            ("fiber_10nm_h3k4me1_enhancer_str", "H3K4me1-Primed Enhancer 10-nm Chromatin Array", "poised", {"beads": 5, "layout": "wave", "ptm": "me1", "amp": 14, "phase": 1.4}),
            ("fiber_10nm_flat_extended", "Stretched Low-Curvature 10-nm Chromatin Fiber", "active", {"beads": 5, "layout": "wave", "ptm": "ac", "amp": 6, "phase": 0.0}),
            ("fiber_10nm_s_curve_meander", "Meandering S-Curve 10-nm Euchromatin Ribbon", "active", {"beads": 6, "layout": "s_curve", "ptm": "ac"}),
            ("fiber_10nm_s_curve_seven_beads", "Dense 7-Bead S-Meander Interphase 10-nm Fiber", "structural", {"beads": 7, "layout": "s_curve", "ptm": None}),
            ("fiber_10nm_s_curve_methylated", "H3K36me3 Gene-Body S-Curve Nucleosome Array", "active", {"beads": 5, "layout": "s_curve", "ptm": "me3"}),
            ("fiber_10nm_s_curve_poised", "Bivalent Poised S-Curve 10-nm Chromatin Strand", "poised", {"beads": 6, "layout": "s_curve", "ptm": "me2"}),
            ("fiber_10nm_s_curve_phospho", "H3S10ph Rapidly Induced Open 10-nm Fiber", "dynamic", {"beads": 5, "layout": "s_curve", "ptm": "ph"}),
            ("fiber_10nm_nfr_promoter_gap", "Nucleosome-Free Region (NFR) Flanked by -1/+1 Nucleosomes", "active", {"beads": 4, "layout": "nfr_gap", "ptm": "ac"}),
            ("fiber_10nm_nfr_enhancer_window", "Open Enhancer Nucleosome-Depleted Regulatory Window", "active", {"beads": 4, "layout": "nfr_gap", "ptm": "me1"}),
            ("fiber_10nm_nfr_unmarked_gap", "Intrinsic Poly(dA:dT) Nucleosome-Depleted Region", "structural", {"beads": 4, "layout": "nfr_gap", "ptm": None}),
            ("fiber_10nm_nfr_bivalent_window", "Poised Promoter NFR Flanked by Bivalent Nucleosomes", "poised", {"beads": 4, "layout": "nfr_gap", "ptm": "me3"}),
            ("fiber_10nm_nfr_ubiquitin_flank", "H2BK120ub1-Flanked Accessible Promoter NFR", "active", {"beads": 4, "layout": "nfr_gap", "ptm": "ub"}),
            ("fiber_10nm_arch_loop_five", "Arched 5-Nucleosome Active Chromatin Loop", "active", {"beads": 5, "layout": "arch", "ptm": "ac", "phase": 0.0}),
            ("fiber_10nm_arch_loop_four", "Open 4-Bead Chromatin Loop Dome", "structural", {"beads": 4, "layout": "arch", "ptm": None, "phase": 0.8}),
            ("fiber_10nm_arch_loop_six", "Extended 6-Bead Curved Euchromatin Arch", "active", {"beads": 6, "layout": "arch", "ptm": "me2", "phase": -0.6}),
            ("fiber_10nm_arch_h3k27ac_crest", "H3K27ac-Enriched Curved Active Enhancer Fiber", "active", {"beads": 5, "layout": "arch", "ptm": "ac", "phase": 1.2}),
            ("fiber_10nm_arch_h3k18la_crest", "Histone-Lactylated Active 10-nm Chromatin Loop", "active", {"beads": 5, "layout": "arch", "ptm": "la", "phase": -1.0}),
            ("fiber_10nm_wave_reverse_phase", "Phase-Shifted 10-nm Linker-Regular Nucleosome Array", "structural", {"beads": 5, "layout": "wave", "ptm": "me2", "amp": 20, "phase": 2.4}),
            ("fiber_10nm_wave_ubiquitinated", "H2BK120ub1 Open Transcriptionally Permissive Array", "active", {"beads": 4, "layout": "wave", "ptm": "ub", "amp": 16, "phase": 0.5}),
            ("fiber_10nm_wave_crotonylated", "H3K9cr Hyper-Open Euchromatin 10-nm Fiber", "active", {"beads": 6, "layout": "wave", "ptm": "cr", "amp": 12, "phase": 1.8}),
        ],
    ),
    # 10. chromatin_30nm_zigzag (25)
    (
        "chromatin_30nm_zigzag",
        "dna-rna-crispr",
        ("30nm_fiber", "zigzag_chromatin", "solenoid", "linker_histone_h1", "condensation"),
        ("GO:0030261", "GO:0006325"),
        [
            ("fiber_30nm_zigzag_twostart_h1", "Two-Start Zig-Zag 30-nm Chromatin Fiber with Linker H1", "repressed", {"model": "zigzag", "rows": 4, "h1": True, "spread": 18, "tilt": 12}),
            ("fiber_30nm_zigzag_no_h1", "Two-Start Zig-Zag Crossed-Linker Fiber Without H1", "structural", {"model": "zigzag", "rows": 4, "h1": False, "spread": 20, "tilt": 15}),
            ("fiber_30nm_zigzag_compact_5row", "Hyper-Condensed 5-Tier Zig-Zag Chromatin Fiber", "repressed", {"model": "zigzag", "rows": 5, "h1": True, "spread": 16, "tilt": 10}),
            ("fiber_30nm_zigzag_loose_3row", "Relaxed 3-Tier Zig-Zag Nucleosome Ladder", "poised", {"model": "zigzag", "rows": 3, "h1": True, "spread": 22, "tilt": 18}),
            ("fiber_30nm_zigzag_steep_tilt", "High-Tilt Crossed-Linker Zig-Zag Chromatin Stack", "structural", {"model": "zigzag", "rows": 4, "h1": True, "spread": 15, "tilt": 24}),
            ("fiber_30nm_zigzag_narrow_core", "Narrow-Diameter Tetranucleosome Zig-Zag Repeat", "repressed", {"model": "zigzag", "rows": 4, "h1": True, "spread": 13, "tilt": 8}),
            ("fiber_30nm_zigzag_wide_linker", "Long-Linker-Length Zig-Zag Chromatin Ribbon", "structural", {"model": "zigzag", "rows": 3, "h1": False, "spread": 25, "tilt": 12}),
            ("fiber_30nm_solenoid_onestart_h1", "One-Start Solenoid 30-nm Helical Chromatin Fiber", "repressed", {"model": "solenoid", "rows": 4, "h1": True}),
            ("fiber_30nm_solenoid_dense_5tier", "Tightly Stacked 5-Turn Solenoid Chromatin Cylinder", "repressed", {"model": "solenoid", "rows": 5, "h1": True}),
            ("fiber_30nm_solenoid_relaxed_3tier", "Relaxed 3-Turn Solenoid Helical Chromatin Fiber", "structural", {"model": "solenoid", "rows": 3, "h1": True}),
            ("fiber_30nm_solenoid_h1_depleted", "H1-Depleted Loosened Solenoid Chromatin Fiber", "dynamic", {"model": "solenoid", "rows": 4, "h1": False}),
            ("fiber_30nm_solenoid_compact_axis", "H1-Axis-Stabilized Condensed Solenoid Fiber", "repressed", {"model": "solenoid", "rows": 5, "h1": False}),
            ("fiber_condense_10_to_30nm_h1", "H1-Driven 10-nm to 30-nm Chromatin Condensation", "repressed", {"model": "h1_condense", "h1": True}),
            ("fiber_condense_mg2_salt_comp", "Divalent-Cation Induced Chromatin Fiber Compaction", "dynamic", {"model": "h1_condense", "h1": False}),
            ("fiber_decondense_30_to_10nm", "H4K16ac-Driven 30-nm to 10-nm Chromatin Decondensation", "active", {"model": "decondense", "h1": True}),
            ("fiber_decondense_h1_eviction", "Linker Histone H1 Eviction Opening Compact Fiber", "active", {"model": "decondense", "h1": False}),
            ("fiber_30nm_tetranucleosome_unit", "Cryo-EM Tetranucleosome Zig-Zag Structural Repeat", "structural", {"model": "zigzag", "rows": 2, "h1": True, "spread": 18, "tilt": 14}),
            ("fiber_30nm_tetranuc_no_h1", "Unbridged Tetranucleosome Structural Unit", "structural", {"model": "zigzag", "rows": 2, "h1": False, "spread": 20, "tilt": 10}),
            ("fiber_30nm_h1_0_differentiated", "H1.0 Linker-Enriched Terminally Differentiated Fiber", "repressed", {"model": "zigzag", "rows": 5, "h1": True, "spread": 14, "tilt": 16}),
            ("fiber_30nm_h1x_nucleolar_fiber", "H1X-Associated Condensed Perinucleolar Fiber", "repressed", {"model": "zigzag", "rows": 4, "h1": True, "spread": 21, "tilt": 6}),
            ("fiber_30nm_interdigitated_stack", "Interdigitated Lateral Nucleosome Fiber Stack", "structural", {"model": "solenoid", "rows": 6, "h1": True}),
            ("fiber_30nm_h4_acidic_patch_lock", "H4 Tail-Acidic Patch Mediated Fiber Compaction", "repressed", {"model": "zigzag", "rows": 5, "h1": False, "spread": 15, "tilt": 20}),
            ("fiber_30nm_g0_quiescent_pack", "Quiescent G0 Compacted 30-nm Heterochromatin", "repressed", {"model": "solenoid", "rows": 6, "h1": False}),
            ("fiber_30nm_mitotic_precondense", "Early Prophase Chromatin Fiber Pre-Condensation", "dynamic", {"model": "zigzag", "rows": 5, "h1": True, "spread": 19, "tilt": 22}),
            ("fiber_30nm_sphase_unpacking", "S-Phase Replication-Ahead Chromatin Unpacking", "dynamic", {"model": "zigzag", "rows": 3, "h1": False, "spread": 23, "tilt": 6}),
        ],
    ),
    # 11. chromatin_remodeler_sliding (25)
    (
        "chromatin_remodeler_sliding",
        "proteins-molecules",
        ("chromatin_remodeler", "swi_snf", "baf", "iswi", "chd", "ino80", "nucleosome_sliding"),
        ("GO:0016585", "GO:0006338"),
        [
            ("remodel_swisnf_baf_slide_right", "SWI/SNF (cBAF) ATP-Dependent Nucleosome Sliding Right", "active", {"family": "swisnf", "action": "slide", "dir": 1, "atp": True}),
            ("remodel_swisnf_baf_slide_left", "SWI/SNF (cBAF) ATP-Dependent Nucleosome Sliding Left", "active", {"family": "swisnf", "action": "slide", "dir": -1, "atp": True}),
            ("remodel_swisnf_pbaf_eviction", "PBAF Polybromo-SWI/SNF Nucleosome Eviction from Promoter", "active", {"family": "swisnf", "action": "evict", "dir": 1, "atp": True}),
            ("remodel_swisnf_ncbaf_slide", "Non-Canonical ncBAF (GBAF) Enhancer Nucleosome Sliding", "active", {"family": "swisnf", "action": "slide", "dir": 1, "atp": False}),
            ("remodel_swisnf_evict_no_atp_post", "Post-Hydrolysis SWI/SNF Nucleosome Octamer Ejection", "dynamic", {"family": "swisnf", "action": "evict", "dir": -1, "atp": False}),
            ("remodel_iswi_acf_ruler_spacing", "ISWI (ACF/CHRAC) Molecular-Ruler Nucleosome Spacing", "structural", {"family": "iswi", "action": "space", "dir": 1, "atp": True}),
            ("remodel_iswi_nurf_promoter_open", "ISWI-NURF Promoter Nucleosome Sliding Complex", "active", {"family": "iswi", "action": "slide", "dir": 1, "atp": True}),
            ("remodel_iswi_snf2h_slide_left", "SNF2H (SMARCA5) Linker-Sensing Bidirectional Sliding", "dynamic", {"family": "iswi", "action": "slide", "dir": -1, "atp": True}),
            ("remodel_iswi_norc_rdna_silencing", "NoRC (TIP5-SNF2H) Nucleosome Positioning for Silencing", "repressed", {"family": "iswi", "action": "space", "dir": -1, "atp": True}),
            ("remodel_iswi_passive_ruler_bind", "ISWI HAND-SANT-SLIDE Linker Length Sensing", "structural", {"family": "iswi", "action": "space", "dir": 1, "atp": False}),
            ("remodel_chd1_chromodomain_slide", "CHD1 Chromodomain Remodeler Sliding at H3K4me3", "active", {"family": "chd", "action": "slide", "dir": 1, "atp": True}),
            ("remodel_chd4_nurd_repressive", "CHD4-NuRD Deacetylase-Remodeler Compacting Promoter", "repressed", {"family": "chd", "action": "slide", "dir": -1, "atp": True}),
            ("remodel_chd7_enhancer_open", "CHD7 Active Enhancer Chromatin Remodeling", "active", {"family": "chd", "action": "slide", "dir": 1, "atp": False}),
            ("remodel_chd8_autism_locus_reg", "CHD8 Chromodomain Helicase Promoter Remodeling", "structural", {"family": "chd", "action": "slide", "dir": -1, "atp": False}),
            ("remodel_chd_regular_spacing", "CHD1/ISWI Regular Post-Replication Nucleosome Spacing", "structural", {"family": "chd", "action": "space", "dir": -1, "atp": False}),
            ("remodel_ino80_h2az_removal", "INO80 Complex Evicting H2A.Z-H2B for H2A-H2B Exchange", "dynamic", {"family": "ino80", "action": "exchange", "dir": 1, "atp": True}),
            ("remodel_swr1_srcap_h2az_deposit", "SRCAP/SWR1 Depositing H2A.Z-H2B Variant Dimer", "active", {"family": "ino80", "action": "exchange", "dir": -1, "atp": True}),
            ("remodel_ep400_tip60_exchange", "EP400-TIP60 Acetyltransferase and H2A.Z Exchange Complex", "active", {"family": "ino80", "action": "exchange", "dir": 1, "atp": False}),
            ("remodel_ino80_fork_sliding", "INO80 Nucleosome Clearance Ahead of Replication Fork", "dynamic", {"family": "ino80", "action": "slide", "dir": 1, "atp": True}),
            ("remodel_smarca4_brg1_evict", "BRG1 (SMARCA4) Catalytic Subunit Nucleosome Ejection", "active", {"family": "swisnf", "action": "evict", "dir": 1, "atp": True}),
            ("remodel_arid1a_loss_stalled", "ARID1A-Deficient Impaired BAF Remodeling State", "repressed", {"family": "swisnf", "action": "slide", "dir": -1, "atp": False}),
            ("remodel_atrx_g4_rem_slide", "ATRX Remodeler Resolving Heterochromatic Repeat Nucleosomes", "repressed", {"family": "chd", "action": "evict", "dir": -1, "atp": True}),
            ("remodel_lsh_hells_cpg_slide", "HELLS (LSH) Remodeler Exposing DNA for DNMT3B Methylation", "repressed", {"family": "iswi", "action": "slide", "dir": 1, "atp": False}),
            ("remodel_rsc_promoter_nfr_clear", "RSC-Like Remodeler Widening Promoter Nucleosome-Free Region", "active", {"family": "swisnf", "action": "evict", "dir": -1, "atp": True}),
            ("remodel_dna_bulge_twist_defect", "ATPase Translocase Twist-Defect DNA Bulge Propagation", "dynamic", {"family": "iswi", "action": "slide", "dir": -1, "atp": False}),
        ],
    ),
    # 12. polycomb_prc2_spreading (25)
    (
        "polycomb_prc2_spreading",
        "proteins-molecules",
        ("polycomb", "prc2", "ezh2", "eed", "suz12", "h3k27me3", "facultative_heterochromatin"),
        ("GO:0035098", "GO:0034968"),
        [
            ("prc2_canonical_h3k27me3_spread", "PRC2 (EZH2-EED-SUZ12) H3K27me3 Read-Write Spreading", "repressed", {"nucs": 3, "subtype": "allosteric", "dir": 1, "marks": ("me3", "me2", "me1")}),
            ("prc2_reverse_direction_spread", "Bidirectional PRC2 H3K27me3 Domain Spreading Leftward", "repressed", {"nucs": 3, "subtype": "allosteric", "dir": -1, "marks": ("me1", "me2", "me3")}),
            ("prc2_2_jarid2_aebp2_complex", "PRC2.2 (JARID2 + AEBP2) Recruited to H2AK119ub1 Chromatin", "repressed", {"nucs": 3, "subtype": "prc2_2", "dir": 1, "marks": ("me3", "me3", "ub")}),
            ("prc2_2_reverse_recruitment", "PRC2.2 Allosteric Activation on Ubiquitinated Nucleosomes", "repressed", {"nucs": 3, "subtype": "prc2_2", "dir": -1, "marks": ("ub", "me3", "me3")}),
            ("prc2_1_pcl_epop_cpg_recruit", "PRC2.1 (PCL1-3/MTF2 + EPOP) Unmethylated CpG Island Targeting", "repressed", {"nucs": 3, "subtype": "prc2_1", "dir": 1, "marks": ("me3", "me2", "open")}),
            ("prc2_1_pali1_allosteric_boost", "PRC2.1-PALI1 Enhanced H3K27me3 Catalytic Spreading", "repressed", {"nucs": 4, "subtype": "prc2_1", "dir": 1, "marks": ("me3", "me3", "me2", "me1")}),
            ("prc2_h3k27m_oncohistone_poison", "H3K27M Oncohistone Sequestration and Poisoning of EZH2", "dynamic", {"nucs": 3, "subtype": "oncohistone", "dir": 1, "marks": ("me3", "open", "open")}),
            ("prc2_ezhip_catalytic_block", "EZHIP Endogenous Peptide Inhibiting PRC2 Spreading", "dynamic", {"nucs": 3, "subtype": "oncohistone", "dir": -1, "marks": ("open", "open", "me3")}),
            ("prc2_four_nuc_broad_domain", "Extended Four-Nucleosome Polycomb H3K27me3 Broad Domain", "repressed", {"nucs": 4, "subtype": "allosteric", "dir": 1, "marks": ("me3", "me3", "me3", "me2")}),
            ("prc2_four_nuc_prc2_2_spread", "Four-Nucleosome PRC2.2 Facultative Heterochromatin Wave", "repressed", {"nucs": 4, "subtype": "prc2_2", "dir": 1, "marks": ("me3", "me3", "me3", "me3")}),
            ("prc2_nucleation_pre_element", "Polycomb Response Element (PRE) Initial PRC2 Nucleation", "poised", {"nucs": 3, "subtype": "prc2_1", "dir": -1, "marks": ("open", "me3", "open")}),
            ("prc2_bivalent_stem_promoter", "Bivalent ESC Promoter PRC2 Co-Occupancy with H3K4me3", "poised", {"nucs": 3, "subtype": "prc2_2", "dir": 1, "marks": ("me3", "ac", "me3")}),
            ("prc2_ezh1_homeostatic_maint", "EZH1-PRC2 Low-Activity Homeostatic H3K27me3 Maintenance", "structural", {"nucs": 3, "subtype": "allosteric", "dir": 1, "marks": ("me2", "me2", "me2")}),
            ("prc2_eed_aromatic_cage_read", "EED WD40 Aromatic Cage Reading Pre-Existing H3K27me3", "structural", {"nucs": 2, "subtype": "allosteric", "dir": 1, "marks": ("me3", "me1")}),
            ("prc2_eed_jarid2_k116me3_mimic", "JARID2-K116me3 Methyl-Mimic Allosteric PRC2 Activation", "repressed", {"nucs": 2, "subtype": "prc2_2", "dir": 1, "marks": ("me3", "me3")}),
            ("prc2_h3k36me3_antagonism_stop", "Active H3K36me3 Halting PRC2 H3K27me3 Spreading", "active", {"nucs": 4, "subtype": "oncohistone", "dir": 1, "marks": ("me3", "me2", "ac", "ac")}),
            ("prc2_h3k27ac_mutually_exclusive", "H3K27ac Acetylation Blocking EZH2 Methylation", "active", {"nucs": 3, "subtype": "oncohistone", "dir": 1, "marks": ("me3", "ac", "ac")}),
            ("prc2_rna_eviction_active_gene", "Nascent RNA Binding Evicting PRC2 from Active Gene", "active", {"nucs": 3, "subtype": "prc2_1", "dir": -1, "marks": ("ac", "ac", "me2")}),
            ("prc2_tazemetostat_ezh2_inhib", "EZH2 Small-Molecule Inhibitor Blocking H3K27me3 Spread", "dynamic", {"nucs": 4, "subtype": "oncohistone", "dir": -1, "marks": ("open", "open", "me1", "me2")}),
            ("prc2_post_replication_restore", "Post-Replication PRC2 H3K27me3 Epigenetic Memory Restore", "dynamic", {"nucs": 4, "subtype": "allosteric", "dir": -1, "marks": ("me1", "me3", "me1", "me3")}),
            ("prc2_hox_gene_silencing_wave", "Hox Locus Developmental PRC2 Silencing Domain", "repressed", {"nucs": 4, "subtype": "prc2_2", "dir": -1, "marks": ("me2", "me3", "me3", "me3")}),
            ("prc2_two_nuc_dinucleosome_span", "PRC2 Bridging Across Adjacent Dinucleosome Linker", "structural", {"nucs": 2, "subtype": "prc2_1", "dir": 1, "marks": ("me3", "me2")}),
            ("prc2_two_nuc_reverse_span", "Reverse-Oriented PRC2 Dinucleosome Substrate Bridge", "structural", {"nucs": 2, "subtype": "prc2_2", "dir": -1, "marks": ("me2", "me3")}),
            ("prc2_de_novo_me1_to_me2", "Initial PRC2 H3K27me1 to H3K27me2 Conversion Step", "dynamic", {"nucs": 3, "subtype": "prc2_1", "dir": 1, "marks": ("me2", "me1", "me1")}),
            ("prc2_me2_to_me3_commitment", "Committed H3K27me2 to H3K27me3 Repressive Transition", "repressed", {"nucs": 3, "subtype": "allosteric", "dir": -1, "marks": ("me3", "me3", "me2")}),
        ],
    ),
    # 13. polycomb_prc1_compaction (25)
    (
        "polycomb_prc1_compaction",
        "proteins-molecules",
        ("polycomb", "prc1", "ring1b", "h2ak119ub1", "cbx", "polycomb_body"),
        ("GO:0035102", "GO:0031507"),
        [
            ("prc1_canonical_cprc1_cbx_read", "Canonical cPRC1 (CBX-PHC-BMI1-RING1B) Reading H3K27me3", "repressed", {"mode": "cprc1", "seed": 1}),
            ("prc1_variant_vprc1_rybp_kdm2b", "Variant vPRC1 (RYBP-KDM2B-RING1B) CpG Island Targeting", "repressed", {"mode": "vprc1", "seed": 1}),
            ("prc1_h2ak119ub1_deposition", "RING1B-BMI1 E3 Ligase Depositing H2AK119ub1", "repressed", {"mode": "cprc1", "seed": 2}),
            ("prc1_vprc1_pcgf1_init_ub", "PCGF1-vPRC1 Initiating De Novo H2AK119ub1 Domain", "dynamic", {"mode": "vprc1", "seed": 2}),
            ("prc1_vprc1_pcgf3_5_xist_link", "PCGF3/5-vPRC1 Linked to Xist Early Silencing", "repressed", {"mode": "vprc1", "seed": 3}),
            ("prc1_vprc1_pcgf6_germline_rep", "PCGF6-vPRC1 Repressing Meiotic Genes in Somatic Cells", "repressed", {"mode": "vprc1", "seed": 4}),
            ("prc1_cprc1_cbx2_phase_compact", "CBX2 Charged-IDR Mediated Chromatin Compaction", "repressed", {"mode": "cprc1", "seed": 3}),
            ("prc1_cprc1_cbx7_esc_selfrenew", "CBX7-cPRC1 Maintaining Pluripotent Repressive Domains", "poised", {"mode": "cprc1", "seed": 4}),
            ("prc1_cprc1_cbx8_differentiation", "CBX8-cPRC1 Lineage Differentiation Polycomb Complex", "dynamic", {"mode": "cprc1", "seed": 5}),
            ("prc1_polycomb_body_3nuc_core", "Compact 3-Nucleosome Polycomb Body Nuclear Cluster", "repressed", {"mode": "body", "nucs": 3, "seed": 1}),
            ("prc1_polycomb_body_4nuc_sam", "PHC SAM-Polymerized 4-Nucleosome Polycomb Body", "repressed", {"mode": "body", "nucs": 4, "seed": 2}),
            ("prc1_polycomb_body_5nuc_dense", "Dense 5-Nucleosome Phase-Separated Polycomb Body", "repressed", {"mode": "body", "nucs": 5, "seed": 3}),
            ("prc1_polycomb_body_hox_hub", "Clustered Hox-Locus Repressive Polycomb Body", "repressed", {"mode": "body", "nucs": 4, "seed": 4}),
            ("prc1_polycomb_body_bivalent", "Poised Bivalent Promoter Polycomb Condensate", "poised", {"mode": "body", "nucs": 3, "seed": 5}),
            ("prc1_polycomb_body_mature_xi", "Mature Inactive-X Associated Polycomb Body", "repressed", {"mode": "body", "nucs": 5, "seed": 6}),
            ("prc1_phc_long_range_bridge", "cPRC1 PHC Helical Oligomer Bridging Distant Polycomb Loci", "structural", {"mode": "bridge", "seed": 1}),
            ("prc1_mega_loop_repressive_arc", "Long-Range Repressive Polycomb Chromatin Loop", "repressed", {"mode": "bridge", "seed": 2}),
            ("prc1_hox_a_b_inter_locus_loop", "Inter-Locus Polycomb Loop Bridging Repressed Promoters", "repressed", {"mode": "bridge", "seed": 3}),
            ("prc1_ring1a_b_dual_compaction", "Non-Catalytic cPRC1 Structural Chromatin Compaction", "structural", {"mode": "bridge", "seed": 4}),
            ("prc1_bap1_pr_dub_deubiquitin", "BAP1 PR-DUB Antagonizing Excessive H2AK119ub1 Spread", "active", {"mode": "vprc1", "seed": 5}),
            ("prc1_cprc1_mel18_pcgf2_core", "MEL18 (PCGF2)-cPRC1 Developmental Silencing Complex", "repressed", {"mode": "cprc1", "seed": 6}),
            ("prc1_vprc1_yaf2_cofactor", "YAF2-Bound Variant PRC1 Ubiquitin Ligase", "repressed", {"mode": "vprc1", "seed": 6}),
            ("prc1_body_sam_oligomer_dissolve", "SAM-Domain Mutation Dissolving Polycomb Body", "dynamic", {"mode": "body", "nucs": 3, "seed": 7}),
            ("prc1_bridge_developmental_open", "Poised Developmental Polycomb Loop Ready for Release", "poised", {"mode": "bridge", "seed": 5}),
            ("prc1_body_epigenetic_silencing", "Constitutively Silenced 5-Node Polycomb Domain", "repressed", {"mode": "body", "nucs": 5, "seed": 8}),
        ],
    ),
    # 14. hp1_phase_droplet (25)
    (
        "hp1_phase_droplet",
        "proteins-molecules",
        ("hp1", "h3k9me3", "phase_separation", "llps", "constitutive_heterochromatin"),
        ("GO:0031507", "GO:0034968"),
        [
            ("hp1_alpha_llps_droplet_core", "HP1alpha Phase-Separated H3K9me3 Heterochromatin Droplet", "repressed", {"mode": "droplet", "hp1": 3, "size": 39, "seed": 1}),
            ("hp1_dense_four_dimer_condensate", "High-Concentration HP1 Four-Dimer Heterochromatin Droplet", "repressed", {"mode": "droplet", "hp1": 4, "size": 41, "seed": 2}),
            ("hp1_compact_chromocenter_foci", "Compact Pericentromeric HP1 Chromocenter Focus", "repressed", {"mode": "droplet", "hp1": 3, "size": 34, "seed": 3}),
            ("hp1_nascent_two_dimer_seed", "Nascent Two-Dimer HP1 Phase-Separation Nucleation Seed", "dynamic", {"mode": "droplet", "hp1": 2, "size": 32, "seed": 4}),
            ("hp1_beta_structural_condensate", "HP1beta Structural Constitutive Heterochromatin Droplet", "structural", {"mode": "droplet", "hp1": 3, "size": 38, "seed": 5}),
            ("hp1_gamma_intronic_condensate", "HP1gamma Gene-Body H3K9me3 Mini-Condensate", "poised", {"mode": "droplet", "hp1": 2, "size": 35, "seed": 6}),
            ("hp1_phospho_nt_llps_boost", "N-Terminal Phosphorylation Enhancing HP1alpha LLPS", "dynamic", {"mode": "droplet", "hp1": 4, "size": 40, "seed": 7}),
            ("hp1_suv39h1_read_write_droplet", "SUV39H1-HP1 Self-Reinforcing H3K9me3 Droplet", "repressed", {"mode": "droplet", "hp1": 4, "size": 37, "seed": 8}),
            ("hp1_pericentromere_satellite", "Pericentromeric Major-Satellite HP1 Heterochromatin", "repressed", {"mode": "pericentromere", "hp1": 3, "size": 40, "seed": 1}),
            ("hp1_pericentromere_dense_pack", "Dense 4-Dimer Pericentromeric HP1 Chromocenter", "repressed", {"mode": "pericentromere", "hp1": 4, "size": 42, "seed": 2}),
            ("hp1_pericentromere_rna_stabilized", "Satellite-RNA Stabilized HP1 Hinge Heterochromatin", "structural", {"mode": "pericentromere", "hp1": 3, "size": 36, "seed": 3}),
            ("hp1_pericentromere_kmt5b_h4k20", "HP1-Recruited SUV420H H4K20me3 Pericentromeric Domain", "repressed", {"mode": "pericentromere", "hp1": 2, "size": 38, "seed": 4}),
            ("hp1_droplet_coalescence_fusion", "Liquid-Like Fusion of Twin HP1 Heterochromatin Droplets", "dynamic", {"mode": "fusion", "seed": 1}),
            ("hp1_chromocenter_merging", "Post-Mitotic Chromocenter Coalescence via HP1 LLPS", "dynamic", {"mode": "fusion", "seed": 2}),
            ("hp1_droplet_fission_mitosis", "Mitotic H3S10ph-Triggered HP1 Droplet Disassembly", "dynamic", {"mode": "fusion", "seed": 3}),
            ("hp1_dual_domain_maturation", "Viscoelastic Gel Maturation of Merging HP1 Droplets", "repressed", {"mode": "fusion", "seed": 4}),
            ("hp1_dimer_triple_fiber_bridge", "HP1 Chromoshadow Dimers Cross-Linking Twin Chromatin Fibers", "structural", {"mode": "bridge", "hp1": 3}),
            ("hp1_dimer_dual_fiber_zipper", "Dual HP1 Dimers Zipping Parallel H3K9me3 Fibers", "repressed", {"mode": "bridge", "hp1": 2}),
            ("hp1_dimer_single_nucleosome_lock", "Single HP1 Dimer Bridging Adjacent H3K9me3 Nucleosomes", "structural", {"mode": "bridge", "hp1": 1}),
            ("hp1_swi6_fission_yeast_bridge", "Swi6/HP1 Oligomer Polymer Bridging Heterochromatin", "repressed", {"mode": "bridge", "hp1": 3}),
            ("hp1_kap1_pxvxl_recruitment", "HP1 Chromoshadow PxVxL Binding to KAP1 Scaffold", "repressed", {"mode": "bridge", "hp1": 2}),
            ("hp1_dnmt3b_crosslink_silencing", "HP1-Recruited DNMT3B Reinforcing Heterochromatin", "repressed", {"mode": "droplet", "hp1": 3, "size": 41, "seed": 9}),
            ("hp1_senescence_foci_coalesce", "Senescence Heterochromatin Foci HP1 Coalescence", "repressed", {"mode": "fusion", "seed": 5}),
            ("hp1_telomeric_subtelomere_cap", "Subtelomeric HP1-H3K9me3 Heterochromatin Compartment", "repressed", {"mode": "pericentromere", "hp1": 4, "size": 35, "seed": 5}),
            ("hp1_relaxed_euchromatic_edge", "HP1 Heterochromatin Boundary Facing Active Euchromatin", "poised", {"mode": "droplet", "hp1": 2, "size": 36, "seed": 10}),
        ],
    ),
    # 15. epigenetic_writer_reader_eraser (25)
    (
        "epigenetic_writer_reader_eraser",
        "proteins-molecules",
        ("epigenetic_enzymes", "writer", "reader", "eraser", "hat", "hdac", "kmt", "kdm"),
        ("GO:0016573", "GO:0034968", "GO:0016575"),
        [
            ("epi_triad_acetylation_cycle", "Epigenetic Writer-Reader-Eraser Histone Acetylation Triad", "active", {"focus": "triad", "mark": "ac", "seed": 1}),
            ("epi_triad_methylation_cycle", "Epigenetic Writer-Reader-Eraser Histone Methylation Triad", "structural", {"focus": "triad", "mark": "me3", "seed": 2}),
            ("epi_triad_ubiquitin_cycle", "Histone Ubiquitination Writer-Reader-DUB Triad", "dynamic", {"focus": "triad", "mark": "ub", "seed": 3}),
            ("epi_triad_phosphorylation_cycle", "Histone Kinase-Reader-Phosphatase Signaling Triad", "dynamic", {"focus": "triad", "mark": "ph", "seed": 4}),
            ("epi_triad_monomethyl_enhancer", "Enhancer H3K4me1 Writer-Reader-Eraser Equilibrium", "poised", {"focus": "triad", "mark": "me1", "seed": 5}),
            ("epi_writer_hat_p300_cbp", "Histone Acetyltransferase (HAT / p300-CBP) Writer Complex", "active", {"focus": "writer", "mark": "ac", "seed": 1}),
            ("epi_writer_kmt2a_mll1_h3k4me3", "KMT2A/MLL1 COMPASS H3K4me3 Methyltransferase Writer", "active", {"focus": "writer", "mark": "me3", "seed": 2}),
            ("epi_writer_setd2_h3k36me3", "SETD2 H3K36me3 Gene-Body Methyltransferase Writer", "active", {"focus": "writer", "mark": "me3", "seed": 3}),
            ("epi_writer_suv39h1_h3k9me3", "SUV39H1 H3K9me3 Heterochromatin Methyltransferase", "repressed", {"focus": "writer", "mark": "me3", "seed": 4}),
            ("epi_writer_prmt5_arginine_me2", "PRMT5 Histone Arginine Symmetric Dimethyltransferase", "repressed", {"focus": "writer", "mark": "me2", "seed": 5}),
            ("epi_writer_dot1l_h3k79me", "DOT1L Non-SET Domain H3K79 Methyltransferase", "active", {"focus": "writer", "mark": "me2", "seed": 6}),
            ("epi_writer_aurora_b_h3s10ph", "Aurora B Mitotic Histone H3S10 Kinase Writer", "dynamic", {"focus": "writer", "mark": "ph", "seed": 7}),
            ("epi_reader_bromodomain_ac", "Bromodomain (BRD4/BET) Acetylated-Lysine Reader Pocket", "active", {"focus": "reader", "mark": "ac", "seed": 1}),
            ("epi_reader_chromodomain_me3", "Chromodomain (HP1/CBX) Trimethyl-Lysine Reader Cage", "repressed", {"focus": "reader", "mark": "me3", "seed": 2}),
            ("epi_reader_phd_finger_h3k4me3", "PHD Finger Domain Reading Active H3K4me3 Tail", "active", {"focus": "reader", "mark": "me3", "seed": 3}),
            ("epi_reader_tudor_domain_me2", "Tandem Tudor Domain (53BP1) Reading H4K20me2", "structural", {"focus": "reader", "mark": "me2", "seed": 4}),
            ("epi_reader_pwwp_h3k36me3", "PWWP Domain (DNMT3B/NSD2) Reading H3K36me3", "structural", {"focus": "reader", "mark": "me3", "seed": 5}),
            ("epi_reader_yeats_crotonyl", "YEATS Domain Reader Recognizing Histone Crotonylation", "active", {"focus": "reader", "mark": "cr", "seed": 6}),
            ("epi_eraser_hdac1_2_deacetylase", "Class I HDAC1/2 Zinc-Dependent Histone Deacetylase Eraser", "repressed", {"focus": "eraser", "mark": "ac", "seed": 1}),
            ("epi_eraser_sirt1_nad_deacetyl", "SIRT1 NAD+-Dependent Sirtuin Histone Deacetylase", "repressed", {"focus": "eraser", "mark": "ac", "seed": 2}),
            ("epi_eraser_lsd1_kdm1a_flavin", "LSD1 (KDM1A) FAD-Dependent H3K4me1/2 Demethylase Eraser", "repressed", {"focus": "eraser", "mark": "me2", "seed": 3}),
            ("epi_eraser_jmjd3_kdm6b_h3k27", "KDM6B (JMJD3) Jumonji H3K27me3 Demethylase Eraser", "active", {"focus": "eraser", "mark": "me3", "seed": 4}),
            ("epi_epidrug_bet_bromodomain_i", "BET Bromodomain Small-Molecule Inhibitor Blocking Reader", "dynamic", {"focus": "inhibitor", "mark": "ac", "inhib_target": "reader", "seed": 1}),
            ("epi_epidrug_hdac_inhibitor", "HDAC Inhibitor Blocking Histone Deacetylase Active Site", "active", {"focus": "inhibitor", "mark": "ac", "inhib_target": "eraser", "seed": 2}),
            ("epi_epidrug_kmt_sam_competitor", "SAM-Competitive KMT Inhibitor Blocking Histone Writer", "dynamic", {"focus": "inhibitor", "mark": "me3", "inhib_target": "writer", "seed": 3}),
        ],
    ),
    # 16. cpg_methylation_track (25)
    (
        "cpg_methylation_track",
        "dna-rna-crispr",
        ("cpg_island", "dna_methylation", "5mc", "dnmt1", "dnmt3a", "epigenetics"),
        ("GO:0006306", "SO:0000327"),
        [
            ("cpg_unmethylated_active_cgi", "Unmethylated Active Promoter CpG Island", "active", {"mode": "island", "pattern": (0, 0, 0, 0, 0, 0, 0), "tss_active": True}),
            ("cpg_hypermethylated_silenced", "Hypermethylated 5mC Silenced Promoter CpG Island", "repressed", {"mode": "island", "pattern": (1, 1, 1, 1, 1, 1, 1), "tss_active": False}),
            ("cpg_partial_mosaic_methylation", "Mosaic Partially Methylated Promoter CpG Island", "poised", {"mode": "island", "pattern": (0, 1, 0, 1, 1, 0, 1), "tss_active": True}),
            ("cpg_tumor_suppressor_silencing", "Cancer Hypermethylated Tumor-Suppressor CpG Island", "repressed", {"mode": "island", "pattern": (1, 1, 1, 1, 1, 1), "tss_active": False}),
            ("cpg_shore_differential_dmr", "CpG Island Shore Differentially Methylated Region (DMR)", "dynamic", {"mode": "shore", "pattern": (1, 1, 0, 0, 0, 1, 1), "tss_active": True}),
            ("cpg_shore_silenced_spread", "CpG Shore Methylation Spreading into Promoter Core", "repressed", {"mode": "shore", "pattern": (1, 1, 1, 1, 0, 1, 1), "tss_active": False}),
            ("cpg_5hmc_enriched_active_enh", "5hmC-Enriched Active Regulatory CpG Track", "active", {"mode": "island", "pattern": (2, 0, 2, 2, 0, 2, 0), "tss_active": True}),
            ("cpg_mixed_5mc_5hmc_bivalent", "Mixed 5mC and 5hmC Epigenetic Transition Track", "poised", {"mode": "island", "pattern": (1, 2, 0, 2, 1, 2, 0), "tss_active": True}),
            ("cpg_dnmt1_uhrf1_maintenance", "DNMT1-UHRF1 Hemimethylated DNA Maintenance Methylation", "structural", {"mode": "dnmt1_maint", "pattern": (1, 0, 1, 1, 0, 1), "double_strand": True}),
            ("cpg_dnmt1_post_repl_dense", "Post-Replication DNMT1 Copying Dense 5mC Array", "structural", {"mode": "dnmt1_maint", "pattern": (1, 1, 1, 1, 1, 1), "double_strand": True}),
            ("cpg_dnmt1_hemimethyl_sparse", "Sparse Hemimethylated CpG Maintenance Recognition", "dynamic", {"mode": "dnmt1_maint", "pattern": (0, 1, 0, 0, 1, 0), "double_strand": True}),
            ("cpg_dnmt3a_3l_de_novo_tetramer", "DNMT3A-DNMT3L De Novo DNA Methylation Tetramer", "repressed", {"mode": "dnmt3_denovo", "pattern": (1, 0, 1, 0, 1, 0, 1), "double_strand": True}),
            ("cpg_dnmt3b_gene_body_5mc", "DNMT3B Gene-Body De Novo CpG Methylation", "structural", {"mode": "dnmt3_denovo", "pattern": (1, 1, 1, 1, 1, 1, 1), "double_strand": False}),
            ("cpg_dnmt3a_early_embryo_wave", "Embryonic De Novo Methylation Wave by DNMT3A/3B", "dynamic", {"mode": "dnmt3_denovo", "pattern": (0, 1, 1, 0, 1, 1), "double_strand": True}),
            ("cpg_dnmt3a_unmethylated_target", "DNMT3A Docking on Unmethylated CpG Target Duplex", "dynamic", {"mode": "dnmt3_denovo", "pattern": (0, 0, 0, 0, 0, 0), "double_strand": True}),
            ("cpg_symmetric_double_strand_5mc", "Symmetrically Methylated Double-Stranded CpG Locus", "repressed", {"mode": "island", "pattern": (1, 1, 1, 1, 1), "tss_active": False, "double_strand": True}),
            ("cpg_unmethylated_double_strand", "Symmetrically Unmethylated Active CpG Duplex", "active", {"mode": "island", "pattern": (0, 0, 0, 0, 0), "tss_active": True, "double_strand": True}),
            ("cpg_canyon_valley_unmethylated", "DNA Methylation Canyon (DMC) Spanning Developmental Gene", "poised", {"mode": "shore", "pattern": (1, 0, 0, 0, 0, 0, 1), "tss_active": True}),
            ("cpg_pmd_partially_methyl_domain", "Partially Methylated Domain (PMD) Hypomethylated Tract", "repressed", {"mode": "island", "pattern": (1, 0, 0, 1, 0, 0, 1), "tss_active": False}),
            ("cpg_5aza_decitabine_hypometh", "DNMT-Inhibitor Induced Global CpG Hypomethylation", "active", {"mode": "island", "pattern": (0, 0, 1, 0, 0, 0), "tss_active": True}),
            ("cpg_non_cpg_cah_neural_meth", "Neuronal Non-CpG (mCA/mCH) Asymmetric Methylation", "structural", {"mode": "island", "pattern": (1, 0, 1, 1, 0, 0, 1), "tss_active": True, "double_strand": True}),
            ("cpg_dense_8site_hypermethyl", "High-Density 8-CpG Hypermethylated Silencer Island", "repressed", {"mode": "island", "pattern": (1, 1, 1, 1, 1, 1, 1, 1), "tss_active": False}),
            ("cpg_dense_8site_active_cgi", "High-Density 8-CpG Unmethylated Housekeeping Promoter", "active", {"mode": "island", "pattern": (0, 0, 0, 0, 0, 0, 0, 0), "tss_active": True}),
            ("cpg_shore_5hmc_boundary_guard", "5hmC Guarding CpG Island Shore Against Methylation Drift", "active", {"mode": "shore", "pattern": (1, 2, 0, 0, 0, 2, 1), "tss_active": True}),
            ("cpg_epigenetic_clock_drift", "Age-Associated CpG Epigenetic Clock Methylation Drift", "dynamic", {"mode": "shore", "pattern": (1, 0, 1, 1, 0, 1), "tss_active": True, "double_strand": True}),
        ],
    ),
    # 17. tet_demethylation_cascade (25)
    (
        "tet_demethylation_cascade",
        "dna-rna-crispr",
        ("tet_enzymes", "demethylation", "5hmc", "5fc", "5cac", "tdg", "ber"),
        ("GO:0080111", "GO:0006306"),
        [
            ("tet_full_oxidative_cascade", "Full TET Oxidative Demethylation Cascade (5mC to C)", "active", {"mode": "cascade", "stage": 4, "helix": True}),
            ("tet_step1_5mc_to_5hmc", "TET Step 1 Oxidation: 5-Methylcytosine to 5hmC", "dynamic", {"mode": "cascade", "stage": 1, "helix": True}),
            ("tet_step2_5hmc_to_5fc", "TET Step 2 Oxidation: 5hmC to 5-Formylcytosine (5fC)", "dynamic", {"mode": "cascade", "stage": 2, "helix": True}),
            ("tet_step3_5fc_to_5cac", "TET Step 3 Oxidation: 5fC to 5-Carboxylcytosine (5caC)", "dynamic", {"mode": "cascade", "stage": 3, "helix": True}),
            ("tet_linear_track_full_cycle", "Linear Genomic Track of TET Iterative Cytosine Oxidation", "active", {"mode": "cascade", "stage": 4, "helix": False}),
            ("tet_linear_step1_5hmc", "Linear 5mC to 5hmC Hydroxymethylation Transition", "dynamic", {"mode": "cascade", "stage": 1, "helix": False}),
            ("tet_linear_step2_5fc", "Linear 5hmC to 5fC Iterative Oxidation Track", "dynamic", {"mode": "cascade", "stage": 2, "helix": False}),
            ("tet_linear_step3_5cac", "Linear 5fC to 5caC Terminal Oxidation Track", "dynamic", {"mode": "cascade", "stage": 3, "helix": False}),
            ("tet_tdg_ber_5cac_excision", "TDG Glycosylase Excising 5caC Followed by BER to C", "active", {"mode": "ber_tdg", "stage": 4}),
            ("tet_tdg_ber_5fc_excision", "TDG Glycosylase Excising 5fC for Base Excision Repair", "active", {"mode": "ber_tdg", "stage": 3}),
            ("tet_tdg_ap_site_pol_beta", "APE1 and Pol Beta Restoring Unmodified Cytosine in BER", "dynamic", {"mode": "ber_tdg", "stage": 2}),
            ("tet_tdg_coupled_active_erase", "Coupled TET-TDG Active DNA Demethylation Complex", "active", {"mode": "ber_tdg", "stage": 1}),
            ("tet_passive_replication_dilute", "Replication-Dependent Passive Dilution of 5mC/5hmC", "dynamic", {"mode": "passive_dilute", "stage": 2}),
            ("tet_passive_zygotic_paternal", "Zygotic Paternal Pronucleus 5hmC Passive Demethylation", "dynamic", {"mode": "passive_dilute", "stage": 3}),
            ("tet_passive_pgc_reprogramming", "Primordial Germ Cell Global DNA Demethylation Wave", "active", {"mode": "passive_dilute", "stage": 4}),
            ("tet_passive_dnmt1_exclusion", "5hmC Blocking DNMT1 Maintenance Driving Passive Dilution", "dynamic", {"mode": "passive_dilute", "stage": 1}),
            ("tet1_promoter_cgi_guardian", "TET1 Guarding Unmethylated Promoter CpG Islands", "active", {"mode": "cascade", "stage": 4, "helix": True}),
            ("tet2_enhancer_activation", "TET2 Catalyzing Active Enhancer 5hmC Demethylation", "active", {"mode": "cascade", "stage": 2, "helix": True}),
            ("tet3_oocyte_reprogramming", "TET3 Maternal Enzyme Oxidizing Paternal Genome 5mC", "dynamic", {"mode": "cascade", "stage": 1, "helix": True}),
            ("tet_vitamin_c_cofactor_boost", "Ascorbate-Enhanced Fe(II) TET Catalytic Turnover", "active", {"mode": "cascade", "stage": 3, "helix": True}),
            ("tet_2hg_oncometabolite_block", "2-Hydroxyglutarate Inhibiting alpha-KG Dependent TET", "repressed", {"mode": "cascade", "stage": 1, "helix": False}),
            ("tet_stable_5hmc_neuronal_mark", "Stable 5hmC Epigenetic Mark in Post-Mitotic Neurons", "structural", {"mode": "cascade", "stage": 2, "helix": False}),
            ("tet_tdg_ber_gadd45a_scaffold", "GADD45A Scaffolding TDG-Mediated Active Demethylation", "active", {"mode": "ber_tdg", "stage": 4}),
            ("tet_passive_esc_2i_naive_reset", "Naive Pluripotent State Passive Methylome Erasure", "active", {"mode": "passive_dilute", "stage": 4}),
            ("tet_5fc_5cac_pausing_pol2", "5fC/5caC Oxidative Bases Modulating RNA Pol II Elongation", "poised", {"mode": "cascade", "stage": 3, "helix": True}),
        ],
    ),
    # 18. imprinting_icr_alleles (25)
    (
        "imprinting_icr_alleles",
        "dna-rna-crispr",
        ("genomic_imprinting", "icr", "parent_of_origin", "ctcf", "h19_igf2", "allelic"),
        ("GO:0071514", "GO:0006306"),
        [
            ("imp_h19_igf2_canonical_pair", "H19/IGF2 Imprinting Control Region Maternal vs Paternal Alleles", "structural", {"mat_meth": False, "enhancers": 2, "shift": 0, "lnc": False}),
            ("imp_h19_igf2_with_lncrna", "H19 lncRNA Transcription on Unmethylated Maternal Allele", "active", {"mat_meth": False, "enhancers": 2, "shift": 0, "lnc": True}),
            ("imp_inverted_maternal_methyl", "Maternally Methylated ICR Allele-Specific Silencing", "repressed", {"mat_meth": True, "enhancers": 2, "shift": 0, "lnc": False}),
            ("imp_kcnq1ot1_lncrna_imprint", "KCNQ1OT1 Antisense lncRNA Imprinted Silencing Domain", "repressed", {"mat_meth": True, "enhancers": 2, "shift": 4, "lnc": True}),
            ("imp_igf2r_airn_imprint_locus", "IGF2R/Airn Reciprocal Imprinted Gene Cluster", "structural", {"mat_meth": True, "enhancers": 1, "shift": -4, "lnc": True}),
            ("imp_dlk1_dio3_meg3_cluster", "DLK1-DIO3 / MEG3 Paternally Methylated IG-DMR Locus", "structural", {"mat_meth": False, "enhancers": 2, "shift": 5, "lnc": True}),
            ("imp_pws_as_snurf_snrpn_icr", "Prader-Willi / Angelman Imprinting Center Allelic Control", "structural", {"mat_meth": True, "enhancers": 2, "shift": -5, "lnc": False}),
            ("imp_gnas_complex_imprint", "GNAS Locus Multi-Promoter Allele-Specific Imprinting", "poised", {"mat_meth": True, "enhancers": 1, "shift": 3, "lnc": False}),
            ("imp_bws_loss_of_imprinting", "Gain of Maternal ICR Methylation Causing Biallelic IGF2", "dynamic", {"mat_meth": True, "enhancers": 2, "shift": 6, "lnc": False}),
            ("imp_srs_hypomethylation_icr", "Loss of Paternal ICR Methylation Silencing IGF2", "repressed", {"mat_meth": False, "enhancers": 1, "shift": -6, "lnc": False}),
            ("imp_single_enhancer_icr_gate", "Single Distal Enhancer Gated by Allele-Specific CTCF", "structural", {"mat_meth": False, "enhancers": 1, "shift": 0, "lnc": False}),
            ("imp_single_enhancer_lnc_active", "Single Enhancer Driving Maternal Non-Coding Imprint RNA", "active", {"mat_meth": False, "enhancers": 1, "shift": 2, "lnc": True}),
            ("imp_zfp57_kap1_icr_protect", "ZFP57-KAP1 Protecting Methylated Imprinting Control Region", "repressed", {"mat_meth": False, "enhancers": 2, "shift": -3, "lnc": False}),
            ("imp_zfp445_early_embryo_maint", "ZFP445 Maintaining Germline DMR Methylation in Preimplantation", "structural", {"mat_meth": True, "enhancers": 2, "shift": 2, "lnc": False}),
            ("imp_noncanonical_h3k27me3_mat", "Non-Canonical Maternal H3K27me3-Dependent Genomic Imprinting", "repressed", {"mat_meth": True, "enhancers": 1, "shift": -2, "lnc": True}),
            ("imp_placental_specific_imprint", "Placental-Specific Allelic Enhancer-Promoter Imprinting", "active", {"mat_meth": False, "enhancers": 2, "shift": 6, "lnc": False}),
            ("imp_neuronal_isoform_imprint", "Brain-Specific Parent-of-Origin Allelic Expression", "active", {"mat_meth": True, "enhancers": 2, "shift": -6, "lnc": True}),
            ("imp_peg3_paternal_domain", "PEG3 Paternally Expressed Gene Imprinting Control", "structural", {"mat_meth": True, "enhancers": 1, "shift": 5, "lnc": False}),
            ("imp_grb10_reciprocal_loop", "GRB10 Tissue-Specific Reciprocal Imprinting Loop", "dynamic", {"mat_meth": False, "enhancers": 2, "shift": -5, "lnc": True}),
            ("imp_mest_peg1_maternal_dmr", "MEST/PEG1 Maternally Methylated Promoter DMR", "repressed", {"mat_meth": True, "enhancers": 1, "shift": 0, "lnc": False}),
            ("imp_rasgrf1_pirna_paternal_icr", "Rasgrf1 piRNA-Directed Paternal Germline Imprint", "repressed", {"mat_meth": False, "enhancers": 1, "shift": 4, "lnc": False}),
            ("imp_pgc_imprint_erasure_step", "Germline Imprint Erasure Resetting Parental Alleles", "dynamic", {"mat_meth": False, "enhancers": 1, "shift": -4, "lnc": True}),
            ("imp_uniparental_disomy_model", "Allelic Dosage Imbalance in Uniparental Disomy Locus", "dynamic", {"mat_meth": True, "enhancers": 2, "shift": -3, "lnc": False}),
            ("imp_ctcf_cohesin_maternal_loop", "Maternal Allele CTCF-Insulated Sub-TAD Loop", "structural", {"mat_meth": False, "enhancers": 2, "shift": 3, "lnc": False}),
            ("imp_paternal_bypass_enhancer", "Paternal Allele Methylated ICR Bypass Loop", "active", {"mat_meth": False, "enhancers": 2, "shift": -2, "lnc": True}),
        ],
    ),
    # 19. enhancer_promoter_mediator (25)
    (
        "enhancer_promoter_mediator",
        "dna-rna-crispr",
        ("enhancer", "promoter", "mediator", "rna_pol_ii", "condensate", "chromatin_loop"),
        ("GO:0006357", "SO:0000165", "SO:0000167"),
        [
            ("ep_loop_mediator_condensate", "Enhancer-Promoter Loop Bridged by Mediator and Pol II Condensate", "active", {"condensate": True, "tfs": 2, "rna": True, "dir": 1, "cohesin": False}),
            ("ep_loop_cohesin_stabilized", "Cohesin-Stabilized Enhancer-Promoter Mediator Loop", "active", {"condensate": True, "tfs": 2, "rna": True, "dir": 1, "cohesin": True}),
            ("ep_loop_right_distal_enhancer", "Downstream Distal Enhancer Looping Back to Promoter", "active", {"condensate": True, "tfs": 2, "rna": True, "dir": -1, "cohesin": False}),
            ("ep_loop_right_cohesin_bridge", "Downstream Cohesin-Anchored Enhancer-Promoter Loop", "active", {"condensate": True, "tfs": 2, "rna": True, "dir": -1, "cohesin": True}),
            ("ep_loop_three_tf_enhanceosome", "Cooperative Three-TF Enhanceosome Driving Mediator Bridge", "active", {"condensate": True, "tfs": 3, "rna": True, "dir": 1, "cohesin": False}),
            ("ep_loop_three_tf_right_side", "Downstream Three-TF Enhanceosome Transcriptional Hub", "active", {"condensate": True, "tfs": 3, "rna": True, "dir": -1, "cohesin": False}),
            ("ep_loop_single_tf_minimal", "Minimal Single-TF Enhancer-Promoter Activation Loop", "active", {"condensate": False, "tfs": 1, "rna": True, "dir": 1, "cohesin": False}),
            ("ep_loop_poised_preformed", "Preformed Poised Enhancer-Promoter Loop Without Nascent RNA", "poised", {"condensate": False, "tfs": 2, "rna": False, "dir": 1, "cohesin": True}),
            ("ep_loop_poised_right_preformed", "Preformed Downstream Enhancer-Promoter Contact", "poised", {"condensate": False, "tfs": 2, "rna": False, "dir": -1, "cohesin": True}),
            ("ep_loop_no_condensate_direct", "Direct Protein-Bridge Enhancer-Promoter Contact", "structural", {"condensate": False, "tfs": 2, "rna": True, "dir": 1, "cohesin": False}),
            ("ep_loop_no_condensate_cohesin", "Direct Cohesin-Mediator Enhancer-Promoter Tethering", "structural", {"condensate": False, "tfs": 2, "rna": True, "dir": 1, "cohesin": True}),
            ("ep_loop_mediator_idr_droplet", "MED1 Intrinsically Disordered Region Transcriptional Condensate", "active", {"condensate": True, "tfs": 3, "rna": True, "dir": 1, "cohesin": True}),
            ("ep_loop_pol2_ctd_phase_hub", "Pol II Unphosphorylated CTD Recruitment into Mediator Droplet", "active", {"condensate": True, "tfs": 1, "rna": False, "dir": 1, "cohesin": False}),
            ("ep_loop_bursting_on_state", "Transcriptional Bursting ON-State Active Enhancer Contact", "active", {"condensate": True, "tfs": 3, "rna": True, "dir": -1, "cohesin": True}),
            ("ep_loop_bursting_off_idle", "Transcriptional Bursting OFF-State Idle Enhancer Loop", "poised", {"condensate": True, "tfs": 1, "rna": False, "dir": -1, "cohesin": False}),
            ("ep_loop_silencer_repressed", "Silencer-Promoter Repressive Chromatin Loop", "repressed", {"condensate": False, "tfs": 1, "rna": False, "dir": 1, "cohesin": False}),
            ("ep_loop_ckm_kinase_module", "Mediator CDK8 Kinase Module Modulating Enhancer Output", "dynamic", {"condensate": False, "tfs": 3, "rna": False, "dir": 1, "cohesin": True}),
            ("ep_loop_ldb1_yy1_dimer_tether", "YY1/LDB1 Structural Protein Dimer Tethering E-P Loop", "structural", {"condensate": False, "tfs": 2, "rna": True, "dir": -1, "cohesin": False}),
            ("ep_loop_yy1_right_cohesin", "YY1-Cohesin Dual-Anchored Enhancer-Promoter Loop", "structural", {"condensate": False, "tfs": 2, "rna": True, "dir": -1, "cohesin": True}),
            ("ep_loop_single_tf_condensate", "Single Master-TF Nucleated Transcriptional Condensate", "active", {"condensate": True, "tfs": 1, "rna": True, "dir": 1, "cohesin": True}),
            ("ep_loop_single_tf_right_hub", "Downstream Master-TF Nucleated Condensate Hub", "active", {"condensate": True, "tfs": 1, "rna": True, "dir": -1, "cohesin": True}),
            ("ep_loop_three_tf_poised_cond", "Three-TF Poised Condensate Awaiting Pause Release", "poised", {"condensate": True, "tfs": 3, "rna": False, "dir": 1, "cohesin": False}),
            ("ep_loop_three_tf_direct_right", "Three-TF Direct Mediator Bridge Without Condensate", "active", {"condensate": False, "tfs": 3, "rna": True, "dir": -1, "cohesin": False}),
            ("ep_loop_promoter_proximal_tether", "Proximal Regulatory Element Mediator Bridge", "structural", {"condensate": False, "tfs": 1, "rna": True, "dir": -1, "cohesin": False}),
            ("ep_loop_poised_single_right", "Inactive Single-TF Downstream Contact Loop", "repressed", {"condensate": False, "tfs": 1, "rna": False, "dir": -1, "cohesin": True}),
        ],
    ),
    # 20. super_enhancer_cluster (25)
    (
        "super_enhancer_cluster",
        "dna-rna-crispr",
        ("super_enhancer", "brd4", "p300", "h3k27ac", "condensate", "rose"),
        ("SO:0000165", "GO:0045893"),
        [
            ("se_cluster_four_condensate", "Super-Enhancer Cluster with BRD4/p300 Transcriptional Condensate", "active", {"mode": "condensate", "constituents": 4, "disrupted": False}),
            ("se_cluster_five_dense_hub", "Dense Five-Constituent Super-Enhancer Condensate Hub", "active", {"mode": "condensate", "constituents": 5, "disrupted": False}),
            ("se_cluster_three_compact", "Compact Three-Constituent Super-Enhancer Cluster", "active", {"mode": "condensate", "constituents": 3, "disrupted": False}),
            ("se_jq1_bet_inhibitor_disrupt", "BET Inhibitor (JQ1) Disrupting BRD4 Super-Enhancer Condensate", "repressed", {"mode": "condensate", "constituents": 4, "disrupted": True}),
            ("se_bet_degrader_protac_loss", "BET Degrader Collapsing Five-Peak Super-Enhancer", "repressed", {"mode": "condensate", "constituents": 5, "disrupted": True}),
            ("se_three_peak_jq1_collapse", "Selective Collapse of Three-Constituent Oncogenic Super-Enhancer", "repressed", {"mode": "condensate", "constituents": 3, "disrupted": True}),
            ("se_linear_four_stitched_array", "Linear Stitched Four-Constituent Super-Enhancer Array", "active", {"mode": "linear_array", "constituents": 4, "disrupted": False}),
            ("se_linear_five_stitched_array", "Extended Five-Constituent H3K27ac Super-Enhancer Domain", "active", {"mode": "linear_array", "constituents": 5, "disrupted": False}),
            ("se_linear_three_stretch_enh", "Stretch Enhancer Three-Peak p300/BRD4 Array", "active", {"mode": "linear_array", "constituents": 3, "disrupted": False}),
            ("se_linear_disrupted_p300i", "p300/CBP Catalytic Inhibitor Silencing Super-Enhancer Array", "repressed", {"mode": "linear_array", "constituents": 4, "disrupted": True}),
            ("se_rose_hockey_stick_plot", "ROSE Super-Enhancer Rank Hockey-Stick Inflection Curve", "structural", {"mode": "rose_curve", "constituents": 4, "seed": 1}),
            ("se_rose_five_top_oncogenes", "ROSE Curve Calling Top Five Oncogenic Super-Enhancers", "active", {"mode": "rose_curve", "constituents": 5, "seed": 2}),
            ("se_rose_three_lineage_drivers", "ROSE Curve Highlighting Lineage-Identity Super-Enhancers", "active", {"mode": "rose_curve", "constituents": 3, "seed": 3}),
            ("se_rose_brd4_signal_rank", "BRD4 Occupancy Rank Ordering of Super-Enhancers", "structural", {"mode": "rose_curve", "constituents": 4, "seed": 4}),
            ("se_rose_med1_signal_rank", "MED1 Signal Rank Ordering of Super-Enhancers", "structural", {"mode": "rose_curve", "constituents": 5, "seed": 5}),
            ("se_myc_oncogene_super_enhancer", "MYC Oncogene Hijacked Super-Enhancer Condensate", "active", {"mode": "condensate", "constituents": 5, "disrupted": False, "seed": 2}),
            ("se_esc_oct4_sox2_nanog_se", "Pluripotency Master-TF Super-Enhancer Condensate", "active", {"mode": "condensate", "constituents": 4, "disrupted": False, "seed": 3}),
            ("se_immune_cytokine_se_hub", "T-Cell Lineage Cytokine Super-Enhancer Cluster", "active", {"mode": "condensate", "constituents": 3, "disrupted": False, "seed": 4}),
            ("se_cdk7_thz1_transcript_block", "CDK7 Inhibition Disrupting Super-Enhancer-Driven Transcription", "repressed", {"mode": "linear_array", "constituents": 5, "disrupted": True, "seed": 2}),
            ("se_16_hexanediol_dissolution", "Phase-Separated Super-Enhancer Droplet Dissolution", "dynamic", {"mode": "condensate", "constituents": 4, "disrupted": True, "seed": 3}),
            ("se_poised_primed_super_cluster", "Primed Pre-Active Super-Enhancer Cluster in Progenitors", "poised", {"mode": "linear_array", "constituents": 4, "disrupted": False, "seed": 4}),
            ("se_crc_core_regulatory_circuit", "Core Regulatory Circuitry (CRC) Auto-Regulatory Super-Enhancer", "active", {"mode": "condensate", "constituents": 5, "disrupted": False, "seed": 5}),
            ("se_rose_h3k27ac_differential", "Differential ROSE Super-Enhancer Gain Curve", "dynamic", {"mode": "rose_curve", "constituents": 3, "seed": 6}),
            ("se_linear_three_silenced_array", "Decommissioned Three-Constituent Super-Enhancer", "repressed", {"mode": "linear_array", "constituents": 3, "disrupted": True, "seed": 5}),
            ("se_rose_p300_rank_inflection", "p300 ChIP-seq Rank Curve Identifying Super-Enhancers", "structural", {"mode": "rose_curve", "constituents": 4, "seed": 7}),
        ],
    ),
]


CATALOG_GROUPS_B: List[Tuple[str, str, Tuple[str, ...], Tuple[str, ...], List[Tuple[str, str, str, Dict[str, Any]]]]] = [
    # 21. pioneer_tf_nucleosome (25)
    (
        "pioneer_tf_nucleosome",
        "proteins-molecules",
        ("pioneer_tf", "foxa1", "oct4", "sox2", "gata3", "nucleosome", "chromatin_opening"),
        ("GO:0006357", "GO:0000786"),
        [
            ("pioneer_foxa1_dyad_engage", "FOXA1 Winged-Helix Pioneer Factor Engaging Nucleosome Dyad", "active", {"stage": "engage", "tf_shape": "winged", "side": 0}),
            ("pioneer_foxa1_displace_h1", "FOXA1 Displacing Linker Histone H1 from Compact Chromatin", "active", {"stage": "displace_h1", "tf_shape": "winged", "side": 0}),
            ("pioneer_foxa1_open_settler", "FOXA1 Opening Nucleosomal DNA to Recruit Settler TF", "active", {"stage": "open_settler", "tf_shape": "winged", "side": -1}),
            ("pioneer_foxa1_scanning_gyre", "FOXA1 Rotational Scanning Along Nucleosomal DNA Gyre", "dynamic", {"stage": "scan", "tf_shape": "winged", "side": 1}),
            ("pioneer_foxa2_left_gyre_bind", "FOXA2 Binding Solvent-Exposed Left Nucleosome Gyre", "active", {"stage": "engage", "tf_shape": "winged", "side": -1}),
            ("pioneer_foxa3_right_gyre_bind", "FOXA3 Binding Right Nucleosome Entry Gyre", "active", {"stage": "engage", "tf_shape": "winged", "side": 1}),
            ("pioneer_oct4_sox2_dyad_engage", "OCT4-SOX2 Heterodimer Pioneer Factors on Nucleosomal DNA", "active", {"stage": "engage", "tf_shape": "pou_hmg", "side": 0}),
            ("pioneer_oct4_sox2_displace_h1", "OCT4-SOX2 Displacing H1 During Reprogramming", "active", {"stage": "displace_h1", "tf_shape": "pou_hmg", "side": 0}),
            ("pioneer_oct4_sox2_settler_rec", "OCT4-SOX2 Recruiting NANOG Settler TF to Open Enhancer", "active", {"stage": "open_settler", "tf_shape": "pou_hmg", "side": 0}),
            ("pioneer_oct4_left_entry_bind", "OCT4 POU-Domain Engaging Nucleosome Entry DNA", "active", {"stage": "engage", "tf_shape": "pou_hmg", "side": -1}),
            ("pioneer_sox2_hmg_bend_gyre", "SOX2 HMG-Box Bending Nucleosomal Minor Groove", "dynamic", {"stage": "scan", "tf_shape": "pou_hmg", "side": 1}),
            ("pioneer_sox9_chondro_open", "SOX9 Pioneer Factor Opening Lineage Enhancer Nucleosome", "active", {"stage": "open_settler", "tf_shape": "pou_hmg", "side": -1}),
            ("pioneer_klf4_znf_nucleosome", "KLF4 Zinc-Finger Pioneer Factor Binding Partial Motif", "active", {"stage": "engage", "tf_shape": "znf", "side": 0}),
            ("pioneer_gata3_znf_enhancer", "GATA3 Zinc-Finger Pioneer Factor Engaging Closed Chromatin", "active", {"stage": "engage", "tf_shape": "znf", "side": -1}),
            ("pioneer_gata4_displace_h1", "GATA4 Displacing Linker Histone at Hepatic Enhancer", "active", {"stage": "displace_h1", "tf_shape": "znf", "side": 0}),
            ("pioneer_gata3_open_er_alpha", "GATA3 Opening Chromatin for Estrogen Receptor Recruitment", "active", {"stage": "open_settler", "tf_shape": "znf", "side": 0}),
            ("pioneer_pu1_ets_myeloid_open", "PU.1 (SPI1) Myeloid Pioneer Factor Opening Macrophage Enhancer", "active", {"stage": "open_settler", "tf_shape": "winged", "side": 0}),
            ("pioneer_ascl1_neural_reprog", "ASCL1 Neurogenic Pioneer Factor Scanning Closed Chromatin", "dynamic", {"stage": "scan", "tf_shape": "znf", "side": 0}),
            ("pioneer_pax7_pituitary_open", "PAX7 Pioneer Factor Awakening Poised Melanotrope Enhancer", "poised", {"stage": "engage", "tf_shape": "znf", "side": 1}),
            ("pioneer_p53_nucleosome_edge", "p53 Engaging Edge-Positioned Motif on Wrapped Nucleosome", "dynamic", {"stage": "displace_h1", "tf_shape": "znf", "side": -1}),
            ("pioneer_zelda_zga_embryo", "Zelda-Like Zygotic Genome Activation Pioneer Factor", "active", {"stage": "open_settler", "tf_shape": "znf", "side": -1}),
            ("pioneer_ebf1_bcell_commitment", "EBF1 B-Cell Lineage Pioneer Opening Silent Enhancer", "active", {"stage": "displace_h1", "tf_shape": "pou_hmg", "side": -1}),
            ("pioneer_cebpa_hemato_open", "CEBPA Hematopoietic Pioneer Factor Nucleosome Engagement", "active", {"stage": "scan", "tf_shape": "winged", "side": -1}),
            ("pioneer_gr_steroid_accessible", "Glucocorticoid Receptor Engaging Rotational Nucleosome Motif", "dynamic", {"stage": "scan", "tf_shape": "znf", "side": 1}),
            ("pioneer_mitotic_bookmark_foxa1", "Mitotic Bookmarking Pioneer TF Retained on Condensed Dyad", "poised", {"stage": "displace_h1", "tf_shape": "winged", "side": 1}),
        ],
    ),
    # 22. pol2_promoter_pausing (25)
    (
        "pol2_promoter_pausing",
        "dna-rna-crispr",
        ("rna_pol_ii", "promoter_pausing", "nelf", "dsif", "p_tefb", "cdk9", "elongation"),
        ("GO:0006368", "GO:0006357"),
        [
            ("pol2_nelf_dsif_paused_state", "RNA Pol II Promoter-Proximal Pausing by NELF and DSIF", "poised", {"state": "paused", "phos": 2, "shift": 0}),
            ("pol2_paused_ser5p_dense", "Hyper-Ser5P CTD Paused RNA Pol II at +40 bp Downstream", "poised", {"state": "paused", "phos": 3, "shift": 3}),
            ("pol2_paused_early_25bp", "Early +25 bp Promoter-Proximal Paused RNA Pol II", "poised", {"state": "paused", "phos": 1, "shift": -5}),
            ("pol2_paused_plus1_nuc_barrier", "RNA Pol II Stalled Against Positioned +1 Nucleosome", "poised", {"state": "paused", "phos": 2, "shift": 6}),
            ("pol2_paused_heatshock_poised", "Heat-Shock Gene Poised Promoter-Paused RNA Pol II", "poised", {"state": "paused", "phos": 1, "shift": 2}),
            ("pol2_paused_developmental_sync", "Synchronously Paused Developmental Promoter Pol II", "poised", {"state": "paused", "phos": 3, "shift": -3}),
            ("pol2_ptefb_cdk9_pause_release", "P-TEFb (CDK9/CycT1) Triggering Pause Release and NELF Eviction", "active", {"state": "release", "phos": 3, "shift": 0}),
            ("pol2_ptefb_brd4_recruited", "BRD4-Recruited P-TEFb Phosphorylating Pol II Ser2P CTD", "active", {"state": "release", "phos": 2, "shift": 4}),
            ("pol2_ptefb_sec_super_elong", "Super Elongation Complex (SEC/AFF4/ELL2) Pause Release", "active", {"state": "release", "phos": 3, "shift": -4}),
            ("pol2_ptefb_7sk_snrn_liberation", "Active P-TEFb Released from 7SK snRNP Activating Pol II", "active", {"state": "release", "phos": 2, "shift": -2}),
            ("pol2_ptefb_flavopiridol_block", "CDK9-Sensitive Pause-Release Transition Checkpoint", "dynamic", {"state": "release", "phos": 1, "shift": 2}),
            ("pol2_ptefb_myc_amplification", "MYC-Driven Global P-TEFb Recruitment and Pause Release", "active", {"state": "release", "phos": 3, "shift": 5}),
            ("pol2_integrator_premature_term", "Integrator Endonuclease Cleaving Paused Nascent RNA", "repressed", {"state": "premature_term", "phos": 2, "shift": 0}),
            ("pol2_ints11_rna_cleavage_att", "INTS11 Catalytic Attenuation of Promoter-Proximal Pol II", "repressed", {"state": "premature_term", "phos": 1, "shift": 4}),
            ("pol2_integrator_pp2a_dephos", "Integrator-PP2A Dephosphorylating Pol II to Enforce Pause", "repressed", {"state": "premature_term", "phos": 3, "shift": -4}),
            ("pol2_early_termination_turnover", "Rapid Paused Pol II Premature Termination and Turnover", "dynamic", {"state": "premature_term", "phos": 2, "shift": 5}),
            ("pol2_productive_elongation_ser2", "Productive Ser2P RNA Pol II Elongation with H3K36me3", "active", {"state": "productive", "phos": 3, "shift": 0}),
            ("pol2_paf1c_spt6_elongation", "PAF1C and SPT6 Traveling with Elongating RNA Pol II", "active", {"state": "productive", "phos": 2, "shift": 4}),
            ("pol2_setd2_coupled_h3k36me3", "SETD2-Coupled Cotranscriptional H3K36me3 Deposition", "active", {"state": "productive", "phos": 3, "shift": -5}),
            ("pol2_fact_chaperone_passage", "FACT Histone Chaperone Assisting Elongating Pol II", "active", {"state": "productive", "phos": 2, "shift": -3}),
            ("pol2_tfiis_backtrack_rescue", "TFIIS Rescuing Backtracked Promoter-Proximal Pol II", "dynamic", {"state": "paused", "phos": 2, "shift": -6}),
            ("pol2_dsif_spt4_spt5_switch", "DSIF (SPT4/SPT5) Phosphorylation Switch to Positive Factor", "active", {"state": "release", "phos": 1, "shift": -5}),
            ("pol2_ser2p_ser5p_dual_ctd", "Dual-Phosphorylated Ser5P/Ser2P Elongating Pol II CTD", "active", {"state": "productive", "phos": 3, "shift": 6}),
            ("pol2_integrator_enhancer_att", "Integrator Terminating Unstable Promoter-Proximal Transcripts", "repressed", {"state": "premature_term", "phos": 1, "shift": -6}),
            ("pol2_fast_elongation_rate", "High-Processivity Elongating Pol II Traversing Gene Body", "active", {"state": "productive", "phos": 1, "shift": 2}),
        ],
    ),
    # 23. bidirectional_erna_bubble (25)
    (
        "bidirectional_erna_bubble",
        "dna-rna-crispr",
        ("erna", "enhancer_rna", "bidirectional_transcription", "divergent_promoter", "exosome"),
        ("GO:0006357", "SO:0000165"),
        [
            ("erna_symmetric_bidirectional", "Symmetric Bidirectional Enhancer RNA (eRNA) Transcription", "active", {"asym": 0.0, "exosome": False, "tfs": 2, "nucs": True}),
            ("erna_exosome_degradation", "Nuclear Exosome Degrading Unstable Antisense eRNA", "dynamic", {"asym": 0.0, "exosome": True, "tfs": 2, "nucs": True}),
            ("erna_sense_biased_promoter", "Divergent Promoter with Sense-Biased mRNA and Short uaRNA", "active", {"asym": 1.2, "exosome": True, "tfs": 2, "nucs": True}),
            ("erna_antisense_biased_bubble", "Antisense-Biased Bidirectional Non-Coding Transcription", "active", {"asym": -1.2, "exosome": False, "tfs": 2, "nucs": True}),
            ("erna_three_tf_active_enhancer", "Three-TF Occupied Bidirectional Active Enhancer Bubble", "active", {"asym": 0.0, "exosome": False, "tfs": 3, "nucs": True}),
            ("erna_single_tf_minimal_enh", "Single-TF Nucleated Bidirectional eRNA Bubble", "active", {"asym": 0.4, "exosome": False, "tfs": 1, "nucs": True}),
            ("erna_open_no_flanking_nucs", "Wide Nucleosome-Depleted Bidirectional Transcription Bubble", "active", {"asym": 0.0, "exosome": False, "tfs": 2, "nucs": False}),
            ("erna_open_exosome_clearance", "Nucleosome-Free Divergent Promoter with Exosome Clearance", "dynamic", {"asym": 0.8, "exosome": True, "tfs": 2, "nucs": False}),
            ("erna_prompt_upstream_antisense", "PROMPT (Upstream Antisense RNA) Degraded by Exosome", "dynamic", {"asym": 1.4, "exosome": True, "tfs": 1, "nucs": True}),
            ("erna_gro_seq_divergent_signal", "GRO-seq/PRO-seq Divergent Nascent Transcription Signature", "active", {"asym": -0.5, "exosome": False, "tfs": 3, "nucs": False}),
            ("erna_cage_bidir_tss_pair", "CAGE Bidirectional Paired TSS Signature at Active Enhancer", "active", {"asym": 0.5, "exosome": False, "tfs": 1, "nucs": False}),
            ("erna_integrator_3prime_cleave", "Integrator-Mediated 3-Prime Cleavage of Nascent eRNAs", "dynamic", {"asym": -0.8, "exosome": True, "tfs": 2, "nucs": True}),
            ("erna_u1_snrn_polyA_asymmetry", "U1-PAS Axis Driving Directional mRNA over Antisense uaRNA", "active", {"asym": 1.6, "exosome": True, "tfs": 3, "nucs": True}),
            ("erna_cbp_acetyltransferase_act", "eRNA Stimulating CBP/p300 Histone Acetyltransferase", "active", {"asym": -0.3, "exosome": False, "tfs": 3, "nucs": True}),
            ("erna_nelf_decoy_release", "Nascent eRNA Acting as Decoy to Evict NELF from Pol II", "active", {"asym": 0.7, "exosome": False, "tfs": 2, "nucs": True}),
            ("erna_cohesin_loop_stabilizer", "Bidirectional eRNA Stabilizing Enhancer-Promoter Loop", "structural", {"asym": -0.6, "exosome": False, "tfs": 1, "nucs": True}),
            ("erna_poised_low_output_bubble", "Low-Level Poised Bidirectional Enhancer Transcription", "poised", {"asym": 0.2, "exosome": True, "tfs": 1, "nucs": False}),
            ("erna_super_enhancer_burst", "High-Amplitude Bidirectional Super-Enhancer eRNA Burst", "active", {"asym": 0.0, "exosome": True, "tfs": 3, "nucs": False}),
            ("erna_stimulus_induced_nfkb", "Stimulus-Induced Rapid Bidirectional Enhancer Activation", "active", {"asym": 1.0, "exosome": False, "tfs": 3, "nucs": True}),
            ("erna_lncrna_divergent_pair", "Divergent mRNA-lncRNA Paired Bidirectional Promoter", "active", {"asym": -1.0, "exosome": False, "tfs": 2, "nucs": False}),
            ("erna_rrp6_dis3_nuclear_decay", "EXOSC10/DIS3 Nuclear Exosome Clearing Uncapped eRNAs", "repressed", {"asym": -1.4, "exosome": True, "tfs": 1, "nucs": True}),
            ("erna_m6a_reader_ythdc1_stab", "m6A-Modified eRNA Stabilizing Open Enhancer Chromatin", "active", {"asym": 0.9, "exosome": False, "tfs": 2, "nucs": False}),
            ("erna_reverse_skew_exosome", "Antisense-Skewed Exosome-Sensitive Regulatory Bubble", "dynamic", {"asym": -1.5, "exosome": True, "tfs": 3, "nucs": False}),
            ("erna_single_tf_exosome_trim", "Single-TF Divergent Bubble Trimmed by Nuclear Exosome", "dynamic", {"asym": -0.4, "exosome": True, "tfs": 1, "nucs": True}),
            ("erna_head_to_head_gene_pair", "Head-to-Head Bidirectional Coding Gene Promoter Pair", "structural", {"asym": 0.3, "exosome": False, "tfs": 3, "nucs": False}),
        ],
    ),
    # 24. rloop_hybrid_resolution (25)
    (
        "rloop_hybrid_resolution",
        "dna-rna-crispr",
        ("r_loop", "dna_rna_hybrid", "rnase_h", "senataxin", "genome_instability"),
        ("GO:0071103", "GO:0006357"),
        [
            ("rloop_canonical_dna_rna_hybrid", "Canonical Three-Stranded R-Loop (DNA:RNA Hybrid + ssDNA)", "structural", {"mode": "canonical", "loop_h": 26, "rungs": 7}),
            ("rloop_tall_gc_skew_promoter", "GC-Skew Promoter R-Loop with Large Displaced ssDNA Arc", "active", {"mode": "canonical", "loop_h": 34, "rungs": 8}),
            ("rloop_compact_nascent_hybrid", "Short Nascent Cotranscriptional R-Loop Bubble", "dynamic", {"mode": "canonical", "loop_h": 18, "rungs": 5}),
            ("rloop_extended_gene_body", "Extended Long-Tract Intronic R-Loop Hybrid", "structural", {"mode": "canonical", "loop_h": 30, "rungs": 10}),
            ("rloop_rnase_h1_cleavage", "RNase H1 Endoribonuclease Cleaving R-Loop RNA Strand", "active", {"mode": "rnase_h", "loop_h": 26, "rungs": 7}),
            ("rloop_rnase_h2_resolution", "RNase H2 Complex Resolving Cotranscriptional R-Loop", "active", {"mode": "rnase_h", "loop_h": 22, "rungs": 6}),
            ("rloop_rnase_h_dense_hybrid", "RNase H Processing High-Density GC-Rich DNA:RNA Hybrid", "dynamic", {"mode": "rnase_h", "loop_h": 32, "rungs": 9}),
            ("rloop_rnase_h_short_bubble", "RNase H Resolving Promoter-Proximal Short R-Loop", "active", {"mode": "rnase_h", "loop_h": 18, "rungs": 5}),
            ("rloop_senataxin_setx_unwind", "Senataxin (SETX) Helicase Unwinding R-Loop at Terminator", "active", {"mode": "helicase", "loop_h": 26, "rungs": 7}),
            ("rloop_dhx9_rna_helicase", "DHX9 RNA Helicase Resolving Unscheduled R-Loop", "active", {"mode": "helicase", "loop_h": 32, "rungs": 8}),
            ("rloop_aquarius_aqr_splicing", "Aquarius (AQR) Helicase Preventing Intronic R-Loop", "active", {"mode": "helicase", "loop_h": 20, "rungs": 6}),
            ("rloop_ddx21_ddx5_helicase", "DDX5/DDX21 DEAD-Box Helicase Unwinding DNA:RNA Hybrid", "active", {"mode": "helicase", "loop_h": 28, "rungs": 9}),
            ("rloop_aid_csr_deamination", "AID Cytosine Deamination on Exposed R-Loop ssDNA (CSR)", "dynamic", {"mode": "aid_damage", "loop_h": 28, "rungs": 7}),
            ("rloop_xpf_xpg_dsb_cleavage", "XPF/XPG Flap Endonuclease Generating R-Loop DSB", "repressed", {"mode": "aid_damage", "loop_h": 34, "rungs": 8}),
            ("rloop_ssdna_oxidative_lesion", "Displaced Non-Template ssDNA Vulnerability to DNA Break", "repressed", {"mode": "aid_damage", "loop_h": 22, "rungs": 5}),
            ("rloop_g4_stabilized_ssdna", "G-Rich Displaced ssDNA Stabilizing Persistent R-Loop", "structural", {"mode": "aid_damage", "loop_h": 30, "rungs": 9}),
            ("rloop_head_on_tr_collision", "Head-On Transcription-Replication Collision at R-Loop", "repressed", {"mode": "collision", "loop_h": 26, "rungs": 7}),
            ("rloop_codirectional_fork_clear", "Replication Fork Encountering Persistent R-Loop Obstacle", "dynamic", {"mode": "collision", "loop_h": 20, "rungs": 5}),
            ("rloop_brca1_brca2_fork_protect", "BRCA1/BRCA2 Preventing R-Loop Replication Fork Collapse", "dynamic", {"mode": "collision", "loop_h": 32, "rungs": 8}),
            ("rloop_fancd2_hybrid_clearance", "Fanconi Anemia FANCD2 Resolving Stalled R-Loop Fork", "dynamic", {"mode": "collision", "loop_h": 28, "rungs": 9}),
            ("rloop_cpg_island_unmethyl_guard", "Promoter R-Loop Blocking DNMT3B to Protect CpG Island", "active", {"mode": "canonical", "loop_h": 24, "rungs": 6}),
            ("rloop_terra_telomeric_hybrid", "TERRA lncRNA Forming Telomeric R-Loop Hybrid", "structural", {"mode": "canonical", "loop_h": 32, "rungs": 9}),
            ("rloop_top1_deficiency_excess", "TOP1 Loss Causing Negative-Supercoil R-Loop Accumulation", "repressed", {"mode": "aid_damage", "loop_h": 26, "rungs": 6}),
            ("rloop_s96_antibody_drip_seq", "DRIP-seq DNA:RNA Hybrid Capture Target Structure", "structural", {"mode": "rnase_h", "loop_h": 28, "rungs": 8}),
            ("rloop_terminating_pol2_pause", "Pol II Termination Pause Triggering R-Loop Formation", "poised", {"mode": "helicase", "loop_h": 24, "rungs": 5}),
        ],
    ),
    # 25. g_quadruplex_tetrad (25)
    (
        "g_quadruplex_tetrad",
        "dna-rna-crispr",
        ("g_quadruplex", "g4_dna", "hoogsteen", "non_b_dna", "tetrad"),
        ("GO:0071103", "SO:0000334"),
        [
            ("g4_parallel_3tier_propeller", "Parallel 3-Tier G-Quadruplex with Propeller Loops and K+", "structural", {"tiers": 3, "topo": "parallel", "cation": True, "skew": 8}),
            ("g4_antiparallel_3tier_basket", "Antiparallel 3-Tier Basket/Chair G-Quadruplex", "structural", {"tiers": 3, "topo": "antiparallel", "cation": True, "skew": 8}),
            ("g4_hybrid_3plus1_telomeric", "Telomeric 3+1 Hybrid G-Quadruplex with K+ Coordination", "structural", {"tiers": 3, "topo": "hybrid", "cation": True, "skew": 8}),
            ("g4_parallel_2tier_compact", "Compact 2-Quartet Parallel Promoter G-Quadruplex", "active", {"tiers": 2, "topo": "parallel", "cation": True, "skew": 7}),
            ("g4_parallel_4tier_extended", "Extended 4-Quartet Ultra-Stable Parallel G-Quadruplex", "structural", {"tiers": 4, "topo": "parallel", "cation": True, "skew": 6}),
            ("g4_antiparallel_2tier_thrombin", "2-Tier Antiparallel Chair-Type DNA G-Quadruplex", "structural", {"tiers": 2, "topo": "antiparallel", "cation": True, "skew": 9}),
            ("g4_antiparallel_4tier_na_form", "4-Quartet Na+-Coordinated Antiparallel G-Quadruplex", "structural", {"tiers": 4, "topo": "antiparallel", "cation": True, "skew": 7}),
            ("g4_hybrid_2tier_mixed_loop", "2-Quartet Hybrid Lateral-Propeller G-Quadruplex", "structural", {"tiers": 2, "topo": "hybrid", "cation": True, "skew": 9}),
            ("g4_hybrid_4tier_tall_stack", "4-Quartet Hybrid-Topology G-Quadruplex Stack", "structural", {"tiers": 4, "topo": "hybrid", "cation": True, "skew": 6}),
            ("g4_cation_free_uncoordinated", "Cation-Depleted Destabilized Parallel G-Quadruplex", "dynamic", {"tiers": 3, "topo": "parallel", "cation": False, "skew": 8}),
            ("g4_antiparallel_cation_free", "Low-Salt Cation-Free Antiparallel G-Quadruplex", "dynamic", {"tiers": 3, "topo": "antiparallel", "cation": False, "skew": 9}),
            ("g4_ligand_pyridostatin_stack", "Pyridostatin Ligand End-Stacked on 3-Tier G-Quadruplex", "repressed", {"tiers": 3, "topo": "ligand", "cation": True, "skew": 8}),
            ("g4_ligand_phen_dc3_2tier", "Small-Molecule G4 Stabilizer Stacked on 2-Tier Quartet", "repressed", {"tiers": 2, "topo": "ligand", "cation": True, "skew": 7}),
            ("g4_ligand_cx5461_4tier_lock", "G4-Stabilizing Drug Locking 4-Quartet Oncogene Promoter", "repressed", {"tiers": 4, "topo": "ligand", "cation": True, "skew": 6}),
            ("g4_helicase_blm_unfolding", "BLM RecQ Helicase Unfolding 3-Tier DNA G-Quadruplex", "active", {"tiers": 3, "topo": "helicase", "cation": True, "skew": 8}),
            ("g4_helicase_wrn_telomere_g4", "WRN Helicase Unwinding Telomeric G-Quadruplex", "active", {"tiers": 3, "topo": "helicase", "cation": False, "skew": 7}),
            ("g4_helicase_dhx36_rg4_resolve", "DHX36 (RHAU) Resolving 2-Tier Parallel RNA G-Quadruplex", "active", {"tiers": 2, "topo": "helicase", "cation": True, "skew": 9}),
            ("g4_helicase_fancj_fork_clear", "FANCJ Helicase Clearing 4-Tier G4 Ahead of Replisome", "dynamic", {"tiers": 4, "topo": "helicase", "cation": True, "skew": 6}),
            ("g4_cmyc_nheiii_promoter", "MYC Promoter Parallel G-Quadruplex Regulatory Switch", "active", {"tiers": 3, "topo": "parallel", "cation": True, "skew": 11}),
            ("g4_kras_promoter_hybrid", "KRAS Promoter Hybrid G-Quadruplex TF Hub", "active", {"tiers": 3, "topo": "hybrid", "cation": True, "skew": 11}),
            ("g4_tert_promoter_tandem", "TERT Promoter Tandem-Linked Parallel G-Quadruplex", "structural", {"tiers": 4, "topo": "parallel", "cation": True, "skew": 10}),
            ("g4_rna_5utr_translation_block", "5-Prime UTR RNA G-Quadruplex Blocking Ribosome Scanning", "repressed", {"tiers": 3, "topo": "parallel", "cation": True, "skew": 5}),
            ("g4_c9orf72_ggggcc_repeat", "C9orf72 Hexanucleotide Repeat Stacked G-Quadruplex", "repressed", {"tiers": 4, "topo": "antiparallel", "cation": True, "skew": 10}),
            ("g4_bg4_chip_hub_enhancer", "Endogenous Chromatin G4 Hub Bound by Transcription Factors", "active", {"tiers": 3, "topo": "hybrid", "cation": False, "skew": 10}),
            ("g4_ligand_telomestatin_cap", "Macrocyclic Ligand Capping Telomeric G-Quadruplex", "repressed", {"tiers": 3, "topo": "ligand", "cation": False, "skew": 10}),
        ],
    ),
    # 26. i_motif_tetraplex (25)
    (
        "i_motif_tetraplex",
        "dna-rna-crispr",
        ("i_motif", "c_rich_dna", "hemiprotonated", "non_b_dna", "tetraplex"),
        ("GO:0071103",),
        [
            ("imotif_canonical_6pair", "Canonical i-Motif Intercalated C:C+ DNA Tetraplex", "structural", {"pairs": 6, "mode": "canonical", "width": 18}),
            ("imotif_compact_4pair", "Compact 4-Pair Promoter C-Rich i-Motif Tetraplex", "structural", {"pairs": 4, "mode": "canonical", "width": 16}),
            ("imotif_tall_8pair_telomeric", "Extended 8-Pair Telomeric C-Strand i-Motif Tetraplex", "structural", {"pairs": 8, "mode": "canonical", "width": 19}),
            ("imotif_narrow_5pair_core", "Narrow-Groove 5-Pair Intercalated i-Motif Core", "structural", {"pairs": 5, "mode": "canonical", "width": 14}),
            ("imotif_wide_7pair_loop", "Wide-Loop 7-Pair Promoter i-Motif Structure", "structural", {"pairs": 7, "mode": "canonical", "width": 22}),
            ("imotif_acidic_ph_protonation", "Acidic pH H+ Hemiprotonation Folding of i-Motif", "dynamic", {"pairs": 6, "mode": "acid_shift", "width": 17}),
            ("imotif_ph_sensor_4pair", "pH-Responsive 4-Pair Molecular-Switch i-Motif", "dynamic", {"pairs": 4, "mode": "acid_shift", "width": 15}),
            ("imotif_ph_sensor_8pair", "High-Stability 8-Pair Acid-Stabilized i-Motif", "dynamic", {"pairs": 8, "mode": "acid_shift", "width": 18}),
            ("imotif_molecular_crowding_ph7", "Neutral-pH Crowding-Stabilized Nuclear i-Motif", "active", {"pairs": 6, "mode": "acid_shift", "width": 20}),
            ("imotif_5mc_stabilized_tetraplex", "5-Methylcytosine Stabilized Intercalated i-Motif", "repressed", {"pairs": 7, "mode": "acid_shift", "width": 16}),
            ("imotif_g4_opposite_strand_pair", "i-Motif Opposite Complementary G-Quadruplex Strand", "structural", {"pairs": 6, "mode": "paired_g4", "width": 15}),
            ("imotif_g4_mutual_exclusion", "Mutually Exclusive G4 and i-Motif Promoter Equilibrium", "dynamic", {"pairs": 5, "mode": "paired_g4", "width": 14}),
            ("imotif_g4_bcl2_promoter_locus", "BCL2 Promoter Paired C-Rich i-Motif and G4 Switch", "active", {"pairs": 7, "mode": "paired_g4", "width": 16}),
            ("imotif_g4_myc_c_strand_fold", "MYC C-Rich Strand i-Motif Opposite G-Quadruplex", "active", {"pairs": 8, "mode": "paired_g4", "width": 15}),
            ("imotif_g4_telomere_c_g_ends", "Telomeric C-Strand i-Motif Paired with G-Strand G4", "structural", {"pairs": 4, "mode": "paired_g4", "width": 16}),
            ("imotif_hnrnpll_unfolding_bind", "hnRNP LL Binding i-Motif Lateral Loops to Activate Gene", "active", {"pairs": 6, "mode": "protein_bound", "width": 16}),
            ("imotif_imab_antibody_detect", "iMab Antibody Recognizing Folded Cellular i-Motif", "structural", {"pairs": 6, "mode": "protein_bound", "width": 18}),
            ("imotif_pcbp1_c_rich_recognition", "Poly(C)-Binding Protein Engaging Promoter i-Motif", "active", {"pairs": 5, "mode": "protein_bound", "width": 15}),
            ("imotif_hnrnpk_transcription_act", "hnRNP K Recognizing C-Rich i-Motif Regulatory Element", "active", {"pairs": 7, "mode": "protein_bound", "width": 17}),
            ("imotif_g1_s_cell_cycle_peak", "Late-G1 Cell-Cycle Peak Nuclear i-Motif Assembly", "dynamic", {"pairs": 8, "mode": "protein_bound", "width": 16}),
            ("imotif_centromeric_alpha_sat", "Centromeric A-Box/B-Box C-Rich i-Motif Structure", "structural", {"pairs": 7, "mode": "canonical", "width": 15}),
            ("imotif_5hmc_destabilized_fold", "5hmC Oxidative Modification Destabilizing i-Motif", "dynamic", {"pairs": 5, "mode": "acid_shift", "width": 19}),
            ("imotif_imc48_ligand_stabilizer", "Small-Molecule Ligand Modulating BCL2 i-Motif Folding", "dynamic", {"pairs": 4, "mode": "protein_bound", "width": 17}),
            ("imotif_intermolecular_tetramer", "Four-Strand Intermolecular i-Motif C:C+ Tetraplex", "structural", {"pairs": 8, "mode": "canonical", "width": 22}),
            ("imotif_promoter_kras_switch", "KRAS Mid-Region C-Rich i-Motif Transcriptional Switch", "poised", {"pairs": 6, "mode": "paired_g4", "width": 13}),
        ],
    ),
    # 27. zdna_lefthanded_junction (25)
    (
        "zdna_lefthanded_junction",
        "dna-rna-crispr",
        ("z_dna", "left_handed_dna", "b_z_junction", "zalpha", "non_b_dna"),
        ("GO:0071103",),
        [
            ("zdna_bz_junction_horizontal", "Right-Handed B-DNA to Left-Handed Z-DNA Junction", "structural", {"mode": "bz_junction", "turns": 2.4, "zigzag": 0.34, "orient": "horizontal"}),
            ("zdna_bz_junction_vertical", "Vertical B-DNA to Z-DNA Junction with Extruded Bases", "structural", {"mode": "bz_junction", "turns": 2.4, "zigzag": 0.34, "orient": "vertical"}),
            ("zdna_pure_lefthanded_horiz", "Pure Left-Handed Zig-Zag Z-DNA Double Helix", "structural", {"mode": "pure_zdna", "turns": 2.6, "zigzag": 0.36, "orient": "horizontal"}),
            ("zdna_pure_lefthanded_vert", "Vertical Left-Handed Z-DNA Alternating Purine-Pyrimidine Helix", "structural", {"mode": "pure_zdna", "turns": 2.6, "zigzag": 0.36, "orient": "vertical"}),
            ("zdna_zalpha_adar1_recognition", "ADAR1 Zalpha Domain Recognizing Left-Handed Z-DNA", "active", {"mode": "zalpha_bound", "turns": 2.4, "zigzag": 0.34, "orient": "horizontal"}),
            ("zdna_zalpha_zbp1_innate_sense", "ZBP1 Zalpha Innate Immune Sensing of Z-Nucleic Acid", "dynamic", {"mode": "zalpha_bound", "turns": 2.8, "zigzag": 0.38, "orient": "horizontal"}),
            ("zdna_negative_supercoil_drive", "Negative Supercoiling Behind Pol II Driving B-to-Z Flip", "dynamic", {"mode": "supercoil", "turns": 2.4, "zigzag": 0.34, "orient": "horizontal"}),
            ("zdna_high_salt_dgc_repeat", "High-Salt Alternating d(CG)n Left-Handed Z-DNA", "structural", {"mode": "pure_zdna", "turns": 3.0, "zigzag": 0.40, "orient": "horizontal"}),
            ("zdna_5mc_facilitated_z_flip", "CpG Methylation Stabilizing B-to-Z Conformational Flip", "repressed", {"mode": "bz_junction", "turns": 2.8, "zigzag": 0.38, "orient": "horizontal"}),
            ("zdna_compact_zigzag_vertical", "Tight-Pitch Vertical Left-Handed Z-DNA Segment", "structural", {"mode": "pure_zdna", "turns": 3.2, "zigzag": 0.30, "orient": "vertical"}),
            ("zdna_gentle_zigzag_horizontal", "Low-Zigzag Left-Handed Z-DNA Backbone Conformation", "structural", {"mode": "pure_zdna", "turns": 2.0, "zigzag": 0.22, "orient": "horizontal"}),
            ("zdna_bz_junction_tight_twist", "High-Twist B-to-Z Junction Extruding A:T Base Pair", "dynamic", {"mode": "bz_junction", "turns": 3.0, "zigzag": 0.36, "orient": "vertical"}),
            ("zdna_bz_junction_relaxed", "Relaxed-Pitch B-to-Z DNA Structural Transition", "structural", {"mode": "bz_junction", "turns": 1.9, "zigzag": 0.28, "orient": "horizontal"}),
            ("zdna_zalpha_vertical_docking", "Zalpha Winged-Helix Docking on Vertical Z-DNA", "active", {"mode": "zalpha_bound", "turns": 2.4, "zigzag": 0.34, "orient": "vertical"}),
            ("zdna_supercoil_vertical_torque", "Torsional Supercoiling Torque Driving Vertical B-Z Flip", "dynamic", {"mode": "supercoil", "turns": 2.6, "zigzag": 0.35, "orient": "vertical"}),
            ("zdna_zrna_alu_duplex_sensor", "Left-Handed Z-RNA Inverted Alu Duplex Recognized by ZBP1", "dynamic", {"mode": "zalpha_bound", "turns": 2.1, "zigzag": 0.28, "orient": "horizontal"}),
            ("zdna_csf1_promoter_chromatin", "CSF1 Promoter Z-DNA Forming Element Excluding Nucleosome", "active", {"mode": "supercoil", "turns": 2.2, "zigzag": 0.30, "orient": "horizontal"}),
            ("zdna_genetic_instability_break", "B-Z Junction Exposed Bases Triggering DSB Instability", "repressed", {"mode": "bz_junction", "turns": 2.6, "zigzag": 0.42, "orient": "horizontal"}),
            ("zdna_e3l_viral_zalpha_mimic", "Viral Zalpha-Domain Competitor Binding Left-Handed Z-DNA", "dynamic", {"mode": "zalpha_bound", "turns": 3.0, "zigzag": 0.40, "orient": "horizontal"}),
            ("zdna_z_z_junction_phase_shift", "Out-of-Phase Z-Z Junction Between Alternating Tracts", "structural", {"mode": "pure_zdna", "turns": 2.2, "zigzag": 0.42, "orient": "vertical"}),
            ("zdna_supercoil_top1_relief", "Topoisomerase-Regulated Supercoil-Driven Z-DNA Tract", "dynamic", {"mode": "supercoil", "turns": 3.0, "zigzag": 0.38, "orient": "horizontal"}),
            ("zdna_brg1_remodeler_induced", "BRG1 Chromatin Remodeling Inducing Promoter Z-DNA", "active", {"mode": "supercoil", "turns": 1.9, "zigzag": 0.26, "orient": "horizontal"}),
            ("zdna_cpg_island_z_prone", "CpG-Rich Promoter Z-DNA Forming Sequence", "poised", {"mode": "bz_junction", "turns": 2.1, "zigzag": 0.25, "orient": "vertical"}),
            ("zdna_double_zalpha_dimer_cap", "Dimeric Zalpha Complex Stabilizing Z-DNA Segment", "structural", {"mode": "zalpha_bound", "turns": 2.7, "zigzag": 0.32, "orient": "vertical"}),
            ("zdna_long_dinucleotide_tract", "Long Alternating d(CA/GT)n Left-Handed Z-DNA Tract", "structural", {"mode": "pure_zdna", "turns": 3.4, "zigzag": 0.34, "orient": "horizontal"}),
        ],
    ),
    # 28. cruciform_hairpin_dna (25)
    (
        "cruciform_hairpin_dna",
        "dna-rna-crispr",
        ("cruciform_dna", "hairpin", "inverted_repeat", "palindrome", "non_b_dna"),
        ("GO:0071103",),
        [
            ("cruciform_symmetric_4way_cross", "Symmetric 4-Way Cruciform DNA Extruded from Inverted Repeat", "structural", {"mode": "cruciform", "stem_h": 26, "rungs": 5, "asym": 0.0}),
            ("cruciform_tall_palindrome_arms", "Long-Stem Palindromic Cruciform DNA Extrusion", "structural", {"mode": "cruciform", "stem_h": 34, "rungs": 7, "asym": 0.0}),
            ("cruciform_short_nascent_cross", "Short Nascent Inverted-Repeat Cruciform Stem-Loops", "dynamic", {"mode": "cruciform", "stem_h": 18, "rungs": 3, "asym": 0.0}),
            ("cruciform_asymmetric_top_long", "Asymmetric Cruciform with Extended Upper Hairpin Arm", "structural", {"mode": "asymmetric", "stem_h": 30, "rungs": 6, "asym": -1.2}),
            ("cruciform_asymmetric_bot_long", "Asymmetric Cruciform with Extended Lower Hairpin Arm", "structural", {"mode": "asymmetric", "stem_h": 20, "rungs": 5, "asym": 1.4}),
            ("cruciform_resolvase_gen1_cut", "GEN1 / MUS81 Resolvase Cleaving DNA Cruciform Junction", "dynamic", {"mode": "resolvase", "stem_h": 26, "rungs": 5, "asym": 0.0}),
            ("cruciform_resolvase_long_arms", "Endonuclease Diagonal Cleavage of Long AT-Rich Cruciform", "repressed", {"mode": "resolvase", "stem_h": 32, "rungs": 7, "asym": 0.0}),
            ("cruciform_resolvase_short_arms", "Structure-Specific Nuclease Resolution of Short Cruciform", "dynamic", {"mode": "resolvase", "stem_h": 20, "rungs": 4, "asym": 0.0}),
            ("cruciform_single_hairpin_std", "Single-Stranded Inverted-Repeat DNA Hairpin Stem-Loop", "structural", {"mode": "single_hairpin", "stem_h": 28, "rungs": 6}),
            ("cruciform_single_hairpin_short", "Short Promoter Palindrome Single Hairpin Loop", "poised", {"mode": "single_hairpin", "stem_h": 18, "rungs": 3}),
            ("cruciform_single_hairpin_tall", "Extended Replication-Stalling Single DNA Hairpin", "repressed", {"mode": "single_hairpin", "stem_h": 35, "rungs": 7}),
            ("cruciform_patrr11_22_transloc", "PATRR Palindromic AT-Rich Repeat Translocation Cruciform", "repressed", {"mode": "resolvase", "stem_h": 34, "rungs": 6, "asym": 0.3}),
            ("cruciform_ori_replication_init", "Replication-Origin Inverted-Repeat Cruciform Element", "active", {"mode": "cruciform", "stem_h": 24, "rungs": 4, "asym": 0.0}),
            ("cruciform_p53_binding_target", "p53-Recognized Promoter Cruciform DNA Target", "active", {"mode": "cruciform", "stem_h": 28, "rungs": 6, "asym": 0.0}),
            ("cruciform_hmgb1_junction_bind", "HMGB1 Architectural Protein Stabilizing 4-Way Cruciform", "structural", {"mode": "cruciform", "stem_h": 22, "rungs": 4, "asym": 0.0}),
            ("cruciform_14_3_3_origin_bind", "Cruciform-Binding Protein Engaged at Origin Stem-Loops", "active", {"mode": "cruciform", "stem_h": 30, "rungs": 5, "asym": 0.0}),
            ("cruciform_brca1_4way_affinity", "BRCA1 Recognition of Four-Way DNA Cruciform Junction", "dynamic", {"mode": "resolvase", "stem_h": 24, "rungs": 5, "asym": -0.5}),
            ("cruciform_s_type_supercoil", "Supercoil-Driven S-Type Direct Cruciform Extrusion", "dynamic", {"mode": "cruciform", "stem_h": 32, "rungs": 6, "asym": 0.0}),
            ("cruciform_c_type_denature_fold", "C-Type Denaturation-Bubble Cruciform Folding Pathway", "dynamic", {"mode": "asymmetric", "stem_h": 26, "rungs": 5, "asym": 0.8}),
            ("cruciform_apobec3a_loop_edit", "APOBEC3A Deaminating Cytosine in Hairpin Apical Loop", "repressed", {"mode": "single_hairpin", "stem_h": 26, "rungs": 5}),
            ("cruciform_lagging_strand_stall", "Lagging-Strand Hairpin Causing Polymerase Slippage", "repressed", {"mode": "single_hairpin", "stem_h": 32, "rungs": 6}),
            ("cruciform_x_junction_stacked", "Coaxially Stacked Holliday-Like Cruciform Junction", "structural", {"mode": "cruciform", "stem_h": 25, "rungs": 7, "asym": 0.0}),
            ("cruciform_inverted_alu_dsb", "Inverted Alu Pair Forming Fragile Cruciform Breakpoint", "repressed", {"mode": "resolvase", "stem_h": 29, "rungs": 7, "asym": 0.5}),
            ("cruciform_parp1_hairpin_sensor", "PARP1 Sensing Hairpin Stem-Loop DNA Break Site", "dynamic", {"mode": "single_hairpin", "stem_h": 22, "rungs": 4}),
            ("cruciform_asymmetric_quasi_pal", "Quasi-Palindromic Imperfect Inverted-Repeat Cruciform", "structural", {"mode": "asymmetric", "stem_h": 28, "rungs": 4, "asym": -0.9}),
        ],
    ),
    # 29. hdna_triplex_slipped (25)
    (
        "hdna_triplex_slipped",
        "dna-rna-crispr",
        ("h_dna", "triplex_dna", "hoogsteen", "slipped_dna", "trinucleotide_repeat"),
        ("GO:0071103",),
        [
            ("hdna_canonical_py_pu_py", "Canonical H-DNA Intramolecular Pyrimidine-Purine-Pyrimidine Triplex", "structural", {"mode": "hdna", "rungs": 6, "loop_size": 20}),
            ("hdna_purine_motif_pu_pu_py", "H*-DNA Purine-Motif Reverse-Hoogsteen Intramolecular Triplex", "structural", {"mode": "hdna", "rungs": 7, "loop_size": 24}),
            ("hdna_compact_short_mirror", "Short Mirror-Repeat H-DNA Intramolecular Triplex", "structural", {"mode": "hdna", "rungs": 4, "loop_size": 14}),
            ("hdna_wide_ssdna_loop_out", "H-DNA Triplex with Large Displaced Single-Stranded Loop", "dynamic", {"mode": "hdna", "rungs": 6, "loop_size": 30}),
            ("hdna_cmyc_p1_promoter_triplex", "MYC P1 Promoter Mirror-Repeat H-DNA Element", "active", {"mode": "hdna", "rungs": 5, "loop_size": 22}),
            ("hdna_pkd1_intron_instability", "PKD1 Poly(Pu:Py) Tract Forming Mutagenic H-DNA", "repressed", {"mode": "hdna", "rungs": 7, "loop_size": 18}),
            ("hdna_frda_gaa_sticky_dna", "Friedreich Ataxia GAA-Repeat Intramolecular Sticky Triplex", "repressed", {"mode": "hdna", "rungs": 7, "loop_size": 28}),
            ("hdna_tfo_oligo_docking", "Triplex-Forming Oligonucleotide (TFO) Binding Major Groove", "active", {"mode": "triplex_oligo", "rungs": 6, "loop_size": 16}),
            ("hdna_lncrna_dna_triplex_tether", "lncRNA-DNA Hoogsteen Triplex Tethering Chromatin Factor", "active", {"mode": "triplex_oligo", "rungs": 7, "loop_size": 22}),
            ("hdna_khps1_sphk1_triplex", "KHPS1 lncRNA Forming Enhancer RNA:DNA:DNA Triplex", "active", {"mode": "triplex_oligo", "rungs": 5, "loop_size": 18}),
            ("hdna_meg3_ga_rich_triplex", "MEG3 lncRNA Recruiting PRC2 via DNA:RNA Triplex", "repressed", {"mode": "triplex_oligo", "rungs": 6, "loop_size": 24}),
            ("hdna_particl_repressive_triplex", "PARTICLE lncRNA Forming Promoter Silencing Triplex", "repressed", {"mode": "triplex_oligo", "rungs": 4, "loop_size": 15}),
            ("hdna_short_tfo_gene_block", "Antigene TFO Blocking Transcription Initiation via Triplex", "repressed", {"mode": "triplex_oligo", "rungs": 5, "loop_size": 12}),
            ("slipped_cag_repeat_loopout", "Slipped-Strand CAG Trinucleotide Repeat DNA Loop-Out", "repressed", {"mode": "slipped_loop", "rungs": 5, "loop_size": 20}),
            ("slipped_ctg_mismatched_hairpin", "Slipped-Strand CTG Repeat Imperfect Hairpin (T-T Mismatches)", "repressed", {"mode": "slipped_loop", "rungs": 6, "loop_size": 26}),
            ("slipped_cgg_fragile_x_repeat", "Fragile X CGG-Repeat Slipped-Strand DNA Hairpin", "repressed", {"mode": "slipped_loop", "rungs": 6, "loop_size": 22}),
            ("slipped_gaa_repeat_expansion", "Slipped-Strand GAA Repeat Loop Driving Expansion", "dynamic", {"mode": "slipped_loop", "rungs": 4, "loop_size": 16}),
            ("slipped_msh2_msh3_mutsbeta", "MutSbeta-Recognized Slipped-Strand Repeat Expansion Loop", "dynamic", {"mode": "slipped_loop", "rungs": 5, "loop_size": 28}),
            ("slipped_short_microsatellite", "Short Dinucleotide Microsatellite Slipped-Strand Bulge", "dynamic", {"mode": "slipped_loop", "rungs": 3, "loop_size": 14}),
            ("slipped_long_huntingtin_tract", "Expanded Polyglutamine CAG-Tract Tall Slipped Hairpin", "repressed", {"mode": "slipped_loop", "rungs": 6, "loop_size": 32}),
            ("slipped_okazaki_flap_expansion", "Lagging-Strand Okazaki Flap Folding into Slipped Hairpin", "dynamic", {"mode": "slipped_loop", "rungs": 4, "loop_size": 24}),
            ("hdna_xpg_ercc1_triplex_break", "Nucleotide Excision Repair Cleaving H-DNA Triplex", "repressed", {"mode": "hdna", "rungs": 5, "loop_size": 26}),
            ("hdna_ddx11_triplex_helicase", "DDX11/FANCJ Helicase Unwinding Intramolecular Triplex", "active", {"mode": "hdna", "rungs": 4, "loop_size": 20}),
            ("hdna_acidic_c_plus_triplex", "Protonated C+:G-C Hoogsteen H-DNA Triplex", "structural", {"mode": "hdna", "rungs": 6, "loop_size": 16}),
            ("slipped_rloop_coupled_repeat", "Transcription-Induced Slipped-Strand Repeat Loop-Out", "dynamic", {"mode": "slipped_loop", "rungs": 5, "loop_size": 18}),
        ],
    ),
    # 30. telomere_tloop_shelterin (25)
    (
        "telomere_tloop_shelterin",
        "dna-rna-crispr",
        ("telomere", "t_loop", "d_loop", "shelterin", "trf2", "pot1"),
        ("GO:0000781", "GO:0000784", "GO:0070187"),
        [
            ("telo_canonical_tloop_dloop", "Canonical Telomere T-Loop with 3-Prime Overhang D-Loop Invasion", "structural", {"mode": "tloop", "loop_r": 24, "trf": 3}),
            ("telo_shelterin_6subunit_cap", "Six-Subunit Shelterin Complex (TRF1/TRF2/RAP1/TIN2/TPP1/POT1)", "structural", {"mode": "shelterin_detail", "loop_r": 24}),
            ("telo_large_young_tloop", "Long Telomere T-Loop in Young Dividing Stem Cell", "active", {"mode": "tloop", "loop_r": 29, "trf": 4}),
            ("telo_shortening_aging_tloop", "Shortened Telomere T-Loop During Replicative Attrition", "dynamic", {"mode": "tloop", "loop_r": 18, "trf": 2}),
            ("telo_trf2_atm_suppression", "TRF2-Stabilized T-Loop Suppressing ATM Damage Signaling", "structural", {"mode": "tloop", "loop_r": 26, "trf": 4}),
            ("telo_pot1_tpp1_atr_suppression", "POT1-TPP1 Capping Displaced ssDNA to Repress ATR", "structural", {"mode": "shelterin_detail", "loop_r": 26}),
            ("telo_shelterin_compact_loop", "Compact Shelterin-Capped Telomere D-Loop Junction", "structural", {"mode": "shelterin_detail", "loop_r": 20}),
            ("telo_uncapped_short_tif_ddr", "Uncapped Critically Short Telomere Triggering DDR Focus (TIF)", "repressed", {"mode": "uncapped_ddr"}),
            ("telo_trf2_loss_end_fusion", "TRF2-Depleted Deprotected Telomere Inviting NHEJ Fusion", "repressed", {"mode": "uncapped_ddr"}),
            ("telo_pot1_loss_rpa_atr", "POT1 Loss Exposing 3-Prime Overhang to RPA and ATR", "repressed", {"mode": "uncapped_ddr"}),
            ("telo_hayflick_senescence_end", "Hayflick-Limit Eroded Telomere Signaling Senescence", "repressed", {"mode": "uncapped_ddr"}),
            ("telo_rtel1_tloop_unwinding", "RTEL1 Helicase Transiently Unwinding T-Loop in S-Phase", "dynamic", {"mode": "tloop", "loop_r": 22, "trf": 2}),
            ("telo_alt_c_circle_recomb", "ALT Pathway Extrachromosomal C-Circle and Telomere T-Loop", "dynamic", {"mode": "alt_recomb", "loop_r": 23, "trf": 3}),
            ("telo_alt_atrx_daxx_loss", "ATRX/DAXX-Deficient ALT Recombination Telomere State", "dynamic", {"mode": "alt_recomb", "loop_r": 26, "trf": 2}),
            ("telo_alt_pml_apb_body", "ALT-Associated PML Body Homology-Directed Extension", "active", {"mode": "alt_recomb", "loop_r": 20, "trf": 4}),
            ("telo_alt_t_circle_excision", "Homologous Recombination T-Circle Excision from T-Loop", "dynamic", {"mode": "alt_recomb", "loop_r": 28, "trf": 3}),
            ("telo_cst_complex_c_strand_fill", "CST Complex (CTC1-STN1-TEN1) Fill-In After T-Loop Opening", "active", {"mode": "shelterin_detail", "loop_r": 22}),
            ("telo_trf1_replication_support", "TRF1 Facilitating Replication Through TTAGGG Repeats", "active", {"mode": "tloop", "loop_r": 25, "trf": 4}),
            ("telo_rap1_homologous_block", "TRF2-RAP1 Blocking Homologous Recombination at Telomere", "structural", {"mode": "shelterin_detail", "loop_r": 28}),
            ("telo_tin2_bridge_hub", "TIN2 Central Bridge Connecting TRF1/TRF2 to TPP1-POT1", "structural", {"mode": "shelterin_detail", "loop_r": 25}),
            ("telo_tpe_old_looping", "Telomere Position Effect Over Long Distances (TPE-OLD)", "repressed", {"mode": "tloop", "loop_r": 28, "trf": 3}),
            ("telo_terra_shelterin_tether", "TERRA lncRNA Anchored to Shelterin-Bound Telomere End", "structural", {"mode": "tloop", "loop_r": 21, "trf": 3}),
            ("telo_meiotic_bouquet_tether", "Meiotic Telomere Bouquet Cap Anchored at Nuclear Envelope", "structural", {"mode": "tloop", "loop_r": 23, "trf": 4}),
            ("telo_oxidative_8oxog_uncap", "Oxidative 8-oxoG Stress Disrupting TRF1/2 Telomere Cap", "repressed", {"mode": "uncapped_ddr"}),
            ("telo_subtelomere_compact_cap", "Tightly Protected Subtelomeric Shelterin T-Loop", "structural", {"mode": "tloop", "loop_r": 19, "trf": 3}),
        ],
    ),
    # 31. telomerase_rnp_extension (25)
    (
        "telomerase_rnp_extension",
        "proteins-molecules",
        ("telomerase", "tert", "terc", "telomere_extension", "rnp", "dyskerin"),
        ("GO:0005697", "GO:0007004"),
        [
            ("telom_tert_terc_elongation", "Telomerase RNP (TERT + TERC) Extending 3-Prime Telomere Repeat", "active", {"stage": "elongate", "added": 4, "shift": 0}),
            ("telom_tert_terc_alignment", "Telomerase Alignment of TERC Template to 3-Prime Overhang", "poised", {"stage": "align", "added": 3, "shift": -4}),
            ("telom_tert_translocation_step", "Telomerase Repeat-Addition Processivity Translocation Reset", "dynamic", {"stage": "translocate", "added": 6, "shift": 5}),
            ("telom_dyskerin_haca_holoenzyme", "Telomerase Holoenzyme with Dyskerin H/ACA Box and TCAB1", "structural", {"stage": "dyskerin", "added": 4, "shift": 0}),
            ("telom_rapid_6nt_synthesis", "Rapid 6-nt GGTTAG Repeat Reverse Transcription Step", "active", {"stage": "elongate", "added": 6, "shift": 4}),
            ("telom_early_3nt_extension", "Initial Nucleotide Addition on Paired TERC Template", "active", {"stage": "elongate", "added": 3, "shift": -3}),
            ("telom_mid_5nt_synthesis", "Mid-Repeat Processive DNA Elongation in TERT Palm", "active", {"stage": "elongate", "added": 5, "shift": 2}),
            ("telom_tpp1_tel_patch_recruit", "Shelterin TPP1 TEL-Patch Recruiting Telomerase to End", "active", {"stage": "align", "added": 4, "shift": 0}),
            ("telom_pot1_processivity_boost", "POT1-TPP1 Enhancing Telomerase Repeat Processivity", "active", {"stage": "align", "added": 5, "shift": 3}),
            ("telom_cajal_body_tcab1_traff", "TCAB1 Directing Telomerase RNP to Cajal Bodies", "structural", {"stage": "dyskerin", "added": 5, "shift": 3}),
            ("telom_nop10_nhp2_gar1_biogen", "Dyskerin-NOP10-NHP2-GAR1 Stabilizing TERC H/ACA Motif", "structural", {"stage": "dyskerin", "added": 3, "shift": -3}),
            ("telom_dkc1_telomeropathy_def", "Impaired Dyskerin-TERC Assembly in Telomeropathy", "repressed", {"stage": "dyskerin", "added": 6, "shift": -5}),
            ("telom_translocate_repeat_loop", "DNA:RNA Hybrid Melting During Telomerase Translocation", "dynamic", {"stage": "translocate", "added": 4, "shift": 0}),
            ("telom_translocate_short_anchor", "Anchor-Site Holding 5-Prime DNA During Template Reset", "dynamic", {"stage": "translocate", "added": 3, "shift": -4}),
            ("telom_translocate_processive", "High-Processivity Multi-Repeat Telomerase Translocation", "active", {"stage": "translocate", "added": 5, "shift": 3}),
            ("telom_stem_cell_maintenance", "Embryonic Stem Cell Active Telomerase Length Maintenance", "active", {"stage": "elongate", "added": 5, "shift": -2}),
            ("telom_cancer_tert_reactivation", "TERT Promoter-Mutation Reactivated Cancer Telomerase", "active", {"stage": "elongate", "added": 6, "shift": 6}),
            ("telom_germline_high_activity", "Germline Constitutive Telomerase RNP Repeat Addition", "active", {"stage": "dyskerin", "added": 6, "shift": 4}),
            ("telom_imetelstat_oligo_block", "Template-Antagonist Oligonucleotide Blocking TERC Active Site", "repressed", {"stage": "align", "added": 6, "shift": 5}),
            ("telom_bib1532_tert_inhibitor", "Small-Molecule TERT Reverse Transcriptase Inhibitor", "repressed", {"stage": "elongate", "added": 3, "shift": -6}),
            ("telom_sphase_restricted_action", "Late S-Phase Telomerase Action Following Replication", "dynamic", {"stage": "align", "added": 4, "shift": -5}),
            ("telom_cst_termination_switch", "CST Complex Competing with Telomerase to End Extension", "dynamic", {"stage": "translocate", "added": 5, "shift": -2}),
            ("telom_h2a_h2b_terc_cr4_5", "TERC CR4/CR5 Domain Stabilized Inside TERT Holoenzyme", "structural", {"stage": "dyskerin", "added": 4, "shift": -4}),
            ("telom_pseudoknot_catalytic_loop", "TERC Pseudoknot Triple-Helix Positioning Active Site", "structural", {"stage": "elongate", "added": 4, "shift": 5}),
            ("telom_short_overhang_docking", "Minimal Overhang Telomerase Alignment Complex", "poised", {"stage": "align", "added": 3, "shift": 2}),
        ],
    ),
    # 32. lncrna_chromatin_scaffold (25)
    (
        "lncrna_chromatin_scaffold",
        "dna-rna-crispr",
        ("lncrna", "chromatin_scaffold", "hotair", "neat1", "malat1", "noncoding_rna"),
        ("SO:0001877", "GO:0006325"),
        [
            ("lnc_hotair_prc2_lsd1_scaffold", "HOTAIR lncRNA Scaffolding 5-Prime PRC2 and 3-Prime LSD1", "repressed", {"mode": "scaffold", "hairpins": 3, "seed": 1}),
            ("lnc_scaffold_4hairpin_modular", "Four-Domain Modular Chromatin-Scaffolding lncRNA", "structural", {"mode": "scaffold", "hairpins": 4, "seed": 2}),
            ("lnc_scaffold_2hairpin_compact", "Compact Two-Module Chromatin-Bridging lncRNA", "structural", {"mode": "scaffold", "hairpins": 2, "seed": 3}),
            ("lnc_anril_prc1_prc2_bridge", "ANRIL lncRNA Recruiting Both PRC1 and PRC2 to INK4 Locus", "repressed", {"mode": "scaffold", "hairpins": 3, "seed": 4}),
            ("lnc_kcnq1ot1_g9a_prc2_scaffold", "KCNQ1OT1 lncRNA Scaffolding G9a and PRC2 Silencing", "repressed", {"mode": "scaffold", "hairpins": 4, "seed": 5}),
            ("lnc_hottip_wdr5_mll_activator", "HOTTIP lncRNA Scaffolding WDR5-MLL Active Chromatin Loop", "active", {"mode": "scaffold", "hairpins": 3, "seed": 6}),
            ("lnc_guide_triplex_cis_tether", "Guide lncRNA Tethering Chromatin Modifier in Cis", "structural", {"mode": "guide", "hairpins": 3, "seed": 1}),
            ("lnc_guide_trans_4hairpin", "Trans-Acting Guide lncRNA Targeting Distal Chromatin Locus", "dynamic", {"mode": "guide", "hairpins": 4, "seed": 2}),
            ("lnc_guide_fendrr_prc2_target", "FENDRR lncRNA Guiding PRC2 to Developmental Promoters", "repressed", {"mode": "guide", "hairpins": 2, "seed": 3}),
            ("lnc_guide_meg3_ga_chromatin", "MEG3 lncRNA Guiding H3K27me3 Deposition at TGF-Beta Loci", "repressed", {"mode": "guide", "hairpins": 3, "seed": 4}),
            ("lnc_guide_braveheart_suz12", "Braveheart lncRNA Guiding Cardiac Lineage Chromatin State", "active", {"mode": "guide", "hairpins": 4, "seed": 5}),
            ("lnc_decoy_gas5_tf_sequester", "GAS5 Decoy lncRNA Sequestering Nuclear Receptor off DNA", "repressed", {"mode": "decoy", "hairpins": 3, "seed": 1}),
            ("lnc_decoy_panda_nfya_titrate", "PANDA Decoy lncRNA Titrating Transcription Factor from Locus", "repressed", {"mode": "decoy", "hairpins": 2, "seed": 2}),
            ("lnc_decoy_4hairpin_sponge", "Multi-Hairpin Nuclear Decoy lncRNA Sequestering PRC2", "active", {"mode": "decoy", "hairpins": 4, "seed": 3}),
            ("lnc_decoy_lethe_nfkb_block", "Lethe lncRNA Decoy Blocking RelA Chromatin Engagement", "repressed", {"mode": "decoy", "hairpins": 3, "seed": 4}),
            ("lnc_decoy_norad_pumilio_like", "Nuclear RBP-Sequestering Decoy Non-Coding RNA", "dynamic", {"mode": "decoy", "hairpins": 4, "seed": 5}),
            ("lnc_neat1_paraspeckle_core", "NEAT1 Architectural lncRNA Organizing Nuclear Paraspeckle", "structural", {"mode": "paraspeckle", "hairpins": 3, "seed": 1}),
            ("lnc_neat1_dense_6strand_shell", "Dense Core-Shell NEAT1_2 Paraspeckle Condensate", "structural", {"mode": "paraspeckle", "hairpins": 4, "seed": 2}),
            ("lnc_malat1_nuclear_speckle", "MALAT1 lncRNA Enriched in Active Splicing Nuclear Speckle", "active", {"mode": "paraspeckle", "hairpins": 2, "seed": 3}),
            ("lnc_firre_interchromosomal_hub", "FIRRE lncRNA Organizing Inter-Chromosomal Nuclear Hub", "structural", {"mode": "paraspeckle", "hairpins": 3, "seed": 4}),
            ("lnc_hsatiii_nuclear_stress_body", "HSATIII Satellite lncRNA Forming Nuclear Stress Body", "dynamic", {"mode": "paraspeckle", "hairpins": 4, "seed": 5}),
            ("lnc_ccat1_myc_superenhancer", "CCAT1-L lncRNA Stabilizing MYC Enhancer-Promoter Loop", "active", {"mode": "scaffold", "hairpins": 2, "seed": 7}),
            ("lnc_lun1_active_guide_loop", "Activating ncRNA-a Guiding Mediator to Neighboring Gene", "active", {"mode": "guide", "hairpins": 2, "seed": 6}),
            ("lnc_epigenetic_decoy_dnmt1", "ecCEBPA / DACOR1 lncRNA Decoy Inhibiting DNMT1", "active", {"mode": "decoy", "hairpins": 2, "seed": 6}),
            ("lnc_elena1_mediator_scaffold", "ELENA1 lncRNA Scaffolding Mediator-hnRNPL Active Complex", "active", {"mode": "scaffold", "hairpins": 4, "seed": 8}),
        ],
    ),
    # 33. xist_x_inactivation (25)
    (
        "xist_x_inactivation",
        "dna-rna-crispr",
        ("xist", "x_inactivation", "barr_body", "dosage_compensation", "lncrna"),
        ("GO:0009048", "SO:0001877"),
        [
            ("xist_full_cis_coating_xi", "Xist lncRNA Spreading in Cis to Coat Inactive X Chromosome", "repressed", {"stage": "coating", "coat": 0.9, "seed": 1}),
            ("xist_early_xic_initiation", "Early Xist Activation at X-Inactivation Center (XIC)", "dynamic", {"stage": "initiation", "coat": 0.45, "seed": 1}),
            ("xist_tsix_antisense_antagonism", "Tsix Antisense Repression Antagonizing Xist on Active X", "active", {"stage": "initiation", "coat": 0.35, "seed": 2}),
            ("xist_half_spread_spen_recruit", "Mid-Spreading Xist Recruiting SPEN-SMRT-HDAC3 Silencers", "dynamic", {"stage": "coating", "coat": 0.65, "seed": 2}),
            ("xist_repeat_a_gene_silencing", "Xist Repeat-A Motif Triggering Transcriptional Silencing", "repressed", {"stage": "coating", "coat": 0.8, "seed": 3}),
            ("xist_repeat_b_prc1_prc2_lock", "Xist Repeat-B/C Recruiting vPRC1 and PRC2 Along Xi", "repressed", {"stage": "coating", "coat": 1.0, "seed": 4}),
            ("xist_repeat_e_ciz1_anchoring", "Xist Repeat-E Anchoring Cloud via CIZ1 and hnRNP U", "structural", {"stage": "coating", "coat": 0.85, "seed": 5}),
            ("xist_barr_body_bipartite_dxz4", "Compacted Bipartite Barr Body (DXZ4 Hinge) at Nuclear Lamina", "repressed", {"stage": "barr_body", "seed": 1}),
            ("xist_barr_body_lbr_tethered", "LBR-Tethered Peripheral Barr Body Heterochromatin", "repressed", {"stage": "barr_body", "seed": 2}),
            ("xist_barr_body_smchd1_compact", "SMCHD1-Compacted Mature Inactive X Barr Body", "repressed", {"stage": "barr_body", "seed": 3}),
            ("xist_barr_body_macroh2a_lock", "macroH2A and DNA-Methylation Locked Barr Body", "repressed", {"stage": "barr_body", "seed": 4}),
            ("xist_barr_body_loss_of_tads", "TAD-Depleted Bipartite Super-Domain Inactive X", "structural", {"stage": "barr_body", "seed": 5}),
            ("xist_escapee_gene_loop_out", "X-Inactivation Escapee Gene Looping Outside Xist Coat", "active", {"stage": "escapee", "coat": 0.8, "seed": 1}),
            ("xist_escapee_kdm6a_active", "KDM6A/KDM5C Escapee Locus Preserving Active H3K27ac", "active", {"stage": "escapee", "coat": 0.9, "seed": 2}),
            ("xist_escapee_par1_pseudoauto", "Pseudoautosomal Region (PAR1) Escaping Xist Coating", "active", {"stage": "escapee", "coat": 0.7, "seed": 3}),
            ("xist_escapee_ctcf_insulated", "CTCF-Insulated Escapee Domain Protruding from Xi", "active", {"stage": "escapee", "coat": 0.85, "seed": 4}),
            ("xist_imprinted_paternal_xi", "Imprinted Paternal X-Inactivation in Preimplantation Embryo", "repressed", {"stage": "initiation", "coat": 0.55, "seed": 3}),
            ("xist_random_xci_epiblast", "Random X-Chromosome Inactivation Choice in Epiblast", "dynamic", {"stage": "initiation", "coat": 0.65, "seed": 4}),
            ("xist_reactivation_icm_pgc", "Xist Extinction and X-Chromosome Reactivation in ICM/PGCs", "active", {"stage": "initiation", "coat": 0.3, "seed": 5}),
            ("xist_jpx_ftx_activators", "JPX/FTX Positive Regulators Activating Xist Transcription", "active", {"stage": "initiation", "coat": 0.5, "seed": 6}),
            ("xist_rnf12_rlm_dose_sensor", "RNF12/RLIM X-Dosage Sensor Initiating Xist Cloud", "dynamic", {"stage": "coating", "coat": 0.5, "seed": 6}),
            ("xist_xact_human_antagonist", "Human XACT lncRNA Co-Coating Active Preimplantation X", "poised", {"stage": "escapee", "coat": 0.6, "seed": 5}),
            ("xist_m6a_wtap_ythdc1_silence", "m6A-Modified Xist Recruiting YTHDC1 to Enforce Silencing", "repressed", {"stage": "coating", "coat": 0.95, "seed": 7}),
            ("xist_barr_body_dxz4_deletion", "DXZ4-Altered Barr Body Super-Domain Architecture", "dynamic", {"stage": "barr_body", "seed": 6}),
            ("xist_somatic_maintenance_lock", "Self-Sustaining Methylated Barr Body Maintenance State", "repressed", {"stage": "barr_body", "seed": 7}),
        ],
    ),
    # 34. epigenome_browser_tracks (25)
    (
        "epigenome_browser_tracks",
        "signaling-arrows",
        ("chip_seq", "cut_and_tag", "cut_and_run", "atac_seq", "genome_browser", "epigenomics"),
        ("GO:0006325",),
        [
            ("track_chip_narrow_broad_atac", "Multi-Track Genome Browser (ChIP-seq Narrow, Broad & ATAC-seq)", "active", {"tracks": 3, "styles": ("narrow", "broad", "atac"), "arcs": False, "seed": 1}),
            ("track_chip_with_hic_arcs", "Epigenome Browser with Hi-C Enhancer-Promoter Interaction Arcs", "active", {"tracks": 3, "styles": ("narrow", "atac", "narrow"), "arcs": True, "seed": 2}),
            ("track_cut_and_tag_sharp_peaks", "CUT&Tag Ultra-Low-Background Sharp Histone Peak Tracks", "active", {"tracks": 3, "styles": ("narrow", "narrow", "narrow"), "arcs": False, "seed": 3}),
            ("track_cut_and_run_tf_footprint", "CUT&RUN High-Resolution Transcription Factor Footprint Track", "active", {"tracks": 2, "styles": ("footprint", "narrow"), "arcs": False, "seed": 1}),
            ("track_atac_footprint_plus_arcs", "ATAC-seq TF Footprint Coupled with Promoter Looping Arcs", "active", {"tracks": 2, "styles": ("footprint", "atac"), "arcs": True, "seed": 2}),
            ("track_h3k27me3_broad_domain", "Broad Repressive H3K27me3 Polycomb ChIP-seq Domain Track", "repressed", {"tracks": 2, "styles": ("broad", "broad"), "arcs": False, "seed": 4}),
            ("track_bivalent_h3k4_h3k27", "Bivalent Promoter Track (Sharp H3K4me3 + Broad H3K27me3)", "poised", {"tracks": 2, "styles": ("narrow", "broad"), "arcs": False, "seed": 5}),
            ("track_active_enhancer_duo", "Active Enhancer Signature (ATAC-seq + H3K27ac ChIP-seq)", "active", {"tracks": 2, "styles": ("atac", "narrow"), "arcs": True, "seed": 6}),
            ("track_wgbs_methylation_bars", "Whole-Genome Bisulfite Sequencing (WGBS) CpG Methylation Track", "structural", {"tracks": 2, "styles": ("atac", "atac"), "arcs": False, "seed": 7}),
            ("track_wgbs_plus_h3k4me3_dip", "Unmethylated CpG Valley Aligned with H3K4me3 Promoter Peak", "active", {"tracks": 3, "styles": ("atac", "narrow", "footprint"), "arcs": False, "seed": 8}),
            ("track_pro_seq_nascent_pause", "PRO-seq Promoter-Proximal Pausing and Gene-Body Signal", "poised", {"tracks": 2, "styles": ("narrow", "broad"), "arcs": True, "seed": 3}),
            ("track_dnase_seq_hypersensitive", "DNase-seq Hypersensitive Site (DHS) and TF Footprint", "active", {"tracks": 3, "styles": ("footprint", "footprint", "narrow"), "arcs": False, "seed": 4}),
            ("track_mnase_seq_nucleosome_map", "MNase-seq Phased Nucleosome Positioning Dyad Track", "structural", {"tracks": 2, "styles": ("atac", "footprint"), "arcs": False, "seed": 5}),
            ("track_h3k36me3_transcribed_body", "H3K36me3 Broad Gene-Body Elongation ChIP-seq Track", "active", {"tracks": 3, "styles": ("broad", "narrow", "atac"), "arcs": False, "seed": 9}),
            ("track_h3k9me3_heterochromatin", "H3K9me3 Broad Constitutive Heterochromatin Domain Track", "repressed", {"tracks": 3, "styles": ("broad", "broad", "atac"), "arcs": False, "seed": 6}),
            ("track_ctcf_cohesin_colocalize", "Colocalized CTCF and RAD21 Cohesin ChIP-seq Boundary Peaks", "structural", {"tracks": 2, "styles": ("narrow", "narrow"), "arcs": True, "seed": 7}),
            ("track_multiome_scatac_scrna", "Single-Cell Multiome Pseudo-Bulk ATAC and Gene-Link Arcs", "active", {"tracks": 3, "styles": ("atac", "footprint", "narrow"), "arcs": True, "seed": 8}),
            ("track_differential_peak_gain", "Differential ChIP-seq / ATAC-seq Chromatin Opening Track", "dynamic", {"tracks": 3, "styles": ("narrow", "atac", "broad"), "arcs": True, "seed": 9}),
            ("track_super_enhancer_stitched", "Stitched Super-Enhancer Broad H3K27ac Signal Plateau", "active", {"tracks": 2, "styles": ("broad", "atac"), "arcs": True, "seed": 10}),
            ("track_damid_lamin_b1_lad", "Lamin B1 DamID Broad LAD Signal Domain Track", "repressed", {"tracks": 2, "styles": ("broad", "broad"), "arcs": True, "seed": 11}),
            ("track_drip_seq_rloop_peaks", "DRIP-seq R-Loop Enrichment Aligned to Promoter and Terminator", "structural", {"tracks": 3, "styles": ("narrow", "broad", "narrow"), "arcs": False, "seed": 10}),
            ("track_g4_cut_and_tag_profile", "BG4 CUT&Tag Endogenous G-Quadruplex Peak Track", "active", {"tracks": 2, "styles": ("footprint", "broad"), "arcs": False, "seed": 11}),
            ("track_chromhmm_state_stack", "Multi-Mark ChromHMM Combinatorial Epigenome Track Stack", "structural", {"tracks": 3, "styles": ("broad", "narrow", "footprint"), "arcs": False, "seed": 12}),
            ("track_single_track_atac_summit", "Single-Track High-Resolution ATAC-seq Accessibility Summits", "active", {"tracks": 1, "styles": ("narrow",), "arcs": True, "seed": 13}),
            ("track_single_track_footprint", "Single-Track Deep-Sequenced TF Binding Footprint Profile", "structural", {"tracks": 1, "styles": ("footprint",), "arcs": False, "seed": 14}),
        ],
    ),
    # 35. atac_tn5_tagmentation (25)
    (
        "atac_tn5_tagmentation",
        "labware-assays",
        ("atac_seq", "tn5_transposase", "tagmentation", "cut_and_tag", "chromatin_accessibility"),
        ("GO:0006325",),
        [
            ("atac_tn5_nfr_tagmentation", "Hyperactive Tn5 Transposase Tagmenting Open Chromatin NFR", "active", {"mode": "tagment", "seed": 1}),
            ("atac_tn5_adapter_insertion", "Tn5 Simultaneous DNA Cleavage and P5/P7 Adapter Ligation", "active", {"mode": "tagment", "seed": 2}),
            ("atac_omni_atac_nuclei_prep", "Omni-ATAC Low-Mitochondria Open Chromatin Tagmentation", "active", {"mode": "tagment", "seed": 3}),
            ("atac_single_cell_scatac_drop", "Single-Cell scATAC-seq Barcoded Droplet Tagmentation", "active", {"mode": "single_cell", "seed": 1}),
            ("atac_combinatorial_sci_atac", "Combinatorial Indexing sci-ATAC-seq Nuclear Barcoding", "active", {"mode": "single_cell", "seed": 2}),
            ("atac_multiome_joint_rna_atac", "Single-Cell Joint Multiome ATAC + RNA Nuclear Tagmentation", "active", {"mode": "single_cell", "seed": 3}),
            ("atac_spatial_atac_tissue_tag", "Spatial ATAC-seq In-Situ Tissue Barcoded Tagmentation", "active", {"mode": "single_cell", "seed": 4}),
            ("atac_asap_seq_multimodal", "Multimodal Surface-Protein and scATAC Nuclear Assay", "dynamic", {"mode": "single_cell", "seed": 5}),
            ("atac_cut_and_tag_pa_tn5", "CUT&Tag Antibody-Tethered Protein A-Tn5 Targeted Tagmentation", "active", {"mode": "cut_tag", "seed": 1}),
            ("atac_cut_and_tag_h3k27me3", "CUT&Tag Targeted Profiling of H3K27me3 Polycomb Domains", "repressed", {"mode": "cut_tag", "seed": 2}),
            ("atac_cut_and_tag_h3k4me3", "CUT&Tag Targeted Profiling of Active H3K4me3 Promoters", "active", {"mode": "cut_tag", "seed": 3}),
            ("atac_cut_and_tag_tf_mapping", "CUT&Tag Antibody-Guided Transcription Factor Tagmentation", "active", {"mode": "cut_tag", "seed": 4}),
            ("atac_multi_cut_and_tag_dual", "Multiplexed Dual-Target Nanobody-Tn5 CUT&Tag Assay", "dynamic", {"mode": "cut_tag", "seed": 5}),
            ("atac_periodicity_4peak_ladder", "ATAC-seq Fragment Size Periodicity (NFR, 1N, 2N, 3N Ladder)", "structural", {"mode": "periodicity", "peaks": 4, "seed": 1}),
            ("atac_periodicity_3peak_qc", "ATAC-seq QC Fragment Distribution (NFR, Mono-, Di-Nucleosome)", "structural", {"mode": "periodicity", "peaks": 3, "seed": 2}),
            ("atac_periodicity_open_nfr_hi", "High-Enrichment Open-NFR ATAC-seq Library Size Profile", "active", {"mode": "periodicity", "peaks": 4, "seed": 3}),
            ("atac_periodicity_overtagment", "Over-Tagmented NFR-Skewed ATAC-seq Fragment Distribution", "dynamic", {"mode": "periodicity", "peaks": 3, "seed": 4}),
            ("atac_periodicity_mono_rich", "Mononucleosome-Enriched MNase/ATAC Fragment Profile", "structural", {"mode": "periodicity", "peaks": 4, "seed": 5}),
            ("atac_periodicity_tss_enrich", "High-TSS-Enrichment Validated ATAC-seq Size Profile", "active", {"mode": "periodicity", "peaks": 4, "seed": 6}),
            ("atac_periodicity_under_digest", "Under-Tagmented Broad-Fragment Chromatin Library Profile", "poised", {"mode": "periodicity", "peaks": 3, "seed": 7}),
            ("atac_bulk_excised_nfr_frag", "Excised Adapter-Flanked Open Chromatin DNA Fragment", "active", {"mode": "tagment", "seed": 4}),
            ("atac_fiber_seq_m6a_stamp", "Single-Molecule Accessible Chromatin Stamping Between Nucleosomes", "active", {"mode": "tagment", "seed": 5}),
            ("atac_single_cell_barcode_pool", "Barcoded scATAC-seq Nuclei Pool Ready for PCR Indexing", "structural", {"mode": "single_cell", "seed": 6}),
            ("atac_cut_and_tag_single_cell", "Single-Cell scCUT&Tag Antibody-Directed Tn5 Tagmentation", "active", {"mode": "cut_tag", "seed": 6}),
            ("atac_periodicity_cfdna_nuc", "Cell-Free DNA Nucleosomal Fragmentation Size Signature", "structural", {"mode": "periodicity", "peaks": 3, "seed": 8}),
        ],
    ),
    # 36. retrotransposon_element (25)
    (
        "retrotransposon_element",
        "dna-rna-crispr",
        ("transposon", "retrotransposon", "line1", "alu", "ltr", "erv", "tprt"),
        ("SO:0000180", "GO:0032197"),
        [
            ("te_line1_active_full_length", "Active Full-Length LINE-1 Retrotransposon (5'UTR-ORF1-ORF2-pA)", "active", {"te_class": "line1", "active": True, "seed": 1}),
            ("te_line1_methylated_silenced", "CpG-Methylated Silenced LINE-1 Retrotransposon Locus", "repressed", {"te_class": "line1", "active": False, "seed": 2}),
            ("te_line1_somatic_brain_jump", "Neuronal Somatic LINE-1 Copy-Paste Retrotransposition", "dynamic", {"te_class": "line1", "active": True, "seed": 3}),
            ("te_line1_cancer_hypomethyl", "Cancer Hypomethylation Reactivating LINE-1 Element", "active", {"te_class": "line1", "active": True, "seed": 4}),
            ("te_line1_5prime_truncated", "Epigenetically Locked Truncated LINE-1 Insertion", "repressed", {"te_class": "line1", "active": False, "seed": 5}),
            ("te_alu_sine_bipartite_active", "Alu SINE Bipartite Retrotransposon with Folded 7SL RNA", "active", {"te_class": "alu", "active": True, "seed": 1}),
            ("te_alu_methylated_silenced", "Hypermethylated Silenced Alu SINE Repeat Element", "repressed", {"te_class": "alu", "active": False, "seed": 2}),
            ("te_alu_line1_trans_mobilized", "LINE-1 ORF2p Trans-Mobilized Alu SINE Element", "dynamic", {"te_class": "alu", "active": True, "seed": 3}),
            ("te_alu_exonization_splicing", "Intronic Alu Repeat Driving Cryptic Exonization", "dynamic", {"te_class": "alu", "active": True, "seed": 4}),
            ("te_sva_composite_retroelement", "SVA Composite Hominid Non-Autonomous Retrotransposon", "repressed", {"te_class": "alu", "active": False, "seed": 5}),
            ("te_erv_ltr_active_provirus", "Endogenous Retrovirus (ERV/LTR) Active Retrotransposon", "active", {"te_class": "ltr", "active": True, "seed": 1}),
            ("te_erv_ltr_silenced_5mc", "Methylated Silenced ERV/LTR Retrotransposon (gag-pol-env)", "repressed", {"te_class": "ltr", "active": False, "seed": 2}),
            ("te_hervk_embryonic_active", "HERV-K Embryonic-Stage Active LTR Retroelement", "active", {"te_class": "ltr", "active": True, "seed": 3}),
            ("te_mervl_2cell_totipotent", "MERVL 2-Cell Totipotency-Associated LTR Retrotransposon", "active", {"te_class": "ltr", "active": True, "seed": 4}),
            ("te_solo_ltr_exapted_enhancer", "Exapted LTR Regulatory Element Co-Opted as Host Enhancer", "poised", {"te_class": "ltr", "active": False, "seed": 5}),
            ("te_dna_transposon_tir_jump", "Cut-and-Paste DNA Transposon with Inverted TIR Repeats", "dynamic", {"te_class": "dna_te", "active": True, "seed": 1}),
            ("te_piggybac_dna_transposon", "PiggyBac-Class Cut-and-Paste DNA Transposon Vector", "active", {"te_class": "dna_te", "active": True, "seed": 2}),
            ("te_sleeping_beauty_tc1_mariner", "Tc1/Mariner Family DNA Transposon Excision-Insertion", "dynamic", {"te_class": "dna_te", "active": True, "seed": 3}),
            ("te_rag1_domesticated_transposon", "RAG1/2 Domesticated Transib DNA Transposon Architecture", "structural", {"te_class": "dna_te", "active": False, "seed": 4}),
            ("te_helitron_rolling_circle", "Autonomous DNA Transposon with Flanking Inverted Repeats", "structural", {"te_class": "dna_te", "active": False, "seed": 5}),
            ("te_tprt_orf2p_nick_reverse", "Target-Primed Reverse Transcription (TPRT) LINE-1 Insertion", "dynamic", {"te_class": "tprt", "active": True, "seed": 1}),
            ("te_tprt_polyA_priming_step", "TPRT 3-Prime Hydroxyl Nick Priming on LINE-1 Poly(A) Tail", "dynamic", {"te_class": "tprt", "active": True, "seed": 2}),
            ("te_tprt_second_strand_nick", "TPRT Second-Strand Cleavage Generating Target Site Duplication", "dynamic", {"te_class": "tprt", "active": True, "seed": 3}),
            ("te_tprt_alu_hijack_orf2p", "Alu RNA Hijacking LINE-1 ORF2p During TPRT Insertion", "dynamic", {"te_class": "tprt", "active": True, "seed": 4}),
            ("te_tprt_replication_coupled", "S-Phase Replication-Coupled LINE-1 TPRT Integration", "dynamic", {"te_class": "tprt", "active": True, "seed": 5}),
        ],
    ),
    # 37. te_silencing_krab_pirna (25)
    (
        "te_silencing_krab_pirna",
        "proteins-molecules",
        ("krab_zfp", "kap1", "setdb1", "pirna", "piwi", "hush_complex", "te_silencing"),
        ("GO:0031935", "GO:0034968"),
        [
            ("tesil_krab_zfp_kap1_setdb1", "KRAB-ZFP Recruiting KAP1/TRIM28 and SETDB1 to Silence TE", "repressed", {"pathway": "krab", "marks": 3, "seed": 1}),
            ("tesil_krab_zfp_4mark_lock", "KRAB-ZFP/KAP1 Locking ERV with Dense H3K9me3 and 5mC", "repressed", {"pathway": "krab", "marks": 4, "seed": 2}),
            ("tesil_krab_zfp_nurd_deacetyl", "KAP1 Recruiting NuRD HDAC and HP1 to Silence Retroelement", "repressed", {"pathway": "krab", "marks": 2, "seed": 3}),
            ("tesil_zfp809_mlv_silencing", "ZFP809 Recognizing Retroviral PBS to Nucleate KAP1 Silencing", "repressed", {"pathway": "krab", "marks": 3, "seed": 4}),
            ("tesil_znf91_sva_arms_race", "ZNF91/ZNF93 Evolutionary Arms-Race Silencing of SVA/L1", "repressed", {"pathway": "krab", "marks": 4, "seed": 5}),
            ("tesil_zfp57_icr_kap1_guard", "ZFP57-KAP1 Dual Maintenance of Imprint and ERV Silencing", "structural", {"pathway": "krab", "marks": 2, "seed": 6}),
            ("tesil_kap1_dnmt3a_permanent", "KAP1-Recruited DNMT3A Establishing Heritable TE 5mC", "repressed", {"pathway": "krab", "marks": 4, "seed": 7}),
            ("tesil_pirna_nuclear_piwi_tgs", "Nuclear PIWI-piRNA Complex Guiding Cotranscriptional TE Silencing", "repressed", {"pathway": "pirna_nuc", "marks": 3, "seed": 1}),
            ("tesil_piwil4_miwi2_denovo_5mc", "MIWI2 (PIWIL4) Directing De Novo DNA Methylation in Germline", "repressed", {"pathway": "pirna_nuc", "marks": 4, "seed": 2}),
            ("tesil_panoramix_sfinx_setdb1", "PIWI-Panoramix/SFiNX Recruiting SETDB1 H3K9me3 to TE", "repressed", {"pathway": "pirna_nuc", "marks": 3, "seed": 3}),
            ("tesil_spocd1_dnmt3c_germline", "MIWI2-SPOCD1-DNMT3C Methylating Young Germline LINE-1", "repressed", {"pathway": "pirna_nuc", "marks": 4, "seed": 4}),
            ("tesil_pirna_nascent_rna_scan", "Nuclear piRNA Scanning Nascent Retrotransposon Transcript", "dynamic", {"pathway": "pirna_nuc", "marks": 2, "seed": 5}),
            ("tesil_pirna_nxf2_export_block", "PIWI-NXF2 Complex Blocking Nuclear Export of TE mRNA", "repressed", {"pathway": "pirna_nuc", "marks": 2, "seed": 6}),
            ("tesil_pirna_ping_pong_cycle", "Cytoplasmic piRNA Ping-Pong Amplification Cycle (Aub/Ago3)", "active", {"pathway": "ping_pong", "seed": 1}),
            ("tesil_mili_miwi2_germline_loop", "MILI-MIWI2 Secondary piRNA Biogenesis Ping-Pong Loop", "active", {"pathway": "ping_pong", "seed": 2}),
            ("tesil_piwil2_piwil4_slicing", "PIWI Endonuclease Slicing Sense and Antisense TE Transcripts", "dynamic", {"pathway": "ping_pong", "seed": 3}),
            ("tesil_nuage_perinuclear_pong", "Perinuclear Nuage Germ-Granule piRNA Ping-Pong Processing", "structural", {"pathway": "ping_pong", "seed": 4}),
            ("tesil_tudor_tdrd_ping_scaffold", "Tudor-Domain Scaffold Coordinating piRNA Ping-Pong Cleavage", "structural", {"pathway": "ping_pong", "seed": 5}),
            ("tesil_hush_tasor_mpp8_morc2", "HUSH Complex (TASOR-MPP8-Periphilin) and MORC2 Silencing L1", "repressed", {"pathway": "hush", "marks": 3, "seed": 1}),
            ("tesil_hush_intronless_defense", "HUSH Genomic Immune Defense Against Intronless Mobile DNA", "repressed", {"pathway": "hush", "marks": 4, "seed": 2}),
            ("tesil_hush_setdb1_h3k9me3", "HUSH-SETDB1 Spreading H3K9me3 Across Full-Length LINE-1", "repressed", {"pathway": "hush", "marks": 3, "seed": 3}),
            ("tesil_hush_morc2_compaction", "MORC2 ATPase Compacting HUSH-Targeted Retroelement", "repressed", {"pathway": "hush", "marks": 2, "seed": 4}),
            ("tesil_hush_hiv_provirus_lock", "HUSH Silencing Integrated Retroviral Provirus Chromatin", "repressed", {"pathway": "hush", "marks": 4, "seed": 5}),
            ("tesil_hush_vpx_degradation", "Antagonism of HUSH Complex Reactivating Silenced Locus", "dynamic", {"pathway": "hush", "marks": 2, "seed": 6}),
            ("tesil_krab_zfp_early_emb_wave", "Embryonic KRAB-ZFP Wave Establishing ERV Heterochromatin", "repressed", {"pathway": "krab", "marks": 3, "seed": 8}),
        ],
    ),
    # 38. replication_fork_mcm (25)
    (
        "replication_fork_mcm",
        "dna-rna-crispr",
        ("replication_fork", "mcm_helicase", "cmg", "okazaki_fragments", "leading_lagging"),
        ("GO:0006260", "GO:0071162"),
        [
            ("repfork_canonical_cmg_okazaki", "DNA Replication Fork with CMG/MCM2-7 Helicase and Okazaki Fragments", "active", {"mode": "canonical", "okazaki": 3, "flip": False}),
            ("repfork_canonical_2okazaki", "Replication Fork with Two Active Lagging-Strand Okazaki Fragments", "active", {"mode": "canonical", "okazaki": 2, "flip": False}),
            ("repfork_canonical_4okazaki", "High-Processivity Fork with Four Lagging Okazaki Fragments", "active", {"mode": "canonical", "okazaki": 4, "flip": False}),
            ("repfork_leftward_moving_fork", "Leftward-Propagating Replication Fork with MCM2-7 Helicase", "active", {"mode": "canonical", "okazaki": 3, "flip": True}),
            ("repfork_leftward_4okazaki", "Leftward Fork with Dense Lagging Okazaki Synthesis", "active", {"mode": "canonical", "okazaki": 4, "flip": True}),
            ("repfork_leftward_2okazaki", "Leftward Early-Stage Replication Fork", "active", {"mode": "canonical", "okazaki": 2, "flip": True}),
            ("repfork_rpa_ssdna_trombone", "RPA-Coated Lagging-Strand ssDNA Loop at Replication Fork", "structural", {"mode": "rpa_loop", "okazaki": 3, "flip": False}),
            ("repfork_rpa_2okazaki_gap", "Extended RPA-Protected ssDNA Gap on Lagging Template", "dynamic", {"mode": "rpa_loop", "okazaki": 2, "flip": False}),
            ("repfork_rpa_4okazaki_active", "Rapid Okazaki Maturation with RPA-Coated Lagging Loop", "active", {"mode": "rpa_loop", "okazaki": 4, "flip": False}),
            ("repfork_rpa_leftward_loop", "Leftward Replication Fork with RPA-Protected Lagging ssDNA", "structural", {"mode": "rpa_loop", "okazaki": 3, "flip": True}),
            ("repfork_stalled_atr_stress", "Stalled Replication Fork with Lesion Block and ATR Signaling", "repressed", {"mode": "stalled", "okazaki": 3, "flip": False}),
            ("repfork_stalled_2okazaki_block", "Replication Stress Fork Pausing Ahead of DNA Adduct", "repressed", {"mode": "stalled", "okazaki": 2, "flip": False}),
            ("repfork_stalled_4okazaki_uncoup", "Helicase-Polymerase Uncoupling at Stalled Replication Fork", "repressed", {"mode": "stalled", "okazaki": 4, "flip": False}),
            ("repfork_stalled_leftward_block", "Leftward Stalled Replication Fork Triggering Phospho-Checkpoint", "repressed", {"mode": "stalled", "okazaki": 3, "flip": True}),
            ("repfork_stalled_left_2okazaki", "Leftward Lesion-Blocked Fork Undergoing Stress Response", "repressed", {"mode": "stalled", "okazaki": 2, "flip": True}),
            ("repfork_origin_firing_bubble", "Bidirectional Origin Firing with Twin CMG Helicases", "active", {"mode": "origin_fire", "okazaki": 2, "flip": False}),
            ("repfork_early_sphase_origin", "Early S-Phase Euchromatic Replication Origin Bubble", "active", {"mode": "origin_fire", "okazaki": 3, "flip": False}),
            ("repfork_late_sphase_origin", "Late S-Phase Heterochromatic Replication Origin Firing", "poised", {"mode": "origin_fire", "okazaki": 4, "flip": False}),
            ("repfork_ddk_cdk_activation", "DDK/CDK-Activated MCM2-7 Double-Hexamer Origin Separation", "dynamic", {"mode": "origin_fire", "okazaki": 2, "flip": True}),
            ("repfork_dormant_origin_rescue", "Dormant Origin Firing to Rescue Neighboring Stalled Fork", "active", {"mode": "origin_fire", "okazaki": 3, "flip": True}),
            ("repfork_pol_eps_leading_clamp", "Pol Epsilon Leading-Strand Continuous Synthesis Behind CMG", "active", {"mode": "canonical", "okazaki": 3, "flip": False}),
            ("repfork_fen1_lig1_maturation", "FEN1 Flap Cleavage and LIG1 Sealing of Okazaki Fragments", "active", {"mode": "rpa_loop", "okazaki": 4, "flip": True}),
            ("repfork_top1_ahead_supercoil", "Positive Supercoil Relief Ahead of Active CMG Helicase", "dynamic", {"mode": "canonical", "okazaki": 2, "flip": True}),
            ("repfork_timeless_tipin_protect", "Fork Protection Complex Stabilizing Stalled Replisome", "poised", {"mode": "stalled", "okazaki": 4, "flip": True}),
            ("repfork_converging_termination", "Converging Bidirectional Replication Bubble Termination", "dynamic", {"mode": "origin_fire", "okazaki": 4, "flip": True}),
        ],
    ),
    # 39. replication_histone_recycling (25)
    (
        "replication_histone_recycling",
        "dna-rna-crispr",
        ("histone_recycling", "epigenetic_inheritance", "caf1", "asf1", "mcm2", "replication_coupled"),
        ("GO:0006334", "GO:0006260"),
        [
            ("hrec_symmetric_h3k27me3_split", "Symmetric Parental H3K27me3 Histone Recycling to Both Daughters", "structural", {"mode": "symmetric", "mark": "me3"}),
            ("hrec_symmetric_h3k9me3_split", "Symmetric Parental H3K9me3 Heterochromatin Recycling", "repressed", {"mode": "symmetric", "mark": "me3"}),
            ("hrec_symmetric_h3k4me3_active", "Symmetric Parental H3K4me3 Active-Mark Inheritance", "active", {"mode": "symmetric", "mark": "me3"}),
            ("hrec_symmetric_h2ak119ub_copy", "Symmetric Parental Ubiquitin-Marked Chromatin Inheritance", "repressed", {"mode": "symmetric", "mark": "ub"}),
            ("hrec_symmetric_h3s10ph_mark", "Symmetric Replication-Coupled Histone Segregation", "dynamic", {"mode": "symmetric", "mark": "ph"}),
            ("hrec_symmetric_h3k4me1_enh", "Symmetric Enhancer H3K4me1 Parental Tetramer Partition", "poised", {"mode": "symmetric", "mark": "me1"}),
            ("hrec_asymmetric_leading_bias", "Asymmetric Parental Histone Segregation Onto Leading Strand", "dynamic", {"mode": "asymmetric", "mark": "me3"}),
            ("hrec_asymmetric_stem_fate", "Stem-Cell Asymmetric Epigenetic Inheritance of Old Histones", "active", {"mode": "asymmetric", "mark": "ac"}),
            ("hrec_asymmetric_mcm2_mutant", "MCM2-Binding-Deficient Leading-Biased Histone Partition", "dynamic", {"mode": "asymmetric", "mark": "me2"}),
            ("hrec_asymmetric_pole34_loss", "POLE3/POLE4-Deficient Biased Parental Histone Transfer", "dynamic", {"mode": "asymmetric", "mark": "me1"}),
            ("hrec_asymmetric_ub_retention", "Asymmetric Retention of Repressive Polycomb Histones", "repressed", {"mode": "asymmetric", "mark": "ub"}),
            ("hrec_asymmetric_phospho_bias", "Asymmetric Old-vs-New Histone Partition in Germline Stem Cell", "dynamic", {"mode": "asymmetric", "mark": "ph"}),
            ("hrec_caf1_de_novo_h31_deposit", "CAF-1 Chaperone Depositing Newly Synthesized H3.1-H4 Behind PCNA", "active", {"mode": "caf1_de_novo", "mark": "ac"}),
            ("hrec_asf1_mcm2_chaperone_hand", "ASF1-MCM2 Chaperone Hand-Off of Dimeric Histones", "structural", {"mode": "caf1_de_novo", "mark": "me3"}),
            ("hrec_hat1_h4k5k12ac_nascent", "HAT1-Acetylated Nascent H3-H4 Deposition via CAF-1", "active", {"mode": "caf1_de_novo", "mark": "la"}),
            ("hrec_nap1_fact_h2ah2b_reload", "FACT and NAP1 Reloading H2A-H2B Dimers Behind Fork", "structural", {"mode": "caf1_de_novo", "mark": "open"}),
            ("hrec_de_novo_unmarked_dilute", "Two-Fold Post-Replication Epigenetic Mark Dilution", "dynamic", {"mode": "caf1_de_novo", "mark": "me1"}),
            ("hrec_de_novo_chromatin_matur", "Nascent Chromatin Assembly and Nucleosome Maturation", "structural", {"mode": "caf1_de_novo", "mark": "me2"}),
            ("hrec_read_write_prc2_restore", "Post-Replication PRC2 Read-Write Restoration of H3K27me3", "repressed", {"mode": "restoration", "mark": "me3"}),
            ("hrec_read_write_suv39_restore", "Post-Replication SUV39H1 Restoration of H3K9me3 Memory", "repressed", {"mode": "restoration", "mark": "me3"}),
            ("hrec_read_write_active_ac", "Rapid Post-Replication Histone Acetylation Restoration", "active", {"mode": "restoration", "mark": "ac"}),
            ("hrec_read_write_ub_restore", "Post-Replication PRC1 H2AK119ub1 Chromatin Restoration", "repressed", {"mode": "restoration", "mark": "ub"}),
            ("hrec_read_write_slow_g1_recov", "Slow G1-Phase Epigenetic Memory Recovery Across New Octamers", "dynamic", {"mode": "restoration", "mark": "me1"}),
            ("hrec_read_write_fast_s_recov", "Fast S-Phase Active-Domain Epigenetic Memory Propagation", "active", {"mode": "restoration", "mark": "cr"}),
            ("hrec_asymmetric_fate_diverge", "Replication-Coupled Epigenetic Divergence of Sister Chromatids", "dynamic", {"mode": "asymmetric", "mark": "cr"}),
        ],
    ),
    # 40. mitotic_condensin_scaffold (25)
    (
        "mitotic_condensin_scaffold",
        "dna-rna-crispr",
        ("mitotic_chromosome", "condensin", "topoisomerase_ii", "chromatin_scaffold", "sister_chromatids"),
        ("GO:0000796", "GO:0030261"),
        [
            ("mit_condensin_ii_i_helical_axis", "Mitotic Chromosome Helical Axis with Condensin II and Nested Condensin I", "structural", {"view": "axis", "loops": 5, "condensin1": True, "seed": 1}),
            ("mit_condensin_ii_outer_only", "Prophase Condensin II Outer Axial Loop Array (Pre-NEBD)", "dynamic", {"view": "axis", "loops": 5, "condensin1": False, "seed": 2}),
            ("mit_condensin_dense_6loop_axis", "Hyper-Condensed Metaphase 6-Loop Bottle-Brush Scaffold", "repressed", {"view": "axis", "loops": 6, "condensin1": True, "seed": 3}),
            ("mit_condensin_early_4loop_axis", "Early Prophase 4-Loop Axial Chromatin Compaction", "dynamic", {"view": "axis", "loops": 4, "condensin1": False, "seed": 4}),
            ("mit_condensin_top2a_helical", "Topoisomerase IIalpha and Condensin Helical Winding Spine", "structural", {"view": "axis", "loops": 5, "condensin1": True, "seed": 5}),
            ("mit_condensin_c1_nested_4loop", "Prometaphase Condensin I Loading Nested Inner Sub-Loops", "dynamic", {"view": "axis", "loops": 4, "condensin1": True, "seed": 6}),
            ("mit_condensin_c2_loss_wide", "Condensin II-Depleted Wide Unnested Loop Axis", "dynamic", {"view": "axis", "loops": 6, "condensin1": False, "seed": 7}),
            ("mit_cross_section_rosette_7", "Mitotic Chromatid Radial Rosette Cross-Section (7 Petals)", "structural", {"view": "cross_section", "loops": 5, "condensin1": True, "seed": 1}),
            ("mit_cross_section_rosette_8", "Dense 8-Petal Radial Chromatin Loop Cross-Section", "repressed", {"view": "cross_section", "loops": 6, "condensin1": True, "seed": 2}),
            ("mit_cross_section_rosette_6", "6-Petal Prophase Chromatid Radial Cross-Section", "structural", {"view": "cross_section", "loops": 4, "condensin1": False, "seed": 3}),
            ("mit_cross_section_c1_ring", "Condensin I Inner Radial Ring Organizing Nested Loops", "structural", {"view": "cross_section", "loops": 5, "condensin1": True, "seed": 4}),
            ("mit_cross_section_uncompacted", "Condensin I-Depleted Fluffy Chromatid Cross-Section", "dynamic", {"view": "cross_section", "loops": 5, "condensin1": False, "seed": 5}),
            ("mit_cross_section_8petal_open", "Wide-Radius 8-Loop Chromatid Axial Cross-Section", "structural", {"view": "cross_section", "loops": 6, "condensin1": False, "seed": 6}),
            ("mit_cross_section_6petal_nested", "Compact 6-Loop Nested Mitotic Chromatid Core", "repressed", {"view": "cross_section", "loops": 4, "condensin1": True, "seed": 7}),
            ("mit_sister_chromatids_cohesin", "Paired Mitotic Sister Chromatids with Centromeric Cohesin", "structural", {"view": "sister_pair", "seed": 1}),
            ("mit_sister_shugoshin_protect", "Shugoshin (SGO1-PP2A) Protecting Centromeric Cohesin", "structural", {"view": "sister_pair", "seed": 2}),
            ("mit_sister_kinetochore_plates", "Metaphase Sister Chromatids with Bi-Oriented Kinetochores", "active", {"view": "sister_pair", "seed": 3}),
            ("mit_sister_arm_cohesin_removed", "Prophase Pathway Clearing Arm Cohesin to Resolve Sisters", "dynamic", {"view": "sister_pair", "seed": 4}),
            ("mit_sister_separase_anaphase", "Pre-Anaphase Separase Target at Centromeric Cohesin Waist", "dynamic", {"view": "sister_pair", "seed": 5}),
            ("mit_sister_decatenation_top2a", "Topoisomerase IIalpha Decatenating Sister Chromatid Arms", "active", {"view": "sister_pair", "seed": 6}),
            ("mit_bottle_brush_kif4a_axis", "KIF4A Chromokinesin Stabilizing Condensin Axial Scaffold", "structural", {"view": "axis", "loops": 6, "condensin1": True, "seed": 8}),
            ("mit_bottle_brush_telophase_open", "Telophase Condensin Unloading and TAD Re-Emergence", "dynamic", {"view": "axis", "loops": 4, "condensin1": False, "seed": 9}),
            ("mit_bottle_brush_h3s10ph_pack", "Aurora B H3S10ph-Associated Mitotic Loop Condensation", "repressed", {"view": "axis", "loops": 5, "condensin1": True, "seed": 10}),
            ("mit_cross_section_kif4a_core", "Central TopoII-KIF4A-Condensin Core Axis Cross-Section", "structural", {"view": "cross_section", "loops": 5, "condensin1": True, "seed": 8}),
            ("mit_sister_meiosis_i_rec8", "Meiotic REC8-Cohesin Paired Homolog/Sister Scaffold", "structural", {"view": "sister_pair", "seed": 7}),
        ],
    ),
]

ALL_CATALOG_GROUPS = CATALOG_GROUPS_A + CATALOG_GROUPS_B


# ===========================================================================
# Strict Bounding Box, Primitive Count & Colorless-Hash Verifier
# ===========================================================================

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
_PATH_TOKEN_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+\.?\d*|\.\d+))")
_PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}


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
            xs.append(cx)
            ys.append(cy)
            i += 2
        elif cmd in ("m", "l", "t"):
            cx += float(tokens[i])
            cy += float(tokens[i + 1])
            xs.append(cx)
            ys.append(cy)
            i += 2
        elif cmd == "H":
            cx = float(tokens[i])
            xs.append(cx)
            i += 1
        elif cmd == "h":
            cx += float(tokens[i])
            xs.append(cx)
            i += 1
        elif cmd == "V":
            cy = float(tokens[i])
            ys.append(cy)
            i += 1
        elif cmd == "v":
            cy += float(tokens[i])
            ys.append(cy)
            i += 1
        elif cmd in ("Q", "S"):
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([x1, x2])
            ys.extend([y1, y2])
            cx, cy = x2, y2
            i += 4
        elif cmd in ("q", "s"):
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([cx + x1, cx + x2])
            ys.extend([cy + y1, cy + y2])
            cx += x2
            cy += y2
            i += 4
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([x1, x2, x3])
            ys.extend([y1, y2, y3])
            cx, cy = x3, y3
            i += 6
        elif cmd == "c":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([cx + x1, cx + x2, cx + x3])
            ys.extend([cy + y1, cy + y2, cy + y3])
            cx += x3
            cy += y3
            i += 6
        elif cmd == "A":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            xs.extend([cx, x, 0.5 * (cx + x) - rx, 0.5 * (cx + x) + rx])
            ys.extend([cy, y, 0.5 * (cy + y) - ry, 0.5 * (cy + y) + ry])
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            xs.extend([cx, cx + dx, cx - rx, cx + rx])
            ys.extend([cy, cy + dy, cy - ry, cy + ry])
            cx += dx
            cy += dy
            i += 7
        else:
            i += 1
    if not xs:
        return (64.0, 64.0, 64.0, 64.0)
    return (min(xs), min(ys), max(xs), max(ys))


def check_svg_geometry(svg_text: str) -> Tuple[int, Tuple[float, float, float, float]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    for el in root.iter():
        tag = el.tag.split("}", 1)[-1].lower()
        if tag not in _PRIMITIVE_TAGS:
            continue
        prims += 1
        a = el.attrib
        sw = float(a.get("stroke-width", "0") or 0.0) * 0.5
        if tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            rmx = max(rx, ry) if "transform" in a else rx
            rmy = max(rx, ry) if "transform" in a else ry
            bx0, by0, bx1, by1 = cx - rmx - sw, cy - rmy - sw, cx + rmx + sw, cy + rmy + sw
        elif tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            bx0, by0, bx1, by1 = x - sw, y - sw, x + w + sw, y + h + sw
        elif tag == "line":
            x1, y1, x2, y2 = float(a["x1"]), float(a["y1"]), float(a["x2"]), float(a["y2"])
            bx0, by0, bx1, by1 = min(x1, x2) - sw, min(y1, y2) - sw, max(x1, x2) + sw, max(y1, y2) + sw
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(a.get("points", ""))]
            xs, ys = nums[0::2], nums[1::2]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
        else:
            bx0, by0, bx1, by1 = _path_bbox(a.get("d", ""))
            bx0 -= sw
            by0 -= sw
            bx1 += sw
            by1 += sw
        min_x = min(min_x, bx0)
        min_y = min(min_y, by0)
        max_x = max(max_x, bx1)
        max_y = max(max_y, by1)
    return prims, (min_x, min_y, max_x, max_y)


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    assert len(ALL_CATALOG_GROUPS) == 40, f"Expected 40 archetype groups, got {len(ALL_CATALOG_GROUPS)}"
    assert len(ARCHETYPE_RENDERERS) >= 36, f"Expected >= 36 renderers, got {len(ARCHETYPE_RENDERERS)}"

    for g_idx, (arch_key, category, base_tags, base_onto, items) in enumerate(ALL_CATALOG_GROUPS):
        assert arch_key in ARCHETYPE_RENDERERS, f"Missing renderer for '{arch_key}'"
        assert len(items) == 25, f"Archetype '{arch_key}' has {len(items)} items != 25"
        renderer = ARCHETYPE_RENDERERS[arch_key]
        for v_idx, (slug, title, state_tag, sp) in enumerate(items):
            iid = f"{PREFIX}{slugify(slug)}"
            pal_name = PALETTE_NAMES[(g_idx + v_idx) % len(PALETTE_NAMES)]
            sec_name = PALETTE_NAMES[(g_idx + v_idx + 2) % len(PALETTE_NAMES)]
            p = PALETTES[pal_name]
            sec = PALETTES[sec_name]

            els = renderer(p, sec, {**sp, "_v": v_idx})
            svg_text = svg_doc(f"{iid} | {title} ({arch_key})", els)

            extra_tags = [w for w in slugify(title).split("_") if len(w) >= 3][:5]
            tags = list(dict.fromkeys([*base_tags, state_tag, *extra_tags]))
            records.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "collection": DOMAIN_TITLE,
                    "license": "CC0-1.0",
                    "palette": pal_name,
                    "tags": tags,
                    "ontology": list(base_onto),
                    "svg": svg_text,
                }
            )
    return records


def write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_errors: List[str] = []
    bounds_errors: List[str] = []
    dup_errors: List[str] = []

    prim_min, prim_max = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0
    lines: List[str] = []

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

        tm = check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        errs = lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")

        prims, (x0, y0, x1, y1) = check_svg_geometry(svg_text)
        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        g_min_x = min(g_min_x, x0)
        g_min_y = min(g_min_y, y0)
        g_max_x = max(g_max_x, x1)
        g_max_y = max(g_max_y, y1)
        if not (8 <= prims <= 50):
            prim_errors.append(f"{iid}: prims={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            bounds_errors.append(f"{iid}: bounds=({x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}) outside [14, 14, 114, 114]")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        colorless = HEX_COLOR_RE.sub("#COL", geom_only)
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            dup_errors.append(f"full dup: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            dup_errors.append(f"geom dup: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless in seen_colorless:
            dup_errors.append(f"colorless dup: {iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        assert rec.get("license") == "CC0-1.0", f"{iid}: license must be CC0-1.0"
        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec["collection"],
            "license": "CC0-1.0",
            "palette": rec["palette"],
            "tags": rec["tags"],
            "ontology": rec["ontology"],
            "svg": svg_text,
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    failures: List[str] = []
    for label, err_list in (
        ("ID errors", id_errors),
        ("Category errors", cat_errors),
        ("Trademark errors", tm_errors),
        ("Lint errors", lint_errors),
        ("Primitive count errors", prim_errors),
        ("Bounds errors", bounds_errors),
        ("Duplicate geometry errors", dup_errors),
    ):
        if err_list:
            failures.append(f"{label} ({len(err_list)}): {err_list[:10]}")
    if failures:
        raise AssertionError("\n".join(failures))

    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    zst_bytes = OUT_ZST.stat().st_size
    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "archetypes": len(ARCHETYPE_RENDERERS),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "lint_failures": 0,
        "trademark_leaks": 0,
        "prim_min": prim_min,
        "prim_max": prim_max,
        "bounds_envelope": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024, 1),
    }


def main() -> int:
    records = build_records()
    summary = write_v3_shard(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
