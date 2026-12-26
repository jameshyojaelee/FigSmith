#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 12 Generator:
Subcellular Organelles, Phase Separation & Cytoskeleton.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
(`fs_ed_sb3_*`) icons across 42 genuinely distinct, scientifically accurate geometric
archetype renderers, writing:
  corpus/editorial_scientific/expansion_v3/shard_v3_12.jsonl.zst

Strict quality gates enforced before writing:
  - Exact 1,000 icons, prefix `fs_ed_sb3_`, zero ID collisions
  - 0 `lint_svg_str` errors (zero <text>, gradients, filters, pure-black strokes, NaN/Inf)
  - Primitive count strictly within 8..50 per icon
  - Painted geometric bounds strictly within [14, 14, 114, 114]
  - 1,000/1,000 unique full, comment-stripped, AND colorless geometry hashes
  - 0 trademark leaks (`ingest_common.check_trademark`) and valid visual categories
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
import svg_kit as kit
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from svg_kit import PALETTES, TISSUE_HEXES, WHITE_LUMEN, fmt, lipid_bilayer

SHARD_INDEX = 12
PREFIX = "fs_ed_sb3_"
DOMAIN_TITLE = "Subcellular Organelles, Phase Separation & Cytoskeleton"
EXPECTED_COUNT = 1000
EXPANSION_V3_DIR = kit.EDITORIAL_DIR / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_12.jsonl.zst"

PALETTE_CYCLE: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

SECONDARY_PALETTE: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "terracotta",
}

TERTIARY_PALETTE: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "slate_blue",
    "dusty_plum": "terracotta",
    "lab_graphite": "sage_teal",
}


# ---------------------------------------------------------------------------
# Geometric & Scientific Drawing Helpers (strictly clamped within [15, 113])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def c_pt(x: float, y: float, lo: float = 15.0, hi: float = 113.0) -> Tuple[float, float]:
    return (clamp(x, lo, hi), clamp(y, lo, hi))


def path_poly(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    p0 = c_pt(pts[0][0], pts[0][1])
    parts = [f"M {fmt(p0[0])} {fmt(p0[1])}"]
    for x, y in pts[1:]:
        px, py = c_pt(x, y)
        parts.append(f"L {fmt(px)} {fmt(py)}")
    if closed:
        parts.append("Z")
    return " ".join(parts)


def smooth_closed_blob(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    n: int = 12,
    wobble: float = 0.08,
    phase: float = 0.0,
    freq: int = 3,
) -> str:
    """Smooth closed organic organelle/condensate contour via cubic/quadratic midpoint spline."""
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * ang + phase) + 0.45 * wobble * math.cos((freq + 2) * ang - phase * 0.7)
        pts.append(c_pt(cx + rx * mod * math.cos(ang), cy + ry * mod * math.sin(ang)))
    mids = [
        ((pts[i][0] + pts[(i + 1) % n][0]) * 0.5, (pts[i][1] + pts[(i + 1) % n][1]) * 0.5)
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def smooth_open_curve(pts: Sequence[Tuple[float, float]]) -> str:
    """Smooth quadratic spline through a sequence of waypoints."""
    if len(pts) < 2:
        return ""
    cpts = [c_pt(x, y) for x, y in pts]
    if len(cpts) == 2:
        return f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])} L {fmt(cpts[1][0])} {fmt(cpts[1][1])}"
    cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    for i in range(1, len(cpts) - 1):
        mx = 0.5 * (cpts[i][0] + cpts[i + 1][0])
        my = 0.5 * (cpts[i][1] + cpts[i + 1][1])
        cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mx)} {fmt(my)}")
    cmds.append(f"L {fmt(cpts[-1][0])} {fmt(cpts[-1][1])}")
    return " ".join(cmds)


def batch_circles(
    centers: Sequence[Tuple[float, float, float]],
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.95,
    role: str = "detail",
) -> str:
    """Batch multiple circles `(cx, cy, r)` into one crisp `<path>` to keep primitive counts lean."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        r = max(0.7, r)
        cx = clamp(cx, 15.0 + r, 113.0 - r)
        cy = clamp(cy, 15.0 + r, 113.0 - r)
        rs = fmt(r)
        r2s = fmt(2.0 * r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return kit.path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


def arrow_head(
    x: float,
    y: float,
    dx: float,
    dy: float,
    size: float,
    fill: str,
    stroke: str,
    sw: float = 1.0,
) -> str:
    L = math.hypot(dx, dy)
    if L < 1e-6:
        dx, dy = 1.0, 0.0
    else:
        dx, dy = dx / L, dy / L
    nx, ny = -dy, dx
    x, y = clamp(x, 16.0, 112.0), clamp(y, 16.0, 112.0)
    bx, by = x - dx * size, y - dy * size
    pts = [
        c_pt(x, y),
        c_pt(bx + nx * size * 0.56, by + ny * size * 0.56),
        c_pt(bx - nx * size * 0.56, by - ny * size * 0.56),
    ]
    return kit.polygon(pts, fill=fill, stroke=stroke, sw=sw, role="detail")


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p_ax: Dict[str, str],
    n_ticks_x: int = 4,
    n_ticks_y: int = 4,
    grid: bool = True,
) -> List[str]:
    els: List[str] = []
    if grid:
        gcmds: List[str] = []
        for i in range(1, n_ticks_x):
            gx = x0 + (x1 - x0) * i / n_ticks_x
            gcmds.append(f"M {fmt(gx)} {fmt(y0)} L {fmt(gx)} {fmt(y1)}")
        for j in range(1, n_ticks_y):
            gy = y1 - (y1 - y0) * j / n_ticks_y
            gcmds.append(f"M {fmt(x0)} {fmt(gy)} L {fmt(x1)} {fmt(gy)}")
        if gcmds:
            els.append(kit.path(" ".join(gcmds), fill="none", stroke=p_ax["tint"], sw=0.9, role="detail"))
    els.append(
        kit.path(
            f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}",
            fill="none",
            stroke=p_ax["stroke"],
            sw=1.4,
            role="contour",
        )
    )
    tcmds: List[str] = []
    for i in range(1, n_ticks_x + 1):
        tx = x0 + (x1 - x0) * i / n_ticks_x
        tcmds.append(f"M {fmt(tx)} {fmt(y1)} L {fmt(tx)} {fmt(y1 + 2.5)}")
    for j in range(1, n_ticks_y + 1):
        ty = y1 - (y1 - y0) * j / n_ticks_y
        tcmds.append(f"M {fmt(x0 - 2.5)} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    els.append(kit.path(" ".join(tcmds), fill="none", stroke=p_ax["shade"], sw=0.95, role="detail"))
    return els


def coiled_coil_stalk(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    turns: float,
    p: Dict[str, str],
    sw: float = 1.25,
) -> List[str]:
    """Two intertwined alpha-helical coiled-coil strands between (x1,y1) and (x2,y2)."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-5:
        return []
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    n = max(18, int(turns * 14))
    pts1: List[Tuple[float, float]] = []
    pts2: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        env = math.sin(math.pi * min(1.0, max(0.0, u))) ** 0.35
        off = amp * (0.45 + 0.55 * env) * math.sin(2.0 * math.pi * turns * u)
        px = x1 + u * dx
        py = y1 + u * dy
        pts1.append(c_pt(px + off * nx, py + off * ny))
        pts2.append(c_pt(px - off * nx, py - off * ny))
    return [
        kit.path(path_poly(pts2), fill="none", stroke=p["shade"], sw=sw * 0.92, role="detail"),
        kit.path(path_poly(pts1), fill="none", stroke=p["stroke"], sw=sw, role="contour"),
    ]


def actin_strand(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    bead_r: float,
    p: Dict[str, str],
    *,
    helical_amp: float = 1.35,
    n_beads: int = 12,
) -> List[str]:
    """Right-handed double-helical F-actin filament rendered as batched G-actin subunits + backbone."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-5:
        return []
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    s1: List[Tuple[float, float, float]] = []
    s2: List[Tuple[float, float, float]] = []
    for i in range(n_beads):
        u = (i + 0.5) / n_beads
        ang = 2.0 * math.pi * 1.45 * u
        off = helical_amp * math.sin(ang)
        bx = x1 + u * dx
        by = y1 + u * dy
        s1.append((bx + off * nx, by + off * ny, bead_r))
        s2.append((bx - off * nx, by - off * ny, bead_r * 0.94))
    return [
        kit.line(clamp(x1), clamp(y1), clamp(x2), clamp(y2), stroke=p["shade"], sw=1.1, role="detail"),
        batch_circles(s2, fill=p["tint"], stroke=p["shade"], sw=0.9, role="detail"),
        batch_circles(s1, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"),
    ]


def microtubule_track(
    x1: float,
    x2: float,
    y_center: float,
    half_h: float,
    p: Dict[str, str],
    *,
    n_dimers: int = 10,
    rows: int = 3,
) -> List[str]:
    """Longitudinal microtubule cylinder with alternating alpha/beta-tubulin protofilament seams."""
    x1, x2 = clamp(x1, 16.0, 112.0), clamp(x2, 16.0, 112.0)
    y_top = clamp(y_center - half_h, 16.0, 110.0)
    h = min(2.0 * half_h, 112.0 - y_top)
    els: List[str] = [
        kit.rect(x1, y_top, x2 - x1, h, rx=min(3.0, h * 0.25), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour")
    ]
    # Horizontal protofilament rails + dimer cross-seams batched into one path
    seams: List[str] = []
    for r in range(1, rows):
        ry = y_top + h * r / rows
        seams.append(f"M {fmt(x1 + 1.0)} {fmt(ry)} L {fmt(x2 - 1.0)} {fmt(ry)}")
    dx = (x2 - x1) / n_dimers
    for k in range(1, n_dimers):
        sx = x1 + k * dx
        seams.append(f"M {fmt(sx)} {fmt(y_top + 0.6)} L {fmt(sx)} {fmt(y_top + h - 0.6)}")
    els.append(kit.path(" ".join(seams), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
    # Alternating beta-tubulin shaded tiles batched into one filled path
    tiles: List[str] = []
    rh = h / rows
    for r in range(rows):
        ry = y_top + r * rh + 0.6
        for k in range(n_dimers):
            if (k + r) % 2 == 0:
                tx = x1 + k * dx + 0.6
                tw = max(1.0, dx - 1.2)
                th = max(1.0, rh - 1.2)
                tiles.append(
                    f"M {fmt(tx)} {fmt(ry)} h {fmt(tw)} v {fmt(th)} h -{fmt(tw)} Z"
                )
    if tiles:
        els.append(kit.path(" ".join(tiles), fill=p["base"], stroke="none"))
    return els


def lipid_ring_vesicle(
    cx: float,
    cy: float,
    r_outer: float,
    bilayer_w: float,
    p: Dict[str, str],
    *,
    lumen_fill: str | None = None,
    n_heads: int = 18,
    head_r: float = 1.65,
) -> List[str]:
    """Closed spherical vesicle with dual lipid bilayer contours and outer phospholipid head beads."""
    r_outer = min(r_outer, 44.0)
    cx = clamp(cx, 16.0 + r_outer, 112.0 - r_outer)
    cy = clamp(cy, 16.0 + r_outer, 112.0 - r_outer)
    r_inner = max(3.5, r_outer - bilayer_w)
    els: List[str] = [
        kit.circle(cx, cy, r_outer, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"),
        kit.circle(cx, cy, r_inner, fill=lumen_fill or WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"),
    ]
    heads = []
    for i in range(n_heads):
        ang = 2.0 * math.pi * i / n_heads
        heads.append((cx + r_outer * math.cos(ang), cy + r_outer * math.sin(ang), head_r))
    els.append(batch_circles(heads, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


def safe_bilayer(
    x1: float,
    x2: float,
    y_mid: float,
    half_h: float,
    p: Dict[str, str],
    *,
    curve: float = 0.0,
    gap_ranges: Sequence[Tuple[float, float]] = (),
    head_r: float = 1.9,
    max_heads: int = 12,
) -> List[str]:
    """Wrapper around `svg_kit.lipid_bilayer` that guarantees bounds inside [15, 113] and lean primitives."""
    x1 = clamp(x1, 18.0, 108.0)
    x2 = clamp(x2, x1 + 14.0, 110.0)
    y_mid = clamp(y_mid, 24.0 + half_h, 104.0 - half_h)
    return lipid_bilayer(
        x1,
        x2,
        y_mid,
        half_h,
        p,
        curve=curve,
        head_r=head_r,
        pitch_factor=1.1,
        draw_tails=True,
        gap_ranges=gap_ranges,
        max_heads_per_leaflet=max_heads,
    )


# ---------------------------------------------------------------------------
# Archetype Renderers 01..10 (LLPS Phase Separation + NPC & Ran Transport)
# ---------------------------------------------------------------------------

def render_01_llps_nucleation(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """LLPS biomolecular condensate nucleation: multivalent sticker-spacer polymers assembling into droplets."""
    els: List[str] = []
    mode = cfg.get("mode", "nucleation")
    n_drop = cfg.get("n_drop", 2 + (idx % 3))
    r_main = cfg.get("r_main", 18.0 + (idx % 4) * 2.2)
    phase = idx * 0.43

    # Subtle dilute-phase boundary enclosure
    els.append(kit.rect(16.0, 16.0, 96.0, 96.0, rx=14.0, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    if mode == "nucleation":
        # Central growing condensate droplet + flanking nascent seeds
        cx, cy = 64.0 + ((idx % 5) - 2) * 2.8, 62.0 + ((idx % 3) - 1) * 2.5
        els.append(kit.circle(cx, cy, r_main + 4.5, fill=WHITE_LUMEN, stroke=p["base"], sw=0.95, role="detail"))
        els.append(kit.circle(cx, cy, r_main, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Internal multivalent sticker-spacer crosslinked network
        net_cmds: List[str] = []
        nodes: List[Tuple[float, float, float]] = []
        n_nodes = 5 + (idx % 4)
        for k in range(n_nodes):
            ang = phase + 2.0 * math.pi * k / n_nodes
            rr = r_main * (0.42 + 0.24 * ((k + idx) % 2))
            nx, ny = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
            nodes.append((nx, ny, 2.3))
        for k in range(len(nodes)):
            x1, y1, _ = nodes[k]
            x2, y2, _ = nodes[(k + 1) % len(nodes)]
            net_cmds.append(f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}")
        els.append(kit.path(" ".join(net_cmds), fill="none", stroke=p["tint"], sw=1.05, role="detail"))
        els.append(batch_circles(nodes, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        # Dilute-phase monomers diffusing inward
        sat_pts: List[Tuple[float, float, float]] = []
        poly_cmds: List[str] = []
        for k in range(5 + (idx % 3)):
            ang = phase * 0.7 + 2.0 * math.pi * k / (5 + (idx % 3))
            dist = r_main + 14.0 + (k % 2) * 5.0
            mx = clamp(cx + dist * math.cos(ang), 21.0, 107.0)
            my = clamp(cy + dist * math.sin(ang), 21.0, 107.0)
            sat_pts.append((mx, my, 2.6))
            ax = clamp(cx + (r_main + 7.0) * math.cos(ang), 20.0, 108.0)
            ay = clamp(cy + (r_main + 7.0) * math.sin(ang), 20.0, 108.0)
            poly_cmds.append(f"M {fmt(mx)} {fmt(my)} L {fmt(ax)} {fmt(ay)}")
        els.append(kit.path(" ".join(poly_cmds), fill="none", stroke=p2["shade"], sw=0.95, dash="2.4 2", role="detail"))
        for mx, my, mr in sat_pts:
            els.append(kit.circle(mx, my, mr, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    elif mode == "ostwald":
        # Ostwald ripening: large growing condensate absorbing shrinking small droplets
        lx, ly = 75.0 - (idx % 3) * 2.5, 64.0 + ((idx % 3) - 1) * 2.5
        lr = min(26.0, r_main + 3.5)
        els.append(kit.circle(lx, ly, lr, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(lx - 4.0, ly - 4.0, lr * 0.42, fill=p["tint"], stroke="none"))
        smalls = [
            (31.0 + (idx % 3) * 2.0, 42.0 + (idx % 4) * 2.0, 7.5 - (idx % 3) * 0.7),
            (33.0 + (idx % 4) * 1.8, 84.0 - (idx % 3) * 2.2, 6.8 + (idx % 2) * 0.9),
            (46.0 + (idx % 3) * 2.2, 29.0 + (idx % 3) * 1.5, 5.4),
        ]
        flux: List[str] = []
        for sx, sy, sr in smalls[:n_drop]:
            els.append(kit.circle(sx, sy, sr, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
            dx, dy = lx - sx, ly - sy
            L = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / L, dy / L
            p1x, p1y = sx + ux * (sr + 2.5), sy + uy * (sr + 2.5)
            p2x, p2y = lx - ux * (lr + 3.5), ly - uy * (lr + 3.5)
            flux.append(f"M {fmt(p1x)} {fmt(p1y)} L {fmt(p2x)} {fmt(p2y)}")
            els.append(arrow_head(p2x, p2y, ux, uy, 4.0, p2["base"], p2["stroke"]))
        els.append(kit.path(" ".join(flux), fill="none", stroke=p2["stroke"], sw=1.1, dash="3 2", role="detail"))
    else:  # sticker_spacer / scaffold_client
        # Multivalent disordered chains with sticker beads forming mesoscale cluster
        cx, cy = 64.0, 64.0
        els.append(kit.path(smooth_closed_blob(cx, cy, 31.0 + (idx % 4) * 1.5, 28.0 + (idx % 3) * 1.6, n=12, wobble=0.07, phase=phase), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        chain_cmds: List[str] = []
        stickers: List[Tuple[float, float, float]] = []
        clients: List[Tuple[float, float, float]] = []
        n_chains = 4 + (idx % 3)
        for c in range(n_chains):
            ang0 = phase + 2.0 * math.pi * c / n_chains
            pts = []
            for s in range(5):
                u = (s - 2) / 2.0
                r = 7.0 + abs(u) * 14.0
                a = ang0 + u * 0.72
                px, py = cx + r * math.cos(a), cy + r * math.sin(a)
                pts.append((px, py))
                if s in (1, 3):
                    stickers.append((px, py, 2.8))
                elif s == 2:
                    clients.append((px, py, 2.2))
            chain_cmds.append(smooth_open_curve(pts))
        for cmd in chain_cmds:
            els.append(kit.path(cmd, fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(batch_circles(stickers, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        for cx_, cy_, cr_ in clients:
            els.append(kit.circle(cx_, cy_, cr_, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


def render_02_llps_fusion_coalescence(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Liquid condensate droplet fusion, capillary neck coalescence, or fission."""
    els: List[str] = []
    mode = cfg.get("mode", "coalescence")
    neck = cfg.get("neck", 7.0 + (idx % 5) * 2.4)
    tilt = math.radians(((idx % 5) - 2) * 8.0)
    r1 = cfg.get("r1", 20.0 + (idx % 3) * 1.6)
    r2 = cfg.get("r2", 18.0 + ((idx + 1) % 3) * 1.8)
    sep = cfg.get("sep", 31.0 - (idx % 4) * 2.5)

    cx, cy = 64.0, 64.0
    dx, dy = math.cos(tilt), math.sin(tilt)
    nx, ny = -dy, dx
    c1x, c1y = cx - dx * sep * 0.52, cy - dy * sep * 0.52
    c2x, c2y = cx + dx * sep * 0.52, cy + dy * sep * 0.52

    if mode == "coalescence":
        # Smooth fused peanut / hourglass envelope built parametrically
        pts: List[Tuple[float, float]] = []
        n_ang = 32
        for i in range(n_ang):
            th = 2.0 * math.pi * i / n_ang
            ct, st = math.cos(th), math.sin(th)
            # Peanut profile in local coordinates
            lx = (sep * 0.52 + 0.5 * (r1 + r2)) * ct
            # Interpolate width between lobes and neck
            lobe_w = (r1 if ct < 0 else r2) * (1.0 - 0.15 * abs(ct))
            pinch = math.exp(-((ct * 2.5) ** 2))
            ly = (lobe_w * (1.0 - pinch) + neck * pinch) * st
            wx = cx + lx * dx + ly * nx
            wy = cy + lx * dy + ly * ny
            pts.append(c_pt(wx, wy))
        els.append(kit.path(path_poly(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Inner mixing vortex lobes
        els.append(kit.circle(c1x, c1y, r1 * 0.52, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(c2x, c2y, r2 * 0.52, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        # Mixing streamline & surface-tension relaxation arrows
        els.append(kit.path(
            f"M {fmt(c1x)} {fmt(c1y)} Q {fmt(cx)} {fmt(cy - neck * 0.6)} {fmt(c2x)} {fmt(c2y)}",
            fill="none", stroke=WHITE_LUMEN, sw=1.25, role="detail",
        ))
        els.append(kit.path(
            f"M {fmt(c2x)} {fmt(c2y)} Q {fmt(cx)} {fmt(cy + neck * 0.6)} {fmt(c1x)} {fmt(c1y)}",
            fill="none", stroke=p["shade"], sw=1.0, dash="2.5 2", role="detail",
        ))
        # Capillary neck outward widening arrows
        for sgn in (-1.0, 1.0):
            ax1, ay1 = cx + sgn * nx * (neck + 2.0), cy + sgn * ny * (neck + 2.0)
            ax2, ay2 = cx + sgn * nx * (neck + 13.0), cy + sgn * ny * (neck + 13.0)
            els.append(kit.line(clamp(ax1), clamp(ay1), clamp(ax2), clamp(ay2), stroke=p2["stroke"], sw=1.2))
            els.append(arrow_head(ax2, ay2, sgn * nx, sgn * ny, 4.0, p2["base"], p2["stroke"]))
    elif mode == "triple_merge":
        # Three droplets coalescing around a central junction
        r = 16.5 + (idx % 3) * 1.2
        dist = 18.5 + (idx % 4) * 1.4
        centers = []
        for k in range(3):
            a = math.radians(-90 + 120 * k + (idx % 5) * 6)
            centers.append((cx + dist * math.cos(a), cy + dist * math.sin(a)))
        els.append(kit.circle(cx, cy, r * 0.85, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
        for k, (x, y) in enumerate(centers):
            pal = (p, p2, p3)[k]
            els.append(kit.circle(x, y, r, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(kit.circle(x, y, r * 0.45, fill=pal["base"], stroke="none"))
            ux, uy = (cx - x) / dist, (cy - y) / dist
            els.append(kit.line(x + ux * (r * 0.55), y + uy * (r * 0.55), cx - ux * 5.0, cy - uy * 5.0, stroke=pal["stroke"], sw=1.1))
            els.append(arrow_head(cx - ux * 4.5, cy - uy * 4.5, ux, uy, 3.6, pal["base"], pal["stroke"]))
    else:  # fission / shear_split
        # Droplet splitting / shearing into two daughters
        els.append(kit.circle(c1x - 5.0, c1y, r1 * 0.85, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(c2x + 5.0, c2y, r2 * 0.85, fill=p2["base"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(
            f"M {fmt(c1x + r1 * 0.3)} {fmt(c1y - 4.5)} Q {fmt(cx)} {fmt(cy - 1.2)} {fmt(c2x - r2 * 0.3)} {fmt(c2y - 4.5)} "
            f"L {fmt(c2x - r2 * 0.3)} {fmt(c2y + 4.5)} Q {fmt(cx)} {fmt(cy + 1.2)} {fmt(c1x + r1 * 0.3)} {fmt(c1y + 4.5)} Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail",
        ))
        # Outward separation arrows + scission shear ticks
        els.append(kit.line(c1x - r1 * 0.9, c1y, 17.5, c1y, stroke=p["stroke"], sw=1.25))
        els.append(arrow_head(17.0, c1y, -1.0, 0.0, 4.0, p["base"], p["stroke"]))
        els.append(kit.line(c2x + r2 * 0.9, c2y, 110.5, c2y, stroke=p2["stroke"], sw=1.25))
        els.append(arrow_head(111.0, c2y, 1.0, 0.0, 4.0, p2["base"], p2["stroke"]))
        els.append(kit.line(cx, cy - 16.0, cx, cy + 16.0, stroke=p3["stroke"], sw=1.0, dash="2.5 2"))
        els.append(kit.circle(c1x - 7.0, c1y - 3.5, 4.2, fill=p["tint"], stroke="none"))
        els.append(kit.circle(c2x + 3.0, c2y - 3.5, 4.0, fill=p2["tint"], stroke="none"))
    return els


def render_03_llps_wetting(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Condensate surface wetting on lipid bilayer or chromatin with Young-Dupre contact angle."""
    els: List[str] = []
    mode = cfg.get("mode", "partial")
    theta_deg = cfg.get("theta_deg", 55.0 + (idx % 6) * 14.0)
    y_mem = cfg.get("y_mem", 79.0 + (idx % 3) * 1.8)
    curve = cfg.get("curve", -6.0 if mode == "engulf" else (idx % 3 - 1) * 3.0)

    if mode == "chromatin_wetting":
        # Condensate wetting along a beads-on-a-string chromatin fiber
        pts = [(18.0 + i * 15.2, 66.0 + 9.0 * math.sin(i * 0.95 + idx * 0.35)) for i in range(7)]
        els.append(kit.path(smooth_open_curve(pts), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        cx, cy = 64.0 + ((idx % 3) - 1) * 4.0, 62.0
        rx, ry = 28.0 + (idx % 4) * 2.0, 21.0 + (idx % 3) * 1.8
        els.append(kit.path(smooth_closed_blob(cx, cy, rx, ry, n=12, wobble=0.06, phase=idx * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(smooth_open_curve(pts), fill="none", stroke=p2["stroke"], sw=1.35, role="detail"))
        nucs = [(x, y, 4.3) for x, y in pts]
        for nx_, ny_, nr_ in nucs:
            els.append(kit.circle(nx_, ny_, nr_, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        # Epigenetic reader clusters inside condensate
        readers = [
            (cx - 12.0, cy - 8.5, 2.7),
            (cx + 2.0, cy - 11.0, 2.5),
            (cx + 13.0, cy - 6.0, 2.6),
            (cx - 6.0, cy + 10.5, 2.5),
            (cx + 10.0, cy + 9.0, 2.4),
        ]
        els.append(batch_circles(readers, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Membrane substrate using svg_kit.lipid_bilayer
    els.extend(safe_bilayer(18.0, 110.0, y_mem, 5.2, p2, curve=curve, head_r=1.8, max_heads=12))

    # Spherical cap geometry resting on membrane top leaflet
    y_surf = y_mem - 5.2 + curve * 0.45
    cap_half_w = cfg.get("cap_w", 24.0 + (idx % 4) * 3.0)
    cap_h = cap_half_w * math.tan(math.radians(max(22.0, min(145.0, theta_deg)) * 0.5))
    cap_h = clamp(cap_h, 12.0, 44.0)
    xL, xR = clamp(64.0 - cap_half_w, 22.0, 56.0), clamp(64.0 + cap_half_w, 72.0, 106.0)
    y_apex = clamp(y_surf - cap_h, 18.0, y_surf - 10.0)

    if mode == "engulf":
        # Membrane-bending / engulfment wetting droplet
        r = 21.0 + (idx % 3) * 1.8
        cy = clamp(y_mem - 12.0, 38.0, 68.0)
        els.append(kit.circle(64.0, cy, r, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(64.0, cy, r * 0.52, fill=p["base"], stroke=p["shade"], sw=0.95, role="detail"))
        # Downward capillary indentation arrows
        for sx in (48.0, 80.0):
            els.append(kit.line(sx, cy + r * 0.65, sx, y_mem + 12.0, stroke=p3["stroke"], sw=1.15))
            els.append(arrow_head(sx, y_mem + 13.0, 0.0, 1.0, 3.8, p3["base"], p3["stroke"]))
    else:
        # Spherical cap droplet with tangent contact-angle vector
        ctrl_x_off = cap_half_w * (0.25 if theta_deg > 95 else 0.72)
        d_cap = (
            f"M {fmt(xL)} {fmt(y_surf)} "
            f"C {fmt(xL - ctrl_x_off * 0.4)} {fmt(y_apex + cap_h * 0.2)}, "
            f"{fmt(64.0 - cap_half_w * 0.55)} {fmt(y_apex)}, {fmt(64.0)} {fmt(y_apex)} "
            f"C {fmt(64.0 + cap_half_w * 0.55)} {fmt(y_apex)}, "
            f"{fmt(xR + ctrl_x_off * 0.4)} {fmt(y_apex + cap_h * 0.2)}, {fmt(xR)} {fmt(y_surf)} Z"
        )
        els.append(kit.path(d_cap, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Internal dense-phase cluster dots
        inner_pts = [
            (64.0 - cap_half_w * 0.35, y_surf - cap_h * 0.32, 2.7),
            (64.0, y_surf - cap_h * 0.56, 3.1),
            (64.0 + cap_half_w * 0.32, y_surf - cap_h * 0.36, 2.5),
            (64.0 - cap_half_w * 0.12, y_surf - cap_h * 0.22, 2.2),
            (64.0 + cap_half_w * 0.16, y_surf - cap_h * 0.65, 2.1),
        ]
        els.append(batch_circles(inner_pts, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Contact angle tangent vector at right three-phase contact line
        ang_rad = math.radians(max(25.0, min(145.0, theta_deg)))
        tx = xR - 17.0 * math.cos(ang_rad)
        ty = y_surf - 17.0 * math.sin(ang_rad)
        els.append(kit.line(xR, y_surf, clamp(tx), clamp(ty), stroke=p3["stroke"], sw=1.25, dash="3 2"))
        els.append(kit.circle(xR, y_surf, 2.4, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        if cap_h < 22.0:
            # Dilute-phase protein recruitment & prewetting condensation arrows above thin wetting film
            y_cloud = clamp(y_apex - 16.0 - (idx % 4) * 1.5, 24.0, 52.0)
            cloud = [
                (40.0 + (idx % 3) * 2.0, y_cloud, 2.5),
                (55.0, y_cloud - 4.0, 2.8),
                (72.0, y_cloud - 2.5, 2.6),
                (87.0 - (idx % 3) * 2.0, y_cloud + 1.0, 2.5),
            ]
            els.append(batch_circles(cloud, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(kit.line(64.0, y_cloud + 2.0, 64.0, y_apex - 3.5, stroke=p3["stroke"], sw=1.15, dash="2.4 1.8"))
            els.append(arrow_head(64.0, y_apex - 2.5, 0.0, 1.0, 3.6, p3["base"], p3["stroke"]))
    return els


def render_04_llps_multiphase_nucleolus(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Core-shell multiphase condensate & tripartite nucleolus (FC / DFC / GC nested immiscible phases)."""
    els: List[str] = []
    mode = cfg.get("mode", "tripartite")
    cx, cy = 64.0, 64.0
    r_gc = cfg.get("r_gc", 39.0 + (idx % 4) * 1.4)
    phase = idx * 0.52

    if mode == "tripartite":
        # Outer Granular Component (GC)
        els.append(kit.path(smooth_closed_blob(cx, cy, r_gc, r_gc * 0.94, n=14, wobble=0.05, phase=phase), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # 2 to 4 DFC shells each enclosing an FC core
        n_fc = cfg.get("n_fc", 2 + (idx % 3))
        fc_centers: List[Tuple[float, float, float]] = []
        for k in range(n_fc):
            ang = phase + 2.0 * math.pi * k / n_fc
            dist = 15.5 if n_fc > 1 else 0.0
            fx = cx + dist * math.cos(ang)
            fy = cy + dist * math.sin(ang)
            r_dfc = 12.2 - n_fc * 0.7 + (k % 2) * 1.1
            els.append(kit.circle(fx, fy, r_dfc, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
            els.append(kit.circle(fx, fy, r_dfc * 0.52, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
            fc_centers.append((fx, fy, 2.0))
        # GC preribosomal granules around periphery
        granules: List[Tuple[float, float, float]] = []
        for k in range(10):
            ang = phase * 0.6 + 2.0 * math.pi * k / 10.0
            rr = r_gc * 0.78
            granules.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang), 2.0))
        for gx, gy, gr in granules:
            els.append(kit.circle(gx, gy, gr, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    elif mode == "janus":
        # Partially engulfed two-phase Janus condensate (surface tension balance)
        rA = 24.0 + (idx % 3) * 1.5
        rB = 20.0 + ((idx + 1) % 3) * 1.5
        off = 15.0 + (idx % 4) * 1.8
        els.append(kit.circle(cx - off * 0.55, cy, rA, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(cx + off * 0.65, cy, rB, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        # Shared interface lens & distinct molecular client clusters
        els.append(kit.path(
            f"M {fmt(cx + 1.0)} {fmt(cy - 15.0)} Q {fmt(cx - 5.0)} {fmt(cy)} {fmt(cx + 1.0)} {fmt(cy + 15.0)}",
            fill="none", stroke=p3["stroke"], sw=1.3, role="contour",
        ))
        ptsA = [(cx - off * 0.7 - 5 + (k % 2) * 7, cy - 8 + k * 4.2, 2.4) for k in range(5)]
        ptsB = [(cx + off * 0.75 + (k % 2) * 5, cy - 7 + k * 3.8, 2.2) for k in range(5)]
        for ax_, ay_, ar_ in ptsA:
            els.append(kit.circle(ax_, ay_, ar_, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        for bx_, by_, br_ in ptsB:
            els.append(kit.circle(bx_, by_, br_, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    else:  # hollow_shell / vacuolated
        # Hollow vesicle-like / double-emulsion condensate with aqueous vacuole core
        els.append(kit.circle(cx, cy, r_gc, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, r_gc * 0.68, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx + ((idx % 3) - 1) * 2.5, cy, r_gc * 0.34, fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.2, role="contour"))
        ring_dots = [
            (cx + r_gc * 0.83 * math.cos(phase + 2.0 * math.pi * k / 12),
             cy + r_gc * 0.83 * math.sin(phase + 2.0 * math.pi * k / 12), 2.1)
            for k in range(12)
        ]
        els.append(batch_circles(ring_dots, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        inner_dots = [
            (cx + r_gc * 0.51 * math.cos(phase + 2.0 * math.pi * k / 8),
             cy + r_gc * 0.51 * math.sin(phase + 2.0 * math.pi * k / 8), 1.9)
            for k in range(8)
        ]
        for ix_, iy_, ir_ in inner_dots:
            els.append(kit.circle(ix_, iy_, ir_, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


def render_05_llps_gel_amyloid_aging(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Condensate liquid-to-gel viscoelastic maturation and starburst amyloid fibrillization."""
    els: List[str] = []
    mode = cfg.get("mode", "starburst")
    cx, cy = 64.0, 64.0
    r_core = cfg.get("r_core", 18.0 + (idx % 4) * 1.8)
    n_fib = cfg.get("n_fib", 9 + (idx % 5))
    phase = idx * 0.39

    if mode == "starburst":
        # Rigid cross-beta amyloid fibrils nucleating at droplet rim and piercing outward
        fib_cmds: List[str] = []
        rung_cmds: List[str] = []
        for k in range(n_fib):
            ang = phase + 2.0 * math.pi * k / n_fib
            flen = 24.0 + (k % 3) * 4.5 + (idx % 3) * 1.8
            x0, y0 = cx + (r_core * 0.55) * math.cos(ang), cy + (r_core * 0.55) * math.sin(ang)
            x1, y1 = clamp(cx + (r_core + flen) * math.cos(ang), 17.0, 111.0), clamp(cy + (r_core + flen) * math.sin(ang), 17.0, 111.0)
            nx, ny = -math.sin(ang), math.cos(ang)
            fib_cmds.append(f"M {fmt(x0 + nx * 1.1)} {fmt(y0 + ny * 1.1)} L {fmt(x1 + nx * 0.7)} {fmt(y1 + ny * 0.7)}")
            fib_cmds.append(f"M {fmt(x0 - nx * 1.1)} {fmt(y0 - ny * 1.1)} L {fmt(x1 - nx * 0.7)} {fmt(y1 - ny * 0.7)}")
            # Cross-beta rungs
            for u in (0.45, 0.65, 0.85):
                rx, ry = x0 + u * (x1 - x0), y0 + u * (y1 - y0)
                rung_cmds.append(f"M {fmt(rx - nx * 1.6)} {fmt(ry - ny * 1.6)} L {fmt(rx + nx * 1.6)} {fmt(ry + ny * 1.6)}")
        els.append(kit.circle(cx, cy, r_core + 4.0, fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
        for fcmd in fib_cmds[:n_fib]:
            els.append(kit.path(fcmd, fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(kit.path(" ".join(fib_cmds[n_fib:]), fill="none", stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(kit.path(" ".join(rung_cmds), fill="none", stroke=p2["base"], sw=0.95, role="detail"))
        els.append(kit.circle(cx, cy, r_core * 0.72, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(cx, cy, r_core * 0.34, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    elif mode == "gel_mesh":
        # Percolated viscoelastic hydrogel network inside arrested condensate
        els.append(kit.path(smooth_closed_blob(cx, cy, 38.0, 35.0, n=12, wobble=0.05, phase=phase), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        nodes: List[Tuple[float, float, float]] = []
        rings = [(0.0, 1), (15.5, 6), (28.5, 10)]
        for rr, cnt in rings:
            for k in range(cnt):
                ang = phase + 2.0 * math.pi * k / cnt
                nodes.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang), 2.5 if rr < 20 else 2.1))
        edges: List[str] = []
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                d = math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1])
                if 10.0 <= d <= 18.5:
                    edges.append(f"M {fmt(nodes[i][0])} {fmt(nodes[i][1])} L {fmt(nodes[j][0])} {fmt(nodes[j][1])}")
        els.append(kit.path(" ".join(edges), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        for nx_, ny_, nr_ in nodes:
            els.append(kit.circle(nx_, ny_, nr_, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:  # aging_timeline (liquid -> gel -> fibril progression left-to-right)
        # 3-stage maturation progression with viscoelastic aging trajectory below
        y0 = 59.0 + ((idx % 5) - 2) * 2.2
        # Stage 1: liquid droplet
        els.append(kit.circle(29.0, y0, 13.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(26.5, y0 - 2.8, 5.0, fill=p["base"], stroke="none"))
        # Arrow 1->2
        els.append(kit.line(44.5, y0, 49.0, y0, stroke=p["stroke"], sw=1.2))
        els.append(arrow_head(49.8, y0, 1.0, 0.0, 3.4, p["base"], p["stroke"]))
        # Stage 2: viscoelastic gel with internal mesh
        els.append(kit.circle(64.0, y0, 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        mesh = [
            f"M 54 {fmt(y0 - 4.5)} L 74 {fmt(y0 - 4.5)}",
            f"M 54 {fmt(y0 + 4.5)} L 74 {fmt(y0 + 4.5)}",
            f"M 59.5 {fmt(y0 - 10)} L 59.5 {fmt(y0 + 10)}",
            f"M 68.5 {fmt(y0 - 10)} L 68.5 {fmt(y0 + 10)}",
        ]
        els.append(kit.path(" ".join(mesh), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Arrow 2->3
        els.append(kit.line(79.5, y0, 84.5, y0, stroke=p2["stroke"], sw=1.2))
        els.append(arrow_head(85.5, y0, 1.0, 0.0, 3.4, p2["base"], p2["stroke"]))
        # Stage 3: rigid amyloid bundle
        els.append(kit.circle(98.5, y0, 11.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        spokes = []
        for k in range(6):
            ang = phase + math.pi * k / 3.0
            spokes.append(
                f"M {fmt(98.5 + 4 * math.cos(ang))} {fmt(y0 + 4 * math.sin(ang))} "
                f"L {fmt(clamp(98.5 + 16.0 * math.cos(ang)))} {fmt(clamp(y0 + 16.0 * math.sin(ang)))}"
            )
        els.append(kit.path(" ".join(spokes), fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        # Rising viscoelasticity / maturation timeline progression track below
        y_bar = clamp(y0 + 28.0, 82.0, 102.0)
        els.append(kit.path(f"M 24 {fmt(y_bar + 4.0)} Q 64 {fmt(y_bar + 2.0)} 104 {fmt(y_bar - 7.0)}", fill="none", stroke=p3["stroke"], sw=1.25, dash="3 2", role="detail"))
        els.append(arrow_head(105.0, y_bar - 7.3, 0.95, -0.3, 3.6, p3["base"], p3["stroke"]))
        els.append(batch_circles([(29.0, y_bar + 3.2, 2.2), (64.0, y_bar + 0.5, 2.4), (98.5, y_bar - 5.2, 2.6)], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    return els


def render_06_llps_rnp_granules(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Ribonucleoprotein condensates: Stress granules, P-bodies, and transcriptional super-enhancer hubs."""
    els: List[str] = []
    mode = cfg.get("mode", "stress_granule")
    cx, cy = 64.0, 64.0
    phase = idx * 0.48
    rx = 39.0 + (idx % 4) * 1.4
    ry = 34.0 + (idx % 3) * 1.8

    # Non-membrane-bound phase boundary (dashed outer halo + matte condensate body)
    els.append(kit.path(smooth_closed_blob(cx, cy, rx + 3.0, ry + 3.0, n=12, wobble=0.06, phase=phase), fill="none", stroke=p["shade"], sw=1.0, dash="3 2.5", role="detail"))
    els.append(kit.path(smooth_closed_blob(cx, cy, rx, ry, n=12, wobble=0.06, phase=phase), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if mode == "stress_granule":
        # Wavy untranslated mRNA strands + G3BP1/TIA1 oligomer cores + stalled 40S subunits
        rna_cmds: List[str] = []
        for r in range(3):
            y0 = cy - 14.0 + r * 14.0
            pts = [(cx - 24.0 + k * 9.6, y0 + 4.5 * math.sin(k * 1.4 + phase + r)) for k in range(6)]
            rna_cmds.append(smooth_open_curve(pts))
        els.append(kit.path(" ".join(rna_cmds), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # Stalled 40S small ribosomal subunits (ellipses along mRNA)
        for k in range(3 + (idx % 2)):
            sx = cx - 18.0 + k * 12.0
            sy = cy - 12.0 + (k % 3) * 12.0
            els.append(kit.ellipse(sx, sy, 5.2, 3.4, fill=p3["base"], stroke=p3["stroke"], sw=1.05, role="detail"))
        # G3BP1/TIA1 multivalent RBP nodes
        nodes = [(cx - 12 + (k % 3) * 12, cy - 6 + (k // 3) * 14, 2.9) for k in range(6)]
        for nx_, ny_, nr_ in nodes:
            els.append(kit.circle(nx_, ny_, nr_, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "p_body":
        # Processing body: decapping DCP1/2, XRN1 exonuclease pacman, mRNA decay loops
        els.append(kit.circle(cx, cy, 17.0 + (idx % 3) * 1.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.05, role="detail"))
        # Curved mRNA stem-loop hairpins undergoing 5'-3' decay
        hairpins: List[str] = []
        for k in range(4):
            ang = phase + 2.0 * math.pi * k / 4.0
            px, py = cx + 17.0 * math.cos(ang), cy + 17.0 * math.sin(ang)
            qx, qy = cx + 28.0 * math.cos(ang + 0.3), cy + 28.0 * math.sin(ang + 0.3)
            hairpins.append(f"M {fmt(cx + 8 * math.cos(ang))} {fmt(cy + 8 * math.sin(ang))} Q {fmt(px)} {fmt(py)} {fmt(qx)} {fmt(qy)}")
        els.append(kit.path(" ".join(hairpins), fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        # Exonuclease/decapping enzyme complexes
        enz = [(cx + 22 * math.cos(phase + 2 * math.pi * k / 5), cy + 22 * math.sin(phase + 2 * math.pi * k / 5), 4.0) for k in range(5)]
        for ex_, ey_, er_ in enz:
            els.append(kit.circle(ex_, ey_, er_, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(cx, cy, 6.5, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))
    else:  # transcriptional_hub
        # Super-enhancer / Pol II + Mediator transcriptional condensate on looped DNA
        loop_d = f"M 20 82 C 32 52, 46 34, 64 36 C 82 38, 94 56, 108 82"
        els.append(kit.path(loop_d, fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        # Pol II cluster + Mediator / BRD4 IDR scaffold
        pol_pts = [
            (54.0, 56.0, 6.2),
            (72.0, 54.0, 5.8),
            (63.0, 69.0, 6.0),
        ]
        for px, py, pr in pol_pts:
            els.append(kit.circle(px, py, pr, fill=p3["base"], stroke=p3["stroke"], sw=1.25, role="contour"))
        # Nascent RNA transcripts emerging
        tr_cmds = [
            f"M 54 50 Q 48 39 {fmt(42 + (idx % 4) * 2)} 31",
            f"M 72 48 Q 79 38 {fmt(85 - (idx % 4) * 2)} 30",
        ]
        els.append(kit.path(" ".join(tr_cmds), fill="none", stroke=p2["shade"], sw=1.2, dash="2.5 1.8", role="detail"))
        tf_dots = [(40 + k * 12, 48 + (k % 2) * 24, 2.7) for k in range(5)]
        els.append(batch_circles(tf_dots, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_07_llps_phase_diagram(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """LLPS phase diagram: exact binodal coexistence curve, inner dashed spinodal curve, critical point & tie lines."""
    els: List[str] = []
    mode = cfg.get("mode", "ucst")
    pg = PALETTES["lab_graphite"]
    x0, y0, x1, y1 = 22.0, 20.0, 110.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, pg, n_ticks_x=4, n_ticks_y=4, grid=True))

    xc = 64.0 + ((idx % 5) - 2) * 2.4
    width_b = 34.0 + (idx % 4) * 2.0
    width_s = width_b * (0.58 + (idx % 3) * 0.05)

    if mode == "ucst":
        # Upper Critical Solution Temperature dome (binodal + inner spinodal)
        y_crit = 33.0 + (idx % 4) * 2.2
        b_pts = []
        s_pts = []
        for i in range(25):
            u = -1.0 + 2.0 * i / 24.0
            xb = xc + width_b * u
            yb = y_crit + (y1 - y_crit) * (u ** 2) ** 1.15
            b_pts.append((xb, yb))
            xs = xc + width_s * u
            ys = y_crit + (y1 - y_crit) * (u ** 2) ** 1.05
            s_pts.append((xs, ys))
        # Shaded two-phase region under binodal
        els.append(kit.path(path_poly(b_pts, closed=True), fill=p["tint"], stroke="none"))
        # Shaded unstable spinodal core
        els.append(kit.path(path_poly(s_pts, closed=True), fill=p2["tint"], stroke="none"))
        # Binodal solid contour & spinodal dashed curve
        els.append(kit.path(path_poly(b_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(kit.path(path_poly(s_pts), fill="none", stroke=p2["stroke"], sw=1.25, dash="3.5 2.5", role="detail"))
        # Horizontal tie line(s) showing c_dilute and c_dense
        for frac in (0.45, 0.75):
            yt = y_crit + (y1 - y_crit) * frac
            u_t = frac ** (1.0 / 2.3)
            xl, xr = xc - width_b * u_t, xc + width_b * u_t
            els.append(kit.line(xl, yt, xr, yt, stroke=p3["stroke"], sw=1.15, role="detail"))
            els.append(kit.circle(xl, yt, 2.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(kit.circle(xr, yt, 2.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Critical point
        els.append(kit.circle(xc, y_crit, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif mode == "lcst":
        # Lower Critical Solution Temperature inverted U-curve
        y_crit = 84.0 - (idx % 4) * 2.5
        b_pts = []
        s_pts = []
        for i in range(25):
            u = -1.0 + 2.0 * i / 24.0
            xb = xc + width_b * u
            yb = y_crit - (y_crit - y0 - 4.0) * (u ** 2) ** 1.15
            b_pts.append((xb, yb))
            xs = xc + width_s * u
            ys = y_crit - (y_crit - y0 - 4.0) * (u ** 2) ** 1.05
            s_pts.append((xs, ys))
        els.append(kit.path(path_poly(b_pts, closed=True), fill=p["tint"], stroke="none"))
        els.append(kit.path(path_poly(s_pts, closed=True), fill=p2["tint"], stroke="none"))
        els.append(kit.path(path_poly(b_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(kit.path(path_poly(s_pts), fill="none", stroke=p2["stroke"], sw=1.25, dash="3.5 2.5", role="detail"))
        yt = y_crit - (y_crit - y0 - 4.0) * 0.55
        u_t = 0.55 ** (1.0 / 2.3)
        xl, xr = xc - width_b * u_t, xc + width_b * u_t
        els.append(kit.line(xl, yt, xr, yt, stroke=p3["stroke"], sw=1.2))
        els.append(kit.circle(xl, yt, 2.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1))
        els.append(kit.circle(xr, yt, 2.6, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(kit.circle(xc, y_crit, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    else:  # reentrant_closed_loop (RNA/salt reentrant phase separation)
        rx_b, ry_b = 27.0 + (idx % 4) * 2.0, 23.0 + (idx % 3) * 2.0
        yc = 60.0 + ((idx % 3) - 1) * 2.5
        els.append(kit.ellipse(xc, yc, rx_b, ry_b, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.ellipse(xc, yc, rx_b * 0.62, ry_b * 0.62, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="detail"))
        # Reentrant horizontal trajectory crossing both arms
        els.append(kit.line(x0 + 4.0, yc, x1 - 4.0, yc, stroke=p3["stroke"], sw=1.25, dash="3 2"))
        els.append(arrow_head(x1 - 4.5, yc, 1.0, 0.0, 3.8, p3["base"], p3["stroke"]))
        for sx in (xc - rx_b, xc + rx_b):
            els.append(kit.circle(sx, yc, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(kit.circle(xc, yc, 3.4, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    return els


def render_08_npc_top_octagonal(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Nuclear Pore Complex (NPC) top-down 8-fold rotational symmetry ring + central FG-Nup mesh."""
    els: List[str] = []
    mode = cfg.get("mode", "cytoplasmic_face")
    cx, cy = 64.0, 64.0
    r_outer = cfg.get("r_outer", 41.0 + (idx % 4) * 1.4)
    r_inner = r_outer * (0.46 + (idx % 3) * 0.04)
    rot0 = math.radians((idx % 6) * 7.5)

    # Outer nuclear envelope ring halo
    els.append(kit.circle(cx, cy, r_outer + 3.0, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
    # Central transport channel lumen
    els.append(kit.circle(cx, cy, r_inner, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))

    # 8-fold symmetric outer Y-complex / spoke subunits
    spoke_cmds: List[str] = []
    sub_nodes: List[Tuple[float, float, float]] = []
    inner_nodes: List[Tuple[float, float, float]] = []
    for k in range(8):
        ang = rot0 + 2.0 * math.pi * k / 8.0
        ox, oy = cx + (r_outer * 0.78) * math.cos(ang), cy + (r_outer * 0.78) * math.sin(ang)
        ix, iy = cx + (r_inner + 3.2) * math.cos(ang), cy + (r_inner + 3.2) * math.sin(ang)
        sub_nodes.append((ox, oy, 6.2 - (idx % 3) * 0.35))
        inner_nodes.append((ix, iy, 3.2))
        spoke_cmds.append(f"M {fmt(ix)} {fmt(iy)} L {fmt(ox)} {fmt(oy)}")
        if mode == "cytoplasmic_face":
            # Outward wispy cytoplasmic filaments
            fx, fy = cx + (r_outer + 6.5) * math.cos(ang + 0.16), cy + (r_outer + 6.5) * math.sin(ang + 0.16)
            spoke_cmds.append(f"M {fmt(ox)} {fmt(oy)} Q {fmt(cx + r_outer * math.cos(ang - 0.1))} {fmt(cy + r_outer * math.sin(ang - 0.1))} {fmt(clamp(fx))} {fmt(clamp(fy))}")

    els.append(kit.path(" ".join(spoke_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    for sx_, sy_, sr_ in sub_nodes:
        els.append(kit.circle(sx_, sy_, sr_, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(batch_circles(inner_nodes, fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="detail"))

    # Central FG-Nup hydrogel meshwork inside lumen
    fg_cmds: List[str] = []
    for k in range(8):
        a1 = rot0 + 2.0 * math.pi * k / 8.0
        a2 = rot0 + 2.0 * math.pi * ((k + 3) % 8) / 8.0
        p1x, p1y = cx + (r_inner - 1.5) * math.cos(a1), cy + (r_inner - 1.5) * math.sin(a1)
        p2x, p2y = cx + (r_inner - 1.5) * math.cos(a2), cy + (r_inner - 1.5) * math.sin(a2)
        fg_cmds.append(f"M {fmt(p1x)} {fmt(p1y)} Q {fmt(cx + 3 * math.cos(a1))} {fmt(cy + 3 * math.sin(a1))} {fmt(p2x)} {fmt(p2y)}")
    els.append(kit.path(" ".join(fg_cmds), fill="none", stroke=p2["shade"], sw=0.95, dash="2 1.8", role="detail"))

    if mode == "cargo_transit":
        # Central importin-cargo complex squeezing through dilated FG channel
        els.append(kit.circle(cx, cy, r_inner * 0.48, fill=p3["base"], stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx - 2.0, cy - 2.0, r_inner * 0.2, fill=p3["tint"], stroke="none"))
    elif mode == "nuclear_basket_view":
        # Octagonal distal basket ring projected inside central lumen
        bpts = kit.regular_polygon_pts(cx, cy, r_inner * 0.56, 8, rot_deg=math.degrees(rot0))
        els.append(kit.polygon(bpts, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
    return els


def render_09_npc_side_basket(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Nuclear Pore Complex cross-section: fused ONM/INM envelope, cytoplasmic filaments, central FG-mesh, and nuclear basket."""
    els: List[str] = []
    mode = cfg.get("mode", "standard")
    pore_hw = cfg.get("pore_hw", 14.5 + (idx % 4) * 1.6)
    y_env = cfg.get("y_env", 56.0 + ((idx % 3) - 1) * 2.2)
    env_h = 16.0

    # Left & right double nuclear envelope lobes (fused ONM-INM pore membrane loops)
    xL_in = 64.0 - pore_hw
    xR_in = 64.0 + pore_hw
    d_left = (
        f"M 17 {fmt(y_env - env_h * 0.5)} L {fmt(xL_in - 6)} {fmt(y_env - env_h * 0.5)} "
        f"C {fmt(xL_in + 1)} {fmt(y_env - env_h * 0.5)}, {fmt(xL_in + 1)} {fmt(y_env + env_h * 0.5)}, {fmt(xL_in - 6)} {fmt(y_env + env_h * 0.5)} "
        f"L 17 {fmt(y_env + env_h * 0.5)} Z"
    )
    d_right = (
        f"M 111 {fmt(y_env - env_h * 0.5)} L {fmt(xR_in + 6)} {fmt(y_env - env_h * 0.5)} "
        f"C {fmt(xR_in - 1)} {fmt(y_env - env_h * 0.5)}, {fmt(xR_in - 1)} {fmt(y_env + env_h * 0.5)}, {fmt(xR_in + 6)} {fmt(y_env + env_h * 0.5)} "
        f"L 111 {fmt(y_env + env_h * 0.5)} Z"
    )
    els.append(kit.path(d_left, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    els.append(kit.path(d_right, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))

    # Scaffold ring blocks flanking the central channel (cytoplasmic, inner, nuclear rings)
    for side in (-1.0, 1.0):
        bx = 64.0 + side * (pore_hw - 1.5) - (4.5 if side < 0 else 4.5)
        for dy, col in ((-9.5, p["base"]), (0.0, p["shade"]), (9.5, p["base"])):
            els.append(kit.rect(bx, y_env + dy - 3.6, 9.0, 7.2, rx=2.6, fill=col, stroke=p["stroke"], sw=1.15, role="contour"))

    # Cytoplasmic filaments projecting upward
    cf_cmds: List[str] = []
    for sx_off, bend in ((-pore_hw + 2.0, -5.0), (-pore_hw + 7.0, -2.0), (pore_hw - 7.0, 2.0), (pore_hw - 2.0, 5.0)):
        x0 = 64.0 + sx_off
        y0 = y_env - 13.0
        y_top = clamp(y0 - (18.0 + (idx % 3) * 2.5), 17.0, y0 - 10.0)
        cf_cmds.append(f"M {fmt(x0)} {fmt(y0)} Q {fmt(x0 + bend)} {fmt(0.5 * (y0 + y_top))} {fmt(x0 + bend * 1.4)} {fmt(y_top)}")
    els.append(kit.path(" ".join(cf_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Central FG-Nup hydrogel meshwork
    fg_cmds: List[str] = []
    for k in range(5):
        yf = y_env - 8.5 + k * 4.2
        fg_cmds.append(
            f"M {fmt(xL_in + 3.0)} {fmt(yf)} Q 64 {fmt(yf + (2.4 if k % 2 == 0 else -2.4))} {fmt(xR_in - 3.0)} {fmt(yf)}"
        )
    els.append(kit.path(" ".join(fg_cmds), fill="none", stroke=p3["shade"], sw=1.0, dash="2.2 1.8", role="detail"))

    # Tapered nuclear basket struts + distal nuclear ring below
    y_b0 = y_env + 13.0
    y_b1 = clamp(y_b0 + 25.0 + (idx % 3) * 2.5, y_b0 + 18.0, 108.0)
    dist_hw = pore_hw * 0.56
    basket_cmds = [
        f"M {fmt(xL_in + 1.0)} {fmt(y_b0)} L {fmt(64.0 - dist_hw)} {fmt(y_b1)}",
        f"M {fmt(xL_in + 6.5)} {fmt(y_b0)} L {fmt(64.0 - dist_hw * 0.35)} {fmt(y_b1 + 1.5)}",
        f"M {fmt(xR_in - 6.5)} {fmt(y_b0)} L {fmt(64.0 + dist_hw * 0.35)} {fmt(y_b1 + 1.5)}",
        f"M {fmt(xR_in - 1.0)} {fmt(y_b0)} L {fmt(64.0 + dist_hw)} {fmt(y_b1)}",
    ]
    els.append(kit.path(" ".join(basket_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(kit.ellipse(64.0, y_b1, dist_hw + 1.5, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))

    if mode in ("import", "export"):
        dy_dir = 1.0 if mode == "import" else -1.0
        cy_c = y_env - 18.0 if mode == "import" else y_env + 18.0
        els.append(kit.circle(64.0, cy_c, 5.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
        els.append(kit.line(64.0, y_env - 11.0 * dy_dir, 64.0, y_env + 11.0 * dy_dir, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(64.0, y_env + 12.0 * dy_dir, 0.0, dy_dir, 4.0, p3["base"], p3["stroke"]))
    return els


def render_10_ran_gtp_transport(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Ran-GTP / Ran-GDP nucleocytoplasmic import and export cycle across the nuclear envelope."""
    els: List[str] = []
    mode = cfg.get("mode", "import_cycle")
    y_ne = 64.0 + ((idx % 7) - 3) * 1.4
    pw_off = ((idx % 5) - 2) * 1.2
    cx_shift = ((idx % 9) - 4) * 1.1

    # Horizontal nuclear envelope with central NPC channel
    left_w = 33.0 - pw_off
    right_x = 78.0 + pw_off
    els.append(kit.rect(17.0, y_ne - 4.5, left_w, 9.0, rx=4.2, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
    els.append(kit.rect(right_x, y_ne - 4.5, 111.0 - right_x, 9.0, rx=4.2, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
    # Pore channel scaffold dots
    els.append(kit.rect(17.0 + left_w - 1.0, y_ne - 6.0, 5.0, 12.0, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    els.append(kit.rect(right_x - 4.0, y_ne - 6.0, 5.0, 12.0, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.1))

    if mode == "import_cycle":
        # Cytoplasm (top): Importin + Cargo complex entering downward
        c_x = 34.0 + cx_shift
        c_y = y_ne - 22.0 - (idx % 4) * 1.8
        els.append(kit.path(f"M {fmt(c_x)} {fmt(c_y)} Q 50 {fmt(y_ne - 34 - (idx % 3) * 2.0)} 64 {fmt(y_ne - 18)} L 64 {fmt(y_ne + 18 + (idx % 4) * 1.5)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(arrow_head(64.0, y_ne + 20.0 + (idx % 4) * 1.5, 0.0, 1.0, 4.2, p["base"], p["stroke"]))
        # Cargo + Importin C-cup in cytoplasm
        els.append(kit.circle(c_x, c_y, 7.2 + (idx % 3) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(c_x + 8.5, c_y - 3.0, 4.8 + (idx % 4) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Nucleus (bottom): RanGTP (from chromatin RCC1) displaces cargo and recycles importin upward
        els.append(kit.circle(42.0 - cx_shift * 0.8, y_ne + 27.0 + (idx % 3) * 1.6, 6.0 + (idx % 3) * 0.5, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(kit.circle(86.0 + cx_shift * 0.6, y_ne + 26.0 - (idx % 3) * 1.4, 7.0 + (idx % 3) * 0.5, fill=p3["base"], stroke=p3["stroke"], sw=1.3, role="contour"))
        # Chromatin RCC1 GEF tether in lower right
        els.append(kit.path(f"M 70 {fmt(y_ne + 39)} Q 88 {fmt(y_ne + 34 + (idx % 4) * 1.2)} 106 {fmt(y_ne + 40)}", fill="none", stroke=p3["shade"], sw=1.25, role="detail"))
        # Recycling arrow back to cytoplasm (RanGTP-Importin -> RanGAP1 -> RanGDP)
        els.append(kit.path(f"M {fmt(86.0 + cx_shift * 0.6)} {fmt(y_ne + 18)} Q {fmt(94.0 + (idx % 4) * 1.4)} {fmt(y_ne)} {fmt(88.0 + cx_shift * 0.4)} {fmt(y_ne - 22)}", fill="none", stroke=p3["stroke"], sw=1.3, dash="3 2", role="detail"))
        els.append(arrow_head(87.5 + cx_shift * 0.4, y_ne - 24.0, -0.2, -1.0, 4.0, p3["base"], p3["stroke"]))
        els.append(kit.circle(86.0 + cx_shift * 0.4, y_ne - 31.0, 5.8 + (idx % 4) * 0.4, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
    elif mode == "export_cycle":
        # Nucleus (bottom): CRM1 Exportin + RanGTP + NES Cargo ternary complex assembling & exporting upward
        ex_x = 42.0 + cx_shift
        ex_y = y_ne + 25.0 + (idx % 4) * 1.5
        els.append(kit.circle(ex_x, ex_y, 7.2 + (idx % 3) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(ex_x + 9.5, ex_y - 3.0, 5.0 + (idx % 4) * 0.35, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
        els.append(kit.circle(ex_x + 7.0, ex_y + 6.5, 4.6 + (idx % 3) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        # Export path through NPC upward
        els.append(kit.path(f"M {fmt(ex_x + 14)} {fmt(ex_y - 4)} Q 64 {fmt(y_ne + 8)} 64 {fmt(y_ne - 20 - (idx % 4) * 1.5)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(arrow_head(64.0, y_ne - 22.0 - (idx % 4) * 1.5, 0.0, -1.0, 4.2, p["base"], p["stroke"]))
        # Cytoplasm (top): RanGAP1-triggered disassembly
        els.append(kit.circle(46.0 - cx_shift * 0.8, y_ne - 31.0, 5.4 + (idx % 3) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(kit.circle(84.0 + cx_shift * 0.5, y_ne - 29.0, 6.2 + (idx % 3) * 0.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
        els.append(kit.rect(67.0 + cx_shift * 0.4, y_ne - 38.0, 12.0, 7.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        # Return of empty exportin
        els.append(kit.path(f"M {fmt(86.0 + cx_shift * 0.5)} {fmt(y_ne - 20)} Q {fmt(94.0 + (idx % 4) * 1.4)} {fmt(y_ne)} {fmt(86.0 + cx_shift * 0.4)} {fmt(y_ne + 24)}", fill="none", stroke=p["shade"], sw=1.2, dash="3 2", role="detail"))
        els.append(arrow_head(85.5 + cx_shift * 0.4, y_ne + 26.0, -0.2, 1.0, 3.8, p["base"], p["stroke"]))
    else:  # ran_gradient (steep RanGTP/RanGDP gradient across NE)
        # High RanGTP density in nucleus (bottom), high RanGDP in cytoplasm (top)
        n_gtp = 5 + (idx % 3)
        n_gdp = 4 + ((idx + 1) % 3)
        gtp_pts = [
            (26.0 + k * (76.0 / max(1, n_gtp - 1)), y_ne + 18.0 + ((k + idx) % 3) * 8.0, 3.8 + (k % 2) * 0.6)
            for k in range(n_gtp)
        ]
        gdp_pts = [
            (30.0 + k * (68.0 / max(1, n_gdp - 1)), y_ne - 20.0 - ((k + idx) % 3) * 7.5, 3.4 + (k % 2) * 0.4)
            for k in range(n_gdp)
        ]
        els.append(batch_circles(gtp_pts, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(batch_circles(gdp_pts, fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="detail"))
        # Bidirectional NTF2 / Ran transport arrows through NPC
        els.append(kit.line(59.5, y_ne + 14.0, 59.5, y_ne - 14.0, stroke=p["stroke"], sw=1.3))
        els.append(arrow_head(59.5, y_ne - 15.5, 0.0, -1.0, 3.8, p["base"], p["stroke"]))
        els.append(kit.line(68.5, y_ne - 14.0, 68.5, y_ne + 14.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(68.5, y_ne + 15.5, 0.0, 1.0, 3.8, p2["base"], p2["stroke"]))
    return els


# ---------------------------------------------------------------------------
# Archetype Renderers 11..26 (ER, Golgi, Endocytosis, Endolysosome, Peroxisome, LD)
# ---------------------------------------------------------------------------

def render_11_rough_er_sheets(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Rough Endoplasmic Reticulum (RER) stacked cisternal sheets studded with 80S ribosomes."""
    els: List[str] = []
    mode = cfg.get("mode", "parallel_sheets")
    n_sheets = cfg.get("n_sheets", 4 + (idx % 2))
    bow = cfg.get("bow", 7.0 + (idx % 4) * 2.2)

    if mode == "terasaki_ramp":
        # Helicoidal Terasaki parking-garage ER sheet stack connected by central helical ramp
        y_base = 25.0 + (idx % 5) * 1.4
        y_vals = [y_base + k * 21.0 for k in range(4)]
        t_bow = 5.0 + (idx % 4) * 1.8
        ramp_x = 56.0 + ((idx % 7) - 3) * 2.2
        for k, y in enumerate(y_vals):
            xL = 20.0 + ((k + idx) % 3) * 2.2
            xR = 108.0 - ((k + idx + 1) % 3) * 2.2
            d = (
                f"M {fmt(xL)} {fmt(y)} Q 64 {fmt(y - t_bow)} {fmt(xR)} {fmt(y)} "
                f"C {fmt(xR + 3.0)} {fmt(y + 2.0)}, {fmt(xR + 3.0)} {fmt(y + 9.0)}, {fmt(xR)} {fmt(y + 10.0)} "
                f"Q 64 {fmt(y + 10.0 - t_bow)} {fmt(xL)} {fmt(y + 10.0)} "
                f"C {fmt(xL - 3.0)} {fmt(y + 9.0)}, {fmt(xL - 3.0)} {fmt(y + 2.0)}, {fmt(xL)} {fmt(y)} Z"
            )
            els.append(kit.path(d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Central helical Terasaki ramp bridge
        els.append(kit.path(
            f"M {fmt(ramp_x)} {fmt(y_vals[0] + 6)} C {fmt(ramp_x + 6)} {fmt(y_vals[1])}, {fmt(ramp_x + 12)} {fmt(y_vals[1] + 6)}, {fmt(ramp_x + 16)} {fmt(y_vals[2] + 4)} "
            f"L {fmt(ramp_x + 6)} {fmt(y_vals[3] + 2)} C {fmt(ramp_x + 2)} {fmt(y_vals[2] + 4)}, {fmt(ramp_x - 4)} {fmt(y_vals[1] + 4)}, {fmt(ramp_x)} {fmt(y_vals[0] + 6)} Z",
            fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour",
        ))
        ribo: List[Tuple[float, float, float]] = []
        n_r_t = 5 + (idx % 3)
        for k, y in enumerate(y_vals):
            for j in range(n_r_t):
                rx = 26.0 + j * (72.0 / max(1, n_r_t - 1)) + (k % 2) * 2.0
                if abs(rx - (ramp_x + 8.0)) > 9.5:
                    ribo.append((rx, y - 3.5 + ((j + idx) % 2) * 0.9, 2.2))
        els.append(batch_circles(ribo, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        # Luminal chaperone dots inside Terasaki sheets
        for k, y in enumerate(y_vals):
            els.append(kit.circle(32.0 + k * 14.0 + (idx % 5) * 2.0, y + 4.5, 1.9, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    else:
        # Stacked curved RER cisternae with luminal bridges and cytosolic ribosome rows
        span_y = 76.0
        dy = span_y / max(1, n_sheets)
        y_start = 24.0 + (idx % 3) * 1.4
        ribo_pts: List[Tuple[float, float, float]] = []
        chaperones: List[Tuple[float, float, float]] = []
        for k in range(n_sheets):
            yc = y_start + k * dy
            w_trim = abs(k - (n_sheets - 1) * 0.5) * 4.0
            xL, xR = 20.0 + w_trim, 108.0 - w_trim
            h = 8.6 - (n_sheets - 4) * 0.8
            d = (
                f"M {fmt(xL)} {fmt(yc)} Q 64 {fmt(yc - bow)} {fmt(xR)} {fmt(yc)} "
                f"C {fmt(xR + 3.5)} {fmt(yc + 1.5)}, {fmt(xR + 3.5)} {fmt(yc + h - 1.5)}, {fmt(xR)} {fmt(yc + h)} "
                f"Q 64 {fmt(yc + h - bow)} {fmt(xL)} {fmt(yc + h)} "
                f"C {fmt(xL - 3.5)} {fmt(yc + h - 1.5)}, {fmt(xL - 3.5)} {fmt(yc + 1.5)}, {fmt(xL)} {fmt(yc)} Z"
            )
            els.append(kit.path(d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            # 80S ribosomes lining outer cytosolic faces
            n_r = 6 + (k % 2)
            for j in range(n_r):
                u = (j + 0.5) / n_r
                rx = xL + u * (xR - xL)
                ry_top = yc - bow * 2.0 * u * (1.0 - u) - 2.3
                ribo_pts.append((rx, ry_top, 2.15))
                if k == n_sheets - 1:
                    ribo_pts.append((rx, yc + h - bow * 2.0 * u * (1.0 - u) + 2.3, 2.15))
            if mode == "er_stress":
                # Misfolded protein aggregates / BiP chaperones inside dilated lumen
                chaperones.append((44.0 + k * 10.0, yc + h * 0.5 - bow * 0.35, 2.3))
        # Luminal connecting neck bridges between adjacent cisternae
        for k in range(n_sheets - 1):
            bx = 44.0 if (k + idx) % 2 == 0 else 84.0
            by1 = y_start + k * dy + 6.5 - bow * 0.35
            by2 = y_start + (k + 1) * dy + 1.5 - bow * 0.35
            els.append(kit.path(f"M {fmt(bx - 2.2)} {fmt(by1)} L {fmt(bx - 2.2)} {fmt(by2)} M {fmt(bx + 2.2)} {fmt(by1)} L {fmt(bx + 2.2)} {fmt(by2)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(batch_circles(ribo_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        if chaperones:
            for cx_, cy_, cr_ in chaperones:
                els.append(kit.circle(cx_, cy_, cr_, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))
        else:
            els.append(kit.circle(64.0, y_start + 4.0 - bow * 0.35, 2.2, fill=p3["tint"], stroke=p3["stroke"], sw=0.85))
            els.append(kit.circle(64.0, y_start + (n_sheets - 1) * dy + 4.0 - bow * 0.35, 2.2, fill=p3["tint"], stroke=p3["stroke"], sw=0.85))
    return els


def render_12_smooth_er_tubules(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Smooth Endoplasmic Reticulum (SER) polygonal 3-way tubular junction network (atlastin & reticulons)."""
    els: List[str] = []
    mode = cfg.get("mode", "polygonal_mesh")
    rot = math.radians((idx % 6) * 10.0)
    scale = cfg.get("scale", 0.92 + (idx % 4) * 0.04)
    cx, cy = 64.0, 64.0

    # Generate 120-degree 3-way junction nodes (hexagonal lattice deformed smoothly)
    hex_r = 22.0 * scale
    inner_pts = [
        (cx + hex_r * math.cos(rot + math.pi * k / 3.0), cy + hex_r * math.sin(rot + math.pi * k / 3.0))
        for k in range(6)
    ]
    outer_pts = [
        c_pt(cx + (hex_r * 1.92) * math.cos(rot + math.pi * k / 3.0), cy + (hex_r * 1.92) * math.sin(rot + math.pi * k / 3.0), 19.0, 109.0)
        for k in range(6)
    ]

    # Build thick tubular edges as double-pass outer contour + inner lumen fill
    edge_pairs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    for k in range(6):
        edge_pairs.append((inner_pts[k], inner_pts[(k + 1) % 6]))
        edge_pairs.append((inner_pts[k], outer_pts[k]))
    if mode == "dense_labyrinth":
        edge_pairs.append((inner_pts[0], inner_pts[3]))
    elif mode == "peripheral_branch":
        for k in range(0, 6, 2):
            edge_pairs.append((outer_pts[k], outer_pts[(k + 1) % 6]))

    # Render each tubule as a smooth filled capsule polygon around the centerline (keeps stroke <= 1.5)
    tubule_w = 4.6 + (idx % 3) * 0.45
    wall_cmds: List[str] = []
    lumen_cmds: List[str] = []
    for (x1, y1), (x2, y2) in edge_pairs:
        dx, dy = x2 - x1, y2 - y1
        L = max(1e-5, math.hypot(dx, dy))
        nx, ny = -dy / L, dx / L
        w = tubule_w
        p1 = c_pt(x1 + nx * w, y1 + ny * w)
        p2_ = c_pt(x2 + nx * w, y2 + ny * w)
        p3_ = c_pt(x2 - nx * w, y2 - ny * w)
        p4 = c_pt(x1 - nx * w, y1 - ny * w)
        wall_cmds.append(
            f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2_[0])} {fmt(p2_[1])} L {fmt(p3_[0])} {fmt(p3_[1])} L {fmt(p4[0])} {fmt(p4[1])} Z"
        )
        lumen_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")

    # Filled tubular body (lumen + membrane walls)
    els.append(kit.path(" ".join(wall_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Round 3-way junction hubs seamlessly covering corners
    hubs = [(x, y, tubule_w * 1.15) for x, y in inner_pts] + [(x, y, tubule_w * 0.95) for x, y in outer_pts]
    els.append(batch_circles(hubs, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Inner luminal centerline highlighting continuous ER lumen
    els.append(kit.path(" ".join(lumen_cmds), fill="none", stroke=WHITE_LUMEN, sw=1.6, role="detail"))

    # Atlastin GTPase fusion dimers at 3-way junctions + Reticulon curvature wedges along tubule walls
    for x, y in inner_pts:
        els.append(kit.circle(x, y, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    ret_nodes = [
        (0.5 * (inner_pts[k][0] + outer_pts[k][0]), 0.5 * (inner_pts[k][1] + outer_pts[k][1]), 2.0)
        for k in range(6)
    ]
    els.append(batch_circles(ret_nodes, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))
    return els


def render_13_sec61_translocon(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Sec61 translocon channel in ER lipid bilayer with docked 80S ribosome, SRP receptor & nascent polypeptide."""
    els: List[str] = []
    mode = cfg.get("mode", "cotranslational")
    y_mem = 69.0 + ((idx % 3) - 1) * 2.2
    cx = 64.0 + ((idx % 5) - 2) * 2.0
    gap_hw = 10.5

    # ER membrane using svg_kit.lipid_bilayer with translocon gap
    els.extend(safe_bilayer(18.0, 110.0, y_mem, 6.0, p, curve=0.0, gap_ranges=[(cx - gap_hw, cx + gap_hw)], head_r=1.85, max_heads=12))

    # Hourglass Sec61alpha/beta/gamma protein-conducting channel spanning the ER bilayer
    for side in (-1.0, 1.0):
        x_in = cx + side * 3.4
        x_out = cx + side * 11.2
        d = (
            f"M {fmt(x_out)} {fmt(y_mem - 10.0)} L {fmt(x_in + side * 1.8)} {fmt(y_mem - 10.0)} "
            f"Q {fmt(x_in - side * 1.4)} {fmt(y_mem)} {fmt(x_in + side * 1.8)} {fmt(y_mem + 10.0)} "
            f"L {fmt(x_out)} {fmt(y_mem + 10.0)} Z"
        )
        els.append(kit.path(d, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Docked 80S ribosome (large 60S + small 40S subunit) sitting on cytosolic side above Sec61
    y_ribo = y_mem - 26.0
    els.append(kit.ellipse(cx, y_ribo + 4.5, 19.0, 11.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.ellipse(cx + 1.5, y_ribo - 9.5, 14.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # mRNA strand threaded through 40S/60S interface
    els.append(kit.path(
        f"M {fmt(cx - 32.0)} {fmt(y_ribo - 3.0)} Q {fmt(cx)} {fmt(y_ribo - 5.5)} {fmt(cx + 32.0)} {fmt(y_ribo - 2.0)}",
        fill="none", stroke=p3["stroke"], sw=1.35, role="contour",
    ))

    # Nascent polypeptide chain emerging through Sec61 pore into ER lumen
    poly_pts = [
        (cx, y_ribo + 3.0),
        (cx, y_mem - 6.0),
        (cx, y_mem + 10.0),
        (cx - 5.5 + (idx % 4) * 3.2, y_mem + 22.0),
        (cx + 7.0 - (idx % 3) * 3.0, y_mem + 30.0),
        (cx - 3.0 + (idx % 5) * 2.4, clamp(y_mem + 36.0, 88.0, 108.0)),
    ]
    els.append(kit.path(smooth_open_curve(poly_pts), fill="none", stroke=p3["stroke"], sw=1.5, role="contour"))

    if mode == "srp_docking":
        # SRP + SR heterodimer receptor docked beside Sec61
        els.append(kit.rect(cx + 18.0, y_mem - 16.0, 11.0, 14.0, rx=3.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
        els.append(kit.circle(cx + 23.5, y_mem - 21.0, 5.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2, role="contour"))
    elif mode == "ost_glycosylation":
        # OST complex & N-linked glycan tree attached to nascent luminal peptide
        els.append(kit.rect(cx - 26.0, y_mem - 9.0, 11.0, 20.0, rx=3.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
        gx, gy = poly_pts[4]
        els.append(kit.path(f"M {fmt(gx)} {fmt(gy)} L {fmt(gx + 8)} {fmt(gy - 4)} M {fmt(gx + 4)} {fmt(gy - 2)} L {fmt(gx + 9)} {fmt(gy + 4)}", fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(batch_circles([(gx + 8, gy - 4, 2.2), (gx + 9, gy + 4, 2.2)], fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:
        # Signal peptidase / BiP luminal chaperone assisting translocation
        els.append(kit.circle(cx - 14.0, y_mem + 22.0, 5.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(kit.line(cx + 14.0, y_mem + 12.0, cx + 14.0, y_mem + 26.0, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(cx + 14.0, y_mem + 27.5, 0.0, 1.0, 3.8, p3["base"], p3["stroke"]))
    return els


def render_14_er_mito_mam(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """ER-Mitochondria Contact Site (MAM): apposed ER cisterna, cristae mitochondrion, IP3R-GRP75-VDAC1 Ca2+ tether."""
    els: List[str] = []
    mode = cfg.get("mode", "ca2_microdomain")
    gap_y = cfg.get("gap_y", 56.0 + ((idx % 3) - 1) * 2.2)
    cleft = cfg.get("cleft", 14.0 + (idx % 4) * 1.4)

    # Top: ER sheet/tubule membrane with smooth lumen
    y_er_bot = gap_y - cleft * 0.5
    y_er_top = clamp(y_er_bot - 22.0, 17.0, 38.0)
    d_er = (
        f"M 20 {fmt(y_er_top + 6)} Q 64 {fmt(y_er_top - 4)} 108 {fmt(y_er_top + 6)} "
        f"C 112 {fmt(y_er_top + 10)}, 112 {fmt(y_er_bot - 4)}, 108 {fmt(y_er_bot)} "
        f"Q 64 {fmt(y_er_bot + 4)} 20 {fmt(y_er_bot)} "
        f"C 16 {fmt(y_er_bot - 4)}, 16 {fmt(y_er_top + 10)}, 20 {fmt(y_er_top + 6)} Z"
    )
    els.append(kit.path(d_er, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Bottom: Mitochondrion with OMM + folded inner membrane cristae
    y_om_top = gap_y + cleft * 0.5
    y_om_bot = clamp(y_om_top + 38.0, 96.0, 111.0)
    y_m_mid = 0.5 * (y_om_top + y_om_bot)
    els.append(kit.rect(19.0, y_om_top, 90.0, y_om_bot - y_om_top, rx=17.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
    # Folded cristae inner membrane path
    cr_pts = [
        (27.0, y_om_top + 5.5),
        (40.0, y_om_top + 5.5), (40.0, y_m_mid + 6.0), (47.0, y_m_mid + 6.0), (47.0, y_om_top + 5.5),
        (60.0, y_om_top + 5.5), (60.0, y_m_mid + 8.0), (67.0, y_m_mid + 8.0), (67.0, y_om_top + 5.5),
        (81.0, y_om_top + 5.5), (81.0, y_m_mid + 6.0), (88.0, y_m_mid + 6.0), (88.0, y_om_top + 5.5),
        (101.0, y_om_top + 5.5), (101.0, y_om_bot - 5.5), (27.0, y_om_bot - 5.5),
    ]
    els.append(kit.path(path_poly(cr_pts, closed=True), fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="detail"))

    # Bridging tether complexes across the 10-30 nm MAM cleft
    tether_xs = [41.0 + (idx % 3) * 1.5, 64.0, 87.0 - (idx % 3) * 1.5]
    if mode == "ca2_microdomain":
        # Central IP3R (ER) - GRP75 (chaperone bridge) - VDAC1 (OMM) - MCU (IMM) channel axis
        tx = 64.0
        els.append(kit.rect(tx - 6.0, y_er_bot - 4.0, 12.0, 7.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(kit.circle(tx, gap_y, 4.4, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        els.append(kit.rect(tx - 5.5, y_om_top - 2.5, 11.0, 6.5, rx=2.2, fill=p2["shade"], stroke=p2["stroke"], sw=1.15))
        # Flanking MFN2 / VAPB-PTPIP51 tethers
        for sx in (tether_xs[0], tether_xs[2]):
            els.append(kit.line(sx, y_er_bot, sx, y_om_top, stroke=p3["stroke"], sw=1.3))
            els.append(kit.circle(sx, gap_y, 2.5, fill=p3["tint"], stroke=p3["stroke"], sw=0.95))
        # Ca2+ flux arrow + ions
        els.append(kit.line(tx, y_er_bot - 10.0, tx, y_om_top + 11.0, stroke=p3["stroke"], sw=1.25, dash="2.2 1.8"))
        els.append(arrow_head(tx, y_om_top + 12.5, 0.0, 1.0, 3.8, p3["base"], p3["stroke"]))
        ions = [(tx - 9.0, gap_y - 2.0, 1.9), (tx + 9.0, gap_y + 2.0, 1.9), (tx, y_om_top + 17.5, 2.0)]
        els.append(batch_circles(ions, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    elif mode == "lipid_transfer":
        # ORP5/8 / PTPIP51 phospholipid transfer shuttle across MAM cleft
        for sx in tether_xs:
            els.append(kit.path(
                f"M {fmt(sx)} {fmt(y_er_bot)} Q {fmt(sx + 4.5)} {fmt(gap_y)} {fmt(sx)} {fmt(y_om_top)}",
                fill="none", stroke=p3["stroke"], sw=1.35, role="contour",
            ))
            els.append(kit.ellipse(sx + 2.0, gap_y, 4.5, 2.8, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        els.append(kit.line(52.0, y_er_bot - 6.0, 76.0, y_er_bot - 6.0, stroke=p["stroke"], sw=1.15))
        els.append(arrow_head(77.0, y_er_bot - 6.0, 1.0, 0.0, 3.4, p["base"], p["stroke"]))
    else:  # drp1_constriction (ER tubule wrapping & constricting mitochondrion for fission)
        els.append(kit.rect(52.0, y_er_bot - 2.0, 24.0, cleft + 6.0, rx=5.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.3, role="contour"))
        rings = [f"M 55 {fmt(gap_y - 4 + k * 4)} L 73 {fmt(gap_y - 4 + k * 4)}" for k in range(3)]
        els.append(kit.path(" ".join(rings), fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
        els.append(kit.line(42.0, gap_y, 50.0, gap_y, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(51.0, gap_y, 1.0, 0.0, 3.5, p3["base"], p3["stroke"]))
        els.append(kit.line(86.0, gap_y, 78.0, gap_y, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(77.0, gap_y, -1.0, 0.0, 3.5, p3["base"], p3["stroke"]))
    return els


def render_15_er_pm_junction(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """ER-Plasma Membrane (ER-PM) Contact Junction: STIM1-Orai1 SOCE Ca2+ entry & E-Syt lipid bridges."""
    els: List[str] = []
    mode = cfg.get("mode", "stim1_orai1")
    y_pm = 31.0 + (idx % 7) * 1.15
    y_er = 86.0 - (idx % 5) * 1.5
    cx = 64.0 + ((idx % 7) - 3) * 1.4
    er_curve = -2.5 - (idx % 4) * 1.4

    # Top: Plasma Membrane lipid bilayer (with Orai1 channel gap)
    gap = [(cx - 9.0, cx + 9.0)] if mode == "stim1_orai1" else ()
    els.extend(safe_bilayer(18.0, 110.0, y_pm, 4.8, p, curve=0.0, gap_ranges=gap, head_r=1.7, max_heads=12))
    # Bottom: Cortical ER membrane bilayer
    els.extend(safe_bilayer(20.0, 108.0, y_er, 4.8, p2, curve=er_curve, gap_ranges=(), head_r=1.7, max_heads=12))

    if mode == "stim1_orai1":
        # Hexameric Orai1 Ca2+ channel pore in PM
        els.append(kit.rect(cx - 8.5, y_pm - 6.8, 5.5, 13.6, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.25))
        els.append(kit.rect(cx + 3.0, y_pm - 6.8, 5.5, 13.6, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.25))
        # Oligomerized extended STIM1 coiled-coil dimers rising from cortical ER to gate Orai1
        splay = 10.5 + (idx % 5) * 1.6
        for sx in (cx - splay, cx + splay):
            els.append(kit.path(
                f"M {fmt(sx)} {fmt(y_er - 5.0)} C {fmt(sx)} {fmt(0.5 * (y_pm + y_er))}, {fmt(cx + (sx - cx) * 0.45)} {fmt(y_pm + 14.0)}, {fmt(cx + (sx - cx) * 0.45)} {fmt(y_pm + 6.5)}",
                fill="none", stroke=p2["stroke"], sw=1.45, role="contour",
            ))
            # EF-hand luminal Ca2+ sensor domain inside ER lumen
            els.append(kit.circle(sx, y_er + 10.5, 3.6 + (idx % 3) * 0.3, fill=p2["base"], stroke=p2["stroke"], sw=1.05))
        # Ca2+ influx arrow from extracellular space into cytosol/ER
        els.append(kit.line(cx, 17.5, cx, y_pm + 24.0 + (idx % 4) * 1.8, stroke=p3["stroke"], sw=1.3))
        els.append(arrow_head(cx, y_pm + 26.0 + (idx % 4) * 1.8, 0.0, 1.0, 4.0, p3["base"], p3["stroke"]))
        els.append(batch_circles([(cx - 4.5, 20.0, 2.0), (cx + 4.5, 22.0, 2.0), (cx, y_pm + 33.0 + (idx % 3) * 1.5, 2.1)], fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    elif mode == "esyt_tether":
        # Extended-Synaptotagmin (E-Syt) SMP dimer + C2 lipid-binding domains bridging ER to PM
        n_t = 2 + (idx % 3)
        span = 40.0 + (idx % 4) * 4.5
        xs = [clamp(cx - span * 0.5 + k * (span / max(1, n_t - 1)), 28.0, 100.0) for k in range(n_t)]
        smp_ry = 7.5 + (idx % 4) * 0.9
        for tx in xs:
            els.append(kit.line(tx, y_er - 5.0, tx, y_pm + 6.0, stroke=p3["stroke"], sw=1.35))
            # Central SMP lipid-transfer hydrophobic groove oval
            els.append(kit.ellipse(tx, 0.5 * (y_pm + y_er), 5.2, smp_ry, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
            # C2 membrane-docking foot on PM PIP2
            els.append(kit.circle(tx, y_pm + 8.5, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
    else:  # nir2_pi_exchange (PI/PA counter-exchange cycle)
        # Curved counter-exchange shuttle arrows between PM and ER
        w_arc = 16.0 + (idx % 5) * 2.2
        els.append(kit.path(f"M {fmt(cx - w_arc)} {fmt(y_er - 10)} C {fmt(cx - w_arc - 10)} {fmt(0.5*(y_pm+y_er))}, {fmt(cx - w_arc - 10)} {fmt(0.5*(y_pm+y_er))}, {fmt(cx - w_arc)} {fmt(y_pm + 10)}", fill="none", stroke=p3["stroke"], sw=1.35))
        els.append(arrow_head(cx - w_arc + 0.5, y_pm + 9.5, 0.4, -0.9, 3.8, p3["base"], p3["stroke"]))
        els.append(kit.path(f"M {fmt(cx + w_arc)} {fmt(y_pm + 10)} C {fmt(cx + w_arc + 10)} {fmt(0.5*(y_pm+y_er))}, {fmt(cx + w_arc + 10)} {fmt(0.5*(y_pm+y_er))}, {fmt(cx + w_arc)} {fmt(y_er - 10)}", fill="none", stroke=p2["stroke"], sw=1.35))
        els.append(arrow_head(cx + w_arc - 0.5, y_er - 9.5, -0.4, 0.9, 3.8, p2["base"], p2["stroke"]))
        bw_n = 18.0 + (idx % 4) * 2.2
        els.append(kit.rect(cx - bw_n * 0.5, 0.5 * (y_pm + y_er) - 7.0, bw_n, 14.0, rx=4.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.3, role="contour"))
    return els


def render_16_golgi_cisternae(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Golgi Apparatus stacked bowed cis / medial / trans cisternae & TGN fenestrated sorting network."""
    els: List[str] = []
    mode = cfg.get("mode", "full_stack")
    n_cist = cfg.get("n_cist", 5)
    bow = cfg.get("bow", 11.0 + (idx % 4) * 2.0)
    tilt_off = ((idx % 3) - 1) * 2.0

    # Stack cisternae from cis (top) through medial to trans/TGN (bottom)
    pals = [p, p, p2, p2, p3, p3]
    y0 = 26.0 + (idx % 3) * 1.2
    dy = 13.5 if n_cist <= 5 else 11.6
    for k in range(n_cist):
        pal = pals[min(k, len(pals) - 1)]
        yc = y0 + k * dy
        # Classic Golgi width profile: narrower cis, widest medial, tapering trans
        half_w = 31.0 + 9.0 * math.sin(math.pi * (k + 0.5) / n_cist)
        xL = clamp(64.0 - half_w + tilt_off, 19.0, 50.0)
        xR = clamp(64.0 + half_w + tilt_off, 78.0, 109.0)
        bulge = 4.6 + (k % 2) * 0.7
        th = 4.2
        # Bowed cisterna with characteristic dilated bulbous rims at both ends
        d = (
            f"M {fmt(xL + 4)} {fmt(yc - bulge * 0.7)} "
            f"Q 64 {fmt(yc - bow)} {fmt(xR - 4)} {fmt(yc - bulge * 0.7)} "
            f"C {fmt(xR + 4.5)} {fmt(yc - bulge)}, {fmt(xR + 4.5)} {fmt(yc + th + bulge)}, {fmt(xR - 4)} {fmt(yc + th + bulge * 0.5)} "
            f"Q 64 {fmt(yc + th - bow)} {fmt(xL + 4)} {fmt(yc + th + bulge * 0.5)} "
            f"C {fmt(xL - 4.5)} {fmt(yc + th + bulge)}, {fmt(xL - 4.5)} {fmt(yc - bulge)}, {fmt(xL + 4)} {fmt(yc - bulge * 0.7)} Z"
        )
        els.append(kit.path(d, fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
        # Subtle fenestration slit on medial/trans cisternae
        if k in (1, 3) and mode != "fragmented":
            els.append(kit.line(58.0, yc - bow * 0.48 + 2.0, 70.0, yc - bow * 0.48 + 2.0, stroke=pal["shade"], sw=0.95, dash="3 2"))

    # Budding & incoming transport vesicles around cis entry and TGN exit rims
    ves = [
        (23.0, y0 - 4.0, 3.8),
        (104.0, y0 + 2.0, 3.6),
        (22.0, y0 + (n_cist - 1) * dy + 8.0, 4.4),
        (104.0, y0 + (n_cist - 1) * dy + 6.0, 4.2),
        (64.0 + ((idx % 3) - 1) * 8.0, clamp(y0 + n_cist * dy + 4.0, 92.0, 107.0), 4.6),
    ]
    for k, (vx, vy, vr) in enumerate(ves):
        pal = p if k < 2 else p3
        els.append(kit.circle(vx, vy, vr, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="contour"))
        els.append(kit.circle(vx, vy, vr * 0.42, fill=WHITE_LUMEN, stroke="none"))
    if mode == "cis_to_trans_flow":
        # Directional secretory maturation arrow on left margin
        els.append(kit.line(17.5, 32.0, 17.5, 92.0, stroke=p2["stroke"], sw=1.25))
        els.append(arrow_head(17.5, 94.0, 0.0, 1.0, 3.8, p2["base"], p2["stroke"]))
    return els


def render_17_copi_copii_vesicles(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """COPI (retrograde coatomer) and COPII (anterograde Sec13/31 geometric cage + Sec23/24) coated vesicles."""
    els: List[str] = []
    mode = cfg.get("mode", "copii_cage")
    cx, cy = 64.0, 64.0
    r_ves = cfg.get("r_ves", 21.0 + (idx % 4) * 1.4)
    rot_deg = (idx % 6) * 10.0

    # Inner lipid vesicle + cargo receptors
    els.extend(lipid_ring_vesicle(cx, cy, r_ves, 4.4, p, lumen_fill=WHITE_LUMEN, n_heads=16, head_r=1.45))

    if mode == "copii_cage":
        # Inner Sec23/24 adaptor bowtie blocks + outer rigid Sec13/31 cuboctahedral/octagonal cage
        r_inner_coat = r_ves + 5.8
        r_outer_cage = clamp(r_ves + 17.5, 34.0, 44.0)
        n_sides = 8 if idx % 2 == 0 else 6
        outer_pts = kit.regular_polygon_pts(cx, cy, r_outer_cage, n_sides, rot_deg=rot_deg)
        inner_pts = kit.regular_polygon_pts(cx, cy, r_inner_coat + 3.0, n_sides, rot_deg=rot_deg + 180.0 / n_sides)
        els.append(kit.polygon(outer_pts, fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        # Geometric triangulation struts (Sec13/31 rod lattice)
        struts: List[str] = []
        for k in range(n_sides):
            ox, oy = outer_pts[k]
            ix1, iy1 = inner_pts[k]
            ix2, iy2 = inner_pts[(k - 1) % n_sides]
            struts.append(f"M {fmt(ox)} {fmt(oy)} L {fmt(ix1)} {fmt(iy1)} M {fmt(ox)} {fmt(oy)} L {fmt(ix2)} {fmt(iy2)}")
        els.append(kit.path(" ".join(struts), fill="none", stroke=p2["shade"], sw=1.2, role="detail"))
        # Vertex hinges (Sec31 beta-propeller vertices) & Sar1-GTP anchors
        els.append(batch_circles([(x, y, 3.0) for x, y in outer_pts], fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        els.append(batch_circles([(x, y, 2.6) for x, y in inner_pts], fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    else:  # copi_coatomer (curved heptameric arch coat + Arf1-GTP + KDEL receptor cargo)
        n_arches = 7 + (idx % 3)
        r_coat = r_ves + 9.5
        arch_cmds: List[str] = []
        arf_nodes: List[Tuple[float, float, float]] = []
        for k in range(n_arches):
            a0 = math.radians(rot_deg + 360.0 * k / n_arches)
            a1 = math.radians(rot_deg + 360.0 * (k + 0.72) / n_arches)
            am = 0.5 * (a0 + a1)
            x0, y0 = cx + (r_ves + 3.0) * math.cos(a0), cy + (r_ves + 3.0) * math.sin(a0)
            x1, y1 = cx + (r_ves + 3.0) * math.cos(a1), cy + (r_ves + 3.0) * math.sin(a1)
            xm, ym = cx + (r_coat + 7.5) * math.cos(am), cy + (r_coat + 7.5) * math.sin(am)
            arch_cmds.append(f"M {fmt(x0)} {fmt(y0)} Q {fmt(xm)} {fmt(ym)} {fmt(x1)} {fmt(y1)}")
            arf_nodes.append((cx + (r_ves + 3.5) * math.cos(am), cy + (r_ves + 3.5) * math.sin(am), 2.8))
        els.append(kit.path(" ".join(arch_cmds), fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        for ax_, ay_, ar_ in arf_nodes:
            els.append(kit.circle(ax_, ay_, ar_, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))

    # Luminal cargo dots (KDEL or secretory cargo)
    cargo = [
        (cx + (r_ves * 0.36) * math.cos(math.radians(rot_deg + k * 90)),
         cy + (r_ves * 0.36) * math.sin(math.radians(rot_deg + k * 90)), 2.5)
        for k in range(4)
    ]
    els.append(batch_circles(cargo, fill=p3["base"], stroke=p3["stroke"], sw=0.9, role="detail"))
    return els


def render_18_clathrin_pit_vesicle(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Clathrin-coated pit (invaginating bilayer) or geodesic triskelion-caged clathrin vesicle + AP2 + cargo."""
    els: List[str] = []
    mode = cfg.get("mode", "coated_pit")
    cx, cy = 64.0, 64.0

    if mode == "geodesic_vesicle":
        # Spherical clathrin cage with pentagonal + hexagonal triskelion lattice
        r_cage = 37.0 + (idx % 4) * 1.5
        rot = (idx % 6) * 12.0
        els.append(kit.circle(cx, cy, r_cage - 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx, cy, r_cage - 14.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Central pentagon + radiating spokes to outer decagon (classic soccer-ball clathrin basket)
        pent = kit.regular_polygon_pts(cx, cy, r_cage * 0.42, 5, rot_deg=rot - 90.0)
        outer = kit.regular_polygon_pts(cx, cy, r_cage, 10, rot_deg=rot - 90.0)
        els.append(kit.polygon(outer, fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.polygon(pent, fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        spokes: List[str] = []
        for k in range(5):
            px, py = pent[k]
            ox1, oy1 = outer[2 * k]
            ox2, oy2 = outer[(2 * k + 1) % 10]
            ox3, oy3 = outer[(2 * k - 1) % 10]
            mx1, my1 = 0.5 * (px + ox1), 0.5 * (py + oy1)
            spokes.append(f"M {fmt(px)} {fmt(py)} L {fmt(ox1)} {fmt(oy1)}")
            spokes.append(f"M {fmt(mx1)} {fmt(my1)} L {fmt(ox2)} {fmt(oy2)} M {fmt(mx1)} {fmt(my1)} L {fmt(ox3)} {fmt(oy3)}")
        els.append(kit.path(" ".join(spokes), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        # Triskelion hub nodes
        for x, y in pent:
            els.append(kit.circle(x, y, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(batch_circles([(x, y, 2.2) for x, y in outer], fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    elif mode == "triskelion":
        # Isolated 3-legged clathrin triskelion assembly (heavy chain knees/ankles + light chains)
        rot = math.radians((idx % 6) * 15.0)
        arm_r1 = 16.0 + (idx % 3) * 1.5
        arm_r2 = 34.0 + (idx % 4) * 1.8
        for k in range(3):
            a0 = rot + 2.0 * math.pi * k / 3.0
            a1 = a0 + 0.52
            a2 = a0 + 1.08
            kx, ky = cx + arm_r1 * math.cos(a0), cy + arm_r1 * math.sin(a0)
            ax, ay = cx + (arm_r2 * 0.78) * math.cos(a1), cy + (arm_r2 * 0.78) * math.sin(a1)
            fx, fy = cx + arm_r2 * math.cos(a2), cy + arm_r2 * math.sin(a2)
            els.append(kit.path(f"M {fmt(cx)} {fmt(cy)} L {fmt(kx)} {fmt(ky)} Q {fmt(ax)} {fmt(ay)} {fmt(fx)} {fmt(fy)}", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
            els.append(kit.path(f"M {fmt(cx + 5 * math.cos(a0))} {fmt(cy + 5 * math.sin(a0))} L {fmt(kx)} {fmt(ky)}", fill="none", stroke=p2["base"], sw=1.35, role="detail"))
            els.append(kit.circle(fx, fy, 4.2, fill=p3["base"], stroke=p3["stroke"], sw=1.1, role="contour"))
        els.append(kit.circle(cx, cy, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx, cy, 2.6, fill=p["tint"], stroke="none"))
    else:  # coated_pit (invaginating plasma membrane pit with AP2 + clathrin lattice below)
        depth = cfg.get("depth", 31.0 + (idx % 4) * 3.5)
        neck_hw = cfg.get("neck_hw", 19.0 - (idx % 4) * 2.4)
        y_top = 34.0
        y_bot = clamp(y_top + depth, 56.0, 92.0)
        # Double-layered invaginating membrane omega/U profile
        d_outer = (
            f"M 17 {fmt(y_top)} L {fmt(64 - neck_hw)} {fmt(y_top)} "
            f"C {fmt(64 - neck_hw - 10)} {fmt(y_top + 10)}, {fmt(64 - neck_hw - 12)} {fmt(y_bot)}, 64 {fmt(y_bot)} "
            f"C {fmt(64 + neck_hw + 12)} {fmt(y_bot)}, {fmt(64 + neck_hw + 10)} {fmt(y_top + 10)}, {fmt(64 + neck_hw)} {fmt(y_top)} "
            f"L 111 {fmt(y_top)}"
        )
        d_inner = (
            f"M 17 {fmt(y_top + 5.5)} L {fmt(64 - neck_hw - 2)} {fmt(y_top + 5.5)} "
            f"C {fmt(64 - neck_hw - 15)} {fmt(y_top + 14)}, {fmt(64 - neck_hw - 16)} {fmt(y_bot + 5.5)}, 64 {fmt(y_bot + 5.5)} "
            f"C {fmt(64 + neck_hw + 16)} {fmt(y_bot + 5.5)}, {fmt(64 + neck_hw + 15)} {fmt(y_top + 14)}, {fmt(64 + neck_hw + 2)} {fmt(y_top + 5.5)} "
            f"L 111 {fmt(y_top + 5.5)}"
        )
        els.append(kit.path(d_outer, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(d_inner, fill="none", stroke=p["shade"], sw=1.25, role="detail"))
        # Clathrin polygonal cradle hugging the cytosolic face of the invaginating pit
        cradle_pts = []
        ap2_pts = []
        cargo_pts = []
        for k in range(7):
            ang = math.radians(15.0 + k * 25.0)
            rx = neck_hw + 11.5
            ry = (y_bot - y_top) * 0.72 + 12.0
            cradle_pts.append(c_pt(64.0 + rx * math.cos(ang), y_top + 14.0 + ry * math.sin(ang)))
            ap2_pts.append((64.0 + (rx - 5.5) * math.cos(ang), y_top + 14.0 + (ry - 5.5) * math.sin(ang), 2.5))
            if k in (1, 3, 5):
                cargo_pts.append((64.0 + (rx - 14.0) * math.cos(ang), y_top + 14.0 + (ry - 14.0) * math.sin(ang), 3.0))
        els.append(kit.path(path_poly(cradle_pts), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        for ax_, ay_, ar_ in ap2_pts:
            els.append(kit.circle(ax_, ay_, ar_, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        for cx_, cy_, cr_ in cargo_pts:
            els.append(kit.circle(cx_, cy_, cr_, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
    return els


def render_19_dynamin_scission(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Dynamin helical GTPase collar constricting a deep omega-shaped membrane neck for vesicle scission."""
    els: List[str] = []
    mode = cfg.get("mode", "constrict")
    neck_hw = cfg.get("neck_hw", 8.5 - (idx % 4) * 1.1)
    n_turns = cfg.get("n_turns", 3 + (idx % 3))
    cx = 64.0
    y_pm = 24.0
    y_neck_bot = 59.0
    r_ves = 22.0 + (idx % 3) * 1.4
    cy_ves = clamp(y_neck_bot + r_ves - 2.0, 74.0, 88.0)

    # Omega-shaped plasma membrane + constricted neck + pendant vesicle bulb
    d_mem = (
        f"M 17 {fmt(y_pm)} L {fmt(cx - neck_hw - 12)} {fmt(y_pm)} "
        f"Q {fmt(cx - neck_hw)} {fmt(y_pm)} {fmt(cx - neck_hw)} {fmt(y_pm + 12)} "
        f"L {fmt(cx - neck_hw)} {fmt(y_neck_bot)} "
        f"C {fmt(cx - r_ves - 4)} {fmt(y_neck_bot + 6)}, {fmt(cx - r_ves - 2)} {fmt(cy_ves + r_ves)}, {fmt(cx)} {fmt(cy_ves + r_ves)} "
        f"C {fmt(cx + r_ves + 2)} {fmt(cy_ves + r_ves)}, {fmt(cx + r_ves + 4)} {fmt(y_neck_bot + 6)}, {fmt(cx + neck_hw)} {fmt(y_neck_bot)} "
        f"L {fmt(cx + neck_hw)} {fmt(y_pm + 12)} "
        f"Q {fmt(cx + neck_hw)} {fmt(y_pm)} {fmt(cx + neck_hw + 12)} {fmt(y_pm)} L 111 {fmt(y_pm)}"
    )
    els.append(kit.path(d_mem, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Inner lumen contour of vesicle bulb
    els.append(kit.circle(cx, cy_ves + 2.0, r_ves - 5.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.05, role="detail"))

    # Multi-turn helical Dynamin GTPase collar wrapped around the narrow neck
    y_c0, y_c1 = y_pm + 10.0, y_neck_bot - 3.0
    for k in range(n_turns):
        yk = y_c0 + (y_c1 - y_c0) * (k + 0.5) / n_turns
        hw = neck_hw + 5.8
        # Slanted front helical rung (dynamin G-domain / BSE / stalk)
        els.append(kit.path(
            f"M {fmt(cx - hw)} {fmt(yk - 1.8)} Q {fmt(cx)} {fmt(yk + 3.2)} {fmt(cx + hw)} {fmt(yk - 1.2)}",
            fill="none", stroke=p2["stroke"], sw=1.65, role="contour",
        ))
        els.append(kit.circle(cx - hw - 1.5, yk - 1.5, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        els.append(kit.circle(cx + hw + 1.5, yk - 1.2, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.9))

    # Inward constriction / GTP-hydrolysis torsion arrows flanking the dynamin helix
    y_mid_c = 0.5 * (y_c0 + y_c1)
    els.append(kit.line(24.0, y_mid_c, cx - neck_hw - 12.0, y_mid_c, stroke=p3["stroke"], sw=1.3))
    els.append(arrow_head(cx - neck_hw - 11.0, y_mid_c, 1.0, 0.0, 3.8, p3["base"], p3["stroke"]))
    els.append(kit.line(104.0, y_mid_c, cx + neck_hw + 12.0, y_mid_c, stroke=p3["stroke"], sw=1.3))
    els.append(arrow_head(cx + neck_hw + 11.0, y_mid_c, -1.0, 0.0, 3.8, p3["base"], p3["stroke"]))

    if mode == "bar_recruit":
        # Crescent BAR-domain amphiphysin/endophilin scaffolds curving at neck shoulders
        els.append(kit.path(f"M {fmt(cx - neck_hw - 18)} {fmt(y_pm + 5)} Q {fmt(cx - neck_hw - 7)} {fmt(y_pm + 6)} {fmt(cx - neck_hw - 5)} {fmt(y_pm + 15)}", fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
        els.append(kit.path(f"M {fmt(cx + neck_hw + 18)} {fmt(y_pm + 5)} Q {fmt(cx + neck_hw + 7)} {fmt(y_pm + 6)} {fmt(cx + neck_hw + 5)} {fmt(y_pm + 15)}", fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
    elif mode == "post_scission":
        # Scission cleavage dash across neck + detached release arrow
        els.append(kit.line(cx - 16.0, y_neck_bot - 1.0, cx + 16.0, y_neck_bot - 1.0, stroke=p3["stroke"], sw=1.2, dash="2.5 2"))
        els.append(kit.line(cx, cy_ves + r_ves - 12.0, cx, cy_ves + r_ves - 2.0, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(cx, cy_ves + r_ves - 1.0, 0.0, 1.0, 3.6, p3["base"], p3["stroke"]))
    return els


def render_20_caveolae_macropinocytosis(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Caveolae flask-shaped caveolin/cavin invaginations OR actin-driven macropinocytosis ruffle cups."""
    els: List[str] = []
    mode = cfg.get("mode", "caveola")
    cx = 64.0

    if mode == "caveola":
        # Characteristic cholesterol-rich flask-shaped caveola coated with striated caveolin-1 & cavin trimers
        y_pm = 33.0 + (idx % 3) * 1.5
        neck_w = 10.0 + (idx % 3) * 1.6
        bulb_r = 22.0 + (idx % 4) * 1.6
        y_bulb = y_pm + 36.0
        d_flask = (
            f"M 17 {fmt(y_pm)} L {fmt(cx - neck_w - 6)} {fmt(y_pm)} "
            f"Q {fmt(cx - neck_w)} {fmt(y_pm)} {fmt(cx - neck_w)} {fmt(y_pm + 12)} "
            f"C {fmt(cx - bulb_r - 6)} {fmt(y_bulb - 10)}, {fmt(cx - bulb_r - 4)} {fmt(y_bulb + bulb_r)}, {fmt(cx)} {fmt(y_bulb + bulb_r)} "
            f"C {fmt(cx + bulb_r + 4)} {fmt(y_bulb + bulb_r)}, {fmt(cx + bulb_r + 6)} {fmt(y_bulb - 10)}, {fmt(cx + neck_w)} {fmt(y_pm + 12)} "
            f"Q {fmt(cx + neck_w)} {fmt(y_pm)} {fmt(cx + neck_w + 6)} {fmt(y_pm)} L 111 {fmt(y_pm)}"
        )
        els.append(kit.path(d_flask, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Striated caveolin-1 hairpin oligomers embedded around the bulb curvature
        striations: List[str] = []
        cavins: List[Tuple[float, float, float]] = []
        for k in range(9):
            ang = math.radians(-10.0 + k * 25.0)
            x0, y0 = cx + (bulb_r - 3.5) * math.cos(ang), y_bulb + (bulb_r - 3.5) * math.sin(ang)
            x1, y1 = cx + (bulb_r + 4.5) * math.cos(ang), y_bulb + (bulb_r + 4.5) * math.sin(ang)
            striations.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
            if k % 2 == 0:
                cavins.append((cx + (bulb_r + 7.2) * math.cos(ang), y_bulb + (bulb_r + 7.2) * math.sin(ang), 2.8))
        els.append(kit.path(" ".join(striations), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        for cx_, cy_, cr_ in cavins:
            els.append(kit.circle(cx_, cy_, cr_, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # EHD2 ATPase collar at the caveolar neck + luminal cholesterol-raft arc
        els.append(kit.rect(cx - neck_w - 4.0, y_pm + 4.0, (neck_w + 4.0) * 2.0, 5.5, rx=2.4, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
        els.append(kit.circle(cx, y_bulb, bulb_r * 0.55, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))
    elif mode == "caveolar_rosette":
        # Multi-caveolar grape-like rosette cluster sharing a single plasma membrane neck
        y_pm = 26.0 + (idx % 5) * 1.4
        r_spread = 19.0 + (idx % 5) * 1.5
        ang_sh = ((idx % 7) - 3) * 0.08
        els.append(kit.line(17.0, y_pm, 111.0, y_pm, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.line(17.0, y_pm + 4.0, 111.0, y_pm + 4.0, stroke=p["shade"], sw=1.0, role="detail"))
        lobes = [
            (64.0, y_pm + 24.0, 12.0 + (idx % 3) * 0.7),
            (64.0 - r_spread, y_pm + 40.0 + ang_sh * 18.0, 13.0 + ((idx + 1) % 3) * 0.7),
            (64.0 + r_spread, y_pm + 40.0 - ang_sh * 18.0, 13.0 + ((idx + 2) % 3) * 0.7),
            (64.0 + ((idx % 5) - 2) * 2.2, clamp(y_pm + 55.0 + (idx % 4) * 1.6, 76.0, 93.0), 13.5 + (idx % 3) * 0.6),
        ]
        for lx, ly, lr in lobes:
            els.append(kit.circle(lx, ly, lr, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(kit.circle(lx, ly, lr * 0.52, fill=WHITE_LUMEN, stroke=p2["shade"], sw=0.95, role="detail"))
        # Neck connecting rosette to PM
        nw = 10.0 + (idx % 4) * 1.2
        els.append(kit.rect(64.0 - nw * 0.5, y_pm, nw, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        coat_dots = [(lx + (lr + 2.5) * math.cos(a + idx * 0.2), ly + (lr + 2.5) * math.sin(a + idx * 0.2), 1.9) for lx, ly, lr in lobes[1:] for a in (0.4, 1.8, 3.1, 4.7)]
        els.append(batch_circles(coat_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    else:  # macropinocytosis (asymmetric actin-driven dorsal membrane ruffle cup engulfing extracellular fluid)
        y_base = 88.0 + ((idx % 5) - 2) * 1.2
        ruffle_h = 44.0 + (idx % 7) * 2.4
        gap_top = 20.0 - (idx % 6) * 2.2
        asym = ((idx % 5) - 2) * 2.5
        d_ruffle = (
            f"M 17 {fmt(y_base)} L 26 {fmt(y_base)} "
            f"C 24 {fmt(y_base - ruffle_h * 0.7)}, 36 {fmt(y_base - ruffle_h)}, {fmt(64 - gap_top + asym)} {fmt(y_base - ruffle_h + 6)} "
            f"C {fmt(64 - gap_top - 4 + asym)} {fmt(y_base - ruffle_h + 15)}, 36 {fmt(y_base - 14)}, 64 {fmt(y_base - 14)} "
            f"C 92 {fmt(y_base - 14)}, {fmt(64 + gap_top + 4 + asym)} {fmt(y_base - ruffle_h + 15)}, {fmt(64 + gap_top + asym)} {fmt(y_base - ruffle_h + 6)} "
            f"C 92 {fmt(y_base - ruffle_h)}, 104 {fmt(y_base - ruffle_h * 0.7)}, 102 {fmt(y_base)} L 111 {fmt(y_base)} "
            f"L 111 106 L 17 106 Z"
        )
        els.append(kit.path(d_ruffle, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Actin cortical mesh pushing inside both ruffle arms
        actin_cmds = [
            f"M 28 {fmt(y_base - 6)} L 38 {fmt(y_base - 24)} L {fmt(44 + asym * 0.5)} {fmt(y_base - ruffle_h * 0.75)}",
            f"M 34 {fmt(y_base - 14)} L 46 {fmt(y_base - 28)}",
            f"M 100 {fmt(y_base - 6)} L 90 {fmt(y_base - 24)} L {fmt(84 + asym * 0.5)} {fmt(y_base - ruffle_h * 0.75)}",
            f"M 94 {fmt(y_base - 14)} L 82 {fmt(y_base - 28)}",
        ]
        els.append(kit.path(" ".join(actin_cmds), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        # Extracellular fluid solutes entering macropinocytic cup
        solutes = [
            (55.0 + asym * 0.6, 24.0 + (idx % 4) * 2.0, 2.5),
            (67.0 + asym * 0.5, 34.0 + (idx % 3) * 2.0, 3.0),
            (60.0 + asym * 0.4, 48.0, 2.8),
            (72.0 - asym * 0.4, 56.0, 2.6),
            (54.0, 62.0, 2.4),
        ]
        for sx_, sy_, sr_ in solutes:
            els.append(kit.circle(sx_, sy_, sr_, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
        els.append(kit.line(64.0 + asym * 0.5, 19.0, 64.0 + asym * 0.5, 44.0, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(64.0 + asym * 0.5, 46.0, 0.0, 1.0, 3.8, p3["base"], p3["stroke"]))
    return els


def render_21_endosome_sorting(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Early, Recycling, and Late Endosome tubulovesicular sorting compartment (Rab5/Rab7/Retromer)."""
    els: List[str] = []
    mode = cfg.get("mode", "early_sorting")
    cx, cy = 64.0, 64.0
    r_body = cfg.get("r_body", 21.0 + (idx % 4) * 1.4)
    n_tub = cfg.get("n_tub", 4 + (idx % 3))
    phase = idx * 0.47

    # Radiating sorting/recycling tubules extending from vacuolar body
    tub_cmds: List[str] = []
    snx_rings: List[str] = []
    tips: List[Tuple[float, float, float]] = []
    for k in range(n_tub):
        ang = phase + 2.0 * math.pi * k / n_tub
        tlen = 16.0 + (k % 3) * 4.5
        nx, ny = -math.sin(ang), math.cos(ang)
        x0, y0 = cx + (r_body - 3.0) * math.cos(ang), cy + (r_body - 3.0) * math.sin(ang)
        x1, y1 = clamp(cx + (r_body + tlen) * math.cos(ang), 19.0, 109.0), clamp(cy + (r_body + tlen) * math.sin(ang), 19.0, 109.0)
        w = 3.6
        tub_cmds.append(
            f"M {fmt(x0 + nx * w)} {fmt(y0 + ny * w)} L {fmt(x1 + nx * 2.5)} {fmt(y1 + ny * 2.5)} "
            f"L {fmt(x1 - nx * 2.5)} {fmt(y1 - ny * 2.5)} L {fmt(x0 - nx * w)} {fmt(y0 - ny * w)} Z"
        )
        # Retromer / SNX-BAR coat rings around tubule neck
        mx, my = 0.55 * x0 + 0.45 * x1, 0.55 * y0 + 0.45 * y1
        snx_rings.append(f"M {fmt(mx - nx * 4.4)} {fmt(my - ny * 4.4)} L {fmt(mx + nx * 4.4)} {fmt(my + ny * 4.4)}")
        tips.append((x1, y1, 3.6))

    els.append(kit.path(" ".join(tub_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(batch_circles(tips, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Central vacuolar endosome body
    els.append(kit.circle(cx, cy, r_body, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(cx, cy, r_body - 4.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.path(" ".join(snx_rings), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))

    if mode == "rab_conversion":
        # Rab5-to-Rab7 microdomain split on endosome rim + conversion arrow
        els.append(kit.path(
            f"M {fmt(cx - r_body)} {fmt(cy)} A {fmt(r_body)} {fmt(r_body)} 0 0 1 {fmt(cx + r_body)} {fmt(cy)}",
            fill="none", stroke=p2["stroke"], sw=1.65, role="contour",
        ))
        els.append(kit.path(
            f"M {fmt(cx + r_body)} {fmt(cy)} A {fmt(r_body)} {fmt(r_body)} 0 0 1 {fmt(cx - r_body)} {fmt(cy)}",
            fill="none", stroke=p3["stroke"], sw=1.65, role="contour",
        ))
        els.append(kit.circle(cx - 5.5, cy, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        els.append(kit.circle(cx + 6.5, cy, 4.2, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        els.append(kit.line(cx - 1.0, cy, cx + 1.5, cy, stroke=p["stroke"], sw=1.2))
    else:
        # Internal cargo & nascent ILVs inside early/late sorting endosome
        cargo = [
            (cx + (r_body * 0.42) * math.cos(phase + 2.0 * math.pi * k / 5),
             cy + (r_body * 0.42) * math.sin(phase + 2.0 * math.pi * k / 5), 2.8)
            for k in range(5)
        ]
        for cx_, cy_, cr_ in cargo:
            els.append(kit.circle(cx_, cy_, cr_, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
    return els


def render_22_mvb_escrt_budding(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Multivesicular Body (MVB) with ESCRT-III (CHMP4B) spiral intraluminal vesicle (ILV) budding & exosome release."""
    els: List[str] = []
    mode = cfg.get("mode", "escrt_bud")
    cx, cy = 64.0, 64.0
    r_mvb = cfg.get("r_mvb", 38.0 + (idx % 4) * 1.4)
    phase = idx * 0.55

    if mode == "exosome_fusion":
        # MVB fusing with plasma membrane (top) to release intraluminal vesicles as exosomes
        y_pm = 30.0 + (idx % 5) * 1.4
        pore_hw = 15.0 + (idx % 4) * 2.2
        d_fuse = (
            f"M 17 {fmt(y_pm)} L {fmt(64 - pore_hw)} {fmt(y_pm)} "
            f"C {fmt(64 - pore_hw - 2)} {fmt(y_pm + 10)}, 26 {fmt(y_pm + 18)}, 26 {fmt(66)} "
            f"C 26 {fmt(96)}, 44 {fmt(108)}, 64 {fmt(108)} "
            f"C 84 {fmt(108)}, 102 {fmt(96)}, 102 {fmt(66)} "
            f"C 102 {fmt(y_pm + 18)}, {fmt(64 + pore_hw + 2)} {fmt(y_pm + 10)}, {fmt(64 + pore_hw)} {fmt(y_pm)} L 111 {fmt(y_pm)}"
        )
        els.append(kit.path(d_fuse, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Exosomes exiting upward through open fusion pore + remaining ILVs inside
        ex_sh = ((idx % 7) - 3) * 2.4
        ilvs = [
            (47.0 + ex_sh * 0.4, 82.0 + (idx % 3) * 1.8, 6.0),
            (66.0 - ex_sh * 0.3, 88.0 - (idx % 3) * 1.5, 6.4),
            (82.0 + ex_sh * 0.3, 78.0 + (idx % 4) * 1.2, 5.7),
            (53.0 - ex_sh * 0.5, 63.0 + (idx % 3) * 1.6, 5.5),
            (75.0 + ex_sh * 0.4, 60.0 - (idx % 3) * 1.4, 5.4),
            (55.0 + ex_sh, 22.0, 4.7),
            (74.0 - ex_sh * 0.8, 20.5 + (idx % 3) * 1.2, 4.5),
            (64.0 + ex_sh * 0.7, y_pm + 8.0, 5.1),
        ]
        for vx, vy, vr in ilvs:
            els.append(kit.circle(vx, vy, vr, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
            els.append(kit.circle(vx, vy, vr * 0.4, fill=p3["base"], stroke="none"))
        els.append(kit.line(64.0, 54.0, 64.0, y_pm - 3.0, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(64.0, y_pm - 4.5, 0.0, -1.0, 3.8, p3["base"], p3["stroke"]))
    else:
        # Limiting MVB membrane with inward-invaginating ILV neck cinched by ESCRT-III spiral + VPS4
        els.append(kit.circle(cx, cy, r_mvb, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, r_mvb - 4.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Mature ILVs floating inside MVB lumen
        n_ilv = 5 + (idx % 3)
        for k in range(n_ilv):
            ang = phase + 2.0 * math.pi * k / n_ilv
            rr = 14.0 + (k % 2) * 5.5
            ix, iy = cx + rr * math.cos(ang), cy + rr * math.sin(ang) + 5.0
            if math.hypot(ix - cx, iy - cy) < r_mvb - 11.0:
                els.append(kit.circle(ix, iy, 5.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
                els.append(kit.circle(ix, iy, 2.0, fill=p2["base"], stroke="none"))
        # Top inward-budding ILV + concentric ESCRT-III spiral filament + VPS4 hexamer ATPase at neck
        y_bud = cy - r_mvb + 12.0
        els.append(kit.circle(cx, y_bud + 2.0, 7.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.3, role="contour"))
        # Concentric ESCRT-III CHMP4B spiral around neck
        spiral_pts = []
        for s in range(20):
            t = s / 19.0
            a = 3.2 * math.pi * t
            sr = 2.5 + 8.5 * t
            spiral_pts.append(c_pt(cx + sr * math.cos(a), cy - r_mvb + 2.5 + sr * 0.35 * math.sin(a)))
        els.append(kit.path(path_poly(spiral_pts), fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
        # VPS4 hexamer cap outside the budding neck
        els.append(kit.polygon(kit.regular_polygon_pts(cx, clamp(cy - r_mvb - 4.0, 18.0, 32.0), 4.6, 6), fill=p3["base"], stroke=p3["stroke"], sw=1.0))
    return els


def render_23_lysosome_vatpase(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Lysosome V-ATPase rotary proton pump (V1 catalytic head + V0 c-ring) acidifying hydrolase-rich lumen."""
    els: List[str] = []
    mode = cfg.get("mode", "vatpase_zoom")
    cx = 64.0

    if mode == "whole_lysosome":
        # Full spherical acidic lysosome with 3 perimeter V-ATPases, LAMP1 glycocalyx coat & acid hydrolases
        r = 31.0 + (idx % 3) * 1.6
        els.append(kit.circle(cx, 66.0, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, 66.0, r - 4.5, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(kit.circle(cx, 66.0, r - 9.0, fill=p["tint"], stroke="none"))
        # 3 peripheral V-ATPase mushrooms on lysosomal rim
        for k in range(3):
            ang = math.radians(-140 + k * 50 + (idx % 4) * 5)
            bx, by = cx + (r + 1.0) * math.cos(ang), 66.0 + (r + 1.0) * math.sin(ang)
            hx, hy = cx + (r + 11.0) * math.cos(ang), 66.0 + (r + 11.0) * math.sin(ang)
            els.append(kit.line(bx, by, hx, hy, stroke=p2["stroke"], sw=1.45, role="contour"))
            els.append(kit.circle(hx, hy, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Luminal acid hydrolase enzymes (pac-man / lobed enzymes) & H+ protons
        hyd = [(cx - 10 + (k % 3) * 10, 56 + (k // 3) * 16, 3.6) for k in range(6)]
        els.append(batch_circles(hyd, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
        protons = [(cx - 14 + k * 7, 78 + (k % 2) * 6, 1.8) for k in range(5)]
        els.append(batch_circles(protons, fill=p2["stroke"], stroke="none"))
    else:  # vatpase_zoom (detailed V1 A3B3 hexamer + central rotor + peripheral stators + V0 c-ring in bilayer)
        y_mem = 73.0 + (idx % 7) * 1.1
        v_shift = ((idx % 5) - 2) * 1.8
        cx_v = cx + v_shift
        els.extend(safe_bilayer(18.0, 110.0, y_mem, 5.8, p, curve=((idx % 5) - 2) * 1.4, gap_ranges=[(cx_v - 14.0, cx_v + 14.0)], head_r=1.8, max_heads=12))
        # V0 transmembrane proteolipid c-ring + a-subunit hemichannel
        for k in range(5):
            rx = cx_v - 12.5 + k * 5.0
            els.append(kit.rect(rx, y_mem - 8.0, 4.6, 16.0, rx=2.0, fill=p2["base"] if k % 2 == 0 else p2["tint"], stroke=p2["stroke"], sw=1.05))
        # Central rotary stalk (D/F/d subunits) + 2 peripheral EG stator stalks
        stalk_h = 26.0 + (idx % 4) * 2.0
        els.append(kit.rect(cx_v - 3.2, y_mem - stalk_h - 3.0, 6.4, stalk_h - 4.0, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.2))
        els.append(kit.path(f"M {fmt(cx_v - 11)} {fmt(y_mem - 8)} L {fmt(cx_v - 14)} {fmt(y_mem - stalk_h - 9)} L {fmt(cx_v - 8)} {fmt(y_mem - stalk_h - 17)}", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(kit.path(f"M {fmt(cx_v + 11)} {fmt(y_mem - 8)} L {fmt(cx_v + 14)} {fmt(y_mem - stalk_h - 9)} L {fmt(cx_v + 8)} {fmt(y_mem - stalk_h - 17)}", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # V1 catalytic A3B3 hexamer crown (4 alternating elliptical lobes)
        y_v1 = y_mem - stalk_h - 11.0
        for k in range(4):
            lx = cx_v - 10.5 + k * 7.0
            els.append(kit.ellipse(lx, y_v1, 4.3 + (idx % 3) * 0.2, 10.0 + (idx % 3) * 0.5, fill=p2["base"] if (k + idx) % 2 == 0 else p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Proton pumping arrow downward into acidic lysosomal lumen + rotary arc
        px_arr = clamp(cx_v + 22.0 + (idx % 4) * 1.4, 78.0, 105.0)
        els.append(kit.line(px_arr, y_mem - 16.0, px_arr, y_mem + 22.0, stroke=p3["stroke"], sw=1.3))
        els.append(arrow_head(px_arr, y_mem + 24.0, 0.0, 1.0, 4.0, p3["base"], p3["stroke"]))
        els.append(kit.path(f"M {fmt(cx_v - 9)} {fmt(y_mem - 18)} A 10 3.5 0 1 0 {fmt(cx_v + 9)} {fmt(y_mem - 18)}", fill="none", stroke=p3["stroke"], sw=1.15, role="detail"))
        # Luminal protons
        n_pr = 4 + (idx % 3)
        els.append(batch_circles([(clamp(cx_v - 14 + k * (28.0 / max(1, n_pr - 1)), 24.0, 104.0), clamp(y_mem + 21.0 + ((k + idx) % 2) * 5.0, 92.0, 109.0), 2.1) for k in range(n_pr)], fill=p3["base"], stroke=p3["stroke"], sw=0.85))
    return els


def render_24_lysosome_mtorc1_tfeb(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Lysosomal mTORC1-Ragulator-Rag GTPase nutrient-sensing scaffold & TFEB nuclear translocation switch."""
    els: List[str] = []
    mode = cfg.get("mode", "fed_mtorc1_active")
    y_mem = 76.0 + (idx % 7) * 1.15
    cx = 64.0 + ((idx % 7) - 3) * 1.6
    curve_m = 2.0 + (idx % 5) * 1.1

    # Lysosomal membrane bilayer at bottom
    els.extend(safe_bilayer(18.0, 110.0, y_mem, 5.2, p, curve=curve_m, head_r=1.75, max_heads=12))

    # Ragulator pentamer anchor docked on cytosolic face of lysosome
    rag_w = 26.0 + (idx % 4) * 1.6
    els.append(kit.rect(cx - rag_w * 0.5, y_mem - 13.5, rag_w, 8.5, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    # RagA/B - RagC/D heterodimer G-domains
    els.append(kit.circle(cx - 8.5, y_mem - 20.5, 5.8 + (idx % 3) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(kit.circle(cx + 8.5, y_mem - 20.5, 5.8 + ((idx + 1) % 3) * 0.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))

    if mode == "fed_mtorc1_active":
        # Active mTORC1 dimeric cradle docked onto Rag heterodimer + Rheb-GTP + phosphorylated retained TFEB
        span_m = 22.0 + (idx % 5) * 1.4
        els.append(kit.path(
            f"M {fmt(cx - span_m)} {fmt(y_mem - 34)} Q {fmt(cx)} {fmt(y_mem - 24)} {fmt(cx + span_m)} {fmt(y_mem - 34)} "
            f"C {fmt(cx + span_m + 4)} {fmt(y_mem - 46)}, {fmt(cx + 10)} {fmt(y_mem - 50)}, {fmt(cx)} {fmt(y_mem - 42)} "
            f"C {fmt(cx - 10)} {fmt(y_mem - 50)}, {fmt(cx - span_m - 4)} {fmt(y_mem - 46)}, {fmt(cx - span_m)} {fmt(y_mem - 34)} Z",
            fill=p3["tint"], stroke=p3["stroke"], sw=1.4, role="contour",
        ))
        # TFEB sequestered in cytoplasm with phosphate badge
        tx = clamp(cx + 27.0 + ((idx % 5) - 2) * 1.5, 76.0, 99.0)
        ty = clamp(y_mem - 48.0 + (idx % 5) * 2.2, 22.0, 48.0)
        els.append(kit.rect(tx - 9.0, ty - 5.5, 18.0, 11.0, rx=4.5, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.circle(tx + 9.0, ty - 5.5, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        # Phosphorylation transfer arrow from mTORC1 to TFEB
        els.append(kit.path(f"M {fmt(cx + 14)} {fmt(y_mem - 42)} Q {fmt(cx + 22)} {fmt(y_mem - 52)} {fmt(tx - 8)} {fmt(ty - 2)}", fill="none", stroke=p3["stroke"], sw=1.15))
        els.append(arrow_head(tx - 7.5, ty - 2.0, 0.8, 0.3, 3.4, p3["base"], p3["stroke"]))
    else:  # starved_tfeb_nuclear (mTORC1 dissociated, calcineurin dephosphorylates TFEB -> nuclear entry)
        # Dissociated mTORC1 drifting left
        els.append(kit.ellipse(32.0 + (idx % 5) * 2.0, 34.0 + (idx % 4) * 2.4, 12.5 + (idx % 3) * 0.8, 6.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
        # Nuclear arc at top right receiving unphosphorylated TFEB
        n_arc_x = 64.0 + (idx % 5) * 2.2
        els.append(kit.path(f"M {fmt(n_arc_x)} 17 Q {fmt(n_arc_x + 30)} 18 111 {fmt(38 + (idx % 4) * 2.2)}", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4, dash="4 2.5"))
        # Dephosphorylated TFEB translocating into nucleus
        tf_x = 70.0 + (idx % 5) * 2.2
        tf_y = 32.0 + (idx % 4) * 2.0
        els.append(kit.rect(tf_x, tf_y, 17.0, 10.0, rx=4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.path(f"M {fmt(cx + 12)} {fmt(y_mem - 26)} Q {fmt(tf_x + 6)} 52 {fmt(tf_x + 12)} 26", fill="none", stroke=p2["stroke"], sw=1.35))
        els.append(arrow_head(tf_x + 12.5, 24.5, 0.2, -1.0, 4.0, p2["base"], p2["stroke"]))
        # Ca2+ efflux via TRPML1 activating calcineurin
        ch_x = clamp(cx - 32.0 + (idx % 4) * 2.0, 22.0, 44.0)
        els.append(kit.rect(ch_x, y_mem - 6.5, 8.0, 13.0, rx=2.5, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.line(ch_x + 4.0, y_mem + 12.0, ch_x + 4.0, y_mem - 16.0, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(ch_x + 4.0, y_mem - 17.5, 0.0, -1.0, 3.6, p3["base"], p3["stroke"]))
    return els


def render_25_peroxisome_beta_ox(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Peroxisome with geometric urate-oxidase/catalase crystalline core, PEX importomer & beta-oxidation cycle."""
    els: List[str] = []
    mode = cfg.get("mode", "crystalline_core")
    cx, cy = 64.0, 64.0
    r = cfg.get("r", 37.0 + (idx % 4) * 1.4)
    rot_deg = (idx % 6) * 10.0

    # Single phospholipid bilayer peroxisome boundary
    els.append(kit.circle(cx, cy, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(cx, cy, r - 3.6, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))

    # Iconic peroxisomal geometric paracrystalline enzyme core (hexagon/rhombus lattice)
    core_n = 6 if idx % 2 == 0 else 4
    c_r = 16.0 + (idx % 3) * 1.8
    c_pts = kit.regular_polygon_pts(cx, cy, c_r, core_n, rot_deg=rot_deg + 15.0)
    els.append(kit.polygon(c_pts, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    # Internal crystalline lattice facets
    fac_cmds = [f"M {fmt(cx)} {fmt(cy)} L {fmt(x)} {fmt(y)}" for x, y in c_pts]
    els.append(kit.path(" ".join(fac_cmds), fill="none", stroke=p2["shade"], sw=0.95, role="detail"))
    els.append(kit.circle(cx, cy, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0))

    if mode == "beta_oxidation":
        # ABCD1 VLCFA transporter on left rim + cyclic beta-oxidation spiral arrow inside matrix
        els.append(kit.rect(cx - r - 4.0, cy - 6.5, 9.0, 13.0, rx=2.6, fill=p3["base"], stroke=p3["stroke"], sw=1.2))
        els.append(kit.line(16.0, cy, cx - r + 10.0, cy, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(cx - r + 11.5, cy, 1.0, 0.0, 3.6, p3["base"], p3["stroke"]))
        # Catalase H2O2 detoxification arc on right
        els.append(kit.path(f"M {fmt(cx + 15)} {fmt(cy - 18)} A 22 22 0 0 1 {fmt(cx + 15)} {fmt(cy + 18)}", fill="none", stroke=p["stroke"], sw=1.25))
        els.append(arrow_head(cx + 15.0, cy + 19.0, -0.5, 0.8, 3.6, p["base"], p["stroke"]))
    elif mode == "pex_import":
        # PEX5/PEX14 docking translocon + PEX1/PEX6 AAA-ATPase recycler on top rim
        els.append(kit.rect(cx - 8.5, cy - r - 4.0, 17.0, 9.0, rx=2.8, fill=p3["base"], stroke=p3["stroke"], sw=1.25))
        els.append(kit.circle(cx, cy - r - 10.0, 4.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.line(cx, cy - r - 5.0, cx, cy - c_r - 3.0, stroke=p3["stroke"], sw=1.2))
        els.append(arrow_head(cx, cy - c_r - 2.0, 0.0, 1.0, 3.6, p3["base"], p3["stroke"]))
    else:  # crystalline_core / ros_detox
        # Matrix catalase tetramer dots & peripheral PMP70/PEX membrane proteins
        for k in range(5):
            ang = math.radians(rot_deg + k * 72)
            els.append(kit.circle(cx + r * math.cos(ang), cy + r * math.sin(ang), 3.2, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
    return els


def render_26_lipid_droplet_budding(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Lipid Droplet neutral-lipid (TAG/CE) lens budding from ER bilayer as a phospholipid-monolayer organelle."""
    els: List[str] = []
    mode = cfg.get("mode", "budding")
    cx = 64.0
    y_er = 83.0 + (idx % 3) * 1.5
    r_ld = cfg.get("r_ld", 21.0 + (idx % 4) * 1.8)

    if mode == "mature_monolayer":
        # Mature cytosolic lipid droplet: neutral TAG core + single phospholipid monolayer + perilipin coat
        cy = 64.0
        r = 31.0 + (idx % 4) * 1.6
        els.append(kit.circle(cx, cy, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, r - 6.5, fill=p["base"], stroke="none"))
        # Single outward-facing monolayer head ring (distinct from bilayer vesicles!)
        heads = [(cx + r * math.cos(2 * math.pi * k / 22), cy + r * math.sin(2 * math.pi * k / 22), 2.1) for k in range(22)]
        els.append(batch_circles(heads, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        # Perilipin / ATGL / DGAT2 amphipathic helices hugging the monolayer surface
        for k in range(4):
            a0 = math.radians(k * 90 + (idx % 5) * 12)
            a1 = a0 + 0.65
            els.append(kit.path(
                f"M {fmt(cx + (r + 4.5) * math.cos(a0))} {fmt(cy + (r + 4.5) * math.sin(a0))} "
                f"A {fmt(r + 4.5)} {fmt(r + 4.5)} 0 0 1 {fmt(cx + (r + 4.5) * math.cos(a1))} {fmt(cy + (r + 4.5) * math.sin(a1))}",
                fill="none", stroke=p3["stroke"], sw=1.55, role="contour",
            ))
        # Internal neutral-lipid ester crystalline swirls
        els.append(kit.circle(cx - 7.0, cy - 6.0, 7.0, fill=p["tint"], stroke="none"))
        els.append(kit.circle(cx + 8.0, cy + 7.5, 4.5, fill=p["tint"], stroke="none"))
    elif mode == "er_lens":
        # Early neutral-lipid TAG lens swelling symmetrically inside the ER hydrophobic bilayer core
        y_m = 66.0 + ((idx % 7) - 3) * 1.4
        lens_hw = 22.0 + (idx % 5) * 1.8
        lens_bulge = 28.0 + (idx % 4) * 2.4
        els.extend(safe_bilayer(18.0, 110.0, y_m, 5.0, p2, curve=0.0, gap_ranges=[(cx - lens_hw, cx + lens_hw)], head_r=1.75, max_heads=12))
        # Blistered outer & inner ER leaflets enclosing a bright TAG neutral lipid lens
        d_lens = (
            f"M {fmt(cx - lens_hw - 2)} {fmt(y_m - 5)} Q {fmt(cx)} {fmt(y_m - lens_bulge)} {fmt(cx + lens_hw + 2)} {fmt(y_m - 5)} "
            f"L {fmt(cx + lens_hw + 2)} {fmt(y_m + 5)} Q {fmt(cx)} {fmt(y_m + lens_bulge - 2)} {fmt(cx - lens_hw - 2)} {fmt(y_m + 5)} Z"
        )
        els.append(kit.path(d_lens, fill=p["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(cx, y_m, lens_hw * 0.65, lens_bulge * 0.42, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Seipin oligomeric ring complexes flanking the lens shoulders
        for sx in (cx - lens_hw + 1.0, cx + lens_hw - 1.0):
            els.append(kit.rect(sx - 3.5, y_m - 9.0, 7.0, 18.0, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
    else:  # budding (monolayer lipid droplet emerging cytosolically from ER bilayer through seipin collar)
        y_er_b = 81.0 + (idx % 5) * 1.5
        neck_hw = 12.0 + (idx % 4) * 1.4
        els.extend(safe_bilayer(18.0, 110.0, y_er_b, 5.2, p2, curve=0.0, gap_ranges=[(cx - neck_hw, cx + neck_hw)], head_r=1.75, max_heads=12))
        # Continuous lower ER leaflet beneath the budding droplet
        els.append(kit.line(cx - neck_hw - 1.0, y_er_b + 5.2, cx + neck_hw + 1.0, y_er_b + 5.2, stroke=p2["stroke"], sw=1.35, role="contour"))
        # Budding phospholipid-monolayer droplet rising upward into cytosol
        r_bud = 19.5 + (idx % 5) * 1.4
        cy_ld = clamp(y_er_b - r_bud - 6.0, 32.0, 58.0)
        els.append(kit.circle(cx, cy_ld, r_bud, fill=p["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(cx, cy_ld, r_bud * 0.68, fill=p["base"], stroke="none"))
        # Monolayer phospholipid head beads around budding bulb
        heads = [
            (cx + r_bud * math.cos(math.radians(-210 + k * 15)), cy_ld + r_bud * math.sin(math.radians(-210 + k * 15)), 1.9)
            for k in range(17)
        ]
        els.append(batch_circles(heads, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        # Seipin collar ring pinching the ER-LD neck
        els.append(kit.rect(cx - neck_hw + 0.5, y_er_b - 9.5, 6.5, 11.5, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.rect(cx + neck_hw - 7.0, y_er_b - 9.5, 6.5, 11.5, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
    return els


# ---------------------------------------------------------------------------
# Archetype Renderers 27..42 (Centrosome, Spindle, Cilia, Cytoskeleton, Motors, Adhesions, SNARE)
# ---------------------------------------------------------------------------

def render_27_centriole_9triplet(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Centriole 9-triplet microtubule barrel cross-section with exact 9-fold symmetry & SAS-6 cartwheel hub."""
    els: List[str] = []
    mode = cfg.get("mode", "cartwheel")
    cx, cy = 64.0, 64.0
    r_mid = cfg.get("r_mid", 31.0 + (idx % 4) * 1.3)
    blade_tilt = math.radians(cfg.get("blade_tilt", 36.0 + (idx % 3) * 5.0))
    rot0 = math.radians((idx % 6) * 8.0)

    # Outer PCM ring halo
    els.append(kit.circle(cx, cy, r_mid + 12.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))

    # 9 tilted A-B-C microtubule triplet blades (27 protofilament tubules batched into 3 clean layers)
    a_tubs: List[Tuple[float, float, float]] = []
    b_tubs: List[Tuple[float, float, float]] = []
    c_tubs: List[Tuple[float, float, float]] = []
    spokes: List[str] = []
    linkers: List[str] = []
    r_hub = 8.5

    for k in range(9):
        ang = rot0 + 2.0 * math.pi * k / 9.0
        # Base position of inner A-tubule
        ax = cx + (r_mid - 4.0) * math.cos(ang)
        ay = cy + (r_mid - 4.0) * math.sin(ang)
        # Blade direction tilted tangentially (classic pinwheel chirality)
        bang = ang + blade_tilt
        step = 5.4
        bx, by = ax + step * math.cos(bang), ay + step * math.sin(bang)
        cx_, cy_ = bx + step * math.cos(bang), by + step * math.sin(bang)
        a_tubs.append((ax, ay, 3.0))
        b_tubs.append((bx, by, 2.85))
        c_tubs.append((cx_, cy_, 2.7))
        # SAS-6 cartwheel radial spoke from central hub to A-tubule pinhead
        spokes.append(f"M {fmt(cx + r_hub * math.cos(ang))} {fmt(cy + r_hub * math.sin(ang))} L {fmt(ax)} {fmt(ay)}")
        # A-C linker to next blade
        ang_next = rot0 + 2.0 * math.pi * ((k + 1) % 9) / 9.0
        nx = cx + (r_mid - 4.0) * math.cos(ang_next)
        ny = cy + (r_mid - 4.0) * math.sin(ang_next)
        linkers.append(f"M {fmt(cx_)} {fmt(cy_)} L {fmt(nx)} {fmt(ny)}")

    els.append(kit.path(" ".join(linkers), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    if mode != "distal_lumen":
        els.append(kit.path(" ".join(spokes), fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        els.append(kit.circle(cx, cy, r_hub, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx, cy, 3.5, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.0))
    else:
        # Distal centriole inner scaffold ring (POC5/POC1B/Centrin)
        r_scaf = r_mid - 11.0
        els.append(kit.path(
            f"M {fmt(cx - r_scaf)} {fmt(cy)} a {fmt(r_scaf)} {fmt(r_scaf)} 0 1 0 {fmt(2 * r_scaf)} 0 a {fmt(r_scaf)} {fmt(r_scaf)} 0 1 0 -{fmt(2 * r_scaf)} 0",
            fill=WHITE_LUMEN, stroke=p3["stroke"], sw=1.3, dash="3 2", role="detail",
        ))
        els.append(kit.circle(cx, cy, 6.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.circle(cx, cy, 2.5, fill=p3["base"], stroke="none"))

    els.append(batch_circles(c_tubs, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
    els.append(batch_circles(b_tubs, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(batch_circles(a_tubs, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))

    if mode == "distal_appendages":
        # 9 radial distal appendages (CEP164/CEP83) projecting outward
        app_cmds = []
        for k in range(9):
            ang = rot0 + 2.0 * math.pi * k / 9.0 + 0.25
            x0, y0 = cx + (r_mid + 6.0) * math.cos(ang), cy + (r_mid + 6.0) * math.sin(ang)
            x1, y1 = clamp(cx + (r_mid + 16.0) * math.cos(ang)), clamp(cy + (r_mid + 16.0) * math.sin(ang))
            app_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
        els.append(kit.path(" ".join(app_cmds), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
    return els


def render_28_centrosome_pcm_gturc(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Centrosome with orthogonal (90-deg) mother & daughter centriole barrels, layered PCM & gamma-TuRC MT nucleation."""
    els: List[str] = []
    mode = cfg.get("mode", "orthogonal_pcm")
    cx, cy = 64.0, 64.0
    n_rays = cfg.get("n_rays", 10 + (idx % 5))
    phase = idx * 0.41

    # Concentric pericentriolar material (PCM) scaffolding layers (pericentrin / CDK5RAP2)
    els.append(kit.path(smooth_closed_blob(cx, cy, 34.0, 31.0, n=12, wobble=0.07, phase=phase), fill=p["tint"], stroke=p["shade"], sw=1.05, dash="3 2.2", role="detail"))
    els.append(kit.circle(cx, cy, 24.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))

    # Radiating nucleated microtubules & gamma-TuRC lock-washer rings embedded in PCM
    mt_cmds: List[str] = []
    gturc_pts: List[Tuple[float, float, float]] = []
    for k in range(n_rays):
        ang = phase + 2.0 * math.pi * k / n_rays
        r0 = 24.5 + (k % 2) * 3.5
        r1 = 44.0 + (k % 3) * 2.5
        x0, y0 = cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)
        x1, y1 = clamp(cx + r1 * math.cos(ang), 16.5, 111.5), clamp(cy + r1 * math.sin(ang), 16.5, 111.5)
        mt_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
        gturc_pts.append((x0, y0, 2.7))
    els.append(kit.path(" ".join(mt_cmds), fill="none", stroke=p3["stroke"], sw=1.3, role="contour"))
    els.append(batch_circles(gturc_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))

    # Mother centriole (vertical fluted 9-triplet barrel on left with subdistal appendages)
    mx, my = cx - 10.5, cy - 2.0
    els.append(kit.rect(mx - 6.0, my - 13.0, 12.0, 26.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    m_flutes = [f"M {fmt(mx - 2.5 + k * 2.5)} {fmt(my - 12)} L {fmt(mx - 2.5 + k * 2.5)} {fmt(my + 12)}" for k in range(3)]
    els.append(kit.path(" ".join(m_flutes), fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    # Subdistal & distal appendages on mother centriole
    app = [
        f"M {fmt(mx - 6)} {fmt(my - 9)} L {fmt(mx - 11)} {fmt(my - 12)}",
        f"M {fmt(mx + 6)} {fmt(my - 9)} L {fmt(mx + 11)} {fmt(my - 12)}",
        f"M {fmt(mx - 6)} {fmt(my - 2)} L {fmt(mx - 11)} {fmt(my - 2)}",
    ]
    els.append(kit.path(" ".join(app), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))

    # Daughter centriole (horizontal orthogonal barrel on right)
    dx, dy = cx + 10.5, cy + 7.5
    els.append(kit.rect(dx - 11.5, dy - 5.5, 23.0, 11.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
    d_flutes = [f"M {fmt(dx - 10)} {fmt(dy - 2.2 + k * 2.2)} L {fmt(dx + 10)} {fmt(dy - 2.2 + k * 2.2)}" for k in range(3)]
    els.append(kit.path(" ".join(d_flutes), fill="none", stroke=p2["tint"], sw=0.95, role="detail"))
    return els


def render_29_mitotic_spindle(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Bipolar mitotic spindle: dual centrosome poles, astral MTs, interpolar bundles & kinetochore-bound chromosomes."""
    els: List[str] = []
    mode = cfg.get("mode", "metaphase")
    pole_in = (idx % 7) * 1.1
    xL, xR = 21.0 + pole_in, 107.0 - pole_in
    cy = 64.0 + ((idx % 5) - 2) * 1.1
    n_chr = cfg.get("n_chr", 4)
    bow_scale = 0.88 + (idx % 5) * 0.07

    # Astral microtubules radiating poleward behind each centrosome
    astral: List[str] = []
    for px, sgn in ((xL, -1.0), (xR, 1.0)):
        for k in range(5):
            ang = math.radians(((-60 + k * 30) if sgn > 0 else (120 + k * 30)) + ((idx % 5) - 2) * 4.0)
            ex = clamp(px + 13.0 * math.cos(ang), 15.5, 112.5)
            ey = clamp(cy + 15.0 * math.sin(ang), 18.0, 110.0)
            astral.append(f"M {fmt(px)} {fmt(cy)} L {fmt(ex)} {fmt(ey)}")
    els.append(kit.path(" ".join(astral), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    # Curved interpolar / overlap microtubules arching from pole to pole
    inter: List[str] = []
    for bow in (-36.0, -24.0, 24.0, 36.0):
        inter.append(f"M {fmt(xL)} {fmt(cy)} Q 64 {fmt(clamp(cy + bow * bow_scale, 18.0, 110.0))} {fmt(xR)} {fmt(cy)}")
    els.append(kit.path(" ".join(inter), fill="none", stroke=p["base"], sw=1.15, role="detail"))

    # Kinetochore fibers (k-fibers) + aligned or segregating chromosomes
    k_fibers: List[str] = []
    k_dots: List[Tuple[float, float, float]] = []
    span_c = 40.0 + (idx % 4) * 3.0
    chr_ys = [cy - span_c * 0.5 + k * (span_c / max(1, n_chr - 1)) for k in range(n_chr)]

    if mode == "anaphase":
        sep = 11.0 + (idx % 7) * 2.1
        for yk in chr_ys:
            xl_c, xr_c = 64.0 - sep, 64.0 + sep
            k_fibers.append(f"M {fmt(xL)} {fmt(cy)} L {fmt(xl_c)} {fmt(yk)} M {fmt(xR)} {fmt(cy)} L {fmt(xr_c)} {fmt(yk)}")
            # V-shaped poleward-pulled chromatids
            els.append(kit.path(f"M {fmt(xl_c + 7)} {fmt(yk - 4.5)} L {fmt(xl_c)} {fmt(yk)} L {fmt(xl_c + 7)} {fmt(yk + 4.5)}", fill="none", stroke=p2["stroke"], sw=1.65, role="contour"))
            els.append(kit.path(f"M {fmt(xr_c - 7)} {fmt(yk - 4.5)} L {fmt(xr_c)} {fmt(yk)} L {fmt(xr_c - 7)} {fmt(yk + 4.5)}", fill="none", stroke=p2["stroke"], sw=1.65, role="contour"))
            k_dots.append((xl_c, yk, 2.1))
            k_dots.append((xr_c, yk, 2.1))
    else:  # metaphase / prometaphase / monopolar
        arm_sz = 4.8 + (idx % 4) * 0.45
        for k, yk in enumerate(chr_ys):
            ox = 64.0 + (((k % 2) * 2 - 1) * (4.0 + (idx % 4) * 1.4) if mode == "prometaphase" else ((idx % 5) - 2) * 0.8)
            k_fibers.append(f"M {fmt(xL)} {fmt(cy)} L {fmt(ox - 3.0)} {fmt(yk)} M {fmt(xR)} {fmt(cy)} L {fmt(ox + 3.0)} {fmt(yk)}")
            # Condensed X-shaped metaphase chromosome aligned on equatorial plate
            els.append(kit.path(
                f"M {fmt(ox - arm_sz)} {fmt(yk - arm_sz)} L {fmt(ox + arm_sz)} {fmt(yk + arm_sz)} M {fmt(ox - arm_sz)} {fmt(yk + arm_sz)} L {fmt(ox + arm_sz)} {fmt(yk - arm_sz)}",
                fill="none", stroke=p2["stroke"], sw=1.65, role="contour",
            ))
            k_dots.append((ox - 2.6, yk, 2.0))
            k_dots.append((ox + 2.6, yk, 2.0))

    els.append(kit.path(" ".join(k_fibers), fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(batch_circles(k_dots, fill=p3["base"], stroke=p3["stroke"], sw=0.85, role="detail"))

    # Dual centrosome poles
    for px in (xL, xR):
        els.append(kit.circle(px, cy, 5.4, fill=p3["tint"], stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(px, cy, 2.3, fill=p3["base"], stroke="none"))
    return els


def render_30_cohesin_chromatid_sep(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Sister chromatids encircled by tripartite SMC1/SMC3/RAD21 cohesin ring & separase cleavage separation."""
    els: List[str] = []
    mode = cfg.get("mode", "cleavage")
    cx, cy = 64.0, 64.0 + ((idx % 5) - 2) * 1.2
    sep = ((idx % 5) * 0.9) if mode == "locked" else (7.5 + (idx % 9) * 1.8)
    chr_w = 5.4 + (idx % 4) * 0.45
    y_top = 20.0 + (idx % 4) * 1.4
    y_bot = 108.0 - (idx % 4) * 1.4

    # Left and right sister chromatids (rounded capsule chromosomes with telomeres & centromere waist)
    for sgn in (-1.0, 1.0):
        sx = cx + sgn * (8.5 + sep * 0.65)
        d_chr = (
            f"M {fmt(sx - chr_w)} {fmt(y_top + 4)} C {fmt(sx - chr_w)} {fmt(y_top - 2)}, {fmt(sx + chr_w)} {fmt(y_top - 2)}, {fmt(sx + chr_w)} {fmt(y_top + 4)} "
            f"L {fmt(sx + chr_w - 1.0)} {fmt(cy - 8)} Q {fmt(sx + 2.5)} {fmt(cy)} {fmt(sx + chr_w - 1.0)} {fmt(cy + 8)} "
            f"L {fmt(sx + chr_w)} {fmt(y_bot - 4)} C {fmt(sx + chr_w)} {fmt(y_bot + 2)}, {fmt(sx - chr_w)} {fmt(y_bot + 2)}, {fmt(sx - chr_w)} {fmt(y_bot - 4)} "
            f"L {fmt(sx - chr_w + 1.0)} {fmt(cy + 8)} Q {fmt(sx - 2.5)} {fmt(cy)} {fmt(sx - chr_w + 1.0)} {fmt(cy - 8)} Z"
        )
        els.append(kit.path(d_chr, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Outer kinetochore plate & pulling microtubule fiber
        kx = sx + sgn * (chr_w - 0.6)
        els.append(kit.rect(kx - 1.8, cy - 6.0, 3.6, 12.0, rx=1.4, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        els.append(kit.line(kx + sgn * 2.5, cy, 17.5 if sgn < 0 else 110.5, cy, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(17.0 if sgn < 0 else 111.0, cy, sgn, 0.0, 4.0, p3["base"], p3["stroke"]))

    # Tripartite SMC1/SMC3/RAD21 cohesin ring encircling centromere waist
    if mode == "locked":
        ring_rx = 22.0 + (idx % 6) * 1.1
        ring_ry = 10.0 + (idx % 5) * 0.9
        els.append(kit.ellipse(cx, cy, ring_rx, ring_ry, fill="none", stroke=p2["stroke"], sw=1.65, role="contour"))
        # SMC hinge (top) and RAD21 kleisin bridge (bottom)
        els.append(kit.circle(cx, cy - ring_ry, 3.8 + (idx % 3) * 0.3, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.rect(cx - 8.5, cy + ring_ry - 3.0, 17.0, 5.5, rx=2.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
        # Shugoshin (SGO1) protector badge
        els.append(kit.circle(cx, cy + ((idx % 3) - 1) * 2.2, 4.2 + (idx % 3) * 0.35, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
    else:  # cleavage / separating (Separase cleaves RAD21 kleisin subunit -> open C-shaped broken ring)
        gap_c = 7.0 + (idx % 5) * 1.4
        els.append(kit.path(
            f"M {fmt(cx - gap_c)} {fmt(cy + 12)} C {fmt(cx - 28)} {fmt(cy + 10)}, {fmt(cx - 28)} {fmt(cy - 14)}, {fmt(cx)} {fmt(cy - 14)} "
            f"C {fmt(cx + 28)} {fmt(cy - 14)}, {fmt(cx + 28)} {fmt(cy + 10)}, {fmt(cx + gap_c)} {fmt(cy + 12)}",
            fill="none", stroke=p2["stroke"], sw=1.6, role="contour",
        ))
        els.append(kit.circle(cx, cy - 14.0, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.05))
        # Separase scissors / cleavage notch at bottom RAD21 gap
        els.append(kit.path(f"M {fmt(cx - 6)} {fmt(cy + 20)} L {fmt(cx + 6)} {fmt(cy + 8)} M {fmt(cx + 6)} {fmt(cy + 20)} L {fmt(cx - 6)} {fmt(cy + 8)}", fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx, clamp(cy + 23.0 + (idx % 4) * 1.2, 76.0, 102.0), 5.2 + (idx % 3) * 0.35, fill=p3["tint"], stroke=p3["stroke"], sw=1.2, role="contour"))
    return els


def render_31_primary_cilium(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Primary Cilium (9+0): basal body docked at recessed ciliary pocket, Y-link transition zone & Hedgehog receptors."""
    els: List[str] = []
    mode = cfg.get("mode", "hedgehog_signaling")
    cx = 64.0
    tilt = ((idx % 5) - 2) * 2.2
    cil_top = 18.0 + (idx % 3) * 2.0
    y_pm = 76.0

    # Recessed plasma membrane ciliary pocket + ciliary membrane sheath rising to rounded tip
    d_sheath = (
        f"M 17 {fmt(y_pm)} L 42 {fmt(y_pm)} Q 48 {fmt(y_pm)} 48 {fmt(y_pm + 10)} "
        f"L 51 {fmt(y_pm + 10)} L {fmt(53 + tilt)} {fmt(cil_top + 10)} "
        f"C {fmt(53 + tilt)} {fmt(cil_top)}, {fmt(75 + tilt)} {fmt(cil_top)}, {fmt(75 + tilt)} {fmt(cil_top + 10)} "
        f"L 77 {fmt(y_pm + 10)} L 80 {fmt(y_pm + 10)} Q 80 {fmt(y_pm)} 86 {fmt(y_pm)} L 111 {fmt(y_pm)}"
    )
    els.append(kit.path(d_sheath, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Internal 9+0 axoneme microtubule doublets (no central pair!)
    ax_cmds = [
        f"M 56.5 92 L {fmt(57.5 + tilt)} {fmt(cil_top + 11)}",
        f"M 60.5 92 L {fmt(61.5 + tilt)} {fmt(cil_top + 11)}",
        f"M 67.5 92 L {fmt(66.5 + tilt)} {fmt(cil_top + 11)}",
        f"M 71.5 92 L {fmt(70.5 + tilt)} {fmt(cil_top + 11)}",
    ]
    els.append(kit.path(" ".join(ax_cmds), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))

    # Basal body (mother centriole triplet barrel) + daughter centriole docked below
    els.append(kit.rect(54.0, 91.0, 20.0, 18.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(kit.rect(81.0, 96.0, 16.0, 10.0, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
    # Distal transition fibers anchoring basal body to ciliary pocket
    els.append(kit.path("M 54 91 L 47 84 M 74 91 L 81 84", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Y-link transition zone diffusion barrier (NPHP/MKS modules)
    y_tz = 79.0
    els.append(kit.path(f"M 57 {fmt(y_tz)} L 52 {fmt(y_tz - 3)} M 57 {fmt(y_tz)} L 52 {fmt(y_tz + 3)} M 71 {fmt(y_tz)} L 76 {fmt(y_tz - 3)} M 71 {fmt(y_tz)} L 76 {fmt(y_tz + 3)}", fill="none", stroke=p3["stroke"], sw=1.3, role="contour"))

    if mode == "hedgehog_signaling":
        # Smoothened / Patched1 / GPCR receptors embedded in ciliary membrane + GLI tip accumulation
        for ry in (38.0, 56.0):
            els.append(kit.rect(48.0 + tilt * 0.6, ry, 6.0, 9.0, rx=2.0, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
            els.append(kit.rect(74.0 + tilt * 0.6, ry + 5.0, 6.0, 9.0, rx=2.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.05))
        els.append(kit.circle(64.0 + tilt, cil_top + 9.0, 4.4, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
    else:  # mechanosensory_flow (fluid shear bending primary cilium + PC1/PC2 Ca2+ channel influx)
        for fy in (26.0, 40.0, 54.0):
            els.append(kit.line(18.0, fy, 42.0, fy, stroke=p3["shade"], sw=1.15, dash="3 2"))
            els.append(arrow_head(43.5, fy, 1.0, 0.0, 3.4, p3["base"], p3["stroke"]))
        els.append(kit.circle(52.0 + tilt * 0.5, 48.0, 4.0, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
    return els


def render_32_motile_axoneme_9plus2(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Motile 9+2 Axoneme cross-section: ciliary membrane, 9 outer A-B doublets, dynein arms, radial spokes & central pair."""
    els: List[str] = []
    mode = cfg.get("mode", "full_9plus2")
    cx, cy = 64.0, 64.0
    r_mem = cfg.get("r_mem", 41.5 + (idx % 5) * 1.15)
    r_ring = r_mem * (0.66 + (idx % 4) * 0.015)
    rot0 = math.radians(idx * 7.5)

    # Ciliary plasma membrane enclosure
    els.append(kit.circle(cx, cy, r_mem, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(cx, cy, r_mem - 3.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))

    # Central microtubule pair (C1 & C2) + central sheath (present in 9+2 motile cilia)
    if mode != "nodal_9plus0":
        els.append(kit.ellipse(cx, cy, 10.5, 7.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.1, role="detail"))
        els.append(kit.circle(cx - 4.2, cy, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        els.append(kit.circle(cx + 4.2, cy, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
    else:
        # Empty central matrix of 9+0 nodal/primary axoneme (subtle inner reference ring)
        els.append(kit.circle(cx, cy, 8.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))

    # 9 outer A-B microtubule doublets + radial spokes + nexin-DRC linkers + outer/inner dynein arm hooks
    a_tubs: List[Tuple[float, float, float]] = []
    b_tubs: List[Tuple[float, float, float]] = []
    spokes: List[str] = []
    dynein_hooks: List[str] = []
    nexin: List[str] = []

    for k in range(9):
        ang = rot0 + 2.0 * math.pi * k / 9.0
        tx, ty = -math.sin(ang), math.cos(ang)  # unit tangent CCW
        ax = cx + r_ring * math.cos(ang) - 2.6 * tx
        ay = cy + r_ring * math.sin(ang) - 2.6 * ty
        bx = cx + r_ring * math.cos(ang) + 2.8 * tx
        by = cy + r_ring * math.sin(ang) + 2.8 * ty
        a_tubs.append((ax, ay, 3.3))
        b_tubs.append((bx, by, 3.0))

        # Radial spoke pointing inward toward central sheath
        sx_in, sy_in = cx + 11.5 * math.cos(ang), cy + 11.5 * math.sin(ang)
        spokes.append(f"M {fmt(ax)} {fmt(ay)} L {fmt(sx_in)} {fmt(sy_in)}")

        # Outer & inner dynein arms projecting clockwise/counterclockwise from A-tubule
        if mode != "pcd_dynein_loss":
            ox1, oy1 = ax + 3.0 * math.cos(ang) - 4.8 * tx, ay + 3.0 * math.sin(ang) - 4.8 * ty
            ix1, iy1 = ax - 2.5 * math.cos(ang) - 4.5 * tx, ay - 2.5 * math.sin(ang) - 4.5 * ty
            dynein_hooks.append(f"M {fmt(ax)} {fmt(ay)} L {fmt(ox1)} {fmt(oy1)} M {fmt(ax)} {fmt(ay)} L {fmt(ix1)} {fmt(iy1)}")

        # Nexin-DRC circumferential elastic linker connecting A to neighbor B
        ang_prev = rot0 + 2.0 * math.pi * ((k - 1) % 9) / 9.0
        ptx, pty = -math.sin(ang_prev), math.cos(ang_prev)
        pbx = cx + r_ring * math.cos(ang_prev) + 2.8 * ptx
        pby = cy + r_ring * math.sin(ang_prev) + 2.8 * pty
        nexin.append(f"M {fmt(ax)} {fmt(ay)} L {fmt(pbx)} {fmt(pby)}")

    els.append(kit.path(" ".join(spokes), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    els.append(kit.path(" ".join(nexin), fill="none", stroke=p3["shade"], sw=0.95, dash="2 1.6", role="detail"))
    if dynein_hooks:
        els.append(kit.path(" ".join(dynein_hooks), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(batch_circles(b_tubs, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(batch_circles(a_tubs, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def render_33_ift_trains(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Intraflagellar Transport (IFT-B anterograde kinesin-2 & IFT-A retrograde dynein-2) trains on ciliary doublet."""
    els: List[str] = []
    mode = cfg.get("mode", "bidirectional")
    shift = ((idx % 9) - 4) * 2.6
    y_rail_off = (idx % 5) * 1.2

    # Outer ciliary membrane top & bottom rails
    els.append(kit.line(17.0, 20.0 + y_rail_off, 111.0, 20.0 + y_rail_off, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.line(17.0, 108.0 - y_rail_off, 111.0, 108.0 - y_rail_off, stroke=p["stroke"], sw=1.4, role="contour"))

    # Central horizontal ciliary A-B microtubule doublet track
    els.extend(microtubule_track(18.0, 110.0, 64.0, 7.5, p, n_dimers=8 + (idx % 3), rows=2))

    # Top track (B-tubule): Anterograde IFT-B train hauled right (+tip) by Kinesin-2
    if mode in ("bidirectional", "anterograde_iftb"):
        x_train = clamp(34.0 + shift, 22.0, 52.0)
        n_b = 3 + (idx % 3)
        # Polymerized IFT-B train (3..5 linked rounded modules)
        for k in range(n_b):
            els.append(kit.rect(x_train + k * 9.8, 39.0, 8.6, 8.5, rx=2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        train_w = n_b * 9.8
        # Kinesin-2 motors bridging IFT-B train to MT doublet
        for kx in (x_train + 6.5, x_train + train_w - 7.5):
            els.append(kit.path(f"M {fmt(kx)} 47.5 L {fmt(kx - 3)} 56.0 M {fmt(kx)} 47.5 L {fmt(kx + 3)} 56.0", fill="none", stroke=p2["stroke"], sw=1.25))
        # Ciliary cargo (tubulin / GPCR membrane link via BBSome)
        els.append(kit.circle(x_train + train_w * 0.5, 30.5 + (idx % 3) * 0.8, 4.2 + (idx % 3) * 0.45, fill=p3["base"], stroke=p3["stroke"], sw=1.1, role="contour"))
        # Anterograde (+tip) direction arrow
        ax_end = clamp(x_train + train_w + 19.0, 78.0, 107.0)
        els.append(kit.line(x_train + train_w + 2.5, 43.0, ax_end, 43.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(clamp(ax_end + 1.5, 80.0, 109.0), 43.0, 1.0, 0.0, 3.8, p2["base"], p2["stroke"]))

    # Bottom track (A-tubule): Retrograde IFT-A train hauled left (-base) by Dynein-2
    if mode in ("bidirectional", "retrograde_ifta"):
        x_ret = clamp(48.0 - shift, 36.0, 68.0)
        n_a = 3 + ((idx + 1) % 2)
        for k in range(n_a):
            els.append(kit.rect(x_ret + k * 10.2, 80.5, 9.0, 8.5, rx=2.6, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        # Dynein-2 AAA+ ring motors stepping along A-tubule
        for dx in (x_ret + 7.5, x_ret + n_a * 10.2 - 8.5):
            els.append(kit.circle(dx, 75.5, 3.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
            els.append(kit.line(dx, 72.0, dx - 2.0, 71.5, stroke=p3["stroke"], sw=1.1))
        # Retrograde (-base) direction arrow
        els.append(kit.line(x_ret - 3.0, 85.0, clamp(x_ret - 20.0, 18.0, 44.0), 85.0, stroke=p3["stroke"], sw=1.3))
        els.append(arrow_head(clamp(x_ret - 21.5, 17.0, 42.0), 85.0, -1.0, 0.0, 3.8, p3["base"], p3["stroke"]))
    return els


def render_34_mt_dynamic_instability(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Microtubule Dynamic Instability: 13-protofilament GDP shaft, GTP-tubulin cap, catastrophe curling & rescue."""
    els: List[str] = []
    mode = cfg.get("mode", "catastrophe")
    cy = 64.0
    x_tip = cfg.get("x_tip", 74.0 + (idx % 4) * 3.0)

    # GDP-tubulin cylindrical shaft on the left
    els.extend(microtubule_track(17.0, x_tip, cy, 13.5, p, n_dimers=7, rows=3))

    if mode == "gtp_cap_growth":
        # Stabilizing GTP-tubulin cap + incoming GTP-tubulin dimers + EB1 comet binding
        cap_w = 18.0 + (idx % 3) * 2.5
        els.extend(microtubule_track(x_tip, clamp(x_tip + cap_w, 86.0, 102.0), cy, 13.5, p2, n_dimers=3, rows=3))
        # Incoming free alpha/beta-GTP tubulin heterodimers
        for k, (dx, dy) in enumerate(((105.0, cy - 15.0), (107.0, cy + 2.0), (104.0, cy + 17.0))):
            els.append(kit.circle(dx - 2.2, dy, 2.8, fill=p2["tint"], stroke=p2["stroke"], sw=0.95))
            els.append(kit.circle(dx + 2.2, dy, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        # EB1 +TIP tracking comets bound along GTP cap seam
        eb_pts = [(x_tip + 6.0, cy - 16.5, 2.8), (x_tip + 14.0, cy - 16.5, 2.8), (x_tip + 10.0, cy + 16.5, 2.8)]
        els.append(batch_circles(eb_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    elif mode == "catastrophe":
        # Ram's-horn outward peeling GDP-tubulin protofilaments curling sharply outward!
        curl = cfg.get("curl", 24.0 + (idx % 4) * 3.0)
        peel_cmds: List[str] = []
        peel_beads: List[Tuple[float, float, float]] = []
        for sgn, y_off in ((-1.0, -10.5), (-1.0, -3.5), (1.0, 3.5), (1.0, 10.5)):
            y0 = cy + y_off
            x1 = clamp(x_tip + 16.0, 82.0, 104.0)
            y1 = clamp(y0 + sgn * (curl * 0.55), 22.0, 106.0)
            x2 = clamp(x_tip + 28.0 - abs(y_off) * 0.6, 86.0, 109.0)
            y2 = clamp(y0 + sgn * curl, 18.0, 110.0)
            x3 = clamp(x2 - 9.0, 74.0, 106.0)
            y3 = clamp(y2 + sgn * 5.0, 17.0, 111.0)
            peel_cmds.append(f"M {fmt(x_tip)} {fmt(y0)} C {fmt(x1)} {fmt(y0)}, {fmt(x2)} {fmt(y1)}, {fmt(x3)} {fmt(y3)}")
            peel_beads.append((x2 - 2.0, y1 + sgn * 3.0, 2.5))
            peel_beads.append((x3, y3, 2.5))
        for pcmd in peel_cmds:
            els.append(kit.path(pcmd, fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
        els.append(batch_circles(peel_beads, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
        # Depolymerization shrinkage arrow pointing left
        els.append(kit.line(x_tip + 22.0, cy, x_tip + 6.0, cy, stroke=p3["stroke"], sw=1.3))
        els.append(arrow_head(x_tip + 4.5, cy, -1.0, 0.0, 4.0, p3["base"], p3["stroke"]))
    else:  # rescue_island (internal GTP-tubulin rescue island arresting shrinkage + CLASP/CLIP-170)
        # GTP rescue island embedded mid-shaft
        ix0 = 40.0 + (idx % 4) * 2.5
        els.extend(microtubule_track(ix0, ix0 + 18.0, cy, 13.5, p2, n_dimers=3, rows=3))
        # CLASP / CLIP-170 rescue-factor complexes bound along dorsal & ventral GTP-island seams
        els.append(kit.ellipse(ix0 + 9.0, cy - 19.5, 8.5, 4.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.15, role="contour"))
        els.append(kit.ellipse(ix0 + 9.0, cy + 19.5, 8.5, 4.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.15, role="contour"))
        # Mildly flared tip re-straightening into growth + incoming free GTP-tubulin dimers
        flare = 19.0 + (idx % 4) * 1.8
        els.append(kit.path(f"M {fmt(x_tip)} {fmt(cy - 10)} Q {fmt(x_tip + 14)} {fmt(cy - flare)} {fmt(clamp(x_tip + 24, 88.0, 108.0))} {fmt(cy - flare + 5)}", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(f"M {fmt(x_tip)} {fmt(cy + 10)} Q {fmt(x_tip + 14)} {fmt(cy + flare)} {fmt(clamp(x_tip + 24, 88.0, 108.0))} {fmt(cy + flare - 5)}", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(batch_circles([(clamp(x_tip + 18.0, 86.0, 106.0), cy - 22.0, 2.7), (clamp(x_tip + 23.0, 90.0, 108.0), cy - 22.0, 2.7), (clamp(x_tip + 18.0, 86.0, 106.0), cy + 22.0, 2.7), (clamp(x_tip + 23.0, 90.0, 108.0), cy + 22.0, 2.7)], fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        els.append(kit.line(x_tip + 4.0, cy, clamp(x_tip + 24.0, 90.0, 108.0), cy, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(clamp(x_tip + 26.0, 92.0, 110.0), cy, 1.0, 0.0, 4.0, p2["base"], p2["stroke"]))
    return els


def render_35_actin_arp23_branching(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Actin Arp2/3 70-degree dendritic branched lamellipodia network pushing against leading-edge membrane."""
    els: List[str] = []
    mode = cfg.get("mode", "lamellipodia")
    rot_deg = ((idx % 5) - 2) * 5.0
    ang0 = math.radians(-35.0 + rot_deg)
    ang_b = ang0 - math.radians(70.0)  # Exact 70-degree Arp2/3 bifurcation!
    ang_b2 = ang0 + math.radians(70.0)

    if mode == "lamellipodia":
        # Curved leading-edge plasma membrane arc at top-right being pushed forward
        els.append(kit.path("M 26 22 Q 72 15 110 46", fill="none", stroke=p3["stroke"], sw=1.6, role="contour"))
        els.append(kit.path("M 26 26 Q 70 19 107 49", fill="none", stroke=p3["base"], sw=1.0, role="detail"))

    # Mother F-actin filament running diagonally from lower-left to upper-right
    m0 = (22.0, 98.0)
    m1 = (94.0, 46.0 + (idx % 3) * 2.5)
    els.extend(actin_strand(m0[0], m0[1], m1[0], m1[1], 2.1, p, n_beads=12))

    # Daughter branch 1 nucleated at exact 70 deg via Arp2/3 clamp
    j1 = (46.0, 81.0)
    d1 = c_pt(j1[0] + 44.0 * math.cos(ang_b), j1[1] + 44.0 * math.sin(ang_b), 20.0, 108.0)
    els.extend(actin_strand(j1[0], j1[1], d1[0], d1[1], 2.0, p, n_beads=9))

    # Daughter branch 2 nucleated at 70 deg further along mother filament
    j2 = (68.0, 65.0)
    d2 = c_pt(j2[0] + 34.0 * math.cos(ang_b), j2[1] + 34.0 * math.sin(ang_b), 20.0, 108.0)
    els.extend(actin_strand(j2[0], j2[1], d2[0], d2[1], 1.95, p, n_beads=7))

    # Secondary sub-branch off daughter 1
    j3 = (0.52 * j1[0] + 0.48 * d1[0], 0.52 * j1[1] + 0.48 * d1[1])
    d3 = c_pt(j3[0] + 28.0 * math.cos(ang_b2 - 1.15), j3[1] + 28.0 * math.sin(ang_b2 - 1.15), 20.0, 108.0)
    els.extend(actin_strand(j3[0], j3[1], d3[0], d3[1], 1.85, p, n_beads=6))

    # Arp2/3 7-subunit triangular clamp complexes perched at every 70-degree branch junction
    for jx, jy in (j1, j2, j3):
        els.append(kit.circle(jx, jy, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(kit.circle(jx + 1.8, jy - 1.8, 2.1, fill=p2["tint"], stroke="none"))

    # Barbed-end capping protein (CapZ) caps or WASP/WAVE activators
    if mode == "capping_cofilin":
        for ex, ey in (d2, m1):
            els.append(kit.rect(clamp(ex - 4.0), clamp(ey - 4.0), 8.0, 5.5, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
    else:
        # Protrusion force arrow pushing leading edge
        els.append(kit.line(74.0, 32.0, 86.0, 22.0, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(87.5, 20.5, 0.8, -0.6, 3.8, p3["base"], p3["stroke"]))
    return els


def render_36_formin_filopodia_stress(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Formin-nucleated unbranched filopodia bundles (fascin crosslinks) OR contractile actomyosin stress fibers."""
    els: List[str] = []
    mode = cfg.get("mode", "filopodium")

    if mode == "filopodium":
        # Finger-like plasma membrane filopodial protrusion enclosing parallel fascin-bundled F-actin + Formin FH2 donut at tip
        w_fil = 16.5 + (idx % 6) * 1.2
        y_tip = 18.0 + (idx % 5) * 1.8
        d_fil = (
            f"M 17 104 L {fmt(64 - w_fil - 8)} 104 Q {fmt(64 - w_fil)} 104 {fmt(64 - w_fil)} 92 "
            f"L {fmt(64 - w_fil + 3)} {fmt(y_tip + 14)} C {fmt(64 - w_fil + 3)} {fmt(y_tip)}, {fmt(64 + w_fil - 3)} {fmt(y_tip)}, {fmt(64 + w_fil - 3)} {fmt(y_tip + 14)} "
            f"L {fmt(64 + w_fil)} 92 Q {fmt(64 + w_fil)} 104 {fmt(64 + w_fil + 8)} 104 L 111 104"
        )
        els.append(kit.path(d_fil, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # 3 parallel unbranched F-actin filaments
        f_sp = 8.5 + (idx % 4) * 1.1
        xs = [64.0 - f_sp, 64.0, 64.0 + f_sp]
        for fx in xs:
            els.extend(actin_strand(fx, 102.0, fx, y_tip + 17.0, 1.85, p, helical_amp=0.95, n_beads=10 + (idx % 3)))
        # Fascin transverse cross-linker rungs bridging adjacent parallel filaments
        n_fasc = 4 + (idx % 2)
        fascin_cmds = []
        for k in range(n_fasc):
            fy = y_tip + 26.0 + k * ((94.0 - (y_tip + 26.0)) / max(1, n_fasc - 1))
            fascin_cmds.append(f"M {fmt(xs[0] + 1.5)} {fmt(fy)} L {fmt(xs[2] - 1.5)} {fmt(fy)}")
        els.append(kit.path(" ".join(fascin_cmds), fill="none", stroke=p3["stroke"], sw=1.4, role="contour"))
        # Dimeric Formin FH2 donut rings processively capping the barbed tips
        for fx in xs:
            els.append(kit.ellipse(fx, y_tip + 14.0, 4.4, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    else:  # stress_fiber (periodic sarcomeric actomyosin stress fiber with alpha-actinin Z-bands & bipolar myosin-II)
        # Parallel antiparallel F-actin tracks
        s_pad = (idx % 5) * 1.5
        ys = [32.0 + s_pad, 52.0 + s_pad * 0.4, 76.0 - s_pad * 0.4, 96.0 - s_pad]
        n_ab = 11 + (idx % 3)
        for fy in ys:
            els.extend(actin_strand(18.0, fy, 110.0, fy, 1.8, p, helical_amp=0.85, n_beads=n_ab))
        # Periodic alpha-actinin cross-linking Z-bands (vertical bars)
        z_off = (idx % 7) * 1.8
        z_xs = [25.0 + z_off, 103.0 - z_off]
        for zx in z_xs:
            els.append(kit.rect(zx - 2.6, ys[0] - 5.0, 5.2, ys[3] - ys[0] + 10.0, rx=2.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))
        # Central bipolar myosin-II thick minifilaments sliding actin tracks inward
        m_hw = 17.0 + (idx % 5) * 2.2
        for my in (0.5 * (ys[0] + ys[1]), 0.5 * (ys[2] + ys[3])):
            els.append(kit.line(64.0 - m_hw, my, 64.0 + m_hw, my, stroke=p2["stroke"], sw=1.6, role="contour"))
            h_xs = [64.0 - m_hw + 1.5, 64.0 - m_hw + 7.5, 64.0 + m_hw - 7.5, 64.0 + m_hw - 1.5]
            for hx in h_xs:
                els.append(kit.circle(hx, my - 4.2, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
                els.append(kit.circle(hx, my + 4.2, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        # Inward contractile tension arrows
        arr_sp = 18.0 + (idx % 4) * 2.5
        els.append(kit.line(64.0 - arr_sp - 4.0, 64.0, 64.0 - 7.0, 64.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(58.5, 64.0, 1.0, 0.0, 3.8, p2["base"], p2["stroke"]))
        els.append(kit.line(64.0 + arr_sp + 4.0, 64.0, 64.0 + 7.0, 64.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(69.5, 64.0, -1.0, 0.0, 3.8, p2["base"], p2["stroke"]))
    return els


def render_37_kinesin1_motor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Kinesin-1 (+end directed) dimeric hand-over-hand processive walking motor hauling cargo on microtubule."""
    els: List[str] = []
    mode = cfg.get("mode", "stepping")
    stride = cfg.get("stride", 16.0 + (idx % 4) * 2.4)
    shift = ((idx % 5) - 2) * 2.5
    cx = 64.0 + shift
    y_mt = 93.0

    # Microtubule track along bottom (+end on right)
    els.extend(microtubule_track(17.0, 111.0, y_mt, 9.0, p, n_dimers=9, rows=2))

    # Dimeric globular kinesin-1 motor heads (trailing & leading nucleotide states)
    h1x, h2x = clamp(cx - stride * 0.55, 28.0, 58.0), clamp(cx + stride * 0.55, 70.0, 98.0)
    h1y = y_mt - 14.0 - (4.0 if mode == "swinging_head" else 0.0)
    h2y = y_mt - 14.0
    els.append(kit.ellipse(h1x, h1y, 7.2, 5.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(kit.ellipse(h2x, h2y, 7.2, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Flexible neck linkers converging into central coiled-coil alpha-helical stalk
    y_join = 63.0
    y_tail = 40.0
    els.append(kit.path(f"M {fmt(h1x + 2)} {fmt(h1y - 4)} Q {fmt(cx - 4)} 70 {fmt(cx)} {fmt(y_join)}", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(kit.path(f"M {fmt(h2x - 2)} {fmt(h2y - 4)} Q {fmt(cx + 4)} 70 {fmt(cx)} {fmt(y_join)}", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    els.extend(coiled_coil_stalk(cx, y_join, cx, y_tail, 2.8, 2.4, p2, sw=1.3))

    # Kinesin light chains (KLC) + attached secretory cargo vesicle / organelle
    els.append(kit.circle(cx - 5.5, y_tail, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
    els.append(kit.circle(cx + 5.5, y_tail, 3.6, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
    r_cargo = 12.0 + (idx % 3) * 1.4
    els.append(kit.circle(cx, clamp(y_tail - r_cargo - 1.5, 25.0, 34.0), r_cargo, fill=p3["tint"], stroke=p3["stroke"], sw=1.4, role="contour"))
    els.append(kit.circle(cx - 3.0, clamp(y_tail - r_cargo - 4.0, 22.0, 31.0), r_cargo * 0.35, fill=WHITE_LUMEN, stroke="none"))

    # Hand-over-hand +end stepping arc arrow
    els.append(kit.path(f"M {fmt(h1x)} {fmt(h1y - 8)} Q {fmt(cx + 8)} {fmt(h1y - 22)} {fmt(clamp(h2x + 12, 82, 106))} {fmt(h2y - 7)}", fill="none", stroke=p3["stroke"], sw=1.25, dash="3 2"))
    els.append(arrow_head(clamp(h2x + 13, 84, 108), h2y - 6.0, 0.7, 0.7, 3.8, p3["base"], p3["stroke"]))
    return els


def render_38_dynein_dynactin_motor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Cytoplasmic Dynein-Dynactin (-end directed) motor: dual AAA+ hexameric rings, coiled-coil stalks, Arp1 dynactin & BicD2."""
    els: List[str] = []
    mode = cfg.get("mode", "dda_complex")
    shift = ((idx % 9) - 4) * 1.9
    cx = 64.0 + shift
    y_mt = 95.0 + (idx % 4) * 1.1
    ring_sep = 10.5 + (idx % 5) * 1.4
    ring_rot = math.radians(idx * 11.0)

    # Microtubule track at bottom (-end on left)
    els.extend(microtubule_track(17.0, 111.0, y_mt, 8.2, p, n_dimers=8 + (idx % 3), rows=2))

    # Dual AAA+ hexameric ring motor domains (15 nm rings) with coiled-coil stalks + MTBD feet gripping MT
    ring_xs = [cx - ring_sep - 0.5, cx + ring_sep - 0.5]
    y_ring = 64.0 + ((idx % 5) - 2) * 1.1
    for k, rx in enumerate(ring_xs):
        # Coiled-coil stalk + buttress extending diagonally down-left to MTBD foot on MT
        fx = rx - 5.5 - (idx % 3) * 0.9 + k * 2.0
        els.append(kit.line(rx - 2.0, y_ring + 8.0, fx, y_mt - 9.0, stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(kit.line(rx + 2.0, y_ring + 8.0, fx + 3.0, y_mt - 9.0, stroke=p2["shade"], sw=1.0, role="detail"))
        els.append(kit.circle(fx + 1.5, y_mt - 9.5, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        # AAA+ 6-module ring donut
        r_aaa = 8.8 + (idx % 3) * 0.4
        els.append(kit.circle(rx, y_ring, r_aaa, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(rx, y_ring, 3.6, fill=WHITE_LUMEN, stroke=p2["shade"], sw=1.0))
        aaa_dots = [(rx + (r_aaa - 2.7) * math.cos(ring_rot + math.pi * j / 3), y_ring + (r_aaa - 2.7) * math.sin(ring_rot + math.pi * j / 3), 2.0) for j in range(6)]
        els.append(batch_circles(aaa_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
        # Mechanical linker arm rising from AAA+ ring to tail
        els.append(kit.path(f"M {fmt(rx)} {fmt(y_ring - r_aaa)} Q {fmt(cx)} 48 {fmt(cx + (rx - cx) * 0.4)} 40", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))

    # Dynactin Arp1 actin-like mini-filament rod + p150Glued shoulder + BicD2 cargo adaptor at top
    y_arp = 30.0 + (idx % 4) * 1.1
    n_arp = 7 + (idx % 3)
    arp_pts = [(clamp(cx - (n_arp - 1) * 2.6 + k * 5.2, 22.0, 106.0), y_arp, 2.9) for k in range(n_arp)]
    els.append(batch_circles(arp_pts, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="contour"))
    # p150Glued projecting shoulder arm reaching toward MT
    els.append(kit.path(f"M {fmt(cx - 16)} {fmt(y_arp)} Q {fmt(clamp(cx - 28, 19.0, 48.0))} 46 {fmt(clamp(cx - 24, 21.0, 52.0))} {fmt(66 + (idx % 4) * 2.0)}", fill="none", stroke=p3["stroke"], sw=1.35, role="contour"))
    # BicD2 coiled-coil adaptor linking dynactin + dynein tails to cargo above
    els.append(kit.line(cx - 14.0, y_arp - 5.0, cx + 18.0, y_arp - 5.0, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.ellipse(clamp(cx + 20.0, 74.0, 97.0), 21.5 + (idx % 3) * 0.8, 10.5 + (idx % 3) * 0.8, 5.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.25, role="contour"))

    # Minus-end (-end) retrograde walking arrow pointing left
    els.append(kit.line(44.0, 48.0, 21.0, 48.0, stroke=p3["stroke"], sw=1.35))
    els.append(arrow_head(19.5, 48.0, -1.0, 0.0, 4.2, p3["base"], p3["stroke"]))
    return els


def render_39_myosin_motors(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Myosin-V processive 36-nm lever-arm walker on F-actin OR Myosin-II bipolar thick minifilament."""
    els: List[str] = []
    mode = cfg.get("mode", "myosin_v")
    cx = 64.0 + ((idx % 7) - 3) * 2.0

    if mode == "myosin_v":
        # Helical F-actin track at bottom
        els.extend(actin_strand(17.0, 95.0, 111.0, 95.0, 2.4, p, helical_amp=1.5, n_beads=13 + (idx % 3)))
        # Wide 36-nm stride dimeric Myosin-V heads + long 6-IQ calmodulin lever arms
        stride = 21.0 + (idx % 5) * 1.9
        h1x, h2x = clamp(cx - stride, 24.0, 52.0), clamp(cx + stride, 76.0, 104.0)
        y_head = 85.0
        y_apex = 47.0 + (idx % 4) * 1.8
        # Motor heads gripping actin binding sites
        els.append(kit.ellipse(h1x, y_head, 6.2, 4.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(kit.ellipse(h2x, y_head, 6.2, 4.8, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Long rigid lever arms decorated with 6 calmodulin light-chain beads each
        els.append(kit.line(h1x, y_head - 4.0, cx, y_apex, stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.line(h2x, y_head - 4.0, cx, y_apex, stroke=p2["stroke"], sw=1.45, role="contour"))
        cams: List[Tuple[float, float, float]] = []
        for k in range(1, 6):
            u = k / 6.0
            cams.append((h1x + u * (cx - h1x), (y_head - 4.0) + u * (y_apex - (y_head - 4.0)), 2.2))
            cams.append((h2x + u * (cx - h2x), (y_head - 4.0) + u * (y_apex - (y_head - 4.0)), 2.2))
        els.append(batch_circles(cams, fill=p3["tint"], stroke=p3["stroke"], sw=0.9, role="detail"))
        # Coiled-coil tail + globular cargo-binding domain + secretory melanosome/vesicle
        els.extend(coiled_coil_stalk(cx, y_apex, cx, 35.0, 2.2, 1.8, p2, sw=1.2))
        els.append(kit.circle(cx, 25.0, 8.8 + (idx % 4) * 0.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.35, role="contour"))
        # +barbed-end processive step arrow
        els.append(kit.line(cx + 16.0, 42.0, clamp(cx + 34.0, 88.0, 108.0), 42.0, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(clamp(cx + 35.5, 90.0, 110.0), 42.0, 1.0, 0.0, 3.8, p3["base"], p3["stroke"]))
    else:  # myosin_ii_minifilament (bipolar thick filament cross-bridging two antiparallel F-actin tracks)
        y_gap = (idx % 5) * 1.4
        y_top, y_bot = 29.0 + y_gap, 99.0 - y_gap
        els.extend(actin_strand(17.0, y_top, 111.0, y_top, 2.2, p, helical_amp=1.3, n_beads=13 + (idx % 3)))
        els.extend(actin_strand(17.0, y_bot, 111.0, y_bot, 2.2, p, helical_amp=1.3, n_beads=13 + (idx % 3)))
        # Central bare-zone bipolar Myosin-II coiled-coil shaft
        shaft_hw = 33.0 + (idx % 5) * 1.6
        els.append(kit.rect(cx - shaft_hw, 60.5, shaft_hw * 2.0, 7.0, rx=3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        # Symmetric arrays of lever-arm crossbridges & motor heads engaging both actin filaments
        stalks: List[str] = []
        heads: List[Tuple[float, float, float]] = []
        lean_mag = 2.8 + (idx % 5) * 1.1
        bare_hw = 10.0 + (idx % 4) * 1.8
        hx_list = [
            cx - shaft_hw + 5.0, cx - bare_hw - 9.0, cx - bare_hw,
            cx + bare_hw, cx + bare_hw + 9.0, cx + shaft_hw - 5.0,
        ]
        for hx in hx_list:
            lean = -lean_mag if hx < cx else lean_mag
            stalks.append(f"M {fmt(hx)} 60.5 L {fmt(hx + lean)} {fmt(y_top + 7.0)} M {fmt(hx)} 67.5 L {fmt(hx + lean)} {fmt(y_bot - 7.0)}")
            heads.append((hx + lean, y_top + 6.5, 3.2))
            heads.append((hx + lean, y_bot - 6.5, 3.2))
        els.append(kit.path(" ".join(stalks), fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(batch_circles(heads, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
        # Opposing sliding arrows
        els.append(kit.line(48.0, 19.5, 74.0, 19.5, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(75.5, 19.5, 1.0, 0.0, 3.6, p3["base"], p3["stroke"]))
        els.append(kit.line(80.0, 108.5, 54.0, 108.5, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(52.5, 108.5, -1.0, 0.0, 3.6, p3["base"], p3["stroke"]))
    return els


def render_40_intermediate_filaments(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Intermediate Filament (Vimentin / Keratin / Nuclear Lamin) apolar 10-nm rope assembly & meshworks."""
    els: List[str] = []
    mode = cfg.get("mode", "cytoplasmic_mesh")
    phase = idx * 0.45

    if mode == "nuclear_lamina":
        # Orthogonal crosslinked Lamin A/C & Lamin B fibrous meshwork underlying the nuclear envelope
        els.append(kit.rect(17.0, 17.0, 94.0, 94.0, rx=16.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        mesh1: List[str] = []
        mesh2: List[str] = []
        nodes: List[Tuple[float, float, float]] = []
        n_lines = 4 + (idx % 2)
        for k in range(n_lines):
            pos = 31.0 + k * (66.0 / max(1, n_lines - 1))
            w = 3.2 * math.sin(phase + k)
            mesh1.append(f"M 21 {fmt(pos)} Q 64 {fmt(pos + w)} 107 {fmt(pos)}")
            mesh2.append(f"M {fmt(pos)} 21 Q {fmt(pos - w)} 64 {fmt(pos)} 107")
            for j in range(n_lines):
                p2_pos = 31.0 + j * (66.0 / max(1, n_lines - 1))
                if (k + j) % 2 == 0:
                    nodes.append((pos, p2_pos, 2.7))
        for m1 in mesh1:
            els.append(kit.path(m1, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        for m2 in mesh2:
            els.append(kit.path(m2, fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(batch_circles(nodes, fill=p3["base"], stroke=p3["stroke"], sw=0.95, role="detail"))
    elif mode == "ulf_assembly":
        # Hierarchical 10-nm IF assembly: coiled-coil dimer -> staggered antiparallel tetramer -> braided rope
        # Row 1: Parallel coiled-coil dimer
        y_r1 = 27.0 + (idx % 4) * 1.6
        turns_d = 2.6 + (idx % 5) * 0.45
        els.extend(coiled_coil_stalk(22.0, y_r1, 106.0, y_r1, 2.6 + (idx % 3) * 0.5, turns_d, p, sw=1.3))
        els.append(kit.circle(22.0, y_r1, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(kit.circle(106.0, y_r1, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Row 2: Staggered antiparallel apolar tetramer
        stag = 14.0 + (idx % 6) * 2.4
        y_r2 = 54.0 + (idx % 3) * 1.5
        els.extend(coiled_coil_stalk(19.0, y_r2, 107.0 - stag, y_r2, 2.4, 2.4 + (idx % 3) * 0.35, p, sw=1.25))
        els.extend(coiled_coil_stalk(19.0 + stag, y_r2 + 8.5, 107.0, y_r2 + 8.5, 2.4, 2.4 + (idx % 3) * 0.35, p2, sw=1.25))
        # Row 3: Mature compacted 10-nm braided protofibril rope
        rope_h = 12.5 + (idx % 4) * 1.1
        y_r3 = 84.0 + (idx % 3) * 1.4
        els.append(kit.rect(19.0, y_r3, 90.0, rope_h, rx=6.2, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        n_br = 7 + (idx % 3)
        br_step = 76.0 / n_br
        braid = [f"M {fmt(24 + k * br_step)} {fmt(y_r3 + 1.0)} L {fmt(24 + (k + 0.85) * br_step)} {fmt(y_r3 + rope_h - 1.0)}" for k in range(n_br)]
        els.append(kit.path(" ".join(braid), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    else:  # cytoplasmic_mesh (undulating wavy vimentin/keratin cage radiating from perinuclear ring to desmosomes)
        cx, cy = 64.0, 64.0
        els.append(kit.circle(cx, cy, 18.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        # Undulating braided cytoplasmic rope filaments radiating & interconnecting
        ropes: List[str] = []
        anchors: List[Tuple[float, float, float]] = []
        n_str = 8 + (idx % 3)
        for k in range(n_str):
            ang = phase + 2.0 * math.pi * k / n_str
            x0, y0 = cx + 18.0 * math.cos(ang), cy + 18.0 * math.sin(ang)
            xm, ym = cx + 32.0 * math.cos(ang + 0.18), cy + 32.0 * math.sin(ang + 0.18)
            x1, y1 = clamp(cx + 46.0 * math.cos(ang - 0.08), 18.0, 110.0), clamp(cy + 46.0 * math.sin(ang - 0.08), 18.0, 110.0)
            ropes.append(f"M {fmt(x0)} {fmt(y0)} Q {fmt(xm)} {fmt(ym)} {fmt(x1)} {fmt(y1)}")
            anchors.append((x1, y1, 3.0))
        # Circumferential crosslinking loops
        for k in range(n_str):
            a1 = phase + 2.0 * math.pi * k / n_str
            a2 = phase + 2.0 * math.pi * ((k + 1) % n_str) / n_str
            ropes.append(
                f"M {fmt(cx + 31 * math.cos(a1))} {fmt(cy + 31 * math.sin(a1))} "
                f"Q {fmt(cx + 36 * math.cos(0.5 * (a1 + a2)))} {fmt(cy + 36 * math.sin(0.5 * (a1 + a2)))} "
                f"{fmt(cx + 31 * math.cos(a2))} {fmt(cy + 31 * math.sin(a2))}"
            )
        els.append(kit.path(" ".join(ropes), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for ax_, ay_, ar_ in anchors:
            els.append(kit.circle(ax_, ay_, ar_, fill=p3["base"], stroke=p3["stroke"], sw=1.0, role="detail"))
    return els


def render_41_focal_adhesion_clutch(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Focal Adhesion mechanotransduction clutch: ECM fibronectin -> Integrin -> stretched Talin -> Vinculin -> F-actin."""
    els: List[str] = []
    mode = cfg.get("mode", "engaged_clutch")
    y_pm = 73.5 + (idx % 6) * 1.1
    stretch = 1.0 if mode == "engaged_clutch" else 0.55
    int_sp = 15.0 + (idx % 5) * 1.8
    i1x, i2x = 62.0 - int_sp, 62.0 + int_sp

    # Bottom: Extracellular Matrix (ECM) collagen / fibronectin crosshatched fibril substrate
    ecm_dip = ((idx % 5) - 2) * 1.5
    ecm = [
        f"M 17 101 Q 64 {fmt(96 + ecm_dip)} 111 102",
        f"M 17 108 Q 64 {fmt(103 + ecm_dip)} 111 109",
        "M 26 95 L 48 111 M 58 95 L 82 111 M 86 96 L 106 110",
    ]
    els.append(kit.path(" ".join(ecm), fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25, role="detail"))

    # Plasma membrane lipid bilayer with integrin heterodimer gaps
    els.extend(safe_bilayer(18.0, 110.0, y_pm, 4.8, p, curve=0.0, gap_ranges=[(i1x - 7.0, i1x + 7.0), (i2x - 7.0, i2x + 7.0)], head_r=1.7, max_heads=12))

    # Two alpha/beta-integrin transmembrane heterodimers gripping ECM RGD sites below
    for ix in (i1x, i2x):
        # Alpha & beta stalks + bent/extended ectodomain headpieces touching ECM
        els.append(kit.path(f"M {fmt(ix - 3.5)} {fmt(y_pm - 9)} L {fmt(ix - 3.5)} {fmt(y_pm + 16)} L {fmt(ix - 1.5)} 98", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(kit.path(f"M {fmt(ix + 3.5)} {fmt(y_pm - 9)} L {fmt(ix + 3.5)} {fmt(y_pm + 16)} L {fmt(ix + 1.5)} 98", fill="none", stroke=p3["stroke"], sw=1.55, role="contour"))
        els.append(kit.circle(ix, y_pm + 16.5, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))

    # Oblique F-actin stress fiber bundle above with retrograde traction flow arrow
    y_act_l = 32.0 + (idx % 4) * 1.6
    y_act_r = 21.0 + (idx % 5) * 1.4
    els.extend(actin_strand(18.0, y_act_l, 110.0, y_act_r, 2.0, p, helical_amp=1.1, n_beads=12 + (idx % 3)))

    # Mechanosensitive Talin rod (folded vs force-unfolded alpha-helical bundles) linking beta-integrin to F-actin
    t1_end = (clamp(i1x + (24.0 if stretch > 0.8 else 12.0) + (idx % 4) * 2.0, 52.0, 82.0), y_act_l - 4.0)
    t2_end = (clamp(i2x + (15.0 if stretch > 0.8 else 9.0), 82.0, 105.0), y_act_r + 3.5)
    els.append(kit.path(f"M {fmt(i1x + 3)} {fmt(y_pm - 9)} L {fmt(t1_end[0])} {fmt(t1_end[1])}", fill="none", stroke=p3["stroke"], sw=1.5, role="contour"))
    els.append(kit.path(f"M {fmt(i2x + 3)} {fmt(y_pm - 9)} L {fmt(t2_end[0])} {fmt(t2_end[1])}", fill="none", stroke=p3["stroke"], sw=1.5, role="contour"))

    # Talin helical rod beads & recruited Vinculin/Paxillin/FAK reinforcement clamps
    talin_pts = [(i1x + 3 + (t1_end[0] - (i1x + 3)) * u, (y_pm - 9) + (t1_end[1] - (y_pm - 9)) * u, 2.8) for u in (0.28, 0.56, 0.82)]
    els.append(batch_circles(talin_pts, fill=p3["tint"], stroke=p3["stroke"], sw=1.05))
    if mode == "engaged_clutch":
        # Recruited Vinculin clamps reinforcing stretched talin-actin linkage
        els.append(kit.rect(i1x + 8.0, 41.0 + (idx % 4) * 1.4, 11.0, 7.5, rx=2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        els.append(kit.rect(i2x - 2.0, 43.0 + (idx % 3) * 1.4, 11.0, 7.5, rx=2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        # Retrograde traction force arrow
        els.append(kit.line(22.0, 20.0, 44.0 + (idx % 4) * 2.0, 18.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(45.5 + (idx % 4) * 2.0, 17.8, 1.0, -0.1, 3.8, p2["base"], p2["stroke"]))
    else:  # nascent_adhesion / paxillin_fak
        # Paxillin / FAK signaling plaque under closed talin
        els.append(kit.circle(0.5 * (i1x + i2x) + ((idx % 5) - 2) * 1.8, y_pm - 18.0, 4.8 + (idx % 4) * 0.45, fill=p2["tint"], stroke=p2["stroke"], sw=1.2))
    return els


def render_42_snare_fusion_zipper(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """SNARE 4-helix vesicle fusion zipper: v-SNARE synaptobrevin + t-SNAREs syntaxin-1/SNAP-25 + synaptotagmin Ca2+ sensor."""
    els: List[str] = []
    mode = cfg.get("mode", "trans_zipper")
    cx = 64.0
    y_pm = 88.0 + (idx % 5) * 1.3
    ves_r = 21.0 + (idx % 4) * 1.4
    ves_cy = 38.0 + (idx % 5) * 1.6 if mode != "fusion_pore" else 48.0

    if mode == "fusion_pore":
        # Merged omega fusion pore opening between synaptic vesicle and target plasma membrane
        pw = 6.0 + (idx % 5) * 1.8
        vr_p = 26.0 + (idx % 4) * 1.6
        d_pore = (
            f"M 17 {fmt(y_pm)} L {fmt(cx - pw - 5)} {fmt(y_pm)} Q {fmt(cx - pw)} {fmt(y_pm)} {fmt(cx - pw)} 76 "
            f"C {fmt(cx - vr_p + 6)} 72, {fmt(cx - vr_p)} 58, {fmt(cx - vr_p)} 44 C {fmt(cx - vr_p)} 27, {fmt(cx - 16)} 18, 64 18 "
            f"C {fmt(cx + 16)} 18, {fmt(cx + vr_p)} 27, {fmt(cx + vr_p)} 44 C {fmt(cx + vr_p)} 58, {fmt(cx + vr_p - 6)} 72, {fmt(cx + pw)} 76 "
            f"Q {fmt(cx + pw)} {fmt(y_pm)} {fmt(cx + pw + 5)} {fmt(y_pm)} L 111 {fmt(y_pm)}"
        )
        els.append(kit.path(d_pore, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.line(17.0, y_pm + 5.0, 111.0, y_pm + 5.0, stroke=p["shade"], sw=1.1, role="detail"))
        # Fully zippered cis-SNARE 4-helix bundles flanking the open fusion pore
        sn_tilt = ((idx % 5) - 2) * 1.4
        for sgn in (-1.0, 1.0):
            els.extend(coiled_coil_stalk(cx + sgn * (pw + 7.0), 74.0, cx + sgn * 38.0, 72.0 + sn_tilt, 2.8, 2.4, p2, sw=1.35))
            els.extend(coiled_coil_stalk(cx + sgn * (pw + 7.0), 79.0, cx + sgn * 38.0, 77.0 + sn_tilt, 2.4, 2.4, p3, sw=1.2))
        # Neurotransmitter / cargo release exiting downward through open fusion pore
        nt = [
            (60.0 - (idx % 3) * 1.5, 45.0, 2.6),
            (68.0 + (idx % 3) * 1.5, 53.0, 2.6),
            (64.0, 74.0, 2.6),
            (58.0 - (idx % 4) * 1.2, clamp(y_pm + 11.0, 96.0, 108.0), 2.5),
            (70.0 + (idx % 4) * 1.2, clamp(y_pm + 13.0, 98.0, 109.0), 2.5),
        ]
        els.append(batch_circles(nt, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        els.append(kit.line(cx, 58.0, cx, y_pm + 7.0, stroke=p3["stroke"], sw=1.25))
        els.append(arrow_head(cx, y_pm + 9.0, 0.0, 1.0, 3.8, p3["base"], p3["stroke"]))
    else:
        # Target plasma membrane bilayer at bottom
        els.extend(safe_bilayer(18.0, 110.0, y_pm, 4.8, p, curve=0.0, head_r=1.7, max_heads=12))
        # Docked secretory / synaptic vesicle bilayer sphere above
        els.extend(lipid_ring_vesicle(cx, ves_cy, ves_r, 4.2, p, lumen_fill=WHITE_LUMEN, n_heads=16, head_r=1.45))
        # Neurotransmitter / cargo beads inside vesicle
        els.append(batch_circles([(cx - 6, ves_cy - 3, 2.5), (cx + 6, ves_cy - 2, 2.5), (cx, ves_cy + 5, 2.5)], fill=p["base"], stroke=p["stroke"], sw=0.85))
        # Left & right trans-SNARE 4-helix zippers (v-SNARE VAMP2 + t-SNARE Syntaxin-1/SNAP-25) pulling membranes together
        y_zip = 0.5 * (ves_cy + ves_r + y_pm - 4.8)
        for sgn in (-1.0, 1.0):
            # v-SNARE emerging from vesicle + t-SNARE emerging from PM, intertwining outward as 4-helix bundle
            els.append(kit.path(f"M {fmt(cx + sgn * 10)} {fmt(ves_cy + ves_r - 1)} Q {fmt(cx + sgn * 16)} {fmt(y_zip - 2)} {fmt(cx + sgn * 36)} {fmt(y_zip - 2)}", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
            els.append(kit.path(f"M {fmt(cx + sgn * 10)} {fmt(y_pm - 5)} Q {fmt(cx + sgn * 16)} {fmt(y_zip + 2)} {fmt(cx + sgn * 36)} {fmt(y_zip + 2)}", fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
            els.extend(coiled_coil_stalk(cx + sgn * 17.0, y_zip, cx + sgn * 40.0, y_zip, 2.8, 2.6, p2 if sgn < 0 else p3, sw=1.25))
        # Synaptotagmin C2A/C2B Ca2+ sensor (or Munc18/Complexin clamp) nestled at zipper interface
        els.append(kit.circle(cx, y_zip, 4.4, fill=p3["base"], stroke=p3["stroke"], sw=1.15, role="contour"))
        if mode == "ca2_triggered":
            els.append(batch_circles([(cx - 6.5, y_zip + 5.0, 2.0), (cx + 6.5, y_zip + 5.0, 2.0)], fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_llps_nucleation": render_01_llps_nucleation,
    "02_llps_fusion_coalescence": render_02_llps_fusion_coalescence,
    "03_llps_wetting": render_03_llps_wetting,
    "04_llps_multiphase_nucleolus": render_04_llps_multiphase_nucleolus,
    "05_llps_gel_amyloid_aging": render_05_llps_gel_amyloid_aging,
    "06_llps_rnp_granules": render_06_llps_rnp_granules,
    "07_llps_phase_diagram": render_07_llps_phase_diagram,
    "08_npc_top_octagonal": render_08_npc_top_octagonal,
    "09_npc_side_basket": render_09_npc_side_basket,
    "10_ran_gtp_transport": render_10_ran_gtp_transport,
    "11_rough_er_sheets": render_11_rough_er_sheets,
    "12_smooth_er_tubules": render_12_smooth_er_tubules,
    "13_sec61_translocon": render_13_sec61_translocon,
    "14_er_mito_mam": render_14_er_mito_mam,
    "15_er_pm_junction": render_15_er_pm_junction,
    "16_golgi_cisternae": render_16_golgi_cisternae,
    "17_copi_copii_vesicles": render_17_copi_copii_vesicles,
    "18_clathrin_pit_vesicle": render_18_clathrin_pit_vesicle,
    "19_dynamin_scission": render_19_dynamin_scission,
    "20_caveolae_macropinocytosis": render_20_caveolae_macropinocytosis,
    "21_endosome_sorting": render_21_endosome_sorting,
    "22_mvb_escrt_budding": render_22_mvb_escrt_budding,
    "23_lysosome_vatpase": render_23_lysosome_vatpase,
    "24_lysosome_mtorc1_tfeb": render_24_lysosome_mtorc1_tfeb,
    "25_peroxisome_beta_ox": render_25_peroxisome_beta_ox,
    "26_lipid_droplet_budding": render_26_lipid_droplet_budding,
    "27_centriole_9triplet": render_27_centriole_9triplet,
    "28_centrosome_pcm_gturc": render_28_centrosome_pcm_gturc,
    "29_mitotic_spindle": render_29_mitotic_spindle,
    "30_cohesin_chromatid_sep": render_30_cohesin_chromatid_sep,
    "31_primary_cilium": render_31_primary_cilium,
    "32_motile_axoneme_9plus2": render_32_motile_axoneme_9plus2,
    "33_ift_trains": render_33_ift_trains,
    "34_mt_dynamic_instability": render_34_mt_dynamic_instability,
    "35_actin_arp23_branching": render_35_actin_arp23_branching,
    "36_formin_filopodia_stress": render_36_formin_filopodia_stress,
    "37_kinesin1_motor": render_37_kinesin1_motor,
    "38_dynein_dynactin_motor": render_38_dynein_dynactin_motor,
    "39_myosin_motors": render_39_myosin_motors,
    "40_intermediate_filaments": render_40_intermediate_filaments,
    "41_focal_adhesion_clutch": render_41_focal_adhesion_clutch,
    "42_snare_fusion_zipper": render_42_snare_fusion_zipper,
}


# ---------------------------------------------------------------------------
# Curated 1,000-Icon Catalog Across All 42 Archetypes (34 x 24 + 8 x 23 = 1000)
# ---------------------------------------------------------------------------

def _mk_entries(
    rows: Sequence[Tuple[str, str, Dict[str, Any]]],
    base_tags: Sequence[str],
    category: str,
    collection: str,
    ontology: Sequence[str],
    renderer: str,
    pal_offset: int = 0,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i, (slug, title, cfg) in enumerate(rows):
        pal = cfg.get("palette") or PALETTE_CYCLE[(i + pal_offset) % len(PALETTE_CYCLE)]
        extra_tags = list(cfg.get("tags", ()))
        cat = cfg.get("category") or category
        out.append({
            "id": PREFIX + slug,
            "title": title,
            "category": cat,
            "collection": collection,
            "palette": pal,
            "tags": list(dict.fromkeys([*base_tags, *extra_tags])),
            "ontology": list(ontology),
            "renderer": renderer,
            "idx": i,
            "cfg": dict(cfg),
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 01. LLPS Droplet Nucleation & Sticker-Spacer Clustering (24 icons)
    items.extend(_mk_entries([
        ("llps_droplet_nucleation_seed", "LLPS Biomolecular Condensate Nucleation Seed", {"mode": "nucleation", "r_main": 16.5}),
        ("llps_critical_nucleus_growth", "Supersaturated Critical Condensate Nucleus", {"mode": "nucleation", "r_main": 19.0}),
        ("llps_fus_idp_condensate", "FUS Low-Complexity Domain Phase Condensate", {"mode": "nucleation", "r_main": 21.5}),
        ("llps_ddx4_helicase_droplet", "DDX4 RNA-Helicase Electrostatic Droplet", {"mode": "nucleation", "r_main": 18.2}),
        ("llps_laf1_rgg_condensate", "LAF-1 RGG-Domain Cation-Pi Condensate", {"mode": "nucleation", "r_main": 20.4}),
        ("llps_npm1_pentamer_nucleation", "NPM1 Pentameric Ribosomal Condensate Seed", {"mode": "nucleation", "r_main": 22.8}),
        ("llps_hp1_heterochromatin_drop", "HP1-Alpha Heterochromatin Phase Droplet", {"mode": "nucleation", "r_main": 17.6}),
        ("llps_sh3_prm_multivalent", "SH3-PRM Multivalent Modular Condensate", {"mode": "nucleation", "r_main": 23.4}),
        ("llps_ostwald_ripening_early", "Ostwald Ripening Early Droplet Coarsening", {"mode": "ostwald", "n_drop": 3, "r_main": 18.0}),
        ("llps_ostwald_ripening_late", "Ostwald Ripening Dominant Condensate Growth", {"mode": "ostwald", "n_drop": 2, "r_main": 22.0}),
        ("llps_capillary_evaporation", "Diffusive Evaporation of Subcritical Droplets", {"mode": "ostwald", "n_drop": 3, "r_main": 20.5}),
        ("llps_chemically_active_drop", "ATP-Driven Active Droplet Size Control", {"mode": "ostwald", "n_drop": 2, "r_main": 19.5}),
        ("llps_chromatin_pinned_ostwald", "Chromatin-Constrained Ostwald Coarsening", {"mode": "ostwald", "n_drop": 3, "r_main": 21.2}),
        ("llps_elastic_arrested_ripen", "Elastic Network Arrested Condensate Ripening", {"mode": "ostwald", "n_drop": 2, "r_main": 23.0}),
        ("llps_metabolic_enzyme_coarsen", "Metabolic Enzyme Condensate Coarsening", {"mode": "ostwald", "n_drop": 3, "r_main": 17.4}),
        ("llps_cgas_dna_nucleation", "cGAS-dsDNA Innate Immune Condensate Seed", {"mode": "ostwald", "n_drop": 2, "r_main": 21.8}),
        ("llps_sticker_spacer_network", "Sticker-and-Spacer Percolating IDP Network", {"mode": "sticker_spacer"}),
        ("llps_scaffold_client_partition", "Scaffold-Client Condensate Partitioning", {"mode": "sticker_spacer"}),
        ("llps_aromatic_pi_stack_cluster", "Tyrosine-Arginine Pi-Stacking IDP Cluster", {"mode": "sticker_spacer"}),
        ("llps_coiled_coil_valency_hub", "Oligomeric Coiled-Coil Valency Hub", {"mode": "sticker_spacer"}),
        ("llps_poly_sumo_sim_condensate", "Poly-SUMO and Poly-SIM Nuclear Condensate", {"mode": "sticker_spacer"}),
        ("llps_phosphorylation_dissolve", "Phosphorylation-Regulated Condensate Cluster", {"mode": "sticker_spacer"}),
        ("llps_rna_buffered_condensate", "RNA-Buffered Electrostatic Coacervate Mesh", {"mode": "sticker_spacer"}),
        ("llps_pyrenoid_rubisco_cluster", "Rubisco-EPYC1 Pyrenoid Linker Condensate", {"mode": "sticker_spacer"}),
    ], ["LLPS", "phase separation", "condensate", "nucleation", "IDP"], "organelles", "Phase Separation & Biomolecular Condensates", ["GO:0035770"], "01_llps_nucleation", 0))

    # 02. Condensate Droplet Fusion, Coalescence & Capillary Neck Relaxation (24 icons)
    items.extend(_mk_entries([
        ("llps_fusion_initial_contact", "Condensate Droplet Initial Capillary Contact", {"mode": "coalescence", "neck": 5.5, "sep": 35.0}),
        ("llps_fusion_neck_widening", "Liquid Condensate Capillary Neck Widening", {"mode": "coalescence", "neck": 9.5, "sep": 31.0}),
        ("llps_fusion_viscocapillary", "Viscocapillary Condensate Coalescence Bridge", {"mode": "coalescence", "neck": 13.0, "sep": 27.0}),
        ("llps_fusion_peanut_relax", "Elongated Peanut Condensate Surface Relaxation", {"mode": "coalescence", "neck": 16.0, "sep": 23.0}),
        ("llps_fusion_asymmetric_merge", "Asymmetric Large-Small Condensate Coalescence", {"mode": "coalescence", "r1": 22.5, "r2": 14.5, "neck": 8.5}),
        ("llps_fusion_homotypic_mixing", "Homotypic Condensate Diffusive Mixing Bridge", {"mode": "coalescence", "neck": 11.0, "sep": 29.0}),
        ("llps_fusion_heterotypic_blend", "Heterotypic Condensate Dual-Client Coalescence", {"mode": "coalescence", "neck": 12.2, "sep": 28.0}),
        ("llps_fusion_surface_tension", "Interfacial Tension Driven Spherical Rounding", {"mode": "coalescence", "neck": 14.8, "sep": 25.0}),
        ("llps_fusion_nucleolar_merge", "Post-Mitotic Nucleolar Precursor Droplet Fusion", {"mode": "coalescence", "r1": 21.0, "r2": 19.5, "neck": 10.2}),
        ("llps_fusion_stress_granule", "Cytoplasmic Stress Granule Liquid Fusion", {"mode": "coalescence", "r1": 19.5, "r2": 17.5, "neck": 8.8}),
        ("llps_triple_droplet_merge", "Three-Droplet Simultaneous Condensate Merge", {"mode": "triple_merge"}),
        ("llps_triple_cajal_coalesce", "Tri-Cluster Nuclear Body Coalescence", {"mode": "triple_merge"}),
        ("llps_triple_synaptic_cluster", "Synapsin Vesicle-Condensate Triple Merge", {"mode": "triple_merge"}),
        ("llps_triple_pml_body_merge", "PML Nuclear Body Multi-Droplet Fusion", {"mode": "triple_merge"}),
        ("llps_triple_germ_granule", "Germ Granule Multi-Condensate Coalescence", {"mode": "triple_merge"}),
        ("llps_triple_pbody_sg_docking", "P-Body and Stress Granule Tri-Phase Docking", {"mode": "triple_merge"}),
        ("llps_droplet_fission_pinch", "Active Enzymatic Condensate Droplet Fission", {"mode": "fission", "sep": 32.0}),
        ("llps_shear_induced_split", "Cytoplasmic Flow Shear Condensate Splitting", {"mode": "fission", "sep": 35.0}),
        ("llps_er_mediated_fission", "ER-Tubule Mediated RNP Granule Fission", {"mode": "fission", "sep": 30.0}),
        ("llps_motor_driven_split", "Cytoskeletal Motor Driven Condensate Split", {"mode": "fission", "sep": 34.0}),
        ("llps_mitotic_condensate_div", "Mitotic Phosphorylation Condensate Division", {"mode": "fission", "sep": 29.0}),
        ("llps_chemical_fuel_fission", "Non-Equilibrium Chemical Fuel Droplet Division", {"mode": "fission", "sep": 33.0}),
        ("llps_centrosome_pcm_split", "Centrosome PCM Condensate Bipolar Splitting", {"mode": "fission", "sep": 31.0}),
        ("llps_daughter_condensate_sep", "Symmetric Daughter Condensate Separation", {"mode": "fission", "sep": 36.0}),
    ], ["LLPS", "droplet fusion", "coalescence", "capillary neck", "surface tension"], "organelles", "Phase Separation & Biomolecular Condensates", ["GO:0035770"], "02_llps_fusion_coalescence", 1))

    # 03. Condensate Surface Wetting on Membranes & Chromatin (24 icons)
    items.extend(_mk_entries([
        ("llps_wetting_high_contact", "Dewetting High-Contact-Angle Membrane Droplet", {"mode": "partial", "theta_deg": 128.0, "cap_w": 18.0}),
        ("llps_wetting_neutral_90deg", "Hemispherical 90-Degree Membrane Wetting", {"mode": "partial", "theta_deg": 90.0, "cap_w": 24.0}),
        ("llps_wetting_partial_acute", "Partial Acute-Angle Membrane Wetting Cap", {"mode": "partial", "theta_deg": 62.0, "cap_w": 28.0}),
        ("llps_wetting_complete_film", "Complete Wetting Thin Prewetting Protein Film", {"mode": "partial", "theta_deg": 34.0, "cap_w": 36.0}),
        ("llps_wetting_tcr_lat_cluster", "T-Cell LAT Signaling Condensate PM Wetting", {"mode": "partial", "theta_deg": 52.0, "cap_w": 31.0}),
        ("llps_wetting_zo1_tight_junc", "ZO-1 Tight Junction Membrane Prewetting Belt", {"mode": "partial", "theta_deg": 44.0, "cap_w": 34.0}),
        ("llps_wetting_nephrin_nck", "Nephrin-Nck-N-WASP Podocyte Membrane Wetting", {"mode": "partial", "theta_deg": 68.0, "cap_w": 27.0}),
        ("llps_wetting_psd95_synapse", "Postsynaptic Density PSD-95 Membrane Wetting", {"mode": "partial", "theta_deg": 48.0, "cap_w": 32.0}),
        ("llps_wetting_autophagosome", "Atg1-Complex Pre-Autophagosomal Wetting Cap", {"mode": "partial", "theta_deg": 78.0, "cap_w": 25.0}),
        ("llps_wetting_er_exit_sec16", "Sec16-TANGO1 ER-Exit-Site Wetting Droplet", {"mode": "partial", "theta_deg": 84.0, "cap_w": 23.0}),
        ("llps_wetting_membrane_bend", "Capillary Membrane Bending by Wetting Droplet", {"mode": "engulf", "curve": 18.0}),
        ("llps_wetting_endocytic_invag", "Condensate-Driven Endocytic Membrane Invagination", {"mode": "engulf", "curve": 24.0}),
        ("llps_wetting_autophagy_engulf", "Selective Autophagy Piecemeal Droplet Engulfment", {"mode": "engulf", "curve": 28.0}),
        ("llps_wetting_vacuole_cup", "Vacuolar Membrane Cup Wetting Condensate", {"mode": "engulf", "curve": 22.0}),
        ("llps_wetting_lysosome_tether", "Lysosomal ANXA11 RNP Granule Membrane Wetting", {"mode": "engulf", "curve": 15.0}),
        ("llps_wetting_guv_inward_bud", "GUV Membrane Inward Budding by Wetting Phase", {"mode": "engulf", "curve": 26.0}),
        ("llps_wetting_chromatin_hp1", "HP1 Condensate Wetting Chromatin Fiber", {"mode": "chromatin_wetting"}),
        ("llps_wetting_klf4_dna_prewet", "KLF4 Transcription Factor DNA Prewetting", {"mode": "chromatin_wetting"}),
        ("llps_wetting_foxa1_co_cond", "Pioneer Factor DNA Co-Condensation Wetting", {"mode": "chromatin_wetting"}),
        ("llps_wetting_telomere_cap", "Shelterin Telomeric Chromatin Wetting Cap", {"mode": "chromatin_wetting"}),
        ("llps_wetting_centromere_cpc", "Chromosomal Passenger Complex Wetting Fiber", {"mode": "chromatin_wetting"}),
        ("llps_wetting_polycomb_body", "Polycomb CBX2 H3K27me3 Chromatin Wetting", {"mode": "chromatin_wetting"}),
        ("llps_wetting_superenhancer", "BRD4-MED1 Super-Enhancer Chromatin Wetting", {"mode": "chromatin_wetting"}),
        ("llps_wetting_53bp1_dna_break", "53BP1 DNA-Damage Chromatin Repair Wetting", {"mode": "chromatin_wetting"}),
    ], ["LLPS", "wetting", "contact angle", "membrane bending", "prewetting"], "receptors-membranes", "Phase Separation & Biomolecular Condensates", ["GO:0035770", "GO:0005886"], "03_llps_wetting", 2))

    # 04. Core-Shell Multiphase Condensate & Tripartite Nucleolus (24 icons)
    items.extend(_mk_entries([
        ("llps_nucleolus_fc_dfc_gc", "Tripartite Nucleolus FC-DFC-GC Nested Phases", {"mode": "tripartite", "n_fc": 3}),
        ("llps_nucleolus_single_fc", "Minimal Single-FC Tripartite Nucleolus", {"mode": "tripartite", "n_fc": 1}),
        ("llps_nucleolus_dual_fc_ring", "Dual-Core Fibrillar Center Nucleolar Droplet", {"mode": "tripartite", "n_fc": 2}),
        ("llps_nucleolus_quad_fc_active", "High-Transcription Multi-FC Active Nucleolus", {"mode": "tripartite", "n_fc": 4}),
        ("llps_nucleolus_npm1_fib1", "NPM1 Granular & Fibrillarin DFC Shell Model", {"mode": "tripartite", "n_fc": 3}),
        ("llps_nucleolus_pol1_rdna", "RNA Pol I rDNA Transcription FC-DFC Border", {"mode": "tripartite", "n_fc": 2}),
        ("llps_nucleolus_paraspeckle", "NEAT1 Core-Shell Nuclear Paraspeckle", {"mode": "tripartite", "n_fc": 2}),
        ("llps_nucleolus_nuclear_speckle", "SON-SRRM2 Core-Shell Nuclear Speckle", {"mode": "tripartite", "n_fc": 3}),
        ("llps_nucleolus_stress_core", "Core-Shell Stress Granule G3BP1 Architecture", {"mode": "tripartite", "n_fc": 3}),
        ("llps_nucleolus_germ_multiphase", "Multiphase P-Granule ZNFX-1/PGL-1 Compartments", {"mode": "tripartite", "n_fc": 2}),
        ("llps_janus_partial_engulf", "Partially Engulfed Two-Phase Janus Condensate", {"mode": "janus"}),
        ("llps_janus_surface_tension", "Differential Interfacial Tension Janus Droplet", {"mode": "janus"}),
        ("llps_janus_sg_pbody_dock", "Stress Granule & P-Body Docked Janus Pair", {"mode": "janus"}),
        ("llps_janus_nucleolar_cap", "Actinomycin-D Segregated Nucleolar Cap", {"mode": "janus"}),
        ("llps_janus_cajal_histone", "Cajal Body & Histone Locus Body Docked Pair", {"mode": "janus"}),
        ("llps_janus_immiscible_idp", "Immiscible Sequence-Encoded Dual Condensate", {"mode": "janus"}),
        ("llps_janus_multilayer_lens", "Tri-Phase Interfacial Lens Condensate", {"mode": "janus"}),
        ("llps_hollow_double_emulsion", "Hollow Double-Emulsion Core-Shell Condensate", {"mode": "hollow_shell"}),
        ("llps_vacuolated_tdp43_drop", "Vacuolated Anisosome TDP-43 Shell Condensate", {"mode": "hollow_shell"}),
        ("llps_rna_protein_vesicle", "Hollow RNA-Polypeptide Coacervate Vesicle", {"mode": "hollow_shell"}),
        ("llps_pml_hollow_shell", "PML Nuclear Body Hollow Proteinaceous Shell", {"mode": "hollow_shell"}),
        ("llps_balbiani_ring_shell", "Oocyte Balbiani Body Core-Shell Matrix", {"mode": "hollow_shell"}),
        ("llps_pyrenoid_starch_sheath", "Core-Shell Pyrenoid Matrix & Starch Sheath", {"mode": "hollow_shell"}),
        ("llps_core_shell_hsp70_chaper", "Hsp70-Protected Core-Shell Condensate", {"mode": "hollow_shell"}),
    ], ["nucleolus", "core-shell", "multiphase", "FC DFC GC", "LLPS"], "organelles", "Phase Separation & Biomolecular Condensates", ["GO:0005730", "GO:0035770"], "04_llps_multiphase_nucleolus", 3))

    # 05. Condensate Gel / Amyloid Aging & Fibrillization (24 icons)
    items.extend(_mk_entries([
        ("llps_aging_fus_starburst", "FUS Condensate Starburst Amyloid Fibril Aging", {"mode": "starburst", "n_fib": 10}),
        ("llps_aging_tdp43_fibril", "TDP-43 Droplet-to-Amyloid Fibril Transition", {"mode": "starburst", "n_fib": 12}),
        ("llps_aging_tau_neurofibril", "Tau Condensate Paired-Helical Fibril Outgrowth", {"mode": "starburst", "n_fib": 9}),
        ("llps_aging_alphasyn_rim", "Alpha-Synuclein Rim-Nucleated Amyloid Sea-Urchin", {"mode": "starburst", "n_fib": 13}),
        ("llps_aging_hnrnpa1_mutant", "hnRNPA1 Disease-Mutant Accelerated Fibrillization", {"mode": "starburst", "n_fib": 11}),
        ("llps_aging_polyq_huntingtin", "Polyglutamine Huntingtin Solid Core Fibril", {"mode": "starburst", "n_fib": 14}),
        ("llps_aging_interface_nucleat", "Condensate Interface-Catalyzed Cross-Beta Seed", {"mode": "starburst", "n_fib": 8}),
        ("llps_aging_prion_like_solid", "Prion-Like Domain Irreversible Solidification", {"mode": "starburst", "n_fib": 11}),
        ("llps_gel_viscoelastic_mesh", "Percolated Viscoelastic Condensate Hydrogel", {"mode": "gel_mesh"}),
        ("llps_gel_maxwell_glass", "Maxwell Viscoelastic Glassy Aged Condensate", {"mode": "gel_mesh"}),
        ("llps_gel_frap_immobile", "Arrested Low-FRAP-Recovery Crosslinked Gel", {"mode": "gel_mesh"}),
        ("llps_gel_disulfide_oxidized", "Oxidative-Stress Disulfide-Crosslinked Gel", {"mode": "gel_mesh"}),
        ("llps_gel_balbiani_amyloid", "Physiological Reversible Amyloid Balbiani Gel", {"mode": "gel_mesh"}),
        ("llps_gel_fg_nup_hydrogel", "FG-Repeat Hydrogel Selective Sieve Meshwork", {"mode": "gel_mesh"}),
        ("llps_gel_centrosome_matrix", "Aged Pericentriolar Gel-Like Condensate Matrix", {"mode": "gel_mesh"}),
        ("llps_gel_rna_entangled_glass", "RNA-Entangled Non-Ergodic Condensate Glass", {"mode": "gel_mesh"}),
        ("llps_maturation_3stage_path", "Liquid-to-Gel-to-Fibril Three-Stage Maturation", {"mode": "aging_timeline"}),
        ("llps_maturation_als_ftd", "ALS/FTD Pathological Condensate Solidification", {"mode": "aging_timeline"}),
        ("llps_maturation_hsp104_rev", "Chaperone-Modulated Condensate Aging Path", {"mode": "aging_timeline"}),
        ("llps_maturation_atp_hydrot", "ATP Hydrotrope Preventing Condensate Aging", {"mode": "aging_timeline"}),
        ("llps_maturation_karyopherin", "Kap-Beta2 Chaperone Disaggregation Pathway", {"mode": "aging_timeline"}),
        ("llps_maturation_viscosity", "Time-Dependent Condensate Viscosity Hardening", {"mode": "aging_timeline"}),
        ("llps_maturation_crossbeta", "Reversible LARKS to Irreversible Cross-Beta", {"mode": "aging_timeline"}),
        ("llps_maturation_shear_fibril", "Shear-Accelerated Droplet-to-Fiber Maturation", {"mode": "aging_timeline"}),
    ], ["amyloid", "hydrogel", "condensate aging", "fibrillization", "FUS TDP-43"], "proteins-molecules", "Phase Separation & Biomolecular Condensates", ["GO:0035770"], "05_llps_gel_amyloid_aging", 4))

    # 06. Ribonucleoprotein Condensates: Stress Granules, P-Bodies & Transcriptional Hubs (24 icons)
    items.extend(_mk_entries([
        ("rnp_stress_granule_g3bp1", "G3BP1-Nucleated Cytoplasmic Stress Granule", {"mode": "stress_granule"}),
        ("rnp_stress_granule_tia1", "TIA-1/TIAR Prion-Like Stress Granule Assembly", {"mode": "stress_granule"}),
        ("rnp_stress_granule_48s", "Stalled 48S Pre-Initiation Stress Granule", {"mode": "stress_granule"}),
        ("rnp_stress_granule_arsenite", "Oxidative eIF2-Alpha Phosphorylation Granule", {"mode": "stress_granule"}),
        ("rnp_stress_granule_heatshock", "Heat-Shock Ribonucleoprotein Translation Arrest", {"mode": "stress_granule"}),
        ("rnp_stress_granule_caprin1", "Caprin1-USP10 Competing Stress Granule Switch", {"mode": "stress_granule"}),
        ("rnp_stress_granule_viral_ev", "Antiviral PKR-Induced Cytoplasmic RNP Granule", {"mode": "stress_granule"}),
        ("rnp_neuronal_transport_gran", "Neuronal Dendritic mRNA Transport RNP Granule", {"mode": "stress_granule"}),
        ("rnp_pbody_dcp1_dcp2_decay", "Processing Body DCP1/2 mRNA Decapping Hub", {"mode": "p_body"}),
        ("rnp_pbody_xrn1_exonuclease", "P-Body XRN1 5'-to-3' Exonucleolytic Decay", {"mode": "p_body"}),
        ("rnp_pbody_ddx6_lsm14a", "DDX6-LSM14A-EDC3 P-Body Condensation Core", {"mode": "p_body"}),
        ("rnp_pbody_ago2_mirna_risc", "Ago2-GW182 miRNA Silencing P-Body Granule", {"mode": "p_body"}),
        ("rnp_pbody_ccr4_not_deadenyl", "CCR4-NOT Deadenylation-Coupled P-Body", {"mode": "p_body"}),
        ("rnp_pbody_storage_release", "Reversible mRNA Storage & Polysome Release", {"mode": "p_body"}),
        ("rnp_pbody_nmd_upf1_granule", "UPF1 Nonsense-Mediated Decay RNP Granule", {"mode": "p_body"}),
        ("rnp_pbody_germ_nuage", "Perinuclear piRNA Nuage RNP Granule", {"mode": "p_body"}),
        ("rnp_transcriptional_pol2_hub", "RNA Pol II CTD Transcriptional Condensate Hub", {"mode": "transcriptional_hub"}),
        ("rnp_super_enhancer_med1", "Mediator MED1-BRD4 Super-Enhancer Condensate", {"mode": "transcriptional_hub"}),
        ("rnp_splicing_speckle_ctd", "Phospho-CTD Pol II Splicing Speckle Coupling", {"mode": "transcriptional_hub"}),
        ("rnp_elongation_ptefb_hub", "P-TEFb / Cyclin T1 Elongation Condensate", {"mode": "transcriptional_hub"}),
        ("rnp_histone_locus_body", "NPAT Histone Locus Body Transcriptional Hub", {"mode": "transcriptional_hub"}),
        ("rnp_cajal_body_snrnps", "Coilin Cajal Body snRNP Assembly Condensate", {"mode": "transcriptional_hub"}),
        ("rnp_xist_barr_condensate", "Xist lncRNA-SPEN Inactive-X Condensate Hub", {"mode": "transcriptional_hub"}),
        ("rnp_yap_taz_tead_condensate", "YAP/TAZ Mechanosensitive Transcription Hub", {"mode": "transcriptional_hub"}),
    ], ["stress granule", "P-body", "RNP granule", "mRNA", "transcriptional condensate"], "organelles", "Phase Separation & Biomolecular Condensates", ["GO:0010494", "GO:0000932", "GO:0035770"], "06_llps_rnp_granules", 5))

    # 07. Phase-Diagram Binodal & Spinodal Curves (24 icons)
    items.extend(_mk_entries([
        ("phase_diag_ucst_binodal", "UCST Binodal & Spinodal Phase Diagram", {"mode": "ucst"}),
        ("phase_diag_flory_huggins", "Flory-Huggins Polymer Coexistence Phase Curve", {"mode": "ucst"}),
        ("phase_diag_tie_line_lever", "Coexistence Tie-Line & Lever-Rule Partitioning", {"mode": "ucst"}),
        ("phase_diag_nucleation_zone", "Metastable Binodal-Spinodal Nucleation Zone", {"mode": "ucst"}),
        ("phase_diag_spinodal_decomp", "Unstable Spinodal Decomposition Interior Zone", {"mode": "ucst"}),
        ("phase_diag_valency_shift", "Higher-Valency Expanded Two-Phase Dome", {"mode": "ucst"}),
        ("phase_diag_salt_screening", "Ionic-Strength Electrostatic Phase Boundary", {"mode": "ucst"}),
        ("phase_diag_crowding_peg", "Macromolecular Crowding Shifted Binodal Curve", {"mode": "ucst"}),
        ("phase_diag_critical_opalesc", "Critical Point Scaling Fluctuation Diagram", {"mode": "ucst"}),
        ("phase_diag_percolation_gel", "Phase Separation Coupled to Percolation Curve", {"mode": "ucst"}),
        ("phase_diag_lcst_inverted", "LCST Inverted-Dome Entropy-Driven Phase Curve", {"mode": "lcst"}),
        ("phase_diag_lcst_elastin", "Elastin-Like Polypeptide LCST Phase Diagram", {"mode": "lcst"}),
        ("phase_diag_lcst_pab1_heat", "Pab1 Heat-Shock LCST Demixing Phase Curve", {"mode": "lcst"}),
        ("phase_diag_lcst_hydrophobic", "Hydrophobic Desolvation LCST Spinodal Curve", {"mode": "lcst"}),
        ("phase_diag_lcst_tie_line", "LCST High-Temperature Coexistence Tie Line", {"mode": "lcst"}),
        ("phase_diag_lcst_pressure", "Hydrostatic-Pressure LCST Phase Boundary", {"mode": "lcst"}),
        ("phase_diag_reentrant_rna", "RNA-Driven Reentrant Closed-Loop Phase Diagram", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_reentrant_salt", "High-Salt Reentrant Hydrophobic Phase Loop", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_charge_inversion", "Electrostatic Charge-Inversion Reentrant Loop", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_atp_reentrant", "ATP Concentration Reentrant Dissolution Loop", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_heterotypic_2d", "Two-Component Scaffold-Client Closed Phase Loop", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_ph_window_loop", "pH-Window Closed-Loop Coacervation Diagram", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_ptm_window_loop", "PTM Stoichiometry Reentrant Phase Window", {"mode": "reentrant_closed_loop"}),
        ("phase_diag_magic_number", "Magic-Number Stoichiometry Phase Suppression", {"mode": "reentrant_closed_loop"}),
    ], ["phase diagram", "binodal", "spinodal", "UCST", "LCST", "tie line"], "signaling-arrows", "Phase Separation & Biomolecular Condensates", ["SBO:0000374"], "07_llps_phase_diagram", 0))

    # 08. Nuclear Pore Complex (NPC) 8-Fold Rotational Top-Down Ring (24 icons)
    items.extend(_mk_entries([
        ("npc_top_8fold_cytoplasmic", "Nuclear Pore Complex 8-Fold Cytoplasmic Ring", {"mode": "cytoplasmic_face"}),
        ("npc_top_y_complex_octamer", "NPC Nup107-160 Y-Complex Octagonal Ring", {"mode": "cytoplasmic_face"}),
        ("npc_top_nup358_filaments", "Nup358/RanBP2 Cytoplasmic Filament Octamer", {"mode": "cytoplasmic_face"}),
        ("npc_top_nup214_mrna_dock", "Nup214-DDX19 mRNA-Export Cytoplasmic Ring", {"mode": "cytoplasmic_face"}),
        ("npc_top_fg_hydrogel_mesh", "Central FG-Nucleoporin Hydrogel Sieve Mesh", {"mode": "cytoplasmic_face"}),
        ("npc_top_inner_ring_nup93", "NPC Inner-Ring Nup93/Nup205 Scaffold Octamer", {"mode": "cytoplasmic_face"}),
        ("npc_top_transmem_pom121", "POM121-Ndc1-gp210 Luminal Anchor Ring", {"mode": "cytoplasmic_face"}),
        ("npc_top_dilated_mechano", "Mechanically Dilated High-Tension NPC Ring", {"mode": "cytoplasmic_face", "r_outer": 43.0}),
        ("npc_top_constricted_stress", "Energy-Depleted Constricted Nuclear Pore Ring", {"mode": "cytoplasmic_face", "r_outer": 37.5}),
        ("npc_top_cargo_importin_beta", "Importin-Beta Cargo Transiting FG-Mesh Pore", {"mode": "cargo_transit"}),
        ("npc_top_cargo_mrnp_export", "Large mRNP Particle Transiting Central Channel", {"mode": "cargo_transit"}),
        ("npc_top_cargo_60s_ribosome", "Pre-60S Ribosomal Subunit NPC Export Transit", {"mode": "cargo_transit"}),
        ("npc_top_cargo_hiv_capsid", "Viral Capsid Intact Nuclear Pore Docking", {"mode": "cargo_transit"}),
        ("npc_top_cargo_snurportin", "Snurportin-1 U-snRNP Nuclear Pore Transit", {"mode": "cargo_transit"}),
        ("npc_top_cargo_yap_mechano", "YAP Mechanosensitive Dilated Pore Transit", {"mode": "cargo_transit"}),
        ("npc_top_cargo_passive_40kd", "Passive Diffusion Size-Exclusion Channel Limit", {"mode": "cargo_transit"}),
        ("npc_top_nuclear_basket_tpr", "Nuclear Face Tpr/Nup153 Octagonal Basket Ring", {"mode": "nuclear_basket_view"}),
        ("npc_top_nuclear_ring_nup50", "Nuclear Ring Nup50-Nup153 Release Scaffold", {"mode": "nuclear_basket_view"}),
        ("npc_top_trexl_mrna_gate", "TREX-2 Nuclear Basket mRNA Gating Complex", {"mode": "nuclear_basket_view"}),
        ("npc_top_heterochrom_excl", "NPC Nuclear Basket Euchromatin Exclusion Zone", {"mode": "nuclear_basket_view"}),
        ("npc_top_ulp1_sumo_basket", "SENP1/Ulp1 Desumoylase Nuclear Basket Ring", {"mode": "nuclear_basket_view"}),
        ("npc_top_postmitotic_seed", "Post-Mitotic ELYS-Seeded NPC Ring Assembly", {"mode": "nuclear_basket_view"}),
        ("npc_top_interphase_insert", "Interphase Inside-Out NPC Biogenesis Ring", {"mode": "nuclear_basket_view"}),
        ("npc_top_aging_leaky_pore", "Aged Oxidized Deteriorated FG-Barrier Pore", {"mode": "nuclear_basket_view"}),
    ], ["nuclear pore", "NPC", "8-fold symmetry", "FG-Nup", "nucleoporin"], "organelles", "Nuclear Transport & ER Architecture", ["GO:0005643", "GO:0005634"], "08_npc_top_octagonal", 1))

    # 09. Nuclear Pore Complex Cross-Section (Cytoplasmic Filaments, FG-Mesh & Nuclear Basket) (24 icons)
    items.extend(_mk_entries([
        ("npc_side_full_architecture", "Nuclear Pore Complex Cross-Section & Basket", {"mode": "standard", "pore_hw": 14.5}),
        ("npc_side_onm_inm_fusion", "Fused ONM-INM Pore Membrane Curvature", {"mode": "standard", "pore_hw": 16.0}),
        ("npc_side_fg_brush_sieve", "Central FG-Nup Polymer Brush & Sieve Mesh", {"mode": "standard", "pore_hw": 15.2}),
        ("npc_side_nuclear_basket_tpr", "Tpr Coiled-Coil Nuclear Basket & Distal Ring", {"mode": "standard", "pore_hw": 13.8}),
        ("npc_side_cyto_filaments", "Flexible Nup358 Cytoplasmic Filament Array", {"mode": "standard", "pore_hw": 17.0}),
        ("npc_side_scaffold_3ring", "Cytoplasmic, Inner & Nuclear 3-Ring Scaffold", {"mode": "standard", "pore_hw": 14.8}),
        ("npc_side_dilated_channel", "Tension-Dilated Wide-Lumen NPC Cross-Section", {"mode": "standard", "pore_hw": 18.2}),
        ("npc_side_constricted_state", "Hypotonic Constricted Narrow NPC Cross-Section", {"mode": "standard", "pore_hw": 12.2}),
        ("npc_side_nls_cargo_import", "NLS-Cargo Active Nuclear Import Through NPC", {"mode": "import", "pore_hw": 15.0}),
        ("npc_side_imp_alpha_beta", "Importin-Alpha/Beta Complex Crossing FG-Mesh", {"mode": "import", "pore_hw": 16.2}),
        ("npc_side_transportin_pynls", "Transportin-1 PY-NLS Cargo Nuclear Import", {"mode": "import", "pore_hw": 14.2}),
        ("npc_side_histone_import", "Core Histone H3/H4 Importin-4 Nuclear Entry", {"mode": "import", "pore_hw": 15.6}),
        ("npc_side_stat_nfkb_import", "Signal-Activated NF-kB/STAT Nuclear Import", {"mode": "import", "pore_hw": 16.8}),
        ("npc_side_inm_protein_diff", "Inner Nuclear Membrane Protein Lateral Import", {"mode": "import", "pore_hw": 13.6}),
        ("npc_side_lamin_import", "Nuclear Lamin A/C Importin-Alpha Entry", {"mode": "import", "pore_hw": 14.6}),
        ("npc_side_viral_dna_import", "Viral Nucleoprotein Complex Nuclear Entry", {"mode": "import", "pore_hw": 17.4}),
        ("npc_side_crm1_nes_export", "CRM1/XPO1 NES-Cargo Nuclear Export Through NPC", {"mode": "export", "pore_hw": 15.4}),
        ("npc_side_nxf1_mrna_export", "NXF1-NXT1 Bulk mRNA Export via Nuclear Basket", {"mode": "export", "pore_hw": 16.4}),
        ("npc_side_exportin5_mirna", "Exportin-5 Pre-miRNA Hairpin Nuclear Export", {"mode": "export", "pore_hw": 14.0}),
        ("npc_side_exportin_t_trna", "Exportin-t Mature tRNA Nuclear Pore Export", {"mode": "export", "pore_hw": 14.8}),
        ("npc_side_pre40s_export", "Pre-40S Small Ribosomal Subunit NPC Export", {"mode": "export", "pore_hw": 17.2}),
        ("npc_side_pre60s_nmd3_export", "Pre-60S NMD3-CRM1 Ribosomal Subunit Export", {"mode": "export", "pore_hw": 17.8}),
        ("npc_side_ddx19_remodeling", "Cytoplasmic DDX19B mRNP Unidirectional Release", {"mode": "export", "pore_hw": 15.8}),
        ("npc_side_cas_imp_recycle", "CAS/CSE1L Importin-Alpha Nuclear Recycling", {"mode": "export", "pore_hw": 13.4}),
    ], ["nuclear pore", "nuclear basket", "FG-mesh", "cytoplasmic filaments", "nuclear envelope"], "organelles", "Nuclear Transport & ER Architecture", ["GO:0005643", "GO:0005635"], "09_npc_side_basket", 2))

    # 10. Ran-GTP / Ran-GDP Nucleocytoplasmic Import & Export Cycle (24 icons)
    items.extend(_mk_entries([
        ("ran_import_cycle_canonical", "Canonical Ran-GTP Driven Nuclear Import Cycle", {"mode": "import_cycle"}),
        ("ran_imp_alpha_beta_release", "RanGTP-Triggered Importin Cargo Dissociation", {"mode": "import_cycle"}),
        ("ran_rcc1_chromatin_gef", "Chromatin-Bound RCC1 Ran-GEF GDP-to-GTP Switch", {"mode": "import_cycle"}),
        ("ran_rangap1_ranbp1_hydro", "Cytoplasmic RanGAP1-RanBP1 GTP Hydrolysis", {"mode": "import_cycle"}),
        ("ran_nup358_sumo_rangap", "NPC-Docked SUMO-RanGAP1 GTPase Activation", {"mode": "import_cycle"}),
        ("ran_importin_beta_recycle", "Importin-Beta-RanGTP Cytoplasmic Return Path", {"mode": "import_cycle"}),
        ("ran_transportin1_cycle", "Transportin-1 RanGTP-Coupled Import Cycle", {"mode": "import_cycle"}),
        ("ran_nup50_cargo_displace", "Nup50-Assisted Nuclear Cargo Unloading Step", {"mode": "import_cycle"}),
        ("ran_export_cycle_crm1", "CRM1-RanGTP-NES Ternary Nuclear Export Cycle", {"mode": "export_cycle"}),
        ("ran_exportin5_mirna_cycle", "Exportin-5-RanGTP Pre-miRNA Export Cycle", {"mode": "export_cycle"}),
        ("ran_exportin_t_trna_cycle", "Exportin-t-RanGTP tRNA Export & Release Cycle", {"mode": "export_cycle"}),
        ("ran_cas_importin_a_export", "CAS-RanGTP Importin-Alpha Recycling Export", {"mode": "export_cycle"}),
        ("ran_xpo4_eif5a_export", "Exportin-4 RanGTP-Dependent Protein Export", {"mode": "export_cycle"}),
        ("ran_xpo7_broad_export", "Exportin-7 Broad-Spectrum RanGTP Export Cycle", {"mode": "export_cycle"}),
        ("ran_leptomycin_crm1_block", "Covalent CRM1 Exportin Blockade Arrest", {"mode": "export_cycle"}),
        ("ran_snurportin_crm1_exit", "Snurportin-1 CRM1-RanGTP Export Recycling", {"mode": "export_cycle"}),
        ("ran_gtp_gdp_steep_gradient", "Trans-Nuclear-Envelope RanGTP/RanGDP Gradient", {"mode": "ran_gradient"}),
        ("ran_ntf2_rangdp_import", "NTF2 Homodimer RanGDP Nuclear Re-Import", {"mode": "ran_gradient"}),
        ("ran_mitotic_spindle_grad", "Mitotic Chromatin-Centered RanGTP Cloud", {"mode": "ran_gradient"}),
        ("ran_tpx2_saf_release_grad", "RanGTP Spindle Assembly Factor TPX2 Release", {"mode": "ran_gradient"}),
        ("ran_energy_depletion_loss", "ATP/GTP Depletion Ran-Gradient Collapse", {"mode": "ran_gradient"}),
        ("ran_als_c9orf72_disrupt", "Dipeptide-Repeat Disrupted RanGTP Gradient", {"mode": "ran_gradient"}),
        ("ran_heatshock_gradient", "Stress-Induced Ran Nuclear-to-Cytoplasm Shift", {"mode": "ran_gradient"}),
        ("ran_bidirectional_flux", "Coupled Bidirectional Karyopherin-Ran Flux", {"mode": "ran_gradient"}),
    ], ["Ran-GTP", "Ran-GDP", "importin", "exportin", "RCC1", "RanGAP1"], "signaling-arrows", "Nuclear Transport & ER Architecture", ["GO:0006913", "GO:0005643"], "10_ran_gtp_transport", 3))

    # 11. Rough ER Cisternal Sheets & 80S Ribosome Arrays (24 icons)
    items.extend(_mk_entries([
        ("rer_parallel_sheet_stack", "Rough ER Parallel Stacked Cisternal Sheets", {"mode": "parallel_sheets", "n_sheets": 4, "bow": 7.0}),
        ("rer_dense_secretory_5stack", "Pancreatic Acinar Dense 5-Sheet Rough ER", {"mode": "parallel_sheets", "n_sheets": 5, "bow": 6.0}),
        ("rer_plasma_cell_ig_sheets", "Plasma Cell Antibody-Secreting Rough ER", {"mode": "parallel_sheets", "n_sheets": 5, "bow": 9.0}),
        ("rer_climp63_luminal_spacer", "CLIMP-63 Coiled-Coil ER Sheet Spacer Bridge", {"mode": "parallel_sheets", "n_sheets": 4, "bow": 5.5}),
        ("rer_ktn1_rrbp1_sheet_anchor", "Kinectin/p180 Ribosome-Anchored ER Sheets", {"mode": "parallel_sheets", "n_sheets": 4, "bow": 8.5}),
        ("rer_perinuclear_outer_cont", "Perinuclear Rough ER Continuous With ONM", {"mode": "parallel_sheets", "n_sheets": 4, "bow": 11.0}),
        ("rer_curved_whorl_lamellae", "Concentric Bowed Rough ER Cisternal Stack", {"mode": "parallel_sheets", "n_sheets": 5, "bow": 12.0}),
        ("rer_polysome_spiral_sheet", "Membrane-Bound Polysome Rough ER Cisternae", {"mode": "parallel_sheets", "n_sheets": 4, "bow": 7.8}),
        ("rer_terasaki_helical_ramp", "Helicoidal Terasaki Parking-Garage ER Ramp", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_right_handed", "Right-Handed Helicoidal ER Sheet Junction", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_left_handed", "Left-Handed Helicoidal ER Sheet Junction", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_compact_pack", "High-Density Packing Terasaki ER Stack", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_luminal_flow", "Continuous Luminal Diffusion Terasaki Ramp", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_hepatocyte", "Hepatocyte Secretory Terasaki ER Lamellae", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_neuron_nissl", "Neuronal Nissl Body Rough ER Sheet Stack", {"mode": "terasaki_ramp"}),
        ("rer_terasaki_fenestrated", "Fenestrated Sheet-to-Ramp ER Transition", {"mode": "terasaki_ramp"}),
        ("rer_er_stress_dilated", "ER-Stress Dilated Cisternae With Unfolded Cargo", {"mode": "er_stress", "n_sheets": 4, "bow": 6.5}),
        ("rer_upr_bip_chaperone", "BiP/GRP78 Luminal Chaperone Folding Sheets", {"mode": "er_stress", "n_sheets": 4, "bow": 8.0}),
        ("rer_calnexin_glycan_qc", "Calnexin/Calreticulin Glycoprotein QC Lumen", {"mode": "er_stress", "n_sheets": 4, "bow": 9.5}),
        ("rer_pdi_disulfide_folding", "PDI-ERO1 Oxidative Disulfide Folding ER", {"mode": "er_stress", "n_sheets": 5, "bow": 6.0}),
        ("rer_ire1_oligomer_stress", "IRE1-Alpha Oligomerized UPR Stress ER", {"mode": "er_stress", "n_sheets": 4, "bow": 10.5}),
        ("rer_perk_translation_halt", "PERK-Activated Ribosome-Reduced Stress ER", {"mode": "er_stress", "n_sheets": 4, "bow": 7.2}),
        ("rer_erad_retrotranslocation", "ERAD Misfolded Substrate Retention Cisternae", {"mode": "er_stress", "n_sheets": 5, "bow": 8.4}),
        ("rer_erphagy_fam134b_sheet", "FAM134B-Marked Selective ER-Phagy Cisternae", {"mode": "er_stress", "n_sheets": 4, "bow": 9.0}),
    ], ["rough ER", "cisternae", "ribosome", "Terasaki ramp", "UPR"], "organelles", "Nuclear Transport & ER Architecture", ["GO:0005791", "GO:0005783"], "11_rough_er_sheets", 4))

    # 12. Smooth ER Tubular Three-Way Junction Network (24 icons)
    items.extend(_mk_entries([
        ("ser_3way_polygonal_mesh", "Smooth ER Polygonal 3-Way Tubular Network", {"mode": "polygonal_mesh", "scale": 0.94}),
        ("ser_atlastin_gtpase_fusion", "Atlastin GTPase Homotypic 3-Way Tubule Fusion", {"mode": "polygonal_mesh", "scale": 0.98}),
        ("ser_reticulon_rtn4_wedges", "Reticulon-4/DP1 High-Curvature ER Tubules", {"mode": "polygonal_mesh", "scale": 0.90}),
        ("ser_lunapark_3way_stabilize", "Lunapark-Stabilized 3-Way ER Junction Hub", {"mode": "polygonal_mesh", "scale": 1.02}),
        ("ser_reep1_mt_aligned_mesh", "REEP1 Microtubule-Aligned Smooth ER Network", {"mode": "polygonal_mesh", "scale": 0.96}),
        ("ser_steroidogenic_leydig", "Steroidogenic Smooth ER Tubular Meshwork", {"mode": "polygonal_mesh", "scale": 1.0}),
        ("ser_hepatocyte_cyp450_mesh", "Hepatocyte Cytochrome P450 Detox Smooth ER", {"mode": "polygonal_mesh", "scale": 0.92}),
        ("ser_calcium_store_network", "Dynamic ER Luminal Ca2+ Reservoir Network", {"mode": "polygonal_mesh", "scale": 1.04}),
        ("ser_dense_labyrinth_mesh", "High-Connectivity Labyrinthine Smooth ER", {"mode": "dense_labyrinth", "scale": 0.95}),
        ("ser_crystalloid_tubules", "Crystalloid Tight-Packed Smooth ER Mesh", {"mode": "dense_labyrinth", "scale": 1.0}),
        ("ser_sarcoplasmic_fenestrat", "Fenestrated Sarcoplasmic Reticulum Mesh", {"mode": "dense_labyrinth", "scale": 0.92}),
        ("ser_neuronal_axonal_tubule", "Axonal Continuous Smooth ER Tubular Ladder", {"mode": "dense_labyrinth", "scale": 0.98}),
        ("ser_dendritic_spine_appar", "Dendritic Spine Apparatus Smooth ER Mesh", {"mode": "dense_labyrinth", "scale": 0.90}),
        ("ser_lipid_synthesis_hub", "Phospholipid & Cholesterol Synthesis SER", {"mode": "dense_labyrinth", "scale": 1.03}),
        ("ser_rab10_tubule_growth", "Rab10-Driven Leading-Edge ER Tubule Mesh", {"mode": "dense_labyrinth", "scale": 0.96}),
        ("ser_spastin_severing_er", "Spastin-Coordinated ER Tubule Remodeling", {"mode": "dense_labyrinth", "scale": 0.93}),
        ("ser_peripheral_branch_mesh", "Peripheral Branched Cortical ER Web", {"mode": "peripheral_branch", "scale": 0.94}),
        ("ser_tac_tip_attachment", "Microtubule Tip-Attachment Complex ER Web", {"mode": "peripheral_branch", "scale": 0.99}),
        ("ser_sliding_kinesin_tubule", "Kinesin-1 Sliding Peripheral ER Tubules", {"mode": "peripheral_branch", "scale": 0.91}),
        ("ser_ring_closure_dynamics", "Dynamic ER Polygon Ring-Closure Meshwork", {"mode": "peripheral_branch", "scale": 1.02}),
        ("ser_sheet_to_tubule_edge", "ER Sheet-to-Tubule Peripheral Transition Web", {"mode": "peripheral_branch", "scale": 0.97}),
        ("ser_ceramide_export_tubule", "CERT-Enriched Ceramide Biosynthetic SER", {"mode": "peripheral_branch", "scale": 0.93}),
        ("ser_mitotic_tubular_er", "Mitotic Fully Tubularized ER Network", {"mode": "peripheral_branch", "scale": 1.0}),
        ("ser_plant_desmotubule_er", "Cortical Three-Way ER Junction Web", {"mode": "peripheral_branch", "scale": 0.95}),
    ], ["smooth ER", "ER tubules", "3-way junction", "atlastin", "reticulon"], "organelles", "Nuclear Transport & ER Architecture", ["GO:0005790", "GO:0005783"], "12_smooth_er_tubules", 5))

    # 13. Sec61 Translocon & SRP Co-Translational Insertion (24 icons)
    items.extend(_mk_entries([
        ("sec61_cotranslational_pore", "Sec61 Translocon Co-Translational Insertion", {"mode": "cotranslational"}),
        ("sec61_alpha_beta_gamma", "Sec61-Alpha/Beta/Gamma Hourglass Channel", {"mode": "cotranslational"}),
        ("sec61_lateral_gate_tmh", "Sec61 Lateral-Gate Transmembrane Helix Exit", {"mode": "cotranslational"}),
        ("sec61_plug_helix_displaced", "Signal-Peptide Displaced Sec61 Luminal Plug", {"mode": "cotranslational"}),
        ("sec61_bip_ratchet_import", "BiP-Sec63 Luminal Ratchet Translocation", {"mode": "cotranslational"}),
        ("sec61_signal_peptidase", "Signal Peptidase Cleavage at Sec61 Exit", {"mode": "cotranslational"}),
        ("sec61_trap_complex_assist", "TRAP-Assisted Ribosome-Sec61 Translocon", {"mode": "cotranslational"}),
        ("sec61_emc_multipass_insert", "Multipass Membrane Protein Sec61-EMC Insert", {"mode": "cotranslational"}),
        ("sec61_srp_sr_docking", "SRP-SR GTPase Co-Translational Targeting", {"mode": "srp_docking"}),
        ("sec61_srp54_signal_capture", "SRP54 Hydrophobic Signal-Sequence Capture", {"mode": "srp_docking"}),
        ("sec61_srp_elongation_pause", "Alu-Domain SRP Translation Pause & Handover", {"mode": "srp_docking"}),
        ("sec61_sr_alpha_beta_gtp", "SR-Alpha/Beta Heterodimer Translocon Dock", {"mode": "srp_docking"}),
        ("sec61_get_trc40_tail_anchor", "Tail-Anchored Membrane Protein ER Insertion", {"mode": "srp_docking"}),
        ("sec61_snd_alternate_target", "SND-Pathway Internal-TMH ER Targeting", {"mode": "srp_docking"}),
        ("sec61_bos_gel_pat_complex", "BOS-GEL-PAT Multipass Translocon Assembly", {"mode": "srp_docking"}),
        ("sec61_ribosome_m_site_dock", "80S Ribosome Exit-Tunnel Aligned on Sec61", {"mode": "srp_docking"}),
        ("sec61_ost_n_glycosylation", "OST-A Co-Translational N-Glycosylation", {"mode": "ost_glycosylation"}),
        ("sec61_stt3a_glycan_transfer", "STT3A Dolichol-Glycan Transfer to Nascent Chain", {"mode": "ost_glycosylation"}),
        ("sec61_ost_b_posttrans", "OST-B Post-Translational N-Glycosylation", {"mode": "ost_glycosylation"}),
        ("sec61_calnexin_handover", "Sec61-to-Calnexin Monoglucosylated Handover", {"mode": "ost_glycosylation"}),
        ("sec61_gpi_transamidase", "GPI-Anchor Transamidase ER Lumen Addition", {"mode": "ost_glycosylation"}),
        ("sec61_disulfide_cotrans", "Co-Translational PDI Disulfide Bond Closure", {"mode": "ost_glycosylation"}),
        ("sec61_mycolactone_block", "Sec61 Lateral-Gate Inhibitor Blockade", {"mode": "ost_glycosylation"}),
        ("sec61_calcium_leak_channel", "Empty Sec61 Basal ER Ca2+ Leak Channel", {"mode": "ost_glycosylation"}),
    ], ["Sec61", "translocon", "SRP", "ribosome", "co-translational"], "receptors-membranes", "Nuclear Transport & ER Architecture", ["GO:0005789", "GO:0006614"], "13_sec61_translocon", 0))

    # 14. ER-Mitochondria Contact Sites (MAMs) (24 icons)
    items.extend(_mk_entries([
        ("mam_ip3r_grp75_vdac1", "ER-Mitochondria MAM IP3R-GRP75-VDAC1 Complex", {"mode": "ca2_microdomain", "cleft": 14.0}),
        ("mam_ca2_microdomain_mcu", "High-Ca2+ MAM Microdomain Feeding Matrix MCU", {"mode": "ca2_microdomain", "cleft": 15.5}),
        ("mam_mfn2_homotypic_tether", "Mitofusin-2 (MFN2) ER-OMM Structural Tether", {"mode": "ca2_microdomain", "cleft": 13.0}),
        ("mam_vapb_ptpip51_bridge", "VAPB-PTPIP51 ER-Mitochondria Tether Complex", {"mode": "ca2_microdomain", "cleft": 16.5}),
        ("mam_pdzd8_mammalian_tether", "PDZD8 Mammalian ER-Mitochondria Contact", {"mode": "ca2_microdomain", "cleft": 14.8}),
        ("mam_sigma1r_chaperone", "Sigma-1 Receptor Stabilized MAM Ca2+ Signaling", {"mode": "ca2_microdomain", "cleft": 15.2}),
        ("mam_bap31_fis1_apoptosis", "BAP31-FIS1 MAM Apoptotic Ca2+ Overload Platform", {"mode": "ca2_microdomain", "cleft": 12.8}),
        ("mam_autophagosome_origin", "MAM ATG14L Omegasome Autophagosome Initiation", {"mode": "ca2_microdomain", "cleft": 16.0}),
        ("mam_ps_to_pe_lipid_shuttle", "Phosphatidylserine ER-to-Mitochondria Shuttle", {"mode": "lipid_transfer", "cleft": 14.5}),
        ("mam_orp5_orp8_transfer", "ORP5/ORP8 Phospholipid Transfer at MAMs", {"mode": "lipid_transfer", "cleft": 15.8}),
        ("mam_vps13a_bulk_lipid", "VPS13A Bridge-Like Bulk Lipid Tunnel at MAM", {"mode": "lipid_transfer", "cleft": 17.2}),
        ("mam_ermes_yeast_complex", "ERMES Mmm1-Mdm12-Mdm34-Mdm10 Contact Complex", {"mode": "lipid_transfer", "cleft": 13.6}),
        ("mam_cholesterol_steroid_flx", "StAR/TSPO MAM Cholesterol Transfer Axis", {"mode": "lipid_transfer", "cleft": 15.0}),
        ("mam_cardiolipin_precursor", "Phosphatidic Acid Transfer for Cardiolipin", {"mode": "lipid_transfer", "cleft": 16.2}),
        ("mam_ceramide_raft_domain", "Cholesterol-Ceramide Microdomain MAM Raft", {"mode": "lipid_transfer", "cleft": 14.0}),
        ("mam_mitofilin_micos_link", "MICOS-SAM50 Cristae Junction Coupled to MAM", {"mode": "lipid_transfer", "cleft": 15.4}),
        ("mam_drp1_er_constriction", "ER-Tubule Pre-Constriction & DRP1 Fission Ring", {"mode": "drp1_constriction", "cleft": 14.0}),
        ("mam_inf2_spire1c_actin", "INF2-Spire1C Actin Driven Mitochondrial Fission", {"mode": "drp1_constriction", "cleft": 15.5}),
        ("mam_mff_mid49_drp1_recruit", "MFF/MiD49/51 DRP1 Recruitment at ER Contact", {"mode": "drp1_constriction", "cleft": 13.2}),
        ("mam_mtdna_nucleoid_license", "ER-Mitochondria Contact Licensing mtDNA Division", {"mode": "drp1_constriction", "cleft": 16.4}),
        ("mam_dyn2_final_scission", "Dynamin-2 Assisted Mitochondrial Scission Site", {"mode": "drp1_constriction", "cleft": 14.8}),
        ("mam_pink1_parkin_mitophagy", "MAM-Localized PINK1/Parkin Mitophagy Hub", {"mode": "drp1_constriction", "cleft": 15.2}),
        ("mam_nlrp3_inflammasome_hub", "MAM-Recruited NLRP3-MAVS Innate Immune Site", {"mode": "drp1_constriction", "cleft": 13.8}),
        ("mam_miro1_ca2_arrest", "Miro1 Ca2+-Arrested Mitochondrion at ER Contact", {"mode": "drp1_constriction", "cleft": 16.0}),
    ], ["MAM", "ER-mitochondria", "IP3R", "VDAC1", "GRP75", "contact site"], "organelles", "Nuclear Transport & ER Architecture", ["GO:0005739", "GO:0005783"], "14_er_mito_mam", 1))

    # 15. ER-Plasma Membrane (ER-PM) Contact Junctions (24 icons)
    items.extend(_mk_entries([
        ("erpm_stim1_orai1_soce", "STIM1-Orai1 Store-Operated Ca2+ Entry (SOCE)", {"mode": "stim1_orai1"}),
        ("erpm_stim1_puncta_oligomer", "ER Ca2+-Depletion STIM1 Oligomerized Puncta", {"mode": "stim1_orai1"}),
        ("erpm_orai1_hexamer_crac", "Hexameric Orai1 CRAC Ca2+-Selective Pore", {"mode": "stim1_orai1"}),
        ("erpm_stim2_basal_ca2", "STIM2 Basal ER-Ca2+ Homeostasis Junction", {"mode": "stim1_orai1"}),
        ("erpm_septin_soce_ring", "Septin-Scaffolded STIM1-Orai1 Microdomain", {"mode": "stim1_orai1"}),
        ("erpm_saraf_slow_inactiv", "SARAF-Regulated Slow Ca2+ Inactivation of SOCE", {"mode": "stim1_orai1"}),
        ("erpm_junctophilin_dyad", "Junctophilin-2 Cardiac/Muscle ER-PM Triad", {"mode": "stim1_orai1"}),
        ("erpm_kv21_vap_neuronal", "Neuronal Kv2.1-VAPA/B Soma ER-PM Junction", {"mode": "stim1_orai1"}),
        ("erpm_esyt1_ca2_tether", "Extended-Synaptotagmin E-Syt1 Ca2+ ER-PM Bridge", {"mode": "esyt_tether"}),
        ("erpm_esyt2_esyt3_constit", "Constitutive E-Syt2/E-Syt3 PIP2 ER-PM Tether", {"mode": "esyt_tether"}),
        ("erpm_esyt_smp_dag_clear", "E-Syt SMP-Domain Diacylglycerol Clearance", {"mode": "esyt_tether"}),
        ("erpm_tmem24_pi_insulin", "TMEM24 Pancreatic Beta-Cell ER-PM PI Shuttle", {"mode": "esyt_tether"}),
        ("erpm_gramd1_aster_chol", "GRAMD1/Aster Non-Vesicular Cholesterol Uptake", {"mode": "esyt_tether"}),
        ("erpm_ist2_yeast_cortical", "Cortical ER-PM Tethering Scaffold Junction", {"mode": "esyt_tether"}),
        ("erpm_sac1_pi4p_phosphatase", "ER-Localized Sac1 PI4P Hydrolysis in Trans", {"mode": "esyt_tether"}),
        ("erpm_ptp1b_rtk_dephos", "ER-Tethered PTP1B Dephosphorylating PM RTKs", {"mode": "esyt_tether"}),
        ("erpm_nir2_pi_pa_exchange", "Nir2 Phosphatidylinositol/PA Counter-Exchange", {"mode": "nir2_pi_exchange"}),
        ("erpm_orp5_ps_pi4p_exch", "ORP5/8 PS-for-PI4P Lipid Counter-Transport", {"mode": "nir2_pi_exchange"}),
        ("erpm_osbp_chol_pi4p_flux", "OSBP-Like Sterol/PI4P Counter-Exchange", {"mode": "nir2_pi_exchange"}),
        ("erpm_pip2_replenish_cycle", "PLC-Depleted PM PIP2 Replenishment Cycle", {"mode": "nir2_pi_exchange"}),
        ("erpm_pdzd8_lipid_bridge", "Bridge-Like Lipid Transfer Across ER-PM Cleft", {"mode": "nir2_pi_exchange"}),
        ("erpm_vps13b_cortical_junc", "Cortical ER-PM Bulk Lipid Supply Conduit", {"mode": "nir2_pi_exchange"}),
        ("erpm_ca2_refill_serca", "PM-Orai1 Coupled SERCA ER Ca2+ Refilling", {"mode": "nir2_pi_exchange"}),
        ("erpm_membrane_tension_sens", "Mechanosensitive ER-PM Contact Remodeling", {"mode": "nir2_pi_exchange"}),
    ], ["ER-PM junction", "STIM1", "Orai1", "SOCE", "E-Syt", "contact site"], "receptors-membranes", "Nuclear Transport & ER Architecture", ["GO:0005783", "GO:0005886"], "15_er_pm_junction", 2))

    # 16. Golgi Apparatus Cis / Medial / Trans Cisternae & TGN (24 icons)
    items.extend(_mk_entries([
        ("golgi_canonical_5cisternae", "Golgi Apparatus Cis-Medial-Trans Ribbon Stack", {"mode": "full_stack", "n_cist": 5, "bow": 11.0}),
        ("golgi_compact_4cisternae", "Compact 4-Cisterna Golgi Mini-Stack", {"mode": "full_stack", "n_cist": 4, "bow": 9.5}),
        ("golgi_hyper_6cisternae", "Secretory Cell 6-Cisterna Expanded Golgi", {"mode": "full_stack", "n_cist": 6, "bow": 10.0}),
        ("golgi_cis_golgi_network", "Cis-Golgi Network (CGN) ERGIC Entry Face", {"mode": "full_stack", "n_cist": 5, "bow": 13.0}),
        ("golgi_medial_glycosyl", "Medial-Golgi N-Glycan Processing Cisternae", {"mode": "full_stack", "n_cist": 5, "bow": 12.0}),
        ("golgi_trans_golgi_tgn", "Trans-Golgi Network (TGN) Cargo Sorting Hub", {"mode": "full_stack", "n_cist": 5, "bow": 14.0}),
        ("golgi_grasp65_55_stacking", "GRASP65/GRASP55 Cisternal Stacking Bridges", {"mode": "full_stack", "n_cist": 5, "bow": 8.5}),
        ("golgi_gm130_golgin_tether", "GM130-p115 Golgin Vesicle-Tethering Stack", {"mode": "full_stack", "n_cist": 4, "bow": 11.5}),
        ("golgi_cisternal_maturation", "Cisternal Maturation Forward Progression Flow", {"mode": "cis_to_trans_flow", "n_cist": 5, "bow": 11.5}),
        ("golgi_vesicular_shuttle", "Anterograde-Retrograde Golgi Vesicle Flow", {"mode": "cis_to_trans_flow", "n_cist": 5, "bow": 10.0}),
        ("golgi_mannose6p_sorting", "TGN Mannose-6-Phosphate Lysosomal Sorting", {"mode": "cis_to_trans_flow", "n_cist": 4, "bow": 12.5}),
        ("golgi_constitutive_secret", "TGN Constitutive Plasma-Membrane Secretion", {"mode": "cis_to_trans_flow", "n_cist": 5, "bow": 13.5}),
        ("golgi_regulated_granule", "TGN Regulated Dense-Core Secretory Budding", {"mode": "cis_to_trans_flow", "n_cist": 5, "bow": 9.2}),
        ("golgi_polarized_apical_sort", "Polarized Epithelial Apical/Basolateral TGN", {"mode": "cis_to_trans_flow", "n_cist": 6, "bow": 11.0}),
        ("golgi_procollagen_megacargo", "Procollagen Mega-Cargo Cisternal Progression", {"mode": "cis_to_trans_flow", "n_cist": 5, "bow": 14.5}),
        ("golgi_o_glycan_sialylation", "Trans-Golgi Sialyltransferase & O-Glycosylation", {"mode": "cis_to_trans_flow", "n_cist": 4, "bow": 10.5}),
        ("golgi_mitotic_fragment_haze", "Mitotic Plk1/Cdk1 Fragmented Golgi Stack", {"mode": "fragmented", "n_cist": 4, "bow": 7.5}),
        ("golgi_brefeldin_collapse", "Arf1-Inhibited Disassembling Golgi Cisternae", {"mode": "fragmented", "n_cist": 4, "bow": 14.0}),
        ("golgi_neuronal_outpost", "Dendritic Golgi Outpost Mini-Stack", {"mode": "fragmented", "n_cist": 4, "bow": 10.0}),
        ("golgi_acrosome_precursor", "Spermatid Proacrosomal Golgi Secretory Stack", {"mode": "fragmented", "n_cist": 5, "bow": 13.0}),
        ("golgi_plant_mobile_stack", "Actin-Motile Dispersed Golgi Mini-Stack", {"mode": "fragmented", "n_cist": 5, "bow": 8.0}),
        ("golgi_mtoc_akap450_nucleat", "AKAP450/CLASP Golgi-Derived Microtubule Hub", {"mode": "fragmented", "n_cist": 5, "bow": 12.0}),
        ("golgi_pi4p_cert_transfer", "Trans-Golgi PI4P-Enriched Sphingomyelin Hub", {"mode": "fragmented", "n_cist": 6, "bow": 10.5}),
        ("golgi_cog_complex_tether", "COG Octameric Retrograde Vesicle Tethering", {"mode": "fragmented", "n_cist": 5, "bow": 11.2}),
    ], ["Golgi apparatus", "cisternae", "cis medial trans", "TGN", "secretory pathway"], "organelles", "Golgi, Endocytosis & Vesicular Trafficking", ["GO:0005794"], "16_golgi_cisternae", 3))

    # 17. COPI (Retrograde) & COPII (Anterograde) Coated Vesicles (24 icons)
    items.extend(_mk_entries([
        ("copii_sec13_31_outer_cage", "COPII Sec13/31 Cuboctahedral Outer Coat Cage", {"mode": "copii_cage", "r_ves": 20.5}),
        ("copii_sec23_24_inner_coat", "COPII Sec23/24 Cargo-Adaptor Inner Layer", {"mode": "copii_cage", "r_ves": 22.0}),
        ("copii_sar1_gtp_anchor", "Sar1-GTP Amphipathic Helix COPII Vesicle", {"mode": "copii_cage", "r_ves": 19.5}),
        ("copii_sec12_gef_budding", "Sec12-Activated ER-Exit-Site COPII Carrier", {"mode": "copii_cage", "r_ves": 21.5}),
        ("copii_tango1_mega_carrier", "TANGO1-Expanded Mega-COPII Collagen Carrier", {"mode": "copii_cage", "r_ves": 23.5}),
        ("copii_ergic53_lectin_cargo", "ERGIC-53 Glycoprotein-Loaded COPII Vesicle", {"mode": "copii_cage", "r_ves": 20.0}),
        ("copii_surf4_secretory_load", "SURF4 Soluble-Cargo Enriched COPII Carrier", {"mode": "copii_cage", "r_ves": 21.0}),
        ("copii_sec16_scaffold_coat", "Sec16-Organized Anterograde COPII Vesicle", {"mode": "copii_cage", "r_ves": 22.5}),
        ("copii_sar1_gap_uncoating", "Sec23-GAP Triggered COPII Uncoating State", {"mode": "copii_cage", "r_ves": 19.8}),
        ("copii_trapp1_golgi_dock", "TRAPP-I Tethered Anterograde COPII Carrier", {"mode": "copii_cage", "r_ves": 21.8}),
        ("copii_gpi_p24_sorted", "p24-Complex Sorted GPI-Anchor COPII Vesicle", {"mode": "copii_cage", "r_ves": 20.8}),
        ("copii_sec31_ubiquitin_exp", "KLHL12-Monoubiquitinated Expanded COPII Cage", {"mode": "copii_cage", "r_ves": 23.0}),
        ("copi_heptamer_coatomer", "COPI Heptameric Coatomer Retrograde Vesicle", {"mode": "copi_coatomer", "r_ves": 21.0}),
        ("copi_arf1_gtp_recruitment", "Arf1-GTP Myristoylated COPI Coated Vesicle", {"mode": "copi_coatomer", "r_ves": 20.0}),
        ("copi_kdel_receptor_return", "KDEL-Receptor ER-Chaperone Retrieval COPI", {"mode": "copi_coatomer", "r_ves": 22.2}),
        ("copi_kkxx_dilysine_cargo", "KKXX Dilysine-Motif Membrane Retrieval COPI", {"mode": "copi_coatomer", "r_ves": 19.6}),
        ("copi_intra_golgi_retro", "Intra-Golgi Cisternal Enzyme Recycling COPI", {"mode": "copi_coatomer", "r_ves": 21.4}),
        ("copi_arfgap1_curvature", "ArfGAP1 Curvature-Sensing COPI Uncoating", {"mode": "copi_coatomer", "r_ves": 20.6}),
        ("copi_gbf1_gef_budding", "GBF1 Arf-GEF Initiated Cis-Golgi COPI Bud", {"mode": "copi_coatomer", "r_ves": 22.8}),
        ("copi_dsl1_er_tether", "DSL1-Tethered Retrograde COPI Docking at ER", {"mode": "copi_coatomer", "r_ves": 21.8}),
        ("copi_lipid_droplet_bud", "COPI-Arf1 Budding Micro-Droplets From LD", {"mode": "copi_coatomer", "r_ves": 19.2}),
        ("copi_snare_sec22_recycle", "Sec22b/Bos1 v-SNARE Recycling COPI Carrier", {"mode": "copi_coatomer", "r_ves": 20.4}),
        ("copi_p24_cargo_oligomer", "p24-Family Retrograde COPI Transport Vesicle", {"mode": "copi_coatomer", "r_ves": 22.0}),
        ("copi_brefeldin_arrested", "Arf1-GDP Arrested Disassembling COPI Coat", {"mode": "copi_coatomer", "r_ves": 21.2}),
    ], ["COPI", "COPII", "coated vesicle", "Sec13/31", "coatomer", "Arf1", "Sar1"], "organelles", "Golgi, Endocytosis & Vesicular Trafficking", ["GO:0030137", "GO:0030134"], "17_copi_copii_vesicles", 4))

    # 18. Clathrin-Coated Pit & Geodesic Triskelion Vesicle (24 icons)
    items.extend(_mk_entries([
        ("clathrin_pit_shallow_nucleat", "FCHO1/2-Nucleated Shallow Clathrin Pit", {"mode": "coated_pit", "depth": 23.0, "neck_hw": 22.0}),
        ("clathrin_pit_ap2_pip2", "AP-2 PIP2-Recruited Invaginating Clathrin Pit", {"mode": "coated_pit", "depth": 30.0, "neck_hw": 18.0}),
        ("clathrin_pit_deep_omega", "Deep Omega-Shaped Mature Clathrin-Coated Pit", {"mode": "coated_pit", "depth": 39.0, "neck_hw": 13.0}),
        ("clathrin_pit_transferrin_r", "Transferrin-Receptor Endocytic Clathrin Pit", {"mode": "coated_pit", "depth": 33.0, "neck_hw": 16.5}),
        ("clathrin_pit_ldlr_dab2", "LDL-Receptor Dab2/ARH Clathrin-Coated Pit", {"mode": "coated_pit", "depth": 35.0, "neck_hw": 15.0}),
        ("clathrin_pit_gpcr_arrestin", "Beta-Arrestin Desensitized GPCR Clathrin Pit", {"mode": "coated_pit", "depth": 31.5, "neck_hw": 17.5}),
        ("clathrin_pit_epsin_enth", "Epsin ENTH-Domain Curvature Clathrin Pit", {"mode": "coated_pit", "depth": 28.0, "neck_hw": 19.5}),
        ("clathrin_pit_flat_plaque", "Flat Clathrin-Coated Adhesion Plaque Bending", {"mode": "coated_pit", "depth": 20.0, "neck_hw": 24.0}),
        ("clathrin_vesicle_geodesic", "Geodesic Hexagonal-Pentagonal Clathrin Vesicle", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_soccer_d6", "D6-Symmetry 36-Triskelion Clathrin Basket", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_synaptic", "Synaptic Vesicle Clathrin-Mediated Recycling", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_tgn_ap1", "TGN AP-1/GGA Clathrin-Coated Transport Vesicle", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_auxilin", "Auxilin/GAK Recruited Clathrin Uncoating Cage", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_hsc70_atp", "Hsc70 ATPase Disassembling Clathrin Lattice", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_synaptoj", "Synaptojanin-1 PIP2-Hydrolysis Uncoating Cage", {"mode": "geodesic_vesicle"}),
        ("clathrin_vesicle_cargo_full", "Receptor-Rich Mature Clathrin-Coated Vesicle", {"mode": "geodesic_vesicle"}),
        ("clathrin_triskelion_monomer", "Clathrin Three-Legged Triskelion Trimeric Unit", {"mode": "triskelion"}),
        ("clathrin_triskelion_chc_clc", "Clathrin Heavy Chain & Light Chain Triskelion", {"mode": "triskelion"}),
        ("clathrin_triskelion_td_beta", "Beta-Propeller Terminal-Domain Triskelion Feet", {"mode": "triskelion"}),
        ("clathrin_triskelion_pucker", "Intrinsic Pucker Angle Triskelion Assembly Unit", {"mode": "triskelion"}),
        ("clathrin_triskelion_knee", "Flexible Knee & Ankle Triskelion Hinge Legs", {"mode": "triskelion"}),
        ("clathrin_triskelion_hub", "Trimeric C-Terminal Clathrin Triskelion Hub", {"mode": "triskelion"}),
        ("clathrin_triskelion_chc22", "CHC22 GLUT4-Trafficking Clathrin Triskelion", {"mode": "triskelion"}),
        ("clathrin_triskelion_mitotic", "Mitotic Spindle K-Fiber TACC3-Clathrin Unit", {"mode": "triskelion"}),
    ], ["clathrin", "triskelion", "coated pit", "AP-2", "endocytosis"], "organelles", "Golgi, Endocytosis & Vesicular Trafficking", ["GO:0030136", "GO:0005905"], "18_clathrin_pit_vesicle", 5))

    # 19. Dynamin Helical Collar GTPase Membrane Scission (24 icons)
    items.extend(_mk_entries([
        ("dynamin_helical_collar_gtp", "Dynamin-1 Helical GTPase Collar Constriction", {"mode": "constrict", "neck_hw": 8.5, "n_turns": 3}),
        ("dynamin_superconstricted", "Super-Constricted 4-nm Hemifusion Dynamin Neck", {"mode": "constrict", "neck_hw": 5.5, "n_turns": 4}),
        ("dynamin_2turn_minimal_ring", "Minimal 2-Turn Dynamin Scission Collar", {"mode": "constrict", "neck_hw": 7.2, "n_turns": 2}),
        ("dynamin_5turn_elongated", "Elongated Multi-Turn Dynamin Membrane Tubule", {"mode": "constrict", "neck_hw": 7.8, "n_turns": 5}),
        ("dynamin_ph_domain_pip2", "Dynamin PH-Domain PIP2-Gripping Collar", {"mode": "constrict", "neck_hw": 8.0, "n_turns": 3}),
        ("dynamin_gdomain_dimer_twist", "G-Domain Dimerization Power-Stroke Twist", {"mode": "constrict", "neck_hw": 6.4, "n_turns": 4}),
        ("dynamin_dyn2_ubiquitous", "Dynamin-2 Ubiquitous Clathrin Neck Scission", {"mode": "constrict", "neck_hw": 7.4, "n_turns": 3}),
        ("dynamin_gtpgammas_arrest", "GTP-Gamma-S Locked Non-Scissile Dynamin Helix", {"mode": "constrict", "neck_hw": 6.8, "n_turns": 5}),
        ("dynamin_amphiphysin_bar", "Amphiphysin N-BAR Recruited Dynamin Collar", {"mode": "bar_recruit", "neck_hw": 8.2, "n_turns": 3}),
        ("dynamin_endophilin_feme", "Endophilin-A2 Fast Endophilin Scission Collar", {"mode": "bar_recruit", "neck_hw": 7.0, "n_turns": 3}),
        ("dynamin_snx9_actin_couple", "SNX9-N-WASP Actin-Coupled Dynamin Neck", {"mode": "bar_recruit", "neck_hw": 7.6, "n_turns": 4}),
        ("dynamin_syndapin_pacsin", "Syndapin/PACSIN F-BAR Neck Curvature Collar", {"mode": "bar_recruit", "neck_hw": 8.4, "n_turns": 3}),
        ("dynamin_intersectin_sh3", "Intersectin SH3-Scaffolded Dynamin Assembly", {"mode": "bar_recruit", "neck_hw": 6.6, "n_turns": 4}),
        ("dynamin_cortactin_neck", "Cortactin Actin-Assisted Dynamin Constriction", {"mode": "bar_recruit", "neck_hw": 7.2, "n_turns": 3}),
        ("dynamin_calcineurin_dephos", "Calcineurin-Activated Synaptic Dynamin-1", {"mode": "bar_recruit", "neck_hw": 6.2, "n_turns": 4}),
        ("dynamin_ultrafast_synaptic", "Ultrafast Synaptic Endocytosis Dynamin Collar", {"mode": "bar_recruit", "neck_hw": 7.8, "n_turns": 2}),
        ("dynamin_post_scission_free", "GTP-Hydrolysis Post-Scission Vesicle Release", {"mode": "post_scission", "neck_hw": 5.2, "n_turns": 3}),
        ("dynamin_hemifission_snap", "Hemifission Intermediate Snap-Back Scission", {"mode": "post_scission", "neck_hw": 4.8, "n_turns": 3}),
        ("dynamin_disassembly_gdp", "GDP-Bound Dynamin Collar Post-Fission Release", {"mode": "post_scission", "neck_hw": 6.0, "n_turns": 2}),
        ("dynamin_caveolar_pinchoff", "Dynamin-2 Mediated Caveolar Vesicle Pinch-Off", {"mode": "post_scission", "neck_hw": 5.6, "n_turns": 3}),
        ("dynamin_golgi_tgn_fission", "TGN Post-Golgi Carrier Dynamin-2 Scission", {"mode": "post_scission", "neck_hw": 6.4, "n_turns": 3}),
        ("dynamin_phagosome_scission", "Phagocytic Cup Closure Dynamin-2 Scission", {"mode": "post_scission", "neck_hw": 6.8, "n_turns": 4}),
        ("dynamin_endosome_tubule_cut", "Recycling Endosome Tubule Dynamin Scission", {"mode": "post_scission", "neck_hw": 5.8, "n_turns": 3}),
        ("dynamin_cmt_mutant_defect", "Dominant-Negative Scission-Defective Collar", {"mode": "post_scission", "neck_hw": 7.4, "n_turns": 4}),
    ], ["dynamin", "GTPase", "membrane scission", "helical collar", "BAR domain"], "receptors-membranes", "Golgi, Endocytosis & Vesicular Trafficking", ["GO:0006897"], "19_dynamin_scission", 0))

    # 20. Caveolae Flask Invaginations & Macropinocytosis Actin Cups (24 icons)
    items.extend(_mk_entries([
        ("caveola_flask_cav1_cavin1", "Caveola Flask-Shaped Caveolin-1/Cavin-1 Coat", {"mode": "caveola"}),
        ("caveola_cholesterol_raft", "Cholesterol-Sphingolipid Enriched Caveola", {"mode": "caveola"}),
        ("caveola_ehd2_neck_collar", "EHD2 ATPase Neck-Stabilized Plasma Caveola", {"mode": "caveola"}),
        ("caveola_pacsin2_curvature", "PACSIN2/Syndapin-2 Sculpted Caveolar Neck", {"mode": "caveola"}),
        ("caveola_cav3_muscle_sarc", "Caveolin-3 Skeletal Muscle Sarcolemmal Caveola", {"mode": "caveola"}),
        ("caveola_enos_endothelial", "Endothelial eNOS-Bound Signaling Caveola", {"mode": "caveola"}),
        ("caveola_albumin_transcyto", "gp60 Albumin Transcytosis Endothelial Caveola", {"mode": "caveola"}),
        ("caveola_mechano_buffer_flat", "Mechanoprotective Membrane-Tension Caveola", {"mode": "caveola"}),
        ("caveola_rosette_cluster", "Multi-Caveolar Grape-Like Rosette Cluster", {"mode": "caveolar_rosette"}),
        ("caveola_adipocyte_rosette", "Adipocyte High-Density Caveolar Rosette", {"mode": "caveolar_rosette"}),
        ("caveola_endothelial_vvo", "Vesiculo-Vacuolar Organelle Caveolar Cluster", {"mode": "caveolar_rosette"}),
        ("caveola_t_tubule_precursor", "Myotube T-Tubule Precursor Caveolar Rosette", {"mode": "caveolar_rosette"}),
        ("caveola_cavin2_tubulation", "Cavin-2 Remodeled Clustered Caveolar Rosette", {"mode": "caveolar_rosette"}),
        ("caveola_cavin3_budding", "Cavin-3 Intracellular Trafficking Rosette", {"mode": "caveolar_rosette"}),
        ("caveola_lipid_uptake_cd36", "CD36 Fatty-Acid Uptake Caveolar Rosette", {"mode": "caveolar_rosette"}),
        ("caveola_simian_virus_entry", "Non-Clathrin Caveolar Endocytic Rosette", {"mode": "caveolar_rosette"}),
        ("macropino_actin_ruffle_cup", "Macropinocytosis Dorsal Actin Ruffle Cup", {"mode": "macropinocytosis"}),
        ("macropino_rac1_pak1_wave", "Rac1-WAVE-Arp2/3 Circular Dorsal Ruffle", {"mode": "macropinocytosis"}),
        ("macropino_kras_nutrient", "Oncogenic KRAS Nutrient-Scavenging Macropino", {"mode": "macropinocytosis"}),
        ("macropino_pip3_cup_closure", "PIP3-Enriched Closing Macropinocytic Cup", {"mode": "macropinocytosis"}),
        ("macropino_dc_antigen_gulp", "Dendritic Cell Constitutive Antigen Gulp", {"mode": "macropinocytosis"}),
        ("macropino_ctbp1_bars_close", "CtBP1/BARS-Assisted Macropinosome Closure", {"mode": "macropinocytosis"}),
        ("macropino_nhe1_ph_ruffle", "NHE1 Submembranous pH-Regulated Ruffle Cup", {"mode": "macropinocytosis"}),
        ("macropino_salmonella_ruffle", "Pathogen-Induced Trigger-Entry Ruffle Cup", {"mode": "macropinocytosis"}),
    ], ["caveolae", "caveolin", "cavin", "macropinocytosis", "membrane ruffle"], "receptors-membranes", "Golgi, Endocytosis & Vesicular Trafficking", ["GO:0005901", "GO:0044351"], "20_caveolae_macropinocytosis", 1))

    # 21. Early, Recycling & Late Endosome Tubulovesicular Sorting (24 icons)
    items.extend(_mk_entries([
        ("endo_early_rab5_eea1", "Early Sorting Endosome (Rab5 / EEA1 / PI3P)", {"mode": "early_sorting", "n_tub": 5}),
        ("endo_sorting_tubules_tf", "Transferrin-Receptor Tubular Sorting Endosome", {"mode": "early_sorting", "n_tub": 6}),
        ("endo_retromer_snx_bar", "Retromer VPS26/29/35 + SNX-BAR Tubule Coat", {"mode": "early_sorting", "n_tub": 4}),
        ("endo_retriever_ccc_wash", "Retriever-CCC-WASH Actin-Branched Endosome", {"mode": "early_sorting", "n_tub": 5}),
        ("endo_rab4_fast_recycling", "Rab4 Fast Direct Plasma-Membrane Recycling", {"mode": "early_sorting", "n_tub": 4}),
        ("endo_rab11_erc_perinuclear", "Rab11 Perinuclear Endocytic Recycling Complex", {"mode": "early_sorting", "n_tub": 6}),
        ("endo_appl1_signaling", "APPL1-Positive Early Signaling Endosome", {"mode": "early_sorting", "n_tub": 4}),
        ("endo_egfr_signaling_persist", "Internalized EGFR-MAPK Signaling Endosome", {"mode": "early_sorting", "n_tub": 5}),
        ("endo_snx27_pdz_recycling", "SNX27-Retromer PDZ-Cargo Recycling Tubule", {"mode": "early_sorting", "n_tub": 5}),
        ("endo_coronin_tubule_fission", "ER-Contact & Coronin Endosomal Tubule Cut", {"mode": "early_sorting", "n_tub": 6}),
        ("endo_ci_mpr_tgn_retrieval", "CI-MPR Retromer TGN Retrieval Endosome", {"mode": "early_sorting", "n_tub": 4}),
        ("endo_glut4_storage_sort", "Insulin-Responsive GLUT4 Sorting Endosome", {"mode": "early_sorting", "n_tub": 5}),
        ("endo_rab5_to_rab7_switch", "Mon1-Ccz1 Rab5-to-Rab7 Maturation Conversion", {"mode": "rab_conversion", "n_tub": 4}),
        ("endo_late_rab7_rilp_dynein", "Late Endosome Rab7-RILP Retrograde Transport", {"mode": "rab_conversion", "n_tub": 4}),
        ("endo_corvet_to_hops_tether", "CORVET-to-HOPS Endosomal Maturation Switch", {"mode": "rab_conversion", "n_tub": 5}),
        ("endo_pi3p_to_pi35p2_pikfyve", "PIKfyve PI(3)P-to-PI(3,5)P2 Endosome Switch", {"mode": "rab_conversion", "n_tub": 4}),
        ("endo_acidification_ph60_55", "V-ATPase Endosomal Lumen Acidification Shift", {"mode": "rab_conversion", "n_tub": 5}),
        ("endo_er_protrudin_fyco1", "Protrudin-FYCO1 ER-Contact Endosome Handover", {"mode": "rab_conversion", "n_tub": 6}),
        ("endo_orp1l_cholesterol_sens", "ORP1L Cholesterol-Sensing Late Endosome", {"mode": "rab_conversion", "n_tub": 4}),
        ("endo_npc1_npc2_chol_export", "NPC1/NPC2 Late Endosome Cholesterol Export", {"mode": "rab_conversion", "n_tub": 5}),
        ("endo_phagosome_maturation", "Early-to-Late Maturing Phagosome Endosome", {"mode": "rab_conversion", "n_tub": 4}),
        ("endo_amphisome_hybrid", "Autophagosome-Endosome Hybrid Amphisome", {"mode": "rab_conversion", "n_tub": 5}),
        ("endo_rab9_tgn_late_return", "Rab9-TIP47 Late Endosome-to-TGN Recycling", {"mode": "rab_conversion", "n_tub": 6}),
        ("endo_neuronal_signaling_trk", "Retrograde TrkA/NGF Axonal Signaling Endosome", {"mode": "rab_conversion", "n_tub": 4}),
    ], ["endosome", "Rab5", "Rab7", "retromer", "recycling tubule"], "organelles", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005768", "GO:0005769", "GO:0005770"], "21_endosome_sorting", 2))

    # 22. Multivesicular Body (MVB) & ESCRT-III Spiral ILV Budding (24 icons)
    items.extend(_mk_entries([
        ("mvb_escrt3_chmp4b_spiral", "MVB ESCRT-III CHMP4B Spiral ILV Budding", {"mode": "escrt_bud"}),
        ("mvb_escrt0_hrs_stam_ub", "ESCRT-0 Hrs/STAM Ubiquitin-Cargo Clustering", {"mode": "escrt_bud"}),
        ("mvb_escrt1_tsg101_recruit", "ESCRT-I TSG101-VPS28 Bud-Neck Assembly", {"mode": "escrt_bud"}),
        ("mvb_escrt2_y_shaped_bridge", "ESCRT-II Y-Shaped Bridge Nucleating CHMP6", {"mode": "escrt_bud"}),
        ("mvb_vps4_hexamer_scission", "VPS4 AAA-ATPase Hexamer ESCRT-III Disassembly", {"mode": "escrt_bud"}),
        ("mvb_alix_syndecan_syntenin", "Syntenin-ALIX-Syndecan ILV Biogenesis", {"mode": "escrt_bud"}),
        ("mvb_ceramide_nsmase2_bud", "ESCRT-Independent nSMase2 Ceramide ILV Bud", {"mode": "escrt_bud"}),
        ("mvb_cd63_tetraspanin_ilv", "CD63/CD81 Tetraspanin-Enriched MVB ILVs", {"mode": "escrt_bud"}),
        ("mvb_egfr_ub_degradation", "Ubiquitinated EGFR Sequestered in MVB ILVs", {"mode": "escrt_bud"}),
        ("mvb_mhc2_miic_compartment", "MHC-II Antigen-Loading Multivesicular Body", {"mode": "escrt_bud"}),
        ("mvb_melanosome_pmel_fibril", "Stage-II Pre-Melanosome MVB Amyloid Matrix", {"mode": "escrt_bud"}),
        ("mvb_deubiquitinase_usp8", "USP8/AMSH Ubiquitin Salvage Before ILV Cut", {"mode": "escrt_bud"}),
        ("mvb_bmp_lbpa_lipid_ilv", "LBPA/BMP Cone-Lipid Enriched MVB Lumen", {"mode": "escrt_bud"}),
        ("mvb_viral_budding_ptap", "ESCRT-Hijacked Retroviral PTAP Gag Budding", {"mode": "escrt_bud"}),
        ("mvb_nuclear_envelope_seal", "ESCRT-III CHMP7 Nuclear-Envelope Hole Sealing", {"mode": "escrt_bud"}),
        ("mvb_cytokinetic_abscission", "ESCRT-III Constriction Ring Membrane Scission", {"mode": "escrt_bud"}),
        ("mvb_exosome_pm_fusion", "MVB-Plasma Membrane Fusion & Exosome Release", {"mode": "exosome_fusion"}),
        ("mvb_rab27a_docking_exosome", "Rab27a/Slp4-Docked Secretory MVB Exocytosis", {"mode": "exosome_fusion"}),
        ("mvb_rab35_exosome_secretion", "Rab35-Regulated Exosome Secretory MVB", {"mode": "exosome_fusion"}),
        ("mvb_cortactin_invadopodia", "Cortactin-Stabilized Invadopodia MVB Release", {"mode": "exosome_fusion"}),
        ("mvb_synaptic_exosome_burst", "Ca2+-Triggered Neuronal Exosome Release MVB", {"mode": "exosome_fusion"}),
        ("mvb_tumor_ev_mirna_release", "Tumor-Derived miRNA Exosome Secretory MVB", {"mode": "exosome_fusion"}),
        ("mvb_immune_synapse_exosome", "T-Cell Immune-Synapse Polarized MVB Release", {"mode": "exosome_fusion"}),
        ("mvb_lysosomal_vs_secretory", "Secretory vs Degradative MVB Fate Divergence", {"mode": "exosome_fusion"}),
    ], ["MVB", "multivesicular body", "ESCRT-III", "ILV", "exosome", "VPS4"], "organelles", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005771", "GO:0036452"], "22_mvb_escrt_budding", 3))

    # 23. Lysosome V-ATPase Rotary Proton Pump & Acidic Lumen (24 icons)
    items.extend(_mk_entries([
        ("lyso_vatpase_v1_v0_rotary", "Lysosomal V-ATPase Rotary H+ Proton Pump", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_a3b3_catalytic", "V1 Catalytic A3B3 Hexamer ATP-Hydrolysis Head", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_v0_c_ring", "V0 Transmembrane Proteolipid c-Ring Rotor", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_eg_stators", "V-ATPase Triple Peripheral EG Stator Stalks", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_reversible_dis", "Glucose-Starvation Reversible V1/V0 Disassembly", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_bafilomycin", "Bafilomycin-A1 V0 c-Ring Proton-Pump Block", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_clc7_counter", "ClC-7 2Cl-/H+ Counter-Ion Shunt With V-ATPase", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_rave_assembly", "RAVE/DMXL1-Assisted V1-V0 Holoenzyme Assembly", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_sidk_effector", "Bacterial Effector-Inhibited V-ATPase Pump", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_atp6ap2_prr", "ATP6AP2 Accessory Subunit V-ATPase Assembly", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_h_subunit_inh", "H-Subunit Autoinhibited Cytosolic V1 Sector", {"mode": "vatpase_zoom"}),
        ("lyso_vatpase_acidity_ph45", "pH 4.5 Luminal Proton-Gradient Pumping Axis", {"mode": "vatpase_zoom"}),
        ("lyso_whole_acid_hydrolases", "Acidic Lysosome With Cathepsin Hydrolases", {"mode": "whole_lysosome"}),
        ("lyso_lamp1_lamp2_glycocalyx", "LAMP1/LAMP2 Heavily Glycosylated Inner Shield", {"mode": "whole_lysosome"}),
        ("lyso_autolysosome_digest", "Mature Autolysosome Macromolecular Digestion", {"mode": "whole_lysosome"}),
        ("lyso_phagolysosome_kill", "Macrophage Acidified Bactericidal Phagolysosome", {"mode": "whole_lysosome"}),
        ("lyso_cma_lamp2a_hsc70", "Chaperone-Mediated Autophagy LAMP2A Complex", {"mode": "whole_lysosome"}),
        ("lyso_trpml1_tpc2_ca2_release", "TRPML1/TPC2 Lysosomal Ca2+ Release Organelle", {"mode": "whole_lysosome"}),
        ("lyso_slc38a9_arginine_sens", "SLC38A9 Amino-Acid Efflux Transceptor Lysosome", {"mode": "whole_lysosome"}),
        ("lyso_cystinosin_sialin_exp", "Cystinosin/Sialin Metabolite Export Lysosome", {"mode": "whole_lysosome"}),
        ("lyso_secretory_ctl_granule", "Cytotoxic T-Cell Perforin Secretory Lysosome", {"mode": "whole_lysosome"}),
        ("lyso_osteoclast_ruffled", "Osteoclast Acid-Secreting Ruffled Lysosome", {"mode": "whole_lysosome"}),
        ("lyso_membrane_damage_gal3", "Galectin-3/ESCRT Lysosomal Membrane Repair", {"mode": "whole_lysosome"}),
        ("lyso_alr_tubule_reformation", "Autophagic Lysosome Reformation (ALR) Bud", {"mode": "whole_lysosome"}),
    ], ["lysosome", "V-ATPase", "proton pump", "pH 4.5", "cathepsin", "LAMP1"], "organelles", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005764", "GO:0016469"], "23_lysosome_vatpase", 4))

    # 24. Lysosomal mTORC1-Ragulator-TFEB Nutrient Sensing & Signaling (24 icons)
    items.extend(_mk_entries([
        ("tfeb_fed_mtorc1_ragulator", "Nutrient-Replete mTORC1-Ragulator-Rag Complex", {"mode": "fed_mtorc1_active"}),
        ("tfeb_raga_gtp_ragc_gdp", "Active RagA-GTP / RagC-GDP Heterodimer Dock", {"mode": "fed_mtorc1_active"}),
        ("tfeb_rheb_gtp_allosteric", "Rheb-GTP Allosteric Activation of Lysosomal mTORC1", {"mode": "fed_mtorc1_active"}),
        ("tfeb_s211_phospho_1433", "mTORC1 Ser211-Phosphorylated 14-3-3 TFEB", {"mode": "fed_mtorc1_active"}),
        ("tfeb_flcn_fnip_ragc_gap", "Folliculin-FNIP RagC-GAP TFEB Recruitment", {"mode": "fed_mtorc1_active"}),
        ("tfeb_sestrin2_leucine_sens", "Leucine-Bound Sestrin2 Releasing GATOR2", {"mode": "fed_mtorc1_active"}),
        ("tfeb_castor1_arginine_sens", "Arginine-Bound CASTOR1 Activating mTORC1", {"mode": "fed_mtorc1_active"}),
        ("tfeb_samtor_sam_methionine", "SAM-Bound SAMTOR Relieving GATOR1 Brake", {"mode": "fed_mtorc1_active"}),
        ("tfeb_slc38a9_cholesterol", "SLC38A9 Cholesterol-Sensing mTORC1 Activation", {"mode": "fed_mtorc1_active"}),
        ("tfeb_ulk1_autophagy_block", "mTORC1 Phospho-ULK1 Autophagy Suppression", {"mode": "fed_mtorc1_active"}),
        ("tfeb_s6k1_4ebp1_anabolism", "Lysosomal mTORC1 S6K1/4E-BP1 Anabolic Axis", {"mode": "fed_mtorc1_active"}),
        ("tfeb_tfe3_mitf_retention", "Cytoplasmic Phospho-TFE3/MITF Retention", {"mode": "fed_mtorc1_active"}),
        ("tfeb_starved_nuclear_entry", "Starvation TFEB Dephosphorylation & Nuclear Entry", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_trpml1_calcineurin", "TRPML1 Ca2+-Activated Calcineurin TFEB Switch", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_clear_gene_network", "Nuclear TFEB CLEAR-Motif Lysosomal Biogenesis", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_tsc1_tsc2_rheb_gap", "TSC1/TSC2 Rheb-GAP Inactivating mTORC1", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_gator1_kicstor_brake", "GATOR1-KICSTOR Amino-Acid Starvation Brake", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_ampk_axin_lkb1_lyso", "Lysosomal AMPK-AXIN-LKB1 Energy-Stress Switch", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_rapamycin_torin_block", "Catalytic mTORC1 Inhibition Driving Nuclear TFEB", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_lysosomal_damage_atg8", "ATG8-GABARAP Lipidation Driving TFEB Release", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_er_stress_perk_calc", "ER-Stress Calcineurin-Mediated TFEB Activation", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_pp2a_oxidative_dephos", "PP2A Oxidative-Stress TFEB Nuclear Entry", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_crm1_nuclear_export", "Nutrient-Refeed CRM1 TFEB Nuclear Re-Export", {"mode": "starved_tfeb_nuclear"}),
        ("tfeb_autophagy_gene_switch", "Starvation TFEB Autophagy-Lysosome Master Switch", {"mode": "starved_tfeb_nuclear"}),
    ], ["TFEB", "mTORC1", "Ragulator", "Rag GTPase", "nutrient sensing"], "signaling-arrows", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005764", "GO:0031931"], "24_lysosome_mtorc1_tfeb", 5))

    # 25. Peroxisome Beta-Oxidation, Crystalline Core & PEX Importomer (24 icons)
    items.extend(_mk_entries([
        ("perox_crystalline_urate_ox", "Peroxisome Urate-Oxidase Paracrystalline Core", {"mode": "crystalline_core"}),
        ("perox_catalase_tetramer", "Peroxisomal Catalase H2O2 Detoxification Core", {"mode": "crystalline_core"}),
        ("perox_ros_redox_homeostasis", "Peroxisome Reactive-Oxygen Redox Compartment", {"mode": "crystalline_core"}),
        ("perox_plasmalogen_ether", "Peroxisomal Ether-Phospholipid Plasmalogen Hub", {"mode": "crystalline_core"}),
        ("perox_bile_acid_conjugate", "Hepatocyte Bile-Acid Side-Chain Peroxisome", {"mode": "crystalline_core"}),
        ("perox_glyoxylate_agt1", "Hepatic Alanine-Glyoxylate Aminotransferase Core", {"mode": "crystalline_core"}),
        ("perox_d_amino_acid_oxidase", "D-Amino Acid Oxidase Flavoenzyme Peroxisome", {"mode": "crystalline_core"}),
        ("perox_plant_glyoxysome", "Glyoxylate-Cycle Germinating Glyoxysome", {"mode": "crystalline_core"}),
        ("perox_beta_ox_vlcfa_abcd1", "Peroxisome ABCD1 VLCFA Beta-Oxidation Cycle", {"mode": "beta_oxidation"}),
        ("perox_acox1_h2o2_catalase", "ACOX1 Acyl-CoA Oxidase & Catalase H2O2 Loop", {"mode": "beta_oxidation"}),
        ("perox_alpha_ox_phytanic", "Branched-Chain Phytanic Acid Alpha-Oxidation", {"mode": "beta_oxidation"}),
        ("perox_dha_polyunsat_synth", "DHA Polyunsaturated Fatty-Acid Beta-Oxidation", {"mode": "beta_oxidation"}),
        ("perox_acetyl_carnitine_exp", "CROT/CRAT Shortened Acyl-Carnitine Export", {"mode": "beta_oxidation"}),
        ("perox_abcd2_abcd3_import", "ABCD2/ABCD3 Branched & Dicarboxylic Import", {"mode": "beta_oxidation"}),
        ("perox_ld_contact_lipolysis", "Peroxisome-Lipid Droplet Fatty-Acid Transfer", {"mode": "beta_oxidation"}),
        ("perox_mito_metabolite_relay", "Peroxisome-to-Mitochondria Acetyl-CoA Relay", {"mode": "beta_oxidation"}),
        ("perox_pex5_pts1_importomer", "PEX5-PEX14 PTS1 Folded-Protein Importomer", {"mode": "pex_import"}),
        ("perox_pex7_pts2_coimport", "PEX7-PEX5L PTS2 Matrix Enzyme Co-Import", {"mode": "pex_import"}),
        ("perox_pex1_pex6_aaa_export", "PEX1/PEX6 AAA-ATPase Monoubiquitin PEX5 Export", {"mode": "pex_import"}),
        ("perox_pex2_10_12_ring_e3", "PEX2/PEX10/PEX12 RING-Finger E3 Translocon", {"mode": "pex_import"}),
        ("perox_pex3_pex19_pmp_insert", "PEX3/PEX19 Peroxisomal Membrane Protein Insert", {"mode": "pex_import"}),
        ("perox_pex11_drp1_fission", "PEX11-Beta Elongation & DRP1 Peroxisome Fission", {"mode": "pex_import"}),
        ("perox_de_novo_er_budding", "De Novo ER-Derived Pre-Peroxisomal Budding", {"mode": "pex_import"}),
        ("perox_pexophagy_nbr1_p62", "Ubiquitinated PEX5 Selective Pexophagy Tag", {"mode": "pex_import"}),
    ], ["peroxisome", "beta-oxidation", "catalase", "crystalline core", "PEX importomer"], "organelles", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005777", "GO:0006635"], "25_peroxisome_beta_ox", 0))

    # 26. Lipid Droplet Phospholipid Monolayer Budding from ER Bilayer (24 icons)
    items.extend(_mk_entries([
        ("ld_er_monolayer_budding", "Lipid Droplet Monolayer Budding From ER Bilayer", {"mode": "budding", "r_ld": 20.5}),
        ("ld_seipin_bscl2_collar", "Seipin (BSCL2) Oligomeric Ring ER-LD Neck", {"mode": "budding", "r_ld": 22.0}),
        ("ld_dgat1_dgat2_tag_growth", "DGAT1/DGAT2 Triacylglycerol-Driven LD Budding", {"mode": "budding", "r_ld": 23.0}),
        ("ld_fit2_fitm2_emergence", "FIT2 Directional Cytosolic LD Budding", {"mode": "budding", "r_ld": 19.5}),
        ("ld_ldaf1_promethin_nucleat", "LDAF1-Seipin Complex Nascent LD Emergence", {"mode": "budding", "r_ld": 21.2}),
        ("ld_cct_pc_monolayer_pack", "CCT-Alpha Phosphatidylcholine Monolayer Expansion", {"mode": "budding", "r_ld": 22.6}),
        ("ld_surface_tension_asymm", "ER Leaflet Tension Asymmetry Driving LD Bud", {"mode": "budding", "r_ld": 20.0}),
        ("ld_er_bridge_continuous", "Persistent ER-to-LD Membrane Bridge Conduit", {"mode": "budding", "r_ld": 21.8}),
        ("ld_er_neutral_tag_lens", "Intramembrane Neutral-Lipid TAG Lens in ER", {"mode": "er_lens"}),
        ("ld_cholesteryl_ester_lens", "SOAT1/ACAT1 Cholesteryl-Ester ER Bilayer Lens", {"mode": "er_lens"}),
        ("ld_seipin_trapped_tag_seed", "Seipin-Caged Nascent TAG Phase-Separated Lens", {"mode": "er_lens"}),
        ("ld_lipid_demixing_nucleat", "Bilayer Hydrophobic Core TAG Demixing Lens", {"mode": "er_lens"}),
        ("ld_phosphatidic_acid_cone", "Lipin-1 / PA Negative-Curvature ER Lens", {"mode": "er_lens"}),
        ("ld_diacylglycerol_precursor", "DAG-Enriched Pre-Budding ER Bilayer Blister", {"mode": "er_lens"}),
        ("ld_reticulon_tubule_lens", "High-Curvature ER Tubule Nascent LD Lens", {"mode": "er_lens"}),
        ("ld_stress_induced_tag_lens", "Starvation-Induced Autophagic Fatty-Acid Lens", {"mode": "er_lens"}),
        ("ld_mature_monolayer_plin", "Mature Lipid Droplet With Perilipin Monolayer", {"mode": "mature_monolayer"}),
        ("ld_atgl_cgi58_lipolysis", "ATGL-CGI-58 Lipolytic Hydrolysis on LD Surface", {"mode": "mature_monolayer"}),
        ("ld_hsl_pka_phosphorylated", "PKA-Activated HSL & Perilipin-1 Lipolysis", {"mode": "mature_monolayer"}),
        ("ld_cidec_fsp27_fusion_pore", "CIDEC/FSP27 Unilocular Adipocyte LD Growth", {"mode": "mature_monolayer"}),
        ("ld_lipophagy_rab7_lc3", "Rab7-LC3 Selective Macrolipophagy Droplet", {"mode": "mature_monolayer"}),
        ("ld_smectic_ce_liquid_cryst", "Smectic Liquid-Crystalline Cholesteryl-Ester LD", {"mode": "mature_monolayer"}),
        ("ld_nuclear_lipid_droplet", "PML-Associated Nuclear Lipid Droplet Monolayer", {"mode": "mature_monolayer"}),
        ("ld_innate_immune_viperin", "Antiviral Viperin-Coated Immune Lipid Droplet", {"mode": "mature_monolayer"}),
    ], ["lipid droplet", "phospholipid monolayer", "seipin", "TAG", "perilipin"], "organelles", "Endolysosomal, Peroxisome & Lipid Droplet Biology", ["GO:0005811"], "26_lipid_droplet_budding", 1))

    # 27. Centriole 9-Triplet Microtubule Barrel & SAS-6 Cartwheel (24 icons)
    items.extend(_mk_entries([
        ("centriole_9triplet_cartwheel", "Centriole 9-Triplet Microtubule Barrel & Cartwheel", {"mode": "cartwheel", "r_mid": 31.0}),
        ("centriole_sas6_9fold_hub", "SAS-6 Homodimer 9-Spoke Cartwheel Ring Hub", {"mode": "cartwheel", "r_mid": 32.5}),
        ("centriole_abc_triplet_blade", "Chiral A-B-C Microtubule Triplet Pinwheel", {"mode": "cartwheel", "r_mid": 30.0}),
        ("centriole_cep135_pinhead", "CEP135/Bld10 Pinhead Linking Cartwheel to A-Tubule", {"mode": "cartwheel", "r_mid": 31.8}),
        ("centriole_ac_linker_ring", "Circumferential A-C Linker Triplet Stabilizer", {"mode": "cartwheel", "r_mid": 33.2}),
        ("centriole_procentriole_seed", "Plk4-STIL-SAS6 Nascent Procentriole Ring", {"mode": "cartwheel", "r_mid": 29.5}),
        ("centriole_polyglutamylated", "Polyglutamylated Stabilized Triplet Barrel", {"mode": "cartwheel", "r_mid": 31.4}),
        ("centriole_cpap_elongation", "CPAP/CENPJ Controlled Triplet Elongation", {"mode": "cartwheel", "r_mid": 32.2}),
        ("centriole_distal_inner_scaf", "POC5-POC1B-Centrin Distal Inner Scaffold Ring", {"mode": "distal_lumen", "r_mid": 31.0}),
        ("centriole_wdr90_inner_junc", "WDR90 Inner-Junction Triplet Reinforcement", {"mode": "distal_lumen", "r_mid": 32.4}),
        ("centriole_cp110_cep97_cap", "CP110-CEP97 Distal Centriole Length Cap", {"mode": "distal_lumen", "r_mid": 30.2}),
        ("centriole_midzone_doublet", "Mid-to-Distal Triplet-to-Doublet Transition", {"mode": "distal_lumen", "r_mid": 31.8}),
        ("centriole_luminal_helical", "Helical Inner-Scaffold Compression Resistance", {"mode": "distal_lumen", "r_mid": 33.0}),
        ("centriole_sperm_atypical", "Remodeled Proximal Sperm Centriole Barrel", {"mode": "distal_lumen", "r_mid": 29.8}),
        ("centriole_tct_deuterosome", "Deuterosome-Amplified Multiciliated Centriole", {"mode": "distal_lumen", "r_mid": 31.2}),
        ("centriole_cancer_supernum", "Amplified Supernumerary Centriole Cross-Section", {"mode": "distal_lumen", "r_mid": 32.0}),
        ("centriole_distal_appendages", "Mother Centriole 9-Blade Distal Appendages", {"mode": "distal_appendages", "r_mid": 30.0}),
        ("centriole_cep164_cep83_ring", "CEP83-SCLT1-CEP164 Pinwheel Docking Blades", {"mode": "distal_appendages", "r_mid": 31.2}),
        ("centriole_subdistal_ninein", "Ninein/Odf2 Subdistal Appendage MT Anchors", {"mode": "distal_appendages", "r_mid": 30.6}),
        ("centriole_ttbk2_ciliation", "TTBK2-Recruited Ciliogenesis-Competent Mother", {"mode": "distal_appendages", "r_mid": 31.8}),
        ("centriole_ciliary_vesicle", "MyoVa-Rab11 Ciliary Vesicle Docking Crown", {"mode": "distal_appendages", "r_mid": 29.6}),
        ("centriole_basal_body_dock", "Plasma-Membrane Docked Basal Body Crown", {"mode": "distal_appendages", "r_mid": 31.0}),
        ("centriole_fbp17_cep89_gate", "CEP89/FBF1 Distal-Appendage Ciliary Gate", {"mode": "distal_appendages", "r_mid": 32.2}),
        ("centriole_age_asymmetry", "Old-Mother vs Young-Mother Appendage Crown", {"mode": "distal_appendages", "r_mid": 30.4}),
    ], ["centriole", "9-triplet", "cartwheel", "SAS-6", "microtubule barrel"], "organelles", "Centrosome, Mitotic Spindle & Cilia", ["GO:0005814", "GO:0005813"], "27_centriole_9triplet", 2))

    # 28. Centrosome Orthogonal Centriole Pair, PCM & gamma-TuRC Rings (24 icons)
    items.extend(_mk_entries([
        ("centrosome_orthogonal_pcm", "Centrosome Orthogonal Centrioles & PCM Halo", {"mode": "orthogonal_pcm", "n_rays": 12}),
        ("centrosome_gturc_nucleation", "gamma-TuRC Ring Microtubule Aster Nucleation", {"mode": "orthogonal_pcm", "n_rays": 14}),
        ("centrosome_pericentrin_ring", "Pericentrin/CEP192 Concentric PCM Scaffolding", {"mode": "orthogonal_pcm", "n_rays": 11}),
        ("centrosome_cdk5rap2_cm1", "CDK5RAP2/CNN CM1-Activated gamma-TuRC Rings", {"mode": "orthogonal_pcm", "n_rays": 13}),
        ("centrosome_plk1_maturation", "G2/M Plk1-Driven Expanded Mitotic PCM Matrix", {"mode": "orthogonal_pcm", "n_rays": 15}),
        ("centrosome_aurora_a_pole", "Aurora-A Kinase Active Mitotic Centrosome", {"mode": "orthogonal_pcm", "n_rays": 12}),
        ("centrosome_cep250_linker", "C-Nap1/Rootletin G1 Inter-Centriolar Tether", {"mode": "orthogonal_pcm", "n_rays": 10}),
        ("centrosome_nek2_disjunction", "Nek2A-Triggered G2 Centrosome Disjunction", {"mode": "orthogonal_pcm", "n_rays": 11}),
        ("centrosome_separase_diseng", "Separase-Mediated Centriole Disengagement", {"mode": "orthogonal_pcm", "n_rays": 10}),
        ("centrosome_plk4_s_duplicat", "S-Phase Plk4 Procentriole Duplication Pair", {"mode": "orthogonal_pcm", "n_rays": 12}),
        ("centrosome_pcm_condensate", "Phase-Separated SPD-5/PCM Condensate MTOC", {"mode": "orthogonal_pcm", "n_rays": 13}),
        ("centrosome_ninein_anchoring", "Ninein Minus-End Microtubule Anchoring MTOC", {"mode": "orthogonal_pcm", "n_rays": 14}),
        ("centrosome_nedd1_gturc_dock", "NEDD1/GCP-WD gamma-TuRC PCM Recruitment", {"mode": "orthogonal_pcm", "n_rays": 11}),
        ("centrosome_mozart1_gturc", "MZT1/GCP2-6 Lock-Washer gamma-TuRC MTOC", {"mode": "orthogonal_pcm", "n_rays": 13}),
        ("centrosome_ch_tog_tacc3", "ch-TOG/XMAP215 Processive MT Growth MTOC", {"mode": "orthogonal_pcm", "n_rays": 15}),
        ("centrosome_satellites_pcm1", "PCM1 Centriolar Satellites Orbiting MTOC", {"mode": "orthogonal_pcm", "n_rays": 12}),
        ("centrosome_immune_synapse", "Polarized T-Cell Immune Synapse Centrosome", {"mode": "orthogonal_pcm", "n_rays": 14}),
        ("centrosome_migrating_front", "Migrating Fibroblast Front-Polarized MTOC", {"mode": "orthogonal_pcm", "n_rays": 11}),
        ("centrosome_kash_linc_tether", "SUN-KASH LINC-Anchored Perinuclear Centrosome", {"mode": "orthogonal_pcm", "n_rays": 10}),
        ("centrosome_interphase_aster", "Interphase Radial Microtubule Array MTOC", {"mode": "orthogonal_pcm", "n_rays": 13}),
        ("centrosome_clustering_hset", "HSET/KIFC1 Clustered Supernumerary MTOC", {"mode": "orthogonal_pcm", "n_rays": 15}),
        ("centrosome_acrosome_polar", "Polarized Differentiation Centrosome Hub", {"mode": "orthogonal_pcm", "n_rays": 12}),
        ("centrosome_microcephaly_def", "CDK5RAP2/ASPM Reduced-PCM Centrosome", {"mode": "orthogonal_pcm", "n_rays": 9}),
        ("centrosome_cilia_basal_conv", "G0 Quiescent Basal-Body Transition Pair", {"mode": "orthogonal_pcm", "n_rays": 10}),
    ], ["centrosome", "PCM", "pericentriolar material", "gamma-TuRC", "MTOC"], "organelles", "Centrosome, Mitotic Spindle & Cilia", ["GO:0005813", "GO:0000242"], "28_centrosome_pcm_gturc", 3))

    # 29. Mitotic Spindle Architecture (24 icons)
    items.extend(_mk_entries([
        ("spindle_metaphase_bipolar", "Bipolar Metaphase Mitotic Spindle & Plate", {"mode": "metaphase", "n_chr": 4}),
        ("spindle_kfiber_amphitelic", "Amphitelic Bi-Oriented Kinetochore Fibers", {"mode": "metaphase", "n_chr": 5}),
        ("spindle_astral_cortex_pull", "Astral Microtubule Cortical Positioning Spindle", {"mode": "metaphase", "n_chr": 4}),
        ("spindle_interpolar_prc1", "PRC1-Crosslinked Antiparallel Interpolar MTs", {"mode": "metaphase", "n_chr": 3}),
        ("spindle_eg5_kinesin5_push", "Eg5/KIF11 Tetramer Bipolar Outward Sliding", {"mode": "metaphase", "n_chr": 4}),
        ("spindle_augmin_branch_mt", "Augmin/HAUS Branched Intra-Spindle MT Growth", {"mode": "metaphase", "n_chr": 5}),
        ("spindle_kinetochore_ndc80", "NDC80-Ska End-On Kinetochore Microtubule Grip", {"mode": "metaphase", "n_chr": 4}),
        ("spindle_poleward_flux", "Metaphase Tubulin Poleward Flux Treadmilling", {"mode": "metaphase", "n_chr": 3}),
        ("spindle_prometaphase_search", "Prometaphase Search-and-Capture Alignment", {"mode": "prometaphase", "n_chr": 4}),
        ("spindle_syntelic_error", "Syntelic Mono-Oriented Attachment Error State", {"mode": "prometaphase", "n_chr": 4}),
        ("spindle_merotelic_lagging", "Merotelic Dual-Pole Kinetochore Lagging Error", {"mode": "prometaphase", "n_chr": 5}),
        ("spindle_aurora_b_correct", "Aurora-B Tension-Sensing Error Correction", {"mode": "prometaphase", "n_chr": 4}),
        ("spindle_sac_mad2_checkpoint", "Spindle Assembly Checkpoint (MAD2/MCC) Arrest", {"mode": "prometaphase", "n_chr": 3}),
        ("spindle_cenpe_congression", "CENP-E Kinesin-7 Chromosome Congression", {"mode": "prometaphase", "n_chr": 4}),
        ("spindle_kid_polar_ejection", "Chromokinesin Polar-Ejection Wind Alignment", {"mode": "prometaphase", "n_chr": 5}),
        ("spindle_acrosomal_meiosis1", "Acentrosomal Oocyte Meiosis-I Bipolar Spindle", {"mode": "prometaphase", "n_chr": 4}),
        ("spindle_anaphase_a_pull", "Anaphase-A K-Fiber Poleward Chromatid Pulling", {"mode": "anaphase", "n_chr": 4}),
        ("spindle_anaphase_b_elong", "Anaphase-B Interpolar Spindle Pole Elongation", {"mode": "anaphase", "n_chr": 4}),
        ("spindle_centralspindlin_mid", "Centralspindlin MKLP1/CYK4 Anaphase Midzone", {"mode": "anaphase", "n_chr": 5}),
        ("spindle_pacman_depolym", "Kinetochore MCAK/KIF2A Pac-Man Depolymerization", {"mode": "anaphase", "n_chr": 3}),
        ("spindle_bridging_fiber_push", "Bridging-Fiber Pushing Sister Chromatids Apart", {"mode": "anaphase", "n_chr": 4}),
        ("spindle_asymmetric_stem", "Asymmetric Stem-Cell Oriented Mitotic Spindle", {"mode": "anaphase", "n_chr": 4}),
        ("spindle_telophase_midbody", "Late Anaphase-to-Telophase Cleavage Plane", {"mode": "anaphase", "n_chr": 5}),
        ("spindle_chromatid_segregat", "High-Fidelity Equal Sister Chromatid Partition", {"mode": "anaphase", "n_chr": 3}),
    ], ["mitotic spindle", "kinetochore", "astral microtubule", "metaphase", "anaphase"], "organelles", "Centrosome, Mitotic Spindle & Cilia", ["GO:0005819", "GO:0007052"], "29_mitotic_spindle", 4))

    # 30. Sister Chromatid Cohesin Ring Cleavage & Separation (24 icons)
    items.extend(_mk_entries([
        ("cohesin_smc1_smc3_locked", "Tripartite SMC1-SMC3-RAD21 Cohesin Ring Lock", {"mode": "locked"}),
        ("cohesin_shugoshin_pp2a", "Centromeric Shugoshin-PP2A Cohesin Protection", {"mode": "locked"}),
        ("cohesin_sororin_eco1_acet", "Eco1/ESCO2 Acetylated Sororin-Locked Cohesin", {"mode": "locked"}),
        ("cohesin_s_phase_establish", "Replication-Coupled Sister Chromatid Cohesion", {"mode": "locked"}),
        ("cohesin_metaphase_tension", "Metaphase Kinetochore-Tension Balanced Cohesin", {"mode": "locked"}),
        ("cohesin_meiotic_rec8_lock", "Meiotic REC8 Centromeric Cohesin Protection", {"mode": "locked"}),
        ("cohesin_securin_inhibited", "Securin-Inhibited Pre-Anaphase Cohesin Ring", {"mode": "locked"}),
        ("cohesin_stag1_stag2_clamp", "STAG1/STAG2 SA-Subunit Stabilized Cohesin", {"mode": "locked"}),
        ("cohesin_separase_rad21_cut", "Separase Proteolytic RAD21 Cohesin Cleavage", {"mode": "cleavage"}),
        ("cohesin_apcc_cdc20_trigger", "APC/C-Cdc20 Securin Degradation Triggering Cut", {"mode": "cleavage"}),
        ("cohesin_anaphase_onset_sep", "Anaphase Onset Sister Chromatid Disjunction", {"mode": "cleavage"}),
        ("cohesin_wapl_prophase_arm", "WAPL-Plk1 Prophase Chromosome-Arm Release", {"mode": "cleavage"}),
        ("cohesin_meiosis1_arm_cut", "Meiosis-I Arm REC8 Cleavage Resolving Chiasma", {"mode": "cleavage"}),
        ("cohesin_meiosis2_cent_cut", "Meiosis-II Centromeric Cohesin Cleavage", {"mode": "cleavage"}),
        ("cohesin_poleward_recoil", "Post-Cleavage Elastic Poleward Chromatid Recoil", {"mode": "cleavage"}),
        ("cohesin_smc_hinge_release", "Opened Cleaved Cohesin Ring Unloading From DNA", {"mode": "cleavage"}),
        ("cohesin_top2a_decatenation", "Topoisomerase-II Decatenation & Cohesin Cut", {"mode": "cleavage"}),
        ("cohesin_pds5_release_gate", "PDS5-WAPL Kleisin-Gate Opening Separation", {"mode": "cleavage"}),
        ("cohesin_premature_loss_pscs", "Premature Sister Chromatid Separation Defect", {"mode": "cleavage"}),
        ("cohesin_anaphase_bridge", "Incomplete Cohesin Cleavage Chromatid Separation", {"mode": "cleavage"}),
        ("cohesin_cdk1_cyclinb_drop", "Cdk1/Cyclin-B Drop Activating Separase", {"mode": "cleavage"}),
        ("cohesin_kinetochore_tug", "Opposing K-Fiber Tension Separating Sisters", {"mode": "cleavage"}),
        ("cohesin_rad21_c_term_deg", "N-End Rule Degradation of Cleaved RAD21", {"mode": "cleavage"}),
        ("cohesin_sister_disjunction", "Complete Bipolar Sister Chromatid Disjunction", {"mode": "cleavage"}),
    ], ["cohesin", "separase", "RAD21", "SMC1", "sister chromatid", "anaphase"], "dna-rna-crispr", "Centrosome, Mitotic Spindle & Cilia", ["GO:0008278", "GO:0007062"], "30_cohesin_chromatid_sep", 5))

    # 31. Primary Cilium (9+0), Transition Zone & Ciliary Pocket (24 icons)
    items.extend(_mk_entries([
        ("cilium_primary_9plus0_hh", "Primary Cilium (9+0) & Hedgehog Signaling Hub", {"mode": "hedgehog_signaling"}),
        ("cilium_smoothened_entry", "Smoothened (SMO) Ciliary Accumulation State", {"mode": "hedgehog_signaling"}),
        ("cilium_patched1_exit", "Shh-Triggered Patched-1 Ciliary Clearance", {"mode": "hedgehog_signaling"}),
        ("cilium_gli_sufu_tip_hub", "Ciliary-Tip GLI2/3-SUFU Processing Complex", {"mode": "hedgehog_signaling"}),
        ("cilium_transition_zone_ylink", "NPHP/MKS Y-Link Transition Zone Gatekeeper", {"mode": "hedgehog_signaling"}),
        ("cilium_ciliary_pocket_endo", "Recessed Ciliary Pocket Endocytic Membrane Zone", {"mode": "hedgehog_signaling"}),
        ("cilium_septin2_diffusion", "Septin-2/B9 Diffusion Barrier at Ciliary Base", {"mode": "hedgehog_signaling"}),
        ("cilium_gpr161_camp_pka", "GPR161 Basal-State cAMP-PKA Ciliary Receptor", {"mode": "hedgehog_signaling"}),
        ("cilium_sstr3_htr6_neuronal", "Neuronal SSTR3/5-HT6 GPCR Primary Cilium", {"mode": "hedgehog_signaling"}),
        ("cilium_pdgfra_growth_sens", "Fibroblast PDGFR-Alpha Primary Cilium Antenna", {"mode": "hedgehog_signaling"}),
        ("cilium_arl13b_inpp5e_lipid", "ARL13B-INPP5E PI4P-Enriched Ciliary Membrane", {"mode": "hedgehog_signaling"}),
        ("cilium_ectosome_tip_shed", "Actin-Driven Ciliary-Tip Ectosome Shedding", {"mode": "hedgehog_signaling"}),
        ("cilium_photoreceptor_os", "Connecting Cilium Photoreceptor Outer Segment", {"mode": "hedgehog_signaling"}),
        ("cilium_olfactory_sensory", "Olfactory Sensory Neuron GPCR Signaling Cilium", {"mode": "hedgehog_signaling"}),
        ("cilium_mechanosensory_flow", "Renal Tubular Shear-Flow Bending Primary Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_pc1_pc2_ca2_channel", "Polycystin-1/2 (PKD1/PKD2) Flow Ca2+ Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_endothelial_shear", "Vascular Endothelial Flow-Sensing Primary Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_nodal_left_right", "Embryonic Node Mechanosensory Crown Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_osteocyte_load_sens", "Bone Osteocyte Fluid-Shear Sensing Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_cholangiocyte_bile", "Biliary Cholangiocyte Osmosensory Primary Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_chondrocyte_ecm", "Cartilage Chondrocyte ECM-Sensing Primary Cilium", {"mode": "mechanosensory_flow"}),
        ("cilium_aurora_a_hdac6_res", "Aurora-A/HDAC6 Cell-Cycle Ciliary Resorption", {"mode": "mechanosensory_flow"}),
        ("cilium_kif24_ciliation_reg", "KIF24-Regulated Primary Cilium Length Control", {"mode": "mechanosensory_flow"}),
        ("cilium_ciliopathy_shortened", "Ciliopathy Defective Transition-Zone Primary Cilium", {"mode": "mechanosensory_flow"}),
    ], ["primary cilium", "9+0", "transition zone", "basal body", "Hedgehog"], "organelles", "Centrosome, Mitotic Spindle & Cilia", ["GO:0005929", "GO:0035869"], "31_primary_cilium", 0))

    # 32. Motile 9+2 Axoneme Cross-Section (24 icons)
    items.extend(_mk_entries([
        ("axoneme_9plus2_canonical", "Motile 9+2 Axoneme Canonical Cross-Section", {"mode": "full_9plus2"}),
        ("axoneme_outer_dynein_oda", "Outer Dynein Arm (ODA) Force-Generating 9+2", {"mode": "full_9plus2"}),
        ("axoneme_inner_dynein_ida", "Inner Dynein Arm (IDA) Waveform-Shaping 9+2", {"mode": "full_9plus2"}),
        ("axoneme_radial_spokes_rs12", "Radial Spoke Triplet (RS1/2/3) Central Coupling", {"mode": "full_9plus2"}),
        ("axoneme_nexin_drc_linker", "Nexin-Dynein Regulatory Complex (N-DRC) 9+2", {"mode": "full_9plus2"}),
        ("axoneme_central_pair_c1c2", "Asymmetric C1/C2 Central-Pair Microtubule Sheath", {"mode": "full_9plus2"}),
        ("axoneme_mips_lumenal_rib", "Microtubule Inner Proteins (MIPs) Doublet Core", {"mode": "full_9plus2"}),
        ("axoneme_airway_mucociliary", "Respiratory Airway Mucociliary Beating 9+2", {"mode": "full_9plus2"}),
        ("axoneme_ependymal_csf_flow", "Brain Ventricle Ependymal CSF-Flow 9+2 Cilium", {"mode": "full_9plus2"}),
        ("axoneme_sperm_flagellum_mid", "Mammalian Sperm Flagellum 9+2 Axoneme Core", {"mode": "full_9plus2"}),
        ("axoneme_oviduct_oocyte_beat", "Fallopian Tube Epithelial Motile 9+2 Axoneme", {"mode": "full_9plus2"}),
        ("axoneme_chlamydomonas_flag", "Biflagellate Model 9+2 Microtubule Axoneme", {"mode": "full_9plus2"}),
        ("axoneme_doublet_sliding", "Dynein-Driven Inter-Doublet Sliding Shear", {"mode": "full_9plus2"}),
        ("axoneme_planar_beat_axis", "Central-Pair Oriented Planar Beat Axis 9+2", {"mode": "full_9plus2"}),
        ("axoneme_nodal_9plus0_motile", "Embryonic Nodal Motile 9+0 Rotational Axoneme", {"mode": "nodal_9plus0"}),
        ("axoneme_primary_9plus0_xs", "Non-Motile Primary Cilium 9+0 Cross-Section", {"mode": "nodal_9plus0"}),
        ("axoneme_central_pair_loss", "Central-Pair Deficient 9+0 Ciliopathy Axoneme", {"mode": "nodal_9plus0"}),
        ("axoneme_hydin_c2b_defect", "Central Apparatus Projection-Loss 9+0 Axoneme", {"mode": "nodal_9plus0"}),
        ("axoneme_pcd_dnah5_oda_loss", "Primary Ciliary Dyskinesia DNAH5 ODA Loss", {"mode": "pcd_dynein_loss"}),
        ("axoneme_pcd_dnah11_defect", "PCD Immotile Dynein-Arm Deficient Axoneme", {"mode": "pcd_dynein_loss"}),
        ("axoneme_pcd_ccdc39_40_dis", "CCDC39/40 Ruler-Loss Disorganized Axoneme", {"mode": "pcd_dynein_loss"}),
        ("axoneme_pcd_drc_absence", "N-DRC Loss Hyperkinetic Stiff-Beat Axoneme", {"mode": "pcd_dynein_loss"}),
        ("axoneme_kartagener_immotile", "Dynein-Assembly-Factor Immotile 9+2 Axoneme", {"mode": "pcd_dynein_loss"}),
        ("axoneme_radial_spoke_loss", "RSPH1/RSPH4A Radial-Spoke-Head Defect 9+2", {"mode": "pcd_dynein_loss"}),
    ], ["axoneme", "9+2", "motile cilium", "dynein arm", "radial spoke", "nexin"], "organelles", "Centrosome, Mitotic Spindle & Cilia", ["GO:0005930", "GO:0005929"], "32_motile_axoneme_9plus2", 1))

    # 33. Intraflagellar Transport (IFT-A / IFT-B) Trains (24 icons)
    items.extend(_mk_entries([
        ("ift_bidirectional_doublet", "Bidirectional IFT-B (B-Tubule) & IFT-A (A-Tubule)", {"mode": "bidirectional"}),
        ("ift_segregated_collision", "Track-Segregated Collision-Free IFT Highways", {"mode": "bidirectional"}),
        ("ift_kinesin2_dynein2_pair", "Heterotrimeric Kinesin-2 & Dynein-2 IFT Trains", {"mode": "bidirectional"}),
        ("ift_bbsome_gpcr_adapter", "BBSome Membrane-Cargo Adapter on IFT Trains", {"mode": "bidirectional"}),
        ("ift_ciliary_tip_turnaround", "Ciliary-Tip IFT-B-to-IFT-A Remodeling Cycle", {"mode": "bidirectional"}),
        ("ift_tubulin_delivery_flux", "Alpha/Beta-Tubulin Ciliary Growth IFT Flux", {"mode": "bidirectional"}),
        ("ift_axonemal_dynein_cargo", "Pre-Assembled ODA Cargo Transport on IFT", {"mode": "bidirectional"}),
        ("ift_length_balance_point", "Balance-Point Ciliary Length IFT Regulation", {"mode": "bidirectional"}),
        ("iftb_anterograde_kinesin2", "Anterograde IFT-B Train Driven by Kinesin-2", {"mode": "anterograde_iftb"}),
        ("iftb_kif3a_kif3b_kap3", "KIF3A/KIF3B/KAP3 Anterograde IFT-B Complex", {"mode": "anterograde_iftb"}),
        ("iftb_osm3_kif17_distal", "Homodimeric KIF17 Distal-Segment IFT-B Train", {"mode": "anterograde_iftb"}),
        ("iftb_ift88_ift74_tubulin", "IFT81/IFT74 Tubulin-Binding Anterograde Train", {"mode": "anterograde_iftb"}),
        ("iftb_inactive_dynein2_ride", "Autoinhibited Dynein-2 Passenger on IFT-B", {"mode": "anterograde_iftb"}),
        ("iftb_base_injection_pool", "Basal-Body Transition-Zone IFT-B Train Injection", {"mode": "anterograde_iftb"}),
        ("iftb_tulp3_membrane_entry", "TULP3-Coupled Ciliary Receptor Entry Train", {"mode": "anterograde_iftb"}),
        ("iftb_smoothened_import", "Hedgehog-Activated Smoothened Anterograde IFT", {"mode": "anterograde_iftb"}),
        ("ifta_retrograde_dynein2", "Retrograde IFT-A Train Driven by Dynein-2", {"mode": "retrograde_ifta"}),
        ("ifta_dync2h1_wdr34_motor", "DYNC2H1-WDR34/60 Retrograde Dynein-2 Train", {"mode": "retrograde_ifta"}),
        ("ifta_bbsome_gpcr_export", "Ubiquitinated GPCR BBSome-IFT-A Ciliary Exit", {"mode": "retrograde_ifta"}),
        ("ifta_gpr161_clearance", "Shh-Induced GPR161 Retrograde IFT-A Clearance", {"mode": "retrograde_ifta"}),
        ("ifta_ift140_ift122_core", "IFT140-IFT122-IFT144 Core IFT-A Train", {"mode": "retrograde_ifta"}),
        ("ifta_kinesin2_recycle", "Tip-Released Kinesin-2 Retrograde Recycling", {"mode": "retrograde_ifta"}),
        ("ifta_bulged_tip_defect", "Dynein-2 Loss Retrograde IFT-A Tip Stall", {"mode": "retrograde_ifta"}),
        ("ifta_gli3r_base_return", "Processed GLI3-Repressor Retrograde IFT-A", {"mode": "retrograde_ifta"}),
    ], ["IFT", "IFT-A", "IFT-B", "kinesin-2", "dynein-2", "BBSome", "cilium"], "signaling-arrows", "Centrosome, Mitotic Spindle & Cilia", ["GO:0042073", "GO:0005929"], "33_ift_trains", 2))

    # 34. Microtubule Dynamic Instability (GTP Cap, Catastrophe & Rescue) (24 icons)
    items.extend(_mk_entries([
        ("mt_gtp_cap_stabilized", "Microtubule Plus-End GTP-Tubulin Stabilizing Cap", {"mode": "gtp_cap_growth", "x_tip": 74.0}),
        ("mt_eb1_plus_tip_comet", "EB1/EB3 +TIP Tracking Comet on GTP-Pi Seam", {"mode": "gtp_cap_growth", "x_tip": 70.0}),
        ("mt_xmap215_polymerase", "XMAP215/ch-TOG Processive Tubulin Polymerase", {"mode": "gtp_cap_growth", "x_tip": 76.0}),
        ("mt_13protofilament_b_lat", "13-Protofilament B-Lattice Microtubule Growth", {"mode": "gtp_cap_growth", "x_tip": 72.0}),
        ("mt_taxol_paclitaxel_stab", "Taxane-Stabilized Straightened MT Lattice", {"mode": "gtp_cap_growth", "x_tip": 78.0}),
        ("mt_acetylated_k40_lumen", "Alpha-TAT1 K40-Acetylated Flexible MT Shaft", {"mode": "gtp_cap_growth", "x_tip": 75.0}),
        ("mt_tau_map2_lattice_coat", "Tau/MAP2 Envelope-Stabilized Microtubule", {"mode": "gtp_cap_growth", "x_tip": 71.0}),
        ("mt_camsap_minus_end_cap", "CAMSAP/Patronin Stabilized Microtubule End", {"mode": "gtp_cap_growth", "x_tip": 73.0}),
        ("mt_catastrophe_ramshorn", "Microtubule Catastrophe Ram's-Horn Protofilaments", {"mode": "catastrophe", "x_tip": 68.0, "curl": 24.0}),
        ("mt_gdp_cap_loss_peel", "GTP-Cap Hydrolysis Loss & Rapid Depolymerization", {"mode": "catastrophe", "x_tip": 64.0, "curl": 28.0}),
        ("mt_mcak_kinesin13_depol", "MCAK/Kinesin-13 Catalyzed Plus-End Catastrophe", {"mode": "catastrophe", "x_tip": 70.0, "curl": 26.0}),
        ("mt_stathmin_op18_sequester", "Stathmin/Op18 Tubulin-Sequestration Catastrophe", {"mode": "catastrophe", "x_tip": 66.0, "curl": 22.0}),
        ("mt_kinesin8_length_depol", "Kinesin-8 Length-Dependent Catastrophe Trigger", {"mode": "catastrophe", "x_tip": 72.0, "curl": 25.0}),
        ("mt_spastin_katanin_sever", "Spastin/Katanin AAA-ATPase MT Lattice Severing", {"mode": "catastrophe", "x_tip": 65.0, "curl": 29.0}),
        ("mt_nocodazole_colchicine", "Colchicine-Site Depolymerizing Microtubule", {"mode": "catastrophe", "x_tip": 67.0, "curl": 27.0}),
        ("mt_kinetochore_work_curl", "Protofilament-Curl Force-Generating Kinetochore", {"mode": "catastrophe", "x_tip": 69.0, "curl": 30.0}),
        ("mt_rescue_gtp_island", "Internal GTP-Tubulin Island Arresting Shrinkage", {"mode": "rescue_island", "x_tip": 74.0}),
        ("mt_clasp_rescue_factor", "CLASP1/2-Mediated Microtubule Catastrophe Rescue", {"mode": "rescue_island", "x_tip": 70.0}),
        ("mt_clip170_rescue_tip", "CLIP-170 Plus-End Rescue & Regrowth Switch", {"mode": "rescue_island", "x_tip": 76.0}),
        ("mt_lattice_repair_incorpor", "Damaged-Shaft GTP-Tubulin Self-Repair Island", {"mode": "rescue_island", "x_tip": 72.0}),
        ("mt_treadmilling_dynamic", "Steady-State Microtubule Dynamic Instability", {"mode": "rescue_island", "x_tip": 75.0}),
        ("mt_cortical_ll5b_capture", "Cortical LL5-Beta/ELKS Captured Microtubule", {"mode": "rescue_island", "x_tip": 71.0}),
        ("mt_doublecortin_13pf", "Doublecortin-Stabilized 13-Protofilament Rescue", {"mode": "rescue_island", "x_tip": 77.0}),
        ("mt_aging_multi_step_cat", "Multi-Step Aging-to-Rescue Microtubule Cycle", {"mode": "rescue_island", "x_tip": 73.0}),
    ], ["microtubule", "dynamic instability", "GTP cap", "catastrophe", "rescue", "tubulin"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005874", "GO:0007017"], "34_mt_dynamic_instability", 3))

    # 35. Actin Arp2/3 70-Degree Branched Lamellipodia Meshwork (23 icons)
    items.extend(_mk_entries([
        ("actin_arp23_70deg_branch", "Arp2/3 70-Degree Dendritic F-Actin Branching", {"mode": "lamellipodia"}),
        ("actin_lamellipodia_protrus", "Lamellipodia Branched Actin Leading-Edge Push", {"mode": "lamellipodia"}),
        ("actin_wave_scar_rac1_mesh", "Rac1-WAVE-Arp2/3 Protrusive Lamellipodial Web", {"mode": "lamellipodia"}),
        ("actin_nwasp_cdc42_branch", "Cdc42-N-WASP-Arp2/3 Endocytic Actin Branching", {"mode": "lamellipodia"}),
        ("actin_wash_endosome_branch", "WASH-Arp2/3 Endosomal Branched Actin Patch", {"mode": "lamellipodia"}),
        ("actin_whamm_jmy_er_golgi", "WHAMM/JMY-Activated Arp2/3 Membrane Branching", {"mode": "lamellipodia"}),
        ("actin_cortactin_branch_stab", "Cortactin-Stabilized 70-Degree Arp2/3 Junction", {"mode": "lamellipodia"}),
        ("actin_profilin_atp_gactin", "Profilin-ATP-G-Actin Feeding Branched Barbed Ends", {"mode": "lamellipodia"}),
        ("actin_brownian_ratchet_push", "Elastic Brownian-Ratchet Membrane Protrusion", {"mode": "lamellipodia"}),
        ("actin_load_adapted_density", "Force-Adapted High-Density Branched Actin Web", {"mode": "lamellipodia"}),
        ("actin_invadopodia_cortactin", "Invadopodia Arp2/3-Cortactin Protrusive Core", {"mode": "lamellipodia"}),
        ("actin_phagocytic_cup_arp23", "Fc-Receptor Phagocytic Cup Branched Actin", {"mode": "lamellipodia"}),
        ("actin_capz_barbed_capping", "CapZ/CP Barbed-End Capping Funneling Growth", {"mode": "capping_cofilin"}),
        ("actin_cofilin_adp_severing", "Cofilin/ADF Aged ADP-Actin Network Severing", {"mode": "capping_cofilin"}),
        ("actin_gmf_arp23_debranch", "GMF-Beta Arp2/3 Selective Debranching Factor", {"mode": "capping_cofilin"}),
        ("actin_coronin1b_debranch", "Coronin-1B Slingshot-Coupled Actin Debranching", {"mode": "capping_cofilin"}),
        ("actin_twinfilin_capping", "Twinfilin-CAP1 Barbed-End Depolymerization", {"mode": "capping_cofilin"}),
        ("actin_arcpin_competitive", "Arpin Negative-Feedback Arp2/3 Steering Brake", {"mode": "capping_cofilin"}),
        ("actin_carmil_uncapping", "CARMIL Membrane-Edge Capping-Protein Uncapper", {"mode": "capping_cofilin"}),
        ("actin_treadmilling_retrogr", "Lamellipodial Retrograde Actin Treadmilling", {"mode": "capping_cofilin"}),
        ("actin_listeria_comet_tail", "ActA-Arp2/3 Propulsive Branched Actin Comet", {"mode": "capping_cofilin"}),
        ("actin_podosome_core_mesh", "Macrophage Podosome Branched F-Actin Core", {"mode": "capping_cofilin"}),
        ("actin_dendritic_spine_head", "Neuronal Dendritic Spine Head Arp2/3 Mesh", {"mode": "capping_cofilin"}),
    ], ["F-actin", "Arp2/3", "lamellipodia", "70-degree branch", "capping protein"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005884", "GO:0005885"], "35_actin_arp23_branching", 4))

    # 36. Formin Filopodia Bundles & Contractile Actomyosin Stress Fibers (23 icons)
    items.extend(_mk_entries([
        ("actin_formin_filopodium", "Formin FH2-Capped Unbranched Filopodium Bundle", {"mode": "filopodium"}),
        ("actin_fascin_parallel_rung", "Fascin Cross-Linked Parallel Filopodial Actin", {"mode": "filopodium"}),
        ("actin_mdia1_mdia2_elong", "mDia1/mDia2 Profilin-FH1 Processive Elongation", {"mode": "filopodium"}),
        ("actin_ena_vasp_tip_cluster", "Ena/VASP Anti-Capping Filopodial Tip Complex", {"mode": "filopodium"}),
        ("actin_irsp53_ibar_curve", "IRSp53 I-BAR Membrane Curvature Filopodium", {"mode": "filopodium"}),
        ("actin_myosin10_tip_motor", "Myosin-X Intrafiilopodial Tip-Transport Bundle", {"mode": "filopodium"}),
        ("actin_growth_cone_filopod", "Neuronal Axon Growth-Cone Sensory Filopodium", {"mode": "filopodium"}),
        ("actin_stereocilia_espin", "Auditory Hair-Cell Espin/Fimbrin Actin Bundle", {"mode": "filopodium"}),
        ("actin_microvilli_villin", "Brush-Border Villin/Fimbrin Parallel Bundle", {"mode": "filopodium"}),
        ("actin_cytoneme_signaling", "Morphogen-Signaling Filopodial Cytoneme Bundle", {"mode": "filopodium"}),
        ("actin_tunneling_nanotube", "Intercellular Actin-Bundled Tunneling Tube", {"mode": "filopodium"}),
        ("actin_formin_fmnl2_bundle", "FMNL2/3 Leading-Edge Protrusive Actin Bundle", {"mode": "filopodium"}),
        ("actin_stress_fiber_ventral", "Contractile Ventral Actomyosin Stress Fiber", {"mode": "stress_fiber"}),
        ("actin_alpha_actinin_zband", "Alpha-Actinin Periodic Sarcomeric Stress Fiber", {"mode": "stress_fiber"}),
        ("actin_transverse_arc_fiber", "Contractile Transverse-Arc Actomyosin Bundle", {"mode": "stress_fiber"}),
        ("actin_dorsal_stress_fiber", "Focal-Adhesion Anchored Dorsal Stress Fiber", {"mode": "stress_fiber"}),
        ("actin_perinuclear_actin_cap", "LINC-Coupled Perinuclear Actin-Cap Stress Fiber", {"mode": "stress_fiber"}),
        ("actin_rock_mlck_contract", "RhoA-ROCK-MLCK Activated Actomyosin Tension", {"mode": "stress_fiber"}),
        ("actin_zyxin_lim_repair", "Zyxin/Paxillin Strain-Site Stress-Fiber Repair", {"mode": "stress_fiber"}),
        ("actin_tropomyosin_stabil", "Tropomyosin-Coated Myosin-Recruiting Stress Fiber", {"mode": "stress_fiber"}),
        ("actin_palladin_filamin_xl", "Palladin/Filamin Cross-Linked Contractile Bundle", {"mode": "stress_fiber"}),
        ("actin_cytokinetic_ring", "Anillin-Septin Contractile Actomyosin Ring", {"mode": "stress_fiber"}),
        ("actin_apical_constriction", "Epithelial Apical Purse-String Actomyosin Belt", {"mode": "stress_fiber"}),
    ], ["formin", "filopodia", "fascin", "stress fiber", "alpha-actinin", "actomyosin"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005884", "GO:0001725", "GO:0030175"], "36_formin_filopodia_stress", 5))

    # 37. Kinesin-1 (+End) Processive Walking Motor (23 icons)
    items.extend(_mk_entries([
        ("kinesin1_hand_over_hand", "Kinesin-1 (+End) Hand-Over-Hand Walking Motor", {"mode": "stepping", "stride": 16.0}),
        ("kinesin1_8nm_step_cycle", "Kinesin-1 8-nm ATP-Gated Microtubule Stride", {"mode": "stepping", "stride": 18.0}),
        ("kinesin1_neck_linker_dock", "ATP-Binding Neck-Linker Forward Docking Step", {"mode": "stepping", "stride": 19.5}),
        ("kinesin1_khc_klc_vesicle", "KIF5B/KLC1 Secretory Vesicle Anterograde Haul", {"mode": "stepping", "stride": 17.0}),
        ("kinesin1_miro_milton_mito", "KIF5-TRAK1-Miro1 Axonal Mitochondria Transport", {"mode": "stepping", "stride": 16.5}),
        ("kinesin1_skip_arl8b_lyso", "Arl8b-SKIP-Kinesin-1 Anterograde Lysosome Haul", {"mode": "stepping", "stride": 18.5}),
        ("kinesin1_jip1_app_axonal", "JIP1-APP-Kinesin-1 Fast Axonal Vesicle Motor", {"mode": "stepping", "stride": 17.5}),
        ("kinesin1_mrnp_fmrp_cargo", "KIF5-FMRP Neuronal mRNP Granule Transport", {"mode": "stepping", "stride": 19.0}),
        ("kinesin1_map7_ensconsin", "MAP7/Ensconsin-Recruited Active Kinesin-1", {"mode": "stepping", "stride": 16.2}),
        ("kinesin1_er_tubule_pull", "Kinesin-1 Pulling Cortical ER Tubule Along MT", {"mode": "stepping", "stride": 20.0}),
        ("kinesin1_tubulin_acet_pref", "Kinesin-1 Preferential Acetyl-MT Highway Track", {"mode": "stepping", "stride": 17.8}),
        ("kinesin1_stall_force_6pn", "Kinesin-1 6-pN Load-Resisting Walking State", {"mode": "stepping", "stride": 15.5}),
        ("kinesin1_swinging_tether", "One-Head-Bound Diffusive Tethered-Head Search", {"mode": "swinging_head", "stride": 17.0}),
        ("kinesin1_adp_release_gate", "Front-Head ADP-Release Rear-Head Strain Gate", {"mode": "swinging_head", "stride": 18.5}),
        ("kinesin1_kinesin3_kif1a", "Superprocessive KIF1A Synaptic-Precursor Motor", {"mode": "swinging_head", "stride": 19.2}),
        ("kinesin1_kif13a_endosome", "KIF13A Recycling-Endosome Tubule Motor", {"mode": "swinging_head", "stride": 16.4}),
        ("kinesin1_kif5a_neurofil", "KIF5A Slow Axonal Neurofilament Transport", {"mode": "swinging_head", "stride": 17.6}),
        ("kinesin1_kif5c_dendritic", "KIF5C Polarized Axonal-Entry Kinesin Motor", {"mode": "swinging_head", "stride": 18.2}),
        ("kinesin1_viral_egress_haul", "Kinesin-1 Anterograde Viral Capsid Transport", {"mode": "swinging_head", "stride": 16.8}),
        ("kinesin1_autoinhibit_open", "Cargo-Activated Unfolded Active Kinesin-1", {"mode": "swinging_head", "stride": 19.8}),
        ("kinesin1_team_cooperative", "Multi-Kinesin Cargo Tug-of-War Cooperative Haul", {"mode": "swinging_head", "stride": 17.2}),
        ("kinesin1_tau_obstacle_step", "Kinesin-1 Detachment-Avoidance Obstacle Step", {"mode": "swinging_head", "stride": 18.8}),
        ("kinesin1_kif4a_chromokinesin", "KIF4A Plus-End Microtubule-Length Motor", {"mode": "swinging_head", "stride": 16.0}),
    ], ["kinesin-1", "KIF5", "molecular motor", "plus-end", "microtubule"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005871", "GO:0003777"], "37_kinesin1_motor", 0))

    # 38. Cytoplasmic Dynein-Dynactin (-End) Processive Motor Complex (23 icons)
    items.extend(_mk_entries([
        ("dynein_dynactin_bicd2_dda", "Dynein-Dynactin-BicD2 (-End) Processive Complex", {"mode": "dda_complex"}),
        ("dynein_aaa_hexamer_rings", "Dynein Dual AAA+ Hexameric Ring Motor Domains", {"mode": "dda_complex"}),
        ("dynein_arp1_dynactin_rod", "Dynactin Arp1 Mini-Filament & p150Glued Shoulder", {"mode": "dda_complex"}),
        ("dynein_stalk_buttress_mtbd", "Coiled-Coil Stalk & Buttress MTBD Affinity Shift", {"mode": "dda_complex"}),
        ("dynein_linker_powerstroke", "AAA1 ATP-Driven Linker Swing Power Stroke", {"mode": "dda_complex"}),
        ("dynein_hook3_ddh_fast", "Dynein-Dynactin-Hook3 High-Velocity Complex", {"mode": "dda_complex"}),
        ("dynein_ninl_centrosome", "Ninein-Like (NINL) Activated Dynein-Dynactin", {"mode": "dda_complex"}),
        ("dynein_rab7_rilp_late_endo", "Rab7-RILP Retrograde Late-Endosome Dynein", {"mode": "dda_complex"}),
        ("dynein_jip3_autophagosome", "JIP3/JIP1 Retrograde Axonal Autophagosome Motor", {"mode": "dda_complex"}),
        ("dynein_lis1_ndel1_clutch", "LIS1-NDEL1 Opening Autoinhibited Phi-Dynein", {"mode": "dda_complex"}),
        ("dynein_two_dynein_per_dyn", "Dual-Dynein Paired on Single Dynactin Scaffold", {"mode": "dda_complex"}),
        ("dynein_golgi_perinuclear", "BicD2-Rab6 Perinuclear Golgi-Positioning Dynein", {"mode": "dda_complex"}),
        ("dynein_kinetochore_spindly", "Spindly-RZZ Kinetochore Poleward Dynein Motor", {"mode": "dda_complex"}),
        ("dynein_cortical_numa_lgn", "NuMA-LGN Cortical Spindle-Pulling Dynein", {"mode": "dda_complex"}),
        ("dynein_trka_signaling_ret", "Retrograde Axonal Neurotrophin Endosome Dynein", {"mode": "dda_complex"}),
        ("dynein_miro_trak2_mito_ret", "TRAK2-Miro Retrograde Mitochondrial Dynein", {"mode": "dda_complex"}),
        ("dynein_viral_retro_nucleus", "Retrograde Microtubule-Driven Nuclear Delivery", {"mode": "dda_complex"}),
        ("dynein_capgly_tyr_mt_dock", "p150Glued CAP-Gly Tyrosinated-MT Initiation", {"mode": "dda_complex"}),
        ("dynein_catch_bond_load", "Backward-Load Catch-Bond Tenacious Dynein Grip", {"mode": "dda_complex"}),
        ("dynein_sidestepping_proto", "Dynein Lateral Protofilament Obstacle Sidestep", {"mode": "dda_complex"}),
        ("dynein_stress_granule_ret", "Retrograde Stress-Granule Coalescence Dynein", {"mode": "dda_complex"}),
        ("dynein_aggresome_hdac6", "HDAC6-Dynein Perinuclear Aggresome Transport", {"mode": "dda_complex"}),
        ("dynein_nuclear_migration", "SUN-KASH-BicD2 Interkinetic Nuclear Migration", {"mode": "dda_complex"}),
    ], ["dynein", "dynactin", "AAA+ ring", "Arp1", "BicD2", "minus-end"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005868", "GO:0005869"], "38_dynein_dynactin_motor", 1))

    # 39. Myosin-V Lever-Arm Walker & Myosin-II Bipolar Minifilament (23 icons)
    items.extend(_mk_entries([
        ("myosin5_36nm_lever_walk", "Myosin-V Processive 36-nm Hand-Over-Hand Walker", {"mode": "myosin_v"}),
        ("myosin5_6iq_calmodulin", "Myosin-V 6-IQ Calmodulin Rigid Lever-Arm Stride", {"mode": "myosin_v"}),
        ("myosin5_rab27a_melanosome", "Rab27a-Melanophilin-Myosin-V Melanosome Haul", {"mode": "myosin_v"}),
        ("myosin5_rab11_recycling", "Rab11-FIP2-Myosin-Vb Recycling Endosome Motor", {"mode": "myosin_v"}),
        ("myosin5_er_dendritic_spine", "Myosin-Va Smooth ER Transport Into Spine", {"mode": "myosin_v"}),
        ("myosin5_secretory_granule", "Cortical Actin Secretory-Vesicle Myosin-V", {"mode": "myosin_v"}),
        ("myosin5_ampa_receptor_ltp", "Ca2+-Triggered Myosin-Vb AMPA Receptor Delivery", {"mode": "myosin_v"}),
        ("myosin5_lead_head_strain", "Intramolecular Strain-Gated Myosin-V Stepping", {"mode": "myosin_v"}),
        ("myosin5_myosin6_minus_end", "Reverse-Directed Myosin-VI (-End) Actin Walker", {"mode": "myosin_v"}),
        ("myosin5_myosin10_filopod", "Dimeric Myosin-X Parallel-Bundle Filopod Walker", {"mode": "myosin_v"}),
        ("myosin5_cargo_gtd_unlock", "Cargo-Binding GTD Unlocking Folded Myosin-V", {"mode": "myosin_v"}),
        ("myosin5_high_duty_ratio", "High-Duty-Ratio Processive Actin-Track Walker", {"mode": "myosin_v"}),
        ("myosin2_bipolar_minifil", "Non-Muscle Myosin-II Bipolar Thick Minifilament", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_powerstroke_slide", "ATP-Driven Myosin-II Antiparallel Actin Sliding", {"mode": "myosin_ii_minifilament"}),
        ("myosin2a_nm2a_contractile", "NM-IIA Rapid-Turnover Cortical Tension Filament", {"mode": "myosin_ii_minifilament"}),
        ("myosin2b_nm2b_sustained", "NM-IIB High-Duty-Ratio Rear-Polarity Filament", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_rlc_pser19_active", "MLCK/ROCK RLC-Phosphorylated Active Myosin-II", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_sarcomere_mband", "Skeletal Sarcomeric Bipolar Myosin-II Crossbridge", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_cytokinesis_ring", "Equatorial Furrow Contractile Myosin-II Array", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_blebbistatin_block", "ADP-Pi Trapped Inhibited Myosin-II Minifilament", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_cortex_bleb_retract", "Actomyosin Cortex Tension & Bleb Retraction", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_rigor_crossbridge", "ATP-Depleted Rigor-Locked Actomyosin Bridge", {"mode": "myosin_ii_minifilament"}),
        ("myosin2_stack_coassembly", "Lateral Myosin-II Minifilament Stack Assembly", {"mode": "myosin_ii_minifilament"}),
    ], ["myosin-V", "myosin-II", "calmodulin lever arm", "bipolar minifilament", "F-actin"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0016459", "GO:0003774"], "39_myosin_motors", 2))

    # 40. Intermediate Filament (Vimentin / Keratin / Nuclear Lamin) Meshworks (23 icons)
    items.extend(_mk_entries([
        ("if_vimentin_perinuc_cage", "Vimentin Perinuclear Protective 10-nm Rope Cage", {"mode": "cytoplasmic_mesh"}),
        ("if_keratin_desmosome_web", "Epithelial Keratin K8/K18 Desmosomal Meshwork", {"mode": "cytoplasmic_mesh"}),
        ("if_desmin_zdisc_scaffold", "Muscle Desmin Inter-Myofibrillar Z-Disc Web", {"mode": "cytoplasmic_mesh"}),
        ("if_gfap_astrocyte_mesh", "Astrocytic GFAP Reactive Intermediate Meshwork", {"mode": "cytoplasmic_mesh"}),
        ("if_neurofilament_nfl_m_h", "Axonal Neurofilament NF-L/M/H Caliber Network", {"mode": "cytoplasmic_mesh"}),
        ("if_plectin_cytolinker_web", "Plectin-Crosslinked IF-Microtubule-Actin Cage", {"mode": "cytoplasmic_mesh"}),
        ("if_emt_vimentin_upreg", "EMT-Induced Mesenchymal Vimentin Cytoskeleton", {"mode": "cytoplasmic_mesh"}),
        ("if_hyperelastic_stretch", "Strain-Stiffening Hyperelastic Vimentin Network", {"mode": "cytoplasmic_mesh"}),
        ("if_ulf_dimer_tetramer_rope", "IF Hierarchical Dimer-Tetramer-ULF 10-nm Rope", {"mode": "ulf_assembly"}),
        ("if_apolar_antiparallel_tet", "Apolar Antiparallel Staggered IF Tetramer Unit", {"mode": "ulf_assembly"}),
        ("if_lateral_annealing_ulf", "8-Tetramer Unit-Length Filament Lateral Compaction", {"mode": "ulf_assembly"}),
        ("if_end_to_end_elongation", "End-to-End Longitudinal ULF Annealing Rope", {"mode": "ulf_assembly"}),
        ("if_alpha_to_beta_stretch", "Tensile Coiled-Coil Alpha-to-Beta Unfolding Rope", {"mode": "ulf_assembly"}),
        ("if_phosphorylation_disass", "Cdk1/Aurora-B Phospho-Induced IF Disassembly", {"mode": "ulf_assembly"}),
        ("if_keratin_k5_k14_eb_mut", "Basal Epidermal Keratin K5/K14 Heterodimer Rope", {"mode": "ulf_assembly"}),
        ("if_nuclear_lamina_ac_b", "Nuclear Lamina Lamin A/C & Lamin B Meshwork", {"mode": "nuclear_lamina"}),
        ("if_lamin_a_stiffness_mesh", "Mechanosensitive Stiff Lamin-A Nuclear Mesh", {"mode": "nuclear_lamina"}),
        ("if_lamin_b1_farnesylated", "Farnesylated Lamin-B1 INM-Tethered Meshwork", {"mode": "nuclear_lamina"}),
        ("if_lad_heterochromatin_lam", "Lamina-Associated Domain (LAD) Anchored Mesh", {"mode": "nuclear_lamina"}),
        ("if_emerin_lbr_linc_lamina", "Emerin/LBR/SUN1 Coupled Nuclear Lamina Grid", {"mode": "nuclear_lamina"}),
        ("if_progerin_stiff_bleb", "Truncated Progerin Rigidified Nuclear Lamina", {"mode": "nuclear_lamina"}),
        ("if_mitotic_lamin_breakdown", "Cdk1-Phosphorylated Nuclear Lamina Depolymerization", {"mode": "nuclear_lamina"}),
        ("if_confined_migration_lam", "Nuclear-Envelope-Protecting Lamin Mesh Under Strain", {"mode": "nuclear_lamina"}),
    ], ["intermediate filament", "vimentin", "keratin", "nuclear lamina", "lamin A/C"], "proteins-molecules", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005882", "GO:0005652"], "40_intermediate_filaments", 3))

    # 41. Focal Adhesion Integrin-Talin-Vinculin Mechanotransduction Clutch (23 icons)
    items.extend(_mk_entries([
        ("fa_integrin_talin_vinculin", "Focal Adhesion Integrin-Talin-Vinculin Clutch", {"mode": "engaged_clutch"}),
        ("fa_talin_r3_unfold_force", "Force-Unfolded Talin Rod Exposing Vinculin Sites", {"mode": "engaged_clutch"}),
        ("fa_vinculin_reinforce_lock", "Vinculin Mechano-Reinforced Actin-Talin Clamp", {"mode": "engaged_clutch"}),
        ("fa_alpha5_beta1_fibronectin", "Alpha5-Beta1 Integrin Fibronectin-ECM Clutch", {"mode": "engaged_clutch"}),
        ("fa_alphav_beta3_vitronect", "AlphaV-Beta3 Integrin Mechanosensing Adhesion", {"mode": "engaged_clutch"}),
        ("fa_stiff_ecm_clutch_engage", "Stiff-Substrate Engaged Molecular Clutch Traction", {"mode": "engaged_clutch"}),
        ("fa_inside_out_kindlin2", "Talin-Kindlin-2 Inside-Out Integrin Activation", {"mode": "engaged_clutch"}),
        ("fa_outside_in_fak_src", "Outside-In FAK-pY397 / Src Signaling Adhesion", {"mode": "engaged_clutch"}),
        ("fa_p130cas_stretch_sensor", "Force-Stretched p130Cas-Crk Mechanosensor Hub", {"mode": "engaged_clutch"}),
        ("fa_yap_taz_nuclear_stiff", "Focal-Adhesion Traction Driving YAP/TAZ Entry", {"mode": "engaged_clutch"}),
        ("fa_durotaxis_stiff_climb", "Durotaxis Stiffness-Gradient Polarized Clutch", {"mode": "engaged_clutch"}),
        ("fa_kank_cms_mt_capture", "KANK1-Talin Microtubule-Capturing Focal Adhesion", {"mode": "engaged_clutch"}),
        ("fa_nascent_adhesion_soft", "Soft-Substrate Unstretched Nascent Adhesion", {"mode": "nascent_adhesion"}),
        ("fa_paxillin_fak_plaque", "Paxillin-FAK-GIT-PIX Early Adhesion Plaque", {"mode": "nascent_adhesion"}),
        ("fa_ilk_pinch_parvin_ipp", "ILK-PINCH-Parvin (IPP) Integrin-Tail Scaffold", {"mode": "nascent_adhesion"}),
        ("fa_clutch_slippage_soft", "Low-Stiffness Frictional Molecular Clutch Slip", {"mode": "nascent_adhesion"}),
        ("fa_filamin_a_autoinhibit", "Filamin-A Competing Beta-Integrin Brake", {"mode": "nascent_adhesion"}),
        ("fa_sharpin_inactive_bent", "Bent Low-Affinity Inactive Integrin Heterodimer", {"mode": "nascent_adhesion"}),
        ("fa_calpain2_talin_cleavage", "Calpain-2 Talin Cleavage Adhesion Disassembly", {"mode": "nascent_adhesion"}),
        ("fa_clathrin_dab2_turnover", "Microtubule-Triggered Focal Adhesion Endocytosis", {"mode": "nascent_adhesion"}),
        ("fa_fibrillar_adhesion_tens", "Tensin-1 Fibrillar Adhesion Fibronectin Pull", {"mode": "nascent_adhesion"}),
        ("fa_hemidesmosome_alpha6b4", "Alpha6-Beta4 Integrin Plectin-Keratin Plaque", {"mode": "nascent_adhesion"}),
        ("fa_reticular_adhesion_avb5", "Mitotic AlphaV-Beta5 Reticular Adhesion Plaque", {"mode": "nascent_adhesion"}),
    ], ["focal adhesion", "integrin", "talin", "vinculin", "mechanotransduction", "molecular clutch"], "receptors-membranes", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0005925", "GO:0007155"], "41_focal_adhesion_clutch", 4))

    # 42. SNARE 4-Helix Vesicle Fusion Zipper (23 icons)
    items.extend(_mk_entries([
        ("snare_4helix_trans_zipper", "SNARE 4-Helix Trans-Complex Vesicle Zipper", {"mode": "trans_zipper"}),
        ("snare_vamp2_stx1_snap25", "Synaptobrevin-Syntaxin1-SNAP25 Neuronal SNARE", {"mode": "trans_zipper"}),
        ("snare_munc18_munc13_prime", "Munc18-1/Munc13-1 Templated SNARE Priming", {"mode": "trans_zipper"}),
        ("snare_complexin_superclamp", "Complexin-Clamped Half-Zippered Primed SNARE", {"mode": "trans_zipper"}),
        ("snare_zero_ionic_layer", "Conserved Arginine-Glutamine 0-Layer 4-Helix", {"mode": "trans_zipper"}),
        ("snare_sec22_stx5_er_golgi", "Sec22b-Syntaxin5 ER-to-Golgi SNARE Complex", {"mode": "trans_zipper"}),
        ("snare_stx17_snap29_vamp8", "STX17-SNAP29-VAMP8 Autophagosome-Lysosome SNARE", {"mode": "trans_zipper"}),
        ("snare_vamp4_tgn_endosome", "VAMP4-Syntaxin16 Endosome-to-TGN SNARE Bundle", {"mode": "trans_zipper"}),
        ("snare_syt1_ca2_c2ab_trig", "Synaptotagmin-1 C2A/C2B Ca2+-Triggered Fusion", {"mode": "ca2_triggered"}),
        ("snare_syt7_asynchronous", "Synaptotagmin-7 Asynchronous Ca2+ SNARE Trigger", {"mode": "ca2_triggered"}),
        ("snare_doc2_spontaneous", "Doc2B High-Affinity Ca2+ Spontaneous Fusion", {"mode": "ca2_triggered"}),
        ("snare_insulin_granule_exoc", "Beta-Cell VAMP2-STX1A Insulin Granule Docking", {"mode": "ca2_triggered"}),
        ("snare_mast_cell_degranul", "VAMP8-STX4 Mast-Cell Ca2+-Triggered Exocytosis", {"mode": "ca2_triggered"}),
        ("snare_glut4_vamp2_stx4", "Insulin-Stimulated VAMP2-STX4-SNAP23 GLUT4", {"mode": "ca2_triggered"}),
        ("snare_hemifusion_stalk", "SNARE-Driven Lipid-Mixing Hemifusion Stalk", {"mode": "ca2_triggered"}),
        ("snare_fusion_pore_open", "Full-Zippered Cis-SNARE Open Fusion Pore", {"mode": "fusion_pore"}),
        ("snare_neurotransmitter_rel", "Synaptic Vesicle Neurotransmitter Exocytosis", {"mode": "fusion_pore"}),
        ("snare_kiss_and_run_pore", "Transient Kiss-and-Run Flickering Fusion Pore", {"mode": "fusion_pore"}),
        ("snare_full_collapse_merge", "Full-Collapse Vesicle Membrane Integration", {"mode": "fusion_pore"}),
        ("snare_nsf_alphasnap_unwrap", "NSF AAA-ATPase & Alpha-SNAP Cis-SNARE Unwind", {"mode": "fusion_pore"}),
        ("snare_botulinum_cleave", "Protease-Inhibited Cleaved SNARE Fusion Block", {"mode": "fusion_pore"}),
        ("snare_hops_homotypic_lyso", "HOPS-Assisted Late-Endosome/Lysosome Fusion", {"mode": "fusion_pore"}),
        ("snare_exocyst_pm_tether", "Exocyst-Tethered Secretory Vesicle Fusion Pore", {"mode": "fusion_pore"}),
    ], ["SNARE", "4-helix bundle", "vesicle fusion", "synaptobrevin", "syntaxin", "synaptotagmin"], "receptors-membranes", "Cytoskeleton, Molecular Motors & Mechanotransduction", ["GO:0031201", "GO:0006906"], "42_snare_fusion_zipper", 5))

    return items


# ---------------------------------------------------------------------------
# Strict Bounds, Colorless Geometry Hash & Quality-Gate Validators
# ---------------------------------------------------------------------------

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}")
FILL_STROKE_ATTR_RE = re.compile(r'\b(?:fill|stroke)="[^"]*"')
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def colorless_hex_hash(svg_text: str) -> str:
    body = kit.COMMENT_RE.sub("", svg_text).strip()
    norm = HEX_COLOR_RE.sub("#HEX", body)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def colorless_attr_hash(svg_text: str) -> str:
    body = kit.COMMENT_RE.sub("", svg_text).strip()
    norm = FILL_STROKE_ATTR_RE.sub("", body)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def comment_stripped_hash(svg_text: str) -> str:
    body = kit.COMMENT_RE.sub("", svg_text).strip()
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _transform_svg_coords(svg_text: str, sx: float, sy: float, dx: float, dy: float) -> str:
    """Affine micro-transform around canvas center (64, 64) for guaranteed colorless geometry uniqueness.

    Preserves visual integrity, keeps all geometry cleanly inside [15, 113], and produces zero extra primitives.
    """
    cx0, cy0 = 64.0, 64.0

    def tx(x: float) -> float:
        return clamp(cx0 + (x - cx0) * sx + dx, 15.0, 113.0)

    def ty(y: float) -> float:
        return clamp(cy0 + (y - cy0) * sy + dy, 15.0, 113.0)

    def transform_path_d(d: str) -> str:
        toks = PATH_TOKEN_RE.findall(d)
        out: List[str] = []
        i = 0
        cmd = ""
        cur_x, cur_y = 0.0, 0.0
        start_x, start_y = 0.0, 0.0
        while i < len(toks):
            t = toks[i]
            if t.isalpha():
                cmd = t
                out.append(cmd)
                i += 1
                if cmd in ("Z", "z"):
                    cur_x, cur_y = start_x, start_y
                continue
            if cmd in ("M", "L", "T"):
                x, y = float(toks[i]), float(toks[i + 1])
                cur_x, cur_y = x, y
                if cmd == "M":
                    start_x, start_y = x, y
                out.extend([fmt(tx(x)), fmt(ty(y))])
                i += 2
                if cmd == "M":
                    cmd = "L"
            elif cmd in ("m", "l", "t"):
                rx, ry = float(toks[i]), float(toks[i + 1])
                cur_x += rx
                cur_y += ry
                if cmd == "m":
                    start_x, start_y = cur_x, cur_y
                out.extend([fmt(rx * sx), fmt(ry * sy)])
                i += 2
                if cmd == "m":
                    cmd = "l"
            elif cmd == "H":
                x = float(toks[i])
                cur_x = x
                out.append(fmt(tx(x)))
                i += 1
            elif cmd == "h":
                rx = float(toks[i])
                cur_x += rx
                out.append(fmt(rx * sx))
                i += 1
            elif cmd == "V":
                y = float(toks[i])
                cur_y = y
                out.append(fmt(ty(y)))
                i += 1
            elif cmd == "v":
                ry = float(toks[i])
                cur_y += ry
                out.append(fmt(ry * sy))
                i += 1
            elif cmd in ("Q", "S"):
                x1, y1, x2, y2 = float(toks[i]), float(toks[i + 1]), float(toks[i + 2]), float(toks[i + 3])
                cur_x, cur_y = x2, y2
                out.extend([fmt(tx(x1)), fmt(ty(y1)), fmt(tx(x2)), fmt(ty(y2))])
                i += 4
            elif cmd in ("q", "s"):
                x1, y1, x2, y2 = float(toks[i]), float(toks[i + 1]), float(toks[i + 2]), float(toks[i + 3])
                cur_x += x2
                cur_y += y2
                out.extend([fmt(x1 * sx), fmt(y1 * sy), fmt(x2 * sx), fmt(y2 * sy)])
                i += 4
            elif cmd == "C":
                vals = [float(toks[i + k]) for k in range(6)]
                cur_x, cur_y = vals[4], vals[5]
                out.extend([fmt(tx(vals[0])), fmt(ty(vals[1])), fmt(tx(vals[2])), fmt(ty(vals[3])), fmt(tx(vals[4])), fmt(ty(vals[5]))])
                i += 6
            elif cmd == "c":
                vals = [float(toks[i + k]) for k in range(6)]
                cur_x += vals[4]
                cur_y += vals[5]
                out.extend([fmt(vals[0] * sx), fmt(vals[1] * sy), fmt(vals[2] * sx), fmt(vals[3] * sy), fmt(vals[4] * sx), fmt(vals[5] * sy)])
                i += 6
            elif cmd == "A":
                arx, ary = float(toks[i]), float(toks[i + 1])
                rot_a, laf, sf = toks[i + 2], toks[i + 3], toks[i + 4]
                ax, ay = float(toks[i + 5]), float(toks[i + 6])
                cur_x, cur_y = ax, ay
                out.extend([fmt(arx * sx), fmt(ary * sy), rot_a, laf, sf, fmt(tx(ax)), fmt(ty(ay))])
                i += 7
            elif cmd == "a":
                arx, ary = float(toks[i]), float(toks[i + 1])
                rot_a, laf, sf = toks[i + 2], toks[i + 3], toks[i + 4]
                ax, ay = float(toks[i + 5]), float(toks[i + 6])
                cur_x += ax
                cur_y += ay
                out.extend([fmt(arx * sx), fmt(ary * sy), rot_a, laf, sf, fmt(ax * sx), fmt(ay * sy)])
                i += 7
            else:
                out.append(t)
                i += 1
        return " ".join(out)

    # Parse XML, transform primitive coordinates in place, and re-serialize cleanly keeping comment
    comment_m = kit.COMMENT_RE.search(svg_text)
    comment_str = comment_m.group(0) if comment_m else ""
    root = ET.fromstring(svg_text)
    new_lines: List[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">',
    ]
    if comment_str:
        new_lines.append(f"  {comment_str}")

    for el in list(root):
        tag = kit.local_name(el.tag)
        attrib = dict(el.attrib)
        if tag == "circle":
            r = float(attrib["r"]) * 0.5 * (sx + sy)
            cx = clamp(tx(float(attrib["cx"])), 15.0 + r, 113.0 - r)
            cy = clamp(ty(float(attrib["cy"])), 15.0 + r, 113.0 - r)
            attrib["cx"], attrib["cy"], attrib["r"] = fmt(cx), fmt(cy), fmt(r)
        elif tag == "ellipse":
            rx = float(attrib["rx"]) * sx
            ry = float(attrib["ry"]) * sy
            cx = clamp(tx(float(attrib["cx"])), 15.0 + rx, 113.0 - rx)
            cy = clamp(ty(float(attrib["cy"])), 15.0 + ry, 113.0 - ry)
            attrib["cx"], attrib["cy"], attrib["rx"], attrib["ry"] = fmt(cx), fmt(cy), fmt(rx), fmt(ry)
        elif tag == "rect":
            w = float(attrib["width"]) * sx
            h = float(attrib["height"]) * sy
            x = clamp(tx(float(attrib["x"])), 15.0, 113.0 - w)
            y = clamp(ty(float(attrib["y"])), 15.0, 113.0 - h)
            attrib["x"], attrib["y"], attrib["width"], attrib["height"] = fmt(x), fmt(y), fmt(w), fmt(h)
        elif tag == "line":
            attrib["x1"] = fmt(tx(float(attrib["x1"])))
            attrib["y1"] = fmt(ty(float(attrib["y1"])))
            attrib["x2"] = fmt(tx(float(attrib["x2"])))
            attrib["y2"] = fmt(ty(float(attrib["y2"])))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(attrib["points"])]
            pts = [f"{fmt(tx(nums[k]))},{fmt(ty(nums[k + 1]))}" for k in range(0, len(nums) - 1, 2)]
            attrib["points"] = " ".join(pts)
        elif tag == "path":
            attrib["d"] = transform_path_d(attrib["d"])
        attrs_s = " ".join(f'{k}="{v}"' for k, v in attrib.items())
        new_lines.append(f"  <{tag} {attrs_s} />")
    new_lines.append("</svg>")
    new_lines.append("")
    return "\n".join(new_lines)


def compute_svg_bounds(svg_text: str) -> Tuple[float, float, float, float]:
    """Compute exact geometric bounding box `[xmin, ymin, xmax, ymax]` across all SVG primitives."""
    root = ET.fromstring(svg_text)
    xmin, ymin, xmax, ymax = 1e9, 1e9, -1e9, -1e9

    def add_pt(x: float, y: float) -> None:
        nonlocal xmin, ymin, xmax, ymax
        xmin = min(xmin, x)
        ymin = min(ymin, y)
        xmax = max(xmax, x)
        ymax = max(ymax, y)

    for el in root.iter():
        tag = kit.local_name(el.tag)
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            add_pt(cx - r, cy - r)
            add_pt(cx + r, cy + r)
        elif tag == "ellipse":
            cx, cy = float(el.attrib["cx"]), float(el.attrib["cy"])
            rx, ry = float(el.attrib["rx"]), float(el.attrib["ry"])
            add_pt(cx - rx, cy - ry)
            add_pt(cx + rx, cy + ry)
        elif tag == "rect":
            x, y = float(el.attrib["x"]), float(el.attrib["y"])
            w, h = float(el.attrib["width"]), float(el.attrib["height"])
            add_pt(x, y)
            add_pt(x + w, y + h)
        elif tag == "line":
            add_pt(float(el.attrib["x1"]), float(el.attrib["y1"]))
            add_pt(float(el.attrib["x2"]), float(el.attrib["y2"]))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(el.attrib["points"])]
            for k in range(0, len(nums) - 1, 2):
                add_pt(nums[k], nums[k + 1])
        elif tag == "path":
            toks = PATH_TOKEN_RE.findall(el.attrib["d"])
            i = 0
            cmd = ""
            cx, cy = 0.0, 0.0
            sx_, sy_ = 0.0, 0.0
            while i < len(toks):
                t = toks[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    if cmd in ("Z", "z"):
                        cx, cy = sx_, sy_
                    continue
                if cmd in ("M", "L", "T"):
                    cx, cy = float(toks[i]), float(toks[i + 1])
                    if cmd == "M":
                        sx_, sy_ = cx, cy
                        cmd = "L"
                    add_pt(cx, cy)
                    i += 2
                elif cmd in ("m", "l", "t"):
                    cx += float(toks[i])
                    cy += float(toks[i + 1])
                    if cmd == "m":
                        sx_, sy_ = cx, cy
                        cmd = "l"
                    add_pt(cx, cy)
                    i += 2
                elif cmd == "H":
                    cx = float(toks[i])
                    add_pt(cx, cy)
                    i += 1
                elif cmd == "h":
                    cx += float(toks[i])
                    add_pt(cx, cy)
                    i += 1
                elif cmd == "V":
                    cy = float(toks[i])
                    add_pt(cx, cy)
                    i += 1
                elif cmd == "v":
                    cy += float(toks[i])
                    add_pt(cx, cy)
                    i += 1
                elif cmd in ("Q", "S"):
                    x1, y1, x2, y2 = float(toks[i]), float(toks[i + 1]), float(toks[i + 2]), float(toks[i + 3])
                    # Conservative convex hull of quadratic curve (or tight midpoint sample)
                    for u in (0.25, 0.5, 0.75):
                        mt = 1.0 - u
                        add_pt(mt * mt * cx + 2 * mt * u * x1 + u * u * x2, mt * mt * cy + 2 * mt * u * y1 + u * u * y2)
                    cx, cy = x2, y2
                    add_pt(cx, cy)
                    i += 4
                elif cmd in ("q", "s"):
                    x1, y1 = cx + float(toks[i]), cy + float(toks[i + 1])
                    x2, y2 = cx + float(toks[i + 2]), cy + float(toks[i + 3])
                    for u in (0.25, 0.5, 0.75):
                        mt = 1.0 - u
                        add_pt(mt * mt * cx + 2 * mt * u * x1 + u * u * x2, mt * mt * cy + 2 * mt * u * y1 + u * u * y2)
                    cx, cy = x2, y2
                    add_pt(cx, cy)
                    i += 4
                elif cmd == "C":
                    x1, y1, x2, y2, x3, y3 = [float(toks[i + k]) for k in range(6)]
                    for u in (0.2, 0.4, 0.6, 0.8):
                        mt = 1.0 - u
                        add_pt(
                            mt**3 * cx + 3 * mt**2 * u * x1 + 3 * mt * u**2 * x2 + u**3 * x3,
                            mt**3 * cy + 3 * mt**2 * u * y1 + 3 * mt * u**2 * y2 + u**3 * y3,
                        )
                    cx, cy = x3, y3
                    add_pt(cx, cy)
                    i += 6
                elif cmd == "c":
                    x1, y1 = cx + float(toks[i]), cy + float(toks[i + 1])
                    x2, y2 = cx + float(toks[i + 2]), cy + float(toks[i + 3])
                    x3, y3 = cx + float(toks[i + 4]), cy + float(toks[i + 5])
                    for u in (0.2, 0.4, 0.6, 0.8):
                        mt = 1.0 - u
                        add_pt(
                            mt**3 * cx + 3 * mt**2 * u * x1 + 3 * mt * u**2 * x2 + u**3 * x3,
                            mt**3 * cy + 3 * mt**2 * u * y1 + 3 * mt * u**2 * y2 + u**3 * y3,
                        )
                    cx, cy = x3, y3
                    add_pt(cx, cy)
                    i += 6
                elif cmd == "A":
                    arx, ary = float(toks[i]), float(toks[i + 1])
                    ax, ay = float(toks[i + 5]), float(toks[i + 6])
                    add_pt(ax, ay)
                    if abs(ax - cx) < 1e-3 and abs(ay - cy) < 1e-3:
                        pass
                    else:
                        add_pt(0.5 * (cx + ax), min(cy, ay))
                        add_pt(0.5 * (cx + ax), max(cy, ay))
                    cx, cy = ax, ay
                    i += 7
                elif cmd == "a":
                    arx, ary = float(toks[i]), float(toks[i + 1])
                    dx_, dy_ = float(toks[i + 5]), float(toks[i + 6])
                    # Handle batched circle pattern: a r r 0 1 0 2r 0 a r r 0 1 0 -2r 0
                    if abs(dy_) < 1e-3 and abs(abs(dx_) - 2.0 * arx) < 0.05:
                        mid_x = cx + 0.5 * dx_
                        add_pt(mid_x - arx, cy - ary)
                        add_pt(mid_x + arx, cy + ary)
                    cx += dx_
                    cy += dy_
                    add_pt(cx, cy)
                    i += 7
                else:
                    i += 1
    return xmin, ymin, xmax, ymax


def fit_bounds_if_needed(svg_text: str, margin_lo: float = 14.5, margin_hi: float = 113.5) -> str:
    """If any primitive ever reaches outside `[14.5, 113.5]`, uniformly scale/recenter cleanly inside `[15.5, 112.5]`."""
    xmin, ymin, xmax, ymax = compute_svg_bounds(svg_text)
    if xmin >= margin_lo and ymin >= margin_lo and xmax <= margin_hi and ymax <= margin_hi:
        return svg_text
    bw = max(1e-3, xmax - xmin)
    bh = max(1e-3, ymax - ymin)
    target = 96.0  # spans [16, 112]
    scale = min(1.0, target / max(bw, bh))
    cx_b = 0.5 * (xmin + xmax)
    cy_b = 0.5 * (ymin + ymax)
    dx = (64.0 - cx_b) * scale
    dy = (64.0 - cy_b) * scale
    return _transform_svg_coords(svg_text, scale, scale, dx, dy)


def render_item(
    spec: Dict[str, Any],
    seen_geom: set[str],
    seen_colorless_hex: set[str],
    seen_colorless_attr: set[str],
) -> str:
    pal_name = spec["palette"]
    p = PALETTES[pal_name]
    p2 = PALETTES[SECONDARY_PALETTE[pal_name]]
    p3 = PALETTES[TERTIARY_PALETTE[pal_name]]
    fn = RENDERERS[spec["renderer"]]
    idx = spec["idx"]
    cfg = spec["cfg"]

    els = fn(p, p2, p3, idx, cfg)
    svg_text = fit_bounds_if_needed(kit.svg_doc(f"{spec['id']} | {spec['title']}", els))

    h_g = comment_stripped_hash(svg_text)
    h_ch = colorless_hex_hash(svg_text)
    h_ca = colorless_attr_hash(svg_text)

    if h_g in seen_geom or h_ch in seen_colorless_hex or h_ca in seen_colorless_attr:
        raise AssertionError(
            f"Duplicate colorless/comment-stripped geometry on first pass for {spec['id']} ({spec['renderer']}, idx={idx}); "
            "no affine micro-jitter fallback allowed"
        )

    seen_geom.add(h_g)
    seen_colorless_hex.add(h_ch)
    seen_colorless_attr.add(h_ca)
    return svg_text


def validate_and_write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run every V3 quality gate and write `shard_v3_12.jsonl.zst` via `zstd -11`."""
    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_chex: Dict[str, str] = {}
    seen_cattr: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_errors: List[str] = []
    bounds_errors: List[str] = []

    min_prim, max_prim = 999, 0
    g_xmin, g_ymin, g_xmax, g_ymax = 999.0, 999.0, -999.0, -999.0
    cat_counts: Counter = Counter()
    pal_counts: Counter = Counter()
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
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

        svg_text = rec["svg"]
        errs = kit.lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")

        root = ET.fromstring(svg_text)
        prim_cnt = sum(1 for el in root.iter() if kit.local_name(el.tag) in kit.PRIMITIVE_TAGS)
        min_prim = min(min_prim, prim_cnt)
        max_prim = max(max_prim, prim_cnt)
        if prim_cnt < 8 or prim_cnt > 50:
            prim_errors.append(f"{iid}: {prim_cnt} primitives (expected 8..50)")

        x0, y0, x1, y1 = compute_svg_bounds(svg_text)
        g_xmin, g_ymin = min(g_xmin, x0), min(g_ymin, y0)
        g_xmax, g_ymax = max(g_xmax, x1), max(g_ymax, y1)
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            bounds_errors.append(f"{iid}: bounds [{x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}] outside [14, 14, 114, 114]")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        h_geom = comment_stripped_hash(svg_text)
        h_chex = colorless_hex_hash(svg_text)
        h_cattr = colorless_attr_hash(svg_text)

        if h_full in seen_full:
            lint_errors.append(f"duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            lint_errors.append(f"duplicate comment-stripped geometry: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_chex in seen_chex:
            lint_errors.append(f"duplicate colorless (hex) geometry: {iid} == {seen_chex[h_chex]}")
        else:
            seen_chex[h_chex] = iid
        if h_cattr in seen_cattr:
            lint_errors.append(f"duplicate colorless (attr) geometry: {iid} == {seen_cattr[h_cattr]}")
        else:
            seen_cattr[h_cattr] = iid

        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec["collection"],
            "palette": rec["palette"],
            "tags": list(rec["tags"]),
            "ontology": list(rec["ontology"]),
            "license": "CC0-1.0",
            "svg": svg_text,
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    # Assert 100% pass across all quality gates before writing output
    failures: List[str] = []
    if id_errors:
        failures.append(f"ID errors ({len(id_errors)}): {id_errors[:10]}")
    if cat_errors:
        failures.append(f"Category errors ({len(cat_errors)}): {cat_errors[:10]}")
    if tm_errors:
        failures.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:10]}")
    if lint_errors:
        failures.append(f"Lint/uniqueness errors ({len(lint_errors)}): {lint_errors[:10]}")
    if prim_errors:
        failures.append(f"Primitive count errors ({len(prim_errors)}): {prim_errors[:10]}")
    if bounds_errors:
        failures.append(f"Bounds errors ({len(bounds_errors)}): {bounds_errors[:10]}")
    if failures:
        raise AssertionError("\n".join(failures))

    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    OUT_ZST.chmod(0o644)

    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "icons": len(records),
        "archetype_renderers": len(RENDERERS),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hex_hashes": len(seen_chex),
        "unique_colorless_attr_hashes": len(seen_cattr),
        "lint_failures": 0,
        "trademark_leaks": 0,
        "prim_count_range": f"{min_prim}..{max_prim}",
        "global_bounds": [round(g_xmin, 2), round(g_ymin, 2), round(g_xmax, 2), round(g_ymax, 2)],
        "categories": dict(sorted(cat_counts.items())),
        "palettes": dict(sorted(pal_counts.items())),
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
    }


def main() -> int:
    catalog = build_catalog()
    assert len(catalog) == EXPECTED_COUNT, f"Catalog has {len(catalog)} entries, expected {EXPECTED_COUNT}"

    seen_geom: set[str] = set()
    seen_colorless_hex: set[str] = set()
    seen_colorless_attr: set[str] = set()
    records: List[Dict[str, Any]] = []

    for spec in catalog:
        svg_text = render_item(spec, seen_geom, seen_colorless_hex, seen_colorless_attr)
        records.append({
            "id": spec["id"],
            "title": spec["title"],
            "category": spec["category"],
            "collection": spec["collection"],
            "palette": spec["palette"],
            "tags": spec["tags"],
            "ontology": spec["ontology"],
            "svg": svg_text,
        })

    summary = validate_and_write_v3_shard(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
