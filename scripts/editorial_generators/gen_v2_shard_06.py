#!/usr/bin/env python3
"""FigSmith V2 Expansion Shard 06 — Musculoskeletal, Orthopedics, Dermatology & Wound Healing.

Generates and strictly validates 850 CC0-1.0 Editorial Flat-Scientific icons (`fs_ed_msk2_*`)
across 36 distinct geometric archetypes, writing:
  corpus/editorial_scientific/expansion_50k/shard_v2_06.jsonl.zst
"""
from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

import svg_kit as kit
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

DOMAIN_TITLE = "Musculoskeletal, Dermatology & Wound Healing"
PREFIX = "fs_ed_msk2_"
EXPECTED_COUNT = 850

TISSUE_LIGHT = TISSUE_HEXES[0]  # #EFE8DF
TISSUE_WARM = TISSUE_HEXES[1]   # #D6C8B8


def clamp(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def accent_palette(primary: str, requested: str | None = None) -> Dict[str, str]:
    if requested and requested in PALETTES:
        return PALETTES[requested]
    order = {
        "muted_ochre": "terracotta",
        "terracotta": "slate_blue",
        "slate_blue": "sage_teal",
        "sage_teal": "muted_ochre",
        "dusty_plum": "sage_teal",
        "lab_graphite": "slate_blue",
    }
    return PALETTES[order.get(primary, "slate_blue")]


def _wave_path(
    x1: float,
    x2: float,
    y0: float,
    amp: float,
    cycles: float,
    phase: float = 0.0,
    steps: int = 28,
) -> str:
    pts = []
    for i in range(steps + 1):
        u = i / steps
        x = x1 + u * (x2 - x1)
        y = clamp(y0 + amp * math.sin(2.0 * math.pi * cycles * u + phase))
        pts.append((x, y))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    )


def _arrow_head(x: float, y: float, dx: float, dy: float, size: float = 4.2) -> str:
    mag = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / mag, dy / mag
    nx, ny = -uy, ux
    p1 = (clamp(x - size * ux + 0.55 * size * nx), clamp(y - size * uy + 0.55 * size * ny))
    p2 = (clamp(x - size * ux - 0.55 * size * nx), clamp(y - size * uy - 0.55 * size * ny))
    return f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(p2[0])} {fmt(p2[1])}"


# =============================================================================
# ARCHETYPE RENDERERS 01 - 18 (MUSCULOSKELETAL & ORTHOPEDICS)
# =============================================================================


def render_cortical_osteon(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """01. Cortical bone osteon (concentric lamellae, Haversian & Volkmann canals, osteocytes)."""
    els: List[str] = []
    cx = float(cfg.get("cx", 64.0))
    cy = float(cfg.get("cy", 64.0))
    outer_r = float(cfg.get("outer_r", 43.0))
    n_rings = int(cfg.get("rings", 4))
    canal_r = float(cfg.get("canal_r", 7.5))
    volkmann = bool(cfg.get("volkmann", False))
    volk_ang = float(cfg.get("volk_ang", 22.0))
    n_osteo = int(cfg.get("osteocytes", 10))
    rot = float(cfg.get("rot", 0.0))
    microcrack = bool(cfg.get("microcrack", False))
    mosaic = bool(cfg.get("mosaic", False))
    double_osteon = bool(cfg.get("double_osteon", False))
    resorption = bool(cfg.get("resorption", False))

    if double_osteon:
        # Interstitial bone bed with two adjacent osteons
        els.append(rect(16, 18, 96, 92, rx=10, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        centers = [(46.0, 56.0, 26.0), (82.0, 72.0, 24.0)]
        for ocx, ocy, orad in centers:
            els.append(circle(ocx, ocy, orad, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            for k in range(1, 3):
                els.append(circle(ocx, ocy, orad * (1.0 - 0.28 * k), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
            els.append(circle(ocx, ocy, 5.2, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.15, role="contour"))
            els.append(circle(ocx - 1.3, ocy, 1.8, fill=p2["base"], stroke="none"))
            els.append(circle(ocx + 1.6, ocy + 0.8, 1.4, fill=p["base"], stroke="none"))
        if volkmann:
            els.append(line(49.5, 58.0, 78.5, 70.0, stroke=p2["stroke"], sw=2.0 if False else 1.5, role="contour"))
            els.append(line(50.0, 55.0, 78.0, 67.0, stroke=p2["base"], sw=1.0, role="detail"))
        # Lacunae around both osteons
        lac_cmds = []
        for ocx, ocy, orad in centers:
            for i in range(6):
                ang = math.radians(rot + i * 60.0)
                lx = ocx + orad * 0.68 * math.cos(ang)
                ly = ocy + orad * 0.68 * math.sin(ang)
                els.append(ellipse(lx, ly, 2.3, 1.2, fill=p["shade"], stroke="none", transform=f"rotate({fmt(math.degrees(ang) + 90)} {fmt(lx)} {fmt(ly)})"))
                lac_cmds.append(f"M {fmt(lx)} {fmt(ly)} L {fmt(ocx + orad * 0.35 * math.cos(ang))} {fmt(ocy + orad * 0.35 * math.sin(ang))}")
        els.append(path(" ".join(lac_cmds), fill="none", stroke=p["stroke"], sw=0.85, role="detail"))
        return els

    # Outer cement line of primary/secondary osteon
    els.append(circle(cx, cy, outer_r, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    if mosaic:
        # Paget-like mosaic cement lines
        m_d = (
            f"M {fmt(cx - outer_r * 0.72)} {fmt(cy - outer_r * 0.3)} "
            f"Q {fmt(cx - 8)} {fmt(cy - 18)} {fmt(cx + outer_r * 0.68)} {fmt(cy - outer_r * 0.2)} "
            f"M {fmt(cx - outer_r * 0.65)} {fmt(cy + outer_r * 0.35)} "
            f"Q {fmt(cx + 6)} {fmt(cy + 14)} {fmt(cx + outer_r * 0.62)} {fmt(cy + outer_r * 0.25)}"
        )
        els.append(path(m_d, fill="none", stroke=p2["stroke"], sw=1.15, role="detail", dash="3 2"))

    # Concentric lamellae
    for k in range(1, n_rings + 1):
        r = canal_r + (outer_r - canal_r) * (k / (n_rings + 1))
        els.append(circle(cx, cy, r, fill="none", stroke=p["shade"] if k % 2 else p["base"], sw=1.0, role="detail"))

    # Canaliculi rays + osteocyte lacunae
    can_cmds: List[str] = []
    for i in range(n_osteo):
        ang_deg = rot + (360.0 * i / n_osteo)
        ang = math.radians(ang_deg)
        ring_idx = (i % max(1, n_rings - 1)) + 1
        r = canal_r + (outer_r - canal_r) * ((ring_idx + 0.35) / (n_rings + 1))
        lx = cx + r * math.cos(ang)
        ly = cy + r * math.sin(ang)
        els.append(
            ellipse(
                lx, ly, 2.8, 1.35,
                fill=p["stroke"], stroke="none",
                transform=f"rotate({fmt(ang_deg + 90.0)} {fmt(lx)} {fmt(ly)})",
            )
        )
        # Radial canaliculi toward Haversian canal and outward
        r_in = max(canal_r + 1.5, r - 6.5)
        r_out = min(outer_r - 2.0, r + 5.0)
        can_cmds.append(
            f"M {fmt(cx + r_in * math.cos(ang))} {fmt(cy + r_in * math.sin(ang))} "
            f"L {fmt(cx + r_out * math.cos(ang))} {fmt(cy + r_out * math.sin(ang))}"
        )
    if can_cmds:
        els.append(path(" ".join(can_cmds), fill="none", stroke=p["shade"], sw=0.85, role="detail"))

    # Volkmann transverse perforating canal
    if volkmann:
        va = math.radians(volk_ang)
        vx1, vy1 = cx + canal_r * math.cos(va), cy + canal_r * math.sin(va)
        vx2, vy2 = cx + (outer_r + 3.0) * math.cos(va), cy + (outer_r + 3.0) * math.sin(va)
        nx, ny = -math.sin(va) * 3.2, math.cos(va) * 3.2
        vd = (
            f"M {fmt(vx1 + nx)} {fmt(vy1 + ny)} L {fmt(vx2 + nx)} {fmt(vy2 + ny)} "
            f"L {fmt(vx2 - nx)} {fmt(vy2 - ny)} L {fmt(vx1 - nx)} {fmt(vy1 - ny)} Z"
        )
        els.append(path(vd, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.15, role="contour"))
        els.append(line(vx1, vy1, vx2, vy2, stroke=p2["base"], sw=1.25, role="detail"))

    # Central Haversian canal + capillary/venule/nerve
    if resorption:
        # Enlarged scalloped resorption cavity
        pts = []
        for i in range(16):
            a = 2.0 * math.pi * i / 16
            rr = canal_r * (1.35 + 0.16 * (1 if i % 2 == 0 else -1))
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        els.append(polygon(pts, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.3, role="contour"))
    else:
        els.append(circle(cx, cy, canal_r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(cx - canal_r * 0.28, cy - canal_r * 0.12, max(1.6, canal_r * 0.28), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    els.append(circle(cx + canal_r * 0.30, cy + canal_r * 0.18, max(1.4, canal_r * 0.24), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    if microcrack:
        mc = (
            f"M {fmt(cx + outer_r * 0.85)} {fmt(cy - outer_r * 0.45)} "
            f"L {fmt(cx + outer_r * 0.45)} {fmt(cy - outer_r * 0.18)} "
            f"L {fmt(cx + outer_r * 0.22)} {fmt(cy - outer_r * 0.28)} "
            f"L {fmt(cx + canal_r * 1.15)} {fmt(cy - canal_r * 0.5)}"
        )
        els.append(path(mc, fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    return els


def render_trabecular_bone(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """02. Trabecular / cancellous bone architecture & osteoporotic thinning."""
    els: List[str] = []
    density = str(cfg.get("density", "normal"))  # dense, normal, osteopenic, osteoporotic, sclerotic
    marrow_fat = bool(cfg.get("marrow_fat", False))
    stress_arch = bool(cfg.get("stress_arch", False))
    perforated = bool(cfg.get("perforated", False))
    seed = int(cfg.get("seed", 0))

    # Outer cortical shell frame
    shell_fill = p["tint"] if density in ("dense", "sclerotic") else TISSUE_LIGHT
    els.append(rect(18, 18, 92, 92, rx=14, fill=shell_fill, stroke=p["stroke"], sw=1.45, role="contour"))

    # Marrow cavities (pores) — larger and more confluent in osteoporosis
    scale_map = {"sclerotic": 0.62, "dense": 0.78, "normal": 0.96, "osteopenic": 1.14, "osteoporotic": 1.30}
    sc = scale_map.get(density, 1.0)
    dx = (seed % 3 - 1) * 2.2
    dy = ((seed // 3) % 3 - 1) * 2.2

    pores = [
        (36 + dx, 36 + dy, 9.5 * sc, 7.5 * sc, 15),
        (64 - dx, 34 + dy, 10.5 * sc, 7.2 * sc, -12),
        (91 + dx * 0.5, 38 - dy, 8.8 * sc, 7.8 * sc, 25),
        (35 - dx * 0.5, 64 + dy, 9.2 * sc, 9.0 * sc, -18),
        (65 + dx, 63 - dy, 11.2 * sc, 8.8 * sc, 8),
        (92 - dx * 0.5, 66 + dy, 8.5 * sc, 8.2 * sc, -22),
        (38 + dx, 91 - dy, 9.8 * sc, 7.2 * sc, 10),
        (66 - dx, 92 + dy * 0.5, 10.2 * sc, 7.5 * sc, -14),
        (91 + dx * 0.5, 90 - dy * 0.5, 8.6 * sc, 7.0 * sc, 20),
    ]
    # Trabecular strut background
    els.append(rect(22, 22, 84, 84, rx=11, fill=p["base"] if density == "sclerotic" else p["tint"], stroke=p["shade"], sw=1.0, role="detail"))

    for px, py, rx, ry, ang in pores:
        rx_c = min(rx, 13.5)
        ry_c = min(ry, 11.5)
        els.append(
            ellipse(
                clamp(px, 27, 101), clamp(py, 27, 101), rx_c, ry_c,
                fill=WHITE_LUMEN if not marrow_fat else p2["tint"],
                stroke=p["stroke"], sw=1.25 if density != "osteoporotic" else 1.0,
                role="contour",
                transform=f"rotate({fmt(ang + seed * 5)} {fmt(clamp(px, 27, 101))} {fmt(clamp(py, 27, 101))})",
            )
        )
        if marrow_fat:
            els.append(circle(clamp(px + 1.5, 28, 100), clamp(py - 1.0, 28, 100), min(3.2, rx_c * 0.35), fill=p2["base"], stroke="none"))

    # Stress-aligned trabecular rods/plates
    if stress_arch:
        els.append(path("M 24 98 Q 48 48 98 28 M 24 78 Q 52 44 82 24 M 42 102 Q 66 64 102 44", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    else:
        els.append(path("M 24 50 Q 64 46 104 52 M 24 78 Q 64 82 104 76 M 50 24 Q 48 64 52 104 M 79 24 Q 81 64 77 104", fill="none", stroke=p["shade"], sw=1.15 if density != "osteoporotic" else 0.9, role="detail"))

    if perforated:
        # Disconnected trabecular strut break markers
        els.append(path("M 56 49 L 61 52 M 72 77 L 77 81 M 48 65 L 53 62", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(58.5, 50.5, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(74.5, 79.0, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    return els


def render_growth_plate(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """03. Epiphyseal growth plate zones (resting, proliferative, hypertrophic, calcified, ossification)."""
    els: List[str] = []
    pathology = str(cfg.get("pathology", "normal"))  # normal, rickets, achondroplasia, physeal_bar, sh_fracture, gh_stim
    sh_type = int(cfg.get("sh_type", 0))
    zone_hl = str(cfg.get("highlight", "all"))

    # Epiphyseal & metaphyseal frame
    els.append(rect(20, 16, 88, 96, rx=8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))

    # Zone y-bands
    if pathology == "rickets":
        y_rest, y_prol, y_hyp, y_calc = 28.0, 44.0, 82.0, 94.0
    elif pathology == "achondroplasia":
        y_rest, y_prol, y_hyp, y_calc = 32.0, 44.0, 62.0, 78.0
    else:
        y_rest, y_prol, y_hyp, y_calc = 30.0, 54.0, 74.0, 88.0

    # Band fills
    els.append(rect(21, 17, 86, y_rest - 17, rx=4, fill=p["tint"], stroke="none"))
    els.append(rect(21, y_rest, 86, y_prol - y_rest, fill=p["tint"] if zone_hl != "proliferative" else p["base"], stroke="none"))
    els.append(rect(21, y_prol, 86, y_hyp - y_prol, fill=TISSUE_WARM if zone_hl != "hypertrophic" else p2["tint"], stroke="none"))
    els.append(rect(21, y_hyp, 86, y_calc - y_hyp, fill=p["shade"] if zone_hl == "calcified" else p["tint"], stroke="none"))
    els.append(rect(21, y_calc, 86, 111 - y_calc, rx=4, fill=p["base"] if zone_hl == "ossification" else TISSUE_LIGHT, stroke="none"))

    # Zone boundary lines
    for y_b in (y_rest, y_prol, y_hyp, y_calc):
        els.append(line(21, y_b, 107, y_b, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))

    # Resting chondrocytes (scattered)
    for rx_c, ry_c in ((34, 23), (52, 22), (72, 24), (92, 22)):
        els.append(circle(rx_c, ry_c, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Proliferative stacked isogenous columns
    cols = [32, 48, 64, 80, 96]
    n_stack = 2 if pathology == "achondroplasia" else 4
    for col_x in cols:
        for j in range(n_stack):
            cy = y_rest + (y_prol - y_rest) * ((j + 0.5) / n_stack)
            els.append(ellipse(col_x, cy, 4.6, 1.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Hypertrophic swollen chondrocytes
    for idx, col_x in enumerate(cols):
        cy = 0.5 * (y_prol + y_hyp) + (2.5 if idx % 2 else -2.5)
        ry = 5.4 if pathology == "rickets" else 4.0
        els.append(ellipse(col_x, cy, 5.2, ry, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(circle(col_x, cy, 1.4, fill=p["shade"], stroke="none"))

    # Calcified cartilage & metaphyseal primary spongiosa / vascular invasion
    spong_cmds = []
    for col_x in cols:
        spong_cmds.append(f"M {fmt(col_x)} {fmt(y_hyp)} L {fmt(col_x)} 109")
        spong_cmds.append(f"M {fmt(col_x - 3)} {fmt(y_calc + 4)} L {fmt(col_x + 3)} {fmt(y_calc + 12)}")
    els.append(path(" ".join(spong_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    # Invading metaphyseal capillary loops
    els.append(path("M 40 110 V 88 Q 40 82 44 88 V 110 M 72 110 V 86 Q 72 80 76 86 V 110", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))

    if pathology == "physeal_bar":
        els.append(rect(56, 22, 16, 84, rx=3, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    elif pathology == "sh_fracture" and sh_type > 0:
        if sh_type == 1:
            fd = f"M 18 {fmt(y_hyp - 4)} L 110 {fmt(y_hyp - 4)}"
        elif sh_type == 2:
            fd = f"M 18 {fmt(y_hyp - 4)} L 74 {fmt(y_hyp - 4)} L 106 108"
        elif sh_type == 3:
            fd = f"M 18 {fmt(y_hyp - 4)} L 64 {fmt(y_hyp - 4)} L 64 18"
        elif sh_type == 4:
            fd = "M 54 18 L 64 62 L 76 110"
        else:
            fd = f"M 24 {fmt(y_prol)} L 104 {fmt(y_prol)} M 24 {fmt(y_hyp)} L 104 {fmt(y_hyp)}"
        els.append(path(fd, fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
    elif pathology == "gh_stim":
        els.append(path("M 102 48 L 102 28 " + _arrow_head(102, 28, 0, -1, 4.0), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 102 80 L 102 100 " + _arrow_head(102, 100, 0, 1, 4.0), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


def render_bone_remodeling(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """04. Bone remodeling unit (osteoclast ruffled border in Howship's lacuna, osteoblasts, osteoid, RANKL/OPG)."""
    els: List[str] = []
    phase = str(cfg.get("phase", "resorption"))  # resorption, reversal, formation, rankl_opg, sclerostin, bisphosphonate
    n_nuclei = int(cfg.get("nuclei", 4))
    lacuna_depth = float(cfg.get("lacuna_depth", 18.0))

    # Mineralized bone substrate with Howship's resorption lacuna
    bone_y = 74.0
    pit_y = bone_y + lacuna_depth
    bone_d = (
        f"M 16 {fmt(bone_y)} L 36 {fmt(bone_y)} "
        f"Q 48 {fmt(pit_y)} 64 {fmt(pit_y)} "
        f"Q 80 {fmt(pit_y)} 92 {fmt(bone_y)} "
        f"L 112 {fmt(bone_y)} L 112 110 L 16 110 Z"
    )
    els.append(path(bone_d, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.45, role="contour"))
    # Embedded osteocytes in bone matrix
    for ox, oy in ((28, 92), (50, 102), (82, 100), (100, 90)):
        els.append(ellipse(ox, oy, 3.0, 1.4, fill=p["shade"], stroke="none"))

    if phase in ("resorption", "bisphosphonate"):
        # Multinucleated osteoclast dome
        oc_d = "M 42 74 C 38 44 90 44 86 74"
        els.append(path(oc_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        # Ruffled border zigzag inside Howship's lacuna
        rb_pts = [(42 + i * 4.4, 74.0 + (7.5 if i % 2 else 1.5)) for i in range(11)]
        els.append(polyline(rb_pts, stroke=p2["stroke"], sw=1.2, role="detail"))
        # Multiple nuclei
        nuc_pos = [(52, 58), (60, 53), (69, 54), (76, 60), (64, 62)][:n_nuclei]
        for nx, ny in nuc_pos:
            els.append(circle(nx, ny, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        if phase == "bisphosphonate":
            # Drug hexagons inhibiting ruffled border
            for bx in (54, 64, 74):
                els.append(polygon(regular_polygon_pts(bx, 82, 3.4, 6), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(path("M 48 34 L 80 66 M 80 34 L 48 66", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        else:
            # H+ / Cathepsin K secretion arrows
            els.append(path("M 56 79 L 56 88 M 64 81 L 64 90 M 72 79 L 72 88", fill="none", stroke=p2["base"], sw=1.1, role="detail"))

    elif phase in ("formation", "sclerostin"):
        # Osteoid unmineralized seam lining lacuna
        ost_d = (
            f"M 38 {fmt(bone_y)} Q 50 {fmt(pit_y - 2)} 64 {fmt(pit_y - 2)} "
            f"Q 78 {fmt(pit_y - 2)} 90 {fmt(bone_y)} "
            f"Q 78 {fmt(pit_y - 9)} 64 {fmt(pit_y - 9)} "
            f"Q 50 {fmt(pit_y - 9)} 38 {fmt(bone_y)} Z"
        )
        els.append(path(ost_d, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
        # Row of cuboidal osteoblasts
        for bx, by in ((42, 60), (54, 64), (66, 65), (78, 63), (89, 59)):
            els.append(rect(bx - 5.2, by - 5.2, 10.4, 10.4, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(bx, by - 1.0, 2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85, role="detail"))
        if phase == "sclerostin":
            # Sclerostin blocking Wnt/LRP5-6 arrow
            els.append(circle(64, 34, 6.0, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
            els.append(line(64, 40, 64, 53, stroke=p2["stroke"], sw=1.3, role="contour"))
            els.append(line(58, 53, 70, 53, stroke=p2["stroke"], sw=1.4, role="contour"))
        else:
            # Collagen / ALP deposition arrows
            els.append(path("M 54 44 L 54 55 " + _arrow_head(54, 55, 0, 1, 3.6), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
            els.append(path("M 74 44 L 74 55 " + _arrow_head(74, 55, 0, 1, 3.6), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))

    elif phase == "rankl_opg":
        # Osteoblast (left) presenting RANKL to osteoclast precursor (right) + OPG decoy
        els.append(rect(22, 32, 26, 26, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(35, 45, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(92, 45, 14.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(89, 43, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(96, 48, 3.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # RANKL stem + triangle ligand
        els.append(line(48, 45, 60, 45, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(60, 40), (67, 45), (60, 50)], fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        # RANK receptor cup
        els.append(path("M 78 45 L 70 45 M 69 39 Q 65 45 69 51", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # OPG decoy above
        els.append(path("M 58 24 Q 64 31 70 24", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(line(64, 28, 64, 38, stroke=p["shade"], sw=1.1, role="detail", dash="2 2"))

    else:  # reversal
        # Mononuclear reversal cells clearing lacuna
        for rx_c, ry_c in ((48, 76), (64, 81), (80, 76)):
            els.append(ellipse(rx_c, ry_c, 6.2, 3.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
            els.append(circle(rx_c, ry_c, 1.8, fill=p2["base"], stroke="none"))
        # Coupled TGF-beta / IGF-1 release arc
        els.append(path("M 42 54 Q 64 34 86 54 " + _arrow_head(86, 54, 1, 0.8, 4.0), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def render_fracture_healing(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """05. Fracture healing stages (hematoma -> soft callus -> hard callus -> remodeling)."""
    els: List[str] = []
    stage = str(cfg.get("stage", "hematoma"))  # hematoma, soft_callus, hard_callus, remodeling, nonunion, malunion
    angle = float(cfg.get("angle", 0.0))

    # Upper & lower bone shaft segments
    off_x = 6.0 if stage == "malunion" else 0.0
    gap = 10.0 if stage in ("hematoma", "nonunion") else (6.0 if stage == "soft_callus" else 2.0)

    # Upper shaft
    els.append(path(f"M 48 16 L 80 16 L 80 {fmt(62 - gap * 0.5)} L 66 {fmt(64 - gap * 0.5)} L 48 {fmt(60 - gap * 0.5)} Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    # Lower shaft
    els.append(path(f"M {fmt(48 + off_x)} {fmt(66 + gap * 0.5)} L {fmt(66 + off_x)} {fmt(68 + gap * 0.5)} L {fmt(80 + off_x)} {fmt(64 + gap * 0.5)} L {fmt(80 + off_x)} 112 L {fmt(48 + off_x)} 112 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    # Medullary canal
    els.append(rect(57, 17, 14, 41 - gap * 0.5, fill=p["tint"], stroke="none"))
    els.append(rect(57 + off_x, 69 + gap * 0.5, 14, 42 - gap * 0.5, fill=p["tint"], stroke="none"))

    if stage == "hematoma":
        els.append(ellipse(64, 64, 24, 15, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 46 60 L 82 68 M 48 68 L 80 58 M 54 55 L 74 73", fill="none", stroke=p2["base"], sw=1.05, role="detail"))
        for cx_p, cy_p in ((53, 63), (64, 60), (74, 65), (61, 69)):
            els.append(circle(cx_p, cy_p, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    elif stage == "soft_callus":
        # Fibrocartilaginous fusiform bridging callus
        els.append(ellipse(64, 64, 30, 22, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 40 58 Q 64 52 88 58 M 40 70 Q 64 76 88 70", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        for cx_p, cy_p in ((46, 64), (56, 56), (72, 56), (82, 64), (56, 72), (72, 72)):
            els.append(circle(cx_p, cy_p, 2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    elif stage == "hard_callus":
        # Woven trabecular mineralized callus
        els.append(ellipse(64, 64, 28, 24, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 42 54 L 86 74 M 42 74 L 86 54 M 46 48 L 82 62 M 46 80 L 82 66", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path("M 48 44 Q 36 64 48 84 M 80 44 Q 92 64 80 84", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(52, 64, 2.2, fill=p["base"], stroke="none"))
        els.append(circle(76, 64, 2.2, fill=p["base"], stroke="none"))
    elif stage == "remodeling":
        # Restored smooth cortex + subtle lamellar scar line
        els.append(rect(48, 44, 32, 40, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(57, 44, 14, 40, fill=p["tint"], stroke="none"))
        els.append(line(48, 64, 80, 64, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        els.append(path("M 36 52 L 45 58 M 36 76 L 45 70 M 92 52 L 83 58 M 92 76 L 83 70", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
    elif stage == "nonunion":
        # Sclerotic rounded ends with fibrous gap
        els.append(path("M 48 56 Q 64 62 80 56", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(path("M 48 72 Q 64 66 80 72", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(rect(46, 60, 36, 8, rx=3, fill=p2["tint"], stroke=p2["base"], sw=1.0, role="detail"))
        els.append(line(52, 64, 76, 64, stroke=p2["stroke"], sw=0.95, role="detail", dash="2 2"))
    else:  # malunion
        els.append(ellipse(67, 64, 24, 16, fill=TISSUE_WARM, stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 34 32 L 34 96 M 94 32 L 98 96", fill="none", stroke=p2["base"], sw=1.05, role="detail", dash="3 2"))
        els.append(line(50, 62, 82, 66, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(67, 64, 2.5, fill=p2["base"], stroke="none"))
    if angle != 0.0:
        els.append(circle(98, 26, 4.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


def render_fracture_type(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """06. Long bone fracture morphologies (transverse, oblique, spiral, comminuted, greenstick, etc.)."""
    els: List[str] = []
    ftype = str(cfg.get("ftype", "transverse"))
    displaced = bool(cfg.get("displaced", False))
    open_fx = bool(cfg.get("open_fx", False))

    dx = 5.5 if displaced else 0.0
    # Epiphyseal proximal & distal knobs
    els.append(path("M 44 24 C 42 15 58 15 64 20 C 70 15 86 15 84 24 C 84 30 78 32 76 38 L 52 38 C 50 32 44 30 44 24 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(52 + dx)} 90 L {fmt(76 + dx)} 90 C {fmt(78 + dx)} 96 {fmt(84 + dx)} 98 {fmt(84 + dx)} 104 C {fmt(86 + dx)} 113 {fmt(70 + dx)} 113 {fmt(64 + dx)} 108 C {fmt(58 + dx)} 113 {fmt(42 + dx)} 113 {fmt(44 + dx)} 104 C {fmt(44 + dx)} 98 {fmt(50 + dx)} 96 {fmt(52 + dx)} 90 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))

    # Diaphyseal shaft halves
    els.append(rect(52, 38, 24, 24, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(52 + dx, 66, 24, 24, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    # Cortical inner lines
    els.append(line(58, 39, 58, 60, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(line(70, 39, 70, 60, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(line(58 + dx, 68, 58 + dx, 89, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(line(70 + dx, 68, 70 + dx, 89, stroke=p["shade"], sw=0.9, role="detail"))

    if ftype == "transverse":
        els.append(path("M 49 64 L 58 62 L 66 66 L 79 64", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
    elif ftype == "oblique":
        els.append(path("M 50 53 L 78 75", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
    elif ftype == "spiral":
        els.append(path("M 52 48 C 68 52 78 62 76 74 C 66 72 56 66 52 78", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    elif ftype == "comminuted":
        for pts in ([(52, 57), (63, 62), (55, 69)], [(65, 55), (76, 61), (67, 68)], [(58, 65), (71, 67), (63, 75)]):
            els.append(polygon(pts, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif ftype == "greenstick":
        els.append(path("M 52 63 L 65 65 L 62 61", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(path("M 76 54 Q 82 64 76 74", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    elif ftype == "impacted":
        els.append(path("M 52 60 L 60 66 L 68 60 L 76 66", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(path("M 42 46 L 42 58 " + _arrow_head(42, 58, 0, 1, 3.6), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(path("M 42 82 L 42 70 " + _arrow_head(42, 70, 0, -1, 3.6), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif ftype == "avulsion":
        els.append(polygon([(78, 22), (89, 19), (87, 30)], fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(path("M 88 22 L 100 18 " + _arrow_head(100, 18, 1, -0.3, 3.6), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    elif ftype == "stress":
        els.append(path("M 52 63 L 61 65 L 65 62", fill="none", stroke=p2["stroke"], sw=1.35, role="contour", dash="2 1.5"))
        els.append(path("M 50.5 63 a 7.5 7.5 0 1 0 15 0 a 7.5 7.5 0 1 0 -15 0", fill="none", stroke=p2["base"], sw=1.0, role="detail", dash="2 2"))
    elif ftype == "segmental":
        els.append(path("M 50 54 L 78 56 M 50 74 L 78 72", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    else:  # pathologic / lytic lesion
        els.append(ellipse(64, 64, 10, 12, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(path("M 50 64 L 78 64", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))

    if open_fx:
        # Soft tissue skin envelope breached by bone spike
        els.append(path("M 26 24 Q 34 64 26 104 M 102 24 Q 94 52 98 62 M 98 70 Q 94 84 102 104", fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(polygon([(76, 58), (99, 64), (76, 68)], fill=TISSUE_WARM, stroke=p2["stroke"], sw=1.25, role="contour"))
    return els


def render_internal_fixation(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """07. Orthopedic internal fixation (IM nail, locking plate, lag screw, DHS, tension band, anchor)."""
    els: List[str] = []
    device = str(cfg.get("device", "im_nail"))  # im_nail, plate, dhs, tension_band, lag_screw, anchor
    n_screws = int(cfg.get("screws", 4))

    if device == "im_nail":
        # Long bone outline
        els.append(rect(48, 16, 32, 96, rx=10, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        # Fracture line
        els.append(path("M 47 64 L 62 61 L 81 66", fill="none", stroke=p2["stroke"], sw=1.35, role="detail"))
        # Central intramedullary rod + endosteal lines
        els.append(rect(60, 20, 8, 88, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(54, 24, 54, 104, stroke=p["shade"], sw=0.9, role="detail"))
        els.append(line(74, 24, 74, 104, stroke=p["shade"], sw=0.9, role="detail"))
        # Interlocking screws
        ys = [30, 40, 88, 98][:n_screws]
        for sy in ys:
            els.append(line(44, sy, 84, sy, stroke=p2["stroke"], sw=1.55, role="contour"))
            els.append(rect(42, sy - 2.2, 4.5, 4.4, rx=1, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif device == "plate":
        els.append(rect(44, 16, 32, 96, rx=10, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 43 64 L 60 66 L 77 62", fill="none", stroke=p2["stroke"], sw=1.35, role="detail"))
        # Locking compression plate along lateral cortex
        els.append(rect(76, 24, 9, 80, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        ys = [32, 46, 82, 96] if n_screws == 4 else [30, 42, 54, 74, 86, 98][:n_screws]
        for sy in ys:
            els.append(line(42, sy, 85, sy, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(80.5, sy, 2.1, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    elif device == "dhs":
        # Proximal femur silhouette
        els.append(path("M 36 36 C 24 26 38 14 52 24 L 64 38 L 76 38 L 76 110 L 52 110 L 52 54 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        # Femoral neck fracture
        els.append(line(44, 44, 58, 30, stroke=p2["stroke"], sw=1.35, role="detail"))
        # Side plate + barrel + sliding lag screw into femoral head
        els.append(rect(76, 48, 8, 54, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(78, 54, 38, 26, stroke=p2["stroke"], sw=1.65, role="contour"))
        els.append(circle(40, 28, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        for sy in (64, 78, 92):
            els.append(line(50, sy, 84, sy, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(80, sy, 1.8, fill=WHITE_LUMEN, stroke="none"))
    elif device == "tension_band":
        # Patella / olecranon with figure-of-eight wire + two K-wires + bent pin tips
        els.append(ellipse(64, 64, 24, 32, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 64, 17, 24, fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        els.append(line(40, 64, 88, 64, stroke=p2["stroke"], sw=1.4, role="detail"))
        els.append(line(56, 22, 56, 106, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(72, 22, 72, 106, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(56, 22, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(72, 22, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(path("M 56 32 L 72 96 M 72 32 L 56 96 M 56 32 Q 64 26 72 32 M 56 96 Q 64 102 72 96", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    elif device == "anchor":
        # Cortical bone block with threaded suture anchor + suture loops
        els.append(rect(20, 62, 88, 46, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(58, 62), (70, 62), (66, 98), (62, 98)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for ty in (69, 76, 83, 90):
            els.append(line(56, ty, 72, ty, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(path("M 62 62 C 46 44 46 22 64 22 C 82 22 82 44 66 62", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(path("M 64 62 C 54 46 54 30 64 30 C 74 30 74 46 64 62", fill="none", stroke=p2["base"], sw=1.15, role="detail"))
    else:  # lag_screw
        els.append(rect(44, 18, 40, 92, rx=10, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(44, 44, 84, 84, stroke=p2["stroke"], sw=1.4, role="detail"))
        els.append(line(40, 82, 88, 46, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(circle(40, 82, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        for k in range(4):
            u = 0.62 + k * 0.08
            sx = 40 + u * 48
            sy = 82 - u * 36
            els.append(line(sx - 2.5, sy - 3.2, sx + 2.5, sy + 3.2, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_external_arthroplasty(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """08. External fixators (unilateral, circular ring) & joint arthroplasty (hip, knee, shoulder)."""
    els: List[str] = []
    mode = str(cfg.get("mode", "ext_unilateral"))

    if mode == "ext_unilateral":
        els.append(rect(42, 16, 26, 96, rx=8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 41 64 L 55 61 L 69 66", fill="none", stroke=p2["stroke"], sw=1.35, role="detail"))
        # External carbon bar
        els.append(rect(92, 22, 8, 84, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        for py in (30, 44, 84, 98):
            els.append(line(46, py, 92, py, stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(rect(88, py - 3.5, 14, 7, rx=2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
    elif mode == "ext_ring":
        els.append(rect(52, 16, 24, 96, rx=8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(51, 64, 77, 64, stroke=p2["stroke"], sw=1.35, role="detail"))
        # Two circular rings + threaded rods
        for ry in (36, 92):
            els.append(ellipse(64, ry, 42, 10, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
            els.append(line(26, ry, 102, ry, stroke=p2["stroke"], sw=1.05, role="detail"))
        for rx_r in (26, 42, 86, 102):
            els.append(line(rx_r, 36, rx_r, 92, stroke=p["shade"], sw=1.35, role="contour"))
    elif mode == "hip_tha":
        # Acetabular cup + polyethylene liner + femoral head + stem + cortical bone
        els.append(path("M 26 24 C 22 44 44 54 58 42 L 50 20 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 32 34 A 14 14 0 0 0 56 34", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 35 34 A 11 11 0 0 0 53 34", fill="none", stroke=WHITE_LUMEN, sw=1.1, role="detail"))
        els.append(circle(44, 38, 9.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 49 46 L 68 58 L 76 108 L 62 108 L 56 64 L 44 50 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(61, 66, 65, 102, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(36, 24, 42, 30, stroke=p["shade"], sw=1.05, role="detail"))
        # Femoral canal
        els.append(path("M 54 66 L 54 112 L 84 112 L 84 54 L 68 54", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
    elif mode == "knee_tka":
        # Distal femur & proximal tibia bone outlines + femoral component + liner + tibial tray + keel
        els.append(path("M 38 16 L 90 16 L 90 36 L 38 36 Z", fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path("M 38 78 L 90 78 L 90 112 L 38 112 Z", fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path("M 34 22 L 94 22 L 94 52 Q 82 60 64 56 Q 46 60 34 52 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 42 46 Q 64 52 86 46", fill="none", stroke=p["tint"], sw=1.0, role="detail"))
        els.append(rect(34, 59, 60, 10, rx=3, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(rect(32, 71, 64, 9, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(56, 80), (72, 80), (68, 108), (60, 108)], fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 82, 64, 104, stroke=p["tint"], sw=0.95, role="detail"))
    else:  # shoulder_arthroplasty / reverse
        els.append(path("M 24 24 L 42 24 L 42 74 L 24 74 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(42, 34, 4, 32, rx=1, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Glenosphere
        els.append(path("M 46 36 A 14 14 0 1 1 46 64 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
        # Humeral shaft + cup & stem
        els.append(path("M 58 68 L 86 68 L 86 112 L 58 112 Z", fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path("M 62 38 Q 56 50 62 62 L 76 68 L 80 110 L 66 110 L 62 72 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(26, 44, 42, 44, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(26, 56, 42, 56, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(34, 34, 2.2, fill=p["base"], stroke="none"))
    return els


def render_synovial_joint(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """09. Synovial joint anatomy & articular hyaline cartilage zones."""
    els: List[str] = []
    mode = str(cfg.get("mode", "full_joint"))  # full_joint, cartilage_zones, effusion, synovitis

    if mode == "cartilage_zones":
        # High-power articular cartilage 4-zone histology + subchondral bone
        els.append(rect(18, 18, 92, 92, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Subchondral bone
        els.append(rect(19, 86, 90, 23, rx=4, fill=TISSUE_WARM, stroke="none"))
        # Calcified zone + tidemark
        els.append(rect(19, 74, 90, 12, fill=p["base"], stroke="none"))
        els.append(path(_wave_path(19, 109, 74, 1.8, 4.0), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(line(19, 86, 109, 86, stroke=p["stroke"], sw=1.25, role="contour"))
        # Superficial tangential flattened chondrocytes
        for x in (30, 48, 66, 84, 98):
            els.append(ellipse(x, 26, 5.2, 1.6, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Middle transitional round chondrocytes
        for x, y in ((34, 40), (54, 43), (74, 39), (92, 44)):
            els.append(circle(x, y, 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        # Deep radial chondrocyte columns
        for x in (32, 52, 74, 94):
            for y in (55, 64):
                els.append(ellipse(x, y, 2.4, 3.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        # Benninghoff collagen arcade
        els.append(path("M 26 73 L 26 32 Q 64 20 102 32 L 102 73", fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
        return els

    # Full synovial joint
    effusion = mode == "effusion"
    synovitis = mode == "synovitis"
    bulge = 5.0 if effusion else 0.0

    # Joint capsule & synovial membrane
    cap_d = (
        f"M 34 36 C {fmt(20 - bulge)} 48 {fmt(20 - bulge)} 80 34 92 "
        f"L 94 92 C {fmt(108 + bulge)} 80 {fmt(108 + bulge)} 48 94 36 Z"
    )
    els.append(path(cap_d, fill=p2["tint"] if effusion else WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    # Inner synovial lining
    syn_d = f"M 36 42 C {fmt(26 - bulge * 0.7)} 52 {fmt(26 - bulge * 0.7)} 76 36 86 M 92 42 C {fmt(102 + bulge * 0.7)} 52 {fmt(102 + bulge * 0.7)} 76 92 86"
    els.append(path(syn_d, fill="none", stroke=p2["stroke"] if synovitis else p["shade"], sw=1.5 if synovitis else 1.05, role="detail"))

    # Upper & lower epiphyses
    els.append(path("M 42 16 L 86 16 L 86 42 Q 64 56 42 42 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 42 112 L 86 112 L 86 86 Q 64 72 42 86 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))

    # Hyaline articular cartilage caps
    els.append(path("M 42 42 Q 64 56 86 42 L 86 48 Q 64 62 42 48 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(path("M 42 86 Q 64 72 86 86 L 86 80 Q 64 66 42 80 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Meniscal wedges
    els.append(polygon([(34, 58), (47, 64), (34, 70)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(polygon([(94, 58), (81, 64), (94, 70)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))

    if synovitis:
        for sx, sy in ((30, 56), (31, 68), (98, 56), (97, 68)):
            els.append(circle(sx, sy, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


def render_knee_ligaments(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """10. Knee cruciate (ACL/PCL), collaterals (MCL/LCL), and meniscal tear patterns."""
    els: List[str] = []
    lesion = str(cfg.get("lesion", "intact"))  # intact, acl_tear, pcl_tear, mcl_tear, meniscus_top, bucket_handle, radial_tear, graft

    if lesion in ("meniscus_top", "bucket_handle", "radial_tear"):
        # Axial tibial plateau view with medial & lateral C-shaped menisci
        els.append(ellipse(64, 64, 44, 34, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        # Lateral meniscus (more circular)
        els.append(path("M 56 44 C 30 38 26 88 56 84 C 42 74 42 54 56 44 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Medial meniscus (wider C-shape)
        els.append(path("M 72 40 C 102 36 102 92 72 88 C 86 78 86 50 72 40 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # ACL/PCL footprints + transverse intermeniscal ligament + horns
        els.append(circle(64, 52, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 76, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path("M 52 44 Q 64 38 76 42", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(path("M 36 52 Q 32 64 36 76 M 92 50 Q 96 64 92 78", fill="none", stroke=p["base"], sw=1.0, role="detail", dash="2 2"))
        els.append(circle(64, 64, 2.0, fill=p["shade"], stroke="none"))
        if lesion == "bucket_handle":
            els.append(path("M 76 46 Q 68 64 76 82", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
            els.append(path("M 84 48 Q 92 64 84 80", fill="none", stroke=p2["base"], sw=1.15, role="detail", dash="3 2"))
        elif lesion == "radial_tear":
            els.append(path("M 83 64 L 97 64 M 84 61 L 96 67", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        return els

    # Coronal/anterior knee view: femoral condyles + tibial plateau
    els.append(path("M 36 18 L 92 18 L 96 44 Q 82 54 68 46 L 64 40 L 60 46 Q 46 54 32 44 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 32 82 Q 64 78 96 82 L 90 110 L 38 110 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    # Menisci
    els.append(polygon([(34, 74), (52, 79), (34, 81)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(polygon([(94, 74), (76, 79), (94, 81)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))

    # Collateral ligaments
    els.append(line(30, 42, 30, 86, stroke=p2["stroke"] if lesion == "mcl_tear" else p["shade"], sw=1.5, role="contour", dash="3 3" if lesion == "mcl_tear" else None))
    els.append(line(98, 42, 98, 86, stroke=p["shade"], sw=1.5, role="contour"))

    # PCL (back)
    if lesion == "pcl_tear":
        els.append(line(54, 44, 62, 58, stroke=p2["stroke"], sw=1.5, role="contour"))
        els.append(line(67, 68, 74, 80, stroke=p2["stroke"], sw=1.5, role="contour"))
    else:
        els.append(line(54, 44, 74, 80, stroke=p["shade"], sw=1.55, role="contour"))

    # ACL (front)
    if lesion == "acl_tear":
        els.append(line(74, 44, 67, 57, stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(line(61, 67, 54, 80, stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 62, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif lesion == "graft":
        els.append(line(76, 36, 52, 88, stroke=p2["stroke"], sw=1.65, role="contour"))
        els.append(rect(74, 30, 6, 8, rx=1.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(rect(48, 86, 6, 8, rx=1.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    else:
        els.append(line(74, 44, 54, 80, stroke=p["stroke"], sw=1.6, role="contour"))
    return els


def render_arthritis_pathology(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """11. Arthritis pathology (osteoarthritis fibrillation/osteophyte, RA pannus/erosion, gout tophus)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "oa"))  # oa, ra, gout, cppd, septic, ankylosing

    # Opposing bone ends (narrowed joint space)
    els.append(path("M 38 18 L 90 18 L 90 50 Q 64 58 38 50 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 38 110 L 90 110 L 90 78 Q 64 70 38 78 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))

    if kind == "oa":
        # Marginal osteophytes (bone spurs)
        els.append(polygon([(38, 46), (24, 52), (38, 54)], fill=TISSUE_WARM, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(90, 74), (104, 78), (90, 82)], fill=TISSUE_WARM, stroke=p["stroke"], sw=1.25, role="contour"))
        # Fibrillated/fissured cartilage
        els.append(path("M 40 52 L 48 56 L 54 51 L 64 58 L 72 52 L 80 56 L 88 52", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(path("M 40 76 L 50 72 L 58 77 L 68 71 L 78 76 L 88 74", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        # Subchondral sclerosis & cysts
        els.append(circle(54, 88, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(circle(74, 86, 3.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(42, 46, 86, 46, stroke=p["shade"], sw=1.4, role="detail"))
    elif kind == "ra":
        # Hyperplastic inflammatory synovial pannus invading joint margins
        els.append(path("M 22 40 C 18 56 18 72 22 88 L 48 76 C 42 68 42 60 48 52 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 106 40 C 110 56 110 72 106 88 L 80 76 C 86 68 86 60 80 52 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Marginal bone erosions
        els.append(circle(40, 50, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(88, 78, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        for cx_i, cy_i in ((28, 56), (32, 68), (100, 58), (96, 70)):
            els.append(circle(cx_i, cy_i, 2.3, fill=p2["base"], stroke="none"))
    elif kind == "gout":
        # Tophus with needle-shaped monosodium urate (MSU) crystals + inflammatory rim
        els.append(ellipse(86, 64, 18, 16, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 74 58 L 98 70 M 76 70 L 96 58 M 86 52 L 86 76 M 78 64 L 94 64", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(path("M 50 62 L 66 66 M 54 68 L 68 60", fill="none", stroke=p2["base"], sw=1.1, role="detail"))
        els.append(circle(44, 64, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(circle(60, 58, 2.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(line(42, 48, 86, 48, stroke=p["shade"], sw=1.0, role="detail"))
    elif kind == "cppd":
        # Rhomboid calcium pyrophosphate crystals in fibrocartilage
        els.append(path("M 40 54 Q 64 60 88 54 M 40 74 Q 64 68 88 74", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        for rx_c, ry_c in ((48, 64), (60, 62), (72, 66), (82, 63)):
            els.append(polygon([(rx_c - 4, ry_c), (rx_c, ry_c - 3), (rx_c + 4, ry_c), (rx_c, ry_c + 3)], fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(54, 66, 1.8, fill=p2["tint"], stroke=p2["stroke"], sw=0.8, role="detail"))
    elif kind == "septic":
        # Purulent exudate + cocci/neutrophils inside swollen capsule
        els.append(ellipse(64, 64, 38, 18, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        for nx, ny in ((46, 62), (62, 66), (78, 62)):
            els.append(circle(nx, ny, 4.2, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.0, role="detail"))
            els.append(circle(nx - 1, ny, 1.3, fill=p2["base"], stroke="none"))
            els.append(circle(nx + 1.4, ny + 0.5, 1.3, fill=p2["base"], stroke="none"))
    else:  # ankylosing bridging syndesmophytes
        els.append(path("M 38 44 Q 28 64 38 84 M 90 44 Q 100 64 90 84", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 42 54 L 86 74 M 42 74 L 86 54", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(42, 48, 86, 48, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(42, 80, 86, 80, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(circle(33, 64, 2.2, fill=p["base"], stroke="none"))
        els.append(circle(95, 64, 2.2, fill=p["base"], stroke="none"))
    return els


def render_intervertebral_disc(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """12. Intervertebral disc (annulus fibrosus concentric lamellae, nucleus pulposus, herniation)."""
    els: List[str] = []
    state = str(cfg.get("state", "healthy"))  # healthy, bulge, protrusion, extrusion, sequestration, degenerated, fissure
    n_lam = int(cfg.get("lamellae", 4))

    # Axial kidney-shaped disc silhouette
    disc_d = "M 64 26 C 96 26 108 46 106 66 C 104 86 86 96 64 90 C 42 96 24 86 22 66 C 20 46 32 26 64 26 Z"
    els.append(path(disc_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Concentric annulus fibrosus lamellae
    for k in range(1, n_lam):
        sc = 1.0 - 0.16 * k
        els.append(ellipse(64, 59, 39 * sc, 27 * sc, fill="none", stroke=p["shade"] if k % 2 else p["base"], sw=1.0, role="detail"))

    # Nucleus pulposus
    np_rx = 11.0 if state == "degenerated" else 15.0
    np_ry = 8.0 if state == "degenerated" else 11.0
    els.append(ellipse(64, 59, np_rx, np_ry, fill=p["base"] if state != "degenerated" else TISSUE_WARM, stroke=p["stroke"], sw=1.25, role="contour"))

    # Posterior spinal cord & nerve roots + gray-matter butterfly
    els.append(ellipse(64, 102, 13, 8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path("M 59 99 L 64 102 L 69 99 M 59 105 L 64 102 L 69 105", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    els.append(path("M 51 102 L 32 108 M 77 102 L 96 108", fill="none", stroke=p["shade"], sw=1.35, role="contour"))

    if state == "protrusion":
        els.append(path("M 66 68 Q 74 84 78 96 Q 68 96 62 72 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    elif state == "extrusion":
        els.append(path("M 66 68 L 76 86 C 84 92 84 104 72 102 C 66 100 66 90 62 72 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    elif state == "sequestration":
        els.append(path("M 64 68 L 72 84", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(80, 96, 7.5, 5.5, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    elif state == "bulge":
        els.append(path("M 36 88 Q 64 102 92 88", fill="none", stroke=p2["stroke"], sw=1.45, role="contour", dash="3 2"))
    elif state == "fissure":
        els.append(path("M 64 70 L 72 78 L 69 86 L 75 91", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    elif state == "degenerated":
        els.append(path("M 56 58 L 72 60 M 60 54 L 68 64", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    return els


def render_spine_segment(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """13. Lateral vertebral motion segment (fusion, spondylolisthesis, compression fx, laminectomy)."""
    els: List[str] = []
    mode = str(cfg.get("mode", "normal"))  # normal, fusion, slip, compression, laminectomy, cage, kyphoplasty

    slip_x = 10.0 if mode == "slip" else 0.0
    # Upper vertebral body + spinous process
    if mode == "compression":
        els.append(polygon([(26, 26), (62, 22), (62, 48), (26, 42)], fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(line(32, 34, 56, 36, stroke=p2["stroke"], sw=1.3, role="detail"))
    else:
        els.append(rect(26 + slip_x, 20, 36, 28, rx=4, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(62 + slip_x)} 28 L {fmt(96 + slip_x * 0.5)} 34 L {fmt(92 + slip_x * 0.5)} 44 L {fmt(62 + slip_x)} 42 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))

    # Intervertebral disc or interbody cage
    if mode == "cage":
        els.append(rect(30, 52, 28, 12, rx=2, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(line(36, 52, 36, 64, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        els.append(line(52, 52, 52, 64, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
    else:
        els.append(rect(28, 52, 32, 11, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Lower vertebral body + spinous process
    els.append(rect(26, 67, 36, 28, rx=4, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    if mode == "laminectomy":
        els.append(path("M 62 75 L 74 78 L 74 86 L 62 88 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 76 76 L 96 82 L 92 92 L 76 88", fill="none", stroke=p2["stroke"], sw=1.2, role="detail", dash="3 2"))
    else:
        els.append(path("M 62 75 L 96 81 L 92 91 L 62 89 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))

    # Spinal canal line + endplate ticks & facet joint
    els.append(line(68, 18, 68, 108, stroke=p["base"], sw=1.2, role="detail", dash="3 2"))
    els.append(line(32, 26, 56, 26, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(line(32, 88, 56, 88, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(circle(66, 58, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))

    if mode == "fusion":
        # Pedicle screws + posterior rod
        els.append(line(38, 34, 86, 34, stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(line(38, 81, 86, 81, stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(line(86, 24, 86, 94, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(circle(86, 34, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(86, 81, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    elif mode == "kyphoplasty":
        els.append(ellipse(44, 34, 11, 7, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(line(52, 34, 96, 24, stroke=p["stroke"], sw=1.4, role="contour"))
    elif mode == "slip":
        els.append(path("M 26 102 L 42 102 " + _arrow_head(42, 102, 1, 0, 4.0), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    return els


def render_tendon_enthesis(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """14. Tendon/ligament collagen crimp & 4-zone fibrocartilaginous enthesis."""
    els: List[str] = []
    mode = str(cfg.get("mode", "enthesis"))  # enthesis, crimp, loaded, tendinosis, rupture, calcific
    amp = float(cfg.get("amp", 4.0))

    if mode == "enthesis":
        # Left: crimped tendon -> uncalcified fibrocartilage -> tidemark -> calcified -> bone (right)
        els.append(rect(16, 26, 96, 76, rx=8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        # Bone zone (right)
        els.append(rect(84, 27, 27, 74, rx=4, fill=TISSUE_WARM, stroke="none"))
        # Calcified fibrocartilage
        els.append(rect(70, 27, 14, 74, fill=p["base"], stroke="none"))
        # Uncalcified fibrocartilage
        els.append(rect(54, 27, 16, 74, fill=p["tint"], stroke="none"))
        # Tidemark wavy vertical line
        els.append(path("M 70 27 Q 67 45 70 64 Q 73 82 70 101", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(line(84, 27, 84, 101, stroke=p["stroke"], sw=1.15, role="detail"))
        # Crimped collagen fibers entering from left
        for y0 in (38, 51, 64, 77, 90):
            els.append(path(_wave_path(18, 69, y0, amp * 0.65, 3.0), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Fibrochondrocytes in columns
        for cy in (40, 56, 72, 88):
            els.append(circle(62, cy, 2.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(circle(77, cy, 2.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    # Pure tendon/ligament fascicle view
    els.append(rect(16, 30, 96, 68, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    eff_amp = 0.7 if mode == "loaded" else amp
    for idx, y0 in enumerate((42, 53, 64, 75, 86)):
        if mode == "rupture" and idx in (1, 2, 3):
            els.append(path(_wave_path(18, 54, y0, eff_amp, 2.2), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
            els.append(path(_wave_path(74, 110, y0, eff_amp, 2.2), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        else:
            els.append(path(_wave_path(18, 110, y0, eff_amp, 4.5, phase=0.2 * idx), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Spindle tenocytes
    for tx, ty in ((34, 47), (64, 58), (92, 70), (46, 80)):
        els.append(ellipse(tx, ty, 4.5, 1.5, fill=p["shade"], stroke="none"))

    if mode == "rupture":
        els.append(ellipse(64, 64, 12, 18, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
    elif mode == "calcific":
        els.append(ellipse(64, 64, 14, 10, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(circle(60, 62, 2.5, fill=p2["base"], stroke="none"))
        els.append(circle(68, 66, 2.2, fill=p2["base"], stroke="none"))
    elif mode == "tendinosis":
        els.append(path("M 46 64 a 18 12 0 1 0 36 0 a 18 12 0 1 0 -36 0", fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail", dash="3 2"))
        els.append(path("M 50 64 Q 58 56 64 66 Q 70 72 78 62", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    elif mode == "loaded":
        els.append(path("M 24 22 L 16 22 " + _arrow_head(16, 22, -1, 0, 3.8), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 104 22 L 112 22 " + _arrow_head(112, 22, 1, 0, 3.8), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


def render_muscle_hierarchy(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """15. Skeletal muscle hierarchy (epimysium -> fascicle -> myofiber -> myofibril)."""
    els: List[str] = []
    mode = str(cfg.get("mode", "telescope"))  # telescope, cross_section, hypertrophy, atrophy, sarcopenia

    if mode == "telescope":
        # Muscle belly (left) telescoping to fascicle (mid) to myofiber/myofibril (right)
        els.append(ellipse(38, 64, 22, 34, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for fx, fy in ((32, 48), (44, 50), (30, 66), (42, 74), (36, 82)):
            els.append(circle(fx, fy, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Telescoping fascicle cylinder
        els.append(rect(44, 48, 34, 32, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(78, 64, 6, 16, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Telescoping myofiber with striations
        els.append(rect(78, 55, 32, 18, rx=4, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        for sx in (84, 90, 96, 102):
            els.append(line(sx, 56, sx, 72, stroke=p2["stroke"], sw=1.1, role="detail"))
        return els

    # Cross-section view (fascicle with myofibers)
    els.append(circle(64, 64, 44, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    r_fiber = 11.5 if mode == "hypertrophy" else (6.2 if mode == "atrophy" else 9.0)
    centers = [(64, 64), (64, 38), (64, 90), (41, 51), (87, 51), (41, 77), (87, 77)]
    for idx, (fx, fy) in enumerate(centers):
        if mode == "sarcopenia" and idx in (2, 4):
            # Fatty adipocyte infiltration
            els.append(circle(fx, fy, 8.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
        else:
            els.append(polygon(regular_polygon_pts(fx, fy, r_fiber, 6, rot_deg=idx * 12), fill=p["base"] if idx % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            # Peripheral myonucleus
            els.append(ellipse(fx + r_fiber * 0.55, fy - r_fiber * 0.35, 2.2, 1.1, fill=p["stroke"], stroke="none"))
    return els


def render_sarcomere(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """16. Sarcomere ultrastructure (Z-disc, A-band, I-band, H-zone, M-line, actin, myosin, titin)."""
    els: List[str] = []
    state = str(cfg.get("state", "relaxed"))  # relaxed, contracted, stretched, rigor, power_stroke, dgc
    highlight = str(cfg.get("highlight", "none"))  # none, a_band, i_band, h_zone

    if state == "dgc":
        # Dystrophin-glycoprotein complex linking actin to sarcolemma & laminin
        els.extend(lipid_bilayer(18, 110, 52, 7.5, p, head_r=2.0, gap_ranges=[(52, 76)], max_heads_per_leaflet=10))
        # Sarcoglycan / dystroglycan transmembrane complex
        els.append(rect(54, 40, 20, 24, rx=4, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Extracellular laminin-211
        els.append(path("M 26 24 Q 64 32 102 24", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(64, 28, 64, 40, stroke=p2["stroke"], sw=1.4, role="contour"))
        # Intracellular rod-shaped dystrophin + F-actin
        els.append(path("M 64 64 L 64 82 L 42 94", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(path("M 22 96 L 106 96", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for ax in (30, 44, 58, 72, 86, 98):
            els.append(circle(ax, 96, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    # Z-disc x positions depend on contraction state
    z_l, z_r = (26.0, 102.0) if state == "contracted" else ((18.0, 110.0) if state == "stretched" else (21.0, 107.0))
    a_l, a_r = 40.0, 88.0
    actin_len = 34.0 if state == "contracted" else (24.0 if state == "stretched" else 30.0)

    # Optional band shading
    if highlight == "a_band":
        els.append(rect(a_l, 22, a_r - a_l, 84, rx=3, fill=p["tint"], stroke="none"))
    elif highlight == "i_band":
        els.append(rect(z_l, 22, a_l - z_l, 84, fill=p["tint"], stroke="none"))
        els.append(rect(a_r, 22, z_r - a_r, 84, fill=p["tint"], stroke="none"))
    elif highlight == "h_zone":
        els.append(rect(55, 22, 18, 84, fill=p2["tint"], stroke="none"))

    # Zigzag Z-discs (alpha-actinin)
    for zx in (z_l, z_r):
        zpts = [(zx + (2.5 if i % 2 else -2.5), 24 + i * 10) for i in range(9)]
        els.append(polyline(zpts, stroke=p["stroke"], sw=1.55, role="contour"))

    # M-line center
    els.append(line(64, 28, 64, 100, stroke=p["shade"], sw=1.35, role="detail", dash="3 2"))

    # Thin actin filaments anchored at Z-discs
    actin_ys = [34, 54, 74, 94]
    actin_cmds = []
    for ay in actin_ys:
        actin_cmds.append(f"M {fmt(z_l + 2)} {fmt(ay)} L {fmt(min(62.0, z_l + actin_len))} {fmt(ay)}")
        actin_cmds.append(f"M {fmt(z_r - 2)} {fmt(ay)} L {fmt(max(66.0, z_r - actin_len))} {fmt(ay)}")
    els.append(path(" ".join(actin_cmds), fill="none", stroke=p["base"], sw=1.45, role="contour"))

    # Thick myosin filaments with cross-bridge heads + titin springs
    myosin_ys = [44, 64, 84]
    xb_cmds = []
    for my in myosin_ys:
        els.append(line(a_l, my, a_r, my, stroke=p2["stroke"], sw=1.65, role="contour"))
        # Titin elastic tethers to Z-discs
        els.append(path(_wave_path(z_l + 2, a_l, my, 1.8, 3.0), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        els.append(path(_wave_path(a_r, z_r - 2, my, 1.8, 3.0), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        # Myosin heads
        tilt = 3.5 if state in ("contracted", "power_stroke") else 1.5
        for hx in (45, 52, 76, 83):
            dir_s = -1.0 if hx < 64 else 1.0
            xb_cmds.append(f"M {fmt(hx)} {fmt(my)} L {fmt(hx + dir_s * tilt)} {fmt(my - 6)}")
            xb_cmds.append(f"M {fmt(hx)} {fmt(my)} L {fmt(hx + dir_s * tilt)} {fmt(my + 6)}")
    els.append(path(" ".join(xb_cmds), fill="none", stroke=p2["base"], sw=1.1, role="detail"))

    if state in ("contracted", "power_stroke"):
        els.append(path("M 26 18 L 42 18 " + _arrow_head(42, 18, 1, 0, 3.4), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(path("M 102 18 L 86 18 " + _arrow_head(86, 18, -1, 0, 3.4), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    return els


def render_triad_ec_coupling(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """17. T-tubule triad with DHPR/RyR1 mechanical coupling & Ca2+ release using svg_kit.lipid_bilayer."""
    els: List[str] = []
    state = str(cfg.get("state", "resting"))  # resting, release, serca_reuptake, mh_leak, uncoupled

    # Top sarcolemma bilayer with central T-tubule gap
    els.extend(lipid_bilayer(16, 112, 24, 5.5, p, head_r=1.8, gap_ranges=[(55, 73)], max_heads_per_leaflet=12))

    # Central T-tubule invagination lumen
    els.append(path("M 56 26 V 92 Q 64 100 72 92 V 26", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path("M 60 26 V 89 Q 64 94 68 89 V 26", fill="none", stroke=p["base"], sw=0.95, role="detail"))

    # Flanking SR terminal cisternae
    els.append(rect(18, 42, 30, 56, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(80, 42, 30, 56, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # DHPR (Cav1.1) on T-tubule & RyR1 foot processes on SR
    for y_ch in (56, 76):
        els.append(rect(53, y_ch - 3.5, 5, 7, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(70, y_ch - 3.5, 5, 7, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        if state != "uncoupled":
            els.append(rect(46, y_ch - 4.5, 7, 9, rx=2, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
            els.append(rect(75, y_ch - 4.5, 7, 9, rx=2, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))

    # Ca2+ ions inside SR or released into myoplasm
    if state in ("release", "mh_leak"):
        for cx_i, cy_i in ((52, 102), (60, 106), (68, 105), (76, 102), (44, 104), (84, 104)):
            els.append(circle(cx_i, cy_i, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(path("M 48 84 L 48 98 M 80 84 L 80 98", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif state == "serca_reuptake":
        # SERCA2a pumps at bottom of SR cisternae
        els.append(ellipse(33, 98, 6, 4, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
        els.append(ellipse(95, 98, 6, 4, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="contour"))
        els.append(path("M 33 110 L 33 94 " + _arrow_head(33, 94, 0, -1, 3.4), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(path("M 95 110 L 95 94 " + _arrow_head(95, 94, 0, -1, 3.4), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    else:
        for cx_i, cy_i in ((28, 58), (36, 72), (30, 84), (92, 58), (100, 72), (94, 84)):
            els.append(circle(cx_i, cy_i, 2.1, fill=p2["tint"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


def render_nmj(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """18. Neuromuscular junction (axon bouton, ACh vesicles, junctional folds with lipid_bilayer, nAChRs)."""
    els: List[str] = []
    state = str(cfg.get("state", "healthy"))  # healthy, mg, lems, botulinum, ache_inhib, denervated

    # Motor axon terminal bouton
    if state != "denervated":
        bouton_d = "M 56 16 L 56 26 C 34 28 32 58 64 58 C 96 58 94 28 72 26 L 72 16"
        els.append(path(bouton_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Synaptic vesicles (ACh)
        ves_pos = [(50, 42), (64, 38), (78, 42), (56, 51), (72, 51)]
        for vx, vy in ves_pos:
            els.append(circle(vx, vy, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
        if state == "botulinum":
            # Cleaved SNARE X marks at active zone
            els.append(path("M 53 55 L 59 61 M 59 55 L 53 61 M 69 55 L 75 61 M 75 55 L 69 61", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        elif state == "lems":
            # Anti-VGCC Y-antibodies on presynaptic side
            els.append(path("M 32 40 L 38 44 M 32 48 L 38 44 L 44 44", fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
            els.append(path("M 96 40 L 90 44 M 96 48 L 90 44 L 84 44", fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        else:
            # Released ACh molecules in synaptic cleft
            for ax, ay in ((50, 64), (60, 66), (70, 64), (78, 67)):
                els.append(circle(ax, ay, 1.7, fill=p2["base"], stroke="none"))

    # Postsynaptic sarcolemma with lipid_bilayer + junctional folds
    els.extend(lipid_bilayer(16, 112, 82, 5.5, p, curve=6.0 if state != "mg" else 2.0, head_r=1.8, max_heads_per_leaflet=12))

    # Junctional fold invaginations
    if state != "mg":
        els.append(path("M 36 86 V 104 Q 40 109 44 104 V 87 M 60 88 V 106 Q 64 111 68 106 V 88 M 84 86 V 104 Q 88 109 92 104 V 87", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))

    # Clustered nAChR channels on crests
    rec_xs = [48, 76] if state == "mg" else [32, 48, 64, 80, 96]
    for rx_c in rec_xs:
        els.append(rect(rx_c - 2.6, 73, 5.2, 8.5, rx=1.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    if state == "mg":
        # Autoantibodies crosslinking/depleting nAChRs
        els.append(path("M 48 63 L 48 72 M 44 59 L 48 63 L 52 59 M 76 63 L 76 72 M 72 59 L 76 63 L 80 59", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


# =============================================================================
# ARCHETYPE RENDERERS 19 - 36 (MUSCLE SPECIALIZED, DERMATOLOGY & WOUND HEALING)
# =============================================================================


def render_proprioceptor(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """19. Muscle spindle (nuclear bag/chain, Ia annulospiral, gamma motor) & Golgi tendon organ."""
    els: List[str] = []
    kind = str(cfg.get("kind", "spindle"))  # spindle, gto, stretch_active, gamma_coact

    if kind == "gto":
        # Interwoven collagen bundles in fusiform capsule + Ib sensory branches
        els.append(path("M 16 64 Q 64 26 112 64 Q 64 102 16 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for y0 in (52, 60, 68, 76):
            els.append(path(_wave_path(18, 110, y0, 3.0, 2.5), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        # Ib afferent entering from top and arborizing
        els.append(path("M 64 18 L 64 48 L 46 60 M 64 48 L 82 60 M 64 48 L 64 74 L 50 70 M 64 74 L 78 70", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        for bx, by in ((46, 60), (82, 60), (50, 70), (78, 70)):
            els.append(circle(bx, by, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        return els

    # Fusiform muscle spindle capsule
    els.append(path("M 16 64 C 34 30 94 30 112 64 C 94 98 34 98 16 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Nuclear bag fiber (top) + nuclear chain fiber (bottom)
    els.append(path("M 20 56 L 52 56 Q 64 48 76 56 L 108 56 L 108 60 L 76 60 Q 64 66 52 60 L 20 60 Z", fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(rect(20, 69, 88, 5, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    # Nuclei cluster in bag & row in chain
    for nx, ny in ((60, 56), (64, 54), (68, 56), (64, 59)):
        els.append(circle(nx, ny, 1.8, fill=WHITE_LUMEN, stroke="none"))
    for nx in (54, 60, 66, 72):
        els.append(circle(nx, 71.5, 1.6, fill=WHITE_LUMEN, stroke="none"))
    # Group Ia annulospiral sensory winding
    els.append(path("M 64 18 L 64 46 M 56 50 Q 60 66 56 76 M 62 50 Q 66 66 62 76 M 68 50 Q 72 66 68 76", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    # Gamma motor axons to polar ends
    if kind in ("gamma_coact", "spindle"):
        els.append(path("M 32 22 L 32 54 M 96 22 L 96 54", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(circle(32, 54, 2.2, fill=p["stroke"], stroke="none"))
        els.append(circle(96, 54, 2.2, fill=p["stroke"], stroke="none"))
    if kind == "stretch_active":
        els.append(path("M 24 102 L 16 102 " + _arrow_head(16, 102, -1, 0, 3.8), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 104 102 L 112 102 " + _arrow_head(112, 102, 1, 0, 3.8), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    return els


def render_muscle_fiber_satellite(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """20. Muscle fiber types (I, IIa, IIx mosaic) & Pax7+ satellite cell activation/myogenesis."""
    els: List[str] = []
    mode = str(cfg.get("mode", "satellite_quiescent"))  # fiber_mosaic, type_i, type_iix, satellite_quiescent, satellite_active, myotube

    if mode in ("fiber_mosaic", "type_i", "type_iix"):
        els.append(rect(18, 18, 92, 92, rx=12, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        cells = [
            (40, 40, 14, 0), (68, 38, 13, 1), (92, 42, 12, 2),
            (36, 68, 13, 2), (64, 65, 15, 0), (92, 68, 12, 1),
            (42, 92, 12, 1), (70, 92, 13, 2), (92, 92, 11, 0),
        ]
        for cx, cy, r, ftype in cells:
            if mode == "type_i":
                fill_c = p["shade"] if ftype != 2 else p["base"]
            elif mode == "type_iix":
                fill_c = p["tint"] if ftype != 0 else p["base"]
            else:
                fill_c = p["shade"] if ftype == 0 else (p["base"] if ftype == 1 else p["tint"])
            els.append(polygon(regular_polygon_pts(cx, cy, r, 6, rot_deg=15), fill=fill_c, stroke=p["stroke"], sw=1.15, role="contour"))
        # Perimysial capillaries
        for kx, ky in ((54, 48), (78, 52), (50, 80), (80, 80)):
            els.append(circle(kx, ky, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        return els

    # Longitudinal myofiber with basal lamina & satellite cell niche
    els.append(rect(16, 46, 96, 44, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Basal lamina sheath arching over satellite cell
    els.append(path("M 16 42 L 42 42 Q 64 20 86 42 L 112 42", fill="none", stroke=p["shade"], sw=1.25, role="detail", dash="3 2"))
    # Myofiber striations
    for sx in (26, 38, 50, 62, 74, 86, 98):
        els.append(line(sx, 48, sx, 88, stroke=p["base"], sw=0.95, role="detail"))
    # Peripheral myonuclei
    els.append(ellipse(32, 83, 5.5, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(ellipse(94, 83, 5.5, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))

    if mode == "satellite_quiescent":
        els.append(ellipse(64, 39, 13, 6.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 39, 6.5, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif mode == "satellite_active":
        # Dividing myoblasts proliferating in niche
        els.append(ellipse(54, 36, 9.5, 6.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(circle(54, 36, 3.2, fill=p2["base"], stroke="none"))
        els.append(ellipse(74, 36, 9.5, 6.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(circle(74, 36, 3.2, fill=p2["base"], stroke="none"))
        els.append(path("M 64 20 L 64 28 " + _arrow_head(64, 28, 0, 1, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    else:  # myotube fusion
        els.append(rect(28, 26, 72, 16, rx=8, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        for nx in (44, 64, 84):
            els.append(circle(nx, 34, 3.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(path("M 64 43 L 64 52 " + _arrow_head(64, 52, 0, 1, 3.4), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    return els


def render_cardiac_smooth_muscle(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """21. Cardiac branched cardiomyocytes with intercalated discs OR visceral/vascular smooth muscle."""
    els: List[str] = []
    kind = str(cfg.get("kind", "cardiac"))  # cardiac, intercalated_zoom, smooth_relaxed, smooth_contracted

    if kind == "intercalated_zoom":
        # Step-like intercalated disc between two cardiomyocytes (desmosome, fascia adherens, gap junction)
        els.append(path("M 18 22 H 58 V 44 H 68 V 68 H 58 V 90 H 68 V 106 H 18 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 110 22 H 64 V 44 H 74 V 68 H 64 V 90 H 74 V 106 H 110 Z", fill=p2["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Desmosome plaques (vertical risers)
        els.append(rect(55, 29, 12, 7, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(55, 74, 12, 7, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Connexin-43 gap junction channels (horizontal step)
        for gx in (60, 65, 70):
            els.append(line(gx, 41, gx, 47, stroke=p2["stroke"], sw=1.4, role="contour"))
            els.append(line(gx, 65, gx, 71, stroke=p2["stroke"], sw=1.4, role="contour"))
        # Myofilaments anchoring into adherens junctions
        for fy in (32, 56, 78, 98):
            els.append(line(22, fy, 52, fy, stroke=p["shade"], sw=1.0, role="detail"))
            els.append(line(76, fy, 106, fy, stroke=p["shade"], sw=1.0, role="detail"))
        return els

    if kind in ("smooth_relaxed", "smooth_contracted"):
        # Spindle-shaped uninucleated smooth muscle cells with dense bodies
        contracted = kind == "smooth_contracted"
        ys = [36, 64, 92]
        for idx, yc in enumerate(ys):
            w = 34.0 if contracted else 45.0
            h = 13.0 if contracted else 9.5
            x_off = 4.0 if idx % 2 else -4.0
            cx = 64.0 + x_off
            d = f"M {fmt(cx - w)} {fmt(yc)} Q {fmt(cx)} {fmt(yc - h * 1.6)} {fmt(cx + w)} {fmt(yc)} Q {fmt(cx)} {fmt(yc + h * 1.6)} {fmt(cx - w)} {fmt(yc)} Z"
            els.append(path(d, fill=p["tint"] if idx != 1 else p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            # Central cigar/corkscrew nucleus
            if contracted:
                els.append(path(_wave_path(cx - 10, cx + 10, yc, 2.2, 2.0, steps=12), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
            else:
                els.append(ellipse(cx, yc, 9.0, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
            # Dense bodies + oblique lattice
            for dx_b in (-18, 18):
                els.append(circle(cx + dx_b, yc, 1.8, fill=p["stroke"], stroke="none"))
        return els

    # Branched cardiac myofibers with central nuclei & step intercalated discs
    els.append(path("M 18 28 H 110 V 50 H 78 L 68 62 H 110 V 84 H 18 V 62 H 50 L 60 50 H 18 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Striations
    for sx in (26, 36, 46, 82, 92, 102):
        els.append(line(sx, 30, sx, 48, stroke=p["base"], sw=0.9, role="detail"))
        els.append(line(sx, 64, sx, 82, stroke=p["base"], sw=0.9, role="detail"))
    # Central oval nuclei
    els.append(ellipse(40, 39, 6.5, 3.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(ellipse(86, 73, 6.5, 3.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Step-like intercalated discs
    els.append(path("M 56 28 V 36 H 60 V 44 H 56 V 50", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    els.append(path("M 72 62 V 70 H 76 V 78 H 72 V 84", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    return els


def render_skin_strata(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """22. Skin histology (epidermis 5 strata, undulating dermal papillae, dermis, hypodermis)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "thick_skin"))  # thick_skin, thin_skin, photoaged, epidermis_zoom, hypodermis
    highlight = str(cfg.get("highlight", "none"))

    # Outer histology block
    els.append(rect(16, 18, 96, 92, rx=7, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))

    # Stratum corneum (top basket-weave flakes)
    sc_h = 15.0 if kind == "thick_skin" else 9.0
    els.append(rect(17, 19, 94, sc_h, rx=3, fill=p["base"] if highlight == "corneum" else TISSUE_WARM, stroke="none"))
    els.append(path(f"M 19 {fmt(19 + sc_h * 0.45)} Q 42 {fmt(16 + sc_h * 0.45)} 64 {fmt(19 + sc_h * 0.45)} Q 86 {fmt(22 + sc_h * 0.45)} 109 {fmt(19 + sc_h * 0.45)}", fill="none", stroke=p["shade"], sw=0.95, role="detail"))

    # Epidermis body + undulating dermal-epidermal junction (rete ridges)
    dej_y = 54.0 if kind != "epidermis_zoom" else 84.0
    amp = 2.0 if kind == "photoaged" else 7.5
    dej_d = _wave_path(17, 111, dej_y, amp, 3.0)
    epi_d = f"M 17 {fmt(19 + sc_h)} L 111 {fmt(19 + sc_h)} L 111 {fmt(dej_y)} " + " ".join(
        f"L {fmt(111 - (i / 24) * 94)} {fmt(dej_y + amp * math.sin(2.0 * math.pi * 3.0 * (1.0 - i / 24)))}"
        for i in range(1, 25)
    ) + " Z"
    els.append(path(epi_d, fill=p["tint"], stroke="none"))
    els.append(path(dej_d, fill="none", stroke=p["stroke"], sw=1.4, role="contour"))

    # Granular layer dots (keratohyalin)
    for gx in (26, 40, 54, 68, 82, 96):
        els.append(circle(gx, 22 + sc_h, 1.5, fill=p["stroke"], stroke="none"))

    # Basal cuboidal keratinocytes along DEJ
    for bx in (25, 39, 53, 67, 81, 95):
        u = (bx - 17.0) / 94.0
        by = dej_y + amp * math.sin(2.0 * math.pi * 3.0 * u) - 4.0
        els.append(circle(bx, clamp(by, 24, 104), 2.5, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    if kind != "epidermis_zoom":
        # Papillary & reticular dermis collagen bundles + capillary loops
        els.append(path("M 22 72 Q 44 66 66 73 Q 88 78 106 71 M 22 82 Q 48 86 74 79 Q 92 76 106 83", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        if kind == "photoaged":
            # Fragmented solar elastosis tangles
            els.append(path("M 30 68 Q 36 62 42 70 M 56 72 Q 62 64 68 74 M 82 68 Q 88 62 94 70", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        else:
            # Papillary capillary loop
            els.append(path("M 48 84 V 58 Q 52 52 56 58 V 84", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        # Hypodermis adipocytes at bottom
        els.append(rect(17, 90, 94, 19, rx=3, fill=p2["tint"], stroke="none"))
        for ax in (28, 44, 60, 76, 92):
            els.append(circle(ax, 100, 6.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))
    return els


def render_skin_barrier(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """23. Epidermal brick-and-mortar barrier, ceramide lipid lamellae (lipid_bilayer), TEWL."""
    els: List[str] = []
    disrupted = bool(cfg.get("disrupted", False))
    show_tewl = bool(cfg.get("tewl", False))
    show_permeation = bool(cfg.get("permeation", False))

    # Brick-and-mortar corneocytes (top & bottom rows)
    rows = [(26, [20, 56, 90]), (86, [20, 56, 90])]
    for ry, xs in rows:
        for idx, rx_c in enumerate(xs):
            w = 28 if idx < 2 else 22
            if disrupted and ry == 26 and idx == 1:
                # Cracked/shedding corneocyte
                els.append(rect(rx_c + 2, ry - 4, w - 4, 16, rx=3, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
            else:
                els.append(rect(rx_c, ry, w, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
                els.append(line(rx_c + 5, ry + 8, rx_c + w - 5, ry + 8, stroke=p["shade"], sw=0.9, role="detail"))

    # Intercellular ceramide/cholesterol/FFA lipid bilayer mortar
    gaps = [(54, 74)] if disrupted else ()
    els.extend(lipid_bilayer(18, 110, 64, 7.5, p, head_r=1.9, gap_ranges=gaps, max_heads_per_leaflet=12))

    # Corneodesmosome rivets
    for dx_r in (34, 96):
        els.append(line(dx_r, 42, dx_r, 54, stroke=p["stroke"], sw=1.35, role="detail"))
        els.append(line(dx_r, 74, dx_r, 86, stroke=p["stroke"], sw=1.35, role="detail"))

    if show_tewl:
        # Upward water evaporation arrows
        if disrupted:
            els.append(path("M 64 84 L 64 18 " + _arrow_head(64, 18, 0, -1, 4.0), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
            els.append(path("M 56 80 L 56 26 " + _arrow_head(56, 26, 0, -1, 3.4), fill="none", stroke=p2["base"], sw=1.15, role="detail"))
        else:
            # Deflected TEWL arrow
            els.append(path("M 64 84 L 64 74 Q 64 68 74 72", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    if show_permeation:
        # Transdermal molecule pathway zig-zagging through lipid mortar
        els.append(path("M 52 18 L 52 52 L 76 52 L 76 82 L 64 108 " + _arrow_head(64, 108, -0.4, 1, 3.6), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(52, 20, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    return els


def render_hair_follicle(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """24. Hair follicle cycle (anagen, catagen, telogen, miniaturized, alopecia areata)."""
    els: List[str] = []
    phase = str(cfg.get("phase", "anagen"))  # anagen, catagen, telogen, miniaturized, areata, folliculitis

    # Skin surface epidermis line
    els.append(rect(16, 28, 96, 10, rx=3, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.35, role="contour"))

    bulb_y = 96.0 if phase == "anagen" else (76.0 if phase == "catagen" else (62.0 if phase in ("telogen", "miniaturized") else 92.0))
    width = 6.5 if phase == "miniaturized" else 11.5

    # Outer & inner root sheath pouch
    sheath_d = (
        f"M {fmt(64 - width)} 38 L {fmt(64 - width)} {fmt(bulb_y - 10)} "
        f"C {fmt(64 - width - 6)} {fmt(bulb_y + 10)} {fmt(64 + width + 6)} {fmt(bulb_y + 10)} {fmt(64 + width)} {fmt(bulb_y - 10)} "
        f"L {fmt(64 + width)} 38"
    )
    els.append(path(sheath_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Hair shaft emerging above epidermis
    shaft_w = 2.6 if phase == "miniaturized" else 4.5
    els.append(rect(64 - shaft_w * 0.5, 16, shaft_w, bulb_y - 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))

    # Dermal papilla cup at base
    dp_y = bulb_y + 2.0 if phase != "telogen" else bulb_y + 16.0
    els.append(ellipse(64, clamp(dp_y, 38, 106), 6.2, 4.8, fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    if phase == "catagen":
        # Regressing epithelial strand connecting bulb to dermal papilla
        els.append(line(64, bulb_y + 2, 64, 98, stroke=p["stroke"], sw=1.3, role="detail", dash="2 2"))
        els.append(ellipse(64, 102, 5.5, 4.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="contour"))

    # Sebaceous gland lobule + bulge stem cells + arrector pili muscle
    els.append(ellipse(45, 50, 8.5, 6.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(line(75, 56, 98, 38, stroke=p2["stroke"], sw=1.45, role="contour"))
    # Bulge stem cell cluster
    for by in (54, 59, 64):
        els.append(circle(64 + width - 1.5, by, 2.0, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    if phase == "areata":
        # Peribulbar CD8+ T-cell "swarm of bees"
        for tx, ty in ((44, 88), (46, 98), (54, 106), (74, 106), (82, 98), (84, 88)):
            els.append(circle(tx, ty, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    elif phase == "folliculitis":
        # Pustule at follicular ostium
        els.append(ellipse(64, 30, 14, 9, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        for px, py in ((58, 29), (64, 27), (70, 30)):
            els.append(circle(px, py, 1.8, fill=p2["base"], stroke="none"))
    return els


def render_skin_appendages(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """25. Cutaneous glands (eccrine, sebaceous, apocrine) & mechanoreceptors (Meissner, Pacinian, Merkel, nail)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "eccrine"))  # eccrine, sebaceous, pacinian, meissner, merkel, nail

    if kind == "pacinian":
        # Concentric onion-skin lamellated Pacinian corpuscle + central axon & capsule nuclei
        for k, (rx, ry) in enumerate(((42, 32), (35, 26), (28, 20), (21, 14), (14, 9))):
            els.append(ellipse(64, 62, rx, ry, fill=p["tint"] if k == 0 else "none", stroke=p["stroke"] if k == 0 else p["shade"], sw=1.45 if k == 0 else 1.0, role="contour" if k == 0 else "detail"))
        els.append(line(64, 62, 64, 110, stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 62, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))
        els.append(circle(40, 48, 1.8, fill=p["shade"], stroke="none"))
        els.append(circle(88, 76, 1.8, fill=p["shade"], stroke="none"))
        return els

    if kind == "meissner":
        # Dermal papilla housing stacked Schwann lamellae & spiraling A-beta axon
        els.append(path("M 22 44 Q 64 14 106 44", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 64, 18, 28, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for ly in (46, 54, 62, 70, 78):
            els.append(ellipse(64, ly, 12, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 64 110 V 88 Q 52 78 74 70 Q 52 62 74 54 Q 56 46 64 42", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        return els

    if kind == "nail":
        # Sagittal nail unit (nail plate, matrix, lunula, nail bed, distal phalanx, capillary)
        els.append(path("M 18 66 Q 58 60 108 66 L 108 98 Q 64 104 18 98 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        # Nail plate + hyponychium
        els.append(path("M 36 56 Q 72 48 110 56 L 110 64 Q 72 56 36 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 59 Q 72 53 106 59", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        # Proximal nail fold & matrix
        els.append(path("M 18 52 L 50 52 Q 44 62 34 62 L 18 62 Z", fill=TISSUE_WARM, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(42, 62, 9, 4.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail"))
        # Distal phalanx bone inside finger + nail bed capillaries
        els.append(rect(24, 76, 62, 14, rx=6, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="contour"))
        els.append(line(56, 68, 96, 68, stroke=p2["base"], sw=1.05, role="detail", dash="3 2"))
        els.append(circle(98, 78, 2.2, fill=p["base"], stroke="none"))
        return els

    if kind == "sebaceous":
        # Multilobular acinar holocrine gland emptying into pilosebaceous canal
        els.append(rect(16, 20, 96, 10, rx=3, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(58, 20, 12, 84, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        for lx, ly, lr in ((42, 54, 12), (34, 68, 11), (46, 76, 11), (86, 56, 12), (92, 70, 11)):
            els.append(circle(lx, ly, lr, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(lx, ly, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.85, role="detail"))
        return els

    # Eccrine coiled sweat gland with straight dermal duct & spiral intraepidermal acrosyringium
    els.append(rect(16, 22, 96, 14, rx=3, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(18, 29, 110, 29, stroke=p["shade"], sw=0.9, role="detail"))
    els.append(path("M 64 20 Q 58 26 64 31 Q 70 35 64 40 L 64 68", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Coiled secretory glomerulus in deep dermis + myoepithelial cells & capillary
    els.append(circle(64, 86, 20, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path("M 52 80 C 48 70 76 70 76 82 C 76 94 50 96 52 86 C 54 78 72 80 70 92 C 68 100 56 100 58 94", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    for sx, sy in ((50, 72), (78, 72), (48, 94), (80, 94)):
        els.append(circle(sx, sy, 2.0, fill=p["base"], stroke="none"))
    return els


def render_melanocyte_unit(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """26. Epidermal melanin unit (dendritic melanocyte, melanosome transfer, supranuclear caps)."""
    els: List[str] = []
    state = str(cfg.get("state", "normal"))  # normal, tanning, vitiligo, albinism, melasma

    # Basement membrane
    els.append(path(_wave_path(16, 112, 98, 2.5, 3.0), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Surrounding keratinocytes (basal & spinous rows)
    k_pos = [(30, 82), (98, 82), (34, 52), (64, 42), (94, 52), (48, 26), (80, 26)]
    for kx, ky in k_pos:
        els.append(polygon(regular_polygon_pts(kx, ky, 11.5, 6, rot_deg=30), fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(kx, ky + 1.5, 3.4, fill=p["tint"], stroke=p["shade"], sw=0.9, role="detail"))
        # Supranuclear melanin cap (absent in vitiligo/albinism)
        if state not in ("vitiligo", "albinism"):
            cap_sw = 1.6 if state in ("tanning", "melasma") else 1.25
            els.append(path(f"M {fmt(kx - 4.5)} {fmt(ky - 1.5)} Q {fmt(kx)} {fmt(ky - 6.5)} {fmt(kx + 4.5)} {fmt(ky - 1.5)}", fill="none", stroke=p2["stroke"], sw=cap_sw, role="contour"))

    if state == "vitiligo":
        # Absent melanocyte + attacking CD8+ T-cell
        els.append(path("M 55 82 a 9 9 0 1 0 18 0 a 9 9 0 1 0 -18 0", fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3 2"))
        els.append(circle(64, 82, 5.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
    else:
        # Basal dendritic melanocyte body + arborizing dendrites
        els.append(ellipse(64, 84, 10.5, 8.0, fill=p2["tint"] if state != "albinism" else WHITE_LUMEN, stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 84, 3.5, fill=p2["base"] if state != "albinism" else p["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # Dendrites reaching into spinous keratinocytes
        els.append(path("M 56 79 L 40 60 M 64 76 L 64 52 M 72 79 L 88 60 M 54 84 L 40 82 M 74 84 L 88 82", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # Melanosome granules trafficking along dendrites
        if state != "albinism":
            for mx, my in ((48, 70), (64, 64), (80, 70), (54, 74), (74, 74)):
                els.append(circle(mx, my, 1.8, fill=p2["stroke"], stroke="none"))
    if state == "melasma":
        # Dermal melanophages below basement membrane
        for dx, dy in ((42, 106), (64, 108), (86, 106)):
            els.append(ellipse(dx, dy, 5.5, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


def render_uv_dna_lesion(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """27. UV-induced CPD / (6-4)PP DNA photolesions & NER using svg_kit.bdna_helix."""
    els: List[str] = []
    mode = str(cfg.get("mode", "cpd"))  # cpd, pp64, oxidative, ner_excision, xp_defect, photolyase

    # B-DNA helix across canvas
    els.extend(bdna_helix(20, 74, 108, 74, amp=13.0, turns=2.3, p=p, n_rungs=12, sw=1.45))

    # Incoming UV photon wavelets from top-left
    if mode in ("cpd", "pp64", "oxidative"):
        els.append(path("M 24 18 L 32 28 L 28 31 L 42 48 " + _arrow_head(42, 48, 0.7, 0.8, 3.8), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 16 L 50 26 L 46 29 L 58 46 " + _arrow_head(58, 46, 0.7, 0.8, 3.8), fill="none", stroke=p2["base"], sw=1.25, role="detail"))

    if mode == "cpd":
        # Cyclobutane pyrimidine dimer 4-membered ring bridge between adjacent T=T
        els.append(rect(57, 56, 14, 12, rx=2, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(rect(61, 59, 6, 6, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif mode == "pp64":
        # (6-4) photoproduct severe helix distortion bulge
        els.append(path("M 52 60 Q 64 42 76 60", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(polygon([(58, 54), (64, 47), (70, 54), (64, 61)], fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))
    elif mode == "oxidative":
        # UVA 8-oxo-dG ROS burst
        els.append(circle(64, 62, 7.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 62, 4.0, 5), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    elif mode == "ner_excision":
        # TFIIH/XPF/XPG NER bubble + dual incision scissor marks + excised oligo
        els.append(ellipse(64, 54, 18, 9, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(path("M 46 44 L 46 58 M 82 44 L 82 58", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        els.append(path("M 54 34 Q 64 24 74 34 " + _arrow_head(74, 34, 1, 0.8, 3.6), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(46, 44, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(circle(82, 44, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    elif mode == "xp_defect":
        # Blocked NER complex
        els.append(rect(57, 56, 14, 12, rx=2, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 50 26 L 78 46 M 78 26 L 50 46", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        els.append(circle(46, 36, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(82, 36, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    else:  # photolyase
        els.append(ellipse(64, 54, 16, 11, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 36 22 L 54 44 " + _arrow_head(54, 44, 0.8, 0.9, 3.6), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(60, 54, 2.6, fill=p2["base"], stroke="none"))
        els.append(circle(68, 54, 2.6, fill=p["base"], stroke="none"))
    return els


def render_inflammatory_dermatosis(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """28. Dermatopathology (psoriasis acanthosis/parakeratosis/Munro microabscess vs atopic spongiosis)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "psoriasis"))  # psoriasis, atopic, contact, lichen_planus, urticaria

    els.append(rect(16, 20, 96, 90, rx=7, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))

    if kind == "psoriasis":
        # Thick parakeratotic scale with retained nuclei
        els.append(rect(17, 21, 94, 13, rx=3, fill=TISSUE_WARM, stroke=p["stroke"], sw=1.1, role="detail"))
        for nx in (28, 46, 64, 82, 98):
            els.append(ellipse(nx, 27, 3.5, 1.3, fill=p["stroke"], stroke="none"))
        # Munro microabscess (neutrophil pocket in stratum corneum)
        els.append(ellipse(64, 29, 12, 5.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
        for mx in (58, 64, 70):
            els.append(circle(mx, 29, 1.8, fill=p2["base"], stroke="none"))
        # Elongated club-shaped acanthotic rete ridges (test-tube shape)
        rete_d = (
            "M 17 34 L 111 34 L 111 86 "
            "C 104 94 94 94 92 80 L 90 52 C 88 46 80 46 78 52 L 76 82 "
            "C 74 96 60 96 58 82 L 56 52 C 54 46 46 46 44 52 L 42 82 "
            "C 40 96 26 96 24 82 L 17 62 Z"
        )
        els.append(path(rete_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Dilated tortuous papillary capillaries
        for cx_v in (50, 84):
            els.append(path(f"M {cx_v - 2} 106 V 58 Q {cx_v} 52 {cx_v + 2} 58 V 106", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
    elif kind in ("atopic", "contact"):
        # Disrupted stratum corneum with allergen entry + spongiotic edema vesicles
        els.append(path("M 17 34 H 46 L 52 24 H 76 L 82 34 H 111", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 17 66 Q 40 58 64 66 Q 88 74 111 66", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Spongiotic intercellular edema bubbles
        for sx, sy, sr in ((36, 48, 5.2), (56, 52, 6.2), (76, 46, 5.5), (92, 54, 4.8)):
            els.append(circle(sx, sy, sr, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, role="detail"))
        # Allergen / hapten arrows penetrating top
        els.append(path("M 64 15 L 64 34 " + _arrow_head(64, 34, 0, 1, 3.6), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # Dermal Th2 / eosinophil infiltrate
        for ix, iy in ((34, 84), (52, 88), (70, 84), (88, 90), (62, 98)):
            els.append(circle(ix, iy, 3.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif kind == "lichen_planus":
        # Saw-tooth rete ridges + dense band-like lymphocytic infiltrate at DEJ
        els.append(path("M 17 34 L 111 34 L 111 66 L 94 82 L 78 60 L 64 82 L 50 60 L 34 82 L 17 66 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for lx in (24, 34, 44, 54, 64, 74, 84, 94, 102):
            els.append(circle(lx, 88 + (3 if lx % 20 == 4 else -3), 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    else:  # urticaria dermal edema + degranulating mast cells
        els.append(path("M 17 44 Q 64 26 111 44", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 30 72 a 34 22 0 1 0 68 0 a 34 22 0 1 0 -68 0", fill=p2["tint"], stroke=p2["base"], sw=1.1, role="detail", dash="3 2"))
        for mx, my in ((46, 72), (64, 68), (82, 74)):
            els.append(circle(mx, my, 4.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
            els.append(circle(mx + 6, my - 5, 1.4, fill=p2["stroke"], stroke="none"))
    return els


def render_melanoma_invasion(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """29. Melanoma Clark/Breslow staging, nevus, BCC palisading, SCC keratin pearl."""
    els: List[str] = []
    stage = str(cfg.get("stage", "clark_3"))  # nevus, clark_1, clark_2, clark_3, clark_4, clark_5, bcc, scc

    # Skin layers (epidermis, papillary dermis, reticular dermis, subcutis)
    els.append(rect(16, 18, 96, 92, rx=7, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(17, 19, 94, 22, rx=3, fill=p["tint"], stroke="none"))
    els.append(line(17, 41, 111, 41, stroke=p["stroke"], sw=1.3, role="contour"))  # DEJ
    els.append(line(17, 64, 111, 64, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))  # Papillary/reticular
    els.append(line(17, 90, 111, 90, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))  # Subcutis

    depth_map = {"nevus": 39, "clark_1": 38, "clark_2": 54, "clark_3": 64, "clark_4": 82, "clark_5": 102}

    if stage == "bcc":
        # Basaloid tumor lobule with peripheral palisading + clefting
        els.append(ellipse(64, 62, 24, 18, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        for ang_d in range(0, 360, 36):
            a = math.radians(ang_d)
            els.append(ellipse(64 + 19 * math.cos(a), 62 + 13 * math.sin(a), 2.8, 1.5, fill=p2["base"], stroke="none", transform=f"rotate({ang_d} {fmt(64 + 19 * math.cos(a))} {fmt(62 + 13 * math.sin(a))})"))
    elif stage == "scc":
        # Invasive squamous nest with concentric keratin pearl
        els.append(path("M 42 41 C 36 68 50 86 64 84 C 78 86 92 68 86 41 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        for kr in (11, 7.5, 4):
            els.append(circle(64, 64, kr, fill=p["tint"] if kr == 11 else "none", stroke=p2["stroke"], sw=1.1, role="detail"))
    else:
        max_y = depth_map.get(stage, 64)
        # Asymmetric pigmented lesion dome + invasive vertical growth nest
        els.append(path(f"M 36 30 Q 64 14 92 30 L 86 41 L 42 41 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(circle(54, 32, 2.2, fill=p2["tint"], stroke="none"))
        els.append(circle(72, 33, 2.2, fill=p2["tint"], stroke="none"))
        if max_y > 41:
            els.append(path(f"M 46 41 C 42 {fmt(max_y)} 86 {fmt(max_y)} 82 41 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
            for ny in range(48, int(max_y) - 3, 12):
                els.append(circle(58, ny, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
                els.append(circle(71, ny + 2, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        # Breslow thickness caliper bracket on right
        els.append(path(f"M 100 26 H 105 V {fmt(max_y)} H 100", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    return els


def render_blistering_dermatosis(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """30. Autoimmune blistering (pemphigus vulgaris suprabasal split vs bullous pemphigoid subepidermal bulla)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "pemphigoid"))  # pemphigoid, pemphigus_vulgaris, pemphigus_foliaceus, eb_dystrophic

    # Dermal base
    els.append(rect(16, 74, 96, 36, rx=5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))

    if kind == "pemphigoid":
        # Tense subepidermal bulla lifting full intact epidermis off basement membrane
        els.append(path("M 16 74 L 24 74 C 30 28 98 28 104 74 L 112 74", fill=p2["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 24 64 C 34 22 94 22 104 64", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        # Cleaved hemidesmosomes along floor
        for hx in (36, 50, 64, 78, 92):
            els.append(line(hx, 71, hx, 76, stroke=p2["stroke"], sw=1.35, role="detail"))
        # Eosinophils in blister cavity
        for ex, ey in ((50, 56), (64, 52), (78, 58)):
            els.append(circle(ex, ey, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    elif kind == "pemphigus_vulgaris":
        # Suprabasal acantholytic split leaving "row of tombstones" basal keratinocytes
        els.append(path("M 16 56 L 26 56 C 34 26 94 26 102 56 L 112 56", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Row of tombstone basal cells still attached to basement membrane
        for bx in (26, 38, 50, 62, 74, 86, 98):
            els.append(rect(bx - 3.5, 62, 7, 12, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Rounded floating acantholytic Tzanck cells
        for tx, ty in ((52, 46), (64, 42), (76, 48)):
            els.append(circle(tx, ty, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="detail"))
    elif kind == "pemphigus_foliaceus":
        # Superficial subcorneal fragile split + intact granular/spinous cells
        els.append(rect(16, 48, 96, 26, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 22 48 C 36 26 92 26 106 48", fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 48 34 L 58 28 L 68 34 L 80 29", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        for cx_c in (34, 54, 74, 94):
            els.append(circle(cx_c, 61, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    else:  # eb_dystrophic (sub-lamina densa split)
        els.append(path("M 16 70 L 26 70 C 34 32 94 32 102 70 L 112 70", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 28 76 L 100 76", fill="none", stroke=p2["stroke"], sw=1.35, role="detail", dash="3 2"))
        for ax in (40, 56, 72, 88):
            els.append(path(f"M {ax} 78 L {ax - 3} 86 M {ax} 78 L {ax + 3} 86", fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(circle(56, 56, 2.4, fill=p2["base"], stroke="none"))
        els.append(circle(72, 56, 2.4, fill=p2["base"], stroke="none"))
    return els


def render_wound_hemostasis_inflam(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """31. Wound healing phases 1 & 2 (hemostasis fibrin clot, platelets, PMN/macrophage inflammation)."""
    els: List[str] = []
    phase = str(cfg.get("phase", "hemostasis"))  # hemostasis, inflammation, biofilm, diabetic_ulcer

    # Left and right intact skin margins with central V/U wound defect
    els.append(path("M 16 36 L 44 36 L 52 78 L 76 78 L 84 36 L 112 36 L 112 108 L 16 108 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(17, 36, 27, 10, fill=p["tint"], stroke="none"))
    els.append(rect(84, 36, 27, 10, fill=p["tint"], stroke="none"))

    # Fibrin mesh clot filling wound crater
    clot_d = "M 44 36 L 84 36 L 76 78 L 52 78 Z"
    els.append(path(clot_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(path("M 47 44 L 80 56 M 81 44 L 48 58 M 50 62 L 77 72 M 78 62 L 51 74", fill="none", stroke=p2["base"], sw=1.05, role="detail"))

    if phase == "hemostasis":
        # Aggregated platelets & vasoconstricted dermal vessel
        for px, py in ((56, 50), (68, 48), (62, 62), (70, 68)):
            els.append(polygon(regular_polygon_pts(px, py, 3.0, 5), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(path("M 22 94 H 52 Q 64 90 76 94 H 106", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    elif phase == "inflammation":
        # Dilated vessel with extravasating neutrophils (PMNs) & macrophages
        els.append(path("M 18 96 H 110 M 18 103 H 110", fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        for nx, ny in ((56, 86), (68, 84), (62, 66)):
            els.append(circle(nx, ny, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="contour"))
            els.append(circle(nx - 1.2, ny, 1.3, fill=p["base"], stroke="none"))
            els.append(circle(nx + 1.4, ny + 0.6, 1.3, fill=p["base"], stroke="none"))
        els.append(path("M 64 94 L 64 82 " + _arrow_head(64, 82, 0, -1, 3.2), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif phase == "biofilm":
        # Bacterial biofilm layer at wound surface
        els.append(path("M 44 36 Q 64 26 84 36 L 82 44 L 46 44 Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for bx, by in ((54, 36), (64, 34), (74, 36)):
            els.append(ellipse(bx, by, 3.2, 1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85, role="detail"))
    else:  # diabetic_ulcer (deep undermined margin, poor perfusion)
        els.append(path("M 44 36 L 40 84 L 88 84 L 84 36", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(path("M 20 98 H 48 M 80 98 H 108", fill="none", stroke=p["shade"], sw=1.4, role="detail", dash="3 2"))
        els.append(circle(64, 96, 3.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


def render_wound_proliferation(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """32. Wound healing phase 3 (re-epithelialization keratinocyte tongue, angiogenesis, granulation tissue)."""
    els: List[str] = []
    mode = str(cfg.get("mode", "granulation"))  # granulation, reepithelialization, angiogenesis, hypergranulation

    # Dermal bed
    els.append(rect(16, 40, 96, 68, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    # Granulation tissue core
    gran_top = 30.0 if mode == "hypergranulation" else 44.0
    els.append(path(f"M 38 44 Q 64 {fmt(gran_top - 6)} 90 44 L 84 86 Q 64 94 44 86 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))

    # Migrating keratinocyte tongues crawling inward
    tongue_reach = 61.0 if mode == "reepithelialization" else 52.0
    els.append(path(f"M 16 32 H 40 L {fmt(tongue_reach)} 41 L 40 44 H 16 Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(path(f"M 112 32 H 88 L {fmt(128 - tongue_reach)} 41 L 88 44 H 112 Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Angiogenic capillary loops sprouting into granulation tissue
    for vx in (50, 64, 78):
        top_v = 50 if mode == "angiogenesis" else 56
        els.append(path(f"M {vx - 3} 94 V {top_v} Q {vx} {top_v - 7} {vx + 3} {top_v} V 94", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))

    # Fibroblasts synthesizing Type III collagen
    for fx, fy in ((46, 74), (64, 78), (82, 74)):
        els.append(ellipse(fx, fy, 5.5, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    if mode == "reepithelialization":
        els.append(path("M 26 24 L 46 24 " + _arrow_head(46, 24, 1, 0, 3.6), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(path("M 102 24 L 82 24 " + _arrow_head(82, 24, -1, 0, 3.6), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    return els


def render_wound_remodeling(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """33. Wound healing phase 4 (myofibroblast contraction, collagen remodeling, normotrophic/hypertrophic/keloid scar)."""
    els: List[str] = []
    scar = str(cfg.get("scar", "normotrophic"))  # normotrophic, myofibroblast, hypertrophic, keloid, fetal

    # Dermal block
    els.append(rect(16, 46, 96, 62, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))

    if scar == "keloid":
        # Overhanging raised mushroom-like keloid beyond original wound borders + collagen whorls
        els.append(path("M 16 46 H 32 C 26 22 102 22 96 46 H 112", fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(circle(52, 42, 9, fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        els.append(circle(74, 42, 9, fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        els.append(circle(52, 42, 4.5, fill="none", stroke=p2["base"], sw=0.95, role="detail"))
        els.append(circle(74, 42, 4.5, fill="none", stroke=p2["base"], sw=0.95, role="detail"))
        els.append(path("M 42 62 Q 64 52 86 62 M 40 74 Q 64 84 88 74 M 44 86 Q 64 78 84 86", fill="none", stroke=p2["base"], sw=1.3, role="detail"))
        els.append(line(44, 46, 44, 102, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
        els.append(line(84, 46, 84, 102, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
    elif scar == "hypertrophic":
        # Raised dome confined within wound boundaries + dermal fibroblasts
        els.append(path("M 16 46 H 40 Q 64 26 88 46 H 112", fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
        for y_c in (56, 68, 80, 92):
            els.append(path(_wave_path(42, 86, y_c, 2.5, 2.0), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        els.append(line(40, 46, 40, 102, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
        els.append(line(88, 46, 88, 102, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
    elif scar == "myofibroblast":
        # Contraction arrows + alpha-SMA stress fibers pulling wound margins inward
        els.append(rect(16, 38, 96, 10, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        for my in (60, 76, 92):
            els.append(ellipse(64, my, 18, 4.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
            els.append(line(50, my, 78, my, stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(path("M 22 76 L 38 76 " + _arrow_head(38, 76, 1, 0, 3.8), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 106 76 L 90 76 " + _arrow_head(90, 76, -1, 0, 3.8), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    elif scar == "fetal":
        # Scarless basket-weave restored rete ridges + regenerating follicle buds
        els.append(path(_wave_path(16, 112, 46, 4.5, 4.0), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        for y_c in (62, 76, 90):
            els.append(path(_wave_path(22, 106, y_c, 3.0, 3.0), fill="none", stroke=p["base"], sw=1.1, role="detail"))
        for fx in (36, 64, 92):
            els.append(circle(fx, 54, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:  # normotrophic mature cross-linked Type I collagen
        els.append(rect(16, 38, 96, 10, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(44, 48, 40, 56, rx=4, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        for y_c in (58, 70, 82, 94):
            els.append(line(48, y_c, 80, y_c, stroke=p["stroke"], sw=1.25, role="detail"))
        # Lysyl oxidase cross-links
        for cx_l in (56, 72):
            els.append(line(cx_l, 58, cx_l, 94, stroke=p2["stroke"], sw=0.95, role="detail", dash="2 2"))
    return els


def render_burn_graft(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """34. Burn depth classification (1st, 2nd superficial/deep, 3rd, 4th) & skin grafts."""
    els: List[str] = []
    kind = str(cfg.get("kind", "burn_2_sup"))  # burn_1, burn_2_sup, burn_2_deep, burn_3, jackson_zones, stsg_mesh, adm

    if kind == "jackson_zones":
        # Concentric Jackson's burn zones (coagulation, stasis, hyperemia) + radial vessels
        els.append(ellipse(64, 64, 44, 34, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 64, 30, 22, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 64, 16, 11, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(path("M 64 20 L 64 30 M 64 98 L 64 108 M 18 64 L 28 64 M 100 64 L 110 64", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        for zx, zy in ((40, 48), (88, 48), (40, 80), (88, 80)):
            els.append(circle(zx, zy, 2.2, fill=p2["base"], stroke="none"))
        return els

    if kind == "stsg_mesh":
        # Meshed split-thickness skin graft diamond lattice over wound bed
        els.append(rect(18, 22, 92, 84, rx=8, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(rect(24, 28, 80, 72, rx=5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        for row in range(3):
            for col in range(3):
                dx = 38 + col * 26
                dy = 42 + row * 22
                els.append(polygon([(dx, dy - 6), (dx + 8, dy), (dx, dy + 6), (dx - 8, dy)], fill=p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Cross-section skin strata + hypodermis adipocytes
    els.append(rect(16, 28, 96, 82, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(17, 46, 111, 46, stroke=p["stroke"], sw=1.2, role="detail"))   # Epidermis
    els.append(line(17, 82, 111, 82, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))  # Dermis/hypodermis
    for ax in (30, 52, 76, 98):
        els.append(circle(ax, 96, 5.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.9, role="detail"))

    if kind == "burn_1":
        els.append(rect(24, 28, 80, 18, rx=3, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(path("M 44 16 Q 48 20 44 24 M 64 16 Q 68 20 64 24 M 84 16 Q 88 20 84 24", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    elif kind == "burn_2_sup":
        # Blister dome + superficial papillary injury
        els.append(path("M 30 34 C 38 14 90 14 98 34 L 94 58 L 34 58 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(line(34, 46, 94, 46, stroke=p2["base"], sw=1.1, role="detail"))
    elif kind == "burn_2_deep":
        els.append(path("M 28 28 H 100 L 92 76 H 36 Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(path("M 40 42 L 88 64 M 88 42 L 40 64", fill="none", stroke=p2["base"], sw=1.15, role="detail"))
    elif kind == "burn_3":
        # Full-thickness eschar extending into hypodermis
        els.append(path("M 26 28 H 102 L 90 98 H 38 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(path("M 36 38 L 92 38 M 38 56 L 90 56 M 42 74 L 86 74", fill="none", stroke=WHITE_LUMEN, sw=1.05, role="detail"))
    else:  # adm (acellular dermal matrix)
        els.append(rect(24, 42, 80, 26, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 28 50 L 100 60 M 28 60 L 100 50 M 44 44 L 64 66 M 64 44 L 84 66", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        els.append(path("M 42 82 V 62 M 64 82 V 60 M 86 82 V 62", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    return els


def render_msk_biomaterial(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """35. Regenerative MSK/derm biomaterials (porous HA bone scaffold, NPWT foam, hydrogel, nanofibers, PRP)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "bone_scaffold"))  # bone_scaffold, npwt, hydrogel, nanofiber, prp

    if kind == "bone_scaffold":
        # 3D porous hydroxyapatite/TCP osteoconductive block with osteoblast/vessel pore ingrowth
        els.append(rect(22, 24, 84, 80, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for row in range(3):
            for col in range(3):
                px = 38 + col * 26
                py = 40 + row * 24
                els.append(circle(px, py, 7.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
                if (row + col) % 2 == 0:
                    els.append(circle(px, py, 3.0, fill=p2["base"], stroke="none"))
        els.append(path("M 38 40 L 64 64 L 90 40 M 38 88 L 64 64 L 90 88", fill="none", stroke=p2["stroke"], sw=1.05, role="detail", dash="2 2"))
    elif kind == "npwt":
        # Negative-pressure wound therapy: occlusive film + reticulated foam + suction tube
        els.append(rect(16, 56, 96, 50, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(34, 48, 60, 32, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for fx, fy in ((44, 58), (58, 66), (72, 58), (82, 68), (50, 72)):
            els.append(circle(fx, fy, 2.8, fill=p["tint"], stroke="none"))
        # Occlusive drape + suction port
        els.append(path("M 20 46 Q 64 38 108 46", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        els.append(rect(56, 32, 16, 12, rx=3, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(path("M 64 32 L 64 18 " + _arrow_head(64, 18, 0, -1, 3.8), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    elif kind == "hydrogel":
        # Crosslinked polymer hydrogel network releasing growth factors
        els.append(rect(20, 24, 88, 80, rx=14, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for y0 in (40, 64, 88):
            els.append(path(_wave_path(24, 104, y0, 4.5, 2.5), fill="none", stroke=p["base"], sw=1.15, role="detail"))
        for x0 in (42, 64, 86):
            els.append(line(x0, 30, x0, 98, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        for cx_g, cy_g in ((42, 52), (64, 76), (86, 52), (64, 40)):
            els.append(circle(cx_g, cy_g, 3.4, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif kind == "nanofiber":
        # Electrospun aligned/random nanofiber dermal mat + seeded fibroblasts
        els.append(rect(18, 22, 92, 84, rx=8, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 22 36 L 106 88 M 22 58 L 106 32 M 22 86 L 106 54 M 34 26 L 94 102 M 94 26 L 34 102 M 22 72 L 106 72", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        for cx_c, cy_c in ((48, 52), (76, 68), (58, 82)):
            els.append(ellipse(cx_c, cy_c, 6.5, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="contour"))
            els.append(circle(cx_c, cy_c, 1.5, fill=p2["base"], stroke="none"))
    else:  # prp
        # Platelet-rich plasma fibrin matrix with growth factor granules
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 32 54 L 96 74 M 34 76 L 94 50 M 50 32 L 78 96 M 78 32 L 50 96", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        for px, py in ((46, 52), (78, 50), (64, 66), (48, 80), (80, 78)):
            els.append(polygon(regular_polygon_pts(px, py, 5.2, 5), fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="contour"))
        els.append(circle(64, 44, 2.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(circle(64, 86, 2.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


def render_msk_diagnostic(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """36. MSK/Derm diagnostics & biomechanics (DEXA, dermoscopy, punch biopsy, EMG, stress-strain, gait)."""
    els: List[str] = []
    kind = str(cfg.get("kind", "dexa"))  # dexa, dermoscopy, punch_biopsy, emg, stress_strain, gait_grf

    if kind == "dexa":
        # Dual-energy X-ray fan beam scanning femur/lumbar ROI
        els.append(rect(44, 18, 40, 10, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(52, 28), (76, 28), (96, 86), (32, 86)], fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
        # Lumbar vertebrae in scan beam
        for vy in (44, 58, 72):
            els.append(rect(52, vy, 24, 10, rx=2.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(26, 88, 76, 12, rx=4, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(line(36, 94, 92, 94, stroke=p2["stroke"], sw=1.2, role="detail", dash="4 2"))
        els.append(circle(64, 23, 2.2, fill=WHITE_LUMEN, stroke="none"))
    elif kind == "dermoscopy":
        # Polarized dermatoscope lens showing reticular pigment network + globules
        els.append(circle(58, 56, 32, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(58, 56, 26, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path("M 40 48 Q 58 38 76 48 M 38 60 Q 58 72 78 60 M 48 38 Q 52 56 46 74 M 68 38 Q 64 56 70 74", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        for gx, gy in ((48, 50), (66, 52), (58, 66)):
            els.append(circle(gx, gy, 2.2, fill=p2["base"], stroke="none"))
        els.append(line(81, 79, 106, 104, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(rect(88, 86, 14, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour", transform="rotate(45 95 93)"))
    elif kind == "punch_biopsy":
        # Cylindrical skin punch tool extracting epidermis/dermis/subcutis core
        els.append(rect(16, 66, 96, 42, rx=5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(17, 66, 94, 10, fill=p["tint"], stroke="none"))
        # Punch handle + hollow cylindrical blade + grip ridges
        els.append(rect(56, 16, 16, 30, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(59, 24, 69, 24, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        els.append(line(59, 32, 69, 32, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        els.append(rect(52, 46, 24, 46, rx=2, fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        # Extracted tissue core inside cylinder
        els.append(rect(55, 56, 18, 32, rx=2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(line(55, 66, 73, 66, stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "emg":
        # Motor unit action potential (MUAP) oscilloscope trace + grid ticks
        els.append(rect(16, 22, 96, 84, rx=8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(20, 64, 108, 64, stroke=p["tint"], sw=1.1, role="detail"))
        els.append(line(20, 44, 108, 44, stroke=p["tint"], sw=0.9, role="detail", dash="2 2"))
        els.append(line(20, 84, 108, 84, stroke=p["tint"], sw=0.9, role="detail", dash="2 2"))
        els.append(line(42, 26, 42, 102, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(64, 26, 64, 102, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(86, 26, 86, 102, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(path("M 20 64 H 38 L 43 54 L 49 92 L 56 30 L 63 82 L 69 56 L 74 68 L 80 64 H 108", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    elif kind == "stress_strain":
        # Tendon/bone biomechanical J-curve (toe, linear, yield, failure)
        els.append(path("M 22 20 V 104 H 108", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 24 102 Q 44 100 54 84 L 78 36 Q 88 26 98 34 L 102 48", fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
        els.append(circle(54, 84, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(78, 36, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(98, 34, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(line(54, 84, 54, 104, stroke=p["shade"], sw=0.95, role="detail", dash="2 2"))
        els.append(line(78, 36, 78, 104, stroke=p["shade"], sw=0.95, role="detail", dash="2 2"))
        els.append(line(22, 36, 78, 36, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
    else:  # gait_grf (double-peak vertical ground reaction force M-curve)
        els.append(path("M 20 22 V 104 H 108", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 24 102 C 34 32 48 30 56 54 C 62 68 68 68 74 54 C 82 30 94 34 104 102", fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(20, 62, 108, 62, stroke=p2["base"], sw=1.0, role="detail", dash="3 2"))
        els.append(line(44, 38, 44, 104, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
        els.append(line(84, 38, 84, 104, stroke=p["shade"], sw=0.9, role="detail", dash="2 2"))
        els.append(circle(44, 38, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(64, 64, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(84, 38, 3.0, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


ARCHETYPES: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "cortical_osteon": render_cortical_osteon,
    "trabecular_bone": render_trabecular_bone,
    "growth_plate": render_growth_plate,
    "bone_remodeling": render_bone_remodeling,
    "fracture_healing": render_fracture_healing,
    "fracture_type": render_fracture_type,
    "internal_fixation": render_internal_fixation,
    "external_arthroplasty": render_external_arthroplasty,
    "synovial_joint": render_synovial_joint,
    "knee_ligaments": render_knee_ligaments,
    "arthritis_pathology": render_arthritis_pathology,
    "intervertebral_disc": render_intervertebral_disc,
    "spine_segment": render_spine_segment,
    "tendon_enthesis": render_tendon_enthesis,
    "muscle_hierarchy": render_muscle_hierarchy,
    "sarcomere": render_sarcomere,
    "triad_ec_coupling": render_triad_ec_coupling,
    "nmj": render_nmj,
    "proprioceptor": render_proprioceptor,
    "muscle_fiber_satellite": render_muscle_fiber_satellite,
    "cardiac_smooth_muscle": render_cardiac_smooth_muscle,
    "skin_strata": render_skin_strata,
    "skin_barrier": render_skin_barrier,
    "hair_follicle": render_hair_follicle,
    "skin_appendages": render_skin_appendages,
    "melanocyte_unit": render_melanocyte_unit,
    "uv_dna_lesion": render_uv_dna_lesion,
    "inflammatory_dermatosis": render_inflammatory_dermatosis,
    "melanoma_invasion": render_melanoma_invasion,
    "blistering_dermatosis": render_blistering_dermatosis,
    "wound_hemostasis_inflam": render_wound_hemostasis_inflam,
    "wound_proliferation": render_wound_proliferation,
    "wound_remodeling": render_wound_remodeling,
    "burn_graft": render_burn_graft,
    "msk_biomaterial": render_msk_biomaterial,
    "msk_diagnostic": render_msk_diagnostic,
}


# =============================================================================
# SCIENTIFIC MODIFIERS & CURATED 850-ICON CATALOG
# =============================================================================


def apply_modifier(els: List[str], p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Apply subtle, scientifically meaningful geometric modifiers within [14, 114] bounds."""
    mod = cfg.get("mod")
    if not mod:
        return els
    out = list(els)
    if mod == "load_comp":
        # Vertical compressive load vectors
        out.append(path("M 64 15 L 64 23 " + _arrow_head(64, 23, 0, 1, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        out.append(path("M 64 113 L 64 105 " + _arrow_head(64, 105, 0, -1, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif mod == "load_tens":
        # Horizontal tensile load vectors
        out.append(path("M 23 18 L 15 18 " + _arrow_head(15, 18, -1, 0, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        out.append(path("M 105 18 L 113 18 " + _arrow_head(113, 18, 1, 0, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif mod == "load_shear":
        # Opposing shear arrows
        out.append(path("M 42 16 L 86 16 " + _arrow_head(86, 16, 1, 0, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
        out.append(path("M 86 112 L 42 112 " + _arrow_head(42, 112, -1, 0, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif mod == "load_torsion":
        # Rotational torsion arc
        out.append(path("M 92 18 Q 108 18 108 34 " + _arrow_head(108, 34, 0, 1, 3.2), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif mod == "vasc":
        # Microvascular supply vessel badge at corner
        out.append(path("M 18 108 Q 26 98 34 108", fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
        out.append(circle(26, 103, 2.2, fill=p2["base"], stroke="none"))
    elif mod == "inflam":
        # Pro-inflammatory cytokine/immune triad dots
        for ix, iy in ((98, 22), (105, 26), (100, 31)):
            out.append(circle(ix, iy, 2.1, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    elif mod == "mineral":
        # Hydroxyapatite crystal diamond cluster
        out.append(polygon([(102, 16), (107, 21), (102, 26), (97, 21)], fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mod == "signal_up":
        # Upregulation / anabolic arrow
        out.append(path("M 104 34 L 104 18 " + _arrow_head(104, 18, 0, -1, 3.4), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    elif mod == "signal_down":
        # Downregulation / catabolic arrow
        out.append(path("M 104 18 L 104 34 " + _arrow_head(104, 34, 0, 1, 3.4), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    elif mod == "inhibit":
        # T-bar pharmacological blockade
        out.append(path("M 104 18 L 104 31 M 98 31 L 110 31", fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    elif mod == "scale_bar":
        # Histological caliper bracket
        out.append(path("M 20 112 H 44 M 20 109 V 112 M 44 109 V 112", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    elif mod == "nerve":
        # Nociceptive/sensory axon twig
        out.append(path("M 18 20 L 28 28 L 24 34 M 28 28 L 35 24", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
    elif mod == "stem":
        # Stem/progenitor cell niche ring
        out.append(circle(24, 24, 4.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        out.append(circle(24, 24, 2.0, fill=p2["base"], stroke="none"))
    elif mod == "crosslink":
        # Enzymatic cross-link lattice mark
        out.append(path("M 96 98 L 108 110 M 108 98 L 96 110", fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))
    elif mod == "hypoxia":
        # Hypoxic / ischemic dashed ring
        out.append(path("M 96.5 24 a 5.5 5.5 0 1 0 11 0 a 5.5 5.5 0 1 0 -11 0", fill="none", stroke=p2["stroke"], sw=1.15, role="detail", dash="2 2"))
    elif mod == "fibrosis":
        # Dense fibrotic parallel hatches
        out.append(path("M 94 102 L 108 102 M 94 106 L 108 106 M 94 110 L 108 110", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    elif mod == "repair":
        # Regenerative check/arc
        out.append(path("M 96 24 L 101 29 L 110 19", fill="none", stroke=p2["stroke"], sw=1.35, role="detail"))
    elif mod == "calcium":
        # Ca2+ ionic pair
        out.append(circle(98, 22, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        out.append(circle(106, 26, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    elif mod == "aging":
        # Senescent/aged dotted arc
        out.append(path("M 18 108 Q 28 112 38 108", fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="2 2"))
    elif mod == "ultrasound":
        # Acoustic / imaging wave arcs
        out.append(path("M 96 18 Q 104 24 96 30 M 102 16 Q 112 24 102 32", fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
    elif mod == "biopsy":
        # Core sample ring marker
        out.append(rect(96, 16, 12, 12, rx=2, fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
    elif mod == "suture":
        # Surgical suture stitch marker
        out.append(path("M 95 22 L 109 22 M 99 18 L 99 26 M 105 18 L 105 26", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
    return out


# Spec tuple: (slug, title, category, palette, accent, archetype, cfg, tags, ontology)
SPEC_LIST: List[Tuple[str, str, str, str, str, str, Dict[str, Any], List[str], List[str]]] = [
    # =========================================================================
    # 01. CORTICAL BONE OSTEON (25 icons)
    # =========================================================================
    ("cortical_osteon_haversian", "Cortical Bone Osteon (Haversian System)", "animals-anatomy", "muted_ochre", "terracotta", "cortical_osteon", {"rings": 4, "osteocytes": 10}, ["cortical-bone", "osteon", "haversian"], ["UBERON:0001439", "FMA:67408"]),
    ("osteon_volkmann_canal", "Osteon with Volkmann Perforating Canal", "animals-anatomy", "muted_ochre", "terracotta", "cortical_osteon", {"rings": 4, "volkmann": True, "volk_ang": 20}, ["volkmann-canal", "cortical-bone", "vascular"], ["UBERON:0001439"]),
    ("osteon_double_interstitial", "Adjacent Osteons with Interstitial Lamellae", "animals-anatomy", "muted_ochre", "slate_blue", "cortical_osteon", {"double_osteon": True, "volkmann": True}, ["interstitial-lamellae", "osteon", "compact-bone"], ["UBERON:0001439"]),
    ("osteon_primary_woven", "Primary Cortical Osteon", "animals-anatomy", "muted_ochre", "sage_teal", "cortical_osteon", {"rings": 3, "canal_r": 9.5, "osteocytes": 8, "rot": 15}, ["primary-osteon", "bone-histology"], ["UBERON:0001439"]),
    ("osteon_secondary_remodeled", "Secondary Remodeled Osteon with Cement Line", "animals-anatomy", "slate_blue", "muted_ochre", "cortical_osteon", {"rings": 5, "canal_r": 6.5, "osteocytes": 12, "rot": 10}, ["secondary-osteon", "cement-line"], ["UBERON:0001439"]),
    ("osteocyte_lacuna_canaliculi", "Osteocyte Lacunar-Canalicular Network", "cells-immune", "sage_teal", "muted_ochre", "cortical_osteon", {"rings": 3, "canal_r": 6.0, "osteocytes": 14, "rot": 22}, ["osteocyte", "lacuna", "canaliculi"], ["CL:0000137"]),
    ("osteon_microcrack_fatigue", "Cortical Bone Fatigue Microcrack", "clinical-medical", "muted_ochre", "terracotta", "cortical_osteon", {"rings": 4, "microcrack": True, "osteocytes": 10}, ["microcrack", "fatigue-damage", "cortical-bone"], ["UBERON:0001439"]),
    ("osteon_paget_mosaic", "Paget Disease Mosaic Cement Lines", "clinical-medical", "terracotta", "dusty_plum", "cortical_osteon", {"rings": 4, "mosaic": True, "osteocytes": 9}, ["paget-disease", "mosaic-bone", "osteon"], ["DOID:5408"]),
    ("osteon_resorption_cavity", "Haversian Resorption Cutting Cone", "animals-anatomy", "muted_ochre", "terracotta", "cortical_osteon", {"rings": 4, "resorption": True, "canal_r": 9.0}, ["resorption-cavity", "cutting-cone", "remodeling"], ["GO:0045453"]),
    ("osteon_osteomalacia_seam", "Osteomalacia Unmineralized Osteon", "clinical-medical", "muted_ochre", "slate_blue", "cortical_osteon", {"rings": 3, "canal_r": 11.0, "osteocytes": 8, "mod": "signal_down"}, ["osteomalacia", "mineralization-defect"], ["DOID:11476"]),
    ("osteon_hypermineralized", "Hypermineralized Aged Cortical Osteon", "animals-anatomy", "lab_graphite", "muted_ochre", "cortical_osteon", {"rings": 5, "canal_r": 5.5, "osteocytes": 7, "mod": "mineral"}, ["hypermineralization", "bone-aging"], ["UBERON:0001439"]),
    ("osteon_periosteal_volkmann", "Periosteal-to-Haversian Volkmann Anastomosis", "animals-anatomy", "terracotta", "muted_ochre", "cortical_osteon", {"rings": 4, "volkmann": True, "volk_ang": -35, "osteocytes": 10}, ["periosteum", "volkmann-canal", "blood-supply"], ["UBERON:0002515"]),
    ("osteon_endosteal_canal", "Endosteal Volkmann Nutrient Channel", "animals-anatomy", "slate_blue", "terracotta", "cortical_osteon", {"rings": 4, "volkmann": True, "volk_ang": 150, "osteocytes": 9}, ["endosteum", "nutrient-canal", "osteon"], ["UBERON:0002516"]),
    ("osteon_mechanosensing", "Osteocyte Fluid-Shear Mechanotransduction", "signaling-arrows", "sage_teal", "slate_blue", "cortical_osteon", {"rings": 4, "osteocytes": 12, "mod": "load_shear"}, ["mechanotransduction", "osteocyte", "fluid-shear"], ["CL:0000137"]),
    ("osteon_compressive_lamellae", "Longitudinal-Lamellar Compressive Osteon", "animals-anatomy", "muted_ochre", "slate_blue", "cortical_osteon", {"rings": 5, "osteocytes": 10, "mod": "load_comp"}, ["bone-biomechanics", "lamellae", "compression"], ["UBERON:0001439"]),
    ("osteon_tensile_lamellae", "Transverse-Lamellar Tensile Osteon", "animals-anatomy", "slate_blue", "sage_teal", "cortical_osteon", {"rings": 4, "osteocytes": 10, "mod": "load_tens"}, ["bone-biomechanics", "tension", "osteon"], ["UBERON:0001439"]),
    ("osteon_torsional_stress", "Cortical Osteon Under Torsional Shear", "animals-anatomy", "dusty_plum", "terracotta", "cortical_osteon", {"rings": 4, "osteocytes": 10, "mod": "load_torsion"}, ["torsion", "cortical-bone", "shear-stress"], ["UBERON:0001439"]),
    ("osteon_double_no_volkmann", "Biphasic Cortical Osteon Pair", "animals-anatomy", "slate_blue", "terracotta", "cortical_osteon", {"double_osteon": True, "volkmann": False, "rot": 25}, ["compact-bone", "osteon-pair", "histology"], ["UBERON:0001439"]),
    ("osteon_osteonecrosis_empty", "Osteonecrotic Empty Lacunae Osteon", "clinical-medical", "lab_graphite", "terracotta", "cortical_osteon", {"rings": 4, "osteocytes": 6, "mod": "hypoxia"}, ["osteonecrosis", "avascular-necrosis", "lacunae"], ["DOID:10113"]),
    ("osteon_microcrack_deflection", "Cement Line Microcrack Deflection", "animals-anatomy", "sage_teal", "terracotta", "cortical_osteon", {"rings": 5, "microcrack": True, "rot": 30, "mod": "scale_bar"}, ["fracture-toughness", "cement-line", "microcrack"], ["UBERON:0001439"]),
    ("osteon_cortical_porosity", "Aged Cortical Porosity Enlargement", "clinical-medical", "muted_ochre", "dusty_plum", "cortical_osteon", {"rings": 3, "resorption": True, "canal_r": 10.5, "mod": "aging"}, ["cortical-porosity", "osteoporosis", "aging"], ["DOID:11476"]),
    ("osteon_vascular_capillary", "Haversian Neurovascular Bundle", "animals-anatomy", "terracotta", "slate_blue", "cortical_osteon", {"rings": 4, "canal_r": 9.0, "osteocytes": 8, "mod": "nerve"}, ["haversian-canal", "capillary", "bone-innervation"], ["UBERON:0001439"]),
    ("osteon_fluorochrome_label", "Dynamic Histomorphometry Dual-Labeled Osteon", "labware-assays", "sage_teal", "muted_ochre", "cortical_osteon", {"rings": 5, "canal_r": 7.0, "osteocytes": 10, "mod": "scale_bar"}, ["histomorphometry", "bone-formation-rate"], ["NCIT:C17208"]),
    ("osteon_osteogenesis_imperfecta", "Osteogenesis Imperfecta Hypercellular Osteon", "clinical-medical", "dusty_plum", "terracotta", "cortical_osteon", {"rings": 3, "osteocytes": 15, "microcrack": True}, ["osteogenesis-imperfecta", "col1a1", "fragile-bone"], ["DOID:12347"]),
    ("osteon_cortical_remodeling_burst", "Cortical Intracortical Remodeling Cycle", "animals-anatomy", "muted_ochre", "sage_teal", "cortical_osteon", {"rings": 4, "resorption": True, "volkmann": True, "volk_ang": -15}, ["intracortical-remodeling", "osteon"], ["GO:0046849"]),

    # =========================================================================
    # 02. TRABECULAR / CANCELLOUS BONE (24 icons)
    # =========================================================================
    ("trabecular_bone_normal", "Normal Trabecular Cancellous Bone", "animals-anatomy", "muted_ochre", "terracotta", "trabecular_bone", {"density": "normal", "seed": 0}, ["trabecular-bone", "cancellous", "spongy-bone"], ["UBERON:0001440"]),
    ("trabecular_bone_dense", "High-Density Young Trabecular Bone", "animals-anatomy", "muted_ochre", "sage_teal", "trabecular_bone", {"density": "dense", "seed": 1}, ["high-bmd", "trabecular-bone", "peak-bone-mass"], ["UBERON:0001440"]),
    ("trabecular_osteopenia", "Osteopenic Trabecular Thinning", "clinical-medical", "muted_ochre", "terracotta", "trabecular_bone", {"density": "osteopenic", "seed": 2}, ["osteopenia", "trabecular-thinning", "low-bmd"], ["DOID:0050670"]),
    ("trabecular_osteoporosis_severe", "Severe Osteoporotic Trabecular Loss", "clinical-medical", "terracotta", "muted_ochre", "trabecular_bone", {"density": "osteoporotic", "perforated": True, "seed": 3}, ["osteoporosis", "trabecular-perforation", "fragility"], ["DOID:11476"]),
    ("trabecular_osteosclerosis", "Osteosclerotic Dense Trabecular Thickening", "clinical-medical", "slate_blue", "muted_ochre", "trabecular_bone", {"density": "sclerotic", "seed": 4}, ["osteosclerosis", "dense-bone"], ["HP:0011001"]),
    ("trabecular_osteopetrosis", "Osteopetrosis Unresorbed Primary Spongiosa", "clinical-medical", "lab_graphite", "dusty_plum", "trabecular_bone", {"density": "sclerotic", "seed": 5, "mod": "inhibit"}, ["osteopetrosis", "marble-bone", "osteoclast-defect"], ["DOID:3660"]),
    ("trabecular_marrow_adipogenesis", "Osteoporotic Marrow Adipose Expansion", "clinical-medical", "muted_ochre", "muted_ochre", "trabecular_bone", {"density": "osteopenic", "marrow_fat": True, "seed": 6}, ["marrow-adipocytes", "osteoporosis", "bone-marrow"], ["UBERON:0002371"]),
    ("trabecular_wolff_stress_arch", "Wolff's Law Principal Stress Trajectories", "animals-anatomy", "slate_blue", "terracotta", "trabecular_bone", {"density": "normal", "stress_arch": True, "seed": 0}, ["wolffs-law", "stress-trajectory", "biomechanics"], ["UBERON:0001440"]),
    ("trabecular_femoral_neck_arch", "Proximal Femur Compressive Trabecular Arch", "animals-anatomy", "muted_ochre", "slate_blue", "trabecular_bone", {"density": "dense", "stress_arch": True, "mod": "load_comp", "seed": 1}, ["femoral-neck", "ward-triangle", "trabeculae"], ["UBERON:0000981"]),
    ("trabecular_vertebral_body", "Lumbar Vertebral Cancellous Core", "animals-anatomy", "muted_ochre", "sage_teal", "trabecular_bone", {"density": "normal", "mod": "load_comp", "seed": 2}, ["vertebral-body", "cancellous-bone"], ["UBERON:0001075"]),
    ("trabecular_steroid_osteoporosis", "Glucocorticoid-Induced Trabecular Bone Loss", "clinical-medical", "dusty_plum", "terracotta", "trabecular_bone", {"density": "osteoporotic", "marrow_fat": True, "seed": 7}, ["glucocorticoid", "secondary-osteoporosis"], ["DOID:11476"]),
    ("trabecular_perforation_disconnect", "Trabecular Rod Disconnection and Perforation", "clinical-medical", "terracotta", "slate_blue", "trabecular_bone", {"density": "osteoporotic", "perforated": True, "mod": "signal_down", "seed": 8}, ["trabecular-connectivity", "microarchitecture"], ["DOID:11476"]),
    ("trabecular_hematopoietic_niche", "Red Marrow Hematopoietic Cancellous Niche", "cells-immune", "terracotta", "slate_blue", "trabecular_bone", {"density": "normal", "marrow_fat": True, "mod": "vasc", "seed": 9}, ["red-marrow", "hematopoiesis", "trabecular-niche"], ["UBERON:0002371"]),
    ("trabecular_anabolic_recovery", "PTH Anabolic Trabecular Restitution", "clinical-medical", "sage_teal", "muted_ochre", "trabecular_bone", {"density": "dense", "mod": "signal_up", "seed": 10}, ["anabolic-therapy", "trabecular-thickness"], ["GO:0001503"]),
    ("trabecular_paget_coarsening", "Paget Disease Coarse Trabecular Pattern", "clinical-medical", "muted_ochre", "dusty_plum", "trabecular_bone", {"density": "sclerotic", "stress_arch": True, "seed": 11}, ["paget-disease", "coarse-trabeculae"], ["DOID:5408"]),
    ("trabecular_renal_osteodystrophy", "Renal Osteodystrophy Trabecular Tunneling", "clinical-medical", "dusty_plum", "muted_ochre", "trabecular_bone", {"density": "osteopenic", "perforated": True, "mod": "calcium", "seed": 12}, ["renal-osteodystrophy", "osteitis-fibrosa"], ["DOID:1074"]),
    ("trabecular_disuse_unloading", "Microgravity & Disuse Trabecular Unloading", "animals-anatomy", "slate_blue", "terracotta", "trabecular_bone", {"density": "osteoporotic", "mod": "signal_down", "seed": 13}, ["disuse-osteoporosis", "unloading", "spaceflight"], ["DOID:11476"]),
    ("trabecular_postmenopausal_loss", "Estrogen-Deficiency High-Turnover Bone Loss", "clinical-medical", "terracotta", "dusty_plum", "trabecular_bone", {"density": "osteoporotic", "perforated": True, "mod": "aging", "seed": 14}, ["postmenopausal-osteoporosis", "high-turnover"], ["DOID:11476"]),
    ("trabecular_subchondral_plate", "Subchondral Trabecular Bone Support", "animals-anatomy", "sage_teal", "slate_blue", "trabecular_bone", {"density": "dense", "mod": "load_comp", "seed": 15}, ["subchondral-bone", "joint-support"], ["UBERON:0001440"]),
    ("trabecular_calcaneus_arch", "Calcaneal Plantar-Dorsal Trabecular Arch", "animals-anatomy", "muted_ochre", "terracotta", "trabecular_bone", {"density": "normal", "stress_arch": True, "mod": "scale_bar", "seed": 16}, ["calcaneus", "trabecular-arch", "foot"], ["UBERON:0001450"]),
    ("trabecular_microct_roi", "Micro-CT Trabecular BV/TV Volume of Interest", "labware-assays", "lab_graphite", "slate_blue", "trabecular_bone", {"density": "normal", "mod": "scale_bar", "seed": 17}, ["micro-ct", "bv-tv", "morphometry"], ["NCIT:C17204"]),
    ("trabecular_metastatic_osteolytic", "Osteolytic Metastatic Trabecular Destruction", "clinical-medical", "terracotta", "lab_graphite", "trabecular_bone", {"density": "osteoporotic", "perforated": True, "mod": "inflam", "seed": 18}, ["bone-metastasis", "osteolytic-lesion"], ["DOID:162"]),
    ("trabecular_metastatic_osteoblastic", "Osteoblastic Sclerotic Bone Metastasis", "clinical-medical", "slate_blue", "terracotta", "trabecular_bone", {"density": "sclerotic", "mod": "mineral", "seed": 19}, ["osteoblastic-metastasis", "bone-sclerosis"], ["DOID:162"]),
    ("trabecular_bone_marrow_edema", "Subchondral Bone Marrow Edema Lesion", "clinical-medical", "slate_blue", "terracotta", "trabecular_bone", {"density": "osteopenic", "marrow_fat": True, "mod": "inflam", "seed": 20}, ["bone-marrow-edema", "subchondral-lesion"], ["UBERON:0002371"]),

    # =========================================================================
    # 03. EPIPHYSEAL GROWTH PLATE (22 icons)
    # =========================================================================
    ("growth_plate_normal_zones", "Epiphyseal Growth Plate (Five Zones)", "animals-anatomy", "sage_teal", "terracotta", "growth_plate", {"pathology": "normal"}, ["growth-plate", "physis", "endochondral-ossification"], ["UBERON:0006866"]),
    ("growth_plate_resting_zone", "Growth Plate Resting Reserve Chondrocytes", "animals-anatomy", "slate_blue", "sage_teal", "growth_plate", {"pathology": "normal", "highlight": "resting", "mod": "stem"}, ["resting-zone", "chondroprogenitors", "physis"], ["UBERON:0006866"]),
    ("growth_plate_proliferative_columns", "Growth Plate Proliferative Isogenous Columns", "animals-anatomy", "sage_teal", "slate_blue", "growth_plate", {"pathology": "normal", "highlight": "proliferative"}, ["proliferative-zone", "chondrocyte-columns"], ["UBERON:0006866"]),
    ("growth_plate_hypertrophic_zone", "Growth Plate Hypertrophic Chondrocyte Zone", "animals-anatomy", "muted_ochre", "terracotta", "growth_plate", {"pathology": "normal", "highlight": "hypertrophic"}, ["hypertrophic-zone", "col10a1", "physis"], ["UBERON:0006866"]),
    ("growth_plate_calcified_cartilage", "Growth Plate Zone of Provisional Calcification", "animals-anatomy", "slate_blue", "muted_ochre", "growth_plate", {"pathology": "normal", "highlight": "calcified", "mod": "mineral"}, ["calcified-cartilage", "mineralization"], ["UBERON:0006866"]),
    ("growth_plate_ossification_front", "Metaphyseal Primary Spongiosa Ossification Front", "animals-anatomy", "muted_ochre", "terracotta", "growth_plate", {"pathology": "normal", "highlight": "ossification", "mod": "vasc"}, ["ossification-front", "primary-spongiosa"], ["GO:0001958"]),
    ("growth_plate_rickets_widened", "Rickets Widened Disorganized Hypertrophic Physis", "clinical-medical", "terracotta", "muted_ochre", "growth_plate", {"pathology": "rickets"}, ["rickets", "vitamin-d-deficiency", "physis"], ["DOID:10609"]),
    ("growth_plate_achondroplasia_fgfr3", "Achondroplasia Shortened Proliferative Zone (FGFR3)", "clinical-medical", "dusty_plum", "terracotta", "growth_plate", {"pathology": "achondroplasia"}, ["achondroplasia", "fgfr3", "skeletal-dysplasia"], ["DOID:4480"]),
    ("growth_plate_physeal_bar_arrest", "Post-Traumatic Physeal Bar Growth Arrest", "clinical-medical", "terracotta", "lab_graphite", "growth_plate", {"pathology": "physeal_bar"}, ["physeal-bar", "growth-arrest", "pediatric-ortho"], ["UBERON:0006866"]),
    ("growth_plate_salter_harris_1", "Salter-Harris Type I Transphyseal Fracture", "clinical-medical", "muted_ochre", "terracotta", "growth_plate", {"pathology": "sh_fracture", "sh_type": 1}, ["salter-harris", "physeal-fracture", "type-1"], ["UBERON:0006866"]),
    ("growth_plate_salter_harris_2", "Salter-Harris Type II Metaphyseal Fracture", "clinical-medical", "muted_ochre", "terracotta", "growth_plate", {"pathology": "sh_fracture", "sh_type": 2}, ["salter-harris", "physeal-fracture", "type-2"], ["UBERON:0006866"]),
    ("growth_plate_salter_harris_3", "Salter-Harris Type III Epiphyseal Fracture", "clinical-medical", "slate_blue", "terracotta", "growth_plate", {"pathology": "sh_fracture", "sh_type": 3}, ["salter-harris", "physeal-fracture", "type-3"], ["UBERON:0006866"]),
    ("growth_plate_salter_harris_4", "Salter-Harris Type IV Trans-Epiphyseal-Metaphyseal", "clinical-medical", "dusty_plum", "terracotta", "growth_plate", {"pathology": "sh_fracture", "sh_type": 4}, ["salter-harris", "physeal-fracture", "type-4"], ["UBERON:0006866"]),
    ("growth_plate_salter_harris_5", "Salter-Harris Type V Crush Physeal Injury", "clinical-medical", "terracotta", "lab_graphite", "growth_plate", {"pathology": "sh_fracture", "sh_type": 5}, ["salter-harris", "crush-injury", "type-5"], ["UBERON:0006866"]),
    ("growth_plate_gh_igf1_axis", "GH / IGF-1 Longitudinal Bone Growth Axis", "signaling-arrows", "sage_teal", "slate_blue", "growth_plate", {"pathology": "gh_stim"}, ["growth-hormone", "igf1", "longitudinal-growth"], ["GO:0040007"]),
    ("growth_plate_ihh_pthrp_loop", "Ihh-PTHrP Negative Feedback Growth Loop", "signaling-arrows", "dusty_plum", "sage_teal", "growth_plate", {"pathology": "gh_stim", "mod": "signal_up"}, ["ihh", "pthrp", "chondrocyte-differentiation"], ["GO:0001958"]),
    ("growth_plate_vegf_invasion", "VEGF-Driven Metaphyseal Vascular Invasion", "signaling-arrows", "terracotta", "sage_teal", "growth_plate", {"pathology": "normal", "mod": "vasc"}, ["vegf", "angiogenesis", "endochondral"], ["GO:0001525"]),
    ("growth_plate_slipped_epiphysis", "Slipped Capital Femoral Epiphysis (SCFE)", "clinical-medical", "terracotta", "muted_ochre", "growth_plate", {"pathology": "sh_fracture", "sh_type": 1, "mod": "load_shear"}, ["scfe", "epiphysis", "hip-pediatric"], ["DOID:0060681"]),
    ("growth_plate_epiphyseal_closure", "Estrogen-Mediated Epiphyseal Plate Fusion", "animals-anatomy", "lab_graphite", "muted_ochre", "growth_plate", {"pathology": "physeal_bar", "mod": "mineral"}, ["epiphyseal-closure", "skeletal-maturity"], ["UBERON:0006866"]),
    ("growth_plate_hypophosphatemic", "X-Linked Hypophosphatemic Rickets Physis", "clinical-medical", "slate_blue", "terracotta", "growth_plate", {"pathology": "rickets", "mod": "signal_down"}, ["xlh", "fgf23", "hypophosphatemia"], ["DOID:0050455"]),
    ("growth_plate_chondrodysplasia", "Metaphyseal Chondrodysplasia Physis", "clinical-medical", "sage_teal", "dusty_plum", "growth_plate", {"pathology": "achondroplasia", "mod": "scale_bar"}, ["chondrodysplasia", "col10a1", "physis"], ["DOID:2256"]),
    ("growth_plate_mechanical_modulation", "Hueter-Volkmann Compressive Growth Modulation", "animals-anatomy", "slate_blue", "terracotta", "growth_plate", {"pathology": "normal", "mod": "load_comp"}, ["hueter-volkmann", "mechanobiology", "physis"], ["UBERON:0006866"]),

    # =========================================================================
    # 04. BONE REMODELING UNIT / BMU (26 icons)
    # =========================================================================
    ("bmu_osteoclast_resorption", "Active Multinucleated Osteoclast in Howship's Lacuna", "cells-immune", "muted_ochre", "terracotta", "bone_remodeling", {"phase": "resorption", "nuclei": 4}, ["osteoclast", "howship-lacuna", "ruffled-border"], ["CL:0000092"]),
    ("bmu_osteoclast_ruffled_border", "Osteoclast Ruffled Border H+ / Cathepsin K Secretion", "cells-immune", "terracotta", "dusty_plum", "bone_remodeling", {"phase": "resorption", "nuclei": 5, "lacuna_depth": 22.0}, ["ruffled-border", "cathepsin-k", "v-atpase"], ["CL:0000092"]),
    ("bmu_osteoblast_osteoid", "Cuboidal Osteoblasts Depositing Osteoid Seam", "cells-immune", "sage_teal", "muted_ochre", "bone_remodeling", {"phase": "formation", "lacuna_depth": 18.0}, ["osteoblast", "osteoid", "bone-formation"], ["CL:0000062"]),
    ("bmu_rankl_rank_opg", "RANKL-RANK-OPG Osteoclastogenesis Axis", "signaling-arrows", "slate_blue", "terracotta", "bone_remodeling", {"phase": "rankl_opg"}, ["rankl", "rank", "opg", "osteoclastogenesis"], ["GO:0045672"]),
    ("bmu_reversal_coupling", "Bone Remodeling Reversal Phase & Coupling", "animals-anatomy", "muted_ochre", "sage_teal", "bone_remodeling", {"phase": "reversal"}, ["reversal-phase", "bone-coupling", "tgf-beta"], ["GO:0046849"]),
    ("bmu_sclerostin_wnt_block", "Sclerostin (SOST) Wnt/LRP5-6 Inhibition", "signaling-arrows", "dusty_plum", "terracotta", "bone_remodeling", {"phase": "sclerostin"}, ["sclerostin", "wnt-signaling", "osteoblast"], ["GO:0030178"]),
    ("bmu_bisphosphonate_block", "Bisphosphonate Osteoclast Ruffled Border Inhibition", "clinical-medical", "slate_blue", "terracotta", "bone_remodeling", {"phase": "bisphosphonate", "nuclei": 4}, ["bisphosphonate", "antiresorptive", "osteoclast"], ["CL:0000092"]),
    ("bmu_anti_rankl_blockade", "Anti-RANKL Monoclonal Antibody Blockade", "clinical-medical", "sage_teal", "dusty_plum", "bone_remodeling", {"phase": "rankl_opg", "mod": "inhibit"}, ["anti-rankl", "antiresorptive", "opg-mimetic"], ["GO:0045671"]),
    ("bmu_anti_sclerostin_anabolic", "Anti-Sclerostin Dual-Action Bone Anabolic", "clinical-medical", "sage_teal", "muted_ochre", "bone_remodeling", {"phase": "formation", "mod": "signal_up"}, ["anti-sclerostin", "anabolic", "wnt-activation"], ["GO:0001503"]),
    ("bmu_pth_intermittent_anabolic", "Intermittent PTH Anabolic Osteoblast Activation", "signaling-arrows", "slate_blue", "sage_teal", "bone_remodeling", {"phase": "formation", "lacuna_depth": 14.0, "mod": "signal_up"}, ["pth", "anabolic-window", "osteoblast"], ["CL:0000062"]),
    ("bmu_pth_continuous_catabolic", "Continuous PTH Hyperparathyroid Resorption", "clinical-medical", "terracotta", "muted_ochre", "bone_remodeling", {"phase": "resorption", "nuclei": 5, "mod": "signal_up"}, ["hyperparathyroidism", "pth", "bone-resorption"], ["DOID:11198"]),
    ("bmu_osteoclast_sealing_zone", "Osteoclast Actin Ring Sealing Zone (alphav-beta3)", "cells-immune", "muted_ochre", "dusty_plum", "bone_remodeling", {"phase": "resorption", "nuclei": 3, "lacuna_depth": 16.0}, ["sealing-zone", "integrin", "podosome-belt"], ["CL:0000092"]),
    ("bmu_cathepsin_k_inhibition", "Cathepsin K Selective Resorption Inhibitor", "clinical-medical", "dusty_plum", "sage_teal", "bone_remodeling", {"phase": "bisphosphonate", "nuclei": 3, "mod": "inhibit"}, ["cathepsin-k", "collagenolysis", "antiresorptive"], ["CL:0000092"]),
    ("bmu_m_csf_precursor", "M-CSF / RANKL Myeloid Osteoclast Fusion", "cells-immune", "terracotta", "slate_blue", "bone_remodeling", {"phase": "rankl_opg", "mod": "signal_up"}, ["m-csf", "monocyte-fusion", "osteoclast"], ["CL:0000092"]),
    ("bmu_osteoblast_mineralization", "Osteoblast Matrix Vesicle Hydroxyapatite Nucleation", "cells-immune", "muted_ochre", "slate_blue", "bone_remodeling", {"phase": "formation", "mod": "mineral"}, ["matrix-vesicles", "alp", "mineralization"], ["GO:0030282"]),
    ("bmu_osteocyte_sclerostin_release", "Unloaded Osteocyte Sclerostin Secretion", "signaling-arrows", "lab_graphite", "terracotta", "bone_remodeling", {"phase": "sclerostin", "mod": "signal_down"}, ["osteocyte", "sclerostin", "mechanoadaptation"], ["CL:0000137"]),
    ("bmu_estrogen_opg_protection", "Estrogen-Mediated OPG Induction & Osteoclast Apoptosis", "signaling-arrows", "sage_teal", "dusty_plum", "bone_remodeling", {"phase": "rankl_opg", "mod": "repair"}, ["estrogen", "opg", "bone-homeostasis"], ["GO:0046849"]),
    ("bmu_inflammatory_bone_erosion", "TNF-alpha / IL-17 Inflammatory Osteoclastogenesis", "cells-immune", "terracotta", "dusty_plum", "bone_remodeling", {"phase": "resorption", "nuclei": 5, "mod": "inflam"}, ["osteoimmunology", "tnf-alpha", "bone-erosion"], ["GO:0045453"]),
    ("bmu_bone_lining_cells", "Quiescent Bone Lining Cells & Canopy", "cells-immune", "slate_blue", "muted_ochre", "bone_remodeling", {"phase": "reversal", "mod": "scale_bar"}, ["bone-lining-cells", "bmu-canopy"], ["CL:0000062"]),
    ("bmu_osteoid_calcification_front", "Mineralization Front & Tetracycline Seam", "animals-anatomy", "muted_ochre", "sage_teal", "bone_remodeling", {"phase": "formation", "lacuna_depth": 20.0, "mod": "calcium"}, ["osteoid-seam", "mineralization-front"], ["GO:0030282"]),
    ("bmu_calcitonin_inhibition", "Calcitonin Rapid Osteoclast Retraction", "signaling-arrows", "sage_teal", "terracotta", "bone_remodeling", {"phase": "bisphosphonate", "nuclei": 4, "mod": "calcium"}, ["calcitonin", "osteoclast-inhibition"], ["CL:0000092"]),
    ("bmu_tgf_beta_coupling", "Matrix-Released TGF-beta MSC Recruitment", "signaling-arrows", "dusty_plum", "sage_teal", "bone_remodeling", {"phase": "reversal", "mod": "stem"}, ["tgf-beta", "msc-recruitment", "bone-coupling"], ["GO:0046849"]),
    ("bmu_runx2_osterix_differentiation", "Runx2 / Osterix Osteoblast Commitment", "cells-immune", "slate_blue", "muted_ochre", "bone_remodeling", {"phase": "formation", "mod": "stem"}, ["runx2", "osterix", "osteoblastogenesis"], ["GO:0001649"]),
    ("bmu_nfatc1_activation", "NFATc1 Master Osteoclast Differentiation", "signaling-arrows", "terracotta", "muted_ochre", "bone_remodeling", {"phase": "rankl_opg", "mod": "calcium"}, ["nfatc1", "rankl-signaling", "osteoclast"], ["GO:0030316"]),
    ("bmu_deep_resorption_pit", "High-Turnover Deep Howship's Pit", "clinical-medical", "terracotta", "lab_graphite", "bone_remodeling", {"phase": "resorption", "nuclei": 4, "lacuna_depth": 25.0}, ["bone-resorption", "high-turnover"], ["GO:0045453"]),
    ("bmu_alkaline_phosphatase_seam", "Bone-Specific ALP Osteoid Maturation", "labware-assays", "sage_teal", "slate_blue", "bone_remodeling", {"phase": "formation", "lacuna_depth": 16.0, "mod": "scale_bar"}, ["alkaline-phosphatase", "bone-turnover-marker"], ["NCIT:C16276"]),

    # =========================================================================
    # 05. FRACTURE HEALING STAGES (24 icons)
    # =========================================================================
    ("fx_heal_stage1_hematoma", "Fracture Healing Stage 1: Fracture Hematoma", "clinical-medical", "muted_ochre", "terracotta", "fracture_healing", {"stage": "hematoma"}, ["fracture-healing", "hematoma", "fibrin-clot"], ["GO:0042060"]),
    ("fx_heal_stage2_soft_callus", "Fracture Healing Stage 2: Soft Fibrocartilage Callus", "clinical-medical", "sage_teal", "muted_ochre", "fracture_healing", {"stage": "soft_callus"}, ["soft-callus", "fibrocartilage", "chondrogenesis"], ["GO:0042060"]),
    ("fx_heal_stage3_hard_callus", "Fracture Healing Stage 3: Hard Woven Bone Callus", "clinical-medical", "muted_ochre", "slate_blue", "fracture_healing", {"stage": "hard_callus"}, ["hard-callus", "woven-bone", "endochondral"], ["GO:0001958"]),
    ("fx_heal_stage4_remodeling", "Fracture Healing Stage 4: Cortical Remodeling", "clinical-medical", "slate_blue", "sage_teal", "fracture_healing", {"stage": "remodeling"}, ["cortical-remodeling", "wolffs-law", "bone-union"], ["GO:0046849"]),
    ("fx_heal_atrophic_nonunion", "Atrophic Fracture Nonunion (Fibrous Gap)", "clinical-medical", "lab_graphite", "terracotta", "fracture_healing", {"stage": "nonunion"}, ["nonunion", "atrophic-nonunion", "pseudoarthrosis"], ["HP:0002757"]),
    ("fx_heal_hypertrophic_nonunion", "Hypertrophic Elephant-Foot Nonunion", "clinical-medical", "muted_ochre", "terracotta", "fracture_healing", {"stage": "nonunion", "mod": "load_shear"}, ["hypertrophic-nonunion", "instability"], ["HP:0002757"]),
    ("fx_heal_malunion_angulation", "Angular / Translational Fracture Malunion", "clinical-medical", "terracotta", "muted_ochre", "fracture_healing", {"stage": "malunion"}, ["malunion", "deformity", "orthopedics"], ["DOID:0080015"]),
    ("fx_heal_hematoma_inflammation", "Acute Post-Fracture Inflammatory Cytokine Surge", "cells-immune", "terracotta", "dusty_plum", "fracture_healing", {"stage": "hematoma", "mod": "inflam"}, ["fracture-inflammation", "il6", "tnf-alpha"], ["GO:0006954"]),
    ("fx_heal_periosteal_msc", "Periosteal Stem Cell Callus Recruitment", "cells-immune", "sage_teal", "terracotta", "fracture_healing", {"stage": "soft_callus", "mod": "stem"}, ["periosteum", "msc", "callus-formation"], ["UBERON:0002515"]),
    ("fx_heal_angiogenesis_callus", "Callus Revascularization & Type H Vessels", "animals-anatomy", "muted_ochre", "terracotta", "fracture_healing", {"stage": "soft_callus", "mod": "vasc"}, ["angiogenesis", "type-h-vessels", "fracture"], ["GO:0001525"]),
    ("fx_heal_endochondral_bridge", "Endochondral Ossification Bridging Callus", "animals-anatomy", "muted_ochre", "sage_teal", "fracture_healing", {"stage": "hard_callus", "mod": "mineral"}, ["endochondral-ossification", "callus-bridge"], ["GO:0001958"]),
    ("fx_heal_primary_contact", "Primary Direct Cortical Healing (Zero Callus)", "clinical-medical", "slate_blue", "muted_ochre", "fracture_healing", {"stage": "remodeling", "mod": "load_comp"}, ["primary-healing", "rigid-fixation", "cutting-cone"], ["GO:0046849"]),
    ("fx_heal_secondary_relative", "Secondary Indirect Healing (Relative Stability)", "clinical-medical", "sage_teal", "slate_blue", "fracture_healing", {"stage": "hard_callus", "mod": "load_comp"}, ["secondary-healing", "relative-stability", "callus"], ["GO:0042060"]),
    ("fx_heal_delayed_union", "Delayed Fracture Union (Hypovascular)", "clinical-medical", "lab_graphite", "dusty_plum", "fracture_healing", {"stage": "soft_callus", "mod": "hypoxia"}, ["delayed-union", "ischemia", "smoking"], ["DOID:0080015"]),
    ("fx_heal_bmp2_acceleration", "BMP-2 Osteoinductive Callus Acceleration", "signaling-arrows", "sage_teal", "terracotta", "fracture_healing", {"stage": "hard_callus", "mod": "signal_up"}, ["bmp2", "osteoinduction", "fracture-repair"], ["GO:0030509"]),
    ("fx_heal_nsaid_impairment", "COX-2 / NSAID Prostaglandin Callus Inhibition", "clinical-medical", "dusty_plum", "terracotta", "fracture_healing", {"stage": "soft_callus", "mod": "inhibit"}, ["cox2", "prostaglandin", "impaired-healing"], ["GO:0042060"]),
    ("fx_heal_medullary_recanalization", "Medullary Canal Recanalization Phase", "animals-anatomy", "muted_ochre", "slate_blue", "fracture_healing", {"stage": "remodeling", "mod": "repair"}, ["medullary-canal", "remodeling", "union"], ["UBERON:0001439"]),
    ("fx_heal_infected_nonunion", "Septic Infected Fracture Nonunion", "clinical-medical", "terracotta", "dusty_plum", "fracture_healing", {"stage": "nonunion", "mod": "inflam"}, ["osteomyelitis", "infected-nonunion", "biofilm"], ["DOID:1039"]),
    ("fx_heal_hematoma_platelets", "Platelet-Derived PDGF/TGF-beta Fracture Clot", "cells-immune", "terracotta", "sage_teal", "fracture_healing", {"stage": "hematoma", "mod": "signal_up"}, ["pdgf", "platelets", "fracture-hematoma"], ["CL:0000233"]),
    ("fx_heal_periosteal_reaction", "Periosteal Codman / Onion-Skin Reaction", "clinical-medical", "slate_blue", "terracotta", "fracture_healing", {"stage": "hard_callus", "angle": 1.0}, ["periosteal-reaction", "bone-pathology"], ["UBERON:0002515"]),
    ("fx_heal_diabetic_impairment", "Diabetic Microangiopathic Impaired Callus", "clinical-medical", "dusty_plum", "lab_graphite", "fracture_healing", {"stage": "hematoma", "mod": "hypoxia"}, ["diabetic-bone", "impaired-fracture-healing"], ["DOID:9351"]),
    ("fx_heal_low_intensity_pulsed_us", "Low-Intensity Pulsed Ultrasound Callus Stimulation", "clinical-medical", "slate_blue", "sage_teal", "fracture_healing", {"stage": "soft_callus", "mod": "ultrasound"}, ["lipus", "mechanotransduction", "fracture-union"], ["GO:0042060"]),
    ("fx_heal_malunion_rotational", "Rotational Malunion Cortical Offset", "clinical-medical", "muted_ochre", "dusty_plum", "fracture_healing", {"stage": "malunion", "mod": "load_torsion"}, ["rotational-malunion", "osteotomy"], ["DOID:0080015"]),
    ("fx_heal_stress_remodel", "Stress Fracture Targeted Micro-Remodeling", "animals-anatomy", "sage_teal", "muted_ochre", "fracture_healing", {"stage": "remodeling", "angle": 1.0}, ["stress-fracture", "targeted-remodeling"], ["GO:0046849"]),

    # =========================================================================
    # 06. FRACTURE TYPES (26 icons)
    # =========================================================================
    ("fx_type_transverse", "Transverse Diaphyseal Bone Fracture", "clinical-medical", "muted_ochre", "terracotta", "fracture_type", {"ftype": "transverse"}, ["transverse-fracture", "diaphysis", "orthopedics"], ["DOID:0080015"]),
    ("fx_type_transverse_displaced", "Displaced Transverse Long Bone Fracture", "clinical-medical", "muted_ochre", "terracotta", "fracture_type", {"ftype": "transverse", "displaced": True}, ["displaced-fracture", "transverse"], ["DOID:0080015"]),
    ("fx_type_oblique", "Oblique Shear Bone Fracture", "clinical-medical", "muted_ochre", "terracotta", "fracture_type", {"ftype": "oblique"}, ["oblique-fracture", "shear-force"], ["DOID:0080015"]),
    ("fx_type_oblique_displaced", "Displaced Unstable Oblique Fracture", "clinical-medical", "slate_blue", "terracotta", "fracture_type", {"ftype": "oblique", "displaced": True}, ["oblique-fracture", "displacement"], ["DOID:0080015"]),
    ("fx_type_spiral", "Spiral Torsional Bone Fracture", "clinical-medical", "muted_ochre", "dusty_plum", "fracture_type", {"ftype": "spiral"}, ["spiral-fracture", "torsion"], ["DOID:0080015"]),
    ("fx_type_spiral_torsion", "Spiral Fracture with Rotational Torque Vector", "clinical-medical", "slate_blue", "terracotta", "fracture_type", {"ftype": "spiral", "mod": "load_torsion"}, ["spiral-fracture", "rotational-injury"], ["DOID:0080015"]),
    ("fx_type_comminuted", "Comminuted Multifragmentary Fracture", "clinical-medical", "terracotta", "muted_ochre", "fracture_type", {"ftype": "comminuted"}, ["comminuted-fracture", "high-energy-trauma"], ["DOID:0080015"]),
    ("fx_type_comminuted_displaced", "Displaced Comminuted Shatter Fracture", "clinical-medical", "terracotta", "lab_graphite", "fracture_type", {"ftype": "comminuted", "displaced": True}, ["comminuted-fracture", "bone-fragments"], ["DOID:0080015"]),
    ("fx_type_greenstick", "Pediatric Greenstick Incomplete Fracture", "clinical-medical", "sage_teal", "terracotta", "fracture_type", {"ftype": "greenstick"}, ["greenstick-fracture", "pediatric-bone"], ["DOID:0080015"]),
    ("fx_type_torus_buckle", "Pediatric Torus (Buckle) Compression Fracture", "clinical-medical", "sage_teal", "muted_ochre", "fracture_type", {"ftype": "greenstick", "mod": "load_comp"}, ["torus-fracture", "buckle-fracture", "pediatric"], ["DOID:0080015"]),
    ("fx_type_impacted", "Impacted Axial Compression Fracture", "clinical-medical", "muted_ochre", "terracotta", "fracture_type", {"ftype": "impacted"}, ["impacted-fracture", "axial-load"], ["DOID:0080015"]),
    ("fx_type_avulsion", "Tendon-Bone Avulsion Fracture", "clinical-medical", "slate_blue", "terracotta", "fracture_type", {"ftype": "avulsion"}, ["avulsion-fracture", "enthesis-trauma"], ["DOID:0080015"]),
    ("fx_type_stress_hairline", "Stress / Hairline Fatigue Fracture", "clinical-medical", "slate_blue", "dusty_plum", "fracture_type", {"ftype": "stress"}, ["stress-fracture", "hairline-crack", "overuse"], ["DOID:0080015"]),
    ("fx_type_insufficiency_stress", "Osteoporotic Insufficiency Stress Fracture", "clinical-medical", "muted_ochre", "dusty_plum", "fracture_type", {"ftype": "stress", "mod": "aging"}, ["insufficiency-fracture", "osteoporosis"], ["DOID:11476"]),
    ("fx_type_segmental", "Segmental Double-Level Diaphyseal Fracture", "clinical-medical", "terracotta", "slate_blue", "fracture_type", {"ftype": "segmental"}, ["segmental-fracture", "high-energy"], ["DOID:0080015"]),
    ("fx_type_segmental_displaced", "Displaced Segmental Shaft Fracture", "clinical-medical", "lab_graphite", "terracotta", "fracture_type", {"ftype": "segmental", "displaced": True}, ["segmental-fracture", "floating-segment"], ["DOID:0080015"]),
    ("fx_type_pathologic_lytic", "Pathologic Fracture Through Lytic Lesion", "clinical-medical", "dusty_plum", "terracotta", "fracture_type", {"ftype": "pathologic"}, ["pathologic-fracture", "lytic-lesion", "oncology"], ["DOID:0080015"]),
    ("fx_type_open_compound", "Open (Compound) Transverse Fracture", "clinical-medical", "terracotta", "terracotta", "fracture_type", {"ftype": "transverse", "open_fx": True}, ["open-fracture", "compound-fracture", "trauma"], ["DOID:0080015"]),
    ("fx_type_open_oblique", "Open Gustilo-Anderson Oblique Fracture", "clinical-medical", "muted_ochre", "terracotta", "fracture_type", {"ftype": "oblique", "open_fx": True, "displaced": True}, ["open-fracture", "soft-tissue-breach"], ["DOID:0080015"]),
    ("fx_type_open_comminuted", "Open High-Energy Comminuted Fracture", "clinical-medical", "lab_graphite", "terracotta", "fracture_type", {"ftype": "comminuted", "open_fx": True}, ["open-comminuted", "orthopedic-trauma"], ["DOID:0080015"]),
    ("fx_type_butterfly_fragment", "Bending Wedge (Butterfly) Fracture", "clinical-medical", "slate_blue", "terracotta", "fracture_type", {"ftype": "comminuted", "mod": "load_shear"}, ["butterfly-fragment", "bending-fracture"], ["DOID:0080015"]),
    ("fx_type_atypical_femoral", "Atypical Subtrochanteric Bisphosphonate Fracture", "clinical-medical", "dusty_plum", "muted_ochre", "fracture_type", {"ftype": "transverse", "mod": "inhibit"}, ["atypical-femoral-fracture", "lateral-cortex"], ["DOID:0080015"]),
    ("fx_type_avulsion_epiphyseal", "Apophyseal Growth-Center Avulsion", "clinical-medical", "sage_teal", "terracotta", "fracture_type", {"ftype": "avulsion", "mod": "load_tens"}, ["apophyseal-avulsion", "sports-medicine"], ["DOID:0080015"]),
    ("fx_type_pathologic_cyst", "Simple Bone Cyst Pathologic Fracture", "clinical-medical", "slate_blue", "muted_ochre", "fracture_type", {"ftype": "pathologic", "mod": "scale_bar"}, ["bone-cyst", "pathologic-fracture"], ["DOID:0080015"]),
    ("fx_type_impacted_metaphyseal", "Impacted Distal Radius Metaphyseal Fracture", "clinical-medical", "sage_teal", "terracotta", "fracture_type", {"ftype": "impacted", "displaced": True}, ["distal-radius", "impacted-fracture"], ["DOID:0080015"]),
    ("fx_type_vascular_compromise", "Fracture with Neurovascular Compromise", "clinical-medical", "terracotta", "slate_blue", "fracture_type", {"ftype": "oblique", "displaced": True, "mod": "vasc"}, ["vascular-injury", "fracture-emergency"], ["DOID:0080015"]),

    # =========================================================================
    # 07. INTERNAL FIXATION (24 icons)
    # =========================================================================
    ("fix_im_nail_locked", "Interlocking Intramedullary (IM) Nail", "clinical-medical", "slate_blue", "terracotta", "internal_fixation", {"device": "im_nail", "screws": 4}, ["intramedullary-nail", "orif", "fixation"], ["NCIT:C50076"]),
    ("fix_im_nail_dynamic", "Dynamic Unilateral-Locked IM Nail", "clinical-medical", "lab_graphite", "slate_blue", "internal_fixation", {"device": "im_nail", "screws": 2}, ["im-nail", "dynamization", "load-sharing"], ["NCIT:C50076"]),
    ("fix_im_nail_static", "Static Quadruple-Locked IM Nail", "clinical-medical", "slate_blue", "sage_teal", "internal_fixation", {"device": "im_nail", "screws": 4, "mod": "load_comp"}, ["static-locking", "im-nail", "femur"], ["NCIT:C50076"]),
    ("fix_im_nail_retrograde", "Retrograde Femoral Intramedullary Nail", "clinical-medical", "dusty_plum", "slate_blue", "internal_fixation", {"device": "im_nail", "screws": 3}, ["retrograde-nail", "distal-femur"], ["NCIT:C50076"]),
    ("fix_locking_plate_4", "Locking Compression Plate (LCP) 4-Screw", "clinical-medical", "slate_blue", "terracotta", "internal_fixation", {"device": "plate", "screws": 4}, ["locking-plate", "lcp", "osteosynthesis"], ["NCIT:C50076"]),
    ("fix_locking_plate_6", "Bridge Locking Plate (6-Screw Comminuted)", "clinical-medical", "lab_graphite", "terracotta", "internal_fixation", {"device": "plate", "screws": 6}, ["bridge-plating", "mifpo", "locking-plate"], ["NCIT:C50076"]),
    ("fix_dcp_compression", "Dynamic Compression Plate (Primary Healing)", "clinical-medical", "sage_teal", "slate_blue", "internal_fixation", {"device": "plate", "screws": 4, "mod": "load_comp"}, ["dcp", "absolute-stability", "compression-plate"], ["NCIT:C50076"]),
    ("fix_buttress_plate", "Periarticular Buttress Support Plate", "clinical-medical", "muted_ochre", "slate_blue", "internal_fixation", {"device": "plate", "screws": 5}, ["buttress-plate", "tibial-plateau"], ["NCIT:C50076"]),
    ("fix_dhs_sliding_hip", "Dynamic Hip Screw (DHS) Sliding Plate", "clinical-medical", "slate_blue", "terracotta", "internal_fixation", {"device": "dhs"}, ["dynamic-hip-screw", "intertrochanteric", "hip-fx"], ["NCIT:C50076"]),
    ("fix_dhs_compression", "Sliding Hip Screw Controlled Impaction", "clinical-medical", "lab_graphite", "muted_ochre", "internal_fixation", {"device": "dhs", "mod": "load_comp"}, ["hip-fixation", "sliding-screw"], ["NCIT:C50076"]),
    ("fix_tension_band_wire", "Tension Band Wiring (Patella / Olecranon)", "clinical-medical", "slate_blue", "terracotta", "internal_fixation", {"device": "tension_band"}, ["tension-band", "k-wire", "cerclage"], ["NCIT:C50076"]),
    ("fix_tension_band_load", "Tension Band Tensile-to-Compressive Conversion", "clinical-medical", "sage_teal", "terracotta", "internal_fixation", {"device": "tension_band", "mod": "load_tens"}, ["tension-band", "biomechanics", "patella"], ["NCIT:C50076"]),
    ("fix_lag_screw_interfrag", "Interfragmentary Compression Lag Screw", "clinical-medical", "slate_blue", "terracotta", "internal_fixation", {"device": "lag_screw"}, ["lag-screw", "interfragmentary-compression"], ["NCIT:C50076"]),
    ("fix_cannulated_screw", "Cannulated Partially Threaded Bone Screw", "clinical-medical", "lab_graphite", "sage_teal", "internal_fixation", {"device": "lag_screw", "mod": "load_comp"}, ["cannulated-screw", "femoral-neck"], ["NCIT:C50076"]),
    ("fix_suture_anchor_threaded", "Threaded Cortical Suture Anchor", "clinical-medical", "slate_blue", "sage_teal", "internal_fixation", {"device": "anchor"}, ["suture-anchor", "rotator-cuff", "bankart"], ["NCIT:C50076"]),
    ("fix_suture_anchor_bio", "Bioabsorbable PLLA Suture Anchor", "clinical-medical", "sage_teal", "muted_ochre", "internal_fixation", {"device": "anchor", "mod": "repair"}, ["bioabsorbable-anchor", "tendon-repair"], ["NCIT:C50076"]),
    ("fix_suture_anchor_double_row", "Double-Row Tendon-to-Bone Suture Anchor", "clinical-medical", "dusty_plum", "terracotta", "internal_fixation", {"device": "anchor", "mod": "suture"}, ["double-row-repair", "enthesis-fixation"], ["NCIT:C50076"]),
    ("fix_im_nail_antibiotic", "Antibiotic-Coated Intramedullary Nail", "clinical-medical", "sage_teal", "terracotta", "internal_fixation", {"device": "im_nail", "screws": 4, "mod": "inflam"}, ["antibiotic-nail", "infection-prophylaxis"], ["NCIT:C50076"]),
    ("fix_plate_stress_shielding", "Rigid Plate Cortical Stress Shielding", "clinical-medical", "lab_graphite", "dusty_plum", "internal_fixation", {"device": "plate", "screws": 6, "mod": "signal_down"}, ["stress-shielding", "bone-remodeling", "plate"], ["NCIT:C50076"]),
    ("fix_plate_hardware_failure", "Fatigue Plate / Screw Loosening", "clinical-medical", "terracotta", "lab_graphite", "internal_fixation", {"device": "plate", "screws": 4, "mod": "load_shear"}, ["hardware-failure", "screw-cutout"], ["NCIT:C50076"]),
    ("fix_dhs_osteoporotic", "Osteoporotic Hip Screw Augmentation", "clinical-medical", "muted_ochre", "terracotta", "internal_fixation", {"device": "dhs", "mod": "aging"}, ["fragility-hip-fracture", "cement-augmentation"], ["NCIT:C50076"]),
    ("fix_lag_screw_bio", "Bioabsorbable Magnesium Interference Screw", "clinical-medical", "sage_teal", "muted_ochre", "internal_fixation", {"device": "lag_screw", "mod": "mineral"}, ["magnesium-implant", "bioresorbable-screw"], ["NCIT:C50076"]),
    ("fix_im_nail_reamed", "Reamed Tibial Intramedullary Nail", "clinical-medical", "muted_ochre", "slate_blue", "internal_fixation", {"device": "im_nail", "screws": 4, "mod": "vasc"}, ["tibial-nail", "reaming", "orthopedics"], ["NCIT:C50076"]),
    ("fix_plate_carbon_peek", "Radiolucent Carbon-PEEK Fracture Plate", "clinical-medical", "dusty_plum", "sage_teal", "internal_fixation", {"device": "plate", "screws": 5, "mod": "scale_bar"}, ["carbon-peek", "radiolucent-plate"], ["NCIT:C50076"]),

    # =========================================================================
    # 08. EXTERNAL FIXATORS & ARTHROPLASTY (24 icons)
    # =========================================================================
    ("extfix_unilateral_bar", "Unilateral Monolateral External Fixator", "clinical-medical", "lab_graphite", "terracotta", "external_arthroplasty", {"mode": "ext_unilateral"}, ["external-fixator", "schanz-pins", "damage-control"], ["NCIT:C50076"]),
    ("extfix_damage_control", "Damage-Control Orthopedics Spanning Fixator", "clinical-medical", "slate_blue", "terracotta", "external_arthroplasty", {"mode": "ext_unilateral", "mod": "load_comp"}, ["dco", "external-fixation", "polytrauma"], ["NCIT:C50076"]),
    ("extfix_circular_ring", "Circular Multiplanar Ring External Fixator", "clinical-medical", "slate_blue", "muted_ochre", "external_arthroplasty", {"mode": "ext_ring"}, ["ring-fixator", "distraction-osteogenesis"], ["NCIT:C50076"]),
    ("extfix_limb_lengthening", "Distraction Osteogenesis Limb Lengthening Frame", "clinical-medical", "sage_teal", "terracotta", "external_arthroplasty", {"mode": "ext_ring", "mod": "load_tens"}, ["limb-lengthening", "callotasis", "ring-frame"], ["NCIT:C50076"]),
    ("extfix_pin_tract_infection", "External Fixator Pin-Tract Inflammation", "clinical-medical", "terracotta", "dusty_plum", "external_arthroplasty", {"mode": "ext_unilateral", "mod": "inflam"}, ["pin-tract-infection", "external-fixator"], ["NCIT:C50076"]),
    ("arthroplasty_total_hip", "Total Hip Arthroplasty (THA) Prosthesis", "clinical-medical", "slate_blue", "muted_ochre", "external_arthroplasty", {"mode": "hip_tha"}, ["total-hip-arthroplasty", "hip-replacement", "stem"], ["NCIT:C15254"]),
    ("arthroplasty_hip_uncemented", "Uncemented Porous-Coated Hip Osseointegration", "clinical-medical", "sage_teal", "muted_ochre", "external_arthroplasty", {"mode": "hip_tha", "mod": "mineral"}, ["osseointegration", "uncemented-tha", "titanium"], ["NCIT:C15254"]),
    ("arthroplasty_hip_ceramic", "Ceramic-on-Polyethylene Hip Bearing", "clinical-medical", "dusty_plum", "slate_blue", "external_arthroplasty", {"mode": "hip_tha", "mod": "repair"}, ["ceramic-head", "uhmwpe", "tribology"], ["NCIT:C15254"]),
    ("arthroplasty_hip_loosening", "Periprosthetic Osteolysis & Aseptic Loosening", "clinical-medical", "terracotta", "lab_graphite", "external_arthroplasty", {"mode": "hip_tha", "mod": "inflam"}, ["aseptic-loosening", "wear-debris", "osteolysis"], ["NCIT:C15254"]),
    ("arthroplasty_hip_infection", "Periprosthetic Joint Infection (PJI) Biofilm", "clinical-medical", "terracotta", "dusty_plum", "external_arthroplasty", {"mode": "hip_tha", "mod": "hypoxia"}, ["pji", "prosthetic-infection", "biofilm"], ["NCIT:C15254"]),
    ("arthroplasty_total_knee", "Total Knee Arthroplasty (TKA) Bicondylar Implant", "clinical-medical", "slate_blue", "sage_teal", "external_arthroplasty", {"mode": "knee_tka"}, ["total-knee-arthroplasty", "tka", "tibial-tray"], ["NCIT:C15254"]),
    ("arthroplasty_knee_cemented", "Cemented PMMA Total Knee Prosthesis", "clinical-medical", "lab_graphite", "muted_ochre", "external_arthroplasty", {"mode": "knee_tka", "mod": "mineral"}, ["pmma-cement", "knee-replacement"], ["NCIT:C15254"]),
    ("arthroplasty_knee_poly_wear", "Polyethylene Tibial Liner Delamination Wear", "clinical-medical", "terracotta", "slate_blue", "external_arthroplasty", {"mode": "knee_tka", "mod": "load_shear"}, ["polyethylene-wear", "tka-revision"], ["NCIT:C15254"]),
    ("arthroplasty_knee_robotic", "Kinematics-Aligned Total Knee Arthroplasty", "clinical-medical", "sage_teal", "slate_blue", "external_arthroplasty", {"mode": "knee_tka", "mod": "scale_bar"}, ["kinematic-alignment", "knee-arthroplasty"], ["NCIT:C15254"]),
    ("arthroplasty_reverse_shoulder", "Reverse Total Shoulder Arthroplasty (rTSA)", "clinical-medical", "slate_blue", "terracotta", "external_arthroplasty", {"mode": "shoulder"}, ["reverse-shoulder", "glenosphere", "rotator-cuff"], ["NCIT:C15254"]),
    ("arthroplasty_anatomic_shoulder", "Anatomic Total Shoulder Replacement", "clinical-medical", "sage_teal", "muted_ochre", "external_arthroplasty", {"mode": "shoulder", "mod": "repair"}, ["shoulder-arthroplasty", "glenoid", "humeral-stem"], ["NCIT:C15254"]),
    ("arthroplasty_shoulder_notching", "Scapular Notching in Reverse Shoulder Implant", "clinical-medical", "terracotta", "lab_graphite", "external_arthroplasty", {"mode": "shoulder", "mod": "load_shear"}, ["scapular-notching", "rtsa-complication"], ["NCIT:C15254"]),
    ("extfix_deformity_correction", "Hexapod Multiplanar Deformity Correction Frame", "clinical-medical", "dusty_plum", "sage_teal", "external_arthroplasty", {"mode": "ext_ring", "mod": "scale_bar"}, ["deformity-correction", "osteotomy", "ring-fixator"], ["NCIT:C50076"]),
    ("extfix_bone_transport", "Segmental Bone Transport Ring Fixator", "clinical-medical", "muted_ochre", "slate_blue", "external_arthroplasty", {"mode": "ext_ring", "mod": "signal_up"}, ["bone-transport", "critical-defect"], ["NCIT:C50076"]),
    ("arthroplasty_hip_dislocation", "Posterior Hip Prosthesis Instability", "clinical-medical", "dusty_plum", "terracotta", "external_arthroplasty", {"mode": "hip_tha", "mod": "load_torsion"}, ["hip-dislocation", "tha-instability"], ["NCIT:C15254"]),
    ("arthroplasty_knee_cruciate_retaining", "Cruciate-Retaining Total Knee Implant", "clinical-medical", "muted_ochre", "sage_teal", "external_arthroplasty", {"mode": "knee_tka", "mod": "repair"}, ["cruciate-retaining", "knee-implant"], ["NCIT:C15254"]),
    ("arthroplasty_knee_revision_stem", "Revision Total Knee Stemmed Prosthesis", "clinical-medical", "lab_graphite", "terracotta", "external_arthroplasty", {"mode": "knee_tka", "mod": "load_comp"}, ["revision-tka", "metaphyseal-cone"], ["NCIT:C15254"]),
    ("extfix_hybrid_periarticular", "Hybrid Ring-Bar Periarticular Fixator", "clinical-medical", "lab_graphite", "sage_teal", "external_arthroplasty", {"mode": "ext_unilateral", "mod": "scale_bar"}, ["hybrid-fixator", "pilon-fracture"], ["NCIT:C50076"]),
    ("arthroplasty_periprosthetic_fx", "Periprosthetic Femoral Stem Fracture", "clinical-medical", "terracotta", "muted_ochre", "external_arthroplasty", {"mode": "hip_tha", "mod": "load_comp"}, ["periprosthetic-fracture", "vancouver-classification"], ["DOID:0080015"]),

    # =========================================================================
    # 09. SYNOVIAL JOINT & ARTICULAR CARTILAGE ZONES (25 icons)
    # =========================================================================
    ("synovial_joint_healthy", "Healthy Diarthrodial Synovial Joint", "animals-anatomy", "slate_blue", "sage_teal", "synovial_joint", {"mode": "full_joint"}, ["synovial-joint", "diarthrosis", "cartilage"], ["UBERON:0002217"]),
    ("articular_cartilage_4zones", "Hyaline Articular Cartilage (4 Zones & Tidemark)", "animals-anatomy", "slate_blue", "terracotta", "synovial_joint", {"mode": "cartilage_zones"}, ["hyaline-cartilage", "tidemark", "chondrocytes"], ["UBERON:0001994"]),
    ("cartilage_benninghoff_arcade", "Benninghoff Collagen II Arcade Architecture", "animals-anatomy", "sage_teal", "slate_blue", "synovial_joint", {"mode": "cartilage_zones", "mod": "load_comp"}, ["benninghoff-arcade", "collagen-ii", "cartilage"], ["UBERON:0001994"]),
    ("cartilage_superficial_lubricin", "Superficial Tangential Zone & Lubricin (PRG4)", "proteins-molecules", "sage_teal", "muted_ochre", "synovial_joint", {"mode": "cartilage_zones", "mod": "load_shear"}, ["lubricin", "prg4", "boundary-lubrication"], ["UBERON:0001994"]),
    ("cartilage_aggrecan_swelling", "Deep-Zone Aggrecan Proteoglycan Osmotic Swelling", "proteins-molecules", "dusty_plum", "slate_blue", "synovial_joint", {"mode": "cartilage_zones", "mod": "signal_up"}, ["aggrecan", "proteoglycan", "compressive-modulus"], ["UBERON:0001994"]),
    ("cartilage_tidemark_advancement", "Calcified Zone Tidemark Duplication", "clinical-medical", "muted_ochre", "terracotta", "synovial_joint", {"mode": "cartilage_zones", "mod": "mineral"}, ["tidemark", "calcified-cartilage", "subchondral"], ["UBERON:0001994"]),
    ("synovial_joint_effusion", "Synovial Joint Effusion (Hydrops)", "clinical-medical", "slate_blue", "terracotta", "synovial_joint", {"mode": "effusion"}, ["joint-effusion", "synovial-fluid", "swelling"], ["HP:0025439"]),
    ("synovial_joint_hemarthrosis", "Acute Traumatic Hemarthrosis", "clinical-medical", "terracotta", "terracotta", "synovial_joint", {"mode": "effusion", "mod": "vasc"}, ["hemarthrosis", "intra-articular-bleed"], ["HP:0005261"]),
    ("synovial_joint_synovitis", "Inflammatory Proliferative Synovitis", "clinical-medical", "muted_ochre", "terracotta", "synovial_joint", {"mode": "synovitis"}, ["synovitis", "synovial-hyperplasia", "inflammation"], ["DOID:12553"]),
    ("synovial_fluid_hyaluronan", "Hyaluronan Viscoelastic Synovial Lubrication", "proteins-molecules", "sage_teal", "slate_blue", "synovial_joint", {"mode": "full_joint", "mod": "load_shear"}, ["hyaluronan", "synovial-fluid", "viscosupplementation"], ["UBERON:0001090"]),
    ("synovial_capsule_fibrosis", "Adhesive Capsulitis (Joint Capsule Fibrosis)", "clinical-medical", "dusty_plum", "lab_graphite", "synovial_joint", {"mode": "full_joint", "mod": "fibrosis"}, ["adhesive-capsulitis", "frozen-shoulder", "fibrosis"], ["DOID:0060641"]),
    ("synovial_fibroblast_fls", "Synovial Intimal Fibroblast-Like Synoviocytes", "cells-immune", "sage_teal", "terracotta", "synovial_joint", {"mode": "synovitis", "mod": "inflam"}, ["fls", "synoviocyte", "synovial-intima"], ["CL:0000215"]),
    ("synovial_macrophage_lining", "Resident Synovial Lining Macrophage Barrier", "cells-immune", "slate_blue", "sage_teal", "synovial_joint", {"mode": "full_joint", "mod": "repair"}, ["synovial-macrophage", "joint-homeostasis"], ["CL:0000235"]),
    ("cartilage_chondrocyte_cluster", "Osteoarthritic Chondrocyte Cloning Clusters", "cells-immune", "terracotta", "slate_blue", "synovial_joint", {"mode": "cartilage_zones", "mod": "inflam"}, ["chondrocyte-cloning", "cartilage-degeneration"], ["CL:0000138"]),
    ("cartilage_avascular_hypoxia", "Avascular Hyaline Cartilage Hypoxic Niche (HIF-1a)", "animals-anatomy", "slate_blue", "dusty_plum", "synovial_joint", {"mode": "cartilage_zones", "mod": "hypoxia"}, ["avascular-cartilage", "hif1a", "hypoxia"], ["UBERON:0001994"]),
    ("cartilage_microfracture_marrow", "Microfracture Subchondral Marrow Stimulation", "clinical-medical", "sage_teal", "terracotta", "synovial_joint", {"mode": "cartilage_zones", "mod": "stem"}, ["microfracture", "cartilage-repair", "fibrocartilage"], ["UBERON:0001994"]),
    ("cartilage_osteochondral_defect", "Focal Osteochondral Defect (OCD)", "clinical-medical", "terracotta", "muted_ochre", "synovial_joint", {"mode": "cartilage_zones", "mod": "biopsy"}, ["ocd", "osteochondral-lesion", "cartilage"], ["DOID:12714"]),
    ("synovial_joint_loading", "Cyclic Compressive Joint Loading", "animals-anatomy", "muted_ochre", "slate_blue", "synovial_joint", {"mode": "full_joint", "mod": "load_comp"}, ["joint-biomechanics", "cyclic-loading"], ["UBERON:0002217"]),
    ("synovial_joint_arthrocentesis", "Diagnostic Arthrocentesis Effusion Aspiration", "clinical-medical", "slate_blue", "dusty_plum", "synovial_joint", {"mode": "effusion", "mod": "signal_up"}, ["arthrocentesis", "joint-aspiration"], ["UBERON:0001090"]),
    ("synovial_joint_innervation", "Articular Capsule Nociceptive Innervation", "animals-anatomy", "dusty_plum", "terracotta", "synovial_joint", {"mode": "full_joint", "mod": "nerve"}, ["joint-pain", "nociceptors", "capsule"], ["UBERON:0002217"]),
    ("cartilage_mmp13_degradation", "MMP-13 / ADAMTS-5 Matrix Degradation", "signaling-arrows", "terracotta", "dusty_plum", "synovial_joint", {"mode": "cartilage_zones", "mod": "signal_down"}, ["mmp13", "adamts5", "aggrecanase"], ["GO:0030574"]),
    ("cartilage_sox9_homeostasis", "SOX9 Chondrogenic Matrix Homeostasis", "signaling-arrows", "sage_teal", "slate_blue", "synovial_joint", {"mode": "cartilage_zones", "mod": "repair"}, ["sox9", "col2a1", "chondrogenesis"], ["GO:0051216"]),
    ("synovial_joint_viscosupplement", "Intra-Articular Hyaluronate Injection", "clinical-medical", "sage_teal", "muted_ochre", "synovial_joint", {"mode": "effusion", "mod": "repair"}, ["viscosupplementation", "intra-articular"], ["UBERON:0002217"]),
    ("synovial_joint_villous_synovitis", "Pigmented Villonodular Synovitis (TGCT)", "clinical-medical", "dusty_plum", "terracotta", "synovial_joint", {"mode": "synovitis", "mod": "vasc"}, ["pvns", "tgct", "synovial-tumor"], ["DOID:4239"]),
    ("cartilage_elastography_stiffness", "Articular Cartilage Indentation Stiffness Map", "labware-assays", "lab_graphite", "sage_teal", "synovial_joint", {"mode": "cartilage_zones", "mod": "scale_bar"}, ["cartilage-stiffness", "biomechanical-testing"], ["UBERON:0001994"]),

    # =========================================================================
    # 10. KNEE LIGAMENTS & MENISCUS (22 icons)
    # =========================================================================
    ("knee_cruciates_intact", "Intact Knee Cruciate (ACL/PCL) & Collateral Ligaments", "animals-anatomy", "slate_blue", "sage_teal", "knee_ligaments", {"lesion": "intact"}, ["acl", "pcl", "knee-ligaments", "meniscus"], ["UBERON:0001465"]),
    ("knee_acl_complete_tear", "Complete Anterior Cruciate Ligament (ACL) Rupture", "clinical-medical", "slate_blue", "terracotta", "knee_ligaments", {"lesion": "acl_tear"}, ["acl-tear", "sports-injury", "knee-instability"], ["DOID:0080015"]),
    ("knee_pcl_rupture", "Posterior Cruciate Ligament (PCL) Tear", "clinical-medical", "dusty_plum", "terracotta", "knee_ligaments", {"lesion": "pcl_tear"}, ["pcl-tear", "dashboard-injury", "knee"], ["UBERON:0001465"]),
    ("knee_mcl_sprain", "Medial Collateral Ligament (MCL) Valgus Tear", "clinical-medical", "muted_ochre", "terracotta", "knee_ligaments", {"lesion": "mcl_tear"}, ["mcl-sprain", "valgus-stress", "knee"], ["UBERON:0001465"]),
    ("knee_acl_graft_recon", "ACL Autograft Tunnel Reconstruction", "clinical-medical", "slate_blue", "sage_teal", "knee_ligaments", {"lesion": "graft"}, ["acl-reconstruction", "autograft", "orthopedics"], ["NCIT:C15254"]),
    ("knee_menisci_axial_intact", "Medial & Lateral Menisci (Axial Tibial Plateau)", "animals-anatomy", "sage_teal", "slate_blue", "knee_ligaments", {"lesion": "meniscus_top"}, ["meniscus", "tibial-plateau", "fibrocartilage"], ["UBERON:0001465"]),
    ("knee_meniscus_bucket_handle", "Displaced Bucket-Handle Meniscal Tear", "clinical-medical", "sage_teal", "terracotta", "knee_ligaments", {"lesion": "bucket_handle"}, ["bucket-handle-tear", "locked-knee", "meniscus"], ["DOID:0080015"]),
    ("knee_meniscus_radial_tear", "Radial Meniscal Hoop-Stress Tear", "clinical-medical", "muted_ochre", "terracotta", "knee_ligaments", {"lesion": "radial_tear"}, ["radial-tear", "meniscus", "hoop-stress"], ["DOID:0080015"]),
    ("knee_unhappy_triad", "Unhappy Triad (ACL + MCL + Medial Meniscus)", "clinical-medical", "terracotta", "dusty_plum", "knee_ligaments", {"lesion": "acl_tear", "mod": "load_torsion"}, ["unhappy-triad", "acl-mcl-meniscus"], ["UBERON:0001465"]),
    ("knee_pivot_shift_torsion", "ACL Pivot-Shift Rotational Instability", "clinical-medical", "slate_blue", "terracotta", "knee_ligaments", {"lesion": "acl_tear", "mod": "load_shear"}, ["pivot-shift", "lachman", "acl-instability"], ["UBERON:0001465"]),
    ("knee_meniscus_red_white_zone", "Meniscal Red-Red Vascular vs White-White Avascular Zone", "animals-anatomy", "terracotta", "sage_teal", "knee_ligaments", {"lesion": "meniscus_top", "mod": "vasc"}, ["red-zone", "meniscal-vascularity", "healing"], ["UBERON:0001465"]),
    ("knee_meniscus_suture_repair", "All-Inside Meniscal Suture Repair", "clinical-medical", "sage_teal", "slate_blue", "knee_ligaments", {"lesion": "bucket_handle", "mod": "suture"}, ["meniscal-repair", "arthroscopy", "suture"], ["NCIT:C15254"]),
    ("knee_meniscus_root_avulsion", "Posterior Meniscal Root Avulsion", "clinical-medical", "dusty_plum", "terracotta", "knee_ligaments", {"lesion": "radial_tear", "mod": "load_comp"}, ["meniscal-root-tear", "extrusion", "oa-risk"], ["UBERON:0001465"]),
    ("knee_acl_hamstring_graft", "Hamstring Tendon Double-Bundle ACL Graft", "clinical-medical", "sage_teal", "muted_ochre", "knee_ligaments", {"lesion": "graft", "mod": "repair"}, ["hamstring-graft", "acl-ligamentization"], ["NCIT:C15254"]),
    ("knee_acl_btb_graft", "Bone-Patellar Tendon-Bone (BTB) ACL Graft", "clinical-medical", "muted_ochre", "slate_blue", "knee_ligaments", {"lesion": "graft", "mod": "mineral"}, ["btb-graft", "acl-reconstruction"], ["NCIT:C15254"]),
    ("knee_acl_graft_failure", "ACL Graft Tunnel Widening & Failure", "clinical-medical", "terracotta", "lab_graphite", "knee_ligaments", {"lesion": "graft", "mod": "load_shear"}, ["graft-failure", "tunnel-widening"], ["NCIT:C15254"]),
    ("knee_pcl_posterior_sag", "PCL Posterior Tibial Sag Biomechanics", "clinical-medical", "slate_blue", "dusty_plum", "knee_ligaments", {"lesion": "pcl_tear", "mod": "load_shear"}, ["posterior-drawer", "pcl-deficiency"], ["UBERON:0001465"]),
    ("knee_mcl_healing_conservative", "Extra-Articular MCL Intrinsic Healing", "clinical-medical", "sage_teal", "terracotta", "knee_ligaments", {"lesion": "mcl_tear", "mod": "repair"}, ["mcl-healing", "nonoperative", "ligament"], ["UBERON:0001465"]),
    ("knee_meniscus_hoop_compression", "Meniscal Circumferential Hoop-Stress Distribution", "animals-anatomy", "slate_blue", "muted_ochre", "knee_ligaments", {"lesion": "meniscus_top", "mod": "load_comp"}, ["hoop-stress", "meniscal-biomechanics"], ["UBERON:0001465"]),
    ("knee_discoid_meniscus", "Congenital Discoid Lateral Meniscus", "clinical-medical", "dusty_plum", "sage_teal", "knee_ligaments", {"lesion": "meniscus_top", "mod": "scale_bar"}, ["discoid-meniscus", "pediatric-knee"], ["HP:0005060"]),
    ("knee_post_acl_oa", "Post-Traumatic Osteoarthritis After ACL Tear", "clinical-medical", "terracotta", "muted_ochre", "knee_ligaments", {"lesion": "acl_tear", "mod": "inflam"}, ["ptoa", "post-traumatic-oa", "acl"], ["DOID:8398"]),
    ("knee_proprioception_acl", "ACL Mechanoreceptor Proprioceptive Feedback", "animals-anatomy", "sage_teal", "dusty_plum", "knee_ligaments", {"lesion": "intact", "mod": "nerve"}, ["proprioception", "acl-mechanoreceptors"], ["UBERON:0001465"]),

    # =========================================================================
    # 11. ARTHRITIS PATHOLOGY (24 icons)
    # =========================================================================
    ("arthritis_oa_cartilage_loss", "Osteoarthritis (Cartilage Fibrillation, Osteophytes, Cysts)", "clinical-medical", "muted_ochre", "terracotta", "arthritis_pathology", {"kind": "oa"}, ["osteoarthritis", "osteophyte", "subchondral-cyst"], ["DOID:8398"]),
    ("arthritis_ra_pannus", "Rheumatoid Arthritis Synovial Pannus & Marginal Erosion", "clinical-medical", "slate_blue", "terracotta", "arthritis_pathology", {"kind": "ra"}, ["rheumatoid-arthritis", "pannus", "bone-erosion"], ["DOID:7148"]),
    ("arthritis_gout_msu_tophus", "Gouty Arthritis Monosodium Urate (MSU) Tophus", "clinical-medical", "muted_ochre", "dusty_plum", "arthritis_pathology", {"kind": "gout"}, ["gout", "msu-crystals", "tophus", "hyperuricemia"], ["DOID:13189"]),
    ("arthritis_cppd_pseudogout", "CPPD Pseudogout Rhomboid Crystal Chondrocalcinosis", "clinical-medical", "slate_blue", "sage_teal", "arthritis_pathology", {"kind": "cppd"}, ["cppd", "pseudogout", "chondrocalcinosis"], ["DOID:0050741"]),
    ("arthritis_septic_purulent", "Acute Septic Bacterial Arthritis", "clinical-medical", "terracotta", "dusty_plum", "arthritis_pathology", {"kind": "septic"}, ["septic-arthritis", "purulent-effusion", "emergency"], ["DOID:1039"]),
    ("arthritis_ankylosing_bridge", "Ankylosing Spondylitis Bridging Syndesmophytes", "clinical-medical", "lab_graphite", "slate_blue", "arthritis_pathology", {"kind": "ankylosing"}, ["ankylosing-spondylitis", "syndesmophyte", "hla-b27"], ["DOID:7147"]),
    ("arthritis_oa_early_fissure", "Early Osteoarthritis Superficial Cartilage Fibrillation", "clinical-medical", "sage_teal", "terracotta", "arthritis_pathology", {"kind": "oa", "mod": "load_shear"}, ["early-oa", "cartilage-fibrillation"], ["DOID:8398"]),
    ("arthritis_oa_endstage_eburnation", "End-Stage OA Subchondral Bone-on-Bone Eburnation", "clinical-medical", "lab_graphite", "terracotta", "arthritis_pathology", {"kind": "oa", "mod": "load_comp"}, ["eburnation", "severe-oa", "joint-space-loss"], ["DOID:8398"]),
    ("arthritis_ra_tnf_il6_flare", "RA Cytokine-Driven Pannus Angiogenesis", "cells-immune", "terracotta", "dusty_plum", "arthritis_pathology", {"kind": "ra", "mod": "inflam"}, ["ra-flare", "tnf-alpha", "il6", "synovitis"], ["DOID:7148"]),
    ("arthritis_ra_biologic_remission", "DMARD / Biologic Rheumatoid Pannus Remission", "clinical-medical", "sage_teal", "slate_blue", "arthritis_pathology", {"kind": "ra", "mod": "inhibit"}, ["dmard", "tnf-inhibitor", "ra-remission"], ["DOID:7148"]),
    ("arthritis_gout_nlrp3_flare", "Gout MSU Crystal NLRP3 Inflammasome IL-1beta Flare", "cells-immune", "terracotta", "muted_ochre", "arthritis_pathology", {"kind": "gout", "mod": "inflam"}, ["nlrp3", "il1-beta", "gout-flare"], ["DOID:13189"]),
    ("arthritis_gout_urate_lowering", "Urate-Lowering Therapy Tophus Dissolution", "clinical-medical", "sage_teal", "dusty_plum", "arthritis_pathology", {"kind": "gout", "mod": "signal_down"}, ["allopurinol", "tophus-resolution", "gout"], ["DOID:13189"]),
    ("arthritis_psoriatic_erosive", "Psoriatic Arthritis Pencil-in-Cup & Enthesitis", "clinical-medical", "dusty_plum", "terracotta", "arthritis_pathology", {"kind": "ra", "mod": "mineral"}, ["psoriatic-arthritis", "il17", "enthesitis"], ["DOID:9008"]),
    ("arthritis_oa_osteophyte_spur", "Marginal Osteophyte Endochondral Spur Growth", "clinical-medical", "muted_ochre", "slate_blue", "arthritis_pathology", {"kind": "oa", "mod": "signal_up"}, ["osteophyte", "bone-spur", "oa"], ["DOID:8398"]),
    ("arthritis_oa_nociception", "Subchondral Bone Nociceptive Sprouting in OA", "animals-anatomy", "dusty_plum", "terracotta", "arthritis_pathology", {"kind": "oa", "mod": "nerve"}, ["oa-pain", "ngf", "subchondral-nerves"], ["DOID:8398"]),
    ("arthritis_septic_cartilage_lysis", "Bacterial Protease Rapid Chondrolysis", "clinical-medical", "terracotta", "lab_graphite", "arthritis_pathology", {"kind": "septic", "mod": "signal_down"}, ["chondrolysis", "staph-aureus", "septic-joint"], ["DOID:1039"]),
    ("arthritis_septic_lavage", "Arthroscopic Joint Washout & Debridement", "clinical-medical", "slate_blue", "sage_teal", "arthritis_pathology", {"kind": "septic", "mod": "repair"}, ["joint-lavage", "septic-arthritis-treatment"], ["DOID:1039"]),
    ("arthritis_cppd_calcification", "Fibrocartilage Pyrophosphate Calcification", "clinical-medical", "muted_ochre", "slate_blue", "arthritis_pathology", {"kind": "cppd", "mod": "mineral"}, ["chondrocalcinosis", "cppd", "meniscus"], ["DOID:0050741"]),
    ("arthritis_ankylosing_enthesitis", "Axial Spondyloarthritis Entheseal Ossification", "clinical-medical", "slate_blue", "terracotta", "arthritis_pathology", {"kind": "ankylosing", "mod": "inflam"}, ["axial-spa", "enthesitis", "il23-il17"], ["DOID:7147"]),
    ("arthritis_ra_acpa_autoantibody", "ACPA / Rheumatoid Factor Immune Complex Deposition", "cells-immune", "dusty_plum", "terracotta", "arthritis_pathology", {"kind": "ra", "mod": "vasc"}, ["acpa", "anti-ccp", "rheumatoid-factor"], ["DOID:7148"]),
    ("arthritis_charcot_neuropathic", "Neuropathic (Charcot) Destructive Arthropathy", "clinical-medical", "lab_graphite", "terracotta", "arthritis_pathology", {"kind": "oa", "mod": "hypoxia"}, ["charcot-joint", "neuropathic-arthropathy"], ["DOID:10847"]),
    ("arthritis_hemophilic_synovitis", "Hemophilic Hemosiderin Arthropathy", "clinical-medical", "terracotta", "muted_ochre", "arthritis_pathology", {"kind": "ra", "mod": "vasc"}, ["hemophilic-arthropathy", "hemosiderin"], ["DOID:12132"]),
    ("arthritis_juvenile_idiopathic", "Juvenile Idiopathic Arthritis Synovial Hyperplasia", "clinical-medical", "sage_teal", "terracotta", "arthritis_pathology", {"kind": "ra", "mod": "stem"}, ["jia", "pediatric-rheumatology"], ["DOID:676"]),
    ("arthritis_ankylosing_bamboo", "Bamboo Spine Complete Bony Ankylosis", "clinical-medical", "muted_ochre", "lab_graphite", "arthritis_pathology", {"kind": "ankylosing", "mod": "mineral"}, ["bamboo-spine", "ankylosis"], ["DOID:7147"]),

    # =========================================================================
    # 12. INTERVERTEBRAL DISC & HERNIATION (24 icons)
    # =========================================================================
    ("ivd_healthy_axial", "Healthy Intervertebral Disc (Annulus & Nucleus)", "animals-anatomy", "slate_blue", "sage_teal", "intervertebral_disc", {"state": "healthy", "lamellae": 4}, ["intervertebral-disc", "annulus-fibrosus", "nucleus-pulposus"], ["UBERON:0001066"]),
    ("ivd_annulus_lamellae_dense", "Cross-Ply Angle-Alternating Annulus Fibrosus", "animals-anatomy", "sage_teal", "slate_blue", "intervertebral_disc", {"state": "healthy", "lamellae": 5}, ["annulus-fibrosus", "collagen-lamellae"], ["UBERON:0001066"]),
    ("ivd_disc_bulge", "Circumferential Intervertebral Disc Bulge", "clinical-medical", "muted_ochre", "terracotta", "intervertebral_disc", {"state": "bulge", "lamellae": 4}, ["disc-bulge", "lumbar-spine"], ["DOID:0060681"]),
    ("ivd_disc_protrusion", "Posterolateral Disc Protrusion Impinging Nerve Root", "clinical-medical", "slate_blue", "terracotta", "intervertebral_disc", {"state": "protrusion", "lamellae": 4}, ["disc-protrusion", "radiculopathy", "sciatica"], ["DOID:0060681"]),
    ("ivd_disc_extrusion", "Intervertebral Disc Extrusion Through Annulus", "clinical-medical", "terracotta", "dusty_plum", "intervertebral_disc", {"state": "extrusion", "lamellae": 4}, ["disc-extrusion", "herniated-disc", "nerve-compression"], ["DOID:0060681"]),
    ("ivd_disc_sequestration", "Free-Fragment Disc Sequestration in Spinal Canal", "clinical-medical", "terracotta", "lab_graphite", "intervertebral_disc", {"state": "sequestration", "lamellae": 4}, ["disc-sequestration", "free-fragment", "cauda-equina"], ["DOID:0060681"]),
    ("ivd_degenerated_desiccated", "Degenerated Desiccated Black Disc (Pfirrmann V)", "clinical-medical", "lab_graphite", "terracotta", "intervertebral_disc", {"state": "degenerated", "lamellae": 3}, ["disc-degeneration", "desiccation", "pfirrmann"], ["DOID:0060681"]),
    ("ivd_annular_fissure", "Radial Annular Tear (High-Intensity Zone Fissure)", "clinical-medical", "muted_ochre", "terracotta", "intervertebral_disc", {"state": "fissure", "lamellae": 4}, ["annular-tear", "discogenic-pain", "fissure"], ["UBERON:0001066"]),
    ("ivd_axial_compression", "Intervertebral Disc Hydrostatic Load Bearing", "animals-anatomy", "slate_blue", "muted_ochre", "intervertebral_disc", {"state": "healthy", "mod": "load_comp"}, ["disc-biomechanics", "hydrostatic-pressure"], ["UBERON:0001066"]),
    ("ivd_torsional_annular_stress", "Torsional Shear Loading on Annulus Fibrosus", "animals-anatomy", "dusty_plum", "terracotta", "intervertebral_disc", {"state": "fissure", "mod": "load_torsion"}, ["torsional-injury", "annulus-fibrosus"], ["UBERON:0001066"]),
    ("ivd_notochordal_cells", "Young Hydrated Nucleus Pulposus Notochordal Niche", "cells-immune", "sage_teal", "slate_blue", "intervertebral_disc", {"state": "healthy", "lamellae": 3, "mod": "stem"}, ["notochordal-cells", "nucleus-pulposus"], ["UBERON:0001066"]),
    ("ivd_avascular_nutrient_diffusion", "Endplate-Dependent Avascular Disc Hypoxia", "animals-anatomy", "slate_blue", "dusty_plum", "intervertebral_disc", {"state": "degenerated", "mod": "hypoxia"}, ["avascular-disc", "nutrient-diffusion", "endplate"], ["UBERON:0001066"]),
    ("ivd_radiculopathy_inflam", "Chemical Radiculitis & Nerve Root Inflammation", "clinical-medical", "terracotta", "dusty_plum", "intervertebral_disc", {"state": "extrusion", "mod": "inflam"}, ["radiculitis", "sciatica", "tnf-alpha"], ["DOID:0060681"]),
    ("ivd_nerve_ingrowth", "Discogenic Pain Sinovertebral Nerve Ingrowth", "clinical-medical", "dusty_plum", "terracotta", "intervertebral_disc", {"state": "fissure", "mod": "nerve"}, ["discogenic-pain", "sinovertebral-nerve"], ["UBERON:0001066"]),
    ("ivd_macrophage_resorption", "Spontaneous Macrophage Resorption of Extruded Disc", "cells-immune", "sage_teal", "terracotta", "intervertebral_disc", {"state": "sequestration", "mod": "repair"}, ["disc-resorption", "macrophage", "conservative-care"], ["UBERON:0001066"]),
    ("ivd_microdiscectomy", "Microdiscectomy Herniated Fragment Removal", "clinical-medical", "slate_blue", "sage_teal", "intervertebral_disc", {"state": "extrusion", "mod": "repair"}, ["microdiscectomy", "spine-surgery"], ["NCIT:C15254"]),
    ("ivd_hydrogel_nucleus_aug", "Injectable Hydrogel Nucleus Pulposus Augmentation", "clinical-medical", "sage_teal", "muted_ochre", "intervertebral_disc", {"state": "degenerated", "mod": "signal_up"}, ["nucleus-augmentation", "biomaterial-disc"], ["UBERON:0001066"]),
    ("ivd_aged_proteoglycan_loss", "Age-Related Aggrecan Loss & Fibrosis", "clinical-medical", "lab_graphite", "muted_ochre", "intervertebral_disc", {"state": "degenerated", "mod": "aging"}, ["disc-aging", "proteoglycan-loss"], ["UBERON:0001066"]),
    ("ivd_foraminal_compression", "Foraminal Disc Protrusion Exiting Root Compression", "clinical-medical", "muted_ochre", "terracotta", "intervertebral_disc", {"state": "protrusion", "mod": "nerve"}, ["foraminal-stenosis", "nerve-root"], ["DOID:0060681"]),
    ("ivd_bulge_canal_stenosis", "Central Disc Bulge & Canal Narrowing", "clinical-medical", "slate_blue", "dusty_plum", "intervertebral_disc", {"state": "bulge", "mod": "load_comp"}, ["spinal-stenosis", "disc-bulge"], ["DOID:0060681"]),
    ("ivd_msc_disc_regeneration", "Intradiscal MSC Cellular Regeneration", "cells-immune", "sage_teal", "slate_blue", "intervertebral_disc", {"state": "degenerated", "mod": "stem"}, ["intradiscal-msc", "regenerative-spine"], ["UBERON:0001066"]),
    ("ivd_endplate_calcification", "Cartilaginous Endplate Calcification Barrier", "clinical-medical", "muted_ochre", "lab_graphite", "intervertebral_disc", {"state": "degenerated", "mod": "mineral"}, ["endplate-calcification", "disc-degeneration"], ["UBERON:0001066"]),
    ("ivd_cervical_myelopathy", "Cervical Disc Extrusion Cord Compression", "clinical-medical", "terracotta", "slate_blue", "intervertebral_disc", {"state": "extrusion", "mod": "load_comp"}, ["cervical-myelopathy", "spinal-cord"], ["DOID:0060681"]),
    ("ivd_annular_closure_suture", "Annular Fibrosus Suture Repair Device", "clinical-medical", "slate_blue", "terracotta", "intervertebral_disc", {"state": "fissure", "mod": "suture"}, ["annular-closure", "reherniation-prevention"], ["UBERON:0001066"]),

    # =========================================================================
    # 13. VERTEBRAL COLUMN & SPINE SEGMENT (22 icons)
    # =========================================================================
    ("spine_lumbar_motion_segment", "Lumbar Vertebral Motion Segment (FSU)", "animals-anatomy", "muted_ochre", "slate_blue", "spine_segment", {"mode": "normal"}, ["vertebral-column", "motion-segment", "lumbar"], ["UBERON:0001075"]),
    ("spine_pedicle_screw_fusion", "Posterior Pedicle Screw & Rod Spinal Fusion", "clinical-medical", "slate_blue", "terracotta", "spine_segment", {"mode": "fusion"}, ["spinal-fusion", "pedicle-screws", "instrumentation"], ["NCIT:C15254"]),
    ("spine_spondylolisthesis_slip", "Anterior Spondylolisthesis Vertebral Slip", "clinical-medical", "muted_ochre", "terracotta", "spine_segment", {"mode": "slip"}, ["spondylolisthesis", "pars-defect", "instability"], ["DOID:0060681"]),
    ("spine_compression_fracture", "Osteoporotic Vertebral Wedge Compression Fracture", "clinical-medical", "terracotta", "muted_ochre", "spine_segment", {"mode": "compression"}, ["vertebral-compression-fracture", "kyphosis"], ["DOID:11476"]),
    ("spine_laminectomy_decomp", "Posterior Laminectomy Spinal Canal Decompression", "clinical-medical", "slate_blue", "sage_teal", "spine_segment", {"mode": "laminectomy"}, ["laminectomy", "spinal-decompression", "stenosis"], ["NCIT:C15254"]),
    ("spine_interbody_cage_fusion", "Interbody Fusion Cage (ALIF / TLIF / LLIF)", "clinical-medical", "slate_blue", "muted_ochre", "spine_segment", {"mode": "cage"}, ["interbody-cage", "tlif", "alif", "spinal-fusion"], ["NCIT:C15254"]),
    ("spine_kyphoplasty_cement", "Balloon Kyphoplasty / Vertebroplasty Augmentation", "clinical-medical", "sage_teal", "terracotta", "spine_segment", {"mode": "kyphoplasty"}, ["kyphoplasty", "vertebroplasty", "pmma"], ["NCIT:C15254"]),
    ("spine_cervical_segment", "Cervical Spine Motion Segment", "animals-anatomy", "slate_blue", "sage_teal", "spine_segment", {"mode": "normal", "mod": "scale_bar"}, ["cervical-spine", "vertebra"], ["UBERON:0002413"]),
    ("spine_axial_load_segment", "Vertebral Body Axial Compressive Load", "animals-anatomy", "muted_ochre", "terracotta", "spine_segment", {"mode": "normal", "mod": "load_comp"}, ["spinal-biomechanics", "axial-loading"], ["UBERON:0001075"]),
    ("spine_spondylolisthesis_fusion", "Instrumented Reduction of Spondylolisthesis", "clinical-medical", "dusty_plum", "terracotta", "spine_segment", {"mode": "fusion", "mod": "load_shear"}, ["spondylolisthesis-fusion", "spine-surgery"], ["NCIT:C15254"]),
    ("spine_adjacent_segment_disease", "Adjacent Segment Degeneration Above Fusion", "clinical-medical", "terracotta", "lab_graphite", "spine_segment", {"mode": "fusion", "mod": "signal_down"}, ["adjacent-segment-disease", "spinal-fusion"], ["DOID:0060681"]),
    ("spine_cage_osseointegration", "3D-Printed Porous Titanium Cage Osseointegration", "clinical-medical", "sage_teal", "slate_blue", "spine_segment", {"mode": "cage", "mod": "mineral"}, ["titanium-cage", "3d-printed-implant", "fusion"], ["NCIT:C15254"]),
    ("spine_compression_osteoporosis", "Fragility Thoracic Kyphotic Wedge Fracture", "clinical-medical", "muted_ochre", "dusty_plum", "spine_segment", {"mode": "compression", "mod": "aging"}, ["thoracic-compression", "osteoporosis"], ["DOID:11476"]),
    ("spine_laminectomy_nerve_relief", "Decompressed Cauda Equina Nerve Roots", "clinical-medical", "sage_teal", "slate_blue", "spine_segment", {"mode": "laminectomy", "mod": "nerve"}, ["nerve-decompression", "laminectomy"], ["NCIT:C15254"]),
    ("spine_burst_fracture", "High-Energy Vertebral Burst Fracture", "clinical-medical", "terracotta", "lab_graphite", "spine_segment", {"mode": "compression", "mod": "load_comp"}, ["burst-fracture", "spine-trauma"], ["DOID:0080015"]),
    ("spine_facet_osteoarthritis", "Facet Joint Zygapophyseal Osteoarthritis", "clinical-medical", "dusty_plum", "terracotta", "spine_segment", {"mode": "normal", "mod": "inflam"}, ["facet-joint", "zygapophyseal-oa", "back-pain"], ["DOID:8398"]),
    ("spine_disc_arthroplasty", "Total Cervical / Lumbar Disc Replacement", "clinical-medical", "sage_teal", "muted_ochre", "spine_segment", {"mode": "cage", "mod": "repair"}, ["disc-arthroplasty", "motion-preservation"], ["NCIT:C15254"]),
    ("spine_dynamic_stabilization", "Posterior Dynamic Flexible Rod Stabilization", "clinical-medical", "sage_teal", "slate_blue", "spine_segment", {"mode": "fusion", "mod": "repair"}, ["dynamic-stabilization", "spine-implant"], ["NCIT:C15254"]),
    ("spine_kyphoplasty_height", "Vertebral Height Restoration Post-Kyphoplasty", "clinical-medical", "slate_blue", "muted_ochre", "spine_segment", {"mode": "kyphoplasty", "mod": "signal_up"}, ["height-restoration", "kyphoplasty"], ["NCIT:C15254"]),
    ("spine_slip_radiculopathy", "Isthmic Spondylolisthesis Foraminal Impingement", "clinical-medical", "terracotta", "dusty_plum", "spine_segment", {"mode": "slip", "mod": "nerve"}, ["isthmic-spondylolisthesis", "foraminal-stenosis"], ["DOID:0060681"]),
    ("spine_epidural_vascular", "Epidural Venous Plexus & Spinal Canal", "animals-anatomy", "slate_blue", "terracotta", "spine_segment", {"mode": "normal", "mod": "vasc"}, ["batson-plexus", "spinal-canal"], ["UBERON:0001075"]),
    ("spine_pseudoarthrosis_fusion", "Failed Spinal Fusion Pseudoarthrosis", "clinical-medical", "lab_graphite", "terracotta", "spine_segment", {"mode": "fusion", "mod": "hypoxia"}, ["spinal-pseudoarthrosis", "nonunion"], ["HP:0002757"]),

    # =========================================================================
    # 14. TENDON, LIGAMENT CRIMP & ENTHESIS (24 icons)
    # =========================================================================
    ("tendon_enthesis_4zone", "Fibrocartilaginous Enthesis (4-Zone Bone-Tendon Gradient)", "animals-anatomy", "sage_teal", "terracotta", "tendon_enthesis", {"mode": "enthesis", "amp": 4.0}, ["enthesis", "fibrocartilage", "tidemark", "tendon"], ["UBERON:0000043"]),
    ("tendon_collagen_crimp", "Unloaded Tendon Sinusoidal Collagen Crimp", "animals-anatomy", "muted_ochre", "slate_blue", "tendon_enthesis", {"mode": "crimp", "amp": 4.5}, ["collagen-crimp", "tendon-fascicle", "tenocyte"], ["UBERON:0000043"]),
    ("tendon_tensile_uncrimped", "Loaded Uncrimped Linear-Region Tendon", "animals-anatomy", "slate_blue", "terracotta", "tendon_enthesis", {"mode": "loaded", "amp": 1.0}, ["tendon-loading", "tensile-strain", "biomechanics"], ["UBERON:0000043"]),
    ("tendon_tendinosis_mucoid", "Chronic Tendinosis Mucoid Collagen Disorganization", "clinical-medical", "dusty_plum", "terracotta", "tendon_enthesis", {"mode": "tendinosis", "amp": 4.0}, ["tendinosis", "tendinopathy", "overuse"], ["DOID:971"]),
    ("tendon_complete_rupture", "Complete Tendon Rupture (Achilles / Rotator Cuff)", "clinical-medical", "muted_ochre", "terracotta", "tendon_enthesis", {"mode": "rupture", "amp": 4.0}, ["tendon-rupture", "achilles-tear", "rotator-cuff"], ["DOID:0080015"]),
    ("tendon_calcific_tendinopathy", "Calcific Tendinopathy Hydroxyapatite Deposit", "clinical-medical", "slate_blue", "muted_ochre", "tendon_enthesis", {"mode": "calcific", "amp": 3.5}, ["calcific-tendinitis", "supraspinatus", "calcium"], ["DOID:971"]),
    ("enthesis_enthesitis_spa", "Inflammatory Enthesitis (Spondyloarthritis)", "clinical-medical", "terracotta", "dusty_plum", "tendon_enthesis", {"mode": "enthesis", "amp": 3.5, "mod": "inflam"}, ["enthesitis", "spondyloarthritis", "il17"], ["DOID:7147"]),
    ("enthesis_enthesophyte_spur", "Traction Enthesophyte Calcified Spur", "clinical-medical", "muted_ochre", "terracotta", "tendon_enthesis", {"mode": "enthesis", "amp": 3.0, "mod": "mineral"}, ["enthesophyte", "heel-spur", "traction"], ["UBERON:0000043"]),
    ("tendon_suture_kessler_repair", "Core Suture Tendon Repair (Modified Kessler)", "clinical-medical", "sage_teal", "slate_blue", "tendon_enthesis", {"mode": "rupture", "amp": 3.5, "mod": "suture"}, ["tendon-repair", "kessler-suture", "hand-surgery"], ["NCIT:C15254"]),
    ("tendon_prp_injection", "Platelet-Rich Plasma Tendinopathy Therapy", "clinical-medical", "sage_teal", "terracotta", "tendon_enthesis", {"mode": "tendinosis", "amp": 3.5, "mod": "signal_up"}, ["prp-tendon", "orthobiologics", "tendinopathy"], ["DOID:971"]),
    ("tendon_neovascularization", "Chronic Tendinopathy Neovascular & Nerve Ingrowth", "clinical-medical", "terracotta", "slate_blue", "tendon_enthesis", {"mode": "tendinosis", "amp": 4.2, "mod": "vasc"}, ["neovascularization", "achilles-tendinopathy"], ["DOID:971"]),
    ("tendon_stem_progenitor_tspc", "Tendon Stem/Progenitor Cell (TSPC) Niche", "cells-immune", "sage_teal", "muted_ochre", "tendon_enthesis", {"mode": "crimp", "amp": 3.8, "mod": "stem"}, ["tspc", "scleraxis", "tendon-regeneration"], ["UBERON:0000043"]),
    ("ligament_elastin_rich", "Ligamentum Flavum Elastin-Rich Crimp", "animals-anatomy", "muted_ochre", "sage_teal", "tendon_enthesis", {"mode": "crimp", "amp": 5.5}, ["ligament", "elastin", "crimp"], ["UBERON:0000211"]),
    ("ligament_sprain_grade1", "Grade I Micro-Fibrillar Ligament Sprain", "clinical-medical", "slate_blue", "terracotta", "tendon_enthesis", {"mode": "loaded", "amp": 2.0, "mod": "inflam"}, ["ligament-sprain", "grade-1", "ankle"], ["DOID:0080015"]),
    ("ligament_sprain_grade3", "Grade III Complete Ligament Tear", "clinical-medical", "terracotta", "dusty_plum", "tendon_enthesis", {"mode": "rupture", "amp": 4.5, "mod": "load_tens"}, ["ligament-rupture", "grade-3-sprain"], ["DOID:0080015"]),
    ("enthesis_rotator_cuff_repair", "Rotator Cuff Footprint Enthesis Healing", "clinical-medical", "slate_blue", "sage_teal", "tendon_enthesis", {"mode": "enthesis", "amp": 3.2, "mod": "repair"}, ["rotator-cuff", "enthesis-healing"], ["UBERON:0000043"]),
    ("enthesis_mechanobiology", "Enthesis Tensile-to-Compressive Stress Gradient", "animals-anatomy", "slate_blue", "muted_ochre", "tendon_enthesis", {"mode": "enthesis", "amp": 2.5, "mod": "load_tens"}, ["enthesis-biomechanics", "stress-concentration"], ["UBERON:0000043"]),
    ("tendon_hypovascular_watershed", "Hypovascular Tendon Watershed Zone (Achilles)", "animals-anatomy", "lab_graphite", "terracotta", "tendon_enthesis", {"mode": "crimp", "amp": 4.0, "mod": "hypoxia"}, ["watershed-zone", "achilles", "avascular"], ["UBERON:0000043"]),
    ("tendon_crosslink_glycation", "Diabetic AGE Collagen Cross-Linking Stiffness", "clinical-medical", "dusty_plum", "muted_ochre", "tendon_enthesis", {"mode": "loaded", "amp": 1.2, "mod": "crosslink"}, ["age-crosslinks", "diabetic-tendon", "stiffness"], ["UBERON:0000043"]),
    ("tendon_shockwave_calcific", "Extracorporeal Shockwave Calcific Resorption", "clinical-medical", "sage_teal", "slate_blue", "tendon_enthesis", {"mode": "calcific", "amp": 3.5, "mod": "ultrasound"}, ["eswt", "shockwave", "calcific-tendinopathy"], ["DOID:971"]),
    ("tendon_fluoroquinolone_toxicity", "Fluoroquinolone-Induced Tenocyte Apoptosis", "clinical-medical", "terracotta", "lab_graphite", "tendon_enthesis", {"mode": "rupture", "amp": 3.8, "mod": "inhibit"}, ["fluoroquinolone", "tendon-toxicity", "mmp"], ["DOID:971"]),
    ("tendon_eccentric_remodeling", "Eccentric Loading Collagen Realignment", "animals-anatomy", "sage_teal", "slate_blue", "tendon_enthesis", {"mode": "loaded", "amp": 1.5, "mod": "repair"}, ["eccentric-exercise", "tendon-remodeling"], ["UBERON:0000043"]),
    ("tendon_adhesion_fibrosis", "Flexor Tendon Sheath Peritendinous Adhesion", "clinical-medical", "lab_graphite", "terracotta", "tendon_enthesis", {"mode": "crimp", "amp": 3.5, "mod": "fibrosis"}, ["tendon-adhesion", "hand-rehabilitation"], ["UBERON:0000043"]),
    ("enthesis_sharpey_fibers", "Sharpey's Perforating Collagen Fibers in Bone", "animals-anatomy", "muted_ochre", "sage_teal", "tendon_enthesis", {"mode": "enthesis", "amp": 4.8, "mod": "scale_bar"}, ["sharpey-fibers", "fibrous-enthesis"], ["UBERON:0000043"]),

    # =========================================================================
    # 15. SKELETAL MUSCLE HIERARCHY (22 icons)
    # =========================================================================
    ("muscle_hierarchy_telescope", "Skeletal Muscle Hierarchy (Fascicle to Myofibril)", "animals-anatomy", "terracotta", "slate_blue", "muscle_hierarchy", {"mode": "telescope"}, ["skeletal-muscle", "fascicle", "myofiber", "myofibril"], ["UBERON:0001134"]),
    ("muscle_cross_section_normal", "Skeletal Muscle Fascicle Cross-Section", "animals-anatomy", "terracotta", "muted_ochre", "muscle_hierarchy", {"mode": "cross_section"}, ["endomysium", "perimysium", "myofiber"], ["UBERON:0001134"]),
    ("muscle_hypertrophy_resistance", "Resistance-Induced Myofiber Hypertrophy", "animals-anatomy", "terracotta", "sage_teal", "muscle_hierarchy", {"mode": "hypertrophy", "mod": "signal_up"}, ["hypertrophy", "mtorc1", "resistance-training"], ["GO:0014734"]),
    ("muscle_disuse_atrophy", "Disuse & Immobilization Myofiber Atrophy", "clinical-medical", "slate_blue", "terracotta", "muscle_hierarchy", {"mode": "atrophy", "mod": "signal_down"}, ["muscle-atrophy", "ubiquitin-proteasome", "disuse"], ["HP:0003202"]),
    ("muscle_sarcopenia_fatty", "Sarcopenia Intramuscular Adipose Infiltration", "clinical-medical", "muted_ochre", "terracotta", "muscle_hierarchy", {"mode": "sarcopenia"}, ["sarcopenia", "myosteatosis", "aging-muscle"], ["DOID:0080012"]),
    ("muscle_cachexia_wasting", "Cancer Cachexia Catabolic Muscle Wasting", "clinical-medical", "dusty_plum", "terracotta", "muscle_hierarchy", {"mode": "atrophy", "mod": "inflam"}, ["cachexia", "murf1", "atrogin1"], ["DOID:1499"]),
    ("muscle_denervation_atrophy", "Neurogenic Denervation Angular Fiber Atrophy", "clinical-medical", "lab_graphite", "dusty_plum", "muscle_hierarchy", {"mode": "atrophy", "mod": "nerve"}, ["denervation", "neurogenic-atrophy"], ["HP:0003202"]),
    ("muscle_myostatin_hypertrophy", "Myostatin Inhibition Double-Muscling Hypertrophy", "signaling-arrows", "sage_teal", "terracotta", "muscle_hierarchy", {"mode": "hypertrophy", "mod": "inhibit"}, ["myostatin", "gdf8", "hypertrophy"], ["GO:0014734"]),
    ("muscle_compartment_syndrome", "Acute Compartment Syndrome Fascial Pressure", "clinical-medical", "terracotta", "lab_graphite", "muscle_hierarchy", {"mode": "hypertrophy", "mod": "hypoxia"}, ["compartment-syndrome", "fasciotomy", "ischemia"], ["DOID:0060681"]),
    ("muscle_rhabdomyolysis_necrosis", "Rhabdomyolysis Myofiber Lysis & Myoglobin Release", "clinical-medical", "terracotta", "dusty_plum", "muscle_hierarchy", {"mode": "cross_section", "mod": "inflam"}, ["rhabdomyolysis", "myoglobinuria", "ck-elevation"], ["DOID:11723"]),
    ("muscle_dmd_fibrosis", "Duchenne Muscular Dystrophy Endomysial Fibrosis", "clinical-medical", "dusty_plum", "muted_ochre", "muscle_hierarchy", {"mode": "sarcopenia", "mod": "fibrosis"}, ["dmd", "muscular-dystrophy", "fibrosis"], ["DOID:11723"]),
    ("muscle_endomysial_capillaries", "Perimysial & Endomysial Capillary Network", "animals-anatomy", "terracotta", "slate_blue", "muscle_hierarchy", {"mode": "cross_section", "mod": "vasc"}, ["muscle-vascularity", "capillaries", "oxygenation"], ["UBERON:0001134"]),
    ("muscle_myofibrillogenesis", "Sarcomeric Myofibril Assembly & Expansion", "animals-anatomy", "sage_teal", "terracotta", "muscle_hierarchy", {"mode": "telescope", "mod": "signal_up"}, ["myofibrillogenesis", "myogenesis"], ["GO:0030239"]),
    ("muscle_eccentric_strain", "Eccentric Strain Myofibrillar Microtrauma", "clinical-medical", "terracotta", "muted_ochre", "muscle_hierarchy", {"mode": "telescope", "mod": "load_tens"}, ["doms", "muscle-strain", "eccentric"], ["UBERON:0001134"]),
    ("muscle_biopsy_histology", "Skeletal Muscle Needle Biopsy Cross-Section", "labware-assays", "slate_blue", "terracotta", "muscle_hierarchy", {"mode": "cross_section", "mod": "biopsy"}, ["muscle-biopsy", "myopathy-workup"], ["NCIT:C15189"]),
    ("muscle_steroid_myopathy", "Glucocorticoid Type II Fiber Atrophy", "clinical-medical", "muted_ochre", "dusty_plum", "muscle_hierarchy", {"mode": "atrophy", "mod": "aging"}, ["steroid-myopathy", "type-ii-atrophy"], ["HP:0003202"]),
    ("muscle_inflammatory_myositis", "Polymyositis Endomysial T-Cell Infiltrate", "cells-immune", "terracotta", "slate_blue", "muscle_hierarchy", {"mode": "atrophy", "mod": "inflam"}, ["polymyositis", "myositis", "cd8-t-cells"], ["DOID:3429"]),
    ("muscle_mitochondrial_ragged_red", "Mitochondrial Myopathy Ragged-Red Subsarcolemmal Rim", "clinical-medical", "dusty_plum", "terracotta", "muscle_hierarchy", {"mode": "cross_section", "mod": "calcium"}, ["ragged-red-fibers", "mitochondrial-myopathy"], ["DOID:423"]),
    ("muscle_sarcopenia_aging", "Geriatric Sarcopenia Fiber Number & CSA Loss", "clinical-medical", "lab_graphite", "muted_ochre", "muscle_hierarchy", {"mode": "sarcopenia", "mod": "aging"}, ["sarcopenia", "frailty", "aging"], ["DOID:0080012"]),
    ("muscle_fascicle_pennation", "Pennate Muscle Fascicle Force Architecture", "animals-anatomy", "slate_blue", "terracotta", "muscle_hierarchy", {"mode": "telescope", "mod": "load_comp"}, ["pennation-angle", "pcsa", "muscle-force"], ["UBERON:0001134"]),
    ("muscle_central_core_disease", "Central Core Myopathy (RYR1) Fiber Architecture", "clinical-medical", "slate_blue", "dusty_plum", "muscle_hierarchy", {"mode": "cross_section", "mod": "scale_bar"}, ["central-core-disease", "ryr1", "congenital-myopathy"], ["DOID:0050564"]),
    ("muscle_regeneration_hypertrophy", "Post-Injury Regenerative Myofiber Maturation", "animals-anatomy", "sage_teal", "terracotta", "muscle_hierarchy", {"mode": "hypertrophy", "mod": "repair"}, ["muscle-regeneration", "myofiber-maturation"], ["GO:0043403"]),

    # =========================================================================
    # 16. SARCOMERE & SLIDING FILAMENT (26 icons)
    # =========================================================================
    ("sarcomere_relaxed_resting", "Relaxed Skeletal Muscle Sarcomere", "organelles", "slate_blue", "terracotta", "sarcomere", {"state": "relaxed"}, ["sarcomere", "z-disc", "actin", "myosin"], ["GO:0030017"]),
    ("sarcomere_contracted_shortened", "Contracted Sarcomere (Sliding Filament Shortening)", "organelles", "slate_blue", "terracotta", "sarcomere", {"state": "contracted"}, ["muscle-contraction", "sliding-filament", "sarcomere"], ["GO:0006936"]),
    ("sarcomere_eccentric_stretched", "Overstretched Sarcomere (Descending Length-Tension)", "organelles", "muted_ochre", "terracotta", "sarcomere", {"state": "stretched"}, ["length-tension", "eccentric-stretch", "sarcomere"], ["GO:0030017"]),
    ("sarcomere_a_band_highlight", "Sarcomere A-Band (Anisotropic Myosin Length)", "organelles", "slate_blue", "terracotta", "sarcomere", {"state": "relaxed", "highlight": "a_band"}, ["a-band", "thick-filament", "myosin"], ["GO:0031672"]),
    ("sarcomere_i_band_highlight", "Sarcomere I-Band (Isotropic Thin Actin Zone)", "organelles", "sage_teal", "terracotta", "sarcomere", {"state": "relaxed", "highlight": "i_band"}, ["i-band", "thin-filament", "actin"], ["GO:0031674"]),
    ("sarcomere_h_zone_highlight", "Sarcomere H-Zone & Central M-Line", "organelles", "dusty_plum", "terracotta", "sarcomere", {"state": "relaxed", "highlight": "h_zone"}, ["h-zone", "m-line", "myomesin"], ["GO:0031430"]),
    ("sarcomere_power_stroke_atp", "Myosin Cross-Bridge Power Stroke (ADP + Pi Release)", "proteins-molecules", "terracotta", "slate_blue", "sarcomere", {"state": "power_stroke", "mod": "signal_up"}, ["power-stroke", "cross-bridge", "myosin-atpase"], ["GO:0006936"]),
    ("sarcomere_rigor_state", "ATP-Depleted Rigor Mortis Cross-Bridge Lock", "proteins-molecules", "lab_graphite", "terracotta", "sarcomere", {"state": "rigor", "mod": "inhibit"}, ["rigor-state", "atp-depletion", "myosin"], ["GO:0030017"]),
    ("sarcomere_titin_elastic_recoil", "Titin Giant Molecular Spring Passive Recoil", "proteins-molecules", "sage_teal", "dusty_plum", "sarcomere", {"state": "stretched", "mod": "load_tens"}, ["titin", "passive-tension", "sarcomere"], ["GO:0030017"]),
    ("sarcomere_troponin_ca_switch", "Ca2+ Binding to Troponin C & Tropomyosin Shift", "proteins-molecules", "slate_blue", "muted_ochre", "sarcomere", {"state": "power_stroke", "mod": "calcium"}, ["troponin", "tropomyosin", "calcium-regulation"], ["GO:0006936"]),
    ("sarcomere_zdisc_alpha_actinin", "Z-Disc Alpha-Actinin & Desmin Cytoskeletal Anchor", "organelles", "muted_ochre", "slate_blue", "sarcomere", {"state": "relaxed", "mod": "scale_bar"}, ["z-disc", "alpha-actinin", "desmin"], ["GO:0030018"]),
    ("sarcomere_dgc_dystrophin", "Dystrophin-Glycoprotein Complex (DGC) Sarcolemma Link", "receptors-membranes", "slate_blue", "terracotta", "sarcomere", {"state": "dgc"}, ["dystrophin", "dgc", "sarcoglycan", "laminin"], ["GO:0016010"]),
    ("sarcomere_dmd_dystrophin_loss", "DMD Dystrophin Loss & Sarcolemmal Fragility", "clinical-medical", "terracotta", "dusty_plum", "sarcomere", {"state": "dgc", "mod": "inhibit"}, ["dmd", "dystrophin-deficiency", "sarcolemma"], ["DOID:11723"]),
    ("sarcomere_lgmd_sarcoglycan", "Limb-Girdle Muscular Dystrophy Sarcoglycan Defect", "clinical-medical", "dusty_plum", "terracotta", "sarcomere", {"state": "dgc", "mod": "signal_down"}, ["lgmd", "sarcoglycanopathy", "dgc"], ["DOID:0050557"]),
    ("sarcomere_costamere_integrin", "Costamere Integrin Lateral Force Transmission", "receptors-membranes", "sage_teal", "slate_blue", "sarcomere", {"state": "dgc", "mod": "load_shear"}, ["costamere", "lateral-force", "integrin"], ["GO:0043034"]),
    ("sarcomere_nemaline_rod", "Nemaline Myopathy Z-Disc Actin Rod Aggregate", "clinical-medical", "dusty_plum", "muted_ochre", "sarcomere", {"state": "contracted", "mod": "fibrosis"}, ["nemaline-myopathy", "neb", "acta1"], ["DOID:3191"]),
    ("sarcomere_hcm_hypercontractile", "Hypertrophic Cardiomyopathy MYH7 Hypercontractility", "clinical-medical", "terracotta", "slate_blue", "sarcomere", {"state": "contracted", "highlight": "a_band", "mod": "signal_up"}, ["hcm", "myh7", "hypercontractility"], ["DOID:11984"]),
    ("sarcomere_dcm_hypocontractile", "Dilated Cardiomyopathy Titin Truncation Sarcomere", "clinical-medical", "lab_graphite", "slate_blue", "sarcomere", {"state": "stretched", "highlight": "i_band", "mod": "signal_down"}, ["dcm", "ttn-truncation", "hypocontractility"], ["DOID:12930"]),
    ("sarcomere_mavacamten_srx", "Cardiac Myosin Inhibitor Super-Relaxed (SRX) State", "clinical-medical", "sage_teal", "dusty_plum", "sarcomere", {"state": "relaxed", "highlight": "h_zone", "mod": "inhibit"}, ["myosin-inhibitor", "srx-state", "sarcomere"], ["GO:0030017"]),
    ("sarcomere_nebulin_ruler", "Nebulin Thin-Filament Length Ruler", "proteins-molecules", "sage_teal", "muted_ochre", "sarcomere", {"state": "relaxed", "highlight": "i_band", "mod": "scale_bar"}, ["nebulin", "thin-filament-length"], ["GO:0030017"]),
    ("sarcomere_eccentric_zline_streaming", "Eccentric-Induced Z-Line Streaming Microdamage", "clinical-medical", "terracotta", "muted_ochre", "sarcomere", {"state": "stretched", "mod": "inflam"}, ["z-line-streaming", "eccentric-damage"], ["GO:0030018"]),
    ("sarcomere_isometric_tension", "Peak Isometric Plateau Cross-Bridge Overlap", "animals-anatomy", "slate_blue", "sage_teal", "sarcomere", {"state": "power_stroke", "mod": "load_comp"}, ["isometric-contraction", "optimal-overlap"], ["GO:0006936"]),
    ("sarcomere_mybpc_brake", "Myosin-Binding Protein C (cMyBP-C) Regulatory Strut", "proteins-molecules", "dusty_plum", "slate_blue", "sarcomere", {"state": "relaxed", "highlight": "a_band", "mod": "repair"}, ["mybpc3", "c-zone", "sarcomere-regulation"], ["GO:0030017"]),
    ("sarcomere_contracted_h_collapse", "Full-Contraction H-Zone Disappearance", "organelles", "terracotta", "muted_ochre", "sarcomere", {"state": "contracted", "highlight": "h_zone"}, ["h-zone-collapse", "maximal-shortening"], ["GO:0006936"]),
    ("sarcomere_microdystrophin_therapy", "AAV Micro-Dystrophin Sarcolemmal Rescue", "clinical-medical", "sage_teal", "slate_blue", "sarcomere", {"state": "dgc", "mod": "repair"}, ["microdystrophin", "gene-therapy", "dmd"], ["DOID:11723"]),
    ("sarcomere_calpain_turnover", "Calpain-3 Sarcomeric Protein Remodeling", "proteins-molecules", "muted_ochre", "dusty_plum", "sarcomere", {"state": "relaxed", "mod": "calcium"}, ["calpain3", "sarcomere-turnover"], ["GO:0030017"]),

    # =========================================================================
    # 17. T-TUBULE TRIAD & EC COUPLING (24 icons)
    # =========================================================================
    ("triad_ec_resting", "Skeletal Muscle T-Tubule Triad (Resting Polarized)", "receptors-membranes", "slate_blue", "terracotta", "triad_ec_coupling", {"state": "resting"}, ["t-tubule", "triad", "dhpr", "ryr1", "sr"], ["GO:0014701"]),
    ("triad_ec_ca_release", "Excitation-Contraction Coupling RyR1 Ca2+ Release", "receptors-membranes", "slate_blue", "terracotta", "triad_ec_coupling", {"state": "release"}, ["ec-coupling", "ryr1", "calcium-release"], ["GO:0055008"]),
    ("triad_serca_reuptake", "SERCA2a ATP-Driven SR Ca2+ Reuptake (Relaxation)", "receptors-membranes", "sage_teal", "slate_blue", "triad_ec_coupling", {"state": "serca_reuptake"}, ["serca", "calcium-reuptake", "muscle-relaxation"], ["GO:0005388"]),
    ("triad_malignant_hyperthermia", "Malignant Hyperthermia Uncontrolled RyR1 Ca2+ Leak", "clinical-medical", "terracotta", "dusty_plum", "triad_ec_coupling", {"state": "mh_leak", "mod": "signal_up"}, ["malignant-hyperthermia", "ryr1-mutation", "calcium-storm"], ["DOID:8545"]),
    ("triad_dantrolene_block", "Dantrolene Direct RyR1 Channel Inhibition", "clinical-medical", "sage_teal", "terracotta", "triad_ec_coupling", {"state": "resting", "mod": "inhibit"}, ["dantrolene", "ryr1-blocker", "antidote"], ["DOID:8545"]),
    ("triad_ec_uncoupling_aging", "Age-Related DHPR-RyR1 Excitation-Contraction Uncoupling", "clinical-medical", "lab_graphite", "terracotta", "triad_ec_coupling", {"state": "uncoupled", "mod": "aging"}, ["ec-uncoupling", "sarcopenia", "dhpr"], ["GO:0014701"]),
    ("triad_calsequestrin_buffer", "Calsequestrin (CASQ1) Luminal SR Ca2+ Buffering", "proteins-molecules", "muted_ochre", "slate_blue", "triad_ec_coupling", {"state": "resting", "mod": "calcium"}, ["calsequestrin", "casq1", "sr-lumen"], ["GO:0014701"]),
    ("triad_ca_spark_transient", "Localized Elementary Ca2+ Spark Transient", "signaling-arrows", "terracotta", "muted_ochre", "triad_ec_coupling", {"state": "release", "mod": "calcium"}, ["calcium-spark", "ryr1", "ec-coupling"], ["GO:0055008"]),
    ("triad_phospholamban_serca", "Phospholamban PKA Relief of SERCA Inhibition", "signaling-arrows", "dusty_plum", "sage_teal", "triad_ec_coupling", {"state": "serca_reuptake", "mod": "signal_up"}, ["phospholamban", "serca2a", "lusitropy"], ["GO:0005388"]),
    ("triad_cardiac_dyad_cicr", "Cardiac Dyad Ca2+-Induced Ca2+ Release (RyR2)", "receptors-membranes", "terracotta", "slate_blue", "triad_ec_coupling", {"state": "release", "mod": "vasc"}, ["cicr", "ryr2", "cardiac-dyad"], ["GO:0055008"]),
    ("triad_sarcolemmal_ap", "Action Potential Propagation Down T-Tubule", "signaling-arrows", "slate_blue", "muted_ochre", "triad_ec_coupling", {"state": "release", "mod": "signal_down"}, ["action-potential", "t-tubule", "depolarization"], ["GO:0019228"]),
    ("triad_junctophilin_tether", "Junctophilin-1 (JPH1) Triad Membrane Tethering", "proteins-molecules", "sage_teal", "dusty_plum", "triad_ec_coupling", {"state": "resting", "mod": "crosslink"}, ["junctophilin", "triad-architecture"], ["GO:0014701"]),
    ("triad_bin1_tubulogenesis", "BIN1 Amphiphysin-2 T-Tubule Invagination", "organelles", "dusty_plum", "slate_blue", "triad_ec_coupling", {"state": "resting", "mod": "repair"}, ["bin1", "t-tubule-biogenesis", "centronuclear-myopathy"], ["GO:0014701"]),
    ("triad_fatigue_pi_inhibition", "Metabolic Fatigue Phosphate-Induced Ca2+ Precipitation", "clinical-medical", "lab_graphite", "muted_ochre", "triad_ec_coupling", {"state": "uncoupled", "mod": "signal_down"}, ["muscle-fatigue", "inorganic-phosphate", "sr"], ["GO:0055008"]),
    ("triad_store_operated_soc", "STIM1 / Orai1 Store-Operated Ca2+ Entry (SOCE)", "receptors-membranes", "sage_teal", "terracotta", "triad_ec_coupling", {"state": "serca_reuptake", "mod": "calcium"}, ["stim1", "orai1", "soce", "tubular-aggregate"], ["GO:0014701"]),
    ("triad_myotubularin_defect", "X-Linked Myotubular Myopathy (MTM1) Triad Disarray", "clinical-medical", "dusty_plum", "terracotta", "triad_ec_coupling", {"state": "uncoupled", "mod": "hypoxia"}, ["mtm1", "myotubular-myopathy", "triad"], ["DOID:0050564"]),
    ("triad_ryr1_oxidative_leak", "ROS-Nitrosylated Leaky RyR1 Channel", "clinical-medical", "terracotta", "lab_graphite", "triad_ec_coupling", {"state": "mh_leak", "mod": "inflam"}, ["ryr1-leak", "oxidative-stress", "calstabin"], ["GO:0055008"]),
    ("triad_rycal_stabilizer", "Calstabin-1 (FKBP12) RyR1 Closed-State Stabilization", "clinical-medical", "slate_blue", "sage_teal", "triad_ec_coupling", {"state": "resting", "mod": "repair"}, ["fkbp12", "calstabin", "ryr1-stabilizer"], ["GO:0014701"]),
    ("triad_triadin_junctin", "Triadin & Junctin Luminal SR Complex", "proteins-molecules", "muted_ochre", "sage_teal", "triad_ec_coupling", {"state": "resting", "mod": "scale_bar"}, ["triadin", "junctin", "sr-complex"], ["GO:0014701"]),
    ("triad_tetanic_summation", "High-Frequency Tetanic Sustained Ca2+ Plateau", "signaling-arrows", "terracotta", "slate_blue", "triad_ec_coupling", {"state": "mh_leak", "mod": "load_comp"}, ["tetanus", "sustained-calcium", "force-summation"], ["GO:0006936"]),
    ("triad_brody_serca1_myopathy", "Brody Myopathy SERCA1 Delayed Relaxation", "clinical-medical", "dusty_plum", "muted_ochre", "triad_ec_coupling", {"state": "serca_reuptake", "mod": "inhibit"}, ["brody-disease", "atp2a1", "serca1"], ["DOID:0050564"]),
    ("triad_dhpr_voltage_sensor", "Cav1.1 (DHPR) Tetrad Voltage-Sensing Conformational Shift", "receptors-membranes", "slate_blue", "dusty_plum", "triad_ec_coupling", {"state": "release", "mod": "nerve"}, ["cav1-1", "dhpr-tetrad", "voltage-sensor"], ["GO:0014701"]),
    ("triad_cold_thermogenesis", "Sarcolipin Uncoupled SERCA Non-Shivering Thermogenesis", "proteins-molecules", "muted_ochre", "terracotta", "triad_ec_coupling", {"state": "serca_reuptake", "mod": "signal_down"}, ["sarcolipin", "thermogenesis", "serca"], ["GO:0005388"]),
    ("triad_denervation_disassembly", "Denervation-Induced T-Tubule Disassembly", "clinical-medical", "lab_graphite", "dusty_plum", "triad_ec_coupling", {"state": "uncoupled", "mod": "nerve"}, ["denervation", "t-tubule-loss"], ["GO:0014701"]),

    # =========================================================================
    # 18. NEUROMUSCULAR JUNCTION / NMJ (24 icons)
    # =========================================================================
    ("nmj_healthy_synapse", "Healthy Cholinergic Neuromuscular Junction (NMJ)", "receptors-membranes", "slate_blue", "sage_teal", "nmj", {"state": "healthy"}, ["nmj", "motor-endplate", "acetylcholine", "nachr"], ["UBERON:0001029"]),
    ("nmj_ach_exocytosis", "Presynaptic ACh Vesicle SNARE Exocytosis", "signaling-arrows", "sage_teal", "terracotta", "nmj", {"state": "healthy", "mod": "calcium"}, ["ach-release", "snare", "synaptic-vesicle"], ["GO:0007274"]),
    ("nmj_myasthenia_gravis", "Myasthenia Gravis Anti-nAChR Autoantibody Depletion", "clinical-medical", "terracotta", "dusty_plum", "nmj", {"state": "mg"}, ["myasthenia-gravis", "anti-achr", "flattened-folds"], ["DOID:437"]),
    ("nmj_lambert_eaton_lems", "Lambert-Eaton Myasthenic Syndrome (Anti-VGCC)", "clinical-medical", "dusty_plum", "terracotta", "nmj", {"state": "lems"}, ["lems", "presynaptic-vgcc", "paraneoplastic"], ["DOID:0050545"]),
    ("nmj_botulinum_snare_cleave", "Botulinum Neurotoxin SNAP-25 / SNARE Cleavage", "clinical-medical", "terracotta", "lab_graphite", "nmj", {"state": "botulinum"}, ["botulinum-toxin", "snare-cleavage", "flaccid-paralysis"], ["DOID:11976"]),
    ("nmj_denervated_endplate", "Denervated Motor Endplate (Wallerian Axon Loss)", "clinical-medical", "lab_graphite", "terracotta", "nmj", {"state": "denervated"}, ["denervation", "wallerian-degeneration", "endplate"], ["UBERON:0001029"]),
    ("nmj_ache_inhibitor_rescue", "Acetylcholinesterase Inhibitor (Pyridostigmine) Rescue", "clinical-medical", "sage_teal", "slate_blue", "nmj", {"state": "mg", "mod": "inhibit"}, ["ache-inhibitor", "pyridostigmine", "myasthenia"], ["DOID:437"]),
    ("nmj_musk_agrin_clustering", "Agrin-LRP4-MuSK Postsynaptic nAChR Clustering", "signaling-arrows", "slate_blue", "muted_ochre", "nmj", {"state": "healthy", "mod": "signal_up"}, ["agrin", "lrp4", "musk", "rapsyn"], ["GO:0007528"]),
    ("nmj_anti_musk_myasthenia", "Anti-MuSK Seropositive Myasthenia Gravis", "clinical-medical", "dusty_plum", "terracotta", "nmj", {"state": "mg", "mod": "signal_down"}, ["anti-musk", "myasthenia-gravis", "igg4"], ["DOID:437"]),
    ("nmj_complement_mac_lysis", "Complement C5b-9 MAC Destruction of Junctional Folds", "cells-immune", "terracotta", "dusty_plum", "nmj", {"state": "mg", "mod": "inflam"}, ["complement-mac", "eculizumab-target", "mg"], ["DOID:437"]),
    ("nmj_curare_competitive_block", "Non-Depolarizing Neuromuscular Blocker (nAChR Antagonist)", "clinical-medical", "slate_blue", "terracotta", "nmj", {"state": "healthy", "mod": "inhibit"}, ["nmba", "rocuronium-class", "nachr-block"], ["UBERON:0001029"]),
    ("nmj_depolarizing_block", "Depolarizing Succinylcholine Persistent Endplate Block", "clinical-medical", "muted_ochre", "terracotta", "nmj", {"state": "healthy", "mod": "signal_down"}, ["depolarizing-block", "anesthesia", "nmj"], ["UBERON:0001029"]),
    ("nmj_organophosphate_crisis", "Organophosphate Irreversible AChE Cholinergic Crisis", "clinical-medical", "terracotta", "muted_ochre", "nmj", {"state": "healthy", "mod": "inflam"}, ["organophosphate", "cholinergic-crisis", "ache"], ["UBERON:0001029"]),
    ("nmj_reinnervation_sprouting", "Terminal Schwann Cell Guided Reinnervation Sprouting", "animals-anatomy", "sage_teal", "slate_blue", "nmj", {"state": "denervated", "mod": "repair"}, ["reinnervation", "collateral-sprouting", "nmj"], ["UBERON:0001029"]),
    ("nmj_aging_fragmentation", "Sarcopenic Aged NMJ Fragmentation", "clinical-medical", "lab_graphite", "muted_ochre", "nmj", {"state": "denervated", "mod": "aging"}, ["nmj-fragmentation", "sarcopenia", "aging"], ["UBERON:0001029"]),
    ("nmj_als_dying_back", "ALS Distal Motor Axon Dying-Back Retraction", "clinical-medical", "dusty_plum", "lab_graphite", "nmj", {"state": "denervated", "mod": "nerve"}, ["als", "motor-neuron", "dying-back"], ["DOID:332"]),
    ("nmj_congenital_cms_slow", "Congenital Myasthenic Syndrome (Slow-Channel nAChR)", "clinical-medical", "muted_ochre", "dusty_plum", "nmj", {"state": "mg", "mod": "calcium"}, ["congenital-myasthenia", "cms", "nachr-mutation"], ["DOID:0050564"]),
    ("nmj_basal_lamina_ache", "Synaptic Basal Lamina ColQ-Anchored AChE", "proteins-molecules", "sage_teal", "muted_ochre", "nmj", {"state": "healthy", "mod": "scale_bar"}, ["colq", "acetylcholinesterase", "basal-lamina"], ["UBERON:0001029"]),
    ("nmj_amifampridine_lems", "3,4-DAP K+ Channel Block Rescuing LEMS Ca2+ Influx", "clinical-medical", "sage_teal", "slate_blue", "nmj", {"state": "lems", "mod": "calcium"}, ["amifampridine", "lems-therapy", "presynaptic"], ["DOID:0050545"]),
    ("nmj_terminal_schwann_cap", "Perisynaptic Terminal Schwann Cell Glial Cap", "cells-immune", "slate_blue", "sage_teal", "nmj", {"state": "healthy", "mod": "stem"}, ["terminal-schwann-cell", "nmj-glia"], ["CL:0002573"]),
    ("nmj_tetanus_vesicle_block", "Clostridial Synaptobrevin Cleavage Neurotoxin", "viruses-microbes", "dusty_plum", "terracotta", "nmj", {"state": "botulinum", "mod": "inhibit"}, ["clostridium", "synaptobrevin", "neurotoxin"], ["DOID:11338"]),
    ("nmj_endplate_potential_epp", "Suprathreshold Endplate Potential (EPP) Safety Factor", "signaling-arrows", "muted_ochre", "sage_teal", "nmj", {"state": "healthy", "mod": "repair"}, ["epp", "safety-factor", "neuromuscular-transmission"], ["GO:0007274"]),
    ("nmj_extrasynaptic_spread", "Denervation Supersensitivity Extrasynaptic nAChR Spread", "receptors-membranes", "terracotta", "slate_blue", "nmj", {"state": "denervated", "mod": "signal_up"}, ["extrasynaptic-achr", "denervation-supersensitivity"], ["UBERON:0001029"]),
    ("nmj_myasthenic_crisis_fcrn", "FcRn Antagonist IgG Depletion in Myasthenia Gravis", "clinical-medical", "slate_blue", "sage_teal", "nmj", {"state": "mg", "mod": "repair"}, ["fcrn-inhibitor", "igg-clearance", "myasthenia"], ["DOID:437"]),
]


SPEC_LIST.extend([
    # =========================================================================
    # 19. MUSCLE SPINDLE & GOLGI TENDON ORGAN (20 icons)
    # =========================================================================
    ("proprio_muscle_spindle", "Muscle Spindle (Nuclear Bag & Chain Intrafusal Fibers)", "animals-anatomy", "slate_blue", "terracotta", "proprioceptor", {"kind": "spindle"}, ["muscle-spindle", "proprioception", "intrafusal"], ["UBERON:0001815"]),
    ("proprio_ia_annulospiral", "Group Ia Annulospiral Primary Stretch Afferent", "signaling-arrows", "sage_teal", "terracotta", "proprioceptor", {"kind": "spindle", "mod": "nerve"}, ["group-ia", "annulospiral", "stretch-reflex"], ["UBERON:0001815"]),
    ("proprio_spindle_stretch", "Dynamic Phasic Muscle Spindle Stretch Activation", "signaling-arrows", "slate_blue", "terracotta", "proprioceptor", {"kind": "stretch_active"}, ["stretch-reflex", "myotatic-reflex", "spindle"], ["UBERON:0001815"]),
    ("proprio_gamma_coactivation", "Alpha-Gamma Motor Neuron Co-Activation", "signaling-arrows", "dusty_plum", "sage_teal", "proprioceptor", {"kind": "gamma_coact", "mod": "signal_up"}, ["gamma-motor", "alpha-gamma", "spindle-gain"], ["UBERON:0001815"]),
    ("proprio_golgi_tendon_organ", "Golgi Tendon Organ (GTO) Ib Tension Sensor", "animals-anatomy", "muted_ochre", "terracotta", "proprioceptor", {"kind": "gto"}, ["golgi-tendon-organ", "group-ib", "tension-sensor"], ["UBERON:0001816"]),
    ("proprio_gto_autogenic_inhibit", "GTO Ib Autogenic Inhibition Protective Reflex", "signaling-arrows", "muted_ochre", "slate_blue", "proprioceptor", {"kind": "gto", "mod": "inhibit"}, ["autogenic-inhibition", "inverse-myotatic", "gto"], ["UBERON:0001816"]),
    ("proprio_gto_high_tension", "High-Tension Collagen Compression of Ib Terminals", "animals-anatomy", "terracotta", "muted_ochre", "proprioceptor", {"kind": "gto", "mod": "load_tens"}, ["tendon-tension", "gto-activation"], ["UBERON:0001816"]),
    ("proprio_spindle_spasticity", "Upper Motor Neuron Hyperreflexia & Spasticity", "clinical-medical", "terracotta", "dusty_plum", "proprioceptor", {"kind": "stretch_active", "mod": "signal_up"}, ["spasticity", "hyperreflexia", "clonus"], ["HP:0001257"]),
    ("proprio_spindle_baclofen", "GABA-B Spasticity Tone Attenuation", "clinical-medical", "sage_teal", "dusty_plum", "proprioceptor", {"kind": "spindle", "mod": "inhibit"}, ["spasticity-therapy", "gaba-b", "reflex-arc"], ["HP:0001257"]),
    ("proprio_spindle_piezo2", "Piezo2 Mechanosensitive Ion Channel in Ia Terminals", "receptors-membranes", "slate_blue", "sage_teal", "proprioceptor", {"kind": "spindle", "mod": "calcium"}, ["piezo2", "mechanotransduction", "proprioception"], ["UBERON:0001815"]),
    ("proprio_spindle_flower_spray", "Group II Flower-Spray Static Length Afferent", "animals-anatomy", "dusty_plum", "terracotta", "proprioceptor", {"kind": "spindle", "mod": "scale_bar"}, ["group-ii-afferent", "static-length", "spindle"], ["UBERON:0001815"]),
    ("proprio_spindle_vibration", "Tendon Vibration Tonic Vibration Reflex (TVR)", "signaling-arrows", "sage_teal", "terracotta", "proprioceptor", {"kind": "stretch_active", "mod": "ultrasound"}, ["tonic-vibration-reflex", "ia-driving"], ["UBERON:0001815"]),
    ("proprio_gto_piezo2", "GTO Collagen-Pinched Piezo2 Mechanoreceptor", "receptors-membranes", "sage_teal", "terracotta", "proprioceptor", {"kind": "gto", "mod": "calcium"}, ["piezo2", "gto", "force-feedback"], ["UBERON:0001816"]),
    ("proprio_spindle_ataxia", "Sensory Proprioceptive Ataxia (Ia Afferent Loss)", "clinical-medical", "lab_graphite", "terracotta", "proprioceptor", {"kind": "spindle", "mod": "signal_down"}, ["sensory-ataxia", "friedreich", "proprioception"], ["HP:0001251"]),
    ("proprio_spindle_aging", "Age-Related Muscle Spindle Capsule Thickening", "clinical-medical", "lab_graphite", "muted_ochre", "proprioceptor", {"kind": "spindle", "mod": "aging"}, ["spindle-aging", "balance-decline"], ["UBERON:0001815"]),
    ("proprio_gto_post_injury", "Post-Rupture Tendon GTO Proprioceptive Deficit", "clinical-medical", "terracotta", "lab_graphite", "proprioceptor", {"kind": "gto", "mod": "signal_down"}, ["proprioceptive-deficit", "tendon-rehab"], ["UBERON:0001816"]),
    ("proprio_spindle_fusimotor", "Dynamic vs Static Fusimotor Gain Control", "signaling-arrows", "muted_ochre", "slate_blue", "proprioceptor", {"kind": "gamma_coact", "mod": "nerve"}, ["fusimotor", "gamma-dynamic", "gamma-static"], ["UBERON:0001815"]),
    ("proprio_spindle_reciprocal", "Ia Reciprocal Inhibition of Antagonist Muscle", "signaling-arrows", "slate_blue", "dusty_plum", "proprioceptor", {"kind": "stretch_active", "mod": "inhibit"}, ["reciprocal-inhibition", "spinal-interneuron"], ["UBERON:0001815"]),
    ("proprio_gto_isometric_force", "Isometric Active Contraction GTO Discharge", "animals-anatomy", "slate_blue", "muted_ochre", "proprioceptor", {"kind": "gto", "mod": "signal_up"}, ["isometric-force", "gto-firing"], ["UBERON:0001816"]),
    ("proprio_spindle_rehab", "Neuromuscular Proprioceptive Balance Rehabilitation", "clinical-medical", "sage_teal", "slate_blue", "proprioceptor", {"kind": "gamma_coact", "mod": "repair"}, ["proprioceptive-rehab", "motor-control"], ["UBERON:0001815"]),

    # =========================================================================
    # 20. MUSCLE FIBER TYPES & SATELLITE CELL NICHE (24 icons)
    # =========================================================================
    ("fiber_mosaic_checkerboard", "Skeletal Muscle Fiber Type Mosaic (I, IIa, IIx)", "animals-anatomy", "terracotta", "slate_blue", "muscle_fiber_satellite", {"mode": "fiber_mosaic"}, ["fiber-types", "type-i", "type-iia", "type-iix"], ["UBERON:0001134"]),
    ("fiber_type_i_slow_oxidative", "Type I Slow-Twitch Oxidative Myofibers (MYH7)", "animals-anatomy", "terracotta", "sage_teal", "muscle_fiber_satellite", {"mode": "type_i"}, ["type-i-fiber", "slow-oxidative", "endurance"], ["CL:0000188"]),
    ("fiber_type_iix_fast_glycolytic", "Type IIx Fast-Twitch Glycolytic Myofibers (MYH1)", "animals-anatomy", "slate_blue", "muted_ochre", "muscle_fiber_satellite", {"mode": "type_iix"}, ["type-iix-fiber", "fast-glycolytic", "sprint"], ["CL:0000188"]),
    ("satellite_cell_quiescent_pax7", "Quiescent Pax7+ Muscle Satellite Stem Cell Niche", "cells-immune", "terracotta", "sage_teal", "muscle_fiber_satellite", {"mode": "satellite_quiescent"}, ["satellite-cell", "pax7", "basal-lamina", "quiescence"], ["CL:0000594"]),
    ("satellite_cell_activated_myod", "Activated MyoD+ Satellite Cell Proliferation", "cells-immune", "terracotta", "slate_blue", "muscle_fiber_satellite", {"mode": "satellite_active"}, ["myod", "myoblast", "muscle-regeneration"], ["CL:0000594"]),
    ("satellite_cell_myotube_fusion", "Myogenin+ Myoblast Fusion into Regenerating Myotube", "cells-immune", "sage_teal", "terracotta", "muscle_fiber_satellite", {"mode": "myotube"}, ["myogenin", "myomaker", "myotube-fusion"], ["GO:0007520"]),
    ("fiber_endurance_capillaries", "Endurance Conditioning Type I Capillary Angiogenesis", "animals-anatomy", "terracotta", "slate_blue", "muscle_fiber_satellite", {"mode": "type_i", "mod": "vasc"}, ["capillary-density", "pgc1a", "endurance"], ["UBERON:0001134"]),
    ("fiber_type_grouping_reinnerv", "Neurogenic Fiber-Type Grouping After Reinnervation", "clinical-medical", "dusty_plum", "terracotta", "muscle_fiber_satellite", {"mode": "type_i", "mod": "nerve"}, ["fiber-type-grouping", "reinnervation", "biopsy"], ["UBERON:0001134"]),
    ("fiber_type_iia_hybrid", "Type IIa Fast Oxidative-Glycolytic Transition", "animals-anatomy", "sage_teal", "terracotta", "muscle_fiber_satellite", {"mode": "fiber_mosaic", "mod": "signal_up"}, ["type-iia", "fiber-plasticity", "myh2"], ["CL:0000188"]),
    ("fiber_disuse_fast_shift", "Bed Rest Slow-to-Fast Fiber Type Shift", "clinical-medical", "slate_blue", "terracotta", "muscle_fiber_satellite", {"mode": "type_iix", "mod": "signal_down"}, ["fiber-shift", "microgravity", "disuse"], ["CL:0000188"]),
    ("satellite_notch_quiescence", "Notch-Dll1 Signaling Maintaining Satellite Quiescence", "signaling-arrows", "slate_blue", "sage_teal", "muscle_fiber_satellite", {"mode": "satellite_quiescent", "mod": "inhibit"}, ["notch-signaling", "satellite-quiescence"], ["CL:0000594"]),
    ("satellite_asymmetric_division", "Asymmetric Satellite Stem Cell Self-Renewal", "cells-immune", "sage_teal", "dusty_plum", "muscle_fiber_satellite", {"mode": "satellite_active", "mod": "stem"}, ["asymmetric-division", "stem-cell-renewal"], ["CL:0000594"]),
    ("satellite_aging_senescence", "Aged Geriatric Satellite Cell p16INK4a Senescence", "clinical-medical", "lab_graphite", "terracotta", "muscle_fiber_satellite", {"mode": "satellite_quiescent", "mod": "aging"}, ["satellite-senescence", "p16ink4a", "sarcopenia"], ["CL:0000594"]),
    ("satellite_dmd_exhaustion", "DMD Chronic Degeneration Satellite Pool Exhaustion", "clinical-medical", "dusty_plum", "terracotta", "muscle_fiber_satellite", {"mode": "satellite_active", "mod": "signal_down"}, ["stem-cell-exhaustion", "dmd", "regeneration"], ["DOID:11723"]),
    ("satellite_m2_macrophage_axis", "M2 Macrophage IGF-1 Pro-Myogenic Regeneration", "cells-immune", "sage_teal", "muted_ochre", "muscle_fiber_satellite", {"mode": "myotube", "mod": "repair"}, ["m2-macrophage", "igf1", "muscle-repair"], ["GO:0043403"]),
    ("satellite_fap_fibroadipogenic", "FAP Fibro-Adipogenic Progenitor Crosstalk", "cells-immune", "muted_ochre", "terracotta", "muscle_fiber_satellite", {"mode": "satellite_active", "mod": "fibrosis"}, ["faps", "muscle-fibrosis", "niche"], ["CL:0000594"]),
    ("satellite_myonuclear_accretion", "Exercise-Induced Myonuclear Domain Accretion", "animals-anatomy", "terracotta", "sage_teal", "muscle_fiber_satellite", {"mode": "myotube", "mod": "signal_up"}, ["myonuclear-domain", "muscle-memory", "hypertrophy"], ["CL:0000594"]),
    ("fiber_atpase_ph_stain", "Myosin ATPase pH 9.4 Histochemical Fiber Typing", "labware-assays", "dusty_plum", "slate_blue", "muscle_fiber_satellite", {"mode": "fiber_mosaic", "mod": "biopsy"}, ["atpase-stain", "muscle-histochemistry"], ["NCIT:C15189"]),
    ("fiber_sdh_oxidative_stain", "Succinate Dehydrogenase (SDH) Oxidative Capacity", "labware-assays", "slate_blue", "sage_teal", "muscle_fiber_satellite", {"mode": "type_i", "mod": "scale_bar"}, ["sdh-stain", "mitochondrial-density"], ["NCIT:C15189"]),
    ("fiber_type_ii_selective_atrophy", "Aging Selective Type II Fast Fiber Atrophy", "clinical-medical", "lab_graphite", "muted_ochre", "muscle_fiber_satellite", {"mode": "type_iix", "mod": "aging"}, ["type-ii-atrophy", "sarcopenia", "power-loss"], ["DOID:0080012"]),
    ("satellite_hgf_activation", "HGF / c-Met Mechanical Stretch Satellite Activation", "signaling-arrows", "muted_ochre", "sage_teal", "muscle_fiber_satellite", {"mode": "satellite_active", "mod": "load_tens"}, ["hgf", "c-met", "mechano-activation"], ["CL:0000594"]),
    ("satellite_wnt7a_planar", "Wnt7a / Fzd7 Planar Symmetric Expansion", "signaling-arrows", "sage_teal", "slate_blue", "muscle_fiber_satellite", {"mode": "satellite_active", "mod": "signal_up"}, ["wnt7a", "symmetric-expansion", "satellite-cell"], ["CL:0000594"]),
    ("satellite_centronuclear_regen", "Centrally Nucleated Regenerating Myofiber", "animals-anatomy", "slate_blue", "terracotta", "muscle_fiber_satellite", {"mode": "myotube", "mod": "scale_bar"}, ["central-nuclei", "regenerating-fiber"], ["GO:0043403"]),
    ("fiber_metabolic_insulin", "Skeletal Muscle GLUT4 Insulin-Sensitive Fiber", "signaling-arrows", "sage_teal", "muted_ochre", "muscle_fiber_satellite", {"mode": "fiber_mosaic", "mod": "repair"}, ["glut4", "insulin-sensitivity", "skeletal-muscle"], ["UBERON:0001134"]),

    # =========================================================================
    # 21. CARDIAC & SMOOTH MUSCLE / INTERCALATED DISC (22 icons)
    # =========================================================================
    ("cardiac_branched_myocytes", "Branched Cardiomyocytes with Intercalated Discs", "animals-anatomy", "terracotta", "slate_blue", "cardiac_smooth_muscle", {"kind": "cardiac"}, ["cardiomyocyte", "intercalated-disc", "myocardium"], ["CL:0000746"]),
    ("cardiac_intercalated_disc_zoom", "Intercalated Disc (Desmosome, Adherens, Cx43 Gap)", "organelles", "terracotta", "sage_teal", "cardiac_smooth_muscle", {"kind": "intercalated_zoom"}, ["intercalated-disc", "connexin43", "desmosome"], ["GO:0014704"]),
    ("smooth_muscle_spindle_relaxed", "Relaxed Spindle-Shaped Smooth Muscle Cells", "animals-anatomy", "sage_teal", "slate_blue", "cardiac_smooth_muscle", {"kind": "smooth_relaxed"}, ["smooth-muscle", "dense-bodies", "visceral"], ["CL:0000192"]),
    ("smooth_muscle_contracted_corkscrew", "Contracted Smooth Muscle (Corkscrew Nucleus)", "animals-anatomy", "sage_teal", "terracotta", "cardiac_smooth_muscle", {"kind": "smooth_contracted"}, ["smooth-muscle-contraction", "corkscrew-nucleus", "mlck"], ["GO:0006939"]),
    ("cardiac_cx43_electrical_sync", "Connexin-43 Electrical Syncytium Conduction", "signaling-arrows", "slate_blue", "terracotta", "cardiac_smooth_muscle", {"kind": "intercalated_zoom", "mod": "signal_up"}, ["connexin43", "gap-junction", "cardiac-conduction"], ["GO:0086001"]),
    ("cardiac_arvc_desmosome", "ARVC Plakophilin-2 / Desmoplakin Disc Remodeling", "clinical-medical", "dusty_plum", "terracotta", "cardiac_smooth_muscle", {"kind": "intercalated_zoom", "mod": "inhibit"}, ["arvc", "desmosome-mutation", "arrhythmogenic"], ["DOID:0050430"]),
    ("cardiac_ischemic_cx43_lateral", "Ischemic Connexin-43 Lateralization & Arrhythmia", "clinical-medical", "terracotta", "lab_graphite", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "hypoxia"}, ["cx43-lateralization", "myocardial-ischemia"], ["DOID:5844"]),
    ("cardiac_myocyte_hypertrophy", "Pressure-Overload Concentric Cardiomyocyte Hypertrophy", "clinical-medical", "terracotta", "muted_ochre", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "load_comp"}, ["cardiac-hypertrophy", "pressure-overload"], ["DOID:11984"]),
    ("cardiac_fibrosis_myofibroblast", "Interstitial Myocardial Collagen Fibrosis", "clinical-medical", "dusty_plum", "lab_graphite", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "fibrosis"}, ["cardiac-fibrosis", "myocardial-stiffness"], ["UBERON:0002349"]),
    ("cardiac_purkinje_conduction", "Subendocardial Purkinje Conduction Cardiomyocytes", "animals-anatomy", "muted_ochre", "slate_blue", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "nerve"}, ["purkinje-fiber", "his-purkinje", "conduction"], ["CL:0002068"]),
    ("smooth_vascular_vasoconstrict", "Vascular Smooth Muscle Vasoconstriction (RhoA/ROCK)", "clinical-medical", "terracotta", "slate_blue", "cardiac_smooth_muscle", {"kind": "smooth_contracted", "mod": "vasc"}, ["vasoconstriction", "vascular-smooth-muscle", "rock"], ["CL:0000359"]),
    ("smooth_vascular_no_relax", "Nitric Oxide / cGMP Smooth Muscle Vasodilation", "signaling-arrows", "sage_teal", "muted_ochre", "cardiac_smooth_muscle", {"kind": "smooth_relaxed", "mod": "repair"}, ["vasodilation", "nitric-oxide", "cgmp", "mlcp"], ["GO:0042311"]),
    ("smooth_airway_bronchospasm", "Airway Smooth Muscle Hypercontractile Bronchospasm", "clinical-medical", "dusty_plum", "terracotta", "cardiac_smooth_muscle", {"kind": "smooth_contracted", "mod": "inflam"}, ["bronchospasm", "airway-smooth-muscle", "asthma"], ["DOID:2841"]),
    ("smooth_latch_bridge_state", "Energy-Efficient Smooth Muscle Latch-Bridge State", "proteins-molecules", "slate_blue", "sage_teal", "cardiac_smooth_muscle", {"kind": "smooth_contracted", "mod": "load_comp"}, ["latch-state", "tonic-contraction", "smooth-muscle"], ["GO:0006939"]),
    ("smooth_ca_calmodulin_mlck", "Ca2+-Calmodulin MLCK Phosphorylation Cascade", "signaling-arrows", "muted_ochre", "terracotta", "cardiac_smooth_muscle", {"kind": "smooth_contracted", "mod": "calcium"}, ["calmodulin", "mlck", "smooth-muscle-calcium"], ["GO:0006939"]),
    ("smooth_phenotypic_switch", "VSMC Contractile-to-Synthetic Phenotypic Switching", "cells-immune", "dusty_plum", "muted_ochre", "cardiac_smooth_muscle", {"kind": "smooth_relaxed", "mod": "signal_up"}, ["vsmc-switching", "neointimal-hyperplasia"], ["CL:0000359"]),
    ("smooth_unitary_peristalsis", "Visceral Unitary Smooth Muscle Gap-Junction Wave", "animals-anatomy", "sage_teal", "dusty_plum", "cardiac_smooth_muscle", {"kind": "smooth_relaxed", "mod": "signal_up"}, ["peristalsis", "unitary-smooth-muscle", "gi-tract"], ["CL:0000192"]),
    ("smooth_uterine_myometrium", "Oxytocin-Driven Myometrial Smooth Muscle Contraction", "animals-anatomy", "terracotta", "dusty_plum", "cardiac_smooth_muscle", {"kind": "smooth_contracted", "mod": "signal_up"}, ["myometrium", "oxytocin", "uterine-smooth-muscle"], ["UBERON:0001296"]),
    ("cardiac_adherens_ncadherin", "Fascia Adherens N-Cadherin Force Coupling", "proteins-molecules", "slate_blue", "muted_ochre", "cardiac_smooth_muscle", {"kind": "intercalated_zoom", "mod": "load_tens"}, ["fascia-adherens", "n-cadherin", "cardiac-force"], ["GO:0014704"]),
    ("cardiac_myocarditis_infiltrate", "Lymphocytic Myocarditis Cardiomyocyte Necrosis", "clinical-medical", "terracotta", "dusty_plum", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "inflam"}, ["myocarditis", "cardiomyocyte-injury"], ["DOID:820"]),
    ("smooth_arrector_pili_tone", "Cutaneous Arrector Pili Sympathetic Smooth Muscle", "animals-anatomy", "muted_ochre", "sage_teal", "cardiac_smooth_muscle", {"kind": "smooth_relaxed", "mod": "nerve"}, ["arrector-pili", "piloerection", "sympathetic"], ["UBERON:0002031"]),
    ("cardiac_binucleated_mature", "Mature Adult Binucleated Striated Cardiomyocyte", "cells-immune", "sage_teal", "terracotta", "cardiac_smooth_muscle", {"kind": "cardiac", "mod": "scale_bar"}, ["cardiomyocyte", "binucleation", "postnatal"], ["CL:0000746"]),

    # =========================================================================
    # 22. SKIN HISTOLOGY & EPIDERMAL STRATA (27 icons)
    # =========================================================================
    ("skin_thick_5_strata", "Thick Glabrous Skin (Five Epidermal Strata & Dermis)", "animals-anatomy", "muted_ochre", "terracotta", "skin_strata", {"kind": "thick_skin"}, ["skin-histology", "epidermis", "dermis", "hypodermis"], ["UBERON:0002097"]),
    ("skin_thin_hairy_strata", "Thin Skin Cross-Section (Epidermis, Dermis, Subcutis)", "animals-anatomy", "muted_ochre", "slate_blue", "skin_strata", {"kind": "thin_skin"}, ["thin-skin", "epidermis", "reticular-dermis"], ["UBERON:0002097"]),
    ("skin_stratum_corneum_hl", "Stratum Corneum Anucleate Keratinized Layer", "animals-anatomy", "muted_ochre", "sage_teal", "skin_strata", {"kind": "thick_skin", "highlight": "corneum"}, ["stratum-corneum", "corneocytes", "keratin"], ["UBERON:0002027"]),
    ("skin_epidermis_high_power", "Epidermal Strata High-Power (Basale to Corneum)", "animals-anatomy", "slate_blue", "terracotta", "skin_strata", {"kind": "epidermis_zoom"}, ["stratum-spinosum", "stratum-granulosum", "stratum-basale"], ["UBERON:0001003"]),
    ("skin_photoaged_elastosis", "Photoaged Skin (Flattened Rete Ridges & Solar Elastosis)", "clinical-medical", "dusty_plum", "terracotta", "skin_strata", {"kind": "photoaged"}, ["photoaging", "solar-elastosis", "uv-damage"], ["UBERON:0002097"]),
    ("skin_dermal_papillae_dej", "Dermal-Epidermal Junction (DEJ) Rete Ridge Interdigitation", "animals-anatomy", "sage_teal", "terracotta", "skin_strata", {"kind": "epidermis_zoom", "mod": "scale_bar"}, ["dej", "rete-ridges", "basement-membrane"], ["UBERON:0001003"]),
    ("skin_papillary_capillary_loop", "Papillary Dermis Nutritive Capillary Loops", "animals-anatomy", "terracotta", "slate_blue", "skin_strata", {"kind": "thin_skin", "mod": "vasc"}, ["papillary-dermis", "microcirculation", "thermoregulation"], ["UBERON:0002067"]),
    ("skin_reticular_collagen", "Reticular Dermis Type I/III Collagen & Elastin", "animals-anatomy", "muted_ochre", "sage_teal", "skin_strata", {"kind": "thin_skin", "mod": "load_tens"}, ["reticular-dermis", "dermal-collagen", "elastin"], ["UBERON:0002067"]),
    ("skin_hypodermis_subcutis", "Subcutaneous Hypodermis Adipocyte Lobules", "animals-anatomy", "muted_ochre", "dusty_plum", "skin_strata", {"kind": "thick_skin", "mod": "scale_bar"}, ["hypodermis", "subcutaneous-fat", "adipocytes"], ["UBERON:0002072"]),
    ("skin_basal_stem_turnover", "Stratum Basale Keratinocyte Stem Cell Proliferation", "cells-immune", "sage_teal", "slate_blue", "skin_strata", {"kind": "epidermis_zoom", "mod": "stem"}, ["basal-stem-cells", "epidermal-turnover", "krt14"], ["CL:0000312"]),
    ("skin_langerhans_surveillance", "Stratum Spinosum Langerhans Cell Immune Surveillance", "cells-immune", "slate_blue", "sage_teal", "skin_strata", {"kind": "epidermis_zoom", "mod": "inflam"}, ["langerhans-cell", "cd207", "cutaneous-immunity"], ["CL:0000453"]),
    ("skin_desquamation_klk", "Kallikrein-Mediated Stratum Corneum Desquamation", "signaling-arrows", "muted_ochre", "terracotta", "skin_strata", {"kind": "thick_skin", "highlight": "corneum", "mod": "signal_up"}, ["desquamation", "kallikrein", "epidermal-renewal"], ["UBERON:0002027"]),
    ("skin_intrinsic_aging_thin", "Chronological Intrinsic Skin Atrophy & Thinning", "clinical-medical", "lab_graphite", "muted_ochre", "skin_strata", {"kind": "photoaged", "mod": "aging"}, ["skin-aging", "dermal-atrophy", "senescence"], ["UBERON:0002097"]),
    ("skin_steroid_atrophy", "Topical Corticosteroid-Induced Epidermal Atrophy", "clinical-medical", "dusty_plum", "lab_graphite", "skin_strata", {"kind": "photoaged", "mod": "signal_down"}, ["steroid-atrophy", "thin-epidermis"], ["UBERON:0001003"]),
    ("skin_hyperkeratosis_callus", "Mechanical Friction Hyperkeratosis (Callus)", "clinical-medical", "muted_ochre", "lab_graphite", "skin_strata", {"kind": "thick_skin", "highlight": "corneum", "mod": "load_comp"}, ["hyperkeratosis", "callus", "stratum-corneum"], ["HP:0000962"]),
    ("skin_ichthyosis_retention", "Ichthyosis Vulgaris Filaggrin Retention Scale", "clinical-medical", "lab_graphite", "slate_blue", "skin_strata", {"kind": "thick_skin", "highlight": "corneum", "mod": "inhibit"}, ["ichthyosis", "filaggrin", "hyperkeratosis"], ["DOID:1699"]),
    ("skin_scleroderma_dermal_fibrosis", "Systemic Sclerosis Dense Dermal Collagen Fibrosis", "clinical-medical", "dusty_plum", "terracotta", "skin_strata", {"kind": "thin_skin", "mod": "fibrosis"}, ["scleroderma", "dermal-fibrosis", "morphea"], ["DOID:418"]),
    ("skin_cutaneous_nociceptors", "Intraepidermal Free Nerve Ending Nociceptors", "animals-anatomy", "slate_blue", "terracotta", "skin_strata", {"kind": "thin_skin", "mod": "nerve"}, ["nociceptors", "itch", "pruritus", "c-fibers"], ["UBERON:0002097"]),
    ("skin_calcium_gradient", "Epidermal Ca2+ Differentiation Gradient (Basale to Granulosum)", "signaling-arrows", "sage_teal", "muted_ochre", "skin_strata", {"kind": "epidermis_zoom", "mod": "calcium"}, ["calcium-gradient", "keratinocyte-differentiation"], ["UBERON:0001003"]),
    ("skin_retinoid_renewal", "Retinoid-Stimulated Epidermal & Dermal Remodeling", "clinical-medical", "sage_teal", "terracotta", "skin_strata", {"kind": "photoaged", "mod": "repair"}, ["retinoid", "tretinoin", "collagen-synthesis"], ["UBERON:0002097"]),
    ("skin_dermal_lymphatics", "Superficial Dermal Lymphatic Capillary Plexus", "animals-anatomy", "sage_teal", "slate_blue", "skin_strata", {"kind": "thin_skin", "mod": "signal_down"}, ["dermal-lymphatics", "fluid-drainage"], ["UBERON:0002067"]),
    ("skin_acanthosis_nigricans", "Acanthosis Nigricans Papillomatous Epidermal Thickening", "clinical-medical", "dusty_plum", "muted_ochre", "skin_strata", {"kind": "epidermis_zoom", "mod": "signal_up"}, ["acanthosis-nigricans", "papillomatosis"], ["DOID:12442"]),
    ("skin_subcutaneous_injection", "Subcutaneous Hypodermis Drug Depot Delivery", "clinical-medical", "slate_blue", "sage_teal", "skin_strata", {"kind": "thick_skin", "mod": "signal_down"}, ["subcutaneous-injection", "depot-delivery"], ["UBERON:0002072"]),
    ("skin_intradermal_wheal", "Intradermal Papillary Vaccine / Allergy Injection", "clinical-medical", "terracotta", "sage_teal", "skin_strata", {"kind": "thin_skin", "mod": "inflam"}, ["intradermal", "skin-prick-test", "vaccine"], ["UBERON:0002067"]),
    ("skin_keratin_tonofilaments", "Stratum Spinosum KRT1/KRT10 Desmosomal Network", "proteins-molecules", "muted_ochre", "slate_blue", "skin_strata", {"kind": "epidermis_zoom", "mod": "crosslink"}, ["keratin-filaments", "desmosomes", "spinosum"], ["UBERON:0001003"]),
    ("skin_hypoxic_ulcer_margin", "Ischemic Skin Hypoxia & Capillary Rarefaction", "clinical-medical", "lab_graphite", "terracotta", "skin_strata", {"kind": "thin_skin", "mod": "hypoxia"}, ["cutaneous-ischemia", "hypoxia"], ["UBERON:0002097"]),
    ("skin_punch_histology_block", "Full-Thickness Dermatopathology Tissue Section", "labware-assays", "slate_blue", "muted_ochre", "skin_strata", {"kind": "thick_skin", "mod": "biopsy"}, ["dermatopathology", "h-and-e", "skin-biopsy"], ["NCIT:C15189"]),

    # =========================================================================
    # 23. EPIDERMAL BARRIER & LIPID LAMELLAE (22 icons)
    # =========================================================================
    ("barrier_brick_mortar_intact", "Intact Brick-and-Mortar Stratum Corneum Lipid Barrier", "receptors-membranes", "sage_teal", "slate_blue", "skin_barrier", {"disrupted": False}, ["skin-barrier", "ceramides", "corneocytes", "lamellae"], ["UBERON:0002027"]),
    ("barrier_disrupted_fissure", "Disrupted Epidermal Barrier & Lipid Lamellar Loss", "clinical-medical", "muted_ochre", "terracotta", "skin_barrier", {"disrupted": True}, ["barrier-dysfunction", "ceramide-deficiency"], ["UBERON:0002027"]),
    ("barrier_tewl_controlled", "Healthy Low Transepidermal Water Loss (TEWL)", "receptors-membranes", "slate_blue", "sage_teal", "skin_barrier", {"disrupted": False, "tewl": True}, ["tewl", "hydration", "skin-barrier"], ["UBERON:0002027"]),
    ("barrier_tewl_elevated", "Elevated Transepidermal Water Loss (TEWL) in Eczema", "clinical-medical", "terracotta", "slate_blue", "skin_barrier", {"disrupted": True, "tewl": True}, ["elevated-tewl", "xerosis", "atopic-dermatitis"], ["DOID:3310"]),
    ("barrier_transdermal_permeation", "Intercellular Lipid-Pathway Transdermal Drug Permeation", "signaling-arrows", "slate_blue", "terracotta", "skin_barrier", {"disrupted": False, "permeation": True}, ["transdermal-delivery", "percutaneous-absorption"], ["UBERON:0002027"]),
    ("barrier_ceramide_emollient", "Ceramide-Cholesterol-FFA Barrier Restoration Emollient", "clinical-medical", "sage_teal", "muted_ochre", "skin_barrier", {"disrupted": False, "mod": "repair"}, ["ceramide-repair", "emollient", "lipid-ratio"], ["UBERON:0002027"]),
    ("barrier_filaggrin_nmf", "Filaggrin Processing to Natural Moisturizing Factor (NMF)", "proteins-molecules", "sage_teal", "dusty_plum", "skin_barrier", {"disrupted": False, "mod": "signal_up"}, ["filaggrin", "nmf", "stratum-corneum"], ["UBERON:0002027"]),
    ("barrier_flg_null_mutation", "FLG Loss-of-Function Mutation Barrier Vulnerability", "clinical-medical", "dusty_plum", "terracotta", "skin_barrier", {"disrupted": True, "mod": "signal_down"}, ["flg-mutation", "atopic-march", "barrier-defect"], ["DOID:3310"]),
    ("barrier_claudin1_tight_junction", "Stratum Granulosum Claudin-1 Tight Junction Seal", "receptors-membranes", "slate_blue", "dusty_plum", "skin_barrier", {"disrupted": False, "mod": "crosslink"}, ["claudin1", "tight-junction", "skin-barrier"], ["GO:0070160"]),
    ("barrier_acid_mantle_ph", "Cutaneous Acid Mantle (pH 4.5-5.5) Antimicrobial Shield", "receptors-membranes", "muted_ochre", "sage_teal", "skin_barrier", {"disrupted": False, "mod": "scale_bar"}, ["acid-mantle", "skin-ph", "beta-glucocerebrosidase"], ["UBERON:0002027"]),
    ("barrier_alkaline_soap_damage", "Alkaline Surfactant Lipid Extraction & Swelling", "clinical-medical", "terracotta", "lab_graphite", "skin_barrier", {"disrupted": True, "mod": "inflam"}, ["surfactant-damage", "irritant-dermatitis"], ["UBERON:0002027"]),
    ("barrier_allergen_penetration", "Epicutaneous Allergen Penetration Through Cracked Barrier", "cells-immune", "terracotta", "dusty_plum", "skin_barrier", {"disrupted": True, "permeation": True}, ["allergen-sensitization", "outside-in-hypothesis"], ["DOID:3310"]),
    ("barrier_staph_colonization", "Staphylococcus aureus Colonization of Impaired Barrier", "viruses-microbes", "dusty_plum", "terracotta", "skin_barrier", {"disrupted": True, "mod": "inflam"}, ["staph-aureus", "skin-dysbiosis", "eczema"], ["DOID:3310"]),
    ("barrier_commensal_microbiome", "Commensal Microbiome Antimicrobial Peptide Symbiosis", "viruses-microbes", "sage_teal", "slate_blue", "skin_barrier", {"disrupted": False, "mod": "stem"}, ["skin-microbiome", "s-epidermidis", "amp"], ["UBERON:0002027"]),
    ("barrier_lamellar_body_exocytosis", "Odland Lamellar Body Lipid Extrusion", "organelles", "muted_ochre", "slate_blue", "skin_barrier", {"disrupted": False, "mod": "signal_up"}, ["lamellar-bodies", "odland-bodies", "lipid-secretion"], ["GO:0042599"]),
    ("barrier_microneedle_bypass", "Dissolving Microneedle Stratum Corneum Bypass", "clinical-medical", "slate_blue", "sage_teal", "skin_barrier", {"disrupted": True, "permeation": True, "mod": "repair"}, ["microneedle", "transdermal-patch"], ["UBERON:0002027"]),
    ("barrier_corneodesmosome_proteolysis", "KLK5/KLK7 Proteolytic Corneodesmosome Cleavage", "proteins-molecules", "terracotta", "muted_ochre", "skin_barrier", {"disrupted": True, "mod": "signal_up"}, ["corneodesmosome", "klk5", "netherton"], ["UBERON:0002027"]),
    ("barrier_occlusive_petrolatum", "Occlusive Hydrophobic Film TEWL Blockade", "clinical-medical", "lab_graphite", "sage_teal", "skin_barrier", {"disrupted": False, "tewl": True, "mod": "inhibit"}, ["occlusive-barrier", "petrolatum", "tewl-reduction"], ["UBERON:0002027"]),
    ("barrier_uv_lipid_peroxidation", "UV-Induced Sebum & Ceramide Lipid Peroxidation", "clinical-medical", "dusty_plum", "terracotta", "skin_barrier", {"disrupted": True, "tewl": True, "mod": "aging"}, ["lipid-peroxidation", "oxidative-barrier"], ["UBERON:0002027"]),
    ("barrier_sonophoresis_enhancement", "Low-Frequency Ultrasound Transdermal Sonophoresis", "labware-assays", "slate_blue", "dusty_plum", "skin_barrier", {"disrupted": False, "permeation": True, "mod": "ultrasound"}, ["sonophoresis", "permeation-enhancement"], ["UBERON:0002027"]),
    ("barrier_tape_stripping_assay", "Tape-Stripping Stratum Corneum Perturbation Assay", "labware-assays", "lab_graphite", "terracotta", "skin_barrier", {"disrupted": True, "mod": "scale_bar"}, ["tape-stripping", "barrier-recovery-assay"], ["NCIT:C15189"]),
    ("barrier_cornified_envelope", "Involucrin-Loricrin Transglutaminase Cornified Envelope", "proteins-molecules", "muted_ochre", "dusty_plum", "skin_barrier", {"disrupted": False, "mod": "crosslink"}, ["cornified-envelope", "loricrin", "involucrin"], ["GO:0001533"]),

    # =========================================================================
    # 24. HAIR FOLLICLE CYCLE & ALOPECIA (24 icons)
    # =========================================================================
    ("follicle_anagen_growth", "Anagen Active Hair Follicle Growth Phase", "animals-anatomy", "muted_ochre", "terracotta", "hair_follicle", {"phase": "anagen"}, ["hair-follicle", "anagen", "dermal-papilla", "bulge"], ["UBERON:0002073"]),
    ("follicle_catagen_regression", "Catagen Apoptotic Follicle Regression Phase", "animals-anatomy", "slate_blue", "terracotta", "hair_follicle", {"phase": "catagen"}, ["catagen", "follicle-regression", "hair-cycle"], ["UBERON:0002073"]),
    ("follicle_telogen_resting", "Telogen Resting Club Hair Follicle", "animals-anatomy", "lab_graphite", "muted_ochre", "hair_follicle", {"phase": "telogen"}, ["telogen", "club-hair", "resting-phase"], ["UBERON:0002073"]),
    ("follicle_androgenetic_mini", "Androgenetic Alopecia DHT Follicular Miniaturization", "clinical-medical", "dusty_plum", "terracotta", "hair_follicle", {"phase": "miniaturized"}, ["androgenetic-alopecia", "dht", "miniaturization"], ["DOID:987"]),
    ("follicle_alopecia_areata", "Alopecia Areata Peribulbar CD8+ T-Cell Swarm", "clinical-medical", "slate_blue", "terracotta", "hair_follicle", {"phase": "areata"}, ["alopecia-areata", "immune-privilege-collapse", "cd8"], ["DOID:986"]),
    ("follicle_folliculitis_pustule", "Bacterial Folliculitis Ostial Neutrophilic Pustule", "clinical-medical", "terracotta", "muted_ochre", "hair_follicle", {"phase": "folliculitis"}, ["folliculitis", "staph-aureus", "pustule"], ["DOID:10496"]),
    ("follicle_bulge_stem_cells", "Hair Follicle Bulge Lgr5+/K15+ Stem Cell Niche", "cells-immune", "sage_teal", "slate_blue", "hair_follicle", {"phase": "anagen", "mod": "stem"}, ["bulge-stem-cells", "lgr5", "hair-regeneration"], ["CL:0002559"]),
    ("follicle_wnt_beta_catenin", "Dermal Papilla Wnt/beta-Catenin Anagen Induction", "signaling-arrows", "sage_teal", "terracotta", "hair_follicle", {"phase": "anagen", "mod": "signal_up"}, ["wnt-signaling", "dermal-papilla", "anagen-entry"], ["GO:0042633"]),
    ("follicle_bmp_telogen_lock", "BMP2/BMP4 Refractory Telogen Quiescence Signal", "signaling-arrows", "slate_blue", "dusty_plum", "hair_follicle", {"phase": "telogen", "mod": "inhibit"}, ["bmp-signaling", "telogen-quiescence"], ["GO:0042633"]),
    ("follicle_jak_inhibitor_areata", "JAK1/2 Inhibitor Rescue of Alopecia Areata", "clinical-medical", "sage_teal", "dusty_plum", "hair_follicle", {"phase": "areata", "mod": "inhibit"}, ["jak-inhibitor", "alopecia-areata-therapy", "ifn-gamma"], ["DOID:986"]),
    ("follicle_5ar_finasteride_rescue", "5-Alpha-Reductase Inhibition Reversing Miniaturization", "clinical-medical", "sage_teal", "slate_blue", "hair_follicle", {"phase": "miniaturized", "mod": "repair"}, ["5-alpha-reductase", "dht-blockade", "alopecia"], ["DOID:987"]),
    ("follicle_minoxidil_vasodilation", "K-ATP Channel Vasodilator Anagen Prolongation", "clinical-medical", "terracotta", "sage_teal", "hair_follicle", {"phase": "anagen", "mod": "vasc"}, ["minoxidil-class", "follicular-perfusion", "anagen"], ["UBERON:0002073"]),
    ("follicle_telogen_effluvium", "Acute Stress-Induced Telogen Effluvium Shedding", "clinical-medical", "muted_ochre", "terracotta", "hair_follicle", {"phase": "telogen", "mod": "signal_down"}, ["telogen-effluvium", "hair-shedding"], ["DOID:987"]),
    ("follicle_chemotherapy_anagen", "Anagen Effluvium Matrix Mitotic Arrest", "clinical-medical", "dusty_plum", "lab_graphite", "hair_follicle", {"phase": "catagen", "mod": "inhibit"}, ["anagen-effluvium", "chemotherapy-alopecia"], ["DOID:987"]),
    ("follicle_scarring_cicatricial", "Cicatricial Scarring Alopecia Bulge Destruction", "clinical-medical", "lab_graphite", "terracotta", "hair_follicle", {"phase": "miniaturized", "mod": "fibrosis"}, ["scarring-alopecia", "lichen-planopilaris"], ["DOID:987"]),
    ("follicle_perifollicular_nerve", "Piloneural Lanceolate Mechanoreceptor Collar", "animals-anatomy", "slate_blue", "muted_ochre", "hair_follicle", {"phase": "anagen", "mod": "nerve"}, ["piloneural-complex", "touch-receptors"], ["UBERON:0002073"]),
    ("follicle_hair_greying_mcsc", "Melanocyte Stem Cell Depletion & Hair Greying", "cells-immune", "lab_graphite", "slate_blue", "hair_follicle", {"phase": "anagen", "mod": "aging"}, ["hair-greying", "mcsc-depletion", "aging"], ["UBERON:0002073"]),
    ("follicle_prp_dermal_papilla", "PRP Growth Factor Stimulation of Hair Follicle", "clinical-medical", "sage_teal", "muted_ochre", "hair_follicle", {"phase": "miniaturized", "mod": "signal_up"}, ["prp-hair", "dermal-papilla", "vegf"], ["UBERON:0002073"]),
    ("follicle_fue_transplant_graft", "Follicular Unit Excision (FUE) Hair Graft", "clinical-medical", "muted_ochre", "sage_teal", "hair_follicle", {"phase": "anagen", "mod": "biopsy"}, ["fue-graft", "hair-transplantation"], ["UBERON:0002073"]),
    ("follicle_catagen_tgfbeta", "TGF-beta1 / FGF5 Catagen Apoptosis Trigger", "signaling-arrows", "terracotta", "dusty_plum", "hair_follicle", {"phase": "catagen", "mod": "signal_down"}, ["fgf5", "tgf-beta", "catagen-transition"], ["GO:0042633"]),
    ("follicle_exogen_club_shed", "Exogen Proteolytic Club Hair Release", "animals-anatomy", "muted_ochre", "slate_blue", "hair_follicle", {"phase": "telogen", "mod": "signal_up"}, ["exogen", "hair-cycle", "shedding"], ["UBERON:0002073"]),
    ("follicle_hidradenitis_occlude", "Follicular Occlusion & Rupture (Hidradenitis)", "clinical-medical", "terracotta", "dusty_plum", "hair_follicle", {"phase": "folliculitis", "mod": "inflam"}, ["hidradenitis-suppurativa", "follicular-occlusion"], ["DOID:2280"]),
    ("follicle_arrector_pili_reflex", "Sympathetic Arrector Pili Contraction & Bulge Pull", "animals-anatomy", "terracotta", "sage_teal", "hair_follicle", {"phase": "anagen", "mod": "load_tens"}, ["arrector-pili", "piloerection", "stem-niche"], ["UBERON:0002031"]),
    ("follicle_trichoscopy_shaft", "Trichoscopy Follicular Unit & Hair Shaft Calibration", "labware-assays", "slate_blue", "muted_ochre", "hair_follicle", {"phase": "anagen", "mod": "scale_bar"}, ["trichoscopy", "hair-density", "dermoscopy"], ["UBERON:0002073"]),

    # =========================================================================
    # 25. CUTANEOUS GLANDS & SENSORY CORPUSCLES (22 icons)
    # =========================================================================
    ("appendage_eccrine_sweat_gland", "Eccrine Coiled Merocrine Sweat Gland", "animals-anatomy", "slate_blue", "sage_teal", "skin_appendages", {"kind": "eccrine"}, ["eccrine-gland", "sweat-gland", "thermoregulation"], ["UBERON:0000423"]),
    ("appendage_sebaceous_holocrine", "Holocrine Sebaceous Gland & Pilosebaceous Duct", "animals-anatomy", "muted_ochre", "terracotta", "skin_appendages", {"kind": "sebaceous"}, ["sebaceous-gland", "sebum", "holocrine"], ["UBERON:0001821"]),
    ("appendage_pacinian_corpuscle", "Pacinian Lamellated Deep-Vibration Corpuscle", "animals-anatomy", "dusty_plum", "terracotta", "skin_appendages", {"kind": "pacinian"}, ["pacinian-corpuscle", "vibration-receptor", "mechanoreceptor"], ["UBERON:0001990"]),
    ("appendage_meissner_corpuscle", "Meissner Papillary Fine-Touch Corpuscle", "animals-anatomy", "sage_teal", "terracotta", "skin_appendages", {"kind": "meissner"}, ["meissner-corpuscle", "light-touch", "glabrous-skin"], ["UBERON:0001991"]),
    ("appendage_nail_unit_sagittal", "Sagittal Nail Unit (Plate, Matrix, Bed, Phalanx)", "animals-anatomy", "muted_ochre", "slate_blue", "skin_appendages", {"kind": "nail"}, ["nail-plate", "nail-matrix", "lunula", "onychology"], ["UBERON:0001705"]),
    ("appendage_acne_comedone", "Acne Vulgaris Sebaceous Hyperplasia & Comedone", "clinical-medical", "terracotta", "muted_ochre", "skin_appendages", {"kind": "sebaceous", "mod": "inflam"}, ["acne-vulgaris", "comedone", "c-acnes", "sebum"], ["DOID:6543"]),
    ("appendage_isotretinoin_sebocyte", "Isotretinoin Sebaceous Gland Shrinkage & Apoptosis", "clinical-medical", "sage_teal", "muted_ochre", "skin_appendages", {"kind": "sebaceous", "mod": "signal_down"}, ["isotretinoin", "sebocyte-apoptosis", "acne-therapy"], ["DOID:6543"]),
    ("appendage_hyperhidrosis_eccrine", "Cholinergic Sympathetic Eccrine Hyperhidrosis", "clinical-medical", "slate_blue", "terracotta", "skin_appendages", {"kind": "eccrine", "mod": "signal_up"}, ["hyperhidrosis", "eccrine-sweating", "cholinergic"], ["HP:0000975"]),
    ("appendage_cf_sweat_chloride", "Cystic Fibrosis CFTR Sweat Duct Chloride Defect", "clinical-medical", "dusty_plum", "slate_blue", "skin_appendages", {"kind": "eccrine", "mod": "inhibit"}, ["sweat-test", "cftr", "cystic-fibrosis"], ["DOID:1485"]),
    ("appendage_anhidrosis_heat", "Anhidrosis & Impaired Evaporative Thermoregulation", "clinical-medical", "lab_graphite", "terracotta", "skin_appendages", {"kind": "eccrine", "mod": "signal_down"}, ["anhidrosis", "heat-intolerance", "sweat-gland"], ["HP:0000970"]),
    ("appendage_apocrine_axillary", "Apocrine Secretory Gland (Axillary / Perineal)", "animals-anatomy", "dusty_plum", "muted_ochre", "skin_appendages", {"kind": "eccrine", "mod": "vasc"}, ["apocrine-gland", "decapitation-secretion"], ["UBERON:0001993"]),
    ("appendage_pacinian_piezo2", "Pacinian Corpuscle 250 Hz Rapidly Adapting Piezo2", "signaling-arrows", "slate_blue", "terracotta", "skin_appendages", {"kind": "pacinian", "mod": "ultrasound"}, ["rapidly-adapting", "pacinian", "vibration"], ["UBERON:0001990"]),
    ("appendage_pacinian_neuropathy", "Diabetic Peripheral Neuropathy Vibration Loss", "clinical-medical", "lab_graphite", "dusty_plum", "skin_appendages", {"kind": "pacinian", "mod": "signal_down"}, ["peripheral-neuropathy", "vibration-loss"], ["DOID:5745"]),
    ("appendage_meissner_tactile", "Meissner Corpuscle Glabrous Fingertip Acuity", "animals-anatomy", "slate_blue", "muted_ochre", "skin_appendages", {"kind": "meissner", "mod": "scale_bar"}, ["tactile-acuity", "meissner", "a-beta-fiber"], ["UBERON:0001991"]),
    ("appendage_meissner_aging", "Age-Related Meissner Corpuscle Density Decline", "clinical-medical", "lab_graphite", "sage_teal", "skin_appendages", {"kind": "meissner", "mod": "aging"}, ["tactile-aging", "meissner-loss"], ["UBERON:0001991"]),
    ("appendage_nail_psoriasis_pit", "Nail Psoriasis Matrix Pitting & Onycholysis", "clinical-medical", "terracotta", "dusty_plum", "skin_appendages", {"kind": "nail", "mod": "inflam"}, ["nail-psoriasis", "onycholysis", "pitting"], ["DOID:8893"]),
    ("appendage_onychomycosis", "Onychomycosis Subungual Dermatophyte Invasion", "viruses-microbes", "dusty_plum", "muted_ochre", "skin_appendages", {"kind": "nail", "mod": "signal_down"}, ["onychomycosis", "tinea-unguium", "nail-fungus"], ["DOID:10119"]),
    ("appendage_nail_capillaroscopy", "Proximal Nailfold Videocapillaroscopy", "labware-assays", "slate_blue", "terracotta", "skin_appendages", {"kind": "nail", "mod": "vasc"}, ["nailfold-capillaroscopy", "raynaud", "scleroderma"], ["UBERON:0001705"]),
    ("appendage_nail_clubbing", "Digital Clubbing Hypoxic Distal Phalanx Remodeling", "clinical-medical", "terracotta", "slate_blue", "skin_appendages", {"kind": "nail", "mod": "hypoxia"}, ["digital-clubbing", "lovibond-angle", "hypoxia"], ["HP:0001217"]),
    ("appendage_sebaceous_androgens", "Androgen Receptor Stimulated Sebocyte Lipogenesis", "signaling-arrows", "muted_ochre", "dusty_plum", "skin_appendages", {"kind": "sebaceous", "mod": "signal_up"}, ["sebocyte", "androgen-receptor", "lipogenesis"], ["UBERON:0001821"]),
    ("appendage_eccrine_miliaria", "Miliaria Sweat Duct Obstruction (Heat Rash)", "clinical-medical", "terracotta", "sage_teal", "skin_appendages", {"kind": "eccrine", "mod": "inflam"}, ["miliaria", "sweat-duct-block"], ["DOID:10124"]),
    ("appendage_pacinian_pressure", "Deep Dermal Mechanical Compression of Pacinian Lamellae", "animals-anatomy", "sage_teal", "slate_blue", "skin_appendages", {"kind": "pacinian", "mod": "load_comp"}, ["mechanoreceptor", "deep-pressure", "pacinian"], ["UBERON:0001990"]),

    # =========================================================================
    # 26. MELANOCYTE & MELANOSOME TRANSFER (24 icons)
    # =========================================================================
    ("melanocyte_epidermal_unit", "Epidermal Melanin Unit (Melanocyte to Keratinocytes)", "cells-immune", "muted_ochre", "dusty_plum", "melanocyte_unit", {"state": "normal"}, ["melanocyte", "melanosome", "keratinocyte", "supranuclear-cap"], ["CL:0000148"]),
    ("melanocyte_uv_tanning_msh", "UV-Induced alpha-MSH / MC1R / MITF Melanogenesis", "signaling-arrows", "muted_ochre", "terracotta", "melanocyte_unit", {"state": "tanning", "mod": "signal_up"}, ["tanning", "mc1r", "mitf", "eumelanin"], ["GO:0042438"]),
    ("melanocyte_vitiligo_loss", "Vitiligo Autoimmune CD8+ T-Cell Melanocyte Destruction", "clinical-medical", "slate_blue", "terracotta", "melanocyte_unit", {"state": "vitiligo"}, ["vitiligo", "depigmentation", "cxcl10", "cd8"], ["DOID:12306"]),
    ("melanocyte_albinism_tyr", "Oculocutaneous Albinism (Tyrosinase Deficiency)", "clinical-medical", "lab_graphite", "slate_blue", "melanocyte_unit", {"state": "albinism"}, ["albinism", "tyrosinase", "amelanotic"], ["DOID:15"]),
    ("melanocyte_melasma_dermal", "Melasma Epidermal-Dermal Hyperpigmentation", "clinical-medical", "muted_ochre", "dusty_plum", "melanocyte_unit", {"state": "melasma"}, ["melasma", "hyperpigmentation", "melanophages"], ["DOID:12307"]),
    ("melanocyte_supranuclear_cap", "Supranuclear Melanin Cap DNA Photoprotection", "organelles", "sage_teal", "dusty_plum", "melanocyte_unit", {"state": "tanning", "mod": "repair"}, ["melanin-cap", "photoprotection", "keratinocyte-nucleus"], ["CL:0000148"]),
    ("melanocyte_par2_transfer", "PAR-2 Mediated Dendritic Melanosome Phagocytosis", "receptors-membranes", "slate_blue", "dusty_plum", "melanocyte_unit", {"state": "normal", "mod": "signal_up"}, ["par2", "melanosome-transfer", "dendrite"], ["GO:0032438"]),
    ("melanocyte_vitiligo_jak_repig", "Topical JAK Inhibitor Vitiligo Repigmentation", "clinical-medical", "sage_teal", "slate_blue", "melanocyte_unit", {"state": "vitiligo", "mod": "repair"}, ["vitiligo-therapy", "jak-inhibitor", "repigmentation"], ["DOID:12306"]),
    ("melanocyte_vitiligo_ifngamma", "IFN-gamma / CXCL9-10 Vitiligo Recruitment Loop", "cells-immune", "terracotta", "dusty_plum", "melanocyte_unit", {"state": "vitiligo", "mod": "inflam"}, ["ifn-gamma", "cxcl9", "vitiligo-pathogenesis"], ["DOID:12306"]),
    ("melanocyte_tyrosinase_inhib", "Tyrosinase Inhibitor (Hydroquinone / Kojic) Depigmentation", "clinical-medical", "sage_teal", "muted_ochre", "melanocyte_unit", {"state": "melasma", "mod": "inhibit"}, ["tyrosinase-inhibitor", "hyperpigmentation-therapy"], ["GO:0042438"]),
    ("melanocyte_pih_postinflam", "Post-Inflammatory Hyperpigmentation (PIH)", "clinical-medical", "terracotta", "dusty_plum", "melanocyte_unit", {"state": "melasma", "mod": "inflam"}, ["pih", "post-inflammatory-hyperpigmentation"], ["CL:0000148"]),
    ("melanocyte_stage4_melanosome", "Stage IV Mature Eumelanosome Biogenesis (PMEL17)", "organelles", "dusty_plum", "muted_ochre", "melanocyte_unit", {"state": "tanning", "mod": "scale_bar"}, ["melanosome", "pmel17", "eumelanin"], ["GO:0042470"]),
    ("melanocyte_pheomelanin_mc1r", "MC1R Variant Pheomelanin Red/Blond Pigment Shift", "proteins-molecules", "terracotta", "muted_ochre", "melanocyte_unit", {"state": "normal", "mod": "signal_down"}, ["pheomelanin", "mc1r-variant", "uv-susceptibility"], ["GO:0042438"]),
    ("melanocyte_myosin5a_transport", "Myosin-Va / Rab27a / Melanophilin Dendritic Transport", "organelles", "slate_blue", "muted_ochre", "melanocyte_unit", {"state": "normal", "mod": "crosslink"}, ["myosin5a", "rab27a", "griscelli"], ["GO:0032402"]),
    ("melanocyte_solar_lentigo", "Solar Lentigo (Age Spot) Basal Hyperpigmentation", "clinical-medical", "muted_ochre", "lab_graphite", "melanocyte_unit", {"state": "tanning", "mod": "aging"}, ["solar-lentigo", "age-spot", "photoaging"], ["CL:0000148"]),
    ("melanocyte_niacinamide_block", "Niacinamide Melanosome Transfer Blockade", "clinical-medical", "sage_teal", "slate_blue", "melanocyte_unit", {"state": "normal", "mod": "inhibit"}, ["niacinamide", "melanosome-transfer-inhibitor"], ["CL:0000148"]),
    ("melanocyte_vitiligo_nbuvb", "Narrowband UVB Follicular Melanocyte Stem Rescue", "clinical-medical", "dusty_plum", "sage_teal", "melanocyte_unit", {"state": "vitiligo", "mod": "stem"}, ["nb-uvb", "phototherapy", "vitiligo"], ["DOID:12306"]),
    ("melanocyte_melasma_vascular", "Vascular-Driven Melasma (VEGF / Endothelin-1)", "clinical-medical", "terracotta", "slate_blue", "melanocyte_unit", {"state": "melasma", "mod": "vasc"}, ["melasma-vascular", "tranexamic-acid-target"], ["DOID:12307"]),
    ("melanocyte_cafe_au_lait", "Cafe-au-Lait Macule Epidermal Hypermelanosis", "clinical-medical", "muted_ochre", "sage_teal", "melanocyte_unit", {"state": "tanning", "mod": "biopsy"}, ["cafe-au-lait", "nf1", "hypermelanosis"], ["HP:0000957"]),
    ("melanocyte_albinism_oca2", "OCA2 P-Protein Melanosomal pH Defect", "clinical-medical", "slate_blue", "lab_graphite", "melanocyte_unit", {"state": "albinism", "mod": "inhibit"}, ["oca2", "melanosome-ph", "albinism"], ["DOID:15"]),
    ("melanocyte_albinism_uv_risk", "Amelanotic Keratinocyte High UV Photodamage Risk", "clinical-medical", "terracotta", "lab_graphite", "melanocyte_unit", {"state": "albinism", "mod": "signal_up"}, ["uv-susceptibility", "albinism", "photodamage"], ["DOID:15"]),
    ("melanocyte_stem_niche_dej", "Neural Crest Derived Melanocyte Progenitor Niche", "cells-immune", "sage_teal", "dusty_plum", "melanocyte_unit", {"state": "normal", "mod": "stem"}, ["melanoblast", "neural-crest", "stem-cell"], ["CL:0000148"]),
    ("melanocyte_senescent_pigment", "Senescent Dermal Fibroblast Pigmentary Cross-Talk", "cells-immune", "lab_graphite", "dusty_plum", "melanocyte_unit", {"state": "melasma", "mod": "aging"}, ["senescence", "sasp", "hyperpigmentation"], ["CL:0000148"]),
    ("melanocyte_wood_lamp_depth", "Epidermal vs Dermal Melanin Depth Assessment", "labware-assays", "dusty_plum", "slate_blue", "melanocyte_unit", {"state": "melasma", "mod": "scale_bar"}, ["wood-lamp", "melanin-depth", "dermatology"], ["CL:0000148"]),

    # =========================================================================
    # 27. UV DNA PHOTOLESIONS (CPD / 6-4PP) & NER (24 icons)
    # =========================================================================
    ("uv_dna_cpd_dimer", "UVB-Induced Cyclobutane Pyrimidine Dimer (CPD)", "dna-rna-crispr", "slate_blue", "terracotta", "uv_dna_lesion", {"mode": "cpd"}, ["cpd", "uvb", "thymine-dimer", "dna-damage"], ["GO:0009411"]),
    ("uv_dna_64_photoproduct", "UVB-Induced (6-4) Pyrimidine-Pyrimidone Photoproduct", "dna-rna-crispr", "dusty_plum", "terracotta", "uv_dna_lesion", {"mode": "pp64"}, ["6-4pp", "photoproduct", "helix-kink", "uvb"], ["GO:0009411"]),
    ("uv_dna_uva_8oxodg", "UVA Reactive Oxygen Species 8-oxo-dG DNA Lesion", "dna-rna-crispr", "muted_ochre", "terracotta", "uv_dna_lesion", {"mode": "oxidative"}, ["uva", "8-oxo-dg", "ros", "oxidative-dna-damage"], ["GO:0006979"]),
    ("uv_dna_ner_excision", "Nucleotide Excision Repair (NER) Dual Incision", "dna-rna-crispr", "sage_teal", "slate_blue", "uv_dna_lesion", {"mode": "ner_excision"}, ["ner", "xpf", "xpg", "tfiih", "dna-repair"], ["GO:0006289"]),
    ("uv_dna_xp_repair_defect", "Xeroderma Pigmentosum (XP) Defective NER", "clinical-medical", "terracotta", "dusty_plum", "uv_dna_lesion", {"mode": "xp_defect"}, ["xeroderma-pigmentosum", "xpa", "xpc", "ner-defect"], ["DOID:0050427"]),
    ("uv_dna_photolyase_reversal", "CPD Photolyase Direct Blue-Light Photoreactivation", "dna-rna-crispr", "sage_teal", "muted_ochre", "uv_dna_lesion", {"mode": "photolyase"}, ["photolyase", "photoreactivation", "cpd-repair"], ["GO:0006281"]),
    ("uv_dna_gg_ner_xpc", "Global Genome NER (GG-NER) XPC-RAD23B Sensing", "dna-rna-crispr", "slate_blue", "sage_teal", "uv_dna_lesion", {"mode": "ner_excision", "mod": "signal_up"}, ["gg-ner", "xpc", "rad23b", "damage-recognition"], ["GO:0000715"]),
    ("uv_dna_tc_ner_csb", "Transcription-Coupled NER (TC-NER) Cockayne CSB", "dna-rna-crispr", "dusty_plum", "sage_teal", "uv_dna_lesion", {"mode": "ner_excision", "mod": "scale_bar"}, ["tc-ner", "csb", "rna-pol-ii-stall"], ["GO:0006283"]),
    ("uv_dna_c_to_t_signature", "UV Signature C>T / CC>TT Dipyridine Mutation", "dna-rna-crispr", "terracotta", "slate_blue", "uv_dna_lesion", {"mode": "cpd", "mod": "signal_up"}, ["uv-signature", "sbs7", "tp53-mutation"], ["GO:0009411"]),
    ("uv_dna_pol_eta_tls", "DNA Polymerase Eta (POLH) Error-Free CPD Bypass", "dna-rna-crispr", "sage_teal", "terracotta", "uv_dna_lesion", {"mode": "cpd", "mod": "repair"}, ["pol-eta", "translesion-synthesis", "xp-variant"], ["GO:0019985"]),
    ("uv_dna_p53_sunburn_cell", "p53-Driven Keratinocyte Apoptosis (Sunburn Cell)", "cells-immune", "terracotta", "muted_ochre", "uv_dna_lesion", {"mode": "pp64", "mod": "signal_down"}, ["sunburn-cell", "tp53", "uv-apoptosis"], ["GO:0006915"]),
    ("uv_dna_sunscreen_uvb_shield", "Broad-Spectrum UV Filter Photolesion Prevention", "clinical-medical", "sage_teal", "slate_blue", "uv_dna_lesion", {"mode": "cpd", "mod": "inhibit"}, ["photoprotection", "sunscreen", "uvb-block"], ["GO:0009411"]),
    ("uv_dna_dark_cpd_chemi", "Melanin Chemiexcitation Delayed Dark CPD Formation", "dna-rna-crispr", "dusty_plum", "muted_ochre", "uv_dna_lesion", {"mode": "cpd", "mod": "aging"}, ["dark-cpd", "chemiexcitation", "pheomelanin"], ["GO:0009411"]),
    ("uv_dna_tfiih_unwinding", "TFIIH XPB/XPD Helicase NER Bubble Unwinding", "dna-rna-crispr", "slate_blue", "muted_ochre", "uv_dna_lesion", {"mode": "ner_excision", "mod": "load_tens"}, ["tfiih", "xpd", "xpb", "helicase"], ["GO:0006289"]),
    ("uv_dna_ogg1_ber", "OGG1 Base Excision Repair of UVA 8-oxo-dG", "dna-rna-crispr", "sage_teal", "terracotta", "uv_dna_lesion", {"mode": "oxidative", "mod": "repair"}, ["ogg1", "ber", "8-oxo-dg-repair"], ["GO:0006284"]),
    ("uv_dna_atr_chk1_arrest", "ATR-CHK1 Cell Cycle Checkpoint Arrest After UV", "signaling-arrows", "dusty_plum", "slate_blue", "uv_dna_lesion", {"mode": "pp64", "mod": "inhibit"}, ["atr", "chk1", "dna-damage-checkpoint"], ["GO:0000077"]),
    ("uv_dna_xp_skin_cancer", "Xeroderma Pigmentosum Early Cutaneous Malignancy", "clinical-medical", "terracotta", "lab_graphite", "uv_dna_lesion", {"mode": "xp_defect", "mod": "inflam"}, ["xp", "skin-cancer-predisposition", "uv"], ["DOID:0050427"]),
    ("uv_dna_photolyase_liposome", "Topical Liposomal Photolyase DNA Repair Enzyme", "clinical-medical", "slate_blue", "sage_teal", "uv_dna_lesion", {"mode": "photolyase", "mod": "repair"}, ["photolyase-enzyme", "actinic-keratosis"], ["GO:0006281"]),
    ("uv_dna_gap_fill_ligase", "DNA Pol Delta/Epsilon & Ligase I NER Gap Sealing", "dna-rna-crispr", "sage_teal", "dusty_plum", "uv_dna_lesion", {"mode": "ner_excision", "mod": "repair"}, ["ner-synthesis", "dna-ligase", "pcna"], ["GO:0006289"]),
    ("uv_dna_braf_v600e_uv", "Intermittent UV Stress Driving Melanoma Oncogenesis", "clinical-medical", "terracotta", "dusty_plum", "uv_dna_lesion", {"mode": "oxidative", "mod": "signal_up"}, ["melanomagenesis", "uv-mutagenesis", "braf"], ["DOID:1909"]),
    ("uv_dna_actinic_field", "Actinic Field Cancerization TP53 Clonal Patches", "clinical-medical", "muted_ochre", "terracotta", "uv_dna_lesion", {"mode": "cpd", "mod": "biopsy"}, ["field-cancerization", "actinic-keratosis"], ["DOID:0060681"]),
    ("uv_dna_dewar_isomer", "UVA Conversion of (6-4)PP to Dewar Valence Isomer", "dna-rna-crispr", "muted_ochre", "dusty_plum", "uv_dna_lesion", {"mode": "pp64", "mod": "load_torsion"}, ["dewar-isomer", "uva-uvb", "photochemistry"], ["GO:0009411"]),
    ("uv_dna_cpd_immunoassay", "Anti-CPD Monoclonal Antibody Photodamage Assay", "labware-assays", "slate_blue", "terracotta", "uv_dna_lesion", {"mode": "cpd", "mod": "scale_bar"}, ["cpd-assay", "photobiology", "elisa"], ["NCIT:C15189"]),
    ("uv_dna_cockayne_syndrome", "Cockayne Syndrome TC-NER Progeroid Photosensitivity", "clinical-medical", "lab_graphite", "dusty_plum", "uv_dna_lesion", {"mode": "xp_defect", "mod": "aging"}, ["cockayne-syndrome", "tc-ner", "photosensitivity"], ["DOID:0050428"]),

    # =========================================================================
    # 28. INFLAMMATORY DERMATOSES (PSORIASIS & ATOPIC DERMATITIS) (24 icons)
    # =========================================================================
    ("derm_psoriasis_plaque", "Plaque Psoriasis (Acanthosis, Parakeratosis, Munro Abscess)", "clinical-medical", "muted_ochre", "terracotta", "inflammatory_dermatosis", {"kind": "psoriasis"}, ["psoriasis", "acanthosis", "parakeratosis", "munro-microabscess"], ["DOID:8893"]),
    ("derm_atopic_spongiosis", "Acute Atopic Dermatitis (Spongiosis & Barrier Fissure)", "clinical-medical", "slate_blue", "terracotta", "inflammatory_dermatosis", {"kind": "atopic"}, ["atopic-dermatitis", "eczema", "spongiosis", "th2"], ["DOID:3310"]),
    ("derm_contact_allergic", "Allergic Contact Dermatitis (Type IV Hapten Spongiosis)", "clinical-medical", "sage_teal", "terracotta", "inflammatory_dermatosis", {"kind": "contact", "mod": "inflam"}, ["contact-dermatitis", "type-iv-hypersensitivity"], ["DOID:3042"]),
    ("derm_lichen_planus_band", "Lichen Planus Saw-Tooth Rete Ridges & Band Infiltrate", "clinical-medical", "dusty_plum", "terracotta", "inflammatory_dermatosis", {"kind": "lichen_planus"}, ["lichen-planus", "interface-dermatitis", "civatte-bodies"], ["DOID:9201"]),
    ("derm_urticaria_mast_cell", "Acute Urticaria Dermal Mast Cell Degranulation & Edema", "clinical-medical", "terracotta", "dusty_plum", "inflammatory_dermatosis", {"kind": "urticaria"}, ["urticaria", "wheal", "histamine", "mast-cell"], ["DOID:1555"]),
    ("derm_psoriasis_il17_il23", "Psoriasis IL-23 / Th17 / IL-17A Keratinocyte Axis", "signaling-arrows", "terracotta", "dusty_plum", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "signal_up"}, ["il17", "il23", "th17", "psoriasis-pathogenesis"], ["DOID:8893"]),
    ("derm_psoriasis_biologic_clear", "Anti-IL-17 / IL-23 Biologic Psoriasis Clearance", "clinical-medical", "sage_teal", "slate_blue", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "inhibit"}, ["il17-inhibitor", "il23-inhibitor", "pasi-100"], ["DOID:8893"]),
    ("derm_psoriasis_auspitz_vessels", "Psoriatic Dilated Tortuous Papillary Vessels (Auspitz)", "clinical-medical", "terracotta", "slate_blue", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "vasc"}, ["auspitz-sign", "psoriatic-angiogenesis"], ["DOID:8893"]),
    ("derm_psoriasis_pustular", "Generalized Pustular Psoriasis (IL-36RN Neutrophil Surge)", "clinical-medical", "terracotta", "muted_ochre", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "inflam"}, ["pustular-psoriasis", "il36", "kogoj-pustule"], ["DOID:8893"]),
    ("derm_psoriasis_koebner", "Koebner Isomorphic Mechanical Trauma Psoriasis", "clinical-medical", "muted_ochre", "dusty_plum", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "load_shear"}, ["koebner-phenomenon", "psoriasis"], ["DOID:8893"]),
    ("derm_atopic_il4_il13", "Atopic Dermatitis IL-4 / IL-13 / TSLP Type 2 Axis", "signaling-arrows", "dusty_plum", "terracotta", "inflammatory_dermatosis", {"kind": "atopic", "mod": "signal_up"}, ["il4", "il13", "tslp", "type-2-inflammation"], ["DOID:3310"]),
    ("derm_atopic_il4ra_block", "Anti-IL-4R-alpha Biologic Eczema Barrier Recovery", "clinical-medical", "sage_teal", "slate_blue", "inflammatory_dermatosis", {"kind": "atopic", "mod": "inhibit"}, ["il4ra-blockade", "atopic-dermatitis-therapy"], ["DOID:3310"]),
    ("derm_atopic_itch_scratch", "IL-31 Pruritogenic Itch-Scratch Sensory Cycle", "signaling-arrows", "terracotta", "dusty_plum", "inflammatory_dermatosis", {"kind": "atopic", "mod": "nerve"}, ["il31", "pruritus", "itch-scratch-cycle"], ["DOID:3310"]),
    ("derm_atopic_chronic_lichen", "Chronic Lichenified Eczema Epidermal Thickening", "clinical-medical", "lab_graphite", "dusty_plum", "inflammatory_dermatosis", {"kind": "atopic", "mod": "fibrosis"}, ["lichenification", "chronic-eczema"], ["DOID:3310"]),
    ("derm_urticaria_ige_omaliz", "Anti-IgE Mast Cell Stabilization in Chronic Urticaria", "clinical-medical", "sage_teal", "dusty_plum", "inflammatory_dermatosis", {"kind": "urticaria", "mod": "inhibit"}, ["anti-ige", "chronic-urticaria", "mast-cell"], ["DOID:1555"]),
    ("derm_urticaria_h1_antihist", "H1-Receptor Antagonist Urticaria Wheal Relief", "clinical-medical", "slate_blue", "sage_teal", "inflammatory_dermatosis", {"kind": "urticaria", "mod": "repair"}, ["antihistamine", "h1-blocker", "urticaria"], ["DOID:1555"]),
    ("derm_lichen_planus_oral", "Erosive Interface Lichen Planus Basal Vacuolization", "clinical-medical", "dusty_plum", "muted_ochre", "inflammatory_dermatosis", {"kind": "lichen_planus", "mod": "inflam"}, ["interface-dermatitis", "lichen-planus"], ["DOID:9201"]),
    ("derm_seborrheic_malassezia", "Seborrheic Dermatitis Parakeratotic Shoulder Scale", "clinical-medical", "muted_ochre", "sage_teal", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "scale_bar"}, ["seborrheic-dermatitis", "malassezia"], ["DOID:8725"]),
    ("derm_rosacea_neurovasc", "Erythematotelangiectatic Rosacea Dermal Dilation", "clinical-medical", "terracotta", "sage_teal", "inflammatory_dermatosis", {"kind": "urticaria", "mod": "vasc"}, ["rosacea", "telangiectasia", "cathelicidin"], ["DOID:854"]),
    ("derm_drug_eruption_maculo", "Morbilliform Drug Eruption Perivascular T-Cells", "clinical-medical", "terracotta", "slate_blue", "inflammatory_dermatosis", {"kind": "lichen_planus", "mod": "vasc"}, ["drug-eruption", "cutaneous-adverse-reaction"], ["DOID:3042"]),
    ("derm_patch_test_hapten", "Epicutaneous Patch Testing Contact Allergen Assay", "labware-assays", "slate_blue", "muted_ochre", "inflammatory_dermatosis", {"kind": "contact", "mod": "biopsy"}, ["patch-test", "allergic-contact-dermatitis"], ["DOID:3042"]),
    ("derm_psoriasis_topical_vitd", "Vitamin D Analog Keratinocyte Proliferation Control", "clinical-medical", "sage_teal", "muted_ochre", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "repair"}, ["calcipotriol", "topical-psoriasis"], ["DOID:8893"]),
    ("derm_atopic_jak_topical", "Topical JAK1/2 Inhibition of Spongiotic Eczema", "clinical-medical", "dusty_plum", "sage_teal", "inflammatory_dermatosis", {"kind": "atopic", "mod": "repair"}, ["topical-jak", "eczema-relief"], ["DOID:3310"]),
    ("derm_psoriasis_guttate", "Post-Streptococcal Guttate Psoriasis Flare", "clinical-medical", "slate_blue", "terracotta", "inflammatory_dermatosis", {"kind": "psoriasis", "mod": "signal_down"}, ["guttate-psoriasis", "streptococcus"], ["DOID:8893"]),

    # =========================================================================
    # 29. MELANOMA INVASION & CUTANEOUS ONCOLOGY (24 icons)
    # =========================================================================
    ("onc_benign_junctional_nevus", "Benign Junctional Melanocytic Nevus", "clinical-medical", "sage_teal", "muted_ochre", "melanoma_invasion", {"stage": "nevus"}, ["melanocytic-nevus", "benign-mole", "junctional"], ["DOID:0060681"]),
    ("onc_melanoma_insitu_clark1", "Melanoma In Situ (Clark Level I — Epidermal)", "clinical-medical", "muted_ochre", "dusty_plum", "melanoma_invasion", {"stage": "clark_1"}, ["melanoma-in-situ", "clark-1", "radial-growth"], ["DOID:1909"]),
    ("onc_melanoma_clark2_micro", "Superficial Spreading Melanoma (Clark Level II)", "clinical-medical", "muted_ochre", "terracotta", "melanoma_invasion", {"stage": "clark_2"}, ["melanoma", "clark-2", "papillary-dermis"], ["DOID:1909"]),
    ("onc_melanoma_clark3_breslow", "Vertical-Growth Melanoma (Clark Level III / Breslow)", "clinical-medical", "slate_blue", "terracotta", "melanoma_invasion", {"stage": "clark_3"}, ["melanoma", "clark-3", "breslow-thickness"], ["DOID:1909"]),
    ("onc_melanoma_clark4_reticular", "Invasive Reticular-Dermal Melanoma (Clark Level IV)", "clinical-medical", "terracotta", "dusty_plum", "melanoma_invasion", {"stage": "clark_4"}, ["melanoma", "clark-4", "reticular-dermis"], ["DOID:1909"]),
    ("onc_melanoma_clark5_subcutis", "Deep Subcutaneous Invasive Melanoma (Clark Level V)", "clinical-medical", "terracotta", "lab_graphite", "melanoma_invasion", {"stage": "clark_5"}, ["melanoma", "clark-5", "subcutaneous-invasion"], ["DOID:1909"]),
    ("onc_bcc_palisading", "Basal Cell Carcinoma (BCC) Peripheral Palisading Lobule", "clinical-medical", "slate_blue", "dusty_plum", "melanoma_invasion", {"stage": "bcc"}, ["basal-cell-carcinoma", "bcc", "palisading", "ptch1"], ["DOID:2513"]),
    ("onc_scc_keratin_pearl", "Cutaneous Squamous Cell Carcinoma (SCC) Keratin Pearl", "clinical-medical", "muted_ochre", "terracotta", "melanoma_invasion", {"stage": "scc"}, ["squamous-cell-carcinoma", "scc", "keratin-pearl"], ["DOID:3151"]),
    ("onc_melanoma_ulcerated", "Ulcerated High-Risk Nodular Melanoma", "clinical-medical", "terracotta", "dusty_plum", "melanoma_invasion", {"stage": "clark_4", "mod": "inflam"}, ["ulcerated-melanoma", "nodular-melanoma"], ["DOID:1909"]),
    ("onc_melanoma_lymphovascular", "Melanoma Dermal Lymphovascular Invasion (LVI)", "clinical-medical", "dusty_plum", "terracotta", "melanoma_invasion", {"stage": "clark_4", "mod": "vasc"}, ["lymphovascular-invasion", "sentinel-node", "melanoma"], ["DOID:1909"]),
    ("onc_melanoma_til_infiltrate", "Brisk Tumor-Infiltrating Lymphocytes (TILs) in Melanoma", "cells-immune", "sage_teal", "terracotta", "melanoma_invasion", {"stage": "clark_3", "mod": "repair"}, ["tils", "anti-pd1", "melanoma-immunotherapy"], ["DOID:1909"]),
    ("onc_melanoma_braf_mek_inhib", "BRAF V600E / MEK Targeted Melanoma Regression", "clinical-medical", "sage_teal", "dusty_plum", "melanoma_invasion", {"stage": "clark_3", "mod": "inhibit"}, ["braf-inhibitor", "mek-inhibitor", "melanoma"], ["DOID:1909"]),
    ("onc_melanoma_pd1_checkpoint", "PD-1 / CTLA-4 Checkpoint Blockade Melanoma Response", "cells-immune", "slate_blue", "sage_teal", "melanoma_invasion", {"stage": "clark_4", "mod": "signal_down"}, ["checkpoint-inhibitor", "pd1", "melanoma"], ["DOID:1909"]),
    ("onc_melanoma_wide_excision", "Wide Local Excision Surgical Margins (Breslow Guided)", "clinical-medical", "slate_blue", "muted_ochre", "melanoma_invasion", {"stage": "clark_2", "mod": "scale_bar"}, ["wide-local-excision", "surgical-margin"], ["DOID:1909"]),
    ("onc_melanoma_sentinel_node", "Sentinel Lymph Node Biopsy Staging (T1b-T4)", "clinical-medical", "dusty_plum", "slate_blue", "melanoma_invasion", {"stage": "clark_3", "mod": "biopsy"}, ["slnb", "melanoma-staging"], ["DOID:1909"]),
    ("onc_bcc_hedgehog_inhib", "Smoothened (Hedgehog) Inhibitor in Locally Advanced BCC", "clinical-medical", "sage_teal", "slate_blue", "melanoma_invasion", {"stage": "bcc", "mod": "inhibit"}, ["hedgehog-pathway", "smoothened-inhibitor", "bcc"], ["DOID:2513"]),
    ("onc_bcc_mohs_surgery", "Mohs Micrographic Margin-Controlled BCC Excision", "clinical-medical", "slate_blue", "sage_teal", "melanoma_invasion", {"stage": "bcc", "mod": "scale_bar"}, ["mohs-surgery", "margin-control", "bcc"], ["DOID:2513"]),
    ("onc_scc_perineural", "High-Risk SCC Perineural Invasion (PNI)", "clinical-medical", "terracotta", "dusty_plum", "melanoma_invasion", {"stage": "scc", "mod": "nerve"}, ["perineural-invasion", "high-risk-scc"], ["DOID:3151"]),
    ("onc_scc_immunosuppressed", "Transplant Immunosuppression Aggressive Cutaneous SCC", "clinical-medical", "dusty_plum", "terracotta", "melanoma_invasion", {"stage": "scc", "mod": "signal_up"}, ["transplant-scc", "immunosuppression"], ["DOID:3151"]),
    ("onc_dysplastic_nevus", "Atypical Dysplastic Nevus with Architectural Disorder", "clinical-medical", "muted_ochre", "terracotta", "melanoma_invasion", {"stage": "nevus", "mod": "biopsy"}, ["dysplastic-nevus", "atypical-mole"], ["DOID:1909"]),
    ("onc_lentigo_maligna", "Lentigo Maligna In Situ on Sun-Damaged Skin", "clinical-medical", "lab_graphite", "dusty_plum", "melanoma_invasion", {"stage": "clark_1", "mod": "aging"}, ["lentigo-maligna", "chronic-sun-damage"], ["DOID:1909"]),
    ("onc_acral_lentiginous", "Acral Lentiginous Melanoma (Palmar / Subungual)", "clinical-medical", "dusty_plum", "muted_ochre", "melanoma_invasion", {"stage": "clark_2", "mod": "signal_up"}, ["acral-melanoma", "kit-mutation"], ["DOID:1909"]),
    ("onc_melanoma_hypoxic_core", "Thick T4 Melanoma Hypoxic Angiogenic Switch", "clinical-medical", "lab_graphite", "terracotta", "melanoma_invasion", {"stage": "clark_5", "mod": "hypoxia"}, ["tumor-hypoxia", "t4-melanoma", "angiogenesis"], ["DOID:1909"]),
    ("onc_scc_actinic_progression", "Actinic Keratosis Progression to Invasive SCC", "clinical-medical", "muted_ochre", "slate_blue", "melanoma_invasion", {"stage": "scc", "mod": "signal_up"}, ["actinic-keratosis", "scc-progression"], ["DOID:3151"]),

    # =========================================================================
    # 30. AUTOIMMUNE BLISTERING DERMATOSES (21 icons)
    # =========================================================================
    ("blister_bullous_pemphigoid", "Bullous Pemphigoid Tense Subepidermal Bulla", "clinical-medical", "slate_blue", "terracotta", "blistering_dermatosis", {"kind": "pemphigoid"}, ["bullous-pemphigoid", "bp180", "subepidermal-bulla"], ["DOID:9063"]),
    ("blister_pemphigus_vulgaris", "Pemphigus Vulgaris Suprabasal Acantholysis (Tombstones)", "clinical-medical", "muted_ochre", "terracotta", "blistering_dermatosis", {"kind": "pemphigus_vulgaris"}, ["pemphigus-vulgaris", "acantholysis", "dsg3", "tombstone"], ["DOID:9181"]),
    ("blister_pemphigus_foliaceus", "Pemphigus Foliaceus Superficial Subcorneal Split (Dsg1)", "clinical-medical", "muted_ochre", "dusty_plum", "blistering_dermatosis", {"kind": "pemphigus_foliaceus"}, ["pemphigus-foliaceus", "dsg1", "subcorneal"], ["DOID:9181"]),
    ("blister_eb_dystrophic_col7", "Dystrophic Epidermolysis Bullosa (COL7A1 Anchoring Fibrils)", "clinical-medical", "dusty_plum", "terracotta", "blistering_dermatosis", {"kind": "eb_dystrophic"}, ["epidermolysis-bullosa", "col7a1", "sub-lamina-densa"], ["DOID:0050739"]),
    ("blister_bp_anti_bp180_igg", "Linear IgG / C3 Deposition Along Lamina Lucida", "cells-immune", "sage_teal", "terracotta", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "inflam"}, ["direct-immunofluorescence", "bp180", "bp230"], ["DOID:9063"]),
    ("blister_pv_anti_dsg3_net", "Fishnet Intercellular Anti-Desmoglein-3 IgG Staining", "cells-immune", "dusty_plum", "terracotta", "blistering_dermatosis", {"kind": "pemphigus_vulgaris", "mod": "inflam"}, ["desmoglein3", "fishnet-dif", "pemphigus"], ["DOID:9181"]),
    ("blister_pv_nikolsky_shear", "Positive Nikolsky Lateral Shear Acantholysis Sign", "clinical-medical", "terracotta", "muted_ochre", "blistering_dermatosis", {"kind": "pemphigus_vulgaris", "mod": "load_shear"}, ["nikolsky-sign", "flaccid-bulla", "pemphigus"], ["DOID:9181"]),
    ("blister_pv_rituximab_bcell", "Anti-CD20 B-Cell Depletion Pemphigus Remission", "clinical-medical", "sage_teal", "slate_blue", "blistering_dermatosis", {"kind": "pemphigus_vulgaris", "mod": "inhibit"}, ["anti-cd20", "pemphigus-remission"], ["DOID:9181"]),
    ("blister_bp_elderly_pruritus", "Elderly Bullous Pemphigoid Eosinophilic Spongiosis", "clinical-medical", "lab_graphite", "terracotta", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "aging"}, ["elderly-blistering", "eosinophils", "bp"], ["DOID:9063"]),
    ("blister_bp_dup_il4_therapy", "Type 2 Targeted Therapy in Bullous Pemphigoid", "clinical-medical", "sage_teal", "dusty_plum", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "repair"}, ["bp-biologic", "eosinophil-blockade"], ["DOID:9063"]),
    ("blister_eb_gene_therapy", "Topical HSV-1 COL7A1 Gene Therapy for Dystrophic EB", "clinical-medical", "sage_teal", "slate_blue", "blistering_dermatosis", {"kind": "eb_dystrophic", "mod": "repair"}, ["col7a1-gene-therapy", "dystrophic-eb"], ["DOID:0050739"]),
    ("blister_eb_simplex_krt5", "Epidermolysis Bullosa Simplex (KRT5/KRT14 Basal Cytolysis)", "clinical-medical", "slate_blue", "dusty_plum", "blistering_dermatosis", {"kind": "pemphigus_vulgaris", "mod": "signal_down"}, ["eb-simplex", "krt5", "krt14"], ["DOID:0050739"]),
    ("blister_eb_junctional_lam332", "Junctional Epidermolysis Bullosa (Laminin-332 Defect)", "clinical-medical", "dusty_plum", "muted_ochre", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "signal_down"}, ["junctional-eb", "laminin332"], ["DOID:0050739"]),
    ("blister_dermatitis_herpetif", "Dermatitis Herpetiformis Papillary IgA Microabscesses", "clinical-medical", "muted_ochre", "terracotta", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "scale_bar"}, ["dermatitis-herpetiformis", "granular-iga", "celiac"], ["DOID:8504"]),
    ("blister_linear_iga_disease", "Linear IgA Bullous Dermatosis Subepidermal Split", "clinical-medical", "slate_blue", "muted_ochre", "blistering_dermatosis", {"kind": "pemphigoid", "mod": "biopsy"}, ["linear-iga", "drug-induced-blister"], ["DOID:9063"]),
    ("blister_sjs_ten_necrolysis", "Stevens-Johnson / TEN Full-Thickness Epidermal Necrolysis", "clinical-medical", "terracotta", "lab_graphite", "blistering_dermatosis", {"kind": "pemphigus_foliaceus", "mod": "inflam"}, ["sjs", "ten", "granulysin", "epidermal-necrolysis"], ["DOID:1664"]),
    ("blister_staph_scalded_skin", "Staphylococcal Scalded Skin Syndrome (Exfoliative Toxin Dsg1)", "viruses-microbes", "terracotta", "dusty_plum", "blistering_dermatosis", {"kind": "pemphigus_foliaceus", "mod": "load_shear"}, ["ssss", "exfoliative-toxin", "dsg1-cleavage"], ["DOID:14306"]),
    ("blister_friction_mechanical", "Mechanical Friction Shear Intraepidermal Blister", "clinical-medical", "muted_ochre", "slate_blue", "blistering_dermatosis", {"kind": "pemphigus_foliaceus", "mod": "load_tens"}, ["friction-blister", "mechanical-shear"], ["UBERON:0001003"]),
    ("blister_eb_scarring_mitten", "Recessive Dystrophic EB Chronic Fibrotic Scarring", "clinical-medical", "lab_graphite", "terracotta", "blistering_dermatosis", {"kind": "eb_dystrophic", "mod": "fibrosis"}, ["dystrophic-eb", "pseudosyndactyly", "fibrosis"], ["DOID:0050739"]),
    ("blister_salt_split_skin", "Salt-Split Skin Indirect Immunofluorescence Roof vs Floor", "labware-assays", "slate_blue", "sage_teal", "blistering_dermatosis", {"kind": "eb_dystrophic", "mod": "scale_bar"}, ["salt-split-skin", "iif-assay", "autoimmune-blistering"], ["NCIT:C15189"]),
    ("blister_paraneoplastic_pemph", "Paraneoplastic Pemphigus Interface & Acantholysis", "clinical-medical", "dusty_plum", "lab_graphite", "blistering_dermatosis", {"kind": "pemphigus_vulgaris", "mod": "biopsy"}, ["paraneoplastic-pemphigus", "plakin-autoantibodies"], ["DOID:9181"]),

    # =========================================================================
    # 31. WOUND HEALING: HEMOSTASIS & INFLAMMATION (22 icons)
    # =========================================================================
    ("wound_phase1_hemostasis", "Wound Healing Phase 1: Hemostasis & Fibrin Clot", "clinical-medical", "muted_ochre", "terracotta", "wound_hemostasis_inflam", {"phase": "hemostasis"}, ["wound-healing", "hemostasis", "platelets", "fibrin"], ["GO:0042060"]),
    ("wound_phase2_inflammation", "Wound Healing Phase 2: Neutrophil & Macrophage Inflammation", "cells-immune", "slate_blue", "terracotta", "wound_hemostasis_inflam", {"phase": "inflammation"}, ["wound-inflammation", "neutrophils", "macrophages"], ["GO:0042060"]),
    ("wound_chronic_biofilm", "Chronic Non-Healing Wound Bacterial Biofilm", "viruses-microbes", "sage_teal", "terracotta", "wound_hemostasis_inflam", {"phase": "biofilm"}, ["wound-biofilm", "chronic-wound", "infection"], ["GO:0042060"]),
    ("wound_diabetic_foot_ulcer", "Diabetic Neuroischemic Foot Ulcer (Hypoperfusion)", "clinical-medical", "dusty_plum", "terracotta", "wound_hemostasis_inflam", {"phase": "diabetic_ulcer"}, ["diabetic-ulcer", "microangiopathy", "chronic-wound"], ["DOID:9351"]),
    ("wound_platelet_pdgf_burst", "Platelet Alpha-Granule PDGF & TGF-beta Release", "signaling-arrows", "terracotta", "sage_teal", "wound_hemostasis_inflam", {"phase": "hemostasis", "mod": "signal_up"}, ["pdgf", "platelet-degranulation", "chemotaxis"], ["CL:0000233"]),
    ("wound_vasoconstriction_txa2", "Acute Reflex Vasoconstriction & Thromboxane A2", "animals-anatomy", "terracotta", "slate_blue", "wound_hemostasis_inflam", {"phase": "hemostasis", "mod": "vasc"}, ["vasoconstriction", "txa2", "hemostasis"], ["GO:0007599"]),
    ("wound_pmn_netosis", "Neutrophil Extracellular Trap (NETosis) Wound Defense", "cells-immune", "dusty_plum", "terracotta", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "inflam"}, ["netosis", "neutrophil", "antimicrobial"], ["CL:0000775"]),
    ("wound_m1_to_m2_switch", "Macrophage M1-to-M2 Pro-Resolution Transition", "cells-immune", "sage_teal", "slate_blue", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "repair"}, ["m1-m2-switch", "efferocytosis", "resolution"], ["CL:0000235"]),
    ("wound_stalled_m1_chronic", "Stalled Pro-Inflammatory M1 Chronic Wound Arrest", "clinical-medical", "terracotta", "lab_graphite", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "inhibit"}, ["stalled-inflammation", "mmp9", "chronic-ulcer"], ["GO:0042060"]),
    ("wound_venous_stasis_ulcer", "Venous Insufficiency Hemosiderin Stasis Ulcer", "clinical-medical", "slate_blue", "dusty_plum", "wound_hemostasis_inflam", {"phase": "diabetic_ulcer", "mod": "vasc"}, ["venous-ulcer", "fibrin-cuff", "stasis"], ["DOID:8549"]),
    ("wound_pressure_ischemia", "Pressure Injury (Decubitus) Shear-Ischemic Ulcer", "clinical-medical", "lab_graphite", "terracotta", "wound_hemostasis_inflam", {"phase": "diabetic_ulcer", "mod": "load_comp"}, ["pressure-ulcer", "ischemia-reperfusion"], ["DOID:8717"]),
    ("wound_surgical_debridement", "Sharp Surgical Debridement of Necrotic Biofilm", "clinical-medical", "slate_blue", "sage_teal", "wound_hemostasis_inflam", {"phase": "biofilm", "mod": "repair"}, ["debridement", "wound-bed-prep", "biofilm"], ["GO:0042060"]),
    ("wound_biofilm_antibiotic_res", "Biofilm EPS Matrix Antibiotic Tolerance", "viruses-microbes", "dusty_plum", "lab_graphite", "wound_hemostasis_inflam", {"phase": "biofilm", "mod": "inhibit"}, ["biofilm-tolerance", "eps-matrix", "pseudomonas"], ["GO:0042060"]),
    ("wound_antimicrobial_silver", "Ionic Silver Antimicrobial Biofilm Disruption", "clinical-medical", "lab_graphite", "sage_teal", "wound_hemostasis_inflam", {"phase": "biofilm", "mod": "signal_down"}, ["silver-antimicrobial", "biofilm-control"], ["GO:0042060"]),
    ("wound_coagulopathy_bleed", "Impaired Fibrin Clot Stabilization in Coagulopathy", "clinical-medical", "terracotta", "muted_ochre", "wound_hemostasis_inflam", {"phase": "hemostasis", "mod": "signal_down"}, ["coagulopathy", "impaired-hemostasis"], ["DOID:1247"]),
    ("wound_hyperbaric_oxygen", "Hyperbaric Oxygen Therapy Reversing Ulcer Hypoxia", "clinical-medical", "sage_teal", "slate_blue", "wound_hemostasis_inflam", {"phase": "diabetic_ulcer", "mod": "signal_up"}, ["hbot", "wound-oxygenation", "diabetic-foot"], ["GO:0042060"]),
    ("wound_primary_suture_closure", "Primary Intention Surgical Suture Approximation", "clinical-medical", "slate_blue", "terracotta", "wound_hemostasis_inflam", {"phase": "hemostasis", "mod": "suture"}, ["primary-intention", "surgical-closure"], ["GO:0042060"]),
    ("wound_damp_alarmin_surge", "Tissue Injury DAMP / HMGB1 / ATP Alarmin Signal", "signaling-arrows", "muted_ochre", "terracotta", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "signal_up"}, ["damps", "hmgb1", "innate-sensing"], ["GO:0006954"]),
    ("wound_aged_delayed_inflam", "Senescent Aged Wound Delayed Macrophage Clearance", "clinical-medical", "lab_graphite", "muted_ochre", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "aging"}, ["aged-wound-healing", "immunosenescence"], ["GO:0042060"]),
    ("wound_ischemic_hypoxia", "Peripheral Arterial Disease Ischemic Wound Bed", "clinical-medical", "terracotta", "dusty_plum", "wound_hemostasis_inflam", {"phase": "diabetic_ulcer", "mod": "hypoxia"}, ["arterial-ulcer", "critical-limb-ischemia"], ["DOID:0060903"]),
    ("wound_biofilm_quorum_sensing", "Pseudomonas Quorum Sensing Chronic Wound Virulence", "viruses-microbes", "sage_teal", "dusty_plum", "wound_hemostasis_inflam", {"phase": "biofilm", "mod": "inflam"}, ["quorum-sensing", "pseudomonas", "chronic-wound"], ["GO:0042060"]),
    ("wound_exudate_biomarker", "Chronic Wound Exudate Protease & pH Sampling", "labware-assays", "slate_blue", "muted_ochre", "wound_hemostasis_inflam", {"phase": "inflammation", "mod": "scale_bar"}, ["wound-exudate", "mmp-assay", "diagnostics"], ["GO:0042060"]),

    # =========================================================================
    # 32. WOUND HEALING: PROLIFERATION, GRANULATION & RE-EPITHELIALIZATION (25 icons)
    # =========================================================================
    ("wound_phase3_granulation", "Wound Healing Phase 3: Granulation Tissue Bed", "clinical-medical", "sage_teal", "terracotta", "wound_proliferation", {"mode": "granulation"}, ["granulation-tissue", "proliferation-phase", "wound"], ["GO:0042060"]),
    ("wound_reepithelialization", "Keratinocyte Migratory Tongue Re-Epithelialization", "animals-anatomy", "slate_blue", "terracotta", "wound_proliferation", {"mode": "reepithelialization"}, ["re-epithelialization", "keratinocyte-migration", "wound-closure"], ["GO:0042060"]),
    ("wound_angiogenesis_sprouts", "VEGF-Driven Angiogenic Capillary Sprouting", "animals-anatomy", "muted_ochre", "terracotta", "wound_proliferation", {"mode": "angiogenesis"}, ["angiogenesis", "vegf", "capillary-arcade"], ["GO:0001525"]),
    ("wound_hypergranulation", "Overabundant Proud-Flesh Hypergranulation Tissue", "clinical-medical", "terracotta", "dusty_plum", "wound_proliferation", {"mode": "hypergranulation"}, ["hypergranulation", "proud-flesh", "wound-complication"], ["GO:0042060"]),
    ("wound_fibroblast_col3", "Fibroblast Provisional Type III Collagen Deposition", "cells-immune", "sage_teal", "muted_ochre", "wound_proliferation", {"mode": "granulation", "mod": "signal_up"}, ["fibroblast", "type-iii-collagen", "ecm"], ["CL:0000057"]),
    ("wound_moist_healing_bed", "Moist Occlusive Environment Accelerated Migration", "clinical-medical", "slate_blue", "sage_teal", "wound_proliferation", {"mode": "reepithelialization", "mod": "repair"}, ["moist-wound-healing", "epithelialization"], ["GO:0042060"]),
    ("wound_epibole_rolled_edge", "Epibole Rolled Non-Migrating Wound Margin", "clinical-medical", "lab_graphite", "terracotta", "wound_proliferation", {"mode": "reepithelialization", "mod": "inhibit"}, ["epibole", "rolled-edge", "stalled-closure"], ["GO:0042060"]),
    ("wound_follicular_stem_reepi", "Hair Follicle Bulge Stem Cell Re-Epithelialization", "cells-immune", "sage_teal", "slate_blue", "wound_proliferation", {"mode": "reepithelialization", "mod": "stem"}, ["follicular-stem-cells", "partial-thickness-healing"], ["CL:0002559"]),
    ("wound_tip_stalk_notch", "Endothelial Tip/Stalk Cell Dll4-Notch Sprouting", "signaling-arrows", "terracotta", "slate_blue", "wound_proliferation", {"mode": "angiogenesis", "mod": "signal_up"}, ["tip-cell", "dll4-notch", "wound-angiogenesis"], ["GO:0001525"]),
    ("wound_hif1a_angiogenic_switch", "Wound Bed Hypoxia HIF-1a / VEGF Induction", "signaling-arrows", "dusty_plum", "terracotta", "wound_proliferation", {"mode": "angiogenesis", "mod": "hypoxia"}, ["hif1a", "vegf", "hypoxic-drive"], ["GO:0001525"]),
    ("wound_egf_keratinocyte", "EGF / KGF Stimulated Keratinocyte Proliferation", "signaling-arrows", "slate_blue", "sage_teal", "wound_proliferation", {"mode": "reepithelialization", "mod": "signal_up"}, ["egf", "kgf", "fgf7", "re-epithelialization"], ["GO:0042060"]),
    ("wound_integrin_fibronectin", "Integrin alpha5-beta1 Keratinocyte Fibronectin Crawling", "receptors-membranes", "muted_ochre", "slate_blue", "wound_proliferation", {"mode": "reepithelialization", "mod": "load_shear"}, ["integrin", "fibronectin", "provisional-matrix"], ["GO:0042060"]),
    ("wound_mmp1_keratinocyte", "MMP-1 Collagenase Leading-Edge Keratinocyte Detachment", "proteins-molecules", "dusty_plum", "sage_teal", "wound_proliferation", {"mode": "reepithelialization", "mod": "scale_bar"}, ["mmp1", "leading-edge", "keratinocyte-motility"], ["GO:0042060"]),
    ("wound_pericyte_maturation", "Pericyte Recruitment & Capillary Loop Stabilization", "cells-immune", "sage_teal", "terracotta", "wound_proliferation", {"mode": "angiogenesis", "mod": "repair"}, ["pericyte", "pdgfb", "vessel-maturation"], ["CL:0000669"]),
    ("wound_msc_paracrine_gran", "Mesenchymal Stem Cell Paracrine Granulation Boost", "cells-immune", "sage_teal", "dusty_plum", "wound_proliferation", {"mode": "granulation", "mod": "stem"}, ["msc-therapy", "exosomes", "granulation"], ["GO:0042060"]),
    ("wound_secondary_intention", "Secondary Intention Deep Cavity Granulation Fill", "clinical-medical", "muted_ochre", "terracotta", "wound_proliferation", {"mode": "granulation", "mod": "scale_bar"}, ["secondary-intention", "open-wound-healing"], ["GO:0042060"]),
    ("wound_silver_nitrate_hyper", "Silver Nitrate Cautery of Hypergranulation", "clinical-medical", "lab_graphite", "terracotta", "wound_proliferation", {"mode": "hypergranulation", "mod": "inhibit"}, ["hypergranulation-treatment", "cautery"], ["GO:0042060"]),
    ("wound_diabetic_impaired_angio", "Diabetic Impaired Endothelial Progenitor Angiogenesis", "clinical-medical", "dusty_plum", "lab_graphite", "wound_proliferation", {"mode": "angiogenesis", "mod": "signal_down"}, ["diabetic-angiogenesis", "epc-dysfunction"], ["DOID:9351"]),
    ("wound_electrical_galvanotaxis", "Endogenous Electric Field Keratinocyte Galvanotaxis", "signaling-arrows", "slate_blue", "muted_ochre", "wound_proliferation", {"mode": "reepithelialization", "mod": "nerve"}, ["galvanotaxis", "bioelectric-wound"], ["GO:0042060"]),
    ("wound_oxygen_collagen_hydrox", "O2-Dependent Prolyl Hydroxylase Collagen Synthesis", "proteins-molecules", "sage_teal", "terracotta", "wound_proliferation", {"mode": "granulation", "mod": "vasc"}, ["prolyl-hydroxylase", "vitamin-c", "collagen"], ["GO:0032964"]),
    ("wound_scurvy_collagen_defect", "Vitamin C Deficiency Fragile Granulation Tissue", "clinical-medical", "terracotta", "muted_ochre", "wound_proliferation", {"mode": "granulation", "mod": "signal_down"}, ["scurvy", "ascorbate-deficiency", "wound-dehiscence"], ["DOID:12177"]),
    ("wound_steroid_granulation_inh", "Glucocorticoid Suppression of Granulation & Angiogenesis", "clinical-medical", "lab_graphite", "dusty_plum", "wound_proliferation", {"mode": "granulation", "mod": "inhibit"}, ["steroid-wound-impairment", "delayed-healing"], ["GO:0042060"]),
    ("wound_delayed_primary_closure", "Tertiary Intention (Delayed Primary Suture Closure)", "clinical-medical", "slate_blue", "terracotta", "wound_proliferation", {"mode": "granulation", "mod": "suture"}, ["tertiary-intention", "delayed-closure"], ["GO:0042060"]),
    ("wound_angiogenesis_regression", "Late-Proliferation Excess Capillary Pruning", "animals-anatomy", "slate_blue", "dusty_plum", "wound_proliferation", {"mode": "angiogenesis", "mod": "aging"}, ["vessel-pruning", "scar-blanching"], ["GO:0042060"]),
    ("wound_granulation_infection", "Friable Bleeding Infected Hypergranulation", "clinical-medical", "terracotta", "slate_blue", "wound_proliferation", {"mode": "hypergranulation", "mod": "inflam"}, ["infected-granulation", "wound-bioburden"], ["GO:0042060"]),

    # =========================================================================
    # 33. WOUND HEALING: REMODELING, MYOFIBROBLAST & SCAR/KELOID (24 icons)
    # =========================================================================
    ("wound_phase4_normotrophic", "Wound Healing Phase 4: Normotrophic Collagen I Scar", "clinical-medical", "sage_teal", "slate_blue", "wound_remodeling", {"scar": "normotrophic"}, ["wound-remodeling", "normotrophic-scar", "collagen-i"], ["GO:0042060"]),
    ("wound_myofibroblast_contract", "Alpha-SMA+ Myofibroblast Wound Margin Contraction", "cells-immune", "slate_blue", "terracotta", "wound_remodeling", {"scar": "myofibroblast"}, ["myofibroblast", "alpha-sma", "wound-contraction"], ["CL:0000186"]),
    ("wound_hypertrophic_scar", "Hypertrophic Raised Scar (Confined to Wound Border)", "clinical-medical", "muted_ochre", "terracotta", "wound_remodeling", {"scar": "hypertrophic"}, ["hypertrophic-scar", "excess-collagen", "fibrosis"], ["DOID:0060681"]),
    ("wound_keloid_overhanging", "Keloid Scar (Overhanging Margins & Collagen Whorls)", "clinical-medical", "dusty_plum", "terracotta", "wound_remodeling", {"scar": "keloid"}, ["keloid", "collagen-whorls", "overgrowth"], ["DOID:0060681"]),
    ("wound_fetal_scarless_regen", "Scarless Fetal Skin Regeneration (Basket-Weave ECM)", "animals-anatomy", "sage_teal", "muted_ochre", "wound_remodeling", {"scar": "fetal"}, ["scarless-healing", "fetal-regeneration", "tgf-beta3"], ["GO:0042060"]),
    ("wound_lox_crosslinking", "Lysyl Oxidase (LOX) Covalent Collagen Cross-Linking", "proteins-molecules", "muted_ochre", "slate_blue", "wound_remodeling", {"scar": "normotrophic", "mod": "crosslink"}, ["lysyl-oxidase", "tensile-strength", "collagen-i"], ["GO:0030199"]),
    ("wound_mmp_timp_balance", "MMP / TIMP Matrix Turnover Equilibrium", "signaling-arrows", "slate_blue", "sage_teal", "wound_remodeling", {"scar": "normotrophic", "mod": "scale_bar"}, ["mmp-timp", "matrix-remodeling"], ["GO:0030198"]),
    ("wound_tgfb1_myofibroblast", "TGF-beta1 / SMAD3 Driven Myofibroblast Differentiation", "signaling-arrows", "terracotta", "dusty_plum", "wound_remodeling", {"scar": "myofibroblast", "mod": "signal_up"}, ["tgf-beta1", "smad3", "myofibroblast"], ["CL:0000186"]),
    ("wound_mechanotransduction_scar", "High-Tension Mechanical Stress Driving Hypertrophic Scar", "clinical-medical", "terracotta", "muted_ochre", "wound_remodeling", {"scar": "hypertrophic", "mod": "load_tens"}, ["mechanical-tension", "yap-taz", "hypertrophic-scar"], ["DOID:0060681"]),
    ("wound_silicone_gel_scar", "Silicone Gel Sheet Hydration Hypertrophic Scar Flattening", "clinical-medical", "sage_teal", "slate_blue", "wound_remodeling", {"scar": "hypertrophic", "mod": "repair"}, ["silicone-sheet", "scar-management"], ["DOID:0060681"]),
    ("wound_keloid_triamcinolone", "Intralesional Corticosteroid Keloid Collagen Inhibition", "clinical-medical", "sage_teal", "dusty_plum", "wound_remodeling", {"scar": "keloid", "mod": "inhibit"}, ["triamcinolone", "keloid-therapy"], ["DOID:0060681"]),
    ("wound_keloid_hypoxic_core", "Keloid Dense Avascular Hypoxic Center", "clinical-medical", "lab_graphite", "terracotta", "wound_remodeling", {"scar": "keloid", "mod": "hypoxia"}, ["keloid-hypoxia", "hif1a", "fibrosis"], ["DOID:0060681"]),
    ("wound_keloid_recurrence", "Post-Excision Keloid Inflammatory Recurrence", "clinical-medical", "terracotta", "dusty_plum", "wound_remodeling", {"scar": "keloid", "mod": "inflam"}, ["keloid-recurrence", "fibroproliferation"], ["DOID:0060681"]),
    ("wound_joint_contracture", "Burn Scar Joint Contracture Myofibroblast Persistence", "clinical-medical", "terracotta", "lab_graphite", "wound_remodeling", {"scar": "myofibroblast", "mod": "fibrosis"}, ["scar-contracture", "burn-rehab"], ["DOID:0060681"]),
    ("wound_myofibroblast_apoptosis", "Resolution-Phase Myofibroblast Apoptosis", "cells-immune", "sage_teal", "slate_blue", "wound_remodeling", {"scar": "myofibroblast", "mod": "signal_down"}, ["myofibroblast-apoptosis", "scar-maturation"], ["CL:0000186"]),
    ("wound_fractional_laser_remod", "Fractional Laser Microthermal Scar Remodeling", "clinical-medical", "dusty_plum", "sage_teal", "wound_remodeling", {"scar": "hypertrophic", "mod": "signal_down"}, ["fractional-laser", "scar-resurfacing"], ["DOID:0060681"]),
    ("wound_pressure_garment_scar", "Compressive Pressure Garment Hypertrophic Therapy", "clinical-medical", "slate_blue", "muted_ochre", "wound_remodeling", {"scar": "hypertrophic", "mod": "load_comp"}, ["pressure-garment", "burn-scar-therapy"], ["DOID:0060681"]),
    ("wound_engrailed1_fibroblast", "Engrailed-1 (En1) Fibroblast Scarring Lineage Blockade", "cells-immune", "sage_teal", "dusty_plum", "wound_remodeling", {"scar": "fetal", "mod": "inhibit"}, ["en1-fibroblast", "verteporfin-target", "antifibrotic"], ["CL:0000057"]),
    ("wound_hair_neogenesis_win", "Wound-Induced Hair Follicle Neogenesis (WIHN)", "animals-anatomy", "sage_teal", "terracotta", "wound_remodeling", {"scar": "fetal", "mod": "stem"}, ["wihn", "skin-regeneration", "wnt"], ["GO:0042060"]),
    ("wound_tensile_80pct_recovery", "80% Native Tensile Strength Mature Scar Recovery", "animals-anatomy", "slate_blue", "muted_ochre", "wound_remodeling", {"scar": "normotrophic", "mod": "load_tens"}, ["tensile-strength", "scar-maturation"], ["GO:0042060"]),
    ("wound_dehiscence_failure", "Surgical Wound Dehiscence (Collagen Cross-Link Failure)", "clinical-medical", "terracotta", "lab_graphite", "wound_remodeling", {"scar": "normotrophic", "mod": "suture"}, ["wound-dehiscence", "surgical-complication"], ["GO:0042060"]),
    ("wound_atrophic_acne_scar", "Atrophic Depressed Scar Dermal Collagen Deficit", "clinical-medical", "lab_graphite", "dusty_plum", "wound_remodeling", {"scar": "normotrophic", "mod": "signal_down"}, ["atrophic-scar", "icepick-scar", "dermatology"], ["DOID:6543"]),
    ("wound_keloid_pruritus_nerve", "Keloid Neurogenic Pruritus & Small-Fiber Density", "clinical-medical", "dusty_plum", "slate_blue", "wound_remodeling", {"scar": "keloid", "mod": "nerve"}, ["keloid-pain", "neurogenic-inflammation"], ["DOID:0060681"]),
    ("wound_hypertrophic_vasc", "Erythematous Hypervascular Immature Hypertrophic Scar", "clinical-medical", "terracotta", "sage_teal", "wound_remodeling", {"scar": "hypertrophic", "mod": "vasc"}, ["immature-scar", "scar-erythema"], ["DOID:0060681"]),

    # =========================================================================
    # 34. BURN DEPTH CLASSIFICATION & SKIN GRAFTS (22 icons)
    # =========================================================================
    ("burn_first_degree_epidermal", "First-Degree Superficial Epidermal Thermal Burn", "clinical-medical", "muted_ochre", "terracotta", "burn_graft", {"kind": "burn_1"}, ["first-degree-burn", "superficial-burn", "erythema"], ["DOID:0060681"]),
    ("burn_second_degree_sup", "Second-Degree Superficial Partial-Thickness Burn (Blister)", "clinical-medical", "muted_ochre", "terracotta", "burn_graft", {"kind": "burn_2_sup"}, ["second-degree-burn", "partial-thickness", "blister"], ["DOID:0060681"]),
    ("burn_second_degree_deep", "Second-Degree Deep Partial-Thickness Reticular Burn", "clinical-medical", "terracotta", "dusty_plum", "burn_graft", {"kind": "burn_2_deep"}, ["deep-partial-thickness", "reticular-dermis-burn"], ["DOID:0060681"]),
    ("burn_third_degree_full", "Third-Degree Full-Thickness Eschar Burn", "clinical-medical", "lab_graphite", "terracotta", "burn_graft", {"kind": "burn_3"}, ["third-degree-burn", "full-thickness", "eschar"], ["DOID:0060681"]),
    ("burn_jackson_3_zones", "Jackson's Burn Model (Coagulation, Stasis, Hyperemia)", "clinical-medical", "muted_ochre", "terracotta", "burn_graft", {"kind": "jackson_zones"}, ["jackson-zones", "zone-of-stasis", "burn-pathology"], ["DOID:0060681"]),
    ("graft_stsg_meshed", "Meshed Split-Thickness Skin Graft (STSG) Expansion", "clinical-medical", "sage_teal", "terracotta", "burn_graft", {"kind": "stsg_mesh"}, ["stsg", "meshed-skin-graft", "burn-reconstruction"], ["NCIT:C15254"]),
    ("graft_acellular_dermal_matrix", "Acellular Dermal Matrix (ADM) Bilayer Regeneration", "clinical-medical", "slate_blue", "sage_teal", "burn_graft", {"kind": "adm"}, ["acellular-dermal-matrix", "dermal-template", "neodermis"], ["NCIT:C15254"]),
    ("burn_stasis_resuscitation", "Fluid Resuscitation Salvaging Jackson Zone of Stasis", "clinical-medical", "sage_teal", "slate_blue", "burn_graft", {"kind": "jackson_zones", "mod": "vasc"}, ["parkland-resuscitation", "zone-of-stasis"], ["DOID:0060681"]),
    ("burn_stasis_conversion", "Hypoperfusion Burn Wound Depth Conversion", "clinical-medical", "terracotta", "lab_graphite", "burn_graft", {"kind": "jackson_zones", "mod": "hypoxia"}, ["burn-conversion", "microthrombosis"], ["DOID:0060681"]),
    ("burn_escharotomy_release", "Circumferential Third-Degree Burn Escharotomy", "clinical-medical", "terracotta", "slate_blue", "burn_graft", {"kind": "burn_3", "mod": "load_tens"}, ["escharotomy", "compartment-release", "burn"], ["NCIT:C15254"]),
    ("burn_fourth_degree_deep", "Fourth-Degree Burn Involving Muscle & Bone", "clinical-medical", "dusty_plum", "terracotta", "burn_graft", {"kind": "burn_3", "mod": "signal_down"}, ["fourth-degree-burn", "electrical-burn"], ["DOID:0060681"]),
    ("burn_chemical_alkali", "Alkali Chemical Liquefaction Deep Dermal Burn", "clinical-medical", "dusty_plum", "muted_ochre", "burn_graft", {"kind": "burn_2_deep", "mod": "signal_down"}, ["chemical-burn", "alkali-injury"], ["DOID:0060681"]),
    ("burn_uv_sunburn_erythema", "UVB Acute Sunburn Erythema & Prostaglandin Flare", "clinical-medical", "terracotta", "muted_ochre", "burn_graft", {"kind": "burn_1", "mod": "inflam"}, ["sunburn", "uvb-erythema"], ["DOID:0060681"]),
    ("burn_nociceptor_destruction", "Full-Thickness Insensate Nociceptor Destruction", "clinical-medical", "lab_graphite", "dusty_plum", "burn_graft", {"kind": "burn_3", "mod": "nerve"}, ["insensate-eschar", "burn-nerve-loss"], ["DOID:0060681"]),
    ("burn_painful_partial_nerves", "Exposed Intact Dermal Nociceptors in 2nd-Degree Burn", "clinical-medical", "terracotta", "slate_blue", "burn_graft", {"kind": "burn_2_sup", "mod": "nerve"}, ["partial-thickness-pain", "dermal-nerves"], ["DOID:0060681"]),
    ("graft_stsg_imbibition", "Skin Graft Plasmatic Imbibition & Inosculation", "animals-anatomy", "sage_teal", "terracotta", "burn_graft", {"kind": "stsg_mesh", "mod": "vasc"}, ["plasmatic-imbibition", "inosculation", "graft-take"], ["NCIT:C15254"]),
    ("graft_stsg_shear_failure", "Hematoma / Shear Forces Causing Skin Graft Failure", "clinical-medical", "terracotta", "lab_graphite", "burn_graft", {"kind": "stsg_mesh", "mod": "load_shear"}, ["graft-failure", "shear-loss", "hematoma"], ["NCIT:C15254"]),
    ("graft_ftsg_full_thickness", "Full-Thickness Skin Graft (FTSG) Minimal Contraction", "clinical-medical", "slate_blue", "muted_ochre", "burn_graft", {"kind": "adm", "mod": "suture"}, ["ftsg", "facial-reconstruction", "skin-graft"], ["NCIT:C15254"]),
    ("graft_cultured_epidermal_cea", "Autologous Cultured Epidermal Autograft (CEA)", "cells-immune", "sage_teal", "slate_blue", "burn_graft", {"kind": "adm", "mod": "stem"}, ["cultured-keratinocytes", "cea", "major-burns"], ["NCIT:C15254"]),
    ("graft_adm_vascularization", "Neovascular Ingrowth into Acellular Dermal Matrix", "animals-anatomy", "muted_ochre", "terracotta", "burn_graft", {"kind": "adm", "mod": "vasc"}, ["adm-revascularization", "tissue-engineering"], ["NCIT:C15254"]),
    ("burn_spray_skin_cells", "Point-of-Care Autologous Skin Cell Suspension Spray", "clinical-medical", "sage_teal", "muted_ochre", "burn_graft", {"kind": "burn_2_deep", "mod": "repair"}, ["cell-suspension", "re-epithelialization", "burn"], ["NCIT:C15254"]),
    ("burn_sepsis_eschar_inv", "Burn Wound Eschar Microbial Invasion & Sepsis", "viruses-microbes", "terracotta", "dusty_plum", "burn_graft", {"kind": "burn_3", "mod": "inflam"}, ["burn-sepsis", "pseudomonas", "eschar"], ["DOID:0060681"]),

    # =========================================================================
    # 35. ORTHOPEDIC & DERMATOLOGY BIOMATERIALS (24 icons)
    # =========================================================================
    ("biomat_ha_tcp_bone_scaffold", "Porous Hydroxyapatite / beta-TCP Bone Graft Scaffold", "labware-assays", "muted_ochre", "terracotta", "msk_biomaterial", {"kind": "bone_scaffold"}, ["hydroxyapatite", "beta-tcp", "bone-scaffold", "osteoconduction"], ["NCIT:C50076"]),
    ("biomat_npwt_foam_suction", "Negative-Pressure Wound Therapy (NPWT) Reticulated Foam", "clinical-medical", "slate_blue", "terracotta", "msk_biomaterial", {"kind": "npwt"}, ["npwt", "wound-vacuum", "macrostrain", "microstrain"], ["NCIT:C50076"]),
    ("biomat_hydrogel_dressing", "Crosslinked Bioactive Hydrogel Wound Dressing", "labware-assays", "sage_teal", "terracotta", "msk_biomaterial", {"kind": "hydrogel"}, ["hydrogel-dressing", "moist-healing", "controlled-release"], ["NCIT:C50076"]),
    ("biomat_electrospun_nanofiber", "Electrospun Collagen/PCL Nanofiber Dermal Matrix", "labware-assays", "muted_ochre", "slate_blue", "msk_biomaterial", {"kind": "nanofiber"}, ["electrospun-nanofibers", "dermal-scaffold", "pcl"], ["NCIT:C50076"]),
    ("biomat_prp_fibrin_matrix", "Platelet-Rich Plasma / Fibrin (PRP/PRF) Orthobiologic", "cells-immune", "terracotta", "muted_ochre", "msk_biomaterial", {"kind": "prp"}, ["prp", "prf", "orthobiologics", "growth-factors"], ["CL:0000233"]),
    ("biomat_3d_titanium_lattice", "3D-Printed Trabecular Titanium Lattice Implant", "clinical-medical", "lab_graphite", "slate_blue", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "mineral"}, ["3d-printed-titanium", "trabecular-metal", "osseointegration"], ["NCIT:C50076"]),
    ("biomat_bmp2_collagen_sponge", "BMP-2 Loaded Absorbable Collagen Bone Sponge", "clinical-medical", "sage_teal", "muted_ochre", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "signal_up"}, ["bmp2", "osteoinductive-scaffold", "spinal-fusion"], ["NCIT:C50076"]),
    ("biomat_osteochondral_biphasic", "Biphasic Osteochondral Cartilage-Bone Scaffold", "labware-assays", "slate_blue", "sage_teal", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "scale_bar"}, ["osteochondral-scaffold", "cartilage-engineering"], ["NCIT:C50076"]),
    ("biomat_msc_seeded_scaffold", "MSC-Seeded Tissue-Engineered Bone Construct", "cells-immune", "sage_teal", "terracotta", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "stem"}, ["msc-scaffold", "bone-tissue-engineering"], ["NCIT:C50076"]),
    ("biomat_vascularized_bone_graft", "Pre-Vascularized Angiogenic Bone Scaffold", "animals-anatomy", "muted_ochre", "terracotta", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "vasc"}, ["vascularized-scaffold", "bone-regeneration"], ["NCIT:C50076"]),
    ("biomat_npwt_instillation", "NPWT with Antimicrobial Topical Instillation", "clinical-medical", "sage_teal", "slate_blue", "msk_biomaterial", {"kind": "npwt", "mod": "repair"}, ["npwt-instillation", "complex-wound"], ["NCIT:C50076"]),
    ("biomat_npwt_perfusion_boost", "NPWT Microstrain Angiogenesis & Edema Reduction", "clinical-medical", "slate_blue", "muted_ochre", "msk_biomaterial", {"kind": "npwt", "mod": "vasc"}, ["npwt-microstrain", "wound-perfusion"], ["NCIT:C50076"]),
    ("biomat_alginate_exudate", "Calcium Alginate High-Exudate Hemostatic Dressing", "clinical-medical", "sage_teal", "dusty_plum", "msk_biomaterial", {"kind": "hydrogel", "mod": "calcium"}, ["calcium-alginate", "exudate-management"], ["NCIT:C50076"]),
    ("biomat_silver_hydrogel", "Antimicrobial Silver-Nanoparticle Hydrogel Dressing", "clinical-medical", "lab_graphite", "sage_teal", "msk_biomaterial", {"kind": "hydrogel", "mod": "inhibit"}, ["silver-nanoparticle", "antimicrobial-dressing"], ["NCIT:C50076"]),
    ("biomat_smart_ph_hydrogel", "pH-Responsive Smart Theranostic Wound Hydrogel", "labware-assays", "dusty_plum", "sage_teal", "msk_biomaterial", {"kind": "hydrogel", "mod": "signal_up"}, ["smart-hydrogel", "wound-sensor"], ["NCIT:C50076"]),
    ("biomat_injectable_ha_gel", "Injectable Hyaluronic Acid Cartilage Hydrogel", "clinical-medical", "slate_blue", "sage_teal", "msk_biomaterial", {"kind": "hydrogel", "mod": "repair"}, ["hyaluronic-acid-hydrogel", "cartilage-repair"], ["NCIT:C50076"]),
    ("biomat_aligned_tendon_fibers", "Uniaxially Aligned Nanofiber Tendon Patch", "labware-assays", "sage_teal", "slate_blue", "msk_biomaterial", {"kind": "nanofiber", "mod": "load_tens"}, ["tendon-patch", "aligned-nanofibers", "rotator-cuff"], ["NCIT:C50076"]),
    ("biomat_chitosan_hemostatic", "Chitosan Cationic Hemostatic Nanofiber Pad", "clinical-medical", "terracotta", "sage_teal", "msk_biomaterial", {"kind": "nanofiber", "mod": "vasc"}, ["chitosan", "hemostatic-dressing", "trauma"], ["NCIT:C50076"]),
    ("biomat_silk_fibroin_mesh", "Biocompatible Silk Fibroin Dermal Regeneration Mesh", "labware-assays", "muted_ochre", "dusty_plum", "msk_biomaterial", {"kind": "nanofiber", "mod": "crosslink"}, ["silk-fibroin", "biomaterial-scaffold"], ["NCIT:C50076"]),
    ("biomat_leukocyte_poor_prp", "Leukocyte-Poor PRP for Intra-Articular OA", "clinical-medical", "sage_teal", "terracotta", "msk_biomaterial", {"kind": "prp", "mod": "repair"}, ["lp-prp", "knee-oa", "orthobiologics"], ["CL:0000233"]),
    ("biomat_leukocyte_rich_prp", "Leukocyte-Rich PRP for Chronic Tendinopathy", "clinical-medical", "terracotta", "slate_blue", "msk_biomaterial", {"kind": "prp", "mod": "inflam"}, ["lr-prp", "tendinopathy", "orthobiologics"], ["CL:0000233"]),
    ("biomat_bmac_marrow_concentrate", "Bone Marrow Aspirate Concentrate (BMAC) Stem Matrix", "cells-immune", "dusty_plum", "terracotta", "msk_biomaterial", {"kind": "prp", "mod": "stem"}, ["bmac", "msc-concentrate", "orthopedics"], ["UBERON:0002371"]),
    ("biomat_bioprinted_skin_construct", "3D Bioprinted Full-Thickness Dermal-Epidermal Construct", "labware-assays", "slate_blue", "terracotta", "msk_biomaterial", {"kind": "nanofiber", "mod": "stem"}, ["3d-bioprinting", "skin-substitute"], ["NCIT:C50076"]),
    ("biomat_pmma_antibiotic_spacer", "Antibiotic-Loaded PMMA Bone Cement Spacer", "clinical-medical", "lab_graphite", "terracotta", "msk_biomaterial", {"kind": "bone_scaffold", "mod": "inhibit"}, ["pmma-spacer", "masquelet", "pji"], ["NCIT:C50076"]),

    # =========================================================================
    # 36. MSK & DERMATOLOGY DIAGNOSTICS / BIOMECHANICS (23 icons)
    # =========================================================================
    ("diag_dexa_bone_density", "DEXA Dual-Energy X-Ray Bone Mineral Densitometry", "labware-assays", "slate_blue", "terracotta", "msk_diagnostic", {"kind": "dexa"}, ["dexa", "bmd", "t-score", "osteoporosis-screening"], ["NCIT:C48789"]),
    ("diag_dermoscopy_pigment", "Polarized Dermoscopy Reticular Pigment Network", "clinical-medical", "slate_blue", "dusty_plum", "msk_diagnostic", {"kind": "dermoscopy"}, ["dermoscopy", "melanoma-screening", "pigment-network"], ["NCIT:C116655"]),
    ("diag_skin_punch_biopsy", "Cylindrical Skin Punch Biopsy (Full-Thickness Core)", "clinical-medical", "slate_blue", "terracotta", "msk_diagnostic", {"kind": "punch_biopsy"}, ["punch-biopsy", "dermatopathology", "skin-core"], ["NCIT:C51835"]),
    ("diag_emg_muap_trace", "Needle Electromyography (EMG) Motor Unit Action Potential", "labware-assays", "slate_blue", "terracotta", "msk_diagnostic", {"kind": "emg"}, ["emg", "muap", "neuromuscular-diagnostics"], ["NCIT:C38056"]),
    ("diag_stress_strain_jcurve", "Tendon / Bone Biomechanical Stress-Strain J-Curve", "labware-assays", "slate_blue", "terracotta", "msk_diagnostic", {"kind": "stress_strain"}, ["stress-strain", "youngs-modulus", "yield-point"], ["NCIT:C17208"]),
    ("diag_gait_grf_mcurve", "Bipedal Gait Vertical Ground Reaction Force (GRF) M-Curve", "labware-assays", "sage_teal", "terracotta", "msk_diagnostic", {"kind": "gait_grf"}, ["gait-analysis", "ground-reaction-force", "biomechanics"], ["NCIT:C17208"]),
    ("diag_dexa_osteoporosis_tscore", "DEXA Osteoporotic Low BMD (T-Score <= -2.5)", "clinical-medical", "terracotta", "muted_ochre", "msk_diagnostic", {"kind": "dexa", "mod": "signal_down"}, ["t-score", "osteoporosis-diagnosis", "dexa"], ["DOID:11476"]),
    ("diag_dexa_trabecular_tbs", "DEXA Trabecular Bone Score (TBS) Microarchitecture", "labware-assays", "sage_teal", "slate_blue", "msk_diagnostic", {"kind": "dexa", "mod": "scale_bar"}, ["tbs", "trabecular-bone-score", "fracture-risk"], ["NCIT:C48789"]),
    ("diag_qct_volumetric_bmd", "Quantitative CT Volumetric Spine Densitometry", "labware-assays", "lab_graphite", "slate_blue", "msk_diagnostic", {"kind": "dexa", "mod": "mineral"}, ["qct", "volumetric-bmd", "bone-imaging"], ["NCIT:C17204"]),
    ("diag_dermoscopy_melanoma_veil", "Dermoscopy Atypical Blue-White Veil & Streaks", "clinical-medical", "dusty_plum", "terracotta", "msk_diagnostic", {"kind": "dermoscopy", "mod": "inflam"}, ["blue-white-veil", "melanoma-dermoscopy"], ["DOID:1909"]),
    ("diag_dermoscopy_vascular", "Dermoscopy Arborizing Vessels (BCC) & Dotted Vessels", "clinical-medical", "terracotta", "slate_blue", "msk_diagnostic", {"kind": "dermoscopy", "mod": "vasc"}, ["arborizing-vessels", "vascular-dermoscopy"], ["DOID:2513"]),
    ("diag_wood_lamp_uv_exam", "Wood's Lamp 365 nm UVA Cutaneous Fluorescence Exam", "clinical-medical", "dusty_plum", "sage_teal", "msk_diagnostic", {"kind": "dermoscopy", "mod": "ultrasound"}, ["woods-lamp", "vitiligo-exam", "erythrasma"], ["NCIT:C116655"]),
    ("diag_punch_biopsy_dif", "Perilesional Punch Biopsy for Direct Immunofluorescence", "clinical-medical", "sage_teal", "dusty_plum", "msk_diagnostic", {"kind": "punch_biopsy", "mod": "biopsy"}, ["dif-biopsy", "autoimmune-blistering"], ["NCIT:C51835"]),
    ("diag_punch_biopsy_suture", "Punch Biopsy Defect Simple Interrupted Closure", "clinical-medical", "muted_ochre", "slate_blue", "msk_diagnostic", {"kind": "punch_biopsy", "mod": "suture"}, ["biopsy-closure", "dermatologic-surgery"], ["NCIT:C51835"]),
    ("diag_emg_myopathic_poly", "Myopathic Short-Duration Polyphasic EMG Recruitment", "clinical-medical", "dusty_plum", "terracotta", "msk_diagnostic", {"kind": "emg", "mod": "signal_down"}, ["myopathy-emg", "early-recruitment"], ["NCIT:C38056"]),
    ("diag_emg_neuropathic_giant", "Neuropathic Giant Reinnervated MUAP EMG Trace", "clinical-medical", "terracotta", "slate_blue", "msk_diagnostic", {"kind": "emg", "mod": "signal_up"}, ["neuropathy-emg", "giant-muap", "denervation"], ["NCIT:C38056"]),
    ("diag_emg_surface_biomech", "Surface EMG Muscle Activation Timing Telemetry", "labware-assays", "sage_teal", "slate_blue", "msk_diagnostic", {"kind": "emg", "mod": "nerve"}, ["surface-emg", "kinesiology", "gait"], ["NCIT:C38056"]),
    ("diag_stress_strain_brittle", "Osteoporotic Brittle Bone Reduced Toughness Curve", "clinical-medical", "terracotta", "lab_graphite", "msk_diagnostic", {"kind": "stress_strain", "mod": "signal_down"}, ["brittle-bone", "fracture-toughness", "biomechanics"], ["DOID:11476"]),
    ("diag_stress_strain_viscoelastic", "Tendon Viscoelastic Hysteresis & Creep Curve", "labware-assays", "sage_teal", "muted_ochre", "msk_diagnostic", {"kind": "stress_strain", "mod": "load_tens"}, ["viscoelasticity", "hysteresis", "tendon-testing"], ["UBERON:0000043"]),
    ("diag_gait_antalgic_asymm", "Antalgic OA / Post-Op Asymmetric Gait GRF", "clinical-medical", "terracotta", "muted_ochre", "msk_diagnostic", {"kind": "gait_grf", "mod": "signal_down"}, ["antalgic-gait", "limp", "osteoarthritis"], ["DOID:8398"]),
    ("diag_gait_running_impact", "Running Impact Transient Peak Ground Reaction Force", "labware-assays", "slate_blue", "terracotta", "msk_diagnostic", {"kind": "gait_grf", "mod": "load_comp"}, ["running-biomechanics", "impact-peak", "sports-med"], ["NCIT:C17208"]),
    ("diag_shear_wave_elastography", "Musculoskeletal Shear-Wave Ultrasound Elastography", "labware-assays", "sage_teal", "dusty_plum", "msk_diagnostic", {"kind": "stress_strain", "mod": "ultrasound"}, ["elastography", "tendon-stiffness", "ultrasound"], ["NCIT:C17208"]),
    ("diag_oct_skin_tomography", "Optical Coherence Tomography (OCT) Non-Invasive Skin Depth", "labware-assays", "dusty_plum", "slate_blue", "msk_diagnostic", {"kind": "punch_biopsy", "mod": "ultrasound"}, ["skin-oct", "non-invasive-imaging", "dermatology"], ["NCIT:C116655"]),
])


# =============================================================================
# STRICT BOUNDS & PRIMITIVE VALIDATOR + BUILDER
# =============================================================================

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")


def _check_svg_strict(iid: str, raw: str) -> List[str]:
    errs: List[str] = []
    root = ET.fromstring(raw)
    prim_count = 0
    min_x, min_y = 999.0, 999.0
    max_x, max_y = -999.0, -999.0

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

    for elem in root.iter():
        tag = kit.local_name(elem.tag)
        if tag not in kit.PRIMITIVE_TAGS:
            continue
        prim_count += 1
        a = elem.attrib
        if tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            upd(cx - r, cy - r)
            upd(cx + r, cy + r)
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            upd(cx - rx, cy - ry)
            upd(cx + rx, cy + ry)
        elif tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            upd(x, y)
            upd(x + w, y + h)
        elif tag == "line":
            upd(float(a["x1"]), float(a["y1"]))
            upd(float(a["x2"]), float(a["y2"]))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(a["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1])
        elif tag == "path":
            # Parse absolute coordinates from M/L/Q/C/H/V tokens (skip relative a/r arc radii)
            d = a["d"]
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", d)
            cmd = ""
            i = 0
            cur_x, cur_y = 64.0, 64.0
            while i < len(tokens):
                t = tokens[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    continue
                if cmd in ("M", "L", "T"):
                    cur_x, cur_y = float(tokens[i]), float(tokens[i + 1])
                    upd(cur_x, cur_y)
                    i += 2
                elif cmd == "H":
                    cur_x = float(tokens[i])
                    upd(cur_x, cur_y)
                    i += 1
                elif cmd == "V":
                    cur_y = float(tokens[i])
                    upd(cur_x, cur_y)
                    i += 1
                elif cmd == "Q":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    cur_x, cur_y = float(tokens[i + 2]), float(tokens[i + 3])
                    upd(cur_x, cur_y)
                    i += 4
                elif cmd == "C":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    upd(float(tokens[i + 2]), float(tokens[i + 3]))
                    cur_x, cur_y = float(tokens[i + 4]), float(tokens[i + 5])
                    upd(cur_x, cur_y)
                    i += 6
                elif cmd == "A":
                    cur_x, cur_y = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(cur_x, cur_y)
                    i += 7
                elif cmd == "a":
                    cur_x += float(tokens[i + 5])
                    cur_y += float(tokens[i + 6])
                    upd(cur_x, cur_y)
                    i += 7
                else:
                    i += 1

    if prim_count < 8:
        errs.append(f"prim_count={prim_count} < 8")
    elif prim_count > 50:
        errs.append(f"prim_count={prim_count} > 50")
    if min_x < 13.5 or min_y < 13.5 or max_x > 114.5 or max_y > 114.5:
        errs.append(f"bounds=[{min_x:.1f},{min_y:.1f},{max_x:.1f},{max_y:.1f}] outside [14,14,114,114]")
    return errs


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    strict_errors: List[str] = []

    for slug, title, category, palette, accent, arch_name, cfg, tags, ontology in SPEC_LIST:
        iid = f"{PREFIX}{slug}"
        p = PALETTES[palette]
        p2 = accent_palette(palette, accent)
        renderer = ARCHETYPES[arch_name]
        els = renderer(p, p2, cfg)
        els = apply_modifier(els, p, p2, cfg)
        svg_text = svg_doc(f"{title} ({arch_name})", els)

        serrs = _check_svg_strict(iid, svg_text)
        if serrs:
            strict_errors.append(f"{iid}: {'; '.join(serrs)}")

        records.append({
            "id": iid,
            "title": title,
            "category": category,
            "collection": DOMAIN_TITLE,
            "palette": palette,
            "tags": tags,
            "ontology": ontology,
            "svg": svg_text,
        })

    if strict_errors:
        raise AssertionError(
            f"Strict bounds/primitive check failed on {len(strict_errors)} icon(s):\n"
            + "\n".join(strict_errors[:25])
        )
    return records


def main() -> int:
    assert len(ARCHETYPES) >= 32, f"Expected >= 32 archetypes, got {len(ARCHETYPES)}"
    assert len(SPEC_LIST) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} specs, got {len(SPEC_LIST)}"
    records = build_records()
    summary = write_v2_shard(6, records, PREFIX, EXPECTED_COUNT, DOMAIN_TITLE)
    summary["archetypes"] = len(ARCHETYPES)
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
