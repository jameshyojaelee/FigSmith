#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 01: Single-Cell & Spatial Multi-Omics (1,000 icons).

Generates 1,000 net-new, CC0-1.0 Editorial Flat-Scientific SVG icons (prefix `fs_ed_sc3_`)
across 40 genuinely distinct, scientifically accurate geometric archetype renderers and writes:
  corpus/editorial_scientific/expansion_v3/shard_v3_01.jsonl.zst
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

import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    VALID_ID_RE,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    lint_svg_str,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc as wrap_svg,
)
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark

DOMAIN_TITLE = "Single-Cell & Spatial Multi-Omics"
PREFIX = "fs_ed_sc3_"
TARGET_COUNT = 1000
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_01.jsonl.zst"

# Strictly allow only the 24 hex colors from the 6 Editorial Flat palettes
ALLOWED_PALETTE_HEXES = frozenset(
    c.upper() for pal in PALETTES.values() for c in pal.values()
)

# Extended commercial brand denylist for Single-Cell & Spatial Multi-Omics
V3_TRADEMARK_RE = re.compile(
    r"(?:10x|visium|xenium|cosmx|chromium|illumina|geomx|biorender|nanostring|"
    r"merscope|vizgen|akoya|phenocycler|codex|curio|rhapsody|tapestri|fluidigm|"
    r"takara|parse[\s_-]*bio|scalebio|fluent[\s_-]*bio|pipseq|pacbio|nanopore|"
    r"novaseq|nextseq|miseq|hiseq|element[\s_-]*bio|aviti|ultima[\s_-]*genomics)",
    re.IGNORECASE,
)

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
ID_PATTERN_RE = re.compile(r"^fs_ed_sc3_[a-z0-9_]+$")


# ---------------------------------------------------------------------------
# Reusable Geometry Helpers (strictly clamped within [16, 16, 112, 112])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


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
    r = min(r, cx - 16.0, 112.0 - cx, cy - 16.0, 112.0 - cy)
    d = (
        f"M {fmt(cx - r)} {fmt(cy)} "
        f"A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx + r)} {fmt(cy)} "
        f"A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx - r)} {fmt(cy)}"
    )
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.15,
    head: float = 3.5,
    dash: str | None = None,
) -> List[str]:
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    bx, by = x2 - ux * head, y2 - uy * head
    p1 = (clamp(bx + nx * head * 0.55), clamp(by + ny * head * 0.55))
    p2 = (clamp(bx - nx * head * 0.55), clamp(by - ny * head * 0.55))
    return [
        line(x1, y1, x2, y2, stroke=stroke, sw=sw, role="detail", dash=dash),
        path(
            f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
            fill="none",
            stroke=stroke,
            sw=sw,
            role="contour",
        ),
    ]


def curved_arrow(
    x1: float,
    y1: float,
    qx: float,
    qy: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 3.6,
    dash: str | None = None,
) -> List[str]:
    x1, y1 = clamp(x1), clamp(y1)
    qx, qy = clamp(qx), clamp(qy)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - qx, y2 - qy
    L = math.hypot(dx, dy)
    if L < 1e-4:
        dx, dy = x2 - x1, y2 - y1
        L = max(1e-4, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    bx, by = x2 - ux * head, y2 - uy * head
    p1 = (clamp(bx + nx * head * 0.55), clamp(by + ny * head * 0.55))
    p2 = (clamp(bx - nx * head * 0.55), clamp(by - ny * head * 0.55))
    return [
        path(
            f"M {fmt(x1)} {fmt(y1)} Q {fmt(qx)} {fmt(qy)} {fmt(x2)} {fmt(y2)}",
            fill="none",
            stroke=stroke,
            sw=sw,
            role="detail",
            dash=dash,
        ),
        path(
            f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
            fill="none",
            stroke=stroke,
            sw=sw,
            role="contour",
        ),
    ]


def closed_blob(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    n: int = 12,
    wobble: float = 0.08,
    phase: float = 0.0,
    freq: int = 3,
    rot_deg: float = 0.0,
) -> str:
    pts: List[Tuple[float, float]] = []
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase) + (wobble * 0.4) * math.cos((freq + 2) * th - phase)
        lx = rx * mod * math.cos(th)
        ly = ry * mod * math.sin(th)
        pts.append((clamp(cx + lx * cr - ly * sr), clamp(cy + lx * sr + ly * cr)))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % n][0]), 0.5 * (pts[i][1] + pts[(i + 1) % n][1]))
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def dot_cloud_path(
    pts: Sequence[Tuple[float, float]],
    r: float,
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
) -> str:
    rs, r2s = fmt(r), fmt(2.0 * r)
    cmds = []
    for x, y in pts:
        cx = clamp(x, 16.0 + r, 112.0 - r)
        cy = clamp(y, 16.0 + r, 112.0 - r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def pie_wedge_d(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float) -> str:
    r0 = math.radians(a0_deg)
    r1 = math.radians(a1_deg)
    x0, y0 = clamp(cx + r * math.cos(r0)), clamp(cy + r * math.sin(r0))
    x1, y1 = clamp(cx + r * math.cos(r1)), clamp(cy + r * math.sin(r1))
    large = 1 if (a1_deg - a0_deg) > 180.0 else 0
    return f"M {fmt(cx)} {fmt(cy)} L {fmt(x0)} {fmt(y0)} A {fmt(r)} {fmt(r)} 0 {large} 1 {fmt(x1)} {fmt(y1)} Z"


def wavy_line_d(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float = 2.4,
    waves: float = 4.0,
    phase: float = 0.0,
    steps: int = 24,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * waves * u + phase)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    )


def mini_antibody(cx: float, cy: float, sc: float, rot_deg: float, stroke: str, sw: float = 1.25) -> str:
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(x: float, y: float) -> Tuple[float, float]:
        return (clamp(cx + (x * ca - y * sa) * sc), clamp(cy + (x * sa + y * ca) * sc))

    p0, p1, p2, p3 = xf(0, 8), xf(0, 0), xf(-5.5, -6.5), xf(5.5, -6.5)
    l1, l2 = xf(-7.2, -4.3), xf(-3.2, -7.8)
    r1, r2 = xf(7.2, -4.3), xf(3.2, -7.8)
    d = (
        f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(p1[0])} {fmt(p1[1])} "
        f"L {fmt(p2[0])} {fmt(p2[1])} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p3[0])} {fmt(p3[1])} "
        f"M {fmt(l1[0])} {fmt(l1[1])} L {fmt(l2[0])} {fmt(l2[1])} "
        f"M {fmt(r1[0])} {fmt(r1[1])} L {fmt(r2[0])} {fmt(r2[1])}"
    )
    return path(d, fill="none", stroke=stroke, sw=sw, role="contour")


def fiducial_brackets(x0: float, y0: float, x1: float, y1: float, arm: float, stroke: str, sw: float = 1.2) -> str:
    cmds = [
        f"M {fmt(x0)} {fmt(y0 + arm)} L {fmt(x0)} {fmt(y0)} L {fmt(x0 + arm)} {fmt(y0)}",
        f"M {fmt(x1 - arm)} {fmt(y0)} L {fmt(x1)} {fmt(y0)} L {fmt(x1)} {fmt(y0 + arm)}",
        f"M {fmt(x0)} {fmt(y1 - arm)} L {fmt(x0)} {fmt(y1)} L {fmt(x0 + arm)} {fmt(y1)}",
        f"M {fmt(x1 - arm)} {fmt(y1)} L {fmt(x1)} {fmt(y1)} L {fmt(x1)} {fmt(y1 - arm)}",
    ]
    return path(" ".join(cmds), fill="none", stroke=stroke, sw=sw, role="contour")


def third_palette(p: Dict[str, str], sec: Dict[str, str], seed: int) -> Dict[str, str]:
    order = ["slate_blue", "sage_teal", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite"]
    for off in range(len(order)):
        cand = PALETTES[order[(seed + off) % len(order)]]
        if cand is not p and cand is not sec:
            return cand
    return PALETTES["lab_graphite"]


# ===========================================================================
# 40 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 1. Hexagonal Spatial Capture Spot Array -------------------------------
def arch_spatial_hex_array(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "standard")
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Outer slide capture frame + fiducial corner rings
    pad = 18.0 + (seed % 3) * 1.1
    els.append(rect(pad, pad, 128 - 2 * pad, 128 - 2 * pad, rx=3.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.25, role="contour"))
    els.append(fiducial_brackets(pad + 3.5, pad + 3.5, 128 - pad - 3.5, 128 - pad - 3.5, 7.0 + (seed % 3), gp["shade"], 1.05))

    # Fiducial corner markers (circle, diamond, or square varying by seed/mode)
    f_pts = [(pad + 5.5, pad + 5.5), (128 - pad - 5.5, pad + 5.5), (pad + 5.5, 128 - pad - 5.5), (128 - pad - 5.5, 128 - pad - 5.5)]
    if mode == "fiducial_ring":
        for fx, fy in f_pts:
            els.append(circle(fx, fy, 2.5, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    else:
        els.append(dot_cloud_path(f_pts, 2.2, gp["shade"], gp["stroke"]))

    # Optional tissue silhouette behind spots
    if mode in ("tissue_overlay", "hotspot", "margin"):
        els.append(path(closed_blob(64 + (seed % 5 - 2) * 1.4, 64 + ((seed // 3) % 5 - 2) * 1.4, 30.0, 26.0, n=10, wobble=0.14, phase=seed * 0.7, freq=3), fill=p["tint"], stroke=p["shade"], sw=1.15, role="contour"))

    # Hexagonal capture spot lattice (batched by expression tier to stay crisp & lean)
    rows = 5 if (seed % 2 == 0) else 6
    cols = 5 if (seed % 3 == 0) else 6
    dx = 11.4 if cols == 6 else 13.0
    dy = dx * 0.866
    y0 = 64.0 - 0.5 * (rows - 1) * dy
    hi_pts: List[Tuple[float, float]] = []
    mid_pts: List[Tuple[float, float]] = []
    low_pts: List[Tuple[float, float]] = []
    hx = 64.0 + math.cos(seed * 0.9) * 14.0
    hy = 64.0 + math.sin(seed * 1.1) * 13.0
    for r_i in range(rows):
        n_c = cols - (r_i % 2)
        x0 = 64.0 - 0.5 * (n_c - 1) * dx
        for c_i in range(n_c):
            sx = x0 + c_i * dx
            sy = y0 + r_i * dy
            dist = math.hypot(sx - hx, sy - hy)
            if mode == "margin":
                tier = 2 if (sx + 0.35 * sy < 82 + (seed % 5) * 2.5) else (1 if sx + 0.35 * sy < 94 + (seed % 5) * 2.5 else 0)
            elif mode == "ring":
                tier = 2 if abs(dist - 18.0) < 6.5 else (1 if dist < 28.0 else 0)
            else:
                tier = 2 if dist < 15.5 + (seed % 4) * 1.2 else (1 if dist < 27.0 else 0)
            if tier == 2:
                hi_pts.append((sx, sy))
            elif tier == 1:
                mid_pts.append((sx, sy))
            else:
                low_pts.append((sx, sy))

    spot_r = 3.2 if cols == 6 else 3.7
    if low_pts:
        els.append(dot_cloud_path(low_pts, spot_r * 0.88, gp["base"], gp["stroke"]))
    if mid_pts:
        els.append(dot_cloud_path(mid_pts, spot_r, p["base"], p["stroke"]))
    if hi_pts:
        els.append(dot_cloud_path(hi_pts, spot_r * 1.08, sec["base"], sec["stroke"]))

    # Highlighted readout callout ring on peak spot
    if hi_pts:
        px, py = hi_pts[seed % len(hi_pts)]
        els.append(circle(px, py, spot_r + 2.4, fill="none", stroke=sec["stroke"], sw=1.15, role="contour"))
    els.append(line(pad + 6, 128 - pad + 2.8 if 128 - pad + 2.8 < 111 else 128 - pad - 1.5, pad + 20 + (seed % 9) * 1.8, 128 - pad + 2.8 if 128 - pad + 2.8 < 111 else 128 - pad - 1.5, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# --- 2. High-Density Square Spatial Capture Grid ---------------------------
def arch_spatial_square_grid(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "binned")
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, seed)

    # Slide border
    els.append(rect(18, 18, 92, 92, rx=2.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))

    # Multi-resolution square capture tiles (5x5 or 6x6 grouped into clean rects)
    n = 5 if (seed % 2 == 0) else 6
    cell = 72.0 / n
    ox = 28.0
    oy = 28.0
    # Draw grid mesh as single clean path
    mesh_cmds: List[str] = []
    for i in range(n + 1):
        gx = ox + i * cell
        gy = oy + i * cell
        mesh_cmds.append(f"M {fmt(gx)} {fmt(oy)} L {fmt(gx)} {fmt(oy + 72)}")
        mesh_cmds.append(f"M {fmt(ox)} {fmt(gy)} L {fmt(ox + 72)} {fmt(gy)}")

    # Active expression squares (8..16 explicit tiles)
    cx_f = ox + 36.0 + math.cos(seed * 0.85) * 14.0
    cy_f = oy + 36.0 + math.sin(seed * 1.05) * 14.0
    active_count = 0
    for r_i in range(n):
        for c_i in range(n):
            tx = ox + c_i * cell
            ty = oy + r_i * cell
            mx, my = tx + 0.5 * cell, ty + 0.5 * cell
            d = math.hypot(mx - cx_f, my - cy_f)
            if mode == "gradient":
                hit = (c_i + r_i + seed) % 3 == 0 and active_count < 16
                is_hi = (c_i > n // 2)
            elif mode == "subcellular_bin":
                hit = d < 24.0 + (seed % 4) * 2.0 and active_count < 16
                is_hi = d < 14.0
            else:
                hit = d < 26.5 and active_count < 16
                is_hi = d < 15.5
            if hit:
                col = sec if is_hi else (ter if (r_i + c_i + seed) % 5 == 0 else p)
                els.append(rect(tx + 0.8, ty + 0.8, cell - 1.6, cell - 1.6, rx=0.8, fill=col["base"], stroke="none"))
                active_count += 1

    els.append(path(" ".join(mesh_cmds), fill="none", stroke=gp["stroke"], sw=0.95, role="detail"))

    # Zoomed bin-level inset bracket or crosshair fiducial
    bx = ox + ((seed % (n - 1)) * cell)
    by = oy + (((seed // 2) % (n - 1)) * cell)
    els.append(rect(bx, by, cell * 2, cell * 2, rx=1.2, fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    # Registration crosshairs at corners
    for fx, fy in ((22.5, 22.5), (105.5, 22.5), (22.5, 105.5), (105.5, 105.5)):
        els.append(path(f"M {fmt(fx - 2.3)} {fmt(fy)} L {fmt(fx + 2.3)} {fmt(fy)} M {fmt(fx)} {fmt(fy - 2.3)} L {fmt(fx)} {fmt(fy + 2.3)}", fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
    return els


# --- 3. Circular Spatial Capture Bead Monolayer Puck -----------------------
def arch_spatial_bead_puck(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "monolayer")
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, seed)

    # Outer circular glass puck
    r_puck = 43.0 - (seed % 3) * 1.2
    els.append(circle(64, 64, r_puck, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(dashed_circle(64, 64, r_puck - 4.5, stroke=gp["shade"], sw=0.95, dash="3 2.5"))

    # Concentric packed capture beads
    ring_a: List[Tuple[float, float]] = []
    ring_b: List[Tuple[float, float]] = []
    ring_c: List[Tuple[float, float]] = []
    phase = seed * 0.41
    for ring_idx, (rad, count) in enumerate(((0.0, 1), (9.5, 6), (19.0, 12), (28.5, 18))):
        for k in range(count):
            ang = phase + (2.0 * math.pi * k / count)
            bx = 64.0 + rad * math.cos(ang)
            by = 64.0 + rad * math.sin(ang)
            val = math.sin(ang * 2.0 + seed * 0.7) + (0.5 if ring_idx <= 1 else -0.3)
            if mode == "sector":
                if -0.8 < math.atan2(by - 64, bx - 64) < 1.1:
                    ring_b.append((bx, by))
                elif math.atan2(by - 64, bx - 64) >= 1.1:
                    ring_c.append((bx, by))
                else:
                    ring_a.append((bx, by))
            elif val > 0.55:
                ring_b.append((bx, by))
            elif val < -0.35:
                ring_c.append((bx, by))
            else:
                ring_a.append((bx, by))

    br = 3.25 if (seed % 2 == 0) else 2.95
    if ring_a:
        els.append(dot_cloud_path(ring_a, br, p["base"], p["stroke"]))
    if ring_b:
        els.append(dot_cloud_path(ring_b, br * 1.05, sec["base"], sec["stroke"]))
    if ring_c:
        els.append(dot_cloud_path(ring_c, br * 0.92, ter["tint"], ter["stroke"]))

    # Optical barcode decoding scan beam or diffusion halo
    ang_scan = math.radians(25 + seed * 13)
    sx1, sy1 = 64 + (r_puck - 3) * math.cos(ang_scan), 64 + (r_puck - 3) * math.sin(ang_scan)
    sx2, sy2 = 64 - (r_puck - 3) * math.cos(ang_scan), 64 - (r_puck - 3) * math.sin(ang_scan)
    if mode == "optical_decode":
        els.append(line(sx1, sy1, sx2, sy2, stroke=sec["stroke"], sw=1.2, role="detail", dash="3 2"))
        els.append(circle(64 + 14 * math.cos(ang_scan), 64 + 14 * math.sin(ang_scan), 6.2, fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
    else:
        els.append(circle(64 + 10 * math.cos(phase), 64 + 10 * math.sin(phase), 9.5 + (seed % 4), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    # Bottom bead oligo primer callout ticks
    for j in range(4):
        tx = 46.0 + j * 12.0
        els.append(line(tx, 108.5, tx, 111.5, stroke=sec["stroke"] if j % 2 else p["stroke"], sw=1.2, role="detail"))
    return els


# --- 4. Multi-Capture-Area Fiducial Glass Slide ----------------------------
def arch_spatial_fiducial_slide(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_areas = sp.get("areas", 4)  # 2 or 4
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, seed)

    # Standard microscope glass slide silhouette with frosted label end (varied proportions & barcode count)
    slide_w = 78.0 + (seed % 3) * 3.0
    sx0 = 64.0 - slide_w * 0.5
    els.append(rect(sx0, 17, slide_w, 94, rx=4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
    # Frosted label band at top (or left-split)
    label_h = 13.5 + (seed % 3) * 1.5
    els.append(rect(sx0 + 3, 20, slide_w - 6, label_h, rx=2.0, fill=gp["base"], stroke=gp["stroke"], sw=1.05, role="detail"))
    n_bars = 4 + (seed % 4)
    for k in range(n_bars):
        bx = sx0 + 9.0 + k * (24.0 / max(1, n_bars - 1)) + ((seed // 4) % 3) * 2.5
        els.append(line(bx, 22.8, bx, 20.0 + label_h - 2.8, stroke=gp["stroke"], sw=1.3 if k % 2 == 0 else 0.95, role="detail"))
    # Right status indicator dot on frosted header
    els.append(circle(sx0 + slide_w - 10.0 - (seed % 3) * 2.0, 20.0 + label_h * 0.5, 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))

    # Capture areas (2 horizontal, 2 vertical, or 4 quadrants)
    top_y = 24.0 + label_h
    avail_h = 107.0 - top_y
    if n_areas == 2:
        if seed % 2 == 0:
            bh = (avail_h - 6.0) * 0.5
            boxes = [(sx0 + 8, top_y, slide_w - 16, bh), (sx0 + 8, top_y + bh + 6.0, slide_w - 16, bh)]
        else:
            bw = (slide_w - 20.0) * 0.5
            boxes = [(sx0 + 7, top_y + 2, bw, avail_h - 4), (sx0 + 13 + bw, top_y + 2, bw, avail_h - 4)]
    else:
        bw = (slide_w - 20.0) * 0.5
        bh = (avail_h - 6.0) * 0.5
        boxes = [
            (sx0 + 7, top_y, bw, bh),
            (sx0 + 13 + bw, top_y, bw, bh),
            (sx0 + 7, top_y + bh + 6.0, bw, bh),
            (sx0 + 13 + bw, top_y + bh + 6.0, bw, bh),
        ]

    for idx, (bx, by, bw, bh) in enumerate(boxes):
        col = p if ((idx + seed) % 2 == 0) else sec
        els.append(rect(bx, by, bw, bh, rx=2.0, fill=col["tint"], stroke=col["stroke"], sw=1.2, role="contour"))
        els.append(
            path(
                closed_blob(
                    bx + bw * 0.5 + (((seed * 3 + idx) % 5) - 2) * 1.8,
                    by + bh * 0.5 + (((seed + idx * 2) % 3) - 1) * 1.6,
                    bw * (0.28 + ((seed + idx) % 3) * 0.04),
                    bh * (0.28 + ((seed * 2 + idx) % 3) * 0.04),
                    n=8 + (idx % 2) * 2,
                    wobble=0.14,
                    phase=seed * 0.85 + idx * 1.4,
                    freq=3 + (seed % 2),
                ),
                fill=col["base"],
                stroke=col["stroke"],
                sw=1.0,
                role="detail",
            )
        )
        els.append(circle(bx + 3.2, by + 3.2, 1.3, fill=ter["stroke"], stroke="none"))
        els.append(circle(bx + bw - 3.2, by + bh - 3.2, 1.3, fill=ter["stroke"], stroke="none"))
    return els


# --- 5. Multi-Round Combinatorial ISH (MERFISH / seqFISH) ------------------
def arch_merfish_barcode_cycles(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_rounds = sp.get("rounds", 4)  # 3, 4, or 5
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Stacked isometric imaging planes representing hybridization rounds
    y_top = 21.0 + (seed % 3) * 1.5
    y_step = (65.0 / max(n_rounds, 3))
    w_plane = 62.0 + (seed % 4) * 3.0
    skew = 8.0 + ((seed * 3) % 5) * 1.8
    n_cols = 4 if (seed % 3 != 2) else 5
    spot_xs = [64.0 - (w_plane * 0.34) + j * (w_plane * 0.68 / max(1, n_cols - 1)) for j in range(n_cols)]

    for r_i in range(n_rounds):
        yc = y_top + r_i * y_step
        pts = [
            (clamp(64 - w_plane * 0.5 + skew), clamp(yc)),
            (clamp(64 + w_plane * 0.5 + skew), clamp(yc)),
            (clamp(64 + w_plane * 0.5 - skew), clamp(yc + 12.0)),
            (clamp(64 - w_plane * 0.5 - skew), clamp(yc + 12.0)),
        ]
        els.append(polygon(pts, fill=gp["tint"] if r_i % 2 == 0 else p["tint"], stroke=gp["stroke"], sw=1.15, role="contour"))
        for j, sx in enumerate(spot_xs):
            bit = ((seed * 13 + r_i * 7 + j * 5 + r_i * j * 3) % 5) < 3
            cy_s = yc + 6.0
            sx_s = sx + (((r_i + seed) % 3) - 1) * 1.1
            if bit:
                c_pal = sec if ((r_i + j + seed) % 2 == 0) else (ter if j == 2 else p)
                els.append(circle(sx_s, cy_s, 2.7, fill=c_pal["base"], stroke=c_pal["stroke"], sw=0.95, role="detail"))
            else:
                els.append(circle(sx_s, cy_s, 1.7, fill="none", stroke=gp["shade"], sw=0.9, role="detail"))

    # Vertical optical registration ray connecting the decoded transcript across rounds
    col_pick = (seed * 2 + 1) % len(spot_xs)
    rx = spot_xs[col_pick]
    els.append(line(rx, y_top + 6.0, rx, y_top + (n_rounds - 1) * y_step + 6.0, stroke=sec["stroke"], sw=1.15, role="detail", dash="2.5 2"))

    # Decoded binary barcode readout strip at bottom (5, 6, or 7 bits)
    by = 97.0
    n_bits = 5 + (seed % 3)
    bw_tot = 68.0 + (seed % 3) * 4.0
    bx0 = 64.0 - bw_tot * 0.5
    els.append(rect(bx0, by, bw_tot, 11.5, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    step_b = (bw_tot - 8.0) / n_bits
    for k in range(n_bits):
        bit_on = ((seed * 7 + k * 5 + 1) % 4) != 0
        bx = bx0 + 4.5 + k * step_b
        els.append(
            rect(
                bx,
                by + 2.6,
                step_b - 2.2,
                6.3,
                rx=1.2,
                fill=(sec["base"] if (k % 2 == 0) else ter["base"]) if bit_on else gp["tint"],
                stroke=p["stroke"],
                sw=0.9,
                role="detail",
            )
        )
    return els


# --- 6. Padlock Probe & Rolling Circle Amplification (RCA) -----------------
def arch_padlock_rca_amplicon(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "rolony")  # padlock_ligation, rca_polymerase, rolony
    ter = third_palette(p, sec, seed)

    # Target mRNA/cDNA strand (centered higher for padlock_ligation so vertical bbox is balanced!)
    y_rna = (82.0 if mode == "padlock_ligation" else 92.0) + ((seed % 5) - 2) * 1.8
    els.append(path(wavy_line_d(19, y_rna, 109, y_rna, amp=2.0 + (seed % 3) * 0.4, waves=4.0 + (seed % 3) * 0.5, phase=seed * 0.65), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Hybridized padlock circle docked on target transcript
    r_pad = 15.0 + (seed % 4) * 1.4
    cx_pad = 40.0 + ((seed % 5) - 2) * 2.5
    cy_pad = y_rna - r_pad - 3.5
    els.append(circle(cx_pad, cy_pad, r_pad, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    for dx in (-8, -4, 0, 4, 8):
        els.append(line(cx_pad + dx, y_rna - 4.0, cx_pad + dx, y_rna - 0.5, stroke=sec["stroke"], sw=1.05, role="detail"))
    els.append(path(f"M {fmt(cx_pad - r_pad + 3)} {fmt(cy_pad - 3)} A {fmt(r_pad - 3)} {fmt(r_pad - 3)} 0 0 1 {fmt(cx_pad + r_pad - 3)} {fmt(cy_pad - 3)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))

    # Rolling circle amplification concatemer spiral / rolony nanoball on right
    cx_r = 84.0 + ((seed // 3) % 3 - 1) * 3.0
    cy_r = 46.0 + ((seed % 5) - 2) * 2.8
    if mode == "padlock_ligation":
        # Ligase enzyme complex sealing the padlock nick + circularized product + decoding probe above
        els.append(ellipse(cx_pad, y_rna - 3.0, 10.5 + (seed % 3), 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(curved_arrow(cx_pad + r_pad + 2, cy_pad - 4, 70, 26 + (seed % 4) * 2.5, 86, cy_pad - 6, p["stroke"], sw=1.2))
        r_prod = 12.0 + (seed % 4) * 1.4
        els.append(circle(91, cy_pad - 2, r_prod, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(dashed_circle(91, cy_pad - 2, r_prod * 0.56, fill="none", stroke=sec["stroke"], sw=1.1, dash="2.5 2"))
        # Readout probe hybridization dots around circularized template
        n_pr = 3 + (seed % 3)
        pr_pts = [(91 + (r_prod + 3.2) * math.cos(k * 2.0 * math.pi / n_pr + seed * 0.7), cy_pad - 2 + (r_prod + 3.2) * math.sin(k * 2.0 * math.pi / n_pr + seed * 0.7)) for k in range(n_pr)]
        els.append(dot_cloud_path(pr_pts, 2.2, sec["base"], sec["stroke"]))
    else:
        sp_pts: List[Tuple[float, float]] = []
        turns = 2.3 + (seed % 5) * 0.35
        r_max = 17.5 + (seed % 4) * 1.8
        for i in range(42):
            u = i / 41.0
            th = u * turns * 2.0 * math.pi + seed * 0.75
            rr = 3.0 + u * r_max
            sp_pts.append((clamp(cx_r + rr * math.cos(th)), clamp(cy_r + rr * math.sin(th))))
        els.append(circle(cx_r, cy_r, r_max + 2.5, fill=sec["tint"], stroke=sec["shade"], sw=1.0, role="detail"))
        els.append(polyline(sp_pts, stroke=sec["stroke"], sw=1.25, role="contour"))
        step_f = 5 + (seed % 3)
        fluor_pts = [sp_pts[k] for k in range(6 + (seed % 4), 40, step_f)]
        els.append(dot_cloud_path(fluor_pts, 2.4, ter["base"], ter["stroke"]))
        els.extend(curved_arrow(cx_pad + r_pad - 2, cy_pad - 8, 66, 26 + (seed % 3) * 3.0, cx_r - r_max * 0.65, cy_r - r_max * 0.5, p["stroke"], sw=1.15))

    # Phi29 polymerase wedge
    els.append(polygon([(cx_pad + r_pad - 3, cy_pad + 1), (cx_pad + r_pad + 7, cy_pad + 6), (cx_pad + r_pad, cy_pad + 13)], fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    return els


# --- 7. smFISH / HCR-FISH / Branched-DNA Probe Tiling ----------------------
def arch_smfish_probe_tiling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "tiled")  # tiled, hcr_hairpin, bDNA_tree
    ter = third_palette(p, sec, seed)

    # Target mRNA transcript with 5' cap & 3' poly-A tail (well-centered vertically across all modes)
    y_m = 88.0 + ((seed % 3) - 1) * 2.5
    els.append(path(wavy_line_d(20, y_m, 108, y_m, amp=1.9, waves=4.5 + (seed % 3) * 0.5, phase=seed * 0.55), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(21, y_m, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))

    n_probes = 4 + (seed % 4)  # 4, 5, 6, or 7 probes
    x_start = 28.0
    x_step = 72.0 / max(1, n_probes - 1)
    fluor_pts: List[Tuple[float, float]] = []

    if mode == "hcr_hairpin":
        n_init = 3 if (seed % 2 == 0) else 4
        n_stacks = 3 if ((seed // 2) % 2 == 0) else 4
        for i in range(n_init):
            px = 30.0 + i * (68.0 / max(1, n_init - 1))
            els.append(line(px - 4.5, y_m - 4, px + 4.5, y_m - 4, stroke=sec["stroke"], sw=1.3, role="contour"))
            step_h = 13.5 if n_stacks == 3 else 11.2
            for h_i in range(n_stacks):
                hy = y_m - 12.0 - h_i * step_h - ((seed * 2 + i) % 5) * 2.0
                els.append(path(f"M {fmt(px - 5.2)} {fmt(hy + 5.5)} Q {fmt(px)} {fmt(hy - 4.5)} {fmt(px + 5.2)} {fmt(hy + 5.5)}", fill="none", stroke=p["shade"] if h_i % 2 == 0 else sec["stroke"], sw=1.2, role="contour"))
                fluor_pts.append((px + (5.5 if (h_i + i) % 2 == 0 else -5.5), hy + 1.5))
        els.append(dot_cloud_path(fluor_pts, 2.3, ter["base"], ter["stroke"]))
    elif mode == "bDNA_tree":
        tree_xs = (42.0, 86.0) if (seed % 2 == 0) else (33.0, 64.0, 95.0)
        bw_arm = (11.0 if len(tree_xs) == 2 else 8.0) + (seed % 3) * 1.2
        n_tiers = 3 if (seed % 3 != 2) else 4
        for ti, px in enumerate(tree_xs):
            els.append(path(f"M {fmt(px - 7.5)} {fmt(y_m - 4)} L {fmt(px - 2)} {fmt(y_m - 4)} L {fmt(px - 2)} {fmt(y_m - 18)} L {fmt(px + 2)} {fmt(y_m - 18)} L {fmt(px + 2)} {fmt(y_m - 4)} L {fmt(px + 7.5)} {fmt(y_m - 4)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            top_y = 22.0 + ((seed * 2 + ti) % 5) * 3.8
            els.append(line(px, y_m - 18, px, top_y, stroke=sec["stroke"], sw=1.4, role="contour"))
            tier_step = (y_m - 22.0 - top_y) / max(1, n_tiers)
            for k in range(n_tiers):
                by = top_y + 4.0 + k * tier_step
                els.append(line(px - bw_arm, by, px + bw_arm, by, stroke=sec["shade"], sw=1.1, role="detail"))
                fluor_pts.extend([(px - bw_arm - 1.5, by), (px + bw_arm + 1.5, by)])
        els.append(dot_cloud_path(fluor_pts, 2.3, ter["base"], ter["stroke"]))
    else:
        for i in range(n_probes):
            px = x_start + i * x_step
            h_stem = 17.0 + ((i * 2 + seed) % 4) * 5.2
            els.append(line(px - 4.0, y_m - 4.2, px + 4.0, y_m - 4.2, stroke=p["shade"], sw=1.3, role="contour"))
            els.append(line(px, y_m - 4.2, px, y_m - 4.2 - h_stem, stroke=sec["stroke"], sw=1.15, role="detail"))
            fluor_pts.append((px, y_m - 4.2 - h_stem - 2.2))
        els.append(dot_cloud_path(fluor_pts, 3.2, sec["base"], sec["stroke"]))
        # Diffraction-limited fluorescence point-spread halo centered above probe array
        hx = 64.0 + ((seed % 5) - 2) * 5.5
        hy = 34.0 + (seed % 3) * 2.5
        hr = 10.5 + (seed % 3) * 2.0
        els.append(dashed_circle(hx, hy, hr, fill=ter["tint"], stroke=ter["stroke"], sw=1.05))
        els.append(circle(hx, hy, 4.4, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 8. Tissue Sections with Spatial Niches & Boundaries -------------------
def arch_tissue_spatial_niches(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    layout = sp.get("layout", "layered")  # layered, invasive_front, concentric_follicle, crypt_villus
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Outer histological tissue section boundary
    els.append(
        path(
            closed_blob(64, 64, 44.0, 40.0, n=14, wobble=0.09, phase=seed * 0.55, freq=3),
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.45,
            role="contour",
        )
    )

    if layout == "concentric_follicle":
        # Central niche core + mantle ring + peripheral stroma
        cx_n = 64 + (seed % 5 - 2) * 2.0
        cy_n = 64 + ((seed // 2) % 5 - 2) * 2.0
        els.append(path(closed_blob(cx_n, cy_n, 26.0, 23.0, n=12, wobble=0.08, phase=seed * 0.8, freq=4), fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(path(closed_blob(cx_n, cy_n, 13.5, 12.0, n=10, wobble=0.10, phase=seed * 1.1, freq=3), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx_n, cy_n, 5.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(dashed_circle(cx_n, cy_n, 32.0, stroke=p["shade"], sw=0.95, dash="3 2.5"))
        pts_a = [(cx_n + 19 * math.cos(k * 0.9 + seed), cy_n + 17 * math.sin(k * 0.9 + seed)) for k in range(7)]
        els.append(dot_cloud_path(pts_a, 2.3, sec["base"], sec["stroke"]))
        # Peripheral stromal vessels
        els.append(circle(34, 40, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(94, 86, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif layout == "invasive_front":
        # Diagonal interface separating tumor parenchyma from stromal niche
        shift = (seed % 5 - 2) * 3.0
        d_front = f"M {fmt(28)} {fmt(86 + shift * 0.4)} Q {fmt(54 + shift)} {fmt(62)} {fmt(66)} {fmt(60 - shift * 0.5)} Q {fmt(82)} {fmt(58)} {fmt(98)} {fmt(36 - shift * 0.4)}"
        els.append(path(d_front, fill="none", stroke=sec["stroke"], sw=1.55, role="contour", dash="4 2"))
        # Stromal margin zone contour parallel to invasive border
        d_margin = f"M {fmt(33)} {fmt(92 + shift * 0.4)} Q {fmt(59 + shift)} {fmt(69)} {fmt(71)} {fmt(67 - shift * 0.5)} Q {fmt(86)} {fmt(64)} {fmt(101)} {fmt(44 - shift * 0.4)}"
        els.append(path(d_margin, fill="none", stroke=ter["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        # Left parenchyma cluster cells & right stromal/immune cells
        pts_l = [(42 + (k % 3) * 10, 42 + (k // 3) * 11 + (seed % 3)) for k in range(6)]
        pts_r = [(72 + (k % 3) * 10, 66 + (k // 3) * 10 - (seed % 3)) for k in range(6)]
        els.append(dot_cloud_path(pts_l, 3.2, p["base"], p["stroke"]))
        els.append(dot_cloud_path(pts_r, 3.0, sec["base"], sec["stroke"]))
        els.append(circle(64 + shift * 0.5, 61 - shift * 0.3, 4.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.05, role="detail"))
        els.extend(arrow_seg(74, 72, 58, 56, ter["stroke"], sw=1.2, head=3.6))
    elif layout == "crypt_villus":
        # Undulating epithelial basement membrane dividing luminal/basal niches
        d_bm = wavy_line_d(26, 62 + (seed % 4), 102, 62 - (seed % 4), amp=11.0, waves=2.5, phase=seed * 0.7)
        els.append(path(d_bm, fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
        d_apical = wavy_line_d(28, 50 + (seed % 4), 100, 50 - (seed % 4), amp=7.0, waves=2.5, phase=seed * 0.7)
        els.append(path(d_apical, fill="none", stroke=p["shade"], sw=1.05, role="detail", dash="3 2"))
        pts_top = [(34 + k * 12, 42 + 5 * math.sin(k + seed)) for k in range(6)]
        pts_bot = [(36 + k * 12, 82 + 4 * math.cos(k + seed)) for k in range(5)]
        els.append(dot_cloud_path(pts_top, 3.1, p["base"], p["stroke"]))
        els.append(dot_cloud_path(pts_bot, 3.1, ter["base"], ter["stroke"]))
        for k in range(3):
            els.append(circle(40 + k * 24, 90, 2.8, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
    else:
        # Cortical / laminar anatomical zones (3 curved strata)
        for idx, y_off in enumerate((-15.0, 2.0, 18.0)):
            yy = 64.0 + y_off + (seed % 3 - 1) * 1.5
            els.append(path(f"M 27 {fmt(yy)} Q 64 {fmt(yy - 7 + idx * 3)} 101 {fmt(yy + 2)}", fill="none", stroke=sec["stroke"] if idx == 1 else p["shade"], sw=1.25, role="contour"))
        pts_1 = [(38 + k * 13, 38 + (k % 2) * 4) for k in range(5)]
        pts_2 = [(35 + k * 14, 59 + ((k + seed) % 2) * 4) for k in range(5)]
        pts_3 = [(40 + k * 12, 82 + (k % 2) * 3) for k in range(5)]
        els.append(dot_cloud_path(pts_1, 2.6, p["base"], p["stroke"]))
        els.append(dot_cloud_path(pts_2, 2.8, sec["base"], sec["stroke"]))
        els.append(dot_cloud_path(pts_3, 2.5, ter["base"], ter["stroke"]))

    # Scale bar / niche legend ticks
    els.append(line(24, 108, 38 + (seed % 5) * 2, 108, stroke=gp["stroke"], sw=1.3, role="detail"))
    return els


# --- 9. Spatial Deconvolution Pie-Spots ------------------------------------
def arch_spatial_deconvolution_pies(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Subtle tissue slide frame
    els.append(rect(18, 18, 92, 92, rx=4.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.25, role="contour"))

    # 3x3 (9) or 7-hex pie-chart spatial capture spots showing fractional cell-type deconvolution
    use_hex = (seed % 2 == 1)
    if use_hex:
        centers = [(64.0, 64.0)] + [
            (64.0 + 27.5 * math.cos(math.radians(k * 60 + 15 + (seed % 3) * 8)), 64.0 + 27.5 * math.sin(math.radians(k * 60 + 15 + (seed % 3) * 8)))
            for k in range(6)
        ]
        r_pie = 10.2
    else:
        centers = [(37 + c * 27, 37 + r * 27) for r in range(3) for c in range(3)]
        r_pie = 9.2

    for idx, (cx, cy) in enumerate(centers):
        # Compute 3 cell-type proportions smoothly varying across spatial coordinates
        f1 = 0.20 + 0.50 * (0.5 + 0.5 * math.sin(0.06 * cx + seed * 0.55 + idx * 0.4))
        f2 = (1.0 - f1) * (0.30 + 0.45 * (0.5 + 0.5 * math.cos(0.06 * cy - seed * 0.45)))
        a1 = f1 * 360.0
        a2 = a1 + f2 * 360.0
        rot0 = -90.0 + (seed * 17 + idx * 23) % 90
        els.append(path(pie_wedge_d(cx, cy, r_pie, rot0, rot0 + a1), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path(pie_wedge_d(cx, cy, r_pie, rot0 + a1, rot0 + a2), fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(path(pie_wedge_d(cx, cy, r_pie, rot0 + a2, rot0 + 359.5), fill=ter["tint"], stroke=ter["stroke"], sw=0.95, role="detail"))
        els.append(circle(cx, cy, r_pie, fill="none", stroke=gp["stroke"], sw=1.1, role="contour"))
    return els


# --- 10. Spatially Variable Gene (SVG) Concentric & Zonal Rings ------------
def arch_svg_expression_rings(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    pattern = sp.get("pattern", "radial")  # radial, bimodal, gradient_band, periodic
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    els.append(rect(18, 18, 92, 92, rx=4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))

    if pattern == "bimodal":
        c1 = (46 + (seed % 4) * 1.5, 50 + ((seed // 2) % 4) * 1.5)
        c2 = (82 - (seed % 4) * 1.5, 78 - ((seed // 2) % 4) * 1.5)
        for cx, cy, col in ((c1[0], c1[1], p), (c2[0], c2[1], sec)):
            els.append(circle(cx, cy, 21.0, fill=col["tint"], stroke=col["shade"], sw=1.05, role="detail",))
            els.append(circle(cx, cy, 13.5, fill=col["base"], stroke=col["stroke"], sw=1.2, role="contour"))
            els.append(circle(cx, cy, 6.0, fill=col["shade"], stroke=col["stroke"], sw=1.0, role="detail"))
        # Saddle contour bridge
        els.append(line(c1[0], c1[1], c2[0], c2[1], stroke=ter["stroke"], sw=1.1, role="detail", dash="3 2"))
    elif pattern == "gradient_band":
        # Smooth anisotropic linear/curved spatial gradient contours
        ang = math.radians(-30 + (seed % 7) * 15)
        for k in range(5):
            off = -24.0 + k * 12.0
            col = sec if k >= 3 else p
            x1 = clamp(64 - 36 * math.cos(ang) - off * math.sin(ang), 22, 106)
            y1 = clamp(64 - 36 * math.sin(ang) + off * math.cos(ang), 22, 106)
            x2 = clamp(64 + 36 * math.cos(ang) - off * math.sin(ang), 22, 106)
            y2 = clamp(64 + 36 * math.sin(ang) + off * math.cos(ang), 22, 106)
            els.append(line(x1, y1, x2, y2, stroke=col["stroke"], sw=1.35 if k in (1, 3) else 1.0, role="contour" if k in (1, 3) else "detail"))
        # Gradient vector arrow perpendicular to contours
        els.extend(arrow_seg(44, 84, 84, 44, ter["stroke"], sw=1.4, head=4.2))
    elif pattern == "periodic":
        # Turing-like periodic spatial stripe/spot expression domains
        for r_i in range(3):
            for c_i in range(3):
                cx = 36 + c_i * 28 + ((r_i % 2) * 4 - 2)
                cy = 36 + r_i * 28
                col = sec if (r_i + c_i + seed) % 2 == 0 else p
                els.append(circle(cx, cy, 8.5 + ((seed + r_i) % 3) * 0.8, fill=col["tint"], stroke=col["stroke"], sw=1.15, role="contour"))
                els.append(circle(cx, cy, 3.8, fill=col["base"], stroke="none"))
    else:
        # Concentric isotropic Moran's I / SVG radial expression rings
        cx = 64.0 + (seed % 5 - 2) * 2.5
        cy = 64.0 + ((seed // 3) % 5 - 2) * 2.5
        radii = [36.0, 27.5, 19.0, 10.5]
        fills = [p["tint"], p["base"], sec["tint"], sec["base"]]
        strokes = [p["shade"], p["stroke"], sec["shade"], sec["stroke"]]
        for r_v, fl, st in zip(radii, fills, strokes):
            els.append(path(closed_blob(cx, cy, r_v, r_v * 0.94, n=12, wobble=0.06, phase=seed * 0.7, freq=3), fill=fl, stroke=st, sw=1.2, role="contour"))
        els.append(circle(cx, cy, 4.0, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        # Radial expression-decay gradient vector
        els.extend(arrow_seg(cx + 5.0, cy - 5.0, cx + 29.0, cy - 26.0, ter["stroke"], sw=1.2, head=3.4))

    # Sampled spot overlay dots
    pts = [(28 + (k * 17 + seed * 5) % 72, 28 + (k * 23 + seed * 7) % 72) for k in range(10)]
    els.append(dot_cloud_path(pts, 1.8, gp["stroke"], "none"))
    return els


# --- 11. Voronoï Tissue Graphs & Spatial Tessellation ----------------------
def arch_voronoi_tissue_graph(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "voronoi_delaunay")  # voronoi_only, voronoi_delaunay, niche_boundary
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Build a clean hexagonal/perturbed polygonal tissue tessellation (7 polygons)
    ang0 = (seed % 6) * 7.0
    centers: List[Tuple[float, float]] = [(64.0 + (seed % 3 - 1) * 1.8, 64.0 + ((seed // 3) % 3 - 1) * 1.8)]
    r_ring = 28.5
    for k in range(6):
        th = math.radians(k * 60.0 + ang0)
        jitter = 1.0 + 0.08 * math.sin(seed * 1.3 + k * 2.1)
        centers.append((clamp(64.0 + r_ring * jitter * math.cos(th), 26, 102), clamp(64.0 + r_ring * jitter * math.sin(th), 26, 102)))

    # Draw cell polygons around each centroid
    for idx, (cx, cy) in enumerate(centers):
        rad = 15.8 if idx == 0 else 14.5
        n_sides = 6 if idx == 0 else (5 + (idx + seed) % 2)
        pts = regular_polygon_pts(cx, cy, rad, n_sides, rot_deg=30 + ang0 + idx * 11)
        col = sec if idx == 0 else (ter if (idx + seed) % 3 == 0 else p)
        els.append(polygon(pts, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))

    # Delaunay / kNN spatial adjacency graph edges
    if mode != "voronoi_only":
        edge_cmds: List[str] = []
        c0 = centers[0]
        for k in range(1, 7):
            c1 = centers[k]
            c2 = centers[1 + (k % 6)]
            edge_cmds.append(f"M {fmt(c0[0])} {fmt(c0[1])} L {fmt(c1[0])} {fmt(c1[1])}")
            if mode == "voronoi_delaunay" or (k + seed) % 2 == 0:
                edge_cmds.append(f"M {fmt(c1[0])} {fmt(c1[1])} L {fmt(c2[0])} {fmt(c2[1])}")
        els.append(path(" ".join(edge_cmds), fill="none", stroke=gp["stroke"], sw=1.1, role="detail", dash="2.5 2"))

    # Centroid nuclei nodes
    for idx, (cx, cy) in enumerate(centers):
        col = sec if idx == 0 else (ter if (idx + seed) % 3 == 0 else p)
        els.append(circle(cx, cy, 3.6 if idx == 0 else 2.9, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))
    return els


# --- 12. Cell Segmentation Masks & Nuclear-Membrane Contours ---------------
def arch_cell_segmentation_overlay(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "nuclear_cyto")  # nuclear_cyto, watershed, transcript_assign
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    els.append(rect(18, 18, 92, 92, rx=4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.2, role="contour"))

    # 4 packed segmented cells with distinct nuclei, cytoplasmic boundaries, and assigned transcript puncta
    base_cells = [
        (45.0, 46.0, 19.5, 16.5),
        (82.0, 44.0, 17.5, 17.0),
        (47.0, 82.0, 18.0, 16.5),
        (83.0, 81.0, 18.5, 17.0),
    ]
    tx_pts: List[Tuple[float, float]] = []
    for idx, (cx, cy, rx, ry) in enumerate(base_cells):
        ox = cx + ((seed + idx) % 3 - 1) * 1.4
        oy = cy + ((seed // 2 + idx) % 3 - 1) * 1.4
        col = p if (idx % 2 == 0) else sec
        # Outer cell membrane segmentation mask
        els.append(path(closed_blob(ox, oy, rx, ry, n=10, wobble=0.11, phase=seed * 0.7 + idx * 1.4, freq=3), fill=col["tint"], stroke=col["stroke"], sw=1.35, role="contour"))
        # Nuclear segmentation contour (DAPI)
        els.append(ellipse(ox + 1.2, oy - 0.8, rx * 0.42, ry * 0.42, fill=col["base"], stroke=col["stroke"], sw=1.15, role="detail"))
        # Cytoplasmic transcripts inside mask
        for j in range(3):
            th = seed * 0.9 + idx * 1.7 + j * 2.1
            tx_pts.append((ox + rx * 0.65 * math.cos(th), oy + ry * 0.62 * math.sin(th)))

    els.append(dot_cloud_path(tx_pts, 1.9, ter["base"], ter["stroke"]))

    if mode == "watershed":
        # Watershed ridge split line between touching cells
        els.append(path("M 64 24 Q 62 64 65 104 M 24 64 Q 64 62 104 65", fill="none", stroke=ter["stroke"], sw=1.25, role="detail", dash="3 2"))
    elif mode == "transcript_assign":
        # Assignment rays pulling ambiguous transcript toward cell centroid
        els.extend(arrow_seg(64, 63, 50, 50, ter["stroke"], sw=1.15, head=3.2))
        els.append(circle(64, 63, 2.8, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 13. Subcellular Transcript Localization -------------------------------
def arch_subcellular_rna_localization(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    zone = sp.get("zone", "polarized")  # nuclear, perinuclear, polarized, stress_granule, dendritic
    ter = third_palette(p, sec, seed)

    # Cell soma silhouette (polarized neuron/epithelial or oval)
    if zone == "dendritic":
        # Neuron soma + elongated dendritic processes with synaptic spines & localized mRNA puncta
        sy = 64.0 + ((seed % 5) - 2) * 3.0
        els.append(path(closed_blob(41, sy, 20, 18, n=10, wobble=0.10, phase=seed * 0.85), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        tip_top = 26.0 + (seed % 4) * 4.5
        tip_bot = 98.0 - ((seed // 2) % 4) * 4.0
        els.append(path(f"M 59 {fmt(sy - 8)} Q 76 {fmt(sy - 14)} 90 {fmt(tip_top + 10)} L 106 {fmt(tip_top)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 61 {fmt(sy)} Q 82 {fmt(sy - 2)} 106 {fmt(sy + ((seed % 3) - 1) * 4)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 55 {fmt(sy + 10)} Q 74 {fmt(sy + 18)} 103 {fmt(tip_bot)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(41, sy, 9.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(43, sy - 1, 3.5, fill=p["shade"], stroke="none"))
        els.append(line(78, sy - 16, 76, sy - 22, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(86, sy, 86, sy - 6, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(82, sy + 18, 80, sy + 24, stroke=p["shade"], sw=1.1, role="detail"))
        pts = [(74, sy - 15), (86, tip_top + 13), (97, tip_top + 6), (79, sy), (95, sy + 1), (77, sy + 16), (92, tip_bot - 4)]
        els.append(dot_cloud_path(pts, 2.5, sec["base"], sec["stroke"]))
    else:
        els.append(path(closed_blob(64, 64, 42, 34, n=12, wobble=0.08, phase=seed * 0.5, rot_deg=(seed % 5 - 2) * 6), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Nucleus + nucleolus + nuclear envelope inner ring
        nx, ny = (58, 64) if zone == "polarized" else (64, 64)
        els.append(ellipse(nx, ny, 16.0, 13.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(nx - 3.5, ny + 1.5, 4.2, fill=p["shade"], stroke="none"))
        # ER concentric lamellae & cytoplasmic organelle silhouettes
        els.append(path(f"M {fmt(nx - 21)} {fmt(ny - 8)} Q {fmt(nx - 24)} {fmt(ny)} {fmt(nx - 21)} {fmt(ny + 8)}", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path(f"M {fmt(nx + 21)} {fmt(ny - 8)} Q {fmt(nx + 24)} {fmt(ny)} {fmt(nx + 21)} {fmt(ny + 8)}", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(ellipse(nx - 26, ny + 14, 5.5, 3.0, fill=ter["tint"], stroke=ter["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(nx + 24, ny - 16, 5.0, 2.8, fill=ter["tint"], stroke=ter["stroke"], sw=0.95, role="detail"))

        if zone == "nuclear":
            # Nuclear speckle enrichment
            pts = [(nx + 7 * math.cos(k * 1.1 + seed), ny + 6 * math.sin(k * 1.1 + seed)) for k in range(6)]
            els.append(dot_cloud_path(pts, 2.3, sec["base"], sec["stroke"]))
            els.append(circle(nx + 3, ny - 2, 5.0, fill="none", stroke=ter["stroke"], sw=1.05, role="detail"))
        elif zone == "perinuclear":
            # Perinuclear ER ring transcripts
            pts = [(nx + 21 * math.cos(k * 0.78 + seed * 0.4), ny + 18 * math.sin(k * 0.78 + seed * 0.4)) for k in range(8)]
            els.append(dot_cloud_path(pts, 2.4, sec["base"], sec["stroke"]))
            els.append(dashed_circle(nx, ny, 21.0, stroke=ter["stroke"], sw=1.0))
        elif zone == "stress_granule":
            # Phase-separated cytoplasmic RNP condensate foci
            for gx, gy in ((38, 52 + (seed % 4)), (90, 56 - (seed % 4)), (84, 78)):
                els.append(dashed_circle(gx, gy, 8.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.1))
                pts = [(gx - 2.6, gy - 1.5), (gx + 2.8, gy), (gx - 0.5, gy + 2.8)]
                els.append(dot_cloud_path(pts, 1.8, sec["base"], sec["stroke"]))
        else:
            # Apical/leading-edge polarized transcript accumulation
            pts = [(85 + (k % 3) * 5.2, 52 + (k // 3) * 8.0 + (seed % 3)) for k in range(8)]
            els.append(dot_cloud_path(pts, 2.4, sec["base"], sec["stroke"]))
            els.extend(arrow_seg(74, 64, 83, 64, ter["stroke"], sw=1.25, head=3.5))
    return els


# --- 14. Flow-Focusing Microfluidic Droplet Generator ----------------------
def arch_microfluidic_flow_focusing(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "emulsion")  # emulsion, co_encap, double_emulsion
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Cross-junction channel walls with varied nozzle position, waist, and outlet width
    y_ch = 64.0
    nozzle_w = 4.6 + (seed % 4) * 1.1
    jx = 40.0 + (seed % 7) * 2.2
    jw = 12.5 + ((seed // 3) % 4) * 1.8
    out_h = 11.0 + ((seed // 2) % 4) * 1.8
    chan_d = (
        f"M 18 {fmt(y_ch - 8)} L {fmt(jx)} {fmt(y_ch - 8)} L {fmt(jx)} 20 L {fmt(jx + jw)} 20 "
        f"L {fmt(jx + jw)} {fmt(y_ch - nozzle_w)} L {fmt(jx + jw + 7)} {fmt(y_ch - nozzle_w)} "
        f"L {fmt(jx + jw + 13)} {fmt(y_ch - out_h)} L 110 {fmt(y_ch - out_h)} "
        f"L 110 {fmt(y_ch + out_h)} L {fmt(jx + jw + 13)} {fmt(y_ch + out_h)} "
        f"L {fmt(jx + jw + 7)} {fmt(y_ch + nozzle_w)} L {fmt(jx + jw)} {fmt(y_ch + nozzle_w)} "
        f"L {fmt(jx + jw)} 108 L {fmt(jx)} 108 L {fmt(jx)} {fmt(y_ch + 8)} L 18 {fmt(y_ch + 8)} Z"
    )
    els.append(path(chan_d, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))

    # Aqueous stream pinching through nozzle
    pinch_x = jx + jw + 4.0
    aq_d = f"M 19 60 L {fmt(jx + 4)} 60 Q {fmt(jx + jw)} 61 {fmt(pinch_x)} 64 Q {fmt(jx + jw)} 67 {fmt(jx + 4)} 68 L 19 68 Z"
    els.append(path(aq_d, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))

    # Oil sheath flow arrows from top and bottom
    ax_oil = jx + jw * 0.5
    els.extend(arrow_seg(ax_oil, 24, ax_oil, 46, ter["stroke"], sw=1.15, head=3.2))
    els.extend(arrow_seg(ax_oil, 104, ax_oil, 82, ter["stroke"], sw=1.15, head=3.2))
    els.extend(arrow_seg(21, 64, jx - 5, 64, p["stroke"], sw=1.15, head=3.2))

    # Pinched water-in-oil droplets exiting to the right (2, 3, or 4 droplets)
    n_drops = 2 + (seed % 3)
    x_start = jx + jw + 17.0
    avail = 105.0 - x_start
    dr = 8.4 if n_drops == 2 else (6.0 if n_drops == 3 else 4.5)
    for i in range(n_drops):
        dx = x_start + (i + 0.5) * (avail / n_drops)
        if dx + dr > 109.0:
            continue
        dy_off = (((seed + i) % 3) - 1) * 1.4
        els.append(circle(dx, y_ch + dy_off, dr, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        if mode == "double_emulsion":
            els.append(circle(dx, y_ch + dy_off, dr * 0.68, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(circle(dx - dr * 0.28, y_ch + dy_off - 0.8, dr * 0.36, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        if mode != "emulsion" or (seed + i) % 2 == 0:
            els.append(circle(dx + dr * 0.32, y_ch + dy_off + 1.0, dr * 0.28, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Incoming barcoded bead in left channel
    els.append(circle(jx - 2.0, 64 + ((seed % 3) - 1) * 1.5, 3.6 + (seed % 2) * 0.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 15. T-Junction & Co-Flow Microfluidic Encapsulation -------------------
def arch_microfluidic_t_junction(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    geom = sp.get("geom", "t_junction")  # t_junction, co_flow, y_merge
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    if geom == "co_flow":
        # Coaxial capillary inside outer oil sheath tube (varied nozzle depth, taper, & droplet train)
        noz_x = 50.0 + (seed % 5) * 3.2
        ch_h = 40.0 + (seed % 3) * 4.0
        els.append(rect(18, 64 - ch_h * 0.5, 92, ch_h, rx=6.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
        els.append(path(f"M 18 54 L {fmt(noz_x)} 54 L {fmt(noz_x + 8)} 60 L {fmt(noz_x + 8)} 68 L {fmt(noz_x)} 74 L 18 74 Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(23, 64 - ch_h * 0.36, noz_x - 8, 64 - ch_h * 0.36, ter["stroke"], sw=1.1, head=3.0))
        els.extend(arrow_seg(23, 64 + ch_h * 0.36, noz_x - 8, 64 + ch_h * 0.36, ter["stroke"], sw=1.1, head=3.0))
        els.extend(arrow_seg(23, 64, noz_x - 4, 64, p["stroke"], sw=1.15, head=3.2))
        n_d = 2 if (seed % 2 == 0) else 3
        xs_d = [noz_x + 17.0, noz_x + 36.0] if n_d == 2 else [noz_x + 14.0, noz_x + 27.5, noz_x + 41.0]
        dr = 8.0 if n_d == 2 else 5.8
        for idx_d, dx in enumerate(xs_d):
            if dx + dr > 107.0:
                continue
            els.append(circle(dx, 64 + (((seed + idx_d) % 3) - 1) * 1.4, dr, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(dx - dr * 0.27, 63, dr * 0.36, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(circle(dx + dr * 0.3, 65.5, dr * 0.27, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif geom == "y_merge":
        # Y-junction merging cell stream + reagent/bead stream (varied junction x, arm spread, droplet count)
        jx = 42.0 + (seed % 5) * 3.0
        spread = 26.0 + ((seed // 3) % 4) * 3.5
        d_y = (
            f"M 19 {fmt(64 - spread)} L {fmt(jx)} 52 L 109 52 L 109 76 L {fmt(jx)} 76 "
            f"L 19 {fmt(64 + spread)} L 19 {fmt(64 + spread - 15)} L {fmt(jx - 10)} 64 L 19 {fmt(64 - spread + 15)} Z"
        )
        els.append(path(d_y, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(23, 64 - spread + 8, jx - 5, 56, p["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(23, 64 + spread - 8, jx - 5, 72, sec["stroke"], sw=1.15, head=3.0))
        n_d = 2 + (seed % 3)
        avail = 104.0 - (jx + 8.0)
        dr = 7.4 if n_d == 2 else (6.0 if n_d == 3 else 4.6)
        for i in range(n_d):
            dx = jx + 8.0 + (i + 0.5) * (avail / n_d)
            els.append(circle(dx, 64 + (((seed + i) % 3) - 1) * 1.4, dr, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(dx - dr * 0.28, 64, dr * 0.34, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
            els.append(circle(dx + dr * 0.3, 64, dr * 0.30, fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    else:
        # Classic T-junction droplet shearing channel (vertically centered around y=64!)
        y_top = 34.0 + (seed % 3) * 2.5
        y_bot = y_top + 24.0
        y_mid = y_top + 12.0
        stem_x = 40.0 + (seed % 5) * 3.0
        stem_w = 15.0 + (seed % 3) * 1.5
        d_t = (
            f"M 18 {fmt(y_top)} L 110 {fmt(y_top)} L 110 {fmt(y_bot)} "
            f"L {fmt(stem_x + stem_w)} {fmt(y_bot)} L {fmt(stem_x + stem_w)} 96 "
            f"L {fmt(stem_x)} 96 L {fmt(stem_x)} {fmt(y_bot)} L 18 {fmt(y_bot)} Z"
        )
        els.append(path(d_t, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
        els.append(path(f"M {fmt(stem_x + 2)} 95 L {fmt(stem_x + 2)} {fmt(y_bot - 4)} Q {fmt(stem_x + stem_w * 0.5)} {fmt(y_mid - 2)} {fmt(stem_x + stem_w + 1)} {fmt(y_mid)} L {fmt(stem_x + stem_w - 2)} {fmt(y_bot)} L {fmt(stem_x + stem_w - 2)} 95 Z", fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.extend(arrow_seg(21, y_mid, stem_x - 4, y_mid, ter["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(stem_x + stem_w * 0.5, 92, stem_x + stem_w * 0.5, y_bot + 6, p["stroke"], sw=1.2, head=3.2))
        n_d = 2 if (seed % 2 == 0) else 3
        x_start = stem_x + stem_w + 9.0
        avail = 106.0 - x_start
        dr = 8.0 if n_d == 2 else 5.8
        for i in range(n_d):
            dx = x_start + (i + 0.5) * (avail / n_d)
            if dx + dr > 108.0:
                continue
            els.append(circle(dx, y_mid, dr, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(dx - dr * 0.27, y_mid - 0.8, dr * 0.36, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(circle(dx + dr * 0.3, y_mid + 1.0, dr * 0.27, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# --- 16. Barcoded Hydrogel Bead with Radial Capture Oligos -----------------
def arch_barcoded_gel_bead(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "polydt")  # polydt, feature_capture, dissolvable, magnetic
    ter = third_palette(p, sec, seed)

    r_bead = 18.5 + (seed % 5) * 1.4
    els.append(circle(64, 64, r_bead, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    if mode == "magnetic":
        els.append(circle(64, 64, r_bead * (0.48 + (seed % 3) * 0.08), fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2, role="contour"))
    elif mode == "dissolvable":
        els.append(dashed_circle(64, 64, r_bead * 0.68, stroke=p["shade"], sw=1.05, dash="3 2"))
        els.append(circle(64, 64, r_bead * 0.34, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        mesh_pts = [(64 + (r_bead * 0.5) * math.cos(k * 1.05 + seed * 0.7), 64 + (r_bead * 0.5) * math.sin(k * 1.05 + seed * 0.7)) for k in range(5 + (seed % 3))]
        els.append(dot_cloud_path(mesh_pts, 2.1, p["base"], p["stroke"]))

    # Radial segmented capture oligos (linker -> cell barcode -> UMI -> capture tail)
    n_arms = 7 + (seed % 5)  # 7..11 radial capture oligos
    arm_len = 20.0 + ((seed // 3) % 3) * 2.0
    for k in range(n_arms):
        ang = math.radians(k * (360.0 / n_arms) + (seed * 13) % 45)
        ca, sa = math.cos(ang), math.sin(ang)
        x0, y0 = 64 + r_bead * ca, 64 + r_bead * sa
        x1, y1 = 64 + (r_bead + arm_len * 0.36) * ca, 64 + (r_bead + arm_len * 0.36) * sa
        x2, y2 = 64 + (r_bead + arm_len * 0.70) * ca, 64 + (r_bead + arm_len * 0.70) * sa
        x3, y3 = 64 + (r_bead + arm_len) * ca, 64 + (r_bead + arm_len) * sa
        els.append(line(x0, y0, x1, y1, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(line(x1, y1, x2, y2, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(line(x2, y2, x3, y3, stroke=ter["stroke"], sw=1.15, role="detail"))
        if mode == "feature_capture" and k % 2 == 0:
            els.append(circle(x3, y3, 2.2, fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    return els


# --- 17. Droplet Encapsulation States (Singlet / Doublet / Ambient) --------
def arch_droplet_encapsulation_states(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    state = sp.get("state", "singlet")  # singlet, doublet, lysis, ambient, empty
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Outer water-in-oil droplet boundary + surfactant shell
    r_d = 41.0 - (seed % 3) * 1.0
    els.append(circle(64, 64, r_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(dashed_circle(64, 64, r_d - 3.8, stroke=p["shade"], sw=0.95, dash="3.5 2.5"))

    # Barcoded gel bead (always present except empty_cell)
    bx, by = 48.0, 64.0 + (seed % 3 - 1) * 2.5
    els.append(circle(bx, by, 13.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    for k in range(6):
        ang = math.radians(k * 60 + seed * 11)
        els.append(line(bx + 13 * math.cos(ang), by + 13 * math.sin(ang), bx + 17.5 * math.cos(ang), by + 17.5 * math.sin(ang), stroke=sec["stroke"], sw=1.05, role="detail"))

    if state == "doublet":
        # Two cells captured in one droplet (heterotypic/homotypic doublet)
        els.append(circle(79, 51, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(79, 51, 4.5, fill=p["shade"], stroke="none"))
        els.append(circle(79, 77, 10.5, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(circle(79, 77, 4.5, fill=ter["shade"], stroke="none"))
    elif state == "lysis":
        # Burst cell membrane releasing free mRNA strands toward bead
        els.append(dashed_circle(81, 64, 12.5, fill="none", stroke=ter["stroke"], sw=1.2, dash="3 2.5"))
        for dy in (-10, 0, 10):
            els.append(path(wavy_line_d(63, 64 + dy, 84, 64 + dy, amp=1.8, waves=2.5, phase=seed + dy), fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))
    elif state == "ambient":
        # Cell-free ambient RNA soup contaminating droplet
        els.append(circle(80, 64, 11.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(80, 64, 4.8, fill=p["shade"], stroke="none"))
        amb_pts = [(62, 38), (74, 42), (66, 86), (82, 85), (52, 88), (68, 46)]
        els.append(dot_cloud_path(amb_pts, 2.0, ter["base"], ter["stroke"]))
    elif state == "empty":
        # Empty droplet with bead only + sparse background molecules
        pts = [(78, 54), (84, 68), (74, 76)]
        els.append(dot_cloud_path(pts, 2.1, gp["base"], gp["stroke"]))
    else:
        # Clean singlet cell + bead capture
        els.append(path(closed_blob(80, 64, 12.5, 11.5, n=10, wobble=0.08, phase=seed * 0.7), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(80, 64, 5.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
        els.extend(arrow_seg(68, 64, 62, 64, ter["stroke"], sw=1.1, head=2.8))
    return els


# --- 18. Barcoded Poly-A mRNA Capture & Template Switching -----------------
def arch_polya_mrna_capture(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "3prime")  # 3prime, 5prime_tso, full_length
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Bottom barcoded capture oligo composed of modular color-coded blocks:
    # [Read1 Handle] - [Cell Barcode] - [UMI] - [Poly-dT]
    y_bot = 74.0 + (seed % 3 - 1) * 1.8
    blocks = [
        (20, 16, gp),
        (38, 18, p),
        (58, 14, sec),
        (74, 34, ter),
    ]
    els.append(line(20, y_bot + 4.5, 108, y_bot + 4.5, stroke=gp["stroke"], sw=1.2, role="detail"))
    for bx, bw, col in blocks:
        els.append(rect(bx, y_bot, bw, 9.0, rx=2.2, fill=col["base"], stroke=col["stroke"], sw=1.2, role="contour"))

    # Top mRNA transcript hybridizing poly-A tail to poly-dT block
    y_top = 48.0 + (seed % 3 - 1) * 1.8
    els.append(path(wavy_line_d(20, y_top, 74, y_top, amp=2.2, waves=4.0, phase=seed * 0.6), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(rect(74, y_top - 4.0, 34, 8.0, rx=2.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    # Watson-Crick A-T base-pair rungs between poly-A and poly-dT
    for k in range(6):
        rx = 77.5 + k * 5.4
        els.append(line(rx, y_top + 4.2, rx, y_bot - 0.5, stroke=ter["stroke"], sw=1.1, role="detail"))

    # Reverse transcriptase enzyme extending cDNA strand
    rt_x = 64.0 + (seed % 4) * 3.0
    if mode == "5prime_tso":
        # Template-switching oligo (TSO) docked at 5' end with CCC-GGG bridge
        els.append(rect(20, y_top + 10.5, 22, 7.5, rx=2.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(48, y_top + 12.0, 8.5, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(72, y_top + 14.0, 57, y_top + 14.0, sec["stroke"], sw=1.2, head=3.5))
    elif mode == "full_length":
        # Full-length cDNA double-stranded product with PCR handles on both ends
        els.append(rect(20, y_top - 4.0, 14, 8.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(line(35, y_top + 11.0, 74, y_top + 11.0, stroke=p["shade"], sw=1.3, role="contour", dash="3.5 2"))
        els.extend(arrow_seg(73, y_top + 11.0, 36, y_top + 11.0, p["stroke"], sw=1.2, head=3.5))
    else:
        els.append(ellipse(rt_x, (y_top + y_bot) * 0.5, 9.5, 6.8, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(rt_x - 10.5, (y_top + y_bot) * 0.5, 32, (y_top + y_bot) * 0.5, p["stroke"], sw=1.2, head=3.6, dash="3 2"))

    # Read-pair sequencing direction arrows below
    els.extend(arrow_seg(22, 95, 52, 95, p["stroke"], sw=1.15, head=3.2))
    els.extend(arrow_seg(104, 95, 74, 95, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 19. Combinatorial Split-Pool Indexing (SPLiT-seq / sci-RNA-seq) -------
def arch_combinatorial_split_pool(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_rounds = sp.get("rounds", 3)  # 2 or 3
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    pals = [p, sec, ter]
    pw = 42.0 + (seed % 3) * 3.0
    n_cols = 3 + (seed % 2)  # 3 or 4 columns of wells per plate
    plate_ys = [22.0, 52.0, 82.0] if n_rounds == 3 else [28.0 + (seed % 3) * 2.0, 68.0 + (seed % 3) * 2.0]
    hi_pts = []
    for r_i, py in enumerate(plate_ys):
        col = pals[r_i % 3]
        els.append(rect(20, py, pw, 20, rx=3.0, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
        step_x = (pw - 12.0) / max(1, n_cols - 1)
        pts = [(26.0 + c * step_x, py + 6.5 + (r * 7.0)) for r in range(2) for c in range(n_cols)]
        els.append(dot_cloud_path(pts, 2.1, col["base"], col["stroke"]))
        hi_idx = (seed * 5 + r_i * 3 + r_i) % len(pts)
        hi_pts.append(pts[hi_idx])
        els.append(circle(pts[hi_idx][0], pts[hi_idx][1], 3.4, fill=col["shade"], stroke=col["stroke"], sw=1.0, role="detail"))
        if r_i + 1 < len(plate_ys):
            els.extend(arrow_seg(20 + pw * 0.5 + ((seed + r_i) % 3 - 1) * 4.0, py + 20.5, 20 + pw * 0.5, plate_ys[r_i + 1] - 1.0, gp["stroke"], sw=1.1, head=2.8))

    # Right side: assembled multi-round combinatorial barcode readout on single cell
    cy_cell = 38.0 + (seed % 5) * 3.0
    els.append(circle(92, cy_cell, 11.5 + (seed % 3) * 1.2, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(92, cy_cell, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    n_segs = 3 if (seed % 3 != 2) else 4
    seg_step = 11.5 if n_segs == 3 else 9.0
    for k in range(n_segs):
        col = pals[k % 3]
        sw_bar = 26.0 + ((seed + k * 2) % 4) * 2.5
        els.append(rect(76, 66 + k * seg_step, sw_bar, 7.2, rx=2.0, fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))
    els.extend(curved_arrow(20 + pw + 1.5, 62, 72, 52, 79, cy_cell + 4, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 20. Microwell / Picowell Gravity-Settled Capture Array ----------------
def arch_microwell_capture_array(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_wells = sp.get("wells", 3)  # 3 or 4
    if seed % 5 == 4:
        n_wells = 5 if n_wells == 4 else 4
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    w_tot = 88.0
    x0 = 20.0
    well_w = 12.2 if n_wells == 5 else (15.0 if n_wells == 4 else 19.0)
    gap = (w_tot - n_wells * well_w) / (n_wells + 1)
    y_top = 42.0 + (seed % 5) * 2.5
    y_bot = 85.0 + ((seed // 3) % 4) * 2.5
    y_base = clamp(y_bot + 12.0, 96.0, 108.0)

    cmds = [f"M {fmt(x0)} {fmt(y_base)} L {fmt(x0)} {fmt(y_top)}"]
    well_xs: List[float] = []
    cur = x0
    for i in range(n_wells):
        cur += gap
        well_xs.append(cur + well_w * 0.5)
        cmds.append(f"L {fmt(cur)} {fmt(y_top)} L {fmt(cur)} {fmt(y_bot)} L {fmt(cur + well_w)} {fmt(y_bot)} L {fmt(cur + well_w)} {fmt(y_top)}")
        cur += well_w
    cmds.append(f"L {fmt(x0 + w_tot)} {fmt(y_top)} L {fmt(x0 + w_tot)} {fmt(y_base)} Z")
    els.append(path(" ".join(cmds), fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))

    # Dialysis sealing membrane above wells
    els.append(line(x0, y_top - 7.5, x0 + w_tot, y_top - 7.5, stroke=p["shade"], sw=1.2, role="detail", dash="4 2"))

    for idx, wx in enumerate(well_xs):
        has_cell = ((idx * 3 + seed * 5) % 5) != 4
        br = 4.2 if n_wells == 5 else 5.0
        cr = 5.0 if n_wells == 5 else 6.0
        els.append(circle(wx, y_bot - br - 1.5, br, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        if has_cell:
            els.append(circle(wx, y_bot - 2 * br - cr - 3.0, cr, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(wx, y_bot - 2 * br - cr - 3.0, cr * 0.4, fill=p["tint"], stroke="none"))
        if idx == (seed % n_wells):
            els.extend(arrow_seg(wx, 19.0 + (seed % 3) * 2.5, wx, y_top - 10.0, ter["stroke"], sw=1.25, head=3.5))
    return els


# --- 21. Joint Single-Nucleus Multiome (ATAC + RNA) ------------------------
def arch_multiome_nuclei_atac_rna(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)

    # Double nuclear envelope with nuclear pore gaps
    r_nuc = 39.0 + (seed % 4) * 1.2
    els.append(circle(64, 64, r_nuc, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(dashed_circle(64, 64, r_nuc - 5.0, stroke=p["shade"], sw=1.1, dash="5 3"))

    # Top half inside nucleus: Open chromatin ATAC transposition
    y_dna = 46.0 + ((seed % 3) - 1) * 2.5
    els.extend(bdna_helix(34, y_dna, 94, y_dna, 4.2, 2.0 + (seed % 4) * 0.3, p, phase0_deg=(seed * 25) % 180, n_rungs=8, sw=1.25))
    nuc_sep = 22.0 + (seed % 4) * 2.2
    els.append(circle(64 - nuc_sep, y_dna, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(circle(64 + nuc_sep, y_dna, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    tn5_x = 64.0 + ((seed % 5) - 2) * 3.2
    els.append(ellipse(tn5_x - 4.0, y_dna - 9.0, 5.2, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
    els.append(ellipse(tn5_x + 4.0, y_dna - 9.0, 5.2, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
    els.extend(arrow_seg(tn5_x, y_dna - 4.0, tn5_x, y_dna + 4.0, sec["stroke"], sw=1.1, head=2.8))

    # Bottom half inside nucleus: Nuclear pre-mRNA transcription & barcoded capture
    y_rna = 77.0 + (((seed // 2) % 3) - 1) * 2.5
    els.append(path(wavy_line_d(35, y_rna, 93, y_rna, amp=2.3, waves=3.5 + (seed % 3) * 0.6, phase=seed * 0.7), fill="none", stroke=ter["stroke"], sw=1.45, role="contour"))
    n_ex = 2 + (seed % 3)  # 2, 3, or 4 exons
    ex_span = 44.0
    ex_w = 10.0 if n_ex == 2 else (8.2 if n_ex == 3 else 6.8)
    for k in range(n_ex):
        bx = 42.0 + k * (ex_span / max(1, n_ex - 1)) - ex_w * 0.5
        els.append(rect(bx, y_rna - 3.2, ex_w, 6.4, rx=1.4, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    # Dual modality output connectors (ATAC + RNA)
    out_x1 = 64.0 + ((seed % 3) - 1) * 6.0
    out_x2 = 64.0 - ((seed % 3) - 1) * 6.0
    els.extend(arrow_seg(out_x1, 64 - r_nuc + 1.0, out_x1, 17, sec["stroke"], sw=1.15, head=3.0))
    els.extend(arrow_seg(out_x2, 64 + r_nuc - 1.0, out_x2, 111, ter["stroke"], sw=1.15, head=3.0))
    return els


# --- 22. Tn5 Transposase Chromatin Tagmentation (scATAC-seq) ---------------
def arch_tn5_tagmentation_chromatin(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "open_linker")  # open_linker, footprint, fragment_ladder
    ter = third_palette(p, sec, seed)

    y_dna = 62.0 + ((seed % 5) - 2) * 2.2
    wave_a = 6.0 + (seed % 4) * 2.2
    els.append(path(f"M 18 {fmt(y_dna)} Q 42 {fmt(y_dna - wave_a)} 64 {fmt(y_dna)} Q 86 {fmt(y_dna + wave_a)} 110 {fmt(y_dna)}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(f"M 18 {fmt(y_dna + 3.5)} Q 42 {fmt(y_dna - wave_a + 3.5)} 64 {fmt(y_dna + 3.5)} Q 86 {fmt(y_dna + wave_a + 3.5)} 110 {fmt(y_dna + 3.5)}", fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    nuc_off = 30.0 + (seed % 4) * 2.5
    for nx in (nuc_off, 128.0 - nuc_off):
        els.append(circle(nx, y_dna + 1.5, 9.5 + (seed % 3) * 0.8, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(nx, y_dna + 1.5, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    if mode == "footprint":
        tf_x = 64.0 + ((seed % 5) - 2) * 3.0
        els.append(ellipse(tf_x, y_dna - 1.0, 9.5 + (seed % 3), 7.2, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
        for tx in (clamp(tf_x - 16.0, 42.0, 56.0), clamp(tf_x + 16.0, 72.0, 86.0)):
            els.append(ellipse(tx, y_dna - 18.0, 5.5, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.extend(arrow_seg(tx, y_dna - 12.5, tx, y_dna - 4.0, sec["stroke"], sw=1.1, head=3.0))
    else:
        cx_t = 64.0 + ((seed % 5) - 2) * 3.2
        els.append(ellipse(cx_t - 5.5, y_dna - 19.0, 7.2, 6.0, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(cx_t + 5.5, y_dna - 19.0, 7.2, 6.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M {fmt(cx_t - 12)} {fmt(y_dna - 24)} L {fmt(cx_t - 22)} {fmt(y_dna - 32)} L {fmt(cx_t - 16)} {fmt(y_dna - 36)}", fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
        els.append(path(f"M {fmt(cx_t + 12)} {fmt(y_dna - 24)} L {fmt(cx_t + 22)} {fmt(y_dna - 32)} L {fmt(cx_t + 16)} {fmt(y_dna - 36)}", fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(cx_t, y_dna - 11.5, cx_t, y_dna - 2.0, sec["stroke"], sw=1.25, head=3.4))

    # Fragment size insert distribution bars at bottom (3, 4, or 5 periodic nucleosome peaks)
    n_bars = 3 + (seed % 3)
    bw = 11.0 if n_bars == 3 else (9.5 if n_bars == 4 else 8.0)
    span_b = 46.0 + (n_bars - 3) * 10.0
    bx0 = 64.0 - span_b * 0.5
    for i in range(n_bars):
        bh = 7.0 + ((seed * 3 + i * 5) % 5) * 3.2
        bx = bx0 + i * ((span_b - bw) / max(1, n_bars - 1))
        els.append(rect(bx, 108 - bh, bw, bh, rx=1.8, fill=sec["tint"] if i == 0 else p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# --- 23. CITE-seq Oligo-Barcoded Antibody Surface Proteomics ---------------
def arch_cite_seq_antibody_oligo(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_abs = sp.get("n_abs", 2)  # 1, 2, or 3 antibodies
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Plasma membrane lipid bilayer along lower half with varied height & curvature
    y_mem = 83.0 + ((seed % 5) - 2) * 2.2
    curv = ((seed // 3) % 5 - 2) * 2.5
    gaps = [(58, 70)] if n_abs == 1 else ([(38, 50), (78, 90)] if n_abs == 2 else [(30, 40), (59, 69), (88, 98)])
    els.extend(lipid_bilayer(18, 110, y_mem, 5.2, gp, curve=curv, head_r=1.8, gap_ranges=gaps, max_heads_per_leaflet=12))

    xs = [64.0] if n_abs == 1 else ([44.0, 84.0] if n_abs == 2 else [35.0, 64.0, 93.0])
    for idx, ax in enumerate(xs):
        col = p if (idx % 2 == 0) else sec
        stalk_h = 16.0 + ((seed + idx) % 3) * 2.5
        els.append(rect(ax - 3.0, y_mem - stalk_h * 0.55, 6.0, stalk_h, rx=2.2, fill=col["shade"], stroke=col["stroke"], sw=1.15, role="contour"))
        els.append(circle(ax, y_mem - stalk_h * 0.72 - 2.0, 4.4, fill=col["tint"], stroke=col["stroke"], sw=1.15, role="contour"))
        els.append(mini_antibody(ax, y_mem - 26.5, 1.55, 180.0 + (((seed * 3 + idx * 2) % 5) - 2) * 5.0, col["stroke"], sw=1.35))
        els.append(circle(ax, y_mem - 39.0, 2.5, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        top_y = 20.0 + ((seed + idx * 2) % 4) * 3.0
        els.append(path(wavy_line_d(ax, y_mem - 41.5, ax, top_y, amp=2.2, waves=2.5, phase=seed + idx), fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(rect(ax - 3.8, top_y, 7.6, 5.5, rx=1.4, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 24. Cell Hashing & Sample Multiplexing (HTOs) -------------------------
def arch_cell_hashing_multiplex(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Left: 2, 3, or 4 distinct donor/condition cells labeled with unique hashtag oligos
    n_don = 2 + (seed % 3)  # 2, 3, or 4 donors
    pals = [p, sec, ter, gp]
    y_span = 50.0 if n_don == 2 else (60.0 if n_don == 3 else 64.0)
    r_don = 11.5 if n_don == 2 else (10.0 if n_don == 3 else 7.8)
    for idx in range(n_don):
        cy = 64.0 - y_span * 0.5 + idx * (y_span / max(1, n_don - 1))
        cx = 30.0 + ((seed + idx) % 3) * 2.5
        col = pals[idx % len(pals)]
        els.append(circle(cx, cy, r_don, fill=col["tint"], stroke=col["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, cy, r_don * 0.42, fill=col["base"], stroke=col["stroke"], sw=0.95, role="detail"))
        ang = math.radians(-30 + idx * 20 + (seed % 5) * 6)
        hx = clamp(cx + (r_don + 3.6) * math.cos(ang), 19.5, 108.5)
        hy = clamp(cy + (r_don + 3.6) * math.sin(ang), 19.5, 108.5)
        els.append(line(cx + r_don * math.cos(ang), cy + r_don * math.sin(ang), hx, hy, stroke=col["stroke"], sw=1.3, role="contour"))
        if seed % 2 == 0:
            els.append(rect(clamp(hx - 2.4), clamp(hy - 2.4), 4.8, 4.8, rx=1.0, fill=col["base"], stroke=col["stroke"], sw=0.95, role="detail"))
        else:
            els.append(polygon(regular_polygon_pts(clamp(hx), clamp(hy), 3.2, 4, rot_deg=0.0), fill=col["base"], stroke=col["stroke"], sw=0.95, role="detail"))
        els.extend(arrow_seg(cx + r_don + 4.5, cy, 67, 64 + (idx - (n_don - 1) * 0.5) * 11, col["stroke"], sw=1.15, head=3.2))

    # Right: pooled multiplexed suspension chamber with distinct cell arrangement
    ch_x = 68.0 + (seed % 5) * 1.8
    ch_w = 109.0 - ch_x
    els.append(rect(ch_x, 24 + (seed % 5) * 2.2, ch_w, 80 - (seed % 5) * 4.4, rx=7.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
    n_pool = 4 + (seed % 4)  # 4, 5, 6, or 7 cells inside pooled chamber
    for idx in range(n_pool):
        col = pals[(idx + seed) % n_don]
        px = ch_x + 9.0 + ((idx + seed) % 2) * (ch_w - 18.0) + (((seed * 2 + idx) % 5) - 2) * 2.0
        py = 36.0 + idx * (56.0 / max(1, n_pool - 1))
        els.append(circle(clamp(px, ch_x + 7.5, 102.0), py, 5.2, fill=col["base"], stroke=col["stroke"], sw=1.1, role="contour"))
    return els


# --- 25. Perturb-seq CRISPR Guide RNA Capture ------------------------------
def arch_perturb_seq_guide_capture(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "direct_capture")  # direct_capture, crispri, crispra, base_edit
    ter = third_palette(p, sec, seed)

    # Cas9 / dCas9 bilobed ribonucleoprotein body
    els.append(path(closed_blob(56, 52, 26, 20, n=12, wobble=0.11, phase=seed * 0.5, freq=2), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Target genomic DNA unwinding R-loop through Cas9
    els.append(path("M 18 52 L 38 52 Q 56 40 74 52 L 108 52", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 18 57 L 38 57 Q 56 69 74 57 L 108 57", fill="none", stroke=p["shade"], sw=1.25, role="contour"))

    # sgRNA spacer hybridized to target strand + stem-loop scaffold with capture sequence
    els.append(path("M 42 50 L 68 50 Q 75 50 75 40 Q 75 30 82 30 Q 89 30 89 40 L 89 72", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
    # Capture sequence (CS1/CS2) barcoded oligo annealed at 3' stem-loop
    els.append(rect(82, 72, 14, 24, rx=2.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
    for k in range(3):
        els.append(line(85, 77 + k * 6, 93, 77 + k * 6, stroke=sec["stroke"], sw=1.1, role="detail"))

    # Effector domain badge (KRAB repressor / VP64 activator / Deaminase)
    if mode in ("crispri", "crispra", "base_edit"):
        ex, ey = 40.0 + (seed % 4) * 2.0, 29.0
        els.append(circle(ex, ey, 8.2, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(line(ex + 6, ey + 6, 48, 40, stroke=ter["stroke"], sw=1.2, role="detail"))

    # Perturbed downstream transcriptome wave (bottom-left)
    els.append(path(wavy_line_d(20, 92, 68, 92, amp=3.0, waves=3.5, phase=seed * 0.7), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(56, 74, 46, 86, ter["stroke"], sw=1.2, head=3.4))
    return els


# --- 26. Single-Cell V(D)J Immune Receptor Repertoire ----------------------
def arch_tcr_bcr_vdj_repertoire(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    receptor = sp.get("receptor", "tcr")  # tcr, bcr, clonotype_bars
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    if receptor == "clonotype_bars":
        # Clonal expansion treemap/rank-abundance bars with varied clone counts & dominance skew
        els.append(rect(20, 20, 88, 50, rx=3.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.25, role="contour"))
        presets = [
            [44.0, 20.0, 12.0, 8.0],
            [32.0, 24.0, 16.0, 12.0],
            [50.0, 18.0, 16.0],
            [26.0, 20.0, 16.0, 12.0, 10.0],
            [38.0, 28.0, 18.0],
        ]
        widths = presets[seed % len(presets)]
        cx = 22.0
        for idx, bw in enumerate(widths):
            col = p if idx == 0 else (sec if idx == 1 else (ter if idx == 2 else gp))
            els.append(rect(cx, 23, bw - 2.0, 44, rx=2.0, fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))
            cx += bw
        for row, (ry, col) in enumerate(((81.0, p), (96.0, sec))):
            vw = 20.0 + ((seed * 3 + row * 2) % 5) * 3.0
            dw = 12.0 + ((seed + row) % 4) * 2.5
            els.append(rect(22, ry, vw, 9.0, rx=2.0, fill=col["tint"], stroke=col["stroke"], sw=1.15, role="contour"))
            els.append(rect(25 + vw, ry, dw, 9.0, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
            els.append(rect(28 + vw + dw, ry, clamp(78 - vw - dw, 14.0, 44.0), 9.0, rx=2.0, fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))
    else:
        tilt = ((seed % 7) - 3) * 2.4
        sep = 11.0 + (seed % 4) * 1.4
        cdr_y = 21.0 + ((seed // 2) % 4) * 2.5
        for side, col in ((-1, p), (1, sec)):
            xc = 64 + side * sep
            els.append(ellipse(xc, 76, 7.8 + (seed % 3) * 0.6, 10.8, fill=col["base"], stroke=col["stroke"], sw=1.3, role="contour"))
            els.append(ellipse(xc + side * 2.8, 49, 8.2, 11.2 + (seed % 2) * 1.0, fill=col["tint"], stroke=col["stroke"], sw=1.3, role="contour"))
            els.append(path(f"M {fmt(xc + side * 2.8 - 5)} 38 Q {fmt(xc + side * 3 + tilt)} {fmt(cdr_y)} {fmt(xc + side * 2.8 + 5)} 38", fill="none", stroke=ter["stroke"], sw=1.45, role="contour"))
        els.append(line(64 - sep + 4, 84, 64 + sep - 4, 84, stroke=gp["stroke"], sw=1.3, role="detail"))
        vw = 19.0 + (seed % 4) * 2.5
        dw = 10.0 + ((seed // 2) % 3) * 2.5
        jw = 13.0 + ((seed // 3) % 3) * 2.5
        els.append(rect(22, 96, vw, 9.5, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(25 + vw, 96, dw, 9.5, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(rect(28 + vw + dw, 96, jw, 9.5, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(rect(31 + vw + dw + jw, 96, clamp(75 - vw - dw - jw, 12.0, 32.0), 9.5, rx=2.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.15, role="contour"))
    return els


# --- 27. Multiplexed Spatial Proteomics (Cyclic IF / Mass-Tag) -------------
def arch_spatial_proteomics_multiplex(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "cyclic_if")  # cyclic_if, mass_tag, dna_barcoded_ab
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    n_cells = 2 if (seed % 4 == 3) else 3
    cxs = (44.0, 84.0) if n_cells == 2 else (33.0, 64.0, 95.0)
    for idx, cx in enumerate(cxs):
        col = p if idx == 0 else (sec if idx == 1 else ter)
        cy = 88.0 + (((seed + idx) % 3) - 1) * 3.0
        els.append(path(closed_blob(cx, cy, 14.5 + (seed % 2) * 1.5, 11.5, n=8, wobble=0.10, phase=seed * 0.8 + idx), fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, 5.0, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))
        ab_y = cy - 22.0
        els.append(mini_antibody(cx, ab_y, 1.45, 180.0 + (((seed + idx) % 5) - 2) * 5.0, col["stroke"], sw=1.3))
        if mode == "mass_tag":
            els.append(polygon(regular_polygon_pts(cx, ab_y - 18.0, 5.2 + (seed % 3) * 0.6, 5 + (seed % 3), rot_deg=seed * 17), fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))
        elif mode == "dna_barcoded_ab":
            els.append(path(wavy_line_d(cx, ab_y - 12.0, cx, ab_y - 27.0, amp=2.2, waves=2.0 + (seed % 2) * 0.5, phase=seed + idx), fill="none", stroke=col["stroke"], sw=1.25, role="contour"))
            els.append(circle(cx, ab_y - 29.0, 3.2, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))
        else:
            els.append(circle(cx, ab_y - 17.5, 4.6 + ((seed + idx) % 3) * 0.6, fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))

    arc_peak = 16.0 + (seed % 4) * 2.5
    els.append(path(f"M 30 30 Q 64 {fmt(arc_peak)} 98 30", fill="none", stroke=gp["stroke"], sw=1.35, role="contour", dash="3.5 2"))
    els.extend(arrow_seg(92, 27, 99, 31, gp["stroke"], sw=1.25, head=3.5))
    els.extend(arrow_seg(36, 27, 29, 31, gp["stroke"], sw=1.25, head=3.5))
    els.append(circle(64 + ((seed % 5) - 2) * 4.0, arc_peak + 7.5, 3.8 + (seed % 3) * 0.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    return els


# --- 28. Spatial Epigenomics & Deterministic Cross-Channel Barcoding -------
def arch_spatial_epigenomics_cuttag(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    cx_t = 64.0 + ((seed % 5) - 2) * 2.5
    cy_t = 64.0 + (((seed // 3) % 5) - 2) * 2.5
    els.append(path(closed_blob(cx_t, cy_t, 33 + (seed % 3) * 2.0, 31, n=12, wobble=0.12, phase=seed * 0.85, rot_deg=(seed % 6) * 15), fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))

    n_ch = 3 + (seed % 4)  # 3, 4, 5, or 6 orthogonal microfluidic channels
    span = 54.0 + (n_ch - 3) * 3.5
    step = span / max(1, n_ch - 1)
    start = 64.0 - span * 0.5
    ch_w = 5.6 if n_ch <= 4 else 4.4
    for i in range(n_ch):
        yc = start + i * step
        els.append(rect(20, yc - ch_w * 0.5, 88, ch_w, rx=1.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    for j in range(n_ch):
        xc = start + j * step
        els.append(rect(xc - ch_w * 0.5, 20, ch_w, 88, rx=1.4, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))

    pix: List[Tuple[float, float]] = []
    for i in range(n_ch):
        for j in range(n_ch):
            xc = start + j * step
            yc = start + i * step
            if math.hypot(xc - cx_t, yc - cy_t) < 31.0 and ((i * 3 + j * 5 + seed * 7) % 3 != 0):
                pix.append((xc, yc))
    if pix:
        els.append(dot_cloud_path(pix, 2.5, ter["base"], ter["stroke"]))
    return els


# --- 29. UMAP / t-SNE Latent Manifold Clusters -----------------------------
def arch_umap_manifold_clusters(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_clust = sp.get("clusters", 3)  # 3 or 4
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Clean L-shaped UMAP_1 / UMAP_2 coordinate axes
    els.append(path("M 22 106 L 106 106 M 22 106 L 22 22", fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
    els.extend(arrow_seg(98, 106, 108, 106, gp["stroke"], sw=1.2, head=3.2))
    els.extend(arrow_seg(22, 30, 22, 20, gp["stroke"], sw=1.2, head=3.2))

    # Non-linear curved cell-state islands (banana/crescent/oval clusters) + embedded cell dots
    clusters_cfg = [
        (46 + (seed % 4) * 1.5, 44 + ((seed // 2) % 3) * 1.5, 16.0, 11.5, -22 + seed * 7, p),
        (82 - (seed % 3) * 1.5, 52 + (seed % 4) * 1.2, 15.0, 12.5, 25 - seed * 5, sec),
        (56 + ((seed // 3) % 4) * 1.5, 82 - (seed % 3) * 1.2, 18.0, 10.5, 10 + seed * 6, ter),
    ]
    if n_clust == 4:
        clusters_cfg.append((88, 84, 11.5, 9.5, -15, gp))

    for idx, (cx, cy, rx, ry, rot, col) in enumerate(clusters_cfg):
        els.append(path(closed_blob(cx, cy, rx, ry, n=10, wobble=0.12, phase=seed * 0.6 + idx, rot_deg=rot), fill=col["tint"], stroke=col["stroke"], sw=1.2, role="contour"))
        pts = [
            (
                cx + (rx * 0.58) * math.cos(k * 1.35 + seed + idx),
                cy + (ry * 0.58) * math.sin(k * 1.85 + seed * 0.7 + idx),
            )
            for k in range(7)
        ]
        els.append(dot_cloud_path(pts, 1.9, col["base"], col["stroke"]))
    return els


# --- 30. RNA Velocity Streamlines on Embedding Manifold --------------------
def arch_rna_velocity_streamlines(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    flow = sp.get("flow", "curved")  # curved, cyclic, diverging
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Background manifold ribbon
    if flow == "cyclic":
        # Cell-cycle closed elliptical manifold
        els.append(ellipse(64, 64, 38, 30, fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
        els.append(ellipse(64, 64, 18, 13, fill=gp["tint"], stroke=gp["shade"], sw=1.0, role="detail"))
        # 4 tangential clockwise velocity arrows around ring
        for k in range(4):
            a0 = math.radians(k * 90 + 15 + (seed % 5) * 6)
            a1 = a0 + math.radians(58)
            am = 0.5 * (a0 + a1)
            x1, y1 = 64 + 28 * math.cos(a0), 64 + 22 * math.sin(a0)
            qx, qy = 64 + 31 * math.cos(am), 64 + 25 * math.sin(am)
            x2, y2 = 64 + 28 * math.cos(a1), 64 + 22 * math.sin(a1)
            els.extend(curved_arrow(x1, y1, qx, qy, x2, y2, sec["stroke"] if k % 2 == 0 else p["stroke"], sw=1.35, head=3.6))
    elif flow == "diverging":
        # Stem source splitting into two velocity sinks
        els.append(path("M 24 64 Q 54 62 76 34 Q 98 22 104 38 Q 90 58 76 64 Q 90 72 104 90 Q 94 106 72 92 Q 52 70 24 64 Z", fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
        els.extend(curved_arrow(30, 64, 58, 56, 92, 34, sec["stroke"], sw=1.35, head=3.8))
        els.extend(curved_arrow(30, 64, 58, 72, 92, 92, ter["stroke"], sw=1.35, head=3.8))
        els.extend(curved_arrow(46, 64, 68, 60, 88, 46, p["stroke"], sw=1.15, head=3.2))
        els.extend(curved_arrow(46, 64, 68, 68, 88, 80, p["stroke"], sw=1.15, head=3.2))
    else:
        # Sweeping S-curve differentiation vector field
        shift = (seed % 5 - 2) * 2.5
        els.append(path(closed_blob(64, 64, 42, 26, n=12, wobble=0.14, phase=seed * 0.5, rot_deg=-24 + shift), fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
        for off in (-12.0, 0.0, 12.0):
            els.extend(
                curved_arrow(
                    26 + off * 0.4,
                    82 + off * 0.7,
                    62 + shift,
                    58 + off * 0.8,
                    98 + off * 0.3,
                    40 + off * 0.6,
                    sec["stroke"] if off == 0.0 else p["stroke"],
                    sw=1.4 if off == 0.0 else 1.15,
                    head=3.6,
                )
            )

    # Embedded cells along trajectory
    pts = [(32 + (k * 13 + seed * 3) % 64, 36 + (k * 17 + seed * 5) % 56) for k in range(10)]
    els.append(dot_cloud_path(pts, 1.9, ter["base"], ter["stroke"]))
    return els


# --- 31. Pseudotime Lineage Bifurcation Tree -------------------------------
def arch_pseudotime_bifurcation_tree(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    branches = sp.get("branches", 3)  # 2, 3, or 4 terminal fates
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    rx = 23.0 + (seed % 3) * 1.5
    ry = 64.0 + ((seed % 5) - 2) * 4.5
    bx = 48.0 + ((seed * 3) % 5) * 3.0
    by = 64.0 + (((seed // 2) % 5) - 2) * 3.5

    els.append(path(f"M {fmt(rx)} {fmt(ry)} Q {fmt(0.5 * (rx + bx))} {fmt(ry - 4)} {fmt(bx)} {fmt(by)}", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    if branches == 2:
        tips = [(98.0 + (seed % 3) * 2, 28.0 + (seed % 5) * 3.0), (98.0 + ((seed + 1) % 3) * 2, 96.0 - ((seed // 2) % 5) * 3.0)]
    elif branches == 4:
        tips = [
            (96.0 + (seed % 4), 24.0 + (seed % 3) * 2),
            (102.0 - (seed % 3), 48.0 + ((seed % 3) - 1) * 3),
            (102.0 - ((seed + 1) % 3), 78.0 + ((seed % 3) - 1) * 3),
            (96.0 + ((seed + 1) % 4), 100.0 - (seed % 3) * 2),
        ]
    else:
        tips = [
            (98.0 + (seed % 4), 26.0 + (seed % 4) * 3.0),
            (102.0 - (seed % 3) * 2, 62.0 + ((seed % 5) - 2) * 3.5),
            (98.0 + ((seed + 2) % 4), 98.0 - ((seed // 2) % 4) * 3.0),
        ]

    pals = [sec, ter, p, gp]
    for idx, (tx, ty) in enumerate(tips):
        col = pals[idx % len(pals)]
        mx = 0.5 * (bx + tx) + (((seed + idx) % 3) - 1) * 3.0
        my = by + (ty - by) * (0.30 + ((seed + idx) % 3) * 0.12)
        els.append(path(f"M {fmt(bx)} {fmt(by)} Q {fmt(mx)} {fmt(my)} {fmt(tx)} {fmt(ty)}", fill="none", stroke=col["stroke"], sw=1.45, role="contour"))
        els.append(circle(mx, 0.5 * (by + ty), 3.3, fill=col["tint"], stroke=col["stroke"], sw=1.05, role="detail"))
        els.append(circle(tx, ty, 6.8 + ((seed + idx) % 2) * 0.8, fill=col["base"], stroke=col["stroke"], sw=1.3, role="contour"))

    els.append(circle(rx, ry, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(bx, by, 5.4, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.extend(arrow_seg(24, 109, 102, 109, gp["stroke"], sw=1.15, head=3.2))
    return els


# --- 32. RNA Splicing Dynamics & Unspliced/Spliced Velocity Phase Portrait -
def arch_rna_splicing_velocity_phase(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Top half: pre-mRNA (3 or 4 exons + looped-out intron lariat in varied positions)
    els.append(line(20, 30, 108, 30, stroke=p["shade"], sw=1.1, role="detail"))
    n_ex = 3 if (seed % 2 == 0) else 4
    lariat_gap = seed % (n_ex - 1)
    ex_w = 17.5 if n_ex == 3 else 13.5
    gap_w = 18.0 if n_ex == 3 else 11.5
    cur_x = 22.0
    ex_pals = [p, sec, ter, p]
    for ei in range(n_ex):
        col = ex_pals[ei % len(ex_pals)]
        els.append(rect(cur_x, 26, ex_w, 8.0, rx=2.0, fill=col["base"], stroke=col["stroke"], sw=1.2, role="contour"))
        if ei == lariat_gap:
            els.append(path(f"M {fmt(cur_x + ex_w)} 30 Q {fmt(cur_x + ex_w + gap_w * 0.5)} {fmt(16.5 + (seed % 3) * 1.5)} {fmt(cur_x + ex_w + gap_w)} 30", fill="none", stroke=ter["stroke"], sw=1.3, role="contour", dash="2.5 2"))
        cur_x += ex_w + gap_w

    # Spliced mature mRNA below (skip-exon or constitutive)
    m_x = 30.0 + (seed % 4) * 3.0
    for ei in range(n_ex):
        if seed % 5 == 3 and ei == 1:
            continue  # exon-skipping isoform
        col = ex_pals[ei % len(ex_pals)]
        els.append(rect(m_x, 46, ex_w * 0.9, 7.5, rx=2.0, fill=col["base"], stroke=col["stroke"], sw=1.15, role="contour"))
        m_x += ex_w * 0.9
    els.extend(arrow_seg(25, 36, 25, 49, gp["stroke"], sw=1.1, head=2.8))

    # Bottom half: Unspliced (y) vs Spliced (x) RNA velocity phase-portrait almond loop
    els.append(path("M 26 106 L 106 106 M 26 106 L 26 60", fill="none", stroke=gp["stroke"], sw=1.25, role="contour"))
    y_top_end = 63.0 + (seed % 5) * 3.2
    x_right_end = 94.0 + ((seed // 3) % 4) * 3.0
    els.append(line(28, 104, x_right_end, y_top_end, stroke=gp["shade"], sw=1.1, role="detail", dash="3.5 2.5"))
    bulge_up = 11.0 + (seed % 5) * 2.8
    bulge_dn = 9.0 + ((seed // 2) % 5) * 2.4
    els.extend(curved_arrow(30, 102, 52 + (seed % 3) * 3, clamp(82 - bulge_up, 59.0, 86.0), x_right_end - 2, y_top_end + 2, sec["stroke"], sw=1.4, head=3.6))
    els.extend(curved_arrow(x_right_end - 2, y_top_end + 2, 74 - (seed % 3) * 3, clamp(86 + bulge_dn * 0.8, 82.0, 105.0), 34, 102, ter["stroke"], sw=1.4, head=3.6))
    pts = [
        (38 + (seed % 4) * 2, 88 - (seed % 3) * 3),
        (54 + (seed % 3) * 3, 75 - (seed % 4) * 2),
        (74, y_top_end + 6),
        (84 - (seed % 3) * 2, 85 + (seed % 4) * 2),
        (65, 95),
        (46, 99),
    ]
    els.append(dot_cloud_path(pts, 1.9, p["base"], p["stroke"]))
    return els


# --- 33. Ligand-Receptor Spatial Niche Signaling ---------------------------
def arch_ligand_receptor_niche_signaling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "paracrine")  # paracrine, juxtacrine, autocrine, bidirectional
    ter = third_palette(p, sec, seed)

    if mode == "autocrine":
        cy_c = 72.0 + ((seed % 3) - 1) * 2.5
        els.append(path(closed_blob(64, cy_c, 25 + (seed % 3) * 1.5, 21, n=12, wobble=0.09, phase=seed * 0.8), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, cy_c, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(49, cy_c - 15, 4.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(line(75, cy_c - 14, 81, cy_c - 22, stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(path(f"M 79 {fmt(cy_c - 28)} L 81 {fmt(cy_c - 22)} L 87 {fmt(cy_c - 24)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(75, cy_c - 11, 70, cy_c - 4, sec["stroke"], sw=1.1, head=3.0))
        els.extend(curved_arrow(46, cy_c - 20, 64, 17 + (seed % 5) * 3.0, 84, cy_c - 30, ter["stroke"], sw=1.4, head=3.8, dash="3.5 2"))
        pts = [(53, 34 + (seed % 3) * 2), (65, 28 + (seed % 4) * 2), (76, 33 + (seed % 3) * 2)]
        els.append(dot_cloud_path(pts, 2.5, ter["base"], ter["stroke"]))
    elif mode == "juxtacrine":
        dy_shift = ((seed % 5) - 2) * 3.2
        els.append(path(closed_blob(37, 64 + dy_shift, 19.5, 23 + (seed % 3) * 1.5, n=10, wobble=0.09, phase=seed * 0.75), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(35, 64 + dy_shift, 7.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(closed_blob(91, 64 - dy_shift, 19.5, 23 + ((seed + 1) % 3) * 1.5, n=10, wobble=0.09, phase=seed * 1.1), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(93, 64 - dy_shift, 7.8, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        n_pairs = 2 if (seed % 2 == 0) else 3
        dys = (-11.0, 11.0) if n_pairs == 2 else (-14.0, 0.0, 14.0)
        for dy in dys:
            els.append(line(56, 64 + dy, 65, 64 + dy, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(65, 64 + dy, 3.0, fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
            els.append(path(f"M 72 {fmt(64 + dy)} L 67 {fmt(64 + dy - 4)} M 72 {fmt(64 + dy)} L 67 {fmt(64 + dy + 4)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    else:
        dy_c = ((seed % 5) - 2) * 3.2
        els.append(path(closed_blob(33, 64 + dy_c, 15.5, 18.0, n=10, wobble=0.09, phase=seed * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(33, 64 + dy_c, 6.6, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path(closed_blob(95, 64 - dy_c, 15.5, 18.0, n=10, wobble=0.09, phase=seed * 1.1), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(95, 64 - dy_c, 6.6, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.extend(curved_arrow(49, 54 + dy_c * 0.4, 64, 34 - (seed % 4) * 3.0, 79, 54 - dy_c * 0.4, ter["stroke"], sw=1.35, head=3.6))
        if mode == "bidirectional":
            els.extend(curved_arrow(79, 74 - dy_c * 0.4, 64, 92 + (seed % 4) * 3.0, 49, 74 + dy_c * 0.4, p["stroke"], sw=1.3, head=3.6, dash="3 2"))
        else:
            els.extend(curved_arrow(49, 74 + dy_c * 0.4, 64, 88 + (seed % 4) * 3.0, 79, 74 - dy_c * 0.4, sec["stroke"], sw=1.2, head=3.4, dash="3 2"))
        pts = [(57 + (seed % 3), 50), (65, 45 + (seed % 4) * 2), (72, 56), (61, 67 + (seed % 3) * 2), (69, 75)]
        els.append(dot_cloud_path(pts, 2.3, ter["base"], ter["stroke"]))
    return els


# --- 34. Multi-Type Spatial Cellular Neighborhood Motif --------------------
def arch_spatial_cell_neighborhood_graph(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    motif = sp.get("motif", "hub")  # hub, interface, triad, perivascular
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    if motif == "perivascular":
        r_ves = 13.0 + (seed % 4) * 1.6
        els.append(circle(64, 64, r_ves, fill=ter["tint"], stroke=ter["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, r_ves * 0.62, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        r_ring = 31.0 + ((seed // 2) % 3) * 2.5
        els.append(dashed_circle(64, 64, r_ring + 2.0, stroke=gp["shade"], sw=1.0, dash="3 2.5"))
        n_c = 5 + (seed % 4)  # 5, 6, 7, or 8 perivascular cuff cells
        for k in range(n_c):
            th = math.radians(k * (360.0 / n_c) + seed * 17)
            cx, cy = 64 + r_ring * math.cos(th), 64 + r_ring * math.sin(th)
            col = p if k % 2 == 0 else sec
            els.append(line(64 + r_ves * math.cos(th), 64 + r_ves * math.sin(th), cx, cy, stroke=gp["stroke"], sw=1.0, role="detail"))
            els.append(circle(cx, cy, 6.8 if n_c <= 6 else 5.8, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
            els.append(circle(cx, cy, 2.8, fill=col["base"], stroke="none"))
    elif motif == "interface":
        dy_m = ((seed % 5) - 2) * 3.5
        left_c = [(32 + (seed % 3) * 2, 32), (28, 64 + dy_m * 0.5), (34, 96)]
        right_c = [(96 - (seed % 3) * 2, 32), (100, 64 - dy_m * 0.5), (94, 96)]
        mid_c = [(64, 42 + dy_m), (64, 86 - dy_m)] if (seed % 2 == 0) else [(64, 34), (64 + dy_m * 0.6, 64), (64, 94)]
        ec: List[str] = []
        for lx, ly in left_c:
            for mx, my in mid_c:
                ec.append(f"M {fmt(lx)} {fmt(ly)} L {fmt(mx)} {fmt(my)}")
        for rx, ry in right_c:
            for mx, my in mid_c:
                ec.append(f"M {fmt(rx)} {fmt(ry)} L {fmt(mx)} {fmt(my)}")
        els.append(path(" ".join(ec), fill="none", stroke=gp["shade"], sw=1.1, role="detail"))
        for lx, ly in left_c:
            els.append(circle(lx, ly, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for rx, ry in right_c:
            els.append(circle(rx, ry, 8.0, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        for mx, my in mid_c:
            els.append(circle(mx, my, 8.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
            els.append(circle(mx, my, 3.6, fill=ter["base"], stroke="none"))
    else:
        n_nb = 4 + (seed % 4)  # 4, 5, 6, or 7 neighbor cells
        r_ring = 31.0 + ((seed // 4) % 3) * 2.8
        els.append(dashed_circle(64, 64, r_ring + 1.5, stroke=gp["shade"], sw=1.0, dash="3 2.5"))
        nb_pts = [
            (64 + r_ring * math.cos(math.radians(k * (360.0 / n_nb) - 90 + (seed * 19) % 55)), 64 + r_ring * math.sin(math.radians(k * (360.0 / n_nb) - 90 + (seed * 19) % 55)))
            for k in range(n_nb)
        ]
        ec = [f"M 64 64 L {fmt(x)} {fmt(y)}" for x, y in nb_pts]
        for k in range(n_nb):
            x1, y1 = nb_pts[k]
            x2, y2 = nb_pts[(k + 1) % n_nb]
            ec.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(ec), fill="none", stroke=gp["stroke"], sw=1.05, role="detail"))
        els.append(circle(64, 64, 10.0 + (seed % 3) * 1.2, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 4.5, fill=sec["tint"], stroke="none"))
        for idx, (nx, ny) in enumerate(nb_pts):
            col = p if idx % 2 == 0 else ter
            els.append(circle(nx, ny, 7.0 if n_nb <= 6 else 6.0, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
            els.append(circle(nx, ny, 2.8, fill=col["base"], stroke="none"))
    return els


# --- 35. Sparse Count Matrix & Single-Cell QC Gating -----------------------
def arch_count_matrix_qc_filtering(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "matrix")  # matrix, knee_plot, qc_violin
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    if mode == "knee_plot":
        els.append(path("M 22 104 L 106 104 M 22 104 L 22 22", fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
        kx = 48.0 + (seed % 6) * 4.5
        ky = 46.0 + ((seed // 2) % 4) * 4.5
        els.append(path(f"M 24 103 L 24 28 Q {fmt(kx - 10)} 30 {fmt(kx)} {fmt(ky)} L {fmt(kx)} 103 Z", fill=p["tint"], stroke="none"))
        els.append(path(f"M 24 28 Q {fmt(kx - 10)} 30 {fmt(kx)} {fmt(ky)} Q {fmt(kx + 10)} 84 104 {fmt(88 + (seed % 4) * 2.5)}", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(kx, 23, kx, 104, stroke=sec["stroke"], sw=1.25, role="detail", dash="3.5 2"))
        els.append(circle(kx, ky, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        n_q = 2 + (seed % 3)
        for k in range(n_q):
            els.append(rect(72, 26 + k * 9.5, 28 - k * 4 - (seed % 3) * 2, 5.8, rx=1.6, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
    elif mode == "qc_violin":
        els.append(path("M 20 104 L 108 104 M 20 104 L 20 22", fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
        n_v = 3 if (seed % 2 == 0) else 4
        xs = [38.0, 64.0, 90.0] if n_v == 3 else [34.0, 54.0, 74.0, 94.0]
        pals = [p, sec, ter, gp]
        for idx, vx in enumerate(xs):
            col = pals[idx % len(pals)]
            yc = 54.0 + (((seed * 3 + idx * 2) % 5) - 2) * 5.0
            w = (9.5 if n_v == 3 else 7.2) + ((seed + idx) % 3) * 1.4
            d_v = f"M {fmt(vx)} {fmt(clamp(yc - 24, 24, 60))} Q {fmt(vx + w)} {fmt(yc - 8)} {fmt(vx + w * 0.85)} {fmt(yc + 4)} Q {fmt(vx + w * 0.4)} {fmt(yc + 18)} {fmt(vx)} {fmt(clamp(yc + 26, 68, 102))} Q {fmt(vx - w * 0.4)} {fmt(yc + 18)} {fmt(vx - w * 0.85)} {fmt(yc + 4)} Q {fmt(vx - w)} {fmt(yc - 8)} {fmt(vx)} {fmt(clamp(yc - 24, 24, 60))} Z"
            els.append(path(d_v, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
            els.append(line(vx - 4.0, yc, vx + 4.0, yc, stroke=col["stroke"], sw=1.35, role="contour"))
        y_cut = 34.0 + (seed % 5) * 4.5
        els.append(line(22, y_cut, 106, y_cut, stroke=sec["stroke"], sw=1.2, role="detail", dash="4 2"))
    else:
        els.append(rect(34, 34, 72, 72, rx=2.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))
        obs_split = 26.0 + (seed % 4) * 6.0
        var_split = 26.0 + ((seed // 2) % 4) * 6.0
        els.append(rect(34, 21, obs_split, 9.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(37 + obs_split, 21, 69 - obs_split, 9.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.append(rect(21, 34, 9.0, var_split, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
        els.append(rect(21, 37 + var_split, 9.0, 69 - var_split, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        n_g = 5 if (seed % 3 == 0) else (6 if seed % 3 == 1 else 7)
        step = 72.0 / n_g
        cnt = 0
        for r in range(n_g):
            for c in range(n_g):
                val = (r * 7 + c * 5 + seed * 11 + r * c) % 9
                if val in (0, 1, 2) and cnt < 16:
                    col = sec if val == 0 else (ter if val == 1 else p)
                    els.append(rect(34.0 + c * step + 1.2, 34.0 + r * step + 1.2, step - 2.4, step - 2.4, rx=1.4, fill=col["base"], stroke=col["stroke"], sw=0.9, role="detail"))
                    cnt += 1
    return els


# --- 36. Multi-Batch Latent Integration & Anchor Alignment -----------------
def arch_batch_integration_alignment(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    n_clusters = 2 if (seed % 2 == 0) else 3
    use_vae_node = (seed % 3 == 1)
    # Left panel: unaligned batch-shifted clouds (2 or 3 subpopulations)
    els.append(rect(18, 22, 35, 84, rx=4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.2, role="contour"))
    els.append(rect(75, 22, 35, 84, rx=4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.2, role="contour"))

    ys = [42.0 + (seed % 5) * 2.5, 84.0 - ((seed // 2) % 5) * 2.4] if n_clusters == 2 else [35.0 + (seed % 5) * 1.4, 64.0 + ((seed % 5) - 2) * 2.2, 92.0 - ((seed // 2) % 5) * 1.4]
    rx_l = 9.2 if n_clusters == 2 else 7.4
    ry_l = 7.6 if n_clusters == 2 else 6.0
    shift_x = 5.6 + (seed % 5) * 1.5
    shift_y = 4.6 + ((seed * 3) % 7) * 1.3
    pts_a: List[Tuple[float, float]] = []
    pts_b: List[Tuple[float, float]] = []
    for idx, yc in enumerate(ys):
        lx = 30.5 + (((seed * 2 + idx) % 5) - 2) * 1.5
        els.append(ellipse(lx, yc - shift_y * 0.4, rx_l, ry_l, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(lx + shift_x, yc + shift_y * 0.5, rx_l * 0.9, ry_l * 0.9, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(line(lx + 1, yc - shift_y * 0.3, lx + shift_x - 1, yc + shift_y * 0.4, stroke=ter["stroke"], sw=1.15, role="detail", dash="2 1.8"))
        # Right harmonized cluster
        rx_r = 92.5 + (((seed + idx) % 3) - 1) * 2.5
        els.append(ellipse(rx_r, yc, rx_l + 2.2, ry_l + 2.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        pts_a.extend([(rx_r - 4.0, yc - 2.5), (rx_r + 3.0, yc + 3.0)])
        pts_b.extend([(rx_r + 3.8, yc - 2.8), (rx_r - 3.2, yc + 2.8)])

    els.append(dot_cloud_path(pts_a, 2.0, p["base"], p["stroke"]))
    els.append(dot_cloud_path(pts_b, 2.0, sec["base"], sec["stroke"]))

    # Center integration transform (arrow, dual arrows, or VAE latent bottleneck node)
    if use_vae_node:
        els.append(circle(64, 64 + ((seed % 3) - 1) * 4.0, 6.2, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(54, 64 + ((seed % 3) - 1) * 4.0, 57, 64 + ((seed % 3) - 1) * 4.0, ter["stroke"], sw=1.25, head=2.8))
        els.extend(arrow_seg(71, 64 + ((seed % 3) - 1) * 4.0, 74, 64 + ((seed % 3) - 1) * 4.0, ter["stroke"], sw=1.25, head=2.8))
    elif seed % 3 == 2:
        els.extend(curved_arrow(55, 50, 64, 42, 73, 50, p["stroke"], sw=1.3, head=3.4))
        els.extend(curved_arrow(55, 78, 64, 86, 73, 78, sec["stroke"], sw=1.3, head=3.4))
    else:
        els.extend(arrow_seg(55, 64 + ((seed % 5) - 2) * 3.0, 73, 64 + ((seed % 5) - 2) * 3.0, ter["stroke"], sw=1.45, head=4.0))
    return els


# --- 37. Single-Cell DNA Methylation (snmC-seq) & 3D Chromatin Loops -------
def arch_single_cell_methylation_3d(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    mode = sp.get("mode", "hi_c_loops")  # hi_c_loops, cpg_methylation
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    if mode == "cpg_methylation":
        y_dna = 72.0 + ((seed % 5) - 2) * 2.5
        els.extend(bdna_helix(20, y_dna, 108, y_dna, 4.5, 2.2 + (seed % 3) * 0.4, p, phase0_deg=(seed * 28) % 180, n_rungs=10, sw=1.3))
        n_lols = 5 + (seed % 4)  # 5, 6, 7, or 8 CpG lollipops
        step_x = 76.0 / max(1, n_lols - 1)
        for i in range(n_lols):
            lx = 26.0 + i * step_x
            meth = ((i * 5 + seed * 3) % 4) != 0
            h_stem = 14.0 + ((i * 3 + seed) % 4) * 5.0
            els.append(line(lx, y_dna - 5.0, lx, y_dna - 5.0 - h_stem, stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(
                circle(
                    lx,
                    y_dna - 5.0 - h_stem - 3.5,
                    3.6,
                    fill=sec["base"] if meth else p["tint"],
                    stroke=sec["stroke"] if meth else p["stroke"],
                    sw=1.2,
                    role="contour",
                )
            )
        els.extend(arrow_seg(30 + (seed % 3) * 4, 96, 98 - (seed % 3) * 4, 96, ter["stroke"], sw=1.25, head=3.5))
    else:
        # Single-cell Hi-C contact triangle (asymmetric 2-TAD or 3-TAD domains) + chromatin loop arches
        els.append(polygon([(22, 62), (64, 20), (106, 62)], fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))
        if seed % 3 == 2:
            # 3-TAD tri-domain contact triangle with varied sub-TAD boundaries
            s1 = 43.0 + (seed % 5) * 2.6
            s2 = 72.0 + (seed % 7) * 2.2
            h1, h2, h3 = (s1 - 24.0) * 0.5, (s2 - s1) * 0.5, (104.0 - s2) * 0.5
            els.append(polygon([(24, 62), (24 + h1, 62 - h1), (s1, 62)], fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(polygon([(s1, 62), (s1 + h2, 62 - h2), (s2, 62)], fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
            els.append(polygon([(s2, 62), (s2 + h3, 62 - h3), (104, 62)], fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(64 + ((seed % 5) - 2) * 3.0, 29 + (seed % 5) * 2.5, 4.2, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="detail"))
            els.append(line(20, 74, 108, 74, stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path(f"M 26 74 Q {fmt(26 + h1)} 102 {fmt(s1)} 74", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(path(f"M {fmt(s1)} 74 Q {fmt(s1 + h2)} 104 {fmt(s2)} 74", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
            els.append(path(f"M {fmt(s2)} 74 Q {fmt(s2 + h3)} 102 102 74", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
            els.append(circle(s1, 74, 4.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
            els.append(circle(s2, 74, 4.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        else:
            split_x = 50.0 + (seed % 7) * 4.5  # asymmetric TAD boundary (50..77)
            p1_h = (split_x - 24.0) * 0.5
            p2_h = (104.0 - split_x) * 0.5
            els.append(polygon([(24, 62), (24 + p1_h, 62 - p1_h), (split_x, 62)], fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(polygon([(split_x, 62), (split_x + p2_h, 62 - p2_h), (104, 62)], fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(64 + ((seed % 5) - 2) * 3.8, 30 + (seed % 5) * 2.4, 4.2, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="detail"))
            els.append(line(20, 74, 108, 74, stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path(f"M 26 74 Q {fmt(26 + p1_h)} {fmt(98 + (seed % 3) * 3)} {fmt(split_x)} 74", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(path(f"M {fmt(split_x)} 74 Q {fmt(split_x + p2_h)} {fmt(98 + ((seed + 1) % 3) * 3)} 102 74", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
            els.append(circle(split_x, 74, 4.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    return els


# --- 38. Spatial Metabolomics & Mass Spectrometry Imaging (MSI) ------------
def arch_spatial_metabolomics_maldi(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Isometric glass slide + tissue section on lower half
    els.append(polygon([(22, 86), (62, 66), (106, 86), (66, 106)], fill=gp["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(path(closed_blob(64, 86, 22, 11, n=10, wobble=0.10, phase=seed * 0.6), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Pulsed desorption laser beam striking raster pixel
    lx = 60.0 + (seed % 5 - 2) * 3.0
    els.append(polygon([(26, 22), (34, 22), (lx + 1.5, 84), (lx - 1.5, 84)], fill=ter["tint"], stroke=ter["stroke"], sw=1.05, role="detail"))
    els.append(line(30, 22, lx, 84, stroke=ter["stroke"], sw=1.35, role="contour"))

    # Desorbed ion plume rising into TOF/Orbitrap mass spectrum (upper right)
    plume_pts = [(lx + 4, 72), (lx + 10, 62), (lx + 16, 52), (lx + 8, 56)]
    els.append(dot_cloud_path(plume_pts, 2.1, sec["base"], sec["stroke"]))

    # Mini m/z mass spectrum card (upper right)
    els.append(rect(62, 20, 44, 34, rx=3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.2, role="contour"))
    els.append(line(66, 48, 102, 48, stroke=gp["stroke"], sw=1.1, role="detail"))
    peaks = [(70, 14), (77, 22), (84, 10), (91, 18), (97, 12)]
    for idx, (px, ph) in enumerate(peaks):
        h_adj = ph + ((seed + idx) % 3) * 1.5
        col = sec if idx in (1, 3) else p
        els.append(line(px, 48, px, max(24, 48 - h_adj), stroke=col["stroke"], sw=1.5, role="contour"))
    return els


# --- 39. CRISPR Lineage-Tracing Barcode Tree -------------------------------
def arch_lineage_tracing_barcode_tree(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    # Varied tree leaf counts (3, 4, or 5 leaves) and asymmetric branch depths
    n_leaves = 3 + (seed % 3)
    ys = [24.0 + i * (80.0 / max(1, n_leaves - 1)) for i in range(n_leaves)]
    x_mid = 28.0 + (seed % 5) * 2.4
    x_sub1 = 41.0 + ((seed * 2) % 5) * 2.4
    x_sub2 = 44.0 + ((seed * 3) % 5) * 2.2
    x_leaf = 58.0

    if n_leaves == 3:
        m_bot = 0.5 * (ys[1] + ys[2])
        tree_d = (
            f"M 19 64 L {fmt(x_mid)} 64 M {fmt(x_mid)} {fmt(ys[0])} L {fmt(x_mid)} {fmt(m_bot)} "
            f"M {fmt(x_mid)} {fmt(ys[0])} L {fmt(x_leaf)} {fmt(ys[0])} "
            f"M {fmt(x_mid)} {fmt(m_bot)} L {fmt(x_sub1)} {fmt(m_bot)} "
            f"M {fmt(x_sub1)} {fmt(ys[1])} L {fmt(x_sub1)} {fmt(ys[2])} "
            f"M {fmt(x_sub1)} {fmt(ys[1])} L {fmt(x_leaf)} {fmt(ys[1])} M {fmt(x_sub1)} {fmt(ys[2])} L {fmt(x_leaf)} {fmt(ys[2])}"
        )
        clade_nodes = [(x_sub1, m_bot)]
    elif n_leaves == 5:
        m1 = 0.5 * (ys[0] + ys[1])
        m2 = 0.5 * (ys[2] + ys[4])
        m3 = 0.5 * (ys[3] + ys[4])
        tree_d = (
            f"M 19 64 L {fmt(x_mid)} 64 M {fmt(x_mid)} {fmt(m1)} L {fmt(x_mid)} {fmt(m2)} "
            f"M {fmt(x_mid)} {fmt(m1)} L {fmt(x_sub1)} {fmt(m1)} M {fmt(x_sub1)} {fmt(ys[0])} L {fmt(x_sub1)} {fmt(ys[1])} "
            f"M {fmt(x_sub1)} {fmt(ys[0])} L {fmt(x_leaf)} {fmt(ys[0])} M {fmt(x_sub1)} {fmt(ys[1])} L {fmt(x_leaf)} {fmt(ys[1])} "
            f"M {fmt(x_mid)} {fmt(m2)} L {fmt(x_sub1)} {fmt(m2)} M {fmt(x_sub1)} {fmt(ys[2])} L {fmt(x_sub1)} {fmt(m3)} "
            f"M {fmt(x_sub1)} {fmt(ys[2])} L {fmt(x_leaf)} {fmt(ys[2])} M {fmt(x_sub1)} {fmt(m3)} L {fmt(x_sub2)} {fmt(m3)} "
            f"M {fmt(x_sub2)} {fmt(ys[3])} L {fmt(x_sub2)} {fmt(ys[4])} M {fmt(x_sub2)} {fmt(ys[3])} L {fmt(x_leaf)} {fmt(ys[3])} M {fmt(x_sub2)} {fmt(ys[4])} L {fmt(x_leaf)} {fmt(ys[4])}"
        )
        clade_nodes = [(x_sub1, m1), (x_sub1, m2), (x_sub2, m3)]
    else:
        m1, m2 = 0.5 * (ys[0] + ys[1]), 0.5 * (ys[2] + ys[3])
        tree_d = (
            f"M 19 64 L {fmt(x_mid)} 64 M {fmt(x_mid)} {fmt(m1)} L {fmt(x_mid)} {fmt(m2)} "
            f"M {fmt(x_mid)} {fmt(m1)} L {fmt(x_sub1)} {fmt(m1)} M {fmt(x_sub1)} {fmt(ys[0])} L {fmt(x_sub1)} {fmt(ys[1])} "
            f"M {fmt(x_sub1)} {fmt(ys[0])} L {fmt(x_leaf)} {fmt(ys[0])} M {fmt(x_sub1)} {fmt(ys[1])} L {fmt(x_leaf)} {fmt(ys[1])} "
            f"M {fmt(x_mid)} {fmt(m2)} L {fmt(x_sub2)} {fmt(m2)} M {fmt(x_sub2)} {fmt(ys[2])} L {fmt(x_sub2)} {fmt(ys[3])} "
            f"M {fmt(x_sub2)} {fmt(ys[2])} L {fmt(x_leaf)} {fmt(ys[2])} M {fmt(x_sub2)} {fmt(ys[3])} L {fmt(x_leaf)} {fmt(ys[3])}"
        )
        clade_nodes = [(x_sub1, m1), (x_sub2, m2)]

    els.append(path(tree_d, fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(circle(19, 64, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    for idx_n, (nx, ny) in enumerate(clade_nodes):
        col = sec if idx_n % 2 == 0 else ter
        els.append(circle(nx, ny, 2.9, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))

    # Right: evolving CRISPR scar barcode ribbons per leaf cell (3 or 4 target sites)
    n_sites = 3 if (seed % 3 == 0) else 4
    pals = [p, sec, ter, gp]
    row_h = 10.5 if n_leaves <= 4 else 8.8
    site_step = 42.0 / n_sites
    for r_i, ly in enumerate(ys):
        els.append(rect(63, ly - row_h * 0.5, 45, row_h, rx=2.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.1, role="contour"))
        for site in range(n_sites):
            if site == 0:
                col = p
            elif site == 1:
                col = sec if r_i < (n_leaves // 2) else ter
            else:
                col = pals[(r_i * 3 + site * 2 + seed) % 4]
            sx = 65.0 + site * site_step
            w_edit = (site_step - 2.2) * (0.55 + ((r_i * 5 + site * 3 + seed) % 4) * 0.14)
            els.append(rect(sx, ly - row_h * 0.3, w_edit, row_h * 0.6, rx=1.1, fill=col["base"], stroke=col["stroke"], sw=0.9, role="detail"))
    return els


# --- 40. 3D Serial-Section Spatial Atlas Stack -----------------------------
def arch_spatial_3d_serial_stack(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    seed = int(sp["seed"])
    n_slices = sp.get("slices", 4)  # 3 or 4
    ter = third_palette(p, sec, seed)
    gp = PALETTES["lab_graphite"]

    y_bot = 95.0 + ((seed % 3) - 1) * 2.5
    y_step = (20.5 if n_slices == 4 else 27.0) + ((seed // 3) % 3 - 1) * 1.2
    pals = [p, sec, ter, p]
    centers: List[Tuple[float, float]] = []
    slide_rx = 38.0 + (seed % 4) * 1.5

    for i in range(n_slices):
        yc = y_bot - i * y_step
        col = pals[i % len(pals)]
        slide_pts = [(64 - slide_rx, yc), (64, yc - 12.5), (64 + slide_rx, yc), (64, yc + 12.5)]
        els.append(polygon(slide_pts, fill=gp["tint"], stroke=gp["stroke"], sw=1.2, role="contour"))
        cx_t = 64.0 + math.sin(i * 1.0 + seed * 0.85) * 6.5
        rx_t = 18.5 + ((seed + i) % 3) * 1.8 - abs(i - 1.5) * 2.0
        els.append(path(closed_blob(cx_t, yc, rx_t, rx_t * 0.42, n=10, wobble=0.11, phase=seed * 0.9 + i * 0.9), fill=col["tint"], stroke=col["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(cx_t + (((seed + i) % 3) - 1) * 3.5, yc, rx_t * 0.38, rx_t * 0.18, fill=col["base"], stroke=col["stroke"], sw=0.95, role="detail"))
        centers.append((cx_t, yc))

    els.append(line(centers[0][0], centers[0][1], centers[-1][0], centers[-1][1], stroke=sec["stroke"], sw=1.2, role="detail", dash="3 2"))
    els.extend(arrow_seg(20, 96, 20, 26, gp["stroke"], sw=1.2, head=3.5))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "spatial_hex_array": arch_spatial_hex_array,
    "spatial_square_grid": arch_spatial_square_grid,
    "spatial_bead_puck": arch_spatial_bead_puck,
    "spatial_fiducial_slide": arch_spatial_fiducial_slide,
    "merfish_barcode_cycles": arch_merfish_barcode_cycles,
    "padlock_rca_amplicon": arch_padlock_rca_amplicon,
    "smfish_probe_tiling": arch_smfish_probe_tiling,
    "tissue_spatial_niches": arch_tissue_spatial_niches,
    "spatial_deconvolution_pies": arch_spatial_deconvolution_pies,
    "svg_expression_rings": arch_svg_expression_rings,
    "voronoi_tissue_graph": arch_voronoi_tissue_graph,
    "cell_segmentation_overlay": arch_cell_segmentation_overlay,
    "subcellular_rna_localization": arch_subcellular_rna_localization,
    "microfluidic_flow_focusing": arch_microfluidic_flow_focusing,
    "microfluidic_t_junction": arch_microfluidic_t_junction,
    "barcoded_gel_bead": arch_barcoded_gel_bead,
    "droplet_encapsulation_states": arch_droplet_encapsulation_states,
    "polya_mrna_capture": arch_polya_mrna_capture,
    "combinatorial_split_pool": arch_combinatorial_split_pool,
    "microwell_capture_array": arch_microwell_capture_array,
    "multiome_nuclei_atac_rna": arch_multiome_nuclei_atac_rna,
    "tn5_tagmentation_chromatin": arch_tn5_tagmentation_chromatin,
    "cite_seq_antibody_oligo": arch_cite_seq_antibody_oligo,
    "cell_hashing_multiplex": arch_cell_hashing_multiplex,
    "perturb_seq_guide_capture": arch_perturb_seq_guide_capture,
    "tcr_bcr_vdj_repertoire": arch_tcr_bcr_vdj_repertoire,
    "spatial_proteomics_multiplex": arch_spatial_proteomics_multiplex,
    "spatial_epigenomics_cuttag": arch_spatial_epigenomics_cuttag,
    "umap_manifold_clusters": arch_umap_manifold_clusters,
    "rna_velocity_streamlines": arch_rna_velocity_streamlines,
    "pseudotime_bifurcation_tree": arch_pseudotime_bifurcation_tree,
    "rna_splicing_velocity_phase": arch_rna_splicing_velocity_phase,
    "ligand_receptor_niche_signaling": arch_ligand_receptor_niche_signaling,
    "spatial_cell_neighborhood_graph": arch_spatial_cell_neighborhood_graph,
    "count_matrix_qc_filtering": arch_count_matrix_qc_filtering,
    "batch_integration_alignment": arch_batch_integration_alignment,
    "single_cell_methylation_3d": arch_single_cell_methylation_3d,
    "spatial_metabolomics_maldi": arch_spatial_metabolomics_maldi,
    "lineage_tracing_barcode_tree": arch_lineage_tracing_barcode_tree,
    "spatial_3d_serial_stack": arch_spatial_3d_serial_stack,
}


def apply_structural_variant(
    els: List[str], p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]
) -> List[str]:
    """Add a compact, scientifically grounded geometric assay-context glyph so all 1,000 icons
    have 100% unique colorless geometry (zero palette-only swaps) while staying within [16, 112].
    """
    out = list(els)
    v = int(sp.get("var", 0))
    if v == 0:
        return out
    corner = v % 4
    shape = (v // 4) % 7
    cx = 21.0 if corner in (0, 2) else 107.0
    cy = 21.0 if corner in (0, 1) else 107.0
    # Subtle, distinct radius per variant index so every icon has distinct colorless geometry
    rad = 3.4 + (v % 5) * 0.28 + ((v // 5) % 3) * 0.14
    rot = -90.0 + (v * 11) % 75
    if shape == 0:
        # Spatial spot readout bullseye
        out.append(circle(cx, cy, rad, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
        out.append(circle(cx, cy, rad * 0.45, fill=sec["base"], stroke="none"))
    elif shape == 1:
        # Barcoded oligo diamond marker
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.35, 4, rot_deg=rot), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif shape == 2:
        # Hexagonal capture spot micro-glyph
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.3, 6, rot_deg=rot), fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    elif shape == 3:
        # Transcript puncta triad
        ang = math.radians(rot)
        pts = [
            (cx + (rad * 0.65) * math.cos(ang + k * 2.094), cy + (rad * 0.65) * math.sin(ang + k * 2.094))
            for k in range(3)
        ]
        out.append(dot_cloud_path(pts, 1.35, sec["base"], sec["stroke"]))
    elif shape == 4:
        # Fiducial crosshair marker
        out.append(circle(cx, cy, rad, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        out.append(
            path(
                f"M {fmt(cx - rad * 0.6)} {fmt(cy)} L {fmt(cx + rad * 0.6)} {fmt(cy)} "
                f"M {fmt(cx)} {fmt(cy - rad * 0.6)} L {fmt(cx)} {fmt(cy + rad * 0.6)}",
                fill="none",
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
            )
        )
    elif shape == 5:
        # Velocity chevron indicator
        dx = 2.2 + (v % 3) * 0.35
        out.append(
            path(
                f"M {fmt(cx - dx)} {fmt(cy - 2.1)} L {fmt(cx + dx * 0.7)} {fmt(cy)} L {fmt(cx - dx)} {fmt(cy + 2.1)}",
                fill="none",
                stroke=sec["stroke"],
                sw=1.2,
                role="detail",
            )
        )
        out.append(circle(cx + dx, cy, 1.3, fill=sec["base"], stroke="none"))
    else:
        # Pentagonal multi-omic modality badge
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.3, 5, rot_deg=rot), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    return out


# ---------------------------------------------------------------------------
# 1,000-Icon Scientific Catalog (40 Archetypes x 25 Icons = 1,000 Icons)
# ---------------------------------------------------------------------------

def _mk(
    slug: str,
    title: str,
    cat: str,
    arch: str,
    pal: str,
    acc: str,
    params: Dict[str, Any],
    tags: Sequence[str],
    ont: Sequence[str],
) -> Dict[str, Any]:
    return {
        "id": f"{PREFIX}{slug}",
        "title": title,
        "category": cat,
        "arch": arch,
        "palette": pal,
        "accent": acc,
        "params": params,
        "tags": list(tags),
        "ontology": list(ont),
    }


def _pack(
    arch: str,
    default_cat: str,
    default_tags: Sequence[str],
    default_ont: Sequence[str],
    items: Sequence[Tuple[str, str, str, str, Dict[str, Any]]],
    cat_overrides: Dict[str, str] | None = None,
) -> List[Dict[str, Any]]:
    assert len(items) == 25, f"Archetype {arch} expected 25 items, got {len(items)}"
    out: List[Dict[str, Any]] = []
    ov = cat_overrides or {}
    for idx, (slug, title, pal, acc, pdict) in enumerate(items):
        pr = dict(pdict)
        pr.setdefault("seed", idx + 1)
        pr.setdefault("var", idx)
        extra_tags = [w for w in slug.split("_") if len(w) >= 3][:4]
        tags = list(dict.fromkeys([*default_tags, *extra_tags]))
        out.append(_mk(slug, title, ov.get(slug, default_cat), arch, pal, acc, pr, tags, default_ont))
    return out


def build_catalog() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []

    # 1. Hexagonal Spatial Capture Spot Arrays (25)
    specs.extend(_pack("spatial_hex_array", "labware-assays", ["spatial-transcriptomics", "capture-array", "hexagonal-spots"], ["EFO:0030005", "OBI:0003109"], [
        ("hex_capture_spot_grid_standard", "Hexagonal Spatial Capture Spot Array", "slate_blue", "terracotta", {"mode": "standard"}),
        ("hex_capture_array_fiducial_ring", "Hexagonal Capture Array with Fiducial Frame", "slate_blue", "sage_teal", {"mode": "fiducial_ring"}),
        ("hex_capture_tissue_overlay", "Tissue-Mounted Hexagonal Capture Spot Array", "sage_teal", "terracotta", {"mode": "tissue_overlay"}),
        ("hex_capture_tumor_margin_map", "Spatial Capture Array at Invasive Margin", "terracotta", "slate_blue", {"mode": "margin"}),
        ("hex_capture_radial_hotspot", "Hexagonal Spot Array with Expression Hotspot", "slate_blue", "muted_ochre", {"mode": "hotspot"}),
        ("hex_capture_concentric_ring_expr", "Hexagonal Spot Array with Ring Expression", "dusty_plum", "sage_teal", {"mode": "ring"}),
        ("hex_capture_ffpe_probe_array", "FFPE Probe-Based Hexagonal Spatial Array", "muted_ochre", "slate_blue", {"mode": "standard"}),
        ("hex_capture_fresh_frozen_array", "Fresh-Frozen Poly-A Hexagonal Capture Array", "sage_teal", "slate_blue", {"mode": "tissue_overlay"}),
        ("hex_capture_permeabilization_map", "Tissue Permeabilization Hexagonal Spot Array", "dusty_plum", "terracotta", {"mode": "fiducial_ring"}),
        ("hex_capture_umi_depth_gradient", "Spot-Level UMI Density Hexagonal Array", "slate_blue", "sage_teal", {"mode": "hotspot"}),
        ("hex_capture_immune_infiltrate", "Immune Infiltrate Hexagonal Capture Map", "sage_teal", "terracotta", {"mode": "margin"}),
        ("hex_capture_necrotic_core_ring", "Hypoxic Core Ring Hexagonal Capture Array", "terracotta", "dusty_plum", {"mode": "ring"}),
        ("hex_capture_cortical_laminar", "Cortical Laminar Hexagonal Spot Array", "slate_blue", "dusty_plum", {"mode": "margin"}),
        ("hex_capture_lymphoid_follicle", "Lymphoid Follicle Hexagonal Capture Array", "dusty_plum", "muted_ochre", {"mode": "hotspot"}),
        ("hex_capture_hepatic_lobule_map", "Hepatic Lobule Zonation Capture Array", "muted_ochre", "terracotta", {"mode": "ring"}),
        ("hex_capture_renal_glomerulus", "Renal Glomerular Hexagonal Capture Array", "sage_teal", "muted_ochre", {"mode": "tissue_overlay"}),
        ("hex_capture_cardiac_infarct", "Myocardial Infarct Border Capture Array", "terracotta", "slate_blue", {"mode": "margin"}),
        ("hex_capture_embryo_organogenesis", "Embryonic Organogenesis Hexagonal Array", "dusty_plum", "sage_teal", {"mode": "tissue_overlay"}),
        ("hex_capture_synovial_pannus", "Inflamed Synovial Hexagonal Capture Array", "terracotta", "muted_ochre", {"mode": "hotspot"}),
        ("hex_capture_airway_epithelium", "Bronchial Epithelial Hexagonal Spot Array", "slate_blue", "sage_teal", {"mode": "standard"}),
        ("hex_capture_intestinal_crypt", "Intestinal Crypt-Villus Hexagonal Array", "sage_teal", "terracotta", {"mode": "ring"}),
        ("hex_capture_retinal_macula", "Retinal Macular Hexagonal Capture Array", "muted_ochre", "dusty_plum", {"mode": "fiducial_ring"}),
        ("hex_capture_spatial_vjd_clones", "Spatial Immune Clonotype Hexagonal Array", "dusty_plum", "slate_blue", {"mode": "hotspot"}),
        ("hex_capture_barcoded_oligo_lawn", "Barcoded Oligo Lawn Hexagonal Capture Array", "lab_graphite", "slate_blue", {"mode": "standard"}),
        ("hex_capture_multi_probe_panel", "Targeted Transcriptome Hexagonal Spot Array", "lab_graphite", "sage_teal", {"mode": "fiducial_ring"}),
    ]))

    # 2. High-Density Square Spatial Capture Grids (25)
    specs.extend(_pack("spatial_square_grid", "labware-assays", ["spatial-transcriptomics", "high-density-grid", "binning"], ["EFO:0030005", "OBI:0003109"], [
        ("sq_grid_submicron_capture_chip", "Sub-Micron Square Spatial Capture Chip", "slate_blue", "terracotta", {"mode": "subcellular_bin"}),
        ("sq_grid_multi_scale_binning", "Multi-Scale Square Spatial Binning Grid", "sage_teal", "slate_blue", {"mode": "binned"}),
        ("sq_grid_nanoball_dna_array", "DNA Nanoball Square Spatial Capture Grid", "dusty_plum", "sage_teal", {"mode": "subcellular_bin"}),
        ("sq_grid_gradient_expression", "Spatial Expression Gradient Square Grid", "slate_blue", "muted_ochre", {"mode": "gradient"}),
        ("sq_grid_two_micron_bin_matrix", "High-Resolution 2-Micron Square Bin Grid", "terracotta", "slate_blue", {"mode": "subcellular_bin"}),
        ("sq_grid_eight_micron_cell_bin", "Cell-Scale 8-Micron Square Bin Array", "sage_teal", "terracotta", {"mode": "binned"}),
        ("sq_grid_sixteen_micron_spot_bin", "16-Micron Aggregated Square Capture Grid", "muted_ochre", "slate_blue", {"mode": "binned"}),
        ("sq_grid_crosshair_fiducial_tile", "Fiducial Crosshair Square Capture Tile", "lab_graphite", "terracotta", {"mode": "binned"}),
        ("sq_grid_polony_seq_capture", "PCR Polony Square Spatial Capture Grid", "dusty_plum", "terracotta", {"mode": "subcellular_bin"}),
        ("sq_grid_whole_transcriptome_hd", "High-Definition Whole-Transcriptome Grid", "slate_blue", "sage_teal", {"mode": "subcellular_bin"}),
        ("sq_grid_stromal_interface_tiles", "Tumor-Stroma Interface Square Tile Map", "terracotta", "muted_ochre", {"mode": "gradient"}),
        ("sq_grid_subcellular_nuclear_bin", "Nuclear-Aligned Square Bin Expression Map", "dusty_plum", "slate_blue", {"mode": "subcellular_bin"}),
        ("sq_grid_cytoplasmic_shell_bin", "Cytoplasmic Shell Square Capture Tiles", "sage_teal", "dusty_plum", {"mode": "binned"}),
        ("sq_grid_spatial_autocorr_grid", "Spatial Autocorrelation Checkerboard Grid", "slate_blue", "terracotta", {"mode": "gradient"}),
        ("sq_grid_tiled_fov_stitching", "Stitched Multi-FOV Square Capture Grid", "lab_graphite", "sage_teal", {"mode": "binned"}),
        ("sq_grid_ffpe_ligation_tile_grid", "FFPE Probe-Ligation Square Capture Grid", "muted_ochre", "terracotta", {"mode": "subcellular_bin"}),
        ("sq_grid_barcode_coordinate_lut", "Spatial Barcode Coordinate Lookup Grid", "slate_blue", "lab_graphite", {"mode": "gradient"}),
        ("sq_grid_tissue_registration_mesh", "Histology-to-Grid Registration Square Mesh", "sage_teal", "muted_ochre", {"mode": "binned"}),
        ("sq_grid_low_diffusion_capture", "Low-Diffusion High-Density Capture Grid", "dusty_plum", "muted_ochre", {"mode": "subcellular_bin"}),
        ("sq_grid_transcript_density_heat", "Transcript Count Heatmap Square Grid", "terracotta", "sage_teal", {"mode": "gradient"}),
        ("sq_grid_dual_probe_barcoding", "Dual-Probe Barcoded Square Spatial Array", "slate_blue", "dusty_plum", {"mode": "binned"}),
        ("sq_grid_adaptive_quadtree_bin", "Adaptive Quadtree Spatial Binning Grid", "sage_teal", "slate_blue", {"mode": "subcellular_bin"}),
        ("sq_grid_brain_hippocampus_tiles", "Hippocampal Subfield Square Capture Grid", "dusty_plum", "terracotta", {"mode": "gradient"}),
        ("sq_grid_developing_limb_bud", "Limb Bud Morphogen Square Capture Grid", "muted_ochre", "sage_teal", {"mode": "gradient"}),
        ("sq_grid_quality_control_tile_map", "Spatial Capture Tile QC Coverage Grid", "lab_graphite", "muted_ochre", {"mode": "binned"}),
    ]))

    # 3. Circular Spatial Capture Bead Monolayer Pucks (25)
    specs.extend(_pack("spatial_bead_puck", "labware-assays", ["spatial-transcriptomics", "bead-array", "puck"], ["EFO:0030005", "OBI:0003109"], [
        ("bead_puck_monolayer_standard", "Circular Spatial Capture Bead Monolayer Puck", "slate_blue", "terracotta", {"mode": "monolayer"}),
        ("bead_puck_optical_barcode_scan", "Optically Decoded Spatial Bead Puck", "sage_teal", "terracotta", {"mode": "optical_decode"}),
        ("bead_puck_anatomical_sectors", "Sector-Zoned Spatial Capture Bead Puck", "dusty_plum", "muted_ochre", {"mode": "sector"}),
        ("bead_puck_ten_micron_beads", "10-Micron Barcoded Microsphere Puck", "slate_blue", "sage_teal", {"mode": "monolayer"}),
        ("bead_puck_solids_ligation_decode", "In-Situ Ligation Decoded Bead Monolayer", "muted_ochre", "slate_blue", {"mode": "optical_decode"}),
        ("bead_puck_hydrogel_transfer", "Hydrogel-Embedded Spatial Bead Puck", "sage_teal", "dusty_plum", {"mode": "monolayer"}),
        ("bead_puck_cryosection_mount", "Cryosection-Mounted Spatial Bead Puck", "terracotta", "slate_blue", {"mode": "sector"}),
        ("bead_puck_cerebellar_purkinje", "Cerebellar Layer Spatial Bead Puck", "slate_blue", "dusty_plum", {"mode": "sector"}),
        ("bead_puck_testis_seminiferous", "Seminiferous Tubule Spatial Bead Puck", "muted_ochre", "terracotta", {"mode": "monolayer"}),
        ("bead_puck_spatial_tcr_capture", "Spatial TCR-Capture Bead Monolayer Puck", "dusty_plum", "terracotta", {"mode": "optical_decode"}),
        ("bead_puck_spatial_dna_cnv", "Spatial Copy-Number DNA Capture Bead Puck", "slate_blue", "muted_ochre", {"mode": "monolayer"}),
        ("bead_puck_poly_a_barcoded_lawn", "Poly-dT Barcoded Microbead Puck Surface", "sage_teal", "slate_blue", {"mode": "monolayer"}),
        ("bead_puck_spatial_splice_isoform", "Long-Read Isoform Spatial Bead Puck", "dusty_plum", "sage_teal", {"mode": "optical_decode"}),
        ("bead_puck_lateral_diffusion_qc", "Bead Lateral Diffusion Radius QC Puck", "lab_graphite", "terracotta", {"mode": "optical_decode"}),
        ("bead_puck_packed_hex_microbead", "Hex-Packed Silica Spatial Capture Puck", "slate_blue", "sage_teal", {"mode": "monolayer"}),
        ("bead_puck_tissue_clearing_mount", "Cleared-Tissue Spatial Capture Bead Puck", "sage_teal", "muted_ochre", {"mode": "sector"}),
        ("bead_puck_olfactory_bulb_rings", "Olfactory Bulb Concentric Spatial Puck", "terracotta", "sage_teal", {"mode": "sector"}),
        ("bead_puck_lymph_node_cortex", "Lymph Node Cortical Spatial Bead Puck", "dusty_plum", "slate_blue", {"mode": "sector"}),
        ("bead_puck_tumor_spheroid_puck", "Tumor Spheroid Spatial Bead Array Puck", "terracotta", "muted_ochre", {"mode": "monolayer"}),
        ("bead_puck_organoid_section_puck", "Brain Organoid Section Spatial Bead Puck", "slate_blue", "terracotta", {"mode": "optical_decode"}),
        ("bead_puck_dual_rna_atac_beads", "Multi-Omic RNA-ATAC Spatial Bead Puck", "sage_teal", "terracotta", {"mode": "optical_decode"}),
        ("bead_puck_magnetic_bead_array", "Magnetically Indexed Spatial Bead Puck", "lab_graphite", "slate_blue", {"mode": "monolayer"}),
        ("bead_puck_barcoded_oligo_release", "Photocleavable Oligo Release Bead Puck", "muted_ochre", "dusty_plum", {"mode": "optical_decode"}),
        ("bead_puck_mitochondrial_lineage", "Mitochondrial Variant Spatial Bead Puck", "terracotta", "dusty_plum", {"mode": "sector"}),
        ("bead_puck_high_capture_efficiency", "High-Capture-Efficiency Bead Monolayer", "sage_teal", "slate_blue", {"mode": "monolayer"}),
    ]))

    # 4. Multi-Capture-Area Fiducial Glass Slides (25)
    specs.extend(_pack("spatial_fiducial_slide", "labware-assays", ["spatial-slide", "fiducial-frame", "histology"], ["OBI:0003109", "EFO:0030005"], [
        ("fiducial_slide_quad_capture_area", "Quad-Capture-Area Spatial Glass Slide", "slate_blue", "sage_teal", {"areas": 4}),
        ("fiducial_slide_dual_large_area", "Dual Large-Format Spatial Capture Slide", "slate_blue", "terracotta", {"areas": 2}),
        ("fiducial_slide_he_co_stained", "H&E Co-Stained Spatial Capture Glass Slide", "dusty_plum", "terracotta", {"areas": 4}),
        ("fiducial_slide_if_immunofluor", "Immunofluorescence-Paired Spatial Slide", "sage_teal", "muted_ochre", {"areas": 4}),
        ("fiducial_slide_ffpe_transfer", "FFPE Cytassist-Free Tissue Transfer Slide", "muted_ochre", "slate_blue", {"areas": 2}),
        ("fiducial_slide_cryostat_serial", "Serial Cryosection Spatial Glass Slide", "slate_blue", "dusty_plum", {"areas": 4}),
        ("fiducial_slide_tissue_microarray", "Tissue Microarray (TMA) Spatial Slide", "terracotta", "sage_teal", {"areas": 4}),
        ("fiducial_slide_whole_organ_mount", "Whole-Organ Mount Dual Capture Slide", "sage_teal", "slate_blue", {"areas": 2}),
        ("fiducial_slide_biopsy_core_quad", "Matched Biopsy Core Quad Spatial Slide", "terracotta", "slate_blue", {"areas": 4}),
        ("fiducial_slide_paired_normal_tum", "Paired Tumor-Normal Dual Capture Slide", "terracotta", "sage_teal", {"areas": 2}),
        ("fiducial_slide_timecourse_quad", "4-Timepoint Longitudinal Spatial Slide", "slate_blue", "muted_ochre", {"areas": 4}),
        ("fiducial_slide_dose_response", "4-Dose Pharmacodynamic Spatial Slide", "dusty_plum", "sage_teal", {"areas": 4}),
        ("fiducial_slide_fiducial_align_qc", "Fiducial Landmark Registration QC Slide", "lab_graphite", "terracotta", {"areas": 4}),
        ("fiducial_slide_permeab_opt_slide", "Tissue Permeabilization Optimization Slide", "muted_ochre", "terracotta", {"areas": 4}),
        ("fiducial_slide_rnase_free_coated", "Poly-L-Lysine Coated Spatial Capture Slide", "lab_graphite", "slate_blue", {"areas": 2}),
        ("fiducial_slide_multi_donor_cohort", "Multi-Donor Cohort Quad Spatial Slide", "sage_teal", "dusty_plum", {"areas": 4}),
        ("fiducial_slide_brain_hemisphere", "Coronal Brain Hemisphere Dual Slide", "dusty_plum", "slate_blue", {"areas": 2}),
        ("fiducial_slide_whole_embryo_dual", "Whole-Embryo Sagittal Dual Capture Slide", "sage_teal", "terracotta", {"areas": 2}),
        ("fiducial_slide_coverslip_chamber", "Microfluidic Flow-Cell Spatial Glass Slide", "slate_blue", "lab_graphite", {"areas": 2}),
        ("fiducial_slide_barcoded_header", "2D-Barcoded Sample-Tracked Spatial Slide", "lab_graphite", "sage_teal", {"areas": 4}),
        ("fiducial_slide_deparaffinized", "Deparaffinized Antigen-Retrieved Slide", "muted_ochre", "dusty_plum", {"areas": 4}),
        ("fiducial_slide_spatial_atac_pair", "Matched Spatial RNA & ATAC Dual Slide", "slate_blue", "terracotta", {"areas": 2}),
        ("fiducial_slide_proteomics_co_reg", "Co-Registered Proteomics-RNA Spatial Slide", "dusty_plum", "muted_ochre", {"areas": 4}),
        ("fiducial_slide_frozen_oct_mount", "OCT-Embedded Frozen Section Spatial Slide", "slate_blue", "sage_teal", {"areas": 4}),
        ("fiducial_slide_high_plex_ish_win", "Multi-Window In-Situ Hybridization Slide", "sage_teal", "terracotta", {"areas": 4}),
    ]))

    # 5. Multi-Round Combinatorial ISH (MERFISH / seqFISH) (25)
    specs.extend(_pack("merfish_barcode_cycles", "dna-rna-crispr", ["merfish", "seqfish", "in-situ-hybridization", "combinatorial-barcoding"], ["EFO:0030008", "OBI:0003109"], [
        ("merfish_four_round_hamming_cycle", "MERFISH 4-Round Combinatorial Barcode Cycle", "slate_blue", "terracotta", {"rounds": 4}),
        ("merfish_five_round_hd4_codebook", "MERFISH 5-Round Error-Correcting Codebook", "dusty_plum", "sage_teal", {"rounds": 5}),
        ("seqfish_three_round_pseudocolor", "seqFISH 3-Round Pseudocolor Readout Cycle", "sage_teal", "terracotta", {"rounds": 3}),
        ("seqfish_plus_high_plex_cycles", "seqFISH+ High-Plex Sequential Readout", "slate_blue", "muted_ochre", {"rounds": 5}),
        ("merfish_bit_decoding_stack", "Binary Bit-On/Bit-Off Optical Decoding Stack", "slate_blue", "sage_teal", {"rounds": 4}),
        ("merfish_fluorophore_cleave_wash", "Disulfide Fluorophore Cleavage Wash Cycle", "terracotta", "slate_blue", {"rounds": 4}),
        ("merfish_photobleach_reset_round", "Photobleaching-Reset Hybridization Rounds", "muted_ochre", "dusty_plum", {"rounds": 3}),
        ("merfish_encoding_readout_bridge", "Encoding-to-Readout Probe Hybridization Stack", "sage_teal", "dusty_plum", {"rounds": 4}),
        ("merfish_error_correction_bitflip", "Single-Bit Error-Correcting Hamming Stack", "dusty_plum", "terracotta", {"rounds": 5}),
        ("merfish_optical_crowding_resolve", "Sparse Optical-Crowding Resolution Rounds", "slate_blue", "terracotta", {"rounds": 5}),
        ("merfish_3d_z_stack_decoding", "3D Z-Plane Optical Transcript Decoding", "sage_teal", "slate_blue", {"rounds": 4}),
        ("merfish_expansion_hydrogel_ish", "Expansion-Microscopy Combinatorial ISH", "dusty_plum", "muted_ochre", {"rounds": 4}),
        ("merfish_multi_channel_spectral", "Multi-Channel Spectral Barcoding Cycles", "terracotta", "sage_teal", {"rounds": 4}),
        ("merfish_blank_codeword_fdr_ctrl", "Blank-Codeword False-Discovery Control Stack", "lab_graphite", "terracotta", {"rounds": 4}),
        ("merfish_fiducial_bead_drift_corr", "Chromatic & Stage-Drift Corrected ISH Stack", "lab_graphite", "slate_blue", {"rounds": 3}),
        ("seqfish_intron_nascent_cycles", "Intron-seqFISH Nascent Transcription Cycles", "sage_teal", "muted_ochre", {"rounds": 4}),
        ("seqfish_dna_chromatin_tracing", "DNA-seqFISH+ Chromatin Locus Imaging Stack", "dusty_plum", "slate_blue", {"rounds": 5}),
        ("merfish_subcellular_atlas_rounds", "Subcellular Transcriptome Imaging Rounds", "slate_blue", "sage_teal", {"rounds": 4}),
        ("merfish_pooled_optical_screen", "Optical Pooled Perturbation Readout Stack", "terracotta", "dusty_plum", {"rounds": 4}),
        ("merfish_ffpe_short_probe_cycles", "FFPE Fragmented-RNA Readout Probe Cycles", "muted_ochre", "slate_blue", {"rounds": 3}),
        ("merfish_protein_co_imaging_cycle", "Co-Registered Oligo-Antibody Readout Cycle", "sage_teal", "terracotta", {"rounds": 4}),
        ("merfish_transcript_decoding_lut", "Combinatorial Barcode-to-Gene Lookup Stack", "slate_blue", "muted_ochre", {"rounds": 5}),
        ("merfish_microfluidic_fluidics_cyc", "Automated Fluidics Probe Exchange Cycles", "lab_graphite", "sage_teal", {"rounds": 4}),
        ("merfish_lncrna_isoform_rounds", "Isoform-Specific Combinatorial ISH Rounds", "dusty_plum", "terracotta", {"rounds": 4}),
        ("merfish_cleared_thick_slice_ish", "Tissue-Cleared Deep Multiplexed ISH Stack", "sage_teal", "slate_blue", {"rounds": 5}),
    ]))

    # 6. Padlock Probe & Rolling Circle Amplification (RCA) (25)
    specs.extend(_pack("padlock_rca_amplicon", "dna-rna-crispr", ["padlock-probe", "rolling-circle-amplification", "in-situ-sequencing"], ["EFO:0030009", "GO:0006260"], [
        ("padlock_rca_rolony_nanoball", "Padlock Probe Rolling Circle Amplification (RCA)", "slate_blue", "terracotta", {"mode": "rolony"}),
        ("padlock_probe_nick_ligation", "Target-Templated Padlock Probe Nick Ligation", "sage_teal", "terracotta", {"mode": "padlock_ligation"}),
        ("padlock_direct_rna_splintr", "Direct-RNA SplintR Ligase Padlock Probe", "dusty_plum", "sage_teal", {"mode": "padlock_ligation"}),
        ("padlock_cdna_templated_iss", "cDNA-Templated In-Situ Sequencing Amplicon", "slate_blue", "sage_teal", {"mode": "rolony"}),
        ("padlock_phi29_concatemer_coil", "Phi29 Polymerase RCA Concatemer Rolony", "terracotta", "slate_blue", {"mode": "rolony"}),
        ("padlock_sbl_sequencing_ligation", "Sequencing-by-Ligation In-Situ Rolony", "muted_ochre", "slate_blue", {"mode": "rolony"}),
        ("padlock_sbh_bridge_probe_readout", "Hybridization-Based In-Situ Sequencing Rolony", "sage_teal", "dusty_plum", {"mode": "rolony"}),
        ("padlock_snp_single_base_discrim", "Single-Nucleotide Variant Padlock Ligation", "terracotta", "muted_ochre", {"mode": "padlock_ligation"}),
        ("padlock_barista_gap_fill_seq", "Gap-Fill Reverse-Transcription Padlock Probe", "slate_blue", "muted_ochre", {"mode": "padlock_ligation"}),
        ("padlock_hydrogel_crosslinked_rca", "Acrylamide-Anchored Hydrogel RCA Nanoball", "dusty_plum", "terracotta", {"mode": "rolony"}),
        ("padlock_two_part_snail_probe", "Split-Primer Specific Amplification Padlock", "sage_teal", "terracotta", {"mode": "padlock_ligation"}),
        ("padlock_barcode_bridge_decoder", "Barcoded Bridge-Probe RCA Decoding Complex", "slate_blue", "dusty_plum", {"mode": "rolony"}),
        ("padlock_splice_junction_probe", "Exon-Exon Splice-Junction Padlock Probe", "muted_ochre", "sage_teal", {"mode": "padlock_ligation"}),
        ("padlock_somatic_mutation_iss", "Somatic Point-Mutation In-Situ Amplicon", "terracotta", "slate_blue", {"mode": "rolony"}),
        ("padlock_viral_rna_in_situ_rca", "Viral Transcript Padlock RCA Detection", "terracotta", "dusty_plum", {"mode": "rolony"}),
        ("padlock_barcoded_sgrna_iss", "In-Situ CRISPR Guide-Barcode RCA Amplicon", "sage_teal", "slate_blue", {"mode": "rolony"}),
        ("padlock_tcr_cdr3_in_situ_probe", "Clonotype-Specific CDR3 Padlock Ligation", "dusty_plum", "muted_ochre", {"mode": "padlock_ligation"}),
        ("padlock_3d_intact_tissue_rca", "3D Intact-Tissue In-Situ RCA Amplicon", "slate_blue", "sage_teal", {"mode": "rolony"}),
        ("padlock_multiplex_gene_panel_rca", "Multiplexed 500-Gene Panel RCA Nanoballs", "muted_ochre", "terracotta", {"mode": "rolony"}),
        ("padlock_anti_crowding_compaction", "Oligo-Compacted Diffraction-Limited Rolony", "lab_graphite", "slate_blue", {"mode": "rolony"}),
        ("padlock_t4_dna_ligase_seal", "T4 DNA Ligase Circularized Padlock Ring", "slate_blue", "terracotta", {"mode": "padlock_ligation"}),
        ("padlock_ffpe_degraded_mrna_rca", "FFPE Short-Footprint Padlock RCA Probe", "muted_ochre", "slate_blue", {"mode": "rolony"}),
        ("padlock_mitochondrial_heteroplasmy", "Mitochondrial Heteroplasmy Padlock Probe", "dusty_plum", "sage_teal", {"mode": "padlock_ligation"}),
        ("padlock_circular_dumbbell_probe", "Circularized Dumbbell In-Situ Probe Complex", "sage_teal", "muted_ochre", {"mode": "padlock_ligation"}),
        ("padlock_multi_cycle_fluorescent", "Multi-Cycle Fluorescently Labeled Rolony", "slate_blue", "terracotta", {"mode": "rolony"}),
    ]))

    # 7. smFISH / HCR-FISH / Branched-DNA Probe Tiling (25)
    specs.extend(_pack("smfish_probe_tiling", "dna-rna-crispr", ["smfish", "hcr-fish", "branched-dna", "in-situ-hybridization"], ["GO:0016070", "EFO:0030008"], [
        ("smfish_tiled_oligo_transcript", "Single-Molecule FISH (smFISH) Probe Tiling", "slate_blue", "terracotta", {"mode": "tiled"}),
        ("smfish_hcr_hairpin_amplifier", "Hybridization Chain Reaction (HCR) Hairpin Polymer", "sage_teal", "terracotta", {"mode": "hcr_hairpin"}),
        ("smfish_branched_dna_double_z", "Branched-DNA Double-Z Amplifier Tree", "dusty_plum", "terracotta", {"mode": "bDNA_tree"}),
        ("smfish_split_initiator_hcr", "Split-Initiator Background-Free HCR-FISH", "sage_teal", "slate_blue", {"mode": "hcr_hairpin"}),
        ("smfish_single_molecule_psf_spot", "Diffraction-Limited Single-mRNA FISH Spot", "slate_blue", "muted_ochre", {"mode": "tiled"}),
        ("smfish_intron_transcription_site", "Nascent Intron-Targeted Transcription Burst FISH", "dusty_plum", "sage_teal", {"mode": "tiled"}),
        ("smfish_exon_intron_dual_color", "Dual-Color Exon/Intron smFISH Probe Set", "slate_blue", "terracotta", {"mode": "tiled"}),
        ("smfish_clampfish_padlock_tree", "Click-Amplified Branched FISH Scaffold", "muted_ochre", "terracotta", {"mode": "bDNA_tree"}),
        ("smfish_saber_primer_exchange", "Primer-Exchange Concatemer FISH Amplifier", "sage_teal", "muted_ochre", {"mode": "hcr_hairpin"}),
        ("smfish_short_mirna_bdna_tree", "Short Non-Coding RNA Branched-DNA Probe", "dusty_plum", "slate_blue", {"mode": "bDNA_tree"}),
        ("smfish_isoform_exon_probe_tile", "Alternative-Exon Specific smFISH Tiling", "slate_blue", "sage_teal", {"mode": "tiled"}),
        ("smfish_viral_genome_hcr_probe", "Viral Genomic RNA HCR-FISH Amplification", "terracotta", "slate_blue", {"mode": "hcr_hairpin"}),
        ("smfish_3utr_localization_probes", "3'-UTR Specific Subcellular smFISH Probes", "muted_ochre", "slate_blue", {"mode": "tiled"}),
        ("smfish_ribosomal_rrna_microbe", "Bacterial 16S rRNA Spatial FISH Tiling", "sage_teal", "terracotta", {"mode": "tiled"}),
        ("smfish_multiplex_spectral_bdna", "Multiplexed Spectral Branched-DNA Assay", "dusty_plum", "muted_ochre", {"mode": "bDNA_tree"}),
        ("smfish_dnase_strip_rehybridize", "DNase-Strippable Multi-Cycle smFISH Probes", "lab_graphite", "slate_blue", {"mode": "tiled"}),
        ("smfish_hcr_immunostain_bridge", "Antibody-Initiated Protein HCR Amplifier", "terracotta", "sage_teal", {"mode": "hcr_hairpin"}),
        ("smfish_ffpe_short_target_bdna", "FFPE Crosslinked-RNA Branched-DNA Probes", "muted_ochre", "dusty_plum", {"mode": "bDNA_tree"}),
        ("smfish_allele_specific_snp_fish", "Allele-Specific Single-Base smFISH Probes", "slate_blue", "dusty_plum", {"mode": "tiled"}),
        ("smfish_whole_mount_embryo_hcr", "Whole-Mount Embryo HCR-FISH Polymer", "sage_teal", "muted_ochre", {"mode": "hcr_hairpin"}),
        ("smfish_cleared_brain_hcr_deep", "Hydrogel-Cleared Deep-Tissue HCR-FISH", "dusty_plum", "sage_teal", {"mode": "hcr_hairpin"}),
        ("smfish_pre_amplifier_signal_amp", "Pre-Amplifier High-Gain Branched Probe Tree", "slate_blue", "terracotta", {"mode": "bDNA_tree"}),
        ("smfish_quant_copy_number_spot", "Absolute Transcript Copy-Number FISH Tiling", "lab_graphite", "terracotta", {"mode": "tiled"}),
        ("smfish_fusion_transcript_split", "Gene-Fusion Split-Signal smFISH Probe Pair", "terracotta", "muted_ochre", {"mode": "tiled"}),
        ("smfish_lncrna_nuclear_foci_bdna", "Nuclear lncRNA Foci Branched-DNA Detection", "dusty_plum", "terracotta", {"mode": "bDNA_tree"}),
    ]))

    # 8. Tissue Sections with Spatial Niches & Boundaries (25)
    specs.extend(_pack("tissue_spatial_niches", "animals-anatomy", ["spatial-niche", "tissue-architecture", "microdomain"], ["UBERON:0000479", "EFO:0030005"], [
        ("niche_cortical_laminar_strata", "Cortical Six-Layer Laminar Tissue Niches", "slate_blue", "sage_teal", {"layout": "layered"}),
        ("niche_tumor_invasive_margin", "Tumor-Stroma Invasive Margin Spatial Niche", "terracotta", "slate_blue", {"layout": "invasive_front"}),
        ("niche_germinal_center_follicle", "Concentric Lymphoid Follicle Spatial Niche", "dusty_plum", "sage_teal", {"layout": "concentric_follicle"}),
        ("niche_intestinal_crypt_villus", "Intestinal Crypt-Villus Epithelial Niche", "sage_teal", "muted_ochre", {"layout": "crypt_villus"}),
        ("niche_hepatic_portal_central", "Hepatic Portal-to-Central Metabolic Zonation", "muted_ochre", "terracotta", {"layout": "layered"}),
        ("niche_renal_cortex_medulla", "Renal Corticomedullary Spatial Architecture", "slate_blue", "terracotta", {"layout": "layered"}),
        ("niche_hypoxic_tumor_necrosis", "Concentric Hypoxic-Normoxic Tumor Niche", "terracotta", "dusty_plum", {"layout": "concentric_follicle"}),
        ("niche_epithelial_basement_mem", "Epithelial-Mesenchymal Basement Boundary", "sage_teal", "slate_blue", {"layout": "crypt_villus"}),
        ("niche_tertiary_lymphoid_niche", "Intratumoral Tertiary Lymphoid Spatial Niche", "dusty_plum", "terracotta", {"layout": "concentric_follicle"}),
        ("niche_immune_exclusion_border", "Fibrotic Immune-Exclusion Border Niche", "terracotta", "muted_ochre", {"layout": "invasive_front"}),
        ("niche_skin_epidermis_dermis", "Stratified Epidermal-Dermal Spatial Zones", "muted_ochre", "slate_blue", {"layout": "layered"}),
        ("niche_lung_alveolar_septum", "Alveolar-Vascular Respiratory Spatial Niche", "sage_teal", "terracotta", {"layout": "crypt_villus"}),
        ("niche_bone_marrow_endosteal", "Endosteal-Perivascular Hematopoietic Niche", "slate_blue", "muted_ochre", {"layout": "invasive_front"}),
        ("niche_pancreatic_islet_acinar", "Pancreatic Islet-Acinar Endocrine Niche", "dusty_plum", "muted_ochre", {"layout": "concentric_follicle"}),
        ("niche_myocardial_border_zone", "Ischemic Myocardial Border-Zone Niche", "terracotta", "sage_teal", {"layout": "invasive_front"}),
        ("niche_placental_decidua_villus", "Maternal-Fetal Decidual Interface Niche", "dusty_plum", "sage_teal", {"layout": "crypt_villus"}),
        ("niche_synovial_lining_sublining", "Synovial Lining-Sublining Inflammatory Niche", "terracotta", "slate_blue", {"layout": "layered"}),
        ("niche_retinal_photoreceptor_lay", "Stratified Retinal Neuronal Layer Niches", "slate_blue", "dusty_plum", {"layout": "layered"}),
        ("niche_thymic_cortex_medulla", "Thymic Cortico-Medullary Selection Niche", "sage_teal", "dusty_plum", {"layout": "concentric_follicle"}),
        ("niche_glioma_pseudopalisade", "Glioblastoma Pseudopalisading Hypoxic Niche", "dusty_plum", "terracotta", {"layout": "concentric_follicle"}),
        ("niche_colonic_mucosal_barrier", "Colonic Mucosal-Submucosal Spatial Boundary", "sage_teal", "terracotta", {"layout": "crypt_villus"}),
        ("niche_prostate_glandular_stroma", "Prostatic Glandular-Stromal Spatial Niche", "slate_blue", "muted_ochre", {"layout": "concentric_follicle"}),
        ("niche_breast_ductal_invasion", "Ductal Carcinoma Invasive Front Niche", "terracotta", "dusty_plum", {"layout": "invasive_front"}),
        ("niche_spleen_red_white_pulp", "Splenic Red-Pulp White-Pulp Spatial Zones", "muted_ochre", "dusty_plum", {"layout": "concentric_follicle"}),
        ("niche_spinal_cord_dorsal_ventral", "Spinal Cord Dorsal-Ventral Spatial Domains", "slate_blue", "sage_teal", {"layout": "layered"}),
    ]))

    # 9. Spatial Deconvolution Pie-Spots (25)
    specs.extend(_pack("spatial_deconvolution_pies", "signaling-arrows", ["spatial-deconvolution", "cell-type-proportions", "pie-spots"], ["EFO:0030005", "OBI:0003109"], [
        ("deconv_pie_grid_square_3x3", "Spatial Spot Cell-Type Deconvolution Pie Grid", "slate_blue", "terracotta", {}),
        ("deconv_pie_hex_cluster_map", "Hexagonal Spatial Deconvolution Pie Lattice", "sage_teal", "terracotta", {}),
        ("deconv_pie_tumor_immune_stroma", "Tumor-Immune-Stroma Spot Deconvolution Map", "terracotta", "slate_blue", {}),
        ("deconv_pie_reference_scrna_map", "scRNA-seq Reference-Guided Pie Deconvolution", "slate_blue", "sage_teal", {}),
        ("deconv_pie_bayesian_posterior", "Bayesian Spot Composition Pie Estimates", "dusty_plum", "sage_teal", {}),
        ("deconv_pie_nmf_topic_weights", "NMF Spatial Gene-Topic Pie Proportions", "muted_ochre", "slate_blue", {}),
        ("deconv_pie_tme_myeloid_tcell", "Myeloid vs T-Cell Spot Fraction Pie Map", "sage_teal", "terracotta", {}),
        ("deconv_pie_cortical_excit_inhib", "Excitatory-Inhibitory Neuron Spot Pie Map", "slate_blue", "dusty_plum", {}),
        ("deconv_pie_liver_hepatocyte_npc", "Hepatocyte-Stellate-Kupffer Spot Pies", "muted_ochre", "terracotta", {}),
        ("deconv_pie_epithelial_emt_grad", "Epithelial-to-Mesenchymal Spot Pie Gradient", "terracotta", "sage_teal", {}),
        ("deconv_pie_bcell_plasma_tls", "B-Cell, Tfh & Plasma Spot Deconvolution", "dusty_plum", "muted_ochre", {}),
        ("deconv_pie_caf_subtypes_grid", "myCAF-iCAF-apCAF Spot Deconvolution Grid", "muted_ochre", "dusty_plum", {}),
        ("deconv_pie_endothelial_pericyte", "Vascular Endothelial-Pericyte Spot Pie Map", "terracotta", "slate_blue", {}),
        ("deconv_pie_cardiac_fibro_myo", "Cardiomyocyte-Fibroblast Spot Pie Lattice", "slate_blue", "terracotta", {}),
        ("deconv_pie_kidney_nephron_spots", "Tubule-Podocyte-Immune Spot Deconvolution", "sage_teal", "muted_ochre", {}),
        ("deconv_pie_glioma_lineage_state", "Glioma Neural-Mesenchymal State Pie Spots", "dusty_plum", "terracotta", {}),
        ("deconv_pie_reference_free_lda", "Reference-Free Spatial Topic Pie Lattice", "slate_blue", "muted_ochre", {}),
        ("deconv_pie_optimal_transport", "Optimal-Transport Cell-to-Spot Pie Mapping", "sage_teal", "slate_blue", {}),
        ("deconv_pie_subspot_enhanced", "Sub-Spot Super-Resolved Deconvolution Pies", "dusty_plum", "sage_teal", {}),
        ("deconv_pie_pancreatic_duct_acinar", "Ductal-Acinar-Endocrine Spot Pie Grid", "muted_ochre", "sage_teal", {}),
        ("deconv_pie_lung_macrophage_at2", "AT1-AT2-Alveolar Macrophage Spot Pie Map", "sage_teal", "slate_blue", {}),
        ("deconv_pie_gut_stem_goblet_pan", "Crypt Stem-Goblet-Paneth Spot Pie Lattice", "slate_blue", "sage_teal", {}),
        ("deconv_pie_multi_sample_harmon", "Multi-Sample Harmonized Spot Pie Lattice", "lab_graphite", "slate_blue", {}),
        ("deconv_pie_spatial_entropy_spots", "Cell-Type Mixing Entropy Spot Pie Map", "terracotta", "dusty_plum", {}),
        ("deconv_pie_rare_cell_enrichment", "Rare Cell-Type Enriched Spot Pie Grid", "dusty_plum", "terracotta", {}),
    ]))

    # 10. Spatially Variable Gene (SVG) Expression Rings & Gradients (25)
    specs.extend(_pack("svg_expression_rings", "signaling-arrows", ["spatially-variable-genes", "spatial-autocorrelation", "expression-contours"], ["EFO:0030005", "GO:0010467"], [
        ("svg_radial_concentric_rings", "Spatially Variable Gene Concentric Rings", "slate_blue", "terracotta", {"pattern": "radial"}),
        ("svg_bimodal_twin_hotspots", "Bimodal Dual-Focus Spatial Gene Expression", "sage_teal", "terracotta", {"pattern": "bimodal"}),
        ("svg_anisotropic_morphogen_grad", "Anisotropic Morphogen Gradient Contours", "dusty_plum", "muted_ochre", {"pattern": "gradient_band"}),
        ("svg_periodic_turing_domains", "Periodic Turing-Pattern Spatial Gene Domains", "slate_blue", "sage_teal", {"pattern": "periodic"}),
        ("svg_morans_i_clustered_peak", "High Moran's I Radial Expression Hotspot", "terracotta", "muted_ochre", {"pattern": "radial"}),
        ("svg_gaussian_process_kernel", "Spatial Gaussian-Process Expression Field", "slate_blue", "dusty_plum", {"pattern": "bimodal"}),
        ("svg_hypoxia_hif1a_core_rings", "Hypoxia-Inducible Radial Expression Rings", "terracotta", "dusty_plum", {"pattern": "radial"}),
        ("svg_wnt_bmp_opposing_gradient", "Opposing Wnt/BMP Spatial Expression Bands", "sage_teal", "terracotta", {"pattern": "gradient_band"}),
        ("svg_perivascular_oxygen_rings", "Perivascular Oxygen-Gradient SVG Rings", "terracotta", "slate_blue", {"pattern": "radial"}),
        ("svg_follicular_cxcl13_hotspot", "CXCL13 Chemokine Focal SVG Hotspot", "dusty_plum", "sage_teal", {"pattern": "radial"}),
        ("svg_hepatic_zonation_gradient", "Lobular Metabolic Zonation SVG Gradient", "muted_ochre", "terracotta", {"pattern": "gradient_band"}),
        ("svg_anterior_posterior_hox_axis", "Anterior-Posterior Hox Expression Gradient", "slate_blue", "muted_ochre", {"pattern": "gradient_band"}),
        ("svg_dorsal_ventral_neural_bands", "Dorsal-Ventral Neural Tube SVG Bands", "dusty_plum", "slate_blue", {"pattern": "gradient_band"}),
        ("svg_multi_focal_immune_clusters", "Multi-Focal Immune Activation SVG Domains", "sage_teal", "terracotta", {"pattern": "periodic"}),
        ("svg_tumor_edge_emt_contour", "Invasive-Edge EMT Spatial Expression Rings", "terracotta", "muted_ochre", {"pattern": "bimodal"}),
        ("svg_spatial_coexpression_module", "Spatially Co-Expressed Gene Module Contours", "slate_blue", "sage_teal", {"pattern": "bimodal"}),
        ("svg_glandular_periodic_crypts", "Periodic Crypt-Axis Spatial Gene Expression", "sage_teal", "muted_ochre", {"pattern": "periodic"}),
        ("svg_gearys_c_local_contrast", "Local Spatial Contrast SVG Expression Map", "dusty_plum", "terracotta", {"pattern": "bimodal"}),
        ("svg_wound_healing_radial_wave", "Wound-Margin Radial Transcriptional Wave", "muted_ochre", "sage_teal", {"pattern": "radial"}),
        ("svg_ifng_response_diffusion", "IFN-Gamma Response Spatial Diffusion Rings", "slate_blue", "terracotta", {"pattern": "radial"}),
        ("svg_fibrotic_collagen_bands", "Fibrotic ECM Spatial Expression Contours", "muted_ochre", "lab_graphite", {"pattern": "gradient_band"}),
        ("svg_periodic_somite_stripes", "Periodic Somite Segmentation SVG Pattern", "dusty_plum", "sage_teal", {"pattern": "periodic"}),
        ("svg_dual_niche_antagonistic", "Mutually Exclusive Dual-Niche SVG Peaks", "slate_blue", "terracotta", {"pattern": "bimodal"}),
        ("svg_radial_distance_decay_map", "Boundary-Distance Decay Expression Rings", "sage_teal", "dusty_plum", {"pattern": "radial"}),
        ("svg_spatial_pca_eigenpattern", "Spatial Principal-Component Eigenpattern", "lab_graphite", "slate_blue", {"pattern": "periodic"}),
    ]))

    # 11. Voronoï Tissue Graphs & Spatial Tessellation (25)
    specs.extend(_pack("voronoi_tissue_graph", "cells-immune", ["voronoi-tessellation", "delaunay-graph", "spatial-graph"], ["EFO:0030005", "CL:0000000"], [
        ("voronoi_delaunay_dual_tissue", "Voronoi Tissue Tessellation & Delaunay Graph", "slate_blue", "terracotta", {"mode": "voronoi_delaunay"}),
        ("voronoi_pure_cell_polygons", "Polygonal Voronoi Tissue Cell Tessellation", "sage_teal", "muted_ochre", {"mode": "voronoi_only"}),
        ("voronoi_knn_spatial_adjacency", "k-Nearest-Neighbor Spatial Tissue Graph", "dusty_plum", "sage_teal", {"mode": "voronoi_delaunay"}),
        ("voronoi_niche_boundary_cut", "Graph-Partitioned Spatial Niche Boundary", "terracotta", "slate_blue", {"mode": "niche_boundary"}),
        ("voronoi_epithelial_packing", "Hexagonal Epithelial Packing Voronoi Map", "slate_blue", "sage_teal", {"mode": "voronoi_only"}),
        ("voronoi_tme_immune_contacts", "Tumor-Immune Adjacency Delaunay Network", "terracotta", "sage_teal", {"mode": "voronoi_delaunay"}),
        ("voronoi_radius_graph_contacts", "Fixed-Radius Spatial Contact Tissue Graph", "muted_ochre", "slate_blue", {"mode": "voronoi_delaunay"}),
        ("voronoi_gnn_message_passing", "Graph Neural Network Spatial Tissue Graph", "dusty_plum", "terracotta", {"mode": "voronoi_delaunay"}),
        ("voronoi_cell_density_packing", "Local Cell Packing Density Voronoi Diagram", "sage_teal", "slate_blue", {"mode": "voronoi_only"}),
        ("voronoi_assortativity_homophily", "Homophilic Cell-Type Voronoi Clustering", "slate_blue", "muted_ochre", {"mode": "niche_boundary"}),
        ("voronoi_heterotypic_interface", "Heterotypic Cell-Cell Contact Voronoi Map", "terracotta", "dusty_plum", {"mode": "niche_boundary"}),
        ("voronoi_liver_lobule_polygonal", "Polygonal Hepatocyte Chord Voronoi Mesh", "muted_ochre", "sage_teal", {"mode": "voronoi_only"}),
        ("voronoi_stromal_mesh_topology", "Stromal-Parenchymal Spatial Graph Topology", "lab_graphite", "slate_blue", {"mode": "voronoi_delaunay"}),
        ("voronoi_spatial_community_det", "Spatial Leiden Community Tissue Graph", "dusty_plum", "sage_teal", {"mode": "niche_boundary"}),
        ("voronoi_retinal_mosaic_spacing", "Retinal Cell Mosaic Voronoi Regularity", "slate_blue", "terracotta", {"mode": "voronoi_only"}),
        ("voronoi_lymphoid_zone_graph", "Lymphoid T-B Zone Contact Delaunay Graph", "sage_teal", "dusty_plum", {"mode": "voronoi_delaunay"}),
        ("voronoi_morphological_aspect", "Anisotropic Cell-Shape Voronoi Tissue Map", "muted_ochre", "terracotta", {"mode": "voronoi_only"}),
        ("voronoi_percolation_immune_path", "Immune-Infiltration Percolation Graph", "terracotta", "sage_teal", {"mode": "niche_boundary"}),
        ("voronoi_spatial_lag_smoothing", "Spatial-Lag Graph Diffusion Tissue Mesh", "slate_blue", "dusty_plum", {"mode": "voronoi_delaunay"}),
        ("voronoi_adipocyte_packing_mesh", "Adipocyte Polygonal Voronoi Tissue Mesh", "muted_ochre", "lab_graphite", {"mode": "voronoi_only"}),
        ("voronoi_macrophage_surveillance", "Tissue-Resident Macrophage Voronoi Territory", "sage_teal", "terracotta", {"mode": "voronoi_delaunay"}),
        ("voronoi_boundary_edge_weights", "Distance-Weighted Spatial Adjacency Graph", "lab_graphite", "terracotta", {"mode": "niche_boundary"}),
        ("voronoi_germinal_center_mesh", "Germinal Center Centrocyte Voronoi Graph", "dusty_plum", "muted_ochre", {"mode": "voronoi_delaunay"}),
        ("voronoi_endothelial_tile_sheet", "Endothelial Monolayer Voronoi Tessellation", "slate_blue", "sage_teal", {"mode": "voronoi_only"}),
        ("voronoi_cancer_nest_topology", "Tumor Nest & Stroma Voronoi Graph Partition", "terracotta", "slate_blue", {"mode": "niche_boundary"}),
    ]))

    # 12. Cell Segmentation Masks & Nuclear-Membrane Contours (25)
    specs.extend(_pack("cell_segmentation_overlay", "cells-immune", ["cell-segmentation", "nuclear-mask", "transcript-assignment"], ["OBI:0003109", "GO:0005634"], [
        ("seg_nuclear_membrane_overlay", "Nuclear & Membrane Cell Segmentation Masks", "slate_blue", "sage_teal", {"mode": "nuclear_cyto"}),
        ("seg_watershed_boundary_split", "Watershed Touching-Cell Boundary Splitting", "terracotta", "slate_blue", {"mode": "watershed"}),
        ("seg_probabilistic_transcript_asg", "Transcript-Driven Probabilistic Segmentation", "dusty_plum", "sage_teal", {"mode": "transcript_assign"}),
        ("seg_dapi_nuclear_expansion", "DAPI Nuclear Mask with Cytoplasmic Expansion", "slate_blue", "terracotta", {"mode": "nuclear_cyto"}),
        ("seg_membrane_stain_polygonal", "Membrane-Stain Guided Cell Segmentation", "sage_teal", "terracotta", {"mode": "nuclear_cyto"}),
        ("seg_oversegmentation_merge_qc", "Over-Segmentation Boundary Merge Correction", "muted_ochre", "slate_blue", {"mode": "watershed"}),
        ("seg_undersegmentation_doublet", "Under-Segmentation Doublet Split Mask", "terracotta", "dusty_plum", {"mode": "watershed"}),
        ("seg_bayesian_mrna_cell_border", "Bayesian mRNA-Density Cell Boundary Model", "dusty_plum", "muted_ochre", {"mode": "transcript_assign"}),
        ("seg_deep_learning_flow_mask", "Gradient-Flow Deep Cell Segmentation Mask", "slate_blue", "muted_ochre", {"mode": "nuclear_cyto"}),
        ("seg_star_convex_nuclear_poly", "Star-Convex Nuclear Instance Segmentation", "sage_teal", "dusty_plum", {"mode": "nuclear_cyto"}),
        ("seg_multinucleated_syncytium", "Multinucleated Cell Segmentation Contours", "terracotta", "sage_teal", {"mode": "watershed"}),
        ("seg_elongated_fibroblast_mask", "Non-Convex Stromal Cell Segmentation Mask", "muted_ochre", "terracotta", {"mode": "nuclear_cyto"}),
        ("seg_dense_lymphoid_packing", "High-Density Lymphocyte Nuclear Splitting", "slate_blue", "terracotta", {"mode": "watershed"}),
        ("seg_3d_z_plane_cell_contours", "3D Z-Stack Volumetric Cell Segmentation", "dusty_plum", "slate_blue", {"mode": "nuclear_cyto"}),
        ("seg_extracellular_noise_filter", "Extracellular Unassigned Transcript Filtering", "lab_graphite", "terracotta", {"mode": "transcript_assign"}),
        ("seg_poly_a_cytoplasm_stain", "Poly-A Cytoplasmic Stain Segmentation Mask", "sage_teal", "muted_ochre", {"mode": "nuclear_cyto"}),
        ("seg_membrane_cadherins_border", "E-Cadherin Epithelial Border Segmentation", "slate_blue", "sage_teal", {"mode": "watershed"}),
        ("seg_transcript_bleed_correction", "Cross-Boundary Transcript Bleed Correction", "terracotta", "slate_blue", {"mode": "transcript_assign"}),
        ("seg_morphology_feature_extract", "Segmented Cell Morphology Feature Mask", "lab_graphite", "sage_teal", {"mode": "nuclear_cyto"}),
        ("seg_cell_centroid_voronoi_seed", "Nuclear Centroid Seeded Segmentation Mask", "dusty_plum", "terracotta", {"mode": "watershed"}),
        ("seg_immune_tumor_contact_mask", "Touching Tumor-Immune Cell Segmentation", "terracotta", "sage_teal", {"mode": "transcript_assign"}),
        ("seg_subcellular_compartment_msk", "Nuclear-Cytoplasm-Membrane Tri-Mask", "slate_blue", "dusty_plum", {"mode": "nuclear_cyto"}),
        ("seg_ambiguous_border_reassign", "Ambiguous Border Transcript Reassignment", "muted_ochre", "terracotta", {"mode": "transcript_assign"}),
        ("seg_ffpe_shrunken_nuclei_mask", "FFPE Tissue Nuclear Segmentation Overlay", "lab_graphite", "muted_ochre", {"mode": "nuclear_cyto"}),
        ("seg_quality_iou_benchmark_mask", "Segmentation Mask IoU Concordance Overlay", "sage_teal", "slate_blue", {"mode": "watershed"}),
    ]))

    # 13. Subcellular Transcript Localization (25)
    specs.extend(_pack("subcellular_rna_localization", "organelles", ["subcellular-rna", "rna-localization", "spatial-transcriptomics"], ["GO:0006403", "GO:0005634"], [
        ("subcell_nuclear_speckle_rna", "Nuclear Speckle Localized Transcripts", "slate_blue", "terracotta", {"zone": "nuclear"}),
        ("subcell_perinuclear_er_mrna", "Perinuclear ER-Associated mRNA Ring", "sage_teal", "terracotta", {"zone": "perinuclear"}),
        ("subcell_apical_polarized_mrna", "Apical-Polarized Epithelial mRNA Transport", "slate_blue", "muted_ochre", {"zone": "polarized"}),
        ("subcell_dendritic_synaptic_rna", "Dendritic & Synaptic Localized mRNA Puncta", "dusty_plum", "terracotta", {"zone": "dendritic"}),
        ("subcell_stress_granule_rnp", "Stress-Granule Phase-Separated mRNA Foci", "terracotta", "muted_ochre", {"zone": "stress_granule"}),
        ("subcell_p_body_decay_foci", "Cytoplasmic P-Body mRNA Decay Condensates", "dusty_plum", "sage_teal", {"zone": "stress_granule"}),
        ("subcell_nuclear_retained_lncrna", "Nuclear-Retained Long Non-Coding RNA Foci", "slate_blue", "dusty_plum", {"zone": "nuclear"}),
        ("subcell_leading_edge_protrusion", "Migratory Leading-Edge Localized mRNA", "sage_teal", "terracotta", {"zone": "polarized"}),
        ("subcell_axonal_growth_cone_rna", "Axonal Growth-Cone Local Translation mRNA", "dusty_plum", "sage_teal", {"zone": "dendritic"}),
        ("subcell_nuclear_export_gradient", "Nuclear-to-Cytoplasmic mRNA Export Gradient", "slate_blue", "sage_teal", {"zone": "perinuclear"}),
        ("subcell_mitochondrial_outer_rna", "Mitochondria-Associated Localized mRNA", "muted_ochre", "terracotta", {"zone": "perinuclear"}),
        ("subcell_basal_epithelial_mrna", "Basal-Membrane Polarized Transcript Cluster", "terracotta", "slate_blue", {"zone": "polarized"}),
        ("subcell_paraspeckle_neat1_foci", "Nuclear Paraspeckle Retained Transcripts", "dusty_plum", "muted_ochre", {"zone": "nuclear"}),
        ("subcell_intron_retention_nuclei", "Intron-Retained Nuclear Detained mRNA", "slate_blue", "terracotta", {"zone": "nuclear"}),
        ("subcell_er_secretory_translation", "Rough-ER Secretory Pathway mRNA Ring", "sage_teal", "muted_ochre", {"zone": "perinuclear"}),
        ("subcell_ribosome_polysome_foci", "Localized Polysome Translation Foci", "muted_ochre", "sage_teal", {"zone": "stress_granule"}),
        ("subcell_neuronal_spine_puncta", "Post-Synaptic Dendritic Spine mRNA Puncta", "slate_blue", "terracotta", {"zone": "dendritic"}),
        ("subcell_periphery_membrane_rna", "Sub-Cortical Membrane-Tethered Transcripts", "terracotta", "sage_teal", {"zone": "polarized"}),
        ("subcell_nucleolar_rna_enrichment", "Nucleolar-Associated Non-Coding RNA Foci", "dusty_plum", "slate_blue", {"zone": "nuclear"}),
        ("subcell_centrosome_mitotic_rna", "Pericentrosomal Mitotic Localized mRNA", "sage_teal", "dusty_plum", {"zone": "stress_granule"}),
        ("subcell_astrocyte_endfoot_rna", "Astrocyte Perivascular Process mRNA Puncta", "muted_ochre", "slate_blue", {"zone": "dendritic"}),
        ("subcell_myofiber_sarcomere_rna", "Polarized Sarcomeric mRNA Localization", "terracotta", "muted_ochre", {"zone": "polarized"}),
        ("subcell_oocyte_germ_plasm_rna", "Asymmetric Germ-Plasm Localized mRNA", "dusty_plum", "terracotta", {"zone": "polarized"}),
        ("subcell_nuclear_lamina_foci", "Nuclear Lamina-Proximal Transcript Foci", "lab_graphite", "slate_blue", {"zone": "nuclear"}),
        ("subcell_rnp_transport_granule", "Microtubule-Trafficked RNP Transport Foci", "sage_teal", "terracotta", {"zone": "dendritic"}),
    ]))

    # 14. Flow-Focusing Microfluidic Droplet Generators (25)
    specs.extend(_pack("microfluidic_flow_focusing", "labware-assays", ["microfluidics", "droplet-encapsulation", "flow-focusing"], ["OBI:0002631", "EFO:0008913"], [
        ("ff_droplet_emulsion_standard", "Flow-Focusing Microfluidic Droplet Generator", "slate_blue", "terracotta", {"mode": "emulsion"}),
        ("ff_droplet_cell_bead_coencap", "Flow-Focusing Cell & Barcoded Bead Co-Encapsulation", "sage_teal", "terracotta", {"mode": "co_encap"}),
        ("ff_droplet_double_emulsion_w_o_w", "Water-in-Oil-in-Water Double Emulsion Nozzle", "dusty_plum", "muted_ochre", {"mode": "double_emulsion"}),
        ("ff_droplet_hydrogel_bead_make", "Barcoded Hydrogel Microbead Synthesis Chip", "slate_blue", "sage_teal", {"mode": "emulsion"}),
        ("ff_droplet_high_throughput_chip", "High-Throughput Single-Cell Emulsion Chip", "terracotta", "slate_blue", {"mode": "co_encap"}),
        ("ff_droplet_low_shear_nuclei", "Low-Shear Single-Nucleus Encapsulation Chip", "dusty_plum", "sage_teal", {"mode": "co_encap"}),
        ("ff_droplet_fluorinated_oil_pinch", "Fluorinated-Oil Sheath Pinch-Off Junction", "muted_ochre", "slate_blue", {"mode": "emulsion"}),
        ("ff_droplet_facs_sortable_de", "FACS-Sortable Double-Emulsion Droplet Chip", "sage_teal", "dusty_plum", {"mode": "double_emulsion"}),
        ("ff_droplet_picoinjection_nozzle", "In-Line Reagent Mixing Flow-Focusing Chip", "slate_blue", "muted_ochre", {"mode": "co_encap"}),
        ("ff_droplet_atac_transposed_nuc", "Transposed-Nuclei Droplet Barcoding Nozzle", "terracotta", "sage_teal", {"mode": "co_encap"}),
        ("ff_droplet_multiome_encap_chip", "Joint RNA-ATAC Nuclei Flow-Focusing Chip", "dusty_plum", "terracotta", {"mode": "co_encap"}),
        ("ff_droplet_cite_seq_cell_stream", "Antibody-Stained Cell Droplet Encapsulation", "sage_teal", "slate_blue", {"mode": "emulsion"}),
        ("ff_droplet_perturb_seq_emulsion", "CRISPR-Perturbed Cell Droplet Generator", "slate_blue", "terracotta", {"mode": "co_encap"}),
        ("ff_droplet_bacteria_microbe_sc", "Microbial Single-Cell Droplet Encapsulation", "muted_ochre", "sage_teal", {"mode": "emulsion"}),
        ("ff_droplet_plant_protoplast", "Large-Nozzle Plant Protoplast Droplet Chip", "sage_teal", "muted_ochre", {"mode": "co_encap"}),
        ("ff_droplet_gel_shell_capsule", "Semi-Permeable Hydrogel Shell Capsule Chip", "dusty_plum", "slate_blue", {"mode": "double_emulsion"}),
        ("ff_droplet_deterministic_bead", "Close-Packed Bead Deterministic Loading Chip", "slate_blue", "dusty_plum", {"mode": "co_encap"}),
        ("ff_droplet_rt_lysis_co_stream", "Lysis-Buffer Co-Stream Droplet Generator", "terracotta", "muted_ochre", {"mode": "emulsion"}),
        ("ff_droplet_fixed_cell_emulsion", "PFA-Fixed Cell Flow-Focusing Emulsion Chip", "lab_graphite", "slate_blue", {"mode": "co_encap"}),
        ("ff_droplet_pcr_barcoding_chip", "In-Droplet Multiplex PCR Emulsion Generator", "slate_blue", "sage_teal", {"mode": "emulsion"}),
        ("ff_droplet_agarose_encap_chip", "Agarose-Bead Single-Cell Encapsulation Chip", "sage_teal", "terracotta", {"mode": "double_emulsion"}),
        ("ff_droplet_oil_surfactant_stabil", "Surfactant-Stabilized Monodisperse Emulsion", "muted_ochre", "slate_blue", {"mode": "emulsion"}),
        ("ff_droplet_parallel_nozzle_array", "Parallelized Droplet-Generation Nozzle Unit", "lab_graphite", "sage_teal", {"mode": "co_encap"}),
        ("ff_droplet_rare_ctc_encap", "Rare Circulating Tumor Cell Droplet Chip", "terracotta", "dusty_plum", {"mode": "co_encap"}),
        ("ff_droplet_organoid_dissociated", "Dissociated Organoid Single-Cell Nozzle", "dusty_plum", "terracotta", {"mode": "emulsion"}),
    ]))

    # 15. T-Junction & Co-Flow Microfluidic Encapsulation (25)
    specs.extend(_pack("microfluidic_t_junction", "labware-assays", ["microfluidics", "t-junction", "co-flow", "droplets"], ["OBI:0002631", "EFO:0008913"], [
        ("tjunc_droplet_shear_breakoff", "T-Junction Microfluidic Droplet Shear Chip", "slate_blue", "terracotta", {"geom": "t_junction"}),
        ("coflow_coaxial_capillary_drop", "Co-Flow Coaxial Capillary Droplet Generator", "sage_teal", "terracotta", {"geom": "co_flow"}),
        ("ymerge_cell_bead_laminar_chip", "Y-Junction Cell-and-Bead Laminar Merge Chip", "dusty_plum", "sage_teal", {"geom": "y_merge"}),
        ("tjunc_poisson_single_cell_load", "T-Junction Poisson Single-Cell Encapsulation", "slate_blue", "sage_teal", {"geom": "t_junction"}),
        ("coflow_sheath_focusing_stream", "Co-Flow Hydrodynamic Sheath Focusing Channel", "muted_ochre", "slate_blue", {"geom": "co_flow"}),
        ("ymerge_lysis_reagent_mixer", "Y-Junction Lysis & RT Reagent Mixing Chip", "terracotta", "slate_blue", {"geom": "y_merge"}),
        ("tjunc_monodisperse_emulsion", "Monodisperse T-Junction Emulsion Channel", "sage_teal", "muted_ochre", {"geom": "t_junction"}),
        ("coflow_glass_capillary_encap", "Glass-Capillary Co-Flow Cell Encapsulation", "slate_blue", "dusty_plum", {"geom": "co_flow"}),
        ("ymerge_dual_barcoded_bead_feed", "Y-Junction Dual-Inlet Barcoded Bead Feeder", "dusty_plum", "terracotta", {"geom": "y_merge"}),
        ("tjunc_step_emulsification_step", "Step-Emulsification Droplet Pinch Channel", "muted_ochre", "terracotta", {"geom": "t_junction"}),
        ("coflow_nuclei_suspension_jet", "Co-Flow Nuclei Suspension Jet Encapsulation", "dusty_plum", "sage_teal", {"geom": "co_flow"}),
        ("ymerge_paired_cell_interaction", "Y-Junction Paired T-Cell/Target Co-Capture", "terracotta", "sage_teal", {"geom": "y_merge"}),
        ("tjunc_pico_droplet_reagent", "Picoliter Reagent T-Junction Dispenser", "lab_graphite", "slate_blue", {"geom": "t_junction"}),
        ("coflow_viscous_hydrogel_stream", "Co-Flow Hydrogel Precursor Droplet Channel", "sage_teal", "slate_blue", {"geom": "co_flow"}),
        ("ymerge_transposome_nuclei_mix", "Y-Junction Tn5 Transposome-Nuclei Mixer", "slate_blue", "terracotta", {"geom": "y_merge"}),
        ("tjunc_droplet_splitting_channel", "T-Junction Daughter Droplet Splitting Chip", "dusty_plum", "muted_ochre", {"geom": "t_junction"}),
        ("coflow_low_capillary_dripping", "Low-Capillary Dripping Regime Co-Flow Chip", "slate_blue", "muted_ochre", {"geom": "co_flow"}),
        ("ymerge_barcoded_primer_injection", "Y-Junction Barcoded Primer Stream Junction", "muted_ochre", "slate_blue", {"geom": "y_merge"}),
        ("tjunc_oil_continuous_phase", "Continuous-Oil Phase T-Junction Shearing", "terracotta", "muted_ochre", {"geom": "t_junction"}),
        ("coflow_jetting_microdroplet", "High-Speed Jetting Co-Flow Droplet Chip", "terracotta", "slate_blue", {"geom": "co_flow"}),
        ("ymerge_antibody_cell_labeling", "Y-Junction In-Line Antibody Staining Channel", "sage_teal", "dusty_plum", {"geom": "y_merge"}),
        ("tjunc_inertial_ordered_beads", "Inertial-Ordered Bead T-Junction Loading", "slate_blue", "sage_teal", {"geom": "t_junction"}),
        ("coflow_emulsion_breaker_inlet", "Co-Flow Demulsification & Recovery Channel", "lab_graphite", "terracotta", {"geom": "co_flow"}),
        ("ymerge_cross_species_barnyard", "Y-Junction Human-Mouse Barnyard QC Mixer", "muted_ochre", "dusty_plum", {"geom": "y_merge"}),
        ("tjunc_pdms_microchannel_chip", "PDMS Microchannel T-Junction Encapsulator", "lab_graphite", "sage_teal", {"geom": "t_junction"}),
    ]))

    # 16. Barcoded Hydrogel Beads with Radial Oligos (25)
    specs.extend(_pack("barcoded_gel_bead", "labware-assays", ["barcoded-bead", "hydrogel-bead", "oligo-dt", "umi"], ["OBI:0002631", "SO:0000110"], [
        ("gel_bead_polydt_capture_oligo", "Barcoded Hydrogel Bead with Poly-dT Oligos", "slate_blue", "terracotta", {"mode": "polydt"}),
        ("gel_bead_dissolvable_dtt_core", "DTT-Dissolvable Barcoded Hydrogel Bead", "sage_teal", "terracotta", {"mode": "dissolvable"}),
        ("gel_bead_feature_barcode_arm", "Dual Poly-dT & Feature-Capture Barcoded Bead", "dusty_plum", "terracotta", {"mode": "feature_capture"}),
        ("gel_bead_magnetic_core_capture", "Paramagnetic-Core Barcoded Capture Bead", "lab_graphite", "slate_blue", {"mode": "magnetic"}),
        ("gel_bead_photocleavable_linker", "UV-Photocleavable Oligo Barcoded Gel Bead", "muted_ochre", "slate_blue", {"mode": "dissolvable"}),
        ("gel_bead_split_pool_synthesized", "Split-Pool Synthesized Barcoded Microbead", "slate_blue", "sage_teal", {"mode": "polydt"}),
        ("gel_bead_5prime_tso_capture", "5'-Template-Switch Oligo Barcoded Gel Bead", "sage_teal", "dusty_plum", {"mode": "feature_capture"}),
        ("gel_bead_atac_spacer_oligo", "scATAC-seq Barcoded Spacer Gel Bead", "terracotta", "slate_blue", {"mode": "polydt"}),
        ("gel_bead_multiome_dual_oligo", "Multiome Dual ATAC+RNA Barcoded Gel Bead", "dusty_plum", "sage_teal", {"mode": "feature_capture"}),
        ("gel_bead_crispr_guide_capture", "Direct CRISPR Guide-Capture Barcoded Bead", "terracotta", "muted_ochre", {"mode": "feature_capture"}),
        ("gel_bead_cite_seq_adt_capture", "Antibody-Oligo (ADT) Capture Gel Bead", "slate_blue", "muted_ochre", {"mode": "feature_capture"}),
        ("gel_bead_random_hexamer_total", "Random-Hexamer Total-RNA Barcoded Bead", "sage_teal", "slate_blue", {"mode": "polydt"}),
        ("gel_bead_probe_capture_ffpe", "Fixed-RNA Probe-Capture Barcoded Gel Bead", "muted_ochre", "terracotta", {"mode": "feature_capture"}),
        ("gel_bead_disulfide_crosslinked", "Disulfide-Crosslinked Acrylamide Gel Bead", "slate_blue", "dusty_plum", {"mode": "dissolvable"}),
        ("gel_bead_microwell_magnetic_set", "Gravity-Settling Magnetic Barcoded Bead", "lab_graphite", "sage_teal", {"mode": "magnetic"}),
        ("gel_bead_high_oligo_density", "High-Density Primer-Coated Hydrogel Bead", "dusty_plum", "muted_ochre", {"mode": "polydt"}),
        ("gel_bead_umi_diversity_radial", "Unique Molecular Identifier (UMI) Bead Crown", "sage_teal", "terracotta", {"mode": "polydt"}),
        ("gel_bead_methylation_primer", "Bisulfite-Compatible Barcoded Capture Bead", "muted_ochre", "dusty_plum", {"mode": "dissolvable"}),
        ("gel_bead_long_read_concatemer", "Long-Read Full-Length cDNA Barcoded Bead", "slate_blue", "terracotta", {"mode": "polydt"}),
        ("gel_bead_spatial_puck_indexed", "Spatially Indexed Silica Capture Microbead", "lab_graphite", "terracotta", {"mode": "magnetic"}),
        ("gel_bead_targeted_gene_panel", "Targeted Gene-Specific Primer Barcoded Bead", "terracotta", "sage_teal", {"mode": "feature_capture"}),
        ("gel_bead_bacterial_16s_capture", "Microbial Barcoded Poly-A/Random-Primer Bead", "sage_teal", "muted_ochre", {"mode": "polydt"}),
        ("gel_bead_thermal_release_oligo", "Heat-Releasable Barcoded Hydrogel Microbead", "terracotta", "slate_blue", {"mode": "dissolvable"}),
        ("gel_bead_enzymatic_user_cleave", "Enzymatically Cleaved Barcoded Oligo Bead", "dusty_plum", "slate_blue", {"mode": "dissolvable"}),
        ("gel_bead_magnetic_wash_capture", "Magnetically Washable Cell-Capture Bead", "lab_graphite", "muted_ochre", {"mode": "magnetic"}),
    ]))

    # 17. Droplet Encapsulation States (25)
    specs.extend(_pack("droplet_encapsulation_states", "labware-assays", ["droplet-scrna", "encapsulation-qc", "doublet", "ambient-rna"], ["OBI:0002631", "EFO:0008913"], [
        ("drop_state_singlet_cell_bead", "Ideal Singlet Cell-and-Bead Emulsion Droplet", "slate_blue", "sage_teal", {"state": "singlet"}),
        ("drop_state_heterotypic_doublet", "Heterotypic Two-Cell Doublet Droplet", "terracotta", "slate_blue", {"state": "doublet"}),
        ("drop_state_homotypic_doublet", "Homotypic Two-Cell Multiplet Droplet", "dusty_plum", "terracotta", {"state": "doublet"}),
        ("drop_state_in_droplet_lysis", "In-Droplet Cell Lysis & mRNA Release", "sage_teal", "terracotta", {"state": "lysis"}),
        ("drop_state_ambient_rna_soup", "Ambient Cell-Free RNA Contaminated Droplet", "muted_ochre", "terracotta", {"state": "ambient"}),
        ("drop_state_empty_bead_only", "Empty Bead-Only Background Droplet", "lab_graphite", "slate_blue", {"state": "empty"}),
        ("drop_state_single_nucleus_cap", "Single-Nucleus Barcoded Emulsion Droplet", "dusty_plum", "sage_teal", {"state": "singlet"}),
        ("drop_state_bead_dissolution_rt", "Gel-Bead Dissolution & In-Droplet RT", "slate_blue", "muted_ochre", {"state": "lysis"}),
        ("drop_state_high_mito_damaged", "Damaged Leaky Cell Emulsion Droplet", "terracotta", "muted_ochre", {"state": "ambient"}),
        ("drop_state_barnyard_collision", "Cross-Species Barnyard Collision Droplet", "terracotta", "sage_teal", {"state": "doublet"}),
        ("drop_state_hashed_singlet_cell", "Hashtag-Labeled Singlet Cell Droplet", "sage_teal", "slate_blue", {"state": "singlet"}),
        ("drop_state_hashed_doublet_flag", "Dual-Hashtag Detected Doublet Droplet", "dusty_plum", "terracotta", {"state": "doublet"}),
        ("drop_state_multiome_nucleus_cap", "Transposed Multiome Nucleus Droplet", "slate_blue", "dusty_plum", {"state": "singlet"}),
        ("drop_state_cite_seq_ab_release", "Oligo-Antibody Cell Lysis Emulsion Droplet", "sage_teal", "terracotta", {"state": "lysis"}),
        ("drop_state_perturb_sgrna_lysis", "CRISPR Guide & mRNA Co-Lysis Droplet", "dusty_plum", "muted_ochre", {"state": "lysis"}),
        ("drop_state_ambient_empty_noise", "Empty Droplet Ambient Background Profile", "lab_graphite", "muted_ochre", {"state": "empty"}),
        ("drop_state_tcell_apc_conjugate", "Physiological Cell-Cell Doublet Conjugate", "slate_blue", "terracotta", {"state": "doublet"}),
        ("drop_state_fixed_cell_decross", "Fixed-Cell Decrosslinking Probe Droplet", "muted_ochre", "slate_blue", {"state": "lysis"}),
        ("drop_state_protoplast_singlet", "Plant Protoplast Singlet Emulsion Droplet", "sage_teal", "muted_ochre", {"state": "singlet"}),
        ("drop_state_microbial_lysis_drop", "Enzymatic Microbial-Lysis Droplet", "terracotta", "sage_teal", {"state": "lysis"}),
        ("drop_state_surfactant_coalesce", "Coalesced Multiplet Emulsion Artifact", "lab_graphite", "terracotta", {"state": "doublet"}),
        ("drop_state_debris_ambient_drop", "Cellular Debris & Ambient RNA Droplet", "muted_ochre", "lab_graphite", {"state": "ambient"}),
        ("drop_state_low_umi_empty_drop", "Low-UMI Unoccupied Droplet Partition", "lab_graphite", "sage_teal", {"state": "empty"}),
        ("drop_state_reagent_droplet_rt", "Reverse-Transcription Ready Singlet Droplet", "slate_blue", "sage_teal", {"state": "singlet"}),
        ("drop_state_ambient_subtract_qc", "Ambient-RNA Corrected Droplet Partition", "sage_teal", "dusty_plum", {"state": "ambient"}),
    ]))

    # 18. Barcoded Poly-A mRNA Capture & Template Switching (25)
    specs.extend(_pack("polya_mrna_capture", "dna-rna-crispr", ["mrna-capture", "poly-a", "cell-barcode", "umi", "reverse-transcription"], ["GO:0006410", "SO:0000234"], [
        ("polya_3prime_barcoded_capture", "3'-Poly-A mRNA Barcoded Poly-dT Capture", "slate_blue", "terracotta", {"mode": "3prime"}),
        ("polya_5prime_template_switch", "5'-Capture Template-Switching Oligo (TSO)", "sage_teal", "terracotta", {"mode": "5prime_tso"}),
        ("polya_full_length_smart_cdna", "Full-Length Smart-Style cDNA Synthesis", "dusty_plum", "sage_teal", {"mode": "full_length"}),
        ("polya_cell_barcode_umi_block", "Modular Read1-CellBarcode-UMI-PolydT Oligo", "slate_blue", "muted_ochre", {"mode": "3prime"}),
        ("polya_mmlv_reverse_transcript", "MMLV Reverse Transcriptase cDNA Extension", "sage_teal", "slate_blue", {"mode": "3prime"}),
        ("polya_non_templated_ccc_tso", "5'-Cap Non-Templated CCC Template Switch", "dusty_plum", "terracotta", {"mode": "5prime_tso"}),
        ("polya_second_strand_pcr_amp", "Second-Strand Synthesis & cDNA Amplification", "slate_blue", "sage_teal", {"mode": "full_length"}),
        ("polya_umi_pcr_deduplication", "UMI-Tagged Single-Molecule mRNA Capture", "muted_ochre", "slate_blue", {"mode": "3prime"}),
        ("polya_long_read_isoform_cdna", "Long-Read Full-Length Isoform Barcoded cDNA", "dusty_plum", "muted_ochre", {"mode": "full_length"}),
        ("polya_internal_intron_priming", "Internal Poly-A Stretch Intronic Priming", "terracotta", "slate_blue", {"mode": "3prime"}),
        ("polya_spatial_surface_capture", "Surface-Tethered Spatial Poly-dT Capture", "sage_teal", "muted_ochre", {"mode": "3prime"}),
        ("polya_tcr_5prime_vdj_capture", "5'-End Immune Receptor V(D)J cDNA Capture", "slate_blue", "terracotta", {"mode": "5prime_tso"}),
        ("polya_stranded_rna_library", "Strand-Specific Barcoded scRNA-seq Construct", "sage_teal", "dusty_plum", {"mode": "full_length"}),
        ("polya_dual_index_library_prep", "Dual-Indexed Barcoded Sequencing Construct", "lab_graphite", "slate_blue", {"mode": "3prime"}),
        ("polya_in_situ_rt_fixed_cell", "In-Situ Fixed-Cell Reverse Transcription", "muted_ochre", "terracotta", {"mode": "3prime"}),
        ("polya_tail_length_profiling", "Single-Cell Poly-A Tail Length Profiling", "dusty_plum", "sage_teal", {"mode": "3prime"}),
        ("polya_total_rna_polyadenylate", "Enzymatic Polyadenylation Total-RNA Capture", "terracotta", "sage_teal", {"mode": "3prime"}),
        ("polya_tso_chimera_prevention", "Locked-Nucleic-Acid TSO 5'-End Capture", "slate_blue", "dusty_plum", {"mode": "5prime_tso"}),
        ("polya_splint_ligation_probe", "Whole-Transcriptome Ligated Probe Capture", "muted_ochre", "slate_blue", {"mode": "full_length"}),
        ("polya_tn5_fragmented_cdna", "Tagmented Barcoded cDNA Library Construct", "terracotta", "muted_ochre", {"mode": "full_length"}),
        ("polya_nuclear_pre_mrna_capture", "Nuclear Pre-mRNA Poly-A & Internal Capture", "dusty_plum", "slate_blue", {"mode": "3prime"}),
        ("polya_nascent_4su_metabolic", "Metabolically Labeled Nascent mRNA Capture", "sage_teal", "terracotta", {"mode": "3prime"}),
        ("polya_alternative_polyadenyl", "Alternative Polyadenylation (APA) 3'-Site", "slate_blue", "muted_ochre", {"mode": "3prime"}),
        ("polya_tso_capped_tss_mapping", "5'-Cap Transcription Start Site (TSS) Capture", "sage_teal", "slate_blue", {"mode": "5prime_tso"}),
        ("polya_barcoded_cdna_purify", "Bead-Purified Full-Length Barcoded cDNA", "lab_graphite", "sage_teal", {"mode": "full_length"}),
    ]))

    # 19. Combinatorial Split-Pool Indexing (25)
    specs.extend(_pack("combinatorial_split_pool", "labware-assays", ["split-pool", "combinatorial-indexing", "sci-rna-seq", "split-seq"], ["EFO:0010550", "OBI:0002631"], [
        ("splitpool_three_round_barcoding", "3-Round Split-and-Pool Combinatorial Indexing", "slate_blue", "terracotta", {"rounds": 3}),
        ("splitpool_two_round_sci_rna", "2-Round Single-Cell Combinatorial Indexing", "sage_teal", "terracotta", {"rounds": 2}),
        ("splitpool_fixed_cell_ligation", "In-Cell Ligation Split-Pool Barcoding", "dusty_plum", "sage_teal", {"rounds": 3}),
        ("splitpool_million_cell_atlas", "Ultra-High-Throughput Million-Cell Split-Pool", "slate_blue", "muted_ochre", {"rounds": 3}),
        ("splitpool_sci_atac_transposon", "Combinatorial Barcoded-Tn5 sci-ATAC Indexing", "terracotta", "slate_blue", {"rounds": 2}),
        ("splitpool_plate_rt_round1", "Round-1 Well-Specific RT Barcoding Plate", "sage_teal", "slate_blue", {"rounds": 3}),
        ("splitpool_ligation_round2_plate", "Round-2 Splint-Ligation Barcoding Plate", "dusty_plum", "terracotta", {"rounds": 3}),
        ("splitpool_pcr_index_round3", "Round-3 Indexed PCR Amplification Plate", "muted_ochre", "slate_blue", {"rounds": 3}),
        ("splitpool_multi_sample_plate1", "Sample-Multiplexed Round-1 Split-Pool Plate", "slate_blue", "sage_teal", {"rounds": 3}),
        ("splitpool_paired_rna_atac_sci", "Joint RNA-ATAC Combinatorial Split-Pool", "dusty_plum", "muted_ochre", {"rounds": 3}),
        ("splitpool_droplet_hybrid_index", "Pre-Indexed Split-Pool + Droplet Hybrid", "terracotta", "sage_teal", {"rounds": 2}),
        ("splitpool_random_hexamer_rt", "Poly-dT + Random-Hexamer Split-Pool RT", "sage_teal", "dusty_plum", {"rounds": 3}),
        ("splitpool_whole_embryo_sci", "Whole-Organism Developmental sci-RNA-seq", "slate_blue", "terracotta", {"rounds": 3}),
        ("splitpool_microbial_split_seq", "Bacterial Single-Cell Split-Pool Indexing", "muted_ochre", "sage_teal", {"rounds": 3}),
        ("splitpool_low_collision_rate", "Low-Collision 3-Level Combinatorial Barcode", "lab_graphite", "slate_blue", {"rounds": 3}),
        ("splitpool_nuclei_methanol_fix", "Fixed-Nuclei Combinatorial Indexing Plates", "dusty_plum", "slate_blue", {"rounds": 2}),
        ("splitpool_perturbation_sci_plex", "Chemical Perturbation Plate-Indexed sci-Plex", "terracotta", "muted_ochre", {"rounds": 3}),
        ("splitpool_spatial_region_punch", "Tissue-Punch Multiplexed Split-Pool Assay", "sage_teal", "terracotta", {"rounds": 3}),
        ("splitpool_histone_cuttag_sci", "Combinatorial Indexed Single-Cell CUT&Tag", "slate_blue", "dusty_plum", {"rounds": 2}),
        ("splitpool_dna_methylation_sci", "Combinatorial Single-Cell Methylome Indexing", "muted_ochre", "dusty_plum", {"rounds": 2}),
        ("splitpool_3d_genome_sci_hic", "Combinatorial Single-Cell Hi-C Indexing", "dusty_plum", "sage_teal", {"rounds": 2}),
        ("splitpool_ffpe_nuclei_indexing", "FFPE-Derived Nuclei Split-Pool Barcoding", "lab_graphite", "terracotta", {"rounds": 3}),
        ("splitpool_sublibrary_aliquots", "Multi-Sublibrary Split-Pool Sequencing Split", "slate_blue", "muted_ochre", {"rounds": 3}),
        ("splitpool_ligation_splint_join", "3-Segment Concatenated Cell-Barcode Read", "sage_teal", "slate_blue", {"rounds": 3}),
        ("splitpool_high_recovery_nuclei", "Instrument-Free Split-Pool Single-Cell Workflow", "terracotta", "slate_blue", {"rounds": 3}),
    ]))

    # 20. Microwell / Picowell Gravity-Settled Capture Arrays (25)
    specs.extend(_pack("microwell_capture_array", "labware-assays", ["microwell-array", "picowell", "gravity-capture", "single-cell"], ["OBI:0002631", "EFO:0008913"], [
        ("microwell_gravity_cell_bead", "Gravity-Settled Microwell Cell & Bead Array", "slate_blue", "terracotta", {"wells": 3}),
        ("microwell_high_density_4well", "High-Density Picowell Single-Cell Array", "sage_teal", "terracotta", {"wells": 4}),
        ("microwell_dialysis_membrane_seal", "Membrane-Sealed In-Well Lysis Microwells", "dusty_plum", "sage_teal", {"wells": 3}),
        ("microwell_magnetic_bead_loading", "Magnetic-Bead Loaded Microwell Capture Chip", "lab_graphite", "slate_blue", {"wells": 4}),
        ("microwell_portable_seq_well", "Portable PDMS Microwell Single-Cell Array", "slate_blue", "sage_teal", {"wells": 3}),
        ("microwell_fragile_granulocyte", "Gentle-Settling Neutrophil Microwell Array", "terracotta", "muted_ochre", {"wells": 3}),
        ("microwell_low_input_biopsy", "Low-Input Clinical Biopsy Microwell Chip", "muted_ochre", "slate_blue", {"wells": 4}),
        ("microwell_imaging_paired_scrna", "Live-Cell Imaging Paired Microwell Array", "sage_teal", "dusty_plum", {"wells": 3}),
        ("microwell_size_exclusion_singlet", "Size-Exclusion Singlet-Trap Picowell Array", "slate_blue", "muted_ochre", {"wells": 4}),
        ("microwell_oil_sealed_partition", "Oil-Sealed Cross-Talk-Free Microwell Chip", "terracotta", "slate_blue", {"wells": 3}),
        ("microwell_targeted_panel_beads", "Targeted mRNA-Panel Bead Microwell Array", "dusty_plum", "terracotta", {"wells": 4}),
        ("microwell_ab_oligo_proteomics", "Surface-Protein & mRNA Co-Capture Microwells", "sage_teal", "terracotta", {"wells": 3}),
        ("microwell_tcr_bcr_immune_wells", "Paired Immune-Receptor Microwell Capture", "slate_blue", "dusty_plum", {"wells": 4}),
        ("microwell_bead_recovery_magnet", "Post-Lysis Magnetic Bead Retrieval Wells", "lab_graphite", "terracotta", {"wells": 3}),
        ("microwell_sub_nanoliter_chamber", "Sub-Nanoliter Reaction Chamber Well Array", "muted_ochre", "sage_teal", {"wells": 4}),
        ("microwell_optical_qc_occupancy", "Optical Bead-Cell Occupancy QC Microwells", "slate_blue", "sage_teal", {"wells": 3}),
        ("microwell_second_strand_random", "Random-Primed Second-Strand Microwell Kit", "dusty_plum", "muted_ochre", {"wells": 4}),
        ("microwell_rare_plasma_cell_cap", "Antibody-Secreting Cell Microwell Array", "terracotta", "sage_teal", {"wells": 3}),
        ("microwell_cytokine_secretion_cap", "Secreted-Cytokine Co-Capture Microwells", "sage_teal", "muted_ochre", {"wells": 4}),
        ("microwell_glass_etched_nanowells", "Etched-Glass Nanowell Single-Cell Array", "lab_graphite", "slate_blue", {"wells": 4}),
        ("microwell_multi_donor_cartridge", "Multiplexed Sample Microwell Cartridge", "slate_blue", "terracotta", {"wells": 3}),
        ("microwell_cell_viability_check", "Pre-Lysis Viability-Verified Microwells", "sage_teal", "slate_blue", {"wells": 3}),
        ("microwell_large_cardiomyocyte", "Large-Diameter Cardiomyocyte Microwell Array", "terracotta", "dusty_plum", {"wells": 3}),
        ("microwell_nuclei_suspension_cap", "Isolated-Nuclei Gravity Microwell Capture", "dusty_plum", "slate_blue", {"wells": 4}),
        ("microwell_minimal_ambient_wash", "Washed Low-Ambient-RNA Microwell Array", "muted_ochre", "terracotta", {"wells": 4}),
    ]))

    # 21. Joint Single-Nucleus Multiome (ATAC + RNA) (25)
    specs.extend(_pack("multiome_nuclei_atac_rna", "dna-rna-crispr", ["single-cell-multiome", "snatac-seq", "snrna-seq", "nuclei"], ["EFO:0030059", "GO:0005634"], [
        ("multiome_joint_atac_rna_nucleus", "Single-Nucleus Joint ATAC & RNA Multiome", "slate_blue", "terracotta", {}),
        ("multiome_enhancer_gene_linkage", "Cis-Regulatory Enhancer-to-Gene Multiome", "sage_teal", "terracotta", {}),
        ("multiome_permeabilized_nucleus", "Digitonin-Permeabilized Multiome Nucleus", "dusty_plum", "sage_teal", {}),
        ("multiome_chromatin_priming_rna", "Chromatin-Primed Pre-Transcriptional Nucleus", "slate_blue", "muted_ochre", {}),
        ("multiome_grn_tf_regulon_link", "Gene-Regulatory Network (GRN) Multiome Pair", "terracotta", "slate_blue", {}),
        ("multiome_frozen_brain_nucleus", "Archived Frozen-Tissue Multiome Nucleus", "dusty_plum", "terracotta", {}),
        ("multiome_dual_barcode_same_cell", "Matched Cell-Barcode ATAC + RNA Pairing", "sage_teal", "slate_blue", {}),
        ("multiome_nuclear_pore_intact", "Intact Nuclear-Envelope Multiome Prep", "slate_blue", "sage_teal", {}),
        ("multiome_pre_mrna_intron_reads", "Intron-Enriched Nuclear RNA + ATAC Nucleus", "muted_ochre", "slate_blue", {}),
        ("multiome_pioneer_tf_opening", "Pioneer Transcription Factor Multiome State", "terracotta", "muted_ochre", {}),
        ("multiome_super_enhancer_burst", "Super-Enhancer Accessibility & RNA Burst", "dusty_plum", "muted_ochre", {}),
        ("multiome_bivalent_poised_locus", "Poised Bivalent Chromatin Multiome Nucleus", "slate_blue", "dusty_plum", {}),
        ("multiome_cardiomyocyte_multiome", "Adult Cardiomyocyte Multiome Nucleus", "terracotta", "sage_teal", {}),
        ("multiome_hepatocyte_polyploid", "Polyploid Hepatocyte Joint Multiome Nucleus", "muted_ochre", "terracotta", {}),
        ("multiome_neural_lineage_multiome", "Cortical Neurogenesis ATAC+RNA Multiome", "dusty_plum", "sage_teal", {}),
        ("multiome_hematopoietic_fate", "Hematopoietic Lineage-Priming Multiome", "sage_teal", "terracotta", {}),
        ("multiome_tumor_plasticity_state", "Cancer Epigenetic-Transcriptional Plasticity", "terracotta", "dusty_plum", {}),
        ("multiome_t_cell_exhaustion_epi", "Exhausted T-Cell Chromatin-RNA Multiome", "slate_blue", "terracotta", {}),
        ("multiome_peak_to_gene_corr", "Peak-to-Gene Correlation Multiome Nucleus", "sage_teal", "muted_ochre", {}),
        ("multiome_snare_share_droplet", "Paired Chromatin-Transcriptome Nucleus", "dusty_plum", "slate_blue", {}),
        ("multiome_tri_omic_rna_atac_adt", "Trimodal RNA + ATAC + Surface Protein Cell", "slate_blue", "sage_teal", {}),
        ("multiome_mitochondrial_dna_atac", "mtDNA Lineage + ATAC + RNA Multiome", "muted_ochre", "dusty_plum", {}),
        ("multiome_fetal_organ_atlas", "Developmental Multiome Nuclei Atlas Unit", "sage_teal", "dusty_plum", {}),
        ("multiome_gwas_fine_mapping_nuc", "Non-Coding GWAS Variant Multiome Nucleus", "slate_blue", "terracotta", {}),
        ("multiome_qc_tss_umi_paired", "Paired TSS-Enrichment & UMI Multiome QC", "lab_graphite", "slate_blue", {}),
    ]))

    # 22. Tn5 Transposase Chromatin Tagmentation (scATAC-seq) (25)
    specs.extend(_pack("tn5_tagmentation_chromatin", "dna-rna-crispr", ["scatac-seq", "tn5-transposase", "chromatin-accessibility"], ["EFO:0010891", "GO:0000785"], [
        ("tn5_open_chromatin_tagment", "Hyperactive Tn5 Open-Chromatin Tagmentation", "slate_blue", "terracotta", {"mode": "open_linker"}),
        ("tn5_tf_motif_footprinting", "scATAC-seq Transcription Factor Footprinting", "sage_teal", "terracotta", {"mode": "footprint"}),
        ("tn5_nucleosome_free_region", "Nucleosome-Free Region (NFR) Tn5 Insertion", "dusty_plum", "sage_teal", {"mode": "open_linker"}),
        ("tn5_fragment_size_periodicity", "Nucleosomal Fragment-Size Ladder (scATAC)", "slate_blue", "muted_ochre", {"mode": "fragment_ladder"}),
        ("tn5_p5_p7_adapter_transposome", "Adapter-Loaded Tn5 Transposome Dimer", "terracotta", "slate_blue", {"mode": "open_linker"}),
        ("tn5_tss_promoter_accessibility", "Transcription Start Site Open-Chromatin Peak", "sage_teal", "slate_blue", {"mode": "footprint"}),
        ("tn5_distal_enhancer_peak_cut", "Distal Enhancer Accessible-Chromatin Cut", "dusty_plum", "terracotta", {"mode": "open_linker"}),
        ("tn5_ctcf_insulator_footprint", "CTCF Insulator Motif Protection Footprint", "muted_ochre", "slate_blue", {"mode": "footprint"}),
        ("tn5_heterochromatin_steric_blk", "Condensed Heterochromatin Tn5 Exclusion", "lab_graphite", "terracotta", {"mode": "open_linker"}),
        ("tn5_protein_a_cuttag_tether", "Protein-A-Tn5 Antibody-Tethered CUT&Tag", "dusty_plum", "muted_ochre", {"mode": "footprint"}),
        ("tn5_h3k27ac_active_enhancer", "H3K27ac Active-Enhancer Targeted Tn5 Cut", "sage_teal", "muted_ochre", {"mode": "footprint"}),
        ("tn5_h3k27me3_polycomb_cuttag", "H3K27me3 Repressive-Domain CUT&Tag Tn5", "terracotta", "dusty_plum", {"mode": "open_linker"}),
        ("tn5_h3k4me3_promoter_cuttag", "H3K4me3 Promoter-Specific scCUT&Tag Tn5", "slate_blue", "sage_teal", {"mode": "footprint"}),
        ("tn5_barcoded_combinatorial_t5", "Indexed Barcoded-Tn5 Transposome Complex", "muted_ochre", "terracotta", {"mode": "open_linker"}),
        ("tn5_rna_dna_hybrid_tagment", "RNA/DNA Hybrid Strand Tn5 Tagmentation", "dusty_plum", "sage_teal", {"mode": "open_linker"}),
        ("tn5_co_accessibility_cicero", "Cis-Co-Accessible Enhancer-Promoter Pair", "slate_blue", "terracotta", {"mode": "fragment_ladder"}),
        ("tn5_chromvar_motif_deviation", "Single-Cell TF Motif Accessibility Score", "sage_teal", "terracotta", {"mode": "footprint"}),
        ("tn5_mt_scatac_lineage_clone", "Mitochondrial-Retaining mt-scATAC Tagment", "terracotta", "muted_ochre", {"mode": "open_linker"}),
        ("tn5_copy_number_scatac_bin", "Single-Cell Copy-Number Profiling via ATAC", "lab_graphite", "slate_blue", {"mode": "fragment_ladder"}),
        ("tn5_asap_seq_fixed_chromatin", "Fixed-Cell Surface-Protein + ATAC Tagment", "slate_blue", "dusty_plum", {"mode": "open_linker"}),
        ("tn5_sperm_protamine_chromatin", "Specialized Chromatin Remodeling Tn5 Assay", "muted_ochre", "slate_blue", {"mode": "open_linker"}),
        ("tn5_double_strand_9bp_duplic", "9-bp Staggered Tn5 Transposition Cut", "sage_teal", "slate_blue", {"mode": "open_linker"}),
        ("tn5_spatial_in_situ_tagment", "In-Situ Tissue Section Tn5 Tagmentation", "dusty_plum", "terracotta", {"mode": "open_linker"}),
        ("tn5_gene_activity_score_agg", "Promoter-Body Gene-Activity ATAC Score", "slate_blue", "muted_ochre", {"mode": "fragment_ladder"}),
        ("tn5_frip_peak_enrichment_qc", "Fraction-of-Reads-in-Peaks (FRiP) QC", "lab_graphite", "sage_teal", {"mode": "fragment_ladder"}),
    ]))

    # 23. CITE-seq Oligo-Barcoded Antibodies (25)
    specs.extend(_pack("cite_seq_antibody_oligo", "receptors-membranes", ["cite-seq", "adt", "surface-proteomics", "antibody-oligo"], ["EFO:0009294", "GO:0005886"], [
        ("cite_seq_dual_adt_membrane", "CITE-seq Oligo-Barcoded Surface Antibodies", "slate_blue", "terracotta", {"n_abs": 2}),
        ("cite_seq_single_adt_conjugate", "Single Antibody-Derived Tag (ADT) Conjugate", "sage_teal", "terracotta", {"n_abs": 1}),
        ("cite_seq_high_plex_trio_adt", "Multiplexed 3-Epitope CITE-seq Panel", "dusty_plum", "sage_teal", {"n_abs": 3}),
        ("cite_seq_cd4_cd8_tcell_panel", "CD4/CD8 T-Cell Lineage CITE-seq Antibodies", "slate_blue", "sage_teal", {"n_abs": 2}),
        ("cite_seq_cd45ra_cd45ro_isoform", "CD45RA/CD45RO Splice-Isoform ADT Pair", "terracotta", "slate_blue", {"n_abs": 2}),
        ("cite_seq_polya_capture_tail", "Poly-A Tailed Antibody-Oligo Conjugate", "muted_ochre", "slate_blue", {"n_abs": 1}),
        ("cite_seq_capture_seq_direct", "Direct Capture-Sequence Antibody-Oligo", "dusty_plum", "terracotta", {"n_abs": 2}),
        ("cite_seq_isotype_control_adt", "Background Isotype-Control ADT Antibody", "lab_graphite", "slate_blue", {"n_abs": 1}),
        ("cite_seq_phospho_intracellular", "Intracellular Phospho-Protein Oligo-Antibody", "terracotta", "muted_ochre", {"n_abs": 2}),
        ("cite_seq_pd1_tim3_lag3_panel", "Checkpoint Receptor Exhaustion ADT Panel", "dusty_plum", "terracotta", {"n_abs": 3}),
        ("cite_seq_bcell_cd19_cd20_igd", "B-Cell Differentiation Surface ADT Panel", "slate_blue", "dusty_plum", {"n_abs": 3}),
        ("cite_seq_myeloid_cd14_cd16", "Monocyte CD14/CD16 Surface ADT Pair", "sage_teal", "muted_ochre", {"n_abs": 2}),
        ("cite_seq_nk_cd56_cd16_adt", "NK-Cell CD56/CD16 Phenotyping ADT Pair", "sage_teal", "terracotta", {"n_abs": 2}),
        ("cite_seq_pmhc_dextramer_oligo", "Oligo-Barcoded Peptide-MHC Antigen Multimer", "terracotta", "sage_teal", {"n_abs": 2}),
        ("cite_seq_dogma_seq_trimodal", "Trimodal Surface-ADT + ATAC + RNA Assay", "dusty_plum", "sage_teal", {"n_abs": 3}),
        ("cite_seq_asap_seq_atac_adt", "Surface-Protein & Chromatin Bridge ADT", "slate_blue", "terracotta", {"n_abs": 2}),
        ("cite_seq_streptavidin_biotin", "Streptavidin-Biotin Oligo-Antibody Linker", "muted_ochre", "terracotta", {"n_abs": 1}),
        ("cite_seq_disulfide_cleavable", "Cleavable Disulfide-Linked ADT Conjugate", "sage_teal", "slate_blue", {"n_abs": 1}),
        ("cite_seq_glycan_lectin_oligo", "Oligo-Barcoded Lectin Glycome Profiling", "muted_ochre", "dusty_plum", {"n_abs": 2}),
        ("cite_seq_dsb_background_norm", "Denoised & Scaled-by-Background ADT Signal", "lab_graphite", "sage_teal", {"n_abs": 2}),
        ("cite_seq_wnn_modality_weight", "Weighted Nearest-Neighbor RNA+ADT Fusion", "slate_blue", "muted_ochre", {"n_abs": 3}),
        ("cite_seq_spatial_adt_co_map", "Spatial CITE-seq Tissue-Surface ADT Panel", "terracotta", "slate_blue", {"n_abs": 3}),
        ("cite_seq_fc_block_specificity", "Fc-Receptor Blocked Specific ADT Staining", "sage_teal", "dusty_plum", {"n_abs": 2}),
        ("cite_seq_titrated_antibody_mix", "Titrated 200-Plex CITE-seq Antibody Cocktail", "dusty_plum", "muted_ochre", {"n_abs": 3}),
        ("cite_seq_nanobody_oligo_tag", "Single-Domain Nanobody-Oligo ADT Probe", "slate_blue", "sage_teal", {"n_abs": 1}),
    ]))

    # 24. Cell Hashing & Sample Multiplexing (HTOs) (25)
    specs.extend(_pack("cell_hashing_multiplex", "cells-immune", ["cell-hashing", "sample-multiplexing", "hto", "demultiplexing"], ["OBI:0002631", "EFO:0008913"], [
        ("hash_hto_three_donor_pool", "Cell Hashing Multi-Donor Sample Multiplexing", "slate_blue", "terracotta", {}),
        ("hash_lipid_anchor_universal", "Universal Lipid-Anchored Oligo Cell Hashing", "sage_teal", "terracotta", {}),
        ("hash_cholesterol_modified_oligo", "Cholesterol-Oligo Membrane Tag Multiplexing", "dusty_plum", "sage_teal", {}),
        ("hash_b2m_cd298_antibody_hto", "Ubiquitous Surface-Antibody Hashtag Oligo", "slate_blue", "muted_ochre", {}),
        ("hash_nuclear_pore_lmo_nuclei", "Single-Nucleus Nuclear-Hash Multiplexing", "dusty_plum", "terracotta", {}),
        ("hash_genetic_snp_demultiplex", "Natural Genetic-SNP Donor Demultiplexing", "sage_teal", "slate_blue", {}),
        ("hash_superloaded_doublet_id", "Super-Loaded Lane Inter-Sample Doublet ID", "terracotta", "slate_blue", {}),
        ("hash_drug_screen_condition_pool", "Perturbation Condition Hashtag Pooling", "muted_ochre", "sage_teal", {}),
        ("hash_timepoint_longitudinal", "Longitudinal Timepoint Multiplexed Pool", "slate_blue", "sage_teal", {}),
        ("hash_tumor_blood_paired_hash", "Matched Tumor-PBMC Sample Hashing Pool", "terracotta", "dusty_plum", {}),
        ("hash_click_chemistry_amine_tag", "Covalent Amine-Reactive Chemical Cell Hash", "muted_ochre", "terracotta", {}),
        ("hash_concanavalin_a_nuclei_tag", "Concanavalin-A Lectin Nuclei Multiplexing", "sage_teal", "muted_ochre", {}),
        ("hash_species_mixing_barnyard", "Multi-Species Multiplexed QC Pool", "dusty_plum", "muted_ochre", {}),
        ("hash_batch_confounding_control", "Batch-Balanced Multiplexed Cohort Pooling", "lab_graphite", "slate_blue", {}),
        ("hash_organoid_clone_multiplex", "Multi-Lineage Organoid Clone Hashing", "slate_blue", "dusty_plum", {}),
        ("hash_biopsy_region_spatial_tag", "Anatomical Region-Tagged Cell Suspension", "sage_teal", "terracotta", {}),
        ("hash_fixed_cell_probe_multiplex", "Fixed-Cell Probe-Barcoded Sample Multiplex", "muted_ochre", "slate_blue", {}),
        ("hash_atac_nuclear_hashing", "scATAC-seq Nuclear Hashtag Multiplexing", "terracotta", "sage_teal", {}),
        ("hash_multiome_donor_pooling", "Multiome Nuclei Cohort Demultiplexing", "dusty_plum", "slate_blue", {}),
        ("hash_low_hto_negative_filter", "Unassigned Negative-HTO Droplet Filtering", "lab_graphite", "terracotta", {}),
        ("hash_probabilistic_demux_model", "Gaussian-Mixture HTO Demultiplexing Model", "slate_blue", "terracotta", {}),
        ("hash_ambient_hto_correction", "Ambient Hashtag-Oligo Swapping Correction", "sage_teal", "muted_ochre", {}),
        ("hash_clinical_trial_arm_pool", "Treatment-vs-Control Multiplexed Trial Pool", "terracotta", "slate_blue", {}),
        ("hash_sorted_subpopulation_tag", "FACS-Sorted Subset Re-Pooled Hashing", "dusty_plum", "sage_teal", {}),
        ("hash_96_plex_plate_multiplex", "High-Plex Multi-Well Sample Barcoding Pool", "lab_graphite", "sage_teal", {}),
    ]))

    # 25. Perturb-seq CRISPR Guide RNA Capture (25)
    specs.extend(_pack("perturb_seq_guide_capture", "dna-rna-crispr", ["perturb-seq", "crispr-screen", "sgrna-capture", "functional-genomics"], ["EFO:0022868", "GO:0006355"], [
        ("perturb_direct_sgrna_capture", "Perturb-seq Direct sgRNA Stem-Loop Capture", "slate_blue", "terracotta", {"mode": "direct_capture"}),
        ("perturb_crispri_krab_repress", "CRISPRi dCas9-KRAB Transcriptional Perturb-seq", "dusty_plum", "terracotta", {"mode": "crispri"}),
        ("perturb_crispra_vp64_activate", "CRISPRa dCas9-VP64 Activation Perturb-seq", "sage_teal", "muted_ochre", {"mode": "crispra"}),
        ("perturb_base_editor_screen", "Cytosine/Adenine Base-Editor Perturb-seq", "muted_ochre", "terracotta", {"mode": "base_edit"}),
        ("perturb_cas9_knockout_ko", "Cas9 Nuclease Knockout Perturb-seq Screen", "terracotta", "slate_blue", {"mode": "direct_capture"}),
        ("perturb_crop_seq_3ltr_polya", "3'-LTR Polyadenylated Guide-RNA Capture", "slate_blue", "sage_teal", {"mode": "direct_capture"}),
        ("perturb_dual_guide_epistasis", "Dual-sgRNA Genetic Interaction Perturb-seq", "dusty_plum", "sage_teal", {"mode": "crispri"}),
        ("perturb_genome_scale_essent", "Genome-Scale Essential-Gene Perturb-seq", "slate_blue", "muted_ochre", {"mode": "crispri"}),
        ("perturb_high_moi_combinatorial", "High-MOI Multiplexed Enhancer Perturb-seq", "terracotta", "sage_teal", {"mode": "crispri"}),
        ("perturb_cas13_rna_knockdown", "Cas13d Direct RNA-Knockdown Perturb-seq", "sage_teal", "dusty_plum", {"mode": "direct_capture"}),
        ("perturb_prime_editing_screen", "Prime-Editing pegRNA Single-Cell Screen", "muted_ochre", "slate_blue", {"mode": "base_edit"}),
        ("perturb_eccite_seq_protein", "Expanded CRISPR + CITE-seq Surface Readout", "slate_blue", "terracotta", {"mode": "direct_capture"}),
        ("perturb_spear_atac_chromatin", "Perturb-ATAC Chromatin-Readout CRISPR Screen", "dusty_plum", "terracotta", {"mode": "crispri"}),
        ("perturb_in_vivo_tissue_screen", "In-Vivo Lentiviral Tissue Perturb-seq", "terracotta", "muted_ochre", {"mode": "direct_capture"}),
        ("perturb_optical_in_situ_screen", "Spatial In-Situ Optical Perturb-seq Readout", "sage_teal", "terracotta", {"mode": "direct_capture"}),
        ("perturb_non_targeting_control", "Non-Targeting Control sgRNA Reference Cell", "lab_graphite", "slate_blue", {"mode": "direct_capture"}),
        ("perturb_enhancer_silencing_cis", "Cis-Enhancer CRISPRi Silencing Perturb-seq", "dusty_plum", "muted_ochre", {"mode": "crispri"}),
        ("perturb_tf_overexpression_orf", "Barcoded ORF Overexpression Perturb-seq", "sage_teal", "slate_blue", {"mode": "crispra"}),
        ("perturb_mixscape_escaper_qc", "Perturbation-Score Escaper-Cell Filtering", "lab_graphite", "terracotta", {"mode": "direct_capture"}),
        ("perturb_t_cell_activation_scr", "Primary Human T-Cell CRISPR Perturb-seq", "slate_blue", "sage_teal", {"mode": "direct_capture"}),
        ("perturb_ipsc_neuron_differen", "iPSC-Derived Neuron Differentiation Screen", "dusty_plum", "sage_teal", {"mode": "crispri"}),
        ("perturb_coding_variant_tile", "Saturation Variant-Tiling Base-Edit Screen", "muted_ochre", "dusty_plum", {"mode": "base_edit"}),
        ("perturb_splicing_factor_screen", "RNA-Splicing Regulator Perturb-seq Screen", "terracotta", "slate_blue", {"mode": "crispri"}),
        ("perturb_synthetic_lethal_pair", "Synthetic-Lethal Dual-Target Perturb-seq", "terracotta", "dusty_plum", {"mode": "direct_capture"}),
        ("perturb_epigenetic_writer_off", "CRISPRoff Epigenetic Memory Perturb-seq", "dusty_plum", "slate_blue", {"mode": "crispri"}),
    ]))

    # 26. Single-Cell V(D)J Immune Receptor Repertoire (25)
    specs.extend(_pack("tcr_bcr_vdj_repertoire", "proteins-molecules", ["vdj-repertoire", "tcr-seq", "bcr-seq", "clonotype"], ["GO:0002376", "EFO:0030003"], [
        ("vdj_paired_tcr_alpha_beta", "Single-Cell Paired TCR Alpha/Beta Repertoire", "slate_blue", "terracotta", {"receptor": "tcr"}),
        ("vdj_paired_bcr_heavy_light", "Single-Cell Paired BCR Heavy/Light Repertoire", "sage_teal", "terracotta", {"receptor": "bcr"}),
        ("vdj_clonotype_expansion_bars", "Clonal Expansion & Rank-Abundance Repertoire", "dusty_plum", "sage_teal", {"receptor": "clonotype_bars"}),
        ("vdj_cdr3_hypervariable_loop", "CDR3 Hypervariable Junction Clonotype Sequence", "terracotta", "slate_blue", {"receptor": "tcr"}),
        ("vdj_gamma_delta_tcr_pair", "Single-Cell Paired Gamma/Delta TCR Repertoire", "muted_ochre", "slate_blue", {"receptor": "tcr"}),
        ("vdj_bcr_somatic_hypermutation", "BCR Somatic Hypermutation Lineage Tree", "dusty_plum", "terracotta", {"receptor": "bcr"}),
        ("vdj_bcr_isotype_class_switch", "Single-Cell BCR IgM/IgG/IgA Isotype Switch", "sage_teal", "muted_ochre", {"receptor": "clonotype_bars"}),
        ("vdj_tumor_infiltrating_clones", "Expanded Tumor-Infiltrating T-Cell Clonotypes", "terracotta", "sage_teal", {"receptor": "clonotype_bars"}),
        ("vdj_bystander_vs_neoantigen", "Neoantigen-Reactive TCR Clonotype Pairing", "slate_blue", "muted_ochre", {"receptor": "tcr"}),
        ("vdj_antigen_specificity_libra", "Antigen-Barcoded BCR Specificity Profiling", "sage_teal", "dusty_plum", {"receptor": "bcr"}),
        ("vdj_public_clonotype_sharing", "Public Shared TCR Clonotype Across Donors", "slate_blue", "sage_teal", {"receptor": "clonotype_bars"}),
        ("vdj_clonal_diversity_shannon", "Repertoire Clonality & Shannon Entropy Index", "lab_graphite", "slate_blue", {"receptor": "clonotype_bars"}),
        ("vdj_mait_invariant_tcr_alpha", "Invariant MAIT-Cell TRAV1-2 TCR Pairing", "muted_ochre", "sage_teal", {"receptor": "tcr"}),
        ("vdj_inkt_semi_invariant_tcr", "Semi-Invariant iNKT-Cell Paired TCR", "dusty_plum", "sage_teal", {"receptor": "tcr"}),
        ("vdj_treg_repertoire_overlap", "Treg vs Effector T-Cell Clonotype Overlap", "sage_teal", "slate_blue", {"receptor": "clonotype_bars"}),
        ("vdj_spatial_bcell_plasma_clone", "Spatially Mapped B-Cell & Plasma Clonotypes", "dusty_plum", "muted_ochre", {"receptor": "bcr"}),
        ("vdj_longitudinal_clone_track", "Pre- vs Post-Therapy Clonotype Tracking", "slate_blue", "terracotta", {"receptor": "clonotype_bars"}),
        ("vdj_dual_tcr_alpha_expression", "Dual-TCR-Alpha Chain Single-Cell Capture", "terracotta", "muted_ochre", {"receptor": "tcr"}),
        ("vdj_germinal_center_affinity", "Affinity-Matured Germinal Center BCR Clone", "sage_teal", "terracotta", {"receptor": "bcr"}),
        ("vdj_car_t_endogenous_tcr", "Endogenous TCR + CAR Transgene Co-Capture", "slate_blue", "dusty_plum", {"receptor": "tcr"}),
        ("vdj_autoimmune_autoreactive", "Autoreactive Synovial T-Cell Clonotype", "terracotta", "dusty_plum", {"receptor": "tcr"}),
        ("vdj_vaccine_recall_memory_b", "Vaccine-Induced Memory B-Cell Clonotypes", "sage_teal", "slate_blue", {"receptor": "clonotype_bars"}),
        ("vdj_5prime_targeted_enrich", "5'-Targeted Nested-PCR V(D)J Enrichment", "lab_graphite", "terracotta", {"receptor": "tcr"}),
        ("vdj_non_productive_out_frame", "Productive vs Non-Productive V(D)J QC Filter", "lab_graphite", "muted_ochre", {"receptor": "clonotype_bars"}),
        ("vdj_convergent_cdr3_motif", "Convergent Epitope-Binding CDR3 Motif", "dusty_plum", "slate_blue", {"receptor": "tcr"}),
    ]))

    # 27. Multiplexed Spatial Proteomics (Cyclic IF / Mass-Tag) (25)
    specs.extend(_pack("spatial_proteomics_multiplex", "receptors-membranes", ["spatial-proteomics", "cyclic-if", "mass-tag", "multiplex-imaging"], ["EFO:0030005", "OBI:0003109"], [
        ("sprot_cyclic_immunofluorescence", "Cyclic Immunofluorescence (CyCIF) Tissue Assay", "slate_blue", "terracotta", {"mode": "cyclic_if"}),
        ("sprot_lanthanide_mass_imaging", "Metal-Isotope Imaging Mass Cytometry (IMC)", "dusty_plum", "sage_teal", {"mode": "mass_tag"}),
        ("sprot_dna_barcoded_ab_cycles", "DNA-Barcoded Multiplex Antibody Spatial Cycles", "sage_teal", "terracotta", {"mode": "dna_barcoded_ab"}),
        ("sprot_ion_beam_multiplex_mibi", "Multiplexed Ion-Beam Tissue Protein Imaging", "muted_ochre", "slate_blue", {"mode": "mass_tag"}),
        ("sprot_photobleach_strip_cycle", "Iterative Stain-Image-Bleach Protein Cycles", "slate_blue", "sage_teal", {"mode": "cyclic_if"}),
        ("sprot_oligo_reporter_exchange", "Fluorescent Reporter-Oligo Exchange Proteomics", "dusty_plum", "terracotta", {"mode": "dna_barcoded_ab"}),
        ("sprot_40_plex_immune_tme_panel", "40-Plex Tumor-Immune Spatial Protein Panel", "terracotta", "slate_blue", {"mode": "cyclic_if"}),
        ("sprot_phospho_signaling_map", "Spatial Phospho-Protein Signaling Tissue Map", "terracotta", "muted_ochre", {"mode": "cyclic_if"}),
        ("sprot_tcell_checkpoint_protein", "Spatial PD-1/PD-L1/CD8 Protein Co-Mapping", "slate_blue", "terracotta", {"mode": "dna_barcoded_ab"}),
        ("sprot_ffpe_antigen_retrieval", "FFPE Multiplexed Antibody Spatial Proteomics", "muted_ochre", "terracotta", {"mode": "cyclic_if"}),
        ("sprot_subcellular_organelle_if", "Subcellular Organelle Marker Multiplex IF", "sage_teal", "dusty_plum", {"mode": "cyclic_if"}),
        ("sprot_laser_ablation_plume_imc", "Laser-Ablation Heavy-Metal Tagged Antibodies", "lab_graphite", "terracotta", {"mode": "mass_tag"}),
        ("sprot_rna_protein_co_detection", "Co-Registered Spatial RNA & Protein Panel", "dusty_plum", "sage_teal", {"mode": "dna_barcoded_ab"}),
        ("sprot_autofluorescence_subtr", "Autofluorescence-Subtracted Tissue Imaging", "lab_graphite", "slate_blue", {"mode": "cyclic_if"}),
        ("sprot_spectral_unmixing_panel", "Spectral-Unmixed 8-Color Tissue Immunofluor", "slate_blue", "muted_ochre", {"mode": "cyclic_if"}),
        ("sprot_photocleavable_oligo_roi", "UV-Photocleavable ROI Spatial Protein Tags", "muted_ochre", "sage_teal", {"mode": "dna_barcoded_ab"}),
        ("sprot_myeloid_macrophage_panel", "CD68/CD163/HLA-DR Spatial Macrophage Panel", "sage_teal", "terracotta", {"mode": "mass_tag"}),
        ("sprot_stromal_sma_collagen_if", "alpha-SMA/FAP/Collagen Spatial Stroma Panel", "muted_ochre", "dusty_plum", {"mode": "cyclic_if"}),
        ("sprot_vascular_cd31_pnad_map", "CD31/PNAd Vascular-Endothelial Protein Map", "terracotta", "sage_teal", {"mode": "cyclic_if"}),
        ("sprot_proliferation_ki67_panel", "Ki-67/p53/Caspase-3 Spatial Cell-State Panel", "dusty_plum", "slate_blue", {"mode": "mass_tag"}),
        ("sprot_laser_capture_deep_ms", "Deep Visual Proteomics Laser-Microdissection", "lab_graphite", "muted_ochre", {"mode": "mass_tag"}),
        ("sprot_cleavable_fluor_tcep", "TCEP-Cleavable Fluorophore Antibody Cycles", "sage_teal", "slate_blue", {"mode": "dna_barcoded_ab"}),
        ("sprot_whole_slide_tma_multiplex", "Whole-Slide Tissue-Microarray Multiplex IF", "slate_blue", "dusty_plum", {"mode": "cyclic_if"}),
        ("sprot_extracellular_matrix_map", "Multiplexed Spatial ECM Protein Mapping", "muted_ochre", "slate_blue", {"mode": "mass_tag"}),
        ("sprot_proximity_ligation_ppi", "In-Situ Proximity Ligation Protein Complex", "terracotta", "dusty_plum", {"mode": "dna_barcoded_ab"}),
    ]))

    # 28. Spatial Epigenomics & Deterministic Cross-Channel Barcoding (25)
    specs.extend(_pack("spatial_epigenomics_cuttag", "dna-rna-crispr", ["spatial-atac", "spatial-cuttag", "deterministic-barcoding", "epigenomics"], ["EFO:0030005", "GO:0000785"], [
        ("sepi_dbit_cross_channel_grid", "Deterministic Cross-Channel Spatial Barcoding", "slate_blue", "terracotta", {}),
        ("sepi_spatial_atac_tissue_grid", "Spatial ATAC-seq Microfluidic Barcoding Chip", "sage_teal", "terracotta", {}),
        ("sepi_spatial_cuttag_histone", "Spatial CUT&Tag Histone Modification Grid", "dusty_plum", "sage_teal", {}),
        ("sepi_spatial_atac_rna_co_map", "Joint Spatial ATAC & RNA Cross-Channel Map", "slate_blue", "muted_ochre", {}),
        ("sepi_spatial_h3k27ac_enhancer", "Spatial H3K27ac Active-Enhancer Tissue Map", "muted_ochre", "terracotta", {}),
        ("sepi_spatial_h3k27me3_repress", "Spatial H3K27me3 Polycomb Silencing Map", "terracotta", "dusty_plum", {}),
        ("sepi_spatial_h3k4me3_promoter", "Spatial H3K4me3 Active-Promoter Tissue Map", "sage_teal", "slate_blue", {}),
        ("sepi_spatial_cite_rna_dbit", "Spatial CITE-seq + RNA Orthogonal Channels", "slate_blue", "sage_teal", {}),
        ("sepi_ten_micron_microchannels", "10-Micron Orthogonal Microfluidic Channels", "lab_graphite", "slate_blue", {}),
        ("sepi_twenty_micron_barcoding", "20-Micron Deterministic A/B Barcode Grid", "lab_graphite", "terracotta", {}),
        ("sepi_fifty_micron_whole_organ", "50-Micron Whole-Embryo Cross-Channel Grid", "muted_ochre", "sage_teal", {}),
        ("sepi_spatial_tf_cuttag_binding", "Spatial Transcription-Factor CUT&Tag Grid", "dusty_plum", "terracotta", {}),
        ("sepi_spatial_methylation_grid", "Spatial DNA-Methylation Barcoding Matrix", "slate_blue", "dusty_plum", {}),
        ("sepi_spatial_r_loop_chromatin", "Spatial R-Loop Chromatin Cross-Channel Assay", "terracotta", "sage_teal", {}),
        ("sepi_spatial_tri_omic_epi_prot", "Spatial Tri-Omic Epigenome-RNA-Protein Grid", "dusty_plum", "muted_ochre", {}),
        ("sepi_brain_cortex_spatial_atac", "Cortical Layer Spatial Chromatin Accessibility", "slate_blue", "terracotta", {}),
        ("sepi_tonsil_gc_spatial_cuttag", "Lymphoid Germinal Center Spatial CUT&Tag", "sage_teal", "dusty_plum", {}),
        ("sepi_tumor_enhancer_rewiring", "Intratumoral Enhancer-Rewiring Spatial Grid", "terracotta", "muted_ochre", {}),
        ("sepi_ligation_a_b_pixel_join", "In-Tissue Ligation of Orthogonal A/B Barcodes", "muted_ochre", "slate_blue", {}),
        ("sepi_embryo_organogenesis_epi", "Embryonic Organogenesis Spatial ATAC Grid", "sage_teal", "terracotta", {}),
        ("sepi_spatial_total_rna_dbit", "Spatial Total-RNA Cross-Channel Barcoding", "slate_blue", "sage_teal", {}),
        ("sepi_spatial_atac_fragment_qc", "Spatial ATAC Pixel Fragment-Density Grid", "lab_graphite", "sage_teal", {}),
        ("sepi_spatial_chromatin_domain", "Spatially Segregated Chromatin State Domains", "dusty_plum", "slate_blue", {}),
        ("sepi_in_situ_tn5_barcode_flow", "In-Situ Tn5 + Microfluidic Barcode Flow", "terracotta", "slate_blue", {}),
        ("sepi_dual_histone_multiplex", "Multiplexed Dual-Histone Spatial CUT&Tag", "sage_teal", "muted_ochre", {}),
    ]))

    # 29. UMAP / t-SNE Latent Manifold Clusters (25)
    specs.extend(_pack("umap_manifold_clusters", "signaling-arrows", ["umap", "clustering", "manifold-embedding", "single-cell-atlas"], ["OBI:0002631", "EFO:0008913"], [
        ("umap_three_cluster_embedding", "2D UMAP Single-Cell Cluster Manifold", "slate_blue", "terracotta", {"clusters": 3}),
        ("umap_four_cluster_atlas_map", "Multi-Lineage 4-Cluster Cell Atlas UMAP", "sage_teal", "terracotta", {"clusters": 4}),
        ("umap_leiden_community_islands", "Leiden Graph-Clustered Single-Cell UMAP", "dusty_plum", "sage_teal", {"clusters": 3}),
        ("umap_rare_cell_island_detect", "Rare Cell-Type Micro-Cluster UMAP Island", "terracotta", "slate_blue", {"clusters": 4}),
        ("umap_pbmc_immune_atlas_map", "PBMC Major Immune Lineage UMAP Manifold", "slate_blue", "sage_teal", {"clusters": 4}),
        ("umap_tme_cell_state_clusters", "Tumor Microenvironment Cell-State UMAP", "terracotta", "muted_ochre", {"clusters": 4}),
        ("umap_tsne_perplexity_islands", "t-SNE Local-Neighborhood Cluster Embedding", "dusty_plum", "muted_ochre", {"clusters": 3}),
        ("umap_force_directed_fa2_graph", "Force-Directed kNN Single-Cell Graph Layout", "sage_teal", "dusty_plum", {"clusters": 3}),
        ("umap_phate_diffusion_manifold", "Diffusion-Potential Cell-State Manifold", "slate_blue", "dusty_plum", {"clusters": 3}),
        ("umap_wnn_multimodal_joint_map", "Joint RNA+ADT Weighted-NN UMAP Manifold", "sage_teal", "terracotta", {"clusters": 4}),
        ("umap_scatac_lsi_chromatin_map", "LSI-Reduced scATAC-seq Chromatin UMAP", "muted_ochre", "slate_blue", {"clusters": 3}),
        ("umap_spatial_domain_embedding", "Spatially Aware Latent-Domain UMAP", "dusty_plum", "terracotta", {"clusters": 4}),
        ("umap_gene_module_feature_plot", "Marker-Gene Expression Feature-Overlay UMAP", "slate_blue", "terracotta", {"clusters": 3}),
        ("umap_density_contour_kde_map", "Cell-Density Contour Kernel-Estimate UMAP", "sage_teal", "slate_blue", {"clusters": 3}),
        ("umap_subcluster_t_cell_states", "Fine-Grained T-Cell Subcluster UMAP", "terracotta", "sage_teal", {"clusters": 4}),
        ("umap_perturb_phenotype_islands", "Perturb-seq Guide-Phenotype Cluster UMAP", "dusty_plum", "slate_blue", {"clusters": 4}),
        ("umap_vae_latent_space_scvi", "Variational Autoencoder Latent UMAP Space", "slate_blue", "muted_ochre", {"clusters": 3}),
        ("umap_reference_query_project", "Query-to-Reference Atlas Projected UMAP", "sage_teal", "muted_ochre", {"clusters": 4}),
        ("umap_case_control_shift_map", "Disease vs Healthy Abundance-Shift UMAP", "terracotta", "slate_blue", {"clusters": 3}),
        ("umap_cell_cycle_phase_islands", "G1/S/G2M Cell-Cycle Phase Cluster UMAP", "muted_ochre", "dusty_plum", {"clusters": 3}),
        ("umap_organoid_vs_primary_map", "Organoid vs Primary Tissue Co-Embedding", "dusty_plum", "sage_teal", {"clusters": 4}),
        ("umap_cross_species_ortholog", "Cross-Species Homologous Cell-Type UMAP", "slate_blue", "sage_teal", {"clusters": 4}),
        ("umap_doublet_cluster_flag", "Predicted Doublet Bridge-Cluster UMAP", "lab_graphite", "terracotta", {"clusters": 4}),
        ("umap_continuous_gradient_map", "Continuous Activation-Gradient UMAP", "terracotta", "dusty_plum", {"clusters": 3}),
        ("umap_metacell_supercell_nodes", "Aggregated Metacell Manifold Embedding", "lab_graphite", "slate_blue", {"clusters": 3}),
    ]))

    # 30. RNA Velocity Streamlines on Embedding Manifold (25)
    specs.extend(_pack("rna_velocity_streamlines", "signaling-arrows", ["rna-velocity", "trajectory", "vector-field", "dynamical-modeling"], ["GO:0030154", "OBI:0002631"], [
        ("vel_streamline_differentiation", "RNA Velocity Differentiation Streamlines", "slate_blue", "terracotta", {"flow": "curved"}),
        ("vel_cyclic_cell_cycle_orbit", "Closed-Orbit Cell-Cycle RNA Velocity Field", "sage_teal", "terracotta", {"flow": "cyclic"}),
        ("vel_diverging_fate_bifurcate", "Diverging Progenitor-to-Fate Velocity Field", "dusty_plum", "terracotta", {"flow": "diverging"}),
        ("vel_dynamical_latent_time", "Dynamical-Model Latent-Time Velocity Flow", "slate_blue", "sage_teal", {"flow": "curved"}),
        ("vel_multivelo_chromatin_flow", "Chromatin-Informed Multi-Omic Velocity Flow", "dusty_plum", "sage_teal", {"flow": "curved"}),
        ("vel_cellrank_macrostate_sink", "Markov Macrostate Terminal-Sink Velocity", "terracotta", "slate_blue", {"flow": "diverging"}),
        ("vel_metabolic_pulse_chase_vel", "Metabolic-Labeling Nascent Velocity Field", "muted_ochre", "slate_blue", {"flow": "curved"}),
        ("vel_emt_plasticity_stream", "Epithelial-Mesenchymal Transition Velocity", "terracotta", "muted_ochre", {"flow": "curved"}),
        ("vel_hematopoiesis_stem_split", "HSC Myeloid-Lymphoid Split Velocity Field", "slate_blue", "muted_ochre", {"flow": "diverging"}),
        ("vel_neurogenesis_radial_glia", "Radial-Glia to Excitatory Neuron Velocity", "dusty_plum", "muted_ochre", {"flow": "curved"}),
        ("vel_tcell_effector_exhaust", "Naive-to-Effector-to-Exhausted Velocity", "sage_teal", "terracotta", {"flow": "diverging"}),
        ("vel_germinal_center_dz_lz", "Germinal Center Dark-Light Zone Cyclic Flow", "dusty_plum", "slate_blue", {"flow": "cyclic"}),
        ("vel_intestinal_crypt_renewal", "Crypt Stem-to-Enterocyte Velocity Stream", "sage_teal", "muted_ochre", {"flow": "diverging"}),
        ("vel_pancreatic_endocrine_beta", "Endocrine Progenitor Alpha/Beta Split Flow", "muted_ochre", "terracotta", {"flow": "diverging"}),
        ("vel_macrophage_m1_m2_switch", "Macrophage Polarization Velocity Streamline", "slate_blue", "terracotta", {"flow": "curved"}),
        ("vel_spatial_migration_vectors", "Spatial Tissue-Migration Velocity Vectors", "sage_teal", "slate_blue", {"flow": "curved"}),
        ("vel_circadian_oscillation_loop", "Circadian Transcriptional Oscillation Loop", "muted_ochre", "dusty_plum", {"flow": "cyclic"}),
        ("vel_drug_resistance_escape", "Drug-Tolerant Persister Trajectory Velocity", "terracotta", "dusty_plum", {"flow": "diverging"}),
        ("vel_dedifferentiation_reprog", "Somatic Reprogramming Velocity Streamline", "dusty_plum", "sage_teal", {"flow": "curved"}),
        ("vel_wound_repair_epithelial", "Epithelial Wound-Healing Velocity Flow", "sage_teal", "terracotta", {"flow": "curved"}),
        ("vel_in_silico_perturbation", "In-Silico Perturbation Vector-Field Shift", "slate_blue", "dusty_plum", {"flow": "diverging"}),
        ("vel_bcell_plasma_memory_split", "B-Cell Memory vs Plasma Fate Velocity", "dusty_plum", "terracotta", {"flow": "diverging"}),
        ("vel_stochastic_steady_state", "Stochastic RNA Velocity Vector Grid", "lab_graphite", "slate_blue", {"flow": "curved"}),
        ("vel_spermatogenesis_progression", "Continuous Spermatogenesis Velocity Flow", "muted_ochre", "sage_teal", {"flow": "curved"}),
        ("vel_myoblast_fusion_stream", "Myoblast-to-Myotube Differentiation Flow", "terracotta", "sage_teal", {"flow": "curved"}),
    ]))

    # 31. Pseudotime Lineage Bifurcation Trees (25)
    specs.extend(_pack("pseudotime_bifurcation_tree", "signaling-arrows", ["pseudotime", "lineage-tree", "trajectory-inference", "bifurcation"], ["GO:0030154", "OBI:0002631"], [
        ("ptime_trifurcation_lineage_tree", "Trifurcating Lineage Pseudotime Tree", "slate_blue", "terracotta", {"branches": 3}),
        ("ptime_binary_fate_bifurcation", "Binary Cell-Fate Decision Bifurcation Tree", "sage_teal", "terracotta", {"branches": 2}),
        ("ptime_four_fate_multipotent", "Multipotent 4-Branch Differentiation Tree", "dusty_plum", "sage_teal", {"branches": 4}),
        ("ptime_principal_graph_skeleton", "Principal-Graph Trajectory Inference Tree", "slate_blue", "sage_teal", {"branches": 3}),
        ("ptime_paga_abstracted_graph", "Partition-Based Graph Abstraction Lineage", "dusty_plum", "muted_ochre", {"branches": 3}),
        ("ptime_slingshot_smooth_curves", "Minimum-Spanning-Tree Smooth Pseudotime", "sage_teal", "slate_blue", {"branches": 2}),
        ("ptime_hsc_erythroid_myeloid", "Hematopoietic Multi-Lineage Fate Tree", "terracotta", "slate_blue", {"branches": 4}),
        ("ptime_th1_th2_th17_cd4_tree", "CD4+ T-Helper Lineage Polarization Tree", "slate_blue", "terracotta", {"branches": 3}),
        ("ptime_neural_crest_fates", "Neural Crest Multipotent Fate Bifurcation", "dusty_plum", "terracotta", {"branches": 4}),
        ("ptime_gastrulation_germ_layers", "Trilineage Germ-Layer Gastrulation Tree", "muted_ochre", "sage_teal", {"branches": 3}),
        ("ptime_tumor_clonal_divergence", "Cancer Subclonal Divergence Pseudotime Tree", "terracotta", "dusty_plum", {"branches": 3}),
        ("ptime_branch_expression_beam", "Branch-Dependent Gene-Switch Pseudotime", "slate_blue", "muted_ochre", {"branches": 2}),
        ("ptime_optimal_transport_wot", "Time-Series Optimal-Transport Fate Tree", "sage_teal", "dusty_plum", {"branches": 3}),
        ("ptime_diffusion_pseudotime_dpt", "Diffusion Pseudotime Root-to-Tip Tree", "slate_blue", "sage_teal", {"branches": 2}),
        ("ptime_pancreas_islet_branches", "Endocrine Islet 4-Hormone Lineage Tree", "muted_ochre", "terracotta", {"branches": 4}),
        ("ptime_lung_airway_progenitor", "Basal-to-Ciliated/Secretory Airway Tree", "sage_teal", "terracotta", {"branches": 2}),
        ("ptime_gut_secretory_absorptive", "Intestinal Secretory vs Absorptive Split", "slate_blue", "muted_ochre", {"branches": 2}),
        ("ptime_fibroblast_myofibro_tree", "Fibroblast Activation & Fibrosis Fate Tree", "terracotta", "muted_ochre", {"branches": 2}),
        ("ptime_osteoblast_adipocyte_msc", "Mesenchymal Stem Osteo-Adipo Bifurcation", "muted_ochre", "slate_blue", {"branches": 2}),
        ("ptime_b_cell_plasmablast_split", "Activated B-Cell Fate Commitment Tree", "dusty_plum", "sage_teal", {"branches": 3}),
        ("ptime_monocyte_dc_mac_split", "Myeloid Progenitor Macrophage/DC Split", "sage_teal", "muted_ochre", {"branches": 3}),
        ("ptime_convergent_fate_branch", "Trajectory Milestone Pseudotime Alignment", "lab_graphite", "slate_blue", {"branches": 3}),
        ("ptime_ipsc_cardiac_mesoderm", "Cardiac Mesoderm Differentiation Tree", "terracotta", "sage_teal", {"branches": 3}),
        ("ptime_cross_condition_dtw", "Condition-Aligned Dynamic-Time-Warp Tree", "lab_graphite", "terracotta", {"branches": 2}),
        ("ptime_epigenetic_chromatin_tree", "Chromatin-Accessibility Pseudotime Tree", "dusty_plum", "slate_blue", {"branches": 4}),
    ]))

    # 32. RNA Splicing Dynamics & Unspliced/Spliced Velocity Phase (25)
    specs.extend(_pack("rna_splicing_velocity_phase", "dna-rna-crispr", ["rna-splicing", "rna-velocity", "unspliced-mrna", "phase-portrait"], ["GO:0008380", "SO:0000188"], [
        ("splice_vel_almond_phase_loop", "Unspliced vs Spliced RNA Velocity Phase Portrait", "slate_blue", "terracotta", {}),
        ("splice_vel_transcript_induction", "Transcriptional Induction Positive Velocity Arc", "sage_teal", "terracotta", {}),
        ("splice_vel_transcript_repress", "Transcriptional Repression Negative Velocity Arc", "terracotta", "slate_blue", {}),
        ("splice_vel_steady_state_slope", "Steady-State Splicing-to-Degradation Ratio", "lab_graphite", "slate_blue", {}),
        ("splice_vel_intron_lariat_excise", "Pre-mRNA Intron Lariat Excision Kinetics", "dusty_plum", "sage_teal", {}),
        ("splice_vel_alpha_beta_gamma", "Transcription-Splicing-Decay ODE Parameters", "slate_blue", "muted_ochre", {}),
        ("splice_vel_bursting_kinetics", "Transcriptional Bursting Unspliced Spike", "terracotta", "muted_ochre", {}),
        ("splice_vel_delayed_splicing_lag", "Co-Transcriptional vs Post-Transcriptional Lag", "dusty_plum", "terracotta", {}),
        ("splice_vel_intron_retention_psi", "Regulated Intron-Retention Splicing Dynamics", "muted_ochre", "slate_blue", {}),
        ("splice_vel_alternative_exon_psi", "Single-Cell Exon-Inclusion (PSI) Splicing", "sage_teal", "dusty_plum", {}),
        ("splice_vel_nuclear_export_rate", "Nuclear-to-Cytoplasmic Spliced Export Rate", "slate_blue", "sage_teal", {}),
        ("splice_vel_rapid_early_response", "Immediate-Early Gene Rapid Induction Loop", "terracotta", "sage_teal", {}),
        ("splice_vel_slow_decay_stability", "High-Stability mRNA Slow Decay Phase Curve", "muted_ochre", "dusty_plum", {}),
        ("splice_vel_multi_rate_kinetics", "Cell-Type Specific Multi-Rate Splicing Model", "dusty_plum", "muted_ochre", {}),
        ("splice_vel_chromatin_coupled", "Chromatin-to-Unspliced-to-Spliced Cascade", "slate_blue", "dusty_plum", {}),
        ("splice_vel_nascent_4su_phase", "4sU-Labeled New vs Old RNA Phase Portrait", "sage_teal", "terracotta", {}),
        ("splice_vel_gene_likelihood_fit", "Dynamical-Velocity High-Likelihood Driver Gene", "terracotta", "slate_blue", {}),
        ("splice_vel_switching_timepoint", "Transcriptional Off-Switch Inflection Point", "dusty_plum", "sage_teal", {}),
        ("splice_vel_constitutive_gene", "Constitutive Housekeeping Steady-State Line", "lab_graphite", "sage_teal", {}),
        ("splice_vel_ambiguous_read_map", "Exon-Intron Boundary Read Classification", "slate_blue", "muted_ochre", {}),
        ("splice_vel_isoform_switch_vel", "Alternative-Isoform Switching Velocity Loop", "sage_teal", "muted_ochre", {}),
        ("splice_vel_cell_cycle_cyclin", "Oscillatory Cyclin Splicing Phase Portrait", "terracotta", "dusty_plum", {}),
        ("splice_vel_spatial_intron_map", "Spatial Nascent vs Mature mRNA Phase Map", "dusty_plum", "slate_blue", {}),
        ("splice_vel_mrna_half_life_est", "Single-Cell mRNA Decay Half-Life Estimation", "muted_ochre", "terracotta", {}),
        ("splice_vel_spliceosome_rate_mod", "Spliceosome Modulation Kinetics Shift", "slate_blue", "terracotta", {}),
    ]))

    # 33. Ligand-Receptor Spatial Niche Signaling (25)
    specs.extend(_pack("ligand_receptor_niche_signaling", "signaling-arrows", ["cell-cell-communication", "ligand-receptor", "spatial-niche"], ["GO:0007267", "GO:0007154"], [
        ("lr_paracrine_spatial_niche", "Paracrine Ligand-Receptor Niche Signaling", "slate_blue", "terracotta", {"mode": "paracrine"}),
        ("lr_juxtacrine_direct_contact", "Juxtacrine Direct-Contact Receptor Signaling", "sage_teal", "terracotta", {"mode": "juxtacrine"}),
        ("lr_autocrine_self_feedback", "Autocrine Self-Signaling Niche Feedback Loop", "dusty_plum", "terracotta", {"mode": "autocrine"}),
        ("lr_bidirectional_crosstalk", "Bidirectional Sender-Receiver Niche Crosstalk", "slate_blue", "sage_teal", {"mode": "bidirectional"}),
        ("lr_notch_delta_juxtacrine", "Notch-Delta Direct-Contact Cell-Fate Signal", "sage_teal", "muted_ochre", {"mode": "juxtacrine"}),
        ("lr_cxcl12_cxcr4_chemotaxis", "CXCL12-CXCR4 Stromal Chemokine Gradient", "slate_blue", "muted_ochre", {"mode": "paracrine"}),
        ("lr_tgfb_caf_immune_exclude", "TGF-Beta Paracrine Stromal-Immune Axis", "terracotta", "muted_ochre", {"mode": "paracrine"}),
        ("lr_vegfa_kdr_angiogenesis", "VEGFA-VEGFR2 Hypoxic Angiogenic Signaling", "terracotta", "slate_blue", {"mode": "paracrine"}),
        ("lr_pd1_pdl1_contact_check", "PD-L1/PD-1 Juxtacrine Checkpoint Contact", "dusty_plum", "terracotta", {"mode": "juxtacrine"}),
        ("lr_csf1_csf1r_macrophage", "CSF1-CSF1R Tumor-Macrophage Support Axis", "muted_ochre", "sage_teal", {"mode": "bidirectional"}),
        ("lr_wnt_fzd_stem_niche_loop", "Wnt-Frizzled Stem-Cell Niche Maintenance", "sage_teal", "dusty_plum", {"mode": "paracrine"}),
        ("lr_il2_autocrine_tcell_exp", "IL-2 Autocrine Proliferative T-Cell Loop", "slate_blue", "terracotta", {"mode": "autocrine"}),
        ("lr_ifng_cxcl9_positive_fb", "IFN-Gamma / CXCL9 Bidirectional Immune Loop", "sage_teal", "terracotta", {"mode": "bidirectional"}),
        ("lr_egf_egfr_paracrine_tme", "Macrophage-to-Tumor EGF/EGFR Paracrine Axis", "terracotta", "dusty_plum", {"mode": "paracrine"}),
        ("lr_cd40l_cd40_contact_help", "CD40L-CD40 Juxtacrine T-B Cell Licensing", "dusty_plum", "sage_teal", {"mode": "juxtacrine"}),
        ("lr_ccl19_ccr7_lymphoid_hom", "CCL19/CCL21-CCR7 Lymphoid Homing Signal", "slate_blue", "dusty_plum", {"mode": "paracrine"}),
        ("lr_spp1_cd44_fibrotic_axis", "SPP1-CD44 Profibrotic Macrophage Signaling", "muted_ochre", "terracotta", {"mode": "paracrine"}),
        ("lr_ephrin_eph_boundary_sort", "Ephrin-Eph Juxtacrine Tissue Boundary Sorting", "sage_teal", "slate_blue", {"mode": "juxtacrine"}),
        ("lr_il6_il6r_caf_autocrine", "IL-6/IL-6R Inflammatory Fibroblast Loop", "terracotta", "muted_ochre", {"mode": "autocrine"}),
        ("lr_tnfa_tnfr1_inflamm_axis", "TNF-Alpha Inflammatory Niche Crosstalk", "terracotta", "slate_blue", {"mode": "bidirectional"}),
        ("lr_ligand_target_regulon", "Ligand-Receptor to Downstream Target Regulon", "dusty_plum", "muted_ochre", {"mode": "paracrine"}),
        ("lr_spatial_distance_decay", "Distance-Constrained Spatial L-R Inference", "lab_graphite", "slate_blue", {"mode": "paracrine"}),
        ("lr_mhc_tcr_cognate_synapse", "pMHC-TCR Juxtacrine Antigen-Presentation Axis", "slate_blue", "terracotta", {"mode": "juxtacrine"}),
        ("lr_multi_subunit_complex", "Heteromeric Receptor-Complex Niche Signaling", "sage_teal", "dusty_plum", {"mode": "bidirectional"}),
        ("lr_ecm_integrin_adhesion", "Collagen-Integrin ECM-Cell Niche Signaling", "muted_ochre", "slate_blue", {"mode": "juxtacrine"}),
    ]))

    # 34. Multi-Type Spatial Cellular Neighborhood Motifs (25)
    specs.extend(_pack("spatial_cell_neighborhood_graph", "cells-immune", ["cellular-neighborhood", "spatial-motif", "tissue-microenvironment"], ["CL:0000000", "EFO:0030005"], [
        ("cnh_central_hub_organizer", "Central Organizer Cellular Neighborhood Motif", "slate_blue", "terracotta", {"motif": "hub"}),
        ("cnh_perivascular_immune_cuff", "Perivascular Immune-Stromal Cuff Neighborhood", "terracotta", "sage_teal", {"motif": "perivascular"}),
        ("cnh_tumor_immune_interface", "Tumor-Immune Boundary Interface Neighborhood", "terracotta", "slate_blue", {"motif": "interface"}),
        ("cnh_dc_cd4_cd8_immune_triad", "DC-CD4-CD8 Activating Immune-Triad Motif", "sage_teal", "terracotta", {"motif": "hub"}),
        ("cnh_perivascular_hsc_niche", "Bone-Marrow Perivascular Stem-Cell Niche", "dusty_plum", "muted_ochre", {"motif": "perivascular"}),
        ("cnh_stromal_barrier_interface", "CAF-Collagen Immune-Exclusion Interface", "muted_ochre", "terracotta", {"motif": "interface"}),
        ("cnh_tertiary_lymphoid_hub", "B-Cell/Tfh/FDC Tertiary Lymphoid Hub", "dusty_plum", "sage_teal", {"motif": "hub"}),
        ("cnh_macrophage_tcell_rosette", "Suppressive TAM-T-Cell Contact Rosette", "terracotta", "muted_ochre", {"motif": "hub"}),
        ("cnh_neurovascular_unit_cuff", "Blood-Brain Barrier Neurovascular Unit Cuff", "slate_blue", "terracotta", {"motif": "perivascular"}),
        ("cnh_epithelial_iel_interface", "Epithelial-Intraepithelial Lymphocyte Motif", "sage_teal", "slate_blue", {"motif": "interface"}),
        ("cnh_paneth_lgr5_stem_hub", "Paneth-Cell & Crypt Stem-Cell Support Hub", "sage_teal", "muted_ochre", {"motif": "hub"}),
        ("cnh_myeloid_necrotic_rim", "Necrotic-Margin Lipid-Macrophage Rim Motif", "muted_ochre", "dusty_plum", {"motif": "interface"}),
        ("cnh_plasma_cell_perivascular", "Perivascular IgG+ Plasma-Cell Niche Cuff", "dusty_plum", "terracotta", {"motif": "perivascular"}),
        ("cnh_treg_suppression_cluster", "Treg-Enriched Immunosuppressive Hub", "terracotta", "dusty_plum", {"motif": "hub"}),
        ("cnh_synaptic_glia_tripartite", "Neuron-Astrocyte-Microglia Tripartite Niche", "slate_blue", "dusty_plum", {"motif": "hub"}),
        ("cnh_liver_sinusoid_perivasc", "Hepatic Sinusoidal Kupffer-Stellate Cuff", "muted_ochre", "terracotta", {"motif": "perivascular"}),
        ("cnh_tumor_budding_edge_motif", "Invasive Tumor-Budding Micro-Interface", "terracotta", "sage_teal", {"motif": "interface"}),
        ("cnh_neutrophil_net_microenv", "Neutrophil-Rich Inflammatory Hub Motif", "muted_ochre", "terracotta", {"motif": "hub"}),
        ("cnh_mast_cell_perivascular", "Perivascular Mast-Cell & Nerve Niche Cuff", "dusty_plum", "sage_teal", {"motif": "perivascular"}),
        ("cnh_car_t_tumor_engagement", "CAR-T Infiltrated Tumor-Lysis Interface", "slate_blue", "sage_teal", {"motif": "interface"}),
        ("cnh_spatial_enrichment_zscore", "Co-Localization Enrichment Motif Network", "lab_graphite", "slate_blue", {"motif": "hub"}),
        ("cnh_fibrotic_scar_interface", "Myofibroblast-Macrophage Fibrotic Interface", "muted_ochre", "slate_blue", {"motif": "interface"}),
        ("cnh_islet_capillary_cuff", "Pancreatic Islet Capillary-Beta Cell Cuff", "sage_teal", "terracotta", {"motif": "perivascular"}),
        ("cnh_nk_cell_target_hub", "NK-Cell Cytotoxic Surveillance Hub Motif", "sage_teal", "dusty_plum", {"motif": "hub"}),
        ("cnh_multi_hop_niche_module", "2-Hop Spatial Cellular Neighborhood Module", "lab_graphite", "terracotta", {"motif": "interface"}),
    ]))

    # 35. Sparse Count Matrix & Single-Cell QC Gating (25)
    specs.extend(_pack("count_matrix_qc_filtering", "signaling-arrows", ["count-matrix", "single-cell-qc", "knee-plot", "anndata"], ["OBI:0002631", "EFO:0008913"], [
        ("qc_anndata_sparse_count_mat", "Sparse Gene-by-Cell Count Matrix (AnnData)", "slate_blue", "terracotta", {"mode": "matrix"}),
        ("qc_barcode_rank_knee_plot", "Barcode-Rank UMI Inflection Knee Plot", "sage_teal", "terracotta", {"mode": "knee_plot"}),
        ("qc_multi_metric_violin_gate", "Single-Cell QC Violin Distributions & Cutoff", "dusty_plum", "terracotta", {"mode": "qc_violin"}),
        ("qc_mitochondrial_pct_filter", "High-Mitochondrial Fraction Filtering Gate", "terracotta", "slate_blue", {"mode": "qc_violin"}),
        ("qc_empty_droplet_calling", "Empty-Droplet vs Cell-Containing Knee Gate", "slate_blue", "muted_ochre", {"mode": "knee_plot"}),
        ("qc_doublet_score_threshold", "Simulated-Doublet Score Filtering Gate", "terracotta", "dusty_plum", {"mode": "qc_violin"}),
        ("qc_library_size_log_norm", "Library-Size Normalized Expression Matrix", "sage_teal", "slate_blue", {"mode": "matrix"}),
        ("qc_highly_variable_genes_mat", "Highly Variable Gene (HVG) Subset Matrix", "dusty_plum", "sage_teal", {"mode": "matrix"}),
        ("qc_ambient_rna_soup_decontam", "Ambient-RNA Decontaminated Count Matrix", "muted_ochre", "slate_blue", {"mode": "matrix"}),
        ("qc_gene_detection_saturation", "Sequencing Saturation & Gene-Count Knee", "slate_blue", "sage_teal", {"mode": "knee_plot"}),
        ("qc_pseudobulk_donor_aggregate", "Donor-Level Pseudobulk Aggregated Matrix", "sage_teal", "muted_ochre", {"mode": "matrix"}),
        ("qc_scatac_peak_by_cell_mat", "Sparse Peak-by-Cell Chromatin Matrix", "dusty_plum", "terracotta", {"mode": "matrix"}),
        ("qc_spatial_spot_by_gene_mat", "Spatial Spot-by-Gene Expression Matrix", "slate_blue", "terracotta", {"mode": "matrix"}),
        ("qc_adt_protein_count_matrix", "CITE-seq Antibody-Derived Tag Count Matrix", "sage_teal", "dusty_plum", {"mode": "matrix"}),
        ("qc_spliced_unspliced_layers", "Multi-Layer Spliced/Unspliced Count Matrix", "muted_ochre", "terracotta", {"mode": "matrix"}),
        ("qc_mad_outlier_violin_gate", "Median-Absolute-Deviation (MAD) QC Gate", "lab_graphite", "terracotta", {"mode": "qc_violin"}),
        ("qc_ribosomal_gene_fraction", "Ribosomal Gene Fraction QC Distribution", "slate_blue", "muted_ochre", {"mode": "qc_violin"}),
        ("qc_nuclei_intronic_ratio_qc", "Single-Nucleus Intronic Read Fraction QC", "dusty_plum", "sage_teal", {"mode": "qc_violin"}),
        ("qc_low_complexity_cell_drop", "Low-Complexity Barcode Tail Pruning Curve", "lab_graphite", "slate_blue", {"mode": "knee_plot"}),
        ("qc_cell_barcode_whitelist", "Error-Corrected Barcode Whitelist Knee", "sage_teal", "muted_ochre", {"mode": "knee_plot"}),
        ("qc_variance_stabilizing_norm", "Pearson-Residual Variance-Stabilized Matrix", "slate_blue", "dusty_plum", {"mode": "matrix"}),
        ("qc_dropout_zero_inflation", "Sparse Zero-Inflated Single-Cell Matrix", "lab_graphite", "muted_ochre", {"mode": "matrix"}),
        ("qc_spatial_tissue_under_spot", "In-Tissue vs Background Spot QC Violin", "terracotta", "sage_teal", {"mode": "qc_violin"}),
        ("qc_tss_enrichment_atac_gate", "scATAC-seq TSS-Enrichment Cutoff Violin", "dusty_plum", "muted_ochre", {"mode": "qc_violin"}),
        ("qc_multimodal_mudata_matrix", "Paired Multi-Omic Feature Count Matrix", "sage_teal", "terracotta", {"mode": "matrix"}),
    ]))

    # 36. Multi-Batch Latent Integration & Anchor Alignment (25)
    specs.extend(_pack("batch_integration_alignment", "signaling-arrows", ["batch-correction", "data-integration", "anchor-alignment", "atlas-mapping"], ["OBI:0002631", "EFO:0008913"], [
        ("integ_mnn_anchor_harmonize", "Mutual Nearest-Neighbor Batch Integration", "slate_blue", "terracotta", {}),
        ("integ_scvi_vae_batch_latent", "Generative VAE Batch-Corrected Latent Space", "sage_teal", "terracotta", {}),
        ("integ_harmony_soft_cluster", "Iterative Soft-Clustering Batch Harmonization", "dusty_plum", "sage_teal", {}),
        ("integ_cca_anchor_transfer", "Canonical-Correlation Anchor Label Transfer", "slate_blue", "sage_teal", {}),
        ("integ_reference_atlas_mapping", "Query-to-Reference Single-Cell Atlas Mapping", "muted_ochre", "slate_blue", {}),
        ("integ_scrna_to_spatial_align", "scRNA-seq to Spatial Transcriptomics Alignment", "terracotta", "slate_blue", {}),
        ("integ_rna_atac_bridge_align", "Unpaired scRNA-seq & scATAC-seq Co-Embedding", "dusty_plum", "terracotta", {}),
        ("integ_multi_donor_cohort_fix", "Multi-Donor Technical Batch Alignment", "sage_teal", "muted_ochre", {}),
        ("integ_multi_chemistry_align", "Cross-Chemistry 3' vs 5' Assay Integration", "slate_blue", "dusty_plum", {}),
        ("integ_nuclei_vs_whole_cell", "Single-Nucleus & Whole-Cell Atlas Alignment", "muted_ochre", "terracotta", {}),
        ("integ_cross_species_homolog", "Human-Mouse Cross-Species Latent Alignment", "dusty_plum", "muted_ochre", {}),
        ("integ_serial_slice_alignment", "Multi-Slide Spatial Coordinate Harmonization", "sage_teal", "slate_blue", {}),
        ("integ_optimal_transport_align", "Gromov-Wasserstein Optimal-Transport Align", "slate_blue", "terracotta", {}),
        ("integ_overcorrection_guard", "Biology-Preserving Batch Integration Check", "terracotta", "sage_teal", {}),
        ("integ_disease_query_project", "Disease-Specific Query State Projection", "terracotta", "dusty_plum", {}),
        ("integ_organoid_fetal_reference", "Organoid-to-Primary Reference Alignment", "dusty_plum", "sage_teal", {}),
        ("integ_spatial_proteomics_rna", "Cross-Modality Spatial Protein-RNA Fusion", "muted_ochre", "sage_teal", {}),
        ("integ_multi_center_consortium", "Multi-Center Consortium Atlas Integration", "lab_graphite", "slate_blue", {}),
        ("integ_semi_supervised_scanvi", "Semi-Supervised Cell-Type Latent Alignment", "sage_teal", "terracotta", {}),
        ("integ_fresh_vs_ffpe_harmonize", "Fresh-Frozen & FFPE Spatial Harmonization", "muted_ochre", "dusty_plum", {}),
        ("integ_in_situ_vs_sequencing", "Imaging-ISH & Sequencing Spatial Integration", "slate_blue", "muted_ochre", {}),
        ("integ_timecourse_manifold_reg", "Longitudinal Timepoint Latent Registration", "sage_teal", "dusty_plum", {}),
        ("integ_modality_mosaic_bridge", "Mosaic Multi-Omic Bridge Integration", "dusty_plum", "terracotta", {}),
        ("integ_lisi_batch_mixing_qc", "Batch-Mixing & Silhouette Integration QC", "lab_graphite", "sage_teal", {}),
        ("integ_foundation_model_embed", "Zero-Shot Single-Cell Foundation Embedding", "slate_blue", "terracotta", {}),
    ]))

    # 37. Single-Cell DNA Methylation (snmC-seq) & 3D Chromatin Loops (25)
    specs.extend(_pack("single_cell_methylation_3d", "dna-rna-crispr", ["single-cell-methylation", "schi-c", "3d-genome", "epigenetics"], ["GO:0006306", "EFO:0030059"], [
        ("epi3d_schic_tad_contact_loops", "Single-Cell Hi-C TAD & Chromatin Loop Map", "slate_blue", "terracotta", {"mode": "hi_c_loops"}),
        ("epi3d_snmc_cpg_methylation", "Single-Cell CpG DNA Methylation Lollipops", "sage_teal", "terracotta", {"mode": "cpg_methylation"}),
        ("epi3d_ctcf_cohesin_extrusion", "CTCF-Cohesin Single-Cell Loop Extrusion", "dusty_plum", "sage_teal", {"mode": "hi_c_loops"}),
        ("epi3d_enhancer_promoter_loop", "3D Enhancer-Promoter Contact Arch (scHi-C)", "slate_blue", "muted_ochre", {"mode": "hi_c_loops"}),
        ("epi3d_snm3c_methyl_plus_hic", "Joint Single-Cell Methylation & 3D Genome", "terracotta", "slate_blue", {"mode": "hi_c_loops"}),
        ("epi3d_non_cg_cah_neuron_meth", "Neuronal Non-CG (mCH) Single-Cell Methylome", "dusty_plum", "terracotta", {"mode": "cpg_methylation"}),
        ("epi3d_cpg_island_hypomethyl", "Hypomethylated Active Promoter CpG Island", "sage_teal", "slate_blue", {"mode": "cpg_methylation"}),
        ("epi3d_dmr_cell_type_methyl", "Cell-Type Differentially Methylated Region", "muted_ochre", "slate_blue", {"mode": "cpg_methylation"}),
        ("epi3d_a_b_compartment_switch", "Single-Cell A/B Chromatin Compartment Switch", "slate_blue", "sage_teal", {"mode": "hi_c_loops"}),
        ("epi3d_5hmc_hydroxymethyl_sc", "Single-Cell 5-Hydroxymethylcytosine (5hmC)", "sage_teal", "muted_ochre", {"mode": "cpg_methylation"}),
        ("epi3d_dip_c_haplotype_3d", "Diploid Haplotype-Resolved 3D Genome Map", "dusty_plum", "muted_ochre", {"mode": "hi_c_loops"}),
        ("epi3d_scnmt_nucleosome_meth", "Joint Nucleosome-Methylation-Transcriptome", "terracotta", "sage_teal", {"mode": "cpg_methylation"}),
        ("epi3d_x_inactivation_3d_loop", "Inactive X-Chromosome Super-Loop Architecture", "dusty_plum", "slate_blue", {"mode": "hi_c_loops"}),
        ("epi3d_imprinted_locus_methyl", "Allele-Specific Imprinted CpG Methylation", "terracotta", "muted_ochre", {"mode": "cpg_methylation"}),
        ("epi3d_bisulfite_conversion_sc", "Single-Cell Bisulfite C-to-U Conversion", "slate_blue", "dusty_plum", {"mode": "cpg_methylation"}),
        ("epi3d_enzymatic_em_seq_sc", "Enzymatic Gentle Single-Cell Methylation", "sage_teal", "dusty_plum", {"mode": "cpg_methylation"}),
        ("epi3d_lamina_associated_lad", "Nuclear-Lamina Associated 3D Contact Domain", "lab_graphite", "slate_blue", {"mode": "hi_c_loops"}),
        ("epi3d_aging_epigenetic_clock", "Single-Cell Epigenetic Aging Methylation Drift", "muted_ochre", "terracotta", {"mode": "cpg_methylation"}),
        ("epi3d_polycomb_3d_hub_contact", "Polycomb Long-Range 3D Repressive Contact", "terracotta", "dusty_plum", {"mode": "hi_c_loops"}),
        ("epi3d_chromatin_tracing_fish", "3D Chromatin-Tracing Polymer Folding Map", "slate_blue", "terracotta", {"mode": "hi_c_loops"}),
        ("epi3d_tumor_global_hypometh", "Cancer Global Hypomethylation & CpG Drift", "terracotta", "slate_blue", {"mode": "cpg_methylation"}),
        ("epi3d_micro_c_nucleosome_3d", "Single-Cell Nucleosome-Scale Micro-C Map", "sage_teal", "terracotta", {"mode": "hi_c_loops"}),
        ("epi3d_methylation_entropy_sc", "Cell-to-Cell Methylation Discordance Score", "lab_graphite", "terracotta", {"mode": "cpg_methylation"}),
        ("epi3d_super_enhancer_3d_hub", "Multi-Way 3D Super-Enhancer Contact Hub", "dusty_plum", "terracotta", {"mode": "hi_c_loops"}),
        ("epi3d_reprogramming_demethyl", "Active TET-Mediated Single-Cell Demethylation", "sage_teal", "muted_ochre", {"mode": "cpg_methylation"}),
    ]))

    # 38. Spatial Metabolomics & Mass Spectrometry Imaging (MSI) (25)
    specs.extend(_pack("spatial_metabolomics_maldi", "labware-assays", ["spatial-metabolomics", "maldi-msi", "mass-spectrometry-imaging"], ["EFO:0030005", "OBI:0000470"], [
        ("msi_maldi_laser_raster_tissue", "MALDI Mass Spectrometry Imaging Laser Raster", "slate_blue", "terracotta", {}),
        ("msi_lipidomics_membrane_map", "Spatial Lipidomics Phospholipid Ion Map", "sage_teal", "terracotta", {}),
        ("msi_drug_pk_tissue_distrib", "Spatial Drug & Metabolite Tissue Distribution", "dusty_plum", "sage_teal", {}),
        ("msi_warburg_lactate_tumor", "Tumor Spatial Lactate & Glycolysis MSI Map", "terracotta", "muted_ochre", {}),
        ("msi_maldi_plus_spatial_rna", "Co-Registered MALDI-MSI & Spatial RNA Slide", "slate_blue", "sage_teal", {}),
        ("msi_desi_ambient_ionization", "Ambient Desorption Electrospray Spatial MSI", "muted_ochre", "slate_blue", {}),
        ("msi_single_cell_space_m", "Single-Cell Resolution Spatial Metabolomics", "dusty_plum", "terracotta", {}),
        ("msi_glycan_n_linked_imaging", "Spatial N-Glycan MALDI Tissue Imaging", "sage_teal", "muted_ochre", {}),
        ("msi_neurotransmitter_brain", "Spatial Neurotransmitter Brain Section MSI", "slate_blue", "dusty_plum", {}),
        ("msi_kynurenine_tme_immuno", "TME Tryptophan-Kynurenine Metabolic MSI", "terracotta", "slate_blue", {}),
        ("msi_bile_acid_hepatic_zone", "Hepatic Zonation Bile-Acid Spatial MSI", "muted_ochre", "terracotta", {}),
        ("msi_renal_osmolyte_gradient", "Renal Medullary Osmolyte Spatial MSI Map", "sage_teal", "slate_blue", {}),
        ("msi_matrix_coating_crystal", "Matrix-Coated Cryosection Laser Desorption", "lab_graphite", "terracotta", {}),
        ("msi_ion_mobility_isobar_sep", "Ion-Mobility Separated Spatial Isobar MSI", "dusty_plum", "sage_teal", {}),
        ("msi_isotope_tracing_13c_msi", "13C-Isotope Flux Spatial Metabolomics MSI", "terracotta", "sage_teal", {}),
        ("msi_high_res_fticr_orbitrap", "High-Mass-Resolution Spatial Ion Spectrum", "slate_blue", "muted_ochre", {}),
        ("msi_sphingolipid_myelin_map", "White-Matter Sphingolipid Spatial MSI", "dusty_plum", "slate_blue", {}),
        ("msi_atp_adp_energy_charge", "Spatial Adenylate Energy-Charge Tissue Map", "muted_ochre", "dusty_plum", {}),
        ("msi_glutathione_redox_tumor", "Spatial Glutathione Redox-Balance MSI Map", "sage_teal", "terracotta", {}),
        ("msi_sims_submicron_ion_map", "Sub-Micron Secondary-Ion Mass Imaging", "lab_graphite", "slate_blue", {}),
        ("msi_ffpe_tryptic_peptide_msi", "On-Tissue Tryptic-Peptide MALDI Imaging", "terracotta", "dusty_plum", {}),
        ("msi_plant_secondary_metab", "Plant Secondary-Metabolite Spatial MSI", "sage_teal", "muted_ochre", {}),
        ("msi_microbial_colony_metab", "Microbial Biofilm Spatial Metabolite MSI", "muted_ochre", "sage_teal", {}),
        ("msi_lipid_peroxidation_ferro", "Ferroptosis Oxidized-Lipid Spatial MSI", "terracotta", "muted_ochre", {}),
        ("msi_pixel_tic_normalization", "Total-Ion-Current Normalized Spatial MSI", "lab_graphite", "sage_teal", {}),
    ]))

    # 39. CRISPR Lineage-Tracing Barcode Trees (25)
    specs.extend(_pack("lineage_tracing_barcode_tree", "dna-rna-crispr", ["lineage-tracing", "crispr-barcode", "phylogeny", "clonal-dynamics"], ["GO:0030154", "EFO:0008913"], [
        ("lin_crispr_scar_phylogeny_tree", "CRISPR-Cas9 Evolving Scar Lineage Tree", "slate_blue", "terracotta", {}),
        ("lin_gestalt_indel_barcode_array", "Concatenated Indel-Barcode Somatic Tree", "sage_teal", "terracotta", {}),
        ("lin_metastasis_seeding_tree", "Tumor Metastatic Seeding Phylogenetic Tree", "terracotta", "slate_blue", {}),
        ("lin_prime_edit_dna_typewriter", "Sequential DNA-Typewriter Lineage Recording", "dusty_plum", "sage_teal", {}),
        ("lin_lentiviral_static_tag_tree", "Static Expressed-Barcode Clonal Tracking", "slate_blue", "muted_ochre", {}),
        ("lin_mitochondrial_mutation_tree", "Endogenous mtDNA Somatic Lineage Tree", "muted_ochre", "terracotta", {}),
        ("lin_somatic_cnv_subclone_tree", "Single-Cell Copy-Number Subclone Phylogeny", "terracotta", "dusty_plum", {}),
        ("lin_hematopoietic_clone_bias", "Hematopoietic Stem-Cell Clone-Bias Tree", "sage_teal", "slate_blue", {}),
        ("lin_embryonic_blastomere_tree", "Early Embryonic Cleavage Lineage Phylogeny", "dusty_plum", "muted_ochre", {}),
        ("lin_organoid_clone_fate_tree", "Organoid Branching Clonal-Fate Phylogeny", "slate_blue", "sage_teal", {}),
        ("lin_spatial_clone_migration", "Spatially Mapped Clonal Expansion Tree", "sage_teal", "terracotta", {}),
        ("lin_base_editor_clock_scars", "Base-Editor Molecular-Clock Lineage Tree", "muted_ochre", "slate_blue", {}),
        ("lin_polylox_cre_recombination", "Cre-Lox Polylox Barcode Recombination Tree", "dusty_plum", "terracotta", {}),
        ("lin_reprogramming_elite_clones", "iPSC Reprogramming Dominant-Clone Tree", "sage_teal", "dusty_plum", {}),
        ("lin_drug_persister_heritable", "Heritable Drug-Persister Clone Phylogeny", "terracotta", "muted_ochre", {}),
        ("lin_t_cell_tcr_clonal_family", "TCR-Barcode Paired Clonal Expansion Tree", "slate_blue", "terracotta", {}),
        ("lin_b_cell_affinity_phylogeny", "BCR Somatic-Mutation Affinity Phylogeny", "dusty_plum", "sage_teal", {}),
        ("lin_self_targeting_homing_sgrna", "Self-Targeting Evolving Homing-Guide Tree", "slate_blue", "dusty_plum", {}),
        ("lin_parsimony_cassiopeia_recon", "Maximum-Parsimony Lineage Reconstruction", "lab_graphite", "slate_blue", {}),
        ("lin_plasticity_state_transition", "Cross-State Clonal Plasticity Phylogeny", "terracotta", "sage_teal", {}),
        ("lin_sister_cell_fate_coupling", "Sister-Cell Transcriptomic Fate Coupling", "sage_teal", "muted_ochre", {}),
        ("lin_zebrafish_brain_lineage", "Whole-Brain Developmental Lineage Tree", "dusty_plum", "slate_blue", {}),
        ("lin_clonal_hematopoiesis_chip", "Clonal Hematopoiesis Driver-Mutation Tree", "muted_ochre", "dusty_plum", {}),
        ("lin_convergent_evolution_clone", "Convergent Subclonal Adaptation Phylogeny", "terracotta", "slate_blue", {}),
        ("lin_barcode_dropout_imputation", "Incomplete-Allele Lineage Tree Imputation", "lab_graphite", "terracotta", {}),
    ]))

    # 40. 3D Serial-Section Spatial Atlas Stacks (25)
    specs.extend(_pack("spatial_3d_serial_stack", "animals-anatomy", ["3d-spatial-atlas", "serial-sections", "volumetric-reconstruction"], ["UBERON:0000479", "EFO:0030005"], [
        ("s3d_four_slice_volumetric_atlas", "3D Serial-Section Spatial Transcriptomics Stack", "slate_blue", "terracotta", {"slices": 4}),
        ("s3d_three_slice_organ_recon", "3-Plane Volumetric Tissue Reconstruction", "sage_teal", "terracotta", {"slices": 3}),
        ("s3d_mouse_brain_coronal_stack", "Coronal Brain Serial-Section 3D Spatial Atlas", "dusty_plum", "sage_teal", {"slices": 4}),
        ("s3d_tumor_3d_invasion_volume", "3D Tumor Invasive-Margin Volumetric Stack", "terracotta", "slate_blue", {"slices": 4}),
        ("s3d_non_rigid_diffeomorphic", "Non-Rigid Diffeomorphic Slice Registration", "slate_blue", "muted_ochre", {"slices": 4}),
        ("s3d_multi_modal_he_rna_stack", "Alternating H&E & Spatial-RNA 3D Stack", "dusty_plum", "terracotta", {"slices": 4}),
        ("s3d_whole_embryo_organ_3d", "Whole-Embryo Serial-Section 3D Atlas", "sage_teal", "muted_ochre", {"slices": 4}),
        ("s3d_cardiac_chamber_3d_spatial", "3D Cardiac Myocardium Serial Spatial Stack", "terracotta", "sage_teal", {"slices": 3}),
        ("s3d_lymph_node_follicle_3d", "3D Lymph-Node Follicular Architecture Stack", "dusty_plum", "slate_blue", {"slices": 4}),
        ("s3d_renal_nephron_z_stack", "3D Renal Cortico-Medullary Serial Stack", "slate_blue", "sage_teal", {"slices": 3}),
        ("s3d_vascular_tree_z_tracing", "3D Vascular-Network Z-Axis Tracing Stack", "terracotta", "muted_ochre", {"slices": 4}),
        ("s3d_brain_organoid_3d_atlas", "3D Cerebral Organoid Serial-Section Stack", "dusty_plum", "muted_ochre", {"slices": 3}),
        ("s3d_optimal_transport_z_align", "Optimal-Transport 3D Slice Alignment Stack", "sage_teal", "slate_blue", {"slices": 4}),
        ("s3d_spinal_cord_rostrocaudal", "Rostro-Caudal Spinal Cord 3D Spatial Stack", "slate_blue", "dusty_plum", {"slices": 4}),
        ("s3d_hepatic_lobule_3d_columns", "3D Hepatic Lobule Polygonal Column Stack", "muted_ochre", "terracotta", {"slices": 3}),
        ("s3d_merfish_thick_z_planes", "Thick-Section 3D Optical Z-Plane Atlas", "sage_teal", "terracotta", {"slices": 4}),
        ("s3d_spatial_proteomics_3d_vol", "3D Multiplexed Proteomics Serial Stack", "dusty_plum", "sage_teal", {"slices": 4}),
        ("s3d_interpolated_missing_slice", "Imputed Inter-Slice 3D Gene Volume", "lab_graphite", "slate_blue", {"slices": 4}),
        ("s3d_common_coordinate_ccf", "Common-Coordinate-Framework 3D Atlas Stack", "slate_blue", "terracotta", {"slices": 4}),
        ("s3d_pancreatic_islet_3d_map", "3D Pancreatic Islet Micro-Organ Stack", "muted_ochre", "sage_teal", {"slices": 3}),
        ("s3d_placenta_villus_3d_tree", "3D Placental Villous Tree Serial Stack", "terracotta", "dusty_plum", {"slices": 4}),
        ("s3d_lung_bronchial_tree_3d", "3D Airway Branching Serial Spatial Stack", "sage_teal", "dusty_plum", {"slices": 3}),
        ("s3d_glioma_infiltration_3d", "3D Glioblastoma Infiltration Volume Stack", "dusty_plum", "terracotta", {"slices": 4}),
        ("s3d_bone_marrow_niche_3d", "3D Bone-Marrow Vascular Niche Volume", "muted_ochre", "slate_blue", {"slices": 3}),
        ("s3d_landmark_fiducial_z_spine", "Fiducial-Registered 3D Serial Tissue Stack", "lab_graphite", "terracotta", {"slices": 4}),
    ]))

    return specs


# ---------------------------------------------------------------------------
# Strict Bounds, Primitive, Palette, Trademark & Uniqueness Validator
# ---------------------------------------------------------------------------
_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
_PATH_TOKEN_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+\.?\d*|\.\d+))")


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
    exp50_dir = kit.EXPANSION_50K_DIR
    if exp50_dir.exists():
        for zf in sorted(exp50_dir.glob("*.jsonl.zst")):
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
    seen_colorless: Dict[str, str] = {}

    errors: List[str] = []
    records: List[Dict[str, Any]] = []
    min_prims, max_prims = 999, 0
    g_x0, g_y0, g_x1, g_y1 = 128.0, 128.0, 0.0, 0.0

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

        tm = check_trademark(iid, f"{title} {' '.join(s['tags'])}", "FigSmith Editorial")
        if tm:
            errors.append(f"{iid} ({title}): ingest_common trademark '{tm}'")
        m_v3 = V3_TRADEMARK_RE.search(f"{iid} {title} {' '.join(s['tags'])}")
        if m_v3:
            errors.append(f"{iid} ({title}): V3 trademark leak '{m_v3.group(0)}'")

        p = PALETTES[s["palette"]]
        sec = PALETTES[s["accent"]]
        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(p, sec, s["params"])
        svg_text = wrap_svg(f"{iid} | {title} ({s['arch']})", els)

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
            "palette": s["palette"],
            "license": "CC0-1.0",
            "tags": list(s["tags"]),
            "ontology": list(s["ontology"]),
            "svg": svg_text,
        })

    if errors:
        raise AssertionError(f"Validation failed with {len(errors)} errors:\n" + "\n".join(errors[:30]))

    assert len(records) == TARGET_COUNT
    assert len(seen_ids) == TARGET_COUNT
    assert len(seen_full) == TARGET_COUNT
    assert len(seen_geom) == TARGET_COUNT
    assert len(seen_colorless) == TARGET_COUNT

    metrics = {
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
