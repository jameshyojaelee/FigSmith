#!/usr/bin/env python3
"""Swarm Agent V2-04: Hematology, Coagulation, Lymphatics & Vascular Biology (850 icons).

Generates 850 scientifically accurate, CC0-1.0 Editorial Flat-Scientific SVG icons
across 36 genuinely distinct geometric archetype renderers and writes:
  corpus/editorial_scientific/expansion_50k/shard_v2_04.jsonl.zst
"""
from __future__ import annotations

import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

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
)

DOMAIN_TITLE = "Hematology, Coagulation & Vascular Biology"
PREFIX = "fs_ed_hem2_"
TARGET_COUNT = 850

# ---------------------------------------------------------------------------
# Reusable vector geometry helpers (strictly clamped within [14, 14, 114, 114])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def dashed_ellipse(
    cx: float, cy: float, rx: float, ry: float, *, stroke: str, sw: float = 1.0, dash: str = "3 2"
) -> str:
    d = (
        f"M {fmt(cx - rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx + rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx - rx)} {fmt(cy)}"
    )
    return path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.25,
    head: float = 4.2,
    dash: str | None = None,
    inhib: bool = False,
) -> List[str]:
    """Return clean shaft + arrowhead (or T-bar inhibition head) elements."""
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
                x2 - nx * head * 0.9,
                y2 - ny * head * 0.9,
                x2 + nx * head * 0.9,
                y2 + ny * head * 0.9,
                stroke=stroke,
                sw=sw + 0.15,
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (bx + nx * head * 0.58, by + ny * head * 0.58)
        p2 = (bx - nx * head * 0.58, by - ny * head * 0.58)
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
    """Smooth closed organic contour using quadratic midpoint Bezier smoothing."""
    pts: List[Tuple[float, float]] = []
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase)
        lx = rx * mod * math.cos(th)
        ly = ry * mod * math.sin(th)
        px = clamp(cx + lx * cr - ly * sr)
        py = clamp(cy + lx * sr + ly * cr)
        pts.append((px, py))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % n][0]), 0.5 * (pts[i][1] + pts[(i + 1) % n][1]))
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def spiky_contour(
    cx: float,
    cy: float,
    r_inner: float,
    r_outer: float,
    n_spikes: int,
    *,
    irregular: float = 0.0,
    phase: float = 0.0,
) -> str:
    """Spiky / crenated / acanthocytic contour."""
    pts: List[Tuple[float, float]] = []
    for i in range(n_spikes * 2):
        th = math.pi * i / n_spikes + phase
        is_tip = (i % 2 == 0)
        r = r_outer if is_tip else r_inner
        if irregular > 0.0 and is_tip:
            r *= 1.0 + irregular * math.sin(2.7 * i + phase)
        pts.append((clamp(cx + r * math.cos(th)), clamp(cy + r * math.sin(th))))
    d = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    ) + " Z"
    return d


def mini_rbc(
    cx: float, cy: float, rx: float, ry: float, p: Dict[str, str], rot: float = 0.0
) -> List[str]:
    tf = f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})" if abs(rot) > 0.1 else None
    return [
        ellipse(cx, cy, rx, ry, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour", transform=tf),
        ellipse(cx, cy, rx * 0.45, ry * 0.42, fill=p["tint"], stroke=p["shade"], sw=0.9, role="detail", transform=tf),
    ]


def antibody_y(
    cx: float, cy: float, scale: float, rot_deg: float, p: Dict[str, str]
) -> str:
    """Compact Y-shaped IgG monomer as a single path."""
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xform(x: float, y: float) -> Tuple[float, float]:
        return (clamp(cx + (x * ca - y * sa) * scale), clamp(cy + (x * sa + y * ca) * scale))

    p0 = xform(0, 8)
    p1 = xform(0, 0)
    p2 = xform(-6, -7)
    p3 = xform(6, -7)
    d = (
        f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(p1[0])} {fmt(p1[1])} "
        f"L {fmt(p2[0])} {fmt(p2[1])} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p3[0])} {fmt(p3[1])}"
    )
    return path(d, fill="none", stroke=p["stroke"], sw=1.35, role="contour")


def granule_cluster(
    cx: float, cy: float, spread: float, n: int, r: float, fill: str, stroke: str, seed: int
) -> List[str]:
    """Deterministic non-overlapping granule dots inside a cell."""
    els: List[str] = []
    for i in range(n):
        ang = (i * 2.39996 + seed * 0.73) % (2.0 * math.pi)
        dist = spread * math.sqrt((i + 0.5) / max(n, 1))
        gx = clamp(cx + dist * math.cos(ang))
        gy = clamp(cy + dist * math.sin(ang))
        els.append(circle(gx, gy, r, fill=fill, stroke=stroke, sw=0.9, role="detail"))
    return els


# ===========================================================================
# 36 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 1. Hematopoietic Stem & Progenitor Hierarchy --------------------------
def arch_hsc_hierarchy(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "tree")
    tiers = sp.get("tiers", 3)
    branch = sp.get("branch", 2)
    highlight = sp.get("highlight", 0)
    loop = sp.get("self_renew", False)
    seed = sp.get("seed", 1)

    if mode == "tree":
        # Tiered lineage tree: root stem cell at top -> progenitors -> committed nodes
        root_y = 28.0 if not loop else 32.0
        els.append(circle(64, root_y, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, root_y, 5.2, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        if loop:
            els.append(
                path(
                    f"M 55 {fmt(root_y - 6)} C 44 {fmt(root_y - 16)} 84 {fmt(root_y - 16)} 73 {fmt(root_y - 6)}",
                    fill="none", stroke=sec["stroke"], sw=1.2, role="detail",
                )
            )
            els.append(path(f"M 70 {fmt(root_y - 9)} L 73 {fmt(root_y - 6)} L 76 {fmt(root_y - 10)}", fill="none", stroke=sec["stroke"], sw=1.1, role="detail"))

        y2 = 62.0 if tiers >= 3 else 82.0
        xs2 = [38.0, 90.0] if branch == 2 else [30.0, 64.0, 98.0]
        for idx, x2 in enumerate(xs2):
            els.extend(arrow_seg(64, root_y + 11, x2, y2 - 9, p["shade"], sw=1.15, head=3.5))
            c_pal = sec if (idx == highlight % len(xs2)) else p
            els.append(circle(x2, y2, 8.2, fill=c_pal["tint"], stroke=c_pal["stroke"], sw=1.35, role="contour"))
            els.append(circle(x2, y2, 3.8, fill=c_pal["base"], stroke=c_pal["shade"], sw=0.95, role="detail"))

        if tiers >= 3:
            y3 = 97.0
            xs3 = [24.0, 50.0, 78.0, 104.0] if branch == 2 else [24.0, 44.0, 64.0, 84.0, 104.0]
            for j, x3 in enumerate(xs3):
                parent_x = xs2[min(len(xs2) - 1, int(j * len(xs2) / len(xs3)))]
                els.extend(arrow_seg(parent_x, y2 + 8.5, x3, y3 - 7.5, p["shade"], sw=1.05, head=3.0))
                is_hi = (j == highlight % len(xs3))
                cp = sec if is_hi else p
                els.append(circle(x3, y3, 6.4, fill=cp["base"] if is_hi else cp["tint"], stroke=cp["stroke"], sw=1.25, role="contour"))
                els.append(circle(x3, y3, 2.5, fill=WHITE_LUMEN if is_hi else cp["shade"], stroke="none"))
    elif mode == "asymmetric":
        # Asymmetric HSC division with polarity crescent & mitotic spindle
        tilt = (seed % 5 - 2) * 6.0
        els.append(ellipse(46, 64 + tilt * 0.4, 21, 23, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(83, 64 - tilt * 0.4, 17, 19, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        # Polarity crescent on stem daughter
        els.append(path(f"M 34 {fmt(46 + tilt * 0.4)} A 20 22 0 0 0 34 {fmt(82 + tilt * 0.4)}", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        # Nuclei & spindle
        els.append(circle(48, 64 + tilt * 0.4, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(82, 64 - tilt * 0.4, 7.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(56, 64 + tilt * 0.2, 74, 64 - tilt * 0.2, stroke=p["shade"], sw=1.1, role="detail", dash="2.5 2"))
        els.append(line(56, 56 + tilt * 0.2, 74, 58 - tilt * 0.2, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(line(56, 72 + tilt * 0.2, 74, 70 - tilt * 0.2, stroke=p["shade"], sw=0.95, role="detail"))
        els.extend(arrow_seg(46, 36, 46, 22, p["stroke"], sw=1.2, head=3.8))
        els.extend(arrow_seg(83, 88, 83, 104, sec["stroke"], sw=1.2, head=3.8))
    else:
        # Radial / clonal competition / mobilization hub
        els.append(circle(64, 64, 16, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 8.5, fill=p["base"], stroke=p["shade"], sw=1.1, role="detail"))
        n_sat = 4 + (seed % 4)
        for i in range(n_sat):
            ang = math.radians(-90 + i * (360.0 / n_sat) + (seed * 13) % 30)
            sx = 64 + 34 * math.cos(ang)
            sy = 64 + 34 * math.sin(ang)
            els.extend(arrow_seg(64 + 17 * math.cos(ang), 64 + 17 * math.sin(ang), 64 + 25 * math.cos(ang), 64 + 25 * math.sin(ang), p["shade"], sw=1.1, head=3.2))
            cp = sec if (i == highlight % n_sat) else p
            els.append(circle(sx, sy, 7.2, fill=cp["tint"], stroke=cp["stroke"], sw=1.3, role="contour"))
            els.append(circle(sx, sy, 3.0, fill=cp["base"], stroke="none"))
    return els


# --- 2. Bone Marrow Endosteal & Perivascular Niche -------------------------
def arch_marrow_niche(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    niche = sp.get("niche", "endosteal")
    seed = sp.get("seed", 1)
    # Bone trabecula along left or bottom
    if niche == "endosteal":
        els.append(path("M 18 20 L 38 20 Q 44 44 36 64 Q 44 86 38 108 L 18 108 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        # Osteoblast lining cells
        for y in (28, 48, 68, 88):
            els.append(rect(38, y, 9, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(42.5, y + 7, 2.2, fill=p["shade"], stroke="none"))
        # Quiescent HSC docked to osteoblasts
        hy = 56 + (seed % 3 - 1) * 10
        els.append(circle(64, hy, 12.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, hy, 6.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Sinusoid on right
        els.append(path("M 92 20 Q 86 64 92 108 L 110 108 Q 104 64 110 20 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(78, hy, 92, hy, sec["stroke"], sw=1.15, head=3.5, dash="3 2" if seed % 2 else None))
        els.extend(mini_rbc(100, 42 + (seed % 3) * 14, 5.5, 3.2, PALETTES["terracotta"], 75))
    elif niche == "sinusoidal":
        # Horizontal sinusoidal vessel across middle with LepR+ perivascular cells & HSC
        els.append(path("M 18 46 Q 64 40 110 46 L 110 82 Q 64 88 18 82 Z", fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.4, role="contour"))
        # Endothelial gaps / fenestrae
        for x in (34, 64, 92):
            els.append(line(x - 6, 44, x + 6, 44, stroke=WHITE_LUMEN, sw=1.5, role="detail"))
        # Perivascular CAR / LepR+ stromal cells above & below
        els.append(path("M 26 30 Q 44 22 60 34 Q 44 40 26 30 Z", fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 68 96 Q 86 106 102 92 Q 84 86 68 96 Z", fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # HSC migrating or anchored
        hx = 56 + (seed % 3 - 1) * 12
        els.append(circle(hx, 30, 10.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(hx, 30, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(hx, 41, hx + 6, 56, sec["stroke"], sw=1.2, head=3.6))
        els.extend(mini_rbc(38, 64, 7, 4, PALETTES["terracotta"], -10))
        els.extend(mini_rbc(86, 65, 7, 4, PALETTES["terracotta"], 12))
    else:
        # Fibrotic / adipocytic / trabecular marrow cross-section
        els.append(rect(18, 20, 92, 88, rx=10, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        # Adipocytes (large white vacuoles) or reticulin fibers
        if seed % 2 == 0:
            for ax, ay, ar in ((38, 42, 12), (86, 44, 11), (42, 84, 11), (84, 82, 12)):
                els.append(circle(ax, ay, ar, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        else:
            for k in range(5):
                y = 30 + k * 16
                els.append(path(f"M 24 {fmt(y)} Q 64 {fmt(y + (8 if k % 2 else -8))} 104 {fmt(y)}", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(circle(64, 64, 14, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(granule_cluster(64, 64, 11, 4, 2.0, p["base"], p["stroke"], seed))
    return els


# --- 3. Erythropoiesis Stages & Enucleation --------------------------------
def arch_erythropoiesis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "enucleation")
    nuc_r = sp.get("nuc_r", 14.0)
    cell_r = sp.get("cell_r", 28.0)
    ecc = sp.get("ecc", 0.0)
    seed = sp.get("seed", 1)

    if stage == "enucleation":
        # Orthochromatic erythroblast extruding pyrenocyte nucleus
        els.append(path("M 26 64 C 26 42 52 38 66 52 C 74 44 96 46 98 64 C 96 82 74 84 66 76 C 52 90 26 86 26 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Contractile actin ring at constriction
        els.append(line(66, 48, 66, 80, stroke=sec["stroke"], sw=1.35, role="detail", dash="2.5 2"))
        # Condensed pyrenocyte nucleus exiting right
        els.append(circle(84, 64, 10.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(82, 62, 4.0, fill=sec["shade"], stroke="none"))
        # Nascent reticulocyte cytoplasmic reticulum left
        els.append(path("M 36 58 Q 45 52 52 62 Q 44 72 38 66", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.extend(arrow_seg(74, 34, 96, 34, sec["stroke"], sw=1.2, head=3.8))
    elif stage == "island":
        # Erythroblastic island: central nurse macrophage surrounded by maturing erythroblasts
        els.append(path(closed_blob(64, 64, 16, 15, n=10, wobble=0.14, phase=seed * 0.5), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 64, 8, 6, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        n_eb = 5 + (seed % 3)
        for i in range(n_eb):
            ang = math.radians(i * 360.0 / n_eb + seed * 15)
            ex = 64 + 31 * math.cos(ang)
            ey = 64 + 31 * math.sin(ang)
            els.append(line(64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang), ex, ey, stroke=sec["shade"], sw=1.0, role="detail"))
            els.append(circle(ex, ey, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(ex, ey, 4.5 - (i % 3) * 0.9, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif stage == "reticulocyte":
        # Reticulocyte with RNA polyribosome mesh
        els.append(circle(64, 64, 28, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 22, fill=p["base"], stroke="none"))
        els.append(circle(64, 64, 13, fill=p["tint"], stroke="none"))
        # Reticular RNA strands
        for k in range(4 + (seed % 3)):
            ang = math.radians(k * 52 + seed * 19)
            x1, y1 = 64 + 16 * math.cos(ang), 64 + 16 * math.sin(ang)
            x2, y2 = 64 + 14 * math.cos(ang + 1.4), 64 + 14 * math.sin(ang + 1.4)
            els.append(path(f"M {fmt(x1)} {fmt(y1)} Q 64 64 {fmt(x2)} {fmt(y2)}", fill="none", stroke=sec["stroke"], sw=1.15, role="detail"))
        els.extend(granule_cluster(64, 64, 14, 5, 1.8, sec["base"], sec["stroke"], seed))
    else:
        # Maturation cell (proerythroblast -> basophilic -> polychromatophilic -> orthochromatic -> sideroblast)
        els.append(circle(64, 64, cell_r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        nx = 64 + ecc
        els.append(circle(nx, 64, nuc_r, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        # Chromatin clumping pattern
        n_clumps = max(4, sp.get("clumps", 5))
        for i in range(n_clumps):
            ang = math.radians(i * 360.0 / n_clumps + seed * 23)
            cx = nx + nuc_r * 0.52 * math.cos(ang)
            cy = 64 + nuc_r * 0.52 * math.sin(ang)
            els.append(circle(cx, cy, max(1.6, nuc_r * 0.19), fill=sec["shade"], stroke="none"))
        els.append(circle(nx, 64, nuc_r * 0.25, fill=sec["tint"], stroke="none"))
        if sp.get("iron_ring", False):
            # Ringed sideroblast perinuclear Prussian-blue iron granules
            for i in range(9):
                ang = math.radians(i * 40 + 10)
                ix = nx + (nuc_r + 3.8) * math.cos(ang)
                iy = 64 + (nuc_r + 3.8) * math.sin(ang)
                els.append(circle(ix, iy, 1.9, fill=PALETTES["slate_blue"]["base"], stroke=PALETTES["slate_blue"]["stroke"], sw=0.9, role="detail"))
        elif sp.get("nucleoli", 0) > 0:
            for k in range(sp["nucleoli"]):
                els.append(circle(nx - 3 + k * 6, 62 + k * 3, 2.5, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=0.9, role="detail"))
    return els


# --- 4. Clonal Hematopoiesis, Translocations & Genetics (USES bdna_helix) --
def arch_clonal_heme_dna(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "translocation")
    seed = sp.get("seed", 1)

    if mode == "translocation":
        # Reciprocal chromosomal translocation: two B-DNA helices fused at a chimeric breakpoint
        els.extend(bdna_helix(24, 24, 62, 62, amp=8.5, turns=1.6, p=p, phase0_deg=seed * 25, n_rungs=7, sw=1.4))
        els.extend(bdna_helix(66, 66, 104, 104, amp=8.5, turns=1.6, p=sec, phase0_deg=seed * 25 + 40, n_rungs=7, sw=1.4))
        # Chimeric fusion junction badge
        els.append(circle(64, 64, 9.5, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64, 57), (71, 64), (64, 71), (57, 64)], fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Breakpoint flanking arrows
        els.extend(arrow_seg(86, 28, 72, 50, sec["stroke"], sw=1.15, head=3.5))
        els.extend(arrow_seg(42, 100, 56, 78, p["stroke"], sw=1.15, head=3.5))
    elif mode == "point_mutation":
        # Vertical B-DNA helix with highlighted point mutation / CHIP clonal expansion node
        els.extend(bdna_helix(42, 20, 42, 108, amp=11.5, turns=2.3, p=p, phase0_deg=seed * 30, n_rungs=10, sw=1.45))
        my = 42 + (seed % 4) * 12
        els.append(circle(42, my, 7.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(42, my, 3.2, fill=sec["base"], stroke="none"))
        # Clonal expansion wedge to right
        els.extend(arrow_seg(54, my, 74, my, sec["stroke"], sw=1.2, head=3.6))
        els.append(circle(90, my, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(90, my, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(96, clamp(my - 19, 24, 104), 6.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(circle(96, clamp(my + 19, 24, 104), 6.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    elif mode == "inversion":
        # Horizontal B-DNA with inverted segment loop (e.g. inv(16) or F8 intron 22)
        els.extend(bdna_helix(20, 74, 108, 74, amp=10.5, turns=2.4, p=p, phase0_deg=seed * 20, n_rungs=10, sw=1.4))
        # Inversion loop arc above
        els.append(path("M 42 58 C 42 26 86 26 86 58", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(54, 34, 74, 34, sec["stroke"], sw=1.2, head=3.8))
        els.append(circle(42, 60, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(86, 60, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    else:
        # Deletion / ITD tandem duplication on tilted B-DNA
        els.extend(bdna_helix(22, 92, 106, 36, amp=10.0, turns=2.2, p=p, phase0_deg=seed * 35, n_rungs=9, sw=1.4))
        if sp.get("itd", False):
            # Tandem duplication brackets
            els.append(rect(48, 42, 18, 12, rx=4, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(rect(68, 30, 18, 12, rx=4, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
            els.extend(arrow_seg(57, 40, 72, 30, sec["stroke"], sw=1.1, head=3.2))
        else:
            # Deletion gap excised upward
            els.append(circle(64, 64, 11, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(line(57, 57, 71, 71, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(line(71, 57, 57, 71, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.extend(arrow_seg(64, 51, 64, 28, sec["stroke"], sw=1.2, head=3.6, dash="3 2"))
    return els


# --- 5. Normal & Physiologic RBC Geometry ----------------------------------
def arch_rbc_biconcave(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = sp.get("view", "disc")
    seed = sp.get("seed", 1)

    if view == "disc":
        # Classic biconcave disc top-down with central pallor & optional gas/ion overlay
        r = sp.get("r", 34.0)
        els.append(circle(64, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, r * 0.72, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 64, r * 0.42, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))
        if sp.get("gas", False):
            for i in range(4):
                ang = math.radians(45 + i * 90 + seed * 12)
                gx, gy = 64 + (r + 8) * math.cos(ang), 64 + (r + 8) * math.sin(ang)
                els.append(circle(gx, gy, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
                els.append(circle(gx + 3.2, gy - 1.5, 3.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.9, role="detail"))
        else:
            # Subtle inner biconcave contour arcs
            els.append(path(f"M {fmt(64 - r * 0.56)} 64 A {fmt(r * 0.56)} {fmt(r * 0.56)} 0 0 1 {fmt(64 + r * 0.56)} 64", fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
            els.append(path(f"M {fmt(64 - r * 0.56)} 64 A {fmt(r * 0.56)} {fmt(r * 0.56)} 0 0 0 {fmt(64 + r * 0.56)} 64", fill="none", stroke=p["tint"], sw=0.95, role="detail"))
            els.append(circle(64, 64, r * 0.16, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
            els.append(circle(64 + r * 0.52, 64 - r * 0.35, 2.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.9, role="detail"))
    elif view == "cross_section":
        # Dumbbell biconcave sagittal cross-section
        tilt = (seed % 5 - 2) * 8.0
        tf = f"rotate({fmt(tilt)} 64 64)" if abs(tilt) > 0.1 else None
        d = "M 22 64 C 22 44 42 42 52 52 C 58 56 70 56 76 52 C 86 42 106 44 106 64 C 106 84 86 86 76 76 C 70 72 58 72 52 76 C 42 86 22 84 22 64 Z"
        els.append(path(d, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 30 64 C 30 52 44 52 54 58 C 60 61 68 61 74 58 C 84 52 98 52 98 64 C 98 76 84 76 74 70 C 68 67 60 67 54 70 C 44 76 30 76 30 64 Z", fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Dimension / flux arrows
        els.extend(arrow_seg(64, 24, 64, 46, sec["stroke"], sw=1.15, head=3.5))
        els.extend(arrow_seg(64, 104, 64, 82, sec["stroke"], sw=1.15, head=3.5))
        els.append(circle(38, 64, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(circle(90, 64, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    elif view == "parachute":
        # Capillary parachute deformation of RBC inside narrow capillary wall
        els.append(line(18, 36, 110, 36, stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(line(18, 92, 110, 92, stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(path("M 34 46 C 58 38 86 46 92 64 C 86 82 58 90 34 82 C 48 74 52 54 34 46 Z", fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 48 54 C 62 50 78 54 82 64 C 78 74 62 78 48 74 C 56 68 56 60 48 54 Z", fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        els.extend(arrow_seg(22, 64, 40, 64, sec["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(94, 64, 108, 64, sec["stroke"], sw=1.2, head=3.5))
    else:
        # Spectrin-ankyrin hexagonal cytoskeleton lattice inside RBC membrane
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        pts = regular_polygon_pts(64, 64, 22, 6, rot_deg=seed * 15)
        els.append(polygon(pts, fill="none", stroke=sec["stroke"], sw=1.2, role="detail"))
        for px, py in pts:
            els.append(line(64, 64, px, py, stroke=p["shade"], sw=1.0, role="detail", dash="2 2"))
            els.append(circle(px, py, 3.4, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(circle(64, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    return els


# --- 6. RBC Pathology Morphologies (Poikilocytes) --------------------------
def arch_rbc_poikilocyte(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    shape = sp.get("shape", "sickle")
    seed = sp.get("seed", 1)

    if shape == "sickle":
        # Crescentic drepanocyte with optional HbS polymer fibers
        d = "M 28 84 C 24 44 64 20 98 36 C 72 40 54 64 68 94 C 50 98 32 94 28 84 Z"
        els.append(path(d, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 38 76 C 38 50 62 34 86 38", fill="none", stroke=p["tint"], sw=1.15, role="detail"))
        els.append(path("M 42 82 C 42 58 64 42 82 44", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        if sp.get("fibers", False):
            for k in range(3):
                els.append(line(40 + k * 6, 74 - k * 8, 66 + k * 6, 44 - k * 2, stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(mini_rbc(92, 82, 10, 6, sec, -20))
        els.append(circle(46, 56, 2.0, fill=p["tint"], stroke="none"))
        els.append(circle(58, 42, 1.8, fill=p["tint"], stroke="none"))
    elif shape == "target":
        # Codocyte (bull's-eye target cell)
        els.append(circle(64, 64, 34, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, 23, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
        els.append(circle(64, 64, 13, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 64, 4.5, fill=p["shade"], stroke="none"))
        els.append(circle(64, 64, 29, fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        els.append(dashed_ellipse(64, 64, 18, 18, stroke=sec["shade"], sw=0.9, dash="3 2"))
        els.append(circle(64, 64, 2.0, fill=p["tint"], stroke="none"))
    elif shape == "spherocyte":
        # Dense hyperchromic microspherocyte (no central pallor)
        r = sp.get("r", 25.0)
        els.append(circle(64, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, r * 0.78, fill=p["shade"], stroke="none"))
        els.append(circle(60, 58, r * 0.55, fill=p["base"], stroke="none"))
        # Reference normal RBC outline dashed for size comparison
        els.append(dashed_ellipse(64, 64, 36, 36, stroke=sec["shade"], sw=1.0, dash="3 3"))
        els.extend(arrow_seg(64, 22, 64, 64 - r - 3, sec["stroke"], sw=1.0, head=3.0))
        els.extend(arrow_seg(64, 106, 64, 64 + r + 3, sec["stroke"], sw=1.0, head=3.0))
    elif shape == "schistocyte":
        # Helmet / triangular fragmented RBC + fibrin strand slicing
        els.append(path("M 26 76 L 56 26 L 96 64 Q 72 60 66 86 Z", fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 42 66 L 56 42 L 76 60", fill="none", stroke=p["tint"], sw=1.1, role="detail"))
        # Smaller triangular fragment
        els.append(polygon([(78, 80), (102, 74), (92, 100)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Fibrin shearing strand
        els.append(line(20, 96, 106, 26, stroke=sec["stroke"], sw=1.2, role="detail", dash="4 2"))
        els.append(circle(64, 60, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        els.append(circle(88, 86, 2.2, fill=p["base"], stroke="none"))
        els.append(circle(36, 84, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif shape == "acanthocyte":
        # Irregular thorny spur cell
        els.append(path(spiky_contour(64, 64, 22, 36, 9, irregular=0.22, phase=seed * 0.4), fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 14, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(64, 64, 6, fill=p["tint"], stroke="none"))
        els.extend(granule_cluster(64, 64, 18, 4, 1.8, sec["tint"], sec["stroke"], seed))
    elif shape == "echinocyte":
        # Regular scalloped burr cell (uniform short spicules)
        els.append(path(spiky_contour(64, 64, 26, 33, 16, irregular=0.0, phase=seed * 0.2), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 16, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 8, fill=WHITE_LUMEN, stroke="none"))
        els.append(dashed_ellipse(64, 64, 22, 22, stroke=p["shade"], sw=0.9, dash="2 2"))
        els.extend(granule_cluster(64, 64, 21, 3, 1.5, p["shade"], p["stroke"], seed))
    elif shape == "stomatocyte":
        # Slit-like mouth central pallor
        els.append(circle(64, 64, 33, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(64, 64, 18, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", transform=f"rotate({fmt((seed % 5 - 2) * 14)} 64 64)"))
        els.append(line(50, 64, 78, 64, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 27, fill="none", stroke=p["tint"], sw=1.1, role="detail"))
        els.append(dashed_ellipse(64, 64, 22, 22, stroke=p["shade"], sw=0.9, dash="3 2"))
        els.append(circle(46, 50, 2.0, fill=p["tint"], stroke="none"))
        els.append(circle(82, 78, 2.0, fill=p["tint"], stroke="none"))
    elif shape == "dacrocyte":
        # Teardrop cell (myelofibrosis / marrow infiltration)
        els.append(path("M 64 22 C 74 44 94 56 94 74 C 94 92 80 104 64 104 C 48 104 34 92 34 74 C 34 56 54 44 64 22 Z", fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 76, 13, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 76, 6, fill=WHITE_LUMEN, stroke="none"))
        els.extend(arrow_seg(64, 18, 64, 34, sec["stroke"], sw=1.05, head=3.0))
        els.append(circle(64, 52, 2.4, fill=p["tint"], stroke="none"))
        els.append(dashed_ellipse(64, 76, 20, 20, stroke=p["shade"], sw=0.9, dash="3 2"))
    elif shape == "bite":
        # Bite cell (degmacyte) / blister cell (eccentrocyte)
        els.append(path("M 92 48 A 33 33 0 1 0 92 80 C 78 76 74 52 92 48 Z", fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(58, 64, 13, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Excised Heinz body fragment nearby
        els.append(circle(96, 64, 6.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(76, 64, 88, 64, sec["stroke"], sw=1.1, head=3.2))
        els.append(circle(58, 64, 5.5, fill=WHITE_LUMEN, stroke="none"))
        els.append(circle(96, 64, 2.4, fill=sec["tint"], stroke="none"))
    else:
        # Elliptocyte / ovalocyte / pencil cell / knizocyte
        rx = sp.get("rx", 38.0)
        ry = sp.get("ry", 18.0)
        rot = (seed % 5 - 2) * 15.0
        tf = f"rotate({fmt(rot)} 64 64)"
        els.append(ellipse(64, 64, rx, ry, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour", transform=tf))
        els.append(ellipse(64, 64, rx * 0.62, ry * 0.48, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail", transform=tf))
        els.append(ellipse(64, 64, rx * 0.34, ry * 0.24, fill=WHITE_LUMEN, stroke="none", transform=tf))
        els.extend(mini_rbc(30, 96, 9, 5, sec, 20))
        els.extend(mini_rbc(96, 32, 8, 4.5, sec, -15))
    return els


# --- 7. RBC Inclusions & Rouleaux ------------------------------------------
def arch_rbc_inclusions(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = sp.get("kind", "howell_jolly")
    seed = sp.get("seed", 1)

    if kind == "rouleaux":
        # Coin-stack of overlapping RBCs (strictly within [16..112])
        n_stack = sp.get("n_stack", 5)
        for i in range(n_stack):
            x = 38 + i * 13.0
            y = 72 - i * 4.5
            els.append(ellipse(x, y, 10, 19, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour", transform=f"rotate(-12 {fmt(x)} {fmt(y)})"))
            els.append(ellipse(x + 1.5, y, 4.5, 9.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail", transform=f"rotate(-12 {fmt(x + 1.5)} {fmt(y)})"))
        if sp.get("branch", False):
            els.extend(mini_rbc(44, 34, 12, 7, sec, 25))
    elif kind == "agglutination":
        # Irregular grape-like autoagglutinated RBC clump
        coords = [(46, 48), (74, 44), (60, 66), (84, 70), (42, 76), (66, 88)]
        for i, (cx, cy) in enumerate(coords):
            els.append(circle(cx, cy, 14, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, cy, 6.2, fill=p["tint"], stroke="none"))
        els.append(antibody_y(64, 54, 1.0, 20, sec))
    elif kind == "cabot":
        # Figure-8 mitotic Cabot ring inside RBC
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 46 52 C 46 38 64 42 64 64 C 64 86 82 90 82 76 C 82 62 64 64 64 64 C 64 64 46 66 46 52 Z", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(granule_cluster(64, 64, 24, 5, 1.6, sec["base"], sec["stroke"], seed))
    elif kind == "crystal":
        # HbC hexagonal crystal or HbSC glove crystal inside RBC
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 27, fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        if seed % 2 == 0:
            els.append(polygon(regular_polygon_pts(64, 64, 19, 6, rot_deg=15), fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(line(52, 56, 76, 72, stroke=sec["tint"], sw=1.0, role="detail"))
            els.append(line(76, 56, 52, 72, stroke=sec["tint"], sw=1.0, role="detail"))
        else:
            els.append(path("M 44 76 L 52 44 L 64 56 L 74 40 L 84 76 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(line(54, 68, 74, 68, stroke=sec["tint"], sw=1.0, role="detail"))
            els.append(circle(64, 62, 2.5, fill=WHITE_LUMEN, stroke="none"))
        els.append(circle(38, 64, 2.0, fill=p["base"], stroke="none"))
        els.append(circle(90, 64, 2.0, fill=p["base"], stroke="none"))
    else:
        # Single RBC with Howell-Jolly, Heinz bodies, basophilic stippling, Pappenheimer, or malaria ring
        els.append(circle(64, 64, 34, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, 22, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        els.append(circle(64, 64, 11, fill=WHITE_LUMEN, stroke="none"))
        if kind == "howell_jolly":
            els.append(circle(78, 52, 6.2, fill=sec["stroke"], stroke=sec["stroke"], sw=1.1, role="contour"))
            els.append(circle(76, 50, 2.2, fill=sec["base"], stroke="none"))
            els.append(dashed_ellipse(64, 64, 28, 28, stroke=p["shade"], sw=0.9, dash="3 2"))
            els.append(circle(50, 76, 2.0, fill=p["shade"], stroke="none"))
        elif kind == "heinz":
            # Membrane-attached denatured globin bite-like Heinz protrusions
            for ang_d in (25, 110, 220, 315):
                ang = math.radians(ang_d + seed * 10)
                hx, hy = 64 + 30 * math.cos(ang), 64 + 30 * math.sin(ang)
                els.append(circle(hx, hy, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        elif kind == "stippling":
            n_dots = sp.get("n_dots", 14)
            r_dot = sp.get("r_dot", 2.0)
            els.extend(granule_cluster(64, 64, 25, n_dots, r_dot, sec["base"], sec["stroke"], seed))
        elif kind == "malaria":
            # Signet-ring trophozoite
            els.append(circle(58, 58, 9.5, fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
            els.append(circle(65, 51, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.append(circle(74, 72, 6.5, fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
            els.append(circle(79, 68, 2.4, fill=sec["base"], stroke="none"))
        else:
            # Maltese cross tetrad or Pappenheimer cluster
            for ang_d in (0, 90, 180, 270):
                ang = math.radians(ang_d + 45)
                els.append(ellipse(64 + 9 * math.cos(ang), 64 + 9 * math.sin(ang), 7.5, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail", transform=f"rotate({fmt(ang_d + 45)} {fmt(64 + 9 * math.cos(ang))} {fmt(64 + 9 * math.sin(ang))})"))
    return els


# --- 8. Hemoglobin O2 Dissociation Sigmoid & Tetramer ----------------------
def arch_hemoglobin_curve(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "sigmoid")
    seed = sp.get("seed", 1)

    if mode == "tetramer":
        # alpha2-beta2 Hemoglobin tetramer with 4 porphyrin heme discs
        subunits = [(46, 46, p), (82, 46, sec), (46, 82, sec), (82, 82, p)]
        for cx, cy, pal in subunits:
            els.append(circle(cx, cy, 17, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
            # Heme porphyrin square + Fe2+ center
            els.append(polygon(regular_polygon_pts(cx, cy, 8.2, 4, rot_deg=45), fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
            els.append(circle(cx, cy, 2.8, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail"))
        # Central 2,3-BPG cavity
        els.append(circle(64, 64, 6.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="contour"))
    else:
        # Axes [22..106] x [24..102]
        els.append(line(24, 24, 24, 102, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(24, 102, 106, 102, stroke=p["stroke"], sw=1.45, role="contour"))
        # 50% saturation reference dashed line
        els.append(line(24, 63, 102, 63, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))

        def hill_curve(p50: float, hill_n: float, ceiling: float = 1.0) -> str:
            pts: List[Tuple[float, float]] = []
            for i in range(21):
                po2 = i * 5.0  # 0..100 mmHg
                sat = ceiling * (po2 ** hill_n) / (po2 ** hill_n + p50 ** hill_n + 1e-6)
                x = 24.0 + (po2 / 100.0) * 80.0
                y = 102.0 - sat * 74.0
                pts.append((x, y))
            return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])

        # Reference normal HbA curve (P50=27, n=2.7)
        els.append(path(hill_curve(27.0, 2.7, 1.0), fill="none", stroke=p["base"], sw=1.35, role="detail", dash="3 2"))
        # Shifted / target curve
        p50 = sp.get("p50", 38.0)
        hill_n = sp.get("hill_n", 2.7)
        ceil = sp.get("ceiling", 1.0)
        els.append(path(hill_curve(p50, hill_n, ceil), fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        # Mark P50 point
        p50_x = clamp(24.0 + (p50 / 100.0) * 80.0, 26, 104)
        p50_y = 102.0 - 0.5 * ceil * 74.0
        els.append(circle(p50_x, p50_y, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.append(line(p50_x, p50_y + 4, p50_x, 102, stroke=sec["shade"], sw=0.95, role="detail", dash="2 2"))
        # Shift direction arrow
        if p50 > 28.0:
            els.extend(arrow_seg(48, 52, 66, 52, sec["stroke"], sw=1.2, head=3.6))
        elif p50 < 25.0:
            els.extend(arrow_seg(58, 52, 38, 52, sec["stroke"], sw=1.2, head=3.6))
        else:
            els.extend(arrow_seg(64, 34, 64, 48, sec["stroke"], sw=1.1, head=3.4))
    return els


# --- 9. Blood Typing, Antigens & Agglutination -----------------------------
def arch_blood_typing(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "antigen_rbc")
    seed = sp.get("seed", 1)

    if mode == "antigen_rbc":
        # RBC studded with specific blood group antigen shapes (A=triangle, B=circle, Rh=diamond)
        els.append(circle(64, 64, 26, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 13, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        ag = sp.get("antigen", "A")
        n_ag = 6 + (seed % 3)
        for i in range(n_ag):
            ang = math.radians(i * 360.0 / n_ag + seed * 10)
            bx, by = 64 + 26 * math.cos(ang), 64 + 26 * math.sin(ang)
            tx, ty = 64 + 35 * math.cos(ang), 64 + 35 * math.sin(ang)
            els.append(line(bx, by, tx, ty, stroke=sec["stroke"], sw=1.15, role="detail"))
            if ag == "A" or (ag == "AB" and i % 2 == 0):
                els.append(polygon(regular_polygon_pts(tx, ty, 4.2, 3, rot_deg=math.degrees(ang)), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="contour"))
            elif ag == "B" or (ag == "AB" and i % 2 == 1):
                els.append(circle(tx, ty, 3.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="contour"))
            elif ag == "Rh":
                els.append(polygon(regular_polygon_pts(tx, ty, 4.2, 4, rot_deg=45), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="contour"))
            else:
                # Type O H-antigen short stub
                els.append(rect(tx - 2.5, ty - 2.5, 5, 5, rx=1, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "igm_lattice":
        # Pentameric IgM star cross-linking 3 RBCs
        els.append(circle(64, 64, 6.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        for i in range(5):
            ang = math.radians(-90 + i * 72 + seed * 10)
            els.append(line(64 + 6 * math.cos(ang), 64 + 6 * math.sin(ang), 64 + 19 * math.cos(ang), 64 + 19 * math.sin(ang), stroke=sec["stroke"], sw=1.25, role="contour"))
        for cx, cy in ((34, 38), (94, 38), (64, 96)):
            els.append(circle(cx, cy, 14, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(cx, cy, 6.5, fill=p["tint"], stroke="none"))
    elif mode == "coombs":
        # Direct/Indirect Coombs antiglobulin bridge between two IgG-coated RBCs
        els.append(circle(34, 64, 16, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(34, 64, 7.5, fill=p["tint"], stroke="none"))
        els.append(circle(94, 64, 16, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(94, 64, 7.5, fill=p["tint"], stroke="none"))
        els.append(antibody_y(54, 64, 1.05, -90, sec))
        els.append(antibody_y(74, 64, 1.05, 90, sec))
        # Anti-human globulin bridge vertical
        els.append(antibody_y(64, 46, 1.1, 180, PALETTES["muted_ochre"]))
        els.append(antibody_y(64, 82, 1.1, 0, PALETTES["muted_ochre"]))
    else:
        # 4-well ABO/Rh typing card
        els.append(rect(18, 28, 92, 72, rx=8, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        wells = [(36, 52), (64, 52), (92, 52), (64, 82)]
        mask = sp.get("clump_mask", [1, 0, 1, 0])
        for idx, (wx, wy) in enumerate(wells):
            els.append(circle(wx, wy, 11.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
            if mask[idx % len(mask)]:
                els.extend(granule_cluster(wx, wy, 6.5, 5, 2.0, sec["base"], sec["stroke"], seed + idx))
            else:
                els.append(circle(wx, wy, 7.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
    return els


# --- 10. Megakaryocyte & Proplatelet Budding -------------------------------
def arch_megakaryocyte(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "budding")
    lobes = sp.get("lobes", 5)
    seed = sp.get("seed", 1)

    if mode == "budding":
        # Megakaryocyte extending proplatelet shafts through sinusoidal wall
        els.append(path(closed_blob(44, 64, 24, 26, n=12, wobble=0.1, phase=seed * 0.6), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Multilobed polyploid nucleus
        for i in range(lobes):
            ang = math.radians(i * 360.0 / lobes + seed * 15)
            els.append(circle(44 + 8.5 * math.cos(ang), 64 + 8.5 * math.sin(ang), 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        # Sinusoidal wall
        els.append(line(78, 20, 78, 52, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(78, 76, 78, 108, stroke=p["stroke"], sw=1.5, role="contour"))
        # Proplatelet beaded shafts entering lumen
        for dy in (-10, 0, 10):
            els.append(path(f"M 66 {fmt(64 + dy * 0.7)} Q 82 {fmt(64 + dy)} 102 {fmt(64 + dy * 1.4)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(92, 64 + dy * 1.2, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(circle(104, 64 + dy * 1.4, 3.5, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
    elif mode == "polyploid":
        # Giant polyploid megakaryocyte with demarcation membrane system (DMS)
        els.append(path(closed_blob(64, 64, 38, 36, n=14, wobble=0.09, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # DMS internal membrane channels
        for k in range(3):
            ang = math.radians(k * 120 + seed * 20)
            els.append(path(f"M {fmt(64 + 18 * math.cos(ang))} {fmt(64 + 18 * math.sin(ang))} Q {fmt(64 + 28 * math.cos(ang + 0.5))} {fmt(64 + 28 * math.sin(ang + 0.5))} {fmt(64 + 34 * math.cos(ang + 0.9))} {fmt(64 + 34 * math.sin(ang + 0.9))}", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        # Staghorn / multilobed nucleus
        for i in range(lobes):
            ang = math.radians(i * 360.0 / lobes + seed * 17)
            r_off = 11.0 if i % 2 == 0 else 7.5
            els.append(circle(64 + r_off * math.cos(ang), 64 + r_off * math.sin(ang), 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(granule_cluster(64, 64, 26, 3, 1.8, p["base"], p["stroke"], seed))
    else:
        # Preplatelet barbell fission in circulation
        els.append(ellipse(38, 64, 14, 10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(90, 64, 14, 10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(52, 64, 76, 64, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(38, 64, 4.0, fill=sec["base"], stroke="none"))
        els.append(circle(90, 64, 4.0, fill=sec["base"], stroke="none"))
        els.extend(arrow_seg(64, 42, 64, 58, sec["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(64, 86, 64, 70, sec["stroke"], sw=1.2, head=3.5))
    return els


# --- 11. Platelet States & Activation Cascade ------------------------------
def arch_platelet_states(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = sp.get("state", "activated")
    seed = sp.get("seed", 1)

    if state == "resting":
        # Discoid resting platelet with peripheral microtubule coil & alpha/dense granules
        els.append(ellipse(64, 64, 34, 21, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(dashed_ellipse(64, 64, 29, 16, stroke=p["shade"], sw=1.05, dash="4 2"))
        els.extend(granule_cluster(64, 64, 13, 5, 2.5, p["base"], p["stroke"], seed))
        els.extend(granule_cluster(66, 62, 10, 3, 1.8, sec["stroke"], sec["stroke"], seed + 4))
    elif state == "activated":
        # Spreading dendritic/filopodial activated platelet + degranulation
        n_filo = sp.get("n_filo", 7)
        els.append(path(spiky_contour(64, 64, 17, 38, n_filo, irregular=0.14, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 11, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        # Released granules outside
        for i in range(4):
            ang = math.radians(30 + i * 90 + seed * 17)
            gx, gy = 64 + 41 * math.cos(ang), 64 + 41 * math.sin(ang)
            els.append(circle(gx, gy, 2.5, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(circle(64, 64, 5.2, fill=p["shade"], stroke="none"))
        els.append(circle(60, 60, 2.0, fill=p["tint"], stroke="none"))
    elif state == "bridge":
        # Two activated platelets linked by GPIIb/IIIa - Fibrinogen bridge
        els.append(path(spiky_contour(36, 64, 13, 21, 6, irregular=0.1, phase=0.2), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(spiky_contour(92, 64, 13, 21, 6, irregular=0.1, phase=0.7), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Fibrinogen trinodular bridge
        els.append(line(51, 64, 77, 64, stroke=sec["stroke"], sw=1.55, role="contour"))
        for fx in (54, 64, 74):
            els.append(circle(fx, 64, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(36, 64, 4.5, fill=p["base"], stroke="none"))
        els.append(circle(92, 64, 4.5, fill=p["base"], stroke="none"))
        els.append(circle(64, 54, 2.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.9, role="detail"))
    else:
        # Procoagulant ballooning / heterotypic platelet-leukocyte aggregate
        els.append(circle(52, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(84, 58, 16, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(84, 58, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # PS externalization spikes on platelet surface
        for i in range(6):
            ang = math.radians(110 + i * 30)
            els.append(circle(52 + 24 * math.cos(ang), 64 + 24 * math.sin(ang), 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    return els


# --- 12. Platelet & Endothelial Membrane Receptors (USES lipid_bilayer) ----
def arch_platelet_receptors(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    rec = sp.get("rec", "integrin")
    seed = sp.get("seed", 1)
    y_mem = sp.get("y_mem", 70.0)
    curve = sp.get("curve", 0.0)

    # Curvature-consistent lipid bilayer with receptor exclusion gap
    gap = sp.get("gap", (52.0, 76.0))
    els.extend(
        lipid_bilayer(
            18, 110, y_mem, 7.5, PALETTES["lab_graphite"],
            curve=curve, head_r=2.0, pitch_factor=1.1,
            draw_tails=True, gap_ranges=[gap], max_heads_per_leaflet=12,
        )
    )

    if rec == "integrin":
        # Heterodimeric alpha/beta integrin (bent or extended)
        bent = sp.get("bent", False)
        if bent:
            els.append(path(f"M 58 {fmt(y_mem + 16)} L 58 {fmt(y_mem - 8)} Q 52 {fmt(y_mem - 24)} 40 {fmt(y_mem - 16)}", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
            els.append(path(f"M 70 {fmt(y_mem + 16)} L 70 {fmt(y_mem - 8)} Q 64 {fmt(y_mem - 20)} 48 {fmt(y_mem - 12)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
            els.append(circle(44, y_mem - 14, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        else:
            els.append(rect(56, y_mem - 12, 5.5, 28, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(rect(66.5, y_mem - 12, 5.5, 28, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(57, y_mem - 24, 8, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(ellipse(71, y_mem - 24, 8, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            # Ligand docked in headpiece
            els.append(ellipse(64, y_mem - 40, 14, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    elif rec == "gpcr":
        # 7-transmembrane GPCR (P2Y12, P2Y1, PAR1, PAR4, TP-alpha)
        for i in range(5):
            hx = 50 + i * 7.0
            els.append(rect(hx - 2.3, y_mem - 13, 4.6, 26, rx=2.2, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Extracellular ligand / tethered peptide
        els.append(circle(64, y_mem - 27, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(64, y_mem + 16, 64, y_mem + 31, sec["stroke"], sw=1.2, head=3.5))
    elif rec == "rtk":
        # Dimeric receptor tyrosine kinase (VEGFR2, VEGFR3, Tie2)
        for side, sx in ((-1, 56), (1, 72)):
            els.append(rect(sx - 2.5, y_mem - 12, 5.0, 26, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            for k in range(2):
                els.append(circle(sx, y_mem - 20 - k * 11, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            # Intracellular kinase domain
            els.append(ellipse(sx, y_mem + 22, 6.5, 5.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        # Dimeric growth factor ligand
        els.append(ellipse(64, y_mem - 36, 11, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    else:
        # Single-pass adhesion / Ig-superfamily / channel (PECAM-1, ICAM-1, TF, Piezo1, Selectin)
        els.append(rect(60.5, y_mem - 12, 7.0, 26, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for k in range(3):
            cy = y_mem - 18 - k * 10.5
            els.append(ellipse(64, cy, 8.5 - k * 0.8, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, y_mem - 46, 5.0, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(path(f"M 56 {fmt(y_mem + 18)} Q 64 {fmt(y_mem + 28)} 72 {fmt(y_mem + 18)}", fill="none", stroke=sec["stroke"], sw=1.3, role="detail"))
    return els


# --- 13. vWF Multimers & Shear Rheology ------------------------------------
def arch_vwf_shear(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "unwound")
    seed = sp.get("seed", 1)

    if mode == "globular":
        # Compact globular vWF coiled in low shear
        els.append(path("M 42 64 C 36 40 62 32 76 48 C 92 56 84 88 60 84 C 40 88 34 68 52 56 C 68 48 78 68 62 72", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        for cx, cy in ((46, 54), (66, 46), (78, 66), (56, 78)):
            els.append(circle(cx, cy, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(20, 98, 46, 98, sec["stroke"], sw=1.1, head=3.4))
    elif mode == "unwound":
        # High-shear elongated vWF multimer string with tethered platelets & ADAMTS13 scissor
        els.append(line(18, 86, 110, 86, stroke=p["stroke"], sw=1.5, role="contour"))
        # Unwound vWF wave
        pts = [(22 + i * 10.5, 62 + (4.5 if i % 2 == 0 else -4.5)) for i in range(9)]
        els.append(polyline(pts, stroke=sec["stroke"], sw=1.5, role="contour"))
        for i in (1, 3, 5, 7):
            els.append(circle(pts[i][0], pts[i][1], 3.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # Tethered platelets
        els.append(ellipse(46, 46, 9, 6, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(82, 46, 9, 6, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Shear flow arrows at top
        els.extend(arrow_seg(22, 26, 104, 26, p["shade"], sw=1.25, head=3.8))
        if sp.get("cleave", False):
            els.append(line(64, 48, 64, 76, stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="contour", dash="2 2"))
    else:
        # Parabolic Poiseuille laminar flow profile or disturbed bifurcation vortex
        els.append(line(18, 28, 110, 28, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(18, 100, 110, 100, stroke=p["stroke"], sw=1.5, role="contour"))
        if sp.get("turbulent", False):
            els.append(path("M 24 64 C 46 64 56 42 74 48 C 90 54 84 78 66 74 C 54 70 62 56 72 60", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
            els.extend(arrow_seg(22, 44, 44, 44, p["shade"], sw=1.15, head=3.4))
            els.extend(arrow_seg(22, 84, 44, 84, p["shade"], sw=1.15, head=3.4))
        else:
            # Parabolic velocity profile
            els.append(path("M 26 28 Q 92 64 26 100", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
            for y, x2 in ((40, 56), (52, 78), (64, 88), (76, 78), (88, 56)):
                els.extend(arrow_seg(26, y, x2, y, p["shade"], sw=1.1, head=3.2))
        els.extend(mini_rbc(92, 64, 8, 4.5, PALETTES["terracotta"], 0))
    return els


# --- 14. Coagulation Extrinsic Pathway (TF-FVIIa) --------------------------
def arch_coag_extrinsic(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    inhib = sp.get("inhib", False)
    seed = sp.get("seed", 1)
    # Phospholipid / endothelial injury surface at bottom
    els.append(rect(18, 86, 92, 16, rx=5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
    # Transmembrane Tissue Factor (TF) pedestal
    els.append(rect(36, 56, 12, 34, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Bound Factor VIIa serine protease dome
    els.append(circle(56, 54, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
    els.append(circle(56, 54, 5.5, fill=sec["base"], stroke="none"))
    # Ca2+ bridge dots
    for cx in (46, 54, 62):
        els.append(circle(cx, 82, 2.4, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    # Substrate FX -> FXa conversion arrow
    els.extend(arrow_seg(70, 54, 94, 54, sec["stroke"], sw=1.35, head=3.8, inhib=inhib))
    els.append(circle(98, 54, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon(regular_polygon_pts(98, 54, 4.5, 3, rot_deg=seed * 30), fill=p["base"], stroke="none"))
    # Optional TFPI Kunitz inhibitor cap above
    if inhib:
        els.append(rect(40, 24, 34, 12, rx=6, fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(57, 36, 57, 42, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.5, inhib=True))
    else:
        els.extend(arrow_seg(56, 26, 56, 40, p["shade"], sw=1.15, head=3.4))
        els.append(circle(56, 23, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# --- 15. Coagulation Intrinsic / Contact Pathway ---------------------------
def arch_coag_intrinsic(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    steps = sp.get("steps", 4)
    blocked_idx = sp.get("blocked", -1)
    seed = sp.get("seed", 1)
    # Negatively charged contact surface bar at top (polyphosphate / DNA / collagen)
    els.append(rect(22, 20, 84, 10, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    for x in (32, 48, 64, 80, 96):
        els.append(line(x - 3, 25, x + 3, 25, stroke=p["stroke"], sw=1.1, role="detail"))
    # Vertical stepped cascade: XII -> XI -> IX -> VIIIa/IXa tenase
    ys = [44.0, 66.0, 88.0, 104.0][:steps]
    for i, y in enumerate(ys):
        x = 38.0 + (i % 2) * 32.0
        cp = sec if i == steps - 1 else p
        els.append(rect(x - 14, y - 7.5, 28, 15, rx=6, fill=cp["tint"], stroke=cp["stroke"], sw=1.35, role="contour"))
        els.append(circle(x - 6, y, 2.8, fill=cp["base"], stroke="none"))
        if i + 1 < len(ys):
            nx = 38.0 + ((i + 1) % 2) * 32.0
            is_blk = (i == blocked_idx)
            els.extend(arrow_seg(x + (8 if nx > x else -8), y + 8, nx + (-8 if nx > x else 8), ys[i + 1] - 8, sec["stroke"] if is_blk else p["shade"], sw=1.25, head=3.5, inhib=is_blk))
    # Cofactor docking node on right
    els.append(ellipse(94, 76, 11, 16, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(circle(94, 76, 4.5, fill=sec["base"], stroke="none"))
    return els


# --- 16. Common Pathway, Thrombin & Cross-Linked Fibrin Mesh ---------------
def arch_coag_common_fibrin(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "fibrin_mesh")
    seed = sp.get("seed", 1)

    if mode == "fibrin_mesh":
        # Cross-linked fibrin fiber mesh with FXIIIa crosslink nodes & trapped RBCs
        density = sp.get("density", 4)
        for i in range(density):
            off = 22 + i * (84.0 / max(density - 1, 1))
            els.append(line(20, off, 108, clamp(off + (12 if i % 2 == 0 else -12)), stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(line(off, 20, clamp(off + (-10 if i % 2 == 0 else 10)), 108, stroke=p["shade"], sw=1.25, role="detail"))
        # FXIIIa transglutaminase cross-link nodes
        for nx, ny in ((42, 44), (82, 46), (62, 66), (44, 86), (84, 84)):
            els.append(circle(nx, ny, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Trapped RBCs
        els.extend(mini_rbc(56, 50, 9, 6, PALETTES["terracotta"], -18))
        els.extend(mini_rbc(74, 76, 9, 6, PALETTES["terracotta"], 22))
    elif mode == "teg":
        # Viscoelastic clot formation & lysis trace (TEG / ROTEM)
        els.append(line(20, 64, 108, 64, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        r_len = sp.get("r_len", 22.0)
        amp = sp.get("amp", 30.0)
        taper = sp.get("taper", 4.0)
        x0 = 20.0 + r_len
        d_top = f"M 20 64 L {fmt(x0)} 64 Q {fmt(x0 + 18)} {fmt(64 - amp)} {fmt(x0 + 42)} {fmt(64 - amp)} L 106 {fmt(64 - amp + taper)}"
        d_bot = f"M 20 64 L {fmt(x0)} 64 Q {fmt(x0 + 18)} {fmt(64 + amp)} {fmt(x0 + 42)} {fmt(64 + amp)} L 106 {fmt(64 + amp - taper)}"
        els.append(path(d_top, fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(path(d_bot, fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(line(x0 + 40, 64 - amp, x0 + 40, 64 + amp, stroke=p["base"], sw=1.1, role="detail", dash="2 2"))
        els.append(circle(x0, 64, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(20, 24, 20, 104, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(x0 + 40, 64 - amp, 2.4, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        els.append(circle(x0 + 40, 64 + amp, 2.4, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    else:
        # Prothrombinase (FXa-FVa) -> Thrombin -> Fibrinogen trinodular cleavage
        els.append(ellipse(42, 38, 16, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(86, 38, 14, 11, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(58, 38, 70, 38, p["stroke"], sw=1.25, head=3.5))
        # Fibrinogen E-D-D trinodular dimer below
        els.append(line(28, 86, 100, 86, stroke=p["stroke"], sw=1.55, role="contour"))
        for fx, fr in ((28, 8.5), (64, 7.0), (100, 8.5)):
            els.append(circle(fx, 86, fr, fill=p["base"] if fx == 64 else p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(86, 52, 68, 76, sec["stroke"], sw=1.3, head=3.8))
    return els


# --- 17. Fibrinolysis & Clot Resolution ------------------------------------
def arch_fibrinolysis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "lysis")
    seed = sp.get("seed", 1)

    if mode == "d_dimer":
        # Cross-linked D-D dimer degradation fragment with gamma-gamma crosslink bars
        els.append(circle(44, 64, 16, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(84, 64, 16, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(44, 64, 7.5, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(84, 64, 7.5, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        # Covalent FXIIIa cross-link bars
        els.append(line(60, 58, 68, 58, stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(line(60, 70, 68, 70, stroke=sec["stroke"], sw=1.55, role="contour"))
        # Flanking cleaved coiled-coil stubs
        els.append(line(20, 60, 28, 60, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(line(20, 68, 28, 68, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(line(100, 60, 108, 60, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(line(100, 68, 108, 68, stroke=p["shade"], sw=1.2, role="detail"))
    else:
        # tPA + Plasminogen -> Plasmin cleaving fibrin strands (or PAI-1 / TXA blockade)
        inhib = sp.get("inhib", False)
        # Fibrin strand horizontally across lower third (broken if lysing)
        if inhib:
            els.append(line(20, 88, 108, 88, stroke=p["stroke"], sw=1.6, role="contour"))
            els.append(line(20, 96, 108, 96, stroke=p["shade"], sw=1.3, role="detail"))
        else:
            els.append(line(20, 88, 52, 88, stroke=p["stroke"], sw=1.6, role="contour"))
            els.append(line(76, 88, 108, 88, stroke=p["stroke"], sw=1.6, role="contour"))
            els.append(line(24, 96, 54, 96, stroke=p["shade"], sw=1.2, role="detail", dash="3 2"))
            els.append(line(74, 96, 104, 96, stroke=p["shade"], sw=1.2, role="detail", dash="3 2"))
        # tPA enzyme & Plasminogen kringle
        els.append(circle(38, 38, 11, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(86, 38, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(86, 38, 5.5, fill=p["base"], stroke="none"))
        els.extend(arrow_seg(50, 38, 72, 38, sec["stroke"], sw=1.3, head=3.6, inhib=inhib))
        els.extend(arrow_seg(64, 52, 64, 82, sec["stroke"], sw=1.35, head=3.8, inhib=inhib))
        # Kringle loops
        els.append(circle(64, 62, 5.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 18. Anticoagulants & Reversal Agents ----------------------------------
def arch_anticoagulants(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "heparin_at")
    seed = sp.get("seed", 1)

    if mode == "heparin_at":
        # Heparin polysaccharide chain bridging Antithrombin (AT) & Thrombin / FXa
        els.append(path("M 20 82 Q 42 74 64 82 Q 86 90 108 82", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        for hx in (28, 42, 56, 70, 84, 98):
            els.append(circle(hx, 82 + (3 if hx in (42, 84) else -2), 3.0, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        # Antithrombin serpin
        els.append(ellipse(46, 50, 16, 14, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Target protease (IIa or Xa) locked by reactive center loop
        els.append(circle(84, 50, 13, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(62, 50, 70, 50, p["stroke"], sw=1.35, head=3.8, inhib=True))
    elif mode == "doac":
        # Direct active-site lock (DOAC: FXa or FIIa inhibitor)
        els.append(path("M 34 34 A 34 34 0 1 0 94 34 L 78 54 L 64 46 L 50 54 Z", fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 76, 12, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 76, 5.0, fill=WHITE_LUMEN, stroke="none"))
        # Small-molecule lock fitting catalytic cleft
        els.append(polygon([(52, 24), (76, 24), (72, 44), (64, 50), (56, 44)], fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 34, 4.0, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(64, 16, 64, 23, sec["stroke"], sw=1.15, head=3.2))
    else:
        # Thrombomodulin-Thrombin-EPCR -> Activated Protein C (APC) + Protein S
        els.append(rect(18, 86, 92, 14, rx=5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(36, 56, 10, 32, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(52, 52, 10, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        els.append(circle(86, 50, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(86, 50, 5.2, fill=sec["base"], stroke="none"))
        els.extend(arrow_seg(63, 52, 73, 52, sec["stroke"], sw=1.3, head=3.6))
        els.extend(arrow_seg(86, 36, 86, 22, sec["stroke"], sw=1.2, head=3.5, inhib=True))
    return els


# --- 19. Arterial, Venous & Microvascular Thrombus & Embolus ---------------
def arch_thrombus_embolus(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "arterial")
    seed = sp.get("seed", 1)

    if mode == "saddle":
        # Bifurcating pulmonary artery with saddle embolus straddling carina
        els.append(path("M 48 18 L 48 54 L 18 92 L 32 104 L 64 70 L 96 104 L 110 92 L 80 54 L 80 18 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Saddle embolus straddling bifurcation
        els.append(path("M 44 54 Q 64 40 84 54 L 94 74 Q 64 60 34 74 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(path("M 48 58 Q 64 50 80 58", fill="none", stroke=sec["tint"], sw=1.1, role="detail"))
        els.extend(arrow_seg(64, 22, 64, 42, p["stroke"], sw=1.25, head=3.6))
        els.extend(mini_rbc(36, 86, 6.5, 4.0, PALETTES["terracotta"], -35))
        els.extend(mini_rbc(92, 86, 6.5, 4.0, PALETTES["terracotta"], 35))
    elif mode == "virchow":
        # Virchow's triad triangle (stasis, endothelial injury, hypercoagulability)
        pts = [(64, 27), (29, 93), (99, 93)]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for idx, (vx, vy) in enumerate(pts):
            cp = sec if idx == seed % 3 else p
            els.append(circle(vx, vy, 9.5, fill=cp["base"], stroke=cp["stroke"], sw=1.3, role="contour"))
            els.append(circle(vx, vy, 3.8, fill=WHITE_LUMEN, stroke="none"))
        els.append(circle(64, 70, 11.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 70, 5.0, fill=sec["base"], stroke="none"))
    else:
        # Vessel lumen with mural/occlusive arterial white thrombus or venous red thrombus + lines of Zahn
        els.append(rect(18, 30, 92, 68, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(18, 38, 110, 38, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(line(18, 90, 110, 90, stroke=p["shade"], sw=1.0, role="detail"))
        # Thrombus mound
        occl = sp.get("occl", 0.7)
        top_y = 88 - occl * 46
        els.append(path(f"M 34 88 Q 64 {fmt(top_y)} 94 88 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.45, role="contour"))
        # Lines of Zahn laminations
        for k in range(3):
            ly = 82 - k * 9
            if ly > top_y + 6:
                els.append(path(f"M {fmt(42 + k * 5)} {fmt(ly)} Q 64 {fmt(ly - 5)} {fmt(86 - k * 5)} {fmt(ly)}", fill="none", stroke=sec["tint"], sw=1.15, role="detail"))
        if sp.get("embolus", False):
            els.append(ellipse(96, 52, 8.5, 6.0, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
            els.extend(arrow_seg(74, 52, 86, 52, sec["stroke"], sw=1.15, head=3.2))
        else:
            els.extend(mini_rbc(30, 56, 7.5, 4.5, PALETTES["terracotta"], 10))
            els.extend(arrow_seg(22, 48, 42, 48, p["stroke"], sw=1.1, head=3.2))
    return els


# --- 20. Vascular Wall Cross-Sections Across the Vascular Tree -------------
def arch_vessel_cross_section(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    r_adv = sp.get("r_adv", 42.0)
    r_med = sp.get("r_med", 32.0)
    r_int = sp.get("r_int", 20.0)
    plaque = sp.get("plaque", False)
    fenestrated = sp.get("fenestrated", False)
    dissection = sp.get("dissection", False)
    seed = sp.get("seed", 1)

    # Tunica adventitia -> media -> intima -> white lumen
    els.append(circle(64, 64, r_adv, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, r_med, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(64, 64, r_int, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))

    # Smooth muscle concentric nuclei in tunica media
    if r_med - r_int >= 7.0:
        rm = 0.5 * (r_med + r_int)
        n_smc = 6 + (seed % 3)
        for i in range(n_smc):
            ang = math.radians(i * 360.0 / n_smc + seed * 12)
            els.append(ellipse(64 + rm * math.cos(ang), 64 + rm * math.sin(ang), 4.2, 1.8, fill=p["base"], stroke=p["shade"], sw=0.9, role="detail", transform=f"rotate({fmt(math.degrees(ang) + 90)} {fmt(64 + rm * math.cos(ang))} {fmt(64 + rm * math.sin(ang))})"))

    if plaque:
        # Eccentric atherosclerotic lipid core + fibrous cap narrowing lumen
        els.append(path(f"M {fmt(64 - r_int + 2)} 64 A {fmt(r_int - 2)} {fmt(r_int - 2)} 0 0 1 {fmt(64 + r_int - 2)} 64 Q 64 56 {fmt(64 - r_int + 2)} 64 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 52, 4.0, fill=sec["tint"], stroke="none"))
    elif dissection:
        # Intimal tear flap creating false lumen crescent
        els.append(path(f"M 64 {fmt(64 - r_int)} Q 78 64 64 {fmt(64 + r_int)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(path(f"M 64 {fmt(64 - r_int)} A {fmt(r_int)} {fmt(r_int)} 0 0 1 64 {fmt(64 + r_int)} Q 78 64 64 {fmt(64 - r_int)} Z", fill=sec["tint"], stroke="none"))
    elif fenestrated:
        # Capillary endothelial fenestrae pores
        for i in range(8):
            ang = math.radians(i * 45 + seed * 10)
            els.append(circle(64 + r_int * math.cos(ang), 64 + r_int * math.sin(ang), 2.3, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=0.95, role="detail"))
    else:
        # Internal elastic lamina dashed ring + RBC in lumen
        els.append(dashed_ellipse(64, 64, r_int + 2.6, r_int + 2.6, stroke=sec["stroke"], sw=1.0, dash="3 2"))
        els.extend(mini_rbc(64, 64, min(7.5, r_int * 0.45), min(4.5, r_int * 0.28), PALETTES["terracotta"], (seed * 20) % 45))
    return els


# --- 21. Sprouting Angiogenesis & Vessel Maturation ------------------------
def arch_angiogenesis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "sprout")
    seed = sp.get("seed", 1)

    if mode == "sprout":
        # Parent horizontal vessel at bottom + upward sprouting stalk & filopodial tip cell toward VEGF gradient
        els.append(rect(18, 84, 92, 20, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Stalk cells elongating upward
        els.append(path("M 54 84 L 54 50 Q 64 42 74 50 L 74 84 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 52, 64, 84, stroke=p["tint"], sw=1.1, role="detail", dash="3 2"))
        # Tip cell with exploratory filopodia reaching toward VEGF dots
        els.append(circle(64, 46, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        for dx, dy in ((-16, -14), (-6, -20), (6, -20), (16, -14)):
            els.append(line(64 + dx * 0.4, 46 + dy * 0.4, clamp(64 + dx), clamp(46 + dy), stroke=sec["stroke"], sw=1.2, role="contour"))
        # VEGF chemotactic gradient particles at top
        for vx in (36, 52, 64, 76, 92):
            els.append(circle(vx, 22 + (vx % 3) * 2, 2.4, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    elif mode == "pericyte":
        # Capillary tube wrapped by recruited PDGF-BB pericyte processes
        els.append(rect(18, 48, 92, 32, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(24, 64, 104, 64, stroke=p["shade"], sw=1.0, role="detail", dash="4 2"))
        # Pericyte soma & embracing arms
        els.append(ellipse(64, 38, 13, 8, fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        for ax in (44, 56, 72, 84):
            els.append(path(f"M {fmt(ax)} 44 Q {fmt(ax + 3)} 64 {fmt(ax)} 84", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    else:
        # Anastomosis / intussusceptive pillar / vascular plexus loop
        els.append(path("M 20 88 Q 20 32 64 32 Q 108 32 108 88", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 32 88 Q 32 46 64 46 Q 96 46 96 88", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(20, 88, 108, 88, stroke=p["stroke"], sw=1.5, role="contour"))
        # Intussusceptive pillar or anastomosis junction node
        els.append(circle(64, 39, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(40, 39, 56, 39, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(88, 39, 72, 39, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 22. Vascular Tone, NO-cGMP & Shear Mechanosensing ---------------------
def arch_vascular_tone(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    dilate = sp.get("dilate", True)
    seed = sp.get("seed", 1)

    # Top: endothelial cell layer sensing flow -> NO/ET-1 -> Bottom: VSMC ring dilating or constricting
    els.append(rect(18, 22, 92, 18, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.extend(arrow_seg(24, 31, 102, 31, p["stroke"], sw=1.2, head=3.5))
    # Diffusing vasoactive mediator (NO / PGI2 / ET-1 / AngII)
    for mx in (44, 64, 84):
        els.extend(arrow_seg(mx, 42, mx, 58, sec["stroke"], sw=1.2, head=3.4, dash="2.5 2"))
        els.append(circle(mx, 49, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    # Vessel lumen cross-section / VSMC tone indicator below
    r_lum = 19.0 if dilate else 10.0
    els.append(ellipse(64, 84, 36, 20, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(64, 84, r_lum * 1.4, r_lum * 0.72, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.45, role="contour"))
    if dilate:
        els.extend(arrow_seg(48, 84, 34, 84, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(80, 84, 94, 84, sec["stroke"], sw=1.2, head=3.2))
    else:
        els.extend(arrow_seg(30, 84, 46, 84, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(98, 84, 82, 84, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 23. Endothelial Barrier, Junctions, Transcytosis & Glycocalyx ---------
def arch_endothelial_barrier(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "junction")
    gap = sp.get("gap", False)
    seed = sp.get("seed", 1)

    # Two adjacent endothelial cells resting on basement membrane
    g = 12.0 if gap else 2.5
    els.append(rect(18, 88, 92, 10, rx=3, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(18, 56, 46 - g * 0.5, 30, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(64 + g * 0.5, 56, 46 - g * 0.5, 30, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(38, 72, 9, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(ellipse(90, 72, 9, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    if mode == "glycocalyx":
        # Luminal proteoglycan bush (syndecan/heparan sulfate trees)
        for bx in (26, 38, 50, 78, 90, 102):
            els.append(line(bx, 56, bx, 32, stroke=sec["stroke"], sw=1.25, role="contour"))
            els.append(line(bx, 44, bx - 5, 36, stroke=sec["shade"], sw=1.0, role="detail"))
            els.append(line(bx, 40, bx + 5, 32, stroke=sec["shade"], sw=1.0, role="detail"))
    elif mode == "transcytosis":
        # Caveolar vesicle shuttling across endothelial cell
        for vx, vy in ((38, 42), (38, 60), (38, 76), (38, 104)):
            els.append(circle(vx, vy, 4.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(vx, vy, 1.8, fill=sec["base"], stroke="none"))
        els.extend(arrow_seg(52, 34, 52, 106, sec["stroke"], sw=1.2, head=3.6, dash="3 2"))
    elif gap:
        # Paracellular hyperpermeability leak through widened gap
        els.extend(arrow_seg(64, 26, 64, 104, sec["stroke"], sw=1.4, head=4.0))
        for cy in (36, 54, 72):
            els.append(circle(64 + (3 if cy == 54 else -3), cy, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    else:
        # Tight / adherens junction zipper cross-bridges
        for jy in (62, 69, 76, 82):
            els.append(line(60, jy, 68, jy, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 65, 2.5, fill=sec["base"], stroke="none"))
        els.append(circle(64, 79, 2.5, fill=sec["base"], stroke="none"))
        # Apical luminal flow arrow
        els.extend(arrow_seg(24, 34, 104, 34, p["shade"], sw=1.15, head=3.5))
    return els


# --- 24. Leukocyte Extravasation & Diapedesis Cascade ----------------------
def arch_leukocyte_cascade(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    step = sp.get("step", "diapedesis")
    seed = sp.get("seed", 1)

    # Endothelial monolayer at y=72..92
    els.append(rect(18, 74, 38, 18, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(72, 74, 38, 18, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(18, 96, 110, 96, stroke=p["shade"], sw=1.1, role="detail", dash="3 2"))

    if step == "rolling":
        # Spherical leukocyte rolling along selectin tethers
        els.append(circle(56, 48, 15, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(56, 48, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Curved rolling rotation arc
        els.append(path("M 42 30 A 20 20 0 0 1 72 30", fill="none", stroke=sec["stroke"], sw=1.2, role="detail"))
        els.extend(arrow_seg(70, 28, 74, 32, sec["stroke"], sw=1.1, head=3.2))
        # Selectin tethers
        for sx in (48, 56, 64):
            els.append(line(sx, 63, sx - 2, 74, stroke=p["stroke"], sw=1.15, role="detail"))
    elif step == "arrest":
        # Flattened leukocyte firmly arrested via integrin-ICAM-1 bridges
        els.append(ellipse(64, 58, 22, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 58, 11, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        for ix in (48, 56, 64, 72, 80):
            els.append(line(ix, 69, ix, 74, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(24, 30, 102, 30, p["shade"], sw=1.15, head=3.4))
    else:
        # Diapedesis: hourglass leukocyte squeezing paracellularly through endothelial gap
        els.append(path("M 48 44 C 48 28 80 28 80 44 C 80 56 70 64 70 78 C 70 92 78 96 76 106 C 74 112 54 112 52 106 C 50 96 58 92 58 78 C 58 64 48 56 48 44 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 46, 8, 6, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.append(ellipse(64, 100, 6.5, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(92, 34, 92, 62, sec["stroke"], sw=1.2, head=3.6))
    return els


# --- 25. Venous Valves, Hemodynamics & Vascular Beds -----------------------
def arch_hemodynamics_valves(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "valve_open")
    seed = sp.get("seed", 1)

    if mode in ("valve_open", "valve_closed", "valve_reflux"):
        # Vertical vein tube with bicuspid valve cusps
        els.append(rect(34, 18, 60, 92, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(42, 18, 42, 110, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(line(86, 18, 86, 110, stroke=p["shade"], sw=0.95, role="detail"))
        if mode == "valve_open":
            els.append(path("M 42 74 Q 48 56 54 44", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
            els.append(path("M 86 74 Q 80 56 74 44", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
            els.extend(arrow_seg(64, 98, 64, 26, sec["stroke"], sw=1.4, head=4.2))
            els.append(circle(42, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
            els.append(circle(86, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        elif mode == "valve_closed":
            els.append(path("M 42 74 Q 52 54 64 56 Q 76 54 86 74", fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
            els.extend(arrow_seg(64, 24, 64, 48, PALETTES["terracotta"]["stroke"], sw=1.3, head=3.8, inhib=True))
            els.append(circle(42, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
            els.append(circle(86, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
            els.extend(mini_rbc(64, 84, 7.5, 4.5, PALETTES["terracotta"], 0))
        else:
            # Incompetent varicose reflux
            els.append(path("M 42 74 Q 50 64 56 68", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
            els.append(path("M 86 74 Q 78 64 72 68", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
            els.extend(arrow_seg(64, 28, 64, 98, PALETTES["terracotta"]["stroke"], sw=1.35, head=4.0, dash="3 2"))
            els.append(circle(42, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
            els.append(circle(86, 74, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    elif mode == "waveform":
        # Arterial pressure waveform with dicrotic notch
        els.append(line(20, 96, 108, 96, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(20, 26, 20, 96, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(20, 62, 106, 62, stroke=p["tint"], sw=1.0, role="detail", dash="3 2"))
        d = "M 22 82 L 32 32 L 42 58 L 48 52 Q 58 68 68 82 L 78 32 L 88 58 L 94 52 Q 100 68 106 82"
        els.append(path(d, fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        els.append(circle(48, 52, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(32, 32, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(78, 32, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Capillary bed network (arteriole -> anastomosing capillaries -> venule)
        els.append(line(18, 64, 34, 64, stroke=PALETTES["terracotta"]["stroke"], sw=1.65, role="contour"))
        els.append(line(94, 64, 110, 64, stroke=PALETTES["slate_blue"]["stroke"], sw=1.65, role="contour"))
        for y in (32, 48, 64, 80, 96):
            els.append(path(f"M 34 64 Q 44 {fmt(y)} 64 {fmt(y)} Q 84 {fmt(y)} 94 64", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(54, 48, 74, 80, stroke=sec["shade"], sw=1.05, role="detail"))
        els.append(line(54, 80, 74, 48, stroke=sec["shade"], sw=1.05, role="detail"))
    return els


# --- 26. Initial Lymphatic Capillaries (Button Junctions & Filaments) ------
def arch_lymph_capillary(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    open_flap = sp.get("open_flap", True)
    seed = sp.get("seed", 1)

    # Blind-ended initial lymphatic capillary sac with overlapping oak-leaf endothelial flaps
    els.append(path("M 106 42 L 48 42 C 26 42 26 86 48 86 L 106 86", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Overlapping flap edges & button junctions
    for x in (48, 70, 92):
        dy = -5.0 if open_flap else 0.0
        els.append(path(f"M {fmt(x - 6)} 42 Q {fmt(x)} {fmt(42 + dy)} {fmt(x + 6)} 46", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(x - 6, 42, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        # Anchoring fibrillin filaments tethering vessel to ECM
        els.append(line(x, 41 + dy, x - 4, 22, stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(x, 86, x + 4, 106, stroke=sec["stroke"], sw=1.1, role="detail"))
    # Interstitial fluid / chylomicron / DC entry arrows
    if open_flap:
        els.extend(arrow_seg(58, 22, 58, 56, sec["stroke"], sw=1.25, head=3.6))
        els.extend(arrow_seg(74, 64, 102, 64, p["stroke"], sw=1.3, head=3.8))
    else:
        els.extend(arrow_seg(58, 64, 58, 46, sec["stroke"], sw=1.2, head=3.4, inhib=True))
        els.extend(arrow_seg(46, 64, 98, 64, p["stroke"], sw=1.3, head=3.8))
    return els


# --- 27. Collecting Lymphatics, Lymphangions & Intraluminal Valves ---------
def arch_lymph_collecting(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_valves = sp.get("n_valves", 2)
    closed = sp.get("closed", False)
    seed = sp.get("seed", 1)

    # Segmented beaded lymphangion tube (contractile smooth muscle chambers)
    d = "M 18 46 Q 40 36 64 46 Q 88 36 110 46 L 110 82 Q 88 92 64 82 Q 40 92 18 82 Z"
    els.append(path(d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Bicuspid intraluminal lymphatic valve leaflets
    vx_list = [44.0, 84.0] if n_valves >= 2 else [64.0]
    for vx in vx_list:
        if closed:
            els.append(path(f"M {fmt(vx - 8)} 44 Q {fmt(vx + 2)} 58 {fmt(vx)} 64 Q {fmt(vx + 2)} 70 {fmt(vx - 8)} 84", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        else:
            els.append(path(f"M {fmt(vx - 8)} 44 Q {fmt(vx + 2)} 52 {fmt(vx + 8)} 56", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
            els.append(path(f"M {fmt(vx - 8)} 84 Q {fmt(vx + 2)} 76 {fmt(vx + 8)} 72", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
    # Peristaltic smooth muscle contraction arrows
    els.extend(arrow_seg(40, 22, 40, 36, p["shade"], sw=1.15, head=3.2))
    els.extend(arrow_seg(40, 106, 40, 92, p["shade"], sw=1.15, head=3.2))
    els.extend(arrow_seg(24, 64, 102, 64, sec["stroke"], sw=1.25, head=3.8, dash="3 2" if closed else None))
    return els


# --- 28. Lymph Node Architecture & HEV -------------------------------------
def arch_lymph_node(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "node")
    seed = sp.get("seed", 1)

    if mode == "hev":
        # High Endothelial Venule (plump cuboidal endothelial cells + transmigrating naive lymphocytes)
        els.append(circle(64, 64, 36, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(8):
            ang = math.radians(i * 45 + seed * 8)
            cx, cy = 64 + 24 * math.cos(ang), 64 + 24 * math.sin(ang)
            els.append(circle(cx, cy, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(cx, cy, 3.0, fill=p["base"], stroke="none"))
        els.append(circle(64, 64, 15, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        # Naive lymphocyte docking & exiting
        els.append(circle(64, 64, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(68, 60, 96, 34, sec["stroke"], sw=1.25, head=3.6))
    else:
        # Kidney-bean lymph node capsule with cortex follicles, paracortex, medulla, afferent/efferent vessels
        d = "M 32 34 C 52 16 96 22 98 64 C 96 106 52 112 32 94 C 24 84 36 74 36 64 C 36 54 24 44 32 34 Z"
        els.append(path(d, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Afferent lymphatic vessels entering convex capsule
        for ax, ay in ((90, 32), (104, 64), (90, 96)):
            els.extend(arrow_seg(clamp(ax + 12), ay, ax - 4, ay, p["stroke"], sw=1.15, head=3.2))
        # Efferent lymphatic exiting hilum
        els.extend(arrow_seg(36, 64, 18, 64, sec["stroke"], sw=1.35, head=3.8))
        # B-cell cortical follicles with germinal centers
        for fx, fy in ((74, 42), (82, 64), (74, 86)):
            els.append(circle(fx, fy, 9.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(fx, fy, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # Medullary cords near hilum
        els.append(path("M 44 54 Q 54 58 50 64 Q 54 70 44 74", fill="none", stroke=p["shade"], sw=1.3, role="detail"))
    return els


# --- 29. Spleen Red/White Pulp & Marginal Zone -----------------------------
def arch_spleen_pulp(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "pulp")
    seed = sp.get("seed", 1)

    if mode == "sinusoid_slit":
        # Splenic venous sinusoid barrel stave cells + deformable RBC squeezing through slit
        for y in (24, 44, 84, 104):
            els.append(rect(56, y - 6, 16, 12, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # RBC squeezing in hourglass through interendothelial slit
        els.append(path("M 30 64 C 30 50 48 52 60 60 C 68 60 76 52 94 52 C 102 52 102 76 94 76 C 76 76 68 68 60 68 C 48 76 30 78 30 64 Z", fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.5, role="contour"))
        els.extend(arrow_seg(20, 64, 42, 64, sec["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(96, 64, 110, 64, sec["stroke"], sw=1.2, head=3.5))
    else:
        # Splenic architecture: red pulp background + white pulp PALS/follicle + marginal zone ring + central arteriole
        els.append(rect(18, 20, 92, 88, rx=14, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.5, role="contour"))
        # Marginal zone halo
        els.append(circle(64, 64, 28, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour", ))
        # White pulp follicle / PALS
        els.append(circle(64, 64, 19, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        # Eccentric central arteriole
        els.append(circle(56, 58, 5.2, fill=WHITE_LUMEN, stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        # Marginal zone macrophages & red pulp RBCs
        for mx, my in ((64, 39), (88, 64), (64, 89), (40, 64)):
            els.append(circle(mx, my, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.extend(mini_rbc(30, 34, 6.5, 4.0, PALETTES["terracotta"], 20))
        els.extend(mini_rbc(96, 94, 6.5, 4.0, PALETTES["terracotta"], -15))
    return els


# --- 30. Thymus, MALT & Mucosal Lymphoid Interfaces ------------------------
def arch_thymus_malt(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "thymus")
    seed = sp.get("seed", 1)

    if mode == "hassall":
        # Thymic lobule with concentric Hassall corpuscle in medulla
        els.append(path(closed_blob(64, 64, 40, 36, n=10, wobble=0.1, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 24, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))
        # Concentric Hassall keratin whorls
        for r in (13, 8.5, 4.2):
            els.append(circle(64, 64, r, fill=sec["tint"] if r == 13 else "none", stroke=sec["stroke"], sw=1.25, role="contour"))
        els.extend(granule_cluster(64, 64, 32, 6, 2.2, p["base"], p["stroke"], seed))
    else:
        # Mucosal Peyer's patch dome + M-cell transcytosis + subepithelial follicle
        els.append(path("M 18 52 Q 64 26 110 52 L 110 104 L 18 104 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # M-cell pocket at apex
        els.append(rect(54, 36, 20, 14, rx=4, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        # Subepithelial lymphoid follicle
        els.append(circle(64, 78, 18, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 78, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(64, 20, 64, 54, sec["stroke"], sw=1.25, head=3.6))
        els.append(circle(34, 78, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(94, 78, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# --- 31. Myeloid Leukocytes & Benign Reactive Morphologies -----------------
def arch_myeloid_leukocytes(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    lobes = sp.get("lobes", 3)
    gran_n = sp.get("gran_n", 8)
    gran_r = sp.get("gran_r", 2.0)
    net = sp.get("net", False)
    seed = sp.get("seed", 1)

    if net:
        # NETosis: ruptured neutrophil extruding chromatin DNA web with MPO/elastase granules
        els.append(circle(44, 76, 18, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for k in range(5):
            els.append(path(f"M 52 68 Q {fmt(66 + k * 5)} {fmt(48 - k * 4)} {fmt(96 - k * 6)} {fmt(26 + k * 14)}", fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
        els.extend(granule_cluster(76, 50, 22, 8, 2.2, sec["base"], sec["stroke"], seed))
    else:
        els.append(circle(64, 64, 33, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Segmented / band / bilobed / kidney-bean nucleus
        if lobes == 1:
            # Horseshoe band or kidney-bean monocyte
            els.append(path("M 46 72 C 42 46 66 36 82 52 C 88 60 80 78 68 72 C 62 68 58 78 46 72 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        else:
            r_ring = 13.0 if lobes >= 4 else 11.0
            pts: List[Tuple[float, float]] = []
            for i in range(lobes):
                ang = math.radians(-90 + i * (360.0 / lobes) + seed * 15)
                lx, ly = 64 + r_ring * math.cos(ang), 64 + r_ring * math.sin(ang)
                pts.append((lx, ly))
            for i in range(lobes - 1):
                els.append(line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], stroke=sec["stroke"], sw=1.25, role="detail"))
            for lx, ly in pts:
                els.append(circle(lx, ly, max(5.2, 8.5 - lobes * 0.55), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        if gran_n > 0:
            els.extend(granule_cluster(64, 64, 24, gran_n, gran_r, p["base"], p["stroke"], seed))
        if sp.get("dohle", False):
            els.append(ellipse(82, 46, 5.5, 3.0, fill=PALETTES["slate_blue"]["base"], stroke=PALETTES["slate_blue"]["stroke"], sw=0.95, role="detail", transform="rotate(30 82 46)"))
    return els


# --- 32. Hematologic Malignancy Hallmark Morphologies ----------------------
def arch_heme_malignancy(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = sp.get("kind", "auer_rod")
    seed = sp.get("seed", 1)

    if kind == "auer_rod":
        # Myeloblast / APL faggot cell with azurophilic Auer rod needle(s)
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(56, 62, 18, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(52, 58, 4.5, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.0, role="detail"))
        n_rods = sp.get("n_rods", 1)
        for k in range(n_rods):
            ang = math.radians(-35 + k * 14)
            cx, cy = 80, 68 + (k - n_rods * 0.5) * 3.5
            els.append(line(cx - 10 * math.cos(ang), cy - 10 * math.sin(ang), cx + 10 * math.cos(ang), cy + 10 * math.sin(ang), stroke=PALETTES["terracotta"]["stroke"], sw=1.65, role="contour"))
        els.extend(granule_cluster(56, 62, 12, 3, 1.8, sec["shade"], sec["stroke"], seed))
    elif kind == "reed_sternberg":
        # Classic binucleate owl-eye Reed-Sternberg cell
        els.append(path(closed_blob(64, 64, 38, 34, n=12, wobble=0.08, phase=seed * 0.3), fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        for nx in (48, 80):
            els.append(ellipse(nx, 64, 13.5, 16, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(circle(nx, 64, 5.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="contour"))
            els.append(circle(nx, 64, 2.0, fill=WHITE_LUMEN, stroke="none"))
    elif kind == "plasma_cell":
        # Eccentric clock-face chromatin nucleus + perinuclear Golgi Hof (+ optional flame rim or Russell bodies)
        els.append(ellipse(64, 64, 34, 28, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Perinuclear pale Hof
        els.append(circle(64, 64, 10, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))
        # Eccentric clock-face nucleus
        els.append(circle(44, 64, 13, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        for i in range(6):
            ang = math.radians(i * 60)
            els.append(circle(44 + 8.5 * math.cos(ang), 64 + 8.5 * math.sin(ang), 2.3, fill=sec["stroke"], stroke="none"))
        if sp.get("mott", False):
            els.extend(granule_cluster(78, 64, 12, 7, 3.6, WHITE_LUMEN, sec["stroke"], seed))
        elif sp.get("flame", False):
            els.append(path("M 74 38 A 34 28 0 0 1 74 90", fill="none", stroke=PALETTES["terracotta"]["base"], sw=1.65, role="contour"))
    elif kind == "smudge":
        # CLL smudge / basket ruptured chromatin cell
        els.append(path(closed_blob(64, 64, 34, 24, n=14, wobble=0.28, phase=seed * 0.7, freq=5), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for k in range(5):
            y = 46 + k * 9
            els.append(path(f"M {fmt(36 + k * 4)} {fmt(y)} Q 64 {fmt(y + (6 if k % 2 else -6))} {fmt(94 - k * 3)} {fmt(y)}", fill="none", stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # Hairy cell / Sezary cerebriform / Burkitt vacuolated blast
        if sp.get("hairy", False):
            els.append(path(spiky_contour(64, 64, 25, 38, 18, irregular=0.18, phase=seed * 0.3), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(ellipse(64, 64, 14, 11, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
            els.extend(granule_cluster(64, 64, 20, 5, 1.8, sec["tint"], sec["stroke"], seed))
        else:
            els.append(circle(64, 64, 33, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
            els.append(circle(64, 64, 21, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            # Cerebriform gyri or cytoplasmic lipid vacuoles
            els.append(path("M 50 56 Q 58 48 64 58 Q 70 68 78 58 M 52 70 Q 64 62 76 72", fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
            els.extend(granule_cluster(64, 64, 26, 5, 2.5, WHITE_LUMEN, p["stroke"], seed))
    return els


# --- 33. Transfusion, Blood Banking & Apheresis ----------------------------
def arch_transfusion_apheresis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "bag")
    seed = sp.get("seed", 1)

    if mode == "bag":
        # Blood component collection bag with ports, fluid meniscus & drip chamber
        els.append(rect(34, 26, 60, 68, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        fill_y = sp.get("fill_y", 52.0)
        els.append(rect(38, fill_y, 52, 90 - fill_y, rx=6, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        # Top hanging eyelet & bottom tubing ports
        els.append(circle(64, 33, 3.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(52, 94, 52, 108, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(76, 94, 76, 108, stroke=p["stroke"], sw=1.4, role="contour"))
        # Label band
        els.append(rect(44, 42, 40, 14, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(50, 49, 78, 49, stroke=p["shade"], sw=1.1, role="detail"))
    else:
        # Centrifugal apheresis separation bowl (RBC / buffy coat / plasma layers)
        els.append(path("M 42 26 L 86 26 L 98 94 Q 64 106 30 94 Z", fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # 3 density layers: plasma (top), buffy coat (mid), packed RBCs (bottom)
        els.append(path("M 37 64 L 91 64 L 94 74 L 34 74 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path("M 34 74 L 94 74 L 98 94 Q 64 106 30 94 Z", fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="detail"))
        els.extend(arrow_seg(20, 44, 38, 44, sec["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(90, 44, 108, 44, sec["stroke"], sw=1.25, head=3.5))
        els.append(line(64, 18, 64, 26, stroke=p["stroke"], sw=1.45, role="contour"))
    return els


# --- 34. Hemostasis, Hematology & Vascular Diagnostics ---------------------
def arch_hemostasis_assays(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "aggregometry")
    seed = sp.get("seed", 1)

    if mode == "aggregometry":
        # Light transmission aggregometry or thrombin generation curve
        els.append(line(22, 24, 22, 102, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(22, 102, 106, 102, stroke=p["stroke"], sw=1.45, role="contour"))
        if sp.get("biphasic", False):
            d = "M 24 34 L 38 34 Q 48 64 60 58 Q 74 88 104 92"
        elif sp.get("tga", False):
            d = "M 24 98 L 38 98 C 48 98 52 32 62 32 C 74 32 80 94 104 98"
        else:
            d = "M 24 36 L 38 36 C 50 36 58 88 104 92"
        els.append(path(d, fill="none", stroke=sec["stroke"], sw=1.6, role="contour"))
        els.append(circle(38, 36 if not sp.get("tga", False) else 98, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(38, 22, 38, 31, p["shade"], sw=1.1, head=3.0))
        els.append(line(22, 64, 104, 64, stroke=p["tint"], sw=0.95, role="detail", dash="3 2"))
        els.append(circle(102, 92 if not sp.get("tga", False) else 98, 2.4, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    elif mode == "scatter":
        # Flow cytometry FSC/SSC 5-part WBC differential scattergram
        els.append(rect(22, 22, 84, 84, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        # 3 clusters (lymphs, monos, grans)
        els.append(ellipse(42, 84, 11, 8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(60, 66, 12, 9, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(78, 42, 15, 11, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="contour"))
        els.extend(granule_cluster(78, 42, 9, 5, 1.5, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"], seed))
        els.extend(granule_cluster(42, 84, 6, 4, 1.4, p["base"], p["stroke"], seed + 2))
    else:
        # Electrophoresis strip / ESR column / Peripheral smear slide
        els.append(rect(18, 40, 92, 48, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(18, 40, 22, 48, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for idx, bx in enumerate((50, 66, 82, 96)):
            h = 32 - (idx % 2) * 8
            els.append(rect(bx, 64 - h * 0.5, 6.5, h, rx=2, fill=sec["base"] if idx == seed % 4 else sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(44, 64, 106, 64, stroke=p["shade"], sw=0.95, role="detail", dash="2 2"))
        els.append(circle(29, 64, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# --- 35. Vascular & Hematologic Therapies & Interventions ------------------
def arch_vascular_interventions(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "stent")
    seed = sp.get("seed", 1)

    if mode == "stent":
        # Endovascular stent-mesh / balloon angioplasty inside arterial wall
        els.append(rect(18, 32, 92, 64, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Stent diamond lattice
        for x in (34, 52, 70, 88):
            els.append(polygon([(x, 42), (x + 9, 64), (x, 86), (x - 9, 64)], fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        # Guidewire through lumen
        els.append(line(18, 64, 110, 64, stroke=p["stroke"], sw=1.2, role="detail", dash="4 2"))
        els.extend(arrow_seg(64, 56, 64, 42, sec["stroke"], sw=1.1, head=3.0))
        els.extend(arrow_seg(64, 72, 64, 86, sec["stroke"], sw=1.1, head=3.0))
    elif mode == "car_t":
        # Engineered CAR-T / BiTE engaging hematologic malignancy target cell
        els.append(circle(38, 64, 20, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(38, 64, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(90, 64, 20, fill=sec["tint"], stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(circle(90, 64, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Chimeric synapse bridge
        els.append(line(58, 64, 70, 64, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, 4.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(64, 40, 64, 54, sec["stroke"], sw=1.15, head=3.2))
    else:
        # Catheter / biopsy needle / anastomosis / bypass graft
        els.append(path("M 20 84 L 84 20 L 98 34 L 34 98 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 20 84 L 34 98 L 18 106 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(line(44, 60, 58, 74, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(60, 44, 74, 58, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(rect(82, 18, 22, 16, rx=4, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(line(32, 72, 46, 86, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(93, 26, 3.0, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(line(74, 30, 88, 44, stroke=p["shade"], sw=1.1, role="detail"))
    return els


# --- 36. Hematologic & Vascular Signaling Pathways -------------------------
def arch_vascular_signaling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    inhib = sp.get("inhib", False)
    nodes = sp.get("nodes", 3)
    seed = sp.get("seed", 1)

    # Ligand -> Membrane Receptor -> Intracellular Kinase Cascade -> Nuclear Transcription / Effector
    els.append(line(18, 42, 110, 42, stroke=p["shade"], sw=1.25, role="detail", dash="4 2"))
    # Extracellular ligand
    els.append(circle(64, 24, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    # Receptor dimer spanning membrane line
    els.append(rect(55, 34, 6, 18, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(67, 34, 6, 18, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Signaling relay nodes
    els.extend(arrow_seg(64, 54, 64, 66, p["stroke"], sw=1.25, head=3.5, inhib=inhib))
    if nodes == 3:
        els.append(rect(46, 68, 36, 14, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64, 84, 64, 94, sec["stroke"], sw=1.25, head=3.5))
        els.append(ellipse(64, 102, 22, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
    else:
        els.append(circle(44, 74, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(84, 74, 9.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(54, 74, 73, 74, sec["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(84, 85, 84, 98, sec["stroke"], sw=1.2, head=3.4))
        els.append(rect(66, 98, 36, 10, rx=4, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "hsc_hierarchy": arch_hsc_hierarchy,
    "marrow_niche": arch_marrow_niche,
    "erythropoiesis": arch_erythropoiesis,
    "clonal_heme_dna": arch_clonal_heme_dna,
    "rbc_biconcave": arch_rbc_biconcave,
    "rbc_poikilocyte": arch_rbc_poikilocyte,
    "rbc_inclusions": arch_rbc_inclusions,
    "hemoglobin_curve": arch_hemoglobin_curve,
    "blood_typing": arch_blood_typing,
    "megakaryocyte": arch_megakaryocyte,
    "platelet_states": arch_platelet_states,
    "platelet_receptors": arch_platelet_receptors,
    "vwf_shear": arch_vwf_shear,
    "coag_extrinsic": arch_coag_extrinsic,
    "coag_intrinsic": arch_coag_intrinsic,
    "coag_common_fibrin": arch_coag_common_fibrin,
    "fibrinolysis": arch_fibrinolysis,
    "anticoagulants": arch_anticoagulants,
    "thrombus_embolus": arch_thrombus_embolus,
    "vessel_cross_section": arch_vessel_cross_section,
    "angiogenesis": arch_angiogenesis,
    "vascular_tone": arch_vascular_tone,
    "endothelial_barrier": arch_endothelial_barrier,
    "leukocyte_cascade": arch_leukocyte_cascade,
    "hemodynamics_valves": arch_hemodynamics_valves,
    "lymph_capillary": arch_lymph_capillary,
    "lymph_collecting": arch_lymph_collecting,
    "lymph_node": arch_lymph_node,
    "spleen_pulp": arch_spleen_pulp,
    "thymus_malt": arch_thymus_malt,
    "myeloid_leukocytes": arch_myeloid_leukocytes,
    "heme_malignancy": arch_heme_malignancy,
    "transfusion_apheresis": arch_transfusion_apheresis,
    "hemostasis_assays": arch_hemostasis_assays,
    "vascular_interventions": arch_vascular_interventions,
    "vascular_signaling": arch_vascular_signaling,
}


def apply_state_marker(
    els: List[str], p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]
) -> List[str]:
    """Add subtle, domain-accurate contextual micro-detail driven by spec parameters."""
    idx = int(sp.get("idx", 0))
    variant = idx % 8
    # Keep every marker strictly inside [16, 16, 112, 112] and lightweight (1-3 primitives)
    if variant == 0:
        # Subtle molecular cofactor / ion triad in upper-right corner
        ox, oy = 100.0 - (idx % 3) * 2.5, 22.0 + (idx % 4) * 1.8
        els.append(circle(ox, oy, 2.1, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        els.append(circle(ox + 5.2, oy + 2.4, 1.6, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif variant == 1:
        # Micro directional flow / signaling chevron in top-left
        ox, oy = 20.0 + (idx % 3) * 2.0, 22.0 + (idx % 4) * 1.5
        els.append(path(f"M {fmt(ox)} {fmt(oy - 2.5)} L {fmt(ox + 4.5)} {fmt(oy)} L {fmt(ox)} {fmt(oy + 2.5)}", fill="none", stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(path(f"M {fmt(ox + 4.5)} {fmt(oy - 2.5)} L {fmt(ox + 9.0)} {fmt(oy)} L {fmt(ox + 4.5)} {fmt(oy + 2.5)}", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    elif variant == 2:
        # Phosphorylation / activation ring badge bottom-right
        ox, oy = 102.0 - (idx % 3) * 2.2, 102.0 - (idx % 4) * 1.6
        els.append(circle(ox, oy, 3.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.append(circle(ox, oy, 1.4, fill=sec["stroke"], stroke="none"))
    elif variant == 3:
        # Polarity / gradient tick bar bottom-left
        ox, oy = 20.0 + (idx % 3) * 2.0, 104.0 - (idx % 4) * 1.5
        els.append(line(ox, oy, ox + 12.0, oy, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(ox + 12.0, oy, 1.9, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    elif variant == 4:
        # Extracellular receptor / CD-marker diamond top-right
        ox, oy = 102.0 - (idx % 4) * 1.8, 24.0 + (idx % 3) * 2.0
        els.append(polygon([(ox, oy - 3.6), (ox + 3.6, oy), (ox, oy + 3.6), (ox - 3.6, oy)], fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(ox, oy, 1.2, fill=sec["stroke"], stroke="none"))
    elif variant == 5:
        # Shear / osmotic wave accent bottom-right
        ox, oy = 90.0 - (idx % 3) * 2.0, 104.0 - (idx % 4) * 1.4
        els.append(path(f"M {fmt(ox)} {fmt(oy)} Q {fmt(ox + 4)} {fmt(oy - 3.5)} {fmt(ox + 8)} {fmt(oy)} Q {fmt(ox + 12)} {fmt(oy + 3.5)} {fmt(ox + 16)} {fmt(oy)}", fill="none", stroke=sec["stroke"], sw=1.05, role="detail"))
    elif variant == 6:
        # Cleavage / regulation cross-tick top-left
        ox, oy = 22.0 + (idx % 4) * 1.8, 24.0 + (idx % 3) * 1.8
        els.append(line(ox - 3.2, oy, ox + 3.2, oy, stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(ox, oy - 3.2, ox, oy + 3.2, stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # Micro vesicle / exosome pair bottom-left
        ox, oy = 22.0 + (idx % 3) * 2.2, 102.0 - (idx % 4) * 1.6
        els.append(circle(ox, oy, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(ox + 6.5, oy - 2.2, 1.9, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    return els


def _expand_group(
    arch: str,
    category: str,
    default_pal: str,
    default_sec: str,
    base_tags: Sequence[str],
    base_ont: Sequence[str],
    items: Sequence[Tuple[str, str, Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Expand compact (slug, title, params) tuples into full icon specifications."""
    out: List[Dict[str, Any]] = []
    pals = ("slate_blue", "sage_teal", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite")
    for idx, (slug, title, params) in enumerate(items):
        sp = dict(params)
        sp.setdefault("seed", idx + 1)
        sp["idx"] = idx
        pal = sp.pop("palette", default_pal)
        sec = sp.pop("accent", default_sec if default_sec != pal else pals[(pals.index(pal) + 2) % len(pals)])
        cat = sp.pop("category", category)
        extra_tags = sp.pop("tags", [])
        extra_ont = sp.pop("ontology", [])
        slug_words = [w for w in slug.split("_") if len(w) > 2][:4]
        tags = list(dict.fromkeys([*base_tags, *slug_words, *extra_tags]))
        ont = list(dict.fromkeys([*base_ont, *extra_ont]))
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "category": cat,
            "palette": pal,
            "accent": sec,
            "tags": tags,
            "ontology": ont,
            "arch": arch,
            "params": sp,
        })
    return out


# ===========================================================================
# 850 SCIENTIFICALLY ACCURATE ICON SPECIFICATIONS ACROSS 36 ARCHETYPES
# ===========================================================================

def build_catalog() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []

    # 1. arch_hsc_hierarchy (25 icons)
    specs.extend(_expand_group(
        "hsc_hierarchy", "cells-immune", "slate_blue", "terracotta",
        ["hematopoiesis", "hsc", "stem_cell", "lineage"], ["CL:0000037", "GO:0030097"],
        [
            ("lt_hsc_self_renewal", "Long-Term Hematopoietic Stem Cell Self-Renewal", {"mode": "tree", "tiers": 2, "branch": 2, "self_renew": True, "highlight": 0}),
            ("st_hsc_multipotent_state", "Short-Term Hematopoietic Stem Cell Transition", {"mode": "tree", "tiers": 2, "branch": 3, "self_renew": True, "highlight": 1}),
            ("mpp1_active_progenitor", "Multipotent Progenitor MPP1 Metabolic Activation", {"mode": "tree", "tiers": 3, "branch": 2, "self_renew": False, "highlight": 0}),
            ("mpp2_megakaryocyte_erythroid_bias", "Megakaryocyte-Erythroid Biased MPP2 Progenitor", {"mode": "tree", "tiers": 3, "branch": 2, "highlight": 1, "accent": "terracotta"}),
            ("mpp3_myeloid_biased_progenitor", "Myeloid-Biased MPP3 Hematopoietic Progenitor", {"mode": "tree", "tiers": 3, "branch": 2, "highlight": 2, "accent": "muted_ochre"}),
            ("mpp4_lymphoid_primed_progenitor", "Lymphoid-Primed Multipotent Progenitor MPP4", {"mode": "tree", "tiers": 3, "branch": 2, "highlight": 3, "accent": "dusty_plum"}),
            ("cmp_common_myeloid_progenitor", "Common Myeloid Progenitor CMP Branching", {"mode": "tree", "tiers": 3, "branch": 3, "highlight": 0, "palette": "muted_ochre", "accent": "terracotta"}),
            ("clp_common_lymphoid_progenitor", "Common Lymphoid Progenitor CLP Lineage", {"mode": "tree", "tiers": 3, "branch": 3, "highlight": 2, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("gmp_granulocyte_monocyte_progenitor", "Granulocyte-Monocyte Progenitor GMP", {"mode": "tree", "tiers": 3, "branch": 2, "highlight": 1, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("mep_megakaryocyte_erythroid_progenitor", "Megakaryocyte-Erythroid Progenitor MEP", {"mode": "tree", "tiers": 3, "branch": 2, "highlight": 0, "palette": "terracotta", "accent": "muted_ochre"}),
            ("mdp_monocyte_dendritic_progenitor", "Monocyte-Dendritic Cell Progenitor MDP", {"mode": "tree", "tiers": 2, "branch": 2, "highlight": 1, "palette": "sage_teal"}),
            ("cdp_common_dendritic_progenitor", "Common Dendritic Cell Progenitor CDP", {"mode": "tree", "tiers": 2, "branch": 3, "highlight": 2, "palette": "dusty_plum"}),
            ("etp_early_thymic_progenitor", "Early Thymic T-Lineage Progenitor ETP", {"mode": "tree", "tiers": 2, "branch": 2, "highlight": 0, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("pre_pro_b_lymphoid_progenitor", "Pre-Pro-B Lymphoid Committed Progenitor", {"mode": "tree", "tiers": 3, "branch": 3, "highlight": 1, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("hsc_asymmetric_fate_division", "HSC Asymmetric Mitotic Fate Division", {"mode": "asymmetric", "palette": "slate_blue", "accent": "terracotta"}),
            ("hsc_symmetric_self_renewal_division", "HSC Symmetric Self-Renewal Division", {"mode": "asymmetric", "palette": "sage_teal", "accent": "slate_blue"}),
            ("hsc_symmetric_differentiation_division", "HSC Symmetric Differentiation Commitment", {"mode": "asymmetric", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("hsc_g0_quiescence_dormancy", "Dormant G0 Quiescent Hematopoietic Stem Cell", {"mode": "radial", "highlight": 0, "palette": "slate_blue", "accent": "sage_teal"}),
            ("hsc_peripheral_mobilization_egress", "HSC Peripheral Blood Mobilization Egress", {"mode": "radial", "highlight": 1, "palette": "sage_teal", "accent": "terracotta"}),
            ("hsc_marrow_homing_engraftment", "Transplanted HSC Marrow Homing Engraftment", {"mode": "radial", "highlight": 2, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("agm_hemogenic_endothelium_budding", "AGM Hemogenic Endothelium HSC Emergence", {"mode": "asymmetric", "palette": "terracotta", "accent": "slate_blue"}),
            ("fetal_liver_hsc_expansion", "Fetal Liver Hematopoietic Stem Cell Expansion", {"mode": "radial", "highlight": 3, "palette": "terracotta", "accent": "muted_ochre"}),
            ("yolk_sac_primitive_hematopoiesis", "Yolk Sac Primitive Blood Island Hematopoiesis", {"mode": "radial", "highlight": 0, "palette": "muted_ochre", "accent": "terracotta"}),
            ("emergency_myelopoiesis_stress_tree", "Emergency Stress Myelopoiesis Lineage Shift", {"mode": "tree", "tiers": 3, "branch": 3, "highlight": 4, "palette": "terracotta", "accent": "slate_blue"}),
            ("clonal_hsc_competition_dominance", "Clonal HSC Fitness Competition Dominance", {"mode": "radial", "highlight": 1, "palette": "dusty_plum", "accent": "terracotta"}),
        ],
    ))

    # 2. arch_marrow_niche (24 icons)
    specs.extend(_expand_group(
        "marrow_niche", "animals-anatomy", "muted_ochre", "slate_blue",
        ["bone_marrow", "niche", "stroma", "hsc"], ["UBERON:0002371", "GO:0030097"],
        [
            ("endosteal_osteoblastic_hsc_niche", "Endosteal Osteoblastic HSC Quiescence Niche", {"niche": "endosteal"}),
            ("arteriolar_ng2_perivascular_niche", "Arteriolar NG2+ Perivascular HSC Niche", {"niche": "sinusoidal", "palette": "terracotta", "accent": "slate_blue"}),
            ("sinusoidal_lepr_car_cell_niche", "Sinusoidal LepR+ CAR Stromal Cell Niche", {"niche": "sinusoidal", "palette": "slate_blue", "accent": "sage_teal"}),
            ("cxcl12_cxcr4_marrow_retention", "CXCL12-CXCR4 Stem Cell Marrow Retention Axis", {"niche": "endosteal", "palette": "sage_teal", "accent": "slate_blue"}),
            ("scf_ckit_perivascular_maintenance", "Stem Cell Factor c-KIT Perivascular Maintenance", {"niche": "sinusoidal", "palette": "muted_ochre", "accent": "terracotta"}),
            ("tpo_mpl_endosteal_quiescence", "Thrombopoietin-MPL Endosteal Quiescence", {"niche": "endosteal", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("hypoxic_endosteal_marrow_zone", "Hypoxic Low-Oxygen Endosteal Marrow Zone", {"niche": "endosteal", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("yellow_adipocytic_bone_marrow", "Yellow Adipocyte-Rich Fatty Bone Marrow", {"niche": "trabecular", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("red_active_hematopoietic_marrow", "Red Active Hematopoietic Bone Marrow", {"niche": "trabecular", "palette": "terracotta", "accent": "muted_ochre"}),
            ("marrow_sinusoid_transendothelial_egress", "Bone Marrow Sinusoid Transendothelial Cell Egress", {"niche": "sinusoidal", "palette": "sage_teal", "accent": "terracotta"}),
            ("osteoblast_n_cadherin_adherens_niche", "Osteoblast Adherens Junction HSC Docking", {"niche": "endosteal", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("sympathetic_nerve_circadian_egress", "Sympathetic Nerve Circadian HSC Mobilization", {"niche": "endosteal", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("megakaryocyte_cxcl4_hsc_quiescence", "Megakaryocyte CXCL4-TGFb HSC Quiescence Niche", {"niche": "sinusoidal", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("gcsf_protease_mobilization_release", "G-CSF Proteolytic Cleavage HSC Mobilization", {"niche": "endosteal", "palette": "terracotta", "accent": "sage_teal"}),
            ("myelofibrosis_reticulin_collagen_niche", "Myelofibrosis Dense Reticulin Collagen Marrow", {"niche": "trabecular", "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("trabecular_spongy_bone_marrow_cavity", "Trabecular Spongy Bone Marrow Microcavity", {"niche": "trabecular", "palette": "muted_ochre", "accent": "terracotta"}),
            ("vegfa_sinusoidal_regeneration_niche", "VEGF-A Post-Irradiation Sinusoidal Regeneration", {"niche": "sinusoidal", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("tgf_beta_dormancy_endosteal_niche", "TGF-Beta Latent Endosteal Dormancy Niche", {"niche": "endosteal", "palette": "slate_blue", "accent": "terracotta"}),
            ("notch_jagged1_osteoblast_contact", "Notch-Jagged1 Endosteal Osteoblast Contact", {"niche": "endosteal", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("angiopoietin1_tie2_niche_adhesion", "Angiopoietin-1 Tie2 HSC Niche Adhesion", {"niche": "sinusoidal", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("osteopontin_negative_niche_regulator", "Osteopontin Endosteal Proliferation Brake", {"niche": "endosteal", "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("aplastic_hypocellular_marrow_space", "Aplastic Hypocellular Empty Marrow Space", {"niche": "trabecular", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("hypercellular_packed_marrow_biopsy", "Hypercellular Packed Bone Marrow Space", {"niche": "trabecular", "palette": "dusty_plum", "accent": "terracotta"}),
            ("chimeric_donor_marrow_reconstitution", "Allogeneic Donor Marrow Niche Reconstitution", {"niche": "sinusoidal", "palette": "sage_teal", "accent": "slate_blue"}),
        ],
    ))

    # 3. arch_erythropoiesis (24 icons)
    specs.extend(_expand_group(
        "erythropoiesis", "cells-immune", "terracotta", "dusty_plum",
        ["erythropoiesis", "erythroblast", "rbc", "maturation"], ["GO:0030218", "CL:0000765"],
        [
            ("bfu_e_burst_forming_erythroid", "Burst-Forming Unit Erythroid BFU-E", {"stage": "cell", "cell_r": 32, "nuc_r": 21, "clumps": 3, "nucleoli": 2, "palette": "slate_blue"}),
            ("cfu_e_colony_forming_erythroid", "Colony-Forming Unit Erythroid CFU-E", {"stage": "cell", "cell_r": 30, "nuc_r": 19, "clumps": 4, "nucleoli": 2, "palette": "dusty_plum"}),
            ("proerythroblast_pronormoblast", "Proerythroblast Pronormoblast Stage", {"stage": "cell", "cell_r": 31, "nuc_r": 20, "clumps": 4, "nucleoli": 2, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("basophilic_erythroblast_stage", "Basophilic Erythroblast Ribosome-Rich Stage", {"stage": "cell", "cell_r": 28, "nuc_r": 17, "clumps": 6, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("polychromatophilic_erythroblast", "Polychromatophilic Erythroblast Hemoglobinizing", {"stage": "cell", "cell_r": 26, "nuc_r": 14, "clumps": 7, "palette": "dusty_plum", "accent": "terracotta"}),
            ("orthochromatic_erythroblast_pyknotic", "Orthochromatic Erythroblast Pyknotic Nucleus", {"stage": "cell", "cell_r": 25, "nuc_r": 10, "ecc": 8, "clumps": 5, "palette": "terracotta", "accent": "dusty_plum"}),
            ("erythroblast_pyrenocyte_enucleation", "Orthochromatic Erythroblast Pyrenocyte Enucleation", {"stage": "enucleation"}),
            ("actin_myosin_contractile_enucleation", "Actomyosin Contractile Ring Enucleation", {"stage": "enucleation", "palette": "terracotta", "accent": "sage_teal"}),
            ("nascent_multilobular_reticulocyte", "Nascent Marrow Multilobular Reticulocyte", {"stage": "reticulocyte", "palette": "terracotta", "accent": "slate_blue"}),
            ("circulating_rna_mesh_reticulocyte", "Circulating Peripheral Blood Reticulocyte", {"stage": "reticulocyte", "palette": "terracotta", "accent": "dusty_plum"}),
            ("erythroblastic_island_rosette", "Bone Marrow Erythroblastic Island Macrophage Rosette", {"stage": "island"}),
            ("pyrenocyte_macrophage_engulfment", "Central Macrophage Pyrenocyte Phagocytosis", {"stage": "island", "palette": "terracotta", "accent": "sage_teal"}),
            ("epo_epor_erythroid_survival_burst", "Erythropoietin-EPOR Erythroid Survival", {"stage": "cell", "cell_r": 29, "nuc_r": 15, "clumps": 5, "palette": "terracotta", "accent": "muted_ochre"}),
            ("transferrin_iron_erythroblast_uptake", "Transferrin-Iron Erythroblast Heme Synthesis", {"stage": "cell", "cell_r": 27, "nuc_r": 13, "clumps": 6, "palette": "muted_ochre", "accent": "terracotta"}),
            ("reticulocyte_mitophagy_organelle_clear", "Reticulocyte Mitophagy Organelle Clearance", {"stage": "reticulocyte", "palette": "sage_teal", "accent": "terracotta"}),
            ("fetal_to_adult_globin_switch", "Fetal Gamma to Adult Beta Globin Switch", {"stage": "cell", "cell_r": 26, "nuc_r": 11, "ecc": 5, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("splenic_stress_erythropoiesis", "Extramedullary Splenic Stress Erythropoiesis", {"stage": "island", "palette": "terracotta", "accent": "muted_ochre"}),
            ("ineffective_erythropoiesis_apoptosis", "Ineffective Erythropoiesis Marrow Apoptosis", {"stage": "cell", "cell_r": 28, "nuc_r": 16, "ecc": -5, "clumps": 8, "palette": "lab_graphite", "accent": "terracotta"}),
            ("megaloblastic_nuclear_cytoplasm_async", "Megaloblastic Maturation Asynchrony Erythroblast", {"stage": "cell", "cell_r": 35, "nuc_r": 22, "clumps": 3, "palette": "dusty_plum", "accent": "terracotta"}),
            ("ringed_sideroblast_iron_mitochondria", "Ringed Sideroblast Perinuclear Iron Mitochondria", {"stage": "cell", "cell_r": 28, "nuc_r": 13, "iron_ring": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("nucleated_rbc_peripheral_release", "Nucleated Red Blood Cell Peripheral Release", {"stage": "cell", "cell_r": 25, "nuc_r": 9.5, "ecc": 6, "clumps": 4, "palette": "terracotta", "accent": "lab_graphite"}),
            ("polychromasia_shift_reticulocyte", "Stress Polychromatic Shift Reticulocyte", {"stage": "reticulocyte", "palette": "dusty_plum", "accent": "terracotta"}),
            ("dyserythropoietic_binucleate_erythroblast", "Dyserythropoietic Multinucleate Erythroblast", {"stage": "enucleation", "palette": "dusty_plum", "accent": "terracotta"}),
            ("senescent_erythrocyte_clearance_island", "Senescent Erythrocyte Macrophage Clearance", {"stage": "island", "palette": "terracotta", "accent": "lab_graphite"}),
        ],
    ))

    # 4. arch_clonal_heme_dna (23 icons — USES svg_kit.bdna_helix)
    specs.extend(_expand_group(
        "clonal_heme_dna", "dna-rna-crispr", "slate_blue", "terracotta",
        ["clonal_hematopoiesis", "translocation", "dna", "hematology_genetics"], ["SO:0000199", "GO:0006281"],
        [
            ("bcr_abl1_philadelphia_t9_22", "BCR-ABL1 t(9;22) Philadelphia Translocation", {"mode": "translocation"}),
            ("pml_rara_apl_t15_17", "PML-RARA t(15;17) Acute Promyelocytic Fusion", {"mode": "translocation", "palette": "dusty_plum", "accent": "terracotta"}),
            ("runx1_runx1t1_t8_21", "RUNX1-RUNX1T1 t(8;21) Core-Binding Factor Fusion", {"mode": "translocation", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("cbfb_myh11_inv16_rearrangement", "CBFB-MYH11 inv(16) Chromosomal Inversion", {"mode": "inversion", "palette": "slate_blue", "accent": "sage_teal"}),
            ("jak2_v617f_mpn_point_mutation", "JAK2 V617F Myeloproliferative Point Mutation", {"mode": "point_mutation", "palette": "terracotta", "accent": "muted_ochre"}),
            ("calr_exon9_frameshift_indel", "CALR Exon 9 Frameshift Insertion-Deletion", {"mode": "deletion", "itd": True, "palette": "muted_ochre", "accent": "terracotta"}),
            ("mpl_w515l_thrombopoietin_mutation", "MPL W515L Thrombopoietin Receptor Mutation", {"mode": "point_mutation", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("dnmt3a_chip_epigenetic_clone", "DNMT3A Clonal Hematopoiesis Epigenetic Mutation", {"mode": "point_mutation", "palette": "slate_blue", "accent": "sage_teal"}),
            ("tet2_loss_of_function_chip", "TET2 Demethylase Loss-of-Function CHIP Clone", {"mode": "deletion", "palette": "sage_teal", "accent": "terracotta"}),
            ("asxl1_chromatin_truncation_chip", "ASXL1 Chromatin Modifier Truncation Mutation", {"mode": "deletion", "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("sf3b1_spliceosome_sideroblast_locus", "SF3B1 Spliceosome Ringed Sideroblast Mutation", {"mode": "point_mutation", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("npm1_exon12_cytoplasmic_insertion", "NPM1 Exon 12 Nucleophosmin Insertion", {"mode": "deletion", "itd": True, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("flt3_itd_tandem_duplication", "FLT3-ITD Internal Tandem Duplication", {"mode": "deletion", "itd": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("tp53_del17p_high_risk_lesion", "TP53 del(17p) High-Risk Hematologic Deletion", {"mode": "deletion", "palette": "terracotta", "accent": "lab_graphite"}),
            ("myc_igh_t8_14_burkitt_translocation", "MYC-IGH t(8;14) Burkitt Lymphoma Translocation", {"mode": "translocation", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("bcl2_igh_t14_18_follicular_fusion", "BCL2-IGH t(14;18) Follicular Translocation", {"mode": "translocation", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("ccnd1_igh_t11_14_mantle_fusion", "CCND1-IGH t(11;14) Mantle Cell Translocation", {"mode": "translocation", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("hbb_glu6val_sickle_point_mutation", "HBB Glu6Val Sickle Cell Point Mutation", {"mode": "point_mutation", "palette": "terracotta", "accent": "dusty_plum"}),
            ("hba_alpha_thalassemia_gene_deletion", "HBA1/HBA2 Alpha-Thalassemia Locus Deletion", {"mode": "deletion", "palette": "terracotta", "accent": "muted_ochre"}),
            ("f8_intron22_inversion_hemophilia_a", "Factor VIII Intron 22 Inversion Hemophilia A", {"mode": "inversion", "palette": "terracotta", "accent": "slate_blue"}),
            ("f5_r506q_factor_v_leiden_locus", "Factor V Leiden R506Q Thrombophilia Variant", {"mode": "point_mutation", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("serpinc1_antithrombin_deficiency_gene", "SERPINC1 Antithrombin Deficiency Gene Lesion", {"mode": "deletion", "palette": "sage_teal", "accent": "slate_blue"}),
            ("kmt2a_11q23_mll_rearrangement", "KMT2A 11q23 Chromosomal Rearrangement", {"mode": "translocation", "palette": "lab_graphite", "accent": "terracotta"}),
        ],
    ))

    # 5. arch_rbc_biconcave (24 icons)
    specs.extend(_expand_group(
        "rbc_biconcave", "cells-immune", "terracotta", "slate_blue",
        ["erythrocyte", "rbc", "biconcave", "hemoglobin"], ["CL:0000232", "GO:0015671"],
        [
            ("normocyte_biconcave_top_view", "Normal Biconcave Erythrocyte Top View", {"view": "disc", "r": 34}),
            ("erythrocyte_biconcave_cross_section", "Biconcave Erythrocyte Sagittal Cross-Section", {"view": "cross_section"}),
            ("rbc_capillary_parachute_folding", "Erythrocyte Capillary Parachute Folding", {"view": "parachute"}),
            ("rbc_shear_tank_treading_motion", "Shear-Aligned Tank-Treading Erythrocyte", {"view": "parachute", "palette": "terracotta", "accent": "muted_ochre"}),
            ("rbc_band3_chloride_bicarbonate_shift", "Band 3 Hamburger Chloride-Bicarbonate Shift", {"view": "cross_section", "palette": "terracotta", "accent": "sage_teal"}),
            ("rbc_spectrin_ankyrin_hexagonal_mesh", "Spectrin-Actin-Ankyrin Erythrocyte Cytoskeleton", {"view": "spectrin"}),
            ("rbc_23_bpg_allosteric_modulation", "2,3-BPG Allosteric Oxygen Unloading RBC", {"view": "disc", "r": 33, "gas": True, "accent": "muted_ochre"}),
            ("oxyhemoglobin_arterial_erythrocyte", "Oxygenated Arterial Oxyhemoglobin RBC", {"view": "disc", "r": 35, "gas": True, "accent": "sage_teal"}),
            ("deoxyhemoglobin_venous_erythrocyte", "Deoxygenated Venous Deoxyhemoglobin RBC", {"view": "disc", "r": 34, "gas": True, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("methemoglobin_fe3_oxidized_rbc", "Oxidized Fe3+ Methemoglobin Erythrocyte", {"view": "disc", "r": 33, "palette": "lab_graphite", "accent": "terracotta"}),
            ("carboxyhemoglobin_co_bound_rbc", "Carbon Monoxide Carboxyhemoglobin RBC", {"view": "disc", "r": 35, "gas": True, "palette": "terracotta", "accent": "dusty_plum"}),
            ("glycated_hba1c_erythrocyte", "Glycated Hemoglobin HbA1c Erythrocyte", {"view": "disc", "r": 33, "palette": "terracotta", "accent": "muted_ochre"}),
            ("rbc_hypotonic_osmotic_swelling", "Hypotonic Osmotic Swelling Erythrocyte", {"view": "cross_section", "palette": "terracotta", "accent": "slate_blue"}),
            ("rbc_hypertonic_osmotic_shrinkage", "Hypertonic Osmotic Dehydration Erythrocyte", {"view": "cross_section", "palette": "muted_ochre", "accent": "terracotta"}),
            ("intravascular_hemolysis_ghost_cell", "Intravascular Hemolysis Erythrocyte Ghost", {"view": "spectrin", "palette": "lab_graphite", "accent": "terracotta"}),
            ("extravascular_splenic_rbc_clearance", "Extravascular Macrophage RBC Clearance", {"view": "disc", "r": 30, "palette": "terracotta", "accent": "sage_teal"}),
            ("rbc_s_nitrosohemoglobin_no_delivery", "S-Nitrosohemoglobin Hypoxic NO Delivery", {"view": "disc", "r": 34, "gas": True, "accent": "slate_blue"}),
            ("rbc_shear_induced_atp_release", "Shear-Induced Erythrocyte ATP Vasodilation", {"view": "parachute", "palette": "terracotta", "accent": "sage_teal"}),
            ("fetal_hbf_neonatal_erythrocyte", "Fetal Hemoglobin HbF Neonatal Erythrocyte", {"view": "disc", "r": 36, "palette": "terracotta", "accent": "dusty_plum"}),
            ("macrocyte_large_mcv_erythrocyte", "Macrocytic High-MCV Erythrocyte", {"view": "disc", "r": 38, "palette": "terracotta", "accent": "muted_ochre"}),
            ("microcyte_hypochromic_iron_deficiency", "Microcytic Hypochromic Iron-Deficiency RBC", {"view": "disc", "r": 25, "palette": "terracotta", "accent": "lab_graphite"}),
            ("rbc_band41_glycophorin_junction", "Protein 4.1-Glycophorin C Membrane Complex", {"view": "spectrin", "palette": "terracotta", "accent": "muted_ochre"}),
            ("rbc_g6pd_nadph_antioxidant_defense", "G6PD Pentose Phosphate Antioxidant RBC", {"view": "spectrin", "palette": "sage_teal", "accent": "terracotta"}),
            ("rbc_pyruvate_kinase_atp_glycolysis", "Pyruvate Kinase Erythrocyte ATP Glycolysis", {"view": "cross_section", "palette": "sage_teal", "accent": "muted_ochre"}),
        ],
    ))

    # 6. arch_rbc_poikilocyte (26 icons)
    specs.extend(_expand_group(
        "rbc_poikilocyte", "cells-immune", "terracotta", "slate_blue",
        ["poikilocyte", "rbc_morphology", "anemia", "smear"], ["CL:0000232", "HP:0004447"],
        [
            ("sickle_cell_drepanocyte", "Sickle Cell Drepanocyte Crescent Morphology", {"shape": "sickle"}),
            ("irreversibly_sickled_hbs_polymer_cell", "Irreversibly Sickled Cell with HbS Polymer Fibers", {"shape": "sickle", "fibers": True, "accent": "dusty_plum"}),
            ("hereditary_spherocyte_microspherocyte", "Hereditary Microspherocyte Loss of Pallor", {"shape": "spherocyte", "r": 24}),
            ("autoimmune_warm_igg_spherocyte", "Autoimmune Hemolytic Warm IgG Spherocyte", {"shape": "spherocyte", "r": 27, "accent": "dusty_plum"}),
            ("target_cell_codocyte_thalassemia", "Target Cell Codocyte Bullseye Morphology", {"shape": "target"}),
            ("target_cell_liver_cholestasis", "Cholestatic Liver Disease Target Codocyte", {"shape": "target", "accent": "muted_ochre"}),
            ("schistocyte_helmet_fragment_tma", "Schistocyte Helmet Fragment Microangiopathy", {"shape": "schistocyte"}),
            ("schistocyte_triangular_fibrin_shear", "Triangular Schistocyte Fibrin-Strand Shearing", {"shape": "schistocyte", "accent": "muted_ochre"}),
            ("acanthocyte_spur_cell_abetalipoprotein", "Acanthocyte Irregular Thorny Spur Cell", {"shape": "acanthocyte"}),
            ("acanthocyte_cirrhosis_spur_cell", "Severe Cirrhosis Acanthocyte Spur Cell", {"shape": "acanthocyte", "accent": "muted_ochre"}),
            ("echinocyte_burr_cell_uremia", "Echinocyte Uniform Scalloped Burr Cell", {"shape": "echinocyte"}),
            ("echinocyte_atp_depletion_crenation", "ATP-Depleted Crenated Echinocyte", {"shape": "echinocyte", "accent": "sage_teal"}),
            ("elliptocyte_hereditary_ovalocyte", "Hereditary Elliptocyte Spectrin Dimer Defect", {"shape": "oval", "rx": 38, "ry": 17}),
            ("pencil_cigar_cell_iron_deficiency", "Iron-Deficiency Pencil Cigar Erythrocyte", {"shape": "oval", "rx": 40, "ry": 12, "accent": "lab_graphite"}),
            ("macro_ovalocyte_megaloblastic_b12", "Megaloblastic B12-Deficiency Macro-Ovalocyte", {"shape": "oval", "rx": 39, "ry": 24, "accent": "dusty_plum"}),
            ("stomatocyte_slit_mouth_cell", "Hereditary Stomatocyte Slit-Mouth Pallor", {"shape": "stomatocyte"}),
            ("stomatocyte_alcohol_rh_null", "Acquired Rh-Null / Alcohol Stomatocyte", {"shape": "stomatocyte", "accent": "muted_ochre"}),
            ("dacrocyte_teardrop_myelofibrosis", "Dacrocyte Teardrop Cell Marrow Fibrosis", {"shape": "dacrocyte"}),
            ("dacrocyte_extramedullary_infiltration", "Myelophthisic Teardrop Dacrocyte", {"shape": "dacrocyte", "accent": "dusty_plum"}),
            ("bite_cell_degmacyte_g6pd", "G6PD Deficiency Bite Cell Degmacyte", {"shape": "bite"}),
            ("blister_cell_eccentrocyte_oxidative", "Oxidative Hemolysis Blister Eccentrocyte", {"shape": "bite", "accent": "muted_ochre"}),
            ("keratocyte_horned_blister_rupture", "Keratocyte Horned Ruptured Blister Cell", {"shape": "schistocyte", "accent": "sage_teal"}),
            ("pyropoikilocyte_thermal_fragment", "Hereditary Pyropoikilocyte Thermal Fragment", {"shape": "acanthocyte", "accent": "dusty_plum"}),
            ("hypochromic_annulocyte_thin_rim", "Severe Hypochromic Annulocyte Thin Rim", {"shape": "target", "palette": "terracotta", "accent": "lab_graphite"}),
            ("sickle_vaso_occlusion_capillary_plug", "Sickled Erythrocyte Vaso-Occlusive Plug", {"shape": "sickle", "fibers": True, "palette": "terracotta", "accent": "lab_graphite"}),
            ("xerocyte_dehydrated_piezo1_rbc", "Hereditary Xerocyte Dehydrated Piezo1 RBC", {"shape": "stomatocyte", "accent": "sage_teal"}),
        ],
    ))

    # 7. arch_rbc_inclusions (22 icons)
    specs.extend(_expand_group(
        "rbc_inclusions", "cells-immune", "terracotta", "dusty_plum",
        ["rbc_inclusion", "smear", "hematology_pathology"], ["CL:0000232", "HP:0001877"],
        [
            ("howell_jolly_body_asplenia", "Howell-Jolly Nuclear Remnant Asplenia", {"kind": "howell_jolly"}),
            ("howell_jolly_multiple_post_splenectomy", "Multiple Howell-Jolly Bodies Post-Splenectomy", {"kind": "howell_jolly", "accent": "slate_blue"}),
            ("heinz_bodies_denatured_globin_g6pd", "Heinz Bodies Denatured Globin G6PD", {"kind": "heinz", "accent": "slate_blue"}),
            ("heinz_bodies_unstable_hemoglobin", "Unstable Hemoglobin Membrane Heinz Bodies", {"kind": "heinz", "accent": "dusty_plum"}),
            ("basophilic_stippling_coarse_lead", "Coarse Basophilic Stippling Lead Poisoning", {"kind": "stippling", "n_dots": 14, "r_dot": 2.4, "accent": "slate_blue"}),
            ("basophilic_stippling_fine_thalassemia", "Fine Basophilic Stippling Thalassemia Trait", {"kind": "stippling", "n_dots": 18, "r_dot": 1.6, "accent": "dusty_plum"}),
            ("pappenheimer_siderotic_iron_granules", "Pappenheimer Siderotic Iron Granules", {"kind": "stippling", "n_dots": 9, "r_dot": 2.1, "accent": "sage_teal"}),
            ("cabot_ring_mitotic_spindle_remnant", "Cabot Ring Figure-Eight Mitotic Remnant", {"kind": "cabot"}),
            ("rouleaux_coin_stack_myeloma", "Rouleaux Erythrocyte Coin-Stack Paraprotein", {"kind": "rouleaux", "n_stack": 5}),
            ("rouleaux_branching_hyperviscosity", "Branching Rouleaux Hyperviscosity Stack", {"kind": "rouleaux", "n_stack": 4, "branch": True, "accent": "slate_blue"}),
            ("cold_autoagglutination_clump", "Cold Agglutinin Irregular RBC Clumping", {"kind": "agglutination", "accent": "slate_blue"}),
            ("warm_autoimmune_microagglutinate", "Warm Autoimmune RBC Microagglutinate", {"kind": "agglutination", "accent": "dusty_plum"}),
            ("malaria_ring_trophozoite_rbc", "Plasmodium Ring-Form Trophozoite in RBC", {"kind": "malaria", "category": "viruses-microbes", "accent": "dusty_plum"}),
            ("malaria_double_chromatin_ring", "Double-Chromatin Malaria Ring Infection", {"kind": "malaria", "category": "viruses-microbes", "accent": "slate_blue"}),
            ("babesia_maltese_cross_tetrad_rbc", "Babesia Maltese Cross Tetrad in RBC", {"kind": "tetrad", "category": "viruses-microbes", "accent": "dusty_plum"}),
            ("bartonella_adherent_erythrocytic_rods", "Erythrocyte-Adherent Hemotropic Bacilli", {"kind": "stippling", "category": "viruses-microbes", "n_dots": 11, "r_dot": 1.9, "accent": "sage_teal"}),
            ("hemoglobin_c_hexagonal_crystal", "Hemoglobin C Hexagonal Intra-RBC Crystal", {"kind": "crystal", "accent": "muted_ochre"}),
            ("hemoglobin_sc_glove_crystal", "Hemoglobin SC Washington-Monument Crystal", {"kind": "crystal", "accent": "dusty_plum"}),
            ("siderocyte_prussian_blue_iron_rbc", "Siderocyte Non-Heme Iron Granules", {"kind": "stippling", "n_dots": 7, "r_dot": 2.3, "accent": "slate_blue"}),
            ("heinz_body_splenic_pitting_excision", "Splenic Pitting of Heinz Body Inclusion", {"kind": "heinz", "accent": "sage_teal"}),
            ("cabot_ring_mds_dyserythropoiesis", "MDS Dyserythropoietic Cabot Ring", {"kind": "cabot", "accent": "slate_blue"}),
            ("rouleaux_esr_inflammatory_fibrinogen", "High-Fibrinogen Inflammatory Rouleaux", {"kind": "rouleaux", "n_stack": 5, "accent": "muted_ochre"}),
        ],
    ))

    # 8. arch_hemoglobin_curve (24 icons)
    specs.extend(_expand_group(
        "hemoglobin_curve", "proteins-molecules", "slate_blue", "terracotta",
        ["hemoglobin", "oxygen_dissociation", "bohr_effect", "gas_transport"], ["GO:0015671", "PR:000008496"],
        [
            ("hba_standard_o2_dissociation_sigmoid", "Adult HbA Oxygen Dissociation Sigmoid P50=27", {"mode": "sigmoid", "p50": 27.0, "hill_n": 2.7}),
            ("bohr_effect_right_shift_acidosis", "Bohr Effect Right Shift Acidosis High CO2", {"mode": "sigmoid", "p50": 40.0, "hill_n": 2.7}),
            ("alkalosis_left_shift_o2_affinity", "Alkalosis Low-CO2 Left-Shifted O2 Curve", {"mode": "sigmoid", "p50": 18.0, "hill_n": 2.7, "accent": "sage_teal"}),
            ("fetal_hbf_left_shifted_placental", "Fetal HbF Left-Shifted Placental Transfer Curve", {"mode": "sigmoid", "p50": 19.0, "hill_n": 2.6, "accent": "dusty_plum"}),
            ("myoglobin_hyperbolic_muscle_curve", "Myoglobin Monomeric Hyperbolic O2 Curve", {"mode": "sigmoid", "p50": 5.0, "hill_n": 1.0, "accent": "muted_ochre"}),
            ("high_23_bpg_right_shift_unloading", "Elevated 2,3-BPG Right-Shift Tissue Unloading", {"mode": "sigmoid", "p50": 37.0, "hill_n": 2.7, "accent": "terracotta"}),
            ("stored_blood_low_23_bpg_left_shift", "Stored Blood 2,3-BPG Depletion Left Shift", {"mode": "sigmoid", "p50": 17.0, "hill_n": 2.7, "accent": "slate_blue"}),
            ("methemoglobinemia_left_shift_ceiling", "Methemoglobinemia Left Shift & Reduced O2 Ceiling", {"mode": "sigmoid", "p50": 16.0, "hill_n": 2.1, "ceiling": 0.65, "accent": "lab_graphite"}),
            ("carbon_monoxide_cohb_left_ceiling", "Carbon Monoxide COHb Left Shift & Half Capacity", {"mode": "sigmoid", "p50": 14.0, "hill_n": 1.9, "ceiling": 0.55, "accent": "terracotta"}),
            ("high_altitude_acclimatization_shift", "High-Altitude 2,3-BPG Acclimatization Shift", {"mode": "sigmoid", "p50": 35.0, "hill_n": 2.7, "accent": "muted_ochre"}),
            ("hyperthermia_fever_right_shift", "Hyperthermia Fever Right-Shifted O2 Unloading", {"mode": "sigmoid", "p50": 39.0, "hill_n": 2.6, "accent": "terracotta"}),
            ("hypothermia_cold_left_shift", "Hypothermia Left-Shifted High O2 Affinity", {"mode": "sigmoid", "p50": 16.5, "hill_n": 2.8, "accent": "slate_blue"}),
            ("sickle_hbs_right_shifted_curve", "Sickle HbS Low-Affinity Right-Shifted Curve", {"mode": "sigmoid", "p50": 42.0, "hill_n": 2.5, "accent": "dusty_plum"}),
            ("hemoglobin_a2_b2_tetramer_4_hemes", "Hemoglobin Alpha2-Beta2 Tetramer with Four Hemes", {"mode": "tetramer"}),
            ("hemoglobin_t_state_tense_deoxy", "Hemoglobin Tense T-State Deoxy Conformation", {"mode": "tetramer", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("hemoglobin_r_state_relaxed_oxy", "Hemoglobin Relaxed R-State Oxy Conformation", {"mode": "tetramer", "palette": "terracotta", "accent": "sage_teal"}),
            ("fetal_hbf_alpha2_gamma2_tetramer", "Fetal HbF Alpha2-Gamma2 Tetramer Structure", {"mode": "tetramer", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("haldane_effect_co2_unloading_curve", "Haldane Effect Pulmonary CO2 Unloading Curve", {"mode": "sigmoid", "p50": 32.0, "hill_n": 2.2, "accent": "sage_teal"}),
            ("anemia_normal_sat_low_content", "Anemia Reduced Total O2 Content Ceiling", {"mode": "sigmoid", "p50": 27.5, "hill_n": 2.7, "ceiling": 0.62, "accent": "muted_ochre"}),
            ("polycythemia_high_o2_capacity", "Polycythemia Elevated O2 Carrying Curve", {"mode": "sigmoid", "p50": 28.0, "hill_n": 2.8, "ceiling": 1.0, "palette": "terracotta", "accent": "muted_ochre"}),
            ("sulfhemoglobin_low_affinity_curve", "Sulfhemoglobin Right-Shifted Cyanosis Curve", {"mode": "sigmoid", "p50": 52.0, "hill_n": 2.3, "ceiling": 0.78, "accent": "sage_teal"}),
            ("cyanide_histotoxic_venous_flat_o2", "Histotoxic Hypoxia Impaired Tissue O2 Extraction", {"mode": "sigmoid", "p50": 26.0, "hill_n": 2.7, "ceiling": 0.92, "accent": "lab_graphite"}),
            ("capillary_venous_pvo2_extraction", "Mixed Venous PvO2 40 mmHg Reserve Point", {"mode": "sigmoid", "p50": 29.0, "hill_n": 2.7, "accent": "dusty_plum"}),
            ("carbaminohemoglobin_co2_tetramer", "Carbaminohemoglobin N-Terminal CO2 Adduct", {"mode": "tetramer", "palette": "muted_ochre", "accent": "slate_blue"}),
        ],
    ))

    # 9. arch_blood_typing (24 icons)
    specs.extend(_expand_group(
        "blood_typing", "clinical-medical", "terracotta", "slate_blue",
        ["blood_typing", "abo", "rhd", "agglutination", "immunohematology"], ["GO:0006955", "CL:0000232"],
        [
            ("blood_type_a_rbc_antigens", "Blood Group Type A Erythrocyte Antigens", {"mode": "antigen_rbc", "antigen": "A", "accent": "slate_blue"}),
            ("blood_type_b_rbc_antigens", "Blood Group Type B Erythrocyte Antigens", {"mode": "antigen_rbc", "antigen": "B", "accent": "muted_ochre"}),
            ("blood_type_ab_codominant_antigens", "Blood Group Type AB Codominant Antigens", {"mode": "antigen_rbc", "antigen": "AB", "accent": "dusty_plum"}),
            ("blood_type_o_h_antigen_universal", "Blood Group Type O H-Antigen Universal Donor", {"mode": "antigen_rbc", "antigen": "O", "accent": "sage_teal"}),
            ("rhd_positive_d_antigen_rbc", "RhD-Positive Erythrocyte D-Antigen", {"mode": "antigen_rbc", "antigen": "Rh", "accent": "terracotta"}),
            ("rhd_negative_d_absent_rbc", "RhD-Negative Erythrocyte Lacking D-Antigen", {"mode": "antigen_rbc", "antigen": "O", "palette": "terracotta", "accent": "lab_graphite"}),
            ("igm_pentamer_abo_agglutination", "Pentameric IgM ABO Erythrocyte Agglutination", {"mode": "igm_lattice"}),
            ("cold_agglutinin_igm_c3d_lattice", "Cold Agglutinin IgM-C3d Erythrocyte Lattice", {"mode": "igm_lattice", "accent": "sage_teal"}),
            ("direct_antiglobulin_test_dat_coombs", "Direct Antiglobulin Test DAT Coombs Bridge", {"mode": "coombs"}),
            ("indirect_antiglobulin_test_iat_screen", "Indirect Antiglobulin Test IAT Antibody Screen", {"mode": "coombs", "accent": "dusty_plum"}),
            ("abo_forward_typing_card_a_pos", "ABO Forward Typing Card Group A Positive", {"mode": "card", "clump_mask": [1, 0, 1, 0]}),
            ("abo_forward_typing_card_b_pos", "ABO Forward Typing Card Group B Positive", {"mode": "card", "clump_mask": [0, 1, 1, 0], "accent": "muted_ochre"}),
            ("abo_forward_typing_card_ab_pos", "ABO Forward Typing Card Group AB Positive", {"mode": "card", "clump_mask": [1, 1, 1, 1], "accent": "dusty_plum"}),
            ("abo_forward_typing_card_o_neg", "ABO Forward Typing Card Group O Negative", {"mode": "card", "clump_mask": [0, 0, 0, 0], "accent": "sage_teal"}),
            ("major_crossmatch_compatible_panel", "Major Crossmatch Compatible Negative Panel", {"mode": "card", "clump_mask": [0, 0, 0, 1], "palette": "sage_teal", "accent": "slate_blue"}),
            ("major_crossmatch_incompatible_clump", "Major Crossmatch Incompatible Agglutination", {"mode": "card", "clump_mask": [1, 1, 0, 1], "palette": "terracotta", "accent": "terracotta"}),
            ("hemolytic_disease_newborn_anti_d", "Hemolytic Disease of Fetus Anti-D IgG", {"mode": "coombs", "palette": "terracotta", "accent": "terracotta"}),
            ("anti_d_immunoglobulin_prophylaxis", "Anti-D Immunoglobulin Maternal Prophylaxis", {"mode": "coombs", "palette": "sage_teal", "accent": "slate_blue"}),
            ("warm_autoimmune_igg_sensitization", "Warm Autoimmune IgG Erythrocyte Sensitization", {"mode": "coombs", "palette": "dusty_plum", "accent": "terracotta"}),
            ("complement_mac_c5b9_rbc_lysis", "Complement C5b-9 Membrane Attack RBC Lysis", {"mode": "igm_lattice", "palette": "terracotta", "accent": "muted_ochre"}),
            ("duffy_fy_chemokine_receptor_antigen", "Duffy Fy(a/b) Blood Group Antigen RBC", {"mode": "antigen_rbc", "antigen": "Rh", "accent": "sage_teal"}),
            ("kell_k1_blood_group_antigen", "Kell K1 Blood Group Erythrocyte Antigen", {"mode": "antigen_rbc", "antigen": "A", "accent": "dusty_plum"}),
            ("kidd_jk_urea_transporter_antigen", "Kidd Jk(a/b) Urea Transporter Blood Group", {"mode": "antigen_rbc", "antigen": "B", "accent": "slate_blue"}),
            ("bombay_oh_h_deficient_phenotype", "Bombay Oh H-Antigen Deficient Phenotype", {"mode": "igm_lattice", "palette": "lab_graphite", "accent": "terracotta"}),
        ],
    ))

    # 10. arch_megakaryocyte (24 icons)
    specs.extend(_expand_group(
        "megakaryocyte", "cells-immune", "dusty_plum", "muted_ochre",
        ["megakaryocyte", "proplatelet", "thrombopoiesis", "marrow"], ["CL:0000556", "GO:0030219"],
        [
            ("megakaryoblast_2n_diploid", "Megakaryoblast 2N Diploid Precursor", {"mode": "polyploid", "lobes": 2, "palette": "slate_blue"}),
            ("promegakaryocyte_4n_8n_endomitosis", "Promegakaryocyte 4N-8N Endomitosis", {"mode": "polyploid", "lobes": 3, "palette": "dusty_plum"}),
            ("endomitosis_polyploid_16n_64n_mk", "Polyploid 16N-64N Endomitotic Megakaryocyte", {"mode": "polyploid", "lobes": 6}),
            ("mature_mk_demarcation_membrane_dms", "Mature Megakaryocyte Demarcation Membrane System", {"mode": "polyploid", "lobes": 5, "accent": "sage_teal"}),
            ("proplatelet_transendothelial_budding", "Proplatelet Transendothelial Sinusoidal Budding", {"mode": "budding", "lobes": 5}),
            ("proplatelet_beaded_shaft_elongation", "Proplatelet Beaded Microtubule Shaft Elongation", {"mode": "budding", "lobes": 4, "accent": "terracotta"}),
            ("sinusoidal_shear_platelet_shedding", "Sinusoidal Blood Shear Platelet Shedding", {"mode": "budding", "lobes": 6, "palette": "terracotta", "accent": "muted_ochre"}),
            ("preplatelet_barbell_circulating_fission", "Circulating Preplatelet Barbell Shear Fission", {"mode": "barbell"}),
            ("tpo_mpl_megakaryocyte_maturation", "Thrombopoietin-MPL Megakaryocyte Maturation", {"mode": "polyploid", "lobes": 4, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("megakaryocyte_emperipolesis_neutrophil", "Megakaryocyte Neutrophil Emperipolesis", {"mode": "polyploid", "lobes": 5, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("dysplastic_micromegakaryocyte_mds", "Dysplastic Monolobed Micromegakaryocyte MDS", {"mode": "polyploid", "lobes": 1, "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("bare_denuded_megakaryocyte_nucleus", "Spent Bare Megakaryocyte Nucleus Post-Shedding", {"mode": "polyploid", "lobes": 4, "palette": "lab_graphite", "accent": "terracotta"}),
            ("pulmonary_capillary_mk_thrombopoiesis", "Pulmonary Capillary Megakaryocyte Thrombopoiesis", {"mode": "budding", "lobes": 5, "palette": "slate_blue", "accent": "terracotta"}),
            ("mk_alpha_granule_biogenesis", "Megakaryocyte Alpha-Granule Biogenesis", {"mode": "polyploid", "lobes": 5, "palette": "dusty_plum", "accent": "terracotta"}),
            ("mk_dense_granule_vesicular_sorting", "Megakaryocyte Dense-Granule Vesicular Sorting", {"mode": "polyploid", "lobes": 4, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("mk_vwf_packaging_proplatelet_tip", "vWF Packaging into Proplatelet Tip Swellings", {"mode": "budding", "lobes": 4, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("mk_pdgf_myelofibrosis_crosstalk", "Megakaryocyte PDGF-Beta Marrow Fibrosis Signal", {"mode": "polyploid", "lobes": 6, "palette": "terracotta", "accent": "lab_graphite"}),
            ("mk_caspase_apoptotic_budding_control", "Megakaryocyte Caspase Proplatelet Regulation", {"mode": "budding", "lobes": 3, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("itp_autoantibody_mk_suppression", "Immune Thrombocytopenia Anti-MK Autoantibody", {"mode": "barbell", "palette": "terracotta", "accent": "dusty_plum"}),
            ("essential_thrombocythemia_staghorn_mk", "Essential Thrombocythemia Hyperlobated Staghorn MK", {"mode": "polyploid", "lobes": 7, "palette": "terracotta", "accent": "dusty_plum"}),
            ("myelofibrosis_clustered_cloud_mk", "Primary Myelofibrosis Cloud-Like Clustered MK", {"mode": "polyploid", "lobes": 6, "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("barbell_proplatelet_microtubule_coil", "Barbell Proplatelet Marginal Microtubule Coil", {"mode": "barbell", "palette": "slate_blue", "accent": "sage_teal"}),
            ("marrow_sinusoid_mk_perivascular_dock", "Perivascular Megakaryocyte Sinusoidal Docking", {"mode": "budding", "lobes": 5, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("barbell_platelet_cytokinesis_release", "Circulating Preplatelet Daughter Release", {"mode": "barbell", "palette": "muted_ochre", "accent": "terracotta"}),
        ],
    ))

    # 11. arch_platelet_states (24 icons)
    specs.extend(_expand_group(
        "platelet_states", "cells-immune", "muted_ochre", "terracotta",
        ["platelet", "thrombocyte", "hemostasis", "activation"], ["CL:0000233", "GO:0030168"],
        [
            ("resting_discoid_platelet_coil", "Resting Discoid Platelet with Microtubule Coil", {"state": "resting"}),
            ("early_spheroid_platelet_shape_change", "Early Spheroid Platelet Shape Change", {"state": "resting", "accent": "slate_blue"}),
            ("filopodial_activated_platelet", "Activated Filopodial Spreading Platelet", {"state": "activated", "n_filo": 7}),
            ("lamellipodial_fully_spread_platelet", "Fully Spread Lamellipodial Adherent Platelet", {"state": "activated", "n_filo": 10, "accent": "sage_teal"}),
            ("platelet_alpha_granule_degranulation", "Platelet Alpha-Granule Degranulation Release", {"state": "activated", "n_filo": 6, "accent": "dusty_plum"}),
            ("platelet_dense_granule_adp_release", "Platelet Dense-Granule ADP & Serotonin Release", {"state": "activated", "n_filo": 8, "accent": "slate_blue"}),
            ("platelet_open_canalicular_exocytosis", "Open Canalicular System OCS Exocytosis", {"state": "resting", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("procoagulant_ps_externalized_platelet", "Procoagulant Phosphatidylserine-Positive Platelet", {"state": "balloon"}),
            ("coated_ballooning_thrombin_platelet", "Thrombin-Collagen Ballooning Coated Platelet", {"state": "balloon", "accent": "dusty_plum"}),
            ("giant_macrothrombocyte_bernard_soulier", "Giant Macrothrombocyte Bernard-Soulier", {"state": "resting", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("gray_platelet_alpha_granule_defect", "Gray Platelet Syndrome Alpha-Granule Deficiency", {"state": "resting", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("platelet_extracellular_microparticle", "Procoagulant Platelet Microparticle Shedding", {"state": "activated", "n_filo": 5, "palette": "muted_ochre", "accent": "lab_graphite"}),
            ("gpiib_iiia_fibrinogen_platelet_bridge", "GPIIb/IIIa Fibrinogen Platelet Aggregation Bridge", {"state": "bridge"}),
            ("glanzmann_thrombasthenia_failed_bridge", "Glanzmann Thrombasthenia Impaired Aggregation", {"state": "bridge", "palette": "lab_graphite", "accent": "terracotta"}),
            ("platelet_neutrophil_psgl1_aggregate", "Platelet-Neutrophil P-Selectin/PSGL-1 Aggregate", {"state": "balloon", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("platelet_monocyte_heterotypic_complex", "Platelet-Monocyte Heterotypic Inflammatory Complex", {"state": "balloon", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("platelet_tumor_cell_metastatic_cloak", "Platelet Cloak Shielding Circulating Tumor Cell", {"state": "balloon", "palette": "dusty_plum", "accent": "terracotta"}),
            ("platelet_gpib_vwf_tether_adhesion", "Platelet GPIb-vWF Subendothelial Tethering", {"state": "bridge", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("platelet_gpvi_collagen_activation", "Platelet GPVI Subendothelial Collagen Adhesion", {"state": "activated", "n_filo": 7, "palette": "terracotta", "accent": "muted_ochre"}),
            ("primary_hemostasis_platelet_plug", "Primary Hemostasis White Platelet Plug", {"state": "bridge", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("txa2_thromboxane_amplification_burst", "Thromboxane A2 Platelet Amplification Burst", {"state": "activated", "n_filo": 9, "palette": "terracotta", "accent": "slate_blue"}),
            ("aspirin_cox1_acetylation_platelet", "COX-1 Acetylated Inhibited Resting Platelet", {"state": "resting", "palette": "sage_teal", "accent": "slate_blue"}),
            ("p2y12_blockade_disaggregated_platelet", "P2Y12-Blocked Resting Platelet State", {"state": "resting", "palette": "slate_blue", "accent": "sage_teal"}),
            ("platelet_actin_myosin_clot_retraction", "Platelet Filopodial Fibrin Clot Retraction", {"state": "bridge", "palette": "terracotta", "accent": "dusty_plum"}),
        ],
    ))

    # 12. arch_platelet_receptors (24 icons — USES svg_kit.lipid_bilayer)
    specs.extend(_expand_group(
        "platelet_receptors", "receptors-membranes", "slate_blue", "terracotta",
        ["receptor", "membrane", "lipid_bilayer", "platelet", "endothelium"], ["GO:0005886", "GO:0004888"],
        [
            ("integrin_aiib_b3_bent_inactive", "Platelet Integrin alphaIIb-beta3 Bent Inactive", {"rec": "integrin", "bent": True, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("integrin_aiib_b3_extended_fibrinogen", "Platelet Integrin alphaIIb-beta3 Active Fibrinogen", {"rec": "integrin", "bent": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("gpib_ix_v_vwf_a1_receptor_complex", "GPIb-IX-V Mechanoreceptor Complex with vWF A1", {"rec": "single", "palette": "slate_blue", "accent": "terracotta"}),
            ("gpvi_fcr_gamma_collagen_receptor", "GPVI Collagen Receptor with FcR-Gamma ITAM", {"rec": "integrin", "bent": False, "palette": "terracotta", "accent": "muted_ochre"}),
            ("integrin_a2_b1_collagen_adhesion", "Platelet Integrin alpha2-beta1 Collagen Receptor", {"rec": "integrin", "bent": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("p2y12_gi_coupled_adp_gpcr", "Platelet P2Y12 Gi-Coupled ADP Receptor", {"rec": "gpcr", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("p2y1_gq_coupled_adp_gpcr", "Platelet P2Y1 Gq-Coupled Shape-Change Receptor", {"rec": "gpcr", "palette": "sage_teal", "accent": "terracotta"}),
            ("par1_thrombin_cleaved_tethered_gpcr", "PAR1 Thrombin-Cleaved Tethered-Ligand Receptor", {"rec": "gpcr", "palette": "terracotta", "accent": "dusty_plum"}),
            ("par4_low_affinity_thrombin_gpcr", "PAR4 Sustained Thrombin Signaling Receptor", {"rec": "gpcr", "palette": "dusty_plum", "accent": "terracotta"}),
            ("tp_alpha_thromboxane_a2_gpcr", "TP-Alpha Thromboxane A2 Platelet Receptor", {"rec": "gpcr", "palette": "muted_ochre", "accent": "terracotta"}),
            ("p_selectin_cd62p_surface_receptor", "P-Selectin CD62P Activated Membrane Receptor", {"rec": "single", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("pecam1_cd31_endothelial_junction", "PECAM-1 CD31 Endothelial Junctional Receptor", {"rec": "single", "palette": "slate_blue", "accent": "sage_teal"}),
            ("ve_cadherin_endothelial_adherens_dimer", "VE-Cadherin Endothelial Adherens Dimer", {"rec": "rtk", "palette": "sage_teal", "accent": "slate_blue"}),
            ("vegfr2_kdr_angiogenesis_rtk_dimer", "VEGFR2 Angiogenic Receptor Tyrosine Kinase", {"rec": "rtk", "palette": "terracotta", "accent": "muted_ochre"}),
            ("tie2_angiopoietin_vascular_rtk", "Tie2 Angiopoietin Vascular Stability Receptor", {"rec": "rtk", "palette": "slate_blue", "accent": "sage_teal"}),
            ("tissue_factor_cd142_fviia_membrane", "Tissue Factor CD142 Transmembrane FVIIa Complex", {"rec": "single", "palette": "terracotta", "accent": "muted_ochre"}),
            ("thrombomodulin_epcr_anticoagulant_rec", "Thrombomodulin-EPCR Endothelial Receptor", {"rec": "rtk", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("e_selectin_cd62e_endothelial_rolling", "E-Selectin CD62E Cytokine-Induced Receptor", {"rec": "single", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("icam1_cd54_ig_superfamily_receptor", "ICAM-1 CD54 Endothelial Integrin Ligand", {"rec": "single", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("vcam1_cd106_vla4_adhesion_receptor", "VCAM-1 CD106 Endothelial Adhesion Receptor", {"rec": "single", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("piezo1_shear_mechanosensitive_channel", "Piezo1 Endothelial Shear Mechanosensor Channel", {"rec": "gpcr", "curve": -8.0, "palette": "sage_teal", "accent": "slate_blue"}),
            ("enos_caveolin1_endothelial_membrane", "Endothelial NOS Caveolin-1 Membrane Complex", {"rec": "rtk", "curve": 8.0, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("lyve1_lymphatic_hyaluronan_receptor", "LYVE-1 Lymphatic Endothelial Hyaluronan Receptor", {"rec": "single", "curve": -6.0, "palette": "sage_teal", "accent": "terracotta"}),
            ("vegfr3_flt4_lymphangiogenesis_rtk", "VEGFR3 Lymphangiogenic Receptor Tyrosine Kinase", {"rec": "rtk", "curve": 6.0, "palette": "dusty_plum", "accent": "sage_teal"}),
        ],
    ))

    # 13. arch_vwf_shear (24 icons)
    specs.extend(_expand_group(
        "vwf_shear", "proteins-molecules", "slate_blue", "terracotta",
        ["vwf", "shear_stress", "rheology", "hemostasis"], ["PR:000017309", "GO:0007596"],
        [
            ("vwf_globular_low_shear_coiled", "Globular Coiled vWF Multimer Low Shear", {"mode": "globular"}),
            ("vwf_unwound_high_shear_string", "Shear-Unwound Elongated vWF Multimer String", {"mode": "unwound"}),
            ("ulvwf_weibel_palade_exocytosis", "Ultra-Large ULVWF Endothelial Secretion String", {"mode": "unwound", "palette": "sage_teal", "accent": "terracotta"}),
            ("adamts13_a2_domain_vwf_cleavage", "ADAMTS13 Metalloprotease vWF A2 Cleavage", {"mode": "unwound", "cleave": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("vwf_a1_gpibalpha_platelet_capture", "vWF A1-Domain GPIbalpha High-Shear Capture", {"mode": "unwound", "palette": "muted_ochre", "accent": "terracotta"}),
            ("vwf_a3_subendothelial_collagen_bind", "vWF A3-Domain Subendothelial Collagen Tether", {"mode": "unwound", "palette": "terracotta", "accent": "muted_ochre"}),
            ("vwf_d3_factor_viii_carrier_complex", "vWF D'D3 Factor VIII Plasma Carrier Complex", {"mode": "globular", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("arterial_stenosis_high_shear_vwf", "High-Shear Arterial Stenosis vWF Unfolding", {"mode": "unwound", "cleave": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("poiseuille_laminar_parabolic_flow", "Poiseuille Laminar Parabolic Blood Flow Profile", {"mode": "flow", "turbulent": False}),
            ("platelet_wall_margination_rheology", "Platelet Near-Wall Margination in Laminar Flow", {"mode": "flow", "turbulent": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("fahraeus_lindqvist_rbc_axial_core", "Fahraeus-Lindqvist RBC Axial Migration Core", {"mode": "flow", "turbulent": False, "palette": "terracotta", "accent": "slate_blue"}),
            ("bifurcation_oscillatory_eddy_shear", "Disturbed Oscillatory Eddy Shear at Bifurcation", {"mode": "flow", "turbulent": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("ttp_microangiopathic_ulvwf_strings", "TTP Microangiopathic Uncleaved ULVWF Strings", {"mode": "unwound", "palette": "dusty_plum", "accent": "terracotta"}),
            ("vwd_type1_quantitative_reduction", "von Willebrand Disease Type 1 Quantitative", {"mode": "globular", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("vwd_type2a_hmw_multimer_loss", "von Willebrand Disease Type 2A HMW Loss", {"mode": "unwound", "cleave": True, "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("vwd_type2b_gain_of_function_bind", "von Willebrand Disease Type 2B Spontaneous Bind", {"mode": "unwound", "palette": "terracotta", "accent": "dusty_plum"}),
            ("vwd_type2n_normandy_fviii_defect", "von Willebrand Disease Type 2N FVIII Defect", {"mode": "globular", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("heyde_syndrome_aortic_vwf_shear", "Heyde Syndrome Aortic Valve Shear vWF Cleavage", {"mode": "unwound", "cleave": True, "palette": "terracotta", "accent": "muted_ochre"}),
            ("shear_induced_platelet_aggregation", "Shear-Induced Platelet Aggregation SIPA", {"mode": "unwound", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("glycocalyx_wall_shear_transduction", "Endothelial Glycocalyx Wall Shear Transduction", {"mode": "flow", "turbulent": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("laminar_flow_ec_cytoskeletal_align", "Laminar Flow Endothelial Alignment Axis", {"mode": "flow", "turbulent": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("post_stenotic_turbulent_recirculation", "Post-Stenotic Turbulent Vortex Recirculation", {"mode": "flow", "turbulent": True, "palette": "terracotta", "accent": "lab_graphite"}),
            ("wall_shear_stress_gradient_vector", "Wall Shear Stress Spatial Gradient Vector", {"mode": "flow", "turbulent": True, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("vwf_multimer_dimer_bouquet_assembly", "vWF Tail-to-Tail Dimer Assembly Bouquet", {"mode": "globular", "palette": "sage_teal", "accent": "dusty_plum"}),
        ],
    ))

    # 14. arch_coag_extrinsic (24 icons)
    specs.extend(_expand_group(
        "coag_extrinsic", "signaling-arrows", "terracotta", "muted_ochre",
        ["coagulation", "extrinsic_pathway", "tissue_factor", "fviia"], ["GO:0007596", "GO:0007597"],
        [
            ("subendothelial_tissue_factor_exposure", "Subendothelial Tissue Factor Injury Exposure", {"inhib": False}),
            ("tf_fviia_extrinsic_tenase_complex", "TF-FVIIa Extrinsic Tenase Catalytic Complex", {"inhib": False, "palette": "terracotta", "accent": "slate_blue"}),
            ("fvii_zymogen_to_fviia_activation", "Factor VII Zymogen Cleavage to FVIIa", {"inhib": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("extrinsic_tenase_fx_to_fxa_cleavage", "TF-FVIIa Activation of Factor X to FXa", {"inhib": False, "palette": "terracotta", "accent": "sage_teal"}),
            ("extrinsic_tenase_fix_joshua_loop", "TF-FVIIa Activation of Factor IX Amplification", {"inhib": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("initiation_phase_trace_thrombin", "Cell-Based Initiation Phase Trace Thrombin", {"inhib": False, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("tfpi_kunitz_extrinsic_tenase_block", "TFPI Kunitz-1/2 Inhibition of TF-FVIIa-FXa", {"inhib": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("gla_domain_calcium_phospholipid", "Gla-Domain Ca2+ Phospholipid Membrane Anchor", {"inhib": False, "palette": "muted_ochre", "accent": "sage_teal"}),
            ("vitamin_k_epoxide_gamma_carboxylation", "Vitamin K-Dependent Gamma-Carboxylation", {"inhib": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("vkorc1_vitamin_k_antagonist_block", "VKORC1 Vitamin K Antagonist Blockade", {"inhib": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("prothrombin_time_pt_extrinsic_assay", "Prothrombin Time PT Extrinsic Assay Trigger", {"inhib": False, "category": "labware-assays", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("inr_standardized_extrinsic_ratio", "International Normalized Ratio INR Calibration", {"inhib": False, "category": "labware-assays", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("net_scaffold_tissue_factor_delivery", "Neutrophil Extracellular Trap TF Delivery", {"inhib": False, "palette": "dusty_plum", "accent": "terracotta"}),
            ("monocyte_lps_induced_tf_expression", "LPS-Activated Monocyte Tissue Factor Trigger", {"inhib": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("tumor_microparticle_tf_hypercoag", "Tumor Microparticle Tissue Factor Procoagulant", {"inhib": False, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("endothelial_denudation_tf_trigger", "Endothelial Denudation Subendothelial TF", {"inhib": False, "palette": "terracotta", "accent": "lab_graphite"}),
            ("anionic_phosphatidylserine_scaffold", "Anionic Phosphatidylserine Procoagulant Surface", {"inhib": False, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("cell_based_coagulation_initiation", "Cell-Based Model Coagulation Initiation Step", {"inhib": False, "palette": "slate_blue", "accent": "sage_teal"}),
            ("cell_based_coagulation_amplification", "Cell-Based Model Platelet Amplification Step", {"inhib": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("cell_based_coagulation_propagation", "Cell-Based Model Thrombin Propagation Burst", {"inhib": False, "palette": "terracotta", "accent": "muted_ochre"}),
            ("recombinant_fviia_bypass_hemostasis", "Recombinant FVIIa Bypass Hemostasis Complex", {"inhib": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("fx_activation_peptide_cleavage", "Factor X Activation Peptide Release", {"inhib": False, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("fvii_deficiency_extrinsic_block", "Factor VII Deficiency Extrinsic Blockade", {"inhib": True, "palette": "lab_graphite", "accent": "terracotta"}),
            ("tfpi_alpha_protein_s_cofactor_block", "TFPI-Alpha Protein S Enhanced Inhibition", {"inhib": True, "palette": "sage_teal", "accent": "slate_blue"}),
        ],
    ))

    # 15. arch_coag_intrinsic (24 icons)
    specs.extend(_expand_group(
        "coag_intrinsic", "signaling-arrows", "slate_blue", "terracotta",
        ["coagulation", "intrinsic_pathway", "contact_activation", "tenase"], ["GO:0007596", "GO:0007598"],
        [
            ("fxii_polyphosphate_autoactivation", "Factor XII Autoactivation on Polyphosphate", {"steps": 4, "blocked": -1}),
            ("fxiia_prekallikrein_hmwk_contact", "FXIIa-Prekallikrein-HMWK Contact Complex", {"steps": 4, "blocked": -1, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("hmwk_bradykinin_kallikrein_release", "Kallikrein Bradykinin Release from HMWK", {"steps": 3, "blocked": -1, "palette": "sage_teal", "accent": "terracotta"}),
            ("fxiia_factor_xi_activation_step", "FXIIa Cleavage of Factor XI to FXIa", {"steps": 4, "blocked": -1, "palette": "slate_blue", "accent": "sage_teal"}),
            ("thrombin_feedback_fxi_amplification", "Thrombin Feedback Activation of Factor XI", {"steps": 3, "blocked": -1, "palette": "terracotta", "accent": "muted_ochre"}),
            ("fxia_factor_ix_calcium_activation", "FXIa Calcium-Dependent FIX Activation", {"steps": 4, "blocked": -1, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("intrinsic_tenase_fixa_fviiia_complex", "Intrinsic Tenase FIXa-FVIIIa-Ca2+-PL Complex", {"steps": 4, "blocked": -1, "palette": "terracotta", "accent": "slate_blue"}),
            ("fviii_activation_vwf_dissociation", "Factor VIIIa Activation & vWF Dissociation", {"steps": 3, "blocked": -1, "palette": "dusty_plum", "accent": "terracotta"}),
            ("hemophilia_a_fviii_deficiency_block", "Hemophilia A Factor VIII Deficiency Block", {"steps": 4, "blocked": 2, "palette": "lab_graphite", "accent": "terracotta"}),
            ("hemophilia_b_fix_deficiency_block", "Hemophilia B Factor IX Deficiency Block", {"steps": 4, "blocked": 1, "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("hemophilia_c_fxi_deficiency_block", "Hemophilia C Factor XI Deficiency Block", {"steps": 4, "blocked": 0, "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("bispecific_antibody_fixa_fx_mimetic", "FVIII-Mimetic Bispecific FIXa-FX Bridge", {"steps": 3, "blocked": -1, "palette": "sage_teal", "accent": "slate_blue"}),
            ("aptt_intrinsic_pathway_assay_chain", "Activated Partial Thromboplastin Time aPTT", {"steps": 4, "blocked": -1, "category": "labware-assays", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("platelet_polyphosphate_contact_trigger", "Platelet Dense-Granule Polyphosphate Trigger", {"steps": 4, "blocked": -1, "palette": "muted_ochre", "accent": "terracotta"}),
            ("extracellular_dna_rna_contact_surface", "Extracellular Nucleic Acid Contact Activation", {"steps": 3, "blocked": -1, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("silica_kaolin_surface_contact_trigger", "Silica-Kaolin Negatively Charged Contact Assay", {"steps": 4, "blocked": -1, "category": "labware-assays", "palette": "lab_graphite", "accent": "sage_teal"}),
            ("c1_esterase_inhibitor_contact_brake", "C1-Esterase Inhibitor Contact Pathway Brake", {"steps": 4, "blocked": 0, "palette": "sage_teal", "accent": "terracotta"}),
            ("prekallikrein_kallikrein_positive_loop", "Prekallikrein-Kallikrein Reciprocal Loop", {"steps": 3, "blocked": -1, "palette": "terracotta", "accent": "sage_teal"}),
            ("fviiia_a2_domain_spontaneous_decay", "Factor VIIIa A2-Domain Spontaneous Decay", {"steps": 4, "blocked": 2, "palette": "dusty_plum", "accent": "lab_graphite"}),
            ("intrinsic_tenase_fx_catalytic_burst", "Intrinsic Tenase High-Output FXa Burst", {"steps": 4, "blocked": -1, "palette": "terracotta", "accent": "muted_ochre"}),
            ("contact_pathway_immunothrombosis", "Contact Pathway Bacterial Immunothrombosis", {"steps": 4, "blocked": -1, "palette": "dusty_plum", "accent": "terracotta"}),
            ("fxi_inhibitor_hemostasis_sparing", "Factor XI Inhibitor Hemostasis-Sparing Block", {"steps": 4, "blocked": 1, "palette": "sage_teal", "accent": "slate_blue"}),
            ("fxii_inhibitor_catheter_thrombosis", "Factor XII Inhibitor Catheter Clot Prevention", {"steps": 4, "blocked": 0, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("lupus_anticoagulant_phospholipid_block", "Lupus Anticoagulant In-Vitro aPTT Prolongation", {"steps": 4, "blocked": 2, "palette": "dusty_plum", "accent": "slate_blue"}),
        ],
    ))

    # 16. arch_coag_common_fibrin (24 icons)
    specs.extend(_expand_group(
        "coag_common_fibrin", "proteins-molecules", "muted_ochre", "terracotta",
        ["coagulation", "thrombin", "fibrin", "fxiii", "common_pathway"], ["GO:0007596", "GO:0042730"],
        [
            ("prothrombinase_fxa_fva_complex", "Prothrombinase FXa-FVa-Ca2+-PL Complex", {"mode": "prothrombinase"}),
            ("prothrombin_cleavage_alpha_thrombin", "Prothrombin Cleavage to Alpha-Thrombin", {"mode": "prothrombinase", "palette": "terracotta", "accent": "muted_ochre"}),
            ("thrombin_catalytic_triad_exosites", "Thrombin Catalytic Triad with Exosites I & II", {"mode": "prothrombinase", "palette": "terracotta", "accent": "slate_blue"}),
            ("fibrinogen_trinodular_e_d_dimer", "Fibrinogen Trinodular Alpha-Beta-Gamma Dimer", {"mode": "prothrombinase", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("fibrinopeptide_a_b_thrombin_release", "Thrombin Fibrinopeptide A & B Cleavage", {"mode": "prothrombinase", "palette": "sage_teal", "accent": "terracotta"}),
            ("fibrin_protofibril_half_staggered", "Half-Staggered Fibrin Protofibril Assembly", {"mode": "fibrin_mesh", "density": 3}),
            ("lateral_fibrin_fiber_bundling", "Lateral Fibrin Fiber Bundle Thickening", {"mode": "fibrin_mesh", "density": 4, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("fxiiia_transglutaminase_crosslinking", "Factor XIIIa Transglutaminase Fibrin Cross-Linking", {"mode": "fibrin_mesh", "density": 5, "palette": "muted_ochre", "accent": "terracotta"}),
            ("dense_crosslinked_stable_fibrin_clot", "Dense Cross-Linked Stable Fibrin Clot Mesh", {"mode": "fibrin_mesh", "density": 5, "palette": "terracotta", "accent": "muted_ochre"}),
            ("porous_loose_fibrinolysis_mesh", "Porous Loose Fibrinolysis-Susceptible Mesh", {"mode": "fibrin_mesh", "density": 3, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("platelet_mediated_clot_retraction", "Platelet-Mediated Fibrin Clot Retraction", {"mode": "fibrin_mesh", "density": 4, "palette": "terracotta", "accent": "dusty_plum"}),
            ("tafi_thrombin_activatable_inhibitor", "TAFI Thrombin-Activatable Fibrinolysis Inhibitor", {"mode": "prothrombinase", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("thrombin_time_tt_fibrin_polymer_assay", "Thrombin Time TT Fibrin Polymerization Assay", {"mode": "prothrombinase", "category": "labware-assays", "palette": "lab_graphite", "accent": "terracotta"}),
            ("clauss_functional_fibrinogen_assay", "Clauss Functional Fibrinogen Clotting Assay", {"mode": "fibrin_mesh", "density": 3, "category": "labware-assays", "palette": "slate_blue", "accent": "sage_teal"}),
            ("viscoelastic_clot_trace_normal", "Viscoelastic Normal Clot Formation Trace", {"mode": "teg", "r_len": 22, "amp": 28, "taper": 3, "category": "labware-assays", "palette": "slate_blue", "accent": "sage_teal"}),
            ("viscoelastic_hypercoagulable_trace", "Viscoelastic Hypercoagulable Wide-MA Trace", {"mode": "teg", "r_len": 10, "amp": 38, "taper": 1, "category": "labware-assays", "palette": "terracotta", "accent": "terracotta"}),
            ("viscoelastic_hyperfibrinolysis_trace", "Viscoelastic Hyperfibrinolysis Tapered Trace", {"mode": "teg", "r_len": 18, "amp": 30, "taper": 24, "category": "labware-assays", "palette": "dusty_plum", "accent": "terracotta"}),
            ("viscoelastic_coagulopathic_prolonged_r", "Viscoelastic Coagulopathic Prolonged-R Trace", {"mode": "teg", "r_len": 40, "amp": 14, "taper": 2, "category": "labware-assays", "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("factor_v_thrombin_activation_cofactor", "Factor V Thrombin Activation to FVa Cofactor", {"mode": "prothrombinase", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("factor_v_leiden_apc_resistance", "Factor V Leiden APC-Resistant Prothrombinase", {"mode": "prothrombinase", "palette": "dusty_plum", "accent": "terracotta"}),
            ("meizothrombin_active_intermediate", "Meizothrombin Membrane-Bound Intermediate", {"mode": "prothrombinase", "palette": "terracotta", "accent": "sage_teal"}),
            ("prothrombin_fragment_1_2_marker", "Prothrombin Fragment 1+2 Thrombin Marker", {"mode": "prothrombinase", "palette": "slate_blue", "accent": "terracotta"}),
            ("soluble_fibrin_monomer_complex", "Soluble Fibrin Monomer Pre-Clot Complex", {"mode": "fibrin_mesh", "density": 3, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("dysfibrinogenemia_abnormal_mesh", "Dysfibrinogenemia Disorganized Fibrin Mesh", {"mode": "fibrin_mesh", "density": 4, "palette": "lab_graphite", "accent": "terracotta"}),
        ],
    ))

    # 17. arch_fibrinolysis (24 icons)
    specs.extend(_expand_group(
        "fibrinolysis", "signaling-arrows", "sage_teal", "terracotta",
        ["fibrinolysis", "plasmin", "tpa", "d_dimer", "clot_lysis"], ["GO:0042730", "GO:0051918"],
        [
            ("tpa_fibrin_bound_plasminogen_activation", "Tissue Plasminogen Activator tPA on Fibrin", {"mode": "lysis", "inhib": False}),
            ("upa_urokinase_upar_cell_surface", "Urokinase uPA-uPAR Cell-Surface Fibrinolysis", {"mode": "lysis", "inhib": False, "palette": "slate_blue", "accent": "sage_teal"}),
            ("plasminogen_kringle_lysine_docking", "Plasminogen Kringle C-Terminal Lysine Binding", {"mode": "lysis", "inhib": False, "palette": "muted_ochre", "accent": "sage_teal"}),
            ("plasmin_proteolytic_fibrin_cleavage", "Plasmin Proteolytic Cross-Linked Fibrin Lysis", {"mode": "lysis", "inhib": False, "palette": "terracotta", "accent": "sage_teal"}),
            ("d_dimer_crosslinked_degradation_unit", "D-Dimer Cross-Linked Fibrin Degradation Unit", {"mode": "d_dimer"}),
            ("d_dimer_elevated_vte_biomarker", "Elevated D-Dimer VTE Diagnostic Biomarker", {"mode": "d_dimer", "palette": "terracotta", "accent": "muted_ochre"}),
            ("fdp_x_y_d_e_degradation_fragments", "Fibrin Degradation Products X/Y/D/E Fragments", {"mode": "d_dimer", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("pai1_serpin_tpa_inhibition", "PAI-1 Serpin Inhibition of tPA", {"mode": "lysis", "inhib": True, "palette": "terracotta", "accent": "dusty_plum"}),
            ("alpha2_antiplasmin_plasmin_neutralize", "Alpha-2-Antiplasmin Plasmin Neutralization", {"mode": "lysis", "inhib": True, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("tafia_carboxypeptidase_lysine_removal", "TAFIa C-Terminal Lysine Fibrinolysis Brake", {"mode": "lysis", "inhib": True, "palette": "muted_ochre", "accent": "terracotta"}),
            ("tranexamic_acid_lysine_analog_block", "Tranexamic Acid Lysine-Analog Antifibrinolytic", {"mode": "lysis", "inhib": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("aminocaproic_acid_plasminogen_block", "Aminocaproic Acid Antifibrinolytic Blockade", {"mode": "lysis", "inhib": True, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("streptokinase_plasminogen_activator", "Streptokinase Non-Enzymatic Plasminogen Complex", {"mode": "lysis", "inhib": False, "palette": "dusty_plum", "accent": "terracotta"}),
            ("tenecteplase_fibrin_selective_lysis", "Fibrin-Selective Thrombolytic Variant Lysis", {"mode": "lysis", "inhib": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("dic_hyperfibrinolysis_clot_dissolution", "DIC Secondary Hyperfibrinolysis Dissolution", {"mode": "lysis", "inhib": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("catheter_directed_thrombolysis_infuse", "Catheter-Directed Local Thrombolysis", {"mode": "lysis", "inhib": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("annexin_a2_s100a10_endothelial_lysis", "Endothelial Annexin A2-S100A10 Fibrinolysis", {"mode": "lysis", "inhib": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("thrombus_recanalization_lumen_channel", "Resolving Thrombus Recanalization Channel", {"mode": "d_dimer", "palette": "sage_teal", "accent": "slate_blue"}),
            ("macrophage_fibrin_debris_clearance", "Macrophage Phagocytosis of Fibrin Debris", {"mode": "d_dimer", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("sepsis_fibrinolytic_shutdown_pai1", "Sepsis-Induced Fibrinolytic Shutdown High PAI-1", {"mode": "lysis", "inhib": True, "palette": "lab_graphite", "accent": "terracotta"}),
            ("plasmin_mmp9_matrix_remodeling", "Plasmin-Activated MMP-9 Matrix Remodeling", {"mode": "lysis", "inhib": False, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("lipoprotein_a_kringle_competition", "Lipoprotein(a) Kringle IV-2 Fibrinolysis Block", {"mode": "lysis", "inhib": True, "palette": "muted_ochre", "accent": "lab_graphite"}),
            ("euglobulin_clot_lysis_time_assay", "Euglobulin Clot Lysis Time Fibrinolysis Assay", {"mode": "d_dimer", "category": "labware-assays", "palette": "lab_graphite", "accent": "sage_teal"}),
            ("d_dimer_gamma_chain_covalent_bridge", "D-Dimer Gamma-Gamma Covalent Isopeptide Bridge", {"mode": "d_dimer", "palette": "slate_blue", "accent": "terracotta"}),
        ],
    ))

    # 18. arch_anticoagulants (24 icons)
    specs.extend(_expand_group(
        "anticoagulants", "proteins-molecules", "sage_teal", "slate_blue",
        ["anticoagulant", "heparin", "antithrombin", "protein_c", "hemostasis"], ["GO:0030195", "CHEBI:50249"],
        [
            ("antithrombin_iii_native_serpin", "Antithrombin III Native Serpin Inhibition", {"mode": "heparin_at"}),
            ("unfractionated_heparin_at_thrombin", "Unfractionated Heparin-AT-Thrombin Ternary Bridge", {"mode": "heparin_at", "palette": "sage_teal", "accent": "terracotta"}),
            ("lmwh_anti_xa_selective_heparin", "Low-Molecular-Weight Heparin Anti-Xa Selective", {"mode": "heparin_at", "palette": "slate_blue", "accent": "sage_teal"}),
            ("fondaparinux_pentasaccharide_anti_xa", "Synthetic Pentasaccharide Selective Anti-Xa", {"mode": "heparin_at", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("thrombomodulin_thrombin_switch", "Thrombomodulin-Thrombin Anticoagulant Switch", {"mode": "apc"}),
            ("activated_protein_c_protein_s_complex", "Activated Protein C with Protein S Cofactor", {"mode": "apc", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("apc_proteolytic_inactivation_fva_fviiia", "APC Proteolytic Inactivation of FVa & FVIIIa", {"mode": "apc", "palette": "slate_blue", "accent": "terracotta"}),
            ("epcr_endothelial_protein_c_receptor", "EPCR Endothelial Protein C Activation Complex", {"mode": "apc", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("direct_factor_xa_inhibitor_lock", "Direct Factor Xa Active-Site Inhibitor Lock", {"mode": "doac"}),
            ("direct_thrombin_inhibitor_active_site", "Direct Thrombin Active-Site Inhibitor Lock", {"mode": "doac", "palette": "terracotta", "accent": "sage_teal"}),
            ("bivalirudin_bivalent_thrombin_block", "Bivalent Direct Thrombin Inhibitor Bridge", {"mode": "doac", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("hirudin_exosite_thrombin_inhibitor", "Hirudin Irreversible Thrombin Exosite Inhibitor", {"mode": "doac", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("protein_z_zpi_fxa_inhibition", "Protein Z-Dependent Protease Inhibitor ZPI", {"mode": "apc", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("heparin_cofactor_ii_dermatan_sulfate", "Heparin Cofactor II Dermatan Sulfate Block", {"mode": "heparin_at", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("protamine_sulfate_heparin_reversal", "Protamine Sulfate Cationic Heparin Reversal", {"mode": "heparin_at", "palette": "terracotta", "accent": "muted_ochre"}),
            ("anti_dabigatran_fab_reversal_agent", "Monoclonal Fab Direct Thrombin Reversal", {"mode": "doac", "palette": "sage_teal", "accent": "terracotta"}),
            ("factor_xa_decoy_reversal_protein", "Modified Factor Xa Decoy Reversal Protein", {"mode": "doac", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("four_factor_pcc_prothrombin_concentrate", "Four-Factor Prothrombin Complex Concentrate PCC", {"mode": "apc", "palette": "muted_ochre", "accent": "terracotta"}),
            ("vitamin_k1_phytonadione_reversal", "Vitamin K1 Phytonadione Coagulation Rescue", {"mode": "doac", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("endothelial_heparan_sulfate_shield", "Endothelial Heparan Sulfate Antithrombin Shield", {"mode": "heparin_at", "palette": "sage_teal", "accent": "slate_blue"}),
            ("prostacyclin_no_antiplatelet_barrier", "Endothelial PGI2 & NO Antithrombotic Barrier", {"mode": "apc", "palette": "slate_blue", "accent": "sage_teal"}),
            ("cd39_cd73_ectonucleotidase_adp_clear", "Endothelial CD39/CD73 ADP Degradation Shield", {"mode": "apc", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("tfpi_alpha_extrinsic_natural_brake", "Natural TFPI-Alpha Endothelial Anticoagulant", {"mode": "heparin_at", "palette": "lab_graphite", "accent": "sage_teal"}),
            ("protein_c_deficiency_thrombophilia", "Protein C Deficiency Hypercoagulable State", {"mode": "apc", "palette": "terracotta", "accent": "lab_graphite"}),
        ],
    ))

    # 19. arch_thrombus_embolus (24 icons)
    specs.extend(_expand_group(
        "thrombus_embolus", "clinical-medical", "terracotta", "slate_blue",
        ["thrombus", "embolus", "thrombosis", "vte", "vascular_pathology"], ["MONDO:0005098", "HP:0002625"],
        [
            ("arterial_white_platelet_rich_thrombus", "Arterial High-Shear White Platelet Thrombus", {"mode": "mural", "occl": 0.72, "palette": "terracotta", "accent": "muted_ochre"}),
            ("venous_red_fibrin_rbc_thrombus", "Venous Low-Shear Red Fibrin-RBC Thrombus", {"mode": "mural", "occl": 0.85, "palette": "slate_blue", "accent": "terracotta"}),
            ("lines_of_zahn_laminated_thrombus", "Lines of Zahn Alternating Platelet-Fibrin Bands", {"mode": "mural", "occl": 0.78, "palette": "terracotta", "accent": "dusty_plum"}),
            ("ruptured_plaque_occlusive_thrombus", "Ruptured Atherosclerotic Plaque Coronary Thrombus", {"mode": "mural", "occl": 0.92, "palette": "terracotta", "accent": "muted_ochre"}),
            ("dvt_venous_valve_pocket_thrombus", "Deep Vein Thrombosis Valve-Pocket Stasis Clot", {"mode": "mural", "occl": 0.80, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("saddle_pulmonary_embolism_bifurcation", "Saddle Pulmonary Embolism Arterial Bifurcation", {"mode": "saddle", "palette": "slate_blue", "accent": "terracotta"}),
            ("lobar_pulmonary_embolus_occlusion", "Lobar Pulmonary Artery Thromboembolus", {"mode": "saddle", "palette": "terracotta", "accent": "dusty_plum"}),
            ("virchow_triad_thrombosis_paradigm", "Virchow Triad Stasis-Injury-Hypercoagulability", {"mode": "virchow", "palette": "slate_blue", "accent": "terracotta"}),
            ("virchow_stasis_dominant_venous", "Virchow Triad Venous Stasis Dominance", {"mode": "virchow", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("virchow_endothelial_injury_dominant", "Virchow Triad Endothelial Injury Dominance", {"mode": "virchow", "palette": "terracotta", "accent": "sage_teal"}),
            ("microvascular_tma_fibrin_platelet_clot", "Microvascular TMA Fibrin-Platelet Microthrombus", {"mode": "mural", "occl": 0.88, "palette": "dusty_plum", "accent": "terracotta"}),
            ("dic_disseminated_microthrombi_bed", "DIC Disseminated Intravascular Microthrombi", {"mode": "mural", "occl": 0.76, "embolus": True, "palette": "terracotta", "accent": "lab_graphite"}),
            ("hit_pf4_heparin_igg_thrombosis", "Heparin-Induced Thrombocytopenia PF4-IgG Clot", {"mode": "mural", "occl": 0.82, "palette": "muted_ochre", "accent": "terracotta"}),
            ("net_immunothrombosis_venous_clot", "NET-Scaffolded Immunothrombosis Venous Clot", {"mode": "mural", "occl": 0.75, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("cardioembolic_left_atrial_thrombus", "Cardioembolic Left Atrial Appendage Clot", {"mode": "mural", "occl": 0.68, "embolus": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("septic_infected_bacterial_thrombus", "Septic Infected Thrombus with Microcolonies", {"mode": "mural", "occl": 0.74, "palette": "sage_teal", "accent": "terracotta"}),
            ("tumor_cell_microvascular_embolus", "Circulating Tumor Cell Vascular Embolus", {"mode": "mural", "occl": 0.65, "embolus": True, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("fat_embolism_marrow_globule_occlusion", "Fat Embolism Marrow Globule Capillary Plug", {"mode": "mural", "occl": 0.70, "embolus": True, "palette": "muted_ochre", "accent": "lab_graphite"}),
            ("air_gas_embolism_bubble_occlusion", "Venous Air Embolism Gas-Lock Obstruction", {"mode": "mural", "occl": 0.60, "embolus": True, "palette": "lab_graphite", "accent": "slate_blue"}),
            ("cholesterol_crystal_atheroembolus", "Cholesterol Crystal Micro-Atheroembolus", {"mode": "mural", "occl": 0.64, "embolus": True, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("chronic_organized_recanalized_clot", "Chronic Organized Recanalized Venous Thrombus", {"mode": "mural", "occl": 0.50, "palette": "lab_graphite", "accent": "sage_teal"}),
            ("paradoxical_embolism_shunt_transit", "Paradoxical Venous-to-Arterial Embolism", {"mode": "saddle", "palette": "dusty_plum", "accent": "terracotta"}),
            ("ivc_filter_trapped_venous_embolus", "Inferior Vena Cava Filter Trapping Embolus", {"mode": "saddle", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("superficial_thrombophlebitis_cord", "Superficial Thrombophlebitis Inflamed Vein", {"mode": "mural", "occl": 0.79, "palette": "terracotta", "accent": "sage_teal"}),
        ],
    ))

    # 20. arch_vessel_cross_section (24 icons)
    specs.extend(_expand_group(
        "vessel_cross_section", "animals-anatomy", "terracotta", "slate_blue",
        ["blood_vessel", "artery", "vein", "capillary", "vascular_histology"], ["UBERON:0001981", "UBERON:0001637"],
        [
            ("elastic_aorta_three_tunica_layers", "Elastic Conducting Artery Three Tunica Layers", {"r_adv": 44, "r_med": 35, "r_int": 20}),
            ("muscular_distributing_artery_wall", "Muscular Distributing Artery Thick Media", {"r_adv": 42, "r_med": 34, "r_int": 17, "accent": "muted_ochre"}),
            ("resistance_arteriole_smc_cuff", "Resistance Arteriole Smooth Muscle Cuff", {"r_adv": 36, "r_med": 30, "r_int": 13, "accent": "terracotta"}),
            ("precapillary_sphincter_inlet", "Precapillary Sphincter Smooth Muscle Ring", {"r_adv": 32, "r_med": 26, "r_int": 10, "accent": "dusty_plum"}),
            ("continuous_tight_capillary_section", "Continuous Non-Fenestrated Capillary Cross-Section", {"r_adv": 26, "r_med": 22, "r_int": 18, "palette": "slate_blue", "accent": "sage_teal"}),
            ("fenestrated_renal_capillary_pores", "Fenestrated Renal-Endocrine Capillary Pores", {"r_adv": 28, "r_med": 24, "r_int": 19, "fenestrated": True, "palette": "sage_teal", "accent": "slate_blue"}),
            ("discontinuous_sinusoidal_capillary", "Discontinuous Hepatic-Marrow Sinusoid Wall", {"r_adv": 32, "r_med": 28, "r_int": 23, "fenestrated": True, "palette": "terracotta", "accent": "muted_ochre"}),
            ("postcapillary_venule_pericyte_coat", "Postcapillary Venule Pericyte Investment", {"r_adv": 34, "r_med": 29, "r_int": 22, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("muscular_vein_thin_media_lumen", "Muscular Vein Thin Tunica Media Wide Lumen", {"r_adv": 42, "r_med": 34, "r_int": 27, "palette": "slate_blue", "accent": "lab_graphite"}),
            ("vena_cava_longitudinal_adventitia", "Large Vein Vena Cava Thick Adventitia", {"r_adv": 44, "r_med": 32, "r_int": 26, "palette": "slate_blue", "accent": "sage_teal"}),
            ("atherosclerotic_fibrous_cap_plaque", "Atherosclerotic Fibrous Cap & Lipid Core Plaque", {"r_adv": 43, "r_med": 34, "r_int": 21, "plaque": True, "accent": "muted_ochre"}),
            ("vulnerable_thin_cap_fibroatheroma", "Vulnerable Thin-Cap Fibroatheroma Plaque", {"r_adv": 43, "r_med": 34, "r_int": 22, "plaque": True, "accent": "terracotta"}),
            ("aortic_dissection_intimal_flap", "Aortic Dissection Intimal Tear & False Lumen", {"r_adv": 44, "r_med": 35, "r_int": 22, "dissection": True, "accent": "terracotta"}),
            ("aortic_aneurysm_media_thinning", "Aortic Aneurysm Medial Elastic Degeneration", {"r_adv": 45, "r_med": 40, "r_int": 33, "palette": "terracotta", "accent": "lab_graphite"}),
            ("medial_calcific_arteriosclerosis", "Medial Calcific Arteriosclerosis Ring", {"r_adv": 42, "r_med": 33, "r_int": 19, "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("hyaline_arteriolosclerosis_thickening", "Hyaline Arteriolosclerosis Glassy Wall", {"r_adv": 36, "r_med": 30, "r_int": 11, "palette": "dusty_plum", "accent": "terracotta"}),
            ("hyperplastic_onion_skin_arteriole", "Hyperplastic Onion-Skin Malignant Arteriole", {"r_adv": 38, "r_med": 31, "r_int": 9, "palette": "terracotta", "accent": "dusty_plum"}),
            ("vascular_stent_neointimal_hyperplasia", "In-Stent Concentric Neointimal Hyperplasia", {"r_adv": 42, "r_med": 33, "r_int": 15, "plaque": True, "palette": "lab_graphite", "accent": "slate_blue"}),
            ("transplant_allograft_vasculopathy", "Chronic Transplant Allograft Vasculopathy", {"r_adv": 42, "r_med": 33, "r_int": 13, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("vasculitis_transmural_infiltrate", "Transmural Leukocytoclastic Vasculitis Wall", {"r_adv": 42, "r_med": 33, "r_int": 16, "fenestrated": True, "palette": "terracotta", "accent": "dusty_plum"}),
            ("arteriovenous_malformation_nidus", "Arteriovenous Malformation Shunt Vessel", {"r_adv": 40, "r_med": 34, "r_int": 26, "dissection": True, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("perivascular_virchow_robin_space", "Cerebral Perivascular Virchow-Robin Space", {"r_adv": 43, "r_med": 28, "r_int": 18, "palette": "sage_teal", "accent": "slate_blue"}),
            ("vasa_vasorum_adventitial_supply", "Adventitial Vasa Vasorum Nutrient Microvessels", {"r_adv": 44, "r_med": 33, "r_int": 20, "fenestrated": True, "palette": "terracotta", "accent": "sage_teal"}),
            ("intimal_cushion_bifurcation_pad", "Intimal Cushion Flow-Divider Arterial Pad", {"r_adv": 42, "r_med": 33, "r_int": 20, "plaque": True, "palette": "slate_blue", "accent": "sage_teal"}),
        ],
    ))

    # 21. arch_angiogenesis (24 icons)
    specs.extend(_expand_group(
        "angiogenesis", "signaling-arrows", "terracotta", "sage_teal",
        ["angiogenesis", "vegf", "tip_cell", "sprouting", "vascular_biology"], ["GO:0001525", "GO:0002040"],
        [
            ("vegfa_chemotactic_sprout_gradient", "VEGF-A Chemotactic Angiogenic Gradient", {"mode": "sprout"}),
            ("filopodial_tip_cell_vegfr2_guidance", "Filopodial Endothelial Tip Cell VEGFR2 Guidance", {"mode": "sprout", "palette": "terracotta", "accent": "muted_ochre"}),
            ("dll4_notch1_stalk_lateral_inhibition", "Dll4-Notch1 Tip-Stalk Lateral Inhibition", {"mode": "sprout", "palette": "slate_blue", "accent": "terracotta"}),
            ("stalk_cell_proliferation_elongation", "Endothelial Stalk Cell Proliferation & Elongation", {"mode": "sprout", "palette": "sage_teal", "accent": "slate_blue"}),
            ("mmp_basement_membrane_proteolysis", "MMP Basement Membrane Proteolytic Sprouting", {"mode": "sprout", "palette": "muted_ochre", "accent": "terracotta"}),
            ("vacuolar_intracellular_lumen_formation", "Endothelial Vacuolar Lumen Coalescence", {"mode": "loop", "palette": "terracotta", "accent": "slate_blue"}),
            ("tip_cell_anastomosis_loop_fusion", "Tip Cell Anastomosis Capillary Loop Fusion", {"mode": "loop", "palette": "terracotta", "accent": "sage_teal"}),
            ("perfused_nascent_capillary_arcade", "Perfused Nascent Capillary Vascular Arcade", {"mode": "loop", "palette": "terracotta", "accent": "muted_ochre"}),
            ("pdgfbb_pericyte_vessel_recruitment", "PDGF-BB Pericyte Recruitment & Maturation", {"mode": "pericyte", "palette": "terracotta", "accent": "sage_teal"}),
            ("ang1_tie2_vascular_stabilization", "Angiopoietin-1 Tie2 Vessel Stabilization", {"mode": "pericyte", "palette": "slate_blue", "accent": "sage_teal"}),
            ("ang2_tie2_pericyte_detachment", "Angiopoietin-2 Vessel Destabilization Sprouting", {"mode": "pericyte", "palette": "dusty_plum", "accent": "terracotta"}),
            ("intussusceptive_pillar_splitting", "Intussusceptive Transluminal Pillar Angiogenesis", {"mode": "loop", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("vasculogenesis_de_novo_angioblast", "Embryonic Vasculogenesis Angioblast Assembly", {"mode": "loop", "palette": "muted_ochre", "accent": "terracotta"}),
            ("arteriogenesis_collateral_remodeling", "Shear-Driven Collateral Arteriogenesis", {"mode": "pericyte", "palette": "terracotta", "accent": "slate_blue"}),
            ("tumor_chaotic_leaky_angiogenesis", "Tumor Leaky Tortuous Hyper-Angiogenesis", {"mode": "sprout", "palette": "dusty_plum", "accent": "terracotta"}),
            ("anti_vegf_vascular_normalization", "Anti-VEGF Tumor Vessel Normalization", {"mode": "pericyte", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("hypoxia_hif1a_vegf_angiogenic_switch", "Hypoxia HIF-1alpha Angiogenic Switch", {"mode": "sprout", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("retinal_pathologic_neovascular_tuft", "Retinal Ischemic Neovascular Sprout Tuft", {"mode": "sprout", "palette": "terracotta", "accent": "lab_graphite"}),
            ("epc_endothelial_progenitor_homing", "Circulating Endothelial Progenitor Homing", {"mode": "pericyte", "palette": "slate_blue", "accent": "terracotta"}),
            ("low_flow_capillary_pruning_regression", "Low-Flow Capillary Pruning & Regression", {"mode": "loop", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("ephrinb2_ephb4_arteriovenous_fate", "EphrinB2-EphB4 Arterial-Venous Specification", {"mode": "loop", "palette": "terracotta", "accent": "slate_blue"}),
            ("prox1_vegfr3_lymphatic_sprouting", "PROX1-VEGFR3 Lymphatic Vessel Sprouting", {"mode": "sprout", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("placental_spiral_artery_remodeling", "Trophoblast Spiral Artery Remodeling", {"mode": "pericyte", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("wound_granulation_angiogenic_bed", "Wound Healing Granulation Angiogenic Bed", {"mode": "loop", "palette": "terracotta", "accent": "sage_teal"}),
        ],
    ))

    # 22. arch_vascular_tone (24 icons)
    specs.extend(_expand_group(
        "vascular_tone", "signaling-arrows", "sage_teal", "terracotta",
        ["vascular_tone", "nitric_oxide", "vasodilation", "vasoconstriction", "mechanosensing"], ["GO:0042311", "GO:0042310"],
        [
            ("laminar_shear_piezo1_enos_dilation", "Laminar Shear Piezo1-eNOS Vasodilation", {"dilate": True}),
            ("endothelial_no_vsmc_diffusion", "Endothelial Nitric Oxide Diffusion to VSMC", {"dilate": True, "palette": "sage_teal", "accent": "slate_blue"}),
            ("sgc_cgmp_pkg_smooth_muscle_relax", "sGC-cGMP-PKG Smooth Muscle Relaxation", {"dilate": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("prostacyclin_pgi2_camp_vasodilation", "Prostacyclin PGI2-cAMP Arteriolar Dilation", {"dilate": True, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("edhf_gap_junction_hyperpolarization", "EDHF Endothelial Hyperpolarization Dilation", {"dilate": True, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("endothelin1_eta_vasoconstriction", "Endothelin-1 ETA Receptor Vasoconstriction", {"dilate": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("angiotensin_ii_at1r_constriction", "Angiotensin II AT1R Arteriolar Constriction", {"dilate": False, "palette": "terracotta", "accent": "muted_ochre"}),
            ("norepinephrine_alpha1_vasoconstriction", "Sympathetic Norepinephrine Alpha-1 Constriction", {"dilate": False, "palette": "dusty_plum", "accent": "terracotta"}),
            ("vsmc_ca2_calmodulin_mlck_contraction", "VSMC Ca2+-Calmodulin-MLCK Contraction", {"dilate": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("rhoa_rock_calcium_sensitization", "RhoA-ROCK Myosin Phosphatase Inhibition", {"dilate": False, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("myogenic_bayliss_stretch_constriction", "Myogenic Bayliss Pressure-Stretch Constriction", {"dilate": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("hypoxic_pulmonary_vasoconstriction", "Hypoxic Pulmonary Vasoconstriction Euler-Liljestrand", {"dilate": False, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("metabolic_adenosine_coronary_dilation", "Metabolic Adenosine A2A Coronary Dilation", {"dilate": True, "palette": "muted_ochre", "accent": "sage_teal"}),
            ("acetylcholine_m3_endothelial_dilation", "Acetylcholine M3 Endothelium-Dependent Dilation", {"dilate": True, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("endothelial_dysfunction_enos_uncouple", "Endothelial Dysfunction Uncoupled eNOS ROS", {"dilate": False, "palette": "lab_graphite", "accent": "terracotta"}),
            ("organic_nitrate_exogenous_no_donor", "Exogenous Nitrovasodilator NO-cGMP Dilation", {"dilate": True, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("l_type_calcium_channel_blocker_dilate", "L-Type Ca2+ Channel Blocker Vasodilation", {"dilate": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("pde5_inhibitor_cgmp_preservation", "PDE5 Inhibitor cGMP Vasodilation", {"dilate": True, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("flow_mediated_dilation_brachial_fmd", "Brachial Flow-Mediated Dilation Shear Test", {"dilate": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("pericyte_capillary_lumen_constriction", "Capillary Pericyte Alpha-SMA Constriction", {"dilate": False, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("vasopressin_v1a_pressor_constriction", "Vasopressin V1a Vascular Pressor Constriction", {"dilate": False, "palette": "terracotta", "accent": "slate_blue"}),
            ("bradykinin_b2_no_pgi2_dilation", "Bradykinin B2-Receptor Endothelial Dilation", {"dilate": True, "palette": "terracotta", "accent": "sage_teal"}),
            ("histamine_h1_arteriolar_vasodilation", "Histamine H1 Inflammatory Arteriolar Dilation", {"dilate": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("cerebral_co2_autoregulation_dilation", "Cerebral Hypercapnia CO2 Vasodilation", {"dilate": True, "palette": "slate_blue", "accent": "terracotta"}),
        ],
    ))

    # 23. arch_endothelial_barrier (24 icons)
    specs.extend(_expand_group(
        "endothelial_barrier", "receptors-membranes", "slate_blue", "sage_teal",
        ["endothelium", "barrier", "transcytosis", "glycocalyx", "junctions"], ["GO:0061028", "CL:0000115"],
        [
            ("tight_junction_claudin5_occludin_zo1", "Endothelial Tight Junction Claudin-5/Occludin", {"mode": "junction", "gap": False}),
            ("adherens_junction_ve_cadherin_zipper", "VE-Cadherin Catenin Adherens Junction", {"mode": "junction", "gap": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("blood_brain_barrier_tight_endothelium", "Blood-Brain Barrier Tight Continuous Endothelium", {"mode": "junction", "gap": False, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("caveolar_receptor_transcytosis_shuttle", "Caveolin-1 Receptor-Mediated Transcytosis", {"mode": "transcytosis", "gap": False}),
            ("vvo_vesiculo_vacuolar_organelle_leak", "Vesiculo-Vacuolar Organelle VVO Permeability", {"mode": "transcytosis", "gap": False, "palette": "terracotta", "accent": "muted_ochre"}),
            ("histamine_vegf_paracellular_gap_open", "Histamine-VEGF Paracellular Interendothelial Gap", {"mode": "junction", "gap": True, "palette": "terracotta", "accent": "dusty_plum"}),
            ("s1p1_rac1_cortical_actin_tightening", "S1P-S1P1 Cortical Actin Barrier Tightening", {"mode": "junction", "gap": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("endothelial_glycocalyx_heparan_bush", "Intact Endothelial Glycocalyx Proteoglycan Bush", {"mode": "glycocalyx", "gap": False}),
            ("sepsis_glycocalyx_shedding_hyperperm", "Sepsis Syndecan-1 Glycocalyx Shedding & Leak", {"mode": "junction", "gap": True, "palette": "lab_graphite", "accent": "terracotta"}),
            ("fenestral_diaphragm_plvap_pore", "PLVAP Fenestral Diaphragm Capillary Sieve", {"mode": "transcytosis", "gap": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("albumin_gp60_transcellular_shuttle", "Albumin gp60 Caveolar Transcellular Transport", {"mode": "transcytosis", "gap": False, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("weibel_palade_body_vwf_exocytosis", "Weibel-Palade Body vWF & P-Selectin Exocytosis", {"mode": "transcytosis", "gap": False, "palette": "dusty_plum", "accent": "terracotta"}),
            ("laminar_flow_barrier_stabilization", "Laminar Shear Endothelial Barrier Stabilization", {"mode": "glycocalyx", "gap": False, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("disturbed_flow_nfkb_barrier_leak", "Disturbed Flow NF-kB Endothelial Permeability", {"mode": "junction", "gap": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("endmt_endothelial_mesenchymal_shift", "Endothelial-to-Mesenchymal Transition EndMT", {"mode": "junction", "gap": True, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("starling_hydrostatic_oncotic_filtration", "Starling Hydrostatic vs Oncotic Filtration", {"mode": "junction", "gap": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("interstitial_edema_vascular_extravas", "Capillary Hyperpermeability Interstitial Edema", {"mode": "junction", "gap": True, "palette": "slate_blue", "accent": "terracotta"}),
            ("alveolar_capillary_gas_barrier", "Pulmonary Alveolar-Capillary Tight Barrier", {"mode": "junction", "gap": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("glomerular_fenestrated_filtration_wall", "Glomerular Fenestrated Endothelial Filter", {"mode": "glycocalyx", "gap": False, "palette": "terracotta", "accent": "sage_teal"}),
            ("hepatic_sinusoid_sieve_plate_fenestrae", "Hepatic Sinusoidal LSEC Sieve-Plate Fenestrae", {"mode": "glycocalyx", "gap": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("tumor_epr_enhanced_permeability_leak", "Tumor EPR Enhanced Vascular Permeability", {"mode": "junction", "gap": True, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("ang1_tie2_ve_cadherin_stabilization", "Angiopoietin-1 VE-Cadherin Barrier Lock", {"mode": "junction", "gap": False, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("thrombin_par1_stress_fiber_gap", "Thrombin-PAR1 RhoA Endothelial Contraction Gap", {"mode": "junction", "gap": True, "palette": "terracotta", "accent": "muted_ochre"}),
            ("glycocalyx_antithrombotic_charge_layer", "Negatively Charged Glycocalyx Repulsion Layer", {"mode": "glycocalyx", "gap": False, "palette": "sage_teal", "accent": "slate_blue"}),
        ],
    ))

    # 24. arch_leukocyte_cascade (24 icons)
    specs.extend(_expand_group(
        "leukocyte_cascade", "cells-immune", "slate_blue", "dusty_plum",
        ["leukocyte_extravasation", "diapedesis", "rolling", "adhesion", "endothelium"], ["GO:0050900", "GO:0045123"],
        [
            ("leukocyte_margination_venule_wall", "Leukocyte Margination to Postcapillary Venule", {"step": "rolling"}),
            ("selectin_psgl1_capture_tethering", "P/E-Selectin PSGL-1 Leukocyte Capture Tethering", {"step": "rolling", "palette": "slate_blue", "accent": "terracotta"}),
            ("slow_leukocyte_rolling_e_selectin", "E-Selectin Slow Leukocyte Rolling Velocity", {"step": "rolling", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("glycocalyx_chemokine_cxcl8_presentation", "Endothelial Glycocalyx CXCL8 Presentation", {"step": "rolling", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("gpcr_inside_out_integrin_activation", "Chemokine GPCR Inside-Out Integrin Activation", {"step": "arrest", "palette": "slate_blue", "accent": "sage_teal"}),
            ("lfa1_icam1_firm_leukocyte_arrest", "LFA-1 (alphaL-beta2) ICAM-1 Firm Arrest", {"step": "arrest", "palette": "slate_blue", "accent": "terracotta"}),
            ("vla4_vcam1_monocyte_lymphocyte_arrest", "VLA-4 (alpha4-beta1) VCAM-1 Firm Adhesion", {"step": "arrest", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("mac1_intraluminal_junction_crawling", "Mac-1 Intraluminal Crawling to Junction", {"step": "arrest", "palette": "sage_teal", "accent": "terracotta"}),
            ("paracellular_diapedesis_pecam1_jama", "Paracellular Diapedesis via PECAM-1 & JAM-A", {"step": "diapedesis"}),
            ("transcellular_endothelial_pore_migration", "Transcellular Leukocyte Migration Through Pore", {"step": "diapedesis", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("basement_membrane_collagen_iv_exit", "Basement Membrane Low-Expression-Region Exit", {"step": "diapedesis", "palette": "muted_ochre", "accent": "terracotta"}),
            ("interstitial_chemotactic_swarming", "Neutrophil Interstitial Chemotactic Migration", {"step": "diapedesis", "palette": "terracotta", "accent": "slate_blue"}),
            ("monocyte_diapedesis_macrophage_diff", "Monocyte Extravasation & Macrophage Differentiation", {"step": "diapedesis", "palette": "slate_blue", "accent": "sage_teal"}),
            ("naive_lymphocyte_hev_l_selectin_homing", "Naive Lymphocyte HEV L-Selectin Homing", {"step": "rolling", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("eosinophil_vla4_allergic_recruitment", "Eosinophil VLA-4 Selective Tissue Recruitment", {"step": "arrest", "palette": "terracotta", "accent": "dusty_plum"}),
            ("t_cell_cns_bbb_transmigration", "Effector T-Cell Blood-Brain Barrier Diapedesis", {"step": "diapedesis", "palette": "dusty_plum", "accent": "terracotta"}),
            ("anti_alpha4_integrin_adhesion_block", "Anti-Alpha-4 Integrin Adhesion Blockade", {"step": "arrest", "palette": "lab_graphite", "accent": "sage_teal"}),
            ("anti_p_selectin_rolling_blockade", "Anti-P-Selectin Vaso-Occlusive Rolling Block", {"step": "rolling", "palette": "lab_graphite", "accent": "terracotta"}),
            ("lad1_beta2_integrin_deficiency", "Leukocyte Adhesion Deficiency LAD-1 Defect", {"step": "rolling", "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("neutrophil_reverse_transmigration", "Neutrophil Reverse Transendothelial Migration", {"step": "diapedesis", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("pericyte_gap_abliminal_exit_route", "Pericyte Intercellular Gap Ab-Luminal Exit", {"step": "diapedesis", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("endothelial_transmigratory_docking_cup", "ICAM-1/VCAM-1 Endothelial Transmigratory Cup", {"step": "arrest", "palette": "terracotta", "accent": "sage_teal"}),
            ("cd99_late_diapedesis_translocation", "CD99 Late-Stage Paracellular Translocation", {"step": "diapedesis", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("mast_cell_perivascular_selectin_trigger", "Perivascular Mast Cell Selectin Induction", {"step": "rolling", "palette": "terracotta", "accent": "muted_ochre"}),
        ],
    ))

    # 25. arch_hemodynamics_valves (24 icons)
    specs.extend(_expand_group(
        "hemodynamics_valves", "animals-anatomy", "slate_blue", "terracotta",
        ["hemodynamics", "venous_valve", "microcirculation", "vascular_bed"], ["UBERON:0001638", "GO:0008015"],
        [
            ("venous_bicuspid_valve_open_antegrade", "Venous Bicuspid Valve Open Antegrade Flow", {"mode": "valve_open"}),
            ("venous_bicuspid_valve_closed_competent", "Competent Venous Valve Closed Preventing Reflux", {"mode": "valve_closed"}),
            ("varicose_incompetent_venous_reflux", "Incompetent Varicose Venous Valve Reflux", {"mode": "valve_reflux"}),
            ("calf_muscle_pump_venous_return", "Skeletal Muscle Pump Venous Return", {"mode": "valve_open", "palette": "slate_blue", "accent": "sage_teal"}),
            ("capillary_bed_arteriole_venule_mesh", "Microcirculatory Capillary Bed Network", {"mode": "cap_bed"}),
            ("arteriovenous_anastomosis_shunt", "Arteriovenous Anastomosis Thermoregulatory Shunt", {"mode": "cap_bed", "palette": "dusty_plum", "accent": "terracotta"}),
            ("hepatic_portal_venous_dual_bed", "Portal Circulation Dual Capillary Bed", {"mode": "cap_bed", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("renal_glomerular_capillary_tuft", "Renal Glomerular Afferent-Efferent Tuft", {"mode": "cap_bed", "palette": "terracotta", "accent": "sage_teal"}),
            ("windkessel_aortic_elastic_recoil", "Windkessel Elastic Aortic Diastolic Reservoir", {"mode": "waveform", "palette": "terracotta", "accent": "slate_blue"}),
            ("arterial_pressure_dicrotic_notch", "Arterial Pressure Waveform with Dicrotic Notch", {"mode": "waveform"}),
            ("wide_pulse_pressure_arterial_stiffness", "Widened Pulse Pressure Arterial Stiffness", {"mode": "waveform", "palette": "terracotta", "accent": "muted_ochre"}),
            ("poiseuille_fourth_power_radius_law", "Poiseuille R^4 Vascular Resistance Waveform", {"mode": "waveform", "palette": "sage_teal", "accent": "terracotta"}),
            ("collateral_bypass_around_occlusion", "Collateral Vascular Bypass Around Occlusion", {"mode": "cap_bed", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("raynaud_digital_arteriolar_vasospasm", "Digital Arteriolar Vasospasm Ischemia Bed", {"mode": "cap_bed", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("cyanotic_deoxyhemoglobin_capillary_bed", "Cyanotic Deoxygenated Capillary Plexus", {"mode": "cap_bed", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("reactive_hyperemia_post_occlusion", "Reactive Hyperemia Post-Ischemic Surge", {"mode": "waveform", "palette": "terracotta", "accent": "sage_teal"}),
            ("septic_distributive_microcirc_shunt", "Distributive Shock Microcirculatory Shunting", {"mode": "cap_bed", "palette": "lab_graphite", "accent": "terracotta"}),
            ("venous_hypertension_chronic_stasis", "Chronic Venous Hypertension Valve Failure", {"mode": "valve_reflux", "palette": "dusty_plum", "accent": "terracotta"}),
            ("deep_perforator_vein_one_way_valve", "Perforating Vein Superficial-to-Deep Valve", {"mode": "valve_open", "palette": "sage_teal", "accent": "slate_blue"}),
            ("central_venous_pressure_cvp_wave", "Central Venous Pressure a-c-v Waveform", {"mode": "waveform", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("pulmonary_artery_wedge_waveform", "Pulmonary Capillary Wedge Pressure Trace", {"mode": "waveform", "palette": "sage_teal", "accent": "slate_blue"}),
            ("venous_valve_pocket_hypoxia_stasis", "Venous Valve Sinus Hypoxic Stasis Pocket", {"mode": "valve_closed", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("murray_law_vascular_bifurcation", "Murray Law Optimal Vascular Branching", {"mode": "cap_bed", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("hepatic_sinusoid_portal_hypertension", "Portal Hypertension Sinusoidal Resistance", {"mode": "valve_reflux", "palette": "muted_ochre", "accent": "terracotta"}),
        ],
    ))

    # 26. arch_lymph_capillary (24 icons)
    specs.extend(_expand_group(
        "lymph_capillary", "animals-anatomy", "sage_teal", "slate_blue",
        ["lymphatic_capillary", "button_junction", "anchoring_filament", "lymphatics"], ["UBERON:0001473", "GO:0001945"],
        [
            ("blind_ended_initial_lymphatic_cap", "Blind-Ended Initial Lymphatic Capillary Sac", {"open_flap": True}),
            ("oak_leaf_lymphatic_endothelial_cell", "Oak-Leaf Overlapping Lymphatic Endothelium", {"open_flap": True, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("discontinuous_button_junction_flap", "Discontinuous VE-Cadherin Button Junction Flap", {"open_flap": True, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("fibrillin_anchoring_filament_tension", "Fibrillin Anchoring Filaments Opening Flap", {"open_flap": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("interstitial_edema_flap_valve_open", "Interstitial Edema Tension Opening Lymph Flap", {"open_flap": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("closed_lymphatic_flap_backflow_block", "Closed Lymphatic Flap Preventing Backflow", {"open_flap": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("intestinal_lacteal_chylomicron_entry", "Intestinal Villus Lacteal Chylomicron Uptake", {"open_flap": True, "palette": "muted_ochre", "accent": "sage_teal"}),
            ("dermal_superficial_lymphatic_plexus", "Dermal Superficial Initial Lymphatic Plexus", {"open_flap": True, "palette": "sage_teal", "accent": "lab_graphite"}),
            ("meningeal_dural_lymphatic_drainage", "Meningeal Dural Lymphatic CSF Drainage", {"open_flap": True, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("glymphatic_perivascular_fluid_clear", "Glymphatic Perivascular Interstitial Clearance", {"open_flap": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("prox1_vegfr3_lymphatic_cap_sprout", "PROX1-VEGFR3 Initial Lymphatic Sprout", {"open_flap": True, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("dc_ccr7_ccl21_lymphatic_intravas", "Dendritic Cell CCR7-CCL21 Lymphatic Entry", {"open_flap": True, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("interstitial_pressure_fluid_influx", "Interstitial-to-Luminal Pressure Gradient Influx", {"open_flap": True, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("lymphedema_dilated_stagnant_capillary", "Lymphedema Dilated Fibrotic Initial Capillary", {"open_flap": False, "palette": "lab_graphite", "accent": "terracotta"}),
            ("tumor_vegfc_lymphangiogenesis_entry", "Tumor VEGF-C/D Peritumoral Lymphatic Invasion", {"open_flap": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("lymphatic_filariasis_obstructed_sac", "Obstructed Dilated Lymphatic Capillary", {"open_flap": False, "palette": "terracotta", "accent": "sage_teal"}),
            ("button_to_zipper_junction_remodeling", "Button-to-Zipper Junctional Remodeling Switch", {"open_flap": False, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("sparse_basement_membrane_lymphatic", "Discontinuous Sparse Lymphatic Basement Membrane", {"open_flap": True, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("soluble_antigen_free_lymph_transport", "Soluble Antigen Free Interstitial Lymph Entry", {"open_flap": True, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("cardiac_epicardial_lymphatic_drain", "Cardiac Epicardial Myocardial Lymphatic", {"open_flap": True, "palette": "terracotta", "accent": "sage_teal"}),
            ("pulmonary_peribronchial_lymphatic", "Pulmonary Peribronchial Fluid Clearance", {"open_flap": True, "palette": "slate_blue", "accent": "terracotta"}),
            ("lacteal_button_junction_lipid_block", "Zippered Lacteal Blocked Chylomicron Uptake", {"open_flap": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("lyve1_hyaluronan_dc_docking_flap", "LYVE-1 Hyaluronan Dendritic Cell Docking", {"open_flap": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("macrophage_vegfc_lymphatic_crosstalk", "Interstitial Macrophage VEGF-C Lymphatic Aid", {"open_flap": False, "palette": "sage_teal", "accent": "dusty_plum"}),
        ],
    ))

    # 27. arch_lymph_collecting (24 icons)
    specs.extend(_expand_group(
        "lymph_collecting", "animals-anatomy", "sage_teal", "slate_blue",
        ["collecting_lymphatic", "lymphangion", "lymphatic_valve", "thoracic_duct"], ["UBERON:0001473", "UBERON:0001631"],
        [
            ("collecting_lymphatic_bicuspid_valve", "Collecting Lymphatic Intraluminal Bicuspid Valve", {"n_valves": 2, "closed": False}),
            ("lymphangion_contractile_smc_chamber", "Lymphangion Contractile Smooth Muscle Chamber", {"n_valves": 2, "closed": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("phasic_lymphangion_peristaltic_pump", "Phasic Intrinsic Lymphangion Peristaltic Pump", {"n_valves": 2, "closed": False, "palette": "slate_blue", "accent": "sage_teal"}),
            ("closed_lymphatic_valve_retrograde", "Closed Lymphatic Valve Blocking Retrograde Flow", {"n_valves": 2, "closed": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("open_lymphatic_valve_antegrade_jet", "Open Collecting Lymphatic Antegrade Jet", {"n_valves": 1, "closed": False, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("foxc2_gata2_valve_mechanosensing", "FOXC2-GATA2 Oscillatory Shear Valve Maturation", {"n_valves": 2, "closed": False, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("collecting_zipper_junction_barrier", "Collecting Lymphatic Continuous Zipper Barrier", {"n_valves": 1, "closed": False, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("thoracic_duct_subclavian_confluence", "Thoracic Duct Venous Angle Lymphovenous Valve", {"n_valves": 1, "closed": False, "palette": "sage_teal", "accent": "terracotta"}),
            ("cisterna_chyli_abdominal_reservoir", "Cisterna Chyli Abdominal Chyle Confluence", {"n_valves": 2, "closed": False, "palette": "muted_ochre", "accent": "sage_teal"}),
            ("chylothorax_milky_thoracic_leak", "Chylothorax Thoracic Duct Milky Lymph Leak", {"n_valves": 1, "closed": True, "palette": "muted_ochre", "accent": "terracotta"}),
            ("sentinel_node_afferent_collector", "Sentinel Lymph Node Afferent Collecting Channel", {"n_valves": 2, "closed": False, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("lymphatic_venous_anastomosis_shunt", "Microsurgical Lymphaticovenous Anastomosis", {"n_valves": 1, "closed": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("lymphedema_dermal_backflow_reflux", "Lymphedema Incompetent Valve Dermal Backflow", {"n_valves": 2, "closed": True, "palette": "lab_graphite", "accent": "terracotta"}),
            ("lymphatic_smc_no_pacemaker_relax", "Lymphatic Smooth Muscle NO Diastolic Filling", {"n_valves": 2, "closed": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("lymphatic_valve_agenesis_dysplasia", "Primary Lymphedema Lymphatic Valve Agenesis", {"n_valves": 1, "closed": True, "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("mesenteric_chyle_collecting_vessel", "Mesenteric Lipid-Rich Chyle Collecting Vessel", {"n_valves": 2, "closed": False, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("afferent_lymphatic_subcapsular_in", "Afferent Pre-Nodal Collecting Lymphatic", {"n_valves": 2, "closed": False, "palette": "sage_teal", "accent": "terracotta"}),
            ("efferent_lymphatic_hilar_outflow", "Efferent Post-Nodal Lymphocyte Outflow Vessel", {"n_valves": 2, "closed": False, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("lymphangioma_cystic_malformation", "Cystic Lymphangioma Dilated Collecting Sac", {"n_valves": 1, "closed": True, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("tumor_cell_lymphatic_embolization", "Tumor Cell Cluster Lymphatic Embolization", {"n_valves": 2, "closed": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("acute_lymphangitis_inflamed_vessel", "Acute Lymphangitis Inflamed Collecting Vessel", {"n_valves": 2, "closed": True, "palette": "terracotta", "accent": "muted_ochre"}),
            ("inguinal_popliteal_lymphatic_chain", "Peripheral Extremity Collecting Lymphangion Chain", {"n_valves": 2, "closed": False, "palette": "slate_blue", "accent": "sage_teal"}),
            ("right_lymphatic_duct_upper_quadrant", "Right Lymphatic Duct Thoracic Outflow", {"n_valves": 1, "closed": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("lymphovenous_platelet_hemostasis_cap", "Lymphovenous Junction CLEC-2 Platelet Plug", {"n_valves": 1, "closed": True, "palette": "muted_ochre", "accent": "terracotta"}),
        ],
    ))

    # 28. arch_lymph_node (24 icons)
    specs.extend(_expand_group(
        "lymph_node", "animals-anatomy", "sage_teal", "dusty_plum",
        ["lymph_node", "germinal_center", "hev", "cortex", "paracortex"], ["UBERON:0000029", "UBERON:0001960"],
        [
            ("lymph_node_cortex_paracortex_medulla", "Lymph Node Cortex, Paracortex & Medulla", {"mode": "node"}),
            ("b_cell_primary_lymphoid_follicle", "Cortical B-Cell Primary Lymphoid Follicle", {"mode": "node", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("secondary_follicle_germinal_center", "Secondary Follicle Active Germinal Center", {"mode": "node", "palette": "dusty_plum", "accent": "terracotta"}),
            ("t_cell_paracortex_frc_reticular_net", "Paracortical T-Zone Fibroblastic Reticular Net", {"mode": "node", "palette": "sage_teal", "accent": "slate_blue"}),
            ("subcapsular_sinus_cd169_macrophage", "Subcapsular Sinus CD169+ Antigen Macrophages", {"mode": "node", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("medullary_cords_plasma_cell_factory", "Medullary Cords Antibody Plasma Cell Zone", {"mode": "node", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("medullary_sinuses_efferent_hilum", "Medullary Sinuses & Hilar Efferent Outflow", {"mode": "node", "palette": "slate_blue", "accent": "sage_teal"}),
            ("high_endothelial_venule_hev_cuboidal", "High Endothelial Venule Cuboidal Endothelium", {"mode": "hev"}),
            ("hev_pnad_l_selectin_lymphocyte_entry", "HEV PNAd-L-Selectin Naive Lymphocyte Homing", {"mode": "hev", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("hev_ccl21_ccr7_transmigration", "HEV CCL21-CCR7 Lymphocyte Transmigration", {"mode": "hev", "palette": "sage_teal", "accent": "terracotta"}),
            ("lymph_node_conduit_antigen_pipe", "FRC Collagen-Core Soluble Antigen Conduit", {"mode": "node", "palette": "muted_ochre", "accent": "sage_teal"}),
            ("follicular_dendritic_cell_fdc_array", "Germinal Center FDC Immune-Complex Array", {"mode": "node", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("germinal_center_dark_zone_shm", "Germinal Center Dark Zone Somatic Hypermutation", {"mode": "node", "palette": "slate_blue", "accent": "terracotta"}),
            ("germinal_center_light_zone_selection", "Germinal Center Light Zone Tfh Affinity Selection", {"mode": "node", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("reactive_follicular_hyperplasia_node", "Reactive Follicular Hyperplasia Enlarged Node", {"mode": "node", "palette": "terracotta", "accent": "sage_teal"}),
            ("sentinel_node_subcapsular_metastasis", "Sentinel Lymph Node Subcapsular Micrometastasis", {"mode": "node", "palette": "terracotta", "accent": "dusty_plum"}),
            ("granulomatous_necrotizing_lymphadenitis", "Granulomatous Lymphadenitis Nodal Architecture", {"mode": "node", "palette": "muted_ochre", "accent": "terracotta"}),
            ("follicular_lymphoma_back_to_back", "Follicular Lymphoma Effaced Back-to-Back Nodes", {"mode": "node", "palette": "dusty_plum", "accent": "lab_graphite"}),
            ("mantle_zone_expanded_lymph_node", "Mantle Cell Lymphoma Expanded Mantle Zone", {"mode": "node", "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("sinus_histiocytosis_dilated_sinuses", "Sinus Histiocytosis Dilated Medullary Sinuses", {"mode": "node", "palette": "lab_graphite", "accent": "sage_teal"}),
            ("s1p1_efferent_lymphocyte_egress", "S1P-S1P1 Efferent Lymphocyte Nodal Egress", {"mode": "node", "palette": "sage_teal", "accent": "terracotta"}),
            ("dc_mhcii_paracortex_t_cell_priming", "Paracortical Dendritic Cell T-Cell Priming", {"mode": "hev", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("hev_madcam1_mucosal_lymphocyte_entry", "Mucosal HEV MAdCAM-1 Lymphocyte Homing", {"mode": "hev", "palette": "terracotta", "accent": "slate_blue"}),
            ("hev_venule_reticular_cuff_pericyte", "HEV Perivascular Fibroblastic Reticular Cuff", {"mode": "hev", "palette": "dusty_plum", "accent": "sage_teal"}),
        ],
    ))

    # 29. arch_spleen_pulp (24 icons)
    specs.extend(_expand_group(
        "spleen_pulp", "animals-anatomy", "terracotta", "dusty_plum",
        ["spleen", "red_pulp", "white_pulp", "marginal_zone", "sinusoid"], ["UBERON:0002106", "UBERON:0001250"],
        [
            ("spleen_red_white_pulp_cross_section", "Spleen Red Pulp, White Pulp & Marginal Zone", {"mode": "pulp"}),
            ("splenic_pals_periarteriolar_t_zone", "Periarteriolar Lymphoid Sheath PALS T-Zone", {"mode": "pulp", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("splenic_white_pulp_b_follicle", "Splenic White Pulp B-Cell Follicle & Arteriole", {"mode": "pulp", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("marginal_zone_metallophilic_macrophage", "Splenic Marginal Zone Metallophilic Macrophages", {"mode": "pulp", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("marginal_zone_b_cell_t_independent", "Marginal Zone B-Cell Polysaccharide Response", {"mode": "pulp", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("open_splenic_circulation_cord_sinus", "Open Splenic Circulation Billroth Cord-to-Sinus", {"mode": "sinusoid_slit"}),
            ("closed_splenic_circulation_direct", "Closed Splenic Direct Capillary-Sinus Shunt", {"mode": "sinusoid_slit", "palette": "slate_blue", "accent": "sage_teal"}),
            ("billroth_splenic_cord_reticular_mesh", "Billroth Splenic Cord Macrophage Reticular Mesh", {"mode": "pulp", "palette": "terracotta", "accent": "muted_ochre"}),
            ("splenic_venous_sinusoid_stave_cells", "Splenic Venous Sinusoid Barrel-Stave Endothelium", {"mode": "sinusoid_slit", "palette": "sage_teal", "accent": "terracotta"}),
            ("rbc_interendothelial_slit_squeeze", "Deformable RBC Squeezing Through Splenic Slit", {"mode": "sinusoid_slit", "palette": "muted_ochre", "accent": "terracotta"}),
            ("splenic_pitting_howell_jolly_heinz", "Splenic Stave-Slit Pitting of RBC Inclusions", {"mode": "sinusoid_slit", "palette": "dusty_plum", "accent": "terracotta"}),
            ("splenic_culling_senescent_rbc", "Red Pulp Macrophage Culling of Senescent RBC", {"mode": "pulp", "palette": "terracotta", "accent": "sage_teal"}),
            ("splenic_platelet_pooling_reservoir", "Physiologic 30% Splenic Platelet Pool", {"mode": "pulp", "palette": "muted_ochre", "accent": "terracotta"}),
            ("hypersplenism_pancytopenia_trapping", "Hypersplenism Congestive Cell Sequestration", {"mode": "pulp", "palette": "terracotta", "accent": "lab_graphite"}),
            ("autosplenectomy_sickle_fibrosis", "Sickle Cell Autosplenectomy Fibrotic Atrophy", {"mode": "pulp", "palette": "lab_graphite", "accent": "terracotta"}),
            ("splenomegaly_portal_hypertension", "Congestive Splenomegaly Portal Hypertension", {"mode": "pulp", "palette": "dusty_plum", "accent": "terracotta"}),
            ("splenic_extramedullary_hematopoiesis", "Red Pulp Extramedullary Hematopoiesis", {"mode": "pulp", "palette": "sage_teal", "accent": "terracotta"}),
            ("splenic_wedge_ischemic_infarction", "Splenic Arterial Wedge Ischemic Infarction", {"mode": "pulp", "palette": "lab_graphite", "accent": "muted_ochre"}),
            ("encapsulated_bacteria_splenic_clear", "Encapsulated Bacteria Opsonized Splenic Clearance", {"mode": "sinusoid_slit", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("gamna_gandy_siderotic_fibrotic_nodule", "Gamna-Gandy Iron-Calcium Siderotic Nodule", {"mode": "pulp", "palette": "muted_ochre", "accent": "lab_graphite"}),
            ("hairy_cell_red_pulp_blood_lakes", "Hairy Cell Leukemia Red Pulp Pseudosinuses", {"mode": "sinusoid_slit", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("marginal_zone_lymphoma_expanded_ring", "Splenic Marginal Zone Lymphoma Expanded Ring", {"mode": "pulp", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("hereditary_spherocyte_slit_trapping", "Rigid Spherocyte Trapped at Splenic Sinus Slit", {"mode": "sinusoid_slit", "palette": "terracotta", "accent": "lab_graphite"}),
            ("splenic_central_arteriole_sheath", "Splenic Central Arteriole & Penicillar Branch", {"mode": "pulp", "palette": "slate_blue", "accent": "terracotta"}),
        ],
    ))

    # 30. arch_thymus_malt (24 icons)
    specs.extend(_expand_group(
        "thymus_malt", "animals-anatomy", "dusty_plum", "sage_teal",
        ["thymus", "malt", "peyers_patch", "lymphoid_organ", "tls"], ["UBERON:0002370", "UBERON:0001211"],
        [
            ("thymic_lobule_cortex_medulla", "Thymic Lobule Cortex & Medulla Architecture", {"mode": "hassall"}),
            ("hassall_corpuscle_keratin_whorl", "Thymic Medullary Hassall Corpuscle Whorls", {"mode": "hassall", "palette": "dusty_plum", "accent": "terracotta"}),
            ("corticomedullary_junction_etp_entry", "Thymic Corticomedullary Progenitor Entry", {"mode": "hassall", "palette": "slate_blue", "accent": "sage_teal"}),
            ("cortical_ctec_positive_selection", "Cortical cTEC MHC Positive T-Cell Selection", {"mode": "hassall", "palette": "sage_teal", "accent": "slate_blue"}),
            ("medullary_mtec_aire_negative_select", "Medullary mTEC AIRE Negative Selection", {"mode": "hassall", "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("blood_thymus_barrier_tight_capillary", "Blood-Thymus Barrier Tight Cortical Capillary", {"mode": "hassall", "palette": "slate_blue", "accent": "terracotta"}),
            ("peyers_patch_dome_m_cell_follicle", "Ileal Peyer's Patch Dome & M-Cell Transcytosis", {"mode": "malt"}),
            ("tonsillar_crypt_secondary_follicle", "Palatine Tonsillar Crypt Lymphoid Follicle", {"mode": "malt", "palette": "terracotta", "accent": "dusty_plum"}),
            ("balt_bronchus_associated_lymphoid", "Bronchus-Associated Lymphoid Tissue BALT", {"mode": "malt", "palette": "slate_blue", "accent": "sage_teal"}),
            ("tertiary_lymphoid_structure_tls_tumor", "Tumor-Associated Tertiary Lymphoid Structure TLS", {"mode": "malt", "palette": "dusty_plum", "accent": "terracotta"}),
            ("tls_high_endothelial_venule_infiltrate", "TLS Ectopic High Endothelial Venule Niche", {"mode": "hassall", "palette": "terracotta", "accent": "sage_teal"}),
            ("gut_lamina_propria_iga_plasma_niche", "Intestinal Lamina Propria IgA Plasma Cell Niche", {"mode": "malt", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("mesenteric_lymph_node_gut_tolerance", "Mesenteric Lymph Node Oral Tolerance Interface", {"mode": "malt", "palette": "sage_teal", "accent": "slate_blue"}),
            ("appendix_mucosa_lymphoid_follicles", "Vermiform Appendix Mucosal Lymphoid Ring", {"mode": "malt", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("age_related_thymic_fatty_involution", "Age-Related Thymic Adipose Involution", {"mode": "hassall", "palette": "muted_ochre", "accent": "lab_graphite"}),
            ("thymoma_cortical_epithelial_lobule", "Thymoma Cortical Epithelial Proliferation", {"mode": "hassall", "palette": "terracotta", "accent": "dusty_plum"}),
            ("digeorge_22q11_thymic_aplasia", "22q11.2 Deletion Congenital Thymic Hypoplasia", {"mode": "hassall", "palette": "lab_graphite", "accent": "slate_blue"}),
            ("madcam1_a4b7_mucosal_gut_homing", "MAdCAM-1 Alpha4-Beta7 Gut Lymphocyte Homing", {"mode": "malt", "palette": "slate_blue", "accent": "terracotta"}),
            ("marrow_long_lived_plasma_cell_niche", "Bone Marrow Long-Lived Plasma Cell Niche", {"mode": "hassall", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("fetal_liver_hematopoietic_island", "Embryonic Fetal Liver Hematopoietic Island", {"mode": "hassall", "palette": "terracotta", "accent": "muted_ochre"}),
            ("yolk_sac_hemangioblast_blood_island", "Yolk Sac Hemangioblast Blood Island", {"mode": "malt", "palette": "terracotta", "accent": "muted_ochre"}),
            ("nalt_nasal_associated_lymphoid_tissue", "Nasal-Associated Lymphoid Tissue NALT", {"mode": "malt", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("malt_lymphoma_lymphoepithelial_lesion", "Extranodal MALT Lymphoma Lymphoepithelial Lesion", {"mode": "malt", "palette": "dusty_plum", "accent": "lab_graphite"}),
            ("systemic_lymphocyte_recirculation_arc", "Blood-Lymph-Node Lymphocyte Recirculation", {"mode": "hassall", "palette": "sage_teal", "accent": "dusty_plum"}),
        ],
    ))

    # 31. arch_myeloid_leukocytes (24 icons)
    specs.extend(_expand_group(
        "myeloid_leukocytes", "cells-immune", "slate_blue", "dusty_plum",
        ["leukocyte", "neutrophil", "eosinophil", "basophil", "monocyte", "myeloid"], ["CL:0000766", "CL:0000775"],
        [
            ("segmented_neutrophil_4_lobes", "Mature Segmented Neutrophil Four-Lobe Nucleus", {"lobes": 4, "gran_n": 8, "gran_r": 1.8}),
            ("band_neutrophil_horseshoe_nucleus", "Band Neutrophil Immature Horseshoe Nucleus", {"lobes": 1, "gran_n": 8, "gran_r": 1.8}),
            ("hypersegmented_neutrophil_6_lobes", "Hypersegmented Six-Lobe Neutrophil B12/Folate", {"lobes": 6, "gran_n": 9, "gran_r": 1.8, "accent": "terracotta"}),
            ("toxic_granulation_dohle_neutrophil", "Reactive Toxic Granulation & Dohle Body", {"lobes": 3, "gran_n": 14, "gran_r": 2.3, "dohle": True, "palette": "muted_ochre"}),
            ("eosinophil_bilobed_red_granules", "Eosinophil Bilobed Nucleus & Eosinophilic Granules", {"lobes": 2, "gran_n": 12, "gran_r": 2.5, "palette": "terracotta", "accent": "dusty_plum"}),
            ("basophil_obscured_dark_granules", "Basophil Dense Metachromatic Granules", {"lobes": 2, "gran_n": 16, "gran_r": 2.9, "palette": "dusty_plum", "accent": "slate_blue"}),
            ("monocyte_kidney_bean_vacuolated", "Classical Monocyte Kidney-Bean Nucleus", {"lobes": 1, "gran_n": 4, "gran_r": 2.4, "palette": "sage_teal", "accent": "slate_blue"}),
            ("promyelocyte_azurophilic_granules", "Bone Marrow Promyelocyte Azurophilic Granules", {"lobes": 1, "gran_n": 12, "gran_r": 2.1, "palette": "dusty_plum", "accent": "terracotta"}),
            ("myelocyte_eccentric_secondary_gran", "Myelocyte Secondary Specific Granules", {"lobes": 1, "gran_n": 10, "gran_r": 1.9, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("metamyelocyte_indented_nucleus", "Metamyelocyte Indented Kidney Nucleus", {"lobes": 2, "gran_n": 8, "gran_r": 1.8, "palette": "slate_blue", "accent": "sage_teal"}),
            ("neutrophil_netosis_chromatin_web", "Neutrophil Extracellular Trap NETosis Web", {"net": True, "palette": "slate_blue", "accent": "terracotta"}),
            ("mast_cell_tissue_metachromatic", "Tissue Mast Cell Round Nucleus & Histamine Granules", {"lobes": 1, "gran_n": 16, "gran_r": 2.6, "palette": "dusty_plum", "accent": "terracotta"}),
            ("macrophage_phagocytic_vacuoles", "Activated Tissue Macrophage Phagocytic Vacuoles", {"lobes": 1, "gran_n": 6, "gran_r": 3.2, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("foam_cell_lipid_laden_macrophage", "Atherosclerotic Lipid-Laden Foam Cell Macrophage", {"lobes": 1, "gran_n": 10, "gran_r": 3.0, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("pelger_huet_bilobed_pince_nez", "Pelger-Huet Anomaly Bilobed Pince-Nez Neutrophil", {"lobes": 2, "gran_n": 7, "gran_r": 1.8, "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("chediak_higashi_giant_fused_granules", "Chediak-Higashi Syndrome Giant Fused Lysosomes", {"lobes": 3, "gran_n": 5, "gran_r": 4.2, "palette": "dusty_plum", "accent": "terracotta"}),
            ("may_hegglin_dohle_neutrophil", "May-Hegglin Anomaly Basophilic Dohle Inclusion", {"lobes": 3, "gran_n": 6, "gran_r": 1.8, "dohle": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("alder_reilly_coarse_granules", "Alder-Reilly Coarse Mucopolysaccharide Granules", {"lobes": 3, "gran_n": 15, "gran_r": 2.7, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("hemophagocytosis_hlh_macrophage", "HLH Hemophagocytic Macrophage Engulfing RBCs", {"lobes": 1, "gran_n": 4, "gran_r": 4.5, "palette": "terracotta", "accent": "slate_blue"}),
            ("gaucher_crumpled_tissue_macrophage", "Gaucher Disease Glucocerebroside Macrophage", {"lobes": 1, "gran_n": 7, "gran_r": 2.2, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("niemann_pick_foamy_histiocyte", "Niemann-Pick Foamy Sphingomyelin Histiocyte", {"lobes": 1, "gran_n": 12, "gran_r": 2.8, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("netosis_cit_h3_mpo_thrombus_web", "Citrullinated Histone H3 MPO NET Web", {"net": True, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("reactive_vacuolated_sepsis_neutrophil", "Septic Vacuolated Left-Shift Neutrophil", {"lobes": 3, "gran_n": 11, "gran_r": 2.4, "dohle": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("nonclassical_patrolling_monocyte", "Non-Classical Vascular Patrolling Monocyte", {"lobes": 2, "gran_n": 4, "gran_r": 2.0, "palette": "sage_teal", "accent": "terracotta"}),
        ],
    ))

    # 32. arch_heme_malignancy (24 icons)
    specs.extend(_expand_group(
        "heme_malignancy", "cells-immune", "dusty_plum", "terracotta",
        ["hematologic_malignancy", "leukemia", "lymphoma", "myeloma", "pathology"], ["MONDO:0004992", "CL:0000081"],
        [
            ("aml_myeloblast_auer_rod_needle", "AML Myeloblast with Azurophilic Auer Rod", {"kind": "auer_rod", "n_rods": 1}),
            ("apl_faggot_cell_auer_rod_bundle", "APL Promyelocyte Faggot Cell Auer Rod Bundle", {"kind": "auer_rod", "n_rods": 5, "palette": "terracotta", "accent": "dusty_plum"}),
            ("all_lymphoblast_high_nc_ratio", "ALL Lymphoblast High Nuclear-to-Cytoplasmic Ratio", {"kind": "other", "hairy": False, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("cll_smudge_basket_ruptured_cell", "CLL Smudge Basket Fragile Lymphocyte", {"kind": "smudge"}),
            ("reed_sternberg_classic_owl_eye", "Hodgkin Reed-Sternberg Binucleate Owl-Eye Cell", {"kind": "reed_sternberg"}),
            ("hodgkin_mononuclear_lacunar_cell", "Nodular Sclerosis Lacunar Hodgkin Cell", {"kind": "reed_sternberg", "palette": "slate_blue", "accent": "terracotta"}),
            ("popcorn_lp_cell_nlphl_lymphoma", "NLPHL Multilobated Popcorn LP Cell", {"kind": "reed_sternberg", "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("myeloma_plasma_cell_clock_face_hof", "Multiple Myeloma Plasma Cell Clock-Face & Hof", {"kind": "plasma_cell"}),
            ("flame_cell_iga_myeloma_plasma_cell", "IgA Myeloma Flame Cell Eosinophilic Rim", {"kind": "plasma_cell", "flame": True, "palette": "terracotta", "accent": "dusty_plum"}),
            ("mott_cell_russell_body_morula", "Mott Cell Russell Body Immunoglobulin Morula", {"kind": "plasma_cell", "mott": True, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("dutcher_body_intranuclear_plasma", "Waldenstrom Dutcher Intranuclear Inclusion Cell", {"kind": "plasma_cell", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("hairy_cell_leukemia_projections", "Hairy Cell Leukemia Circumferential Projections", {"kind": "other", "hairy": True, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("sezary_cerebriform_convoluted_tcell", "Sezary Syndrome Cerebriform Convoluted T-Cell", {"kind": "other", "hairy": False, "palette": "dusty_plum", "accent": "terracotta"}),
            ("burkitt_starry_sky_vacuolated_blast", "Burkitt Lymphoma Lipid-Vacuolated Blast", {"kind": "other", "hairy": False, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("atll_cloverleaf_flower_cell", "HTLV-1 Adult T-Cell Leukemia Flower Cell", {"kind": "reed_sternberg", "palette": "sage_teal", "accent": "terracotta"}),
            ("prolymphocyte_prominent_nucleolus", "B-Prolymphocytic Leukemia Central Nucleolus", {"kind": "auer_rod", "n_rods": 0, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("monoblast_folded_lacy_aml_m5", "AML-M5 Monoblast Folded Lacy Chromatin", {"kind": "other", "hairy": False, "palette": "sage_teal", "accent": "terracotta"}),
            ("erythroleukemia_multinucleate_blast", "Pure Erythroleukemia Multinucleated Erythroblast", {"kind": "reed_sternberg", "palette": "terracotta", "accent": "muted_ochre"}),
            ("megakaryoblast_cytoplasmic_blebs", "Acute Megakaryoblastic Leukemia Blebbed Blast", {"kind": "other", "hairy": True, "palette": "muted_ochre", "accent": "dusty_plum"}),
            ("systemic_mastocytosis_spindle_cell", "Systemic Mastocytosis Atypical Spindle Mast Cell", {"kind": "smudge", "palette": "terracotta", "accent": "muted_ochre"}),
            ("richter_transformation_immunoblast", "CLL Richter Transformation Large Immunoblast", {"kind": "auer_rod", "n_rods": 0, "palette": "dusty_plum", "accent": "terracotta"}),
            ("plasmablastic_lymphoma_eccentric", "Plasmablastic Lymphoma Large Eccentric Blast", {"kind": "plasma_cell", "flame": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("mds_hypogranular_pseudo_pelger", "MDS Hypogranular Pseudo-Pelger-Huet Dysplasia", {"kind": "smudge", "palette": "lab_graphite", "accent": "dusty_plum"}),
            ("cll_gumprecht_shadow_smudge_cluster", "CLL Gumprecht Nuclear Shadow Smudge", {"kind": "smudge", "palette": "slate_blue", "accent": "dusty_plum"}),
        ],
    ))

    # 33. arch_transfusion_apheresis (22 icons)
    specs.extend(_expand_group(
        "transfusion_apheresis", "clinical-medical", "terracotta", "slate_blue",
        ["transfusion", "blood_bank", "apheresis", "blood_component"], ["MESH:D001803", "MESH:D001780"],
        [
            ("packed_rbc_transfusion_unit_bag", "Packed Red Blood Cell Transfusion Unit", {"mode": "bag", "fill_y": 50, "palette": "slate_blue", "accent": "terracotta"}),
            ("fresh_frozen_plasma_ffp_unit", "Fresh Frozen Plasma FFP Coagulation Unit", {"mode": "bag", "fill_y": 48, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("cryoprecipitate_fibrinogen_vwf_bag", "Cryoprecipitate Fibrinogen-vWF-FVIII Unit", {"mode": "bag", "fill_y": 64, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("platelet_concentrate_apheresis_bag", "Apheresis Platelet Concentrate Agitator Bag", {"mode": "bag", "fill_y": 56, "palette": "muted_ochre", "accent": "muted_ochre"}),
            ("leukoreduced_whole_blood_unit", "Leukoreduced Whole Blood Transfusion Unit", {"mode": "bag", "fill_y": 44, "palette": "terracotta", "accent": "terracotta"}),
            ("washed_saline_rbc_iga_deficiency", "Saline-Washed Packed RBC Unit", {"mode": "bag", "fill_y": 54, "palette": "sage_teal", "accent": "terracotta"}),
            ("gamma_irradiated_blood_component", "Gamma-Irradiated TA-GvHD-Safe Blood Unit", {"mode": "bag", "fill_y": 52, "palette": "dusty_plum", "accent": "terracotta"}),
            ("cord_blood_hsc_cryopreservation_bag", "Umbilical Cord Blood HSC Cryopreservation Bag", {"mode": "bag", "fill_y": 58, "palette": "slate_blue", "accent": "sage_teal"}),
            ("autologous_hsc_graft_infusion_bag", "Autologous Hematopoietic Stem Cell Graft Bag", {"mode": "bag", "fill_y": 52, "palette": "sage_teal", "accent": "slate_blue"}),
            ("massive_transfusion_balanced_unit", "Massive Transfusion 1:1:1 Balanced Unit", {"mode": "bag", "fill_y": 46, "palette": "terracotta", "accent": "muted_ochre"}),
            ("centrifugal_apheresis_separation_bowl", "Centrifugal Apheresis Density Separation Bowl", {"mode": "bowl", "palette": "slate_blue", "accent": "terracotta"}),
            ("therapeutic_plasma_exchange_tpe", "Therapeutic Plasma Exchange Plasmapheresis", {"mode": "bowl", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("erythrocytapheresis_sickle_exchange", "Automated Erythrocytapheresis Red Cell Exchange", {"mode": "bowl", "palette": "terracotta", "accent": "sage_teal"}),
            ("leukapheresis_cd34_stem_collection", "Peripheral CD34+ Stem Cell Leukapheresis", {"mode": "bowl", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("extracorporeal_photopheresis_circuit", "Extracorporeal Photopheresis Lymphocyte Bowl", {"mode": "bowl", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("intraoperative_autologous_cell_saver", "Intraoperative Autologous Red Cell Salvage", {"mode": "bowl", "palette": "lab_graphite", "accent": "terracotta"}),
            ("acute_hemolytic_transfusion_reaction", "Acute Hemolytic ABO Transfusion Reaction", {"mode": "bag", "fill_y": 60, "palette": "terracotta", "accent": "dusty_plum"}),
            ("trali_transfusion_lung_injury_bag", "TRALI Anti-HLA Donor Plasma Neutrophil Trigger", {"mode": "bag", "fill_y": 49, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("taco_transfusion_circulatory_overload", "TACO Transfusion-Associated Volume Overload", {"mode": "bag", "fill_y": 40, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("buffy_coat_density_gradient_bowl", "Buffy Coat Leukocyte-Platelet Separation", {"mode": "bowl", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("pathogen_reduced_platelet_unit", "Pathogen-Reduced Amotosalen Platelet Unit", {"mode": "bag", "fill_y": 55, "palette": "sage_teal", "accent": "sage_teal"}),
            ("hboc_synthetic_oxygen_carrier_bag", "Cell-Free Hemoglobin Oxygen Carrier Unit", {"mode": "bag", "fill_y": 51, "palette": "lab_graphite", "accent": "terracotta"}),
        ],
    ))

    # 34. arch_hemostasis_assays (20 icons)
    specs.extend(_expand_group(
        "hemostasis_assays", "labware-assays", "slate_blue", "sage_teal",
        ["hematology_lab", "coagulation_assay", "diagnostics", "aggregometry"], ["OBI:0000070", "MESH:D001775"],
        [
            ("impedance_cbc_aperture_scatter", "Automated CBC Impedance & Optical Counter", {"mode": "scatter"}),
            ("five_part_wbc_differential_scatter", "Five-Part WBC Differential Flow Scattergram", {"mode": "scatter", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("immunophenotyping_leukemia_flow_plot", "Acute Leukemia Immunophenotyping Flow Plot", {"mode": "scatter", "palette": "dusty_plum", "accent": "terracotta"}),
            ("reticulocyte_fluorescence_scatter", "Automated Reticulocyte RNA Fluorescence Plot", {"mode": "scatter", "palette": "terracotta", "accent": "sage_teal"}),
            ("peripheral_blood_smear_slide", "Peripheral Blood Smear Feathered-Edge Slide", {"mode": "strip", "palette": "terracotta", "accent": "dusty_plum"}),
            ("hemoglobin_electrophoresis_strip", "Hemoglobin Electrophoresis Cellulose Strip", {"mode": "strip", "palette": "slate_blue", "accent": "terracotta"}),
            ("capillary_zone_hb_variant_bands", "Capillary Zone Electrophoresis HbA/S/C Bands", {"mode": "strip", "palette": "sage_teal", "accent": "muted_ochre"}),
            ("vwf_multimer_agarose_gel_ladder", "vWF Multimer Agarose Electrophoresis Ladder", {"mode": "strip", "palette": "dusty_plum", "accent": "slate_blue"}),
            ("esr_erythrocyte_sedimentation_column", "Erythrocyte Sedimentation Rate ESR Column", {"mode": "strip", "palette": "lab_graphite", "accent": "terracotta"}),
            ("aggregometry_normal_collagen_trace", "Light-Transmission Platelet Aggregometry Trace", {"mode": "aggregometry", "biphasic": False}),
            ("aggregometry_adp_biphasic_wave", "ADP-Induced Biphasic Platelet Aggregometry", {"mode": "aggregometry", "biphasic": True, "palette": "muted_ochre", "accent": "terracotta"}),
            ("aggregometry_ristocetin_vwf_response", "Ristocetin-Induced vWF Agglutination Curve", {"mode": "aggregometry", "biphasic": False, "palette": "sage_teal", "accent": "dusty_plum"}),
            ("thrombin_generation_calibrated_curve", "Calibrated Automated Thrombin Generation Curve", {"mode": "aggregometry", "tga": True, "palette": "terracotta", "accent": "slate_blue"}),
            ("high_shear_platelet_closure_trace", "High-Shear Collagen-ADP Closure Time Trace", {"mode": "aggregometry", "biphasic": True, "palette": "slate_blue", "accent": "sage_teal"}),
            ("mixing_study_factor_deficiency_curve", "1:1 Mixing Study Factor Deficiency Correction", {"mode": "aggregometry", "tga": True, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("mixing_study_inhibitor_noncorrection", "1:1 Mixing Study Inhibitor Non-Correction", {"mode": "aggregometry", "tga": True, "palette": "dusty_plum", "accent": "terracotta"}),
            ("bethesda_fviii_inhibitor_titration", "Bethesda Unit Factor VIII Inhibitor Titration", {"mode": "strip", "palette": "terracotta", "accent": "slate_blue"}),
            ("anti_xa_chromogenic_heparin_assay", "Chromogenic Anti-Xa Heparin Activity Strip", {"mode": "strip", "palette": "sage_teal", "accent": "slate_blue"}),
            ("osmotic_fragility_hemolysis_curve", "Erythrocyte Osmotic Fragility Lysis Curve", {"mode": "aggregometry", "biphasic": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("mrd_minimal_residual_disease_flow", "Minimal Residual Disease MRD Multiparameter Flow", {"mode": "scatter", "palette": "sage_teal", "accent": "muted_ochre"}),
        ],
    ))

    # 35. arch_vascular_interventions (20 icons)
    specs.extend(_expand_group(
        "vascular_interventions", "clinical-medical", "slate_blue", "terracotta",
        ["vascular_intervention", "stent", "catheter", "cell_therapy", "hematology_therapy"], ["MESH:D015607", "MESH:D064987"],
        [
            ("balloon_angioplasty_stenotic_artery", "Percutaneous Balloon Angioplasty Dilation", {"mode": "stent"}),
            ("drug_eluting_coronary_stent_lattice", "Drug-Eluting Endovascular Stent Lattice", {"mode": "stent", "palette": "slate_blue", "accent": "sage_teal"}),
            ("covered_stent_graft_aortic_repair", "Endovascular Covered Stent-Graft Aortic Repair", {"mode": "stent", "palette": "lab_graphite", "accent": "terracotta"}),
            ("mechanical_thrombectomy_stent_retriever", "Mechanical Thrombectomy Stent-Retriever Mesh", {"mode": "stent", "palette": "terracotta", "accent": "muted_ochre"}),
            ("venous_iliac_stent_recanalization", "Iliocaval Venous Stent Recanalization", {"mode": "stent", "palette": "slate_blue", "accent": "dusty_plum"}),
            ("bone_marrow_trephine_biopsy_needle", "Bone Marrow Core Trephine Biopsy Needle", {"mode": "needle", "palette": "lab_graphite", "accent": "terracotta"}),
            ("tunneled_central_venous_catheter", "Tunneled Dual-Lumen Central Venous Catheter", {"mode": "needle", "palette": "slate_blue", "accent": "sage_teal"}),
            ("picc_peripherally_inserted_catheter", "Peripherally Inserted Central Venous Catheter", {"mode": "needle", "palette": "sage_teal", "accent": "slate_blue"}),
            ("apheresis_high_flow_venous_catheter", "High-Flow Dual-Lumen Apheresis Catheter", {"mode": "needle", "palette": "terracotta", "accent": "slate_blue"}),
            ("aspiration_thrombectomy_catheter_tip", "Large-Bore Aspiration Thrombectomy Catheter", {"mode": "needle", "palette": "dusty_plum", "accent": "terracotta"}),
            ("surgical_endarterectomy_plaque_peel", "Carotid Endarterectomy Plaque Resection", {"mode": "stent", "palette": "muted_ochre", "accent": "terracotta"}),
            ("saphenous_vein_coronary_bypass_graft", "Autologous Saphenous Vein Bypass Conduit", {"mode": "stent", "palette": "terracotta", "accent": "slate_blue"}),
            ("hemodialysis_av_fistula_access_graft", "Hemodialysis Arteriovenous Access Graft", {"mode": "stent", "palette": "dusty_plum", "accent": "sage_teal"}),
            ("endovascular_aneurysm_coiling_catheter", "Endovascular Saccular Aneurysm Coil Delivery", {"mode": "needle", "palette": "muted_ochre", "accent": "slate_blue"}),
            ("car_t_cd19_b_lymphoma_synapse", "CD19-Directed CAR-T Lymphoma Cytolytic Synapse", {"mode": "car_t"}),
            ("car_t_bcma_multiple_myeloma_synapse", "BCMA-Directed CAR-T Multiple Myeloma Synapse", {"mode": "car_t", "palette": "dusty_plum", "accent": "terracotta"}),
            ("bispecific_t_cell_engager_cd3_cd19", "Bispecific T-Cell Engager CD3-CD19 Bridge", {"mode": "car_t", "palette": "sage_teal", "accent": "dusty_plum"}),
            ("anti_cd20_monoclonal_b_cell_lysis", "Anti-CD20 Antibody B-Cell Cytolysis", {"mode": "car_t", "palette": "slate_blue", "accent": "muted_ochre"}),
            ("gene_edited_hsc_lentiviral_infusion", "Ex-Vivo Gene-Edited HSC Engraftment Synapse", {"mode": "car_t", "palette": "sage_teal", "accent": "terracotta"}),
            ("antibody_drug_conjugate_myeloid_kill", "CD33 Antibody-Drug Conjugate Myeloid Targeting", {"mode": "car_t", "palette": "terracotta", "accent": "slate_blue"}),
        ],
    ))

    # 36. arch_vascular_signaling (20 icons)
    specs.extend(_expand_group(
        "vascular_signaling", "signaling-arrows", "slate_blue", "terracotta",
        ["signaling", "hematology_pathway", "vascular_pathway", "cytokine"], ["GO:0007165", "GO:0030097"],
        [
            ("epo_epor_jak2_stat5_axis", "EPO-EPOR-JAK2-STAT5 Erythropoiesis Axis", {"nodes": 3, "inhib": False, "palette": "terracotta", "accent": "muted_ochre"}),
            ("tpo_mpl_jak2_stat3_megakaryocyte", "TPO-MPL-JAK2-STAT3 Megakaryocyte Axis", {"nodes": 3, "inhib": False, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("gcsf_csf3r_granulopoiesis_pathway", "G-CSF-CSF3R-STAT3 Granulopoiesis Pathway", {"nodes": 3, "inhib": False, "palette": "slate_blue", "accent": "sage_teal"}),
            ("vegf_vegfr2_pi3k_akt_survival", "VEGF-VEGFR2-PI3K-Akt Endothelial Survival", {"nodes": 4, "inhib": False, "palette": "terracotta", "accent": "sage_teal"}),
            ("vegf_vegfr2_plcg_erk_sprouting", "VEGF-VEGFR2-PLCgamma-ERK Proliferation", {"nodes": 4, "inhib": False, "palette": "sage_teal", "accent": "terracotta"}),
            ("dll4_notch1_nicd_stalk_repression", "Dll4-Notch1-NICD Stalk Cell VEGFR2 Repression", {"nodes": 3, "inhib": True, "palette": "slate_blue", "accent": "dusty_plum"}),
            ("ang1_tie2_foxo1_vessel_quiescence", "Ang1-Tie2-Akt-FOXO1 Vessel Quiescence", {"nodes": 4, "inhib": True, "palette": "sage_teal", "accent": "slate_blue"}),
            ("pdgfb_pdgfrb_pericyte_recruitment", "PDGF-B-PDGFRbeta Pericyte Recruitment Axis", {"nodes": 3, "inhib": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("tgfb_alk1_endoglin_smad1_5_hht", "TGF-Beta-ALK1-Endoglin-SMAD1/5 Vascular Axis", {"nodes": 4, "inhib": False, "palette": "dusty_plum", "accent": "sage_teal"}),
            ("s1p_s1p1_rac1_endothelial_barrier", "S1P-S1P1-Gi-Rac1 Endothelial Barrier Axis", {"nodes": 3, "inhib": False, "palette": "sage_teal", "accent": "muted_ochre"}),
            ("cxcl12_cxcr4_hsc_homing_signaling", "CXCL12-CXCR4 HSC Marrow Homing Signaling", {"nodes": 4, "inhib": False, "palette": "slate_blue", "accent": "terracotta"}),
            ("scf_ckit_stem_cell_maintenance", "SCF-c-KIT Hematopoietic Stem Cell Survival", {"nodes": 3, "inhib": False, "palette": "muted_ochre", "accent": "slate_blue"}),
            ("hepcidin_ferroportin_iron_blockade", "Hepcidin-Ferroportin Iron Export Blockade", {"nodes": 3, "inhib": True, "palette": "terracotta", "accent": "lab_graphite"}),
            ("hif1a_vhl_phd2_oxygen_sensing", "HIF-1alpha-PHD2-VHL Hypoxia EPO Induction", {"nodes": 4, "inhib": False, "palette": "slate_blue", "accent": "muted_ochre"}),
            ("thrombin_par1_gq_rhoa_contraction", "Thrombin-PAR1-Gq-RhoA Endothelial Contraction", {"nodes": 4, "inhib": False, "palette": "terracotta", "accent": "dusty_plum"}),
            ("no_sgc_cgmp_pkg_vsmc_relaxation", "NO-sGC-cGMP-PKG Smooth Muscle Relaxation", {"nodes": 4, "inhib": False, "palette": "sage_teal", "accent": "slate_blue"}),
            ("pgi2_ip_gs_camp_platelet_brake", "Prostacyclin-IP-Gs-cAMP Platelet Inhibition", {"nodes": 3, "inhib": True, "palette": "sage_teal", "accent": "terracotta"}),
            ("txa2_tp_gq_plc_platelet_amplify", "TXA2-TP-Gq-PLCbeta Platelet Amplification", {"nodes": 4, "inhib": False, "palette": "muted_ochre", "accent": "terracotta"}),
            ("adp_p2y12_gi_integrin_inside_out", "ADP-P2Y12-Gi-PI3K Integrin Inside-Out Signal", {"nodes": 4, "inhib": False, "palette": "dusty_plum", "accent": "muted_ochre"}),
            ("complement_c5a_c5ar1_vascular_inflam", "Complement C5a-C5aR1 Endothelial Activation", {"nodes": 3, "inhib": False, "palette": "terracotta", "accent": "slate_blue"}),
        ],
    ))

    return specs


# ---------------------------------------------------------------------------
# Strict Bounds [14, 14, 114, 114] & Primitive Count [8, 50] Verification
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
            x, y = float(tokens[i]), float(tokens[i + 1])
            cx, cy = x, y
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
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            xs.append(x); ys.append(y)
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            xs.extend([cx, cx + dx, cx + rx, cx - rx])
            ys.extend([cy, cy + dy, cy + ry, cy - ry])
            cx += dx; cy += dy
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
            ry_m = max(rx, ry) if el.attrib.get("transform") else ry
            bx0, by0, bx1, by1 = cx - rm - sw, cy - ry_m - sw, cx + rm + sw, cy + ry_m + sw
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
    return prims, (min_x, min_y, max_x, max_y)


def generate_records() -> List[Dict[str, Any]]:
    specs = build_catalog()
    assert len(specs) == TARGET_COUNT, f"Expected {TARGET_COUNT} specs, got {len(specs)}"
    used_archs = {s["arch"] for s in specs}
    assert len(used_archs) >= 32, f"Expected >= 32 archetypes, got {len(used_archs)}"

    records: List[Dict[str, Any]] = []
    geom_issues: List[str] = []

    for s in specs:
        p = PALETTES[s["palette"]]
        sec = PALETTES[s["accent"]]
        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(p, sec, s["params"])
        els = apply_state_marker(els, p, sec, s["params"])
        svg_text = svg_doc(f"{s['id']} | {s['title']} ({s['arch']})", els)

        prims, (x0, y0, x1, y1) = check_svg_geometry(svg_text)
        if not (8 <= prims <= 50):
            geom_issues.append(f"{s['id']} ({s['arch']}): prim_count={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            geom_issues.append(f"{s['id']} ({s['arch']}): bounds=({x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}) outside [14,14,114,114]")

        records.append({
            "id": s["id"],
            "title": s["title"],
            "category": s["category"],
            "collection": DOMAIN_TITLE,
            "palette": s["palette"],
            "tags": s["tags"],
            "ontology": s["ontology"],
            "svg": svg_text,
        })

    if geom_issues:
        raise AssertionError(f"Geometry/primitive violations ({len(geom_issues)}):\n" + "\n".join(geom_issues[:20]))
    return records


def main() -> int:
    records = generate_records()
    summary = kit.write_v2_shard(4, records, PREFIX, TARGET_COUNT, DOMAIN_TITLE)
    summary["archetypes"] = len(ARCHETYPE_RENDERERS)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
