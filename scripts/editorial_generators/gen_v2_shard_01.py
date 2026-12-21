#!/usr/bin/env python3
"""Swarm Agent V2-01: Advanced Immunology, Tumor Microenvironment, Antibody Engineering & Vaccine Modalities (850 icons).

Generates 850 scientifically accurate, CC0-1.0 Editorial Flat-Scientific SVG icons
across 36 genuinely distinct geometric archetype renderers and writes:
  corpus/editorial_scientific/expansion_50k/shard_v2_01.jsonl.zst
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

DOMAIN_TITLE = "Advanced Immunology & Immunotherapy"
PREFIX = "fs_ed_imm2_"
TARGET_COUNT = 850


# ---------------------------------------------------------------------------
# Reusable vector geometry helpers (strictly clamped within [14, 14, 114, 114])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def dashed_circle(
    cx: float, cy: float, r: float, *, fill: str = "none", stroke: str, sw: float = 1.1, dash: str = "3 2"
) -> str:
    d = f"M {fmt(cx - r)} {fmt(cy)} A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx + r)} {fmt(cy)} A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx - r)} {fmt(cy)}"
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 3.8,
    dash: str | None = None,
    inhib: bool = False,
) -> List[str]:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    els = [line(clamp(x1), clamp(y1), clamp(x2), clamp(y2), stroke=stroke, sw=sw, role="detail", dash=dash)]
    if inhib:
        els.append(
            line(
                clamp(x2 - nx * head * 0.9),
                clamp(y2 - ny * head * 0.9),
                clamp(x2 + nx * head * 0.9),
                clamp(y2 + ny * head * 0.9),
                stroke=stroke,
                sw=sw + 0.15,
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (clamp(bx + nx * head * 0.56), clamp(by + ny * head * 0.56))
        p2 = (clamp(bx - nx * head * 0.56), clamp(by - ny * head * 0.56))
        els.append(
            path(
                f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(clamp(x2))} {fmt(clamp(y2))} L {fmt(p2[0])} {fmt(p2[1])}",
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
    pts: List[Tuple[float, float]] = []
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase)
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


def dendritic_star(
    cx: float, cy: float, r_body: float, r_arm: float, n_arms: int, phase: float = 0.0
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n_arms * 2):
        th = math.pi * i / n_arms + phase
        r = r_arm if (i % 2 == 0) else r_body
        if i % 2 == 0:
            r *= 0.88 + 0.14 * math.sin(i * 1.9 + phase)
        pts.append((clamp(cx + r * math.cos(th)), clamp(cy + r * math.sin(th))))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % len(pts)][0]), 0.5 * (pts[i][1] + pts[(i + 1) % len(pts)][1]))
        for i in range(len(pts))
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(len(pts)):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def ig_domain_pill(
    cx: float, cy: float, rx: float, ry: float, rot_deg: float, fill: str, stroke: str, sw: float = 1.25
) -> str:
    tf = f"rotate({fmt(rot_deg)} {fmt(cx)} {fmt(cy)})" if abs(rot_deg) > 0.1 else None
    return ellipse(cx, cy, rx, ry, fill=fill, stroke=stroke, sw=sw, role="contour", transform=tf)


def mini_igg(cx: float, cy: float, sc: float, rot_deg: float, p: Dict[str, str]) -> str:
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(x: float, y: float) -> Tuple[float, float]:
        return (clamp(cx + (x * ca - y * sa) * sc), clamp(cy + (x * sa + y * ca) * sc))

    p0, p1, p2, p3 = xf(0, 7.5), xf(0, 0), xf(-5.5, -6.5), xf(5.5, -6.5)
    l1, l2 = xf(-7.2, -4.5), xf(-3.2, -7.8)
    r1, r2 = xf(7.2, -4.5), xf(3.2, -7.8)
    d = (
        f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(p1[0])} {fmt(p1[1])} "
        f"L {fmt(p2[0])} {fmt(p2[1])} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p3[0])} {fmt(p3[1])} "
        f"M {fmt(l1[0])} {fmt(l1[1])} L {fmt(l2[0])} {fmt(l2[1])} "
        f"M {fmt(r1[0])} {fmt(r1[1])} L {fmt(r2[0])} {fmt(r2[1])}"
    )
    return path(d, fill="none", stroke=p["stroke"], sw=1.3, role="contour")


def dot_cloud_path(pts: Sequence[Tuple[float, float]], r: float, fill: str, stroke: str) -> str:
    rs, r2s = fmt(r), fmt(2.0 * r)
    cmds = [
        f"M {fmt(clamp(x) - r)} {fmt(clamp(y))} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        for x, y in pts
    ]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=0.9, role="detail")


# ===========================================================================
# 36 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 1. CAR-T / CAR-NK / CAR-M Receptor Constructs -------------------------
def arch_car_t_construct(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gen = sp.get("gen", 2)  # 1, 2, 3, 4 (armored), 5 (universal/switch)
    hinge = sp.get("hinge", "short")
    cell_type = sp.get("cell", "t")  # t, nk, m
    seed = sp.get("seed", 1)
    y_mem = 60.0 + (seed % 3 - 1) * 2.0

    # Lipid bilayer with gap for transmembrane domain
    els.extend(lipid_bilayer(20, 108, y_mem, 5.8, PALETTES["lab_graphite"], head_r=1.9, gap_ranges=[(58, 70)], max_heads_per_leaflet=12))

    # Transmembrane alpha-helix barrel
    els.append(rect(61, y_mem - 7.5, 6, 15.0, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Hinge / spacer
    h_len = 11.0 if hinge == "long" else (7.0 if hinge == "med" else 4.5)
    y_scfv = y_mem - 7.5 - h_len
    els.append(line(64, y_mem - 7.5, 64, y_scfv + 2, stroke=p["stroke"], sw=1.4, role="contour"))
    if hinge == "long":
        els.append(ellipse(64, y_mem - 7.5 - h_len * 0.5, 4.2, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Extracellular antigen-binding domain (scFv VH+VL with linker, or VHH, or universal adapter)
    if gen == 5:
        # Universal/switchable adapter CAR docking soluble bridge
        els.append(path(f"M 56 {fmt(y_scfv)} Q 64 {fmt(y_scfv + 6)} 72 {fmt(y_scfv)} L 70 {fmt(y_scfv - 8)} Q 64 {fmt(y_scfv - 3)} 58 {fmt(y_scfv - 8)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64, clamp(y_scfv - 11, 24, 48), 6.5, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(59, clamp(y_scfv - 16, 20, 44)), (69, clamp(y_scfv - 16, 20, 44)), (64, clamp(y_scfv - 22, 17, 38))], fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    else:
        # Paired VH and VL domains + flexible GS linker
        spread = 6.2 + (seed % 3) * 0.7
        els.append(ellipse(64 - spread, y_scfv - 6.5, 5.5, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64 + spread, y_scfv - 6.5, 5.5, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M {fmt(64 - spread)} {fmt(y_scfv - 14.5)} Q 64 {fmt(y_scfv - 21)} {fmt(64 + spread)} {fmt(y_scfv - 14.5)}", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        # Bound tumor antigen epitope above scFv if seed % 2 == 0
        if seed % 2 == 0:
            els.append(polygon(regular_polygon_pts(64, clamp(y_scfv - 20, 22, 42), 5.2, 5 + (seed % 3)), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Intracellular signaling modules stacked vertically
    y_cur = y_mem + 10.0
    n_costim = 0 if gen == 1 else (1 if gen in (2, 5) else 2)
    for k in range(n_costim):
        col = sec if (k == 0) else p
        els.append(rect(57.5, y_cur, 13.0, 7.2, rx=2.5, fill=col["base"], stroke=col["stroke"], sw=1.2, role="contour"))
        y_cur += 8.6

    # CD3zeta / DAP12 / FcRgamma / Megf10 ITAM tail
    n_itams = 3 if cell_type == "t" else (2 if cell_type == "nk" else 2)
    els.append(rect(59.0, y_cur, 10.0, min(109.0 - y_cur, 6.0 + n_itams * 4.5), rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    for j in range(n_itams):
        iy = clamp(y_cur + 4.0 + j * 4.4, 70, 106)
        els.append(line(61.5, iy, 66.5, iy, stroke=p["stroke"], sw=1.05, role="detail"))

    # Armored / TRUCK 4th-gen secreted cytokine payload or NK/M enhancer badge
    if gen == 4:
        pts = [(84, y_mem + 16), (92, y_mem + 22), (86, y_mem + 29), (95, y_mem + 34)]
        els.append(dot_cloud_path(pts, 2.5, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(74, y_mem + 24, 82, y_mem + 22, sec["stroke"], sw=1.1, head=3.2))
    elif cell_type in ("nk", "m"):
        # Side adaptor dimer (DAP10/DAP12 or Syk/PI3K recruitment)
        els.append(ellipse(44, y_mem + 18, 6.0, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(56, y_mem + 18, 50.5, y_mem + 18, sec["stroke"], sw=1.05, head=3.0))
    return els


# --- 2. Logic-Gated CARs (AND / NOT / OR / IF-THEN) ------------------------
def arch_logic_gated_car(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gate = sp.get("gate", "and")  # and, not, or, syn_notch
    seed = sp.get("seed", 1)
    y_mem = 62.0

    els.extend(lipid_bilayer(18, 110, y_mem, 5.5, PALETTES["lab_graphite"], head_r=1.85, gap_ranges=[(38, 48), (80, 90)], max_heads_per_leaflet=12))

    # Left receptor (Primary / Sensor)
    els.append(rect(40.5, y_mem - 7, 5, 14, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(38.5, y_mem - 16, 4.5, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(47.5, y_mem - 16, 4.5, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(43, y_mem - 28, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Right receptor (Costim / Inhibitory iCAR / Secondary)
    els.append(rect(82.5, y_mem - 7, 5, 14, rx=2, fill=sec["shade"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(80.5, y_mem - 16, 4.5, 6.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(89.5, y_mem - 16, 4.5, 6.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(polygon(regular_polygon_pts(85, y_mem - 28, 5.2, 4 + (seed % 3)), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Intracellular signaling domains + logic convergence node
    els.append(rect(38.5, y_mem + 9, 9, 12, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(80.5, y_mem + 9, 9, 12, rx=2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Logic gate junction box at bottom center
    if gate == "and":
        # D-shaped AND gate symbol
        els.append(path("M 56 88 L 65 88 A 9 9 0 0 1 65 106 L 56 106 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(43, 84, 56, 93, p["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(85, 84, 56, 101, sec["stroke"], sw=1.15, head=3.2))
    elif gate == "not":
        # Inhibitory iCAR T-bar blocking activating signal
        els.append(circle(64, 96, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(43, 84, 57, 94, p["stroke"], sw=1.2, head=3.4))
        els.extend(arrow_seg(85, 84, 73, 94, sec["stroke"], sw=1.3, head=4.2, inhib=True))
    elif gate == "or":
        # Curved OR gate shield
        els.append(path("M 54 88 Q 60 97 54 106 Q 68 106 75 97 Q 68 88 54 88 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(43, 84, 56, 92, p["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(85, 84, 56, 102, sec["stroke"], sw=1.15, head=3.2))
    else:
        # Synthetic Notch cleavage -> TF transcription of second CAR
        els.append(circle(43, 96, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(43, 83, 43, 89.5, p["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(50, 96, 76, 96, p["stroke"], sw=1.2, head=3.5, dash="3 2"))
        els.append(rect(78, 90, 14, 12, rx=3, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    return els


# --- 3. Engineered Antibodies & Isotypes (IgG/IgA/IgM/IgE/IgD/Fc) ----------
def arch_engineered_antibody(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    iso = sp.get("iso", "igg")  # igg, iga_dimer, igm_pentamer, ige, igd, fc_eng
    fc_mod = sp.get("fc_mod", "none")  # none, lala, afuc, yte, hexamer
    hinge_n = sp.get("hinge_n", 2)
    seed = sp.get("seed", 1)

    if iso == "igm_pentamer":
        # Pentameric IgM star with central J-chain ring
        els.append(circle(64, 64, 11.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        n_arms = 6 if fc_mod == "hexamer" else 5
        for i in range(n_arms):
            ang = math.radians(-90 + i * (360.0 / n_arms) + (seed % 3) * 6)
            mx = 64 + 27 * math.cos(ang)
            my = 64 + 27 * math.sin(ang)
            els.append(mini_igg(mx, my, 1.45, math.degrees(ang) + 90, p))
        return els

    if iso == "iga_dimer":
        # Tail-to-tail dimeric IgA linked by J-chain + secretory component & Fab antigen tips
        els.append(mini_igg(40, 64, 2.0, -90, p))
        els.append(mini_igg(88, 64, 2.0, 90, p))
        els.append(ellipse(64, 64, 7.5, 4.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(line(54, 60, 74, 60, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(line(54, 68, 74, 68, stroke=p["shade"], sw=1.0, role="detail"))
        for ax, ay in ((24, 52), (24, 76), (104, 52), (104, 76)):
            els.append(circle(ax, ay, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        if seed % 2 == 0:
            # Secretory component wrapping Fc-Fc junction
            els.append(path("M 48 54 Q 64 46 80 54 Q 84 64 80 74 Q 64 82 48 74", fill="none", stroke=sec["stroke"], sw=1.35, role="contour", dash="3.5 2"))
        return els

    # Monomeric IgG / IgE / IgD / Fc-engineered with accurate Heavy + Light Fab pairing
    # Fc CH2 & CH3 (and CH4 for IgE)
    fc_doms = 3 if iso == "ige" else 2
    y_bot = 104.0 if fc_doms == 3 else 100.0
    step = 11.5 if fc_doms == 3 else 13.0
    for k in range(fc_doms):
        yy = y_bot - k * step
        els.append(ellipse(58.5, yy, 4.6, 5.6, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(69.5, yy, 4.6, 5.6, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Hinge disulfide bridges
    y_hinge = y_bot - fc_doms * step + 2.0
    for j in range(hinge_n):
        hy = y_hinge - j * 2.8
        els.append(line(58.5, hy, 69.5, hy, stroke=sec["stroke"], sw=1.15, role="detail"))

    # Fab arms: Heavy (CH1 + VH) paired parallel with Light (CL + VL)
    arm_ang = 36.0 + (seed % 4) * 4.0
    for side in (-1, 1):
        rad = math.radians(-90 + side * arm_ang)
        ux, uy = math.cos(rad), math.sin(rad)
        nx, ny = -uy * side, ux * side  # outward normal for light chain
        # Heavy chain CH1 & VH
        for idx, dist in enumerate((13.0, 26.5)):
            hx = clamp(64 + side * 4.5 + ux * dist)
            hy = clamp(y_hinge - 2.0 + uy * dist)
            els.append(ig_domain_pill(hx, hy, 4.4, 6.2, side * arm_ang, p["base"] if idx == 0 else p["tint"], p["stroke"], 1.25))
            # Paired Light chain CL & VL
            lx = clamp(hx + nx * 8.6)
            ly = clamp(hy + ny * 8.6)
            els.append(ig_domain_pill(lx, ly, 3.8, 5.8, side * arm_ang, sec["base"] if idx == 0 else sec["tint"], sec["stroke"], 1.2))

    # Fc glycan or engineering badges
    if fc_mod == "afuc":
        els.append(polygon(regular_polygon_pts(64, y_bot - step, 3.8, 6), fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))
    elif fc_mod in ("lala", "yte"):
        els.append(circle(58.5, y_bot - step, 2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(69.5, y_bot - step, 2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 4. Bispecifics, Nanobodies, ADCs & Fragment Formats -------------------
def arch_bispecific_format(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    fmt_kind = sp.get("kind", "bite")  # bite, trike, vhh, adc, asymmetric_bsab, immunocytokine
    seed = sp.get("seed", 1)

    if fmt_kind == "bite":
        # Tandem scFv bispecific T-cell engager (4 variable domains connected by GS linkers)
        xs = [28.0, 44.0, 84.0, 100.0]
        for idx, x in enumerate(xs):
            cp = p if idx < 2 else sec
            fill = cp["base"] if (idx % 2 == 0) else cp["tint"]
            els.append(ellipse(x, 64 + (seed % 3 - 1) * 4, 6.8, 11.5, fill=fill, stroke=cp["stroke"], sw=1.35, role="contour"))
        y0 = 64 + (seed % 3 - 1) * 4
        els.append(path(f"M 28 {fmt(y0 - 12)} Q 36 {fmt(y0 - 20)} 44 {fmt(y0 - 12)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(f"M 84 {fmt(y0 - 12)} Q 92 {fmt(y0 - 20)} 100 {fmt(y0 - 12)}", fill="none", stroke=sec["stroke"], sw=1.15, role="detail"))
        els.append(path(f"M 51 {fmt(y0)} Q 64 {fmt(y0 + 12)} 77 {fmt(y0)}", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4, role="contour"))
        # Target & T-cell epitopes on sides
        els.append(circle(36, y0 + 22, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(polygon(regular_polygon_pts(92, y0 + 22, 5.6, 5), fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    elif fmt_kind == "trike":
        # Trispecific NK engager (2 scFv/VHH + central IL-15 cytokine linker)
        els.append(ellipse(30, 64, 9, 13, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(98, 64, 9, 13, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 64, 12.5, 6, rot_deg=seed * 15), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 5.2, fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        els.append(line(39.5, 64, 51.5, 64, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(76.5, 64, 88.5, 64, stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(64, 50, 64, 34, PALETTES["muted_ochre"]["stroke"], sw=1.15, head=3.5))
        els.extend(arrow_seg(30, 78, 30, 94, p["stroke"], sw=1.15, head=3.5))
        els.extend(arrow_seg(98, 78, 98, 94, sec["stroke"], sw=1.15, head=3.5))
    elif fmt_kind == "vhh":
        # Single-domain camelid VHH nanobody with extended CDR3 loop (mono/bi/trivalent)
        n_units = 1 + (seed % 3)
        xs = [64.0] if n_units == 1 else ([44.0, 84.0] if n_units == 2 else [32.0, 64.0, 96.0])
        for idx, x in enumerate(xs):
            cp = p if idx % 2 == 0 else sec
            els.append(ellipse(x, 68, 10.5 if n_units == 1 else 8.2, 16.0 if n_units == 1 else 13.0, fill=cp["tint"], stroke=cp["stroke"], sw=1.4, role="contour"))
            # Beta-strand ribs
            els.append(line(x - 3, 58, x - 3, 78, stroke=cp["shade"], sw=1.0, role="detail"))
            els.append(line(x + 3, 58, x + 3, 78, stroke=cp["shade"], sw=1.0, role="detail"))
            # Protruding CDR3 finger loop
            els.append(path(f"M {fmt(x - 4)} 54 C {fmt(x - 6)} 38 {fmt(x + 6)} 38 {fmt(x + 4)} 54", fill=cp["base"], stroke=cp["stroke"], sw=1.3, role="contour"))
        if n_units == 1:
            els.append(ellipse(64, 30, 8.5, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
            els.append(circle(54, 52, 2.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(circle(74, 52, 2.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(line(58, 86, 70, 86, stroke=p["shade"], sw=1.1, role="detail"))
        if n_units > 1:
            for k in range(n_units - 1):
                els.append(path(f"M {fmt(xs[k] + 8)} 74 Q {fmt(0.5 * (xs[k] + xs[k+1]))} 84 {fmt(xs[k+1] - 8)} 74", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif fmt_kind == "adc":
        # Antibody-Drug Conjugate: IgG scaffold + cleavable linkers + cytotoxic payload warheads
        els.append(mini_igg(64, 62, 3.6, 0, p))
        els.append(line(59, 64, 69, 64, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(line(59, 68, 69, 68, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(polygon(regular_polygon_pts(64, 78, 3.6, 4), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        dar = 2 if (seed % 2 == 0) else 4
        attach_pts = [(46, 52), (82, 52)] if dar == 2 else [(44, 48), (84, 48), (56, 76), (72, 76)]
        for ax, ay in attach_pts:
            dx = -12 if ax < 64 else 12
            els.append(line(ax, ay, ax + dx, ay + 4, stroke=sec["stroke"], sw=1.2, role="detail", dash="2.5 1.5"))
            els.append(polygon(regular_polygon_pts(ax + dx * 1.45, ay + 6, 4.6, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    elif fmt_kind == "asymmetric_bsab":
        # Knob-into-hole asymmetric bispecific IgG (left half p, right half sec)
        els.append(ellipse(58, 94, 4.8, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(70, 94, 4.8, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # Knob protrusion + hole notch
        els.append(circle(64, 94, 2.3, fill=p["stroke"], stroke="none"))
        els.append(ellipse(58, 79, 4.8, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(70, 79, 4.8, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(line(58, 71, 70, 71, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2, role="detail"))
        # Left Fab (p) & Right Fab (sec)
        for side, cp in ((-1, p), (1, sec)):
            ang = side * 38.0
            rad = math.radians(-90 + ang)
            ux, uy = math.cos(rad), math.sin(rad)
            nx, ny = -uy * side, ux * side
            for idx, d0 in enumerate((13.0, 26.0)):
                hx, hy = clamp(64 + side * 5 + ux * d0), clamp(69 + uy * d0)
                els.append(ig_domain_pill(hx, hy, 4.5, 6.2, ang, cp["base"] if idx == 0 else cp["tint"], cp["stroke"], 1.25))
                els.append(ig_domain_pill(clamp(hx + nx * 8.5), clamp(hy + ny * 8.5), 3.8, 5.6, ang, cp["tint"], cp["stroke"], 1.15))
    else:
        # Immunocytokine: IgG fused at C-terminus to cytokine dimers
        els.append(mini_igg(64, 52, 3.2, 0, p))
        els.append(line(58, 76, 48, 88, stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(line(70, 76, 80, 88, stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(circle(44, 93, 7.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(84, 93, 7.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(44, 93, 3.4, fill=sec["base"], stroke="none"))
        els.append(circle(84, 93, 3.4, fill=sec["base"], stroke="none"))
    return els


# --- 5. TCR-pMHC-I & TCR-pMHC-II Synapse with CD3 ITAMs --------------------
def arch_tcr_pmhc_synapse(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mhc_class = sp.get("mhc", 1)  # 1 or 2
    corec = sp.get("corec", True)
    gd = sp.get("gd", False)
    seed = sp.get("seed", 1)

    # Top APC/tumor membrane & bottom T-cell membrane
    els.extend(lipid_bilayer(18, 110, 24.0, 4.2, PALETTES["lab_graphite"], head_r=1.6, gap_ranges=[(55, 73)], max_heads_per_leaflet=12))
    els.extend(lipid_bilayer(18, 110, 96.0, 4.2, PALETTES["lab_graphite"], head_r=1.6, gap_ranges=[(44, 84)], max_heads_per_leaflet=12))

    # pMHC complex descending from top membrane
    if mhc_class == 1:
        # MHC-I heavy chain (alpha1-2 groove + alpha3 stalk) + beta2-microglobulin
        els.append(rect(60, 22, 6, 14, rx=2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(54, 41, 5.2, 6.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))  # beta2m
        els.append(path("M 51 47 Q 64 59 77 47 L 75 37 L 53 37 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        # 9-mer peptide nestled in closed groove
        els.append(rect(57.5, 50.5, 13, 4.2, rx=2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
    else:
        # MHC-II heterodimer (alpha + beta chains) with open-ended longer peptide
        els.append(rect(57, 22, 5.5, 16, rx=2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(rect(65.5, 22, 5.5, 16, rx=2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(57, 45, 6.5, 6.0, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(71, 45, 6.5, 6.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(rect(51, 50.5, 26, 4.2, rx=2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))

    # TCR alpha/beta (or gamma/delta) ascending from bottom T-cell membrane
    tilt = 3.0 if gd else 0.0
    els.append(ellipse(58.5 - tilt, 65, 5.2, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(ellipse(69.5 + tilt, 65, 5.2, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(56.5, 73, 4.8, 25, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(66.7, 73, 4.8, 25, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Flanking CD3 dimers (epsilon/delta, epsilon/gamma) & zeta-zeta ITAM cytoplasmic tails
    for sx in (48.0, 80.0):
        els.append(rect(sx - 2.2, 79, 4.4, 24, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(circle(sx, 106, 2.1, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
    # Central CD3zeta ITAM phosphorylation dots
    for iy in (103, 108):
        els.append(circle(61, iy, 1.9, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
        els.append(circle(67, iy, 1.9, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))

    # CD8 or CD4 co-receptor bridging to MHC
    if corec:
        cx = 92.0 if (seed % 2 == 0) else 34.0
        els.append(path(f"M {fmt(cx)} 96 L {fmt(cx)} 56 Q {fmt(cx)} 44 {fmt(74 if cx > 64 else 54)} 42", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(cx, 105, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))  # Lck kinase
    return els


# --- 6. Immunological Synapse (Bullseye cSMAC / pSMAC / dSMAC) -------------
def arch_immune_synapse_smac(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = sp.get("view", "en_face")  # en_face (bullseye) or side_secretion
    seed = sp.get("seed", 1)

    if view == "en_face":
        # Concentric dSMAC (F-actin), pSMAC (LFA-1/ICAM-1), cSMAC (TCR-pMHC)
        els.append(path(closed_blob(64, 64, 44, 43, n=16, wobble=0.05, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 31, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 15.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # TCR microclusters in cSMAC
        n_cl = 4 + (seed % 4)
        pts = [(64 + 8 * math.cos(2 * math.pi * i / n_cl + seed), 64 + 8 * math.sin(2 * math.pi * i / n_cl + seed)) for i in range(n_cl)]
        els.append(dot_cloud_path(pts, 2.2, WHITE_LUMEN, p["stroke"]))
        # Integrin adhesion pairs in pSMAC ring
        for i in range(8):
            ang = math.radians(i * 45 + seed * 11)
            els.append(circle(64 + 23 * math.cos(ang), 64 + 23 * math.sin(ang), 2.3, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # F-actin spokes in dSMAC
        for i in range(6):
            ang = math.radians(i * 60 + seed * 17)
            els.append(line(64 + 33 * math.cos(ang), 64 + 33 * math.sin(ang), 64 + 41 * math.cos(ang), 64 + 41 * math.sin(ang), stroke=p["shade"], sw=1.1, role="detail"))
    else:
        # Side-view polarized T-cell / NK-cell with MTOC & lytic granules docking onto target cell
        els.append(path("M 22 44 C 22 20 106 20 106 44 C 106 54 90 58 64 58 C 38 58 22 54 22 44 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 22 84 C 22 108 106 108 106 84 C 106 72 90 68 64 68 C 38 68 22 72 22 84 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        # Polarized MTOC radiating microtubules toward synaptic cleft
        els.append(circle(64, 48, 3.5, fill=p["stroke"], stroke="none"))
        for dx in (-22, -11, 0, 11, 22):
            els.append(line(64, 48, 64 + dx, 34, stroke=p["shade"], sw=0.95, role="detail"))
        # Lytic granules secreting across cleft
        gpts = [(54, 62), (64, 63), (74, 62), (59, 66), (69, 66)]
        els.append(dot_cloud_path(gpts, 2.2, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        els.extend(arrow_seg(64, 52, 64, 76, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.5))
        # Target cell nucleus fragmenting
        els.append(ellipse(64, 90, 14, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="detail"))
    return els


# --- 7. Immune Checkpoint Receptor-Ligand Pairs & Blockade -----------------
def arch_checkpoint_pair(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "engaged")  # engaged, blocked_mab, costim, dimer_ctla4
    seed = sp.get("seed", 1)

    # Top tumor/APC membrane & bottom T-cell/macrophage membrane
    els.extend(lipid_bilayer(18, 110, 24.0, 4.2, PALETTES["lab_graphite"], head_r=1.6, gap_ranges=[(56, 72)], max_heads_per_leaflet=12))
    els.extend(lipid_bilayer(18, 110, 100.0, 4.2, PALETTES["lab_graphite"], head_r=1.6, gap_ranges=[(56, 72)], max_heads_per_leaflet=12))

    # Top ligand (PD-L1 / CD80 / CD155 / CD47)
    if mode == "dimer_ctla4":
        els.append(rect(57, 22, 4.5, 16, rx=2, fill=sec["shade"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(rect(66.5, 22, 4.5, 16, rx=2, fill=sec["shade"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(59, 44, 6.2, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(69, 44, 6.2, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    else:
        els.append(rect(61, 22, 6, 15, rx=2, fill=sec["shade"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(path("M 54 37 L 74 37 L 70 53 Q 64 58 58 53 Z", fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))

    # Bottom receptor (PD-1 / TIM-3 / LAG-3 / TIGIT / SIRPa / CD28)
    y_rec = 70.0 if mode == "blocked_mab" else 63.0
    els.append(rect(61, y_rec + 10, 6, 100 - (y_rec + 10) + 4, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(path(f"M 54 {fmt(y_rec + 12)} L 74 {fmt(y_rec + 12)} L 72 {fmt(y_rec - 4)} Q 64 {fmt(y_rec + 3)} 56 {fmt(y_rec - 4)} Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Cytoplasmic ITIM/ITSM (inhibitory) or YxxM (costimulatory) signaling
    if mode == "costim":
        els.extend(arrow_seg(64, 105, 64, 112, p["stroke"], sw=1.3, head=3.2))
        els.append(circle(53, 107, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(75, 107, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "blocked_mab":
        # Checkpoint inhibitor mAb wedged between ligand and receptor
        els.append(mini_igg(40 + (seed % 2) * 48, 61, 2.1, 90 if (seed % 2 == 0) else -90, PALETTES["sage_teal"]))
        els.append(line(54, 60, 74, 60, stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="detail", dash="2.5 2"))
    else:
        # Engaged checkpoint: SHP-1 / SHP-2 phosphatase recruited to ITIM/ITSM
        els.append(ellipse(48, 108, 7.5, 4.2, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(61, 108, 56, 108, PALETTES["terracotta"]["stroke"], sw=1.1, head=3.0, inhib=True))
    return els


# --- 8. Germinal Center (Dark Zone / Light Zone & Affinity Selection) ------
def arch_germinal_center(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    zone = sp.get("zone", "full")  # full, dark_shm, light_fdc, exit_plasma
    seed = sp.get("seed", 1)

    # Outer mantle zone shell + inner germinal center oval
    els.append(ellipse(64, 64, 44, 40, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(64, 64, 34, 30, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="contour"))

    # Polarized Dark Zone (bottom/left) vs Light Zone (top/right) divider
    els.append(path("M 31 64 Q 64 56 97 64", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="3 2"))

    # Dark zone centroblasts (dense proliferating B cells)
    dz_pts = [(48, 74), (60, 78), (72, 76), (82, 72), (55, 86), (69, 86)]
    for idx, (bx, by) in enumerate(dz_pts):
        r = 4.6 if (zone == "dark_shm" and idx % 2 == 0) else 3.8
        els.append(circle(bx, by, r, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Light zone: FDC dendritic net + centrocytes + Tfh helper
    els.append(path(dendritic_star(64, 46, 5.5, 13.0, 6, phase=seed * 0.3), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(circle(46, 48, 4.4, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(circle(82, 48, 4.4, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))  # Tfh cell

    # Cyclic re-entry arrows or plasma/memory exit
    if zone == "exit_plasma":
        els.extend(arrow_seg(82, 42, 104, 28, sec["stroke"], sw=1.3, head=3.8))
        els.append(ellipse(106, 26, 5.5, 4.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    else:
        els.extend(arrow_seg(42, 68, 42, 54, p["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(86, 54, 86, 68, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 9. BCR Signaling & AID SHM/CSR DNA Editing ----------------------------
def arch_bcr_affinity_maturation(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "shm")  # shm, csr, bcr_complex
    seed = sp.get("seed", 1)

    if mode == "bcr_complex":
        # Membrane-bound mIg + Ig-alpha/Ig-beta heterodimer in lipid bilayer
        els.extend(lipid_bilayer(20, 108, 72.0, 5.5, PALETTES["lab_graphite"], head_r=1.85, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
        els.append(mini_igg(64, 46, 2.8, 0, p))
        els.append(rect(61.5, 65, 5, 16, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for sx in (53.5, 74.5):
            els.append(rect(sx - 2.2, 63, 4.4, 28, rx=2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(sx, 95, 2.2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
        # Syk/BTK phosphorylation cascade
        els.append(ellipse(64, 102, 9.5, 5.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(64, 83, 64, 96, sec["stroke"], sw=1.15, head=3.2))
    else:
        # AID-mediated somatic hypermutation (SHM) or class-switch recombination (CSR) on Ig locus dsDNA
        els.extend(bdna_helix(22, 62, 106, 62, 8.5, 2.6 + (seed % 2) * 0.4, p, phase0_deg=seed * 25))
        # AID enzyme complex docked on ssDNA bubble
        els.append(ellipse(64, 42, 14, 9.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 42, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(64, 52, 64, 60, sec["stroke"], sw=1.25, head=3.5))
        if mode == "csr":
            # Excised switch-circle DNA below locus
            els.append(circle(64, 92, 11.5, fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(dashed_circle(64, 92, 8.2, stroke=p["base"], sw=1.1, dash="3 2"))
        else:
            # Point mutation mismatch ticks & affinity arrow
            for mx in (44, 64, 84):
                els.append(circle(mx, 84, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
                els.append(line(mx, 72, mx, 80, stroke=sec["shade"], sw=1.0, role="detail"))
    return els


# --- 10. Tertiary Lymphoid Structure (TLS) ---------------------------------
def arch_tertiary_lymphoid(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    maturity = sp.get("maturity", "mature")  # early, primary, mature
    seed = sp.get("seed", 1)

    # Tumor stroma boundary
    els.append(path(closed_blob(64, 64, 45, 42, n=14, wobble=0.07, phase=seed * 0.6), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
    # B-cell follicle (left/upper)
    els.append(circle(49, 54, 19.5 if maturity == "mature" else 16.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    if maturity == "mature":
        els.append(circle(49, 54, 10.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))  # GC core
    # T-cell zone (right/lower)
    els.append(ellipse(79, 68, 17, 19, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    t_pts = [(74, 60), (84, 62), (76, 72), (85, 74), (79, 80)]
    els.append(dot_cloud_path(t_pts, 2.5, sec["base"], sec["stroke"]))
    # PNAd+ HEV vessel entering TLS
    els.append(ellipse(46, 86, 10.5, 6.2, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="contour"))
    els.append(ellipse(46, 86, 5.2, 2.8, fill=WHITE_LUMEN, stroke=PALETTES["terracotta"]["shade"], sw=0.95, role="detail"))
    # FRC stromal conduits connecting zones
    els.append(line(58, 68, 70, 72, stroke=p["shade"], sw=1.1, role="detail", dash="2.5 2"))
    els.append(line(52, 74, 50, 80, stroke=p["shade"], sw=1.1, role="detail"))
    return els


# --- 11. Tumor Microenvironment Immune Phenotypes --------------------------
def arch_tme_phenotype(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pheno = sp.get("pheno", "hot")  # hot, excluded, desert, hypoxic
    seed = sp.get("seed", 1)

    # Tumor nest core
    els.append(path(closed_blob(64, 64, 32, 29, n=12, wobble=0.11, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Tumor cells inside nest
    for tx, ty in ((52, 56), (72, 54), (62, 68), (50, 74), (76, 72)):
        els.append(ellipse(tx, ty, 6.8, 5.4, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))

    if pheno == "hot":
        # Abundant infiltrating cytotoxic T cells inside tumor core
        for ix, iy in ((62, 52), (56, 65), (71, 63), (65, 78), (44, 64), (82, 62)):
            els.append(circle(ix, iy, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(24, 34, 42, 48, sec["stroke"], sw=1.2, head=3.5))
        els.extend(arrow_seg(104, 94, 86, 80, sec["stroke"], sw=1.2, head=3.5))
    elif pheno == "excluded":
        # Dense stromal CAF/collagen barrier wall around tumor perimeter trapping T cells outside
        els.append(path(closed_blob(64, 64, 38, 35, n=14, wobble=0.05, phase=0.2), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.55, role="contour", dash="5 2.5"))
        for i in range(6):
            ang = math.radians(i * 60 + seed * 15)
            els.append(circle(64 + 44 * math.cos(ang), 64 + 42 * math.sin(ang), 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    elif pheno == "desert":
        # Immune desert: barren outer stroma with almost no T cells
        els.append(path("M 28 18 L 100 18 Q 110 18 110 28 L 110 100 Q 110 110 100 110 L 28 110 Q 18 110 18 100 L 18 28 Q 18 18 28 18 Z", fill="none", stroke=PALETTES["lab_graphite"]["shade"], sw=1.15, role="detail", dash="4 3"))
        els.append(circle(26, 26, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    else:
        # Hypoxic necrotic core with HIF-1a / lactate gradient rings
        els.append(circle(64, 64, 14, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 6.5, fill=PALETTES["lab_graphite"]["shade"], stroke="none"))
        els.extend(arrow_seg(64, 34, 64, 20, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(94, 64, 108, 64, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 12. Cancer-Associated Fibroblasts (CAF) & ECM Remodeling --------------
def arch_caf_stroma(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sub = sp.get("sub", "mycaf")  # mycaf, icaf, apcaf, ecm_wall
    seed = sp.get("seed", 1)
    rot = (seed % 5 - 2) * 8.0

    # Background aligned collagen ECM tracks
    for y in (26, 40, 88, 102):
        els.append(path(f"M 18 {fmt(y)} Q 64 {fmt(y + (5 if y < 64 else -5))} 110 {fmt(y)}", fill="none", stroke=TISSUE_HEXES[1], sw=1.45, role="detail"))

    # Elongated spindle-shaped CAF body
    els.append(path("M 18 64 Q 44 46 64 52 Q 84 46 110 64 Q 84 82 64 76 Q 44 82 18 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(64, 64, 13.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail", transform=f"rotate({fmt(rot)} 64 64)"))

    if sub == "mycaf":
        # Contractile alpha-SMA stress fibers across spindle
        for dy in (-6, 0, 6):
            els.append(line(30, 64 + dy, 98, 64 + dy, stroke=sec["stroke"], sw=1.05, role="detail"))
    elif sub == "icaf":
        # Inflammatory IL-6 / CXCL12 cytokine secretion clouds
        pts = [(40, 32), (56, 28), (74, 30), (88, 34), (50, 96), (78, 96)]
        els.append(dot_cloud_path(pts, 2.6, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(64, 48, 64, 34, sec["stroke"], sw=1.15, head=3.2))
    elif sub == "apcaf":
        # Antigen-presenting MHC-II receptors on CAF surface
        for mx in (46, 64, 82):
            els.append(rect(mx - 2.5, 42, 5, 9, rx=1.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
            els.append(circle(mx, 39, 2.3, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    else:
        # Crosslinked LOX collagen barrier
        for x in (34, 54, 74, 94):
            els.append(line(x, 28, x + 6, 40, stroke=sec["stroke"], sw=1.15, role="detail"))
            els.append(line(x, 88, x + 6, 100, stroke=sec["stroke"], sw=1.15, role="detail"))
    return els


# --- 13. Myeloid-Derived Suppressor Cells (PMN-MDSC / M-MDSC) --------------
def arch_mdsc_suppression(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sub = sp.get("sub", "pmn")  # pmn, mono, ros_tcell
    seed = sp.get("seed", 1)

    if sub == "ros_tcell":
        # MDSC on left suppressing target T cell on right via ROS / Arg1 / iNOS
        els.append(path(closed_blob(40, 64, 21, 22, n=12, wobble=0.09, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(36, 58, 6.5, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(44, 70, 6.5, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Target T cell on right
        els.append(circle(94, 64, 15, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(94, 64, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        # Inhibitory ROS/Arg1 arrow with T-bar
        els.extend(arrow_seg(62, 64, 77, 64, PALETTES["terracotta"]["stroke"], sw=1.35, head=4.2, inhib=True))
        pts = [(66, 50), (72, 54), (68, 76), (74, 72)]
        els.append(dot_cloud_path(pts, 2.2, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    else:
        # Standalone PMN-MDSC (ring/multilobed nucleus) or M-MDSC (kidney-bean nucleus)
        els.append(path(closed_blob(64, 64, 30, 28, n=12, wobble=0.1, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        if sub == "pmn":
            # Banded / ring-like immature granulocyte nucleus
            els.append(circle(64, 64, 14.5, fill="none", stroke=p["base"], sw=1.6, role="contour"))
            for i in range(4):
                ang = math.radians(i * 90 + seed * 20)
                els.append(circle(64 + 13 * math.cos(ang), 64 + 13 * math.sin(ang), 5.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        else:
            # Kidney-shaped monocytic nucleus + cytoplasmic granules + surface CD11b/CD14 markers
            els.append(path("M 54 46 C 72 42 82 54 78 68 C 74 82 54 84 48 72 C 44 64 56 64 54 56 C 52 50 48 48 54 46 Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            for gx, gy in ((42, 54), (44, 72), (82, 56), (80, 74)):
                els.append(circle(gx, gy, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Suppressor mediator halo (Arg1, NO, ROS)
        pts = [(26, 36), (100, 38), (28, 92), (102, 90), (64, 24)]
        els.append(dot_cloud_path(pts, 2.5, sec["base"], sec["stroke"]))
        els.append(line(64, 34, 64, 28, stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(line(34, 64, 28, 64, stroke=sec["stroke"], sw=1.1, role="detail"))
    return els


# --- 14. Tumor-Associated Macrophage (M1 / M2 TAM & Phagocytosis) ----------
def arch_tam_polarization(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = sp.get("state", "m1")  # m1, m2, phago, balance
    seed = sp.get("seed", 1)

    if state == "phago":
        # Macrophage extending pseudopod cup engulfing opsonized tumor cell
        els.append(path("M 22 64 C 22 36 52 28 74 42 C 62 50 62 78 74 86 C 52 100 22 92 22 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(42, 64, 10.5, 13.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Target cell inside phagocytic cup
        els.append(circle(84, 64, 15.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(84, 64, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Opsonizing antibodies bridging FcR + intracellular phagolysosomes
        els.append(mini_igg(68, 52, 1.3, -60, PALETTES["muted_ochre"]))
        els.append(mini_igg(68, 76, 1.3, -120, PALETTES["muted_ochre"]))
        els.append(circle(34, 48, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(34, 80, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif state == "balance":
        # M1 <-> M2 plasticity axis
        els.append(path(closed_blob(34, 64, 17, 17, n=10, wobble=0.12, phase=0.2), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(34, 64, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path(closed_blob(94, 64, 17, 17, n=10, wobble=0.14, phase=1.4), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(94, 64, 8.5, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.extend(arrow_seg(54, 57, 74, 57, sec["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(74, 71, 54, 71, p["stroke"], sw=1.25, head=3.5))
    else:
        # M1 (pro-inflammatory stellate) vs M2 (elongated immunosuppressive TAM)
        wob = 0.16 if state == "m1" else 0.08
        rx, ry = (29, 27) if state == "m1" else (35, 22)
        els.append(path(closed_blob(64, 64, rx, ry, n=12, wobble=wob, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 54 52 C 68 48 76 58 72 70 C 68 80 54 80 50 70 C 48 64 56 64 54 58 Z", fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Surface markers (CD80/CD86/iNOS for M1; CD163/CD206/Arg1 for M2) + cytoplasmic vesicles
        els.append(circle(44, 58, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(80, 68, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        for i in range(5):
            ang = math.radians(i * 72 + seed * 14)
            sx, sy = 64 + (rx + 5) * math.cos(ang), 64 + (ry + 5) * math.sin(ang)
            els.append(circle(clamp(sx), clamp(sy), 2.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 15. Regulatory T Cell (Treg) Suppression Mechanisms -------------------
def arch_treg_suppression(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mech = sp.get("mech", "il2_sink")  # il2_sink, adenosine, cytokine, ctla4_dc
    seed = sp.get("seed", 1)

    # Central/left FOXP3+ Treg cell
    cx = 64.0 if mech in ("il2_sink", "adenosine") else 40.0
    els.append(circle(cx, 64, 22 if cx == 64 else 19, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, 64, 12 if cx == 64 else 10, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
    # FOXP3 nuclear diamond emblem
    els.append(polygon(regular_polygon_pts(cx, 64, 5.2, 4), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))

    if mech == "il2_sink":
        # High-affinity CD25 (IL-2Ra) cups soaking up ambient IL-2
        for i in range(6):
            ang = math.radians(i * 60 + seed * 10)
            rx, ry = 64 + 25 * math.cos(ang), 64 + 25 * math.sin(ang)
            els.append(circle(rx, ry, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="contour"))
            els.extend(arrow_seg(64 + 40 * math.cos(ang), 64 + 40 * math.sin(ang), 64 + 30 * math.cos(ang), 64 + 30 * math.sin(ang), sec["stroke"], sw=1.05, head=2.8))
    elif mech == "adenosine":
        # CD39 / CD73 ectonucleotidases converting ATP -> AMP -> Adenosine
        els.append(rect(85, 52, 8, 9, rx=2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(rect(85, 67, 8, 9, rx=2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(106, 40, 95, 52, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(95, 76, 106, 90, PALETTES["muted_ochre"]["stroke"], sw=1.2, head=3.2))
        els.append(polygon(regular_polygon_pts(106, 96, 4.8, 6), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
    else:
        # Treg suppressing Effector T cell or DC on right
        els.append(circle(92, 64, 16, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(92, 64, 8.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.extend(arrow_seg(61, 64, 74, 64, PALETTES["terracotta"]["stroke"], sw=1.35, head=4.2, inhib=True))
        pts = [(66, 48), (72, 52), (66, 80), (72, 76)]
        els.append(dot_cloud_path(pts, 2.3, p["shade"], p["stroke"]))
    return els


# --- 16. Tumor-Associated Neutrophils (N1 / N2 TAN) ------------------------
def arch_tan_neutrophil(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "n1")  # n1, n2, degranulate, swarm
    seed = sp.get("seed", 1)

    if mode == "swarm":
        # Neutrophil swarming around target cluster
        els.append(circle(64, 64, 12, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        for i in range(5):
            ang = math.radians(i * 72 + seed * 15)
            nx, ny = 64 + 31 * math.cos(ang), 64 + 31 * math.sin(ang)
            els.append(circle(nx, ny, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(nx - 2.5, ny, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(circle(nx + 2.5, ny + 1, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.extend(arrow_seg(64 + 21 * math.cos(ang), 64 + 21 * math.sin(ang), 64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang), p["stroke"], sw=1.05, head=2.8))
    else:
        # Classic segmented 3-4 lobe neutrophil nucleus + cytoplasmic granules
        els.append(path(closed_blob(64, 64, 28, 27, n=12, wobble=0.09, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        lobes = [(52, 56), (64, 49), (76, 58), (66, 74)] if (seed % 2 == 0) else [(51, 64), (64, 52), (77, 64)]
        # Thin chromatin bridges
        for k in range(len(lobes) - 1):
            els.append(line(lobes[k][0], lobes[k][1], lobes[k + 1][0], lobes[k + 1][1], stroke=p["stroke"], sw=1.3, role="contour"))
        for lx, ly in lobes:
            els.append(circle(lx, ly, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Azurophilic / specific granules or secreted MMP9/VEGF
        gpts = [(46, 74), (56, 80), (78, 74), (82, 50), (48, 46)]
        els.append(dot_cloud_path(gpts, 2.1, sec["base"], sec["stroke"]))
        els.append(circle(44, 62, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(82, 66, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        if mode in ("n2", "degranulate"):
            els.extend(arrow_seg(88, 46, 104, 34, sec["stroke"], sw=1.2, head=3.5))
            els.extend(arrow_seg(88, 82, 104, 94, sec["stroke"], sw=1.2, head=3.5))
    return els


# --- 17. High Endothelial Venule (HEV) & Lymphocyte Extravasation ----------
def arch_hev_extravasation(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    step = sp.get("step", "diapedesis")  # rolling, arrest, diapedesis, cross_section
    seed = sp.get("seed", 1)

    if step == "cross_section":
        # Plump cuboidal HEV cross-section ring with lymphocytes in lumen & wall
        els.append(circle(64, 64, 40, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 21, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        for i in range(8):
            ang = math.radians(i * 45 + seed * 10)
            els.append(line(64 + 21 * math.cos(ang), 64 + 21 * math.sin(ang), 64 + 40 * math.cos(ang), 64 + 40 * math.sin(ang), stroke=p["shade"], sw=1.1, role="detail"))
            els.append(circle(64 + 30.5 * math.cos(ang + 0.39), 64 + 30.5 * math.sin(ang + 0.39), 3.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Lymphocytes transmigrating through HEV wall
        els.append(circle(64, 64, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(86, 56, 6.5, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(71, 61, 80, 58, sec["stroke"], sw=1.15, head=3.0))
    else:
        # Longitudinal vessel wall: plump cuboidal endothelial cells along bottom
        els.append(rect(18, 22, 92, 46, rx=4, fill=PALETTES["terracotta"]["tint"], stroke="none"))
        els.append(line(18, 22, 110, 22, stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        # Endothelial tiles with junctional gap for diapedesis
        tiles = [(18, 22), (41, 20), (68, 20), (89, 21)] if step == "diapedesis" else [(18, 22), (41, 22), (64, 22), (87, 23)]
        for tx, tw in tiles:
            els.append(rect(tx, 68, tw, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(ellipse(tx + tw * 0.5, 76, 4.5, 2.8, fill=p["base"], stroke="none"))
        # Lymphocyte rolling / arrested / squeezing through endothelial gap
        if step == "rolling":
            els.append(circle(46, 54, 11.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(circle(46, 54, 6.0, fill=sec["base"], stroke="none"))
            els.extend(arrow_seg(28, 36, 86, 36, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.5))
            els.append(path("M 42 42 A 14 14 0 0 1 58 46", fill="none", stroke=sec["stroke"], sw=1.15, role="detail"))
        elif step == "arrest":
            els.append(ellipse(64, 59, 14.5, 9.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(ellipse(64, 59, 7.5, 5.0, fill=sec["base"], stroke="none"))
            for ix in (56, 64, 72):
                els.append(line(ix, 66, ix, 71, stroke=sec["stroke"], sw=1.35, role="contour"))
        else:
            # Hourglass lymphocyte squeezing through endothelial gap into tissue
            els.append(path("M 56 58 C 56 46 72 46 72 58 C 72 66 67 68 67 76 C 67 84 74 88 74 96 C 74 106 54 106 54 96 C 54 88 61 84 61 76 C 61 68 56 66 56 58 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, 95, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.extend(arrow_seg(82, 54, 82, 98, sec["stroke"], sw=1.2, head=3.5))
    return els


# --- 18. Mucosal Immunity, Peyer's Patch & M-Cell --------------------------
def arch_mucosal_peyers_patch(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "m_cell")  # m_cell, peyers_dome, iel_barrier
    seed = sp.get("seed", 1)

    if mode == "peyers_dome":
        # Subepithelial lymphoid dome beneath follicle-associated epithelium (FAE)
        els.append(path("M 18 58 Q 64 26 110 58 L 110 106 L 18 106 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 78, 22, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 78, 11, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Luminal antigens crossing dome apex
        for ax in (54, 64, 74):
            els.append(circle(ax, 26 + (seed % 2) * 3, 3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(64, 34, 64, 54, sec["stroke"], sw=1.25, head=3.5))
    else:
        # Columnar enterocytes flanking central M-cell with basolateral pocket containing DC/lymphocyte
        for tx in (20, 90):
            els.append(rect(tx, 42, 18, 36, rx=3, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(ellipse(tx + 9, 64, 4.2, 5.8, fill=p["shade"], stroke="none"))
            # Apical brush border microvilli
            for mv in range(4):
                els.append(line(tx + 3 + mv * 4, 36, tx + 3 + mv * 4, 42, stroke=p["stroke"], sw=1.05, role="detail"))
        # Central M-cell with flattened microfolds & basolateral invagination pocket
        els.append(path("M 40 42 L 88 42 L 88 78 L 78 78 C 78 58 50 58 50 78 L 40 78 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Antigen transcytosing through M-cell into pocket DC
        els.append(polygon(regular_polygon_pts(64, 26, 4.5, 5), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(64, 32, 64, 54, sec["stroke"], sw=1.2, head=3.4))
        els.append(path(dendritic_star(64, 86, 8.5, 15.5, 6, phase=seed * 0.4), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 86, 4.5, fill=sec["base"], stroke="none"))
    return els


# --- 19. Secretory IgA (sIgA) & pIgR Transcytosis --------------------------
def arch_siga_transcytosis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "transcytosis")  # binding, transcytosis, luminal_siga
    seed = sp.get("seed", 1)

    # Mucosal epithelial cell barrier band
    els.append(rect(20, 44, 88, 40, rx=5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(ellipse(36, 64, 7.0, 9.0, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.05, role="detail"))
    # Apical brush border
    for mx in range(26, 104, 12):
        els.append(line(mx, 39, mx, 44, stroke=p["stroke"], sw=1.05, role="detail"))

    # Basolateral lamina propria dimeric IgA + J-chain
    els.append(mini_igg(56, 100, 1.35, -90, p))
    els.append(mini_igg(76, 100, 1.35, 90, p))
    els.append(circle(66, 100, 3.0, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))

    # Transcytotic vesicle inside epithelium carrying pIgR-dIgA upward
    els.append(circle(66, 64, 12.5, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(mini_igg(61, 64, 0.95, -90, p))
    els.append(mini_igg(71, 64, 0.95, 90, p))
    els.extend(arrow_seg(66, 91, 66, 78, sec["stroke"], sw=1.2, head=3.2))
    els.extend(arrow_seg(66, 50, 66, 36, sec["stroke"], sw=1.2, head=3.2))

    # Apical secreted sIgA with secretory component neutralizing pathogen
    if stage in ("transcytosis", "luminal_siga"):
        els.append(mini_igg(56, 26, 1.3, -90, p))
        els.append(mini_igg(76, 26, 1.3, 90, p))
        els.append(path("M 58 21 Q 66 17 74 21", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    if stage == "luminal_siga":
        els.append(circle(96, 26, 6.2, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="contour"))
    return els


# --- 20. Complement Classical & Lectin Pathway Initiation ------------------
def arch_complement_classical_lectin(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pathway = sp.get("pathway", "classical")  # classical, lectin, c4b2a
    seed = sp.get("seed", 1)

    if pathway == "c4b2a":
        # C4b2a C3 convertase complex cleaving C3 -> C3a + C3b on pathogen surface
        els.append(path("M 18 96 Q 64 84 110 96 L 110 108 L 18 108 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(54, 78, 13, 10, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))  # C4b
        els.append(ellipse(74, 72, 11, 9, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))  # C2a
        # Substrate C3 arriving and splitting into C3a (anaphylatoxin) + C3b (opsonin)
        els.append(circle(64, 34, 11, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64, 46, 64, 60, p["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(76, 36, 98, 26, sec["stroke"], sw=1.2, head=3.2))
        els.append(circle(102, 24, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))  # C3a
        els.extend(arrow_seg(52, 40, 32, 62, p["stroke"], sw=1.2, head=3.2))
        els.append(ellipse(28, 72, 7.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))  # C3b
    else:
        # C1q bouquet (6 collagen stalks + globular heads) or MBL/MASP-1/2 lectin bouquet
        # Central stalk bundle at top
        els.append(rect(58, 20, 12, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # C1r/C1s or MASP-1/2 serine protease collar
        els.append(ellipse(64, 40, 15, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # 6 radiating arms docking onto IgG/pathogen sugar surface
        n_arms = 6 if pathway == "classical" else 5
        for i in range(n_arms):
            u = (i / max(1, n_arms - 1)) - 0.5
            gx = 64 + u * 72
            gy = 74 + abs(u) * 8
            els.append(path(f"M 64 42 Q {fmt(64 + u * 36)} 56 {fmt(gx)} {fmt(gy)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(gx, gy + 4, 4.4, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Pathogen membrane / carbohydrate or IgG Fc target surface below
        els.append(path("M 18 96 Q 64 88 110 96 L 110 108 L 18 108 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        if pathway == "lectin":
            for sx in (34, 54, 74, 94):
                els.append(polygon(regular_polygon_pts(sx, 89, 3.6, 6), fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 21. Alternative Pathway & C5b-9 Membrane Attack Complex (MAC) ---------
def arch_complement_alternative_mac(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "mac_pore")  # mac_pore, alt_loop, mac_top
    seed = sp.get("seed", 1)

    if mode == "mac_top":
        # Top-down oligomeric C9 ring (14-18 subunits) forming lytic pore
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 17, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        n_c9 = 12 + (seed % 4)
        for i in range(n_c9):
            ang = math.radians(i * 360.0 / n_c9 + seed * 10)
            cp = sec if i < 2 else p  # C5b-8 initiator arc vs C9 ring
            els.append(circle(64 + 27.5 * math.cos(ang), 64 + 27.5 * math.sin(ang), 4.8, fill=cp["base"], stroke=cp["stroke"], sw=1.1, role="contour"))
    elif mode == "alt_loop":
        # Alternative pathway C3 tick-over & Factor B/D/Properdin amplification loop
        els.append(dashed_circle(64, 64, 24, stroke=p["shade"], sw=1.3, dash="4 2.5"))
        nodes = [(64, 34, p), (92, 64, sec), (64, 94, p), (36, 64, sec)]
        for nx, ny, cp in nodes:
            els.append(circle(nx, ny, 10.5, fill=cp["tint"], stroke=cp["stroke"], sw=1.35, role="contour"))
            els.append(circle(nx, ny, 4.5, fill=cp["base"], stroke="none"))
        els.extend(arrow_seg(74, 38, 86, 52, p["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(86, 76, 74, 90, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(54, 90, 42, 76, p["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(42, 52, 54, 38, sec["stroke"], sw=1.2, head=3.2))
    else:
        # Side-view C5b-9 MAC beta-barrel inserted into lipid bilayer with osmotic efflux
        els.extend(lipid_bilayer(18, 110, 66.0, 5.8, PALETTES["lab_graphite"], head_r=1.85, gap_ranges=[(44, 84)], max_heads_per_leaflet=12))
        # Poly-C9 transmembrane cylinder walls
        for sx in (47, 53, 71, 77):
            els.append(rect(sx - 2.5, 42, 5.0, 44, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Central aqueous lytic lumen
        els.append(rect(56, 44, 16, 40, rx=2, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # C5b-C6-C7-C8 stalk cap on left rim
        els.append(ellipse(48, 36, 9.5, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # Osmotic ion / water flux arrows through MAC pore
        els.extend(arrow_seg(64, 24, 64, 56, sec["stroke"], sw=1.3, head=3.6))
        els.extend(arrow_seg(64, 72, 64, 104, sec["stroke"], sw=1.3, head=3.6))
    return els


# --- 22. Complement Regulators & Anaphylatoxin Signaling -------------------
def arch_complement_regulators(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "decay_accel")  # decay_accel (DAF/FH/MCP), cd59_block, c5a_chemotaxis
    seed = sp.get("seed", 1)

    if mode == "c5a_chemotaxis":
        # C5a/C3a anaphylatoxin gradient binding 7TM GPCR C5aR1 on myeloid cell
        els.extend(lipid_bilayer(18, 110, 74.0, 5.5, PALETTES["lab_graphite"], head_r=1.8, gap_ranges=[(46, 82)], max_heads_per_leaflet=12))
        for k in range(5):
            hx = 50 + k * 7.0
            els.append(rect(hx - 2.3, 62, 4.6, 24, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # C5a ligand docking into extracellular pocket
        els.append(polygon(regular_polygon_pts(64, 48, 8.2, 5 + (seed % 3)), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(64, 24, 64, 38, sec["stroke"], sw=1.2, head=3.5))
        # G-protein trimer intracellularly
        els.append(ellipse(64, 98, 14, 7.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
    else:
        # Host membrane with GPI-anchored DAF/CD55, MCP/CD46, or CD59 protecting against convertase/MAC
        els.extend(lipid_bilayer(18, 110, 82.0, 5.5, PALETTES["lab_graphite"], head_r=1.8, gap_ranges=[(56, 72)], max_heads_per_leaflet=12))
        # SCR (Sushi domain) bead chain of regulator (Factor H / DAF / MCP)
        n_scr = 4 if mode == "decay_accel" else 2
        for k in range(n_scr):
            cy = 72 - k * 11.5
            els.append(ellipse(64, cy, 5.2, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Blocked/dissociating C3 convertase or C9 unit pushed away
        els.append(ellipse(92, 44, 10.5, 8.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(71, 44, 80, 44, PALETTES["terracotta"]["stroke"], sw=1.3, head=4.0, inhib=True))
        # Protective shield arc over host membrane
        els.append(path("M 26 68 Q 64 56 102 68", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3.5 2"))
    return els


# --- 23. Inflammasome Oligomeric Wheel (NLRP3 / NLRC4 / AIM2) --------------
def arch_inflammasome_wheel(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sensor = sp.get("sensor", "nlrp3")  # nlrp3, aim2_dna, asc_speck
    seed = sp.get("seed", 1)

    if sensor == "aim2_dna":
        # Cytosolic dsDNA (bdna_helix) sensed by AIM2 HIN-200 domains nucleating ASC filament
        els.extend(bdna_helix(20, 42, 108, 42, 7.5, 2.5, PALETTES["slate_blue"], phase0_deg=seed * 20))
        for ax in (42, 64, 86):
            els.append(ellipse(ax, 60, 7.2, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(ax, 49, ax, 52, stroke=p["stroke"], sw=1.2, role="detail"))
        # Converging ASC/Caspase-1 signaling hub below
        els.append(circle(64, 92, 13.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 92, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        els.extend(arrow_seg(64, 70, 64, 78, sec["stroke"], sw=1.25, head=3.2))
    else:
        # 7-11 spoke oligomeric NLRP3/NLRC4 inflammasome wheel
        n_spokes = 8 + (seed % 4)
        els.append(circle(64, 64, 15.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))  # ASC/Casp1 core
        els.append(circle(64, 64, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        for i in range(n_spokes):
            ang = math.radians(i * 360.0 / n_spokes + seed * 12)
            x1, y1 = 64 + 16 * math.cos(ang), 64 + 16 * math.sin(ang)
            x2, y2 = 64 + 35 * math.cos(ang), 64 + 35 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.4, role="contour"))
            # Curved LRR sensor arc at tip
            els.append(circle(64 + 38 * math.cos(ang), 64 + 38 * math.sin(ang), 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


# --- 24. Pyroptosis & Gasdermin D/E (GSDMD) Lytic Pores --------------------
def arch_pyroptosis_gsdmd(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = sp.get("view", "pore")  # pore, ballooning_cell
    seed = sp.get("seed", 1)

    if view == "ballooning_cell":
        # Swelling pyroptotic cell with plasma membrane blebs & IL-1beta/IL-18 burst
        els.append(path(closed_blob(64, 66, 31, 29, n=12, wobble=0.12, phase=seed * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 66, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        # GSDMD pores puncturing membrane rim
        for ang_deg in (-50, 35, 145, 220):
            ang = math.radians(ang_deg)
            px, py = 64 + 30 * math.cos(ang), 66 + 28 * math.sin(ang)
            els.append(circle(px, py, 4.2, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.extend(arrow_seg(px + 4 * math.cos(ang), py + 4 * math.sin(ang), px + 14 * math.cos(ang), py + 14 * math.sin(ang), sec["stroke"], sw=1.2, head=3.2))
        pts = [(26, 26), (102, 28), (104, 96), (24, 98)]
        els.append(dot_cloud_path(pts, 2.8, sec["base"], sec["stroke"]))
    else:
        # Cross-section GSDMD-N beta-barrel pore in lipid bilayer releasing IL-1beta / IL-18
        els.extend(lipid_bilayer(18, 110, 68.0, 5.8, PALETTES["lab_graphite"], head_r=1.85, gap_ranges=[(46, 82)], max_heads_per_leaflet=12))
        # GSDMD-N oligomeric walls
        els.append(rect(48, 52, 6, 32, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(74, 52, 6, 32, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(54, 54, 20, 28, rx=2, fill=WHITE_LUMEN, stroke="none"))
        # Cleaved IL-1beta / IL-18 cytokines shooting outward through pore
        els.extend(arrow_seg(64, 98, 64, 30, sec["stroke"], sw=1.35, head=4.0))
        pts = [(54, 26), (74, 26), (64, 20), (58, 96), (70, 96)]
        els.append(dot_cloud_path(pts, 2.8, sec["base"], sec["stroke"]))
    return els


# --- 25. NETosis (Neutrophil Extracellular Traps) --------------------------
def arch_netosis_trap(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "suicidal")  # suicidal, vital, thrombosis_net
    seed = sp.get("seed", 1)

    # Ruptured / decondensing neutrophil soma at bottom-left
    els.append(path(closed_blob(36, 86, 18, 16, n=10, wobble=0.14, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(circle(36, 86, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Extruded web of decondensed chromatin DNA fibers fanning across canvas
    web_paths = [
        "M 46 76 Q 66 56 102 30",
        "M 48 84 Q 76 74 106 62",
        "M 42 70 Q 52 44 68 22",
        "M 58 64 Q 78 50 96 86",
        "M 54 46 Q 74 44 98 46",
    ]
    for d in web_paths:
        els.append(path(d, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    # Decorated MPO / neutrophil elastase / citrullinated histone beads on chromatin fibers
    bead_pts = [(58, 62), (74, 48), (88, 38), (78, 72), (60, 36), (90, 68)]
    els.append(dot_cloud_path(bead_pts, 2.4, sec["base"], sec["stroke"]))

    # Trapped pathogens / tumor cells snared in NET web
    for tx, ty in ((84, 52), (66, 32)):
        els.append(ellipse(tx, ty, 6.2, 4.0, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(25 + seed * 15)} {fmt(tx)} {fmt(ty)})"))
    if mode == "thrombosis_net":
        els.append(polygon(regular_polygon_pts(94, 86, 6.0, 5), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="contour"))
    return els


# --- 26. Neoantigen & Infectious mRNA-LNP Vaccines -------------------------
def arch_mrna_lnp_vaccine(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "lnp")  # lnp, endosomal_escape, self_amplifying, circ_rna
    seed = sp.get("seed", 1)

    if mode == "endosomal_escape":
        # Endosome vesicle ruptured by ionizable lipids releasing mRNA into cytosol
        els.append(path("M 26 64 A 34 34 0 1 1 88 86", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(dashed_circle(56, 56, 18, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, dash="3 2"))
        # Escaping mRNA wave exiting rupture + ionizable lipid droplets
        els.append(path("M 50 56 Q 62 46 72 60 Q 82 74 96 64 Q 104 58 108 66", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(circle(50, 56, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))  # 5' cap
        els.append(circle(88, 52, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(96, 78, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.extend(arrow_seg(76, 66, 100, 86, sec["stroke"], sw=1.25, head=3.5))
    else:
        # Spherical LNP with outer PEG-lipid corona & inner ionizable lipid core
        els.append(circle(64, 64, 32, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 24, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))
        # Radial PEG-lipid brush hairs around outer surface
        n_peg = 10 + (seed % 4)
        for i in range(n_peg):
            ang = math.radians(i * 360.0 / n_peg + seed * 9)
            x1, y1 = 64 + 32 * math.cos(ang), 64 + 32 * math.sin(ang)
            x2, y2 = 64 + 41 * math.cos(ang), 64 + 41 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=1.1, role="detail"))
            els.append(circle(x2, y2, 1.9, fill=p["base"], stroke="none"))
        # Payload inside LNP: linear capped mRNA, circular RNA, or self-amplifying replicon
        if mode == "circ_rna":
            els.append(circle(64, 64, 13.5, fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
            els.append(circle(64, 50.5, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        else:
            els.append(path("M 45 58 Q 52 46 60 58 Q 68 70 76 58 Q 81 52 84 60", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
            els.append(path("M 45 72 Q 53 62 62 72 Q 71 82 82 70", fill="none", stroke=sec["base"], sw=1.35, role="contour"))
            els.append(circle(45, 58, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))  # 5' m7G cap
    return els


# --- 27. Viral-Vector & Oncolytic Virus Vaccines ---------------------------
def arch_viral_vector_vaccine(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    vec = sp.get("vec", "adeno")  # adeno, aav, oncolytic_lysis, lentivirus
    seed = sp.get("seed", 1)

    if vec == "oncolytic_lysis":
        # Oncolytic virus lysing tumor cell & releasing DAMPs + TAAs
        els.append(path("M 26 64 C 26 36 58 26 84 38 M 96 54 C 106 78 86 102 58 100 C 34 98 26 82 26 64", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Replicating icosahedral virions bursting out
        for vx, vy, vr in ((52, 62, 9.0), (74, 52, 8.0), (94, 34, 7.2), (100, 62, 7.2)):
            els.append(polygon(regular_polygon_pts(vx, vy, vr, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(76, 48, 90, 36, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(80, 64, 94, 64, sec["stroke"], sw=1.2, head=3.2))
    else:
        # Icosahedral viral capsid (Adenovirus / AAV / Lentivirus) with internal transgene dsDNA
        r_cap = 29.0 if vec == "adeno" else 33.0
        pts = regular_polygon_pts(64, 64, r_cap, 6, rot_deg=-90 + (seed % 3) * 10)
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Inner icosahedral facet lines
        for i in range(0, 6, 2):
            els.append(line(64, 64, pts[i][0], pts[i][1], stroke=p["shade"], sw=0.95, role="detail"))
        # Fiber spikes with terminal knobs (Adenovirus) or envelope glycoproteins (Lentivirus)
        if vec in ("adeno", "lentivirus"):
            for vx, vy in pts:
                dx, dy = vx - 64, vy - 64
                L = max(1e-4, math.hypot(dx, dy))
                ex, ey = clamp(vx + 11 * dx / L), clamp(vy + 11 * dy / L)
                els.append(line(vx, vy, ex, ey, stroke=p["stroke"], sw=1.3, role="contour"))
                els.append(circle(ex, ey, 3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Transgene dsDNA helix inside capsid
        els.extend(bdna_helix(46, 64, 82, 64, 5.2, 1.8, sec, phase0_deg=seed * 30, sw=1.2))
    return els


# --- 28. Subunit, VLP, Ferritin Nanoparticle & DNA Plasmid Vaccines --------
def arch_subunit_vlp_vaccine(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    fmt_v = sp.get("fmt", "vlp")  # vlp, nanoparticle, dna_plasmid, conjugate
    seed = sp.get("seed", 1)

    if fmt_v == "dna_plasmid":
        # Circular double-stranded DNA vaccine plasmid with antigen cassette & CpG motif
        els.append(circle(64, 64, 34, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(dashed_circle(64, 64, 28, stroke=p["base"], sw=1.25, dash="4 2"))
        # Antigen ORF arc highlight at top
        els.append(path("M 42 38 A 34 34 0 0 1 86 38", fill="none", stroke=sec["stroke"], sw=1.65, role="contour"))
        els.extend(bdna_helix(42, 64, 86, 64, 5.5, 2.0, sec, phase0_deg=seed * 20, sw=1.2))
    elif fmt_v == "conjugate":
        # Polysaccharide chain covalently conjugated to carrier protein globule
        els.append(path(closed_blob(46, 66, 20, 19, n=10, wobble=0.1, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(46, 66, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Branched glycan repeat chain
        chain = [(72, 48), (84, 54), (96, 48), (84, 74), (98, 78)]
        els.append(line(64, 58, 72, 48, stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(line(64, 72, 84, 74, stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(line(72, 48, 84, 54, stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(line(84, 54, 96, 48, stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(line(84, 74, 98, 78, stroke=sec["stroke"], sw=1.2, role="detail"))
        for cx, cy in chain:
            els.append(polygon(regular_polygon_pts(cx, cy, 4.8, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    else:
        # Self-assembling VLP or Ferritin/I53-50 24-mer nanoparticle displaying trimeric antigen spikes
        r_core = 23.0 if fmt_v == "nanoparticle" else 26.0
        els.append(circle(64, 64, r_core, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 64, r_core * 0.62, 6, rot_deg=seed * 12), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        n_spikes = 8 + (seed % 4)
        for i in range(n_spikes):
            ang = math.radians(i * 360.0 / n_spikes + seed * 10)
            x1, y1 = 64 + r_core * math.cos(ang), 64 + r_core * math.sin(ang)
            x2, y2 = 64 + (r_core + 12.5) * math.cos(ang), 64 + (r_core + 12.5) * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=sec["stroke"], sw=1.35, role="contour"))
            els.append(ellipse(clamp(x2), clamp(y2), 4.6, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour", transform=f"rotate({fmt(math.degrees(ang) + 90)} {fmt(clamp(x2))} {fmt(clamp(y2))})"))
    return els


# --- 29. Dendritic Cell Cross-Presentation & Priming -----------------------
def arch_dc_cross_presentation(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cross_present")  # cross_present, cdc1_priming, pdc_ifn
    seed = sp.get("seed", 1)

    if mode == "cdc1_priming":
        # cDC1 dendritic cell engaging naive CD8+ T cell with Signals 1, 2, 3
        els.append(path(dendritic_star(44, 64, 15, 25, 7, phase=seed * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(44, 64, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Naive CD8+ T cell on right
        els.append(circle(92, 64, 17, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(92, 64, 9.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        # Signal 1 (pMHC-TCR), Signal 2 (CD80-CD28), Signal 3 (IL-12)
        els.append(line(65, 58, 75, 58, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(65, 68, 75, 68, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(62, 82, 80, 82, PALETTES["muted_ochre"]["stroke"], sw=1.2, head=3.2))
        els.append(dot_cloud_path([(68, 86), (74, 88)], 2.0, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
    else:
        # Stellate DC with intracellular phagosome -> proteasome -> TAP -> MHC-I cross-presentation path
        els.append(path(dendritic_star(64, 64, 24, 40, 7 + (seed % 2), phase=seed * 0.3), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Endosome/phagosome ingesting tumor antigen
        els.append(circle(46, 56, 8.2, fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(polygon(regular_polygon_pts(46, 56, 3.6, 5), fill=sec["base"], stroke="none"))
        # Proteasome barrel in cytosol
        els.append(rect(60, 52, 8.5, 11, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(54.5, 56, 59.5, 56, sec["stroke"], sw=1.1, head=2.8))
        # ER / TAP loading onto MHC-I & export to surface
        els.append(ellipse(76, 68, 8.5, 5.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(68.5, 60, 73, 64, sec["stroke"], sw=1.1, head=2.8))
        els.extend(arrow_seg(80, 62, 92, 46, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 30. Cytokine Release Syndrome (CRS) & Amplification Cascades ----------
def arch_cytokine_storm_crs(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "feedback")  # feedback, vascular_leak, il6r_block
    seed = sp.get("seed", 1)

    if mode == "vascular_leak":
        # Endothelial barrier separating under cytokine storm (ICANS / capillary leak)
        for ex in (20, 52, 84):
            els.append(rect(ex, 64, 24, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(ellipse(ex + 12, 71, 5.0, 2.5, fill=p["base"], stroke="none"))
        # Cytokines & plasma leaking through widened endothelial gaps
        els.extend(arrow_seg(48, 34, 48, 96, sec["stroke"], sw=1.35, head=3.8))
        els.extend(arrow_seg(80, 34, 80, 96, sec["stroke"], sw=1.35, head=3.8))
        pts = [(36, 30), (64, 26), (92, 32), (48, 52), (80, 52), (48, 102), (80, 102)]
        els.append(dot_cloud_path(pts, 2.7, sec["base"], sec["stroke"]))
    else:
        # Positive feedback loop between CAR-T / T-cell (top-left), Macrophage (top-right), Endothelium (bottom)
        els.append(circle(36, 40, 14.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(36, 40, 7.2, fill=p["base"], stroke="none"))
        els.append(path(closed_blob(92, 40, 15.5, 14.5, n=10, wobble=0.12, phase=0.5), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(92, 40, 7.0, fill=sec["base"], stroke="none"))
        els.append(rect(34, 84, 60, 16, rx=5, fill=TISSUE_HEXES[0], stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        # Amplifying feedback arrows
        els.extend(arrow_seg(52, 34, 75, 34, p["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(75, 46, 52, 46, sec["stroke"], sw=1.25, head=3.5))
        els.extend(arrow_seg(86, 56, 74, 82, PALETTES["terracotta"]["stroke"], sw=1.3, head=3.5, inhib=(mode == "il6r_block")))
        els.extend(arrow_seg(42, 56, 54, 82, p["stroke"], sw=1.25, head=3.5))
        # Central cytokine burst cloud (IL-6, IFN-g, TNF-a, IL-1b)
        pts = [(64, 58), (58, 66), (70, 66), (64, 72)]
        els.append(dot_cloud_path(pts, 2.5, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    return els


# --- 31. NK Cell ADCC, Missing-Self & Perforin/Granzyme Lysis --------------
def arch_nk_adcc_lysis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "adcc")  # adcc, missing_self, perforin_pore
    seed = sp.get("seed", 1)

    if mode == "perforin_pore":
        # Perforin oligomeric pore in target bilayer delivering Granzyme B
        els.extend(lipid_bilayer(18, 110, 64.0, 5.5, PALETTES["lab_graphite"], head_r=1.8, gap_ranges=[(48, 80)], max_heads_per_leaflet=12))
        els.append(rect(50, 48, 5.5, 32, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(72.5, 48, 5.5, 32, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(64, 24, 64, 98, sec["stroke"], sw=1.35, head=4.0))
        pts = [(64, 34), (60, 64), (68, 72), (64, 102)]
        els.append(dot_cloud_path(pts, 3.0, sec["base"], sec["stroke"]))
    else:
        # NK cell (left) engaging tumor target cell (right)
        els.append(circle(34, 64, 18, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(32, 64, 8.5, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path(closed_blob(94, 64, 17, 19, n=10, wobble=0.1, phase=seed * 0.4), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(96, 64, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
        if mode == "adcc":
            # IgG bridging CD16 (FcgammaRIIIa) on NK cell to target antigen + lytic granules
            els.append(mini_igg(64, 64, 2.2, 90, PALETTES["muted_ochre"]))
            els.append(circle(44, 56, 2.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
            els.append(circle(44, 72, 2.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
            els.extend(arrow_seg(54, 44, 74, 44, p["stroke"], sw=1.2, head=3.5))
        else:
            # Missing-self: KIR inhibitory receptor unengaged (dashed), NKG2D activating receptor engaged
            els.append(line(52, 54, 75, 54, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, 54, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.extend(arrow_seg(52, 74, 74, 74, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.5, dash="3 2", inhib=True))
    return els


# --- 32. T-Cell Exhaustion & Memory Differentiation Trajectory -------------
def arch_t_cell_exhaustion(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "trajectory")  # trajectory, tpex_rescue, trm_niche
    seed = sp.get("seed", 1)

    if mode == "trm_niche":
        # Tissue-resident memory T cell (Trm) anchored to epithelial barrier via CD103/E-cadherin
        els.append(rect(18, 76, 92, 28, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 48, 20, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 48, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        for ax in (54, 64, 74):
            els.append(line(ax, 66, ax, 80, stroke=sec["stroke"], sw=1.4, role="contour"))
            els.append(circle(ax, 76, 2.6, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    else:
        # 3-stage progression: Naive/Effector -> Tpex (TCF1+) -> Tex (PD-1/TIM-3/LAG-3)
        xs = [30.0, 64.0, 96.0]
        fills = [p["tint"], sec["tint"], PALETTES["lab_graphite"]["tint"]]
        strokes = [p["stroke"], sec["stroke"], PALETTES["lab_graphite"]["stroke"]]
        for i, x in enumerate(xs):
            els.append(circle(x, 60, 12.2, fill=fills[i], stroke=strokes[i], sw=1.35, role="contour"))
            els.append(circle(x, 60, 6.2, fill=strokes[i], stroke="none"))
        els.extend(arrow_seg(43.5, 60, 50.5, 60, p["stroke"], sw=1.25, head=3.2))
        els.extend(arrow_seg(77.5, 60, 82.5, 60, sec["stroke"], sw=1.25, head=3.2))
        # Inhibitory receptor spikes accumulating on terminal Tex cell
        for ang_deg in (-60, 0, 60, 120):
            ang = math.radians(ang_deg)
            els.append(line(96 + 12.2 * math.cos(ang), 60 + 12.2 * math.sin(ang), clamp(96 + 16.5 * math.cos(ang), 18, 112), clamp(60 + 16.5 * math.sin(ang), 18, 112), stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="detail"))
        if mode == "tpex_rescue":
            # Anti-PD-1 reinvigoration burst from Tpex upward
            els.extend(arrow_seg(64, 44, 64, 24, sec["stroke"], sw=1.35, head=3.8))
            els.append(circle(64, 20, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 33. Innate PRR & Nucleic-Acid Sensing (TLR / cGAS-STING / RIG-I) ------
def arch_innate_prr_signaling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    prr = sp.get("prr", "cgas_sting")  # cgas_sting, tlr_dimer, rigi_mavs
    seed = sp.get("seed", 1)

    if prr == "cgas_sting":
        # Cytosolic dsDNA (bdna_helix) -> cGAS dimer -> 2'3'-cGAMP -> STING ER dimer -> TBK1/IRF3
        els.extend(bdna_helix(22, 30, 106, 30, 6.2, 2.4, p, phase0_deg=seed * 20))
        els.append(ellipse(55, 48, 8.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(73, 48, 8.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(64, 56, 64, 70, sec["stroke"], sw=1.25, head=3.2))
        # cGAMP cyclic dinucleotide hexagon
        els.append(polygon(regular_polygon_pts(76, 63, 4.5, 6), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="detail"))
        # STING dimer embedded in ER membrane
        els.extend(lipid_bilayer(20, 108, 84.0, 4.8, PALETTES["lab_graphite"], head_r=1.7, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
        els.append(rect(55, 72, 7, 24, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(rect(66, 72, 7, 24, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(64, 98, 64, 110, sec["stroke"], sw=1.25, head=3.2))
    elif prr == "tlr_dimer":
        # Horseshoe LRR Toll-like receptor homodimer/heterodimer in plasma/endosomal bilayer
        els.extend(lipid_bilayer(18, 110, 74.0, 5.5, PALETTES["lab_graphite"], head_r=1.8, gap_ranges=[(48, 80)], max_heads_per_leaflet=12))
        # Left & right curved horseshoe LRR ectodomains
        els.append(path("M 56 68 C 34 62 34 28 58 26 C 64 26 64 36 58 38 C 46 40 46 56 58 60 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 72 68 C 94 62 94 28 70 26 C 64 26 64 36 70 38 C 82 40 82 56 70 60 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # PAMP ligand bridged in horseshoe cleft
        els.append(circle(64, 38, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        # Cytoplasmic TIR domains recruiting MyD88/TRIF
        els.append(ellipse(57, 92, 6.5, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(71, 92, 6.5, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 105, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    else:
        # RIG-I / MDA5 sensing viral dsRNA -> MAVS filament on outer mitochondrial membrane
        els.append(path("M 22 30 Q 42 20 64 30 Q 86 40 106 30", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(path("M 22 36 Q 42 26 64 36 Q 86 46 106 36", fill="none", stroke=sec["base"], sw=1.3, role="contour"))
        els.append(ellipse(64, 52, 13, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(64, 62, 64, 74, p["stroke"], sw=1.25, head=3.2))
        # Mitochondrion with MAVS polymer
        els.append(ellipse(64, 92, 34, 15, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 92 Q 52 84 64 92 Q 76 100 86 92", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        for mx in (52, 64, 76):
            els.append(rect(mx - 2.5, 73, 5, 8, rx=1.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    return els


# --- 34. Immunotherapy Transgene Cassettes & CRISPR Cell Engineering -------
def arch_transgene_engineering(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cassette")  # cassette, trac_knockin, crispr_ko
    seed = sp.get("seed", 1)

    if mode == "cassette":
        # Linearized viral/transposon CAR transgene map flanked by LTRs + dsDNA helix
        els.extend(bdna_helix(20, 36, 108, 36, 6.0, 2.5, PALETTES["lab_graphite"], phase0_deg=seed * 25, sw=1.2))
        # Modular cassette blocks: LTR - Promoter - scFv - Costim - CD3z - LTR
        els.append(line(18, 76, 110, 76, stroke=p["stroke"], sw=1.4, role="contour"))
        blocks = [(20, 10, PALETTES["lab_graphite"]), (34, 18, p), (56, 16, sec), (76, 16, p), (96, 12, PALETTES["lab_graphite"])]
        for bx, bw, cp in blocks:
            els.append(rect(bx, 66, bw, 20, rx=3, fill=cp["tint"] if bw > 14 else cp["base"], stroke=cp["stroke"], sw=1.25, role="contour"))
        # Bent promoter transcription arrow
        els.append(path("M 36 66 L 36 56 L 48 56", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 45 53 L 49 56 L 45 59", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
    else:
        # CRISPR-Cas9 ribonucleoprotein editing TRAC / B2M / PDCD1 locus on dsDNA
        els.extend(bdna_helix(18, 66, 110, 66, 7.5, 2.6, p, phase0_deg=seed * 15))
        # Cas9 bilobed protein silhouette over target site
        els.append(ellipse(64, 52, 20, 13, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        # sgRNA stem-loop inside Cas9
        els.append(path("M 52 56 L 74 56 Q 78 44 70 44 Q 64 44 64 52", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        # Scissors / double-strand break cut marks
        els.append(line(60, 60, 68, 72, stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        els.append(line(68, 60, 60, 72, stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        if mode == "trac_knockin":
            # HDR donor CAR template inserting from below
            els.append(rect(44, 92, 40, 12, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.extend(arrow_seg(64, 90, 64, 76, p["stroke"], sw=1.25, head=3.5))
    return els


# --- 35. Cytokine Receptor Families & JAK-STAT Signaling -------------------
def arch_cytokine_receptor_jakstat(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    fam = sp.get("fam", "dimer")  # dimer (IL-2/6/IFN), trimer_tnf, tgf_smad
    seed = sp.get("seed", 1)

    els.extend(lipid_bilayer(18, 110, 64.0, 5.5, PALETTES["lab_graphite"], head_r=1.8, gap_ranges=[(46, 82)], max_heads_per_leaflet=12))

    # Receptor chains spanning membrane
    xs = [52.0, 64.0, 76.0] if fam == "trimer_tnf" else [54.0, 74.0]
    for idx, rx in enumerate(xs):
        cp = p if idx % 2 == 0 else sec
        els.append(rect(rx - 2.6, 36, 5.2, 52, rx=2.2, fill=cp["base"], stroke=cp["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(rx, 42, 4.8, 6.2, fill=cp["tint"], stroke=cp["stroke"], sw=1.2, role="contour"))

    # Cytokine ligand bridging receptor ectodomains
    if fam == "trimer_tnf":
        els.append(polygon(regular_polygon_pts(64, 28, 9.5, 3), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
    else:
        els.append(ellipse(64, 30, 11.5, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))

    # Intracellular JAK1/JAK3/TYK2 kinases + phosphorylated STAT dimer translocating down
    els.append(circle(46, 82, 5.2, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
    els.append(circle(82, 82, 5.2, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
    # STAT dimer below
    els.append(ellipse(57, 102, 7.5, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(71, 102, 7.5, 4.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(64, 86, 64, 95, p["stroke"], sw=1.2, head=3.2))
    return els


# --- 36. Allergy (IgE-FcεRI Mast Cell), Hypersensitivity & Autoimmunity ----
def arch_allergy_mast_autoimmunity(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "mast_ige")  # mast_ige, immune_complex, allo_graft
    seed = sp.get("seed", 1)

    if mode == "mast_ige":
        # Mast cell / basophil with surface FcεRI-bound IgE cross-linked by multivalent allergen -> degranulation
        els.append(path("M 20 82 Q 64 56 108 82 L 108 108 L 20 108 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Two FcεRI-IgE complexes on cell dome + FcεRI transmembrane stalks
        els.append(rect(44.5, 65, 4.5, 9, rx=1.8, fill=sec["shade"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.append(rect(79.0, 65, 4.5, 9, rx=1.8, fill=sec["shade"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.append(mini_igg(46, 54, 1.8, -14, sec))
        els.append(mini_igg(82, 54, 1.8, 14, sec))
        # Multivalent allergen cross-linking the two IgE Fab tips
        els.append(ellipse(64, 34, 15, 6.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="contour"))
        # Intracellular histamine/tryptase granules & exocytosis
        gpts = [(36, 92), (52, 86), (64, 96), (76, 86), (92, 92)]
        els.append(dot_cloud_path(gpts, 3.2, p["base"], p["stroke"]))
        els.extend(arrow_seg(64, 78, 64, 62, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.5))
    elif mode == "immune_complex":
        # Type III hypersensitivity: soluble antigen-antibody lattice depositing on vessel basement membrane
        els.append(rect(18, 86, 92, 18, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        # Cross-linked IgG-antigen immune complex lattice
        for cx, cy in ((44, 54), (64, 42), (84, 54), (64, 68)):
            els.append(circle(cx, cy, 5.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(mini_igg(54, 48, 1.25, -45, p))
        els.append(mini_igg(74, 48, 1.25, 45, p))
        els.append(mini_igg(54, 61, 1.25, -135, p))
        els.append(mini_igg(74, 61, 1.25, 135, p))
        els.extend(arrow_seg(64, 75, 64, 85, p["stroke"], sw=1.25, head=3.2))
    else:
        # Transplant allorecognition / autoimmune tissue attack
        els.append(rect(18, 68, 92, 34, rx=5, fill=TISSUE_HEXES[0], stroke=sec["stroke"], sw=1.4, role="contour"))
        for gx in (34, 64, 94):
            els.append(rect(gx - 10, 74, 20, 22, rx=3, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(circle(gx, 85, 4.2, fill=sec["base"], stroke="none"))
        # Autoreactive / alloreactive T-cell attacking graft/self tissue
        els.append(circle(64, 34, 15, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 34, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.extend(arrow_seg(64, 50, 64, 68, PALETTES["terracotta"]["stroke"], sw=1.35, head=4.0))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "car_t_construct": arch_car_t_construct,
    "logic_gated_car": arch_logic_gated_car,
    "engineered_antibody": arch_engineered_antibody,
    "bispecific_format": arch_bispecific_format,
    "tcr_pmhc_synapse": arch_tcr_pmhc_synapse,
    "immune_synapse_smac": arch_immune_synapse_smac,
    "checkpoint_pair": arch_checkpoint_pair,
    "germinal_center": arch_germinal_center,
    "bcr_affinity_maturation": arch_bcr_affinity_maturation,
    "tertiary_lymphoid": arch_tertiary_lymphoid,
    "tme_phenotype": arch_tme_phenotype,
    "caf_stroma": arch_caf_stroma,
    "mdsc_suppression": arch_mdsc_suppression,
    "tam_polarization": arch_tam_polarization,
    "treg_suppression": arch_treg_suppression,
    "tan_neutrophil": arch_tan_neutrophil,
    "hev_extravasation": arch_hev_extravasation,
    "mucosal_peyers_patch": arch_mucosal_peyers_patch,
    "siga_transcytosis": arch_siga_transcytosis,
    "complement_classical_lectin": arch_complement_classical_lectin,
    "complement_alternative_mac": arch_complement_alternative_mac,
    "complement_regulators": arch_complement_regulators,
    "inflammasome_wheel": arch_inflammasome_wheel,
    "pyroptosis_gsdmd": arch_pyroptosis_gsdmd,
    "netosis_trap": arch_netosis_trap,
    "mrna_lnp_vaccine": arch_mrna_lnp_vaccine,
    "viral_vector_vaccine": arch_viral_vector_vaccine,
    "subunit_vlp_vaccine": arch_subunit_vlp_vaccine,
    "dc_cross_presentation": arch_dc_cross_presentation,
    "cytokine_storm_crs": arch_cytokine_storm_crs,
    "nk_adcc_lysis": arch_nk_adcc_lysis,
    "t_cell_exhaustion": arch_t_cell_exhaustion,
    "innate_prr_signaling": arch_innate_prr_signaling,
    "transgene_engineering": arch_transgene_engineering,
    "cytokine_receptor_jakstat": arch_cytokine_receptor_jakstat,
    "allergy_mast_autoimmunity": arch_allergy_mast_autoimmunity,
}


def apply_structural_variant(
    els: List[str], p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]
) -> List[str]:
    """Add distinct geometric state/context micro-motifs so every icon has unique scientific geometry."""
    out = list(els)
    v = int(sp.get("var", 0))
    if v == 0:
        return out
    corner = v % 4
    shape = (v // 4) % 8
    cx = 22.0 if corner in (0, 2) else 106.0
    cy = 22.0 if corner in (0, 1) else 106.0
    rad = 4.2 + (v % 3) * 0.45
    if shape == 0:
        # Activating phosphorylation ring
        out.append(circle(cx, cy, rad, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        out.append(circle(cx, cy, rad * 0.42, fill=sec["base"], stroke="none"))
    elif shape == 1:
        # Inhibitory blockade badge
        out.append(circle(cx, cy, rad, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.1, role="detail"))
        out.append(line(cx - 2.6, cy, cx + 2.6, cy, stroke=PALETTES["terracotta"]["stroke"], sw=1.15, role="detail"))
    elif shape == 2:
        # Antigen / epitope diamond
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.5, 4, rot_deg=0), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif shape == 3:
        # Cytokine secretion triad
        pts = [(cx - 2.5, cy + 2.0), (cx + 2.5, cy + 2.0), (cx, cy - 2.5)]
        out.append(dot_cloud_path(pts, 1.55, sec["base"], sec["stroke"]))
    elif shape == 4:
        # Glycan / Fc-engineering hexagon
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.4, 6, rot_deg=15), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="detail"))
    elif shape == 5:
        # Activation plus-cross
        out.append(circle(cx, cy, rad, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        out.append(path(f"M {fmt(cx - 2.2)} {fmt(cy)} L {fmt(cx + 2.2)} {fmt(cy)} M {fmt(cx)} {fmt(cy - 2.2)} L {fmt(cx)} {fmt(cy + 2.2)}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    elif shape == 6:
        # Chemotactic directional chevron
        out.append(path(f"M {fmt(cx - 3.2)} {fmt(cy - 2.5)} L {fmt(cx + 1.8)} {fmt(cy)} L {fmt(cx - 3.2)} {fmt(cy + 2.5)}", fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
        out.append(circle(cx + 3.2, cy, 1.5, fill=sec["base"], stroke="none"))
    else:
        # Pentagonal immune complex / danger-signal star
        out.append(polygon(regular_polygon_pts(cx, cy, rad + 0.4, 5, rot_deg=-90 + (v % 5) * 12), fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    return out


# ---------------------------------------------------------------------------
# 850-Icon Scientific Catalog (36 Archetypes, Generic Scientific Names Only)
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

    # 1. CAR-T / CAR-NK / CAR-M Receptor Constructs (28)
    specs.extend(_pack("car_t_construct", "receptors-membranes", ["car-t", "chimeric-antigen-receptor", "immunotherapy"], ["GO:0002418", "NCIT:C137999"], [
        ("car_t_first_gen_cd3z", "First-Generation CAR-T Receptor (CD3z)", "slate_blue", "sage_teal", {"gen": 1, "hinge": "short", "cell": "t"}),
        ("car_t_second_gen_cd28", "Second-Generation CD28-CD3z CAR-T Receptor", "slate_blue", "terracotta", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_t_second_gen_41bb", "Second-Generation 4-1BB-CD3z CAR-T Receptor", "slate_blue", "muted_ochre", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_t_second_gen_icos", "Second-Generation ICOS-CD3z CAR-T Receptor", "sage_teal", "slate_blue", {"gen": 2, "hinge": "long", "cell": "t"}),
        ("car_t_second_gen_ox40", "Second-Generation OX40-CD3z CAR-T Receptor", "dusty_plum", "muted_ochre", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_t_second_gen_cd27", "Second-Generation CD27-CD3z CAR-T Receptor", "sage_teal", "terracotta", {"gen": 2, "hinge": "short", "cell": "t"}),
        ("car_t_third_gen_cd28_41bb", "Third-Generation CD28-4-1BB-CD3z CAR-T", "slate_blue", "dusty_plum", {"gen": 3, "hinge": "med", "cell": "t"}),
        ("car_t_third_gen_icos_41bb", "Third-Generation ICOS-4-1BB-CD3z CAR-T", "sage_teal", "dusty_plum", {"gen": 3, "hinge": "long", "cell": "t"}),
        ("car_t_third_gen_cd28_ox40", "Third-Generation CD28-OX40-CD3z CAR-T", "terracotta", "slate_blue", {"gen": 3, "hinge": "med", "cell": "t"}),
        ("car_t_fourth_gen_il12_armored", "Fourth-Generation IL-12 Armored CAR-T", "slate_blue", "terracotta", {"gen": 4, "hinge": "med", "cell": "t"}),
        ("car_t_fourth_gen_il15_armored", "Fourth-Generation IL-15 Armored CAR-T", "sage_teal", "muted_ochre", {"gen": 4, "hinge": "med", "cell": "t"}),
        ("car_t_fourth_gen_il18_armored", "Fourth-Generation IL-18 Armored CAR-T", "dusty_plum", "terracotta", {"gen": 4, "hinge": "long", "cell": "t"}),
        ("car_t_fourth_gen_il7_ccl19", "Fourth-Generation IL-7/CCL19 Armored CAR-T", "slate_blue", "sage_teal", {"gen": 4, "hinge": "long", "cell": "t"}),
        ("car_t_cd19_targeting", "Anti-CD19 B-Cell Targeting CAR Receptor", "slate_blue", "muted_ochre", {"gen": 2, "hinge": "short", "cell": "t"}),
        ("car_t_bcma_targeting", "Anti-BCMA Myeloma Targeting CAR Receptor", "dusty_plum", "sage_teal", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_t_her2_targeting", "Anti-HER2 Solid Tumor CAR Receptor", "terracotta", "muted_ochre", {"gen": 2, "hinge": "long", "cell": "t"}),
        ("car_t_gd2_targeting", "Anti-GD2 Neuroblastoma CAR Receptor", "muted_ochre", "slate_blue", {"gen": 2, "hinge": "long", "cell": "t"}),
        ("car_t_mesothelin_targeting", "Anti-Mesothelin CAR Receptor", "sage_teal", "terracotta", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_t_cldn18_2_targeting", "Anti-CLDN18.2 Gastric CAR Receptor", "slate_blue", "dusty_plum", {"gen": 2, "hinge": "short", "cell": "t"}),
        ("car_t_egfrviii_targeting", "Anti-EGFRvIII Glioma CAR Receptor", "terracotta", "sage_teal", {"gen": 2, "hinge": "med", "cell": "t"}),
        ("car_nk_dap12_receptor", "CAR-NK Receptor with DAP12 Signaling", "sage_teal", "slate_blue", {"gen": 2, "hinge": "med", "cell": "nk"}),
        ("car_nk_nkg2d_2b4_receptor", "CAR-NK NKG2D-2B4-CD3z Receptor", "sage_teal", "muted_ochre", {"gen": 3, "hinge": "short", "cell": "nk"}),
        ("car_nk_il15_armored", "IL-15 Armored Off-the-Shelf CAR-NK", "sage_teal", "terracotta", {"gen": 4, "hinge": "med", "cell": "nk"}),
        ("car_m_megf10_phagocytic", "CAR-Macrophage MEGF10 Phagocytic Receptor", "muted_ochre", "sage_teal", {"gen": 2, "hinge": "med", "cell": "m"}),
        ("car_m_fcrg_phagocytic", "CAR-Macrophage FcR-Gamma Receptor", "muted_ochre", "terracotta", {"gen": 2, "hinge": "short", "cell": "m"}),
        ("car_universal_adapter_switch", "Universal Switchable Adapter CAR Receptor", "dusty_plum", "slate_blue", {"gen": 5, "hinge": "med", "cell": "t"}),
        ("car_zipper_universal_receptor", "Leucine-Zipper Universal CAR System", "dusty_plum", "sage_teal", {"gen": 5, "hinge": "long", "cell": "t"}),
        ("car_treg_alloantigen_receptor", "Alloantigen-Specific CAR-Treg Receptor", "slate_blue", "sage_teal", {"gen": 2, "hinge": "med", "cell": "t"}),
    ]))

    # 2. Logic-Gated CARs (AND / NOT / OR / IF-THEN) (22)
    specs.extend(_pack("logic_gated_car", "receptors-membranes", ["logic-gated-car", "synthetic-immunology", "car-t"], ["GO:0002418", "NCIT:C137999"], [
        ("car_and_gate_split_signaling", "AND-Gate Split CD3z/Costim CAR System", "slate_blue", "sage_teal", {"gate": "and"}),
        ("car_and_gate_dual_antigen", "Dual-Antigen AND-Gate Combinatorial CAR", "slate_blue", "muted_ochre", {"gate": "and"}),
        ("car_and_gate_link_lat_slp76", "LAT/SLP-76 Proximal AND-Gate CAR", "sage_teal", "dusty_plum", {"gate": "and"}),
        ("car_and_gate_her2_muc1", "HER2-AND-MUC1 Solid Tumor Logic CAR", "slate_blue", "terracotta", {"gate": "and"}),
        ("car_and_gate_psca_psma", "PSCA-AND-PSMA Prostate Logic CAR", "dusty_plum", "sage_teal", {"gate": "and"}),
        ("car_not_gate_icar_pd1", "NOT-Gate Inhibitory CAR (PD-1 ITIM)", "slate_blue", "terracotta", {"gate": "not"}),
        ("car_not_gate_icar_ctla4", "NOT-Gate Inhibitory CAR (CTLA-4 Tail)", "sage_teal", "terracotta", {"gate": "not"}),
        ("car_not_gate_hla_loh_killer", "HLA Loss-of-Heterozygosity NOT-Gate CAR", "dusty_plum", "terracotta", {"gate": "not"}),
        ("car_not_gate_lilrb1_blocker", "LILRB1-Domain Inhibitory NOT-Gate CAR", "slate_blue", "muted_ochre", {"gate": "not"}),
        ("car_not_gate_on_target_off_tumor", "Healthy-Tissue Sparing NOT-Gate iCAR", "sage_teal", "terracotta", {"gate": "not"}),
        ("car_or_gate_cd19_cd20_tandem", "OR-Gate Tandem CD19/CD20 Bispecific CAR", "slate_blue", "sage_teal", {"gate": "or"}),
        ("car_or_gate_cd19_cd22_dual", "OR-Gate Dual CD19/CD22 Escape-Proof CAR", "slate_blue", "dusty_plum", {"gate": "or"}),
        ("car_or_gate_bcma_gprc5d", "OR-Gate BCMA/GPRC5D Myeloma CAR", "dusty_plum", "muted_ochre", {"gate": "or"}),
        ("car_or_gate_her2_il13ra2", "OR-Gate HER2/IL13Ra2 Glioma CAR", "terracotta", "sage_teal", {"gate": "or"}),
        ("car_or_gate_trivalent_trispecific", "OR-Gate Trivalent Antigen-Escape CAR", "sage_teal", "muted_ochre", {"gate": "or"}),
        ("car_if_then_synthetic_notch", "IF-THEN Synthetic Notch Transcriptional CAR", "dusty_plum", "slate_blue", {"gate": "syn_notch"}),
        ("car_if_then_priming_receptor", "Antigen-Primed Inducible CAR Circuit", "slate_blue", "muted_ochre", {"gate": "syn_notch"}),
        ("car_if_then_hypoxia_hif_gated", "Hypoxia-Inducible HIF-1a Gated CAR", "terracotta", "slate_blue", {"gate": "syn_notch"}),
        ("car_if_then_protease_masked", "TME Protease-Activated Masked CAR", "muted_ochre", "sage_teal", {"gate": "syn_notch"}),
        ("car_if_then_drug_on_switch", "Small-Molecule ON-Switch Heterodimer CAR", "sage_teal", "slate_blue", {"gate": "and"}),
        ("car_if_then_drug_off_degron", "Small-Molecule Degron OFF-Switch CAR", "terracotta", "dusty_plum", {"gate": "not"}),
        ("car_if_then_casp9_suicide_switch", "Inducible Caspase-9 Safety-Switch CAR", "terracotta", "lab_graphite", {"gate": "not"}),
    ]))

    # 3. Engineered Antibodies & Immunoglobulin Isotypes (28)
    specs.extend(_pack("engineered_antibody", "proteins-molecules", ["antibody", "immunoglobulin", "fc-engineering"], ["GO:0019814", "NCIT:C16295"], [
        ("igg1_monomer_canonical", "Canonical IgG1 Immunoglobulin Monomer", "slate_blue", "sage_teal", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("igg2_monomer_four_disulfide", "IgG2 Immunoglobulin (4-Disulfide Hinge)", "slate_blue", "muted_ochre", {"iso": "igg", "hinge_n": 4, "fc_mod": "none"}),
        ("igg3_monomer_extended_hinge", "IgG3 Immunoglobulin (Extended Hinge)", "slate_blue", "dusty_plum", {"iso": "igg", "hinge_n": 4, "fc_mod": "none"}),
        ("igg4_monomer_fab_arm_exchange", "IgG4 Immunoglobulin (S228P Stabilized)", "sage_teal", "slate_blue", {"iso": "igg", "hinge_n": 2, "fc_mod": "lala"}),
        ("iga1_monomer_serum", "Serum IgA1 Immunoglobulin Monomer", "sage_teal", "muted_ochre", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("iga_dimer_j_chain", "Dimeric IgA with J-Chain Bridge", "sage_teal", "slate_blue", {"iso": "iga_dimer", "fc_mod": "none"}),
        ("siga_dimer_secretory_component", "Secretory IgA Dimer with Secretory Component", "sage_teal", "terracotta", {"iso": "iga_dimer", "fc_mod": "none"}),
        ("iga2_mucosal_dimer", "Protease-Resistant Mucosal IgA2 Dimer", "sage_teal", "dusty_plum", {"iso": "iga_dimer", "fc_mod": "none"}),
        ("igm_pentamer_j_chain", "Pentameric IgM Star with J-Chain", "dusty_plum", "slate_blue", {"iso": "igm_pentamer", "fc_mod": "none"}),
        ("igm_hexamer_complement_avid", "Hexameric IgM High-Avidity Complex", "dusty_plum", "terracotta", {"iso": "igm_pentamer", "fc_mod": "hexamer"}),
        ("ige_monomer_ch4_domain", "IgE Immunoglobulin (CH1-CH4 Domains)", "terracotta", "muted_ochre", {"iso": "ige", "hinge_n": 2, "fc_mod": "none"}),
        ("igd_monomer_b_cell_surface", "IgD Immunoglobulin with Long Hinge", "muted_ochre", "slate_blue", {"iso": "igg", "hinge_n": 3, "fc_mod": "none"}),
        ("fc_silent_lala_pg_igg", "Fc-Silent LALA-PG Engineered IgG", "lab_graphite", "slate_blue", {"iso": "igg", "hinge_n": 2, "fc_mod": "lala"}),
        ("fc_afucosylated_adcc_enhanced", "Afucosylated ADCC-Enhanced IgG1", "sage_teal", "terracotta", {"iso": "igg", "hinge_n": 2, "fc_mod": "afuc"}),
        ("fc_gasdalie_fcr3a_enhanced", "Fc-Engineered High-FcgammaRIIIa Affinity IgG", "slate_blue", "terracotta", {"iso": "igg", "hinge_n": 2, "fc_mod": "afuc"}),
        ("fc_yte_fcrn_half_life_ext", "YTE FcRn-Recycling Half-Life Extended IgG", "slate_blue", "muted_ochre", {"iso": "igg", "hinge_n": 2, "fc_mod": "yte"}),
        ("fc_ls_fcrn_half_life_ext", "LS-Mutant Long-Acting Neutralizing IgG", "sage_teal", "muted_ochre", {"iso": "igg", "hinge_n": 2, "fc_mod": "yte"}),
        ("fc_hexamerization_cdc_enhanced", "Fc-Hexamerizing CDC-Enhanced IgG", "dusty_plum", "muted_ochre", {"iso": "igm_pentamer", "fc_mod": "hexamer"}),
        ("fc_aglycosylated_n297a_igg", "Aglycosylated N297A Effector-Null IgG", "lab_graphite", "sage_teal", {"iso": "igg", "hinge_n": 2, "fc_mod": "lala"}),
        ("ph_dependent_sweeping_antibody", "pH-Dependent Antigen-Sweeping IgG", "dusty_plum", "sage_teal", {"iso": "igg", "hinge_n": 2, "fc_mod": "yte"}),
        ("masked_probody_protease_igg", "Protease-Activated Masked Pro-Antibody", "muted_ochre", "terracotta", {"iso": "igg", "hinge_n": 2, "fc_mod": "lala"}),
        ("bisialylated_anti_inflam_igg", "Alpha-2,6-Sialylated Anti-Inflammatory IgG", "sage_teal", "dusty_plum", {"iso": "igg", "hinge_n": 2, "fc_mod": "afuc"}),
        ("broadly_neutralizing_bnab_igg", "Broadly Neutralizing Viral-Envelope IgG", "slate_blue", "terracotta", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("anti_idiotypic_network_igg", "Anti-Idiotypic Regulatory IgG", "dusty_plum", "slate_blue", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("catalytic_abzyme_igg", "Catalytic Antibody (Abzyme) Scaffold", "muted_ochre", "sage_teal", {"iso": "igg", "hinge_n": 2, "fc_mod": "afuc"}),
        ("chimeric_mouse_human_igg", "Chimeric Variable-Murine Constant-Human IgG", "slate_blue", "terracotta", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("humanized_cdr_grafted_igg", "CDR-Grafted Humanized Monoclonal IgG", "sage_teal", "slate_blue", {"iso": "igg", "hinge_n": 2, "fc_mod": "none"}),
        ("fully_human_phage_display_igg", "Fully Human Affinity-Matured IgG", "slate_blue", "sage_teal", {"iso": "igg", "hinge_n": 2, "fc_mod": "yte"}),
    ]))

    # 4. Bispecifics, Nanobodies, ADCs & Fragment Formats (28)
    specs.extend(_pack("bispecific_format", "proteins-molecules", ["bispecific-antibody", "nanobody", "adc", "antibody-engineering"], ["NCIT:C28227", "GO:0019814"], [
        ("tandem_scfv_t_cell_engager", "Tandem scFv Bispecific T-Cell Engager", "slate_blue", "terracotta", {"kind": "bite"}),
        ("half_life_ext_t_cell_engager", "Half-Life Extended CD3xTAA T-Cell Engager", "slate_blue", "sage_teal", {"kind": "bite"}),
        ("dart_covalent_diabody", "Dual-Affinity Re-Targeting Covalent Diabody", "dusty_plum", "sage_teal", {"kind": "bite"}),
        ("tandem_diabody_tetravalent", "Tetravalent Tandem Diabody Engager", "slate_blue", "muted_ochre", {"kind": "bite"}),
        ("scfv_monovalent_fragment", "Single-Chain Variable Fragment (scFv)", "sage_teal", "slate_blue", {"kind": "bite"}),
        ("trike_cd16_il15_taa", "Trispecific NK Engager (CD16-IL15-TAA)", "sage_teal", "terracotta", {"kind": "trike"}),
        ("trike_nkp46_cd16_taa", "NKp46/CD16 Trispecific NK Cell Engager", "sage_teal", "dusty_plum", {"kind": "trike"}),
        ("trispecific_t_cell_cd3_cd28_taa", "Trispecific CD3xCD28xTAA T-Cell Engager", "slate_blue", "terracotta", {"kind": "trike"}),
        ("trispecific_dual_checkpoint_engager", "Trispecific PD-L1xTIGITxLAG-3 Blocker", "dusty_plum", "terracotta", {"kind": "trike"}),
        ("vhh_monovalent_nanobody", "Monovalent Camelid VHH Single-Domain Antibody", "muted_ochre", "slate_blue", {"kind": "vhh"}),
        ("vhh_bivalent_tandem_nanobody", "Bivalent Tandem VHH Nanobody Construct", "muted_ochre", "sage_teal", {"kind": "vhh"}),
        ("vhh_trivalent_half_life_nanobody", "Trivalent Anti-Albumin VHH Nanobody", "muted_ochre", "dusty_plum", {"kind": "vhh"}),
        ("vnar_shark_single_domain", "Shark VNAR Single-Domain Antigen Receptor", "sage_teal", "muted_ochre", {"kind": "vhh"}),
        ("vhh_fc_fusion_heavy_only", "VHH-Fc Heavy-Chain-Only Fusion Antibody", "dusty_plum", "muted_ochre", {"kind": "vhh"}),
        ("adc_cleavable_val_cit_mmae", "ADC with Protease-Cleavable Linker & Payload", "slate_blue", "terracotta", {"kind": "adc"}),
        ("adc_topoisomerase_inhibitor_dar8", "High-DAR Topoisomerase-I Inhibitor ADC", "dusty_plum", "terracotta", {"kind": "adc"}),
        ("adc_noncleavable_thioether", "Non-Cleavable Lysosomal-Catabolism ADC", "sage_teal", "terracotta", {"kind": "adc"}),
        ("adc_site_specific_engineered_cys", "Site-Specific Cysteine-Conjugated ADC", "slate_blue", "muted_ochre", {"kind": "adc"}),
        ("adc_immune_stimulating_tlr_agonist", "Immune-Stimulating TLR-Agonist ADC (ISAC)", "sage_teal", "muted_ochre", {"kind": "adc"}),
        ("adc_degrader_antibody_conjugate", "Degrader-Antibody Conjugate (DAC)", "dusty_plum", "sage_teal", {"kind": "adc"}),
        ("radioimmunoconjugate_alpha_emitter", "Targeted Alpha-Emitter Radioimmunoconjugate", "terracotta", "muted_ochre", {"kind": "adc"}),
        ("knob_into_hole_asymmetric_bsab", "Knob-into-Hole Asymmetric Bispecific IgG", "slate_blue", "terracotta", {"kind": "asymmetric_bsab"}),
        ("domain_crossover_bispecific_igg", "CH1-CL Domain-Crossover Bispecific IgG", "sage_teal", "dusty_plum", {"kind": "asymmetric_bsab"}),
        ("controlled_fab_arm_exchange_bsab", "Controlled Fab-Arm Exchange Bispecific IgG", "slate_blue", "sage_teal", {"kind": "asymmetric_bsab"}),
        ("common_light_chain_bispecific", "Common Light-Chain Asymmetric Bispecific", "dusty_plum", "muted_ochre", {"kind": "asymmetric_bsab"}),
        ("immunocytokine_igg_il2_fusion", "Tumor-Targeted IgG-IL-2 Immunocytokine", "slate_blue", "sage_teal", {"kind": "immunocytokine"}),
        ("immunocytokine_igg_il12_fusion", "Tumor-Targeted IgG-IL-12 Immunocytokine", "dusty_plum", "terracotta", {"kind": "immunocytokine"}),
        ("immunocytokine_pd1_il2v_cis", "Cis-Targeted PD-1-IL-2v Immunocytokine", "sage_teal", "terracotta", {"kind": "immunocytokine"}),
    ]))

    # 5. TCR-pMHC-I & TCR-pMHC-II Synapses with CD3 ITAMs (26)
    specs.extend(_pack("tcr_pmhc_synapse", "receptors-membranes", ["tcr", "mhc", "antigen-presentation", "cd3"], ["GO:0042101", "GO:0042611"], [
        ("tcr_ab_pmhc1_cd8_complex", "TCRab-pMHC-I Synapse with CD8 Co-Receptor", "slate_blue", "sage_teal", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_ab_pmhc1_cd3_itams", "TCRab-pMHC-I Complex with CD3 ITAM Phosphorylation", "slate_blue", "terracotta", {"mhc": 1, "corec": False, "gd": False}),
        ("tcr_ab_pmhc2_cd4_complex", "TCRab-pMHC-II Synapse with CD4 Co-Receptor", "sage_teal", "slate_blue", {"mhc": 2, "corec": True, "gd": False}),
        ("tcr_ab_pmhc2_cd3_itams", "TCRab-pMHC-II Complex with CD3 ITAM Signaling", "sage_teal", "terracotta", {"mhc": 2, "corec": False, "gd": False}),
        ("tcr_ab_neoantigen_mhc1", "Neoantigen Peptide-MHC-I TCR Recognition", "slate_blue", "muted_ochre", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_ab_viral_epitope_mhc1", "Viral Peptide-MHC-I Cytotoxic TCR Synapse", "terracotta", "slate_blue", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_ab_cancer_testis_mhc1", "Cancer-Testis Antigen pMHC-I TCR Synapse", "dusty_plum", "slate_blue", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_ab_kras_g12d_mhc1", "Mutant KRAS Peptide-HLA-I TCR Recognition", "slate_blue", "dusty_plum", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_ab_tp53_neoepitope_mhc1", "Mutant p53 Neoepitope pMHC-I TCR Synapse", "terracotta", "sage_teal", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_gd_btn3a1_phosphoantigen", "Gamma-Delta TCR Phosphoantigen Recognition", "dusty_plum", "muted_ochre", {"mhc": 1, "corec": False, "gd": True}),
        ("tcr_gd_cd1d_lipid_synapse", "Gamma-Delta TCR CD1d Lipid-Antigen Synapse", "dusty_plum", "sage_teal", {"mhc": 1, "corec": False, "gd": True}),
        ("inkt_tcr_cd1d_alphagalcer", "iNKT TCR-CD1d Glycolipid Presentation", "muted_ochre", "sage_teal", {"mhc": 1, "corec": False, "gd": True}),
        ("mait_tcr_mr1_riboflavin", "MAIT Cell TCR-MR1 Microbial Metabolite Synapse", "sage_teal", "muted_ochre", {"mhc": 1, "corec": False, "gd": True}),
        ("engineered_tcr_t_affinity_enh", "Affinity-Enhanced Engineered TCR-T Synapse", "slate_blue", "terracotta", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_mimic_antibody_pmhc", "TCR-Mimic Antibody Recognizing pMHC-I", "dusty_plum", "terracotta", {"mhc": 1, "corec": False, "gd": False}),
        ("tcr_pmhc_catch_bond_force", "TCR-pMHC Mechanosensing Catch-Bond", "slate_blue", "muted_ochre", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_lck_zap70_activation", "Lck-ZAP70 Proximal TCR Signalosome", "slate_blue", "terracotta", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_cd4_th1_mhc2_synapse", "Th1 CD4+ TCR-pMHC-II Activation Synapse", "sage_teal", "slate_blue", {"mhc": 2, "corec": True, "gd": False}),
        ("tcr_cd4_tfh_bcell_mhc2", "Tfh-B Cell Cognate pMHC-II Synapse", "dusty_plum", "sage_teal", {"mhc": 2, "corec": True, "gd": False}),
        ("tcr_cd4_treg_self_mhc2", "Treg High-Affinity Self-pMHC-II Recognition", "sage_teal", "dusty_plum", {"mhc": 2, "corec": True, "gd": False}),
        ("tcr_thymic_positive_selection", "Thymic Cortical Positive Selection Synapse", "slate_blue", "sage_teal", {"mhc": 1, "corec": True, "gd": False}),
        ("tcr_thymic_negative_selection", "Thymic Medullary Negative Selection Synapse", "terracotta", "dusty_plum", {"mhc": 2, "corec": True, "gd": False}),
        ("tcr_superantigen_crosslink", "Bacterial Superantigen TCR-MHC-II Cross-Link", "terracotta", "muted_ochre", {"mhc": 2, "corec": False, "gd": False}),
        ("tcr_kinetic_proofreading_state", "TCR Kinetic Proofreading Threshold State", "lab_graphite", "slate_blue", {"mhc": 1, "corec": False, "gd": False}),
        ("tcr_b2m_loss_immune_escape", "Beta-2-Microglobulin Loss MHC-I Escape", "lab_graphite", "terracotta", {"mhc": 1, "corec": False, "gd": False}),
        ("tcr_hla_dm_peptide_editing", "HLA-DM Catalyzed MHC-II Peptide Editing", "muted_ochre", "slate_blue", {"mhc": 2, "corec": False, "gd": False}),
    ]))

    # 6. Immunological Synapse Bullseye (cSMAC / pSMAC / dSMAC) (22)
    specs.extend(_pack("immune_synapse_smac", "cells-immune", ["immunological-synapse", "csmac", "psmac", "dsmac"], ["GO:0001772", "GO:0001913"], [
        ("smac_bullseye_mature_synapse", "Mature Bullseye Immunological Synapse", "slate_blue", "sage_teal", {"view": "en_face"}),
        ("smac_csmac_tcr_microclusters", "cSMAC Central TCR Microcluster Core", "slate_blue", "terracotta", {"view": "en_face"}),
        ("smac_psmac_lfa1_icam1_ring", "pSMAC LFA-1/ICAM-1 Integrin Adhesion Ring", "sage_teal", "slate_blue", {"view": "en_face"}),
        ("smac_dsmac_f_actin_lamellipod", "dSMAC Peripheral F-Actin Contractile Ring", "dusty_plum", "sage_teal", {"view": "en_face"}),
        ("smac_cd45_kinetic_segregation", "Kinetic Segregation Excluding CD45 Phosphatase", "muted_ochre", "slate_blue", {"view": "en_face"}),
        ("smac_car_t_noncanonical_synapse", "Non-Canonical Disorganized CAR-T Synapse", "terracotta", "slate_blue", {"view": "en_face"}),
        ("smac_nk_activating_synapse", "NK Cell Activating Lytic Synapse", "sage_teal", "terracotta", {"view": "en_face"}),
        ("smac_nk_inhibitory_synapse", "NK Cell Inhibitory KIR-MHC-I Synapse", "lab_graphite", "dusty_plum", {"view": "en_face"}),
        ("smac_b_cell_antigen_extraction", "B-Cell Antigen-Extraction Immune Synapse", "dusty_plum", "muted_ochre", {"view": "en_face"}),
        ("smac_kinapse_migratory_tcell", "Migratory Asymmetric T-Cell Kinapse", "sage_teal", "muted_ochre", {"view": "en_face"}),
        ("smac_ectosome_tcr_budding", "Synaptic Ectosome TCR-Enriched Vesicle Budding", "slate_blue", "dusty_plum", {"view": "en_face"}),
        ("smac_mtoc_polarization_ctl", "Polarized MTOC & Lytic Granule Docking", "slate_blue", "terracotta", {"view": "side_secretion"}),
        ("smac_ctl_perforin_exocytosis", "CTL Synaptic Perforin/Granzyme Exocytosis", "slate_blue", "terracotta", {"view": "side_secretion"}),
        ("smac_ctl_serial_killing_hit", "CTL Serial-Killing Lytic Hit Synapse", "terracotta", "slate_blue", {"view": "side_secretion"}),
        ("smac_fasl_fas_death_synapse", "FasL-Fas Extrinsic Apoptosis Synapse", "dusty_plum", "terracotta", {"view": "side_secretion"}),
        ("smac_trail_dr5_cytotoxic", "TRAIL-DR5 Cytotoxic Immune Synapse", "muted_ochre", "terracotta", {"view": "side_secretion"}),
        ("smac_trogocytosis_membrane_nib", "Synaptic Trogocytosis Membrane Nibbling", "sage_teal", "terracotta", {"view": "side_secretion"}),
        ("smac_dc_tcell_polarized_il12", "DC-T Cell Polarized IL-12 Secretory Synapse", "sage_teal", "muted_ochre", {"view": "side_secretion"}),
        ("smac_tfh_bcell_cd40l_synapse", "Tfh-B Cell CD40L-CD40 Helper Synapse", "dusty_plum", "sage_teal", {"view": "side_secretion"}),
        ("smac_calcium_orai1_influx", "Synaptic STIM1-Orai1 Ca2+ Influx Microdomain", "slate_blue", "muted_ochre", {"view": "side_secretion"}),
        ("smac_car_t_rapid_detachment", "CAR-T Rapid Target Detachment & Recycling", "sage_teal", "slate_blue", {"view": "side_secretion"}),
        ("smac_actin_clearance_secretion", "Central F-Actin Clearance for Granule Release", "slate_blue", "dusty_plum", {"view": "en_face"}),
    ]))

    # 7. Immune Checkpoint Pairs & Blockade (30)
    specs.extend(_pack("checkpoint_pair", "receptors-membranes", ["immune-checkpoint", "immunotherapy", "checkpoint-blockade"], ["GO:0002683", "NCIT:C143250"], [
        ("ckpt_pd1_pdl1_engaged", "PD-1 / PD-L1 Inhibitory Checkpoint Engagement", "slate_blue", "terracotta", {"mode": "engaged"}),
        ("ckpt_pd1_pdl2_engaged", "PD-1 / PD-L2 Inhibitory Checkpoint Pair", "slate_blue", "dusty_plum", {"mode": "engaged"}),
        ("ckpt_pd1_blockade_mab", "Anti-PD-1 Checkpoint Blockade Antibody", "slate_blue", "terracotta", {"mode": "blocked_mab"}),
        ("ckpt_pdl1_blockade_mab", "Anti-PD-L1 Checkpoint Blockade Antibody", "terracotta", "slate_blue", {"mode": "blocked_mab"}),
        ("ckpt_ctla4_cd80_dimer", "CTLA-4 / CD80 (B7-1) High-Affinity Dimer", "dusty_plum", "terracotta", {"mode": "dimer_ctla4"}),
        ("ckpt_ctla4_cd86_dimer", "CTLA-4 / CD86 (B7-2) Inhibitory Pair", "dusty_plum", "muted_ochre", {"mode": "dimer_ctla4"}),
        ("ckpt_ctla4_blockade_mab", "Anti-CTLA-4 Checkpoint Blockade Antibody", "dusty_plum", "terracotta", {"mode": "blocked_mab"}),
        ("ckpt_lag3_mhc2_engaged", "LAG-3 / MHC-II Inhibitory Checkpoint Pair", "dusty_plum", "slate_blue", {"mode": "engaged"}),
        ("ckpt_lag3_fgl1_engaged", "LAG-3 / FGL1 Tumor-Derived Ligand Pair", "dusty_plum", "terracotta", {"mode": "engaged"}),
        ("ckpt_lag3_blockade_mab", "Anti-LAG-3 Checkpoint Blockade Antibody", "dusty_plum", "sage_teal", {"mode": "blocked_mab"}),
        ("ckpt_tim3_galectin9", "TIM-3 / Galectin-9 Exhaustion Checkpoint", "terracotta", "muted_ochre", {"mode": "engaged"}),
        ("ckpt_tim3_ceacam1", "TIM-3 / CEACAM1 Inhibitory Cis/Trans Pair", "terracotta", "dusty_plum", {"mode": "engaged"}),
        ("ckpt_tim3_blockade_mab", "Anti-TIM-3 Checkpoint Blockade Antibody", "terracotta", "sage_teal", {"mode": "blocked_mab"}),
        ("ckpt_tigit_cd155_pvr", "TIGIT / CD155 (PVR) Inhibitory Checkpoint", "slate_blue", "dusty_plum", {"mode": "engaged"}),
        ("ckpt_tigit_cd112_nectin2", "TIGIT / CD112 (Nectin-2) Checkpoint Pair", "slate_blue", "muted_ochre", {"mode": "engaged"}),
        ("ckpt_tigit_blockade_mab", "Anti-TIGIT Checkpoint Blockade Antibody", "slate_blue", "sage_teal", {"mode": "blocked_mab"}),
        ("ckpt_cd47_sirpa_dont_eat", "CD47 / SIRPa Macrophage Don't-Eat-Me Signal", "muted_ochre", "terracotta", {"mode": "engaged"}),
        ("ckpt_cd47_sirpa_blockade", "Anti-CD47 / SIRPa Phagocytosis Blockade", "muted_ochre", "sage_teal", {"mode": "blocked_mab"}),
        ("ckpt_nkg2a_hla_e_engaged", "NKG2A-CD94 / HLA-E NK/T-Cell Checkpoint", "sage_teal", "terracotta", {"mode": "engaged"}),
        ("ckpt_nkg2a_blockade_mab", "Anti-NKG2A NK-Reinvigorating Blockade", "sage_teal", "slate_blue", {"mode": "blocked_mab"}),
        ("ckpt_vista_psgl1_acidic", "VISTA / PSGL-1 Acidic-TME Checkpoint", "lab_graphite", "terracotta", {"mode": "engaged"}),
        ("ckpt_btla_hvem_engaged", "BTLA / HVEM Inhibitory Checkpoint Pair", "dusty_plum", "lab_graphite", {"mode": "engaged"}),
        ("ckpt_b7h3_tumor_checkpoint", "B7-H3 (CD276) Tumor Immune Checkpoint", "terracotta", "lab_graphite", {"mode": "engaged"}),
        ("ckpt_siglec15_myeloid", "Siglec-15 Macrophage Immune Checkpoint", "muted_ochre", "dusty_plum", {"mode": "engaged"}),
        ("ckpt_cd24_siglec10_dont_eat", "CD24 / Siglec-10 Innate Don't-Eat-Me Pair", "muted_ochre", "terracotta", {"mode": "engaged"}),
        ("ckpt_cd28_cd80_costim", "CD28 / CD80 Co-Stimulatory Signal 2", "sage_teal", "slate_blue", {"mode": "costim"}),
        ("ckpt_41bb_41bbl_costim", "4-1BB (CD137) / 4-1BBL Co-Stimulatory Pair", "sage_teal", "muted_ochre", {"mode": "costim"}),
        ("ckpt_ox40_ox40l_costim", "OX40 (CD134) / OX40L Co-Stimulatory Pair", "slate_blue", "sage_teal", {"mode": "costim"}),
        ("ckpt_icos_icosl_costim", "ICOS / ICOSL Tfh Co-Stimulatory Pair", "dusty_plum", "sage_teal", {"mode": "costim"}),
        ("ckpt_cd40_cd40l_licensing", "CD40 / CD40L Dendritic Cell Licensing", "sage_teal", "terracotta", {"mode": "costim"}),
    ]))

    # 8. Germinal Center Dark/Light Zones & Affinity Selection (22)
    specs.extend(_pack("germinal_center", "animals-anatomy", ["germinal-center", "b-cell", "affinity-maturation"], ["GO:0002467", "UBERON:0010754"], [
        ("gc_dark_light_zone_architecture", "Germinal Center Dark & Light Zone Architecture", "slate_blue", "sage_teal", {"zone": "full"}),
        ("gc_dark_zone_centroblasts", "Dark Zone Proliferating Centroblasts (CXCR4+)", "slate_blue", "dusty_plum", {"zone": "dark_shm"}),
        ("gc_dark_zone_shm_diversification", "Dark Zone Somatic Hypermutation Diversification", "dusty_plum", "slate_blue", {"zone": "dark_shm"}),
        ("gc_light_zone_centrocytes", "Light Zone Affinity-Testing Centrocytes (CD83+)", "sage_teal", "muted_ochre", {"zone": "light_fdc"}),
        ("gc_fdc_immune_complex_trap", "Follicular Dendritic Cell CR1/CR2 Antigen Trap", "muted_ochre", "slate_blue", {"zone": "light_fdc"}),
        ("gc_tfh_bcell_selection", "Tfh-Mediated Positive Affinity Selection", "sage_teal", "dusty_plum", {"zone": "light_fdc"}),
        ("gc_cyclic_reentry_cxcr4_cxcr5", "CXCR4/CXCR5 Cyclic Re-Entry Migration", "slate_blue", "muted_ochre", {"zone": "full"}),
        ("gc_long_lived_plasma_exit", "Long-Lived Plasma Cell Bone-Marrow Exit", "dusty_plum", "terracotta", {"zone": "exit_plasma"}),
        ("gc_memory_b_cell_exit", "Class-Switched Memory B-Cell Exit", "sage_teal", "slate_blue", {"zone": "exit_plasma"}),
        ("gc_tingible_body_macrophage", "Tingible Body Macrophage Apoptotic Clearance", "muted_ochre", "terracotta", {"zone": "full"}),
        ("gc_bcl6_master_regulator", "BCL6-Driven Germinal Center Program", "dusty_plum", "slate_blue", {"zone": "dark_shm"}),
        ("gc_tfr_follicular_regulatory", "Tfr Follicular Regulatory T-Cell Suppression", "terracotta", "sage_teal", {"zone": "light_fdc"}),
        ("gc_clonal_burst_dominance", "High-Affinity Clonal Burst Dominance", "slate_blue", "terracotta", {"zone": "dark_shm"}),
        ("gc_mantle_zone_naive_b", "Naive IgD+ B-Cell Follicular Mantle Zone", "lab_graphite", "slate_blue", {"zone": "full"}),
        ("gc_extracellular_antibody_feedback", "Antibody-Feedback Epitope Masking in GC", "muted_ochre", "dusty_plum", {"zone": "light_fdc"}),
        ("gc_marginal_zone_b_response", "Splenic Marginal Zone T-Independent Response", "sage_teal", "muted_ochre", {"zone": "full"}),
        ("gc_extrafollicular_plasmablast", "Extrafollicular Short-Lived Plasmablast Burst", "terracotta", "slate_blue", {"zone": "exit_plasma"}),
        ("gc_b_cell_t_border_priming", "T-B Border Initial Cognate B-Cell Priming", "slate_blue", "sage_teal", {"zone": "full"}),
        ("gc_il21_stat3_plasma_diff", "Tfh IL-21 Driven Plasma Cell Differentiation", "dusty_plum", "muted_ochre", {"zone": "exit_plasma"}),
        ("gc_myc_positive_selection_pulse", "c-Myc+ Positively Selected Light Zone B Cell", "terracotta", "sage_teal", {"zone": "light_fdc"}),
        ("gc_broad_epitope_re_engagement", "Recall Memory B-Cell Secondary GC Re-Entry", "sage_teal", "dusty_plum", {"zone": "full"}),
        ("gc_subcapsular_sinus_macrophage", "Subcapsular Sinus Macrophage Antigen Relay", "muted_ochre", "slate_blue", {"zone": "full"}),
    ]))

    # 9. BCR Signaling & AID SHM/CSR DNA Editing (22)
    specs.extend(_pack("bcr_affinity_maturation", "dna-rna-crispr", ["bcr", "shm", "csr", "aid", "antibody-genetics"], ["GO:0016446", "GO:0045190"], [
        ("bcr_mig_igalpha_igbeta_complex", "BCR Complex (mIg + Ig-alpha/Ig-beta ITAMs)", "slate_blue", "sage_teal", {"mode": "bcr_complex"}),
        ("bcr_syk_btk_blnk_signalosome", "BCR Syk-BTK-BLNK Intracellular Signalosome", "slate_blue", "terracotta", {"mode": "bcr_complex"}),
        ("bcr_cd19_cd21_cd81_coreceptor", "BCR CD19/CD21/CD81 Complement Co-Receptor", "sage_teal", "muted_ochre", {"mode": "bcr_complex"}),
        ("bcr_fcgr2b_inhibitory_ship1", "BCR-FcgammaRIIb SHIP1 Inhibitory Co-Ligation", "terracotta", "lab_graphite", {"mode": "bcr_complex"}),
        ("bcr_cd22_siglec2_dampening", "BCR CD22 (Siglec-2) SHP-1 Dampening", "dusty_plum", "lab_graphite", {"mode": "bcr_complex"}),
        ("bcr_tonic_pi3k_survival", "Tonic BCR PI3K-Akt B-Cell Survival Signaling", "slate_blue", "muted_ochre", {"mode": "bcr_complex"}),
        ("bcr_antigen_internalization", "BCR-Mediated Antigen Endocytosis & Loading", "sage_teal", "dusty_plum", {"mode": "bcr_complex"}),
        ("aid_somatic_hypermutation_v_gene", "AID Cytidine Deamination in Ig Variable Locus", "dusty_plum", "terracotta", {"mode": "shm"}),
        ("aid_ung_base_excision_shm", "AID-UNG Base-Excision Somatic Hypermutation", "slate_blue", "muted_ochre", {"mode": "shm"}),
        ("aid_pol_eta_error_prone_repair", "Pol-Eta Error-Prone Mismatch Repair in SHM", "sage_teal", "terracotta", {"mode": "shm"}),
        ("aid_r_loop_transcription_bubble", "Transcription R-Loop Exposing ssDNA to AID", "slate_blue", "dusty_plum", {"mode": "shm"}),
        ("aid_wrcy_hotspot_targeting", "WRCY Motif Hotspot Hypermutation Targeting", "muted_ochre", "terracotta", {"mode": "shm"}),
        ("csr_switch_region_recombination", "Ig Heavy-Chain Class-Switch Recombination (CSR)", "slate_blue", "sage_teal", {"mode": "csr"}),
        ("csr_excised_switch_circle", "Excised Circular Switch-Region DNA Byproduct", "dusty_plum", "muted_ochre", {"mode": "csr"}),
        ("csr_igg1_il4_switch", "IL-4 Driven IgM-to-IgG1 Class Switching", "sage_teal", "slate_blue", {"mode": "csr"}),
        ("csr_iga_tgfb_mucosal_switch", "TGF-Beta Driven Mucosal IgA Class Switching", "sage_teal", "terracotta", {"mode": "csr"}),
        ("csr_ige_il4_il13_allergy_switch", "IL-4/IL-13 Driven IgE Class Switching", "terracotta", "muted_ochre", {"mode": "csr"}),
        ("csr_nhej_double_strand_ligation", "NHEJ DNA Ligase-IV Switch-Region Joining", "lab_graphite", "slate_blue", {"mode": "csr"}),
        ("vdj_rag1_rag2_recombination", "RAG1/RAG2 V(D)J Recombination Complex", "slate_blue", "dusty_plum", {"mode": "shm"}),
        ("vdj_tdt_junctional_diversity", "TdT Non-Templated N-Nucleotide Addition", "muted_ochre", "sage_teal", {"mode": "shm"}),
        ("vdj_allelic_exclusion_check", "Heavy-Chain Allelic Exclusion Checkpoint", "dusty_plum", "lab_graphite", {"mode": "csr"}),
        ("vdj_receptor_editing_kappa_lambda", "Autoreactive BCR Light-Chain Receptor Editing", "terracotta", "sage_teal", {"mode": "csr"}),
    ], cat_overrides={
        "bcr_mig_igalpha_igbeta_complex": "receptors-membranes",
        "bcr_syk_btk_blnk_signalosome": "signaling-arrows",
        "bcr_cd19_cd21_cd81_coreceptor": "receptors-membranes",
        "bcr_fcgr2b_inhibitory_ship1": "receptors-membranes",
        "bcr_cd22_siglec2_dampening": "receptors-membranes",
    }))

    # 10. Tertiary Lymphoid Structures (TLS) (20)
    specs.extend(_pack("tertiary_lymphoid", "animals-anatomy", ["tertiary-lymphoid-structure", "tls", "tumor-immunology"], ["UBERON:0000029", "NCIT:C176734"], [
        ("tls_mature_gc_positive", "Mature Germinal-Center-Positive Intratumoral TLS", "slate_blue", "sage_teal", {"maturity": "mature"}),
        ("tls_primary_follicle_stage", "Primary-Follicle Stage Tumor TLS", "slate_blue", "muted_ochre", {"maturity": "primary"}),
        ("tls_early_lymphoid_aggregate", "Early T/B Lymphoid Aggregate Pre-TLS", "sage_teal", "lab_graphite", {"maturity": "early"}),
        ("tls_pnad_hev_gateway", "PNAd+ High Endothelial Venule TLS Gateway", "terracotta", "slate_blue", {"maturity": "mature"}),
        ("tls_cxcl13_b_cell_recruitment", "CXCL13-Driven B-Cell Follicle Nucleation", "slate_blue", "dusty_plum", {"maturity": "mature"}),
        ("tls_ccl19_ccl21_t_zone", "CCL19/CCL21 T-Cell Zone Compartmentalization", "sage_teal", "slate_blue", {"maturity": "mature"}),
        ("tls_fdc_cd21_cd23_network", "CD21+/CD23+ FDC Stromal Meshwork in TLS", "muted_ochre", "slate_blue", {"maturity": "mature"}),
        ("tls_plasma_cell_igg_tracks", "Intratumoral TLS-Derived IgG Plasma Tracks", "dusty_plum", "terracotta", {"maturity": "mature"}),
        ("tls_peritumoral_invasive_margin", "Peritumoral Invasive-Margin TLS Cluster", "slate_blue", "terracotta", {"maturity": "primary"}),
        ("tls_ici_responder_biomarker", "Checkpoint-Responder Mature TLS Signature", "sage_teal", "terracotta", {"maturity": "mature"}),
        ("tls_ltbr_stromal_organizer", "LTalpha1beta2-LTbetaR Stromal Organizer Axis", "muted_ochre", "sage_teal", {"maturity": "primary"}),
        ("tls_chronic_autoimmune_synovium", "Ectopic Autoimmune Synovial TLS", "terracotta", "dusty_plum", {"maturity": "mature"}),
        ("tls_balt_bronchus_associated", "Inducible Bronchus-Associated Lymphoid Tissue", "sage_teal", "slate_blue", {"maturity": "mature"}),
        ("tls_fat_associated_lymphoid", "Fat-Associated Lymphoid Cluster (FALC)", "muted_ochre", "lab_graphite", {"maturity": "early"}),
        ("tls_dc_lamp_mature_t_zone", "DC-LAMP+ Mature Dendritic Cell T-Zone in TLS", "sage_teal", "muted_ochre", {"maturity": "mature"}),
        ("tls_tfh_bcell_in_situ_help", "In-Situ Tfh-B Cell Collaboration in TLS", "dusty_plum", "sage_teal", {"maturity": "mature"}),
        ("tls_fibroblastic_reticular_net", "Fibroblastic Reticular Cell (FRC) Conduit Net", "lab_graphite", "slate_blue", {"maturity": "primary"}),
        ("tls_anti_tumor_autoantibody", "TLS-Generated Tumor-Reactive Antibody Clone", "slate_blue", "terracotta", {"maturity": "mature"}),
        ("tls_treg_infiltrated_suppressed", "Treg-Infiltrated Suppressed Tumor TLS", "terracotta", "lab_graphite", {"maturity": "primary"}),
        ("tls_therapeutic_induction_agonist", "Therapeutically Induced STING/LTbR TLS", "sage_teal", "dusty_plum", {"maturity": "mature"}),
    ]))

    # 11. Tumor Microenvironment Immune Phenotypes (24)
    specs.extend(_pack("tme_phenotype", "cells-immune", ["tumor-microenvironment", "tme", "immuno-oncology"], ["NCIT:C94498", "GO:0002418"], [
        ("tme_immune_inflamed_hot", "Immune-Inflamed (Hot) Tumor Microenvironment", "terracotta", "sage_teal", {"pheno": "hot"}),
        ("tme_immune_excluded_stromal", "Immune-Excluded Stromal-Barrier TME", "terracotta", "muted_ochre", {"pheno": "excluded"}),
        ("tme_immune_desert_cold", "Immune-Desert (Cold) Tumor Microenvironment", "lab_graphite", "slate_blue", {"pheno": "desert"}),
        ("tme_hypoxic_necrotic_core", "Hypoxic Acidic Necrotic Tumor Core", "dusty_plum", "terracotta", {"pheno": "hypoxic"}),
        ("tme_cd8_til_dense_infiltrate", "Dense CD8+ TIL Parenchymal Infiltration", "slate_blue", "sage_teal", {"pheno": "hot"}),
        ("tme_tgfb_peritumoral_exclusion", "TGF-Beta Mediated T-Cell Exclusion Rim", "terracotta", "muted_ochre", {"pheno": "excluded"}),
        ("tme_wnt_beta_catenin_desert", "Wnt/Beta-Catenin Driven Immune Desert", "lab_graphite", "dusty_plum", {"pheno": "desert"}),
        ("tme_lactate_acidosis_suppression", "Warburg Lactate Acidosis Immune Suppression", "muted_ochre", "terracotta", {"pheno": "hypoxic"}),
        ("tme_adenosine_cd73_hypoxia", "Hypoxia-Induced CD73/Adenosine Niche", "dusty_plum", "muted_ochre", {"pheno": "hypoxic"}),
        ("tme_ido1_kynurenine_depletion", "IDO1 Tryptophan-Depletion Kynurenine Niche", "muted_ochre", "lab_graphite", {"pheno": "hypoxic"}),
        ("tme_potassium_necrosis_block", "Necrotic Extracellular K+ T-Cell Paralysis", "lab_graphite", "terracotta", {"pheno": "hypoxic"}),
        ("tme_ifng_cxcl9_cxcl10_hot", "IFN-Gamma CXCL9/CXCL10 Chemokine Hot TME", "sage_teal", "slate_blue", {"pheno": "hot"}),
        ("tme_msi_high_hypermutated", "MSI-High Neoantigen-Rich Inflamed TME", "terracotta", "slate_blue", {"pheno": "hot"}),
        ("tme_vegf_abnormal_vasculature", "VEGF-Driven Abnormal Tortuous TME Vessels", "terracotta", "dusty_plum", {"pheno": "excluded"}),
        ("tme_collagen_matrix_cage", "Dense Cross-Linked Collagen T-Cell Cage", "muted_ochre", "slate_blue", {"pheno": "excluded"}),
        ("tme_myeloid_dominated_cold", "Myeloid-Dominated T-Cell-Poor TME", "muted_ochre", "terracotta", {"pheno": "desert"}),
        ("tme_cold_to_hot_conversion", "Therapeutic Cold-to-Hot TME Remodeling", "sage_teal", "terracotta", {"pheno": "hot"}),
        ("tme_metastatic_pre_niche", "Pre-Metastatic Immunosuppressive Niche", "dusty_plum", "lab_graphite", {"pheno": "desert"}),
        ("tme_brain_glioma_microglia_niche", "Glioma Microglia/MDM Immunosuppressive TME", "dusty_plum", "sage_teal", {"pheno": "excluded"}),
        ("tme_pancreatic_desmoplastic_tme", "Desmoplastic Pancreatic Stroma-Rich TME", "muted_ochre", "terracotta", {"pheno": "excluded"}),
        ("tme_liver_tolerogenic_metastasis", "Tolerogenic Hepatic Metastasis TME", "terracotta", "lab_graphite", {"pheno": "desert"}),
        ("tme_bone_osteolytic_tme", "Osteolytic Bone-Marrow Metastatic TME", "lab_graphite", "muted_ochre", {"pheno": "hypoxic"}),
        ("tme_immunogenic_cell_death_icd", "Immunogenic Cell Death (CALR/ATP/HMGB1) TME", "sage_teal", "terracotta", {"pheno": "hot"}),
        ("tme_abscopal_radiation_primed", "Radiation-Primed Abscopal Inflamed TME", "slate_blue", "terracotta", {"pheno": "hot"}),
    ]))

    # 12. Cancer-Associated Fibroblasts (CAF) & ECM Remodeling (22)
    specs.extend(_pack("caf_stroma", "cells-immune", ["caf", "fibroblast", "ecm", "stroma", "tme"], ["CL:0000057", "NCIT:C176734"], [
        ("caf_mycaf_alpha_sma_contractile", "Myofibroblastic myCAF (alpha-SMA+/FAP+)", "muted_ochre", "terracotta", {"sub": "mycaf"}),
        ("caf_icaf_il6_cxcl12_secretory", "Inflammatory iCAF (IL-6/CXCL12 Secretory)", "muted_ochre", "dusty_plum", {"sub": "icaf"}),
        ("caf_apcaf_mhc2_presenting", "Antigen-Presenting apCAF (MHC-II+/CD74+)", "muted_ochre", "sage_teal", {"sub": "apcaf"}),
        ("caf_ecm_collagen_crosslink", "LOX/LOXL2 Cross-Linked Collagen Barrier", "lab_graphite", "muted_ochre", {"sub": "ecm_wall"}),
        ("caf_fap_positive_immunosuppress", "FAP+ Immunosuppressive Tumor Fibroblast", "terracotta", "muted_ochre", {"sub": "mycaf"}),
        ("caf_lrrc15_tgfb_driven", "LRRC15+ TGF-Beta Driven Myofibroblast", "terracotta", "dusty_plum", {"sub": "mycaf"}),
        ("caf_cxcl12_t_cell_trap", "CAF CXCL12-CXCR4 T-Cell Sequestration", "dusty_plum", "slate_blue", {"sub": "icaf"}),
        ("caf_tgfb_smad_activation", "TGF-Beta Induced Quiescent-to-CAF Transition", "sage_teal", "terracotta", {"sub": "mycaf"}),
        ("caf_lif_jak_stat_icaf", "LIF-Driven JAK/STAT3 iCAF Polarization", "dusty_plum", "muted_ochre", {"sub": "icaf"}),
        ("caf_hyaluronan_interstitial_press", "CAF Hyaluronan High Interstitial Pressure", "lab_graphite", "sage_teal", {"sub": "ecm_wall"}),
        ("caf_mmp2_mmp9_matrix_remodel", "CAF MMP2/MMP9 Basement-Membrane Remodeling", "terracotta", "sage_teal", {"sub": "ecm_wall"}),
        ("caf_treg_induction_apcaf", "apCAF-Mediated Naive CD4-to-Treg Induction", "sage_teal", "dusty_plum", {"sub": "apcaf"}),
        ("caf_pdl2_fasl_t_cell_killing", "CAF PD-L2/FasL Direct T-Cell Elimination", "terracotta", "lab_graphite", {"sub": "apcaf"}),
        ("caf_vegfa_angiogenic_support", "CAF VEGF-A Pro-Angiogenic Stromal Support", "muted_ochre", "terracotta", {"sub": "icaf"}),
        ("caf_periostin_metastatic_track", "Periostin+ Aligned Migration Track CAF", "lab_graphite", "terracotta", {"sub": "ecm_wall"}),
        ("caf_metabolic_lactate_shuttle", "Reverse-Warburg CAF-to-Tumor Lactate Shuttle", "muted_ochre", "slate_blue", {"sub": "icaf"}),
        ("caf_stellate_pancreatic_psc", "Activated Pancreatic Stellate Cell (PSC)", "muted_ochre", "terracotta", {"sub": "mycaf"}),
        ("caf_hepatic_stellate_hsc_fibrosis", "Activated Hepatic Stellate Cell in Tumor", "terracotta", "muted_ochre", {"sub": "mycaf"}),
        ("caf_cd10_gpr77_chemoresistance", "CD10+/GPR77+ Chemoresistance-Inducing CAF", "dusty_plum", "terracotta", {"sub": "icaf"}),
        ("caf_fap_car_t_depletion_target", "FAP-Targeted Stromal-Depleting Therapy", "slate_blue", "muted_ochre", {"sub": "apcaf"}),
        ("caf_fibronectin_eda_stiffening", "EDA-Fibronectin Mechanosensing Matrix Stiffening", "lab_graphite", "dusty_plum", {"sub": "ecm_wall"}),
        ("caf_vascular_pericyte_derived", "Pericyte-Derived Vascular Tumor Fibroblast", "sage_teal", "muted_ochre", {"sub": "mycaf"}),
    ]))

    # 13. Myeloid-Derived Suppressor Cells (PMN-MDSC / M-MDSC) (22)
    specs.extend(_pack("mdsc_suppression", "cells-immune", ["mdsc", "myeloid-suppressor", "immunosuppression", "tme"], ["CL:0000766", "NCIT:C129927"], [
        ("mdsc_pmn_granulocytic", "PMN-MDSC (CD11b+ CD15+ LOX-1+ Granulocytic)", "muted_ochre", "terracotta", {"sub": "pmn"}),
        ("mdsc_monocytic_m_mdsc", "Monocytic M-MDSC (CD14+ HLA-DR-low)", "dusty_plum", "terracotta", {"sub": "mono"}),
        ("mdsc_early_stage_e_mdsc", "Early-Stage Immature e-MDSC Progenitor", "lab_graphite", "muted_ochre", {"sub": "mono"}),
        ("mdsc_arg1_arginine_depletion", "MDSC Arginase-1 L-Arginine Depletion", "muted_ochre", "terracotta", {"sub": "ros_tcell"}),
        ("mdsc_inos_nitric_oxide_block", "MDSC iNOS Nitric Oxide T-Cell Suppression", "dusty_plum", "terracotta", {"sub": "ros_tcell"}),
        ("mdsc_ros_peroxynitrite_tcr", "MDSC Peroxynitrite TCR Nitration", "terracotta", "muted_ochre", {"sub": "ros_tcell"}),
        ("mdsc_cystine_sequestration", "MDSC Cystine Sequestration & T-Cell Starvation", "lab_graphite", "terracotta", {"sub": "ros_tcell"}),
        ("mdsc_cd3z_chain_downreg", "MDSC-Induced T-Cell CD3-Zeta Downregulation", "slate_blue", "terracotta", {"sub": "ros_tcell"}),
        ("mdsc_adam17_cd62l_shedding", "MDSC ADAM17-Mediated L-Selectin Shedding", "muted_ochre", "slate_blue", {"sub": "pmn"}),
        ("mdsc_pdl1_hypoxia_upreg", "Hypoxia-HIF1a Upregulated PD-L1+ MDSC", "terracotta", "dusty_plum", {"sub": "mono"}),
        ("mdsc_cxcr2_tumor_recruitment", "CXCL1/2/8-CXCR2 PMN-MDSC Tumor Recruitment", "muted_ochre", "sage_teal", {"sub": "pmn"}),
        ("mdsc_ccl2_ccr2_recruitment", "CCL2-CCR2 Monocytic M-MDSC Recruitment", "dusty_plum", "sage_teal", {"sub": "mono"}),
        ("mdsc_gmcsf_g_csf_expansion", "Tumor GM-CSF/G-CSF Emergency Myelopoiesis", "muted_ochre", "slate_blue", {"sub": "pmn"}),
        ("mdsc_stat3_s100a8_s100a9", "STAT3-S100A8/A9 MDSC Expansion Axis", "terracotta", "muted_ochre", {"sub": "pmn"}),
        ("mdsc_fatp2_pge2_lipid_uptake", "FATP2 Lipid-Uptake PGE2+ PMN-MDSC", "muted_ochre", "dusty_plum", {"sub": "pmn"}),
        ("mdsc_nk_cell_nkg2d_suppression", "MDSC Membrane-TGFb NK NKG2D Suppression", "sage_teal", "terracotta", {"sub": "ros_tcell"}),
        ("mdsc_treg_expansion_il10_tgfb", "MDSC-Driven Treg Induction (IL-10/TGF-b)", "dusty_plum", "sage_teal", {"sub": "ros_tcell"}),
        ("mdsc_m_mdsc_to_tam_diff", "Hypoxic M-MDSC Differentiation into M2 TAM", "dusty_plum", "muted_ochre", {"sub": "mono"}),
        ("mdsc_ferroptosis_immunosuppress", "Ferroptotic PMN-MDSC Lipid-Peroxide Release", "terracotta", "lab_graphite", {"sub": "pmn"}),
        ("mdsc_atra_maturation_therapy", "ATRA-Induced MDSC Differentiation to Mature DC", "sage_teal", "slate_blue", {"sub": "mono"}),
        ("mdsc_er_stress_chop_xbp1", "ER-Stress CHOP/XBP1 Activated Tumor MDSC", "lab_graphite", "dusty_plum", {"sub": "mono"}),
        ("mdsc_premetastatic_lung_niche", "Pre-Metastatic Lung PMN-MDSC Seeding", "muted_ochre", "lab_graphite", {"sub": "pmn"}),
    ]))

    # 14. Tumor-Associated Macrophages (M1 / M2 TAM & Phagocytosis) (24)
    specs.extend(_pack("tam_polarization", "cells-immune", ["macrophage", "tam", "m1-m2", "phagocytosis"], ["CL:0000235", "GO:0006909"], [
        ("tam_m1_proinflammatory", "M1 Pro-Inflammatory Macrophage (iNOS+/CD86+)", "sage_teal", "slate_blue", {"state": "m1"}),
        ("tam_m2a_il4_il13_wound", "M2a Alternatively Activated TAM (CD206+/Arg1+)", "muted_ochre", "terracotta", {"state": "m2"}),
        ("tam_m2b_immune_complex", "M2b Immune-Complex Regulatory Macrophage", "dusty_plum", "muted_ochre", {"state": "m2"}),
        ("tam_m2c_il10_tgfb_deactivated", "M2c IL-10/TGF-Beta Immunosuppressive TAM", "terracotta", "dusty_plum", {"state": "m2"}),
        ("tam_m2d_vegf_angiogenic", "M2d Pro-Angiogenic VEGF+ Tumor Macrophage", "terracotta", "muted_ochre", {"state": "m2"}),
        ("tam_trem2_lipid_associated", "TREM2+ Lipid-Associated Immunosuppressive TAM", "dusty_plum", "terracotta", {"state": "m2"}),
        ("tam_spp1_osteopontin_fibrotic", "SPP1+ Pro-Fibrotic Poor-Prognosis TAM", "muted_ochre", "lab_graphite", {"state": "m2"}),
        ("tam_c1q_complement_efferocytic", "C1q+ Efferocytic Immunoregulatory TAM", "slate_blue", "dusty_plum", {"state": "m2"}),
        ("tam_folr2_tissue_resident", "FOLR2+ Perivascular Tissue-Resident Macrophage", "sage_teal", "muted_ochre", {"state": "m1"}),
        ("tam_cd163_cd204_scavenger", "CD163+/CD204+ Scavenger-Receptor TAM", "terracotta", "lab_graphite", {"state": "m2"}),
        ("tam_m1_m2_plasticity_switch", "M1-to-M2 / M2-to-M1 Macrophage Reprogramming", "sage_teal", "terracotta", {"state": "balance"}),
        ("tam_csf1r_blockade_repolarize", "CSF1R Blockade TAM Depletion/Repolarization", "slate_blue", "sage_teal", {"state": "balance"}),
        ("tam_cd40_agonist_m1_reprogram", "CD40-Agonist Driven M1 Antitumor Reprogramming", "sage_teal", "muted_ochre", {"state": "balance"}),
        ("tam_pi3kg_inhibition_switch", "PI3K-Gamma Inhibition M2-to-M1 Switch", "slate_blue", "terracotta", {"state": "balance"}),
        ("tam_tlr7_8_agonist_repolarize", "TLR7/8 Agonist Macrophage Activation Switch", "dusty_plum", "sage_teal", {"state": "balance"}),
        ("tam_adcp_antibody_phagocytosis", "Antibody-Dependent Cellular Phagocytosis (ADCP)", "sage_teal", "terracotta", {"state": "phago"}),
        ("tam_cd47_blockade_eat_me", "CD47 Blockade Restoring Tumor Phagocytosis", "slate_blue", "terracotta", {"state": "phago"}),
        ("tam_efferocytosis_mertk_ps", "MerTK-Phosphatidylserine Apoptotic Efferocytosis", "muted_ochre", "dusty_plum", {"state": "phago"}),
        ("tam_calreticulin_lrp1_eat_me", "Calreticulin-LRP1 Pro-Phagocytic Eat-Me Signal", "sage_teal", "muted_ochre", {"state": "phago"}),
        ("tam_car_macrophage_engulfment", "CAR-Macrophage Targeted Tumor Engulfment", "slate_blue", "sage_teal", {"state": "phago"}),
        ("tam_m1_ifng_lps_classical", "IFN-Gamma/LPS Classically Activated M1", "sage_teal", "terracotta", {"state": "m1"}),
        ("tam_m1_il12_cxcl9_antitumor", "IL-12/CXCL9-Secreting Antitumor M1 Macrophage", "slate_blue", "sage_teal", {"state": "m1"}),
        ("tam_tie2_perivascular_intravas", "TIE2+ Perivascular Metastasis-Assisting TAM", "terracotta", "slate_blue", {"state": "m2"}),
        ("tam_iron_export_ferroportin", "Iron-Exporting Ferroportin+ Tumor-Feeding TAM", "muted_ochre", "terracotta", {"state": "m2"}),
    ]))

    # 15. Regulatory T Cells (Treg) Suppression Mechanisms (24)
    specs.extend(_pack("treg_suppression", "cells-immune", ["treg", "foxp3", "immune-tolerance", "immunosuppression"], ["CL:0000815", "GO:0045066"], [
        ("treg_il2_cd25_cytokine_sink", "Treg High-Affinity CD25 IL-2 Deprivation Sink", "slate_blue", "sage_teal", {"mech": "il2_sink"}),
        ("treg_cd39_cd73_adenosine_axis", "Treg CD39/CD73 Extracellular Adenosine Generation", "dusty_plum", "muted_ochre", {"mech": "adenosine"}),
        ("treg_ctla4_cd80_trogocytosis", "Treg CTLA-4 Trans-Endocytosis of DC CD80/CD86", "dusty_plum", "terracotta", {"mech": "ctla4_dc"}),
        ("treg_il10_tgfb_il35_cytokines", "Treg Inhibitory IL-10 / TGF-Beta / IL-35 Secretion", "slate_blue", "terracotta", {"mech": "cytokine"}),
        ("treg_granzyme_perforin_cytolysis", "Treg Granzyme-B/Perforin Effector T-Cell Lysis", "terracotta", "slate_blue", {"mech": "cytokine"}),
        ("treg_lag3_dc_maturation_block", "Treg LAG-3 Mediated DC Maturation Suppression", "dusty_plum", "sage_teal", {"mech": "ctla4_dc"}),
        ("treg_ido_induction_dc_ctla4", "Treg CTLA-4 Induced IDO Expression in DC", "muted_ochre", "terracotta", {"mech": "ctla4_dc"}),
        ("treg_camp_gap_junction_transfer", "Treg Intracellular cAMP Gap-Junction Transfer", "sage_teal", "dusty_plum", {"mech": "cytokine"}),
        ("treg_thymic_natural_ttreg", "Thymic-Derived Natural FOXP3+ tTreg", "slate_blue", "dusty_plum", {"mech": "il2_sink"}),
        ("treg_peripheral_induced_ptreg", "Peripherally Induced TGF-Beta pTreg", "sage_teal", "muted_ochre", {"mech": "il2_sink"}),
        ("treg_tr1_il10_foxp3_neg", "Type-1 Regulatory Tr1 Cell (IL-10+/LAG-3+/CD49b+)", "sage_teal", "slate_blue", {"mech": "cytokine"}),
        ("treg_ccr4_ccr8_tumor_homing", "CCR4+/CCR8+ Tumor-Infiltrating Effector Treg", "terracotta", "dusty_plum", {"mech": "il2_sink"}),
        ("treg_fc_depletion_anti_ccr8", "Anti-CCR8 ADCC Selective Intratumoral Treg Depletion", "slate_blue", "terracotta", {"mech": "ctla4_dc"}),
        ("treg_gitr_agonist_destabilize", "GITR-Agonist Treg Lineage Destabilization", "muted_ochre", "terracotta", {"mech": "cytokine"}),
        ("treg_garp_latent_tgfb_dock", "GARP-Bound Latent TGF-Beta Activation on Treg", "dusty_plum", "terracotta", {"mech": "adenosine"}),
        ("treg_nrp1_semaphorin4a_stabilize", "Neuropilin-1/Sema4a Treg Stability Axis", "slate_blue", "muted_ochre", {"mech": "adenosine"}),
        ("treg_a2ar_adenosine_teff_block", "Adenosine A2AR-Mediated Effector T-Cell Block", "muted_ochre", "terracotta", {"mech": "adenosine"}),
        ("treg_gut_ror_gt_microbiota", "Microbiota-Induced RORgt+ Colonic Treg", "sage_teal", "muted_ochre", {"mech": "il2_sink"}),
        ("treg_visceral_adipose_pparg", "PPAR-Gamma+ Visceral Adipose Tissue Treg", "muted_ochre", "sage_teal", {"mech": "il2_sink"}),
        ("treg_amphiregulin_tissue_repair", "Amphiregulin-Secreting Tissue-Repair Treg", "sage_teal", "slate_blue", {"mech": "cytokine"}),
        ("treg_fragile_ifng_reprogrammed", "Fragile IFN-Gamma+ Reprogrammed Tumor Treg", "terracotta", "sage_teal", {"mech": "cytokine"}),
        ("treg_cd8_kir_regulatory_tcell", "KIR+ CD8+ Regulatory Suppressor T Cell", "dusty_plum", "slate_blue", {"mech": "ctla4_dc"}),
        ("treg_breg_il10_regulatory_b", "IL-10+ Regulatory B Cell (Breg) Suppression", "slate_blue", "sage_teal", {"mech": "cytokine"}),
        ("treg_low_dose_il2_expansion", "Low-Dose IL-2 Selective Treg Expansion Therapy", "slate_blue", "sage_teal", {"mech": "il2_sink"}),
    ]))

    # 16. Tumor-Associated Neutrophils (N1 / N2 TAN) (20)
    specs.extend(_pack("tan_neutrophil", "cells-immune", ["neutrophil", "tan", "n1-n2", "innate-immunity"], ["CL:0000775", "GO:0042119"], [
        ("tan_n1_antitumor_cytotoxic", "N1 Antitumor Cytotoxic Neutrophil (IFN-b Primed)", "sage_teal", "slate_blue", {"mode": "n1"}),
        ("tan_n2_protumor_tgfb_polarized", "N2 Pro-Tumor Neutrophil (TGF-Beta Polarized)", "terracotta", "muted_ochre", {"mode": "n2"}),
        ("tan_mmp9_vegf_angiogenesis", "TAN MMP9/VEGF Angiogenic Matrix Remodeling", "terracotta", "dusty_plum", {"mode": "degranulate"}),
        ("tan_neutrophil_swarming_ltb4", "LTB4-Driven Neutrophil Swarming Aggregation", "muted_ochre", "terracotta", {"mode": "swarm"}),
        ("tan_ros_h2o2_tumor_killing", "N1 Neutrophil H2O2/TRPM2 Tumor Cell Killing", "sage_teal", "terracotta", {"mode": "degranulate"}),
        ("tan_adcc_fcar_iga_killing", "IgA-Fc-Alpha-RI Mediated Neutrophil ADCC", "slate_blue", "sage_teal", {"mode": "n1"}),
        ("tan_trogoptosis_membrane_lysis", "Neutrophil Trogoptosis Antibody-Mediated Lysis", "slate_blue", "terracotta", {"mode": "degranulate"}),
        ("tan_ctc_cluster_metastasis", "Neutrophil-CTC Cluster Promoting Metastasis", "terracotta", "slate_blue", {"mode": "swarm"}),
        ("tan_azurophilic_mpo_degranul", "Azurophilic Primary Granule MPO Exocytosis", "dusty_plum", "terracotta", {"mode": "degranulate"}),
        ("tan_specific_lactoferrin_granule", "Secondary Specific Granule Release", "muted_ochre", "sage_teal", {"mode": "degranulate"}),
        ("tan_low_density_neutrophil_ldn", "Low-Density Immunosuppressive Neutrophil (LDN)", "lab_graphite", "terracotta", {"mode": "n2"}),
        ("tan_high_density_neutrophil_hdn", "High-Density Mature Cytotoxic Neutrophil (HDN)", "slate_blue", "sage_teal", {"mode": "n1"}),
        ("tan_cxcr4_aged_neutrophil", "CXCR4-High Aged Senescent Neutrophil", "dusty_plum", "lab_graphite", {"mode": "n2"}),
        ("tan_apc_hybrid_mhc2_tan", "APC-Like MHC-II+ Hybrid Tumor Neutrophil", "sage_teal", "muted_ochre", {"mode": "n1"}),
        ("tan_b_cell_helper_nbh", "Splenic B-Cell Helper Neutrophil (NBH)", "slate_blue", "dusty_plum", {"mode": "n1"}),
        ("tan_arg1_t_cell_suppression", "TAN Arginase-1 Granule T-Cell Suppression", "terracotta", "muted_ochre", {"mode": "n2"}),
        ("tan_c_met_hgf_nitric_oxide", "c-MET+ HGF-Recruited Nitric Oxide TAN", "muted_ochre", "terracotta", {"mode": "n2"}),
        ("tan_prokineticin2_angiogenic", "Bv8/PROK2-Secreting Anti-VEGF Escape TAN", "terracotta", "lab_graphite", {"mode": "n2"}),
        ("tan_reverse_transmigration", "Neutrophil Reverse Transendothelial Migration", "slate_blue", "muted_ochre", {"mode": "swarm"}),
        ("tan_cxcl8_il8_chemotaxis", "Tumor IL-8 (CXCL8) Neutrophil Swarming", "muted_ochre", "sage_teal", {"mode": "swarm"}),
    ]))

    # 17. High Endothelial Venules (HEV) & Lymphocyte Extravasation (22)
    specs.extend(_pack("hev_extravasation", "animals-anatomy", ["hev", "extravasation", "diapedesis", "leukocyte-homing"], ["GO:0050900", "UBERON:0001980"], [
        ("hev_cuboidal_cross_section", "High Endothelial Venule (HEV) Cuboidal Cross-Section", "terracotta", "slate_blue", {"step": "cross_section"}),
        ("hev_pnad_l_selectin_tethering", "PNAd / L-Selectin (CD62L) Lymphocyte Tethering", "slate_blue", "terracotta", {"step": "rolling"}),
        ("hev_ccl21_ccr7_chemokine_arrest", "CCL21-CCR7 Chemokine-Triggered Firm Arrest", "sage_teal", "slate_blue", {"step": "arrest"}),
        ("hev_lfa1_icam1_integrin_lock", "High-Affinity LFA-1 / ICAM-1 Integrin Lock", "slate_blue", "sage_teal", {"step": "arrest"}),
        ("hev_paracellular_diapedesis", "Paracellular Lymphocyte Diapedesis Through HEV", "slate_blue", "terracotta", {"step": "diapedesis"}),
        ("hev_transcellular_pore_migration", "Transcellular Endothelial-Pore Diapedesis", "dusty_plum", "terracotta", {"step": "diapedesis"}),
        ("hev_madcam1_a4b7_gut_homing", "MAdCAM-1 / alpha4-beta7 Mucosal Gut Homing", "sage_teal", "muted_ochre", {"step": "arrest"}),
        ("hev_vla4_vcam1_inflamed_vessel", "VLA-4 / VCAM-1 Inflamed-Endothelium Arrest", "terracotta", "muted_ochre", {"step": "arrest"}),
        ("hev_psgl1_p_selectin_rolling", "PSGL-1 / P-Selectin Leukocyte Rolling Cascade", "muted_ochre", "terracotta", {"step": "rolling"}),
        ("hev_e_selectin_slow_rolling", "E-Selectin Slow-Rolling Adhesion Transition", "terracotta", "slate_blue", {"step": "rolling"}),
        ("hev_pecam1_cd99_junction_crawl", "PECAM-1 (CD31) / CD99 Junctional Crawling", "slate_blue", "dusty_plum", {"step": "diapedesis"}),
        ("hev_tumor_associated_ta_hev", "Tumor-Associated HEV (TA-HEV) Entry Portal", "terracotta", "sage_teal", {"step": "cross_section"}),
        ("hev_s1p_s1pr1_lymph_node_egress", "S1P-S1PR1 Gradient Lymph Node Egress", "sage_teal", "slate_blue", {"step": "diapedesis"}),
        ("hev_cla_skin_homing_tcell", "CLA / E-Selectin Cutaneous Skin Homing", "muted_ochre", "sage_teal", {"step": "rolling"}),
        ("hev_cxcr3_cxcl10_tme_homing", "CXCR3-CXCL10 Effector T-Cell Tumor Homing", "slate_blue", "sage_teal", {"step": "arrest"}),
        ("hev_endothelial_anergy_vegf", "VEGF-Induced Endothelial Anergy (ICAM-1 Loss)", "lab_graphite", "terracotta", {"step": "rolling"}),
        ("hev_fasl_vascular_immune_barrier", "Endothelial FasL Selective CD8+ T-Cell Barrier", "terracotta", "lab_graphite", {"step": "cross_section"}),
        ("hev_lyve1_lymphatic_entry", "LYVE-1+ Initial Lymphatic DC Entry Flap", "sage_teal", "dusty_plum", {"step": "diapedesis"}),
        ("hev_blood_brain_barrier_vla4", "CNS Blood-Brain Barrier T-Cell Extravasation", "dusty_plum", "terracotta", {"step": "diapedesis"}),
        ("hev_pericyte_basement_exit", "Pericyte-Gap Basement-Membrane Exit", "muted_ochre", "slate_blue", {"step": "cross_section"}),
        ("hev_platelet_neutrophil_bridge", "Platelet-P-Selectin Bridging Leukocyte Arrest", "terracotta", "muted_ochre", {"step": "rolling"}),
        ("hev_glycocalyx_shedding_access", "Endothelial Glycocalyx Shedding Exposing ICAM-1", "lab_graphite", "sage_teal", {"step": "arrest"}),
    ]))

    # 18. Mucosal Immunity, Peyer's Patch & M-Cell (22)
    specs.extend(_pack("mucosal_peyers_patch", "animals-anatomy", ["mucosal-immunity", "peyers-patch", "m-cell", "gut-immunity"], ["UBERON:0001211", "CL:0000894"], [
        ("mucosal_m_cell_transcytosis", "Microfold M-Cell Luminal Antigen Transcytosis", "sage_teal", "slate_blue", {"mode": "m_cell"}),
        ("mucosal_m_cell_gp2_capture", "M-Cell GP2 Receptor Bacterial Capture", "sage_teal", "terracotta", {"mode": "m_cell"}),
        ("mucosal_peyers_patch_dome", "Peyer's Patch Follicle-Associated Dome", "slate_blue", "sage_teal", {"mode": "peyers_dome"}),
        ("mucosal_sed_dendritic_cell", "Subepithelial Dome CD11b+ Dendritic Cell", "muted_ochre", "sage_teal", {"mode": "m_cell"}),
        ("mucosal_iel_cd8aa_sentinel", "Intraepithelial Lymphocyte (CD8aa IEL) Sentinel", "slate_blue", "dusty_plum", {"mode": "m_cell"}),
        ("mucosal_iel_gamma_delta_repair", "Epithelial-Surveillance Gamma-Delta IEL", "dusty_plum", "sage_teal", {"mode": "m_cell"}),
        ("mucosal_goblet_cell_gap_passage", "Goblet-Cell-Associated Antigen Passage (GAP)", "sage_teal", "muted_ochre", {"mode": "m_cell"}),
        ("mucosal_cx3cr1_transepithelial_dc", "CX3CR1+ Macrophage Transepithelial Dendrite", "muted_ochre", "slate_blue", {"mode": "m_cell"}),
        ("mucosal_paneth_defensin_crypt", "Paneth Cell Alpha-Defensin Crypt Defense", "terracotta", "sage_teal", {"mode": "peyers_dome"}),
        ("mucosal_ilc3_il22_barrier_repair", "ILC3-Derived IL-22 Epithelial Barrier Repair", "sage_teal", "slate_blue", {"mode": "peyers_dome"}),
        ("mucosal_ilc2_tuft_helminth", "Tuft Cell IL-25 / ILC2 Type-2 Mucosal Circuit", "dusty_plum", "terracotta", {"mode": "peyers_dome"}),
        ("mucosal_cd103_dc_retinoic_acid", "CD103+ Mucosal DC Retinoic Acid Imprinting", "muted_ochre", "sage_teal", {"mode": "m_cell"}),
        ("mucosal_oral_tolerance_treg", "Oral Antigen Tolerance via Mesenteric Treg", "slate_blue", "sage_teal", {"mode": "peyers_dome"}),
        ("mucosal_isolated_lymphoid_follicle", "Isolated Lymphoid Follicle (ILF) in Colon", "slate_blue", "muted_ochre", {"mode": "peyers_dome"}),
        ("mucosal_nalt_nasal_lymphoid", "Nasal-Associated Lymphoid Tissue (NALT)", "dusty_plum", "slate_blue", {"mode": "peyers_dome"}),
        ("mucosal_th17_sfb_homeostasis", "Commensal-Induced Homeostatic Gut Th17", "terracotta", "sage_teal", {"mode": "peyers_dome"}),
        ("mucosal_scfa_butyrate_treg", "Microbial Butyrate-HDAC Treg Induction", "sage_teal", "muted_ochre", {"mode": "peyers_dome"}),
        ("mucosal_muc2_inner_mucus_shield", "Stratified MUC2 Inner Mucus Sterile Barrier", "lab_graphite", "sage_teal", {"mode": "m_cell"}),
        ("mucosal_tight_junction_claudin", "Epithelial Claudin/Occludin Tight-Junction Seal", "slate_blue", "lab_graphite", {"mode": "m_cell"}),
        ("mucosal_fcrn_igg_bidirectional", "Epithelial FcRn Bidirectional IgG Transport", "dusty_plum", "muted_ochre", {"mode": "m_cell"}),
        ("mucosal_lamina_propria_plasma", "Lamina Propria IgA+ Plasma Cell Niche", "sage_teal", "dusty_plum", {"mode": "peyers_dome"}),
        ("mucosal_dysbiosis_barrier_breach", "Mucosal Barrier Breach & Bacterial Translocation", "terracotta", "lab_graphite", {"mode": "m_cell"}),
    ]))

    # 19. Secretory IgA (sIgA) & pIgR Transcytosis (20)
    specs.extend(_pack("siga_transcytosis", "receptors-membranes", ["siga", "pigr", "transcytosis", "mucosal-immunity"], ["GO:0071746", "GO:0002414"], [
        ("siga_pigr_basolateral_binding", "Dimeric IgA Binding Basolateral pIgR Receptor", "sage_teal", "slate_blue", {"stage": "binding"}),
        ("siga_vesicular_transcytosis", "Epithelial pIgR-dIgA Vesicular Transcytosis", "sage_teal", "dusty_plum", {"stage": "transcytosis"}),
        ("siga_apical_proteolytic_cleavage", "Apical pIgR Cleavage Releasing Secretory IgA", "sage_teal", "muted_ochre", {"stage": "luminal_siga"}),
        ("siga_immune_exclusion_pathogen", "Luminal sIgA Immune Exclusion of Pathogen", "sage_teal", "terracotta", {"stage": "luminal_siga"}),
        ("siga_toxin_neutralization_lumen", "Mucosal sIgA Bacterial Toxin Neutralization", "slate_blue", "terracotta", {"stage": "luminal_siga"}),
        ("siga_intracellular_virus_neut", "Intracellular Transcytosing dIgA Virus Block", "dusty_plum", "terracotta", {"stage": "transcytosis"}),
        ("siga_excretory_antigen_clearance", "Lamina Propria dIgA-Antigen Excretory Clearance", "slate_blue", "sage_teal", {"stage": "transcytosis"}),
        ("siga_commensal_enchained_growth", "sIgA Enchained Growth of Gut Commensals", "sage_teal", "muted_ochre", {"stage": "luminal_siga"}),
        ("siga_mucus_tethering_secretory", "Secretory Component Glycan Mucus Tethering", "muted_ochre", "sage_teal", {"stage": "luminal_siga"}),
        ("siga_igm_pentamer_pigr_transport", "Pentameric IgM pIgR Compensatory Transcytosis", "dusty_plum", "slate_blue", {"stage": "transcytosis"}),
        ("siga_retrotranscytosis_m_cell", "sIgA-Antigen Retrotranscytosis via Dectin-1", "sage_teal", "terracotta", {"stage": "binding"}),
        ("siga_salivary_gland_secretion", "Salivary Gland Acinar sIgA Secretion", "slate_blue", "sage_teal", {"stage": "luminal_siga"}),
        ("siga_respiratory_airway_siga", "Airway Bronchial Epithelial sIgA Defense", "sage_teal", "slate_blue", {"stage": "luminal_siga"}),
        ("siga_breast_milk_lactation_siga", "Mammary Epithelial Lactational sIgA Transfer", "muted_ochre", "sage_teal", {"stage": "transcytosis"}),
        ("siga_biliary_hepatocyte_transport", "Hepatobiliary pIgR-dIgA Secretion Axis", "muted_ochre", "slate_blue", {"stage": "transcytosis"}),
        ("siga_intranasal_vaccine_induction", "Intranasal Mucosal Vaccine sIgA Induction", "slate_blue", "terracotta", {"stage": "luminal_siga"}),
        ("siga_iga_protease_bacterial_evade", "Bacterial IgA1 Protease Hinge Cleavage Evasion", "terracotta", "lab_graphite", {"stage": "luminal_siga"}),
        ("siga_pigr_nfkb_ifng_upregulation", "IFN-Gamma/TNF-Alpha Upregulation of pIgR", "dusty_plum", "sage_teal", {"stage": "binding"}),
        ("siga_j_chain_polymeric_docking", "J-Chain Disulfide Motif Docking to pIgR D1", "slate_blue", "muted_ochre", {"stage": "binding"}),
        ("siga_urogenital_mucosal_barrier", "Urogenital Mucosal sIgA Barrier Defense", "sage_teal", "dusty_plum", {"stage": "luminal_siga"}),
    ]))

    # 20. Complement Classical & Lectin Pathway Initiation (24)
    specs.extend(_pack("complement_classical_lectin", "proteins-molecules", ["complement", "classical-pathway", "lectin-pathway", "c1q"], ["GO:0006958", "GO:0001867"], [
        ("comp_c1q_hexamer_bouquet", "C1q Six-Headed Collagen-Like Bouquet", "slate_blue", "sage_teal", {"pathway": "classical"}),
        ("comp_c1qrs_igg_hexamer_bind", "C1qrs Complex Docking onto IgG Fc Hexamer", "slate_blue", "dusty_plum", {"pathway": "classical"}),
        ("comp_c1qrs_igm_staple_bind", "C1qrs Activation on Staple-Conformation IgM", "dusty_plum", "slate_blue", {"pathway": "classical"}),
        ("comp_c1r_autoactivation_protease", "C1r Serine Protease Autoactivation", "slate_blue", "terracotta", {"pathway": "classical"}),
        ("comp_c1s_c4_c2_cleavage", "C1s Protease Cleaving Complement C4 and C2", "terracotta", "slate_blue", {"pathway": "classical"}),
        ("comp_c1q_crp_pentraxin_bind", "C1q Binding C-Reactive Protein (CRP) Opsonin", "slate_blue", "muted_ochre", {"pathway": "classical"}),
        ("comp_c1q_apoptotic_clearance", "C1q Recognition of Apoptotic Cell Blebs", "lab_graphite", "slate_blue", {"pathway": "classical"}),
        ("comp_c1q_synaptic_pruning_cns", "C1q Tagging Weak CNS Synapses for Microglia", "dusty_plum", "sage_teal", {"pathway": "classical"}),
        ("comp_mbl_masp1_masp2_lectin", "Mannose-Binding Lectin (MBL)-MASP1/2 Complex", "sage_teal", "muted_ochre", {"pathway": "lectin"}),
        ("comp_ficolin1_m_ficolin_lectin", "M-Ficolin (Ficolin-1) GlcNAc Lectin Sensor", "sage_teal", "slate_blue", {"pathway": "lectin"}),
        ("comp_ficolin2_l_ficolin_lectin", "L-Ficolin (Ficolin-2) Pathogen Glycan Sensor", "sage_teal", "dusty_plum", {"pathway": "lectin"}),
        ("comp_ficolin3_h_ficolin_lectin", "H-Ficolin (Ficolin-3) Serum Lectin Initiator", "muted_ochre", "sage_teal", {"pathway": "lectin"}),
        ("comp_collectin_lk_cl_k1_l1", "Collectin-LK (CL-K1/CL-L1) Heterocomplex", "sage_teal", "terracotta", {"pathway": "lectin"}),
        ("comp_masp2_c4_c2_activation", "MASP-2 Cleavage Generating Lectin C4b2a", "terracotta", "sage_teal", {"pathway": "lectin"}),
        ("comp_c4b2a_c3_convertase", "Classical/Lectin C3 Convertase (C4b2a)", "slate_blue", "terracotta", {"pathway": "c4b2a"}),
        ("comp_c4b_thioester_covalent", "C4b Reactive Thioester Covalent Surface Tag", "slate_blue", "muted_ochre", {"pathway": "c4b2a"}),
        ("comp_c3_cleavage_c3a_c3b", "C3 Convertase Cleaving C3 into C3a + C3b", "sage_teal", "terracotta", {"pathway": "c4b2a"}),
        ("comp_c4b2a3b_c5_convertase", "Classical/Lectin C5 Convertase (C4b2a3b)", "dusty_plum", "terracotta", {"pathway": "c4b2a"}),
        ("comp_c1_inh_serpin_control", "C1-Esterase Inhibitor (SERPING1) Blockade", "lab_graphite", "terracotta", {"pathway": "classical"}),
        ("comp_cdc_ritux_target_lysis", "Complement-Dependent Cytotoxicity (CDC) Trigger", "slate_blue", "terracotta", {"pathway": "classical"}),
        ("comp_sutimlimab_c1s_blockade", "Anti-C1s Classical Pathway Selective Blockade", "sage_teal", "lab_graphite", {"pathway": "classical"}),
        ("comp_masp3_pro_factor_d_link", "MASP-3 Activation of Pro-Factor D Cross-Talk", "muted_ochre", "dusty_plum", {"pathway": "lectin"}),
        ("comp_c3b_opsonization_coat", "Dense C3b/iC3b Pathogen Surface Opsonization", "slate_blue", "sage_teal", {"pathway": "c4b2a"}),
        ("comp_c3d_cr2_bcell_adjuvant", "C3d-Antigen Covalent Tagging for B-Cell CR2", "dusty_plum", "muted_ochre", {"pathway": "c4b2a"}),
    ]))

    # 21. Alternative Pathway & C5b-9 Membrane Attack Complex (MAC) (24)
    specs.extend(_pack("complement_alternative_mac", "receptors-membranes", ["complement", "alternative-pathway", "mac", "c5b-9"], ["GO:0006957", "GO:0005579"], [
        ("comp_alt_c3_h2o_tickover", "Alternative Pathway C3(H2O) Spontaneous Tick-Over", "sage_teal", "slate_blue", {"mode": "alt_loop"}),
        ("comp_alt_c3bbb_convertase", "Alternative C3 Convertase (C3bBb) Assembly", "slate_blue", "muted_ochre", {"mode": "alt_loop"}),
        ("comp_alt_factor_d_cleavage", "Factor D Cleaving Factor B on C3b Scaffold", "muted_ochre", "terracotta", {"mode": "alt_loop"}),
        ("comp_alt_properdin_stabilizer", "Properdin (Factor P) Stabilized C3bBbP Loop", "sage_teal", "terracotta", {"mode": "alt_loop"}),
        ("comp_alt_amplification_feedback", "C3b Positive-Feedback Amplification Loop", "terracotta", "slate_blue", {"mode": "alt_loop"}),
        ("comp_alt_c3bbb3b_c5_convertase", "Alternative C5 Convertase (C3bBb3b)", "dusty_plum", "terracotta", {"mode": "alt_loop"}),
        ("comp_c5_cleavage_c5a_c5b", "C5 Convertase Cleaving C5 into C5a + C5b", "terracotta", "muted_ochre", {"mode": "alt_loop"}),
        ("comp_c5b_c6_c7_amphipathic", "C5b-6-7 Amphipathic Membrane-Insertion Complex", "slate_blue", "sage_teal", {"mode": "mac_pore"}),
        ("comp_c5b_c8_initial_pore", "C5b-8 Transmembrane Initiator Subcomplex", "slate_blue", "muted_ochre", {"mode": "mac_pore"}),
        ("comp_c5b9_mac_beta_barrel", "C5b-9 Membrane Attack Complex (MAC) Barrel Pore", "slate_blue", "terracotta", {"mode": "mac_pore"}),
        ("comp_mac_poly_c9_top_ring", "Top-Down Poly-C9 (16-Mer) MAC Lytic Ring", "slate_blue", "terracotta", {"mode": "mac_top"}),
        ("comp_mac_osmotic_cell_lysis", "MAC-Induced Ca2+/Water Influx & Osmotic Lysis", "terracotta", "slate_blue", {"mode": "mac_pore"}),
        ("comp_mac_gram_neg_bacteriolysis", "MAC Outer-Membrane Lysis of Gram-Negative Bacteria", "sage_teal", "terracotta", {"mode": "mac_pore"}),
        ("comp_mac_sublytic_signaling", "Sublytic MAC Calcium-Triggered NLRP3 Activation", "dusty_plum", "terracotta", {"mode": "mac_pore"}),
        ("comp_mac_c9_polymerization_arc", "Sequential C9 Monomer Polymerization Arc", "slate_blue", "dusty_plum", {"mode": "mac_top"}),
        ("comp_mac_split_asymmetric_ring", "Asymmetric Split-Washer C5b-8/C9 Pore Rim", "dusty_plum", "muted_ochre", {"mode": "mac_top"}),
        ("comp_pnh_intravascular_hemolysis", "PNH CD59-Deficient Erythrocyte MAC Hemolysis", "terracotta", "lab_graphite", {"mode": "mac_pore"}),
        ("comp_ahus_endothelial_mac", "Atypical HUS Unchecked Endothelial MAC Injury", "terracotta", "dusty_plum", {"mode": "mac_pore"}),
        ("comp_anti_c5_mac_inhibition", "Anti-C5 Monoclonal Blockade Preventing MAC", "sage_teal", "slate_blue", {"mode": "mac_top"}),
        ("comp_factor_b_inhibitor_block", "Small-Molecule Factor B Alternative-Loop Block", "sage_teal", "muted_ochre", {"mode": "alt_loop"}),
        ("comp_factor_d_inhibitor_block", "Oral Factor D Inhibitor Halting C3bBb", "slate_blue", "muted_ochre", {"mode": "alt_loop"}),
        ("comp_c3_compstatin_inhibition", "Cyclic-Peptide C3 Cleavage Inhibition", "dusty_plum", "sage_teal", {"mode": "alt_loop"}),
        ("comp_mac_endocytic_shedding", "Host Cell Ectocytic Shedding of MAC Pores", "lab_graphite", "sage_teal", {"mode": "mac_top"}),
        ("comp_c5b9_soluble_sc5b9_marker", "Soluble sC5b-9 Vitronectin-Bound Biomarker", "lab_graphite", "dusty_plum", {"mode": "mac_top"}),
    ]))

    # 22. Complement Regulators & Anaphylatoxin Signaling (22)
    specs.extend(_pack("complement_regulators", "receptors-membranes", ["complement-regulators", "anaphylatoxin", "c5ar1", "cd55", "cd59"], ["GO:0030449", "GO:0006956"], [
        ("comp_reg_factor_h_sialic_self", "Factor H Self-Surface Sialic Acid Recognition", "sage_teal", "slate_blue", {"mode": "decay_accel"}),
        ("comp_reg_factor_i_c3b_cleave", "Factor I Proteolytic Inactivation of C3b to iC3b", "slate_blue", "sage_teal", {"mode": "decay_accel"}),
        ("comp_reg_daf_cd55_decay_accel", "DAF (CD55) GPI-Anchored Convertase Decay Accelerator", "sage_teal", "muted_ochre", {"mode": "decay_accel"}),
        ("comp_reg_mcp_cd46_cofactor", "MCP (CD46) Membrane Cofactor for Factor I", "slate_blue", "dusty_plum", {"mode": "decay_accel"}),
        ("comp_reg_cd59_protectin_mac", "CD59 (Protectin) Blocking C9 Polymerization", "sage_teal", "terracotta", {"mode": "cd59_block"}),
        ("comp_reg_c4bp_classical_decay", "C4b-Binding Protein (C4BP) Classical Regulator", "dusty_plum", "slate_blue", {"mode": "decay_accel"}),
        ("comp_reg_cr1_cd35_immune_clear", "CR1 (CD35) Erythrocyte Immune-Complex Clearance", "muted_ochre", "slate_blue", {"mode": "decay_accel"}),
        ("comp_reg_cr3_cd11b_cd18_phago", "CR3 (Mac-1) iC3b-Mediated Phagocytosis", "sage_teal", "terracotta", {"mode": "decay_accel"}),
        ("comp_reg_cr4_cd11c_cd18_dc", "CR4 (CD11c/CD18) Complement Uptake on DC", "muted_ochre", "sage_teal", {"mode": "decay_accel"}),
        ("comp_reg_crig_kupffer_clear", "CRIg (VSIG4) Kupffer-Cell C3b/iC3b Clearance", "slate_blue", "muted_ochre", {"mode": "decay_accel"}),
        ("comp_reg_clusterin_vitronectin", "Clusterin & Vitronectin Fluid-Phase MAC Block", "lab_graphite", "sage_teal", {"mode": "cd59_block"}),
        ("comp_reg_tumor_cd55_cd59_evade", "Tumor Overexpression of CD55/CD59 CDC Evasion", "terracotta", "lab_graphite", {"mode": "cd59_block"}),
        ("comp_reg_pathogen_fh_hijack", "Pathogen Factor-H-Binding-Protein Immune Evasion", "terracotta", "muted_ochre", {"mode": "decay_accel"}),
        ("comp_reg_c5a_c5ar1_chemotaxis", "C5a Anaphylatoxin Signaling via C5aR1 (CD88) GPCR", "terracotta", "slate_blue", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_c3a_c3ar_mast_activ", "C3a Anaphylatoxin Signaling via C3aR GPCR", "muted_ochre", "terracotta", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_c5ar2_decoy_scavenger", "C5aR2 (C5L2) Non-Canonical Scavenger/Modulator", "lab_graphite", "dusty_plum", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_c5a_mdsc_tme_recruit", "C5a-C5aR1 Driven MDSC Recruitment into TME", "terracotta", "dusty_plum", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_c5ar1_antagonist_block", "C5aR1 Antagonist Blocking Myeloid Suppression", "sage_teal", "slate_blue", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_carboxypeptidase_n", "Carboxypeptidase-N Converting C5a to C5a-desArg", "muted_ochre", "lab_graphite", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_complosome_intracell", "Intracellular Complosome C3a-C3aR T-Cell Metabolic Axis", "dusty_plum", "sage_teal", {"mode": "c5a_chemotaxis"}),
        ("comp_reg_cfhr_deregulation", "CFHR1/CFHR3 Competitive Deregulation of Factor H", "terracotta", "muted_ochre", {"mode": "decay_accel"}),
        ("comp_reg_sialic_acid_glycocalyx", "Host Glycocalyx Polyanion Complement Shield", "sage_teal", "lab_graphite", {"mode": "cd59_block"}),
    ]))

    # 23. Inflammasome Oligomeric Wheel (NLRP3 / NLRC4 / AIM2 / Pyrin) (24)
    specs.extend(_pack("inflammasome_wheel", "proteins-molecules", ["inflammasome", "nlrp3", "aim2", "caspase-1", "innate-immunity"], ["GO:0061702", "GO:0072559"], [
        ("inflamm_nlrp3_canonical_wheel", "Canonical NLRP3-NEK7-ASC Inflammasome Wheel", "terracotta", "slate_blue", {"sensor": "nlrp3"}),
        ("inflamm_nlrp3_k_efflux_trigger", "K+ Efflux / Nigericin-Triggered NLRP3 Assembly", "terracotta", "muted_ochre", {"sensor": "nlrp3"}),
        ("inflamm_nlrp3_crystal_lysosome", "Urate/Cholesterol Crystal Lysosomal NLRP3 Activation", "muted_ochre", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_nlrp3_mtros_ox_mtdna", "Mitochondrial ROS / ox-mtDNA NLRP3 Activation", "dusty_plum", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_nlrp3_priming_nfkb_sig1", "NF-kB Priming (Signal 1) Upregulating NLRP3/pro-IL-1b", "slate_blue", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_nlrp3_inhibitor_block", "Small-Molecule NACHT-Domain NLRP3 Inhibition", "sage_teal", "lab_graphite", {"sensor": "nlrp3"}),
        ("inflamm_nlrc4_naip_flagellin", "NAIP5/6-NLRC4 Bacterial Flagellin Inflammasome", "slate_blue", "muted_ochre", {"sensor": "nlrp3"}),
        ("inflamm_nlrc4_naip1_t3ss_needle", "NAIP1/2-NLRC4 T3SS Needle/Rod Inflammasome", "sage_teal", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_nlrp1_functional_degrad", "NLRP1 Functional-Degradation Protease Sensor", "dusty_plum", "muted_ochre", {"sensor": "nlrp3"}),
        ("inflamm_nlrp6_gut_microbiota", "NLRP6 Intestinal Epithelial Mucus Inflammasome", "sage_teal", "slate_blue", {"sensor": "nlrp3"}),
        ("inflamm_pyrin_rhoa_inactivation", "Pyrin Inflammasome Sensing RhoA Toxin Inactivation", "dusty_plum", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_card8_dpp8_9_sensor", "CARD8 Protease/DPP8-9 Inflammasome Sensor", "muted_ochre", "dusty_plum", {"sensor": "nlrp3"}),
        ("inflamm_aim2_cytosolic_dsdna", "AIM2 HIN-200 Cytosolic dsDNA Inflammasome", "slate_blue", "terracotta", {"sensor": "aim2_dna"}),
        ("inflamm_aim2_bacterial_dna_burst", "AIM2 Sensing Intracellular Bacterial DNA", "sage_teal", "terracotta", {"sensor": "aim2_dna"}),
        ("inflamm_aim2_radiation_micronuc", "AIM2 Sensing Radiation-Induced Micronuclear DNA", "dusty_plum", "terracotta", {"sensor": "aim2_dna"}),
        ("inflamm_ifi16_nuclear_dna_sensor", "IFI16 Nuclear Herpesvirus dsDNA Inflammasome", "slate_blue", "dusty_plum", {"sensor": "aim2_dna"}),
        ("inflamm_asc_pycard_speck_hub", "Perinuclear ASC (PYCARD) Prion-Like Speck Hub", "terracotta", "sage_teal", {"sensor": "nlrp3"}),
        ("inflamm_procaspase1_proximity", "Pro-Caspase-1 Proximity-Induced Auto-Cleavage", "terracotta", "muted_ochre", {"sensor": "nlrp3"}),
        ("inflamm_noncanonical_casp4_5_11", "Non-Canonical Caspase-4/5/11 Cytosolic LPS Sensor", "dusty_plum", "slate_blue", {"sensor": "nlrp3"}),
        ("inflamm_panoptosome_zbp1_aim2", "AIM2-Pyrin-ZBP1 PANoptosome Multi-Death Complex", "terracotta", "dusty_plum", {"sensor": "aim2_dna"}),
        ("inflamm_nek7_mitotic_licensing", "NEK7 Kinase Structural Bridging of NLRP3 Ring", "muted_ochre", "slate_blue", {"sensor": "nlrp3"}),
        ("inflamm_il1b_il18_maturation", "Caspase-1 Maturation of Pro-IL-1b and Pro-IL-18", "terracotta", "sage_teal", {"sensor": "nlrp3"}),
        ("inflamm_extraceullar_asc_speck", "Released Extracellular ASC Speck Propagating Inflammation", "dusty_plum", "terracotta", {"sensor": "nlrp3"}),
        ("inflamm_caps_gain_of_function", "Cryopyrinopathy (CAPS) Constitutive NLRP3 Wheel", "terracotta", "lab_graphite", {"sensor": "nlrp3"}),
    ]))

    # 24. Pyroptosis & Gasdermin D/E (GSDMD) Lytic Pores (22)
    specs.extend(_pack("pyroptosis_gsdmd", "receptors-membranes", ["pyroptosis", "gasdermin", "gsdmd", "il-1beta", "cell-death"], ["GO:0070269", "GO:0006954"], [
        ("pyro_gsdmd_n_beta_barrel_pore", "Gasdermin D (GSDMD-N) 33-Mer Lytic Membrane Pore", "terracotta", "muted_ochre", {"view": "pore"}),
        ("pyro_il1b_il18_pore_efflux", "Mature IL-1beta & IL-18 Release via GSDMD Pore", "terracotta", "slate_blue", {"view": "pore"}),
        ("pyro_gsdmd_casp1_cleavage", "Caspase-1 Cleavage Liberating Autoinhibited GSDMD-N", "slate_blue", "terracotta", {"view": "pore"}),
        ("pyro_gsdmd_casp11_lps_pore", "Caspase-4/11 Non-Canonical GSDMD Pore Assembly", "dusty_plum", "terracotta", {"view": "pore"}),
        ("pyro_gsdme_casp3_tumor_pyro", "Caspase-3 / Granzyme-B Cleaved GSDME Tumor Pyroptosis", "sage_teal", "terracotta", {"view": "pore"}),
        ("pyro_gsdmb_granzyme_a_lysis", "NK/CTL Granzyme-A Cleaved GSDMB Pyroptosis", "slate_blue", "sage_teal", {"view": "pore"}),
        ("pyro_gsdma_streptococcal_pore", "Streptococcal SpeB-Activated GSDMA Skin Pyroptosis", "muted_ochre", "terracotta", {"view": "pore"}),
        ("pyro_gsdmc_pdl1_casp8_switch", "TNF-Caspase-8-GSDMC Apoptosis-to-Pyroptosis Switch", "dusty_plum", "muted_ochre", {"view": "pore"}),
        ("pyro_ninj1_membrane_rupture", "NINJ1 Oligomeric Plasma Membrane Rupture & DAMP Burst", "terracotta", "lab_graphite", {"view": "ballooning_cell"}),
        ("pyro_ballooning_osmotic_lysis", "Pyroptotic Cell Swelling, Blebbing & Lytic Burst", "terracotta", "muted_ochre", {"view": "ballooning_cell"}),
        ("pyro_hmgb1_ldh_damp_release", "HMGB1, ATP & LDH DAMP Release During Pyroptosis", "muted_ochre", "terracotta", {"view": "ballooning_cell"}),
        ("pyro_hyperactive_living_dc", "Hyperactive Living DC Secreting IL-1b Without Lysis", "sage_teal", "muted_ochre", {"view": "pore"}),
        ("pyro_escrt_iii_pore_repair", "ESCRT-III Membrane Repair Shedding GSDMD Pores", "sage_teal", "slate_blue", {"view": "pore"}),
        ("pyro_ragulator_gsdmd_oligomer", "Ragulator-Rag ROS-Dependent GSDMD Oligomerization", "dusty_plum", "slate_blue", {"view": "pore"}),
        ("pyro_cardiolipin_bacterial_pore", "GSDMD-N Direct Cardiolipin Lysis of Intracellular Bacteria", "sage_teal", "terracotta", {"view": "pore"}),
        ("pyro_mito_gsdmd_mtdna_leak", "Mitochondrial GSDMD Pore Releasing mtDNA", "dusty_plum", "terracotta", {"view": "pore"}),
        ("pyro_pit_pore_induced_trap", "Pore-Induced Intracellular Trap (PIT) Phagocytosis", "muted_ochre", "sage_teal", {"view": "ballooning_cell"}),
        ("pyro_car_t_gsdme_crs_trigger", "CAR-T Target GSDME Pyroptosis Triggering CRS", "slate_blue", "terracotta", {"view": "ballooning_cell"}),
        ("pyro_disulfiram_cys191_block", "Cys191 Covalent Blockade of GSDMD Pore Formation", "sage_teal", "lab_graphite", {"view": "pore"}),
        ("pyro_necrosis_mlkl_necroptosis", "RIPK3-MLKL Necroptotic Pore Lysis Comparison", "lab_graphite", "terracotta", {"view": "ballooning_cell"}),
        ("pyro_tumor_immunogenic_pyro", "Immunogenic Tumor Pyroptosis Recruiting CD8+ T Cells", "sage_teal", "terracotta", {"view": "ballooning_cell"}),
        ("pyro_sepsis_endothelial_pyro", "Sepsis Endothelial Pyroptosis & Microvascular Injury", "terracotta", "dusty_plum", {"view": "ballooning_cell"}),
    ]))

    # 25. NETosis (Neutrophil Extracellular Traps) (20)
    specs.extend(_pack("netosis_trap", "cells-immune", ["netosis", "neutrophil", "chromatin-trap", "innate-immunity"], ["GO:0090729", "CL:0000775"], [
        ("net_suicidal_lytic_netosis", "Suicidal Lytic NETosis Chromatin Web Extrusion", "slate_blue", "terracotta", {"mode": "suicidal"}),
        ("net_vital_non_lytic_netosis", "Vital Non-Lytic Vesicular NET Release", "sage_teal", "slate_blue", {"mode": "vital"}),
        ("net_pad4_histone_citrullination", "PAD4-Mediated Histone H3 Citrullination Decondensation", "dusty_plum", "slate_blue", {"mode": "suicidal"}),
        ("net_mpo_neutrophil_elastase", "MPO & Neutrophil Elastase Decorated NET Fibers", "terracotta", "muted_ochre", {"mode": "suicidal"}),
        ("net_nox2_ros_dependent_burst", "NADPH Oxidase (NOX2) ROS-Driven NETosis", "muted_ochre", "terracotta", {"mode": "suicidal"}),
        ("net_bacterial_pathogen_snare", "NET Chromatin Mesh Snaring & Killing Bacteria", "sage_teal", "terracotta", {"mode": "suicidal"}),
        ("net_fungal_hyphae_entrapment", "Large Fungal Hyphae Entrapment by NETs", "dusty_plum", "sage_teal", {"mode": "suicidal"}),
        ("net_immunothrombosis_platelet", "NET-Platelet-Fibrin Immunothrombosis Scaffold", "terracotta", "muted_ochre", {"mode": "thrombosis_net"}),
        ("net_tumor_shield_from_ctl_nk", "Tumor-Shielding NET Web Blocking CTL & NK Access", "terracotta", "slate_blue", {"mode": "thrombosis_net"}),
        ("net_awakening_dormant_metastasis", "NET Proteases Awakening Dormant Metastatic Cells", "dusty_plum", "terracotta", {"mode": "thrombosis_net"}),
        ("net_ctc_capture_liver_sinusoid", "NET-Mediated Capture of Circulating Tumor Cells", "muted_ochre", "terracotta", {"mode": "thrombosis_net"}),
        ("net_ccdc25_dna_chemotaxis", "Tumor CCDC25 Receptor Sensing Extracellular NET-DNA", "slate_blue", "dusty_plum", {"mode": "thrombosis_net"}),
        ("net_sle_autoantigen_anti_dsdna", "SLE Defective NET Clearance Driving Anti-dsDNA", "dusty_plum", "terracotta", {"mode": "suicidal"}),
        ("net_ra_acpa_citrullinated_auto", "Rheumatoid Arthritis Citrullinated NET Autoantigens", "terracotta", "lab_graphite", {"mode": "suicidal"}),
        ("net_anca_vasculitis_mpo_pr3", "ANCA Vasculitis MPO/PR3-Triggered NET Injury", "terracotta", "slate_blue", {"mode": "thrombosis_net"}),
        ("net_dnase1_clearance_digestion", "DNase-I / DNase1L3 Enzymatic NET Digestion", "sage_teal", "slate_blue", {"mode": "vital"}),
        ("net_mitochondrial_dna_eet_net", "Mitochondrial-DNA Vital NET / Eosinophil EET", "sage_teal", "muted_ochre", {"mode": "vital"}),
        ("net_met_macrophage_ext_trap", "Macrophage Extracellular Trap (MET) Release", "muted_ochre", "sage_teal", {"mode": "vital"}),
        ("net_gsdmd_nuclear_pore_rupture", "GSDMD-Assisted Nuclear Envelope Rupture in NETosis", "terracotta", "dusty_plum", {"mode": "suicidal"}),
        ("net_ards_alveolar_microthrombi", "Severe Pneumonia/ARDS Alveolar NET Microthrombi", "lab_graphite", "terracotta", {"mode": "thrombosis_net"}),
    ]))

    # 26. Neoantigen & Infectious mRNA-LNP Vaccines (26)
    specs.extend(_pack("mrna_lnp_vaccine", "dna-rna-crispr", ["mrna-vaccine", "lnp", "neoantigen-vaccine", "nanoparticle"], ["NCIT:C176734", "GO:0002376"], [
        ("vax_mrna_lnp_canonical", "Canonical Nucleoside-Modified mRNA-LNP Vaccine", "slate_blue", "sage_teal", {"mode": "lnp"}),
        ("vax_mrna_neoantigen_personalized", "Personalized Multi-Neoantigen Cancer mRNA-LNP", "slate_blue", "terracotta", {"mode": "lnp"}),
        ("vax_mrna_kras_shared_onco", "Shared-Oncogene Mutant KRAS mRNA-LNP Vaccine", "dusty_plum", "terracotta", {"mode": "lnp"}),
        ("vax_mrna_n1_methylpseudouridine", "N1-Methylpseudouridine Stealth-Modified mRNA-LNP", "sage_teal", "slate_blue", {"mode": "lnp"}),
        ("vax_mrna_ionizable_lipid_core", "pH-Responsive Ionizable Lipid Nanoparticle Core", "muted_ochre", "slate_blue", {"mode": "lnp"}),
        ("vax_mrna_peg_lipid_corona", "PEG-Lipid Stealth Corona LNP Formulation", "slate_blue", "muted_ochre", {"mode": "lnp"}),
        ("vax_mrna_endosomal_escape", "Acidic Endosomal Protonation & mRNA Cytosolic Escape", "slate_blue", "terracotta", {"mode": "endosomal_escape"}),
        ("vax_mrna_ribosomal_translation", "Cytosolic mRNA Translation & Antigen Folding", "sage_teal", "muted_ochre", {"mode": "endosomal_escape"}),
        ("vax_mrna_self_amplifying_sa", "Self-Amplifying Replicon (saRNA) LNP Vaccine", "dusty_plum", "sage_teal", {"mode": "self_amplifying"}),
        ("vax_mrna_trans_amplifying_ta", "Trans-Amplifying Two-RNA (taRNA) LNP Vaccine", "dusty_plum", "muted_ochre", {"mode": "self_amplifying"}),
        ("vax_mrna_circular_circrna_lnp", "Circular RNA (circRNA) IRES-Driven LNP Vaccine", "sage_teal", "terracotta", {"mode": "circ_rna"}),
        ("vax_mrna_sort_spleen_targeted", "Spleen-SORT Selective Organ-Targeting mRNA-LNP", "slate_blue", "dusty_plum", {"mode": "lnp"}),
        ("vax_mrna_lung_sort_mucosal", "Lung-SORT Inhaled Mucosal mRNA-LNP Vaccine", "sage_teal", "muted_ochre", {"mode": "lnp"}),
        ("vax_mrna_dc_targeted_mannose", "Mannose/DEC-205 Dendritic-Cell-Targeted LNP", "muted_ochre", "sage_teal", {"mode": "lnp"}),
        ("vax_mrna_in_vivo_car_t_lnp", "CD5/CD8-Targeted In-Vivo CAR-T mRNA-LNP", "slate_blue", "terracotta", {"mode": "lnp"}),
        ("vax_mrna_multivalent_influenza", "Multivalent 20-HA Universal Influenza mRNA-LNP", "sage_teal", "terracotta", {"mode": "lnp"}),
        ("vax_mrna_prefusion_stabilized", "Prefusion-Stabilized Viral Glycoprotein mRNA-LNP", "slate_blue", "sage_teal", {"mode": "lnp"}),
        ("vax_mrna_tolerogenic_autoimmune", "Non-Inflammatory Tolerogenic Autoimmune mRNA-LNP", "sage_teal", "lab_graphite", {"mode": "circ_rna"}),
        ("vax_mrna_il12_intratumoral_lnp", "Intratumoral IL-12/OX40L Cytokine-Encoding mRNA-LNP", "terracotta", "sage_teal", {"mode": "endosomal_escape"}),
        ("vax_mrna_bispecific_encoding", "In-Vivo Bispecific-Antibody-Encoding mRNA-LNP", "dusty_plum", "slate_blue", {"mode": "endosomal_escape"}),
        ("vax_mrna_poly_a_5cap_stability", "CleanCap 5' Cap-1 & Poly(A) Tail mRNA Architecture", "slate_blue", "muted_ochre", {"mode": "self_amplifying"}),
        ("vax_mrna_tlr7_8_adjuvant_balance", "Balanced Innate TLR7/8 Sensing & Type-I IFN", "muted_ochre", "terracotta", {"mode": "endosomal_escape"}),
        ("vax_mrna_lyophilized_thermostab", "Thermostable Lyophilized mRNA-LNP Formulation", "lab_graphite", "slate_blue", {"mode": "lnp"}),
        ("vax_mrna_lipoplex_iv_cancer", "Anionic RNA-Lipoplex (RNA-LPX) Splenic DC Vaccine", "dusty_plum", "terracotta", {"mode": "lnp"}),
        ("vax_mrna_circ_neoantigen_array", "Concatemerized Circular Neoepitope String RNA", "terracotta", "sage_teal", {"mode": "circ_rna"}),
        ("vax_mrna_cytosolic_mda5_sensing", "saRNA dsRNA Intermediate MDA5 Adjuvant Sensing", "dusty_plum", "terracotta", {"mode": "endosomal_escape"}),
    ]))

    # 27. Viral-Vector & Oncolytic Virus Vaccines (24)
    specs.extend(_pack("viral_vector_vaccine", "viruses-microbes", ["viral-vector", "adenovirus", "aav", "oncolytic-virus", "vaccine"], ["NCIT:C28044", "GO:0019028"], [
        ("vvec_adenovirus_chadox_capsid", "Replication-Deficient Adenovirus Vector Vaccine", "slate_blue", "terracotta", {"vec": "adeno"}),
        ("vvec_ad26_serotype_vector", "Low-Seroprevalence Adenovirus-26 Vector", "slate_blue", "sage_teal", {"vec": "adeno"}),
        ("vvec_ad5_mucosal_intranasal", "Intranasal Mucosal Adenovirus Vector Vaccine", "sage_teal", "slate_blue", {"vec": "adeno"}),
        ("vvec_gorilla_chimp_simian_ad", "Simian Adenovirus Prime-Boost Cancer Vector", "dusty_plum", "sage_teal", {"vec": "adeno"}),
        ("vvec_aav_serotype_vectored_ab", "AAV Vectored Immunoprophylaxis Antibody Delivery", "sage_teal", "muted_ochre", {"vec": "aav"}),
        ("vvec_aav_capsid_directed_evol", "Tissue-Tropic Engineered AAV Capsid Vector", "slate_blue", "muted_ochre", {"vec": "aav"}),
        ("vvec_lentivirus_car_t_delivery", "VSV-G Pseudotyped Lentiviral CAR-T Vector", "dusty_plum", "terracotta", {"vec": "lentivirus"}),
        ("vvec_retrovirus_gamma_tcr", "Gamma-Retroviral Engineered TCR Vector", "dusty_plum", "slate_blue", {"vec": "lentivirus"}),
        ("vvec_integrase_deficient_idlv", "Integrase-Deficient Lentiviral Vaccine Vector", "sage_teal", "dusty_plum", {"vec": "lentivirus"}),
        ("vvec_mva_poxvirus_boost", "Modified Vaccinia Ankara (MVA) Boost Vector", "muted_ochre", "terracotta", {"vec": "aav"}),
        ("vvec_vsv_glycoprotein_pseudotype", "Recombinant VSV Glycoprotein-Swapped Vector", "terracotta", "sage_teal", {"vec": "lentivirus"}),
        ("vvec_measles_attenuated_vector", "Live-Attenuated Paramyxovirus Vaccine Vector", "sage_teal", "terracotta", {"vec": "lentivirus"}),
        ("vvec_cmv_effector_memory_tcell", "Cytomegalovirus (CMV) Persistent T-Cell Vector", "dusty_plum", "muted_ochre", {"vec": "adeno"}),
        ("vvec_oncolytic_hsv_gmcsf", "GM-CSF Armed Oncolytic Herpesvirus Tumor Lysis", "terracotta", "sage_teal", {"vec": "oncolytic_lysis"}),
        ("vvec_oncolytic_adenovirus_lysis", "Conditionally Replicating Oncolytic Adenovirus", "slate_blue", "terracotta", {"vec": "oncolytic_lysis"}),
        ("vvec_oncolytic_vaccinia_tme", "Oncolytic Vaccinia Remodeling Cold TME", "muted_ochre", "terracotta", {"vec": "oncolytic_lysis"}),
        ("vvec_oncolytic_reovirus_ras", "RAS-Selective Oncolytic Reovirus Tumor Lysis", "dusty_plum", "terracotta", {"vec": "oncolytic_lysis"}),
        ("vvec_oncolytic_bite_armed", "Bispecific-Engager-Armed Oncolytic Virus", "slate_blue", "sage_teal", {"vec": "oncolytic_lysis"}),
        ("vvec_oncolytic_il12_cd40l_armed", "IL-12/CD40L-Armed Oncolytic Virotherapy", "sage_teal", "terracotta", {"vec": "oncolytic_lysis"}),
        ("vvec_heterologous_prime_boost", "Heterologous Viral-Vector Prime + mRNA Boost", "slate_blue", "muted_ochre", {"vec": "adeno"}),
        ("vvec_anti_vector_nab_evasion", "Hexon-Chimeric Anti-Vector Antibody Evasion", "lab_graphite", "slate_blue", {"vec": "adeno"}),
        ("vvec_baculovirus_insect_display", "Recombinant Baculovirus Antigen Expression Vector", "sage_teal", "lab_graphite", {"vec": "aav"}),
        ("vvec_parvovirus_oncolytic_h1", "Protoparvovirus Oncolytic Immunogenic Lysis", "terracotta", "muted_ochre", {"vec": "oncolytic_lysis"}),
        ("vvec_sendai_mucosal_respiratory", "Sendai Virus Intranasal Respiratory Vector", "sage_teal", "dusty_plum", {"vec": "lentivirus"}),
    ]))

    # 28. Subunit, VLP, Ferritin Nanoparticle & DNA Plasmid Vaccines (24)
    specs.extend(_pack("subunit_vlp_vaccine", "viruses-microbes", ["vlp", "nanoparticle-vaccine", "subunit-vaccine", "dna-vaccine"], ["NCIT:C1663", "GO:0002376"], [
        ("subvax_vlp_hpv_l1_capsid", "Virus-Like Particle (VLP) Repetitive Capsid Array", "slate_blue", "terracotta", {"fmt": "vlp"}),
        ("subvax_vlp_hbv_surface_antigen", "Lipoprotein Enveloped Surface-Antigen VLP", "sage_teal", "muted_ochre", {"fmt": "vlp"}),
        ("subvax_vlp_enveloped_gag_spike", "Enveloped Gag-Core Viral-Spike VLP Vaccine", "dusty_plum", "terracotta", {"fmt": "vlp"}),
        ("subvax_ferritin_24mer_np", "Self-Assembling Ferritin 24-Mer Antigen Nanoparticle", "slate_blue", "sage_teal", {"fmt": "nanoparticle"}),
        ("subvax_i53_50_icosahedral_np", "De-Novo Two-Component Icosahedral 60-Mer NP", "dusty_plum", "sage_teal", {"fmt": "nanoparticle"}),
        ("subvax_mosaic_rbd_pan_sarbeco", "Mosaic-8 Heterotypic Pan-Coronavirus Nanoparticle", "slate_blue", "terracotta", {"fmt": "nanoparticle"}),
        ("subvax_spytag_spycatcher_plug", "Isopeptide-Bonded Plug-and-Display Antigen NP", "sage_teal", "muted_ochre", {"fmt": "nanoparticle"}),
        ("subvax_lumazine_synthase_60mer", "Lumazine Synthase 60-Mer Germline-Targeting NP", "muted_ochre", "slate_blue", {"fmt": "nanoparticle"}),
        ("subvax_germline_targeting_eod", "Germline-Targeting bNAb-Priming Immunogen NP", "dusty_plum", "terracotta", {"fmt": "nanoparticle"}),
        ("subvax_recombinant_protein_trim", "Stabilized Trimeric Recombinant Subunit Antigen", "slate_blue", "muted_ochre", {"fmt": "vlp"}),
        ("subvax_glycoconjugate_crm197", "Polysaccharide-Carrier Protein Glycoconjugate Vaccine", "sage_teal", "terracotta", {"fmt": "conjugate"}),
        ("subvax_multivalent_pneumo_conj", "Multivalent Capsular-Glycan Conjugate Vaccine", "muted_ochre", "slate_blue", {"fmt": "conjugate"}),
        ("subvax_toxoid_inactivated_sub", "Chemically/Genetically Detoxified Toxoid Vaccine", "lab_graphite", "muted_ochre", {"fmt": "conjugate"}),
        ("subvax_synthetic_long_peptide", "Synthetic Long Peptide (SLP) Neoantigen Vaccine", "terracotta", "sage_teal", {"fmt": "conjugate"}),
        ("subvax_albumin_hitchhiking_amph", "Amphiphile Albumin-Hitchhiking Lymph-Node Vaccine", "slate_blue", "sage_teal", {"fmt": "conjugate"}),
        ("subvax_saponin_matrix_adjuvant", "Saponin-Phospholipid Cage Adjuvant Nanoparticle", "muted_ochre", "terracotta", {"fmt": "nanoparticle"}),
        ("subvax_tlr4_mpl_liposome_adj", "Monophosphoryl-Lipid-A (MPL) Liposomal Adjuvant", "terracotta", "dusty_plum", {"fmt": "vlp"}),
        ("subvax_cpg_odn_tlr9_adjuvant", "CpG Oligodeoxynucleotide TLR9 Adjuvant Complex", "slate_blue", "dusty_plum", {"fmt": "dna_plasmid"}),
        ("subvax_alum_depot_nlrp3_adj", "Aluminum-Salt Depot & NLRP3 Inflammasome Adjuvant", "lab_graphite", "muted_ochre", {"fmt": "conjugate"}),
        ("subvax_dna_plasmid_electropor", "Electroporated Double-Stranded DNA Plasmid Vaccine", "slate_blue", "sage_teal", {"fmt": "dna_plasmid"}),
        ("subvax_minicircle_dna_vaccine", "Backbone-Free Minicircle DNA Antigen Vaccine", "sage_teal", "dusty_plum", {"fmt": "dna_plasmid"}),
        ("subvax_doggybone_linear_dna", "Closed-Linear Enzymatic DNA Vaccine Construct", "dusty_plum", "slate_blue", {"fmt": "dna_plasmid"}),
        ("subvax_bacterial_omv_vaccine", "Outer Membrane Vesicle (OMV) Bacterial Vaccine", "sage_teal", "terracotta", {"fmt": "vlp"}),
        ("subvax_microneedle_dermal_patch", "Dermal Langerhans-Targeting VLP Nanoparticle", "muted_ochre", "sage_teal", {"fmt": "vlp"}),
    ]))

    # 29. Dendritic Cell Cross-Presentation & Priming (26)
    specs.extend(_pack("dc_cross_presentation", "cells-immune", ["dendritic-cell", "cross-presentation", "cdc1", "t-cell-priming"], ["CL:0000451", "GO:0002479"], [
        ("dc_cdc1_clec9a_xcr1_crosspres", "cDC1 (XCR1+/CLEC9A+) Tumor Cross-Presentation", "sage_teal", "slate_blue", {"mode": "cross_present"}),
        ("dc_phagosome_to_cytosol_path", "Phagosome-to-Cytosol Proteasome Cross-Presentation", "slate_blue", "terracotta", {"mode": "cross_present"}),
        ("dc_vacuolar_cathepsin_s_path", "Endolysosomal Vacuolar Cross-Presentation", "dusty_plum", "sage_teal", {"mode": "cross_present"}),
        ("dc_sec61_er_retrotranslocation", "Sec61/p97 Antigen Export to Cytosolic Proteasome", "slate_blue", "muted_ochre", {"mode": "cross_present"}),
        ("dc_tap1_tap2_erap1_loading", "TAP1/TAP2 Transport & ERAP1 Peptide Trimming", "sage_teal", "muted_ochre", {"mode": "cross_present"}),
        ("dc_nox2_alkalinization_phago", "NOX2 Phagosomal Alkalinization Preserving Epitopes", "muted_ochre", "sage_teal", {"mode": "cross_present"}),
        ("dc_cross_dressing_pmhc_transfer", "MHC-I Cross-Dressing via Tumor Vesicle Transfer", "dusty_plum", "terracotta", {"mode": "cross_present"}),
        ("dc_cdc1_naive_cd8_priming", "cDC1 Priming Naive CD8+ T Cell (Signals 1-2-3)", "sage_teal", "slate_blue", {"mode": "cdc1_priming"}),
        ("dc_cd4_licensing_cd40_help", "CD4+ Th1 Licensing of cDC1 via CD40L-CD40", "slate_blue", "terracotta", {"mode": "cdc1_priming"}),
        ("dc_il12_signal3_ctl_program", "cDC1 IL-12 Signal-3 Cytotoxic T-Cell Programming", "sage_teal", "muted_ochre", {"mode": "cdc1_priming"}),
        ("dc_cdc2_cd4_th_polarization", "cDC2 (CD1c+/SIRPa+) CD4+ Helper T-Cell Priming", "muted_ochre", "slate_blue", {"mode": "cdc1_priming"}),
        ("dc_pdc_type1_ifn_factory", "Plasmacytoid DC (pDC) Massive Type-I IFN Burst", "dusty_plum", "slate_blue", {"mode": "cross_present"}),
        ("dc_langerhans_epidermal_dc", "Epidermal Langerhans Cell (CD207+/Birbeck) Sensing", "muted_ochre", "sage_teal", {"mode": "cross_present"}),
        ("dc_mregdc_lamp3_regulatory", "mregDC (LAMP3+/PD-L1+) Immunoregulatory Program", "terracotta", "dusty_plum", {"mode": "cdc1_priming"}),
        ("dc_ccr7_lymph_node_migration", "Mature CCR7+ DC Migration to Regional Lymph Node", "sage_teal", "slate_blue", {"mode": "cross_present"}),
        ("dc_flt3l_cdc1_expansion_axis", "FLT3L-Driven cDC1 Differentiation & Expansion", "slate_blue", "sage_teal", {"mode": "cross_present"}),
        ("dc_nk_xcl1_ccl5_cdc1_recruit", "NK-Derived XCL1/CCL5 Recruiting cDC1 into Tumor", "sage_teal", "terracotta", {"mode": "cdc1_priming"}),
        ("dc_tolerogenic_il10_idole", "Tolerogenic Immature DC Inducing Anergy/Treg", "lab_graphite", "sage_teal", {"mode": "cdc1_priming"}),
        ("dc_autologous_peptide_vaccine", "Ex-Vivo Antigen-Pulsed Autologous DC Vaccine", "slate_blue", "terracotta", {"mode": "cdc1_priming"}),
        ("dc_in_situ_vaccine_flt3l_polyic", "In-Situ Vaccination (FLT3L + Radiotherapy + TLR3)", "terracotta", "sage_teal", {"mode": "cdc1_priming"}),
        ("dc_clec9a_f_actin_dead_cell", "CLEC9A (DNGR-1) Sensing Necrotic F-Actin Debris", "sage_teal", "terracotta", {"mode": "cross_present"}),
        ("dc_pge2_tumor_cdc1_exclusion", "Tumor COX2/PGE2 Suppression of cDC1 Recruitment", "terracotta", "lab_graphite", {"mode": "cdc1_priming"}),
        ("dc_immunoproteasome_lmp2_lmp7", "IFN-Gamma Induced Immunoproteasome Epitope Shift", "dusty_plum", "slate_blue", {"mode": "cross_present"}),
        ("dc_monocyte_derived_modc", "Inflammatory Monocyte-Derived DC (moDC)", "muted_ochre", "dusty_plum", {"mode": "cross_present"}),
        ("dc_follicular_fdc_bcell_hand", "Follicular Dendritic Cell Native Antigen Presentation", "muted_ochre", "slate_blue", {"mode": "cdc1_priming"}),
        ("dc_wdfy4_cross_present_vesicle", "WDFY4-Dependent cDC1 Cross-Presentation Machinery", "slate_blue", "sage_teal", {"mode": "cross_present"}),
    ]))

    # 30. Cytokine Release Syndrome (CRS) & Amplification Cascades (24)
    specs.extend(_pack("cytokine_storm_crs", "signaling-arrows", ["cytokine-storm", "crs", "icans", "il-6", "immunotoxicity"], ["NCIT:C143393", "GO:0001819"], [
        ("crs_car_t_macrophage_loop", "CAR-T / Macrophage CRS Positive-Feedback Loop", "slate_blue", "terracotta", {"mode": "feedback"}),
        ("crs_il6_trans_signaling_burst", "Soluble IL-6R / gp130 Trans-Signaling Storm", "terracotta", "muted_ochre", {"mode": "feedback"}),
        ("crs_il1b_monocyte_upstream", "Monocyte IL-1beta Upstream CRS/ICANS Trigger", "terracotta", "dusty_plum", {"mode": "feedback"}),
        ("crs_ifng_tnfa_macrophage_act", "T-Cell IFN-Gamma/TNF-Alpha Macrophage Hyperactivation", "slate_blue", "muted_ochre", {"mode": "feedback"}),
        ("crs_gmcsf_myeloid_amplification", "CAR-T GM-CSF Driving Myeloid CRS Amplification", "dusty_plum", "terracotta", {"mode": "feedback"}),
        ("crs_endothelial_capillary_leak", "Endothelial Activation & Capillary Leak Syndrome", "terracotta", "slate_blue", {"mode": "vascular_leak"}),
        ("crs_icans_bbb_disruption", "ICANS Blood-Brain Barrier Pericyte & Astrocyte Leak", "dusty_plum", "terracotta", {"mode": "vascular_leak"}),
        ("crs_ang2_vwf_endothelial_injury", "Angiopoietin-2 / vWF Endothelial Hyperactivation", "terracotta", "muted_ochre", {"mode": "vascular_leak"}),
        ("crs_anti_il6r_blockade_rescue", "Anti-IL-6R Blockade Halting CRS Cascade", "sage_teal", "terracotta", {"mode": "il6r_block"}),
        ("crs_il1ra_anakinra_icans_block", "IL-1 Receptor Antagonist Blocking CRS & ICANS", "sage_teal", "dusty_plum", {"mode": "il6r_block"}),
        ("crs_anti_ifng_hlh_rescue", "IFN-Gamma Neutralization in Refractory CRS/HLH", "slate_blue", "sage_teal", {"mode": "il6r_block"}),
        ("crs_jak1_2_inhibitor_dampening", "JAK1/2 Kinase Inhibition Blunting Cytokine Storm", "sage_teal", "muted_ochre", {"mode": "il6r_block"}),
        ("crs_dasatinib_car_t_pause", "Transient Kinase-Inhibitor CAR-T CRS Pause Switch", "slate_blue", "lab_graphite", {"mode": "il6r_block"}),
        ("crs_corticosteroid_broad_supp", "Corticosteroid Broad NF-kB Cytokine Suppression", "lab_graphite", "sage_teal", {"mode": "il6r_block"}),
        ("crs_hlh_mas_hemophagocytosis", "Secondary HLH / Macrophage Activation Syndrome", "terracotta", "dusty_plum", {"mode": "feedback"}),
        ("crs_bispecific_step_up_dosing", "Bispecific T-Cell Engager Step-Up CRS Mitigation", "slate_blue", "sage_teal", {"mode": "il6r_block"}),
        ("crs_sepsis_hyperinflammatory", "Sepsis Endotoxin-Triggered Cytokine Storm", "terracotta", "lab_graphite", {"mode": "feedback"}),
        ("crs_viral_ards_alveolar_storm", "Viral Pneumonia Alveolar-Capillary Cytokine Storm", "terracotta", "slate_blue", {"mode": "vascular_leak"}),
        ("crs_dic_coagulopathy_cascade", "CRS-Induced Disseminated Intravascular Coagulation", "terracotta", "muted_ochre", {"mode": "vascular_leak"}),
        ("crs_ferritin_crp_biomarker_peak", "Hyperferritinemia & CRP Acute-Phase Surge", "muted_ochre", "terracotta", {"mode": "feedback"}),
        ("crs_nitric_oxide_vasoplegia", "iNOS-Driven Vasoplegia & Refractory Shock", "dusty_plum", "terracotta", {"mode": "vascular_leak"}),
        ("crs_cd40l_monocyte_crosstalk", "CAR-T CD40L-Monocyte CD40 CRS Amplification", "slate_blue", "terracotta", {"mode": "feedback"}),
        ("crs_catecholamine_macrophage", "Catecholamine Self-Amplifying Myeloid Storm Loop", "muted_ochre", "dusty_plum", {"mode": "feedback"}),
        ("crs_microglial_icans_neurotox", "CNS Microglial Activation in ICANS Neurotoxicity", "dusty_plum", "terracotta", {"mode": "vascular_leak"}),
    ], cat_overrides={
        "crs_icans_bbb_disruption": "clinical-medical",
        "crs_hlh_mas_hemophagocytosis": "clinical-medical",
        "crs_dic_coagulopathy_cascade": "clinical-medical",
    }))

    # 31. NK Cell ADCC, Missing-Self & Perforin/Granzyme Lysis (24)
    specs.extend(_pack("nk_adcc_lysis", "cells-immune", ["nk-cell", "adcc", "perforin", "granzyme", "innate-lymphoid"], ["CL:0000623", "GO:0001788"], [
        ("nk_adcc_cd16_igg1_bridge", "NK Cell CD16 (FcgammaRIIIa) IgG1-Bridged ADCC", "sage_teal", "terracotta", {"mode": "adcc"}),
        ("nk_adcc_afucosylated_enhanced", "High-Affinity Afucosylated-IgG NK ADCC", "sage_teal", "slate_blue", {"mode": "adcc"}),
        ("nk_missing_self_mhc1_loss", "NK Missing-Self Recognition of MHC-I-Low Tumor", "sage_teal", "dusty_plum", {"mode": "missing_self"}),
        ("nk_nkg2d_mica_micb_stress", "NKG2D Recognizing Tumor Stress Ligands MICA/MICB", "sage_teal", "muted_ochre", {"mode": "missing_self"}),
        ("nk_nkp46_nkp30_ncr_activ", "Natural Cytotoxicity Receptors (NKp46/NKp30/NKp44)", "slate_blue", "sage_teal", {"mode": "missing_self"}),
        ("nk_dnam1_cd226_pvr_activ", "DNAM-1 (CD226) Activating NK Receptor Axis", "sage_teal", "slate_blue", {"mode": "missing_self"}),
        ("nk_kir_inhibitory_self_hla", "Inhibitory KIR-HLA-C Self-Tolerance Checkpoint", "lab_graphite", "sage_teal", {"mode": "missing_self"}),
        ("nk_kir_mismatch_allo_gvl", "Allogeneic KIR-Ligand Mismatched Graft-vs-Leukemia", "sage_teal", "terracotta", {"mode": "missing_self"}),
        ("nk_perforin_granzyme_b_pore", "Perforin Oligomeric Pore Delivering Granzyme B", "slate_blue", "terracotta", {"mode": "perforin_pore"}),
        ("nk_granzyme_b_bid_casp3", "Granzyme B Cleaving Bid & Pro-Caspase-3", "terracotta", "slate_blue", {"mode": "perforin_pore"}),
        ("nk_granzyme_a_set_complex", "Granzyme A Single-Strand DNA Nicking Lysis", "dusty_plum", "terracotta", {"mode": "perforin_pore"}),
        ("nk_granulysin_microbial_lysis", "Granulysin Membrane-Disrupting Antimicrobial Lysis", "muted_ochre", "terracotta", {"mode": "perforin_pore"}),
        ("nk_cd56dim_cd16bright_cytotox", "CD56dim CD16bright Cytotoxic Blood NK Cell", "sage_teal", "terracotta", {"mode": "adcc"}),
        ("nk_cd56bright_ifng_cytokine", "CD56bright Cytokine-Producing Lymph-Node NK Cell", "sage_teal", "muted_ochre", {"mode": "missing_self"}),
        ("nk_adaptive_nkg2c_cmv_memory", "NKG2C+ Adaptive Memory-Like NK Cell", "dusty_plum", "sage_teal", {"mode": "adcc"}),
        ("nk_ciml_il12_15_18_memory", "Cytokine-Induced Memory-Like (CIML) NK Cell", "slate_blue", "sage_teal", {"mode": "adcc"}),
        ("nk_adam17_cd16_shedding_resist", "Cleavage-Resistant hnCD16 Engineered NK Cell", "sage_teal", "slate_blue", {"mode": "adcc"}),
        ("nk_cish_ko_il15_hyperactive", "CISH-Knockout IL-15-Hypersensitive NK Cell", "sage_teal", "muted_ochre", {"mode": "missing_self"}),
        ("nk_tgfb_smad_tme_exhaustion", "TGF-Beta Driven NK-to-ILC1 TME Conversion", "lab_graphite", "terracotta", {"mode": "missing_self"}),
        ("nk_soluble_mica_nkg2d_decoy", "Shed Soluble MICA/B Tumor NKG2D Immune Evasion", "terracotta", "lab_graphite", {"mode": "missing_self"}),
        ("nk_ilc1_tissue_resident_ifng", "Tissue-Resident Innate Lymphoid Cell 1 (ILC1)", "sage_teal", "dusty_plum", {"mode": "missing_self"}),
        ("nk_perforin_ca2_c2_domain", "Ca2+-Dependent Perforin C2-Domain Membrane Dock", "slate_blue", "muted_ochre", {"mode": "perforin_pore"}),
        ("nk_serpinb9_granzyme_shield", "Tumor SerpinB9 (PI-9) Granzyme-B Resistance", "lab_graphite", "dusty_plum", {"mode": "perforin_pore"}),
        ("nk_bivalent_engager_nkp46_cd16", "Dual NKp46/CD16 Antibody-Recruiting NK Lysis", "dusty_plum", "sage_teal", {"mode": "adcc"}),
    ]))

    # 32. T-Cell Exhaustion & Memory Differentiation Trajectory (24)
    specs.extend(_pack("t_cell_exhaustion", "cells-immune", ["t-cell-exhaustion", "tpex", "memory-t-cell", "trm"], ["GO:0030217", "CL:0000625"], [
        ("tex_naive_to_tex_trajectory", "CD8+ T-Cell Differentiation to Terminal Exhaustion", "slate_blue", "terracotta", {"mode": "trajectory"}),
        ("tex_tpex_tcf1_progenitor", "TCF1+/SLAMF6+ Progenitor Exhausted T Cell (Tpex)", "slate_blue", "sage_teal", {"mode": "tpex_rescue"}),
        ("tex_anti_pd1_tpex_burst", "Anti-PD-1 Proliferative Rescue of Tpex Pool", "sage_teal", "slate_blue", {"mode": "tpex_rescue"}),
        ("tex_terminal_tox_pd1_tim3", "TOX+ PD-1hi TIM-3+ Terminal Exhausted Tex", "lab_graphite", "terracotta", {"mode": "trajectory"}),
        ("tex_epigenetic_scar_chromatin", "Epigenetically Locked Exhaustion Chromatin Scar", "dusty_plum", "lab_graphite", {"mode": "trajectory"}),
        ("tex_nfats_partnerless_program", "Partnerless NFAT-NR4A-TOX Exhaustion Axis", "terracotta", "dusty_plum", {"mode": "trajectory"}),
        ("tex_mito_depolarization_ros", "Exhausted T-Cell Mitochondrial Depolarization", "lab_graphite", "muted_ochre", {"mode": "trajectory"}),
        ("tex_car_t_tonic_exhaustion", "CAR-T Tonic-Signaling Induced Exhaustion", "terracotta", "slate_blue", {"mode": "trajectory"}),
        ("tex_c_jun_overexpression_resist", "c-Jun Overexpression Exhaustion-Resistant CAR-T", "sage_teal", "muted_ochre", {"mode": "tpex_rescue"}),
        ("tex_dnmt3a_ko_stemness_preserve", "DNMT3A-KO Stemness-Preserved Anti-Exhaustion T Cell", "slate_blue", "sage_teal", {"mode": "tpex_rescue"}),
        ("tex_tscm_stem_cell_memory", "Stem-Cell Memory T Cell (Tscm: CD45RA+ CCR7+ CD95+)", "sage_teal", "slate_blue", {"mode": "tpex_rescue"}),
        ("tex_tcm_central_memory_ln", "Central Memory T Cell (Tcm: CCR7+ CD62L+)", "slate_blue", "muted_ochre", {"mode": "trajectory"}),
        ("tex_tem_effector_memory_circ", "Circulating Effector Memory T Cell (Tem)", "slate_blue", "dusty_plum", {"mode": "trajectory"}),
        ("tex_temra_senescent_cd57", "Terminally Differentiated Senescent TEMRA (CD57+)", "lab_graphite", "dusty_plum", {"mode": "trajectory"}),
        ("tex_trm_cd103_cd69_epithelial", "Tissue-Resident Memory Trm (CD103+ CD69+)", "sage_teal", "slate_blue", {"mode": "trm_niche"}),
        ("tex_trm_tumor_infiltrating", "Intratumoral CD103+ Trm Favorable-Prognosis Niche", "sage_teal", "terracotta", {"mode": "trm_niche"}),
        ("tex_trm_hobit_blimp1_program", "Hobit/Blimp-1/Runx3 Tissue-Residency Program", "dusty_plum", "sage_teal", {"mode": "trm_niche"}),
        ("tex_trm_skin_epidermal_patrol", "Cutaneous Epidermal Trm Local Surveillance", "muted_ochre", "sage_teal", {"mode": "trm_niche"}),
        ("tex_trm_lung_airway_sentinel", "Airway Mucosal Trm Rapid Recall Sentinel", "slate_blue", "sage_teal", {"mode": "trm_niche"}),
        ("tex_anergy_signal1_no_signal2", "Clonal T-Cell Anergy (Signal 1 Without CD28)", "lab_graphite", "terracotta", {"mode": "trajectory"}),
        ("tex_chronic_viral_lcmv_tex", "Chronic Viral Infection CD8+ T-Cell Exhaustion", "dusty_plum", "terracotta", {"mode": "trajectory"}),
        ("tex_il2_pd1_cis_reinvigoration", "PD-1-Targeted IL-2 Reinvigoration to Effector-Like", "sage_teal", "terracotta", {"mode": "tpex_rescue"}),
        ("tex_bystander_cd39_neg_til", "CD39-Negative Bystander vs CD39+ Tumor-Reactive TIL", "muted_ochre", "slate_blue", {"mode": "trajectory"}),
        ("tex_cd4_helper_prevent_tex", "CD4+ T-Cell Help Preventing CD8+ Exhaustion", "sage_teal", "dusty_plum", {"mode": "tpex_rescue"}),
    ]))

    # 33. Innate PRR & Nucleic-Acid Sensing (TLR / cGAS-STING / RIG-I) (26)
    specs.extend(_pack("innate_prr_signaling", "receptors-membranes", ["prr", "tlr", "cgas-sting", "rig-i", "innate-immunity"], ["GO:0002221", "GO:0038187"], [
        ("prr_cgas_sting_cgamp_axis", "cGAS-2'3'-cGAMP-STING Cytosolic dsDNA Pathway", "slate_blue", "terracotta", {"prr": "cgas_sting"}),
        ("prr_cgas_micronuclei_cin", "cGAS Sensing Chromosomal-Instability Micronuclei", "dusty_plum", "terracotta", {"prr": "cgas_sting"}),
        ("prr_sting_tbk1_irf3_ifnb", "STING-TBK1-IRF3 Type-I Interferon Activation", "slate_blue", "sage_teal", {"prr": "cgas_sting"}),
        ("prr_sting_agonist_cdn_therapy", "Intratumoral Cyclic-Dinucleotide STING Agonist", "sage_teal", "terracotta", {"prr": "cgas_sting"}),
        ("prr_enpp1_cgamp_degradation", "Tumor ENPP1 Hydrolysis of Extracellular cGAMP", "terracotta", "lab_graphite", {"prr": "cgas_sting"}),
        ("prr_trex1_cytosolic_dna_clear", "TREX1 Exonuclease Clearing Cytosolic DNA", "lab_graphite", "slate_blue", {"prr": "cgas_sting"}),
        ("prr_sting_golgi_palmitoylation", "STING ER-to-Golgi Trafficking & Palmitoylation", "muted_ochre", "slate_blue", {"prr": "cgas_sting"}),
        ("prr_tlr4_md2_lps_dimer", "TLR4-MD2 Lipopolysaccharide (LPS) Homodimer", "terracotta", "slate_blue", {"prr": "tlr_dimer"}),
        ("prr_tlr2_tlr1_triacyl_lipopep", "TLR2/TLR1 Triacylated Lipopeptide Heterodimer", "slate_blue", "muted_ochre", {"prr": "tlr_dimer"}),
        ("prr_tlr2_tlr6_diacyl_lipopep", "TLR2/TLR6 Diacylated Lipopeptide Heterodimer", "sage_teal", "muted_ochre", {"prr": "tlr_dimer"}),
        ("prr_tlr5_bacterial_flagellin", "TLR5 Extracellular Bacterial Flagellin Homodimer", "sage_teal", "slate_blue", {"prr": "tlr_dimer"}),
        ("prr_tlr3_endosomal_dsrna", "Endosomal TLR3 dsRNA Sensor Signaling via TRIF", "dusty_plum", "slate_blue", {"prr": "tlr_dimer"}),
        ("prr_tlr7_endosomal_ssrna", "Endosomal TLR7 Viral ssRNA Sensor (MyD88-IRF7)", "dusty_plum", "terracotta", {"prr": "tlr_dimer"}),
        ("prr_tlr8_myeloid_ssrna", "Endosomal TLR8 Myeloid Uridine-Rich ssRNA Sensor", "muted_ochre", "terracotta", {"prr": "tlr_dimer"}),
        ("prr_tlr9_unmethylated_cpg", "Endosomal TLR9 Unmethylated CpG DNA Sensor", "slate_blue", "dusty_plum", {"prr": "tlr_dimer"}),
        ("prr_myd88_irak4_myddosome", "TLR MyD88-IRAK4-IRAK2 Myddosome Assembly", "slate_blue", "terracotta", {"prr": "tlr_dimer"}),
        ("prr_trif_trifosome_ifnb", "TLR3/TLR4 TRIF-TRAF3-TBK1 Signaling Axis", "sage_teal", "dusty_plum", {"prr": "tlr_dimer"}),
        ("prr_rigi_5ppp_rna_mavs", "RIG-I 5'-Triphosphate RNA Sensor & MAVS Filament", "terracotta", "sage_teal", {"prr": "rigi_mavs"}),
        ("prr_mda5_long_dsrna_mavs", "MDA5 Long Viral dsRNA Cooperative Filament", "dusty_plum", "sage_teal", {"prr": "rigi_mavs"}),
        ("prr_mavs_mitochondrial_prion", "Outer-Mitochondrial MAVS Prion-Like Polymer", "slate_blue", "terracotta", {"prr": "rigi_mavs"}),
        ("prr_adar1_a_to_i_mda5_evade", "ADAR1 A-to-I RNA Editing Suppressing MDA5", "lab_graphite", "dusty_plum", {"prr": "rigi_mavs"}),
        ("prr_zbp1_z_rna_necroptosis", "ZBP1 Sensing Z-RNA/Z-DNA Driving Necroptosis", "terracotta", "dusty_plum", {"prr": "rigi_mavs"}),
        ("prr_nod1_nod2_peptidoglycan", "Cytosolic NOD1/NOD2 Peptidoglycan RIPK2 Sensor", "muted_ochre", "slate_blue", {"prr": "tlr_dimer"}),
        ("prr_dectin1_beta_glucan_syk", "Dectin-1 (CLEC7A) Fungal Beta-Glucan Syk Sensor", "sage_teal", "muted_ochre", {"prr": "tlr_dimer"}),
        ("prr_mincle_trehalose_mycobact", "Mincle (CLEC4E) Mycobacterial Cord-Factor Sensor", "muted_ochre", "terracotta", {"prr": "tlr_dimer"}),
        ("prr_pkr_eif2a_translation_halt", "dsRNA-Activated PKR Translational Shutdown", "lab_graphite", "terracotta", {"prr": "rigi_mavs"}),
    ]))

    # 34. Immunotherapy Transgene Cassettes & CRISPR Cell Engineering (24)
    specs.extend(_pack("transgene_engineering", "dna-rna-crispr", ["crispr", "transgene", "car-t-engineering", "gene-editing"], ["GO:0006302", "NCIT:C137999"], [
        ("eng_car_lentiviral_cassette", "Third-Gen Lentiviral CAR Transgene Cassette", "slate_blue", "sage_teal", {"mode": "cassette"}),
        ("eng_sleeping_beauty_transposon", "Non-Viral Sleeping-Beauty Transposon CAR Vector", "dusty_plum", "sage_teal", {"mode": "cassette"}),
        ("eng_piggybac_multicistronic", "Multicistronic Transposon Armored CAR Cassette", "sage_teal", "muted_ochre", {"mode": "cassette"}),
        ("eng_trac_locus_car_knockin", "CRISPR-Cas9 Targeted TRAC-Locus CAR Knock-In", "slate_blue", "terracotta", {"mode": "trac_knockin"}),
        ("eng_universal_allo_trac_b2m_ko", "Allogeneic Off-the-Shelf TRAC/B2M Double Knockout", "dusty_plum", "terracotta", {"mode": "crispr_ko"}),
        ("eng_pdcd1_checkpoint_ko_cart", "CRISPR PDCD1 (PD-1) Knockout CAR-T Cell", "sage_teal", "terracotta", {"mode": "crispr_ko"}),
        ("eng_cd52_ko_alemtuzumab_resist", "CD52 Knockout Lymphodepletion-Resistant CAR-T", "slate_blue", "muted_ochre", {"mode": "crispr_ko"}),
        ("eng_cd7_ko_fratricide_resist", "CD7 Knockout Fratricide-Resistant T-ALL CAR-T", "terracotta", "slate_blue", {"mode": "crispr_ko"}),
        ("eng_base_editing_multiplex_cart", "Cytosine/Adenine Base-Edited Multiplex CAR-T", "sage_teal", "dusty_plum", {"mode": "crispr_ko"}),
        ("eng_prime_editing_tcr_swap", "Prime-Editing Precision Endogenous TCR Replacement", "dusty_plum", "sage_teal", {"mode": "trac_knockin"}),
        ("eng_tgfbr2_dn_armored_cassette", "Dominant-Negative TGFbRII Armored CAR Cassette", "sage_teal", "terracotta", {"mode": "cassette"}),
        ("eng_fas_dn_apoptosis_resist", "Dominant-Negative Fas Death-Resistant CAR Cassette", "slate_blue", "terracotta", {"mode": "cassette"}),
        ("eng_pd1_cd28_switch_receptor", "PD-1/CD28 Chimeric Switch-Receptor Transgene", "dusty_plum", "sage_teal", {"mode": "cassette"}),
        ("eng_il7r_constitutive_c7r", "Constitutively Active IL-7R (C7R) CAR Cassette", "slate_blue", "muted_ochre", {"mode": "cassette"}),
        ("eng_nfat_inducible_il12_truck", "NFAT-Inducible Cytokine TRUCK Transgene Cassette", "terracotta", "sage_teal", {"mode": "cassette"}),
        ("eng_hla_e_knockin_nk_evasion", "B2M-KO + HLA-E Knock-In Hypoimmune Allo-CAR-T", "sage_teal", "slate_blue", {"mode": "trac_knockin"}),
        ("eng_cd47_overexpress_hypoimmune", "CD47 Overexpression Macrophage-Evasive Allo-Cell", "muted_ochre", "sage_teal", {"mode": "trac_knockin"}),
        ("eng_regnase1_roquin_ko_persist", "Regnase-1 / Roquin-1 KO Hyper-Persistent CAR-T", "slate_blue", "terracotta", {"mode": "crispr_ko"}),
        ("eng_rasa2_ko_enhanced_fitness", "RASA2 Knockout Enhanced T-Cell Cytotoxic Fitness", "sage_teal", "terracotta", {"mode": "crispr_ko"}),
        ("eng_med12_ko_effector_boost", "MED12 Knockout Effector-Fitness CAR-T Edit", "dusty_plum", "muted_ochre", {"mode": "crispr_ko"}),
        ("eng_tet2_epigenetic_central_mem", "TET2 Disruption Central-Memory CAR-T Expansion", "slate_blue", "dusty_plum", {"mode": "crispr_ko"}),
        ("eng_ipsc_derived_car_nk_edit", "Multiplex-Edited iPSC-Derived Master CAR-NK Bank", "sage_teal", "slate_blue", {"mode": "trac_knockin"}),
        ("eng_2a_bicistronic_dual_car", "P2A/T2A Self-Cleaving Bicistronic Dual-CAR Map", "muted_ochre", "slate_blue", {"mode": "cassette"}),
        ("eng_safety_icasp9_cassette", "Inducible Caspase-9 Safety-Switch Transgene Map", "terracotta", "lab_graphite", {"mode": "cassette"}),
    ]))

    # 35. Cytokine Receptor Families & JAK-STAT Signaling (24)
    specs.extend(_pack("cytokine_receptor_jakstat", "signaling-arrows", ["cytokine-receptor", "jak-stat", "interleukin", "interferon"], ["GO:0007259", "GO:0019221"], [
        ("cyt_il2_cd25_cd122_cd132_trimer", "High-Affinity IL-2Ra/Rb/Gamma-c JAK1/3-STAT5", "slate_blue", "sage_teal", {"fam": "trimer_tnf"}),
        ("cyt_il2_bg_biased_mutein", "Beta-Gamma-Biased IL-2 Mutein (CD8/NK Selective)", "slate_blue", "terracotta", {"fam": "dimer"}),
        ("cyt_il7_il7ra_gc_homeostasis", "IL-7R-alpha / Gamma-c T-Cell Survival STAT5", "sage_teal", "slate_blue", {"fam": "dimer"}),
        ("cyt_il15_trans_presentation", "IL-15Ra/IL-15 Trans-Presentation to NK/CD8+ T", "sage_teal", "muted_ochre", {"fam": "dimer"}),
        ("cyt_il21_il21r_stat3_cytotox", "IL-21 / IL-21R JAK1/3-STAT3 Memory Programming", "dusty_plum", "sage_teal", {"fam": "dimer"}),
        ("cyt_il4_il13_type2_stat6", "IL-4 / IL-13 Receptor JAK1/TYK2-STAT6 Axis", "dusty_plum", "terracotta", {"fam": "dimer"}),
        ("cyt_il6_gp130_jak1_stat3", "IL-6 / IL-6R / gp130 Classic & Trans-Signaling", "terracotta", "muted_ochre", {"fam": "dimer"}),
        ("cyt_il12_il12rb_tyk2_stat4", "IL-12 / IL-12Rb1-Rb2 TYK2/JAK2-STAT4 Th1 Axis", "slate_blue", "terracotta", {"fam": "dimer"}),
        ("cyt_il23_il23r_stat3_th17", "IL-23 / IL-23R-IL12Rb1 STAT3 Th17 Pathogenic Axis", "muted_ochre", "terracotta", {"fam": "dimer"}),
        ("cyt_il10_il10r_stat3_antiinf", "IL-10 / IL-10R1-R2 JAK1/TYK2 Anti-Inflammatory", "sage_teal", "lab_graphite", {"fam": "dimer"}),
        ("cyt_ifna_ifnar1_2_isgf3", "Type-I IFN (IFN-a/b) IFNAR1/2 STAT1-STAT2-IRF9", "slate_blue", "dusty_plum", {"fam": "dimer"}),
        ("cyt_ifng_ifngr1_2_stat1_dimer", "Type-II IFN-Gamma IFNGR1/2 JAK1/2-STAT1 Homodimer", "sage_teal", "terracotta", {"fam": "dimer"}),
        ("cyt_ifnl_ifnlr1_mucosal_antivir", "Type-III IFN-Lambda IFNLR1/IL10R2 Mucosal Defense", "sage_teal", "muted_ochre", {"fam": "dimer"}),
        ("cyt_tnfa_tnfr1_trimer_nfkb", "TNF-Alpha Homotrimer Engaging TNFR1 Death/NF-kB", "terracotta", "slate_blue", {"fam": "trimer_tnf"}),
        ("cyt_tnfa_tnfr2_treg_survival", "TNF-Alpha / TNFR2 Non-Canonical NF-kB Treg Axis", "terracotta", "sage_teal", {"fam": "trimer_tnf"}),
        ("cyt_fasl_fas_disc_trimer", "FasL Trimer / Fas (CD95) DISC Caspase-8 Assembly", "terracotta", "dusty_plum", {"fam": "trimer_tnf"}),
        ("cyt_trail_dr4_dr5_trimer", "TRAIL Trimer / DR4-DR5 Selective Tumor Apoptosis", "dusty_plum", "terracotta", {"fam": "trimer_tnf"}),
        ("cyt_cd40l_cd40_trimer_traf", "CD40L Trimer / CD40 TRAF2/6 APC Activation", "sage_teal", "slate_blue", {"fam": "trimer_tnf"}),
        ("cyt_baff_baffr_bcell_survival", "BAFF Trimer / BAFF-R B-Cell Homeostatic Survival", "slate_blue", "muted_ochre", {"fam": "trimer_tnf"}),
        ("cyt_tgfb_tgfbr1_2_smad2_3", "TGF-Beta / TGFbRI-RII SMAD2/3/4 Immunosuppression", "lab_graphite", "terracotta", {"fam": "dimer"}),
        ("cyt_il17a_il17ra_rc_act1", "IL-17A / IL-17RA-RC Act1-TRAF6 Neutrophil Axis", "muted_ochre", "terracotta", {"fam": "dimer"}),
        ("cyt_gmcsf_csf2ra_b_jak2_stat5", "GM-CSF / CSF2R-Alpha-Beta JAK2-STAT5 Myeloid", "muted_ochre", "slate_blue", {"fam": "dimer"}),
        ("cyt_tslp_tslpr_il7ra_allergy", "Epithelial TSLP / TSLPR-IL7Ra Type-2 Alarm Axis", "dusty_plum", "muted_ochre", {"fam": "dimer"}),
        ("cyt_socs1_socs3_jak_feedback", "SOCS1/SOCS3 Negative-Feedback JAK-STAT Brake", "lab_graphite", "sage_teal", {"fam": "dimer"}),
    ]))

    # 36. Allergy (IgE-FcεRI Mast Cell), Hypersensitivity & Autoimmunity (20)
    specs.extend(_pack("allergy_mast_autoimmunity", "clinical-medical", ["allergy", "mast-cell", "hypersensitivity", "autoimmunity", "transplant"], ["GO:0002553", "CL:0000097"], [
        ("allergy_mast_ige_fceri_crosslink", "Mast Cell IgE-FcεRI Allergen Cross-Linking", "terracotta", "muted_ochre", {"mode": "mast_ige"}),
        ("allergy_mast_histamine_degran", "Immediate Mast Cell Histamine/Tryptase Degranulation", "terracotta", "dusty_plum", {"mode": "mast_ige"}),
        ("allergy_basophil_il4_release", "Circulating Basophil IgE-Driven IL-4/Leukotriene", "dusty_plum", "terracotta", {"mode": "mast_ige"}),
        ("allergy_anti_ige_neutralization", "Anti-IgE Fc-Blocking Therapeutic Antibody", "sage_teal", "terracotta", {"mode": "mast_ige"}),
        ("allergy_mrgprx2_pseudoallergy", "Mast Cell MRGPRX2 IgE-Independent Pseudoallergy", "muted_ochre", "terracotta", {"mode": "mast_ige"}),
        ("allergy_eosinophil_mbp_asthma", "Type-2 Eosinophil MBP/ECP Airway Inflammation", "terracotta", "slate_blue", {"mode": "mast_ige"}),
        ("allergy_type2_adcc_cytopenia", "Type-II Hypersensitivity Autoantibody Cytopenia", "slate_blue", "terracotta", {"mode": "immune_complex"}),
        ("allergy_type3_arthus_vasculitis", "Type-III Immune-Complex Arthus Vessel Deposition", "dusty_plum", "terracotta", {"mode": "immune_complex"}),
        ("allergy_sle_lupus_nephritis_ic", "Lupus Nephritis Glomerular Immune-Complex Deposit", "slate_blue", "dusty_plum", {"mode": "immune_complex"}),
        ("allergy_serum_sickness_complex", "Circulating Immune-Complex Serum Sickness", "muted_ochre", "dusty_plum", {"mode": "immune_complex"}),
        ("allergy_cryoglobulin_precipitate", "Cold-Precipitating Cryoglobulin Immune Lattice", "lab_graphite", "slate_blue", {"mode": "immune_complex"}),
        ("allergy_type4_dth_contact_derm", "Type-IV Delayed-Type Hypersensitivity T-Cell Attack", "terracotta", "slate_blue", {"mode": "allo_graft"}),
        ("auto_t1d_islet_beta_ctl_attack", "Type-1 Diabetes Autoreactive CTL Beta-Cell Lysis", "slate_blue", "terracotta", {"mode": "allo_graft"}),
        ("auto_ms_myelin_th17_attack", "CNS Demyelinating Th1/Th17 Autoimmune Attack", "dusty_plum", "terracotta", {"mode": "allo_graft"}),
        ("auto_ra_synovial_pannus_attack", "Rheumatoid Synovial Pannus Joint Destruction", "terracotta", "muted_ochre", {"mode": "allo_graft"}),
        ("auto_myasthenia_achr_block", "Autoantibody Acetylcholine-Receptor Blockade", "slate_blue", "muted_ochre", {"mode": "immune_complex"}),
        ("allo_direct_allorecognition", "Transplant Direct Allorecognition (Donor APC)", "slate_blue", "sage_teal", {"mode": "allo_graft"}),
        ("allo_indirect_allorecognition", "Transplant Indirect Allorecognition (Host APC)", "sage_teal", "dusty_plum", {"mode": "allo_graft"}),
        ("allo_gvhd_donor_t_host_epithel", "Acute Graft-versus-Host Disease (GvHD) Tissue Injury", "terracotta", "slate_blue", {"mode": "allo_graft"}),
        ("allo_antibody_mediated_rejection", "Donor-Specific Antibody (DSA) Graft Rejection", "dusty_plum", "terracotta", {"mode": "immune_complex"}),
    ]))

    return specs


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive Validator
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
    assert len(used_archs) == 36, f"Expected 36 archetypes, got {len(used_archs)}"

    records: List[Dict[str, Any]] = []
    geom_issues: List[str] = []

    for s in specs:
        p = PALETTES[s["palette"]]
        sec = PALETTES[s["accent"]]
        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(p, sec, s["params"])
        els = apply_structural_variant(els, p, sec, s["params"])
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
        raise AssertionError(f"Geometry/primitive violations ({len(geom_issues)}):\n" + "\n".join(geom_issues[:25]))
    return records


def main() -> int:
    records = generate_records()
    summary = kit.write_v2_shard(1, records, PREFIX, TARGET_COUNT, DOMAIN_TITLE)
    summary["archetypes"] = len(ARCHETYPE_RENDERERS)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
