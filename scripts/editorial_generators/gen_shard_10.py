#!/usr/bin/env python3
"""Swarm Agent 10 generator for FigSmith Editorial Flat-Scientific (`fs_ed_syn_*`) icons.

Owns:
  - Batches 107..116 (10 batches x 50 icons = 500 unique icons)
  - Domain: Synthetic Biology, Biomanufacturing, Plant Science, Microbiology & Model Organisms
  - Output: corpus/editorial_scientific/batch_107..116/*.svg + shards/shard_10.json
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, List, Sequence, Tuple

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
    palette_colors,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
    write_shard,
)

# ---------------------------------------------------------------------------
# Low-level geometric helpers (all coordinates stay cleanly inside [16, 112])
# ---------------------------------------------------------------------------

def _arrow_head(x: float, y: float, dx: float, dy: float, size: float, stroke: str, sw: float = 1.2) -> str:
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    x1 = x - ux * size + px * (size * 0.58)
    y1 = y - uy * size + py * (size * 0.58)
    x2 = x - ux * size - px * (size * 0.58)
    y2 = y - uy * size - py * (size * 0.58)
    return path(
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x)} {fmt(y)} L {fmt(x2)} {fmt(y2)}",
        fill="none",
        stroke=stroke,
        sw=sw,
        role="detail",
    )


def _tbar_end(x: float, y: float, dx: float, dy: float, half_w: float, stroke: str, sw: float = 1.3) -> str:
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    return line(x - px * half_w, y - py * half_w, x + px * half_w, y + py * half_w, stroke=stroke, sw=sw, role="detail")


def _badge_shape(cx: float, cy: float, r: float, kind: str, fill: str, stroke: str) -> str:
    if kind == "diamond":
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        return polygon(pts, fill=fill, stroke=stroke, sw=1.1, role="detail")
    if kind == "hex":
        return polygon(regular_polygon_pts(cx, cy, r, 6, -30), fill=fill, stroke=stroke, sw=1.1, role="detail")
    if kind == "tri":
        pts = [(cx, cy - r), (cx + r * 0.95, cy + r * 0.8), (cx - r * 0.95, cy + r * 0.8)]
        return polygon(pts, fill=fill, stroke=stroke, sw=1.1, role="detail")
    if kind == "sq":
        return rect(cx - r * 0.8, cy - r * 0.8, r * 1.6, r * 1.6, rx=1.4, fill=fill, stroke=stroke, sw=1.1, role="detail")
    return circle(cx, cy, r, fill=fill, stroke=stroke, sw=1.1, role="detail")


# ---------------------------------------------------------------------------
# 24 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

# 1. SBOL-Style Synthetic Genetic Parts
def render_sbol_part(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    part = cfg.get("part", "promoter")
    reg = cfg.get("reg", "none")  # none, act, rep, dual, inducer, light, temp, split
    backbone_y = cfg.get("by", 74.0)
    # Horizontal DNA backbone
    els.append(line(18, backbone_y, 110, backbone_y, stroke=pal["stroke"], sw=1.45, role="contour"))
    els.append(circle(20, backbone_y, 2.1, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
    els.append(circle(108, backbone_y, 2.1, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))

    if part == "promoter":
        els.append(path(f"M 42 {fmt(backbone_y)} L 42 40 L 76 40", fill="none", stroke=pal["stroke"], sw=1.55, role="contour"))
        els.append(polygon([(74, 33), (88, 40), (74, 47)], fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(34, backbone_y - 4.5, 16, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(line(42, backbone_y - 4.5, 42, backbone_y + 4.5, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(26, backbone_y - 4, 26, backbone_y + 4, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(96, backbone_y - 4, 96, backbone_y + 4, stroke=pal["shade"], sw=1.0, role="detail"))
    elif part == "bidir_promoter":
        els.append(path(f"M 56 {fmt(backbone_y)} L 56 42 L 32 42", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(34, 36), (22, 42), (34, 48)], fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(path(f"M 72 {fmt(backbone_y)} L 72 42 L 96 42", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(94, 36), (106, 42), (94, 48)], fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(rect(52, backbone_y - 4.5, 24, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
    elif part == "rbs":
        els.append(path(f"M 44 {fmt(backbone_y)} A 20 20 0 0 1 84 {fmt(backbone_y)} Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 51 {fmt(backbone_y)} A 13 13 0 0 1 77 {fmt(backbone_y)} Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail"))
        els.append(circle(64, backbone_y - 7, 3.2, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(line(32, backbone_y - 8, 32, backbone_y + 8, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(96, backbone_y - 8, 96, backbone_y + 8, stroke=pal["shade"], sw=1.0, role="detail"))
    elif part == "cds":
        els.append(polygon([(32, 58), (82, 58), (98, backbone_y), (82, 90), (32, 90)], fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(38, 63), (78, 63), (90, backbone_y), (78, 85), (38, 85)], fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        for bx in (48, 60, 72):
            els.append(line(bx, 66, bx, 82, stroke=pal["shade"], sw=1.05, role="detail"))
    elif part == "terminator":
        els.append(rect(59, 40, 10, backbone_y - 40, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(34, 32, 60, 11, rx=3, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(42, 37.5, 86, 37.5, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, backbone_y, 4.0, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(line(32, backbone_y - 5, 32, backbone_y + 5, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(96, backbone_y - 5, 96, backbone_y + 5, stroke=pal["shade"], sw=1.0, role="detail"))
    elif part == "insulator":
        els.append(rect(36, 46, 56, 48, rx=4, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(44, 54, 40, 32, rx=3, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(rect(53, 62, 22, 16, rx=2, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.0, role="detail", data_role="cutout"))
        els.append(line(36, 46, 44, 54, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(92, 46, 84, 54, stroke=pal["stroke"], sw=1.0, role="detail"))
    elif part == "recombinase":
        els.append(polygon([(30, 56), (52, backbone_y), (30, 92)], fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(98, 56), (76, backbone_y), (98, 92)], fill=pal["shade"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(54, 60, 20, 28, rx=3, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
        els.append(path("M 46 44 Q 64 26 82 44", fill="none", stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(_arrow_head(82, 44, 4, 4, 5.5, pal["stroke"], 1.2))
        els.append(_arrow_head(46, 44, -4, 4, 5.5, pal["stroke"], 1.2))
    elif part == "operon":
        els.append(path(f"M 26 {fmt(backbone_y)} L 26 48 L 42 48", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(42, 48, 1, 0, 5, pal["stroke"], 1.3))
        for idx, (ox, fill_k) in enumerate(((44, "base"), (66, "tint"), (88, "shade"))):
            els.append(polygon([(ox, 62), (ox + 14, 62), (ox + 20, backbone_y), (ox + 14, 86), (ox, 86)], fill=pal[fill_k], stroke=pal["stroke"], sw=1.25, role="contour"))
        els.append(line(108, backbone_y, 108, 52, stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(line(102, 52, 112, 52, stroke=pal["stroke"], sw=1.35, role="detail"))
    elif part == "operator":
        els.append(rect(44, 56, 40, 36, rx=4, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 42, 13, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 42, 6, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(52, 66, 76, 66, stroke=pal["stroke"], sw=1.05, role="detail"))
        els.append(line(52, 74, 76, 74, stroke=pal["stroke"], sw=1.05, role="detail"))
        els.append(line(52, 82, 76, 82, stroke=pal["stroke"], sw=1.05, role="detail"))
    elif part == "origin":
        els.append(circle(64, backbone_y, 20, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, backbone_y, 11, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(path("M 50 48 A 22 22 0 0 1 78 48", fill="none", stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(_arrow_head(78, 48, 3, 2, 5, pal["stroke"], 1.2))
        els.append(circle(64, backbone_y, 4, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.0, role="detail", data_role="cutout"))
    else:  # ribozyme / cleavage / tag
        els.append(path(f"M 46 {fmt(backbone_y)} L 64 42 L 82 {fmt(backbone_y)} Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 34, 9, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 34, 3.5, fill=pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(line(56, 58, 72, 58, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(line(52, 66, 76, 66, stroke=pal["stroke"], sw=1.1, role="detail"))

    # Regulatory / environmental overlay
    if reg == "act":
        els.append(path("M 26 24 Q 44 18 54 32", fill="none", stroke=pal["shade"], sw=1.25, role="detail"))
        els.append(_arrow_head(54, 32, 3, 4, 5, pal["shade"], 1.2))
        els.append(_badge_shape(24, 26, 6.5, "hex", pal["base"], pal["stroke"]))
    elif reg == "rep":
        els.append(path("M 98 24 Q 80 18 68 32", fill="none", stroke=pal["stroke"], sw=1.25, role="detail"))
        els.append(_tbar_end(68, 32, -3, 4, 5.5, pal["stroke"], 1.3))
        els.append(_badge_shape(100, 26, 6.5, "diamond", pal["shade"], pal["stroke"]))
    elif reg == "dual":
        els.append(_badge_shape(24, 26, 6, "hex", pal["base"], pal["stroke"]))
        els.append(line(31, 28, 46, 34, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(_arrow_head(46, 34, 3, 1, 4.5, pal["stroke"], 1.1))
        els.append(_badge_shape(104, 26, 6, "diamond", pal["shade"], pal["stroke"]))
        els.append(line(97, 28, 82, 34, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(_tbar_end(82, 34, -3, 1, 4.5, pal["stroke"], 1.2))
    elif reg == "light":
        for lx in (24, 34, 44):
            els.append(polyline([(lx, 18), (lx - 3, 25), (lx + 2, 26), (lx - 1, 33)], stroke=pal["shade"], sw=1.15, role="detail"))
    elif reg == "temp":
        els.append(rect(95, 18, 8, 22, rx=4, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(circle(99, 41, 6, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(line(99, 24, 99, 39, stroke=pal["shade"], sw=1.35, role="detail"))
    elif reg == "inducer":
        for ix, iy in ((24, 24), (36, 20), (28, 34)):
            els.append(_badge_shape(ix, iy, 4.5, "hex", pal["base"], pal["stroke"]))
    elif reg == "split":
        els.append(line(64, 22, 64, 102, stroke=pal["shade"], sw=1.1, role="detail", dash="3 3"))
        els.append(_badge_shape(28, 96, 5.5, "tri", pal["tint"], pal["stroke"]))
        els.append(_badge_shape(100, 96, 5.5, "sq", pal["base"], pal["stroke"]))
    elif reg == "feedback":
        els.append(path("M 94 74 C 106 74 106 102 64 102 C 22 102 22 86 36 82", fill="none", stroke=pal["shade"], sw=1.25, role="detail"))
        els.append(_arrow_head(36, 82, 4, -1, 5, pal["shade"], 1.2))

    # Optional extra tag/variant marker
    badge = cfg.get("badge")
    if badge:
        els.append(_badge_shape(96, 96, 6.5, badge, pal["tint"], pal["stroke"]))
        els.append(circle(96, 96, 2.3, fill=pal["shade"], stroke="none"))
    return els


# 2. Genetic Logic Gates & Dynamic Network Motifs
def render_logic_circuit(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "and")
    if mode in ("and", "nand", "or", "nor", "xor", "xnor", "not"):
        # Inputs
        if mode == "not":
            els.append(line(18, 64, 42, 64, stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(circle(21, 64, 4, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
            els.append(path("M 28 64 L 28 52 L 36 52", fill="none", stroke=pal["shade"], sw=1.05, role="detail"))
            els.append(polygon([(42, 38), (86, 64), (42, 90)], fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
            els.append(polygon([(48, 47), (74, 64), (48, 81)], fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
            els.append(circle(91, 64, 5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.35, role="contour", data_role="cutout"))
            els.append(line(96, 64, 110, 64, stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(_arrow_head(110, 64, 1, 0, 5, pal["stroke"], 1.3))
        else:
            els.append(line(18, 48, 42, 48, stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(line(18, 80, 42, 80, stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(circle(22, 48, 4.2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
            els.append(circle(22, 80, 4.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.15, role="detail"))
            if mode in ("and", "nand"):
                els.append(path("M 42 36 L 64 36 A 28 28 0 0 1 64 92 L 42 92 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
                els.append(path("M 48 43 L 63 43 A 21 21 0 0 1 63 85 L 48 85 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
                out_x = 92.0
            else:
                if mode in ("xor", "xnor"):
                    els.append(path("M 35 36 Q 45 64 35 92", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
                els.append(path("M 42 36 Q 52 64 42 92 L 60 92 Q 82 90 92 64 Q 82 38 60 36 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
                els.append(path("M 50 44 Q 57 64 50 84 L 61 84 Q 76 82 84 64 Q 76 46 61 44 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
                out_x = 92.0
            if mode in ("nand", "nor", "xnor"):
                els.append(circle(out_x + 4.5, 64, 4.5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.35, role="contour", data_role="cutout"))
                out_x += 9.0
            els.append(line(out_x, 64, 110, 64, stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(_arrow_head(110, 64, 1, 0, 5, pal["stroke"], 1.3))
            # Small promoter glyphs on inputs
            els.append(path("M 28 48 L 28 38 L 35 38", fill="none", stroke=pal["shade"], sw=1.0, role="detail"))
            els.append(path("M 28 80 L 28 70 L 35 70", fill="none", stroke=pal["shade"], sw=1.0, role="detail"))
    elif mode == "toggle":
        # Mutual repression toggle switch (blunt T-bar inhibition arrows perpendicular to arcs)
        els.append(circle(36, 64, 16, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(36, 64, 8, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(92, 64, 16, fill=pal["shade"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(92, 64, 8, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(path("M 48 50 Q 64 34 78 48", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_tbar_end(78, 48, 14, 14, 5.5, pal["stroke"], 1.35))
        els.append(path("M 80 78 Q 64 94 50 80", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_tbar_end(50, 80, -14, -14, 5.5, pal["stroke"], 1.35))
        if cfg.get("inducers", True):
            els.append(line(36, 22, 36, 44, stroke=pal["shade"], sw=1.15, role="detail"))
            els.append(_arrow_head(36, 44, 0, 1, 4.5, pal["shade"], 1.1))
            els.append(line(92, 106, 92, 84, stroke=pal["shade"], sw=1.15, role="detail"))
            els.append(_arrow_head(92, 84, 0, -1, 4.5, pal["shade"], 1.1))
    elif mode == "repressilator":
        pts = regular_polygon_pts(64, 64, 34, 3, -90)
        fills = [pal["base"], pal["tint"], pal["shade"]]
        for i in range(3):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % 3]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            cx, cy = 64 + (mx - 64) * 1.45, 64 + (my - 64) * 1.45
            sx, sy = x1 + (x2 - x1) * 0.24, y1 + (y2 - y1) * 0.24
            ex, ey = x1 + (x2 - x1) * 0.72, y1 + (y2 - y1) * 0.72
            els.append(path(f"M {fmt(sx)} {fmt(sy)} Q {fmt(cx)} {fmt(cy)} {fmt(ex)} {fmt(ey)}", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(_tbar_end(ex, ey, ex - cx, ey - cy, 5.0, pal["stroke"], 1.3))
        for i, (nx, ny) in enumerate(pts):
            els.append(circle(nx, ny, 13, fill=fills[i], stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(circle(nx, ny, 5.5, fill=WHITE_LUMEN if i == 2 else pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout" if i == 2 else None))
    elif mode in ("ffl_coh", "ffl_inc", "cascade", "bandpass"):
        # 3-node network motif
        nodes = [(30, 34), (94, 34), (62, 92)] if mode != "cascade" else [(28, 64), (64, 64), (100, 64)]
        edges = (
            [(0, 1, "act"), (1, 2, "act"), (0, 2, "act")] if mode == "ffl_coh"
            else [(0, 1, "act"), (1, 2, "rep"), (0, 2, "act")] if mode == "ffl_inc"
            else [(0, 1, "act"), (1, 2, "act")] if mode == "cascade"
            else [(0, 1, "act"), (1, 2, "rep"), (0, 2, "rep")]
        )
        for a, b, kind in edges:
            x1, y1 = nodes[a]
            x2, y2 = nodes[b]
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy) or 1.0
            sx, sy = x1 + dx / L * 16, y1 + dy / L * 16
            ex, ey = x2 - dx / L * 18, y2 - dy / L * 18
            els.append(line(sx, sy, ex, ey, stroke=pal["stroke"], sw=1.35, role="contour"))
            if kind == "act":
                els.append(_arrow_head(ex, ey, dx, dy, 5.5, pal["stroke"], 1.25))
            else:
                els.append(_tbar_end(ex, ey, dx, dy, 5.5, pal["stroke"], 1.35))
        fills = [pal["tint"], pal["base"], pal["shade"]]
        for i, (nx, ny) in enumerate(nodes):
            els.append(circle(nx, ny, 13, fill=fills[i], stroke=pal["stroke"], sw=1.4, role="contour"))
            els.append(circle(nx, ny, 5, fill=pal["tint"] if i != 0 else pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        if mode == "bandpass":
            els.append(path("M 24 106 L 44 106 Q 64 76 84 106 L 104 106", fill="none", stroke=pal["shade"], sw=1.25, role="detail"))
    else:  # oscillator / pulse / counter
        els.append(rect(20, 24, 88, 80, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(28, 86, 100, 86, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(line(28, 34, 28, 86, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(line(28, 64, 100, 64, stroke=pal["base"], sw=0.95, role="detail", dash="3 3"))
        if cfg.get("wave") == "pulse":
            els.append(path("M 30 82 L 44 82 L 54 38 L 66 82 L 98 82", fill="none", stroke=pal["shade"], sw=1.55, role="contour"))
        elif cfg.get("wave") == "step":
            els.append(polyline([(30, 82), (46, 82), (46, 62), (66, 62), (66, 42), (96, 42)], stroke=pal["shade"], sw=1.5, role="contour"))
        else:
            els.append(path("M 30 64 Q 39 36 48 64 T 66 64 T 84 64 T 100 64", fill="none", stroke=pal["shade"], sw=1.5, role="contour"))
        for cx in (46, 64, 82):
            els.append(circle(cx, 96, 3.2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    return els


# 3. RNA Switches, Riboregulators, Cell-Free TX-TL & Minimal Synthetic Cell
def render_rna_riboswitch(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "toehold")
    if kind == "toehold":
        # Hairpin stem-loop with single-stranded toehold & trigger strand
        els.append(path("M 20 88 L 46 88 L 46 46 A 14 14 0 1 1 74 46 L 74 88 L 106 88", fill="none", stroke=pal["stroke"], sw=1.55, role="contour"))
        els.append(circle(60, 40, 12, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
        for y in (56, 64, 72, 80):
            els.append(line(48, y, 72, y, stroke=pal["base"], sw=1.25, role="detail"))
        # Trigger RNA strand binding toehold
        els.append(path("M 20 100 L 44 100", fill="none", stroke=pal["shade"], sw=1.5, role="contour"))
        for x in (24, 30, 36, 42):
            els.append(line(x, 90, x, 98, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(circle(86, 88, 5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
    elif kind == "riboswitch":
        # Aptamer pocket + expression platform stem
        els.append(path("M 20 92 L 38 92 L 38 58 C 26 52 26 28 44 26 C 60 24 62 46 52 58 L 52 92 L 74 92 L 74 52 A 10 10 0 1 1 94 52 L 94 92 L 108 92", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(44, 41, 7.5, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
        for y in (62, 70, 78, 86):
            els.append(line(40, y, 50, y, stroke=pal["shade"], sw=1.0, role="detail"))
            els.append(line(76, y, 92, y, stroke=pal["base"], sw=1.0, role="detail"))
        els.append(_badge_shape(44, 41, 3.8, "hex", pal["tint"], pal["stroke"]))
    elif kind == "txtl":
        # Cell-free TX-TL reaction tube / droplet with plasmid, polymerase, ribosome, protein
        els.append(path("M 36 22 L 92 22 L 86 88 Q 84 106 64 106 Q 44 106 42 88 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(32, 18, 64, 7, rx=2.5, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(path("M 41 44 Q 64 50 87 44 L 84 86 Q 82 102 64 102 Q 46 102 44 86 Z", fill=WHITE_LUMEN, stroke="none", data_role="lumen"))
        # Circular plasmid
        els.append(circle(55, 62, 8.5, fill="none", stroke=pal["shade"], sw=1.35, role="detail"))
        # Ribosome & nascent peptide
        els.append(ellipse(73, 76, 8, 5.5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(73, 83, 6, 4, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(path("M 56 80 Q 64 74 72 80", fill="none", stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(_badge_shape(58, 92, 4.5, "diamond", pal["base"], pal["stroke"]))
    else:  # minimal_cell / protocell / liposome
        els.append(circle(64, 64, 44, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 37, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.25, role="detail", data_role="lumen"))
        # Inner synthetic genome ring
        els.append(circle(58, 58, 16, fill="none", stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(path("M 46 58 A 12 12 0 1 0 70 58 A 12 12 0 1 0 46 58", fill="none", stroke=pal["base"], sw=1.0, role="detail", dash="4 3"))
        # Transmembrane pores
        for ang in (0, 90, 180, 270):
            rad = math.radians(ang)
            px, py = 64 + 40.5 * math.cos(rad), 64 + 40.5 * math.sin(rad)
            els.append(circle(px, py, 4.2, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        # Ribosomes inside
        for rx, ry in ((78, 74), (82, 56), (48, 82)):
            els.append(circle(rx, ry, 3.6, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
    return els


# 4. Upstream Bioreactor Vessels
def render_bioreactor_vessel(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "stirred")
    # Vessel body
    vx, vw = (32, 64) if kind != "column" else (42, 44)
    els.append(path(f"M {vx} 34 Q {vx} 22 64 22 Q {vx + vw} 22 {vx + vw} 34 L {vx + vw} 90 Q {vx + vw} 106 64 106 Q {vx} 106 {vx} 90 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
    # Liquid fill
    liq_y = cfg.get("liq_y", 50)
    els.append(path(f"M {vx + 2} {liq_y} Q 64 {liq_y + 4} {vx + vw - 2} {liq_y} L {vx + vw - 2} 90 Q {vx + vw - 2} 103 64 103 Q {vx + 2} 103 {vx + 2} 90 Z", fill=pal["base"], stroke="none"))
    els.append(path(f"M {vx + 2} {liq_y} Q 64 {liq_y + 4} {vx + vw - 2} {liq_y}", fill="none", stroke=pal["stroke"], sw=1.15, role="detail"))

    # Headplate flange
    els.append(rect(vx - 4, 29, vw + 8, 6, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.25, role="contour"))
    # Motor / top port
    if kind in ("stirred", "perfusion", "fedbatch", "inactivation"):
        els.append(rect(57, 16, 14, 13, rx=2.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.25, role="contour"))
        els.append(line(64, 29, 64, 91, stroke=pal["stroke"], sw=1.4, role="contour"))
        # Vertical wall baffles
        els.append(line(vx + 5, 42, vx + 5, 90, stroke=pal["stroke"], sw=1.25, role="detail"))
        els.append(line(vx + vw - 5, 42, vx + vw - 5, 90, stroke=pal["stroke"], sw=1.25, role="detail"))
        # Rushton / pitched impeller blades
        for iy in (64, 81):
            els.append(rect(47, iy - 3, 34, 6, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
            els.append(line(54, iy - 3, 54, iy + 3, stroke=pal["stroke"], sw=1.0, role="detail"))
            els.append(line(74, iy - 3, 74, iy + 3, stroke=pal["stroke"], sw=1.0, role="detail"))
        # Bottom sparger ring & rising gas bubbles
        els.append(ellipse(64, 96, 13, 2.8, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        for bx, by in ((53, 89), (75, 89), (58, 73)):
            els.append(circle(bx, by, 2.0, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.9, role="detail", data_role="lumen"))
    if kind == "column":
        # Airlift / bubble column draft tube + rising bubbles
        els.append(rect(54, 46, 20, 44, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        for bx, by, br in ((60, 82, 2.5), (67, 72, 3.0), (61, 61, 2.5), (66, 52, 2.2), (63, 40, 2.4)):
            els.append(circle(bx, by, br, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.9, role="detail", data_role="lumen"))
    elif kind == "photobioreactor":
        # Coiled illuminated tubes inside/around
        for y in (46, 58, 70, 82):
            els.append(rect(36, y, 56, 7, rx=3.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        for lx in (20, 108):
            els.append(line(lx, 36, lx, 92, stroke=pal["shade"], sw=1.4, role="contour"))
            for ly in (46, 64, 82):
                els.append(circle(lx, ly, 2.8, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "perfusion":
        # External ATF/TFF retention loop on right
        els.append(path("M 96 76 L 108 76 L 108 48 L 96 48", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(103, 54, 9, 16, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
    elif kind == "fedbatch":
        # Nutrient feed line from top-left bottle
        els.append(rect(16, 18, 12, 18, rx=2.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="contour"))
        els.append(path("M 22 36 L 22 44 L 42 44 L 42 29", fill="none", stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(42, 34, 0, 1, 4, pal["stroke"], 1.1))
    elif kind == "jacket":
        els.append(path("M 27 46 L 27 88 Q 27 110 64 110 Q 101 110 101 88 L 101 46", fill="none", stroke=pal["shade"], sw=1.45, role="contour"))
        els.append(line(20, 56, 27, 56, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(line(101, 82, 108, 82, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(line(64, 29, 64, 86, stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(50, 76, 28, 6, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
    else:
        # Sparger ring + bubbles
        els.append(line(48, 95, 80, 95, stroke=pal["stroke"], sw=1.3, role="detail"))
        for bx, by in ((52, 88), (64, 76), (74, 86), (58, 60)):
            els.append(circle(bx, by, 2.6, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.9, role="detail", data_role="lumen"))

    # Optional side probe
    if cfg.get("probe"):
        els.append(line(22, 68, 44, 76, stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(21, 67, 3.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    return els


# 5. Wave Bag, Hollow-Fiber, Microcarrier & Seed Train Systems
def render_wave_hollow_reactor(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "wave")
    if kind == "wave":
        # Tilted rocker platform + pillow wave bag
        els.append(polygon([(22, 92), (106, 80), (108, 88), (24, 100)], fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(52, 96), (76, 93), (82, 108), (46, 108)], fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(path("M 24 88 C 20 62 34 46 62 42 C 90 38 106 50 104 76 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path("M 26 78 Q 46 68 66 72 T 102 68 L 103 75 L 25 87 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        # Ports on bag
        els.append(line(44, 44, 40, 28, stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(circle(40, 26, 3.5, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(78, 40, 82, 24, stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(circle(82, 22, 3.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif kind == "hollow_fiber":
        # Cylindrical cartridge with parallel capillary fibers
        els.append(rect(24, 38, 80, 52, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(18, 46, 8, 36, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(rect(102, 46, 8, 36, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        for fy in (46, 54, 62, 70, 78):
            els.append(rect(26, fy, 76, 4.5, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        # Side shell ports
        els.append(rect(36, 26, 10, 12, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(rect(82, 90, 10, 12, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
    elif kind == "microcarrier":
        # Suspended microcarrier beads coated with adherent cells
        els.append(circle(64, 64, 44, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        for bx, by, br in ((48, 52, 13), (78, 56, 12), (62, 78, 14)):
            els.append(circle(bx, by, br, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
            for a in range(0, 360, 60):
                rad = math.radians(a)
                els.append(circle(bx + (br + 2.5) * math.cos(rad), by + (br + 2.5) * math.sin(rad), 2.8, fill=pal["shade"], stroke=pal["stroke"], sw=0.9, role="detail"))
    elif kind == "seed_train":
        # Progressive scale-up: shake flask -> benchtop -> pilot tank
        # Flask
        els.append(polygon([(24, 66), (30, 66), (34, 96), (20, 96)], fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(22, 84), (32, 84), (34, 96), (20, 96)], fill=pal["base"], stroke="none"))
        # Benchtop
        els.append(rect(46, 52, 22, 44, rx=5, fill=pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(rect(48, 68, 18, 26, rx=3, fill=pal["base"], stroke="none"))
        # Production tank
        els.append(rect(78, 30, 30, 66, rx=7, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(80, 52, 26, 42, rx=5, fill=pal["shade"], stroke="none"))
        # Scale-up arrows
        els.append(line(35, 76, 43, 76, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(43, 76, 1, 0, 4, pal["stroke"], 1.1))
        els.append(line(70, 68, 76, 68, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(76, 68, 1, 0, 4, pal["stroke"], 1.1))
    elif kind == "cell_factory":
        # Multi-tray stacked adherent culture unit
        els.append(rect(24, 28, 80, 74, rx=5, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for ty in (40, 54, 68, 82, 94):
            els.append(line(26, ty, 102, ty, stroke=pal["stroke"], sw=1.15, role="detail"))
            els.append(rect(28, ty - 5, 72, 4, rx=1, fill=pal["base"], stroke="none"))
        els.append(rect(34, 20, 12, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(rect(82, 20, 12, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
    else:  # ivt / transfection reactor
        els.append(rect(28, 30, 72, 74, rx=10, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        # 3 plasmid rings or NTP inlets
        for px, py in ((44, 52), (64, 46), (84, 52)):
            els.append(circle(px, py, 7.5, fill=WHITE_LUMEN, stroke=pal["shade"], sw=1.3, role="detail", data_role="cutout"))
        els.append(path("M 42 78 Q 53 68 64 78 T 86 78", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path("M 42 88 Q 53 78 64 88 T 86 88", fill="none", stroke=pal["base"], sw=1.35, role="detail"))
        els.append(line(64, 18, 64, 30, stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(64, 30, 0, 1, 4.5, pal["stroke"], 1.2))
    return els


# 6. Bioprocess Probes, Pumps, Sensors & Fluidics
def render_probe_pump_sensor(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "probe")
    if kind == "probe":
        # DO / pH / Capacitance stainless probe with cable & sensing tip
        els.append(rect(56, 26, 16, 62, rx=4, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(52, 20, 24, 10, rx=3, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(path("M 56 88 L 72 88 L 68 106 Q 64 110 60 106 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        for gy in (40, 52, 64, 76):
            els.append(line(58, gy, 70, gy, stroke=pal["stroke"], sw=1.0, role="detail"))
        # Sensor waves at tip
        els.append(path("M 46 98 Q 42 104 46 110", fill="none", stroke=pal["shade"], sw=1.15, role="detail"))
        els.append(path("M 82 98 Q 86 104 82 110", fill="none", stroke=pal["shade"], sw=1.15, role="detail"))
    elif kind == "pump":
        # Peristaltic pump head with rollers & tubing loop
        els.append(circle(64, 62, 34, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path("M 22 98 L 40 84 A 27 27 0 1 1 88 84 L 106 98", fill="none", stroke=pal["shade"], sw=1.6, role="contour"))
        els.append(circle(64, 62, 12, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        for a in (0, 120, 240):
            rad = math.radians(a - 90)
            rx, ry = 64 + 21 * math.cos(rad), 62 + 21 * math.sin(rad)
            els.append(circle(rx, ry, 6.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="detail"))
            els.append(circle(rx, ry, 2.2, fill=pal["tint"], stroke="none"))
    elif kind == "connector":
        # Aseptic sterile weld / quick connector
        els.append(rect(18, 56, 28, 16, rx=3, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(82, 56, 28, 16, rx=3, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(46, 46, 16, 36, rx=3, fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(66, 46, 16, 36, rx=3, fill=pal["shade"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 34, 64, 94, stroke=pal["stroke"], sw=1.2, role="detail", dash="3 3"))
        els.append(circle(54, 64, 3, fill=pal["tint"], stroke="none"))
        els.append(circle(74, 64, 3, fill=pal["tint"], stroke="none"))
        els.append(line(24, 64, 42, 64, stroke=pal["shade"], sw=1.1, role="detail"))
        els.append(line(86, 64, 104, 64, stroke=pal["shade"], sw=1.1, role="detail"))
    else:  # heat_exchanger / mass_flow
        els.append(rect(24, 28, 80, 72, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path("M 24 44 L 92 44 A 8 8 0 0 1 92 60 L 36 60 A 8 8 0 0 0 36 76 L 92 76 A 8 8 0 0 1 92 92 L 104 92", fill="none", stroke=pal["shade"], sw=1.55, role="contour"))
        els.append(circle(32, 44, 4, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(circle(96, 92, 4, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(_arrow_head(66, 44, 1, 0, 5, pal["stroke"], 1.2))
        els.append(_arrow_head(62, 60, -1, 0, 5, pal["stroke"], 1.2))
        els.append(_arrow_head(66, 76, 1, 0, 5, pal["stroke"], 1.2))
        els.append(line(32, 34, 96, 34, stroke=pal["base"], sw=1.0, role="detail"))
    return els


# 7. Downstream Chromatography Columns, TFF & Depth Filtration
def render_chromatography_column(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "affinity")
    if kind in ("affinity", "iex", "hic", "sec", "multimodal"):
        # Vertical chromatography column with packed resin bed, top/bottom flow adapters & elution chromatogram
        els.append(rect(24, 26, 38, 76, rx=5, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(20, 22, 46, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(rect(20, 98, 46, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(line(43, 16, 43, 22, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(43, 106, 43, 112, stroke=pal["stroke"], sw=1.4, role="contour"))
        if kind == "sec":
            # Size-exclusion: large beads at top, smaller bands separating
            for ry in (40, 54, 68, 82):
                r = 3.8 if ry < 60 else 2.5
                for rx in (33, 43, 53):
                    els.append(circle(rx, ry, r, fill=pal["base"] if ry < 60 else pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
        elif kind == "affinity":
            # Resin beads with Y-shaped capture ligands
            for rx, ry in ((35, 46), (51, 46), (43, 64), (35, 82), (51, 82)):
                els.append(circle(rx, ry, 5.4, fill=pal["base"], stroke=pal["stroke"], sw=1.05, role="detail"))
                els.append(path(f"M {rx} {ry + 1} L {rx} {ry - 2} M {rx} {ry - 2} L {rx - 2.6} {ry - 4.6} M {rx} {ry - 2} L {rx + 2.6} {ry - 4.6}", fill="none", stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        else:
            # Banded elution zones
            els.append(rect(26, 38, 34, 12, rx=2, fill=pal["base"], stroke="none"))
            els.append(rect(26, 58, 34, 10, rx=2, fill=pal["shade"], stroke="none"))
            els.append(rect(26, 76, 34, 12, rx=2, fill=pal["base"], stroke="none"))
            for rx, ry in ((34, 44), (43, 63), (52, 82)):
                els.append(_badge_shape(rx, ry, 2.8, "diamond" if kind == "iex" else "hex", WHITE_LUMEN, pal["stroke"]))
        # Paired elution chromatogram peaks on right
        els.append(rect(70, 52, 40, 44, rx=4, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.15, role="detail", data_role="cutout"))
        els.append(line(74, 88, 106, 88, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(74, 58, 74, 88, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(path("M 75 87 L 80 87 Q 84 66 88 87 L 93 87 Q 98 60 103 87 L 106 87", fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail"))
    elif kind == "tff":
        # Tangential Flow Filtration cassette with parallel cross-flow retentate & perpendicular permeate filtrate
        els.append(rect(24, 32, 80, 58, rx=6, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(32, 56, 64, 10, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
        for px in (40, 50, 60, 70, 80, 88):
            els.append(line(px, 56, px, 66, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        # Cross-flow feed -> retentate arrow parallel to membrane
        els.append(line(16, 44, 110, 44, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(110, 44, 1, 0, 5, pal["stroke"], 1.25))
        # Perpendicular permeate filtrate arrows through membrane + bottom permeate outlet
        for px in (46, 64, 82):
            els.append(line(px, 68, px, 83, stroke=pal["shade"], sw=1.2, role="detail"))
            els.append(_arrow_head(px, 83, 0, 1, 3.8, pal["shade"], 1.1))
        els.append(line(64, 90, 64, 108, stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(_arrow_head(64, 108, 0, 1, 4.5, pal["shade"], 1.2))
    elif kind == "depth_filter":
        # Stacked depth filtration housing
        els.append(rect(26, 26, 76, 76, rx=7, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for fy, fk in ((38, "base"), (54, "shade"), (70, "base"), (86, "shade")):
            els.append(rect(34, fy, 60, 9, rx=2, fill=pal[fk], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 16, 64, 26, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 102, 64, 112, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(64, 112, 0, 1, 4.5, pal["stroke"], 1.2))
    else:  # chromatogram / skid
        els.append(rect(18, 24, 92, 80, rx=6, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(28, 90, 100, 90, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(line(28, 34, 28, 90, stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(path("M 30 88 L 42 88 Q 48 44 54 88 L 66 88 Q 74 36 82 88 L 98 88", fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(30, 80, 98, 42, stroke=pal["shade"], sw=1.15, role="detail", dash="4 3"))
        for tx in (48, 74):
            els.append(line(tx, 90, tx, 96, stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(circle(48, 66, 2.4, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.9, role="detail", data_role="cutout"))
        els.append(circle(74, 62, 2.4, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.9, role="detail", data_role="cutout"))
    return els


# 8. Downstream Fill-Finish, Lyophilizer & GMP Cleanroom
def render_fill_finish_lyo(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "lyo")
    if kind == "lyo":
        # Lyophilizer freeze-dryer chamber with shelves & vials
        els.append(rect(22, 22, 84, 84, rx=6, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(30, 30, 68, 56, rx=3, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.2, role="contour", data_role="cutout"))
        for sy in (52, 74):
            els.append(rect(32, sy, 64, 5, rx=1, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
            for vx in (42, 56, 70, 84):
                els.append(rect(vx - 4, sy - 12, 8, 12, rx=1.5, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(rect(34, 92, 60, 8, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
    elif kind == "isolator":
        # Aseptic fill-finish isolator with glove ports
        els.append(rect(18, 28, 92, 64, rx=7, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(26, 36, 76, 40, rx=4, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.2, role="contour", data_role="cutout"))
        for gx in (48, 80):
            els.append(circle(gx, 58, 9.5, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
            els.append(circle(gx, 58, 4.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(32, 92, 32, 108, stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(96, 92, 96, 108, stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(40, 20, 48, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
    elif kind == "vial_cap":
        # Sterile vial with crimp cap & filling needle
        els.append(path("M 46 46 L 82 46 L 84 54 L 84 102 Q 84 108 78 108 L 50 108 Q 44 108 44 102 L 44 54 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(46, 74, 36, 30, rx=3, fill=pal["base"], stroke="none"))
        els.append(rect(50, 34, 28, 12, rx=2.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(line(56, 34, 56, 46, stroke=pal["tint"], sw=0.95, role="detail"))
        els.append(line(72, 34, 72, 46, stroke=pal["tint"], sw=0.95, role="detail"))
        els.append(line(64, 16, 64, 34, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(64, 32, 0, 1, 4.5, pal["stroke"], 1.2))
        els.append(rect(50, 58, 28, 12, rx=2, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout"))
        els.append(line(55, 64, 73, 64, stroke=pal["shade"], sw=1.0, role="detail"))
    else:  # cleanroom_airlock
        els.append(rect(18, 24, 92, 80, rx=5, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(52, 24, 52, 104, stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(line(76, 24, 76, 104, stroke=pal["stroke"], sw=1.35, role="contour"))
        # HEPA ceiling diffuser + laminar flow arrows
        els.append(rect(24, 28, 80, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
        for ax in (35, 64, 93):
            els.append(line(ax, 42, ax, 88, stroke=pal["base"], sw=1.35, role="detail"))
            els.append(_arrow_head(ax, 88, 0, 1, 5, pal["stroke"], 1.2))
    return els


# 9. Plant Cell & Organelle Anatomy
def render_plant_cell_organelle(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "plant_cell")
    if kind == "plant_cell":
        # Hexagonal thick plant cell wall + vacuole + nucleus + chloroplasts + plasmodesmata
        outer = regular_polygon_pts(64, 64, 46, 6, 0)
        inner = regular_polygon_pts(64, 64, 38, 6, 0)
        els.append(polygon(outer, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(polygon(inner, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
        # Large central vacuole
        els.append(path("M 42 54 Q 62 42 82 56 Q 88 74 70 84 Q 44 88 40 70 Z", fill=WHITE_LUMEN, stroke=pal["shade"], sw=1.2, role="detail", data_role="lumen"))
        # Nucleus
        els.append(circle(48, 46, 9, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="detail"))
        # Chloroplasts with internal stacked thylakoid grana
        grana_cmds: List[str] = []
        for cx, cy in ((78, 44), (84, 72), (44, 80)):
            els.append(ellipse(cx, cy, 8.5, 5.2, fill=pal["base"], stroke=pal["stroke"], sw=1.05, role="detail"))
            for gx in (cx - 3.2, cx + 3.2):
                for gy in (cy - 1.8, cy, cy + 1.8):
                    grana_cmds.append(f"M {fmt(gx - 2.0)} {fmt(gy)} L {fmt(gx + 2.0)} {fmt(gy)}")
        els.append(path(" ".join(grana_cmds), fill="none", stroke=pal["stroke"], sw=0.95, role="detail"))
        # Plasmodesmata channels
        for a in (30, 150, 270):
            rad = math.radians(a)
            els.append(line(64 + 36 * math.cos(rad), 64 + 36 * math.sin(rad), 64 + 46 * math.cos(rad), 64 + 46 * math.sin(rad), stroke=WHITE_LUMEN, sw=1.3, role="detail"))
    elif kind == "chloroplast":
        # Double-membrane lens with stacked thylakoid grana & lamellae
        els.append(ellipse(64, 64, 46, 28, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 40, 22, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.15, role="detail", data_role="lumen"))
        # Stroma lamellae bridges
        els.append(line(36, 60, 92, 60, stroke=pal["shade"], sw=1.1, role="detail"))
        els.append(line(38, 68, 90, 68, stroke=pal["shade"], sw=1.1, role="detail"))
        # 3 grana stacks
        for gx in (44, 64, 84):
            for gy in (52, 58, 64, 70, 76):
                els.append(rect(gx - 7, gy - 2, 14, 4, rx=1.8, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "stomata":
        # Guard cell pair around central stomatal pore
        open_gap = 7.5 if cfg.get("open", True) else 1.8
        els.append(path(f"M 64 24 C 36 24 26 48 26 64 C 26 80 36 104 64 104 C 52 94 {fmt(64 - open_gap)} 78 {fmt(64 - open_gap)} 64 C {fmt(64 - open_gap)} 50 52 34 64 24 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 64 24 C 92 24 102 48 102 64 C 102 80 92 104 64 104 C 76 94 {fmt(64 + open_gap)} 78 {fmt(64 + open_gap)} 64 C {fmt(64 + open_gap)} 50 76 34 64 24 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        # Nuclei & chloroplasts inside guard cells
        els.append(circle(40, 64, 5.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(88, 64, 5.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        for cx, cy in ((44, 44), (44, 84), (84, 44), (84, 84)):
            els.append(circle(cx, cy, 3.5, fill=pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail"))
    else:  # plasmodesmata / vacuole / amyloplast
        els.append(rect(18, 36, 92, 56, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(54, 36, 20, 56, rx=0, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
        for py in (48, 64, 80):
            els.append(rect(52, py - 3.5, 24, 7, rx=2, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.0, role="detail", data_role="lumen"))
            els.append(line(44, py, 84, py, stroke=pal["shade"], sw=1.15, role="detail"))
    return els


# 10. Photosynthesis Z-Scheme, Calvin Cycle & Plant Pathways
def render_photosynthesis_pathway(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "z_scheme")
    if kind == "z_scheme":
        # Thylakoid membrane bar + PSII, Cyt b6f, PSI + Z-path electrons
        els.append(rect(18, 64, 92, 16, rx=4, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
        # PSII, Cyt b6f, PSI complexes
        els.append(rect(24, 54, 20, 36, rx=6, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(54, 58, 18, 28, rx=5, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(rect(82, 54, 20, 36, rx=6, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        # Z-scheme electron trajectory
        els.append(polyline([(34, 52), (34, 26), (63, 46), (92, 24), (104, 34)], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(104, 34, 2, 2, 5, pal["stroke"], 1.25))
        # Photon zigzags
        els.append(polyline([(22, 20), (26, 30), (22, 32), (28, 44)], stroke=pal["shade"], sw=1.15, role="detail"))
        els.append(polyline([(76, 20), (80, 30), (76, 32), (82, 44)], stroke=pal["shade"], sw=1.15, role="detail"))
    elif kind == "calvin":
        # 3-stage Calvin-Benson cycle ring
        els.append(circle(64, 64, 34, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 20, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.15, role="detail", data_role="cutout"))
        for a, fk in ((-90, "base"), (30, "shade"), (150, "base")):
            rad = math.radians(a)
            nx, ny = 64 + 34 * math.cos(rad), 64 + 34 * math.sin(rad)
            els.append(circle(nx, ny, 9.5, fill=pal[fk], stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(circle(nx, ny, 3.5, fill=pal["tint"], stroke="none"))
        # CO2 input & G3P output arrows
        els.append(line(64, 16, 64, 28, stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(_arrow_head(64, 28, 0, 1, 4.5, pal["stroke"], 1.2))
        els.append(line(94, 86, 106, 98, stroke=pal["stroke"], sw=1.3, role="detail"))
        els.append(_arrow_head(106, 98, 1, 1, 4.5, pal["stroke"], 1.2))
    else:  # c4_cam / rubisco / atp_synthase
        # Dual-compartment C4 mesophyll <-> bundle sheath shuttle
        els.append(rect(18, 26, 40, 76, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(70, 26, 40, 76, rx=8, fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(38, 64, 12, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.15, role="detail", data_role="cutout"))
        els.append(circle(90, 64, 12, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(path("M 54 48 Q 64 40 74 48", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(74, 48, 3, 1, 4.5, pal["stroke"], 1.2))
        els.append(path("M 74 80 Q 64 88 54 80", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(54, 80, -3, -1, 4.5, pal["stroke"], 1.2))
    return els


# 11. Plant Tissue Histology Cross-Sections
def render_plant_tissue_section(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "leaf")
    if kind == "leaf":
        # Leaf cross-section: upper cuticle + upper epidermis -> palisade mesophyll -> spongy mesophyll -> lower epidermis with stomata
        els.append(rect(18, 22, 92, 82, rx=5, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        # Upper waxy cuticle layer
        els.append(rect(18, 20, 92, 4.5, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.05, role="detail"))
        # Upper epidermis
        els.append(rect(18, 24.5, 92, 9.5, rx=1.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        # Tightly packed vertical palisade mesophyll columns
        for px in range(22, 100, 12):
            els.append(rect(px, 36, 9, 25, rx=2.5, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"))
        # Loose spongy mesophyll rounded cells with intercellular air spaces
        for sx, sy in ((30, 74), (48, 79), (66, 72), (84, 79), (98, 73)):
            els.append(circle(sx, sy, 6.2, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"))
        # Lower epidermis flanking a central stomatal pore framed by paired guard cells
        els.append(rect(18, 94, 34, 10, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(rect(76, 94, 34, 10, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(57.5, 99, 4.5, 5.5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(70.5, 99, 4.5, 5.5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
    elif kind == "vascular":
        # Xylem + Phloem vascular bundle cross-section
        els.append(circle(64, 64, 44, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(line(24, 64, 104, 64, stroke=pal["stroke"], sw=1.2, role="detail"))
        # Large thick-walled xylem vessels (top half)
        for xx, xy, xr in ((48, 46, 9), (64, 40, 10), (80, 46, 9)):
            els.append(circle(xx, xy, xr, fill=WHITE_LUMEN, stroke=pal["shade"], sw=1.45, role="contour", data_role="lumen"))
        # Smaller phloem sieve tubes (bottom half)
        for px, py in ((44, 78), (56, 84), (68, 78), (80, 84), (62, 94)):
            els.append(circle(px, py, 5.2, fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif kind == "root":
        # Root cross-section with Casparian strip ring & root hairs
        els.append(circle(64, 64, 34, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 20, fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 10, fill=pal["shade"], stroke=pal["stroke"], sw=1.15, role="detail"))
        # Root hairs radiating outward
        for a in (0, 45, 135, 180, 225, 315):
            rad = math.radians(a)
            els.append(line(64 + 34 * math.cos(rad), 64 + 34 * math.sin(rad), 64 + 47 * math.cos(rad), 64 + 47 * math.sin(rad), stroke=pal["stroke"], sw=1.25, role="detail"))
    else:  # nodule / mycorrhiza
        # Root axis with symbiotic Rhizobium nodules or fungal arbuscules
        els.append(path("M 64 20 L 64 108", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
        els.append(path("M 64 44 L 32 62 M 64 56 L 96 74 M 64 78 L 36 96", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        for nx, ny, nr in ((44, 54, 7.5), (82, 66, 8), (48, 88, 7), (76, 86, 6.5)):
            els.append(circle(nx, ny, nr, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
            els.append(circle(nx, ny, nr * 0.42, fill=pal["tint"], stroke="none"))
    return els


# 12. Whole Plants, Crops, Agroinfiltration & Tissue Culture
def render_plant_organism_crop(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "rosette")
    if kind == "rosette":
        # Arabidopsis rosette (top-down radial leaves)
        for a in range(0, 360, 45):
            rad = math.radians(a)
            r1 = 36 if a % 90 == 0 else 28
            lx, ly = 64 + r1 * 0.65 * math.cos(rad), 64 + r1 * 0.65 * math.sin(rad)
            els.append(ellipse(lx, ly, r1 * 0.48, 9.5, fill=pal["base"] if a % 90 == 0 else pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour", transform=f"rotate({a} {fmt(lx)} {fmt(ly)})"))
        els.append(circle(64, 64, 8, fill=pal["shade"], stroke=pal["stroke"], sw=1.25, role="contour"))
    elif kind == "grain_spike":
        # Wheat spike / rice panicle / maize ear
        els.append(line(64, 22, 64, 108, stroke=pal["stroke"], sw=1.45, role="contour"))
        for gy in (34, 46, 58, 70, 82):
            els.append(ellipse(54, gy, 9, 4.8, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="contour", transform=f"rotate(-32 54 {gy})"))
            els.append(ellipse(74, gy, 9, 4.8, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="contour", transform=f"rotate(32 74 {gy})"))
        if cfg.get("awns"):
            for ax in (48, 56, 64, 72, 80):
                els.append(line(ax, 30, ax + (ax - 64) * 0.3, 18, stroke=pal["shade"], sw=1.0, role="detail"))
    elif kind == "pod_fruit":
        # Soybean pod or tomato fruit cross-section
        if cfg.get("fruit") == "tomato":
            els.append(circle(64, 66, 36, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(circle(64, 66, 28, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
            for a in (0, 120, 240):
                rad = math.radians(a - 90)
                lx, ly = 64 + 14 * math.cos(rad), 66 + 14 * math.sin(rad)
                els.append(ellipse(lx, ly, 10, 6.5, fill=WHITE_LUMEN, stroke=pal["shade"], sw=1.0, role="detail", transform=f"rotate({a} {fmt(lx)} {fmt(ly)})", data_role="lumen"))
                els.append(circle(lx, ly, 2.2, fill=pal["shade"], stroke="none"))
            els.append(polygon([(64, 20), (69, 32), (59, 32)], fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="contour"))
        else:
            els.append(path("M 26 88 C 22 60 52 32 94 28 C 106 38 96 76 62 94 C 42 104 28 98 26 88 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
            els.append(path("M 34 86 C 46 66 66 48 92 34", fill="none", stroke=pal["shade"], sw=1.1, role="detail"))
            for sx, sy in ((46, 80), (62, 66), (78, 52)):
                els.append(circle(sx, sy, 8.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.2, role="detail"))
                els.append(circle(sx, sy, 3.0, fill=pal["shade"], stroke="none"))
    elif kind == "agroinfiltration":
        # Leaf + needleless syringe infiltrating Agrobacterium
        els.append(path("M 30 98 C 26 56 54 28 96 28 C 98 70 70 98 30 98 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(32, 96, 90, 34, stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(line(48, 78, 42, 60, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(64, 62, 78, 66, stroke=pal["shade"], sw=1.0, role="detail"))
        els.append(line(74, 52, 68, 38, stroke=pal["shade"], sw=1.0, role="detail"))
        # Syringe pressing into leaf
        els.append(rect(22, 26, 24, 11, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour", transform="rotate(38 34 31)"))
        els.append(circle(54, 48, 8, fill=pal["tint"], stroke=pal["shade"], sw=1.1, role="detail"))
        els.append(circle(54, 48, 3.2, fill=pal["shade"], stroke="none"))
    elif kind == "seedling":
        # Germinating seed + cotyledons + primary root
        els.append(line(20, 72, 108, 72, stroke=pal["shade"], sw=1.2, role="detail", dash="4 3"))
        els.append(path("M 64 72 L 64 42", fill="none", stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(48, 38, 15, 8, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour", transform="rotate(-24 48 38)"))
        els.append(ellipse(80, 38, 15, 8, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour", transform="rotate(24 80 38)"))
        els.append(line(42, 35, 58, 41, stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(line(86, 35, 70, 41, stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(path("M 64 72 Q 62 90 66 108 M 64 84 L 50 96 M 64 92 L 78 102", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 74, 9, 6, fill=pal["tint"], stroke=pal["stroke"], sw=1.2, role="contour"))
    else:  # callus / protoplast
        # Petri dish with undifferentiated callus mass
        els.append(ellipse(64, 72, 42, 26, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 72, 35, 20, fill=WHITE_LUMEN, stroke=pal["base"], sw=0.95, role="detail", data_role="lumen"))
        for cx, cy, cr in ((54, 66, 10), (72, 64, 11), (62, 54, 9.5), (64, 74, 10), (50, 74, 7)):
            els.append(circle(cx, cy, cr, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(path("M 64 46 L 64 30 M 64 36 L 54 28 M 64 36 L 74 28", fill="none", stroke=pal["shade"], sw=1.3, role="detail"))
    return els


# 13. Flower Anatomy, Pollen Tube & Plant Reproduction
def render_flower_reproduction(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "flower")
    if kind == "flower":
        # Cross-section flower: petals, stamens, central pistil & ovule
        for a in (-50, -25, 25, 50):
            rad = math.radians(a - 90)
            px, py = 64 + 28 * math.cos(rad), 66 + 28 * math.sin(rad)
            els.append(ellipse(px, py, 10, 22, fill=pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour", transform=f"rotate({a} {fmt(px)} {fmt(py)})"))
        # Central pistil (stigma, style, ovary)
        els.append(path("M 52 84 C 52 68 58 62 58 42 L 70 42 C 70 62 76 68 76 84 Q 64 96 52 84 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 39, 9, 4.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 80, 6.5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Stamens
        for sx in (44, 84):
            els.append(line(64, 86, sx, 48, stroke=pal["stroke"], sw=1.2, role="detail"))
            els.append(ellipse(sx, 45, 5, 3, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 92, 64, 108, stroke=pal["stroke"], sw=1.5, role="contour"))
    elif kind == "pollen_tube":
        # Spiny pollen grain extending pollen tube
        els.append(circle(44, 44, 18, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for a in range(0, 360, 45):
            rad = math.radians(a)
            els.append(line(44 + 18 * math.cos(rad), 44 + 18 * math.sin(rad), 44 + 23 * math.cos(rad), 44 + 23 * math.sin(rad), stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(path("M 56 56 C 72 68 78 86 96 98", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
        els.append(circle(78, 80, 4.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(92, 94, 5.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
    else:  # seed_embryo / meristem
        els.append(ellipse(64, 64, 40, 29, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 33, 22, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.0, role="detail", data_role="lumen"))
        els.append(path("M 38 64 C 46 46 74 44 86 58 C 76 74 52 78 38 64 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(path("M 42 70 Q 54 84 74 80", fill="none", stroke=pal["shade"], sw=1.35, role="detail"))
        els.append(circle(70, 58, 5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        for sx in (48, 58, 68):
            els.append(circle(sx, 74, 2.2, fill=pal["tint"], stroke=pal["stroke"], sw=0.9, role="detail"))
    return els


# 14. Bacterial Cell Morphologies & Cell Envelopes
def render_bacterial_cell(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "gram_pos_env")
    if kind in ("gram_pos_env", "gram_neg_env"):
        # Cross-section of bacterial cell envelope using curvature-consistent svg_kit.lipid_bilayer
        # Single inner cytoplasmic plasma membrane at bottom
        els.extend(lipid_bilayer(20, 108, 94, 5.2, pal, head_r=2.0, max_heads_per_leaflet=13))
        if kind == "gram_pos_env":
            # THICK outer peptidoglycan mesh layer with spanning teichoic acids
            els.append(rect(20, 30, 88, 46, rx=4, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
            for py in (40, 52, 64):
                els.append(line(24, py, 104, py, stroke=pal["stroke"], sw=1.0, role="detail"))
            for px in (34, 54, 74, 94):
                els.append(polyline([(px, 20), (px - 2.5, 32), (px + 2.5, 48), (px - 2, 64), (px, 78)], stroke=pal["shade"], sw=1.25, role="detail"))
                els.append(circle(px, 20, 2.2, fill=pal["tint"], stroke=pal["stroke"], sw=0.9, role="detail"))
        else:
            # Outer LPS-studded membrane + THIN periplasmic peptidoglycan layer
            els.extend(lipid_bilayer(20, 108, 38, 5.2, pal, head_r=2.0, max_heads_per_leaflet=13))
            for lx in (28, 46, 64, 82, 100):
                els.append(polyline([(lx, 31), (lx - 3, 24), (lx + 3, 18)], stroke=pal["shade"], sw=1.2, role="detail"))
            els.append(rect(22, 63, 84, 7, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
    elif kind == "endospore":
        # Rod bacterium housing refractile multilayer endospore
        els.append(rect(20, 42, 88, 44, rx=22, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(rect(26, 48, 76, 32, rx=16, fill=WHITE_LUMEN, stroke=pal["base"], sw=0.95, role="detail", data_role="lumen"))
        els.append(ellipse(76, 64, 22, 15, fill=pal["shade"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(76, 64, 15, 10, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(76, 64, 8, 5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="lumen"))
        els.append(path("M 32 58 Q 42 50 48 64 Q 40 76 30 68", fill="none", stroke=pal["stroke"], sw=1.1, role="detail"))
        els.append(circle(38, 58, 2.2, fill=pal["shade"], stroke="none"))
        els.append(circle(44, 72, 2.2, fill=pal["shade"], stroke="none"))
    elif kind == "spirochete":
        # Helical spirochete / spirillum
        els.append(path("M 20 64 Q 31 38 42 64 T 64 64 T 86 64 T 108 64", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
        els.append(path("M 20 72 Q 31 46 42 72 T 64 72 T 86 72 T 108 72", fill="none", stroke=pal["base"], sw=1.4, role="detail"))
        for cx, cy in ((25, 68), (31, 56), (42, 68), (53, 78), (75, 56), (97, 78)):
            els.append(circle(cx, cy, 3.0, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "cocci_cluster":
        # Staph / strep / diplo cocci
        layout = cfg.get("layout", "chain")
        pts = [(28, 64), (46, 56), (64, 64), (82, 56), (100, 64)] if layout == "chain" else [(52, 52), (76, 52), (64, 66), (48, 76), (80, 76), (64, 42)]
        for cx, cy in pts:
            els.append(circle(cx, cy, 11, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx - 2, cy - 2, 4, fill=pal["tint"], stroke="none"))
    else:  # rod_bacillus / persister / vibrio
        els.append(rect(22, 44, 72, 40, rx=20, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(rect(28, 50, 60, 28, rx=14, fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail"))
        # Nucleoid
        els.append(path("M 42 64 C 46 54 62 56 58 66 C 54 74 72 74 76 62", fill="none", stroke=pal["shade"], sw=1.35, role="detail"))
        # Ribosomes & plasmid
        els.append(circle(36, 60, 2.3, fill=pal["shade"], stroke="none"))
        els.append(circle(38, 70, 2.3, fill=pal["shade"], stroke="none"))
        els.append(circle(80, 68, 3.8, fill="none", stroke=pal["stroke"], sw=1.0, role="detail"))
        # Polar flagella
        els.append(path("M 94 60 Q 102 48 108 60 T 112 60", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(path("M 94 68 Q 102 78 108 68", fill="none", stroke=pal["shade"], sw=1.2, role="detail"))
    return els


# 15. Bacterial Molecular Machines, Secretion Systems, Biofilm & Quorum Sensing
def render_bacterial_machinery(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "flagellar_motor")
    if kind == "flagellar_motor":
        # Outer & inner membranes + L/P/MS/C rings + curved hook + filament
        els.append(rect(18, 54, 92, 8, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(rect(18, 80, 92, 8, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        # Central rod & rings
        els.append(rect(59, 42, 10, 50, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
        for ry, rw in ((53, 26), (67, 24), (81, 30), (92, 36)):
            els.append(rect(64 - rw / 2, ry, rw, 6, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="contour"))
        # Hook & flagellar whip
        els.append(path("M 64 42 Q 64 22 86 24 T 110 34", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
    elif kind == "secretion_system":
        # Type III / IV / VI needle complex spanning membranes
        els.append(rect(18, 58, 92, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(rect(18, 84, 92, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        # Basal body rings
        els.append(rect(46, 54, 36, 16, rx=4, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(rect(42, 80, 44, 16, rx=4, fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        # Needle & secreted effector dots
        els.append(rect(60, 22, 8, 34, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        for ey in (18, 36, 74):
            els.append(circle(64, ey, 2.8, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="lumen"))
    elif kind == "conjugation":
        # Two bacteria bridged by conjugative pilus transferring plasmid
        els.append(rect(16, 46, 36, 36, rx=16, fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(76, 46, 36, 36, rx=16, fill=pal["tint"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(rect(50, 60, 28, 8, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(circle(34, 64, 9, fill=pal["tint"], stroke=pal["stroke"], sw=1.2, role="detail"))
        els.append(circle(94, 64, 9, fill=WHITE_LUMEN, stroke=pal["shade"], sw=1.2, role="detail", data_role="cutout"))
        els.append(line(42, 64, 84, 64, stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(_arrow_head(84, 64, 1, 0, 4.5, pal["stroke"], 1.15))
        els.append(circle(34, 64, 3.2, fill=pal["shade"], stroke="none"))
    elif kind == "efflux_pump":
        # Tripartite efflux pump expelling antibiotic molecule
        els.append(rect(18, 42, 92, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(rect(18, 82, 92, 9, rx=2, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(polygon([(52, 34), (76, 34), (72, 94), (56, 94)], fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(rect(56, 56, 16, 14, rx=3, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 102, 64, 20, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(64, 20, 0, -1, 5.5, pal["stroke"], 1.3))
        els.append(_badge_shape(64, 20, 5, "hex", pal["shade"], pal["stroke"]))
        els.append(_badge_shape(64, 102, 4.2, "hex", pal["tint"], pal["stroke"]))
    elif kind == "biofilm":
        # EPS dome matrix on substratum with embedded bacterial rods
        els.append(rect(16, 94, 96, 10, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(path("M 20 94 C 22 44 48 28 64 28 C 80 28 106 44 108 94 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for bx, by, ang in ((44, 78, -15), (66, 74, 12), (82, 80, -10), (54, 56, 20), (74, 54, -22), (62, 42, 0)):
            els.append(rect(bx - 8, by - 4, 16, 8, rx=4, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail", transform=f"rotate({ang} {bx} {by})"))
    else:  # quorum_sensing / crispr_array
        if cfg.get("sub") == "crispr":
            els.append(line(18, 46, 110, 46, stroke=pal["stroke"], sw=1.4, role="contour"))
            for i, x in enumerate((26, 46, 66, 86)):
                els.append(polygon([(x, 36), (x + 8, 46), (x, 56), (x - 8, 46)], fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
                if i < 3:
                    els.append(rect(x + 9, 39, 10, 14, rx=2, fill=pal["base"] if i % 2 == 0 else pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
            # Target phage dsDNA rendered with accurate right-handed B-DNA helix
            els.extend(bdna_helix(24, 88, 104, 88, amp=6.0, turns=2.0, p=pal, n_rungs=10, sw=1.2))
            els.append(line(60, 56, 60, 76, stroke=pal["shade"], sw=1.15, role="detail", dash="3 2"))
            els.append(_arrow_head(60, 76, 0, 1, 4.2, pal["shade"], 1.1))
        else:
            # Quorum sensing cells + diffusing autoinducer molecules
            for cx, cy in ((34, 42), (92, 44), (62, 86)):
                els.append(rect(cx - 14, cy - 8, 28, 16, rx=8, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            for mx, my in ((56, 44), (68, 52), (52, 62), (76, 64), (64, 68), (46, 72)):
                els.append(_badge_shape(mx, my, 3.6, "hex", pal["tint"], pal["stroke"]))
    return els


# 16. Bacteriophages & Phage Cycles
def render_bacteriophage(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "t4")
    if kind in ("t4", "lambda", "t7"):
        # Icosahedral capsid head
        pts = regular_polygon_pts(64, 34, 18, 6, -90)
        els.append(polygon(pts, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64, 16), (80, 25), (64, 34), (48, 25)], fill=pal["base"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(polygon([(64, 34), (80, 25), (80, 43), (64, 52)], fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        if kind == "t4":
            # Neck/collar
            els.append(rect(56, 51, 16, 4.5, rx=1.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
            # Helical contractile tail sheath
            els.append(rect(59, 55.5, 10, 28.5, rx=1.5, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            for y in (59, 65, 71, 77):
                els.append(line(60, y, 68, y + 3, stroke=pal["stroke"], sw=0.95, role="detail"))
            # Hexagonal baseplate
            els.append(polygon([(51, 87), (55, 84), (73, 84), (77, 87), (73, 91), (55, 91)], fill=pal["shade"], stroke=pal["stroke"], sw=1.3, role="contour"))
            # Exact 6 articulated tail fibers (3 left, 3 right)
            for sx, sy, midx, midy, ex, ey in (
                (52, 87, 34, 77, 20, 106),
                (55, 89, 40, 82, 32, 108),
                (58, 90, 47, 87, 44, 108),
                (76, 87, 94, 77, 108, 106),
                (73, 89, 88, 82, 96, 108),
                (70, 90, 81, 87, 84, 108),
            ):
                els.append(polyline([(sx, sy), (midx, midy), (ex, ey)], stroke=pal["stroke"], sw=1.25, role="contour"))
        elif kind == "lambda":
            # Long flexible non-contractile tail
            els.append(rect(59, 51, 10, 4, rx=1.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
            els.append(path("M 64 55 Q 72 68 58 82 T 66 106", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
            els.append(path("M 64 55 Q 72 68 58 82 T 66 106", fill="none", stroke=pal["base"], sw=1.1, role="detail", dash="3 3"))
            els.append(line(66, 106, 54, 110, stroke=pal["stroke"], sw=1.15, role="detail"))
            els.append(line(66, 106, 78, 110, stroke=pal["stroke"], sw=1.15, role="detail"))
        else:  # t7 podovirus short stubby tail
            els.append(polygon([(58, 52), (70, 52), (67, 74), (61, 74)], fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(line(60, 62, 68, 62, stroke=pal["stroke"], sw=0.95, role="detail"))
            for sx, ex in ((59, 44), (61, 50), (67, 78), (69, 84)):
                els.append(line(sx, 72, ex, 86, stroke=pal["stroke"], sw=1.25, role="contour"))
    elif kind == "m13":
        # Filamentous M13 phage rod with displayed peptides at tip
        els.append(rect(22, 56, 84, 16, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for sx in range(30, 98, 9):
            els.append(line(sx, 57, sx + 5, 71, stroke=pal["base"], sw=1.2, role="detail"))
        for py in (56, 64, 72):
            els.append(circle(108, py, 3.6, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    else:  # phage_cycle / phage_display
        els.append(path("M 28 64 A 36 36 0 1 0 100 64 A 36 36 0 1 0 28 64", fill="none", stroke=pal["stroke"], sw=1.4, role="contour", dash="6 4"))
        for a, fk in ((-90, "base"), (30, "tint"), (150, "shade")):
            rad = math.radians(a)
            nx, ny = 64 + 36 * math.cos(rad), 64 + 36 * math.sin(rad)
            els.append(circle(nx, ny, 12, fill=pal[fk], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(polygon(regular_polygon_pts(nx, ny, 5.5, 6, -90), fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout"))
        els.append(_arrow_head(95, 46, 1, 2, 5, pal["stroke"], 1.25))
        els.append(_arrow_head(64, 100, -2, 0, 5, pal["stroke"], 1.25))
        els.append(_arrow_head(33, 46, 1, -2, 5, pal["stroke"], 1.25))
    return els


# 17. Eukaryotic Viruses (Retrovirus, Adenovirus, Herpes, Pox, Influenza)
def render_eukaryotic_virus(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "retrovirus")
    if kind == "retrovirus":
        # Enveloped spherical virion with spikes + conical capsid + diploid RNA
        els.append(circle(64, 64, 34, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 28, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.1, role="detail", data_role="lumen"))
        els.append(polygon([(54, 46), (74, 46), (69, 82), (59, 82)], fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(path("M 61 52 Q 64 62 61 74 M 67 52 Q 64 62 67 74", fill="none", stroke=pal["tint"], sw=1.1, role="detail"))
        for a in range(0, 360, 45):
            rad = math.radians(a)
            els.append(line(64 + 34 * math.cos(rad), 64 + 34 * math.sin(rad), 64 + 42 * math.cos(rad), 64 + 42 * math.sin(rad), stroke=pal["stroke"], sw=1.25, role="detail"))
            els.append(circle(64 + 44 * math.cos(rad), 64 + 44 * math.sin(rad), 3.2, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "adenovirus":
        # Naked icosahedron with vertex fiber antennae & knobs
        pts = regular_polygon_pts(64, 64, 30, 6, -90)
        els.append(polygon(pts, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 64, 16, 6, -90), fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        for px, py in pts:
            dx, dy = px - 64, py - 64
            L = math.hypot(dx, dy) or 1.0
            ex, ey = px + dx / L * 14, py + dy / L * 14
            els.append(line(px, py, ex, ey, stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(circle(ex, ey, 3.6, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif kind == "poxvirus":
        # Brick-shaped virion with dumbbell core & lateral bodies
        els.append(rect(20, 34, 88, 60, rx=18, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(rect(26, 40, 76, 48, rx=14, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.0, role="detail", data_role="lumen"))
        els.append(path("M 36 50 C 46 56 82 56 92 50 L 92 78 C 82 72 46 72 36 78 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 44, 14, 4.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.05, role="detail"))
        els.append(ellipse(64, 84, 14, 4.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.05, role="detail"))
        for tx in (36, 50, 64, 78, 92):
            els.append(line(tx, 34, tx, 38, stroke=pal["shade"], sw=1.0, role="detail"))
    elif kind == "influenza":
        # Enveloped virion with 8 segmented RNP coils + HA/NA spikes
        els.append(circle(64, 64, 34, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for rx in (43, 49, 55, 61, 67, 73, 79, 85):
            h = 26 if 49 <= rx <= 79 else 18
            els.append(line(rx, 64 - h / 2, rx, 64 + h / 2, stroke=pal["shade"], sw=1.4, role="detail"))
        for a in range(0, 360, 36):
            rad = math.radians(a)
            els.append(line(64 + 34 * math.cos(rad), 64 + 34 * math.sin(rad), 64 + 43 * math.cos(rad), 64 + 43 * math.sin(rad), stroke=pal["stroke"], sw=1.2, role="detail"))
            els.append(_badge_shape(64 + 44 * math.cos(rad), 64 + 44 * math.sin(rad), 2.8, "sq" if a % 72 == 0 else "circle", pal["base"], pal["stroke"]))
    else:  # herpesvirus / helical_rod
        # Large enveloped capsid + tegument
        els.append(circle(64, 64, 42, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 64, 24, 6, -90), fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 12, fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="detail"))
        for a in (30, 90, 150, 210, 270, 330):
            rad = math.radians(a)
            els.append(circle(64 + 33 * math.cos(rad), 64 + 33 * math.sin(rad), 3.4, fill=pal["shade"], stroke="none"))
    return els


# 18. Yeasts, Filamentous Fungi & Archaea
def render_fungi_archaea(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "budding_yeast")
    if kind == "budding_yeast":
        # Mother cell + emerging daughter bud + nucleus + vacuole + bud scars
        els.append(ellipse(54, 72, 26, 30, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(82, 42, 15, 17, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(50, 62, 9, fill=pal["shade"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(circle(50, 62, 3.2, fill=pal["tint"], stroke="none"))
        els.append(circle(60, 84, 11, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.1, role="detail", data_role="lumen"))
        els.append(circle(82, 42, 5.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(38, 86, 4.5, 2.5, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(42, 96, 4.5, 2.5, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "fission_yeast":
        # S. pombe rod with central division septum & dual nuclei
        els.append(rect(20, 46, 88, 36, rx=18, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(rect(25, 51, 78, 26, rx=13, fill=WHITE_LUMEN, stroke=pal["base"], sw=0.95, role="detail", data_role="lumen"))
        els.append(rect(61, 46, 6, 36, rx=1, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(circle(42, 64, 8.5, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(circle(42, 64, 3.0, fill=pal["tint"], stroke="none"))
        els.append(circle(86, 64, 8.5, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(circle(86, 64, 3.0, fill=pal["tint"], stroke="none"))
        els.append(line(64, 46, 64, 82, stroke=pal["tint"], sw=1.0, role="detail"))
    elif kind == "hyphae_conidia":
        # Septate branching hyphae with apical conidiophore spores
        els.append(path("M 64 108 L 64 56 M 64 82 L 32 64 M 64 76 L 96 58", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
        for sy in (94, 70):
            els.append(line(58, sy, 70, sy, stroke=pal["shade"], sw=1.2, role="detail"))
        els.append(circle(64, 48, 12, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        for a in range(-150, -20, 26):
            rad = math.radians(a)
            for r in (18, 26):
                els.append(circle(64 + r * math.cos(rad), 48 + r * math.sin(rad), 3.4, fill=pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail"))
    else:  # archaea_slayer / methanogen
        # Archaea cell with hexagonal S-layer lattice & archaellum
        outer = regular_polygon_pts(60, 64, 34, 6, 0)
        els.append(polygon(outer, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(60, 64, 24, 6, 0), fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(polygon(regular_polygon_pts(60, 64, 12, 6, 0), fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        for vx, vy in outer:
            els.append(circle(vx, vy, 2.6, fill=pal["shade"], stroke=pal["stroke"], sw=0.9, role="detail"))
        els.append(path("M 94 64 Q 102 52 108 64 T 112 72", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
    return els


# 19. Invertebrate & Aquatic Model Organisms
def render_invertebrate_model(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "celegans")
    if kind == "celegans":
        # Smooth, unsegmented cylindrical nematode tapered cleanly at both ends with anterior pharynx bulb
        els.append(path("M 18 82 C 26 38 56 32 72 58 C 84 78 98 74 110 46 C 102 86 78 92 62 68 C 50 48 32 54 18 82 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        # Smooth internal intestinal lumen (unsegmented)
        els.append(path("M 36 58 C 50 46 62 56 70 68 C 80 80 92 78 102 60", fill="none", stroke=pal["base"], sw=1.2, role="detail"))
        # Anterior pharynx (procorpus + terminal bulb)
        els.append(ellipse(31, 62, 4.5, 3.0, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail", transform="rotate(-52 31 62)"))
        els.append(circle(38, 54, 4.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.05, role="detail"))
        # Developing oval embryos in midbody gonad
        els.append(ellipse(55, 53, 4.2, 2.6, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", transform="rotate(14 55 53)", data_role="lumen"))
        els.append(ellipse(65, 61, 4.2, 2.6, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", transform="rotate(48 65 61)", data_role="lumen"))
        els.append(ellipse(75, 72, 4.0, 2.5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", transform="rotate(32 75 72)", data_role="lumen"))
        els.append(circle(86, 75, 2.6, fill=pal["base"], stroke=pal["stroke"], sw=0.9, role="detail"))
    elif kind == "drosophila":
        # Fruit fly top-down: 3 body segments (head w/ compound eyes, thorax, striped abdomen), 6 legs on thorax, 2 wings
        # 6 articulated legs (3 pairs attached to thorax)
        for leg_pts in (
            [(55, 48), (42, 41), (34, 32)],
            [(53, 55), (36, 56), (26, 62)],
            [(55, 62), (40, 74), (32, 90)],
            [(73, 48), (86, 41), (94, 32)],
            [(75, 55), (92, 56), (102, 62)],
            [(73, 62), (88, 74), (96, 90)],
        ):
            els.append(polyline(leg_pts, stroke=pal["stroke"], sw=1.2, role="detail"))
        # 2 veined wings
        els.append(ellipse(42, 60, 12, 26, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour", transform="rotate(28 42 60)"))
        els.append(ellipse(86, 60, 12, 26, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour", transform="rotate(-28 86 60)"))
        # Striped abdomen
        els.append(ellipse(64, 82, 11, 18, fill=pal["base"], stroke=pal["stroke"], sw=1.4, role="contour"))
        for ay in (74, 82, 90):
            els.append(line(55, ay, 73, ay, stroke=pal["stroke"], sw=1.05, role="detail"))
        # Thorax
        els.append(ellipse(64, 54, 11, 13, fill=pal["shade"], stroke=pal["stroke"], sw=1.4, role="contour"))
        # Head with paired compound eyes
        els.append(circle(64, 36, 9, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(circle(56, 35, 4.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(72, 35, 4.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif kind == "hydra":
        # Tubular body stalk + basal disc + 6 waving tentacles
        els.append(path("M 56 106 L 59 52 L 69 52 L 72 106 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 106, 12, 4, fill=pal["shade"], stroke=pal["stroke"], sw=1.2, role="contour"))
        for tx, ty, cx, cy in ((26, 26, 44, 42), (38, 20, 50, 36), (54, 18, 58, 34), (74, 18, 70, 34), (90, 20, 78, 36), (102, 26, 84, 42)):
            els.append(path(f"M 64 52 Q {cx} {cy} {tx} {ty}", fill="none", stroke=pal["stroke"], sw=1.35, role="contour"))
    elif kind == "planarian":
        # Flatworm with triangular auricle head, two eyespots, pharynx & regeneration cut lines
        els.append(path("M 64 20 L 82 38 L 74 44 L 78 96 Q 64 110 50 96 L 54 44 L 46 38 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(58, 34, 3.2, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout"))
        els.append(circle(70, 34, 3.2, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout"))
        els.append(circle(58, 34, 1.3, fill=pal["stroke"], stroke="none"))
        els.append(circle(70, 34, 1.3, fill=pal["stroke"], stroke="none"))
        els.append(ellipse(64, 68, 5.5, 11, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(38, 54, 90, 54, stroke=pal["shade"], sw=1.2, role="detail", dash="4 3"))
        els.append(line(38, 82, 90, 82, stroke=pal["shade"], sw=1.2, role="detail", dash="4 3"))
    elif kind == "diatom":
        # Pennate or centric diatom silica frustule
        els.append(ellipse(64, 64, 44, 22, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 36, 15, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(line(26, 64, 102, 64, stroke=pal["stroke"], sw=1.2, role="detail"))
        for rx in (36, 46, 56, 64, 72, 82, 92):
            els.append(line(rx, 50, rx, 78, stroke=pal["shade"], sw=0.95, role="detail"))
    else:  # squid / urchin / mosquito / coral
        # Sea urchin / radial marine invertebrate
        els.append(circle(64, 64, 24, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 12, fill=pal["tint"], stroke=pal["stroke"], sw=1.15, role="detail"))
        for a in range(0, 360, 30):
            rad = math.radians(a)
            els.append(line(64 + 24 * math.cos(rad), 64 + 24 * math.sin(rad), 64 + 44 * math.cos(rad), 64 + 44 * math.sin(rad), stroke=pal["stroke"], sw=1.25, role="contour"))
    return els


# 20. Aquatic, Amphibian & Avian Models (Zebrafish, Xenopus, Axolotl, Chick)
def render_aquatic_amphibian_model(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "zebrafish")
    if kind == "zebrafish":
        # Streamlined zebrafish silhouette with stripes & forked caudal fin
        els.append(path("M 22 64 C 34 46 64 44 88 58 L 106 46 L 100 64 L 106 82 L 88 70 C 64 84 34 82 22 64 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(polygon([(52, 48), (68, 36), (72, 50)], fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(66, 76), (78, 88), (82, 73)], fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="contour"))
        els.append(path("M 42 54 Q 46 64 42 74", fill="none", stroke=pal["stroke"], sw=1.05, role="detail"))
        for sy in (58, 64, 70):
            els.append(line(44, sy, 88, sy, stroke=pal["shade"], sw=1.25, role="detail"))
        els.append(circle(32, 60, 3.6, fill=pal["stroke"], stroke="none"))
    elif kind == "zf_embryo":
        # Chorion sphere + curled embryo + large yolk sac + somites
        els.append(circle(64, 64, 42, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 36, fill=WHITE_LUMEN, stroke=pal["base"], sw=0.95, role="detail", data_role="lumen"))
        els.append(circle(64, 72, 20, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(path("M 42 66 C 40 42 74 36 86 58 C 90 68 86 80 78 86", fill="none", stroke=pal["stroke"], sw=1.6, role="contour"))
        els.append(circle(46, 52, 4.2, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        for sx, sy in ((58, 44), (68, 45), (78, 52)):
            els.append(circle(sx, sy, 2.2, fill=pal["shade"], stroke="none"))
    elif kind == "xenopus":
        # Dorsal frog silhouette with webbed hind legs
        els.append(ellipse(64, 64, 22, 26, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 66, 13, 17, fill=pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(64, 38, 16, 12, fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(circle(54, 34, 4, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(74, 34, 4, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        # Hind legs
        els.append(path("M 44 76 L 26 90 L 38 104", fill="none", stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(path("M 84 76 L 102 90 L 90 104", fill="none", stroke=pal["stroke"], sw=1.5, role="contour"))
        # Forelegs
        els.append(path("M 46 50 L 30 44 M 82 50 L 98 44", fill="none", stroke=pal["stroke"], sw=1.4, role="contour"))
    elif kind == "axolotl":
        # Salamander head/body with 3 pairs of feathery external gills
        els.append(path("M 36 52 C 36 32 76 32 76 52 L 82 88 Q 64 106 46 88 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for gy in (44, 52, 60):
            els.append(line(36, gy, 20, gy - 4, stroke=pal["shade"], sw=1.4, role="contour"))
            els.append(line(76, gy, 92, gy - 4, stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(circle(48, 46, 3.2, fill=pal["stroke"], stroke="none"))
        els.append(circle(64, 46, 3.2, fill=pal["stroke"], stroke="none"))
        els.append(path("M 78 76 L 102 82", fill="none", stroke=pal["base"], sw=1.45, role="detail", dash="3 2"))
        els.append(circle(102, 82, 5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
    else:  # chick_egg / cam_assay
        egg_fill = TISSUE_HEXES[0] if cfg.get("tissue") else pal["tint"]
        els.append(path("M 64 20 C 86 20 98 54 96 80 C 94 100 80 108 64 108 C 48 108 34 100 32 80 C 30 54 42 20 64 20 Z", fill=egg_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 68, 22, fill=WHITE_LUMEN, stroke=pal["base"], sw=1.05, role="detail", data_role="lumen"))
        els.append(circle(64, 68, 16, fill=pal["tint"], stroke=pal["stroke"], sw=1.2, role="contour"))
        # Branching CAM vasculature
        els.append(line(64, 68, 44, 50, stroke=pal["shade"], sw=1.2, role="detail"))
        els.append(line(64, 68, 84, 52, stroke=pal["shade"], sw=1.2, role="detail"))
        els.append(line(64, 68, 46, 86, stroke=pal["shade"], sw=1.2, role="detail"))
        els.append(line(64, 68, 82, 86, stroke=pal["shade"], sw=1.2, role="detail"))
        els.append(circle(64, 68, 6, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
    return els


# 21. Mammalian Preclinical Models (Mouse, Rat, Rabbit, Pig, NHP, Bat, etc.)
def render_mammalian_model(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    species = cfg.get("species", "mouse")
    cue = cfg.get("cue", "none")  # none, tumor, gene, syringe, ear_tag, humanized
    body_fill = TISSUE_HEXES[0] if cfg.get("tissue") else pal["tint"]

    if species in ("mouse", "rat", "hamster", "guinea_pig", "mole_rat"):
        # Side-profile rodent silhouette
        tail_end = 110 if species == "rat" else (106 if species == "mouse" else 92)
        els.append(ellipse(58, 72, 28, 18, fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(32, 68, 14, 11, fill=body_fill, stroke=pal["stroke"], sw=1.45, role="contour"))
        # Ear + inner ear
        ear_r = 7.5 if species in ("mouse", "rat") else (5.0 if species == "hamster" else 3.2)
        els.append(circle(38, 54, ear_r, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
        els.append(circle(38, 54, ear_r * 0.48, fill=pal["tint"], stroke="none"))
        els.append(circle(26, 65, 2.5, fill=pal["stroke"], stroke="none"))
        els.append(circle(19, 70, 2.0, fill=pal["shade"], stroke="none"))
        # Legs
        els.append(line(42, 88, 38, 98, stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(72, 88, 76, 98, stroke=pal["stroke"], sw=1.45, role="contour"))
        # Tail
        if species not in ("hamster", "guinea_pig"):
            els.append(path(f"M 86 72 Q 98 62 {tail_end} 76", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
        else:
            els.append(line(52, 88, 54, 97, stroke=pal["stroke"], sw=1.3, role="detail"))
    elif species == "rabbit":
        els.append(ellipse(62, 74, 28, 19, fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(circle(36, 60, 13, fill=body_fill, stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(36, 36, 5.5, 16, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour", transform="rotate(-12 36 36)"))
        els.append(ellipse(45, 36, 5.5, 16, fill=pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour", transform="rotate(8 45 36)"))
        els.append(circle(92, 74, 6.5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.2, role="contour", data_role="cutout"))
        els.append(circle(31, 58, 2.5, fill=pal["stroke"], stroke="none"))
        els.append(line(46, 91, 42, 100, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(76, 91, 80, 100, stroke=pal["stroke"], sw=1.4, role="contour"))
    elif species in ("pig", "ferret", "nhp"):
        if species == "pig":
            els.append(ellipse(64, 68, 32, 20, fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(rect(22, 62, 12, 12, rx=4, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(polygon([(36, 52), (46, 40), (50, 54)], fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
            els.append(circle(36, 62, 2.4, fill=pal["stroke"], stroke="none"))
            for lx in (44, 54, 74, 84):
                els.append(line(lx, 86, lx, 102, stroke=pal["stroke"], sw=1.5, role="contour"))
        elif species == "ferret":
            els.append(path("M 24 68 C 34 52 78 52 94 68 C 94 78 82 82 64 80 C 44 82 28 80 24 68 Z", fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(circle(32, 60, 4.5, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
            els.append(circle(29, 66, 2.2, fill=pal["stroke"], stroke="none"))
            els.append(path("M 94 68 Q 104 62 110 72", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
            for lx in (36, 46, 74, 84):
                els.append(line(lx, 78, lx, 94, stroke=pal["stroke"], sw=1.45, role="contour"))
        else:  # non-human primate silhouette
            els.append(circle(64, 34, 14, fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(circle(49, 34, 4.5, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
            els.append(circle(79, 34, 4.5, fill=pal["base"], stroke=pal["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(64, 38, 8, 5, fill=pal["tint"], stroke=pal["stroke"], sw=0.95, role="detail"))
            els.append(rect(48, 50, 32, 36, rx=12, fill=body_fill, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(line(48, 58, 32, 82, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(line(80, 58, 96, 82, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(line(56, 86, 54, 106, stroke=pal["stroke"], sw=1.5, role="contour"))
            els.append(line(72, 86, 74, 106, stroke=pal["stroke"], sw=1.5, role="contour"))
    else:  # bat immunology model
        els.append(path("M 64 56 L 20 38 Q 28 62 42 74 L 54 68 L 64 78 L 74 68 L 86 74 Q 100 62 108 38 Z", fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(54, 56, 30, 58, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(56, 62, 42, 72, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(74, 56, 98, 58, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(line(72, 62, 86, 72, stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(64, 62, 9, 16, fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(58, 46), (56, 36), (62, 44)], fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="contour"))
        els.append(polygon([(70, 46), (72, 36), (66, 44)], fill=pal["shade"], stroke=pal["stroke"], sw=1.1, role="contour"))

    # Experimental cue overlay
    if cue == "tumor":
        els.append(circle(70, 62, 8.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.25, role="detail"))
        els.append(circle(72, 60, 3.2, fill=pal["tint"], stroke="none"))
    elif cue == "gene":
        els.extend(bdna_helix(78, 20, 78, 48, amp=5.0, turns=1.35, p=pal, n_rungs=8, sw=1.15))
    elif cue == "syringe":
        els.append(line(76, 24, 62, 54, stroke=pal["stroke"], sw=1.35, role="detail"))
        els.append(rect(72, 18, 12, 18, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=1.15, role="detail", transform="rotate(24 78 27)"))
    elif cue == "humanized":
        els.append(circle(84, 30, 10, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="detail"))
        els.append(circle(84, 27, 3.2, fill=WHITE_LUMEN, stroke="none"))
        els.append(path("M 78 36 Q 84 31 90 36", fill="none", stroke=WHITE_LUMEN, sw=1.2, role="detail"))
    elif cue == "ear_tag":
        els.append(rect(34, 44, 8, 6, rx=1.5, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    return els


# 22. 3D Organoids, Assembloids, Tumoroids & Gastruloids
def render_organoid_3d(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "brain")
    if kind == "brain":
        # Cerebral organoid with neural rosettes & ventricles
        els.append(path("M 64 20 C 90 18 108 38 106 64 C 108 90 88 108 64 106 C 38 108 18 88 22 64 C 18 38 38 18 64 20 Z", fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        for rx, ry, rr in ((48, 48, 12), (78, 52, 11), (62, 78, 13)):
            els.append(circle(rx, ry, rr, fill=pal["base"], stroke=pal["stroke"], sw=1.25, role="contour"))
            els.append(circle(rx, ry, rr * 0.42, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="lumen"))
        els.append(circle(40, 74, 4.5, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(circle(86, 74, 4.5, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
    elif kind == "assembloid":
        # Fused two-region organoid (e.g. cortical-striatal) with migrating axons
        els.append(circle(46, 64, 28, fill=pal["tint"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(circle(82, 64, 26, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        els.append(path("M 42 54 Q 64 48 84 54", fill="none", stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(path("M 44 64 Q 64 64 84 64", fill="none", stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(path("M 42 74 Q 64 80 84 74", fill="none", stroke=pal["stroke"], sw=1.15, role="detail"))
        els.append(circle(44, 64, 7, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(84, 64, 7, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        els.append(circle(36, 48, 3.5, fill=pal["base"], stroke="none"))
        els.append(circle(90, 78, 3.5, fill=pal["shade"], stroke="none"))
    elif kind == "intestinal":
        # Budding crypt-villus intestinal/colon organoid
        els.append(circle(64, 64, 24, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.35, role="contour", data_role="lumen"))
        for a in range(0, 360, 60):
            rad = math.radians(a)
            bx, by = 64 + 30 * math.cos(rad), 64 + 30 * math.sin(rad)
            els.append(circle(bx, by, 13, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(circle(bx, by, 5, fill=pal["tint"], stroke="none"))
    elif kind == "tubuloid":
        # Kidney / pancreatic / airway branching tubuloid
        els.append(path("M 28 84 Q 36 40 64 56 T 100 44", fill="none", stroke=pal["base"], sw=1.6, role="contour"))
        for cx, cy in ((36, 72), (50, 52), (68, 58), (84, 66), (96, 48)):
            els.append(circle(cx, cy, 11, fill=pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(circle(cx, cy, 4.5, fill=WHITE_LUMEN, stroke=pal["shade"], sw=0.95, role="detail", data_role="lumen"))
    else:  # vascularized_tumoroid / hepatic / cardiac
        els.append(circle(64, 64, 30, fill=pal["base"], stroke=pal["stroke"], sw=1.5, role="contour"))
        for cx, cy in ((52, 54), (72, 52), (62, 68), (50, 74), (76, 72)):
            els.append(circle(cx, cy, 8, fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail"))
        # Vascular sprouts invading spheroid
        els.append(line(18, 40, 42, 54, stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(line(18, 88, 40, 76, stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(line(110, 42, 86, 54, stroke=pal["shade"], sw=1.4, role="contour"))
        els.append(line(110, 86, 86, 74, stroke=pal["shade"], sw=1.4, role="contour"))
    return els


# 23. Organ-on-Chip & Microphysiological Systems
def render_organ_on_chip(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "dual_channel")
    if kind == "dual_channel":
        # Classic PDMS lung/gut/BBB chip with parallel perfusable microchannels, porous membrane & vacuum side chambers
        els.append(rect(16, 26, 96, 76, rx=7, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        # Left & right hollow vacuum side chambers for cyclic mechanical stretch
        els.append(rect(22, 42, 10, 44, rx=3, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.15, role="contour", data_role="lumen"))
        els.append(rect(96, 42, 10, 44, rx=3, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.15, role="contour", data_role="lumen"))
        els.append(line(29, 64, 24, 64, stroke=pal["shade"], sw=1.1, role="detail"))
        els.append(_arrow_head(24, 64, -1, 0, 3.2, pal["shade"], 1.05))
        els.append(line(99, 64, 104, 64, stroke=pal["shade"], sw=1.1, role="detail"))
        els.append(_arrow_head(104, 64, 1, 0, 3.2, pal["shade"], 1.05))
        # Central parallel perfusable microchannels separated by porous membrane
        els.append(rect(36, 42, 56, 44, rx=3, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.2, role="contour", data_role="lumen"))
        els.append(line(38, 64, 90, 64, stroke=pal["stroke"], sw=1.35, role="contour", dash="4 3"))
        # Top epithelial cells
        for cx in (41, 53, 65, 77):
            els.append(rect(cx, 53, 9, 9, rx=2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        # Bottom endothelial cells
        for cx in (41, 57, 73):
            els.append(rect(cx, 66, 12, 6, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=0.95, role="detail"))
        # Microchannel inlet/outlet ports
        for px, py in ((38, 22), (82, 22), (38, 102), (82, 102)):
            els.append(rect(px, py, 8, 4, rx=1, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif kind == "multi_organ":
        # Body-on-chip linked organ chambers
        els.append(rect(16, 26, 96, 76, rx=8, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(line(34, 64, 94, 64, stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(path("M 34 64 L 34 44 L 94 44 L 94 64", fill="none", stroke=pal["shade"], sw=1.15, role="detail"))
        for cx, fk in ((34, "base"), (64, "shade"), (94, "base")):
            els.append(circle(cx, 64, 13, fill=pal[fk], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, 64, 5.5, fill=WHITE_LUMEN, stroke=pal["stroke"], sw=0.95, role="detail", data_role="cutout"))
    else:  # transwell / vascular_chip
        els.append(rect(24, 24, 80, 82, rx=6, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        els.append(path("M 34 24 L 34 70 L 94 70 L 94 24", fill=WHITE_LUMEN, stroke=pal["stroke"], sw=1.3, role="contour", data_role="lumen"))
        els.append(line(36, 70, 92, 70, stroke=pal["shade"], sw=1.4, role="detail", dash="3 3"))
        for cx in (40, 52, 64, 76, 86):
            els.append(circle(cx, 62, 4.2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
        els.append(rect(28, 78, 72, 22, rx=3, fill=pal["base"], stroke="none"))
    return els


# 24. 3D Bioprinter Nozzles, Hydrogels & Tissue Scaffolds
def render_bioprinter_scaffold(pal: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "extrusion")
    if kind == "extrusion":
        # Extrusion printhead nozzle depositing stacked bioink filaments
        els.append(rect(52, 18, 24, 22, rx=3, fill=pal["shade"], stroke=pal["stroke"], sw=1.4, role="contour"))
        els.append(line(56, 26, 72, 26, stroke=pal["tint"], sw=1.0, role="detail"))
        els.append(polygon([(54, 40), (74, 40), (67, 58), (61, 58)], fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        # Deposited layered scaffold
        for ly, fk in ((70, "base"), (80, "tint"), (90, "base"), (100, "shade")):
            els.append(rect(26, ly, 76, 8, rx=4, fill=pal[fk], stroke=pal["stroke"], sw=1.2, role="contour"))
        els.append(path("M 64 58 L 64 70", fill="none", stroke=pal["stroke"], sw=1.45, role="contour"))
    elif kind == "lattice_scaffold":
        # 3D porous biomaterial lattice with seeded cells
        els.append(rect(22, 22, 84, 84, rx=6, fill=pal["tint"], stroke=pal["stroke"], sw=1.45, role="contour"))
        for g in (42, 64, 86):
            els.append(line(24, g, 104, g, stroke=pal["base"], sw=1.5, role="contour"))
            els.append(line(g, 24, g, 104, stroke=pal["base"], sw=1.5, role="contour"))
        for cx, cy in ((32, 32), (53, 53), (75, 75), (95, 32), (32, 95)):
            els.append(circle(cx, cy, 4.8, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    else:  # hanging_drop / microwell_array
        els.append(rect(20, 26, 88, 12, rx=3, fill=pal["shade"], stroke=pal["stroke"], sw=1.35, role="contour"))
        for mx in (36, 64, 92):
            els.append(path(f"M {mx - 10} 38 L {mx - 10} 76 A 10 10 0 0 0 {mx + 10} 76 L {mx + 10} 38", fill=pal["tint"], stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(circle(mx, 74, 6.2, fill=pal["base"], stroke=pal["stroke"], sw=1.1, role="detail"))
            els.append(circle(mx, 74, 2.3, fill=pal["tint"], stroke="none"))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    "sbol_part": render_sbol_part,
    "logic_circuit": render_logic_circuit,
    "rna_riboswitch": render_rna_riboswitch,
    "bioreactor_vessel": render_bioreactor_vessel,
    "wave_hollow_reactor": render_wave_hollow_reactor,
    "probe_pump_sensor": render_probe_pump_sensor,
    "chromatography_column": render_chromatography_column,
    "fill_finish_lyo": render_fill_finish_lyo,
    "plant_cell_organelle": render_plant_cell_organelle,
    "photosynthesis_pathway": render_photosynthesis_pathway,
    "plant_tissue_section": render_plant_tissue_section,
    "plant_organism_crop": render_plant_organism_crop,
    "flower_reproduction": render_flower_reproduction,
    "bacterial_cell": render_bacterial_cell,
    "bacterial_machinery": render_bacterial_machinery,
    "bacteriophage": render_bacteriophage,
    "eukaryotic_virus": render_eukaryotic_virus,
    "fungi_archaea": render_fungi_archaea,
    "invertebrate_model": render_invertebrate_model,
    "aquatic_amphibian_model": render_aquatic_amphibian_model,
    "mammalian_model": render_mammalian_model,
    "organoid_3d": render_organoid_3d,
    "organ_on_chip": render_organ_on_chip,
    "bioprinter_scaffold": render_bioprinter_scaffold,
}


def apply_structural_signature(
    els: List[str], pal: Dict[str, str], idx: int, variant_tag: str | None = None
) -> List[str]:
    """Ensure subtle, purposeful schematic accent markers so sibling icons in a family remain visually distinct."""
    out = list(els)
    if not variant_tag:
        return out
    # Place clean schematic indicators inside the safe box [18..110]
    if variant_tag == "plus":
        out.append(line(98, 22, 108, 22, stroke=pal["shade"], sw=1.25, role="detail"))
        out.append(line(103, 17, 103, 27, stroke=pal["shade"], sw=1.25, role="detail"))
    elif variant_tag == "minus":
        out.append(line(98, 22, 108, 22, stroke=pal["shade"], sw=1.35, role="detail"))
    elif variant_tag == "arrow_up":
        out.append(line(103, 30, 103, 18, stroke=pal["shade"], sw=1.25, role="detail"))
        out.append(_arrow_head(103, 18, 0, -1, 4.2, pal["shade"], 1.15))
    elif variant_tag == "arrow_dn":
        out.append(line(103, 18, 103, 30, stroke=pal["shade"], sw=1.25, role="detail"))
        out.append(_arrow_head(103, 30, 0, 1, 4.2, pal["shade"], 1.15))
    elif variant_tag == "arrow_lr":
        out.append(line(95, 22, 109, 22, stroke=pal["shade"], sw=1.2, role="detail"))
        out.append(_arrow_head(109, 22, 1, 0, 4, pal["shade"], 1.1))
    elif variant_tag == "dots_2":
        out.append(circle(99, 22, 2.6, fill=pal["base"], stroke=pal["stroke"], sw=0.9, role="detail"))
        out.append(circle(107, 22, 2.6, fill=pal["shade"], stroke=pal["stroke"], sw=0.9, role="detail"))
    elif variant_tag == "dots_3":
        for dx, dy in ((98, 24), (104, 18), (108, 25)):
            out.append(circle(dx, dy, 2.3, fill=pal["base"], stroke=pal["stroke"], sw=0.9, role="detail"))
    elif variant_tag == "ring_corner":
        out.append(circle(103, 23, 5.5, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="detail"))
        out.append(circle(103, 23, 2.2, fill=pal["shade"], stroke="none"))
    elif variant_tag == "hex_corner":
        out.append(_badge_shape(103, 23, 5.5, "hex", pal["base"], pal["stroke"]))
    elif variant_tag == "dia_corner":
        out.append(_badge_shape(103, 23, 5.5, "diamond", pal["tint"], pal["stroke"]))
    elif variant_tag == "tri_corner":
        out.append(_badge_shape(103, 23, 5.5, "tri", pal["shade"], pal["stroke"]))
    elif variant_tag == "sq_corner":
        out.append(_badge_shape(103, 23, 5.5, "sq", pal["base"], pal["stroke"]))
    elif variant_tag == "wave_top":
        out.append(path("M 92 22 Q 97 16 102 22 T 110 22", fill="none", stroke=pal["shade"], sw=1.2, role="detail"))
    elif variant_tag == "bar_bottom":
        out.append(rect(24, 104, 80, 5, rx=2, fill=pal["shade"], stroke=pal["stroke"], sw=1.0, role="detail"))
    elif variant_tag == "dash_frame":
        out.append(path("M 26 16 L 102 16 Q 112 16 112 26 L 112 102 Q 112 112 102 112 L 26 112 Q 16 112 16 102 L 16 26 Q 16 16 26 16 Z", fill="none", stroke=pal["shade"], sw=1.0, role="detail", dash="5 4"))
    elif variant_tag == "split_v":
        out.append(line(64, 18, 64, 110, stroke=pal["shade"], sw=1.0, role="detail", dash="3 3"))
    elif variant_tag == "ring_bl":
        out.append(circle(24, 102, 5.2, fill=pal["base"], stroke=pal["stroke"], sw=1.05, role="detail"))
    elif variant_tag == "hex_bl":
        out.append(_badge_shape(24, 102, 5.5, "hex", pal["tint"], pal["stroke"]))
    elif variant_tag == "dia_bl":
        out.append(_badge_shape(24, 102, 5.5, "diamond", pal["shade"], pal["stroke"]))
    elif variant_tag == "tri_bl":
        out.append(_badge_shape(24, 102, 5.5, "tri", pal["base"], pal["stroke"]))
    elif variant_tag == "bolt_tr":
        out.append(polyline([(104, 16), (99, 23), (105, 23), (100, 30)], stroke=pal["shade"], sw=1.2, role="detail"))
    elif variant_tag == "cycle_tr":
        out.append(path("M 98 23 A 5.5 5.5 0 1 1 107 26", fill="none", stroke=pal["stroke"], sw=1.15, role="detail"))
        out.append(_arrow_head(107, 26, -1, 1, 3.5, pal["stroke"], 1.05))
    elif variant_tag == "shield_tr":
        out.append(polygon([(103, 17), (109, 20), (107, 28), (103, 31), (99, 28), (97, 20)], fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail"))
    elif variant_tag == "star_tr":
        out.append(line(98, 23, 108, 23, stroke=pal["stroke"], sw=1.05, role="detail"))
        out.append(line(103, 18, 103, 28, stroke=pal["stroke"], sw=1.05, role="detail"))
        out.append(line(99.5, 19.5, 106.5, 26.5, stroke=pal["stroke"], sw=0.95, role="detail"))
        out.append(line(106.5, 19.5, 99.5, 26.5, stroke=pal["stroke"], sw=0.95, role="detail"))
    return out


# ---------------------------------------------------------------------------
# Batch Definitions (Batches 107..116, 50 icons each = 500 unique icons)
# Tuple format: (slug, title, category, palette, renderer, cfg, vtag, tags, brief)
# ---------------------------------------------------------------------------

BATCH_SPECS: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], str | None, List[str], str]]]] = [
    # =========================================================================
    # Batch 107: Synthetic Genetic Circuits & SBOL Parts (50)
    # =========================================================================
    (
        "eb107_synthetic_genetic_circuits",
        "Synthetic Genetic Circuits & SBOL Parts",
        [
            ("sbol_promoter", "SBOL constitutive promoter", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "promoter"}, None, ["SBOL", "promoter", "genetic-part"], "Bent transcription arrow rising from a horizontal DNA backbone."),
            ("inducible_promoter", "Inducible promoter", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "promoter", "reg": "inducer"}, None, ["promoter", "inducible", "synthetic-biology"], "Bent promoter arrow paired with clustered small-molecule inducer hexagons."),
            ("repressible_promoter", "Repressible promoter", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "promoter", "reg": "rep"}, None, ["promoter", "repressor", "regulation"], "Bent promoter arrow modulated by an inhibitory T-bar repressor arc."),
            ("activator_promoter", "Activator-dependent promoter", "dna-rna-crispr", "sage_teal", "sbol_part", {"part": "promoter", "reg": "act"}, None, ["promoter", "activator", "transcription"], "Bent promoter arrow receiving a positive activation arrow from an upstream regulator."),
            ("dual_regulated_promoter", "Dual-regulated promoter", "dna-rna-crispr", "dusty_plum", "sbol_part", {"part": "promoter", "reg": "dual"}, None, ["promoter", "dual-control", "circuit"], "Promoter flanked by simultaneous activator and repressor regulatory inputs."),
            ("bidirectional_promoter", "Bidirectional promoter", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "bidir_promoter"}, None, ["promoter", "bidirectional", "SBOL"], "Paired opposite-facing transcription arrows emerging from a central DNA locus."),
            ("optogenetic_promoter", "Light-inducible optogenetic promoter", "dna-rna-crispr", "muted_ochre", "sbol_part", {"part": "promoter", "reg": "light"}, None, ["optogenetics", "light-inducible", "promoter"], "Promoter arrow illuminated by three angular photon rays from above."),
            ("thermal_promoter", "Temperature-sensitive promoter", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "promoter", "reg": "temp"}, None, ["thermosensor", "promoter", "synthetic-biology"], "Promoter paired with a schematic thermometer bulb indicating thermal induction."),
            ("rbs_part", "Ribosome binding site (RBS)", "dna-rna-crispr", "sage_teal", "sbol_part", {"part": "rbs"}, None, ["RBS", "SBOL", "translation"], "Concentric semicircular ribosome binding dome seated on a DNA backbone."),
            ("bicistronic_rbs", "Bicistronic design (BCD) RBS", "dna-rna-crispr", "sage_teal", "sbol_part", {"part": "rbs", "reg": "split"}, None, ["BCD", "RBS", "translation-initiation"], "Ribosome binding dome with a split-coupling dashed axis and leader markers."),
            ("cds_chevron", "Coding sequence (CDS) chevron", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "cds"}, None, ["CDS", "SBOL", "open-reading-frame"], "Directional pointed coding sequence block with internal codon tick marks."),
            ("split_cds_intein", "Split-intein coding sequence", "dna-rna-crispr", "dusty_plum", "sbol_part", {"part": "cds", "reg": "split"}, None, ["intein", "split-protein", "CDS"], "Coding sequence bisected by a dashed splicing boundary with N/C-terminal tags."),
            ("fusion_cds_tag", "Affinity-tagged fusion CDS", "dna-rna-crispr", "muted_ochre", "sbol_part", {"part": "cds", "badge": "hex"}, None, ["fusion-protein", "tag", "CDS"], "Coding sequence chevron accompanied by a hexagonal epitope tag badge."),
            ("transcriptional_terminator", "Transcriptional terminator", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "terminator"}, None, ["terminator", "SBOL", "transcription"], "Bold T-shaped transcriptional stop block anchored to the DNA strand."),
            ("bidirectional_terminator", "Bidirectional terminator", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "terminator", "badge": "diamond"}, "arrow_lr", ["terminator", "bidirectional", "SBOL"], "Terminator T-block annotated with dual-direction stop cues."),
            ("genetic_insulator", "Genetic insulator element", "dna-rna-crispr", "lab_graphite", "sbol_part", {"part": "insulator"}, None, ["insulator", "SBOL", "boundary"], "Nested rectangular insulator shield isolating neighboring expression cassettes."),
            ("ribozyme_insulator", "Self-cleaving ribozyme insulator", "dna-rna-crispr", "dusty_plum", "sbol_part", {"part": "ribozyme"}, None, ["ribozyme", "RiboJ", "insulator"], "Triangular ribozyme cleavage stem topped by a catalytic loop on DNA."),
            ("operator_site", "Transcription factor operator site", "dna-rna-crispr", "muted_ochre", "sbol_part", {"part": "operator"}, None, ["operator", "DNA-binding", "SBOL"], "Operator box on DNA bound by a circular transcription factor domain."),
            ("synthetic_operon", "Polycistronic synthetic operon", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "operon"}, None, ["operon", "polycistronic", "SBOL"], "Single promoter driving three sequential CDS chevrons into a terminal stop."),
            ("replication_origin", "Plasmid origin of replication", "dna-rna-crispr", "sage_teal", "sbol_part", {"part": "origin"}, None, ["ori", "plasmid", "replication"], "Circular origin locus with curved initiation arrow on the backbone."),
            ("recombinase_memory_switch", "Recombinase DNA memory switch", "dna-rna-crispr", "dusty_plum", "sbol_part", {"part": "recombinase"}, None, ["recombinase", "memory", "DNA-inversion"], "Opposing site-specific recombinase triangles flanking an invertible cassette."),
            ("integrase_excision_cassette", "Integrase excision cassette", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "recombinase", "badge": "tri"}, "cycle_tr", ["integrase", "excision", "genetic-memory"], "Recombinase recognition triangles paired with a circular excision marker."),
            ("autoregulatory_feedback_part", "Autoregulatory feedback cassette", "dna-rna-crispr", "slate_blue", "sbol_part", {"part": "cds", "reg": "feedback"}, None, ["autoregulation", "feedback", "circuit"], "Coding sequence looping back onto its upstream control region."),
            ("toggle_switch", "Genetic toggle switch", "signaling-arrows", "slate_blue", "logic_circuit", {"mode": "toggle", "inducers": True}, None, ["toggle-switch", "bistable", "synthetic-biology"], "Two mutually repressing genes linked by opposing curved T-bar arcs."),
            ("bistable_latch", "Bistable epigenetic latch", "signaling-arrows", "dusty_plum", "logic_circuit", {"mode": "toggle", "inducers": False}, "ring_corner", ["bistable", "latch", "memory"], "Mutual-repression toggle pair without external inducer arrows."),
            ("repressilator_oscillator", "Three-gene repressilator", "signaling-arrows", "sage_teal", "logic_circuit", {"mode": "repressilator"}, None, ["repressilator", "oscillator", "synthetic-biology"], "Three transcription-factor nodes connected in a cyclic inhibitory ring."),
            ("and_logic_gate", "Genetic AND logic gate", "signaling-arrows", "slate_blue", "logic_circuit", {"mode": "and"}, None, ["AND-gate", "biocomputing", "logic"], "D-shaped AND gate with dual promoter inputs and single transcriptional output."),
            ("or_logic_gate", "Genetic OR logic gate", "signaling-arrows", "sage_teal", "logic_circuit", {"mode": "or"}, None, ["OR-gate", "biocomputing", "logic"], "Curved-shield OR gate combining two genetic input streams."),
            ("nand_logic_gate", "Genetic NAND logic gate", "signaling-arrows", "terracotta", "logic_circuit", {"mode": "nand"}, None, ["NAND-gate", "biocomputing", "logic"], "D-shaped gate with an output inversion bubble representing NAND logic."),
            ("nor_logic_gate", "Genetic NOR logic gate", "signaling-arrows", "dusty_plum", "logic_circuit", {"mode": "nor"}, None, ["NOR-gate", "biocomputing", "logic"], "Curved OR-body gate terminated with a circular inversion node."),
            ("xor_logic_gate", "Genetic XOR logic gate", "signaling-arrows", "muted_ochre", "logic_circuit", {"mode": "xor"}, None, ["XOR-gate", "biocomputing", "logic"], "Double-curved input arc XOR gate for exclusive genetic sensing."),
            ("xnor_logic_gate", "Genetic XNOR logic gate", "signaling-arrows", "lab_graphite", "logic_circuit", {"mode": "xnor"}, None, ["XNOR-gate", "biocomputing", "logic"], "Double-curved XOR gate with output inversion bubble."),
            ("not_inverter_gate", "Genetic NOT inverter gate", "signaling-arrows", "terracotta", "logic_circuit", {"mode": "not"}, None, ["NOT-gate", "inverter", "repressor"], "Triangular inverter gate with output bubble inverting a single input signal."),
            ("coherent_ffl", "Coherent feed-forward loop", "signaling-arrows", "sage_teal", "logic_circuit", {"mode": "ffl_coh"}, None, ["FFL", "network-motif", "feed-forward"], "Three-node triangle where both direct and indirect branches activate the output."),
            ("incoherent_ffl", "Incoherent feed-forward loop", "signaling-arrows", "terracotta", "logic_circuit", {"mode": "ffl_inc"}, None, ["IFFL", "pulse-generator", "network-motif"], "Three-node triangle combining direct activation with indirect repression."),
            ("transcriptional_cascade", "Linear transcriptional cascade", "signaling-arrows", "slate_blue", "logic_circuit", {"mode": "cascade"}, None, ["cascade", "signal-amplification", "circuit"], "Three sequential gene nodes linked left-to-right by activation arrows."),
            ("bandpass_filter_circuit", "Genetic band-pass filter", "signaling-arrows", "dusty_plum", "logic_circuit", {"mode": "bandpass"}, None, ["band-pass", "morphogen", "circuit"], "Three-node filter motif paired with a bell-shaped concentration response curve."),
            ("synthetic_oscillator_wave", "Synthetic gene oscillator waveform", "signaling-arrows", "sage_teal", "logic_circuit", {"mode": "wave", "wave": "sine"}, None, ["oscillator", "periodic", "dynamics"], "Framed sinusoidal expression trace depicting rhythmic gene oscillation."),
            ("pulse_generator_circuit", "Transient pulse generator", "signaling-arrows", "muted_ochre", "logic_circuit", {"mode": "wave", "wave": "pulse"}, None, ["pulse", "transient", "dynamics"], "Framed sharp single-peak response trace representing an IFFL pulse."),
            ("genetic_step_counter", "Genetic event step counter", "signaling-arrows", "slate_blue", "logic_circuit", {"mode": "wave", "wave": "step"}, None, ["counter", "state-machine", "circuit"], "Framed staircase step trace indicating sequential state transitions."),
            ("toehold_switch", "RNA toehold switch", "dna-rna-crispr", "dusty_plum", "rna_riboswitch", {"kind": "toehold"}, None, ["toehold-switch", "RNA", "riboregulator"], "Sequestered RNA hairpin stem-loop paired with a linear trigger strand at the toehold."),
            ("riboregulator_trans", "Trans-acting RNA riboregulator", "dna-rna-crispr", "sage_teal", "rna_riboswitch", {"kind": "toehold"}, "arrow_lr", ["riboregulator", "sRNA", "translation"], "Hairpin RNA sensor annotated with a trans-activation directional cue."),
            ("ligand_riboswitch", "Metabolite-sensing riboswitch", "dna-rna-crispr", "muted_ochre", "rna_riboswitch", {"kind": "riboswitch"}, None, ["riboswitch", "aptamer", "RNA"], "RNA aptamer binding pocket linked to a downstream expression-platform hairpin."),
            ("aptazyme_switch", "Allosteric RNA aptazyme", "dna-rna-crispr", "terracotta", "rna_riboswitch", {"kind": "riboswitch"}, "bolt_tr", ["aptazyme", "ribozyme", "RNA-switch"], "Ligand-binding RNA aptamer coupled to a self-cleaving catalytic switch."),
            ("cell_free_txtl", "Cell-free TX-TL reaction", "labware-assays", "slate_blue", "rna_riboswitch", {"kind": "txtl"}, None, ["TX-TL", "cell-free", "protein-synthesis"], "Reaction vessel containing circular template plasmid, ribosome, and nascent protein."),
            ("paper_based_biosensor", "Freeze-dried cell-free biosensor", "labware-assays", "muted_ochre", "rna_riboswitch", {"kind": "txtl"}, "hex_corner", ["cell-free", "diagnostic", "biosensor"], "Cell-free TX-TL reaction annotated with a colorimetric readout badge."),
            ("synthetic_minimal_cell", "Synthetic minimal cell", "cells-immune", "sage_teal", "rna_riboswitch", {"kind": "minimal_cell"}, None, ["minimal-cell", "synthetic-cell", "bottom-up"], "Bilayer liposome vesicle enclosing a reduced circular genome, pores, and ribosomes."),
            ("artificial_protocell", "Liposome artificial protocell", "cells-immune", "dusty_plum", "rna_riboswitch", {"kind": "minimal_cell"}, "dots_3", ["protocell", "vesicle", "synthetic-biology"], "Vesicular protocell with transmembrane channels and encapsulated catalytic cargo."),
            ("crispri_repressor_part", "CRISPRi transcriptional repressor", "dna-rna-crispr", "terracotta", "sbol_part", {"part": "operator", "reg": "rep"}, "shield_tr", ["CRISPRi", "dCas9", "repression"], "Operator locus occluded by a nuclease-dead repression complex."),
            ("crispra_activator_part", "CRISPRa transcriptional activator", "dna-rna-crispr", "sage_teal", "sbol_part", {"part": "operator", "reg": "act"}, "plus", ["CRISPRa", "dCas9", "activation"], "Operator locus recruited by a programmable activation domain."),
        ],
    ),
    # =========================================================================
    # Batch 108: Biomanufacturing Upstream Processing (50)
    # =========================================================================
    (
        "eb108_biomanufacturing_upstream",
        "Biomanufacturing Upstream Processing",
        [
            ("stirred_tank_bioreactor", "Stirred-tank bioreactor (STR)", "labware-assays", "slate_blue", "bioreactor_vessel", {"kind": "stirred"}, None, ["bioreactor", "STR", "upstream"], "Cylindrical bioreactor tank with motor headplate, dual impellers, and sparger."),
            ("single_use_stirred_reactor", "Single-use stirred bioreactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "stirred", "probe": True}, None, ["SUB", "single-use", "bioreactor"], "Stirred-tank vessel equipped with an angled side sensor probe."),
            ("jacketed_fermenter", "Jacketed microbial fermenter", "labware-assays", "lab_graphite", "bioreactor_vessel", {"kind": "jacket"}, None, ["fermenter", "thermal-jacket", "bioreactor"], "Bioreactor wrapped in an external thermal-control jacket with inlet/outlet ports."),
            ("perfusion_bioreactor", "Continuous perfusion bioreactor", "labware-assays", "slate_blue", "bioreactor_vessel", {"kind": "perfusion"}, None, ["perfusion", "ATF", "continuous-bioprocessing"], "Stirred bioreactor fitted with a side cell-retention recirculation loop."),
            ("fed_batch_bioreactor", "Fed-batch nutrient feed bioreactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "fedbatch"}, None, ["fed-batch", "nutrient-feed", "upstream"], "Stirred bioreactor receiving metered liquid feed from an overhead bottle."),
            ("bubble_column_sparger", "Sparger bubble column reactor", "labware-assays", "slate_blue", "bioreactor_vessel", {"kind": "column"}, None, ["bubble-column", "sparger", "aeration"], "Tall slender column with internal draft tube and rising aeration bubbles."),
            ("airlift_bioreactor", "Internal-loop airlift bioreactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "column", "probe": True}, "cycle_tr", ["airlift", "bioreactor", "gas-lift"], "Bubble column with gas-driven circulation loop and side sensor."),
            ("photobioreactor_tubular", "Tubular photobioreactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "photobioreactor"}, None, ["photobioreactor", "microalgae", "illumination"], "Illuminated reactor bank with parallel culture tubes flanked by light bars."),
            ("microbial_high_density_fermenter", "High-cell-density fermenter", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "stirred", "liq_y": 42}, "arrow_up", ["fermentation", "high-density", "E-coli"], "High-fill stirred fermenter indicating elevated biomass production."),
            ("benchtop_bioreactor", "Benchtop process development reactor", "labware-assays", "lab_graphite", "bioreactor_vessel", {"kind": "stirred", "liq_y": 56}, "sq_corner", ["benchtop", "PD", "bioreactor"], "Compact glass-vessel benchtop bioreactor for upstream optimization."),
            ("wave_bag_bioreactor", "Wave-bag single-use bioreactor", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "wave"}, None, ["wave-bag", "rocking-bioreactor", "single-use"], "Inflated pillow culture bag resting on a tilted rocking platform."),
            ("wave_perfusion_bag", "Perfusion wave bioreactor bag", "labware-assays", "sage_teal", "wave_hollow_reactor", {"kind": "wave"}, "cycle_tr", ["wave-bag", "perfusion", "cell-expansion"], "Rocking wave bag annotated with continuous medium exchange cue."),
            ("hollow_fiber_bioreactor", "Hollow-fiber bioreactor cartridge", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "hollow_fiber"}, None, ["hollow-fiber", "cartridge", "perfusion"], "Horizontal cartridge housing parallel semipermeable capillary fibers."),
            ("packed_bed_bioreactor", "Fixed-bed adherent bioreactor", "labware-assays", "muted_ochre", "wave_hollow_reactor", {"kind": "hollow_fiber"}, "dots_3", ["fixed-bed", "adherent", "viral-vector"], "Cartridge reactor containing packed carrier matrices for adherent cells."),
            ("microcarrier_culture", "Microcarrier bead suspension culture", "cells-immune", "sage_teal", "wave_hollow_reactor", {"kind": "microcarrier"}, None, ["microcarrier", "adherent-cells", "bioprocess"], "Suspended spherical microcarrier beads coated with adherent mammalian cells."),
            ("macroporous_microcarrier", "Macroporous microcarrier scaffold", "cells-immune", "dusty_plum", "wave_hollow_reactor", {"kind": "microcarrier"}, "ring_corner", ["microcarrier", "porous", "cell-culture"], "Porous microcarrier spheres supporting high-surface-area expansion."),
            ("seed_train_expansion", "Seed train scale-up expansion", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "seed_train"}, None, ["seed-train", "scale-up", "inoculum"], "Three-step progression from shake flask to benchtop vessel to production tank."),
            ("n_minus_one_perfusion", "N-1 high-density seed train", "labware-assays", "sage_teal", "wave_hollow_reactor", {"kind": "seed_train"}, "arrow_up", ["N-1", "seed-train", "intensification"], "Intensified seed train progression delivering high-titer inoculum."),
            ("cell_factory_multitray", "Multi-tray adherent cell factory", "labware-assays", "lab_graphite", "wave_hollow_reactor", {"kind": "cell_factory"}, None, ["cell-factory", "multi-tray", "adherent"], "Stacked planar culture trays with twin top filling/venting ports."),
            ("viral_vector_triple_transfection", "Viral vector triple transfection", "dna-rna-crispr", "dusty_plum", "wave_hollow_reactor", {"kind": "ivt"}, None, ["AAV", "lentivirus", "triple-transfection"], "Reactor vessel receiving three distinct helper, packaging, and transfer plasmids."),
            ("mrna_ivt_reactor", "mRNA in vitro transcription reactor", "dna-rna-crispr", "slate_blue", "wave_hollow_reactor", {"kind": "ivt"}, "wave_top", ["mRNA", "IVT", "biomanufacturing"], "Enzymatic IVT vessel synthesizing capped mRNA strands from DNA templates."),
            ("lnp_microfluidic_mixer", "Lipid nanoparticle (LNP) mixer", "labware-assays", "terracotta", "wave_hollow_reactor", {"kind": "ivt"}, "hex_corner", ["LNP", "formulation", "mRNA"], "Mixing chamber combining nucleic acid payload with ionizable lipid phase."),
            ("dissolved_oxygen_probe", "Dissolved oxygen (DO) probe", "labware-assays", "slate_blue", "probe_pump_sensor", {"kind": "probe"}, None, ["DO-probe", "PAT", "sensor"], "Stainless insertion probe with optical/polarographic sensing tip and waves."),
            ("ph_electrode_probe", "In-line pH electrode probe", "labware-assays", "muted_ochre", "probe_pump_sensor", {"kind": "probe"}, "plus", ["pH-probe", "PAT", "bioreactor"], "Process pH glass electrode probe for closed-loop acid/base control."),
            ("capacitance_biomass_probe", "Dielectric capacitance biomass probe", "labware-assays", "sage_teal", "probe_pump_sensor", {"kind": "probe"}, "wave_top", ["capacitance", "viable-cell-density", "PAT"], "Radio-frequency impedance probe measuring viable cell volume online."),
            ("raman_pat_probe", "In-line Raman spectroscopy probe", "labware-assays", "dusty_plum", "probe_pump_sensor", {"kind": "probe"}, "star_tr", ["Raman", "PAT", "metabolites"], "Optical immersion probe for real-time glucose and lactate monitoring."),
            ("peristaltic_feed_pump", "Peristaltic nutrient feed pump", "labware-assays", "lab_graphite", "probe_pump_sensor", {"kind": "pump"}, None, ["peristaltic-pump", "fluidics", "feed"], "Tri-roller peristaltic pump head compressing flexible silicone tubing."),
            ("recirculation_pump_head", "Continuous perfusion recirculation pump", "labware-assays", "slate_blue", "probe_pump_sensor", {"kind": "pump"}, "cycle_tr", ["recirculation", "pump", "perfusion"], "Low-shear rotary pump driving continuous bioreactor-to-filter flow."),
            ("aseptic_tube_welder", "Aseptic sterile tube connector", "labware-assays", "sage_teal", "probe_pump_sensor", {"kind": "connector"}, None, ["aseptic-connector", "sterile-weld", "single-use"], "Two-piece sterile fluid connector joined across a sealed barrier line."),
            ("sterile_sampling_manifold", "Aseptic bioreactor sampling port", "labware-assays", "lab_graphite", "probe_pump_sensor", {"kind": "connector"}, "arrow_dn", ["sampling", "aseptic", "bioprocess"], "Closed-system fluid manifold for contamination-free broth sampling."),
            ("heat_exchanger_coil", "Bioprocess heat exchanger", "labware-assays", "terracotta", "probe_pump_sensor", {"kind": "heat"}, None, ["heat-exchanger", "temperature", "SIP"], "Serpentine thermal transfer coil with directional coolant arrows."),
            ("gas_mass_flow_controller", "Gas sparging mass-flow manifold", "labware-assays", "slate_blue", "probe_pump_sensor", {"kind": "heat"}, "arrow_lr", ["MFC", "sparging", "O2-CO2"], "Regulated gas manifold delivering blended oxygen, air, and CO2."),
            ("cho_suspension_bioreactor", "CHO mammalian suspension reactor", "labware-assays", "dusty_plum", "bioreactor_vessel", {"kind": "stirred"}, "dots_3", ["CHO", "mAb", "mammalian-culture"], "Low-shear marine-impeller bioreactor for monoclonal antibody expression."),
            ("yeast_fermentation_tank", "Yeast precision fermentation tank", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "stirred"}, "ring_corner", ["yeast", "precision-fermentation", "upstream"], "Aerated stainless tank configured for Pichia or Saccharomyces fermentation."),
            ("insect_baculovirus_reactor", "Baculovirus-insect cell reactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "stirred", "probe": True}, "hex_corner", ["Sf9", "baculovirus", "VLP"], "Suspension bioreactor for recombinant protein or VLP production in insect cells."),
            ("cell_therapy_expansion_bag", "Autologous cell therapy bag", "clinical-medical", "terracotta", "wave_hollow_reactor", {"kind": "wave"}, "shield_tr", ["CAR-T", "cell-therapy", "closed-system"], "Closed single-use expansion bag for therapeutic T-cell manufacturing."),
            ("msc_microcarrier_reactor", "Mesenchymal stem cell carrier culture", "cells-immune", "slate_blue", "wave_hollow_reactor", {"kind": "microcarrier"}, "plus", ["MSC", "stem-cell", "microcarrier"], "Microcarrier suspension expanding adherent mesenchymal stromal cells."),
            ("continuous_chemostat", "Continuous chemostat reactor", "labware-assays", "sage_teal", "bioreactor_vessel", {"kind": "fedbatch"}, "cycle_tr", ["chemostat", "steady-state", "continuous"], "Continuous-feed vessel maintaining constant dilution rate and growth state."),
            ("turbidostat_bioreactor", "Optical turbidostat bioreactor", "labware-assays", "dusty_plum", "bioreactor_vessel", {"kind": "fedbatch", "probe": True}, "star_tr", ["turbidostat", "optical-density", "continuous"], "Feedback-controlled vessel diluting culture based on optical turbidity."),
            ("anaerobic_fermenter", "Anaerobic gas-fermentation reactor", "labware-assays", "lab_graphite", "bioreactor_vessel", {"kind": "column"}, "minus", ["anaerobic", "syngas", "biomanufacturing"], "Oxygen-free column fermenter converting C1 gases into biochemicals."),
            ("cell_bank_cryovial_train", "Master cell bank (MCB) thaw train", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "seed_train"}, "dia_corner", ["MCB", "WCB", "inoculation"], "Cryopreserved bank expanding through graded seed-train volumes."),
            ("media_prep_mixing_tank", "Single-use media mixing tote", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "stirred", "liq_y": 46}, "bar_bottom", ["media-prep", "buffer", "upstream"], "Bottom-agitated mixing vessel preparing sterile chemically defined media."),
            ("antifoam_dosing_unit", "Automated antifoam dosing pump", "labware-assays", "terracotta", "probe_pump_sensor", {"kind": "pump"}, "dots_2", ["antifoam", "foam-control", "fermentation"], "Peristaltic dosing head triggered by headspace foam sensor."),
            ("exhaust_condenser_filter", "Off-gas condenser & vent filter", "labware-assays", "lab_graphite", "probe_pump_sensor", {"kind": "connector"}, "arrow_up", ["off-gas", "vent-filter", "sterile-barrier"], "Hydrophobic sterile vent barrier preventing exhaust aerosol escape."),
            ("primary_harvest_centrifuge", "Disk-stack harvest clarifier", "labware-assays", "slate_blue", "bioreactor_vessel", {"kind": "jacket"}, "arrow_dn", ["harvest", "centrifugation", "clarification"], "Continuous harvest vessel separating cell biomass from clarified supernatant."),
            ("acoustic_wave_separator", "Acoustic wave cell retention unit", "labware-assays", "dusty_plum", "wave_hollow_reactor", {"kind": "hollow_fiber"}, "wave_top", ["acoustic-perfusion", "cell-retention", "upstream"], "Ultrasonic standing-wave cartridge retaining cells without fouling."),
            ("enzymatic_biocatalysis_tank", "Immobilized-enzyme biocatalysis tank", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "stirred"}, "hex_bl", ["biocatalysis", "enzyme", "biomanufacturing"], "Stirred reactor catalyzing stereoselective synthesis with immobilized enzymes."),
            ("solid_state_fermenter", "Solid-state fermentation tray unit", "labware-assays", "terracotta", "wave_hollow_reactor", {"kind": "cell_factory"}, "dots_3", ["solid-state", "fermentation", "trays"], "Multi-tray aerated chamber for fungal or microbial solid-state growth."),
            ("plasmid_dna_fermenter", "High-copy plasmid DNA fermenter", "dna-rna-crispr", "slate_blue", "bioreactor_vessel", {"kind": "fedbatch"}, "ring_bl", ["pDNA", "fermentation", "gene-therapy"], "Fed-batch microbial vessel optimized for supercoiled plasmid DNA yield."),
            ("exosome_hollow_fiber", "Extracellular vesicle production cartridge", "cells-immune", "sage_teal", "wave_hollow_reactor", {"kind": "hollow_fiber"}, "ring_corner", ["exosome", "EV", "hollow-fiber"], "High-density hollow-fiber cartridge harvesting secreted extracellular vesicles."),
        ],
    ),
    # =========================================================================
    # Batch 109: Biomanufacturing Downstream & Fill-Finish (50)
    # =========================================================================
    (
        "eb109_biomanufacturing_downstream",
        "Biomanufacturing Downstream & Fill-Finish",
        [
            ("depth_filtration", "Depth filtration clarification", "labware-assays", "slate_blue", "chromatography_column", {"kind": "depth_filter"}, None, ["depth-filter", "clarification", "downstream"], "Stacked fibrous depth-filter pads trapping cell debris and colloids."),
            ("tangential_flow_filtration", "Tangential flow filtration (TFF)", "labware-assays", "sage_teal", "chromatography_column", {"kind": "tff"}, None, ["TFF", "cross-flow", "ultrafiltration"], "Cross-flow membrane cassette separating horizontal retentate from vertical permeate."),
            ("uf_df_skid", "Ultrafiltration / diafiltration (UF/DF)", "labware-assays", "slate_blue", "chromatography_column", {"kind": "tff"}, "cycle_tr", ["UF-DF", "buffer-exchange", "concentration"], "TFF cassette configured for closed-loop concentration and buffer exchange."),
            ("protein_a_affinity_column", "Protein A affinity chromatography", "labware-assays", "dusty_plum", "chromatography_column", {"kind": "affinity"}, None, ["Protein-A", "affinity", "mAb-capture"], "Packed column of porous resin beads functionalized with Y-shaped capture ligands."),
            ("ion_exchange_column", "Ion-exchange chromatography (IEX)", "labware-assays", "terracotta", "chromatography_column", {"kind": "iex"}, None, ["IEX", "AEX", "CEX", "polishing"], "Chromatography column resolving charged biomolecule bands across a resin bed."),
            ("anion_exchange_column", "Anion-exchange (AEX) polishing column", "labware-assays", "slate_blue", "chromatography_column", {"kind": "iex"}, "plus", ["AEX", "host-cell-DNA", "polishing"], "Positively charged resin column removing acidic impurities and viral particles."),
            ("cation_exchange_column", "Cation-exchange (CEX) capture column", "labware-assays", "muted_ochre", "chromatography_column", {"kind": "iex"}, "minus", ["CEX", "charge-variants", "chromatography"], "Negatively charged resin column resolving basic antibody charge variants."),
            ("hic_column", "Hydrophobic interaction chromatography (HIC)", "labware-assays", "sage_teal", "chromatography_column", {"kind": "hic"}, None, ["HIC", "hydrophobic", "polishing"], "Column separating proteins by surface hydrophobicity under salt gradient."),
            ("sec_column", "Size-exclusion chromatography (SEC)", "labware-assays", "slate_blue", "chromatography_column", {"kind": "sec"}, None, ["SEC", "gel-filtration", "aggregates"], "Packed column resolving large aggregates from smaller monomeric fractions."),
            ("multimodal_column", "Multimodal mixed-mode chromatography", "labware-assays", "dusty_plum", "chromatography_column", {"kind": "multimodal"}, "hex_corner", ["multimodal", "mixed-mode", "downstream"], "Column combining electrostatic and hydrophobic ligand interactions."),
            ("chrom_uv_elution_trace", "Chromatography UV elution chromatogram", "labware-assays", "slate_blue", "chromatography_column", {"kind": "skid"}, None, ["chromatogram", "UV280", "elution-gradient"], "Dual-peak UV absorbance elution profile crossed by a linear salt gradient."),
            ("continuous_smb_chromatography", "Multi-column continuous chromatography", "labware-assays", "sage_teal", "chromatography_column", {"kind": "skid"}, "cycle_tr", ["SMB", "continuous-capture", "downstream"], "Simulated moving-bed chromatogram representing continuous cyclic elution."),
            ("viral_inactivation_tank", "Low-pH viral inactivation tank", "labware-assays", "terracotta", "bioreactor_vessel", {"kind": "inactivation"}, "shield_tr", ["viral-inactivation", "low-pH", "viral-clearance"], "Agitated hold tank performing validated low-pH viral inactivation."),
            ("solvent_detergent_inactivation", "Solvent-detergent viral inactivation", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "inactivation"}, "dots_3", ["solvent-detergent", "viral-clearance", "downstream"], "Mixing vessel disrupting enveloped viral membranes via detergent hold."),
            ("nanofiltration_virus_filter", "Parvovirus-retentive nanofilter", "labware-assays", "dusty_plum", "chromatography_column", {"kind": "depth_filter"}, "shield_tr", ["nanofiltration", "virus-filtration", "clearance"], "Multi-layer size-exclusion virus-retentive filtration housing."),
            ("sterile_022um_filter", "Sterilizing-grade 0.22 um filter", "labware-assays", "sage_teal", "chromatography_column", {"kind": "depth_filter"}, "star_tr", ["sterile-filtration", "bioburden", "downstream"], "Final sterilizing membrane filter housing prior to bulk drug substance fill."),
            ("membrane_adsorber_capsule", "Anion-exchange membrane adsorber", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "hollow_fiber"}, "plus", ["membrane-adsorber", "flow-through", "polishing"], "High-flow convective membrane capsule for trace impurity polishing."),
            ("monolith_chromatography", "Convective monolith column", "labware-assays", "dusty_plum", "chromatography_column", {"kind": "affinity"}, "arrow_dn", ["monolith", "viral-vector", "pDNA"], "Single-piece macroporous monolith column for large viral vectors and pDNA."),
            ("aav_full_empty_separation", "AAV full-empty capsid separation", "dna-rna-crispr", "dusty_plum", "chromatography_column", {"kind": "iex"}, "dia_corner", ["AAV", "full-empty", "AEX"], "High-resolution anion-exchange column enriching genome-filled viral capsids."),
            ("mrna_oligo_dt_affinity", "Oligo-dT mRNA affinity capture", "dna-rna-crispr", "slate_blue", "chromatography_column", {"kind": "affinity"}, "wave_top", ["oligo-dT", "mRNA-purification", "polyA"], "Affinity resin column capturing polyadenylated mRNA transcripts."),
            ("lyophilizer_freeze_dryer", "Lyophilizer freeze-dryer chamber", "labware-assays", "slate_blue", "fill_finish_lyo", {"kind": "lyo"}, None, ["lyophilizer", "freeze-drying", "drug-product"], "Vacuum freeze-drying chamber with temperature-controlled shelves holding vials."),
            ("lyophilized_cake_vial", "Lyophilized drug product cake vial", "clinical-medical", "sage_teal", "fill_finish_lyo", {"kind": "vial_cap"}, "bar_bottom", ["lyophilization", "cake", "vial"], "Stoppered glass vial containing a uniform porous lyophilized cake."),
            ("aseptic_fill_finish_isolator", "Aseptic fill-finish isolator", "clinical-medical", "slate_blue", "fill_finish_lyo", {"kind": "isolator"}, None, ["isolator", "aseptic", "fill-finish"], "Closed barrier isolator cabinet with twin glove ports and overhead HEPA unit."),
            ("rabs_filling_line", "Restricted-access barrier system (RABS)", "clinical-medical", "lab_graphite", "fill_finish_lyo", {"kind": "isolator"}, "arrow_lr", ["RABS", "fill-finish", "aseptic"], "Gloved barrier enclosure protecting high-speed sterile filling needles."),
            ("sterile_vial_capping", "Sterile vial filling and crimping", "clinical-medical", "sage_teal", "fill_finish_lyo", {"kind": "vial_cap"}, None, ["vial-capping", "crimping", "fill-finish"], "Glass drug vial receiving an aluminum crimp seal beneath a filling axis."),
            ("prefilled_syringe_assembly", "Aseptic pre-filled syringe fill", "clinical-medical", "terracotta", "fill_finish_lyo", {"kind": "vial_cap"}, "arrow_dn", ["PFS", "syringe", "fill-finish"], "Sterile container closure with downward metered fill indicator."),
            ("gmp_cleanroom_airlock", "GMP cleanroom cascading airlock", "clinical-medical", "slate_blue", "fill_finish_lyo", {"kind": "cleanroom"}, None, ["GMP", "cleanroom", "HEPA", "airlock"], "Three-zone cleanroom airlock with overhead HEPA laminar airflow arrows."),
            ("iso5_laminar_hood", "ISO 5 unidirectional laminar flow zone", "clinical-medical", "sage_teal", "fill_finish_lyo", {"kind": "cleanroom"}, "star_tr", ["ISO-5", "laminar-flow", "aseptic"], "Grade A laminar-airflow zone maintaining sterile particulate control."),
            ("buffer_inline_dilution", "In-line buffer conditioning skid", "labware-assays", "muted_ochre", "probe_pump_sensor", {"kind": "heat"}, "plus", ["inline-dilution", "buffer-prep", "downstream"], "Automated mixing manifold diluting concentrated buffer stocks on demand."),
            ("conductivity_uv_monitor", "In-line UV and conductivity sensor", "labware-assays", "slate_blue", "probe_pump_sensor", {"kind": "probe"}, "dia_corner", ["UV-sensor", "conductivity", "chromatography"], "Flow-cell probe tracking protein elution and ionic strength in real time."),
            ("single_use_tff_manifold", "Single-use TFF fluid manifold", "labware-assays", "sage_teal", "probe_pump_sensor", {"kind": "connector"}, "cycle_tr", ["single-use", "TFF", "manifold"], "Pre-sterilized closed tubing assembly for tangential flow filtration."),
            ("sip_autoclave_sterilizer", "Steam-in-place (SIP) sterilization", "labware-assays", "terracotta", "fill_finish_lyo", {"kind": "lyo"}, "bolt_tr", ["SIP", "sterilization", "GMP"], "Pressurized thermal chamber performing validated steam-in-place cycles."),
            ("cip_cleaning_skid", "Clean-in-place (CIP) recirculation skid", "labware-assays", "sage_teal", "probe_pump_sensor", {"kind": "pump"}, "arrow_lr", ["CIP", "sanitization", "biomanufacturing"], "High-flow recirculation pump flushing caustic and WFI rinse cycles."),
            ("bulk_drug_substance_bag", "Cryogenic bulk drug substance bag", "labware-assays", "slate_blue", "wave_hollow_reactor", {"kind": "wave"}, "bar_bottom", ["BDS", "freeze-thaw", "bioprocess"], "Single-use bioprocess bag configured for controlled bulk freezing."),
            ("blast_freezer_chamber", "Controlled-rate bulk freeze chamber", "labware-assays", "lab_graphite", "fill_finish_lyo", {"kind": "lyo"}, "minus", ["cryopreservation", "freeze-thaw", "BDS"], "Shelved thermal chamber freezing drug substance bags uniformly."),
            ("automated_visual_inspection", "Automated vial visual inspection", "clinical-medical", "dusty_plum", "fill_finish_lyo", {"kind": "vial_cap"}, "star_tr", ["visual-inspection", "particulates", "QC"], "Optical inspection station screening filled vials for defects or particulates."),
            ("endotoxin_removal_column", "Endotoxin removal polishing column", "labware-assays", "terracotta", "chromatography_column", {"kind": "hic"}, "shield_tr", ["endotoxin", "LPS-removal", "polishing"], "Affinity/hydrophobic polishing column clearing bacterial lipopolysaccharide."),
            ("his_tag_imac_column", "IMAC His-tag affinity column", "labware-assays", "muted_ochre", "chromatography_column", {"kind": "affinity"}, "hex_corner", ["IMAC", "His-tag", "nickel-resin"], "Immobilized metal-chelate resin capturing polyhistidine-tagged proteins."),
            ("bioburden_filter_integrity", "Filter integrity bubble-point tester", "labware-assays", "lab_graphite", "chromatography_column", {"kind": "tff"}, "star_tr", ["integrity-test", "bubble-point", "GMP"], "Automated pressure-decay check verifying sterilizing membrane integrity."),
            ("precipitation_flocculation_tank", "Acid/polymer flocculation tank", "labware-assays", "muted_ochre", "bioreactor_vessel", {"kind": "inactivation"}, "arrow_dn", ["flocculation", "precipitation", "harvest"], "Mixing tank aggregating host-cell proteins and DNA for easy clarification."),
            ("homogenizer_cell_lysis", "High-pressure cell lysis homogenizer", "labware-assays", "terracotta", "probe_pump_sensor", {"kind": "heat"}, "bolt_tr", ["homogenizer", "cell-lysis", "intracellular"], "High-shear valve system disrupting microbial cells to release product."),
            ("inclusion_body_refolding", "Inclusion body refolding vessel", "proteins-molecules", "dusty_plum", "bioreactor_vessel", {"kind": "fedbatch"}, "cycle_tr", ["refolding", "inclusion-body", "downstream"], "Dilution vessel guiding denatured recombinant proteins into native folds."),
            ("adc_conjugation_reactor", "Antibody-drug conjugate (ADC) reactor", "clinical-medical", "terracotta", "bioreactor_vessel", {"kind": "stirred"}, "hex_corner", ["ADC", "bioconjugation", "linker-payload"], "Contained reactor coupling cytotoxic linker-payloads onto antibodies."),
            ("pegylation_reaction_vessel", "Site-specific PEGylation vessel", "proteins-molecules", "sage_teal", "bioreactor_vessel", {"kind": "stirred"}, "wave_top", ["PEGylation", "half-life", "bioconjugation"], "Stirred vessel conjugating polyethylene glycol chains to biologics."),
            ("continuous_tff_sptff", "Single-pass TFF (SPTFF) concentrator", "labware-assays", "slate_blue", "chromatography_column", {"kind": "tff"}, "arrow_lr", ["SPTFF", "continuous-downstream", "concentration"], "Multi-stage single-pass membrane cassette concentrating product in one pass."),
            ("wfi_water_loop", "Water for Injection (WFI) distribution loop", "labware-assays", "slate_blue", "probe_pump_sensor", {"kind": "heat"}, "cycle_tr", ["WFI", "clean-utilities", "GMP"], "Continuously circulating hot WFI sanitization loop."),
            ("pass_through_material_airlock", "GMP material pass-through airlock", "clinical-medical", "lab_graphite", "fill_finish_lyo", {"kind": "cleanroom"}, "arrow_lr", ["MAL", "pass-through", "cleanroom"], "Interlocked transfer chamber moving sterilized supplies into Grade B/A."),
            ("cold_chain_stability_chamber", "GMP stability & cold-chain chamber", "clinical-medical", "slate_blue", "fill_finish_lyo", {"kind": "lyo"}, "ring_corner", ["stability", "cold-chain", "storage"], "Temperature-mapped chamber storing packaged biologic lots."),
            ("release_qc_chromatogram", "Batch release SEC-HPLC assay", "labware-assays", "sage_teal", "chromatography_column", {"kind": "skid"}, "star_tr", ["QC", "release-testing", "purity"], "Analytical chromatogram confirming monomer purity for GMP lot release."),
            ("container_closure_integrity", "Container closure integrity (CCI) test", "clinical-medical", "dusty_plum", "fill_finish_lyo", {"kind": "vial_cap"}, "shield_tr", ["CCIT", "hermetic-seal", "fill-finish"], "Sealed drug vial verified for zero microbial or gas ingress."),
        ],
    ),
    # =========================================================================
    # Batch 110: Plant Cell Anatomy, Organelles & Physiology (50)
    # =========================================================================
    (
        "eb110_plant_cell_anatomy",
        "Plant Cell Anatomy & Photosynthesis",
        [
            ("plant_cell_wall", "Plant cell with cellulose wall", "organelles", "sage_teal", "plant_cell_organelle", {"kind": "plant_cell"}, None, ["plant-cell", "cell-wall", "vacuole"], "Hexagonal thick-walled plant cell enclosing central vacuole, nucleus, and chloroplasts."),
            ("plasmodesmata_channels", "Plasmodesmata intercellular channels", "receptors-membranes", "sage_teal", "plant_cell_organelle", {"kind": "plasmodesmata"}, None, ["plasmodesmata", "symplast", "cell-wall"], "Adjacent plant cell walls bridged by cytoplasmic desmotubule channels."),
            ("chloroplast_thylakoid_grana", "Chloroplast with thylakoid grana", "organelles", "sage_teal", "plant_cell_organelle", {"kind": "chloroplast"}, None, ["chloroplast", "thylakoid", "grana"], "Double-membrane chloroplast housing three stacked thylakoid grana linked by lamellae."),
            ("etioplast_prolamellar", "Dark-grown etioplast", "organelles", "muted_ochre", "plant_cell_organelle", {"kind": "chloroplast"}, "dia_corner", ["etioplast", "plastid", "plant-cell"], "Plastid transitioning before light-induced chlorophyll biogenesis."),
            ("chromoplast_pigment", "Carotenoid-rich chromoplast", "organelles", "terracotta", "plant_cell_organelle", {"kind": "chloroplast"}, "dots_3", ["chromoplast", "carotenoid", "ripening"], "Pigment-storing plastid responsible for fruit and floral coloration."),
            ("amyloplast_starch", "Starch-storing amyloplast", "organelles", "muted_ochre", "plant_cell_organelle", {"kind": "plant_cell"}, "dots_2", ["amyloplast", "starch", "gravitropism"], "Plant cell enriched with dense starch granules for energy storage and statoliths."),
            ("central_vacuole_turgor", "Central vacuole & turgor pressure", "organelles", "slate_blue", "plant_cell_organelle", {"kind": "plant_cell"}, "arrow_up", ["vacuole", "tonoplast", "turgor"], "Plant cell with expanded central vacuole maintaining osmotic turgor."),
            ("plasmolyzed_plant_cell", "Plasmolyzed plant cell", "organelles", "terracotta", "plant_cell_organelle", {"kind": "plant_cell"}, "minus", ["plasmolysis", "osmotic-stress", "plant-cell"], "Hypertonic plant cell showing retracted protoplast inside the rigid wall."),
            ("stomata_open_guard_cells", "Open stomata guard cells", "organelles", "sage_teal", "plant_cell_organelle", {"kind": "stomata", "open": True}, None, ["stomata", "guard-cells", "gas-exchange"], "Turgid kidney-shaped guard cell pair framing an open stomatal pore."),
            ("stomata_closed_guard_cells", "Closed stomata guard cells", "organelles", "muted_ochre", "plant_cell_organelle", {"kind": "stomata", "open": False}, None, ["stomata", "ABA", "drought-response"], "Flaccid guard cell pair tightly sealing the stomatal aperture."),
            ("stomatal_co2_influx", "Stomatal CO2 uptake & transpiration", "signaling-arrows", "slate_blue", "plant_cell_organelle", {"kind": "stomata", "open": True}, "arrow_lr", ["transpiration", "CO2", "stomata"], "Open guard cells annotated with gas-exchange flux direction."),
            ("photosystem_z_scheme", "Photosystem II & I Z-scheme", "proteins-molecules", "sage_teal", "photosynthesis_pathway", {"kind": "z_scheme"}, None, ["PSII", "PSI", "Z-scheme", "photosynthesis"], "Thylakoid complexes PSII, Cyt b6f, and PSI linked by a Z-shaped electron path."),
            ("cyclic_electron_flow", "Cyclic electron flow around PSI", "proteins-molecules", "slate_blue", "photosynthesis_pathway", {"kind": "z_scheme"}, "cycle_tr", ["PSI", "cyclic-electron-flow", "ATP"], "Photosynthetic electron chain cycling electrons back through Cyt b6f."),
            ("water_splitting_oec", "Oxygen-evolving complex (PSII)", "proteins-molecules", "sage_teal", "photosynthesis_pathway", {"kind": "z_scheme"}, "dots_2", ["OEC", "water-splitting", "PSII"], "Light-driven water oxidation complex releasing molecular oxygen and protons."),
            ("calvin_benson_cycle", "Calvin-Benson carbon fixation cycle", "proteins-molecules", "sage_teal", "photosynthesis_pathway", {"kind": "calvin"}, None, ["Calvin-cycle", "carbon-fixation", "Rubisco"], "Three-stage circular pathway fixing CO2 into triose phosphate sugars."),
            ("rubisco_carboxylation", "Rubisco CO2 fixation node", "proteins-molecules", "muted_ochre", "photosynthesis_pathway", {"kind": "calvin"}, "plus", ["Rubisco", "carboxylation", "RuBP"], "Carbon fixation cycle emphasizing carboxylation input at the top node."),
            ("photorespiration_shuttle", "Photorespiration organelle shuttle", "proteins-molecules", "terracotta", "photosynthesis_pathway", {"kind": "c4"}, "bolt_tr", ["photorespiration", "glycolate", "peroxisome"], "Two-compartment metabolic shuttle salvaging 2-phosphoglycolate."),
            ("c4_kranz_shuttle", "C4 mesophyll-bundle sheath shuttle", "proteins-molecules", "sage_teal", "photosynthesis_pathway", {"kind": "c4"}, None, ["C4-photosynthesis", "Kranz-anatomy", "malate"], "Dual-cell carbon-concentrating shuttle between mesophyll and bundle sheath."),
            ("cam_diurnal_fixation", "CAM nocturnal carbon fixation", "proteins-molecules", "dusty_plum", "photosynthesis_pathway", {"kind": "c4"}, "cycle_tr", ["CAM-photosynthesis", "malate", "drought"], "Temporal day-night carbon storage shuttle adapted for arid environments."),
            ("leaf_cross_section", "Leaf cross-section anatomy", "animals-anatomy", "sage_teal", "plant_tissue_section", {"kind": "leaf"}, None, ["leaf-anatomy", "palisade", "spongy-mesophyll"], "Histological leaf slice showing cuticle, palisade columns, spongy mesophyll, and stoma."),
            ("leaf_cuticle_epidermis", "Waxy leaf cuticle & upper epidermis", "receptors-membranes", "muted_ochre", "plant_tissue_section", {"kind": "leaf"}, "bar_bottom", ["cuticle", "epidermis", "barrier"], "Leaf section highlighting the protective hydrophobic epidermal cuticle."),
            ("sun_leaf_palisade", "High-light palisade mesophyll", "animals-anatomy", "sage_teal", "plant_tissue_section", {"kind": "leaf"}, "star_tr", ["palisade", "mesophyll", "sun-leaf"], "Dense columnar palisade mesophyll optimized for high irradiance."),
            ("xylem_phloem_vascular_bundle", "Xylem and phloem vascular bundle", "animals-anatomy", "sage_teal", "plant_tissue_section", {"kind": "vascular"}, None, ["xylem", "phloem", "vascular-bundle"], "Circular vascular bundle with wide thick-walled xylem above smaller phloem sieve tubes."),
            ("xylem_water_transpiration", "Xylem vessel water ascent", "signaling-arrows", "slate_blue", "plant_tissue_section", {"kind": "vascular"}, "arrow_up", ["xylem", "cohesion-tension", "water-transport"], "Vascular cross-section annotated with upward xylem sap flow."),
            ("phloem_sucrose_translocation", "Phloem pressure-flow translocation", "signaling-arrows", "muted_ochre", "plant_tissue_section", {"kind": "vascular"}, "arrow_dn", ["phloem", "sieve-tube", "sucrose"], "Vascular bundle annotated with downward source-to-sink sugar transport."),
            ("vascular_cambium_ring", "Secondary vascular cambium", "animals-anatomy", "terracotta", "plant_tissue_section", {"kind": "vascular"}, "ring_corner", ["cambium", "secondary-growth", "wood"], "Meristematic cambium interface separating xylem and phloem poles."),
            ("root_casparian_strip", "Root cross-section & Casparian strip", "animals-anatomy", "muted_ochre", "plant_tissue_section", {"kind": "root"}, None, ["root-anatomy", "Casparian-strip", "endodermis"], "Concentric root section with waterproof endodermal ring and radiating root hairs."),
            ("root_hair_uptake", "Root hair nutrient absorption", "receptors-membranes", "sage_teal", "plant_tissue_section", {"kind": "root"}, "arrow_lr", ["root-hair", "mineral-uptake", "rhizosphere"], "Radiating epidermal root hairs expanding soil-interface surface area."),
            ("apoplastic_symplastic_route", "Apoplastic vs symplastic root transport", "signaling-arrows", "slate_blue", "plant_tissue_section", {"kind": "root"}, "split_v", ["apoplast", "symplast", "Casparian-strip"], "Root radial transport routes redirected at the suberized Casparian barrier."),
            ("rhizobium_root_nodule", "Rhizobium nitrogen-fixing root nodule", "viruses-microbes", "terracotta", "plant_tissue_section", {"kind": "nodule"}, None, ["Rhizobium", "root-nodule", "nitrogen-fixation"], "Branching legume root studded with spherical symbiotic nitrogen-fixing nodules."),
            ("mycorrhizal_arbuscule", "Arbuscular mycorrhizal symbiosis", "viruses-microbes", "dusty_plum", "plant_tissue_section", {"kind": "nodule"}, "dots_3", ["mycorrhiza", "arbuscule", "fungi-plant"], "Root cortex colonized by branching fungal hyphae exchanging phosphate for carbon."),
            ("ectomycorrhizal_mantle", "Ectomycorrhizal Hartig net", "viruses-microbes", "muted_ochre", "plant_tissue_section", {"kind": "nodule"}, "ring_corner", ["ectomycorrhiza", "Hartig-net", "symbiosis"], "Fungal hyphal sheath enveloping lateral root tips."),
            ("plant_cell_plate_cytokinesis", "Phragmoplast & cell plate formation", "organelles", "dusty_plum", "plant_cell_organelle", {"kind": "plasmodesmata"}, "split_v", ["phragmoplast", "cell-plate", "cytokinesis"], "Vesicle-derived cell plate partitioning two daughter plant cells."),
            ("cellulose_synthase_wall", "Cellulose microfibril cell wall", "receptors-membranes", "sage_teal", "plant_cell_organelle", {"kind": "plasmodesmata"}, "bar_bottom", ["cellulose", "cell-wall", "microfibril"], "Cross-linked polysaccharide wall layer with traversing plasmodesmata."),
            ("lignified_secondary_wall", "Lignified sclerenchyma wall", "organelles", "terracotta", "plant_cell_organelle", {"kind": "plant_cell"}, "shield_tr", ["lignin", "secondary-wall", "sclerenchyma"], "Reinforced woody cell wall providing mechanical rigidity."),
            ("guard_cell_potassium_pump", "Guard cell H+/K+ turgor channel", "receptors-membranes", "slate_blue", "plant_cell_organelle", {"kind": "stomata", "open": True}, "plus", ["K-channel", "guard-cell", "stomata"], "Ion-driven osmotic swelling opening the stomatal pore."),
            ("trichome_epidermal_hair", "Leaf trichome glandular hair", "animals-anatomy", "sage_teal", "plant_tissue_section", {"kind": "leaf"}, "arrow_up", ["trichome", "epidermis", "defense"], "Epidermal leaf surface featuring defensive secretory trichome cue."),
            ("hydathode_guttation", "Leaf margin hydathode pore", "animals-anatomy", "slate_blue", "plant_cell_organelle", {"kind": "stomata", "open": True}, "dots_2", ["hydathode", "guttation", "xylem"], "Permanently open leaf-margin pore exuding xylem droplets."),
            ("chloroplast_atp_synthase", "Thylakoid CF0-CF1 ATP synthase", "proteins-molecules", "muted_ochre", "photosynthesis_pathway", {"kind": "z_scheme"}, "arrow_dn", ["ATP-synthase", "thylakoid", "chemiosmosis"], "Proton-gradient driven ATP synthesis coupled to photosynthetic electron flow."),
            ("plastid_genome_nucleoid", "Chloroplast circular plastome", "dna-rna-crispr", "dusty_plum", "plant_cell_organelle", {"kind": "chloroplast"}, "ring_corner", ["plastome", "cpDNA", "chloroplast"], "Chloroplast containing endogenous circular plastid DNA."),
            ("non_photochemical_quenching", "Non-photochemical quenching (NPQ)", "proteins-molecules", "terracotta", "photosynthesis_pathway", {"kind": "z_scheme"}, "wave_top", ["NPQ", "xanthophyll", "photoprotection"], "Excess excitation energy dissipated safely as heat at PSII."),
            ("sucrose_phosphate_synthase", "Cytosolic sucrose synthesis output", "proteins-molecules", "muted_ochre", "photosynthesis_pathway", {"kind": "calvin"}, "hex_corner", ["sucrose", "triose-phosphate", "photosynthesis"], "Calvin cycle exporting triose phosphates toward hexose synthesis."),
            ("suberin_lamella_barrier", "Endodermal suberin lamella", "receptors-membranes", "terracotta", "plant_tissue_section", {"kind": "root"}, "shield_tr", ["suberin", "endodermis", "root-barrier"], "Waxy suberin barrier restricting uncontrolled solute leakage in roots."),
            ("aerenchyma_air_channels", "Flood-adapted root aerenchyma", "animals-anatomy", "slate_blue", "plant_tissue_section", {"kind": "root"}, "dots_3", ["aerenchyma", "hypoxia", "wetland-plant"], "Cortical air spaces conducting oxygen down submerged roots."),
            ("leghemoglobin_nodule_core", "Leghemoglobin oxygen-buffered nodule", "proteins-molecules", "terracotta", "plant_tissue_section", {"kind": "nodule"}, "hex_corner", ["leghemoglobin", "nitrogenase", "nodule"], "Oxygen-scavenging heme zone protecting nitrogenase inside root nodules."),
            ("peroxisome_glyoxylate", "Plant glyoxysome / peroxisome", "organelles", "muted_ochre", "plant_cell_organelle", {"kind": "plant_cell"}, "cycle_tr", ["glyoxysome", "peroxisome", "lipid-mobilization"], "Plant cell mobilizing seed lipids via the glyoxylate cycle."),
            ("cork_periderm_layer", "Protective cork periderm layer", "animals-anatomy", "lab_graphite", "plant_tissue_section", {"kind": "leaf"}, "dash_frame", ["periderm", "bark", "cork"], "Layered dermal tissue replacing epidermis in woody stems."),
            ("companion_cell_loading", "Phloem companion-cell sugar loading", "receptors-membranes", "sage_teal", "plant_cell_organelle", {"kind": "plasmodesmata"}, "arrow_lr", ["companion-cell", "phloem-loading", "sucrose"], "Symplastic sugar loading through dense plasmodesmata into sieve elements."),
            ("stomatal_density_pattern", "Epidermal stomatal spacing pattern", "animals-anatomy", "sage_teal", "plant_cell_organelle", {"kind": "stomata", "open": False}, "dots_3", ["stomatal-patterning", "one-cell-spacing", "development"], "Guard cell complex obeying epidermal developmental spacing rules."),
            ("plant_immune_pti_wall", "Cell-wall callose papilla defense", "cells-immune", "terracotta", "plant_cell_organelle", {"kind": "plasmodesmata"}, "shield_tr", ["callose", "PTI", "plant-immunity"], "Localized callose wall reinforcement blocking pathogen penetration."),
        ],
    ),
    # =========================================================================
    # Batch 111: Plant Development, Crops & Plant Pathology (50)
    # =========================================================================
    (
        "eb111_plant_development_crops",
        "Plant Development, Crops & Biotechnology",
        [
            ("arabidopsis_rosette", "Arabidopsis thaliana rosette", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "rosette"}, None, ["Arabidopsis", "rosette", "model-plant"], "Top-down radial rosette of eight alternating petiolate leaves."),
            ("arabidopsis_mutant_dwarf", "Arabidopsis dwarf mutant rosette", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "rosette"}, "minus", ["Arabidopsis", "mutant", "hormone"], "Compact rosette phenotype representing gibberellin or brassinosteroid deficiency."),
            ("maize_corn_ear", "Maize / corn kernel ear", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "grain_spike"}, None, ["maize", "Zea-mays", "crop"], "Paired kernel rows aligned along a central maize cob axis."),
            ("wheat_spike_awned", "Awned wheat spike", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "grain_spike", "awns": True}, None, ["wheat", "Triticum", "cereal-crop"], "Spikelet ear topped with slender radiating awns."),
            ("rice_panicle", "Rice grain panicle", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "grain_spike", "awns": True}, "dots_2", ["rice", "Oryza-sativa", "panicle"], "Branched cereal panicle bearing developing rice spikelets."),
            ("barley_spike", "Two-row barley spike", "animals-anatomy", "terracotta", "plant_organism_crop", {"kind": "grain_spike", "awns": True}, "arrow_up", ["barley", "Hordeum", "cereal"], "Upright cereal spike with elongated terminal awns."),
            ("sorghum_panicle", "Drought-tolerant sorghum head", "animals-anatomy", "terracotta", "plant_organism_crop", {"kind": "grain_spike"}, "star_tr", ["sorghum", "C4-crop", "drought"], "Dense C4 cereal grain cluster adapted to high-heat environments."),
            ("soybean_pod", "Soybean legume pod", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "pod_fruit", "fruit": "pod"}, None, ["soybean", "legume", "pod"], "Curved legume pod enclosing three plump spherical seeds."),
            ("pea_mendelian_pod", "Mendelian garden pea pod", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "pod_fruit", "fruit": "pod"}, "dots_3", ["Pisum-sativum", "genetics", "pod"], "Classic genetics legume pod illustrating seed-shape traits."),
            ("tomato_fruit_section", "Tomato fruit cross-section", "animals-anatomy", "terracotta", "plant_organism_crop", {"kind": "pod_fruit", "fruit": "tomato"}, None, ["tomato", "Solanum", "fruit-ripening"], "Transverse tomato berry slice displaying three seed-bearing locules and calyx."),
            ("nicotiana_agroinfiltration", "Nicotiana leaf agroinfiltration", "labware-assays", "sage_teal", "plant_organism_crop", {"kind": "agroinfiltration"}, None, ["Nicotiana", "agroinfiltration", "transient-expression"], "Broad tobacco leaf infiltrated with Agrobacterium via a needleless syringe."),
            ("agrobacterium_t_dna_transfer", "Agrobacterium T-DNA leaf delivery", "dna-rna-crispr", "dusty_plum", "plant_organism_crop", {"kind": "agroinfiltration"}, "arrow_lr", ["Agrobacterium", "T-DNA", "transformation"], "Leaf agroinfiltration transferring engineered binary vector T-DNA."),
            ("flower_complete_anatomy", "Complete flower cross-section", "animals-anatomy", "dusty_plum", "flower_reproduction", {"kind": "flower"}, None, ["flower-anatomy", "stamen", "pistil", "ovule"], "Longitudinal floral section showing petals, anthers, stigma, style, and central ovule."),
            ("floral_abc_model", "ABC floral organ identity model", "animals-anatomy", "terracotta", "flower_reproduction", {"kind": "flower"}, "dots_3", ["ABC-model", "MADS-box", "flower-development"], "Concentric floral whorls illustrating sepal, petal, stamen, and carpel domains."),
            ("pollen_grain_tube", "Germinating pollen grain & tube", "cells-immune", "muted_ochre", "flower_reproduction", {"kind": "pollen_tube"}, None, ["pollen", "pollen-tube", "fertilization"], "Spiny pollen exine extending a polarized pollen tube carrying sperm nuclei."),
            ("double_fertilization_ovule", "Angiosperm ovule double fertilization", "cells-immune", "dusty_plum", "flower_reproduction", {"kind": "pollen_tube"}, "plus", ["ovule", "double-fertilization", "endosperm"], "Pollen tube delivering two sperm cells toward the embryo sac."),
            ("seed_germination_seedling", "Dicot seed germination", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "seedling"}, None, ["germination", "cotyledon", "seedling"], "Emerging dicot seedling with twin cotyledons above soil and branching radicle below."),
            ("monocot_coleoptile", "Monocot coleoptile emergence", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "seedling"}, "arrow_up", ["coleoptile", "monocot", "germination"], "Protective coleoptile sheath pushing upward during cereal germination."),
            ("etioleted_seedling", "Dark-grown skotomorphogenic seedling", "animals-anatomy", "lab_graphite", "plant_organism_crop", {"kind": "seedling"}, "wave_top", ["skotomorphogenesis", "apical-hook", "seedling"], "Elongated hypocotyl responding to darkness prior to photomorphogenesis."),
            ("callus_tissue_culture", "Plant callus tissue culture", "cells-immune", "sage_teal", "plant_organism_crop", {"kind": "callus"}, None, ["callus", "tissue-culture", "regeneration"], "Petri dish containing totipotent callus cells initiating de novo shoot buds."),
            ("somatic_embryogenesis", "Somatic embryogenesis culture", "cells-immune", "dusty_plum", "plant_organism_crop", {"kind": "callus"}, "cycle_tr", ["somatic-embryo", "regeneration", "biotech"], "Undifferentiated callus differentiating into bipolar somatic embryos."),
            ("isolated_plant_protoplast", "Cell-wall-free plant protoplast", "cells-immune", "sage_teal", "rna_riboswitch", {"kind": "minimal_cell"}, "minus", ["protoplast", "PEG-transfection", "plant-cell"], "Spherical wall-less plant protoplast ready for direct DNA or RNP editing."),
            ("protoplast_crispr_rnp", "Protoplast DNA-free CRISPR editing", "dna-rna-crispr", "slate_blue", "rna_riboswitch", {"kind": "minimal_cell"}, "bolt_tr", ["protoplast", "CRISPR-RNP", "genome-editing"], "Plant protoplast undergoing transgene-free ribonucleoprotein editing."),
            ("dicot_seed_embryo", "Mature seed coat & embryo", "animals-anatomy", "muted_ochre", "flower_reproduction", {"kind": "seed_embryo"}, None, ["seed-anatomy", "embryo", "cotyledon"], "Longitudinal seed section showing protective testa, cotyledons, and embryonic axis."),
            ("seed_dormancy_aba", "ABA-maintained seed dormancy", "signaling-arrows", "terracotta", "flower_reproduction", {"kind": "seed_embryo"}, "shield_tr", ["dormancy", "abscisic-acid", "seed"], "Dormant seed resisting premature germination until stratification cues arrive."),
            ("shoot_apical_meristem", "Shoot apical meristem (SAM)", "animals-anatomy", "sage_teal", "flower_reproduction", {"kind": "seed_embryo"}, "arrow_up", ["SAM", "meristem", "stem-cells"], "Domed meristematic stem-cell niche generating leaf primordia."),
            ("root_apical_meristem", "Root apical meristem & quiescent center", "animals-anatomy", "slate_blue", "plant_tissue_section", {"kind": "nodule"}, "arrow_dn", ["RAM", "quiescent-center", "root-growth"], "Apical root meristem protected by the gravity-sensing root cap."),
            ("auxin_polar_transport", "Polar auxin transport gradient", "signaling-arrows", "muted_ochre", "plant_organism_crop", {"kind": "seedling"}, "arrow_dn", ["auxin", "PIN-efflux", "tropism"], "Directional basipetal auxin flux guiding root and shoot polarity."),
            ("phototropism_bending", "Blue-light phototropic response", "signaling-arrows", "slate_blue", "plant_organism_crop", {"kind": "seedling"}, "star_tr", ["phototropism", "phototropin", "blue-light"], "Seedling shoot orienting asymmetrically toward unidirectional light."),
            ("gravitropism_root_bend", "Root gravitropic curvature", "signaling-arrows", "terracotta", "plant_organism_crop", {"kind": "seedling"}, "cycle_tr", ["gravitropism", "statolith", "root"], "Root tip reorienting downward in response to gravity vector."),
            ("plant_virus_tmv_rod", "Tobacco mosaic virus (TMV) helical rod", "viruses-microbes", "terracotta", "bacteriophage", {"kind": "m13"}, None, ["TMV", "plant-virus", "helical-capsid"], "Rigid helical RNA plant virus rod with stacked coat protein subunits."),
            ("geminivirus_twinned_capsid", "Geminivirus twinned DNA capsid", "viruses-microbes", "dusty_plum", "eukaryotic_virus", {"kind": "adenovirus"}, "dots_2", ["geminivirus", "ssDNA", "plant-virus"], "Icosahedral plant-infecting DNA virus transmitted by insect vectors."),
            ("fungal_haustorium", "Biotrophic fungal haustorium", "viruses-microbes", "terracotta", "fungi_archaea", {"kind": "hyphae_conidia"}, "bolt_tr", ["haustorium", "rust-fungus", "plant-pathology"], "Specialized fungal feeding structure invaginating a host plant cell."),
            ("oomycete_blight_hypha", "Oomycete late-blight sporangiophore", "viruses-microbes", "dusty_plum", "fungi_archaea", {"kind": "hyphae_conidia"}, "dia_corner", ["oomycete", "blight", "plant-pathogen"], "Branching pathogen filaments releasing infectious zoospores."),
            ("plant_nlr_resistosome", "Plant NLR immune resistosome", "proteins-molecules", "terracotta", "photosynthesis_pathway", {"kind": "calvin"}, "shield_tr", ["NLR", "resistosome", "ETI"], "Oligomeric immune receptor wheel triggering effector-triggered immunity."),
            ("hypersensitive_response", "Leaf hypersensitive cell death (HR)", "cells-immune", "terracotta", "plant_organism_crop", {"kind": "agroinfiltration"}, "shield_tr", ["hypersensitive-response", "ETI", "necrosis"], "Localized programmed cell death halting pathogen spread across a leaf."),
            ("plant_molecular_farming", "Plant molecular farming bioreactor", "labware-assays", "sage_teal", "plant_organism_crop", {"kind": "agroinfiltration"}, "hex_corner", ["molecular-farming", "plantibody", "Nicotiana"], "Transient leaf expression manufacturing recombinant vaccines or antibodies."),
            ("hydroponic_cultivation", "Hydroponic nutrient-film plant culture", "labware-assays", "slate_blue", "plant_organism_crop", {"kind": "seedling"}, "bar_bottom", ["hydroponics", "controlled-environment", "roots"], "Soilless seedling roots suspended in aerated mineral nutrient solution."),
            ("vertical_farm_led_canopy", "Controlled-environment LED crop canopy", "labware-assays", "dusty_plum", "plant_organism_crop", {"kind": "rosette"}, "star_tr", ["vertical-farming", "LED", "phenotyping"], "Rosette canopy cultivated under tuned red-blue horticultural spectra."),
            ("high_throughput_phenotyping", "Automated plant phenotyping scan", "labware-assays", "slate_blue", "plant_organism_crop", {"kind": "rosette"}, "dash_frame", ["phenotyping", "imaging", "plant-science"], "Framed rosette geometry quantified for leaf area and growth rate."),
            ("grafted_scion_rootstock", "Vascular plant graft union", "animals-anatomy", "sage_teal", "probe_pump_sensor", {"kind": "connector"}, "plus", ["grafting", "scion", "rootstock"], "Joined scion and rootstock stems establishing continuous vascular transport."),
            ("pollen_bioreactor_haploid", "Doubled-haploid microspore culture", "cells-immune", "muted_ochre", "flower_reproduction", {"kind": "pollen_tube"}, "cycle_tr", ["doubled-haploid", "breeding", "microspore"], "Haploid pollen cells reprogrammed into homozygous breeding lines."),
            ("crispr_crop_trait_edit", "Gene-edited cereal trait spike", "dna-rna-crispr", "slate_blue", "plant_organism_crop", {"kind": "grain_spike"}, "bolt_tr", ["CRISPR-crop", "yield", "breeding"], "Precision-edited cereal spike for disease resistance or grain yield."),
            ("nitrogen_use_efficiency", "Root nitrogen-use efficiency", "animals-anatomy", "sage_teal", "plant_tissue_section", {"kind": "nodule"}, "plus", ["NUE", "nitrate", "root-architecture"], "Enhanced root nodulation and branching for low-fertilizer agriculture."),
            ("drought_deep_rooting", "Drought-resilient deep root system", "animals-anatomy", "muted_ochre", "plant_organism_crop", {"kind": "seedling"}, "arrow_lr", ["drought-tolerance", "root-architecture", "climate"], "Steep, deep root architecture accessing subsoil moisture."),
            ("silique_seed_pod", "Arabidopsis silique seed capsule", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "pod_fruit", "fruit": "pod"}, "arrow_up", ["silique", "Arabidopsis", "seed-yield"], "Elongated brassica fruit pod housing aligned developing seeds."),
            ("ethylene_fruit_ripening", "Ethylene-regulated fruit ripening", "signaling-arrows", "terracotta", "plant_organism_crop", {"kind": "pod_fruit", "fruit": "tomato"}, "wave_top", ["ethylene", "climacteric", "ripening"], "Tomato fruit responding to gaseous ethylene hormone signaling."),
            ("circadian_leaf_movement", "Plant circadian rhythm oscillation", "signaling-arrows", "dusty_plum", "logic_circuit", {"mode": "wave", "wave": "sine"}, "star_tr", ["circadian-clock", "photoperiod", "plant"], "24-hour transcriptional oscillation governing flowering and stomatal timing."),
            ("florigen_ft_signaling", "Florigen FT flowering transition", "signaling-arrows", "dusty_plum", "flower_reproduction", {"kind": "flower"}, "arrow_up", ["florigen", "FT", "flowering-time"], "Phloem-mobile florigen signal converting vegetative meristem into a flower."),
            ("bryophyte_marchantia", "Marchantia thallus liverwort model", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "rosette"}, "ring_bl", ["Marchantia", "bryophyte", "evo-devo"], "Bifurcating haploid liverwort thallus with gemma cup cue."),
        ],
    ),
]


BATCH_SPECS.extend([
    # =========================================================================
    # Batch 112: Microbiology & Bacterial Systems (50)
    # =========================================================================
    (
        "eb112_microbiology_bacterial",
        "Microbiology & Bacterial Systems",
        [
            ("gram_positive_envelope", "Gram-positive cell envelope", "receptors-membranes", "dusty_plum", "bacterial_cell", {"kind": "gram_pos_env"}, None, ["Gram-positive", "peptidoglycan", "teichoic-acid"], "Thick cross-linked peptidoglycan wall above a single cytoplasmic lipid bilayer."),
            ("gram_negative_envelope", "Gram-negative outer membrane envelope", "receptors-membranes", "terracotta", "bacterial_cell", {"kind": "gram_neg_env"}, None, ["Gram-negative", "LPS", "periplasm"], "Outer LPS bilayer and inner cytoplasmic membrane sandwiching thin peptidoglycan."),
            ("peptidoglycan_mesh", "Peptidoglycan murein sacculus", "receptors-membranes", "slate_blue", "bacterial_cell", {"kind": "gram_pos_env"}, "hex_corner", ["peptidoglycan", "murein", "cell-wall"], "Cross-linked glycan strands and peptide bridges forming bacterial wall armor."),
            ("lps_endotoxin_layer", "Lipopolysaccharide (LPS) outer leaflet", "receptors-membranes", "terracotta", "bacterial_cell", {"kind": "gram_neg_env"}, "wave_top", ["LPS", "O-antigen", "endotoxin"], "Outer membrane studded with protruding O-antigen polysaccharide chains."),
            ("mycolic_acid_envelope", "Mycobacterial mycolic acid wall", "receptors-membranes", "muted_ochre", "bacterial_cell", {"kind": "gram_pos_env"}, "shield_tr", ["Mycobacterium", "acid-fast", "mycolic-acid"], "Waxy lipid-rich acid-fast bacterial cell wall resisting antibiotics."),
            ("bacillus_rod_bacterium", "Motile Gram-negative bacillus rod", "viruses-microbes", "sage_teal", "bacterial_cell", {"kind": "rod"}, None, ["bacillus", "E-coli", "rod-bacterium"], "Capsule-shaped bacterial rod enclosing a coiled nucleoid and polar flagellum."),
            ("streptococcus_chain", "Streptococcus cocci chain", "viruses-microbes", "dusty_plum", "bacterial_cell", {"kind": "cocci_cluster", "layout": "chain"}, None, ["Streptococcus", "cocci", "chain"], "Five spherical Gram-positive cocci linked in an undulating chain."),
            ("staphylococcus_cluster", "Staphylococcus grape-like cluster", "viruses-microbes", "muted_ochre", "bacterial_cell", {"kind": "cocci_cluster", "layout": "cluster"}, None, ["Staphylococcus", "cocci", "cluster"], "Six spherical cocci grouped in a characteristic grape-like cluster."),
            ("spirochete_helix", "Helical spirochete bacterium", "viruses-microbes", "terracotta", "bacterial_cell", {"kind": "spirochete"}, None, ["spirochete", "Borrelia", "helical"], "Double-strand corkscrew spirochete with periplasmic endoflagella."),
            ("vibrio_comma_rod", "Curved Vibrio comma bacterium", "viruses-microbes", "slate_blue", "bacterial_cell", {"kind": "rod"}, "wave_top", ["Vibrio", "comma-rod", "motile"], "Polar-flagellated curved aquatic bacterium."),
            ("bacterial_endospore", "Dormant bacterial endospore", "viruses-microbes", "muted_ochre", "bacterial_cell", {"kind": "endospore"}, None, ["endospore", "Bacillus", "Clostridium"], "Vegetative rod enclosing a multilayered stress-resistant refractile endospore."),
            ("endospore_germination", "Endospore outgrowth & germination", "viruses-microbes", "sage_teal", "bacterial_cell", {"kind": "endospore"}, "arrow_lr", ["germination", "endospore", "sporulation"], "Dormant bacterial spore transitioning back into vegetative growth."),
            ("persister_cell", "Antibiotic-tolerant persister cell", "viruses-microbes", "lab_graphite", "bacterial_cell", {"kind": "rod"}, "shield_tr", ["persister", "dormancy", "antibiotic-tolerance"], "Metabolically dormant bacterium surviving transient antibiotic exposure."),
            ("l_form_wallless_bacterium", "Cell-wall-deficient L-form bacterium", "viruses-microbes", "dusty_plum", "rna_riboswitch", {"kind": "minimal_cell"}, "dash_frame", ["L-form", "wall-less", "beta-lactam"], "Pleomorphic bacterium persisting without a peptidoglycan wall."),
            ("flagellar_rotary_motor", "Bacterial rotary flagellar motor", "proteins-molecules", "slate_blue", "bacterial_machinery", {"kind": "flagellar_motor"}, None, ["flagellar-motor", "motility", "nanomachine"], "Trans-envelope L/P/MS/C rotor rings driving a curved hook and flagellar whip."),
            ("chemotaxis_run_tumble", "Bacterial chemotaxis swimming switch", "signaling-arrows", "sage_teal", "bacterial_machinery", {"kind": "flagellar_motor"}, "cycle_tr", ["chemotaxis", "CheY", "run-and-tumble"], "Flagellar motor switching rotational direction along a chemical gradient."),
            ("type_iii_secretion_system", "Type III secretion injectisome (T3SS)", "receptors-membranes", "terracotta", "bacterial_machinery", {"kind": "secretion_system"}, None, ["T3SS", "injectisome", "virulence"], "Syringe-like needle complex spanning inner and outer bacterial membranes."),
            ("type_iv_secretion_system", "Type IV secretion system (T4SS)", "receptors-membranes", "dusty_plum", "bacterial_machinery", {"kind": "secretion_system"}, "arrow_up", ["T4SS", "conjugation", "Agrobacterium"], "Trans-envelope translocation channel exporting DNA-protein complexes."),
            ("type_vi_secretion_system", "Type VI contractile secretion spear", "receptors-membranes", "terracotta", "bacterial_machinery", {"kind": "secretion_system"}, "bolt_tr", ["T6SS", "bacterial-warfare", "secretion"], "Phage-tail-like contractile harpoon injecting toxins into rival cells."),
            ("sec_translocon_pathway", "SecYEG protein translocation pore", "receptors-membranes", "slate_blue", "bacterial_machinery", {"kind": "efflux_pump"}, "arrow_up", ["Sec-pathway", "translocon", "secretion"], "Membrane translocation channel exporting unfolded polypeptide chains."),
            ("conjugation_pilus_transfer", "Bacterial conjugation pilus transfer", "dna-rna-crispr", "slate_blue", "bacterial_machinery", {"kind": "conjugation"}, None, ["conjugation", "F-pilus", "HGT", "plasmid"], "Donor and recipient bacteria bridged by a sex pilus transferring plasmid DNA."),
            ("natural_transformation", "Natural DNA competence & uptake", "dna-rna-crispr", "sage_teal", "bacterial_machinery", {"kind": "conjugation"}, "plus", ["transformation", "competence", "HGT"], "Competent bacterium importing extracellular DNA fragments across its envelope."),
            ("bacterial_biofilm_matrix", "Mature bacterial biofilm EPS matrix", "viruses-microbes", "sage_teal", "bacterial_machinery", {"kind": "biofilm"}, None, ["biofilm", "EPS", "microcolony"], "Dome-shaped extracellular polymeric matrix shielding embedded bacterial rods."),
            ("biofilm_attachment_stage", "Biofilm initial surface attachment", "viruses-microbes", "slate_blue", "bacterial_machinery", {"kind": "biofilm"}, "arrow_dn", ["biofilm-lifecycle", "adhesion", "adhesin"], "Planktonic bacteria adhering to a solid substratum to nucleate a biofilm."),
            ("biofilm_dispersal_stage", "Biofilm planktonic cell dispersal", "viruses-microbes", "terracotta", "bacterial_machinery", {"kind": "biofilm"}, "arrow_up", ["biofilm-dispersal", "motility", "biofilm"], "Mature biofilm releasing motile planktonic cells to colonize new niches."),
            ("polymicrobial_biofilm", "Multispecies polymicrobial biofilm", "viruses-microbes", "dusty_plum", "bacterial_machinery", {"kind": "biofilm"}, "dots_3", ["polymicrobial", "microbiome", "biofilm"], "Consortium of distinct bacterial taxa co-habiting a shared EPS dome."),
            ("quorum_sensing_autoinducer", "Quorum sensing autoinducer cloud", "signaling-arrows", "muted_ochre", "bacterial_machinery", {"kind": "quorum"}, None, ["quorum-sensing", "AHL", "autoinducer"], "Bacterial population synchronizing gene expression via diffusing AHL hexagons."),
            ("quorum_quenching_enzyme", "Quorum quenching signal degradation", "signaling-arrows", "terracotta", "bacterial_machinery", {"kind": "quorum"}, "minus", ["quorum-quenching", "lactonase", "antivirulence"], "Enzymatic disruption of bacterial autoinducer signaling."),
            ("crispr_cas_bacterial_array", "Bacterial CRISPR-Cas spacer array", "dna-rna-crispr", "slate_blue", "bacterial_machinery", {"kind": "quorum", "sub": "crispr"}, None, ["CRISPR-array", "spacers", "adaptive-immunity"], "Alternating palindromic repeat diamonds and viral spacer blocks on bacterial DNA."),
            ("crispr_spacer_acquisition", "CRISPR-Cas spacer adaptation", "dna-rna-crispr", "sage_teal", "bacterial_machinery", {"kind": "quorum", "sub": "crispr"}, "plus", ["Cas1-Cas2", "adaptation", "CRISPR"], "Integration of a new phage-derived spacer into the leader end of a CRISPR array."),
            ("restriction_modification", "Restriction-modification defense", "dna-rna-crispr", "dusty_plum", "bacterial_machinery", {"kind": "quorum", "sub": "crispr"}, "shield_tr", ["R-M-system", "methylation", "phage-defense"], "Bacterial innate immunity cleaving unmethylated foreign phage DNA."),
            ("antibiotic_efflux_pump", "Multidrug resistance efflux pump", "receptors-membranes", "terracotta", "bacterial_machinery", {"kind": "efflux_pump"}, None, ["efflux-pump", "AMR", "AcrAB-TolC"], "Tripartite trans-envelope pump actively expelling antibiotic molecules."),
            ("beta_lactamase_hydrolysis", "Beta-lactamase antibiotic cleavage", "proteins-molecules", "terracotta", "bacterial_machinery", {"kind": "efflux_pump"}, "bolt_tr", ["beta-lactamase", "AMR", "resistance"], "Periplasmic enzyme inactivating beta-lactam antibiotics."),
            ("porin_outer_membrane", "Outer-membrane OmpF porin trimer", "receptors-membranes", "slate_blue", "bacterial_cell", {"kind": "gram_neg_env"}, "dots_3", ["porin", "OmpF", "permeability"], "Beta-barrel channel controlling passive solute entry across Gram-negative OM."),
            ("outer_membrane_vesicles", "Bacterial outer membrane vesicles (OMVs)", "cells-immune", "sage_teal", "bacterial_cell", {"kind": "gram_neg_env"}, "ring_corner", ["OMV", "vesicle", "Gram-negative"], "Spherical lipid vesicles budding from the Gram-negative outer membrane."),
            ("bacterial_binary_fission", "Bacterial FtsZ binary fission", "viruses-microbes", "sage_teal", "fungi_archaea", {"kind": "fission_yeast"}, None, ["binary-fission", "FtsZ", "cell-division"], "Elongating bacterial cell constricting along a central divisome septum."),
            ("bacterial_capsule_slime", "Polysaccharide antiphagocytic capsule", "viruses-microbes", "dusty_plum", "bacterial_cell", {"kind": "rod"}, "dash_frame", ["capsule", "virulence", "Klebsiella"], "Thick hydrated polysaccharide coat shielding a bacterium from opsonization."),
            ("magnetosome_chain", "Magnetotactic bacterium magnetosomes", "organelles", "lab_graphite", "bacterial_cell", {"kind": "rod"}, "dots_3", ["magnetosome", "magnetotaxis", "biomineral"], "Intracellular chain of magnetite nanocrystals aligning cells to magnetic fields."),
            ("carboxysome_microcompartment", "Bacterial carboxysome microcompartment", "organelles", "sage_teal", "fungi_archaea", {"kind": "archaea"}, None, ["carboxysome", "BMC", "cyanobacteria"], "Icosahedral protein shell encapsulating Rubisco for carbon concentration."),
            ("cyanobacteria_filament", "Nitrogen-fixing cyanobacteria heterocyst", "viruses-microbes", "sage_teal", "bacterial_cell", {"kind": "cocci_cluster", "layout": "chain"}, "ring_corner", ["cyanobacteria", "heterocyst", "photosynthesis"], "Filamentous photosynthetic chain containing a specialized nitrogen-fixing cell."),
            ("probiotic_lactobacillus", "Commensal Lactobacillus probiotic", "viruses-microbes", "sage_teal", "bacterial_cell", {"kind": "rod"}, "plus", ["probiotic", "Lactobacillus", "microbiome"], "Beneficial gut commensal rod supporting mucosal barrier homeostasis."),
            ("gut_microbiome_consortium", "Gut microbiome bacterial consortium", "viruses-microbes", "slate_blue", "bacterial_cell", {"kind": "cocci_cluster", "layout": "cluster"}, "cycle_tr", ["microbiome", "commensal", "consortium"], "Diverse community of symbiotic gut bacteria exchanging metabolites."),
            ("toxin_antitoxin_module", "Bacterial toxin-antitoxin (TA) module", "signaling-arrows", "terracotta", "logic_circuit", {"mode": "toggle", "inducers": False}, "bolt_tr", ["toxin-antitoxin", "plasmid-addiction", "persister"], "Coupled antitoxin-toxin pair regulating stress arrest and plasmid maintenance."),
            ("two_component_system", "Bacterial two-component kinase system", "signaling-arrows", "slate_blue", "logic_circuit", {"mode": "cascade"}, "bolt_tr", ["TCS", "histidine-kinase", "response-regulator"], "Membrane sensor kinase phosphorylating a cognate transcriptional regulator."),
            ("siderophore_iron_scavenging", "Siderophore iron-acquisition receptor", "receptors-membranes", "muted_ochre", "bacterial_machinery", {"kind": "efflux_pump"}, "arrow_dn", ["siderophore", "iron-uptake", "TonB"], "High-affinity ferric-chelator import across the bacterial envelope."),
            ("bacteriocin_antimicrobial", "Bacteriocin antimicrobial peptide pore", "proteins-molecules", "terracotta", "bacterial_cell", {"kind": "gram_pos_env"}, "bolt_tr", ["bacteriocin", "nisin", "antimicrobial"], "Narrow-spectrum peptide disrupting target bacterial membrane integrity."),
            ("myxobacteria_fruiting", "Social myxobacteria swarming colony", "viruses-microbes", "muted_ochre", "bacterial_machinery", {"kind": "biofilm"}, "star_tr", ["myxobacteria", "swarming", "multicellularity"], "Cooperative predatory bacteria aggregating into spore-filled fruiting domes."),
            ("engineered_live_biotherapeutic", "Engineered live biotherapeutic (LBP)", "clinical-medical", "sage_teal", "bacterial_cell", {"kind": "rod"}, "hex_corner", ["LBP", "engineered-probiotic", "synthetic-biology"], "Genetically programmed commensal bacterium delivering therapeutics in vivo."),
            ("bacterial_nanowire_pilus", "Electrogenic bacterial nanowire pilus", "receptors-membranes", "muted_ochre", "bacterial_machinery", {"kind": "conjugation"}, "bolt_tr", ["nanowire", "Geobacter", "extracellular-electron-transfer"], "Conductive pilus filaments transferring electrons to extracellular minerals."),
            ("cell_wall_teichoic_acid", "Wall teichoic acid (WTA) polymer", "receptors-membranes", "dusty_plum", "bacterial_cell", {"kind": "gram_pos_env"}, "arrow_up", ["WTA", "Gram-positive", "cell-wall"], "Anionic glycopolymers threading vertically through Gram-positive peptidoglycan."),
        ],
    ),
    # =========================================================================
    # Batch 113: Virology, Bacteriophages, Fungi & Archaea (50)
    # =========================================================================
    (
        "eb113_virology_phages_fungi",
        "Virology, Bacteriophages, Fungi & Archaea",
        [
            ("t4_bacteriophage", "T4 myovirus bacteriophage", "viruses-microbes", "slate_blue", "bacteriophage", {"kind": "t4"}, None, ["T4-phage", "myovirus", "bacteriophage"], "Icosahedral capsid, contractile ringed sheath, baseplate, and jointed tail fibers."),
            ("lambda_bacteriophage", "Lambda siphovirus bacteriophage", "viruses-microbes", "dusty_plum", "bacteriophage", {"kind": "lambda"}, None, ["lambda-phage", "siphovirus", "temperate"], "Icosahedral head joined to a long flexible non-contractile tail."),
            ("t7_podovirus_phage", "T7 podovirus short-tail phage", "viruses-microbes", "sage_teal", "bacteriophage", {"kind": "t7"}, None, ["T7-phage", "podovirus", "bacteriophage"], "Icosahedral capsid mounted on a short conical tail stub with fibers."),
            ("m13_filamentous_phage", "M13 filamentous bacteriophage", "viruses-microbes", "muted_ochre", "bacteriophage", {"kind": "m13"}, "hex_corner", ["M13-phage", "filamentous", "phage-display"], "Slender helical coat-protein rod presenting engineered peptides at its tip."),
            ("phage_display_library", "Phage display biopanning library", "labware-assays", "slate_blue", "bacteriophage", {"kind": "m13"}, "dots_3", ["phage-display", "antibody-discovery", "biopanning"], "Filamentous phage displaying randomized binding motifs for affinity selection."),
            ("phage_lytic_cycle", "Bacteriophage lytic replication cycle", "signaling-arrows", "terracotta", "bacteriophage", {"kind": "cycle"}, None, ["lytic-cycle", "phage", "bacterial-lysis"], "Three-stage circular lifecycle from adsorption and replication to host lysis."),
            ("phage_lysogenic_cycle", "Temperate phage lysogenic cycle", "signaling-arrows", "dusty_plum", "bacteriophage", {"kind": "cycle"}, "ring_corner", ["lysogeny", "prophage", "temperate-phage"], "Prophage integration cycle maintaining dormant viral DNA inside the host."),
            ("phage_therapy_cocktail", "Therapeutic phage cocktail", "clinical-medical", "sage_teal", "bacteriophage", {"kind": "t4"}, "shield_tr", ["phage-therapy", "AMR", "bacteriophage"], "Clinical bacteriophage engineered to eradicate multidrug-resistant bacteria."),
            ("engineered_crispr_phage", "CRISPR-armed antimicrobial phage", "dna-rna-crispr", "dusty_plum", "bacteriophage", {"kind": "t4"}, "bolt_tr", ["CRISPR-phage", "synthetic-phage", "antimicrobial"], "Bacteriophage delivering sequence-specific CRISPR nucleases into pathogens."),
            ("retrovirus_lentivirus", "Enveloped retrovirus / lentivirus", "viruses-microbes", "terracotta", "eukaryotic_virus", {"kind": "retrovirus"}, None, ["retrovirus", "lentivirus", "HIV", "envelope"], "Spiked lipid envelope housing a conical capsid core and diploid RNA genome."),
            ("lentiviral_gene_vector", "Self-inactivating lentiviral vector", "dna-rna-crispr", "slate_blue", "eukaryotic_virus", {"kind": "retrovirus"}, "plus", ["lentivirus", "gene-therapy", "CAR-T"], "VSV-G pseudotyped lentiviral particle engineered for stable transgene delivery."),
            ("adenovirus_icosahedral", "Adenovirus with penton fibers", "viruses-microbes", "slate_blue", "eukaryotic_virus", {"kind": "adenovirus"}, None, ["adenovirus", "icosahedral", "viral-vector"], "Non-enveloped icosahedral capsid with radiating vertex fibers and knobs."),
            ("aav_parvovirus_capsid", "Adeno-associated virus (AAV) capsid", "dna-rna-crispr", "sage_teal", "eukaryotic_virus", {"kind": "adenovirus"}, "ring_corner", ["AAV", "gene-therapy", "capsid"], "Compact icosahedral parvovirus vector carrying single-stranded therapeutic DNA."),
            ("herpesvirus_enveloped", "Enveloped herpesvirus virion", "viruses-microbes", "dusty_plum", "eukaryotic_virus", {"kind": "herpes"}, None, ["herpesvirus", "HSV", "tegument"], "Large glycoprotein envelope enclosing amorphous tegument and icosahedral capsid."),
            ("oncolytic_herpesvirus", "Engineered oncolytic herpesvirus", "clinical-medical", "terracotta", "eukaryotic_virus", {"kind": "herpes"}, "bolt_tr", ["oncolytic-virus", "immunotherapy", "HSV"], "Tumor-selective replicating viral vector lysing cancer cells."),
            ("poxvirus_brick_virion", "Brick-shaped poxvirus virion", "viruses-microbes", "muted_ochre", "eukaryotic_virus", {"kind": "poxvirus"}, None, ["poxvirus", "vaccinia", "MVA"], "Complex brick-shaped virion featuring a biconcave dumbbell core and lateral bodies."),
            ("influenza_segmented_virus", "Influenza segmented-genome virion", "viruses-microbes", "terracotta", "eukaryotic_virus", {"kind": "influenza"}, None, ["influenza", "segmented-RNA", "HA-NA"], "Enveloped orthomyxovirus studded with HA/NA spikes around 8 RNP genome segments."),
            ("antigenic_shift_reassortment", "Viral reassortment / antigenic shift", "signaling-arrows", "dusty_plum", "eukaryotic_virus", {"kind": "influenza"}, "cycle_tr", ["reassortment", "antigenic-shift", "influenza"], "Segmented viral genome exchanging RNA segments during co-infection."),
            ("coronavirus_spike_virion", "Coronavirus crown-spike virion", "viruses-microbes", "terracotta", "eukaryotic_virus", {"kind": "retrovirus"}, "star_tr", ["coronavirus", "spike-trimer", "RNA-virus"], "Enveloped positive-sense RNA virus crowned with prominent club-like spikes."),
            ("vlp_virus_like_particle", "Non-infectious virus-like particle (VLP)", "clinical-medical", "sage_teal", "eukaryotic_virus", {"kind": "herpes"}, "shield_tr", ["VLP", "vaccine", "nanoparticle"], "Empty self-assembled viral capsid shell presenting dense vaccine antigens."),
            ("budding_yeast_cerevisiae", "Budding yeast (Saccharomyces cerevisiae)", "viruses-microbes", "muted_ochre", "fungi_archaea", {"kind": "budding_yeast"}, None, ["budding-yeast", "Saccharomyces", "eukaryote"], "Oval mother yeast cell with emerging polar daughter bud, nucleus, and vacuole."),
            ("yeast_surface_display", "Yeast surface protein display", "labware-assays", "slate_blue", "fungi_archaea", {"kind": "budding_yeast"}, "hex_corner", ["yeast-display", "directed-evolution", "library"], "Budding yeast presenting engineered antibody fragments on its cell wall."),
            ("pichia_methylotrophic_yeast", "Methylotrophic yeast expression host", "viruses-microbes", "sage_teal", "fungi_archaea", {"kind": "budding_yeast"}, "plus", ["Komagataella", "Pichia", "recombinant-protein"], "High-secretion budding yeast used in recombinant biologics manufacturing."),
            ("candida_dimorphic_yeast", "Dimorphic pathogenic yeast", "viruses-microbes", "terracotta", "fungi_archaea", {"kind": "budding_yeast"}, "bolt_tr", ["Candida", "mycology", "opportunistic"], "Budding yeast capable of switching to invasive pseudohyphal growth."),
            ("fission_yeast_pombe", "Fission yeast (Schizosaccharomyces pombe)", "viruses-microbes", "slate_blue", "fungi_archaea", {"kind": "fission_yeast"}, "ring_corner", ["fission-yeast", "S-pombe", "cell-cycle"], "Cylindrical yeast dividing symmetrically across a medial septum."),
            ("yeast_mating_shmoo", "Yeast pheromone mating projection", "signaling-arrows", "dusty_plum", "fungi_archaea", {"kind": "budding_yeast"}, "arrow_lr", ["yeast-mating", "GPCR", "pheromone"], "Haploid yeast polarizing toward a mating partner along a pheromone gradient."),
            ("filamentous_fungal_hyphae", "Septate filamentous fungal hyphae", "viruses-microbes", "muted_ochre", "fungi_archaea", {"kind": "hyphae_conidia"}, None, ["hyphae", "mycelium", "Aspergillus"], "Branching septate hyphae crowned by radiating chains of asexual conidia."),
            ("aspergillus_conidiophore", "Aspergillus industrial conidiophore", "viruses-microbes", "sage_teal", "fungi_archaea", {"kind": "hyphae_conidia"}, "plus", ["Aspergillus", "citric-acid", "enzymes"], "Filamentous fungal fruiting head producing dense spore chains."),
            ("penicillium_antibiotic_mold", "Penicillium antibiotic-producing mold", "viruses-microbes", "slate_blue", "fungi_archaea", {"kind": "hyphae_conidia"}, "shield_tr", ["Penicillium", "beta-lactam", "fungi"], "Brush-like conidiophore mold synthesizing secondary metabolite antibiotics."),
            ("mycelium_biomaterial_network", "Engineered mycelium biomaterial web", "labware-assays", "muted_ochre", "fungi_archaea", {"kind": "hyphae_conidia"}, "dash_frame", ["mycelium", "biomaterial", "fungal-biotech"], "Interwoven hyphal network grown into sustainable structural scaffolds."),
            ("neurospora_circadian_mold", "Neurospora crassa model fungus", "viruses-microbes", "terracotta", "fungi_archaea", {"kind": "hyphae_conidia"}, "wave_top", ["Neurospora", "genetics", "circadian"], "Filamentous ascomycete model for genetic recombination and circadian biology."),
            ("archaea_methanogen", "Methanogenic archaeon", "viruses-microbes", "dusty_plum", "fungi_archaea", {"kind": "archaea"}, "hex_corner", ["archaea", "methanogen", "S-layer"], "Hexagonal S-layer enveloped archaeon with polar archaellum producing methane."),
            ("archaea_halophile", "Extreme halophilic archaeon", "viruses-microbes", "terracotta", "fungi_archaea", {"kind": "archaea"}, "star_tr", ["halophile", "bacteriorhodopsin", "extremophile"], "Salt-loving archaeon harnessing light via bacteriorhodopsin proton pumps."),
            ("archaea_hyperthermophile", "Hydrothermal hyperthermophile archaeon", "viruses-microbes", "terracotta", "fungi_archaea", {"kind": "archaea"}, "bolt_tr", ["thermophile", "extremophile", "Taq-Pfu"], "Heat-tolerant archaeon thriving near deep-sea hydrothermal vents."),
            ("archaea_acidophile", "Acidophilic extremophile archaeon", "viruses-microbes", "muted_ochre", "fungi_archaea", {"kind": "archaea"}, "minus", ["acidophile", "Sulfolobus", "extremophile"], "Ether-lipid membrane archaeon stable in strongly acidic hot springs."),
            ("asgard_archaeon_protrusions", "Asgard archaeon eukaryotic ancestor", "viruses-microbes", "sage_teal", "fungi_archaea", {"kind": "archaea"}, "cycle_tr", ["Asgard-archaea", "eukaryogenesis", "evolution"], "Deep-branching archaeon with cytoskeletal homologs bridging prokaryotes and eukaryotes."),
            ("giant_mimivirus_capsid", "Giant nucleocytoplasmic DNA virus", "viruses-microbes", "dusty_plum", "eukaryotic_virus", {"kind": "adenovirus"}, "star_tr", ["giant-virus", "mimivirus", "virology"], "Massive fibril-coated icosahedral DNA virus rivaling bacteria in size."),
            ("viroid_circular_rna", "Circular naked RNA viroid", "dna-rna-crispr", "terracotta", "rna_riboswitch", {"kind": "toehold"}, "cycle_tr", ["viroid", "circular-RNA", "plant-pathogen"], "Protein-free self-complementary rod-like circular infectious RNA."),
            ("prion_amyloid_fibril", "Misfolded prion amyloid template", "proteins-molecules", "terracotta", "bacteriophage", {"kind": "m13"}, "bolt_tr", ["prion", "amyloid", "protein-misfolding"], "Self-templating beta-sheet fibril converting native conformers."),
            ("rna_bacteriophage_ms2", "MS2 icosahedral RNA phage", "viruses-microbes", "sage_teal", "eukaryotic_virus", {"kind": "herpes"}, "wave_top", ["MS2", "RNA-phage", "stem-loop"], "Small icosahedral RNA bacteriophage used in live mRNA imaging tags."),
            ("baculovirus_rod_vector", "Baculovirus rod-shaped insect vector", "viruses-microbes", "slate_blue", "bacteriophage", {"kind": "m13"}, "plus", ["baculovirus", "BEVS", "insect-cells"], "Enveloped rod-shaped DNA virus driving recombinant protein expression in Sf9."),
            ("viral_plaque_assay_dish", "Viral plaque titer assay", "labware-assays", "slate_blue", "plant_organism_crop", {"kind": "callus"}, "dots_3", ["plaque-assay", "PFU", "virology"], "Cell monolayer dish displaying clear lytic zones for viral titration."),
            ("neutralizing_antibody_block", "Antibody viral neutralization block", "cells-immune", "sage_teal", "eukaryotic_virus", {"kind": "retrovirus"}, "shield_tr", ["neutralization", "antibody", "antiviral"], "Enveloped virion surface spikes occluded by neutralizing immune receptors."),
            ("reverse_transcription_step", "Retroviral reverse transcription", "dna-rna-crispr", "dusty_plum", "rna_riboswitch", {"kind": "riboswitch"}, "arrow_lr", ["reverse-transcriptase", "cDNA", "retrovirus"], "Viral RNA template converted into double-stranded proviral DNA."),
            ("viral_budding_egress", "Enveloped virus membrane budding", "receptors-membranes", "terracotta", "bacterial_cell", {"kind": "gram_neg_env"}, "arrow_up", ["viral-budding", "ESCRT", "egress"], "Nascent virion acquiring host lipid envelope while exiting the plasma membrane."),
            ("endosomal_viral_fusion", "pH-triggered endosomal viral fusion", "receptors-membranes", "slate_blue", "eukaryotic_virus", {"kind": "retrovirus"}, "arrow_dn", ["viral-entry", "membrane-fusion", "endosome"], "Acid-activated spike conformational change releasing viral genome into cytosol."),
            ("phage_antibiofilm_depolymerase", "Phage depolymerase biofilm clearance", "viruses-microbes", "sage_teal", "bacteriophage", {"kind": "t7"}, "minus", ["depolymerase", "anti-biofilm", "phage"], "Short-tail phage degrading protective bacterial EPS matrices."),
            ("yeast_artificial_chromosome", "Synthetic yeast chromosome (Sc2.0)", "dna-rna-crispr", "dusty_plum", "fungi_archaea", {"kind": "budding_yeast"}, "dia_corner", ["YAC", "Sc2.0", "synthetic-genomics"], "Engineered budding yeast harboring a redesigned synthetic chromosome."),
            ("fungal_chitin_cell_wall", "Fungal chitin & beta-glucan wall", "receptors-membranes", "muted_ochre", "bacterial_cell", {"kind": "gram_pos_env"}, "dia_corner", ["chitin", "beta-glucan", "antifungal"], "Layered fungal cell wall targeted by echinocandin antifungals."),
            ("virome_metagenomic_pool", "Environmental virome diversity pool", "viruses-microbes", "slate_blue", "bacteriophage", {"kind": "cycle"}, "star_tr", ["virome", "metagenomics", "phage-ecology"], "Diverse viral community cycling genetic information across ecosystems."),
        ],
    ),
    # =========================================================================
    # Batch 114: Invertebrate, Aquatic & Marine Model Organisms (50)
    # =========================================================================
    (
        "eb114_invertebrate_aquatic_models",
        "Invertebrate & Aquatic Model Organisms",
        [
            ("celegans_hermaphrodite", "Caenorhabditis elegans hermaphrodite", "animals-anatomy", "slate_blue", "invertebrate_model", {"kind": "celegans"}, None, ["C-elegans", "nematode", "model-organism"], "Sinusoidal translucent nematode showing muscular pharynx bulb, gonad, and vulva."),
            ("celegans_dauer_larva", "C. elegans stress-resistant dauer", "animals-anatomy", "muted_ochre", "invertebrate_model", {"kind": "celegans"}, "shield_tr", ["dauer", "C-elegans", "aging"], "Arrested long-lived larval stage induced by crowding or starvation."),
            ("celegans_connectome_worm", "C. elegans nervous system connectome", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "celegans"}, "bolt_tr", ["connectome", "neurobiology", "C-elegans"], "Nematode model mapped for complete 302-neuron synaptic circuitry."),
            ("celegans_rnai_feeding", "C. elegans RNAi knockdown assay", "dna-rna-crispr", "sage_teal", "invertebrate_model", {"kind": "celegans"}, "minus", ["RNAi", "C-elegans", "functional-genomics"], "Nematode model undergoing systemic dsRNA-mediated gene silencing."),
            ("drosophila_adult_fly", "Drosophila melanogaster adult fly", "animals-anatomy", "terracotta", "invertebrate_model", {"kind": "drosophila"}, None, ["Drosophila", "fruit-fly", "genetics"], "Dorsal fruit fly silhouette with compound eyes, striped abdomen, and veined wings."),
            ("drosophila_gal4_uas", "Drosophila GAL4/UAS transgenic fly", "dna-rna-crispr", "slate_blue", "invertebrate_model", {"kind": "drosophila"}, "plus", ["GAL4-UAS", "Drosophila", "transgenics"], "Fruit fly model engineered for tissue-specific bipartite gene expression."),
            ("drosophila_imaginal_disc", "Drosophila larval imaginal disc", "animals-anatomy", "dusty_plum", "organoid_3d", {"kind": "brain"}, "ring_corner", ["imaginal-disc", "morphogen", "Drosophila"], "Concentric epithelial sac patterning adult wing and eye morphogenesis."),
            ("drosophila_larva_stage", "Drosophila third-instar larva", "animals-anatomy", "muted_ochre", "bacterial_cell", {"kind": "rod"}, "bar_bottom", ["larva", "Drosophila", "development"], "Segmented feeding-stage fruit fly larva used in neuromuscular assays."),
            ("zebrafish_adult_model", "Danio rerio adult zebrafish", "animals-anatomy", "slate_blue", "aquatic_amphibian_model", {"kind": "zebrafish"}, None, ["zebrafish", "Danio-rerio", "vertebrate-model"], "Streamlined striped zebrafish with dorsal, anal, and forked caudal fins."),
            ("zebrafish_casper_transparent", "Transparent zebrafish imaging line", "animals-anatomy", "sage_teal", "aquatic_amphibian_model", {"kind": "zebrafish"}, "star_tr", ["transparent-zebrafish", "in-vivo-imaging", "oncology"], "Pigment-free adult zebrafish enabling whole-body optical imaging."),
            ("zebrafish_embryo_chorion", "Zebrafish embryo in chorion", "animals-anatomy", "slate_blue", "aquatic_amphibian_model", {"kind": "zf_embryo"}, None, ["zebrafish-embryo", "chorion", "developmental-biology"], "Curled transparent embryo draped over a round yolk sac inside its chorion."),
            ("zebrafish_larva_screening", "Zebrafish high-throughput larval screen", "labware-assays", "sage_teal", "aquatic_amphibian_model", {"kind": "zf_embryo"}, "hex_corner", ["drug-screening", "zebrafish-larva", "toxicology"], "Embryonic zebrafish model formatted for multi-well phenotypic screening."),
            ("zebrafish_fin_regeneration", "Zebrafish caudal fin regeneration", "animals-anatomy", "terracotta", "aquatic_amphibian_model", {"kind": "zebrafish"}, "cycle_tr", ["regeneration", "blastema", "zebrafish"], "Adult zebrafish regenerating amputated fin rays via epimorphic blastema."),
            ("xenopus_laevis_frog", "Xenopus laevis clawed frog", "animals-anatomy", "sage_teal", "aquatic_amphibian_model", {"kind": "xenopus"}, None, ["Xenopus", "amphibian", "developmental-biology"], "Dorsal amphibian silhouette with prominent eyes and webbed hind limbs."),
            ("xenopus_oocyte_injection", "Xenopus oocyte electrophysiology", "cells-immune", "muted_ochre", "aquatic_amphibian_model", {"kind": "zf_embryo"}, "bolt_tr", ["Xenopus-oocyte", "ion-channel", "patch-clamp"], "Large pigmented amphibian oocyte used for heterologous channel expression."),
            ("xenopus_tadpole_model", "Xenopus tadpole metamorphosis", "animals-anatomy", "sage_teal", "aquatic_amphibian_model", {"kind": "zebrafish"}, "arrow_lr", ["tadpole", "Xenopus", "metamorphosis"], "Swimming larval amphibian transitioning under thyroid hormone cues."),
            ("hydra_vulgaris_polyp", "Hydra vulgaris freshwater polyp", "animals-anatomy", "sage_teal", "invertebrate_model", {"kind": "hydra"}, None, ["Hydra", "cnidarian", "regeneration"], "Tubular cnidarian column anchored by a basal disc with six waving tentacles."),
            ("hydra_head_organizer", "Hydra Wnt head organizer", "signaling-arrows", "terracotta", "invertebrate_model", {"kind": "hydra"}, "arrow_up", ["Wnt-organizer", "Hydra", "patterning"], "Apical hypostome organizer governing axial polarity and regeneration."),
            ("planarian_regeneration", "Planarian flatworm regeneration", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "planarian"}, None, ["planarian", "Schmidtea", "neoblast", "regeneration"], "Auricle-headed flatworm with twin eyespots and dashed regeneration cut planes."),
            ("planarian_neoblast_stem", "Planarian pluripotent neoblast pool", "cells-immune", "sage_teal", "invertebrate_model", {"kind": "planarian"}, "dots_3", ["neoblast", "stem-cells", "planarian"], "Whole-body pluripotent stem cells restoring any missing body fragment."),
            ("sea_urchin_embryo", "Sea urchin radial echinoderm", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "urchin"}, None, ["sea-urchin", "Strongylocentrotus", "gene-regulatory-network"], "Spiny radial echinoderm model of embryonic gene regulatory networks."),
            ("sea_urchin_grn_cleavage", "Sea urchin early cleavage blastula", "cells-immune", "slate_blue", "invertebrate_model", {"kind": "urchin"}, "cycle_tr", ["blastula", "sea-urchin", "cleavage"], "Radial embryonic cleavage stage mapping endomesoderm specification."),
            ("squid_giant_axon", "Cephalopod squid giant axon", "animals-anatomy", "slate_blue", "probe_pump_sensor", {"kind": "probe"}, "bolt_tr", ["squid-giant-axon", "action-potential", "neuroscience"], "Classic millimeter-scale axon model of Hodgkin-Huxley nerve conduction."),
            ("honeybee_apis_model", "Honeybee (Apis mellifera) pollinator", "animals-anatomy", "muted_ochre", "invertebrate_model", {"kind": "drosophila"}, "hex_corner", ["honeybee", "eusocial", "neuroethology"], "Social insect model for epigenetics, learning, and waggle-dance communication."),
            ("mosquito_disease_vector", "Anopheles / Aedes mosquito vector", "animals-anatomy", "terracotta", "invertebrate_model", {"kind": "drosophila"}, "bolt_tr", ["mosquito", "malaria-vector", "gene-drive"], "Dipteran insect vector studied for arbovirus transmission and gene drives."),
            ("gene_drive_mosquito", "CRISPR gene-drive insect control", "dna-rna-crispr", "dusty_plum", "invertebrate_model", {"kind": "drosophila"}, "cycle_tr", ["gene-drive", "CRISPR", "vector-control"], "Super-Mendelian homing endonuclease drive suppressing disease vectors."),
            ("coral_polyp_symbiosis", "Reef-building coral polyp", "animals-anatomy", "terracotta", "invertebrate_model", {"kind": "hydra"}, "dots_3", ["coral", "zooxanthellae", "marine-biology"], "Cnidarian coral polyp hosting photosynthetic dinoflagellate symbionts."),
            ("coral_bleaching_stress", "Thermal coral bleaching response", "animals-anatomy", "lab_graphite", "invertebrate_model", {"kind": "hydra"}, "minus", ["coral-bleaching", "climate-stress", "symbiosis"], "Heat-stressed coral polyp expelling its algal endosymbionts."),
            ("pennate_diatom_frustule", "Pennate diatom silica frustule", "viruses-microbes", "sage_teal", "invertebrate_model", {"kind": "diatom"}, None, ["diatom", "silica-frustule", "phytoplankton"], "Ribbed biomineralized silica shell of a photosynthetic marine diatom."),
            ("centric_diatom_microalgae", "Marine microalgae carbon sink", "viruses-microbes", "slate_blue", "invertebrate_model", {"kind": "diatom"}, "arrow_dn", ["microalgae", "carbon-sequestration", "diatom"], "Photosynthetic phytoplankton driving oceanic primary productivity."),
            ("chlamydomonas_flagellate", "Chlamydomonas green microalga", "viruses-microbes", "sage_teal", "bacterial_cell", {"kind": "rod"}, "star_tr", ["Chlamydomonas", "cilia", "optogenetics"], "Biflagellated unicellular alga model for cilia and channelrhodopsin discovery."),
            ("medaka_fish_model", "Japanese medaka (Oryzias latipes)", "animals-anatomy", "muted_ochre", "aquatic_amphibian_model", {"kind": "zebrafish"}, "ring_corner", ["medaka", "teleost", "genetics"], "Compact inbred teleost fish model for sex determination and genetics."),
            ("killifish_aging_model", "African turquoise killifish", "animals-anatomy", "terracotta", "aquatic_amphibian_model", {"kind": "zebrafish"}, "arrow_up", ["killifish", "Nothobranchius", "aging-model"], "Short-lived vertebrate model accelerating longitudinal aging research."),
            ("lamprey_jawless_vertebrate", "Sea lamprey jawless vertebrate", "animals-anatomy", "lab_graphite", "invertebrate_model", {"kind": "celegans"}, "arrow_lr", ["lamprey", "evo-devo", "spinal-cord"], "Basal vertebrate model for adaptive immunity evolution and spinal regeneration."),
            ("ciona_tunicate_chordate", "Ciona intestinalis sea squirt", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "hydra"}, "ring_bl", ["Ciona", "tunicate", "chordate"], "Invertebrate chordate with compact genome for cardiopharyngeal development."),
            ("tardigrade_cryptobiosis", "Tardigrade extremotolerant water bear", "animals-anatomy", "lab_graphite", "invertebrate_model", {"kind": "planarian"}, "shield_tr", ["tardigrade", "anhydrobiosis", "Dsup"], "Microscopic extremophile surviving desiccation and ionizing radiation."),
            ("rotifer_aquatic_model", "Bdelloid rotifer aquatic model", "animals-anatomy", "slate_blue", "invertebrate_model", {"kind": "planarian"}, "cycle_tr", ["rotifer", "horizontal-gene-transfer", "aging"], "Microscopic freshwater invertebrate studied for DNA repair and aging."),
            ("starfish_oocyte_meiosis", "Starfish oocyte meiotic maturation", "cells-immune", "terracotta", "invertebrate_model", {"kind": "urchin"}, "plus", ["starfish", "meiosis", "cytoskeleton"], "Echinoderm model for spindle assembly and actin-driven cytokinesis."),
            ("aplysia_synaptic_plasticity", "Aplysia sea slug neurobiology", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "celegans"}, "wave_top", ["Aplysia", "memory", "synaptic-plasticity"], "Marine mollusk model with large identified neurons for memory circuits."),
            ("octopus_cephalopod_brain", "Cephalopod RNA-editing neural model", "animals-anatomy", "dusty_plum", "invertebrate_model", {"kind": "urchin"}, "bolt_tr", ["cephalopod", "octopus", "RNA-editing"], "Complex invertebrate nervous system exhibiting extensive A-to-I RNA editing."),
            ("silkworm_bombyx_silk", "Bombyx mori silkworm fibroin", "animals-anatomy", "muted_ochre", "invertebrate_model", {"kind": "celegans"}, "hex_corner", ["silkworm", "fibroin", "biomaterial"], "Lepidopteran model producing high-tensile silk biopolymers."),
            ("tribolium_flour_beetle", "Tribolium castaneum beetle model", "animals-anatomy", "terracotta", "invertebrate_model", {"kind": "drosophila"}, "sq_corner", ["Tribolium", "evo-devo", "segmentation"], "Short-germband insect model complementing Drosophila embryogenesis."),
            ("daphnia_ecotoxicology", "Daphnia magna water flea", "animals-anatomy", "slate_blue", "invertebrate_model", {"kind": "drosophila"}, "dia_corner", ["Daphnia", "ecotoxicology", "phenotypic-plasticity"], "Translucent crustacean benchmark for freshwater toxicology and epigenetics."),
            ("nematostella_anemone", "Nematostella starlet sea anemone", "animals-anatomy", "terracotta", "invertebrate_model", {"kind": "hydra"}, "star_tr", ["Nematostella", "cnidarian", "evo-devo"], "Estuarine cnidarian model for bilaterian-cnidarian body-plan evolution."),
            ("sponge_porifera_choanocyte", "Porifera marine sponge model", "animals-anatomy", "muted_ochre", "organoid_3d", {"kind": "tubuloid"}, "dots_2", ["Porifera", "sponge", "early-metazoan"], "Basal metazoan illuminating origins of animal multicellularity."),
            ("tetrahymena_ciliate", "Tetrahymena thermophila ciliate", "viruses-microbes", "slate_blue", "invertebrate_model", {"kind": "diatom"}, "wave_top", ["Tetrahymena", "telomerase", "ribozyme"], "Ciliated protozoan where telomerase and self-splicing RNA were discovered."),
            ("dictyostelium_slime_mold", "Dictyostelium social amoeba", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "intestinal"}, "arrow_up", ["Dictyostelium", "chemotaxis", "cAMP"], "Social amoeba transitioning from single cells into a multicellular slug."),
            ("volvox_colonial_alga", "Volvox multicellular green alga", "cells-immune", "sage_teal", "organoid_3d", {"kind": "brain"}, "dots_3", ["Volvox", "multicellularity", "germline-soma"], "Spherical algal colony separating flagellated soma from reproductive gonidia."),
            ("zebrafish_heart_regeneration", "Zebrafish cardiomyocyte regeneration", "animals-anatomy", "terracotta", "aquatic_amphibian_model", {"kind": "zebrafish"}, "plus", ["heart-regeneration", "cardiomyocyte", "zebrafish"], "Adult zebrafish restoring ventricular myocardium after resection."),
            ("marine_kelp_macroalgae", "Macroalgae kelp biorefinery model", "animals-anatomy", "sage_teal", "plant_organism_crop", {"kind": "grain_spike"}, "wave_top", ["macroalgae", "kelp", "blue-biotech"], "Fast-growing marine brown algae cultivated for alginate and biofuels."),
        ],
    ),
    # =========================================================================
    # Batch 115: Vertebrate Preclinical Models (50)
    # =========================================================================
    (
        "eb115_vertebrate_preclinical_models",
        "Vertebrate Preclinical Models",
        [
            ("lab_mouse_wildtype", "Laboratory mouse (Mus musculus)", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "mouse", "tissue": True}, None, ["mouse", "Mus-musculus", "preclinical"], "Side-profile laboratory mouse silhouette with rounded ear and curved tail."),
            ("mouse_c57bl6_strain", "Inbred C57BL/6-like mouse strain", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "mouse", "cue": "ear_tag"}, None, ["inbred-mouse", "immunology", "strain"], "Laboratory mouse identified with a numbered ear tag for longitudinal cohorts."),
            ("mouse_gemm_transgenic", "Genetically engineered mouse (GEMM)", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "mouse", "cue": "gene"}, None, ["GEMM", "knockout", "Cre-lox"], "Laboratory mouse paired with a double-helix icon denoting germline editing."),
            ("mouse_pdx_xenograft", "Patient-derived xenograft (PDX) mouse", "animals-anatomy", "terracotta", "mammalian_model", {"species": "mouse", "cue": "tumor", "tissue": True}, None, ["PDX", "xenograft", "oncology"], "Immunodeficient mouse bearing a subcutaneous flank tumor graft."),
            ("mouse_humanized_immune", "Humanized immune-system mouse", "animals-anatomy", "dusty_plum", "mammalian_model", {"species": "mouse", "cue": "humanized", "tissue": True}, None, ["humanized-mouse", "CD34", "immuno-oncology"], "Mouse engrafted with human hematopoietic cells indicated by a human-silhouette badge."),
            ("mouse_iv_dosing", "Murine intravenous / IP dosing", "clinical-medical", "sage_teal", "mammalian_model", {"species": "mouse", "cue": "syringe"}, None, ["PK-PD", "dosing", "preclinical"], "Preclinical mouse receiving controlled parenteral compound administration."),
            ("mouse_syngeneic_tumor", "Syngeneic immunocompetent tumor model", "animals-anatomy", "terracotta", "mammalian_model", {"species": "mouse", "cue": "tumor"}, "shield_tr", ["syngeneic", "immuno-oncology", "checkpoint"], "Immunocompetent mouse bearing a matched murine tumor for IO therapy testing."),
            ("mouse_orthotopic_graft", "Orthotopic organ-site tumor mouse", "animals-anatomy", "dusty_plum", "mammalian_model", {"species": "mouse", "cue": "tumor"}, "ring_corner", ["orthotopic", "metastasis", "oncology"], "Mouse carrying a tumor implanted directly in its native organ microenvironment."),
            ("mouse_germ_free_gnotobiotic", "Germ-free / gnotobiotic mouse", "animals-anatomy", "sage_teal", "mammalian_model", {"species": "mouse", "tissue": True}, "dash_frame", ["germ-free", "gnotobiotic", "microbiome"], "Microbiome-controlled mouse housed inside a sterile barrier frame."),
            ("mouse_metabolic_obese", "Diet-induced metabolic mouse model", "animals-anatomy", "muted_ochre", "mammalian_model", {"species": "mouse", "tissue": True}, "plus", ["DIO", "MASLD", "metabolism"], "Preclinical rodent model for obesity, diabetes, and steatotic liver disease."),
            ("lab_rat_model", "Laboratory rat (Rattus norvegicus)", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "rat", "tissue": True}, None, ["rat", "toxicology", "pharmacology"], "Elongated rodent silhouette with longer tail used in PK/PD and toxicology."),
            ("rat_neuroscience_model", "Rat behavioral neuroscience model", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "rat", "cue": "ear_tag"}, "bolt_tr", ["rat", "electrophysiology", "cognition"], "Rat model instrumented for spatial memory and systems neuroscience."),
            ("rat_tox_safety_study", "Rat GLP safety toxicology study", "clinical-medical", "terracotta", "mammalian_model", {"species": "rat", "cue": "syringe"}, "shield_tr", ["GLP-tox", "safety-pharmacology", "rat"], "Preclinical rat cohort undergoing repeat-dose safety assessment."),
            ("syrian_hamster_model", "Syrian golden hamster model", "animals-anatomy", "muted_ochre", "mammalian_model", {"species": "hamster", "tissue": True}, None, ["hamster", "respiratory-virus", "preclinical"], "Compact short-tailed hamster model for respiratory viral pathogenesis."),
            ("hamster_viral_challenge", "Hamster respiratory challenge model", "clinical-medical", "terracotta", "mammalian_model", {"species": "hamster", "cue": "syringe"}, "wave_top", ["hamster", "vaccine-challenge", "virology"], "Golden hamster model evaluating mucosal vaccine efficacy."),
            ("guinea_pig_model", "Guinea pig (Cavia porcellus) model", "animals-anatomy", "muted_ochre", "mammalian_model", {"species": "guinea_pig", "tissue": True}, "dots_2", ["guinea-pig", "immunology", "auditory"], "Tailless caviomorph rodent used in airway hypersensitivity and hearing research."),
            ("guinea_pig_tb_vaccine", "Guinea pig pulmonary immunity model", "clinical-medical", "sage_teal", "mammalian_model", {"species": "guinea_pig"}, "shield_tr", ["guinea-pig", "tuberculosis", "granuloma"], "Preclinical model recapitulating human-like pulmonary granulomas."),
            ("rabbit_preclinical_model", "New Zealand White rabbit model", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "rabbit", "tissue": True}, None, ["rabbit", "antibody-production", "ophthalmology"], "Long-eared lagomorph silhouette with cotton tail for ocular and antibody studies."),
            ("rabbit_polyclonal_immunization", "Rabbit polyclonal antibody immunization", "clinical-medical", "slate_blue", "mammalian_model", {"species": "rabbit", "cue": "syringe"}, None, ["polyclonal-Ab", "immunization", "rabbit"], "Rabbit model immunized to generate high-affinity diagnostic antibodies."),
            ("rabbit_ocular_pk", "Rabbit intravitreal ocular model", "clinical-medical", "sage_teal", "mammalian_model", {"species": "rabbit"}, "ring_corner", ["ophthalmology", "ocular-PK", "rabbit"], "Rabbit eye model matching human vitreal volume for retinal biologics."),
            ("ferret_respiratory_model", "Ferret (Mustela putorius furo) model", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "ferret", "tissue": True}, None, ["ferret", "influenza", "transmission"], "Elongated mustelid silhouette gold-standard for respiratory droplet transmission."),
            ("ferret_vaccine_efficacy", "Ferret aerosol transmission assay", "clinical-medical", "terracotta", "mammalian_model", {"species": "ferret", "cue": "syringe"}, "wave_top", ["ferret", "aerosol", "virology"], "Preclinical ferret model testing antiviral and universal flu vaccines."),
            ("pig_minipig_model", "Porcine / minipig translational model", "animals-anatomy", "terracotta", "mammalian_model", {"species": "pig", "tissue": True}, None, ["minipig", "porcine", "translational"], "Stout porcine silhouette with squared snout for dermal, cardiac, and surgical models."),
            ("minipig_cardiovascular", "Minipig cardiovascular stent model", "clinical-medical", "terracotta", "mammalian_model", {"species": "pig"}, "bolt_tr", ["porcine-heart", "medical-device", "cardiology"], "Porcine model matching human coronary anatomy for device testing."),
            ("pig_xenotransplantation", "Gene-edited xenotransplantation pig", "dna-rna-crispr", "slate_blue", "mammalian_model", {"species": "pig", "cue": "gene"}, None, ["xenotransplantation", "CRISPR-pig", "organ-donor"], "Multi-gene edited porcine donor eliminating xenoantigens and PERVs."),
            ("minipig_dermal_pk", "Minipig transdermal delivery model", "clinical-medical", "muted_ochre", "mammalian_model", {"species": "pig", "cue": "syringe"}, "bar_bottom", ["dermal-PK", "minipig", "formulation"], "Porcine skin model closely mirroring human epidermal barrier thickness."),
            ("nhp_primate_silhouette", "Non-human primate (NHP) model", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "nhp", "tissue": True}, None, ["NHP", "macaque", "translational"], "Clean upright non-human primate silhouette for late-stage translational studies."),
            ("nhp_vaccine_immunogenicity", "NHP translational vaccine cohort", "clinical-medical", "sage_teal", "mammalian_model", {"species": "nhp", "cue": "syringe"}, None, ["NHP", "immunogenicity", "IND-enabling"], "IND-enabling primate cohort measuring neutralizing titers and T-cell memory."),
            ("nhp_cns_gene_therapy", "NHP CNS viral-vector biodistribution", "clinical-medical", "dusty_plum", "mammalian_model", {"species": "nhp", "cue": "gene"}, None, ["NHP", "AAV-CNS", "biodistribution"], "Primate translational model assessing blood-brain barrier vector tropism."),
            ("nhp_pk_safety_tox", "NHP biologics PK/PD safety model", "clinical-medical", "slate_blue", "mammalian_model", {"species": "nhp"}, "shield_tr", ["NHP", "mAb-PK", "safety"], "Cross-reactive primate species for monoclonal antibody safety pharmacology."),
            ("chick_embryo_egg", "Avian chick embryo developmental model", "animals-anatomy", "muted_ochre", "aquatic_amphibian_model", {"kind": "chick", "tissue": True}, None, ["chick-embryo", "Gallus", "developmental-biology"], "Ovate egg housing an embryo surrounded by radiating chorioallantoic vessels."),
            ("chick_cam_angiogenesis", "Chick CAM angiogenesis assay", "labware-assays", "terracotta", "aquatic_amphibian_model", {"kind": "chick"}, "plus", ["CAM-assay", "angiogenesis", "vascular"], "Chorioallantoic membrane vascular bed assaying pro- or anti-angiogenic agents."),
            ("naked_mole_rat_model", "Naked mole rat (Heterocephalus glaber)", "animals-anatomy", "terracotta", "mammalian_model", {"species": "mole_rat", "tissue": True}, "shield_tr", ["naked-mole-rat", "longevity", "cancer-resistance"], "Subterranean eusocial rodent model of extreme longevity and hypoxia tolerance."),
            ("bat_immunology_model", "Bat (Chiroptera) viral-tolerance model", "animals-anatomy", "dusty_plum", "mammalian_model", {"species": "bat"}, None, ["bat-immunology", "interferon", "zoonosis"], "Spread-winged bat silhouette representing dampened inflammasome viral tolerance."),
            ("bat_echolocation_neuro", "Bat echolocation auditory model", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "bat"}, "wave_top", ["echolocation", "bat", "auditory-cortex"], "Mammalian neuroethology model of ultrasonic biosonar processing."),
            ("axolotl_limb_regeneration", "Axolotl (Ambystoma mexicanum) regeneration", "animals-anatomy", "terracotta", "aquatic_amphibian_model", {"kind": "axolotl"}, None, ["axolotl", "limb-regeneration", "blastema"], "Neotenic salamander with three pairs of feathery external gills and regenerating limb."),
            ("axolotl_spinal_repair", "Axolotl scar-free spinal cord repair", "animals-anatomy", "sage_teal", "aquatic_amphibian_model", {"kind": "axolotl"}, "plus", ["axolotl", "spinal-cord", "scarless-healing"], "Urodele amphibian achieving complete functional CNS regeneration."),
            ("mouse_crispr_knockin", "CRISPR knock-in reporter mouse", "dna-rna-crispr", "sage_teal", "mammalian_model", {"species": "mouse", "cue": "gene"}, "star_tr", ["knock-in", "GFP-reporter", "mouse"], "Transgenic mouse carrying a targeted fluorescent lineage-tracing allele."),
            ("mouse_car_t_efficacy", "CAR-T xenograft efficacy mouse", "clinical-medical", "dusty_plum", "mammalian_model", {"species": "mouse", "cue": "tumor"}, "bolt_tr", ["CAR-T", "NSG-mouse", "efficacy"], "Tumor-bearing immunodeficient mouse treated with adoptive T-cell therapy."),
            ("mouse_in_vivo_bioluminescence", "Murine bioluminescence IVIS imaging", "labware-assays", "muted_ochre", "mammalian_model", {"species": "mouse", "cue": "tumor"}, "star_tr", ["bioluminescence", "luciferase", "in-vivo-imaging"], "Longitudinal optical tracking of luciferase-labeled tumor burden in mice."),
            ("mouse_aging_senescence", "Aged mouse geroscience cohort", "animals-anatomy", "lab_graphite", "mammalian_model", {"species": "mouse", "cue": "ear_tag"}, "cycle_tr", ["aging", "senolytics", "healthspan"], "Naturally aged murine cohort evaluating senolytic and longevity interventions."),
            ("mouse_behavioral_maze", "Murine cognitive behavior model", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "mouse"}, "arrow_lr", ["behavior", "neurodegeneration", "mouse"], "Preclinical mouse evaluated for spatial learning and motor coordination."),
            ("rat_cardiac_ischemia", "Rat cardiovascular physiology model", "animals-anatomy", "terracotta", "mammalian_model", {"species": "rat"}, "wave_top", ["cardiovascular", "hypertension", "rat"], "Rodent model for blood pressure telemetry and myocardial remodeling."),
            ("rat_microdialysis_pk", "Rat CNS microdialysis PK model", "labware-assays", "sage_teal", "mammalian_model", {"species": "rat", "cue": "syringe"}, "dots_2", ["microdialysis", "BBB", "neuropharmacology"], "Awake rat model sampling extracellular brain interstitial drug concentrations."),
            ("rabbit_atherosclerosis", "Rabbit lipid & atherosclerosis model", "animals-anatomy", "muted_ochre", "mammalian_model", {"species": "rabbit"}, "hex_corner", ["atherosclerosis", "lipoprotein", "rabbit"], "Translational lagomorph model with human-like CETP lipoprotein metabolism."),
            ("pig_wound_healing", "Porcine full-thickness wound model", "clinical-medical", "sage_teal", "mammalian_model", {"species": "pig"}, "plus", ["wound-healing", "biomaterials", "porcine"], "Translational skin healing model for regenerative dressings and cell therapies."),
            ("nhp_retinal_gene_therapy", "NHP foveal retinal gene therapy", "clinical-medical", "muted_ochre", "mammalian_model", {"species": "nhp"}, "star_tr", ["fovea", "ophthalmology", "NHP"], "Primate model uniquely possessing a human-like macula and fovea."),
            ("spiny_mouse_regeneration", "Spiny mouse (Acomys) scarless healing", "animals-anatomy", "sage_teal", "mammalian_model", {"species": "mouse"}, "cycle_tr", ["Acomys", "spiny-mouse", "regeneration"], "Mammalian model regenerating full-thickness skin and ear cartilage without scarring."),
            ("ground_squirrel_hibernation", "Hibernating mammal torpor model", "animals-anatomy", "slate_blue", "mammalian_model", {"species": "hamster"}, "minus", ["hibernation", "torpor", "neuroprotection"], "Mammalian model resisting ischemia-reperfusion injury during metabolic torpor."),
            ("zebrafish_xenograft_pdx", "Zebrafish larval PDX avatar", "clinical-medical", "terracotta", "aquatic_amphibian_model", {"kind": "zf_embryo"}, "dia_corner", ["zPDX", "precision-oncology", "zebrafish"], "Rapid patient-tumor engraftment in transparent zebrafish embryos."),
        ],
    ),
    # =========================================================================
    # Batch 116: Organoids, Microphysiological Systems & Bioprinting (50)
    # =========================================================================
    (
        "eb116_organoids_microphysiological",
        "Organoids, Organ-on-Chip & 3D Bioprinting",
        [
            ("cerebral_brain_organoid", "Cerebral / brain organoid", "cells-immune", "dusty_plum", "organoid_3d", {"kind": "brain"}, None, ["brain-organoid", "neurodevelopment", "rosette"], "Lobed neural organoid containing three polarized cortical rosettes and ventricles."),
            ("forebrain_cortical_organoid", "Guided dorsal cortical organoid", "cells-immune", "slate_blue", "organoid_3d", {"kind": "brain"}, "arrow_up", ["cortical-organoid", "iPSC", "layering"], "Patterned forebrain organoid recapitulating laminated cortical progenitor zones."),
            ("midbrain_dopaminergic_organoid", "Midbrain dopaminergic organoid", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "brain"}, "dots_2", ["midbrain-organoid", "Parkinson", "dopamine"], "Ventral midbrain organoid enriched in neuromelanin-producing dopaminergic neurons."),
            ("cortical_striatal_assembloid", "Cortical-striatal neural assembloid", "cells-immune", "dusty_plum", "organoid_3d", {"kind": "assembloid"}, None, ["assembloid", "circuit-modeling", "brain-organoid"], "Two fused regional brain organoids connected by migrating interneuron axons."),
            ("neuromuscular_assembloid", "Spinal-skeletal neuromuscular assembloid", "cells-immune", "terracotta", "organoid_3d", {"kind": "assembloid"}, "bolt_tr", ["assembloid", "NMJ", "motor-neuron"], "Fused spinal motor-neuron organoid innervating contractile skeletal muscle."),
            ("liver_hepatic_organoid", "Hepatic / liver organoid", "cells-immune", "terracotta", "organoid_3d", {"kind": "tumoroid"}, None, ["liver-organoid", "hepatocyte", "bile-canaliculi"], "3D hepatic spheroid with polarized hepatocyte cords and sinusoidal sprouts."),
            ("cholangiocyte_duct_organoid", "Biliary cholangiocyte organoid", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "tubuloid"}, "ring_corner", ["cholangiocyte", "bile-duct", "liver-organoid"], "Cystic branching biliary epithelium modeling cholestatic liver disease."),
            ("kidney_tubuloid", "Renal kidney tubuloid", "cells-immune", "slate_blue", "organoid_3d", {"kind": "tubuloid"}, None, ["kidney-organoid", "tubuloid", "nephron"], "Convoluted tubular renal organoid with polarized lumenal epithelial rings."),
            ("nephron_glomerulus_organoid", "iPSC nephron-glomerulus organoid", "cells-immune", "dusty_plum", "organoid_3d", {"kind": "tubuloid"}, "plus", ["nephron", "podocyte", "kidney-organoid"], "Segmented kidney organoid pairing podocyte clusters with proximal tubules."),
            ("lung_airway_organoid", "Lung / bronchioalveolar airway organoid", "cells-immune", "sage_teal", "organoid_3d", {"kind": "tubuloid"}, "wave_top", ["lung-organoid", "airway", "ciliated"], "Branching respiratory organoid lined with ciliated and club epithelial cells."),
            ("alveolar_pneumocyte_organoid", "Alveolar type-II lung organoid", "cells-immune", "slate_blue", "organoid_3d", {"kind": "intestinal"}, "dots_2", ["alveolar-organoid", "AT2", "surfactant"], "Saccular distal lung organoid secreting pulmonary surfactant."),
            ("intestinal_crypt_organoid", "Intestinal crypt-villus organoid", "cells-immune", "sage_teal", "organoid_3d", {"kind": "intestinal"}, None, ["intestinal-organoid", "Lgr5", "crypt-villus"], "Central lumen surrounded by six budding Lgr5+ stem-cell crypt domains."),
            ("colon_colorectal_organoid", "Colonic / colonoid organoid", "cells-immune", "terracotta", "organoid_3d", {"kind": "intestinal"}, "ring_corner", ["colonoid", "IBD", "colorectal"], "Budding colonic epithelial organoid modeling mucosal barrier and CRC."),
            ("gastric_fundic_organoid", "Gastric stomach organoid", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "intestinal"}, "arrow_dn", ["gastric-organoid", "parietal", "mucus"], "Glandular stomach organoid modeling acid secretion and H. pylori infection."),
            ("pancreatic_ductal_organoid", "Pancreatic ductal organoid", "cells-immune", "dusty_plum", "organoid_3d", {"kind": "tubuloid"}, "hex_corner", ["pancreatic-organoid", "PDAC", "ductal"], "Branching pancreatic ductal epithelium for oncology and cystic fibrosis assays."),
            ("pancreatic_islet_organoid", "Insulin-secreting islet organoid", "cells-immune", "sage_teal", "organoid_3d", {"kind": "brain"}, "plus", ["islet-organoid", "beta-cell", "diabetes"], "Endocrine pseudo-islet clusters secreting glucose-responsive insulin."),
            ("cardiac_gastruloid", "Self-organizing cardiac gastruloid", "cells-immune", "terracotta", "organoid_3d", {"kind": "assembloid"}, "wave_top", ["cardiac-organoid", "gastruloid", "cardiomyocyte"], "Spontaneously contracting multi-chambered cardiac organoid."),
            ("embryoid_gastruloid", "Axial-elongating embryoid gastruloid", "cells-immune", "slate_blue", "organoid_3d", {"kind": "assembloid"}, "arrow_lr", ["gastruloid", "symmetry-breaking", "stem-cell"], "Stem-cell aggregate breaking symmetry along an anteroposterior axis."),
            ("vascularized_tumoroid", "Vascularized patient-derived tumoroid", "cells-immune", "terracotta", "organoid_3d", {"kind": "tumoroid"}, "bolt_tr", ["tumoroid", "angiogenesis", "precision-oncology"], "3D tumor organoid infiltrated by perfusable endothelial capillary sprouts."),
            ("immune_tumoroid_coculture", "Tumoroid-T cell co-culture assay", "cells-immune", "dusty_plum", "organoid_3d", {"kind": "tumoroid"}, "shield_tr", ["immuno-oncology", "tumoroid", "T-cell-killing"], "Patient tumoroid engaged by infiltrating cytotoxic lymphocytes."),
            ("retinal_optic_cup_organoid", "Laminated retinal cup organoid", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "brain"}, "star_tr", ["retinal-organoid", "photoreceptor", "optic-cup"], "Stratified optic-cup organoid differentiating rod and cone photoreceptors."),
            ("skin_hair_follicle_organoid", "Stratified skin organoid", "cells-immune", "muted_ochre", "organoid_3d", {"kind": "intestinal"}, "wave_top", ["skin-organoid", "epidermis", "hair-follicle"], "Cystic dermal-epidermal organoid generating de novo hair appendages."),
            ("blood_vessel_organoid", "Human blood vessel organoid", "cells-immune", "terracotta", "organoid_3d", {"kind": "tumoroid"}, "cycle_tr", ["vascular-organoid", "pericyte", "endothelium"], "Self-assembled capillary network wrapped by mural pericytes and basement membrane."),
            ("lung_on_chip", "Breathing lung-on-chip (MPS)", "labware-assays", "sage_teal", "organ_on_chip", {"kind": "dual_channel"}, None, ["lung-on-chip", "alveolar-capillary", "MPS"], "Dual-channel microfluidic chip with porous membrane separating epithelium and endothelium."),
            ("gut_on_chip", "Peristaltic gut-on-chip", "labware-assays", "muted_ochre", "organ_on_chip", {"kind": "dual_channel"}, "wave_top", ["gut-on-chip", "microbiome", "peristalsis"], "Microfluidic intestinal barrier chip subjected to cyclic fluid shear and stretch."),
            ("liver_on_chip", "Perfused liver sinusoid-on-chip", "labware-assays", "terracotta", "organ_on_chip", {"kind": "dual_channel"}, "hex_corner", ["liver-on-chip", "DILI", "hepatotoxicity"], "Vascularized hepatic sinusoid chip predicting drug-induced liver injury."),
            ("bbb_neurovascular_chip", "Blood-brain barrier (BBB) on-chip", "labware-assays", "dusty_plum", "organ_on_chip", {"kind": "dual_channel"}, "shield_tr", ["BBB-chip", "neurovascular", "CNS-delivery"], "Endothelial-astrocyte-pericyte microfluidic barrier measuring CNS drug permeability."),
            ("kidney_proximal_tubule_chip", "Kidney proximal tubule-on-chip", "labware-assays", "slate_blue", "organ_on_chip", {"kind": "dual_channel"}, "arrow_dn", ["kidney-chip", "nephrotoxicity", "filtration"], "Shear-perfused renal tubular chip quantifying reabsorption and nephrotoxicity."),
            ("heart_on_chip_contractile", "Electromechanical heart-on-chip", "labware-assays", "terracotta", "organ_on_chip", {"kind": "dual_channel"}, "bolt_tr", ["heart-on-chip", "cardiotoxicity", "contractility"], "Aligned engineered myocardium chip measuring pacing and contractile force."),
            ("tumor_microenvironment_chip", "Tumor-on-chip extravasation model", "labware-assays", "dusty_plum", "organ_on_chip", {"kind": "dual_channel"}, "dots_3", ["tumor-on-chip", "metastasis", "TME"], "Microfluidic vascular channel modeling circulating tumor cell intravasation."),
            ("bone_marrow_on_chip", "Hematopoietic bone marrow-on-chip", "labware-assays", "terracotta", "organ_on_chip", {"kind": "dual_channel"}, "plus", ["bone-marrow-chip", "hematopoiesis", "myelotoxicity"], "3D stromal niche chip sustaining human hematopoiesis under perfusion."),
            ("placenta_barrier_chip", "Maternal-fetal placenta-on-chip", "labware-assays", "dusty_plum", "organ_on_chip", {"kind": "dual_channel"}, "split_v", ["placenta-chip", "trophoblast", "barrier"], "Dual-flow trophoblast-endothelial chip modeling transplacental drug transfer."),
            ("multi_organ_body_on_chip", "Multi-organ body-on-chip system", "labware-assays", "slate_blue", "organ_on_chip", {"kind": "multi_organ"}, None, ["body-on-chip", "multi-organ", "PBPK"], "Three fluidically linked organ wells modeling systemic absorption and metabolism."),
            ("gut_liver_axis_chip", "Gut-liver axis coupled MPS", "labware-assays", "sage_teal", "organ_on_chip", {"kind": "multi_organ"}, "arrow_lr", ["gut-liver-axis", "first-pass", "MPS"], "Serially connected intestinal and hepatic compartments modeling first-pass clearance."),
            ("immune_lymph_node_chip", "Lymphoid follicle-on-chip", "cells-immune", "dusty_plum", "organ_on_chip", {"kind": "multi_organ"}, "shield_tr", ["lymph-node-chip", "germinal-center", "vaccine"], "Perfused immune chip forming ectopic germinal centers for vaccine testing."),
            ("transwell_barrier_insert", "Air-liquid interface (ALI) transwell", "labware-assays", "slate_blue", "organ_on_chip", {"kind": "transwell"}, None, ["transwell", "ALI", "TEER"], "Suspended porous-membrane cell culture insert separating apical and basolateral media."),
            ("teer_barrier_sensor", "TEER transepithelial resistance assay", "labware-assays", "muted_ochre", "organ_on_chip", {"kind": "transwell"}, "bolt_tr", ["TEER", "tight-junctions", "barrier-integrity"], "Transwell epithelial monolayer monitored electrically for tight-junction integrity."),
            ("bioprinter_extrusion_nozzle", "3D bioprinter extrusion nozzle", "labware-assays", "slate_blue", "bioprinter_scaffold", {"kind": "extrusion"}, None, ["3D-bioprinting", "extrusion", "bioink"], "Pneumatic printhead nozzle depositing stacked cell-laden hydrogel filaments."),
            ("coaxial_vascular_bioprinting", "Coaxial core-shell vascular bioprinter", "labware-assays", "terracotta", "bioprinter_scaffold", {"kind": "extrusion"}, "ring_corner", ["coaxial-bioprinting", "vascular-tube", "bioink"], "Concentric bioprinting nozzle extruding hollow perfusable vessel conduits."),
            ("dlp_light_bioprinter", "DLP / SLA photo-crosslinking bioprinter", "labware-assays", "dusty_plum", "bioprinter_scaffold", {"kind": "extrusion"}, "star_tr", ["DLP-bioprinting", "photopolymer", "GelMA"], "Light-projected vat bioprinting curing high-resolution hydrogel geometries."),
            ("inkjet_droplet_bioprinting", "Drop-on-demand inkjet bioprinter", "labware-assays", "sage_teal", "bioprinter_scaffold", {"kind": "extrusion"}, "dots_3", ["inkjet-bioprinting", "droplet", "cell-patterning"], "Micro-droplet printhead patterning precise picoliter cell arrays."),
            ("hydrogel_lattice_scaffold", "3D porous hydrogel ECM scaffold", "labware-assays", "sage_teal", "bioprinter_scaffold", {"kind": "lattice_scaffold"}, None, ["ECM-scaffold", "hydrogel", "tissue-engineering"], "Cross-hatched 3D biomaterial grid seeded with migrating tissue cells."),
            ("decellularized_ecm_matrix", "Decellularized extracellular matrix (dECM)", "labware-assays", "muted_ochre", "bioprinter_scaffold", {"kind": "lattice_scaffold"}, "minus", ["dECM", "decellularization", "scaffold"], "Cell-stripped native tissue matrix preserving structural collagen cues."),
            ("electrospun_nanofiber_mat", "Electrospun polymer nanofiber scaffold", "labware-assays", "lab_graphite", "bioprinter_scaffold", {"kind": "lattice_scaffold"}, "wave_top", ["electrospinning", "nanofiber", "regenerative-medicine"], "Fibrous synthetic scaffold guiding aligned cellular attachment and migration."),
            ("u_bottom_spheroid_array", "Ultra-low-attachment microwell array", "labware-assays", "slate_blue", "bioprinter_scaffold", {"kind": "microwell"}, None, ["spheroid-array", "microwell", "3D-culture"], "Three U-bottom microwells aggregating uniform multicellular spheroids."),
            ("hanging_drop_spheroid", "Hanging-drop 3D spheroid culture", "labware-assays", "sage_teal", "bioprinter_scaffold", {"kind": "microwell"}, "arrow_dn", ["hanging-drop", "spheroid", "self-assembly"], "Gravity-driven suspended droplets forming scaffold-free 3D spheroids."),
            ("droplet_microfluidic_encapsulation", "Hydrogel microsphere organoid encapsulation", "labware-assays", "dusty_plum", "bioprinter_scaffold", {"kind": "microwell"}, "dots_2", ["microencapsulation", "alginate", "organoids"], "Uniform hydrogel microcapsules protecting high-throughput 3D organoids."),
            ("nam_new_approach_methodology", "New Approach Methodology (NAM) validation", "clinical-medical", "sage_teal", "organ_on_chip", {"kind": "multi_organ"}, "star_tr", ["NAM", "FDA-Modernization", "human-relevant"], "Human-relevant microphysiological platform replacing animal toxicity assays."),
            ("organoid_biobank_cryo", "Patient-derived organoid living biobank", "clinical-medical", "slate_blue", "bioprinter_scaffold", {"kind": "microwell"}, "ring_corner", ["organoid-biobank", "precision-medicine", "PDO"], "Standardized array of patient-derived organoids archived for drug screening."),
            ("vascularized_bioprinted_patch", "Bioprinted vascularized cardiac patch", "clinical-medical", "terracotta", "bioprinter_scaffold", {"kind": "lattice_scaffold"}, "plus", ["cardiac-patch", "bioprinting", "regenerative"], "Cell-laden vascularized scaffold engineered for myocardial repair."),
        ],
    ),
])


# ---------------------------------------------------------------------------
# Builder & Strict Self-Verification
# ---------------------------------------------------------------------------

def _count_primitives(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    prim_tags = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
    return sum(1 for e in root.iter() if e.tag.split("}", 1)[-1].lower() in prim_tags)


def build_all() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}

    for b_idx, (batch_id, batch_title, specs) in enumerate(BATCH_SPECS):
        bnum = 107 + b_idx
        icons_meta: List[Dict[str, Any]] = []
        for idx, (slug, title, category, palette, rname, cfg, vtag, tags, brief) in enumerate(specs):
            iid = f"fs_ed_syn_{slug}"
            pal = PALETTES[palette]
            renderer = RENDERERS[rname]
            els = renderer(pal, cfg)
            els = apply_structural_signature(els, pal, idx, vtag)
            svg_text = svg_doc(f"{iid}: {title} ({palette})", els)

            # Enforce strict 8..52 primitive count
            pcount = _count_primitives(svg_text)
            if not (8 <= pcount <= 52):
                raise AssertionError(f"{iid} primitive count {pcount} outside [8, 52]")

            svg_map[iid] = svg_text
            icons_meta.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": palette,
                    "colors": palette_colors(palette),
                    "tags": tags,
                    "brief": brief,
                }
            )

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
        shard_index=10,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_syn_",
        expected_start_batch=107,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print("Shard 10 generation & strict validation PASSED:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
