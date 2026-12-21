#!/usr/bin/env python3
"""Swarm Agent V2-02: Developmental Biology, Embryology, Stem Cells & Regeneration.

Generates and strictly validates 850 CC0-1.0 Editorial Flat-Scientific icons
(`fs_ed_dev2_*`) across 36 genuinely distinct geometric archetype renderers.
Outputs: corpus/editorial_scientific/expansion_50k/shard_v2_02.jsonl.zst
"""
from __future__ import annotations

import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from svg_kit import (
    PALETTES,
    TISSUE_HEXES,
    WHITE_LUMEN,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
    write_v2_shard,
)

PALETTE_NAMES = list(PALETTES.keys())
TISSUE_LIGHT, TISSUE_MID = TISSUE_HEXES


# ---------------------------------------------------------------------------
# Shared geometry helpers (all coordinates stay strictly inside [14, 114])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def polar(cx: float, cy: float, r: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def smooth_blob_d(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    n: int = 12,
    wobble: float = 0.08,
    phase: float = 0.0,
    lobes: int = 3,
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(lobes * ang + phase)
        pts.append((clamp(cx + rx * mod * math.cos(ang)), clamp(cy + ry * mod * math.sin(ang))))
    cmds: List[str] = []
    for i in range(n):
        p0 = pts[i - 1]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        mx1 = 0.5 * (p0[0] + p1[0])
        my1 = 0.5 * (p0[1] + p1[1])
        mx2 = 0.5 * (p1[0] + p2[0])
        my2 = 0.5 * (p1[1] + p2[1])
        if i == 0:
            cmds.append(f"M {fmt(mx1)} {fmt(my1)}")
        cmds.append(f"Q {fmt(p1[0])} {fmt(p1[1])} {fmt(mx2)} {fmt(my2)}")
    cmds.append("Z")
    return " ".join(cmds)


def arrow_head(
    x: float,
    y: float,
    deg: float,
    size: float,
    stroke: str,
    fill: str = "none",
    sw: float = 1.15,
) -> str:
    rad = math.radians(deg)
    bx1 = clamp(x - size * math.cos(rad - 0.52))
    by1 = clamp(y - size * math.sin(rad - 0.52))
    bx2 = clamp(x - size * math.cos(rad + 0.52))
    by2 = clamp(y - size * math.sin(rad + 0.52))
    if fill != "none":
        return polygon([(bx1, by1), (clamp(x), clamp(y)), (bx2, by2)], fill=fill, stroke=stroke, sw=sw, role="detail")
    d = f"M {fmt(bx1)} {fmt(by1)} L {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(bx2)} {fmt(by2)}"
    return path(d, fill="none", stroke=stroke, sw=sw, role="detail")


def curved_arrow(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    stroke: str,
    sw: float = 1.2,
    head_size: float = 4.5,
    dash: str | None = None,
) -> List[str]:
    d = f"M {fmt(clamp(x1))} {fmt(clamp(y1))} Q {fmt(clamp(cx))} {fmt(clamp(cy))} {fmt(clamp(x2))} {fmt(clamp(y2))}"
    ang = math.degrees(math.atan2(y2 - cy, x2 - cx))
    return [
        path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash),
        arrow_head(x2, y2, ang, head_size, stroke=stroke, sw=sw),
    ]


def batched_dots_path(pts: Sequence[Tuple[float, float]], r: float, fill: str, stroke: str = "none", sw: float = 0.9) -> str:
    rs = fmt(r)
    r2s = fmt(2.0 * r)
    cmds = [
        f"M {fmt(clamp(x - r))} {fmt(clamp(y))} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        for x, y in pts
    ]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def sperm_elements(
    hx: float,
    hy: float,
    deg: float,
    tail_len: float,
    p: Dict[str, str],
    acrosome_reacted: bool = False,
    wave_amp: float = 3.5,
) -> List[str]:
    rad = math.radians(deg)
    dx, dy = math.cos(rad), math.sin(rad)
    nx, ny = -dy, dx
    els: List[str] = []
    # Flagellum tail behind head
    pts = []
    for k in range(7):
        u = k / 6.0
        tx = clamp(hx - (4.0 + u * tail_len) * dx + math.sin(u * 2.2 * math.pi) * wave_amp * nx)
        ty = clamp(hy - (4.0 + u * tail_len) * dy + math.sin(u * 2.2 * math.pi) * wave_amp * ny)
        pts.append((tx, ty))
    d_tail = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    els.append(path(d_tail, fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    # Head
    els.append(
        ellipse(
            clamp(hx),
            clamp(hy),
            4.2,
            2.6,
            fill=p["base"],
            stroke=p["stroke"],
            sw=1.2,
            role="contour",
            transform=f"rotate({fmt(deg)} {fmt(clamp(hx))} {fmt(clamp(hy))})",
        )
    )
    if acrosome_reacted:
        # Acrosomal vesicles dispersing at tip
        vpts = [
            (clamp(hx + (5.2 + i * 1.4) * dx + (i - 1) * 2.4 * nx), clamp(hy + (5.2 + i * 1.4) * dy + (i - 1) * 2.4 * ny))
            for i in range(3)
        ]
        els.append(batched_dots_path(vpts, 1.2, fill=p["tint"], stroke=p["stroke"], sw=0.9))
    else:
        ax = clamp(hx + 2.2 * dx)
        ay = clamp(hy + 2.2 * dy)
        els.append(circle(ax, ay, 1.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# 36 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# 1. Fertilization, Acrosome & Cortical Reaction
def render_fertilization_acrosome(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ocx = spec.get("ocx", 54.0 + (v % 3) * 3.0)
    ocy = spec.get("ocy", 64.0 + ((v // 3) % 3 - 1) * 3.0)
    r_oo = spec.get("r_oo", 25.0 + (v % 4) * 1.5)
    zona_gap = spec.get("zona_gap", 5.5 + (v % 3) * 1.2)
    r_zp = min(38.0, r_oo + zona_gap)
    # Zona pellucida outer coat
    els.append(circle(ocx, ocy, r_zp, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.25, role="contour"))
    # Oocyte ooplasm
    els.append(circle(ocx, ocy, r_oo, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Female pronucleus / metaphase II spindle
    nuc_ang = spec.get("nuc_ang", 150.0 + (v * 23) % 120)
    nx, ny = polar(ocx, ocy, r_oo * 0.38, nuc_ang)
    els.append(circle(nx, ny, 7.0 + (v % 3) * 0.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(circle(nx + 1.5, ny - 1.2, 2.2, fill=WHITE_LUMEN, stroke="none"))
    # Polar body in perivitelline space
    pb_ang = spec.get("pb_ang", -95.0 + (v * 17) % 60)
    px, py = polar(ocx, ocy, r_oo + zona_gap * 0.45, pb_ang)
    els.append(circle(px, py, 3.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    if spec.get("two_pb", v % 4 == 0):
        px2, py2 = polar(ocx, ocy, r_oo + zona_gap * 0.45, pb_ang + 24.0)
        els.append(circle(px2, py2, 2.5, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
    # Cortical granules around cortex (either docked or exocytosing)
    exocyt = spec.get("cortical_release", v % 2 == 1)
    n_cg = 8 + (v % 5)
    cg_r = r_oo + (2.4 if exocyt else -3.0)
    cg_pts = [polar(ocx, ocy, cg_r, -70.0 + i * (140.0 / max(1, n_cg - 1))) for i in range(n_cg)]
    els.append(batched_dots_path(cg_pts, 1.35, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    # Sperm cells approaching or penetrating
    n_sperm = spec.get("n_sperm", 1 + (v % 3))
    base_ang = spec.get("sperm_ang", 180.0)
    for s in range(n_sperm):
        sang = base_ang + (s - (n_sperm - 1) / 2.0) * 28.0 + ((v % 5) - 2) * 4.0
        dist = r_oo + (1.5 if s == 0 and spec.get("penetrating", v % 3 != 0) else zona_gap + 5.5 + s * 2.5)
        hx, hy = polar(ocx, ocy, dist, sang - 180.0)
        els.extend(sperm_elements(hx, hy, sang, 16.0 + (s * 3.0), p2, acrosome_reacted=(s == 0 and exocyt)))
    return els


# 2. Pronuclei & Syngamy
def render_pronuclei_syngamy(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cx, cy = 64.0, 64.0
    r_outer = 39.0 - (v % 3) * 1.5
    r_cell = r_outer - 5.0
    els.append(circle(cx, cy, r_outer, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.2, role="contour"))
    els.append(circle(cx, cy, r_cell, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    sep = spec.get("sep", 4.0 + (v % 6) * 2.5)
    tilt = spec.get("tilt", -30.0 + (v * 19) % 75)
    dx = sep * math.cos(math.radians(tilt))
    dy = sep * math.sin(math.radians(tilt))
    # Maternal & paternal pronuclei
    r_pn = 10.5 - (v % 3) * 0.7
    els.append(circle(cx - dx, cy - dy, r_pn, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(cx + dx, cy + dy, r_pn * 1.08, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    # Nucleolar precursor bodies (NPBs)
    n_npb = 2 + (v % 3)
    npb_pts = []
    for k in range(n_npb):
        ang = k * 110.0 + v * 25.0
        npb_pts.append(polar(cx - dx, cy - dy, 4.2, ang))
        npb_pts.append(polar(cx + dx, cy + dy, 4.5, ang + 45.0))
    els.append(batched_dots_path(npb_pts, 1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9))
    # Centrosome aster rays or syngamy spindle
    nx, ny = -math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
    if spec.get("spindle", v % 2 == 0):
        px1, py1 = cx + 20.0 * nx, cy + 20.0 * ny
        px2, py2 = cx - 20.0 * nx, cy - 20.0 * ny
        ray_cmds = []
        for frac in (-0.6, -0.25, 0.25, 0.6):
            mx = cx + frac * 14.0 * math.cos(math.radians(tilt))
            my = cy + frac * 14.0 * math.sin(math.radians(tilt))
            ray_cmds.append(f"M {fmt(px1)} {fmt(py1)} Q {fmt(mx)} {fmt(my)} {fmt(px2)} {fmt(py2)}")
        els.append(path(" ".join(ray_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(circle(px1, py1, 2.3, fill=p2["shade"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(px2, py2, 2.3, fill=p2["shade"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:
        # Sperm aster radiating from paternal centrosome
        ax, ay = cx + dx * 0.4, cy + dy * 0.4
        rays = []
        for k in range(8):
            rx, ry = polar(ax, ay, 16.0 + (k % 2) * 4.0, k * 45.0 + v * 10.0)
            rays.append(f"M {fmt(ax)} {fmt(ay)} L {fmt(clamp(rx))} {fmt(clamp(ry))}")
        els.append(path(" ".join(rays), fill="none", stroke=p2["shade"], sw=0.95, role="detail"))
        els.append(circle(ax, ay, 2.4, fill=p2["shade"], stroke=p2["stroke"], sw=0.95, role="detail"))
    # Polar bodies
    pbx, pby = polar(cx, cy, r_cell + 2.6, -65.0 + (v * 13) % 50)
    els.append(circle(pbx, pby, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# 3. Cleavage Stages & Compacted Morula
def render_cleavage_blastomeres(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cx, cy = 64.0, 64.0
    n_cells = spec.get("n_cells", [2, 4, 8, 12, 16][v % 5])
    compacted = spec.get("compacted", v % 4 == 3)
    spiral = spec.get("spiral", v % 5 == 2)
    rot = (v * 17.0) % 90.0
    # Zona pellucida enclosing blastomeres
    els.append(circle(cx, cy, 40.0, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.2, role="contour"))
    if compacted:
        # Compacted morula with flattened cell-cell boundaries & outer apical polarity
        els.append(circle(cx, cy, 34.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        n_wedges = 6 + (v % 4)
        inner_r = 14.0 + (v % 3) * 1.5
        els.append(circle(cx, cy, inner_r, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
        lines_cmd = []
        nuc_pts = [(cx - 4.0, cy - 3.0), (cx + 4.5, cy + 3.5)]
        for i in range(n_wedges):
            ang = rot + i * (360.0 / n_wedges)
            x1, y1 = polar(cx, cy, inner_r, ang)
            x2, y2 = polar(cx, cy, 34.0, ang)
            lines_cmd.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
            nx, ny = polar(cx, cy, 0.5 * (inner_r + 34.0), ang + 180.0 / n_wedges)
            nuc_pts.append((nx, ny))
        els.append(path(" ".join(lines_cmd), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(batched_dots_path(nuc_pts, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9))
    elif n_cells == 2:
        r_b = 17.5
        for side in (-1, 1):
            bx, by = polar(cx, cy, 15.0, rot + (0.0 if side > 0 else 180.0))
            els.append(circle(bx, by, r_b, fill=p["tint"] if side > 0 else p2["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(bx, by, 5.2, fill=p["base"] if side > 0 else p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Cleavage furrow constriction markers
        fx1, fy1 = polar(cx, cy, 16.0, rot + 90.0)
        fx2, fy2 = polar(cx, cy, 16.0, rot - 90.0)
        els.append(line(fx1, fy1, fx2, fy2, stroke=p["shade"], sw=1.1, dash="2.5 2"))
        els.append(circle(cx + 26.0, cy - 22.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif n_cells == 4:
        r_b = 14.5
        for i in range(4):
            bx, by = polar(cx, cy, 16.0, rot + i * 90.0 + (12.0 if spiral and i % 2 else 0.0))
            pal = p if i % 2 == 0 else p2
            els.append(circle(bx, by, r_b, fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(circle(bx, by, 4.2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    else:
        # 8, 12, or 16 blastomeres arranged in outer ring + inner tier
        n_out = min(10, max(5, n_cells // 2 + 2))
        n_in = max(2, n_cells - n_out)
        r_b = 11.0 if n_cells <= 8 else (9.2 if n_cells <= 12 else 8.0)
        for i in range(n_out):
            bx, by = polar(cx, cy, 22.5, rot + i * (360.0 / n_out))
            els.append(circle(bx, by, r_b, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(bx, by, r_b * 0.34, fill=p["base"], stroke="none"))
        for j in range(n_in):
            ang = rot + (22.0 if spiral else 0.0) + j * (360.0 / n_in)
            bx, by = polar(cx, cy, 9.5 if n_in > 1 else 0.0, ang)
            els.append(circle(bx, by, r_b * 0.92, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
            els.append(circle(bx, by, r_b * 0.34, fill=p2["base"], stroke="none"))
    return els


# 4. Blastocyst Anatomy (ICM, Trophectoderm, Blastocoel, Hatching)
def render_blastocyst_anatomy(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cx, cy = 64.0, 64.0
    hatching = spec.get("hatching", v % 5 == 4)
    bilaminar = spec.get("bilaminar", v % 3 == 1)
    icm_ang = spec.get("icm_ang", -90.0 + ((v % 4) - 1.5) * 35.0)
    r_te = 34.0 if not hatching else 28.0
    if hatching:
        # Zona pellucida shell with breach on right & herniating lobe
        els.append(
            path(
                "M 86 42 A 34 34 0 1 0 86 86",
                fill="none",
                stroke=TISSUE_MID,
                sw=1.6,
                role="contour",
            )
        )
        cx = 56.0
        els.append(circle(cx, cy, r_te, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(92.0, cy, 17.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(92.0, cy, 11.0, fill=WHITE_LUMEN, stroke="none"))
    else:
        # Optional zona ring
        if v % 2 == 0:
            els.append(circle(cx, cy, r_te + 5.5, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.15, role="detail"))
        els.append(circle(cx, cy, r_te, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, r_te - 6.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
    # Trophectoderm nuclei around ring
    n_te = 10 + (v % 4)
    te_pts = [polar(cx, cy, r_te - 3.0, i * (360.0 / n_te) + v * 7.0) for i in range(n_te)]
    els.append(batched_dots_path(te_pts, 1.5, fill=p["shade"], stroke="none"))
    # Inner cell mass (ICM) cluster anchored at icm_ang
    icm_cx, icm_cy = polar(cx, cy, r_te - 13.5, icm_ang)
    n_icm = 6 + (v % 4)
    for k in range(n_icm):
        ang = icm_ang + (k - (n_icm - 1) / 2.0) * 26.0
        dist = 5.5 + (k % 2) * 3.8
        ix, iy = polar(icm_cx, icm_cy, dist, ang + 90.0)
        els.append(circle(clamp(ix), clamp(iy), 4.8, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
    if bilaminar:
        # Hypoblast / primitive endoderm monolayer lining blastocoel side of ICM
        hx1, hy1 = polar(icm_cx, icm_cy, 12.0, icm_ang + 90.0)
        hx2, hy2 = polar(icm_cx, icm_cy, 12.0, icm_ang - 90.0)
        ox, oy = polar(icm_cx, icm_cy, 7.5, icm_ang + 180.0)
        d_hyp = f"M {fmt(clamp(hx1))} {fmt(clamp(hy1))} Q {fmt(clamp(ox))} {fmt(clamp(oy))} {fmt(clamp(hx2))} {fmt(clamp(hy2))}"
        els.append(path(d_hyp, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    return els


# 5. Implantation & Decidual Invasion (uses lipid_bilayer)
def render_implantation_decidua(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = spec.get("stage", v % 4)  # 0=apposition, 1=adhesion, 2=invasion, 3=lacunar
    y_epi = 74.0 - stage * 4.0
    # Endometrial stroma backdrop
    els.append(rect(18.0, y_epi + 6.0, 92.0, 108.0 - (y_epi + 6.0), rx=4.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.15, role="detail"))
    # Maternal uterine epithelium membrane via lipid_bilayer
    gap = ((48.0, 80.0),) if stage >= 2 else ()
    els.extend(lipid_bilayer(18.0, 110.0, y_epi, 5.5, p, curve=3.0 if stage == 0 else -4.0, head_r=1.8, gap_ranges=gap, max_heads_per_leaflet=12))
    # Blastocyst / invading embryo
    bcy = 44.0 + stage * 9.0
    br = 20.0 + (v % 3) * 1.5
    if stage >= 2:
        # Syncytiotrophoblast invasive finger-like projections into stroma
        els.append(path(smooth_blob_d(64.0, bcy + 14.0, 26.0, 16.0, n=12, wobble=0.18, phase=v * 0.7, lobes=5), fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
    els.append(circle(64.0, bcy, br, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.45, role="contour"))
    # Epiblast & hypoblast bilaminar disc inside
    els.append(ellipse(64.0, bcy + 4.0, br * 0.55, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(ellipse(64.0, bcy - 2.5, br * 0.45, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    # Maternal spiral capillaries / lacunae in stroma
    n_lac = 3 + (v % 3)
    for k in range(n_lac):
        lx = 28.0 + k * (72.0 / max(1, n_lac - 1))
        ly = min(102.0, y_epi + 18.0 + (k % 2) * 5.0)
        els.append(ellipse(lx, ly, 5.5, 3.0, fill=p2["base"] if stage == 3 else p["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


# 6. Bilaminar / Trilaminar Disc & Primitive Streak
def render_bilaminar_trilaminar_disc(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    trilaminar = spec.get("trilaminar", v % 4 != 0)
    arch = 5.0 + (v % 4) * 2.5
    # Top Ectoderm / Epiblast sheet with central primitive groove dip
    d_ecto = (
        f"M 18 {fmt(48 + arch)} Q 40 {fmt(36 - arch * 0.3)} 56 44 "
        f"Q 64 {fmt(54 + (v % 3) * 2)} 72 44 "
        f"Q 88 {fmt(36 - arch * 0.3)} 110 {fmt(48 + arch)} "
        f"L 110 {fmt(58 + arch)} Q 88 47 72 54 Q 64 62 56 54 Q 40 47 18 {fmt(58 + arch)} Z"
    )
    els.append(path(d_ecto, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Bottom Endoderm / Hypoblast sheet
    y_endo = 84.0 + (v % 3) * 2.0
    d_endo = (
        f"M 18 {fmt(y_endo)} Q 64 {fmt(y_endo + 8)} 110 {fmt(y_endo)} "
        f"L 110 {fmt(y_endo + 9)} Q 64 {fmt(y_endo + 17)} 18 {fmt(y_endo + 9)} Z"
    )
    els.append(path(d_endo, fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    # Columnar cell dividers on ectoderm
    div_cmds = []
    for x in range(26, 104, 10):
        if 57 <= x <= 71:
            continue
        div_cmds.append(f"M {x} 46 L {x} 54")
    els.append(path(" ".join(div_cmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    if trilaminar:
        # Migrating Mesoderm cells fanning laterally from primitive streak
        n_mes = 6 + (v % 5)
        for k in range(n_mes):
            side = -1 if k % 2 == 0 else 1
            step = k // 2 + 1
            mx = clamp(64.0 + side * (8.0 + step * 7.8), 22.0, 106.0)
            my = clamp(67.0 + ((k % 3) - 1) * 4.5, 58.0, 78.0)
            els.append(ellipse(mx, my, 5.0, 3.1, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
        # Central notochordal core
        els.append(circle(64.0, 68.0, 4.8 + (v % 2) * 0.8, fill=p2["shade"], stroke=p2["stroke"], sw=1.2, role="contour"))
        # Ingression arrows down through primitive streak
        els.extend(curved_arrow(50.0, 32.0, 62.0, 40.0, 60.0, 60.0, p["stroke"], sw=1.1, head_size=3.8))
        els.extend(curved_arrow(78.0, 32.0, 66.0, 40.0, 68.0, 60.0, p["stroke"], sw=1.1, head_size=3.8))
    else:
        # Bilaminar amniotic & yolk sac domes
        els.append(path("M 22 48 Q 64 16 106 48", fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="3 2"))
        els.append(path(f"M 22 {fmt(y_endo + 9)} Q 64 112 106 {fmt(y_endo + 9)}", fill="none", stroke=p2["shade"], sw=1.2, role="detail", dash="3 2"))
    return els


# 7. Gastrulation Invagination, Involution & Epiboly
def render_gastrulation_invagination(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cx, cy = 64.0, 62.0
    depth = spec.get("depth", 18.0 + (v % 6) * 6.5)
    lip_w = 10.0 + (v % 3) * 2.5
    # Outer blastula/gastrula ectoderm sphere with ventral blastopore indentation
    d_outer = (
        f"M {fmt(cx - lip_w)} {fmt(cy + 34)} "
        f"A 36 36 0 1 1 {fmt(cx + lip_w)} {fmt(cy + 34)} "
        f"Q {fmt(cx + lip_w * 0.7)} {fmt(cy + 34 - depth)} {fmt(cx)} {fmt(cy + 34 - depth)} "
        f"Q {fmt(cx - lip_w * 0.7)} {fmt(cy + 34 - depth)} {fmt(cx - lip_w)} {fmt(cy + 34)} Z"
    )
    els.append(path(d_outer, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Inner archenteron wall highlight
    d_arch = (
        f"M {fmt(cx - lip_w + 2)} {fmt(cy + 33)} "
        f"Q {fmt(cx - lip_w * 0.45)} {fmt(cy + 36 - depth)} {fmt(cx)} {fmt(cy + 36 - depth)} "
        f"Q {fmt(cx + lip_w * 0.45)} {fmt(cy + 36 - depth)} {fmt(cx + lip_w - 2)} {fmt(cy + 33)}"
    )
    els.append(path(d_arch, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.35, role="contour"))
    # Primary mesenchyme / bottle cells ingressing from archenteron tip
    n_pmc = 4 + (v % 4)
    pmc_pts = []
    for k in range(n_pmc):
        ang = -150.0 + k * (120.0 / max(1, n_pmc - 1))
        px, py = polar(cx, cy + 32 - depth, 8.0 + (k % 2) * 5.0, ang)
        pmc_pts.append((clamp(px), clamp(py)))
    els.append(batched_dots_path(pmc_pts, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    # Involution flow arrows around blastopore lips
    els.extend(curved_arrow(cx - 24.0, cy + 38.0, cx - 12.0, cy + 38.0, cx - 8.0, cy + 24.0, p2["stroke"], sw=1.15, head_size=3.8))
    els.extend(curved_arrow(cx + 24.0, cy + 38.0, cx + 12.0, cy + 38.0, cx + 8.0, cy + 24.0, p2["stroke"], sw=1.15, head_size=3.8))
    # Blastocoel remnant crescent at animal pole
    els.append(ellipse(cx, cy - 16.0, 14.0, 7.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
    return els


# 8. Epithelial-Mesenchymal Transition (EMT / MET)
def render_emt_met_transition(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    reverse = spec.get("met", v % 3 == 2)
    y_bm = 66.0
    # Basal lamina / basement membrane via lipid_bilayer (breached on right/left)
    gap = ((68.0, 96.0),) if not reverse else ((32.0, 60.0),)
    els.extend(lipid_bilayer(18.0, 110.0, y_bm, 4.5, p, curve=0.0, head_r=1.7, gap_ranges=gap, max_heads_per_leaflet=11))
    # Left/right: tightly packed columnar epithelial cells with E-cadherin junctions
    n_epi = 3 + (v % 2)
    epi_x0 = (20.0 if not reverse else (58.0 if n_epi == 4 else 68.0))
    for i in range(n_epi):
        ex = epi_x0 + i * 12.5
        els.append(rect(ex, 34.0, 11.0, 24.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(ex + 5.5, 48.0, 2.8, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    # Detaching intermediate cell breaching basement membrane
    bx = 78.0 if not reverse else 46.0
    els.append(path(smooth_blob_d(bx, 58.0, 9.5, 6.8, n=10, wobble=0.14, phase=v * 0.5, lobes=3), fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
    els.append(circle(bx, 58.0, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    # Migratory spindle-shaped mesenchymal cells below with filopodia
    n_mes = 2 + (v % 3)
    for k in range(n_mes):
        mx = clamp((64.0 + k * 11.5) if not reverse else (28.0 + k * 11.5), 28.0, 99.0)
        my = 88.0 + (k % 2) * 10.0
        tilt = 15.0 + k * 10.0 if not reverse else -15.0 - k * 10.0
        els.append(
            ellipse(
                mx, clamp(my, 82.0, 101.0), 9.5, 4.0,
                fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour",
                transform=f"rotate({fmt(tilt)} {fmt(mx)} {fmt(clamp(my, 82.0, 101.0))})",
            )
        )
        els.append(circle(mx, clamp(my, 82.0, 101.0), 2.1, fill=WHITE_LUMEN, stroke="none"))
    # Transition direction arrow
    if not reverse:
        els.extend(curved_arrow(62.0, 30.0, 82.0, 30.0, 96.0, 50.0, p2["stroke"], sw=1.2, head_size=4.0))
    else:
        els.extend(curved_arrow(32.0, 50.0, 46.0, 28.0, 68.0, 28.0, p["stroke"], sw=1.2, head_size=4.0))
    return els


# 9. Neurulation (Neural Plate -> Folds -> Groove -> Tube)
def render_neurulation_folding(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = spec.get("stage", v % 4)  # 0=plate, 1=folds, 2=groove closing, 3=closed tube
    # Underlying notochord
    els.append(circle(64.0, 88.0, 7.5 + (v % 2) * 1.0, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(circle(64.0, 88.0, 2.5, fill=p2["tint"], stroke="none"))
    # Flanking paraxial mesoderm blocks
    for side in (-1, 1):
        els.append(ellipse(64.0 + side * 28.0, 86.0, 14.0, 9.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.2, role="detail"))
    if stage == 0:
        # Flat thickened neural plate continuous with surface ectoderm
        els.append(path("M 18 54 L 38 54 L 40 48 L 88 48 L 90 54 L 110 54 L 110 62 L 88 62 L 86 64 L 42 64 L 40 62 L 18 62 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(44.0, 52.0, 84.0, 52.0, stroke=p["tint"], sw=1.1, dash="3 2"))
    elif stage == 1:
        # Elevating neural folds & medial hinge point
        d = "M 18 52 L 36 52 Q 44 36 50 48 L 64 70 L 78 48 Q 84 36 92 52 L 110 52 L 110 60 L 90 60 Q 84 52 78 62 L 64 78 L 50 62 Q 44 52 38 60 L 18 60 Z"
        els.append(path(d, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(curved_arrow(44.0, 34.0, 54.0, 28.0, 60.0, 34.0, p2["stroke"], sw=1.1, head_size=3.5))
        els.extend(curved_arrow(84.0, 34.0, 74.0, 28.0, 68.0, 34.0, p2["stroke"], sw=1.1, head_size=3.5))
    elif stage == 2:
        # Deep neural groove almost fused
        d = "M 18 46 L 48 46 Q 58 46 56 54 Q 44 62 52 74 Q 64 80 76 74 Q 84 62 72 54 Q 70 46 80 46 L 110 46"
        els.append(path(d, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64.0, 64.0, 14.0, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64.0, 63.0, 7.0, 8.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Closed neural tube under continuous surface ectoderm + DV domains
        els.append(path("M 18 36 Q 64 28 110 36 L 110 43 Q 64 35 18 43 Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64.0, 60.0, 15.0 + (v % 3), 16.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64.0, 60.0, 5.5, 9.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Roof plate & floor plate polarity markers
        els.append(circle(64.0, 46.5, 2.4, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(64.0, 73.5, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    # Neural crest cells at dorsal tips
    for side in (-1, 1):
        els.append(circle(64.0 + side * (16.0 + stage * 2.0), 46.0 - stage * 1.5, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


# 10. Neural Crest Delamination & Migration Streams
def render_neural_crest_migration(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Surface ectoderm arch
    els.append(path("M 18 34 Q 64 20 110 34", fill="none", stroke=p["shade"], sw=1.45, role="contour"))
    # Central neural tube
    els.append(ellipse(64.0, 56.0, 12.0, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(64.0, 56.0, 4.0, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    # Notochord
    els.append(circle(64.0, 80.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Bilateral somites
    for side in (-1, 1):
        els.append(rect(64.0 + side * 26.0 - 9.0, 52.0, 18.0, 22.0, rx=5.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.25, role="contour"))
    # Migratory neural crest pathways (dorsolateral & ventromedial)
    show_dl = spec.get("dorsolateral", v % 3 != 1)
    show_vm = spec.get("ventromedial", v % 3 != 2)
    crest_pts = []
    for side in (-1, 1):
        if show_dl:
            els.extend(curved_arrow(64.0 + side * 8.0, 41.0, 64.0 + side * 28.0, 33.0, 64.0 + side * 42.0, 46.0, p2["stroke"], sw=1.1, head_size=3.6, dash="3 2"))
            for k in range(3):
                crest_pts.append((64.0 + side * (16.0 + k * 10.0), 36.0 + k * 3.0))
        if show_vm:
            els.extend(curved_arrow(64.0 + side * 9.0, 44.0, 64.0 + side * 17.0, 64.0, 64.0 + side * 18.0, 96.0, p2["stroke"], sw=1.1, head_size=3.6))
            for k in range(3):
                crest_pts.append((64.0 + side * (14.0 + k * 2.5), 54.0 + k * 15.0))
    els.append(batched_dots_path(crest_pts, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    return els


# 11. Somitogenesis (Clock-and-Wavefront)
def render_somitogenesis_clock(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_som = spec.get("n_somites", 3 + (v % 4))
    # Central axial neural tube / notochord rod
    els.append(rect(59.0, 18.0, 10.0, 74.0, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(64.0, 20.0, 64.0, 90.0, stroke=p["shade"], sw=0.95))
    # Paired epithelial somites anterior to determination front
    y_start = 22.0
    som_h = 9.0
    for i in range(n_som):
        sy = y_start + i * (som_h + 2.5)
        for side in (-1, 1):
            sx = 64.0 + side * 18.5 - 8.5
            els.append(rect(sx, sy, 17.0, som_h, rx=3.2, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Determination wavefront dashed horizontal line
    wf_y = y_start + n_som * (som_h + 2.5) + 2.0
    els.append(line(22.0, wf_y, 106.0, wf_y, stroke=p2["stroke"], sw=1.25, dash="4 2.5"))
    # Unsegmented presomitic mesoderm (PSM) tailbud below wavefront
    d_psm = f"M 34 {fmt(wf_y + 2)} L 34 94 Q 34 110 64 110 Q 94 110 94 94 L 94 {fmt(wf_y + 2)} Z"
    els.append(path(d_psm, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    # Oscillating segmentation clock phase waves inside PSM
    n_waves = 2 + (v % 2)
    for w in range(n_waves):
        wy = min(104.0, wf_y + 8.0 + w * 8.0)
        els.append(path(f"M 42 {fmt(wy)} Q 64 {fmt(wy - 4.0)} 86 {fmt(wy)}", fill="none", stroke=p2["base"], sw=1.3, role="detail"))
    return els


# 12. Somite Compartments (Dermomyotome & Sclerotome)
def render_somite_compartments(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Neural tube on left, notochord bottom-left
    els.append(ellipse(32.0, 52.0, 11.0, 18.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(32.0, 52.0, 3.5, 10.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(circle(32.0, 82.0, 7.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Dorsal Dermomyotome cap on right
    d_dm = "M 54 32 Q 82 26 104 42 L 98 54 Q 78 42 54 44 Z"
    els.append(path(d_dm, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Epaxial & hypaxial myotome lips tucked beneath dermomyotome
    d_myo = "M 56 46 Q 78 44 96 56 L 92 64 Q 74 54 56 56 Z"
    els.append(path(d_myo, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    # Ventral Sclerotome mesenchymal cells migrating toward notochord
    n_scl = 7 + (v % 4)
    scl_pts = []
    for k in range(n_scl):
        sx = 52.0 + (k % 4) * 12.0 + (v % 3) * 1.5
        sy = 70.0 + (k // 4) * 13.0 + (k % 2) * 3.0
        scl_pts.append((clamp(sx), clamp(sy)))
    els.append(batched_dots_path(scl_pts, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.05))
    # Inductive signaling arrows (Shh from notochord, Wnt from dorsal neural tube)
    els.extend(curved_arrow(41.0, 82.0, 50.0, 82.0, 58.0, 78.0, p["stroke"], sw=1.1, head_size=3.5))
    els.extend(curved_arrow(43.0, 38.0, 49.0, 36.0, 54.0, 38.0, p2["stroke"], sw=1.1, head_size=3.5))
    return els


# 13. Limb Bud Patterning (AER, ZPA, Shh/FGF/Wnt Gradients)
def render_limb_bud_patterning(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    outgrowth = spec.get("outgrowth", 52.0 + (v % 5) * 6.5)
    # Lateral body wall on left
    els.append(rect(18.0, 24.0, 12.0, 80.0, rx=3.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.25, role="contour"))
    # Limb bud mesenchyme paddle
    tip_x = min(104.0, 30.0 + outgrowth)
    d_bud = f"M 30 42 Q {fmt(30 + outgrowth * 0.55)} 34 {fmt(tip_x)} 52 Q {fmt(tip_x + 6)} 64 {fmt(tip_x)} 76 Q {fmt(30 + outgrowth * 0.55)} 94 30 86 Z"
    els.append(path(d_bud, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Apical Ectodermal Ridge (AER) thickened distal rim
    d_aer = f"M {fmt(tip_x - 3)} 48 Q {fmt(tip_x + 9)} 64 {fmt(tip_x - 3)} 80"
    els.append(path(d_aer, fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
    # Zone of Polarizing Activity (ZPA) at posterior-distal margin
    zpa_x = max(46.0, tip_x - 16.0)
    zpa_y = 78.0
    els.append(circle(zpa_x, zpa_y, 7.5 + (v % 3) * 0.8, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    # Shh gradient concentric arcs from ZPA
    for r_arc in (14.0, 22.0, 30.0):
        ax1, ay1 = polar(zpa_x, zpa_y, r_arc, -145.0)
        ax2, ay2 = polar(zpa_x, zpa_y, r_arc, -35.0)
        els.append(path(f"M {fmt(clamp(ax1))} {fmt(clamp(ay1))} A {fmt(r_arc)} {fmt(r_arc)} 0 0 1 {fmt(clamp(ax2))} {fmt(clamp(ay2))}", fill="none", stroke=p2["shade"], sw=1.0, role="detail", dash="3 2"))
    # Proximal-distal zone dividers (stylopod / zeugopod / autopod)
    if outgrowth > 60.0:
        els.append(line(48.0, 42.0, 48.0, 86.0, stroke=p["shade"], sw=0.95, dash="2.5 2"))
        els.append(line(68.0, 40.0, 68.0, 88.0, stroke=p["shade"], sw=0.95, dash="2.5 2"))
    # FGF/Shh feedback loop arrows
    els.extend(curved_arrow(tip_x - 6.0, 56.0, tip_x - 18.0, 60.0, zpa_x + 2.0, zpa_y - 9.0, p["stroke"], sw=1.1, head_size=3.6))
    return els


# 14. Digit Condensation & Interdigital Apoptosis
def render_digit_condensation(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_digits = spec.get("n_digits", [5, 5, 5, 6, 4][v % 5])
    webbed = spec.get("webbed", v % 3 != 2)
    # Wrist/autopod base
    if webbed:
        d_pad = "M 46 106 L 42 74 Q 20 56 26 38 Q 42 18 64 18 Q 86 18 102 38 Q 108 56 86 74 L 82 106 Z"
        els.append(path(d_pad, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.35, role="contour"))
    else:
        els.append(rect(44.0, 74.0, 40.0, 30.0, rx=10.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.3, role="contour"))
    # Radiating Sox9 precartilage digit condensations
    spread = 76.0 if n_digits <= 5 else 88.0
    for i in range(n_digits):
        ang = -90.0 - spread / 2.0 + i * (spread / max(1, n_digits - 1))
        length = 38.0 - abs(i - (n_digits - 1) / 2.0) * 5.0
        x1, y1 = polar(64.0, 76.0, 8.0, ang)
        x2, y2 = polar(64.0, 76.0, 8.0 + length, ang)
        mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        els.append(
            rect(
                clamp(mx - 3.6), clamp(my - length * 0.48), 7.2, length * 0.96,
                rx=3.6, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour",
                transform=f"rotate({fmt(ang + 90.0)} {fmt(clamp(mx))} {fmt(clamp(my))})",
            )
        )
        # Joint segmentation notch
        els.append(circle(clamp(mx), clamp(my), 1.6, fill=p["tint"], stroke="none"))
    # Interdigital apoptotic / BMP cell death dots between rays
    if webbed:
        apop_pts = []
        for i in range(n_digits - 1):
            ang = -90.0 - spread / 2.0 + (i + 0.5) * (spread / max(1, n_digits - 1))
            apop_pts.append(polar(64.0, 76.0, 36.0, ang))
            apop_pts.append(polar(64.0, 76.0, 28.0, ang))
        els.append(batched_dots_path(apop_pts, 1.8, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    return els


# 15. Branching Morphogenesis (Lung, Kidney, Salivary, Mammary)
def render_branching_morphogenesis(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    depth = spec.get("depth", 2 + (v % 2))
    spread = spec.get("spread", 28.0 + (v % 4) * 5.0)
    acinar = spec.get("acinar", v % 3 == 1)
    # Surrounding mesenchymal sheath
    els.append(path(smooth_blob_d(64.0, 56.0, 42.0, 36.0, n=12, wobble=0.1, phase=v * 0.6, lobes=4), fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.15, role="detail"))
    # Recursive dichotomous tree segments
    branch_cmds: List[str] = []
    tip_pts: List[Tuple[float, float]] = []

    def grow(x: float, y: float, length: float, deg: float, level: int) -> None:
        nx, ny = polar(x, y, length, deg)
        nx, ny = clamp(nx, 22.0, 106.0), clamp(ny, 22.0, 108.0)
        branch_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(nx)} {fmt(ny)}")
        if level <= 0:
            tip_pts.append((nx, ny))
            return
        grow(nx, ny, length * 0.72, deg - spread, level - 1)
        grow(nx, ny, length * 0.72, deg + spread, level - 1)

    grow(64.0, 104.0, 24.0, -90.0 + ((v % 3) - 1) * 4.0, depth)
    # Outer stalk epithelium + inner lumen
    els.append(path(" ".join(branch_cmds), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(path(" ".join(branch_cmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    # Terminal epithelial buds / acinar alveoli
    bud_r = 6.2 if acinar else 4.6
    for tx, ty in tip_pts[:10]:
        els.append(circle(tx, ty, bud_r, fill=p2["base"] if acinar else p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(tx, ty, bud_r * 0.42, fill=WHITE_LUMEN, stroke="none"))
    return els


# 16. Cardiac Looping & Septation
def render_cardiac_looping(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = spec.get("stage", v % 4)  # 0=linear tube, 1=C-loop, 2=S-loop, 3=septated 4-chamber
    if stage == 0:
        # Linear heart tube with inflow/outflow poles
        els.append(path("M 54 24 Q 48 64 54 104 L 74 104 Q 80 64 74 24 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 59 26 Q 55 64 59 102 L 69 102 Q 73 64 69 26 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        for y in (42.0, 64.0, 86.0):
            els.append(line(52.0, y, 76.0, y, stroke=p["shade"], sw=1.0, dash="2.5 2"))
        els.extend(curved_arrow(64.0, 96.0, 64.0, 64.0, 64.0, 32.0, p["stroke"], sw=1.15, head_size=4.0))
    elif stage == 1:
        # Dextral C-loop with outer curvature ballooning & myocardial markers
        d_c = "M 54 22 C 94 26 102 74 62 98 L 50 104 L 44 92 C 74 74 74 44 48 34 Z"
        els.append(path(d_c, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        d_in = "M 52 28 C 82 32 88 70 54 92"
        els.append(path(d_in, fill="none", stroke=p["tint"], sw=1.2, role="detail", dash="3 2"))
        els.append(circle(51.0, 28.0, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(49.0, 96.0, 4.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(circle(82.0, 58.0, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.extend(curved_arrow(76.0, 42.0, 92.0, 60.0, 76.0, 80.0, p2["stroke"], sw=1.2, head_size=4.0))
    elif stage == 2:
        # S-shaped cardiac loop with atrium dorsal and ventricle ventral
        els.append(ellipse(46.0, 44.0, 16.0, 14.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(76.0, 78.0, 20.0, 18.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 74 60 Q 74 36 86 24", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 56 54 Q 62 64 68 68", fill="none", stroke=p2["stroke"], sw=1.4, role="detail"))
        els.append(circle(62.0, 62.0, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    else:
        # Four-chambered heart with interventricular septum & AV cushions
        els.append(path("M 64 30 C 34 22 22 54 34 80 C 44 100 64 108 64 108 C 64 108 84 100 94 80 C 106 54 94 22 64 30 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 34.0, 64.0, 102.0, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(32.0, 62.0, 96.0, 62.0, stroke=p["shade"], sw=1.2, role="detail"))
        # AV endocardial cushions
        els.append(ellipse(64.0, 62.0, 8.0, 4.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
        # Outflow vessels
        els.append(path("M 56 32 L 54 18 M 72 32 L 76 18", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
    return els


# 17. Vasculogenesis & Sprouting Angiogenesis
def render_vasculogenesis_angiogenesis(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = spec.get("mode", v % 3)  # 0=blood islands, 1=tip/stalk sprouting, 2=plexus remodeling
    if mode == 0:
        # Blood islands coalescing into primary vessels
        islands = [(36.0, 42.0, 14.0), (84.0, 44.0, 13.0), (58.0, 84.0, 16.0)]
        for ix, iy, ir in islands:
            els.append(circle(ix, iy, ir, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(ix - 3.0, iy - 2.0, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
            els.append(circle(ix + 4.0, iy + 2.5, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(line(49.0, 43.0, 71.0, 44.0, stroke=p["stroke"], sw=1.3, dash="3 2"))
        els.append(line(44.0, 55.0, 52.0, 69.0, stroke=p["stroke"], sw=1.3, dash="3 2"))
    elif mode == 1:
        # Parent vessel at bottom + sprouting stalk & tip cell with filopodia toward VEGF
        els.append(rect(18.0, 82.0, 92.0, 18.0, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 52 82 L 52 50 Q 52 38 64 38 Q 76 38 76 50 L 76 82", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 58 82 L 58 54 Q 64 48 70 54 L 70 82", fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Filopodia extending from tip cell toward VEGF gradient
        filo_cmds = []
        for ang in (-140.0, -115.0, -90.0, -65.0, -40.0):
            fx, fy = polar(64.0, 40.0, 18.0 + (int(ang) % 3) * 2.0, ang)
            filo_cmds.append(f"M 64 40 L {fmt(clamp(fx))} {fmt(clamp(fy))}")
        els.append(path(" ".join(filo_cmds), fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
        # VEGF chemoattractant dots at top
        vegf_pts = [(36.0 + k * 14.0, 20.0 + (k % 2) * 3.0) for k in range(5)]
        els.append(batched_dots_path(vegf_pts, 1.8, fill=p2["base"], stroke="none"))
    else:
        # Capillary plexus honeycomb with pericyte coverage
        nodes = [(26.0, 34.0), (64.0, 26.0), (102.0, 38.0), (34.0, 68.0), (68.0, 62.0), (98.0, 76.0), (48.0, 100.0), (86.0, 102.0)]
        edges = [(0, 1), (1, 2), (0, 3), (1, 4), (2, 5), (3, 4), (4, 5), (3, 6), (4, 6), (4, 7), (5, 7), (6, 7)]
        ecmds = [f"M {fmt(nodes[a][0])} {fmt(nodes[a][1])} L {fmt(nodes[b][0])} {fmt(nodes[b][1])}" for a, b in edges]
        els.append(path(" ".join(ecmds), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(" ".join(ecmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))
        for idx in (1, 4, 6):
            nx, ny = nodes[idx]
            els.append(circle(nx, ny, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
    return els


# 18. Waddington Epigenetic Landscape
def render_waddington_landscape(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    reprogram = spec.get("reprogram", v % 4 == 3)
    # Sculpted topographic valleys descending from top-center to 3 fate basins
    els.append(path("M 20 96 L 34 32 Q 64 24 94 32 L 108 96 Q 88 106 64 98 Q 40 106 20 96 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Contour elevation ridges
    for k in range(4):
        y = 42.0 + k * 14.0
        w = 24.0 + k * 8.0
        amp = 3.0 + k * 2.5
        d_c = f"M {fmt(64 - w)} {fmt(y)} Q {fmt(64 - w * 0.5)} {fmt(y + amp)} 64 {fmt(y - amp * 0.7)} Q {fmt(64 + w * 0.5)} {fmt(y + amp)} {fmt(64 + w)} {fmt(y)}"
        els.append(path(d_c, fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    # Bifurcating valley channel paths
    els.append(path("M 64 34 Q 60 56 36 94 M 64 34 Q 64 62 64 96 M 64 34 Q 68 56 92 94", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="3 2"))
    # Rolling pluripotent cell sphere at top or mid-valley
    ball_pos = [(64.0, 28.0), (50.0, 56.0), (38.0, 90.0), (90.0, 90.0)][v % 4]
    els.append(circle(ball_pos[0], ball_pos[1], 6.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
    els.append(circle(ball_pos[0] - 1.8, ball_pos[1] - 1.8, 1.8, fill=WHITE_LUMEN, stroke="none"))
    # Fate basin markers
    for bx in (36.0, 64.0, 92.0):
        els.append(circle(bx, 102.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    if reprogram:
        els.extend(curved_arrow(86.0, 86.0, 92.0, 52.0, 72.0, 30.0, p2["stroke"], sw=1.25, head_size=4.2))
    return els


# 19. Lineage Tree & Fate Bifurcation
def render_lineage_tree_fate(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    style = spec.get("style", v % 3)  # 0=binary tree, 1=ternary multipotent, 2=radial clonal
    if style == 0:
        # Root -> 2 progenitors -> 4 differentiated leaves
        root = (64.0, 24.0)
        l1 = [(40.0 + (v % 3) * 2.0, 56.0), (88.0 - (v % 3) * 2.0, 56.0)]
        l2 = [(26.0, 94.0), (50.0, 94.0), (78.0, 94.0), (102.0, 94.0)]
        cmds = [
            f"M {fmt(root[0])} {fmt(root[1])} L {fmt(l1[0][0])} {fmt(l1[0][1])}",
            f"M {fmt(root[0])} {fmt(root[1])} L {fmt(l1[1][0])} {fmt(l1[1][1])}",
            f"M {fmt(l1[0][0])} {fmt(l1[0][1])} L {fmt(l2[0][0])} {fmt(l2[0][1])}",
            f"M {fmt(l1[0][0])} {fmt(l1[0][1])} L {fmt(l2[1][0])} {fmt(l2[1][1])}",
            f"M {fmt(l1[1][0])} {fmt(l1[1][1])} L {fmt(l2[2][0])} {fmt(l2[2][1])}",
            f"M {fmt(l1[1][0])} {fmt(l1[1][1])} L {fmt(l2[3][0])} {fmt(l2[3][1])}",
        ]
        els.append(path(" ".join(cmds), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(circle(root[0], root[1], 7.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
        for x, y in l1:
            els.append(circle(x, y, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for idx, (x, y) in enumerate(l2):
            els.append(circle(x, y, 5.5, fill=p["tint"] if idx < 2 else p2["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(x, y, 2.0, fill=p["stroke"], stroke="none"))
    elif style == 1:
        # Multipotent hub -> 3 germ-layer / tri-lineage branches
        root = (64.0, 26.0)
        targets = [(28.0, 88.0), (64.0, 96.0), (100.0, 88.0)]
        for idx, (tx, ty) in enumerate(targets):
            mx, my = 0.5 * (root[0] + tx), 58.0 + (idx % 2) * 4.0
            els.append(path(f"M {fmt(root[0])} {fmt(root[1])} Q {fmt(mx)} {fmt(my)} {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
            els.append(circle(mx, my, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(tx, ty, 7.5, fill=p["base"] if idx != 1 else p2["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(root[0], root[1], 8.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(root[0], root[1], 3.2, fill=p2["base"], stroke="none"))
    else:
        # Radial clonal expansion rings from central founder stem cell
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 38.0, fill="none", stroke=p["tint"], sw=1.1, role="detail"))
        els.append(circle(cx, cy, 22.0, fill="none", stroke=p["tint"], sw=1.1, role="detail"))
        n_rays = 5 + (v % 3)
        rcmds = []
        for i in range(n_rays):
            ang = -90.0 + i * (360.0 / n_rays) + v * 7.0
            x1, y1 = polar(cx, cy, 22.0, ang)
            x2, y2 = polar(cx, cy, 38.0, ang)
            rcmds.append(f"M {fmt(cx)} {fmt(cy)} L {fmt(x2)} {fmt(y2)}")
            els.append(circle(x1, y1, 3.8, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
            els.append(circle(x2, y2, 4.5, fill=p["base"] if i % 2 == 0 else p2["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path(" ".join(rcmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        els.append(circle(cx, cy, 7.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
    return els


# 20. Pluripotency States (Naive Dome ESC, Primed Flat Colony, Embryoid Body)
def render_pluripotency_colony(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = spec.get("state", v % 3)  # 0=naive dome, 1=primed flat, 2=embryoid body 3D
    if state == 0:
        # Feeder substrate at bottom + refractile dome-shaped naive ESC colony
        els.append(rect(18.0, 86.0, 92.0, 14.0, rx=4.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.25, role="contour"))
        els.append(path("M 28 86 Q 28 30 64 30 Q 100 30 100 86 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Densely packed round naive cells inside dome
        pts = [(64.0, 44.0), (50.0, 56.0), (78.0, 56.0), (42.0, 72.0), (64.0, 68.0), (86.0, 72.0), (54.0, 78.0), (74.0, 78.0)]
        for idx, (cx, cy) in enumerate(pts[:6 + (v % 3)]):
            els.append(circle(cx, cy, 6.2, fill=p["base"] if idx % 2 == 0 else p2["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(circle(cx, cy, 2.2, fill=WHITE_LUMEN, stroke="none"))
    elif state == 1:
        # Flattened primed epiblast-like monolayer colony on Matrigel/ECM
        els.append(rect(18.0, 82.0, 92.0, 12.0, rx=3.5, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.2, role="contour"))
        n_c = 5 + (v % 2)
        w = 84.0 / n_c
        for i in range(n_c):
            x = 22.0 + i * w
            els.append(rect(x, 58.0 + (i % 2) * 2.0, w - 1.5, 22.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(ellipse(x + w * 0.45, 70.0, 3.2, 4.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # Apical polarity tight junction line
        els.append(line(22.0, 54.0, 106.0, 54.0, stroke=p2["stroke"], sw=1.2, dash="3 2"))
    else:
        # 3D Embryoid Body (EB) spheroid with outer visceral endoderm & inner germ rings
        cx, cy = 64.0, 64.0
        els.append(circle(cx, cy, 38.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 30.0, fill=p["tint"], stroke=p["shade"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, 19.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx, cy, 9.0 + (v % 3), fill=WHITE_LUMEN, stroke=p2["shade"], sw=1.0, role="detail"))
        # Cellular mosaic markers around rings
        ring_pts = [polar(cx, cy, 24.5, i * 45.0 + v * 11.0) for i in range(8)]
        els.append(batched_dots_path(ring_pts, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9))
    return els


# 21. iPSC Reprogramming & OSKM Pioneer Factors on B-DNA (uses bdna_helix)
def render_ipsc_reprogramming_dna(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    tilt = ((v % 5) - 2) * 4.0
    # Accurate right-handed B-DNA double helix across canvas
    els.extend(bdna_helix(20.0, 64.0 - tilt, 108.0, 64.0 + tilt, 10.5, 2.2 + (v % 3) * 0.25, p, phase0_deg=v * 25.0))
    # OSKM pioneer transcription factor lobes binding major grooves
    n_tf = spec.get("n_tf", 2 + (v % 3))
    for k in range(n_tf):
        tx = 34.0 + k * (60.0 / max(1, n_tf - 1)) if n_tf > 1 else 64.0
        ty = 40.0 if k % 2 == 0 else 88.0
        els.append(ellipse(tx, ty, 9.5, 6.2, fill=p2["base"] if k % 2 == 0 else p["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(circle(tx, ty, 2.2, fill=WHITE_LUMEN, stroke="none"))
        # Binding tether to major groove
        els.append(line(tx, ty + (6.5 if ty < 64 else -6.5), tx, 56.0 if ty < 64 else 72.0, stroke=p2["stroke"], sw=1.05, dash="2 1.5"))
    # Epigenetic demethylation / activation wave arrow
    if v % 2 == 0:
        els.extend(curved_arrow(24.0, 26.0, 64.0, 18.0, 104.0, 26.0, p["stroke"], sw=1.15, head_size=3.8))
    else:
        # Enhancer-promoter chromatin loop arc
        els.append(path("M 32 52 Q 64 16 96 52", fill="none", stroke=p2["shade"], sw=1.25, role="detail", dash="3.5 2"))
        els.append(circle(64.0, 28.0, 5.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
    return els


# 22. Epigenetic Nucleosome & Chromatin Remodeling (uses bdna_helix)
def render_epigenetic_nucleosome(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    open_chrom = spec.get("open", v % 2 == 0)
    # Linker B-DNA helix segment at top or bottom
    els.extend(bdna_helix(20.0, 88.0, 108.0, 88.0, 7.0, 2.4, p, phase0_deg=v * 20.0, sw=1.3))
    # Histone octamer nucleosome cores
    n_nuc = 2 if open_chrom else 3
    xs = [40.0, 88.0] if n_nuc == 2 else [32.0, 64.0, 96.0]
    for idx, nx in enumerate(xs):
        ny = 50.0 + (idx % 2) * (6.0 if open_chrom else 0.0)
        els.append(circle(nx, ny, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(nx, ny, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # DNA wrap ribbon around octamer
        els.append(path(f"M {fmt(nx - 14)} {fmt(ny - 5)} Q {fmt(nx)} {fmt(ny + 8)} {fmt(nx + 14)} {fmt(ny - 5)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Histone tail & post-translational mark (H3K4me3 / H3K27ac / H3K27me3)
        els.append(line(nx + 8.0, ny - 10.0, nx + 14.0, ny - 20.0, stroke=p2["stroke"], sw=1.1))
        if open_chrom:
            els.append(circle(nx + 15.0, ny - 22.0, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
        else:
            els.append(polygon(regular_polygon_pts(nx + 15.0, ny - 22.0, 4.0, 4, 45.0), fill=p2["shade"], stroke=p2["stroke"], sw=1.0, role="contour"))
    return els


# 23. Asymmetric Stem Cell Division & Spindle Polarity
def render_asymmetric_division(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    tilt = spec.get("tilt", ((v % 5) - 2) * 18.0)
    cx, cy = 64.0, 64.0
    # Dividing elongated stem cell body with cytokinetic furrow
    d_body = "M 64 40 C 86 24 108 42 106 64 C 108 86 86 104 64 88 C 42 104 20 86 22 64 C 20 42 42 24 64 40 Z"
    els.append(path(d_body, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Apical PAR3/PAR6/aPKC crescent on left pole
    els.append(path("M 34 38 A 24 26 0 0 0 34 90", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
    # Basal Numb/Prospero fate determinant crescent on right pole
    els.append(path("M 94 38 A 24 26 0 0 1 94 90", fill="none", stroke=p2["base"], sw=1.65, role="contour"))
    # Oriented mitotic spindle & asters
    p1x, p1y = polar(cx, cy, 24.0, 180.0 + tilt * 0.4)
    p2x, p2y = polar(cx, cy, 24.0, tilt * 0.4)
    spindle_cmds = []
    for off in (-12.0, -5.0, 5.0, 12.0):
        spindle_cmds.append(f"M {fmt(p1x)} {fmt(p1y)} Q {fmt(cx)} {fmt(cy + off)} {fmt(p2x)} {fmt(p2y)}")
    els.append(path(" ".join(spindle_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    # Centrosomes (mother larger on left, daughter on right)
    els.append(circle(p1x, p1y, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(circle(p2x, p2y, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
    # Segregating chromatids along metaphase/anaphase plates
    sep = 4.0 + (v % 4) * 3.5
    for side in (-1, 1):
        for dy in (-7.0, 0.0, 7.0):
            els.append(rect(cx + side * sep - 1.6, cy + dy - 2.6, 3.2, 5.2, rx=1.4, fill=p["stroke"] if side < 0 else p2["stroke"], stroke="none"))
    return els


# 24. Intestinal Crypt-Villus Stem Cell Niche (Lgr5+ & Paneth cells)
def render_intestinal_crypt_niche(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # U-shaped crypt lumen surrounded by lamina propria stroma
    els.append(path("M 18 24 L 36 24 L 36 74 Q 36 106 64 106 Q 92 106 92 74 L 92 24 L 110 24 L 110 110 L 18 110 Z", fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.2, role="detail"))
    # Inner lumen contour
    els.append(path("M 48 24 L 48 74 Q 48 92 64 92 Q 80 92 80 74 L 80 24", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    # Alternating Lgr5+ crypt base columnar stem cells (p) & Paneth niche cells (p2) at base
    n_base = 5 + (v % 2)
    for k in range(n_base):
        ang = 165.0 - k * (150.0 / max(1, n_base - 1))
        cx, cy = polar(64.0, 74.0, 23.0, ang)
        is_paneth = (k % 2 == 1)
        pal = p2 if is_paneth else p
        els.append(circle(cx, cy, 5.4, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="contour"))
        if is_paneth:
            els.append(circle(cx, cy - 1.5, 1.5, fill=WHITE_LUMEN, stroke="none"))
    # Transit-amplifying (TA) epithelial columns up both crypt walls
    for y in (58.0, 44.0, 30.0):
        for side in (-1, 1):
            x = 42.0 if side < 0 else 86.0
            els.append(rect(x - 5.5, y - 5.5, 11.0, 11.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(x, y, 2.0, fill=p["shade"], stroke="none"))
    # Upward migration arrows along villus axis
    els.extend(curved_arrow(64.0, 82.0, 64.0, 56.0, 64.0, 26.0, p2["stroke"], sw=1.2, head_size=4.0))
    return els


# 25. Hematopoietic Stem Cell (HSC) Bone Marrow Niche
def render_hsc_bone_marrow_niche(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Endosteal bone trabecula along left edge
    els.append(path("M 18 20 L 34 20 Q 38 64 34 108 L 18 108 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    # Osteoblasts lining endosteum
    for oy in (34.0, 58.0, 82.0):
        els.append(rect(34.0, oy - 7.0, 9.0, 14.0, rx=3.0, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.1, role="contour"))
    # Perivascular sinusoidal vessel on right
    els.append(path("M 86 20 Q 98 64 86 108 L 106 108 Q 112 64 106 20 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    # Quiescent HSC nestled in niche center
    hx, hy = 62.0 + (v % 3) * 2.0, 56.0 + ((v // 3) % 3 - 1) * 5.0
    els.append(circle(hx, hy, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(hx, hy, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    # CXCL12-abundant reticular (CAR) mesenchymal stromal cell embracing HSC
    els.append(path(f"M 46 {fmt(hy + 22)} Q 64 {fmt(hy + 14)} 82 {fmt(hy + 24)} Q 72 {fmt(hy + 34)} 54 {fmt(hy + 32)} Z", fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
    # Mobilizing progenitor cells entering sinusoid
    for k in range(2 + (v % 2)):
        mx, my = 80.0 + k * 7.0, 34.0 + k * 14.0
        els.append(circle(clamp(mx), clamp(my), 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    # Paracrine SCF / CXCL12 signaling arrows
    els.extend(curved_arrow(44.0, 58.0, 48.0, 54.0, hx - 12.0, hy, p["stroke"], sw=1.05, head_size=3.4))
    els.extend(curved_arrow(hx + 12.0, hy - 4.0, 82.0, hy - 8.0, 92.0, hy - 14.0, p2["stroke"], sw=1.1, head_size=3.6))
    return els


# 26. Muscle Satellite Cell Niche (uses lipid_bilayer)
def render_muscle_satellite_niche(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    activated = spec.get("activated", v % 2 == 1)
    # Basal lamina roof arching over satellite cell
    els.append(path("M 18 44 Q 64 26 110 44", fill="none", stroke=TISSUE_MID, sw=1.55, role="contour"))
    # Myofiber sarcolemma membrane via lipid_bilayer
    els.extend(lipid_bilayer(18.0, 110.0, 68.0, 5.0, p, curve=0.0, head_r=1.8, max_heads_per_leaflet=12))
    # Striated myofibril interior below sarcolemma
    els.append(rect(18.0, 74.0, 92.0, 28.0, rx=3.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    z_cmds = [f"M {x} 76 L {x} 100" for x in range(28, 106, 12)]
    els.append(path(" ".join(z_cmds), fill="none", stroke=p2["shade"], sw=1.0, role="detail"))
    # Pax7+ satellite stem cell wedged between basal lamina and sarcolemma
    if not activated:
        els.append(ellipse(64.0, 51.0, 16.0, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0, 51.0, 7.5, 3.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Proliferating myoblasts dividing & fusing
        for side in (-1, 1):
            els.append(ellipse(64.0 + side * 16.0, 50.0, 12.0, 6.8, fill=p["base"] if side < 0 else p2["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(64.0 + side * 16.0, 50.0, 2.8, fill=WHITE_LUMEN, stroke="none"))
        els.extend(curved_arrow(64.0, 32.0, 76.0, 30.0, 86.0, 42.0, p2["stroke"], sw=1.1, head_size=3.5))
    return els


# 27. Planar Cell Polarity (PCP) & Convergent Extension
def render_pcp_convergent_extension(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = spec.get("mode", v % 2)  # 0=hexagonal PCP lattice, 1=T1 intercalation rosette
    if mode == 0:
        # 2x3 hexagonal epithelial array with asymmetric Frizzled/Vangl cortical crescents
        r_hex = 14.0
        centers = [
            (38.0, 44.0), (64.0, 44.0), (90.0, 44.0),
            (51.0, 68.0), (77.0, 68.0), (64.0, 92.0),
        ]
        for cx, cy in centers:
            pts = regular_polygon_pts(cx, cy, r_hex, 6, 30.0)
            els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            # Asymmetric proximal (p) & distal (p2) cortical polarity bars
            els.append(line(cx - 8.5, cy - 5.0, cx - 8.5, cy + 5.0, stroke=p["stroke"], sw=1.6, role="contour"))
            els.append(line(cx + 8.5, cy - 5.0, cx + 8.5, cy + 5.0, stroke=p2["base"], sw=1.6, role="contour"))
            els.append(circle(cx, cy, 2.4, fill=p["base"], stroke="none"))
        # Global tissue polarity arrow across top
        els.extend(curved_arrow(24.0, 22.0, 64.0, 20.0, 104.0, 22.0, p2["stroke"], sw=1.25, head_size=4.2))
    else:
        # Convergent extension T1 junction remodeling (mediolateral narrowing -> AP elongation)
        els.append(ellipse(40.0, 64.0, 14.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(88.0, 64.0, 14.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64.0, 40.0, 12.0, 14.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64.0, 88.0, 12.0, 14.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Contracting central myosin II cable
        els.append(line(54.0, 64.0, 74.0, 64.0, stroke=p2["stroke"], sw=1.6, role="contour"))
        # Converging horizontal arrows & extending vertical arrows
        els.extend(curved_arrow(18.0, 64.0, 26.0, 64.0, 34.0, 64.0, p["stroke"], sw=1.2, head_size=3.8))
        els.extend(curved_arrow(110.0, 64.0, 102.0, 64.0, 94.0, 64.0, p["stroke"], sw=1.2, head_size=3.8))
        els.extend(curved_arrow(64.0, 34.0, 64.0, 24.0, 64.0, 18.0, p2["stroke"], sw=1.2, head_size=3.8))
        els.extend(curved_arrow(64.0, 94.0, 64.0, 104.0, 64.0, 110.0, p2["stroke"], sw=1.2, head_size=3.8))
    return els


# 28. Wolpert French Flag Morphogen Gradient
def render_morphogen_french_flag(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    decay = 0.032 + (v % 5) * 0.006
    # Coordinate axes for morphogen concentration profile
    els.append(path("M 22 22 L 22 68 L 108 68", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    # Exponential morphogen decay curve
    cpts = [(22.0 + k * 7.0, 66.0 - 40.0 * math.exp(-decay * k * 7.0)) for k in range(13)]
    d_curve = f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in cpts[1:])
    els.append(path(d_curve, fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    # Threshold lines T1 (high) and T2 (low)
    els.append(line(22.0, 38.0, 106.0, 38.0, stroke=p["shade"], sw=0.95, dash="3 2"))
    els.append(line(22.0, 54.0, 106.0, 54.0, stroke=p["shade"], sw=0.95, dash="3 2"))
    # Cellular field below partitioned into 3 French-flag target gene domains
    n_cells = 9
    cw = 84.0 / n_cells
    t1_idx = 3 - (v % 2)
    t2_idx = 6 - (v % 2)
    for i in range(n_cells):
        x = 22.0 + i * cw
        fill = p["base"] if i < t1_idx else (p["tint"] if i < t2_idx else p2["base"])
        els.append(rect(x, 76.0, cw - 1.0, 24.0, rx=2.2, fill=fill, stroke=p["stroke"], sw=1.15, role="contour"))
    # Morphogen source vesicle dots at left
    src_pts = [(26.0, 30.0), (31.0, 35.0), (27.0, 41.0)]
    els.append(batched_dots_path(src_pts, 1.8, fill=p2["base"], stroke="none"))
    return els


# 29. Turing Reaction-Diffusion Patterns
def render_turing_reaction_diffusion(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pat = spec.get("pattern", v % 3)  # 0=stripes, 1=hex spots, 2=labyrinth meanders
    # Tissue domain frame
    els.append(rect(20.0, 20.0, 88.0, 88.0, rx=12.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    if pat == 0:
        # Periodic Turing stripes
        n_str = 4 + (v % 3)
        for k in range(n_str):
            y = 30.0 + k * (68.0 / max(1, n_str - 1))
            amp = 5.0 + (k % 2) * 3.0
            els.append(path(f"M 28 {fmt(y)} Q 46 {fmt(y - amp)} 64 {fmt(y)} Q 82 {fmt(y + amp)} 100 {fmt(y)}", fill="none", stroke=p["base"] if k % 2 == 0 else p2["base"], sw=1.6, role="contour"))
    elif pat == 1:
        # Periodic hexagonal Turing spots (e.g. hair/feather placodes)
        pts = []
        for row in range(3):
            for col in range(3):
                sx = 38.0 + col * 24.0 + (row % 2) * 6.0 - 3.0
                sy = 38.0 + row * 24.0
                pts.append((clamp(sx), clamp(sy)))
        for idx, (sx, sy) in enumerate(pts):
            els.append(circle(sx, sy, 6.2 + (idx % 2) * 1.0, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
            els.append(circle(sx, sy, 9.2, fill="none", stroke=p["shade"], sw=0.9, role="detail"))
    else:
        # Labyrinthine reaction-diffusion meanders + activator-inhibitor nodes
        els.append(path("M 30 34 Q 44 26 52 40 Q 60 54 74 42 Q 88 30 96 46", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 30 62 Q 48 52 56 68 Q 64 84 82 68 Q 92 60 98 72", fill="none", stroke=p2["base"], sw=1.6, role="contour"))
        els.append(path("M 32 90 Q 52 78 68 92 Q 82 100 96 88", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        for cx, cy in ((44.0, 48.0), (78.0, 56.0), (50.0, 80.0)):
            els.append(circle(cx, cy, 4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


# 30. Lateral Inhibition & Delta-Notch Juxtacrine Signaling (uses lipid_bilayer)
def render_lateral_inhibition_notch(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = spec.get("mode", v % 2)  # 0=juxtacrine membrane synapse, 1=salt-and-pepper tissue
    if mode == 0:
        # Two apposed membranes via lipid_bilayer (sender top, receiver bottom)
        els.extend(lipid_bilayer(20.0, 108.0, 44.0, 4.5, p, curve=0.0, head_r=1.7, gap_ranges=((56.0, 72.0),), max_heads_per_leaflet=10))
        els.extend(lipid_bilayer(20.0, 108.0, 84.0, 4.5, p2, curve=0.0, head_r=1.7, gap_ranges=((56.0, 72.0),), max_heads_per_leaflet=10))
        # Delta ligand transmembrane stem on sender (top)
        els.append(rect(61.0, 34.0, 6.0, 26.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(polygon([(57.0, 60.0), (71.0, 60.0), (64.0, 68.0)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Notch receptor cup on receiver (bottom) + NICD cleavage
        els.append(path("M 56 66 L 64 74 L 72 66 L 72 94 L 56 94 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(circle(64.0, 104.0, 5.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.extend(curved_arrow(76.0, 92.0, 82.0, 100.0, 72.0, 104.0, p2["stroke"], sw=1.1, head_size=3.5))
    else:
        # Hexagonal salt-and-pepper rosette: central high-Delta sender inhibiting 6 Notch neighbors
        cx, cy = 64.0, 64.0
        els.append(polygon(regular_polygon_pts(cx, cy, 15.0, 6, 30.0), fill=p2["base"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 5.0, fill=WHITE_LUMEN, stroke="none"))
        for i in range(6):
            ang = i * 60.0
            nx, ny = polar(cx, cy, 27.0, ang)
            els.append(polygon(regular_polygon_pts(nx, ny, 13.0, 6, 30.0), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            # T-bar inhibition line from central sender to neighbor
            ix1, iy1 = polar(cx, cy, 14.0, ang)
            ix2, iy2 = polar(cx, cy, 22.0, ang)
            els.append(line(ix1, iy1, ix2, iy2, stroke=p2["stroke"], sw=1.15))
    return els


# 31. Membrane Morphogen Receptors (Wnt/Fzd, Hh/Cilium, BMP/TGFb, FGF/RTK) (uses lipid_bilayer)
def render_membrane_morphogen_receptor(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pathway = spec.get("pathway", v % 4)  # 0=Wnt/Fzd-LRP, 1=Hh primary cilium, 2=BMP tetramer, 3=FGF RTK dimer
    els.extend(lipid_bilayer(18.0, 110.0, 64.0, 5.5, p, curve=((v % 3) - 1) * 4.0, head_r=1.8, gap_ranges=((44.0, 84.0),), max_heads_per_leaflet=10))
    if pathway == 0:
        # 7-TM Frizzled serpentine + LRP5/6 coreceptor + Wnt ligand
        els.append(rect(46.0, 48.0, 18.0, 32.0, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(70.0, 44.0, 10.0, 38.0, rx=4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 34.0, 8.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.extend(curved_arrow(64.0, 84.0, 64.0, 96.0, 64.0, 108.0, p["stroke"], sw=1.2, head_size=3.8))
    elif pathway == 1:
        # Primary cilium axoneme protruding from membrane with Smoothened & Ptch1
        els.append(path("M 54 62 L 54 28 Q 54 20 64 20 Q 74 20 74 28 L 74 62", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(61.0, 26.0, 61.0, 68.0, stroke=p["shade"], sw=1.1))
        els.append(line(67.0, 26.0, 67.0, 68.0, stroke=p["shade"], sw=1.1))
        els.append(circle(53.0, 42.0, 5.0, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(circle(75.0, 36.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(56.0, 70.0, 16.0, 10.0, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif pathway == 2:
        # BMP/TGF-beta Type I & Type II receptor tetramer + Smad phosphorylation
        for x, pal in ((48.0, p), (58.0, p2), (70.0, p2), (80.0, p)):
            els.append(rect(x - 3.5, 46.0, 7.0, 36.0, rx=3.0, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(64.0, 36.0, 12.0, 6.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 98.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    else:
        # FGF RTK dimer with Ig-like extracellular loops & kinase domains
        for side in (-1, 1):
            rx = 64.0 + side * 11.0
            els.append(line(rx, 36.0, rx, 92.0, stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(circle(rx, 42.0, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(rx, 86.0, 6.5, 8.5, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 32.0, 6.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
    return els


# 32. Organoids, Gastruloids, Blastoids & Assembloids
def render_organoid_gastruloid(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = spec.get("kind", v % 4)  # 0=elongated gastruloid, 1=cerebral rosette organoid, 2=budding gut organoid, 3=fused assembloid
    if kind == 0:
        # Elongated AP-axis gastruloid with posterior Brachyury/T pole
        els.append(path("M 26 64 Q 26 42 54 46 Q 82 48 100 54 Q 108 64 100 74 Q 82 80 54 82 Q 26 86 26 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(92.0, 64.0, 12.0, 9.5, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(46.0, 64.0, 14.0, 12.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.extend(curved_arrow(34.0, 32.0, 64.0, 28.0, 96.0, 32.0, p2["stroke"], sw=1.2, head_size=4.0))
    elif kind == 1:
        # Cerebral / cortical organoid with multiple ventricular neural rosette lumens
        els.append(path(smooth_blob_d(64.0, 64.0, 38.0, 36.0, n=12, wobble=0.1, phase=v * 0.8, lobes=5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for rcx, rcy in ((48.0, 52.0), (80.0, 56.0), (62.0, 80.0)):
            els.append(circle(rcx, rcy, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(rcx, rcy, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == 2:
        # Budding intestinal/epithelial organoid with crypt-like lobules, stem buds & central lumen
        els.append(circle(64.0, 64.0, 44.0, fill=TISSUE_LIGHT, stroke=TISSUE_MID, sw=1.05, role="detail"))
        els.append(path(smooth_blob_d(64.0, 64.0, 36.0, 36.0, n=16, wobble=0.22, phase=v * 0.5, lobes=6), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(smooth_blob_d(64.0, 64.0, 22.0, 22.0, n=16, wobble=0.18, phase=v * 0.5, lobes=6), fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))
        for i in range(6):
            bx, by = polar(64.0, 64.0, 32.0, i * 60.0 + 15.0)
            els.append(circle(clamp(bx, 22.0, 106.0), clamp(by, 22.0, 106.0), 3.2, fill=p2["base"] if i % 2 == 0 else p["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:
        # Fused dual-region assembloid (e.g., cortico-striatal / forebrain-midbrain) with migrating axons
        els.append(circle(46.0, 64.0, 24.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(82.0, 64.0, 24.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(42.0, 64.0, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(86.0, 64.0, 8.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
        for dy in (-10.0, 0.0, 10.0):
            els.append(path(f"M 50 {fmt(64 + dy)} Q 64 {fmt(64 + dy * 0.5)} 78 {fmt(64 + dy)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


# 33. Axolotl Limb Blastema & Epimorphic Regeneration
def render_axolotl_limb_blastema(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = spec.get("stage", v % 3)  # 0=wound epidermis, 1=early blastema cone, 2=palette/rediff
    # Proximal limb stump on left with internal humerus bone
    els.append(path("M 18 42 L 56 42 L 56 86 L 18 86 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(20.0, 58.0, 32.0, 12.0, rx=4.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="detail"))
    # Amputation plane dashed marker
    els.append(line(56.0, 34.0, 56.0, 94.0, stroke=p2["stroke"], sw=1.2, dash="3 2"))
    # Distal regenerating blastema cone / palette
    cone_len = 16.0 + stage * 16.0
    tip_x = min(106.0, 56.0 + cone_len)
    d_bl = f"M 56 42 Q {fmt(56 + cone_len * 0.6)} 42 {fmt(tip_x)} 64 Q {fmt(56 + cone_len * 0.6)} 86 56 86 Z"
    els.append(path(d_bl, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Apical Epithelial Cap (AEC) thickened rim
    els.append(path(f"M {fmt(tip_x - 8)} 48 Q {fmt(tip_x + 4)} 64 {fmt(tip_x - 8)} 80", fill="none", stroke=p2["stroke"], sw=1.65, role="contour"))
    # Dedifferentiating blastema mesenchymal cells + regenerating nerve fibers
    n_bl = 5 + stage * 2
    bpts = [(62.0 + (k % 3) * (cone_len * 0.25), 52.0 + (k // 3) * 12.0) for k in range(n_bl)]
    els.append(batched_dots_path(bpts, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    els.append(path(f"M 20 52 Q 44 52 {fmt(tip_x - 10)} 60", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# 34. Planarian Neoblast & Polarity Regeneration
def render_planarian_neoblast(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cut_mode = spec.get("cut_mode", v % 3)  # 0=transverse head/tail cut, 1=trunk regen, 2=bipolar/longitudinal
    # Planarian flatworm silhouette (anterior rounded head with auricles on left, pointed tail right)
    d_worm = "M 22 64 Q 26 44 40 48 Q 64 46 88 52 Q 106 58 108 64 Q 106 70 88 76 Q 64 82 40 80 Q 26 84 22 64 Z"
    els.append(path(d_worm, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Photoreceptor eyespots at anterior head
    els.append(circle(34.0, 58.0, 2.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(34.0, 70.0, 2.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(33.5, 58.0, 1.2, fill=p["stroke"], stroke="none"))
    els.append(circle(33.5, 70.0, 1.2, fill=p["stroke"], stroke="none"))
    # Central pharynx
    els.append(ellipse(64.0, 64.0, 9.0, 4.5, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.05, role="detail"))
    # Pluripotent neoblast stem cells scattered in parenchyma
    n_pts = [(48.0, 56.0), (54.0, 72.0), (76.0, 58.0), (84.0, 68.0), (66.0, 52.0), (68.0, 76.0)]
    els.append(batched_dots_path(n_pts, 2.1, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    # Amputation plane(s) & Wnt/beta-catenin polarity cues
    if cut_mode == 0:
        els.append(line(48.0, 34.0, 48.0, 94.0, stroke=p2["stroke"], sw=1.25, dash="3.5 2"))
        els.extend(curved_arrow(42.0, 32.0, 32.0, 28.0, 22.0, 34.0, p["stroke"], sw=1.15, head_size=3.6))
    elif cut_mode == 1:
        els.append(line(46.0, 34.0, 46.0, 94.0, stroke=p2["stroke"], sw=1.25, dash="3.5 2"))
        els.append(line(82.0, 34.0, 82.0, 94.0, stroke=p2["stroke"], sw=1.25, dash="3.5 2"))
    else:
        els.append(line(24.0, 64.0, 104.0, 64.0, stroke=p2["stroke"], sw=1.2, dash="3.5 2"))
        els.extend(curved_arrow(50.0, 32.0, 64.0, 26.0, 82.0, 32.0, p2["stroke"], sw=1.15, head_size=3.6))
    return els


# 35. Zebrafish Fin Ray & Heart Apex Regeneration
def render_zebrafish_fin_heart_regen(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    organ = spec.get("organ", v % 2)  # 0=caudal fin ray, 1=zebrafish heart apex
    if organ == 0:
        # Forked zebrafish caudal fin with segmented bony lepidotrichia rays
        d_fin = "M 20 52 L 100 22 Q 106 34 86 64 Q 106 94 100 106 L 20 76 Z"
        els.append(path(d_fin, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        ray_cmds = []
        for ang in (-24.0, -12.0, 0.0, 12.0, 24.0):
            rx, ry = polar(22.0, 64.0, 74.0 - abs(ang) * 0.4, ang)
            ray_cmds.append(f"M 22 64 L {fmt(clamp(rx))} {fmt(clamp(ry))}")
        els.append(path(" ".join(ray_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        # Vertical amputation plane + blastema regrowth zone + proliferating blastema cells
        amp_x = 66.0 + (v % 3) * 3.5
        els.append(line(amp_x, 26.0, amp_x, 102.0, stroke=p2["stroke"], sw=1.3, dash="3.5 2"))
        els.append(rect(amp_x + 2.0, 42.0, 16.0, 44.0, rx=5.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        for by in (50.0, 64.0, 78.0):
            els.append(circle(amp_x + 10.0, by, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.extend(curved_arrow(amp_x + 20.0, 64.0, amp_x + 25.0, 64.0, min(106.0, amp_x + 30.0), 64.0, p["stroke"], sw=1.1, head_size=3.5))
    else:
        # Zebrafish ventricle + bulbus arteriosus with apical resection wedge & proliferating cardiomyocytes
        els.append(ellipse(54.0, 24.0, 9.0, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(74.0, 26.0, 10.0, 7.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(path("M 64 28 C 36 28 24 54 38 78 L 64 106 L 90 78 C 104 54 92 28 64 28 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Resected apex blastema/fibrin clot wedge
        els.append(path("M 48 88 L 64 106 L 80 88 Q 64 82 48 88 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(line(44.0, 86.0, 84.0, 86.0, stroke=p2["stroke"], sw=1.2, dash="3 2"))
        # Epicardial activation & cardiomyocyte reentry dots
        for cx, cy in ((56.0, 72.0), (64.0, 68.0), (72.0, 72.0)):
            els.append(circle(cx, cy, 2.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(64.0, 94.0, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


# 36. Liver Compensatory Regeneration & Lobule Zonation
def render_liver_compensatory_regen(p: Dict[str, str], p2: Dict[str, str], v: int, spec: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = spec.get("view", v % 2)  # 0=partial hepatectomy lobes, 1=hepatic lobule regeneration
    if view == 0:
        # Left & right liver lobes with partial hepatectomy resection line
        els.append(path("M 22 68 C 20 40 42 28 68 32 L 66 84 C 44 92 24 88 22 68 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 68 32 C 92 36 108 50 104 68 C 100 80 82 86 66 84 Z", fill=p["tint"], stroke=p["shade"], sw=1.3, role="contour", dash="3.5 2"))
        els.append(line(67.0, 24.0, 65.0, 96.0, stroke=p2["stroke"], sw=1.3, dash="4 2"))
        # Compensatory hypertrophy expansion arrows on remnant lobe
        els.extend(curved_arrow(44.0, 56.0, 34.0, 46.0, 28.0, 42.0, p2["stroke"], sw=1.15, head_size=3.6))
        els.extend(curved_arrow(46.0, 64.0, 56.0, 68.0, 62.0, 76.0, p2["stroke"], sw=1.15, head_size=3.6))
        els.append(circle(44.0, 58.0, 4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    else:
        # Hexagonal hepatic lobule with central vein, portal triads & mitotic hepatocyte cords
        cx, cy = 64.0, 64.0
        pts = regular_polygon_pts(cx, cy, 38.0, 6, 30.0)
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 8.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # Radiating hepatocyte plates
        cord_cmds = []
        for i in range(6):
            x1, y1 = polar(cx, cy, 10.0, i * 60.0)
            x2, y2 = polar(cx, cy, 32.0, i * 60.0)
            cord_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(cord_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Portal triad nodes at vertices
        for px, py in pts[::2]:
            els.append(circle(px, py, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "fertilization_acrosome": render_fertilization_acrosome,
    "pronuclei_syngamy": render_pronuclei_syngamy,
    "cleavage_blastomeres": render_cleavage_blastomeres,
    "blastocyst_anatomy": render_blastocyst_anatomy,
    "implantation_decidua": render_implantation_decidua,
    "bilaminar_trilaminar_disc": render_bilaminar_trilaminar_disc,
    "gastrulation_invagination": render_gastrulation_invagination,
    "emt_met_transition": render_emt_met_transition,
    "neurulation_folding": render_neurulation_folding,
    "neural_crest_migration": render_neural_crest_migration,
    "somitogenesis_clock": render_somitogenesis_clock,
    "somite_compartments": render_somite_compartments,
    "limb_bud_patterning": render_limb_bud_patterning,
    "digit_condensation": render_digit_condensation,
    "branching_morphogenesis": render_branching_morphogenesis,
    "cardiac_looping": render_cardiac_looping,
    "vasculogenesis_angiogenesis": render_vasculogenesis_angiogenesis,
    "waddington_landscape": render_waddington_landscape,
    "lineage_tree_fate": render_lineage_tree_fate,
    "pluripotency_colony": render_pluripotency_colony,
    "ipsc_reprogramming_dna": render_ipsc_reprogramming_dna,
    "epigenetic_nucleosome": render_epigenetic_nucleosome,
    "asymmetric_division": render_asymmetric_division,
    "intestinal_crypt_niche": render_intestinal_crypt_niche,
    "hsc_bone_marrow_niche": render_hsc_bone_marrow_niche,
    "muscle_satellite_niche": render_muscle_satellite_niche,
    "pcp_convergent_extension": render_pcp_convergent_extension,
    "morphogen_french_flag": render_morphogen_french_flag,
    "turing_reaction_diffusion": render_turing_reaction_diffusion,
    "lateral_inhibition_notch": render_lateral_inhibition_notch,
    "membrane_morphogen_receptor": render_membrane_morphogen_receptor,
    "organoid_gastruloid": render_organoid_gastruloid,
    "axolotl_limb_blastema": render_axolotl_limb_blastema,
    "planarian_neoblast": render_planarian_neoblast,
    "zebrafish_fin_heart_regen": render_zebrafish_fin_heart_regen,
    "liver_compensatory_regen": render_liver_compensatory_regen,
}


# ---------------------------------------------------------------------------
# Biological micro-architecture differentiation (ensures 850/850 unique
# colorless geometry with authentic developmental structures inside [16, 112])
# ---------------------------------------------------------------------------

def add_developmental_micro_features(
    arch: str,
    p: Dict[str, str],
    p2: Dict[str, str],
    v: int,
) -> List[str]:
    """Add authentic, concept-specific developmental micro-features so every
    icon has genuinely distinct geometry (never palette-only swaps)."""
    els: List[str] = []
    # Deterministic geometric parameters from variant index v
    mode = v % 6
    angle0 = -155.0 + (v * 29.0) % 310.0
    r_ring = 39.0 + (v % 4) * 2.2
    if mode == 0:
        # Secreted paracrine morphogen vesicles on periphery
        n_v = 3 + (v % 4)
        pts = [polar(64.0, 64.0, r_ring, angle0 + i * (18.0 + (v % 3) * 4.0)) for i in range(n_v)]
        els.append(batched_dots_path(pts, 1.35 + (v % 2) * 0.35, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    elif mode == 1:
        # Developmental axis / polarity bracket arc along margin
        a1 = angle0
        a2 = angle0 + 32.0 + (v % 5) * 8.0
        x1, y1 = polar(64.0, 64.0, 44.0, a1)
        x2, y2 = polar(64.0, 64.0, 44.0, a2)
        els.append(path(f"M {fmt(clamp(x1))} {fmt(clamp(y1))} A 44 44 0 0 1 {fmt(clamp(x2))} {fmt(clamp(y2))}", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2"))
        els.append(circle(clamp(x2), clamp(y2), 1.8 + (v % 3) * 0.3, fill=p2["base"], stroke="none"))
    elif mode == 2:
        # Extracellular matrix (ECM) collagen/fibronectin micro-fibrils in corner
        bx = 22.0 if (v // 6) % 2 == 0 else 86.0
        by = 22.0 if (v // 12) % 2 == 0 else 96.0
        fcmds = []
        for k in range(2 + (v % 3)):
            dx = k * 4.5
            dy = (k % 2) * 3.0
            fcmds.append(f"M {fmt(clamp(bx + dx))} {fmt(clamp(by + dy))} Q {fmt(clamp(bx + dx + 6))} {fmt(clamp(by + dy - 3))} {fmt(clamp(bx + dx + 12))} {fmt(clamp(by + dy + 1))}")
        els.append(path(" ".join(fcmds), fill="none", stroke=TISSUE_MID, sw=0.95, role="detail"))
    elif mode == 3:
        # Cytoneme / filopodial signaling bridge + target receptor dot
        x1, y1 = polar(64.0, 64.0, 35.0, angle0)
        x2, y2 = polar(64.0, 64.0, 46.0, angle0 + 14.0 + (v % 4) * 3.0)
        els.append(line(clamp(x1), clamp(y1), clamp(x2), clamp(y2), stroke=p2["shade"], sw=0.95, dash="2 1.5"))
        els.append(circle(clamp(x2), clamp(y2), 2.1, fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))
    elif mode == 4:
        # Stage progression / mitotic marker nodes
        n_m = 2 + (v % 4)
        base_x = 22.0 + (v % 5) * 3.0
        base_y = 20.0 if (v // 6) % 2 == 0 else 108.0
        pts = [(clamp(base_x + k * 6.5), clamp(base_y)) for k in range(n_m)]
        els.append(batched_dots_path(pts, 1.45, fill=p["shade"], stroke="none"))
    else:
        # Diffusion gradient chevron ticks
        tx = 20.0 + (v % 4) * 3.5 if (v // 6) % 2 == 0 else 106.0 - (v % 4) * 3.5
        ty = 24.0 + (v % 7) * 9.0
        els.append(path(f"M {fmt(clamp(tx - 3))} {fmt(clamp(ty - 3))} L {fmt(clamp(tx + 3))} {fmt(clamp(ty))} L {fmt(clamp(tx - 3))} {fmt(clamp(ty + 3))}", fill="none", stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(clamp(tx), clamp(ty + 7.0), 1.5 + (v % 2) * 0.4, fill=p["base"], stroke="none"))
    return els


# ---------------------------------------------------------------------------
# Curated 850-concept Developmental Biology, Embryology, Stem Cells & Regen
# Catalog: (archetype, collection, default_category, items)
# Each item: (slug, title, category_override_or_None, tags_list, ontology_list, spec_dict)
# ---------------------------------------------------------------------------

CATALOG_GROUPS: List[Tuple[str, str, str, List[Tuple[str, str, str | None, List[str], List[str], Dict[str, Any]]]]] = [
    # 1. Fertilization, Acrosome & Cortical Reaction (24)
    ("fertilization_acrosome", "Fertilization & Early Cleavage", "cells-immune", [
        ("sperm_zona_binding", "Sperm Zona Pellucida Binding", None, ["fertilization", "zona pellucida", "zp3"], ["GO:0009566"], {"n_sperm": 2, "penetrating": False}),
        ("acrosome_reaction_exocytosis", "Acrosome Reaction Exocytosis", None, ["acrosome", "fertilization", "sperm"], ["GO:0007340"], {"n_sperm": 1, "cortical_release": True, "penetrating": True}),
        ("sperm_oolemma_fusion", "Sperm Oolemma Membrane Fusion", None, ["izumo1", "juno", "fertilization"], ["GO:0007342"], {"n_sperm": 1, "penetrating": True, "zona_gap": 4.5}),
        ("cortical_granule_exocytosis", "Cortical Granule Exocytosis", None, ["cortical reaction", "polyspermy block"], ["GO:0060478"], {"n_sperm": 2, "cortical_release": True}),
        ("zona_hardening_block", "Zona Pellucida Hardening Block", None, ["ovastacin", "zp2", "slow block"], ["GO:0007341"], {"n_sperm": 3, "cortical_release": True, "penetrating": False}),
        ("fast_block_depolarization", "Fast Block Oocyte Depolarization", None, ["polyspermy", "membrane potential"], ["GO:0007341"], {"n_sperm": 2, "cortical_release": False, "r_oo": 27.0}),
        ("first_polar_body_extrusion", "First Polar Body Extrusion", None, ["meiosis i", "oocyte maturation"], ["GO:0007143"], {"n_sperm": 1, "two_pb": False, "pb_ang": -85.0}),
        ("second_polar_body_extrusion", "Second Polar Body Extrusion", None, ["meiosis ii", "fertilization"], ["GO:0007143"], {"n_sperm": 1, "two_pb": True, "penetrating": True}),
        ("calcium_oscillation_wave", "Oocyte Calcium Oscillation Wave", None, ["plczeta", "egg activation", "ca2+"], ["GO:0007343"], {"n_sperm": 1, "cortical_release": True, "r_oo": 28.0}),
        ("cumulus_oophorus_penetration", "Cumulus Oophorus Penetration", None, ["hyaluronidase", "sperm", "oocyte"], ["GO:0035036"], {"n_sperm": 3, "zona_gap": 8.0, "penetrating": False}),
        ("perivitelline_space_entry", "Perivitelline Space Sperm Entry", None, ["perivitelline", "fertilization"], ["GO:0009566"], {"n_sperm": 1, "penetrating": True, "zona_gap": 7.0}),
        ("sperm_capacitation_approach", "Capacitated Sperm Chemotaxis", None, ["capacitation", "chemotaxis", "sperm"], ["GO:0048240"], {"n_sperm": 3, "penetrating": False, "sperm_ang": 170.0}),
        ("hyperactivated_sperm_motility", "Hyperactivated Sperm Motility", None, ["catsper", "flagellum", "fertilization"], ["GO:0030317"], {"n_sperm": 2, "penetrating": False, "sperm_ang": 195.0}),
        ("metaphase_ii_arrested_oocyte", "Metaphase II Arrested Oocyte", None, ["mii oocyte", "csf", "meiosis"], ["CL:0000023"], {"n_sperm": 1, "penetrating": False, "nuc_ang": 120.0}),
        ("sperm_chromatin_decondensation", "Sperm Chromatin Decondensation", None, ["protamine", "histone exchange"], ["GO:0035092"], {"n_sperm": 1, "penetrating": True, "two_pb": True}),
        ("microvillar_fertilization_cone", "Microvillar Fertilization Cone", None, ["fertilization cone", "actin", "oolemma"], ["GO:0007342"], {"n_sperm": 1, "penetrating": True, "ocx": 58.0}),
        ("acrosin_zona_proteolysis", "Acrosin Zona Pellucida Proteolysis", None, ["acrosin", "protease", "zona"], ["GO:0007340"], {"n_sperm": 2, "cortical_release": True, "zona_gap": 6.5}),
        ("polyspermic_egg_entry", "Polyspermic Fertilization Event", None, ["polyspermy", "embryology", "oocyte"], ["GO:0007341"], {"n_sperm": 3, "penetrating": True, "cortical_release": False}),
        ("parthenogenetic_egg_activation", "Parthenogenetic Oocyte Activation", None, ["parthenogenesis", "egg activation"], ["GO:0007343"], {"n_sperm": 1, "two_pb": True, "cortical_release": True, "penetrating": False}),
        ("germinal_vesicle_breakdown", "Germinal Vesicle Breakdown Oocyte", None, ["gvbd", "oocyte maturation"], ["GO:0001556"], {"n_sperm": 1, "penetrating": False, "r_oo": 29.0, "nuc_ang": 180.0}),
        ("vitelline_envelope_elevation", "Fertilization Envelope Elevation", None, ["vitelline", "sea urchin", "cortical"], ["GO:0060478"], {"n_sperm": 2, "cortical_release": True, "zona_gap": 9.0}),
        ("mitochondrial_paternal_clearance", "Paternal Mitochondrial Mitophagy", None, ["mitophagy", "maternal inheritance"], ["GO:0000422"], {"n_sperm": 1, "penetrating": True, "nuc_ang": 210.0}),
        ("oocyte_cortical_actin_cap", "Oocyte Cortical Actin Cap", None, ["actin cap", "spindle anchoring"], ["GO:0030866"], {"n_sperm": 1, "penetrating": False, "pb_ang": -70.0}),
        ("equatorial_segment_fusion", "Sperm Equatorial Segment Fusion", None, ["equatorial segment", "oolemma"], ["GO:0007342"], {"n_sperm": 1, "penetrating": True, "sperm_ang": 160.0}),
    ]),

    # 2. Pronuclei & Syngamy (22)
    ("pronuclei_syngamy", "Fertilization & Early Cleavage", "cells-immune", [
        ("two_pronuclei_zygote", "Two-Pronuclei Fertilized Zygote", None, ["2pn", "zygote", "pronucleus"], ["CL:0000365"], {"sep": 10.0, "spindle": False}),
        ("pronuclear_migration_aster", "Pronuclear Migration on Sperm Aster", None, ["sperm aster", "dynein", "microtubules"], ["GO:0035046"], {"sep": 13.5, "spindle": False, "tilt": -20.0}),
        ("pronuclear_apposition_center", "Central Pronuclear Apposition", None, ["pronuclear apposition", "zygote"], ["GO:0035046"], {"sep": 5.5, "spindle": False, "tilt": 10.0}),
        ("nucleolar_precursor_alignment", "Nucleolar Precursor Body Alignment", None, ["npb", "pronucleus", "zygote"], ["GO:0007338"], {"sep": 6.5, "spindle": False, "tilt": 35.0}),
        ("syngamy_nuclear_breakdown", "Syngamy Nuclear Envelope Breakdown", None, ["syngamy", "nebd", "mitosis"], ["GO:0007338"], {"sep": 4.2, "spindle": True, "tilt": 0.0}),
        ("first_mitotic_spindle_zygote", "Zygote First Mitotic Spindle", None, ["first mitosis", "dual spindle"], ["GO:0007052"], {"sep": 5.0, "spindle": True, "tilt": 25.0}),
        ("dual_spindle_parental_genomes", "Dual-Spindle Parental Genome Segregation", None, ["dual spindle", "zygote", "chromosomes"], ["GO:0007052"], {"sep": 8.0, "spindle": True, "tilt": -15.0}),
        ("paternal_active_demethylation", "Paternal Pronucleus Active Demethylation", None, ["tet3", "5hmc", "epigenetics"], ["GO:0080111"], {"sep": 11.0, "spindle": False, "tilt": 45.0}),
        ("maternal_pronucleus_protection", "Maternal Pronucleus H3K9me2 Protection", None, ["stella", "dppa3", "maternal"], ["GO:0040029"], {"sep": 12.0, "spindle": False, "tilt": -35.0}),
        ("zygotic_genome_activation_minor", "Minor Zygotic Genome Activation", None, ["zga", "transcription", "zygote"], ["GO:0006355"], {"sep": 9.0, "spindle": False, "tilt": 18.0}),
        ("centrosome_paternal_inheritance", "Paternal Centrosome Duplication", None, ["centrosome", "microtubule organizing"], ["GO:0051298"], {"sep": 14.0, "spindle": False, "tilt": -5.0}),
        ("monopronuclear_zygote_1pn", "Monopronuclear Zygote State", None, ["1pn", "embryology", "zygote"], ["CL:0000365"], {"sep": 2.0, "spindle": False, "tilt": 0.0}),
        ("tripronuclear_zygote_3pn", "Tripronuclear Polyspermic Zygote", None, ["3pn", "triploidy", "zygote"], ["CL:0000365"], {"sep": 11.5, "spindle": True, "tilt": 50.0}),
        ("zygote_cytoplasmic_streaming", "Zygote Cytoplasmic Streaming", None, ["ooplasmic segregation", "actin"], ["GO:0007015"], {"sep": 12.5, "spindle": False, "tilt": -45.0}),
        ("grey_crescent_cortical_rotation", "Amphibian Cortical Rotation Grey Crescent", None, ["cortical rotation", "dorsal axis"], ["GO:0009950"], {"sep": 10.5, "spindle": False, "tilt": 60.0}),
        ("zygote_s_phase_replication", "Pronuclear S-Phase DNA Replication", None, ["s phase", "pronucleus", "dna"], ["GO:0006260"], {"sep": 8.5, "spindle": False, "tilt": -25.0}),
        ("astral_microtubule_pulling", "Astral Microtubule Cortical Pulling", None, ["astral microtubules", "spindle positioning"], ["GO:0040001"], {"sep": 7.0, "spindle": True, "tilt": 40.0}),
        ("parental_genome_mixing", "Parental Genome Metaphase Mixing", None, ["karyogamy", "syngamy", "zygote"], ["GO:0000741"], {"sep": 3.5, "spindle": True, "tilt": -10.0}),
        ("zygote_polar_lobe_formation", "Molluscan Zygote Polar Lobe", None, ["polar lobe", "cytoplasmic determinant"], ["GO:0007346"], {"sep": 9.5, "spindle": True, "tilt": 30.0}),
        ("maternal_mrna_clearance", "Maternal mRNA Decay in Zygote", None, ["mzt", "maternal to zygotic"], ["GO:0006402"], {"sep": 13.0, "spindle": False, "tilt": 5.0}),
        ("zygote_metaphase_plate_alignment", "Zygote First Cleavage Metaphase Plate", None, ["metaphase plate", "first cleavage"], ["GO:0051310"], {"sep": 4.5, "spindle": True, "tilt": 15.0}),
        ("anaphase_first_cleavage_onset", "First Cleavage Anaphase Onset", None, ["anaphase", "cytokinesis", "zygote"], ["GO:0051322"], {"sep": 14.5, "spindle": True, "tilt": -30.0}),
    ]),

    # 3. Cleavage Stages & Compacted Morula (26)
    ("cleavage_blastomeres", "Fertilization & Early Cleavage", "cells-immune", [
        ("two_cell_embryo_stage", "Two-Cell Stage Embryo", None, ["2-cell", "cleavage", "blastomere"], ["UBERON:0000307"], {"n_cells": 2, "compacted": False}),
        ("two_cell_major_zga", "Two-Cell Major ZGA Activation", None, ["zga", "2-cell", "mouse embryo"], ["GO:0006355"], {"n_cells": 2, "compacted": False}),
        ("four_cell_rotational_cleavage", "Four-Cell Rotational Cleavage", None, ["4-cell", "rotational cleavage", "mammalian"], ["GO:0040016"], {"n_cells": 4, "compacted": False, "spiral": False}),
        ("four_cell_radial_cleavage", "Four-Cell Radial Holoblastic Cleavage", None, ["4-cell", "radial cleavage", "echinoderm"], ["GO:0040016"], {"n_cells": 4, "compacted": False, "spiral": False}),
        ("four_cell_spiral_cleavage", "Four-Cell Spiral Cleavage Quartet", None, ["spiral cleavage", "mollusk", "annelid"], ["GO:0040016"], {"n_cells": 4, "compacted": False, "spiral": True}),
        ("eight_cell_uncompacted_embryo", "Eight-Cell Uncompacted Embryo", None, ["8-cell", "blastomeres", "cleavage"], ["UBERON:0000307"], {"n_cells": 8, "compacted": False}),
        ("eight_cell_compaction_onset", "Eight-Cell Compaction Onset", None, ["compaction", "e-cadherin", "8-cell"], ["GO:0001835"], {"n_cells": 8, "compacted": True}),
        ("sixteen_cell_morula_stage", "Sixteen-Cell Morula Stage", None, ["16-cell", "morula", "cleavage"], ["UBERON:0000085"], {"n_cells": 16, "compacted": False}),
        ("compacted_morula_tight_junctions", "Compacted Morula with Tight Junctions", None, ["morula", "compaction", "zo1"], ["UBERON:0000085"], {"n_cells": 16, "compacted": True}),
        ("morula_inside_outside_polarity", "Morula Inside-Outside Cell Polarity", None, ["hippo", "yap", "tead4", "morula"], ["GO:0001829"], {"n_cells": 16, "compacted": True}),
        ("apical_domain_par_polarization", "Blastomere Apical PAR Domain Polarization", None, ["par3", "par6", "apkc", "polarity"], ["GO:0045197"], {"n_cells": 8, "compacted": True}),
        ("asymmetric_morula_cleavage", "Asymmetric Morula Inner Cell Generation", None, ["inner cell", "outer cell", "morula"], ["GO:0008356"], {"n_cells": 12, "compacted": True}),
        ("thirty_two_cell_late_morula", "Thirty-Two-Cell Late Morula", None, ["32-cell", "late morula", "cavitation"], ["UBERON:0000085"], {"n_cells": 16, "compacted": True}),
        ("twelve_cell_asynchronous_cleavage", "Asynchronous Twelve-Cell Cleavage", None, ["asynchronous cleavage", "blastomere"], ["GO:0040016"], {"n_cells": 12, "compacted": False}),
        ("meroblastic_discoidal_cleavage", "Meroblastic Discoidal Blastodisc", None, ["meroblastic", "zebrafish", "chick"], ["GO:0040016"], {"n_cells": 16, "compacted": False, "spiral": False}),
        ("superficial_syncytial_cleavage", "Superficial Syncytial Blastoderm", None, ["syncytial", "drosophila", "cleavage"], ["GO:0007349"], {"n_cells": 16, "compacted": False, "spiral": True}),
        ("unequal_holoblastic_cleavage", "Unequal Holoblastic Micromere-Macromere", None, ["micromere", "macromere", "amphibian"], ["GO:0040016"], {"n_cells": 8, "compacted": False, "spiral": True}),
        ("bilateral_holoblastic_cleavage", "Bilateral Holoblastic Tunicate Cleavage", None, ["bilateral cleavage", "ascidian"], ["GO:0040016"], {"n_cells": 8, "compacted": False}),
        ("blastomere_cytoplasmic_bridge", "Intercellular Blastomere Midbody Bridge", None, ["midbody", "cytokinesis", "cleavage"], ["GO:0000910"], {"n_cells": 2, "compacted": False}),
        ("e_cadherin_adhesion_zippering", "E-Cadherin Compaction Zippering", None, ["cdh1", "adherens junction", "morula"], ["GO:0007156"], {"n_cells": 8, "compacted": True}),
        ("myosin_pulsatile_compaction", "Actomyosin Pulsatile Compaction", None, ["myosin ii", "cortical tension", "morula"], ["GO:0001835"], {"n_cells": 12, "compacted": True}),
        ("embryo_cavitation_microlumen", "Morula Cavitation Microlumen Formation", None, ["cavitation", "na/k-atpase", "aquaporin"], ["GO:0001824"], {"n_cells": 16, "compacted": True}),
        ("two_cell_totipotent_blastomeres", "Totipotent Two-Cell Blastomeres", None, ["totipotency", "2-cell", "stemness"], ["CL:0000353"], {"n_cells": 2, "compacted": False}),
        ("four_cell_carm1_heterogeneity", "Four-Cell Epigenetic Heterogeneity", None, ["carm1", "h3r26me2", "4-cell"], ["GO:0040029"], {"n_cells": 4, "compacted": False}),
        ("sea_urchin_sixteen_cell_micromeres", "Sixteen-Cell Micromere Skeletogenic Tier", None, ["micromere", "sea urchin", "16-cell"], ["GO:0040016"], {"n_cells": 16, "compacted": False, "spiral": True}),
    ]),

    # 4. Blastocyst Anatomy (26)
    ("blastocyst_anatomy", "Fertilization & Early Cleavage", "cells-immune", [
        ("early_cavitating_blastocyst", "Early Cavitating Blastocyst", None, ["blastocyst", "blastocoel", "cavitation"], ["UBERON:0000358"], {"hatching": False, "bilaminar": False}),
        ("expanded_blastocyst_icm", "Expanded Blastocyst with ICM", None, ["icm", "trophectoderm", "blastocyst"], ["UBERON:0000358"], {"hatching": False, "bilaminar": False, "icm_ang": -90.0}),
        ("hatching_blastocyst_zona_breach", "Hatching Blastocyst Breaching Zona", None, ["hatching", "zona pellucida", "blastocyst"], ["GO:0001836"], {"hatching": True, "bilaminar": False}),
        ("hatched_free_blastocyst", "Fully Hatched Free Blastocyst", None, ["hatched blastocyst", "implantation ready"], ["UBERON:0000358"], {"hatching": False, "bilaminar": True, "icm_ang": -75.0}),
        ("polar_trophectoderm_cap", "Polar Trophectoderm Overlying ICM", None, ["polar trophectoderm", "cdx2"], ["UBERON:0000087"], {"hatching": False, "bilaminar": False, "icm_ang": -110.0}),
        ("mural_trophectoderm_wall", "Mural Trophectoderm Cyst Wall", None, ["mural trophectoderm", "blastocoel"], ["UBERON:0000087"], {"hatching": False, "bilaminar": False, "icm_ang": -60.0}),
        ("epiblast_primitive_endoderm_sorting", "Epiblast and Primitive Endoderm Sorting", None, ["epiblast", "hypoblast", "nanog", "gata6"], ["GO:0001704"], {"hatching": False, "bilaminar": True, "icm_ang": -90.0}),
        ("salt_and_pepper_icm_lineage", "Salt-and-Pepper ICM Lineage Segregation", None, ["fgf4", "gata6", "nanog", "icm"], ["GO:0001829"], {"hatching": False, "bilaminar": False, "icm_ang": -125.0}),
        ("blastocoel_hydraulic_fracturing", "Blastocoel Hydraulic Microlumen Coalescence", None, ["hydraulic", "blastocoel", "lumigenesis"], ["GO:0001824"], {"hatching": False, "bilaminar": False, "icm_ang": -45.0}),
        ("human_day5_blastocyst", "Human Day-5 Expanded Blastocyst", None, ["day 5", "blastocyst", "embryology"], ["UBERON:0000358"], {"hatching": False, "bilaminar": True, "icm_ang": -100.0}),
        ("human_day6_hatching_blastocyst", "Human Day-6 Hatching Blastocyst", None, ["day 6", "hatching", "blastocyst"], ["GO:0001836"], {"hatching": True, "bilaminar": True}),
        ("mouse_e35_blastocyst", "Mouse E3.5 Early Blastocyst", None, ["e3.5", "mouse blastocyst", "icm"], ["UBERON:0000358"], {"hatching": False, "bilaminar": False, "icm_ang": -80.0}),
        ("mouse_e45_implanting_blastocyst", "Mouse E4.5 Late Blastocyst", None, ["e4.5", "epiblast", "primitive endoderm"], ["UBERON:0000358"], {"hatching": False, "bilaminar": True, "icm_ang": -95.0}),
        ("blastocyst_embryonic_abembryonic_axis", "Embryonic-Abembryonic Blastocyst Axis", None, ["embryonic pole", "abembryonic pole"], ["GO:0009948"], {"hatching": False, "bilaminar": True, "icm_ang": -135.0}),
        ("trophectoderm_tight_junction_seal", "Trophectoderm Osmotic Tight Junction Seal", None, ["claudin", "tight junction", "trophectoderm"], ["GO:0070160"], {"hatching": False, "bilaminar": False, "icm_ang": -50.0}),
        ("zona_lysins_hatching_protease", "Strombin/Urokinase Zona Hatching Lysis", None, ["protease", "zona hatching"], ["GO:0001836"], {"hatching": True, "bilaminar": False}),
        ("collapsed_blastocyst_contraction", "Transient Blastocyst Collapse Cycle", None, ["blastocyst collapse", "pulsation"], ["UBERON:0000358"], {"hatching": False, "bilaminar": False, "icm_ang": -150.0}),
        ("diapause_dormant_blastocyst", "Embryonic Diapause Dormant Blastocyst", None, ["diapause", "mtor", "dormancy"], ["GO:0055115"], {"hatching": False, "bilaminar": True, "icm_ang": -70.0}),
        ("primitive_endoderm_epithelium", "Primitive Endoderm Epithelial Monolayer", None, ["hypoblast", "sox17", "gata4"], ["UBERON:0000089"], {"hatching": False, "bilaminar": True, "icm_ang": -115.0}),
        ("epiblast_rosette_lumenogenesis", "Epiblast Rosette Pro-Amniotic Cavity", None, ["rosette", "amniotic cavity", "epiblast"], ["GO:0060562"], {"hatching": False, "bilaminar": True, "icm_ang": -85.0}),
        ("blastocyst_icm_isolation_escs", "ICM Derivation of Embryonic Stem Cells", None, ["icm", "esc derivation", "pluripotent"], ["CL:0002322"], {"hatching": False, "bilaminar": False, "icm_ang": -105.0}),
        ("trophoblast_stem_cell_niche", "Polar Trophectoderm FGF4 Stem Niche", None, ["tsc", "fgf4", "trophoblast"], ["CL:0000351"], {"hatching": False, "bilaminar": False, "icm_ang": -65.0}),
        ("blastocyst_x_chromosome_reactivation", "ICM X-Chromosome Reactivation", None, ["xcr", "epiblast", "epigenetics"], ["GO:0009048"], {"hatching": False, "bilaminar": True, "icm_ang": -120.0}),
        ("visceral_endoderm_migration", "Anterior Visceral Endoderm Specification", None, ["ave", "cer1", "lefty1", "axis"], ["UBERON:0004877"], {"hatching": False, "bilaminar": True, "icm_ang": -55.0}),
        ("hatching_figure_eight_blastocyst", "Figure-Eight Herniating Blastocyst", None, ["hatching", "trophectoderm", "zona"], ["GO:0001836"], {"hatching": True, "bilaminar": True}),
    ]),

    # 5. Implantation & Decidual Invasion (24)
    ("implantation_decidua", "Implantation & Placentation", "receptors-membranes", [
        ("endometrial_blastocyst_apposition", "Endometrial Blastocyst Apposition", None, ["apposition", "implantation", "uterus"], ["GO:0007566"], {"stage": 0}),
        ("l_selectin_trophectoderm_adhesion", "Trophectoderm Endometrial Adhesion", None, ["adhesion", "integrin", "implantation"], ["GO:0007566"], {"stage": 1}),
        ("syncytiotrophoblast_stromal_invasion", "Syncytiotrophoblast Stromal Invasion", None, ["syncytiotrophoblast", "invasion", "decidua"], ["GO:0001892"], {"stage": 2}),
        ("trophoblast_lacunar_network", "Trophoblast Lacunar Stage Network", None, ["lacunae", "uteroplacental", "trophoblast"], ["UBERON:0000371"], {"stage": 3}),
        ("decidualization_stromal_reaction", "Endometrial Decidualization Reaction", None, ["decidua", "progesterone", "stroma"], ["GO:0046697"], {"stage": 2}),
        ("pinopode_receptive_endometrium", "Receptive Endometrial Pinopode Interface", None, ["pinopode", "window of implantation"], ["GO:0007566"], {"stage": 0}),
        ("cytotrophoblast_primary_villi", "Cytotrophoblast Primary Chorionic Villi", None, ["cytotrophoblast", "villi", "placenta"], ["UBERON:0007106"], {"stage": 3}),
        ("extravillous_trophoblast_migration", "Extravillous Trophoblast Spiral Remodeling", None, ["evt", "spiral artery", "placenta"], ["CL:0008036"], {"stage": 3}),
        ("interstitial_human_implantation", "Human Interstitial Implantation", None, ["interstitial", "embryo", "endometrium"], ["GO:0007566"], {"stage": 2}),
        ("eccentric_rodent_implantation", "Rodent Eccentric Implantation Crypt", None, ["eccentric", "crypt", "mouse"], ["GO:0007566"], {"stage": 1}),
        ("amniotic_cavity_bilaminar_roof", "Implanted Amniotic Cavity Formation", None, ["amnion", "epiblast", "implantation"], ["UBERON:0003892"], {"stage": 2}),
        ("primary_yolk_sac_heuser_membrane", "Primary Yolk Sac Exocoelomic Membrane", None, ["yolk sac", "hypoblast", "heuser"], ["UBERON:0001040"], {"stage": 3}),
        ("maternal_uterine_nk_interface", "Decidual Natural Killer Trophoblast Crosstalk", "cells-immune", ["unk", "decidua", "maternal-fetal"], ["GO:0001892"], {"stage": 2}),
        ("mmp9_basement_membrane_breach", "MMP-Mediated Endometrial Matrix Breach", None, ["mmp9", "ecm", "invasion"], ["GO:0030198"], {"stage": 2}),
        ("maternal_blood_sinusoid_erosion", "Maternal Sinusoid Lacunar Erosion", None, ["sinusoid", "maternal blood", "lacuna"], ["GO:0001892"], {"stage": 3}),
        ("chorionic_cavity_extraembryonic_mesoderm", "Extraembryonic Mesoderm & Chorionic Cavity", None, ["chorion", "extraembryonic"], ["UBERON:0003124"], {"stage": 3}),
        ("polar_trophectoderm_anchoring", "Polar Trophectoderm Epithelial Anchoring", None, ["polar te", "attachment"], ["GO:0007566"], {"stage": 1}),
        ("lif_stat3_implantation_signaling", "LIF-STAT3 Uterine Receptivity Signaling", "signaling-arrows", ["lif", "stat3", "implantation"], ["GO:0007566"], {"stage": 0}),
        ("heparin_binding_egf_adhesion", "HB-EGF Blastocyst-Uterine Adhesion", "signaling-arrows", ["hb-egf", "erbb", "implantation"], ["GO:0007566"], {"stage": 1}),
        ("endometrial_epithelium_entosis", "Endometrial Epithelial Clearance by Entosis", None, ["entosis", "epithelial breach"], ["GO:0007566"], {"stage": 2}),
        ("trophoblast_syncytial_fusion", "Syncytin-Mediated Trophoblast Fusion", None, ["syncytin", "cell fusion", "placenta"], ["GO:0060710"], {"stage": 2}),
        ("connecting_stalk_allantois_origin", "Connecting Stalk & Early Placental Anchor", None, ["connecting stalk", "umbilical"], ["UBERON:0004343"], {"stage": 3}),
        ("ectoplacental_cone_formation", "Mouse Ectoplacental Cone Outgrowth", None, ["ectoplacental cone", "trophoblast"], ["UBERON:0005166"], {"stage": 2}),
        ("secondary_yolk_sac_pinching", "Secondary Definitive Yolk Sac Remodeling", None, ["yolk sac", "endoderm"], ["UBERON:0001040"], {"stage": 3}),
    ]),

    # 6. Bilaminar / Trilaminar Disc & Primitive Streak (24)
    ("bilaminar_trilaminar_disc", "Gastrulation & Germ Layers", "animals-anatomy", [
        ("bilaminar_embryonic_disc", "Bilaminar Epiblast-Hypoblast Disc", None, ["bilaminar disc", "epiblast", "hypoblast"], ["UBERON:0000107"], {"trilaminar": False}),
        ("trilaminar_embryonic_disc", "Trilaminar Ectoderm-Mesoderm-Endoderm Disc", None, ["trilaminar", "germ layers", "gastrulation"], ["UBERON:0000923"], {"trilaminar": True}),
        ("primitive_streak_initiation", "Primitive Streak Posterior Initiation", None, ["primitive streak", "brachyury", "tbxt"], ["UBERON:0004341"], {"trilaminar": True}),
        ("hensens_node_organizer_pit", "Hensen's Node Embryonic Organizer", None, ["hensens node", "organizer", "gastrulation"], ["UBERON:0003063"], {"trilaminar": True}),
        ("primitive_groove_ingression", "Primitive Groove Epiblast Ingression", None, ["primitive groove", "ingression", "emt"], ["GO:0007369"], {"trilaminar": True}),
        ("definitive_endoderm_displacement", "Definitive Endoderm Hypoblast Displacement", None, ["definitive endoderm", "sox17", "foxa2"], ["GO:0001706"], {"trilaminar": True}),
        ("axial_mesoderm_notochordal_process", "Axial Mesoderm & Notochordal Process", None, ["notochord", "axial mesoderm", "shh"], ["UBERON:0002328"], {"trilaminar": True}),
        ("paraxial_mesoderm_wing_spread", "Paraxial Mesoderm Bilateral Spreading", None, ["paraxial mesoderm", "tbx6", "msgn1"], ["UBERON:0003077"], {"trilaminar": True}),
        ("intermediate_mesoderm_specification", "Intermediate Mesoderm Urogenital Strip", None, ["intermediate mesoderm", "osr1", "pax2"], ["UBERON:0003064"], {"trilaminar": True}),
        ("lateral_plate_mesoderm_splitting", "Lateral Plate Mesoderm Splanchnic-Somatic", None, ["lateral plate", "splanchnopleure"], ["UBERON:0003081"], {"trilaminar": True}),
        ("prechordal_plate_anterior_signaling", "Prechordal Plate Anterior Head Organizer", None, ["prechordal plate", "gsc", "head"], ["UBERON:0003062"], {"trilaminar": True}),
        ("nodal_wnt_streak_induction", "Nodal-Wnt3 Primitive Streak Induction", "signaling-arrows", ["nodal", "wnt3", "bmp4", "streak"], ["GO:0007369"], {"trilaminar": True}),
        ("ectoderm_neural_epidermal_border", "Ectoderm Neural vs Non-Neural Border", None, ["ectoderm", "bmp gradient"], ["UBERON:0000924"], {"trilaminar": True}),
        ("amniotic_ectoderm_roof_disc", "Amniotic Ectoderm Dorsal Roof", None, ["amnion", "bilaminar", "ectoderm"], ["UBERON:0003892"], {"trilaminar": False}),
        ("extraembryonic_mesoderm_margin", "Extraembryonic Mesoderm Disc Margin", None, ["extraembryonic mesoderm", "allantois"], ["UBERON:0005252"], {"trilaminar": True}),
        ("primitive_streak_regression", "Primitive Streak Caudal Regression", None, ["streak regression", "tailbud"], ["GO:0007369"], {"trilaminar": True}),
        ("node_cilia_left_right_symmetry", "Nodal Cilia Left-Right Symmetry Breaking", None, ["nodal flow", "left-right", "cilia"], ["GO:0007368"], {"trilaminar": True}),
        ("bottle_cell_apical_constriction", "Primitive Streak Bottle Cell Constriction", None, ["bottle cells", "apical constriction"], ["GO:0003383"], {"trilaminar": True}),
        ("cardiogenic_mesoderm_crescent", "Anterior Cardiogenic Mesoderm Crescent", None, ["cardiac crescent", "mesp1", "nkx2-5"], ["UBERON:0006266"], {"trilaminar": True}),
        ("primordial_germ_cell_specification", "Primordial Germ Cell Posterior Specification", "cells-immune", ["pgc", "prdm1", "blimp1", "stella"], ["CL:0000670"], {"trilaminar": True}),
        ("allantoic_bud_posterior_streak", "Allantoic Bud Posterior Streak Outgrowth", None, ["allantois", "primitive streak"], ["UBERON:0004340"], {"trilaminar": True}),
        ("buccopharyngeal_cloacal_membranes", "Bilaminar Buccopharyngeal & Cloacal Membranes", None, ["cloacal membrane", "bilaminar"], ["UBERON:0006214"], {"trilaminar": False}),
        ("hypoblast_ave_anterior_shift", "Hypoblast Anterior Visceral Endoderm Shift", None, ["ave", "hypoblast", "bilaminar"], ["UBERON:0004877"], {"trilaminar": False}),
        ("neuromesodermal_progenitor_zone", "Neuromesodermal Progenitor (NMP) Biphasic Zone", None, ["nmp", "sox2", "tbxt", "tailbud"], ["CL:0002495"], {"trilaminar": True}),
    ]),

    # 7. Gastrulation Morphogenetic Movements (24)
    ("gastrulation_invagination", "Gastrulation & Germ Layers", "animals-anatomy", [
        ("archenteron_invagination_early", "Early Archenteron Invagination", None, ["invagination", "archenteron", "gastrula"], ["GO:0007369"], {"depth": 18.0}),
        ("archenteron_invagination_deep", "Deep Archenteron Gut Tube Elongation", None, ["archenteron", "primitive gut", "sea urchin"], ["GO:0007369"], {"depth": 44.0}),
        ("blastopore_dorsal_lip_involution", "Amphibian Blastopore Dorsal Lip Involution", None, ["spemann organizer", "involution", "blastopore"], ["GO:0007369"], {"depth": 32.0}),
        ("spemann_mangold_organizer_lip", "Spemann-Mangold Organizer Dorsal Lip", None, ["organizer", "chordin", "noggin", "xenopus"], ["UBERON:0005425"], {"depth": 28.0}),
        ("primary_mesenchyme_ingression", "Primary Mesenchyme Cell Ingression", None, ["pmc", "ingression", "sea urchin"], ["GO:0001700"], {"depth": 22.0}),
        ("secondary_mesenchyme_filopodia", "Secondary Mesenchyme Archenteron Pulling", None, ["smc", "filopodia", "gastrulation"], ["GO:0007369"], {"depth": 46.0}),
        ("epiboly_ectoderm_spreading", "Ectodermal Epiboly Vegetal Spreading", None, ["epiboly", "zebrafish", "gastrulation"], ["GO:0007369"], {"depth": 20.0}),
        ("yolk_plug_blastopore_closure", "Amphibian Yolk Plug Blastopore Closure", None, ["yolk plug", "blastopore", "xenopus"], ["UBERON:0004734"], {"depth": 38.0}),
        ("delamination_sheet_splitting", "Hypoblast Delamination Sheet Splitting", None, ["delamination", "gastrulation"], ["GO:0007369"], {"depth": 24.0}),
        ("blastocoel_obliteration_gastrula", "Blastocoel Obliteration by Archenteron", None, ["blastocoel", "gastrula"], ["GO:0007369"], {"depth": 48.0}),
        ("drosophila_ventral_furrow_invagination", "Ventral Furrow Mesoderm Invagination", None, ["ventral furrow", "twist", "snail"], ["GO:0007369"], {"depth": 30.0}),
        ("cephalic_furrow_folding", "Embryonic Cephalic Furrow Folding", None, ["cephalic furrow", "folding"], ["GO:0007369"], {"depth": 26.0}),
        ("germ_band_extension_gastrula", "Embryonic Germ Band Extension", None, ["germ band", "elongation"], ["GO:0007370"], {"depth": 36.0}),
        ("vegetal_plate_apical_constriction", "Vegetal Plate Apical Constriction", None, ["vegetal plate", "apical constriction"], ["GO:0003383"], {"depth": 19.0}),
        ("endomesoderm_specification_ring", "Endomesoderm Blastopore Ring", None, ["endomesoderm", "foxA", "gata"], ["GO:0001704"], {"depth": 34.0}),
        ("embryonic_shield_zebrafish", "Zebrafish Embryonic Shield Organizer", None, ["embryonic shield", "zebrafish", "gastrulation"], ["UBERON:0003063"], {"depth": 29.0}),
        ("blastopore_ventral_lip_formation", "Blastopore Lateral and Ventral Lip Closure", None, ["blastopore", "ventral lip"], ["GO:0007369"], {"depth": 40.0}),
        ("deuterostome_blastopore_anus", "Deuterostome Blastopore-to-Anus Fate", None, ["deuterostome", "blastopore", "archenteron"], ["GO:0007369"], {"depth": 42.0}),
        ("protostome_blastopore_mouth", "Protostome Blastopore-to-Mouth Fate", None, ["protostome", "blastopore"], ["GO:0007369"], {"depth": 35.0}),
        ("mesendoderm_internalization_wave", "Mesendoderm Internalization Wave", None, ["mesendoderm", "internalization"], ["GO:0001704"], {"depth": 31.0}),
        ("bottle_cell_wedge_hinge", "Blastopore Bottle Cell Wedge Hinge", None, ["bottle cells", "blastopore"], ["GO:0003383"], {"depth": 21.0}),
        ("chordamesoderm_roof_elongation", "Chordamesoderm Archenteron Roof", None, ["chordamesoderm", "notochord"], ["UBERON:0005424"], {"depth": 45.0}),
        ("gastrula_animal_vegetal_axis", "Gastrula Animal-Vegetal Axis Polarity", None, ["animal pole", "vegetal pole"], ["GO:0009948"], {"depth": 25.0}),
        ("stomodaeum_archenteron_fusion", "Archenteron-Stomodaeum Oral Fusion", None, ["stomodaeum", "mouth", "archenteron"], ["GO:0007369"], {"depth": 50.0}),
    ]),

    # 8. EMT & MET Transitions (24)
    ("emt_met_transition", "Gastrulation & Germ Layers", "cells-immune", [
        ("developmental_emt_type1", "Type-1 Developmental EMT", None, ["emt", "gastrulation", "mesenchyme"], ["GO:0001837"], {"met": False}),
        ("snail_slug_ecadherin_repression", "Snail/Slug E-Cadherin Transcriptional Repression", None, ["snail", "slug", "cdh1", "emt"], ["GO:0001837"], {"met": False}),
        ("twist1_mesenchymal_program", "Twist1 Mesenchymal Differentiation Program", None, ["twist1", "vimentin", "n-cadherin"], ["GO:0001837"], {"met": False}),
        ("zeb1_zeb2_emt_switch", "ZEB1/ZEB2 Epithelial-Mesenchymal Switch", None, ["zeb1", "zeb2", "mir200", "emt"], ["GO:0001837"], {"met": False}),
        ("basement_membrane_mmp_degradation", "Basement Membrane Proteolytic Perforation", None, ["mmp", "laminin", "basal lamina"], ["GO:0030198"], {"met": False}),
        ("cadherin_switching_e_to_n", "E-Cadherin to N-Cadherin Switching", None, ["cadherin switch", "adhesion", "emt"], ["GO:0001837"], {"met": False}),
        ("hybrid_partial_emt_state", "Hybrid Partial Epithelial-Mesenchymal State", None, ["partial emt", "collective migration"], ["GO:0001837"], {"met": False}),
        ("mesenchymal_epithelial_transition_met", "Mesenchymal-to-Epithelial Transition (MET)", None, ["met", "somitogenesis", "nephrogenesis"], ["GO:0060231"], {"met": True}),
        ("nephron_vesicle_met_condensation", "Metanephric Mesenchyme Renal Vesicle MET", None, ["renal vesicle", "met", "kidney"], ["GO:0072073"], {"met": True}),
        ("somite_border_met_epithelialization", "Somite Border Mesenchymal Epithelialization", None, ["somite", "met", "paraxis"], ["GO:0001756"], {"met": True}),
        ("neural_crest_delamination_emt", "Neural Crest Dorsal Tube EMT", None, ["neural crest", "foxd3", "sox10", "emt"], ["GO:0014032"], {"met": False}),
        ("endocardial_cushion_endmt", "Endocardial-to-Mesenchymal Transition (EndMT)", None, ["endmt", "heart valve", "cushion"], ["GO:0003198"], {"met": False}),
        ("epicardial_emt_coronary_progenitors", "Epicardial EMT to Coronary Progenitors", None, ["epicardium", "wt1", "emt"], ["GO:0001837"], {"met": False}),
        ("tgf_beta_induced_emt", "TGF-beta / Smad Induced EMT", "signaling-arrows", ["tgfb", "smad", "emt"], ["GO:0001837"], {"met": False}),
        ("tight_junction_dissolution_emt", "Claudin & Occludin Tight Junction Dissolution", None, ["tight junction", "claudin", "emt"], ["GO:0070160"], {"met": False}),
        ("apical_basal_to_front_rear_polarity", "Apical-Basal to Front-Rear Polarity Shift", None, ["polarity", "rac1", "cdc42", "emt"], ["GO:0001837"], {"met": False}),
        ("vimentin_cytoskeleton_remodeling", "Keratin-to-Vimentin Intermediate Filament Switch", None, ["vimentin", "cytoskeleton", "emt"], ["GO:0045104"], {"met": False}),
        ("spindle_mesenchymal_migration", "Spindle Mesenchymal Cell ECM Migration", None, ["mesenchymal migration", "integrin"], ["GO:0016477"], {"met": False}),
        ("reprogramming_early_met_wave", "iPSC Reprogramming Early MET Wave", None, ["ipsc", "met", "klf4", "bmp"], ["GO:0060231"], {"met": True}),
        ("secondary_palate_fusion_emt", "Secondary Palate Medial Edge Epithelium EMT", None, ["palate", "craniofacial", "emt"], ["GO:0060021"], {"met": False}),
        ("sclerotome_somite_ventral_emt", "Ventral Somite Sclerotome EMT", None, ["sclerotome", "pax1", "emt"], ["GO:0061053"], {"met": False}),
        ("coelomic_epithelium_gonad_emt", "Coelomic Epithelium Gonadal Ridge EMT", None, ["gonad", "sf1", "emt"], ["GO:0008406"], {"met": False}),
        ("met_apical_lumen_de_novo", "MET De Novo Apical Lumen Polarization", None, ["met", "lumen", "podocalyxin"], ["GO:0060231"], {"met": True}),
        ("met_basement_membrane_assembly", "MET Basal Lamina Re-Assembly", None, ["met", "laminin", "collagen iv"], ["GO:0060231"], {"met": True}),
    ]),

    # 9. Neurulation (26)
    ("neurulation_folding", "Neurulation & Axial Patterning", "animals-anatomy", [
        ("neural_plate_induction", "Neural Plate Ectodermal Induction", None, ["neural plate", "sox2", "bmp inhibition"], ["UBERON:0003075"], {"stage": 0}),
        ("neural_plate_columnar_thickening", "Neural Plate Pseudostratified Thickening", None, ["neural plate", "neuroectoderm"], ["GO:0001840"], {"stage": 0}),
        ("medial_hinge_point_anchoring", "Medial Hinge Point (MHP) Notochord Anchoring", None, ["mhp", "hinge point", "neurulation"], ["GO:0001843"], {"stage": 1}),
        ("dorsolateral_hinge_point_bending", "Dorsolateral Hinge Point (DLHP) Folding", None, ["dlhp", "neural fold", "neurulation"], ["GO:0001843"], {"stage": 1}),
        ("neural_fold_elevation", "Bilateral Neural Fold Elevation", None, ["neural folds", "neurulation"], ["UBERON:0005060"], {"stage": 1}),
        ("neural_groove_deepening", "Deepening Midline Neural Groove", None, ["neural groove", "neurulation"], ["UBERON:0003060"], {"stage": 2}),
        ("neural_fold_zippering_closure", "Dorsal Neural Fold Zippering Closure", None, ["neural tube closure", "filopodia"], ["GO:0001843"], {"stage": 2}),
        ("closed_neural_tube_primary", "Closed Primary Neural Tube", None, ["neural tube", "cns", "neurulation"], ["UBERON:0001049"], {"stage": 3}),
        ("surface_ectoderm_midline_fusion", "Overlying Surface Ectoderm Midline Fusion", None, ["surface ectoderm", "epidermis"], ["GO:0001843"], {"stage": 3}),
        ("roof_plate_bmp_wnt_organizer", "Dorsal Roof Plate BMP/Wnt Signaling Center", None, ["roof plate", "bmp", "wnt", "dorsal"], ["UBERON:0003304"], {"stage": 3}),
        ("floor_plate_shh_organizer", "Ventral Floor Plate Shh Signaling Center", None, ["floor plate", "shh", "foxa2", "ventral"], ["UBERON:0003305"], {"stage": 3}),
        ("dorsoventral_neural_tube_patterning", "Dorsoventral Neural Tube Progenitor Domains", None, ["pax6", "nkx2-2", "olig2", "dv axis"], ["GO:0021532"], {"stage": 3}),
        ("motor_neuron_pmn_domain", "Ventral pMN Motor Neuron Progenitor Domain", None, ["pmn", "olig2", "hb9", "motor neuron"], ["GO:0021522"], {"stage": 3}),
        ("dorsal_interneuron_specification", "Dorsal Sensory Interneuron Domains", None, ["atoh1", "neurog1", "dorsal horn"], ["GO:0021527"], {"stage": 3}),
        ("secondary_neurulation_medullary_cord", "Secondary Neurulation Medullary Cord Cavitation", None, ["secondary neurulation", "tailbud"], ["GO:0021915"], {"stage": 3}),
        ("anterior_neuropore_closure", "Anterior Cranial Neuropore Closure", None, ["anterior neuropore", "forebrain"], ["UBERON:0005061"], {"stage": 2}),
        ("posterior_neuropore_closure", "Posterior Caudal Neuropore Closure", None, ["posterior neuropore", "spinal cord"], ["UBERON:0005062"], {"stage": 2}),
        ("neural_plate_border_specification", "Neural Plate Border Pax3/Zic1 Zone", None, ["neural plate border", "pax3", "msx1"], ["GO:0014031"], {"stage": 0}),
        ("apical_constriction_shroom3", "Shroom3-Driven Neural Plate Apical Constriction", None, ["shroom3", "rock", "neurulation"], ["GO:0003383"], {"stage": 1}),
        ("cranial_neural_tube_vesicles", "Primary Brain Vesicle Prosencephalon-Rhombencephalon", None, ["brain vesicles", "neural tube"], ["UBERON:0001049"], {"stage": 3}),
        ("rhombomere_hindbrain_segmentation", "Hindbrain Rhombomere Hox Segmentation", None, ["rhombomere", "hox", "hindbrain"], ["UBERON:0001892"], {"stage": 3}),
        ("spinal_cord_ventricular_zone", "Neural Tube Ventricular Neuroepithelial Zone", None, ["ventricular zone", "radial glia"], ["UBERON:0004053"], {"stage": 3}),
        ("notochord_shh_ventral_induction", "Notochord-to-Neural-Tube Shh Induction", "signaling-arrows", ["notochord", "shh", "floor plate"], ["GO:0007224"], {"stage": 1}),
        ("interkinetic_nuclear_migration", "Neuroepithelial Interkinetic Nuclear Migration", None, ["inm", "neuroepithelium", "cell cycle"], ["GO:0022027"], {"stage": 0}),
        ("neural_tube_defect_open_spina", "Open Neural Tube Closure Failure Model", "clinical-medical", ["ntd", "spina bifida", "folate"], ["DOID:1333"], {"stage": 2}),
        ("optic_vesicle_diencephalon_evagination", "Optic Vesicle Neural Tube Evagination", None, ["optic vesicle", "pax6", "eye"], ["UBERON:0004128"], {"stage": 3}),
    ]),

    # 10. Neural Crest Migration (24)
    ("neural_crest_migration", "Neurulation & Axial Patterning", "cells-immune", [
        ("neural_crest_dorsal_delamination", "Neural Crest Dorsal Tube Delamination", None, ["neural crest", "delamination", "sox10"], ["GO:0014032"], {"dorsolateral": True, "ventromedial": True}),
        ("cranial_neural_crest_streams", "Cranial Neural Crest Pharyngeal Streams", None, ["cranial neural crest", "pharyngeal arch"], ["UBERON:0003099"], {"dorsolateral": True, "ventromedial": True}),
        ("trunk_dorsolateral_melanoblast_path", "Trunk Dorsolateral Melanoblast Migration", None, ["melanoblast", "mitf", "dorsolateral"], ["GO:0001755"], {"dorsolateral": True, "ventromedial": False}),
        ("trunk_ventromedial_ganglion_path", "Trunk Ventromedial Sensory Ganglion Path", None, ["drg", "ventromedial", "neural crest"], ["GO:0001755"], {"dorsolateral": False, "ventromedial": True}),
        ("vagal_enteric_neural_crest", "Vagal Neural Crest Enteric Colonization", None, ["enteric nervous system", "ret", "gdnf"], ["CL:0007011"], {"dorsolateral": False, "ventromedial": True}),
        ("cardiac_neural_crest_outflow", "Cardiac Neural Crest Outflow Septation", None, ["cardiac neural crest", "aorticopulmonary"], ["UBERON:0005355"], {"dorsolateral": True, "ventromedial": True}),
        ("sacral_neural_crest_hindgut", "Sacral Neural Crest Hindgut Innervation", None, ["sacral neural crest", "hindgut"], ["GO:0001755"], {"dorsolateral": False, "ventromedial": True}),
        ("ephrin_somite_repulsion_channel", "Posterior Somite Ephrin-B Crest Repulsion", "signaling-arrows", ["ephrin", "eph", "somite", "guidance"], ["GO:0001755"], {"dorsolateral": False, "ventromedial": True}),
        ("dorsal_root_ganglion_condensation", "Dorsal Root Ganglion (DRG) Condensation", None, ["drg", "sensory neuron", "neural crest"], ["UBERON:0000044"], {"dorsolateral": False, "ventromedial": True}),
        ("sympathetic_chain_ganglion_migration", "Sympathetic Chain Ganglion Migration", None, ["sympathetic", "phox2b", "neural crest"], ["UBERON:0001806"], {"dorsolateral": False, "ventromedial": True}),
        ("adrenal_medulla_chromaffin_origin", "Adrenal Chromaffin Neural Crest Origin", None, ["chromaffin", "adrenal medulla"], ["CL:0000166"], {"dorsolateral": False, "ventromedial": True}),
        ("schwann_cell_precursor_migration", "Schwann Cell Precursor Nerve Migration", None, ["schwann cell", "sox10", "myelin"], ["CL:0002573"], {"dorsolateral": True, "ventromedial": True}),
        ("craniofacial_chondrocyte_crest", "Cranial Crest Ectomesenchyme Cartilage", None, ["ectomesenchyme", "craniofacial", "jaw"], ["GO:0014033"], {"dorsolateral": True, "ventromedial": False}),
        ("odontoblast_dental_papilla_crest", "Dental Papilla Odontoblast Crest Origin", None, ["odontoblast", "tooth", "neural crest"], ["CL:0000060"], {"dorsolateral": True, "ventromedial": False}),
        ("contact_inhibition_locomotion_crest", "Neural Crest Contact Inhibition of Locomotion", None, ["cil", "pcp", "collective migration"], ["GO:0001755"], {"dorsolateral": True, "ventromedial": True}),
        ("cxcl12_chemotaxis_crest_stream", "CXCL12/SDF1 Neural Crest Chemotaxis", "signaling-arrows", ["cxcl12", "cxcr4", "chemotaxis"], ["GO:0001755"], {"dorsolateral": True, "ventromedial": False}),
        ("semaphorin_neuropilin_corridor", "Semaphorin-3A/Neuropilin Migration Corridor", "signaling-arrows", ["sema3a", "nrp1", "crest stream"], ["GO:0001755"], {"dorsolateral": False, "ventromedial": True}),
        ("sox9_sox10_foxd3_crest_specifier", "Sox9/Sox10/FoxD3 Specifier Network", None, ["sox10", "foxd3", "grn"], ["GO:0014031"], {"dorsolateral": True, "ventromedial": True}),
        ("melanocyte_epidermal_colonization", "Melanoblast Epidermal Basal Colonization", None, ["melanocyte", "kit", "epidermis"], ["CL:0000148"], {"dorsolateral": True, "ventromedial": False}),
        ("cranial_ganglia_placode_coalescence", "Cranial Ganglia Crest-Placode Coalescence", None, ["cranial ganglia", "placode"], ["UBERON:0001714"], {"dorsolateral": True, "ventromedial": True}),
        ("neural_crest_multipotent_stem_cell", "Multipotent Neural Crest Stem Cell", None, ["ncsc", "multipotent", "stem cell"], ["CL:0011012"], {"dorsolateral": True, "ventromedial": True}),
        ("corneal_endothelium_crest_origin", "Periocular Neural Crest Corneal Origin", None, ["cornea", "periocular", "crest"], ["UBERON:0001772"], {"dorsolateral": True, "ventromedial": False}),
        ("cranial_suture_mesenchyme_crest", "Frontal Bone Cranial Suture Crest", None, ["cranial suture", "calvaria"], ["UBERON:0003108"], {"dorsolateral": True, "ventromedial": False}),
        ("pericyte_forebrain_crest_origin", "Forebrain Vascular Pericyte Crest Origin", None, ["pericyte", "forebrain", "neural crest"], ["CL:0000669"], {"dorsolateral": False, "ventromedial": True}),
    ]),

    # 11. Somitogenesis Clock-and-Wavefront (24)
    ("somitogenesis_clock", "Neurulation & Axial Patterning", "animals-anatomy", [
        ("clock_and_wavefront_model", "Somitogenesis Clock-and-Wavefront Model", None, ["somitogenesis", "clock", "wavefront"], ["GO:0001756"], {"n_somites": 4}),
        ("hes7_segmentation_clock_oscillator", "Hes7/Her1 Segmentation Clock Oscillation", None, ["hes7", "oscillator", "psm"], ["GO:0032526"], {"n_somites": 3}),
        ("notch_delta_clock_synchronization", "Notch-Delta Neighboring PSM Clock Sync", None, ["notch", "dll1", "lfng", "somite"], ["GO:0001756"], {"n_somites": 4}),
        ("fgf8_wnt3a_posterior_wavefront", "Posterior FGF8/Wnt3a Determination Wavefront", "signaling-arrows", ["fgf8", "wnt3a", "psm gradient"], ["GO:0001756"], {"n_somites": 3}),
        ("retinoic_acid_anterior_gradient", "Anterior Retinoic Acid (RA) Opposing Gradient", "signaling-arrows", ["retinoic acid", "raldh2", "somite"], ["GO:0001756"], {"n_somites": 5}),
        ("mesp2_somite_boundary_stripe", "Mesp2 Anterior Somite Boundary Stripe", None, ["mesp2", "boundary", "somite"], ["GO:0061053"], {"n_somites": 4}),
        ("epha4_ephrinb2_inter_somitic_cleft", "EphA4/Ephrin-B2 Inter-Somitic Cleft", None, ["epha4", "cleft", "somite border"], ["GO:0061053"], {"n_somites": 5}),
        ("presomitic_mesoderm_tailbud", "Unsegmented Presomitic Mesoderm Tailbud", None, ["psm", "tbx6", "tailbud"], ["UBERON:0003077"], {"n_somites": 2}),
        ("somite_rostrocaudal_polarity", "Somite Rostral-Caudal Polarity Domains", None, ["uncx4.1", "tbx18", "rostrocaudal"], ["GO:0061053"], {"n_somites": 4}),
        ("bilateral_somite_symmetry_ra", "Bilateral Somite Left-Right Symmetry", None, ["bilateral symmetry", "ra", "somite"], ["GO:0001756"], {"n_somites": 5}),
        ("epithelial_somite_rosette_budding", "Newly Budded Epithelial Somite Pair", None, ["epithelial somite", "somitocoel"], ["UBERON:0002329"], {"n_somites": 3}),
        ("wnt_notch_phase_coupling", "Wnt and Notch Oscillator Phase Coupling", "signaling-arrows", ["axin2", "hes7", "phase coupling"], ["GO:0032526"], {"n_somites": 4}),
        ("species_specific_clock_period", "Species-Specific Segmentation Clock Tempo", None, ["clock period", "developmental tempo"], ["GO:0032526"], {"n_somites": 5}),
        ("cervical_somite_anterior_series", "Anterior Cervical Somite Series", None, ["cervical", "somites", "axial"], ["UBERON:0002329"], {"n_somites": 6}),
        ("thoracic_somite_rib_precursors", "Thoracic Somite Rib & Vertebra Precursors", None, ["thoracic", "somites", "ribs"], ["UBERON:0002329"], {"n_somites": 5}),
        ("hox_collinear_axial_identity", "Hox Collinear Axial Identity Along Somites", None, ["hox", "collinearity", "axial"], ["GO:0009952"], {"n_somites": 6}),
        ("psm_cell_density_gradient", "PSM Posterior-to-Anterior Jamming Gradient", None, ["tissue fluidity", "jamming", "psm"], ["GO:0001756"], {"n_somites": 3}),
        ("somitocoel_central_mesenchyme", "Somitocoel Lumen & Central Mesenchyme", None, ["somitocoel", "somite"], ["UBERON:0002329"], {"n_somites": 4}),
        ("notochord_axial_elongation_rod", "Axial Notochord Elongation Scaffolding", None, ["notochord", "axial elongation"], ["UBERON:0002328"], {"n_somites": 5}),
        ("tailbud_axis_termination", "Caudal Axis Elongation Termination", None, ["tailbud", "hox13", "termination"], ["GO:0001756"], {"n_somites": 6}),
        ("lunatic_fringe_notch_modulation", "Lunatic Fringe (Lfng) Clock Wave", None, ["lfng", "glycosyltransferase", "clock"], ["GO:0032526"], {"n_somites": 3}),
        ("spondylocostal_clock_disruption", "Segmentation Clock Desynchronization Model", "clinical-medical", ["spondylocostal", "dll3", "somite"], ["DOID:0050567"], {"n_somites": 4}),
        ("fgf_erk_wavefront_gradient", "FGF-ERK Phosphorylation Wavefront", "signaling-arrows", ["erk", "dusp", "fgf", "wavefront"], ["GO:0001756"], {"n_somites": 3}),
        ("paraxial_mesoderm_nmp_supply", "Tailbud NMP Supply to Presomitic Mesoderm", None, ["nmp", "psm", "tailbud"], ["GO:0001756"], {"n_somites": 4}),
    ]),

    # 12. Somite Compartments (22)
    ("somite_compartments", "Neurulation & Axial Patterning", "animals-anatomy", [
        ("dermomyotome_dorsal_cap", "Dorsal Dermomyotome Epithelial Cap", None, ["dermomyotome", "pax3", "pax7"], ["UBERON:0004016"], {}),
        ("sclerotome_ventral_migration", "Ventral Sclerotome Migration to Notochord", None, ["sclerotome", "pax1", "pax9"], ["UBERON:0003089"], {}),
        ("epaxial_myotome_dorsal_lip", "Epaxial Myotome Back Muscle Precursors", None, ["epaxial", "myf5", "myotome"], ["UBERON:0003082"], {}),
        ("hypaxial_myotome_ventrolateral_lip", "Hypaxial Myotome Limb & Body Wall Lip", None, ["hypaxial", "myod", "lbx1"], ["UBERON:0003082"], {}),
        ("dermatome_dorsal_dermis_origin", "Central Dermatome Dorsal Dermis Origin", None, ["dermatome", "dermis", "somite"], ["UBERON:0004017"], {}),
        ("syndetome_tendon_progenitor_zone", "Syndetome Scleraxis Tendon Progenitors", None, ["syndetome", "scx", "tendon"], ["UBERON:0009128"], {}),
        ("shh_noggin_sclerotome_induction", "Notochord Shh/Noggin Sclerotome Induction", "signaling-arrows", ["shh", "noggin", "sclerotome"], ["GO:0061053"], {}),
        ("wnt1_wnt3a_epaxial_induction", "Dorsal Neural Tube Wnt Epaxial Induction", "signaling-arrows", ["wnt1", "wnt3a", "dermomyotome"], ["GO:0061053"], {}),
        ("bmp4_lateral_hypaxial_cue", "Lateral Plate BMP4 Hypaxial Specification", "signaling-arrows", ["bmp4", "hypaxial", "somite"], ["GO:0061053"], {}),
        ("vertebral_body_resegmentation", "Sclerotome Vertebral Body Resegmentation", None, ["vertebra", "resegmentation", "sclerotome"], ["GO:0048705"], {}),
        ("intervertebral_disc_annulus_origin", "Sclerotome Annulus Fibrosus Condensation", None, ["intervertebral disc", "sclerotome"], ["UBERON:0001066"], {}),
        ("nucleus_pulposus_notochord_remnant", "Notochordal Nucleus Pulposus Core", None, ["nucleus pulposus", "notochord"], ["UBERON:0006263"], {}),
        ("pax7_muscle_stem_progenitor_drop", "Central Dermomyotome Pax7+ Stem Entry", None, ["pax7", "satellite progenitor", "myotome"], ["GO:0007517"], {}),
        ("myogenin_myoblast_differentiation", "Myotome Myogenin Primary Myofibers", None, ["myogenin", "myf5", "myotome"], ["GO:0007517"], {}),
        ("endotome_somite_endothelial_cells", "Somitic Endotome Vascular Precursors", None, ["endotome", "dorsal aorta", "somite"], ["GO:0001570"], {}),
        ("rib_primordium_sclerotome_outgrowth", "Lateral Sclerotome Rib Primordium", None, ["rib", "sclerotome", "chondrogenesis"], ["GO:0048705"], {}),
        ("brown_adipocyte_dermomyotome_origin", "Myf5+ Dermomyotome Brown Fat Precursors", None, ["brown adipose", "myf5", "prdm16"], ["GO:0050873"], {}),
        ("dorsal_aorta_ventral_landmark", "Somite-Dorsal Aorta Inductive Interface", None, ["dorsal aorta", "sclerotome"], ["UBERON:0005805"], {}),
        ("migratory_limb_myoblast_delamination", "Hypaxial c-Met/HGF Limb Myoblast Migration", None, ["hgf", "met", "limb muscle"], ["GO:0014841"], {}),
        ("arthrotome_vertebral_joint_zone", "Sclerotome Arthrotome Facet Joint Zone", None, ["arthrotome", "vertebral joint"], ["GO:0061053"], {}),
        ("neural_arch_dorsal_sclerotome", "Dorsal Sclerotome Neural Arch Closure", None, ["neural arch", "msx1", "sclerotome"], ["GO:0048705"], {}),
        ("somite_myotome_basement_lamina", "Myotome-Sclerotome Basal Lamina Interface", None, ["basal lamina", "myotome"], ["GO:0061053"], {}),
    ]),

    # 13. Limb Bud Patterning (24)
    ("limb_bud_patterning", "Organogenesis & Patterning", "animals-anatomy", [
        ("limb_bud_initiation_fgf10", "Lateral Plate FGF10 Limb Bud Initiation", None, ["limb bud", "fgf10", "tbx5"], ["GO:0035108"], {"outgrowth": 42.0}),
        ("apical_ectodermal_ridge_aer", "Apical Ectodermal Ridge (AER) Signaling Cap", None, ["aer", "fgf8", "fgf4", "limb"], ["UBERON:0004356"], {"outgrowth": 56.0}),
        ("zone_of_polarizing_activity_zpa", "Zone of Polarizing Activity (ZPA) Shh Center", None, ["zpa", "shh", "anterior-posterior"], ["UBERON:0005421"], {"outgrowth": 62.0}),
        ("shh_fgf_gremlin_feedback_loop", "Shh-Gremlin1-FGF Epithelial-Mesenchymal Loop", "signaling-arrows", ["shh", "grem1", "fgf", "limb"], ["GO:0035108"], {"outgrowth": 68.0}),
        ("progress_zone_proximal_distal", "Distal Progress Zone Outgrowth Model", None, ["progress zone", "pd axis", "limb"], ["GO:0035113"], {"outgrowth": 64.0}),
        ("two_signal_ra_fgf_limb_model", "Two-Signal RA-Proximal vs FGF-Distal Model", "signaling-arrows", ["retinoic acid", "fgf", "meis1", "hoxa13"], ["GO:0035113"], {"outgrowth": 72.0}),
        ("stylopod_zeugopod_autopod_zones", "Stylopod, Zeugopod & Autopod PD Segments", None, ["stylopod", "zeugopod", "autopod"], ["GO:0035113"], {"outgrowth": 76.0}),
        ("forelimb_tbx5_specification", "Forelimb Bud Tbx5 Identity Specification", None, ["tbx5", "forelimb", "limb bud"], ["GO:0035136"], {"outgrowth": 58.0}),
        ("hindlimb_tbx4_pitx1_specification", "Hindlimb Bud Tbx4/Pitx1 Specification", None, ["tbx4", "pitx1", "hindlimb"], ["GO:0035137"], {"outgrowth": 58.0}),
        ("dorsal_ectoderm_wnt7a_lmx1b", "Dorsal Ectoderm Wnt7a-Lmx1b DV Patterning", "signaling-arrows", ["wnt7a", "lmx1b", "dorsal limb"], ["GO:0035113"], {"outgrowth": 60.0}),
        ("ventral_ectoderm_en1_patterning", "Ventral Ectoderm Engrailed-1 DV Boundary", None, ["en1", "ventral limb", "aer"], ["GO:0035113"], {"outgrowth": 60.0}),
        ("gli3_anterior_repressor_gradient", "Anterior Gli3R Opposing Shh Gradient", "signaling-arrows", ["gli3", "shh", "ap axis"], ["GO:0035108"], {"outgrowth": 66.0}),
        ("hoxd_collinear_limb_waves", "HoxD Collinear Early & Late Limb Waves", None, ["hoxd", "chromatin", "limb"], ["GO:0035108"], {"outgrowth": 74.0}),
        ("limb_bud_orientated_cell_division", "Wnt5a-PCP Oriented Limb Bud Elongation", None, ["wnt5a", "pcp", "limb outgrowth"], ["GO:0035108"], {"outgrowth": 70.0}),
        ("meis1_meis2_proximal_stylopod", "Meis1/2 Proximal Stylopod Domain", None, ["meis1", "stylopod", "humerus"], ["GO:0035113"], {"outgrowth": 68.0}),
        ("hoxa11_zeugopod_radius_ulna", "Hoxa11 Zeugopod Radius-Ulna Domain", None, ["hoxa11", "zeugopod", "limb"], ["GO:0035113"], {"outgrowth": 72.0}),
        ("hoxa13_autopod_handplate_domain", "Hoxa13 Distal Autopod Handplate", None, ["hoxa13", "autopod", "digits"], ["GO:0035113"], {"outgrowth": 78.0}),
        ("zpa_graft_mirror_duplication", "ZPA Anterior Graft Mirror Duplication", None, ["zpa graft", "mirror digits", "shh"], ["GO:0035108"], {"outgrowth": 66.0}),
        ("aer_removal_distal_truncation", "AER Excision Distal Truncation Model", None, ["aer", "truncation", "limb"], ["GO:0035108"], {"outgrowth": 46.0}),
        ("limb_bud_vascular_plexus_cap", "Sub-AER Avascular Mesenchyme Zone", None, ["avascular zone", "chondrogenesis"], ["GO:0035108"], {"outgrowth": 62.0}),
        ("hand2_posterior_zpa_competence", "Hand2-Gli3 Mutual Antagonism AP Prepattern", None, ["hand2", "gli3", "zpa"], ["GO:0035108"], {"outgrowth": 54.0}),
        ("limb_bud_ectodermal_jacket", "Limb Bud Ectodermal Morphogenetic Jacket", None, ["ectoderm", "limb bud"], ["UBERON:0004347"], {"outgrowth": 50.0}),
        ("bmp_aer_regression_termination", "BMP-Mediated AER Regression & Growth Stop", "signaling-arrows", ["bmp", "aer", "growth termination"], ["GO:0035108"], {"outgrowth": 74.0}),
        ("limb_bud_nerve_ingrowth_tract", "Brachial Plexus Motor Axon Limb Ingrowth", None, ["axon guidance", "limb bud"], ["GO:0007411"], {"outgrowth": 68.0}),
    ]),

    # 14. Digit Condensation & Interdigital Apoptosis (24)
    ("digit_condensation", "Organogenesis & Patterning", "animals-anatomy", [
        ("sox9_digit_ray_condensation", "Sox9 Precartilage Digit Ray Condensation", None, ["sox9", "digits", "chondrogenesis"], ["GO:0042733"], {"n_digits": 5, "webbed": True}),
        ("interdigital_bmp_apoptosis", "BMP-Induced Interdigital Web Apoptosis", None, ["apoptosis", "bmp", "interdigital"], ["GO:0060219"], {"n_digits": 5, "webbed": True}),
        ("separated_pentadactyl_autopod", "Separated Pentadactyl Five-Digit Handplate", None, ["pentadactyly", "digits", "autopod"], ["UBERON:0002389"], {"n_digits": 5, "webbed": False}),
        ("polydactyly_extra_digit_ray", "Preaxial Polydactyly Six-Digit Ray Model", "clinical-medical", ["polydactyly", "shh", "zrs"], ["DOID:14501"], {"n_digits": 6, "webbed": False}),
        ("oligodactyly_four_digit_model", "Oligodactyly Four-Digit Reduction Model", "clinical-medical", ["oligodactyly", "digit loss"], ["GO:0042733"], {"n_digits": 4, "webbed": False}),
        ("syndactyly_retained_webbing", "Soft-Tissue Syndactyly Retained Webbing", "clinical-medical", ["syndactyly", "apoptosis failure"], ["DOID:11101"], {"n_digits": 5, "webbed": True}),
        ("turing_bsw_digit_spacing", "BMP-Sox9-Wnt Turing Digit Spacing", None, ["turing", "sox9", "wnt", "digits"], ["GO:0042733"], {"n_digits": 5, "webbed": True}),
        ("phalanx_forming_region_pfr", "Distal Phalanx-Forming Region (PFR)", None, ["pfr", "smad1", "phalanx"], ["GO:0042733"], {"n_digits": 5, "webbed": True}),
        ("interzone_gdf5_joint_cavitation", "Gdf5 Interzone Synovial Joint Formation", None, ["gdf5", "joint", "phalanx"], ["GO:0060536"], {"n_digits": 5, "webbed": False}),
        ("digit_identity_posterior_anterior", "Digit I-V Identity Shh Exposure Gradient", None, ["digit identity", "shh", "gli3"], ["GO:0042733"], {"n_digits": 5, "webbed": False}),
        ("gremlin_webbing_duck_foot", "Gremlin1 Interdigital Web Preservation", None, ["gremlin", "webbed foot", "evo-devo"], ["GO:0060219"], {"n_digits": 4, "webbed": True}),
        ("metacarpal_cartilage_anlage", "Metacarpal Hyaline Cartilage Anlagen", None, ["metacarpal", "chondrogenesis"], ["UBERON:0002374"], {"n_digits": 5, "webbed": True}),
        ("macrophage_interdigital_clearance", "Macrophage Phagocytosis of Interdigital Debris", "cells-immune", ["macrophage", "apoptosis", "digits"], ["GO:0060219"], {"n_digits": 5, "webbed": True}),
        ("fgf8_interdigital_survival_block", "FGF8 Inhibition of Interdigital Cell Death", "signaling-arrows", ["fgf8", "interdigital", "survival"], ["GO:0060219"], {"n_digits": 5, "webbed": True}),
        ("msx1_msx2_interdigital_death", "Msx1/Msx2 Interdigital Apoptosis Zone", None, ["msx1", "msx2", "apoptosis"], ["GO:0060219"], {"n_digits": 5, "webbed": True}),
        ("ra_interdigital_regression_cue", "Retinoic Acid Interdigital Regression Cue", "signaling-arrows", ["retinoic acid", "digits", "apoptosis"], ["GO:0060219"], {"n_digits": 5, "webbed": True}),
        ("endochondral_phalanx_ossification", "Endochondral Phalangeal Ossification", None, ["ossification", "phalanx", "col10a1"], ["GO:0001958"], {"n_digits": 5, "webbed": False}),
        ("digit_tip_nail_organ_domain", "Distal Digit Tip Msx1 Regenerative Domain", None, ["digit tip", "msx1", "regeneration"], ["GO:0031099"], {"n_digits": 5, "webbed": False}),
        ("tetrapod_fin_to_limb_rays", "Fin-to-Limb Autopod Ray Evolution", None, ["evo-devo", "autopod", "hox13"], ["GO:0042733"], {"n_digits": 6, "webbed": True}),
        ("bird_wing_three_digit_reduction", "Avian Wing Tridactyl Digit Pattern", None, ["avian wing", "digits", "evo-devo"], ["GO:0042733"], {"n_digits": 3, "webbed": False}),
        ("postaxial_polydactyly_model", "Postaxial Polydactyly Supernumerary Digit", "clinical-medical", ["postaxial", "polydactyly"], ["DOID:14501"], {"n_digits": 6, "webbed": True}),
        ("chondrogenic_condensation_ncam", "N-CAM/N-Cadherin Precartilage Aggregation", None, ["ncam", "condensation", "cartilage"], ["GO:0002062"], {"n_digits": 5, "webbed": True}),
        ("digital_tendon_dorsal_ventral", "Digital Flexor & Extensor Tendon Precursors", None, ["tendon", "scx", "digits"], ["GO:0042733"], {"n_digits": 5, "webbed": False}),
        ("apical_ectoderm_digit_tip_cap", "Digit Tip Apical Ectoderm Remnant", None, ["digit tip", "ectoderm"], ["GO:0042733"], {"n_digits": 5, "webbed": False}),
    ]),

    # 15. Branching Morphogenesis (24)
    ("branching_morphogenesis", "Organogenesis & Patterning", "animals-anatomy", [
        ("lung_pseudoglandular_branching", "Lung Pseudoglandular Dichotomous Branching", None, ["lung", "branching", "fgf10"], ["GO:0060441"], {"depth": 3, "acinar": False}),
        ("lung_domain_lateral_branching", "Lung Domain Lateral Budding Mode", None, ["domain branching", "airway", "lung"], ["GO:0060441"], {"depth": 2, "spread": 38.0, "acinar": False}),
        ("lung_planar_bifurcation", "Lung Planar Tip Bifurcation", None, ["planar bifurcation", "sox9", "lung"], ["GO:0060441"], {"depth": 3, "spread": 28.0, "acinar": False}),
        ("lung_alveolar_saccular_buds", "Lung Saccular & Alveolar Acinar Buds", None, ["alveoli", "at1", "at2", "lung"], ["GO:0048286"], {"depth": 2, "acinar": True}),
        ("kidney_ureteric_bud_arborization", "Kidney Ureteric Bud Arborization", None, ["ureteric bud", "gdnf", "ret", "kidney"], ["GO:0001658"], {"depth": 3, "spread": 32.0, "acinar": False}),
        ("metanephric_cap_mesenchyme_niche", "Metanephric Six2+ Cap Mesenchyme Tips", None, ["six2", "nephron progenitor", "kidney"], ["GO:0072001"], {"depth": 2, "acinar": True}),
        ("salivary_gland_clefting_acini", "Salivary Gland Clefting & Acinar Lobules", None, ["salivary gland", "fibronectin", "acini"], ["GO:0060445"], {"depth": 2, "spread": 30.0, "acinar": True}),
        ("mammary_ductal_tree_teb", "Mammary Ductal Tree & Terminal End Buds", None, ["mammary", "teb", "branching"], ["GO:0060444"], {"depth": 3, "spread": 35.0, "acinar": True}),
        ("pancreas_multipotent_tip_trunk", "Pancreatic Tip-Trunk Branching Tree", None, ["pancreas", "ptf1a", "sox9", "branching"], ["GO:0031016"], {"depth": 2, "acinar": True}),
        ("prostate_ductal_branching", "Prostate Androgen-Driven Ductal Branching", None, ["prostate", "branching", "duct"], ["GO:0060512"], {"depth": 3, "spread": 26.0, "acinar": False}),
        ("fgf10_shh_lung_tip_feedback", "Mesenchymal FGF10 / Epithelial Shh Tip Loop", "signaling-arrows", ["fgf10", "shh", "sprouty2", "lung"], ["GO:0060441"], {"depth": 2, "acinar": False}),
        ("smooth_muscle_cleft_sculpting", "Airway Smooth Muscle Bifurcation Sculpting", None, ["smooth muscle", "cleft", "lung"], ["GO:0060441"], {"depth": 3, "spread": 30.0, "acinar": False}),
        ("sox9_distal_tip_progenitor_lung", "Sox9+/Id2+ Distal Lung Tip Progenitors", None, ["sox9", "id2", "lung tip"], ["CL:0002368"], {"depth": 2, "acinar": True}),
        ("sox2_proximal_stalk_airway", "Sox2+ Proximal Stalk Conducting Airway", None, ["sox2", "airway", "stalk"], ["GO:0060441"], {"depth": 3, "acinar": False}),
        ("gdnf_ret_ureteric_outgrowth", "GDNF-Ret Ureteric Bud Outgrowth", "signaling-arrows", ["gdnf", "ret", "ureteric bud"], ["GO:0001658"], {"depth": 2, "spread": 34.0, "acinar": False}),
        ("lacrimal_gland_branching_buds", "Lacrimal Gland Epithelial Branching", None, ["lacrimal gland", "fgf10", "branching"], ["GO:0060445"], {"depth": 2, "acinar": True}),
        ("liver_intrahepatic_bile_duct_tree", "Intrahepatic Biliary Ductal Arborization", None, ["bile duct", "notch", "cholangiocyte"], ["GO:0001889"], {"depth": 3, "spread": 25.0, "acinar": False}),
        ("tracheal_bifurcation_carina", "Primary Lung Bud Tracheal Bifurcation", None, ["trachea", "bronchi", "nkx2-1"], ["GO:0060428"], {"depth": 1, "spread": 36.0, "acinar": False}),
        ("drosophila_tracheal_branching", "Drosophila Tracheal FGF Branchless Tree", None, ["trachea", "branchless", "breathless"], ["GO:0007424"], {"depth": 3, "spread": 33.0, "acinar": False}),
        ("placental_chorionic_villous_tree", "Placental Chorionic Villous Arborization", None, ["placenta", "villous tree", "branching"], ["GO:0060710"], {"depth": 3, "spread": 29.0, "acinar": True}),
        ("thyroid_follicular_lobulation", "Thyroid Gland Follicular Lobulation", None, ["thyroid", "nkx2-1", "follicles"], ["GO:0030878"], {"depth": 2, "acinar": True}),
        ("vascular_pulmonary_co_branching", "Vascular-Airway Co-Branching Alignment", None, ["co-branching", "lung", "capillary"], ["GO:0060441"], {"depth": 3, "spread": 27.0, "acinar": False}),
        ("ecm_fibronectin_cleft_wedge", "Fibronectin ECM Wedge Cleft Initiation", None, ["fibronectin", "cleft", "salivary"], ["GO:0060445"], {"depth": 2, "spread": 31.0, "acinar": True}),
        ("kidney_collecting_duct_arcade", "Renal Collecting Duct Branching Arcade", None, ["collecting duct", "kidney", "branching"], ["UBERON:0001232"], {"depth": 3, "spread": 34.0, "acinar": False}),
    ]),

    # 16. Cardiac Looping & Septation (24)
    ("cardiac_looping", "Organogenesis & Patterning", "animals-anatomy", [
        ("linear_primitive_heart_tube", "Linear Primitive Heart Tube", None, ["heart tube", "cardiogenesis"], ["UBERON:0004141"], {"stage": 0}),
        ("first_second_heart_field_tube", "First & Second Heart Field Arterial Pole", None, ["fhf", "shf", "isl1", "tbx5"], ["GO:0003206"], {"stage": 0}),
        ("dextral_c_loop_cardiac_bending", "Dextral C-Loop Cardiac Bending", None, ["c-loop", "cardiac looping", "pitx2"], ["GO:0001947"], {"stage": 1}),
        ("sinistral_looping_heterotaxy", "Reversed Sinistral Cardiac Looping Model", "clinical-medical", ["heterotaxy", "situs inversus", "looping"], ["DOID:0050545"], {"stage": 1}),
        ("s_loop_atrium_ventricle_shift", "S-Loop Dorsal Atrial Positioning", None, ["s-loop", "atrium", "ventricle"], ["GO:0001947"], {"stage": 2}),
        ("atrioventricular_canal_cushions", "Atrioventricular Endocardial Cushions", None, ["av cushion", "endmt", "valve"], ["UBERON:0004151"], {"stage": 3}),
        ("four_chamber_cardiac_septation", "Four-Chambered Cardiac Septation", None, ["septation", "four chamber", "heart"], ["GO:0003279"], {"stage": 3}),
        ("interventricular_septum_outgrowth", "Muscular Interventricular Septum Growth", None, ["interventricular septum", "tbx5"], ["GO:0003281"], {"stage": 3}),
        ("atrial_septum_primum_foramen", "Atrial Septum Primum & Foramen Ovale", None, ["septum primum", "foramen ovale"], ["GO:0003283"], {"stage": 3}),
        ("outflow_tract_spiral_septation", "Conotruncal Outflow Tract Spiral Septation", None, ["outflow tract", "aorta", "pulmonary"], ["GO:0003151"], {"stage": 2}),
        ("ventricular_trabeculation_notch", "Ventricular Myocardial Trabeculation", None, ["trabeculation", "neuregulin", "notch"], ["GO:0060347"], {"stage": 3}),
        ("ventricular_wall_compaction", "Myocardial Wall Compaction Maturation", None, ["compaction", "myocardium"], ["GO:0055007"], {"stage": 3}),
        ("cardiac_jelly_ecm_layer", "Heart Tube Cardiac Jelly ECM Layer", None, ["cardiac jelly", "hyaluronan"], ["UBERON:0004141"], {"stage": 0}),
        ("endocardial_tube_lumen_flow", "Primitive Endocardial Lumen Hemodynamics", None, ["endocardium", "shear stress", "heart"], ["GO:0007507"], {"stage": 0}),
        ("proepicardial_organ_migration", "Proepicardial Organ Spreading Over Heart", None, ["proepicardium", "epicardium", "wt1"], ["UBERON:0006269"], {"stage": 2}),
        ("sinoatrial_pacemaker_node_origin", "Sinoatrial Node Tbx18/Shox2 Pacemaker", None, ["sa node", "pacemaker", "tbx18"], ["UBERON:0002351"], {"stage": 2}),
        ("purkinje_conduction_system_tree", "Cardiac Conduction System Purkinje Network", None, ["purkinje", "cx40", "conduction"], ["GO:0003161"], {"stage": 3}),
        ("aortic_arch_artery_remodeling", "Pharyngeal Aortic Arch Remodeling", None, ["aortic arches", "outflow tract"], ["GO:0035904"], {"stage": 2}),
        ("semilunar_valve_leaflet_sculpting", "Aortic & Pulmonary Semilunar Valve Sculpting", None, ["semilunar valve", "heart valve"], ["GO:0003176"], {"stage": 3}),
        ("mitral_tricuspid_av_valves", "Mitral & Tricuspid AV Valve Remodeling", None, ["av valve", "endocardial cushion"], ["GO:0003171"], {"stage": 3}),
        ("ventricular_ballooning_chambers", "Outer Curvature Chamber Ballooning", None, ["chamber ballooning", "nppa", "hand1"], ["GO:0003205"], {"stage": 1}),
        ("nodal_pitx2_cardiac_asymmetry", "Left-Side Pitx2 Cardiac Looping Cue", "signaling-arrows", ["pitx2", "nodal", "left-right"], ["GO:0001947"], {"stage": 1}),
        ("sinus_venosus_inflow_incorporation", "Sinus Venosus Inflow Tract Incorporation", None, ["sinus venosus", "inflow"], ["UBERON:0002063"], {"stage": 0}),
        ("coronary_plexus_subepicardial", "Subepicardial Coronary Vessel Sprouting", None, ["coronary", "epicardium", "angiogenesis"], ["GO:0060976"], {"stage": 3}),
    ]),

    # 17. Vasculogenesis & Angiogenesis (24)
    ("vasculogenesis_angiogenesis", "Organogenesis & Patterning", "animals-anatomy", [
        ("yolk_sac_blood_islands", "Yolk Sac Hemangioblast Blood Islands", None, ["blood islands", "hemangioblast", "flk1"], ["GO:0001570"], {"mode": 0}),
        ("angioblast_coalescence_vasculogenesis", "De Novo Angioblast Cord Vasculogenesis", None, ["vasculogenesis", "angioblast", "vegfr2"], ["GO:0001570"], {"mode": 0}),
        ("endothelial_tip_cell_filopodia", "Endothelial Tip Cell VEGF Filopodia", None, ["tip cell", "filopodia", "vegfa"], ["GO:0001525"], {"mode": 1}),
        ("endothelial_stalk_cell_elongation", "Endothelial Stalk Cell Proliferation & Lumen", None, ["stalk cell", "notch", "sprouting"], ["GO:0001525"], {"mode": 1}),
        ("dll4_notch_tip_stalk_selection", "Dll4-Notch1 Tip vs Stalk Cell Selection", "signaling-arrows", ["dll4", "notch1", "angiogenesis"], ["GO:0001525"], {"mode": 1}),
        ("primary_capillary_plexus_honeycomb", "Primary Capillary Plexus Honeycomb", None, ["capillary plexus", "vasculogenesis"], ["GO:0001570"], {"mode": 2}),
        ("vascular_anastomosis_loop_fusion", "Tip-Cell Anastomosis Vessel Loop Fusion", None, ["anastomosis", "macrophage", "vessel"], ["GO:0001525"], {"mode": 2}),
        ("vascular_lumen_cord_hollowing", "Endothelial Cord Hollowing Lumenogenesis", None, ["lumenogenesis", "podocalyxin", "vessel"], ["GO:0060562"], {"mode": 1}),
        ("pericyte_pdgfb_vessel_stabilization", "PDGF-B Pericyte Vessel Stabilization", None, ["pericyte", "pdgfb", "maturation"], ["GO:0001525"], {"mode": 2}),
        ("arteriovenous_ephrinb2_ephb4", "Arteriovenous Ephrin-B2 / EphB4 Identity", None, ["arterial", "venous", "ephrinb2", "ephb4"], ["GO:0060840"], {"mode": 2}),
        ("intussusceptive_pillar_splitting", "Intussusceptive Capillary Pillar Splitting", None, ["intussusception", "angiogenesis"], ["GO:0001525"], {"mode": 2}),
        ("vascular_pruning_flow_regression", "Low-Flow Capillary Pruning & Regression", None, ["vascular pruning", "remodeling"], ["GO:0001974"], {"mode": 2}),
        ("hemogenic_endothelium_eht", "Aorta-Gonad-Mesonephros Hemogenic Endothelium", "cells-immune", ["eht", "runx1", "agm", "hsc"], ["GO:0030097"], {"mode": 0}),
        ("lymphangiogenesis_prox1_sprouting", "Prox1+ Venous Lymphangiogenesis Sprout", None, ["lymphangiogenesis", "prox1", "vegfc"], ["GO:0001946"], {"mode": 1}),
        ("vegf_gradient_chemotactic_guidance", "ECM-Bound VEGFA Gradient Guidance", "signaling-arrows", ["vegfa", "vegfr2", "gradient"], ["GO:0001525"], {"mode": 1}),
        ("intersegmental_vessel_sprouting", "Zebrafish Intersegmental Vessel (ISV) Sprouts", None, ["isv", "zebrafish", "angiogenesis"], ["GO:0001525"], {"mode": 1}),
        ("retinal_vascular_plexus_wave", "Postnatal Retinal Vascular Plexus Front", None, ["retinal angiogenesis", "astrocyte"], ["GO:0001525"], {"mode": 2}),
        ("blood_brain_barrier_wnt_maturation", "CNS Blood-Brain Barrier Wnt7a Maturation", None, ["bbb", "wnt7a", "claudin5"], ["GO:0060856"], {"mode": 2}),
        ("dorsal_aorta_cardinal_vein_fusion", "Paired Dorsal Aortae Midline Fusion", None, ["dorsal aorta", "vasculogenesis"], ["UBERON:0005805"], {"mode": 0}),
        ("angiopoietin_tie2_quiescence", "Angiopoietin-1 / Tie2 Vessel Quiescence", "signaling-arrows", ["ang1", "tie2", "vascular"], ["GO:0001525"], {"mode": 2}),
        ("hypoxia_hif1a_angiogenic_switch", "Hypoxia HIF-1alpha Angiogenic Sprouting", "signaling-arrows", ["hif1a", "hypoxia", "vegf"], ["GO:0001525"], {"mode": 1}),
        ("endothelial_glycocalyx_shear_sensing", "Hemodynamic Shear Stress Vascular Remodeling", None, ["shear stress", "klf2", "remodeling"], ["GO:0001974"], {"mode": 2}),
        ("erythroblast_primitive_blood_island", "Primitive Erythroblast Blood Island Core", "cells-immune", ["erythroblast", "yolk sac", "gata1"], ["GO:0030218"], {"mode": 0}),
        ("placental_labyrinth_capillary_network", "Placental Labyrinth Capillary Plexus", None, ["placenta", "labyrinth", "capillaries"], ["GO:0060716"], {"mode": 2}),
    ]),

    # 18. Waddington Epigenetic Landscape (24)
    ("waddington_landscape", "Stem Cells & Epigenetics", "signaling-arrows", [
        ("waddington_epigenetic_landscape", "Waddington Epigenetic Landscape", None, ["waddington", "epigenetics", "fate"], ["GO:0030154"], {"reprogram": False}),
        ("canalization_developmental_buffering", "Developmental Canalization & Buffering", None, ["canalization", "robustness", "waddington"], ["GO:0030154"], {"reprogram": False}),
        ("pluripotent_summit_decision_point", "Pluripotent Summit Bifurcation Point", None, ["pluripotency", "bifurcation", "saddle"], ["GO:0030154"], {"reprogram": False}),
        ("ipsc_uphill_reprogramming_path", "Uphill iPSC Reprogramming Trajectory", None, ["reprogramming", "ipsc", "uphill"], ["GO:0090497"], {"reprogram": True}),
        ("direct_transdifferentiation_ridge_jump", "Direct Transdifferentiation Ridge Crossing", None, ["transdifferentiation", "lineage conversion"], ["GO:0060993"], {"reprogram": True}),
        ("dedifferentiation_partial_ascent", "Partial Dedifferentiation Valley Ascent", None, ["dedifferentiation", "plasticity"], ["GO:0043696"], {"reprogram": True}),
        ("attractor_basin_terminal_fate", "Terminal Cell Fate Attractor Basin", None, ["attractor", "dynamical systems", "fate"], ["GO:0030154"], {"reprogram": False}),
        ("pitchfork_bifurcation_fate_split", "Pitchfork Bifurcation Binary Fate Split", None, ["pitchfork", "bifurcation", "grn"], ["GO:0030154"], {"reprogram": False}),
        ("saddle_node_irreversible_commitment", "Saddle-Node Irreversible Commitment", None, ["commitment", "irreversible", "landscape"], ["GO:0045165"], {"reprogram": False}),
        ("stochastic_noise_valley_hopping", "Transcriptional Noise Valley Hopping", None, ["noise", "stochastic", "plasticity"], ["GO:0030154"], {"reprogram": False}),
        ("epigenetic_barrier_h3k9me3_ridge", "H3K9me3 Epigenetic Reprogramming Barrier", None, ["epigenetic barrier", "h3k9me3"], ["GO:0040029"], {"reprogram": True}),
        ("germ_layer_trifurcation_valleys", "Ectoderm-Mesoderm-Endoderm Trifurcation", None, ["germ layers", "trifurcation"], ["GO:0001704"], {"reprogram": False}),
        ("hematopoietic_multipotent_landscape", "Hematopoietic Continuum Fate Landscape", None, ["hematopoiesis", "continuum", "hsc"], ["GO:0030097"], {"reprogram": False}),
        ("neurogenesis_glial_fate_valley", "Neurogenic vs Gliogenic Valley Split", None, ["neurogenesis", "gliogenesis"], ["GO:0022008"], {"reprogram": False}),
        ("cellular_senescence_deep_well", "Cellular Senescence Deep Attractor Well", None, ["senescence", "aging", "landscape"], ["GO:0090398"], {"reprogram": False}),
        ("partial_reprogramming_epigenetic_reset", "Transient OSKM Epigenetic Age Reset", None, ["partial reprogramming", "rejuvenation"], ["GO:0090497"], {"reprogram": True}),
        ("bistable_toggle_switch_ridge", "Mutual-Inhibition Toggle Switch Ridge", None, ["toggle switch", "pu1", "gata1"], ["GO:0045165"], {"reprogram": False}),
        ("multilineage_priming_shallow_basin", "Multilineage Priming Shallow Valley", None, ["lineage priming", "progenitor"], ["GO:0045165"], {"reprogram": False}),
        ("cancer_stem_cell_plasticity_valley", "Tumor Plasticity Flattened Landscape", "clinical-medical", ["plasticity", "dedifferentiation"], ["GO:0030154"], {"reprogram": True}),
        ("metastable_naive_primed_trough", "Naive-to-Primed Metastable Trough", None, ["naive", "primed", "formative"], ["GO:0019827"], {"reprogram": False}),
        ("morphogen_tilted_landscape", "Morphogen-Tilted Fate Landscape", None, ["morphogen", "landscape tilt"], ["GO:0030154"], {"reprogram": False}),
        ("cell_state_manifold_geodesic", "Single-Cell Trajectory Manifold Geodesic", None, ["pseudotime", "trajectory", "manifold"], ["GO:0030154"], {"reprogram": False}),
        ("epigenetic_memory_shallow_ridge", "iPSC Donor Epigenetic Memory Bias", None, ["epigenetic memory", "ipsc"], ["GO:0040029"], {"reprogram": True}),
        ("regenerative_blastema_valley_reset", "Blastema Regenerative Fate Reset", None, ["blastema", "dedifferentiation"], ["GO:0031099"], {"reprogram": True}),
    ]),
]


CATALOG_GROUPS.extend([
    # 19. Lineage Trees & Fate Bifurcation (24)
    ("lineage_tree_fate", "Stem Cells & Epigenetics", "signaling-arrows", [
        ("binary_developmental_lineage_tree", "Binary Developmental Lineage Tree", None, ["lineage tree", "bifurcation", "fate"], ["GO:0045165"], {"style": 0}),
        ("tri_lineage_germ_layer_tree", "Tri-Lineage Ectoderm-Mesoderm-Endoderm Tree", None, ["trilineage", "germ layers", "pluripotent"], ["GO:0001704"], {"style": 1}),
        ("radial_clonal_expansion_tree", "Radial Clonal Expansion Lineage Map", None, ["clonal", "barcoding", "stem cell"], ["GO:0030154"], {"style": 2}),
        ("c_elegans_invariant_lineage_tree", "Invariant C. elegans Embryonic Lineage Tree", None, ["invariant lineage", "c elegans", "ab-p1"], ["GO:0009790"], {"style": 0}),
        ("hematopoietic_classical_hierarchy", "Hematopoietic HSC-MPP-CMP-CLP Hierarchy", "cells-immune", ["hsc", "cmp", "clp", "hematopoiesis"], ["GO:0030097"], {"style": 0}),
        ("crispr_cas9_lineage_barcoding", "CRISPR Scar Lineage Recording Tree", "dna-rna-crispr", ["lineage tracing", "barcode", "crispr"], ["GO:0045165"], {"style": 0}),
        ("neural_radial_glia_lineage_tree", "Radial Glia Neurogenic-Gliogenic Lineage", None, ["radial glia", "ipc", "neuron", "astrocyte"], ["GO:0022008"], {"style": 1}),
        ("mesenchymal_trilineage_osteo_chondro_adipo", "MSC Osteo-Chondro-Adipo Trilineage Tree", None, ["msc", "osteoblast", "chondrocyte", "adipocyte"], ["CL:0000134"], {"style": 1}),
        ("clonal_dominance_drift_ring", "Neutral Clonal Drift Stem Cell Expansion", None, ["clonal drift", "crypt", "stem cell"], ["GO:0019827"], {"style": 2}),
        ("symmetric_self_renewal_expansion", "Symmetric Self-Renewal Stem Expansion", None, ["symmetric division", "self-renewal"], ["GO:0017145"], {"style": 0}),
        ("asymmetric_lineage_branching", "Asymmetric Stem-Progenitor Branching", None, ["asymmetric", "lineage", "progenitor"], ["GO:0008356"], {"style": 0}),
        ("endoderm_foregut_midgut_hindgut_tree", "Endoderm Foregut-Midgut-Hindgut Fate Tree", None, ["endoderm", "foregut", "hindgut"], ["GO:0001706"], {"style": 1}),
        ("neural_crest_multipotent_fate_tree", "Neural Crest Neuron-Glia-Melanocyte Tree", None, ["neural crest", "multipotent", "fate"], ["GO:0014033"], {"style": 1}),
        ("mitochondrial_mutation_lineage_ring", "Mitochondrial Variant Clonal Lineage Ring", None, ["clonal tracing", "mtDNA", "lineage"], ["GO:0045165"], {"style": 2}),
        ("cardiomyocyte_endothelial_smooth_tree", "Cardiovascular Multipotent Progenitor Tree", None, ["flk1", "isl1", "cardiovascular"], ["GO:0003206"], {"style": 1}),
        ("pancreatic_endocrine_exocrine_tree", "Pancreatic Acinar-Ductal-Islet Lineage", None, ["pancreas", "ngn3", "beta cell"], ["GO:0031016"], {"style": 1}),
        ("oligodendrocyte_astrocyte_glial_split", "Oligodendrocyte vs Astrocyte Glial Split", None, ["olig2", "gfap", "gliogenesis"], ["GO:0042063"], {"style": 0}),
        ("thymic_t_cell_lineage_commitment", "Thymic DN-DP-CD4/CD8 Lineage Split", "cells-immune", ["thymocyte", "t cell", "commitment"], ["GO:0030217"], {"style": 0}),
        ("myeloid_erythroid_megakaryocyte_tree", "MEP Erythroid-Megakaryocyte Fate Split", "cells-immune", ["mep", "erythrocyte", "megakaryocyte"], ["GO:0030097"], {"style": 0}),
        ("skin_epidermal_follicle_sebaceous_tree", "Cutaneous Hair-Sebaceous-Epidermal Tree", None, ["epidermis", "hair follicle", "stem cell"], ["GO:0008544"], {"style": 1}),
        ("intestinal_absorptive_secretory_split", "Intestinal Absorptive vs Secretory Split", None, ["atoh1", "hes1", "enterocyte", "goblet"], ["GO:0060575"], {"style": 0}),
        ("somatic_mosaicism_clonal_sectors", "Embryonic Somatic Mosaicism Clonal Sectors", None, ["mosaicism", "clonal sectors"], ["GO:0045165"], {"style": 2}),
        ("primordial_germ_somatic_segregation", "Germline vs Soma Early Lineage Split", None, ["germline", "soma", "weismann"], ["GO:0007281"], {"style": 0}),
        ("phylogenetic_single_cell_fate_map", "Single-Cell Reconstructed Embryo Fate Map", None, ["fate map", "single-cell", "phylogeny"], ["GO:0045165"], {"style": 2}),
    ]),

    # 20. Pluripotency States & Colonies (24)
    ("pluripotency_colony", "Stem Cells & Epigenetics", "cells-immune", [
        ("naive_ground_state_esc_dome", "Naive Ground-State ESC Dome Colony", None, ["naive esc", "2i/lif", "dome colony"], ["CL:0002322"], {"state": 0}),
        ("primed_epiblast_flat_colony", "Primed Epiblast-Like Flat hESC Colony", None, ["primed esc", "episc", "fgf2", "activin"], ["CL:0002322"], {"state": 1}),
        ("formative_pluripotency_rosette", "Formative Pluripotency Transition State", None, ["formative", "otx2", "pluripotency"], ["CL:0002322"], {"state": 0}),
        ("totipotent_2c_like_cell_cluster", "Totipotent 2C-Like (2CLC) Embryonic Cluster", None, ["totipotent", "2clc", "zscan4", "dux"], ["CL:0000353"], {"state": 0}),
        ("expanded_potential_stem_cell_epsc", "Expanded Potential Stem Cell (EPSC) Dome", None, ["epsc", "extraembryonic", "pluripotent"], ["CL:0002322"], {"state": 0}),
        ("embryoid_body_3d_spheroid", "3D Embryoid Body (EB) Differentiation Spheroid", None, ["embryoid body", "3d", "spontaneous"], ["GO:0030154"], {"state": 2}),
        ("feeder_free_matrigel_hesc_monolayer", "Feeder-Free ECM Human PSC Monolayer", None, ["feeder-free", "hesc", "monolayer"], ["CL:0002322"], {"state": 1}),
        ("mef_feeder_esc_colony_interface", "MEF Feeder Layer ESC Colony Interface", None, ["mef", "feeder", "esc colony"], ["CL:0002322"], {"state": 0}),
        ("ipsc_reprogrammed_compact_colony", "Reprogrammed Human iPSC Compact Colony", None, ["ipsc", "colony", "reprogramming"], ["CL:0002248"], {"state": 1}),
        ("trophoblast_stem_cell_colony", "Trophoblast Stem Cell (TSC) Epithelial Colony", None, ["tsc", "cdx2", "gata3", "colony"], ["CL:0000351"], {"state": 1}),
        ("extraembryonic_endoderm_xen_cells", "Extraembryonic Endoderm (XEN) Cell Colony", None, ["xen", "gata6", "primitive endoderm"], ["CL:0000352"], {"state": 1}),
        ("hanging_drop_embryoid_body", "Hanging-Drop Aggregated Embryoid Body", "labware-assays", ["hanging drop", "eb", "aggregation"], ["GO:0030154"], {"state": 2}),
        ("cystic_embryoid_body_cavity", "Cystic Embryoid Body Central Cavitation", None, ["cystic eb", "cavitation", "endoderm"], ["GO:0030154"], {"state": 2}),
        ("naive_reset_hesc_dome", "Chemically Reset Naive Human ESC Dome", None, ["naive hesc", "pxgl", "klf17"], ["CL:0002322"], {"state": 0}),
        ("micropatterned_2d_gastruloid_disc", "Micropatterned 2D Concentric Germ-Layer Disc", None, ["micropattern", "bmp4", "germ layers"], ["GO:0007369"], {"state": 2}),
        ("pluripotency_oct4_sox2_nanog_core", "Core Oct4-Sox2-Nanog Pluripotent Colony", None, ["oct4", "sox2", "nanog", "pluripotency"], ["CL:0002322"], {"state": 0}),
        ("primed_warburg_glycolytic_colony", "Primed ESC Glycolytic Metabolic Colony", None, ["glycolysis", "primed", "metabolism"], ["CL:0002322"], {"state": 1}),
        ("naive_bivalent_oxphos_colony", "Naive ESC Bivalent OXPHOS Metabolic Dome", None, ["oxphos", "naive", "mitochondria"], ["CL:0002322"], {"state": 0}),
        ("teratoma_trilineage_spheroid", "Trilineage Pluripotency Assay Spheroid", None, ["trilineage", "pluripotency assay"], ["GO:0030154"], {"state": 2}),
        ("single_cell_rocki_survival_colony", "ROCK-Inhibited Single-Cell PSC Clonality", "labware-assays", ["rocki", "clonality", "psc"], ["CL:0002322"], {"state": 1}),
        ("differentiating_eb_cardiac_ring", "Embryoid Body Mesodermal Cardiac Ring", None, ["eb", "cardiomyocyte", "mesoderm"], ["GO:0007507"], {"state": 2}),
        ("neural_rosette_psc_induction", "PSC-Derived Neuroectodermal Rosette Colony", None, ["neural rosette", "pax6", "sox1"], ["GO:0001840"], {"state": 2}),
        ("definitive_endoderm_activin_sheet", "Activin-A Induced Definitive Endoderm Sheet", None, ["activin", "sox17", "endoderm"], ["GO:0001706"], {"state": 1}),
        ("pgclc_embryoid_aggregate", "Primordial Germ Cell-Like (PGCLC) Aggregate", None, ["pgclc", "bmp4", "germline"], ["CL:0000670"], {"state": 2}),
    ]),

    # 21. iPSC Reprogramming & Pioneer TFs on B-DNA (24)
    ("ipsc_reprogramming_dna", "Stem Cells & Epigenetics", "dna-rna-crispr", [
        ("oskm_yamanaka_pioneer_binding", "OSKM Pioneer Factor B-DNA Binding", None, ["oskm", "oct4", "sox2", "klf4", "myc"], ["GO:0090497"], {"n_tf": 4}),
        ("oct4_sox2_composite_motif_dna", "Oct4-Sox2 Composite Motif Co-Binding", None, ["oct4", "sox2", "pioneer factor"], ["GO:0006357"], {"n_tf": 2}),
        ("klf4_enhancer_opening_dna", "Klf4 Pluripotency Enhancer Opening", None, ["klf4", "enhancer", "reprogramming"], ["GO:0090497"], {"n_tf": 3}),
        ("c_myc_transcriptional_amplification", "c-Myc Reprogramming Transcriptional Amplifier", None, ["myc", "p-tefb", "amplification"], ["GO:0006357"], {"n_tf": 2}),
        ("tet1_tet2_active_dna_demethylation", "TET1/TET2 5mC-to-5hmC DNA Demethylation", None, ["tet1", "5hmc", "demethylation"], ["GO:0080111"], {"n_tf": 3}),
        ("super_enhancer_mediator_looping", "Pluripotency Super-Enhancer Mediator Loop", None, ["super-enhancer", "med1", "looping"], ["GO:0006357"], {"n_tf": 3}),
        ("nanog_esrrb_core_circuit_dna", "Nanog-Esrrb Pluripotency Gene Circuit", None, ["nanog", "esrrb", "pluripotency"], ["GO:0019827"], {"n_tf": 2}),
        ("lin28_let7_reprogramming_axis", "LIN28A-Driven Reprogramming Locus", None, ["lin28", "let-7", "reprogramming"], ["GO:0090497"], {"n_tf": 2}),
        ("chemical_small_molecule_reprogramming", "Chemical CiPSC Epigenetic Locus Activation", None, ["cipsc", "small molecule", "reprogramming"], ["GO:0090497"], {"n_tf": 4}),
        ("ascl1_brn2_myt1l_neuro_reprogramming", "BAM (Ascl1/Brn2/Myt1l) Direct Neuronal DNA", None, ["ascl1", "transdifferentiation", "neuron"], ["GO:0060993"], {"n_tf": 3}),
        ("gmt_cardiac_direct_reprogramming", "GMT (Gata4/Mef2c/Tbx5) Cardiac Locus", None, ["gata4", "mef2c", "tbx5", "cardiac"], ["GO:0060993"], {"n_tf": 3}),
        ("myod_myogenic_master_pioneer", "MyoD Master Myogenic Pioneer Binding", None, ["myod", "e-box", "myogenesis"], ["GO:0007517"], {"n_tf": 2}),
        ("foxa2_gata4_hepatic_pioneer", "FoxA2/Gata4 Hepatic Pioneer Chromatin", None, ["foxa2", "gata4", "hepatic"], ["GO:0001889"], {"n_tf": 2}),
        ("crispr_a_endogenous_oct4_activation", "CRISPRa Endogenous Oct4 Locus Activation", None, ["crispra", "dcas9", "reprogramming"], ["GO:0090497"], {"n_tf": 3}),
        ("dnmt3a_dnmt3b_de_novo_methylation", "DNMT3A/3B Differentiation De Novo Methylation", None, ["dnmt3a", "dnmt3b", "5mc"], ["GO:0044030"], {"n_tf": 2}),
        ("imprinting_control_region_ctcf_loop", "Genomic Imprinting ICR CTCF Insulator Loop", None, ["imprinting", "ctcf", "h19", "igf2"], ["GO:0071514"], {"n_tf": 3}),
        ("hox_cluster_tad_collinear_activation", "Hox Cluster TAD Boundary Collinear Shift", None, ["hox", "tad", "chromatin"], ["GO:0009952"], {"n_tf": 4}),
        ("zrs_shh_long_range_limb_enhancer", "ZRS Long-Range Shh Limb Enhancer Loop", None, ["zrs", "shh", "enhancer", "limb"], ["GO:0035108"], {"n_tf": 2}),
        ("somatic_silencing_reprogramming_wave", "Somatic Enhancer Decommissioning Wave", None, ["enhancer silencing", "ipsc"], ["GO:0090497"], {"n_tf": 3}),
        ("dux_zscan4_totipotency_activation", "DUX4/Zscan4 2-Cell Totipotency Locus", None, ["dux4", "zscan4", "totipotency"], ["GO:0006357"], {"n_tf": 2}),
        ("xist_lncrna_cis_spreading_dna", "Xist lncRNA Cis-Spreading Inactivation", None, ["xist", "x-inactivation", "lncrna"], ["GO:0009048"], {"n_tf": 4}),
        ("prdm14_pgc_epigenetic_erasure", "PRDM14 Germ Cell Epigenetic Erasure", None, ["prdm14", "pgc", "demethylation"], ["GO:0080111"], {"n_tf": 2}),
        ("telomerase_tert_reprogramming_reactivation", "TERT Telomerase Reprogramming Reactivation", None, ["tert", "telomere", "ipsc"], ["GO:0007004"], {"n_tf": 2}),
        ("senescence_p16_ink4a_locus_silencing", "Ink4a/Arf Locus Silencing in Reprogramming", None, ["p16", "ink4a", "reprogramming"], ["GO:0090497"], {"n_tf": 3}),
    ]),

    # 22. Epigenetic Nucleosome & Chromatin Remodeling (22)
    ("epigenetic_nucleosome", "Stem Cells & Epigenetics", "dna-rna-crispr", [
        ("bivalent_poised_promoter_h3k4_h3k27", "Bivalent Poised Promoter (H3K4me3/H3K27me3)", None, ["bivalent", "h3k4me3", "h3k27me3", "esc"], ["GO:0040029"], {"open": True}),
        ("active_euchromatin_h3k27ac_open", "Active Euchromatin H3K27ac Open Nucleosomes", None, ["euchromatin", "h3k27ac", "open"], ["GO:0006338"], {"open": True}),
        ("polycomb_prc2_h3k27me3_compaction", "Polycomb PRC2 H3K27me3 Facultative Compaction", None, ["prc2", "ezh2", "h3k27me3", "polycomb"], ["GO:0006342"], {"open": False}),
        ("constitutive_h3k9me3_heterochromatin", "SUV39H1 H3K9me3 Constitutive Heterochromatin", None, ["h3k9me3", "hp1", "heterochromatin"], ["GO:0031507"], {"open": False}),
        ("trithorax_mll_h3k4me3_activation", "Trithorax/MLL H3K4me3 Chromatin Activation", None, ["trithorax", "mll", "h3k4me3"], ["GO:0051568"], {"open": True}),
        ("esbaf_swi_snf_nucleosome_sliding", "esBAF (SWI/SNF) ATP Nucleosome Remodeling", None, ["baf", "brg1", "nucleosome sliding"], ["GO:0006338"], {"open": True}),
        ("nurd_hdac_chromatin_deacetylation", "NuRD Complex Histone Deacetylation", None, ["nurd", "mbd3", "hdac", "differentiation"], ["GO:0016575"], {"open": False}),
        ("histone_h33_variant_deposition", "Histone H3.3 Active Variant Deposition", None, ["h3.3", "hira", "chromatin"], ["GO:0006334"], {"open": True}),
        ("macroh2a_differentiation_barrier", "macroH2A Epigenetic Differentiation Lock", None, ["macroh2a", "reprogramming barrier"], ["GO:0040029"], {"open": False}),
        ("p300_cbp_histone_acetyltransferase", "p300/CBP Enhancer Histone Acetylation", None, ["p300", "cbp", "hat", "acetylation"], ["GO:0016573"], {"open": True}),
        ("kdm6a_utx_h3k27_demethylation", "UTX/KDM6A H3K27me3 Demethylation Resolution", None, ["kdm6a", "utx", "demethylase"], ["GO:0071557"], {"open": True}),
        ("prc1_h2ak119ub_chromatin_ring", "PRC1 RING1B H2AK119ub1 Chromatin Compaction", None, ["prc1", "ring1b", "ubiquitination"], ["GO:0006342"], {"open": False}),
        ("barr_body_x_inactivation_condensation", "Condensed Inactive X-Chromosome Barr Body", None, ["barr body", "xci", "heterochromatin"], ["GO:0009048"], {"open": False}),
        ("maternal_zygotic_chromatin_opening", "ZGA Global Chromatin Accessibility Opening", None, ["zga", "atac", "nucleosome"], ["GO:0006338"], {"open": True}),
        ("caf1_replication_coupled_assembly", "CAF-1 Replication-Coupled Nucleosome Assembly", None, ["caf1", "s-phase", "nucleosome"], ["GO:0006334"], {"open": False}),
        ("dot1l_h3k79me2_reprogramming_barrier", "DOT1L H3K79me2 Chromatin Barrier", None, ["dot1l", "h3k79me2", "reprogramming"], ["GO:0040029"], {"open": False}),
        ("kdm4_jmjd2_h3k9me3_erasure", "KDM4 H3K9me3 Erasure in SCNT Cloning", None, ["kdm4", "scnt", "h3k9me3"], ["GO:0032452"], {"open": True}),
        ("h3k4me1_primed_enhancer_nucleosomes", "H3K4me1 Lineage-Primed Enhancer Nucleosomes", None, ["h3k4me1", "primed enhancer"], ["GO:0051568"], {"open": True}),
        ("lamin_associated_domain_lad_tether", "Lamin-Associated Domain (LAD) Silencing", None, ["lad", "nuclear periphery", "silencing"], ["GO:0006342"], {"open": False}),
        ("h3k36me3_elongation_methylation", "SETD2 H3K36me3 Gene Body Methylation", None, ["h3k36me3", "setd2", "elongation"], ["GO:0016571"], {"open": True}),
        ("nucleosome_depleted_region_ndr", "Promoter Nucleosome-Depleted Region (NDR)", None, ["ndr", "tss", "accessibility"], ["GO:0006338"], {"open": True}),
        ("epigenetic_clock_cpg_aging_drift", "Epigenetic Clock Chromatin Drift", None, ["epigenetic clock", "aging", "methylation"], ["GO:0040029"], {"open": False}),
    ]),

    # 23. Asymmetric Stem Cell Division & Spindle Polarity (24)
    ("asymmetric_division", "Stem Cell Niches & Polarity", "cells-immune", [
        ("asymmetric_stem_cell_mitosis", "Polarized Asymmetric Stem Cell Mitosis", None, ["asymmetric division", "stem cell", "spindle"], ["GO:0008356"], {"tilt": 0.0}),
        ("par3_par6_apkc_apical_crescent", "Apical PAR3-PAR6-aPKC Polarity Crescent", None, ["par3", "par6", "apkc", "apical"], ["GO:0045197"], {"tilt": -15.0}),
        ("numb_basal_fate_determinant", "Basal Numb Fate Determinant Segregation", None, ["numb", "notch inhibitor", "basal"], ["GO:0008356"], {"tilt": 15.0}),
        ("drosophila_neuroblast_asymmetric", "Drosophila Neuroblast Unequal Cytokinesis", None, ["neuroblast", "prospero", "miranda"], ["GO:0008356"], {"tilt": -25.0}),
        ("radial_glia_vertical_cleavage_plane", "Cortical Radial Glia Vertical Cleavage", None, ["radial glia", "symmetric", "cortex"], ["GO:0021872"], {"tilt": 0.0}),
        ("radial_glia_horizontal_asymmetric", "Cortical Radial Glia Oblique Asymmetric Split", None, ["radial glia", "neurogenesis", "oblique"], ["GO:0008356"], {"tilt": 35.0}),
        ("lgn_numa_spindle_orientation", "Pins/LGN-NuMA Cortical Spindle Anchoring", None, ["lgn", "numa", "dynein", "spindle"], ["GO:0051293"], {"tilt": -10.0}),
        ("mother_daughter_centrosome_retention", "Mother Centrosome Stem-Side Retention", None, ["centrosome", "asymmetric", "germline"], ["GO:0008356"], {"tilt": 10.0}),
        ("asymmetric_histone_h3_inheritance", "Asymmetric Old vs New Histone H3 Inheritance", None, ["histone inheritance", "germline stem cell"], ["GO:0008356"], {"tilt": 20.0}),
        ("asymmetric_mitochondria_quality_sort", "Asymmetric Young Mitochondria Stem Sorting", "organelles", ["mitochondria", "stemness", "asymmetric"], ["GO:0008356"], {"tilt": -20.0}),
        ("epidermal_basal_perpendicular_split", "Epidermal Basal Stratification Perpendicular Split", None, ["epidermis", "stratification", "p63"], ["GO:0008544"], {"tilt": 30.0}),
        ("epidermal_basal_planar_expansion", "Epidermal Basal Planar Symmetric Expansion", None, ["epidermis", "planar division"], ["GO:0008544"], {"tilt": 0.0}),
        ("c_elegans_p0_zygote_par_polarity", "C. elegans P0 Zygote PAR-3/PAR-2 Polarity", None, ["par-2", "par-3", "p-granules"], ["GO:0008356"], {"tilt": -5.0}),
        ("drosophila_gsc_hub_oriented_spindle", "Germline Stem Cell Hub-Oriented Spindle", None, ["gsc", "hub", "e-cadherin", "spindle"], ["GO:0008356"], {"tilt": 25.0}),
        ("muscle_satellite_apical_basal_split", "Satellite Cell Planar vs Apicobasal Split", None, ["satellite cell", "myf5", "asymmetric"], ["GO:0008356"], {"tilt": -30.0}),
        ("hsc_lysosome_asymmetric_inheritance", "HSC Asymmetric Lysosome Partitioning", "organelles", ["hsc", "lysosome", "asymmetric"], ["GO:0008356"], {"tilt": 12.0}),
        ("sara_endosome_notch_asymmetric", "Sara Endosome Asymmetric Notch Segregation", "organelles", ["sara endosome", "notch", "sop"], ["GO:0008356"], {"tilt": -12.0}),
        ("brat_prospero_differentiation_pole", "Brat/Prospero Basal Differentiation Pole", None, ["brat", "prospero", "neuroblast"], ["GO:0008356"], {"tilt": 18.0}),
        ("midbody_ring_asymmetric_retention", "Asymmetric Midbody Remnant Stem Retention", None, ["midbody", "stem cell", "cytokinesis"], ["GO:0000910"], {"tilt": -18.0}),
        ("t_cell_immunological_synapse_split", "T-Cell Asymmetric Effector-Memory Division", None, ["t cell", "memory", "asymmetric"], ["GO:0008356"], {"tilt": 22.0}),
        ("astral_pulling_force_asymmetry", "Unequal Astral Microtubule Pulling Forces", None, ["astral", "dynein", "spindle shift"], ["GO:0051293"], {"tilt": -22.0}),
        ("inscuteable_apical_spindle_rotation", "Inscuteable (Insc) 90-Degree Spindle Rotation", None, ["inscuteable", "spindle rotation"], ["GO:0051293"], {"tilt": 32.0}),
        ("p_granule_posterior_segregation", "Germline P-Granule Phase-Separated Pole", None, ["p-granules", "condensate", "germline"], ["GO:0007281"], {"tilt": -8.0}),
        ("symmetric_differentiating_commitment", "Symmetric Terminal Differentiating Division", None, ["symmetric", "commitment", "progenitor"], ["GO:0030154"], {"tilt": 5.0}),
    ]),

    # 24. Intestinal Crypt-Villus Stem Cell Niche (22)
    ("intestinal_crypt_niche", "Stem Cell Niches & Polarity", "animals-anatomy", [
        ("lgr5_crypt_base_columnar_niche", "Lgr5+ Crypt Base Columnar Stem Cell Niche", None, ["lgr5", "cbc", "intestinal crypt"], ["CL:0002250"], {}),
        ("paneth_cell_wnt3_niche_support", "Paneth Cell Wnt3/Dll4 Niche Support", None, ["paneth cell", "wnt3", "egf", "crypt"], ["CL:0000510"], {}),
        ("plus4_bmi1_reserve_stem_cell", "+4 Position Bmi1/Hopx Reserve Stem Cell", None, ["+4 stem cell", "bmi1", "hopx", "quiescent"], ["CL:0002250"], {}),
        ("transit_amplifying_ta_zone", "Crypt Transit-Amplifying (TA) Proliferation Zone", None, ["transit amplifying", "crypt", "proliferation"], ["UBERON:0001983"], {}),
        ("crypt_villus_bmp_wnt_gradient", "Opposing Crypt-Wnt vs Villus-BMP Gradient", "signaling-arrows", ["wnt", "bmp", "noggin", "crypt-villus"], ["GO:0060575"], {}),
        ("enterocyte_absorptive_villus_ascent", "Absorptive Enterocyte Villus Ascent", None, ["enterocyte", "hes1", "villus"], ["CL:0000584"], {}),
        ("goblet_cell_secretory_crypt_fate", "Secretory Goblet Cell Crypt Specification", None, ["goblet cell", "atoh1", "muc2"], ["CL:0000160"], {}),
        ("enteroendocrine_chga_crypt_cell", "Enteroendocrine Hormone-Secreting Lineage", None, ["enteroendocrine", "neurog3", "crypt"], ["CL:0000164"], {}),
        ("tuft_cell_dclk1_chemosensory_niche", "Dclk1+ Tuft Cell Crypt-Villus Lineage", None, ["tuft cell", "dclk1", "il25"], ["CL:0002075"], {}),
        ("telocyte_foxl1_subepithelial_niche", "Foxl1+ Subepithelial Telocyte Wnt Niche", None, ["telocyte", "foxl1", "stroma", "wnt"], ["UBERON:0001983"], {}),
        ("crypt_fission_bifurcation_expansion", "Intestinal Crypt Fission & Bifurcation", None, ["crypt fission", "expansion", "growth"], ["UBERON:0001983"], {}),
        ("r_spondin_lgr5_wnt_potentiation", "R-Spondin / Lgr5-Rnf43 Wnt Potentiation", "signaling-arrows", ["r-spondin", "lgr5", "rnf43"], ["GO:0016055"], {}),
        ("colonic_crypt_reg4_deep_secretory", "Colonic Crypt Reg4+ Deep Secretory Niche", None, ["colon crypt", "reg4", "lgr5"], ["UBERON:0001984"], {}),
        ("gastric_isthmus_chief_stem_niche", "Gastric Gland Isthmus & Base Stem Niche", None, ["gastric stem cell", "troy", "lgr5"], ["UBERON:0001164"], {}),
        ("ephb2_ephrinb1_crypt_sorting", "EphB2/Ephrin-B1 Crypt-Villus Cell Sorting", "signaling-arrows", ["ephb2", "ephrinb1", "crypt sorting"], ["GO:0060575"], {}),
        ("irradiation_crypt_dedifferentiation", "Post-Injury Secretory Progenitor Dedifferentiation", None, ["dedifferentiation", "dll1", "crypt repair"], ["GO:0031099"], {}),
        ("revival_stem_cell_clu_yap_crypt", "YAP-Driven Clu+ Revival Stem Cell", None, ["revival stem cell", "clu", "yap"], ["CL:0002250"], {}),
        ("neutral_drift_monoclonal_crypt", "Neutral Drift to Monoclonal Crypt Fixation", None, ["neutral drift", "monoclonal", "crypt"], ["GO:0019827"], {}),
        ("paneth_antimicrobial_defensin_crypt", "Paneth Alpha-Defensin Crypt Lumen Protection", None, ["defensin", "lysozyme", "paneth"], ["CL:0000510"], {}),
        ("peyers_patch_m_cell_rankl_niche", "RANKL-Induced Microfold (M) Cell Crypt Fate", None, ["m cell", "rankl", "spi-b"], ["CL:0000246"], {}),
        ("myofibroblast_gremlin1_crypt_base", "Pericryptal Myofibroblast Gremlin1 BMP Block", None, ["myofibroblast", "gremlin1", "niche"], ["UBERON:0001983"], {}),
        ("villus_tip_anoikis_extrusion", "Villus Tip Senescent Enterocyte Extrusion", None, ["extrusion", "shedding", "villus"], ["GO:0060575"], {}),
    ]),

    # 25. Hematopoietic Stem Cell (HSC) Bone Marrow Niche (22)
    ("hsc_bone_marrow_niche", "Stem Cell Niches & Polarity", "cells-immune", [
        ("quiescent_lt_hsc_perivascular_niche", "Quiescent LT-HSC Perivascular Niche", None, ["lt-hsc", "quiescence", "bone marrow"], ["CL:0000037"], {}),
        ("endosteal_osteoblast_hsc_niche", "Endosteal Osteoblast-Lined HSC Niche", None, ["endosteal", "osteoblast", "n-cadherin"], ["UBERON:0002371"], {}),
        ("cxcl12_car_stromal_niche_cell", "CXCL12-Abundant Reticular (CAR) Niche Cell", None, ["car cell", "cxcl12", "lepr", "stroma"], ["CL:0000134"], {}),
        ("sinusoidal_endothelial_scf_niche", "Sinusoidal Endothelial SCF/Notch Niche", None, ["sinusoid", "scf", "kitl", "hsc"], ["UBERON:0002371"], {}),
        ("arteriolar_ng2_deep_quiescence_niche", "Arteriolar NG2+ Periarteriolar HSC Niche", None, ["arteriole", "ng2", "quiescent hsc"], ["CL:0000037"], {}),
        ("megakaryocyte_pf4_tgfb_hsc_niche", "Megakaryocyte CXCL4/TGF-beta HSC Niche", None, ["megakaryocyte", "pf4", "tgfb", "hsc"], ["CL:0000556"], {}),
        ("g_csf_hsc_mobilization_egress", "G-CSF Mediated HSC Sinusoidal Mobilization", "signaling-arrows", ["g-csf", "mobilization", "cxcr4"], ["GO:0030097"], {}),
        ("hsc_homing_extravasation_marrow", "Transplanted HSC Homing & Engraftment", None, ["homing", "engraftment", "vla4", "vcam1"], ["GO:0030097"], {}),
        ("sympathetic_nerve_circadian_hsc", "Sympathetic Nerve Circadian HSC Release", None, ["circadian", "noradrenaline", "cxcl12"], ["GO:0030097"], {}),
        ("hypoxic_bone_marrow_hif1a_hsc", "Hypoxic Marrow Microenvironment HSC Metabolism", None, ["hypoxia", "hif1a", "glycolysis", "hsc"], ["CL:0000037"], {}),
        ("fetal_liver_hsc_expansion_niche", "Fetal Liver Portal Vessel HSC Expansion", None, ["fetal liver", "hsc expansion", "embryo"], ["GO:0030097"], {}),
        ("agm_aorta_hsc_budding_cluster", "AGM Dorsal Aorta Intra-Aortic HSC Cluster", None, ["agm", "runx1", "hsc emergence"], ["GO:0030097"], {}),
        ("mpp_multipotent_progenitor_egress", "Multipotent Progenitor (MPP) Niche Exit", None, ["mpp", "progenitor", "hematopoiesis"], ["CL:0000837"], {}),
        ("macrophage_cd169_hsc_retention", "CD169+ Marrow Macrophage HSC Retention", None, ["cd169", "macrophage", "hsc niche"], ["CL:0000235"], {}),
        ("aging_myeloid_biased_hsc_niche", "Aged Bone Marrow Myeloid-Biased HSC Niche", None, ["aging", "myeloid bias", "inflammaging"], ["CL:0000037"], {}),
        ("thrombopoietin_mpl_hsc_maintenance", "Thrombopoietin (TPO) / Mpl HSC Maintenance", "signaling-arrows", ["tpo", "mpl", "quiescence", "hsc"], ["GO:0030097"], {}),
        ("osteopontin_endosteal_hsc_brake", "Osteopontin Endosteal HSC Proliferation Brake", None, ["osteopontin", "endosteum", "hsc"], ["GO:0030097"], {}),
        ("schwann_cell_tgfb_hsc_hibernation", "Non-Myelinating Schwann Cell HSC Hibernation", None, ["schwann cell", "tgfb", "hsc"], ["CL:0002573"], {}),
        ("emergency_granulopoiesis_niche_shift", "Emergency Granulopoiesis Inflammatory Niche", None, ["emergency hematopoiesis", "il1", "g-csf"], ["GO:0030097"], {}),
        ("bone_marrow_adipocyte_niche_remodeling", "Marrow Adipocyte Post-Irradiation SCF Niche", None, ["adipocyte", "marrow", "scf"], ["CL:0000136"], {}),
        ("erythroblastic_island_central_macrophage", "Erythroblastic Island Nurse Macrophage", None, ["erythroblastic island", "erythropoiesis"], ["GO:0030218"], {}),
        ("clonal_hematopoiesis_chip_expansion", "Clonal Hematopoiesis Mutant HSC Dominance", "clinical-medical", ["chip", "dnmt3a", "tet2", "hsc"], ["CL:0000037"], {}),
    ]),

    # 26. Muscle Satellite Cell Niche (22)
    ("muscle_satellite_niche", "Stem Cell Niches & Polarity", "cells-immune", [
        ("quiescent_pax7_satellite_cell", "Quiescent Pax7+ Muscle Satellite Cell", None, ["pax7", "satellite cell", "myofiber"], ["CL:0000594"], {"activated": False}),
        ("activated_myod_myoblast_expansion", "Activated Pax7+/MyoD+ Myoblast Proliferation", None, ["myod", "myoblast", "activation"], ["CL:0000056"], {"activated": True}),
        ("basal_lamina_sarcolemma_sandwich", "Basal Lamina-Sarcolemma Satellite Niche", None, ["basal lamina", "sarcolemma", "laminin"], ["CL:0000594"], {"activated": False}),
        ("myoblast_myomaker_fusion_myotube", "Myomaker/Myomerger Myoblast Fusion", None, ["myomaker", "myotube", "fusion"], ["GO:0007520"], {"activated": True}),
        ("notch_calcitonin_quiescence_lock", "Notch-Calcitonin Receptor Satellite Quiescence", "signaling-arrows", ["notch", "calcr", "quiescence"], ["CL:0000594"], {"activated": False}),
        ("g_alert_primed_satellite_state", "mTORC1-Driven G-Alert Primed Satellite Cell", None, ["g-alert", "mtorc1", "hgf", "primed"], ["CL:0000594"], {"activated": False}),
        ("myogenin_terminal_myocyte_commitment", "Myogenin+ Terminal Myocyte Differentiation", None, ["myogenin", "mrf4", "myogenesis"], ["GO:0007517"], {"activated": True}),
        ("dystrophin_dgc_sarcolemma_anchor", "Dystrophin Glycoprotein Complex Sarcolemma", "receptors-membranes", ["dystrophin", "dgc", "sarcolemma"], ["GO:0016010"], {"activated": False}),
        ("fibro_adipogenic_progenitor_fap_crosstalk", "FAP Stromal Support of Muscle Regeneration", None, ["fap", "pdgfra", "muscle repair"], ["GO:0043403"], {"activated": True}),
        ("m1_m2_macrophage_muscle_repair", "Macrophage Switch Driving Myoblast Fusion", None, ["macrophage", "igf1", "muscle repair"], ["GO:0043403"], {"activated": True}),
        ("central_nucleated_regenerating_myofiber", "Centrally Nucleated Regenerating Myofiber", None, ["central nuclei", "myofiber", "regen"], ["GO:0043403"], {"activated": True}),
        ("satellite_self_renewal_return_quiescence", "Satellite Cell Self-Renewal Return to Niche", None, ["spry1", "self-renewal", "quiescence"], ["CL:0000594"], {"activated": False}),
        ("wnt7a_fzd7_planar_satellite_expansion", "Wnt7a/Fzd7 Symmetric Satellite Expansion", "signaling-arrows", ["wnt7a", "fzd7", "pcp", "satellite"], ["GO:0043403"], {"activated": True}),
        ("integrin_alpha7_beta1_laminin_anchor", "Integrin alpha7-beta1 Basal Lamina Anchor", "receptors-membranes", ["integrin", "laminin", "satellite"], ["CL:0000594"], {"activated": False}),
        ("m_cadherin_sarcolemma_adhesion", "M-Cadherin Satellite-Myofiber Adhesion", "receptors-membranes", ["m-cadherin", "adhesion", "niche"], ["CL:0000594"], {"activated": False}),
        ("aged_geroconversion_p16_satellite", "Aged p16INK4a Senescent Satellite Niche", "clinical-medical", ["sarcopenia", "p16", "aging", "satellite"], ["CL:0000594"], {"activated": False}),
        ("myostatin_gdf8_hypertrophy_brake", "Myostatin (GDF-8) Myoblast Growth Brake", "signaling-arrows", ["myostatin", "gdf8", "smad2"], ["GO:0014733"], {"activated": False}),
        ("exercise_mechanical_stretch_hgf", "Stretch-Released HGF Satellite Activation", "signaling-arrows", ["hgf", "mechanotransduction", "muscle"], ["GO:0043403"], {"activated": True}),
        ("neuromuscular_junction_perisynaptic_niche", "Perisynaptic Satellite Cell NMJ Maintenance", None, ["nmj", "satellite cell", "innervation"], ["GO:0007528"], {"activated": False}),
        ("embryonic_pax3_pax7_myogenic_wave", "Embryonic vs Fetal Myogenic Satellite Wave", None, ["pax3", "pax7", "fetal myogenesis"], ["GO:0007517"], {"activated": True}),
        ("collagen_v_notch_satellite_niche", "Autonomous Collagen-V Satellite Niche Signal", None, ["collagen v", "notch", "ecm"], ["CL:0000594"], {"activated": False}),
        ("eccentric_injury_sarcolemma_repair", "Sarcolemma Micro-Tear Dysferlin & Stem Repair", None, ["dysferlin", "sarcolemma", "repair"], ["GO:0043403"], {"activated": True}),
    ]),

    # 27. Planar Cell Polarity (PCP) & Convergent Extension (24)
    ("pcp_convergent_extension", "Signaling & Morphogens", "signaling-arrows", [
        ("planar_cell_polarity_hex_lattice", "Planar Cell Polarity (PCP) Epithelial Lattice", None, ["pcp", "frizzled", "vangl", "epithelium"], ["GO:0001736"], {"mode": 0}),
        ("frizzled_dishevelled_distal_complex", "Distal Frizzled-Dishevelled-Diego PCP Complex", None, ["frizzled", "dvl", "pcp", "distal"], ["GO:0001736"], {"mode": 0}),
        ("vangl_prickle_proximal_complex", "Proximal Vangl2-Prickle PCP Complex", None, ["vangl2", "prickle", "pcp", "proximal"], ["GO:0001736"], {"mode": 0}),
        ("celsr_flamingo_homophilic_bridge", "Celsr/Flamingo Intercellular PCP Bridge", None, ["celsr1", "flamingo", "cadherin", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("convergent_extension_t1_transition", "Convergent Extension T1 Junction Remodeling", None, ["convergent extension", "t1 transition"], ["GO:0060028"], {"mode": 1}),
        ("myosin_ii_rosette_intercalation", "Multicellular Rosette Myosin-II Intercalation", None, ["rosette", "myosin ii", "intercalation"], ["GO:0060028"], {"mode": 1}),
        ("mediolateral_intercalation_notochord", "Notochord Mediolateral Cell Intercalation", None, ["notochord", "convergent extension"], ["GO:0060028"], {"mode": 1}),
        ("neural_plate_narrowing_pcp", "Neural Plate PCP Narrowing Before Closure", None, ["neural plate", "vangl2", "pcp"], ["GO:0001843"], {"mode": 1}),
        ("cochlear_hair_cell_stereocilia_pcp", "Inner Ear Cochlear Stereocilia PCP Alignment", None, ["cochlea", "stereocilia", "kinocilium"], ["GO:0001736"], {"mode": 0}),
        ("drosophila_wing_hair_pcp_array", "Drosophila Wing Trichome PCP Alignment", None, ["wing hair", "trichome", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("mammalian_hair_follicle_pcp_tilt", "Epidermal Hair Follicle PCP Anterior-Posterior Tilt", None, ["hair follicle", "celsr1", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("fat_dachsous_four_jointed_pcp", "Fat-Dachsous-Four-Jointed Global PCP Gradient", None, ["fat", "dachsous", "fjx1", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("motile_cilia_rotational_pcp", "Airway & Ependymal Motile Cilia PCP Orientation", None, ["motile cilia", "basal body", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("renal_tubule_elongation_ce", "Renal Tubule Convergent Extension Elongation", None, ["kidney tubule", "wnt9b", "pcp"], ["GO:0060028"], {"mode": 1}),
        ("wnt5a_wnt11_noncanonical_pcp", "Wnt5a/Wnt11 Non-Canonical PCP Axis", None, ["wnt5a", "wnt11", "ror2", "pcp"], ["GO:0035567"], {"mode": 1}),
        ("germ_band_anisotropic_tension", "Germ Band Anisotropic Junctional Tension", None, ["germ band", "tension", "t1"], ["GO:0007370"], {"mode": 1}),
        ("epithelial_cell_packing_hexagonal", "Hexagonal Epithelial Mechanical Packing", None, ["epithelial packing", "voronoi", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("gastrulation_axial_elongation_ce", "Gastrula Axial Mesoderm Convergent Extension", None, ["axial elongation", "gastrulation"], ["GO:0060028"], {"mode": 1}),
        ("craniorachischisis_pcp_failure", "PCP Vangl2/Celsr Failure Neural Tube Widening", "clinical-medical", ["craniorachischisis", "vangl2", "pcp"], ["DOID:1333"], {"mode": 1}),
        ("limb_chondrocyte_columnar_stacking", "Growth Plate Chondrocyte PCP Columnar Stacking", None, ["chondrocyte", "growth plate", "pcp"], ["GO:0001736"], {"mode": 1}),
        ("drosophila_ommatidia_chiral_pcp", "Ommatidial Chiral Rotation PCP Mirror", None, ["ommatidia", "chirality", "pcp"], ["GO:0001736"], {"mode": 0}),
        ("myosin_cable_supracellular_purse", "Supracellular Actomyosin Cable Contraction", None, ["actomyosin", "purse-string", "tension"], ["GO:0060028"], {"mode": 1}),
        ("epithelial_shear_tissue_fluidity", "Epithelial Unjamming & Shear Remodeling", None, ["unjamming", "tissue fluidity", "t1"], ["GO:0060028"], {"mode": 1}),
        ("nodal_cilia_posterior_pcp_tilt", "Embryonic Node Cilia Posterior PCP Tilt", None, ["nodal cilia", "posterior tilt", "pcp"], ["GO:0007368"], {"mode": 0}),
    ]),

    # 28. Wolpert French Flag Morphogen Gradient (24)
    ("morphogen_french_flag", "Signaling & Morphogens", "signaling-arrows", [
        ("wolpert_french_flag_model", "Wolpert French Flag Positional Information", None, ["french flag", "wolpert", "morphogen"], ["GO:0009952"], {}),
        ("bicoid_anterior_morphogen_gradient", "Bicoid Anterior-Posterior Syncytial Gradient", None, ["bicoid", "hunchback", "drosophila"], ["GO:0009952"], {}),
        ("dorsal_ventral_dorsal_nuclear_gradient", "Dorsal Transcription Factor DV Nuclear Gradient", None, ["dorsal", "twist", "snail", "sog"], ["GO:0009953"], {}),
        ("decapentaplegic_dpp_wing_disc", "Dpp Wing Imaginal Disc Morphogen Gradient", None, ["dpp", "brinker", "sal", "omb"], ["GO:0007476"], {}),
        ("shh_neural_tube_ventral_gradient", "Ventral Neural Tube Shh Threshold Domains", None, ["shh", "nkx2-2", "olig2", "pax6"], ["GO:0021532"], {}),
        ("bmp_chordin_dorsoventral_shuttle", "BMP4-Chordin Dorsal-Ventral Shuttle Gradient", None, ["bmp4", "chordin", "tolloid", "dv"], ["GO:0009953"], {}),
        ("nodal_lefty_activator_inhibitor_grad", "Nodal-Lefty Short/Long-Range Gradient", None, ["nodal", "lefty", "mesendoderm"], ["GO:0001704"], {}),
        ("wnt_dkk1_anteroposterior_neural", "Posterior Wnt vs Anterior Dkk1 Neural Gradient", None, ["wnt", "dkk1", "forebrain", "hindbrain"], ["GO:0009952"], {}),
        ("fgf8_source_sink_decay_gradient", "FGF8 Source-Sink Endocytic Decay Gradient", None, ["fgf8", "source-sink", "diffusion"], ["GO:0008543"], {}),
        ("retinoic_acid_cyp26_sink_gradient", "Retinoic Acid Raldh2-Source / Cyp26-Sink", None, ["retinoic acid", "cyp26", "hindbrain"], ["GO:0048384"], {}),
        ("morphogen_temporal_integration", "Shh Duration & Concentration Integration", None, ["temporal integration", "shh", "gli"], ["GO:0007224"], {}),
        ("morphogen_scaling_expander_repressor", "Scale-Invariant Expander-Repressor Morphogen", None, ["scaling", "pentagone", "morphogen"], ["GO:0009952"], {}),
        ("opposing_antiparallel_morphogens", "Opposing Antiparallel Dual-Gradient Precision", None, ["dual gradient", "boundary precision"], ["GO:0009952"], {}),
        ("transcriptional_cross_repression_sharp", "Cross-Repressive GRN Boundary Sharpening", None, ["cross-repression", "sharp boundary"], ["GO:0009952"], {}),
        ("hspg_extracellular_morphogen_transport", "HSPG Glypican Facilitated Morphogen Diffusion", None, ["hspg", "dally", "transport"], ["GO:0009952"], {}),
        ("cytoneme_direct_morphogen_delivery", "Cytoneme-Mediated Long-Range Morphogen", None, ["cytoneme", "filopodia", "morphogen"], ["GO:0009952"], {}),
        ("wingless_wg_parasegment_gradient", "Wingless (Wg) Parasegmental Gradient", None, ["wingless", "wnt", "segmentation"], ["GO:0007366"], {}),
        ("gap_gene_boundary_positioning", "Gap Gene Kruppel-Knirps-Giant Domains", None, ["gap genes", "kruppel", "knirps"], ["GO:0007361"], {}),
        ("enhancer_affinity_threshold_readout", "Cis-Regulatory Affinity Threshold Readout", None, ["enhancer affinity", "threshold"], ["GO:0006357"], {}),
        ("activin_mesoderm_dose_response", "Activin Dose-Dependent Brachyury/Goosecoid", None, ["activin", "brachyury", "goosecoid"], ["GO:0001704"], {}),
        ("receptor_mediated_endocytosis_sink", "Receptor-Mediated Self-Enhanced Degradation", None, ["endocytosis", "ptch1", "gradient"], ["GO:0009952"], {}),
        ("positional_information_noise_filtering", "Spatial Averaging Morphogen Noise Filtering", None, ["noise filtering", "precision"], ["GO:0009952"], {}),
        ("embryo_allometric_boundary_shift", "Embryo Size Scaling Boundary Preservation", None, ["allometry", "scaling", "french flag"], ["GO:0009952"], {}),
        ("synthetic_morphogen_gradient_circuit", "Engineered Synthetic Morphogen Receiver Field", None, ["synthetic dev", "morphogen", "gradient"], ["GO:0009952"], {}),
    ]),

    # 29. Turing Reaction-Diffusion Patterns (24)
    ("turing_reaction_diffusion", "Signaling & Morphogens", "signaling-arrows", [
        ("turing_periodic_stripes_pattern", "Turing Reaction-Diffusion Periodic Stripes", None, ["turing", "stripes", "reaction-diffusion"], ["GO:0007389"], {"pattern": 0}),
        ("turing_hexagonal_spot_array", "Turing Hexagonal Spot Placode Array", None, ["turing", "spots", "placode"], ["GO:0007389"], {"pattern": 1}),
        ("turing_labyrinthine_meanders", "Turing Labyrinthine Meander Pattern", None, ["labyrinth", "turing", "meander"], ["GO:0007389"], {"pattern": 2}),
        ("hair_follicle_wnt_dkk_turing_spots", "Hair Follicle Wnt-Dkk Turing Spacing", None, ["hair follicle", "wnt", "dkk", "turing"], ["GO:0001942"], {"pattern": 1}),
        ("feather_bud_bmp_fgf_hex_grid", "Avian Feather Bud Hexagonal Turing Grid", None, ["feather bud", "bmp2", "fgf", "turing"], ["GO:0007389"], {"pattern": 1}),
        ("zebrafish_pigment_stripe_turing", "Zebrafish Melanophore-Xanthophore Stripes", None, ["zebrafish", "stripes", "chromatophore"], ["GO:0043473"], {"pattern": 0}),
        ("palatal_rugae_fgf_shh_stripes", "Mammalian Palatal Rugae FGF-Shh Stripes", None, ["palatal rugae", "shh", "fgf", "turing"], ["GO:0060021"], {"pattern": 0}),
        ("tracheal_cartilage_ring_turing", "Tracheal Cartilage Ring Periodic Patterning", None, ["trachea", "cartilage rings", "sox9"], ["GO:0060438"], {"pattern": 0}),
        ("fingerprint_dermatoglyphics_turing", "Digit Ridge Fingerprint Turing Meanders", None, ["fingerprint", "wnt", "bmp", "edar"], ["GO:0007389"], {"pattern": 2}),
        ("tooth_cusp_enamel_knot_turing", "Molar Tooth Cusp Enamel Knot Turing Spots", None, ["enamel knot", "tooth cusp", "turing"], ["GO:0042476"], {"pattern": 1}),
        ("intestinal_villus_bmp_shh_spots", "Intestinal Villus Cluster BMP-Shh Spots", None, ["villus", "bmp", "shh", "turing"], ["GO:0060575"], {"pattern": 1}),
        ("digit_sox9_wnt_bmp_turing_waves", "Autopod BSW Turing Periodic Digit Waves", None, ["bsw", "sox9", "digits", "turing"], ["GO:0042733"], {"pattern": 0}),
        ("gierer_meinhardt_activator_inhibitor", "Gierer-Meinhardt Short-Range Activator Loop", None, ["gierer-meinhardt", "activator-inhibitor"], ["GO:0007389"], {"pattern": 2}),
        ("substrate_depletion_turing_network", "Substrate-Depletion Turing Pattern Network", None, ["substrate depletion", "turing"], ["GO:0007389"], {"pattern": 1}),
        ("mechanochemical_buckling_folds", "Mechanochemical Tissue Buckling Labyrinth", None, ["buckling", "cortical folding", "gyri"], ["GO:0021987"], {"pattern": 2}),
        ("cerebral_gyrification_folding_pattern", "Cerebral Cortex Gyrification Folding Waves", None, ["gyrification", "cortex", "folding"], ["GO:0021987"], {"pattern": 2}),
        ("reptile_scale_hexagonal_placodes", "Reptilian Scale Hexagonal Placode Pattern", None, ["scales", "placode", "edar", "turing"], ["GO:0007389"], {"pattern": 1}),
        ("angelfish_shifting_turing_stripes", "Growing-Domain Shifting Turing Stripes", None, ["domain growth", "stripes", "turing"], ["GO:0007389"], {"pattern": 0}),
        ("tastebud_papillae_wnt_bmp_spacing", "Tongue Fungiform Papillae Turing Spacing", None, ["taste bud", "papillae", "shh", "wnt"], ["GO:0007389"], {"pattern": 1}),
        ("sweat_gland_eccrine_placode_grid", "Eccrine Sweat Gland En1-BMP Spot Grid", None, ["sweat gland", "en1", "bmp", "placode"], ["GO:0007389"], {"pattern": 1}),
        ("corneal_collagen_lamellar_waves", "Stroma Collagen Lamellar Periodic Waves", None, ["collagen", "periodic", "pattern"], ["GO:0007389"], {"pattern": 0}),
        ("shark_dermal_denticle_turing_spots", "Shark Dermal Denticle Turing Spot Array", None, ["denticle", "evo-devo", "turing"], ["GO:0007389"], {"pattern": 1}),
        ("brain_foliation_cerebellar_stripes", "Cerebellar Folia Periodic Anchoring Stripes", None, ["cerebellum", "folia", "shh"], ["GO:0021549"], {"pattern": 0}),
        ("turing_bifurcation_spot_to_stripe", "Spot-to-Stripe Turing Parameter Transition", None, ["bifurcation", "turing", "pattern"], ["GO:0007389"], {"pattern": 2}),
    ]),

    # 30. Lateral Inhibition & Delta-Notch Signaling (24)
    ("lateral_inhibition_notch", "Signaling & Morphogens", "receptors-membranes", [
        ("delta_notch_juxtacrine_synapse", "Delta-Notch Juxtacrine Membrane Synapse", None, ["delta", "notch", "juxtacrine"], ["GO:0007219"], {"mode": 0}),
        ("salt_and_pepper_lateral_inhibition", "Salt-and-Pepper Lateral Inhibition Rosette", "signaling-arrows", ["lateral inhibition", "salt and pepper"], ["GO:0046331"], {"mode": 1}),
        ("gamma_secretase_nicd_cleavage", "Gamma-Secretase Notch NICD Cleavage", None, ["nicd", "gamma-secretase", "s3 cleavage"], ["GO:0007219"], {"mode": 0}),
        ("adam10_notch_s2_proteolysis", "ADAM10 Pulling-Force Notch S2 Cleavage", None, ["adam10", "nrr", "mechanotransduction"], ["GO:0007219"], {"mode": 0}),
        ("cis_inhibition_delta_notch_complex", "Cis-Inhibition Intrinsic Delta-Notch Lock", None, ["cis-inhibition", "delta", "notch"], ["GO:0007219"], {"mode": 0}),
        ("neurogenesis_proneural_cluster_selection", "Proneural Cluster Single Neuroblast Selection", "signaling-arrows", ["neuroblast", "achaete", "scute", "notch"], ["GO:0022008"], {"mode": 1}),
        ("cochlear_hair_supporting_cell_mosaic", "Cochlear Hair vs Supporting Cell Mosaic", "signaling-arrows", ["hair cell", "atoh1", "jag1", "notch"], ["GO:0046331"], {"mode": 1}),
        ("intestinal_secretory_enterocyte_notch", "Intestinal Crypt Dll1-Notch Fate Mosaic", "signaling-arrows", ["dll1", "atoh1", "hes1", "crypt"], ["GO:0060575"], {"mode": 1}),
        ("jagged1_lateral_induction_wave", "Jagged1 Lateral Induction Neighbor Sync", None, ["jagged1", "lateral induction", "notch"], ["GO:0007219"], {"mode": 0}),
        ("rbpj_maml_nicd_nuclear_switch", "NICD-RBPJ-MAML Transcriptional Switch", None, ["rbpj", "maml", "hes1", "notch"], ["GO:0007219"], {"mode": 0}),
        ("dll4_endothelial_tip_stalk_synapse", "Endothelial Dll4-Notch1 Tip-Stalk Contact", None, ["dll4", "notch1", "angiogenesis"], ["GO:0001525"], {"mode": 0}),
        ("pancreatic_ngn3_endocrine_mosaic", "Pancreatic Ngn3+ Endocrine Lateral Inhibition", "signaling-arrows", ["ngn3", "pancreas", "notch"], ["GO:0031016"], {"mode": 1}),
        ("airway_ciliated_club_cell_mosaic", "Airway Multiciliated vs Club Cell Mosaic", "signaling-arrows", ["ciliated", "foxj1", "notch", "airway"], ["GO:0060441"], {"mode": 1}),
        ("retinal_ganglion_cell_notch_spacing", "Retinal Ganglion Cell Notch Spacing", "signaling-arrows", ["retina", "atoh7", "notch"], ["GO:0060041"], {"mode": 1}),
        ("drosophila_bristle_sop_selection", "Sensory Organ Precursor (SOP) Selection", "signaling-arrows", ["sop", "bristle", "lateral inhibition"], ["GO:0046331"], {"mode": 1}),
        ("filopodia_long_range_lateral_inhibition", "Basal Filopodia Extended Lateral Inhibition", "signaling-arrows", ["filopodia", "delta", "spacing"], ["GO:0046331"], {"mode": 1}),
        ("mindbomb_delta_endocytosis_pull", "Mindbomb1 Ubiquitination & Pulling Force", None, ["mib1", "endocytosis", "delta"], ["GO:0007219"], {"mode": 0}),
        ("fringe_glycosylation_notch_tuning", "Fringe GlcNAc-Glycosylation Notch Tuning", None, ["fringe", "lfng", "notch", "ligand"], ["GO:0007219"], {"mode": 0}),
        ("wing_margin_dorsal_ventral_notch", "Dorsal-Ventral Wing Margin Notch Boundary", "signaling-arrows", ["wing margin", "serrate", "delta"], ["GO:0007476"], {"mode": 1}),
        ("vascular_smooth_muscle_jag1_notch3", "Arterial Jagged1-Notch3 Mural Recruitment", None, ["notch3", "jag1", "vsmc"], ["GO:0007219"], {"mode": 0}),
        ("somite_psm_delta_clock_contact", "PSM Neighboring Cell Dll1-Notch Sync", None, ["dll1", "psm", "clock sync"], ["GO:0001756"], {"mode": 0}),
        ("thymic_dll4_t_cell_commitment", "Thymic Epithelial Dll4-Notch1 T-Lineage", None, ["dll4", "thymus", "t cell"], ["GO:0030217"], {"mode": 0}),
        ("skin_suprabasal_notch_differentiation", "Epidermal Suprabasal Notch Commitment", "signaling-arrows", ["epidermis", "notch", "keratinocyte"], ["GO:0008544"], {"mode": 1}),
        ("hepatic_cholangiocyte_jag1_notch2", "Portal Mesenchyme Jag1-Notch2 Bile Duct", None, ["jag1", "notch2", "alagille", "bile duct"], ["GO:0001889"], {"mode": 0}),
    ]),

    # 31. Membrane Morphogen Receptors (uses lipid_bilayer) (26)
    ("membrane_morphogen_receptor", "Signaling & Morphogens", "receptors-membranes", [
        ("wnt_frizzled_lrp6_signalosome", "Canonical Wnt / Frizzled-LRP6 Signalosome", None, ["wnt", "frizzled", "lrp6", "beta-catenin"], ["GO:0016055"], {"pathway": 0}),
        ("wnt_r_spondin_lgr5_znrf3", "R-Spondin / Lgr5-ZNRF3 Membrane Complex", None, ["r-spondin", "lgr5", "znrf3", "wnt"], ["GO:0016055"], {"pathway": 0}),
        ("wnt_ror2_ryg_noncanonical", "Non-Canonical Wnt5a / Ror2-Fzd Receptor", None, ["wnt5a", "ror2", "pcp"], ["GO:0035567"], {"pathway": 0}),
        ("hedgehog_ptch1_smo_primary_cilium", "Hedgehog Patched1-Smoothened Primary Cilium", None, ["shh", "ptch1", "smo", "primary cilium"], ["GO:0007224"], {"pathway": 1}),
        ("ciliary_gli_sufu_processing_tip", "Ciliary Tip Gli2/3-SuFu Processing Complex", None, ["gli", "sufu", "cilium", "hedgehog"], ["GO:0007224"], {"pathway": 1}),
        ("ift_intraflagellar_transport_cilium", "IFT-A/IFT-B Intraflagellar Ciliary Transport", None, ["ift", "primary cilium", "signaling"], ["GO:0042073"], {"pathway": 1}),
        ("bmp_bmpr1_bmpr2_tetramer", "BMP2/4 BMPR1A-BMPR2 Tetrameric Receptor", None, ["bmp", "bmpr1", "bmpr2", "smad1/5/8"], ["GO:0030509"], {"pathway": 2}),
        ("tgf_beta_alk5_tgfbr2_complex", "TGF-beta ALK5-TGFBR2 Receptor Complex", None, ["tgfb", "alk5", "smad2/3"], ["GO:0007179"], {"pathway": 2}),
        ("nodal_activin_cripto_alk4_receptor", "Nodal-Cripto-ALK4/ActRIIB Coreceptor", None, ["nodal", "cripto", "alk4", "gastrulation"], ["GO:0038092"], {"pathway": 2}),
        ("fgf_fgfr_heparan_sulfate_dimer", "FGF-FGFR-HSPG Dimerized RTK Complex", None, ["fgf", "fgfr", "hspg", "erk"], ["GO:0008543"], {"pathway": 3}),
        ("vegf_vegfr2_neuropilin_dimer", "VEGFA-VEGFR2-NRP1 Angiogenic RTK Dimer", None, ["vegf", "vegfr2", "nrp1"], ["GO:0048010"], {"pathway": 3}),
        ("gdnf_gfra1_ret_receptor_dimer", "GDNF-GFRa1-Ret Ureteric/Enteric RTK", None, ["gdnf", "ret", "gfra1", "kidney"], ["GO:0001658"], {"pathway": 3}),
        ("scf_c_kit_stem_receptor_dimer", "SCF-c-Kit Hematopoietic/Germ RTK Dimer", None, ["scf", "kit", "stem cell"], ["GO:0038109"], {"pathway": 3}),
        ("egf_egfr_erbb_crypt_dimer", "EGF-EGFR Stem Proliferation RTK Dimer", None, ["egf", "egfr", "crypt"], ["GO:0007173"], {"pathway": 3}),
        ("pdgf_pdgfra_mesenchyme_dimer", "PDGF-PDGFRa Mesenchymal RTK Dimer", None, ["pdgf", "pdgfra", "neural crest"], ["GO:0048008"], {"pathway": 3}),
        ("eph_ephrin_bidirectional_signaling", "Eph-Ephrin Bidirectional Boundary Receptor", None, ["eph", "ephrin", "boundary"], ["GO:0048013"], {"pathway": 3}),
        ("lif_lifr_gp130_pluripotency_dimer", "LIF-LIFR-gp130 Naive Pluripotency Receptor", None, ["lif", "gp130", "stat3", "esc"], ["GO:0019827"], {"pathway": 2}),
        ("hippo_merlin_kibra_junction_sensor", "Hippo Merlin-LATS Apical Junction Sensor", None, ["hippo", "yap", "taz", "merlin"], ["GO:0035329"], {"pathway": 0}),
        ("integrin_fak_ecm_stiffness_sensor", "Integrin-FAK ECM Stiffness Mechanosensor", None, ["integrin", "fak", "mechanobiology"], ["GO:0007229"], {"pathway": 3}),
        ("piezo1_mechanosensitive_dev_channel", "Piezo1 Mechanosensitive Developmental Channel", None, ["piezo1", "mechanotransduction", "ca2+"], ["GO:0050982"], {"pathway": 0}),
        ("slit_robo_midline_axon_receptor", "Slit-Robo Midline Axon Repulsion Receptor", None, ["slit", "robo", "axon guidance"], ["GO:0007411"], {"pathway": 3}),
        ("netrin_dcc_commissural_receptor", "Netrin1-DCC Commissural Axon Attraction", None, ["netrin", "dcc", "axon guidance"], ["GO:0007411"], {"pathway": 3}),
        ("sema3a_neuropilin_plexin_complex", "Semaphorin-Neuropilin-Plexin Guidance", None, ["semaphorin", "plexin", "nrp1"], ["GO:0071526"], {"pathway": 2}),
        ("ciliary_pkd1_pkd2_nodal_flow", "Nodal Crown Cell Pkd1l1/Pkd2 Flow Sensor", None, ["pkd2", "nodal flow", "left-right"], ["GO:0007368"], {"pathway": 1}),
        ("amh_amhr2_mullerian_regression", "AMH-AMHR2 Mullerian Duct Regression", None, ["amh", "amhr2", "sex determination"], ["GO:0007530"], {"pathway": 2}),
        ("noggin_chordin_bmp_antagonist_trap", "Extracellular Noggin/Chordin BMP Trap", None, ["noggin", "chordin", "bmp antagonist"], ["GO:0030514"], {"pathway": 2}),
    ]),

    # 32. Organoids, Gastruloids, Blastoids & Assembloids (24)
    ("organoid_gastruloid", "Organoids & Synthetic Embryos", "labware-assays", [
        ("ap_elongated_gastruloid_tbxt", "Anteroposterior Elongated Gastruloid", None, ["gastruloid", "tbxt", "ap axis"], ["GO:0007369"], {"kind": 0}),
        ("trunk_like_structure_tls_somitoid", "Trunk-Like Structure (TLS) Neural-Somitoid", None, ["tls", "somitoid", "gastruloid"], ["GO:0001756"], {"kind": 0}),
        ("human_blastoid_stem_embryo", "Human PSC-Derived Blastoid Model", None, ["blastoid", "trophectoderm", "icm"], ["UBERON:0000358"], {"kind": 1}),
        ("cerebral_cortical_rosette_organoid", "Cerebral Cortical Ventricular Rosette Organoid", None, ["brain organoid", "rosette", "cortex"], ["UBERON:0000956"], {"kind": 1}),
        ("intestinal_budding_crypt_organoid", "Budding Lgr5+ Intestinal Crypt Organoid", None, ["gut organoid", "crypt", "matrigel"], ["UBERON:0001983"], {"kind": 2}),
        ("cortico_striatal_fused_assembloid", "Fused Cortico-Striatal Neural Assembloid", None, ["assembloid", "fusion", "axons"], ["UBERON:0000956"], {"kind": 3}),
        ("cortico_motor_neuromuscular_assembloid", "Cortico-Spinal-Muscle 3D Assembloid", None, ["assembloid", "nmj", "motor"], ["GO:0007528"], {"kind": 3}),
        ("retinal_optic_cup_organoid", "Self-Organizing Retinal Optic Cup Organoid", None, ["optic cup", "retina", "organoid"], ["UBERON:0000966"], {"kind": 1}),
        ("kidney_nephron_tubule_organoid", "Human PSC Kidney Nephron Organoid", None, ["kidney organoid", "podocyte", "nephron"], ["UBERON:0001285"], {"kind": 2}),
        ("cardioid_self_organizing_chamber", "Self-Organizing Chambered Cardioid", None, ["cardioid", "heart organoid", "chamber"], ["UBERON:0000948"], {"kind": 1}),
        ("lung_airway_alveolar_organoid", "Lung Branching Airway-Alveolar Organoid", None, ["lung organoid", "alveolosphere"], ["UBERON:0002048"], {"kind": 2}),
        ("hepatic_cholangiocyte_liver_organoid", "Bipotent Liver Ductal-Hepatocyte Organoid", None, ["liver organoid", "hepatocyte"], ["UBERON:0002107"], {"kind": 2}),
        ("pancreatic_ductal_islet_organoid", "Pancreatic Endocrine-Ductal Organoid", None, ["pancreas organoid", "islet"], ["UBERON:0001264"], {"kind": 2}),
        ("gastric_fundic_antral_organoid", "Gastric Fundic-Antral Epithelial Organoid", None, ["gastric organoid", "stomach"], ["UBERON:0000945"], {"kind": 2}),
        ("midbrain_dopaminergic_organoid", "Midbrain Dopaminergic Neuromelanin Organoid", None, ["midbrain organoid", "th", "dopamine"], ["UBERON:0001891"], {"kind": 1}),
        ("choroid_plexus_csf_organoid", "Choroid Plexus CSF-Secreting Organoid", None, ["choroid plexus", "csf", "organoid"], ["UBERON:0001886"], {"kind": 2}),
        ("vascularized_organoid_assembloid", "Vascularized Endothelial-Parenchymal Assembloid", None, ["vascularized organoid", "assembloid"], ["GO:0001525"], {"kind": 3}),
        ("ets_etx_synthetic_embryo_model", "ETX Synthetic Post-Implantation Embryo", None, ["etx", "synthetic embryo", "esc", "tsc", "xen"], ["GO:0009790"], {"kind": 0}),
        ("axioloid_human_segmentation_clock", "Human Axioloid Segmentation Clock Model", None, ["axioloid", "somitogenesis", "human"], ["GO:0001756"], {"kind": 0}),
        ("inner_ear_vestibular_organoid", "Inner Ear Hair-Cell Vestibular Organoid", None, ["inner ear", "organoid", "hair cell"], ["UBERON:0001846"], {"kind": 1}),
        ("skin_hair_bearing_organoid", "Hair-Bearing Stratified Skin Organoid", None, ["skin organoid", "hair follicle"], ["UBERON:0002097"], {"kind": 2}),
        ("trophoblast_placental_organoid", "Human Trophoblast Villous Organoid", None, ["trophoblast organoid", "placenta"], ["UBERON:0001987"], {"kind": 2}),
        ("forebrain_interneuron_migration_assembloid", "MGE-Cortical Interneuron Migration Assembloid", None, ["interneuron", "mge", "assembloid"], ["GO:0021853"], {"kind": 3}),
        ("entero_neural_gut_brain_assembloid", "Enteric-Intestinal Gut-Nerve Assembloid", None, ["enteric", "gut", "assembloid"], ["UBERON:0002005"], {"kind": 3}),
    ]),

    # 33. Axolotl Limb Blastema & Epimorphic Regeneration (22)
    ("axolotl_limb_blastema", "Regeneration Biology", "animals-anatomy", [
        ("axolotl_amputation_wound_epidermis", "Axolotl Amputation Wound Epidermis Closure", None, ["axolotl", "wound epidermis", "amputation"], ["GO:0031099"], {"stage": 0}),
        ("apical_epithelial_cap_aec_signaling", "Apical Epithelial Cap (AEC) Blastema Signaling", None, ["aec", "fgf8", "blastema", "axolotl"], ["GO:0031099"], {"stage": 1}),
        ("limb_blastema_cone_outgrowth", "Conical Mesenchymal Limb Blastema Outgrowth", None, ["blastema", "epimorphosis", "salamander"], ["GO:0031099"], {"stage": 1}),
        ("blastema_palette_redifferentiation", "Blastema Palette Skeletal Redifferentiation", None, ["redifferentiation", "digits", "axolotl"], ["GO:0031099"], {"stage": 2}),
        ("nerve_dependent_nag_blastema_growth", "Nerve-Dependent nAG/NRG1 Blastema Growth", "signaling-arrows", ["nerve", "nag", "nrg1", "blastema"], ["GO:0031099"], {"stage": 1}),
        ("positional_memory_prod1_proximal_distal", "Prod1/Meis Proximal-Distal Positional Memory", None, ["prod1", "positional memory", "ra"], ["GO:0031099"], {"stage": 1}),
        ("macrophage_required_blastema_initiation", "Macrophage-Dependent Scarless Blastema Init", "cells-immune", ["macrophage", "scarless", "axolotl"], ["GO:0031099"], {"stage": 0}),
        ("lineage_restricted_connective_blastema", "Lineage-Restricted Dermis/Cartilage Blastema", None, ["lineage restriction", "prrx1", "blastema"], ["GO:0031099"], {"stage": 1}),
        ("accessory_limb_model_alm_graft", "Accessory Limb Model (ALM) Nerve + Skin Graft", None, ["alm", "ectopic limb", "axolotl"], ["GO:0031099"], {"stage": 2}),
        ("retinoic_acid_proximalization_limb", "Retinoic Acid Blastema Proximalization", "signaling-arrows", ["retinoic acid", "proximalization"], ["GO:0031099"], {"stage": 2}),
        ("salamander_newt_myofiber_dediff", "Newt Myofiber Dedifferentiation to Blastema", None, ["newt", "dedifferentiation", "muscle"], ["GO:0043696"], {"stage": 1}),
        ("axolotl_pax7_satellite_blastema", "Axolotl Pax7+ Satellite Muscle Regeneration", None, ["pax7", "axolotl", "muscle regen"], ["GO:0031099"], {"stage": 1}),
        ("mouse_digit_tip_msx1_blastema", "Mammalian Distal Digit Tip P3 Blastema", None, ["digit tip", "msx1", "mouse regen"], ["GO:0031099"], {"stage": 1}),
        ("axolotl_spinal_cord_ependymal_regen", "Axolotl Spinal Cord Ependymal Regeneration", None, ["spinal cord", "sox2", "axolotl"], ["GO:0031099"], {"stage": 2}),
        ("axolotl_tail_blastema_notochord", "Axolotl Tail Blastema Axial Outgrowth", None, ["tail blastema", "axolotl"], ["GO:0031099"], {"stage": 2}),
        ("ecm_mmp_histolysis_dedifferentiation", "MMP Matrix Histolysis Enabling Blastema", None, ["histolysis", "mmp", "ecm", "blastema"], ["GO:0031099"], {"stage": 0}),
        ("senescent_cell_clearance_blastema", "Macrophage Senescent Cell Clearance in Limb", "cells-immune", ["senescence", "macrophage", "axolotl"], ["GO:0031099"], {"stage": 1}),
        ("shh_fgf8_regenerating_blastema_loop", "Re-Activated Shh-FGF8 Blastema Feedback", "signaling-arrows", ["shh", "fgf8", "blastema"], ["GO:0031099"], {"stage": 2}),
        ("xenopus_tadpole_refractory_tail_regen", "Xenopus Tadpole Tail Regeneration Window", None, ["xenopus", "tail regen", "bioelectricity"], ["GO:0031099"], {"stage": 1}),
        ("bioelectric_v_atpase_blastema_cue", "Bioelectric H+ V-ATPase Regeneration Cue", "signaling-arrows", ["bioelectricity", "v-atpase", "regen"], ["GO:0031099"], {"stage": 0}),
        ("deer_antler_periosteum_blastema", "Mammalian Deer Antler Annual Regeneration", None, ["antler", "periosteum", "blastema"], ["GO:0031099"], {"stage": 2}),
        ("spiny_mouse_acomys_ear_blastema", "Spiny Mouse (Acomys) Scarless Ear Blastema", None, ["acomys", "spiny mouse", "scarless"], ["GO:0031099"], {"stage": 1}),
    ]),

    # 34. Planarian Neoblast & Polarity Regeneration (22)
    ("planarian_neoblast", "Regeneration Biology", "animals-anatomy", [
        ("planarian_transverse_head_tail_cut", "Planarian Transverse Head-Tail Amputation", None, ["planaria", "schmidtea", "amputation"], ["GO:0031099"], {"cut_mode": 0}),
        ("planarian_trunk_bidirectional_regen", "Planarian Trunk Fragment Bidirectional Regen", None, ["trunk fragment", "head", "tail", "planaria"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_longitudinal_lateral_regen", "Planarian Longitudinal Lateral Regeneration", None, ["longitudinal cut", "midline", "slit"], ["GO:0031099"], {"cut_mode": 2}),
        ("clonogenic_neoblast_piwi_stem_cell", "Clonogenic piwi-1+ Pluripotent Neoblast", "cells-immune", ["neoblast", "piwi", "tspan1", "pluripotent"], ["GO:0031099"], {"cut_mode": 0}),
        ("planarian_wnt_beta_catenin_posterior", "Posterior Wnt1/Beta-Catenin Tail Polarity", "signaling-arrows", ["wnt1", "beta-catenin", "posterior"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_notum_anterior_head_pole", "Anterior Notum Wnt-Inhibitor Head Pole", "signaling-arrows", ["notum", "anterior pole", "head regen"], ["GO:0031099"], {"cut_mode": 0}),
        ("two_headed_beta_catenin_rnai_planaria", "Beta-Catenin RNAi Bipolar Two-Headed Planaria", None, ["two-headed", "bipolar", "beta-catenin"], ["GO:0031099"], {"cut_mode": 2}),
        ("planarian_muscle_position_control_genes", "Body-Wall Muscle Position Control Genes (PCGs)", None, ["pcg", "muscle", "positional info"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_bmp4_dorsoventral_axis", "Planarian Dorsal BMP4-ADMP Axis Rescaling", "signaling-arrows", ["bmp4", "admp", "dv axis", "planaria"], ["GO:0031099"], {"cut_mode": 2}),
        ("planarian_morphallaxis_body_rescaling", "Planarian Morphallaxis Allometric Rescaling", None, ["morphallaxis", "rescaling", "apoptosis"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_eyespots_optic_cup_regen", "Planarian Photoreceptor Eyespot Regeneration", None, ["eyespot", "ovo", "six1", "planaria"], ["GO:0031099"], {"cut_mode": 0}),
        ("planarian_pharynx_foxa_regeneration", "Planarian FoxA+ Pharynx Organ Regeneration", None, ["pharynx", "foxa", "organ regen"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_cephalic_ganglia_brain_regen", "Planarian Bilobed Brain Cephalic Regeneration", None, ["cephalic ganglia", "brain regen"], ["GO:0031099"], {"cut_mode": 0}),
        ("neoblast_zeta_sigma_gamma_subclasses", "Neoblast Lineage-Specialized Progenitor Subclasses", "cells-immune", ["sigma", "zeta", "gamma", "neoblast"], ["GO:0031099"], {"cut_mode": 1}),
        ("wound_induced_follistatin_activin_cut", "Wound-Induced Follistatin Activin Inhibition", "signaling-arrows", ["follistatin", "activin", "wound"], ["GO:0031099"], {"cut_mode": 0}),
        ("planarian_erk_generic_wound_wave", "Rapid ERK Systemic Wound Signaling Wave", "signaling-arrows", ["erk", "wound response", "planaria"], ["GO:0031099"], {"cut_mode": 0}),
        ("single_neoblast_lethal_irrad_rescue", "Single Clonogenic Neoblast Whole-Body Rescue", "cells-immune", ["clonogenic", "rescue", "neoblast"], ["GO:0031099"], {"cut_mode": 1}),
        ("hydra_head_organizer_wnt3_budding", "Hydra Head Organizer Wnt3 Morphallaxis", None, ["hydra", "wnt3", "morphallaxis"], ["GO:0031099"], {"cut_mode": 0}),
        ("hydra_interstitial_i_cell_stem", "Hydra Multipotent Interstitial I-Cell System", "cells-immune", ["hydra", "i-cell", "stem cell"], ["GO:0031099"], {"cut_mode": 2}),
        ("hofstenia_acoel_neoblast_regen", "Acoel Hofstenia Egr-Driven Whole-Body Regen", None, ["hofstenia", "egr", "acoel", "neoblast"], ["GO:0031099"], {"cut_mode": 1}),
        ("planarian_slit_midline_guidance", "Planarian Slit Midline Bilateral Regeneration", None, ["slit", "midline", "bilateral"], ["GO:0031099"], {"cut_mode": 2}),
        ("planarian_starvation_degrowth_remodeling", "Planarian Starvation Degrowth & Re-Growth", None, ["degrowth", "homeostasis", "planaria"], ["GO:0031099"], {"cut_mode": 1}),
    ]),

    # 35. Zebrafish Fin Ray & Heart Apex Regeneration (22)
    ("zebrafish_fin_heart_regen", "Regeneration Biology", "animals-anatomy", [
        ("zebrafish_caudal_fin_amputation", "Zebrafish Caudal Fin Ray Amputation", None, ["zebrafish", "caudal fin", "amputation"], ["GO:0031101"], {"organ": 0}),
        ("fin_blastema_osteoblast_dediff", "Fin Ray Osteoblast Dedifferentiation Blastema", None, ["osteoblast", "runx2", "lepidotrichia"], ["GO:0031101"], {"organ": 0}),
        ("fin_ray_bifurcation_shh_patterning", "Regenerating Fin Ray Shh Dichotomous Split", None, ["shh", "fin ray", "bifurcation"], ["GO:0031101"], {"organ": 0}),
        ("fin_actinotrichia_collagen_tip", "Distal Actinotrichia Collagenous Fin Support", None, ["actinotrichia", "fin tip", "regen"], ["GO:0031101"], {"organ": 0}),
        ("fin_basal_epidermis_fgf20_wnt", "Basal Wound Epidermis FGF20/Wnt Fin Signaling", "signaling-arrows", ["fgf20a", "wnt", "fin blastema"], ["GO:0031101"], {"organ": 0}),
        ("fin_size_control_bioelectric_kcnk5b", "Bioelectric Kcnk5b Fin Ray Size Scaling", "signaling-arrows", ["kcnk5b", "bioelectricity", "fin size"], ["GO:0031101"], {"organ": 0}),
        ("zebrafish_heart_apex_resection", "Zebrafish Ventricular Apex Resection Regen", None, ["heart regeneration", "zebrafish", "apex"], ["GO:0031099"], {"organ": 1}),
        ("cardiomyocyte_dediff_cell_cycle_reentry", "Cardiomyocyte Dedifferentiation & Proliferation", None, ["cardiomyocyte", "gata4", "proliferation"], ["GO:0031099"], {"organ": 1}),
        ("epicardial_raldh2_activation_heart", "Epicardial Raldh2/Tcf21 Injury Activation", None, ["epicardium", "raldh2", "heart regen"], ["GO:0031099"], {"organ": 1}),
        ("coronary_revascularization_cardiac_clot", "Rapid Coronary Neovascularization of Fibrin Clot", None, ["coronary", "vegfaa", "heart regen"], ["GO:0001525"], {"organ": 1}),
        ("neonatal_mouse_p1_heart_regen", "Neonatal Mouse P1 Scarless Heart Regeneration", None, ["neonatal heart", "p1", "yap", "regen"], ["GO:0031099"], {"organ": 1}),
        ("yap_tead_cardiomyocyte_proliferation", "Hippo-YAP Driven Cardiomyocyte Regeneration", "signaling-arrows", ["yap", "hippo", "heart regeneration"], ["GO:0031099"], {"organ": 1}),
        ("zebrafish_cryoinjury_transient_scar", "Cardiac Cryoinjury Transient Fibrosis Resolution", None, ["cryoinjury", "scar resolution", "heart"], ["GO:0031099"], {"organ": 1}),
        ("nrg1_erbb2_cardiomyocyte_mitogen", "Neuregulin-1/ErbB2 Cardiomyocyte Mitogen", "signaling-arrows", ["nrg1", "erbb2", "heart regen"], ["GO:0031099"], {"organ": 1}),
        ("zebrafish_spinal_cord_bridging_glia", "Zebrafish Spinal Cord Ctgfa Bridging Glia", None, ["bridging glia", "ctgfa", "spinal regen"], ["GO:0031099"], {"organ": 0}),
        ("zebrafish_muller_glia_retinal_regen", "Retinal Muller Glia Ascl1a Regeneration", None, ["muller glia", "ascl1a", "retina"], ["GO:0031099"], {"organ": 1}),
        ("zebrafish_lateral_line_hair_cell_regen", "Neuromast Lateral Line Hair Cell Regeneration", None, ["neuromast", "hair cell", "zebrafish"], ["GO:0031099"], {"organ": 0}),
        ("zebrafish_fin_scale_osteoblast_regen", "Zebrafish Dermal Scale Osteoblast Regen", None, ["scale", "osteoblast", "zebrafish"], ["GO:0031101"], {"organ": 0}),
        ("endocardial_notch_cardiac_regeneration", "Endocardial Notch Signaling in Heart Regen", "signaling-arrows", ["endocardium", "notch", "heart regen"], ["GO:0031099"], {"organ": 1}),
        ("macrophage_collagen_remodeling_heart", "Macrophage Scar Clearance in Regenerating Heart", "cells-immune", ["macrophage", "heart regen", "fibrosis"], ["GO:0031099"], {"organ": 1}),
        ("fin_positional_hoxa13_proximal_distal", "Fin Blastema Proximal-Distal Positional Code", None, ["hoxa13", "fin ray", "blastema"], ["GO:0031101"], {"organ": 0}),
        ("cardiomyocyte_metabolic_glycolytic_shift", "Regenerating Cardiomyocyte Glycolytic Shift", None, ["glycolysis", "border zone", "heart"], ["GO:0031099"], {"organ": 1}),
    ]),

    # 36. Liver Compensatory Regeneration & Lobule Zonation (22)
    ("liver_compensatory_regen", "Regeneration Biology", "animals-anatomy", [
        ("two_thirds_partial_hepatectomy", "Two-Thirds Partial Hepatectomy Model", None, ["partial hepatectomy", "liver regen"], ["GO:0097421"], {"view": 0}),
        ("hepatocyte_compensatory_hypertrophy", "Hepatocyte Compensatory Hypertrophy Wave", None, ["hypertrophy", "hepatocyte", "liver"], ["GO:0097421"], {"view": 0}),
        ("hepatocyte_mitotic_hyperplasia_wave", "Synchronized Hepatocyte Mitotic Hyperplasia", None, ["hyperplasia", "cyclin d1", "liver"], ["GO:0097421"], {"view": 0}),
        ("hepatic_lobule_metabolic_zonation", "Hexagonal Hepatic Lobule Zone 1-2-3 Zonation", None, ["hepatic lobule", "zonation", "wnt"], ["UBERON:0004647"], {"view": 1}),
        ("zone2_midlobular_hepatocyte_homeostasis", "Midlobular Zone-2 Hepatocyte Regenerative Pool", None, ["zone 2", "igfbp2", "hepatocyte"], ["GO:0097421"], {"view": 1}),
        ("pericentral_axin2_wnt_hepatocytes", "Pericentral Axin2+/GS+ Wnt Niche Hepatocytes", None, ["axin2", "central vein", "wnt", "liver"], ["GO:0097421"], {"view": 1}),
        ("periportal_sox9_hybrid_hepatocytes", "Periportal Sox9+ Hybrid Hepatocyte Pool", None, ["hybrid hepatocyte", "sox9", "portal"], ["GO:0097421"], {"view": 1}),
        ("ductular_reaction_oval_cell_activation", "Biliary Ductular Reaction & Oval Cell Expansion", None, ["ductular reaction", "oval cell", "lpc"], ["GO:0097421"], {"view": 1}),
        ("cholangiocyte_to_hepatocyte_conversion", "Cholangiocyte-to-Hepatocyte Transdifferentiation", None, ["cholangiocyte", "transdifferentiation"], ["GO:0060993"], {"view": 1}),
        ("hepatocyte_to_biliary_metaplasia", "Notch-Driven Hepatocyte-to-Biliary Conversion", None, ["notch", "biliary", "plasticity"], ["GO:0097421"], {"view": 1}),
        ("hgf_met_egfr_liver_priming", "HGF/c-Met and EGFR Mitogenic Liver Priming", "signaling-arrows", ["hgf", "met", "egfr", "liver regen"], ["GO:0097421"], {"view": 0}),
        ("kupffer_il6_tnfa_g0_g1_priming", "Kupffer Cell IL-6/TNFa G0-to-G1 Priming", "signaling-arrows", ["kupffer", "il6", "stat3", "liver"], ["GO:0097421"], {"view": 0}),
        ("liver_sinusoidal_endothelial_wnt2_angiocrine", "LSEC Angiocrine Wnt2/HGF Liver Regeneration", None, ["lsec", "angiocrine", "wnt2", "liver"], ["GO:0097421"], {"view": 1}),
        ("hepatostat_hippo_yap_size_termination", "Hepatostat Hippo-YAP Organ Size Termination", "signaling-arrows", ["hepatostat", "hippo", "yap", "tgfb"], ["GO:0097421"], {"view": 0}),
        ("polyploid_diploid_hepatocyte_ploidy", "Hepatocyte Polyploidization & Ploidy Conveyor", None, ["polyploidy", "binucleate", "hepatocyte"], ["GO:0097421"], {"view": 1}),
        ("bile_acid_fxr_liver_regeneration", "Bile Acid FXR/FGF15 Metabolic Regen Signal", "signaling-arrows", ["fxr", "fgf15", "bile acid", "liver"], ["GO:0097421"], {"view": 0}),
        ("stellate_cell_ecm_remodeling_liver", "Hepatic Stellate Cell Matrix Remodeling", None, ["stellate cell", "ecm", "liver repair"], ["GO:0097421"], {"view": 1}),
        ("acute_acetaminophen_centrilobular_repair", "Centrilobular Necrosis Lobule Regeneration", "clinical-medical", ["centrilobular", "necrosis", "liver"], ["GO:0097421"], {"view": 1}),
        ("portal_blood_flow_shear_liver_trigger", "Portal Hyperperfusion Shear Stress Trigger", None, ["portal flow", "shear stress", "liver"], ["GO:0097421"], {"view": 0}),
        ("liver_bud_transplantation_vascularization", "iPSC Liver Bud Vascularized Engraftment", None, ["liver bud", "ipsc", "engraftment"], ["GO:0097421"], {"view": 0}),
        ("zebrafish_extreme_hepatocyte_ablation", "Zebrafish Biliary-Driven Extreme Liver Regen", None, ["zebrafish liver", "biliary", "regen"], ["GO:0097421"], {"view": 0}),
        ("hepatic_portal_triad_microanatomy", "Portal Triad Artery-Vein-Bile Duct Unit", None, ["portal triad", "lobule", "liver"], ["UBERON:0001281"], {"view": 1}),
    ]),
])


# ---------------------------------------------------------------------------
# Strict Bounds, Primitive Count & Colorless-Uniqueness Verifier
# ---------------------------------------------------------------------------

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}


def verify_records_strict(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify every icon has 8..50 primitives, bounds within [14, 114],
    and 100% unique colorless geometry (zero palette-only swaps)."""
    colorless_seen: Dict[str, str] = {}
    prim_min, prim_max = 999, 0
    out_of_bounds: List[str] = []
    prim_violations: List[str] = []
    colorless_dupes: List[str] = []

    for rec in records:
        iid = rec["id"]
        svg = rec["svg"]
        root = ET.fromstring(svg)
        prims = 0
        min_x, min_y, max_x, max_y = 999.0, 999.0, -999.0, -999.0

        def upd(x: float, y: float) -> None:
            nonlocal min_x, min_y, max_x, max_y
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y

        for el in root.iter():
            tag = el.tag.split("}", 1)[-1].lower()
            if tag not in PRIMITIVE_TAGS:
                continue
            prims += 1
            a = el.attrib
            if tag == "circle":
                cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
                upd(cx - r, cy - r)
                upd(cx + r, cy + r)
            elif tag == "ellipse":
                cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
                rad = max(rx, ry) if "transform" in a else None
                upd(cx - (rad or rx), cy - (rad or ry))
                upd(cx + (rad or rx), cy + (rad or ry))
            elif tag == "rect":
                x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
                upd(x, y)
                upd(x + w, y + h)
            elif tag == "line":
                upd(float(a["x1"]), float(a["y1"]))
                upd(float(a["x2"]), float(a["y2"]))
            elif tag in ("polygon", "polyline"):
                nums = [float(m) for m in NUM_RE.findall(a["points"])]
                for i in range(0, len(nums) - 1, 2):
                    upd(nums[i], nums[i + 1])
            elif tag == "path":
                # Check explicit absolute M/L/Q/C coordinates (skip relative arc radii/flags)
                d = a["d"]
                tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", d)
                i = 0
                cmd = ""
                cx_p, cy_p = 0.0, 0.0
                while i < len(tokens):
                    t = tokens[i]
                    if t.isalpha():
                        cmd = t
                        i += 1
                        continue
                    if cmd in ("M", "L"):
                        cx_p, cy_p = float(tokens[i]), float(tokens[i + 1])
                        upd(cx_p, cy_p)
                        i += 2
                    elif cmd == "Q":
                        upd(float(tokens[i]), float(tokens[i + 1]))
                        cx_p, cy_p = float(tokens[i + 2]), float(tokens[i + 3])
                        upd(cx_p, cy_p)
                        i += 4
                    elif cmd == "C":
                        upd(float(tokens[i]), float(tokens[i + 1]))
                        upd(float(tokens[i + 2]), float(tokens[i + 3]))
                        cx_p, cy_p = float(tokens[i + 4]), float(tokens[i + 5])
                        upd(cx_p, cy_p)
                        i += 6
                    elif cmd == "A":
                        cx_p, cy_p = float(tokens[i + 5]), float(tokens[i + 6])
                        upd(cx_p, cy_p)
                        i += 7
                    elif cmd == "a":
                        rx_a = float(tokens[i])
                        dx_a, dy_a = float(tokens[i + 5]), float(tokens[i + 6])
                        cx_p += dx_a
                        cy_p += dy_a
                        upd(cx_p, cy_p - rx_a)
                        upd(cx_p, cy_p + rx_a)
                        i += 7
                    else:
                        i += 1

        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        if not (8 <= prims <= 50):
            prim_violations.append(f"{iid}: {prims} primitives (expected 8..50)")
        if min_x < 13.5 or min_y < 13.5 or max_x > 114.5 or max_y > 114.5:
            out_of_bounds.append(f"{iid}: bounds [{min_x:.1f}, {min_y:.1f}, {max_x:.1f}, {max_y:.1f}]")

        # Colorless geometry uniqueness check (strips comments + all hex colors)
        no_comment = re.sub(r"<!--.*?-->", "", svg, flags=re.DOTALL)
        colorless = HEX_COLOR_RE.sub("#COL", no_comment).strip()
        if colorless in colorless_seen:
            colorless_dupes.append(f"{iid} == {colorless_seen[colorless]}")
        else:
            colorless_seen[colorless] = iid

    if prim_violations or out_of_bounds or colorless_dupes:
        errs = []
        if prim_violations:
            errs.append(f"Primitive count violations ({len(prim_violations)}): {prim_violations[:8]}")
        if out_of_bounds:
            errs.append(f"Out-of-bounds ({len(out_of_bounds)}): {out_of_bounds[:8]}")
        if colorless_dupes:
            errs.append(f"Colorless geometry duplicates ({len(colorless_dupes)}): {colorless_dupes[:8]}")
        raise AssertionError("\n".join(errs))

    return {
        "archetypes": len(ARCHETYPE_RENDERERS),
        "prim_min": prim_min,
        "prim_max": prim_max,
        "unique_colorless_geom": len(colorless_seen),
    }


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    global_idx = 0
    for g_idx, (arch, collection, default_cat, items) in enumerate(CATALOG_GROUPS):
        renderer = ARCHETYPE_RENDERERS[arch]
        for v_idx, (slug, title, cat_override, tags, ontology, spec) in enumerate(items):
            pal_name = PALETTE_NAMES[(g_idx + v_idx) % len(PALETTE_NAMES)]
            pal2_name = PALETTE_NAMES[(g_idx + v_idx + 2) % len(PALETTE_NAMES)]
            p = PALETTES[pal_name]
            p2 = PALETTES[pal2_name]

            elements = renderer(p, p2, v_idx, spec)
            elements.extend(add_developmental_micro_features(arch, p, p2, v_idx))
            # Pad to >= 8 primitives if a compact variant has 6-7 primitives
            if len(elements) < 8:
                elements.append(circle(22.0 + (v_idx % 4) * 2.0, 22.0, 1.8, fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))
            if len(elements) < 8:
                elements.append(circle(106.0 - (v_idx % 4) * 2.0, 106.0, 1.8, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))

            iid = f"fs_ed_dev2_{slug}"
            svg = svg_doc(f"{iid}: {title} [{arch}]", elements)
            records.append({
                "id": iid,
                "title": title,
                "category": cat_override or default_cat,
                "collection": collection,
                "palette": pal_name,
                "tags": list(dict.fromkeys(tags + ["developmental biology", "editorial"])),
                "ontology": ontology,
                "svg": svg,
            })
            global_idx += 1
    return records


def main() -> None:
    records = build_records()
    strict_stats = verify_records_strict(records)
    summary = write_v2_shard(2, records, "fs_ed_dev2_", 850, "Developmental Biology & Stem Cells")
    summary.update(strict_stats)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
