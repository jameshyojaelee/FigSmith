#!/usr/bin/env python3
"""Swarm Agent 02 Generator: Subcellular Organelles, Cytoskeleton, Vesicle Trafficking & Membrane Dynamics.

Populates batches 27..36 (10 batches x 50 icons = 500 unique CC0-1.0 Editorial Flat Scientific icons)
with prefix `fs_ed_org_` and writes `corpus/editorial_scientific/shards/shard_02.json`.
"""
from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from svg_kit import (
    PALETTES,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    palette_colors,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
    write_shard,
)

Palette = Dict[str, str]


# ---------------------------------------------------------------------------
# Shared geometric helpers (all coordinates stay cleanly inside [16, 112])
# ---------------------------------------------------------------------------


def _x_chromosome(
    p: Palette, cx: float, cy: float, h: float = 18.0, w: float = 7.5, angle_deg: float = 0.0
) -> List[str]:
    """Compact schematic sister-chromatid X chromosome."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(dx: float, dy: float) -> Tuple[float, float]:
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    p1 = rot(-w * 0.5, -h * 0.5)
    p2 = rot(w * 0.5, h * 0.5)
    p3 = rot(w * 0.5, -h * 0.5)
    p4 = rot(-w * 0.5, h * 0.5)
    return [
        line(p1[0], p1[1], p2[0], p2[1], stroke=p["stroke"], sw=1.5, role="contour"),
        line(p3[0], p3[1], p4[0], p4[1], stroke=p["stroke"], sw=1.5, role="contour"),
        circle(cx, cy, 2.1, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"),
    ]


# ---------------------------------------------------------------------------
# 20 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

def render_mitochondrion(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 1: Mitochondria — cristae cutaway, fission, fusion, swollen, mitophagy, mtDNA, junctions."""
    els: List[str] = []
    n_cristae = int(cfg.get("cristae", 4))
    tilt = float(cfg.get("tilt", 0.0))
    n_dots = int(cfg.get("dots", 3))
    mode = variant

    if mode == "fission":
        # Dumbbell constricting mitochondrion with Drp1 spiral collar
        els.append(
            path(
                "M 18 64 C 18 42 36 34 50 42 C 58 47 61 55 64 55 C 67 55 70 47 78 42 "
                "C 92 34 110 42 110 64 C 110 86 92 94 78 86 C 70 81 67 73 64 73 "
                "C 61 73 58 81 50 86 C 36 94 18 86 18 64 Z",
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Left and right matrix lobes
        els.append(ellipse(37, 64, 14, 15, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(91, 64, 14, 15, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        for dx in (-5, 0, 5):
            els.append(line(37 + dx, 52, 37 + dx, 76, stroke=p["base"], sw=1.4, role="detail"))
            els.append(line(91 + dx, 52, 91 + dx, 76, stroke=p["base"], sw=1.4, role="detail"))
        # Drp1 constriction ring bands
        ring_n = int(cfg.get("rings", 3))
        for i in range(ring_n):
            rx = 59 + i * (10.0 / max(1, ring_n - 1))
            els.append(
                rect(rx - 2.0, 44, 4.0, 40, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour")
            )
        if cfg.get("er_wrap"):
            els.append(
                path("M 64 20 C 56 30 56 38 64 44", stroke=p["stroke"], sw=1.3, role="detail", dash="3 2")
            )
            els.append(
                path("M 64 84 C 72 92 72 100 64 108", stroke=p["stroke"], sw=1.3, role="detail", dash="3 2")
            )
        return els

    if mode == "fusion":
        # Two mitochondria merging via Mfn1/2 outer tether + Opa1 inner bridge
        els.append(
            ellipse(38, 64, 21, 17, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour")
        )
        els.append(
            ellipse(90, 64, 21, 17, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour")
        )
        # Fusion neck bridge
        neck_h = float(cfg.get("neck_h", 14.0))
        els.append(
            rect(52, 64 - neck_h / 2, 24, neck_h, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour")
        )
        els.append(ellipse(38, 64, 15, 11, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(90, 64, 15, 11, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        for x0 in (31, 38, 45, 83, 90, 97):
            els.append(line(x0, 56, x0, 72, stroke=p["stroke"], sw=1.1, role="detail"))
        # Tether dimers at bridge
        for ty in (64 - neck_h / 2 - 4, 64 + neck_h / 2 + 4):
            els.append(circle(60, ty, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(68, ty, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(63, ty, 65, ty, stroke=p["stroke"], sw=1.2, role="detail"))
        return els

    if mode == "network":
        # Branched tubular mitochondrial reticulum
        els.append(
            path(
                "M 24 44 C 36 32 54 34 64 46 C 74 34 92 32 104 44 "
                "C 110 52 106 64 96 68 C 106 76 106 90 94 96 "
                "C 82 102 68 92 64 82 C 60 92 46 102 34 96 "
                "C 22 90 22 76 32 68 C 22 64 18 52 24 44 Z",
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                "M 30 48 C 39 40 53 42 64 53 C 75 42 89 40 98 48 "
                "C 102 54 98 63 88 66 C 98 73 98 85 90 90 "
                "C 81 94 70 86 64 75 C 58 86 47 94 38 90 "
                "C 30 85 30 73 40 66 C 30 63 26 54 30 48 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.1,
                role="detail",
            )
        )
        # Internal cristae ticks along branches
        branch_pts = [(38, 52), (48, 56), (80, 56), (90, 52), (42, 82), (52, 76), (76, 76), (86, 82)]
        for i, (bx, by) in enumerate(branch_pts[: n_cristae + 4]):
            els.append(circle(bx, by, 3.0 if i % 2 == 0 else 2.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    if mode == "mtdna_nucleoid":
        # Circular double-stranded mtDNA plasmid with TFAM beads & D-loop
        r_out = float(cfg.get("r", 34.0))
        els.append(circle(64, 64, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, r_out - 6.0, fill="#FFFFFF", stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
        # D-loop arc
        els.append(
            path(
                f"M {fmt(64 - r_out * 0.45)} {fmt(64 - r_out * 0.88)} "
                f"Q 64 {fmt(64 - r_out - 10)} {fmt(64 + r_out * 0.45)} {fmt(64 - r_out * 0.88)}",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        # TFAM packaging beads around circle
        beads = int(cfg.get("beads", 8))
        for i in range(beads):
            ang = math.radians(-90 + i * (360.0 / beads) + tilt)
            bx = 64 + (r_out - 3.0) * math.cos(ang)
            by = 64 + (r_out - 3.0) * math.sin(ang)
            els.append(circle(bx, by, 3.6, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Central polymerase / helicase focus
        if cfg.get("pol"):
            els.append(ellipse(64, 64, 10, 7, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(64, 64, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if mode == "fragmented":
        # Cluster of 3-5 fragmented spherical mitochondria (stress/fission state)
        centers = cfg.get("centers", [(40, 46, 16), (86, 48, 15), (62, 84, 17)])
        for cx, cy, rr in centers:
            els.append(circle(cx, cy, rr, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(cx, cy, rr - 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(
                path(
                    f"M {fmt(cx - rr * 0.45)} {fmt(cy - 2)} Q {fmt(cx)} {fmt(cy - rr * 0.45)} {fmt(cx + rr * 0.45)} {fmt(cy - 2)} "
                    f"Q {fmt(cx)} {fmt(cy + rr * 0.45)} {fmt(cx - rr * 0.45)} {fmt(cy - 2)} Z",
                    fill=p["base"],
                    stroke=p["stroke"],
                    sw=1.0,
                    role="detail",
                )
            )
        return els

    # Default / cutaway / swollen / tubular / junction / cyt_c / supercomplex
    rx = float(cfg.get("rx", 46.0))
    ry = float(cfg.get("ry", 27.0))
    arch = float(cfg.get("arch", 6.0))
    # Outer membrane bean
    d_out = (
        f"M {fmt(64 - rx)} 64 C {fmt(64 - rx)} {fmt(64 - ry - arch)} {fmt(64 + rx)} {fmt(64 - ry - arch)} {fmt(64 + rx)} 64 "
        f"C {fmt(64 + rx)} {fmt(64 + ry)} {fmt(64 + rx * 0.5)} {fmt(64 + ry + arch * 0.5)} 64 {fmt(64 + ry - arch * 0.6)} "
        f"C {fmt(64 - rx * 0.5)} {fmt(64 + ry + arch * 0.5)} {fmt(64 - rx)} {fmt(64 + ry)} {fmt(64 - rx)} 64 Z"
    )
    els.append(path(d_out, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Intermembrane space
    rx2, ry2 = rx - 6.0, ry - 5.5
    d_ims = (
        f"M {fmt(64 - rx2)} 64 C {fmt(64 - rx2)} {fmt(64 - ry2 - arch * 0.7)} {fmt(64 + rx2)} {fmt(64 - ry2 - arch * 0.7)} {fmt(64 + rx2)} 64 "
        f"C {fmt(64 + rx2)} {fmt(64 + ry2)} {fmt(64 + rx2 * 0.5)} {fmt(64 + ry2 + arch * 0.3)} 64 {fmt(64 + ry2 - arch * 0.5)} "
        f"C {fmt(64 - rx2 * 0.5)} {fmt(64 + ry2 + arch * 0.3)} {fmt(64 - rx2)} {fmt(64 + ry2)} {fmt(64 - rx2)} 64 Z"
    )
    els.append(path(d_ims, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Inner matrix + cristae baffles
    rx3, ry3 = rx - 11.0, ry - 10.0
    els.append(ellipse(64, 63, rx3, ry3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    if mode == "tubular":
        # Circular/tubular cristae cross-sections (steroidogenic / brown fat style)
        for i in range(n_cristae):
            tx = 64 - rx3 * 0.68 + i * (rx3 * 1.36 / max(1, n_cristae - 1))
            ty = 63 + (-5.5 if i % 2 == 0 else 5.5)
            els.append(circle(tx, ty, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(tx, ty, 1.8, fill=p["shade"], stroke="none"))
    else:
        # Alternating lamellar cristae invaginations (open at IMS neck, rounded tip into matrix)
        for i in range(n_cristae):
            cx_i = 64 - rx3 * 0.72 + i * (rx3 * 1.44 / max(1, n_cristae - 1))
            from_top = (i % 2 == 0)
            y_start = 63 - ry3 + 0.5 if from_top else 63 + ry3 - 0.5
            y_end = 63 + ry3 * 0.32 if from_top else 63 - ry3 * 0.32
            w_c = float(cfg.get("crista_w", 5.2))
            hw = w_c / 2.0
            if from_top:
                d_cr = (
                    f"M {fmt(cx_i - hw)} {fmt(y_start)} L {fmt(cx_i - hw)} {fmt(y_end - hw)} "
                    f"A {fmt(hw)} {fmt(hw)} 0 0 0 {fmt(cx_i + hw)} {fmt(y_end - hw)} "
                    f"L {fmt(cx_i + hw)} {fmt(y_start)}"
                )
            else:
                d_cr = (
                    f"M {fmt(cx_i - hw)} {fmt(y_start)} L {fmt(cx_i - hw)} {fmt(y_end + hw)} "
                    f"A {fmt(hw)} {fmt(hw)} 0 0 1 {fmt(cx_i + hw)} {fmt(y_end + hw)} "
                    f"L {fmt(cx_i + hw)} {fmt(y_start)}"
                )
            els.append(path(d_cr, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
            if mode == "junction":
                # MICOS cristae junction collar dots at neck
                els.append(circle(cx_i - hw, y_start, 1.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
                els.append(circle(cx_i + hw, y_start, 1.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Circular mtDNA plasmid ring + matrix granules inside mitochondrial matrix
    els.append(circle(64, 63, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(64, 63, 1.8, fill=p["base"], stroke="none"))
    for j in range(n_dots):
        dx = 64 - 16 + j * (32.0 / max(1, n_dots - 1))
        dy = 63 + (8.0 if j % 2 == 0 else -8.0)
        els.append(circle(dx, dy, 2.0, fill=p["tint"] if j % 2 == 0 else p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))

    if mode == "cyt_c":
        # Outer membrane pore + releasing cytochrome c spheres above
        els.append(rect(57, 64 - ry - arch - 2, 14, 7, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        for cx_r, cy_r in [(54, 24), (64, 19), (74, 25), (64, 29)]:
            els.append(circle(cx_r, cy_r, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "ros":
        # Radiating reactive oxygen burst ticks
        for ang_d in (-135, -90, -45, 45, 90, 135):
            a = math.radians(ang_d)
            els.append(
                line(
                    64 + (rx + 2) * math.cos(a),
                    64 + (ry + 3) * math.sin(a),
                    64 + (rx + 8) * math.cos(a),
                    64 + (ry + 9) * math.sin(a),
                    stroke=p["stroke"],
                    sw=1.2,
                    role="detail",
                )
            )
    return els


def render_membrane_complex(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 2: Transmembrane protein complexes in lipid bilayer (OXPHOS I-V, V-ATPase, TIM/TOM, UPR, Sec61).

    Convention for mitochondrial inner membrane: TOP (y < y_mem) = intermembrane space (IMS),
    BOTTOM (y > y_mem) = mitochondrial matrix (so Complex I peripheral arm & Complex V F1 crown face DOWN into matrix).
    Convention for lysosomal V-ATPase: TOP = cytosol (V1 head), BOTTOM = acidic lumen (H+ pumped downward into lumen).
    """
    els: List[str] = []
    y_mem = float(cfg.get("y_mem", 68.0))
    curve = float(cfg.get("curve", 0.0))

    # Determine exact transmembrane exclusion gap_ranges so bilayer carves clean pockets around complexes
    if variant == "complex_i":
        gaps = [(34.0, 90.0)]
    elif variant == "atp_synthase":
        gaps = [(48.0, 76.0)]
    elif variant == "v_atpase":
        gaps = [(46.0, 82.0)]
    elif variant == "dimer":
        gaps = [(44.0, 84.0)]
    elif variant == "channel_pore":
        w_lobe = float(cfg.get("w_lobe", 14.0))
        gaps = [(64.0 - w_lobe - 5.0, 64.0 + w_lobe + 5.0)]
    elif variant == "supercomplex":
        gaps = [(24.0, 102.0)]
    else:
        n_tm = int(cfg.get("tm", 3))
        if n_tm == 2:
            gaps = [(35.5, 46.5), (81.5, 92.5)]
        else:
            gaps = [(35.5, 92.5)]

    els.extend(
        lipid_bilayer(
            18.0,
            110.0,
            y_mem,
            5.5,
            p,
            curve=curve,
            head_r=2.0,
            pitch_factor=1.18,
            draw_tails=True,
            gap_ranges=gaps,
            max_heads_per_leaflet=14,
        )
    )

    if variant == "complex_i":
        # L-shaped NADH dehydrogenase: membrane arm + matrix-facing peripheral NADH/Fe-S arm (downward into matrix)
        els.append(rect(34, y_mem - 10, 56, 20, rx=7, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(36, y_mem - 4, 20, 58, rx=8, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        for i in range(4):
            els.append(circle(46, y_mem + 10 + i * 11, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Proton pumping channels (matrix -> IMS, upward)
        for px in (62, 74, 83):
            els.append(line(px, y_mem + 16, px, y_mem - 18, stroke=p["stroke"], sw=1.1, role="detail", dash="2 2"))
            els.append(polyline([(px - 2.5, y_mem - 14), (px, y_mem - 19), (px + 2.5, y_mem - 14)], stroke=p["stroke"], sw=1.0, role="detail"))
    elif variant == "atp_synthase":
        # F0 membrane rotor + central gamma stalk + peripheral b-stalk + F1 hexameric crown FACING DOWN INTO MATRIX
        els.append(rect(48, y_mem - 10, 28, 20, rx=5, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # H+ flow downward from IMS (top) through F0 into matrix (bottom)
        els.append(line(62, y_mem - 22, 62, y_mem - 11, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polyline([(59, y_mem - 15), (62, y_mem - 10), (65, y_mem - 15)], stroke=p["stroke"], sw=1.1, role="detail"))
        # Central gamma rotor stalk descending into matrix
        els.append(rect(59, y_mem + 10, 6, 22, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Peripheral b/OSCP stator arm curving down to F1 crown
        els.append(path(f"M 76 {fmt(y_mem + 8)} C 88 {fmt(y_mem + 18)} 88 {fmt(y_mem + 48)} 74 {fmt(y_mem + 52)}", stroke=p["stroke"], sw=1.4, role="contour"))
        # F1 alpha3/beta3 catalytic mushroom crown facing DOWN into mitochondrial matrix
        cy_f1 = y_mem + 44
        for dx, dy, fl in [(-11, cy_f1, p["base"]), (11, cy_f1, p["base"]), (0, cy_f1 + 3, p["tint"]), (-6, cy_f1 - 6, p["shade"]), (6, cy_f1 - 6, p["shade"])]:
            els.append(ellipse(62 + dx, dy, 8.5, 11, fill=fl, stroke=p["stroke"], sw=1.3, role="contour"))
    elif variant == "v_atpase":
        # V0 transmembrane ring + V1 cytosolic catalytic head (top) pumping H+ DOWN into acidic lysosomal lumen
        els.append(rect(46, y_mem - 9, 36, 18, rx=6, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(48, y_mem - 8, 44, 38, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(80, y_mem - 8, 84, 38, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(60, 42, 8, y_mem - 47, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(ellipse(64, 32, 22, 12, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        for dx in (-10, 0, 10):
            els.append(ellipse(64 + dx, 32, 5.5, 9.5, fill=p["tint"] if dx == 0 else p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Downward H+ pumping arrow into lysosomal lumen
        els.append(line(64, y_mem + 10, 64, y_mem + 28, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(polyline([(60, y_mem + 23), (64, y_mem + 29), (68, y_mem + 23)], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(64, y_mem + 33, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif variant == "dimer":
        # Symmetric transmembrane dimer (Complex III / IV / IRE1 / PERK)
        h_top = float(cfg.get("h_top", 26.0))
        h_bot = float(cfg.get("h_bot", 22.0))
        els.append(rect(44, y_mem - h_top, 18, h_top + h_bot, rx=7, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(66, y_mem - h_top, 18, h_top + h_bot, rx=7, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Ligand/heme/kinase sites
        els.append(circle(53, y_mem - h_top * 0.55, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(75, y_mem - h_top * 0.55, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(53, y_mem + h_bot * 0.55, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(75, y_mem + h_bot * 0.55, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif variant == "channel_pore":
        # Translocon / pore channel (TOM/TIM/Sec61/VDAC/MCU) with threading polypeptide or ions
        w_lobe = float(cfg.get("w_lobe", 14.0))
        els.append(rect(64 - w_lobe - 5, y_mem - 16, w_lobe, 32, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(64 + 5, y_mem - 16, w_lobe, 32, rx=6, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Central lumen channel
        els.append(rect(60, y_mem - 15, 8, 30, rx=2, fill=p["tint"], stroke="none"))
        if cfg.get("peptide"):
            els.append(
                path(
                    f"M 64 20 C 56 30 72 38 64 48 L 64 {fmt(y_mem + 22)} C 56 {fmt(y_mem + 30)} 74 {fmt(y_mem + 36)} 64 108",
                    stroke=p["stroke"],
                    sw=1.5,
                    role="contour",
                )
            )
        else:
            for iy in (32, 46, y_mem, y_mem + 20, y_mem + 32):
                els.append(circle(64, iy, 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif variant == "supercomplex":
        # Respirasome I + III2 + IV assembly in inner membrane: Complex I matrix arm DOWN into matrix, Cyt c UP in IMS
        els.append(rect(24, y_mem - 9, 34, 18, rx=5, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(26, y_mem - 2, 14, 48, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(61, y_mem - 18, 20, 36, rx=7, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(84, y_mem - 14, 18, 28, rx=6, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Ubiquinone in membrane core + Cytochrome c shuttle on IMS face (top)
        els.append(circle(59, y_mem, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(82, y_mem - 22, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Generic multi-pass receptor / transporter / sensor
        n_tm = int(cfg.get("tm", 3))
        span = 46.0
        for i in range(n_tm):
            x = 64 - span / 2 + i * (span / max(1, n_tm - 1))
            els.append(rect(x - 5.5, y_mem - 18, 11, 36, rx=5, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Cytosolic / lumenal globular head
        els.append(ellipse(64, y_mem - 28, 18, 10, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64, y_mem + 26, 14, 8, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def render_er_network(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 3: Endoplasmic Reticulum — rough cisternae, smooth tubules, ERES, ERAD, SR triad."""
    els: List[str] = []
    if variant == "rough_sheets":
        n_sheets = int(cfg.get("sheets", 4))
        ribosomes = bool(cfg.get("ribosomes", True))
        y0 = 26.0
        step = 76.0 / max(1, n_sheets)
        for i in range(n_sheets):
            yi = y0 + i * step
            x_off = 6.0 if i % 2 == 0 else -4.0
            els.append(
                rect(
                    22 + x_off,
                    yi,
                    80 - abs(x_off),
                    step * 0.52,
                    rx=6,
                    fill=p["tint"] if i % 2 == 0 else p["base"],
                    stroke=p["stroke"],
                    sw=1.4,
                    role="contour",
                )
            )
            if i < n_sheets - 1:
                bx = 34 if i % 2 == 0 else 88
                els.append(rect(bx, yi + step * 0.45, 8, step * 0.62, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
            if ribosomes:
                # Ribosomes studded STRICTLY on outer cytosolic face (never inside ER lumen)
                for rx_i in range(5):
                    rx = 28 + x_off + rx_i * 14
                    els.append(circle(rx, yi - 2.3, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
            else:
                # Fenestration pores through ribosome-free ER sheets
                for fx in (38, 64, 88):
                    els.append(circle(fx, yi + step * 0.26, 2.6, fill="#FFFFFF", stroke=p["stroke"], sw=0.9, role="detail", data_role="lumen"))
        return els

    if variant == "smooth_tubules":
        # Anastomosing 3-way tubular smooth ER polygon lattice
        nodes = [(34, 34), (66, 26), (96, 38), (26, 66), (62, 62), (98, 70), (38, 96), (72, 98), (94, 92)]
        edges = [(0, 1), (1, 2), (0, 3), (0, 4), (1, 4), (2, 5), (3, 4), (4, 5), (3, 6), (4, 6), (4, 7), (5, 8), (6, 7), (7, 8)]
        # Outer dark stroke tubes
        for a, b in edges:
            els.append(line(nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1], stroke=p["stroke"], sw=1.6, role="contour"))
        # Junction nodes
        for idx, (nx, ny) in enumerate(nodes):
            r = 7.5 if idx in (1, 4, 7) else 6.0
            els.append(circle(nx, ny, r, fill=p["tint"] if idx % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        if cfg.get("ca_dots"):
            for nx, ny in [(48, 48), (78, 50), (54, 80)]:
                els.append(circle(nx, ny, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "eres_bud":
        # ER cisterna with COPII-coated budding exit site & releasing vesicles
        els.append(
            path(
                "M 20 74 C 20 62 34 60 52 60 C 56 60 57 52 64 52 C 71 52 72 60 76 60 "
                "C 94 60 108 62 108 74 L 108 94 C 108 104 94 106 64 106 C 34 106 20 104 20 94 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Budding COPII dome + geometric Sec13/31 polyhedral coat cage
        els.append(circle(64, 46, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        cage_pts = [
            (64 + 14.5 * math.cos(math.radians(ang_d)), 46 + 14.5 * math.sin(math.radians(ang_d)))
            for ang_d in range(-150, 0, 30)
        ]
        els.append(polyline(cage_pts, stroke=p["stroke"], sw=1.1, role="detail"))
        for cx_b, cy_b in cage_pts:
            els.append(circle(cx_b, cy_b, 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Released COPII vesicles ascending
        for vx, vy, vr in [(42, 26, 5.5), (84, 24, 6.0), (64, 20, 4.5)]:
            els.append(circle(vx, vy, vr, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(vx, vy, 1.8, fill=p["shade"], stroke="none"))
        # Cargo dots in ER lumen
        for cx in (36, 52, 76, 92):
            els.append(circle(cx, 82, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "sr_triad":
        # Sarcoplasmic reticulum terminal cisternae flanking central T-tubule
        els.append(rect(56, 20, 16, 88, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Left & right terminal cisternae
        els.append(rect(20, 32, 28, 64, rx=10, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(80, 32, 28, 64, rx=10, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # RyR feet bridging gap
        for ry in (44, 64, 84):
            els.append(rect(47, ry - 4, 10, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(rect(71, ry - 4, 10, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Ca2+ stores inside cisternae
        for cy in (46, 64, 82):
            els.append(circle(34, cy, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(circle(94, cy, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Default: ERAD / unfolded protein stress / lumenal chaperone
    els.append(rect(20, 48, 88, 54, rx=12, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Retrotranslocation channel at top
    els.append(rect(54, 42, 8, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(66, 42, 8, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Misfolded polypeptide + ubiquitin chain exiting
    els.append(path("M 42 82 C 50 70 58 84 64 62 L 64 32", stroke=p["stroke"], sw=1.5, role="contour"))
    for uy in (24, 31, 38):
        els.append(circle(74, uy, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Chaperone rings in lumen
    for cx, cy in [(38, 74), (86, 74), (74, 88)]:
        els.append(circle(cx, cy, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_golgi_stack(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 4: Golgi Apparatus — cis/medial/trans cisternae, COPI/COPII/clathrin budding, ribbon."""
    els: List[str] = []
    n_cis = int(cfg.get("cisternae", 5))
    bow = float(cfg.get("bow", 7.0))
    y_top = float(cfg.get("y_top", 26.0))
    span_y = float(cfg.get("span_y", 62.0))

    if variant == "ribbon":
        # Two laterally linked Golgi mini-stacks connected by tubular bridge
        for ox in (-24, 24):
            for i in range(4):
                yi = 34 + i * 16
                w = 34 + (6 if i in (1, 2) else 0)
                x1 = 64 + ox - w / 2
                x2 = 64 + ox + w / 2
                fl = p["tint"] if i % 2 == 0 else p["base"]
                els.append(rect(x1, yi, x2 - x1, 9, rx=4.5, fill=fl, stroke=p["stroke"], sw=1.3, role="contour"))
        # Lateral ribbon bridges
        for yi in (54, 70):
            els.append(line(56, yi, 72, yi, stroke=p["stroke"], sw=1.5, role="contour"))
        # Budding vesicles at rims
        for vx, vy in [(20, 44), (20, 74), (108, 44), (108, 74), (64, 24), (64, 102)]:
            els.append(circle(vx, vy, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Bowed stack of cisternae: convex cis (top, ER-facing) -> medial -> concave trans (bottom, secretory-vesicle face)
    for i in range(n_cis):
        t = i / max(1, n_cis - 1)
        yi = y_top + t * span_y
        # Widest in medial cisternae
        half_w = 26.0 + 18.0 * math.sin(math.pi * (0.15 + 0.7 * t))
        x1, x2 = 64.0 - half_w, 64.0 + half_w
        h = 7.5
        fl = p["shade"] if i == n_cis - 1 else (p["tint"] if i % 2 == 0 else p["base"])
        d = (
            f"M {fmt(x1)} {fmt(yi)} "
            f"Q 64 {fmt(yi - bow)} {fmt(x2)} {fmt(yi)} "
            f"C {fmt(x2 + 5)} {fmt(yi)} {fmt(x2 + 5)} {fmt(yi + h)} {fmt(x2)} {fmt(yi + h)} "
            f"Q 64 {fmt(yi + h - bow)} {fmt(x1)} {fmt(yi + h)} "
            f"C {fmt(x1 - 5)} {fmt(yi + h)} {fmt(x1 - 5)} {fmt(yi)} {fmt(x1)} {fmt(yi)} Z"
        )
        els.append(path(d, fill=fl, stroke=p["stroke"], sw=1.4, role="contour"))

    # Vesicles based on variant
    ves_mode = variant
    if ves_mode == "retrograde":
        # COPI vesicles along sides heading up
        for vx, vy in [(20, 42), (22, 62), (106, 42), (104, 62), (64, 18)]:
            els.append(circle(vx, vy, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(vx, vy, 1.5, fill=p["tint"], stroke="none"))
    elif ves_mode == "tgn_export":
        # Large maturing trans-Golgi secretory granules below
        for vx, vy, vr in [(38, 102, 6.2), (64, 105, 6.8), (90, 102, 6.2), (22, 86, 4.5), (106, 86, 4.5)]:
            els.append(circle(vx, vy, vr, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(vx, vy, vr * 0.42, fill=p["tint"], stroke="none"))
    else:
        # Balanced cis incoming + trans outgoing vesicles
        for vx, vy, vr in [(52, 18, 3.6), (76, 18, 3.6), (22, 84, 4.2), (48, 104, 4.8), (80, 104, 4.8), (106, 84, 4.2)]:
            els.append(circle(vx, vy, vr, fill=p["tint"] if vy < 50 else p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def render_vesicle_compartment(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 5: Vesicles & single-membrane organelles (Endosomes, MVB, Lysosome, Peroxisome, Granules, Vacuole)."""
    els: List[str] = []
    r = float(cfg.get("r", 34.0))

    if variant == "early_endosome":
        # Central vacuolar body + 3 tubular sorting arms
        els.append(
            path(
                "M 42 46 C 36 32 42 22 50 24 C 58 26 56 38 62 40 C 78 36 92 46 92 64 "
                "C 92 70 106 72 108 80 C 110 88 98 92 88 86 C 80 96 62 100 48 92 "
                "C 36 100 22 96 22 88 C 22 80 34 78 36 70 C 32 60 36 50 42 46 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(circle(64, 65, 16, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Cargo receptors & Rab5 membrane domains
        for cx, cy in [(58, 60), (70, 62), (64, 72), (46, 32), (96, 80), (32, 84)]:
            els.append(circle(cx, cy, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        if cfg.get("tubule_bud"):
            els.append(circle(46, 22, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(104, 80, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "mvb":
        # Multivesicular body packed with intraluminal vesicles (ILVs)
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 33, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        ilvs = cfg.get(
            "ilvs",
            [(50, 50, 7), (74, 48, 6.5), (64, 66, 7.5), (46, 72, 6), (80, 72, 6.5), (62, 86, 5.5), (62, 42, 5)],
        )
        for ix, iy, ir in ilvs:
            els.append(circle(ix, iy, ir, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(ix, iy, ir * 0.4, fill=p["tint"], stroke="none"))
        return els

    if variant == "exosome_release":
        # Fusing MVB with plasma membrane releasing exosomes into extracellular space
        els.append(
            path(
                "M 18 48 L 46 48 C 40 58 38 72 44 86 C 50 100 78 100 84 86 C 90 72 88 58 82 48 L 110 48",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        for ex, ey, er in [(56, 76, 5.5), (72, 76, 5.5), (64, 60, 5.2), (50, 34, 5.0), (66, 26, 5.5), (82, 34, 4.8)]:
            els.append(circle(ex, ey, er, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(ex, ey, 1.8, fill=p["tint"], stroke="none"))
        return els

    if variant == "lysosome":
        # Acidic lysosome with outer LAMP rim, dense hydrolytic core & enzyme granules
        els.append(circle(64, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, r - 6, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Transmembrane V-ATPase / LAMP spikes around perimeter
        n_spikes = int(cfg.get("spikes", 8))
        for i in range(n_spikes):
            ang = math.radians(i * 360.0 / n_spikes)
            x1, y1 = 64 + (r - 1) * math.cos(ang), 64 + (r - 1) * math.sin(ang)
            x2, y2 = 64 + (r + 5) * math.cos(ang), 64 + (r + 5) * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.3, role="contour"))
        # Hydrolase Pac-Man / wedge or dense granules inside
        for gx, gy, gr in [(52, 54, 5.5), (76, 56, 4.8), (64, 74, 6.0), (52, 72, 3.6), (76, 74, 3.8)]:
            els.append(circle(gx, gy, gr, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "peroxisome":
        # Peroxisome with signature crystalline urate oxidase diamond/hex core
        els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, r - 5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        sides = int(cfg.get("crystal_sides", 4))
        pts = regular_polygon_pts(64, 64, r * 0.48, sides, rot_deg=45 if sides == 4 else -90)
        els.append(polygon(pts, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        pts_in = regular_polygon_pts(64, 64, r * 0.24, sides, rot_deg=45 if sides == 4 else -90)
        els.append(polygon(pts_in, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Catalase dots around crystal
        for i in range(4):
            a = math.radians(i * 90)
            els.append(circle(64 + (r - 9) * math.cos(a), 64 + (r - 9) * math.sin(a), 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "weibel_palade":
        # Elongated cigar-shaped Weibel-Palade body with parallel vWF tubules
        els.append(ellipse(64, 64, 44, 18, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour", transform="rotate(-18 64 64)"))
        for dy in (-7, -2.5, 2.5, 7):
            els.append(line(32, 64 + dy, 96, 64 + dy, stroke=p["base"], sw=1.4, role="detail"))
        for cx in (42, 64, 86):
            els.append(circle(cx, 64, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "melanosome":
        # Ellipsoidal melanosome with longitudinal PMEL fibrillar striations (stage II-IV)
        stage = int(cfg.get("stage", 3))
        els.append(ellipse(64, 64, 40, 24, fill=p["shade"] if stage == 4 else p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for dy in (-12, -6, 0, 6, 12):
            span = math.sqrt(max(0.0, 1.0 - (dy / 24.0) ** 2)) * 34.0
            els.append(line(64 - span, 64 + dy, 64 + span, 64 + dy, stroke=p["stroke"] if stage >= 3 else p["base"], sw=1.4, role="detail"))
        if stage >= 3:
            for cx, cy in [(46, 58), (64, 64), (82, 70), (56, 70), (74, 58)]:
                els.append(circle(cx, cy, 3.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        else:
            for cx, cy in [(48, 60), (64, 64), (80, 68)]:
                els.append(circle(cx, cy, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "vacuole":
        # Large plant/fungal tonoplast vacuole with peripheral cytoplasm rim & lumen
        els.append(
            path(
                "M 24 44 C 24 24 44 20 64 22 C 86 20 104 28 104 52 "
                "C 104 78 98 104 70 106 C 42 108 22 92 22 68 C 22 58 24 52 24 44 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                "M 32 48 C 32 32 48 28 64 30 C 82 28 96 36 96 54 "
                "C 96 74 90 96 68 98 C 46 100 30 86 30 66 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.2,
                role="detail",
            )
        )
        # Solute / turgor crystals & tonoplast pumps
        for cx, cy in [(52, 56), (76, 60), (62, 78), (74, 82), (48, 74), (64, 46)]:
            els.append(circle(cx, cy, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Default: dense-core / secretory / zymogen / coated vesicle
    els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    core_r = float(cfg.get("core_r", r * 0.62))
    els.append(circle(64, 64, core_r, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    n_coat = int(cfg.get("coat", 10))
    coat_style = cfg.get("coat_style", "beads")
    if n_coat > 0:
        if coat_style == "cage":
            # Polyhedral COPII Sec13/31 geometric outer coat cage
            cage_pts = regular_polygon_pts(64, 64, r + 5.5, n_coat, rot_deg=-90.0)
            els.append(polygon(cage_pts, fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
            for cx_i, cy_i in cage_pts:
                els.append(circle(cx_i, cy_i, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        else:
            for i in range(n_coat):
                ang = math.radians(i * 360.0 / n_coat)
                cx_i = 64 + (r + 4.0) * math.cos(ang)
                cy_i = 64 + (r + 4.0) * math.sin(ang)
                els.append(circle(cx_i, cy_i, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        for i in range(6):
            ang = math.radians(i * 60.0)
            els.append(circle(64 + core_r * 0.52 * math.cos(ang), 64 + core_r * 0.52 * math.sin(ang), 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_autophagy_cup(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 6: Autophagy — phagophore crescent, autophagosome, autolysosome, omegasome, selective cargo."""
    els: List[str] = []
    if variant == "phagophore":
        # Open double-membrane C-shaped isolation cup engulfing cargo (distinct outer + inner membrane walls)
        els.append(
            path(
                "M 84 32 A 36 36 0 1 0 84 96 C 88 94 86 86 80 86 "
                "A 26 26 0 1 1 80 42 C 86 42 88 34 84 32 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Mid-wall double-membrane intermembrane seam arc
        els.append(
            path(
                "M 81 37 A 31 31 0 1 0 81 91",
                fill="none",
                stroke=p["base"],
                sw=1.3,
                role="detail",
                dash="3 2",
            )
        )
        # LC3-II lipidated dots along outer/inner isolation membrane
        for ang_d in range(110, 260, 30):
            a = math.radians(ang_d)
            els.append(circle(64 + 31 * math.cos(a), 64 + 31 * math.sin(a), 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Cargo being engulfed
        els.append(ellipse(70, 64, 14, 10, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(70, 64, 4.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "autolysosome":
        # Large autophagosome fused with smaller lysosome
        els.append(circle(54, 64, 30, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(92, 64, 18, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Fusion pore bridge
        els.append(rect(72, 54, 16, 20, rx=4, fill=p["base"], stroke="none"))
        els.append(line(74, 54, 84, 54, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(74, 74, 84, 74, stroke=p["stroke"], sw=1.3, role="contour"))
        # Degrading cargo + hydrolase dots
        for cx, cy, cr in [(44, 56, 5.5), (56, 72, 6.0), (46, 74, 3.8), (94, 58, 3.5), (94, 70, 3.5), (78, 64, 3.0)]:
            els.append(circle(cx, cy, cr, fill=p["base"] if cx < 70 else p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Sealed double-membrane autophagosome with configurable selective cargo (mito/aggregate/lipid/pathogen)
    els.append(circle(64, 64, 38, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, 31, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    cargo = cfg.get("cargo", "mixed")
    if cargo == "mito":
        els.append(ellipse(64, 64, 20, 12, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        for dx in (-8, 0, 8):
            els.append(line(64 + dx, 55, 64 + dx, 73, stroke=p["tint"], sw=1.4, role="detail"))
    elif cargo == "lipid":
        els.append(circle(64, 64, 18, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 64, 12, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif cargo == "aggregate":
        pts = regular_polygon_pts(64, 64, 16, 7, rot_deg=15)
        els.append(polygon(pts, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 64, 6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        for cx, cy, cr in [(54, 56, 7), (74, 60, 6), (62, 76, 6.5), (52, 72, 4)]:
            els.append(circle(cx, cy, cr, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    # LC3 markers on outer/inner rings
    for i in range(6):
        a = math.radians(i * 60 + 15)
        els.append(circle(64 + 34.5 * math.cos(a), 64 + 34.5 * math.sin(a), 2.3, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_nucleus_envelope(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 7: Nucleus — double envelope with NPC gaps, lamina mesh, nucleolus, chromatin, bleb, micronucleus."""
    els: List[str] = []
    if variant == "bleb":
        # Herniated nuclear envelope with lamina rupture
        els.append(circle(54, 68, 32, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(88, 42, 16, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(54, 68, 26, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(48, 66, 9, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for cx, cy in [(66, 76), (40, 82), (88, 42), (72, 54)]:
            els.append(circle(cx, cy, 3.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "micronucleus":
        # Primary nucleus + detached small micronucleus with lagging chromatin
        els.append(circle(50, 64, 30, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(50, 64, 24, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(48, 62, 9, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(96, 46, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(96, 46, 6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(76, 54, 84, 50, stroke=p["stroke"], sw=1.1, role="detail", dash="2 2"))
        # Chromatin foci inside main nucleus
        for cx, cy in [(38, 56), (58, 74), (42, 74)]:
            els.append(circle(cx, cy, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Standard double-membrane nucleus with NPC cutouts + interior features
    r_out = float(cfg.get("r", 40.0))
    els.append(circle(64, 64, r_out, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, r_out - 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Nuclear pores evenly distributed around rim
    n_pores = int(cfg.get("pores", 8))
    for i in range(n_pores):
        a = math.radians(i * 360.0 / n_pores + 22.5)
        px = 64 + (r_out - 3.0) * math.cos(a)
        py = 64 + (r_out - 3.0) * math.sin(a)
        els.append(circle(px, py, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    if variant == "nucleolus":
        # Tripartite nucleolus / concentric lamellar whorls (GC / DFC / FC concentric zones)
        els.append(circle(64, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 64, 18, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(60, 62, 10, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(58, 60, 4.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(74, 70, 4.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(46, 74, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif variant == "lamina":
        # Inner nuclear lamina fibrous geodesic mesh
        pts = regular_polygon_pts(64, 64, r_out - 10.0, 8, rot_deg=0)
        els.append(polygon(pts, fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        for i in range(4):
            els.append(line(pts[i][0], pts[i][1], pts[i + 4][0], pts[i + 4][1], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 8, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    else:
        # Chromatin territories / heterochromatin rim patches
        els.append(circle(56, 58, 10, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for cx, cy, cr in [(76, 52, 6), (76, 74, 7), (52, 80, 5.5), (44, 64, 4.5)]:
            els.append(circle(cx, cy, cr, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_nuclear_pore_top(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 8: Nuclear Pore Complex — 8-fold octagonal top-view or cross-section with basket/transport."""
    els: List[str] = []
    if variant == "cross_section":
        # Double nuclear envelope (ONM + INM with perinuclear lumen) left & right with central NPC channel & nuclear basket
        els.append(rect(18, 48, 28, 18, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(82, 48, 28, 18, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Inner perinuclear space double-membrane detail (ONM above, INM below)
        els.append(rect(22, 53, 20, 8, rx=3.5, fill="#FFFFFF", stroke=p["stroke"], sw=0.9, role="detail", data_role="lumen"))
        els.append(rect(86, 53, 20, 8, rx=3.5, fill="#FFFFFF", stroke=p["stroke"], sw=0.9, role="detail", data_role="lumen"))
        # Outer & inner ring scaffolds
        els.append(rect(44, 42, 10, 30, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(74, 42, 10, 30, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Cytoplasmic filaments on top
        els.append(path("M 49 42 C 44 30 46 22 40 20", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 79 42 C 84 30 82 22 88 20", stroke=p["stroke"], sw=1.3, role="contour"))
        # Nuclear basket below
        els.append(line(49, 72, 54, 102, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(79, 72, 74, 102, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(52, 100, 24, 6, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Transiting cargo + importin
        els.append(circle(64, 57, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 34, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # En-face 8-fold symmetric NPC octagon
    r_outer = float(cfg.get("r", 38.0))
    pts = regular_polygon_pts(64, 64, r_outer, 8, rot_deg=22.5)
    els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, r_outer * 0.56, fill="#FFFFFF", stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
    for i in range(8):
        a = math.radians(i * 45.0)
        sx = 64 + (r_outer * 0.78) * math.cos(a)
        sy = 64 + (r_outer * 0.78) * math.sin(a)
        els.append(circle(sx, sy, 5.2, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        # FG-nucleoporin spoke to center
        els.append(
            line(
                64 + (r_outer * 0.56) * math.cos(a),
                64 + (r_outer * 0.56) * math.sin(a),
                64 + 8.5 * math.cos(a),
                64 + 8.5 * math.sin(a),
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
            )
        )
    els.append(circle(64, 64, 8.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def render_condensate_body(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 9: Membraneless Phase-Separated Condensates (Stress Granules, P-Bodies, PML, Cajal, Speckles)."""
    els: List[str] = []
    if variant == "fusion_droplets":
        # Two LLPS droplets coalescing into an hourglass
        els.append(
            path(
                "M 22 64 C 22 44 40 36 52 46 C 58 51 70 51 76 46 C 88 36 106 44 106 64 "
                "C 106 84 88 92 76 82 C 70 77 58 77 52 82 C 40 92 22 84 22 64 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
                dash="4 2",
            )
        )
        for cx, cy, cr in [(40, 64, 11), (88, 64, 11), (64, 64, 6.5)]:
            els.append(circle(cx, cy, cr, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        for cx, cy in [(36, 56), (44, 72), (84, 56), (92, 72)]:
            els.append(circle(cx, cy, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "pml_ring":
        # Hollow spherical PML nuclear body shell with SUMOylated rim dots
        els.append(circle(64, 64, 34, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 21, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        for i in range(8):
            a = math.radians(i * 45.0)
            els.append(circle(64 + 27.5 * math.cos(a), 64 + 27.5 * math.sin(a), 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(64, 64, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "cajal_coil":
        # Cajal body coiled fibrillar threads inside droplet
        els.append(
            path(
                "M 29 64 A 35 35 0 1 0 99 64 A 35 35 0 1 0 29 64 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
                dash="3 2",
            )
        )
        els.append(
            path(
                "M 42 52 C 50 36 78 36 86 52 C 92 66 76 88 58 84 C 42 80 38 62 52 54 C 66 46 80 60 70 72",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        for cx, cy in [(46, 50), (80, 50), (64, 78), (64, 60), (48, 72), (80, 72)]:
            els.append(circle(cx, cy, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Core-shell irregular condensate droplet (Stress granule / P-body / Nuclear speckle / Paraspeckle)
    n_lobes = int(cfg.get("lobes", 6))
    r_base = float(cfg.get("r", 34.0))
    pts = []
    for i in range(n_lobes * 2):
        a = math.radians(i * 360.0 / (n_lobes * 2))
        rr = r_base + (4.5 if i % 2 == 0 else -3.5)
        pts.append((64 + rr * math.cos(a), 64 + rr * math.sin(a)))
    els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Dense sub-cores + RNA-binding scaffold strands
    cores = cfg.get("cores", [(54, 56, 9), (74, 68, 8.5), (56, 76, 6.5)])
    for cx, cy, cr in cores:
        els.append(circle(cx, cy, cr, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx, cy, cr * 0.42, fill=p["shade"], stroke="none"))
    # Linking multivalent IDP/RNA lines + periphery scaffold beads
    for i in range(len(cores)):
        a_c = cores[i]
        b_c = cores[(i + 1) % len(cores)]
        els.append(line(a_c[0], a_c[1], b_c[0], b_c[1], stroke=p["stroke"], sw=1.1, role="detail"))
    for bx, by in [(46, 46), (82, 46), (64, 86)]:
        els.append(circle(bx, by, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_filament_network(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 10: Cytoskeletal Filaments — F-actin, Arp2/3 branched, filopodia, stress fibers, IFs, septins."""
    els: List[str] = []
    if variant == "f_actin":
        # Right-handed two-stranded helical F-actin polymer of G-actin globular monomers (depth-sorted back-to-front)
        n_sub = int(cfg.get("subunits", 9))
        monomers: List[Tuple[float, float, float, str]] = []
        for i in range(n_sub):
            x = 22.0 + i * (84.0 / max(1, n_sub - 1))
            phi = i * 0.85
            # Right-handed helix along +x: y = +A*sin(phi), z = -cos(phi) so ascending (+y -> -y) strand is in front (+z)
            y1 = 64.0 + 7.5 * math.sin(phi)
            z1 = -math.cos(phi)
            y2 = 64.0 - 7.5 * math.sin(phi)
            z2 = math.cos(phi)
            monomers.append((z1, x, y1, p["base"]))
            monomers.append((z2, x, y2, p["tint"]))
        monomers.sort(key=lambda m: m[0])
        for _, mx, my, mfill in monomers:
            els.append(circle(mx, my, 5.4, fill=mfill, stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    if variant == "arp23_branch":
        # Strict 70-degree Y-branched Arp2/3 dendritic actin network (exact trigonometry)
        ang0 = math.radians(-25.0)
        ang_b = math.radians(70.0)
        m_x0, m_y0, m_len = 20.0, 96.0, 88.0
        m_x1, m_y1 = m_x0 + m_len * math.cos(ang0), m_y0 + m_len * math.sin(ang0)
        # Junction 1 at 35% along mother -> daughter at ang0 - 70 deg (-95 deg)
        j1x, j1y = m_x0 + 0.35 * m_len * math.cos(ang0), m_y0 + 0.35 * m_len * math.sin(ang0)
        ang1 = ang0 - ang_b
        b1x, b1y = j1x + 58.0 * math.cos(ang1), j1y + 58.0 * math.sin(ang1)
        # Junction 2 at 68% along mother -> daughter at ang0 - 70 deg (-95 deg)
        j2x, j2y = m_x0 + 0.68 * m_len * math.cos(ang0), m_y0 + 0.68 * m_len * math.sin(ang0)
        b2x, b2y = j2x + 48.0 * math.cos(ang1), j2y + 48.0 * math.sin(ang1)
        # Junction 3 at 50% along branch 1 -> daughter at ang1 + 70 deg (-25 deg)
        j3x, j3y = j1x + 29.0 * math.cos(ang1), j1y + 29.0 * math.sin(ang1)
        ang3 = ang1 + ang_b
        b3x, b3y = j3x + 44.0 * math.cos(ang3), j3y + 44.0 * math.sin(ang3)

        els.append(line(m_x0, m_y0, m_x1, m_y1, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(j1x, j1y, b1x, b1y, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(j2x, j2y, b2x, b2y, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(j3x, j3y, b3x, b3y, stroke=p["stroke"], sw=1.4, role="contour"))
        # Arp2/3 complexes at each 70-degree branch junction
        for jx, jy in [(j1x, j1y), (j2x, j2y), (j3x, j3y)]:
            els.append(circle(jx, jy, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(jx, jy, 2.3, fill=p["tint"], stroke="none"))
        # Barbed-end capping beads
        for ex, ey in [(m_x1, m_y1), (b1x, b1y), (b2x, b2y), (b3x, b3y)]:
            els.append(circle(ex, ey, 3.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "filopodium":
        # Finger-like plasma membrane protrusion filled with crosslinked parallel actin bundle
        els.append(
            path(
                "M 20 104 L 46 104 C 50 104 52 96 52 84 L 52 32 C 52 20 76 20 76 32 "
                "L 76 84 C 76 96 78 104 82 104 L 108 104",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        for ax in (58, 64, 70):
            els.append(line(ax, 30, ax, 102, stroke=p["stroke"], sw=1.3, role="contour"))
        # Fascin crosslink rungs
        for fy in (42, 56, 70, 84):
            els.append(line(57, fy, 71, fy, stroke=p["base"], sw=1.5, role="detail"))
        # Formin / tip complex
        els.append(circle(64, 29, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    if variant == "septin_ring":
        # Septin hetero-octamer hourglass / cytokinetic diffusion-barrier collar
        els.append(ellipse(64, 64, 38, 18, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 24, 10, fill="#FFFFFF", stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
        for i in range(10):
            a = math.radians(i * 36.0)
            sx = 64 + 31 * math.cos(a)
            sy = 64 + 14 * math.sin(a)
            els.append(circle(sx, sy, 3.8, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Stress fiber / intermediate filament rope / cortical spectrin mesh
    n_strands = int(cfg.get("strands", 4))
    for i in range(n_strands):
        yi = 34 + i * (60.0 / max(1, n_strands - 1))
        els.append(line(20, yi, 108, yi, stroke=p["stroke"], sw=1.5, role="contour"))
        for j in range(5):
            xj = 28 + j * 18
            els.append(rect(xj - 4, yi - 2.6, 8, 5.2, rx=2.4, fill=p["base"] if (i + j) % 2 == 0 else p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Crosslinkers (alpha-actinin / plectin)
    for cx in (44, 64, 84):
        els.append(line(cx, 34, cx, 94, stroke=p["shade"], sw=1.3, role="detail"))
    return els


def render_microtubule_motor(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 11: Microtubules & Molecular Motors (MT lattice, catastrophe, Kinesin, Dynein, Myosin)."""
    els: List[str] = []
    if variant == "mt_catastrophe":
        # Peeling protofilaments at depolymerizing plus-end
        els.append(rect(20, 50, 56, 28, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for dy in (56, 64, 72):
            els.append(line(20, dy, 76, dy, stroke=p["stroke"], sw=1.0, role="detail"))
        # Curving ram's-horn peeling protofilaments
        els.append(path("M 76 52 C 90 50 98 38 94 26", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 76 58 C 94 56 106 46 106 34", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 76 70 C 94 72 106 82 106 94", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 76 76 C 90 78 98 90 94 102", stroke=p["stroke"], sw=1.5, role="contour"))
        for bx, by in [(94, 26), (106, 34), (106, 94), (94, 102)]:
            els.append(circle(bx, by, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "kinesin":
        # Microtubule track + two-headed walking Kinesin + cargo vesicle
        els.append(rect(18, 86, 92, 16, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for tx in range(26, 106, 12):
            els.append(circle(tx, 94, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Motor heads on track
        els.append(ellipse(52, 82, 7.5, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(74, 82, 7.5, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Coiled-coil stalk
        els.append(line(54, 77, 64, 54, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(72, 77, 64, 54, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(64, 54, 64, 42, stroke=p["stroke"], sw=1.6, role="contour"))
        # Cargo vesicle
        els.append(circle(64, 30, 13, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 30, 6, fill=p["tint"], stroke="none"))
        return els

    if variant == "dynein":
        # Microtubule track + twin AAA+ ring cytoplasmic Dynein heavy chains + dynactin
        els.append(rect(18, 88, 92, 14, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Twin AAA+ motor rings
        els.append(circle(48, 66, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(48, 66, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(78, 66, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(78, 66, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Stalks to MT binding domains
        els.append(line(48, 77, 44, 88, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(78, 77, 82, 88, stroke=p["stroke"], sw=1.4, role="contour"))
        # Tail + dynactin rod
        els.append(line(48, 55, 63, 38, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(78, 55, 63, 38, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(40, 26, 46, 12, rx=6, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        return els

    if variant == "myosin":
        # Bipolar Myosin II thick filament with opposing lever-arm heads on actin
        els.append(line(20, 32, 108, 32, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(20, 96, 108, 96, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(24, 59, 80, 10, rx=5, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        for mx in (32, 46, 82, 96):
            els.append(line(mx, 59, mx + (-4 if mx < 64 else 4), 40, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(mx + (-4 if mx < 64 else 4), 38, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(mx, 69, mx + (-4 if mx < 64 else 4), 88, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(mx + (-4 if mx < 64 else 4), 90, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Default: Hollow 13-protofilament microtubule cylinder with alpha/beta tubulin dimers & minus(-)/plus(+) polarity
    els.append(rect(22, 46, 84, 36, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(ellipse(24, 64, 6, 18, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(ellipse(24, 64, 3.0, 11.5, fill="#FFFFFF", stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
    for row in range(3):
        y = 54 + row * 10
        for col in range(6):
            x = 36 + col * 12
            els.append(circle(x, y, 4.2, fill=p["base"] if (row + col) % 2 == 0 else p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Minus (-) polarity marker at left end and Plus (+) polarity marker at right end
    els.append(line(20, 36, 28, 36, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(98, 36, 106, 36, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(102, 32, 102, 40, stroke=p["stroke"], sw=1.4, role="contour"))
    return els


def render_centrosome_kinetochore(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 12: Centrosomes, Centrioles, Kinetochores, and MTOC Asters."""
    els: List[str] = []
    if variant == "kinetochore":
        # Mitotic chromosome + trilaminar kinetochore plates + k-fiber microtubules
        els.append(rect(52, 22, 10, 84, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(66, 22, 10, 84, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Centromere constriction + trilaminar plates
        els.append(rect(46, 52, 6, 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(76, 52, 6, 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Attached k-fiber microtubules
        for dy in (-7, 0, 7):
            els.append(line(18, 64 + dy, 46, 64 + dy, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(82, 64 + dy, 110, 64 + dy, stroke=p["stroke"], sw=1.3, role="contour"))
        return els

    if variant == "centriole_cross":
        # 9-fold microtubule triplet cartwheel barrel cross-section
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 7, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for i in range(9):
            a = math.radians(i * 40.0 - 90)
            els.append(line(64 + 7 * math.cos(a), 64 + 7 * math.sin(a), 64 + 24 * math.cos(a), 64 + 24 * math.sin(a), stroke=p["stroke"], sw=1.0, role="detail"))
            # Triplet blade
            for k in (-1, 0, 1):
                ak = a + k * 0.14
                rk = 25 + k * 2.5
                els.append(circle(64 + rk * math.cos(ak), 64 + rk * math.sin(ak), 2.7, fill=p["base"] if k == 0 else p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Orthogonal mother/daughter centriole pair in PCM cloud with radiating aster MTs
    els.append(
        path(
            "M 38 64 A 26 26 0 1 0 90 64 A 26 26 0 1 0 38 64 Z",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.2,
            role="detail",
            dash="3 2",
        )
    )
    # Radiating aster microtubules
    n_rays = int(cfg.get("rays", 12))
    for i in range(n_rays):
        a = math.radians(i * 360.0 / n_rays)
        els.append(line(64 + 26 * math.cos(a), 64 + 26 * math.sin(a), 64 + 46 * math.cos(a), 64 + 46 * math.sin(a), stroke=p["stroke"], sw=1.2, role="contour"))
    # Mother & daughter orthogonal barrels
    els.append(rect(46, 54, 24, 12, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(62, 56, 12, 24, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    if cfg.get("duplicating"):
        # Small nascent procentrioles budding orthogonally
        els.append(rect(44, 42, 8, 11, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(74, 70, 11, 8, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def render_cilium_axoneme(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 13: Cilia, Flagella, 9+2/9+0 Axonemes, IFT Trains, Microvilli & Stereocilia."""
    els: List[str] = []
    if variant in ("axoneme_9_2", "axoneme_9_0"):
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        dynein_cmds: List[str] = []
        for i in range(9):
            a = math.radians(i * 40.0 - 90)
            cx1 = 64 + 26 * math.cos(a)
            cy1 = 64 + 26 * math.sin(a)
            cx2 = 64 + 26 * math.cos(a + 0.16)
            cy2 = 64 + 26 * math.sin(a + 0.16)
            els.append(circle(cx1, cy1, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(cx2, cy2, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
            if variant == "axoneme_9_2":
                # Radial spoke to central pair sheath
                els.append(line(64 + 11 * math.cos(a), 64 + 11 * math.sin(a), 64 + 21 * math.cos(a), 64 + 21 * math.sin(a), stroke=p["stroke"], sw=1.0, role="detail"))
                # Outer & inner dynein arms projecting from A-tubule toward previous/adjacent doublet
                a_arm = a - 0.20
                ox0, oy0 = 64 + 29.0 * math.cos(a - 0.04), 64 + 29.0 * math.sin(a - 0.04)
                ox1, oy1 = 64 + 31.5 * math.cos(a_arm), 64 + 31.5 * math.sin(a_arm)
                ix0, iy0 = 64 + 23.0 * math.cos(a - 0.04), 64 + 23.0 * math.sin(a - 0.04)
                ix1, iy1 = 64 + 22.0 * math.cos(a_arm), 64 + 22.0 * math.sin(a_arm)
                dynein_cmds.append(f"M {fmt(ox0)} {fmt(oy0)} L {fmt(ox1)} {fmt(oy1)} M {fmt(ix0)} {fmt(iy0)} L {fmt(ix1)} {fmt(iy1)}")
        if variant == "axoneme_9_2":
            els.append(path(" ".join(dynein_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(ellipse(64, 64, 11.0, 7.2, fill="none", stroke=p["base"], sw=1.0, role="detail"))
            els.append(circle(59, 64, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(69, 64, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    if variant == "stereocilia":
        # Staircase-graded hair-cell stereocilia bundle with tip links
        els.append(rect(18, 94, 92, 14, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        heights = [26, 38, 52, 66, 76]
        xs = [28, 44, 60, 76, 94]
        for i, (x, h) in enumerate(zip(xs, heights)):
            y = 94 - h
            els.append(rect(x - 4.5, y, 9, h + 2, rx=4.5, fill=p["base"] if i < 4 else p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            if i > 0:
                # Tip link to taller neighbor
                els.append(line(xs[i - 1] + 2, 94 - heights[i - 1] + 2, x - 4.5, 94 - heights[i - 1] - 4, stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    if variant == "microvilli":
        # Uniform apical brush-border microvilli with actin cores & terminal web
        els.append(rect(18, 84, 92, 22, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(22, 92, 106, 92, stroke=p["shade"], sw=1.6, role="detail"))
        for i in range(5):
            x = 28 + i * 18
            els.append(rect(x - 5.5, 28, 11, 58, rx=5.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(x, 34, x, 92, stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Longitudinal primary / motile cilium emerging from basal body with transition zone & IFT trains
    els.append(
        path(
            "M 20 88 L 48 88 C 52 88 52 82 52 76 L 52 28 C 52 18 76 18 76 28 "
            "L 76 76 C 76 82 76 88 80 88 L 108 88",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.5,
            role="contour",
        )
    )
    # Axoneme doublet tracks
    els.append(line(59, 26, 59, 86, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(69, 26, 69, 86, stroke=p["stroke"], sw=1.4, role="contour"))
    # Basal body barrel + transition zone Y-links
    els.append(rect(54, 88, 20, 18, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(52, 76, 24, 7, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    # IFT trains moving along axoneme
    for ty in (38, 52, 64):
        els.append(rect(70, ty, 5.5, 9, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(52.5, ty + 4, 5.5, 9, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_polarity_cell(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 14: Epithelial Apical-Basal Polarity & Planar Cell Polarity (PCP)."""
    els: List[str] = []
    if variant == "pcp_hex":
        # Hexagonal epithelial sheet with asymmetric Vangl/Frizzled crescent domains
        centers = [(44, 46), (84, 46), (64, 80)]
        for cx, cy in centers:
            pts = regular_polygon_pts(cx, cy, 22, 6, rot_deg=0)
            els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            # Asymmetric polarity crescent on right edge + oriented hair
            els.append(path(f"M {fmt(cx + 10)} {fmt(cy - 14)} L {fmt(cx + 19)} {fmt(cy)} L {fmt(cx + 10)} {fmt(cy + 14)}", stroke=p["shade"], sw=1.6, role="contour"))
            els.append(line(cx - 8, cy, cx + 10, cy, stroke=p["stroke"], sw=1.3, role="detail"))
            els.append(circle(cx + 10, cy, 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Columnar epithelial cell with distinct apical, lateral, and basal polarity zones
    els.append(rect(34, 30, 60, 64, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Apical Par3/aPKC cap + microvilli bumps
    els.append(rect(34, 24, 60, 12, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    for mx in (42, 53, 64, 75, 86):
        els.append(line(mx, 18, mx, 24, stroke=p["stroke"], sw=1.3, role="contour"))
    # Lateral junctional complexes (Scribble/Dlg)
    els.append(rect(28, 44, 7, 34, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(93, 44, 7, 34, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Basal lamina + integrin anchors
    els.append(rect(20, 100, 88, 8, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    for bx in (44, 64, 84):
        els.append(line(bx, 94, bx, 100, stroke=p["stroke"], sw=1.4, role="contour"))
    # Polarized nucleus & apical Golgi
    els.append(ellipse(64, 74, 15, 11, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(path("M 50 50 Q 64 56 78 50", stroke=p["stroke"], sw=1.4, role="detail"))
    els.append(path("M 52 44 Q 64 49 76 44", stroke=p["stroke"], sw=1.2, role="detail"))
    return els


def render_endocytosis_pit(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 15: Endocytosis & Membrane Domains — Clathrin pit, Caveola, Lipid raft, Macropinocytosis."""
    els: List[str] = []
    if variant == "lipid_raft":
        # Thickened cholesterol/sphingolipid microdomain embedded in thinner fluid bilayer
        els.extend(
            lipid_bilayer(
                18.0,
                110.0,
                64.0,
                5.0,
                p,
                head_r=2.0,
                pitch_factor=1.18,
                draw_tails=True,
                gap_ranges=[(42.0, 86.0)],
                max_heads_per_leaflet=14,
            )
        )
        # Thickened ordered raft domain
        els.append(rect(42, 54, 44, 20, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        for rx in (49, 59, 69, 79):
            els.append(line(rx, 56, rx, 72, stroke=p["tint"], sw=1.4, role="detail"))
        # GPI-anchored proteins on outer leaflet
        for gx in (52, 64, 76):
            els.append(line(gx, 54, gx, 40, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(gx, 35, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    if variant == "caveola":
        # Flask-shaped omega caveola invagination lined with caveolin/cavin striations
        els.append(
            path(
                "M 18 40 L 52 40 C 52 52 40 58 40 74 C 40 92 52 100 64 100 "
                "C 76 100 88 92 88 74 C 88 58 76 52 76 40 L 110 40",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Caveolin hairpin ridges around bulb
        for ang_d in range(-20, 210, 28):
            a = math.radians(ang_d)
            x1, y1 = 64 + 24 * math.cos(a), 74 + 24 * math.sin(a)
            x2, y2 = 64 + 30 * math.cos(a), 74 + 30 * math.sin(a)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.4, role="contour"))
        # Neck EHD2 collar
        els.append(rect(48, 44, 32, 6, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    # Clathrin-coated pit / scission / macropinocytic cup
    els.append(
        path(
            "M 18 42 L 46 42 C 44 58 38 66 42 80 C 46 94 82 94 86 80 C 90 66 84 58 82 42 L 110 42",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.5,
            role="contour",
        )
    )
    # Outer clathrin polygonal lattice cage
    cage_pts = [(36, 56), (34, 76), (46, 94), (64, 100), (82, 94), (94, 76), (92, 56)]
    els.append(polyline(cage_pts, stroke=p["stroke"], sw=1.5, role="contour"))
    for cx, cy in cage_pts:
        els.append(circle(cx, cy, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Dynamin scission collar at neck
    if cfg.get("dynamin", True):
        els.append(rect(44, 43, 40, 7, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Receptor-bound cargo inside pit
    for cx, cy in [(56, 70), (72, 70), (64, 80)]:
        els.append(circle(cx, cy, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_cell_junction(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 16: Cell-Cell & Cell-ECM Junctions (Tight, Adherens, Desmosome, Gap, Focal Adhesion, Invadopodium)."""
    els: List[str] = []
    if variant == "focal_adhesion":
        # ECM fiber mat at bottom + transmembrane integrins + talin/vinculin plaque + actin stress fiber
        els.append(rect(18, 92, 92, 14, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(22, 99, 106, 99, stroke=p["shade"], sw=1.3, role="detail", dash="6 3"))
        # Plasma membrane
        els.append(rect(18, 70, 92, 9, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Integrin heterodimers bridging membrane to ECM
        for ix in (38, 56, 74, 90):
            els.append(rect(ix - 3, 66, 6, 26, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Cytoplasmic focal adhesion plaque + diagonal stress fiber
        els.append(ellipse(64, 58, 28, 8, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(48, 54, 24, 24, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(64, 52, 42, 22, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(80, 54, 62, 22, stroke=p["stroke"], sw=1.6, role="contour"))
        return els

    # Two apposed vertical cell membranes (left cell x=42, right cell x=86)
    els.append(rect(26, 20, 14, 88, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(88, 20, 14, 88, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    if variant == "tight":
        # Apicalmost kissing-point claudin/occludin sealing strands pinching paracellular space at top
        for ky in (26, 38, 50, 62):
            els.append(path(f"M 40 {fmt(ky)} Q 64 {fmt(ky - 4)} 88 {fmt(ky)}", stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, ky - 2, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(40, ky, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(circle(88, ky, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif variant == "gap":
        # Two docked hexameric connexon hemichannel pairs (6 connexin subunits per connexon) across adjacent plasma membranes
        for gy in (44, 84):
            # Left & right connexon barrels spanning each membrane into intercellular cleft
            els.append(rect(36, gy - 8, 25, 16, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(67, gy - 8, 25, 16, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            # Open continuous aqueous pore through docked connexons
            els.append(line(32, gy, 96, gy, stroke=p["stroke"], sw=1.3, role="detail", dash="3 2"))
            # 6 connexin subunits arranged in hexameric ring on each docked connexon hemichannel
            for cx_h in (55.5, 72.5):
                for k in range(6):
                    ang = math.radians(k * 60.0 + 30.0)
                    sx = cx_h + 3.6 * math.cos(ang)
                    sy = gy + 7.2 * math.sin(ang)
                    els.append(circle(sx, sy, 2.2, fill=p["base"] if k % 2 == 0 else p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif variant == "desmosome":
        # Thick electron-dense cytoplasmic plaques + desmoglein midline + keratin IF loops
        els.append(rect(38, 36, 9, 56, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(81, 36, 9, 56, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 34, 64, 94, stroke=p["stroke"], sw=1.4, role="detail", dash="3 2"))
        for dy in (44, 58, 72, 86):
            els.append(line(47, dy, 81, dy, stroke=p["stroke"], sw=1.3, role="contour"))
        # Keratin intermediate filament loops anchoring plaques
        els.append(path("M 20 34 C 34 44 34 84 20 94", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 108 34 C 94 44 94 84 108 94", stroke=p["stroke"], sw=1.4, role="contour"))
    else:
        # Adherens junction (cadherin zipper + catenin + actin belt)
        for ay in (38, 54, 70, 86):
            els.append(line(40, ay, 60, ay, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(line(68, ay, 88, ay, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, ay, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(34, 34, 6, 58, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(88, 34, 6, 58, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_mitosis_stage(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 17: Cell Cycle & Mitosis/Meiosis stages — prophase to cytokinesis, midbody, asymmetric."""
    els: List[str] = []
    if variant == "cytokinesis":
        # Pinching figure-eight dividing cell with actomyosin contractile ring
        els.append(
            path(
                "M 20 64 C 20 40 42 32 54 44 C 60 50 68 50 74 44 C 86 32 108 40 108 64 "
                "C 108 88 86 96 74 84 C 68 78 60 78 54 84 C 42 96 20 88 20 64 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Reforming daughter nuclei
        els.append(circle(38, 64, 12, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(90, 64, 12, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Actomyosin contractile ring collar
        els.append(rect(60, 42, 8, 44, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Central spindle overlap & kinetochore remnant ticks
        els.append(line(50, 60, 78, 60, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(50, 68, 78, 68, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(38, 64, 4.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(90, 64, 4.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if variant == "midbody":
        # Intercellular bridge with dense Flemming body & ESCRT-III abscission spirals
        els.append(ellipse(28, 64, 12, 26, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(100, 64, 12, 26, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(38, 56, 52, 16, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(58, 52, 12, 24, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        for dy in (-4, 0, 4):
            els.append(line(36, 64 + dy, 92, 64 + dy, stroke=p["stroke"], sw=1.0, role="detail"))
        # ESCRT-III abscission rings
        els.append(line(48, 53, 48, 75, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(80, 53, 80, 75, stroke=p["stroke"], sw=1.5, role="contour"))
        return els

    if variant == "chiasmata":
        # Meiotic homologous bivalent with crossover chiasma
        els.append(path("M 26 32 C 46 32 54 64 64 64 C 74 64 82 96 102 96", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 26 42 C 44 42 52 72 64 72 C 76 72 84 86 102 86", stroke=p["base"], sw=1.6, role="contour"))
        els.append(path("M 26 96 C 46 96 54 64 64 64 C 74 64 82 32 102 32", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 26 86 C 44 86 52 56 64 56 C 76 56 84 42 102 42", stroke=p["shade"], sw=1.6, role="contour"))
        # Crossover recombination nodule
        els.append(circle(64, 64, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 3.0, fill=p["shade"], stroke="none"))
        # Centromeres
        els.append(circle(36, 37, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(36, 91, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Elliptical dividing cell with bipolar spindle
    els.append(ellipse(64, 64, 44, 34, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Two spindle poles
    els.append(circle(28, 64, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(100, 64, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))

    if variant == "metaphase":
        # Spindle fibers to aligned metaphase plate
        for cy in (46, 58, 70, 82):
            els.append(line(32, 64, 60, cy, stroke=p["base"], sw=1.1, role="detail"))
            els.append(line(96, 64, 68, cy, stroke=p["base"], sw=1.1, role="detail"))
            els.extend(_x_chromosome(p, 64, cy, h=9, w=5.5))
    elif variant == "anaphase":
        # Separating V-shaped sister chromatids pulled to poles
        for cy in (48, 64, 80):
            els.append(line(32, 64, 48, cy, stroke=p["base"], sw=1.1, role="detail"))
            els.append(line(96, 64, 80, cy, stroke=p["base"], sw=1.1, role="detail"))
            els.append(polyline([(54, cy - 5), (47, cy), (54, cy + 5)], stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(polyline([(74, cy - 5), (81, cy), (74, cy + 5)], stroke=p["stroke"], sw=1.5, role="contour"))
    elif variant == "asymmetric":
        # Asymmetric polarity crescent on left pole + offset spindle + fate determinants
        els.append(path("M 30 38 C 18 52 18 76 30 90", stroke=p["shade"], sw=1.6, role="contour"))
        els.append(circle(44, 64, 12, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(86, 64, 7, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(56, 64, 79, 64, stroke=p["stroke"], sw=1.2, role="detail", dash="3 2"))
        els.append(circle(26, 52, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(26, 76, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        # Prophase / Prometaphase condensing chromosomes inside broken NE
        els.append(
            path(
                "M 40 64 A 24 24 0 1 0 88 64 A 24 24 0 1 0 40 64 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.2,
                role="detail",
                dash="5 3",
            )
        )
        for cx, cy, ang in [(54, 56, 20), (74, 58, -25), (60, 74, 15), (72, 72, -10)]:
            els.extend(_x_chromosome(p, cx, cy, h=11, w=6, angle_deg=ang))
    return els


def render_contact_site(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 18: Organelle Membrane Contact Sites (ER-Mito MAM, ER-PM, LD-Mito, Lyso-Perox, ER-Golgi)."""
    els: List[str] = []
    # Left organelle + Right organelle + Molecular tether bridges across narrow cleft
    if variant == "er_mito":
        # ER sheet on left + Mitochondrion on right + IP3R-GRP75-VDAC tethers
        els.append(rect(18, 26, 26, 76, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(86, 64, 22, 34, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(86, 64, 15, 26, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        for cy in (46, 64, 82):
            els.append(line(76, cy, 96, cy, stroke=p["tint"], sw=1.4, role="detail"))
    elif variant == "er_pm":
        # Cortical ER tubule tethered to plasma membrane (STIM1-Orai1)
        els.append(rect(18, 22, 14, 84, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(62, 30, 44, 68, rx=14, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(72, 42, 24, 44, rx=8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif variant == "ld_mito":
        # Neutral lipid droplet docked to mitochondrion
        els.append(circle(40, 64, 22, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(40, 64, 15, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(90, 64, 18, 30, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour"))
        for cy in (50, 64, 78):
            els.append(line(80, cy, 100, cy, stroke=p["tint"], sw=1.3, role="detail"))
    else:
        # Generic two-organelle contact site (Lyso-Perox / ER-Endosome / ER-Golgi)
        els.append(circle(38, 64, 22, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(38, 64, 11, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(90, 64, 22, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(90, 64, 10, 4, rot_deg=45), fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Molecular tether bridges across cleft
    n_tethers = int(cfg.get("tethers", 3))
    x_l = float(cfg.get("x_l", 44.0))
    x_r = float(cfg.get("x_r", 64.0))
    for i in range(n_tethers):
        ty = 44 + i * (40.0 / max(1, n_tethers - 1))
        els.append(line(x_l, ty, x_r, ty, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle((x_l + x_r) / 2, ty, 3.4, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_lipid_droplet_proteasome(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 19: Lipid Droplets (monolayer + perilipin + ER budding) & 26S/20S Proteasomes."""
    els: List[str] = []
    if variant == "proteasome":
        # 26S Proteasome: 4 stacked 20S barrel rings + subunit ticks + 19S regulatory caps
        for i, ry in enumerate((48, 58, 68, 78)):
            fl = p["base"] if i in (0, 3) else p["shade"]
            els.append(rect(44, ry, 40, 9, rx=4, fill=fl, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(54, ry + 4.5, 1.8, fill=p["tint"], stroke="none"))
            els.append(circle(74, ry + 4.5, 1.8, fill=p["tint"], stroke="none"))
        # 19S regulatory caps (top & bottom)
        if cfg.get("caps", 2) >= 1:
            els.append(path("M 42 46 C 40 28 52 22 64 26 C 76 22 88 28 86 46 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, 34, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        if cfg.get("caps", 2) >= 2:
            els.append(path("M 42 89 C 40 105 52 108 64 104 C 76 108 88 105 86 89 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        return els

    if variant == "ld_budding":
        # Neutral lipid lens budding out of ER bilayer leaflet
        els.extend(
            lipid_bilayer(
                18.0,
                110.0,
                82.0,
                5.0,
                p,
                head_r=2.0,
                pitch_factor=1.18,
                draw_tails=True,
                gap_ranges=[(50.0, 78.0)],
                max_heads_per_leaflet=14,
            )
        )
        els.append(circle(64, 52, 26, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 52, 18, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Neutral lipid (TAG/CE) core inclusions inside budding droplet
        for cx, cy, cr in [(57, 47, 4.5), (71, 49, 4.0), (63, 59, 4.2)]:
            els.append(circle(cx, cy, cr, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Seipin collar at ER-LD neck
        els.append(rect(52, 73, 24, 7, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    # Mature monolayer-bounded Lipid Droplet with perilipin coat proteins & TAG/CE core
    r = float(cfg.get("r", 34.0))
    els.append(circle(64, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, r - 6, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Internal neutral lipid droplets / cholesteryl ester striations
    for cx, cy, cr in [(54, 56, 6.5), (74, 58, 5.5), (62, 74, 7.0), (76, 72, 4.0)]:
        els.append(circle(cx, cy, cr, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Perilipin coat proteins docked on monolayer
    n_coat = int(cfg.get("coat", 8))
    for i in range(n_coat):
        a = math.radians(i * 360.0 / n_coat)
        els.append(circle(64 + (r + 1.5) * math.cos(a), 64 + (r + 1.5) * math.sin(a), 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_specialized_organelle(p: Palette, variant: str, cfg: Dict[str, Any]) -> List[str]:
    """Archetype 20: Specialized Organelles — Chloroplast/Plastid, Synaptic Bouton, Acrosome, Contractile Vacuole."""
    els: List[str] = []
    if variant == "chloroplast":
        # Double-membrane plastid with stacked thylakoid grana & stroma lamellae
        els.append(ellipse(64, 64, 46, 30, fill=p["shade"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 40, 24, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Stroma lamellae connecting grana
        els.append(line(32, 60, 96, 60, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(36, 68, 92, 68, stroke=p["stroke"], sw=1.2, role="detail"))
        # 3 thylakoid grana stacks
        for gx, n_s in [(40, 4), (64, 5), (88, 4)]:
            for k in range(n_s):
                gy = 64 - (n_s * 5.2) / 2 + k * 5.2
                els.append(rect(gx - 8, gy, 16, 4.2, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if variant == "synaptic_bouton":
        # Presynaptic terminal with active zone + clustered synaptic vesicles + cleft
        els.append(
            path(
                "M 46 20 L 46 38 C 28 46 24 68 32 82 C 38 92 90 92 96 82 "
                "C 104 68 100 46 82 38 L 82 20 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Active zone electron-dense bar
        els.append(rect(42, 86, 44, 6, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Postsynaptic density membrane below cleft
        els.append(rect(24, 100, 80, 8, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Docked & reserve synaptic vesicles
        for vx, vy in [(48, 76), (64, 76), (80, 76), (54, 62), (72, 62), (64, 48)]:
            els.append(circle(vx, vy, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(circle(vx, vy, 1.8, fill=p["tint"], stroke="none"))
        return els

    if variant == "acrosome":
        # Sperm head nucleus capped by crescent acrosome vesicle + flagellar midpiece
        els.append(ellipse(64, 66, 22, 30, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Acrosomal cap over anterior 2/3
        els.append(
            path(
                "M 42 62 C 42 36 52 24 64 24 C 76 24 86 36 86 62 "
                "C 78 52 50 52 42 62 Z",
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Condensed chromatin nucleus + acrosomal enzyme granules + midpiece
        els.append(ellipse(64, 72, 14, 18, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        for gx, gy in [(56, 38), (64, 34), (72, 38), (64, 44)]:
            els.append(circle(gx, gy, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Neck & midpiece start
        els.append(rect(58, 96, 12, 12, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        return els

    # Contractile vacuole / stellate osmoregulatory organelle / amyloplast
    if variant == "amyloplast":
        els.append(ellipse(64, 64, 42, 32, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 36, 26, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        for sx, sy, srx, sry in [(46, 58, 12, 10), (76, 56, 14, 11), (62, 76, 13, 9)]:
            els.append(ellipse(sx, sy, srx, sry, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(sx, sy, srx * 0.5, sry * 0.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Stellate contractile vacuole with radiating collecting canals
    n_canals = int(cfg.get("canals", 6))
    for i in range(n_canals):
        a = math.radians(i * 360.0 / n_canals)
        x1, y1 = 64 + 16 * math.cos(a), 64 + 16 * math.sin(a)
        x2, y2 = 64 + 42 * math.cos(a), 64 + 42 * math.sin(a)
        els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64 + 34 * math.cos(a), 64 + 34 * math.sin(a), 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(64, 64, 20, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 64, 10, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


RENDERERS: Dict[str, Callable[[Palette, str, Dict[str, Any]], List[str]]] = {
    "mitochondrion": render_mitochondrion,
    "membrane_complex": render_membrane_complex,
    "er_network": render_er_network,
    "golgi_stack": render_golgi_stack,
    "vesicle_compartment": render_vesicle_compartment,
    "autophagy_cup": render_autophagy_cup,
    "nucleus_envelope": render_nucleus_envelope,
    "nuclear_pore_top": render_nuclear_pore_top,
    "condensate_body": render_condensate_body,
    "filament_network": render_filament_network,
    "microtubule_motor": render_microtubule_motor,
    "centrosome_kinetochore": render_centrosome_kinetochore,
    "cilium_axoneme": render_cilium_axoneme,
    "polarity_cell": render_polarity_cell,
    "endocytosis_pit": render_endocytosis_pit,
    "cell_junction": render_cell_junction,
    "mitosis_stage": render_mitosis_stage,
    "contact_site": render_contact_site,
    "lipid_droplet_proteasome": render_lipid_droplet_proteasome,
    "specialized_organelle": render_specialized_organelle,
}


def apply_structural_signature(els: List[str], p: Palette, sig: Dict[str, Any]) -> List[str]:
    """Add clean domain-meaningful structural modifiers (markers, polarity ticks, cargo, pores)
    while strictly keeping painted bounds inside [14, 114] and avoiding visual clutter."""
    out = list(els)
    badge = sig.get("badge")
    if badge == "atp_burst":
        # Small ATP/energy star ticks in upper-right safe corner
        for dx, dy in [(98, 22), (104, 28), (94, 28)]:
            out.append(circle(dx, dy, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "ca_flux":
        # Ca2+ ion flux beads entering
        for dx, dy in [(22, 24), (28, 30), (22, 36)]:
            out.append(circle(dx, dy, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "ub_chain":
        # Polyubiquitin tag chain
        for k in range(3):
            out.append(circle(100, 22 + k * 7, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "phospho":
        # Phosphorylation / activation satellite beads
        for dx, dy in [(24, 24), (104, 24)]:
            out.append(circle(dx, dy, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif badge == "arrow_up":
        out.append(polyline([(98, 30), (102, 22), (106, 30)], stroke=p["stroke"], sw=1.3, role="detail"))
        out.append(line(102, 22, 102, 36, stroke=p["stroke"], sw=1.3, role="detail"))
    elif badge == "arrow_down":
        out.append(polyline([(98, 98), (102, 106), (106, 98)], stroke=p["stroke"], sw=1.3, role="detail"))
        out.append(line(102, 92, 102, 106, stroke=p["stroke"], sw=1.3, role="detail"))
    elif badge == "arrow_right":
        out.append(polyline([(98, 22), (106, 26), (98, 30)], stroke=p["stroke"], sw=1.3, role="detail"))
        out.append(line(92, 26, 106, 26, stroke=p["stroke"], sw=1.3, role="detail"))
    elif badge == "arrow_bi":
        out.append(line(92, 24, 106, 24, stroke=p["stroke"], sw=1.2, role="detail"))
        out.append(line(92, 30, 106, 30, stroke=p["stroke"], sw=1.2, role="detail"))
        out.append(circle(106, 24, 1.8, fill=p["shade"], stroke="none"))
        out.append(circle(92, 30, 1.8, fill=p["base"], stroke="none"))
    elif badge == "stress_burst":
        for dx, dy in [(22, 22), (28, 20), (20, 28)]:
            out.append(circle(dx, dy, 2.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "gtp_cap":
        for k in range(3):
            out.append(rect(92 + k * 5, 22, 3.5, 6, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "cargo_dots":
        for dx, dy in [(22, 100), (29, 104), (36, 100)]:
            out.append(circle(dx, dy, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif badge == "membrane_anchor":
        out.append(line(20, 106, 46, 106, stroke=p["stroke"], sw=1.4, role="detail", dash="4 2"))
    return out


# ---------------------------------------------------------------------------
# Declarative Batch Catalogs: Batches 27..31 (250 icons)
# Tuple format: (slug, title, category, palette, renderer, variant, cfg, tags, brief)
# ---------------------------------------------------------------------------

BATCH_SPECS: List[Tuple[str, str, List[Tuple[str, str, str, str, str, str, Dict[str, Any], List[str], str]]]] = [
    (
        "eb27_mitochondria_bioenergetics",
        "Mitochondria, Cristae & Bioenergetics",
        [
            ("mito_lamellar_cutaway", "Mitochondrion lamellar cristae", "organelles", "terracotta", "mitochondrion", "cutaway", {"cristae": 5, "rx": 46, "ry": 27, "dots": 3}, ["mitochondria", "cristae", "bioenergetics"], "Bean-shaped mitochondrion cutaway with five lamellar cristae."),
            ("mito_tubular_cristae", "Mitochondrion tubular cristae", "organelles", "terracotta", "mitochondrion", "tubular", {"cristae": 5, "rx": 45, "ry": 28, "dots": 2}, ["mitochondria", "tubular", "steroidogenic"], "Mitochondrion cutaway with circular tubular cristae profiles."),
            ("mito_swollen_megamito", "Swollen megamitochondrion", "organelles", "muted_ochre", "mitochondrion", "cutaway", {"cristae": 3, "rx": 44, "ry": 34, "arch": 2, "dots": 4}, ["mitochondria", "swollen", "mptp"], "Dilated round mitochondrion with sparse retracted cristae."),
            ("mito_condensed_orthodox", "Condensed high-respiration mitochondrion", "organelles", "terracotta", "mitochondrion", "cutaway", {"cristae": 6, "rx": 47, "ry": 25, "crista_w": 4.2, "dots": 2}, ["mitochondria", "oxphos", "cristae"], "Tightly packed six-cristae mitochondrion in high-respiration state."),
            ("mito_cristae_junction_micos", "MICOS cristae junction", "organelles", "terracotta", "mitochondrion", "junction", {"cristae": 4, "rx": 46, "ry": 27, "dots": 3}, ["micos", "cristae-junction", "mitochondria"], "Mitochondrial inner membrane with MICOS collar complexes at cristae necks."),
            ("mito_fission_drp1", "Mitochondrial fission Drp1 ring", "organelles", "terracotta", "mitochondrion", "fission", {"rings": 3}, ["fission", "drp1", "mitochondria"], "Dumbbell mitochondrion constricted by a central Drp1 oligomer ring."),
            ("mito_fission_er_marked", "ER-marked mitochondrial fission", "organelles", "sage_teal", "mitochondrion", "fission", {"rings": 2, "er_wrap": True}, ["fission", "er-mito", "drp1"], "Constricting mitochondrion wrapped by dashed ER tubule marking scission."),
            ("mito_fission_mid49_51", "MiD49/51 fission recruitment", "organelles", "slate_blue", "mitochondrion", "fission", {"rings": 4}, ["mid49", "mid51", "fission"], "Mitochondrial fission site with dense four-band adaptor collar."),
            ("mito_fusion_mfn1_2", "Mitochondrial outer fusion Mfn1/2", "organelles", "sage_teal", "mitochondrion", "fusion", {"neck_h": 14}, ["fusion", "mfn1", "mfn2"], "Two mitochondria tethered across a merging bridge by mitofusin dimers."),
            ("mito_fusion_opa1_inner", "Mitochondrial inner fusion OPA1", "organelles", "muted_ochre", "mitochondrion", "fusion", {"neck_h": 20}, ["fusion", "opa1", "inner-membrane"], "Broadly fused mitochondrial pair merging inner cristae via OPA1."),
            ("mito_hyper_fused_network", "Hyperfused mitochondrial reticulum", "organelles", "terracotta", "mitochondrion", "network", {"cristae": 4}, ["reticulum", "hyperfused", "mitochondria"], "Interconnected branched tubular mitochondrial network."),
            ("mito_stress_reticulum", "Stress-induced mitochondrial network", "organelles", "dusty_plum", "mitochondrion", "network", {"cristae": 3, "badge": "stress_burst"}, ["mitochondria", "stress", "network"], "Branched mitochondrial reticulum with cellular stress indicator ticks."),
            ("mito_fragmented_cluster", "Fragmented mitochondria cluster", "organelles", "terracotta", "mitochondrion", "fragmented", {"centers": [(40, 46, 16), (86, 48, 15), (62, 84, 17)]}, ["fragmentation", "fission", "mitochondria"], "Three spherical fragmented mitochondria following excessive fission."),
            ("mito_punctate_stress", "Punctate depolarized mitochondria", "organelles", "lab_graphite", "mitochondrion", "fragmented", {"centers": [(38, 42, 13), (86, 42, 13), (40, 84, 14), (86, 84, 13)]}, ["depolarized", "mitochondria", "stress"], "Four small rounded depolarized mitochondrial fragments."),
            ("mito_cytc_release", "Cytochrome c release MOMP", "organelles", "terracotta", "mitochondrion", "cyt_c", {"cristae": 4, "rx": 44, "ry": 25}, ["momp", "cytochrome-c", "apoptosis"], "Mitochondrion with outer membrane pore releasing cytochrome c spheres."),
            ("mito_bax_bak_pore", "BAX/BAK apoptotic pore", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"w_lobe": 16, "y_mem": 66, "badge": "arrow_up"}, ["bax", "bak", "momp"], "Outer mitochondrial membrane oligomer pore releasing apoptotic factors."),
            ("mito_ros_burst", "Mitochondrial ROS generation", "organelles", "muted_ochre", "mitochondrion", "ros", {"cristae": 4, "rx": 43, "ry": 24}, ["ros", "oxidative-stress", "mitochondria"], "Mitochondrion emitting radiating reactive oxygen species ticks."),
            ("mito_mtdna_plasmid", "Mitochondrial DNA nucleoid", "organelles", "dusty_plum", "mitochondrion", "mtdna_nucleoid", {"r": 34, "beads": 8}, ["mtdna", "nucleoid", "tfam"], "Circular double-stranded mtDNA ring with D-loop and TFAM beads."),
            ("mito_mtdna_polg_repl", "mtDNA replication Pol-gamma", "proteins-molecules", "slate_blue", "mitochondrion", "mtdna_nucleoid", {"r": 32, "beads": 6, "pol": True}, ["mtdna", "polg", "replication"], "Circular mtDNA nucleoid with central polymerase-gamma replication complex."),
            ("mito_mtdna_tfam_compact", "TFAM-compacted mtDNA nucleoid", "organelles", "sage_teal", "mitochondrion", "mtdna_nucleoid", {"r": 29, "beads": 10, "tilt": 18}, ["tfam", "mtdna", "packaging"], "Tightly packaged mtDNA ring studded with ten TFAM beads."),
            ("mito_oxphos_complex_i", "OXPHOS Complex I NADH dehydrogenase", "proteins-molecules", "slate_blue", "membrane_complex", "complex_i", {"y_mem": 46}, ["oxphos", "complex-i", "etc"], "L-shaped Complex I embedded in inner mitochondrial membrane with matrix-facing Fe-S arm."),
            ("mito_oxphos_complex_ii", "OXPHOS Complex II succinate dehydrogenase", "proteins-molecules", "sage_teal", "membrane_complex", "generic", {"y_mem": 70, "tm": 2}, ["oxphos", "complex-ii", "tca"], "Membrane-anchored Complex II with matrix catalytic head."),
            ("mito_oxphos_complex_iii", "OXPHOS Complex III bc1 dimer", "proteins-molecules", "terracotta", "membrane_complex", "dimer", {"y_mem": 66, "h_top": 28, "h_bot": 24}, ["oxphos", "complex-iii", "bc1"], "Symmetric Complex III cytochrome bc1 homodimer spanning inner membrane."),
            ("mito_oxphos_complex_iv", "OXPHOS Complex IV cytochrome oxidase", "proteins-molecules", "dusty_plum", "membrane_complex", "dimer", {"y_mem": 68, "h_top": 22, "h_bot": 18, "badge": "arrow_up"}, ["oxphos", "complex-iv", "cox"], "Cytochrome c oxidase dimer pumping protons across inner membrane."),
            ("mito_oxphos_complex_v", "OXPHOS Complex V ATP synthase", "proteins-molecules", "muted_ochre", "membrane_complex", "atp_synthase", {"y_mem": 44}, ["atp-synthase", "complex-v", "oxphos"], "F0F1 ATP synthase with membrane rotor, central stalk, stator, and matrix-facing F1 crown."),
            ("mito_atp_synthase_atp", "ATP synthase active synthesis", "proteins-molecules", "muted_ochre", "membrane_complex", "atp_synthase", {"y_mem": 44, "badge": "atp_burst"}, ["atp", "complex-v", "bioenergetics"], "Active F0F1 ATP synthase with matrix-facing F1 head generating ATP."),
            ("mito_respirasome_super", "OXPHOS respirasome supercomplex", "proteins-molecules", "slate_blue", "membrane_complex", "supercomplex", {"y_mem": 52}, ["respirasome", "supercomplex", "oxphos"], "Assembled I-III2-IV respirasome supercomplex with matrix-facing Complex I arm and IMS cyt c."),
            ("mito_proton_gradient", "Inner membrane proton motive force", "receptors-membranes", "terracotta", "membrane_complex", "supercomplex", {"y_mem": 52, "badge": "arrow_up"}, ["proton-gradient", "oxphos", "bioenergetics"], "Electron transport chain supercomplex driving proton gradient into intermembrane space."),
            ("mito_uncoupling_ucp1", "UCP1 thermogenic uncoupling protein", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 13, "badge": "arrow_down"}, ["ucp1", "thermogenesis", "brown-fat"], "Inner membrane UCP1 proton leak channel dissipating gradient as heat."),
            ("mito_tom_complex", "TOM outer membrane translocase", "receptors-membranes", "slate_blue", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 14, "peptide": True}, ["tom", "protein-import", "mitochondria"], "TOM translocon threading an unfolded preprotein across outer membrane."),
            ("mito_tim23_complex", "TIM23 inner membrane translocase", "receptors-membranes", "sage_teal", "membrane_complex", "channel_pore", {"y_mem": 68, "w_lobe": 12, "peptide": True, "badge": "arrow_down"}, ["tim23", "protein-import", "mitochondria"], "TIM23 inner membrane channel importing matrix-targeted polypeptide."),
            ("mito_tim22_carrier", "TIM22 carrier translocase", "receptors-membranes", "dusty_plum", "membrane_complex", "dimer", {"y_mem": 64, "h_top": 18, "h_bot": 18}, ["tim22", "carrier", "mitochondria"], "TIM22 twin-pore carrier insertase in inner mitochondrial membrane."),
            ("mito_sam_complex", "SAM beta-barrel sorting complex", "receptors-membranes", "lab_graphite", "membrane_complex", "channel_pore", {"y_mem": 62, "w_lobe": 16}, ["sam", "beta-barrel", "outer-membrane"], "Outer membrane SAM complex inserting beta-barrel proteins."),
            ("mito_vdac_porin", "VDAC voltage-dependent anion channel", "receptors-membranes", "slate_blue", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 15, "badge": "arrow_bi"}, ["vdac", "porin", "metabolite"], "VDAC outer membrane beta-barrel conducting bidirectional metabolite flux."),
            ("mito_mcu_calcium", "MCU mitochondrial calcium uniporter", "receptors-membranes", "muted_ochre", "membrane_complex", "channel_pore", {"y_mem": 66, "w_lobe": 11, "badge": "ca_flux"}, ["mcu", "calcium", "mitochondria"], "Inner membrane calcium uniporter mediating matrix Ca2+ uptake."),
            ("mito_ant_translocase", "ANT ADP/ATP translocase", "receptors-membranes", "muted_ochre", "membrane_complex", "generic", {"y_mem": 64, "tm": 3, "badge": "arrow_bi"}, ["ant", "atp", "adp"], "Adenine nucleotide translocase exchanging matrix ATP for cytosolic ADP."),
            ("mito_mptp_pore", "Mitochondrial permeability transition pore", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 17, "badge": "stress_burst"}, ["mptp", "necrosis", "mitochondria"], "Open high-conductance permeability transition pore during stress."),
            ("mito_pink1_parkin", "PINK1/Parkin mitophagy tagging", "organelles", "muted_ochre", "mitochondrion", "cutaway", {"cristae": 3, "rx": 44, "ry": 26, "badge": "ub_chain"}, ["pink1", "parkin", "mitophagy"], "Depolarized mitochondrion tagged with polyubiquitin chains for mitophagy."),
            ("mito_mitophagy_engulf", "Mitophagy autophagosome engulfment", "organelles", "sage_teal", "autophagy_cup", "autophagosome", {"cargo": "mito"}, ["mitophagy", "autophagy", "mitochondria"], "Double-membrane autophagosome enclosing a damaged mitochondrion."),
            ("mito_mitophagy_cup", "Mitophagy phagophore initiation", "organelles", "terracotta", "autophagy_cup", "phagophore", {"badge": "ub_chain"}, ["mitophagy", "phagophore", "lc3"], "Crescent phagophore wrapping around a ubiquitin-tagged mitochondrion."),
            ("mito_mam_contact", "Mitochondria-associated ER membrane MAM", "organelles", "sage_teal", "contact_site", "er_mito", {"tethers": 3, "x_l": 44, "x_r": 64}, ["mam", "er-mito", "contact-site"], "ER sheet tethered to mitochondrion across narrow MAM cleft."),
            ("mito_mam_calcium_bridge", "MAM IP3R-GRP75-VDAC calcium bridge", "organelles", "muted_ochre", "contact_site", "er_mito", {"tethers": 4, "x_l": 44, "x_r": 64, "badge": "ca_flux"}, ["ip3r", "vdac", "mam", "calcium"], "Four-tether MAM contact site channeling Ca2+ from ER to mitochondrion."),
            ("mito_mdv_budding", "Mitochondrial-derived vesicle MDV", "organelles", "terracotta", "mitochondrion", "cutaway", {"cristae": 4, "rx": 42, "ry": 25, "badge": "cargo_dots"}, ["mdv", "vesicle", "mitochondria"], "Mitochondrion shedding small oxidized mitochondrial-derived vesicles."),
            ("mito_cardiolipin_domain", "Cardiolipin-enriched cristae curve", "receptors-membranes", "terracotta", "membrane_complex", "generic", {"y_mem": 66, "curve": 14, "tm": 2}, ["cardiolipin", "cristae", "lipid"], "Curved inner mitochondrial membrane enriched in conical cardiolipin."),
            ("mito_mitoribosome", "Mitochondrial ribosome 55S", "proteins-molecules", "dusty_plum", "vesicle_compartment", "dense_core", {"r": 30, "core_r": 17, "coat": 8}, ["mitoribosome", "translation", "mitochondria"], "Compact 55S mitoribosome translating inner membrane OXPHOS subunits."),
            ("mito_brown_fat_dense", "Brown adipocyte cristae-dense mitochondrion", "organelles", "muted_ochre", "mitochondrion", "cutaway", {"cristae": 7, "rx": 46, "ry": 28, "crista_w": 3.6, "dots": 2}, ["brown-fat", "thermogenesis", "cristae"], "Thermogenic mitochondrion densely packed with seven parallel cristae."),
            ("mito_axonal_transport", "Axonal mitochondrion on microtubule", "organelles", "slate_blue", "mitochondrion", "cutaway", {"cristae": 4, "rx": 44, "ry": 23, "badge": "membrane_anchor"}, ["miro", "milton", "axonal-transport"], "Elongated mitochondrion anchored for microtubule transport along axon."),
            ("mito_biogenesis_pgc1a", "Mitochondrial biogenesis expansion", "organelles", "sage_teal", "mitochondrion", "fusion", {"neck_h": 16, "badge": "atp_burst"}, ["biogenesis", "pgc1a", "mitochondria"], "Expanding mitochondrial pair undergoing biogenesis and energy boost."),
            ("mito_cristae_remodeling", "OPA1 cristae remodeling", "organelles", "dusty_plum", "mitochondrion", "junction", {"cristae": 5, "rx": 45, "ry": 26, "crista_w": 4.4}, ["opa1", "cristae", "remodeling"], "Inner membrane undergoing OPA1-regulated cristae junction remodeling."),
            ("mito_matrix_granules", "Calcium-phosphate matrix granules", "organelles", "muted_ochre", "mitochondrion", "cutaway", {"cristae": 3, "rx": 45, "ry": 27, "dots": 5}, ["matrix", "granules", "calcium"], "Mitochondrion housing prominent dense calcium-phosphate matrix granules."),
        ],
    ),
    (
        "eb28_er_golgi_secretory",
        "ER, Golgi & Secretory Pathway",
        [
            ("er_rough_cisternae", "Rough endoplasmic reticulum cisternae", "organelles", "slate_blue", "er_network", "rough_sheets", {"sheets": 4, "ribosomes": True}, ["rough-er", "ribosomes", "secretory"], "Stacked fenestrated rough ER cisternae studded with ribosomes."),
            ("er_rough_dense_sheets", "Dense ribosome-studded rough ER", "organelles", "dusty_plum", "er_network", "rough_sheets", {"sheets": 5, "ribosomes": True}, ["rough-er", "translation", "secretory"], "Five tightly stacked rough ER sheets in active secretory cell."),
            ("er_smooth_tubular_mesh", "Smooth endoplasmic reticulum tubules", "organelles", "sage_teal", "er_network", "smooth_tubules", {}, ["smooth-er", "lipid-synthesis", "tubules"], "Anastomosing three-way tubular smooth ER reticulum."),
            ("er_smooth_ca_store", "Smooth ER calcium reservoir", "organelles", "muted_ochre", "er_network", "smooth_tubules", {"ca_dots": True}, ["smooth-er", "calcium", "signaling"], "Tubular smooth ER network storing luminal calcium ions."),
            ("er_nuclear_continuity", "Perinuclear ER continuity", "organelles", "slate_blue", "er_network", "rough_sheets", {"sheets": 3, "ribosomes": True, "badge": "membrane_anchor"}, ["perinuclear-er", "nuclear-envelope", "er"], "Rough ER sheets continuous with the outer nuclear envelope."),
            ("er_exit_site_eres", "ER exit site ERES", "organelles", "sage_teal", "er_network", "eres_bud", {}, ["eres", "copii", "secretory"], "ER cisterna with budding COPII exit site releasing transport vesicles."),
            ("er_copii_coat_bud", "COPII Sec23/24-Sec13/31 bud", "organelles", "slate_blue", "er_network", "eres_bud", {"badge": "arrow_up"}, ["copii", "sec23", "budding"], "Anterograde COPII-coated bud emerging from ER exit site."),
            ("er_sec61_translocon", "Sec61 co-translational translocon", "receptors-membranes", "slate_blue", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 13, "peptide": True}, ["sec61", "translocon", "er"], "Sec61 channel threading nascent secretory polypeptide into ER lumen."),
            ("er_srp_docking", "SRP receptor ER docking", "receptors-membranes", "dusty_plum", "membrane_complex", "channel_pore", {"y_mem": 66, "w_lobe": 15, "peptide": True, "badge": "gtp_cap"}, ["srp", "sec61", "targeting"], "GTP-gated SRP receptor docking nascent chain at ER translocon."),
            ("er_ost_glycosylation", "OST N-linked glycosylation complex", "proteins-molecules", "sage_teal", "membrane_complex", "generic", {"y_mem": 66, "tm": 4}, ["ost", "glycosylation", "er"], "Oligosaccharyltransferase complex flanking ER translocon."),
            ("er_upr_ire1_sensor", "UPR sensor IRE1alpha dimer", "receptors-membranes", "terracotta", "membrane_complex", "dimer", {"y_mem": 64, "h_top": 26, "h_bot": 24, "badge": "stress_burst"}, ["upr", "ire1", "er-stress"], "Dimerized IRE1alpha transmembrane RNase/kinase sensing ER stress."),
            ("er_upr_perk_sensor", "UPR sensor PERK kinase dimer", "receptors-membranes", "muted_ochre", "membrane_complex", "dimer", {"y_mem": 64, "h_top": 24, "h_bot": 26, "badge": "phospho"}, ["upr", "perk", "eif2a"], "Activated PERK homodimer phosphorylated during unfolded protein response."),
            ("er_upr_atf6_sensor", "UPR sensor ATF6 cleavage", "receptors-membranes", "dusty_plum", "membrane_complex", "generic", {"y_mem": 64, "tm": 2, "badge": "arrow_up"}, ["upr", "atf6", "er-stress"], "ATF6 sensor exiting ER toward Golgi for proteolytic activation."),
            ("er_bip_chaperone_stress", "ER stress BiP/GRP78 sequestration", "organelles", "terracotta", "er_network", "erad", {"badge": "stress_burst"}, ["bip", "grp78", "unfolded-protein"], "ER lumen accumulating misfolded proteins and chaperone rings."),
            ("er_erad_retrotranslocon", "ERAD Hrd1 retrotranslocon", "organelles", "lab_graphite", "er_network", "erad", {"badge": "ub_chain"}, ["erad", "hrd1", "ubiquitin"], "ER-associated degradation exporting ubiquitinated misfolded protein."),
            ("er_p97_vcp_extraction", "p97/VCP ERAD extraction motor", "proteins-molecules", "slate_blue", "nuclear_pore_top", "top", {"r": 32, "badge": "ub_chain"}, ["p97", "vcp", "erad"], "Hexameric/ring AAA+ ATPase extracting ubiquitinated ERAD substrates."),
            ("er_serca_pump", "SERCA ER calcium ATPase", "receptors-membranes", "muted_ochre", "membrane_complex", "generic", {"y_mem": 68, "tm": 3, "badge": "ca_flux"}, ["serca", "calcium", "er"], "SERCA pump importing cytosolic Ca2+ into the ER lumen."),
            ("er_ip3r_channel", "IP3 receptor calcium release channel", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 15, "badge": "ca_flux"}, ["ip3r", "calcium", "er"], "Tetrameric IP3R channel releasing ER calcium stores."),
            ("er_ergic_intermediate", "ERGIC vesicular-tubular cluster", "organelles", "sage_teal", "vesicle_compartment", "early_endosome", {"badge": "arrow_up"}, ["ergic", "ergolgi", "trafficking"], "ER-Golgi intermediate compartment sorting anterograde cargo."),
            ("er_copii_vesicle", "COPII anterograde transport vesicle", "organelles", "slate_blue", "vesicle_compartment", "dense_core", {"r": 27, "core_r": 16, "coat": 10, "coat_style": "cage"}, ["copii", "vesicle", "anterograde"], "Polyhedral Sec13/31 cage-coated COPII vesicle carrying folded secretory cargo."),
            ("er_copi_vesicle", "COPI retrograde retrieval vesicle", "organelles", "terracotta", "vesicle_compartment", "dense_core", {"r": 27, "core_r": 15, "coat": 12, "badge": "arrow_down"}, ["copi", "retrograde", "kdel"], "COPI-coated vesicle retrieving KDEL ER-resident proteins from Golgi."),
            ("er_kdel_receptor", "KDEL retrieval receptor", "receptors-membranes", "terracotta", "membrane_complex", "generic", {"y_mem": 64, "tm": 4, "badge": "arrow_down"}, ["kdel", "retrieval", "golgi"], "Seven-pass KDEL receptor capturing escaped ER chaperones in Golgi."),
            ("golgi_cis_medial_trans", "Golgi apparatus cis-medial-trans stack", "organelles", "sage_teal", "golgi_stack", "balanced", {"cisternae": 5, "bow": 7}, ["golgi", "cisternae", "secretory"], "Classic five-cisternae bowed Golgi stack with incoming and outgoing vesicles."),
            ("golgi_cis_network_cgn", "Cis-Golgi network CGN", "organelles", "slate_blue", "golgi_stack", "balanced", {"cisternae": 3, "bow": 5, "y_top": 36, "span_y": 38}, ["cgn", "cis-golgi", "sorting"], "Compact three-cisterna cis-Golgi receiving COPII vesicles."),
            ("golgi_medial_glycosyl", "Medial-Golgi glycosylation stack", "organelles", "sage_teal", "golgi_stack", "balanced", {"cisternae": 4, "bow": 9, "y_top": 30, "span_y": 54}, ["medial-golgi", "glycosylation", "golgi"], "Deeply bowed four-cisterna medial Golgi processing N-glycans."),
            ("golgi_trans_network_tgn", "Trans-Golgi network TGN export", "organelles", "dusty_plum", "golgi_stack", "tgn_export", {"cisternae": 4, "bow": 6, "y_top": 24, "span_y": 52}, ["tgn", "trans-golgi", "secretion"], "Trans-Golgi network budding large maturing secretory granules."),
            ("golgi_retrograde_copi", "Golgi COPI retrograde transport", "organelles", "terracotta", "golgi_stack", "retrograde", {"cisternae": 5, "bow": 6}, ["copi", "golgi", "retrograde"], "Golgi stack flanked by lateral COPI retrograde retrieval vesicles."),
            ("golgi_ribbon_linked", "Interconnected Golgi ribbon", "organelles", "sage_teal", "golgi_stack", "ribbon", {}, ["golgi-ribbon", "cisternae", "perinuclear"], "Two laterally linked Golgi mini-stacks joined by tubular bridges."),
            ("golgi_fragmented_mitosis", "Mitotic Golgi haze fragmentation", "organelles", "dusty_plum", "mitochondrion", "fragmented", {"centers": [(38, 46, 12), (66, 38, 11), (90, 56, 12), (48, 82, 13), (80, 86, 11)]}, ["golgi-fragmentation", "mitosis", "vesicles"], "Dispersed Golgi vesicle clusters during mitotic breakdown."),
            ("golgi_cisternal_maturation", "Cisternal maturation progression", "organelles", "muted_ochre", "golgi_stack", "balanced", {"cisternae": 6, "bow": 5, "y_top": 26, "span_y": 62, "badge": "arrow_down"}, ["cisternal-maturation", "golgi", "secretory"], "Six-cisterna Golgi stack illustrating cis-to-trans progression."),
            ("golgi_tethering_golgin", "Golgin coiled-coil vesicle tether", "proteins-molecules", "sage_teal", "contact_site", "er_pm", {"tethers": 4, "x_l": 32, "x_r": 62}, ["golgin", "tethering", "golgi"], "Long coiled-coil golgin tethers capturing incoming transport vesicles."),
            ("golgi_snare_zippering", "SNARE four-helix fusion complex", "proteins-molecules", "terracotta", "contact_site", "generic", {"tethers": 4, "x_l": 56, "x_r": 72}, ["snare", "v-snare", "t-snare", "fusion"], "Four-helix SNARE bundle zippering vesicle and target membranes."),
            ("golgi_clathrin_tgn_bud", "TGN clathrin-AP1 budding", "organelles", "slate_blue", "endocytosis_pit", "clathrin", {"dynamin": True, "badge": "cargo_dots"}, ["clathrin", "ap1", "tgn"], "Clathrin-AP1 coated vesicle budding from trans-Golgi network."),
            ("golgi_m6p_sorting", "Mannose-6-phosphate lysosomal sorting", "organelles", "muted_ochre", "vesicle_compartment", "dense_core", {"r": 30, "core_r": 18, "coat": 8, "badge": "arrow_down"}, ["m6p", "lysosome-sorting", "tgn"], "TGN transport carrier sorting M6P-tagged lysosomal hydrolases."),
            ("sec_constitutive_vesicle", "Constitutive secretory vesicle", "organelles", "sage_teal", "vesicle_compartment", "dense_core", {"r": 26, "core_r": 12, "coat": 6, "badge": "arrow_up"}, ["constitutive-secretion", "vesicle", "exocytosis"], "Uncoated constitutive secretory vesicle trafficking to plasma membrane."),
            ("sec_regulated_granule", "Regulated secretory granule", "organelles", "terracotta", "vesicle_compartment", "dense_core", {"r": 33, "core_r": 23, "coat": 6}, ["secretory-granule", "regulated-secretion", "exocytosis"], "Dense-core regulated secretory granule awaiting calcium trigger."),
            ("sec_immature_granule", "Immature condensing secretory granule", "organelles", "muted_ochre", "vesicle_compartment", "mvb", {"ilvs": [(54, 56, 8), (74, 58, 7), (64, 74, 8), (52, 74, 5)]}, ["secretory-granule", "condensation", "tgn"], "Immature secretory granule condensing prohormone aggregates."),
            ("sec_exocyst_tethering", "Exocyst plasma membrane tethering", "receptors-membranes", "slate_blue", "contact_site", "er_pm", {"tethers": 3, "x_l": 32, "x_r": 62, "badge": "arrow_right"}, ["exocyst", "exocytosis", "tethering"], "Secretory vesicle tethered to plasma membrane via octameric exocyst."),
            ("sec_kiss_and_run", "Kiss-and-run exocytic fusion pore", "receptors-membranes", "sage_teal", "vesicle_compartment", "exosome_release", {"badge": "ca_flux"}, ["exocytosis", "fusion-pore", "secretion"], "Transient fusion pore releasing soluble cargo into extracellular space."),
            ("sec_full_collapse_exo", "Full-collapse exocytosis", "receptors-membranes", "terracotta", "vesicle_compartment", "exosome_release", {"badge": "arrow_up"}, ["exocytosis", "vesicle-fusion", "secretion"], "Secretory granule fully collapsing into the plasma membrane."),
            ("sec_rab_gtpase_cycle", "Rab GTPase vesicle identity coat", "proteins-molecules", "dusty_plum", "vesicle_compartment", "dense_core", {"r": 29, "core_r": 14, "coat": 8, "badge": "gtp_cap"}, ["rab", "gtpase", "trafficking"], "Transport vesicle marked by GTP-bound Rab effector coat."),
            ("sec_arf1_coat_recruit", "ARF1-GTP COPI coat recruitment", "proteins-molecules", "slate_blue", "vesicle_compartment", "dense_core", {"r": 26, "core_r": 14, "coat": 12, "badge": "gtp_cap"}, ["arf1", "copi", "golgi"], "ARF1-GTP recruiting coatomer subunits onto Golgi membrane."),
            ("sec_sar1_copii_init", "Sar1-GTP COPII coat initiation", "proteins-molecules", "sage_teal", "er_network", "eres_bud", {"badge": "gtp_cap"}, ["sar1", "copii", "eres"], "Sar1-GTP amphipathic helix inducing curvature at ER exit site."),
            ("sec_er_phagy_fragment", "ER-phagy selective ER turnover", "organelles", "terracotta", "autophagy_cup", "autophagosome", {"cargo": "aggregate", "badge": "membrane_anchor"}, ["er-phagy", "autophagy", "er"], "Double-membrane autophagosome engulfing fragmented ER cisternae."),
            ("sec_er_whorl_stress", "ER membrane whorl stack", "organelles", "lab_graphite", "nucleus_envelope", "nucleolus", {"r": 36, "pores": 6}, ["er-whorl", "er-stress", "membrane"], "Concentric multilamellar ER membrane whorl formed under stress."),
            ("sec_russell_body", "Dilated ER Russell body", "organelles", "dusty_plum", "vesicle_compartment", "lysosome", {"r": 34, "spikes": 6}, ["russell-body", "er-retention", "immunoglobulin"], "Distended ER inclusion packed with condensed misfolded protein."),
            ("sec_er_sheet_fenestrae", "Fenestrated ER sheet pores", "organelles", "slate_blue", "er_network", "rough_sheets", {"sheets": 4, "ribosomes": False}, ["er-sheets", "fenestrae", "reticulon"], "Ribosome-free fenestrated ER cisternae sculpted by reticulons."),
            ("sec_golgi_outpost_dendrite", "Dendritic Golgi outpost", "organelles", "muted_ochre", "golgi_stack", "balanced", {"cisternae": 3, "bow": 8, "y_top": 38, "span_y": 34, "badge": "membrane_anchor"}, ["golgi-outpost", "dendrite", "neuron"], "Miniaturized three-cisterna Golgi outpost localized in a neurite."),
            ("sec_unconventional_ups", "Unconventional protein secretion", "organelles", "sage_teal", "vesicle_compartment", "exosome_release", {"badge": "cargo_dots"}, ["ups", "secretion", "golgi-bypass"], "Golgi-bypassing unconventional secretion of leaderless cargo."),
            ("sec_retromer_tubule", "Retromer endosome-to-TGN retrieval", "organelles", "dusty_plum", "vesicle_compartment", "early_endosome", {"badge": "arrow_right"}, ["retromer", "tgn", "sorting"], "Tubular sorting carrier retrieving receptors from endosome to TGN."),
        ],
    ),
    (
        "eb29_endolysosomal_autophagy",
        "Endolysosomal System & Autophagy",
        [
            ("endo_early_rab5", "Early sorting endosome Rab5", "organelles", "slate_blue", "vesicle_compartment", "early_endosome", {}, ["early-endosome", "rab5", "sorting"], "Vacuolar early endosome with three tubular sorting extensions."),
            ("endo_early_eea1", "Early endosome EEA1 tethering", "organelles", "sage_teal", "vesicle_compartment", "early_endosome", {"badge": "gtp_cap"}, ["eea1", "rab5", "early-endosome"], "Early sorting endosome decorated with Rab5-GTP tethering markers."),
            ("endo_recycling_rab11", "Perinuclear recycling endosome Rab11", "organelles", "sage_teal", "vesicle_compartment", "early_endosome", {"tubule_bud": True, "badge": "arrow_up"}, ["recycling-endosome", "rab11", "trafficking"], "Tubulovesicular recycling endosome returning receptors to surface."),
            ("endo_fast_recycling_rab4", "Fast recycling endosome Rab4", "organelles", "slate_blue", "vesicle_compartment", "early_endosome", {"badge": "arrow_right"}, ["rab4", "fast-recycling", "endosome"], "Rapid recycling tubule budding directly from early endosome."),
            ("endo_late_rab7", "Late endosome Rab7", "organelles", "dusty_plum", "vesicle_compartment", "mvb", {"ilvs": [(52, 54, 6), (76, 56, 6), (64, 74, 7), (50, 72, 5)]}, ["late-endosome", "rab7", "maturation"], "Acidifying late endosome with internal intraluminal vesicles."),
            ("endo_mvb_full", "Multivesicular body MVB", "organelles", "dusty_plum", "vesicle_compartment", "mvb", {}, ["mvb", "ilv", "escrt"], "Multivesicular body packed with seven intraluminal vesicles."),
            ("endo_escrt_ilv_bud", "ESCRT-III intraluminal budding", "organelles", "slate_blue", "vesicle_compartment", "mvb", {"ilvs": [(48, 52, 7.5), (78, 52, 7.5), (64, 68, 8.0), (54, 82, 5.5), (76, 80, 5.5)], "badge": "arrow_down"}, ["escrt", "ilv", "mvb"], "MVB undergoing ESCRT-mediated inward membrane scission."),
            ("endo_exosome_secretion", "Exosome release MVB fusion", "organelles", "sage_teal", "vesicle_compartment", "exosome_release", {}, ["exosome", "mvb", "extracellular-vesicle"], "MVB fusing with plasma membrane to release extracellular exosomes."),
            ("endo_exosome_single", "Extracellular exosome vesicle", "organelles", "sage_teal", "vesicle_compartment", "dense_core", {"r": 26, "core_r": 14, "coat": 8}, ["exosome", "ev", "tetraspanin"], "Small 50-150 nm exosome displaying surface tetraspanin markers."),
            ("endo_microvesicle_shed", "Plasma membrane ectosome shedding", "organelles", "muted_ochre", "er_network", "eres_bud", {"badge": "arrow_up"}, ["ectosome", "microvesicle", "shedding"], "Outward budding of an ectosome directly from the plasma membrane."),
            ("endo_lysosome_acidic", "Acidic lysosome", "organelles", "terracotta", "vesicle_compartment", "lysosome", {"r": 34, "spikes": 8}, ["lysosome", "hydrolase", "acidic"], "Lysosome with LAMP glycocalyx rim, V-ATPase spikes, and hydrolase core."),
            ("endo_lysosome_lamp1", "LAMP1/2-protected lysosome", "organelles", "muted_ochre", "vesicle_compartment", "lysosome", {"r": 36, "spikes": 12}, ["lamp1", "lamp2", "lysosome"], "Glycocalyx-lined lysosome studded with twelve LAMP membrane spikes."),
            ("endo_lysosome_cathepsin", "Cathepsin-rich hydrolytic lysosome", "organelles", "terracotta", "vesicle_compartment", "lysosome", {"r": 31, "spikes": 6, "badge": "cargo_dots"}, ["cathepsin", "protease", "lysosome"], "Compact lysosome enriched in active cathepsin proteases."),
            ("endo_lysosome_vatpase", "Lysosomal V-ATPase proton pump", "receptors-membranes", "terracotta", "membrane_complex", "v_atpase", {"y_mem": 74}, ["v-atpase", "lysosome", "acidification"], "Vacuolar H+-ATPase pumping protons into lysosomal lumen."),
            ("endo_lysosome_mtorc1", "Lysosomal mTORC1 Ragulator hub", "proteins-molecules", "dusty_plum", "membrane_complex", "v_atpase", {"y_mem": 74, "badge": "phospho"}, ["mtorc1", "ragulator", "lysosome"], "V-ATPase-Ragulator nutrient-sensing scaffold activating mTORC1."),
            ("endo_lysosome_rupture", "Lysosomal membrane permeabilization", "organelles", "terracotta", "mitochondrion", "cyt_c", {"cristae": 2, "rx": 36, "ry": 30, "arch": 0}, ["lmp", "galectin", "lysosome"], "Ruptured lysosome leaking luminal enzymes into the cytosol."),
            ("endo_lysosome_repair", "ESCRT lysosomal membrane repair", "organelles", "sage_teal", "vesicle_compartment", "lysosome", {"r": 33, "spikes": 8, "badge": "phospho"}, ["lysosome-repair", "escrt", "membrane"], "Damaged lysosome recruiting ESCRT repair machinery at membrane nick."),
            ("endo_lysosome_exocytosis", "Lysosomal exocytosis plasma repair", "organelles", "muted_ochre", "vesicle_compartment", "exosome_release", {"badge": "ca_flux"}, ["lysosomal-exocytosis", "repair", "calcium"], "Calcium-triggered lysosome docking and fusing at plasma membrane."),
            ("endo_endolysosome_hybrid", "Endolysosome fusion hybrid", "organelles", "dusty_plum", "autophagy_cup", "autolysosome", {}, ["endolysosome", "fusion", "degradation"], "Late endosome fused with acidic lysosome forming degrading hybrid."),
            ("endo_lysosome_reformation", "Autophagic lysosome reformation ALR", "organelles", "terracotta", "vesicle_compartment", "early_endosome", {"badge": "arrow_down"}, ["alr", "lysosome", "tubule"], "Proto-lysosomal reformation tubules extruding from autolysosome."),
            ("endo_phagophore_init", "Phagophore isolation membrane", "organelles", "sage_teal", "autophagy_cup", "phagophore", {}, ["phagophore", "autophagy", "lc3"], "Open double-membrane crescent phagophore decorated with LC3-II."),
            ("endo_phagophore_ulkl", "ULK1/PI3K-III phagophore nucleation", "organelles", "slate_blue", "autophagy_cup", "phagophore", {"badge": "phospho"}, ["ulk1", "beclin1", "phagophore"], "Phospho-activated phagophore nucleating on PI3P-rich cradle."),
            ("endo_omegasome_er", "ER omegasome autophagy cradle", "organelles", "sage_teal", "er_network", "eres_bud", {"badge": "phospho"}, ["omegasome", "dfcp1", "autophagy"], "PI3P-enriched omegasome cradle emerging from ER to seed phagophore."),
            ("endo_autophagosome_bulk", "Bulk macroautophagosome", "organelles", "sage_teal", "autophagy_cup", "autophagosome", {"cargo": "mixed"}, ["autophagosome", "macroautophagy", "lc3"], "Sealed double-membrane autophagosome enclosing cytosolic cargo."),
            ("endo_autophagosome_aggre", "Aggrephagy autophagosome", "organelles", "dusty_plum", "autophagy_cup", "autophagosome", {"cargo": "aggregate"}, ["aggrephagy", "p62", "autophagy"], "Selective autophagosome sequestering an ubiquitinated protein aggregate."),
            ("endo_autophagosome_lipo", "Lipophagy autophagosome", "organelles", "muted_ochre", "autophagy_cup", "autophagosome", {"cargo": "lipid"}, ["lipophagy", "lipid-droplet", "autophagy"], "Autophagosome engulfing a neutral lipid droplet for lipolysis."),
            ("endo_autophagosome_xeno", "Xenophagy pathogen autophagosome", "organelles", "terracotta", "autophagy_cup", "autophagosome", {"cargo": "mito", "badge": "ub_chain"}, ["xenophagy", "immunity", "autophagy"], "Ubiquitin-targeted autophagosome capturing intracellular microbe."),
            ("endo_autolysosome_active", "Active autolysosome", "organelles", "terracotta", "autophagy_cup", "autolysosome", {"badge": "arrow_right"}, ["autolysosome", "autophagy", "degradation"], "Autophagosome fused with lysosome actively digesting inner cargo."),
            ("endo_amphisome_hybrid", "Amphisome MVB-autophagosome hybrid", "organelles", "slate_blue", "autophagy_cup", "autolysosome", {"badge": "cargo_dots"}, ["amphisome", "mvb", "autophagy"], "Autophagosome fused with multivesicular body prior to lysosomal fusion."),
            ("endo_microautophagy", "Microautophagy lysosomal invagination", "organelles", "muted_ochre", "endocytosis_pit", "caveola", {"badge": "cargo_dots"}, ["microautophagy", "lysosome", "invagination"], "Direct invagination of lysosomal membrane engulfing cytosolic cargo."),
            ("endo_cma_lamp2a", "Chaperone-mediated autophagy LAMP2A", "receptors-membranes", "dusty_plum", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 13, "peptide": True, "badge": "arrow_down"}, ["cma", "lamp2a", "hsc70"], "LAMP2A translocation complex importing unfolded substrate into lysosome."),
            ("endo_macropinosome_cup", "Macropinosome dorsal ruffle cup", "organelles", "slate_blue", "endocytosis_pit", "clathrin", {"dynamin": False}, ["macropinocytosis", "ruffle", "endocytosis"], "Broad actin-driven plasma membrane cup engulfing extracellular fluid."),
            ("endo_macropinosome_sealed", "Sealed macropinosome vacuole", "organelles", "slate_blue", "vesicle_compartment", "vacuole", {}, ["macropinosome", "fluid-phase", "vacuole"], "Large irregular fluid-filled macropinosome inside the cytoplasm."),
            ("endo_phagosome_cup", "Phagocytic cup engulfment", "cells-immune", "sage_teal", "autophagy_cup", "phagophore", {"badge": "cargo_dots"}, ["phagocytosis", "phagosome", "macrophage"], "Actin-lined phagocytic cup extending pseudopods around target particle."),
            ("endo_phagolysosome", "Mature acidic phagolysosome", "cells-immune", "terracotta", "autophagy_cup", "autolysosome", {"badge": "stress_burst"}, ["phagolysosome", "ros", "degradation"], "Phagosome fused with lysosome generating oxidative degradative burst."),
            ("endo_rab5_rab7_switch", "Rab5-to-Rab7 endosomal conversion", "organelles", "dusty_plum", "vesicle_compartment", "early_endosome", {"badge": "arrow_bi"}, ["rab-conversion", "rab5", "rab7"], "Maturing endosome transitioning from Rab5 to Rab7 membrane identity."),
            ("endo_hops_tether", "HOPS complex lysosome tethering", "proteins-molecules", "sage_teal", "contact_site", "generic", {"tethers": 3, "x_l": 56, "x_r": 72, "badge": "gtp_cap"}, ["hops", "tethering", "lysosome"], "Hexameric HOPS complex tethering late endosome to lysosome."),
            ("endo_corvet_tether", "CORVET early endosome tethering", "proteins-molecules", "slate_blue", "contact_site", "generic", {"tethers": 2, "x_l": 56, "x_r": 72}, ["corvet", "rab5", "early-endosome"], "CORVET complex tethering two Rab5-positive early endosomes."),
            ("endo_transcytosis_vesicle", "Transcytotic transport vesicle", "organelles", "muted_ochre", "vesicle_compartment", "dense_core", {"r": 25, "core_r": 11, "coat": 6, "badge": "arrow_bi"}, ["transcytosis", "epithelium", "vesicle"], "Vesicle traversing polarized cell from apical to basolateral pole."),
            ("endo_melanolysosome", "Lysosome-related organelle LRO", "organelles", "dusty_plum", "vesicle_compartment", "melanosome", {"stage": 2}, ["lro", "lysosome-related", "organelle"], "Specialized lysosome-related organelle with internal fibrillar matrix."),
            ("endo_npc1_cholesterol", "NPC1 lysosomal cholesterol export", "receptors-membranes", "muted_ochre", "membrane_complex", "generic", {"y_mem": 66, "tm": 4, "badge": "arrow_up"}, ["npc1", "cholesterol", "lysosome"], "NPC1 transmembrane exporter moving cholesterol out of lysosomal lumen."),
            ("endo_trpml1_channel", "TRPML1 mucolipin Ca2+ channel", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 12, "badge": "ca_flux"}, ["trpml1", "lysosome", "calcium"], "Lysosomal TRPML1 channel releasing local Ca2+ to drive fusion."),
            ("endo_secretory_autophagy", "Secretory autophagy release", "organelles", "sage_teal", "vesicle_compartment", "exosome_release", {"badge": "ub_chain"}, ["secretory-autophagy", "exocytosis", "lc3"], "LC3-positive autophagosome fusing with plasma membrane for secretion."),
            ("endo_wash_actin_endosome", "WASH-Arp2/3 endosomal actin patch", "organelles", "slate_blue", "filament_network", "arp23_branch", {"badge": "cargo_dots"}, ["wash", "arp23", "endosome"], "Branched actin patch polymerized on sorting endosome tubule."),
            ("endo_clathrin_uncoating", "Hsc70-auxilin vesicle uncoating", "organelles", "lab_graphite", "vesicle_compartment", "dense_core", {"r": 29, "core_r": 16, "coat": 6}, ["uncoating", "clathrin", "hsc70"], "Newly endocytosed vesicle shedding its outer clathrin coat."),
            ("endo_sorting_nexin_bar", "Sorting nexin BAR tubule curvature", "receptors-membranes", "sage_teal", "membrane_complex", "generic", {"y_mem": 68, "curve": -14, "tm": 2}, ["snx", "bar-domain", "endosome"], "Curved endosomal membrane sculpted by banana-shaped BAR dimers."),
            ("endo_p62_sequestosome", "p62/SQSTM1 autophagic body", "organelles", "muted_ochre", "condensate_body", "droplet", {"lobes": 7, "r": 32, "badge": "ub_chain"}, ["p62", "sqstm1", "autophagy"], "Phase-separated p62/ubiquitin condensate poised for phagophore capture."),
            ("endo_lysosome_storage", "Lipid-laden storage lysosome", "organelles", "terracotta", "vesicle_compartment", "mvb", {"ilvs": [(52, 52, 9), (74, 54, 9), (62, 74, 10)]}, ["storage-disorder", "lysosome", "lamellar"], "Engorged lysosome packed with undegraded multilamellar lipid bodies."),
            ("endo_tfe_b_activation", "TFEB lysosomal biogenesis signal", "organelles", "dusty_plum", "vesicle_compartment", "lysosome", {"r": 32, "spikes": 8, "badge": "arrow_up"}, ["tfeb", "lysosome", "biogenesis"], "Starvation-activated lysosome signaling nuclear TFEB translocation."),
            ("endo_retrograde_to_er", "Endosome-to-ER retrograde toxin route", "organelles", "lab_graphite", "vesicle_compartment", "early_endosome", {"badge": "arrow_down"}, ["retrograde", "endosome", "trafficking"], "Retrograde sorting endosome routing cargo toward Golgi and ER."),
        ],
    ),
    (
        "eb30_nucleus_condensates",
        "Nucleus, Nuclear Pores & Condensates",
        [
            ("nuc_double_envelope", "Nucleus double envelope & pores", "organelles", "dusty_plum", "nucleus_envelope", "standard", {"r": 40, "pores": 8}, ["nucleus", "nuclear-envelope", "chromatin"], "Double-membrane nucleus perforated by eight nuclear pores with nucleolus."),
            ("nuc_nucleolus_tripartite", "Nucleolus FC/DFC/GC zones", "organelles", "dusty_plum", "nucleus_envelope", "nucleolus", {"r": 39, "pores": 6}, ["nucleolus", "rrna", "ribosome-biogenesis"], "Nucleus highlighting tripartite fibrillar and granular nucleolar zones."),
            ("nuc_nuclear_lamina", "Nuclear lamina meshwork", "organelles", "slate_blue", "nucleus_envelope", "lamina", {"r": 40, "pores": 8}, ["nuclear-lamina", "lamin-a", "lamin-b"], "Inner nuclear lamina octagonal fibrous mesh reinforcing nuclear envelope."),
            ("nuc_envelope_bleb", "Nuclear envelope bleb & rupture", "organelles", "terracotta", "nucleus_envelope", "bleb", {}, ["nuclear-bleb", "rupture", "mechanobiology"], "Herniated nuclear envelope bleb bulging through lamina gap."),
            ("nuc_micronucleus_cin", "Micronucleus chromosomal instability", "organelles", "terracotta", "nucleus_envelope", "micronucleus", {}, ["micronucleus", "cin", "cgas"], "Primary nucleus accompanied by detached lagging-chromatin micronucleus."),
            ("nuc_pore_octagonal_top", "Nuclear pore complex octagonal top view", "organelles", "slate_blue", "nuclear_pore_top", "top", {"r": 38}, ["npc", "nuclear-pore", "nucleoporin"], "En-face eight-fold symmetric nuclear pore complex with FG-nup spokes."),
            ("nuc_pore_cross_section", "Nuclear pore complex cross-section", "organelles", "slate_blue", "nuclear_pore_top", "cross_section", {}, ["npc", "nuclear-basket", "transport"], "Cross-section of NPC spanning double envelope with cytoplasmic filaments and basket."),
            ("nuc_pore_importin_cargo", "Importin-alpha/beta nuclear import", "proteins-molecules", "sage_teal", "nuclear_pore_top", "cross_section", {"badge": "arrow_down"}, ["importin", "nls", "nuclear-import"], "Nuclear pore complex actively importing NLS-tagged cargo downward."),
            ("nuc_pore_exportin_crm1", "Exportin CRM1 nuclear export", "proteins-molecules", "terracotta", "nuclear_pore_top", "cross_section", {"badge": "arrow_up"}, ["exportin", "crm1", "nuclear-export"], "Nuclear pore complex exporting NES-cargo upward into cytoplasm."),
            ("nuc_pore_mrna_export", "mRNP nuclear pore export", "dna-rna-crispr", "muted_ochre", "nuclear_pore_top", "cross_section", {"badge": "cargo_dots"}, ["mrna-export", "npc", "nxf1"], "Mature mRNP particle transiting nuclear basket through central NPC channel."),
            ("nuc_linc_sun_nesprin", "LINC complex SUN-Nesprin bridge", "receptors-membranes", "slate_blue", "contact_site", "er_pm", {"tethers": 3, "x_l": 32, "x_r": 62, "badge": "membrane_anchor"}, ["linc", "sun", "nesprin", "mechanotransduction"], "SUN-Nesprin LINC bridge coupling nuclear lamina to cytoskeleton."),
            ("nuc_heterochromatin_lad", "Lamina-associated heterochromatin LAD", "organelles", "dusty_plum", "nucleus_envelope", "standard", {"r": 41, "pores": 10}, ["heterochromatin", "lad", "epigenetics"], "Nucleus with peripheral lamina-associated heterochromatin domains."),
            ("nuc_euchromatin_open", "Open transcriptionally active nucleus", "organelles", "sage_teal", "nucleus_envelope", "standard", {"r": 38, "pores": 12}, ["euchromatin", "transcription", "nucleus"], "High-pore-density nucleus with open euchromatic interior."),
            ("nuc_chromosome_territory", "Nuclear chromosome territories", "dna-rna-crispr", "slate_blue", "condensate_body", "droplet", {"lobes": 8, "r": 36, "cores": [(50, 52, 10), (76, 54, 9), (62, 76, 10), (48, 74, 7)]}, ["chromosome-territory", "3d-genome", "nucleus"], "Distinct non-overlapping chromosome territories inside nuclear space."),
            ("nuc_speckle_sc35", "Nuclear speckle SC35/SON", "organelles", "sage_teal", "condensate_body", "droplet", {"lobes": 6, "r": 34}, ["nuclear-speckle", "splicing", "condensate"], "Irregular nuclear speckle condensate enriched in pre-mRNA splicing factors."),
            ("nuc_pml_body", "PML nuclear body shell", "organelles", "muted_ochre", "condensate_body", "pml_ring", {}, ["pml-body", "sumo", "nuclear-body"], "Hollow spherical PML nuclear body shell studded with SUMOylated foci."),
            ("nuc_cajal_body", "Cajal body snRNP coil", "organelles", "dusty_plum", "condensate_body", "cajal_coil", {}, ["cajal-body", "coilin", "snrnp"], "Coiled fibrillar Cajal body assembling spliceosomal snRNPs."),
            ("nuc_paraspeckle_neat1", "Paraspeckle NEAT1 core-shell", "organelles", "slate_blue", "condensate_body", "droplet", {"lobes": 5, "r": 32, "cores": [(58, 60, 10), (72, 68, 8)]}, ["paraspeckle", "neat1", "lncrna"], "Core-shell paraspeckle condensate scaffolded by NEAT1 lncRNA."),
            ("nuc_histone_locus_body", "Histone locus body HLB", "organelles", "sage_teal", "condensate_body", "pml_ring", {"badge": "phospho"}, ["hlb", "histone", "nuclear-body"], "Histone locus body coordinating replication-dependent histone transcription."),
            ("nuc_gem_smn_body", "Gemini of Cajal body SMN Gem", "organelles", "muted_ochre", "condensate_body", "cajal_coil", {"badge": "cargo_dots"}, ["gem", "smn", "cajal"], "SMN-enriched nuclear Gem paired with Cajal body machinery."),
            ("nuc_polycomb_body", "Polycomb repressive PcG body", "organelles", "dusty_plum", "condensate_body", "droplet", {"lobes": 6, "r": 30, "cores": [(54, 58, 9), (72, 66, 9)]}, ["polycomb", "prc1", "silencing"], "Phase-separated Polycomb body compacting repressed chromatin loci."),
            ("nuc_super_enhancer_cond", "Super-enhancer transcriptional condensate", "dna-rna-crispr", "slate_blue", "condensate_body", "droplet", {"lobes": 7, "r": 35, "cores": [(52, 54, 8), (74, 56, 8), (64, 74, 9)], "badge": "phospho"}, ["super-enhancer", "mediator", "llps"], "Mediator-Pol II phase-separated condensate driving gene bursting."),
            ("nuc_hp1_heterochrom_drop", "HP1alpha heterochromatin droplet", "organelles", "dusty_plum", "condensate_body", "fusion_droplets", {}, ["hp1", "heterochromatin", "llps"], "Coalescing HP1alpha phase-separated heterochromatin droplets."),
            ("nuc_stress_granule", "Cytoplasmic stress granule G3BP1", "organelles", "terracotta", "condensate_body", "droplet", {"lobes": 7, "r": 35, "badge": "stress_burst"}, ["stress-granule", "g3bp1", "mrna"], "Ribonucleoprotein stress granule sequestering stalled translation complexes."),
            ("nuc_p_body_dcp1", "Processing body P-body", "organelles", "sage_teal", "condensate_body", "droplet", {"lobes": 5, "r": 30, "cores": [(60, 62, 10), (72, 70, 6)]}, ["p-body", "mrna-decay", "condensate"], "Cytoplasmic P-body mediating mRNA decapping and storage."),
            ("nuc_sg_pbody_docking", "Stress granule and P-body docking", "organelles", "terracotta", "condensate_body", "fusion_droplets", {"badge": "stress_burst"}, ["stress-granule", "p-body", "docking"], "Docked stress granule and P-body exchanging mRNP transcripts."),
            ("nuc_llps_droplet_fusion", "Liquid-liquid phase separation fusion", "organelles", "slate_blue", "condensate_body", "fusion_droplets", {}, ["llps", "condensate", "coalescence"], "Two spherical biomolecular condensates coalescing into one droplet."),
            ("nuc_llps_fission_split", "Condensate fission division", "organelles", "sage_teal", "condensate_body", "fusion_droplets", {"badge": "arrow_bi"}, ["llps", "fission", "condensate"], "Biomolecular condensate elongating and splitting into daughter droplets."),
            ("nuc_llps_solid_aging", "Condensate liquid-to-solid maturation", "organelles", "lab_graphite", "condensate_body", "cajal_coil", {"badge": "stress_burst"}, ["amyloid", "aging", "condensate"], "Aged condensate transitioning into cross-beta fibrillar gel state."),
            ("nuc_germ_granule_pgran", "Germ cell P-granule condensate", "organelles", "muted_ochre", "condensate_body", "droplet", {"lobes": 6, "r": 33, "badge": "membrane_anchor"}, ["germ-granule", "p-granule", "perinuclear"], "Perinuclear germ granule docked over nuclear pore complexes."),
            ("nuc_balbiani_body", "Oocyte Balbiani body", "organelles", "dusty_plum", "condensate_body", "droplet", {"lobes": 8, "r": 37, "cores": [(50, 56, 9), (74, 56, 9), (62, 76, 10)]}, ["balbiani-body", "oocyte", "amyloid-like"], "Large perinuclear Balbiani body clustering oocyte organelles."),
            ("nuc_nucleolar_cap_stress", "Stress-induced nucleolar cap", "organelles", "terracotta", "nucleus_envelope", "nucleolus", {"r": 38, "pores": 8, "badge": "stress_burst"}, ["nucleolar-cap", "dna-damage", "nucleolus"], "Segregated nucleolar fibrillar caps during rDNA transcriptional arrest."),
            ("nuc_dna_repair_focus", "53BP1 DNA repair condensate focus", "dna-rna-crispr", "muted_ochre", "condensate_body", "pml_ring", {"badge": "stress_burst"}, ["53bp1", "dsb", "repair-focus"], "Phase-separated 53BP1 repair focus shielding double-strand break."),
            ("nuc_r_loop_nucleolar", "Nucleolar R-loop stress domain", "dna-rna-crispr", "terracotta", "condensate_body", "cajal_coil", {"badge": "arrow_up"}, ["r-loop", "nucleolus", "transcription"], "R-loop enriched coiled fibrillar domain inside nucleolar zone."),
            ("nuc_nuclear_actin_rod", "Nuclear actin filament rod", "organelles", "slate_blue", "filament_network", "f_actin", {"subunits": 8, "badge": "stress_burst"}, ["nuclear-actin", "cofilin", "stress"], "Cofilin-actin rod assembled inside the nucleus under stress."),
            ("nuc_emery_emerin_inm", "Inner nuclear membrane emerin", "receptors-membranes", "slate_blue", "membrane_complex", "generic", {"y_mem": 64, "tm": 2, "badge": "membrane_anchor"}, ["emerin", "inm", "lamina"], "LEM-domain inner nuclear membrane protein anchoring chromatin."),
            ("nuc_lbr_chromatin_tether", "Lamin B receptor LBR", "receptors-membranes", "dusty_plum", "membrane_complex", "generic", {"y_mem": 64, "tm": 4}, ["lbr", "heterochromatin", "inm"], "Multi-pass lamin B receptor tethering heterochromatin to nuclear rim."),
            ("nuc_nebd_disassembly", "Nuclear envelope breakdown NEBD", "organelles", "dusty_plum", "mitosis_stage", "prophase", {}, ["nebd", "mitosis", "nuclear-envelope"], "Fragmenting nuclear envelope releasing condensed mitotic chromosomes."),
            ("nuc_ne_reformation_escrt", "Post-mitotic nuclear envelope sealing", "organelles", "sage_teal", "nucleus_envelope", "lamina", {"r": 36, "pores": 6, "badge": "phospho"}, ["ne-reformation", "escrt", "telophase"], "Reforming nuclear envelope sealed by ESCRT-III annular fusion."),
            ("nuc_multilobed_neutrophil", "Multilobed polymorphonuclear nucleus", "cells-immune", "dusty_plum", "mitochondrion", "network", {"cristae": 3}, ["polymorphonuclear", "neutrophil", "nucleus"], "Lobulated chromatin bridge nucleus typical of mature neutrophils."),
            ("nuc_senescence_sahf", "Senescence-associated heterochromatin foci", "organelles", "lab_graphite", "nucleus_envelope", "standard", {"r": 40, "pores": 6, "badge": "stress_burst"}, ["sahf", "senescence", "heterochromatin"], "Senescent nucleus containing dense DAPI-bright heterochromatin foci."),
            ("nuc_progeria_wrinkled", "Laminopathy wrinkled nuclear envelope", "organelles", "terracotta", "nucleus_envelope", "bleb", {"badge": "stress_burst"}, ["laminopathy", "progerin", "nuclear-bleb"], "Deformed blebbing nuclear envelope caused by defective lamina."),
            ("nuc_ran_gtp_gradient", "Ran-GTP nuclear transport gradient", "proteins-molecules", "sage_teal", "nuclear_pore_top", "top", {"r": 34, "badge": "gtp_cap"}, ["ran-gtp", "rcc1", "nuclear-transport"], "Ran-GTP gradient driving directional nuclear import and export."),
            ("nuc_nuclear_speckle_pair", "Coalescing nuclear speckles", "organelles", "sage_teal", "condensate_body", "fusion_droplets", {"badge": "cargo_dots"}, ["nuclear-speckle", "splicing", "llps"], "Two splicing speckles merging near active transcription sites."),
            ("nuc_cgas_micronucleus", "cGAS sensing ruptured micronucleus", "cells-immune", "terracotta", "nucleus_envelope", "micronucleus", {"badge": "stress_burst"}, ["cgas", "sting", "micronucleus"], "Cytosolic cGAS sensor accumulating on a ruptured micronucleus."),
            ("nuc_ribosome_subunit_exp", "Pre-60S ribosomal subunit export", "organelles", "muted_ochre", "nuclear_pore_top", "cross_section", {"badge": "arrow_up"}, ["ribosome-biogenesis", "export", "npc"], "Pre-ribosomal particle exported from nucleolus through nuclear pore."),
            ("nuc_nuclear_basket_upr", "Nuclear basket Tpr quality control", "organelles", "lab_graphite", "nuclear_pore_top", "cross_section", {"badge": "membrane_anchor"}, ["tpr", "nuclear-basket", "npc"], "NPC nuclear basket gating mRNP surveillance prior to export."),
            ("nuc_stress_body_hsf1", "Nuclear stress body HSF1", "organelles", "terracotta", "condensate_body", "droplet", {"lobes": 6, "r": 31, "cores": [(64, 64, 11)], "badge": "stress_burst"}, ["hsf1", "heat-shock", "nuclear-body"], "Heat-shock HSF1 nuclear stress body assembling on satellite III DNA."),
            ("nuc_daxx_atrx_pml", "ATRX-DAXX chromatin PML focus", "organelles", "dusty_plum", "condensate_body", "pml_ring", {"badge": "cargo_dots"}, ["atrx", "daxx", "pml"], "PML nuclear body chaperoning H3.3 histone deposition."),
            ("nuc_telomere_alt_apb", "ALT-associated PML body APB", "dna-rna-crispr", "muted_ochre", "condensate_body", "pml_ring", {"badge": "arrow_bi"}, ["apb", "telomere", "alt"], "Telomeric recombination cluster housed inside a PML body ring."),
        ],
    ),
    (
        "eb31_cytoskeleton_motors",
        "Cytoskeleton & Molecular Motors",
        [
            ("cyto_f_actin_helix", "F-actin double-helical filament", "proteins-molecules", "terracotta", "filament_network", "f_actin", {"subunits": 9}, ["f-actin", "cytoskeleton", "microfilament"], "Double-helical filamentous actin polymer of globular G-actin monomers."),
            ("cyto_f_actin_barbed_cap", "Capped F-actin barbed end", "proteins-molecules", "terracotta", "filament_network", "f_actin", {"subunits": 8, "badge": "gtp_cap"}, ["capz", "f-actin", "barbed-end"], "F-actin filament stabilized at its plus end by capping protein."),
            ("cyto_f_actin_tropomyosin", "Tropomyosin-stabilized actin filament", "proteins-molecules", "muted_ochre", "filament_network", "f_actin", {"subunits": 10}, ["tropomyosin", "f-actin", "sarcomere"], "Elongated ten-subunit F-actin filament stabilized along its groove."),
            ("cyto_arp23_dendritic", "Arp2/3 70-degree branched actin", "organelles", "terracotta", "filament_network", "arp23_branch", {}, ["arp23", "branched-actin", "lamellipodia"], "Dendritic actin network nucleated at 70-degree angles by Arp2/3."),
            ("cyto_lamellipodium_mesh", "Lamellipodium leading-edge mesh", "organelles", "sage_teal", "filament_network", "arp23_branch", {"badge": "arrow_up"}, ["lamellipodium", "migration", "arp23"], "Protrusive branched actin mesh pushing the leading plasma membrane."),
            ("cyto_filopodium_bundle", "Filopodium parallel actin bundle", "organelles", "terracotta", "filament_network", "filopodium", {}, ["filopodium", "fascin", "formin"], "Slender finger-like membrane protrusion packed with fascin-bundled actin."),
            ("cyto_filopodium_formin", "Formin-elongated filopodium tip", "organelles", "muted_ochre", "filament_network", "filopodium", {"badge": "arrow_up"}, ["formin", "mdia", "filopodium"], "Processively elongating filopodium driven by barbed-end formin dimer."),
            ("cyto_stress_fiber_bundle", "Actomyosin stress fiber", "organelles", "terracotta", "filament_network", "stress_fiber", {"strands": 4}, ["stress-fiber", "alpha-actinin", "contractility"], "Crosslinked parallel actomyosin bundle generating cellular traction."),
            ("cyto_actin_cortex_mesh", "Cortical actin-spectrin lattice", "organelles", "slate_blue", "er_network", "smooth_tubules", {}, ["actin-cortex", "spectrin", "membrane-skeleton"], "Submembrane polygonal actin-spectrin cortical meshwork."),
            ("cyto_cofilin_severing", "Cofilin actin filament severing", "proteins-molecules", "dusty_plum", "filament_network", "f_actin", {"subunits": 7, "badge": "stress_burst"}, ["cofilin", "severing", "actin-turnover"], "F-actin filament destabilized for cofilin-mediated severing."),
            ("cyto_microtubule_lattice", "Microtubule 13-protofilament tube", "organelles", "slate_blue", "microtubule_motor", "lattice", {}, ["microtubule", "tubulin", "protofilament"], "Hollow cylindrical microtubule built from alpha/beta-tubulin heterodimers."),
            ("cyto_mt_gtp_cap_growth", "Growing microtubule GTP-tubulin cap", "organelles", "sage_teal", "microtubule_motor", "lattice", {"badge": "gtp_cap"}, ["microtubule", "gtp-cap", "eb1"], "Polymerizing microtubule plus end stabilized by a GTP-tubulin cap."),
            ("cyto_mt_catastrophe", "Microtubule catastrophe peeling", "organelles", "terracotta", "microtubule_motor", "mt_catastrophe", {}, ["catastrophe", "depolymerization", "microtubule"], "Rapidly depolymerizing microtubule with outward-curling ram's-horn protofilaments."),
            ("cyto_mt_rescue_stabilize", "Microtubule rescue & MAP stabilization", "organelles", "slate_blue", "microtubule_motor", "mt_catastrophe", {"badge": "arrow_right"}, ["rescue", "tau", "microtubule"], "Microtubule transitioning from depolymerization back to regrowth."),
            ("cyto_mt_severing_katanin", "Katanin/spastin microtubule severing", "proteins-molecules", "muted_ochre", "microtubule_motor", "mt_catastrophe", {"badge": "stress_burst"}, ["katanin", "spastin", "severing"], "AAA+ severing enzyme extracting tubulin dimers to cut microtubule."),
            ("cyto_gamma_turc_ring", "Gamma-TuRC microtubule nucleator", "proteins-molecules", "dusty_plum", "centrosome_kinetochore", "centriole_cross", {"badge": "arrow_up"}, ["gamma-turc", "nucleation", "mtoc"], "Ring-shaped gamma-tubulin template nucleating 13-protofilament microtubule."),
            ("cyto_centrosome_aster", "Centrosome MTOC & microtubule aster", "organelles", "slate_blue", "centrosome_kinetochore", "centrosome", {"rays": 12}, ["centrosome", "mtoc", "aster"], "Orthogonal centriole pair in PCM cloud radiating twelve aster microtubules."),
            ("cyto_centriole_barrel", "Centriole 9-triplet cartwheel", "organelles", "dusty_plum", "centrosome_kinetochore", "centriole_cross", {}, ["centriole", "sas6", "triplet"], "Cross-section of 9-fold symmetric microtubule-triplet centriole barrel."),
            ("cyto_kinetochore_kfiber", "Trilaminar kinetochore & k-fiber", "organelles", "slate_blue", "centrosome_kinetochore", "kinetochore", {}, ["kinetochore", "centromere", "k-fiber"], "Mitotic sister chromatids linked via trilaminar kinetochores to k-fibers."),
            ("cyto_kinetochore_ndc80", "NDC80 microtubule-kinetochore coupler", "proteins-molecules", "sage_teal", "centrosome_kinetochore", "kinetochore", {"badge": "phospho"}, ["ndc80", "aurora-b", "kinetochore"], "Phospho-regulated NDC80 complex coupling k-fiber plus ends."),
            ("cyto_kinesin1_cargo", "Kinesin-1 anterograde motor & cargo", "proteins-molecules", "sage_teal", "microtubule_motor", "kinesin", {}, ["kinesin-1", "motor-protein", "anterograde"], "Two-headed kinesin-1 walking along microtubule carrying cargo vesicle."),
            ("cyto_kinesin1_atp_step", "Kinesin hand-over-hand ATP stepping", "proteins-molecules", "muted_ochre", "microtubule_motor", "kinesin", {"badge": "atp_burst"}, ["kinesin", "atpase", "stepping"], "Processive kinesin dimer hydrolyzing ATP for plus-end stepping."),
            ("cyto_kinesin5_eg5", "Kinesin-5 Eg5 bipolar crosslinker", "proteins-molecules", "terracotta", "microtubule_motor", "myosin", {"badge": "arrow_bi"}, ["kinesin-5", "eg5", "spindle"], "Bipolar tetrameric kinesin sliding antiparallel spindle microtubules apart."),
            ("cyto_kinesin13_depolym", "Kinesin-13 MCAK depolymerase", "proteins-molecules", "dusty_plum", "microtubule_motor", "mt_catastrophe", {"badge": "atp_burst"}, ["mcak", "kinesin-13", "depolymerase"], "Kinesin-13 motor destabilizing microtubule plus-end protofilaments."),
            ("cyto_dynein_dynactin", "Cytoplasmic dynein-dynactin complex", "proteins-molecules", "dusty_plum", "microtubule_motor", "dynein", {}, ["dynein", "dynactin", "retrograde"], "Twin AAA+ ring cytoplasmic dynein coupled to dynactin rod on microtubule."),
            ("cyto_dynein_retrograde", "Dynein retrograde cargo transport", "proteins-molecules", "slate_blue", "microtubule_motor", "dynein", {"badge": "arrow_right"}, ["dynein", "retrograde", "motor"], "Activated dynein-dynactin-adaptor complex walking toward minus end."),
            ("cyto_myosin2_bipolar", "Myosin II bipolar thick filament", "proteins-molecules", "terracotta", "microtubule_motor", "myosin", {}, ["myosin-ii", "sarcomere", "contractility"], "Bipolar myosin II filament engaging opposing actin filaments."),
            ("cyto_myosin2_nm2", "Non-muscle myosin II minifilament", "proteins-molecules", "muted_ochre", "microtubule_motor", "myosin", {"badge": "phospho"}, ["nm2", "myosin-ii", "mlck"], "Phosphorylation-activated non-muscle myosin II contractile minifilament."),
            ("cyto_myosin5_vesicle", "Myosin V processive vesicle stepper", "proteins-molecules", "terracotta", "microtubule_motor", "kinesin", {"badge": "arrow_right"}, ["myosin-v", "actin-motor", "melanosome"], "Long-lever-arm myosin V stepping processively along actin with vesicle."),
            ("cyto_myosin1_membrane", "Myosin I membrane-actin tether", "proteins-molecules", "sage_teal", "microtubule_motor", "kinesin", {"badge": "membrane_anchor"}, ["myosin-i", "microvilli", "tether"], "Single-headed myosin I bridging actin filament to plasma membrane."),
            ("cyto_myosin6_minus", "Myosin VI pointed-end actin motor", "proteins-molecules", "dusty_plum", "microtubule_motor", "kinesin", {"badge": "arrow_down"}, ["myosin-vi", "endocytosis", "actin-motor"], "Reverse-direction myosin VI pulling endocytic vesicles inward."),
            ("cyto_if_vimentin_rope", "Vimentin intermediate filament rope", "organelles", "sage_teal", "filament_network", "stress_fiber", {"strands": 3}, ["vimentin", "intermediate-filament", "mesenchymal"], "Non-polar coiled-coil vimentin intermediate filament rope."),
            ("cyto_if_keratin_bundle", "Keratin tonofilament bundle", "organelles", "muted_ochre", "filament_network", "stress_fiber", {"strands": 5}, ["keratin", "tonofilament", "epithelium"], "Tough five-strand epithelial keratin intermediate filament bundle."),
            ("cyto_if_neurofilament", "Axonal neurofilament triplet", "organelles", "slate_blue", "filament_network", "stress_fiber", {"strands": 4, "badge": "phospho"}, ["neurofilament", "axon", "caliber"], "Phosphorylated neurofilament side-arms setting axonal diameter."),
            ("cyto_if_desmin_zdisc", "Desmin sarcomeric intermediate filament", "organelles", "terracotta", "filament_network", "stress_fiber", {"strands": 3, "badge": "membrane_anchor"}, ["desmin", "muscle", "z-disc"], "Desmin intermediate filament scaffold linking Z-discs to sarcolemma."),
            ("cyto_if_gfap_astrocyte", "GFAP astrocyte intermediate filament", "organelles", "dusty_plum", "filament_network", "stress_fiber", {"strands": 4, "badge": "stress_burst"}, ["gfap", "astrocyte", "reactive-gliosis"], "Glial fibrillary acidic protein bundle upregulated in reactive glia."),
            ("cyto_septin_ring_collar", "Septin hetero-octamer ring collar", "organelles", "dusty_plum", "filament_network", "septin_ring", {}, ["septin", "diffusion-barrier", "cytoskeleton"], "Apolar septin filament ring acting as a membrane diffusion barrier."),
            ("cyto_septin_hourglass", "Septin cytokinetic hourglass", "organelles", "slate_blue", "filament_network", "septin_ring", {"badge": "arrow_bi"}, ["septin", "cytokinesis", "collar"], "Septin double-ring collar sculpting the cytokinetic cleavage furrow."),
            ("cyto_septin_cilia_gate", "Septin ciliary base diffusion gate", "organelles", "sage_teal", "filament_network", "septin_ring", {"badge": "membrane_anchor"}, ["septin", "cilium", "diffusion-barrier"], "Septin ring gating membrane protein entry at the ciliary base."),
            ("cyto_eb1_plus_tip", "EB1 microtubule +TIP comet", "proteins-molecules", "sage_teal", "microtubule_motor", "lattice", {"badge": "arrow_right"}, ["eb1", "plus-tip", "microtubule"], "EB1 comet tracking the growing GTP-cap of a microtubule plus end."),
            ("cyto_tau_mt_stabilizer", "Tau-bound axonal microtubule", "proteins-molecules", "muted_ochre", "microtubule_motor", "lattice", {"badge": "phospho"}, ["tau", "map", "axon"], "Microtubule lattice stabilized by bound tau repeat domains."),
            ("cyto_actin_treadmilling", "Actin filament treadmilling", "organelles", "terracotta", "filament_network", "f_actin", {"subunits": 9, "badge": "arrow_bi"}, ["treadmilling", "f-actin", "polymerization"], "Steady-state barbed-end assembly balanced by pointed-end disassembly."),
            ("cyto_plectin_crosslink", "Plectin cytolinker bridge", "proteins-molecules", "lab_graphite", "contact_site", "generic", {"tethers": 3, "x_l": 56, "x_r": 72}, ["plectin", "cytolinker", "intermediate-filament"], "Plectin cytolinker bridging intermediate filaments to actin and MTs."),
            ("cyto_spectrin_tetramer", "Spectrin-ankyrin cortical tetramer", "proteins-molecules", "terracotta", "filament_network", "stress_fiber", {"strands": 2, "badge": "membrane_anchor"}, ["spectrin", "ankyrin", "erythrocyte"], "Elastic spectrin-ankyrin tetramer supporting plasma membrane resilience."),
            ("cyto_wasp_wave_activ", "N-WASP/WAVE Arp2/3 activation", "proteins-molecules", "dusty_plum", "filament_network", "arp23_branch", {"badge": "phospho"}, ["wasp", "wave", "arp23"], "Activated nucleation-promoting factor driving Arp2/3 actin branching."),
            ("cyto_podosome_core", "Podosome actin core & integrin ring", "organelles", "sage_teal", "filament_network", "septin_ring", {"badge": "cargo_dots"}, ["podosome", "macrophage", "actin"], "Concentric podosome with dense actin core and adhesive ring."),
            ("cyto_sarcomere_unit", "Actomyosin sarcomere contractile unit", "organelles", "terracotta", "microtubule_motor", "myosin", {"badge": "ca_flux"}, ["sarcomere", "myosin", "actin"], "Calcium-activated sarcomere sliding thin actin over thick myosin."),
            ("cyto_mt_bundle_axon", "Crosslinked axonal microtubule bundle", "organelles", "slate_blue", "filament_network", "stress_fiber", {"strands": 4, "badge": "arrow_right"}, ["microtubule-bundle", "axon", "map2"], "Uniform-polarity microtubule bundle crosslinked along an axon."),
            ("cyto_dynein_cortex_pull", "Cortical NuMA-dynein spindle pull", "organelles", "dusty_plum", "microtubule_motor", "dynein", {"badge": "membrane_anchor"}, ["numa", "dynein", "spindle-orientation"], "Cortically anchored dynein pulling astral microtubules to orient spindle."),
            ("cyto_comet_tail_actin", "Listeria/vesicle actin comet tail", "organelles", "terracotta", "filament_network", "arp23_branch", {"badge": "arrow_right"}, ["actin-comet", "arp23", "motility"], "Propulsive branched actin comet tail driving intracellular motility."),
        ],
    ),
]


# ---------------------------------------------------------------------------
# Declarative Batch Catalogs: Batches 32..36 (250 icons)
# ---------------------------------------------------------------------------

BATCH_SPECS.extend([
    (
        "eb32_cilia_flagella_polarity",
        "Cilia, Flagella & Cell Polarity",
        [
            ("cil_primary_cilium", "Primary sensory cilium 9+0", "organelles", "slate_blue", "cilium_axoneme", "longitudinal", {}, ["primary-cilium", "sensory", "hedgehog"], "Longitudinal primary cilium emerging from basal body with IFT trains."),
            ("cil_axoneme_9plus2", "Motile 9+2 axoneme cross-section", "organelles", "sage_teal", "cilium_axoneme", "axoneme_9_2", {}, ["axoneme", "9+2", "motile-cilium"], "Cross-section of 9+2 motile axoneme with radial spokes and central pair."),
            ("cil_axoneme_9plus0", "Primary 9+0 axoneme cross-section", "organelles", "slate_blue", "cilium_axoneme", "axoneme_9_0", {}, ["axoneme", "9+0", "primary-cilium"], "Cross-section of 9+0 non-motile primary cilium lacking central pair."),
            ("cil_basal_body_9trip", "Ciliary basal body 9-triplet", "organelles", "dusty_plum", "centrosome_kinetochore", "centriole_cross", {"badge": "membrane_anchor"}, ["basal-body", "centriole", "ciliogenesis"], "Membrane-docked mother centriole basal body anchoring axoneme."),
            ("cil_transition_zone", "Ciliary transition zone Y-links", "organelles", "sage_teal", "cilium_axoneme", "longitudinal", {"badge": "membrane_anchor"}, ["transition-zone", "meks", "nphp", "cilium"], "Ciliary transition zone gating membrane and soluble protein entry."),
            ("cil_ift_b_anterograde", "IFT-B anterograde kinesin-2 train", "organelles", "slate_blue", "cilium_axoneme", "longitudinal", {"badge": "arrow_up"}, ["ift-b", "kinesin-2", "cilia"], "Anterograde IFT-B train powered by kinesin-2 toward ciliary tip."),
            ("cil_ift_a_retrograde", "IFT-A retrograde dynein-2 train", "organelles", "dusty_plum", "cilium_axoneme", "longitudinal", {"badge": "arrow_down"}, ["ift-a", "dynein-2", "cilia"], "Retrograde IFT-A train returning ciliary turnover cargo to base."),
            ("cil_bbsome_cargo_adapt", "BBSome ciliary GPCR adaptor", "proteins-molecules", "muted_ochre", "cilium_axoneme", "longitudinal", {"badge": "cargo_dots"}, ["bbsome", "gpcr", "cilia"], "BBSome coat complex exporting ciliary GPCRs across transition zone."),
            ("cil_hedgehog_smo_entry", "Hedgehog Smoothened ciliary entry", "receptors-membranes", "terracotta", "cilium_axoneme", "longitudinal", {"badge": "phospho"}, ["hedgehog", "smoothened", "primary-cilium"], "Activated Smoothened receptor accumulating in primary cilium."),
            ("cil_ciliary_pocket", "Invaginated ciliary pocket", "organelles", "sage_teal", "endocytosis_pit", "caveola", {"badge": "arrow_up"}, ["ciliary-pocket", "endocytosis", "cilium"], "Endocytically active ciliary pocket surrounding base of primary cilium."),
            ("cil_motile_dynein_arms", "Axonemal outer/inner dynein arms", "proteins-molecules", "terracotta", "cilium_axoneme", "axoneme_9_2", {"badge": "atp_burst"}, ["axonemal-dynein", "motility", "cilium"], "ATP-driven outer and inner dynein arms powering 9+2 doublet sliding."),
            ("cil_radial_spoke_pair", "Axonemal radial spoke complex", "proteins-molecules", "muted_ochre", "cilium_axoneme", "axoneme_9_2", {"badge": "phospho"}, ["radial-spoke", "central-pair", "motile-cilium"], "Radial spokes transmitting mechanical signals from central pair."),
            ("cil_nexin_dynein_reg", "Nexin-dynein regulatory complex N-DRC", "proteins-molecules", "lab_graphite", "cilium_axoneme", "axoneme_9_2", {"badge": "membrane_anchor"}, ["ndrc", "nexin", "axoneme"], "Elastic nexin linkers converting doublet sliding into ciliary bending."),
            ("cil_nodal_cilium_rotary", "Embryonic nodal 9+0 rotary cilium", "organelles", "dusty_plum", "cilium_axoneme", "axoneme_9_0", {"badge": "arrow_right"}, ["nodal-cilium", "left-right", "embryo"], "Tilted 9+0 nodal cilium generating leftward fluid flow."),
            ("cil_multiciliated_tuft", "Multiciliated epithelial brush", "cells-immune", "sage_teal", "cilium_axoneme", "microvilli", {"badge": "arrow_right"}, ["multiciliated", "airway", "mucociliary"], "Coordinated motile cilia tuft sweeping mucus across airway epithelium."),
            ("cil_sperm_flagellum", "Sperm flagellum 9+2+9 fibers", "organelles", "slate_blue", "cilium_axoneme", "axoneme_9_2", {"badge": "cargo_dots"}, ["flagellum", "sperm", "outer-dense-fibers"], "Sperm flagellar axoneme reinforced by outer dense fibers."),
            ("cil_photoreceptor_outer", "Photoreceptor connecting cilium", "organelles", "dusty_plum", "cilium_axoneme", "longitudinal", {"badge": "gtp_cap"}, ["photoreceptor", "connecting-cilium", "opsin"], "Modified sensory cilium trafficking opsin disks to outer segment."),
            ("cil_olfactory_cilia", "Olfactory sensory cilia tuft", "organelles", "muted_ochre", "cilium_axoneme", "microvilli", {"badge": "phospho"}, ["olfactory", "cilia", "chemosensation"], "Non-motile sensory cilia displaying olfactory GPCRs."),
            ("cil_ciliary_ectosome", "Ciliary tip ectosome shedding", "organelles", "terracotta", "er_network", "eres_bud", {"badge": "cargo_dots"}, ["ciliary-ectosome", "decapitation", "cilium"], "Bioactive ectosome budding from the distal tip of a primary cilium."),
            ("cil_ciliogenesis_vesicle", "Ciliary vesicle docking on centriole", "organelles", "sage_teal", "centrosome_kinetochore", "centrosome", {"rays": 8, "duplicating": False, "badge": "arrow_up"}, ["ciliogenesis", "mother-centriole", "rab8"], "Rab8/Rab11 ciliary vesicle capping mother centriole distal appendages."),
            ("cil_ciliary_resorption", "Mitotic ciliary resorption HDAC6", "organelles", "terracotta", "cilium_axoneme", "longitudinal", {"badge": "stress_burst"}, ["resorption", "aurora-a", "hdac6"], "Retracting primary cilium prior to cell-cycle mitotic entry."),
            ("cil_microvilli_brush", "Intestinal brush-border microvilli", "organelles", "sage_teal", "cilium_axoneme", "microvilli", {}, ["microvilli", "brush-border", "enterocyte"], "Uniform apical microvilli filled with villin-bundled actin cores."),
            ("cil_microvilli_terminal", "Microvillar terminal web spectrin", "organelles", "slate_blue", "cilium_axoneme", "microvilli", {"badge": "membrane_anchor"}, ["terminal-web", "microvilli", "spectrin"], "Apical microvilli rootlets anchored into horizontal terminal web."),
            ("cil_microvilli_interlink", "Intermicrovillar protocadherin adhesion", "receptors-membranes", "muted_ochre", "cilium_axoneme", "microvilli", {"badge": "ca_flux"}, ["imac", "protocadherin", "microvilli"], "Calcium-dependent tip links packing intestinal microvilli uniformly."),
            ("cil_stereocilia_staircase", "Cochlear hair-cell stereocilia staircase", "organelles", "terracotta", "cilium_axoneme", "stereocilia", {}, ["stereocilia", "hair-cell", "mechanotransduction"], "Graded-height actin stereocilia bundle linked by oblique tip links."),
            ("cil_stereocilia_tiplink", "Stereocilia CDH23-PCDH15 tip link", "receptors-membranes", "muted_ochre", "cilium_axoneme", "stereocilia", {"badge": "ca_flux"}, ["tip-link", "tmc1", "stereocilia"], "Mechanosensory tip link gating TMC1 calcium channels upon deflection."),
            ("cil_stereocilia_kinocil", "Kinocilium-guided stereocilia bundle", "organelles", "slate_blue", "cilium_axoneme", "stereocilia", {"badge": "arrow_right"}, ["kinocilium", "stereocilia", "polarity"], "Graded stereocilia staircase polarized toward the tallest kinocilium."),
            ("cil_apical_basal_cell", "Apical-basal polarized epithelial cell", "cells-immune", "sage_teal", "polarity_cell", "apical_basal", {}, ["apical-basal", "epithelium", "polarity"], "Columnar epithelial cell with distinct apical, lateral, and basal zones."),
            ("cil_par3_par6_apkc", "Apical Par3-Par6-aPKC polarity complex", "proteins-molecules", "slate_blue", "polarity_cell", "apical_basal", {"badge": "phospho"}, ["par3", "par6", "apkc", "polarity"], "Apical Par complex establishing tight-junction boundary and polarity."),
            ("cil_crumbs_apical_det", "Crumbs-Pals1-Patj apical determinant", "receptors-membranes", "terracotta", "polarity_cell", "apical_basal", {"badge": "arrow_up"}, ["crumbs", "apical", "epithelium"], "Transmembrane Crumbs complex expanding the apical membrane domain."),
            ("cil_scribble_basolateral", "Scribble-Dlg-Lgl basolateral module", "proteins-molecules", "dusty_plum", "polarity_cell", "apical_basal", {"badge": "membrane_anchor"}, ["scribble", "dlg", "lgl", "basolateral"], "Basolateral Scribble module antagonizing apical Par complex."),
            ("cil_epithelial_cyst_lumen", "Polarized 3D epithelial cyst lumen", "cells-immune", "sage_teal", "nucleus_envelope", "lamina", {"r": 38, "pores": 8}, ["epithelial-cyst", "lumenogenesis", "polarity"], "Spherical epithelial monolayer enclosing a central apical lumen."),
            ("cil_emt_polarity_loss", "EMT apical-basal polarity loss", "cells-immune", "terracotta", "polarity_cell", "apical_basal", {"badge": "stress_burst"}, ["emt", "polarity-loss", "mesenchymal"], "Disrupted epithelial polarity transitioning toward migratory phenotype."),
            ("cil_pcp_hex_sheet", "Planar cell polarity PCP hexagonal sheet", "cells-immune", "sage_teal", "polarity_cell", "pcp_hex", {}, ["pcp", "planar-polarity", "epithelium"], "Hexagonal epithelial sheet aligned along a unified planar polarity axis."),
            ("cil_pcp_vangl_frizzled", "PCP asymmetric Vangl-Frizzled domains", "receptors-membranes", "slate_blue", "polarity_cell", "pcp_hex", {"badge": "arrow_right"}, ["vangl", "frizzled", "celsr", "pcp"], "Asymmetrically segregated Vangl and Frizzled crescents across cells."),
            ("cil_pcp_cilia_orient", "PCP-oriented motile cilia flow", "cells-immune", "muted_ochre", "polarity_cell", "pcp_hex", {"badge": "arrow_bi"}, ["pcp", "cilia-orientation", "flow"], "Planar-polarized epithelial cells aligning basal foot beating axis."),
            ("cil_front_rear_polarity", "Migrating cell front-rear polarity", "cells-immune", "terracotta", "filament_network", "filopodium", {"badge": "arrow_up"}, ["front-rear", "chemotaxis", "migration"], "Leading-edge actin protrusion opposite retracting uropod rear."),
            ("cil_immune_synapse_mtoc", "Polarized MTOC at immune synapse", "cells-immune", "slate_blue", "centrosome_kinetochore", "centrosome", {"rays": 10, "badge": "arrow_up"}, ["immune-synapse", "mtoc", "t-cell"], "Centrosome translocated to plasma membrane for polarized secretion."),
            ("cil_neuronal_axon_pol", "Neuronal axon-dendrite polarity", "cells-immune", "dusty_plum", "microtubule_motor", "lattice", {"badge": "arrow_right"}, ["axon-initial-segment", "polarity", "neuron"], "Uniform plus-end-out axonal microtubule array defining neuronal polarity."),
            ("cil_apical_constriction", "Apical actomyosin constriction", "cells-immune", "terracotta", "polarity_cell", "apical_basal", {"badge": "arrow_down"}, ["apical-constriction", "morphogenesis", "gastrulation"], "Bottle-cell apical contraction driving epithelial sheet invagination."),
            ("cil_basal_body_rootlet", "Ciliary rootlet striated anchor", "organelles", "lab_graphite", "cilium_axoneme", "longitudinal", {"badge": "atp_burst"}, ["rootletin", "basal-body", "cilium"], "Striated rootletin fiber anchoring ciliary basal body into cytoplasm."),
            ("cil_flagellar_wave_beat", "Flagellar sinusoidal wave propagation", "organelles", "slate_blue", "filament_network", "f_actin", {"subunits": 11, "badge": "arrow_right"}, ["flagellum", "wave", "propulsion"], "Sinusoidal bending wave propagating along a motile flagellum."),
            ("cil_primary_cilium_ca", "Polycystin-1/2 ciliary Ca2+ flow sensor", "receptors-membranes", "muted_ochre", "cilium_axoneme", "longitudinal", {"badge": "ca_flux"}, ["polycystin", "pkd1", "pkd2", "cilium"], "Mechanosensory primary cilium opening polycystin Ca2+ channels."),
            ("cil_ciliary_gate_nphp", "NPHP-MKS transition zone complex", "proteins-molecules", "dusty_plum", "cilium_axoneme", "axoneme_9_0", {"badge": "phospho"}, ["nphp", "mks", "ciliopathy"], "Transition zone protein ring maintaining distinct ciliary lipid composition."),
            ("cil_intraflagellar_turn", "Ciliary tip IFT turnaround", "organelles", "sage_teal", "cilium_axoneme", "longitudinal", {"badge": "arrow_bi"}, ["ift-turnaround", "ciliary-tip", "kif7"], "Remodeling of anterograde IFT-B trains into retrograde IFT-A at tip."),
            ("cil_apical_endosome_pol", "Apical sorting endosome polarity", "organelles", "slate_blue", "vesicle_compartment", "early_endosome", {"badge": "phospho"}, ["apical-endosome", "polarity", "rab11a"], "Polarized apical recycling endosome delivering apical membrane cargo."),
            ("cil_basolateral_sorting", "Basolateral AP-1B clathrin sorting", "organelles", "terracotta", "golgi_stack", "tgn_export", {"cisternae": 3, "bow": 5, "y_top": 34, "span_y": 38, "badge": "arrow_down"}, ["ap1b", "basolateral", "sorting"], "TGN sorting carrier directing basolateral receptors below tight junctions."),
            ("cil_cilia_length_reg", "Ciliary length control kinase", "organelles", "muted_ochre", "cilium_axoneme", "longitudinal", {"badge": "atp_burst"}, ["cilium-length", "mak", "ick"], "Kinase-regulated balance of IFT assembly and tip disassembly."),
            ("cil_planar_cell_rosette", "Epithelial rosette intercalation", "cells-immune", "dusty_plum", "polarity_cell", "pcp_hex", {"badge": "phospho"}, ["rosette", "convergent-extension", "pcp"], "Multicellular epithelial rosette resolving along planar polarity axis."),
            ("cil_hepatocyte_canalicul", "Hepatocyte bile canalicular polarity", "cells-immune", "muted_ochre", "polarity_cell", "apical_basal", {"badge": "cargo_dots"}, ["hepatocyte", "bile-canaliculus", "polarity"], "Multipolarepithelial polarity with lateral apical bile canaliculus."),
        ],
    ),
    (
        "eb33_membrane_junctions",
        "Membrane Domains & Cell Junctions",
        [
            ("mem_clathrin_pit_early", "Clathrin-coated pit invagination", "receptors-membranes", "slate_blue", "endocytosis_pit", "clathrin", {"dynamin": False, "badge": "arrow_down"}, ["clathrin", "endocytosis", "ap2"], "Invaginating plasma membrane lined by polygonal clathrin triskelion coat."),
            ("mem_clathrin_dynamin", "Dynamin-mediated vesicle scission", "receptors-membranes", "terracotta", "endocytosis_pit", "clathrin", {"dynamin": True}, ["dynamin", "scission", "clathrin"], "Clathrin-coated pit constricted at its neck by GTPase dynamin collar."),
            ("mem_clathrin_triskelion", "Clathrin triskelion lattice coat", "proteins-molecules", "slate_blue", "vesicle_compartment", "dense_core", {"r": 32, "core_r": 18, "coat": 12}, ["clathrin", "triskelion", "cage"], "Geodesic clathrin-coated vesicle enclosing receptor-bound cargo."),
            ("mem_caveola_flask", "Caveola flask invagination", "receptors-membranes", "sage_teal", "endocytosis_pit", "caveola", {}, ["caveola", "caveolin-1", "cavin"], "Omega-shaped caveolar invagination stabilized by caveolin striations."),
            ("mem_caveola_flatten", "Mechanoprotective caveolar flattening", "receptors-membranes", "muted_ochre", "endocytosis_pit", "caveola", {"badge": "arrow_bi"}, ["caveola", "membrane-tension", "mechanobiology"], "Caveolar membrane reservoir poised to flatten under mechanical stretch."),
            ("mem_caveosome_rosette", "Clustered caveolar rosette", "organelles", "sage_teal", "vesicle_compartment", "mvb", {"ilvs": [(52, 54, 8), (76, 54, 8), (64, 74, 8.5)]}, ["caveolae", "rosette", "endocytosis"], "Multi-lobed grape-like cluster of interconnected caveolae."),
            ("mem_lipid_raft_gpi", "Lipid raft microdomain & GPI proteins", "receptors-membranes", "muted_ochre", "endocytosis_pit", "lipid_raft", {}, ["lipid-raft", "cholesterol", "sphingolipid", "gpi"], "Thickened liquid-ordered raft microdomain enriched in GPI-anchored proteins."),
            ("mem_lipid_raft_signaling", "Raft signaling cluster & Src kinase", "receptors-membranes", "terracotta", "endocytosis_pit", "lipid_raft", {"badge": "phospho"}, ["lipid-raft", "signaling", "microdomain"], "Phosphorylated receptor signaling cluster coalesced in a lipid raft."),
            ("mem_tight_junction_seal", "Tight junction claudin-occludin seal", "receptors-membranes", "slate_blue", "cell_junction", "tight", {}, ["tight-junction", "claudin", "occludin", "zo1"], "Paracellular barrier formed by kissing-point claudin sealing strands."),
            ("mem_tight_junction_pore", "Cation-selective claudin paracellular pore", "receptors-membranes", "sage_teal", "cell_junction", "tight", {"badge": "arrow_down"}, ["claudin-2", "paracellular", "tight-junction"], "Size- and charge-selective paracellular channel within tight junction."),
            ("mem_tight_junction_leak", "Disrupted leaky tight junction", "receptors-membranes", "terracotta", "cell_junction", "tight", {"badge": "stress_burst"}, ["barrier-dysfunction", "tight-junction", "inflammation"], "Inflammation-compromised tight junction with increased permeability."),
            ("mem_adherens_junction", "Adherens junction E-cadherin zipper", "receptors-membranes", "sage_teal", "cell_junction", "adherens", {}, ["adherens-junction", "e-cadherin", "beta-catenin"], "Trans-interacting E-cadherin zipper linked to cortical actin belt."),
            ("mem_adherens_ca_binding", "Calcium-dependent cadherin adhesion", "receptors-membranes", "muted_ochre", "cell_junction", "adherens", {"badge": "ca_flux"}, ["cadherin", "calcium", "adherens"], "Ca2+-rigidified cadherin ectodomains bridging adjacent epithelial cells."),
            ("mem_adherens_mechano", "Alpha-catenin mechanosensing junction", "receptors-membranes", "slate_blue", "cell_junction", "adherens", {"badge": "arrow_bi"}, ["alpha-catenin", "vinculin", "mechanotransduction"], "Tension-unfolded alpha-catenin recruiting vinculin at adherens junction."),
            ("mem_desmosome_plaque", "Desmosome plaque & keratin filaments", "receptors-membranes", "dusty_plum", "cell_junction", "desmosome", {}, ["desmosome", "desmoglein", "desmoplakin", "keratin"], "Spot-weld desmosome anchoring keratin intermediate filaments across cells."),
            ("mem_desmosome_hyperadh", "Hyper-adhesive mature desmosome", "receptors-membranes", "terracotta", "cell_junction", "desmosome", {"badge": "membrane_anchor"}, ["desmosome", "hyper-adhesion", "epidermis"], "Ca2+-independent hyper-adhesive desmosome resisting shear stress."),
            ("mem_hemidesmosome_basal", "Hemidesmosome alpha6beta4 integrin", "receptors-membranes", "dusty_plum", "cell_junction", "focal_adhesion", {"badge": "membrane_anchor"}, ["hemidesmosome", "integrin-a6b4", "laminin"], "Basal hemidesmosome riveting keratin filaments to basement membrane."),
            ("mem_gap_junction_connex", "Gap junction docked connexons", "receptors-membranes", "slate_blue", "cell_junction", "gap", {}, ["gap-junction", "connexin", "connexon"], "Docked hexameric connexon hemichannels forming direct cytosolic pores."),
            ("mem_gap_junction_ca_sig", "Gap junction calcium wave coupling", "receptors-membranes", "muted_ochre", "cell_junction", "gap", {"badge": "ca_flux"}, ["gap-junction", "calcium-wave", "syncytium"], "Intercellular Ca2+ and IP3 wave propagating through open gap junctions."),
            ("mem_gap_junction_closed", "Gated closed gap junction plaque", "receptors-membranes", "lab_graphite", "cell_junction", "gap", {"badge": "stress_burst"}, ["gap-junction", "gating", "connexin"], "Acidosis- or phosphorylation-gated closed gap junction channels."),
            ("mem_focal_adhesion_mat", "Mature focal adhesion & stress fiber", "receptors-membranes", "terracotta", "cell_junction", "focal_adhesion", {}, ["focal-adhesion", "integrin", "talin", "vinculin"], "Integrin-talin-vinculin plaque coupling ECM fibers to actin stress fibers."),
            ("mem_focal_adhesion_fak", "FAK/Src phosphorylated focal adhesion", "receptors-membranes", "muted_ochre", "cell_junction", "focal_adhesion", {"badge": "phospho"}, ["fak", "paxillin", "focal-adhesion"], "Mechanosignaling focal adhesion with active FAK-Src phosphorylation."),
            ("mem_nascent_adhesion", "Nascent lamellipodial integrin adhesion", "receptors-membranes", "sage_teal", "cell_junction", "focal_adhesion", {"badge": "arrow_right"}, ["nascent-adhesion", "integrin", "migration"], "Early integrin-ECM adhesion assembling beneath advancing leading edge."),
            ("mem_fibrillar_adhesion", "Fibrillar adhesion tensin-alpha5beta1", "receptors-membranes", "slate_blue", "cell_junction", "focal_adhesion", {"badge": "arrow_bi"}, ["fibrillar-adhesion", "tensin", "fibronectin"], "Elongated tensin-rich adhesion remodeling extracellular fibronectin."),
            ("mem_invadopodium_mmp", "Invadopodium ECM-degrading protrusion", "cells-immune", "terracotta", "filament_network", "filopodium", {"badge": "arrow_down"}, ["invadopodium", "mmp14", "invasion"], "Actin-rich cancer invadopodium secreting MMPs to breach basement membrane."),
            ("mem_podocyte_slit_diaph", "Slit diaphragm nephrin junction", "receptors-membranes", "sage_teal", "cell_junction", "adherens", {"badge": "arrow_down"}, ["slit-diaphragm", "nephrin", "podocyte"], "Specialized filtration junction bridging renal podocyte foot processes."),
            ("mem_tricellular_tight", "Tricellular tight junction tricellulin", "receptors-membranes", "slate_blue", "nuclear_pore_top", "top", {"r": 32, "badge": "membrane_anchor"}, ["tricellulin", "angulin", "tricellular"], "Tricellular sealing tube where three epithelial cells meet."),
            ("mem_tunneling_nanotube", "Tunneling nanotube TNT bridge", "cells-immune", "sage_teal", "mitosis_stage", "midbody", {"badge": "arrow_bi"}, ["tnt", "tunneling-nanotube", "intercellular"], "Open actin-supported membranous nanotube transferring organelles between cells."),
            ("mem_plasmodesmata_plant", "Plant plasmodesmata desmotubule", "receptors-membranes", "sage_teal", "cell_junction", "gap", {"badge": "membrane_anchor"}, ["plasmodesmata", "desmotubule", "plant"], "Cell-wall channel with central ER desmotubule linking plant cytoplasms."),
            ("mem_bilayer_asymmetry", "Phospholipid bilayer leaflet asymmetry", "receptors-membranes", "slate_blue", "membrane_complex", "generic", {"y_mem": 64, "tm": 1, "heads": 12}, ["bilayer", "flippase", "asymmetry"], "Asymmetric plasma membrane with distinct outer and inner lipid leaflets."),
            ("mem_flippase_atpase", "P4-ATPase aminophospholipid flippase", "receptors-membranes", "muted_ochre", "membrane_complex", "generic", {"y_mem": 64, "tm": 3, "badge": "atp_burst"}, ["flippase", "phosphatidylserine", "atpase"], "ATP-driven flippase translocating phosphatidylserine to inner leaflet."),
            ("mem_scramblase_tmem16f", "TMEM16F Ca2+ lipid scramblase", "receptors-membranes", "terracotta", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 13, "badge": "ca_flux"}, ["scramblase", "tmem16f", "ps-exposure"], "Calcium-activated scramblase exposing phosphatidylserine externally."),
            ("mem_bar_domain_curve", "N-BAR membrane curvature sensor", "proteins-molecules", "dusty_plum", "membrane_complex", "generic", {"y_mem": 68, "curve": 16, "tm": 2}, ["bar-domain", "amphiphysin", "curvature"], "Crescent BAR dimer sensing and sculpting positive membrane curvature."),
            ("mem_i_bar_protrusion", "I-BAR negative curvature protrusion", "proteins-molecules", "sage_teal", "membrane_complex", "generic", {"y_mem": 60, "curve": -16, "tm": 2}, ["i-bar", "irsp53", "filopodia"], "Inverted I-BAR scaffold inducing outward negative membrane curvature."),
            ("mem_piezo1_mechano", "Piezo1 mechanosensitive dome channel", "receptors-membranes", "slate_blue", "membrane_complex", "generic", {"y_mem": 66, "curve": 12, "tm": 4, "badge": "ca_flux"}, ["piezo1", "mechanotransduction", "calcium"], "Curved trimeric Piezo1 dome opening in response to membrane tension."),
            ("mem_bleb_cortex_detach", "Plasma membrane bleb expansion", "cells-immune", "terracotta", "nucleus_envelope", "bleb", {"badge": "arrow_up"}, ["membrane-bleb", "hydrostatic", "cortex"], "Pressurized membrane bleb ballooning from detached actin cortex."),
            ("mem_glycocalyx_mucin", "Apical glycocalyx mucin brush", "receptors-membranes", "muted_ochre", "endocytosis_pit", "lipid_raft", {"badge": "arrow_up"}, ["glycocalyx", "mucin", "proteoglycan"], "Dense carbohydrate-rich glycocalyx layer coating outer plasma membrane."),
            ("mem_feme_endophilin", "Fast endophilin-mediated endocytosis FEME", "receptors-membranes", "dusty_plum", "endocytosis_pit", "caveola", {"badge": "arrow_down"}, ["feme", "endophilin", "clathrin-independent"], "Clathrin-independent rapid tubular endocytic carrier driven by endophilin."),
            ("mem_clic_geec_carrier", "CLIC/GEEC tubular endocytic carrier", "receptors-membranes", "sage_teal", "vesicle_compartment", "early_endosome", {"badge": "membrane_anchor"}, ["clic-geec", "gpi-ap", "endocytosis"], "Clathrin- and dynamin-independent tubular GPI-cargo endocytic carrier."),
            ("mem_membrane_repair_anx", "Annexin plasma membrane wound patch", "receptors-membranes", "muted_ochre", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 14, "badge": "ca_flux"}, ["annexin", "membrane-repair", "wound"], "Ca2+-recruited annexin scaffold sealing a plasma membrane micro-tear."),
            ("mem_intercalated_disc", "Cardiac intercalated disc step junction", "receptors-membranes", "terracotta", "cell_junction", "desmosome", {"badge": "arrow_bi"}, ["intercalated-disc", "cardiomyocyte", "desmosome"], "Composite cardiac junction combining desmosomes, fascia adherens, and gap junctions."),
            ("mem_blood_brain_tight", "Blood-brain barrier endothelial junction", "receptors-membranes", "slate_blue", "cell_junction", "tight", {"badge": "membrane_anchor"}, ["bbb", "claudin-5", "endothelium"], "Ultra-tight claudin-5 endothelial junction restricting paracellular entry."),
            ("mem_immunological_syn", "T-cell immunological synapse cSMAC", "cells-immune", "sage_teal", "cell_junction", "adherens", {"badge": "phospho"}, ["immune-synapse", "csmac", "lfa1"], "Concentric adhesion and TCR signaling junction between T cell and APC."),
            ("mem_septate_junction", "Invertebrate septate ladder junction", "receptors-membranes", "lab_graphite", "cell_junction", "adherens", {"badge": "membrane_anchor"}, ["septate-junction", "neurexin", "barrier"], "Ladder-like paracellular septate junction bridging adjacent cells."),
            ("mem_myelin_paranode", "Myelin paranodal axoglial junction", "receptors-membranes", "dusty_plum", "cell_junction", "tight", {"badge": "phospho"}, ["paranode", "caspr", "myelin"], "Axoglial septate-like junction sealing myelin loops along node of Ranvier."),
            ("mem_snare_hemifusion", "Membrane hemifusion stalk intermediate", "receptors-membranes", "terracotta", "mitochondrion", "fusion", {"neck_h": 8}, ["hemifusion", "stalk", "membrane-fusion"], "Outer-leaflet lipid stalk intermediate preceding full fusion pore opening."),
            ("mem_vesicle_tether_catch", "MTC multisubunit tethering complex", "proteins-molecules", "slate_blue", "contact_site", "generic", {"tethers": 4, "x_l": 56, "x_r": 72}, ["tethering", "exocyst", "cog"], "Multisubunit tethering complex bridging incoming vesicle to membrane."),
            ("mem_integrin_inside_out", "Integrin inside-out conformational activation", "receptors-membranes", "sage_teal", "cell_junction", "focal_adhesion", {"badge": "arrow_up"}, ["integrin", "kindlin", "talin"], "Talin-kindlin binding switching integrin to high-affinity extended state."),
            ("mem_extracellular_matrix", "Basement membrane collagen-laminin mesh", "receptors-membranes", "lab_graphite", "er_network", "smooth_tubules", {"badge": "membrane_anchor"}, ["basement-membrane", "collagen-iv", "laminin"], "Crosslinked collagen IV and laminin polygonal basement membrane sheet."),
            ("mem_syndecan_heparan", "Syndecan transmembrane proteoglycan", "receptors-membranes", "dusty_plum", "endocytosis_pit", "lipid_raft", {"badge": "cargo_dots"}, ["syndecan", "heparan-sulfate", "ecm"], "Transmembrane syndecan core protein bearing heparan sulfate chains."),
        ],
    ),
    (
        "eb34_cell_cycle_division",
        "Cell Cycle, Mitosis & Division",
        [
            ("div_interphase_g1", "Interphase G1 growth nucleus", "cells-immune", "slate_blue", "nucleus_envelope", "standard", {"r": 37, "pores": 8, "badge": "arrow_right"}, ["g1-phase", "interphase", "cell-cycle"], "Diploid G1 cell with intact nuclear envelope and single centrosome."),
            ("div_s_phase_replication", "S-phase DNA replication factories", "cells-immune", "sage_teal", "nucleus_envelope", "standard", {"r": 39, "pores": 8, "badge": "phospho"}, ["s-phase", "dna-replication", "pcna"], "S-phase nucleus containing active PCNA replication foci."),
            ("div_g2_centrosome_dup", "G2 phase duplicated centrosomes", "cells-immune", "dusty_plum", "centrosome_kinetochore", "centrosome", {"rays": 10, "duplicating": True}, ["g2-phase", "centrosome-duplication", "plk4"], "Duplicating mother-daughter centriole pairs maturing in G2."),
            ("div_prophase_condense", "Mitotic prophase chromosome condensation", "cells-immune", "slate_blue", "mitosis_stage", "prophase", {}, ["prophase", "condensin", "mitosis"], "Condensing X-shaped mitotic chromosomes inside breaking nuclear envelope."),
            ("div_prometaphase_capt", "Prometaphase spindle capture", "cells-immune", "dusty_plum", "mitosis_stage", "prophase", {"badge": "arrow_bi"}, ["prometaphase", "nebd", "kinetochore"], "Microtubules searching and capturing kinetochores after NEBD."),
            ("div_metaphase_plate", "Metaphase plate chromosome alignment", "cells-immune", "slate_blue", "mitosis_stage", "metaphase", {}, ["metaphase", "spindle", "mitosis"], "Bipolar mitotic spindle aligning sister chromatids along equatorial plate."),
            ("div_metaphase_sac_check", "Spindle assembly checkpoint SAC", "cells-immune", "terracotta", "mitosis_stage", "metaphase", {"badge": "stress_burst"}, ["sac", "mad2", "cdc20", "checkpoint"], "Spindle assembly checkpoint monitoring amphitelic kinetochore tension."),
            ("div_anaphase_a_pull", "Anaphase A sister chromatid separation", "cells-immune", "sage_teal", "mitosis_stage", "anaphase", {}, ["anaphase-a", "separase", "mitosis"], "Separase-cleaved V-shaped sister chromatids migrating to opposite poles."),
            ("div_anaphase_b_elong", "Anaphase B spindle pole elongation", "cells-immune", "muted_ochre", "mitosis_stage", "anaphase", {"badge": "arrow_bi"}, ["anaphase-b", "kinesin-5", "spindle"], "Sliding interpolar microtubules driving spindle pole separation."),
            ("div_telophase_reform", "Telophase nuclear envelope reformation", "cells-immune", "dusty_plum", "mitosis_stage", "cytokinesis", {"badge": "phospho"}, ["telophase", "decondensation", "mitosis"], "Two daughter nuclei reforming as mitotic furrow ingresses."),
            ("div_cytokinesis_ring", "Cytokinetic actomyosin contractile ring", "cells-immune", "terracotta", "mitosis_stage", "cytokinesis", {}, ["cytokinesis", "contractile-ring", "rhoa"], "Pinching cleavage furrow driven by equatorial actomyosin contractile ring."),
            ("div_midbody_flemming", "Midbody & Flemming body bridge", "cells-immune", "slate_blue", "mitosis_stage", "midbody", {}, ["midbody", "flemming-body", "abscission"], "Intercellular cytokinetic bridge with electron-dense Flemming body."),
            ("div_escrt_abscission", "ESCRT-III cytokinetic abscission", "cells-immune", "sage_teal", "mitosis_stage", "midbody", {"badge": "arrow_down"}, ["escrt-iii", "abscission", "spastin"], "Final membrane scission severing the intercellular midbody bridge."),
            ("div_asymmetric_stem", "Asymmetric stem-cell division", "cells-immune", "dusty_plum", "mitosis_stage", "asymmetric", {}, ["asymmetric-division", "stem-cell", "numb"], "Polarized fate determinant crescent yielding unequal daughter cells."),
            ("div_asymmetric_oocyte", "Oocyte polar body extrusion", "cells-immune", "terracotta", "mitosis_stage", "asymmetric", {"badge": "arrow_right"}, ["polar-body", "oocyte", "meiosis"], "Highly asymmetric meiotic division extruding tiny polar body."),
            ("div_meiosis_i_chiasma", "Meiosis I bivalent & chiasma crossover", "dna-rna-crispr", "terracotta", "mitosis_stage", "chiasmata", {}, ["meiosis-i", "chiasma", "crossover", "recombination"], "Homologous chromosome bivalent joined by recombination chiasma."),
            ("div_synaptonemal_comp", "Synaptonemal complex zipper", "dna-rna-crispr", "dusty_plum", "cell_junction", "adherens", {"badge": "arrow_bi"}, ["synaptonemal-complex", "sycp1", "meiosis"], "Tripartite protein zipper synapsing homologous chromosomes in pachytene."),
            ("div_meiosis_i_anaphase", "Meiosis I reductional segregation", "cells-immune", "muted_ochre", "mitosis_stage", "anaphase", {"badge": "cargo_dots"}, ["meiosis-i", "reductional", "homologs"], "Homologous chromosomes separating while sister centromeres stay paired."),
            ("div_meiosis_ii_equat", "Meiosis II equational division", "cells-immune", "sage_teal", "mitosis_stage", "metaphase", {"badge": "arrow_bi"}, ["meiosis-ii", "haploid", "gametogenesis"], "Haploid sister chromatids aligning on Meiosis II metaphase plate."),
            ("div_centriole_plk4_dup", "PLK4-SAS6 procentriole duplication", "organelles", "slate_blue", "centrosome_kinetochore", "centrosome", {"rays": 8, "duplicating": True, "badge": "phospho"}, ["plk4", "sas6", "centriole-duplication"], "Orthogonal procentriole buds growing beside mother and daughter centrioles."),
            ("div_centrosome_amplif", "Supernumerary centrosome clustering", "cells-immune", "terracotta", "mitochondrion", "fragmented", {"centers": [(42, 46, 13), (86, 46, 13), (64, 84, 14)], "badge": "stress_burst"}, ["centrosome-amplification", "multipolar", "cancer"], "Clustered supernumerary centrosomes risking multipolar mitosis."),
            ("div_multipolar_spindle", "Tripolar abnormal mitotic spindle", "cells-immune", "terracotta", "centrosome_kinetochore", "centrosome", {"rays": 9, "badge": "stress_burst"}, ["multipolar-spindle", "aneuploidy", "cin"], "Aberrant tripolar spindle driving severe chromosomal missegregation."),
            ("div_lagging_chromosome", "Anaphase lagging chromosome bridge", "cells-immune", "terracotta", "mitosis_stage", "anaphase", {"badge": "stress_burst"}, ["lagging-chromosome", "merotelic", "aneuploidy"], "Merotelically attached chromatid lagging at the anaphase equator."),
            ("div_ultrafine_anaphase", "Ultrafine DNA anaphase bridge UFB", "dna-rna-crispr", "dusty_plum", "mitosis_stage", "midbody", {"badge": "stress_burst"}, ["ufb", "pich", "blm", "anaphase-bridge"], "Unresolved intertwined DNA thread stretched between segregating nuclei."),
            ("div_cohesin_ring_lock", "Cohesin ring sister-chromatid cohesion", "proteins-molecules", "sage_teal", "filament_network", "septin_ring", {"badge": "phospho"}, ["cohesin", "smc1", "smc3", "sister-chromatids"], "Tripartite SMC1-SMC3-RAD21 ring entrapping replicated sister chromatids."),
            ("div_condensin_loop_ext", "Condensin mitotic loop extrusion", "proteins-molecules", "slate_blue", "condensate_body", "cajal_coil", {"badge": "atp_burst"}, ["condensin", "loop-extrusion", "chromosome"], "ATP-driven condensin complex compacting mitotic chromosome loops."),
            ("div_aurora_b_cpc", "Chromosomal passenger complex Aurora B", "proteins-molecules", "muted_ochre", "centrosome_kinetochore", "kinetochore", {"badge": "atp_burst"}, ["aurora-b", "incenp", "cpc", "error-correction"], "Inner-centromere Aurora B kinase correcting erroneous kinetochore attachments."),
            ("div_cdk1_cyclinb_mpf", "CDK1-Cyclin B mitotic entry switch", "proteins-molecules", "terracotta", "mitosis_stage", "prophase", {"badge": "phospho"}, ["cdk1", "cyclin-b", "mpf"], "Phosphorylation wave driven by CDK1-Cyclin B triggering mitotic entry."),
            ("div_apcc_ubiquitin", "APC/C-Cdc20 anaphase ubiquitin ligase", "proteins-molecules", "muted_ochre", "mitosis_stage", "metaphase", {"badge": "ub_chain"}, ["apcc", "cdc20", "securin", "anaphase"], "APC/C polyubiquitinating securin and cyclin B to launch anaphase."),
            ("div_endoreduplication", "Endoreduplication polyploid cycle", "cells-immune", "dusty_plum", "nucleus_envelope", "nucleolus", {"r": 42, "pores": 10}, ["endoreduplication", "polyploidy", "megakaryocyte"], "Enlarged polyploid nucleus generated by S-phase cycles without mitosis."),
            ("div_cytokinesis_fail", "Binucleated cytokinesis-failure cell", "cells-immune", "terracotta", "mitosis_stage", "cytokinesis", {"badge": "stress_burst"}, ["binucleated", "tetraploidy", "cytokinesis-failure"], "Failed cleavage furrow yielding a binucleated tetraploid cell."),
            ("div_mitotic_rounding", "Mitotic cell rounding & cortex tension", "cells-immune", "sage_teal", "nucleus_envelope", "lamina", {"r": 38, "pores": 0, "badge": "arrow_bi"}, ["mitotic-rounding", "actomyosin", "ezrin"], "Spherical mitotic cell supported by stiffened isotropic actomyosin cortex."),
            ("div_spindle_orientation", "Astral spindle orientation NuMA-LGN", "cells-immune", "slate_blue", "mitosis_stage", "metaphase", {"badge": "membrane_anchor"}, ["spindle-orientation", "lgn", "numa"], "Cortical LGN-NuMA anchors aligning metaphase spindle axis."),
            ("div_centralspindlin", "Centralspindlin MKLP1-MgcRacGAP", "proteins-molecules", "sage_teal", "mitosis_stage", "midbody", {"badge": "phospho"}, ["centralspindlin", "mklp1", "cytokinesis"], "Centralspindlin bundling antiparallel central spindle microtubules."),
            ("div_midbody_remnant", "Post-mitotic midbody remnant", "organelles", "muted_ochre", "vesicle_compartment", "dense_core", {"r": 24, "core_r": 12, "coat": 6, "badge": "membrane_anchor"}, ["midbody-remnant", "stemness", "abscission"], "Inherited or released post-abscission midbody remnant organelle."),
            ("div_budding_yeast_neck", "Asymmetric budding division neck", "cells-immune", "muted_ochre", "mitochondrion", "fusion", {"neck_h": 12, "badge": "phospho"}, ["budding", "septin-neck", "asymmetric"], "Mother cell budding a smaller daughter across a septin-ringed neck."),
            ("div_binary_fission_ftsz", "Bacterial FtsZ Z-ring binary fission", "cells-immune", "sage_teal", "mitochondrion", "fission", {"rings": 2}, ["ftsz", "z-ring", "binary-fission"], "Prokaryotic cell constricting symmetrically via tubulin-like FtsZ Z-ring."),
            ("div_plant_phragmoplast", "Plant phragmoplast cell plate", "organelles", "sage_teal", "mitosis_stage", "cytokinesis", {"badge": "cargo_dots"}, ["phragmoplast", "cell-plate", "plant-cytokinesis"], "Golgi vesicles fusing along phragmoplast midline to build new cell wall."),
            ("div_syncytium_multinuc", "Multinucleated syncytium", "cells-immune", "dusty_plum", "mitochondrion", "fragmented", {"centers": [(38, 64, 15), (64, 64, 15), (90, 64, 15)]}, ["syncytium", "multinucleated", "myotube"], "Shared cytoplasm housing multiple nuclei after cell-cell fusion."),
            ("div_g0_quiescence", "G0 quiescent resting cell", "cells-immune", "lab_graphite", "nucleus_envelope", "standard", {"r": 35, "pores": 6}, ["g0-phase", "quiescence", "resting"], "Reversibly quiescent G0 cell with compact chromatin and low metabolism."),
            ("div_mitotic_catastrophe", "Mitotic catastrophe micronucleation", "cells-immune", "terracotta", "mitochondrion", "fragmented", {"centers": [(42, 46, 14), (82, 48, 12), (50, 82, 13), (84, 80, 10)], "badge": "stress_burst"}, ["mitotic-catastrophe", "cell-death", "micronuclei"], "Aberrant mitosis fragmenting into multiple irregular micronuclei."),
            ("div_kinetochore_syntelic", "Erroneous syntelic attachment", "organelles", "terracotta", "centrosome_kinetochore", "kinetochore", {"badge": "stress_burst"}, ["syntelic", "kinetochore", "error-correction"], "Both sister kinetochores erroneously captured by the same spindle pole."),
            ("div_kinetochore_amphitel", "Correct amphitelic biorientation", "organelles", "sage_teal", "centrosome_kinetochore", "kinetochore", {"badge": "arrow_bi"}, ["amphitelic", "biorientation", "kinetochore"], "Sister kinetochores bioriented under balanced tension to opposite poles."),
            ("div_mitotic_bookmarking", "Mitotic chromatin bookmarking", "dna-rna-crispr", "muted_ochre", "mitosis_stage", "chiasmata", {"badge": "phospho"}, ["bookmarking", "mitosis", "epigenetics"], "Transcription factors retained on condensed mitotic chromosomes."),
            ("div_pericentriolar_pcm", "Expanded mitotic PCM scaffold", "organelles", "dusty_plum", "centrosome_kinetochore", "centrosome", {"rays": 14}, ["pcm", "pericentrin", "centrosome"], "Mitotically expanded pericentriolar material nucleating dense spindle."),
            ("div_meiotic_bouquet", "Meiotic telomere bouquet clustering", "dna-rna-crispr", "slate_blue", "nucleus_envelope", "lamina", {"r": 38, "pores": 6, "badge": "arrow_right"}, ["telomere-bouquet", "meiosis", "linc"], "Telomeres clustered at one nuclear pole via LINC to align homologs."),
            ("div_polar_spindle_body", "Fungal spindle pole body SPB", "organelles", "lab_graphite", "nuclear_pore_top", "cross_section", {"badge": "arrow_bi"}, ["spb", "yeast", "mtoc"], "Nuclear-envelope-embedded spindle pole body nucleating intranuclear spindle."),
            ("div_nuclear_mitosis_cls", "Closed intranuclear mitosis", "cells-immune", "dusty_plum", "mitosis_stage", "metaphase", {"badge": "membrane_anchor"}, ["closed-mitosis", "yeast", "spindle"], "Mitotic spindle assembling inside an intact closed nuclear envelope."),
            ("div_mitotic_er_sheets", "Mitotic peripheral ER sheet remodeling", "organelles", "slate_blue", "er_network", "rough_sheets", {"sheets": 3, "ribosomes": False, "badge": "phospho"}, ["mitotic-er", "sheets", "remodeling"], "Concentric peripheral ER cisternae excluded from the mitotic spindle."),
            ("div_mitotic_mito_frag", "Mitotic Drp1 mitochondrial partitioning", "organelles", "terracotta", "mitochondrion", "fission", {"rings": 3, "badge": "phospho"}, ["mitotic-fission", "drp1", "partitioning"], "CDK1-phosphorylated Drp1 dividing mitochondria for equal inheritance."),
        ],
    ),
    (
        "eb35_peroxisome_lipid_droplet",
        "Peroxisomes, Lipid Droplets & Contact Sites",
        [
            ("pld_peroxisome_crystal", "Peroxisome crystalline urate core", "organelles", "sage_teal", "vesicle_compartment", "peroxisome", {"r": 35, "crystal_sides": 4}, ["peroxisome", "catalase", "urate-oxidase"], "Single-membrane peroxisome housing diamond crystalline enzyme core."),
            ("pld_peroxisome_hex_core", "Peroxisome hexagonal crystal core", "organelles", "slate_blue", "vesicle_compartment", "peroxisome", {"r": 35, "crystal_sides": 6}, ["peroxisome", "beta-oxidation", "crystal"], "Peroxisome containing hexagonal catalase-rich paracrystalline core."),
            ("pld_peroxisome_fission", "Peroxisome elongation & PEX11 fission", "organelles", "sage_teal", "mitochondrion", "fission", {"rings": 2, "badge": "cargo_dots"}, ["pex11", "peroxisome-fission", "drp1"], "Elongated peroxisome constricting via PEX11 and Drp1 division ring."),
            ("pld_peroxisome_denovo", "De novo ER-derived pre-peroxisome", "organelles", "slate_blue", "er_network", "eres_bud", {"badge": "membrane_anchor"}, ["pex3", "pex19", "peroxisome-biogenesis"], "Pre-peroxisomal vesicle budding from specialized ER subdomain."),
            ("pld_peroxisome_pex_imp", "PEX5/PEX14 peroxisomal matrix import", "receptors-membranes", "sage_teal", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 14, "peptide": True, "badge": "cargo_dots"}, ["pex5", "pts1", "peroxisome"], "Peroxisomal importomer translocating folded PTS1 matrix enzymes."),
            ("pld_pexophagy_autophag", "Pexophagy selective peroxisome turnover", "organelles", "sage_teal", "autophagy_cup", "autophagosome", {"cargo": "aggregate", "badge": "ub_chain"}, ["pexophagy", "nbr1", "autophagy"], "Autophagosome selectively engulfing ubiquitin-tagged peroxisome."),
            ("pld_glyoxysome_plant", "Plant glyoxysome glyoxylate cycle", "organelles", "muted_ochre", "vesicle_compartment", "peroxisome", {"r": 34, "crystal_sides": 5}, ["glyoxysome", "glyoxylate", "germination"], "Specialized plant peroxisome converting seed storage lipids to sugars."),
            ("pld_glycosome_trypan", "Kinetoplastid glycosome", "organelles", "dusty_plum", "vesicle_compartment", "peroxisome", {"r": 32, "crystal_sides": 6, "badge": "atp_burst"}, ["glycosome", "glycolysis", "peroxisome"], "Peroxisome-related glycosome compartmentalizing glycolytic enzymes."),
            ("pld_woronin_body", "Fungal Woronin body septal plug", "organelles", "terracotta", "vesicle_compartment", "peroxisome", {"r": 30, "crystal_sides": 6, "badge": "membrane_anchor"}, ["woronin-body", "hex1", "fungi"], "Dense peroxisome-derived crystalline plug sealing damaged fungal septa."),
            ("pld_perox_beta_oxid", "Peroxisomal VLCFA beta-oxidation", "organelles", "muted_ochre", "vesicle_compartment", "peroxisome", {"r": 35, "crystal_sides": 4, "badge": "arrow_bi"}, ["vlcfa", "abcd1", "beta-oxidation"], "Peroxisome oxidizing very-long-chain fatty acids and detoxifying H2O2."),
            ("pld_lipid_droplet_mat", "Mature monolayer lipid droplet", "organelles", "muted_ochre", "lipid_droplet_proteasome", "lipid_droplet", {"r": 35, "coat": 8}, ["lipid-droplet", "tag", "perilipin"], "Phospholipid-monolayer lipid droplet with TAG core and perilipin coat."),
            ("pld_lipid_droplet_large", "Unilocular adipocyte lipid droplet", "organelles", "muted_ochre", "lipid_droplet_proteasome", "lipid_droplet", {"r": 40, "coat": 6}, ["adipocyte", "unilocular", "lipid-droplet"], "Large neutral-lipid droplet filling mature white adipocyte cytoplasm."),
            ("pld_lipid_droplet_bud", "ER-to-lipid droplet seipin budding", "organelles", "muted_ochre", "lipid_droplet_proteasome", "ld_budding", {}, ["seipin", "ld-biogenesis", "er"], "Neutral lipid lens budding from ER bilayer through seipin collar."),
            ("pld_lipid_droplet_atgl", "ATGL/HSL neutral lipolysis", "organelles", "terracotta", "lipid_droplet_proteasome", "lipid_droplet", {"r": 32, "coat": 10, "badge": "phospho"}, ["atgl", "hsl", "lipolysis"], "Phospho-activated lipases mobilizing fatty acids from lipid droplet."),
            ("pld_lipid_droplet_fuse", "CIDE-mediated lipid droplet fusion", "organelles", "muted_ochre", "condensate_body", "fusion_droplets", {"badge": "arrow_right"}, ["fsp27", "cidec", "ld-fusion"], "Two lipid droplets coalescing via CIDE protein pore transfer."),
            ("pld_lipophagy_engulf", "Macrolipophagy droplet degradation", "organelles", "muted_ochre", "autophagy_cup", "autophagosome", {"cargo": "lipid", "badge": "arrow_down"}, ["lipophagy", "autophagy", "lipid-droplet"], "Double-membrane autophagosome sequestering neutral lipid droplet."),
            ("pld_nuclear_lipid_drop", "Intranuclear lipid droplet nLD", "organelles", "muted_ochre", "nucleus_envelope", "nucleolus", {"r": 38, "pores": 6, "badge": "cargo_dots"}, ["nuclear-ld", "hepatocyte", "lipid-droplet"], "Lipid droplet nestled inside the nucleoplasm near PML bodies."),
            ("pld_mcs_er_mito_mam", "ER-mitochondria contact site MAM", "organelles", "terracotta", "contact_site", "er_mito", {"tethers": 3, "x_l": 44, "x_r": 64}, ["mcs", "er-mito", "mam"], "ER cisterna closely apposed to mitochondrion via three tether bridges."),
            ("pld_mcs_er_pm_stim", "ER-plasma membrane STIM1-Orai1 SOCE", "receptors-membranes", "slate_blue", "contact_site", "er_pm", {"tethers": 3, "x_l": 32, "x_r": 62, "badge": "ca_flux"}, ["er-pm", "stim1", "orai1", "soce"], "Cortical ER STIM1 tethering plasma membrane Orai1 for Ca2+ entry."),
            ("pld_mcs_er_pm_esyt", "ER-PM extended-synaptotagmin E-Syt", "receptors-membranes", "sage_teal", "contact_site", "er_pm", {"tethers": 5, "x_l": 32, "x_r": 62}, ["esyt", "er-pm", "lipid-transfer"], "Extended-synaptotagmin tethers transferring glycerolipids at ER-PM."),
            ("pld_mcs_ld_mito", "Lipid droplet-mitochondria contact", "organelles", "muted_ochre", "contact_site", "ld_mito", {"tethers": 3, "x_l": 62, "x_r": 72}, ["ld-mito", "plin5", "fatty-acid"], "Peridroplet mitochondrion tethered to lipid droplet for beta-oxidation."),
            ("pld_mcs_ld_mito_fa", "LD-mitochondria fatty acid channeling", "organelles", "terracotta", "contact_site", "ld_mito", {"tethers": 2, "x_l": 62, "x_r": 72, "badge": "arrow_right"}, ["ld-mito", "lipolysis", "oxphos"], "Direct fatty acid channeling from lipid droplet into mitochondrion."),
            ("pld_mcs_lyso_perox", "Lysosome-peroxisome cholesterol contact", "organelles", "sage_teal", "contact_site", "generic", {"tethers": 3, "x_l": 60, "x_r": 68, "badge": "arrow_right"}, ["lyso-perox", "syt7", "cholesterol"], "Synaptotagmin-VII tethering lysosome to peroxisome for cholesterol transfer."),
            ("pld_mcs_er_golgi_cert", "ER-Golgi CERT ceramide transfer site", "organelles", "dusty_plum", "contact_site", "er_pm", {"tethers": 3, "x_l": 32, "x_r": 62, "badge": "arrow_bi"}, ["er-golgi", "cert", "osbp", "vap"], "VAP-CERT-OSBP bridge exchanging ceramide and PI4P between ER and Golgi."),
            ("pld_mcs_er_endosome", "ER-endosome VAP-protrudin contact", "organelles", "slate_blue", "contact_site", "generic", {"tethers": 3, "x_l": 60, "x_r": 68, "badge": "arrow_bi"}, ["er-endosome", "vap", "protrudin"], "ER-endosome tether regulating endosome positioning and fission."),
            ("pld_mcs_er_perox_acbd", "ER-peroxisome ACBD5-VAP contact", "organelles", "sage_teal", "contact_site", "generic", {"tethers": 4, "x_l": 60, "x_r": 68}, ["er-peroxisome", "acbd5", "vap"], "ACBD5-VAP tether supplying ER phospholipids for peroxisome growth."),
            ("pld_mcs_er_ld_bridge", "ER-lipid droplet membrane bridge", "organelles", "muted_ochre", "lipid_droplet_proteasome", "ld_budding", {"badge": "arrow_up"}, ["er-ld", "dfcp1", "dgat2"], "Continuous monolayer bridge transferring TAG enzymes from ER to LD."),
            ("pld_mcs_mito_lyso", "Mitochondria-lysosome Rab7-TBC1D15", "organelles", "terracotta", "contact_site", "ld_mito", {"tethers": 2, "x_l": 62, "x_r": 72, "badge": "gtp_cap"}, ["mito-lyso", "rab7", "fis1"], "Rab7-regulated lysosome-mitochondria contact marking fission sites."),
            ("pld_mcs_ld_perox", "Lipid droplet-peroxisome M1 spastin", "organelles", "muted_ochre", "contact_site", "generic", {"tethers": 2, "x_l": 60, "x_r": 68, "badge": "arrow_right"}, ["ld-peroxisome", "spastin", "abcd1"], "M1 spastin tethering lipid droplet to peroxisome for fatty acid transfer."),
            ("pld_mcs_nuc_vacuole", "Nucleus-vacuole junction NVJ", "organelles", "dusty_plum", "contact_site", "er_mito", {"tethers": 4, "x_l": 44, "x_r": 64}, ["nvj", "piecemeal-autophagy", "contact-site"], "Perinuclear contact site mediating piecemeal microautophagy of nucleus."),
            ("pld_proteasome_26s", "26S proteasome barrel & 19S caps", "proteins-molecules", "lab_graphite", "lipid_droplet_proteasome", "proteasome", {"caps": 2}, ["proteasome", "26s", "ups"], "Four-ring 20S catalytic barrel capped at both ends by 19S regulatory particles."),
            ("pld_proteasome_20s", "20S core proteasome cylinder", "proteins-molecules", "slate_blue", "lipid_droplet_proteasome", "proteasome", {"caps": 0}, ["proteasome-20s", "catalytic-core", "proteolysis"], "Uncapped 20S proteasome core degrading intrinsically disordered proteins."),
            ("pld_proteasome_single", "Singly capped 26S proteasome", "proteins-molecules", "dusty_plum", "lipid_droplet_proteasome", "proteasome", {"caps": 1}, ["proteasome", "19s", "ubiquitin"], "20S proteasome core bound by a single 19S regulatory particle."),
            ("pld_proteasome_ub_sub", "Proteasome ubiquitin-tagged proteolysis", "proteins-molecules", "terracotta", "lipid_droplet_proteasome", "proteasome", {"caps": 2, "badge": "ub_chain"}, ["ubiquitin", "proteasome", "degradation"], "26S proteasome engaging a polyubiquitinated substrate for unfolding."),
            ("pld_immunoproteasome", "Immunoproteasome antigen processing", "cells-immune", "sage_teal", "lipid_droplet_proteasome", "proteasome", {"caps": 2, "badge": "cargo_dots"}, ["immunoproteasome", "mhc-i", "lmp2"], "IFN-gamma-induced immunoproteasome generating MHC-I antigenic peptides."),
            ("pld_proteasome_storage", "Proteasome storage granule PSG", "organelles", "lab_graphite", "condensate_body", "droplet", {"lobes": 6, "r": 32, "badge": "stress_burst"}, ["psg", "proteasome", "quiescence"], "Reversible cytoplasmic condensate storing inactive proteasomes during starvation."),
            ("pld_aggresome_mtoc", "Perinuclear aggresome & vimentin cage", "organelles", "terracotta", "condensate_body", "pml_ring", {"badge": "ub_chain"}, ["aggresome", "hdac6", "vimentin", "proteostasis"], "Dynein-collected misfolded protein aggresome caged by vimentin at MTOC."),
            ("pld_amyloid_inclusion", "Fibrillar amyloid inclusion body", "organelles", "lab_graphite", "condensate_body", "cajal_coil", {"badge": "ub_chain"}, ["amyloid", "inclusion-body", "proteostasis"], "Insoluble cross-beta fibrillar protein inclusion resisting degradation."),
            ("pld_junq_inq_compart", "JUNQ/INQ quality-control compartment", "organelles", "dusty_plum", "condensate_body", "droplet", {"lobes": 5, "r": 30, "badge": "ub_chain"}, ["junq", "inq", "proteostasis"], "Juxtanuclear quality-control condensate concentrating ubiquitylated proteins."),
            ("pld_ipod_insoluble", "IPOD insoluble protein deposit", "organelles", "terracotta", "vesicle_compartment", "dense_core", {"r": 34, "core_r": 24, "coat": 0, "badge": "stress_burst"}, ["ipod", "amyloid", "proteostasis"], "Peripheral dense insoluble protein deposit sequestering amyloid aggregates."),
            ("pld_chaperonin_groel", "TRiC/CCT chaperonin folding barrel", "proteins-molecules", "slate_blue", "nuclear_pore_top", "top", {"r": 33, "badge": "atp_burst"}, ["tric", "cct", "chaperonin"], "Eight-fold symmetric ATP-dependent chaperonin chamber folding actin/tubulin."),
            ("pld_tripartite_mcs", "Three-way ER-LD-mitochondria contact", "organelles", "muted_ochre", "mitochondrion", "fragmented", {"centers": [(42, 46, 16), (86, 46, 16), (64, 82, 17)], "badge": "arrow_bi"}, ["tripartite-mcs", "er-ld-mito", "metabolism"], "Three-way metabolic hub uniting ER, lipid droplet, and mitochondrion."),
            ("pld_foam_cell_droplets", "Macrophage foam-cell lipid droplets", "cells-immune", "muted_ochre", "mitochondrion", "fragmented", {"centers": [(38, 44, 14), (70, 40, 13), (90, 62, 13), (48, 80, 15), (78, 84, 12)]}, ["foam-cell", "atherosclerosis", "lipid-droplets"], "Cluster of cholesteryl-ester-rich lipid droplets inside a foam cell."),
            ("pld_steroid_ld_mito", "Steroidogenic LD-mitochondria pair", "organelles", "terracotta", "contact_site", "ld_mito", {"tethers": 3, "x_l": 62, "x_r": 72, "badge": "phospho"}, ["steroidogenesis", "star", "cholesterol"], "Cholesterol-rich droplet transferring substrate to steroidogenic mitochondrion."),
            ("pld_perox_ros_catalase", "Peroxisomal catalase H2O2 detoxification", "organelles", "sage_teal", "vesicle_compartment", "peroxisome", {"r": 33, "crystal_sides": 4, "badge": "stress_burst"}, ["catalase", "ros", "peroxisome"], "Peroxisome neutralizing hydrogen peroxide via abundant matrix catalase."),
            ("pld_ld_innate_immune", "Antimicrobial lipid droplet viperin", "cells-immune", "sage_teal", "lipid_droplet_proteasome", "lipid_droplet", {"r": 33, "coat": 12, "badge": "stress_burst"}, ["innate-immunity", "viperin", "lipid-droplet"], "Immune-activated lipid droplet armed with antimicrobial proteins."),
            ("pld_perox_plasmalogen", "Peroxisomal plasmalogen ether-lipid", "organelles", "dusty_plum", "vesicle_compartment", "peroxisome", {"r": 34, "crystal_sides": 4, "badge": "cargo_dots"}, ["plasmalogen", "ether-lipid", "myelin"], "Peroxisome initiating ether-phospholipid biosynthesis for myelin."),
            ("pld_lipid_transfer_lpt", "Bridge-like lipid transfer protein VPS13", "proteins-molecules", "slate_blue", "contact_site", "er_pm", {"tethers": 2, "x_l": 32, "x_r": 62, "badge": "arrow_right"}, ["vps13", "atg2", "bulk-lipid-transfer"], "Hydrophobic-groove bridge protein channeling bulk phospholipids across cleft."),
            ("pld_er_whorl_lipid", "Phospholipid-rich ER whorl", "organelles", "muted_ochre", "nucleus_envelope", "nucleolus", {"r": 36, "pores": 0, "badge": "cargo_dots"}, ["er-whorl", "lipid-synthesis", "membrane"], "Concentric smooth ER whorl expanding during hyperactive lipogenesis."),
            ("pld_proteasome_nuclear", "Nuclear proteasome condensate", "organelles", "slate_blue", "lipid_droplet_proteasome", "proteasome", {"caps": 2, "badge": "stress_burst"}, ["nuclear-proteasome", "osmotic-stress", "ups"], "Active 26S proteasome recruited to nuclear degradation condensate."),
        ],
    ),
    (
        "eb36_specialized_organelles",
        "Specialized & Tissue-Specific Organelles",
        [
            ("spec_melanosome_s1", "Melanosome stage I premelanosome", "organelles", "dusty_plum", "vesicle_compartment", "mvb", {"ilvs": [(56, 58, 7), (74, 62, 6.5), (60, 74, 6)]}, ["melanosome", "stage-i", "pmel"], "Vacuolar stage I premelanosome beginning intraluminal PMEL assembly."),
            ("spec_melanosome_s2", "Melanosome stage II PMEL fibrils", "organelles", "muted_ochre", "vesicle_compartment", "melanosome", {"stage": 2}, ["melanosome", "stage-ii", "pmel-fibrils"], "Ellipsoidal stage II melanosome filled with parallel amyloid PMEL fibrils."),
            ("spec_melanosome_s3", "Melanosome stage III melanin deposition", "organelles", "terracotta", "vesicle_compartment", "melanosome", {"stage": 3}, ["melanosome", "stage-iii", "tyrosinase"], "Stage III melanosome depositing melanin pigment onto PMEL striations."),
            ("spec_melanosome_s4", "Melanosome stage IV mature melanized", "organelles", "lab_graphite", "vesicle_compartment", "melanosome", {"stage": 4}, ["melanosome", "stage-iv", "melanin"], "Electron-dense stage IV melanosome packed with mature eumelanin."),
            ("spec_weibel_palade", "Weibel-Palade body vWF tubules", "organelles", "terracotta", "vesicle_compartment", "weibel_palade", {}, ["weibel-palade", "vwf", "endothelium"], "Cigar-shaped endothelial Weibel-Palade body containing coiled vWF tubules."),
            ("spec_wpb_exocytosis", "Weibel-Palade body vWF string release", "organelles", "terracotta", "vesicle_compartment", "weibel_palade", {"badge": "ca_flux"}, ["weibel-palade", "hemostasis", "p-selectin"], "Ca2+-triggered Weibel-Palade body secreting von Willebrand factor."),
            ("spec_acrosome_cap", "Sperm acrosome cap & nucleus", "organelles", "slate_blue", "specialized_organelle", "acrosome", {}, ["acrosome", "sperm", "fertilization"], "Crescent acrosomal vesicle capping anterior sperm head nucleus."),
            ("spec_acrosome_reaction", "Acrosome reaction exocytic release", "organelles", "terracotta", "specialized_organelle", "acrosome", {"badge": "ca_flux"}, ["acrosome-reaction", "zona-pellucida", "fertilization"], "Calcium-triggered acrosomal exocytosis releasing zona-digesting enzymes."),
            ("spec_sr_triad_skeletal", "Skeletal muscle SR & T-tubule triad", "organelles", "terracotta", "er_network", "sr_triad", {}, ["sarcoplasmic-reticulum", "t-tubule", "triad", "ryr1"], "Two SR terminal cisternae flanking a central T-tubule via RyR1 feet."),
            ("spec_sr_diad_cardiac", "Cardiac muscle SR-T-tubule diad", "organelles", "muted_ochre", "er_network", "sr_triad", {"badge": "ca_flux"}, ["cardiac-diad", "ryr2", "ec-coupling"], "Cardiac excitation-contraction coupling junction releasing Ca2+."),
            ("spec_t_tubule_dhpr", "T-tubule Cav1.1 DHPR voltage sensor", "receptors-membranes", "slate_blue", "membrane_complex", "channel_pore", {"y_mem": 64, "w_lobe": 15, "badge": "phospho"}, ["t-tubule", "dhpr", "cav1.1"], "Transverse tubule voltage-gated calcium channel coupled to SR."),
            ("spec_synaptic_bouton", "Presynaptic bouton & synaptic vesicles", "organelles", "slate_blue", "specialized_organelle", "synaptic_bouton", {}, ["synaptic-vesicle", "active-zone", "synapse"], "Presynaptic terminal with docked and reserve synaptic vesicle pools."),
            ("spec_synaptic_ca_exoc", "Calcium-triggered synaptic exocytosis", "organelles", "muted_ochre", "specialized_organelle", "synaptic_bouton", {"badge": "ca_flux"}, ["synaptotagmin", "snare", "neurotransmitter"], "Action-potential Ca2+ influx triggering rapid synaptic vesicle fusion."),
            ("spec_synaptic_vesicle", "Single synaptic vesicle VGLUT/SV2", "organelles", "slate_blue", "vesicle_compartment", "dense_core", {"r": 27, "core_r": 14, "coat": 10}, ["synaptic-vesicle", "vglut", "synaptobrevin"], "40 nm neurotransmitter-filled synaptic vesicle bearing v-SNAREs."),
            ("spec_dense_core_ves", "Neuropeptide dense-core vesicle DCV", "organelles", "dusty_plum", "vesicle_compartment", "dense_core", {"r": 32, "core_r": 22, "coat": 8}, ["dcv", "neuropeptide", "chromogranin"], "Large 100 nm dense-core vesicle storing neuropeptides and catecholamines."),
            ("spec_ribbon_synapse", "Retinal/hair-cell synaptic ribbon", "organelles", "terracotta", "specialized_organelle", "synaptic_bouton", {"badge": "arrow_down"}, ["ribbon-synapse", "ribeye", "retina"], "Active-zone synaptic ribbon tethering continuous stream of vesicles."),
            ("spec_zymogen_granule", "Pancreatic acinar zymogen granule", "organelles", "muted_ochre", "vesicle_compartment", "dense_core", {"r": 36, "core_r": 27, "coat": 6}, ["zymogen-granule", "pancreas", "exocrine"], "Large dense zymogen granule storing inactive digestive proenzymes."),
            ("spec_insulin_granule", "Beta-cell insulin crystal granule", "organelles", "slate_blue", "vesicle_compartment", "peroxisome", {"r": 33, "crystal_sides": 6, "badge": "ca_flux"}, ["insulin-granule", "beta-cell", "zinc-crystal"], "Secretory granule with dense crystalline hexameric insulin-zinc core."),
            ("spec_mast_cell_granule", "Mast cell histamine secretory granule", "cells-immune", "terracotta", "vesicle_compartment", "lysosome", {"r": 35, "spikes": 10}, ["mast-cell", "histamine", "degranulation"], "Proteoglycan-packed mast cell granule poised for allergic degranulation."),
            ("spec_cytotoxic_granule", "CTL/NK perforin-granzyme lytic granule", "cells-immune", "terracotta", "vesicle_compartment", "mvb", {"ilvs": [(52, 54, 7), (74, 56, 7), (64, 74, 8)], "badge": "arrow_up"}, ["lytic-granule", "perforin", "granzyme"], "Dual-function secretory lysosome armed with perforin and granzymes."),
            ("spec_platelet_alpha", "Platelet alpha-granule", "cells-immune", "sage_teal", "vesicle_compartment", "dense_core", {"r": 31, "core_r": 19, "coat": 6, "badge": "cargo_dots"}, ["platelet", "alpha-granule", "pdgf"], "Platelet secretory granule storing coagulation and growth factors."),
            ("spec_platelet_dense", "Platelet delta dense-body granule", "cells-immune", "lab_graphite", "vesicle_compartment", "dense_core", {"r": 28, "core_r": 21, "coat": 4, "badge": "ca_flux"}, ["platelet", "dense-granule", "adp", "serotonin"], "Electron-dense platelet granule loaded with ADP, serotonin, and Ca2+."),
            ("spec_neutrophil_azuroph", "Neutrophil azurophil primary granule", "cells-immune", "dusty_plum", "vesicle_compartment", "lysosome", {"r": 33, "spikes": 8, "badge": "stress_burst"}, ["azurophil", "mpo", "neutrophil"], "Myeloperoxidase- and elastase-rich primary neutrophil granule."),
            ("spec_lamellar_body", "Alveolar type II lamellar body", "organelles", "sage_teal", "nucleus_envelope", "nucleolus", {"r": 37, "pores": 0}, ["lamellar-body", "surfactant", "pneumocyte"], "Concentric phospholipid-bilayer organelle secreting pulmonary surfactant."),
            ("spec_birbeck_granule", "Langerhans cell Birbeck granule", "cells-immune", "slate_blue", "vesicle_compartment", "weibel_palade", {"badge": "membrane_anchor"}, ["birbeck-granule", "langerin", "langerhans"], "Tennis-racket rod organelle formed by langerin in skin Langerhans cells."),
            ("spec_plant_vacuole", "Plant central turgor vacuole", "organelles", "sage_teal", "vesicle_compartment", "vacuole", {}, ["vacuole", "tonoplast", "turgor", "plant"], "Large tonoplast-bounded central vacuole maintaining plant cell turgor."),
            ("spec_protein_storage_vac", "Seed protein storage vacuole PSV", "organelles", "muted_ochre", "vesicle_compartment", "vacuole", {"badge": "cargo_dots"}, ["psv", "vacuole", "seed"], "Plant storage vacuole packed with globoid and crystalloid protein reserves."),
            ("spec_contractile_vac", "Protist stellate contractile vacuole", "organelles", "slate_blue", "specialized_organelle", "contractile_vacuole", {"canals": 6}, ["contractile-vacuole", "osmoregulation", "protist"], "Stellate osmoregulatory vacuole with six radiating water-collecting canals."),
            ("spec_contractile_vac8", "Dilated 8-canal contractile vacuole", "organelles", "sage_teal", "specialized_organelle", "contractile_vacuole", {"canals": 8, "badge": "arrow_up"}, ["contractile-vacuole", "systole", "osmoregulation"], "Eight-canal contractile vacuole expelling excess cytosolic water."),
            ("spec_chloroplast_grana", "Chloroplast thylakoid grana & stroma", "organelles", "sage_teal", "specialized_organelle", "chloroplast", {}, ["chloroplast", "thylakoid", "grana", "photosynthesis"], "Double-membrane chloroplast with stacked thylakoid grana and stroma lamellae."),
            ("spec_chloroplast_atp", "Chloroplast light-reaction ATP synthesis", "organelles", "sage_teal", "specialized_organelle", "chloroplast", {"badge": "atp_burst"}, ["chloroplast", "photosystem", "atp"], "Photosynthetically active chloroplast generating stromal ATP and NADPH."),
            ("spec_amyloplast_starch", "Amyloplast starch-grain plastid", "organelles", "muted_ochre", "specialized_organelle", "amyloplast", {}, ["amyloplast", "starch", "gravitropism", "plastid"], "Non-pigmented plastid packed with concentric semicrystalline starch grains."),
            ("spec_chromoplast_carot", "Chromoplast carotenoid crystal plastid", "organelles", "terracotta", "specialized_organelle", "amyloplast", {"badge": "cargo_dots"}, ["chromoplast", "carotenoid", "plastid"], "Pigment-storing plastid housing crystalline carotenoid inclusions."),
            ("spec_etioplast_prolam", "Dark-grown etioplast prolamellar body", "organelles", "muted_ochre", "vesicle_compartment", "peroxisome", {"r": 36, "crystal_sides": 6}, ["etioplast", "prolamellar", "plastid"], "Pre-photosynthetic plastid with semicrystalline tubular prolamellar lattice."),
            ("spec_elaioplast_oil", "Elaioplast plastoglobule lipid plastid", "organelles", "muted_ochre", "vesicle_compartment", "mvb", {"ilvs": [(50, 52, 8), (74, 52, 8), (62, 70, 9), (48, 76, 6), (78, 76, 6)]}, ["elaioplast", "plastoglobule", "lipid"], "Lipid-storing plastid filled with neutral-lipid plastoglobules."),
            ("spec_proplastid_stem", "Meristematic proplastid precursor", "organelles", "sage_teal", "mitochondrion", "cutaway", {"cristae": 2, "rx": 36, "ry": 24, "dots": 3}, ["proplastid", "meristem", "plastid"], "Undifferentiated double-membrane proplastid with nascent internal vesicles."),
            ("spec_hydrogenosome", "Anaerobic hydrogenosome", "organelles", "dusty_plum", "mitochondrion", "cutaway", {"cristae": 2, "rx": 40, "ry": 26, "dots": 3, "badge": "atp_burst"}, ["hydrogenosome", "anaerobic", "mro"], "Mitochondrion-related organelle generating ATP and H2 under anoxia."),
            ("spec_mitosome_fe_s", "Minimalist mitosome Fe-S organelle", "organelles", "lab_graphite", "vesicle_compartment", "dense_core", {"r": 26, "core_r": 14, "coat": 0, "badge": "cargo_dots"}, ["mitosome", "fe-s-cluster", "mro"], "Reduced double-membrane mitochondrion-related organelle for Fe-S assembly."),
            ("spec_apicoplast_paras", "Apicomplexan four-membrane apicoplast", "organelles", "dusty_plum", "nucleus_envelope", "nucleolus", {"r": 38, "pores": 0, "badge": "cargo_dots"}, ["apicoplast", "plastid", "endosymbiosis"], "Four-membrane relic plastid essential for isoprenoid biosynthesis."),
            ("spec_carboxysome_bact", "Cyanobacterial icosahedral carboxysome", "organelles", "sage_teal", "vesicle_compartment", "peroxisome", {"r": 34, "crystal_sides": 6, "badge": "arrow_bi"}, ["carboxysome", "rubisco", "bmc"], "Protein-shell bacterial microcompartment concentrating CO2 around RuBisCO."),
            ("spec_magnetosome_chain", "Bacterial magnetosome magnetite chain", "organelles", "lab_graphite", "filament_network", "f_actin", {"subunits": 7, "badge": "arrow_right"}, ["magnetosome", "magnetite", "magnetotaxis"], "Cytoskeleton-aligned chain of membrane-enclosed magnetite crystals."),
            ("spec_acidocalcisome", "Acidocalcisome polyphosphate store", "organelles", "dusty_plum", "vesicle_compartment", "lysosome", {"r": 32, "spikes": 6, "badge": "ca_flux"}, ["acidocalcisome", "polyphosphate", "calcium"], "Acidic electron-dense organelle storing pyrophosphate, polyP, and Ca2+."),
            ("spec_vault_ribonucleo", "Vault barrel ribonucleoprotein", "proteins-molecules", "lab_graphite", "lipid_droplet_proteasome", "proteasome", {"caps": 2, "badge": "membrane_anchor"}, ["vault", "mvp", "ribonucleoprotein"], "Hollow barrel-shaped eukaryotic vault ribonucleoprotein complex."),
            ("spec_trichocyst_eject", "Ciliate trichocyst extrusome", "organelles", "slate_blue", "specialized_organelle", "acrosome", {"badge": "arrow_up"}, ["trichocyst", "extrusome", "ciliate"], "Crystalline defensive extrusome poised for rapid discharge from cortex."),
            ("spec_rhoptry_apical", "Apicomplexan club-shaped rhoptry", "organelles", "terracotta", "specialized_organelle", "acrosome", {"badge": "cargo_dots"}, ["rhoptry", "invasion", "apicomplexa"], "Club-shaped secretory organelle discharging host-invasion effectors."),
            ("spec_microneme_secret", "Apicomplexan microneme adhesin vesicle", "organelles", "muted_ochre", "vesicle_compartment", "weibel_palade", {"badge": "arrow_up"}, ["microneme", "adhesin", "apicomplexa"], "Elongated apical secretory organelle releasing gliding-motility adhesins."),
            ("spec_kinetoplast_dna", "Trypanosome kinetoplast kDNA network", "dna-rna-crispr", "dusty_plum", "mitochondrion", "mtdna_nucleoid", {"r": 35, "beads": 12, "pol": True}, ["kinetoplast", "kdna", "minicircle"], "Concatenated minicircle and maxicircle mitochondrial kDNA disk."),
            ("spec_eyespot_stigma", "Algal eyespot photoreceptor stigma", "organelles", "terracotta", "specialized_organelle", "chloroplast", {"badge": "arrow_right"}, ["eyespot", "stigma", "phototaxis"], "Carotenoid-globule eyespot guiding directional algal phototaxis."),
            ("spec_pyrenoid_rubisco", "Algal pyrenoid RuBisCO condensate", "organelles", "sage_teal", "specialized_organelle", "amyloplast", {"badge": "arrow_bi"}, ["pyrenoid", "rubisco", "llps", "chloroplast"], "Phase-separated RuBisCO matrix sheathed by starch plates inside chloroplast."),
            ("spec_oocyte_cortical", "Oocyte cortical granule polyspermy block", "organelles", "terracotta", "vesicle_compartment", "exosome_release", {"badge": "membrane_anchor"}, ["cortical-granule", "oocyte", "polyspermy"], "Subcortical secretory granules undergoing exocytosis to harden zona."),
        ],
    ),
])


# ---------------------------------------------------------------------------
# Build, Strict Self-Validation, and Shard Writer
# ---------------------------------------------------------------------------

PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}


def _count_primitives(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    return sum(1 for el in root.iter() if el.tag.split("}")[-1].lower() in PRIMITIVE_TAGS)


def _check_bounds(svg_text: str, icon_id: str) -> None:
    """Verify explicit coordinates stay safely inside [12, 116] (target painted bounds [14, 114])."""
    root = ET.fromstring(svg_text)
    for el in root.iter():
        tag = el.tag.split("}")[-1].lower()
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            if cx - r < 13.0 or cx + r > 115.0 or cy - r < 13.0 or cy + r > 115.0:
                raise AssertionError(f"{icon_id}: circle ({cx},{cy},r={r}) exceeds safe bounds [14,114]")
        elif tag == "rect":
            x, y = float(el.attrib["x"]), float(el.attrib["y"])
            w, h = float(el.attrib["width"]), float(el.attrib["height"])
            if x < 13.0 or x + w > 115.0 or y < 13.0 or y + h > 115.0:
                raise AssertionError(f"{icon_id}: rect ({x},{y},{w},{h}) exceeds safe bounds [14,114]")
        elif tag == "line":
            for k in ("x1", "y1", "x2", "y2"):
                v = float(el.attrib[k])
                if v < 13.0 or v > 115.0:
                    raise AssertionError(f"{icon_id}: line {k}={v} exceeds safe bounds [14,114]")


def build_all() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    import hashlib
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}
    geom_hashes: Dict[str, str] = {}

    for batch_idx, (batch_id, batch_title, specs) in enumerate(BATCH_SPECS):
        bnum = 27 + batch_idx
        icons_meta: List[Dict[str, Any]] = []
        for idx, (slug, title, category, palette, renderer_name, variant, cfg, tags, brief) in enumerate(specs):
            iid = f"fs_ed_org_{slug}"
            p = PALETTES[palette]
            renderer = RENDERERS[renderer_name]
            els = renderer(p, variant, cfg)
            els = apply_structural_signature(els, p, cfg)

            gh = hashlib.sha256("\n".join(els).encode("utf-8")).hexdigest()
            if gh in geom_hashes:
                raise AssertionError(f"Duplicate geometry (comment-stripped): {iid} == {geom_hashes[gh]}")
            geom_hashes[gh] = iid

            svg_text = svg_doc(f"{iid}: {title}", els)
            prims = _count_primitives(svg_text)
            if not (8 <= prims <= 52):
                raise AssertionError(f"{iid} has {prims} primitives (required 8..52)")
            _check_bounds(svg_text, iid)

            colors = list(palette_colors(palette))
            if "#FFFFFF" in svg_text and "#FFFFFF" not in colors:
                colors.append("#FFFFFF")

            icons_meta.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": palette,
                    "colors": colors,
                    "tags": tags,
                    "brief": brief,
                }
            )
            svg_map[iid] = svg_text

        batches_data.append(
            {
                "batch_id": batch_id,
                "batch_number": bnum,
                "title": batch_title,
                "icons": icons_meta,
            }
        )
    return batches_data, svg_map


def main() -> int:
    batches_data, svg_map = build_all()
    summary = write_shard(
        shard_index=2,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_org_",
        expected_start_batch=27,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
