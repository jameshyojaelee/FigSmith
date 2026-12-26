#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 04:
RNA Therapeutics, Synthetic Biology & Riboswitches (`fs_ed_rn3_*`).

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific icons
across 40 genuinely distinct, scientifically accurate geometric archetype renderers,
outputting:
  corpus/editorial_scientific/expansion_v3/shard_v3_04.jsonl.zst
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
import svg_kit as kit
from svg_kit import PALETTES, TISSUE_HEXES, WHITE_LUMEN, fmt

PREFIX = "fs_ed_rn3_"
DOMAIN_TITLE = "RNA Therapeutics, Synthetic Biology & Riboswitches"
SHARD_INDEX = 4
EXPECTED_COUNT = 1000
OUT_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = OUT_DIR / "shard_v3_04.jsonl.zst"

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
    "lab_graphite": "sage_teal",
}

TERTIARY_PALETTE: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "slate_blue",
    "dusty_plum": "terracotta",
    "lab_graphite": "muted_ochre",
}


# ---------------------------------------------------------------------------
# Geometric & Domain-Specific RNA / SynBio Drawing Primitives
# All coordinates clamped comfortably within [15.5, 112.5] -> strict [14, 114]
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 15.5, hi: float = 112.5) -> float:
    return max(lo, min(hi, v))


def cpt(x: float, y: float, lo: float = 15.5, hi: float = 112.5) -> Tuple[float, float]:
    return (clamp(x, lo, hi), clamp(y, lo, hi))


def path_poly(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    p0 = cpt(pts[0][0], pts[0][1])
    head = f"M {fmt(p0[0])} {fmt(p0[1])}"
    body = " ".join(f"L {fmt(clamp(x))} {fmt(clamp(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}".strip()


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
    bx, by = x - dx * size, y - dy * size
    pts = [
        cpt(x, y),
        cpt(bx + nx * size * 0.52, by + ny * size * 0.52),
        cpt(bx - nx * size * 0.52, by - ny * size * 0.52),
    ]
    return kit.polygon(pts, fill=fill, stroke=stroke, sw=sw, role="detail")


def tbar(
    x: float,
    y: float,
    dx: float,
    dy: float,
    half_w: float,
    stroke: str,
    sw: float = 1.4,
) -> str:
    """Blunt T-bar repression terminus perpendicular to (dx, dy)."""
    L = math.hypot(dx, dy)
    if L < 1e-6:
        dx, dy = 1.0, 0.0
    else:
        dx, dy = dx / L, dy / L
    nx, ny = -dy, dx
    return kit.line(
        clamp(x - nx * half_w),
        clamp(y - ny * half_w),
        clamp(x + nx * half_w),
        clamp(y + ny * half_w),
        stroke=stroke,
        sw=sw,
        role="contour",
    )


def rna_wave_path(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    cycles: float,
    phase: float = 0.0,
    steps: int = 26,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return ""
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append(cpt(x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    return path_poly(pts, closed=False)


def rna_hairpin(
    bx: float,
    by: float,
    angle_deg: float,
    stem_len: float,
    half_w: float,
    loop_r: float,
    n_rungs: int,
    p: Dict[str, str],
    *,
    fill_loop: str | None = None,
    sw: float = 1.4,
) -> List[str]:
    """Arbitrary-angle RNA stem-loop hairpin with Watson-Crick rungs and circular apical loop (2-3 primitives)."""
    ang = math.radians(angle_deg)
    tx, ty = math.cos(ang), math.sin(ang)
    nx, ny = -ty, tx
    lx0, ly0 = bx - nx * half_w, by - ny * half_w
    rx0, ry0 = bx + nx * half_w, by + ny * half_w
    lx1, ly1 = lx0 + tx * stem_len, ly0 + ty * stem_len
    rx1, ry1 = rx0 + tx * stem_len, ry0 + ty * stem_len
    # Center of apical loop shifted slightly past stem end so loop joins smoothly
    lr = max(loop_r, half_w + 1.2)
    d_off = math.sqrt(max(0.25, lr * lr - half_w * half_w))
    lcx = bx + tx * (stem_len + d_off)
    lcy = by + ty * (stem_len + d_off)
    # Build polyline around apical loop from left top to right top
    a_left = math.atan2(ly1 - lcy, lx1 - lcx)
    a_right = math.atan2(ry1 - lcy, rx1 - lcx)
    # Sweep long way (~240-300 deg) around loop exterior
    da = (a_right - a_left) % (2.0 * math.pi)
    if da < math.pi:
        # We want the major arc (passing through direction +ang)
        da = da - 2.0 * math.pi
    n_arc = 14
    pts: List[Tuple[float, float]] = [cpt(lx0, ly0), cpt(lx1, ly1)]
    for k in range(1, n_arc):
        ak = a_left + da * (k / n_arc)
        pts.append(cpt(lcx + lr * math.cos(ak), lcy + lr * math.sin(ak)))
    pts.extend([cpt(rx1, ry1), cpt(rx0, ry0)])

    els: List[str] = []
    if fill_loop:
        # Closed subtle fill inside loop
        loop_pts = pts[1:-1]
        els.append(kit.path(path_poly(loop_pts, closed=True), fill=fill_loop, stroke="none"))
    # Batched Watson-Crick base-pair rungs
    rungs: List[str] = []
    for k in range(max(2, n_rungs)):
        u = (k + 0.5) / max(2, n_rungs)
        ax, ay = clamp(lx0 + tx * stem_len * u), clamp(ly0 + ty * stem_len * u)
        zx, zy = clamp(rx0 + tx * stem_len * u), clamp(ry0 + ty * stem_len * u)
        rungs.append(f"M {fmt(ax)} {fmt(ay)} L {fmt(zx)} {fmt(zy)}")
    if rungs:
        els.append(kit.path(" ".join(rungs), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    els.append(kit.path(path_poly(pts, closed=False), fill="none", stroke=p["stroke"], sw=sw, role="contour"))
    return els


def rna_duplex(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    half_w: float,
    n_rungs: int,
    p_top: Dict[str, str],
    p_bot: Dict[str, str],
    *,
    overhang_top_r: float = 0.0,
    overhang_bot_l: float = 0.0,
    sw: float = 1.4,
    fill_band: str | None = None,
) -> List[str]:
    """Crisp A-form RNA duplex with distinct sense/antisense strands, overhangs, and rungs (3-4 primitives)."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return []
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    t1 = cpt(x1 - nx * half_w, y1 - ny * half_w)
    t2 = cpt(x2 + tx * overhang_top_r - nx * half_w, y2 + ty * overhang_top_r - ny * half_w)
    b1 = cpt(x1 - tx * overhang_bot_l + nx * half_w, y1 - ty * overhang_bot_l + ny * half_w)
    b2 = cpt(x2 + nx * half_w, y2 + ny * half_w)

    els: List[str] = []
    if fill_band:
        bp = [
            cpt(x1 - nx * half_w, y1 - ny * half_w),
            cpt(x2 - nx * half_w, y2 - ny * half_w),
            cpt(x2 + nx * half_w, y2 + ny * half_w),
            cpt(x1 + nx * half_w, y1 + ny * half_w),
        ]
        els.append(kit.polygon(bp, fill=fill_band, stroke="none"))
    rungs: List[str] = []
    for k in range(max(2, n_rungs)):
        u = (k + 0.5) / max(2, n_rungs)
        mx, my = x1 + u * dx, y1 + u * dy
        rungs.append(
            f"M {fmt(clamp(mx - nx * (half_w - 0.5)))} {fmt(clamp(my - ny * (half_w - 0.5)))} "
            f"L {fmt(clamp(mx + nx * (half_w - 0.5)))} {fmt(clamp(my + ny * (half_w - 0.5)))}"
        )
    els.append(kit.path(" ".join(rungs), fill="none", stroke=p_top["shade"], sw=0.95, role="detail"))
    els.append(kit.line(t1[0], t1[1], t2[0], t2[1], stroke=p_top["stroke"], sw=sw, role="contour"))
    els.append(kit.line(b1[0], b1[1], b2[0], b2[1], stroke=p_bot["stroke"], sw=sw, role="contour"))
    return els


def sbol_promoter(x: float, y: float, h: float, w: float, stroke: str, fill: str, flip: bool = False) -> List[str]:
    """SBOL bent promoter arrow rising from (x, y) on DNA baseline."""
    d_sign = -1.0 if flip else 1.0
    tip_x = clamp(x + d_sign * w)
    top_y = clamp(y - h)
    d = f"M {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(clamp(x))} {fmt(top_y)} L {fmt(tip_x)} {fmt(top_y)}"
    return [
        kit.path(d, fill="none", stroke=stroke, sw=1.35, role="contour"),
        arrow_head(tip_x, top_y, d_sign, 0.0, 4.0, fill, stroke, sw=0.95),
    ]


def sbol_terminator(x: float, y: float, h: float, half_w: float, stroke: str) -> str:
    """SBOL T-shaped transcriptional terminator rising from (x, y)."""
    ty = clamp(y - h)
    d = (
        f"M {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(clamp(x))} {fmt(ty)} "
        f"M {fmt(clamp(x - half_w))} {fmt(ty)} L {fmt(clamp(x + half_w))} {fmt(ty)}"
    )
    return kit.path(d, fill="none", stroke=stroke, sw=1.45, role="contour")


def sbol_cds(x: float, y: float, w: float, h: float, fill: str, stroke: str, flip: bool = False) -> str:
    """SBOL pentagon coding-sequence (CDS) block arrow centered vertically at y."""
    tip = min(w * 0.28, h * 0.6)
    y0, y1 = y - h * 0.5, y + h * 0.5
    if not flip:
        pts = [
            cpt(x, y0),
            cpt(x + w - tip, y0),
            cpt(x + w, y),
            cpt(x + w - tip, y1),
            cpt(x, y1),
        ]
    else:
        pts = [
            cpt(x + w, y0),
            cpt(x + tip, y0),
            cpt(x, y),
            cpt(x + tip, y1),
            cpt(x + w, y1),
        ]
    return kit.polygon(pts, fill=fill, stroke=stroke, sw=1.35, role="contour")


def sbol_rbs(cx: float, cy: float, r: float, fill: str, stroke: str) -> str:
    """SBOL semicircular ribosome-binding site sitting on baseline y=cy."""
    pts = [cpt(cx + r * math.cos(math.pi * (1.0 - k / 10.0)), cy - r * math.sin(math.pi * (1.0 - k / 10.0))) for k in range(11)]
    return kit.path(path_poly(pts, closed=True), fill=fill, stroke=stroke, sw=1.2, role="detail")


def ribosome_80s(cx: float, cy: float, s: float, p_lsu: Dict[str, str], p_ssu: Dict[str, str]) -> List[str]:
    """Two-subunit 80S/70S ribosome (large 60S dome above + small 40S bean below mRNA cleft)."""
    els: List[str] = []
    # Large subunit (upper dome)
    els.append(kit.ellipse(cx, cy - 4.8 * s, 9.2 * s, 6.2 * s, fill=p_lsu["base"], stroke=p_lsu["stroke"], sw=1.35, role="contour"))
    # Small subunit (lower lobe)
    els.append(kit.ellipse(cx, cy + 4.4 * s, 7.6 * s, 4.2 * s, fill=p_ssu["tint"], stroke=p_ssu["stroke"], sw=1.25, role="contour"))
    return els


def photon_bolt(x1: float, y1: float, x2: float, y2: float, stroke: str, fill: str, zigs: int = 3) -> List[str]:
    """Optogenetic light-ray zigzag arrow from (x1,y1) to (x2,y2)."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return []
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = [cpt(x1, y1)]
    for i in range(1, zigs * 2):
        u = i / (zigs * 2 + 1)
        off = 2.6 if (i % 2 == 1) else -2.6
        pts.append(cpt(x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    pts.append(cpt(x2, y2))
    return [
        kit.path(path_poly(pts, closed=False), fill="none", stroke=stroke, sw=1.2, role="detail"),
        arrow_head(x2, y2, dx, dy, 4.0, fill, stroke, sw=0.95),
    ]


def pyranose_hex(cx: float, cy: float, r: float, p: Dict[str, str], rot_deg: float = -30.0) -> List[str]:
    """Hexagonal pyranose sugar ring (GalNAc) with ring-oxygen pip & C2-NHAc substituent tick."""
    pts = kit.regular_polygon_pts(cx, cy, r, 6, rot_deg=rot_deg)
    pts = [cpt(x, y) for x, y in pts]
    ox, oy = pts[0]
    tx, ty = pts[2]
    ang = math.atan2(ty - cy, tx - cx)
    return [
        kit.polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"),
        kit.circle(ox, oy, 1.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"),
        kit.line(tx, ty, clamp(tx + 3.2 * math.cos(ang)), clamp(ty + 3.2 * math.sin(ang)), stroke=p["stroke"], sw=1.0, role="detail"),
    ]


def logic_gate_outline(gate: str, cx: float, cy: float, w: float, h: float, p: Dict[str, str]) -> List[str]:
    """Clean geometric IEEE/SBOL logic gate body (AND, OR, NOT, NOR, NAND, XOR, XNOR)."""
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - h * 0.5, cy + h * 0.5
    els: List[str] = []
    if gate in ("AND", "NAND"):
        # Flat left back, semicircular right nose
        pts = [cpt(x0, y0), cpt(cx, y0)]
        for k in range(1, 13):
            a = -0.5 * math.pi + math.pi * (k / 12.0)
            pts.append(cpt(cx + (w * 0.5) * math.cos(a), cy + (h * 0.5) * math.sin(a)))
        pts.append(cpt(x0, y1))
        els.append(kit.path(path_poly(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    elif gate in ("OR", "NOR", "XOR", "XNOR"):
        # Concave left back, ogive pointed right nose
        pts = []
        # Top curve from left to right tip
        for k in range(11):
            t = k / 10.0
            px = x0 + w * t
            py = y0 + (cy - y0) * (t ** 1.85)
            pts.append(cpt(px, py))
        # Bottom curve from right tip back to left bottom
        for k in range(1, 11):
            t = 1.0 - k / 10.0
            px = x0 + w * t
            py = y1 - (y1 - cy) * (t ** 1.85)
            pts.append(cpt(px, py))
        # Concave left arc back to (x0, y0)
        for k in range(1, 9):
            t = k / 8.0
            px = x0 + w * 0.22 * math.sin(math.pi * t)
            py = y1 - h * t
            pts.append(cpt(px, py))
        els.append(kit.path(path_poly(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        if gate in ("XOR", "XNOR"):
            bar_pts = [cpt(x0 - 4.2 + w * 0.22 * math.sin(math.pi * (k / 8.0)), y0 + h * (k / 8.0)) for k in range(9)]
            els.append(kit.path(path_poly(bar_pts, closed=False), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    else:  # NOT / BUF
        pts = [cpt(x0, y0), cpt(x1, cy), cpt(x0, y1)]
        els.append(kit.polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if gate in ("NOT", "NOR", "NAND", "XNOR"):
        els.append(kit.circle(clamp(x1 + 3.4), cy, 3.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# ---------------------------------------------------------------------------
# 40 Genuinely Distinct Geometric Archetype Renderers
# Each renderer produces 8..50 primitives inside [14, 14, 114, 114]
# and varies structurally across all 25 icons (unique colorless geometry).
# ---------------------------------------------------------------------------

def render_01_linear_mrna(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Linear modified mRNA: 5' m7G cap, 5' UTR stem-loop, start/CDS with mod pips, stop, 3' UTR, poly-A tail."""
    els: List[str] = []
    yc = 68.0 + ((idx % 5) - 2) * 1.8
    cap_sides = cfg.get("cap_sides", 6 if idx % 3 != 0 else 5)
    utr5_h = cfg.get("utr5_h", 14.0 + (idx % 4) * 3.2)
    utr3_h = cfg.get("utr3_h", 13.0 + ((idx + 2) % 4) * 3.0)
    n_cds_seg = cfg.get("n_cds", 3 + (idx % 3))
    n_polya = cfg.get("n_polya", 5 + (idx % 4))
    has_pabp = cfg.get("pabp", idx % 4 == 3)
    mod_pips = cfg.get("mod_pips", 4 + (idx % 5))

    # Main 5' -> 3' backbone line
    els.append(kit.line(23.5, yc, 92.0, yc, stroke=p["stroke"], sw=1.45, role="contour"))
    # 5' m7G cap polygon + triphosphate bridge ticks
    cap_pts = kit.regular_polygon_pts(19.5, yc, 4.2, cap_sides, rot_deg=-90.0 + (idx % 3) * 15.0)
    els.append(kit.polygon([cpt(x, y) for x, y in cap_pts], fill=p2["base"], stroke=p2["stroke"], sw=1.35))
    els.append(kit.path(
        f"M 24.5 {fmt(yc - 2.2)} L 24.5 {fmt(yc + 2.2)} M 26.8 {fmt(yc - 2.2)} L 26.8 {fmt(yc + 2.2)}",
        fill="none", stroke=p2["stroke"], sw=1.0, role="detail",
    ))

    # 5' UTR hairpin stem-loop
    els.extend(rna_hairpin(33.5 + (idx % 3) * 1.2, yc - 0.5, -90.0, utr5_h, 3.2, 4.2, 3 + (idx % 2), p3, fill_loop=p3["tint"], sw=1.25))

    # Segmented CDS ribbon
    cds_x0 = 42.5 + (idx % 2) * 1.5
    cds_w = 34.0 - (idx % 3) * 1.4
    seg_w = cds_w / n_cds_seg
    for k in range(n_cds_seg):
        sx = cds_x0 + k * seg_w
        fill_c = p["base"] if k % 2 == 0 else p["tint"]
        els.append(kit.rect(sx, yc - 5.2, seg_w - 0.8, 10.4, rx=2.0, fill=fill_c, stroke=p["stroke"], sw=1.3))
    # Start codon triangle + stop codon diamond
    els.append(arrow_head(cds_x0 + 2.5, yc - 9.5, 1.0, 0.0, 4.2, p3["base"], p3["stroke"]))
    stop_x = cds_x0 + cds_w
    els.append(kit.polygon([
        cpt(stop_x, yc - 8.8), cpt(stop_x + 3.0, yc - 5.8),
        cpt(stop_x, yc - 2.8), cpt(stop_x - 3.0, yc - 5.8),
    ], fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Modified nucleoside pips (N1-mPsi / m5C) along bottom of CDS
    pip_cmds: List[str] = []
    for k in range(mod_pips):
        px = cds_x0 + (k + 0.5) * (cds_w / mod_pips)
        py = yc + 8.6 + (k % 2) * 1.6
        pip_cmds.append(f"M {fmt(px)} {fmt(yc + 5.2)} L {fmt(px)} {fmt(py)}")
    els.append(kit.path(" ".join(pip_cmds), fill="none", stroke=p2["shade"], sw=0.95, role="detail"))
    for k in range(min(mod_pips, 5)):
        px = cds_x0 + (k + 0.5) * (cds_w / min(mod_pips, 5))
        els.append(kit.circle(px, yc + 10.0 + (k % 2) * 1.4, 1.7, fill=p2["base"], stroke=p2["stroke"], sw=0.9))

    # 3' UTR regulatory stem-loop
    u3_x = 83.5 + (idx % 3) * 1.1
    els.extend(rna_hairpin(u3_x, yc - 0.5, -90.0 if idx % 2 == 0 else 90.0, utr3_h, 3.0, 4.0, 3, p, fill_loop=p["tint"], sw=1.25))

    # Poly-A tail bead chain
    a_step = min(3.4, 18.0 / max(4, n_polya))
    tail_pts = []
    for k in range(n_polya):
        ax = clamp(92.5 + k * a_step)
        ay = clamp(yc + math.sin(k * 0.9 + idx * 0.4) * 3.8)
        tail_pts.append((ax, ay))
    els.append(kit.path(path_poly(tail_pts), fill="none", stroke=p3["stroke"], sw=1.25, role="contour"))
    for ax, ay in tail_pts:
        els.append(kit.circle(ax, ay, 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    if has_pabp:
        els.append(kit.ellipse(clamp(98.0), clamp(yc - 11.0), 8.0, 4.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.2))
    return els


def render_02_lnp_endosomal_escape(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Ionizable LNP spherical shell with PEG bristles & encapsulated RNA cargo, or endosomal escape."""
    els: List[str] = []
    mode = cfg.get("mode", "intact")
    a = idx % 5
    b = (idx // 5) % 5
    cx = 64.0 + (a - 2) * 2.2
    cy = 64.0 + (b - 2) * 2.0
    r_out = 27.0 + a * 1.8
    r_in = r_out - (5.5 + (b % 3) * 1.1)
    n_peg = 8 + (idx % 6) * 2

    if mode == "intact":
        # Outer ionizable lipid shell + hydrophobic core ring
        els.append(kit.circle(cx, cy, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, r_in, fill=WHITE_LUMEN, stroke=p["base"], sw=1.15, role="detail"))
        # PEG-lipid radial polymer bristles batched into one path
        peg_len = 5.5 + (b % 3) * 1.6
        peg_cmds: List[str] = []
        for k in range(n_peg):
            ang = 2.0 * math.pi * k / n_peg + idx * 0.19
            x0, y0 = cx + r_out * math.cos(ang), cy + r_out * math.sin(ang)
            x1, y1 = cx + (r_out + peg_len) * math.cos(ang), cy + (r_out + peg_len) * math.sin(ang)
            mx, my = cx + (r_out + peg_len * 0.5) * math.cos(ang + 0.12), cy + (r_out + peg_len * 0.5) * math.sin(ang + 0.12)
            peg_cmds.append(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} Q {fmt(clamp(mx))} {fmt(clamp(my))} {fmt(clamp(x1))} {fmt(clamp(y1))}")
        els.append(kit.path(" ".join(peg_cmds), fill="none", stroke=p3["stroke"], sw=1.1, role="detail"))
        # Lipid headgroup pips around shell
        n_heads = 10 + (idx % 5) * 2
        for k in range(n_heads):
            ang = 2.0 * math.pi * k / n_heads + b * 0.25
            hx, hy = cx + (r_out - 3.0) * math.cos(ang), cy + (r_out - 3.0) * math.sin(ang)
            els.append(kit.circle(hx, hy, 2.1, fill=p["base"] if k % 2 == 0 else p3["base"], stroke=p["stroke"], sw=0.9))
        # Encapsulated coiled mRNA/siRNA cargo inside core
        n_strands = 2 + (idx % 3)
        for s in range(n_strands):
            sy = cy - 8.5 + s * (17.0 / max(1, n_strands - 1))
            els.append(kit.path(rna_wave_path(cx - r_in + 5.5, sy, cx + r_in - 5.5, sy, 3.2 + (b % 3) * 0.6, 1.8 + 0.4 * s + a * 0.2, phase=idx * 0.7 + s), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
            els.append(kit.circle(cx - r_in + 5.5, sy, 2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:  # endosomal_escape / fusion
        # Endosome membrane arch at top with fusion pore breach
        pore_hw = 10.0 + a * 1.8
        ymem = 38.0 + b * 2.2
        els.extend(kit.lipid_bilayer(18.0, 110.0, ymem, 5.4, p3, curve=-10.0 - a * 1.8, gap_ranges=[(64.0 - pore_hw, 64.0 + pore_hw)], max_heads_per_leaflet=10))
        # Fusing LNP lobe in the breach
        ly = ymem + 14.0 + (a % 3) * 2.5
        els.append(kit.ellipse(64.0, ly, 16.5 + a * 1.8, 12.5 + (b % 3) * 1.4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Released mRNA strands escaping downward into cytosol
        n_rel = 2 + (idx % 3)
        for k in range(n_rel):
            sx = 44.0 + k * (40.0 / max(1, n_rel - 1)) + (a - 2) * 1.8
            ex = clamp(sx + (k - 0.5 * (n_rel - 1)) * 9.0, 22.0, 106.0)
            ey = 104.0 - (b % 3) * 3.0
            els.append(kit.path(rna_wave_path(sx, ly + 4.0, ex, ey, 3.6 + (k % 2) * 1.0, 1.8 + 0.35 * k + a * 0.15, phase=idx * 0.8), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
            els.append(arrow_head(ex, ey + 1.0, (ex - sx) * 0.08, 1.0, 4.0, p2["base"], p2["stroke"]))
        # H+ acidification proton pips inside endosome
        for k in range(3 + (b % 2)):
            els.append(kit.circle(26.0 + k * 24.0, 22.0 + (k % 2) * 5.0 + a * 1.0, 2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.0))
    return els


def render_03_circrna_ires(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Circular RNA (circRNA) covalent ring with back-splice junction clasp, IRES multi-stem domain, and ORF."""
    els: List[str] = []
    cx = 64.0 + ((idx % 3) - 1) * 1.8
    cy = 68.0 + ((idx // 3 % 3) - 1) * 1.5
    rad = 26.5 + (idx % 4) * 1.4
    n_ires = cfg.get("n_ires", 2 + (idx % 3))
    bsj_deg = cfg.get("bsj_deg", 180.0 + (idx % 5) * 18.0)
    sponge = cfg.get("sponge", False)

    # Covalent circular RNA ring (outer + inner thin track)
    els.append(kit.circle(cx, cy, rad, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(kit.circle(cx, cy, rad - 5.2, fill=WHITE_LUMEN, stroke=p["base"], sw=1.05, role="detail"))

    # ORF coding arc highlighted with segmented pips along bottom-right arc
    orf_start = math.radians(15.0 + (idx % 3) * 10.0)
    orf_end = math.radians(135.0 + (idx % 3) * 10.0)
    orf_pts = [cpt(cx + rad * math.cos(orf_start + (orf_end - orf_start) * k / 14.0), cy + rad * math.sin(orf_start + (orf_end - orf_start) * k / 14.0)) for k in range(15)]
    els.append(kit.path(path_poly(orf_pts), fill="none", stroke=p3["stroke"], sw=1.65, role="contour"))
    for k in range(4):
        a = orf_start + (orf_end - orf_start) * (k + 0.5) / 4.0
        els.append(kit.circle(cx + (rad - 2.6) * math.cos(a), cy + (rad - 2.6) * math.sin(a), 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.9))

    # Back-splice junction (BSJ) covalent clasp badge
    ba = math.radians(bsj_deg)
    bx, by = cx + rad * math.cos(ba), cy + rad * math.sin(ba)
    els.append(kit.circle(bx, by, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(kit.circle(bx, by, 2.0, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=0.9))

    # Protruding IRES multi-stem domain along top arc (-125 deg to -55 deg)
    for k in range(n_ires):
        deg = -125.0 + (70.0 * k / max(1, n_ires - 1)) if n_ires > 1 else -90.0
        rad_a = math.radians(deg)
        sx, sy = cx + rad * math.cos(rad_a), cy + rad * math.sin(rad_a)
        slen = 11.5 + (k % 2) * 3.5 + (idx % 3) * 1.2
        els.extend(rna_hairpin(sx, sy, deg, slen, 2.6, 3.6, 3, p2 if k == 1 else p, fill_loop=p2["tint"] if k == 1 else p["tint"], sw=1.25))

    if sponge:
        # Docked miRNA sponge duplexes along bottom-left rim
        for k in range(2):
            ang = math.radians(150.0 + k * 34.0)
            x0, y0 = cx + (rad + 2.5) * math.cos(ang), cy + (rad + 2.5) * math.sin(ang)
            x1, y1 = cx + (rad + 14.0) * math.cos(ang), cy + (rad + 14.0) * math.sin(ang)
            els.append(kit.line(clamp(x0), clamp(y0), clamp(x1), clamp(y1), stroke=p3["stroke"], sw=1.3))
            els.append(kit.circle(clamp(x1), clamp(y1), 2.2, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    else:
        # Central internal ribosome initiation glyph or circularization guide
        els.extend(ribosome_80s(cx, cy + 1.0, 0.72 + (idx % 3) * 0.06, p3, p))
    return els


def render_04_sarna_replicon(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Self-amplifying RNA (saRNA) replicon: 5' CSE, nsP1-4 polyprotein domains, 26S subgenomic promoter, GOI, poly-A."""
    els: List[str] = []
    split_ta = cfg.get("split_ta", False)
    a, b = idx % 5, (idx // 5) % 5
    yc = (46.0 + a * 2.2) if split_ta else (52.0 + (a - 2) * 2.4)
    n_nsp = 4

    # Main replicon backbone
    els.append(kit.line(18.0, yc, 108.0, yc, stroke=p["stroke"], sw=1.4, role="contour"))
    # 5' cap & CSE stem-loop
    els.append(kit.circle(18.5, yc, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
    els.extend(rna_hairpin(24.5, yc - 0.5, -90.0, 11.0 + a * 2.2, 2.5, 3.2, 3 + (b % 2), p, fill_loop=p["tint"], sw=1.2))

    # nsP1, nsP2, nsP3, nsP4 domain blocks
    nsp_x0 = 30.0
    nsp_w = (9.2 + (b % 3) * 0.7) if not split_ta else (13.2 + (b % 3) * 1.1)
    gap = 1.6
    for k in range(n_nsp):
        bx = nsp_x0 + k * (nsp_w + gap)
        bh = 9.0 + ((k + b) % 3) * 2.2
        fcol = p["base"] if k < 3 else p2["base"]  # nsP4 RdRp highlighted
        scol = p["stroke"] if k < 3 else p2["stroke"]
        els.append(kit.rect(bx, yc - bh * 0.5, nsp_w, bh, rx=2.2, fill=fcol, stroke=scol, sw=1.3))

    if not split_ta:
        # Subgenomic 26S promoter bent arrow
        sg_x = nsp_x0 + n_nsp * (nsp_w + gap) + 1.5
        els.extend(sbol_promoter(sg_x, yc - 1.0, 11.0 + a * 1.8, 8.5 + (b % 3) * 1.5, p3["stroke"], p3["base"]))
        # GOI (Gene of Interest) CDS arrow
        els.append(sbol_cds(sg_x + 2.0, yc, 22.0 - (b % 3) * 1.5, 11.5, p3["tint"], p3["stroke"]))
        # 3' CSE stem & poly-A tail
        els.extend(rna_hairpin(102.0, yc - 0.5, -90.0, 10.0 + b * 2.0, 2.3, 3.0, 2 + (a % 2), p3, sw=1.15))
        # Amplification feedback loop arrow below showing dsRNA replication -> multiple subgenomic copies
        fy = yc + 18.0 + (b % 3) * 2.8
        els.append(kit.path(
            f"M {fmt(nsp_x0 + 3 * (nsp_w + gap) + 5.0)} {fmt(yc + 8.0)} Q {fmt(58.0 + a * 2.5)} {fmt(fy + 8.0)} {fmt(sg_x + 10.0)} {fmt(yc + 9.0)}",
            fill="none", stroke=p2["stroke"], sw=1.25, dash="3 2", role="detail",
        ))
        els.append(arrow_head(sg_x + 10.0, yc + 9.0, 0.7, -0.7, 3.8, p2["base"], p2["stroke"]))
        # Amplified subgenomic mRNA copies beneath
        n_copies = 2 + (idx % 3)
        for c in range(n_copies):
            cy_sub = clamp(fy + 8.0 + c * 6.5, 16.0, 109.0)
            els.append(kit.line(sg_x - c * 4.0, cy_sub, 105.0, cy_sub, stroke=p3["stroke"], sw=1.25))
            els.append(kit.circle(sg_x - c * 4.0, cy_sub, 1.9, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    else:
        # Trans-amplifying RNA (taRNA): second trans-replicon strand below
        y2 = 84.0 + (b % 4) * 3.0
        els.append(kit.line(22.0, y2, 106.0, y2, stroke=p3["stroke"], sw=1.4, role="contour"))
        els.extend(rna_hairpin(28.0, y2 - 0.5, -90.0, 9.5 + a * 1.8, 2.4, 3.0, 2, p3, sw=1.15))
        els.append(sbol_cds(38.0 + a * 2.0, y2, 38.0 + b * 2.2, 11.5, p3["tint"], p3["stroke"]))
        els.extend(rna_hairpin(94.0, y2 - 0.5, -90.0, 9.5 + b * 1.8, 2.4, 3.0, 2, p3, sw=1.15))
        # Trans-acting RdRp bridge arrow from nsP4 down to trans-replicon
        els.append(kit.line(82.0, yc + 8.0, 56.0 + a * 3.0, y2 - 9.5, stroke=p2["stroke"], sw=1.3, dash="3 2"))
        els.append(arrow_head(56.0 + a * 3.0, y2 - 9.5, -0.6, 0.8, 4.0, p2["base"], p2["stroke"]))
    return els


def render_05_capping_polyadenylation(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """5' m7G capping / decapping or 3' polyadenylation / deadenylation enzymatic complex on mRNA terminus."""
    els: List[str] = []
    mode = cfg.get("mode", "capping")
    a, b = idx % 5, (idx // 5) % 5
    yc = 66.0 + (a - 2) * 2.4

    if mode == "capping":
        # Bilobed capping enzyme (GTase + N7-MTase) docking at 5' mRNA end
        els.append(kit.ellipse(42.0 + (b - 2) * 2.0, yc - 14.0, 16.5 + a * 1.5, 12.0 + (b % 3) * 1.4, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(kit.ellipse(54.0 + (a - 2) * 2.0, yc + 14.0, 15.0 + (b % 3) * 1.6, 11.0 + (a % 3) * 1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
        # mRNA strand extending right with 5'-5' triphosphate beads + m7G hexagon
        els.append(kit.path(rna_wave_path(46.0, yc, 110.0, yc, 3.2 + (b % 3) * 0.9, 2.0 + a * 0.4, phase=idx * 0.6), fill="none", stroke=p["stroke"], sw=1.5))
        for k in range(3):
            els.append(kit.circle(32.0 + k * 5.2, yc, 2.3, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        cap_pts = kit.regular_polygon_pts(22.5, yc, 5.2, 5 + (idx % 3), rot_deg=idx * 15.0)
        els.append(kit.polygon([cpt(x, y) for x, y in cap_pts], fill=p2["base"], stroke=p2["stroke"], sw=1.35))
        # SAM methyl donor diamond feeding onto cap
        sam_y = clamp(yc - 24.0 - (b % 3) * 3.0, 20.0, 50.0)
        els.append(kit.polygon([cpt(22.5, sam_y - 4.5), cpt(27.0, sam_y), cpt(22.5, sam_y + 4.5), cpt(18.0, sam_y)], fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.line(22.5, sam_y + 5.0, 22.5, yc - 6.0, stroke=p2["stroke"], sw=1.15))
        els.append(arrow_head(22.5, yc - 5.5, 0.0, 1.0, 3.4, p2["base"], p2["stroke"]))
    elif mode == "decapping":
        # DCP1/DCP2 decapping complex cleaving 5' cap off mRNA
        els.append(kit.ellipse(44.0 + (b - 2) * 2.0, yc - 15.0, 15.5 + a * 1.4, 11.5 + (b % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
        els.append(kit.ellipse(44.0 + (a - 2) * 1.8, yc + 15.0, 13.5 + (b % 3) * 1.6, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(kit.circle(44.0 + (b - 2) * 2.0, yc - 15.0, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        # Cleaved m7GDP cap + diphosphate beads drifting left
        cap_y = yc - 8.0 + a * 4.0
        cap_pts = kit.regular_polygon_pts(22.0, cap_y, 5.0, 6, rot_deg=idx * 18.0)
        els.append(kit.polygon([cpt(x, y) for x, y in cap_pts], fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.circle(30.5, cap_y, 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
        els.append(kit.circle(35.5, cap_y, 2.0, fill=p3["tint"], stroke=p3["stroke"], sw=0.9))
        # Scissile cleavage dashed vertical line
        els.append(kit.line(42.0, yc - 22.0, 42.0, yc + 22.0, stroke=p2["stroke"], sw=1.15, dash="3 2.5"))
        # 5'-monophosphate exposed mRNA tail going right with nucleotide pips
        els.append(kit.circle(50.0, yc, 2.8, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
        els.append(kit.path(rna_wave_path(53.0, yc, 108.0, yc, 3.5 + (b % 3) * 0.9, 2.0 + a * 0.45), fill="none", stroke=p["stroke"], sw=1.45))
        els.append(kit.circle(72.0, yc, 2.0, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.append(kit.circle(92.0, yc, 2.0, fill=p["base"], stroke=p["stroke"], sw=0.9))
    else:  # deadenylation / polyadenylation
        # CCR4-NOT / PAP complex acting on 3' poly-A bead tail
        els.append(kit.path(rna_wave_path(18.0, yc, 58.0 + (a - 2) * 2.0, yc, 3.4 + (b % 3) * 0.8, 2.0 + a * 0.4), fill="none", stroke=p["stroke"], sw=1.45))
        # Multi-subunit deadenylase / PAP ring around 3' junction
        n_sub = 3 + (b % 2)
        for k in range(n_sub):
            ang = math.radians(-70.0 + k * (140.0 / max(1, n_sub - 1)) + a * 10.0)
            ux, uy = 66.0 + 12.0 * math.cos(ang), yc + 14.0 * math.sin(ang)
            els.append(kit.circle(ux, uy, 7.6 + (k % 2) * 1.2, fill=p3["tint"] if k != 1 else p2["tint"], stroke=p3["stroke"] if k != 1 else p2["stroke"], sw=1.3))
        # Poly-A beads + detached AMP monomers
        n_attached = 4 + (idx % 4)
        for k in range(n_attached):
            els.append(kit.circle(clamp(62.0 + k * 5.8), yc, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.95))
        for k in range(3 + (a % 2)):
            els.append(kit.circle(clamp(94.0 + k * 4.5), clamp(yc - 16.0 + k * 10.0 + (b - 2) * 2.0), 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(kit.line(82.0, yc - 18.0, 102.0, yc - 18.0, stroke=p2["stroke"], sw=1.15))
        els.append(arrow_head(103.5, yc - 18.0, 1.0, 0.0, 3.6, p2["base"], p2["stroke"]))
    return els


def render_06_polyribosome(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Polyribosome (polysome) chain: linear, closed-loop circularized, or collided disome with elongating peptides."""
    els: List[str] = []
    mode = cfg.get("mode", "linear")
    a, b = idx % 5, (idx // 5) % 5
    n_ribo = cfg.get("n_ribo", 3 + (idx % 2))

    if mode == "closed_loop":
        # Circularized eIF4G-PABP closed-loop mRNA translation
        cx, cy = 64.0 + (a - 2) * 1.8, 68.0 + (b - 2) * 1.5
        rx, ry = 26.5 + a * 1.4, 21.5 + b * 1.2
        els.append(kit.ellipse(cx, cy, rx, ry, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # eIF4E-eIF4G-PABP bridge clasp at bottom
        els.append(kit.rect(cx - 12.0, cy + ry - 5.5, 24.0, 11.0, rx=5.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.3))
        els.append(kit.circle(cx - 8.5, cy + ry, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        els.append(kit.circle(cx + 8.5, cy + ry, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Ribosomes arrayed along upper arch with growing nascent peptides
        for k in range(n_ribo):
            ang = math.radians(-148.0 + (116.0 * k / max(1, n_ribo - 1)) + (a - 2) * 3.0)
            rx_k = cx + rx * math.cos(ang)
            ry_k = cy + ry * math.sin(ang)
            els.extend(ribosome_80s(rx_k, ry_k, 0.72 + (b % 3) * 0.04, p, p3))
            # Nascent peptide chain growing radially outward
            plen = 7.0 + k * 4.2 + a * 1.4
            ex = clamp(rx_k + plen * math.cos(ang), 19.0, 108.0)
            ey = clamp(ry_k + plen * math.sin(ang), 19.0, 108.0)
            els.append(kit.path(rna_wave_path(rx_k + 4.0 * math.cos(ang), ry_k + 4.0 * math.sin(ang), ex, ey, 2.2, 1.4 + k * 0.45), fill="none", stroke=p2["stroke"], sw=1.25))
            els.append(kit.circle(ex, ey, 2.1 + k * 0.3, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:
        # Linear / arched polysome or collided disome (well-centered around cy ~ 62)
        arch = (-8.0 - a * 1.8) if mode == "linear" else (-3.0 - a * 1.2)
        base_y = 84.0 + (b - 2) * 1.8
        mpts = []
        for k in range(21):
            u = k / 20.0
            mx = 18.0 + 92.0 * u
            my = base_y + arch * math.sin(math.pi * u)
            mpts.append(cpt(mx, my))
        els.append(kit.path(path_poly(mpts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(18.0, mpts[0][1], 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        # Ribosomes along track
        if mode == "disome":
            positions = [0.34, 0.54, 0.78] if n_ribo == 3 else [0.26, 0.45, 0.65, 0.84]
        else:
            positions = [0.18 + 0.64 * k / max(1, n_ribo - 1) for k in range(n_ribo)]
        for k, u in enumerate(positions):
            mx = 18.0 + 92.0 * u + (a - 2) * 1.2
            my = base_y + arch * math.sin(math.pi * u)
            els.extend(ribosome_80s(mx, my, 0.82 if n_ribo <= 3 else 0.72, p, p3))
            # Progressively lengthening nascent polypeptide emerging upward
            plen = 12.0 + k * 8.0 + b * 2.0
            ex = clamp(mx + 3.5 + (k % 2) * 2.5, 20.0, 108.0)
            ey = clamp(my - 9.0 - plen, 20.0, 74.0)
            els.append(kit.path(rna_wave_path(mx, my - 9.0, ex, ey, 2.8, 1.3 + k * 0.5 + a * 0.15), fill="none", stroke=p2["stroke"], sw=1.3))
            if k >= n_ribo - 2:
                els.append(kit.circle(ex, ey, 3.4 + (b % 3) * 0.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
        # Translation direction indicator below mRNA for vertical balance
        els.append(kit.line(30.0, clamp(base_y + 15.0, 92.0, 106.0), 94.0, clamp(base_y + 15.0, 92.0, 106.0), stroke=p3["stroke"], sw=1.25, dash="3 2"))
        els.append(arrow_head(96.0, clamp(base_y + 15.0, 92.0, 106.0), 1.0, 0.0, 3.8, p3["base"], p3["stroke"]))
        if mode == "disome":
            # Collision spark / ZNF598 ubiquitination badge between collided ribosomes
            els.append(kit.circle(57.0 + a * 1.5, base_y - 22.0, 4.4, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    return els


def render_07_sirna_duplex_dicer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """siRNA / DsiRNA / shRNA duplex with 2-nt 3' overhangs, chemical modification pips, and optional Dicer clamp."""
    els: List[str] = []
    mode = cfg.get("mode", "duplex")
    a, b = idx % 5, (idx // 5) % 5
    # Guarantee non-zero tilt >= 8.0 px so every siRNA duplex has crisp vertical bbox >= 36 px
    tilt_table = (-14.0, -9.0, 10.5, 14.5, -11.5)
    tilt = tilt_table[a] + (b - 2) * 1.2
    n_rungs = cfg.get("n_rungs", 10 + (idx % 6))

    if mode == "duplex":
        yc = 64.0 + (b - 2) * 2.0
        hw = 6.2 + (a % 3) * 0.8
        els.extend(rna_duplex(24.0, yc + tilt, 100.0, yc - tilt, hw, n_rungs, p, p2, overhang_top_r=8.5, overhang_bot_l=8.5, fill_band=p["tint"]))
        # 5'-phosphate bead on guide strand + 3'-OH terminal caps
        els.append(kit.circle(23.0, clamp(yc + tilt - hw - 0.5), 2.9, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
        els.append(kit.circle(101.0, clamp(yc - tilt + hw + 0.5), 2.9, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
        # Alternating 2'-OMe / 2'-F sugar-modification pips along both strands
        n_mods = 5 + (idx % 5)
        for k in range(n_mods):
            u = (k + 0.5) / n_mods
            mx = 26.0 + 72.0 * u
            my = yc + tilt * (1.0 - 2.0 * u)
            els.append(kit.circle(mx, clamp(my - hw - 4.2), 1.9, fill=p["base"] if k % 2 == 0 else p3["base"], stroke=p["stroke"], sw=0.85))
            els.append(kit.circle(mx, clamp(my + hw + 4.2), 1.9, fill=p2["base"] if k % 2 == 1 else p3["base"], stroke=p2["stroke"], sw=0.85))
    else:  # dicer_shRNA
        # Dicer L-shaped PAZ + RNase IIIa/b clamp processing an shRNA / pre-miRNA stem-loop
        els.append(kit.path(
            f"M 22 88 L 22 36 Q 22 22 36 22 L {fmt(60.0 + a * 2.0)} 22 Q {fmt(70.0 + a * 2.0)} 22 {fmt(70.0 + a * 2.0)} 32 L {fmt(70.0 + a * 2.0)} 44 L 44 44 L 44 88 Q 44 98 33 98 Q 22 98 22 88 Z",
            fill=p3["tint"], stroke=p3["stroke"], sw=1.4, role="contour",
        ))
        # shRNA hairpin aligned horizontally inside Dicer catalytic cleft
        els.extend(rna_hairpin(35.0, 66.0 + (b - 2) * 1.8, (a - 2) * 3.0, 42.0 + a * 3.2, 5.8, 9.2 + b * 1.0, n_rungs, p, fill_loop=p["tint"], sw=1.45))
        # Dual RNase III cleavage markers (offset 2 nt staggered cut)
        cut_x = 66.0 + a * 3.0 + (b % 3) * 1.5
        els.append(arrow_head(cut_x, 53.0, 0.0, 1.0, 4.4, p2["base"], p2["stroke"]))
        els.append(arrow_head(cut_x - 4.5, 79.0, 0.0, -1.0, 4.4, p2["base"], p2["stroke"]))
        els.append(kit.line(cut_x, 45.0, cut_x, 51.0, stroke=p2["stroke"], sw=1.2))
        els.append(kit.line(cut_x - 4.5, 87.0, cut_x - 4.5, 81.0, stroke=p2["stroke"], sw=1.2))
    return els


def render_08_ago2_risc(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """AGO2 / RISC bilobed cradle anchoring guide RNA seed paired to target mRNA with PIWI cleavage cleft."""
    els: List[str] = []
    mode = cfg.get("mode", "slicing")
    a, b = idx % 5, (idx // 5) % 5
    yc = 64.0 + (b - 2) * 2.4

    # Sculpted bilobed AGO2 protein cradle (PAZ/N upper lobe + MID/PIWI lower lobe)
    els.append(kit.ellipse(56.0 + (a - 2) * 2.2, yc - 18.0, 29.0 + a * 2.0, 15.0 + (b % 3) * 1.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.45))
    els.append(kit.ellipse(66.0 - (b - 2) * 2.0, yc + 18.0, 28.0 + b * 1.8, 14.5 + (a % 3) * 1.5, fill=p["tint"], stroke=p["stroke"], sw=1.45))
    # MID 5'-phosphate anchoring pocket & PAZ 3' binding pocket circles
    els.append(kit.circle(32.0 + a * 1.6, yc - 14.0, 5.4 + (b % 3) * 0.8, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
    els.append(kit.circle(84.0 + (b - 2) * 2.2, yc - 14.0, 5.2 + (a % 3) * 0.8, fill=p3["base"], stroke=p3["stroke"], sw=1.15))

    # Guide RNA strand inside cleft + target mRNA paired via Watson-Crick rungs
    n_rungs = 7 + (idx % 6)
    if mode == "slicing":
        els.extend(rna_duplex(25.0, yc, 97.0, yc, 5.2, n_rungs, p, p2, overhang_top_r=4.0, overhang_bot_l=6.0))
        # PIWI catalytic cleavage wedge breaking target mRNA between nt 10-11
        cx_cut = 58.0 + a * 3.5
        els.append(kit.polygon([cpt(cx_cut, yc + 4.5), cpt(cx_cut - 4.8, yc + 16.5), cpt(cx_cut + 4.8, yc + 16.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.2))
        # Dissociating cleaved fragment tail
        els.append(kit.path(rna_wave_path(98.0, yc + 5.2, 110.0, clamp(yc + 12.0 + b * 3.5), 2.4, 1.2 + a * 0.25), fill="none", stroke=p2["stroke"], sw=1.35))
    else:  # seed_bulge miRNA repression
        b_start = 52.0 + a * 2.4
        b_w = 18.0 + (b % 3) * 3.5
        els.extend(rna_duplex(26.0, yc, b_start, yc, 5.0, 5 + (a % 3), p, p2))
        # Central mismatch bulge
        els.append(kit.path(f"M {fmt(b_start)} {fmt(yc - 5.0)} Q {fmt(b_start + b_w * 0.5)} {fmt(yc - 13.0 - b * 1.2)} {fmt(b_start + b_w)} {fmt(yc - 5.0)}", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(kit.path(f"M {fmt(b_start)} {fmt(yc + 5.0)} Q {fmt(b_start + b_w * 0.5)} {fmt(yc + 13.0 + b * 1.2)} {fmt(b_start + b_w)} {fmt(yc + 5.0)}", fill="none", stroke=p2["stroke"], sw=1.4))
        els.extend(rna_duplex(b_start + b_w, yc, 104.0, yc, 5.0, 4 + (b % 2), p, p2))
    # 5' guide phosphate anchor pip
    els.append(kit.circle(25.0, yc - 5.2, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    return els


def render_09_aso_gapmer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Antisense oligonucleotide (ASO) 5-10-5 chimeric gapmer + RNase H1 heteroduplex cleavage."""
    els: List[str] = []
    a, b = idx % 5, (idx // 5) % 5
    yc = 68.0 + (b - 2) * 2.5
    wing_w = cfg.get("wing_w", 12.0 + a * 2.0)
    gap_w = 34.0 + (b - 2) * 3.0
    x0 = 64.0 - (gap_w * 0.5 + wing_w)
    x_g0 = x0 + wing_w
    x_g1 = x_g0 + gap_w
    x1 = x_g1 + wing_w

    # Target mRNA strand (top)
    els.append(kit.line(18.0, yc - 6.0, 110.0, yc - 6.0, stroke=p["stroke"], sw=1.5, role="contour"))
    # Central DNA gapmer heteroduplex rungs + DNA gap bar
    n_rungs = 8 + (idx % 6)
    rungs = []
    for k in range(n_rungs):
        rx = x0 + 3.0 + (x1 - x0 - 6.0) * k / max(1, n_rungs - 1)
        rungs.append(f"M {fmt(rx)} {fmt(yc - 5.5)} L {fmt(rx)} {fmt(yc + 5.5)}")
    els.append(kit.path(" ".join(rungs), fill="none", stroke=p["shade"], sw=0.95, role="detail"))

    # Flanking 2'-MOE / LNA locked wings (distinct rounded boxes) + central phosphorothioate DNA gap
    els.append(kit.rect(x0, yc + 4.0, wing_w, 7.8, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.35))
    els.append(kit.rect(x_g0, yc + 4.8, gap_w, 6.2, rx=1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
    els.append(kit.rect(x_g1, yc + 4.0, wing_w, 7.8, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.35))

    # RNase H1 hybrid-binding + catalytic dome docking over the central DNA:RNA gap
    rh_x = 64.0 + (a - 2) * 4.5
    els.append(kit.ellipse(rh_x, yc - 25.0, 17.5 + a * 1.8, 11.5 + (b % 3) * 1.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
    els.append(kit.circle(rh_x, yc - 25.0, 4.2 + (b % 3) * 0.6, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
    # Optional HBD auxiliary lobe for structural differentiation
    els.append(kit.circle(clamp(rh_x + (-19.0 if b % 2 == 0 else 19.0)), yc - 19.0, 6.0 + (a % 3) * 0.8, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    # Cleavage arrow striking mRNA opposite central DNA gap
    els.append(kit.line(rh_x, yc - 13.0, rh_x, yc - 6.8, stroke=p2["stroke"], sw=1.3))
    els.append(arrow_head(rh_x, yc - 6.2, 0.0, 1.0, 4.0, p2["base"], p2["stroke"]))
    # Phosphorothioate sulfur pips along bottom of DNA gap
    n_ps = 4 + (idx % 5)
    for k in range(n_ps):
        px = x_g0 + (k + 0.5) * (gap_w / n_ps)
        els.append(kit.circle(px, yc + 15.0 + (k % 2) * 1.8, 1.6, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    return els


def render_10_aso_exon_skipping(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Steric-blocking splice-switching ASO (SSO) redirecting pre-mRNA exon skipping or exon inclusion."""
    els: List[str] = []
    mode = cfg.get("mode", "skip")
    a, b = idx % 5, (idx // 5) % 5
    yc = 66.0 + (b - 2) * 2.4

    # Pre-mRNA intron backbone
    els.append(kit.line(17.0, yc, 111.0, yc, stroke=p["stroke"], sw=1.35))
    # Three exons (Exon 1, Exon 2, Exon 3) with varied genomic proportions
    w1 = 17.5 + a * 1.5
    w2 = 24.0 - a * 1.2 + (b % 2) * 2.0
    w3 = 18.0 + b * 1.4
    e1x = 18.0
    e2x = 50.0 + (a - 2) * 2.2
    e3x = 109.0 - w3
    els.append(kit.rect(e1x, yc - 7.0, w1, 14.0, rx=2.4, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.rect(e2x, yc - 7.0, w2, 14.0, rx=2.4, fill=p3["tint"] if mode == "skip" else p3["base"], stroke=p3["stroke"], sw=1.4))
    els.append(kit.rect(e3x, yc - 7.0, w3, 14.0, rx=2.4, fill=p["base"], stroke=p["stroke"], sw=1.4))

    if mode == "skip":
        # Steric-blocking SSO hybridizing over Exon 2 / 5'SS / 3'SS / ESE boundary
        sso_w = 17.0 + b * 1.8
        sso_x = clamp(e2x - 5.0 + a * 3.2, 34.0, 74.0)
        els.append(kit.rect(sso_x, yc + 11.5, sso_w, 6.2, rx=2.4, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        n_r = 4 + (idx % 3)
        rungs = " ".join(f"M {fmt(sso_x + 2.5 + k * ((sso_w - 5.0) / max(1, n_r - 1)))} {fmt(yc + 7.2)} L {fmt(sso_x + 2.5 + k * ((sso_w - 5.0) / max(1, n_r - 1)))} {fmt(yc + 11.2)}" for k in range(n_r))
        els.append(kit.path(rungs, fill="none", stroke=p2["shade"], sw=0.95, role="detail"))
        # Exon-skipping splice arch jumping from Exon 1 directly to Exon 3
        ah = 24.0 + a * 3.5 + (b % 2) * 4.0
        els.append(kit.path(f"M {fmt(e1x + w1)} {fmt(yc - 7.5)} Q 64 {fmt(clamp(yc - 7.5 - ah, 18.0, 56.0))} {fmt(e3x)} {fmt(yc - 7.5)}", fill="none", stroke=p["stroke"], sw=1.5, dash="4 2.5"))
        els.append(arrow_head(e3x, yc - 8.0, 0.7, 0.7, 4.2, p["base"], p["stroke"]))
        # Crossed-out normal splice X marker above Exon 2
        mx = e2x + w2 * 0.5
        els.append(kit.path(f"M {fmt(mx - 3.5)} {fmt(yc - 15.5)} L {fmt(mx + 3.5)} {fmt(yc - 8.5)} M {fmt(mx + 3.5)} {fmt(yc - 15.5)} L {fmt(mx - 3.5)} {fmt(yc - 8.5)}", fill="none", stroke=p2["stroke"], sw=1.3))
        # Mature skipped mRNA product bar below (Exon 1 directly joined to Exon 3)
        my = clamp(yc + 31.0, 94.0, 104.0)
        els.append(kit.rect(40.0, my - 4.0, 24.0, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(kit.rect(64.0, my - 4.0, 24.0, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15))
    else:  # exon inclusion (blocking intronic splicing silencer ISS)
        iss_w = 12.0 + a * 1.4
        iss_x = clamp(e2x + w2 + 2.5, 68.0, 82.0)
        els.append(kit.rect(iss_x, yc + 11.0, iss_w, 5.8, rx=2.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        rungs = " ".join(f"M {fmt(iss_x + 2.0 + k * 2.8)} {fmt(yc + 1.0)} L {fmt(iss_x + 2.0 + k * 2.8)} {fmt(yc + 10.6)}" for k in range(4))
        els.append(kit.path(rungs, fill="none", stroke=p2["shade"], sw=0.95, role="detail"))
        # Two inclusion splicing arches E1->E2 and E2->E3
        ah = 17.0 + a * 3.0 + b * 2.0
        els.append(kit.path(f"M {fmt(e1x + w1)} {fmt(yc - 7.5)} Q {fmt(0.5 * (e1x + w1 + e2x))} {fmt(clamp(yc - 7.5 - ah, 20.0, 56.0))} {fmt(e2x)} {fmt(yc - 7.5)}", fill="none", stroke=p3["stroke"], sw=1.45))
        els.append(kit.path(f"M {fmt(e2x + w2)} {fmt(yc - 7.5)} Q {fmt(0.5 * (e2x + w2 + e3x))} {fmt(clamp(yc - 7.5 - ah, 20.0, 56.0))} {fmt(e3x)} {fmt(yc - 7.5)}", fill="none", stroke=p3["stroke"], sw=1.45))
        els.append(arrow_head(e2x, yc - 8.0, 0.7, 0.7, 3.8, p3["base"], p3["stroke"]))
        els.append(arrow_head(e3x, yc - 8.0, 0.7, 0.7, 3.8, p3["base"], p3["stroke"]))
        # Mature full-length included mRNA product below (E1+E2+E3)
        my = clamp(yc + 31.0, 94.0, 104.0)
        els.append(kit.rect(32.0, my - 4.0, 21.0, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(kit.rect(53.0, my - 4.0, 22.0, 8.0, rx=2.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.rect(75.0, my - 4.0, 21.0, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15))
    return els


def render_11_galnac_asgpr(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Triantennary GalNAc-siRNA/ASO conjugate with 3 pyranose hexagons & optional ASGPR trimeric receptor."""
    els: List[str] = []
    mode = cfg.get("mode", "conjugate")
    n_arms = cfg.get("n_arms", 3)
    a, b = idx % 5, (idx // 5) % 5

    if mode == "conjugate":
        # Horizontal branching triantennary GalNAc linker on left -> siRNA duplex on right
        hub_x = 45.0 + a * 2.2
        hub_y = 64.0 + (b - 2) * 2.2
        # Three branching arms to hexagonal GalNAc rings
        spread = 28.0 + b * 2.5
        arm_ys = [clamp(hub_y - spread, 23.0, 44.0), hub_y, clamp(hub_y + spread, 84.0, 105.0)] if n_arms == 3 else [clamp(hub_y - 24.0, 26.0, 46.0), clamp(hub_y + 24.0, 82.0, 102.0)]
        if n_arms == 4:
            arm_ys = [24.0, 50.0, 78.0, 104.0]
        for k, ay in enumerate(arm_ys):
            sx = 23.0 + (k % 2) * (3.0 + a * 0.8)
            els.append(kit.path(f"M {fmt(hub_x)} {fmt(hub_y)} Q {fmt(hub_x - 10.0)} {fmt(ay)} {fmt(sx + 6.5)} {fmt(ay)}", fill="none", stroke=p3["stroke"], sw=1.35))
            els.extend(pyranose_hex(sx, ay, 6.0 if n_arms <= 3 else 5.0, p2, rot_deg=-30.0 + idx * 14.0))
        # Central branching core node + spacer linker
        els.append(kit.circle(hub_x, hub_y, 3.8 + (b % 3) * 0.5, fill=p3["base"], stroke=p3["stroke"], sw=1.25))
        els.append(kit.line(hub_x + 4.0, hub_y, hub_x + 12.0, hub_y, stroke=p3["stroke"], sw=1.4))
        # Attached siRNA duplex or ASO strand with varied tilt
        dtilt = (a - 2) * 3.2
        els.extend(rna_duplex(hub_x + 12.0, hub_y + dtilt, 106.0, hub_y - dtilt, 5.4, 7 + (idx % 5), p, p3, overhang_top_r=4.0, overhang_bot_l=4.0, fill_band=p["tint"]))
    else:  # asgpr_docking on hepatocyte membrane
        # Curved hepatocyte lipid bilayer at bottom
        ymem = 92.0 + (b - 2) * 1.8
        els.extend(kit.lipid_bilayer(18.0, 110.0, ymem, 5.0, p3, curve=6.0 + a * 1.8, gap_ranges=[(42.0, 86.0)], max_heads_per_leaflet=9))
        # Trimeric ASGPR transmembrane receptor cups spanning membrane
        sp = 15.0 + (a % 3) * 1.8
        for k in range(3):
            rx = 64.0 + (k - 1) * sp
            els.append(kit.rect(rx - 2.6, ymem - 18.0, 5.2, 25.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.25))
            # Cupped CRD carbohydrate-recognition domain
            els.append(kit.path(f"M {fmt(rx - 6.5)} {fmt(ymem - 26.0)} Q {fmt(rx)} {fmt(ymem - 16.0)} {fmt(rx + 6.5)} {fmt(ymem - 26.0)}", fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # Triantennary GalNAc hexagons docking into the 3 ASGPR CRD cups
        hub_x, hub_y = 64.0 + (b - 2) * 2.5, 42.0 + a * 2.2
        for k in range(3):
            rx = 64.0 + (k - 1) * sp
            els.append(kit.path(f"M {fmt(hub_x)} {fmt(hub_y)} Q {fmt(rx)} {fmt(hub_y + 7.0)} {fmt(rx)} {fmt(ymem - 36.5)}", fill="none", stroke=p2["stroke"], sw=1.3))
            els.extend(pyranose_hex(rx, ymem - 31.5, 5.0, p2, rot_deg=idx * 12.0))
        els.append(kit.circle(hub_x, hub_y, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        # Vertical siRNA cargo tethered above
        els.extend(rna_duplex(hub_x, hub_y - 4.0, hub_x + (a - 2) * 4.0, 18.5 + (b % 3) * 1.8, 4.6, 5 + (idx % 3), p, p3))
    return els


def render_12_suppressor_trna(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Suppressor tRNA cloverleaf/L-shape decoding premature stop codon (PTC) for translational readthrough."""
    els: List[str] = []
    a, b = idx % 5, (idx // 5) % 5
    yc = 92.0 + (b - 2) * 1.8
    cx = 64.0 + (a - 2) * 3.0

    # mRNA track at bottom with highlighted PTC codon (3-nt block, 4-nt for quadruplet)
    els.append(kit.line(18.0, yc, 110.0, yc, stroke=p["stroke"], sw=1.5, role="contour"))
    ptc_w = 20.0 + (a % 3) * 2.5
    els.append(kit.rect(cx - ptc_w * 0.5, yc - 3.5, ptc_w, 7.0, rx=2.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
    # Anticodon-codon Watson-Crick pairing rungs
    n_ac = 3 if idx != 22 else 4
    rungs = " ".join(f"M {fmt(cx - 5.5 + k * (11.0 / max(1, n_ac - 1)))} {fmt(yc - 3.5)} L {fmt(cx - 5.5 + k * (11.0 / max(1, n_ac - 1)))} {fmt(yc - 10.5)}" for k in range(n_ac))
    els.append(kit.path(rungs, fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))

    # Cloverleaf suppressor tRNA centered above the PTC
    tc_y = 53.0 + (b - 2) * 2.0
    # Acceptor stem (top)
    els.extend(rna_duplex(cx, tc_y - 10.0, cx, 24.0 + (a % 3) * 1.5, 3.6, 4 + (idx % 3), p, p, overhang_top_r=4.0))
    # Charged amino acid moiety at 3'-CCA acceptor tip (polygon varies by amino acid class)
    aa_sides = 3 + (idx % 5)  # triangle, square, pentagon, hexagon, heptagon
    if aa_sides == 3:
        els.append(kit.circle(cx + 3.8, 20.5, 4.0 + (b % 2) * 0.6, fill=p3["base"], stroke=p3["stroke"], sw=1.3))
    else:
        aa_pts = kit.regular_polygon_pts(cx + 3.8, 20.5, 4.4, aa_sides, rot_deg=idx * 18.0)
        els.append(kit.polygon([cpt(x, y) for x, y in aa_pts], fill=p3["base"], stroke=p3["stroke"], sw=1.25))
    # D-arm (left hairpin) & TpsiC-arm (right hairpin) with distinct angles and lengths
    d_len = 11.0 + a * 2.2
    t_len = 11.0 + b * 2.2
    els.extend(rna_hairpin(cx - 7.0, tc_y, 180.0 + (b - 2) * 6.0, d_len, 3.0, 5.0 + (a % 3) * 0.5, 3 + (a % 2), p, fill_loop=p["tint"], sw=1.3))
    els.extend(rna_hairpin(cx + 7.0, tc_y, (a - 2) * 6.0, t_len, 3.0, 5.0 + (b % 3) * 0.5, 3 + (b % 2), p, fill_loop=p["tint"], sw=1.3))
    # Anticodon stem-loop pointing down to PTC
    els.extend(rna_hairpin(cx, tc_y + 7.5, 90.0, 12.0 + (b % 3) * 1.2, 3.4, 5.6, 4, p2, fill_loop=p2["tint"], sw=1.35))
    # Variable loop (extra long for Type II Ser/Leu tRNAs)
    vl_r = 2.8 + (idx % 4) * 1.1
    els.append(kit.circle(cx + 8.5 + (idx % 3) * 1.2, tc_y + 9.0, vl_r, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    # Readthrough continuation arrow on right
    els.append(kit.line(cx + 14.0, clamp(yc + 10.0, 96.0, 108.0), 106.0, clamp(yc + 10.0, 96.0, 108.0), stroke=p3["stroke"], sw=1.35))
    els.append(arrow_head(107.5, clamp(yc + 10.0, 96.0, 108.0), 1.0, 0.0, 4.2, p3["base"], p3["stroke"]))
    return els


def render_13_adar_editing(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """ADAR-recruiting guide RNA (LEAPER / CLUSTER / GluR2 / circ-arRNA) with A-C mismatch bubble & ADAR deaminase."""
    els: List[str] = []
    mode = cfg.get("mode", "leaper")
    a, b = idx % 5, (idx // 5) % 5
    yc = 72.0 + (b - 2) * 2.2
    bx = 64.0 + (a - 2) * 3.8

    # Left & right paired dsRNA segments flanking the central A-C mismatch bubble
    els.extend(rna_duplex(20.0, yc, bx - 9.0, yc, 5.2, 5 + (a % 4), p, p3))
    els.extend(rna_duplex(bx + 9.0, yc, 108.0, yc, 5.2, 5 + (b % 4), p, p3))

    # Central A-C mismatch bubble (bulged arcs)
    bulge_h = 10.5 + a * 1.4
    els.append(kit.path(f"M {fmt(bx - 9.0)} {fmt(yc - 5.2)} Q {fmt(bx)} {fmt(yc - bulge_h)} {fmt(bx + 9.0)} {fmt(yc - 5.2)}", fill="none", stroke=p["stroke"], sw=1.45))
    els.append(kit.path(f"M {fmt(bx - 9.0)} {fmt(yc + 5.2)} Q {fmt(bx)} {fmt(yc + bulge_h)} {fmt(bx + 9.0)} {fmt(yc + 5.2)}", fill="none", stroke=p3["stroke"], sw=1.45))
    # Target Adenosine (top) & flipped Cytidine (bottom) circles
    els.append(kit.circle(bx, yc - bulge_h + 2.2, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    els.append(kit.circle(bx, yc + bulge_h - 2.2, 2.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.1))

    # ADAR1/ADAR2 deaminase + dsRBD catalytic domain(s) docked above the A-C mismatch
    els.append(kit.ellipse(bx, yc - 34.0, 18.0 + a * 1.8, 11.5 + (b % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
    n_dsrbd = 1 + (b % 3)
    for k in range(n_dsrbd):
        dx_d = -14.0 - k * 8.5 if (k % 2 == 0) else 14.0 + (k // 2) * 8.5
        els.append(kit.circle(clamp(bx + dx_d, 24.0, 104.0), yc - 25.0, 5.4, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    els.append(kit.line(bx, yc - 21.0, bx, yc - bulge_h - 1.5, stroke=p2["stroke"], sw=1.25))
    els.append(arrow_head(bx, yc - bulge_h - 1.0, 0.0, 1.0, 3.6, p2["base"], p2["stroke"]))

    if mode == "glur2":
        # Recruiting GluR2 R/G hairpin extending below the guide strand
        els.extend(rna_hairpin(clamp(bx - 22.0 + b * 2.5, 28.0, 96.0), yc + 5.5, 90.0, 13.0 + a * 2.2, 3.2, 4.4, 3, p3, fill_loop=p3["tint"], sw=1.25))
    elif mode == "cluster":
        # Multi-site CLUSTER recruitment arms below
        for off in (-22.0 - a * 1.5, 22.0 + b * 1.5):
            els.append(kit.path(rna_wave_path(clamp(bx + off), yc + 5.5, clamp(bx + off * 1.15), clamp(yc + 22.0 + a * 1.5), 2.5, 1.5), fill="none", stroke=p3["stroke"], sw=1.25))
            els.append(kit.circle(clamp(bx + off * 1.15), clamp(yc + 22.0 + a * 1.5), 2.5, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    elif mode == "circ":
        # Circularized cadRNA loop closing the guide strand underneath
        els.append(kit.path(f"M 20 {fmt(yc + 5.2)} Q 64 {fmt(clamp(yc + 26.0 + a * 3.0, 88.0, 110.0))} 108 {fmt(yc + 5.2)}", fill="none", stroke=p3["stroke"], sw=1.35, dash="4 2"))
    return els


def render_14_cas13_rna(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """CRISPR-Cas13 bilobed RNase with crRNA direct-repeat hairpin, spacer-target duplex, and HEPN cleavage/base editor."""
    els: List[str] = []
    mode = cfg.get("mode", "cleavage")
    a, b = idx % 5, (idx // 5) % 5
    yc = 64.0 + (b - 2) * 2.2

    # Bilobed Cas13 REC + NUC/HEPN protein shell
    els.append(kit.ellipse(52.0 + a * 2.0, yc - 14.0, 27.0 + a * 1.8, 17.5 + (b % 3) * 1.5, fill=p["tint"], stroke=p["stroke"], sw=1.45))
    els.append(kit.ellipse(64.0 + (b - 2) * 2.0, yc + 15.0, 29.0 + b * 1.5, 16.5 + (a % 3) * 1.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.45))

    # crRNA direct-repeat hairpin (5' left for Cas13a/d, 3' right for Cas13b) + spacer-target duplex
    dr_right = (idx == 1)
    if dr_right:
        els.extend(rna_hairpin(94.0, yc - 5.0, -55.0, 14.0, 2.8, 3.8, 3, p2, fill_loop=p2["tint"], sw=1.3))
    else:
        els.extend(rna_hairpin(32.0, yc - 5.0, -140.0 + a * 12.0, 12.0 + b * 1.8, 2.8, 3.8, 3, p2, fill_loop=p2["tint"], sw=1.3))
    els.extend(rna_duplex(34.0, yc, 92.0, yc, 4.8, 7 + (idx % 5), p2, p))
    # Extending target ssRNA ends
    els.append(kit.path(rna_wave_path(18.0, yc + 4.8, 34.0, yc + 4.8, 2.2, 1.2 + a * 0.2), fill="none", stroke=p["stroke"], sw=1.4))
    els.append(kit.path(rna_wave_path(92.0, yc + 4.8, 110.0, yc + 4.8, 2.2, 1.2 + b * 0.2), fill="none", stroke=p["stroke"], sw=1.4))

    if mode == "collateral":
        # Collateral trans-cleavage fluorophore-quencher reporters around HEPN lobe
        n_rep = 2 + (a % 2)
        for k in range(n_rep):
            ry = clamp(96.0 + k * 7.0 - (b % 2) * 3.0, 88.0, 108.0)
            rx0 = 32.0 + k * 6.0 + a * 2.0
            els.append(kit.line(rx0, ry, rx0 + 18.0, ry, stroke=p2["stroke"], sw=1.25))
            els.append(kit.line(rx0 + 28.0, ry, rx0 + 46.0, ry, stroke=p2["stroke"], sw=1.25))
            els.append(kit.circle(rx0 - 2.0, ry, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
            els.append(kit.circle(rx0 + 48.0, ry, 2.6, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    elif mode == "repair":
        # dCas13-effector fused domain (ADAR / METTL3 / ALKBH5 / RBFOX1 / eIF4G / PABP) linked to Cas13
        fx = 96.0 - (a % 3) * 4.0
        fy = clamp(yc - 24.0 + (b - 2) * 3.0, 26.0, 48.0)
        els.append(kit.circle(fx, fy, 9.5 + (a % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.append(kit.path(f"M 80 {fmt(yc - 16.0)} Q {fmt(fx - 8.0)} {fmt(fy)} {fmt(fx - 10.0)} {fmt(fy)}", fill="none", stroke=p2["stroke"], sw=1.25, dash="2.5 2"))
        els.append(kit.circle(64.0 + (a - 2) * 4.0, yc + 4.8, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
    else:
        # Active HEPN1/HEPN2 catalytic cleavage triangles (or fused multi-domain Cas7-11)
        c1x = 93.0 - (a % 3) * 3.0
        c2x = 28.0 + (b % 3) * 3.0
        els.append(kit.polygon([cpt(c1x, yc + 7.5), cpt(c1x - 4.0, yc + 16.5), cpt(c1x + 4.0, yc + 16.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.polygon([cpt(c2x, yc + 7.5), cpt(c2x - 4.0, yc + 16.5), cpt(c2x + 4.0, yc + 16.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    return els


def render_15_rna_conjugates(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Antibody-oligonucleotide conjugate (AOC), C16 lipophilic-siRNA, or engineered EV RNA carrier."""
    els: List[str] = []
    mode = cfg.get("mode", "aoc")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "aoc":
        # Y-shaped IgG Fc + Fab arms with tethered siRNA/PMO payloads
        cx, cy = 64.0, 68.0 + (b - 2) * 2.2
        fab_dx = 19.0 + a * 1.8
        fab_dy = 20.0 + (b % 3) * 2.2
        # Fc stem (2 heavy chains)
        els.append(kit.rect(cx - 6.2, cy, 4.8, 28.0 + (a % 3) * 2.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(kit.rect(cx + 1.4, cy, 4.8, 28.0 + (a % 3) * 2.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.35))
        # Left & right Fab arms
        els.append(kit.path(f"M {fmt(cx - 3.8)} {fmt(cy + 1.0)} L {fmt(cx - fab_dx)} {fmt(cy - fab_dy)}", fill="none", stroke=p["stroke"], sw=1.55))
        els.append(kit.path(f"M {fmt(cx + 3.8)} {fmt(cy + 1.0)} L {fmt(cx + fab_dx)} {fmt(cy - fab_dy)}", fill="none", stroke=p["stroke"], sw=1.55))
        els.append(kit.ellipse(cx - fab_dx, cy - fab_dy - 1.0, 9.0, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, transform=f"rotate(42 {fmt(cx - fab_dx)} {fmt(cy - fab_dy - 1.0)})"))
        els.append(kit.ellipse(cx + fab_dx, cy - fab_dy - 1.0, 9.0, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, transform=f"rotate(-42 {fmt(cx + fab_dx)} {fmt(cy - fab_dy - 1.0)})"))
        # Tethered siRNA duplex payloads attached to Fab / hinge
        n_pay = cfg.get("n_pay", 2)
        py_top = 28.0 + a * 3.0
        els.extend(rna_duplex(18.0, py_top, 42.0, py_top, 4.0, 4 + (b % 3), p2, p3))
        els.extend(rna_duplex(86.0, py_top, 110.0, py_top, 4.0, 4 + (b % 3), p2, p3))
        if n_pay >= 4:
            els.extend(rna_duplex(18.0, 82.0 + (b % 3) * 3.0, 42.0, 82.0 + (b % 3) * 3.0, 3.8, 5, p2, p3))
            els.extend(rna_duplex(86.0, 82.0 + (b % 3) * 3.0, 110.0, 82.0 + (b % 3) * 3.0, 3.8, 5, p2, p3))
    elif mode == "lipophilic":
        # C16 palmitoyl zigzag acyl chain conjugated to siRNA duplex
        yc = 56.0 + (b - 2) * 2.5
        n_zig = 8 + (a % 4)
        zstep = 36.0 / n_zig
        zamp = 3.6 + (b % 3) * 1.2
        zpts = [cpt(18.0 + k * zstep, yc + (zamp if k % 2 == 0 else -zamp)) for k in range(n_zig + 1)]
        els.append(kit.path(path_poly(zpts), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(18.0, yc + zamp, 2.1, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
        els.append(kit.circle(55.5, yc, 3.4, fill=p3["base"], stroke=p3["stroke"], sw=1.2))
        dtilt = (a - 2) * 2.8
        els.extend(rna_duplex(59.0, yc + dtilt, 106.0, yc - dtilt, 5.6, 8 + (idx % 4), p, p2, overhang_top_r=3.5, overhang_bot_l=3.5, fill_band=p["tint"]))
        els.append(kit.circle(59.0, yc + dtilt - 5.6, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.append(kit.circle(106.0, yc - dtilt + 5.6, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        # Albumin / lipid-membrane hydrophobic docking carrier below
        els.append(kit.ellipse(36.0 + a * 2.5, clamp(yc + 26.0, 78.0, 98.0), 15.0 + (b % 3) * 2.0, 8.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.25))
        els.append(kit.line(36.0 + a * 2.5, yc + 6.5, 36.0 + a * 2.5, clamp(yc + 17.0, 70.0, 90.0), stroke=p3["stroke"], sw=1.1, dash="2.5 2"))
    else:  # exosome / EV vesicle carrier
        cx, cy = 64.0 + (a - 2) * 2.0, 64.0 + (b - 2) * 1.8
        r = 30.0 + a * 1.6
        els.append(kit.circle(cx, cy, r, fill=p3["tint"], stroke=p3["stroke"], sw=1.5))
        els.append(kit.circle(cx, cy, r - 5.0, fill=WHITE_LUMEN, stroke=p3["base"], sw=1.15))
        # Tetraspanin / Lamp2b surface proteins around EV rim
        n_surf = 5 + (idx % 5)
        for k in range(n_surf):
            ang = 2.0 * math.pi * k / n_surf + idx * 0.25
            tx, ty = cx + (r + 3.0) * math.cos(ang), cy + (r + 3.0) * math.sin(ang)
            els.append(kit.circle(tx, ty, 3.0 + (b % 2) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Luminal RNA hairpins & duplexes
        els.extend(rna_duplex(cx - 19.0, cy - 8.0, cx + 19.0, cy - 8.0, 4.0, 5 + (a % 3), p2, p))
        els.extend(rna_duplex(cx - 15.0, cy + 10.0, cx + 15.0, cy + 10.0, 4.0, 4 + (b % 3), p, p2))
    return els


def render_16_rna_aptamer_stemloop(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """RNA aptamer fold (stem-loop pocket, 3-way junction, or fluorogenic light-up aptamer) cradling a target ligand."""
    els: List[str] = []
    mode = cfg.get("mode", "3wj")
    a, b = idx % 5, (idx // 5) % 5
    cx = 64.0 + (a - 2) * 2.2
    cy = 64.0 + (b - 2) * 2.0

    if mode == "3wj":
        # Three-way junction aptamer radiating 3 stems around central ligand binding pocket
        r_pock = 11.5 + a * 1.2
        els.append(kit.circle(cx, cy, r_pock, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        angles = [-90.0 + (a - 2) * 10.0, 28.0 + b * 6.0, 152.0 - b * 6.0]
        for k, ang in enumerate(angles):
            ra = math.radians(ang)
            sx, sy = cx + r_pock * math.cos(ra), cy + r_pock * math.sin(ra)
            slen = 16.5 + (k % 2) * 4.0 + ((a + k) % 4) * 1.8
            els.extend(rna_hairpin(sx, sy, ang, slen, 3.4, 5.2, 4 + ((b + k) % 2), p if k != 0 else p3, fill_loop=p["tint"], sw=1.35))
        # Cognate ligand polygon seated in central pocket
        lig_sides = 4 + (idx % 4)
        lpts = kit.regular_polygon_pts(cx, cy, 5.8 + (b % 3) * 0.6, lig_sides, rot_deg=-90.0 + idx * 18.0)
        els.append(kit.polygon([cpt(x, y) for x, y in lpts], fill=p2["base"], stroke=p2["stroke"], sw=1.3))
    elif mode == "fluorogenic":
        # Fluorogenic light-up RNA aptamer (Spinach/Broccoli/Mango motif) with emission rays
        lr = 14.5 + a * 1.4
        els.extend(rna_hairpin(cx, 102.0, -90.0, 20.0 + b * 2.0, 5.0, lr, 4 + (a % 3), p, fill_loop=p["tint"], sw=1.45))
        # Internal G-quartet platform ring + coordinated K+ cations flanking dye
        gy = 70.0 - b * 1.5
        els.append(kit.ellipse(cx, gy, 10.5 + a * 0.7, 4.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.circle(cx - 7.0, gy, 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
        els.append(kit.circle(cx + 7.0, gy, 2.0, fill=p3["base"], stroke=p3["stroke"], sw=0.85))
        # Planar fluorophore chromophore cradled in bulge
        els.append(kit.rect(cx - 8.5, gy - 15.0, 17.0, 8.5, rx=3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.circle(cx, gy - 10.8, 2.4, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=0.9))
        # Fluorescence emission starburst rays radiating outward
        n_rays = 6 + (idx % 5)
        ray_cmds = []
        for k in range(n_rays):
            ang = math.radians(-160.0 + k * (140.0 / max(1, n_rays - 1)) + (a - 2) * 4.0)
            x0, y0 = cx + 21.0 * math.cos(ang), (gy - 11.0) + 21.0 * math.sin(ang)
            x1, y1 = cx + (32.0 + (k % 2) * 4.0) * math.cos(ang), (gy - 11.0) + (32.0 + (k % 2) * 4.0) * math.sin(ang)
            ray_cmds.append(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} L {fmt(clamp(x1))} {fmt(clamp(y1))}")
        els.append(kit.path(" ".join(ray_cmds), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        els.append(kit.circle(cx - 5.0, 102.0, 2.1, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.append(kit.circle(cx + 5.0, 102.0, 2.1, fill=p["base"], stroke=p["stroke"], sw=0.9))
    else:  # asymmetric stem-loop pocket
        els.extend(rna_hairpin(cx - 10.0, 102.0, -90.0, 40.0 + a * 3.2, 5.0, 10.5 + b * 0.9, 6 + (idx % 4), p, fill_loop=p["tint"], sw=1.45))
        # Asymmetric side bulge cradling target protein/small-molecule sphere
        ly = 56.0 + b * 4.0
        els.append(kit.circle(cx + 13.0, ly, 10.5 + (a % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.append(kit.circle(cx + 13.0, ly, 4.6, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.path(f"M {fmt(cx - 4.0)} {fmt(ly - 6.0)} Q {fmt(cx + 4.0)} {fmt(ly - 10.0)} {fmt(cx + 3.0)} {fmt(ly)} Q {fmt(cx + 4.0)} {fmt(ly + 10.0)} {fmt(cx - 4.0)} {fmt(ly + 6.0)}", fill="none", stroke=p3["stroke"], sw=1.3))
        # Contact H-bond ticks & 5'/3' terminal beads
        els.append(kit.line(cx + 1.5, ly - 3.5, cx + 4.5, ly - 3.5, stroke=p2["stroke"], sw=1.0))
        els.append(kit.line(cx + 1.5, ly + 3.5, cx + 4.5, ly + 3.5, stroke=p2["stroke"], sw=1.0))
        els.append(kit.circle(cx - 15.0, 102.0, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.append(kit.circle(cx - 5.0, 102.0, 2.2, fill=p3["base"], stroke=p3["stroke"], sw=0.9))
    return els


def render_17_g_quadruplex(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """RNA G-quadruplex (rG4): 2/3/4 stacked Hoogsteen guanine tetrads, central K+ cations, and propeller/lateral loops."""
    els: List[str] = []
    n_tiers = cfg.get("n_tiers", 3 if idx % 4 != 0 else 2)
    topology = cfg.get("topology", "parallel")
    a, b = idx % 5, (idx // 5) % 5
    cx = 64.0 + (a - 2) * 2.0
    tier_dy = (15.5 + b * 1.2) if n_tiers == 3 else ((20.0 + b * 1.6) if n_tiers == 2 else (12.5 + (b % 3) * 1.0))
    top_y = 64.0 - 0.5 * (n_tiers - 1) * tier_dy
    dx_half = 21.0 + a * 2.0
    dy_persp = 6.5 + b * 1.1

    # Vertical strand pillars connecting corners across tiers
    corners_top = [
        (cx - dx_half, top_y),
        (cx, top_y - dy_persp),
        (cx + dx_half, top_y),
        (cx, top_y + dy_persp),
    ]
    bot_y = top_y + (n_tiers - 1) * tier_dy
    pillar_cmds = []
    for x, y in corners_top:
        pillar_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(x)} {fmt(y + (n_tiers - 1) * tier_dy)}")
    els.append(kit.path(" ".join(pillar_cmds), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))

    # Connecting backbone loops (propeller vs lateral/diagonal)
    if topology == "parallel":
        # Double-chain-reversal propeller loops sweeping outside left & right
        loop_out = 11.0 + b * 2.2
        for side in (-1.0, 1.0):
            lx = cx + side * dx_half
            ox = clamp(lx + side * loop_out)
            els.append(kit.path(f"M {fmt(lx)} {fmt(top_y)} C {fmt(ox)} {fmt(top_y - 4.0)} {fmt(ox)} {fmt(bot_y + 4.0)} {fmt(lx)} {fmt(bot_y)}", fill="none", stroke=p3["stroke"], sw=1.35))
        els.append(kit.path(f"M {fmt(cx)} {fmt(top_y - dy_persp)} Q {fmt(cx + 14.0 + a * 2.0)} {fmt(clamp(top_y - 16.0 - b * 1.5, 17.0, 50.0))} {fmt(cx + dx_half)} {fmt(top_y)}", fill="none", stroke=p3["stroke"], sw=1.25))
    else:  # antiparallel lateral / diagonal loops
        lh = 16.0 + a * 2.5
        els.append(kit.path(f"M {fmt(cx - dx_half)} {fmt(top_y)} Q {fmt(cx)} {fmt(clamp(top_y - lh, 17.0, 50.0))} {fmt(cx + dx_half)} {fmt(top_y)}", fill="none", stroke=p3["stroke"], sw=1.35))
        els.append(kit.path(f"M {fmt(cx - dx_half)} {fmt(bot_y)} Q {fmt(cx)} {fmt(clamp(bot_y + lh, 78.0, 111.0))} {fmt(cx + dx_half)} {fmt(bot_y)}", fill="none", stroke=p3["stroke"], sw=1.35))

    # Draw each planar guanine tetrad (bottom to top for painter's overlap)
    for t in range(n_tiers - 1, -1, -1):
        ty = top_y + t * tier_dy
        quad = [
            cpt(cx - dx_half, ty),
            cpt(cx, ty - dy_persp),
            cpt(cx + dx_half, ty),
            cpt(cx, ty + dy_persp),
        ]
        els.append(kit.polygon(quad, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # Corner guanine base blocks
        for qx, qy in quad:
            els.append(kit.circle(qx, qy, 2.8 + (a % 2) * 0.5, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Central coordinated K+/Na+ cation sphere between tiers
        if t > 0:
            els.append(kit.circle(cx, ty - tier_dy * 0.5, 3.8 + (b % 3) * 0.5, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    # Flanking 5' & 3' ssRNA overhang tails
    els.append(kit.line(clamp(cx - dx_half - 10.0), top_y + 3.0, cx - dx_half, top_y, stroke=p["stroke"], sw=1.3))
    els.append(kit.line(cx + dx_half, bot_y, clamp(cx + dx_half + 10.0), bot_y - 3.0, stroke=p["stroke"], sw=1.3))
    return els


def render_18_hammerhead_ribozyme(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Hammerhead ribozyme: 3 helical stems (I, II, III) converging on catalytic core with Mg2+ & cleavage mark."""
    els: List[str] = []
    a, b = idx % 5, (idx // 5) % 5
    rot = cfg.get("rot", (idx % 8) * 18.0) + b * 7.0
    cx, cy = 64.0 + (a - 2) * 1.8, 64.0 + (b - 2) * 1.8
    r_core = 9.8 + a * 0.9

    # Central conserved CUGA/GAAA catalytic core ring
    els.append(kit.circle(cx, cy, r_core, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))

    # Stems I, II, III at ~120 deg intervals
    stem_angles = [rot - 90.0, rot + 30.0, rot + 150.0]
    open_stem = idx % 3  # Type I / II / III circular permutation (which stem has open 5'/3' ends)
    for k, ang in enumerate(stem_angles):
        ra = math.radians(ang)
        sx, sy = cx + r_core * math.cos(ra), cy + r_core * math.sin(ra)
        slen = 20.0 + ((k + a) % 4) * 2.5 + b * 0.8
        if k == open_stem:
            ex, ey = sx + slen * math.cos(ra), sy + slen * math.sin(ra)
            els.extend(rna_duplex(sx, sy, ex, ey, 4.0, 4 + (idx % 3), p, p3))
        else:
            els.extend(rna_hairpin(sx, sy, ang, slen, 3.8, 5.4, 4 + ((k + b) % 3), p if k != 1 else p3, fill_loop=p["tint"], sw=1.4))

    # Coordinated catalytic Mg2+ ion sphere inside core
    els.append(kit.circle(cx, cy, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.2))

    # Scissile phosphodiester cleavage arrowhead at core-Stem I/III junction
    ca = math.radians(stem_angles[open_stem] + 24.0)
    ax, ay = cx + (r_core + 11.0) * math.cos(ca), cy + (r_core + 11.0) * math.sin(ca)
    tx, ty = cx + (r_core + 1.5) * math.cos(ca), cy + (r_core + 1.5) * math.sin(ca)
    els.append(kit.line(clamp(ax), clamp(ay), clamp(tx), clamp(ty), stroke=p2["stroke"], sw=1.3))
    els.append(arrow_head(tx, ty, tx - ax, ty - ay, 4.2, p2["base"], p2["stroke"]))

    # Optional tertiary loop-loop kissing interaction dashed arc (extended hammerhead)
    if idx % 2 == 1:
        a1, a2 = math.radians(stem_angles[(open_stem + 1) % 3]), math.radians(stem_angles[(open_stem + 2) % 3])
        p1x, p1y = cx + 34.0 * math.cos(a1), cy + 34.0 * math.sin(a1)
        p2x, p2y = cx + 34.0 * math.cos(a2), cy + 34.0 * math.sin(a2)
        els.append(kit.path(f"M {fmt(clamp(p1x))} {fmt(clamp(p1y))} Q {fmt(cx)} {fmt(cy + 24.0 * math.sin(0.5 * (a1 + a2)))} {fmt(clamp(p2x))} {fmt(clamp(p2y))}", fill="none", stroke=p3["stroke"], sw=1.1, dash="3 2.5"))
    return els


def render_19_hairpin_hdv_ribozyme(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Hairpin (docked two-domain), HDV nested double-pseudoknot, Twister, or Group I intron ribozyme."""
    els: List[str] = []
    mode = cfg.get("mode", "hairpin")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "hairpin":
        # Two parallel docked internal-loop domains (Domain A & Domain B) connected by a 4-way hinge
        sep = 14.5 + a * 2.2
        sh = 44.0 + b * 2.8
        els.extend(rna_hairpin(64.0 - sep, 96.0, -90.0, sh, 4.4, 6.8, 6 + (a % 4), p, fill_loop=p["tint"], sw=1.4))
        els.extend(rna_hairpin(64.0 + sep, 96.0, -90.0, sh - (a % 3) * 3.0, 4.4, 6.8, 6 + (b % 4), p3, fill_loop=p3["tint"], sw=1.4))
        # Docked internal loop A-B interaction interface (bulge circles + tertiary H-bond rungs)
        ly = 56.0 + b * 3.2
        els.append(kit.circle(64.0 - sep, ly, 8.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.circle(64.0 + sep, ly, 8.0, fill=p3["tint"], stroke=p3["stroke"], sw=1.35))
        els.append(kit.path(f"M {fmt(64.0 - sep + 8.0)} {fmt(ly - 4.0)} L {fmt(64.0 + sep - 8.0)} {fmt(ly - 4.0)} M {fmt(64.0 - sep + 8.0)} {fmt(ly + 4.0)} L {fmt(64.0 + sep - 8.0)} {fmt(ly + 4.0)}", fill="none", stroke=p2["stroke"], sw=1.2, dash="2.5 2"))
        # Hinge crossover at bottom + cleavage triangle
        els.append(kit.path(f"M {fmt(64.0 - sep + 4.5)} 96 Q 64 {fmt(104.0 + (a % 3) * 2.5)} {fmt(64.0 + sep - 4.5)} 96", fill="none", stroke=p["stroke"], sw=1.35))
        els.append(arrow_head(64.0 - sep - 9.5, ly, 1.0, 0.0, 4.4, p2["base"], p2["stroke"]))
    elif mode == "hdv":
        # HDV / Twister / Pistol nested double-pseudoknot (P1, P2, P3, P4 coaxial stack + P1.1 pseudoknot)
        x_l = 32.0 + a * 2.0
        x_r = 96.0 - a * 2.0
        els.extend(rna_duplex(x_l, 30.0 + b * 2.0, x_l, 96.0 - (b % 2) * 4.0, 4.6, 7 + (a % 4), p, p))
        els.extend(rna_duplex(x_r, 30.0 + (b % 3) * 2.5, x_r, 96.0, 4.6, 7 + (b % 4), p3, p3))
        # Nested pseudoknot crossover bridge P1.1
        by = 54.0 + a * 4.2
        els.extend(rna_duplex(x_l + 7.5, by, x_r - 7.5, by, 4.0, 4 + (b % 3), p2, p2, fill_band=p2["tint"]))
        # Top & bottom connecting loops
        els.append(kit.path(f"M {fmt(x_l)} {fmt(30.0 + b * 2.0)} Q 64 {fmt(16.0 + a * 1.5)} {fmt(x_r)} {fmt(30.0 + (b % 3) * 2.5)}", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(kit.path(f"M {fmt(x_l)} {fmt(96.0 - (b % 2) * 4.0)} Q 64 {fmt(110.0 - a * 1.2)} {fmt(x_r)} 96", fill="none", stroke=p3["stroke"], sw=1.4))
        # Catalytic C75 & Mg2+ active site pip
        els.append(kit.circle(64.0 + (b - 2) * 3.0, by - 12.0, 4.2 + (a % 3) * 0.5, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    else:  # group_i_intron / group_ii / rnase_p / flexizyme
        # Catalytic intron core with exogenous Guanosine (G-OH) / cofactor attack
        els.append(kit.ellipse(64.0, 60.0 + (b - 2) * 2.0, 23.0 + a * 2.0, 19.5 + (b % 3) * 1.8, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.extend(rna_hairpin(42.0, 48.0, -145.0 + a * 6.0, 15.0 + b * 2.0, 3.2, 4.6, 4, p, sw=1.3))
        els.extend(rna_hairpin(86.0, 48.0, -35.0 - a * 6.0, 15.0 + a * 2.0, 3.2, 4.6, 4, p3, sw=1.3))
        # Exon 1 & Exon 2 flanking blocks at bottom
        els.append(kit.rect(19.0, 92.0, 22.0 + a * 1.5, 10.0, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.3))
        els.append(kit.rect(87.0 - a * 1.5, 92.0, 22.0 + a * 1.5, 10.0, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.3))
        # Exogenous cofactor polygon docking into catalytic cleft
        gpts = kit.regular_polygon_pts(64.0, 60.0 + (b - 2) * 2.0, 6.4, 5 + (idx % 3), rot_deg=idx * 18.0)
        els.append(kit.polygon([cpt(x, y) for x, y in gpts], fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.line(64.0, 68.0, 44.0 + a * 2.0, 90.0, stroke=p2["stroke"], sw=1.25, dash="3 2"))
        els.append(arrow_head(43.0 + a * 2.0, 91.0, -0.6, 0.8, 4.0, p2["base"], p2["stroke"]))
    return els


def render_20_riboswitch_off(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Ligand-sensing riboswitch (OFF state): metabolite-bound aptamer stabilizing terminator or RBS-sequester hairpin."""
    els: List[str] = []
    mode = cfg.get("mode", "terminator")
    a, b = idx % 5, (idx // 5) % 5
    yc = 86.0 + (b - 2) * 2.0

    # mRNA baseline
    els.append(kit.line(18.0, yc, 110.0, yc, stroke=p["stroke"], sw=1.45))

    # Left: Ligand-bound aptamer domain (2-stem or 3-stem pocket)
    ax = 37.0 + a * 2.2
    els.append(kit.circle(ax, yc - 24.0, 10.0 + (b % 3) * 0.8, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    els.extend(rna_hairpin(ax - 7.5, yc - 31.0, -130.0 + a * 4.0, 12.0 + b * 2.2, 2.8, 4.0, 3, p, fill_loop=p["tint"], sw=1.3))
    els.extend(rna_hairpin(ax + 7.5, yc - 31.0, -50.0 - a * 4.0, 12.0 + a * 2.2, 2.8, 4.0, 3, p, fill_loop=p["tint"], sw=1.3))
    els.extend(rna_duplex(ax, yc - 13.5, ax, yc - 0.5, 3.2, 3, p, p))
    # Bound cognate metabolite ligand inside aptamer pocket
    lig_sides = 4 + (idx % 4)
    lpts = kit.regular_polygon_pts(ax, yc - 24.0, 5.2, lig_sides, rot_deg=idx * 20.0)
    els.append(kit.polygon([cpt(x, y) for x, y in lpts], fill=p2["base"], stroke=p2["stroke"], sw=1.3))

    # Right: Expression platform terminator / RBS-sequester hairpin
    tx = 79.0 + (b - 2) * 2.2
    els.extend(rna_hairpin(tx, yc - 0.5, -90.0, 30.0 + a * 3.5, 4.2, 6.0, 5 + (b % 3), p2, fill_loop=p2["tint"], sw=1.45))
    if mode == "terminator":
        # Poly-U termination tract pips + OFF T-bar halt
        n_u = 4 + (a % 3)
        for k in range(n_u):
            els.append(kit.circle(clamp(tx + 8.0 + k * 4.2), yc, 1.9, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        els.append(kit.line(tx + 12.0, yc - 28.0, clamp(tx + 24.0), yc - 28.0, stroke=p2["stroke"], sw=1.4))
        els.append(tbar(clamp(tx + 24.0), yc - 28.0, 1.0, 0.0, 5.0, p2["stroke"], sw=1.5))
    else:  # rbs_sequester
        # Sequestered Shine-Dalgarno RBS bar trapped inside right stem wall + blocked ribosome
        els.append(kit.rect(tx + 2.0, yc - 24.0, 4.5, 12.0 + (a % 3) * 2.0, rx=1.4, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
        els.append(kit.line(tx + 12.0, yc - 16.0, clamp(tx + 23.0), yc - 16.0, stroke=p2["stroke"], sw=1.4))
        els.append(tbar(clamp(tx + 23.0), yc - 16.0, 1.0, 0.0, 5.0, p2["stroke"], sw=1.5))
    return els


def render_21_riboswitch_on(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Ligand-sensing riboswitch (ON state): antiterminator stem or exposed RBS with active transcription/translation."""
    els: List[str] = []
    mode = cfg.get("mode", "antiterminator")
    a, b = idx % 5, (idx // 5) % 5
    yc = 86.0 + (b - 2) * 2.0

    els.append(kit.line(18.0, yc, 108.0, yc, stroke=p["stroke"], sw=1.45))

    # Left: Open/reconfigured aptamer stem + bound effector ligand
    ax = 33.0 + a * 2.2
    ah = 22.0 + b * 3.0
    els.extend(rna_hairpin(ax, yc - 0.5, -96.0 + a * 3.0, ah, 3.8, 5.4, 4 + (a % 3), p, fill_loop=p["tint"], sw=1.35))
    lpts = kit.regular_polygon_pts(ax - 1.0, yc - ah - 4.0, 4.2, 4 + (idx % 4), rot_deg=idx * 18.0)
    els.append(kit.polygon([cpt(x, y) for x, y in lpts], fill=p2["base"], stroke=p2["stroke"], sw=1.15))

    if mode == "antiterminator":
        # Alternative antiterminator stem leaning over the aptamer-platform boundary
        els.extend(rna_hairpin(58.0 + b * 1.8, yc - 0.5, -66.0 - a * 5.0, 24.0 + a * 2.8, 4.2, 5.8, 5 + (b % 3), p3, fill_loop=p3["tint"], sw=1.4))
        # Active transcription readthrough arrow + RNAP oval on right
        els.append(kit.ellipse(91.0, yc - 15.0 - (a % 3) * 2.0, 12.0 + (b % 3) * 1.2, 8.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.35))
        els.append(kit.line(74.0, clamp(yc + 11.0, 92.0, 106.0), 106.0, clamp(yc + 11.0, 92.0, 106.0), stroke=p3["stroke"], sw=1.45))
        els.append(arrow_head(108.0, clamp(yc + 11.0, 92.0, 106.0), 1.0, 0.0, 4.4, p3["base"], p3["stroke"]))
    else:  # rbs_exposed
        # Unpaired open Shine-Dalgarno RBS dome + docked active 70S ribosome translating CDS
        rx = 84.0 + (a - 2) * 2.5
        els.append(sbol_rbs(60.0 + b * 1.6, yc, 5.0, p3["base"], p3["stroke"]))
        els.extend(ribosome_80s(rx, yc - 2.0, 0.88 + (b % 3) * 0.05, p3, p))
        els.append(kit.path(rna_wave_path(rx, yc - 12.0, clamp(rx + 8.0), clamp(yc - 30.0 - a * 3.0, 26.0, 56.0), 3.0, 1.8 + b * 0.3), fill="none", stroke=p2["stroke"], sw=1.35))
        els.append(arrow_head(107.0, yc, 1.0, 0.0, 4.0, p3["base"], p3["stroke"]))

    # Conformational switch curved arrow above
    els.append(kit.path(f"M {fmt(40.0 + a * 2.0)} 34 Q 62 {fmt(18.0 + b * 2.0)} {fmt(80.0 + (b - 2) * 2.0)} 34", fill="none", stroke=p2["stroke"], sw=1.25, dash="3 2"))
    els.append(arrow_head(81.0 + (b - 2) * 2.0, 35.0, 0.8, 0.6, 3.8, p2["base"], p2["stroke"]))
    return els


def render_22_toehold_switch(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Toehold switch translational regulator: 5' ssRNA toehold + RBS/AUG hairpin unwound by trigger RNA."""
    els: List[str] = []
    state = cfg.get("state", "opening")
    a, b = idx % 5, (idx // 5) % 5
    yc = 88.0 + (b - 2) * 2.0

    if state == "closed":
        # Closed OFF state: single-stranded 5' toehold overhang on left + tight hairpin sequestering RBS (loop) & AUG (bulge)
        hx = 52.0 + a * 2.2
        sh = 38.0 + b * 3.2
        els.append(kit.path(rna_wave_path(18.0, yc, hx - 6.0, yc, 2.8 + (a % 3) * 0.7, 1.8 + b * 0.35), fill="none", stroke=p2["stroke"], sw=1.55))
        els.extend(rna_hairpin(hx, yc - 0.5, -90.0, sh, 5.2, 9.2 + (a % 3) * 0.8, 7 + (a % 3), p, fill_loop=p["tint"], sw=1.45))
        # Sequestered RBS highlight inside apical loop + AUG bulge circle on stem
        els.append(kit.circle(hx, clamp(yc - sh - 6.0, 22.0, 56.0), 4.2, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.circle(hx + 7.5, yc - 20.0 - a * 1.8, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        # Downstream reporter CDS blocked
        els.append(kit.line(hx + 5.5, yc, 108.0, yc, stroke=p["stroke"], sw=1.4))
        els.append(sbol_cds(hx + 16.0, yc, clamp(106.0 - (hx + 16.0), 22.0, 34.0), 11.0, p["tint"], p["stroke"]))
        els.append(tbar(hx + 14.0, yc - 15.0, 1.0, 0.0, 4.5, p2["stroke"]))
    else:  # opening / triggered ON state
        # Linear trigger RNA hybridized to the 5' toehold + left stem wall, unwinding the hairpin
        ty = 48.0 + b * 3.2
        dx1 = 56.0 + a * 3.0
        els.extend(rna_duplex(18.0, ty, dx1, ty, 4.8, 7 + (idx % 5), p2, p, fill_band=p2["tint"]))
        # Unwound open RBS + AUG exposed along lower-right linear track
        oy = 84.0 + (a - 2) * 2.2
        els.append(kit.path(f"M {fmt(dx1)} {fmt(ty + 4.8)} Q {fmt(dx1 + 8.0)} {fmt(oy)} {fmt(dx1 + 18.0)} {fmt(oy)} L 110 {fmt(oy)}", fill="none", stroke=p["stroke"], sw=1.5))
        els.append(sbol_rbs(clamp(dx1 + 12.0, 64.0, 82.0), oy, 4.8, p3["base"], p3["stroke"]))
        els.append(sbol_cds(clamp(dx1 + 20.0, 74.0, 86.0), oy, clamp(108.0 - clamp(dx1 + 20.0, 74.0, 86.0), 20.0, 32.0), 11.0, p3["tint"], p3["stroke"]))
        # Active ribosome recruited onto exposed RBS/AUG
        els.extend(ribosome_80s(92.0 - (b % 3) * 2.5, oy - 20.0, 0.84, p3, p))
        els.append(arrow_head(109.0, oy - 20.0, 1.0, 0.0, 4.0, p3["base"], p3["stroke"]))
        # Trigger invasion arrow from left
        els.append(kit.line(20.0, clamp(ty - 16.0, 20.0, 40.0), 42.0 + a * 2.0, clamp(ty - 16.0, 20.0, 40.0), stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(44.0 + a * 2.0, clamp(ty - 16.0, 20.0, 40.0), 1.0, 0.0, 4.0, p2["base"], p2["stroke"]))
    return els


def render_23_pseudoknot_frameshift(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """H-type RNA pseudoknot (coaxial Stem 1 + Stem 2 bridged by Loop 1 & Loop 2) & -1 ribosomal frameshifting."""
    els: List[str] = []
    prf = cfg.get("prf", idx % 2 == 1)
    a, b = idx % 5, (idx // 5) % 5
    yc = 58.0 + (b - 2) * 2.4
    s1_w = 21.0 + a * 2.2
    s2_w = 21.0 + b * 2.2
    gap = 5.5 + (a % 4) * 1.8
    x0 = 64.0 - (s1_w + gap + s2_w) * 0.5
    x1 = x0 + s1_w
    x2 = x1 + gap
    x3 = x2 + s2_w

    # Stem 1 (left coaxial helix) & Stem 2 (right coaxial helix)
    els.extend(rna_duplex(x0, yc, x1, yc, 5.4, 4 + (a % 4), p, p, fill_band=p["tint"]))
    els.extend(rna_duplex(x2, yc, x3, yc, 5.4, 4 + (b % 4), p2, p2, fill_band=p2["tint"]))
    # Coaxial junction continuation between Stem 1 bottom & Stem 2 top
    els.append(kit.line(x1, yc + 5.4, x2, yc - 5.4, stroke=p["stroke"], sw=1.4))

    # Loop 1 arching across the top (from Stem 1 top-right to Stem 2 top-right)
    l1_h = 20.0 + a * 3.5
    els.append(kit.path(f"M {fmt(x1)} {fmt(yc - 5.4)} Q {fmt(0.5 * (x1 + x3))} {fmt(clamp(yc - 5.4 - l1_h, 17.0, 50.0))} {fmt(x3)} {fmt(yc - 5.4)}", fill="none", stroke=p3["stroke"], sw=1.45))
    # Loop 2 arching across the bottom (from Stem 1 bottom-left to Stem 2 bottom-left)
    l2_h = 20.0 + b * 3.5
    els.append(kit.path(f"M {fmt(x0)} {fmt(yc + 5.4)} Q {fmt(0.5 * (x0 + x2))} {fmt(clamp(yc + 5.4 + l2_h, 76.0, 110.0))} {fmt(x2)} {fmt(yc + 5.4)}", fill="none", stroke=p3["stroke"], sw=1.45))

    # 5' and 3' flanking ssRNA ends
    els.append(kit.line(18.0, yc - 5.4, x0, yc - 5.4, stroke=p["stroke"], sw=1.4))
    els.append(kit.line(x3, yc + 5.4, 110.0, yc + 5.4, stroke=p2["stroke"], sw=1.4))

    if prf:
        # Programmed -1 ribosomal frameshift slippery-site pips & stalled ribosome
        n_slip = 3 + (a % 3)
        for k in range(n_slip):
            els.append(kit.circle(19.5 + k * 3.8, yc - 5.4, 1.5, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
        els.extend(ribosome_80s(26.0 + (b % 3) * 2.5, clamp(yc + 18.0, 68.0, 86.0), 0.72, p3, p))
        els.append(kit.line(35.0, clamp(yc + 34.0, 86.0, 105.0), 21.0, clamp(yc + 34.0, 86.0, 105.0), stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(19.5, clamp(yc + 34.0, 86.0, 105.0), -1.0, 0.0, 3.8, p2["base"], p2["stroke"]))
    return els


def render_24_kissing_loops(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """RNA kissing-loop complex (180-deg collinear, 120-deg bent, or 2-helix RNA origami double-crossover tile)."""
    els: List[str] = []
    mode = cfg.get("mode", "collinear")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "origami_tile":
        # 2-helix antiparallel RNA origami tile interlocked by kissing loops in center
        dy_row = 18.0 + a * 2.0
        for row, ry in enumerate((64.0 - dy_row, 64.0 + dy_row)):
            els.extend(rna_duplex(19.0, ry, 51.0, ry, 4.6, 5 + (b % 3), p if row == 0 else p3, p if row == 0 else p3))
            els.extend(rna_duplex(77.0, ry, 109.0, ry, 4.6, 5 + (b % 3), p3 if row == 0 else p, p3 if row == 0 else p))
            # Central kissing-loop duplex bridge
            els.extend(rna_duplex(53.0, ry, 75.0, ry, 4.2, 4 + (a % 2), p2, p2, fill_band=p2["tint"]))
        # Double-crossover (DX) vertical strand exchanges linking upper & lower helices
        for cx_dx in (33.0 + b * 2.4, 95.0 - b * 2.4):
            els.append(kit.line(cx_dx - 2.4, 64.0 - dy_row + 4.6, cx_dx + 2.4, 64.0 + dy_row - 4.6, stroke=p["stroke"], sw=1.35))
            els.append(kit.line(cx_dx + 2.4, 64.0 - dy_row + 4.6, cx_dx - 2.4, 64.0 + dy_row - 4.6, stroke=p3["stroke"], sw=1.35))
    elif mode == "bent":
        # 120-deg bent kissing-loop dimer (e.g. ColE1 / synthetic RNA angle brick)
        ang_l = -26.0 - a * 4.5
        ang_r = -154.0 + a * 4.5
        slen = 23.0 + b * 2.4
        els.extend(rna_hairpin(23.0, 90.0, ang_l, slen, 4.6, 9.0 + (a % 3) * 0.8, 5 + (b % 2), p, fill_loop=p["tint"], sw=1.4))
        els.extend(rna_hairpin(105.0, 90.0, ang_r, slen, 4.6, 9.0 + (a % 3) * 0.8, 5 + (b % 2), p3, fill_loop=p3["tint"], sw=1.4))
        # Inter-loop Watson-Crick kissing-loop rungs at apex
        els.extend(rna_duplex(53.0, 56.0 - a * 1.6, 75.0, 56.0 - a * 1.6, 4.6, 5 + (a % 3), p2, p2, fill_band=p2["tint"]))
    else:  # collinear 180-deg kissing loops (with coaxial helical envelope + Mg2+/Rop stabilization arches for h >= 44px)
        yc = 64.0 + (b - 2) * 2.0
        tilt_deg = (-14.0, -9.0, 9.0, 14.0, -11.5)[a]
        rad_t = math.radians(tilt_deg)
        dx_s = 45.0 * math.cos(rad_t)
        dy_s = 45.0 * math.sin(rad_t)
        lx, ly = clamp(64.0 - dx_s, 18.0, 30.0), clamp(yc - dy_s, 36.0, 92.0)
        rx, ry = clamp(64.0 + dx_s, 98.0, 110.0), clamp(yc + dy_s, 36.0, 92.0)
        slen = 23.0 + (b % 4) * 1.8
        lr = 11.5 + (a % 3) * 1.2
        els.extend(rna_hairpin(lx, ly, tilt_deg, slen, 5.2, lr, 5 + (a % 3), p, fill_loop=p["tint"], sw=1.45))
        els.extend(rna_hairpin(rx, ry, 180.0 + tilt_deg, slen, 5.2, lr, 5 + (b % 3), p3, fill_loop=p3["tint"], sw=1.45))
        # Kissing-loop intermolecular base-pair rungs across the central loop interface
        n_kr = 5 + (idx % 4)
        rungs = " ".join(f"M 57.0 {fmt(yc - 9.0 + k * (18.0 / max(1, n_kr - 1)))} L 71.0 {fmt(yc - 9.0 + k * (18.0 / max(1, n_kr - 1)))}" for k in range(n_kr))
        els.append(kit.path(rungs, fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
        els.append(kit.rect(55.5, yc - 11.5, 17.0, 23.0, rx=4.2, fill="none", stroke=p2["base"], sw=1.15))
        # Upper & lower tertiary-interaction bracket / Mg2+ coordination spheres flanking kissing helix
        els.append(kit.circle(64.0, clamp(yc - 20.5 - (a % 3) * 1.8, 22.0, 48.0), 3.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.circle(64.0, clamp(yc + 20.5 + (b % 3) * 1.8, 80.0, 106.0), 3.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
    return els


def render_25_rna_thermometer(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """RNA thermometer (FourU / ROSE): temperature-dependent hairpin zipper melting to expose RBS."""
    els: List[str] = []
    state = cfg.get("state", "melting")
    a, b = idx % 5, (idx // 5) % 5
    yc = 90.0 + (b - 2) * 1.8

    # Left thermometer bulb glyph indicating cold vs heat
    tx = 23.0 + (a % 3) * 1.2
    els.append(kit.rect(tx - 3.5, 22.0, 7.0, 54.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
    fill_h = (14.0 + a * 2.2) if state == "cold" else ((27.0 + a * 2.2) if state == "melting" else (40.0 + a * 2.0))
    fill_c = p["base"] if state == "cold" else p2["base"]
    els.append(kit.rect(tx - 2.0, 74.0 - fill_h, 4.0, fill_h, rx=1.8, fill=fill_c, stroke="none"))
    els.append(kit.circle(tx, 80.0, 6.8, fill=fill_c, stroke=p2["stroke"] if state != "cold" else p["stroke"], sw=1.35))

    # RNA thermometer fold on right
    rx = 70.0 + (a - 2) * 3.0
    els.append(kit.line(40.0, yc, 110.0, yc, stroke=p["stroke"], sw=1.45))
    if state == "cold":
        sh = 38.0 + b * 3.4
        els.extend(rna_hairpin(rx, yc - 0.5, -90.0, sh, 5.2, 8.2 + (a % 3) * 1.0, 7 + (a % 4), p, fill_loop=p["tint"], sw=1.45))
        els.append(kit.rect(rx + 2.5, yc - 22.0 - a * 2.0, 4.4, 12.0 + (b % 3) * 2.0, rx=1.2, fill=p3["base"], stroke=p3["stroke"], sw=1.0))
    elif state == "melting":
        # Partially unzipped stem with broken dashed rungs & thermal heat waves
        stem_b = 16.0 + b * 2.4
        els.extend(rna_duplex(rx, yc - 0.5, rx, yc - stem_b, 5.2, 3 + (a % 3), p, p))
        bw = 15.0 + a * 2.4
        bh = 52.0 + b * 2.8
        els.append(kit.path(f"M {fmt(rx - 5.2)} {fmt(yc - stem_b)} Q {fmt(rx - bw)} {fmt(yc - bh * 0.75)} {fmt(rx)} {fmt(clamp(yc - bh, 19.0, 52.0))} Q {fmt(rx + bw)} {fmt(yc - bh * 0.75)} {fmt(rx + 5.2)} {fmt(yc - stem_b)}", fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
        # Thermal wavy lines
        n_w = 2 + (idx % 3)
        for k in range(n_w):
            els.append(kit.path(rna_wave_path(40.0, 28.0 + k * 11.0, 56.0 + a * 1.5, 28.0 + k * 11.0, 2.2, 1.5), fill="none", stroke=p2["stroke"], sw=1.1))
    else:  # melted_hot
        # Fully melted open ssRNA wave with exposed RBS & active ribosome
        els.append(kit.path(rna_wave_path(40.0, yc, 108.0, yc, 5.5 + a * 1.4, 2.2 + b * 0.3, phase=idx * 0.6), fill="none", stroke=p2["stroke"], sw=1.5))
        els.append(sbol_rbs(66.0 + a * 2.0, yc - 4.0, 5.2, p3["base"], p3["stroke"]))
        els.extend(ribosome_80s(91.0 - (b % 3) * 2.5, yc - 22.0 - (a % 3) * 2.0, 0.85, p3, p))
        for k in range(2 + (a % 3)):
            els.append(kit.path(rna_wave_path(40.0, 24.0 + k * 9.5, 58.0 + b * 1.5, 24.0 + k * 9.5, 2.4, 1.8), fill="none", stroke=p2["stroke"], sw=1.15))
    return els


def render_26_spliceosome_snrnp(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Spliceosome snRNP assembly (U1, U2, U4/U6·U5 tri-snRNP complexes E/A/B/C) around pre-mRNA intron."""
    els: List[str] = []
    stage = cfg.get("stage", "B")
    a, b = idx % 5, (idx // 5) % 5
    yc = 88.0 + (b - 2) * 2.0

    # Exon 1 & Exon 2 with arched intron loop
    ew = 18.0 + a * 1.4
    els.append(kit.rect(18.0, yc - 6.0, ew, 12.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.rect(110.0 - ew, yc - 6.0, ew, 12.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.4))
    arch_h = 30.0 + a * 3.8 + b * 1.5
    els.append(kit.path(f"M {fmt(18.0 + ew)} {fmt(yc)} C {fmt(22.0 + ew)} {fmt(clamp(yc - arch_h, 24.0, 62.0))} {fmt(106.0 - ew)} {fmt(clamp(yc - arch_h, 24.0, 62.0))} {fmt(110.0 - ew)} {fmt(yc)}", fill="none", stroke=p["stroke"], sw=1.45))

    # Branchpoint adenosine pip on intron
    els.append(kit.circle(75.0 + (a - 2) * 1.8, yc - arch_h * 0.52, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1))

    # U1 snRNP (5' splice site) & U2 snRNP (branchpoint)
    if stage in ("E", "A", "B"):
        els.append(kit.circle(42.0 + (a - 2) * 1.5, yc - 16.0, 9.2 + (b % 3) * 1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
        els.append(kit.circle(42.0 + (a - 2) * 1.5, yc - 16.0, 3.5, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    if stage == "E":
        # SF1 at branchpoint + U2AF65/U2AF35 heterodimer at 3' splice site / polypyrimidine tract
        els.append(kit.circle(74.0 + a * 1.2, yc - 19.0 - b * 1.5, 6.8 + (a % 3) * 0.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.ellipse(86.0, yc - 11.0, 7.5 + (b % 2) * 1.5, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(kit.circle(89.0, yc - 19.0, 4.8, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
    if stage in ("A", "B", "C"):
        els.append(kit.circle(76.0 + (b - 2) * 1.6, yc - 20.0, 10.2 + (a % 3) * 1.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.append(kit.circle(76.0 + (b - 2) * 1.6, yc - 20.0, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    if stage in ("B", "C"):
        # U4/U6·U5 tri-snRNP docking cluster above
        ty = 31.0 + a * 2.2
        els.append(kit.circle(64.0 + (b - 2) * 2.5, ty, 11.2 + (a % 3) * 1.0, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(kit.circle(48.0 + a * 1.5, ty + 7.0, 8.2 + (b % 3) * 0.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.3))
        if stage == "B":
            els.append(kit.circle(80.0 - a * 1.5, ty + 7.0, 8.2 + (b % 3) * 0.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
    # Nucleophilic 2'-OH attack curved arrow from branchpoint A to 5' SS
    if stage in ("B", "C"):
        els.append(kit.path(f"M 72 {fmt(yc - 10.0)} Q 58 {fmt(yc + 9.0 + (a % 3) * 2.5)} 41 {fmt(yc - 4.0)}", fill="none", stroke=p2["stroke"], sw=1.25, dash="3 2"))
        els.append(arrow_head(40.5, yc - 4.5, -0.7, -0.7, 3.8, p2["base"], p2["stroke"]))
    return els


def render_27_intron_lariat(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Excised intron 2'-5' lariat loop + ligated mature exons with Exon Junction Complex (EJC)."""
    els: List[str] = []
    mode = cfg.get("mode", "lariat")
    a, b = idx % 5, (idx // 5) % 5
    cx = 64.0 + (a - 2) * 3.0

    # Ligated Exon 1 + Exon 2 mature mRNA at bottom
    y_mrna = 92.0 + (b - 2) * 2.2
    split_x = 64.0 + (a - 2) * 3.8
    els.append(kit.line(18.0, y_mrna, 110.0, y_mrna, stroke=p["stroke"], sw=1.4))
    els.append(kit.rect(24.0, y_mrna - 6.5, split_x - 24.0, 13.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.rect(split_x, y_mrna - 6.5, 104.0 - split_x, 13.0, rx=2.2, fill=p3["base"], stroke=p3["stroke"], sw=1.4))
    # Exon Junction Complex (EJC) trimer docked ~24 nt upstream of splice junction
    ejc_x = split_x - 10.0
    els.append(kit.circle(ejc_x - 4.0, y_mrna - 12.0, 4.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.2))
    els.append(kit.circle(ejc_x + 2.5, y_mrna - 14.5, 3.9, fill=p2["base"], stroke=p2["stroke"], sw=1.15))

    if mode == "lariat":
        # Excised intron 2'-5' lariat ring with dangling 3' tail floating above
        lr = 14.5 + a * 1.8
        ly = 38.0 + b * 2.6
        els.append(kit.circle(cx - 5.0, ly, lr, fill=p2["tint"], stroke=p2["stroke"], sw=1.55))
        # Branchpoint adenosine 2'-5' covalent knot at varied phase angle
        ba = math.radians(-15.0 + b * 12.0)
        kx, ky = (cx - 5.0) + lr * math.cos(ba), ly + lr * math.sin(ba)
        els.append(kit.circle(kx, ky, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        # Dangling 3' intron tail extending right from branchpoint
        els.append(kit.path(rna_wave_path(kx + 4.0, ky, clamp(kx + 18.0 + a * 2.5, 60.0, 109.0), clamp(ky + 8.0 + b * 3.0, 26.0, 74.0), 3.0, 1.6 + a * 0.25), fill="none", stroke=p2["stroke"], sw=1.45))
        # Upward excision arrow
        els.append(kit.line(split_x, y_mrna - 17.0, split_x, clamp(ly + lr + 5.0, 56.0, 74.0), stroke=p3["stroke"], sw=1.2, dash="3 2"))
        els.append(arrow_head(split_x, clamp(ly + lr + 4.0, 55.0, 73.0), 0.0, -1.0, 3.8, p3["base"], p3["stroke"]))
    else:  # debranching DBR1 opening lariat
        lr = 13.5 + a * 1.8
        ly = 40.0 + b * 2.5
        lpts = [cpt(cx - 10.0 + lr * math.cos(2.0 * math.pi * k / 24.0), ly + lr * math.sin(2.0 * math.pi * k / 24.0)) for k in range(24)]
        els.append(kit.path(path_poly(lpts, closed=True), fill="none", stroke=p2["stroke"], sw=1.5, dash="5 2.5"))
        # DBR1 debranching enzyme cleft cutting the 2'-5' bond
        els.append(kit.ellipse(clamp(cx + 16.0 + (b - 2) * 2.0, 68.0, 96.0), ly, 11.5 + (a % 3) * 1.4, 9.5 + (b % 3) * 1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
        els.append(arrow_head(clamp(cx + 6.0, 56.0, 82.0), ly, -1.0, 0.0, 4.2, p2["base"], p2["stroke"]))
    return els


def render_28_m6a_epitranscriptome(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """m6A epitranscriptomic Writer (METTL3/14/WTAP), Reader (YTHDF/YTHDC), or Eraser (FTO/ALKBH5) complex."""
    els: List[str] = []
    role = cfg.get("role", "writer")
    a, b = idx % 5, (idx // 5) % 5
    yc = 79.0 + (b - 2) * 2.2

    # mRNA backbone with DRACH consensus nucleotide pips
    els.append(kit.path(rna_wave_path(18.0, yc, 110.0, yc, 3.0 + (a % 3) * 0.9, 2.2 + b * 0.35), fill="none", stroke=p["stroke"], sw=1.5))
    # Prominent m6A / m5C / ac4C / Psi modification flag (stem + polygon methyl tag)
    mx = 64.0 + (a - 2) * 4.0
    els.append(kit.line(mx, yc - 2.0, mx, yc - 14.0, stroke=p2["stroke"], sw=1.45))
    mpts = kit.regular_polygon_pts(mx, yc - 19.5, 5.8, 5 + (idx % 3), rot_deg=idx * 20.0)
    els.append(kit.polygon([cpt(x, y) for x, y in mpts], fill=p2["base"], stroke=p2["stroke"], sw=1.35))

    if role == "writer":
        # METTL3-METTL14 catalytic heterodimer + WTAP scaffold lobe depositing m6A
        els.append(kit.ellipse(mx - 12.0, 38.0 + (b % 3) * 1.8, 13.5 + a * 1.0, 10.5 + (b % 3) * 1.2, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(kit.ellipse(mx + 12.0, 38.0 + (b % 3) * 1.8, 13.5 + b * 1.0, 10.5 + (a % 3) * 1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
        els.append(kit.rect(mx - 22.0, 20.0, 44.0, 8.5, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(kit.line(mx, 50.0, mx, yc - 27.0, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(mx, yc - 26.5, 0.0, 1.0, 4.0, p2["base"], p2["stroke"]))
    elif role == "reader":
        # YTH aromatic-cage pocket cupping the m6A hexagon directly
        rw = 20.0 + a * 1.8
        els.append(kit.path(
            f"M {fmt(mx - rw)} 50 C {fmt(mx - rw - 2.0)} 21 {fmt(mx + rw + 2.0)} 21 {fmt(mx + rw)} 50 L {fmt(mx + 11.0)} 50 C {fmt(mx + 10.0)} 37 {fmt(mx - 10.0)} 37 {fmt(mx - 11.0)} 50 Z",
            fill=p3["tint"], stroke=p3["stroke"], sw=1.45,
        ))
        # Three conserved tryptophan aromatic cage pips inside pocket
        for wx, wy in ((mx - 8.5, 44.0), (mx, 38.5 - (b % 3) * 1.2), (mx + 8.5, 44.0)):
            els.append(kit.circle(wx, wy, 2.3, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
    else:  # eraser FTO / ALKBH5
        els.append(kit.ellipse(mx, 35.0 + (b % 3) * 2.0, 19.0 + a * 2.0, 12.0 + (b % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
        # Fe(II)/aKG catalytic center dot
        els.append(kit.circle(mx, 35.0 + (b % 3) * 2.0, 4.2, fill=p3["base"], stroke=p3["stroke"], sw=1.1))
        # Upward demethylation removal arrow
        els.append(kit.line(mx, yc - 26.5, mx, 50.0, stroke=p2["stroke"], sw=1.3, dash="3 2"))
        els.append(arrow_head(mx, 49.0, 0.0, -1.0, 4.0, p2["base"], p2["stroke"]))
    # Flanking unmodified nucleotide beads
    for ox in (-26.0, -14.0, 14.0, 26.0):
        els.append(kit.circle(clamp(mx + ox), yc, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9))
    return els


def render_29_rna_decay_surveillance(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """RNA exosome 9-subunit barrel, XRN1 5'->3' exonuclease, NMD UPF1 surveillance, or stress granule condensate."""
    els: List[str] = []
    mode = cfg.get("mode", "exosome")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "exosome":
        # Barrel-shaped RNA exosome core (hexameric PH ring + 3-subunit cap + DIS3 base) threading mRNA
        cx, cy = 64.0 + (a - 2) * 2.4, 61.0 + (b - 2) * 2.0
        # Threaded RNA strand entering top cap and emerging degraded below
        els.append(kit.path(rna_wave_path(cx, 18.0, cx, 102.0, 2.6 + (a % 3) * 0.7, 2.6 + b * 0.4), fill="none", stroke=p2["stroke"], sw=1.5))
        # Upper trimeric cap
        for ox in (-13.0, 0.0, 13.0):
            els.append(kit.ellipse(cx + ox, cy - 17.0, 7.0 + (b % 3) * 0.6, 5.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.3))
        # Central 6-subunit PH barrel (visible front 4 staves with varied height)
        stave_h = 21.0 + a * 2.0
        for k in range(4):
            bx = cx - 19.5 + k * 11.2
            els.append(kit.rect(bx, cy - 11.0, 9.6, stave_h, rx=3.4, fill=p["tint"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.35))
        # Basal DIS3 catalytic exonuclease lobe + released NMP beads
        els.append(kit.ellipse(cx, cy + stave_h - 3.0, 15.0 + b * 1.4, 7.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
        n_nmp = 3 + (a % 3)
        for k in range(n_nmp):
            els.append(kit.circle(cx - 12.0 + k * (24.0 / max(1, n_nmp - 1)), 106.0 - (k % 2) * 3.5, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    elif mode == "xrn1":
        # XRN1 / NMD Pac-Man exonuclease wedge chewing mRNA from 5' end
        cx, cy = 42.0 + a * 2.6, 64.0 + (b - 2) * 2.4
        jaw = 26.0 + b * 5.0
        rad = 19.0 + (a % 3) * 1.8
        pts = [cpt(cx, cy)]
        for k in range(19):
            ang = math.radians(jaw + (360.0 - 2.0 * jaw) * k / 18.0)
            pts.append(cpt(cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        els.append(kit.path(path_poly(pts, closed=True), fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
        els.append(kit.circle(cx - 5.0, cy - 8.5, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
        els.append(kit.path(rna_wave_path(cx + 6.0, cy, 108.0, cy, 3.2 + (a % 3) * 0.9, 2.0 + b * 0.45), fill="none", stroke=p["stroke"], sw=1.5))
        for kx in (cx + 12.0, cx + 30.0, cx + 48.0):
            els.append(kit.circle(clamp(kx, 30.0, 105.0), cy, 2.1, fill=p["base"], stroke=p["stroke"], sw=0.9))
        for k in range(3 + (b % 2)):
            els.append(kit.circle(19.0 + k * 5.0, clamp(cy - 25.0 + k * 4.5, 20.0, 80.0), 2.5, fill=p3["base"], stroke=p3["stroke"], sw=0.95))
        els.append(kit.line(cx + 8.0, clamp(cy + 21.0, 74.0, 105.0), clamp(cx + 34.0), clamp(cy + 21.0, 74.0, 105.0), stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(clamp(cx + 36.0), clamp(cy + 21.0, 74.0, 105.0), 1.0, 0.0, 3.8, p2["base"], p2["stroke"]))
    else:  # stress_granule / P-body LLPS condensate
        cx, cy = 64.0 + (a - 2) * 2.2, 64.0 + (b - 2) * 2.0
        r = 30.0 + a * 2.0
        els.append(kit.circle(cx, cy, r, fill=p3["tint"], stroke=p3["stroke"], sw=1.45))
        els.append(kit.circle(cx, cy, r - 6.0, fill=WHITE_LUMEN, stroke=p3["base"], sw=1.0, role="detail"))
        # Coiled stalled mRNPs & G3BP1/TIA1 RNA-binding protein nodes inside droplet
        n_rna = 2 + (b % 3)
        for k in range(n_rna):
            yy = cy - 12.0 + k * (24.0 / max(1, n_rna - 1))
            els.append(kit.path(rna_wave_path(cx - 20.0, yy, cx + 20.0, yy, 3.2, 1.8 + k * 0.4 + a * 0.15, phase=idx * 0.7), fill="none", stroke=p["stroke"], sw=1.35))
        n_nodes = 4 + (a % 3)
        for k in range(n_nodes):
            ang = 2.0 * math.pi * k / n_nodes + b * 0.4
            els.append(kit.circle(cx + 15.0 * math.cos(ang), cy + 15.0 * math.sin(ang), 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    return els


def render_30_nuclear_export_trafficking(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Nuclear pore complex (NPC) mRNA export or motor-driven zipcode mRNP microtubule trafficking."""
    els: List[str] = []
    mode = cfg.get("mode", "npc")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "npc":
        # Double nuclear envelope bilayer with central NPC scaffold channel
        pore_hw = 15.0 + a * 1.8
        ymem = 64.0 + (b - 2) * 2.4
        els.extend(kit.lipid_bilayer(18.0, 110.0, ymem, 5.4, p3, curve=(a - 2) * 2.2, gap_ranges=[(64.0 - pore_hw - 3.0, 64.0 + pore_hw + 3.0)], max_heads_per_leaflet=9))
        # NPC ring spokes flanking the pore channel
        for side in (-1.0, 1.0):
            sx = 64.0 + side * pore_hw
            els.append(kit.rect(sx - 4.0, ymem - 16.0, 8.0, 32.0, rx=3.2, fill=p["tint"], stroke=p["stroke"], sw=1.4))
            els.append(kit.circle(sx, ymem - 16.0, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0))
            els.append(kit.circle(sx, ymem + 16.0, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Exporting mRNP threading vertically through NPC with NXF1-NXT1 beads & DBP5 helicase at top
        els.append(kit.path(rna_wave_path(64.0, 108.0, 64.0, 22.0, 3.2 + (b % 3) * 0.9, 2.4 + a * 0.45, phase=idx * 0.7), fill="none", stroke=p2["stroke"], sw=1.5))
        els.append(arrow_head(64.0, 19.5, 0.0, -1.0, 4.2, p2["base"], p2["stroke"]))
        # Export factor / remodeler spheres along mRNP
        n_fac = 1 + (b % 3)
        for k in range(n_fac):
            fy = 34.0 + k * 24.0
            els.append(kit.circle(64.0 + (k % 2) * 6.0 - 3.0, fy, 4.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.2))
    else:  # zipcode microtubule trafficking
        # Polarized microtubule protofilament rail at bottom
        for row in (92.0, 98.0):
            els.append(kit.rect(18.0, row, 92.0, 5.2, rx=2.2, fill=p3["tint"] if row < 95 else p3["base"], stroke=p3["stroke"], sw=1.2))
        # Bipedal kinesin/dynein motor walking along rail
        mx = 54.0 + a * 4.5
        stride = 7.0 + b * 1.4
        els.append(kit.ellipse(mx - stride, 86.0, 5.0, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(kit.ellipse(mx + stride, 86.0, 5.0, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(kit.path(f"M {fmt(mx - stride + 1.5)} 83 L {fmt(mx)} 63 L {fmt(mx + stride - 1.5)} 83", fill="none", stroke=p["stroke"], sw=1.45))
        # Adaptor & mRNP granule with 3' UTR zipcode hairpin cargo
        els.append(kit.circle(mx, 53.0, 9.8 + (b % 3) * 1.4, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.extend(rna_hairpin(mx + 2.0, 43.0, -110.0 + a * 20.0, 13.0 + b * 1.6, 3.0, 4.2, 3, p2, fill_loop=p2["tint"], sw=1.3))
        dir_s = 1.0 if idx % 2 == 0 else -1.0
        ax0 = clamp(mx + dir_s * 14.0, 22.0, 104.0)
        ax1 = clamp(mx + dir_s * 30.0, 20.0, 108.0)
        els.append(kit.line(ax0, 74.0, ax1, 74.0, stroke=p["stroke"], sw=1.3))
        els.append(arrow_head(ax1, 74.0, dir_s, 0.0, 4.0, p["base"], p["stroke"]))
    return els


def render_31_toggle_switch(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Synthetic genetic toggle switch: bistable mutual repression (A -| B and B -| A) with inducer triggers."""
    els: List[str] = []
    mode = cfg.get("mode", "bistable")
    a, b = idx % 5, (idx // 5) % 5
    yc = 80.0 + (b - 2) * 2.2

    if mode == "plasmid":
        # Circular plasmid backbone with opposing promoters & cross-repression T-bars
        cx, cy, r = 64.0, 64.0, 29.0 + a * 1.8
        els.append(kit.circle(cx, cy, r, fill="none", stroke=p3["stroke"], sw=1.45))
        els.append(kit.circle(cx - r, cy, 8.8 + (b % 3) * 1.0, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(kit.circle(cx + r, cy, 8.8 + (a % 3) * 1.0, fill=p2["base"], stroke=p2["stroke"], sw=1.4))
        # Mutually repressing curved T-bars across center
        bend = 18.0 + b * 2.8
        els.append(kit.path(f"M {fmt(cx - r + 9.0)} {fmt(cy - 6.0)} Q {fmt(cx)} {fmt(cy - bend)} {fmt(cx + r - 11.0)} {fmt(cy - 6.0)}", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(tbar(cx + r - 11.0, cy - 6.0, 0.8, 0.4, 4.5, p["stroke"]))
        els.append(kit.path(f"M {fmt(cx + r - 9.0)} {fmt(cy + 6.0)} Q {fmt(cx)} {fmt(cy + bend)} {fmt(cx - r + 11.0)} {fmt(cy + 6.0)}", fill="none", stroke=p2["stroke"], sw=1.4))
        els.append(tbar(cx - r + 11.0, cy + 6.0, -0.8, -0.4, 4.5, p2["stroke"]))
        # Inducer polygons at top/bottom
        els.append(kit.polygon([cpt(x, y) for x, y in kit.regular_polygon_pts(cx, 22.0, 5.2, 4 + (a % 3))], fill=p3["base"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.polygon([cpt(x, y) for x, y in kit.regular_polygon_pts(cx, 106.0, 5.2, 4 + (b % 3))], fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
    else:
        # Classic Gardner-Collins horizontal DNA baseline with P1->RepA and P2->RepB
        els.append(kit.line(18.0, yc, 110.0, yc, stroke=p3["stroke"], sw=1.4))
        c1w = 19.0 + a * 1.4
        c2w = 19.0 + b * 1.4
        els.extend(sbol_promoter(22.0, yc, 11.0, 8.0, p["stroke"], p["base"]))
        els.append(sbol_cds(30.0, yc, c1w, 11.0, p["base"] if idx % 2 == 0 else p["tint"], p["stroke"]))
        els.extend(sbol_promoter(71.0, yc, 11.0, 8.0, p2["stroke"], p2["base"]))
        els.append(sbol_cds(79.0, yc, c2w, 11.0, p2["base"] if idx % 2 == 1 else p2["tint"], p2["stroke"]))
        els.append(sbol_terminator(56.0, yc, 11.0, 4.2, p3["stroke"]))
        els.append(sbol_terminator(106.0, yc, 11.0, 4.2, p3["stroke"]))
        # Mutual repression T-bar arcs above (A -| P2, B -| P1) with distinct heights
        h1 = 22.0 + a * 4.0
        h2 = h1 + 12.0 + (b % 3) * 3.5
        els.append(kit.path(f"M {fmt(30.0 + c1w * 0.5)} {fmt(yc - 7.0)} C {fmt(30.0 + c1w * 0.5)} {fmt(clamp(yc - h1 - 10.0, 22.0, 58.0))} 71 {fmt(clamp(yc - h1 - 10.0, 22.0, 58.0))} 71 {fmt(yc - 15.5)}", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(tbar(71.0, yc - 15.5, 0.0, 1.0, 4.8, p["stroke"]))
        els.append(kit.path(f"M {fmt(79.0 + c2w * 0.5)} {fmt(yc - 7.0)} C {fmt(79.0 + c2w * 0.5)} {fmt(clamp(yc - h2 - 12.0, 17.0, 48.0))} 22 {fmt(clamp(yc - h2 - 12.0, 17.0, 48.0))} 22 {fmt(yc - 15.5)}", fill="none", stroke=p2["stroke"], sw=1.4))
        els.append(tbar(22.0, yc - 15.5, 0.0, 1.0, 4.8, p2["stroke"]))
        # Small-molecule inducer trigger(s) below (left, right, or dual)
        ind_xs = [40.0] if a % 3 == 0 else ([88.0] if a % 3 == 1 else [40.0, 88.0])
        for ix in ind_xs:
            els.append(kit.polygon([cpt(ix, clamp(yc + 15.0, 88.0, 99.0)), cpt(ix + 5.0, clamp(yc + 20.0, 93.0, 104.0)), cpt(ix, clamp(yc + 25.0, 98.0, 109.0)), cpt(ix - 5.0, clamp(yc + 20.0, 93.0, 104.0))], fill=p3["base"], stroke=p3["stroke"], sw=1.15))
            els.append(kit.line(ix, clamp(yc + 14.5, 87.0, 98.0), ix, yc + 8.0, stroke=p3["stroke"], sw=1.15))
    return els


def render_32_repressilator_oscillator(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Repressilator 3-node (or 5-node) cyclic inhibition ring or dual-feedback oscillator + sine wave readout."""
    els: List[str] = []
    mode = cfg.get("mode", "repressilator")
    a, b = idx % 5, (idx // 5) % 5
    cx, cy = 64.0, 49.0 + (b - 2) * 1.2
    n_nodes = cfg.get("n_nodes", 3)

    if mode == "repressilator":
        rad = 19.0 + a * 1.2
        rot0 = -90.0 + idx * 14.0
        pals = (p, p2, p3, p, p2)
        coords = [(cx + rad * math.cos(math.radians(rot0 + 360.0 * k / n_nodes)), cy + rad * math.sin(math.radians(rot0 + 360.0 * k / n_nodes))) for k in range(n_nodes)]
        # Cyclic T-bar repression arcs
        for k in range(n_nodes):
            x0, y0 = coords[k]
            x1, y1 = coords[(k + 1) % n_nodes]
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            ux, uy = dx / L, dy / L
            sx, sy = x0 + ux * 8.6, y0 + uy * 8.6
            ex, ey = x1 - ux * 10.6, y1 - uy * 10.6
            mx, my = 0.5 * (sx + ex) + (ey - sy) * 0.22, 0.5 * (sy + ey) - (ex - sx) * 0.22
            els.append(kit.path(f"M {fmt(clamp(sx))} {fmt(clamp(sy))} Q {fmt(clamp(mx))} {fmt(clamp(my))} {fmt(clamp(ex))} {fmt(clamp(ey))}", fill="none", stroke=pals[k]["stroke"], sw=1.35))
            els.append(tbar(ex, ey, ex - mx, ey - my, 4.2, pals[k]["stroke"], sw=1.4))
        # Repressor gene/protein nodes
        for k, (nx, ny) in enumerate(coords):
            els.append(kit.circle(nx, ny, 7.6 if n_nodes == 3 else 6.0, fill=pals[k]["tint"], stroke=pals[k]["stroke"], sw=1.4))
            els.append(kit.circle(nx, ny, 2.8, fill=pals[k]["base"], stroke="none"))
    else:  # dual_feedback activator-repressor oscillator
        dx = 17.5 + a * 1.6
        els.append(kit.circle(64.0 - dx, cy, 10.2 + (b % 3) * 0.7, fill=p3["tint"], stroke=p3["stroke"], sw=1.45))
        els.append(kit.circle(64.0 + dx, cy, 10.2 + (a % 3) * 0.7, fill=p2["tint"], stroke=p2["stroke"], sw=1.45))
        # Self-activation loop on left (strictly inside [17, 111])
        lx = 64.0 - dx
        els.append(kit.path(f"M {fmt(lx - 7.0)} {fmt(cy - 9.0)} C {fmt(clamp(lx - 18.0, 17.0, 50.0))} {fmt(clamp(cy - 26.0, 17.0, 34.0))} {fmt(lx + 10.0)} {fmt(clamp(cy - 27.0, 17.0, 34.0))} {fmt(lx + 4.0)} {fmt(cy - 12.0)}", fill="none", stroke=p3["stroke"], sw=1.35))
        els.append(arrow_head(lx + 4.0, cy - 11.0, -0.2, 1.0, 3.8, p3["base"], p3["stroke"]))
        # Activation arrow A -> R (top) & Repression T-bar R -| A (bottom)
        els.append(kit.path(f"M {fmt(lx + 11.0)} {fmt(cy - 5.0)} Q 64 {fmt(cy - 16.0 - b * 1.4)} {fmt(64.0 + dx - 11.0)} {fmt(cy - 5.0)}", fill="none", stroke=p3["stroke"], sw=1.4))
        els.append(arrow_head(64.0 + dx - 10.5, cy - 4.5, 0.8, 0.6, 4.0, p3["base"], p3["stroke"]))
        els.append(kit.path(f"M {fmt(64.0 + dx - 11.0)} {fmt(cy + 5.0)} Q 64 {fmt(cy + 17.0 + b * 1.4)} {fmt(lx + 11.0)} {fmt(cy + 6.0)}", fill="none", stroke=p2["stroke"], sw=1.4))
        els.append(tbar(lx + 11.0, cy + 6.0, -0.8, -0.6, 4.5, p2["stroke"]))

    # Sustained/damped periodic oscillation waveform trace along bottom
    cycles = 2.0 + a * 0.55
    els.append(kit.line(20.0, 96.0, 108.0, 96.0, stroke=PALETTES["lab_graphite"]["base"], sw=0.95, dash="3 2"))
    els.append(kit.path(rna_wave_path(20.0, 96.0, 108.0, 96.0, 7.5 + (b % 3) * 1.4, cycles, phase=idx * 0.7), fill="none", stroke=p["stroke"], sw=1.45))
    els.append(kit.path(rna_wave_path(20.0, 96.0, 108.0, 96.0, 6.5 + (a % 3) * 1.2, cycles, phase=idx * 0.7 + 2.1), fill="none", stroke=p2["stroke"], sw=1.25, dash="3 2"))
    return els


def render_33_logic_and_or(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Synthetic transcriptional AND / OR biological logic gate with inducible promoter inputs & reporter output."""
    els: List[str] = []
    gate = cfg.get("gate", "AND")
    n_in = cfg.get("n_in", 2)
    a, b = idx % 5, (idx // 5) % 5
    cy = 56.0 + (b - 2) * 2.5
    gx = 62.0 + (a - 2) * 2.6
    gw, gh = 27.0 + a * 2.0, 26.0 + b * 1.8

    # Input inducible wires & ligand shapes on left
    in_ys = [cy - 9.5, cy + 9.5] if n_in == 2 else [cy - 11.5, cy, cy + 11.5]
    for k, iy in enumerate(in_ys):
        els.append(kit.line(26.0, iy, gx - gw * 0.45, iy, stroke=p["stroke"] if k % 2 == 0 else p3["stroke"], sw=1.4))
        if (idx + k) % 2 == 0:
            els.append(kit.circle(22.0, iy, 3.8, fill=p["base"] if k % 2 == 0 else p3["base"], stroke=p["stroke"] if k % 2 == 0 else p3["stroke"], sw=1.2))
        else:
            els.append(kit.polygon([cpt(22.0, iy - 4.0), cpt(26.0, iy), cpt(22.0, iy + 4.0), cpt(18.0, iy)], fill=p["base"] if k % 2 == 0 else p3["base"], stroke=p["stroke"] if k % 2 == 0 else p3["stroke"], sw=1.15))

    # Gate silhouette
    els.extend(logic_gate_outline(gate, gx, cy, gw, gh, p))

    # Output wire -> Reporter CDS arrow on right
    out_x = gx + gw * 0.5
    els.append(kit.line(out_x, cy, 94.0, cy, stroke=p2["stroke"], sw=1.45))
    els.append(arrow_head(95.5, cy, 1.0, 0.0, 4.0, p2["base"], p2["stroke"]))
    els.append(kit.circle(103.5, cy, 6.0 + (a % 3) * 0.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
    els.append(kit.circle(103.5, cy, 2.6, fill=p2["base"], stroke="none"))

    # Compact SBOL DNA operon schematic along bottom implementing the gate
    by = 97.0 + (a % 3) * 1.8
    els.append(kit.line(20.0, by, 108.0, by, stroke=p3["stroke"], sw=1.3))
    els.extend(sbol_promoter(24.0 + (b % 3) * 2.5, by, 9.0, 7.0, p["stroke"], p["base"]))
    if gate == "OR":
        els.extend(sbol_promoter(43.0 + a * 1.5, by, 9.0, 7.0, p3["stroke"], p3["base"]))
        els.append(sbol_cds(60.0 + a * 1.5, by, 28.0 + (b % 3) * 2.5, 9.5, p2["tint"], p2["stroke"]))
    else:  # AND split-TF / cooperative promoter
        els.append(sbol_cds(37.0, by, 17.0 + (a % 3) * 1.5, 9.0, p["tint"], p["stroke"]))
        els.append(sbol_cds(60.0, by, 17.0 + (b % 3) * 1.5, 9.0, p3["tint"], p3["stroke"]))
        els.append(sbol_cds(84.0, by, 18.0, 9.0, p2["base"], p2["stroke"]))
    return els


def render_34_logic_not_nor(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Synthetic transcriptional NOT / NOR / NAND / XOR inverter gate with repression T-bar circuit."""
    els: List[str] = []
    gate = cfg.get("gate", "NOR")
    a, b = idx % 5, (idx // 5) % 5
    cy = 56.0 + (b - 2) * 2.4
    gx = 60.0 + (a - 2) * 2.4
    gw, gh = 26.0 + a * 2.0, 24.0 + b * 2.0

    in_ys = [cy] if gate == "NOT" else [cy - 8.5, cy + 8.5]
    for k, iy in enumerate(in_ys):
        els.append(kit.line(26.0, iy, gx - gw * 0.45, iy, stroke=p2["stroke"] if k == 0 else p["stroke"], sw=1.4))
        els.append(kit.polygon([cpt(22.0, iy - 4.0), cpt(26.0, iy), cpt(22.0, iy + 4.0), cpt(18.0, iy)], fill=p2["base"] if k == 0 else p["base"], stroke=p2["stroke"] if k == 0 else p["stroke"], sw=1.15))

    els.extend(logic_gate_outline(gate, gx, cy, gw, gh, p2 if gate in ("NOT", "NOR") else p3))

    out_x = gx + gw * 0.5 + (6.6 if gate in ("NOT", "NOR", "NAND", "XNOR") else 0.0)
    els.append(kit.line(out_x, cy, 94.0, cy, stroke=p["stroke"], sw=1.45))
    els.append(tbar(95.0, cy, 1.0, 0.0, 5.2, p["stroke"], sw=1.5))
    els.append(kit.rect(99.0, cy - 6.0, 11.0, 12.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))

    # Bottom SBOL repressor implementation (e.g., Cello tandem NOR promoter + output CDS)
    by = 97.0 + (a % 3) * 1.8
    els.append(kit.line(20.0, by, 108.0, by, stroke=p3["stroke"], sw=1.3))
    els.extend(sbol_promoter(26.0 + b * 1.5, by, 9.5, 7.0, p2["stroke"], p2["base"]))
    if gate != "NOT":
        els.extend(sbol_promoter(43.0 + a * 1.5, by, 9.5, 7.0, p["stroke"], p["base"]))
    els.append(sbol_cds(59.0 + (a % 3) * 2.0, by, 30.0 + (b % 3) * 2.0, 9.5, p3["tint"], p3["stroke"]))
    els.append(sbol_terminator(98.0 + (a % 3) * 2.0, by, 10.0, 4.2, p3["stroke"]))
    return els


def render_35_feedforward_loops(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Feed-forward loops (C1-FFL / I1-FFL pulse generator) & Positive/Negative Autoregulation + kinetic response."""
    els: List[str] = []
    mode = cfg.get("mode", "i1_ffl")
    a, b = idx % 5, (idx // 5) % 5
    cx = 64.0

    if mode in ("c1_ffl", "i1_ffl", "c2_ffl"):
        # 3-node Alon FFL triangle: X (top), Y (mid-right), Z (bottom)
        x_pt = (cx - 14.0 + a * 2.8, 25.0 + (b % 3) * 2.0)
        y_pt = (cx + 18.0 + b * 2.4, 46.0 + a * 2.2)
        z_pt = (cx - 14.0 + a * 2.8, 69.0 - (b % 3) * 1.5)
        nr = 7.6 + (a % 3) * 0.7
        # X -> Y
        els.append(kit.line(x_pt[0] + 7.5, x_pt[1] + 5.0, y_pt[0] - 8.5, y_pt[1] - 5.5, stroke=p["stroke"], sw=1.4))
        els.append(arrow_head(y_pt[0] - 8.0, y_pt[1] - 5.2, 0.8, 0.55, 4.0, p["base"], p["stroke"]))
        # X -> Z (direct vertical arm)
        els.append(kit.line(x_pt[0], x_pt[1] + 9.0, z_pt[0], z_pt[1] - 10.0, stroke=p["stroke"], sw=1.4))
        if mode == "c2_ffl":
            els.append(tbar(z_pt[0], z_pt[1] - 10.0, 0.0, 1.0, 4.5, p["stroke"]))
        else:
            els.append(arrow_head(z_pt[0], z_pt[1] - 9.5, 0.0, 1.0, 4.0, p["base"], p["stroke"]))
        # Y -> Z or Y -| Z
        els.append(kit.line(y_pt[0] - 8.5, y_pt[1] + 5.5, z_pt[0] + 9.5, z_pt[1] - 5.0, stroke=p2["stroke"] if mode == "i1_ffl" else p3["stroke"], sw=1.4))
        if mode == "i1_ffl":
            els.append(tbar(z_pt[0] + 9.5, z_pt[1] - 5.0, -0.8, 0.55, 4.6, p2["stroke"]))
        else:
            els.append(arrow_head(z_pt[0] + 8.5, z_pt[1] - 4.5, -0.8, 0.55, 4.0, p3["base"], p3["stroke"]))
        # Nodes X, Y, Z
        els.append(kit.circle(x_pt[0], x_pt[1], nr, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(kit.circle(y_pt[0], y_pt[1], nr, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.append(kit.circle(z_pt[0], z_pt[1], nr, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
    else:  # nar / par autoregulation
        ncx = cx + (a - 2) * 3.0
        els.append(kit.circle(ncx, 48.0, 10.5 + b * 0.8, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(kit.circle(ncx, 48.0, 4.0, fill=p["base"], stroke="none"))
        arch_top = 18.0 + a * 1.5
        els.append(kit.path(f"M {fmt(ncx - 10.0)} 39 C {fmt(ncx - 26.0)} {fmt(arch_top)} {fmt(ncx + 26.0)} {fmt(arch_top)} {fmt(ncx + 10.0)} 39", fill="none", stroke=p2["stroke"] if mode == "nar" else p3["stroke"], sw=1.45))
        if mode == "nar":
            els.append(tbar(ncx + 10.0, 39.0, -0.5, 0.85, 5.2, p2["stroke"]))
        else:
            els.append(arrow_head(ncx + 9.5, 39.5, -0.5, 0.85, 4.4, p3["base"], p3["stroke"]))
        # Underlying SBOL autoregulated gene cassette track
        els.append(kit.line(24.0, 72.0, 104.0, 72.0, stroke=p3["stroke"], sw=1.3))
        els.extend(sbol_promoter(30.0 + a * 2.0, 72.0, 9.0, 7.0, p["stroke"], p["base"]))
        els.append(sbol_cds(48.0 + a * 1.5, 72.0, 26.0 + b * 2.0, 8.5, p["tint"], p["stroke"]))
        els.append(sbol_terminator(90.0 + (b % 3) * 2.0, 72.0, 9.0, 3.8, p3["stroke"]))

    # Miniature kinetic output curve box at bottom (pulse vs delayed step vs rapid rise)
    els.append(kit.path("M 26 84 L 26 108 L 102 108", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
    if mode == "i1_ffl":
        # Sharp pulse response curve with varied peak timing & height
        peak_x = 48.0 + a * 5.0
        peak_y = 84.0 + (b % 3) * 3.0
        els.append(kit.path(f"M 28 106 L 36 106 Q {fmt(peak_x - 6.0)} {fmt(peak_y)} {fmt(peak_x)} {fmt(peak_y)} Q {fmt(peak_x + 10.0)} 106 100 106", fill="none", stroke=p2["stroke"], sw=1.5))
    elif mode == "c1_ffl":
        # Sign-sensitive delayed step rise
        step_x = 50.0 + a * 5.5
        els.append(kit.path(f"M 28 106 L {fmt(step_x)} 106 Q {fmt(step_x + 6.0)} {fmt(86.0 + b * 1.5)} 100 {fmt(86.0 + b * 1.5)}", fill="none", stroke=p3["stroke"], sw=1.5))
    else:
        # Fast exponential rise (NAR) or sigmoidal switch (PAR)
        mid_x = 46.0 + a * 4.5
        els.append(kit.path(f"M 28 106 Q {fmt(36.0 + a * 2.5)} 86 100 86" if mode == "nar" else f"M 28 106 C {fmt(mid_x)} 106 {fmt(mid_x + 4.0)} 86 100 86", fill="none", stroke=p["stroke"], sw=1.5))
    return els


def render_36_optogenetic_lov2(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Optogenetic LOV2 / AsLOV2 / EL222 blue-light switch: FMN chromophore + J-alpha helix undocking."""
    els: List[str] = []
    state = cfg.get("state", "lit")
    a, b = idx % 5, (idx // 5) % 5
    cx = 54.0 + (a - 2) * 2.6
    cy = 68.0 + (b - 2) * 2.2

    # Blue-light (450 nm) photon bolts striking from upper-left
    if state != "dark":
        els.extend(photon_bolt(18.0 + a * 1.8, 19.0, cx - 12.0, cy - 16.0, p["stroke"], p["base"], zigs=3))
        els.extend(photon_bolt(34.0 + b * 1.8, 18.0, cx - 2.0, cy - 20.0, p["stroke"], p["base"], zigs=3))

    # LOV2 PAS core domain globe
    els.append(kit.ellipse(cx, cy, 20.0 + a * 1.8, 16.5 + (b % 3) * 1.4, fill=p3["tint"], stroke=p3["stroke"], sw=1.45))
    # Planar isoalloxazine FMN chromophore triple-ring inside LOV2 pocket
    for k in range(3):
        els.append(kit.rect(cx - 11.0 + k * 7.2, cy - 4.2, 7.6, 8.4, rx=1.4, fill=p2["base"] if k == 1 else p2["tint"], stroke=p2["stroke"], sw=1.1))

    if state == "dark":
        # Docked alpha-helical J-alpha cylinder hugged tightly along right side of LOV2
        jx = cx + 19.5 + a * 1.4
        els.append(kit.rect(jx, cy - 14.0, 8.5, 28.0 + (b % 3) * 2.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.35))
        # Helical turn bands across docked J-alpha cylinder
        els.append(kit.line(jx + 0.5, cy - 6.0, jx + 8.0, cy - 6.0, stroke=p["tint"], sw=1.1))
        els.append(kit.line(jx + 0.5, cy + 1.0, jx + 8.0, cy + 1.0, stroke=p["tint"], sw=1.1))
        els.append(kit.line(jx + 0.5, cy + 8.0, jx + 8.0, cy + 8.0, stroke=p["tint"], sw=1.1))
        # Caged effector peptide locked at bottom + dark-state indicator crescent
        els.append(kit.circle(jx + 4.2, clamp(cy + 19.0 + (b % 3) * 2.0, 74.0, 104.0), 4.5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
        els.append(kit.circle(26.0 + a * 2.0, 26.0 + b * 2.0, 5.8, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
    elif state == "el222":
        # Light-induced EL222 homodimer bound to DNA baseline below
        els.append(kit.ellipse(clamp(cx + 30.0, 74.0, 92.0), cy, 15.5 + b * 1.2, 13.5 + (a % 3) * 1.2, fill=p3["tint"], stroke=p3["stroke"], sw=1.4))
        els.append(kit.line(18.0, 100.0, 110.0, 100.0, stroke=p["stroke"], sw=1.5))
        els.append(kit.rect(cx - 8.0, 86.0, 12.0, 14.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(kit.rect(clamp(cx + 22.0, 68.0, 88.0), 86.0, 12.0, 14.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
    else:  # lit undocked J-alpha
        # Unfolded undocked J-alpha ribbon extending outward to expose active effector/NLS motif
        ey = clamp(cy - 18.0 + a * 6.0, 28.0, 86.0)
        els.append(kit.path(rna_wave_path(cx + 20.0, cy + 4.0, 101.0, ey, 3.8, 2.0 + b * 0.3), fill="none", stroke=p["stroke"], sw=1.5))
        els.append(kit.circle(103.0, ey, 5.8 + (b % 3) * 0.6, fill=p2["base"], stroke=p2["stroke"], sw=1.35))
        # Conformational swing arrow
        els.append(kit.path(f"M {fmt(cx + 24.0)} {fmt(cy + 16.0)} Q {fmt(cx + 38.0)} {fmt(cy + 14.0)} {fmt(cx + 38.0)} {fmt(cy - 2.0)}", fill="none", stroke=p2["stroke"], sw=1.2, dash="3 2"))
        els.append(arrow_head(cx + 38.0, cy - 3.0, 0.0, -1.0, 3.6, p2["base"], p2["stroke"]))
    return els


def render_37_optogenetic_cry2_cib1(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Optogenetic CRY2/CIB1 light-induced heterodimerizer (split-TF / membrane) or CRY2olig optoDroplet."""
    els: List[str] = []
    mode = cfg.get("mode", "split_tf")
    a, b = idx % 5, (idx // 5) % 5

    # Blue/red photon excitation bolts from top-left
    els.extend(photon_bolt(18.0 + a * 2.0, 18.0, 42.0 + b * 2.0, 34.0, p["stroke"], p["base"], zigs=3))

    if mode == "split_tf":
        # DNA promoter baseline at bottom with DBD-CIB1 docked & CRY2-AD recruited on light
        y_dna = 94.0 + (b % 3) * 2.5
        els.append(kit.line(18.0, y_dna, 110.0, y_dna, stroke=p3["stroke"], sw=1.5))
        els.extend(sbol_promoter(74.0 + (a % 3) * 2.0, y_dna, 12.0, 10.0, p3["stroke"], p3["base"]))
        els.append(sbol_cds(85.0, y_dna, 23.0, 10.0, p3["tint"], p3["stroke"]))
        # DBD-CIB1 anchor on DNA
        ax = 35.0 + a * 2.6
        els.append(kit.rect(ax, y_dna - 22.0, 14.0, 22.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(kit.ellipse(ax + 7.0, y_dna - 32.0, 12.0, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        # Light-activated CRY2-AD heterodimerizing onto CIB1
        cy2 = 42.0 + b * 3.0
        els.append(kit.ellipse(ax + 22.0, cy2, 13.0 + (a % 3) * 1.2, 9.5 + (b % 3) * 0.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.4))
        els.append(kit.circle(ax + 38.0, cy2, 6.8 + (a % 3) * 0.6, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        # Recruitment activation arc to promoter
        els.append(kit.path(f"M {fmt(ax + 40.0)} {fmt(cy2 + 8.0)} Q {fmt(ax + 46.0)} {fmt(y_dna - 28.0)} 78 {fmt(y_dna - 16.0)}", fill="none", stroke=p2["stroke"], sw=1.25, dash="3 2"))
        els.append(arrow_head(77.5, y_dna - 15.0, -0.3, 1.0, 3.8, p2["base"], p2["stroke"]))
    elif mode == "membrane":
        # Plasma membrane bilayer with CIBN-CAAX anchor recruiting cytosolic CRY2-effector
        ymem = 40.0 + (b % 3) * 3.0
        els.extend(kit.lipid_bilayer(18.0, 110.0, ymem, 5.0, p3, curve=-4.0 - a * 2.0, max_heads_per_leaflet=10))
        n_dock = 2 if a % 2 == 0 else 3
        kxs = [44.0 + b * 2.0, 82.0 - b * 2.0] if n_dock == 2 else [36.0, 64.0, 92.0]
        for kx in kxs:
            els.append(kit.rect(kx - 5.0, ymem + 6.0, 10.0, 10.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
            els.append(kit.ellipse(kx, ymem + 26.0 + a * 2.2, 9.8, 7.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
            els.append(kit.line(kx, 102.0, kx, ymem + 36.0 + a * 2.2, stroke=p2["stroke"], sw=1.25, dash="3 2"))
            els.append(arrow_head(kx, ymem + 35.0 + a * 2.2, 0.0, -1.0, 3.6, p2["base"], p2["stroke"]))
    else:  # cry2_cluster optoDroplet
        cx, cy = 66.0 + (a - 2) * 2.4, 68.0 + (b - 2) * 2.0
        r_d = 25.0 + a * 2.0
        els.append(kit.circle(cx, cy, r_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        n_sub = 4 + (idx % 5)
        for k in range(n_sub):
            ang = 2.0 * math.pi * k / n_sub + idx * 0.35
            sx, sy = cx + (r_d * 0.48) * math.cos(ang), cy + (r_d * 0.48) * math.sin(ang)
            els.append(kit.circle(sx, sy, 5.6 + (b % 3) * 0.5, fill=p2["base"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.15))
        els.append(kit.circle(cx, cy, 5.5, fill=p3["base"], stroke=p3["stroke"], sw=1.15))
    return els


def render_38_riboregulator_cascade(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Multi-stage RNA-only riboregulator cascade (STAR / taRNA / pT181 attenuator layered RNA circuit)."""
    els: List[str] = []
    stages = cfg.get("stages", 3 if idx % 3 != 0 else 2)
    a, b = idx % 5, (idx // 5) % 5
    y_rows = [30.0 + (b % 3) * 1.5, 65.0 + (a % 3) * 1.5, 100.0 - (b % 3) * 1.5] if stages == 3 else [40.0 + b * 1.8, 86.0 - (a % 3) * 2.0]
    repress_edge = (idx % 4 == 2)  # pT181 / antisense transcriptional attenuators use T-bar edges

    for s, yr in enumerate(y_rows):
        pal_s = (p, p2, p3)[s % 3]
        # DNA/RNA track for stage s
        els.append(kit.line(20.0, yr, 106.0, yr, stroke=pal_s["stroke"], sw=1.4))
        els.extend(sbol_promoter(22.0 + (s % 2) * 2.0, yr, 9.5, 7.5, pal_s["stroke"], pal_s["base"]))
        if s == 0:
            # Stage 1 produces small trans-acting riboregulator RNA (STAR / taRNA)
            end_x = 70.0 + a * 3.8
            els.append(kit.path(rna_wave_path(40.0, yr - 6.0, end_x, yr - 6.0, 3.0 + (b % 3) * 0.7, 1.8 + a * 0.35), fill="none", stroke=pal_s["stroke"], sw=1.45))
            els.append(kit.circle(40.0, yr - 6.0, 2.2, fill=pal_s["base"], stroke=pal_s["stroke"], sw=0.9))
        else:
            # Downstream stage has cis-regulatory hairpin opened/closed by upstream RNA
            hx = 42.0 + a * 3.2 + s * 4.5
            els.extend(rna_hairpin(hx, yr - 0.5, -90.0, 11.5 + (b % 4) * 1.6, 2.8, 3.8, 3, pal_s, fill_loop=pal_s["tint"], sw=1.25))
            els.append(sbol_cds(hx + 14.0, yr, clamp(104.0 - (hx + 14.0), 18.0, 30.0), 10.0, pal_s["tint"], pal_s["stroke"]))
        # Signal routing arrow / attenuator T-bar from stage s down to stage s+1 riboregulator hairpin
        if s + 1 < len(y_rows):
            ny = y_rows[s + 1]
            tx = 42.0 + a * 3.2 + (s + 1) * 4.5
            sx_e = 74.0 + b * 3.0
            els.append(kit.path(f"M {fmt(sx_e)} {fmt(yr + 2.0)} C {fmt(sx_e + 12.0)} {fmt(0.5 * (yr + ny))} {fmt(tx + 12.0)} {fmt(0.5 * (yr + ny))} {fmt(tx + 4.0)} {fmt(ny - 18.0)}", fill="none", stroke=pal_s["stroke"], sw=1.3, dash="3 2"))
            if repress_edge:
                els.append(tbar(tx + 4.0, ny - 18.0, -0.5, 0.85, 4.2, pal_s["stroke"]))
            else:
                els.append(arrow_head(tx + 3.5, ny - 17.5, -0.5, 0.85, 3.8, pal_s["base"], pal_s["stroke"]))
    return els


def render_39_cellfree_txtl_strip(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Cell-free TX-TL paper-based biosensor strip, freeze-dried reaction pads, or lateral-flow RNA diagnostic."""
    els: List[str] = []
    mode = cfg.get("mode", "paper_pads")
    n_pads = cfg.get("n_pads", 3 + (idx % 2))
    a, b = idx % 5, (idx // 5) % 5

    if mode == "paper_pads":
        # Porous paper biosensor strip with circular freeze-dried TX-TL reaction zones
        sy = 50.0 + (b - 2) * 2.5
        sh = 30.0 + (a % 3) * 2.5
        els.append(kit.rect(18.0, sy, 92.0, sh, rx=5.5, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45))
        # Circular paper pads (control + test zones showing distinct colorimetric activation bitmasks)
        step = 78.0 / n_pads
        for k in range(n_pads):
            px = 25.0 + (k + 0.5) * step
            active = ((idx + 1) >> k) & 1 == 1
            fcol = p2["base"] if active else p["tint"]
            scol = p2["stroke"] if active else p["stroke"]
            rad_p = (7.8 if n_pads <= 3 else 6.4) + (0.6 if active else 0.0)
            els.append(kit.circle(px, sy + sh * 0.5, rad_p, fill=fcol, stroke=scol, sw=1.35))
            els.append(kit.circle(px, sy + sh * 0.5, 2.8, fill=WHITE_LUMEN if active else p["base"], stroke="none"))
        # Rehydration sample droplet falling onto selected pad
        drop_k = a % n_pads
        dx = 25.0 + (drop_k + 0.5) * step
        els.append(kit.path(f"M {fmt(dx)} 20 Q {fmt(dx + 7.0)} 32 {fmt(dx)} 36 Q {fmt(dx - 7.0)} 32 {fmt(dx)} 20 Z", fill=p3["tint"], stroke=p3["stroke"], sw=1.35))
        # Mini toehold/TX-TL readout wave below strip
        els.append(kit.path(rna_wave_path(22.0, 99.0 + (a % 3) * 1.5, 106.0, 99.0 + (a % 3) * 1.5, 3.4 + (b % 3) * 0.8, 2.4 + a * 0.45, phase=idx * 0.5), fill="none", stroke=p2["stroke"], sw=1.35))
    else:  # lateral_flow / microfluidic TX-TL cassette
        # Cassette housing with sample well, conjugate pad, test line (T), and control line (C)
        cy_c = 40.0 + (b - 2) * 2.2
        els.append(kit.rect(18.0, cy_c, 92.0, 42.0, rx=7.0, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45))
        # Sample inlet well on left
        els.append(kit.circle(32.0 + (a % 3) * 1.5, cy_c + 21.0, 7.6 + (b % 2) * 0.8, fill=p3["tint"], stroke=p3["stroke"], sw=1.35))
        # Viewing window on right
        els.append(kit.rect(50.0, cy_c + 9.0, 50.0, 24.0, rx=3.5, fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
        # Test (T) & Control (C) colorimetric bands (negative control shows empty dashed T-zone outline)
        if idx != 16:  # all except negative-control-only have filled T band
            els.append(kit.rect(59.0 + a * 2.4, cy_c + 11.0, 5.2, 20.0, rx=1.4, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        else:
            els.append(kit.rect(61.0, cy_c + 11.0, 5.2, 20.0, rx=1.4, fill="none", stroke=PALETTES["lab_graphite"]["base"], sw=1.0))
        if idx % 3 == 0:
            els.append(kit.rect(72.0 + (b % 3) * 1.5, cy_c + 11.0, 4.6, 20.0, rx=1.4, fill=p3["base"], stroke=p3["stroke"], sw=1.05))
        els.append(kit.rect(86.0 + (b % 3) * 1.5, cy_c + 11.0, 5.2, 20.0, rx=1.4, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Droplet above sample well + capillary flow arrow
        wx = 32.0 + (a % 3) * 1.5
        els.append(kit.path(f"M {fmt(wx)} 17 Q {fmt(wx + 6.0)} 27 {fmt(wx)} 31 Q {fmt(wx - 6.0)} 27 {fmt(wx)} 17 Z", fill=p3["base"], stroke=p3["stroke"], sw=1.25))
        els.append(kit.line(40.0, 96.0, 86.0 + a * 2.0, 96.0, stroke=p["stroke"], sw=1.35))
        els.append(arrow_head(88.0 + a * 2.0, 96.0, 1.0, 0.0, 4.2, p["base"], p["stroke"]))
    return els


def render_40_sbol_operon_chassis(p: Dict[str, str], p2: Dict[str, str], p3: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """SBOL synthetic operon, Bxb1/PhiC31 recombinase inversion memory, or whole-cell biosensor chassis."""
    els: List[str] = []
    mode = cfg.get("mode", "operon")
    a, b = idx % 5, (idx // 5) % 5

    if mode == "recombinase":
        # DNA cassette flanked by opposing attB/attP recombinase triangle sites with inversion flip arc
        yc = 68.0 + (b - 2) * 2.4
        els.append(kit.line(18.0, yc, 110.0, yc, stroke=p3["stroke"], sw=1.45))
        # Left attB & right attP opposing arrowheads
        els.append(kit.polygon([cpt(22.0, yc - 7.5), cpt(33.0 + a * 1.0, yc), cpt(22.0, yc + 7.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.polygon([cpt(106.0, yc - 7.5), cpt(95.0 - a * 1.0, yc), cpt(106.0, yc + 7.5)], fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        # Invertible promoter + CDS inside recombinase sites
        els.extend(sbol_promoter(42.0 + a * 1.5, yc, 12.0 + (b % 3) * 1.5, 9.0, p["stroke"], p["base"], flip=(idx % 2 == 1)))
        els.append(sbol_cds(54.0, yc, 26.0 + b * 1.8, 11.5, p["tint"], p["stroke"], flip=(idx % 2 == 1)))
        # Circular 180-deg DNA inversion arrow above + integrase tetramer beads below
        arch_y = clamp(yc - 34.0 - a * 3.0, 18.0, 42.0)
        els.append(kit.path(f"M 34 {fmt(yc - 14.0)} Q 64 {fmt(arch_y)} 94 {fmt(yc - 14.0)}", fill="none", stroke=p2["stroke"], sw=1.35, dash="4 2"))
        els.append(arrow_head(95.0, yc - 13.0, 0.7, 0.7, 4.0, p2["base"], p2["stroke"]))
        els.append(arrow_head(33.0, yc - 13.0, -0.7, 0.7, 4.0, p2["base"], p2["stroke"]))
        els.append(kit.circle(54.0, clamp(yc + 20.0, 82.0, 102.0), 4.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
        els.append(kit.circle(74.0, clamp(yc + 20.0, 82.0, 102.0), 4.6, fill=p3["tint"], stroke=p3["stroke"], sw=1.15))
    elif mode == "chassis":
        # Rounded bacterial / synthetic minimal-cell chassis housing genetic biosensor circuit
        rx_c = 28.0 if idx % 3 != 2 else 18.0  # rod bacterium vs ovoid yeast/protocell
        els.append(kit.rect(20.0, 30.0 + (b % 3) * 2.0, 88.0, 66.0 - (b % 3) * 3.0, rx=rx_c, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(kit.rect(25.0, 35.0 + (b % 3) * 2.0, 78.0, 56.0 - (b % 3) * 3.0, rx=max(12.0, rx_c - 5.0), fill=WHITE_LUMEN, stroke=p["base"], sw=1.1))
        # Analyte diffusing in from left
        ay = 64.0 + (a - 2) * 3.5
        els.append(kit.circle(20.0, ay, 4.5, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
        els.append(kit.line(25.0, ay, 38.0, ay, stroke=p2["stroke"], sw=1.3))
        els.append(arrow_head(39.0, ay, 1.0, 0.0, 3.6, p2["base"], p2["stroke"]))
        # Internal plasmid biosensor ring + reporter glow on right
        els.append(kit.circle(54.0 + (a % 3) * 2.0, 64.0, 11.0 + a * 1.2, fill="none", stroke=p3["stroke"], sw=1.45))
        els.append(kit.circle(84.0, 64.0 + (b - 2) * 3.0, 7.8 + (b % 3) * 1.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
        els.append(kit.circle(84.0, 64.0 + (b - 2) * 3.0, 3.4, fill=p2["base"], stroke="none"))
    else:  # standard multi-cistronic SBOL operon with RiboJ insulator + transcribed mRNA & protein outputs (h >= 52px!)
        yc = 54.0 + (b - 2) * 2.2
        n_cds = 2 if idx % 2 == 0 else 3
        els.append(kit.line(18.0, yc, 110.0, yc, stroke=p3["stroke"], sw=1.45))
        els.extend(sbol_promoter(20.0, yc, 14.0 + (a % 3) * 1.8, 9.5, p["stroke"], p["base"]))
        # RiboJ self-cleaving ribozyme insulator mini-hairpin
        els.extend(rna_hairpin(33.5, yc - 0.5, -90.0, 10.5 + (a % 3) * 2.2, 2.2, 3.0, 2, p2, fill_loop=p2["tint"], sw=1.15))
        cw = (21.0 + (a % 3) * 1.2) if n_cds == 2 else (14.8 + (a % 2) * 1.0)
        for k in range(n_cds):
            cx_k = 44.0 + k * (cw + 8.0)
            els.append(sbol_rbs(cx_k - 3.0, yc, 3.2, p3["base"], p3["stroke"]))
            pal_k = (p, p2, p3)[k % 3]
            els.append(sbol_cds(cx_k, yc, cw, 11.5, pal_k["tint"] if k % 2 == 1 else pal_k["base"], pal_k["stroke"]))
        els.append(sbol_terminator(106.0, yc, 13.0, 4.5, p3["stroke"]))
        if idx % 3 == 1:
            # Double terminator
            els.append(sbol_terminator(100.0, yc, 11.0, 3.8, p3["stroke"]))
        # Polycistronic mRNA transcript & translated enzyme output beads below DNA operon
        ym = clamp(yc + 25.0, 74.0, 86.0)
        els.append(kit.path(rna_wave_path(34.0, ym, 98.0, ym, 2.6, 2.4 + a * 0.35), fill="none", stroke=p["stroke"], sw=1.35))
        for k in range(n_cds):
            ox = 44.0 + k * (cw + 8.0) + cw * 0.5
            pal_k = (p, p2, p3)[k % 3]
            els.append(kit.line(ox, yc + 7.0, ox, ym - 4.0, stroke=pal_k["stroke"], sw=1.0, dash="2.5 2"))
            els.append(kit.circle(ox, clamp(ym + 13.0, 88.0, 102.0), 5.0 + (k % 2) * 0.8, fill=pal_k["tint"], stroke=pal_k["stroke"], sw=1.25))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_linear_mrna": render_01_linear_mrna,
    "02_lnp_endosomal_escape": render_02_lnp_endosomal_escape,
    "03_circrna_ires": render_03_circrna_ires,
    "04_sarna_replicon": render_04_sarna_replicon,
    "05_capping_polyadenylation": render_05_capping_polyadenylation,
    "06_polyribosome": render_06_polyribosome,
    "07_sirna_duplex_dicer": render_07_sirna_duplex_dicer,
    "08_ago2_risc": render_08_ago2_risc,
    "09_aso_gapmer": render_09_aso_gapmer,
    "10_aso_exon_skipping": render_10_aso_exon_skipping,
    "11_galnac_asgpr": render_11_galnac_asgpr,
    "12_suppressor_trna": render_12_suppressor_trna,
    "13_adar_editing": render_13_adar_editing,
    "14_cas13_rna": render_14_cas13_rna,
    "15_rna_conjugates": render_15_rna_conjugates,
    "16_rna_aptamer_stemloop": render_16_rna_aptamer_stemloop,
    "17_g_quadruplex": render_17_g_quadruplex,
    "18_hammerhead_ribozyme": render_18_hammerhead_ribozyme,
    "19_hairpin_hdv_ribozyme": render_19_hairpin_hdv_ribozyme,
    "20_riboswitch_off": render_20_riboswitch_off,
    "21_riboswitch_on": render_21_riboswitch_on,
    "22_toehold_switch": render_22_toehold_switch,
    "23_pseudoknot_frameshift": render_23_pseudoknot_frameshift,
    "24_kissing_loops": render_24_kissing_loops,
    "25_rna_thermometer": render_25_rna_thermometer,
    "26_spliceosome_snrnp": render_26_spliceosome_snrnp,
    "27_intron_lariat": render_27_intron_lariat,
    "28_m6a_epitranscriptome": render_28_m6a_epitranscriptome,
    "29_rna_decay_surveillance": render_29_rna_decay_surveillance,
    "30_nuclear_export_trafficking": render_30_nuclear_export_trafficking,
    "31_toggle_switch": render_31_toggle_switch,
    "32_repressilator_oscillator": render_32_repressilator_oscillator,
    "33_logic_and_or": render_33_logic_and_or,
    "34_logic_not_nor": render_34_logic_not_nor,
    "35_feedforward_loops": render_35_feedforward_loops,
    "36_optogenetic_lov2": render_36_optogenetic_lov2,
    "37_optogenetic_cry2_cib1": render_37_optogenetic_cry2_cib1,
    "38_riboregulator_cascade": render_38_riboregulator_cascade,
    "39_cellfree_txtl_strip": render_39_cellfree_txtl_strip,
    "40_sbol_operon_chassis": render_40_sbol_operon_chassis,
}


# ---------------------------------------------------------------------------
# Curated 1,000-Icon Scientific Catalog (40 Archetypes x 25 Icons = 1,000)
# ---------------------------------------------------------------------------

def _mk_group(
    entries: Sequence[Tuple[str, str, Dict[str, Any]]],
    base_tags: Sequence[str],
    category: str,
    collection: str,
    ontology: Sequence[str],
    renderer: str,
    palette_offset: int,
) -> List[Dict[str, Any]]:
    assert len(entries) == 25, f"{renderer}: expected 25 entries, got {len(entries)}"
    out: List[Dict[str, Any]] = []
    for i, (slug, title, cfg) in enumerate(entries):
        pal = PALETTE_CYCLE[(palette_offset + i) % len(PALETTE_CYCLE)]
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "category": category,
            "collection": collection,
            "palette": pal,
            "tags": list(dict.fromkeys([*base_tags, *cfg.get("extra_tags", ())])),
            "ontology": list(ontology),
            "renderer": renderer,
            "idx": i,
            "cfg": cfg,
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 01. Linear Modified mRNA Architecture (25 icons)
    items.extend(_mk_group([
        ("mrna_linear_n1mpsi_cap1", "Linear N1-Methylpseudouridine Cap-1 mRNA", {"cap_sides": 6, "utr5_h": 14.0, "utr3_h": 13.0, "n_cds": 3, "n_polya": 5, "mod_pips": 4}),
        ("mrna_linear_cap0_unmod", "Linear Unmodified Cap-0 Canonical mRNA", {"cap_sides": 5, "utr5_h": 16.0, "utr3_h": 15.0, "n_cds": 4, "n_polya": 6, "mod_pips": 3}),
        ("mrna_linear_cap2_2ome", "Linear Cap-2 2'-O-Methylated Therapeutic mRNA", {"cap_sides": 6, "utr5_h": 18.0, "utr3_h": 14.0, "n_cds": 5, "n_polya": 7, "mod_pips": 5}),
        ("mrna_linear_arca_capped", "Anti-Reverse Cap Analog (ARCA) Synthetic mRNA", {"cap_sides": 5, "utr5_h": 20.0, "utr3_h": 16.0, "n_cds": 3, "n_polya": 8, "mod_pips": 6}),
        ("mrna_linear_trinuc_cap", "Co-Transcriptional Trinucleotide Cap-1 mRNA", {"cap_sides": 6, "utr5_h": 15.0, "utr3_h": 18.0, "n_cds": 4, "n_polya": 5, "mod_pips": 7}),
        ("mrna_linear_5mc_modified", "5-Methylcytidine Modified Immunosilent mRNA", {"cap_sides": 6, "utr5_h": 17.0, "utr3_h": 13.5, "n_cds": 5, "n_polya": 6, "mod_pips": 5}),
        ("mrna_linear_pseudouridine", "Pseudouridine-Substituted Antigen mRNA", {"cap_sides": 5, "utr5_h": 19.0, "utr3_h": 17.0, "n_cds": 3, "n_polya": 7, "mod_pips": 4}),
        ("mrna_linear_5mo_uridine", "5-Methoxyuridine Stabilized mRNA Construct", {"cap_sides": 6, "utr5_h": 13.5, "utr3_h": 19.0, "n_cds": 4, "n_polya": 8, "mod_pips": 6}),
        ("mrna_linear_alpha_globin_utr", "Alpha-Globin 3' UTR Stabilized mRNA", {"cap_sides": 6, "utr5_h": 14.5, "utr3_h": 21.0, "n_cds": 5, "n_polya": 5, "mod_pips": 5}),
        ("mrna_linear_beta_globin_utr", "Beta-Globin 5'/3' UTR Chimeric mRNA", {"cap_sides": 5, "utr5_h": 21.0, "utr3_h": 14.5, "n_cds": 3, "n_polya": 6, "mod_pips": 7}),
        ("mrna_linear_kozak_optimized", "Consensus Kozak Initiation-Optimized mRNA", {"cap_sides": 6, "utr5_h": 16.5, "utr3_h": 15.5, "n_cds": 4, "n_polya": 7, "mod_pips": 4}),
        ("mrna_linear_codon_optimized", "GC-Enriched Codon-Optimized Therapeutic mRNA", {"cap_sides": 6, "utr5_h": 18.5, "utr3_h": 16.5, "n_cds": 5, "n_polya": 8, "mod_pips": 6}),
        ("mrna_linear_segmented_polya", "Segmented Poly-A30-Linker-A70 Tail mRNA", {"cap_sides": 5, "utr5_h": 15.5, "utr3_h": 17.5, "n_cds": 3, "n_polya": 9, "mod_pips": 5}),
        ("mrna_linear_pabp_protected", "PABP-Bound Stabilized Poly-A Tail mRNA", {"cap_sides": 6, "utr5_h": 17.5, "utr3_h": 13.0, "n_cds": 4, "n_polya": 6, "pabp": True, "mod_pips": 4}),
        ("mrna_linear_histone_stemloop", "Histone 3' Stem-Loop Non-Polyadenylated mRNA", {"cap_sides": 6, "utr5_h": 14.0, "utr3_h": 22.0, "n_cds": 5, "n_polya": 4, "mod_pips": 6}),
        ("mrna_linear_mir122_detarget", "miR-122 Hepatocyte-Detargeted 3' UTR mRNA", {"cap_sides": 5, "utr5_h": 19.5, "utr3_h": 18.5, "n_cds": 3, "n_polya": 7, "pabp": True, "mod_pips": 5}),
        ("mrna_linear_signal_peptide", "Secretory Signal-Peptide Encoded mRNA", {"cap_sides": 6, "utr5_h": 13.0, "utr3_h": 16.0, "n_cds": 4, "n_polya": 8, "mod_pips": 7}),
        ("mrna_linear_bispecific_cds", "Bispecific Tandem-ORF 2A-Linked mRNA", {"cap_sides": 6, "utr5_h": 16.0, "utr3_h": 19.5, "n_cds": 5, "n_polya": 5, "pabp": True, "mod_pips": 4}),
        ("mrna_linear_cytokine_payload", "Intratumoral Cytokine-Encoding Therapeutic mRNA", {"cap_sides": 5, "utr5_h": 18.0, "utr3_h": 14.0, "n_cds": 3, "n_polya": 6, "mod_pips": 6}),
        ("mrna_linear_neoantigen_poly", "Multi-Epitope Personalized Neoantigen mRNA", {"cap_sides": 6, "utr5_h": 20.5, "utr3_h": 15.0, "n_cds": 5, "n_polya": 7, "mod_pips": 5}),
        ("mrna_linear_cas9_editor", "Transient Cas9 Nuclease-Encoding mRNA", {"cap_sides": 6, "utr5_h": 15.0, "utr3_h": 20.5, "n_cds": 4, "n_polya": 8, "pabp": True, "mod_pips": 4}),
        ("mrna_linear_base_editor_cds", "Adenine Base-Editor Encoding Modified mRNA", {"cap_sides": 5, "utr5_h": 17.0, "utr3_h": 17.0, "n_cds": 5, "n_polya": 5, "mod_pips": 7}),
        ("mrna_linear_protein_replace", "Hepatic Enzyme-Replacement Therapeutic mRNA", {"cap_sides": 6, "utr5_h": 19.0, "utr3_h": 13.5, "n_cds": 3, "n_polya": 9, "mod_pips": 6}),
        ("mrna_linear_branched_tail", "Branched Multi-Tail Exonuclease-Resistant mRNA", {"cap_sides": 6, "utr5_h": 14.2, "utr3_h": 18.2, "n_cds": 4, "n_polya": 9, "pabp": True, "mod_pips": 5}),
        ("mrna_linear_ivt_t7_product", "In Vitro Transcribed T7 Purified mRNA", {"cap_sides": 5, "utr5_h": 16.2, "utr3_h": 16.2, "n_cds": 4, "n_polya": 6, "mod_pips": 4}),
    ], ["mRNA", "5' cap", "UTR", "poly-A tail", "nucleoside modification"], "dna-rna-crispr", "Therapeutic mRNA & Replicons", ["SO:0000234", "GO:0006412"], "01_linear_mrna", 0))

    # 02. LNP RNA Encapsulation & Endosomal Escape (25 icons)
    items.extend(_mk_group([
        ("lnp_ionizable_mrna_core", "Ionizable Lipid Nanoparticle mRNA Cargo", {"mode": "intact"}),
        ("lnp_peg_stealth_shell", "PEGylated Stealth Lipid Nanoparticle Carrier", {"mode": "intact"}),
        ("lnp_sirna_electron_dense", "siRNA-Loaded Dense-Core Lipid Nanoparticle", {"mode": "intact"}),
        ("lnp_sort_liver_tropic", "Hepatic SORT-Lipid Selective Nanoparticle", {"mode": "intact"}),
        ("lnp_sort_lung_cationic", "Pulmonary Cationic SORT Lipid Nanoparticle", {"mode": "intact"}),
        ("lnp_sort_spleen_anionic", "Splenic Anionic SORT Lipid Nanoparticle", {"mode": "intact"}),
        ("lnp_biodegradable_ester", "Biodegradable Ester-Linker Ionizable LNP", {"mode": "intact"}),
        ("lnp_cholesterol_helper", "Cholesterol-DSPC Helper-Lipid LNP Shell", {"mode": "intact"}),
        ("lnp_targeted_fab_surface", "Antibody-Targeted Extrahepatic mRNA LNP", {"mode": "intact"}),
        ("lnp_crispr_coencap", "Cas9 mRNA and sgRNA Co-Encapsulated LNP", {"mode": "intact"}),
        ("lnp_circrna_nanocarrier", "Circular RNA Encapsulated Lipid Nanoparticle", {"mode": "intact"}),
        ("lnp_sarna_high_payload", "Large-Payload saRNA Replicon Lipid Nanoparticle", {"mode": "intact"}),
        ("lnp_lyophilized_stable", "Lyophilized Thermostable mRNA Nanoparticle", {"mode": "intact"}),
        ("lnp_endosomal_protonation", "Acidic Endosome Ionizable-Lipid Protonation", {"mode": "escape"}),
        ("lnp_inverted_hexagonal", "Inverted Hexagonal HII-Phase Membrane Fusion", {"mode": "escape"}),
        ("lnp_endosomal_pore_escape", "Endosomal Membrane Pore mRNA Cytosolic Escape", {"mode": "escape"}),
        ("lnp_early_endosome_release", "Early-Endosome Acid-Triggered RNA Release", {"mode": "escape"}),
        ("lnp_apoe_ldlr_uptake", "ApoE-Mediated Endocytic LNP RNA Unpacking", {"mode": "escape"}),
        ("lnp_fusogenic_do_pe_rupture", "DOPE Fusogenic Bilayer Disruption Escape", {"mode": "escape"}),
        ("lnp_endolysosomal_evasion", "Endolysosomal Degradation-Evasion RNA Release", {"mode": "escape"}),
        ("lnp_proton_sponge_burst", "Buffering Amine Endosomal Osmotic Escape", {"mode": "escape"}),
        ("lnp_cytosolic_cargo_unpack", "Cytosolic Ribosome-Accessible mRNA Unpacking", {"mode": "escape"}),
        ("lnp_pulmonary_nebulized", "Nebulized Airway-Epithelial mRNA LNP Delivery", {"mode": "intact"}),
        ("lnp_tcell_cd5_targeted", "CD5-Targeted In Vivo CAR-T mRNA LNP", {"mode": "intact"}),
        ("lnp_bone_marrow_hsc", "Hematopoietic Stem-Cell Tropism mRNA LNP", {"mode": "escape"}),
    ], ["LNP", "lipid nanoparticle", "endosomal escape", "mRNA delivery", "ionizable lipid"], "receptors-membranes", "Therapeutic mRNA & Replicons", ["CHEBI:18059", "GO:0006897"], "02_lnp_endosomal_escape", 1))

    # 03. Circular RNA (circRNA) with IRES & Back-Splice Junction (25 icons)
    items.extend(_mk_group([
        ("circrna_cvb3_ires", "CVB3-IRES Cap-Independent Circular RNA", {"n_ires": 3, "bsj_deg": 180.0}),
        ("circrna_emcv_ires", "EMCV-IRES Translation-Competent circRNA", {"n_ires": 4, "bsj_deg": 195.0}),
        ("circrna_pie_anabaena", "Anabaena PIE Self-Spliced Circular RNA", {"n_ires": 2, "bsj_deg": 210.0}),
        ("circrna_t4_td_pie", "T4 td-Intron Permuted Circular RNA Construct", {"n_ires": 3, "bsj_deg": 165.0}),
        ("circrna_clean_pie_scarless", "Scarless Trans-Ribozyme Circularized RNA", {"n_ires": 2, "bsj_deg": 225.0}),
        ("circrna_t4_ligase_splint", "Splint-Ligated T4 RNA Ligase Circular RNA", {"n_ires": 4, "bsj_deg": 150.0}),
        ("circrna_m6a_driven_transl", "m6A-Initiated Cap-Independent Circular RNA", {"n_ires": 2, "bsj_deg": 240.0}),
        ("circrna_rolling_circle_orf", "Infinite Rolling-Circle Translation circRNA", {"n_ires": 3, "bsj_deg": 175.0}),
        ("circrna_antigen_vaccine", "Prolonged-Expression Vaccine Antigen circRNA", {"n_ires": 4, "bsj_deg": 200.0}),
        ("circrna_car_t_engineering", "In Vivo CAR-Encoding Circular RNA", {"n_ires": 3, "bsj_deg": 220.0}),
        ("circrna_mirna_sponge_cdr1", "Multi-Site miRNA-Sponge Decoy Circular RNA", {"n_ires": 2, "bsj_deg": 185.0, "sponge": True}),
        ("circrna_oncogenic_sponge", "Antisense Onco-miRNA Sequestering circRNA", {"n_ires": 3, "bsj_deg": 170.0, "sponge": True}),
        ("circrna_rbp_decoy_scaffold", "RNA-Binding Protein Decoy Scaffold circRNA", {"n_ires": 2, "bsj_deg": 205.0, "sponge": True}),
        ("circrna_alu_backsplicing", "Alu Inverted-Repeat Back-Spliced circRNA", {"n_ires": 3, "bsj_deg": 230.0}),
        ("circrna_exon_intron_elci", "Exon-Intron Retained Nuclear EIciRNA", {"n_ires": 4, "bsj_deg": 160.0}),
        ("circrna_polya_spacer_ires", "Poly-AC Spacer Enhanced IRES Circular RNA", {"n_ires": 3, "bsj_deg": 190.0}),
        ("circrna_eif4g2_recruiting", "eIF4G2-Recruiting Aptamer Circular RNA", {"n_ires": 2, "bsj_deg": 215.0}),
        ("circrna_hrv_b3_ires", "HRV-B3 High-Potency IRES Circular RNA", {"n_ires": 4, "bsj_deg": 180.0}),
        ("circrna_exonuclease_evade", "RNase-R Exonuclease-Resistant Circular RNA", {"n_ires": 3, "bsj_deg": 155.0}),
        ("circrna_cytokine_tumor", "Local Immunotherapy Cytokine Circular RNA", {"n_ires": 2, "bsj_deg": 198.0}),
        ("circrna_antisense_sponge", "Multivalent Regulatory RNA-Sponge circRNA", {"n_ires": 3, "bsj_deg": 212.0, "sponge": True}),
        ("circrna_pkr_evading_clean", "Low-dsRNA PKR-Evading Purified circRNA", {"n_ires": 2, "bsj_deg": 172.0}),
        ("circrna_dual_orf_bicistron", "Bicistronic Dual-IRES Circular RNA Vector", {"n_ires": 4, "bsj_deg": 228.0}),
        ("circrna_adar_recruiting", "Circular ADAR-Recruiting Editing Guide RNA", {"n_ires": 2, "bsj_deg": 162.0, "sponge": True}),
        ("circrna_synthetic_ribosome", "Synthetic Aptamer-Driven Translation circRNA", {"n_ires": 3, "bsj_deg": 236.0}),
    ], ["circRNA", "circular RNA", "IRES", "back-splice junction", "cap-independent"], "dna-rna-crispr", "Therapeutic mRNA & Replicons", ["SO:0002291", "GO:0006412"], "03_circrna_ires", 2))

    # 04. Self-Amplifying RNA (saRNA) Replicon with nsP1-4 (25 icons)
    items.extend(_mk_group([
        ("sarna_veev_replicon_nsp", "VEEV Alphavirus nsP1-4 Self-Amplifying RNA", {"split_ta": False}),
        ("sarna_sfv_replicon_core", "Semliki Forest Virus saRNA Replicon", {"split_ta": False}),
        ("sarna_sindbis_replicon", "Sindbis-Derived Self-Amplifying RNA Vector", {"split_ta": False}),
        ("sarna_subgenomic_26s_goi", "26S Subgenomic Promoter Amplified GOI saRNA", {"split_ta": False}),
        ("sarna_nsp1_cap_methyl", "nsP1 Capping-Domain Alphavirus saRNA", {"split_ta": False}),
        ("sarna_nsp2_helicase_prot", "nsP2 Helicase-Protease Self-Cleaving saRNA", {"split_ta": False}),
        ("sarna_nsp3_macro_hyper", "nsP3 Macrodomain Host-Interacting saRNA", {"split_ta": False}),
        ("sarna_nsp4_rdrp_polymer", "nsP4 RNA-Dependent RNA Polymerase saRNA", {"split_ta": False}),
        ("sarna_neg_strand_dsrna", "Negative-Strand dsRNA Replication Intermediate", {"split_ta": False}),
        ("sarna_5prime_cse_stem", "5' Conserved Sequence Element Replicon RNA", {"split_ta": False}),
        ("sarna_3prime_cse_polya", "3' Conserved Sequence Element Poly-A saRNA", {"split_ta": False}),
        ("sarna_5mc_modified", "5-Methylcytidine Modified Innate-Evading saRNA", {"split_ta": False}),
        ("sarna_e3_innate_evasion", "E3-Coexpressed Interferon-Evading saRNA", {"split_ta": False}),
        ("sarna_bicistronic_antigen", "Bicistronic Dual-Antigen Replicon saRNA", {"split_ta": False}),
        ("sarna_low_dose_vaccine", "Ultra-Low-Dose Amplifying Vaccine saRNA", {"split_ta": False}),
        ("sarna_oncolytic_cytokine", "Intratumoral Cytokine-Amplifying saRNA", {"split_ta": False}),
        ("sarna_attenuated_nsp2", "Non-Cytopathic Attenuated nsP2-Mutant saRNA", {"split_ta": False}),
        ("tarna_split_trans_replicon", "Trans-Amplifying RNA (taRNA) Bipartite System", {"split_ta": True}),
        ("tarna_helper_nsp14_mrna", "Non-Replicating nsP1-4 Helper Trans-Replicon", {"split_ta": True}),
        ("tarna_short_trans_goi", "Short Trans-Amplified Antigen RNA Template", {"split_ta": True}),
        ("tarna_multivalent_pool", "Multivalent Split Trans-Amplifying RNA Pool", {"split_ta": True}),
        ("tarna_biosafe_split_rdrp", "Recombination-Safe Split-RdRp taRNA Vector", {"split_ta": True}),
        ("tarna_trans_subgenomic", "Trans-Activated Subgenomic Promoter taRNA", {"split_ta": True}),
        ("sarna_temperature_control", "Temperature-Sensitive Conditional saRNA Replicon", {"split_ta": False}),
        ("sarna_small_mol_degron", "Small-Molecule Degron-Gated Regulatable saRNA", {"split_ta": True}),
    ], ["saRNA", "self-amplifying RNA", "replicon", "nsP1-4", "taRNA", "RdRp"], "dna-rna-crispr", "Therapeutic mRNA & Replicons", ["SO:0000234", "GO:0039694"], "04_sarna_replicon", 3))

    # 05. mRNA Capping, Decapping & Poly-A Tail Dynamics (25 icons)
    items.extend(_mk_group([
        ("mrna_gtase_5prime_capping", "mRNA Guanylyltransferase 5'-5' Triphosphate Cap", {"mode": "capping"}),
        ("mrna_rnmt_n7_methylation", "RNMT Guanine-N7 Methyltransferase Capping", {"mode": "capping"}),
        ("mrna_cmtr1_cap1_2ome", "CMTR1 Ribose 2'-O-Methyltransferase Cap-1", {"mode": "capping"}),
        ("mrna_cmtr2_cap2_methyl", "CMTR2 Second-Nucleotide Cap-2 Methylation", {"mode": "capping"}),
        ("mrna_vaccinia_capping_enz", "Enzymatic Post-IVT Vaccinia Capping Complex", {"mode": "capping"}),
        ("mrna_nad_noncanonical_cap", "Non-Canonical NAD+ 5' Metabolite RNA Cap", {"mode": "capping"}),
        ("mrna_tgs1_tmg_hypercap", "TGS1 Trimethylguanosine snRNA Hypercapping", {"mode": "capping"}),
        ("mrna_dcp1_dcp2_decapping", "DCP1-DCP2 mRNA 5' Cap Hydrolysis Complex", {"mode": "decapping"}),
        ("mrna_nudt16_decapping", "NUDT16 Nudix Hydrolase RNA Decapping", {"mode": "decapping"}),
        ("mrna_dxo_cap_quality_ctrl", "DXO Unmethylated-Cap Quality-Control Decay", {"mode": "decapping"}),
        ("mrna_lsm1_7_pat1_decap", "LSm1-7-Pat1 Activated mRNA Decapping", {"mode": "decapping"}),
        ("mrna_edc4_decapping_hub", "EDC4 Scaffolded P-Body Decapping Complex", {"mode": "decapping"}),
        ("mrna_dcp2_cap_release", "m7GDP Cap Cleavage Exposing 5'-Monophosphate", {"mode": "decapping"}),
        ("mrna_ccr4_not_deadenylase", "CCR4-NOT Complex 3' Poly-A Deadenylation", {"mode": "deadenylation"}),
        ("mrna_pan2_pan3_trimming", "PAN2-PAN3 Initial Poly-A Tail Trimming", {"mode": "deadenylation"}),
        ("mrna_parn_polya_nuclease", "PARN Poly-A Specific Ribonuclease Digestion", {"mode": "deadenylation"}),
        ("mrna_tent4_mixed_tailing", "TENT4A/B Guanylated Mixed Poly-A Tailing", {"mode": "deadenylation"}),
        ("mrna_pap_polyadenylation", "Canonical Poly-A Polymerase 3' Tail Extension", {"mode": "deadenylation"}),
        ("mrna_cpsf_cleavage_polya", "CPSF-CstF Pre-mRNA Cleavage & Polyadenylation", {"mode": "deadenylation"}),
        ("mrna_tut4_7_uridylation", "TUT4/TUT7 Terminal 3' Oligouridylation Mark", {"mode": "deadenylation"}),
        ("mrna_gld2_cytoplasmic_pa", "Cytoplasmic GLD2 Poly-A Tail Re-Extension", {"mode": "deadenylation"}),
        ("mrna_pabpc1_tail_shield", "PABPC1 Poly-A Binding Exonuclease Shielding", {"mode": "deadenylation"}),
        ("mrna_cap_snatching_endonu", "Viral Endonuclease Cap-Snatching Cleavage", {"mode": "decapping"}),
        ("mrna_sam_methyl_transfer", "SAM-Dependent 5' Cap Methylation Transfer", {"mode": "capping"}),
        ("mrna_capping_polii_ctd", "RNA Pol II CTD-Coupled Co-Transcriptional Cap", {"mode": "capping"}),
    ], ["mRNA capping", "decapping", "deadenylation", "poly-A polymerase", "CCR4-NOT"], "proteins-molecules", "Therapeutic mRNA & Replicons", ["GO:0006370", "GO:0000288"], "05_capping_polyadenylation", 4))

    # 06. Polyribosome (Polysome) Translation Chains (25 icons)
    items.extend(_mk_group([
        ("polysome_linear_3ribo", "Linear Tri-Ribosome Active Translation Chain", {"mode": "linear", "n_ribo": 3}),
        ("polysome_linear_4ribo", "High-Density Quad-Ribosome Polysome Chain", {"mode": "linear", "n_ribo": 4}),
        ("polysome_elongating_chain", "Progressive Nascent Polypeptide Elongation", {"mode": "linear", "n_ribo": 4}),
        ("polysome_heavy_translation", "Heavy-Polysome High-Efficiency mRNA Profile", {"mode": "linear", "n_ribo": 4}),
        ("polysome_monosome_init", "80S Monosome Translation Initiation Assembly", {"mode": "linear", "n_ribo": 3}),
        ("polysome_codon_optim_flow", "Optimal-Codon Rapid Ribosome Transit Chain", {"mode": "linear", "n_ribo": 4}),
        ("polysome_signal_srp_pause", "SRP-Paused Co-Translational ER Polysome", {"mode": "linear", "n_ribo": 3}),
        ("polysome_chaperone_folding", "Co-Translational Nascent Domain Folding Chain", {"mode": "linear", "n_ribo": 4}),
        ("polysome_uorf_reinitiation", "Upstream uORF Ribosome Re-Initiation Track", {"mode": "linear", "n_ribo": 3}),
        ("polysome_closed_loop_eif4g", "Closed-Loop eIF4E-eIF4G-PABP Circular Polysome", {"mode": "closed_loop", "n_ribo": 3}),
        ("polysome_closed_loop_4ribo", "High-Recycle Closed-Loop 4-Ribosome Polysome", {"mode": "closed_loop", "n_ribo": 4}),
        ("polysome_circrna_rolling", "Circular RNA IRES-Driven Polysome Ring", {"mode": "closed_loop", "n_ribo": 3}),
        ("polysome_toroidal_recycle", "Toroidal Terminating-to-Initiating Ribosome Loop", {"mode": "closed_loop", "n_ribo": 4}),
        ("polysome_eif3_bridge_loop", "eIF3-Mediated mRNA Closed-Loop Translation", {"mode": "closed_loop", "n_ribo": 3}),
        ("polysome_collided_disome", "Ribosome Collision Disome Interface (RQC)", {"mode": "disome", "n_ribo": 3}),
        ("polysome_trisome_pileup", "Stalled Trisome Ribosome Traffic-Jam Pileup", {"mode": "disome", "n_ribo": 4}),
        ("polysome_znf598_ubiq_stall", "ZNF598-Recognized Collided Disome Ubiquitin", {"mode": "disome", "n_ribo": 3}),
        ("polysome_no_go_decay_ngd", "No-Go Decay (NGD) Stalled Ribosome Cleavage", {"mode": "disome", "n_ribo": 3}),
        ("polysome_nonstop_decay_nsd", "Non-Stop Decay Poly-A Stalled Polysome", {"mode": "disome", "n_ribo": 4}),
        ("polysome_ribosome_profiling", "Ribo-Seq Protected Footprint Polysome Array", {"mode": "linear", "n_ribo": 4}),
        ("polysome_sucrose_gradient", "Translating Polyribosome Fractionation Complex", {"mode": "linear", "n_ribo": 3}),
        ("polysome_neuronal_dendrite", "Localized Dendritic Synaptic Polysome Cluster", {"mode": "closed_loop", "n_ribo": 3}),
        ("polysome_mitochondrial_55s", "Mitochondrial Mitoribosome Translation Chain", {"mode": "linear", "n_ribo": 3}),
        ("polysome_bacterial_coupled", "Prokaryotic 70S Coupled Transcription-Polysome", {"mode": "linear", "n_ribo": 4}),
        ("polysome_integrated_stress", "eIF2a-Phosphorylated Attenuated Polysome", {"mode": "disome", "n_ribo": 3}),
    ], ["polyribosome", "polysome", "ribosome", "translation", "disome"], "organelles", "Therapeutic mRNA & Replicons", ["GO:0005844", "GO:0006412"], "06_polyribosome", 5))

    # 07. siRNA Duplex & Dicer Processing (25 icons)
    items.extend(_mk_group([
        ("sirna_canonical_21nt", "Canonical 21-nt siRNA Duplex with 3' Overhangs", {"mode": "duplex", "n_rungs": 11}),
        ("sirna_2ome_2f_alternating", "Alternating 2'-OMe/2'-F Stabilized siRNA", {"mode": "duplex", "n_rungs": 12}),
        ("sirna_full_2ome_2f_ps", "Fully Modified 2'-OMe/2'-F/PS Stabilized siRNA", {"mode": "duplex", "n_rungs": 13}),
        ("sirna_5_vinylphosphonate", "5'-E-Vinylphosphonate Guide-Strand siRNA", {"mode": "duplex", "n_rungs": 11}),
        ("sirna_gna_seed_modified", "Glycol Nucleic Acid (GNA) Seed-Modified siRNA", {"mode": "duplex", "n_rungs": 12}),
        ("sirna_ps_terminal_caps", "Phosphorothioate-Capped Nuclease-Resistant siRNA", {"mode": "duplex", "n_rungs": 14}),
        ("sirna_asymmetric_16_21", "Asymmetric Shortened-Passenger siRNA Duplex", {"mode": "duplex", "n_rungs": 10}),
        ("sirna_blunt_27nt_dsirna", "27-nt Dicer-Substrate Duplex RNA (DsiRNA)", {"mode": "duplex", "n_rungs": 15}),
        ("sirna_divalent_cns_duplex", "Divalent Linked CNS-Retained siRNA Duplex", {"mode": "duplex", "n_rungs": 13}),
        ("sirna_una_destabilized", "Unlocked Nucleic Acid (UNA) Specificity siRNA", {"mode": "duplex", "n_rungs": 12}),
        ("sirna_lna_passenger_block", "LNA-Modified Passenger-Blocked siRNA Duplex", {"mode": "duplex", "n_rungs": 11}),
        ("sirna_5_o_methyl_passenger", "5'-O-Methyl Passenger Strand-Selection siRNA", {"mode": "duplex", "n_rungs": 13}),
        ("sirna_thermo_asymmetry", "Thermodynamic 5'-End Asymmetry Guide siRNA", {"mode": "duplex", "n_rungs": 14}),
        ("sirna_allele_specific_snp", "SNP-Discriminating Allele-Specific siRNA", {"mode": "duplex", "n_rungs": 12}),
        ("dicer_shrna_hairpin_cut", "Dicer RNase III Cleavage of shRNA Hairpin", {"mode": "dicer", "n_rungs": 11}),
        ("dicer_premi_rna_dicing", "Dicer Pre-miRNA Loop-Counting Ruler Cleavage", {"mode": "dicer", "n_rungs": 12}),
        ("dicer_paz_3prime_anchor", "Dicer PAZ-Domain 2-nt 3' Overhang Anchoring", {"mode": "dicer", "n_rungs": 10}),
        ("dicer_trbp_rlc_loading", "Dicer-TRBP RISC-Loading Complex Processing", {"mode": "dicer", "n_rungs": 13}),
        ("dicer_dsirna_processing", "Dicer Endonucleolytic DsiRNA Maturation", {"mode": "dicer", "n_rungs": 14}),
        ("dicer_long_dsrna_dicing", "Dicer Processing of Long Antiviral dsRNA", {"mode": "dicer", "n_rungs": 12}),
        ("dicer_mir_30_artificial", "miR-30 Scaffolded Artificial shRNA Dicing", {"mode": "dicer", "n_rungs": 11}),
        ("dicer_drosha_pri_mirna", "Microprocessor Drosha-DGCR8 pri-miRNA Cleavage", {"mode": "dicer", "n_rungs": 10}),
        ("dicer_5prime_pocket_rule", "Dicer 5'-Counting Pocket Staggered Cleavage", {"mode": "dicer", "n_rungs": 13}),
        ("sirna_double_stranded_a", "A-Form RNAi Interfering Short Duplex", {"mode": "duplex", "n_rungs": 10}),
        ("sirna_branched_multimer", "Multivalent Tandem siRNA Therapeutic Duplex", {"mode": "duplex", "n_rungs": 15}),
    ], ["siRNA", "shRNA", "Dicer", "RNAi", "duplex"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["SO:0000646", "GO:0031047"], "07_sirna_duplex_dicer", 0))

    # 08. AGO2 / RISC Target mRNA Cleavage Complex (25 icons)
    items.extend(_mk_group([
        ("ago2_risc_active_slicing", "AGO2-RISC Target mRNA Endonucleolytic Slicing", {"mode": "slicing"}),
        ("ago2_piwi_catalytic_tetrad", "AGO2 PIWI DEDH Catalytic Tetrad Cleavage", {"mode": "slicing"}),
        ("ago2_mid_5p_anchor", "AGO2 MID-Domain 5'-Phosphate Guide Anchoring", {"mode": "slicing"}),
        ("ago2_paz_3p_release", "AGO2 PAZ-Domain 3'-End Guide Release on Match", {"mode": "slicing"}),
        ("ago2_seed_nt2_8_pairing", "RISC Guide Seed Region (nt 2-8) Target Pairing", {"mode": "slicing"}),
        ("ago2_nt10_11_scissile", "Scissile Bond Cleavage Opposite Guide nt 10-11", {"mode": "slicing"}),
        ("ago2_passenger_cleavage", "AGO2 Passenger-Strand Slicing & Ejection", {"mode": "slicing"}),
        ("ago2_multiple_turnover", "Catalytic Multi-Turnover RISC Target Cycling", {"mode": "slicing"}),
        ("ago2_hsp90_chaperone_load", "HSC70-HSP90 Open-Conformation AGO2 Loading", {"mode": "slicing"}),
        ("ago2_supplementary_3p", "3'-Supplementary Pairing Enhanced AGO2 Cleavage", {"mode": "slicing"}),
        ("ago2_nuclear_rna_slicing", "Nuclear AGO2-RISC Nascent RNA Slicing", {"mode": "slicing"}),
        ("ago2_dicer_independent", "Dicer-Independent miR-451 AGO2 Slicing", {"mode": "slicing"}),
        ("ago2_ttr_liver_knockdown", "Hepatocyte Target mRNA RISC Silencing Complex", {"mode": "slicing"}),
        ("ago2_pcsk9_mrna_cleave", "Lipid-Metabolism Target mRNA AGO2 Cleavage", {"mode": "slicing"}),
        ("ago2_cns_huntingtin_risc", "CNS Allele-Selective RISC mRNA Slicing", {"mode": "slicing"}),
        ("ago2_mirna_central_bulge", "miRNA-RISC Central Bulge Non-Cleaving Arrest", {"mode": "seed_bulge"}),
        ("ago2_gw182_tnrc6_recruit", "AGO2-GW182 (TNRC6) Translational Repression", {"mode": "seed_bulge"}),
        ("ago2_tdmd_target_decay", "Target-Directed miRNA Degradation (TDMD) Fold", {"mode": "seed_bulge"}),
        ("ago2_seed_only_offtarget", "Seed-Only Mismatched Off-Target RISC Binding", {"mode": "seed_bulge"}),
        ("ago2_ago1_noncatalytic", "Non-Catalytic AGO1 Translational Silencing", {"mode": "seed_bulge"}),
        ("ago2_ago3_selective_slice", "AGO3 Selective Cleavage-Competent RISC Complex", {"mode": "slicing"}),
        ("ago2_c_terminal_phos", "AGO2 Phosphorylation-Cycle Target Release", {"mode": "seed_bulge"}),
        ("ago2_piwi_pirna_silencing", "PIWI-piRNA Germline Transposon Slicing", {"mode": "slicing"}),
        ("ago2_3p_tailing_trimming", "AGO2 3'-End Mismatch Exposure & Trimming", {"mode": "seed_bulge"}),
        ("ago2_cleaved_fragment_rel", "5'-P and 3'-OH Cleaved mRNA Fragment Release", {"mode": "slicing"}),
    ], ["AGO2", "RISC", "Argonaute", "RNAi", "mRNA cleavage"], "proteins-molecules", "RNAi, ASO & Editing Therapeutics", ["GO:0016442", "GO:0035195"], "08_ago2_risc", 1))

    # 09. Antisense Oligonucleotide (ASO) Gapmer & RNase H1 (25 icons)
    items.extend(_mk_group([
        ("aso_gapmer_5_10_5_moe", "5-10-5 2'-MOE Chimeric Gapmer ASO + RNase H1", {"wing_w": 15.0}),
        ("aso_gapmer_3_10_3_lna", "3-10-3 LNA Locked-Wing Gapmer RNase H1 Cut", {"wing_w": 12.0}),
        ("aso_gapmer_3_8_3_cet", "3-8-3 cEt Constrained-Ethyl Gapmer Complex", {"wing_w": 13.0}),
        ("aso_gapmer_4_8_4_hybrid", "4-8-4 Mixed-Wing Gapmer DNA:RNA Heteroduplex", {"wing_w": 14.0}),
        ("aso_gapmer_ps_backbone", "Fully Phosphorothioated (PS) Gapmer ASO", {"wing_w": 15.5}),
        ("aso_gapmer_po_ps_mixed", "Mixed PO/PS Backbone Low-Toxicity Gapmer", {"wing_w": 14.5}),
        ("aso_gapmer_stereopure_rp", "Stereopure Rp/Sp Backbone-Engineered Gapmer", {"wing_w": 13.5}),
        ("aso_gapmer_2ome_gap_mod", "Position-2 2'-OMe Hepatotoxicity-Reduced Gapmer", {"wing_w": 16.0}),
        ("aso_gapmer_nuclear_rnaseh", "Nuclear Pre-mRNA Intronic Gapmer RNase H1", {"wing_w": 14.2}),
        ("aso_gapmer_cytoplasmic", "Cytoplasmic Mature mRNA RNase H1 Gapmer", {"wing_w": 12.8}),
        ("aso_gapmer_lncrna_degrade", "Nuclear lncRNA-Degrading Chimeric Gapmer", {"wing_w": 15.2}),
        ("aso_gapmer_repeat_expans", "CUG/CAG Toxic Repeat-Clearing Gapmer ASO", {"wing_w": 13.2}),
        ("aso_gapmer_allele_snp", "SNP-Selective Mutant-Allele Gapmer Cleavage", {"wing_w": 14.8}),
        ("aso_gapmer_cns_intrathecal", "Intrathecal CNS-Targeted Gapmer Oligonucleotide", {"wing_w": 16.2}),
        ("aso_gapmer_ms_backbone", "Mesyl-Phosphoramidate Modified Gapmer ASO", {"wing_w": 12.5}),
        ("aso_gapmer_tc_dna_wings", "Tricyclo-DNA Wing High-Affinity Gapmer", {"wing_w": 15.8}),
        ("aso_gapmer_fana_gap", "2'-F-ANA Sugar-Modified RNase H1 Gapmer", {"wing_w": 13.8}),
        ("aso_gapmer_5mc_cpg_avoid", "5-Methylcytosine TLR9-Evading Gapmer ASO", {"wing_w": 14.4}),
        ("aso_gapmer_catalytic_turn", "Catalytic RNase H1 Multi-Cycle mRNA Cleavage", {"wing_w": 12.4}),
        ("aso_gapmer_hbd_docking", "RNase H1 Hybrid-Binding Domain Docking", {"wing_w": 15.4}),
        ("aso_gapmer_offtarget_bulg", "Gapped Heteroduplex Mismatch Discrimination", {"wing_w": 13.4}),
        ("aso_gapmer_hepatocyte_gal", "Liver-Targeted Metabolic Gapmer Heteroduplex", {"wing_w": 14.6}),
        ("aso_gapmer_muscle_tfr1", "Muscle-Targeted Exon-Knockdown Gapmer ASO", {"wing_w": 16.4}),
        ("aso_gapmer_ophthalmic", "Intravitreal Ocular Antisense Gapmer Duplex", {"wing_w": 12.2}),
        ("aso_gapmer_cardiac_target", "Cardiomyocyte RNA-Knockdown Gapmer Complex", {"wing_w": 15.0}),
    ], ["ASO", "antisense oligonucleotide", "gapmer", "RNase H1", "heteroduplex"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["SO:0000077", "GO:0004523"], "09_aso_gapmer", 2))

    # 10. Steric-Blocking SSO & Exon Skipping / Inclusion (25 icons)
    items.extend(_mk_group([
        ("sso_exon_skipping_dmd", "Steric-Blocking SSO Reading-Frame Exon Skipping", {"mode": "skip"}),
        ("sso_pmo_morpholino_skip", "Phosphorodiamidate Morpholino (PMO) Exon Skip", {"mode": "skip"}),
        ("sso_2ome_ps_splice_block", "2'-OMe-PS Splice-Acceptor Blocking SSO", {"mode": "skip"}),
        ("sso_ese_enhancer_mask", "Exonic Splicing Enhancer (ESE) Masking SSO", {"mode": "skip"}),
        ("sso_5ss_donor_steric", "5' Splice-Donor Steric-Blocking Oligo", {"mode": "skip"}),
        ("sso_3ss_acceptor_steric", "3' Splice-Acceptor Steric-Blocking Oligo", {"mode": "skip"}),
        ("sso_branchpoint_masking", "Intronic Branchpoint Steric-Masking SSO", {"mode": "skip"}),
        ("sso_cryptic_exon_suppress", "Cryptic Pseudoexon Suppression Steric SSO", {"mode": "skip"}),
        ("sso_poison_exon_skipping", "NMD-Inducing Poison-Exon Skipping SSO", {"mode": "skip"}),
        ("sso_multi_exon_cocktail", "Multi-Exon Cocktail Frame-Restoring SSO", {"mode": "skip"}),
        ("sso_pna_peptide_nucleic", "Peptide Nucleic Acid (PNA) Splice Switcher", {"mode": "skip"}),
        ("sso_ppm_peptide_pmo", "Cell-Penetrating Peptide-PMO Exon Skipping", {"mode": "skip"}),
        ("sso_isoform_switch_onco", "Pro-Apoptotic Isoform-Switching Steric SSO", {"mode": "skip"}),
        ("sso_exon_inclusion_iss", "Intronic Splicing Silencer (ISS) Block Inclusion", {"mode": "include"}),
        ("sso_smn2_exon7_inclusion", "SMN2-Style Exon Inclusion 2'-MOE Splice Switch", {"mode": "include"}),
        ("sso_hnrnpa1_displace", "hnRNP-A1 Repressor-Displacing Inclusion SSO", {"mode": "include"}),
        ("sso_ess_silencer_mask", "Exonic Splicing Silencer Blocking Inclusion", {"mode": "include"}),
        ("sso_productive_splice_up", "Non-Productive-to-Productive Splice-Upgrading SSO", {"mode": "include"}),
        ("sso_uorf_steric_boost", "5' UTR uORF Steric-Blocking Translation Boost", {"mode": "include"}),
        ("sso_polya_site_switching", "Alternative Polyadenylation Site-Switching ASO", {"mode": "include"}),
        ("sso_mirna_target_protect", "miRNA Target-Site Steric Protector Oligo", {"mode": "include"}),
        ("sso_n_of_1_cryptic_fix", "Patient-Specific Cryptic-Splice Rescue SSO", {"mode": "skip"}),
        ("sso_bifunctional_sr_tail", "Bifunctional SR-Protein Recruiting Inclusion SSO", {"mode": "include"}),
        ("sso_tricyclo_dna_skip", "Tricyclo-DNA Steric Exon-Skipping Oligo", {"mode": "skip"}),
        ("sso_intron_retention_fix", "Aberrant Intron-Retention Rescue Steric SSO", {"mode": "include"}),
    ], ["SSO", "exon skipping", "exon inclusion", "steric-blocking ASO", "morpholino"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["GO:0000398", "SO:0000147"], "10_aso_exon_skipping", 3))

    # 11. GalNAc Triantennary Conjugates & ASGPR Liver Targeting (25 icons)
    items.extend(_mk_group([
        ("galnac_triantennary_sirna", "Triantennary GalNAc-siRNA Hepatocyte Conjugate", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_triantennary_aso", "Triantennary GalNAc-ASO Gapmer Conjugate", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_3prime_sense_link", "3'-Sense-Strand Linked Tri-GalNAc siRNA", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_5prime_sense_link", "5'-Sense-Strand Linked Tri-GalNAc siRNA", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_serial_monomer_3", "Serially Coupled Triple-GalNAc Sugar Cluster", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_bivalent_cluster", "Bivalent GalNAc-Oligonucleotide Conjugate", {"mode": "conjugate", "n_arms": 2}),
        ("galnac_tetravalent_tree", "Tetravalent Dendritic GalNAc-RNA Conjugate", {"mode": "conjugate", "n_arms": 4}),
        ("galnac_peg_spacer_arm", "PEG-Spacer Triantennary GalNAc-siRNA", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_cleavable_disulf", "Redox-Cleavable Linker GalNAc-ASO Conjugate", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_phosphodiester_lnk", "Endosomal-Cleavable PO-Linker GalNAc-siRNA", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_adar_guide_conj", "Liver-Targeted GalNAc-ADAR Editing Guide RNA", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_antimir_conjugate", "Hepatocyte-Targeted GalNAc-AntimiR Oligo", {"mode": "conjugate", "n_arms": 3}),
        ("galnac_bivalent_branch", "Bivalent Branched GalNAc-PMO Conjugate", {"mode": "conjugate", "n_arms": 2}),
        ("galnac_tetravalent_high", "High-Avidity Tetra-GalNAc RNAi Conjugate", {"mode": "conjugate", "n_arms": 4}),
        ("asgpr_trimeric_docking", "Trimeric Hepatocyte ASGPR GalNAc Docking", {"mode": "asgpr"}),
        ("asgpr_h1_h2_heterotrimer", "ASGPR H1-H2 Heterotrimer CRD Recognition", {"mode": "asgpr"}),
        ("asgpr_ca2_lectin_binding", "Calcium-Dependent C-Type Lectin GalNAc Capture", {"mode": "asgpr"}),
        ("asgpr_clathrin_endocytose", "ASGPR Clathrin-Coated Pit Internalization", {"mode": "asgpr"}),
        ("asgpr_receptor_recycling", "Endosomal Acid-Dissociation ASGPR Recycling", {"mode": "asgpr"}),
        ("asgpr_subcutaneous_depot", "Hepatocyte Endosomal Depot GalNAc-siRNA", {"mode": "asgpr"}),
        ("asgpr_liver_sinusoid_cap", "Sinusoidal Hepatocyte Surface ASGPR Capture", {"mode": "asgpr"}),
        ("asgpr_galnac_aso_uptake", "ASGPR-Mediated Gapmer ASO Liver Uptake", {"mode": "asgpr"}),
        ("asgpr_galnac_lnp_ligand", "GalNAc-Decorated Targeted LNP ASGPR Binding", {"mode": "asgpr"}),
        ("asgpr_galnac_multivalent", "Multivalent High-Affinity ASGPR Engagement", {"mode": "asgpr"}),
        ("asgpr_endosomal_release", "Post-ASGPR Endosomal Slow-Release RNAi Depot", {"mode": "asgpr"}),
    ], ["GalNAc", "triantennary", "ASGPR", "hepatocyte targeting", "siRNA conjugate"], "proteins-molecules", "RNAi, ASO & Editing Therapeutics", ["CHEBI:28037", "GO:0006897"], "11_galnac_asgpr", 4))

    # 12. Suppressor tRNA Readthrough of Premature Stop Codons (25 icons)
    items.extend(_mk_group([
        ("sup_trna_uga_opal_arg", "Arginine-Charged UGA (Opal) Suppressor tRNA", {}),
        ("sup_trna_uag_amber_gln", "Glutamine-Charged UAG (Amber) Suppressor tRNA", {}),
        ("sup_trna_uaa_ochre_tyr", "Tyrosine-Charged UAA (Ochre) Suppressor tRNA", {}),
        ("sup_trna_trp_uga_read", "Tryptophan-Charged UGA PTC Readthrough tRNA", {}),
        ("sup_trna_gly_uga_engine", "Glycine-Engineered UGA Nonsense Suppressor tRNA", {}),
        ("sup_trna_ser_uag_rescue", "Serine-Charged UAG Nonsense Rescue tRNA", {}),
        ("sup_trna_leu_uaa_rescue", "Leucine-Charged UAA Nonsense Rescue tRNA", {}),
        ("sup_trna_ptc_ribosome_as", "Ribosomal A-Site Suppressor tRNA PTC Decoding", {}),
        ("sup_trna_erf1_outcompete", "eRF1 Release-Factor Outcompeting Suppressor tRNA", {}),
        ("sup_trna_aars_charging", "Aminoacyl-tRNA Synthetase Cognate Charging", {}),
        ("sup_trna_ef1a_ternary", "eEF1A-GTP-Suppressor tRNA Ternary Delivery", {}),
        ("sup_trna_tstem_tuned", "T-Stem Affinity-Tuned Engineered Suppressor tRNA", {}),
        ("sup_trna_anticodon_stem", "Anticodon-Stem Stabilized Readthrough tRNA", {}),
        ("sup_trna_nmd_evasion", "PTC Readthrough Mediated NMD-Escape Restoration", {}),
        ("sup_trna_lnp_delivered", "Chemically Modified LNP-Delivered Suppressor tRNA", {}),
        ("sup_trna_aav_poliii_expr", "Pol III U6-Expressed Therapeutic Suppressor tRNA", {}),
        ("sup_trna_pseudouridine_m", "Pseudouridine-Stabilized Synthetic Suppressor tRNA", {}),
        ("sup_trna_cftr_nonsense", "Channelopathy Nonsense-Mutation Readthrough tRNA", {}),
        ("sup_trna_dmd_ptc_rescue", "Dystrophin-Type Premature-Stop Rescue tRNA", {}),
        ("sup_trna_metabolic_ptc", "Hepatic Nonsense-Mutation Suppressor tRNA", {}),
        ("sup_trna_orthogonal_pyl", "Orthogonal Pyrrolysyl-tRNA Genetic-Code Expansion", {}),
        ("sup_trna_ncaa_amber_inc", "Non-Canonical Amino Acid Amber-Codon tRNA", {}),
        ("sup_trna_quadruplet_4bp", "Quadruplet-Anticodon Frameshift Suppressor tRNA", {}),
        ("sup_trna_native_stop_safe", "Context-Selective Native-Stop-Sparing tRNA", {}),
        ("sup_trna_3prime_cca_tail", "3'-CCA Acceptor-Stem Mature Suppressor tRNA", {}),
    ], ["suppressor tRNA", "premature stop codon", "PTC readthrough", "nonsense suppression"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["SO:0000253", "GO:0006414"], "12_suppressor_trna", 5))

    # 13. ADAR-Recruiting Guide RNAs (LEAPER / CLUSTER A-to-I Editing) (25 icons)
    items.extend(_mk_group([
        ("adar_leaper_linear_arrna", "LEAPER Long Antisense ADAR-Recruiting RNA", {"mode": "leaper"}),
        ("adar_ac_mismatch_bubble", "Target A-C Mismatch Flip-Out ADAR Deamination", {"mode": "leaper"}),
        ("adar1_p110_nuclear_edit", "Nuclear ADAR1 p110 Endogenous A-to-I Editing", {"mode": "leaper"}),
        ("adar1_p150_cyto_edit", "Cytoplasmic ADAR1 p150 Guide-RNA Editing", {"mode": "leaper"}),
        ("adar2_high_specificity", "ADAR2 Deaminase-Recruiting Antisense Guide", {"mode": "leaper"}),
        ("adar_a_to_i_guanosine", "Adenosine-to-Inosine Codon-Recoding Edit", {"mode": "leaper"}),
        ("adar_ptc_uag_to_ugg", "ADAR Premature Stop-Codon UAG-to-UGG Rescue", {"mode": "leaper"}),
        ("adar_bystander_block_gg", "G-G Mismatch Bystander-Blocking ADAR Guide", {"mode": "leaper"}),
        ("adar_short_chem_oligo", "Chemically Modified Short Antisense ADAR Oligo", {"mode": "leaper"}),
        ("adar_2f_ps_stabilized", "2'-F/PS Sugar-Modified Synthetic ADAR Oligo", {"mode": "leaper"}),
        ("adar_glur2_hairpin_guide", "GluR2 R/G Hairpin ADAR-Recruiting Guide RNA", {"mode": "glur2"}),
        ("adar_double_hairpin_rg", "Bipartite Dual-R/G Hairpin ADAR Guide RNA", {"mode": "glur2"}),
        ("adar_dsrbd_stem_recruit", "dsRBD-Binding Stem-Loop ADAR Guide RNA", {"mode": "glur2"}),
        ("adar_boxb_lambda_n_edit", "BoxB-LambdaN Tethered ADAR2dd Editing Guide", {"mode": "glur2"}),
        ("adar_ms2_mcp_tethered", "MS2-Hairpin Tethered Deaminase Editing Guide", {"mode": "glur2"}),
        ("adar_cluster_3arm_guide", "CLUSTER Multi-Arm Recruitment ADAR Guide RNA", {"mode": "cluster"}),
        ("adar_cluster_rs_arms", "CLUSTER Specificity-Enhanced RS-Arm Guide", {"mode": "cluster"}),
        ("adar_cluster_multiplex", "Multiplexed Multi-Locus CLUSTER Guide RNA", {"mode": "cluster"}),
        ("adar_cluster_splicing", "CLUSTER Splice-Site Modulating A-to-I Guide", {"mode": "cluster"}),
        ("adar_cluster_3utr_edit", "CLUSTER 3' UTR Regulatory Motif Editing Guide", {"mode": "cluster"}),
        ("adar_cadrna_circular_edit", "LEAPER 2.0 Circular cadRNA ADAR Guide", {"mode": "circ"}),
        ("adar_twister_circ_guide", "Twister-Ribozyme Circularized ADAR Guide RNA", {"mode": "circ"}),
        ("adar_circ_in_vivo_durable", "Durable Exonuclease-Resistant Circular arRNA", {"mode": "circ"}),
        ("adar_circ_multi_ac_edit", "Multi-Site Circular ADAR-Recruiting Guide", {"mode": "circ"}),
        ("adar_serpina1_e342k_fix", "Endogenous ADAR Missense-Correction Guide RNA", {"mode": "leaper"}),
    ], ["ADAR", "A-to-I editing", "LEAPER", "CLUSTER", "cadRNA", "RNA editing"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["GO:0006382", "SO:0001059"], "13_adar_editing", 0))

    # 14. CRISPR-Cas13 RNA Targeting & Base Editing (25 icons)
    items.extend(_mk_group([
        ("cas13a_crrna_ssrna_cut", "Cas13a crRNA-Guided Target ssRNA Cleavage", {"mode": "cleavage"}),
        ("cas13b_3prime_dr_cleave", "Cas13b 3'-Direct-Repeat RNA Cleavage Complex", {"mode": "cleavage"}),
        ("cas13d_casrx_compact", "Compact Cas13d (CasRx) Transcript Knockdown", {"mode": "cleavage"}),
        ("cas13x_ultracompact_aav", "Ultracompact Cas13X AAV-Packaged RNase", {"mode": "cleavage"}),
        ("cas13_hepn1_hepn2_active", "Cas13 HEPN1-HEPN2 Composite Catalytic Site", {"mode": "cleavage"}),
        ("cas13_antiviral_rna_deg", "PAC-MAN Antiviral Viral-Genome Cas13 Cleavage", {"mode": "cleavage"}),
        ("cas13_multiplex_array", "Self-Processing Multiplex crRNA Array Cas13", {"mode": "cleavage"}),
        ("cas13_circrna_bsj_cut", "Back-Splice-Junction Selective circRNA Cas13", {"mode": "cleavage"}),
        ("cas13_high_fidelity_hf", "High-Fidelity Low-Collateral hfCas13d Variant", {"mode": "cleavage"}),
        ("cas13_collateral_trans", "Cas13 Activated Trans-Collateral RNase Activity", {"mode": "collateral"}),
        ("cas13_collateral_fq_report", "Cas13 Fluorophore-Quencher Collateral Cleavage Assay", {"mode": "collateral"}),
        ("cas13_rpa_isothermal_dx", "Isothermal RPA-Coupled Cas13 Diagnostic", {"mode": "collateral"}),
        ("cas13_carmen_multiplex", "Multiplexed Combinatorial Cas13 Viral Detection", {"mode": "collateral"}),
        ("cas13_lateral_flow_cut", "Collateral-Cleavage Lateral-Flow Strip Reporter", {"mode": "collateral"}),
        ("cas13_hudson_saliva_dx", "Extraction-Free Viral RNA Cas13 Diagnostic", {"mode": "collateral"}),
        ("cas13_shine_one_pot_dx", "Single-Step One-Pot Cas13 Collateral Biosensor", {"mode": "collateral"}),
        ("dcas13_repair_a_to_i", "REPAIR dCas13b-ADAR2dd A-to-I RNA Base Editor", {"mode": "repair"}),
        ("dcas13_rescue_c_to_u", "RESCUE Evolved dCas13b-ADAR2 C-to-U Editor", {"mode": "repair"}),
        ("dcas13_m6a_demethylase", "dCas13-ALKBH5 Site-Specific m6A RNA Eraser", {"mode": "repair"}),
        ("dcas13_m6a_writer_fusion", "dCas13-METTL3 Programmable m6A RNA Writer", {"mode": "repair"}),
        ("dcas13_splice_regulator", "dCas13-RBFOX1 Programmable Exon-Inclusion", {"mode": "repair"}),
        ("dcas13_live_rna_imaging", "Fluorescent dCas13 Live-Cell RNA Tracking", {"mode": "repair"}),
        ("dcas13_translation_boost", "dCas13-eIF4G Targeted Translation Activator", {"mode": "repair"}),
        ("dcas13_polya_tethering", "dCas13-PABP Targeted mRNA Stabilization", {"mode": "repair"}),
        ("cas7_11_type_iiie_rnase", "Type III-E Cas7-11 Single-Protein RNA Endonuclease", {"mode": "cleavage"}),
    ], ["Cas13", "CRISPR", "crRNA", "REPAIR", "collateral cleavage", "RNA knockdown"], "dna-rna-crispr", "RNAi, ASO & Editing Therapeutics", ["GO:0099041", "SO:0001998"], "14_cas13_rna", 1))

    # 15. Antibody / Lipid / Peptide / EV RNA Conjugates (25 icons)
    items.extend(_mk_group([
        ("aoc_tfr1_muscle_sirna", "Anti-TfR1 Antibody-siRNA Muscle Conjugate (AOC)", {"mode": "aoc", "n_pay": 2}),
        ("aoc_tfr1_pmo_exon_skip", "Anti-TfR1 Fab-PMO Exon-Skipping Conjugate", {"mode": "aoc", "n_pay": 2}),
        ("aoc_quad_payload_dar4", "High-DAR4 Quad-siRNA Antibody Conjugate", {"mode": "aoc", "n_pay": 4}),
        ("aoc_bbb_brain_shuttle", "BBB Transferrin-Shuttle CNS Antibody-ASO", {"mode": "aoc", "n_pay": 2}),
        ("aoc_tumor_her2_sirna", "Tumor-Antigen Targeted Antibody-siRNA Conjugate", {"mode": "aoc", "n_pay": 2}),
        ("aoc_cleavable_val_cit", "Cathepsin-Cleavable Linker Antibody-Oligo", {"mode": "aoc", "n_pay": 4}),
        ("aoc_nanobody_vhh_sirna", "Compact VHH Nanobody-siRNA Tissue Conjugate", {"mode": "aoc", "n_pay": 2}),
        ("aoc_cd71_cardiac_aso", "CD71-Targeted Cardiomyocyte Antibody-ASO", {"mode": "aoc", "n_pay": 4}),
        ("aoc_immune_cd20_cpg", "B-Cell Targeted Antibody-Oligonucleotide", {"mode": "aoc", "n_pay": 2}),
        ("lipophilic_c16_cns_sirna", "2'-O-Hexadecyl (C16) CNS-Active siRNA Conjugate", {"mode": "lipophilic"}),
        ("lipophilic_cholesterol", "Cholesterol-Conjugated Extrahepatic siRNA", {"mode": "lipophilic"}),
        ("lipophilic_dha_brain", "Docosahexaenoic Acid (DHA) Brain-Tropic siRNA", {"mode": "lipophilic"}),
        ("lipophilic_tocopherol", "Alpha-Tocopherol Vitamin-E Conjugated ASO", {"mode": "lipophilic"}),
        ("lipophilic_albumin_hitch", "Albumin-Hitchhiking Diacyl-Lipid siRNA", {"mode": "lipophilic"}),
        ("lipophilic_pulmonary_c16", "Inhaled C16-Palmitoyl Lung-Tropic siRNA", {"mode": "lipophilic"}),
        ("lipophilic_ocular_c16", "Intravitreal C16-Conjugated Retinal siRNA", {"mode": "lipophilic"}),
        ("lipophilic_squalene_aso", "Squalene-Conjugated Self-Assembling ASO", {"mode": "lipophilic"}),
        ("ev_exosome_sirna_cargo", "Engineered Exosome siRNA Delivery Vesicle", {"mode": "exosome"}),
        ("ev_lamp2b_rvg_brain", "RVG-Lamp2b Brain-Targeted mRNA Exosome", {"mode": "exosome"}),
        ("ev_cd47_dont_eat_me", "CD47-Stabilized Immune-Evading RNA Exosome", {"mode": "exosome"}),
        ("ev_ms2_active_loading", "MS2-Aptamer Actively Loaded mRNA Exosome", {"mode": "exosome"}),
        ("ev_red_blood_cell_rbcev", "Red-Blood-Cell Derived EV ASO Carrier", {"mode": "exosome"}),
        ("ev_send_arc_viruslike", "Endogenous PEG10/SEND mRNA Capsid Vesicle", {"mode": "exosome"}),
        ("ev_engineered_vlp_rna", "Engineered Virus-Like Particle (eVLP) RNA Carrier", {"mode": "exosome"}),
        ("aoc_bispecific_oligo", "Bispecific Receptor-Clustering Antibody-siRNA", {"mode": "aoc", "n_pay": 4}),
    ], ["AOC", "antibody-oligonucleotide", "C16 siRNA", "exosome", "RNA delivery"], "proteins-molecules", "RNAi, ASO & Editing Therapeutics", ["GO:0070062", "CHEBI:35222"], "15_rna_conjugates", 2))

    # 16. RNA Aptamers (Stem-Loop, 3WJ & Fluorogenic) (25 icons)
    items.extend(_mk_group([
        ("aptamer_3wj_small_mol", "Three-Way Junction Small-Molecule RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_theophylline_3wj", "Theophylline-Selective Allosteric RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_atp_binding_fold", "ATP-Recognizing Purine-Pocket RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_tetracycline_pkt", "Tetracycline-Binding Synthetic RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_neomycin_aminogl", "Neomycin Aminoglycoside-Binding RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_dopamine_sensor", "Neurotransmitter-Sensing 3WJ RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_cortisol_steroid", "Steroid-Hormone Biosensor RNA Aptamer", {"mode": "3wj"}),
        ("aptamer_fluor_spinach", "Spinach DFHBI Fluorogenic Light-Up RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_broccoli", "Broccoli Compact Fluorogenic RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_mango_to1", "Mango High-Affinity TO1-Biotin RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_corn_dimer", "Corn Photostable Dimeric Light-Up RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_pepper_hbc", "Pepper Monomeric HBC-Dye RNA Imaging Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_chili_red", "Chili Large-Stokes-Shift Red RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_squash_rat", "Squash Ratiometric Metabolite-Sensing Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_rhobast", "RhoBAST Rapid-Exchange Rhodamine RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_fluor_malachite", "Malachite-Green Dye-Binding RNA Aptamer", {"mode": "fluorogenic"}),
        ("aptamer_stemloop_vegf", "Anti-VEGF Therapeutic Stem-Loop RNA Aptamer", {"mode": "stemloop"}),
        ("aptamer_stemloop_c5_comp", "Complement-C5 Inhibiting PEGylated RNA Aptamer", {"mode": "stemloop"}),
        ("aptamer_stemloop_thromb", "Anti-Thrombin Coagulation-Blocking RNA Aptamer", {"mode": "stemloop"}),
        ("aptamer_stemloop_psma", "PSMA Tumor-Targeting RNA Aptamer-siRNA", {"mode": "stemloop"}),
        ("aptamer_stemloop_ms2", "MS2 Coat-Protein Recruiting Stem-Loop Aptamer", {"mode": "stemloop"}),
        ("aptamer_stemloop_pp7", "PP7 Bacteriophage Stem-Loop RNA Tag", {"mode": "stemloop"}),
        ("aptamer_stemloop_boxb", "BoxB Lambda-N Peptide-Binding RNA Hairpin", {"mode": "stemloop"}),
        ("aptamer_stemloop_tar_tat", "HIV-TAR Bulge-Loop Peptide-Binding Aptamer", {"mode": "stemloop"}),
        ("aptamer_l_rna_mirror", "Mirror-Image L-RNA Nuclease-Resistant Aptamer", {"mode": "stemloop"}),
    ], ["RNA aptamer", "SELEX", "fluorogenic aptamer", "stem-loop", "3WJ"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000031", "GO:0003723"], "16_rna_aptamer_stemloop", 3))

    # 17. RNA G-Quadruplex (rG4) Planar Quartet Stacks (25 icons)
    items.extend(_mk_group([
        ("rg4_parallel_3tier_k", "Parallel 3-Tier RNA G-Quadruplex with K+ Ions", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_parallel_2tier_min", "Compact 2-Tier Parallel RNA G-Quadruplex", {"n_tiers": 2, "topology": "parallel"}),
        ("rg4_parallel_4tier_stab", "Thermostable 4-Tier Stacked RNA G-Quadruplex", {"n_tiers": 4, "topology": "parallel"}),
        ("rg4_5utr_translation_blk", "5' UTR Translation-Repressing RNA G-Quadruplex", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_3utr_polya_signal", "3' UTR Alternative Polyadenylation rG4 Motif", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_terra_telomeric", "TERRA Telomeric Repeat-Containing RNA G4", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_c9orf72_ggggcc", "GGGGCC Repeat-Expansion Toxic RNA G-Quadruplex", {"n_tiers": 4, "topology": "parallel"}),
        ("rg4_fmr1_fmrp_binding", "FMRP RGG-Box Recognized Neuronal RNA G4", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_dhx36_helicase_sub", "DHX36-Unwound Parallel RNA G-Quadruplex", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_spinach_core_g4", "Fluorogenic Aptamer Core 2-Tier rG4 Platform", {"n_tiers": 2, "topology": "parallel"}),
        ("rg4_mango_3tier_core", "Mango-Aptamer 3-Tier Potassium-Locked rG4", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_intermolecular_4str", "Tetramolecular Interstrand RNA G-Quadruplex", {"n_tiers": 4, "topology": "parallel"}),
        ("rg4_bimolecular_dimer", "Bimolecular Dimeric RNA G-Quadruplex Stack", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_pds_ligand_stacked", "Small-Molecule End-Stacker Stabilized rG4", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_antiparallel_2tier", "Antiparallel Lateral-Loop 2-Tier G-Quadruplex", {"n_tiers": 2, "topology": "antiparallel"}),
        ("rg4_antiparallel_3tier", "Antiparallel Chair-Type 3-Tier G-Quadruplex", {"n_tiers": 3, "topology": "antiparallel"}),
        ("rg4_basket_diagonal", "Diagonal-Loop Basket-Type G-Quadruplex Fold", {"n_tiers": 3, "topology": "antiparallel"}),
        ("rg4_hybrid_3plus1_fold", "Hybrid (3+1) Mixed-Polarity G-Quadruplex", {"n_tiers": 3, "topology": "antiparallel"}),
        ("rg4_bulged_tetrad_stack", "Bulged-Strand Interrupted RNA G-Quadruplex", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_long_loop_propeller", "Long-Loop Propeller-Folded 5' UTR rG4", {"n_tiers": 2, "topology": "parallel"}),
        ("rg4_splicing_enhancer", "Intronic Splicing-Modulating RNA G-Quadruplex", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_viral_hiv_genome", "Viral Genome Conserved Regulatory RNA G4", {"n_tiers": 2, "topology": "parallel"}),
        ("rg4_sodium_coordinated", "Na+-Coordinated Alternative RNA G-Quadruplex", {"n_tiers": 3, "topology": "antiparallel"}),
        ("rg4_hemin_peroxidase", "Hemin-Bound Peroxidase-Mimicking G4-zyme", {"n_tiers": 3, "topology": "parallel"}),
        ("rg4_i_motif_cytosine", "Intercalated pH-Sensing Cytosine i-Motif Stack", {"n_tiers": 4, "topology": "antiparallel"}),
    ], ["G-quadruplex", "rG4", "Hoogsteen quartet", "potassium", "RNA structure"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0001911", "CHEBI:29103"], "17_g_quadruplex", 4))

    # 18. Hammerhead Ribozymes (25 icons)
    items.extend(_mk_group([
        ("ribozyme_hh_type1_cis", "Type I Hammerhead Ribozyme Self-Cleaving Core", {"rot": 0.0}),
        ("ribozyme_hh_type2_cis", "Type II Circularly Permuted Hammerhead Ribozyme", {"rot": 15.0}),
        ("ribozyme_hh_type3_cis", "Type III Extended Hammerhead Ribozyme", {"rot": 30.0}),
        ("ribozyme_hh_minimal_core", "Minimal Three-Helix Hammerhead Catalytic Core", {"rot": 45.0}),
        ("ribozyme_hh_schistosoma", "Schistosoma Extended Tertiary-Loop Hammerhead", {"rot": 60.0}),
        ("ribozyme_hh_clec2_mammal", "Mammalian CLEC2 Self-Cleaving Hammerhead Ribozyme", {"rot": 75.0}),
        ("ribozyme_hh_trans_cleave", "Trans-Acting Therapeutic Hammerhead Ribozyme", {"rot": 10.0}),
        ("ribozyme_hh_mg2_catalytic", "Mg2+-Coordinated Hammerhead General Acid-Base", {"rot": 25.0}),
        ("ribozyme_hh_g12_g8_core", "G12-G8 Conserved Catalytic Core Hammerhead", {"rot": 40.0}),
        ("ribozyme_hh_23_cyc_phos", "2',3'-Cyclic Phosphate Cleavage Hammerhead", {"rot": 55.0}),
        ("ribozyme_hh_aptazyme_off", "Ligand-Inhibited OFF Hammerhead Aptazyme", {"rot": 70.0}),
        ("ribozyme_hh_aptazyme_on", "Theophylline-Activated ON Hammerhead Aptazyme", {"rot": 85.0}),
        ("ribozyme_hh_tet_switch", "Tetracycline-Gated Mammalian Hammerhead Switch", {"rot": 20.0}),
        ("ribozyme_hh_aav_off_sw", "AAV Gene-Therapy Off-Switch Hammerhead", {"rot": 35.0}),
        ("ribozyme_hh_riboj_insul", "RiboJ 5'-UTR Self-Cleaving Insulator Ribozyme", {"rot": 50.0}),
        ("ribozyme_hh_sgrna_flank", "5'-Flanking Hammerhead Multiplex sgRNA Release", {"rot": 65.0}),
        ("ribozyme_hh_viroid_sat", "Plant Viroid Rolling-Circle Hammerhead Unit", {"rot": 80.0}),
        ("ribozyme_hh_loop1_loop2", "Tertiary Loop I-Loop II Kissing Hammerhead", {"rot": 5.0}),
        ("ribozyme_hh_allosteric_g", "Guanine-Responsive Allosteric Hammerhead", {"rot": 18.0}),
        ("ribozyme_hh_tpp_aptazyme", "TPP-Sensing Modular Hammerhead Aptazyme", {"rot": 33.0}),
        ("ribozyme_hh_reverse_lig", "Reversible Self-Ligating Hammerhead Variant", {"rot": 48.0}),
        ("ribozyme_hh_split_sensor", "Split-Hammerhead Trans-RNA Sensor Ribozyme", {"rot": 63.0}),
        ("ribozyme_hh_logic_and", "Dual-Input Logic-Gated Hammerhead Aptazyme", {"rot": 78.0}),
        ("ribozyme_hh_polya_cleave", "3'-UTR Poly-A Severing Destabilizer Ribozyme", {"rot": 12.0}),
        ("ribozyme_hh_cuga_box", "Conserved CUGA-Box Catalytic Hammerhead Fold", {"rot": 27.0}),
    ], ["hammerhead ribozyme", "ribozyme", "aptazyme", "self-cleaving RNA", "Mg2+"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000380", "GO:0003723"], "18_hammerhead_ribozyme", 5))

    # 19. Hairpin, HDV, Twister & Group I/II Intron Ribozymes (25 icons)
    items.extend(_mk_group([
        ("ribozyme_hairpin_docked", "Hairpin Ribozyme Docked Two-Domain Core", {"mode": "hairpin"}),
        ("ribozyme_hairpin_4wj", "Four-Way Junction Stabilized Hairpin Ribozyme", {"mode": "hairpin"}),
        ("ribozyme_hairpin_ligase", "Self-Ligating Reversible Hairpin Ribozyme", {"mode": "hairpin"}),
        ("ribozyme_hairpin_loop_ab", "Internal Loop A-B Tertiary-Docked Hairpin", {"mode": "hairpin"}),
        ("ribozyme_hairpin_trans", "Trans-Cleaving Tobacco-Ringspot Hairpin Ribozyme", {"mode": "hairpin"}),
        ("ribozyme_hairpin_allost", "Allosteric Ligand-Gated Hairpin Aptazyme", {"mode": "hairpin"}),
        ("ribozyme_hairpin_twin", "Twin-Ribozymes RNA Repair Excision-Ligation", {"mode": "hairpin"}),
        ("ribozyme_hairpin_freeze", "Freeze-Thaw Prebiotic Hairpin Ribozyme Ligase", {"mode": "hairpin"}),
        ("ribozyme_hdv_double_pk", "HDV Nested Double-Pseudoknot Self-Cleaver", {"mode": "hdv"}),
        ("ribozyme_hdv_c75_acid", "HDV Cytosine-75 General-Acid Catalytic Core", {"mode": "hdv"}),
        ("ribozyme_hdv_3prime_sgrna", "3'-Flanking HDV Ribozyme Exact-Terminus Cutter", {"mode": "hdv"}),
        ("ribozyme_hdv_antigenomic", "Antigenomic HDV Ribozyme Rolling-Circle Unit", {"mode": "hdv"}),
        ("ribozyme_hdv_cpeb3_human", "Human CPEB3 Intronic HDV-Like Ribozyme", {"mode": "hdv"}),
        ("ribozyme_twister_double", "Twister Ultrafast Double-Pseudoknot Ribozyme", {"mode": "hdv"}),
        ("ribozyme_twister_sister", "Twister-Sister Metal-Ion Catalytic Ribozyme", {"mode": "hdv"}),
        ("ribozyme_pistol_pk_cut", "Pistol Self-Cleaving Pseudoknot Ribozyme", {"mode": "hdv"}),
        ("ribozyme_hatchet_cleaver", "Hatchet Catalytic Self-Cleaving Ribozyme", {"mode": "hdv"}),
        ("ribozyme_vs_neurospora", "Neurospora VS Kissing-Loop Catalytic Ribozyme", {"mode": "hairpin"}),
        ("ribozyme_group1_intron", "Tetrahymena Group I Self-Splicing Intron", {"mode": "group_i"}),
        ("ribozyme_group1_trans_spl", "Trans-Splicing RNA-Repair Group I Ribozyme", {"mode": "group_i"}),
        ("ribozyme_group1_pie_circ", "Permuted Group I Intron-Exon Circularizer", {"mode": "group_i"}),
        ("ribozyme_group2_lariat", "Group II Self-Splicing Retroelement Ribozyme", {"mode": "group_i"}),
        ("ribozyme_rnase_p_trna", "RNase P Catalytic RNA 5'-Pre-tRNA Cleavage", {"mode": "group_i"}),
        ("ribozyme_glms_cofactor", "glmS GlcN6P-Cofactor Catalytic Riboswitch", {"mode": "group_i"}),
        ("ribozyme_flexizyme_trna", "Flexizyme Aminoacylating Synthetic Ribozyme", {"mode": "group_i"}),
    ], ["hairpin ribozyme", "HDV ribozyme", "Twister ribozyme", "Group I intron", "catalytic RNA"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000380", "GO:0000372"], "19_hairpin_hdv_ribozyme", 0))

    # 20. Ligand-Sensing Riboswitches (OFF State) (25 icons)
    items.extend(_mk_group([
        ("ribosw_off_tpp_term", "TPP Thiamine-Pyrophosphate OFF Terminator", {"mode": "terminator"}),
        ("ribosw_off_sam1_term", "SAM-I S-Adenosylmethionine OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_guanine_term", "Guanine Purine-Sensing OFF Terminator Switch", {"mode": "terminator"}),
        ("ribosw_off_fmn_term", "FMN Flavin-Mononucleotide OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_lysine_term", "Lysine Amino-Acid Sensing OFF Terminator", {"mode": "terminator"}),
        ("ribosw_off_cobalamin_off", "AdoCbl Vitamin-B12 OFF Terminator Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_preq1_term", "PreQ1 Compact Pseudoknot OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_cdiamp_ydao", "c-di-AMP ydaO Osmolyte-Uptake OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_cdigmp_off", "c-di-GMP Second-Messenger OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_mg2_m_box", "M-Box Mg2+ Metalloregulatory OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_sah_term", "SAH S-Adenosylhomocysteine OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_zmp_purine", "ZMP Folate-Stress OFF Terminator Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_moco_cofactor", "Molybdenum-Cofactor (Moco) OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_tpp_rbs_seq", "TPP Translational RBS-Sequestering OFF Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_sam2_rbs_seq", "SAM-II Pseudoknot RBS-Sequestering OFF Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_sam3_rbs_seq", "SAM-III SMK-Box Shine-Dalgarno OFF Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_b12_rbs_seq", "Cobalamin Translational SD-Blocking OFF Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_fmn_rbs_seq", "FMN Translational Initiation-Blocking Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_thf_rbs_seq", "Tetrahydrofolate (THF) RBS-Sequester Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_ni_co_metal", "NiCo Transition-Metal OFF Riboswitch", {"mode": "rbs_sequester"}),
        ("ribosw_off_mn2_yybp", "Manganese yybP-ykoY OFF Translational Switch", {"mode": "rbs_sequester"}),
        ("ribosw_off_sam4_biosyn", "SAM-IV Methionine-Biosynthesis OFF Riboswitch", {"mode": "rbs_sequester"}),
        ("ribosw_off_nad_cofactor", "NAD+-Sensing Tandem-Aptamer OFF Riboswitch", {"mode": "rbs_sequester"}),
        ("ribosw_off_ppgpp_alarm", "ppGpp Stringent-Response OFF Riboswitch", {"mode": "terminator"}),
        ("ribosw_off_rho_dependent", "Rho-Dependent Ligand-Gated OFF Riboswitch", {"mode": "rbs_sequester"}),
    ], ["riboswitch", "OFF state", "terminator hairpin", "RBS sequestration", "aptamer"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000035", "GO:0032774"], "20_riboswitch_off", 1))

    # 21. Ligand-Sensing Riboswitches (ON State) (25 icons)
    items.extend(_mk_group([
        ("ribosw_on_adenine_antit", "Adenine Purine-Activated ON Antiterminator", {"mode": "antiterminator"}),
        ("ribosw_on_glycine_tandem", "Glycine Cooperative Tandem-Aptamer ON Switch", {"mode": "antiterminator"}),
        ("ribosw_on_cdigmp_on", "c-di-GMP Activated Transcriptional ON Switch", {"mode": "antiterminator"}),
        ("ribosw_on_fluoride_detox", "Fluoride-Activated Efflux-Pump ON Riboswitch", {"mode": "antiterminator"}),
        ("ribosw_on_guanidine_on", "Guanidine-Activated Exporter ON Riboswitch", {"mode": "antiterminator"}),
        ("ribosw_on_zmp_on_switch", "ZMP-Activated One-Carbon ON Antiterminator", {"mode": "antiterminator"}),
        ("ribosw_on_sah_hydrolase", "SAH-Activated Methylation-Detox ON Riboswitch", {"mode": "antiterminator"}),
        ("ribosw_on_mn2_efflux_on", "Mn2+-Activated Metal-Efflux ON Antiterminator", {"mode": "antiterminator"}),
        ("ribosw_on_ni_co_export", "NiCo-Activated Heavy-Metal Exporter ON Switch", {"mode": "antiterminator"}),
        ("ribosw_on_t_box_trna", "T-Box Uncharged-tRNA Sensing ON Antiterminator", {"mode": "antiterminator"}),
        ("ribosw_on_ppgpp_activ", "ppGpp-Activated Amino-Acid Biosynthesis ON", {"mode": "antiterminator"}),
        ("ribosw_on_prpp_purine", "PRPP-Activated Purine-Biosynthesis ON Switch", {"mode": "antiterminator"}),
        ("ribosw_on_apo_derepress", "Ligand-Free Apo-State Derepressed ON Fold", {"mode": "antiterminator"}),
        ("ribosw_on_theophylline", "Synthetic Theophylline RBS-Exposing ON Switch", {"mode": "rbs_exposed"}),
        ("ribosw_on_add_adenine_tr", "add Adenine Translational RBS-Open ON Switch", {"mode": "rbs_exposed"}),
        ("ribosw_on_tpp_euk_splice", "Eukaryotic TPP Intron-Splicing ON Riboswitch", {"mode": "rbs_exposed"}),
        ("ribosw_on_tetracycline", "Synthetic Tetracycline Translational ON Switch", {"mode": "rbs_exposed"}),
        ("ribosw_on_neomycin_on", "Neomycin-Inducible Synthetic RBS-Open Switch", {"mode": "rbs_exposed"}),
        ("ribosw_on_thiamine_open", "Apo-TPP Exposed Shine-Dalgarno ON Translation", {"mode": "rbs_exposed"}),
        ("ribosw_on_sam_open_sd", "Apo-SAM Exposed RBS Active Translation State", {"mode": "rbs_exposed"}),
        ("ribosw_on_gln_ii_on", "Glutamine-II Nitrogen-Metabolism ON Riboswitch", {"mode": "rbs_exposed"}),
        ("ribosw_on_preq1_open_rbs", "Apo-PreQ1 Unsequestered RBS ON Conformation", {"mode": "rbs_exposed"}),
        ("ribosw_on_2_aminopurine", "2-Aminopurine Synthetic Translational ON", {"mode": "rbs_exposed"}),
        ("ribosw_on_tandem_and_sw", "Tandem Dual-Metabolite AND-Gate ON Riboswitch", {"mode": "antiterminator"}),
        ("ribosw_on_engineered_mam", "Mammalian Exon-Inclusion Ligand ON Riboswitch", {"mode": "rbs_exposed"}),
    ], ["riboswitch", "ON state", "antiterminator", "RBS exposure", "conformational switch"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000035", "GO:0032774"], "21_riboswitch_on", 2))

    # 22. Toehold Switch Translational Regulators (25 icons)
    items.extend(_mk_group([
        ("toehold_closed_off_rbs", "Toehold Switch Closed OFF RBS-Sequestered Stem", {"state": "closed"}),
        ("toehold_5prime_ss_anchor", "Single-Stranded 5' Toehold Recognition Domain", {"state": "closed"}),
        ("toehold_aug_bulge_lock", "Start-Codon AUG Bulge-Locked Toehold Hairpin", {"state": "closed"}),
        ("toehold_series2_low_leak", "Second-Generation Ultra-Low-Leakage Toehold", {"state": "closed"}),
        ("toehold_viral_ebola_off", "Viral-RNA Sensor Repressed Toehold Hairpin", {"state": "closed"}),
        ("toehold_zika_diag_off", "Zika-Specific Unbound Toehold Switch Sensor", {"state": "closed"}),
        ("toehold_sars_diag_off", "Coronavirus-RNA Unbound Toehold Sensor Stem", {"state": "closed"}),
        ("toehold_antimicrobial_r", "AMR-Gene Detecting Repressed Toehold Switch", {"state": "closed"}),
        ("toehold_mirna_mammalian", "Mammalian eToehold IRES-Gated OFF Switch", {"state": "closed"}),
        ("toehold_repressor_3way", "3-Way Junction Repressor Toehold Switch OFF", {"state": "closed"}),
        ("toehold_trigger_invading", "Trigger-RNA Strand-Displacement Opening State", {"state": "opening"}),
        ("toehold_opened_on_transl", "Trigger-Opened Toehold Switch Active Translation", {"state": "opening"}),
        ("toehold_rbs_aug_exposed", "Linearized Exposed RBS and AUG Translation ON", {"state": "opening"}),
        ("toehold_branch_migration", "Toehold-Mediated RNA Branch-Migration Unwind", {"state": "opening"}),
        ("toehold_snipr_single_nt", "SNIPR Single-Nucleotide Discriminating Toehold", {"state": "opening"}),
        ("toehold_and_2input_gate", "Two-Input Split-Trigger AND Toehold Switch", {"state": "opening"}),
        ("toehold_or_2input_gate", "Two-Input Tandem-Sensor OR Toehold Switch", {"state": "opening"}),
        ("toehold_not_repressor", "Trigger-Inhibited NOT-Gate Toehold Repressor", {"state": "closed"}),
        ("toehold_ribocomputing", "Multi-Input Ribocomputing Gate-RNA Strand", {"state": "opening"}),
        ("toehold_lacz_color_out", "LacZ Colorimetric Reporter Toehold Activation", {"state": "opening"}),
        ("toehold_gfp_fluor_out", "GFP Fluorescent Reporter Toehold Activation", {"state": "opening"}),
        ("toehold_nasba_coupled", "NASBA Isothermal-Amplified Toehold Activation", {"state": "opening"}),
        ("toehold_orthogonal_set", "Orthogonal Multiplexed Toehold Switch Pair", {"state": "opening"}),
        ("toehold_loop_initiated", "Loop-Initiated RNA Activator (LIRA) Toehold", {"state": "opening"}),
        ("toehold_eukaryotic_kozak", "Eukaryotic Kozak-Sequestered eToehold ON", {"state": "opening"}),
    ], ["toehold switch", "riboregulator", "strand displacement", "trigger RNA", "synthetic biology"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0005836", "GO:0006417"], "22_toehold_switch", 3))

    # 23. RNA Pseudoknots & Programmed Ribosomal Frameshifting (25 icons)
    items.extend(_mk_group([
        ("pknot_htype_coaxial", "Canonical H-Type Coaxial RNA Pseudoknot", {"prf": False}),
        ("pknot_stem1_stem2_stack", "Coaxially Stacked Stem-1/Stem-2 Pseudoknot", {"prf": False}),
        ("pknot_major_minor_loops", "Major-Groove L1 / Minor-Groove L2 Pseudoknot", {"prf": False}),
        ("pknot_telomerase_terc", "Telomerase RNA (TERC) Triple-Helix Pseudoknot", {"prf": False}),
        ("pknot_tmrna_trans_tr", "Bacterial tmRNA Four-Pseudoknot Scaffold Fold", {"prf": False}),
        ("pknot_xrna_xrn1_block", "Flaviviral xrRNA Ring-Pseudoknot XRN1 Blocker", {"prf": False}),
        ("pknot_trna_like_tls", "Plant Viral 3' tRNA-Like Structure Pseudoknot", {"prf": False}),
        ("pknot_preq1_minimal", "Minimal Compact PreQ1 Aptamer H-Pseudoknot", {"prf": False}),
        ("pknot_sam2_class_fold", "SAM-II Ligand-Stabilized H-Type Pseudoknot", {"prf": False}),
        ("pknot_triple_base_minor", "A-Minor Base-Triple Stabilized RNA Pseudoknot", {"prf": False}),
        ("pknot_ires_crpv_domain", "CrPV Intergenic IRES Pseudoknot Mimicry", {"prf": False}),
        ("pknot_three_stemmed_cov", "Three-Stemmed Nested Viral RNA Pseudoknot", {"prf": False}),
        ("pknot_prf_minus1_shift", "Programmed -1 Ribosomal Frameshift Pseudoknot", {"prf": True}),
        ("pknot_slippery_heptamer", "Slippery Heptamer XXXYYYZ + Downstream Pseudoknot", {"prf": True}),
        ("pknot_retroviral_gag_pol", "Retroviral gag-pol -1 Frameshift Pseudoknot", {"prf": True}),
        ("pknot_coronavirus_orf1ab", "Coronaviral ORF1a/1b -1 Frameshift Pseudoknot", {"prf": True}),
        ("pknot_ribosome_tension", "Mechanical Ribosome-Stalling Pseudoknot Force", {"prf": True}),
        ("pknot_helicase_resist", "Ribosomal mRNA-Entry Helicase-Resistant Knot", {"prf": True}),
        ("pknot_plus1_frameshift", "Programmed +1 Ribosomal Frameshift Pseudoknot", {"prf": True}),
        ("pknot_stop_readthrough", "Viral Stop-Codon Readthrough 3' Pseudoknot", {"prf": True}),
        ("pknot_small_mol_modulat", "Small-Molecule Frameshift-Modulating Pseudoknot", {"prf": True}),
        ("pknot_aso_frameshift_in", "Antisense-Inhibited -1 PRF Pseudoknot Target", {"prf": True}),
        ("pknot_spacer_7nt_tuned", "Optimal 7-nt Spacer Frameshift Pseudoknot", {"prf": True}),
        ("pknot_kissing_hairpin", "Kissing-Hairpin Tertiary Pseudoknot Bridge", {"prf": False}),
        ("pknot_attenuator_stem", "5'-Attenuator Hairpin Balanced PRF Pseudoknot", {"prf": True}),
    ], ["pseudoknot", "H-type", "ribosomal frameshifting", "-1 PRF", "RNA tertiary structure"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000033", "GO:0006452"], "23_pseudoknot_frameshift", 4))

    # 24. RNA Kissing Loops & RNA Origami Nanostructures (25 icons)
    items.extend(_mk_group([
        ("kissing_180_collinear", "180-Degree Collinear RNA Kissing-Loop Complex", {"mode": "collinear"}),
        ("kissing_hiv_dis_dimer", "Retroviral DIS Palindromic Kissing-Loop Dimer", {"mode": "collinear"}),
        ("kissing_cole1_rna1_rna2", "ColE1 Plasmid Copy-Control RNA I-II Kissing", {"mode": "collinear"}),
        ("kissing_rom_stabilized", "Rop/Rom Protein-Stabilized Kissing-Loop Pair", {"mode": "collinear"}),
        ("kissing_6bp_loop_helix", "6-Base-Pair Intermolecular Kissing Helix", {"mode": "collinear"}),
        ("kissing_tar_aptamer_kl", "TAR-Aptamer Loop-Loop Kissing Inhibitor Pair", {"mode": "collinear"}),
        ("kissing_cotrans_folding", "Co-Transcriptional Internal Kissing-Loop Lock", {"mode": "collinear"}),
        ("kissing_tecto_rna_brick", "TectoRNA Modular Kissing-Loop Assembly Unit", {"mode": "collinear"}),
        ("kissing_120_bent_angle", "120-Degree Bent RNA Kissing-Loop Junction", {"mode": "bent"}),
        ("kissing_bicoid_3utr", "Bicoid 3' UTR Localization Kissing-Loop Dimer", {"mode": "bent"}),
        ("kissing_vs_ribozyme_kl", "Catalytic Loop I-V Bent Kissing-Loop Contact", {"mode": "bent"}),
        ("kissing_riboswitch_tert", "Purine-Riboswitch Apical L2-L3 Kissing Loop", {"mode": "bent"}),
        ("kissing_polygon_corner", "RNA Nanoparticle Corner Kissing-Loop Hinge", {"mode": "bent"}),
        ("kissing_hexamer_prna", "Phi29 pRNA Interlocking Kissing-Loop Ring", {"mode": "bent"}),
        ("kissing_syn_angle_joint", "Synthetic 90/120-Deg Kissing-Loop Nano-Joint", {"mode": "bent"}),
        ("kissing_kink_turn_pair", "Kink-Turn Coupled Bent Kissing-Loop Motif", {"mode": "bent"}),
        ("origami_2helix_dx_tile", "2-Helix Antiparallel RNA Origami DX Tile", {"mode": "origami_tile"}),
        ("origami_cotrans_sheet", "Single-Strand Co-Transcriptional RNA Origami", {"mode": "origami_tile"}),
        ("origami_kissing_scaffold", "Internal Kissing-Loop Locked RNA Origami Tile", {"mode": "origami_tile"}),
        ("origami_enzyme_scaffold", "Metabolic-Enzyme Scaffolding RNA Origami Tile", {"mode": "origami_tile"}),
        ("origami_fret_aptamer", "Dual-Aptamer FRET-Sensor RNA Origami Tile", {"mode": "origami_tile"}),
        ("origami_parano_crossover", "Paranemic-Crossover Double-Helix RNA Tile", {"mode": "origami_tile"}),
        ("origami_sirna_nanotile", "Multivalent siRNA-Presenting RNA Origami Tile", {"mode": "origami_tile"}),
        ("origami_immunomod_tile", "Toll-Like Receptor Agonist RNA Origami Tile", {"mode": "origami_tile"}),
        ("origami_cell_free_fold", "In-Cell Synthesized Stable RNA Origami Tile", {"mode": "origami_tile"}),
    ], ["kissing loop", "RNA origami", "double crossover", "RNA nanotechnology", "tertiary contact"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0000033", "GO:0003723"], "24_kissing_loops", 5))

    # 25. RNA Thermometers & Environmental RNA Sensors (25 icons)
    items.extend(_mk_group([
        ("rnatherm_fouru_cold_off", "FourU RNA Thermometer Low-Temp Closed Hairpin", {"state": "cold"}),
        ("rnatherm_rose_cold_off", "ROSE Heat-Shock RNA Thermometer Closed State", {"state": "cold"}),
        ("rnatherm_prfa_listeria", "Virulence prfA RNA Thermometer 30C Closed", {"state": "cold"}),
        ("rnatherm_rpoh_zipper", "Sigma-32 rpoH Cold-Zippered RNA Thermometer", {"state": "cold"}),
        ("rnatherm_cspa_coldshock", "Cold-Shock cspA Low-Temperature Folded UTR", {"state": "cold"}),
        ("rnatherm_syn_37c_off", "Synthetic 37C-Threshold Repressed Thermometer", {"state": "cold"}),
        ("rnatherm_ph_acid_closed", "Acid-pH Protonated Closed RNA Sensor Hairpin", {"state": "cold"}),
        ("rnatherm_mg2_tight_fold", "High-Mg2+ Stabilized Closed RNA Sensor Stem", {"state": "cold"}),
        ("rnatherm_melting_trans", "Thermal-Zipper Partial Melting Transition", {"state": "melting"}),
        ("rnatherm_fouru_37c_melt", "FourU AGGA-UUUU Base-Pair Thermal Unwinding", {"state": "melting"}),
        ("rnatherm_rose_g_bulge", "ROSE Internal-Bulge Cooperative Thermal Melt", {"state": "melting"}),
        ("rnatherm_tm_inflection", "Midpoint Tm Cooperative Hairpin Unfolding", {"state": "melting"}),
        ("rnatherm_hysteresis_fold", "Refolding-Reversible RNA Thermometer Hysteresis", {"state": "melting"}),
        ("rnatherm_cyanobac_melt", "Cyanobacterial hsp17 Melting RNA Thermometer", {"state": "melting"}),
        ("rnatherm_fever_trigger", "Fever-Triggered 40C Therapeutic RNA Sensor", {"state": "melting"}),
        ("rnatherm_hyperthermia", "Focused-Ultrasound Thermal-Switch RNA Sensor", {"state": "melting"}),
        ("rnatherm_melted_hot_on", "High-Temperature Melted RNA Thermometer ON", {"state": "hot"}),
        ("rnatherm_rbs_exposed_42", "42C Heat-Shock Exposed Shine-Dalgarno RBS ON", {"state": "hot"}),
        ("rnatherm_prfa_37c_host", "Host-Body-Temp 37C Activated prfA Sensor ON", {"state": "hot"}),
        ("rnatherm_syn_biosafety", "Temperature-Gated Biocontainment RNA Switch ON", {"state": "hot"}),
        ("rnatherm_bandpass_temp", "Dual-Hairpin Temperature Band-Pass RNA Sensor", {"state": "hot"}),
        ("rnatherm_cold_activated", "Inverted Cold-Activated RNA Thermometer ON", {"state": "hot"}),
        ("rnatherm_cellfree_heat", "Cell-Free Thermal-Inducible Expression Switch", {"state": "hot"}),
        ("rnatherm_osmolarity_on", "Salt/Osmolarity-Unwound RNA Regulatory Sensor", {"state": "hot"}),
        ("rnatherm_ph_alkaline_on", "Alkaline-pH Unfolded Translational RNA Sensor", {"state": "hot"}),
    ], ["RNA thermometer", "FourU", "ROSE element", "thermal melting", "RBS"], "dna-rna-crispr", "Structural RNA, Ribozymes & Riboswitches", ["SO:0005836", "GO:0009408"], "25_rna_thermometer", 0))

    # 26. Spliceosome snRNP Assembly (25 icons)
    items.extend(_mk_group([
        ("splice_complex_e_u1", "Spliceosome Complex E: U1 snRNP at 5' Splice Site", {"stage": "E"}),
        ("splice_u1_5ss_duplex", "U1 snRNA Base-Pairing to 5' GU Splice Donor", {"stage": "E"}),
        ("splice_u2af_ppt_3ss", "U2AF65/U2AF35 Polypyrimidine-Tract Recognition", {"stage": "E"}),
        ("splice_sf1_branchpoint", "SF1 Branchpoint-Sequence Recognition Complex E", {"stage": "E"}),
        ("splice_sr_protein_ese", "SR-Protein ESE-Assisted U1 snRNP Recruitment", {"stage": "E"}),
        ("splice_complex_a_u2", "Spliceosome Complex A (Prespliceosome U1+U2)", {"stage": "A"}),
        ("splice_u2_branch_bulge", "U2 snRNA Bulged Branchpoint-Adenosine Duplex", {"stage": "A"}),
        ("splice_sf3b1_branch", "SF3B1 HEAT-Repeat Branchpoint Clamping Complex", {"stage": "A"}),
        ("splice_prp5_atpase_a", "DDX46/Prp5 ATP-Dependent Complex A Proofread", {"stage": "A"}),
        ("splice_exon_definition", "Cross-Exon U1-U2 Exon-Definition Assembly", {"stage": "A"}),
        ("splice_complex_b_tri", "Spliceosome Complex B: U4/U6-U5 Tri-snRNP Dock", {"stage": "B"}),
        ("splice_prp8_central_hub", "Prp8 Scaffolded Tri-snRNP Active-Site Assembly", {"stage": "B"}),
        ("splice_brr2_u4_unwind", "Brr2 Helicase Unwinding U4/U6 Duplex Activation", {"stage": "B"}),
        ("splice_bact_activated", "Bact Activated Spliceosome Post-U1/U4 Release", {"stage": "B"}),
        ("splice_u2_u6_catalytic", "U2/U6 snRNA Catalytic Metal-Ion Active Center", {"stage": "B"}),
        ("splice_ntc_nineteen", "Prp19 Nineteen Complex (NTC) Stabilization", {"stage": "B"}),
        ("splice_bstar_step1_cut", "Catalytic B* Spliceosome First-Step Branching", {"stage": "C"}),
        ("splice_complex_c_step1", "Complex C Post-Branching Lariat Intermediate", {"stage": "C"}),
        ("splice_cstar_exon_lig", "Catalytic C* Spliceosome Second-Step Ligation", {"stage": "C"}),
        ("splice_u5_loop1_align", "U5 snRNA Loop-1 Aligning 5' and 3' Exon Ends", {"stage": "C"}),
        ("splice_prp16_proofread", "Prp16 DEAH-Box Branching Kinetic Proofreading", {"stage": "C"}),
        ("splice_prp22_mrna_rel", "Prp22 Helicase Spliced-mRNA Release Complex", {"stage": "C"}),
        ("splice_minor_u12_atac", "Minor U12-Type (U11/U12/U4atac/U6atac) Spliceosome", {"stage": "B"}),
        ("splice_modulator_sm", "Small-Molecule U1-5'SS Bulge-Repair Modulator", {"stage": "E"}),
        ("splice_pladienolide_sf3", "SF3B1 Branchpoint-Targeting Splicing Inhibitor", {"stage": "A"}),
    ], ["spliceosome", "snRNP", "U1", "U2", "tri-snRNP", "pre-mRNA splicing"], "organelles", "RNA Processing & Epitranscriptomics", ["GO:0005681", "GO:0000398"], "26_spliceosome_snrnp", 1))

    # 27. Intron Lariat Excision & Exon-Exon Ligation (25 icons)
    items.extend(_mk_group([
        ("lariat_excised_2_5_bond", "Excised Intron 2'-5' Phosphodiester Lariat Loop", {"mode": "lariat"}),
        ("lariat_exon_ligated_ejc", "Ligated Mature Exons with Upstream EJC Trimer", {"mode": "lariat"}),
        ("lariat_branchpoint_a", "Branchpoint Adenosine 2'-5'/3'-5' Tri-Linkage", {"mode": "lariat"}),
        ("lariat_3prime_tail_cut", "Lariat Dangling 3'-Tail Polypyrimidine Segment", {"mode": "lariat"}),
        ("lariat_ils_complex_rel", "Intron-Lariat Spliceosome (ILS) Post-Splicing", {"mode": "lariat"}),
        ("lariat_prp43_disassem", "Prp43-Ntr1 Disassembly of Intron-Lariat Complex", {"mode": "lariat"}),
        ("lariat_ejc_eif4a3_core", "EJC eIF4A3-MAGOH-Y14 Upstream Junction Clamp", {"mode": "lariat"}),
        ("lariat_nuclear_export_m", "Splicing-Coupled EJC-TREX Export Licensing", {"mode": "lariat"}),
        ("lariat_circ_intron_ci", "Stable Circular Intronic ciRNA Escaping Decay", {"mode": "lariat"}),
        ("lariat_mirtron_hairpin", "Splice-Derived Mirtron Intron Lariat Precursor", {"mode": "lariat"}),
        ("lariat_sno_host_intron", "Intron-Encoded snoRNA Processed from Lariat", {"mode": "lariat"}),
        ("lariat_recursive_splice", "Recursive Zero-Length-Exon Intron Lariat Steps", {"mode": "lariat"}),
        ("lariat_backsplice_circ", "Lariat-Driven Exon-Skipping circRNA Biogenesis", {"mode": "lariat"}),
        ("lariat_cassette_excise", "Cassette-Exon Alternative Splicing Excision", {"mode": "lariat"}),
        ("lariat_dbr1_debranching", "DBR1 2'-5' Lariat Debranching Enzyme Cleavage", {"mode": "debranch"}),
        ("lariat_linearized_decay", "Debranched Linear Intron Exonuclease Turnover", {"mode": "debranch"}),
        ("lariat_tdp43_sponge", "Accumulated Debranch-Deficient Lariat Decoy", {"mode": "debranch"}),
        ("lariat_minor_intron_cut", "U12-Dependent Minor-Intron Lariat Excision", {"mode": "lariat"}),
        ("lariat_trans_splicing", "Intermolecular Trans-Splicing Y-Branched Intron", {"mode": "debranch"}),
        ("lariat_cryptic_bp_shift", "SF3B1-Mutant Cryptic Branchpoint Lariat Shift", {"mode": "lariat"}),
        ("lariat_group2_ribozyme", "Self-Splicing Group II Intron Lariat Release", {"mode": "lariat"}),
        ("lariat_ejc_nmd_trigger", "Downstream EJC-Retained NMD Surveillance Mark", {"mode": "lariat"}),
        ("lariat_dbr1_metal_core", "DBR1 Binuclear Metal-Center 2'-5' Hydrolysis", {"mode": "debranch"}),
        ("lariat_exon_junction_sq", "Canonical Exon-Exon Suture Junction Sequence", {"mode": "lariat"}),
        ("lariat_intron_turnover", "Nuclear Intron-Lariat Clearance Pathway", {"mode": "debranch"}),
    ], ["intron lariat", "2'-5' branchpoint", "EJC", "DBR1", "exon ligation"], "dna-rna-crispr", "RNA Processing & Epitranscriptomics", ["SO:0000188", "GO:0000398"], "27_intron_lariat", 2))

    # 28. m6A Epitranscriptomic Writer / Reader / Eraser Complexes (25 icons)
    items.extend(_mk_group([
        ("m6a_writer_mettl3_14", "METTL3-METTL14-WTAP m6A Methyltransferase Writer", {"role": "writer"}),
        ("m6a_writer_macom_virma", "MACOM (VIRMA-ZC3H13-RBM15) 3'-UTR m6A Writer", {"role": "writer"}),
        ("m6a_writer_drach_motif", "DRACH-Consensus Adenosine m6A Deposition", {"role": "writer"}),
        ("m6a_writer_mettl16_u6", "METTL16 Hairpin-Specific MAT2A/U6 m6A Writer", {"role": "writer"}),
        ("m6a_writer_pcif1_m6am", "PCIF1 Cap-Adjacent m6Am Methyltransferase", {"role": "writer"}),
        ("m6a_writer_nsun2_m5c", "NSUN2 5-Methylcytosine (m5C) Epitranscriptomic", {"role": "writer"}),
        ("m6a_writer_nat10_ac4c", "NAT10 N4-Acetylcytidine (ac4C) mRNA Writer", {"role": "writer"}),
        ("m6a_writer_pus7_psi", "PUS7 Pseudouridine Synthase mRNA Modification", {"role": "writer"}),
        ("m6a_writer_mettl3_inhib", "Small-Molecule STM2457 METTL3 Writer Complex", {"role": "writer"}),
        ("m6a_reader_ythdf1_tran", "YTHDF1 Aromatic-Cage m6A Translation Reader", {"role": "reader"}),
        ("m6a_reader_ythdf2_dec", "YTHDF2 m6A-Dependent CCR4-NOT Decay Reader", {"role": "reader"}),
        ("m6a_reader_ythdf3_coop", "YTHDF3 Cooperative Cytoplasmic m6A Reader", {"role": "reader"}),
        ("m6a_reader_ythdc1_spl", "Nuclear YTHDC1 m6A Splicing & Export Reader", {"role": "reader"}),
        ("m6a_reader_ythdc2_hel", "YTHDC2 RNA-Helicase Meiotic m6A Reader", {"role": "reader"}),
        ("m6a_reader_igf2bp123", "IGF2BP1/2/3 KH-Domain m6A Stabilizing Reader", {"role": "reader"}),
        ("m6a_reader_hnrnpa2b1", "hnRNP-A2/B1 m6A-Switch Accessibility Reader", {"role": "reader"}),
        ("m6a_reader_hnrnpc_sw", "hnRNP-C m6A-Unwound Structural Switch Reader", {"role": "reader"}),
        ("m6a_reader_eif3_capind", "eIF3 5'-UTR m6A Cap-Independent Reader", {"role": "reader"}),
        ("m6a_eraser_fto_demeth", "FTO Fe(II)/aKG-Dependent m6A/m6Am Eraser", {"role": "eraser"}),
        ("m6a_eraser_alkbh5_nuc", "Nuclear ALKBH5 Specific m6A Demethylase Eraser", {"role": "eraser"}),
        ("m6a_eraser_hm6a_interm", "N6-Hydroxymethyladenosine Oxidative Intermediate", {"role": "eraser"}),
        ("m6a_eraser_f6a_formyl", "N6-Formyladenosine Demethylation Intermediate", {"role": "eraser"}),
        ("m6a_eraser_2hg_inhib", "Oncometabolite 2-HG Inhibited m6A Eraser", {"role": "eraser"}),
        ("m6a_eraser_alkbh3_m1a", "ALKBH3 N1-Methyladenosine (m1A) RNA Eraser", {"role": "eraser"}),
        ("m6a_eraser_hypoxia_alk", "Hypoxia-Induced ALKBH5 m6A Demethylation", {"role": "eraser"}),
    ], ["m6A", "epitranscriptomics", "METTL3", "YTHDF", "FTO", "ALKBH5"], "proteins-molecules", "RNA Processing & Epitranscriptomics", ["CHEBI:16714", "GO:0080009"], "28_m6a_epitranscriptome", 3))

    # 29. RNA Surveillance, Exosome Decay & Stress Granules (25 icons)
    items.extend(_mk_group([
        ("decay_exosome_9sub_core", "9-Subunit Ring RNA Exosome Core + DIS3", {"mode": "exosome"}),
        ("decay_exosome_nuclear", "Nuclear Exosome + RRP6 (EXOSC10) 3'-5' Decay", {"mode": "exosome"}),
        ("decay_exosome_ski_cyto", "Cytoplasmic Ski-Complex Coupled RNA Exosome", {"mode": "exosome"}),
        ("decay_exosome_tramp", "TRAMP Polyadenylation-Assisted Nuclear Exosome", {"mode": "exosome"}),
        ("decay_exosome_next_cplx", "NEXT Complex Short-ncRNA Exosome Threading", {"mode": "exosome"}),
        ("decay_exosome_paxt_poly", "PAXT Polyadenylated Nuclear Exosome Decay", {"mode": "exosome"}),
        ("decay_exosome_mtr4_hel", "MTR4 Helicase Unwinding RNA into Exosome", {"mode": "exosome"}),
        ("decay_exosome_dis3l2", "DIS3L2 Uridylated-Tail Independent Exonuclease", {"mode": "exosome"}),
        ("decay_exosome_rrna_trim", "Exosome 5.8S Pre-rRNA 3'-End Maturation", {"mode": "exosome"}),
        ("decay_xrn1_5to3_cyto", "XRN1 Processive 5'-to-3' Cytoplasmic Exonuclease", {"mode": "xrn1"}),
        ("decay_xrn2_torpedo", "Nuclear XRN2 Torpedo Transcription Termination", {"mode": "xrn1"}),
        ("decay_xrn1_xrna_stall", "Viral xrRNA Knot Stalling XRN1 5'-3' Decay", {"mode": "xrn1"}),
        ("decay_nmd_smg6_endo", "NMD UPF1-SMG6 Endonucleolytic PTC Cleavage", {"mode": "xrn1"}),
        ("decay_nmd_smg5_7_dead", "NMD SMG5-SMG7 Recruited Decapping & XRN1", {"mode": "xrn1"}),
        ("decay_are_ttp_decay", "AU-Rich Element (ARE) TTP-Mediated mRNA Decay", {"mode": "xrn1"}),
        ("decay_ire1_ridd_cleave", "ER-Stress IRE1 RIDD Endonucleolytic RNA Decay", {"mode": "xrn1"}),
        ("decay_rnase_l_antiviral", "2-5A Activated Antiviral RNase L Cleavage", {"mode": "xrn1"}),
        ("granule_stress_g3bp1", "G3BP1-Nucleated Phase-Separated Stress Granule", {"mode": "stress_granule"}),
        ("granule_pbody_dcp_xrn1", "Processing Body (P-Body) mRNA Storage & Decay", {"mode": "stress_granule"}),
        ("granule_tia1_prion_llps", "TIA1 Low-Complexity Domain Stress Granule", {"mode": "stress_granule"}),
        ("granule_m6a_ythdf_llps", "Multivalent m6A-YTHDF Phase-Separated Droplet", {"mode": "stress_granule"}),
        ("granule_neuronal_mrnp", "Neuronal Dendritic Transport RNP Condensate", {"mode": "stress_granule"}),
        ("granule_paraspeckle_ne", "Nuclear NEAT1-NONO-SFPQ Paraspeckle Droplet", {"mode": "stress_granule"}),
        ("granule_cajal_body_snr", "Nuclear Cajal Body snRNP Maturation Condensate", {"mode": "stress_granule"}),
        ("granule_germ_nuage_pi", "Germline P-Granule / Nuage piRNA Condensate", {"mode": "stress_granule"}),
    ], ["RNA exosome", "XRN1", "NMD", "stress granule", "P-body", "RNA decay"], "organelles", "RNA Processing & Epitranscriptomics", ["GO:0000178", "GO:0010494"], "29_rna_decay_surveillance", 4))

    # 30. Nuclear Pore mRNA Export & Zipcode Trafficking (25 icons)
    items.extend(_mk_group([
        ("export_npc_nxf1_nxt1", "NXF1-NXT1 Bulk mRNP Nuclear Pore Export", {"mode": "npc"}),
        ("export_trex_alyref_load", "TREX (THO-ALYREF-UAP56) Co-Transcriptional Load", {"mode": "npc"}),
        ("export_dbp5_gle1_remod", "Cytoplasmic DBP5-Gle1-IP6 Directional Release", {"mode": "npc"}),
        ("export_crm1_xpo1_rre", "CRM1/XPO1 Rev-RRE Unspliced Viral RNA Export", {"mode": "npc"}),
        ("export_exportin5_premi", "Exportin-5 RanGTP Pre-miRNA Hairpin Export", {"mode": "npc"}),
        ("export_exportin_t_trna", "Exportin-t Mature tRNA Nuclear Pore Export", {"mode": "npc"}),
        ("export_phax_snrna_crm1", "PHAX-CBC-CRM1 Spliceosomal snRNA Export", {"mode": "npc"}),
        ("export_npc_fg_nup_mesh", "NPC FG-Nucleoporin Hydrogel Selectivity Mesh", {"mode": "npc"}),
        ("export_nuclear_basket", "TPR/Mlp Nuclear Basket mRNP Quality-Control", {"mode": "npc"}),
        ("export_gene_gating_npc", "Transcription-Coupled NPC Gene-Gating Export", {"mode": "npc"}),
        ("export_circrna_uap56", "Length-Dependent UAP56/URH49 circRNA Export", {"mode": "npc"}),
        ("export_ganp_trex2_dock", "TREX-2 / GANP Nuclear-Basket mRNP Docking", {"mode": "npc"}),
        ("export_nuclear_retention", "Intron-Retained Nuclear Basket Export Block", {"mode": "npc"}),
        ("traffic_zipcode_zbp1", "Beta-Actin 3'-UTR Zipcode ZBP1/IGF2BP1 Motor", {"mode": "zipcode"}),
        ("traffic_kinesin_axonal", "Kinesin-1 Plus-End Axonal mRNP Trafficking", {"mode": "zipcode"}),
        ("traffic_dynein_bicd2", "Dynein-BicD2 Minus-End mRNP RNA Transport", {"mode": "zipcode"}),
        ("traffic_hitchhike_endo", "Early-Endosome Hitchhiking mRNP Long Transport", {"mode": "zipcode"}),
        ("traffic_lyso_annexin", "Lysosome-Tethered Annexin-A11 Axonal mRNA", {"mode": "zipcode"}),
        ("traffic_fmrp_dendrite", "FMRP-Kinesin Dendritic Spine mRNP Delivery", {"mode": "zipcode"}),
        ("traffic_she2_she3_myo", "Myosin-V She2-She3 Bud-Tip ASH1 mRNA Transport", {"mode": "zipcode"}),
        ("traffic_staufen_dsrna", "Staufen dsRNA-Binding Localized mRNP Motor", {"mode": "zipcode"}),
        ("traffic_mitochondrial", "Outer-Mitochondrial Surface Localized mRNP", {"mode": "zipcode"}),
        ("traffic_er_p180_anchor", "ER-Surface Secreted-Protein mRNA Anchoring", {"mode": "zipcode"}),
        ("traffic_apical_epith", "Apical-Basolateral Polarized Epithelial mRNA", {"mode": "zipcode"}),
        ("traffic_synapse_local", "Activity-Dependent Local Synaptic Translation", {"mode": "zipcode"}),
    ], ["nuclear export", "NPC", "NXF1", "zipcode RNA", "mRNP trafficking"], "receptors-membranes", "RNA Processing & Epitranscriptomics", ["GO:0006406", "GO:0051028"], "30_nuclear_export_trafficking", 5))

    # 31. Synthetic Genetic Toggle Switches (25 icons)
    items.extend(_mk_group([
        ("toggle_gardner_laci_tet", "Gardner-Collins LacI-TetR Bistable Toggle", {"mode": "bistable"}),
        ("toggle_state_a_active", "Bistable Genetic Toggle Switch: State A ON", {"mode": "bistable"}),
        ("toggle_state_b_active", "Bistable Genetic Toggle Switch: State B ON", {"mode": "bistable"}),
        ("toggle_iptg_atc_induce", "IPTG/aTc Dual-Inducer Flip-Flop Toggle Switch", {"mode": "bistable"}),
        ("toggle_thermal_ci_switch", "Heat-Inducible Lambda-cI/Cro Genetic Toggle", {"mode": "bistable"}),
        ("toggle_crispri_dcas9", "CRISPRi dCas9-sgRNA Mutual-Repression Toggle", {"mode": "bistable"}),
        ("toggle_mammalian_krab", "Mammalian KRAB-Repressor Epigenetic Toggle", {"mode": "bistable"}),
        ("toggle_rna_l7ae_posttr", "Post-Transcriptional L7Ae/MS2 RNA Toggle", {"mode": "bistable"}),
        ("toggle_hysteresis_mem", "Hysteretic Cellular-Memory Toggle Switch", {"mode": "bistable"}),
        ("toggle_kill_switch_bio", "Dual-Repressor Biocontainment Kill Toggle", {"mode": "bistable"}),
        ("toggle_quorum_coupled", "Quorum-Sensing Synchronized Population Toggle", {"mode": "bistable"}),
        ("toggle_protein_degron", "Protease/Degron-Accelerated Rapid Toggle", {"mode": "bistable"}),
        ("toggle_asymmetric_bias", "Asymmetric-Threshold Tunable Toggle Switch", {"mode": "bistable"}),
        ("toggle_plasmid_circular", "Circular Plasmid-Encoded Mutual Toggle Switch", {"mode": "plasmid"}),
        ("toggle_epigenetic_meth", "DNA-Methylation Locked Bistable Plasmid Toggle", {"mode": "plasmid"}),
        ("toggle_auto_positive_fb", "Self-Activating Reinforced Bistable Toggle", {"mode": "plasmid"}),
        ("toggle_optogenetic_flip", "Light-Flippable Optogenetic Bistable Toggle", {"mode": "plasmid"}),
        ("toggle_metabolic_valve", "Dynamic Metabolic-Flux Rerouting Toggle Valve", {"mode": "plasmid"}),
        ("toggle_gut_microbiome", "Inflammation-Recording Probiotic Memory Toggle", {"mode": "plasmid"}),
        ("toggle_tristable_3node", "Tristable Three-Attractor Genetic Switch", {"mode": "plasmid"}),
        ("toggle_sr_latch_memory", "Set-Reset (SR) Latch Synthetic Genetic Memory", {"mode": "bistable"}),
        ("toggle_d_flipflop_clk", "Clocked Genetic D-Flip-Flop State Register", {"mode": "bistable"}),
        ("toggle_noisy_stochastic", "Stochastic Noise-Induced State-Switching Toggle", {"mode": "plasmid"}),
        ("toggle_tcell_exhaustion", "CAR-T Reversible ON/OFF Safety Toggle Switch", {"mode": "bistable"}),
        ("toggle_cellfree_bistab", "Cell-Free Continuous-Flow Bistable Toggle", {"mode": "plasmid"}),
    ], ["genetic toggle switch", "bistability", "mutual repression", "synthetic biology", "memory"], "signaling-arrows", "Synthetic Biology Circuits & Logic Gates", ["SBO:0000169", "GO:0006355"], "31_toggle_switch", 0))

    # 32. Repressilator & Synthetic Genetic Oscillators (25 icons)
    items.extend(_mk_group([
        ("osc_repressilator_3node", "Elowitz-Leibler 3-Node Cyclic Repressilator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_repressilator_laci", "LacI-TetR-cI Three-Repressor Ring Oscillator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_repressilator_sync", "Low-Noise Sponge-Stabilized Repressilator 2.0", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_crispri_3sgrna_ring", "CRISPRi 3-sgRNA dCas9 Cyclic Repressilator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_cellfree_repress", "Cell-Free TX-TL Microfluidic Repressilator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_pentacyclic_5node", "5-Node Odd-Ring Pentacyclic Repressilator", {"mode": "repressilator", "n_nodes": 5}),
        ("osc_5node_long_period", "Extended-Period 5-Repressor Genetic Clock", {"mode": "repressilator", "n_nodes": 5}),
        ("osc_rna_only_star_ring", "RNA-Only 3-Stage Cyclic Riboregulator Clock", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_protease_degron_clk", "Protease-Coupled Fast-Period Repressilator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_circadian_mimic_24h", "24-Hour Circadian-Period Synthetic Ring Clock", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_dual_feedback_hasty", "Dual-Feedback Activator-Repressor Oscillator", {"mode": "dual_feedback"}),
        ("osc_metabolator_flux", "Metabolator Glycolytic-Flux Genetic Oscillator", {"mode": "dual_feedback"}),
        ("osc_quorum_synchronized", "AHL Quorum-Coupled Synchronized Oscillator", {"mode": "dual_feedback"}),
        ("osc_predator_prey_pop", "Two-Strain Predator-Prey Population Oscillator", {"mode": "dual_feedback"}),
        ("osc_mammalian_ttfl", "Mammalian Transcription-Translation Oscillator", {"mode": "dual_feedback"}),
        ("osc_relaxation_sawtooth", "Fast-Positive / Slow-Negative Relaxation Clock", {"mode": "dual_feedback"}),
        ("osc_goodwin_delayed_neg", "Goodwin Delayed Negative-Feedback Oscillator", {"mode": "dual_feedback"}),
        ("osc_turing_pattern_wave", "Coupled Oscillator Spatial Traveling-Wave Ring", {"mode": "repressilator", "n_nodes": 5}),
        ("osc_drug_release_pulse", "Synchronized Lysis-Cycle Pulsatile Drug Clock", {"mode": "dual_feedback"}),
        ("osc_tunable_frequency", "Inducer-Tunable Frequency Genetic Oscillator", {"mode": "dual_feedback"}),
        ("osc_entrained_light_clk", "Optogenetically Entrained Phase-Locked Clock", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_damped_ring_decay", "Underdamped Transient Ring-Oscillator Trace", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_limit_cycle_sust", "Sustained Limit-Cycle Periodic Genetic Clock", {"mode": "dual_feedback"}),
        ("osc_posttrans_phospho", "Post-Translational KaiABC-Inspired Oscillator", {"mode": "repressilator", "n_nodes": 3}),
        ("osc_5node_crispri_clk", "5-Node Orthogonal CRISPRi Ring Oscillator", {"mode": "repressilator", "n_nodes": 5}),
    ], ["repressilator", "genetic oscillator", "synthetic clock", "cyclic repression", "waveform"], "signaling-arrows", "Synthetic Biology Circuits & Logic Gates", ["SBO:0000169", "GO:0048511"], "32_repressilator_oscillator", 1))

    # 33. Synthetic Transcriptional AND / OR Logic Gates (25 icons)
    items.extend(_mk_group([
        ("gate_and_2input_tf", "Two-Input Transcriptional AND Logic Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_split_t7_rnap", "Split-T7 RNA Polymerase Transcriptional AND", {"gate": "AND", "n_in": 2}),
        ("gate_and_hrpr_hrps", "HrpR/HrpS Sigma-54 Cooperative AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_split_intein", "Split-Intein Trans-Spliced Protein AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_amber_trna", "Suppressor-tRNA + Transcriptional AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_synnotch_car", "Dual-Antigen SynNotch-CAR T-Cell AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_tumor_microenv", "Hypoxia + Acidosis Tumor-Selective AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_3input_coincid", "Three-Input Coincidence Detector AND Gate", {"gate": "AND", "n_in": 3}),
        ("gate_and_3in_car_logic", "Triple-Antigen Precision-Oncology AND Gate", {"gate": "AND", "n_in": 3}),
        ("gate_and_split_dcas9", "Split-dCas9-VPR Inducible Activation AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_riboswitch_tf", "Promoter + Riboswitch Layered Hybrid AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_and_toehold_split", "Split-Trigger RNA Toehold Translational AND", {"gate": "AND", "n_in": 2}),
        ("gate_and_recombinase_2", "Dual-Integrase Permanent Memory AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_or_2input_tandem", "Two-Input Tandem-Promoter Transcriptional OR", {"gate": "OR", "n_in": 2}),
        ("gate_or_dual_car_esc", "Dual-Antigen Antigen-Escape-Proof CAR OR Gate", {"gate": "OR", "n_in": 2}),
        ("gate_or_2input_rbs", "Bicistronic Dual-Sensor Transcriptional OR Gate", {"gate": "OR", "n_in": 2}),
        ("gate_or_3input_multi", "Three-Input Broad-Spectrum Biosensor OR Gate", {"gate": "OR", "n_in": 3}),
        ("gate_or_riboregulator", "Dual-Hairpin Parallel Riboregulator OR Gate", {"gate": "OR", "n_in": 2}),
        ("gate_or_sgrna_crispr", "Multiplex Dual-sgRNA CRISPRa Activation OR", {"gate": "OR", "n_in": 2}),
        ("gate_or_quorum_detect", "Multi-Species Quorum-Sensing Signal OR Gate", {"gate": "OR", "n_in": 2}),
        ("gate_or_metabolic_ind", "Dual-Carbon-Source Metabolic Sensor OR Gate", {"gate": "OR", "n_in": 2}),
        ("gate_or_3in_stress_det", "Triple-Stress Biomarker Diagnostic OR Gate", {"gate": "OR", "n_in": 3}),
        ("gate_and_3in_biocontain", "Triple-Auxotrophy Biocontainment AND Gate", {"gate": "AND", "n_in": 3}),
        ("gate_and_cellfree_dx", "Cell-Free Two-Biomarker Diagnostic AND Gate", {"gate": "AND", "n_in": 2}),
        ("gate_or_cellfree_panel", "Cell-Free Pan-Pathogen Diagnostic OR Gate", {"gate": "OR", "n_in": 2}),
    ], ["AND gate", "OR gate", "transcriptional logic", "synthetic biology", "SBOL"], "signaling-arrows", "Synthetic Biology Circuits & Logic Gates", ["SBO:0000170", "GO:0006355"], "33_logic_and_or", 2))

    # 34. Synthetic Transcriptional NOT / NOR / NAND / XOR Gates (25 icons)
    items.extend(_mk_group([
        ("gate_not_inverter_tf", "Transcriptional Repressor NOT Inverter Gate", {"gate": "NOT"}),
        ("gate_not_crispri_dcas9", "CRISPRi dCas9-sgRNA Transcriptional NOT Gate", {"gate": "NOT"}),
        ("gate_not_tetr_hill", "High-Hill-Coefficient TetR Signal Inverter", {"gate": "NOT"}),
        ("gate_not_car_inhib_i", "Inhibitory iCAR Healthy-Tissue NOT Gate", {"gate": "NOT"}),
        ("gate_not_mirna_classifier", "miRNA-Sensor Cancer-Cell Classifier NOT Gate", {"gate": "NOT"}),
        ("gate_not_srna_antisense", "Small-RNA Antisense Translational NOT Gate", {"gate": "NOT"}),
        ("gate_nor_cello_tandem", "Cello Tandem-Promoter Universal NOR Gate", {"gate": "NOR"}),
        ("gate_nor_crispri_2in", "Dual-sgRNA CRISPRi Universal NOR Logic Gate", {"gate": "NOR"}),
        ("gate_nor_laci_tetr", "LacI + TetR Repressible Promoter NOR Gate", {"gate": "NOR"}),
        ("gate_nor_mammalian_krab", "Mammalian Dual-KRAB Transcriptional NOR Gate", {"gate": "NOR"}),
        ("gate_nor_universal_comp", "Functionally Complete Multi-Layer NOR Logic", {"gate": "NOR"}),
        ("gate_nor_cellfree_tx", "Cell-Free TX-TL Repressor NOR Logic Gate", {"gate": "NOR"}),
        ("gate_nand_2input_univ", "Two-Input Universal Transcriptional NAND Gate", {"gate": "NAND"}),
        ("gate_nand_recombinase", "Integrase-Encoded DNA Memory NAND Logic Gate", {"gate": "NAND"}),
        ("gate_nand_split_repress", "Split-Repressor Cooperative NAND Logic Gate", {"gate": "NAND"}),
        ("gate_nand_kill_safety", "Dual-Signal Survival-Gated Safety NAND Gate", {"gate": "NAND"}),
        ("gate_nand_toehold_rna", "RNA-Strand-Displacement Toehold NAND Gate", {"gate": "NAND"}),
        ("gate_xor_2input_diff", "Two-Input Exclusive-OR (XOR) Genetic Gate", {"gate": "XOR"}),
        ("gate_xor_edge_detector", "Spatial Boundary-Detecting Genetic XOR Gate", {"gate": "XOR"}),
        ("gate_xor_half_adder", "Cellular Half-Adder Sum-Bit Genetic XOR Gate", {"gate": "XOR"}),
        ("gate_xor_crispri_layer", "Layered CRISPRi-NOR Built Genetic XOR Gate", {"gate": "XOR"}),
        ("gate_xnor_equivalence", "Two-Input Signal-Equality XNOR Genetic Gate", {"gate": "XNOR"}),
        ("gate_xnor_conc_match", "Matched-Input Concentration Comparator XNOR", {"gate": "XNOR"}),
        ("gate_not_protease_deg", "TEV-Protease Degron Post-Translational NOT", {"gate": "NOT"}),
        ("gate_nor_orthogonal_set", "Orthogonal PhlF/SrpR Cello NOR Gate Module", {"gate": "NOR"}),
    ], ["NOT gate", "NOR gate", "NAND gate", "XOR gate", "Cello", "CRISPRi"], "signaling-arrows", "Synthetic Biology Circuits & Logic Gates", ["SBO:0000169", "GO:0006355"], "34_logic_not_nor", 3))

    # 35. Feed-Forward Loops (C1/I1-FFL) & Autoregulation (25 icons)
    items.extend(_mk_group([
        ("motif_i1_ffl_pulse_gen", "Incoherent Type-1 FFL (I1-FFL) Pulse Generator", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_foldchange", "I1-FFL Weber-Law Fold-Change Detector Motif", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_bandpass", "I1-FFL Concentration Band-Pass Filter Circuit", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_dosage_cmp", "Copy-Number Dosage-Compensated I1-FFL Circuit", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_mirna_buf", "miRNA-Mediated Noise-Buffering I1-FFL Motif", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_stripe_pat", "Synthetic Morphogen Stripe-Forming I1-FFL", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_adapt_perf", "Perfect Adaptation Transient-Response I1-FFL", {"mode": "i1_ffl"}),
        ("motif_i1_ffl_response_t", "Response-Time Accelerating I1-FFL Network", {"mode": "i1_ffl"}),
        ("motif_c1_ffl_sign_delay", "Coherent Type-1 FFL (C1-FFL) Sign-Sensitive Delay", {"mode": "c1_ffl"}),
        ("motif_c1_ffl_persist", "C1-FFL Noise-Rejecting Persistence Detector", {"mode": "c1_ffl"}),
        ("motif_c1_ffl_and_gate", "C1-FFL AND-Gated On-Delay Filter Circuit", {"mode": "c1_ffl"}),
        ("motif_c1_ffl_or_gate", "C1-FFL OR-Gated Off-Delay Memory Filter", {"mode": "c1_ffl"}),
        ("motif_c1_ffl_arabinose", "Canonical AraC-CRP Coherent Type-1 FFL Motif", {"mode": "c1_ffl"}),
        ("motif_c1_ffl_differen", "Sequential Developmental-Commitment C1-FFL", {"mode": "c1_ffl"}),
        ("motif_c2_ffl_double_neg", "Coherent Type-2 FFL Double-Repression Motif", {"mode": "c2_ffl"}),
        ("motif_c2_ffl_release", "C2-FFL Delayed Derepression Genetic Motif", {"mode": "c2_ffl"}),
        ("motif_nar_fast_rise", "Negative Autoregulation (NAR) Fast-Response Loop", {"mode": "nar"}),
        ("motif_nar_noise_reduce", "Negative Autoregulation Stochastic Noise Filter", {"mode": "nar"}),
        ("motif_nar_linear_dose", "NAR Linearized Input-Output Dose-Response", {"mode": "nar"}),
        ("motif_nar_homeostasis", "Transcriptional Homeostatic Clamp NAR Loop", {"mode": "nar"}),
        ("motif_par_slow_switch", "Positive Autoregulation (PAR) Slow-Rise Switch", {"mode": "par"}),
        ("motif_par_bimodal_pop", "PAR Bimodal Phenotypic-Bet-Hedging Loop", {"mode": "par"}),
        ("motif_par_memory_latch", "Self-Sustaining Positive-Feedback Memory Loop", {"mode": "par"}),
        ("motif_par_ultrasens", "Cooperative Hill-Enhanced PAR Threshold Switch", {"mode": "par"}),
        ("motif_i1_ffl_cellfree", "Cell-Free TX-TL Pulsed-Output I1-FFL Circuit", {"mode": "i1_ffl"}),
    ], ["feed-forward loop", "I1-FFL", "C1-FFL", "autoregulation", "network motif"], "signaling-arrows", "Synthetic Biology Circuits & Logic Gates", ["SBO:0000374", "GO:0006355"], "35_feedforward_loops", 4))

    # 36. Optogenetic LOV2 / EL222 Blue-Light Switches (25 icons)
    items.extend(_mk_group([
        ("opto_aslov2_lit_jalpha", "AsLOV2 Blue-Light Unfolded J-Alpha Helix (Lit)", {"state": "lit"}),
        ("opto_aslov2_dark_docked", "AsLOV2 Dark-State Docked J-Alpha Helix (Off)", {"state": "dark"}),
        ("opto_aslov2_fmn_adduct", "LOV2 Cysteinyl-Flavin C4a Photoadduct State", {"state": "lit"}),
        ("opto_linus_light_nls", "LINuS Light-Inducible Nuclear-Import LOV2", {"state": "lit"}),
        ("opto_lexy_light_nes", "LEXY Light-Inducible Nuclear-Export LOV2", {"state": "lit"}),
        ("opto_b_lid_degron_deg", "B-LID Blue-Light-Inducible Protein Degron", {"state": "lit"}),
        ("opto_ilid_sspb_recruit", "iLID-SspB Blue-Light Peptide-Uncaging Switch", {"state": "lit"}),
        ("opto_tulip_pdz_binder", "TULIP LOVpep-ePDZ Blue-Light Recruitment", {"state": "lit"}),
        ("opto_lovtrap_zdk_rel", "LOVTRAP Dark-Bound / Light-Dissociating Zdk", {"state": "dark"}),
        ("opto_pa_rac1_gtpase", "Photoactivatable PA-Rac1 LOV2 Cytoskeleton", {"state": "lit"}),
        ("opto_lov2_dark_caged", "Dark-Caged Inactive LOV2 Effector Peptide", {"state": "dark"}),
        ("opto_lov2_thermal_rev", "LOV2 Slow-Cycling Dark-State Thermal Reversion", {"state": "dark"}),
        ("opto_lov2_fast_revert", "Fast-Cycling LOV2 V416I Dark-Recovery Variant", {"state": "dark"}),
        ("opto_el222_dna_dimer", "EL222 Blue-Light Homodimerization on DNA", {"state": "el222"}),
        ("opto_el222_vp16_tx", "VP-EL222 Mammalian Blue-Light Transcription", {"state": "el222"}),
        ("opto_el222_bacterial", "Bacterial pBLind/pBLrep EL222 Light Control", {"state": "el222"}),
        ("opto_el222_c120_prom", "EL222-C120 Operator Reversible Light Promoter", {"state": "el222"}),
        ("opto_vvd_vivid_dimer", "Neurospora VVD Light-On Homodimerizing LOV", {"state": "el222"}),
        ("opto_lighton_gavo_tf", "LightOn GAVPO Gal4-VVD Blue-Light Transactivator", {"state": "el222"}),
        ("opto_pal_rna_aptamer", "PAL Blue-Light-Regulated RNA-Binding LOV", {"state": "lit"}),
        ("opto_licv_rna_splicing", "Optogenetic LOV2-Gated Alternative Splicing", {"state": "lit"}),
        ("opto_lov2_cas9_inhibit", "CASANOVA LOV2-AcrIIA4 Light-Gated Anti-CRISPR", {"state": "lit"}),
        ("opto_lov2_bioreactor", "Optogenetic Fermentor-Scale EL222 Metabolic", {"state": "el222"}),
        ("opto_lov2_dark_locked", "Constitutively Dark-Locked C450A LOV2 Control", {"state": "dark"}),
        ("opto_lov2_split_proteas", "Light-Uncaged LOV2 Split-Protease Cascade", {"state": "lit"}),
    ], ["optogenetics", "LOV2", "AsLOV2", "EL222", "J-alpha helix", "FMN"], "proteins-molecules", "Optogenetics, Cascades & Cell-Free Systems", ["GO:0009881", "CHEBI:17621"], "36_optogenetic_lov2", 5))

    # 37. Optogenetic CRY2 / CIB1 Photodimerizers & Opto-Clusters (25 icons)
    items.extend(_mk_group([
        ("opto_cry2_cib1_split_tf", "CRY2-CIB1 Blue-Light Split Transcription Factor", {"mode": "split_tf"}),
        ("opto_cry2_dcas9_lacet", "LACE dCas9-CIBN / CRY2-VP64 Light CRISPRa", {"mode": "split_tf"}),
        ("opto_cry2_cre_recomb", "PA-Cre Blue-Light CRY2-CIB1 Split Recombinase", {"mode": "split_tf"}),
        ("opto_cry2_epigenetic", "Light-Inducible CRY2-CIB1 Chromatin Acetylase", {"mode": "split_tf"}),
        ("opto_cry2_base_editor", "Light-Gated CRY2-CIB1 Split Base-Editor", {"mode": "split_tf"}),
        ("opto_phyb_pif6_red_tf", "Red/Far-Red PhyB-PIF6 Reversible Promoter TF", {"mode": "split_tf"}),
        ("opto_magnet_pmag_nmag", "Magnet (pMag/nMag) Electrostatic Photodimer", {"mode": "split_tf"}),
        ("opto_bphp1_ppssr2_nir", "Near-Infrared BphP1-PpsR2 Deep-Tissue Switch", {"mode": "split_tf"}),
        ("opto_cry2_t7_split_pol", "Optogenetic CRY2-CIB1 Split T7 RNA Polymerase", {"mode": "split_tf"}),
        ("opto_cry2_cibn_caax", "Membrane-Tethered CIBN-CAAX CRY2 Recruitment", {"mode": "membrane"}),
        ("opto_cry2_sos_mapk", "OptoSOS Membrane-Recruited CRY2 Ras/ERK Switch", {"mode": "membrane"}),
        ("opto_cry2_pi3k_akt", "Blue-Light Membrane-Recruited CRY2-PI3K Switch", {"mode": "membrane"}),
        ("opto_cry2_raf1_sign", "OptoRaf Membrane-Docked CRY2 Kinase Activator", {"mode": "membrane"}),
        ("opto_cry2_plc_calcium", "Membrane-Recruited CRY2 Phospholipase-C Switch", {"mode": "membrane"}),
        ("opto_cry2_tcr_car_sig", "Optogenetic CRY2-CIB1 Membrane CAR-T Switch", {"mode": "membrane"}),
        ("opto_phyb_pif_mem_red", "Red-Light PhyB-PIF Membrane Polarity Switch", {"mode": "membrane"}),
        ("opto_cry2olig_cluster", "CRY2olig Blue-Light Homo-Oligomerizing Cluster", {"mode": "cluster"}),
        ("opto_droplet_fus_llps", "optoDroplet CRY2-IDR Light-Induced Condensate", {"mode": "cluster"}),
        ("opto_corelet_ferritin", "Corelet Light-Nucleated Phase-Separation Hub", {"mode": "cluster"}),
        ("opto_cry2_trap_inhibit", "LARIAT CRY2-Clustering Protein Sequestration", {"mode": "cluster"}),
        ("opto_cry2_metab_clust", "Light-Assembled Metabolic Enzyme Condensate", {"mode": "cluster"}),
        ("opto_cry2_rtk_cluster", "OptoRTK Light-Oligomerized Receptor Clustering", {"mode": "cluster"}),
        ("opto_cry2_wnt_lrp6", "OptoWnt CRY2-Clustered LRP6 Pathway Switch", {"mode": "cluster"}),
        ("opto_cry2_stress_gran", "OptoGranule Light-Triggered G3BP1 RNP Cluster", {"mode": "cluster"}),
        ("opto_cry2_chromatin_lp", "Light-Induced CRY2-CIB1 Enhancer-Promoter Loop", {"mode": "split_tf"}),
    ], ["CRY2", "CIB1", "optogenetics", "photodimerizer", "optoDroplet"], "proteins-molecules", "Optogenetics, Cascades & Cell-Free Systems", ["GO:0009881", "GO:0006355"], "37_optogenetic_cry2_cib1", 0))

    # 38. Multi-Stage RNA Riboregulator Cascades (25 icons)
    items.extend(_mk_group([
        ("ribocasc_star_3stage", "3-Stage STAR Small Transcription Activating RNA", {"stages": 3}),
        ("ribocasc_star_2stage", "2-Stage STAR Terminator-Disruption Cascade", {"stages": 2}),
        ("ribocasc_pt181_atten", "pT181 Antisense Transcriptional Attenuator Chain", {"stages": 3}),
        ("ribocasc_pt181_2stage", "Double-Inversion pT181 RNA Signal Cascade", {"stages": 2}),
        ("ribocasc_tarna_cr_3st", "3-Stage Trans-Activating taRNA/crRNA Cascade", {"stages": 3}),
        ("ribocasc_tarna_2stage", "2-Stage cis-Repressed / trans-Activated Cascade", {"stages": 2}),
        ("ribocasc_toehold_chain", "Layered Multi-Stage Toehold Switch RNA Cascade", {"stages": 3}),
        ("ribocasc_toehold_2step", "2-Step Signal-Amplifying Toehold Cascade", {"stages": 2}),
        ("ribocasc_dcas9_sgrna_3", "3-Layer Orthogonal CRISPRi sgRNA Signal Chain", {"stages": 3}),
        ("ribocasc_dcas9_2layer", "2-Layer Double-Inverter CRISPRi Relay Cascade", {"stages": 2}),
        ("ribocasc_cas13_rna_rel", "Cas13 Collateral-Free Layered RNA Relay", {"stages": 3}),
        ("ribocasc_ribozyme_seq", "Sequential Self-Cleaving Ribozyme Relay Chain", {"stages": 3}),
        ("ribocasc_fast_5min_rna", "Fast-Timescale Protein-Free RNA Signal Cascade", {"stages": 3}),
        ("ribocasc_orthogonal_5", "Orthogonal Non-Crosstalking RNA Relay Channel", {"stages": 2}),
        ("ribocasc_sgrna_ribosw", "Riboswitch-Gated sgRNA Downstream Relay", {"stages": 2}),
        ("ribocasc_mirna_cascade", "Mammalian Synthetic miRNA Double-Inverter Chain", {"stages": 3}),
        ("ribocasc_l7ae_kturn_2", "L7Ae Kink-Turn Translational Relay Cascade", {"stages": 2}),
        ("ribocasc_signal_amp_3", "3-Stage RNA Transcriptional Signal Amplifier", {"stages": 3}),
        ("ribocasc_delay_line_3", "Timed 3-Step Sequential RNA Delay-Line Circuit", {"stages": 3}),
        ("ribocasc_star_ffl_rna", "RNA-Only STAR Incoherent Feed-Forward Cascade", {"stages": 3}),
        ("ribocasc_cellfree_rna", "Cell-Free TX-TL 3-Layer Riboregulator Cascade", {"stages": 3}),
        ("ribocasc_sense_antis", "Antisense-RNA Repressed Two-Stage Attenuator", {"stages": 2}),
        ("ribocasc_aptazyme_rel", "Aptazyme-Triggered Downstream RNA Cascade", {"stages": 2}),
        ("ribocasc_circ_rna_trig", "Circular-RNA Triggered Multi-Stage Relay", {"stages": 3}),
        ("ribocasc_strand_disp", "Co-Transcriptional Strand-Displacement Cascade", {"stages": 2}),
    ], ["riboregulator", "STAR", "RNA cascade", "pT181", "taRNA", "RNA circuit"], "signaling-arrows", "Optogenetics, Cascades & Cell-Free Systems", ["SO:0005836", "GO:0006355"], "38_riboregulator_cascade", 1))

    # 39. Cell-Free TX-TL Paper-Based Biosensor Strips (25 icons)
    items.extend(_mk_group([
        ("txtl_paper_3pad_strip", "Cell-Free TX-TL 3-Zone Paper Biosensor Strip", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_paper_4pad_array", "Multiplexed 4-Pad Freeze-Dried TX-TL Strip", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_toehold_lacz_pad", "Toehold-LacZ CPRG Colorimetric Paper Sensor", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_rosalind_water_dx", "ROSALIND Allosteric-TF Heavy-Metal Paper Strip", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_fluoride_ribosw_p", "Fluoride-Riboswitch Water-Quality Paper Pad", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_ebola_zika_paper", "Freeze-Dried Viral-RNA Diagnostic Paper Discs", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_wearable_mask_pad", "Wearable Cellulose Freeze-Dried TX-TL Patch", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_pure_reconstituted", "PURE-System Reconstituted TX-TL Paper Pad", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_ecoli_s30_extract", "E. coli S30 Lysate Lyophilized Biosensor Pad", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_glucose_meter_out", "Glucometer-Coupled Invertase TX-TL Sensor Pad", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_biolum_lucif_pad", "Bioluminescent Luciferase TX-TL Paper Array", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_fluor_broccoli_p", "RNA-Only Broccoli Aptamer TX-TL Sensor Strip", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_coldchain_free_p", "Room-Temperature Shelf-Stable Lyophilized Pad", {"mode": "paper_pads", "n_pads": 4}),
        ("txtl_lateral_flow_cas", "Cas13-Coupled TX-TL Lateral-Flow Assay Strip", {"mode": "lateral_flow"}),
        ("txtl_lateral_flow_toe", "Toehold-Switch Lateral-Flow Immunoassay Strip", {"mode": "lateral_flow"}),
        ("txtl_lateral_flow_pos", "Positive Test & Control Band Diagnostic Cassette", {"mode": "lateral_flow"}),
        ("txtl_lateral_flow_ctrl", "Negative Control-Only Diagnostic Flow Cassette", {"mode": "lateral_flow"}),
        ("txtl_microfluidic_chip", "Continuous-Flow Cell-Free TX-TL Micro-Cassette", {"mode": "lateral_flow"}),
        ("txtl_point_of_care_dx", "Point-of-Care Field-Deployable RNA Sensor", {"mode": "lateral_flow"}),
        ("txtl_amr_beta_lactam", "Antibiotic-Resistance Gene TX-TL Flow Strip", {"mode": "lateral_flow"}),
        ("txtl_lead_copper_ion", "Lead and Copper Ion Field-Test Flow Cassette", {"mode": "lateral_flow"}),
        ("txtl_pesticide_atrazin", "Environmental Contaminant TX-TL Flow Sensor", {"mode": "lateral_flow"}),
        ("txtl_gut_biomarker_dx", "Clinical Biomarker Freeze-Dried TX-TL Strip", {"mode": "lateral_flow"}),
        ("txtl_on_demand_bioman", "On-Demand Freeze-Dried Biomanufacturing Pad", {"mode": "paper_pads", "n_pads": 3}),
        ("txtl_crispr_rpa_strip", "Isothermal Amplification + TX-TL Flow Cassette", {"mode": "lateral_flow"}),
    ], ["cell-free", "TX-TL", "paper-based biosensor", "lateral flow", "freeze-dried"], "labware-assays", "Optogenetics, Cascades & Cell-Free Systems", ["OBI:0000070", "EDAM:topic_3895"], "39_cellfree_txtl_strip", 2))

    # 40. SBOL Synthetic Operons, Recombinase Memory & Biosensor Chassis (25 icons)
    items.extend(_mk_group([
        ("sbol_operon_riboj_2cds", "SBOL Bicistronic Operon with RiboJ Insulator", {"mode": "operon"}),
        ("sbol_operon_3cds_path", "SBOL Tricistronic Metabolic-Pathway Operon", {"mode": "operon"}),
        ("sbol_operon_t7_termin", "T7-Promoter RiboJ-Insulated Expression Cassette", {"mode": "operon"}),
        ("sbol_operon_constit", "Constitutive Anderson-Promoter SBOL Cassette", {"mode": "operon"}),
        ("sbol_operon_inducible", "Small-Molecule Inducible Bi-Cistronic Operon", {"mode": "operon"}),
        ("sbol_operon_rbs_tuned", "Salis-Tuned RBS-Strength Multi-Gene Operon", {"mode": "operon"}),
        ("sbol_operon_double_t", "Double-Terminator Insulated Synthetic Operon", {"mode": "operon"}),
        ("sbol_operon_polycist", "Polycistronic Biosynthetic Enzyme Cluster", {"mode": "operon"}),
        ("sbol_operon_bcd_bicist", "Bicistronic-Design (BCD) Translation Cassette", {"mode": "operon"}),
        ("recomb_bxb1_inversion", "Bxb1 Serine-Integrase DNA Inversion Switch", {"mode": "recombinase"}),
        ("recomb_phic31_memory", "PhiC31 Integrase Permanent Cellular Recorder", {"mode": "recombinase"}),
        ("recomb_tp901_attb_attp", "TP901-1 attB/attP Bidirectional DNA Flip", {"mode": "recombinase"}),
        ("recomb_cre_loxp_flex", "Cre-loxP FLEX/DIO Invertible Gene Switch", {"mode": "recombinase"}),
        ("recomb_flp_frt_excise", "Flp-FRT Recombinase Cassette Rearrangement", {"mode": "recombinase"}),
        ("recomb_state_machine", "Recombinase-Based Cellular Finite-State Machine", {"mode": "recombinase"}),
        ("recomb_rdf_reversible", "Integrase + RDF Directionality-Factor Reset", {"mode": "recombinase"}),
        ("recomb_dna_tape_count", "Sequential Event-Order Recombinase DNA Counter", {"mode": "recombinase"}),
        ("chassis_ecoli_biosens", "Engineered Bacterial Whole-Cell Biosensor", {"mode": "chassis"}),
        ("chassis_probiotic_gut", "Engineered Gut-Diagnostic Probiotic Chassis", {"mode": "chassis"}),
        ("chassis_heavy_metal", "Arsenic/Mercury-Detecting Whole-Cell Sensor", {"mode": "chassis"}),
        ("chassis_syn_minimal", "Minimal-Genome Synthetic-Cell Bio-Chassis", {"mode": "chassis"}),
        ("chassis_protocell_lip", "Artificial Liposome TX-TL Synthetic Protocell", {"mode": "chassis"}),
        ("chassis_yeast_gpcr", "Engineered Yeast GPCR-Coupled Whole-Cell Sensor", {"mode": "chassis"}),
        ("chassis_biocontained", "Recoded Auxotrophic Biocontained Bio-Chassis", {"mode": "chassis"}),
        ("chassis_tumor_coloniz", "Tumor-Homing Therapeutic Bacterial Bio-Chassis", {"mode": "chassis"}),
    ], ["SBOL", "synthetic operon", "recombinase", "Bxb1", "whole-cell biosensor", "chassis"], "cells-immune", "Optogenetics, Cascades & Cell-Free Systems", ["SO:0000178", "SBO:0000250"], "40_sbol_operon_chassis", 3))

    return items


# ---------------------------------------------------------------------------
# Strict Bounding-Box, Colorless-Geometry, Linter & Trademark Verification
# ---------------------------------------------------------------------------

_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ROTATE_RE = re.compile(r"rotate\(\s*([+-]?\d*\.?\d+)(?:[\s,]+([+-]?\d*\.?\d+)[\s,]+([+-]?\d*\.?\d+))?\s*\)")
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
_FILL_STROKE_RE = re.compile(r'\b(fill|stroke)="[^"]*"')


def _apply_transform(x: float, y: float, tf: str | None) -> Tuple[float, float]:
    if not tf:
        return x, y
    m = _ROTATE_RE.search(tf)
    if not m:
        return x, y
    ang = math.radians(float(m.group(1)))
    cx = float(m.group(2)) if m.group(2) is not None else 0.0
    cy = float(m.group(3)) if m.group(3) is not None else 0.0
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(ang) - dy * math.sin(ang), cy + dx * math.sin(ang) + dy * math.cos(ang)


def compute_svg_bbox(svg_text: str) -> Tuple[float, float, float, float, int]:
    """Compute conservative bounding box (min_x, min_y, max_x, max_y) and primitive count."""
    root = ET.fromstring(svg_text)
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")
    prim_count = 0

    def add_pt(x: float, y: float, pad: float = 0.0) -> None:
        nonlocal min_x, min_y, max_x, max_y
        if x - pad < min_x:
            min_x = x - pad
        if x + pad > max_x:
            max_x = x + pad
        if y - pad < min_y:
            min_y = y - pad
        if y + pad > max_y:
            max_y = y + pad

    for el in root.iter():
        tag = kit.local_name(el.tag)
        if tag not in kit.PRIMITIVE_TAGS:
            continue
        prim_count += 1
        tf = el.attrib.get("transform")
        stroke = (el.attrib.get("stroke") or "none").strip().lower()
        sw = kit.parse_float(el.attrib.get("stroke-width")) or 0.0
        pad = (0.5 * sw) if (stroke and stroke != "none") else 0.0

        if tag == "circle":
            cx = float(el.attrib["cx"])
            cy = float(el.attrib["cy"])
            r = float(el.attrib["r"])
            cx, cy = _apply_transform(cx, cy, tf)
            add_pt(cx, cy, r + pad)
        elif tag == "ellipse":
            cx = float(el.attrib["cx"])
            cy = float(el.attrib["cy"])
            rx = float(el.attrib["rx"])
            ry = float(el.attrib["ry"])
            for k in range(16):
                a = 2.0 * math.pi * k / 16.0
                px, py = _apply_transform(cx + rx * math.cos(a), cy + ry * math.sin(a), tf)
                add_pt(px, py, pad)
        elif tag == "rect":
            x = float(el.attrib["x"])
            y = float(el.attrib["y"])
            w = float(el.attrib["width"])
            h = float(el.attrib["height"])
            for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
                tx, ty = _apply_transform(px, py, tf)
                add_pt(tx, ty, pad)
        elif tag == "line":
            for px, py in ((float(el.attrib["x1"]), float(el.attrib["y1"])), (float(el.attrib["x2"]), float(el.attrib["y2"]))):
                tx, ty = _apply_transform(px, py, tf)
                add_pt(tx, ty, pad)
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)", el.attrib.get("points", ""))]
            for i in range(0, len(nums) - 1, 2):
                tx, ty = _apply_transform(nums[i], nums[i + 1], tf)
                add_pt(tx, ty, pad)
        elif tag == "path":
            tokens = _PATH_TOKEN_RE.findall(el.attrib.get("d", ""))
            i = 0
            cmd = ""
            cx, cy = 0.0, 0.0
            sx, sy = 0.0, 0.0
            while i < len(tokens):
                tok = tokens[i]
                if tok.isalpha():
                    cmd = tok
                    i += 1
                    if cmd in ("Z", "z"):
                        cx, cy = sx, sy
                    continue
                if cmd in ("M", "m", "L", "l", "T", "t"):
                    x, y = float(tokens[i]), float(tokens[i + 1])
                    i += 2
                    if cmd.islower():
                        x += cx
                        y += cy
                    cx, cy = x, y
                    if cmd in ("M", "m"):
                        sx, sy = cx, cy
                        cmd = "l" if cmd == "m" else "L"
                    tx, ty = _apply_transform(cx, cy, tf)
                    add_pt(tx, ty, pad)
                elif cmd in ("H", "h"):
                    x = float(tokens[i])
                    i += 1
                    cx = cx + x if cmd == "h" else x
                    tx, ty = _apply_transform(cx, cy, tf)
                    add_pt(tx, ty, pad)
                elif cmd in ("V", "v"):
                    y = float(tokens[i])
                    i += 1
                    cy = cy + y if cmd == "v" else y
                    tx, ty = _apply_transform(cx, cy, tf)
                    add_pt(tx, ty, pad)
                elif cmd in ("Q", "q", "S", "s"):
                    x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
                    i += 4
                    if cmd.islower():
                        x1 += cx; y1 += cy; x2 += cx; y2 += cy
                    for px, py in ((x1, y1), (x2, y2)):
                        tx, ty = _apply_transform(px, py, tf)
                        add_pt(tx, ty, pad)
                    cx, cy = x2, y2
                elif cmd in ("C", "c"):
                    x1, y1, x2, y2, x3, y3 = (float(tokens[i + k]) for k in range(6))
                    i += 6
                    if cmd.islower():
                        x1 += cx; y1 += cy; x2 += cx; y2 += cy; x3 += cx; y3 += cy
                    for px, py in ((x1, y1), (x2, y2), (x3, y3)):
                        tx, ty = _apply_transform(px, py, tf)
                        add_pt(tx, ty, pad)
                    cx, cy = x3, y3
                elif cmd in ("A", "a"):
                    rx_a, ry_a = abs(float(tokens[i])), abs(float(tokens[i + 1]))
                    x2, y2 = float(tokens[i + 5]), float(tokens[i + 6])
                    i += 7
                    if cmd.islower():
                        x2 += cx; y2 += cy
                    # Conservative midpoint + endpoint bound for arcs (used e.g. in lipid_bilayer)
                    mx, my = 0.5 * (cx + x2), 0.5 * (cy + y2)
                    for px, py in ((cx, cy), (x2, y2), (mx, my - ry_a), (mx, my + ry_a)):
                        tx, ty = _apply_transform(px, py, tf)
                        add_pt(tx, ty, pad)
                    cx, cy = x2, y2
                else:
                    i += 1

    return min_x, min_y, max_x, max_y, prim_count


def _geom_hashes(svg_text: str) -> Tuple[str, str, str, str]:
    """Return (full, comment_stripped, colorless_hex, colorless_strict_attr) SHA-256 hashes."""
    h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
    geom = kit.COMMENT_RE.sub("", svg_text).strip()
    h_geom = hashlib.sha256(geom.encode("utf-8")).hexdigest()
    c_hex = _HEX_RE.sub("#C", geom)
    h_chex = hashlib.sha256(c_hex.encode("utf-8")).hexdigest()
    c_attr = _FILL_STROKE_RE.sub(r'\1=""', geom)
    h_cattr = hashlib.sha256(c_attr.encode("utf-8")).hexdigest()
    return h_full, h_geom, h_chex, h_cattr


def _shift_svg_elements(elements: Sequence[str], dx: float, dy: float, sx: float = 1.0, sy: float = 1.0) -> List[str]:
    """Deterministic gentle affine framing adjustment around canvas center (64, 64) clamped in [15.2, 112.8]."""
    out: List[str] = []

    def tx(x: float) -> float:
        return clamp(64.0 + (x - 64.0) * sx + dx, 15.2, 112.8)

    def ty(y: float) -> float:
        return clamp(64.0 + (y - 64.0) * sy + dy, 15.2, 112.8)

    for el_str in elements:
        el = ET.fromstring(el_str.strip())
        tag = kit.local_name(el.tag)
        if tag == "circle":
            el.attrib["cx"] = fmt(tx(float(el.attrib["cx"])))
            el.attrib["cy"] = fmt(ty(float(el.attrib["cy"])))
            el.attrib["r"] = fmt(max(0.8, float(el.attrib["r"]) * min(sx, sy)))
        elif tag == "ellipse":
            cx0, cy0 = float(el.attrib["cx"]), float(el.attrib["cy"])
            cx1, cy1 = tx(cx0), ty(cy0)
            el.attrib["cx"] = fmt(cx1)
            el.attrib["cy"] = fmt(cy1)
            el.attrib["rx"] = fmt(max(0.8, float(el.attrib["rx"]) * sx))
            el.attrib["ry"] = fmt(max(0.8, float(el.attrib["ry"]) * sy))
            if "transform" in el.attrib:
                m = _ROTATE_RE.search(el.attrib["transform"])
                if m:
                    el.attrib["transform"] = f"rotate({m.group(1)} {fmt(cx1)} {fmt(cy1)})"
        elif tag == "rect":
            x0, y0 = float(el.attrib["x"]), float(el.attrib["y"])
            x1, y1 = x0 + float(el.attrib["width"]), y0 + float(el.attrib["height"])
            nx0, ny0, nx1, ny1 = tx(x0), ty(y0), tx(x1), ty(y1)
            el.attrib["x"] = fmt(nx0)
            el.attrib["y"] = fmt(ny0)
            el.attrib["width"] = fmt(max(0.8, nx1 - nx0))
            el.attrib["height"] = fmt(max(0.8, ny1 - ny0))
        elif tag == "line":
            el.attrib["x1"] = fmt(tx(float(el.attrib["x1"])))
            el.attrib["y1"] = fmt(ty(float(el.attrib["y1"])))
            el.attrib["x2"] = fmt(tx(float(el.attrib["x2"])))
            el.attrib["y2"] = fmt(ty(float(el.attrib["y2"])))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)", el.attrib.get("points", ""))]
            pts_s = " ".join(f"{fmt(tx(nums[i]))},{fmt(ty(nums[i + 1]))}" for i in range(0, len(nums) - 1, 2))
            el.attrib["points"] = pts_s
        elif tag == "path":
            tokens = _PATH_TOKEN_RE.findall(el.attrib.get("d", ""))
            new_toks: List[str] = []
            i = 0
            cmd = ""
            while i < len(tokens):
                tok = tokens[i]
                if tok.isalpha():
                    cmd = tok
                    new_toks.append(cmd)
                    i += 1
                    continue
                if cmd in ("M", "L", "T"):
                    new_toks.extend([fmt(tx(float(tokens[i]))), fmt(ty(float(tokens[i + 1])))])
                    i += 2
                elif cmd in ("Q", "S"):
                    new_toks.extend([
                        fmt(tx(float(tokens[i]))), fmt(ty(float(tokens[i + 1]))),
                        fmt(tx(float(tokens[i + 2]))), fmt(ty(float(tokens[i + 3]))),
                    ])
                    i += 4
                elif cmd == "C":
                    new_toks.extend([
                        fmt(tx(float(tokens[i]))), fmt(ty(float(tokens[i + 1]))),
                        fmt(tx(float(tokens[i + 2]))), fmt(ty(float(tokens[i + 3]))),
                        fmt(tx(float(tokens[i + 4]))), fmt(ty(float(tokens[i + 5]))),
                    ])
                    i += 6
                elif cmd == "a":
                    # Relative circle-arc subpaths produced by kit.lipid_bilayer
                    rx_a, ry_a = float(tokens[i]) * sx, float(tokens[i + 1]) * sy
                    dx_a, dy_a = float(tokens[i + 5]) * sx, float(tokens[i + 6]) * sy
                    new_toks.extend([fmt(rx_a), fmt(ry_a), tokens[i + 2], tokens[i + 3], tokens[i + 4], fmt(dx_a), fmt(dy_a)])
                    i += 7
                else:
                    new_toks.append(tok)
                    i += 1
            el.attrib["d"] = " ".join(new_toks)
        out.append("  " + ET.tostring(el, encoding="unicode"))
    return out


def render_item(
    spec: Dict[str, Any],
    seen_geom: set[str],
    seen_chex: set[str],
    seen_cattr: set[str],
) -> Tuple[str, bool]:
    pal_name = spec["palette"]
    p = PALETTES[pal_name]
    p2 = PALETTES[SECONDARY_PALETTE[pal_name]]
    p3 = PALETTES[TERTIARY_PALETTE[pal_name]]
    fn = RENDERERS[spec["renderer"]]
    idx = spec["idx"]
    els = fn(p, p2, p3, idx, spec["cfg"])
    svg_text = kit.svg_doc(f"{spec['id']} | {spec['title']}", els)
    _, h_geom, h_chex, h_cattr = _geom_hashes(svg_text)

    if h_geom in seen_geom or h_chex in seen_chex or h_cattr in seen_cattr:
        raise RuntimeError(
            f"Raw colorless geometry collision in {spec['id']} ({spec['renderer']}, idx={idx}); "
            "micro-jitter fallback is disabled — fix the archetype renderer directly!"
        )

    seen_geom.add(h_geom)
    seen_chex.add(h_chex)
    seen_cattr.add(h_cattr)
    return svg_text, False


def validate_and_write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run all V3 quality gates (100% pass asserted) and write shard_v3_04.jsonl.zst via zstd -11."""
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
    bbox_errors: List[str] = []

    min_p, max_p = 999, 0
    g_min_x, g_min_y = 999.0, 999.0
    g_max_x, g_max_y = -999.0, -999.0
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in ingest_common.VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")

        tm = ingest_common.check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        errs = kit.lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")

        bx0, by0, bx1, by1, pcnt = compute_svg_bbox(svg_text)
        min_p = min(min_p, pcnt)
        max_p = max(max_p, pcnt)
        g_min_x = min(g_min_x, bx0)
        g_min_y = min(g_min_y, by0)
        g_max_x = max(g_max_x, bx1)
        g_max_y = max(g_max_y, by1)

        if pcnt < 8 or pcnt > 50:
            prim_errors.append(f"{iid}: {pcnt} primitives (must be 8..50)")
        if bx0 < 14.0 or by0 < 14.0 or bx1 > 114.0 or by1 > 114.0:
            bbox_errors.append(f"{iid}: bbox [{bx0:.2f}, {by0:.2f}, {bx1:.2f}, {by1:.2f}] outside [14, 14, 114, 114]")

        h_full, h_geom, h_chex, h_cattr = _geom_hashes(svg_text)
        if h_full in seen_full:
            lint_errors.append(f"dup full: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            lint_errors.append(f"dup comment-stripped: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_chex in seen_chex:
            lint_errors.append(f"dup colorless-hex: {iid} == {seen_chex[h_chex]}")
        else:
            seen_chex[h_chex] = iid
        if h_cattr in seen_cattr:
            lint_errors.append(f"dup colorless-attr: {iid} == {seen_cattr[h_cattr]}")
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

    failures: List[str] = []
    if id_errors:
        failures.append(f"ID errors ({len(id_errors)}): {id_errors[:5]}")
    if cat_errors:
        failures.append(f"Category errors ({len(cat_errors)}): {cat_errors[:5]}")
    if tm_errors:
        failures.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:5]}")
    if lint_errors:
        failures.append(f"Lint/hash errors ({len(lint_errors)}): {lint_errors[:10]}")
    if prim_errors:
        failures.append(f"Primitive count errors ({len(prim_errors)}): {prim_errors[:10]}")
    if bbox_errors:
        failures.append(f"Bounds errors ({len(bbox_errors)}): {bbox_errors[:10]}")
    if failures:
        raise AssertionError("\n".join(failures))

    assert len(seen_ids) == EXPECTED_COUNT
    assert len(seen_full) == EXPECTED_COUNT
    assert len(seen_geom) == EXPECTED_COUNT
    assert len(seen_chex) == EXPECTED_COUNT
    assert len(seen_cattr) == EXPECTED_COUNT

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    zst_bytes = OUT_ZST.stat().st_size

    # Verify round-trip decompression via zstd -dc
    rt = subprocess.run(["zstd", "-dc", str(OUT_ZST)], check=True, capture_output=True).stdout
    assert rt == raw_jsonl, "Round-trip zstd -dc mismatch!"

    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "archetype_renderers": len(RENDERERS),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hex_hashes": len(seen_chex),
        "unique_colorless_attr_hashes": len(seen_cattr),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "prim_count_range": f"{min_p}..{max_p}",
        "global_bbox": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024.0, 1),
    }


def main() -> int:
    catalog = build_catalog()
    assert len(catalog) == EXPECTED_COUNT, f"Catalog has {len(catalog)} items != {EXPECTED_COUNT}"

    seen_geom: set[str] = set()
    seen_chex: set[str] = set()
    seen_cattr: set[str] = set()
    records: List[Dict[str, Any]] = []
    adjusted_count = 0

    for spec in catalog:
        svg_text, adj = render_item(spec, seen_geom, seen_chex, seen_cattr)
        if adj:
            adjusted_count += 1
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
    summary["collision_resolved_adjustments"] = adjusted_count
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
