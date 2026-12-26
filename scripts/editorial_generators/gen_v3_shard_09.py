#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 09:
Plant Biology, Photosynthesis, Agriculture & Climate Bio.

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific icons
(prefix `fs_ed_pl3_`) across 40 genuinely distinct, scientifically accurate geometric
archetype renderers (25 structurally unique variants per archetype), writing:
  corpus/editorial_scientific/expansion_v3/shard_v3_09.jsonl.zst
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

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(SCRIPT_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
import svg_kit as sk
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
    lipid_bilayer,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)

PREFIX = "fs_ed_pl3_"
SHARD_INDEX = 9
EXPECTED_COUNT = 1000
DOMAIN_TITLE = "Plant Biology, Photosynthesis, Agriculture & Climate Bio"
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_09.jsonl.zst"

PAL_ORDER = (
    "sage_teal",
    "slate_blue",
    "muted_ochre",
    "terracotta",
    "dusty_plum",
    "lab_graphite",
)
TISSUE_BG, TISSUE_BORDER = TISSUE_HEXES
BOUND_LO = 15.5
BOUND_HI = 112.5


# ===========================================================================
# Shared Geometric Helpers (strictly bounded inside [15.5, 112.5])
# ===========================================================================

def cl(v: float, lo: float = BOUND_LO, hi: float = BOUND_HI) -> float:
    return max(lo, min(hi, v))


def sec_pal(pal_name: str, offset: int = 1) -> Dict[str, str]:
    idx = PAL_ORDER.index(pal_name) if pal_name in PAL_ORDER else 0
    return PALETTES[PAL_ORDER[(idx + offset) % len(PAL_ORDER)]]


def rot_pt(cx: float, cy: float, x: float, y: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    return (cl(cx + dx * ca - dy * sa), cl(cy + dx * sa + dy * ca))


def pts_to_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(cl(pts[0][0]))} {fmt(cl(pts[0][1]))}"
    body = " ".join(f"L {fmt(cl(x))} {fmt(cl(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}"


def arrow_head(
    x: float,
    y: float,
    ang_rad: float,
    size: float = 4.0,
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
) -> str:
    x, y = cl(x), cl(y)
    a1 = ang_rad + math.radians(150.0)
    a2 = ang_rad - math.radians(150.0)
    p1 = (cl(x + size * math.cos(a1)), cl(y + size * math.sin(a1)))
    p2 = (cl(x + size * math.cos(a2)), cl(y + size * math.sin(a2)))
    return polygon([(x, y), p1, p2], fill=fill, stroke=stroke, sw=sw, role="detail")


def straight_arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.25,
    dash: str | None = None,
    head_size: float = 3.8,
) -> List[str]:
    x1, y1, x2, y2 = cl(x1), cl(y1), cl(x2), cl(y2)
    ang = math.atan2(y2 - y1, x2 - x1)
    bx = cl(x2 - head_size * 0.7 * math.cos(ang))
    by = cl(y2 - head_size * 0.7 * math.sin(ang))
    return [
        line(x1, y1, bx, by, stroke=stroke, sw=sw, role="detail", dash=dash),
        arrow_head(x2, y2, ang, head_size, fill=stroke),
    ]


def curved_arrow(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.2,
    dash: str | None = None,
    head_size: float = 3.8,
) -> List[str]:
    x1, y1, cx, cy, x2, y2 = cl(x1), cl(y1), cl(cx), cl(cy), cl(x2), cl(y2)
    d = f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}"
    ang = math.atan2(y2 - cy, x2 - cx)
    return [
        path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash),
        arrow_head(x2, y2, ang, head_size, fill=stroke),
    ]


def wavy_line_d(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float = 2.5,
    cycles: float = 3.0,
    steps: int = 24,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    length = max(1e-6, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * cycles * u)
        pts.append((cl(x1 + u * dx + off * nx), cl(y1 + u * dy + off * ny)))
    return pts_to_d(pts, closed=False)


def axes_frame(
    x0: float = 22.0,
    y0: float = 104.0,
    x1: float = 108.0,
    y1: float = 22.0,
    *,
    stroke: str,
    ticks: int = 4,
) -> List[str]:
    x0, y0, x1, y1 = cl(x0), cl(y0), cl(x1), cl(y1)
    els: List[str] = [
        path(
            f"M {fmt(x0)} {fmt(y1)} L {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y0)}",
            fill="none",
            stroke=stroke,
            sw=1.35,
            role="contour",
        )
    ]
    tick_cmds: List[str] = []
    for i in range(1, ticks + 1):
        u = i / (ticks + 0.5)
        tx = x0 + u * (x1 - x0)
        ty = y0 - u * (y0 - y1)
        tick_cmds.append(f"M {fmt(tx)} {fmt(y0)} L {fmt(tx)} {fmt(cl(y0 + 2.6))}")
        tick_cmds.append(f"M {fmt(cl(x0 - 2.6))} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    els.append(path(" ".join(tick_cmds), fill="none", stroke=stroke, sw=1.0, role="detail"))
    return els


def oval_leaf_d(
    cx: float,
    cy: float,
    length: float,
    width: float,
    angle_deg: float = -45.0,
    steps: int = 20,
) -> str:
    """Smooth pointed leaf silhouette rotated around (cx, cy)."""
    pts: List[Tuple[float, float]] = []
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    for i in range(steps):
        t = 2.0 * math.pi * i / steps
        lx = 0.5 * length * math.cos(t)
        # Tapering toward both base and acuminate tip
        ly = 0.5 * width * math.sin(t) * (0.85 + 0.22 * math.cos(t))
        px = cl(cx + lx * ca - ly * sa)
        py = cl(cy + lx * sa + ly * ca)
        pts.append((px, py))
    return pts_to_d(pts, closed=True)


def batched_circles_path(
    centers: Sequence[Tuple[float, float, float]],
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
    role: str = "detail",
) -> str:
    """Batch many small circles into a single clean <path> to stay well within 8..50 primitives."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        r = max(0.6, r)
        cx = cl(cx, BOUND_LO + r, BOUND_HI - r)
        cy = cl(cy, BOUND_LO + r, BOUND_HI - r)
        rs, r2s = fmt(r), fmt(2.0 * r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


def dashed_circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.0,
    role: str = "detail",
    dash: str = "3 2",
) -> str:
    cx = cl(cx, BOUND_LO + r, BOUND_HI - r)
    cy = cl(cy, BOUND_LO + r, BOUND_HI - r)
    rs, r2s = fmt(r), fmt(2.0 * r)
    d = f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
    return path(d, fill=fill, stroke=stroke, sw=sw, role=role, dash=dash)


def batched_rects_path(
    boxes: Sequence[Tuple[float, float, float, float]],
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 1.0,
    role: str = "detail",
) -> str:
    cmds: List[str] = []
    for x, y, w, h in boxes:
        x1, y1 = cl(x), cl(y)
        x2, y2 = cl(x + w), cl(y + h)
        cmds.append(
            f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} L {fmt(x1)} {fmt(y2)} Z"
        )
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


# ===========================================================================
# GROUP 1: LEAF ANATOMY & PHOTOSYNTHETIC PATHWAYS (Archetypes 01-04)
# ===========================================================================

def render_01_c3_leaf_anatomy(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """C3 leaf cross-section: cuticle, epidermis, palisade/spongy mesophyll, minor vein, stoma."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    palisade_rows = prm.get("pal_rows", 1 + (idx % 2))
    n_pal = prm.get("n_pal", 6 + (idx % 4))
    cuticle_h = prm.get("cuticle", 3.0 + 0.35 * (idx % 5))
    isobilateral = prm.get("iso", False)
    trichomes = prm.get("trichomes", idx % 5 == 0)
    stoma_open = prm.get("stoma_open", idx % 3 != 0)
    vein_x = prm.get("vein_x", 50.0 + ((idx * 9) % 28))

    y_top = 24.0 if trichomes else 18.0
    y_bot = 104.0
    x0, x1 = 17.0, 111.0
    w = x1 - x0

    els: List[str] = []
    # Main leaf cross-section interior backdrop (intercellular airspace)
    els.append(rect(x0, y_top, w, y_bot - y_top, rx=3.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.4, role="contour"))
    # Upper waxy cuticle
    els.append(rect(x0, y_top, w, cuticle_h, rx=2.0, fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
    # Upper epidermis cells
    ep_y = y_top + cuticle_h
    ep_h = 8.0 + (idx % 3) * 0.8
    ep_boxes = []
    n_ep = 7 + (idx % 3)
    ew = w / n_ep
    for i in range(n_ep):
        ep_boxes.append((x0 + i * ew + 0.6, ep_y + 0.4, ew - 1.2, ep_h - 0.8))
    els.append(batched_rects_path(ep_boxes, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Optional epidermal trichomes
    if trichomes:
        tri_cmds = []
        for k in range(3 + (idx % 3)):
            tx = x0 + 12.0 + k * (w - 24.0) / max(1, 2 + (idx % 3))
            lean = -3.0 + (idx % 5) * 1.4
            tri_cmds.append(f"M {fmt(tx - 2.2)} {fmt(y_top)} L {fmt(cl(tx + lean))} {fmt(16.0)} L {fmt(tx + 2.2)} {fmt(y_top)} Z")
        els.append(path(" ".join(tri_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Columnar palisade mesophyll
    pal_y = ep_y + ep_h + 1.2
    pal_h = (22.0 if palisade_rows == 1 else 14.0) + (idx % 3) * 1.1
    pw = (w - 6.0) / n_pal
    pal_boxes = []
    chl_dots: List[Tuple[float, float, float]] = []
    for row in range(palisade_rows):
        ry = pal_y + row * (pal_h + 1.5)
        for i in range(n_pal):
            px = x0 + 3.0 + i * pw + 0.8
            pal_boxes.append((px, ry, pw - 1.8, pal_h))
            chl_dots.append((px + 2.4, ry + 3.5, 1.35))
            chl_dots.append((px + pw - 4.2, ry + pal_h - 3.8, 1.35))
    els.append(batched_rects_path(pal_boxes, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))

    # Spongy mesophyll (or second palisade in isobilateral leaf)
    sp_top = pal_y + palisade_rows * (pal_h + 1.5) + 2.0
    low_ep_y = y_bot - 9.0
    if isobilateral:
        iso_boxes = []
        for i in range(n_pal):
            px = x0 + 3.0 + i * pw + 0.8
            iso_boxes.append((px, low_ep_y - 16.0, pw - 1.8, 14.5))
        els.append(batched_rects_path(iso_boxes, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        sp_centers = []
        n_sp = 7 + (idx % 4)
        for i in range(n_sp):
            u = (i + 0.5) / n_sp
            sx = x0 + 8.0 + u * (w - 16.0)
            sy = sp_top + 4.5 + ((i * 7 + idx * 3) % 13)
            if abs(sx - vein_x) < 11.5:
                continue
            sr = 4.2 + ((i + idx) % 3) * 0.9
            if sy + sr < low_ep_y - 3.0:
                sp_centers.append((sx, sy, sr))
                chl_dots.append((sx - 1.5, sy, 1.2))
        if sp_centers:
            els.append(batched_circles_path(sp_centers, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Chloroplasts inside mesophyll
    if chl_dots:
        els.append(batched_circles_path(chl_dots[:18], fill=p["shade"], stroke="none"))

    # Embedded minor vascular bundle (xylem upper, phloem lower)
    vy = 0.5 * (sp_top + low_ep_y - 6.0)
    els.append(circle(vein_x, vy, 9.0, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
    els.append(circle(vein_x - 2.6, vy - 2.6, 2.5, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    els.append(circle(vein_x + 2.6, vy - 2.6, 2.5, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    els.append(circle(vein_x, vy + 3.4, 2.6, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))

    # Lower epidermis with stomatal pore & guard cells
    st_x = 34.0 if vein_x > 64.0 else 86.0
    low_boxes = []
    for i in range(n_ep):
        lx = x0 + i * ew + 0.6
        if abs((lx + 0.5 * ew) - st_x) < 7.5:
            continue
        low_boxes.append((lx, low_ep_y, ew - 1.2, 8.2))
    els.append(batched_rects_path(low_boxes, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    gap = 2.6 if stoma_open else 0.7
    els.append(ellipse(st_x - gap - 2.8, low_ep_y + 4.2, 3.0, 4.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(ellipse(st_x + gap + 2.8, low_ep_y + 4.2, 3.0, 4.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))

    # Gas-exchange CO2 / H2O flux arrows
    if stoma_open:
        els.extend(straight_arrow(st_x - 1.4, y_bot + 7.0, st_x - 1.4, low_ep_y - 2.0, stroke=q["stroke"], sw=1.15, head_size=3.2))
        els.extend(straight_arrow(st_x + 1.8, low_ep_y - 2.0, st_x + 1.8, y_bot + 7.0, stroke=r["stroke"], sw=1.15, head_size=3.2))
    else:
        els.append(line(st_x - 5.0, y_bot + 4.5, st_x + 5.0, y_bot + 4.5, stroke=r["stroke"], sw=1.2, role="detail"))
    return els


def render_02_c4_kranz_anatomy(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """C4 Kranz wreath anatomy: radial mesophyll ring around thick-walled bundle sheath + vascular core."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    n_bs = prm.get("n_bs", 6 + (idx % 4))
    n_mes = prm.get("n_mes", 10 + (idx % 5))
    centrifugal = prm.get("centrifugal", idx % 2 == 0)
    suberin = prm.get("suberin", idx % 3 != 0)
    twin_bundles = prm.get("twin", idx % 6 == 5)
    rot0 = (idx * 13.0) % 360.0

    els: List[str] = []
    # Upper and lower epidermal bands
    els.append(rect(16.0, 17.0, 96.0, 9.0, rx=2.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(16.0, 102.0, 96.0, 9.0, rx=2.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.2, role="contour"))

    centers = [(42.0, 64.0), (86.0, 64.0)] if twin_bundles else [(64.0, 64.0)]
    scale = 0.62 if twin_bundles else 1.0

    for cx, cy in centers:
        # Outer radial mesophyll petals
        mes_r_in = 22.5 * scale
        mes_r_out = 36.5 * scale
        mes_cmds: List[str] = []
        for i in range(n_mes):
            a0 = math.radians(rot0 + 360.0 * i / n_mes)
            a1 = math.radians(rot0 + 360.0 * (i + 0.84) / n_mes)
            am = 0.5 * (a0 + a1)
            p1 = (cl(cx + mes_r_in * math.cos(a0)), cl(cy + mes_r_in * math.sin(a0)))
            p2 = (cl(cx + mes_r_out * math.cos(a0)), cl(cy + mes_r_out * math.sin(a0)))
            p3 = (cl(cx + (mes_r_out + 2.2 * scale) * math.cos(am)), cl(cy + (mes_r_out + 2.2 * scale) * math.sin(am)))
            p4 = (cl(cx + mes_r_out * math.cos(a1)), cl(cy + mes_r_out * math.sin(a1)))
            p5 = (cl(cx + mes_r_in * math.cos(a1)), cl(cy + mes_r_in * math.sin(a1)))
            mes_cmds.append(pts_to_d([p1, p2, p3, p4, p5], closed=True))
        els.append(path(" ".join(mes_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))

        # Bundle sheath ring (Kranz wreath)
        bs_r = 22.5 * scale
        els.append(circle(cx, cy, bs_r, fill=p["base"], stroke=p["stroke"], sw=1.5 if suberin else 1.15, role="contour"))
        if suberin:
            els.append(circle(cx, cy, bs_r - 1.8 * scale, fill="none", stroke=r["stroke"], sw=0.95, role="detail"))

        # Bundle sheath radial cell partitions + centrifugal/centripetal chloroplasts
        part_cmds: List[str] = []
        chls: List[Tuple[float, float, float]] = []
        v_r = 11.5 * scale
        for i in range(n_bs):
            a = math.radians(rot0 + 360.0 * i / n_bs)
            part_cmds.append(
                f"M {fmt(cl(cx + v_r * math.cos(a)))} {fmt(cl(cy + v_r * math.sin(a)))} "
                f"L {fmt(cl(cx + bs_r * math.cos(a)))} {fmt(cl(cy + bs_r * math.sin(a)))}"
            )
            am = math.radians(rot0 + 360.0 * (i + 0.5) / n_bs)
            cr = (bs_r - 3.6 * scale) if centrifugal else (v_r + 3.2 * scale)
            chls.append((cx + cr * math.cos(am), cy + cr * math.sin(am), 2.1 * scale))
        els.append(path(" ".join(part_cmds), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(batched_circles_path(chls, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))

        # Central vascular bundle (xylem & phloem)
        els.append(circle(cx, cy, v_r, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx - 3.2 * scale, cy - 3.0 * scale, 3.0 * scale, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(circle(cx + 3.2 * scale, cy - 3.0 * scale, 3.0 * scale, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(circle(cx, cy + 4.0 * scale, 3.4 * scale, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))

    # C4 acid shuttle arrow (Mesophyll -> Bundle Sheath malate/aspartate)
    if not twin_bundles:
        els.extend(curved_arrow(24.0, 44.0, 36.0, 48.0, 45.0, 56.0, stroke=r["stroke"], sw=1.25, head_size=3.6))
        els.extend(curved_arrow(83.0, 72.0, 93.0, 78.0, 104.0, 82.0, stroke=q["stroke"], sw=1.2, dash="3 2", head_size=3.5))
    return els


def render_03_cam_succulent_leaf(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """CAM succulent leaf cross-section with huge malate vacuoles, sunken stoma & day/night cycle."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    phase = prm.get("phase", idx % 4)  # 0=Night I, 1=Dawn II, 2=Day III, 3=Dusk IV
    n_cells = prm.get("n_cells", 4 + (idx % 3))
    crypt_depth = prm.get("crypt", 6.0 + (idx % 4) * 1.4)
    vac_fill_ratio = prm.get("vac", 0.55 + 0.08 * (idx % 4))

    els: List[str] = []
    # Thick succulent leaf contour (arched thick fleshy cross-section)
    top_y = 26.0 + (idx % 3) * 1.5
    bot_y = 100.0 - (idx % 3) * 1.0
    leaf_d = (
        f"M 18 {fmt(top_y + 12)} Q 64 {fmt(top_y - 8)} 110 {fmt(top_y + 12)} "
        f"L 110 {fmt(bot_y - 10)} Q 64 {fmt(bot_y + 8)} 18 {fmt(bot_y - 10)} Z"
    )
    els.append(path(leaf_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Thick epicuticular wax inner rim
    wax_d = f"M 21 {fmt(top_y + 13)} Q 64 {fmt(top_y - 4)} 107 {fmt(top_y + 13)}"
    els.append(path(wax_d, fill="none", stroke=r["shade"], sw=1.4, role="detail"))

    # Large succulent chlorenchyma cells with giant central malate vacuoles
    cw = 76.0 / n_cells
    vac_boxes = []
    cell_boxes = []
    chl_pts: List[Tuple[float, float, float]] = []
    for row in range(2):
        cy = 44.0 + row * 24.0
        for i in range(n_cells):
            cx = 26.0 + i * cw
            w = cw - 3.0
            h = 20.0
            cell_boxes.append((cx, cy, w, h))
            vw = w * vac_fill_ratio
            vh = h * vac_fill_ratio
            vac_boxes.append((cx + 0.5 * (w - vw), cy + 0.5 * (h - vh), vw, vh))
            chl_pts.append((cx + 2.4, cy + 2.6, 1.3))
            chl_pts.append((cx + w - 2.4, cy + h - 2.6, 1.3))
    els.append(batched_rects_path(cell_boxes, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    vac_color = q["tint"] if phase in (0, 1) else r["tint"]
    vac_stroke = q["stroke"] if phase in (0, 1) else r["stroke"]
    els.append(batched_rects_path(vac_boxes, fill=vac_color, stroke=vac_stroke, sw=0.95, role="detail"))
    els.append(batched_circles_path(chl_pts[:16], fill=p["shade"], stroke="none"))

    # Sunken stomatal crypt on lower epidermis
    cx_st = 64.0 + ((idx % 5) - 2) * 5.0
    crypt_d = (
        f"M {fmt(cx_st - 9)} {fmt(bot_y + 2)} L {fmt(cx_st - 6)} {fmt(bot_y - crypt_depth)} "
        f"L {fmt(cx_st + 6)} {fmt(bot_y - crypt_depth)} L {fmt(cx_st + 9)} {fmt(bot_y + 2)}"
    )
    els.append(path(crypt_d, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
    st_open = phase in (0, 1, 3)
    gap = 2.4 if st_open else 0.5
    els.append(circle(cx_st - gap - 2.0, bot_y - crypt_depth + 1.5, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(circle(cx_st + gap + 2.0, bot_y - crypt_depth + 1.5, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Celestial diel indicator (crescent moon for nocturnal CO2 uptake vs sun for diurnal decarboxylation)
    if phase in (0, 3):
        moon_d = "M 98 18 A 6.5 6.5 0 1 0 105 28 A 4.8 4.8 0 1 1 98 18 Z"
        els.append(path(moon_d, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.extend(straight_arrow(cx_st, bot_y + 9.0, cx_st, bot_y - crypt_depth - 2.0, stroke=q["stroke"], sw=1.25, head_size=3.5))
    else:
        els.append(circle(100.0, 23.0, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        rays = []
        for k in range(8):
            a = math.radians(k * 45.0)
            rays.append(
                f"M {fmt(100 + 6.0 * math.cos(a))} {fmt(23 + 6.0 * math.sin(a))} "
                f"L {fmt(100 + 8.5 * math.cos(a))} {fmt(23 + 8.5 * math.sin(a))}"
            )
        els.append(path(" ".join(rays), fill="none", stroke=r["stroke"], sw=1.0, role="detail"))
        els.extend(curved_arrow(cx_st - 10, 62, cx_st, 52, cx_st + 10, 62, stroke=r["stroke"], sw=1.2, head_size=3.4))
    return els


def render_04_leaf_venation_architecture(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Leaf blade & vascular venation: pinnate, palmate, parallel monocot, dichotomous fan, lobed."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    mode = prm.get("mode", ("pinnate", "palmate", "parallel", "dichotomous", "lobed")[idx % 5])
    n_veins = prm.get("n_veins", 4 + (idx % 5))
    serrate = prm.get("serrate", idx % 4 == 1)
    tilt = prm.get("tilt", -9.0 + ((idx * 7) % 19))
    sub_v = idx // 5  # 0..4 variation within each venation mode

    els: List[str] = []
    if mode == "pinnate":
        # Ovate/lanceolate blade with petiole, midrib, 2nd & 3rd order veins
        w_half = 24.0 + (idx % 4) * 3.5
        pts = []
        steps = 28
        for i in range(steps):
            t = 2.0 * math.pi * i / steps
            ly = 60.0 + 38.0 * math.sin(t)
            lx = 64.0 + w_half * math.cos(t) * (0.95 - 0.25 * math.sin(t))
            if serrate and i % 2 == 0 and 26.0 < ly < 92.0:
                lx += 2.8 if lx > 64.0 else -2.8
            pts.append(rot_pt(64.0, 64.0, lx, ly, tilt))
        els.append(path(pts_to_d(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        p_bot = rot_pt(64.0, 64.0, 64.0, 108.0, tilt)
        p_top = rot_pt(64.0, 64.0, 64.0, 23.0, tilt)
        els.append(line(p_bot[0], p_bot[1], p_top[0], p_top[1], stroke=p["stroke"], sw=1.5, role="contour"))
        v_cmds = []
        t_cmds = []
        for k in range(n_veins):
            u = 0.18 + 0.66 * k / max(1, n_veins - 1)
            ym = 96.0 - u * 70.0
            span = w_half * math.sin(math.pi * (0.12 + 0.78 * u)) * 0.85
            for side in (-1.0, 1.0):
                s0 = rot_pt(64.0, 64.0, 64.0, ym, tilt)
                s1 = rot_pt(64.0, 64.0, 64.0 + side * span, ym - 9.0, tilt)
                v_cmds.append(f"M {fmt(s0[0])} {fmt(s0[1])} L {fmt(s1[0])} {fmt(s1[1])}")
                sm = rot_pt(64.0, 64.0, 64.0 + side * span * 0.55, ym - 5.0, tilt)
                st = rot_pt(64.0, 64.0, 64.0 + side * span * 0.75, ym - 12.0, tilt)
                t_cmds.append(f"M {fmt(sm[0])} {fmt(sm[1])} L {fmt(st[0])} {fmt(st[1])}")
        els.append(path(" ".join(v_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(path(" ".join(t_cmds), fill="none", stroke=q["stroke"], sw=0.9, role="detail"))
    elif mode == "palmate":
        # 5- or 7-lobe palmate leaf with radiating primary veins from sinus
        lobes = 5 if sub_v % 2 == 0 else 7
        span_deg = 235.0 + sub_v * 11.0
        pts = []
        for i in range(lobes * 6):
            ang = math.radians(-90.0 + (i / (lobes * 6) - 0.5) * span_deg)
            phase = (i % 6) / 6.0
            r = (20.0 + sub_v * 1.1) + (21.5 - sub_v * 0.6) * math.sin(math.pi * phase) ** 1.3
            pts.append((cl(64.0 + r * math.cos(ang)), cl(70.0 + r * math.sin(ang))))
        els.append(path(pts_to_d(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 110.0, 64.0, 70.0, stroke=p["stroke"], sw=1.5, role="contour"))
        v_cmds = []
        for k in range(lobes):
            ang = math.radians(-90.0 + ((k + 0.5) / lobes - 0.5) * 240.0)
            ex, ey = cl(64.0 + 38.0 * math.cos(ang)), cl(70.0 + 38.0 * math.sin(ang))
            v_cmds.append(f"M 64 70 L {fmt(ex)} {fmt(ey)}")
            for f in (0.45, 0.72):
                bx, by = 64.0 + 38.0 * f * math.cos(ang), 70.0 + 38.0 * f * math.sin(ang)
                for d_ang in (-0.45, 0.45):
                    tx, ty = cl(bx + 8.0 * math.cos(ang + d_ang)), cl(by + 8.0 * math.sin(ang + d_ang))
                    v_cmds.append(f"M {fmt(bx)} {fmt(by)} L {fmt(tx)} {fmt(ty)}")
        els.append(path(" ".join(v_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    elif mode == "parallel":
        # Monocot grass/maize parallel venation with transverse commissural cross-veins
        w_half = 25.0 + sub_v * 2.6
        blade_d = (
            f"M {fmt(64 - w_half * 0.42)} 108 C {fmt(64 - w_half * 1.02)} 82 {fmt(64 - w_half * 0.96)} 46 64 18 "
            f"C {fmt(64 + w_half * 0.96)} 46 {fmt(64 + w_half * 1.02)} 82 {fmt(64 + w_half * 0.42)} 108 Z"
        )
        els.append(path(blade_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        v_cmds = []
        c_cmds = []
        for k in range(-3, 4):
            frac = k / 3.5
            x_mid = 64.0 + frac * w_half * 0.85
            x_base = 64.0 + frac * w_half * 0.36
            v_cmds.append(f"M {fmt(x_base)} 107 Q {fmt(x_mid)} 64 64 20")
            if k < 3:
                for row in range(3 + (idx % 3)):
                    yy = 40.0 + row * 14.0
                    xl = 64.0 + frac * w_half * (0.72 - abs(yy - 64.0) * 0.008)
                    xr = 64.0 + ((k + 1) / 3.5) * w_half * (0.72 - abs(yy - 64.0) * 0.008)
                    c_cmds.append(f"M {fmt(xl)} {fmt(yy)} L {fmt(xr)} {fmt(yy)}")
        els.append(path(" ".join(v_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path(" ".join(c_cmds), fill="none", stroke=q["stroke"], sw=0.85, role="detail"))
    elif mode == "dichotomous":
        # Ginkgo-like fan blade with dichotomous open-forking venation
        notch = 5.0 + sub_v * 3.5
        fan_d = (
            f"M 64 90 L 22 46 Q 42 18 64 {fmt(22 + notch)} Q 86 18 106 46 Z"
        )
        els.append(path(fan_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 110.0, 64.0, 88.0, stroke=p["stroke"], sw=1.5, role="contour"))
        d_cmds = []
        # 3 levels of clean binary branching
        def _branch(x: float, y: float, ang_deg: float, length: float, depth: int) -> None:
            if depth == 0:
                return
            rad = math.radians(ang_deg)
            nx, ny = cl(x + length * math.cos(rad)), cl(y + length * math.sin(rad))
            d_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(nx)} {fmt(ny)}")
            spread = 16.0 if depth == 3 else (11.0 if depth == 2 else 7.0)
            _branch(nx, ny, ang_deg - spread, length * 0.78, depth - 1)
            _branch(nx, ny, ang_deg + spread, length * 0.78, depth - 1)

        _branch(64.0, 88.0, -112.0, 22.0, 3)
        _branch(64.0, 88.0, -68.0, 22.0, 3)
        els.append(path(" ".join(d_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    else:
        # Deeply lobed oak/Arabidopsis leaf with anastomosing secondary arcs
        n_lobes = 3 + (sub_v % 3)
        lobe_amp = 21.0 + sub_v * 1.8
        pts = [(64.0, 102.0)]
        for side in (-1.0, 1.0):
            seq = range(n_lobes) if side < 0 else range(n_lobes - 1, -1, -1)
            for k in seq:
                yb = 90.0 - k * (64.0 / n_lobes)
                ym = yb - 32.0 / n_lobes
                w_lobe = lobe_amp + 9.0 * math.sin(math.pi * (k + 0.5) / n_lobes)
                pts.append((cl(64.0 + side * w_lobe * 0.45), cl(yb)))
                pts.append((cl(64.0 + side * w_lobe), cl(ym)))
            if side < 0:
                pts.append((64.0, 19.0))
        els.append(path(pts_to_d(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 110.0, 64.0, 21.0, stroke=p["stroke"], sw=1.45, role="contour"))
        v_cmds = []
        for k in range(n_lobes):
            ym = 86.0 - k * (60.0 / n_lobes)
            w_lobe = 20.0 + 8.0 * math.sin(math.pi * (k + 0.5) / n_lobes)
            for side in (-1.0, 1.0):
                v_cmds.append(f"M 64 {fmt(ym + 4)} Q {fmt(64 + side * w_lobe * 0.5)} {fmt(ym)} {fmt(cl(64 + side * w_lobe * 0.85))} {fmt(ym - 8)}")
        els.append(path(" ".join(v_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    # Hydraulic flow, midrib basal petiole collar & lamina areole detail markers
    els.append(circle(64.0, 106.0, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(circle(64.0, 64.0 + ((idx % 7) - 3) * 3.8, 2.3, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
    els.append(circle(64.0 + ((idx % 5) - 2) * 5.2, 48.0 + (idx % 4) * 4.0, 1.9, fill=q["tint"], stroke=q["stroke"], sw=0.9, role="detail"))
    els.append(circle(64.0 - ((idx % 5) - 2) * 5.2, 76.0 - (idx % 4) * 3.5, 1.8, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(line(56.0, 108.0, 72.0, 108.0, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# ===========================================================================
# GROUP 2: CHLOROPLAST ULTRASTRUCTURE & LIGHT REACTIONS (Archetypes 05-08)
# ===========================================================================

def render_05_chloroplast_ultrastructure(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Chloroplast double-membrane organelle with stacked grana, stroma lamellae, starch & cpDNA."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    plastid = prm.get("plastid", "chloroplast")  # chloroplast, etioplast, amyloplast, chromoplast
    n_grana = prm.get("n_grana", 3 + (idx % 3))
    stack_h = prm.get("stack", 4 + (idx % 4))
    has_starch = prm.get("starch", idx % 2 == 0)
    has_cpdna = prm.get("cpdna", idx % 3 != 1)
    rx = 46.5 - (idx % 5) * 1.4
    ry = 26.5 + ((idx * 3) % 7) * 1.35

    els: List[str] = []
    # Double envelope membrane (outer + inner)
    els.append(ellipse(64.0, 64.0, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(ellipse(64.0, 64.0, rx - 3.8, ry - 3.6, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="contour"))
    els.append(ellipse(64.0, 64.0, rx - 4.8, ry - 4.6, fill=p["tint"], stroke="none"))

    if plastid == "etioplast":
        # Paracrystalline prolamellar body lattice + prothylakoid extensions & ribosomes
        grid_cmds = []
        for gx in range(-2, 3):
            for gy in range(-1, 2):
                cx = 64.0 + gx * 8.5
                cy = 64.0 + gy * 8.5 + (4.2 if gx % 2 else 0.0)
                grid_cmds.append(f"M {fmt(cx - 3.8)} {fmt(cy)} L {fmt(cx)} {fmt(cy - 3.8)} L {fmt(cx + 3.8)} {fmt(cy)} L {fmt(cx)} {fmt(cy + 3.8)} Z")
        els.append(path(" ".join(grid_cmds), fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
        els.append(line(28.0, 60.0, 44.0, 60.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(28.0, 68.0, 44.0, 68.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(84.0, 60.0, 100.0, 60.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(84.0, 68.0, 100.0, 68.0, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(64.0, 44.0 + (idx % 3) * 1.5, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(64.0, 84.0 - (idx % 3) * 1.5, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
    elif plastid == "amyloplast":
        # Concentric semi-crystalline starch grains filling stroma
        n_gr = 2 + (idx % 3)
        for k in range(n_gr):
            gx = 46.0 + k * (36.0 / max(1, n_gr - 1))
            gy = 64.0 + (-5.0 if k % 2 == 0 else 5.0)
            grx = 12.0 - n_gr * 1.0
            gry = 9.0 - n_gr * 0.6
            els.append(ellipse(gx, gy, grx, gry, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(gx, gy, grx * 0.6, gry * 0.6, fill="none", stroke=r["shade"], sw=0.9, role="detail"))
            els.append(circle(gx - 1.5, gy, 1.5, fill=r["stroke"], stroke="none"))
    elif plastid == "chromoplast":
        # Carotenoid fibril crystals & plastoglobule lipid droplets
        for k in range(4 + (idx % 3)):
            cx = 36.0 + k * (56.0 / max(1, 3 + (idx % 3)))
            cy = 56.0 + (k % 2) * 14.0
            els.append(path(f"M {fmt(cx - 5.5)} {fmt(cy + 3)} L {fmt(cx)} {fmt(cy - 6)} L {fmt(cx + 5.5)} {fmt(cy + 3)} Z", fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        globs = [(40.0 + k * 10.0, 74.0 - (k % 3) * 8.0, 2.5 + (k % 2) * 0.7) for k in range(5)]
        els.append(batched_circles_path(globs, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(64.0, 44.0, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    else:
        # Stroma lamellae connecting thylakoid grana
        g_xs = [36.0 + k * (56.0 / max(1, n_grana - 1)) for k in range(n_grana)]
        g_ys = [64.0 + (-5.5 if k % 2 == 0 else 5.5) + ((idx % 3) - 1) * 1.5 for k in range(n_grana)]
        lam_cmds = []
        for k in range(n_grana - 1):
            lam_cmds.append(f"M {fmt(g_xs[k] + 5)} {fmt(g_ys[k] - 2)} L {fmt(g_xs[k + 1] - 5)} {fmt(g_ys[k + 1] - 2)}")
            lam_cmds.append(f"M {fmt(g_xs[k] + 5)} {fmt(g_ys[k] + 3)} L {fmt(g_xs[k + 1] - 5)} {fmt(g_ys[k + 1] + 3)}")
        els.append(path(" ".join(lam_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))

        # Grana stacks (batched rounded thylakoid discs)
        disc_boxes = []
        for gx, gy in zip(g_xs, g_ys):
            total_h = stack_h * 3.2
            for s in range(stack_h):
                dy = gy - 0.5 * total_h + s * 3.2
                disc_boxes.append((gx - 6.2, dy, 12.4, 2.4))
        els.append(batched_rects_path(disc_boxes, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))

        # Starch granule(s)
        if has_starch:
            sx = 78.0 if n_grana % 2 == 1 else 48.0
            sy = 78.0 if (idx % 2 == 0) else 49.0
            els.append(ellipse(sx, sy, 8.5, 5.2, fill=WHITE_LUMEN, stroke=r["stroke"], sw=1.1, role="detail"))
            els.append(ellipse(sx, sy, 5.0, 2.8, fill=r["tint"], stroke=r["shade"], sw=0.85, role="detail"))

        # Circular cpDNA nucleoid ring + plastoglobules
        if has_cpdna:
            nx = 46.0 if (idx % 2 == 0) else 80.0
            ny = 48.0 if (idx % 2 == 0) else 79.0
            els.append(circle(nx, ny, 4.2, fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
            els.append(circle(nx, ny, 2.3, fill="none", stroke=q["base"], sw=0.9, role="detail"))

        # Plastoglobules (lipid droplets) & outer-envelope TOC/TIC import pores
        pgs = [(32.0 + (idx % 4) * 3.0, 72.0, 1.9), (94.0 - (idx % 3) * 3.0, 56.0, 1.8)]
        els.append(batched_circles_path(pgs, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(circle(64.0 - 12.0, 64.0 - ry + 2.0, 1.8, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(64.0 + 12.0, 64.0 + ry - 2.0, 1.8, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))

    return els


def render_06_thylakoid_z_scheme(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Thylakoid photosynthetic ETC: lipid_bilayer + PSII, PQ, Cyt b6f, PC, PSI, ATP synthase."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    s = sec_pal(pal, 3)
    mode = prm.get("mode", ("linear", "cyclic", "npq", "state2", "inhibited")[idx % 5])
    sub_v = idx // 5
    curve = prm.get("curve", -5.0 + sub_v * 2.5)
    y_mid = 60.0 + sub_v * 2.0

    els: List[str] = []
    # Curvature-consistent thylakoid lipid bilayer with gaps for PSII, Cyt b6f, PSI, ATP synthase
    gaps = [(22.0, 36.0), (47.0, 57.0), (68.0, 80.0), (92.0, 105.0)]
    els.extend(
        lipid_bilayer(
            16.0, 112.0, y_mid, 9.0, p,
            curve=curve, head_r=1.8, draw_tails=True,
            gap_ranges=gaps, max_heads_per_leaflet=14,
        )
    )

    # PSII complex + Mn4CaO5 oxygen-evolving complex on luminal side
    els.append(rect(23.0, y_mid - 13.0, 12.0, 26.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(29.0, y_mid + 15.5, 4.8, 3.0, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
    # Photon arrow striking PSII
    els.append(path(wavy_line_d(18.0, 24.0, 27.0, y_mid - 16.0, amp=2.0, cycles=2.5), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    els.append(arrow_head(27.0, y_mid - 15.0, math.atan2(y_mid - 39.0, 9.0), 3.4, fill=r["stroke"]))

    # Mobile Plastoquinone (PQ) in hydrophobic membrane core
    els.append(circle(41.5, y_mid, 3.2, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))

    # Cytochrome b6f dimer
    els.append(rect(48.0, y_mid - 12.0, 8.5, 24.0, rx=3.0, fill=q["base"], stroke=q["stroke"], sw=1.3, role="contour"))
    # Luminal Plastocyanin (PC) shuttle
    els.append(circle(62.5, y_mid + 16.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))

    # PSI complex + Ferredoxin on stromal side
    els.append(rect(69.0, y_mid - 14.0, 10.5, 26.0, rx=3.5, fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(circle(84.5, y_mid - 18.0, 3.2, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
    # Second photon arrow striking PSI
    els.append(path(wavy_line_d(63.0, 22.0, 72.5, y_mid - 16.0, amp=2.0, cycles=2.5), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    els.append(arrow_head(72.5, y_mid - 15.5, math.atan2(y_mid - 38.0, 9.5), 3.4, fill=r["stroke"]))

    # CF0-CF1 ATP synthase (membrane F0 rotor + stalk + stromal F1 catalytic head)
    els.append(rect(94.5, y_mid - 9.0, 8.0, 18.0, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(97.0, y_mid - 18.0, 3.0, 9.5, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(ellipse(98.5, y_mid - 24.0, 7.5, 5.8, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))

    # Pathway-specific electron / proton flux arrows
    if mode == "linear":
        els.extend(curved_arrow(34.0, y_mid - 2.0, 41.5, y_mid - 8.0, 48.0, y_mid - 2.0, stroke=p["stroke"], sw=1.1, head_size=3.0))
        els.extend(curved_arrow(55.0, y_mid + 12.0, 62.5, y_mid + 23.0, 70.0, y_mid + 12.0, stroke=q["stroke"], sw=1.1, head_size=3.0))
        els.extend(straight_arrow(98.5, y_mid + 26.0, 98.5, y_mid + 12.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
    elif mode == "cyclic":
        # Cyclic electron flow: Fd -> Cyt b6f -> PC -> PSI
        els.extend(curved_arrow(84.0, y_mid - 22.0, 68.0, y_mid - 34.0, 52.5, y_mid - 14.0, stroke=r["stroke"], sw=1.25, dash="3 2", head_size=3.4))
        els.extend(straight_arrow(52.0, y_mid - 14.0, 52.0, y_mid + 24.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(98.5, y_mid + 26.0, 98.5, y_mid + 12.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
    elif mode == "npq":
        # Thermal NPQ dissipation waves leaving PSII LHCII
        els.append(path(wavy_line_d(29.0, y_mid - 14.0, 42.0, 22.0, amp=2.6, cycles=3.0), fill="none", stroke=s["stroke"], sw=1.25, role="detail"))
        els.append(arrow_head(42.0, 22.0, math.atan2(22.0 - (y_mid - 14.0), 13.0), 3.4, fill=s["stroke"]))
        els.extend(straight_arrow(52.0, y_mid - 14.0, 52.0, y_mid + 24.0, stroke=q["stroke"], sw=1.15, head_size=3.0))
    elif mode == "state2":
        # LHCII migrating from PSII toward PSI (phosphorylated state transition)
        els.append(ellipse(41.5, y_mid - 18.0, 5.2, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.extend(curved_arrow(32.0, y_mid - 18.0, 52.0, y_mid - 29.0, 71.0, y_mid - 18.0, stroke=p["stroke"], sw=1.25, head_size=3.5))
    else:
        # Herbicide / inhibitor block at QB site (X marker on PQ transfer)
        els.append(line(38.0, y_mid - 6.0, 45.0, y_mid + 6.0, stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(line(45.0, y_mid - 6.0, 38.0, y_mid + 6.0, stroke=s["stroke"], sw=1.45, role="contour"))
        els.extend(straight_arrow(29.0, y_mid + 29.0, 29.0, y_mid + 19.5, stroke=q["stroke"], sw=1.15, head_size=3.0))
    return els


def render_07_light_harvesting_antenna(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Top-down PSII-LHCII / PSI-LHCI supercomplex antenna ring with FRET funneling."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    n_trimers = prm.get("trimers", 4 + (idx % 5))
    dimer_core = prm.get("dimer", idx % 2 == 0)
    rot0 = (idx * 17.0) % 360.0
    funnel_in = prm.get("funnel_in", idx % 4 != 3)

    els: List[str] = []
    # Membrane halo backdrop
    els.append(circle(64.0, 64.0, 44.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.2, role="contour"))

    # Peripheral LHCII trimers (3-lobed triangles/rosettes arranged around core)
    ring_r = 28.0 + (idx % 3) * 1.6
    trimer_dots: List[Tuple[float, float, float]] = []
    fret_cmds: List[str] = []
    for i in range(n_trimers):
        ang = math.radians(rot0 + 360.0 * i / n_trimers)
        tx = 64.0 + ring_r * math.cos(ang)
        ty = 64.0 + ring_r * math.sin(ang)
        els.append(circle(tx, ty, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        for k in range(3):
            ka = ang + math.radians(k * 120.0)
            trimer_dots.append((tx + 3.4 * math.cos(ka), ty + 3.4 * math.sin(ka), 2.1))
        # FRET energy transfer vector toward reaction center (or outward quenching)
        if funnel_in:
            sx = 64.0 + (ring_r - 7.5) * math.cos(ang)
            sy = 64.0 + (ring_r - 7.5) * math.sin(ang)
            ex = 64.0 + 13.5 * math.cos(ang)
            ey = 64.0 + 13.5 * math.sin(ang)
            fret_cmds.append(f"M {fmt(sx)} {fmt(sy)} L {fmt(ex)} {fmt(ey)}")
        else:
            sx = 64.0 + (ring_r + 6.5) * math.cos(ang)
            sy = 64.0 + (ring_r + 6.5) * math.sin(ang)
            ex = 64.0 + 42.0 * math.cos(ang)
            ey = 64.0 + 42.0 * math.sin(ang)
            fret_cmds.append(f"M {fmt(sx)} {fmt(sy)} L {fmt(ex)} {fmt(ey)}")
    els.append(batched_circles_path(trimer_dots, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(path(" ".join(fret_cmds), fill="none", stroke=r["stroke"], sw=1.1, role="detail", dash="2.5 2"))

    # Central Reaction Center core (PSII dimer vs PSI monomer/trimer)
    if dimer_core:
        els.append(ellipse(57.5, 64.0, 8.0, 12.0, fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(70.5, 64.0, 8.0, 12.0, fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(circle(57.5, 64.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(circle(70.5, 64.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    else:
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 14.0, 6, rot_deg=rot0), fill=q["base"], stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 64.0, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.05, role="detail"))
    return els


def render_08_redox_z_potential_diagram(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Photosynthetic redox potential Z-scheme plot (Em vs reaction coordinate)."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    cyclic = prm.get("cyclic", idx % 3 == 1)
    shift = (idx - 12.0) * 0.55
    x_shift = ((idx % 7) - 3.0) * 0.65
    alt_sink = prm.get("alt_sink", idx % 4 == 2)

    els: List[str] = []
    els.extend(axes_frame(20.0, 104.0, 108.0, 20.0, stroke=p["stroke"], ticks=4))

    # Z-scheme energy-level vertices
    p_oec = (27.0, cl(95.0 + shift * 0.35, 88.0, 100.0))
    p_680 = (36.0 + x_shift * 0.4, cl(92.0 + shift * 0.25, 85.0, 99.0))
    p_680_star = (36.0 + x_shift * 0.4, cl(32.0 + shift * 0.8, 22.0, 42.0))
    p_qa = (48.0 + x_shift * 0.5, cl(51.0 + shift * 0.45, 42.0, 58.0))
    p_pq = (58.0 + x_shift * 0.5, cl(59.0 - shift * 0.35, 52.0, 66.0))
    p_b6f = (66.0, cl(68.0 + shift * 0.3, 62.0, 74.0))
    p_pc = (74.0 - x_shift * 0.4, cl(78.0 - shift * 0.35, 70.0, 85.0))
    p_700 = (78.0 - x_shift * 0.4, cl(76.0 - shift * 0.3, 68.0, 84.0))
    p_700_star = (78.0 - x_shift * 0.4, cl(25.0 + shift * 0.45, 20.0, 34.0))
    p_fd = (93.0, cl(38.0 - shift * 0.4, 30.0, 46.0))
    p_nadph = (105.0, cl(46.0 + shift * 0.35, 38.0, 54.0))

    # Zero-volt reference line
    els.append(line(20.0, 62.0, 108.0, 62.0, stroke=p["base"], sw=0.9, role="detail", dash="3 2.5"))

    # Horizontal redox bars at key carriers
    bar_cmds = []
    for bx, by in (p_680, p_680_star, p_pq, p_pc, p_700, p_700_star, p_nadph):
        bar_cmds.append(f"M {fmt(cl(bx - 4.0))} {fmt(cl(by))} L {fmt(cl(bx + 4.0))} {fmt(cl(by))}")
    els.append(path(" ".join(bar_cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Two upward photon excitation jumps (PSII & PSI)
    els.extend(straight_arrow(p_680[0], p_680[1] - 2.0, p_680_star[0], p_680_star[1] + 2.0, stroke=r["stroke"], sw=1.45, head_size=4.2))
    els.extend(straight_arrow(p_700[0], p_700[1] - 2.0, p_700_star[0], p_700_star[1] + 2.0, stroke=r["stroke"], sw=1.45, head_size=4.2))

    # Downhill electron transport path (Z diagonal & terminal reduction)
    els.append(polyline([p_oec, p_680], stroke=q["stroke"], sw=1.2, role="detail"))
    els.append(polyline([p_680_star, p_qa, p_pq, p_b6f, p_pc, p_700], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(polyline([p_700_star, p_fd, p_nadph], stroke=q["stroke"], sw=1.45, role="contour"))
    els.append(arrow_head(p_nadph[0], p_nadph[1], math.atan2(p_nadph[1] - p_fd[1], p_nadph[0] - p_fd[0]), 3.8, fill=q["stroke"]))

    # Carrier nodes
    nodes = [
        (p_oec[0], p_oec[1], 2.5),
        (p_qa[0], p_qa[1], 2.5),
        (p_pq[0], p_pq[1], 2.8),
        (p_b6f[0], p_b6f[1], 3.0),
        (p_pc[0], p_pc[1], 2.5),
        (p_fd[0], p_fd[1], 2.8),
    ]
    els.append(batched_circles_path(nodes, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))

    # Optional cyclic loop (Fd -> PQ) or Mehler O2 alternative sink
    if cyclic:
        els.extend(curved_arrow(p_fd[0] - 2.0, p_fd[1] + 3.0, 74.0, 56.0, p_pq[0] + 3.0, p_pq[1] - 2.0, stroke=r["stroke"], sw=1.2, dash="3 2", head_size=3.5))
    if alt_sink:
        els.extend(curved_arrow(p_fd[0] + 1.0, p_fd[1] + 3.0, 102.0, 62.0, 96.0, 82.0, stroke=q["shade"], sw=1.15, dash="2.5 2", head_size=3.4))
        els.append(circle(96.0, 86.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    return els


# ===========================================================================
# GROUP 3: CARBON FIXATION, CALVIN CYCLE & CARBOXYSOMES (Archetypes 09-12)
# ===========================================================================

def render_09_calvin_benson_cycle(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Calvin-Benson-Bassham 3-phase ring (Carboxylation, Reduction, Regeneration) + triose export."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    rot = prm.get("rot", -90.0 + idx * 7.5)
    export_dir = prm.get("export", ("bottom", "right", "both")[idx % 3])
    n_c_dots = prm.get("c_dots", 3 + (idx % 4))
    trx_reg = prm.get("trx", idx % 3 == 0)

    els: List[str] = []
    cx, cy, rad = 64.0, 64.0, 27.5
    # 3 curved phase arcs (Carboxylation 100 deg, Reduction 110 deg, Regeneration 115 deg)
    phases = [
        (rot, rot + 100.0, p["stroke"], 1.55),
        (rot + 115.0, rot + 225.0, q["stroke"], 1.55),
        (rot + 240.0, rot + 345.0, r["stroke"], 1.55),
    ]
    for a0, a1, col, sw in phases:
        pts = []
        for k in range(18):
            a = math.radians(a0 + (a1 - a0) * k / 17.0)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        els.append(path(pts_to_d(pts, closed=False), fill="none", stroke=col, sw=sw, role="contour"))
        a_end = math.radians(a1)
        tang = a_end + 0.5 * math.pi
        els.append(arrow_head(cx + rad * math.cos(a_end), cy + rad * math.sin(a_end), tang, 4.0, fill=col))

    # Three major intermediate metabolite nodes (RuBP 5C, 3-PGA 3C, G3P 3C)
    node_angles = [rot - 8.0, rot + 108.0, rot + 232.0]
    node_pals = [p, q, r]
    for ang_d, npal, n_c in zip(node_angles, node_pals, (5, 3, n_c_dots)):
        a = math.radians(ang_d)
        nx, ny = cl(cx + rad * math.cos(a)), cl(cy + rad * math.sin(a))
        els.append(circle(nx, ny, 9.0, fill=npal["tint"], stroke=npal["stroke"], sw=1.35, role="contour"))
        # Carbon atom bead chain inside each metabolite node
        c_pts = []
        for c in range(min(5, n_c)):
            off = (c - 0.5 * (min(5, n_c) - 1)) * 2.8
            c_pts.append((nx + off, ny, 1.15))
        els.append(batched_circles_path(c_pts, fill=npal["shade"], stroke="none"))

    # CO2 entry arrow at Carboxylation top
    a_co2 = math.radians(rot + 18.0)
    els.extend(
        straight_arrow(
            cl(cx + (rad + 14.5) * math.cos(a_co2), 18.0, 110.0),
            cl(cy + (rad + 14.5) * math.sin(a_co2), 18.0, 110.0),
            cl(cx + (rad + 4.0) * math.cos(a_co2), 18.0, 110.0),
            cl(cy + (rad + 4.0) * math.sin(a_co2), 18.0, 110.0),
            stroke=p["stroke"], sw=1.25, head_size=3.4,
        )
    )

    # ATP / NADPH input energy chevrons into Reduction & Regeneration
    for e_ang in (rot + 165.0, rot + 292.0):
        ea = math.radians(e_ang)
        ex, ey = cl(cx + (rad + 13.0) * math.cos(ea), 20.0, 108.0), cl(cy + (rad + 13.0) * math.sin(ea), 20.0, 108.0)
        ix, iy = cl(cx + (rad + 4.0) * math.cos(ea), 20.0, 108.0), cl(cy + (rad + 4.0) * math.sin(ea), 20.0, 108.0)
        els.append(circle(ex, ey, 3.6, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(line(ex, ey, ix, iy, stroke=r["stroke"], sw=1.05, role="detail"))

    # Triose phosphate (G3P) export branch to sucrose/starch
    if export_dir in ("bottom", "both"):
        els.extend(straight_arrow(cx, cy + rad + 2.0, cx, 108.0, stroke=q["stroke"], sw=1.35, head_size=4.0))
        els.append(polygon(regular_polygon_pts(cx, 106.0, 4.5, 6), fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    if export_dir in ("right", "both"):
        els.extend(straight_arrow(cx + rad + 2.0, cy + 8.0, 109.0, cy + 16.0, stroke=r["stroke"], sw=1.25, head_size=3.6))

    # Central RuBisCO / Thioredoxin regulatory hub
    els.append(circle(cx, cy, 10.5 if trx_reg else 8.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(polygon(regular_polygon_pts(cx, cy, 5.5, 8 if trx_reg else 6), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_10_rubisco_photorespiration(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """RuBisCO L8S8 hexadecamer OR 3-organelle C2 photorespiratory cycle (Chl-Perox-Mito)."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    view = prm.get("view", "rubisco" if idx % 2 == 0 else "c2_cycle")

    els: List[str] = []
    if view == "rubisco":
        # Symmetric L8S8 RuBisCO hexadecamer (8 large core subunits + 4 top / 4 bottom small subunits)
        rot0 = (idx * 7.0) % 45.0
        o2_compete = prm.get("o2_compete", idx % 4 == 2)
        els.append(circle(64.0, 64.0, 34.0 + (idx % 5) * 1.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # 8 large catalytic subunits (L8) arranged in an octagonal ring
        l_pts: List[Tuple[float, float, float]] = []
        s_pts: List[Tuple[float, float, float]] = []
        for k in range(8):
            a = math.radians(rot0 + k * 45.0)
            lx, ly = 64.0 + 23.0 * math.cos(a), 64.0 + 23.0 * math.sin(a)
            els.append(ellipse(lx, ly, 8.2, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            l_pts.append((64.0 + 14.5 * math.cos(a), 64.0 + 14.5 * math.sin(a), 2.0))
        for k in range(4):
            a = math.radians(rot0 + 22.5 + k * 90.0)
            s_pts.append((64.0 + 10.5 * math.cos(a), 64.0 + 10.5 * math.sin(a), 4.6))
        els.append(batched_circles_path(l_pts, fill=p["shade"], stroke="none"))
        els.append(batched_circles_path(s_pts, fill=q["base"], stroke=q["stroke"], sw=1.05, role="contour"))
        els.append(circle(64.0, 64.0, 5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))

        # Competing CO2 (carboxylation) vs O2 (oxygenation) entry vectors
        els.extend(straight_arrow(18.0, 26.0, 36.0, 40.0, stroke=p["stroke"], sw=1.3, head_size=3.6))
        els.append(circle(20.0, 24.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        if o2_compete:
            els.extend(straight_arrow(110.0, 26.0, 92.0, 40.0, stroke=r["stroke"], sw=1.3, dash="3 2", head_size=3.6))
            els.append(circle(108.0, 24.0, 3.2, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    else:
        # Three-organelle C2 Photorespiration cycle: Chloroplast (top), Peroxisome (mid-right), Mitochondrion (bottom-left)
        bypass = prm.get("bypass", idx % 5 == 4)
        # 1. Chloroplast (top)
        els.append(ellipse(64.0, 30.0, 34.0, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(48.0, 26.0, 12.0, 8.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(66.0, 26.0, 12.0, 8.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # 2. Peroxisome (middle right)
        sub_k = idx // 2
        px = 88.0 - (sub_k % 5) * 2.2
        py_p = 63.0 + (sub_k % 4) * 2.0
        els.append(circle(px, py_p, 14.5 + (sub_k % 3) * 1.0, fill=r["tint"], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(polygon(regular_polygon_pts(px, py_p, 6.2, 4, rot_deg=30.0 + sub_k * 8.0), fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # 3. Mitochondrion (bottom left with cristae)
        mx = 42.0 + (sub_k % 5) * 2.0
        els.append(ellipse(mx, 94.0, 24.0, 13.0, fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
        cristae = f"M {fmt(mx - 16)} 94 L {fmt(mx - 10)} 87 L {fmt(mx - 4)} 100 L {fmt(mx + 2)} 87 L {fmt(mx + 8)} 100 L {fmt(mx + 15)} 94"
        els.append(path(cristae, fill="none", stroke=q["stroke"], sw=1.05, role="detail"))

        # Metabolite shuttle arrows (Glycolate -> Perox, Glycine -> Mito, Serine -> Perox, Glycerate -> Chloroplast)
        els.extend(curved_arrow(82.0, 41.0, 92.0, 46.0, px + 2.0, 50.0, stroke=p["stroke"], sw=1.25, head_size=3.5))
        els.extend(curved_arrow(px - 11.0, 78.0, 74.0, 92.0, mx + 23.0, 93.0, stroke=r["stroke"], sw=1.25, head_size=3.5))
        els.extend(curved_arrow(mx + 14.0, 83.0, 62.0, 74.0, px - 15.0, 66.0, stroke=q["stroke"], sw=1.2, dash="3 2", head_size=3.4))
        els.extend(curved_arrow(px - 14.0, 56.0, 50.0, 52.0, 48.0, 43.0, stroke=p["shade"], sw=1.25, head_size=3.5))

        if bypass:
            # Synthetic intra-chloroplast photorespiratory bypass shortcut
            els.extend(curved_arrow(52.0, 38.0, 64.0, 46.0, 76.0, 38.0, stroke=q["stroke"], sw=1.35, head_size=3.6))
        else:
            # CO2 / NH3 release arrow from mitochondrion
            els.extend(straight_arrow(mx - 20.0, 96.0, 17.0, 106.0, stroke=r["stroke"], sw=1.15, head_size=3.2))
    return els


def render_11_carboxysome_ccm(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Cyanobacterial icosahedral carboxysome OR algal pyrenoid CO2-concentrating microcompartment."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    kind = prm.get("kind", "beta" if idx % 3 == 0 else ("alpha" if idx % 3 == 1 else "pyrenoid"))
    rot = prm.get("rot", -90.0 + idx * 9.5)
    n_rings = prm.get("rings", 2 + (idx % 2))

    els: List[str] = []
    cx, cy = 64.0, 64.0
    if kind == "pyrenoid":
        # Algal pyrenoid: starch plate sheath enclosing RuBisCO condensate pierced by thylakoid tubules
        r_out = 38.0 - (idx % 3) * 1.5
        r_in = 27.0 - (idx % 3) * 1.0
        n_plates = 6 + (idx % 4)
        for k in range(n_plates):
            a0 = math.radians(rot + 360.0 * k / n_plates + 4.0)
            a1 = math.radians(rot + 360.0 * (k + 1) / n_plates - 4.0)
            p1 = (cl(cx + r_in * math.cos(a0)), cl(cy + r_in * math.sin(a0)))
            p2 = (cl(cx + r_out * math.cos(a0)), cl(cy + r_out * math.sin(a0)))
            am = 0.5 * (a0 + a1)
            pm = (cl(cx + (r_out + 2.5) * math.cos(am)), cl(cy + (r_out + 2.5) * math.sin(am)))
            p3 = (cl(cx + r_out * math.cos(a1)), cl(cy + r_out * math.sin(a1)))
            p4 = (cl(cx + r_in * math.cos(a1)), cl(cy + r_in * math.sin(a1)))
            els.append(path(pts_to_d([p1, p2, pm, p3, p4], closed=True), fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, r_in - 1.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Thylakoid tubule network traversing pyrenoid matrix
        els.append(path(f"M 18 {fmt(cy - 6)} Q 64 {fmt(cy - 12)} 110 {fmt(cy - 6)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(f"M 18 {fmt(cy + 6)} Q 64 {fmt(cy + 12)} 110 {fmt(cy + 6)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Phase-separated RuBisCO droplets
        rubs = []
        for k in range(8 + (idx % 4)):
            a = math.radians(k * (360.0 / (8 + (idx % 4))) + rot)
            rr = 14.0 if k % 2 == 0 else 7.0
            rubs.append((cx + rr * math.cos(a), cy + rr * math.sin(a), 3.1))
        els.append(batched_circles_path(rubs, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        # Faceted icosahedral protein shell (CcmK/CsoS1 hexamers + CcmL pentamers)
        r_shell = 37.0 if kind == "beta" else 33.0
        outer_pts = regular_polygon_pts(cx, cy, r_shell, 6, rot_deg=rot)
        inner_pts = regular_polygon_pts(cx, cy, r_shell - 4.5, 6, rot_deg=rot)
        els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(polygon(inner_pts, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="contour"))
        # Facet triangulation ribs (icosahedral 3D projection)
        tri_pts = regular_polygon_pts(cx, cy, r_shell * 0.56, 3, rot_deg=rot + (0.0 if kind == "beta" else 60.0))
        facet_cmds = [pts_to_d(tri_pts, closed=True)]
        for i in range(6):
            ox, oy = outer_pts[i]
            tx, ty = tri_pts[i // 2]
            facet_cmds.append(f"M {fmt(ox)} {fmt(oy)} L {fmt(tx)} {fmt(ty)}")
        els.append(path(" ".join(facet_cmds), fill="none", stroke=p["base"], sw=0.95, role="detail"))

        # Packed RuBisCO hexadecamers + carbonic anhydrase (CA) dots inside lumen
        rub_dots: List[Tuple[float, float, float]] = [(cx, cy, 3.6)]
        ca_dots: List[Tuple[float, float, float]] = []
        for ring in range(1, n_rings + 1):
            cnt = 6 * ring
            rr = 11.0 * ring
            if rr > r_shell - 8.5:
                continue
            for k in range(cnt):
                a = math.radians(rot + 360.0 * k / cnt)
                if (k + idx) % 4 == 0:
                    ca_dots.append((cx + rr * math.cos(a), cy + rr * math.sin(a), 2.3))
                else:
                    rub_dots.append((cx + rr * math.cos(a), cy + rr * math.sin(a), 3.1))
        els.append(batched_circles_path(rub_dots, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        if ca_dots:
            els.append(batched_circles_path(ca_dots, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))

        # Pentameric vertex caps (CcmL)
        verts = [(vx, vy, 2.5) for vx, vy in outer_pts]
        els.append(batched_circles_path(verts, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))

        # HCO3- selective influx arrows across shell pores
        for a_deg in (rot + 30.0, rot + 150.0, rot + 270.0):
            a = math.radians(a_deg)
            sx, sy = cl(cx + (r_shell + 11.5) * math.cos(a)), cl(cy + (r_shell + 11.5) * math.sin(a))
            ex, ey = cl(cx + (r_shell - 1.5) * math.cos(a)), cl(cy + (r_shell - 1.5) * math.sin(a))
            els.extend(straight_arrow(sx, sy, ex, ey, stroke=q["stroke"], sw=1.2, head_size=3.2))
    return els


def render_12_carbon_isotope_flux(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Photosynthetic A-Ci, light-response (AQ), Farquhar Vcmax/Jmax/TPU & C3 vs C4 curves."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("aci", "light", "c3_vs_c4", "temp_opt", "isotope")[idx % 5])
    sub_v = idx // 5
    sat = 0.64 + sub_v * 0.08
    comp = 24.0 + sub_v * 3.2 + (idx % 3) * 1.2

    els: List[str] = []
    els.extend(axes_frame(20.0, 98.0, 108.0, 20.0, stroke=p["stroke"], ticks=4))
    # Zero assimilation baseline (compensation level) + subtle scientific grid reference lines
    y_zero = 86.0
    els.append(line(20.0, y_zero, 108.0, y_zero, stroke=p["base"], sw=0.95, role="detail", dash="3 2"))
    els.append(line(20.0, 54.0, 108.0, 54.0, stroke=TISSUE_BORDER, sw=0.85, role="detail", dash="2 3"))
    els.append(line(64.0, 20.0, 64.0, 98.0, stroke=TISSUE_BORDER, sw=0.85, role="detail", dash="2 3"))
    els.append(circle(102.0, 26.0, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(circle(95.0, 26.0, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))

    def _curve_pts(fn: Callable[[float], float], x_start: float = 22.0, x_end: float = 106.0, n: int = 24) -> List[Tuple[float, float]]:
        out = []
        for i in range(n + 1):
            u = i / n
            x = x_start + u * (x_end - x_start)
            y = cl(fn(u), 21.0, 102.0)
            out.append((x, y))
        return out

    if mode == "aci":
        # Farquhar-von Caemmerer-Berry: Wc (Rubisco), Wj (RuBP regen), Wp (TPU)
        wc = _curve_pts(lambda u: y_zero + 10.0 - 95.0 * (u / (u + 0.35)))
        wj = _curve_pts(lambda u: y_zero + 8.0 - 74.0 * sat * (u / (u + 0.14)))
        env = [(x, max(y1, y2)) for (x, y1), (_, y2) in zip(wc, wj)]
        els.append(path(pts_to_d(wc), fill="none", stroke=q["base"], sw=1.05, role="detail", dash="3 2"))
        els.append(path(pts_to_d(wj), fill="none", stroke=r["base"], sw=1.05, role="detail", dash="2 2"))
        els.append(path(pts_to_d(env), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(comp, y_zero, 3.0, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        # Transition inflection marker (Wc -> Wj)
        els.append(circle(58.0 + (idx % 4) * 3.0, 48.0 - (idx % 3) * 3.0, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "c3_vs_c4":
        # Steep early-saturating C4 curve vs lower-slope higher-Gamma* C3 curve
        c4_pts = _curve_pts(lambda u: y_zero + 4.0 - 68.0 * sat * (1.0 - math.exp(-7.0 * u)))
        c3_pts = _curve_pts(lambda u: y_zero + 11.0 - 62.0 * sat * (1.0 - math.exp(-2.4 * u)))
        els.append(path(pts_to_d(c4_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(pts_to_d(c3_pts), fill="none", stroke=q["stroke"], sw=1.45, role="contour", dash="4 2"))
        els.append(circle(c4_pts[4][0], c4_pts[4][1], 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(c3_pts[14][0], c3_pts[14][1], 2.8, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == "light":
        # Rectangular hyperbola light-response curve + dark respiration Rd + photoinhibition downturn
        photoinhib = (idx % 3 == 2)
        pts = _curve_pts(
            lambda u: y_zero + 11.0 - 70.0 * sat * (u / (u + 0.18)) + (12.0 * max(0.0, u - 0.65) ** 2 if photoinhib else 0.0)
        )
        # Shaded quantum-yield triangle under initial linear slope
        tri = [(22.0, y_zero), (42.0, y_zero), (42.0, cl(pts[6][1], 22.0, 96.0))]
        els.append(polygon(tri, fill=p["tint"], stroke="none"))
        els.append(path(pts_to_d(pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Saturating asymptote line
        els.append(line(20.0, cl(pts[-1][1]), 108.0, cl(pts[-1][1]), stroke=r["stroke"], sw=1.0, role="detail", dash="3 2"))
        els.append(circle(22.0, cl(pts[0][1]), 2.6, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == "temp_opt":
        # Thermal optimum bell curves (C3 cooler optimum vs C4 warmer optimum)
        t_c3 = _curve_pts(lambda u: y_zero + 4.0 - 60.0 * sat * math.exp(-((u - 0.44) / 0.24) ** 2))
        t_c4 = _curve_pts(lambda u: y_zero + 4.0 - 66.0 * sat * math.exp(-((u - 0.68) / 0.22) ** 2))
        els.append(path(pts_to_d(t_c3), fill="none", stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(path(pts_to_d(t_c4), fill="none", stroke=r["stroke"], sw=1.5, role="contour"))
        els.append(circle(t_c3[11][0], t_c3[11][1], 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(circle(t_c4[16][0], t_c4[16][1], 3.0, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
    else:
        # Delta-13C bimodal isotopic distribution (C3 ~ -28 permil vs C4 ~ -13 permil + CAM intermediate)
        c3_pk = _curve_pts(lambda u: 96.0 - 66.0 * math.exp(-((u - 0.28) / 0.11) ** 2))
        c4_pk = _curve_pts(lambda u: 96.0 - 58.0 * sat * math.exp(-((u - 0.74) / 0.10) ** 2))
        cam_pk = _curve_pts(lambda u: 96.0 - 34.0 * math.exp(-((u - 0.52) / 0.15) ** 2))
        els.append(path(pts_to_d([(22.0, 96.0)] + c3_pk + [(106.0, 96.0)], closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(pts_to_d([(22.0, 96.0)] + c4_pk + [(106.0, 96.0)], closed=True), fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(path(pts_to_d(cam_pk), fill="none", stroke=q["stroke"], sw=1.2, role="detail", dash="3 2"))
    return els


# ===========================================================================
# GROUP 4: STOMATA, CELL WALL & PLASMODESMATA (Archetypes 13-16)
# ===========================================================================

def render_13_stomatal_guard_cells(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Stomatal guard cell mechanics: kidney dicot or dumbbell grass cells, microfibrils & pore."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    shape = prm.get("shape", "dumbbell" if idx % 4 == 3 else "kidney")
    aperture = prm.get("aperture", [0.8, 3.0, 5.5, 8.2, 10.5][idx % 5])
    subsidiary = prm.get("subsidiary", idx % 3 != 0)
    ion_dir = prm.get("ion_dir", "in" if aperture >= 5.0 else "out")
    rot = prm.get("rot", -10.0 + (idx % 5) * 5.0)

    els: List[str] = []
    cx, cy = 64.0, 64.0
    # Background epidermal pavement frame
    els.append(rect(16.5, 16.5, 95.0, 95.0, rx=10.0, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.2, role="contour"))

    # Optional flanking subsidiary cells
    if subsidiary:
        els.append(ellipse(33.0, 64.0, 14.0, 34.0, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        els.append(ellipse(95.0, 64.0, 14.0, 34.0, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    # Stomatal pore lumen
    if aperture > 1.2:
        els.append(ellipse(cx, cy, aperture, 22.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))

    if shape == "dumbbell":
        # Poaceae / grass dumbbell-shaped guard cells (bulbous poles + rigid narrow central canal)
        for side in (-1.0, 1.0):
            gx = cx + side * (aperture + 5.5)
            pts = [
                (gx - side * 2.5, 34.0),
                (gx + side * 8.0, 32.0),
                (gx + side * 9.5, 44.0),
                (gx + side * 4.5, 52.0),
                (gx + side * 4.5, 76.0),
                (gx + side * 9.5, 84.0),
                (gx + side * 8.0, 96.0),
                (gx - side * 2.5, 94.0),
                (gx - side * 2.5, 78.0),
                (gx - side * 1.5, 64.0),
                (gx - side * 2.5, 50.0),
            ]
            rpts = [rot_pt(cx, cy, x, y, rot * 0.3) for x, y in pts]
            els.append(path(pts_to_d(rpts, closed=True), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(circle(gx + side * 3.0, 39.0, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(circle(gx + side * 3.0, 89.0, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        # Classic dicot kidney-shaped guard cells with thickened ventral inner walls & radial microfibrils
        fib_cmds: List[str] = []
        chl_dots: List[Tuple[float, float, float]] = []
        for side in (-1.0, 1.0):
            # Build crescent kidney polygon
            outer = []
            inner = []
            for k in range(13):
                t = -0.5 * math.pi + math.pi * k / 12.0
                ox = cx + side * (aperture * 0.35 + 24.0 * math.cos(t))
                oy = cy + 33.0 * math.sin(t)
                ix = cx + side * (aperture + 3.0 * (1.0 - math.cos(t)))
                iy = cy + 25.0 * math.sin(t)
                outer.append(rot_pt(cx, cy, ox, oy, rot))
                inner.append(rot_pt(cx, cy, ix, iy, rot))
                if 2 <= k <= 10 and k % 2 == 0:
                    fib_cmds.append(f"M {fmt(inner[-1][0])} {fmt(inner[-1][1])} L {fmt(outer[-1][0])} {fmt(outer[-1][1])}")
                if k in (3, 6, 9):
                    mx = 0.5 * (outer[-1][0] + inner[-1][0])
                    my = 0.5 * (outer[-1][1] + inner[-1][1])
                    chl_dots.append((mx, my, 2.2))
            els.append(path(pts_to_d(outer + list(reversed(inner)), closed=True), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
            # Thickened ventral inner lip
            els.append(path(pts_to_d(inner), fill="none", stroke=p["stroke"], sw=1.7, role="contour"))
        els.append(path(" ".join(fib_cmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))
        els.append(batched_circles_path(chl_dots, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Ion / osmotic H2O / K+ / ABA flux arrows
    if ion_dir == "in":
        els.extend(straight_arrow(20.0, 64.0, 38.0, 64.0, stroke=q["stroke"], sw=1.25, head_size=3.5))
        els.extend(straight_arrow(108.0, 64.0, 90.0, 64.0, stroke=q["stroke"], sw=1.25, head_size=3.5))
    else:
        els.extend(straight_arrow(40.0, 64.0, 21.0, 64.0, stroke=r["stroke"], sw=1.25, head_size=3.5))
        els.extend(straight_arrow(88.0, 64.0, 107.0, 64.0, stroke=r["stroke"], sw=1.25, head_size=3.5))
    return els


def render_14_plant_cell_wall_fibrils(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Plant cell wall: cellulose microfibrils, hemicellulose tethers, pectin matrix & CSC on bilayer."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    wall_type = prm.get("wall", ("primary", "secondary", "csc_synthase", "pectin_eggbox")[idx % 4])
    n_fib = prm.get("n_fib", 4 + (idx % 3))
    tilt = prm.get("tilt", -18.0 + (idx % 5) * 9.0)

    els: List[str] = []
    # Pectin matrix backdrop slab
    els.append(rect(16.5, 18.0, 95.0, 56.0, rx=4.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.25, role="contour"))

    if wall_type == "secondary":
        # Crossed polylamellate S1/S2/S3 cellulose microfibril layers + lignin aromatic rings
        for layer, (y0, y1, ang) in enumerate(((20.0, 36.0, 25.0), (38.0, 54.0, -25.0), (56.0, 72.0, 15.0))):
            cmds = []
            for k in range(n_fib + 2):
                x0 = 20.0 + k * (86.0 / (n_fib + 1))
                dx = math.tan(math.radians(ang + tilt * 0.25)) * (y1 - y0)
                cmds.append(f"M {fmt(cl(x0, 18, 110))} {fmt(y0)} L {fmt(cl(x0 + dx, 18, 110))} {fmt(y1)}")
            col = p["stroke"] if layer != 1 else r["stroke"]
            els.append(path(" ".join(cmds), fill="none", stroke=col, sw=1.55, role="contour"))
        # Lignin phenolic crosslink hexagons
        for hx, hy in ((34.0, 37.0), (64.0, 55.0), (94.0, 37.0)):
            els.append(polygon(regular_polygon_pts(hx, hy, 4.5, 6), fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif wall_type == "pectin_eggbox":
        # Zig-zag homogalacturonan pectin chains chelating Ca2+ ions in egg-box junctions
        sub_v = idx // 4
        n_rows = 2 if sub_v % 2 == 0 else 3
        amp_p = 2.4 + (idx % 7) * 0.35
        for row in range(n_rows):
            y_base = (34.0 if n_rows == 2 else 28.0) + row * (24.0 if n_rows == 2 else 18.0)
            z1, z2 = [], []
            ca_dots = []
            for k in range(8 + (idx % 4)):
                x = 22.0 + k * (84.0 / (7 + (idx % 4)))
                dy = amp_p if k % 2 == 0 else -amp_p
                z1.append((x, y_base - 4.0 + dy))
                z2.append((x, y_base + 4.0 - dy))
                if k % 2 == 1:
                    ca_dots.append((x, y_base, 1.9 + (idx % 5) * 0.16))
            els.append(polyline(z1, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(polyline(z2, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(batched_circles_path(ca_dots, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    else:
        # Primary wall: cellulose microfibril rods + hemicellulose cross-tethers + pectin wavy matrix
        for k in range(n_fib):
            fy = 24.0 + k * (44.0 / max(1, n_fib - 1))
            els.append(rect(20.0, fy - 2.2, 88.0, 4.4, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Hemicellulose xyloglucan cross-bridges
        teth = []
        for k in range(n_fib - 1):
            y1 = 24.0 + k * (44.0 / max(1, n_fib - 1))
            y2 = 24.0 + (k + 1) * (44.0 / max(1, n_fib - 1))
            for m in range(4):
                tx = 28.0 + m * 22.0 + ((k + idx) % 3) * 4.0
                teth.append(f"M {fmt(tx)} {fmt(y1)} Q {fmt(tx + 5)} {fmt(0.5 * (y1 + y2))} {fmt(tx - 2)} {fmt(y2)}")
        els.append(path(" ".join(teth), fill="none", stroke=r["stroke"], sw=1.05, role="detail"))
        # Pectin wavy gel strand
        els.append(path(wavy_line_d(20.0, 46.0, 108.0, 46.0, amp=3.5 + (idx % 5) * 0.3, cycles=3.4 + idx * 0.14), fill="none", stroke=q["stroke"], sw=1.0, role="detail", dash="3 2"))

    # Underlying plasma membrane (lipid_bilayer) + optional Cellulose Synthase Complex (CSC) hexamer rosette
    csc_x = 64.0 + ((idx % 5) - 2) * 7.0
    gaps = [(csc_x - 8.5, csc_x + 8.5)] if wall_type == "csc_synthase" else ()
    els.extend(lipid_bilayer(16.5, 111.5, 89.0, 7.5, q, curve=0.0, head_r=1.7, gap_ranges=gaps, max_heads_per_leaflet=14))
    if wall_type == "csc_synthase":
        els.append(polygon(regular_polygon_pts(csc_x, 89.0, 7.8, 6), fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.extend(straight_arrow(csc_x, 81.0, csc_x + 12.0, 68.0, stroke=p["stroke"], sw=1.25, head_size=3.4))
    # Cortical microtubule rail beneath plasma membrane
    els.append(rect(18.0, 103.0, 92.0, 5.2, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
    return els


def render_15_plasmodesmata_channel(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Plasmodesmata symplasmic bridge: cell walls, middle lamella, desmotubule ER, callose collar."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    branched = prm.get("branched", idx % 3 == 2)
    callose_closed = prm.get("closed", idx % 4 == 1)
    pore_h = (6.6 + idx * 0.14) if callose_closed else (12.2 + idx * 0.22)
    cargo_n = 3 + (idx % 5)
    col_r = (4.6 + idx * 0.08) if callose_closed else (2.4 + idx * 0.07)

    els: List[str] = []
    # Adjoining left & right plant cell cytoplasm zones
    els.append(rect(16.5, 18.0, 22.0, 92.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(89.5, 18.0, 22.0, 92.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Upper & lower thick cell wall blocks framing the plasmodesma pore
    y_top_end = 64.0 - pore_h
    y_bot_start = 64.0 + pore_h
    els.append(rect(38.5, 18.0, 51.0, y_top_end - 18.0, rx=2.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(38.5, y_bot_start, 51.0, 110.0 - y_bot_start, rx=2.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.35, role="contour"))
    # Central pectin middle lamella line
    els.append(line(64.0, 18.0, 64.0, y_top_end, stroke=r["stroke"], sw=1.3, role="detail", dash="3 2"))
    els.append(line(64.0, y_bot_start, 64.0, 110.0, stroke=r["stroke"], sw=1.3, role="detail", dash="3 2"))

    # Cytoplasmic sleeve channel
    els.append(rect(36.0, y_top_end, 56.0, 2.0 * pore_h, fill=WHITE_LUMEN, stroke="none"))
    # Plasma membrane continuous lining
    els.append(line(38.5, y_top_end, 89.5, y_top_end, stroke=q["stroke"], sw=1.45, role="contour"))
    els.append(line(38.5, y_bot_start, 89.5, y_bot_start, stroke=q["stroke"], sw=1.45, role="contour"))

    # Central axial desmotubule (appressed ER continuous with cortical ER cisternae on both sides)
    dt_h = 3.2 if not callose_closed else 2.2
    els.append(rect(32.0, 64.0 - dt_h, 64.0, 2.0 * dt_h, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
    # Cortical ER cisternae left & right
    els.append(rect(22.0, 44.0, 10.0, 40.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
    els.append(rect(96.0, 44.0, 10.0, 40.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))

    # Branched secondary plasmodesma H/Y canal variant
    if branched:
        els.append(path("M 64 60 L 76 42 L 89.5 42", fill="none", stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(path("M 64 68 L 76 86 L 89.5 86", fill="none", stroke=q["stroke"], sw=1.4, role="contour"))

    # Callose (beta-1,3-glucan) neck sphincter collars
    for cx_c in (41.0, 87.0):
        els.append(ellipse(cx_c, y_top_end + 1.5, col_r, 3.2, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(ellipse(cx_c, y_bot_start - 1.5, col_r, 3.2, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))

    # Symplasmic cargo molecules & directional trafficking arrow (or blocked X)
    if not callose_closed:
        cargo = [(44.0 + k * (40.0 / max(1, cargo_n - 1)), 64.0 - 0.55 * pore_h, 2.0) for k in range(cargo_n)]
        els.append(batched_circles_path(cargo, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.extend(straight_arrow(44.0, 64.0 + 0.58 * pore_h, 84.0, 64.0 + 0.58 * pore_h, stroke=p["stroke"], sw=1.2, head_size=3.4))
    else:
        els.append(line(59.0, 59.0, 69.0, 69.0, stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(line(69.0, 59.0, 59.0, 69.0, stroke=r["stroke"], sw=1.45, role="contour"))
    return els


def render_16_plant_cell_vacuole_turgor(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Plant cell turgor, tonoplast central vacuole, plasmolysis states & Hechtian strands."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    state = prm.get("state", ("turgid", "flaccid", "incipient", "convex_plasmolysis", "concave_plasmolysis")[idx % 5])
    sides = 6 if idx % 3 != 2 else 8
    rot = -90.0 if sides == 6 else -67.5

    els: List[str] = []
    cx, cy = 64.0, 64.0
    # Rigid outer & inner cell wall polygon
    wall_out = regular_polygon_pts(cx, cy, 44.0, sides, rot_deg=rot)
    wall_in = regular_polygon_pts(cx, cy, 38.5, sides, rot_deg=rot)
    els.append(polygon(wall_out, fill=TISSUE_BG, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(polygon(wall_in, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="contour"))

    # Protoplast & central vacuole geometry per osmotic state
    if state == "turgid":
        els.append(polygon(regular_polygon_pts(cx, cy, 36.5, sides, rot_deg=rot), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(cx - 2.0, cy + 2.0, 24.5, 22.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        # Outward turgor pressure arrows
        for a_deg in (0, 90, 180, 270):
            a = math.radians(a_deg + (idx % 4) * 10.0)
            els.extend(straight_arrow(cx + 15.0 * math.cos(a), cy + 15.0 * math.sin(a), cx + 31.0 * math.cos(a), cy + 31.0 * math.sin(a), stroke=q["stroke"], sw=1.2, head_size=3.2))
        nuc_pos = (cx + 21.0, cy - 16.0)
    elif state == "flaccid":
        els.append(polygon(regular_polygon_pts(cx, cy, 35.0, sides, rot_deg=rot), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(cx, cy, 19.0, 16.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        nuc_pos = (cx + 18.0, cy - 15.0)
    elif state == "incipient":
        els.append(circle(cx, cy, 30.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(cx - 2.0, cy + 2.0, 15.5, 13.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        nuc_pos = (cx + 15.0, cy - 12.0)
    elif state == "convex_plasmolysis":
        # Shrunk spherical protoplast detached from wall + Hechtian tethers
        hecht = []
        for vx, vy in wall_in:
            ang = math.atan2(vy - cy, vx - cx)
            px, py = cx + 21.0 * math.cos(ang), cy + 21.0 * math.sin(ang)
            hecht.append(f"M {fmt(px)} {fmt(py)} L {fmt(vx)} {fmt(vy)}")
        els.append(path(" ".join(hecht), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="2 2"))
        els.append(circle(cx, cy, 21.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx - 2.0, cy + 2.0, 10.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        # Outward osmotic H2O efflux arrows
        els.extend(straight_arrow(cx + 16.0, cy, cx + 33.0, cy, stroke=r["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(cx - 16.0, cy, cx - 33.0, cy, stroke=r["stroke"], sw=1.2, head_size=3.2))
        nuc_pos = (cx + 10.0, cy - 9.0)
    else:
        # Concave plasmolysis: scalloped star-like protoplast anchored at wall plasmodesmata points
        pts = []
        for i in range(sides * 2):
            a = math.radians(rot + 180.0 * i / sides)
            rr = 34.0 if i % 2 == 0 else 17.0
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        els.append(path(pts_to_d(pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 9.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        nuc_pos = (cx + 9.0, cy - 8.0)

    # Nucleus, tonoplast proton pumps & peripheral chloroplasts
    els.append(circle(nuc_pos[0], nuc_pos[1], 5.0, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
    els.append(circle(nuc_pos[0] + 1.0, nuc_pos[1] - 0.5, 1.8, fill=r["stroke"], stroke="none"))
    els.append(circle(cx - 12.0, cy + 12.0, 2.1, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
    els.append(circle(cx + 10.0, cy + 14.0, 2.0, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
    chl_r = 28.0 if state in ("turgid", "flaccid") else 16.5
    chls = [
        (cx + chl_r * math.cos(math.radians(30 + k * 75 + idx * 9)), cy + chl_r * math.sin(math.radians(30 + k * 75 + idx * 9)), 2.2)
        for k in range(4)
    ]
    els.append(batched_circles_path(chls, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


# ===========================================================================
# GROUP 5: ROOTS, VASCULAR TRANSPORT & RHIZOSPHERE SYMBIOSIS (Archetypes 17-22)
# ===========================================================================

def render_17_root_tip_zonation(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Longitudinal root tip: root cap + statoliths, QC/RAM, elongation, root hairs & lateral root."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    bend = prm.get("bend", 0.0 if idx % 3 != 2 else (-16.0 + (idx % 5) * 2.5 if idx % 2 == 0 else 16.0 - (idx % 5) * 2.5))
    lateral = prm.get("lateral", idx % 4 == 1)
    n_hairs = prm.get("hairs", 4 + (idx % 5))
    hair_base = 12.0 + (idx % 7) * 1.5
    zone_shift = ((idx % 5) - 2) * 1.8

    els: List[str] = []
    cx = 64.0
    # Outer root silhouette (tapered cylinder ending in rounded parabolic apex)
    tip_x = cl(cx + bend, 36.0, 92.0)
    root_d = (
        f"M 46 18 L 46 66 Q {fmt(46 + bend * 0.4)} 94 {fmt(tip_x)} 109 "
        f"Q {fmt(82 + bend * 0.4)} 94 82 66 L 82 18 Z"
    )
    els.append(path(root_d, fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))

    # Central vascular stele cylinder running down to elongation/meristem border
    stele_d = f"M 57 18 L 57 76 Q {fmt(57 + bend * 0.25)} 84 {fmt(64 + bend * 0.45)} 87 Q {fmt(71 + bend * 0.25)} 84 71 76 L 71 18 Z"
    els.append(path(stele_d, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
    els.append(line(61.5, 18.0, 61.5, 76.0, stroke=q["stroke"], sw=0.95, role="detail"))
    els.append(line(66.5, 18.0, 66.5, 76.0, stroke=r["stroke"], sw=0.95, role="detail"))

    # Zone divider dashed lines (Maturation | Elongation | Meristem | Root Cap)
    z_cmds = []
    for zy in (46.0 + zone_shift, 74.0 + zone_shift * 0.6, 92.0):
        z_cmds.append(f"M 46 {fmt(zy)} L 82 {fmt(zy)}")
    els.append(path(" ".join(z_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))

    # Quiescent center (QC) & RAM dividing cells
    qc_x = cl(cx + bend * 0.55, 44.0, 84.0)
    els.append(ellipse(qc_x, 89.0, 5.2, 3.6, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
    # Root cap columella with gravitropic amyloplast statoliths
    cap_d = f"M {fmt(cl(50 + bend * 0.4))} 92 Q {fmt(tip_x)} 110 {fmt(cl(78 + bend * 0.4))} 92 Z"
    els.append(path(cap_d, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    statoliths = [
        (qc_x - 4.0, 97.0, 1.4),
        (qc_x, 99.0, 1.4),
        (qc_x + 4.0, 97.0, 1.4),
        (qc_x - 2.0, 102.5, 1.4),
        (qc_x + 2.0, 102.5, 1.4),
    ]
    els.append(batched_circles_path(statoliths, fill=p["stroke"], stroke="none"))

    # Epidermal root hairs in maturation zone
    hair_cmds = []
    for k in range(n_hairs):
        hy = 21.0 + k * (24.0 / max(1, n_hairs - 1))
        hlen = hair_base + (k % 3) * 3.5
        hair_cmds.append(f"M 46 {fmt(hy)} Q {fmt(46 - hlen * 0.6)} {fmt(hy - 2)} {fmt(cl(46 - hlen))} {fmt(hy + 1)}")
        hair_cmds.append(f"M 82 {fmt(hy + 2)} Q {fmt(82 + hlen * 0.6)} {fmt(hy)} {fmt(cl(82 + hlen))} {fmt(hy + 3)}")
    els.append(path(" ".join(hair_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    # Optional emerging lateral root primordium from pericycle
    if lateral:
        lat_d = "M 71 54 Q 90 54 102 64 Q 90 71 71 67 Z"
        els.append(path(lat_d, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Gravity vector or auxin fountain arrow
    if abs(bend) > 1.0:
        els.extend(straight_arrow(24.0, 74.0, 24.0, 104.0, stroke=r["stroke"], sw=1.25, head_size=3.6))
    return els


def render_18_casparian_strip_endodermis(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Root transverse radial cross-section: Casparian strip barrier, stele & apoplastic/symplasmic routes."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    arms = prm.get("arms", (2, 3, 4, 5, 6)[idx % 5])  # diarch..hexarch xylem stele
    pathway = prm.get("pathway", ("both", "apoplastic_blocked", "symplasmic", "suberin_lamella")[idx % 4])
    rot = (idx * 11.0) % 90.0

    els: List[str] = []
    cx, cy = 64.0, 64.0
    # Concentric root tissue rings: Epidermis -> Cortex -> Endodermis -> Pericycle/Stele
    els.append(circle(cx, cy, 44.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, 38.5, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    # Endodermis ring
    endo_r = 25.5
    els.append(circle(cx, cy, endo_r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    # Pericycle inner stele ring
    stele_r = 19.5
    els.append(circle(cx, cy, stele_r, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))

    # Radial cell-wall dividers across endodermis + highlighted Casparian strip lignin/suberin dots
    rad_cmds = []
    casp_dots: List[Tuple[float, float, float]] = []
    n_endo = 12 + (idx % 4)
    for k in range(n_endo):
        a = math.radians(rot + 360.0 * k / n_endo)
        x1, y1 = cx + stele_r * math.cos(a), cy + stele_r * math.sin(a)
        x2, y2 = cx + endo_r * math.cos(a), cy + endo_r * math.sin(a)
        rad_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        xm, ym = cx + 0.5 * (stele_r + endo_r) * math.cos(a), cy + 0.5 * (stele_r + endo_r) * math.sin(a)
        casp_dots.append((xm, ym, 1.9))
    els.append(path(" ".join(rad_cmds), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(batched_circles_path(casp_dots, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
    if pathway == "suberin_lamella":
        els.append(dashed_circle(cx, cy, 0.5 * (stele_r + endo_r), fill="none", stroke=r["stroke"], sw=1.5, role="contour", dash="4 2"))

    # Xylem star arms (diarch / triarch / tetrarch / pentarch / hexarch) + alternating phloem clusters
    xylem_pts = []
    phloem_dots: List[Tuple[float, float, float]] = []
    for k in range(arms * 2):
        a = math.radians(rot + 180.0 * k / arms)
        rr = 14.0 if k % 2 == 0 else 5.0
        xylem_pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        if k % 2 == 1:
            phloem_dots.append((cx + 11.5 * math.cos(a), cy + 11.5 * math.sin(a), 2.5))
    els.append(polygon(xylem_pts, fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
    els.append(batched_circles_path(phloem_dots, fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))

    # Radial water/solute transport pathways (apoplastic blocked at Casparian strip vs symplasmic continuous)
    if pathway in ("both", "apoplastic_blocked"):
        els.extend(straight_arrow(17.0, 56.0, 38.0, 58.0, stroke=r["stroke"], sw=1.3, head_size=3.4))
        els.append(line(39.0, 54.0, 39.0, 62.0, stroke=r["stroke"], sw=1.6, role="contour"))
    if pathway in ("both", "symplasmic"):
        els.extend(straight_arrow(17.0, 72.0, 52.0, 68.0, stroke=q["stroke"], sw=1.35, head_size=3.6))
    return els


def render_19_xylem_transpiration_pull(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Xylem vessel/tracheid cohesion-tension transport, lignified wall thickenings & embolism."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    wall = prm.get("wall", ("annular", "helical", "scalariform", "bordered_pit")[idx % 4])
    embolism = prm.get("embolism", idx % 3 == 2)
    n_vessels = prm.get("vessels", 2 if idx % 4 != 0 else 1)
    plate_off = (idx - 12.0) * 0.45
    ring_n = 5 + (idx % 5)

    els: List[str] = []
    v_xs = [64.0] if n_vessels == 1 else [46.0, 82.0]
    vw = 24.0 if n_vessels == 1 else 20.0

    for vi, vx in enumerate(v_xs):
        # Vessel lumen & lignified secondary walls
        is_cavitated = embolism and vi == len(v_xs) - 1
        lumen_col = WHITE_LUMEN if is_cavitated else q["tint"]
        els.append(rect(vx - 0.5 * vw, 19.0, vw, 90.0, rx=3.5, fill=lumen_col, stroke=p["stroke"], sw=1.55, role="contour"))
        # Perforation plates separating stacked vessel elements
        for py in (48.0 + plate_off, 80.0 - plate_off):
            els.append(line(vx - 0.5 * vw, py, vx + 0.5 * vw, py, stroke=p["stroke"], sw=1.25, role="detail", dash="3 2"))

        # Secondary cell wall lignified thickening pattern
        pat_cmds = []
        if wall == "annular":
            for k in range(ring_n + 2):
                yy = 23.0 + k * (82.0 / (ring_n + 1))
                pat_cmds.append(f"M {fmt(vx - 0.5 * vw)} {fmt(yy)} Q {fmt(vx)} {fmt(yy + 2.5)} {fmt(vx + 0.5 * vw)} {fmt(yy)}")
            els.append(path(" ".join(pat_cmds), fill="none", stroke=p["shade"], sw=1.25, role="detail"))
        elif wall == "helical":
            for k in range(ring_n + 1):
                yy = 23.0 + k * (76.0 / ring_n)
                pat_cmds.append(f"M {fmt(vx - 0.5 * vw)} {fmt(yy)} L {fmt(vx + 0.5 * vw)} {fmt(cl(yy + 9.0, 20.0, 108.0))}")
            els.append(path(" ".join(pat_cmds), fill="none", stroke=p["shade"], sw=1.25, role="detail"))
        elif wall == "scalariform":
            for k in range(ring_n + 3):
                yy = 23.0 + k * (82.0 / (ring_n + 2))
                pat_cmds.append(f"M {fmt(vx - 0.5 * vw + 2.5)} {fmt(yy)} L {fmt(vx + 0.5 * vw - 2.5)} {fmt(yy)}")
            els.append(path(" ".join(pat_cmds), fill="none", stroke=p["shade"], sw=1.35, role="detail"))
        else:
            # Bordered pits (torus-margo / gymnosperm & angiosperm intervessel pits)
            pits = [(vx + (-3.8 if k % 2 == 0 else 3.8), 25.0 + k * (76.0 / (ring_n + 1)), 2.2 + (idx % 4) * 0.18) for k in range(ring_n + 2)]
            els.append(batched_circles_path(pits, fill=TISSUE_BG, stroke=p["stroke"], sw=0.95, role="detail"))

        if is_cavitated:
            # Air-seeded embolism gas bubble expanding inside cavitated conduit
            els.append(ellipse(vx, 64.0, vw * 0.36, 16.0, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
            els.append(circle(vx, 40.0, 3.8, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
            els.append(circle(vx, 88.0, 3.2, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
        else:
            # Upward cohesion-tension transpiration pull vector + H-bonded water chain
            els.extend(straight_arrow(vx, 102.0, vx, 25.0, stroke=q["stroke"], sw=1.4, head_size=4.0))

    # Inter-vessel lateral pit water detour arrow when one vessel is embolized
    if embolism and n_vessels == 2:
        els.extend(curved_arrow(72.0, 74.0, 64.0, 68.0, 56.0, 64.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
    # Transpiration vapor waves & water meniscus droplets at top leaf interface
    els.append(path(wavy_line_d(52.0, 17.5, 76.0, 17.5, amp=1.5, cycles=2.5), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
    els.append(circle(46.0, 18.0, 1.8, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
    els.append(circle(82.0, 18.0, 1.8, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
    return els


def render_20_phloem_pressure_flow(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Phloem Munch pressure-flow: sieve tube, perforated sieve plates, companion cells & xylem."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    direction = prm.get("dir", "down" if idx % 4 != 3 else "up")
    plugged = prm.get("plugged", idx % 5 == 4)
    n_plates = 2 + (idx % 2)
    p_shift = ((idx % 7) - 3) * 1.8
    n_pores = 3 + (idx % 4)

    els: List[str] = []
    # Parallel xylem conduit (left) supplying osmotic water
    els.append(rect(22.0, 18.0, 14.0, 92.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
    els.extend(straight_arrow(29.0, 100.0, 29.0, 26.0, stroke=q["stroke"], sw=1.2, head_size=3.4))

    # Central phloem sieve-tube element column
    els.append(rect(46.0, 18.0, 26.0, 92.0, rx=3.5, fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour"))
    # Perforated sieve plates
    plate_ys = [46.0 + p_shift, 82.0 - p_shift] if n_plates == 2 else [38.0 + p_shift * 0.6, 64.0 + p_shift * 0.5, 89.0 - p_shift * 0.6]
    for py in plate_ys:
        els.append(rect(46.0, py - 2.0, 26.0, 4.0, fill=p["tint"], stroke=r["stroke"], sw=1.1, role="detail"))
        pores = [(50.0 + k * (18.0 / max(1, n_pores - 1)), py, 1.1) for k in range(n_pores)]
        els.append(batched_circles_path(pores, fill=r["stroke"] if plugged else WHITE_LUMEN, stroke="none"))

    # Flanking companion cells (source top-right, sink bottom-right) with nuclei
    els.append(rect(76.0, 20.0, 16.0, 38.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(84.0, 39.0, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(rect(76.0, 70.0, 16.0, 38.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(84.0, 89.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Source leaf sucrose loading & sink unloading hexagons
    els.append(polygon(regular_polygon_pts(104.0, 34.0, 5.5, 6), fill=r["base"], stroke=r["stroke"], sw=1.05, role="detail"))
    els.append(polygon(regular_polygon_pts(104.0, 92.0, 5.5, 6), fill=r["base"], stroke=r["stroke"], sw=1.05, role="detail"))
    els.extend(straight_arrow(98.0, 34.0, 73.0, 34.0, stroke=r["stroke"], sw=1.2, head_size=3.2))
    els.extend(straight_arrow(73.0, 92.0, 98.0, 92.0, stroke=r["stroke"], sw=1.2, head_size=3.2))

    # Lateral osmotic water entry (top) & return (bottom) between xylem and phloem
    els.extend(straight_arrow(36.0, 34.0, 46.0, 34.0, stroke=q["stroke"], sw=1.2, head_size=3.0))
    els.extend(straight_arrow(46.0, 92.0, 36.0, 92.0, stroke=q["stroke"], sw=1.2, head_size=3.0))

    # Hydrostatic bulk-flow arrow inside sieve tube
    if not plugged:
        if direction == "down":
            els.extend(straight_arrow(59.0, 28.0, 59.0, 100.0, stroke=r["stroke"], sw=1.45, head_size=4.2))
        else:
            els.extend(straight_arrow(59.0, 100.0, 59.0, 28.0, stroke=r["stroke"], sw=1.45, head_size=4.2))
    else:
        # Callose / P-protein wound plug
        els.append(ellipse(59.0, plate_ys[0], 9.0, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def render_21_arbuscular_mycorrhiza(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Arbuscular mycorrhizal (AM) branching arbuscule in cortical cell OR ectomycorrhizal Hartig net."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    kind = prm.get("kind", "ecm" if idx % 4 == 3 else "am")
    depth = prm.get("depth", 3 if idx % 2 == 0 else 4)
    has_spore = prm.get("spore", idx % 3 != 0)
    spread = 19.0 + idx * 0.55

    els: List[str] = []
    if kind == "ecm":
        # Ectomycorrhizal root cross-section with thick fungal mantle & intercellular Hartig net
        els.append(circle(64.0, 64.0, 41.0, fill=r["tint"], stroke=r["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 64.0, 33.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.25, role="contour"))
        # Cortical cells separated by fungal Hartig net webs
        cells = []
        n_c = 8 + (idx % 4)
        for k in range(n_c):
            a = math.radians(k * (360.0 / n_c) + (idx * 11.0))
            cells.append((64.0 + 24.0 * math.cos(a), 64.0 + 24.0 * math.sin(a), 5.4))
        els.append(batched_circles_path(cells, fill=p["tint"], stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(circle(64.0, 64.0, 14.5, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(circle(60.5, 62.0, 2.8, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(67.5, 62.0, 2.8, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(64.0, 68.5, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Extraradical foraging hyphae radiating into soil
        hy = []
        for k in range(6 + (idx % 4)):
            a = math.radians(k * (360.0 / (6 + (idx % 4))) + 15.0 + idx * 5.0)
            hy.append(f"M {fmt(cl(64 + 41 * math.cos(a)))} {fmt(cl(64 + 41 * math.sin(a)))} L {fmt(cl(64 + 47 * math.cos(a + 0.12)))} {fmt(cl(64 + 47 * math.sin(a + 0.12)))}")
        els.append(path(" ".join(hy), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    else:
        # Root cortical cell enclosing dichotomously branching arbuscule + periarbuscular membrane
        els.append(rect(34.0, 20.0, 74.0, 62.0, rx=7.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(38.5, 24.5, 65.0, 53.0, rx=5.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Plant cell nucleus pushed to upper right corner
        els.append(circle(92.0, 35.0, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))

        # Extraradical hypha running along soil/root surface entering cortical cell
        els.append(path("M 17 98 Q 42 96 64 96 L 111 96", fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(path("M 64 96 Q 64 85 68 74", fill="none", stroke=r["stroke"], sw=1.5, role="contour"))

        # Dichotomous arbuscule tree inside cortical cell
        arb_cmds: List[str] = []
        tips: List[Tuple[float, float, float]] = []

        def _arb(x: float, y: float, ang_deg: float, length: float, d: int) -> None:
            rad = math.radians(ang_deg)
            nx, ny = cl(x + length * math.cos(rad), 41.0, 100.0), cl(y + length * math.sin(rad), 27.0, 75.0)
            arb_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(nx)} {fmt(ny)}")
            if d <= 1:
                tips.append((nx, ny, 1.5))
                return
            _arb(nx, ny, ang_deg - spread, length * 0.72, d - 1)
            _arb(nx, ny, ang_deg + spread, length * 0.72, d - 1)

        _arb(68.0, 74.0, -94.0 + (idx % 3) * 4.0, 17.0, depth)
        els.append(path(" ".join(arb_cmds), fill="none", stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(batched_circles_path(tips[:18], fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))

        # Fungal vesicle / soil spore
        if has_spore:
            els.append(circle(26.0, 88.0, 7.0, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
            els.append(circle(26.0, 88.0, 3.2, fill=r["base"], stroke="none"))

        # Bidirectional Phosphate (up) & Carbon/Lipid (down) exchange arrows
        els.extend(straight_arrow(46.0, 92.0, 46.0, 78.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(86.0, 78.0, 86.0, 92.0, stroke=p["stroke"], sw=1.2, head_size=3.2))
    return els


def render_22_rhizobia_root_nodule(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Legume-rhizobia N-fixing root nodule: determinate/indeterminate zonation OR infection thread."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    stage = prm.get("stage", ("mature_det", "indeterminate", "infection_thread", "symbiosome")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8

    els: List[str] = []
    if stage == "infection_thread":
        # Shepherd's-crook curled root hair entrapping rhizobia + inward infection thread
        els.append(rect(18.0, 20.0, 26.0, 88.0, rx=3.5, fill=TISSUE_BG, stroke=p["stroke"], sw=1.35, role="contour"))
        # Curled root hair extending right
        hx_end = 90.0 + dv * 1.5
        hair_d = f"M 44 50 L {fmt(hx_end - 8)} 50 C {fmt(cl(hx_end + 12))} 50 {fmt(cl(hx_end + 15))} 72 {fmt(hx_end + 2)} 78 C {fmt(hx_end - 10)} 82 {fmt(hx_end - 16)} 70 {fmt(hx_end - 6)} 64 L 44 64"
        els.append(path(hair_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Internal infection thread colonizing back into root cortex
        els.append(path("M 86 70 Q 72 57 44 57 Q 32 57 28 66", fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        # Rhizobial rods trapped in curl & cortical primordium
        rods = [(88.0, 71.0, 2.2), (83.0, 68.0, 2.0), (68.0, 57.0, 1.9), (54.0, 57.0, 1.9), (32.0, 64.0, 2.2)]
        els.append(batched_circles_path(rods, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Cortical dividing nodule primordium cluster
        els.append(ellipse(31.0, 72.0, 9.0, 13.0, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="detail"))
        # Flavonoid / Nod-factor crosstalk arrows
        els.extend(curved_arrow(48.0, 36.0, 66.0, 32.0, 84.0, 42.0, stroke=p["stroke"], sw=1.15, head_size=3.2))
        els.extend(curved_arrow(84.0, 86.0, 66.0, 94.0, 48.0, 86.0, stroke=r["stroke"], sw=1.15, dash="3 2", head_size=3.2))
    elif stage == "symbiosome":
        # High-magnification infected plant cell filled with peribacteroid symbiosomes + N2 -> NH3
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 44.0, 6), fill=r["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 38.5, 6), fill=WHITE_LUMEN, stroke=r["shade"], sw=1.0, role="detail"))
        n_sym = 5 + (idx % 3)
        for k in range(n_sym):
            a = math.radians(k * (360.0 / n_sym) + (idx * 15.0))
            sx, sy = 64.0 + 18.0 * math.cos(a), 64.0 + 18.0 * math.sin(a)
            els.append(ellipse(sx, sy, 9.0, 6.0, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
            els.append(ellipse(sx - 2.0, sy, 3.0, 1.8, fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
            els.append(ellipse(sx + 2.5, sy, 2.8, 1.8, fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
        els.append(circle(64.0, 64.0, 6.0, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.extend(straight_arrow(20.0, 22.0, 36.0, 36.0, stroke=q["stroke"], sw=1.25, head_size=3.4))
        els.extend(straight_arrow(92.0, 92.0, 108.0, 106.0, stroke=p["stroke"], sw=1.25, head_size=3.4))
    else:
        # Root segment on left with attached spherical (determinate) or elongated zoned (indeterminate) nodule
        els.append(rect(20.0, 18.0, 18.0, 92.0, rx=4.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(26.0, 18.0, 6.0, 92.0, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
        if stage == "mature_det":
            # Spherical determinate nodule (soybean/Lotus) with pink leghemoglobin central fixation zone
            els.append(circle(72.0, 64.0, 34.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(circle(72.0, 64.0, 25.0, fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
            # Vascular strands encircling nodule cortex
            els.append(path("M 32 54 Q 62 31 94 46", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
            els.append(path("M 32 74 Q 62 97 94 82", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
            bact = [(72.0 + 13.0 * math.cos(math.radians(k * 60 + idx * 12)), 64.0 + 13.0 * math.sin(math.radians(k * 60 + idx * 12)), 3.2) for k in range(6)]
            els.append(batched_circles_path(bact, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
            els.append(circle(72.0, 64.0, 4.2, fill=r["shade"], stroke=r["stroke"], sw=0.9, role="detail"))
        else:
            # Elongated indeterminate nodule (Medicago/pea) with Zones I (meristem), II (infection), III (fixation), IV (senescence)
            els.append(ellipse(74.0, 64.0, 35.0 - sub_v * 0.6, 20.5 + sub_v * 0.7, fill=TISSUE_BG, stroke=p["stroke"], sw=1.5, role="contour"))
            # Zone bands inside elongated nodule
            els.append(rect(46.0, 48.0, 14.0, 32.0, rx=3.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
            els.append(rect(60.0, 46.0, 22.0, 36.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
            els.append(rect(82.0, 49.0, 14.0, 30.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
            els.append(ellipse(101.0 - sub_v * 0.5, 64.0, 6.0, 11.0 + sub_v * 0.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            bact = [(71.0 + (-4.0 if k % 2 == 0 else 4.0), 52.0 + k * (4.6 + sub_v * 0.15), 2.1) for k in range(5 + (sub_v % 2))]
            els.append(batched_circles_path(bact, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # N2 influx & NH3 export arrows
        els.extend(straight_arrow(102.0, 22.0, 86.0, 38.0, stroke=q["stroke"], sw=1.2, head_size=3.4))
        els.extend(straight_arrow(44.0, 64.0, 29.0, 48.0, stroke=p["stroke"], sw=1.2, head_size=3.4))
    return els


# ===========================================================================
# GROUP 6: REPRODUCTION, FLOWERS, POLLEN, SEEDS & MERISTEMS (Archetypes 23-27)
# ===========================================================================

def render_23_floral_abcde_whorls(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Floral organ ABCDE concentric 4-whorl model + homeotic mutant phenotypes."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    s = sec_pal(pal, 3)
    n_mer = prm.get("mer", (4, 5, 3, 5, 4)[idx % 5])  # tetramerous, pentamerous, monocot trimerous
    mutant = prm.get("mutant", ("wt", "a_mut", "b_mut", "c_mut", "abcde_arc")[idx % 5])
    rot0 = -90.0 + idx * 7.2

    els: List[str] = []
    cx, cy = 64.0, 64.0

    # Whorl 1 (outermost): Sepals (or carpels in A-mutant)
    w1_pal = s if mutant == "a_mut" else p
    for k in range(n_mer):
        a = math.radians(rot0 + 360.0 * k / n_mer)
        tx, ty = cx + 43.0 * math.cos(a), cy + 43.0 * math.sin(a)
        a_l, a_r = a - 0.36, a + 0.36
        p1 = (cl(cx + 31.0 * math.cos(a_l)), cl(cy + 31.0 * math.sin(a_l)))
        p2 = (cl(tx), cl(ty))
        p3 = (cl(cx + 31.0 * math.cos(a_r)), cl(cy + 31.0 * math.sin(a_r)))
        els.append(path(pts_to_d([p1, p2, p3], closed=True), fill=w1_pal["tint"], stroke=w1_pal["stroke"], sw=1.35, role="contour"))

    # Whorl 2: Petals (or sepals in B-mutant, stamens in A-mutant)
    w2_pal = p if mutant == "b_mut" else (r if mutant == "a_mut" else q)
    for k in range(n_mer):
        a = math.radians(rot0 + 180.0 / n_mer + 360.0 * k / n_mer)
        px, py = cx + 27.5 * math.cos(a), cy + 27.5 * math.sin(a)
        els.append(circle(px, py, 9.0 if mutant != "b_mut" else 6.8, fill=w2_pal["tint"], stroke=w2_pal["stroke"], sw=1.3, role="contour"))

    # Whorl 3: Stamens (or petals in C-mutant, carpels in B-mutant)
    w3_pal = q if mutant == "c_mut" else (s if mutant == "b_mut" else r)
    st_dots: List[Tuple[float, float, float]] = []
    for k in range(n_mer * (2 if n_mer <= 4 else 1)):
        cnt = n_mer * (2 if n_mer <= 4 else 1)
        a = math.radians(rot0 + 360.0 * k / cnt)
        st_dots.append((cx + 16.5 * math.cos(a), cy + 16.5 * math.sin(a), 3.4))
    els.append(batched_circles_path(st_dots, fill=w3_pal["base"], stroke=w3_pal["stroke"], sw=1.0, role="contour"))

    # Whorl 4 (center): Gynoecium / Carpel (or indeterminate nested petals in C-mutant)
    if mutant == "c_mut":
        els.append(circle(cx, cy, 9.5, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        els.append(polygon(regular_polygon_pts(cx, cy, 9.2, max(3, n_mer), rot_deg=rot0), fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, cy, 3.0, fill=WHITE_LUMEN, stroke=s["stroke"], sw=0.9, role="detail"))

    # Optional ABCDE concentric expression-domain reference rings
    if mutant == "abcde_arc":
        els.append(dashed_circle(cx, cy, 36.0, fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="3 2"))
        els.append(dashed_circle(cx, cy, 22.0, fill="none", stroke=q["stroke"], sw=1.0, role="detail", dash="3 2"))
        els.append(dashed_circle(cx, cy, 12.5, fill="none", stroke=s["stroke"], sw=1.0, role="detail", dash="3 2"))
    return els


def render_24_flower_carpel_anatomy(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Longitudinal angiosperm flower cross-section: receptacle, petals, stamens, pistil & ovules."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    ovary_pos = prm.get("ovary", ("hypogynous", "epigynous", "perigynous")[idx % 3])
    n_ovules = prm.get("ovules", 2 + (idx % 5))
    petal_spread = 19.0 + (idx % 7) * 2.8

    els: List[str] = []
    # Pedicel stem & swollen receptacle
    els.append(rect(61.0, 92.0, 6.0, 18.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    rec_y = 88.0 if ovary_pos != "epigynous" else 74.0
    els.append(ellipse(64.0, rec_y, 14.0, 7.0 if ovary_pos != "epigynous" else 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Outer sepals
    els.append(path(f"M 52 {fmt(rec_y)} Q 32 {fmt(rec_y - 4)} 22 {fmt(rec_y - 16)} Q 38 {fmt(rec_y - 14)} 54 {fmt(rec_y - 4)} Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path(f"M 76 {fmt(rec_y)} Q 96 {fmt(rec_y - 4)} 106 {fmt(rec_y - 16)} Q 90 {fmt(rec_y - 14)} 74 {fmt(rec_y - 4)} Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Curving corolla petals (left, right, back)
    pt_y = rec_y - 4.0 if ovary_pos != "epigynous" else rec_y - 10.0
    lx1 = cl(50.0 - petal_spread, 17.0, 48.0)
    lx2 = cl(48.0 - petal_spread * 0.6, 18.0, 48.0)
    rx1 = cl(78.0 + petal_spread, 80.0, 111.0)
    rx2 = cl(80.0 + petal_spread * 0.6, 80.0, 110.0)
    els.append(path(f"M 54 {fmt(pt_y)} C {fmt(lx1)} {fmt(pt_y - 26)} {fmt(lx2)} 22 44 24 C 52 38 56 54 58 {fmt(pt_y)} Z", fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M 74 {fmt(pt_y)} C {fmt(rx1)} {fmt(pt_y - 26)} {fmt(rx2)} 22 84 24 C 76 38 72 54 70 {fmt(pt_y)} Z", fill=q["tint"], stroke=q["stroke"], sw=1.4, role="contour"))

    # Paired stamens (filaments + bilobed anthers + released pollen grains)
    anther_h = 34.0 + (idx % 4) * 3.5
    for side in (-1.0, 1.0):
        fx0 = 64.0 + side * 8.5
        fx1 = 64.0 + side * (17.0 + (idx % 3) * 2.5)
        els.append(path(f"M {fmt(fx0)} {fmt(pt_y - 2)} Q {fmt(fx1)} {fmt(0.5 * (pt_y + anther_h))} {fmt(fx1)} {fmt(anther_h)}", fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(fx1 - 2.0, anther_h - 1.0, 2.8, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(ellipse(fx1 + 2.0, anther_h - 1.0, 2.8, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))

    # Central Pistil (swollen ovary, slender style, bilobed stigma)
    ov_cy = 74.0
    pistil_d = (
        f"M 56 {fmt(ov_cy + 8)} C 50 {fmt(ov_cy)} 54 {fmt(ov_cy - 12)} 61 52 L 61 28 "
        f"Q 56 23 59 20 Q 64 23 69 20 Q 72 23 67 28 L 67 52 "
        f"C 74 {fmt(ov_cy - 12)} 78 {fmt(ov_cy)} 72 {fmt(ov_cy + 8)} Z"
    )
    els.append(path(pistil_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Ovules inside ovary locule
    ov_dots = []
    for k in range(n_ovules):
        side = -1.0 if k % 2 == 0 else 1.0
        oy = ov_cy - 4.0 + (k // 2) * 5.0
        ov_dots.append((64.0 + side * 3.8, oy, 2.2))
    els.append(batched_circles_path(ov_dots, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    # Floating pollen grains
    pol = [(44.0, 20.0 + (idx % 3) * 2.0, 1.8), (84.0, 20.0 + ((idx + 1) % 3) * 2.0, 1.8), (64.0, 18.5, 1.9)]
    els.append(batched_circles_path(pol, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    return els


def render_25_pollen_double_fertilization(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Pollen tube guidance down style into ovule micropyle & 7-cell/8-nucleate double fertilization."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    stage = prm.get("stage", ("guidance", "entry", "fusion", "si_arrest")[idx % 4])
    sub_v = idx // 4
    tube_wiggle = 2.0 + sub_v * 2.2 + (idx % 3) * 0.6

    els: List[str] = []
    # Stigma & style top channel (upper left) leading to anatropous ovule & embryo sac (lower center/right)
    els.append(path("M 20 26 Q 38 18 56 26 L 48 54 L 28 54 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Ovule outer & inner integuments leaving a micropyle opening at bottom-left
    els.append(ellipse(72.0, 74.0, 34.0, 28.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))
    # Embryo sac (female gametophyte)
    els.append(ellipse(74.0, 72.0, 22.0, 17.5, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.3, role="contour"))

    # 8-nucleate embryo sac contents:
    # 3 antipodals (chalazal top-right), 2 central polar nuclei, 1 egg cell + 2 synergids (micropylar bottom-left)
    antipodals = [(88.0, 62.0, 2.2), (91.0, 68.0, 2.2), (87.0, 74.0, 2.2)]
    els.append(batched_circles_path(antipodals, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    # Central cell 2 polar nuclei (triploid endosperm fusion target)
    els.append(circle(72.0, 68.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    els.append(circle(77.5, 71.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    # Egg cell (diploid zygote target) + 2 synergids
    els.append(circle(63.0, 76.0, 3.6, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
    els.append(circle(57.5, 71.0, 2.3, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(circle(58.5, 81.0, 2.3, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Hydrated pollen grain on stigma
    els.append(circle(38.0, 21.0, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.2, role="contour"))

    # Pollen tube trajectory (growing down style -> curving around ovule -> entering micropyle)
    if stage == "si_arrest":
        # Self-incompatibility (SI) early tip arrest & callose plug in upper style
        els.append(path(f"M 38 26 Q {fmt(38 + tube_wiggle)} 38 36 48", fill="none", stroke=r["stroke"], sw=1.6, role="contour"))
        els.append(line(31.0, 48.0, 41.0, 48.0, stroke=r["stroke"], sw=1.5, role="contour"))
        els.append(circle(36.0, 44.0, 2.2, fill=r["tint"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif stage == "guidance":
        tube_d = f"M 38 26 Q {fmt(38 + tube_wiggle)} 44 35 66 Q 34 88 49 86"
        els.append(path(tube_d, fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(circle(44.0, 84.0, 2.0, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(circle(39.0, 81.0, 2.0, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # LURE chemoattractant gradient rings from synergids
        els.append(dashed_circle(56.0, 80.0, 8.0, fill="none", stroke=q["stroke"], sw=0.9, role="detail", dash="2 2"))
    else:
        # Full pollen tube reaching micropyle & delivering 2 sperm nuclei
        tube_d = f"M 38 26 Q {fmt(38 + tube_wiggle)} 44 35 68 Q 34 90 54 83"
        els.append(path(tube_d, fill="none", stroke=r["stroke"], sw=1.55, role="contour"))
        # Sperm 1 -> Egg cell (2n) & Sperm 2 -> 2 Polar nuclei (3n)
        els.extend(straight_arrow(54.0, 82.0, 61.0, 77.5, stroke=r["stroke"], sw=1.2, head_size=3.0))
        els.extend(curved_arrow(55.0, 81.0, 64.0, 71.0, 71.0, 69.5, stroke=q["stroke"], sw=1.2, head_size=3.0))
        if stage == "fusion":
            els.append(circle(63.0, 76.0, 1.8, fill=r["stroke"], stroke="none"))
            els.append(circle(74.8, 69.5, 2.0, fill=q["stroke"], stroke="none"))
    return els


def render_26_seed_germination(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Seed anatomy & germination: monocot hypogeal caryopsis vs dicot epigeal/hypogeal stages."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    kind = prm.get("kind", ("dicot_epigeal", "dicot_hypogeal", "monocot_caryopsis", "imbibition")[idx % 4])
    sub_v = idx // 4
    stage = prm.get("stage", sub_v % 4)  # 0..3 growth progression
    soil_y = 58.0 + sub_v * 1.4
    els: List[str] = []
    if kind == "imbibition":
        # Cross-section of monocot/dicot seed internal structures (testa, endosperm, aleurone, embryo)
        els.append(ellipse(64.0, 64.0, 39.0 - sub_v * 1.0, 26.0 + sub_v * 1.1, fill=r["tint"], stroke=r["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(64.0, 64.0, 33.5, 23.5, fill=TISSUE_BG, stroke=r["shade"], sw=1.0, role="detail"))
        # Starchy endosperm (right) & scutellum/embryo axis (left)
        els.append(path("M 56 41 Q 62 64 56 87", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(45.0, 64.0, 9.0, 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 45 55 L 45 73", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # GA -> Aleurone -> alpha-amylase mobilization arrow
        els.extend(curved_arrow(49.0, 56.0, 66.0, 44.0, 82.0, 52.0, stroke=q["stroke"], sw=1.2, head_size=3.4))
        els.extend(curved_arrow(82.0, 58.0, 74.0, 72.0, 54.0, 68.0, stroke=r["stroke"], sw=1.2, dash="3 2", head_size=3.4))
        # Water imbibition arrows from outside
        els.extend(straight_arrow(17.0, 64.0, 25.0, 64.0, stroke=q["stroke"], sw=1.25, head_size=3.4))
        els.extend(straight_arrow(111.0, 64.0, 103.0, 64.0, stroke=q["stroke"], sw=1.25, head_size=3.4))
    else:
        # Soil horizon line & subsoil fill
        els.append(rect(16.5, soil_y, 95.0, 111.0 - soil_y, rx=3.0, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.1, role="detail"))
        els.append(line(16.5, soil_y, 111.5, soil_y, stroke=r["stroke"], sw=1.35, role="contour"))

        # Primary radicle & lateral rootlets descending into soil + soil moisture pebbles
        r_depth = 18.0 + stage * 6.0
        els.append(path(f"M 64 {fmt(soil_y + 6)} Q 61 {fmt(soil_y + r_depth * 0.6)} 64 {fmt(cl(soil_y + r_depth))}", fill="none", stroke=r["stroke"], sw=1.5, role="contour"))
        els.append(circle(30.0, cl(soil_y + 18.0), 2.3, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(98.0, cl(soil_y + 22.0), 2.1, fill=q["tint"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(40.0, cl(soil_y + 30.0), 1.9, fill=r["tint"], stroke=r["stroke"], sw=0.85, role="detail"))
        lroots = []
        for k in range(2 + stage):
            ry = soil_y + 12.0 + k * 5.0
            if ry < 107.0:
                side = -1.0 if k % 2 == 0 else 1.0
                lroots.append(f"M 63 {fmt(ry)} Q {fmt(63 + side * 8)} {fmt(ry + 2)} {fmt(cl(63 + side * 14))} {fmt(cl(ry + 5))}")
        els.append(path(" ".join(lroots), fill="none", stroke=r["shade"], sw=1.05, role="detail"))

        if kind == "dicot_epigeal":
            # Hypocotyl arch lifting paired cotyledons above soil surface
            shoot_h = 22.0 + stage * 8.0
            top_y = cl(soil_y - shoot_h, 24.0, 62.0)
            if stage == 0:
                # Classic hypocotyl hook emerging through soil under photomorphogenic light cues
                els.append(path(f"M 64 {fmt(soil_y + 6)} C 64 {fmt(soil_y - 20)} 48 {fmt(soil_y - 22)} 48 {fmt(soil_y - 7)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
                els.append(ellipse(46.0, soil_y - 5.0, 6.8, 4.6, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
                els.extend(straight_arrow(86.0, 24.0, 72.0, 38.0, stroke=q["stroke"], sw=1.15, dash="3 2", head_size=3.2))
                els.append(circle(90.0, 22.0, 3.6, fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
            else:
                els.append(line(64.0, soil_y + 6.0, 64.0, top_y, stroke=p["stroke"], sw=1.55, role="contour"))
                # Paired cotyledons + emerging true plumule leaves
                els.append(path(oval_leaf_d(52.0, top_y + 6.0, 18.0, 9.0, -20.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
                els.append(path(oval_leaf_d(76.0, top_y + 6.0, 18.0, 9.0, 20.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
                if stage >= 2:
                    els.append(path(oval_leaf_d(56.0, top_y - 5.0, 15.0, 8.0, -55.0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
                    els.append(path(oval_leaf_d(72.0, top_y - 5.0, 15.0, 8.0, 55.0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        elif kind == "dicot_hypogeal":
            # Cotyledon/seed stays buried below soil while epicotyl extends upward
            els.append(ellipse(58.0, soil_y + 10.0, 9.5, 6.5, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
            top_y = cl(soil_y - 20.0 - stage * 8.0, 24.0, 60.0)
            els.append(line(64.0, soil_y + 8.0, 64.0, top_y, stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(path(oval_leaf_d(53.0, top_y + 3.0, 18.0, 9.0, -35.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(path(oval_leaf_d(75.0, top_y + 3.0, 18.0, 9.0, 35.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        else:
            # Monocot grass/maize: buried caryopsis + protective coleoptile sheath + first linear blade
            els.append(ellipse(58.0, soil_y + 10.0, 8.5, 6.0, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
            col_top = cl(soil_y - 20.0 - stage * 4.5, 32.0, 52.0)
            els.append(path(f"M 60 {fmt(soil_y + 6)} L 61 {fmt(col_top)} Q 64 {fmt(col_top - 4)} 67 {fmt(col_top)} L 68 {fmt(soil_y + 6)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            if stage >= 1:
                leaf_top = cl(col_top - 12.0 - stage * 5.0, 18.0, 46.0)
                els.append(path(f"M 64 {fmt(col_top)} Q 72 {fmt(0.5 * (col_top + leaf_top))} 82 {fmt(leaf_top)} Q 68 {fmt(0.5 * (col_top + leaf_top) + 4)} 64 {fmt(col_top + 4)} Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            else:
                # Upward gravitropic/phototropic emergence cue above coleoptile tip
                els.extend(straight_arrow(64.0, col_top - 5.0, 64.0, 22.0, stroke=q["stroke"], sw=1.15, dash="3 2", head_size=3.2))
    return els


def render_27_sam_phyllotaxis(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Shoot apical meristem (SAM) L1/L2/L3 dome + CLV3-WUS OR 137.5 deg Fibonacci phyllotaxis."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    view = prm.get("view", "phyllotaxis" if idx % 2 == 0 else "sam_dome")

    els: List[str] = []
    if view == "phyllotaxis":
        # Top-down meristematic phyllotaxis spiral (137.5 deg golden angle, decussate, distichous, whorled)
        pattern = prm.get("pat", ("fibonacci", "decussate", "distichous", "whorled", "parastichy")[idx % 5])
        n_prim = prm.get("n_prim", 16 + (idx % 6) * 2)
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 44.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(dashed_circle(cx, cy, 31.0, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 2"))
        els.append(dashed_circle(cx, cy, 19.0, fill="none", stroke=q["shade"], sw=0.9, role="detail", dash="2 2"))
        els.append(circle(cx, cy, 8.5, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx, cy, 3.2, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))

        if pattern in ("fibonacci", "parastichy"):
            golden = math.radians(137.508 + idx * 0.15)
            dots_inner: List[Tuple[float, float, float]] = []
            dots_outer: List[Tuple[float, float, float]] = []
            spiral_pts: List[Tuple[float, float]] = []
            for k in range(1, n_prim + 1):
                rad = 9.0 + 31.0 * math.sqrt(k / n_prim)
                ang = k * golden + math.radians(idx * 17.0)
                px, py = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
                pr = 2.0 + 3.2 * (k / n_prim)
                if k <= n_prim // 2:
                    dots_inner.append((px, py, pr))
                else:
                    dots_outer.append((px, py, pr))
                if pattern == "parastichy" and k % 3 == 1:
                    spiral_pts.append((px, py))
            els.append(batched_circles_path(dots_inner, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
            els.append(batched_circles_path(dots_outer, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
            if len(spiral_pts) >= 2:
                els.append(path(pts_to_d(spiral_pts), fill="none", stroke=q["stroke"], sw=1.15, role="detail", dash="3 2"))
            # Auxin-maximum incipient primordium I1 highlight
            a_i1 = math.radians(idx * 17.0)
            els.append(circle(cx + 12.5 * math.cos(a_i1), cy + 12.5 * math.sin(a_i1), 2.5, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        elif pattern == "decussate":
            # Opposite 90-degree alternating leaf pairs
            for ring in range(1, 5):
                rr = 8.0 + ring * (6.9 + (idx % 5) * 0.16)
                base_a = (0.0 if ring % 2 == 1 else 90.0) + idx * 6.5
                for a_deg in (base_a, base_a + 180.0):
                    a = math.radians(a_deg)
                    els.append(ellipse(cx + rr * math.cos(a), cy + rr * math.sin(a), 5.0 + ring * 0.55, 3.6 + ring * 0.4, fill=p["base"] if ring % 2 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        elif pattern == "distichous":
            # 180-degree alternating monocot leaf primordia
            for ring in range(1, 7):
                rr = 7.0 + ring * (4.7 + (idx % 5) * 0.12)
                a = math.radians((0.0 if ring % 2 == 0 else 180.0) + idx * 5.0)
                els.append(ellipse(cx + rr * math.cos(a), cy + rr * math.sin(a), 3.8 + ring * 0.4, 6.2 + ring * 0.85, fill=p["base"] if ring % 2 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        else:
            # Whorled (3 or 4 leaves per node)
            w_n = 3 if idx % 2 == 0 else 4
            for ring in range(1, 4):
                rr = 10.5 + ring * (9.2 + (idx % 4) * 0.28)
                pts_r = []
                for k in range(w_n):
                    a = math.radians(k * (360.0 / w_n) + ring * (180.0 / w_n) + idx * 9.0)
                    pts_r.append((cx + rr * math.cos(a), cy + rr * math.sin(a), 4.0 + ring * 0.85))
                els.append(batched_circles_path(pts_r, fill=p["base"] if ring == 2 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    else:
        # Longitudinal SAM dome: L1/L2 tunica layers, L3 corpus, Central Zone (CLV3), Organizing Center (WUS), flank primordia
        dome_h = 24.0 + (idx // 2) * 1.4
        # Flanking young leaf primordia P1, P2
        els.append(path("M 22 104 Q 20 56 32 38 Q 42 54 44 82 L 44 104 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 106 104 Q 108 48 96 30 Q 86 50 84 82 L 84 104 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Central SAM dome
        els.append(path(f"M 38 104 L 38 64 Q 64 {fmt(dome_h)} 90 64 L 90 104 Z", fill=TISSUE_BG, stroke=p["stroke"], sw=1.5, role="contour"))
        # L1 & L2 tunica cell-layer arcs
        els.append(path(f"M 41 66 Q 64 {fmt(dome_h + 7)} 87 66", fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path(f"M 43 72 Q 64 {fmt(dome_h + 14)} 85 72", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Central Zone (CLV3 stem cells) top oval & Organizing Center (WUS) lower oval
        els.append(ellipse(64.0, dome_h + 24.0, 11.0, 7.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(64.0, dome_h + 44.0, 13.0, 8.5, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        # CLV3 --| WUS repression & WUS --> CLV3 activation feedback loop
        els.extend(curved_arrow(53.0, dome_h + 42.0, 46.0, dome_h + 34.0, 53.0, dome_h + 26.0, stroke=r["stroke"], sw=1.2, head_size=3.2))
        els.append(path(f"M 75 {fmt(dome_h + 26)} Q 82 {fmt(dome_h + 34)} 75 {fmt(dome_h + 42)}", fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        els.append(line(72.0, dome_h + 42.0, 78.0, dome_h + 42.0, stroke=q["stroke"], sw=1.45, role="contour"))
    return els


# ===========================================================================
# GROUP 7: PHYTOHORMONES, PLANT IMMUNITY & TRANSFORMATION (Archetypes 28-32)
# ===========================================================================

def render_28_auxin_pin_transport(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Polar auxin transport cell file with asymmetric PIN efflux carriers & IAA gradient."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("basipetal", "lateral_tropism", "fountain", "pin_bilayer")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8
    n_cells = 3 if mode != "pin_bilayer" else 1

    els: List[str] = []
    if mode == "pin_bilayer":
        # Close-up plasma membrane (`lipid_bilayer`) with PIN efflux carrier & AUX1 influx symporter
        y_mid = 60.0 + sub_v * 1.8
        els.extend(lipid_bilayer(16.5, 111.5, y_mid, 8.5, p, curve=dv * 1.1, head_r=1.8, gap_ranges=[(32.0, 48.0), (76.0, 94.0)], max_heads_per_leaflet=14))
        # AUX1 H+/IAA- influx carrier (left)
        els.append(rect(34.0, y_mid - 13.0, 12.0, 26.0, rx=4.0, fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.extend(straight_arrow(40.0, y_mid - 28.0, 40.0, y_mid + 26.0, stroke=q["stroke"], sw=1.3, head_size=3.8))
        # PIN polar efflux dimer (right)
        els.append(rect(78.0, y_mid - 13.0, 7.0, 26.0, rx=3.0, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(rect(85.5, y_mid - 13.0, 7.0, 26.0, rx=3.0, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.extend(straight_arrow(85.0, y_mid + 26.0, 85.0, y_mid - 28.0, stroke=r["stroke"], sw=1.35, head_size=3.8))
        # IAA indole molecules (pentagon-hexagon fused dots)
        iaa = [(40.0, 22.0, 3.0), (85.0, 24.0, 3.2), (62.0, y_mid + 24.0, 3.0), (85.0, y_mid + 34.0, 2.8)]
        els.append(batched_circles_path(iaa, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
    elif mode == "fountain":
        # Root-tip reverse-fountain auxin transport (down central stele, lateral reflux up epidermis)
        els.append(path("M 36 18 L 36 74 Q 44 106 64 110 Q 84 106 92 74 L 92 18 Z", fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(53.0, 18.0, 22.0, 68.0, rx=3.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Auxin maximum focus at quiescent center
        els.append(circle(64.0, 90.0 + dv * 0.7, 8.5 + sub_v * 0.45, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(circle(64.0, 92.0, 4.5, fill=r["shade"], stroke="none"))
        # Central downward stele flow + bilateral upward epidermal reflux arrows
        els.extend(straight_arrow(64.0, 24.0, 64.0, 78.0, stroke=r["stroke"], sw=1.5, head_size=4.2))
        els.extend(curved_arrow(56.0, 96.0, 42.0, 92.0, 43.0, 30.0, stroke=q["stroke"], sw=1.3, head_size=3.6))
        els.extend(curved_arrow(72.0, 96.0, 86.0, 92.0, 85.0, 30.0, stroke=q["stroke"], sw=1.3, head_size=3.6))
    elif mode == "lateral_tropism":
        # Phototropic / gravitropic Cholodny-Went lateral auxin redistribution across 2x3 cell grid
        for row in range(3):
            for col in range(2):
                cx = 34.0 + col * 32.0
                cy = 20.0 + row * 30.0
                fill_c = r["tint"] if col == 1 else p["tint"]
                els.append(rect(cx, cy, 28.0, 26.0, rx=3.5, fill=fill_c, stroke=p["stroke"], sw=1.25, role="contour"))
                # Lateralized PIN3 crescent on right wall of left cells
                if col == 0:
                    els.append(rect(cx + 25.0, cy + 4.0 + sub_v * 0.5, 3.0, 17.0 - sub_v * 0.8, rx=1.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Incident directional light rays from left
        els.extend(straight_arrow(17.0, 28.0, 30.0, 34.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(17.0, 56.0, 30.0, 62.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        # Lateral PIN3 flux left -> right shaded flank + elongation vector
        els.extend(straight_arrow(54.0, 63.0, 74.0, 63.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
        els.extend(straight_arrow(102.0, 30.0, 102.0, 98.0, stroke=r["stroke"], sw=1.4, head_size=3.8))
    else:
        # Vertical polar file of 3 plant cells with basal PIN1 efflux crescents & gradient dots
        shades = [p["tint"], r["tint"], r["base"]]
        for k in range(n_cells):
            cy = 18.0 + k * 31.0
            els.append(rect(38.0, cy, 52.0, 26.0, rx=4.0, fill=shades[k], stroke=p["stroke"], sw=1.35, role="contour"))
            # Polar basal PIN1 carrier arc along bottom plasma membrane
            pin_w = 30.0 + sub_v * 2.2
            els.append(rect(64.0 - 0.5 * pin_w, cy + 23.0, pin_w, 3.5, rx=1.5, fill=r["stroke"], stroke="none"))
            # Apical AUX1 influx dock on top membrane
            els.append(rect(56.0, cy - 0.5, 16.0, 3.0, rx=1.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
            if k < n_cells - 1:
                els.extend(straight_arrow(64.0, cy + 20.0, 64.0, cy + 33.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
        # Side gradient bar showing IAA concentration
        els.append(rect(19.0, 22.0, 9.0, 84.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="detail"))
        els.extend(straight_arrow(23.5, 28.0, 23.5, 100.0, stroke=r["stroke"], sw=1.3, head_size=3.6))
    return els


def render_29_phytohormone_signaling(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Phytohormone receptor & derepression circuits: Auxin/GA/JA SCF, CK phosphorelay, ABA, Ethylene."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    circuit = prm.get("circuit", ("scf_ub", "phosphorelay", "aba_snrk2", "ethylene_er", "br_kinase")[idx % 5])
    sub_v = idx // 5
    dv = (sub_v - 2.0) * 2.0

    els: List[str] = []
    if circuit == "scf_ub":
        # SCF F-box ubiquitin-ligase molecular glue derepression (TIR1-Aux/IAA, GID1-DELLA, COI1-JAZ)
        # SCF horseshoe scaffold (Cullin + RBX1 + SKP1 + F-box)
        els.append(path("M 26 78 C 20 34 62 24 72 48 L 62 52 C 56 36 32 42 35 76 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # F-box receptor pocket + hormone molecular glue + repressor substrate
        els.append(circle(68.0, 58.0, 10.5 + sub_v * 0.4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(78.0, 56.0, 4.6 + sub_v * 0.25, 5 + (sub_v % 3)), fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(rect(82.0, 47.0, 20.0, 18.0, rx=4.5, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        # Poly-ubiquitin chain tagging repressor for 26S proteasome
        ubs = [(90.0 + k * 3.8, 39.0 - k * 6.5, 2.8) for k in range(2 + (sub_v % 3))]
        els.append(batched_circles_path(ubs, fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Derepressed TF binding DNA promoter at bottom
        els.append(line(24.0, 98.0, 108.0, 98.0, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(58.0 + dv, 90.0, 11.0, 6.0, fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.extend(curved_arrow(72.0, 98.0, 82.0, 84.0, 98.0, 86.0, stroke=p["stroke"], sw=1.25, head_size=3.4))
    elif circuit == "phosphorelay":
        # Cytokinin His-Asp two-component phosphorelay (AHK receptor -> AHP shuttle -> ARR TF)
        els.extend(lipid_bilayer(16.5, 111.5, 40.0 + dv * 0.8, 6.5, p, curve=dv, head_r=1.6, gap_ranges=[(52.0, 76.0)], max_heads_per_leaflet=12))
        els.append(rect(55.0, 20.0, 18.0, 34.0, rx=5.0, fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 22.0, 3.6 + sub_v * 0.3, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        # AHP cytoplasmic phosphotransfer shuttle
        els.append(circle(64.0 + dv, 72.0, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(72.0 + dv, 66.0, 3.1, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        # Nuclear ARR transcription factor
        els.append(rect(46.0, 94.0, 36.0, 14.0, rx=5.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.extend(straight_arrow(64.0, 55.0, 64.0 + dv, 63.0, stroke=r["stroke"], sw=1.3, head_size=3.2))
        els.extend(straight_arrow(64.0 + dv, 81.0, 64.0, 93.0, stroke=r["stroke"], sw=1.3, head_size=3.2))
    elif circuit == "aba_snrk2":
        # ABA core module: PYR/PYL receptor binds ABA -> inhibits PP2C phosphatase -> releases active SnRK2 kinase
        els.append(circle(30.0, 42.0 + dv * 0.7, 10.5 + sub_v * 0.3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(30.0, 25.0, 4.5, 5 + (sub_v % 3), rot_deg=sub_v * 18.0), fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(rect(54.0, 32.0 + dv * 0.5, 20.0, 20.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(96.0, 42.0 - dv * 0.5, 11.5, 9.5, fill=r["base"], stroke=r["stroke"], sw=1.35, role="contour"))
        # Inhibition T-bar PYR -> PP2C and PP2C --| SnRK2
        els.append(line(41.0, 42.0, 51.0, 42.0, stroke=p["stroke"], sw=1.35, role="detail"))
        els.append(line(51.0, 37.0, 51.0, 47.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(74.0, 42.0, 82.0, 42.0, stroke=q["stroke"], sw=1.2, role="detail", dash="2.5 2"))
        # SnRK2 phosphorylating downstream SLAC1 channel & ABF TF
        els.extend(straight_arrow(96.0, 53.0, 96.0, 78.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
        els.extend(curved_arrow(88.0, 51.0, 68.0, 72.0, 46.0, 84.0, stroke=r["stroke"], sw=1.3, head_size=3.5))
        els.append(rect(24.0, 84.0, 30.0, 16.0, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(78.0, 82.0, 30.0, 18.0, rx=4.5, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
    elif circuit == "ethylene_er":
        # Ethylene ETR1 Cu-receptor on ER membrane -> CTR1 -> EIN2 cleavage -> EIN3 nuclear signaling
        els.extend(lipid_bilayer(16.5, 111.5, 50.0 + dv * 0.8, 7.0, p, curve=3.0 - dv * 0.9, head_r=1.6, gap_ranges=[(28.0, 46.0), (74.0, 92.0)], max_heads_per_leaflet=12))
        els.append(rect(31.0, 34.0, 12.0, 30.0, rx=3.5, fill=q["base"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(circle(37.0, 26.0, 3.6 + sub_v * 0.25, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(circle(58.0 + dv * 0.8, 68.0, 6.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(77.0, 38.0, 12.0, 26.0, rx=3.5, fill=r["base"], stroke=r["stroke"], sw=1.3, role="contour"))
        # Cleaved EIN2 C-end fragment translocating into nucleus
        els.extend(straight_arrow(83.0, 65.0, 83.0, 86.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
        els.append(ellipse(64.0, 98.0, 34.0, 11.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(rect(50.0 + dv, 93.0, 28.0, 10.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
    else:
        # Brassinosteroid / peptide LRR-RLK BRI1-BAK1 heterodimer kinase cascade
        els.extend(lipid_bilayer(16.5, 111.5, 56.0 + dv * 0.8, 7.0, p, curve=-3.0 + dv * 0.9, head_r=1.6, gap_ranges=[(42.0, 86.0)], max_heads_per_leaflet=12))
        # Horseshoe LRR ectodomain of BRI1 + BAK1 co-receptor
        els.append(path("M 48 48 C 36 32 48 18 62 24 C 54 32 54 40 58 48 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(52.0, 48.0, 8.0, 26.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(68.0, 34.0, 9.0, 40.0, rx=3.5, fill=q["base"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(polygon(regular_polygon_pts(64.0, 34.0, 4.2, 5 + (sub_v % 3), rot_deg=sub_v * 15.0), fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Transphosphorylation & BZR1 nuclear activation
        els.extend(straight_arrow(64.0, 76.0, 64.0, 92.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
        els.append(ellipse(64.0, 100.0, 22.0 + sub_v * 1.4, 8.5, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
    return els


def render_30_nlr_resistosome(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Plant NLR resistosome (ZAR1 pentamer Ca2+ channel / TIR-NLR tetramer) & PTI-ETI immunity."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("zar1_wheel", "zar1_pore", "tir_tetramer", "pti_eti")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8
    rot0 = -90.0 + idx * 7.5

    els: List[str] = []
    if mode == "zar1_wheel":
        # Top-down pentameric ZAR1 / Sr35 CC-NLR resistosome wheel (5 LRR-NBD spokes + central alpha1 funnel)
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 43.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.2, role="contour"))
        for k in range(5):
            a = math.radians(rot0 + k * 72.0)
            # Outer LRR horseshoe arm + middle NBD lobe + inner CC alpha-helix spoke
            lx, ly = cx + 28.0 * math.cos(a), cy + 28.0 * math.sin(a)
            mx, my = cx + 17.0 * math.cos(a), cy + 17.0 * math.sin(a)
            els.append(circle(lx, ly, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(mx, my, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            # Bound effector/guardee decoy at peripheral pocket
            ex, ey = cx + 34.5 * math.cos(a + 0.34), cy + 34.5 * math.sin(a + 0.34)
            els.append(circle(ex, ey, 3.4, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Central pentameric alpha1-helix Ca2+-permeable pore
        els.append(polygon(regular_polygon_pts(cx, cy, 9.5, 5, rot_deg=rot0), fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 4.2, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.0, role="detail"))
    elif mode == "zar1_pore":
        # Side-view resistosome wheel inserting alpha1-helix Ca2+ funnel through plasma membrane (`lipid_bilayer`)
        y_mid = 50.0 + sub_v * 1.6
        els.extend(lipid_bilayer(16.5, 111.5, y_mid, 7.5, p, curve=dv, head_r=1.7, gap_ranges=[(54.0, 74.0)], max_heads_per_leaflet=14))
        # Central transmembrane funnel
        els.append(path("M 56 44 L 72 44 L 70 68 L 58 68 Z", fill=q["base"], stroke=q["stroke"], sw=1.35, role="contour"))
        # Cytoplasmic pentameric wheel canopy below membrane
        els.append(ellipse(64.0, 76.0, 34.0, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for dx in (-22.0, -11.0, 0.0, 11.0, 22.0):
            els.append(circle(64.0 + dx, 76.0, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Ca2+ influx arrow driving hypersensitive cell death (HR)
        els.extend(straight_arrow(64.0, 20.0, 64.0, 104.0, stroke=r["stroke"], sw=1.5, head_size=4.2))
        els.append(circle(64.0, 22.0, 3.2, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == "tir_tetramer":
        # Tetrameric TIR-NLR resistosome (RPP1/ROQ1) NADase holoenzyme producing pRib-AMP / ADPr-ATP
        cx, cy = 64.0, 64.0
        for k in range(4):
            a = math.radians(rot0 + 45.0 + k * 90.0)
            lx, ly = cx + 24.0 * math.cos(a), cy + 24.0 * math.sin(a)
            els.append(circle(lx, ly, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx + 12.0 * math.cos(a), cy + 12.0 * math.sin(a), 7.0, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        # Central asymmetric TIR catalytic NADase dimer-of-dimers
        els.append(rect(55.0, 55.0, 18.0, 18.0, rx=4.0, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.extend(straight_arrow(64.0, 76.0, 64.0, 108.0, stroke=r["stroke"], sw=1.35, head_size=3.8))
    else:
        # Integrated PTI (surface PRR-BAK1) + ETI (intracellular NLR) mutual potentiation & ROS burst
        els.extend(lipid_bilayer(16.5, 111.5, 42.0 + sub_v * 1.4, 6.5, p, curve=dv * 0.8, head_r=1.6, gap_ranges=[(28.0, 48.0)], max_heads_per_leaflet=12))
        # PRR + BAK1 recognizing PAMP
        els.append(rect(31.0, 24.0, 7.0, 32.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(40.0, 28.0, 6.5, 28.0, rx=3.0, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(circle(36.0, 21.0, 3.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Intracellular effector (right) activating NLR complex
        els.extend(straight_arrow(88.0, 20.0, 88.0, 64.0, stroke=r["stroke"], sw=1.25, dash="3 2", head_size=3.4))
        els.append(polygon(regular_polygon_pts(88.0, 76.0, 11.0, 5), fill=r["tint"], stroke=r["stroke"], sw=1.35, role="contour"))
        # MAPK / RBOHD ROS burst convergence
        els.extend(curved_arrow(38.0, 58.0, 42.0, 84.0, 56.0, 94.0, stroke=p["stroke"], sw=1.3, head_size=3.5))
        els.extend(curved_arrow(78.0, 82.0, 72.0, 92.0, 66.0, 94.0, stroke=r["stroke"], sw=1.3, head_size=3.5))
        els.append(circle(61.0, 98.0, 7.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
    return els


def render_31_agrobacterium_tdna(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Agrobacterium T-DNA transfer (Ti plasmid, T4SS pilus, nuclear integration) & protoplast RNP."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("t4ss_transfer", "ti_plasmid", "protoplast_rnp", "floral_dip")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8

    els: List[str] = []
    if mode == "ti_plasmid":
        # Circular Ti / binary vector plasmid map with T-DNA (LB/RB), Vir region, Ori & selectable marker
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 38.0, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(cx, cy, 33.0, fill="none", stroke=p["base"], sw=1.0, role="detail"))
        # Highlighted T-DNA arc (top-right) & Vir operon arc (bottom-left)
        rot = -85.0 + sub_v * 14.0
        for a0, a1, col, sw in ((rot, rot + 110.0, r["stroke"], 3.2), (rot + 150.0, rot + 275.0, q["stroke"], 3.0)):
            # Keep stroke-width <= 1.75 by drawing double parallel arcs or wedge ribbon!
            outer = [(cx + 40.5 * math.cos(math.radians(a0 + (a1 - a0) * k / 16.0)), cy + 40.5 * math.sin(math.radians(a0 + (a1 - a0) * k / 16.0))) for k in range(17)]
            inner = [(cx + 31.5 * math.cos(math.radians(a0 + (a1 - a0) * k / 16.0)), cy + 31.5 * math.sin(math.radians(a0 + (a1 - a0) * k / 16.0))) for k in range(17)]
            fill_c = r["tint"] if col == r["stroke"] else q["tint"]
            els.append(path(pts_to_d(outer + list(reversed(inner)), closed=True), fill=fill_c, stroke=col, sw=1.25, role="contour"))
        # LB & RB T-DNA border markers + Ori origin-of-replication & selectable marker nodes
        for a_deg in (rot, rot + 110.0):
            a = math.radians(a_deg)
            els.append(circle(cx + 36.0 * math.cos(a), cy + 36.0 * math.sin(a), 3.4, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        a_ori = math.radians(rot + 305.0)
        els.append(circle(cx + 36.0 * math.cos(a_ori), cy + 36.0 * math.sin(a_ori), 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        a_sel = math.radians(rot + 130.0)
        els.append(circle(cx + 36.0 * math.cos(a_sel), cy + 36.0 * math.sin(a_sel), 3.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        # Internal B-DNA helix symbol showing transgene cassette
        els.extend(bdna_helix(46.0, 64.0, 82.0, 64.0, 5.0, 1.5, p, sw=1.2))
    elif mode == "protoplast_rnp":
        # Wall-less plant protoplast receiving PEG-mediated CRISPR-Cas9 RNP complex
        els.append(circle(64.0, 66.0, 36.0 + sub_v * 0.7, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(dashed_circle(64.0, 66.0, 32.0 + sub_v * 0.7, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
        # Nucleus + genomic DNA edit target
        els.append(circle(64.0 + dv * 0.8, 72.0, 16.5, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.extend(bdna_helix(51.0 + dv * 0.8, 72.0, 77.0 + dv * 0.8, 72.0, 3.5, 1.3 + sub_v * 0.1, q, sw=1.1))
        # Cas9 RNP ribonucleoprotein entering from top
        els.append(ellipse(64.0, 26.0, 11.0, 7.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(path("M 56 26 Q 64 21 72 26", fill="none", stroke=WHITE_LUMEN, sw=1.2, role="detail"))
        els.extend(straight_arrow(64.0, 34.0, 64.0, 54.0, stroke=r["stroke"], sw=1.35, head_size=3.6))
    elif mode == "floral_dip":
        # Arabidopsis floral-dip transformation beaker with inverted inflorescence & Agrobacterium suspension
        els.append(path("M 30 56 L 30 104 Q 30 108 35 108 L 93 108 Q 98 108 98 104 L 98 56", fill="none", stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(rect(31.5, 68.0, 65.0, 38.5, rx=2.5, fill=q["tint"], stroke=q["shade"], sw=1.0, role="detail"))
        # Inverted plant stem, basal rosette leaves & submerged flower buds in bacterial suspension
        els.append(line(64.0, 18.0, 64.0, 88.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(oval_leaf_d(52.0, 32.0 + sub_v * 1.2, 16.0, 7.5, 25.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path(oval_leaf_d(76.0, 32.0 + sub_v * 1.2, 16.0, 7.5, -25.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(line(34.0, 68.0, 94.0, 68.0, stroke=q["stroke"], sw=1.1, role="detail", dash="3 2"))
        for bx, by in ((52.0, 84.0), (64.0, 92.0), (76.0, 84.0)):
            els.append(circle(bx, by, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        bact = [(42.0 + (k * 9 + idx * 3) % 44, 76.0 + (k % 3) * 10.0, 1.7) for k in range(6)]
        els.append(batched_circles_path(bact, fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
    else:
        # Agrobacterium rod (left) docked via T4SS pilus to plant cell wall/membrane & host nucleus (right)
        els.append(rect(17.0, 44.0, 26.0, 40.0, rx=12.0, fill=r["tint"], stroke=r["stroke"], sw=1.45, role="contour"))
        # Circular Ti plasmid inside bacterium
        els.append(circle(30.0, 64.0, 7.5, fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        # Type IV Secretion System (T4SS) conjugative bridge
        els.append(rect(42.0, 60.0, 16.0, 8.0, rx=2.0, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
        # Host plant cell wall & plasma membrane (right)
        els.append(rect(56.0, 20.0, 55.0, 88.0, rx=6.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(61.0, 25.0, 45.0, 78.0, rx=4.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Host nucleus & chromosomal integration target
        els.append(circle(86.0, 64.0, 17.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.extend(bdna_helix(74.0, 68.0, 98.0, 68.0, 3.0, 1.3, q, sw=1.05))
        # ssT-DNA + VirD2 pilot protein traveling across T4SS into nucleus
        els.append(path(wavy_line_d(34.0, 64.0 + dv * 0.6, 74.0, 60.0 + dv * 0.8, amp=1.8 + sub_v * 0.25, cycles=2.8 + sub_v * 0.3), fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(circle(74.0, 60.0 + dv * 0.8, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    return els


def render_32_gene_gun_biolistics(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Biolistic gene-gun helium particle bombardment chamber & plant tissue-culture regeneration."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("gene_gun", "callus_regen", "somatic_embryo", "microprop")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8

    els: List[str] = []
    if mode == "gene_gun":
        # Vacuum chamber frame
        els.append(rect(24.0, 18.0, 80.0, 92.0, rx=5.0, fill=TISSUE_BG, stroke=q["stroke"], sw=1.45, role="contour"))
        # Helium gas acceleration tube & rupture disk at top
        els.append(rect(52.0, 18.0, 24.0, 15.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(line(46.0, 33.0, 82.0, 33.0, stroke=r["stroke"], sw=1.55, role="contour"))
        # Macrocarrier disk & stopping screen mesh
        els.append(rect(42.0, 44.0, 44.0, 4.5, rx=1.5, fill=r["base"], stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(line(32.0, 58.0, 96.0, 58.0, stroke=q["stroke"], sw=1.3, role="detail", dash="3 2"))
        # Spray of DNA-coated gold/tungsten microprojectiles fanning down onto target callus dish
        spread_rays = []
        gold_dots: List[Tuple[float, float, float]] = []
        n_proj = 4 + sub_v
        for k in range(n_proj):
            u = (k / max(1, n_proj - 1)) - 0.5
            tx = 64.0 + u * (42.0 + sub_v * 1.8)
            spread_rays.append(f"M 64 49 L {fmt(tx)} 88")
            gold_dots.append((64.0 + u * 26.0, 71.0 + (k % 2) * 5.0, 1.9))
            gold_dots.append((tx, 89.0, 1.8))
        els.append(path(" ".join(spread_rays), fill="none", stroke=r["shade"], sw=0.95, role="detail", dash="2 2"))
        els.append(batched_circles_path(gold_dots, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Target petri dish & plant callus explant at bottom
        els.append(rect(34.0, 90.0, 60.0, 14.0, rx=3.5, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64.0, 94.0, 20.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif mode == "callus_regen":
        # 3-step tissue culture regeneration: Explant -> Undifferentiated Callus -> Shoot/Root Plantlet
        els.append(rect(18.0, 78.0, 92.0, 24.0, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        # Left: leaf explant disc
        els.append(circle(32.0, 74.0, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Middle: proliferating undifferentiated callus mound
        callus = [(58.0, 74.0, 4.8 + sub_v * 0.25), (64.0, 70.0 - sub_v * 0.5, 5.4), (70.0, 74.0, 4.8 + sub_v * 0.25), (64.0, 76.0, 5.0)]
        els.append(batched_circles_path(callus, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
        # Right: regenerated shoot & roots on MS agar medium
        shoot_top = 48.0 - sub_v * 2.2
        els.append(line(94.0, 78.0, 94.0, shoot_top, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(oval_leaf_d(86.0, shoot_top + 8.0, 14.0, 7.5, -35.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path(oval_leaf_d(102.0, shoot_top + 8.0, 14.0, 7.5, 35.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path("M 94 78 Q 90 88 86 96 M 94 78 Q 98 89 102 96", fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        # Auxin/Cytokinin progression arrows
        els.extend(straight_arrow(41.0, 64.0, 52.0, 64.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(76.0, 64.0, 84.0, 64.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
    elif mode == "somatic_embryo":
        # Somatic embryogenesis progression: Globular -> Heart -> Torpedo -> Cotyledonary stage
        # 1. Globular + basal suspensor filament
        els.append(circle(26.0, 64.0 + dv * 0.6, 7.2 + sub_v * 0.35, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(26.0, 72.0 + dv * 0.6, 26.0, 86.0, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(26.0, 88.0, 2.2, fill=r["tint"], stroke=r["stroke"], sw=0.85, role="detail"))
        # 2. Heart stage + SAM primordium dot
        hy = dv * 0.7
        els.append(path(f"M 54 {fmt(74 + hy)} C 44 {fmt(64 + hy)} 43 {fmt(52 + hy)} 50 {fmt(52 + hy)} C 53 {fmt(52 + hy)} 54 {fmt(56 + hy)} 54 {fmt(56 + hy)} C 54 {fmt(56 + hy)} 55 {fmt(52 + hy)} 58 {fmt(52 + hy)} C 65 {fmt(52 + hy)} 64 {fmt(64 + hy)} 54 {fmt(74 + hy)} Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(54.0, 60.0 + hy, 2.1, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # 3. Torpedo / Cotyledonary stage + provascular central axis
        ty = 38.0 - sub_v * 1.4
        els.append(path(f"M 92 86 L 86 58 Q 80 {fmt(ty + 4)} 86 {fmt(ty)} Q 91 {fmt(ty + 6)} 92 52 Q 93 {fmt(ty + 6)} 98 {fmt(ty)} Q 104 {fmt(ty + 4)} 98 58 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(92.0, 54.0, 92.0, 80.0, stroke=p["tint"], sw=1.05, role="detail"))
        els.extend(straight_arrow(36.0, 64.0, 43.0, 64.0, stroke=q["stroke"], sw=1.2, head_size=3.0))
        els.extend(straight_arrow(67.0, 64.0, 78.0, 64.0, stroke=q["stroke"], sw=1.2, head_size=3.0))
    else:
        # Sterile magenta culture vessel with micropropagated clonal plantlet on agar
        els.append(rect(34.0, 22.0, 60.0, 86.0, rx=5.0, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.45, role="contour"))
        els.append(rect(32.0, 18.0, 64.0, 9.0, rx=2.5, fill=q["base"], stroke=q["stroke"], sw=1.3, role="contour"))
        agar_y = 80.0 + sub_v * 1.0
        els.append(rect(36.0, agar_y, 56.0, 106.0 - agar_y, rx=2.5, fill=q["tint"], stroke=q["shade"], sw=1.0, role="detail"))
        els.append(line(64.0, agar_y, 64.0, 38.0 + sub_v * 1.6, stroke=p["stroke"], sw=1.5, role="contour"))
        for ly, sz in ((64.0, 14.5 + sub_v * 0.7), (50.0, 12.5 + sub_v * 0.6)):
            els.append(path(oval_leaf_d(54.0, ly, sz, 7.5, -30.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(path(oval_leaf_d(74.0, ly, sz, 7.5, 30.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path("M 64 82 Q 56 92 48 100 M 64 82 L 64 102 M 64 82 Q 72 92 80 100", fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    return els


# ===========================================================================
# GROUP 8: ABIOTIC STRESS, CONTROLLED AG & CLIMATE BIO (Archetypes 33-40)
# ===========================================================================

def render_33_drought_salinity_stress(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Abiotic stress phenotypes: drought wilting, salt Na+ exclusion, heat shock, flood aerenchyma."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    stress = prm.get("stress", ("drought", "salinity", "heat", "flooding_aerenchyma")[idx % 4])
    sub_v = idx // 4
    dv = (sub_v - 2.5) * 1.8

    els: List[str] = []
    if stress == "flooding_aerenchyma":
        # Root cortex cross-section forming lysigenous aerenchyma O2 air canals under waterlogging
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 43.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        n_canals = 5 + (sub_v % 5)
        rot_a = sub_v * 11.0
        for k in range(n_canals):
            a0 = math.radians(rot_a + k * (360.0 / n_canals) + 8.0)
            a1 = math.radians(rot_a + (k + 1) * (360.0 / n_canals) - 8.0)
            am = 0.5 * (a0 + a1)
            pts = [
                (cx + 18.0 * math.cos(a0), cy + 18.0 * math.sin(a0)),
                (cx + 36.0 * math.cos(a0), cy + 36.0 * math.sin(a0)),
                (cx + 38.0 * math.cos(am), cy + 38.0 * math.sin(am)),
                (cx + 36.0 * math.cos(a1), cy + 36.0 * math.sin(a1)),
                (cx + 18.0 * math.cos(a1), cy + 18.0 * math.sin(a1)),
            ]
            els.append(path(pts_to_d(pts, closed=True), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(cx, cy, 14.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 5.5, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
    elif stress == "salinity":
        # Plant root/cell in high-Na+ soil showing SOS1 efflux & NHX1 vacuolar Na+ sequestration
        els.append(rect(22.0, 22.0, 84.0, 62.0, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(34.0, 32.0, 60.0, 38.0, rx=8.0, fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour"))
        # Crystalline NaCl salt cubes in lower soil zone
        els.append(rect(16.5, 88.0, 95.0, 22.0, rx=3.0, fill=TISSUE_BG, stroke=r["stroke"], sw=1.15, role="detail"))
        for k in range(4 + (sub_v % 3)):
            sx = 22.0 + k * (76.0 / (4 + (sub_v % 3))) + sub_v * 0.9
            els.append(rect(sx, 94.0, 6.8, 6.8, rx=1.0, fill=WHITE_LUMEN, stroke=r["stroke"], sw=1.0, role="detail"))
        # NHX1 vacuolar sequestration arrow (up into vacuole) & SOS1 Na+ efflux (outward)
        els.extend(straight_arrow(64.0 + dv, 82.0, 64.0 + dv, 64.0, stroke=q["stroke"], sw=1.35, head_size=3.5))
        els.extend(straight_arrow(44.0, 78.0, 44.0, 92.0, stroke=r["stroke"], sw=1.3, head_size=3.5))
        na_dots = [(44.0 + k * 8.5, 45.0 + ((k + sub_v) % 3) * 5.0, 2.2) for k in range(4 + (sub_v % 3))]
        els.append(batched_circles_path(na_dots, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif stress == "heat":
        # Heat-stressed curling shoot + solar radiant waves + thermometer spike
        els.append(line(18.0, 96.0, 110.0, 96.0, stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(path("M 56 96 Q 54 68 60 46", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Curled/wilted heat-stressed leaves
        els.append(path("M 58 64 C 42 54 30 66 36 78 C 42 70 50 68 58 68 Z", fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(path("M 60 54 C 78 46 88 58 82 70 C 76 62 68 58 60 58 Z", fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        # Radiant heat waves from top-left
        els.append(path(wavy_line_d(20.0, 22.0, 44.0, 38.0, amp=2.2, cycles=3.0), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(wavy_line_d(34.0, 18.0, 56.0, 34.0, amp=2.2, cycles=3.0), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        # High-temperature thermometer gauge on right
        merc_top = 28.0 + sub_v * 3.8
        els.append(rect(95.0, 24.0, 8.0, 52.0, rx=4.0, fill=WHITE_LUMEN, stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(circle(99.0, 80.0, 7.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(rect(97.2, merc_top, 3.6, 76.0 - merc_top, rx=1.5, fill=r["base"], stroke="none"))
    else:
        # Drought phenotype: cracked dry soil, deep foraging taproot, drooping/rolling leaves
        soil_y = 62.0 + sub_v * 1.6
        els.append(rect(16.5, soil_y, 95.0, 110.0 - soil_y, rx=3.0, fill=TISSUE_BG, stroke=r["stroke"], sw=1.2, role="contour"))
        # Soil desiccation cracks
        els.append(path(f"M 26 {fmt(soil_y)} L 30 {fmt(soil_y + 12)} L 25 {fmt(soil_y + 22)} M 96 {fmt(soil_y)} L 91 {fmt(soil_y + 13)} L 97 {fmt(soil_y + 24)} M 42 {fmt(soil_y)} L 45 {fmt(soil_y + 9)}", fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        # Deep taproot foraging toward deep water table
        els.append(path(f"M 64 {fmt(soil_y)} L 64 {fmt(cl(96 + sub_v * 2.0))} M 64 {fmt(soil_y + 12)} L 52 {fmt(soil_y + 24)} M 64 {fmt(soil_y + 20)} L 76 {fmt(soil_y + 32)}", fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(rect(18.0, 102.0, 92.0, 7.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
        # Drooping wilted shoot above ground
        els.append(path("M 64 66 Q 62 46 66 30", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 64 46 C 46 38 30 48 26 62 C 38 52 50 49 64 52 Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 65 40 C 84 34 98 44 102 58 C 90 48 78 45 65 46 Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Evaporative transpiration vapor loss waves
        els.append(path(wavy_line_d(46.0, 32.0, 46.0, 18.0, amp=1.8, cycles=2.0), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(path(wavy_line_d(82.0, 30.0, 82.0, 17.0, amp=1.8, cycles=2.0), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
    return els


def render_34_vertical_hydroponics(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Vertical farming rack, NFT/DWC/aeroponic mist chambers, full-spectrum LEDs & nutrient loop."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    sys_type = prm.get("sys", ("vertical_rack", "dwc_aerated", "aeroponic_mist", "nft_channel")[idx % 4])
    sub_v = idx // 4
    tiers = prm.get("tiers", 2 + (sub_v % 3))

    els: List[str] = []
    if sys_type == "vertical_rack":
        # Multi-tier vertical hydroponic farm rack with LED bars & leafy canopies
        els.append(rect(22.0, 18.0, 84.0, 92.0, rx=3.5, fill="none", stroke=q["stroke"], sw=1.5, role="contour"))
        th = 86.0 / tiers
        n_rosettes = 3 if (idx % 2 == 0) else 4
        led_w = 66.0 + (idx % 5) * 1.8
        for t in range(tiers):
            y_base = 22.0 + (t + 1) * th - 5.0
            y_led = 22.0 + t * th + 2.0
            # LED bar & magenta/blue light cone
            els.append(rect(64.0 - 0.5 * led_w, y_led, led_w, 3.5, rx=1.2, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
            # Hydroponic tray
            els.append(rect(25.0, y_base, 78.0, 6.0, rx=1.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
            # Leafy crop rosettes per tier
            for k in range(n_rosettes):
                px = 34.0 + k * (60.0 / max(1, n_rosettes - 1))
                els.append(ellipse(px - 3.6, y_base - 4.0, 4.6, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
                els.append(ellipse(px + 3.6, y_base - 4.0, 4.6, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Side recirculating pump pipe
        els.extend(straight_arrow(109.5, 104.0, 109.5, 24.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
    elif sys_type == "dwc_aerated":
        # Deep-water culture tank with floating raft, submerged roots & air-stone O2 bubbles
        raft_y = 48.0 + sub_v * 1.8
        els.append(rect(20.0, raft_y + 2.0, 88.0, 108.0 - raft_y, rx=4.0, fill=q["tint"], stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(rect(22.0, raft_y, 84.0, 6.5, rx=2.0, fill=TISSUE_BG, stroke=q["stroke"], sw=1.2, role="contour"))
        # 3 plants with leafy shoots above raft & suspended fibrous roots in aerated solution
        for kx in (38.0, 64.0, 90.0):
            els.append(path(oval_leaf_d(kx - 7.0, raft_y - 12.0, 14.0, 7.5, -35.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(oval_leaf_d(kx + 7.0, raft_y - 12.0, 14.0, 7.5, 35.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(f"M {fmt(kx)} {fmt(raft_y + 6)} Q {fmt(kx - 5)} {fmt(raft_y + 22)} {fmt(kx - 2)} {fmt(cl(raft_y + 40))} M {fmt(kx)} {fmt(raft_y + 6)} Q {fmt(kx + 5)} {fmt(raft_y + 22)} {fmt(kx + 3)} {fmt(cl(raft_y + 38))}", fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        # Bottom air-stone & rising O2 bubbles
        els.append(rect(52.0, 100.0, 24.0, 5.5, rx=2.0, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        bubs = [(54.0 + k * 4.5, 93.0 - ((k + sub_v) % 4) * 6.0, 1.8) for k in range(5 + (sub_v % 3))]
        els.append(batched_circles_path(bubs, fill=WHITE_LUMEN, stroke=q["stroke"], sw=0.85, role="detail"))
    elif sys_type == "aeroponic_mist":
        # Aeroponic mist chamber with suspended root zone & upward fogging nozzles
        lid_y = 44.0 + sub_v * 1.6
        els.append(rect(22.0, lid_y + 2.0, 84.0, 108.0 - lid_y, rx=5.0, fill=WHITE_LUMEN, stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(rect(22.0, lid_y, 84.0, 6.0, rx=2.0, fill=TISSUE_BG, stroke=q["stroke"], sw=1.25, role="contour"))
        for kx in (44.0, 84.0):
            els.append(path(oval_leaf_d(kx - 8.0, lid_y - 12.0, 16.0, 8.0, -30.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(path(oval_leaf_d(kx + 8.0, lid_y - 12.0, 16.0, 8.0, 30.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(path(f"M {fmt(kx)} {fmt(lid_y + 6)} Q {fmt(kx - 7)} {fmt(lid_y + 22)} {fmt(kx - 4)} {fmt(lid_y + 36)} M {fmt(kx)} {fmt(lid_y + 6)} L {fmt(kx)} {fmt(lid_y + 38)} M {fmt(kx)} {fmt(lid_y + 6)} Q {fmt(kx + 7)} {fmt(lid_y + 22)} {fmt(kx + 4)} {fmt(lid_y + 36)}", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        # Mist manifold pipe & aerosol spray droplets
        els.append(line(24.0, 100.0, 104.0, 100.0, stroke=q["stroke"], sw=1.45, role="contour"))
        for nx in (44.0, 64.0, 84.0):
            els.append(rect(nx - 2.5, 95.0, 5.0, 5.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        mist = [(34.0 + k * 7.2, 87.0 - ((k + sub_v) % 3) * 5.5, 1.5) for k in range(8 + (sub_v % 3))]
        els.append(batched_circles_path(mist, fill=q["tint"], stroke=q["stroke"], sw=0.8, role="detail"))
    else:
        # Sloped Nutrient Film Technique (NFT) gully with thin flowing film & sump reservoir
        slope = 8.0 + sub_v * 2.2
        els.append(path(f"M 18 44 L 106 {fmt(44 + slope)} L 106 {fmt(56 + slope)} L 18 56 Z", fill=q["tint"], stroke=q["stroke"], sw=1.45, role="contour"))
        for k in range(3):
            kx = 34.0 + k * 28.0
            ky = 44.0 + (kx - 18.0) / 88.0 * slope
            els.append(path(oval_leaf_d(kx - 6.0, ky - 10.0, 14.0, 7.0, -35.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(oval_leaf_d(kx + 6.0, ky - 10.0, 14.0, 7.0, 35.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Thin nutrient film flow arrow & bottom recirculating sump tank
        els.extend(straight_arrow(24.0, 52.0, 98.0, 52.0 + slope * 0.85, stroke=q["stroke"], sw=1.25, head_size=3.4))
        els.append(rect(24.0, 86.0, 80.0, 22.0, rx=3.5, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.extend(straight_arrow(102.0, 58.0 + slope, 102.0, 85.0, stroke=q["stroke"], sw=1.2, head_size=3.0))
        els.extend(straight_arrow(22.0, 86.0, 22.0, 58.0, stroke=r["stroke"], sw=1.2, head_size=3.0))
    return els


def render_35_algal_photobioreactor(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Microalgal photobioreactors: tubular serpentine, flat-panel, airlift column & raceway pond."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    design = prm.get("design", ("tubular", "flat_panel", "airlift", "raceway")[idx % 4])
    sub_v = idx // 4

    els: List[str] = []
    if design == "tubular":
        # Serpentine tubular glass photobioreactor + degasser column
        n_loops = 3 + (sub_v % 4)
        tube_h = 70.0 / n_loops
        tube_w = 60.0 + sub_v * 1.4
        for k in range(n_loops):
            ty = 24.0 + k * tube_h
            els.append(rect(20.0, ty, tube_w, 7.5, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            if k < n_loops - 1:
                sx = (20.0 + tube_w) if k % 2 == 0 else 20.0
                dx = 5.0 if k % 2 == 0 else -5.0
                els.append(path(f"M {fmt(sx)} {fmt(ty + 3.5)} Q {fmt(cl(sx + dx * 2))} {fmt(ty + 0.5 * tube_h + 3.5)} {fmt(sx)} {fmt(ty + tube_h + 3.5)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Vertical O2 degasser / CO2 sparger column on right
        els.append(rect(94.0, 20.0, 15.0, 86.0, rx=4.0, fill=p["tint"], stroke=q["stroke"], sw=1.4, role="contour"))
        bubs = [(101.5, 92.0 - k * (13.0 + sub_v * 0.4), 2.0) for k in range(5)]
        els.append(batched_circles_path(bubs, fill=WHITE_LUMEN, stroke=q["stroke"], sw=0.85, role="detail"))
        # Incident photon arrows
        els.extend(straight_arrow(34.0, 16.5, 42.0, 23.0, stroke=r["stroke"], sw=1.15, head_size=2.8))
        els.extend(straight_arrow(64.0, 16.5, 72.0, 23.0, stroke=r["stroke"], sw=1.15, head_size=2.8))
    elif design == "flat_panel":
        # Flat-panel algal photobioreactor slab with bottom CO2 sparger & bubbling culture
        fill_top = 28.0 + sub_v * 3.0
        els.append(rect(34.0, 20.0, 60.0, 86.0, rx=4.5, fill=p["tint"], stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(rect(37.0, fill_top, 54.0, 103.0 - fill_top, rx=2.5, fill=p["base"], stroke="none"))
        # Rising CO2 microbubbles & suspended microalgae cells
        bubs = [(45.0 + k * 9.0, 94.0 - ((k + sub_v) % 3) * 14.0, 2.2) for k in range(5)]
        els.append(batched_circles_path(bubs, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
        algae = [(44.0 + k * 10.0, fill_top + 10.0 + (k % 2) * 12.0, 2.4) for k in range(5)]
        els.append(batched_circles_path(algae, fill=p["shade"], stroke=p["stroke"], sw=0.85, role="detail"))
        # Solar photon rays hitting flat panel face from left
        for ry in (36.0, 56.0, 76.0):
            els.extend(straight_arrow(17.0, ry - 4.0, 31.0, ry + 2.0, stroke=r["stroke"], sw=1.2, head_size=3.2))
        # CO2 inlet bottom & O2/biomass outlet right
        els.extend(straight_arrow(64.0, 111.0, 64.0, 102.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
        els.extend(straight_arrow(95.0, 44.0, 110.0, 44.0, stroke=p["stroke"], sw=1.25, head_size=3.2))
    elif design == "airlift":
        # Concentric draft-tube airlift bubble-column photobioreactor with internal circulation loop
        dw = 20.0 + sub_v * 2.0
        els.append(rect(36.0, 20.0, 56.0, 88.0, rx=14.0, fill=p["tint"], stroke=q["stroke"], sw=1.5, role="contour"))
        # Inner draft riser tube
        els.append(rect(64.0 - 0.5 * dw, 34.0 + sub_v * 1.2, dw, 56.0 - sub_v * 1.5, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Upward riser bubbles & downward annulus circulation arrows
        els.extend(straight_arrow(64.0, 88.0, 64.0, 40.0, stroke=WHITE_LUMEN, sw=1.35, head_size=3.6))
        els.extend(straight_arrow(43.0, 42.0, 43.0, 84.0, stroke=p["stroke"], sw=1.25, head_size=3.2))
        els.extend(straight_arrow(85.0, 42.0, 85.0, 84.0, stroke=p["stroke"], sw=1.25, head_size=3.2))
        # Bottom CO2 sparger nozzle
        els.append(ellipse(64.0, 100.0, 8.0 + sub_v * 0.6, 3.2, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
    else:
        # Open raceway pond (oval top-down channel with central baffle wall & rotating paddlewheel)
        pw_x = 46.0 + sub_v * 4.5
        els.append(rect(18.0, 34.0, 92.0, 60.0, rx=30.0, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(rect(34.0, 50.0, 60.0, 28.0, rx=14.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # Central divider island
        els.append(line(40.0, 64.0, 88.0, 64.0, stroke=q["stroke"], sw=1.5, role="contour"))
        # Paddlewheel mixing blades in lower channel
        els.append(rect(pw_x, 78.0, 20.0, 16.0, rx=2.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        for bx in (pw_x + 5.0, pw_x + 10.0, pw_x + 15.0):
            els.append(line(bx, 78.0, bx, 94.0, stroke=r["stroke"], sw=1.1, role="detail"))
        # Circulatory flow arrows in upper & lower channels
        els.extend(straight_arrow(42.0, 42.0, 84.0, 42.0, stroke=WHITE_LUMEN, sw=1.35, head_size=3.5))
        els.extend(straight_arrow(88.0, 86.0, 78.0, 86.0, stroke=WHITE_LUMEN, sw=1.3, head_size=3.2))
    return els


def render_36_soil_carbon_sequestration(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Soil organic carbon (SOC) multi-horizon profile, deep perennial roots & MAOM aggregates."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    root_depth = prm.get("depth", 36.0 + (idx % 7) * 3.5)
    tillage = prm.get("tillage", idx % 5 == 4)
    profile_mode = idx % 5  # 0=deep perennial MAOM, 1=mycorrhizal hyphal sink, 2=compost/terra-preta O-horizon, 3=bioturbation/cast burrows, 4=tillage/erosion efflux
    o_h = (15.0 if profile_mode == 2 else 9.5) + (idx % 4) * 1.3
    a_h = 20.0 + ((idx * 3) % 5) * 1.6

    els: List[str] = []
    # Soil O / A / B / C horizons
    if tillage or profile_mode == 4:
        # Furrowed/tilled disturbed topsoil surface wave
        furrow_d = (
            f"M 16.5 52 Q 28 46 40 52 Q 52 57 64 51 Q 76 46 88 52 Q 100 57 111.5 51 "
            f"L 111.5 {fmt(50.0 + o_h)} L 16.5 {fmt(50.0 + o_h)} Z"
        )
        els.append(path(furrow_d, fill=r["shade"], stroke=r["stroke"], sw=1.2, role="contour"))
    else:
        els.append(rect(16.5, 50.0, 95.0, o_h, rx=2.0, fill=r["shade"], stroke=r["stroke"], sw=1.2, role="contour"))
    els.append(rect(16.5, 50.0 + o_h, 95.0, a_h, fill=r["tint"], stroke=r["stroke"], sw=1.15, role="contour"))
    els.append(rect(16.5, 50.0 + o_h + a_h, 95.0, 110.0 - (50.0 + o_h + a_h), rx=2.0, fill=TISSUE_BG, stroke=r["stroke"], sw=1.2, role="contour"))

    # Perennial cover-crop canopy above soil (taller twin-culm or broadleaf depending on profile mode)
    canopy_h = 20.0 + (idx % 4) * 2.5
    els.append(line(64.0, 50.0, 64.0, canopy_h, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(oval_leaf_d(52.0, canopy_h + 13.0, 18.0, 8.5, -35.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path(oval_leaf_d(76.0, canopy_h + 13.0, 18.0, 8.5, 35.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    if profile_mode in (0, 2):
        els.append(path(oval_leaf_d(54.0, canopy_h + 3.0, 14.0, 7.0, -50.0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path(oval_leaf_d(74.0, canopy_h + 3.0, 14.0, 7.0, 50.0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif profile_mode == 1:
        # Secondary tiller culms for perennial grass / prairie canopy
        els.append(path("M 64 50 Q 56 36 48 22 M 64 50 Q 72 36 80 22", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    # Deep fibrous carbon-pumping root network
    max_y = cl(50.0 + root_depth, 74.0, 108.0)
    spread = 22.0 + (idx % 4) * 3.0
    root_cmds = [
        f"M 64 50 L 64 {fmt(max_y)}",
        f"M 64 56 Q {fmt(64 - spread * 0.6)} 68 {fmt(cl(64 - spread))} {fmt(cl(max_y - 6))}",
        f"M 64 56 Q {fmt(64 + spread * 0.6)} 68 {fmt(cl(64 + spread))} {fmt(cl(max_y - 6))}",
        f"M 64 68 Q {fmt(64 - spread * 0.45)} 80 {fmt(cl(64 - spread * 0.72))} {fmt(cl(max_y - 2))}",
        f"M 64 68 Q {fmt(64 + spread * 0.45)} 80 {fmt(cl(64 + spread * 0.72))} {fmt(cl(max_y - 2))}",
    ]
    els.append(path(" ".join(root_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    # Profile-specific subsoil biogeochemical structure
    if profile_mode == 1:
        # Extraradical mycorrhizal fungal hyphal carbon transfer network
        hyphae = (
            f"M 42 74 Q 32 78 24 88 M 86 74 Q 96 78 104 88 "
            f"M 48 86 Q 36 92 26 102 M 80 86 Q 92 92 102 102"
        )
        els.append(path(hyphae, fill="none", stroke=q["stroke"], sw=1.05, role="detail", dash="2.5 2"))
    elif profile_mode == 2:
        # Pyrogenic terra-preta / compost dark charcoal polygon inclusions in A-horizon
        els.append(polygon([(28, 66), (35, 64), (37, 71), (30, 73)], fill=r["stroke"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(polygon([(88, 68), (95, 65), (98, 72), (91, 75)], fill=r["stroke"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif profile_mode == 3:
        # Earthworm bioturbation vertical burrow & cast mounds
        els.append(path("M 32 50 C 28 66 38 78 32 96", fill="none", stroke=q["stroke"], sw=1.55, role="detail", dash="3 2"))
        els.append(ellipse(32.0, 49.0, 5.2, 2.6, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))

    # MAOM mineral-associated organic matter & humus carbon nodules in A/B horizons
    shift_x = ((idx % 5) - 2) * 1.8
    maom = [
        (30.0 + shift_x, 73.0, 3.5), (48.0, 79.0, 3.1), (80.0, 75.0, 3.5), (96.0 - shift_x, 79.0, 3.0),
        (36.0, 96.0, 3.1), (64.0 + shift_x, 98.0, 3.6), (90.0, 96.0, 3.1),
    ]
    els.append(batched_circles_path(maom, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))

    # Atmospheric CO2 drawdown arrow vs soil respiration efflux arrow
    els.extend(straight_arrow(28.0, 18.0, 28.0, 46.0, stroke=q["stroke"], sw=1.4, head_size=3.8))
    if tillage:
        # Large upward CO2 efflux under conventional tillage disturbance
        els.extend(straight_arrow(98.0, 52.0, 98.0, 20.0, stroke=r["stroke"], sw=1.5, head_size=4.0))
    else:
        # Small dashed microbial respiration balance
        els.extend(straight_arrow(98.0, 48.0, 98.0, 28.0, stroke=r["shade"], sw=1.1, dash="3 2", head_size=3.0))
    return els


def render_37_biochar_microbial_ccus(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Biochar honeycomb matrix, pyrolysis kiln, basalt enhanced rock weathering & microbial CCUS."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("biochar_pores", "pyrolysis", "rock_weathering", "microbial_ccus")[idx % 4])
    sub_v = idx // 4

    els: List[str] = []
    if mode == "biochar_pores":
        # Porous graphitic honeycomb biochar chunk adsorbing water/nutrients & hosting soil microbes
        cx, cy = 64.0, 64.0
        els.append(polygon(regular_polygon_pts(cx, cy, 42.0, 6, rot_deg=-90.0 + sub_v * 11.0), fill=p["shade"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Honeycomb micropores inside biochar
        pore_r = 7.2 + sub_v * 0.4
        pore_centers = [(cx, cy)] + [
            (cx + 21.0 * math.cos(math.radians(k * 60.0 + sub_v * 8.0)), cy + 21.0 * math.sin(math.radians(k * 60.0 + sub_v * 8.0)))
            for k in range(6)
        ]
        for pi, (px, py) in enumerate(pore_centers):
            els.append(polygon(regular_polygon_pts(px, py, pore_r, 6, rot_deg=30.0 + sub_v * 8.0), fill=WHITE_LUMEN if pi % 2 == 0 else q["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Adsorbed nutrient/microbe spheres inside pores
        mics = [(px, py, 2.4) for pi, (px, py) in enumerate(pore_centers) if pi % 2 == 1]
        els.append(batched_circles_path(mics, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Adsorption arrows entering biochar surface
        els.extend(straight_arrow(17.0, 34.0, 28.0, 42.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(straight_arrow(111.0, 94.0, 100.0, 86.0, stroke=r["stroke"], sw=1.2, head_size=3.2))
    elif mode == "pyrolysis":
        # Biomass anoxic pyrolysis kiln converting crop residue -> stable biochar + syngas/bio-oil
        bed_h = 14.0 + sub_v * 2.2
        els.append(rect(36.0, 30.0, 56.0, 62.0, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Internal biomass feedstock & thermal pyrolysis waves
        els.append(rect(44.0, 86.0 - bed_h, 40.0, bed_h, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(wavy_line_d(46.0, 56.0 - sub_v * 1.2, 82.0, 56.0 - sub_v * 1.2, amp=2.3, cycles=2.5 + sub_v * 0.4), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(wavy_line_d(46.0, 44.0 - sub_v * 0.8, 82.0, 44.0 - sub_v * 0.8, amp=2.3, cycles=2.5 + sub_v * 0.4), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        # Biomass feed arrow (left), syngas vent (top), biochar discharge (bottom)
        els.extend(straight_arrow(17.0, 50.0, 35.0, 50.0, stroke=q["stroke"], sw=1.35, head_size=3.6))
        els.extend(straight_arrow(64.0, 30.0, 64.0, 17.0, stroke=r["stroke"], sw=1.3, head_size=3.4))
        els.extend(straight_arrow(64.0, 92.0, 64.0, 109.0, stroke=p["stroke"], sw=1.4, head_size=3.8))
    elif mode == "rock_weathering":
        # Enhanced silicate/basalt rock weathering on cropland: CO2 + H2O + CaSiO3 -> HCO3- leaching
        soil_y = 58.0 + sub_v * 1.6
        els.append(rect(16.5, soil_y, 95.0, 108.0 - soil_y, rx=3.0, fill=TISSUE_BG, stroke=p["stroke"], sw=1.25, role="contour"))
        # Crushed basalt mineral polygons scattered on soil surface
        for k, bx in enumerate((28.0, 52.0, 76.0, 98.0)):
            els.append(polygon(regular_polygon_pts(bx, soil_y - 2.0, 5.4 + (k % 2) * 1.0, 5 + (sub_v % 2), rot_deg=bx + sub_v * 17.0), fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Rainwater + atmospheric CO2 downward weathering vectors
        for rx in (36.0, 64.0, 92.0):
            els.extend(straight_arrow(rx, 20.0, rx, soil_y - 10.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
        # Bicarbonate (HCO3-) leaching down to deep groundwater/ocean carbon sink
        els.extend(straight_arrow(48.0, soil_y + 10.0, 48.0, 104.0, stroke=q["stroke"], sw=1.35, head_size=3.5))
        els.extend(straight_arrow(80.0, soil_y + 10.0, 80.0, 104.0, stroke=q["stroke"], sw=1.35, head_size=3.5))
        els.append(rect(22.0, 96.0, 84.0, 10.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    else:
        # Microbial electrosynthesis / autotrophic carbon-capture cycle (CO2 + e- -> formate/acetate/PHA)
        els.append(rect(22.0, 24.0, 84.0, 80.0, rx=7.0, fill=q["tint"], stroke=q["stroke"], sw=1.5, role="contour"))
        # Cathode & anode electrodes
        els.append(rect(30.0, 32.0, 10.0, 64.0, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(88.0, 32.0, 10.0, 64.0, rx=2.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        # Proton-exchange membrane divider
        els.append(line(64.0, 26.0, 64.0, 102.0, stroke=q["stroke"], sw=1.2, role="detail", dash="3 2"))
        # Electroactive microbial biofilm cells on cathode
        n_b = 4 + (sub_v % 4)
        biof = [(44.0 + (k % 2) * 1.6, 38.0 + k * (52.0 / max(1, n_b - 1)), 2.8 + sub_v * 0.12) for k in range(n_b)]
        els.append(batched_circles_path(biof, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # CO2 input & organic product output arrows
        els.extend(straight_arrow(50.0, 17.0, 50.0, 34.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
        els.extend(straight_arrow(50.0, 94.0, 50.0, 110.0, stroke=r["stroke"], sw=1.3, head_size=3.4))
    return els


def render_38_crop_canopy_phenotyping(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """High-throughput field phenotyping: UAV/gantry NDVI scan, eddy-covariance flux tower & rhizotron."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("uav_ndvi", "flux_tower", "rhizotron", "pam_fluor")[idx % 4])
    sub_v = idx // 4

    els: List[str] = []
    if mode == "flux_tower":
        # Eddy-covariance meteorological CO2/H2O flux tower rising over vegetated canopy
        els.append(rect(16.5, 92.0, 95.0, 16.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Canopy crowns along ground
        crowns = [(26.0 + k * 15.0, 90.0 - (k % 2) * (sub_v * 0.6), 6.2 + sub_v * 0.25) for k in range(6)]
        els.append(batched_circles_path(crowns, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Lattice tower mast
        top_t = 20.0 + sub_v * 2.2
        els.append(path(f"M 56 92 L 62 {fmt(top_t)} L 66 {fmt(top_t)} L 72 92 M 58 72 L 70 72 M 60 52 L 68 52 M 61 36 L 67 36", fill="none", stroke=q["stroke"], sw=1.3, role="contour"))
        # Sonic anemometer & IRGA sensor boom at tower top
        els.append(line(44.0, top_t + 4.0, 84.0, top_t + 4.0, stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(circle(44.0, top_t + 4.0, 3.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(rect(80.0, top_t, 8.0, 8.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        # Turbulent atmospheric eddy swirls (NEE carbon uptake & evapotranspiration)
        els.extend(curved_arrow(24.0, 56.0, 38.0, 38.0, 50.0, 56.0, stroke=q["stroke"], sw=1.2, head_size=3.2))
        els.extend(curved_arrow(78.0, 62.0, 92.0, 44.0, 104.0, 62.0, stroke=r["stroke"], sw=1.2, dash="3 2", head_size=3.2))
    elif mode == "rhizotron":
        # Transparent minirhizotron / rhizobox root architecture imaging platform
        els.append(rect(24.0, 38.0, 80.0, 70.0, rx=4.0, fill=TISSUE_BG, stroke=q["stroke"], sw=1.45, role="contour"))
        # Calibration grid lines inside rhizotron window
        els.append(path("M 44 38 L 44 108 M 64 38 L 64 108 M 84 38 L 84 108 M 24 62 L 104 62 M 24 86 L 104 86", fill="none", stroke=q["base"], sw=0.85, role="detail", dash="2 2"))
        # Shoot emerging from top slot + stem collar & imaging fiducial targets
        els.append(line(64.0, 22.0, 64.0, 38.0, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(oval_leaf_d(54.0, 28.0, 15.0 + sub_v * 0.8, 7.5, -30.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path(oval_leaf_d(74.0, 28.0, 15.0 + sub_v * 0.8, 7.5, 30.0), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Imaged root system architecture (RSA) skeleton + key branching landmark nodes
        spread_r = 14.0 + sub_v * 2.5
        rsa = f"M 64 38 L 64 102 M 64 48 L {fmt(64 - spread_r)} 66 L {fmt(cl(64 - spread_r * 1.4))} 82 M 64 54 L {fmt(64 + spread_r)} 72 L {fmt(cl(64 + spread_r * 1.4))} 90 M 64 70 L {fmt(64 - spread_r * 0.8)} 92 M 64 76 L {fmt(64 + spread_r * 0.8)} 98"
        els.append(path(rsa, fill="none", stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(circle(30.0, 44.0, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(98.0, 44.0, 2.2, fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(circle(64.0, 102.0, 2.3, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == "pam_fluor":
        # PAM chlorophyll fluorescence Kautsky induction curve (Fo -> Fm -> Fp -> Fs, Fv/Fm)
        els.extend(axes_frame(20.0, 100.0, 108.0, 22.0, stroke=q["stroke"], ticks=4))
        fm_y = 24.0 + sub_v * 3.8
        fs_y = 78.0 + sub_v * 2.0
        els.append(line(20.0, fm_y, 108.0, fm_y, stroke=r["base"], sw=0.9, role="detail", dash="3 2"))
        els.append(line(20.0, fs_y, 108.0, fs_y, stroke=p["base"], sw=0.9, role="detail", dash="2 3"))
        kautsky = [(22.0, 92.0), (28.0, 92.0), (34.0, fm_y), (42.0, fm_y + 20.0), (54.0, fm_y + 28.0), (68.0, fs_y - 8.0), (84.0, fs_y), (104.0, fs_y + 2.0)]
        els.append(path(pts_to_d(kautsky), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Saturating flash pulse peak marker Fm' + Fv vertical span arrow
        els.append(polyline([(74.0, fs_y - 4.0), (77.0, fm_y + 12.0), (80.0, fs_y - 2.0)], stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(circle(34.0, fm_y, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(circle(28.0, 92.0, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(77.0, fm_y + 12.0, 2.5, fill=r["tint"], stroke=r["stroke"], sw=0.9, role="detail"))
    else:
        # UAV multispectral drone scanning crop canopy rows with NDVI reflectance cone
        drone_y = 22.0 + sub_v * 2.2
        els.append(line(40.0, drone_y + 4.0, 88.0, drone_y + 4.0, stroke=q["stroke"], sw=1.55, role="contour"))
        els.append(rect(55.0, drone_y, 18.0, 9.0, rx=3.0, fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(line(34.0, drone_y, 46.0, drone_y, stroke=q["stroke"], sw=1.3, role="detail"))
        els.append(line(82.0, drone_y, 94.0, drone_y, stroke=q["stroke"], sw=1.3, role="detail"))
        # Multispectral sensor swath cone
        els.append(polygon([(64.0, drone_y + 9.0), (24.0 + sub_v * 1.5, 86.0), (104.0 - sub_v * 1.5, 86.0)], fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail"))
        # Crop canopy plots below (healthy vs stressed color-coded plots)
        for k in range(4):
            px = 22.0 + k * 22.0
            c_pal = r if k == (sub_v % 4) else p
            els.append(rect(px, 86.0, 18.0, 18.0, rx=3.0, fill=c_pal["base"], stroke=c_pal["stroke"], sw=1.2, role="contour"))
    return els


def render_39_agroforestry_intercropping(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Regenerative agroforestry: overstory tree + understory crop + legume intercrop & push-pull."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    mode = prm.get("mode", ("alley_crop", "root_niche", "push_pull", "hedgerow")[idx % 4])
    sub_v = idx // 4

    els: List[str] = []
    soil_y = 70.0 + sub_v * 1.4
    els.append(rect(16.5, soil_y, 95.0, 109.0 - soil_y, rx=3.0, fill=TISSUE_BG, stroke=r["stroke"], sw=1.2, role="contour"))

    if mode == "root_niche":
        # Complementary root niche partitioning: deep tree taproot + mid cereal + shallow legume nodules
        # Tree trunk & crown (left)
        els.append(rect(28.0, 40.0, 6.0, soil_y - 40.0, fill=r["shade"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(circle(31.0, 32.0, 11.5 + sub_v * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(f"M 31 {fmt(soil_y)} L 31 106 M 31 {fmt(soil_y + 16)} L 22 104 M 31 {fmt(soil_y + 18)} L 44 105", fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        # Cereal intercrop (center)
        els.append(line(64.0, soil_y, 64.0, 44.0 - sub_v * 1.2, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(oval_leaf_d(56.0, 56.0, 14.0, 6.0, -30.0), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(path(oval_leaf_d(72.0, 56.0, 14.0, 6.0, 30.0), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(path(f"M 64 {fmt(soil_y)} L 54 92 M 64 {fmt(soil_y)} L 64 94 M 64 {fmt(soil_y)} L 74 92", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Legume cover crop with N-fixing nodules (right)
        els.append(ellipse(94.0, soil_y - 8.0, 11.0, 7.0, fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
        nods = [(88.0, soil_y + 8.0, 2.2), (94.0, soil_y + 10.0, 2.4), (100.0, soil_y + 7.0, 2.2)]
        els.append(batched_circles_path(nods, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Hydraulic lift upward water arrow from deep tree roots to shallow crop roots
        els.extend(curved_arrow(36.0, 96.0, 48.0, 88.0, 58.0, 84.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
    elif mode == "push_pull":
        # Push-pull semiochemical intercropping: repellent Desmodium pushes pests out to border Napier grass trap
        # Central maize crop + Desmodium ground cover
        for cx in (50.0, 78.0):
            els.append(line(cx, soil_y, cx, 34.0 + sub_v * 1.4, stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(path(oval_leaf_d(cx - 7.0, 52.0, 14.0, 6.5, -28.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(path(oval_leaf_d(cx + 7.0, 46.0, 14.0, 6.5, 28.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Repellent legume groundcover in center
        els.append(ellipse(64.0, soil_y - 4.0, 14.0, 5.0, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        # Border trap grass clumps left & right
        for tx in (24.0, 104.0):
            els.append(path(f"M {fmt(tx)} {fmt(soil_y)} L {fmt(tx - 5)} 44 M {fmt(tx)} {fmt(soil_y)} L {fmt(tx)} 40 M {fmt(tx)} {fmt(soil_y)} L {fmt(tx + 5)} 44", fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
        # Volatile push arrows outward toward trap borders
        els.extend(curved_arrow(58.0, 32.0, 42.0, 22.0, 26.0, 36.0, stroke=r["stroke"], sw=1.25, dash="3 2", head_size=3.4))
        els.extend(curved_arrow(70.0, 32.0, 86.0, 22.0, 102.0, 36.0, stroke=r["stroke"], sw=1.25, dash="3 2", head_size=3.4))
    else:
        # Stratified alley-cropping / windbreak hedgerow agroforestry
        # Overstory shade/windbreak trees flanking understory crop rows
        crown_r = 11.2 + (sub_v % 4) * 0.65 + (0.45 if mode == "hedgerow" else 0.0)
        for tx in (30.5, 97.5):
            els.append(rect(tx - 3.0, 42.0, 6.0, soil_y - 42.0, fill=r["shade"], stroke=r["stroke"], sw=1.2, role="contour"))
            els.append(circle(tx, 34.0, crown_r, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path(f"M {fmt(tx)} {fmt(soil_y)} L {fmt(tx)} 102 M {fmt(tx)} {fmt(soil_y + 12)} L {fmt(tx - 8)} 98 M {fmt(tx)} {fmt(soil_y + 12)} L {fmt(tx + 8)} 98", fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
        # Understory crop rows in sunlit alley
        crop_xs = (50.0, 64.0, 78.0) if mode == "alley_crop" else (48.0, 59.0, 69.0, 80.0)
        for cx in crop_xs:
            els.append(line(cx, soil_y, cx, 54.0 - sub_v * 0.8, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, 51.0 - sub_v * 0.8, 4.6, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
        # Windbreak microclimate deflection arc over canopy
        els.extend(curved_arrow(17.0, 28.0, 46.0, 16.0, 86.0, 22.0, stroke=q["stroke"], sw=1.2, dash="3 2", head_size=3.4))
    return els


def render_40_coastal_blue_carbon_wetland(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Blue carbon & wetland sinks: mangrove prop roots, seagrass meadow, peatland bog & kelp forest."""
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    eco = prm.get("eco", ("mangrove", "seagrass", "peatland", "kelp")[idx % 4])
    sub_v = idx // 4

    els: List[str] = []
    if eco == "mangrove":
        # Coastal mangrove canopy, arching aerial prop roots, tidal water & anoxic carbon-rich mud
        tide_y = 58.0 + sub_v * 1.8
        els.append(rect(16.5, tide_y, 95.0, 84.0 - tide_y, fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(rect(16.5, 84.0, 95.0, 25.0, rx=2.5, fill=r["shade"], stroke=r["stroke"], sw=1.25, role="contour"))
        # Mangrove crown & trunk
        els.append(rect(60.0, 38.0, 8.0, 22.0, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(64.0, 30.0, 25.0 + sub_v * 1.5, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Arching stilt/prop roots trapping tidal organic sediment
        props = [
            "M 60 54 Q 36 60 28 92",
            "M 61 56 Q 46 66 44 94",
            "M 67 56 Q 82 66 84 94",
            "M 68 54 Q 92 60 100 92",
            "M 64 58 L 64 96",
        ]
        els.append(path(" ".join(props), fill="none", stroke=r["stroke"], sw=1.45, role="contour"))
        # CO2 drawdown & benthic carbon burial nodules
        els.extend(straight_arrow(24.0, 18.0, 24.0, 42.0, stroke=q["stroke"], sw=1.3, head_size=3.4))
        cdts = [(34.0 + k * 14.0, 95.0 + ((k + sub_v) % 2) * 4.5, 2.5) for k in range(5)]
        els.append(batched_circles_path(cdts, fill=TISSUE_BG, stroke=r["stroke"], sw=0.85, role="detail"))
    elif eco == "seagrass":
        # Submerged seagrass meadow, rhizome mat & deep marine blue-carbon sediment strata
        sed_y = 74.0 + sub_v * 1.6
        els.append(rect(16.5, 22.0, 95.0, sed_y - 22.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(rect(16.5, sed_y, 95.0, 109.0 - sed_y, rx=2.5, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        # Wavy surface water line
        els.append(path(wavy_line_d(18.0, 26.0, 110.0, 26.0, amp=1.8, cycles=3.5 + sub_v * 0.4), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
        # Undulating ribbon seagrass blades anchored on horizontal rhizome
        els.append(line(22.0, sed_y + 4.0, 106.0, sed_y + 4.0, stroke=p["stroke"], sw=1.55, role="contour"))
        for kx in (28.0, 42.0, 56.0, 70.0, 84.0, 98.0):
            els.append(path(f"M {fmt(kx)} {fmt(sed_y + 4)} Q {fmt(kx - 5)} {fmt(sed_y - 20)} {fmt(kx + 3)} {fmt(36 + sub_v * 2)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(line(kx, sed_y + 4.0, kx + 2.0, cl(sed_y + 18.0), stroke=r["stroke"], sw=1.0, role="detail"))
        els.extend(straight_arrow(102.0, 32.0, 102.0, sed_y - 4.0, stroke=q["stroke"], sw=1.25, head_size=3.2))
    elif eco == "peatland":
        # Raised Sphagnum peatland bog dome: aerobic acrotelm top + deep waterlogged anoxic catotelm peat
        wt_y = 64.0 + sub_v * 2.2
        dome_peak = 32.0 + sub_v * 1.4
        els.append(path(f"M 17 108 L 17 58 Q 64 {fmt(dome_peak)} 111 58 L 111 108 Z", fill=r["shade"], stroke=r["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 17 58 Q 64 {fmt(dome_peak)} 111 58 L 111 {fmt(wt_y)} Q 64 {fmt(wt_y - 20)} 17 {fmt(wt_y)} Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Water table line separating oxic acrotelm from anoxic carbon-locking catotelm
        els.append(line(18.0, wt_y, 110.0, wt_y, stroke=q["stroke"], sw=1.3, role="detail", dash="4 2"))
        # Peat strata & trapped organic carbon pockets
        strata = [(30.0 + k * 17.0, wt_y + 14.0 + (k % 2) * 10.0, 3.0) for k in range(5)]
        els.append(batched_circles_path(strata, fill=TISSUE_BG, stroke=r["stroke"], sw=0.9, role="detail"))
        # Net CO2 uptake into bog moss dome
        els.extend(straight_arrow(44.0, 18.0, 44.0, 42.0, stroke=q["stroke"], sw=1.35, head_size=3.4))
        els.extend(straight_arrow(84.0, 18.0, 84.0, 42.0, stroke=q["stroke"], sw=1.35, head_size=3.4))
    else:
        # Giant kelp forest macroalgae (holdfast, stipe, pneumatocysts, fronds) exporting deep-ocean carbon
        els.append(rect(16.5, 18.0, 95.0, 76.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(rect(16.5, 94.0, 95.0, 15.0, rx=2.5, fill=TISSUE_BG, stroke=r["stroke"], sw=1.2, role="contour"))
        # Two rising kelp stipes anchored by rocky holdfasts
        pneumas: List[Tuple[float, float, float]] = []
        sway = -6.0 + sub_v * 2.2
        for kx in (42.0, 78.0):
            els.append(path(f"M {fmt(kx - 7)} 96 L {fmt(kx)} 88 L {fmt(kx + 7)} 96 Z", fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
            els.append(path(f"M {fmt(kx)} 90 Q {fmt(kx + sway)} 58 {fmt(kx - sway * 0.6)} 24", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
            for k in range(3):
                by = 76.0 - k * 20.0
                pneumas.append((kx + (2.5 if k % 2 == 0 else -3.0), by, 2.2))
                els.append(path(oval_leaf_d(kx + (11.0 if k % 2 == 0 else -11.0), by - 4.0, 15.0 + sub_v * 0.6, 5.5, -20.0 if k % 2 == 0 else 20.0), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(batched_circles_path(pneumas, fill=r["tint"], stroke=r["stroke"], sw=0.85, role="detail"))
        # Deep-sea particulate organic carbon (POC) export arrow
        els.extend(straight_arrow(102.0, 42.0, 102.0, 92.0, stroke=p["stroke"], sw=1.35, head_size=3.6))
    return els


# ===========================================================================
# CURATED 1,000-ICON SPECIFICATION CATALOG (40 Archetypes x 25 Icons)
# Format: (slug, title, category, palette, tags, ontology, prm)
# ===========================================================================

SPECS_PART1: List[Tuple[Callable[[str, int, Dict[str, Any]], List[str]], List[Tuple[str, str, str, str, List[str], List[str], Dict[str, Any]]]]] = [
    (render_01_c3_leaf_anatomy, [
        ("c3_sun_leaf_cross_section", "C3 Sun Leaf Palisade-Spongy Cross-Section", "animals-anatomy", "sage_teal", ["c3_leaf", "palisade", "spongy_mesophyll", "anatomy"], ["PO:0025034"], {"pal_rows": 2, "stoma_open": True}),
        ("c3_shade_leaf_thin_lamina", "C3 Shade-Adapted Thin Leaf Mesophyll", "animals-anatomy", "sage_teal", ["shade_leaf", "c3_photosynthesis", "thin_mesophyll"], ["PO:0025034"], {"pal_rows": 1, "n_pal": 6, "cuticle": 2.6}),
        ("c3_dorsiventral_mesophyll", "Dorsiventral Dicot Leaf Tissue Layers", "animals-anatomy", "sage_teal", ["dorsiventral", "dicot_leaf", "epidermis"], ["PO:0009025"], {"pal_rows": 1, "n_pal": 8}),
        ("c3_isobilateral_leaf_section", "Isobilateral Amphistomatic Leaf Section", "animals-anatomy", "sage_teal", ["isobilateral", "palisade", "leaf_anatomy"], ["PO:0025034"], {"iso": True, "pal_rows": 1}),
        ("c3_xerophyte_thick_cuticle", "Xerophytic Sclerophyll Thick-Cuticle Leaf", "animals-anatomy", "muted_ochre", ["xerophyte", "cuticle", "water_conservation"], ["PO:0000022"], {"cuticle": 5.2, "stoma_open": False}),
        ("c3_trichome_pubescent_leaf", "Pubescent Leaf Epidermis with Trichomes", "animals-anatomy", "sage_teal", ["trichome", "leaf_hair", "boundary_layer"], ["PO:0000282"], {"trichomes": True, "pal_rows": 2}),
        ("c3_mesophyll_co2_conductance", "Mesophyll CO2 Diffusion & Airspace Conductance", "signaling-arrows", "slate_blue", ["mesophyll_conductance", "co2_diffusion", "c3"], ["GO:0015979"], {"stoma_open": True, "vein_x": 74.0}),
        ("c3_substomatal_cavity_flux", "Substomatal Airspace Gas-Exchange Cavity", "signaling-arrows", "slate_blue", ["substomatal_cavity", "transpiration", "stomata"], ["PO:0005018"], {"stoma_open": True, "vein_x": 42.0}),
        ("c3_drought_closed_mesophyll", "Drought-Closed C3 Leaf Transpiration Arrest", "animals-anatomy", "terracotta", ["drought", "stomatal_closure", "c3_leaf"], ["PECO:0007404"], {"stoma_open": False, "pal_rows": 2}),
        ("c3_arabidopsis_rosette_leaf", "Arabidopsis Rosette Leaf Anatomical Section", "animals-anatomy", "sage_teal", ["arabidopsis", "model_plant", "leaf_section"], ["NCBITaxon:3702"], {"n_pal": 7, "pal_rows": 1}),
        ("c3_rice_flag_leaf_mesophyll", "C3 Rice Flag-Leaf Lobed Mesophyll Section", "animals-anatomy", "sage_teal", ["rice", "oryza", "flag_leaf", "c3_crop"], ["NCBITaxon:4530"], {"n_pal": 9, "pal_rows": 1}),
        ("c3_wheat_mesophyll_vein", "C3 Wheat Leaf Mesophyll & Minor Vascular Vein", "animals-anatomy", "muted_ochre", ["wheat", "triticum", "minor_vein", "c3"], ["NCBITaxon:4565"], {"vein_x": 58.0, "pal_rows": 2}),
        ("c3_soybean_palisade_layers", "Soybean Bifacial Double-Palisade Leaf", "animals-anatomy", "sage_teal", ["soybean", "legume_leaf", "palisade"], ["NCBITaxon:3847"], {"pal_rows": 2, "n_pal": 8}),
        ("c3_spinach_chlorenchyma", "Spinach Chloroplast-Rich Palisade Chlorenchyma", "animals-anatomy", "sage_teal", ["spinach", "chlorenchyma", "photosynthesis"], ["PO:0005426"], {"pal_rows": 2, "n_pal": 9}),
        ("c3_tobacco_spongy_porosity", "High-Porosity Spongy Mesophyll Tobacco Leaf", "animals-anatomy", "sage_teal", ["spongy_mesophyll", "porosity", "tobacco"], ["PO:0005647"], {"pal_rows": 1, "n_pal": 7}),
        ("c3_poplar_sunlit_canopy", "Poplar Sunlit Canopy Leaf Palisade Packing", "animals-anatomy", "sage_teal", ["poplar", "populus", "canopy_leaf"], ["NCBITaxon:3694"], {"pal_rows": 2, "trichomes": False}),
        ("c3_hydrophyte_aerenchyma_leaf", "Aquatic Hydrophyte Buoyant Spongy Leaf", "animals-anatomy", "slate_blue", ["hydrophyte", "aquatic_leaf", "air_spaces"], ["PO:0025034"], {"pal_rows": 1, "cuticle": 2.2}),
        ("c3_epicuticular_wax_bloom", "Glaucous Epicuticular Wax Barrier Leaf", "animals-anatomy", "slate_blue", ["epicuticular_wax", "cuticle", "uv_reflectance"], ["PO:0000022"], {"cuticle": 4.8, "trichomes": True}),
        ("c3_minor_vein_loading_zone", "C3 Leaf Minor-Vein Phloem Loading Zone", "animals-anatomy", "dusty_plum", ["minor_vein", "phloem_loading", "vascular"], ["PO:0025413"], {"vein_x": 64.0, "pal_rows": 1}),
        ("c3_leaf_internal_light_grad", "Intra-Leaf Palisade Light-Channeling Gradient", "signaling-arrows", "muted_ochre", ["light_gradient", "palisade_channeling", "optics"], ["GO:0015979"], {"pal_rows": 2, "n_pal": 7}),
        ("c3_ozone_mesophyll_injury", "Tropospheric Ozone Mesophyll Cell Stress", "animals-anatomy", "terracotta", ["ozone_stress", "ros", "mesophyll_injury"], ["PECO:0007339"], {"stoma_open": True, "n_pal": 6}),
        ("c3_high_co2_acclimation", "Elevated-CO2 Acclimated Thickened C3 Leaf", "animals-anatomy", "sage_teal", ["elevated_co2", "climate_bio", "leaf_thickness"], ["PECO:0007152"], {"pal_rows": 2, "stoma_open": False}),
        ("c3_glandular_trichome_defense", "Glandular Trichome Terpene-Defended Leaf", "animals-anatomy", "dusty_plum", ["glandular_trichome", "herbivory_defense", "leaf"], ["PO:0004509"], {"trichomes": True, "pal_rows": 1}),
        ("c3_hypostomatic_lower_pore", "Hypostomatic Abaxial-Pore Dicot Leaf", "animals-anatomy", "sage_teal", ["hypostomatic", "abaxial", "stomata"], ["PO:0002000"], {"stoma_open": True, "vein_x": 52.0}),
        ("c3_eucalyptus_vertical_iso", "Vertically Oriented Isobilateral Canopy Leaf", "animals-anatomy", "muted_ochre", ["isobilateral", "eucalyptus", "high_irradiance"], ["PO:0025034"], {"iso": True, "cuticle": 4.5}),
    ]),
    (render_02_c4_kranz_anatomy, [
        ("c4_kranz_canonical_wreath", "Canonical C4 Kranz Bundle-Sheath Wreath", "animals-anatomy", "sage_teal", ["c4_photosynthesis", "kranz_anatomy", "bundle_sheath"], ["PO:0006023"], {"n_bs": 8, "n_mes": 12, "centrifugal": True}),
        ("c4_nadp_me_maize_kranz", "Maize NADP-ME Centrifugal Kranz Anatomy", "animals-anatomy", "sage_teal", ["maize", "nadp_me", "centrifugal_chloroplasts"], ["NCBITaxon:4577"], {"n_bs": 8, "centrifugal": True, "suberin": True}),
        ("c4_nad_me_millet_kranz", "Millet NAD-ME Centripetal Kranz Anatomy", "animals-anatomy", "muted_ochre", ["nad_me", "centripetal", "bundle_sheath"], ["PO:0006023"], {"n_bs": 7, "centrifugal": False, "suberin": False}),
        ("c4_pepck_subtype_kranz", "PEP-CK Subtype C4 Kranz Vascular Ring", "animals-anatomy", "slate_blue", ["pep_ck", "c4_subtype", "kranz"], ["GO:0009760"], {"n_bs": 9, "centrifugal": True, "suberin": True}),
        ("c4_suberin_co2_barrier", "Suberized Bundle-Sheath CO2 Leakage Barrier", "receptors-membranes", "terracotta", ["suberin_lamella", "co2_leakage", "bundle_sheath"], ["PO:0006023"], {"suberin": True, "n_bs": 8}),
        ("c4_sorghum_dense_veins", "Sorghum High-Density Twin-Vein Kranz Pair", "animals-anatomy", "sage_teal", ["sorghum", "vein_density", "kranz_anatomy"], ["NCBITaxon:4558"], {"twin": True, "n_bs": 6}),
        ("c4_sugarcane_kranz_bundle", "Sugarcane Saccharum Kranz Vascular Unit", "animals-anatomy", "sage_teal", ["sugarcane", "c4_crop", "kranz"], ["NCBITaxon:4547"], {"n_bs": 9, "n_mes": 13, "suberin": True}),
        ("c4_amaranth_dicot_kranz", "Atriplicoid Dicot C4 Kranz Leaf Ring", "animals-anatomy", "dusty_plum", ["dicot_c4", "amaranthaceae", "kranz"], ["PO:0006023"], {"n_bs": 6, "centrifugal": False}),
        ("c4_malate_mesophyll_shuttle", "Mesophyll-to-Bundle-Sheath Malate Shuttle", "signaling-arrows", "terracotta", ["malate_shuttle", "pepc", "c4_cycle"], ["GO:0009760"], {"n_bs": 8, "centrifugal": True}),
        ("c4_aspartate_aminotransfer", "C4 Aspartate Transamination Bundle Shuttle", "signaling-arrows", "slate_blue", ["aspartate", "nad_me", "c4_shuttle"], ["GO:0009760"], {"n_bs": 7, "centrifugal": False}),
        ("c4_proto_kranz_intermediate", "C3-C4 Proto-Kranz Evolutionary Intermediate", "animals-anatomy", "muted_ochre", ["c3_c4_intermediate", "proto_kranz", "glycine_shuttle"], ["PO:0006023"], {"n_bs": 6, "suberin": False}),
        ("c4_rice_engineering_target", "Engineered C4-Rice High-Vein-Density Leaf", "animals-anatomy", "sage_teal", ["c4_rice", "synthetic_biology", "vein_spacing"], ["NCBITaxon:4530"], {"twin": True, "n_bs": 7}),
        ("c4_setaria_viridis_kranz", "Setaria viridis Model C4 Panicoid Kranz", "animals-anatomy", "sage_teal", ["setaria", "model_c4", "kranz_anatomy"], ["NCBITaxon:4556"], {"n_bs": 8, "n_mes": 11}),
        ("c4_miscanthus_cold_c4", "Cold-Tolerant Miscanthus C4 Kranz Bundle", "animals-anatomy", "slate_blue", ["miscanthus", "bioenergy", "c4_grass"], ["PO:0006023"], {"n_bs": 9, "suberin": True}),
        ("c4_switchgrass_kranz_unit", "Switchgrass Panicum C4 Biomass Kranz Unit", "animals-anatomy", "muted_ochre", ["switchgrass", "biofuel_crop", "kranz"], ["PO:0006023"], {"n_bs": 7, "n_mes": 12}),
        ("c4_plasmodesmata_rich_bs", "Plasmodesmata-Rich Mesophyll-BS Interface", "receptors-membranes", "dusty_plum", ["plasmodesmata", "c4_diffusion", "bundle_sheath"], ["GO:0009506"], {"n_bs": 8, "suberin": True}),
        ("c4_mestome_sheath_double", "Double-Sheath Mestome & Kranz Grass Bundle", "animals-anatomy", "lab_graphite", ["mestome_sheath", "poaceae", "vascular_bundle"], ["PO:0006023"], {"n_bs": 10, "suberin": True}),
        ("c4_single_cell_bienertia", "Dimorphic-Chloroplast C4 Chlorenchyma Ring", "organelles", "sage_teal", ["dimorphic_chloroplast", "c4_ccm", "chenopod"], ["GO:0009760"], {"n_bs": 6, "centrifugal": False}),
        ("c4_high_water_use_eff", "High Water-Use-Efficiency C4 Vascular Ring", "signaling-arrows", "slate_blue", ["wue", "c4_photosynthesis", "drought_adaptation"], ["TO:0001010"], {"n_bs": 8, "n_mes": 10}),
        ("c4_nitrogen_use_efficiency", "High Nitrogen-Use-Efficiency Low-RuBisCO Kranz", "animals-anatomy", "sage_teal", ["nue", "rubisco_efficiency", "c4_agronomy"], ["GO:0009760"], {"n_bs": 7, "centrifugal": True}),
        ("c4_interveinal_distance_2c", "Two-Cell Interveinal Distance Twin Kranz", "animals-anatomy", "terracotta", ["interveinal_distance", "kranz_spacing", "c4"], ["PO:0006023"], {"twin": True, "n_bs": 8}),
        ("c4_sedge_fimbristyloid", "Cyperaceae Sedge Fimbristyloid Kranz Ring", "animals-anatomy", "muted_ochre", ["cyperaceae", "sedge", "kranz_anatomy"], ["PO:0006023"], {"n_bs": 9, "centrifugal": False}),
        ("c4_bundle_sheath_starch", "Bundle-Sheath Chloroplast Starch Accumulation", "organelles", "muted_ochre", ["starch", "bundle_sheath", "c4_chloroplast"], ["GO:0005982"], {"n_bs": 8, "centrifugal": True}),
        ("c4_pyruvate_return_flux", "Pyruvate-Pi Dikinase Regeneration Return Flux", "signaling-arrows", "dusty_plum", ["ppdk", "pyruvate_return", "c4_cycle"], ["GO:0009760"], {"n_bs": 7, "n_mes": 14}),
        ("c4_savanna_grass_kranz", "Tropical Savanna C4 Grass Kranz Anatomy", "animals-anatomy", "sage_teal", ["savanna", "c4_grassland", "climate_bio"], ["ENVO:00000106"], {"n_bs": 8, "n_mes": 12}),
    ]),
    (render_03_cam_succulent_leaf, [
        ("cam_phase1_nocturnal_co2", "CAM Phase I Nocturnal CO2 Uptake & Malate Storage", "signaling-arrows", "slate_blue", ["cam_photosynthesis", "nocturnal", "malate_vacuole"], ["GO:0009762"], {"phase": 0, "vac": 0.78}),
        ("cam_phase2_dawn_transition", "CAM Phase II Dawn Stomatal Opening Transition", "signaling-arrows", "muted_ochre", ["cam_phase2", "dawn", "pepc_rubisco"], ["GO:0009762"], {"phase": 1, "vac": 0.72}),
        ("cam_phase3_diurnal_closed", "CAM Phase III Diurnal Closed-Stoma Decarboxylation", "signaling-arrows", "terracotta", ["cam_phase3", "diurnal", "decarboxylation"], ["GO:0009762"], {"phase": 2, "vac": 0.52}),
        ("cam_phase4_dusk_reopen", "CAM Phase IV Late-Afternoon Stomatal Reopening", "signaling-arrows", "dusty_plum", ["cam_phase4", "dusk", "direct_c3_fixation"], ["GO:0009762"], {"phase": 3, "vac": 0.56}),
        ("cam_agave_succulent_section", "Agave Succulent Leaf Thick Water-Storage Tissue", "animals-anatomy", "sage_teal", ["agave", "succulent", "cam_crop"], ["NCBITaxon:39509"], {"phase": 0, "n_cells": 5, "crypt": 8.5}),
        ("cam_opuntia_cladode_section", "Opuntia Cactus Cladode Succulent Chlorenchyma", "animals-anatomy", "sage_teal", ["opuntia", "cactus", "cladode", "cam"], ["PO:0025034"], {"phase": 2, "n_cells": 6, "crypt": 9.5}),
        ("cam_pineapple_bromeliad", "Ananas Pineapple Bromeliad CAM Leaf Anatomy", "animals-anatomy", "muted_ochre", ["pineapple", "bromeliad", "cam_agriculture"], ["NCBITaxon:4615"], {"phase": 0, "n_cells": 4}),
        ("cam_kalanchoe_model_leaf", "Kalanchoe fedtschenkoi Model CAM Mesophyll", "animals-anatomy", "sage_teal", ["kalanchoe", "model_cam", "vacuole"], ["PO:0025034"], {"phase": 1, "n_cells": 5}),
        ("cam_facultative_mesembryanth", "Facultative C3-to-CAM Salinity-Induced Leaf", "animals-anatomy", "terracotta", ["facultative_cam", "ice_plant", "salinity"], ["GO:0009762"], {"phase": 2, "n_cells": 4}),
        ("cam_sunken_stomatal_crypt", "Deep Sunken Stomatal Crypt Xeromorphic CAM Leaf", "animals-anatomy", "lab_graphite", ["stomatal_crypt", "boundary_layer", "xeromorphy"], ["PO:0002000"], {"phase": 2, "crypt": 10.0}),
        ("cam_malic_acid_vacuole_pump", "Tonoplast V-ATPase Malic Acid Vacuolar Pump", "organelles", "slate_blue", ["tonoplast", "malic_acid", "vacuolar_acidification"], ["GO:0009762"], {"phase": 0, "vac": 0.80}),
        ("cam_aloe_hydrenchyma_layer", "Aloe Succulent Hydrenchyma Water-Reserve Leaf", "animals-anatomy", "sage_teal", ["aloe", "hydrenchyma", "succulence"], ["PO:0025034"], {"phase": 2, "vac": 0.74}),
        ("cam_vanilla_orchid_epiphyte", "Epiphytic Orchid CAM Velamen-Adapted Leaf", "animals-anatomy", "dusty_plum", ["orchid", "epiphyte", "cam_photosynthesis"], ["GO:0009762"], {"phase": 0, "n_cells": 4}),
        ("cam_idling_extreme_drought", "CAM-Idling Closed-Stoma Respiratory CO2 Recycling", "signaling-arrows", "terracotta", ["cam_idling", "drought_survival", "respiration"], ["PECO:0007404"], {"phase": 2, "n_cells": 5}),
        ("cam_aquatic_isoetes_leaf", "Aquatic Isoetes Underwater CAM Carbon Capture", "animals-anatomy", "slate_blue", ["isoetes", "aquatic_cam", "nocturnal_co2"], ["GO:0009762"], {"phase": 0, "crypt": 5.0}),
        ("cam_epicuticular_wax_shield", "Thick Cuticular Wax Reflectance CAM Epidermis", "animals-anatomy", "muted_ochre", ["cuticular_wax", "desert_plant", "cam"], ["PO:0000022"], {"phase": 2, "n_cells": 6}),
        ("cam_circadian_pepc_clock", "Circadian-Gated PEPC Kinase Nocturnal Cycle", "signaling-arrows", "dusty_plum", ["circadian_clock", "pepc_kinase", "cam"], ["GO:0007623"], {"phase": 3, "n_cells": 5}),
        ("cam_malate_export_diurnal", "Diurnal Vacuolar Malate Efflux & Decarboxylation", "signaling-arrows", "terracotta", ["malate_efflux", "nadp_me", "cam_day"], ["GO:0009762"], {"phase": 1, "vac": 0.60}),
        ("cam_starch_nocturnal_pep", "Nocturnal Starch Degradation to PEP Backbone", "organelles", "muted_ochre", ["starch_degradation", "pep", "cam_metabolism"], ["GO:0005983"], {"phase": 0, "n_cells": 6}),
        ("cam_arid_bioenergy_crop", "Arid-Land CAM Bioenergy Biomass Leaf", "animals-anatomy", "sage_teal", ["arid_agriculture", "bioenergy", "cam_crop"], ["AGRO:00000325"], {"phase": 3, "vac": 0.70}),
        ("cam_high_wue_desert_succ", "Ultra-High Water-Use-Efficiency Desert CAM Leaf", "animals-anatomy", "slate_blue", ["wue", "desert_ecology", "succulent"], ["TO:0001010"], {"phase": 2, "crypt": 9.0}),
        ("cam_crassula_ovata_leaf", "Crassula Succulent Thickened Mesophyll Section", "animals-anatomy", "sage_teal", ["crassulaceae", "crassula", "cam"], ["GO:0009762"], {"phase": 0, "n_cells": 5}),
        ("cam_sedum_drought_plastic", "Sedum Drought-Inducible Weak-CAM Leaf", "animals-anatomy", "muted_ochre", ["sedum", "weak_cam", "plasticity"], ["GO:0009762"], {"phase": 1, "n_cells": 6}),
        ("cam_engineering_c3_transfer", "Engineered CAM-in-C3 Drought-Resilient Crop Leaf", "animals-anatomy", "dusty_plum", ["cam_engineering", "synthetic_biology", "drought"], ["GO:0009762"], {"phase": 3, "n_cells": 4}),
        ("cam_diel_titratable_acid", "Diel Titratable Acidity Oscillation Chlorenchyma", "signaling-arrows", "terracotta", ["titratable_acidity", "diel_cycle", "cam"], ["GO:0009762"], {"phase": 0, "vac": 0.82}),
    ]),
    (render_04_leaf_venation_architecture, [
        ("venation_pinnate_dicot", "Pinnate Reticulate Dicot Leaf Venation", "animals-anatomy", "sage_teal", ["pinnate", "reticulate", "leaf_venation"], ["PO:0025034"], {"mode": "pinnate", "n_veins": 6}),
        ("venation_palmate_maple", "Palmate Actinodromous 5-Lobe Leaf Venation", "animals-anatomy", "terracotta", ["palmate", "actinodromous", "leaf_venation"], ["PO:0025034"], {"mode": "palmate"}),
        ("venation_parallel_monocot", "Parallel Striate Monocot Grass Blade Venation", "animals-anatomy", "sage_teal", ["parallel_venation", "monocot", "commissural_veins"], ["PO:0025034"], {"mode": "parallel"}),
        ("venation_dichotomous_ginkgo", "Dichotomous Open-Forking Ginkgo Fan Venation", "animals-anatomy", "muted_ochre", ["dichotomous", "ginkgo", "primitive_venation"], ["NCBITaxon:3311"], {"mode": "dichotomous"}),
        ("venation_lobed_oak_quercus", "Pinnatifid Deeply Lobed Oak Leaf Venation", "animals-anatomy", "sage_teal", ["lobed_leaf", "quercus", "venation"], ["PO:0025034"], {"mode": "lobed"}),
        ("venation_serrate_margin", "Serrate-Margin Pinnate Hydraulic Leaf Blade", "animals-anatomy", "sage_teal", ["serrate_margin", "hydathode", "leaf_tooth"], ["PO:0020128"], {"mode": "pinnate", "serrate": True, "n_veins": 7}),
        ("venation_palmate_7lobe", "Seven-Lobe Palmate Vitaceae Canopy Leaf", "animals-anatomy", "dusty_plum", ["palmate", "seven_lobe", "vitaceae"], ["PO:0025034"], {"mode": "palmate"}),
        ("venation_maize_transverse", "Maize Parallel Longitudinal & Cross-Vein Blade", "animals-anatomy", "muted_ochre", ["maize", "parallel_veins", "hydraulic_redundancy"], ["NCBITaxon:4577"], {"mode": "parallel"}),
        ("venation_fern_dichotomous", "Fern Frond Pinna Dichotomous Vein Forking", "animals-anatomy", "sage_teal", ["fern", "dichotomous", "pteridophyte"], ["PO:0025034"], {"mode": "dichotomous"}),
        ("venation_arabidopsis_lobed", "Rosette Margin-Serrated Lobed Model Leaf", "animals-anatomy", "sage_teal", ["arabidopsis", "leaf_morphogenesis", "lobes"], ["NCBITaxon:3702"], {"mode": "lobed"}),
        ("venation_brochidodromous", "Brochidodromous Looping Secondary Vein Network", "animals-anatomy", "slate_blue", ["brochidodromous", "vein_loops", "damage_tolerance"], ["PO:0025413"], {"mode": "pinnate", "n_veins": 5}),
        ("venation_palmate_cotton", "Cotton Gossypium Palmate Hydraulic Architecture", "animals-anatomy", "sage_teal", ["cotton", "gossypium", "palmate_leaf"], ["PO:0025034"], {"mode": "palmate"}),
        ("venation_wheat_flag_blade", "Wheat Narrow Parallel-Veined Flag Leaf", "animals-anatomy", "muted_ochre", ["wheat", "flag_leaf", "parallel_venation"], ["NCBITaxon:4565"], {"mode": "parallel"}),
        ("venation_ginkgo_bilobed", "Deeply Bilobed Ginkgo Dichotomous Fan Leaf", "animals-anatomy", "muted_ochre", ["ginkgo_biloba", "bilobed", "dichotomous"], ["NCBITaxon:3311"], {"mode": "dichotomous"}),
        ("venation_tomato_compound_lobe", "Deeply Dissected Solanaceae Lobed Leaflet", "animals-anatomy", "terracotta", ["tomato", "solanum", "dissected_leaf"], ["NCBITaxon:4081"], {"mode": "lobed"}),
        ("venation_high_vla_angiosperm", "High Vein-Length-per-Area Angiosperm Leaf", "animals-anatomy", "slate_blue", ["vein_density", "vla", "angiosperm_radiation"], ["TO:0000825"], {"mode": "pinnate", "n_veins": 8}),
        ("venation_palmate_cassava", "Cassava Deeply Palmately Divided Crop Leaf", "animals-anatomy", "sage_teal", ["cassava", "manihot", "palmate"], ["PO:0025034"], {"mode": "palmate"}),
        ("venation_rice_midrib_blade", "Rice Parallel-Vein Midrib Hydraulic Blade", "animals-anatomy", "sage_teal", ["rice", "oryza", "parallel_vein"], ["NCBITaxon:4530"], {"mode": "parallel"}),
        ("venation_fossil_ginkgoalean", "Paleobotanical Dichotomous Fan Leaf Venation", "animals-anatomy", "lab_graphite", ["paleobotany", "dichotomous", "ginkgoales"], ["PO:0025034"], {"mode": "dichotomous"}),
        ("venation_brassica_lyrate", "Brassica Lyrate Lobed Crop Leaf Venation", "animals-anatomy", "sage_teal", ["brassica", "lyrate_leaf", "venation"], ["PO:0025034"], {"mode": "lobed"}),
        ("venation_craspedodromous", "Craspedodromous Vein-to-Tooth Margin Leaf", "animals-anatomy", "terracotta", ["craspedodromous", "serrate", "paleoclimate"], ["PO:0020128"], {"mode": "pinnate", "serrate": True, "n_veins": 6}),
        ("venation_palmate_sweetgum", "Star-Shaped Palmate Canopy Leaf Venation", "animals-anatomy", "terracotta", ["liquidambar", "palmate", "deciduous_canopy"], ["PO:0025034"], {"mode": "palmate"}),
        ("venation_bamboo_tessellate", "Bamboo Tessellate Cross-Vein Monocot Blade", "animals-anatomy", "sage_teal", ["bamboo", "tessellate_venation", "monocot"], ["PO:0025034"], {"mode": "parallel"}),
        ("venation_maidenhair_fan", "Adiantum Maidenhair Dichotomous Pinna Fan", "animals-anatomy", "sage_teal", ["adiantum", "dichotomous", "fern"], ["PO:0025034"], {"mode": "dichotomous"}),
        ("venation_sun_lobed_thermal", "Deeply Lobed Convective-Cooling Sun Leaf", "animals-anatomy", "slate_blue", ["thermal_regulation", "boundary_layer", "lobed_leaf"], ["TO:0000419"], {"mode": "lobed"}),
    ]),
    (render_05_chloroplast_ultrastructure, [
        ("chloroplast_canonical_grana", "Canonical Chloroplast with Stacked Grana & Lamellae", "organelles", "sage_teal", ["chloroplast", "grana", "thylakoid", "stroma"], ["GO:0009507"], {"plastid": "chloroplast", "n_grana": 4, "stack": 5, "starch": True}),
        ("chloroplast_shade_giant_grana", "Shade-Acclimated Giant-Grana Chloroplast", "organelles", "sage_teal", ["shade_chloroplast", "grana_stacking", "lhcii"], ["GO:0009533"], {"plastid": "chloroplast", "n_grana": 3, "stack": 7, "starch": False}),
        ("chloroplast_sun_unstacked", "High-Light Sun Chloroplast with Abundant Lamellae", "organelles", "sage_teal", ["sun_chloroplast", "stroma_lamellae", "atp_synthase"], ["GO:0009532"], {"plastid": "chloroplast", "n_grana": 5, "stack": 4, "starch": True}),
        ("chloroplast_c4_bs_agranal", "C4 Bundle-Sheath Reduced-Grana Chloroplast", "organelles", "muted_ochre", ["agranal_chloroplast", "c4_bundle_sheath", "psi"], ["GO:0009507"], {"plastid": "chloroplast", "n_grana": 3, "stack": 3, "starch": True}),
        ("chloroplast_starch_overloaded", "Transitory Starch-Loaded Diurnal Chloroplast", "organelles", "muted_ochre", ["transitory_starch", "chloroplast", "carbon_partition"], ["GO:0005982"], {"plastid": "chloroplast", "n_grana": 4, "stack": 4, "starch": True}),
        ("chloroplast_cpdna_nucleoid", "Chloroplast Circular Plastome cpDNA Nucleoids", "dna-rna-crispr", "slate_blue", ["cpdna", "plastome", "nucleoid", "chloroplast"], ["GO:0009508"], {"plastid": "chloroplast", "cpdna": True, "starch": False}),
        ("chloroplast_plastoglobule_lip", "Stress-Induced Plastoglobule-Rich Chloroplast", "organelles", "terracotta", ["plastoglobule", "tocopherol", "oxidative_stress"], ["GO:0010287"], {"plastid": "chloroplast", "n_grana": 3, "stack": 5}),
        ("plastid_etioplast_prolamellar", "Dark-Grown Etioplast with Prolamellar Lattice", "organelles", "muted_ochre", ["etioplast", "prolamellar_body", "protochlorophyllide"], ["GO:0009513"], {"plastid": "etioplast"}),
        ("plastid_etioplast_greening", "Photomorphogenic Etioplast-to-Chloroplast Transition", "organelles", "sage_teal", ["de_etiolation", "greening", "etioplast"], ["GO:0009658"], {"plastid": "etioplast"}),
        ("plastid_etioplast_por_complex", "Etioplast POR-Protochlorophyllide Lattice", "organelles", "dusty_plum", ["por_enzyme", "prolamellar_body", "etioplast"], ["GO:0009513"], {"plastid": "etioplast"}),
        ("plastid_etioplast_scotomorph", "Skotomorphogenic Seedling Etioplast", "organelles", "lab_graphite", ["skotomorphogenesis", "etioplast", "plastid"], ["GO:0009513"], {"plastid": "etioplast"}),
        ("plastid_amyloplast_starch", "Root-Cap Gravitropic Amyloplast Statolith", "organelles", "muted_ochre", ["amyloplast", "statolith", "gravitropism"], ["GO:0009501"], {"plastid": "amyloplast"}),
        ("plastid_amyloplast_tuber", "Potato Tuber Storage Amyloplast Starch Grains", "organelles", "muted_ochre", ["amyloplast", "tuber", "starch_granule"], ["GO:0009501"], {"plastid": "amyloplast"}),
        ("plastid_amyloplast_endosperm", "Cereal Endosperm Compound Starch Amyloplast", "organelles", "terracotta", ["endosperm", "amylopectin", "amyloplast"], ["GO:0009501"], {"plastid": "amyloplast"}),
        ("plastid_amyloplast_leucoplast", "Non-Photosynthetic Leucoplast-Amyloplast", "organelles", "lab_graphite", ["leucoplast", "amyloplast", "storage_plastid"], ["GO:0009501"], {"plastid": "amyloplast"}),
        ("plastid_chromoplast_lycopene", "Tomato Ripening Lycopene-Crystal Chromoplast", "organelles", "terracotta", ["chromoplast", "lycopene", "fruit_ripening"], ["GO:0009509"], {"plastid": "chromoplast"}),
        ("plastid_chromoplast_carotene", "Carrot Beta-Carotene Fibrillar Chromoplast", "organelles", "muted_ochre", ["chromoplast", "beta_carotene", "carotenoid"], ["GO:0009509"], {"plastid": "chromoplast"}),
        ("plastid_chromoplast_petal", "Floral Petal Carotenoid-Globule Chromoplast", "organelles", "dusty_plum", ["chromoplast", "floral_pigment", "plastoglobule"], ["GO:0009509"], {"plastid": "chromoplast"}),
        ("plastid_chromoplast_pepper", "Capsicum Fibrillar-Tubular Chromoplast", "organelles", "terracotta", ["chromoplast", "capsanthin", "carotenoid"], ["GO:0009509"], {"plastid": "chromoplast"}),
        ("chloroplast_gerontoplast_sen", "Autumnal Senescing Gerontoplast Plastid", "organelles", "muted_ochre", ["gerontoplast", "leaf_senescence", "chlorophyll_catabolism"], ["GO:0009518"], {"plastid": "chloroplast", "n_grana": 3, "stack": 3}),
        ("chloroplast_stromule_protrus", "Chloroplast Double-Envelope & Stroma Matrix", "organelles", "sage_teal", ["chloroplast_envelope", "toc_tic", "import"], ["GO:0009941"], {"plastid": "chloroplast", "n_grana": 5, "stack": 5}),
        ("chloroplast_division_ftsz", "Dividing Chloroplast Granal Partitioning", "organelles", "slate_blue", ["chloroplast_division", "ftsz", "plastid"], ["GO:0009658"], {"plastid": "chloroplast", "n_grana": 4, "stack": 6}),
        ("chloroplast_chlamydomonas_cup", "Algal Chloroplast Stacked Thylakoid Architecture", "organelles", "sage_teal", ["microalgae", "chlamydomonas", "chloroplast"], ["GO:0009507"], {"plastid": "chloroplast", "n_grana": 3, "stack": 6}),
        ("chloroplast_toc_tic_import", "Chloroplast Envelope Protein-Import Architecture", "organelles", "dusty_plum", ["toc_tic", "transit_peptide", "chloroplast"], ["GO:0045036"], {"plastid": "chloroplast", "n_grana": 4, "stack": 4, "starch": False}),
        ("chloroplast_ros_retrograde", "Chloroplast Retrograde Signaling Organelle State", "organelles", "terracotta", ["retrograde_signaling", "gun1", "chloroplast"], ["GO:0010019"], {"plastid": "chloroplast", "n_grana": 5, "stack": 6}),
    ]),
    (render_06_thylakoid_z_scheme, [
        ("thylakoid_linear_etc_full", "Thylakoid Linear Electron Transport & ATP Synthase", "receptors-membranes", "sage_teal", ["thylakoid", "psii", "cyt_b6f", "psi", "atp_synthase"], ["GO:0009767"], {"mode": "linear"}),
        ("thylakoid_cyclic_pgr5_cef", "Cyclic Electron Flow (PGR5/PGRL1) ATP Balancing", "receptors-membranes", "terracotta", ["cyclic_electron_flow", "pgr5", "thylakoid"], ["GO:0009773"], {"mode": "cyclic"}),
        ("thylakoid_npq_qe_dissipation", "Non-Photochemical Quenching (NPQ/qE) Heat Dissipation", "receptors-membranes", "muted_ochre", ["npq", "psbs", "xanthophyll", "photoprotection"], ["GO:0010196"], {"mode": "npq"}),
        ("thylakoid_state1_state2_lhcii", "LHCII Phosphorylation State-1 to State-2 Transition", "receptors-membranes", "dusty_plum", ["state_transition", "stn7", "lhcii_migration"], ["GO:0009768"], {"mode": "state2"}),
        ("thylakoid_dcmu_qb_block", "DCMU Herbicide PSII QB-Site Electron Block", "receptors-membranes", "terracotta", ["dcmu", "herbicide_mode", "psii_inhibition"], ["CHEBI:116509"], {"mode": "inhibited"}),
        ("thylakoid_oec_water_splitting", "PSII Mn4CaO5 Oxygen-Evolving Water-Splitting Complex", "receptors-membranes", "slate_blue", ["oec", "water_splitting", "psii", "oxygen"], ["GO:0009654"], {"mode": "linear"}),
        ("thylakoid_ndh_cyclic_complex", "Chloroplast NDH-Complex Cyclic Electron Pathway", "receptors-membranes", "sage_teal", ["ndh_complex", "cyclic_flow", "c4_thylakoid"], ["GO:0009773"], {"mode": "cyclic"}),
        ("thylakoid_zeaxanthin_npq", "Zeaxanthin-Dependent Excess-Light Thermal Quenching", "receptors-membranes", "terracotta", ["zeaxanthin", "vde", "npq", "thylakoid"], ["GO:0010196"], {"mode": "npq"}),
        ("thylakoid_tap38_state1_return", "TAP38/PPH1 Dephosphorylation State-1 Return", "receptors-membranes", "slate_blue", ["tap38", "state_transition", "lhcii"], ["GO:0009768"], {"mode": "state2"}),
        ("thylakoid_atrazine_triazine", "Triazine Herbicide Plastoquinone Binding Block", "receptors-membranes", "muted_ochre", ["triazine", "qb_pocket", "psii"], ["GO:0009523"], {"mode": "inhibited"}),
        ("thylakoid_q_cycle_cyt_b6f", "Cytochrome b6f Q-Cycle Proton Translocation", "receptors-membranes", "slate_blue", ["cyt_b6f", "q_cycle", "proton_motive_force"], ["GO:0009512"], {"mode": "linear"}),
        ("thylakoid_c4_bs_cef_atp", "C4 Bundle-Sheath Cyclic ATP-Generation Membrane", "receptors-membranes", "muted_ochre", ["c4_atp", "cyclic_electron_flow", "thylakoid"], ["GO:0009773"], {"mode": "cyclic"}),
        ("thylakoid_vpz_fast_npq_relax", "Engineered VPZ Rapid-NPQ Relaxation Crop Membrane", "receptors-membranes", "sage_teal", ["vpz", "npq_relaxation", "crop_yield"], ["GO:0010196"], {"mode": "npq"}),
        ("thylakoid_lhcii_psi_docking", "Phospho-LHCII Docking at PSI-LHCI Antenna", "receptors-membranes", "dusty_plum", ["psi_lhcii", "stn7", "thylakoid"], ["GO:0009522"], {"mode": "state2"}),
        ("thylakoid_photoinhibition_d1", "High-Light PSII Photoinhibition & D1 Turnover", "receptors-membranes", "terracotta", ["photoinhibition", "d1_protein", "ftsh_repair"], ["GO:0010207"], {"mode": "inhibited"}),
        ("thylakoid_pmf_atp_synthesis", "Trans-Thylakoid Delta-pH Driving CF0-CF1 ATPase", "receptors-membranes", "sage_teal", ["atp_synthase", "proton_gradient", "chemiosmosis"], ["GO:0015986"], {"mode": "linear"}),
        ("thylakoid_ferrodoxin_pq_loop", "Ferredoxin-to-Plastoquinone Cyclic Electron Loop", "receptors-membranes", "slate_blue", ["ferredoxin", "plastoquinone", "cyclic_etc"], ["GO:0009773"], {"mode": "cyclic"}),
        ("thylakoid_psbs_lumen_acid", "Luminal Acidification Triggering PsbS qE Quenching", "receptors-membranes", "terracotta", ["psbs", "lumen_ph", "npq"], ["GO:0010196"], {"mode": "npq"}),
        ("thylakoid_grana_margin_remod", "Grana-Margin Lateral Supercomplex Remodeling", "receptors-membranes", "sage_teal", ["grana_margin", "thylakoid_dynamics", "state2"], ["GO:0009534"], {"mode": "state2"}),
        ("thylakoid_dbmib_cytb6f_block", "DBMIB Cytochrome b6f Qo-Site Electron Block", "receptors-membranes", "lab_graphite", ["dbmib", "cyt_b6f", "etc_inhibitor"], ["GO:0009767"], {"mode": "inhibited"}),
        ("thylakoid_plastocyanin_shuttle", "Luminal Copper-Plastocyanin Cyt b6f-to-PSI Shuttle", "receptors-membranes", "slate_blue", ["plastocyanin", "copper_protein", "thylakoid"], ["GO:0009767"], {"mode": "linear"}),
        ("thylakoid_fluctuating_light_cef", "Fluctuating-Light Cyclic PSI Photoprotection", "receptors-membranes", "muted_ochre", ["fluctuating_light", "psi_protection", "cef"], ["GO:0009773"], {"mode": "cyclic"}),
        ("thylakoid_lhc_slow_qi_quench", "Sustained Photoinhibitory Quenching (qI) Thylakoid", "receptors-membranes", "dusty_plum", ["sustained_npq", "qi_quenching", "evergreen"], ["GO:0010196"], {"mode": "npq"}),
        ("thylakoid_stn7_kinase_sensor", "PQ-Pool Redox-Sensing STN7 Kinase Activation", "receptors-membranes", "sage_teal", ["stn7", "redox_sensing", "plastoquinone"], ["GO:0009768"], {"mode": "state2"}),
        ("thylakoid_methyl_viologen_psi_ros", "Methyl-Viologen PSI Electron-Diversion ROS Burst", "receptors-membranes", "terracotta", ["methyl_viologen", "superoxide", "psi_stress"], ["GO:0009767"], {"mode": "inhibited"}),
    ]),
    (render_07_light_harvesting_antenna, [
        ("antenna_psii_c2s2m2_super", "PSII-LHCII C2S2M2 Supercomplex Antenna Ring", "proteins-molecules", "sage_teal", ["psii_lhcii", "supercomplex", "antenna"], ["GO:0009523"], {"trimers": 6, "dimer": True}),
        ("antenna_psii_c2s2_high_light", "High-Light Acclimated PSII C2S2 Core Supercomplex", "proteins-molecules", "muted_ochre", ["c2s2", "high_light", "antenna_size"], ["GO:0009523"], {"trimers": 4, "dimer": True}),
        ("antenna_psi_lhci_crescent", "PSI-LHCI Photosystem I Supercomplex Architecture", "proteins-molecules", "slate_blue", ["psi_lhci", "p700", "antenna"], ["GO:0009522"], {"trimers": 5, "dimer": False}),
        ("antenna_fret_exciton_funnel", "Forster Resonance Energy Transfer Exciton Funnel", "signaling-arrows", "sage_teal", ["fret", "exciton_transfer", "chlorophyll"], ["GO:0009765"], {"trimers": 6, "funnel_in": True}),
        ("antenna_xanthophyll_quench", "Xanthophyll-Cycle Thermal Exciton Dissipation Ring", "proteins-molecules", "terracotta", ["xanthophyll_cycle", "zeaxanthin", "quenching"], ["GO:0010196"], {"trimers": 6, "funnel_in": False}),
        ("antenna_lhcii_trimer_rosette", "Major LHCII Chlorophyll a/b Trimer Super-Ring", "proteins-molecules", "sage_teal", ["lhcii", "chlorophyll_ab", "trimer"], ["GO:0009765"], {"trimers": 7, "dimer": True}),
        ("antenna_cyanobacterial_psi3", "Cyanobacterial Trimeric PSI Antenna Complex", "proteins-molecules", "slate_blue", ["cyanobacteria", "psi_trimer", "photosystem"], ["GO:0009522"], {"trimers": 6, "dimer": False}),
        ("antenna_red_algae_phycobil", "Phycobilisome-Coupled Photosystem Funnel", "proteins-molecules", "dusty_plum", ["phycobilisome", "red_algae", "light_harvesting"], ["GO:0030089"], {"trimers": 8, "dimer": True}),
        ("antenna_chlorophyll_f_farred", "Far-Red Chlorophyll-f Acclimated Photosystem", "proteins-molecules", "terracotta", ["chlorophyll_f", "far_red", "farlip"], ["GO:0009765"], {"trimers": 5, "dimer": False}),
        ("antenna_cp24_cp26_cp29_minor", "Minor Monomeric CP24/CP26/CP29 Antenna Bridge", "proteins-molecules", "sage_teal", ["cp29", "cp26", "minor_antenna", "psii"], ["GO:0009523"], {"trimers": 5, "dimer": True}),
        ("antenna_diatom_fcp_ring", "Diatom Fucoxanthin-Chlorophyll Protein (FCP) Ring", "proteins-molecules", "muted_ochre", ["diatom", "fcp", "marine_photosynthesis"], ["GO:0009765"], {"trimers": 7, "dimer": False}),
        ("antenna_truncated_crop_canopy", "Truncated-Antenna Crop Supercomplex for Canopy Penetration", "proteins-molecules", "sage_teal", ["truncated_antenna", "canopy_efficiency", "crop_eng"], ["GO:0009765"], {"trimers": 4, "dimer": True}),
        ("antenna_psbs_quenching_hub", "PsbS-Induced LHCII Aggregation Quenching State", "proteins-molecules", "terracotta", ["psbs", "lhcii_aggregation", "npq"], ["GO:0010196"], {"trimers": 7, "funnel_in": False}),
        ("antenna_carotenoid_triplet", "Carotenoid Triplet-Chlorophyll Singlet-O2 Shield", "proteins-molecules", "muted_ochre", ["carotenoid", "lutein", "singlet_oxygen"], ["GO:0010196"], {"trimers": 6, "dimer": True}),
        ("antenna_psi_lhcii_state2", "State-2 PSI-LHCI-LHCII Megacomplex Assembly", "proteins-molecules", "dusty_plum", ["psi_lhcii", "megacomplex", "state2"], ["GO:0009522"], {"trimers": 8, "dimer": False}),
        ("antenna_purple_bacteria_lh1", "Anoxygenic LH1-RC Core-Antenna Ring Architecture", "proteins-molecules", "dusty_plum", ["lh1_rc", "bacteriochlorophyll", "anoxygenic"], ["GO:0009765"], {"trimers": 8, "dimer": False}),
        ("antenna_chlorosome_green_s", "Green Sulfur Bacteria High-Efficiency Antenna Core", "proteins-molecules", "sage_teal", ["chlorosome", "low_light", "antenna"], ["GO:0009765"], {"trimers": 6, "dimer": False}),
        ("antenna_p680_charge_sep", "P680 Special-Pair Ultrafast Charge Separation Core", "proteins-molecules", "slate_blue", ["p680", "charge_separation", "psii"], ["GO:0009523"], {"trimers": 4, "dimer": True}),
        ("antenna_p700_radical_pair", "P700 Reaction-Center Electron-Transfer Core", "proteins-molecules", "slate_blue", ["p700", "psi_core", "electron_transfer"], ["GO:0009522"], {"trimers": 4, "dimer": False}),
        ("antenna_lutein_epoxide_cycle", "Lutein-Epoxide Shade-Plant Photoprotection Ring", "proteins-molecules", "muted_ochre", ["lutein_epoxide", "photoprotection", "antenna"], ["GO:0010196"], {"trimers": 5, "funnel_in": False}),
        ("antenna_psii_repair_monomer", "Disassembled PSII Monomer D1-Repair Intermediate", "proteins-molecules", "lab_graphite", ["psii_monomer", "d1_repair", "photodamage"], ["GO:0010207"], {"trimers": 4, "dimer": False}),
        ("antenna_moss_lhcsr_npq", "Bryophyte LHCSR-Mediated Fast Photoprotection Ring", "proteins-molecules", "sage_teal", ["lhcsr", "physcomitrium", "moss_npq"], ["GO:0010196"], {"trimers": 6, "funnel_in": False}),
        ("antenna_chlamydomonas_c2s2m2l2", "Microalgal PSII C2S2M2N2 Large Antenna Complex", "proteins-molecules", "sage_teal", ["chlamydomonas", "psii_supercomplex", "algae"], ["GO:0009523"], {"trimers": 8, "dimer": True}),
        ("antenna_deep_ocean_prochlor", "Prochlorococcus Divinyl-Chlorophyll Pcb Antenna", "proteins-molecules", "slate_blue", ["prochlorococcus", "pcb_antenna", "ocean_bio"], ["GO:0009765"], {"trimers": 7, "dimer": False}),
        ("antenna_synthetic_bionic_rc", "Biohybrid Artificial Photosystem Antenna Assembly", "proteins-molecules", "dusty_plum", ["artificial_photosynthesis", "biohybrid", "antenna"], ["GO:0009765"], {"trimers": 5, "dimer": True}),
    ]),
    (render_08_redox_z_potential_diagram, [
        ("zscheme_canonical_redox", "Canonical Photosynthetic Redox Z-Scheme Diagram", "signaling-arrows", "sage_teal", ["z_scheme", "redox_potential", "photosynthesis"], ["GO:0009767"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_cyclic_fd_pq", "Z-Scheme with Ferredoxin-to-PQ Cyclic Electron Loop", "signaling-arrows", "terracotta", ["z_scheme", "cyclic_electron_flow", "ferredoxin"], ["GO:0009773"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_mehler_water_water", "Z-Scheme with Mehler Water-Water O2 Sink", "signaling-arrows", "slate_blue", ["mehler_reaction", "water_water_cycle", "ros"], ["GO:0009767"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_ptox_chlororesp", "Z-Scheme with PTOX Chlororespiration Bypass", "signaling-arrows", "muted_ochre", ["ptox", "chlororespiration", "plastoquinone"], ["GO:0009767"], {"cyclic": True, "alt_sink": True}),
        ("zscheme_flvs_photoprotect", "Flavodiiron (FLV) O2-Photoreduction Safety Valve", "signaling-arrows", "dusty_plum", ["flavodiiron", "flv", "psi_safety_valve"], ["GO:0009767"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_oec_s_state_cock", "OEC S0-S4 Kok-Cycle Water-Oxidation Redox Jump", "signaling-arrows", "slate_blue", ["kok_cycle", "oec", "water_oxidation"], ["GO:0009654"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_p680_pheo_qa_qb", "PSII P680-Pheophytin-QA-QB Primary Charge Transfer", "signaling-arrows", "sage_teal", ["pheophytin", "qa_qb", "psii_redox"], ["GO:0009767"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_p700_a0_a1_fes", "PSI P700-A0-A1-FeS Iron-Sulfur Redox Cascade", "signaling-arrows", "slate_blue", ["p700", "iron_sulfur", "psi_redox"], ["GO:0009767"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_fnr_nadph_output", "FNR Ferredoxin-NADP+ Reductase Reducing Power", "signaling-arrows", "sage_teal", ["fnr", "nadph", "z_scheme"], ["GO:0009767"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_hydrogenase_h2_bio", "Algal HydA Hydrogenase Photosynthetic H2 Sink", "signaling-arrows", "slate_blue", ["biohydrogen", "hydrogenase", "algal_fuel"], ["GO:0009767"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_far_red_750nm", "Far-Red-Shifted Low-Energy Photon Z-Scheme", "signaling-arrows", "terracotta", ["far_red_photosynthesis", "chlorophyll_f", "z_scheme"], ["GO:0009767"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_high_pmf_photosyn_con", "Photosynthetic Control Slowing Cyt b6f PQH2 Oxidation", "signaling-arrows", "muted_ochre", ["photosynthetic_control", "cyt_b6f", "pmf"], ["GO:0009767"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_recombination_triplet", "PSII Charge-Recombination Back-Reaction Pathway", "signaling-arrows", "terracotta", ["charge_recombination", "triplet_chl", "photoinhibition"], ["GO:0010207"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_nitrite_sulfite_sink", "Chloroplast Nitrite & Sulfite Ferredoxin Reductive Sinks", "signaling-arrows", "dusty_plum", ["nitrite_reductase", "ferredoxin", "nitrogen_assimilation"], ["GO:0019253"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_malate_valve_export", "Stromal NADP-MDH Malate Valve Reducing-Equivalent Export", "signaling-arrows", "sage_teal", ["malate_valve", "redox_homeostasis", "nadph"], ["GO:0009767"], {"cyclic": True, "alt_sink": True}),
        ("zscheme_quantum_requirement", "Eight-Photon Minimum Quantum Requirement Z-Scheme", "signaling-arrows", "muted_ochre", ["quantum_yield", "eight_photons", "energetics"], ["GO:0015979"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_artificial_tandem", "Bioinspired Tandem Dual-Absorber Artificial Z-Scheme", "signaling-arrows", "lab_graphite", ["artificial_leaf", "tandem_cell", "solar_fuels"], ["GO:0015979"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_c4_atp_nadph_ratio", "C4 Elevated ATP/NADPH Ratio Cyclic-Boosted Z-Scheme", "signaling-arrows", "sage_teal", ["atp_nadph_ratio", "c4_energetics", "cef"], ["GO:0009773"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_chilling_acceptor_lim", "Chilling-Stress PSI Acceptor-Side Over-Reduction", "signaling-arrows", "slate_blue", ["chilling_stress", "psi_photoinhibition", "z_scheme"], ["PECO:0007036"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_drought_nadp_lim", "Drought Low-CO2 Acceptor-Limited Electron Flow", "signaling-arrows", "terracotta", ["drought_stress", "electron_sink", "z_scheme"], ["PECO:0007404"], {"cyclic": True, "alt_sink": True}),
        ("zscheme_thioredoxin_fd_reg", "Ferredoxin-Thioredoxin Light-Activation Branch", "signaling-arrows", "dusty_plum", ["thioredoxin", "ftr", "light_regulation"], ["GO:0009767"], {"cyclic": False, "alt_sink": True}),
        ("zscheme_pq_pool_overreduced", "Over-Reduced Plastoquinone Pool Redox Imbalance", "signaling-arrows", "terracotta", ["plastoquinone", "redox_state", "excitation_pressure"], ["GO:0009767"], {"cyclic": True, "alt_sink": False}),
        ("zscheme_copper_def_cyt_c6", "Copper-Deficient Algal Cytochrome c6 PC Replacement", "signaling-arrows", "slate_blue", ["cytochrome_c6", "plastocyanin", "algae"], ["GO:0009767"], {"cyclic": False, "alt_sink": False}),
        ("zscheme_desiccation_moss", "Desiccation-Tolerant Bryophyte Reversible Z-Scheme", "signaling-arrows", "muted_ochre", ["desiccation_tolerance", "bryophyte", "z_scheme"], ["GO:0009767"], {"cyclic": True, "alt_sink": True}),
        ("zscheme_cyanobact_respir_share", "Cyanobacterial Shared Photosynthetic-Respiratory ETC", "signaling-arrows", "sage_teal", ["cyanobacteria", "shared_etc", "pq_pool"], ["GO:0009767"], {"cyclic": True, "alt_sink": True}),
    ]),
    (render_09_calvin_benson_cycle, [
        ("calvin_canonical_3phase", "Calvin-Benson-Bassham 3-Phase Carbon-Fixation Cycle", "signaling-arrows", "sage_teal", ["calvin_cycle", "carboxylation", "reduction", "regeneration"], ["GO:0019253"], {"export": "bottom", "trx": True}),
        ("calvin_carboxylation_rubisco", "Calvin Phase 1 RuBP Carboxylation to 3-PGA", "signaling-arrows", "sage_teal", ["rubp", "3_pga", "carboxylation"], ["GO:0019253"], {"export": "bottom", "c_dots": 5}),
        ("calvin_reduction_g3p", "Calvin Phase 2 ATP/NADPH 3-PGA Reduction to G3P", "signaling-arrows", "slate_blue", ["g3p", "triose_phosphate", "nadph"], ["GO:0019253"], {"export": "right", "c_dots": 3}),
        ("calvin_regeneration_rubp", "Calvin Phase 3 Sugar-Phosphate RuBP Regeneration", "signaling-arrows", "muted_ochre", ["rubp_regeneration", "prk", "sbpase"], ["GO:0019253"], {"export": "bottom", "c_dots": 5}),
        ("calvin_triose_sucrose_export", "Triose-Phosphate Export via TPT to Cytosolic Sucrose", "signaling-arrows", "terracotta", ["tpt", "sucrose_synthesis", "source_leaf"], ["GO:0005986"], {"export": "both", "trx": False}),
        ("calvin_chloroplast_starch_br", "Stromal AGPase Transitory Starch Biosynthesis Branch", "signaling-arrows", "muted_ochre", ["agpase", "starch_synthesis", "calvin_cycle"], ["GO:0019252"], {"export": "bottom", "trx": True}),
        ("calvin_sbpase_overexpress", "SBPase Overexpression Enhanced-Regeneration CBB", "signaling-arrows", "sage_teal", ["sbpase", "yield_engineering", "calvin_cycle"], ["GO:0019253"], {"export": "both", "c_dots": 4}),
        ("calvin_fbpase_thioredoxin", "Thioredoxin-Activated FBPase/SBPase Light Switch", "signaling-arrows", "dusty_plum", ["thioredoxin", "fbpase", "light_activation"], ["GO:0019253"], {"trx": True, "export": "right"}),
        ("calvin_cp12_gapdh_prk_dark", "Dark-Inactivated CP12-GAPDH-PRK Supramolecular Complex", "proteins-molecules", "lab_graphite", ["cp12", "prk", "gapdh", "dark_regulation"], ["GO:0019253"], {"trx": False, "export": "bottom"}),
        ("calvin_tpu_phosphate_limit", "Triose-Phosphate-Utilization (TPU) Pi-Limited Cycle", "signaling-arrows", "terracotta", ["tpu_limitation", "inorganic_phosphate", "calvin"], ["GO:0019253"], {"export": "right", "c_dots": 3}),
        ("calvin_c4_bundle_sheath_cbb", "C4 Bundle-Sheath High-CO2 Calvin-Benson Cycle", "signaling-arrows", "sage_teal", ["c4_calvin", "bundle_sheath", "co2_enrichment"], ["GO:0009760"], {"export": "both", "trx": True}),
        ("calvin_cam_diurnal_cbb", "CAM Diurnal Malate-Fed Calvin-Benson Cycle", "signaling-arrows", "muted_ochre", ["cam_calvin", "diurnal_fixation", "rubisco"], ["GO:0009762"], {"export": "bottom", "c_dots": 4}),
        ("calvin_transketolase_shunt", "Transketolase Erythrose-4P & Xylulose-5P Shunt", "signaling-arrows", "slate_blue", ["transketolase", "pentose_phosphate", "calvin"], ["GO:0019253"], {"export": "right", "c_dots": 5}),
        ("calvin_aldolase_f16bp_s17bp", "Fructose-1,6-BP & Sedoheptulose-1,7-BP Aldolase Step", "signaling-arrows", "sage_teal", ["aldolase", "s17bp", "calvin_regeneration"], ["GO:0019253"], {"export": "bottom", "c_dots": 6}),
        ("calvin_shikimate_e4p_branch", "Erythrose-4P Export into Shikimate & Phenylpropanoid", "signaling-arrows", "dusty_plum", ["shikimate_pathway", "erythrose_4p", "lignin"], ["GO:0009423"], {"export": "right", "trx": False}),
        ("calvin_mep_isoprenoid_branch", "G3P-Pyruvate Export into Stromal MEP Isoprenoid Path", "signaling-arrows", "terracotta", ["mep_pathway", "isoprene", "terpenoid"], ["GO:0019288"], {"export": "both", "c_dots": 3}),
        ("calvin_cetch_synthetic_cycle", "Synthetic CETCH Enoyl-CoA Carboxylase CO2-Fixation Cycle", "signaling-arrows", "dusty_plum", ["cetch_cycle", "synthetic_biology", "co2_fixation"], ["GO:0015977"], {"export": "both", "trx": True}),
        ("calvin_tartronyl_coa_taco", "Synthetic TaCo Photorespiration-Free Carbon Cycle", "signaling-arrows", "slate_blue", ["taco_pathway", "synthetic_metabolism", "carbon_capture"], ["GO:0015977"], {"export": "right", "trx": True}),
        ("calvin_r5p_nucleotide_branch", "Ribose-5-Phosphate Export for Plastid Nucleotides", "signaling-arrows", "slate_blue", ["ribose_5p", "nucleotide", "calvin_cycle"], ["GO:0019253"], {"export": "right", "c_dots": 5}),
        ("calvin_stoichiometry_3co2", "Net 3-CO2-to-1-G3P Stoichiometric Energy Budget", "signaling-arrows", "muted_ochre", ["stoichiometry", "9_atp_6_nadph", "calvin_cycle"], ["GO:0019253"], {"export": "bottom", "c_dots": 3}),
        ("calvin_cyanobacterial_cbb", "Cyanobacterial Carboxysome-Coupled Calvin Cycle", "signaling-arrows", "sage_teal", ["cyanobacteria", "cbb_cycle", "ccm"], ["GO:0019253"], {"export": "both", "c_dots": 5}),
        ("calvin_rubisco_activase_atp", "RuBisCO Activase ATP-Dependent Carbamylation Cycle", "proteins-molecules", "terracotta", ["rubisco_activase", "rca", "heat_lability"], ["GO:0019253"], {"trx": True, "export": "bottom"}),
        ("calvin_cold_triose_bottleneck", "Chilling-Induced Calvin Triose-Export Bottleneck", "signaling-arrows", "slate_blue", ["chilling", "triose_phosphate", "calvin_stress"], ["PECO:0007036"], {"export": "bottom", "trx": False}),
        ("calvin_high_co2_flux_shift", "Elevated-CO2 Carboxylation-to-Regeneration Shift", "signaling-arrows", "sage_teal", ["elevated_co2", "jmax_limitation", "calvin"], ["PECO:0007152"], {"export": "both", "c_dots": 5}),
        ("calvin_autotrophic_chemolitho", "Chemolithoautotrophic Bacterial Calvin-Benson Cycle", "signaling-arrows", "lab_graphite", ["chemoautotrophy", "calvin_cycle", "carbon_fixation"], ["GO:0019253"], {"export": "right", "trx": False}),
    ]),
    (render_10_rubisco_photorespiration, [
        ("rubisco_l8s8_hexadecamer", "Form-I RuBisCO L8S8 Hexadecamer Holozyme", "proteins-molecules", "sage_teal", ["rubisco", "l8s8", "rbcl", "rbcs"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_c2_three_organelle", "C2 Photorespiration 3-Organelle Metabolite Shuttle", "signaling-arrows", "terracotta", ["photorespiration", "chloroplast", "peroxisome", "mitochondrion"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_co2_o2_competition", "RuBisCO Active-Site CO2 vs O2 Dual-Substrate Competition", "proteins-molecules", "terracotta", ["rubisco", "oxygenase", "carboxylase", "specificity"], ["GO:0016984"], {"view": "rubisco", "o2_compete": True}),
        ("photoresp_2pg_glycolate_exp", "Chloroplast 2-Phosphoglycolate Phosphatase & PLGG1 Export", "signaling-arrows", "sage_teal", ["2_pg", "glycolate", "plgg1", "photorespiration"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_carbamylation_mg2", "RuBisCO Lys201 Carbamylation & Mg2+ Cofactor Activation", "proteins-molecules", "slate_blue", ["carbamylation", "mg2", "rubisco_activation"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_peroxisome_cat_gox", "Peroxisomal Glycolate Oxidase & Catalase H2O2 Detox", "organelles", "muted_ochre", ["peroxisome", "glycolate_oxidase", "catalase"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_red_algal_high_spec", "High-Specificity Red-Algal Form-ID RuBisCO Complex", "proteins-molecules", "dusty_plum", ["form_id_rubisco", "red_algae", "high_specificity"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_mito_gdc_co2_nh3", "Mitochondrial Glycine Decarboxylase CO2 & NH3 Release", "organelles", "terracotta", ["gdc", "glycine_decarboxylase", "mitochondrion"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_c4_fast_kcat_variant", "High-kcat C4-Adapted RuBisCO Catalytic Rosette", "proteins-molecules", "sage_teal", ["c4_rubisco", "high_kcat", "catalysis"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_synthetic_ap3_bypass", "Engineered Intra-Chloroplast Photorespiratory Bypass", "signaling-arrows", "sage_teal", ["photorespiration_bypass", "malate_synthase", "crop_yield"], ["GO:0009853"], {"view": "c2_cycle", "bypass": True}),
        ("rubisco_activase_remodel", "RuBisCO Activase-Mediated Sugar-Phosphate Inhibitor Release", "proteins-molecules", "muted_ochre", ["rubisco_activase", "xu5p", "ca1p"], ["GO:0016984"], {"view": "rubisco", "o2_compete": True}),
        ("photoresp_gs_gogat_nh3_reass", "Chloroplast GS/GOGAT Photorespiratory Ammonia Re-Assimilation", "signaling-arrows", "slate_blue", ["gs_gogat", "ammonia_recycling", "photorespiration"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_chaperonin_cpn60_raf1", "Chaperonin Cpn60/Raf1-Assisted RuBisCO L8S8 Assembly", "proteins-molecules", "dusty_plum", ["raf1", "bsd2", "rubisco_assembly"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_tartronate_bypass", "Bacterial Glycerate-Pathway Photorespiratory Bypass", "signaling-arrows", "dusty_plum", ["glycerate_pathway", "synthetic_bypass", "photorespiration"], ["GO:0009853"], {"view": "c2_cycle", "bypass": True}),
        ("rubisco_heat_oxygenation_rise", "High-Temperature Elevated RuBisCO Oxygenation Ratio", "proteins-molecules", "terracotta", ["heat_stress", "oxygenation", "rubisco_specificity"], ["PECO:0007027"], {"view": "rubisco", "o2_compete": True}),
        ("photoresp_glycerate_kinase_ret", "Peroxisome-to-Chloroplast Glycerate-3P Return Flux", "signaling-arrows", "sage_teal", ["glyk", "glycerate_kinase", "c2_cycle"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_form_ii_dimer_homolog", "Form-II Bacterial High-Flux RuBisCO Structural Core", "proteins-molecules", "lab_graphite", ["form_ii_rubisco", "prokaryote", "carboxylase"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_gdc_shuttle_c3c4", "C3-C4 Intermediate Bundle-Sheath Glycine Shuttle", "signaling-arrows", "muted_ochre", ["c2_photosynthesis", "glycine_shuttle", "intermediate"], ["GO:0009853"], {"view": "c2_cycle", "bypass": True}),
        ("rubisco_cyanobact_fast_formib", "Cyanobacterial Fast Form-IB Carboxysomal RuBisCO", "proteins-molecules", "slate_blue", ["form_ib_rubisco", "cyanobacteria", "high_kcat"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_serine_amino_exch", "Peroxisomal Serine-Glyoxylate Aminotransferase Step", "signaling-arrows", "dusty_plum", ["sgat", "serine", "glyoxylate", "peroxisome"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_drought_low_ci_o2", "Drought Stomatal-Closure Low-Ci RuBisCO Oxygenation", "proteins-molecules", "terracotta", ["drought", "low_ci", "photorespiration"], ["PECO:0007404"], {"view": "rubisco", "o2_compete": True}),
        ("photoresp_gc_bypass_rice", "GOC Glycolate-Oxidase-Catalase Engineered Rice Bypass", "signaling-arrows", "sage_teal", ["goc_bypass", "rice_engineering", "photorespiration"], ["NCBITaxon:4530"], {"view": "c2_cycle", "bypass": True}),
        ("rubisco_ancestral_reconstruct", "Ancestral Reconstructed High-Stability RuBisCO Enzyme", "proteins-molecules", "muted_ochre", ["ancestral_rubisco", "protein_engineering", "stability"], ["GO:0016984"], {"view": "rubisco", "o2_compete": False}),
        ("photoresp_energy_sink_protect", "Photorespiration Excess-Energy Photoprotective Sink", "signaling-arrows", "slate_blue", ["photoprotection", "photorespiration", "stress"], ["GO:0009853"], {"view": "c2_cycle", "bypass": False}),
        ("rubisco_nocturnal_ca1p_inhib", "Nocturnal CA1P Inhibitor-Bound Inactive RuBisCO", "proteins-molecules", "lab_graphite", ["ca1p", "rubisco_inhibition", "diurnal"], ["GO:0016984"], {"view": "rubisco", "o2_compete": True}),
    ]),
    (render_11_carboxysome_ccm, [
        ("carboxysome_beta_icosahedral", "Beta-Carboxysome CcmK-CcmL Icosahedral Microcompartment", "organelles", "sage_teal", ["beta_carboxysome", "ccmk", "ccm", "cyanobacteria"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_alpha_marine", "Alpha-Carboxysome CsoS1 Marine Prochlorococcus Shell", "organelles", "slate_blue", ["alpha_carboxysome", "csos1", "marine_ccm"], ["GO:0031470"], {"kind": "alpha", "rings": 2}),
        ("pyrenoid_chlamydomonas_starch", "Algal Pyrenoid RuBisCO Condensate & Starch Sheath", "organelles", "sage_teal", ["pyrenoid", "epyc1", "starch_sheath", "ccm"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_bicarbonate_pore", "Selective HCO3- Influx & CO2-Retention Protein Shell", "receptors-membranes", "slate_blue", ["bicarbonate_pore", "co2_retention", "carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_ca_rubisco_coloc", "Encapsulated Carbonic Anhydrase & RuBisCO Co-Packing", "organelles", "terracotta", ["carbonic_anhydrase", "rubisco", "carboxysome"], ["GO:0031470"], {"kind": "alpha", "rings": 2}),
        ("pyrenoid_thylakoid_tubules", "Pyrenoid-Traversing Thylakoid Tubule CO2 Delivery", "organelles", "sage_teal", ["thylakoid_tubules", "pyrenoid", "cah3"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_ccmm_llps_cond", "CcmM-Mediated Liquid-Like RuBisCO Condensate Core", "organelles", "dusty_plum", ["ccmm", "phase_separation", "beta_carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_csos2_scaffold", "Alpha-Carboxysome CsoS2 Disordered Scaffold Assembly", "organelles", "slate_blue", ["csos2", "alpha_carboxysome", "assembly"], ["GO:0031470"], {"kind": "alpha", "rings": 2}),
        ("pyrenoid_epyc1_phase_sep", "EPYC1-Linker Phase-Separated Algal Pyrenoid Matrix", "organelles", "dusty_plum", ["epyc1", "llps", "pyrenoid"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_crop_chloroplast", "Synthetic Carboxysome Transplanted into C3 Chloroplast", "organelles", "sage_teal", ["synthetic_ccm", "crop_improvement", "carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_pentamer_vertex", "CcmL/CsoS4 Pentameric Vertex Curvature Closure", "proteins-molecules", "muted_ochre", ["ccml", "pentamer", "icosahedron", "carboxysome"], ["GO:0031470"], {"kind": "alpha", "rings": 1}),
        ("pyrenoid_hornwort_land_plant", "Bryophyte Hornwort Land-Plant Pyrenoid CCM", "organelles", "sage_teal", ["hornwort", "anthoceros", "land_plant_pyrenoid"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_synechococcus_7942", "Synechococcus elongatus Beta-Carboxysome Shell", "organelles", "sage_teal", ["synechococcus", "beta_carboxysome", "cyanobacteria"], ["NCBITaxon:32046"], {"kind": "beta", "rings": 2}),
        ("carboxysome_chemoautotroph", "Chemoautotrophic Halothiobacillus Alpha-Carboxysome", "organelles", "lab_graphite", ["halothiobacillus", "alpha_carboxysome", "chemoautotrophy"], ["GO:0031470"], {"kind": "alpha", "rings": 2}),
        ("pyrenoid_diatom_marine_ccm", "Marine Diatom Carbon-Concentrating Pyrenoid Core", "organelles", "muted_ochre", ["diatom", "pyrenoid", "ocean_carbon"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_o2_exclusion_wall", "Oxygen-Excluding Protein Facet Suppressing Oxygenation", "organelles", "terracotta", ["o2_exclusion", "anti_photorespiration", "carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_minimal_shell", "Minimal Synthetic 4-Gene Alpha-Carboxysome Shell", "organelles", "dusty_plum", ["minimal_carboxysome", "synthetic_biology", "ccm"], ["GO:0031470"], {"kind": "alpha", "rings": 1}),
        ("pyrenoid_lcib_co2_recapture", "Pyrenoid LCIB/LCIC Peripheral CO2-Recapture Ring", "organelles", "slate_blue", ["lcib", "co2_recapture", "pyrenoid"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_ccmo_ccmp_gated", "Gated Tandem-Hexamer CcmP Pore Transport Shell", "receptors-membranes", "slate_blue", ["ccmp", "gated_pore", "carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_high_co2_sparse", "High-CO2 Acclimated Sparse-Packing Carboxysome", "organelles", "lab_graphite", ["high_co2", "carboxysome_regulation", "ccm"], ["GO:0031470"], {"kind": "alpha", "rings": 1}),
        ("pyrenoid_fission_division", "Mitotic Pyrenoid Starch-Plate Partitioning Core", "organelles", "muted_ochre", ["pyrenoid_division", "starch_plate", "algae"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_bica_sbta_coupled", "BicA/SbtA Bicarbonate-Pump-Coupled Carboxysome", "signaling-arrows", "sage_teal", ["bica", "sbta", "bicarbonate_uptake", "ccm"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
        ("carboxysome_mcdn_positioning", "McdA/McdB Cytoskeletal-Positioned Carboxysome", "organelles", "dusty_plum", ["mcda_mcdb", "organelle_positioning", "carboxysome"], ["GO:0031470"], {"kind": "alpha", "rings": 2}),
        ("pyrenoid_engineered_arabidop", "Engineered Proto-Pyrenoid Condensate in Land Plant", "organelles", "sage_teal", ["proto_pyrenoid", "synthetic_ccm", "plant_eng"], ["GO:0009542"], {"kind": "pyrenoid"}),
        ("carboxysome_ocean_primary_prod", "Global Ocean Cyanobacterial Carboxysome Carbon Sink", "organelles", "slate_blue", ["primary_production", "climate_bio", "carboxysome"], ["GO:0031470"], {"kind": "beta", "rings": 2}),
    ]),
    (render_12_carbon_isotope_flux, [
        ("curve_farquhar_aci_vcmax", "Farquhar A-Ci Curve: Vcmax, Jmax & TPU Phases", "signaling-arrows", "sage_teal", ["a_ci_curve", "vcmax", "jmax", "farquhar"], ["GO:0015979"], {"mode": "aci"}),
        ("curve_light_response_aq", "Photosynthetic Light-Response (A-Q) Quantum Yield", "signaling-arrows", "muted_ochre", ["light_response", "quantum_yield", "lcp"], ["GO:0015979"], {"mode": "light"}),
        ("curve_c3_vs_c4_aci_compare", "C4 Steep Saturation vs C3 A-Ci Response Curve", "signaling-arrows", "sage_teal", ["c3_vs_c4", "co2_compensation", "a_ci"], ["GO:0009760"], {"mode": "c3_vs_c4"}),
        ("curve_c3_c4_thermal_opt", "C3 vs C4 Photosynthetic Thermal Optimum Curves", "signaling-arrows", "terracotta", ["thermal_optimum", "climate_warming", "c3_c4"], ["PECO:0007027"], {"mode": "temp_opt"}),
        ("curve_delta13c_isotope_dist", "Delta-13C Carbon Isotope Fractionation (C3 vs C4 vs CAM)", "signaling-arrows", "dusty_plum", ["delta_13c", "isotope_fractionation", "paleoecology"], ["GO:0015979"], {"mode": "isotope"}),
        ("curve_aci_drought_stomatal", "Drought-Depressed Mesophyll-Limited A-Ci Curve", "signaling-arrows", "terracotta", ["drought_aci", "stomatal_limitation", "vcmax"], ["PECO:0007404"], {"mode": "aci"}),
        ("curve_light_photoinhibition", "High-Irradiance Photoinhibition Light-Response Curve", "signaling-arrows", "terracotta", ["photoinhibition", "excess_light", "a_q_curve"], ["GO:0010207"], {"mode": "light"}),
        ("curve_c3_c4_low_co2_adv", "Low-CO2 Glacial-Era C4 Competitive Advantage Curve", "signaling-arrows", "slate_blue", ["paleo_co2", "c4_expansion", "compensation_point"], ["GO:0009760"], {"mode": "c3_vs_c4"}),
        ("curve_heat_acclimation_topt", "Heat-Acclimated Shifted Thermal Optimum Curve", "signaling-arrows", "muted_ochre", ["thermal_acclimation", "climate_resilience", "photosynthesis"], ["PECO:0007027"], {"mode": "temp_opt"}),
        ("curve_delta13c_wue_proxy", "Leaf Delta-13C Intrinsic Water-Use-Efficiency Proxy", "signaling-arrows", "slate_blue", ["intrinsic_wue", "delta_13c", "breeding"], ["TO:0001010"], {"mode": "isotope"}),
        ("curve_aci_nitrogen_vcmax", "High-Nitrogen Elevated Vcmax & Jmax A-Ci Curve", "signaling-arrows", "sage_teal", ["leaf_nitrogen", "vcmax", "fertilization"], ["PECO:0007102"], {"mode": "aci"}),
        ("curve_shade_low_lcp_aq", "Shade-Plant Low Light-Compensation-Point Curve", "signaling-arrows", "sage_teal", ["shade_tolerance", "lcp", "dark_respiration"], ["GO:0015979"], {"mode": "light"}),
        ("curve_c3_c4_elevated_co2", "Elevated-CO2 C3 Fertilization Catch-Up Response", "signaling-arrows", "dusty_plum", ["co2_fertilization", "face_experiment", "c3_c4"], ["PECO:0007152"], {"mode": "c3_vs_c4"}),
        ("curve_alpine_cold_topt", "Alpine Cold-Adapted Low-Temperature Optimum Curve", "signaling-arrows", "slate_blue", ["alpine_plant", "cold_photosynthesis", "topt"], ["PECO:0007036"], {"mode": "temp_opt"}),
        ("curve_delta13c_soil_organic", "Soil Organic Matter C3/C4 Delta-13C Turnover Profile", "signaling-arrows", "muted_ochre", ["soil_carbon", "delta_13c", "isotope_tracing"], ["ENVO:00001998"], {"mode": "isotope"}),
        ("curve_aci_tpu_cold_limit", "Cold-Induced TPU Plateau Limitation on A-Ci Curve", "signaling-arrows", "slate_blue", ["tpu", "phosphate_limitation", "a_ci"], ["GO:0015979"], {"mode": "aci"}),
        ("curve_sun_high_amax_aq", "Sun-Canopy High Light-Saturated Assimilation Curve", "signaling-arrows", "muted_ochre", ["sun_leaf", "amax", "light_saturation"], ["GO:0015979"], {"mode": "light"}),
        ("curve_c3_c4_transpiration_eff", "C4 vs C3 Assimilation-to-Conductance Efficiency", "signaling-arrows", "sage_teal", ["stomatal_conductance", "wue", "c4_advantage"], ["TO:0001010"], {"mode": "c3_vs_c4"}),
        ("curve_tropical_canopy_heat", "Tropical Forest Canopy Near-Thermal-Threshold Curve", "signaling-arrows", "terracotta", ["tropical_forest", "thermal_threshold", "climate_bio"], ["ENVO:01000228"], {"mode": "temp_opt"}),
        ("curve_delta13c_cam_shift", "Facultative CAM Seasonal Delta-13C Intermediate Shift", "signaling-arrows", "sage_teal", ["cam_isotope", "delta_13c", "drought_plasticity"], ["GO:0009762"], {"mode": "isotope"}),
        ("curve_aci_gamma_star_shift", "Temperature-Sensitive CO2 Compensation Point Gamma*", "signaling-arrows", "terracotta", ["gamma_star", "photorespiration", "a_ci"], ["GO:0009853"], {"mode": "aci"}),
        ("curve_fluctuating_light_induc", "Light-Induction Kinetics After Sunfleck Exposure", "signaling-arrows", "dusty_plum", ["sunfleck", "photosynthetic_induction", "canopy"], ["GO:0015979"], {"mode": "light"}),
        ("curve_c3_c4_quantum_temp", "Temperature Crossover of C3 vs C4 Quantum Yield", "signaling-arrows", "muted_ochre", ["quantum_yield_crossover", "c3_c4_biogeography", "climate"], ["GO:0009760"], {"mode": "c3_vs_c4"}),
        ("curve_rubisco_activase_topt", "RuBisCO Activase Thermal-Inactivation Dropoff Curve", "signaling-arrows", "dusty_plum", ["rubisco_activase", "heat_inactivation", "topt"], ["GO:0016984"], {"mode": "temp_opt"}),
        ("curve_delta18o_transpiration", "Dual Delta-13C / Delta-18O Leaf Gas-Exchange Signature", "signaling-arrows", "lab_graphite", ["delta_18o", "stomatal_conductance", "isotopes"], ["GO:0015979"], {"mode": "isotope"}),
    ]),
    (render_13_stomatal_guard_cells, [
        ("stoma_dicot_wide_open", "Turgid Dicot Kidney Guard Cells (Wide-Open Pore)", "cells-immune", "sage_teal", ["stomata", "guard_cells", "turgor", "open_pore"], ["PO:0002000"], {"shape": "kidney", "aperture": 9.8, "ion_dir": "in"}),
        ("stoma_dicot_closed_aba", "ABA-Closed Flaccid Dicot Stomatal Guard Cells", "cells-immune", "terracotta", ["stomatal_closure", "aba", "drought_response"], ["GO:0090332"], {"shape": "kidney", "aperture": 0.8, "ion_dir": "out"}),
        ("stoma_dicot_partial_open", "Partially Open Diurnal Regulating Stomatal Complex", "cells-immune", "sage_teal", ["stomatal_aperture", "gas_exchange", "guard_cell"], ["PO:0002000"], {"shape": "kidney", "aperture": 4.8, "ion_dir": "in"}),
        ("stoma_grass_dumbbell_open", "Poaceae Grass Dumbbell Guard Cells & Subsidiary Pair", "cells-immune", "sage_teal", ["dumbbell_guard_cell", "grass_stomata", "subsidiary_cell"], ["PO:0000293"], {"shape": "dumbbell", "aperture": 7.5, "subsidiary": True, "ion_dir": "in"}),
        ("stoma_blue_light_phototropin", "Blue-Light Phototropin H+-ATPase Opening Activation", "signaling-arrows", "slate_blue", ["phototropin", "blue_light", "h_atpase", "stomata"], ["GO:0010119"], {"shape": "kidney", "aperture": 8.6, "ion_dir": "in"}),
        ("stoma_slac1_anion_efflux", "OST1-SLAC1 Anion Efflux Depolarization & Closure", "receptors-membranes", "terracotta", ["slac1", "ost1", "anion_channel", "stomata"], ["GO:0090332"], {"shape": "kidney", "aperture": 1.2, "ion_dir": "out"}),
        ("stoma_kat1_k_influx_turgor", "KAT1 Potassium-Influx Osmotic Turgor Swelling", "receptors-membranes", "slate_blue", ["kat1", "potassium_channel", "turgor"], ["GO:0010119"], {"shape": "kidney", "aperture": 9.2, "ion_dir": "in"}),
        ("stoma_grass_dumbbell_closed", "Rapidly Closed Grass Dumbbell Stomatal Complex", "cells-immune", "muted_ochre", ["grass_stomata", "fast_kinetics", "wue"], ["PO:0000293"], {"shape": "dumbbell", "aperture": 1.0, "subsidiary": True, "ion_dir": "out"}),
        ("stoma_radial_microfibrils", "Radial Cellulose Microfibril Hoops Guiding Pore Bowing", "cells-immune", "sage_teal", ["cellulose_microfibrils", "biomechanics", "guard_cell"], ["PO:0000293"], {"shape": "kidney", "aperture": 7.4, "subsidiary": False}),
        ("stoma_high_co2_ht1_closure", "Elevated-CO2 HT1/MPK12-Triggered Stomatal Narrowing", "signaling-arrows", "dusty_plum", ["co2_sensing", "ht1", "stomatal_closure"], ["PECO:0007152"], {"shape": "kidney", "aperture": 2.4, "ion_dir": "out"}),
        ("stoma_pamp_fls2_immunity", "Stomatal Immunity: PAMP-Triggered Closure Against Bacteria", "cells-immune", "terracotta", ["stomatal_immunity", "fls2", "pti", "pathogen_entry"], ["GO:0042742"], {"shape": "kidney", "aperture": 1.0, "ion_dir": "out"}),
        ("stoma_maize_subsidiary_pump", "Maize Subsidiary-Cell Rapid K+ Reciprocal Turgor Shuttle", "cells-immune", "muted_ochre", ["maize_stomata", "subsidiary_cell", "k_shuttle"], ["NCBITaxon:4577"], {"shape": "dumbbell", "aperture": 8.4, "subsidiary": True, "ion_dir": "in"}),
        ("stoma_vpd_hydraulic_closure", "High Vapor-Pressure-Deficit (VPD) Hydraulic Closure", "signaling-arrows", "terracotta", ["vpd", "hydraulic_feedback", "transpiration"], ["GO:0090332"], {"shape": "kidney", "aperture": 2.0, "ion_dir": "out"}),
        ("stoma_red_light_mesophyll", "Red-Light Mesophyll-Coupled Stomatal Opening", "signaling-arrows", "muted_ochre", ["red_light", "mesophyll_signal", "stomata"], ["GO:0010119"], {"shape": "kidney", "aperture": 6.8, "ion_dir": "in"}),
        ("stoma_epf1_spacing_control", "EPF1/EPF2 Reduced-Density Water-Saving Stomatal Complex", "cells-immune", "sage_teal", ["epf1", "stomatal_density", "drought_crop"], ["PO:0002000"], {"shape": "kidney", "aperture": 5.2, "subsidiary": True}),
        ("stoma_rice_dumbbell_heat", "Heat-Cooling Transpiring Rice Dumbbell Stoma", "cells-immune", "slate_blue", ["rice_stomata", "evaporative_cooling", "heat"], ["NCBITaxon:4530"], {"shape": "dumbbell", "aperture": 9.5, "subsidiary": True, "ion_dir": "in"}),
        ("stoma_coronatine_reopen", "Bacterial Coronatine Toxin Forced Stomatal Reopening", "cells-immune", "dusty_plum", ["coronatine", "pseudomonas", "ja_mimic", "stomata"], ["GO:0009405"], {"shape": "kidney", "aperture": 8.2, "ion_dir": "in"}),
        ("stoma_starch_malate_dawn", "Dawn Guard-Cell Starch Breakdown to Osmotic Malate", "organelles", "muted_ochre", ["guard_cell_starch", "malate", "bam1"], ["GO:0010119"], {"shape": "kidney", "aperture": 6.4, "ion_dir": "in"}),
        ("stoma_ca2_oscillation_close", "Cytosolic Ca2+ Oscillation-Driven Stomatal Closure", "signaling-arrows", "dusty_plum", ["ca2_signaling", "cpk", "stomatal_closure"], ["GO:0090332"], {"shape": "kidney", "aperture": 1.6, "ion_dir": "out"}),
        ("stoma_wheat_dumbbell_mid", "Wheat Flag-Leaf Partially Open Dumbbell Stoma", "cells-immune", "muted_ochre", ["wheat_stomata", "poaceae", "gas_exchange"], ["NCBITaxon:4565"], {"shape": "dumbbell", "aperture": 5.0, "subsidiary": True, "ion_dir": "in"}),
        ("stoma_aquaporin_pip2_flux", "Guard-Cell PIP2;1 Aquaporin Rapid H2O Influx", "receptors-membranes", "slate_blue", ["aquaporin", "pip2", "water_permeability"], ["GO:0010119"], {"shape": "kidney", "aperture": 9.0, "ion_dir": "in"}),
        ("stoma_nocturnal_cam_open", "Nocturnal Dark-Opening CAM Succulent Stomata", "cells-immune", "slate_blue", ["cam_stomata", "nocturnal_opening", "pepc"], ["GO:0009762"], {"shape": "kidney", "aperture": 7.6, "ion_dir": "in"}),
        ("stoma_ozone_ros_closure", "Ozone-Induced Apoplastic ROS Stomatal Closure", "signaling-arrows", "terracotta", ["ozone", "rbohd", "ros_signaling", "stomata"], ["PECO:0007339"], {"shape": "kidney", "aperture": 1.5, "ion_dir": "out"}),
        ("stoma_barley_dumbbell_drought", "Barley Drought-Closed Dumbbell Guard-Cell Pair", "cells-immune", "terracotta", ["barley", "drought_tolerance", "dumbbell_stomata"], ["PO:0000293"], {"shape": "dumbbell", "aperture": 0.9, "subsidiary": True, "ion_dir": "out"}),
        ("stoma_blinker_synthetic_opt", "Optogenetic BLINK1 Accelerated Stomatal Kinetics", "receptors-membranes", "dusty_plum", ["blink1", "optogenetics", "wue_engineering"], ["GO:0010119"], {"shape": "kidney", "aperture": 8.0, "subsidiary": False, "ion_dir": "in"}),
    ]),
    (render_14_plant_cell_wall_fibrils, [
        ("cellwall_primary_cellulose", "Primary Plant Cell Wall Cellulose-Xyloglucan Matrix", "receptors-membranes", "sage_teal", ["primary_cell_wall", "cellulose", "xyloglucan"], ["GO:0009505"], {"wall": "primary", "n_fib": 5}),
        ("cellwall_secondary_lignin", "Secondary Lignified S1/S2/S3 Polylamellate Cell Wall", "receptors-membranes", "muted_ochre", ["secondary_cell_wall", "lignin", "s2_layer"], ["GO:0009834"], {"wall": "secondary", "n_fib": 5}),
        ("cellwall_csc_rosette_mt", "Plasma-Membrane Cellulose Synthase (CSC) Hexamer Rosette", "receptors-membranes", "slate_blue", ["cesa", "cellulose_synthase", "microtubule_track"], ["GO:0010330"], {"wall": "csc_synthase", "n_fib": 4}),
        ("cellwall_pectin_ca2_eggbox", "Pectin Homogalacturonan Ca2+ Egg-Box Crosslink Gel", "proteins-molecules", "dusty_plum", ["pectin", "homogalacturonan", "calcium_eggbox"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_expansin_acid_growth", "Acid-Growth Expansin Loosening Cellulose Tethers", "receptors-membranes", "terracotta", ["expansin", "acid_growth", "cell_elongation"], ["GO:0009828"], {"wall": "primary", "n_fib": 4}),
        ("cellwall_xylem_wood_lignin", "Woody Xylem Fiber Guaiacyl-Syringyl Lignin Matrix", "receptors-membranes", "terracotta", ["lignification", "wood_fiber", "secondary_wall"], ["GO:0009809"], {"wall": "secondary", "n_fib": 6}),
        ("cellwall_csc_csi1_coupling", "CSI1-Coupled Cellulose Synthase Tracking Cortical MT", "receptors-membranes", "sage_teal", ["csi1", "cortical_microtubule", "cesa_rosette"], ["GO:0030244"], {"wall": "csc_synthase", "n_fib": 5}),
        ("cellwall_pme_demethylester", "Pectin Methylesterase (PME) Wall Stiffening Gel", "proteins-molecules", "muted_ochre", ["pme", "pectin_stiffness", "morphogenesis"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_grass_arabinoxylan", "Poaceae Grass Type-II Arabinoxylan-Ferulate Wall", "receptors-membranes", "muted_ochre", ["type_ii_wall", "arabinoxylan", "monocot_wall"], ["GO:0009505"], {"wall": "primary", "n_fib": 6}),
        ("cellwall_biofuel_recalcitrance", "Lignocellulosic Biomass Enzymatic Recalcitrance Wall", "receptors-membranes", "lab_graphite", ["lignocellulose", "biofuel", "saccharification"], ["GO:0009834"], {"wall": "secondary", "n_fib": 4}),
        ("cellwall_cesa_secondary_scw", "Secondary-Wall CESA4/7/8 Thick-Fibril Biosynthesis", "receptors-membranes", "terracotta", ["cesa4_7_8", "secondary_wall", "cellulose"], ["GO:0009834"], {"wall": "csc_synthase", "n_fib": 6}),
        ("cellwall_rgii_borate_dimer", "Rhamnogalacturonan-II Borate Diester Pectin Network", "proteins-molecules", "slate_blue", ["rg_ii", "boron", "pectin_crosslink"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_feronia_integrity", "Cell-Wall Integrity (CWI) Mechanosensing Interface", "receptors-membranes", "dusty_plum", ["feronia", "cwi", "mechanosensing"], ["GO:0009505"], {"wall": "primary", "n_fib": 5}),
        ("cellwall_tension_wood_g_layer", "Tension Wood Gelatinous (G-Layer) Crystalline Cellulose", "receptors-membranes", "sage_teal", ["tension_wood", "g_layer", "biomechanics"], ["GO:0009834"], {"wall": "secondary", "n_fib": 5}),
        ("cellwall_udpg_susy_channel", "Sucrose-Synthase UDP-Glucose Channeling to CSC Rosette", "receptors-membranes", "muted_ochre", ["udp_glucose", "susy", "cellulose_synthesis"], ["GO:0030244"], {"wall": "csc_synthase", "n_fib": 4}),
        ("cellwall_middle_lamella_pect", "Ca2+-Pectate Middle Lamella Cell-to-Cell Adhesion", "proteins-molecules", "sage_teal", ["middle_lamella", "cell_adhesion", "pectin"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_extensin_hrgp_net", "Hydroxyproline-Rich Extensin Defense Crosslinked Wall", "receptors-membranes", "terracotta", ["extensin", "hrgp", "pathogen_barrier"], ["GO:0009505"], {"wall": "primary", "n_fib": 6}),
        ("cellwall_suberin_cork_lamella", "Suberin-Aliphatic Polyaromatic Barrier Cell Wall", "receptors-membranes", "terracotta", ["suberin", "cork", "waterproofing"], ["GO:0009834"], {"wall": "secondary", "n_fib": 6}),
        ("cellwall_csc_vesicle_exocyt", "Golgi-to-Plasma-Membrane CSC Exocytic Insertion", "receptors-membranes", "dusty_plum", ["csc_trafficking", "exocytosis", "cell_wall"], ["GO:0030244"], {"wall": "csc_synthase", "n_fib": 5}),
        ("cellwall_fruit_softening_pg", "Polygalacturonase-Mediated Fruit Ripening Pectin Loosening", "proteins-molecules", "terracotta", ["polygalacturonase", "fruit_softening", "pectin"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_anisotropic_hoop", "Transverse Microfibril Hoop Guiding Axial Cell Growth", "receptors-membranes", "slate_blue", ["anisotropic_growth", "hoop_stress", "microfibril"], ["GO:0009826"], {"wall": "primary", "n_fib": 4}),
        ("cellwall_low_lignin_forage", "Reduced-Lignin Engineered Digestible Forage Wall", "receptors-membranes", "sage_teal", ["low_lignin", "forage_quality", "c4h_comt"], ["GO:0009809"], {"wall": "secondary", "n_fib": 4}),
        ("cellwall_isoxaben_csc_block", "Isoxaben Herbicide Cellulose-Synthase Clearance", "receptors-membranes", "lab_graphite", ["isoxaben", "cellulose_inhibitor", "csc"], ["GO:0030244"], {"wall": "csc_synthase", "n_fib": 6}),
        ("cellwall_og_damp_fragments", "Oligogalacturonide (OG) Pectin DAMP Immune Signals", "proteins-molecules", "terracotta", ["oligogalacturonide", "damp", "wak1", "pectin"], ["GO:0009505"], {"wall": "pectin_eggbox"}),
        ("cellwall_cotton_fiber_pure", "Cotton Seed-Trichome Ultra-Pure Cellulose Wall", "receptors-membranes", "slate_blue", ["cotton_fiber", "crystalline_cellulose", "agriculture"], ["GO:0009834"], {"wall": "secondary", "n_fib": 5}),
    ]),
    (render_15_plasmodesmata_channel, [
        ("pd_primary_open_channel", "Primary Open Plasmodesma with Desmotubule & Sleeve", "receptors-membranes", "sage_teal", ["plasmodesmata", "desmotubule", "symplasm"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_callose_closed_sphincter", "Callose-Occluded Closed Plasmodesmal Neck Sphincter", "receptors-membranes", "terracotta", ["callose", "cals", "pd_closure", "defense"], ["GO:0009506"], {"branched": False, "closed": True}),
        ("pd_branched_secondary_h", "Branched Secondary H-Shaped Mature-Leaf Plasmodesma", "receptors-membranes", "sage_teal", ["branched_plasmodesmata", "sink_to_source", "symplasm"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_tf_shr_trafficking", "Non-Cell-Autonomous Transcription Factor (SHR) Trafficking", "signaling-arrows", "dusty_plum", ["short_root", "knotted1", "pd_trafficking"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_sirna_systemic_silencing", "Mobile siRNA/miRNA Intercellular Symplasmic Movement", "dna-rna-crispr", "slate_blue", ["mobile_sirna", "rna_silencing", "plasmodesmata"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_viral_movement_protein", "Plant-Virus Movement Protein Dilating Plasmodesma SEL", "viruses-microbes", "terracotta", ["movement_protein", "tmv", "sel_dilation"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_salicylic_acid_pdpl5", "Salicylic-Acid PDLP5 Callose Closure Against Pathogens", "receptors-membranes", "terracotta", ["pdlp5", "salicylic_acid", "callose_plug"], ["GO:0009506"], {"branched": False, "closed": True}),
        ("pd_beta_glucanase_dilation", "Beta-1,3-Glucanase Callose Hydrolysis & Pore Reopening", "receptors-membranes", "sage_teal", ["beta_1_3_glucanase", "callose_degradation", "pd"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_er_desmotubule_tether", "MCTP-Tethered ER Desmotubule Membrane Contact Site", "receptors-membranes", "slate_blue", ["desmotubule", "mctp", "er_pm_tether"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_chitin_lym2_immune_close", "Chitin-Triggered LYM2 Plasmodesmal Callose Sealing", "cells-immune", "terracotta", ["lym2", "chitin", "fungal_defense", "callose"], ["GO:0009506"], {"branched": True, "closed": True}),
        ("pd_c4_mesophyll_bs_density", "High-Flux C4 Mesophyll-to-Bundle-Sheath Plasmodesma", "receptors-membranes", "sage_teal", ["c4_plasmodesmata", "malate_diffusion", "kranz"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_phloem_ppu_funnel", "Companion-Cell-to-Sieve-Element Branched Pore-Plasmodesma", "receptors-membranes", "muted_ochre", ["ppu", "phloem_loading", "branched_pd"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_bud_dormancy_callose", "Winter Bud-Dormancy Callose Symplasmic Isolation", "receptors-membranes", "lab_graphite", ["bud_dormancy", "ft_isolation", "callose"], ["GO:0009506"], {"branched": False, "closed": True}),
        ("pd_sel_size_exclusion_limit", "Dilated High-SEL Embryonic Meristem Plasmodesma", "receptors-membranes", "sage_teal", ["size_exclusion_limit", "meristem", "symplasm"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_auxin_symplasmic_reflux", "Symplasmic Auxin Diffusion via Open Plasmodesmata", "signaling-arrows", "muted_ochre", ["auxin_diffusion", "symplasm", "plasmodesmata"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_wounding_rapid_callose", "Wound-Induced Rapid Ca2+/ROS Callose Occlusion", "receptors-membranes", "terracotta", ["wound_response", "callose_synthase", "pd_sealing"], ["GO:0009506"], {"branched": True, "closed": True}),
        ("pd_ft_florigen_transport", "FT Florigen Protein Symplasmic Loading Transport", "signaling-arrows", "dusty_plum", ["florigen", "ft_protein", "flowering"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_root_stele_symplasm", "Root Endodermis-Pericycle Symplasmic Solute Bridge", "receptors-membranes", "slate_blue", ["root_symplasm", "nutrient_transport", "pd"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_guard_cell_isolation", "Mature Guard-Cell Symplasmic Isolation & PD Sealing", "cells-immune", "muted_ochre", ["guard_cell_isolation", "symplasmic_domain", "pd"], ["GO:0009506"], {"branched": False, "closed": True}),
        ("pd_heavy_metal_callose_def", "Aluminum/Cadmium Stress Callose-Blocked Plasmodesma", "receptors-membranes", "lab_graphite", ["heavy_metal_stress", "callose", "plasmodesmata"], ["PECO:0007290"], {"branched": False, "closed": True}),
        ("pd_graft_union_secondary", "Graft-Union De Novo Secondary Plasmodesma Formation", "receptors-membranes", "sage_teal", ["grafting", "secondary_pd", "horticulture"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_cotton_fiber_turgor_close", "Cotton Fiber Elongation Transient PD Callose Closure", "receptors-membranes", "slate_blue", ["cotton_fiber", "turgor_isolation", "callose"], ["GO:0009506"], {"branched": False, "closed": True}),
        ("pd_wuschel_sam_mobility", "WUSCHEL Stem-Cell Signal Mobility Across SAM Wall", "signaling-arrows", "dusty_plum", ["wuschel", "sam", "plasmodesmata"], ["GO:0009506"], {"branched": False, "closed": False}),
        ("pd_fungal_effector_hijack", "Fungal Effector Cell-to-Cell Spread via Open PD", "viruses-microbes", "terracotta", ["fungal_effector", "magnaporthe", "pd_spread"], ["GO:0009506"], {"branched": True, "closed": False}),
        ("pd_chilling_reversible_plug", "Cold-Stress Reversible Callose Gating of Symplasm", "receptors-membranes", "slate_blue", ["cold_stress", "callose_gating", "plasmodesmata"], ["PECO:0007036"], {"branched": False, "closed": True}),
    ]),
    (render_16_plant_cell_vacuole_turgor, [
        ("cell_turgid_full_pressure", "Fully Turgid Plant Cell with Outward Turgor Vectors", "cells-immune", "sage_teal", ["turgor_pressure", "plant_cell", "vacuole"], ["GO:0005773"], {"state": "turgid"}),
        ("cell_flaccid_isotonic", "Isotonic Flaccid Plant Cell at Zero Turgor", "cells-immune", "muted_ochre", ["flaccid_cell", "isotonic", "zero_turgor"], ["GO:0005773"], {"state": "flaccid"}),
        ("cell_incipient_plasmolysis", "Incipient Plasmolysis Protoplast Wall-Detachment Onset", "cells-immune", "muted_ochre", ["incipient_plasmolysis", "osmotic_potential", "plant_cell"], ["GO:0005773"], {"state": "incipient"}),
        ("cell_convex_plasmolysis", "Hypertonic Convex Plasmolysis with Hechtian Strands", "cells-immune", "terracotta", ["convex_plasmolysis", "hechtian_strands", "hypertonic"], ["GO:0005773"], {"state": "convex_plasmolysis"}),
        ("cell_concave_plasmolysis", "Concave Plasmolysis Anchored at Wall Plasmodesmata", "cells-immune", "dusty_plum", ["concave_plasmolysis", "wall_adhesion", "osmotic_stress"], ["GO:0005773"], {"state": "concave_plasmolysis"}),
        ("cell_tonoplast_vatpase_pump", "Tonoplast V-ATPase/V-PPase Vacuolar Acidification", "organelles", "slate_blue", ["tonoplast", "v_atpase", "vacuole"], ["GO:0009705"], {"state": "turgid"}),
        ("cell_anthocyanin_vacuole", "Flavonoid & Anthocyanin Pigment-Storing Central Vacuole", "organelles", "dusty_plum", ["anthocyanin", "vacuole", "floral_color"], ["GO:0005773"], {"state": "turgid"}),
        ("cell_salt_osmotic_shrink", "Salinity Hyperosmotic Protoplast Contraction", "cells-immune", "terracotta", ["salinity_stress", "osmotic_shock", "plasmolysis"], ["PECO:0007185"], {"state": "convex_plasmolysis"}),
        ("cell_drought_wilting_flaccid", "Leaf-Wilting Loss-of-Turgor Flaccid Mesophyll Cell", "cells-immune", "muted_ochre", ["wilting", "drought", "flaccid_cell"], ["PECO:0007404"], {"state": "flaccid"}),
        ("cell_hechtian_mechanosense", "Hechtian-Strand Plasma-Membrane-to-Wall Tethers", "receptors-membranes", "slate_blue", ["hechtian_strands", "mechanosensing", "plasmolysis"], ["GO:0005773"], {"state": "convex_plasmolysis"}),
        ("cell_turgor_driven_expansion", "Turgor-Driven Irreversible Plant Cell Wall Expansion", "cells-immune", "sage_teal", ["cell_expansion", "lockhart_equation", "turgor"], ["GO:0009826"], {"state": "turgid"}),
        ("cell_deplasmolysis_recovery", "Rehydration Deplasmolysis Vacuole Recovery State", "cells-immune", "slate_blue", ["deplasmolysis", "rehydration", "recovery"], ["GO:0005773"], {"state": "incipient"}),
        ("cell_protein_storage_vacuole", "Seed Cotyledon Protein-Storage Vacuole (PSV) Cell", "organelles", "muted_ochre", ["psv", "storage_vacuole", "seed_protein"], ["GO:0000322"], {"state": "flaccid"}),
        ("cell_lytic_vacuole_autophagy", "Acidic Lytic Vacuole Autophagic Recycling Cell", "organelles", "dusty_plum", ["lytic_vacuole", "autophagy", "plant_cell"], ["GO:0000326"], {"state": "turgid"}),
        ("cell_freezing_dehydration", "Extracellular-Ice Freeze-Induced Cellular Dehydration", "cells-immune", "slate_blue", ["frost_stress", "freeze_dehydration", "plasmolysis"], ["PECO:0007036"], {"state": "concave_plasmolysis"}),
        ("cell_osmolyte_proline_adjust", "Osmotic-Adjustment Proline-Buffered Turgid Cell", "cells-immune", "sage_teal", ["osmotic_adjustment", "proline", "drought_tolerance"], ["GO:0009414"], {"state": "turgid"}),
        ("cell_heavy_metal_phytochelat", "Vacuolar Phytochelatin-Cadmium Detoxification Cell", "organelles", "lab_graphite", ["phytochelatin", "cadmium_detox", "vacuole"], ["PECO:0007290"], {"state": "flaccid"}),
        ("cell_nitrate_vacuole_storage", "Vacuolar CLCa Nitrate-Storage Osmotic Reservoir", "organelles", "slate_blue", ["nitrate_storage", "clca", "vacuole"], ["GO:0005773"], {"state": "turgid"}),
        ("cell_glucosinolate_myrosinase", "Mustard-Oil Bomb Vacuolar Glucosinolate Defense Cell", "cells-immune", "terracotta", ["glucosinolate", "plant_defense", "vacuole"], ["GO:0005773"], {"state": "incipient"}),
        ("cell_tip_aquaporin_flux", "Tonoplast TIP Aquaporin Rapid Osmotic Equilibration", "receptors-membranes", "slate_blue", ["tip_aquaporin", "tonoplast", "water_transport"], ["GO:0009705"], {"state": "incipient"}),
        ("cell_mimosa_pulvinus_collapse", "Rapid Turgor-Loss Motor Cell (Pulvinus Leaf Folding)", "cells-immune", "dusty_plum", ["pulvinus", "seismonasty", "turgor_collapse"], ["GO:0009606"], {"state": "convex_plasmolysis"}),
        ("cell_cytoplasmic_streaming", "Actin-Myosin XI Peripheral Cytoplasmic Streaming Cell", "cells-immune", "sage_teal", ["cytoplasmic_streaming", "myosin_xi", "plant_cell"], ["GO:0007015"], {"state": "turgid"}),
        ("cell_sucrose_beet_storage", "Sugar-Beet Taproot Vacuolar Sucrose-Accumulating Cell", "organelles", "muted_ochre", ["sugar_beet", "sucrose_vacuole", "crop_storage"], ["GO:0005773"], {"state": "flaccid"}),
        ("cell_extreme_desiccation_fold", "Resurrection-Plant Cytorrhysis Cell-Wall Folding", "cells-immune", "terracotta", ["cytorrhysis", "resurrection_plant", "desiccation"], ["GO:0009414"], {"state": "concave_plasmolysis"}),
        ("cell_hypotonic_wall_resist", "Hypotonic Cell-Wall Mechanical Burst-Resistance State", "cells-immune", "sage_teal", ["hypotonic", "cell_wall_tension", "turgor"], ["GO:0005773"], {"state": "turgid"}),
    ]),
    (render_17_root_tip_zonation, [
        ("root_tip_canonical_zones", "Primary Root Tip Zonation: Cap, Meristem, Elongation & Hairs", "animals-anatomy", "sage_teal", ["root_tip", "ram", "elongation_zone", "root_hairs"], ["PO:0000025"], {"bend": 0.0, "lateral": False}),
        ("root_tip_lateral_primordium", "Pericycle-Derived Lateral Root Primordium Emergence", "animals-anatomy", "terracotta", ["lateral_root", "pericycle", "lbd16", "auxin"], ["PO:0000016"], {"bend": 0.0, "lateral": True}),
        ("root_tip_gravitropic_bend", "Gravitropic Root Bending via Columella Statoliths", "signaling-arrows", "muted_ochre", ["gravitropism", "statolith", "columella", "pin3"], ["GO:0009630"], {"bend": 14.0, "lateral": False}),
        ("root_tip_halotropism_avoid", "Halotropic Salt-Avoidance Asymmetric Root Bending", "signaling-arrows", "terracotta", ["halotropism", "salt_avoidance", "root_tropism"], ["PECO:0007185"], {"bend": -14.0, "lateral": False}),
        ("root_tip_quiescent_center", "Root Apical Meristem & Quiescent Center (WOX5) Niche", "cells-immune", "dusty_plum", ["quiescent_center", "wox5", "stem_cell_niche"], ["PO:0000038"], {"bend": 0.0, "hairs": 4}),
        ("root_tip_phosphate_hairs", "Low-Phosphate Induced Dense Epidermal Root Hairs", "animals-anatomy", "sage_teal", ["root_hairs", "phosphate_foraging", "rhizosphere"], ["PO:0000256"], {"bend": 0.0, "hairs": 8}),
        ("root_tip_hydrotropism_curve", "Hydrotropic Moisture-Seeking Root Tip Curvature", "signaling-arrows", "slate_blue", ["hydrotropism", "miz1", "water_foraging"], ["GO:0010274"], {"bend": 12.0, "lateral": False}),
        ("root_tip_border_cells_mucil", "Root-Cap Sloughed Border Cells & Mucilage Sheath", "animals-anatomy", "muted_ochre", ["border_cells", "mucilage", "rhizosphere_defense"], ["PO:0020123"], {"bend": 0.0, "hairs": 5}),
        ("root_tip_auxin_lateral_init", "Auxin-Oscillation Primed Lateral Root Founder Zone", "animals-anatomy", "terracotta", ["root_clock", "lateral_root", "auxin"], ["PO:0000016"], {"bend": 0.0, "lateral": True}),
        ("root_tip_thigmotropism_rock", "Thigmotropic Obstacle-Avoidance Root Tip Deflection", "signaling-arrows", "lab_graphite", ["thigmotropism", "mechanical_impedance", "root"], ["GO:0009652"], {"bend": -12.0, "lateral": False}),
        ("root_tip_elongation_acid", "Acid-Growth Rapid Cell Elongation Zone Profile", "animals-anatomy", "sage_teal", ["elongation_zone", "root_growth", "expansin"], ["PO:0020125"], {"bend": 0.0, "hairs": 6}),
        ("root_tip_stele_provascular", "Root Tip Central Provascular Xylem-Phloem Stele", "animals-anatomy", "slate_blue", ["stele", "provascular", "root_anatomy"], ["PO:0025197"], {"bend": 0.0, "hairs": 5}),
        ("root_tip_ethylene_short_hair", "Ethylene-Induced Compact Root & Ectopic Root Hairs", "animals-anatomy", "dusty_plum", ["ethylene", "root_hair_induction", "soil_compaction"], ["PO:0000256"], {"bend": 0.0, "hairs": 8}),
        ("root_tip_aluminum_toxicity", "Aluminum-Toxicity Distal Transition-Zone Root Arrest", "animals-anatomy", "terracotta", ["aluminum_toxicity", "acid_soil", "malate_efflux"], ["PECO:0007290"], {"bend": -10.0, "lateral": False}),
        ("root_tip_crown_nodal_cereal", "Cereal Adventitious Crown-Root Tip Architecture", "animals-anatomy", "muted_ochre", ["crown_root", "maize_root", "monocot"], ["PO:0000043"], {"bend": 0.0, "lateral": True}),
        ("root_tip_deep_steep_cheap", "Steep-Cheap-Deep Drought-Foraging Primary Root", "animals-anatomy", "sage_teal", ["steep_cheap_deep", "drought_root", "breeding"], ["TO:0000227"], {"bend": 0.0, "hairs": 4}),
        ("root_tip_strigolactone_arch", "Strigolactone-Regulated Lateral Root Architecture", "animals-anatomy", "dusty_plum", ["strigolactone", "root_architecture", "nutrient"], ["PO:0000016"], {"bend": 0.0, "lateral": True}),
        ("root_tip_nematode_syncytium", "Root-Knot & Cyst Nematode Invasion Target Zone", "viruses-microbes", "terracotta", ["root_nematode", "plant_parasite", "root_tip"], ["PO:0000025"], {"bend": 10.0, "lateral": False}),
        ("root_tip_pgpr_colonization", "Rhizobacteria PGPR Biofilm Root-Elongation Colonization", "viruses-microbes", "sage_teal", ["pgpr", "rhizosphere", "biofertilizer"], ["PO:0000025"], {"bend": 0.0, "hairs": 7}),
        ("root_tip_nitrogen_foraging", "Nitrate-Patch Induced Lateral Root Proliferation", "animals-anatomy", "slate_blue", ["nitrate_foraging", "nrt1_1", "lateral_root"], ["PECO:0007102"], {"bend": 0.0, "lateral": True}),
        ("root_tip_circumnutation", "Helical Circumnutation Soil-Penetration Root Tip", "signaling-arrows", "muted_ochre", ["circumnutation", "soil_penetration", "root_tip"], ["PO:0000025"], {"bend": 13.0, "lateral": False}),
        ("root_tip_meristem_size_ck", "Cytokinin-Auxin Boundary Controlling RAM Meristem Size", "cells-immune", "dusty_plum", ["ram_size", "cytokinin_auxin", "transition_zone"], ["PO:0020147"], {"bend": 0.0, "hairs": 5}),
        ("root_tip_aeroponic_fine_hair", "High-Oxygen Aeroponic Prolific Root-Hair Zone", "animals-anatomy", "slate_blue", ["aeroponics", "root_hairs", "oxygenation"], ["PO:0000256"], {"bend": 0.0, "hairs": 8}),
        ("root_tip_proteoid_cluster", "Cluster-Root Dense Proteoid Phosphate-Mining Tip", "animals-anatomy", "muted_ochre", ["cluster_root", "proteoid", "citrate_exudation"], ["PO:0000025"], {"bend": 0.0, "lateral": True}),
        ("root_tip_cold_slowed_ram", "Low-Temperature Reduced-Mitosis Root Meristem", "animals-anatomy", "slate_blue", ["cold_root", "meristem_arrest", "chilling"], ["PECO:0007036"], {"bend": -9.0, "lateral": False}),
    ]),
    (render_18_casparian_strip_endodermis, [
        ("casparian_tetrarch_dicot", "Tetrarch Dicot Root Cross-Section & Casparian Strip", "animals-anatomy", "sage_teal", ["casparian_strip", "endodermis", "tetrarch_stele"], ["PO:0000252"], {"arms": 4, "pathway": "both"}),
        ("casparian_apoplastic_block", "Apoplastic Solute Diffusion Blocked at Casparian Strip", "signaling-arrows", "terracotta", ["apoplastic_pathway", "casparian_strip", "lignin"], ["GO:0048226"], {"arms": 4, "pathway": "apoplastic_blocked"}),
        ("casparian_symplasmic_route", "Selective Symplasmic Radial Transport Across Endodermis", "signaling-arrows", "slate_blue", ["symplasmic_pathway", "endodermis", "ion_selectivity"], ["PO:0000252"], {"arms": 4, "pathway": "symplasmic"}),
        ("casparian_suberin_lamella", "Secondary Endodermal Suberin Lamellae Impermeable Ring", "receptors-membranes", "muted_ochre", ["suberin_lamella", "endodermis", "salt_barrier"], ["PO:0000252"], {"arms": 4, "pathway": "suberin_lamella"}),
        ("casparian_diarch_arabidopsis", "Arabidopsis Diarch Root Stele & Endodermal Ring", "animals-anatomy", "sage_teal", ["arabidopsis_root", "diarch", "casparian_strip"], ["NCBITaxon:3702"], {"arms": 2, "pathway": "both"}),
        ("casparian_triarch_legume", "Triarch Pea/Legume Root Stele & Casparian Barrier", "animals-anatomy", "sage_teal", ["triarch", "legume_root", "endodermis"], ["PO:0000252"], {"arms": 3, "pathway": "both"}),
        ("casparian_polyarch_monocot", "Polyarch Monocot Maize/Rice Root Stele Cross-Section", "animals-anatomy", "muted_ochre", ["polyarch", "monocot_root", "endodermis"], ["PO:0000252"], {"arms": 6, "pathway": "both"}),
        ("casparian_pentarch_stele", "Pentarch Dicot Root Vascular Cylinder & Endodermis", "animals-anatomy", "slate_blue", ["pentarch", "stele", "root_cross_section"], ["PO:0025197"], {"arms": 5, "pathway": "symplasmic"}),
        ("casparian_na_salt_exclusion", "Endodermal Casparian & Suberin Na+ Salt-Exclusion Filter", "receptors-membranes", "terracotta", ["salt_exclusion", "suberin", "casparian_strip"], ["PECO:0007185"], {"arms": 4, "pathway": "suberin_lamella"}),
        ("casparian_boron_transcellular", "Polar Transcellular BOR1/NIP5;1 Boron Radial Transport", "signaling-arrows", "dusty_plum", ["transcellular_transport", "bor1", "endodermis"], ["PO:0000252"], {"arms": 2, "pathway": "symplasmic"}),
        ("casparian_silicon_lsi1_lsi2", "Rice Polar Lsi1/Lsi2 Silicon Radial Uptake Across Strip", "signaling-arrows", "sage_teal", ["silicon_uptake", "lsi1_lsi2", "rice_root"], ["NCBITaxon:4530"], {"arms": 6, "pathway": "symplasmic"}),
        ("casparian_sgn3_cif_surveil", "SGN3/CIF Peptide Casparian-Strip Integrity Surveillance", "receptors-membranes", "dusty_plum", ["sgn3", "cif_peptide", "barrier_integrity"], ["GO:0048226"], {"arms": 2, "pathway": "apoplastic_blocked"}),
        ("casparian_iron_irt1_plastic", "Iron-Deficiency Suberin-Remodeling Endodermal Plasticity", "animals-anatomy", "terracotta", ["iron_deficiency", "suberin_plasticity", "endodermis"], ["PECO:0007290"], {"arms": 3, "pathway": "suberin_lamella"}),
        ("casparian_cadmium_heavy_block", "Endodermal Heavy-Metal Apoplastic Bypass Blockade", "receptors-membranes", "lab_graphite", ["cadmium_exclusion", "casparian_strip", "phytoremediation"], ["PECO:0007290"], {"arms": 5, "pathway": "apoplastic_blocked"}),
        ("casparian_passage_cell_gap", "Suberin-Free Endodermal Passage Cell Nutrient Gate", "animals-anatomy", "slate_blue", ["passage_cell", "endodermis", "radial_uptake"], ["PO:0000252"], {"arms": 4, "pathway": "symplasmic"}),
        ("casparian_microbiome_suberin", "Root-Microbiome-Modulated Endodermal Suberization", "viruses-microbes", "sage_teal", ["root_microbiome", "suberin", "endodermis"], ["PO:0000252"], {"arms": 3, "pathway": "suberin_lamella"}),
        ("casparian_pericycle_founder", "Stele-Pericycle Pole Facing Xylem Protoxylem Arm", "animals-anatomy", "dusty_plum", ["pericycle", "protoxylem_pole", "lateral_root"], ["PO:0006203"], {"arms": 4, "pathway": "both"}),
        ("casparian_exodermis_double", "Dual Exodermis & Endodermis Apoplastic Root Barrier", "animals-anatomy", "muted_ochre", ["exodermis", "rice_root", "radial_oxygen_loss"], ["PO:0005772"], {"arms": 6, "pathway": "apoplastic_blocked"}),
        ("casparian_drought_aba_suberin", "ABA-Induced Drought Endodermal Suberin Sealing", "receptors-membranes", "terracotta", ["aba_suberin", "drought_root", "water_retention"], ["PECO:0007404"], {"arms": 5, "pathway": "suberin_lamella"}),
        ("casparian_water_backflow_stop", "Root-Pressure Xylem Water-Backflow Prevention Ring", "signaling-arrows", "slate_blue", ["root_pressure", "casparian_strip", "guttation"], ["PO:0000252"], {"arms": 4, "pathway": "apoplastic_blocked"}),
        ("casparian_myb36_casps_domain", "MYB36-CASP1 Membrane-Domain Lignin Polymerization Ring", "receptors-membranes", "sage_teal", ["myb36", "casp1", "lignin_strip"], ["GO:0048226"], {"arms": 2, "pathway": "apoplastic_blocked"}),
        ("casparian_pathogen_stele_def", "Endodermal Lignin-Suberin Shield Blocking Vascular Wilt", "cells-immune", "terracotta", ["vascular_wilt", "fusarium", "endodermal_defense"], ["PO:0000252"], {"arms": 3, "pathway": "suberin_lamella"}),
        ("casparian_potassium_radial", "Potassium Symplasmic Stele Loading Across Endodermis", "signaling-arrows", "slate_blue", ["potassium_uptake", "skor", "stele_loading"], ["PO:0000252"], {"arms": 5, "pathway": "symplasmic"}),
        ("casparian_phosphorus_uptake", "Phosphate Radial Translocation into Central Xylem", "signaling-arrows", "muted_ochre", ["pho1", "phosphate_loading", "xylem_stele"], ["PO:0000252"], {"arms": 6, "pathway": "symplasmic"}),
        ("casparian_secondary_cambium", "Transition to Secondary Vascular Growth Inside Stele", "animals-anatomy", "lab_graphite", ["secondary_growth", "root_stele", "cambium"], ["PO:0025197"], {"arms": 5, "pathway": "both"}),
    ]),
    (render_19_xylem_transpiration_pull, [
        ("xylem_annular_protoxylem", "Annular-Ring Lignified Protoxylem Vessel Element", "animals-anatomy", "slate_blue", ["xylem", "annular_thickening", "protoxylem"], ["PO:0000290"], {"wall": "annular", "embolism": False}),
        ("xylem_helical_spiral_vessel", "Helical-Spiral Stretchable Protoxylem Conduit", "animals-anatomy", "slate_blue", ["helical_xylem", "transpiration_pull", "cohesion_tension"], ["PO:0000290"], {"wall": "helical", "embolism": False}),
        ("xylem_scalariform_ladder", "Scalariform Ladder-Thickened Metaxylem Vessel", "animals-anatomy", "sage_teal", ["scalariform", "metaxylem", "lignin"], ["PO:0000290"], {"wall": "scalariform", "embolism": False}),
        ("xylem_bordered_pit_tracheid", "Bordered-Pit Conifer Tracheid Torus-Margo Valve", "animals-anatomy", "muted_ochre", ["bordered_pit", "tracheid", "torus_margo"], ["PO:0000301"], {"wall": "bordered_pit", "embolism": False}),
        ("xylem_drought_embolism_bubble", "Drought Air-Seeded Xylem Cavitation & Embolism", "signaling-arrows", "terracotta", ["embolism", "cavitation", "air_seeding", "drought"], ["PECO:0007404"], {"wall": "bordered_pit", "embolism": True, "vessels": 2}),
        ("xylem_cohesion_tension_pull", "Cohesion-Tension Continuous H-Bonded Water Column", "signaling-arrows", "slate_blue", ["cohesion_tension", "transpiration_pull", "water_potential"], ["GO:0006833"], {"wall": "helical", "embolism": False, "vessels": 1}),
        ("xylem_pit_detour_bypass", "Inter-Vessel Bordered-Pit Hydraulic Detour Around Embolus", "signaling-arrows", "slate_blue", ["hydraulic_redundancy", "pit_bypass", "xylem"], ["PO:0000290"], {"wall": "bordered_pit", "embolism": True, "vessels": 2}),
        ("xylem_freeze_thaw_cavitation", "Freeze-Thaw Bubble-Expansion Winter Xylem Embolism", "signaling-arrows", "slate_blue", ["freeze_thaw", "winter_embolism", "xylem"], ["PECO:0007036"], {"wall": "scalariform", "embolism": True, "vessels": 2}),
        ("xylem_p50_hydraulic_failure", "P50 Critical Water-Potential Hydraulic Failure Vessel", "animals-anatomy", "terracotta", ["p50", "hydraulic_safety_margin", "forest_mortality"], ["TO:0001010"], {"wall": "annular", "embolism": True, "vessels": 2}),
        ("xylem_wide_liana_conduit", "Wide-Diameter High-Conductance Angiosperm Vessel", "animals-anatomy", "sage_teal", ["hagen_poiseuille", "wide_vessel", "conductance"], ["PO:0000290"], {"wall": "scalariform", "embolism": False, "vessels": 1}),
        ("xylem_narrow_alpine_tracheid", "Narrow Frost-Safe Alpine Conifer Tracheids", "animals-anatomy", "slate_blue", ["narrow_tracheid", "frost_safety", "conifer"], ["PO:0000301"], {"wall": "bordered_pit", "embolism": False, "vessels": 2}),
        ("xylem_tylose_pathogen_plug", "Parenchyma Tylose Occlusion Blocking Vascular Wilt", "cells-immune", "terracotta", ["tylose", "xylem_occlusion", "wilt_defense"], ["PO:0000290"], {"wall": "helical", "embolism": True, "vessels": 2}),
        ("xylem_root_pressure_refill", "Nocturnal Root-Pressure Positive Xylem Refilling", "signaling-arrows", "sage_teal", ["root_pressure", "embolism_refill", "xylem"], ["GO:0006833"], {"wall": "annular", "embolism": False, "vessels": 2}),
        ("xylem_sap_mineral_ascent", "Xylem Sap Nitrate, Calcium & Cytokinin Ascent", "signaling-arrows", "dusty_plum", ["xylem_sap", "mineral_transport", "long_distance"], ["GO:0006833"], {"wall": "scalariform", "embolism": False, "vessels": 2}),
        ("xylem_perforation_plate_flow", "Simple Perforation-Plate Low-Resistance Vessel Junction", "animals-anatomy", "slate_blue", ["perforation_plate", "vessel_element", "xylem"], ["PO:0000290"], {"wall": "helical", "embolism": False, "vessels": 1}),
        ("xylem_redwood_tall_tension", "Tall-Tree Extreme Negative-MPa Tension Column", "signaling-arrows", "sage_teal", ["sequoia", "negative_pressure", "tall_tree_hydraulics"], ["GO:0006833"], {"wall": "bordered_pit", "embolism": False, "vessels": 2}),
        ("xylem_xylella_biofilm_block", "Xylella Bacterial Biofilm Clogging Xylem Vessel", "viruses-microbes", "terracotta", ["xylella", "bacterial_wilt", "xylem_blockage"], ["PO:0000290"], {"wall": "scalariform", "embolism": True, "vessels": 2}),
        ("xylem_implosion_resistant_wall", "Thick Lignified Implosion-Resistant Drought Xylem Wall", "animals-anatomy", "muted_ochre", ["wall_thickness", "implosion_resistance", "lignin"], ["PO:0000290"], {"wall": "annular", "embolism": False, "vessels": 1}),
        ("xylem_ring_porous_oak_spring", "Ring-Porous Hardwood Earlywood Wide Vessel Pair", "animals-anatomy", "muted_ochre", ["ring_porous", "earlywood", "dendrology"], ["PO:0000290"], {"wall": "bordered_pit", "embolism": False, "vessels": 2}),
        ("xylem_diffuse_porous_maple", "Diffuse-Porous Temperate Tree Xylem Conduit Pair", "animals-anatomy", "sage_teal", ["diffuse_porous", "wood_anatomy", "xylem"], ["PO:0000290"], {"wall": "scalariform", "embolism": False, "vessels": 2}),
        ("xylem_pit_membrane_micropore", "Micro-Porous Pit Membrane Air-Seeding Resistance Valve", "receptors-membranes", "slate_blue", ["pit_membrane", "air_seeding", "xylem_safety"], ["PO:0000290"], {"wall": "bordered_pit", "embolism": False, "vessels": 1}),
        ("xylem_leaf_petiole_fuse", "Hydraulic-Fuse Petiole Xylem Vulnerability Segmentation", "signaling-arrows", "terracotta", ["hydraulic_segmentation", "leaf_shedding", "drought"], ["PECO:0007404"], {"wall": "helical", "embolism": True, "vessels": 2}),
        ("xylem_dead_hollow_pcd", "Programmed-Cell-Death Hollow Lignified Xylem Conduit", "animals-anatomy", "lab_graphite", ["xylem_pcd", "vnd6_vnd7", "vessel_differentiation"], ["GO:0010089"], {"wall": "annular", "embolism": False, "vessels": 2}),
        ("xylem_stem_capacitance_exch", "Stem-Capacitance Parenchyma-to-Xylem Water Buffering", "signaling-arrows", "slate_blue", ["stem_capacitance", "water_storage", "hydraulics"], ["GO:0006833"], {"wall": "scalariform", "embolism": False, "vessels": 2}),
        ("xylem_cavitation_acoustic", "Ultrasonic Cavitation-Event Embolized Xylem Conduit", "signaling-arrows", "dusty_plum", ["acoustic_emission", "cavitation_detection", "xylem"], ["PECO:0007404"], {"wall": "annular", "embolism": True, "vessels": 1}),
    ]),
    (render_20_phloem_pressure_flow, [
        ("phloem_munch_source_to_sink", "Munch Pressure-Flow Source-to-Sink Phloem Translocation", "signaling-arrows", "muted_ochre", ["phloem", "munch_hypothesis", "pressure_flow", "sucrose"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_apoplastic_sut_load", "Apoplastic SWEET/SUT1 Active Phloem Sucrose Loading", "receptors-membranes", "terracotta", ["sut1", "sweet", "apoplastic_loading", "phloem"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_symplasmic_polymer", "Symplasmic Polymer-Trapping Raffinose Phloem Loading", "signaling-arrows", "sage_teal", ["polymer_trapping", "raffinose", "symplasmic_loading"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_upward_shoot_sink", "Upward Source-to-Apex / Developing-Fruit Phloem Flow", "signaling-arrows", "sage_teal", ["bidirectional_phloem", "fruit_sink", "translocation"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_callose_forisome_plug", "Wound-Induced P-Protein/Forisome & Callose Sieve Plugging", "receptors-membranes", "terracotta", ["forisome", "p_protein", "callose_plug", "sieve_plate"], ["PO:0000289"], {"dir": "down", "plugged": True}),
        ("phloem_sieve_plate_pores", "Perforated Sieve-Plate Low-Resistance Bulk-Flow Column", "animals-anatomy", "muted_ochre", ["sieve_plate", "sieve_element", "phloem_anatomy"], ["PO:0000289"], {"dir": "down", "plugged": False}),
        ("phloem_companion_cell_atp", "Companion-Cell Enucleate Sieve-Element Metabolic Support", "cells-immune", "sage_teal", ["companion_cell", "sieve_element", "ppu"], ["PO:0000071"], {"dir": "down", "plugged": False}),
        ("phloem_xylem_osmotic_coupling", "Xylem-to-Phloem Lateral Osmotic Turgor Generation", "signaling-arrows", "slate_blue", ["osmotic_influx", "xylem_phloem", "turgor_gradient"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_aphid_stylet_sap", "Phloem High-Pressure Sap & Sieve-Tube Turgor Column", "signaling-arrows", "dusty_plum", ["phloem_sap", "turgor_pressure", "sucrose"], ["PO:0005417"], {"dir": "down", "plugged": False}),
        ("phloem_hlb_citrus_callose", "Huanglongbing Liberibacter Callose-Blocked Sieve Tube", "viruses-microbes", "terracotta", ["citrus_greening", "hlb", "sieve_blockage"], ["PO:0000289"], {"dir": "down", "plugged": True}),
        ("phloem_grain_filling_sink", "Cereal Grain-Filling High-Flux Phloem Unloading", "signaling-arrows", "muted_ochre", ["grain_filling", "sink_strength", "crop_yield"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_tuber_root_unloading", "Symplasmic Root & Tuber Sink Sugar Unloading", "signaling-arrows", "terracotta", ["sink_unloading", "tuberization", "phloem"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_amino_acid_transport", "Long-Distance Glutamine & Asparagine Phloem Remobilization", "signaling-arrows", "slate_blue", ["amino_acid_transport", "aap", "nitrogen_remobilization"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_mobile_mrna_signal", "Long-Distance Phloem Mobile mRNA & Florigen Signaling", "dna-rna-crispr", "dusty_plum", ["mobile_mrna", "ft_florigen", "systemic_signal"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_drought_viscosity_fail", "Drought High-Viscosity Phloem Transport Slowdown", "signaling-arrows", "terracotta", ["phloem_viscosity", "carbon_starvation", "drought"], ["PECO:0007404"], {"dir": "down", "plugged": True}),
        ("phloem_spring_sap_remobilize", "Spring Bud-Break Upward Root-Reserve Phloem Flow", "signaling-arrows", "sage_teal", ["spring_remobilization", "bud_break", "phloem"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_cucurbit_extrastelar", "Cucurbit High-Capacity Extrafascicular Phloem Column", "animals-anatomy", "sage_teal", ["cucurbit", "sieve_tube", "phloem"], ["PO:0005417"], {"dir": "down", "plugged": False}),
        ("phloem_potassium_battery", "Phloem AKT2 Potassium Battery Boosting Sucrose Loading", "receptors-membranes", "slate_blue", ["akt2", "potassium_battery", "phloem_energy"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_hormone_ja_aba_flux", "Systemic ABA & Jasmonate Phloem Long-Distance Signaling", "signaling-arrows", "dusty_plum", ["systemic_signaling", "jasmonate", "phloem"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_cold_girdling_block", "Chilling-Induced Callose Sieve-Plate Flow Arrest", "receptors-membranes", "slate_blue", ["cold_girdling", "callose", "phloem_block"], ["PECO:0007036"], {"dir": "down", "plugged": True}),
        ("phloem_iron_nicotianamine", "Nicotianamine-Chelated Iron & Zinc Phloem Micronutrients", "signaling-arrows", "lab_graphite", ["biofortification", "iron_transport", "phloem"], ["GO:0010232"], {"dir": "up", "plugged": False}),
        ("phloem_nodule_carbon_supply", "Phloem Sucrose Delivery Fueling Root-Nodule Fixation", "signaling-arrows", "muted_ochre", ["nodule_sink", "carbon_supply", "phloem"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_conifer_strasburger", "Gymnosperm Sieve-Cell & Strasburger Albuminous Column", "animals-anatomy", "sage_teal", ["strasburger_cell", "conifer_phloem", "sieve_cell"], ["PO:0005417"], {"dir": "down", "plugged": False}),
        ("phloem_senescence_export", "Autumnal Senescing-Leaf Nutrient Recovery Export", "signaling-arrows", "muted_ochre", ["leaf_senescence", "nutrient_recovery", "phloem"], ["GO:0010232"], {"dir": "down", "plugged": False}),
        ("phloem_herbivore_calcium_seal", "Aphid-Punctured Ca2+-Triggered Forisome Plugging", "cells-immune", "terracotta", ["forisome", "aphid_defense", "phloem_sealing"], ["PO:0000289"], {"dir": "down", "plugged": True}),
    ]),
]


SPECS_PART2: List[Tuple[Callable[[str, int, Dict[str, Any]], List[str]], List[Tuple[str, str, str, str, List[str], List[str], Dict[str, Any]]]]] = [
    (render_21_arbuscular_mycorrhiza, [
        ("amf_cortical_arbuscule", "Arbuscular Mycorrhizal (AM) Branched Cortical Arbuscule", "viruses-microbes", "dusty_plum", ["mycorrhiza", "arbuscule", "glomeromycota", "symbiosis"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("amf_phosphate_lipid_exchange", "Periarbuscular Phosphate-for-Lipid Symbiotic Exchange", "signaling-arrows", "sage_teal", ["pt4_transporter", "fatty_acid", "mycorrhiza"], ["GO:0075328"], {"kind": "am", "depth": 4, "spore": False}),
        ("amf_extraradical_hyphae_web", "Extraradical Mycorrhizal Hyphal Soil-Foraging Web", "viruses-microbes", "muted_ochre", ["extraradical_hyphae", "soil_foraging", "amf"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("ecm_hartig_net_mantle", "Ectomycorrhizal Fungal Mantle & Intercellular Hartig Net", "viruses-microbes", "terracotta", ["ectomycorrhiza", "hartig_net", "forest_symbiosis"], ["GO:0075328"], {"kind": "ecm"}),
        ("amf_strigolactone_branching", "Host Strigolactone-Triggered Hyphal Branching & Entry", "signaling-arrows", "dusty_plum", ["strigolactone", "hyphal_branching", "amf"], ["GO:0075328"], {"kind": "am", "depth": 4, "spore": True}),
        ("amf_rhizophagus_irregularis", "Rhizophagus irregularis Model AM Fungal Arbuscule", "viruses-microbes", "dusty_plum", ["rhizophagus", "arbuscule", "biofertilizer"], ["NCBITaxon:588596"], {"kind": "am", "depth": 4, "spore": True}),
        ("amf_vesicle_lipid_storage", "Intraradical Fungal Lipid-Storage Vesicle & Arbuscule", "viruses-microbes", "muted_ochre", ["fungal_vesicle", "triacylglycerol", "amf"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("ecm_pine_basidiomycete_root", "Conifer Pine-Basidiomycete Ectomycorrhizal Short Root", "viruses-microbes", "muted_ochre", ["conifer", "basidiomycete", "ectomycorrhiza"], ["GO:0075328"], {"kind": "ecm"}),
        ("amf_common_mycorrhizal_net", "Common Mycorrhizal Network Inter-Plant Carbon-P Link", "signaling-arrows", "sage_teal", ["cmn", "wood_wide_web", "mycorrhiza"], ["GO:0075328"], {"kind": "am", "depth": 4, "spore": False}),
        ("amf_nitrogen_ammonium_uptake", "AMT2;3 Mycorrhizal Ammonium & Organic-N Transfer", "signaling-arrows", "slate_blue", ["ammonium_uptake", "amt2", "mycorrhiza"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": False}),
        ("amf_glomalin_soil_aggregate", "AMF Glomalin-Related Soil Carbon Aggregate Stabilization", "viruses-microbes", "terracotta", ["glomalin", "soil_aggregation", "carbon_sequestration"], ["ENVO:00001998"], {"kind": "am", "depth": 4, "spore": True}),
        ("ecm_oak_tuber_mantle", "Hardwood Oak-Ascomycete Ectomycorrhizal Hartig Net", "viruses-microbes", "dusty_plum", ["quercus", "ascomycete", "hartig_net"], ["GO:0075328"], {"kind": "ecm"}),
        ("amf_drought_water_foraging", "Hyphal Water-Transporting Drought-Resilience Arbuscule", "signaling-arrows", "slate_blue", ["drought_tolerance", "hyphal_water", "amf"], ["PECO:0007404"], {"kind": "am", "depth": 4, "spore": True}),
        ("amf_maize_low_p_symbiosis", "Low-Phosphorus Maize Root High-Density Arbuscule", "viruses-microbes", "sage_teal", ["maize", "low_phosphate", "arbuscule"], ["NCBITaxon:4577"], {"kind": "am", "depth": 4, "spore": False}),
        ("amf_rice_ram1_arbuscule", "Rice RAM1-Regulated Fine-Branching Cortical Arbuscule", "viruses-microbes", "sage_teal", ["rice", "ram1", "arbuscule"], ["NCBITaxon:4530"], {"kind": "am", "depth": 3, "spore": False}),
        ("ecm_boreal_forest_n_mining", "Boreal Forest ECM Organic-Nitrogen Mining Mantle", "viruses-microbes", "slate_blue", ["boreal_forest", "organic_nitrogen", "ecm"], ["ENVO:01000250"], {"kind": "ecm"}),
        ("amf_mycoheterotroph_orchid", "Orchid Mycorrhizal Intracellular Peloton Coil", "viruses-microbes", "dusty_plum", ["orchid_mycorrhiza", "peloton", "symbiosis"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("amf_chitin_myc_factor_signal", "Myc-Factor LCO & CO4 Symbiosis Receptor Activation", "signaling-arrows", "terracotta", ["myc_factor", "symrk", "calcium_spiking"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": False}),
        ("amf_arbuscule_senescence", "Programmed Arbuscule Collapse & Cortical Cell Recovery", "viruses-microbes", "lab_graphite", ["arbuscule_turnover", "symbiosis_lifecycle", "amf"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("ecm_dipterocarp_tropical", "Tropical Dipterocarp Ectomycorrhizal Canopy Symbiosis", "viruses-microbes", "sage_teal", ["dipterocarp", "tropical_ecm", "hartig_net"], ["GO:0075328"], {"kind": "ecm"}),
        ("amf_heavy_metal_buffer", "Mycorrhizal Hyphal Heavy-Metal Immobilization Shield", "viruses-microbes", "lab_graphite", ["phytoremediation", "metal_binding", "amf"], ["PECO:0007290"], {"kind": "am", "depth": 4, "spore": True}),
        ("amf_pathogen_priming_mir", "Mycorrhiza-Induced Resistance (MIR) Systemic Priming", "cells-immune", "terracotta", ["mir", "immune_priming", "mycorrhiza"], ["GO:0009627"], {"kind": "am", "depth": 4, "spore": False}),
        ("amf_early_land_plant_rhynie", "Ancestral Devonian Land-Plant Rhynie-Chert Arbuscule", "viruses-microbes", "muted_ochre", ["terrestrialization", "rhynie_chert", "early_mycorrhiza"], ["GO:0075328"], {"kind": "am", "depth": 3, "spore": True}),
        ("ecm_poplar_laccaria_mantle", "Poplar-Laccaria Model Ectomycorrhizal Hartig Net", "viruses-microbes", "sage_teal", ["populus", "laccaria", "ectomycorrhiza"], ["NCBITaxon:3694"], {"kind": "ecm"}),
        ("amf_regenerative_no_till", "No-Till Regenerative-Soil Intact Mycorrhizal Network", "viruses-microbes", "sage_teal", ["no_till", "regenerative_ag", "mycorrhiza"], ["AGRO:00000325"], {"kind": "am", "depth": 4, "spore": True}),
    ]),
    (render_22_rhizobia_root_nodule, [
        ("nodule_soybean_determinate", "Determinate Legume Root Nodule with Leghemoglobin Core", "animals-anatomy", "terracotta", ["root_nodule", "rhizobia", "leghemoglobin", "soybean"], ["PO:0003023"], {"stage": "mature_det"}),
        ("nodule_medicago_indeterminate", "Indeterminate Zoned Root Nodule (Zones I-IV)", "animals-anatomy", "terracotta", ["indeterminate_nodule", "medicago", "nodule_zones"], ["PO:0003023"], {"stage": "indeterminate"}),
        ("nodule_curled_hair_infection", "Curled Root-Hair Shepherd's Crook & Infection Thread", "viruses-microbes", "sage_teal", ["infection_thread", "root_hair_curling", "nod_factor"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_symbiosome_bacteroids", "Infected Nodule Cell Symbiosomes & N2-Fixing Bacteroids", "organelles", "terracotta", ["symbiosome", "bacteroid", "nitrogenase", "nh3"], ["GO:0043662"], {"stage": "symbiosome"}),
        ("nodule_lotus_japonicus_det", "Lotus japonicus Model Determinate Spherical Nodule", "animals-anatomy", "sage_teal", ["lotus_japonicus", "determinate_nodule", "symbiosis"], ["NCBITaxon:34305"], {"stage": "mature_det"}),
        ("nodule_pea_pisum_indet", "Pea Pisum Indeterminate Meristem-Retaining Nodule", "animals-anatomy", "sage_teal", ["pisum", "pea_nodule", "indeterminate"], ["PO:0003023"], {"stage": "indeterminate"}),
        ("nodule_flavonoid_nod_signal", "Root Flavonoid Exudation & Rhizobial Nod-Factor Loop", "signaling-arrows", "muted_ochre", ["flavonoid", "nod_factor", "nfr1_nfr5"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_nitrogenase_mofe_fix", "Bacteroid MoFe Nitrogenase N2-to-NH3 Reduction", "proteins-molecules", "slate_blue", ["nitrogenase", "biological_n_fixation", "bacteroid"], ["GO:0009399"], {"stage": "symbiosome"}),
        ("nodule_ureide_export_soybean", "Determinate Nodule Ureide (Allantoin) Xylem Export", "signaling-arrows", "slate_blue", ["ureide", "allantoin", "nitrogen_export"], ["PO:0003023"], {"stage": "mature_det"}),
        ("nodule_amide_export_alfalfa", "Indeterminate Alfalfa Nodule Asparagine/Amide Export", "signaling-arrows", "slate_blue", ["asparagine", "amide_export", "alfalfa"], ["PO:0003023"], {"stage": "indeterminate"}),
        ("nodule_cortical_primordium", "SymRK/CCaMK Calcium-Spiking Cortical Nodule Primordium", "signaling-arrows", "dusty_plum", ["ccamk", "nin_tf", "nodule_organogenesis"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_oxygen_diffusion_bar", "Leghemoglobin Microaerobic O2 Buffering in Symbiosome", "organelles", "terracotta", ["leghemoglobin", "oxygen_barrier", "nitrogenase"], ["GO:0043662"], {"stage": "symbiosome"}),
        ("nodule_autoregulation_aon", "CLE-SUNN Autoregulation of Nodulation (AON) Feedback", "signaling-arrows", "dusty_plum", ["aon", "cle_peptide", "nodule_number"], ["PO:0003023"], {"stage": "mature_det"}),
        ("nodule_clover_trifolium_indet", "Clover Cover-Crop Indeterminate N-Fixing Nodule", "animals-anatomy", "sage_teal", ["clover", "cover_crop", "green_manure"], ["PO:0003023"], {"stage": "indeterminate"}),
        ("nodule_crack_entry_peanut", "Intercellular Crack-Entry Arachis Rhizobia Invasion", "viruses-microbes", "muted_ochre", ["crack_entry", "peanut", "rhizobia"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_ncr_peptide_bacteroid", "Host NCR-Peptide Terminal Bacteroid Differentiation", "organelles", "dusty_plum", ["ncr_peptide", "bacteroid", "endoreduplication"], ["GO:0043662"], {"stage": "symbiosome"}),
        ("nodule_frankia_actinorhizal", "Actinorhizal Alder-Frankia Nitrogen-Fixing Root Nodule", "animals-anatomy", "muted_ochre", ["frankia", "actinorhizal", "alder_nodule"], ["PO:0003023"], {"stage": "mature_det"}),
        ("nodule_nitrate_inhibition", "High-Soil-Nitrate Suppression of Indeterminate Nodule", "animals-anatomy", "lab_graphite", ["nitrate_inhibition", "nlp_tf", "nodulation"], ["PECO:0007102"], {"stage": "indeterminate"}),
        ("nodule_cereal_bnf_engineering", "Engineered Cereal Root-Hair Symbiosis Pathway Target", "viruses-microbes", "slate_blue", ["cereal_bnf", "synthetic_symbiosis", "zero_fertilizer"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_malate_dicarboxylate", "Peribacteroid Dicarboxylate Malate Carbon Supply", "signaling-arrows", "muted_ochre", ["dicarboxylate", "malate", "symbiosome_metabolism"], ["GO:0043662"], {"stage": "symbiosome"}),
        ("nodule_common_bean_phaseolus", "Phaseolus Common-Bean Determinate Fixation Nodule", "animals-anatomy", "terracotta", ["phaseolus", "bean_nodule", "agriculture"], ["PO:0003023"], {"stage": "mature_det"}),
        ("nodule_vicia_faba_indet", "Faba Bean Vicia High-Fixation Indeterminate Nodule", "animals-anatomy", "sage_teal", ["vicia_faba", "faba_bean", "n_fixation"], ["PO:0003023"], {"stage": "indeterminate"}),
        ("nodule_rhizobium_exopoly", "Rhizobial Exopolysaccharide (EPS) Infection-Thread Shield", "viruses-microbes", "dusty_plum", ["eps", "epr3", "infection_thread"], ["GO:0009877"], {"stage": "infection_thread"}),
        ("nodule_senescence_proteolysis", "Nodule Senescence Symbiosome Lysis & N Recycling", "organelles", "lab_graphite", ["nodule_senescence", "proteolysis", "symbiosome"], ["GO:0043662"], {"stage": "symbiosome"}),
        ("nodule_low_carbon_fertilizer", "Biological N2 Fixation Displacing Haber-Bosch Emissions", "animals-anatomy", "sage_teal", ["climate_bio", "n2o_reduction", "biological_n_fixation"], ["AGRO:00000325"], {"stage": "mature_det"}),
    ]),
    (render_23_floral_abcde_whorls, [
        ("floral_abcde_wildtype_4mer", "Wild-Type Tetramerous (4-Mer) Arabidopsis Floral Whorls", "animals-anatomy", "sage_teal", ["abcde_model", "floral_whorls", "arabidopsis"], ["PO:0009046"], {"mer": 4, "mutant": "wt"}),
        ("floral_abcde_a_mutant_ap2", "Class-A Mutant (ap2): Carpel-Stamen-Stamen-Carpel", "animals-anatomy", "terracotta", ["class_a_mutant", "ap2", "homeotic_flower"], ["GO:0048437"], {"mer": 4, "mutant": "a_mut"}),
        ("floral_abcde_b_mutant_ap3", "Class-B Mutant (ap3/pi): Sepal-Sepal-Carpel-Carpel", "animals-anatomy", "sage_teal", ["class_b_mutant", "ap3_pi", "homeotic_flower"], ["GO:0048437"], {"mer": 4, "mutant": "b_mut"}),
        ("floral_abcde_c_mutant_ag", "Class-C Mutant (agamous): Indeterminate Nested Petals", "animals-anatomy", "dusty_plum", ["agamous", "class_c_mutant", "double_flower"], ["GO:0048437"], {"mer": 4, "mutant": "c_mut"}),
        ("floral_abcde_expression_rings", "ABCDE Concentric Gene-Expression Domain Diagram", "signaling-arrows", "slate_blue", ["abcde_domains", "mads_box", "floral_quartet"], ["GO:0048437"], {"mer": 5, "mutant": "abcde_arc"}),
        ("floral_abcde_pentamerous_wt", "Pentamerous (5-Mer) Rosid Wild-Type Floral Diagram", "animals-anatomy", "dusty_plum", ["pentamerous", "rosid", "floral_diagram"], ["PO:0009046"], {"mer": 5, "mutant": "wt"}),
        ("floral_abcde_monocot_3mer", "Trimerous (3-Mer) Monocot Sliding-Boundary Tepal Whorls", "animals-anatomy", "muted_ochre", ["trimerous", "monocot_flower", "tepal_sliding"], ["PO:0009046"], {"mer": 3, "mutant": "wt"}),
        ("floral_abcde_sep_e_function", "Class-E SEPALLATA Quartet Cofactor Whorl Architecture", "animals-anatomy", "sage_teal", ["sepallata", "class_e", "floral_quartet"], ["GO:0048437"], {"mer": 4, "mutant": "abcde_arc"}),
        ("floral_abcde_d_ovule_stk", "Class-D (STK/SHP) Ovule-Identity Inner Carpel Whorl", "animals-anatomy", "terracotta", ["class_d", "seedstick", "ovule_identity"], ["GO:0048437"], {"mer": 5, "mutant": "wt"}),
        ("floral_abcde_brassica_4mer", "Brassicaceae Cruciform 4-Petal & 6-Stamen Floral Whorl", "animals-anatomy", "muted_ochre", ["brassicaceae", "cruciform", "floral_diagram"], ["PO:0009046"], {"mer": 4, "mutant": "wt"}),
        ("floral_abcde_solanaceae_5mer", "Solanaceae Tomato/Petunia Pentamerous Floral Diagram", "animals-anatomy", "terracotta", ["solanaceae", "petunia", "abcde"], ["PO:0009046"], {"mer": 5, "mutant": "wt"}),
        ("floral_abcde_a_mut_5mer", "Pentamerous Class-A Homeotic Sepal-to-Carpel Shift", "animals-anatomy", "terracotta", ["a_function", "homeosis", "floral_mutant"], ["GO:0048437"], {"mer": 5, "mutant": "a_mut"}),
        ("floral_abcde_b_mut_5mer", "Pentamerous Class-B Loss: Petaloid-to-Sepaloid Shift", "animals-anatomy", "sage_teal", ["b_function", "pistillata", "floral_mutant"], ["GO:0048437"], {"mer": 5, "mutant": "b_mut"}),
        ("floral_abcde_c_mut_rose", "Horticultural Rose Double-Flower Class-C Restriction", "animals-anatomy", "dusty_plum", ["double_flower", "agamous", "horticulture"], ["GO:0048437"], {"mer": 5, "mutant": "c_mut"}),
        ("floral_abcde_tulip_b_expand", "Tulip/Lily Expanded Class-B Petaloid Tepal Whorl 1+2", "animals-anatomy", "dusty_plum", ["tulip", "b_expansion", "petaloid_tepal"], ["PO:0009046"], {"mer": 3, "mutant": "abcde_arc"}),
        ("floral_abcde_rice_lodicule", "Grass/Rice Modified Whorl-2 Lodicule & Lemma/Palea", "animals-anatomy", "muted_ochre", ["lodicule", "rice_floret", "monocot_abcde"], ["NCBITaxon:4530"], {"mer": 3, "mutant": "b_mut"}),
        ("floral_abcde_orchid_code", "Orchid Perianth-Code Modified Lip & Column Whorls", "animals-anatomy", "dusty_plum", ["orchid_code", "def_like", "zygomorphy"], ["PO:0009046"], {"mer": 3, "mutant": "wt"}),
        ("floral_abcde_snapdragon_wt", "Antirrhinum Snapdragon Model ABC Floral Whorl Map", "animals-anatomy", "terracotta", ["antirrhinum", "deficiens", "plena"], ["PO:0009046"], {"mer": 5, "mutant": "abcde_arc"}),
        ("floral_abcde_leafy_meristem", "LEAFY/AP1 Floral Meristem Identity Specification Ring", "signaling-arrows", "sage_teal", ["leafy", "ap1", "floral_meristem"], ["GO:0010582"], {"mer": 4, "mutant": "abcde_arc"}),
        ("floral_abcde_wus_ag_term", "WUS-AGAMOUS Stem-Cell Termination at Whorl 4 Carpel", "signaling-arrows", "slate_blue", ["floral_determinacy", "wus_ag", "carpel"], ["GO:0048437"], {"mer": 4, "mutant": "wt"}),
        ("floral_abcde_c_mut_3mer", "Trimerous Monocot Indeterminate Class-C Homeotic Whorl", "animals-anatomy", "dusty_plum", ["trimerous", "class_c", "floral_mutant"], ["GO:0048437"], {"mer": 3, "mutant": "c_mut"}),
        ("floral_abcde_a_mut_3mer", "Trimerous Class-A Ectopic Class-C Floral Homeosis", "animals-anatomy", "terracotta", ["trimerous", "class_a", "floral_mutant"], ["GO:0048437"], {"mer": 3, "mutant": "a_mut"}),
        ("floral_abcde_b_mut_3mer", "Trimerous Class-B Loss: Carpeloid-Stamen Conversion", "animals-anatomy", "sage_teal", ["trimerous", "class_b", "floral_mutant"], ["GO:0048437"], {"mer": 3, "mutant": "b_mut"}),
        ("floral_abcde_magnolid_spiral", "Basal Angiosperm Fading-Borders Floral Whorl Diagram", "animals-anatomy", "muted_ochre", ["fading_borders", "basal_angiosperm", "evo_devo"], ["PO:0009046"], {"mer": 5, "mutant": "abcde_arc"}),
        ("floral_abcde_male_sterile", "Hybrid-Seed Breeding Male-Sterile Stamen-Reduced Whorl", "animals-anatomy", "lab_graphite", ["male_sterility", "hybrid_breeding", "floral_whorl"], ["TO:0000437"], {"mer": 4, "mutant": "b_mut"}),
    ]),
    (render_24_flower_carpel_anatomy, [
        ("flower_hypogynous_superior", "Hypogynous Bisexual Flower with Superior Ovary", "animals-anatomy", "sage_teal", ["hypogynous", "superior_ovary", "pistil", "stamen"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 4}),
        ("flower_epigynous_inferior", "Epigynous Flower with Embedded Inferior Ovary", "animals-anatomy", "dusty_plum", ["epigynous", "inferior_ovary", "floral_tube"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 4}),
        ("flower_perigynous_hypanthium", "Perigynous Cup-Shaped Hypanthium Flower Section", "animals-anatomy", "terracotta", ["perigynous", "hypanthium", "rosaceae"], ["PO:0009046"], {"ovary": "perigynous", "ovules": 2}),
        ("flower_entomophily_insect", "Entomophilous Nectar-Bearing Insect-Pollinated Flower", "animals-anatomy", "dusty_plum", ["entomophily", "pollinator", "corolla", "nectary"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 6}),
        ("flower_anemophily_wind", "Anemophilous Exserted-Anther Wind-Pollinated Flower", "animals-anatomy", "muted_ochre", ["anemophily", "wind_pollination", "pollen_release"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 2}),
        ("flower_anther_dehiscence", "Bilobed Anther Endothecium Dehiscence & Pollen Shed", "animals-anatomy", "muted_ochre", ["anther", "dehiscence", "pollen", "stamen"], ["PO:0009066"], {"ovary": "hypogynous", "ovules": 3}),
        ("flower_pin_heterostyly", "Long-Styled Pin-Morph Heterostylous Flower", "animals-anatomy", "dusty_plum", ["heterostyly", "pin_morph", "outcrossing"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 4}),
        ("flower_thrum_heterostyly", "Short-Styled Thrum-Morph Heterostylous Flower", "animals-anatomy", "terracotta", ["heterostyly", "thrum_morph", "primula"], ["PO:0009046"], {"ovary": "perigynous", "ovules": 4}),
        ("flower_cleistogamy_self", "Cleistogamous Closed Self-Pollinating Floral Bud", "animals-anatomy", "sage_teal", ["cleistogamy", "self_pollination", "flower"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 5}),
        ("flower_tomato_buzz_anther", "Poricidal Buzz-Pollinated Solanum Flower Section", "animals-anatomy", "terracotta", ["buzz_pollination", "tomato_flower", "anther_cone"], ["NCBITaxon:4081"], {"ovary": "hypogynous", "ovules": 6}),
        ("flower_apple_pome_epigynous", "Malus Apple Epigynous Flower Forming Pome Fruit", "animals-anatomy", "terracotta", ["apple_blossom", "epigynous", "pome"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 5}),
        ("flower_cherry_perigynous", "Prunus Cherry Perigynous Drupe-Forming Flower", "animals-anatomy", "dusty_plum", ["prunus", "perigynous", "drupe"], ["PO:0009046"], {"ovary": "perigynous", "ovules": 2}),
        ("flower_multi_ovule_placenta", "Axile-Placentation Multi-Ovule Syncarpous Ovary", "animals-anatomy", "sage_teal", ["placentation", "syncarpous", "ovules"], ["PO:0009072"], {"ovary": "hypogynous", "ovules": 6}),
        ("flower_sunflower_epigynous", "Asteraceae Disc-Floret Epigynous Flower Section", "animals-anatomy", "muted_ochre", ["asteraceae", "floret", "epigynous"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 2}),
        ("flower_cucumber_pistillate", "Cucurbitaceae Epigynous Pistillate Crop Flower", "animals-anatomy", "sage_teal", ["cucurbit", "epigynous", "fruit_set"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 6}),
        ("flower_pea_papilionaceous", "Fabaceae Legume Carpel & Diadelphous Stamen Flower", "animals-anatomy", "dusty_plum", ["fabaceae", "legume_flower", "carpel"], ["PO:0009046"], {"ovary": "perigynous", "ovules": 5}),
        ("flower_heat_pollen_sterility", "Heat-Wave-Induced Anther Sterility & Failed Fruit Set", "animals-anatomy", "terracotta", ["heat_sterility", "pollen_viability", "climate_crop"], ["PECO:0007027"], {"ovary": "hypogynous", "ovules": 3}),
        ("flower_nectary_volatile_emit", "Floral Nectary & Scent-Emitting Petal Architecture", "animals-anatomy", "muted_ochre", ["floral_nectary", "volatiles", "pollination"], ["PO:0009035"], {"ovary": "perigynous", "ovules": 4}),
        ("flower_stigma_papillae_wet", "Receptive Stigmatic Papillae & Transmitting Tract", "animals-anatomy", "sage_teal", ["stigma", "style", "transmitting_tract"], ["PO:0009073"], {"ovary": "hypogynous", "ovules": 4}),
        ("flower_coffee_epigynous_bud", "Rubiaceae Coffee Epigynous Blossom Anatomy", "animals-anatomy", "slate_blue", ["coffea", "epigynous", "tropical_crop"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 2}),
        ("flower_citrus_hypogynous", "Rutaceae Citrus Hypogynous Nectar-Disc Blossom", "animals-anatomy", "muted_ochre", ["citrus", "hypogynous", "orchard"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 5}),
        ("flower_senescence_abscission", "Post-Pollination Ethylene Petal Abscission & Ovary Swell", "animals-anatomy", "terracotta", ["petal_abscission", "ethylene", "fruit_initiation"], ["GO:0009838"], {"ovary": "perigynous", "ovules": 4}),
        ("flower_canola_brassica_cross", "Canola Brassica Outcrossing Bisexual Flower Section", "animals-anatomy", "muted_ochre", ["canola", "brassica", "pollination"], ["PO:0009046"], {"ovary": "hypogynous", "ovules": 6}),
        ("flower_blueberry_epigynous", "Vaccinium Urceolate Epigynous Berry-Forming Flower", "animals-anatomy", "slate_blue", ["blueberry", "epigynous", "berry_crop"], ["PO:0009046"], {"ovary": "epigynous", "ovules": 6}),
        ("flower_parthenocarpy_seedless", "Auxin/GA-Induced Parthenocarpic Seedless Ovary Growth", "animals-anatomy", "sage_teal", ["parthenocarpy", "seedless_fruit", "ovary"], ["PO:0009072"], {"ovary": "perigynous", "ovules": 3}),
    ]),
    (render_25_pollen_double_fertilization, [
        ("fert_pollen_tube_guidance", "LURE-Peptide Chemotropic Pollen Tube Guidance to Ovule", "signaling-arrows", "sage_teal", ["pollen_tube", "lure_peptide", "synergid", "micropyle"], ["GO:0010183"], {"stage": "guidance"}),
        ("fert_micropyle_tube_entry", "Pollen Tube Micropylar Entry & Synergid Rupture", "signaling-arrows", "terracotta", ["micropyle", "feronia", "pollen_tube_burst"], ["GO:0009567"], {"stage": "entry"}),
        ("fert_double_fertilization_2n3n", "Angiosperm Double Fertilization (2n Zygote + 3n Endosperm)", "cells-immune", "dusty_plum", ["double_fertilization", "zygote", "triploid_endosperm"], ["GO:0009567"], {"stage": "fusion"}),
        ("fert_self_incompatibility_si", "S-Locus Self-Incompatibility (SI) Pollen-Tube Arrest", "cells-immune", "terracotta", ["self_incompatibility", "s_rnase", "callose_arrest"], ["GO:0009860"], {"stage": "si_arrest"}),
        ("fert_7cell_8nucleate_sac", "Polygonum-Type 7-Cell / 8-Nucleate Female Embryo Sac", "cells-immune", "slate_blue", ["embryo_sac", "antipodals", "polar_nuclei", "egg_cell"], ["PO:0025094"], {"stage": "guidance"}),
        ("fert_prk6_lure_receptor", "Pollen-Tube Tip PRK6 Receptor Sensing Synergid LURE1", "receptors-membranes", "sage_teal", ["prk6", "lure1", "chemotropism"], ["GO:0010183"], {"stage": "guidance"}),
        ("fert_feronia_ca2_burst", "FERONIA-Induced Synergid Ca2+ Signature & Tube Reception", "signaling-arrows", "dusty_plum", ["feronia", "calcium_oscillation", "pollen_reception"], ["GO:0009567"], {"stage": "entry"}),
        ("fert_gcs1_hap2_gamete_fuse", "GCS1/HAP2 Fusogen Sperm-Egg & Sperm-Central Cell Fusion", "cells-immune", "terracotta", ["hap2_gcs1", "gamete_fusion", "double_fertilization"], ["GO:0009567"], {"stage": "fusion"}),
        ("fert_brassica_sporophytic_si", "Brassicaceae Sporophytic SCR-SRK Stigma Rejection", "cells-immune", "terracotta", ["sporophytic_si", "srk_scr", "stigma"], ["GO:0009860"], {"stage": "si_arrest"}),
        ("fert_tip_growth_callose_plug", "Pollen-Tube Polar Tip Growth & Periodic Callose Plugs", "cells-immune", "muted_ochre", ["tip_growth", "rop_gtpase", "pollen_tube"], ["GO:0009860"], {"stage": "guidance"}),
        ("fert_polytubey_block_ecs", "ECS1/ECS2 Rapid Polytubey Block Preventing Extra Tubes", "signaling-arrows", "slate_blue", ["polytubey_block", "ecs1", "synergid_fusion"], ["GO:0009567"], {"stage": "entry"}),
        ("fert_triploid_endosperm_init", "Triploid (3n) Primary Endosperm Nucleus Initiation", "cells-immune", "muted_ochre", ["triploid_endosperm", "imprinting", "seed_development"], ["PO:0009089"], {"stage": "fusion"}),
        ("fert_solanaceae_srnase_si", "Solanaceae Gametophytic S-RNase Style Pollen Arrest", "cells-immune", "dusty_plum", ["gametophytic_si", "s_rnase", "pollen_arrest"], ["GO:0009860"], {"stage": "si_arrest"}),
        ("fert_calcium_gradient_tip", "Tip-Focused Ca2+ & ROS Gradient Driving Tube Elongation", "signaling-arrows", "slate_blue", ["tip_calcium", "rboh", "pollen_tube"], ["GO:0009860"], {"stage": "guidance"}),
        ("fert_synergid_filiform_app", "Synergid Filiform Apparatus Guiding Sperm Discharge", "cells-immune", "sage_teal", ["filiform_apparatus", "synergid", "micropyle"], ["PO:0025285"], {"stage": "entry"}),
        ("fert_zygote_asymmetric_div", "Fertilized Egg Polarization Toward Asymmetric Zygote", "cells-immune", "sage_teal", ["zygote_polarity", "embryogenesis", "double_fertilization"], ["GO:0009567"], {"stage": "fusion"}),
        ("fert_interspecific_barrier", "Pre-Zygotic Interspecific Hybridization Tube-Guidance Block", "cells-immune", "lab_graphite", ["reproductive_barrier", "speciation", "pollen_tube"], ["GO:0010183"], {"stage": "si_arrest"}),
        ("fert_maize_silk_long_tube", "Maize Ultra-Long Silk Pollen-Tube Transmitting Growth", "signaling-arrows", "muted_ochre", ["maize_silk", "pollen_tube", "ea1_peptide"], ["NCBITaxon:4577"], {"stage": "guidance"}),
        ("fert_apomixis_embryo_bypass", "Synthetic Clonal Apomixis Fertilization-Independent Seed", "cells-immune", "dusty_plum", ["apomixis", "clonal_seed", "hybrid_vigor"], ["GO:0009567"], {"stage": "fusion"}),
        ("fert_haploid_inducer_mtl", "MATRILINEAL/CENH3 Haploid-Inducer Single-Sperm Fusion", "cells-immune", "slate_blue", ["haploid_induction", "doubled_haploid", "breeding"], ["GO:0009567"], {"stage": "entry"}),
        ("fert_heat_tube_collapse", "Heat-Stress Premature Pollen-Tube Burst in Style", "cells-immune", "terracotta", ["heat_stress", "pollen_tube_burst", "crop_failure"], ["PECO:0007027"], {"stage": "si_arrest"}),
        ("fert_pectin_wall_oscillate", "Oscillatory Pectin Methylesterification in Pollen Tube Wall", "signaling-arrows", "sage_teal", ["pollen_wall", "pectin", "tip_growth"], ["GO:0009860"], {"stage": "guidance"}),
        ("fert_gaba_transmitting_tract", "Styloid GABA Gradient Supporting Pollen Tube Guidance", "signaling-arrows", "dusty_plum", ["gaba_gradient", "pop2", "pollen_guidance"], ["GO:0010183"], {"stage": "entry"}),
        ("fert_fission_central_cell", "Central-Cell Maternal-Paternal Genome Imprinting Fusion", "dna-rna-crispr", "slate_blue", ["genomic_imprinting", "endosperm", "epigenetics"], ["GO:0009567"], {"stage": "fusion"}),
        ("fert_papaver_ca2_pcd_si", "Papaver Poppy Ca2+-Triggered Programmed Pollen-Tube Death", "cells-immune", "terracotta", ["papaver_si", "programmed_cell_death", "pollen_arrest"], ["GO:0009860"], {"stage": "si_arrest"}),
    ]),
    (render_26_seed_germination, [
        ("seed_dicot_epigeal_hook", "Dicot Epigeal Germination: Hypocotyl Apical Hook", "animals-anatomy", "sage_teal", ["epigeal", "hypocotyl_hook", "dicot_germination"], ["GO:0009845"], {"kind": "dicot_epigeal", "stage": 0}),
        ("seed_dicot_epigeal_cotyledon", "Dicot Epigeal Cotyledon Unfolding & Emergence", "animals-anatomy", "sage_teal", ["epigeal", "cotyledons", "seedling"], ["GO:0009845"], {"kind": "dicot_epigeal", "stage": 2}),
        ("seed_dicot_hypogeal_pea", "Dicot Hypogeal Germination (Pea/Bean Subterranean Seed)", "animals-anatomy", "muted_ochre", ["hypogeal", "epicotyl", "pea_germination"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 2}),
        ("seed_monocot_coleoptile", "Monocot Caryopsis Germination: Coleoptile & Radicle", "animals-anatomy", "sage_teal", ["monocot_germination", "coleoptile", "caryopsis"], ["GO:0009845"], {"kind": "monocot_caryopsis", "stage": 2}),
        ("seed_imbibition_ga_amylase", "Seed Imbibition & GA-Induced Aleurone Alpha-Amylase", "signaling-arrows", "slate_blue", ["imbibition", "gibberellin", "aleurone", "alpha_amylase"], ["GO:0009845"], {"kind": "imbibition"}),
        ("seed_soybean_epigeal_early", "Soybean Epigeal Radicle & Early Arch Emergence", "animals-anatomy", "sage_teal", ["soybean", "epigeal", "seedling_vigor"], ["NCBITaxon:3847"], {"kind": "dicot_epigeal", "stage": 1}),
        ("seed_faba_hypogeal_early", "Faba Bean Hypogeal Early Epicotyl Shoot Emergence", "animals-anatomy", "muted_ochre", ["hypogeal", "faba_bean", "germination"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 1}),
        ("seed_maize_coleoptile_break", "Maize Coleoptile Piercing Soil & First True Leaf", "animals-anatomy", "muted_ochre", ["maize_germination", "coleoptile", "cereal"], ["NCBITaxon:4577"], {"kind": "monocot_caryopsis", "stage": 3}),
        ("seed_aba_dormancy_lock", "ABA/DOG1-Enforced Primary Seed Dormancy State", "animals-anatomy", "terracotta", ["seed_dormancy", "dog1", "aba_ga_balance"], ["GO:0010162"], {"kind": "imbibition"}),
        ("seed_arabidopsis_epigeal_seedling", "Arabidopsis Fully Photomorphogenic Epigeal Seedling", "animals-anatomy", "sage_teal", ["arabidopsis", "photomorphogenesis", "seedling"], ["NCBITaxon:3702"], {"kind": "dicot_epigeal", "stage": 3}),
        ("seed_oak_acorn_hypogeal", "Quercus Acorn Deep-Rooted Hypogeal Germination", "animals-anatomy", "terracotta", ["acorn", "hypogeal", "forest_regeneration"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 3}),
        ("seed_rice_anaerobic_coleopt", "Submerged Rice Anaerobic Coleoptile Elongation", "animals-anatomy", "slate_blue", ["anaerobic_germination", "rice_coleoptile", "flooding"], ["NCBITaxon:4530"], {"kind": "monocot_caryopsis", "stage": 1}),
        ("seed_phytochrome_red_germ", "Phytochrome-B Red-Light Triggered Germination Anatomy", "signaling-arrows", "terracotta", ["phytochrome", "photoblastic_seed", "imbibition"], ["GO:0009845"], {"kind": "imbibition"}),
        ("seed_canola_epigeal_emerg", "Canola Oilseed Epigeal Cotyledon Lipid Mobilization", "animals-anatomy", "muted_ochre", ["canola", "glyoxylate_cycle", "epigeal"], ["GO:0009845"], {"kind": "dicot_epigeal", "stage": 2}),
        ("seed_chickpea_hypogeal_early", "Chickpea Hypogeal Subterranean Cotyledon Emergence", "animals-anatomy", "muted_ochre", ["chickpea", "hypogeal", "pulse_crop"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 0}),
        ("seed_wheat_preharvest_sprout", "Wheat Cereal Caryopsis Coleoptile & Seminal Roots", "animals-anatomy", "muted_ochre", ["wheat", "caryopsis", "germination"], ["NCBITaxon:4565"], {"kind": "monocot_caryopsis", "stage": 2}),
        ("seed_stratification_cold", "Cold-Stratification Dormancy Release & Water Uptake", "signaling-arrows", "slate_blue", ["cold_stratification", "dormancy_break", "seed"], ["PECO:0007036"], {"kind": "imbibition"}),
        ("seed_sunflower_epigeal_arch", "Sunflower Helianthus Epigeal Emergence & Hook Opening", "animals-anatomy", "muted_ochre", ["sunflower", "epigeal", "germination"], ["GO:0009845"], {"kind": "dicot_epigeal", "stage": 1}),
        ("seed_scarification_testa", "Hard-Seed-Coat Scarification & Hypogeal Imbibition", "animals-anatomy", "terracotta", ["scarification", "testa", "legume_seed"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 2}),
        ("seed_barley_malting_germ", "Barley Grain Malting Coleoptile & Endosperm Hydrolysis", "animals-anatomy", "muted_ochre", ["barley", "malting", "alpha_amylase"], ["GO:0009845"], {"kind": "monocot_caryopsis", "stage": 1}),
        ("seed_karrikin_smoke_germ", "Fire-Smoke Karrikin (KAR1) Triggered Seed Germination", "signaling-arrows", "dusty_plum", ["karrikin", "fire_ecology", "germination"], ["GO:0009845"], {"kind": "imbibition"}),
        ("seed_tomato_epigeal_seedling", "Tomato Solanum Epigeal Seedling & True-Leaf Stage", "animals-anatomy", "terracotta", ["tomato_seedling", "epigeal", "nursery"], ["NCBITaxon:4081"], {"kind": "dicot_epigeal", "stage": 3}),
        ("seed_mango_recalcitrant_hyp", "Recalcitrant Tropical Hypogeal Seed Germination", "animals-anatomy", "sage_teal", ["recalcitrant_seed", "hypogeal", "seed_bank"], ["GO:0009845"], {"kind": "dicot_hypogeal", "stage": 3}),
        ("seed_sorghum_coleoptile_deep", "Sorghum Dryland Deep-Sown Coleoptile Emergence", "animals-anatomy", "terracotta", ["sorghum", "coleoptile", "dryland_ag"], ["NCBITaxon:4558"], {"kind": "monocot_caryopsis", "stage": 0}),
        ("seed_cryo_orthodox_bank", "Orthodox Seed-Bank Desiccation-Tolerant Embryo Section", "animals-anatomy", "lab_graphite", ["seed_bank", "germplasm", "orthodox_seed"], ["PO:0009010"], {"kind": "imbibition"}),
    ]),
    (render_27_sam_phyllotaxis, [
        ("sam_fibonacci_golden_137", "Fibonacci Spiral Phyllotaxis (137.5-Deg Golden Angle)", "animals-anatomy", "sage_teal", ["phyllotaxis", "golden_angle", "fibonacci", "sam"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "fibonacci"}),
        ("sam_dome_clv3_wus_loop", "Shoot Apical Meristem (SAM) L1/L2/L3 & CLV3-WUS Loop", "cells-immune", "sage_teal", ["sam", "clv3", "wuschel", "tunica_corpus"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_parastichy_spiral_lines", "Opposing Fibonacci Parastichy Spirals (5:8 / 8:13)", "signaling-arrows", "slate_blue", ["parastichy", "sunflower_capitulum", "phyllotaxis"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "parastichy"}),
        ("sam_tunica_l1_epidermis", "SAM L1/L2 Anticlinal Tunica & L3 Corpus Zonation", "animals-anatomy", "muted_ochre", ["tunica_corpus", "l1_l2_l3", "meristem"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_decussate_opposite_90", "Decussate 90-Degree Opposite Leaf-Pair Phyllotaxis", "animals-anatomy", "sage_teal", ["decussate", "opposite_leaves", "lamiaceae"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "decussate"}),
        ("sam_stm_knox_boundary", "SHOOT MERISTEMLESS (STM) & CUC Organ-Boundary Zone", "cells-immune", "dusty_plum", ["stm", "cuc1_cuc2", "organ_boundary", "sam"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_distichous_monocot_180", "Distichous 180-Degree Alternating Monocot Phyllotaxis", "animals-anatomy", "muted_ochre", ["distichous", "maize_phyllotaxis", "monocot"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "distichous"}),
        ("sam_clv1_fasciated_enlarged", "CLV-Mutant Enlarged Fasciated Stem-Cell Meristem Dome", "cells-immune", "terracotta", ["fasciation", "clv1_clv3", "crop_yield_trait"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_whorled_verticillate", "Verticillate Whorled 3-Leaf-Per-Node Phyllotaxis", "animals-anatomy", "sage_teal", ["whorled", "verticillate", "phyllotaxis"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "whorled"}),
        ("sam_floral_transition_ft", "FT-FD Florigen-Induced SAM-to-Inflorescence Transition", "signaling-arrows", "dusty_plum", ["floral_transition", "florigen", "inflorescence_meristem"], ["GO:0010228"], {"view": "sam_dome"}),
        ("sam_auxin_pin1_primordium", "PIN1 Auxin-Maxima Driven Spiral Primordium Initiation", "signaling-arrows", "terracotta", ["pin1_phyllotaxis", "auxin_maxima", "primordium"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "fibonacci"}),
        ("sam_rib_meristem_stem", "SAM Rib-Meristem Stem Internode Elongation Zone", "animals-anatomy", "sage_teal", ["rib_meristem", "internode", "shoot_apex"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_sunflower_capitulum", "Asteraceae Capitulum Tightly Packed Parastichy Spirals", "animals-anatomy", "muted_ochre", ["capitulum", "sunflower", "parastichy"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "parastichy"}),
        ("sam_cytokinin_arr_niche", "Cytokinin-WUS Positive Feedback Stem-Cell Maintenance", "signaling-arrows", "slate_blue", ["cytokinin_wus", "ahp6", "sam_niche"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_mint_decussate_canopy", "Mint/Basil Decussate Light-Interception Phyllotaxis", "animals-anatomy", "sage_teal", ["decussate", "canopy_light", "phyllotaxis"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "decussate"}),
        ("sam_mechanical_buckling", "Epidermal Cortical-MT Mechanical Stress Guiding SAM Dome", "cells-immune", "lab_graphite", ["biomechanics", "ktn1", "sam_morphogenesis"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_rice_distichous_shoot", "Rice/Wheat Distichous Shoot Primordia Initiation", "animals-anatomy", "sage_teal", ["rice", "distichous", "abphyl1"], ["NCBITaxon:4530"], {"view": "phyllotaxis", "pat": "distichous"}),
        ("sam_tomato_sympodial_dome", "Tomato Sympodial Shoot Apical Meristem Maturation", "animals-anatomy", "terracotta", ["sympodial", "sft_sp", "tomato_architecture"], ["NCBITaxon:4081"], {"view": "sam_dome"}),
        ("sam_pinecone_bract_spirals", "Conifer Pinecone Bract-Scale Fibonacci Spirals", "animals-anatomy", "muted_ochre", ["pinecone", "fibonacci_spirals", "gymnosperm"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "parastichy"}),
        ("sam_axillary_bud_branching", "Axillary Meristem Initiation & Shoot Branching Control", "animals-anatomy", "sage_teal", ["axillary_meristem", "tb1_brc1", "tillering"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_whorled_4node_galium", "Tetramerous 4-Per-Node Whorled Phyllotactic Pattern", "animals-anatomy", "slate_blue", ["whorled_4", "phyllotaxis", "morphology"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "whorled"}),
        ("sam_viral_exclusion_zone", "Virus-Free Shoot Apical Meristem Stem-Cell Exclusion", "cells-immune", "terracotta", ["meristem_exclusion", "wus_antiviral", "tissue_culture"], ["PO:0020148"], {"view": "sam_dome"}),
        ("sam_romanesco_fractal_bud", "Cauliflower/Romanesco Self-Similar Spiral Meristems", "animals-anatomy", "sage_teal", ["romanesco", "fractal_meristem", "brassica"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "fibonacci"}),
        ("sam_maize_ear_fasciation", "Maize Ear-Inflorescence Enlarged Meristem Row-Number", "animals-anatomy", "muted_ochre", ["maize_ear", "fea2_fea3", "kernel_row_number"], ["NCBITaxon:4577"], {"view": "sam_dome"}),
        ("sam_abphyl1_decussate_mut", "Maize abphyl1 Cytokinin-Dependent Decussate Switch", "animals-anatomy", "dusty_plum", ["abphyl1", "decussate", "phyllotaxis_mutant"], ["GO:0060772"], {"view": "phyllotaxis", "pat": "decussate"}),
    ]),
    (render_28_auxin_pin_transport, [
        ("auxin_pin1_basipetal_file", "Polar Basipetal Auxin Transport via Basal PIN1 Efflux", "signaling-arrows", "terracotta", ["auxin", "pin1", "polar_transport", "iaa"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_cholodny_went_photo", "Phototropic Cholodny-Went Lateral PIN3 Redistribution", "signaling-arrows", "muted_ochre", ["phototropism", "cholodny_went", "pin3", "auxin"], ["GO:0009638"], {"mode": "lateral_tropism"}),
        ("auxin_root_reverse_fountain", "Root-Tip Reverse-Fountain Auxin Maximum & Reflux", "signaling-arrows", "terracotta", ["reverse_fountain", "auxin_maximum", "pin2_pin4"], ["GO:0009926"], {"mode": "fountain"}),
        ("auxin_pin_aux1_chemiosmotic", "Chemiosmotic AUX1 Influx & PIN Efflux Membrane Bilayer", "receptors-membranes", "slate_blue", ["aux1", "pin_efflux", "chemiosmotic_model"], ["GO:0009926"], {"mode": "pin_bilayer"}),
        ("auxin_canalization_vein", "Sachs Auxin-Canalization Positive-Feedback Vascular File", "signaling-arrows", "sage_teal", ["auxin_canalization", "vein_patterning", "pin1"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_shade_avoidance_pif", "Shade-Avoidance Lateral Auxin Elongation Gradient", "signaling-arrows", "sage_teal", ["shade_avoidance", "pif4_pif7", "auxin_gradient"], ["GO:0009641"], {"mode": "lateral_tropism"}),
        ("auxin_qc_stem_cell_focus", "Quiescent-Center Auxin-Gradient PLETHORA Niche", "signaling-arrows", "dusty_plum", ["plethora", "auxin_maximum", "root_meristem"], ["GO:0009926"], {"mode": "fountain"}),
        ("auxin_abcb_pgpgp_efflux", "ABCB1/ABCB19 ATP-Driven Auxin Efflux Membrane Complex", "receptors-membranes", "terracotta", ["abcb19", "auxin_efflux", "plasma_membrane"], ["GO:0009926"], {"mode": "pin_bilayer"}),
        ("auxin_apical_dominance_stem", "Shoot Apical Dominance Basipetal Auxin Stream", "signaling-arrows", "sage_teal", ["apical_dominance", "bud_outgrowth", "auxin"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_gravitropic_pin3_lat", "Gravitropic Lateral PIN3 Polarization in Hypocotyl", "signaling-arrows", "terracotta", ["gravitropism", "pin3_repolarization", "auxin"], ["GO:0009630"], {"mode": "lateral_tropism"}),
        ("auxin_pin2_epidermal_shootw", "PIN2 Apical Epidermal Shootward Auxin Reflux Loop", "signaling-arrows", "slate_blue", ["pin2", "epidermal_reflux", "root_tropism"], ["GO:0009926"], {"mode": "fountain"}),
        ("auxin_npa_efflux_inhibitor", "NPA Pharmacological PIN-Efflux Transport Blockade", "receptors-membranes", "lab_graphite", ["npa", "pin_inhibitor", "auxin_transport"], ["GO:0009926"], {"mode": "pin_bilayer"}),
        ("auxin_leaf_margin_serration", "PIN1-CUC2 Convergence-Point Leaf-Tooth Auxin Gradient", "signaling-arrows", "sage_teal", ["leaf_serration", "pin1_convergence", "auxin"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_thermomorphogenesis", "Warm-Temperature PIF4-Auxin Hypocotyl Elongation", "signaling-arrows", "terracotta", ["thermomorphogenesis", "pif4", "auxin"], ["PECO:0007027"], {"mode": "lateral_tropism"}),
        ("auxin_halotropism_pin2_asym", "Salt-Stress Asymmetric PIN2 Endocytosis Root Fountain", "signaling-arrows", "muted_ochre", ["halotropism", "pin2_endocytosis", "salinity"], ["PECO:0007185"], {"mode": "fountain"}),
        ("auxin_pid_kinase_polarity", "PINOID (PID) / D6PK Phosphorylation Controlling PIN Polarity", "receptors-membranes", "dusty_plum", ["pinoid", "d6pk", "pin_polarity"], ["GO:0009926"], {"mode": "pin_bilayer"}),
        ("auxin_embryo_apical_basal", "Embryonic PIN7-to-PIN1 Apical-Basal Polarity Reversal", "signaling-arrows", "dusty_plum", ["embryo_polarity", "pin7", "hypophysis"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_apical_hook_concave", "Hypocotyl Apical-Hook Concave-Side Auxin Accumulation", "signaling-arrows", "sage_teal", ["apical_hook", "auxin_asymmetry", "seedling"], ["GO:0009926"], {"mode": "lateral_tropism"}),
        ("auxin_lateral_root_priming", "Root-Cap Oscillatory Auxin Pulse Priming Lateral Roots", "signaling-arrows", "muted_ochre", ["lateral_root_priming", "auxin_oscillation", "root"], ["GO:0009926"], {"mode": "fountain"}),
        ("auxin_er_pin5_homeostasis", "Endoplasmic-Reticulum PIN5/PILS Intracellular Auxin Buffering", "receptors-membranes", "sage_teal", ["pin5", "pils", "er_auxin_homeostasis"], ["GO:0009926"], {"mode": "pin_bilayer"}),
        ("auxin_cambium_wood_polar", "Vascular Cambium Polar Auxin Stream Guiding Wood Growth", "signaling-arrows", "muted_ochre", ["cambium", "wood_formation", "auxin_stream"], ["GO:0009926"], {"mode": "basipetal"}),
        ("auxin_blue_phot1_nph3", "Phototropin-1 / NPH3 Blue-Light Lateral Auxin Bending", "signaling-arrows", "slate_blue", ["phot1", "nph3", "phototropism"], ["GO:0009638"], {"mode": "lateral_tropism"}),
        ("auxin_wound_regeneration", "Wound-Interrupted Auxin Pileup Triggering De Novo Roots", "signaling-arrows", "terracotta", ["wound_regeneration", "adventitious_root", "auxin"], ["GO:0009926"], {"mode": "fountain"}),
        ("auxin_synthetic_24d_herb", "Synthetic Auxin 2,4-D Transport & Herbicide Overload", "receptors-membranes", "terracotta", ["2_4_d", "synthetic_auxin", "herbicide"], ["CHEBI:28854"], {"mode": "pin_bilayer"}),
        ("auxin_cytokinin_antagonism", "Polar Auxin vs Cytokinin Antagonistic Tissue Gradient", "signaling-arrows", "dusty_plum", ["auxin_cytokinin", "morphogen_gradient", "development"], ["GO:0009926"], {"mode": "basipetal"}),
    ]),
    (render_29_phytohormone_signaling, [
        ("hormone_auxin_tir1_scf", "Auxin SCF-TIR1/AFB Molecular-Glue Aux/IAA Degradation", "signaling-arrows", "terracotta", ["auxin_signaling", "tir1", "aux_iaa", "arf"], ["GO:0009734"], {"circuit": "scf_ub"}),
        ("hormone_cytokinin_ahk_arr", "Cytokinin AHK-AHP-ARR Two-Component Phosphorelay", "signaling-arrows", "slate_blue", ["cytokinin", "ahk4", "phosphorelay", "arr"], ["GO:0009736"], {"circuit": "phosphorelay"}),
        ("hormone_aba_pyl_pp2c_snrk2", "ABA Core Signaling: PYR/PYL --| PP2C --| SnRK2 Activation", "signaling-arrows", "terracotta", ["aba_signaling", "pyl_rcar", "pp2c", "snrk2"], ["GO:0009738"], {"circuit": "aba_snrk2"}),
        ("hormone_ethylene_etr1_ein2", "Ethylene ER-Membrane ETR1-CTR1-EIN2-EIN3 Cascade", "signaling-arrows", "dusty_plum", ["ethylene", "etr1", "ctr1", "ein2_ein3"], ["GO:0009873"], {"circuit": "ethylene_er"}),
        ("hormone_br_bri1_bak1_bzr1", "Brassinosteroid BRI1-BAK1 LRR-RLK Kinase Signaling", "signaling-arrows", "sage_teal", ["brassinosteroid", "bri1", "bak1", "bzr1"], ["GO:0009742"], {"circuit": "br_kinase"}),
        ("hormone_ga_gid1_della", "Gibberellin GID1-SCF-SLY1 DELLA Repressor Degradation", "signaling-arrows", "sage_teal", ["gibberellin", "gid1", "della", "green_revolution"], ["GO:0009740"], {"circuit": "scf_ub"}),
        ("hormone_ck_ahp6_inhibitor", "Cytokinin Pseudo-Phosphotransfer AHP6 Spatial Limiter", "signaling-arrows", "slate_blue", ["ahp6", "cytokinin_brake", "vascular_patterning"], ["GO:0009736"], {"circuit": "phosphorelay"}),
        ("hormone_aba_stomatal_ost1", "Drought ABA-SnRK2.6/OST1 Guard-Cell Channel Activation", "signaling-arrows", "muted_ochre", ["ost1", "aba_drought", "slac1"], ["GO:0009738"], {"circuit": "aba_snrk2"}),
        ("hormone_ethylene_fruit_ripen", "Climacteric Fruit-Ripening Autocatalytic Ethylene Circuit", "signaling-arrows", "terracotta", ["fruit_ripening", "climacteric", "ethylene"], ["GO:0009873"], {"circuit": "ethylene_er"}),
        ("hormone_br_bin2_gsk3_inact", "Brassinosteroid Inactivation of BIN2/GSK3 Kinase", "signaling-arrows", "sage_teal", ["bin2", "bes1_bzr1", "brassinosteroid"], ["GO:0009742"], {"circuit": "br_kinase"}),
        ("hormone_ja_coi1_jaz_myc2", "Jasmonate-Ile SCF-COI1 JAZ-Repressor Defense Derepression", "signaling-arrows", "terracotta", ["jasmonate", "coi1", "jaz", "myc2", "herbivory"], ["GO:0009867"], {"circuit": "scf_ub"}),
        ("hormone_ck_senescence_delay", "Cytokinin Leaf-Senescence Delay & Sink-Strength Relay", "signaling-arrows", "sage_teal", ["cytokinin", "stay_green", "crop_yield"], ["GO:0009736"], {"circuit": "phosphorelay"}),
        ("hormone_aba_abi3_abi5_seed", "Seed-Maturation ABA-SnRK2-ABI5 Desiccation Circuit", "signaling-arrows", "muted_ochre", ["abi5", "seed_dormancy", "aba_signaling"], ["GO:0009738"], {"circuit": "aba_snrk2"}),
        ("hormone_ethylene_submergence", "Flooding-Trapped Ethylene ERF-VII Sub1A Survival Circuit", "signaling-arrows", "slate_blue", ["sub1a", "erf_vii", "flooding_ethylene"], ["GO:0009873"], {"circuit": "ethylene_er"}),
        ("hormone_peptide_clv1_clv3", "CLV3-CLV1/BAM LRR-RLK Peptide Hormone Receptor Circuit", "receptors-membranes", "dusty_plum", ["peptide_hormone", "clv1", "lrr_rlk"], ["GO:0007169"], {"circuit": "br_kinase"}),
        ("hormone_sl_d14_smxl_branch", "Strigolactone D14-MAX2 SMXL Degradation Branching Control", "signaling-arrows", "dusty_plum", ["strigolactone", "d14", "max2", "smxl"], ["GO:1902347"], {"circuit": "scf_ub"}),
        ("hormone_ck_root_nodule_cre1", "Legume Cytokinin CRE1/LHK1 Nodule-Organogenesis Relay", "signaling-arrows", "terracotta", ["cre1_lhk1", "nodule_cytokinin", "phosphorelay"], ["GO:0009736"], {"circuit": "phosphorelay"}),
        ("hormone_aba_opabactin_agonist", "Synthetic ABA-Agonist (Opabactin) PYR1 Drought Shield", "signaling-arrows", "slate_blue", ["aba_agonist", "agrochemical", "drought_protection"], ["GO:0009738"], {"circuit": "aba_snrk2"}),
        ("hormone_ethylene_triple_resp", "Dark-Grown Ethylene Triple-Response Apical-Hook Circuit", "signaling-arrows", "muted_ochre", ["triple_response", "ein3", "ethylene"], ["GO:0009873"], {"circuit": "ethylene_er"}),
        ("hormone_peptide_pskr_growth", "Phytosulfokine (PSK) PSKR1-BAK1 Growth-Defense Relay", "receptors-membranes", "sage_teal", ["phytosulfokine", "pskr1", "peptide_signaling"], ["GO:0007169"], {"circuit": "br_kinase"}),
        ("hormone_sa_npr1_redox_switch", "Salicylic-Acid NPR1-TGA Systemic Acquired Resistance", "signaling-arrows", "slate_blue", ["salicylic_acid", "npr1", "sar_immunity"], ["GO:0009863"], {"circuit": "scf_ub"}),
        ("hormone_ck_xylem_shoot_relay", "Root-to-Shoot Trans-Zeatin Cytokinin Nitrogen Relay", "signaling-arrows", "sage_teal", ["trans_zeatin", "nitrogen_signaling", "cytokinin"], ["GO:0009736"], {"circuit": "phosphorelay"}),
        ("hormone_aba_raff_osmotic", "Osmotic-Stress Raf-Like Kinase-SnRK2 Independent Relay", "signaling-arrows", "dusty_plum", ["raf_kinase", "osmotic_stress", "snrk2"], ["GO:0009738"], {"circuit": "aba_snrk2"}),
        ("hormone_ethylene_1mcp_block", "1-MCP Ethylene-Receptor Blocker Post-Harvest Freshness", "receptors-membranes", "lab_graphite", ["1_mcp", "post_harvest", "ethylene_block"], ["GO:0009873"], {"circuit": "ethylene_er"}),
        ("hormone_cep_cepr_nitrogen", "CEP-CEPR1 Systemic Nitrogen-Demand Peptide Signaling", "receptors-membranes", "slate_blue", ["cep_peptide", "cepr1", "nitrogen_foraging"], ["PECO:0007102"], {"circuit": "br_kinase"}),
    ]),
    (render_30_nlr_resistosome, [
        ("nlr_zar1_pentamer_wheel", "ZAR1 CC-NLR Pentameric Resistosome Wheel Architecture", "proteins-molecules", "terracotta", ["zar1", "resistosome", "cc_nlr", "eti"], ["GO:0009626"], {"mode": "zar1_wheel"}),
        ("nlr_zar1_ca2_membrane_pore", "ZAR1 Resistosome Alpha1-Helix Ca2+-Channel Plasma Pore", "receptors-membranes", "terracotta", ["zar1_pore", "ca2_channel", "hypersensitive_response"], ["GO:0009626"], {"mode": "zar1_pore"}),
        ("nlr_rpp1_tir_tetramer", "RPP1/ROQ1 Tetrameric TIR-NLR NADase Resistosome", "proteins-molecules", "dusty_plum", ["rpp1", "tir_nlr", "nadase", "resistosome"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_pti_eti_potentiation", "Integrated Surface PTI (PRR-BAK1) & Intracellular ETI", "signaling-arrows", "sage_teal", ["pti_eti", "fls2_bak1", "mutual_potentiation"], ["GO:0045087"], {"mode": "pti_eti"}),
        ("nlr_sr35_wheat_rust_wheel", "Wheat Sr35 Stem-Rust Pentameric NLR Resistosome", "proteins-molecules", "muted_ochre", ["sr35", "wheat_rust", "resistosome", "crop_immunity"], ["NCBITaxon:4565"], {"mode": "zar1_wheel"}),
        ("nlr_nrc4_helper_ca2_channel", "Solanaceae NRC4 Helper-NLR Plasma-Membrane Ca2+ Pore", "receptors-membranes", "sage_teal", ["nrc4", "helper_nlr", "resistosome_pore"], ["GO:0009626"], {"mode": "zar1_pore"}),
        ("nlr_eds1_pad4_adr1_node", "TIR-NLR pRib-AMP Activation of EDS1-PAD4-ADR1 Hub", "proteins-molecules", "slate_blue", ["eds1_pad4", "prib_amp", "tir_signaling"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_fls2_flg22_pti", "FLS2-BAK1 Bacterial Flagellin (flg22) PTI ROS Burst", "receptors-membranes", "sage_teal", ["fls2", "flg22", "rbohd", "pti"], ["GO:0042742"], {"mode": "pti_eti"}),
        ("nlr_guard_model_rin4_rpm1", "Guard-Hypothesis RPM1/RPS2 Monitoring Host RIN4 Target", "proteins-molecules", "sage_teal", ["guard_hypothesis", "rin4", "rpm1", "nlr"], ["GO:0009626"], {"mode": "zar1_wheel"}),
        ("nlr_nrg1_adr1_helper_pore", "RNL Helper-NLR (ADR1/NRG1) Membrane Ca2+ Influx Pore", "receptors-membranes", "dusty_plum", ["adr1", "nrg1", "helper_nlr", "ca2_influx"], ["GO:0009626"], {"mode": "zar1_pore"}),
        ("nlr_roq1_xop_recognition", "ROQ1 TIR-NLR Recognizing Xanthomonas XopQ Effector", "proteins-molecules", "terracotta", ["roq1", "xopq", "tir_nlr"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_cerk1_chitin_pti", "CERK1/LYK5 Fungal Chitin-Triggered PTI-ETI Defense", "receptors-membranes", "muted_ochre", ["cerk1", "chitin_receptor", "antifungal_pti"], ["GO:0050832"], {"mode": "pti_eti"}),
        ("nlr_integrated_decoy_pik1", "Rice Pik-1/RGA5 Integrated-Decoy HMA-Domain NLR Pair", "proteins-molecules", "slate_blue", ["integrated_decoy", "pik_1", "rice_blast"], ["NCBITaxon:4530"], {"mode": "zar1_wheel"}),
        ("nlr_hr_cell_death_collapse", "Resistosome-Triggered Hypersensitive Programmed Death", "receptors-membranes", "terracotta", ["hypersensitive_response", "hr_cell_death", "eti"], ["GO:0009626"], {"mode": "zar1_pore"}),
        ("nlr_eds1_sag101_nrg1", "TIR-NLR ADPr-ATP Activation of EDS1-SAG101-NRG1", "proteins-molecules", "dusty_plum", ["eds1_sag101", "adpr_atp", "tir_nlr"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_efr_elf18_mapk", "EFR-BAK1 Bacterial EF-Tu (elf18) MAPK Defense Cascade", "signaling-arrows", "slate_blue", ["efr", "elf18", "mapk_cascade", "pti"], ["GO:0042742"], {"mode": "pti_eti"}),
        ("nlr_engineered_nanobody_pik", "Pikobody Nanobody-Engineered Synthetic Crop NLR", "proteins-molecules", "dusty_plum", ["pikobody", "synthetic_nlr", "disease_resistance"], ["GO:0009626"], {"mode": "zar1_wheel"}),
        ("nlr_cngc_ca2_channel_pti", "Cyclic-Nucleotide-Gated Ca2+ Influx Immunity Channel", "receptors-membranes", "slate_blue", ["cngc", "calcium_burst", "plant_immunity"], ["GO:0045087"], {"mode": "zar1_pore"}),
        ("nlr_nad_depletion_tir", "TIR-Domain Enzymatic NAD+ Cleavage Immune Signaling", "proteins-molecules", "muted_ochre", ["nad_cleavage", "tir_enzyme", "2_3_camp"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_zigzag_model_evo", "Effector-Triggered Susceptibility vs ETI Co-Evolution", "signaling-arrows", "terracotta", ["zigzag_model", "effector", "plant_pathology"], ["GO:0045087"], {"mode": "pti_eti"}),
        ("nlr_gene_stacking_pyramid", "Multi-NLR Stacked Durable Rust-Resistance Complex", "proteins-molecules", "sage_teal", ["r_gene_stacking", "durable_resistance", "breeding"], ["GO:0009626"], {"mode": "zar1_wheel"}),
        ("nlr_membrane_lipid_raft", "PM-Anchored Resistosome Nanodomain Oligomerization", "receptors-membranes", "muted_ochre", ["nanodomain", "resistosome", "plasma_membrane"], ["GO:0009626"], {"mode": "zar1_pore"}),
        ("nlr_snc1_autoimmunity", "Autoactive TIR-NLR Constitutive Dwarfism Defense", "proteins-molecules", "lab_graphite", ["autoimmunity", "snc1", "growth_defense_tradeoff"], ["GO:0009626"], {"mode": "tir_tetramer"}),
        ("immunity_pepr1_damp_damage", "PEPR1-BAK1 Endogenous Pep1 DAMP Wound Potentiation", "signaling-arrows", "muted_ochre", ["pepr1", "damp", "wound_immunity"], ["GO:0045087"], {"mode": "pti_eti"}),
        ("nlr_rks1_pbl2_decoy_zar1", "ZAR1-RKS1-PBL2 Uridylylated-Decoy Pentamer Assembly", "proteins-molecules", "terracotta", ["rks1", "pbl2", "avrac", "zar1"], ["GO:0009626"], {"mode": "zar1_wheel"}),
    ]),
]


SPECS_PART3: List[Tuple[Callable[[str, int, Dict[str, Any]], List[str]], List[Tuple[str, str, str, str, List[str], List[str], Dict[str, Any]]]]] = [
    (render_31_agrobacterium_tdna, [
        ("agro_t4ss_tdna_transfer", "Agrobacterium T4SS Pilus ssT-DNA Nuclear Integration", "dna-rna-crispr", "sage_teal", ["agrobacterium", "t_dna", "t4ss", "plant_transformation"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_ti_binary_plasmid", "Binary Ti Plasmid Map (LB/RB T-DNA, Vir Operon & Ori)", "dna-rna-crispr", "slate_blue", ["ti_plasmid", "binary_vector", "lb_rb", "vir_genes"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_protoplast_crispr_rnp", "DNA-Free Protoplast PEG CRISPR-Cas9 RNP Genome Editing", "dna-rna-crispr", "dusty_plum", ["protoplast", "crispr_rnp", "transgene_free", "editing"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_arabidopsis_floral_dip", "Arabidopsis Floral-Dip Agrobacterium Transformation", "labware-assays", "sage_teal", ["floral_dip", "arabidopsis", "transformation"], ["NCBITaxon:3702"], {"mode": "floral_dip"}),
        ("agro_acetosyringone_vira_virg", "Wound-Phenolic Acetosyringone VirA/VirG T-DNA Induction", "signaling-arrows", "terracotta", ["acetosyringone", "vira_virg", "agrobacterium"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_golden_gate_moglo", "Modular Multi-Gene Plant T-DNA Binary Expression Vector", "dna-rna-crispr", "muted_ochre", ["modular_cloning", "multigene_tdna", "synthetic_bio"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_prime_editing_proto", "Plant Protoplast Prime-Editing pegRNA Precision Edit", "dna-rna-crispr", "slate_blue", ["prime_editing", "protoplast", "crop_genetics"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_in_planta_germline_dip", "In-Planta Ovule Germline Dip-Mediated Transformation", "labware-assays", "dusty_plum", ["in_planta", "germline_transformation", "floral_dip"], ["NCBITaxon:3702"], {"mode": "floral_dip"}),
        ("agro_vird2_vire2_tcomplex", "VirD2 Pilot & VirE2-Coated ssT-DNA Nuclear Import", "dna-rna-crispr", "dusty_plum", ["vird2", "vire2", "t_complex", "nuclear_import"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_crispr_cas9_tdna_cass", "T-DNA Binary Vector Encoding Cas9 & Multiplex sgRNAs", "dna-rna-crispr", "terracotta", ["crispr_tdna", "multiplex_sgrna", "plant_editing"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_base_editor_protoplast", "Cytosine/Adenine Base-Editor Protoplast Transfection", "dna-rna-crispr", "terracotta", ["base_editing", "protoplast", "snp_breeding"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_silwet_surfactant_dip", "Surfactant-Assisted Inflorescence Dip Transformation", "labware-assays", "slate_blue", ["floral_dip", "transformation", "brassica"], ["NCBITaxon:3702"], {"mode": "floral_dip"}),
        ("agro_ternary_vir_helper", "Ternary-Vector High-Efficiency Monocot T-DNA Transfer", "dna-rna-crispr", "muted_ochre", ["ternary_vector", "maize_transformation", "agrobacterium"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_morphogenic_bbm_wus", "Morphogenic Regulator (BBM/WUS2) Assisted T-DNA Vector", "dna-rna-crispr", "sage_teal", ["bbm_wus2", "morphogenic_genes", "recalcitrant_crop"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_grf_gif_proto_regen", "GRF-GIF Chimera-Boosted Protoplast Shoot Regeneration", "cells-immune", "sage_teal", ["grf_gif", "protoplast_regeneration", "biotech"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_camelina_oilseed_dip", "Camelina Oilseed Floral-Dip Metabolic Engineering", "labware-assays", "muted_ochre", ["camelina", "floral_dip", "oilseed_biofuel"], ["AGRO:00000325"], {"mode": "floral_dip"}),
        ("agro_rhizogenes_hairy_root", "Agrobacterium rhizogenes Ri-Plasmid Hairy-Root Transfer", "dna-rna-crispr", "terracotta", ["hairy_root", "ri_plasmid", "rol_genes"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_viral_replicon_hdr", "Geminivirus Replicon T-DNA Donor for Plant HDR Knock-In", "dna-rna-crispr", "dusty_plum", ["geminivirus_replicon", "hdr", "plant_knockin"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_electroporation_proto", "Micro-Pulse Protoplast Electroporation DNA Delivery", "labware-assays", "slate_blue", ["electroporation", "protoplast", "transfection"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_vacuum_infiltration", "Vacuum-Infiltration Leaf & Bud Transient Expression", "labware-assays", "sage_teal", ["agroinfiltration", "nicotiana", "molecular_farming"], ["GO:0009405"], {"mode": "floral_dip"}),
        ("agro_ochrobactrum_alt_trans", "Non-Agrobacterium Ensifer/Ochrobactrum T-DNA Delivery", "viruses-microbes", "lab_graphite", ["ensifer", "alternative_vector", "plant_biotech"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
        ("agro_cisgenic_marker_free", "Marker-Free Cisgenic Crop-Native T-DNA Construct", "dna-rna-crispr", "sage_teal", ["cisgenesis", "marker_free", "precision_breeding"], ["SO:0000155"], {"mode": "ti_plasmid"}),
        ("agro_nanoparticle_cnt_leaf", "Carbon-Nanotube Passive Leaf-Cell Nucleic Acid Delivery", "dna-rna-crispr", "lab_graphite", ["nanocarrier", "plant_delivery", "sirna"], ["GO:0006304"], {"mode": "protoplast_rnp"}),
        ("agro_biopharming_vaccine", "Plant Molecular-Farming Transient Leaf Bioreactor", "labware-assays", "dusty_plum", ["molecular_farming", "transient_expression", "biologics"], ["GO:0009405"], {"mode": "floral_dip"}),
        ("agro_crown_gall_opine_tumor", "Wild-Type Agrobacterium Crown-Gall Opine Synthesis", "viruses-microbes", "terracotta", ["crown_gall", "opine", "phytopathology"], ["GO:0009405"], {"mode": "t4ss_transfer"}),
    ]),
    (render_32_gene_gun_biolistics, [
        ("biolistic_helium_gene_gun", "Biolistic Helium Gene-Gun Gold Microprojectile Chamber", "labware-assays", "muted_ochre", ["gene_gun", "biolistics", "gold_microparticles", "rupture_disk"], ["OBI:0000968"], {"mode": "gene_gun"}),
        ("biolistic_callus_regen_3step", "Explant-to-Callus-to-Plantlet Tissue-Culture Regeneration", "cells-immune", "sage_teal", ["callus_culture", "organogenesis", "auxin_cytokinin"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_somatic_embryo_seq", "Somatic Embryogenesis: Globular, Heart & Torpedo Stages", "animals-anatomy", "sage_teal", ["somatic_embryogenesis", "heart_stage", "totipotency"], ["GO:0010262"], {"mode": "somatic_embryo"}),
        ("biolistic_magenta_microprop", "Sterile Magenta-Box Clonal Micropropagation Plantlet", "labware-assays", "sage_teal", ["micropropagation", "ms_medium", "clonal_plantlet"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_chloroplast_plastid", "Chloroplast Plastome Transplastomic Biolistic Bombardment", "labware-assays", "sage_teal", ["transplastomic", "chloroplast_transformation", "biolistics"], ["GO:0009508"], {"mode": "gene_gun"}),
        ("biolistic_shoot_organogenesis", "High-Cytokinin De Novo Shoot-Meristem Organogenesis", "cells-immune", "dusty_plum", ["shoot_organogenesis", "wus_induction", "callus"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_embryogenic_maize", "Maize Immature-Embryo Type-II Somatic Embryogenesis", "animals-anatomy", "muted_ochre", ["maize_embryo", "somatic_embryo", "cereal_biotech"], ["NCBITaxon:4577"], {"mode": "somatic_embryo"}),
        ("biolistic_meristem_virus_free", "Shoot-Tip Cryotherapy & Virus-Free Meristem Culture", "labware-assays", "slate_blue", ["virus_free_plantlet", "meristem_culture", "germplasm"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_wheat_rnp_bombard", "Wheat Shoot-Apical-Meristem CRISPR-RNP Bombardment", "labware-assays", "terracotta", ["wheat_editing", "rnp_biolistics", "transgene_free"], ["NCBITaxon:4565"], {"mode": "gene_gun"}),
        ("biolistic_root_organogenesis", "High-Auxin Callus-to-Adventitious-Root Differentiation", "cells-immune", "terracotta", ["root_organogenesis", "auxin_ratio", "tissue_culture"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_coffee_cacao_emb", "Recalcitrant Woody-Crop Clonal Somatic Embryo Pipeline", "animals-anatomy", "terracotta", ["woody_crop", "somatic_embryo", "clonal_propagation"], ["GO:0010262"], {"mode": "somatic_embryo"}),
        ("biolistic_temporary_immersion", "Temporary-Immersion Bioreactor Clonal Plantlet Vessel", "labware-assays", "slate_blue", ["tib_bioreactor", "micropropagation", "agritech"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_tungsten_transient", "Tungsten Microprojectile Transient Promoter-Reporter Assay", "labware-assays", "lab_graphite", ["tungsten_particles", "transient_assay", "biolistics"], ["OBI:0000968"], {"mode": "gene_gun"}),
        ("biolistic_anther_dh_callus", "Anther-Culture Microspore Doubled-Haploid Callus Line", "cells-immune", "slate_blue", ["doubled_haploid", "anther_culture", "speed_breeding"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_artificial_seed", "Alginate-Encapsulated Synthetic Somatic-Embryo Seed", "animals-anatomy", "slate_blue", ["synthetic_seed", "somatic_embryo", "cryopreservation"], ["GO:0010262"], {"mode": "somatic_embryo"}),
        ("biolistic_orchid_protocorm", "Orchid Asymbiotic Protocorm-Like Body Micropropagation", "labware-assays", "dusty_plum", ["protocorm", "orchid_culture", "micropropagation"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_hdr_oligo_template", "Biolistic Co-Delivery of Cas9-RNP & ssODN HDR Template", "labware-assays", "dusty_plum", ["hdr_editing", "biolistics", "ssodn", "plant_genome"], ["GO:0006304"], {"mode": "gene_gun"}),
        ("biolistic_herbicide_select", "Selective-Media Kanamycin/Hygromycin Resistant Callus", "cells-immune", "muted_ochre", ["selectable_marker", "callus_selection", "transformation"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_conifer_embryo", "Conifer Spruce/Pine Clonal Forestry Somatic Embryos", "animals-anatomy", "sage_teal", ["conifer_forestry", "somatic_embryo", "reforestation"], ["GO:0010262"], {"mode": "somatic_embryo"}),
        ("biolistic_acclimatization_box", "In-Vitro Rooted Plantlet Ready for Ex-Vitro Hardening", "labware-assays", "sage_teal", ["acclimatization", "tissue_culture", "nursery"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_soybean_meristem", "Soybean Embryonic-Axis Biolistic Transformation Target", "labware-assays", "sage_teal", ["soybean_biotech", "biolistics", "meristem"], ["NCBITaxon:3847"], {"mode": "gene_gun"}),
        ("biolistic_suspension_by2", "Liquid Cell-Suspension & Friable Callus Proliferation", "cells-immune", "sage_teal", ["cell_suspension", "by2_cells", "friable_callus"], ["PO:0005052"], {"mode": "callus_regen"}),
        ("biolistic_totipotency_lec1", "LEC1/BBM Master-Regulator Totipotent Somatic Embryo", "animals-anatomy", "dusty_plum", ["lec1", "totipotency", "somatic_embryogenesis"], ["GO:0010262"], {"mode": "somatic_embryo"}),
        ("biolistic_endangered_cryo", "Endangered Plant Conservation In-Vitro Shoot Bank", "labware-assays", "muted_ochre", ["plant_conservation", "in_vitro_bank", "biodiversity"], ["OBI:0000968"], {"mode": "microprop"}),
        ("biolistic_viral_free_bombard", "Low-Pressure Soft-Tissue Leaf-Epidermis Gene-Gun Shot", "labware-assays", "terracotta", ["low_pressure_biolistics", "subcellular_localization", "gene_gun"], ["OBI:0000968"], {"mode": "gene_gun"}),
    ]),
    (render_33_drought_salinity_stress, [
        ("stress_drought_wilting_root", "Drought Phenotype: Cracked Soil, Wilted Leaves & Deep Root", "animals-anatomy", "terracotta", ["drought_stress", "wilting", "deep_taproot", "desiccation"], ["PECO:0007404"], {"stress": "drought"}),
        ("stress_salinity_sos1_nhx1", "Salinity Tolerance: SOS1 Na+ Efflux & NHX1 Vacuolar Sequestration", "cells-immune", "slate_blue", ["salinity_stress", "sos1", "nhx1", "halophyte"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_leaf_curl_therm", "Heat-Wave Stress: Leaf Rolling, Thermal Spike & HSP Response", "animals-anatomy", "terracotta", ["heat_stress", "leaf_rolling", "hsp", "climate_warming"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_aerenchyma", "Waterlogging Lysigenous Root Aerenchyma O2 Air Canals", "animals-anatomy", "slate_blue", ["aerenchyma", "waterlogging", "hypoxia", "rice_root"], ["PO:0005702"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_deep_forage", "DRO1-Mediated Deep-Rooted Drought-Avoidance Crop Phenotype", "animals-anatomy", "muted_ochre", ["dro1", "deep_rooting", "drought_avoidance"], ["TO:0000227"], {"stress": "drought"}),
        ("stress_salinity_halophyte", "Halophyte Salt-Gland & Hyper-Vacuolar NaCl Compartmentation", "cells-immune", "sage_teal", ["halophyte", "salt_tolerance", "vacuolar_sequestration"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_hsp_unfolded", "Thermal-Stress Leaf Photoinhibition & Chaperone Induction", "animals-anatomy", "muted_ochre", ["hsf_hsp", "thermotolerance", "heat_shock"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_rice_rol", "Submerged Rice Cortical Aerenchyma & Radial O2 Barrier", "animals-anatomy", "sage_teal", ["radial_oxygen_loss", "rice_aerenchyma", "flooding"], ["NCBITaxon:4530"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_vapor_loss", "High-VPD Atmospheric-Drought Leaf Wilting & Vapor Flux", "animals-anatomy", "terracotta", ["atmospheric_drought", "vpd_stress", "transpiration"], ["PECO:0007404"], {"stress": "drought"}),
        ("stress_salinity_hkta_xylem", "HKT1;5 Xylem-Sap Na+ Unloading Protecting Shoot Leaves", "cells-immune", "terracotta", ["hkt1", "salt_exclusion", "wheat_salinity"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_night_respir", "Warm-Night Elevated Respiration & Grain-Yield Penalty", "animals-anatomy", "dusty_plum", ["night_warming", "respiration_loss", "climate_crop"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_maize_et", "Ethylene-Induced Cortical-Cell-Death Maize Aerenchyma", "animals-anatomy", "muted_ochre", ["maize_aerenchyma", "ethylene_pcd", "waterlogging"], ["NCBITaxon:4577"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_osmoprotect", "Trehalose/Proline-Buffered Drought-Resilient Crop Root", "animals-anatomy", "sage_teal", ["osmoprotectant", "proline", "drought_resilience"], ["PECO:0007404"], {"stress": "drought"}),
        ("stress_salinity_coastal_ag", "Coastal Seawater-Intrusion Saline-Soil Crop Tolerance", "cells-immune", "slate_blue", ["saline_agriculture", "coastal_intrusion", "climate_bio"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_compound_drought", "Combined Heat-and-Drought Compound Abiotic Stress Shoot", "animals-anatomy", "terracotta", ["compound_stress", "heat_drought", "crop_resilience"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_wetland_sedge", "Constitutive Wetland-Plant Schizogenous Aerenchyma Ring", "animals-anatomy", "slate_blue", ["schizogenous", "wetland_root", "aerenchyma"], ["PO:0005702"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_hydraulic_lim", "Soil-Root Disconnection Rhizosphere Gap Under Drought", "animals-anatomy", "lab_graphite", ["rhizosphere_gap", "root_shrinkage", "drought"], ["PECO:0007404"], {"stress": "drought"}),
        ("stress_salinity_k_na_ratio", "Cytosolic K+/Na+ Homeostasis Retention Under Salt Stress", "cells-immune", "dusty_plum", ["k_na_homeostasis", "sos_pathway", "salinity"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_thermo_priming", "Heat-Primed Epigenetic Thermomemory Acclimated Plant", "animals-anatomy", "sage_teal", ["thermomemory", "heat_priming", "epigenetics"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_pneumatoph", "Mangrove/Swamp Root-Cortex Aerenchyma Gas-Snorkel Tube", "animals-anatomy", "sage_teal", ["pneumatophore", "root_aeration", "aerenchyma"], ["PO:0005702"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_stay_green", "Stay-Green Sorghum Delayed-Senescence Drought Phenotype", "animals-anatomy", "sage_teal", ["stay_green", "sorghum", "terminal_drought"], ["NCBITaxon:4558"], {"stress": "drought"}),
        ("stress_salinity_ionic_phase", "Biphasic Osmotic-and-Ionic Salt Stress Cellular State", "cells-immune", "terracotta", ["ionic_toxicity", "salt_stress", "vacuole"], ["PECO:0007185"], {"stress": "salinity"}),
        ("stress_heat_stomatal_cool", "Transpirational Evaporative Cooling vs Thermal Stress", "animals-anatomy", "slate_blue", ["canopy_cooling", "heat_wave", "stomata"], ["PECO:0007027"], {"stress": "heat"}),
        ("stress_flooding_sub1_quiesc", "Submergence-Tolerant Low-O2 Root Cortical Aerenchyma", "animals-anatomy", "dusty_plum", ["submergence", "hypoxia_tolerance", "aerenchyma"], ["PO:0005702"], {"stress": "flooding_aerenchyma"}),
        ("stress_drought_arid_crack", "Severe Arid-Zone Soil Desiccation & Root-Water Mining", "animals-anatomy", "muted_ochre", ["arid_agriculture", "soil_desiccation", "drought"], ["PECO:0007404"], {"stress": "drought"}),
    ]),
    (render_34_vertical_hydroponics, [
        ("hydro_vertical_led_rack", "Multi-Tier Vertical-Farming LED Hydroponic Rack", "labware-assays", "sage_teal", ["vertical_farming", "cea", "led_spectrum", "hydroponics"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 3}),
        ("hydro_dwc_aerated_raft", "Deep-Water Culture (DWC) Floating Raft & Air-Stone Tank", "labware-assays", "slate_blue", ["dwc", "deep_water_culture", "aeration", "hydroponics"], ["AGRO:00000325"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_mist_chamber", "High-Pressure Aeroponic Mist Root-Zone Chamber", "labware-assays", "slate_blue", ["aeroponics", "mist_nozzle", "root_oxygenation"], ["AGRO:00000325"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_nutrient_gully", "Recirculating Nutrient-Film Technique (NFT) Sloped Gully", "labware-assays", "sage_teal", ["nft", "nutrient_film", "recirculating_hydroponics"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_red_blue_led", "Red-Blue-Far-Red Photomorphogenic Vertical Rack", "labware-assays", "dusty_plum", ["led_horticulture", "red_blue_spectrum", "vertical_farm"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 4}),
        ("hydro_dwc_aquaponics_nitrif", "Aquaponics Biofiltered Fish-Nutrient DWC Plant Raft", "labware-assays", "sage_teal", ["aquaponics", "nitrification", "circular_ag"], ["AGRO:00000325"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_seed_potato", "Disease-Free Aeroponic Seed-Potato Minituber Chamber", "labware-assays", "muted_ochre", ["minituber", "aeroponics", "seed_potato"], ["AGRO:00000325"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_leafy_greens", "Closed-Loop Water-Saving NFT Leafy-Green Production", "labware-assays", "sage_teal", ["leafy_greens", "water_saving", "nft_channel"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_speed_breed", "22-Hour Photoperiod Speed-Breeding Growth Rack", "labware-assays", "muted_ochre", ["speed_breeding", "controlled_environment", "crop_genetics"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 2}),
        ("hydro_dwc_hoagland_assay", "Standardized Hoagland-Solution Mineral-Deficiency DWC", "labware-assays", "slate_blue", ["hoagland_solution", "mineral_nutrition", "plant_assay"], ["OBI:0000968"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_space_veg", "Microgravity Closed-Loop Space-Habitat Aeroponic Module", "labware-assays", "dusty_plum", ["space_agriculture", "bioregenerative_life_support", "aeroponics"], ["AGRO:00000325"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_ec_ph_dosing", "Automated EC/pH Sensor-Feedback NFT Nutrient Loop", "labware-assays", "slate_blue", ["ec_ph_control", "precision_hydroponics", "nft"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_dwarf_tomato", "CRISPR Compact-Architecture Urban Vertical-Farm Rack", "labware-assays", "terracotta", ["urban_farming", "compact_crop", "vertical_rack"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 3}),
        ("hydro_dwc_dissolved_o2", "High-Dissolved-Oxygen Root-Rot-Preventing DWC Tank", "labware-assays", "slate_blue", ["dissolved_oxygen", "pythium_prevention", "dwc"], ["AGRO:00000325"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_ultrasonic", "Ultrasonic Fogponic Fine-Droplet Root-Hair Chamber", "labware-assays", "sage_teal", ["fogponics", "ultrasonic_mist", "aeroponics"], ["AGRO:00000325"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_strawberry_gutter", "Elevated Greenhouse NFT Berry Gutter System", "labware-assays", "terracotta", ["greenhouse", "berry_hydroponics", "nft"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_co2_enrich", "CO2-Enriched 1000-ppm Closed Vertical Plant Factory", "labware-assays", "sage_teal", ["co2_enrichment", "plant_factory", "cea"], ["PECO:0007152"], {"sys": "vertical_rack", "tiers": 4}),
        ("hydro_dwc_rhizosphere_micro", "Beneficial-Microbe Inoculated Hydroponic DWC Tank", "labware-assays", "dusty_plum", ["hydroponic_microbiome", "biocontrol", "dwc"], ["AGRO:00000325"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_root_exud", "Soil-Free Aeroponic Root-Exudate Metabolite Collector", "labware-assays", "muted_ochre", ["root_exudates", "metabolomics", "aeroponics"], ["OBI:0000968"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_solar_greenhouse", "Solar-Powered Off-Grid Arid-Region NFT Hydroponics", "labware-assays", "muted_ochre", ["solar_hydroponics", "arid_food_security", "nft"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_pharm_leaf", "Molecular-Farming Nicotiana Vertical Biomass Rack", "labware-assays", "dusty_plum", ["molecular_farming", "vertical_rack", "bioproduction"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 2}),
        ("hydro_dwc_salt_screen", "High-Throughput Hydroponic Salinity-Screening Tank", "labware-assays", "terracotta", ["salinity_screen", "phenotyping", "dwc"], ["PECO:0007185"], {"sys": "dwc_aerated"}),
        ("hydro_aeroponic_water_95", "95-Percent Water-Reduction Closed Aeroponic Tower", "labware-assays", "sage_teal", ["water_efficiency", "aeroponics", "sustainable_ag"], ["AGRO:00000325"], {"sys": "aeroponic_mist"}),
        ("hydro_nft_ebbflow_hybrid", "Hybrid Ebb-and-Flow / NFT Recirculating Bench", "labware-assays", "lab_graphite", ["ebb_and_flow", "nft", "hydroponics"], ["AGRO:00000325"], {"sys": "nft_channel"}),
        ("hydro_vertical_hv_herb", "High-Value Culinary & Medicinal Herb Vertical Rack", "labware-assays", "sage_teal", ["vertical_farming", "secondary_metabolites", "cea"], ["AGRO:00000325"], {"sys": "vertical_rack", "tiers": 3}),
    ]),
    (render_35_algal_photobioreactor, [
        ("pbr_tubular_serpentine", "Tubular Serpentine Glass Microalgal Photobioreactor", "labware-assays", "sage_teal", ["photobioreactor", "tubular_pbr", "microalgae", "degasser"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_co2_sparge", "Flat-Panel High-Surface-Area Algal Photobioreactor", "labware-assays", "sage_teal", ["flat_panel_pbr", "co2_sparger", "photosynthesis"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_bubble_column", "Draft-Tube Airlift Bubble-Column Photobioreactor", "labware-assays", "slate_blue", ["airlift_pbr", "bubble_column", "microalgae"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_open_raceway_paddle", "Open-Pond Paddlewheel Raceway Microalgal Basin", "labware-assays", "sage_teal", ["raceway_pond", "paddlewheel", "algal_biomass"], ["AGRO:00000325"], {"design": "raceway"}),
        ("pbr_tubular_astaxanthin", "Haematococcus Astaxanthin Carotenoid Tubular PBR", "labware-assays", "terracotta", ["astaxanthin", "haematococcus", "tubular_pbr"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_flue_gas", "Industrial Flue-Gas CO2-Capture Flat-Panel Algal PBR", "labware-assays", "slate_blue", ["flue_gas_capture", "carbon_utilization", "flat_panel"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_biohydrogen", "Sulfur-Deprived Chlamydomonas Biohydrogen Airlift PBR", "labware-assays", "dusty_plum", ["biohydrogen", "chlamydomonas", "airlift_pbr"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_raceway_spirulina", "Alkaline Arthrospira (Spirulina) Protein Raceway Pond", "labware-assays", "sage_teal", ["spirulina", "single_cell_protein", "raceway_pond"], ["AGRO:00000325"], {"design": "raceway"}),
        ("pbr_tubular_nannochloropsis", "Marine Nannochloropsis Omega-3 EPA Tubular PBR", "labware-assays", "slate_blue", ["nannochloropsis", "omega_3", "microalgae"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_facade", "Urban Building-Integrated Solar-Biofacade Algal Panel", "labware-assays", "sage_teal", ["biofacade", "urban_carbon_capture", "flat_panel"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_cyanobact_sucr", "Engineered Sucrose-Secreting Cyanobacteria Airlift PBR", "labware-assays", "sage_teal", ["synechococcus", "sucrose_secretion", "synthetic_bio"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_raceway_wastewater", "Municipal Wastewater Nutrient-Remediation Algal Pond", "labware-assays", "muted_ochre", ["phycoremediation", "wastewater", "raceway_pond"], ["ENVO:00002001"], {"design": "raceway"}),
        ("pbr_tubular_saf_jetfuel", "Algal Triacylglycerol Lipid-to-Aviation-Biofuel PBR", "labware-assays", "muted_ochre", ["algal_biofuel", "saf", "lipid_accumulation"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_led_indoor", "LED-Lit High-Density Flat-Panel Photobioreactor", "labware-assays", "dusty_plum", ["led_pbr", "flat_panel", "high_density_algae"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_diatom_silica", "Marine Diatom Bioproduction & Silica Airlift Column", "labware-assays", "muted_ochre", ["diatom", "fucoxanthin", "airlift_pbr"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_raceway_dunaliella_salt", "Hypersaline Dunaliella Beta-Carotene Raceway Basin", "labware-assays", "terracotta", ["dunaliella", "beta_carotene", "saline_pond"], ["AGRO:00000325"], {"design": "raceway"}),
        ("pbr_tubular_o2_degasser", "Continuous O2-Stripping Degasser Loop Photobioreactor", "labware-assays", "slate_blue", ["oxygen_degassing", "tubular_pbr", "bioprocess"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_space_o2", "Closed-Loop Spacecraft O2-Regenerating Algal Panel", "labware-assays", "slate_blue", ["life_support", "oxygen_regeneration", "flat_panel"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_phycocyanin", "Cyanobacterial Phycocyanin Natural-Pigment Airlift PBR", "labware-assays", "slate_blue", ["phycocyanin", "biopigment", "airlift_pbr"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_raceway_methane_biogas", "Biogas-CO2 Upgrading Microalgal-Bacterial Raceway Pond", "labware-assays", "sage_teal", ["biogas_upgrading", "circular_bioeconomy", "raceway"], ["AGRO:00000325"], {"design": "raceway"}),
        ("pbr_tubular_bioplastic_phb", "Photosynthetic PHB Bioplastic Cyanobacterial Tubular PBR", "labware-assays", "dusty_plum", ["phb_bioplastic", "cyanobacteria", "tubular_pbr"], ["OBI:0000968"], {"design": "tubular"}),
        ("pbr_flat_panel_red_alga", "Porphyridium Sulfated-Polysaccharide Flat-Panel PBR", "labware-assays", "terracotta", ["porphyridium", "red_microalgae", "flat_panel"], ["OBI:0000968"], {"design": "flat_panel"}),
        ("pbr_airlift_mixotrophic", "Mixotrophic Acetate-Light Boosted Algal Airlift Column", "labware-assays", "sage_teal", ["mixotrophy", "algal_fermentation", "airlift_pbr"], ["OBI:0000968"], {"design": "airlift"}),
        ("pbr_raceway_carbon_sink", "Algal Carbon-Capture & Deep-Burial Biomass Raceway", "labware-assays", "lab_graphite", ["carbon_removal", "algal_cdr", "raceway_pond"], ["ENVO:00000033"], {"design": "raceway"}),
        ("pbr_tubular_chlamy_recom", "Recombinant Protein-Expressing Chlamydomonas Tubular PBR", "labware-assays", "dusty_plum", ["recombinant_algae", "chlamydomonas", "tubular_pbr"], ["OBI:0000968"], {"design": "tubular"}),
    ]),
    (render_36_soil_carbon_sequestration, [
        ("soc_deep_root_carbon_pump", "Deep-Rooted Perennial Soil Organic Carbon (SOC) Pump", "signaling-arrows", "sage_teal", ["soil_carbon", "soc", "maom", "carbon_sequestration"], ["ENVO:00001998"], {"depth": 54.0, "tillage": False}),
        ("soc_maom_mineral_humus", "Mineral-Associated Organic Matter (MAOM) Clay-Humus Storage", "animals-anatomy", "muted_ochre", ["maom", "clay_humus", "persistent_carbon"], ["ENVO:00001998"], {"depth": 48.0, "tillage": False}),
        ("soc_no_till_retention", "Conservation No-Till Multi-Horizon Soil Carbon Retention", "animals-anatomy", "sage_teal", ["no_till", "conservation_ag", "soil_horizons"], ["AGRO:00000325"], {"depth": 50.0, "tillage": False}),
        ("soc_conventional_tillage_loss", "Conventional Tillage Disturbance & Soil CO2 Efflux Loss", "signaling-arrows", "terracotta", ["tillage_loss", "soil_respiration", "co2_efflux"], ["AGRO:00000325"], {"depth": 36.0, "tillage": True}),
        ("soc_suberin_rich_deep_crop", "Engineered Suberin-Rich Deep-Root Carbon-Drawdown Crop", "animals-anatomy", "sage_teal", ["suberin_roots", "harnessing_plants", "cdr"], ["ENVO:00001998"], {"depth": 56.0, "tillage": False}),
        ("soc_cover_crop_winter_pump", "Winter Cover-Crop Living-Root Rhizosphere Carbon Pump", "animals-anatomy", "sage_teal", ["cover_crop", "living_roots", "regenerative_ag"], ["AGRO:00000325"], {"depth": 44.0, "tillage": False}),
        ("soc_microbial_necromass", "Microbial Carbon Pump: Necromass Entombment in Subsoil", "viruses-microbes", "dusty_plum", ["microbial_necromass", "maom", "soil_carbon"], ["ENVO:00001998"], {"depth": 52.0, "tillage": False}),
        ("soc_prairie_mollisol_profile", "Tallgrass Prairie Deep Carbon-Rich Mollisol Profile", "animals-anatomy", "muted_ochre", ["mollisol", "prairie_soil", "perennial_grass"], ["ENVO:00001998"], {"depth": 56.0, "tillage": False}),
        ("soc_root_exudate_priming", "Rhizosphere Exudate-Driven Microbial Soil-Carbon Cycling", "signaling-arrows", "slate_blue", ["root_exudates", "rhizosphere_priming", "soil_c"], ["ENVO:00001998"], {"depth": 42.0, "tillage": True}),
        ("soc_wheatgrass_perennial_grain", "Perennial Intermediate Wheatgrass Deep Fibrous Carbon-Storing Root", "animals-anatomy", "sage_teal", ["perennial_grain", "intermediate_wheatgrass", "deep_roots"], ["AGRO:00000325"], {"depth": 58.0, "tillage": False}),
        ("soc_pom_particulate_organic", "Particulate Organic Matter (POM) Macro-Aggregate Horizon", "animals-anatomy", "muted_ochre", ["pom", "soil_aggregates", "organic_matter"], ["ENVO:00001998"], {"depth": 40.0, "tillage": False}),
        ("soc_permafrost_thaw_efflux", "Warming Soil-Horizon Carbon Destabilization & CO2 Release", "signaling-arrows", "terracotta", ["soil_warming", "carbon_feedback", "climate_bio"], ["PECO:0007027"], {"depth": 38.0, "tillage": True}),
        ("soc_rotational_grazing_past", "Rotational-Grazing Pasture Root-Biomass Carbon Accrual", "animals-anatomy", "sage_teal", ["silvopasture", "grassland_carbon", "soil_health"], ["AGRO:00000325"], {"depth": 50.0, "tillage": False}),
        ("soc_mycorrhizal_c_sink", "Root-to-Mycorrhiza Subsoil Carbon Transfer & Stabilization", "signaling-arrows", "dusty_plum", ["mycorrhizal_carbon", "subsoil_c", "climate_bio"], ["ENVO:00001998"], {"depth": 52.0, "tillage": False}),
        ("soc_methanotroph_oxidation", "Upland-Soil Methanotroph CH4 Oxidation & Carbon Sink", "viruses-microbes", "slate_blue", ["methanotroph", "methane_sink", "soil_microbiome"], ["ENVO:00001998"], {"depth": 46.0, "tillage": False}),
        ("soc_erosion_degraded_a_hor", "Degraded Eroded Topsoil Low-SOC Agricultural Profile", "animals-anatomy", "terracotta", ["soil_erosion", "topsoil_loss", "degradation"], ["ENVO:00001998"], {"depth": 34.0, "tillage": True}),
        ("soc_compost_amendment_o", "Compost-Amended Thickened Organic O-Horizon Soil", "animals-anatomy", "muted_ochre", ["compost", "organic_horizon", "soil_restoration"], ["AGRO:00000325"], {"depth": 48.0, "tillage": False}),
        ("soc_deep_subsoil_b_horizon", "B-Horizon Deep Subsoil Slow-Turnover Carbon Vault", "animals-anatomy", "lab_graphite", ["subsoil_carbon", "b_horizon", "residence_time"], ["ENVO:00001998"], {"depth": 56.0, "tillage": False}),
        ("soc_legume_c_n_stoich", "Legume-Enhanced Soil C:N Stoichiometry & Humification", "animals-anatomy", "sage_teal", ["c_n_ratio", "legume_cover", "humification"], ["AGRO:00000325"], {"depth": 46.0, "tillage": False}),
        ("soc_n2o_fertilizer_flux", "Over-Fertilized Denitrification N2O & CO2 Soil Flux", "signaling-arrows", "terracotta", ["nitrous_oxide", "denitrification", "ghg_flux"], ["AGRO:00000325"], {"depth": 38.0, "tillage": True}),
        ("soc_rice_awd_methane_cut", "Alternate-Wetting-and-Drying (AWD) Low-Methane Rice Soil", "animals-anatomy", "slate_blue", ["awd_rice", "methane_mitigation", "climate_ag"], ["NCBITaxon:4530"], {"depth": 44.0, "tillage": False}),
        ("soc_terra_preta_anthrosol", "Amazonian Terra Preta Pyrogenic Dark-Earth Carbon Profile", "animals-anatomy", "lab_graphite", ["terra_preta", "pyrogenic_carbon", "anthrosol"], ["ENVO:00001998"], {"depth": 54.0, "tillage": False}),
        ("soc_c4_bioenergy_miscanthus", "Miscanthus Bioenergy Cropland Deep Soil Carbon Accrual", "animals-anatomy", "sage_teal", ["miscanthus", "bioenergy_soc", "climate_bio"], ["AGRO:00000325"], {"depth": 56.0, "tillage": False}),
        ("soc_earthworm_bioturbation", "Bioturbation & Cast-Aggregate Soil Carbon Incorporation", "animals-anatomy", "muted_ochre", ["bioturbation", "soil_structure", "soc"], ["ENVO:00001998"], {"depth": 50.0, "tillage": False}),
        ("soc_mrv_soil_core_verify", "MRV Verified Soil Organic Carbon Stock Profile", "animals-anatomy", "slate_blue", ["carbon_mrv", "soil_core", "climate_verification"], ["ENVO:00001998"], {"depth": 52.0, "tillage": False}),
    ]),
    (render_37_biochar_microbial_ccus, [
        ("ccus_biochar_honeycomb", "Porous Honeycomb Biochar Carbon Matrix & Microbial Habitat", "proteins-molecules", "lab_graphite", ["biochar", "pyrogenic_carbon", "porosity", "cdr"], ["ENVO:00001998"], {"mode": "biochar_pores"}),
        ("ccus_biomass_pyrolysis_kiln", "Anoxic Biomass Pyrolysis Reactor (Biochar + Syngas)", "labware-assays", "terracotta", ["pyrolysis", "biochar_production", "syngas", "beccs"], ["OBI:0000968"], {"mode": "pyrolysis"}),
        ("ccus_basalt_rock_weathering", "Enhanced Basalt Silicate Rock Weathering CO2 Drawdown", "signaling-arrows", "slate_blue", ["enhanced_weathering", "basalt", "bicarbonate", "erw"], ["ENVO:00001998"], {"mode": "rock_weathering"}),
        ("ccus_microbial_electrosyn", "Microbial Electrosynthesis Autotrophic CO2-to-Fuel Cell", "labware-assays", "slate_blue", ["microbial_electrosynthesis", "ccus", "biofilm_cathode"], ["OBI:0000968"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_cec_nutrients", "High-CEC Biochar Cation-Exchange Nutrient Retention Matrix", "proteins-molecules", "sage_teal", ["biochar_cec", "nutrient_retention", "soil_amendment"], ["AGRO:00000325"], {"mode": "biochar_pores"}),
        ("ccus_slow_pyrolysis_600c", "High-Stability 600C Slow-Pyrolysis Recalcitrant Biochar", "labware-assays", "lab_graphite", ["slow_pyrolysis", "aromatic_carbon", "permanence"], ["OBI:0000968"], {"mode": "pyrolysis"}),
        ("ccus_olivine_alkalinity", "Cropland Silicate Weathering & Soil-pH Liming Co-Benefit", "signaling-arrows", "sage_teal", ["silicate_weathering", "soil_liming", "crop_yield"], ["AGRO:00000325"], {"mode": "rock_weathering"}),
        ("ccus_acetogen_wood_ljung", "Wood-Ljungdahl Acetogen CO2-to-Acetate Bioreactor", "labware-assays", "sage_teal", ["wood_ljungdahl", "acetogen", "gas_fermentation"], ["GO:0015977"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_water_holding", "Hydrophilic Biochar Micropore Drought Water Retention", "proteins-molecules", "slate_blue", ["water_holding_capacity", "biochar", "drought_soil"], ["AGRO:00000325"], {"mode": "biochar_pores"}),
        ("ccus_crop_residue_gasif", "Agricultural Crop-Residue Gasification & Char Recovery", "labware-assays", "muted_ochre", ["crop_residue", "gasification", "bioenergy"], ["AGRO:00000325"], {"mode": "pyrolysis"}),
        ("ccus_carbonate_mineralize", "Pedogenic Calcium-Carbonate Mineral Carbon Sequestration", "signaling-arrows", "muted_ochre", ["pedogenic_carbonate", "mineralization", "erw"], ["ENVO:00001998"], {"mode": "rock_weathering"}),
        ("ccus_formate_assimilation", "Electro-Microbial CO2-to-Formate Formatotrophic Synthesis", "labware-assays", "dusty_plum", ["formate", "formatotrophy", "synthetic_carbon_capture"], ["GO:0015977"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_n2o_suppress", "Biochar Redox-Electron-Shuttle Suppressing Soil N2O", "proteins-molecules", "dusty_plum", ["n2o_mitigation", "biochar_redox", "denitrification"], ["ENVO:00001998"], {"mode": "biochar_pores"}),
        ("ccus_hydrothermal_carboniz", "Wet-Biomass Hydrothermal Carbonization (Hydrochar) Unit", "labware-assays", "slate_blue", ["hydrochar", "htc", "wet_biomass"], ["OBI:0000968"], {"mode": "pyrolysis"}),
        ("ccus_ocean_alkalinity_river", "Watershed Bicarbonate Export to Ocean Alkalinity Sink", "signaling-arrows", "slate_blue", ["alkalinity_export", "erw", "blue_carbon"], ["ENVO:00000015"], {"mode": "rock_weathering"}),
        ("ccus_knallgas_cupriavidus", "H2-Oxidizing Cupriavidus CO2-to-Protein/PHB Reactor", "labware-assays", "muted_ochre", ["knallgas", "cupriavidus", "single_cell_protein"], ["OBI:0000968"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_heavy_sorb", "Contaminated-Soil Biochar Heavy-Metal Remediation Sorbent", "proteins-molecules", "terracotta", ["biochar_remediation", "adsorption", "heavy_metals"], ["PECO:0007290"], {"mode": "biochar_pores"}),
        ("ccus_beccs_bioenergy_stack", "BECCS Bioenergy Pyrolysis with Permanent Carbon Capture", "labware-assays", "sage_teal", ["beccs", "negative_emissions", "climate_bio"], ["OBI:0000968"], {"mode": "pyrolysis"}),
        ("ccus_rhizosphere_erw_fungi", "Mycorrhizal-Accelerated Silicate-Rock Bio-Weathering", "signaling-arrows", "dusty_plum", ["bioweathering", "mycorrhiza", "basalt_erw"], ["ENVO:00001998"], {"mode": "rock_weathering"}),
        ("ccus_methanogen_e_methane", "Electromethanogenesis CO2-to-Renewable-Methane Cell", "labware-assays", "terracotta", ["electromethanogenesis", "power_to_gas", "ccus"], ["OBI:0000968"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_inoculated", "PGPR-Inoculated Biochar Biofertilizer Carrier Matrix", "proteins-molecules", "sage_teal", ["biochar_carrier", "pgpr", "biofertilizer"], ["AGRO:00000325"], {"mode": "biochar_pores"}),
        ("ccus_forestry_slash_char", "Wildfire-Fuel Thinning Mobile Pyrolysis Biochar Kiln", "labware-assays", "terracotta", ["wildfire_mitigation", "forestry_biochar", "pyrolysis"], ["ENVO:01000174"], {"mode": "pyrolysis"}),
        ("ccus_wollastonite_soil_erw", "Fast-Reacting Wollastonite Cropland Carbon Drawdown", "signaling-arrows", "lab_graphite", ["wollastonite", "erw", "carbon_removal"], ["ENVO:00001998"], {"mode": "rock_weathering"}),
        ("ccus_cell_free_co2_cascade", "Cell-Free Enzymatic Bio-Electrocatalytic CO2 Fixation", "labware-assays", "sage_teal", ["cell_free_biocatalysis", "co2_fixation", "synthetic_bio"], ["GO:0015977"], {"mode": "microbial_ccus"}),
        ("ccus_biochar_millennial_c", "Millennial-Scale Graphitic Biochar Carbon Sequestration", "proteins-molecules", "lab_graphite", ["millennial_carbon", "biochar_permanence", "cdr"], ["ENVO:00001998"], {"mode": "biochar_pores"}),
    ]),
    (render_38_crop_canopy_phenotyping, [
        ("pheno_uav_multispectral_ndvi", "UAV Multispectral Drone Canopy NDVI & Stress Mapping", "labware-assays", "sage_teal", ["uav_phenotyping", "ndvi", "precision_ag", "remote_sensing"], ["AGRO:00000325"], {"mode": "uav_ndvi"}),
        ("pheno_eddy_covariance_tower", "Eddy-Covariance NEE CO2 & Evapotranspiration Flux Tower", "labware-assays", "slate_blue", ["eddy_covariance", "flux_tower", "nee", "climate_bio"], ["ENVO:01000254"], {"mode": "flux_tower"}),
        ("pheno_rhizotron_root_imaging", "Transparent Rhizotron Root-System-Architecture (RSA) Box", "labware-assays", "muted_ochre", ["rhizotron", "root_phenotyping", "rsa", "imaging"], ["TO:0000227"], {"mode": "rhizotron"}),
        ("pheno_pam_kautsky_fv_fm", "PAM Chlorophyll-Fluorescence Kautsky Induction (Fv/Fm)", "signaling-arrows", "sage_teal", ["pam_fluorescence", "fv_fm", "kautsky_curve", "psii"], ["GO:0015979"], {"mode": "pam_fluor"}),
        ("pheno_uav_thermal_canopy", "Thermal-Infrared UAV Canopy Stomatal-Conductance Scan", "labware-assays", "terracotta", ["thermal_imaging", "canopy_temperature", "drought_screen"], ["TO:0001010"], {"mode": "uav_ndvi"}),
        ("pheno_flux_forest_gpp", "Forest-Canopy Gross Primary Productivity (GPP) Flux Tower", "labware-assays", "sage_teal", ["gpp", "ameriflux", "forest_carbon_flux"], ["ENVO:01000174"], {"mode": "flux_tower"}),
        ("pheno_minirhizotron_tube", "In-Situ Field Root-Turnover Rhizotron Imaging Grid", "labware-assays", "terracotta", ["minirhizotron", "root_dynamics", "field_phenotyping"], ["TO:0000227"], {"mode": "rhizotron"}),
        ("pheno_pam_npq_quenching", "Pulse-Amplitude-Modulated Fm' NPQ Quenching Trace", "signaling-arrows", "terracotta", ["pam_npq", "fm_prime", "photoprotection"], ["GO:0010196"], {"mode": "pam_fluor"}),
        ("pheno_uav_hyperspectral_sif", "Hyperspectral Solar-Induced Fluorescence (SIF) Drone Scan", "labware-assays", "dusty_plum", ["sif", "hyperspectral", "photosynthesis_remote_sensing"], ["GO:0015979"], {"mode": "uav_ndvi"}),
        ("pheno_flux_cropland_wue", "Agricultural Cropland Water-Use-Efficiency Flux Tower", "labware-assays", "muted_ochre", ["cropland_flux", "evapotranspiration", "wue"], ["AGRO:00000325"], {"mode": "flux_tower"}),
        ("pheno_rhizotron_drought_rsa", "Deep-Steep Drought-Adapted Root Rhizobox Screen", "labware-assays", "sage_teal", ["drought_rsa", "rhizobox", "crop_breeding"], ["PECO:0007404"], {"mode": "rhizotron"}),
        ("pheno_pam_ojip_transient", "Fast Polyphasic OJIP Chlorophyll-a Fluorescence Curve", "signaling-arrows", "slate_blue", ["ojip", "psii_kinetics", "fluorescence"], ["GO:0015979"], {"mode": "pam_fluor"}),
        ("pheno_uav_lidar_canopy_3d", "UAV LiDAR 3D Canopy Height & Lodging Architecture Scan", "labware-assays", "slate_blue", ["lidar", "canopy_structure", "phenomics"], ["AGRO:00000325"], {"mode": "uav_ndvi"}),
        ("pheno_flux_methane_wetland", "Wetland Eddy-Covariance CH4 & CO2 Greenhouse-Gas Tower", "labware-assays", "dusty_plum", ["methane_flux", "wetland_tower", "climate_bio"], ["ENVO:00000043"], {"mode": "flux_tower"}),
        ("pheno_rhizotron_p_foraging", "Shallow-Angle Topsoil Phosphorus-Foraging Root Box", "labware-assays", "dusty_plum", ["topsoil_foraging", "phosphate_rsa", "rhizotron"], ["TO:0000227"], {"mode": "rhizotron"}),
        ("pheno_pam_heat_fo_rise", "Heat-Stress Elevated Fo & Depressed Fv/Fm PAM Curve", "signaling-arrows", "terracotta", ["heat_fv_fm", "psii_damage", "pam_assay"], ["PECO:0007027"], {"mode": "pam_fluor"}),
        ("pheno_uav_disease_scouting", "Precision-Agriculture Early Foliar-Disease Drone Detection", "labware-assays", "terracotta", ["disease_scouting", "precision_ag", "uav"], ["AGRO:00000325"], {"mode": "uav_ndvi"}),
        ("pheno_flux_urban_green", "Urban-Forest Microclimate & Carbon-Sink Flux Tower", "labware-assays", "lab_graphite", ["urban_ecology", "flux_tower", "microclimate"], ["ENVO:01000254"], {"mode": "flux_tower"}),
        ("pheno_rhizotron_nodule_scan", "Legume Root-Nodule Spatial Distribution Rhizotron Image", "labware-assays", "sage_teal", ["nodule_phenotyping", "rhizotron", "legume"], ["PO:0003023"], {"mode": "rhizotron"}),
        ("pheno_pam_cold_photoinhib", "Chilling-Induced Sustained Photoinhibition PAM Trace", "signaling-arrows", "slate_blue", ["chilling_photoinhibition", "fv_fm", "pam"], ["PECO:0007036"], {"mode": "pam_fluor"}),
        ("pheno_uav_nitrogen_vri", "Variable-Rate Nitrogen-Status Chlorophyll-Index Drone", "labware-assays", "sage_teal", ["variable_rate_n", "chlorophyll_index", "precision_ag"], ["PECO:0007102"], {"mode": "uav_ndvi"}),
        ("pheno_flux_tundra_permaf", "Arctic-Tundra Permafrost Carbon-Balance Flux Tower", "labware-assays", "slate_blue", ["arctic_tundra", "carbon_balance", "flux_tower"], ["ENVO:01000180"], {"mode": "flux_tower"}),
        ("pheno_rhizotron_ml_segment", "AI-Segmented High-Throughput Root-Traits Rhizobox", "labware-assays", "slate_blue", ["ai_phenotyping", "root_segmentation", "rhizotron"], ["TO:0000227"], {"mode": "rhizotron"}),
        ("pheno_pam_yield_phi_psii", "Light-Adapted Operating PSII Quantum Efficiency (PhiPSII)", "signaling-arrows", "muted_ochre", ["phi_psii", "electron_transport_rate", "pam"], ["GO:0015979"], {"mode": "pam_fluor"}),
        ("pheno_uav_gantry_field_sc", "Automated Field-Phenotyping Multi-Sensor Plot Scanner", "labware-assays", "lab_graphite", ["field_phenomics", "gantry_scanner", "breeding"], ["AGRO:00000325"], {"mode": "uav_ndvi"}),
    ]),
    (render_39_agroforestry_intercropping, [
        ("agrofor_alley_cropping", "Alley-Cropping Stratified Tree-Row & Crop-Alley System", "animals-anatomy", "sage_teal", ["agroforestry", "alley_cropping", "regenerative_ag"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_root_niche_part", "Complementary Root Niche Partitioning & Hydraulic Lift", "signaling-arrows", "slate_blue", ["root_partitioning", "hydraulic_lift", "agroforestry"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_push_pull_biocontrol", "Push-Pull Semiochemical Intercropping Pest Control", "signaling-arrows", "terracotta", ["push_pull", "desmodium", "napier_grass", "ipm"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_windbreak_hedgerow", "Windbreak Shelterbelt & Pollinator Hedgerow Corridor", "animals-anatomy", "sage_teal", ["windbreak", "shelterbelt", "pollinator_corridor"], ["AGRO:00000325"], {"mode": "hedgerow"}),
        ("agrofor_shade_coffee_cacao", "Shade-Grown Overstory Coffee & Cacao Agroforestry", "animals-anatomy", "muted_ochre", ["shade_coffee", "cacao_agroforestry", "biodiversity"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_three_sisters_poly", "Three-Sisters Maize-Bean-Squash Polyculture Synergy", "animals-anatomy", "sage_teal", ["polyculture", "milpa", "legume_intercrop"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_volatile_herbivory", "HIPV Plant-Volatile Natural-Enemy Recruitment Intercrop", "signaling-arrows", "dusty_plum", ["hipv", "biological_control", "intercropping"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_riparian_buffer", "Riparian Tree-Grass Buffer Filtering Agricultural Runoff", "animals-anatomy", "slate_blue", ["riparian_buffer", "nitrate_filter", "watershed"], ["ENVO:01000254"], {"mode": "hedgerow"}),
        ("agrofor_silvoarable_walnut", "Temperate Silvoarable Walnut-Wheat Carbon Agroforestry", "animals-anatomy", "muted_ochre", ["silvoarable", "carbon_farming", "agroforestry"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_cereal_legume_n", "Cereal-Legume Strip Intercropping Biological N Transfer", "signaling-arrows", "sage_teal", ["strip_intercropping", "n_transfer", "legume"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_striga_witchweed", "Desmodium Root-Exudate Suppression of Striga Parasite", "signaling-arrows", "terracotta", ["striga_control", "desmodium", "allelopathy"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_beetle_bank_strip", "Perennial Wildflower & Beetle-Bank Biocontrol Strip", "animals-anatomy", "dusty_plum", ["beetle_bank", "conservation_biocontrol", "hedgerow"], ["AGRO:00000325"], {"mode": "hedgerow"}),
        ("agrofor_agrivoltaics_shade", "Microclimate-Buffered Partial-Shade Dual-Use Cropping", "animals-anatomy", "slate_blue", ["microclimate", "evaporation_reduction", "alley_crop"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_deep_nutrient_pump", "Deep-Rooted Tree Safety-Net Recycling Leached Nitrate", "signaling-arrows", "muted_ochre", ["nutrient_safety_net", "nitrate_recovery", "agroforestry"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_marigold_nematode", "Companion-Plant Allelopathic Nematode-Repelling Border", "signaling-arrows", "muted_ochre", ["companion_planting", "allelopathy", "pest_defense"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_erosion_contour", "Contour-Planted Terraced Tree-Grass Erosion Barrier", "animals-anatomy", "terracotta", ["contour_farming", "erosion_control", "hedgerow"], ["AGRO:00000325"], {"mode": "hedgerow"}),
        ("agrofor_fodder_bank_leuca", "Nitrogen-Fixing Legume-Tree Alley-Cropping Fodder Bank", "animals-anatomy", "sage_teal", ["fodder_tree", "gliricidia", "agroforestry"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_overyielding_ler", "Land-Equivalent-Ratio (LER > 1) Overyielding Polyculture", "signaling-arrows", "sage_teal", ["overyielding", "ler", "complementarity"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_trap_crop_border", "Perimeter Trap-Crop Diverting Herbivores from Cash Crop", "signaling-arrows", "terracotta", ["trap_crop", "ipm", "pesticide_reduction"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_silvopasture_cool", "Silvopasture Shade-Tree Heat-Stress-Mitigated Pasture", "animals-anatomy", "sage_teal", ["silvopasture", "heat_mitigation", "climate_ag"], ["AGRO:00000325"], {"mode": "hedgerow"}),
        ("agrofor_food_forest_guild", "Multi-Strata Syntropic Food-Forest Plant Guild", "animals-anatomy", "sage_teal", ["syntropic_ag", "food_forest", "agroecology"], ["AGRO:00000325"], {"mode": "alley_crop"}),
        ("agrofor_p_mobilizing_lupin", "Cluster-Root Lupin Mobilizing Soil P for Intercropped Wheat", "signaling-arrows", "dusty_plum", ["phosphorus_facilitation", "lupin", "intercropping"], ["AGRO:00000325"], {"mode": "root_niche"}),
        ("agrofor_aphid_parasitoid", "Aphid-Repellent Aromatic Intercrop & Parasitoid Border", "signaling-arrows", "sage_teal", ["parasitoid", "aphid_control", "push_pull"], ["AGRO:00000325"], {"mode": "push_pull"}),
        ("agrofor_biodiversity_corrid", "Landscape-Scale Native-Flora Wildlife Hedgerow Corridor", "animals-anatomy", "muted_ochre", ["wildlife_corridor", "agroecology", "hedgerow"], ["ENVO:01000254"], {"mode": "hedgerow"}),
        ("agrofor_carbon_credit_alley", "Biomass-and-Soil Dual Carbon-Sink Agroforestry Alley", "animals-anatomy", "slate_blue", ["agroforestry_carbon", "climate_mitigation", "alley_crop"], ["AGRO:00000325"], {"mode": "alley_crop"}),
    ]),
    (render_40_coastal_blue_carbon_wetland, [
        ("bluec_mangrove_prop_roots", "Mangrove Prop-Root Tidal Sediment & Blue-Carbon Sink", "animals-anatomy", "sage_teal", ["mangrove", "blue_carbon", "prop_roots", "tidal_wetland"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_seagrass_meadow_burial", "Submerged Seagrass Meadow Benthic Blue-Carbon Burial", "animals-anatomy", "slate_blue", ["seagrass", "zostera", "blue_carbon", "sediment"], ["ENVO:01000051"], {"eco": "seagrass"}),
        ("bluec_sphagnum_peatland_dome", "Raised Sphagnum Peatland Bog Anoxic Carbon Dome", "animals-anatomy", "muted_ochre", ["peatland", "sphagnum", "catotelm", "carbon_store"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_kelp_forest_poc_export", "Giant Kelp Forest Macroalgal Deep-Ocean Carbon Export", "animals-anatomy", "sage_teal", ["kelp_forest", "macroalgae", "poc_export", "ocean_cdr"], ["ENVO:01000049"], {"eco": "kelp"}),
        ("bluec_mangrove_storm_surge", "Coastal Mangrove Wave-Attenuation & Shoreline Shield", "animals-anatomy", "slate_blue", ["coastal_resilience", "mangrove", "wave_damping"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_seagrass_posidonia_mat", "Posidonia oceanica Millennial Matte Carbon-Storage Bed", "animals-anatomy", "sage_teal", ["posidonia", "seagrass_matte", "blue_carbon"], ["ENVO:01000051"], {"eco": "seagrass"}),
        ("bluec_peatland_rewetting", "Peatland Paludiculture & Water-Table Rewetting Restoration", "animals-anatomy", "slate_blue", ["peatland_rewetting", "paludiculture", "climate_bio"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_kelp_aquaculture_farm", "Offshore Regenerative Sugar-Kelp Mariculture Line", "animals-anatomy", "slate_blue", ["kelp_farming", "mariculture", "seaweed_bio"], ["AGRO:00000325"], {"eco": "kelp"}),
        ("bluec_mangrove_salt_excret", "Rhizophora Mangrove Tidal Halophyte & Anoxic Mud Strata", "animals-anatomy", "muted_ochre", ["rhizophora", "mangrove_ecology", "halophyte"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_seagrass_acidif_buffer", "Seagrass Photosynthetic Local Ocean-Acidification Buffer", "signaling-arrows", "slate_blue", ["ocean_acidification", "seagrass", "ph_buffering"], ["ENVO:01000051"], {"eco": "seagrass"}),
        ("bluec_peatland_drainage_fire", "Drained Peatland Aerobic Oxidation & Carbon-Loss Risk", "animals-anatomy", "terracotta", ["drained_peatland", "peat_oxidation", "carbon_emissions"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_sargassum_pelagic_sink", "Pelagic Macroalgae Sinking Deep-Abyssal Carbon Sequestration", "signaling-arrows", "muted_ochre", ["sargassum", "macroalgal_cdr", "deep_ocean_sink"], ["ENVO:01000049"], {"eco": "kelp"}),
        ("bluec_mangrove_nursery_est", "Estuarine Mangrove Root-Complex Carbon & Biodiversity Hub", "animals-anatomy", "sage_teal", ["estuary", "mangrove_nursery", "blue_carbon"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_seagrass_restoration", "Seed-Restored Coastal Seagrass Meadow Carbon Recovery", "animals-anatomy", "sage_teal", ["seagrass_restoration", "marine_ecology", "blue_carbon"], ["ENVO:01000051"], {"eco": "seagrass"}),
        ("bluec_boreal_muskeg_peat", "Boreal Fen & Muskeg High-Latitude Carbon Peatland", "animals-anatomy", "sage_teal", ["boreal_peatland", "fen", "high_latitude_c"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_kelp_asparagopsis_feed", "Red-Seaweed / Macroalgae Ruminant-Methane-Reducing Farm", "animals-anatomy", "terracotta", ["seaweed_feed", "methane_reduction", "climate_bio"], ["AGRO:00000325"], {"eco": "kelp"}),
        ("bluec_mangrove_pneumatoph", "Avicennia Mangrove Tidal Carbon Burial & Aerial Roots", "animals-anatomy", "terracotta", ["avicennia", "mangrove", "anoxic_sediment"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_saltmarsh_spartina", "Intertidal Salt-Marsh & Seagrass Coastal Carbon Continuum", "animals-anatomy", "muted_ochre", ["salt_marsh", "spartina", "blue_carbon"], ["ENVO:00000054"], {"eco": "seagrass"}),
        ("bluec_tropical_peat_swamp", "Tropical Peat-Swamp Forest Deep Anoxic Carbon Vault", "animals-anatomy", "dusty_plum", ["tropical_peat", "carbon_vault", "conservation"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_kelp_biorefinery", "Macroalgal Alginate, Biostimulant & Biofuel Kelp Forest", "animals-anatomy", "dusty_plum", ["seaweed_biostimulant", "alginate", "kelp"], ["ENVO:01000049"], {"eco": "kelp"}),
        ("bluec_mangrove_reforest", "Restored Coastal Mangrove Blue-Carbon Credit Project", "animals-anatomy", "sage_teal", ["mangrove_restoration", "blue_carbon_mrv", "climate_bio"], ["ENVO:01000181"], {"eco": "mangrove"}),
        ("bluec_seagrass_sulfide_o2", "Seagrass Radial Root O2 Release Detoxifying Sulfide Mud", "signaling-arrows", "slate_blue", ["root_oxygenation", "sulfide_detox", "seagrass"], ["ENVO:01000051"], {"eco": "seagrass"}),
        ("bluec_permafrost_peat_palsa", "Sub-Arctic Permafrost Peatland Bog Carbon Dome", "animals-anatomy", "slate_blue", ["permafrost_peat", "palsa_mire", "climate_bio"], ["ENVO:00000044"], {"eco": "peatland"}),
        ("bluec_kelp_urchin_resilience", "Healthy Canopy-Forming Kelp Forest Carbon Ecosystem", "animals-anatomy", "sage_teal", ["kelp_ecosystem", "marine_carbon", "biodiversity"], ["ENVO:01000049"], {"eco": "kelp"}),
        ("bluec_coastal_wetland_mosaic", "Integrated Tidal Mangrove Blue-Carbon Sequestration Unit", "animals-anatomy", "lab_graphite", ["coastal_wetland", "blue_carbon", "climate_mitigation"], ["ENVO:01000181"], {"eco": "mangrove"}),
    ]),
]


# ===========================================================================
# Strict V3 Quality-Gate Validator & ZSTD-11 Shard Writer
# ===========================================================================

_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
_PRIMITIVE_TAGS = frozenset({"path", "circle", "ellipse", "rect", "line", "polygon", "polyline"})
_GEOM_ATTRS = ("d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "points", "transform")


def _update_bbox(box: List[float], x: float, y: float) -> None:
    if x < box[0]:
        box[0] = x
    if y < box[1]:
        box[1] = y
    if x > box[2]:
        box[2] = x
    if y > box[3]:
        box[3] = y


def _path_bbox(d: str, box: List[float]) -> None:
    tokens = _PATH_TOKEN_RE.findall(d)
    i = 0
    cmd = ""
    cx = cy = sx = sy = 0.0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
                continue
        if cmd in ("M", "m", "L", "l", "T", "t"):
            x = float(tokens[i])
            y = float(tokens[i + 1])
            i += 2
            if cmd.islower():
                x += cx
                y += cy
            _update_bbox(box, x, y)
            cx, cy = x, y
            if cmd in ("M", "m"):
                sx, sy = cx, cy
                cmd = "l" if cmd == "m" else "L"
        elif cmd in ("H", "h"):
            x = float(tokens[i])
            i += 1
            if cmd == "h":
                x += cx
            _update_bbox(box, x, cy)
            cx = x
        elif cmd in ("V", "v"):
            y = float(tokens[i])
            i += 1
            if cmd == "v":
                y += cy
            _update_bbox(box, cx, y)
            cy = y
        elif cmd in ("Q", "q", "S", "s"):
            x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            i += 4
            if cmd.islower():
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
            _update_bbox(box, x1, y1)
            _update_bbox(box, x2, y2)
            cx, cy = x2, y2
        elif cmd in ("C", "c"):
            x1, y1 = float(tokens[i]), float(tokens[i + 1])
            x2, y2 = float(tokens[i + 2]), float(tokens[i + 3])
            x3, y3 = float(tokens[i + 4]), float(tokens[i + 5])
            i += 6
            if cmd == "c":
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
                x3 += cx
                y3 += cy
            _update_bbox(box, x1, y1)
            _update_bbox(box, x2, y2)
            _update_bbox(box, x3, y3)
            cx, cy = x3, y3
        elif cmd in ("A", "a"):
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            # rot, large, sweep = tokens[i+2..i+4]
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            i += 7
            if cmd == "a":
                x += cx
                y += cy
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            _update_bbox(box, cx, cy)
            _update_bbox(box, x, y)
            _update_bbox(box, mx - rx, my - ry)
            _update_bbox(box, mx + rx, my + ry)
            cx, cy = x, y
        else:
            raise ValueError(f"Unsupported SVG path command '{cmd}' in '{d[:60]}'")


def inspect_svg_metrics(svg_str: str) -> Tuple[int, Tuple[float, float, float, float], str, str]:
    """Return (prim_count, (xmin, ymin, xmax, ymax), comment_stripped_sha256, colorless_geom_sha256)."""
    root = ET.fromstring(svg_str)
    prim_count = 0
    box = [1e9, 1e9, -1e9, -1e9]
    geom_sig_parts: List[str] = []

    for elem in root.iter():
        tag = elem.tag.split("}", 1)[-1].lower()
        if tag not in _PRIMITIVE_TAGS:
            continue
        prim_count += 1
        # Collect strictly colorless canonical geometry signature
        g_attrs = ",".join(f"{k}={elem.attrib[k]}" for k in _GEOM_ATTRS if k in elem.attrib)
        geom_sig_parts.append(f"{tag}:{g_attrs}")

        sw = float(elem.attrib.get("stroke-width", "0")) if elem.attrib.get("stroke", "none") != "none" else 0.0
        pad = 0.5 * sw

        if tag == "circle":
            cx, cy, r = float(elem.attrib["cx"]), float(elem.attrib["cy"]), float(elem.attrib["r"])
            _update_bbox(box, cx - r - pad, cy - r - pad)
            _update_bbox(box, cx + r + pad, cy + r + pad)
        elif tag == "ellipse":
            cx, cy = float(elem.attrib["cx"]), float(elem.attrib["cy"])
            rx, ry = float(elem.attrib["rx"]), float(elem.attrib["ry"])
            _update_bbox(box, cx - rx - pad, cy - ry - pad)
            _update_bbox(box, cx + rx + pad, cy + ry + pad)
        elif tag == "rect":
            x, y = float(elem.attrib["x"]), float(elem.attrib["y"])
            w, h = float(elem.attrib["width"]), float(elem.attrib["height"])
            _update_bbox(box, x - pad, y - pad)
            _update_bbox(box, x + w + pad, y + h + pad)
        elif tag == "line":
            x1, y1 = float(elem.attrib["x1"]), float(elem.attrib["y1"])
            x2, y2 = float(elem.attrib["x2"]), float(elem.attrib["y2"])
            _update_bbox(box, min(x1, x2) - pad, min(y1, y2) - pad)
            _update_bbox(box, max(x1, x2) + pad, max(y1, y2) + pad)
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)", elem.attrib.get("points", ""))]
            for j in range(0, len(nums) - 1, 2):
                _update_bbox(box, nums[j] - pad, nums[j + 1] - pad)
                _update_bbox(box, nums[j] + pad, nums[j + 1] + pad)
        elif tag == "path":
            pbox = [1e9, 1e9, -1e9, -1e9]
            _path_bbox(elem.attrib.get("d", ""), pbox)
            _update_bbox(box, pbox[0] - pad, pbox[1] - pad)
            _update_bbox(box, pbox[2] + pad, pbox[3] + pad)

    stripped = COMMENT_RE.sub("", svg_str).strip()
    h_stripped = hashlib.sha256(stripped.encode("utf-8")).hexdigest()
    # Colorless geometry hash: pure geometry signature (strips ALL colors, strokes, roles, comments)
    h_colorless = hashlib.sha256("\n".join(geom_sig_parts).encode("utf-8")).hexdigest()
    return prim_count, (box[0], box[1], box[2], box[3]), h_stripped, h_colorless


def build_all() -> List[Dict[str, Any]]:
    all_groups = SPECS_PART1 + SPECS_PART2 + SPECS_PART3
    assert len(all_groups) == 40, f"Expected 40 archetypes, got {len(all_groups)}"
    records: List[Dict[str, Any]] = []
    for arch_idx, (renderer, specs) in enumerate(all_groups):
        assert len(specs) == 25, f"Archetype {arch_idx + 1} has {len(specs)} specs != 25"
        for var_idx, (slug, title, category, palette, tags, ontology, params) in enumerate(specs):
            iid = f"{PREFIX}{slug}"
            elements = renderer(palette, var_idx, params)
            svg = svg_doc(f"{title} ({iid})", elements)
            records.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "collection": DOMAIN_TITLE,
                    "palette": palette,
                    "tags": list(dict.fromkeys(tags)),
                    "ontology": list(dict.fromkeys(ontology)),
                    "license": "CC0-1.0",
                    "svg": svg,
                }
            )
    return records


def write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Assert 100% pass across all V3 quality gates, then write shard_v3_09.jsonl.zst via zstd -11."""
    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} icons, got {len(records)}"

    seen_ids: set[str] = set()
    seen_stripped: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}
    seen_hexless: Dict[str, str] = {}

    errors: List[str] = []
    min_prims, max_prims = 999, 0
    global_bbox = [1e9, 1e9, -1e9, -1e9]
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not VALID_ID_RE.match(iid):
            errors.append(f"Invalid ID '{iid}'")
        if iid in seen_ids:
            errors.append(f"Duplicate ID '{iid}'")
        seen_ids.add(iid)

        if rec["category"] not in ingest_common.VALID_VISUAL_CATEGORIES:
            errors.append(f"{iid}: invalid category '{rec['category']}'")
        if rec["palette"] not in PALETTES:
            errors.append(f"{iid}: invalid palette '{rec['palette']}'")

        tm = ingest_common.check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm:
            errors.append(f"{iid} ({rec['title']}): trademark leak '{tm}'")

        svg_text = rec["svg"]
        lerrs = lint_svg_str(svg_text)
        if lerrs:
            errors.append(f"{iid}: lint errors {lerrs}")

        prims, (x0, y0, x1, y1), h_str, h_col = inspect_svg_metrics(svg_text)
        min_prims = min(min_prims, prims)
        max_prims = max(max_prims, prims)
        global_bbox[0] = min(global_bbox[0], x0)
        global_bbox[1] = min(global_bbox[1], y0)
        global_bbox[2] = max(global_bbox[2], x1)
        global_bbox[3] = max(global_bbox[3], y1)

        if not (8 <= prims <= 50):
            errors.append(f"{iid}: primitive count {prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            errors.append(f"{iid}: bounds ({x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}) exceed [14, 14, 114, 114]")

        if h_str in seen_stripped:
            errors.append(f"Duplicate comment-stripped SVG: {iid} == {seen_stripped[h_str]}")
        else:
            seen_stripped[h_str] = iid

        if h_col in seen_colorless:
            errors.append(f"Duplicate colorless geometry: {iid} == {seen_colorless[h_col]}")
        else:
            seen_colorless[h_col] = iid

        hexless = _HEX_COLOR_RE.sub("#000000", COMMENT_RE.sub("", svg_text).strip())
        h_hex = hashlib.sha256(hexless.encode("utf-8")).hexdigest()
        if h_hex in seen_hexless:
            errors.append(f"Duplicate hex-stripped SVG: {iid} == {seen_hexless[h_hex]}")
        else:
            seen_hexless[h_hex] = iid

        lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))

    if errors:
        sample = "\n".join(errors[:25])
        raise AssertionError(f"V3 Shard 09 validation failed ({len(errors)} errors):\n{sample}")

    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "archetypes": 40,
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_comment_stripped_hashes": len(seen_stripped),
        "unique_colorless_geom_hashes": len(seen_colorless),
        "unique_hex_stripped_hashes": len(seen_hexless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "prim_range": [min_prims, max_prims],
        "global_bounds": [round(v, 2) for v in global_bbox],
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
    }


def main() -> None:
    records = build_all()
    summary = write_v3_shard(records)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
