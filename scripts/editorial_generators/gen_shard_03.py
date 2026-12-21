#!/usr/bin/env python3
"""Shard 03 generator for FigSmith Editorial Flat Scientific (CC0-1.0) corpus.

Domain: Cell Signaling, Pathway Motifs, Receptors & Kinetic Arrows
Owned batches: batch_37 .. batch_46 (10 batches x 50 icons = 500 unique icons)
Required ID prefix: fs_ed_sig_
Output shard: corpus/editorial_scientific/shards/shard_03.json
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Sequence, Tuple

from svg_kit import (
    PALETTES,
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
# Low-level geometric helpers (zero SVG transform attributes; pure coordinates)
# ---------------------------------------------------------------------------

def _rot(px: float, py: float, cx: float, cy: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = px - cx, py - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def _arrowhead(
    x: float, y: float, angle_deg: float, size: float, pal: Dict[str, str], style: str = "triangle"
) -> List[str]:
    """Return arrowhead or T-bar elements at (x, y) pointing along angle_deg."""
    s = pal["stroke"]
    f = pal["shade"]
    rad = math.radians(angle_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    nx, ny = -uy, ux
    if style == "tbar":
        return [
            line(
                x - nx * size * 0.9,
                y - ny * size * 0.9,
                x + nx * size * 0.9,
                y + ny * size * 0.9,
                stroke=s,
                sw=1.45,
                role="contour",
            ),
            line(
                x - ux * 2.2 - nx * size * 0.55,
                y - uy * 2.2 - ny * size * 0.55,
                x - ux * 2.2 + nx * size * 0.55,
                y - uy * 2.2 + ny * size * 0.55,
                stroke=s,
                sw=1.0,
                role="detail",
            ),
        ]
    if style == "circle":
        return [
            circle(x, y, size * 0.52, fill=pal["base"], stroke=s, sw=1.35, role="contour"),
            circle(x, y, size * 0.22, fill=pal["tint"], stroke="none"),
        ]
    if style == "diamond":
        pts = [
            (x + ux * size * 0.8, y + uy * size * 0.8),
            (x + nx * size * 0.55, y + ny * size * 0.55),
            (x - ux * size * 0.8, y - uy * size * 0.8),
            (x - nx * size * 0.55, y - ny * size * 0.55),
        ]
        return [polygon(pts, fill=pal["base"], stroke=s, sw=1.3, role="contour")]
    if style == "chevron":
        p1 = (x - ux * size + nx * size * 0.72, y - uy * size + ny * size * 0.72)
        p2 = (x, y)
        p3 = (x - ux * size - nx * size * 0.72, y - uy * size - ny * size * 0.72)
        return [polyline([p1, p2, p3], stroke=s, sw=1.45, role="contour")]
    if style == "double_arrow":
        pts1 = [
            (x, y),
            (x - ux * size + nx * size * 0.62, y - uy * size + ny * size * 0.62),
            (x - ux * size - nx * size * 0.62, y - uy * size - ny * size * 0.62),
        ]
        bx, by = x - ux * size * 0.85, y - uy * size * 0.85
        pts2 = [
            (bx, by),
            (bx - ux * size * 0.8 + nx * size * 0.52, by - uy * size * 0.8 + ny * size * 0.52),
            (bx - ux * size * 0.8 - nx * size * 0.52, by - uy * size * 0.8 - ny * size * 0.52),
        ]
        return [
            polygon(pts2, fill=pal["tint"], stroke=s, sw=1.25, role="contour"),
            polygon(pts1, fill=f, stroke=s, sw=1.35, role="contour"),
        ]
    # default triangle
    pts = [
        (x, y),
        (x - ux * size * 1.1 + nx * size * 0.65, y - uy * size * 1.1 + ny * size * 0.65),
        (x - ux * size * 0.82, y - uy * size * 0.82),
        (x - ux * size * 1.1 - nx * size * 0.65, y - uy * size * 1.1 - ny * size * 0.65),
    ]
    return [polygon(pts, fill=f, stroke=s, sw=1.35, role="contour")]


def _node_glyph(
    cx: float, cy: float, r: float, shape: str, pal: Dict[str, str], fill_key: str = "base"
) -> List[str]:
    s = pal["stroke"]
    fl = pal[fill_key]
    if shape == "hex":
        return [
            polygon(regular_polygon_pts(cx, cy, r, 6, 0), fill=fl, stroke=s, sw=1.35, role="contour"),
            polygon(regular_polygon_pts(cx, cy, r * 0.52, 6, 0), fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    if shape == "pill":
        return [
            rect(cx - r * 1.25, cy - r * 0.72, r * 2.5, r * 1.44, rx=r * 0.72, fill=fl, stroke=s, sw=1.35, role="contour"),
            line(cx - r * 0.65, cy, cx + r * 0.65, cy, stroke=s, sw=0.95, role="detail"),
        ]
    if shape == "diamond":
        pts = [(cx, cy - r), (cx + r * 1.1, cy), (cx, cy + r), (cx - r * 1.1, cy)]
        return [
            polygon(pts, fill=fl, stroke=s, sw=1.35, role="contour"),
            circle(cx, cy, r * 0.3, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    if shape == "square":
        return [
            rect(cx - r * 0.9, cy - r * 0.9, r * 1.8, r * 1.8, rx=3.5, fill=fl, stroke=s, sw=1.35, role="contour"),
            rect(cx - r * 0.45, cy - r * 0.45, r * 0.9, r * 0.9, rx=1.8, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    if shape == "tri":
        pts = regular_polygon_pts(cx, cy, r * 1.1, 3, -90)
        return [
            polygon(pts, fill=fl, stroke=s, sw=1.35, role="contour"),
            circle(cx, cy + r * 0.15, r * 0.28, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    return [
        circle(cx, cy, r, fill=fl, stroke=s, sw=1.35, role="contour"),
        circle(cx, cy, r * 0.45, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
    ]


def _bilayer(
    y: float,
    h: float,
    pal: Dict[str, str],
    x1: float = 16,
    x2: float = 112,
    curved: float = 0.0,
    gap_ranges: Sequence[Tuple[float, float]] = (),
) -> List[str]:
    """Curvature-adaptive normal-offset lipid bilayer with inward acyl tails and receptor gaps."""
    y_mid = y + h * 0.5
    half_t = max(4.5, h * 0.5)
    head_r = min(2.0, max(1.5, h * 0.135))
    return lipid_bilayer(
        x1,
        x2,
        y_mid,
        half_t,
        pal,
        curve=curved,
        head_r=head_r,
        pitch_factor=1.15,
        draw_tails=True,
        gap_ranges=gap_ranges,
        max_heads_per_leaflet=16,
    )


def _phospho_dots(coords: Sequence[Tuple[float, float]], pal: Dict[str, str], r: float = 3.2) -> List[str]:
    out: List[str] = []
    for cx, cy in coords:
        out.append(circle(cx, cy, r, fill=pal["tint"], stroke=pal["stroke"], sw=1.05, role="detail", data_role="phospho"))
    return out


def _dna_bar(x1: float, x2: float, y: float, pal: Dict[str, str], amp: float = 4.8, turns: float = 2.0) -> List[str]:
    """Right-handed B-DNA double helix (130 deg major/minor groove asymmetry)."""
    return bdna_helix(x1, y, x2, y, amp, turns, pal, groove_deg=130.0, sw=1.35)


def _kinase_bilobe(cx: float, cy: float, w: float, h: float, pal: Dict[str, str], fill_key: str = "base") -> List[str]:
    """Bilobed protein kinase domain (smaller N-lobe + larger C-lobe with ATP-binding cleft)."""
    s = pal["stroke"]
    x0, y0 = cx - w / 2, cy - h / 2
    x1, y1 = cx + w / 2, cy + h / 2
    yc = cy - h * 0.06
    cleft_x = cx - w * 0.18
    r = min(4.2, h * 0.28)
    # Bilobed silhouette with catalytic cleft on the left/right hinge
    d = (
        f"M {fmt(x0 + r)} {fmt(y0)} L {fmt(x1 - r)} {fmt(y0)} "
        f"Q {fmt(x1)} {fmt(y0)} {fmt(x1)} {fmt(y0 + r)} "
        f"L {fmt(x1)} {fmt(yc - 1.5)} L {fmt(x1 - w * 0.16)} {fmt(yc)} L {fmt(x1)} {fmt(yc + 1.8)} "
        f"L {fmt(x1)} {fmt(y1 - r)} Q {fmt(x1)} {fmt(y1)} {fmt(x1 - r)} {fmt(y1)} "
        f"L {fmt(x0 + r)} {fmt(y1)} Q {fmt(x0)} {fmt(y1)} {fmt(x0)} {fmt(y1 - r)} "
        f"L {fmt(x0)} {fmt(yc + 1.8)} L {fmt(cleft_x)} {fmt(yc)} L {fmt(x0)} {fmt(yc - 1.5)} "
        f"L {fmt(x0)} {fmt(y0 + r)} Q {fmt(x0)} {fmt(y0)} {fmt(x0 + r)} {fmt(y0)} Z"
    )
    return [
        path(d, fill=pal[fill_key], stroke=s, sw=1.35, role="contour"),
        line(cleft_x + 2, yc, x1 - w * 0.22, yc, stroke=s, sw=0.95, role="detail"),
    ]


# ---------------------------------------------------------------------------
# 24 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

# 1. Pathway Arrow Renderer (Batch 37)
def arch_pathway_arrow(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    style = p.get("style", "straight")
    head = p.get("head", "triangle")
    dash = p.get("dash")
    shape = p.get("shape", "circle")
    els: List[str] = []

    if style == "straight":
        els += _node_glyph(28, 64, 10, shape, pal, "tint")
        els += _node_glyph(100, 64, 10, shape, pal, "base")
        els.append(line(40, 64, 86, 64, stroke=s, sw=1.45, role="contour", dash=dash))
        els.append(line(52, 59, 52, 69, stroke=s, sw=0.95, role="detail"))
        els.append(line(68, 59, 68, 69, stroke=s, sw=0.95, role="detail"))
        els += _arrowhead(88, 64, 0, 7.5, pal, head)
        if p.get("mod"):
            els += _node_glyph(64, 34, 8, "diamond", pal, "shade")
            els.append(line(64, 43, 64, 59, stroke=s, sw=1.2, role="detail", dash="2.5 2.5"))
            els += _arrowhead(64, 61, 90, 5.5, pal, p["mod"])
    elif style == "reversible":
        els += _node_glyph(26, 64, 9.5, shape, pal, "tint")
        els += _node_glyph(102, 64, 9.5, shape, pal, "base")
        els.append(line(38, 57, 88, 57, stroke=s, sw=1.4, role="contour", dash=dash))
        els += _arrowhead(90, 57, 0, 6.5, pal, head)
        els.append(line(90, 71, 40, 71, stroke=s, sw=1.4, role="contour", dash=p.get("rev_dash")))
        els += _arrowhead(38, 71, 180, 6.5, pal, p.get("rev_head", head))
        if p.get("bias") == "right":
            els.append(line(46, 52, 82, 52, stroke=s, sw=0.95, role="detail"))
        elif p.get("bias") == "left":
            els.append(line(46, 76, 82, 76, stroke=s, sw=0.95, role="detail"))
    elif style == "catalytic":
        els += _node_glyph(26, 78, 9, shape, pal, "tint")
        els += _node_glyph(102, 78, 9, shape, pal, "base")
        els.append(line(37, 78, 89, 78, stroke=s, sw=1.4, role="contour", dash=dash))
        els += _arrowhead(91, 78, 0, 7.0, pal, head)
        els += _node_glyph(64, 34, 11, p.get("enz_shape", "hex"), pal, "shade")
        els.append(path("M 64 46 C 64 58, 64 64, 64 73", fill="none", stroke=s, sw=1.25, role="contour", dash="3 2.5"))
        els += _arrowhead(64, 75, 90, 5.5, pal, p.get("enz_head", "circle"))
    elif style == "fork":
        els += _node_glyph(26, 64, 9.5, shape, pal, "shade")
        els += _node_glyph(100, 34, 9, shape, pal, "base")
        els += _node_glyph(100, 94, 9, shape, pal, "tint")
        els.append(path("M 36 64 L 58 64 C 66 64, 68 34, 88 34", fill="none", stroke=s, sw=1.4, role="contour", dash=dash))
        els.append(path("M 58 64 C 66 64, 68 94, 88 94", fill="none", stroke=s, sw=1.4, role="contour", dash=p.get("dash2")))
        els += _arrowhead(90, 34, 0, 6.5, pal, head)
        els += _arrowhead(90, 94, 0, 6.5, pal, p.get("head2", head))
        els.append(circle(58, 64, 3.2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    elif style == "converge":
        els += _node_glyph(28, 34, 9, shape, pal, "tint")
        els += _node_glyph(28, 94, 9, shape, pal, "base")
        els += _node_glyph(102, 64, 10, p.get("out_shape", "hex"), pal, "shade")
        els.append(path("M 38 34 C 58 34, 60 64, 72 64 L 89 64", fill="none", stroke=s, sw=1.4, role="contour", dash=dash))
        els.append(path("M 38 94 C 58 94, 60 64, 72 64", fill="none", stroke=s, sw=1.4, role="contour", dash=p.get("dash2")))
        els += _arrowhead(90, 64, 0, 7.0, pal, head)
        els.append(circle(72, 64, 4.0, fill=pal["tint"], stroke=s, sw=1.05, role="detail"))
    elif style == "elbow":
        els += _node_glyph(28, 32, 9, shape, pal, "tint")
        els += _node_glyph(100, 96, 9.5, shape, pal, "base")
        els.append(path("M 38 32 L 64 32 L 64 96 L 88 96", fill="none", stroke=s, sw=1.4, role="contour", dash=dash))
        els += _arrowhead(89, 96, 0, 7.0, pal, head)
        els.append(circle(64, 64, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(64, 32, 2.8, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    elif style == "curved_arc":
        els += _node_glyph(28, 86, 9, shape, pal, "tint")
        els += _node_glyph(100, 86, 9.5, shape, pal, "base")
        els.append(path("M 34 77 C 46 30, 82 30, 94 74", fill="none", stroke=s, sw=1.45, role="contour", dash=dash))
        els += _arrowhead(95, 76, 72, 7.0, pal, head)
        els.append(path("M 42 78 C 52 44, 76 44, 86 76", fill="none", stroke=s, sw=0.95, role="detail", dash="2 2.5"))
        els.append(circle(64, 41, 3.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    elif style == "translocate":
        els += _bilayer(56, 16, pal)
        els += _node_glyph(64, 28, 9, shape, pal, "tint")
        els += _node_glyph(64, 100, 9, shape, pal, "base")
        els.append(line(64, 39, 64, 88, stroke=s, sw=1.45, role="contour", dash=dash))
        els += _arrowhead(64, 89, 90, 7.0, pal, head)
    elif style == "threshold":
        els.append(line(20, 96, 108, 96, stroke=s, sw=1.1, role="detail"))
        els.append(line(20, 96, 20, 26, stroke=s, sw=1.1, role="detail"))
        els.append(line(17, 36, 20, 36, stroke=s, sw=0.95, role="detail"))
        els.append(line(17, 88, 20, 88, stroke=s, sw=0.95, role="detail"))
        els.append(path("M 24 88 L 58 88 L 62 36 L 102 36", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(line(60, 28, 60, 94, stroke=s, sw=1.0, role="detail", dash="3 2.5"))
        els += _arrowhead(104, 36, 0, 6.5, pal, head)
        els.append(circle(60, 62, 4.5, fill=pal["base"], stroke=s, sw=1.2, role="contour"))
    else:  # multi_step
        xs = [24, 51, 78, 104]
        for idx, x in enumerate(xs):
            els += _node_glyph(x, 64, 7.5, shape, pal, "tint" if idx == 0 else ("shade" if idx == 3 else "base"))
            if idx < 3:
                els.append(line(x + 9, 64, xs[idx + 1] - 10, 64, stroke=s, sw=1.35, role="contour", dash=dash))
                els += _arrowhead(xs[idx + 1] - 9, 64, 0, 5.2, pal, head)
    return els


# 2. Network Motif Renderer (Batch 37)
def arch_network_motif(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    motif = p.get("motif", "pos_fb")
    shape = p.get("shape", "circle")
    els: List[str] = []

    if motif in ("pos_fb", "neg_fb", "toggle", "mutual_act"):
        els += _node_glyph(32, 64, 11, shape, pal, "base")
        els += _node_glyph(96, 64, 11, shape, pal, "shade")
        els.append(path("M 42 54 C 54 34, 74 34, 86 52", fill="none", stroke=s, sw=1.4, role="contour"))
        els.append(path("M 86 74 C 74 94, 54 94, 42 76", fill="none", stroke=s, sw=1.4, role="contour"))
        h1 = "tbar" if motif == "toggle" else "triangle"
        h2 = "tbar" if motif in ("neg_fb", "toggle") else "triangle"
        els += _arrowhead(87, 54, 45, 6.5, pal, h1)
        els += _arrowhead(41, 74, 225, 6.5, pal, h2)
        els.append(circle(64, 64, 4.0, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    elif motif in ("ffl_coh", "ffl_inc", "ffl_inv"):
        els += _node_glyph(64, 26, 9.5, shape, pal, "shade")
        els += _node_glyph(30, 74, 9.5, shape, pal, "base")
        els += _node_glyph(98, 96, 9.5, shape, pal, "tint")
        els.append(line(56, 34, 37, 63, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(36, 64, 122, 6.0, pal, "tbar" if motif == "ffl_inv" else "triangle")
        els.append(line(71, 34, 92, 84, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(93, 86, 68, 6.0, pal, "tbar" if motif == "ffl_inc" else "triangle")
        els.append(line(40, 78, 86, 93, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(87, 93, 18, 6.0, pal, "triangle")
    elif motif in ("repressilator", "ring3_pos", "ring3_mix"):
        pts = [(64, 26), (98, 88), (30, 88)]
        fills = ["shade", "base", "tint"]
        heads = (
            ["tbar", "tbar", "tbar"]
            if motif == "repressilator"
            else (["triangle", "triangle", "triangle"] if motif == "ring3_pos" else ["triangle", "tbar", "triangle"])
        )
        for idx, (x, y) in enumerate(pts):
            els += _node_glyph(x, y, 9.5, shape, pal, fills[idx])
        edges = [(0, 1, 62), (1, 2, 180), (2, 0, -62)]
        for i, (a, b, ang) in enumerate(edges):
            x1, y1 = pts[a]
            x2, y2 = pts[b]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy)
            ux, uy = dx / L, dy / L
            sx, sy = x1 + ux * 12, y1 + uy * 12
            ex, ey = x2 - ux * 13, y2 - uy * 13
            els.append(line(sx, sy, ex, ey, stroke=s, sw=1.4, role="contour"))
            els += _arrowhead(ex, ey, math.degrees(math.atan2(dy, dx)), 6.0, pal, heads[i])
        els.append(circle(64, 68, 4.2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    elif motif in ("autoreg_pos", "autoreg_neg"):
        els += _node_glyph(64, 78, 14, shape, pal, "base")
        els.append(path("M 54 64 C 34 26, 94 26, 75 62", fill="none", stroke=s, sw=1.45, role="contour"))
        els += _arrowhead(74, 63, 115, 7.0, pal, "triangle" if motif == "autoreg_pos" else "tbar")
        els.append(path("M 48 64 C 38 38, 90 38, 80 62", fill="none", stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(line(40, 100, 88, 100, stroke=s, sw=1.1, role="detail"))
        els.append(circle(40, 100, 2.5, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(circle(88, 100, 2.5, fill=pal["shade"], stroke=s, sw=0.95, role="detail"))
    elif motif in ("diamond", "bowtie"):
        els += _node_glyph(26, 64, 8.5, shape, pal, "tint")
        els += _node_glyph(64, 30, 8.5, shape, pal, "base")
        els += _node_glyph(64, 98, 8.5, shape, pal, "base")
        els += _node_glyph(102, 64, 8.5, shape, pal, "shade")
        for (x1, y1, x2, y2) in [(34, 58, 55, 37), (34, 70, 55, 91), (73, 37, 94, 58), (73, 91, 94, 70)]:
            els.append(line(x1, y1, x2, y2, stroke=s, sw=1.35, role="contour"))
            els += _arrowhead(x2, y2, math.degrees(math.atan2(y2 - y1, x2 - x1)), 5.2, pal, "triangle")
        if motif == "bowtie":
            els += _node_glyph(64, 64, 8, "diamond", pal, "shade")
    else:  # hub_fanout / hub_fanin
        cx = 34 if motif == "hub_fanout" else 94
        tx = 94 if motif == "hub_fanout" else 34
        els += _node_glyph(cx, 64, 11, "hex", pal, "shade")
        for ty in (28, 52, 76, 100):
            els += _node_glyph(tx, ty, 7.5, shape, pal, "base")
            x1 = cx + 12 if cx < tx else tx + 9
            x2 = tx - 10 if cx < tx else cx - 13
            if cx < tx:
                els.append(line(x1, 64, x2, ty, stroke=s, sw=1.3, role="contour"))
                els += _arrowhead(x2, ty, math.degrees(math.atan2(ty - 64, x2 - x1)), 5.2, pal, "triangle")
            else:
                els.append(line(x1, ty, x2, 64, stroke=s, sw=1.3, role="contour"))
                els += _arrowhead(x2, 64, math.degrees(math.atan2(64 - ty, x2 - x1)), 5.2, pal, "triangle")
    return els


# 3. Gradient, Wave & Dynamical Landscape Renderer (Batch 37)
def arch_gradient_wave(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "gradient")
    els: List[str] = []

    if kind == "gradient":
        cols = p.get("cols", 6)
        for i in range(cols):
            x = 20 + i * (88 / cols)
            w = (88 / cols) - 2.5
            fl = pal["shade"] if i < 2 else (pal["base"] if i < 4 else pal["tint"])
            h = 68 - i * 8
            els.append(rect(x, 96 - h, w, h, rx=2.5, fill=fl, stroke=s, sw=1.25, role="contour"))
        els.append(line(18, 98, 110, 98, stroke=s, sw=1.05, role="detail"))
        els.append(line(20, 24, 102, 24, stroke=s, sw=1.3, role="detail"))
        els += _arrowhead(104, 24, 0, 6.0, pal, "triangle")
    elif kind == "diffusion":
        for i, r in enumerate((38, 28, 19, 10)):
            fl = [pal["tint"], pal["tint"], pal["base"], pal["shade"]][i]
            els.append(circle(64, 64, r, fill=fl, stroke=s, sw=1.25 if i in (0, 3) else 0.95, role="contour" if i in (0, 3) else "detail"))
        for ang in (0, 60, 120, 180, 240, 300):
            rad = math.radians(ang)
            els.append(line(64 + 13 * math.cos(rad), 64 + 13 * math.sin(rad), 64 + 34 * math.cos(rad), 64 + 34 * math.sin(rad), stroke=s, sw=1.0, role="detail", dash="2 2"))
    elif kind in ("oscillator", "damped_osc", "pulse"):
        els.append(line(18, 96, 110, 96, stroke=s, sw=1.1, role="detail"))
        els.append(line(18, 96, 18, 26, stroke=s, sw=1.1, role="detail"))
        for ty in (40, 62, 84):
            els.append(line(15, ty, 18, ty, stroke=s, sw=0.95, role="detail"))
        pts = []
        for i in range(44):
            t = i / 43.0
            x = 20 + t * 88
            if kind == "oscillator":
                y = 62 - 24 * math.sin(t * 4 * math.pi)
            elif kind == "damped_osc":
                y = 62 - 28 * math.exp(-2.6 * t) * math.sin(t * 5 * math.pi)
            else:
                y = 88 - 56 * math.exp(-((t - 0.35) / 0.12) ** 2)
            pts.append((x, y))
        els.append(polyline(pts, stroke=s, sw=1.45, role="contour"))
        els.append(line(20, 62, 108, 62, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(circle(pts[11][0], pts[11][1], 3.5, fill=pal["base"], stroke=s, sw=1.1, role="contour"))
        els.append(circle(pts[32][0], pts[32][1], 3.5, fill=pal["shade"], stroke=s, sw=1.1, role="contour"))
    elif kind == "bistable_well":
        d = "M 18 36 C 28 36, 30 92, 44 92 C 56 92, 56 54, 64 54 C 72 54, 72 92, 84 92 C 98 92, 100 36, 110 36"
        els.append(path(d, fill="none", stroke=s, sw=1.5, role="contour"))
        els.append(line(18, 98, 110, 98, stroke=s, sw=1.05, role="detail"))
        els.append(line(64, 54, 64, 98, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(circle(64, 54, 3.2, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(44, 83, 7, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(84, 83, 7, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(path("M 48 74 C 54 42, 74 42, 80 72", fill="none", stroke=s, sw=1.1, role="detail", dash="2.5 2.5"))
        els += _arrowhead(81, 74, 78, 5.5, pal, "triangle")
    elif kind == "limit_cycle":
        els.append(line(20, 64, 108, 64, stroke=s, sw=0.95, role="detail"))
        els.append(line(64, 20, 64, 108, stroke=s, sw=0.95, role="detail"))
        els.append(ellipse(64, 64, 34, 24, fill=pal["tint"], stroke=s, sw=1.45, role="contour"))
        els.append(path("M 44 64 A 20 14 0 1 0 84 64 A 20 14 0 1 0 44 64", fill="none", stroke=s, sw=1.0, role="detail", dash="3 2.5"))
        els.append(circle(64, 64, 4, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(circle(98, 64, 3.0, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els += _arrowhead(64, 40, 0, 6.0, pal, "triangle")
        els += _arrowhead(64, 88, 180, 6.0, pal, "triangle")
    elif kind == "turing_spots":
        els.append(rect(20, 20, 88, 88, rx=8, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(line(20, 64, 108, 64, stroke=s, sw=0.95, role="detail", dash="3 3"))
        els.append(line(64, 20, 64, 108, stroke=s, sw=0.95, role="detail", dash="3 3"))
        coords = [(38, 38, 7), (64, 34, 8), (90, 40, 6.5), (46, 64, 8.5), (78, 64, 7.5), (36, 90, 6.5), (64, 88, 8), (92, 88, 7)]
        for cx, cy, r in coords:
            els.append(circle(cx, cy, r, fill=pal["base"], stroke=s, sw=1.2, role="contour"))
            els.append(circle(cx, cy, r * 0.4, fill=pal["shade"], stroke="none"))
    else:  # adaptation / step_response
        els.append(line(18, 96, 110, 96, stroke=s, sw=1.1, role="detail"))
        els.append(line(18, 96, 18, 26, stroke=s, sw=1.1, role="detail"))
        for ty in (40, 62, 84):
            els.append(line(15, ty, 18, ty, stroke=s, sw=0.95, role="detail"))
        els.append(path("M 22 86 L 38 86 L 38 56 L 106 56", fill="none", stroke=s, sw=1.0, role="detail", dash="3 2.5"))
        els.append(path("M 22 86 L 38 86 C 44 28, 56 28, 66 78 C 72 86, 86 86, 106 86", fill="none", stroke=s, sw=1.5, role="contour"))
        els.append(circle(48, 36, 3.8, fill=pal["shade"], stroke=s, sw=1.1, role="contour"))
        els.append(circle(92, 86, 3.8, fill=pal["base"], stroke=s, sw=1.1, role="contour"))
    return els


# 4. GPCR & G-Protein Complex Renderer (Batch 38)
def arch_gpcr_complex(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    """Strict 7-TM serpentine GPCR: extracellular N-terminus (top, TM1) -> 3 ICL + 3 ECL -> intracellular C-terminus (bottom, TM7)."""
    s = pal["stroke"]
    variant = p.get("variant", "heterotrimer")
    lig = p.get("ligand", "oval")
    ecto = p.get("ecto", "standard")
    els: List[str] = []

    # 7 transmembrane helices (always 7-TM for Class A/B/C/F GPCRs)
    n_tm = 7
    x0 = 26.0
    step = 11.2
    hw = 6.4
    els += _bilayer(40, 22, pal, gap_ranges=[(x0 - 1.2, x0 + (n_tm - 1) * step + hw + 1.2)])

    # Serpentine topology:
    # Extracellular N-terminus entering top of TM1 (i=0)
    nx0 = x0 + hw * 0.5
    if ecto == "class_b":
        # Class B large N-terminal extracellular domain (ECD) cradling peptide
        els.append(path(f"M {fmt(nx0)} 32 C {fmt(nx0)} 22, 34 19, 44 21", fill="none", stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(44, 21, 7.5, 4.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    elif ecto == "class_c":
        # Class C Venus flytrap (VFT) bilobed N-terminal ectodomain
        els.append(path(f"M {fmt(nx0)} 32 C {fmt(nx0)} 24, 34 22, 40 22", fill="none", stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(45, 19, 6.5, 3.8, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        els.append(ellipse(45, 26, 6.5, 3.8, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    else:
        els.append(path(f"M {fmt(nx0)} 32 C {fmt(nx0)} 23, {fmt(nx0 - 7)} 21, {fmt(nx0 - 10)} 24", fill="none", stroke=s, sw=1.3, role="contour"))
        els.append(circle(nx0 - 10, 24, 2.3, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))

    # Intracellular loops (ICL1: 0-1, ICL2: 2-3, ICL3: 4-5)
    icl_cmds: List[str] = []
    for i in (0, 2, 4):
        x1 = x0 + i * step + hw * 0.5
        x2 = x0 + (i + 1) * step + hw * 0.5
        depth = 80 if i == 4 else 77
        icl_cmds.append(f"M {fmt(x1)} 70 C {fmt(x1)} {depth}, {fmt(x2)} {depth}, {fmt(x2)} 70")
    els.append(path(" ".join(icl_cmds), fill="none", stroke=s, sw=1.3, role="contour"))

    # Extracellular loops (ECL1: 1-2, ECL2: 3-4, ECL3: 5-6)
    ecl_cmds: List[str] = []
    for i in (1, 3, 5):
        x1 = x0 + i * step + hw * 0.5
        x2 = x0 + (i + 1) * step + hw * 0.5
        ecl_cmds.append(f"M {fmt(x1)} 32 C {fmt(x1)} 23, {fmt(x2)} 23, {fmt(x2)} 32")
    els.append(path(" ".join(ecl_cmds), fill="none", stroke=s, sw=1.3, role="contour"))

    # Intracellular C-terminal tail exiting bottom of TM7 (i=6)
    cx7 = x0 + 6 * step + hw * 0.5
    els.append(path(f"M {fmt(cx7)} 70 C {fmt(cx7)} 78, {fmt(cx7 + 8)} 79, {fmt(cx7 + 10)} 75", fill="none", stroke=s, sw=1.3, role="contour"))
    els.append(circle(cx7 + 10, 75, 2.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))

    # 7-TM alpha-helices drawn over loops for clean depth
    for i in range(n_tm):
        hx = x0 + i * step
        els.append(rect(hx, 32, hw, 38, rx=3.2, fill=pal["base"], stroke=s, sw=1.35, role="contour"))

    # Ligand above orthosteric binding pocket
    if lig == "oval":
        els.append(ellipse(64, 21, 9.5, 5.0, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
    elif lig == "peptide":
        els.append(path("M 50 21 C 56 16, 62 26, 68 19 C 74 16, 80 23, 86 19", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(circle(68, 20, 3.8, fill=pal["shade"], stroke=s, sw=1.1, role="contour"))
    elif lig == "diamond":
        els += _node_glyph(64, 21, 6.0, "diamond", pal, "shade")
    elif lig == "allosteric":
        els.append(ellipse(60, 21, 7.5, 4.8, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(92, 24, 5.0, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
    elif lig == "dimer_lig":
        els.append(circle(58, 21, 5.2, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(70, 21, 5.2, fill=pal["base"], stroke=s, sw=1.3, role="contour"))

    # Intracellular heterotrimeric G-protein (G-alpha, G-beta, G-gamma) or effector
    if variant == "heterotrimer":
        # G-alpha coupled to ICL3/ICL2, G-beta + G-gamma on cytosolic face
        els.append(ellipse(48, 92, 15, 10.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(48, 92, 4.0, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(ellipse(78, 91, 12, 9.0, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(86, 102, 10, 4.2, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
    elif variant == "dissociated":
        els.append(ellipse(38, 95, 13, 9.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(38, 95, 3.6, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(line(54, 95, 70, 95, stroke=s, sw=1.2, role="detail", dash="2.5 2.5"))
        els += _arrowhead(71, 95, 0, 5.0, pal, "triangle")
        els.append(ellipse(88, 93, 11, 8.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(94, 103, 9, 4.0, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    elif variant == "arrestin":
        els.append(path("M 42 86 C 46 78, 60 80, 64 86 C 68 80, 82 78, 86 86 C 90 98, 76 108, 64 102 C 52 108, 38 98, 42 86 Z", fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els += _phospho_dots([(74, 78), (86, 78), (96, 77)], pal, 2.7)
    elif variant == "grk":
        els += _kinase_bilobe(66, 94, 28, 17, pal, "shade")
        els += _phospho_dots([(72, 78), (84, 78), (96, 77)], pal, 2.7)
    elif variant == "rgs":
        els.append(ellipse(46, 94, 14, 9.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(polygon([(74, 83), (96, 87), (92, 104), (70, 100)], fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(line(70, 93, 61, 93, stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(61, 93, 180, 5.0, pal, "tbar")
    elif variant == "endocytosis":
        els.append(path("M 24 85 C 34 112, 94 112, 104 85", fill="none", stroke=s, sw=1.4, role="contour", dash="4 3"))
        els.append(circle(64, 93, 11.5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(64, 93, 4.8, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    else:  # biased / constitutive
        els.append(ellipse(44, 94, 12, 9, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(72, 85, 22, 18, rx=6, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 78, 48, 84, stroke=s, sw=1.1, role="detail"))
        els.append(line(74, 78, 82, 84, stroke=s, sw=1.1, role="detail"))
    return els


# 5. RTK Dimer & Adaptor Complex Renderer (Batch 38)
def arch_rtk_dimer(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    ecto = p.get("ecto", "lobes")
    adaptor = p.get("adaptor", "phospho")
    els: List[str] = []
    els += _bilayer(50, 14, pal, gap_ranges=[(40, 48), (80, 88)])

    # Transmembrane stems
    els.append(rect(41, 44, 6, 26, rx=2.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
    els.append(rect(81, 44, 6, 26, rx=2.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))

    # Ectodomain architectures
    if ecto == "ig_repeats":
        for x in (44, 84):
            for y in (22, 31, 40):
                els.append(ellipse(x, y, 6.5, 4.2, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
    elif ecto == "insulin_tetramer":
        els.append(rect(28, 22, 24, 14, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(76, 22, 24, 14, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(52, 27, 76, 27, stroke=s, sw=1.3, role="contour"))
        els.append(line(52, 31, 76, 31, stroke=s, sw=1.0, role="detail"))
        els.append(line(44, 36, 44, 44, stroke=s, sw=1.3, role="contour"))
        els.append(line(84, 36, 84, 44, stroke=s, sw=1.3, role="contour"))
    elif ecto == "cr_fork":
        els.append(path("M 30 22 C 30 34, 38 42, 44 44 C 50 42, 54 32, 52 22 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(path("M 98 22 C 98 34, 90 42, 84 44 C 78 42, 74 32, 76 22 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
    elif ecto == "kringle":
        for x in (44, 84):
            els.append(circle(x, 26, 7.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
            els.append(circle(x, 38, 6.0, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
    else:  # lobes (EGFR/HER2)
        els.append(ellipse(42, 31, 8, 13, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(86, 31, 8, 13, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(36, 31, 48, 31, stroke=s, sw=0.95, role="detail"))
        els.append(line(80, 31, 92, 31, stroke=s, sw=0.95, role="detail"))

    # Bridging ligand
    lig_style = p.get("lig", "oval")
    if lig_style == "dimer":
        els.append(circle(58, 25, 6.5, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(70, 25, 6.5, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
    elif lig_style == "heparin":
        els.append(ellipse(64, 24, 11, 6, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(path("M 48 34 Q 64 40 80 34", fill="none", stroke=s, sw=1.2, role="detail", dash="2.5 2"))
    elif lig_style == "none":
        els.append(line(50, 30, 78, 30, stroke=s, sw=1.1, role="detail", dash="2.5 2.5"))
    else:
        els.append(ellipse(64, 26, 12, 6.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))

    # Paired intracellular kinase domains
    els += _kinase_bilobe(44, 81, 20, 20, pal, "shade")
    els += _kinase_bilobe(84, 81, 20, 20, pal, "shade")

    # Tail / adaptor
    if adaptor == "sh2_dock":
        els += _phospho_dots([(38, 96), (90, 96)], pal, 3.0)
        els += _node_glyph(64, 102, 8.5, "hex", pal, "base")
        els.append(line(42, 97, 55, 101, stroke=s, sw=1.1, role="detail"))
        els.append(line(86, 97, 73, 101, stroke=s, sw=1.1, role="detail"))
    elif adaptor == "trans_arrow":
        els.append(path("M 54 78 Q 64 72 74 78", fill="none", stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(74, 78, 25, 4.5, pal, "triangle")
        els.append(path("M 74 86 Q 64 92 54 86", fill="none", stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(54, 86, 205, 4.5, pal, "triangle")
        els += _phospho_dots([(34, 98), (94, 98)], pal, 3.0)
    elif adaptor == "irs":
        els.append(rect(44, 96, 40, 12, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els += _phospho_dots([(52, 102), (64, 102), (76, 102)], pal, 2.5)
    elif adaptor == "inhibited":
        els.append(line(56, 98, 72, 98, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(56, 98, 180, 5.5, pal, "tbar")
        els += _arrowhead(72, 98, 0, 5.5, pal, "tbar")
    else:
        els.append(path("M 42 91 C 38 100, 32 104, 24 106", fill="none", stroke=s, sw=1.25, role="contour", dash="2.5 2"))
        els.append(path("M 86 91 C 90 100, 96 104, 104 106", fill="none", stroke=s, sw=1.25, role="contour", dash="2.5 2"))
        els += _phospho_dots([(36, 102), (26, 106), (92, 102), (102, 106)], pal, 2.9)
    return els


# 6. Second Messenger & Effector Enzyme Renderer (Batch 38)
def arch_second_messenger(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "ac_camp")
    els: List[str] = []

    if kind == "ac_camp":
        els += _bilayer(34, 16, pal, gap_ranges=[(33, 52), (77, 96)])
        for x in (34, 44, 78, 88):
            els.append(rect(x, 28, 6.5, 28, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(54, 68, 13, 10, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(74, 68, 13, 10, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 79, 64, 92, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(64, 93, 90, 5.0, pal, "triangle")
        for cx in (42, 64, 86):
            els.append(polygon(regular_polygon_pts(cx, 102, 6.5, 6, 0), fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    elif kind == "pka_holoenzyme":
        els.append(rect(40, 26, 48, 18, rx=6, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 26, 64, 44, stroke=s, sw=1.0, role="detail"))
        els += _kinase_bilobe(42, 64, 22, 18, pal, "base")
        els += _kinase_bilobe(86, 64, 22, 18, pal, "base")
        els.append(line(42, 75, 42, 92, stroke=s, sw=1.25, role="detail", dash="2.5 2"))
        els.append(line(86, 75, 86, 92, stroke=s, sw=1.25, role="detail", dash="2.5 2"))
        els += _arrowhead(42, 93, 90, 5.0, pal, "triangle")
        els += _arrowhead(86, 93, 90, 5.0, pal, "triangle")
        els += _phospho_dots([(50, 35), (78, 35)], pal, 3.0)
    elif kind == "plc_ip3_dag":
        els += _bilayer(28, 16, pal)
        els.append(rect(56, 36, 16, 12, rx=3, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(64, 62, 18, 12, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(52, 74, 36, 92, stroke=s, sw=1.3, role="contour"))
        els.append(line(76, 74, 92, 92, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(35, 93, 130, 5.5, pal, "triangle")
        els += _arrowhead(93, 93, 50, 5.5, pal, "triangle")
        els.append(polygon(regular_polygon_pts(32, 102, 7.5, 6, 0), fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(rect(84, 96, 16, 12, rx=4, fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
    elif kind == "calmodulin":
        els.append(circle(36, 54, 15, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(92, 54, 15, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(49, 49, 30, 10, rx=4, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        for cx, cy in [(31, 49), (41, 59), (87, 49), (97, 59)]:
            els.append(circle(cx, cy, 3.3, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(rect(34, 84, 60, 14, rx=7, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 61, 64, 81, stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(64, 82, 90, 5.0, pal, "triangle")
    elif kind == "pde_hydrolysis":
        els.append(circle(64, 58, 22, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(polygon([(64, 58), (86, 46), (86, 70)], fill=WHITE_LUMEN, stroke=s, sw=1.2, role="contour", data_role="cutout"))
        els.append(circle(54, 52, 4.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(polygon(regular_polygon_pts(30, 58, 7.5, 6, 0), fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
        els.append(rect(88, 52, 16, 12, rx=3, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(circle(96, 76, 4.0, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(line(39, 58, 46, 58, stroke=s, sw=1.1, role="detail"))
        els.append(line(80, 58, 86, 58, stroke=s, sw=1.1, role="detail"))
    else:  # pkc_translocation / ip3r_ca
        els += _bilayer(28, 16, pal)
        els += _kinase_bilobe(64, 90, 28, 18, pal, "base")
        els.append(line(64, 79, 64, 48, stroke=s, sw=1.35, role="contour", dash="3 2.5"))
        els += _arrowhead(64, 47, -90, 6.0, pal, "triangle")
        for cx in (42, 86):
            els.append(circle(cx, 66, 5.5, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
    return els


# 7. Kinase Cascade & Nuclear Translocation Renderer (Batch 39)
def arch_kinase_cascade(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    variant = p.get("variant", "tier3")
    els: List[str] = []

    if variant == "tier3":
        ys = [28, 64, 100]
        fills = ["tint", "base", "shade"]
        for i, y in enumerate(ys):
            els += _kinase_bilobe(64, y, 36 + i * 4, 17, pal, fills[i])
            if i > 0:
                els += _phospho_dots([(88 + i * 2, y - 5), (88 + i * 2, y + 5)], pal, 2.8)
            if i < 2:
                els.append(line(64, y + 10, 64, ys[i + 1] - 11, stroke=s, sw=1.35, role="contour"))
                els += _arrowhead(64, ys[i + 1] - 10, 90, 5.5, pal, "triangle")
    elif variant == "scaffold":
        els.append(rect(28, 22, 14, 84, rx=6, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        for i, y in enumerate((34, 64, 94)):
            els.append(line(42, y, 52, y, stroke=s, sw=1.2, role="detail"))
            els += _kinase_bilobe(74, y, 36, 16, pal, ["base", "base", "shade"][i])
            if i < 2:
                els.append(line(74, y + 9, 74, y + 20, stroke=s, sw=1.2, role="detail"))
                els += _arrowhead(74, y + 21, 90, 4.5, pal, "triangle")
        els += _phospho_dots([(98, 64), (98, 94)], pal, 3.0)
    elif variant == "nuclear_import":
        els.append(path("M 18 70 Q 64 56 110 70", fill="none", stroke=s, sw=1.45, role="contour", dash="6 3"))
        els.append(path("M 18 75 Q 64 61 110 75", fill="none", stroke=s, sw=1.0, role="detail"))
        els += _kinase_bilobe(64, 34, 30, 17, pal, "base")
        els += _phospho_dots([(84, 34)], pal, 3.0)
        els.append(line(64, 44, 64, 82, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(64, 83, 90, 6.0, pal, "triangle")
        els += _dna_bar(30, 98, 98, pal)
        els.append(ellipse(64, 90, 14, 7, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
    elif variant == "nuclear_export":
        els.append(path("M 18 68 Q 64 54 110 68", fill="none", stroke=s, sw=1.45, role="contour", dash="6 3"))
        els += _dna_bar(30, 96, 98, pal)
        els.append(ellipse(64, 86, 14, 8, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(line(64, 76, 64, 44, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(64, 43, -90, 6.0, pal, "triangle")
        els.append(ellipse(64, 30, 16, 9, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(86, 30, 6.5, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
        els += _phospho_dots([(44, 30)], pal, 3.0)
    elif variant == "phosphatase":
        els += _kinase_bilobe(48, 64, 34, 22, pal, "base")
        els.append(polygon(regular_polygon_pts(92, 46, 13, 6, 0), fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(80, 52, 68, 58, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(67, 58, 155, 5.5, pal, "tbar")
        els += _phospho_dots([(62, 44), (72, 86)], pal, 3.4)
        els.append(line(56, 52, 61, 46, stroke=s, sw=1.0, role="detail", dash="2 2"))
    else:  # stress_branch (JNK/p38)
        els += _node_glyph(64, 24, 9, "diamond", pal, "shade")
        els.append(line(58, 32, 38, 48, stroke=s, sw=1.3, role="contour"))
        els.append(line(70, 32, 90, 48, stroke=s, sw=1.3, role="contour"))
        els += _kinase_bilobe(38, 60, 26, 16, pal, "base")
        els += _kinase_bilobe(90, 60, 26, 16, pal, "base")
        els.append(line(38, 70, 38, 84, stroke=s, sw=1.3, role="contour"))
        els.append(line(90, 70, 90, 84, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(38, 85, 90, 5.0, pal, "triangle")
        els += _arrowhead(90, 85, 90, 5.0, pal, "triangle")
        els += _kinase_bilobe(38, 96, 26, 15, pal, "shade")
        els += _kinase_bilobe(90, 96, 26, 15, pal, "shade")
    return els


# 8. Small GTPase & PI3K-PIP3-AKT Renderer (Batch 39)
def arch_lipid_kinase_pip(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "pi3k_pip3")
    els: List[str] = []

    if kind == "gtpase_cycle":
        els += _bilayer(24, 14, pal)
        els.append(path("M 42 38 L 42 52", fill="none", stroke=s, sw=1.3, role="contour", dash="2 2"))
        els.append(path("M 86 38 L 86 52", fill="none", stroke=s, sw=1.3, role="contour", dash="2 2"))
        els.append(circle(42, 66, 14, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(86, 66, 14, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(42, 66, 5, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els.append(polygon(regular_polygon_pts(86, 66, 5.5, 5, -90), fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(path("M 52 54 Q 64 44 76 54", fill="none", stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(76, 54, 40, 5.0, pal, "triangle")
        els.append(path("M 76 78 Q 64 88 52 78", fill="none", stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(52, 78, 220, 5.0, pal, "triangle")
        els.append(rect(52, 92, 24, 12, rx=4, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
    elif kind == "pi3k_pip3":
        els += _bilayer(26, 15, pal)
        for idx, cx in enumerate((34, 64, 94)):
            els.append(polygon(regular_polygon_pts(cx, 48, 6.5, 6, 0), fill=pal["shade"] if idx == 2 else pal["tint"], stroke=s, sw=1.25, role="contour"))
        els += _phospho_dots([(94, 58), (103, 50), (85, 50)], pal, 2.5)
        els.append(rect(34, 70, 26, 16, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(72, 82, 18, 12, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(44, 48, 84, 48, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(85, 48, 0, 5.0, pal, "triangle")
    elif kind == "pten_rev":
        els += _bilayer(26, 15, pal)
        els.append(polygon(regular_polygon_pts(36, 48, 7, 6, 0), fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(polygon(regular_polygon_pts(92, 48, 7, 6, 0), fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
        els.append(line(82, 48, 46, 48, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(45, 48, 180, 5.5, pal, "triangle")
        els.append(polygon(regular_polygon_pts(64, 82, 16, 5, -90), fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(line(64, 65, 64, 52, stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(64, 51, -90, 5.0, pal, "tbar")
    elif kind == "akt_recruit":
        els += _bilayer(26, 14, pal)
        els.append(polygon(regular_polygon_pts(64, 46, 6.5, 6, 0), fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
        els.append(polygon([(54, 56), (74, 56), (68, 68), (60, 68)], fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els += _kinase_bilobe(64, 84, 30, 20, pal, "base")
        els += _kinase_bilobe(30, 82, 18, 16, pal, "shade")
        els += _phospho_dots([(48, 80), (80, 88)], pal, 3.2)
        els.append(line(40, 82, 47, 82, stroke=s, sw=1.1, role="detail"))
    else:  # downstream_substrate
        els += _kinase_bilobe(36, 64, 26, 20, pal, "shade")
        els.append(line(51, 64, 74, 64, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(75, 64, 0, 6.0, pal, p.get("head", "tbar"))
        els += _node_glyph(92, 64, 13, p.get("sub_shape", "square"), pal, "base")
        els += _phospho_dots([(92, 46), (106, 64)], pal, 3.0)
    return els


# 9. mTOR / AMPK / TSC Macromolecular Hub Renderer (Batch 39)
def arch_mtor_hub(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "mtorc1")
    els: List[str] = []

    if kind in ("mtorc1", "mtorc2"):
        if kind == "mtorc1":
            els += _bilayer(24, 13, pal, curved=-6)
        # Symmetric butterfly dimer
        els.append(ellipse(46, 66, 20, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(ellipse(82, 66, 20, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(ellipse(64, 66, 10, 18, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        # Accessory subunits (Raptor vs Rictor)
        if kind == "mtorc1":
            els.append(rect(24, 78, 22, 14, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
            els.append(rect(82, 78, 22, 14, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        else:
            els.append(polygon(regular_polygon_pts(32, 86, 11, 6, 0), fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
            els.append(polygon(regular_polygon_pts(96, 86, 11, 6, 0), fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
            els.append(line(64, 52, 64, 80, stroke=s, sw=0.95, role="detail"))
        els.append(circle(46, 48, 6.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        els.append(circle(82, 48, 6.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    elif kind == "ampk":
        # Heterotrimer alpha (kinase), beta (scaffold), gamma (CBS nucleotide sensor)
        els += _kinase_bilobe(42, 44, 28, 20, pal, "shade")
        els.append(rect(54, 40, 24, 48, rx=6, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(line(66, 46, 66, 82, stroke=s, sw=0.95, role="detail"))
        els.append(circle(88, 72, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(84, 66, 3.8, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(93, 76, 3.8, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els += _phospho_dots([(42, 28)], pal, 3.2)
    elif kind == "tsc_rheb":
        els.append(rect(22, 34, 48, 16, rx=6, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(26, 54, 40, 14, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(46, 76, 8, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(line(72, 54, 86, 54, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(87, 54, 0, 6.0, pal, "tbar")
        els.append(circle(98, 54, 11, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(98, 54, 4.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    else:  # ragulator_lysosome / ulk1
        els += _bilayer(24, 14, pal, curved=-8)
        els.append(rect(42, 42, 44, 14, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(48, 70, 12, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(80, 70, 12, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(60, 70, 68, 70, stroke=s, sw=1.2, role="detail"))
        els += _kinase_bilobe(64, 96, 36, 15, pal, "base")
    return els


# 10. JAK-STAT Cytokine Signaling Renderer (Batch 40)
def arch_jak_stat(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    """Cytokine receptor chains with non-covalently associated juxtamembrane JAKs (not intrinsic kinase domains)."""
    s = pal["stroke"]
    stage = p.get("stage", "receptor_jak")
    els: List[str] = []

    if stage == "receptor_jak":
        els += _bilayer(42, 14, pal, gap_ranges=[(42, 51), (77, 86)])
        # Single-pass cytokine receptor chains extending to cytoplasmic tails (no intrinsic kinase domain)
        els.append(rect(43, 24, 7, 78, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(78, 24, 7, 78, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(64, 28, 12, 7.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        # Non-covalently bound JAKs flanking juxtamembrane Box1/Box2 region (distinct gap + dashed contact)
        els += _kinase_bilobe(29, 70, 17, 15, pal, "shade")
        els += _kinase_bilobe(99, 70, 17, 15, pal, "shade")
        els.append(line(38, 70, 42, 70, stroke=s, sw=1.05, role="detail", dash="1.5 1.5"))
        els.append(line(86, 70, 90, 70, stroke=s, sw=1.05, role="detail", dash="1.5 1.5"))
        # Phospho-tyrosine docking sites directly on cytoplasmic receptor tails
        els += _phospho_dots([(46.5, 88), (81.5, 88), (46.5, 98), (81.5, 98)], pal, 2.9)
    elif stage == "stat_dimer":
        els.append(rect(24, 40, 34, 20, rx=8, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(rect(70, 40, 34, 20, rx=8, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(line(58, 46, 70, 54, stroke=s, sw=1.3, role="contour"))
        els.append(line(58, 54, 70, 46, stroke=s, sw=1.3, role="contour"))
        els += _phospho_dots([(59, 42), (69, 58)], pal, 3.2)
        els.append(line(64, 64, 64, 84, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(64, 85, 90, 5.5, pal, "triangle")
        els += _dna_bar(24, 104, 98, pal)
    elif stage == "trimer_rec":
        els += _bilayer(44, 14, pal, gap_ranges=[(37, 46), (60, 69), (83, 92)])
        for x in (38, 61, 84):
            els.append(rect(x, 26, 7, 72, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(64, 24, 8, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        # Non-covalently bound JAKs on flanking juxtamembrane tails
        els += _kinase_bilobe(26, 74, 15, 14, pal, "shade")
        els += _kinase_bilobe(102, 74, 15, 14, pal, "shade")
        els.append(line(34, 74, 37, 74, stroke=s, sw=1.0, role="detail", dash="1.5 1.5"))
        els.append(line(92, 74, 94, 74, stroke=s, sw=1.0, role="detail", dash="1.5 1.5"))
        els += _phospho_dots([(64.5, 92)], pal, 2.8)
    else:  # socs_inhib
        els += _bilayer(36, 13, pal, gap_ranges=[(43, 52)])
        els.append(rect(44, 24, 7, 68, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els += _kinase_bilobe(31, 66, 16, 14, pal, "tint")
        els.append(line(40, 66, 43, 66, stroke=s, sw=1.0, role="detail", dash="1.5 1.5"))
        els.append(polygon(regular_polygon_pts(80, 72, 14, 6, 0), fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(66, 72, 54, 72, stroke=s, sw=1.4, role="contour"))
        els += _arrowhead(53, 72, 180, 5.5, pal, "tbar")
        els += _phospho_dots([(47.5, 84)], pal, 3.0)
    return els


# 11. NF-kB & IKK Signalosome Renderer (Batch 40)
def arch_nfkb_pathway(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "ikk")
    els: List[str] = []

    if kind == "ikk":
        els.append(rect(24, 34, 80, 14, rx=6, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els += _kinase_bilobe(44, 64, 26, 20, pal, "base")
        els += _kinase_bilobe(84, 64, 26, 20, pal, "shade")
        els.append(line(64, 76, 64, 92, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(64, 93, 90, 5.5, pal, "triangle")
        els += _phospho_dots([(44, 102), (84, 102)], pal, 3.5)
    elif kind == "ikb_seq":
        els.append(ellipse(46, 52, 16, 13, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(76, 52, 16, 13, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        # Ankyrin-repeat cradle holding heterodimer
        els.append(path("M 26 62 C 26 94, 102 94, 102 62 L 90 62 C 90 80, 38 80, 38 62 Z", fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        for x in (44, 56, 68, 80):
            els.append(line(x, 76, x, 86, stroke=s, sw=0.95, role="detail"))
        els += _phospho_dots([(32, 54), (96, 54)], pal, 3.0)
    elif kind == "ikb_degrade":
        els.append(rect(24, 52, 26, 24, rx=5, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        for idx, y in enumerate((38, 28)):
            els.append(circle(37, y, 4.5, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        els.append(line(54, 64, 72, 64, stroke=s, sw=1.35, role="contour", dash="3 2"))
        els += _arrowhead(73, 64, 0, 5.5, pal, "triangle")
        # Proteasome barrel
        for y in (46, 56, 66, 76):
            els.append(rect(80, y, 22, 8, rx=3, fill=pal["base"] if y in (56, 66) else pal["shade"], stroke=s, sw=1.25, role="contour"))
    elif kind == "noncanonical":
        els.append(rect(24, 34, 28, 20, rx=6, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(56, 34, 46, 20, rx=6, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(78, 28, 78, 60, stroke=s, sw=1.3, role="detail", dash="3 2"))
        els.append(circle(78, 26, 3.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(line(64, 60, 64, 78, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(64, 79, 90, 5.5, pal, "triangle")
        els.append(rect(34, 86, 26, 16, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(64, 86, 26, 16, rx=5, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
    else:  # tnfr_signalosome
        els += _bilayer(34, 13, pal, gap_ranges=[(45, 53), (60, 68), (75, 83)])
        for x in (46, 61, 76):
            els.append(rect(x, 22, 6, 36, rx=2.5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(40, 62, 48, 14, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(34, 82, 24, 16, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(70, 82, 24, 16, rx=5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
    return els


# 12. Innate Immune Sensor (TLR, cGAS-STING, RIG-I/MAVS) Renderer (Batch 40)
def arch_innate_sensor(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "tlr")
    els: List[str] = []

    if kind == "tlr":
        els += _bilayer(56, 14, pal, gap_ranges=[(45, 54), (74, 83)])
        # Paired horseshoe LRR ectodomains
        els.append(path("M 48 56 C 24 52, 22 22, 46 22 C 56 22, 58 32, 52 36", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(path("M 80 56 C 104 52, 106 22, 82 22 C 72 22, 70 32, 76 36", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(ellipse(64, 34, 10, 6, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(46, 52, 7, 26, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(75, 52, 7, 26, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        # TIR + Myddosome tower
        els.append(circle(49.5, 84, 8, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(78.5, 84, 8, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(46, 95, 36, 12, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
    elif kind == "cgas_sting":
        els += _dna_bar(24, 104, 24, pal, amp=4.4, turns=2.0)
        els.append(ellipse(50, 42, 14, 10, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(78, 42, 14, 10, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 54, 64, 66, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(64, 67, 90, 5.0, pal, "triangle")
        els += _bilayer(76, 13, pal, gap_ranges=[(45, 61), (67, 83)])
        els.append(rect(46, 70, 14, 28, rx=4, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(68, 70, 14, 28, rx=4, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 72, 4.5, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
    elif kind == "rigi_mavs":
        # dsRNA + helicase + CARD + MAVS filament
        els.append(path("M 22 26 Q 44 18 64 26 Q 84 34 106 26", fill="none", stroke=s, sw=1.4, role="contour"))
        els.append(path("M 22 32 Q 44 24 64 32 Q 84 40 106 32", fill="none", stroke=s, sw=1.1, role="detail"))
        els.append(ellipse(64, 50, 20, 12, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 63, 64, 74, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(64, 75, 90, 5.0, pal, "triangle")
        for x in (34, 50, 66, 82, 96):
            els.append(rect(x - 6, 80, 12, 22, rx=4, fill=pal["shade"] if x == 66 else pal["tint"], stroke=s, sw=1.3, role="contour"))
    else:  # tbk1_irf3
        els += _kinase_bilobe(44, 42, 28, 18, pal, "shade")
        els += _kinase_bilobe(84, 42, 28, 18, pal, "shade")
        els.append(line(64, 53, 64, 70, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(64, 71, 90, 5.5, pal, "triangle")
        els.append(rect(34, 78, 28, 18, rx=6, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(66, 78, 28, 18, rx=6, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els += _phospho_dots([(48, 102), (80, 102)], pal, 3.0)
    return els


# 13. Wnt / Frizzled / Destruction Complex Renderer (Batch 41)
def arch_wnt_destruction(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "fzd_lrp")
    els: List[str] = []

    if kind == "fzd_lrp":
        # Frizzled is a Class F 7-TM GPCR paired with single-pass LRP5/6 co-receptor
        els += _bilayer(42, 16, pal, gap_ranges=[(23, 75), (85, 95)])
        fx0, fstep, fhw = 24.0, 7.5, 4.8
        # Serpentine 7-TM loops for Frizzled (N-term CRD at TM1 top -> ICL1/2/3 -> ECL1/2/3 -> C-tail at TM7 bottom)
        icl = [
            f"M {fmt(fx0 + i * fstep + 2.4)} 66 C {fmt(fx0 + i * fstep + 2.4)} 72, {fmt(fx0 + (i + 1) * fstep + 2.4)} 72, {fmt(fx0 + (i + 1) * fstep + 2.4)} 66"
            for i in (0, 2, 4)
        ]
        ecl = [
            f"M {fmt(fx0 + i * fstep + 2.4)} 34 C {fmt(fx0 + i * fstep + 2.4)} 28, {fmt(fx0 + (i + 1) * fstep + 2.4)} 28, {fmt(fx0 + (i + 1) * fstep + 2.4)} 34"
            for i in (1, 3, 5)
        ]
        els.append(path(" ".join(icl), fill="none", stroke=s, sw=1.15, role="contour"))
        els.append(path(" ".join(ecl), fill="none", stroke=s, sw=1.15, role="contour"))
        for i in range(7):
            els.append(rect(fx0 + i * fstep, 34, fhw, 32, rx=2.2, fill=pal["base"], stroke=s, sw=1.2, role="contour"))
        # Extracellular N-terminal CRD + Wnt ligand bridging to LRP5/6
        els.append(ellipse(32, 24, 9, 5.5, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(rect(86, 24, 8, 52, rx=3.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(68, 25, 11, 6.5, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        # Intracellular Dishevelled (Dvl) recruited to Frizzled + LRP6 PPPSP phosphorylation
        els.append(rect(34, 78, 34, 16, rx=6, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els += _phospho_dots([(90, 82), (90, 92)], pal, 3.0)
    elif kind == "destruction":
        # Axin scaffold cradle + APC + GSK3 + CK1 + beta-catenin
        els.append(path("M 22 86 C 28 104, 100 104, 106 86 L 98 78 C 90 92, 38 92, 30 78 Z", fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(38, 66, 11, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(90, 66, 11, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(52, 48, 24, 28, rx=6, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(line(56, 62, 72, 62, stroke=s, sw=0.95, role="detail"))
        els += _phospho_dots([(58, 40), (70, 40), (64, 32)], pal, 3.0)
    elif kind == "bcat_tcf":
        els += _dna_bar(22, 106, 94, pal)
        els.append(rect(42, 70, 44, 16, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(50, 78, 78, 78, stroke=s, sw=0.95, role="detail"))
        els.append(ellipse(64, 48, 24, 13, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(36, 44, 8, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(circle(92, 44, 8, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
    else:  # pcp_polarity
        els.append(rect(20, 34, 36, 60, rx=8, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(72, 34, 36, 60, rx=8, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(52, 46, 8, 36, rx=3, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(68, 46, 8, 36, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(line(60, 56, 68, 56, stroke=s, sw=1.1, role="detail"))
        els.append(line(60, 72, 68, 72, stroke=s, sw=1.1, role="detail"))
        els.append(line(26, 22, 100, 22, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(102, 22, 0, 6.0, pal, "triangle")
    return els


# 14. Notch-Delta Juxtacrine Cleavage Renderer (Batch 41)
def arch_notch_cleavage(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "juxtacrine")
    els: List[str] = []

    if kind == "juxtacrine":
        els += _bilayer(20, 12, pal, gap_ranges=[(59, 69)])
        els += _bilayer(76, 12, pal, gap_ranges=[(59, 69)])
        # Delta from top cell
        els.append(rect(60, 26, 8, 22, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(64, 52, 10, 6, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        # Notch from bottom cell
        els.append(rect(60, 60, 8, 34, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(48, 96, 32, 12, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        if p.get("cleave"):
            els.append(line(42, 70, 86, 70, stroke=s, sw=1.2, role="detail", dash="3 2"))
            els.append(circle(86, 70, 4.5, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
    elif kind == "gamma_sec":
        els += _bilayer(42, 18, pal, gap_ranges=[(41, 87)])
        els.append(rect(60, 32, 8, 42, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(42, 40, 14, 24, rx=4, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(72, 40, 14, 24, rx=4, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(line(36, 52, 92, 52, stroke=s, sw=1.1, role="detail", dash="2.5 2"))
        els.append(line(64, 76, 64, 88, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(64, 89, 90, 5.0, pal, "triangle")
        els.append(rect(48, 94, 32, 12, rx=5, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
    else:  # nicd_rbpj
        els += _dna_bar(22, 106, 94, pal)
        els.append(rect(46, 70, 36, 16, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(54, 78, 74, 78, stroke=s, sw=0.95, role="detail"))
        els.append(ellipse(64, 50, 22, 12, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(rect(40, 26, 48, 12, rx=5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(line(64, 38, 64, 42, stroke=s, sw=1.05, role="detail"))
        els.append(line(64, 62, 64, 70, stroke=s, sw=1.05, role="detail"))
    return els


# 15. Hedgehog Cilium / TGF-beta SMAD / Hippo YAP-TAZ Renderer (Batch 41)
def arch_hh_tgfb_hippo(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "cilium_hh")
    els: List[str] = []

    if kind == "cilium_hh":
        # Primary cilium membrane finger
        els.append(path("M 20 96 L 42 96 L 42 36 C 42 18, 86 18, 86 36 L 86 96 L 108 96", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(rect(56, 36, 4, 62, rx=2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(rect(68, 36, 4, 62, rx=2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(line(48, 96, 80, 96, stroke=s, sw=1.1, role="detail"))
        els.append(rect(36, 46, 12, 18, rx=4, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(80, 54, 12, 18, rx=4, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(26, 54, 6, fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
        els.append(ellipse(64, 28, 10, 6, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
    elif kind == "tgfb_smad":
        els += _bilayer(42, 14, pal, gap_ranges=[(31, 40), (47, 56), (71, 80), (87, 96)])
        for x, fk in [(32, "base"), (48, "shade"), (72, "shade"), (88, "base")]:
            els.append(rect(x, 28, 7, 42, rx=3, fill=pal[fk], stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(64, 24, 14, 6.5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(48, 86, 9, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(80, 86, 9, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 98, 9.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els += _phospho_dots([(36, 86), (92, 86)], pal, 2.8)
    elif kind == "hippo_on":
        els += _kinase_bilobe(64, 28, 34, 16, pal, "base")
        els.append(line(64, 38, 64, 48, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(64, 49, 90, 5.0, pal, "triangle")
        els += _kinase_bilobe(64, 60, 34, 16, pal, "shade")
        els.append(line(64, 70, 64, 82, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(64, 83, 90, 5.0, pal, "tbar")
        els.append(rect(36, 90, 56, 16, rx=6, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els += _phospho_dots([(46, 98), (82, 98)], pal, 3.0)
    else:  # hippo_off_yap_tead
        els += _dna_bar(22, 106, 96, pal)
        els.append(rect(44, 72, 40, 16, rx=5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(52, 80, 76, 80, stroke=s, sw=0.95, role="detail"))
        els.append(ellipse(50, 48, 16, 11, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(78, 48, 16, 11, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 60, 64, 70, stroke=s, sw=1.2, role="detail"))
    return els


# 16. Ion Channel Renderer (Batch 42)
def arch_ion_channel(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "voltage_gated")
    els: List[str] = []

    if kind == "voltage_gated":
        # Tetrameric/4-domain pore + flanking S4 voltage-sensor paddles + S4-S5 linkers
        els += _bilayer(46, 22, pal, gap_ranges=[(25, 103)])
        # Flanking voltage-sensor paddles (S1-S4) with positively charged S4 gating ticks
        els.append(rect(26, 36, 11, 42, rx=4, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(91, 36, 11, 42, rx=4, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        # S4-S5 intracellular linkers connecting VSD paddles to central pore
        els.append(line(37, 74, 42, 74, stroke=s, sw=1.3, role="contour"))
        els.append(line(86, 74, 91, 74, stroke=s, sw=1.3, role="contour"))
        # Tetrameric 4-domain central pore (2 outer + 2 inner pore helices with selectivity filter constriction)
        els.append(rect(42, 34, 8, 46, rx=3.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(51, 36, 6.5, 42, rx=3, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(rect(70.5, 36, 6.5, 42, rx=3, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(rect(78, 34, 8, 46, rx=3.5, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        # Ion flow arrow (influx points down at bottom; efflux points up at top!)
        is_in = p.get("dir", "in") == "in"
        if is_in:
            els.append(line(64, 22, 64, 94, stroke=s, sw=1.35, role="contour"))
            els += _arrowhead(64, 96, 90, 6.0, pal, "triangle")
            els.append(circle(64, 29, 4.0, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        else:
            els.append(line(64, 96, 64, 24, stroke=s, sw=1.35, role="contour"))
            els += _arrowhead(64, 22, -90, 6.0, pal, "triangle")
            els.append(circle(64, 90, 4.0, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        # S4 positive charge ticks (batched into 1 path for lean primitive count)
        tick_cmds = []
        for y in (45, 55, 65):
            tick_cmds.append(f"M 29.5 {y} L 33.5 {y} M 31.5 {y - 2} L 31.5 {y + 2}")
            tick_cmds.append(f"M 94.5 {y} L 98.5 {y} M 96.5 {y - 2} L 96.5 {y + 2}")
        els.append(path(" ".join(tick_cmds), fill="none", stroke=s, sw=0.95, role="detail"))
        if p.get("ball_gate"):
            els.append(path("M 49 80 C 49 95, 56 95, 60 87", fill="none", stroke=s, sw=1.2, role="detail"))
            els.append(circle(64, 83, 5.2, fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
    elif kind == "ligand_gated":
        # Pentameric Cys-loop (nAChR/GABAA/GlyR: 5 subunits), tetrameric iGluR (4), or trimeric ASIC (3)
        subunits = p.get("subunits", 5)
        els += _bilayer(52, 20, pal, gap_ranges=[(38, 90)])
        # Rear/mid ectodomain subunit lobes arranged in a ring around the central vestibule
        if subunits == 5:
            # 5 distinct subunits around central pore (back-center + 2 mid-flank + 2 front-outer)
            els.append(ellipse(64, 26, 7.5, 11, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
            els.append(ellipse(50, 29, 8.0, 13, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
            els.append(ellipse(78, 29, 8.0, 13, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
            els.append(path("M 34 26 C 34 38, 39 50, 42 52 L 42 84 L 54 84 L 54 46 C 48 44, 46 32, 46 26 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
            els.append(path("M 94 26 C 94 38, 89 50, 86 52 L 86 84 L 74 84 L 74 46 C 80 44, 82 32, 82 26 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        elif subunits == 4:
            # Tetrameric iGluR (NMDA/AMPA/Kainate: 4 subunits)
            els.append(ellipse(53, 28, 8.5, 12, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
            els.append(ellipse(75, 28, 8.5, 12, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
            els.append(path("M 34 26 L 48 26 L 54 84 L 42 84 L 40 52 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
            els.append(path("M 94 26 L 80 26 L 74 84 L 86 84 L 88 52 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        else:
            # Trimeric (ASIC: 3 subunits)
            els.append(ellipse(64, 27, 9.0, 11.5, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
            els.append(path("M 36 28 L 52 28 L 56 84 L 44 84 L 42 52 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
            els.append(path("M 92 28 L 76 28 L 72 84 L 84 84 L 86 52 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        # Agonist molecules bound at extracellular subunit interfaces
        els.append(circle(38, 37, 4.8, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(circle(90, 37, 4.8, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        # Central ion conduction path
        els.append(line(64, 34, 64, 98, stroke=s, sw=1.3, role="contour", dash=p.get("dash")))
        els += _arrowhead(64, 99, 90, 5.5, pal, "triangle")
        if p.get("mg_plug"):
            els.append(circle(64, 62, 5.2, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
    elif kind == "piezo_dome":
        els += _bilayer(58, 16, pal, curved=-18, gap_ranges=[(51, 77)])
        # Three propeller blades radiating from central cap
        els.append(ellipse(64, 38, 12, 8, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(path("M 52 42 C 36 48, 26 56, 22 68", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(path("M 76 42 C 92 48, 102 56, 106 68", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(rect(52, 46, 9, 32, rx=4, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(67, 46, 9, 32, rx=4, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 52, 64, 96, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(64, 97, 90, 5.0, pal, "triangle")
    elif kind == "aquaporin":
        # Aquaporin tetramer (4 monomers in membrane) with central hourglass NPA constriction
        els += _bilayer(44, 24, pal, gap_ranges=[(27, 101)])
        # Outer 2 flanking monomers of the tetramer
        els.append(rect(28, 36, 11, 40, rx=4, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(rect(89, 36, 11, 40, rx=4, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        # Central 2 monomers cut away to reveal the hourglass water channel + NPA constriction loops
        els.append(path("M 42 34 L 54 34 C 54 44, 60 50, 60 56 C 60 62, 54 68, 54 78 L 42 78 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(path("M 86 34 L 74 34 C 74 44, 68 50, 68 56 C 68 62, 74 68, 74 78 L 86 78 Z", fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        # NPA half-helix constriction loops meeting at bilayer midplane (y=56)
        els.append(circle(58, 56, 2.8, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(70, 56, 2.8, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        # Single-file water molecules passing through hourglass NPA constriction
        for y in (30, 43, 56, 69, 84):
            els.append(circle(64, y, 3.4, fill=pal["shade"] if y == 56 else pal["tint"], stroke=s, sw=1.05, role="detail"))
    elif kind == "cftr":
        els += _bilayer(36, 18, pal, gap_ranges=[(41, 87)])
        els.append(rect(42, 28, 14, 38, rx=4, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(72, 28, 14, 38, rx=4, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(38, 70, 22, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(68, 70, 22, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(64, 96, 18, 8, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els += _phospho_dots([(54, 96), (64, 96), (74, 96)], pal, 2.5)
    else:  # top_down_pentamer / connexon
        n = p.get("subunits", 5)
        for i in range(n):
            ang = math.radians(-90 + 360.0 * i / n)
            cx = 64 + 24 * math.cos(ang)
            cy = 64 + 24 * math.sin(ang)
            els.append(circle(cx, cy, 13, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
            els.append(circle(cx, cy, 5, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(circle(64, 64, 11, fill=WHITE_LUMEN, stroke=s, sw=1.35, role="contour", data_role="lumen"))
        els.append(circle(64, 64, 4.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    return els


# 17. Transporter & ATPase Pump Renderer (Batch 42)
def arch_transporter_pump(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "abc_inward")
    els: List[str] = []

    if kind in ("abc_inward", "abc_outward"):
        # 2 transmembrane domains (TMDs) + 2 intracellular nucleotide-binding domains (NBDs) binding 2 ATP
        els += _bilayer(40, 20, pal, gap_ranges=[(35, 93)])
        if kind == "abc_inward":
            # Inward-facing (open to cytosol), NBDs separated with approaching ATP
            els.append(polygon([(46, 30), (60, 30), (50, 74), (36, 74)], fill=pal["base"], stroke=s, sw=1.4, role="contour"))
            els.append(polygon([(68, 30), (82, 30), (92, 74), (78, 74)], fill=pal["base"], stroke=s, sw=1.4, role="contour"))
            els.append(rect(32, 78, 22, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
            els.append(rect(74, 78, 22, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
            # Two unbound/approaching ATP pentagons in the cytosolic cleft between NBDs
            els.append(polygon(regular_polygon_pts(59, 86, 4.2, 5, -90), fill=pal["tint"], stroke=s, sw=1.05, role="detail"))
            els.append(polygon(regular_polygon_pts(69, 86, 4.2, 5, -90), fill=pal["tint"], stroke=s, sw=1.05, role="detail"))
        else:
            # Outward-facing (open to extracellular), NBDs tightly dimerized sandwiching 2 ATP molecules
            els.append(polygon([(36, 30), (50, 30), (60, 74), (46, 74)], fill=pal["base"], stroke=s, sw=1.4, role="contour"))
            els.append(polygon([(78, 30), (92, 30), (82, 74), (68, 74)], fill=pal["base"], stroke=s, sw=1.4, role="contour"))
            els.append(rect(42, 78, 20, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
            els.append(rect(66, 78, 20, 16, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
            # Two ATP molecules sandwiched at the NBD1-NBD2 dimer interface
            els.append(polygon(regular_polygon_pts(64, 82, 4.0, 5, -90), fill=pal["tint"], stroke=s, sw=1.05, role="detail"))
            els.append(polygon(regular_polygon_pts(64, 90, 4.0, 5, -90), fill=pal["tint"], stroke=s, sw=1.05, role="detail"))
        els.append(circle(64, 52, 4.8, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
        els.append(line(64, 64, 64, 24, stroke=s, sw=1.25, role="detail"))
        els += _arrowhead(64, 23, -90, 5.0, pal, "triangle")
    elif kind == "p_type_atpase":
        # P-type ATPase with explicit ion stoichiometry (e.g. Na+/K+-ATPase: 3 Na+ out, 2 K+ in)
        out_n = p.get("out_count", 3)
        in_n = p.get("in_count", 2)
        els += _bilayer(42, 18, pal, gap_ranges=[(43, 85)])
        els.append(rect(44, 34, 40, 34, rx=6, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        # Cytoplasmic A, P (phosphorylated), and N (nucleotide-binding) domains
        els.append(circle(46, 84, 10, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(64, 90, 11, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(82, 84, 10, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els += _phospho_dots([(64, 102)], pal, 2.8)
        # Efflux arrow + exact exported ion count (e.g. 3 Na+ out)
        els.append(line(56, 68, 56, 26, stroke=s, sw=1.3, role="contour"))
        els += _arrowhead(56, 24, -90, 5.0, pal, "triangle")
        for i in range(out_n):
            ix = 44 + i * 9 if out_n == 3 else (49 + i * 10 if out_n == 2 else 56)
            els.append(circle(ix, 18, 3.0, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        # Influx arrow + exact imported ion count (e.g. 2 K+ in)
        if in_n > 0:
            els.append(line(72, 24, 72, 66, stroke=s, sw=1.3, role="contour"))
            els += _arrowhead(72, 68, 90, 5.0, pal, "triangle")
            for i in range(in_n):
                ix = 68 + i * 9 if in_n == 2 else 72
                els.append(circle(ix, 76, 3.0, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    elif kind == "v_f_atpase":
        els += _bilayer(34, 16, pal, gap_ranges=[(47, 81)])
        els.append(rect(48, 26, 32, 30, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(60, 56, 8, 18, rx=3, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(64, 88, 24, 14, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        for x in (48, 64, 80):
            els.append(line(x, 76, x, 100, stroke=s, sw=0.95, role="detail"))
        els.append(path("M 42 66 Q 64 58 86 66", fill="none", stroke=s, sw=1.1, role="detail"))
        els += _arrowhead(86, 66, 20, 4.5, pal, "triangle")
    elif kind in ("symporter", "antiporter", "uniporter"):
        els += _bilayer(46, 22, pal, gap_ranges=[(39, 89)])
        els.append(rect(40, 36, 48, 42, rx=10, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        if kind == "uniporter":
            els.append(line(64, 24, 64, 96, stroke=s, sw=1.4, role="contour"))
            els += _arrowhead(64, 97, 90, 6.0, pal, "triangle")
            els.append(circle(64, 57, 5, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
            els.append(line(48, 44, 48, 70, stroke=s, sw=0.95, role="detail"))
            els.append(line(80, 44, 80, 70, stroke=s, sw=0.95, role="detail"))
        elif kind == "symporter":
            els.append(line(54, 24, 54, 96, stroke=s, sw=1.4, role="contour"))
            els.append(line(74, 24, 74, 96, stroke=s, sw=1.4, role="contour"))
            els += _arrowhead(54, 97, 90, 5.5, pal, "triangle")
            els += _arrowhead(74, 97, 90, 5.5, pal, "triangle")
            els.append(circle(54, 57, 4.2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
            els.append(polygon(regular_polygon_pts(74, 57, 4.8, 4, 0), fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        else:  # antiporter
            els.append(line(54, 24, 54, 96, stroke=s, sw=1.4, role="contour"))
            els.append(line(74, 96, 74, 24, stroke=s, sw=1.4, role="contour"))
            els += _arrowhead(54, 97, 90, 5.5, pal, "triangle")
            els += _arrowhead(74, 23, -90, 5.5, pal, "triangle")
            els.append(circle(54, 57, 4.2, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
            els.append(circle(74, 57, 4.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    else:  # stim_orai
        els += _bilayer(26, 13, pal, gap_ranges=[(51, 77)])
        els += _bilayer(88, 13, pal, gap_ranges=[(45, 83)])
        els.append(rect(52, 20, 8, 24, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(68, 20, 8, 24, rx=3, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(line(56, 44, 56, 86, stroke=s, sw=1.35, role="contour"))
        els.append(line(72, 44, 72, 86, stroke=s, sw=1.35, role="contour"))
        els.append(rect(46, 84, 36, 18, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 64, 4.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    return els


# 18. Post-Translational Modification (PTM) Renderer (Batch 43)
def arch_ptm_tag(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    ptm = p.get("ptm", "phospho")
    els: List[str] = []

    # Base substrate protein body (unless lipid anchor or cleavage)
    if ptm not in ("palmitoyl", "prenyl", "cleavage", "e1e2e3", "disulfide"):
        els.append(ellipse(46, 74, 24, 18, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(ellipse(42, 74, 12, 9, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(line(32, 74, 60, 74, stroke=s, sw=0.95, role="detail"))
        els.append(circle(30, 82, 2.8, fill=pal["shade"], stroke=s, sw=0.95, role="detail"))
        els.append(circle(62, 62, 3.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(line(64, 60, 74, 52, stroke=s, sw=1.35, role="contour"))

    if ptm == "phospho":
        n = p.get("count", 1)
        coords = [(84, 44)] if n == 1 else ([(80, 42), (96, 54)] if n == 2 else [(78, 36), (94, 46), (88, 64)])
        for cx, cy in coords:
            els.append(circle(cx, cy, 9.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
            els.append(circle(cx, cy, 4.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    elif ptm in ("ub_k48", "ub_k63", "ub_m1", "ub_branch"):
        if ptm == "ub_k48":
            pts = [(78, 52), (92, 46), (82, 34), (96, 28)]
        elif ptm == "ub_k63":
            pts = [(76, 54), (86, 44), (96, 34), (104, 24)]
        elif ptm == "ub_m1":
            pts = [(76, 56), (86, 56), (96, 56), (106, 56)]
        else:
            pts = [(78, 50), (92, 42), (76, 32), (98, 26)]
        for i in range(len(pts) - 1):
            els.append(line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], stroke=s, sw=1.3, role="contour"))
        for i, (cx, cy) in enumerate(pts):
            els.append(circle(cx, cy, 6.2, fill=pal["shade"] if i % 2 == 0 else pal["tint"], stroke=s, sw=1.25, role="contour"))
    elif ptm == "sumo":
        els.append(polygon(regular_polygon_pts(86, 44, 12, 6, 0), fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(86, 44, 5.5, 6, 0), fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
    elif ptm == "acetyl":
        els.append(polygon([(74, 52), (88, 38), (102, 46), (90, 58)], fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(96, 32, 4.5, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
    elif ptm == "methyl":
        deg = p.get("degree", 3)
        for i in range(deg):
            ang = math.radians(-110 + i * 55)
            mx, my = 84 + 14 * math.cos(ang), 44 + 14 * math.sin(ang)
            els.append(line(74, 52, mx, my, stroke=s, sw=1.25, role="contour"))
            els.append(circle(mx, my, 5.5, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
    elif ptm == "oglcnac":
        els.append(rect(74, 34, 22, 22, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(74, 34, 96, 56, stroke=s, sw=1.0, role="detail"))
        els.append(circle(85, 45, 4, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    elif ptm == "nglycan":
        # Branched antennary glycan tree
        els.append(rect(72, 48, 8, 8, rx=1.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        els.append(rect(82, 42, 8, 8, rx=1.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        els.append(circle(94, 36, 4.5, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(line(94, 31, 94, 22, stroke=s, sw=1.1, role="detail"))
        els.append(line(98, 36, 106, 36, stroke=s, sw=1.1, role="detail"))
        els.append(circle(94, 20, 4.2, fill=pal["base"], stroke=s, sw=1.1, role="contour"))
        els.append(polygon(regular_polygon_pts(106, 36, 4.8, 4, 0), fill=pal["shade"], stroke=s, sw=1.1, role="contour"))
    elif ptm == "parp":
        pts = [(74, 52), (84, 42), (96, 44), (104, 32), (86, 26)]
        els.append(polyline(pts[:4], stroke=s, sw=1.3, role="contour"))
        els.append(line(84, 42, 86, 26, stroke=s, sw=1.3, role="contour"))
        for cx, cy in pts[1:]:
            els.append(polygon(regular_polygon_pts(cx, cy, 5.2, 5, -90), fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
    elif ptm == "palmitoyl":
        els += _bilayer(24, 18, pal)
        els.append(ellipse(64, 86, 26, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        # Zig-zag acyl chains inserting into bilayer
        els.append(polyline([(52, 70), (48, 60), (54, 50), (48, 40), (52, 32)], stroke=s, sw=1.4, role="contour"))
        els.append(polyline([(76, 70), (72, 60), (78, 50), (72, 40), (76, 32)], stroke=s, sw=1.4, role="contour"))
        els.append(circle(52, 70, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(76, 70, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    elif ptm == "prenyl":
        els += _bilayer(24, 18, pal)
        els.append(circle(64, 86, 18, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(64, 86, 8, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(line(56, 86, 72, 86, stroke=s, sw=0.95, role="detail"))
        els.append(path("M 64 68 C 54 60, 74 52, 64 44 C 56 38, 72 34, 64 30", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(circle(64, 68, 4, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
    elif ptm == "cleavage":
        els.append(rect(22, 52, 34, 24, rx=6, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(rect(72, 52, 34, 24, rx=6, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(line(64, 24, 64, 102, stroke=s, sw=1.2, role="detail", dash="3 2.5"))
        # Protease scissors blades
        els.append(line(54, 34, 74, 48, stroke=s, sw=1.45, role="contour"))
        els.append(line(74, 34, 54, 48, stroke=s, sw=1.45, role="contour"))
        els.append(circle(52, 30, 3.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(76, 30, 3.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(64, 41, 3.5, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
    elif ptm == "e1e2e3":
        for i, (cx, fk) in enumerate([(28, "tint"), (64, "base"), (100, "shade")]):
            els.append(rect(cx - 11, 52, 22, 28, rx=5, fill=pal[fk], stroke=s, sw=1.35, role="contour"))
            els.append(circle(cx, 38, 6.5, fill=pal["shade"] if i == 2 else pal["tint"], stroke=s, sw=1.2, role="contour"))
            if i < 2:
                els.append(line(cx + 9, 38, cx + 25, 38, stroke=s, sw=1.25, role="detail"))
                els += _arrowhead(cx + 26, 38, 0, 4.5, pal, "triangle")
    elif ptm == "disulfide":
        els.append(circle(38, 64, 18, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(38, 64, 8, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(circle(90, 64, 18, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(90, 64, 8, fill=pal["base"], stroke=s, sw=0.95, role="detail"))
        els.append(line(56, 60, 72, 60, stroke=s, sw=1.4, role="contour"))
        els.append(line(56, 68, 72, 68, stroke=s, sw=1.4, role="contour"))
        els.append(circle(60, 64, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(68, 64, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    else:  # nitrosyl / hydroxylation / citrullination
        els.append(circle(84, 44, 8, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(98, 44, 8, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(line(84, 44, 98, 44, stroke=s, sw=1.0, role="detail"))
    return els


# 19. Cell-Cell Communication Renderer (Batch 44)
def arch_cell_comm(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    mode = p.get("mode", "paracrine")
    els: List[str] = []

    if mode == "autocrine":
        els.append(circle(64, 72, 26, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(64, 74, 10, fill=pal["base"], stroke=s, sw=1.2, role="detail"))
        els.append(rect(70, 43, 8, 6, rx=2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(path("M 52 46 C 34 18, 94 18, 76 44", fill="none", stroke=s, sw=1.45, role="contour"))
        els += _arrowhead(75, 45, 118, 6.0, pal, "triangle")
        for cx, cy in [(46, 30), (64, 24), (82, 30)]:
            els.append(circle(cx, cy, 3.5, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
    elif mode == "paracrine":
        els.append(circle(32, 64, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(32, 64, 6, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(96, 64, 16, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(96, 64, 6, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        for cx, cy in [(56, 52), (64, 64), (58, 76), (72, 56), (70, 72)]:
            els.append(circle(cx, cy, 3.0, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(line(52, 64, 76, 64, stroke=s, sw=1.25, role="detail", dash="3 2"))
        els += _arrowhead(77, 64, 0, 5.0, pal, "triangle")
    elif mode == "endocrine":
        els.append(circle(28, 36, 12, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(18, 56, 92, 16, rx=7, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(100, 92, 12, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        for cx in (36, 54, 72, 90):
            els.append(circle(cx, 64, 3.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(line(28, 49, 28, 55, stroke=s, sw=1.2, role="detail"))
        els.append(line(100, 73, 100, 79, stroke=s, sw=1.2, role="detail"))
    elif mode == "juxtacrine":
        els.append(rect(18, 34, 36, 60, rx=14, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(rect(74, 34, 36, 60, rx=14, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(rect(54, 58, 10, 12, rx=3, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(path("M 74 54 L 64 54 L 64 74 L 74 74", fill="none", stroke=s, sw=1.4, role="contour"))
        els.append(circle(34, 64, 7, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(94, 64, 7, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els.append(line(42, 64, 52, 64, stroke=s, sw=0.95, role="detail"))
        els.append(line(76, 64, 86, 64, stroke=s, sw=0.95, role="detail"))
    elif mode == "synaptic":
        # Presynaptic bulb top + vesicles + cleft + postsynaptic membrane bottom
        els.append(path("M 46 20 L 46 38 C 30 44, 30 62, 64 62 C 98 62, 98 44, 82 38 L 82 20", fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        for cx, cy in [(52, 46), (64, 42), (76, 46), (58, 54), (70, 54)]:
            els.append(circle(cx, cy, 4.0, fill=pal["base"], stroke=s, sw=1.05, role="detail"))
        els.append(path("M 26 84 C 42 74, 86 74, 102 84 L 102 104 L 26 104 Z", fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        for cx in (46, 64, 82):
            els.append(rect(cx - 4, 74, 8, 9, rx=2, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
    elif mode == "nanotube":
        els.append(circle(30, 64, 14, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(30, 64, 5.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
        els.append(circle(98, 64, 14, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(98, 64, 5.5, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els.append(rect(44, 60, 40, 8, rx=2, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        for cx in (54, 64, 74):
            els.append(circle(cx, 64, 2.8, fill=pal["shade"], stroke=s, sw=0.95, role="detail"))
    elif mode == "exosome":
        els.append(circle(30, 64, 16, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(30, 64, 8, fill=pal["base"], stroke=s, sw=1.1, role="detail"))
        els.append(circle(98, 64, 16, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        for cx, cy in [(56, 56), (66, 66), (76, 58)]:
            els.append(circle(cx, cy, 5.5, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
            els.append(circle(cx, cy, 2.0, fill=pal["shade"], stroke="none"))
    elif mode == "chemotaxis":
        # Polarized migrating cell moving up a dot gradient
        els.append(path("M 26 64 C 26 52, 46 44, 66 48 C 80 51, 86 64, 80 76 C 68 82, 46 80, 26 64 Z", fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(46, 64, 7, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
        for cx, cy, r in [(92, 46, 3.0), (102, 54, 4.0), (96, 66, 3.5), (106, 74, 4.5), (90, 80, 2.8)]:
            els.append(circle(cx, cy, r, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        els.append(line(32, 30, 96, 30, stroke=s, sw=1.3, role="detail"))
        els += _arrowhead(98, 30, 0, 5.5, pal, "triangle")
    elif mode == "contact_inhib":
        for i in range(3):
            for j in range(2):
                els.append(rect(22 + i * 28, 36 + j * 28, 26, 26, rx=5, fill=pal["tint"] if (i + j) % 2 == 0 else pal["base"], stroke=s, sw=1.35, role="contour"))
                els.append(circle(35 + i * 28, 49 + j * 28, 4.5, fill=pal["shade"], stroke=s, sw=0.95, role="detail"))
    else:  # quorum / collective
        coords = [(36, 40), (64, 34), (92, 42), (34, 72), (64, 68), (94, 74), (50, 96), (78, 96)]
        for i, (cx, cy) in enumerate(coords):
            els.append(circle(cx, cy, 8.5, fill=pal["base"] if i % 2 == 0 else pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(path("M 40 64 A 24 24 0 1 0 88 64 A 24 24 0 1 0 40 64", fill="none", stroke=s, sw=1.0, role="detail", dash="3 3"))
        els.append(path("M 26 64 A 38 38 0 1 0 102 64 A 38 38 0 1 0 26 64", fill="none", stroke=s, sw=1.0, role="detail", dash="4 3"))
    return els


# 20. Immune Receptor, Costimulation & Checkpoint Renderer (Batch 45)
def arch_immune_receptor(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "tcr_cd3")
    els: List[str] = []

    if kind == "tcr_cd3":
        # TCR alpha/beta heterodimer (V/C Ig domains, short tail, no ITAM) + CD3 delta/epsilon, gamma/epsilon (1 ITAM each) + zeta/zeta (3 ITAMs each)
        els += _bilayer(50, 14, pal, gap_ranges=[(29, 99)])
        # Central TCR alpha/beta with V/C Ig domain constriction and interchain disulfide
        els.append(rect(56, 22, 6.5, 48, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(rect(65.5, 22, 6.5, 48, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(line(56, 35, 72, 35, stroke=s, sw=0.95, role="detail"))
        # Flanking CD3 delta-epsilon (left) and CD3 gamma-epsilon (right) with 1 ITAM each
        for x in (31, 41, 81, 91):
            els.append(rect(x, 38, 5.8, 46, rx=2.5, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
            els.append(rect(x + 0.4, 76, 5.0, 5.5, rx=1.2, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        # Central CD3 zeta-zeta homodimer (short ecto, long cytoplasmic tails with 3 ITAMs each!)
        els.append(rect(58.5, 71, 4.2, 35, rx=1.8, fill=pal["base"], stroke=s, sw=1.2, role="contour"))
        els.append(rect(65.3, 71, 4.2, 35, rx=1.8, fill=pal["base"], stroke=s, sw=1.2, role="contour"))
        # 3 ITAM bars on each zeta chain (batched into 1 path for lean primitive count)
        itam_cmds = []
        for y in (78, 88, 98):
            itam_cmds.append(f"M 57.5 {y} L 63.7 {y} M 64.3 {y} L 70.5 {y}")
        els.append(path(" ".join(itam_cmds), fill="none", stroke=s, sw=1.35, role="detail"))
    elif kind == "bcr":
        # Y-shaped membrane Ig (paired heavy + light chain Fab arms + Fc stem) + Ig-alpha/Ig-beta ITAMs
        els += _bilayer(56, 14, pal, gap_ranges=[(42, 86)])
        # Fc stem
        els.append(rect(60, 44, 8, 34, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        # Left & right Y-shape Fab arms (heavy chain + light chain)
        els.append(polygon([(61, 46), (56, 42), (40, 24), (46, 20)], fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(polygon([(52, 40), (47, 44), (34, 29), (39, 25)], fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        els.append(polygon([(67, 46), (72, 42), (88, 24), (82, 20)], fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(polygon([(76, 40), (81, 44), (94, 29), (89, 25)], fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
        # Flanking Ig-alpha / Ig-beta (CD79A/B) with cytoplasmic ITAM phospho-dots
        els.append(rect(44, 48, 6, 40, rx=2.5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els.append(rect(78, 48, 6, 40, rx=2.5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        els += _phospho_dots([(47, 94), (81, 94)], pal, 3.2)
    elif kind == "checkpoint":
        # PD-1 / PD-L1 trans-interaction across opposing membranes + ITIM/ITSM recruiting SHP2 -> T-bar
        els += _bilayer(22, 12, pal, gap_ranges=[(59, 69)])
        els += _bilayer(76, 12, pal, gap_ranges=[(59, 69)])
        # Top cell ligand (PD-L1) with IgV ectodomain
        els.append(rect(60.5, 26, 7, 19, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(64, 48, 9.5, 5.5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
        # Bottom T-cell receptor (PD-1) with IgV ectodomain engaging in trans
        els.append(rect(60.5, 62, 7, 30, rx=3, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(ellipse(64, 58, 9.5, 5.5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        # Cytoplasmic ITIM/ITSM recruiting SHP2 phosphatase -> flat T-bar inhibition
        els.append(circle(64, 98, 7.5, fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(line(73, 98, 96, 98, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(97, 98, 0, 5.5, pal, "tbar")
    elif kind == "costim":
        els += _bilayer(22, 12, pal, gap_ranges=[(51, 76)])
        els += _bilayer(76, 12, pal, gap_ranges=[(51, 76)])
        for x in (52, 68):
            els.append(rect(x, 28, 7, 22, rx=3, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
            els.append(rect(x, 56, 7, 36, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(line(64, 94, 64, 106, stroke=s, sw=1.35, role="contour"))
        els += _arrowhead(64, 107, 90, 5.5, pal, "triangle")
    elif kind == "fcr":
        els += _bilayer(54, 14, pal, gap_ranges=[(57, 71)])
        els.append(rect(58, 36, 12, 44, rx=4, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        # Antibody Fc bound on top
        els.append(line(64, 36, 48, 20, stroke=s, sw=1.45, role="contour"))
        els.append(line(64, 36, 80, 20, stroke=s, sw=1.45, role="contour"))
        els += _kinase_bilobe(64, 94, 28, 15, pal, "shade")
    else:  # lat_signalosome / zap70
        els += _bilayer(24, 13, pal, gap_ranges=[(59, 69)])
        els.append(rect(60, 28, 8, 56, rx=3, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        for i, y in enumerate((50, 66, 82)):
            els += _phospho_dots([(52, y), (76, y)], pal, 2.8)
            els.append(circle(36, y, 7, fill=pal["tint"] if i % 2 == 0 else pal["shade"], stroke=s, sw=1.25, role="contour"))
            els.append(circle(92, y, 7, fill=pal["shade"] if i % 2 == 0 else pal["tint"], stroke=s, sw=1.25, role="contour"))
    return els


# 21. Complement, MAC Pore & Inflammasome Wheel Renderer (Batch 45)
def arch_complement_inflammasome(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "inflammasome")
    els: List[str] = []

    if kind == "inflammasome":
        # 3-layer inflammasome wheel: outer NLRP3/NLRC4 LRR+NACHT spokes + middle ASC adaptor ring + central pro-caspase-1 core
        n = p.get("spokes", 7)
        spoke_cmds = []
        for i in range(n):
            ang = math.radians(-90 + 360.0 * i / n)
            x1, y1 = 64 + 17 * math.cos(ang), 64 + 17 * math.sin(ang)
            x2, y2 = 64 + 37 * math.cos(ang), 64 + 37 * math.sin(ang)
            spoke_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
            els.append(circle(x2, y2, 6.2, fill=pal["base"], stroke=s, sw=1.25, role="contour"))
        els.append(path(" ".join(spoke_cmds), fill="none", stroke=s, sw=1.35, role="contour"))
        # Middle ASC adaptor ring (PYD-CARD bridge)
        els.append(circle(64, 64, 18.5, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        # Inner pro-caspase-1 catalytic core subunits
        els.append(circle(64, 64, 10.5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        for ang_deg in (0, 120, 240):
            rad = math.radians(ang_deg - 90)
            els.append(circle(64 + 4.8 * math.cos(rad), 64 + 4.8 * math.sin(rad), 2.3, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    elif kind == "mac_pore":
        # Hollow transmembrane beta-barrel pore (MAC C5b-9 or Gasdermin-D pyroptotic pore)
        efflux = p.get("efflux", False)
        els += _bilayer(48, 22, pal, gap_ranges=[(35, 93)])
        # Open central pore lumen framed by curved beta-barrel staves
        els.append(rect(48, 34, 32, 52, rx=4, fill=WHITE_LUMEN, stroke="none", data_role="lumen"))
        for x, fk in [(36, "shade"), (45, "base"), (75, "base"), (84, "shade")]:
            els.append(rect(x, 32, 8, 54, rx=3.5, fill=pal[fk], stroke=s, sw=1.3, role="contour"))
        # Extracellular barrel rim
        els.append(ellipse(64, 32, 28, 6.5, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(ellipse(64, 32, 14, 3.2, fill=WHITE_LUMEN, stroke=s, sw=1.0, role="detail"))
        if efflux:
            # Gasdermin-D pyroptotic pore: IL-1beta / IL-18 cytokines exiting outward through open lumen
            els.append(line(64, 96, 64, 22, stroke=s, sw=1.3, role="contour", dash="3 2"))
            els += _arrowhead(64, 20, -90, 5.5, pal, "triangle")
            els.append(circle(56, 22, 3.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
            els.append(circle(72, 22, 3.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"))
        else:
            els.append(line(64, 24, 64, 98, stroke=s, sw=1.25, role="detail", dash="3 2"))
            els += _arrowhead(64, 100, 90, 5.5, pal, "triangle")
    elif kind == "complement_cascade":
        for i, (cx, cy, r) in enumerate([(30, 32, 10), (64, 54, 12), (98, 78, 14)]):
            els.append(circle(cx, cy, r, fill=[pal["tint"], pal["base"], pal["shade"]][i], stroke=s, sw=1.35, role="contour"))
            els.append(circle(cx + r * 0.7, cy - r * 0.7, 4.5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
            if i < 2:
                els.append(line(cx + 10, cy + 7, cx + 22, cy + 15, stroke=s, sw=1.3, role="contour"))
                els += _arrowhead(cx + 23, cy + 16, 35, 5.0, pal, "triangle")
    else:  # immune_synapse_bullseye
        els.append(circle(64, 64, 42, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(64, 64, 28, fill=pal["base"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 64, 14, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        for i in range(6):
            ang = math.radians(60 * i)
            els.append(circle(64 + 21 * math.cos(ang), 64 + 21 * math.sin(ang), 3.0, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
    return els


# 22. Biosensor & Molecular Switch Renderer (Batch 46)
def arch_biosensor(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "fret_closed")
    els: List[str] = []

    if kind in ("fret_closed", "fret_open"):
        dx = 16 if kind == "fret_closed" else 30
        els.append(rect(64 - dx - 12, 46, 22, 34, rx=7, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(line(64 - dx - 1, 52, 64 - dx - 1, 74, stroke=s, sw=0.95, role="detail"))
        els.append(rect(64 + dx - 10, 46, 22, 34, rx=7, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(line(64 + dx + 1, 52, 64 + dx + 1, 74, stroke=s, sw=0.95, role="detail"))
        els.append(path(f"M {fmt(64 - dx)} 80 C {fmt(64 - dx)} 102, {fmt(64 + dx)} 102, {fmt(64 + dx)} 80", fill="none", stroke=s, sw=1.35, role="contour"))
        if kind == "fret_closed":
            # Wavy energy transfer arc
            els.append(path("M 48 42 Q 56 26 64 36 Q 72 44 80 34", fill="none", stroke=s, sw=1.35, role="contour"))
            els += _arrowhead(81, 33, -35, 5.0, pal, "triangle")
        else:
            els.append(line(40, 40, 40, 24, stroke=s, sw=1.2, role="detail"))
            els += _arrowhead(40, 23, -90, 4.5, pal, "triangle")
        els.append(circle(64, 96, 5.5, fill=pal["tint"], stroke=s, sw=1.2, role="contour"))
    elif kind == "split_comp":
        # Two complementary halves snapping around a hinge
        els.append(path("M 26 42 L 54 42 L 54 56 L 46 64 L 54 72 L 54 86 L 26 86 Z", fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(path("M 102 42 L 74 42 L 74 56 L 66 64 L 74 72 L 74 86 L 102 86 Z", fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
        els.append(line(56, 28, 72, 28, stroke=s, sw=1.2, role="detail"))
        els += _arrowhead(73, 28, 0, 4.5, pal, "triangle")
        els += _arrowhead(55, 28, 180, 4.5, pal, "triangle")
        for ang in (-45, 0, 45):
            rad = math.radians(ang)
            els.append(line(64 + 10 * math.cos(rad), 98, 64 + 16 * math.cos(rad), 106, stroke=s, sw=1.0, role="detail"))
    elif kind == "optogenetic":
        # Light rays hitting photosensor domain
        for x in (44, 64, 84):
            els.append(polyline([(x - 4, 20), (x + 2, 28), (x - 2, 34), (x + 2, 42)], stroke=s, sw=1.25, role="detail"))
            els += _arrowhead(x + 2, 43, 75, 4.2, pal, "triangle")
        els.append(ellipse(64, 66, 24, 16, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(circle(64, 66, 7, fill=pal["tint"], stroke=s, sw=1.1, role="detail"))
        els.append(rect(44, 88, 40, 14, rx=5, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
    elif kind == "pla":
        # Proximity ligation assay: two Y-antibodies + circularized oligo
        els.append(circle(64, 86, 18, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 86, 7, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
        els.append(line(52, 70, 38, 42, stroke=s, sw=1.4, role="contour"))
        els.append(line(76, 70, 90, 42, stroke=s, sw=1.4, role="contour"))
        els.append(path("M 50 34 A 14 14 0 1 0 78 34 A 14 14 0 1 0 50 34", fill="none", stroke=s, sw=1.4, role="contour", dash="4 2.5"))
        els.append(circle(50, 34, 4, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        els.append(circle(78, 34, 4, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        els.append(circle(64, 20, 3.2, fill=pal["base"], stroke=s, sw=1.0, role="detail"))
    else:  # dreadd / spr_chip
        els.append(rect(20, 74, 88, 16, rx=3, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
        for x in (38, 64, 90):
            els.append(line(x, 74, x, 54, stroke=s, sw=1.35, role="contour"))
            els.append(circle(x, 48, 7.5, fill=pal["base"], stroke=s, sw=1.3, role="contour"))
            els.append(circle(x, 34, 4.5, fill=pal["shade"], stroke=s, sw=1.1, role="detail"))
        els.append(line(24, 98, 104, 98, stroke=s, sw=1.1, role="detail", dash="3 2"))
    return els


# 23. Quantitative Kinetics Plot Renderer (Batch 46)
def arch_kinetics_plot(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    curve = p.get("curve", "sigmoid")
    els: List[str] = []

    # Clean axes + scientific ticks
    els.append(line(22, 100, 108, 100, stroke=s, sw=1.35, role="contour"))
    els.append(line(22, 100, 22, 22, stroke=s, sw=1.35, role="contour"))
    for ty in (36, 68):
        els.append(line(18, ty, 22, ty, stroke=s, sw=0.95, role="detail"))
    for tx in (48, 82):
        els.append(line(tx, 100, tx, 104, stroke=s, sw=0.95, role="detail"))

    if curve in ("sigmoid", "ic50", "hill_family"):
        # True log-concentration Hill sigmoid: 1 / (1 + 10^(-n * u)), u in [-2, +2]
        # Smoothly monotonic between lower (y=94) and upper (y=30) asymptotes
        hills = [1.0, 2.0, 4.5] if curve == "hill_family" else [1.6]
        for idx, n in enumerate(hills):
            pts = []
            for i in range(40):
                t = i / 39.0
                u = -2.0 + 4.0 * t
                x = 24 + t * 80
                val = 1.0 / (1.0 + 10.0 ** (-n * u))
                if curve == "ic50":
                    val = 1.0 - val
                y = 94 - val * 64
                pts.append((x, y))
            els.append(polyline(pts, stroke=s, sw=1.45 if idx == 0 else 1.1, role="contour" if idx == 0 else "detail", dash=None if idx == 0 else "3 2"))
        # Half-max EC50/IC50 crosshair (exact midpoint at u=0, x=64, y=62)
        els.append(line(22, 62, 64, 62, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(line(64, 62, 64, 100, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(circle(64, 62, 4.5, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
    elif curve in ("mm", "mm_inhibited"):
        # Exact Michaelis-Menten hyperbola: v([S]) = Vmax * [S] / (Km + [S])
        # Starts cleanly at origin (22, 100), monotonically saturating toward Vmax (y=28)
        vmax_h = 72.0
        km_t = 0.20
        pts = []
        for i in range(40):
            t = i / 39.0
            x = 22 + t * 84
            y = 100 - (vmax_h * t / (km_t + t))
            pts.append((x, y))
        els.append(polyline(pts, stroke=s, sw=1.5, role="contour"))
        # Vmax upper asymptote dashed line
        els.append(line(22, 28, 106, 28, stroke=s, sw=0.95, role="detail", dash="3 2.5"))
        if curve == "mm_inhibited":
            pts2 = [(22 + (i / 39.0) * 84, 100 - (46.0 * (i / 39.0) / (0.30 + (i / 39.0)))) for i in range(40)]
            els.append(polyline(pts2, stroke=s, sw=1.2, role="detail", dash="3 2"))
        # Half-max Km indicator with dashed crosshairs to Vmax/2 (y=64) and Km (x=38.8)
        km_x = 22 + km_t * 84
        km_y = 100 - vmax_h * 0.5
        els.append(line(22, km_y, km_x, km_y, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(line(km_x, km_y, km_x, 100, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
        els.append(circle(km_x, km_y, 4.2, fill=pal["base"], stroke=s, sw=1.15, role="contour"))
    elif curve == "lineweaver":
        els.append(line(54, 22, 54, 100, stroke=s, sw=1.1, role="detail"))
        els.append(line(26, 86, 104, 34, stroke=s, sw=1.45, role="contour"))
        els.append(line(38, 92, 104, 24, stroke=s, sw=1.2, role="detail", dash="3 2"))
        els.append(circle(54, 67, 4.0, fill=pal["shade"], stroke=s, sw=1.1, role="contour"))
    elif curve == "assoc_dissoc":
        pts = []
        for i in range(40):
            t = i / 39.0
            x = 24 + t * 80
            if t < 0.55:
                y = 96 - 62 * (1 - math.exp(-7 * t))
            else:
                y = 96 - 62 * math.exp(-6 * (t - 0.55))
            pts.append((x, y))
        els.append(polyline(pts, stroke=s, sw=1.5, role="contour"))
        els.append(line(68, 24, 68, 100, stroke=s, sw=0.95, role="detail", dash="3 2.5"))
        els.append(circle(68, 35, 4.2, fill=pal["base"], stroke=s, sw=1.15, role="contour"))
    elif curve == "bell_hook":
        pts = [(24 + (i / 35.0) * 80, 96 - 66 * math.exp(-((i / 35.0 - 0.5) / 0.22) ** 2)) for i in range(36)]
        els.append(polyline(pts, stroke=s, sw=1.5, role="contour"))
        els.append(circle(64, 30, 4.5, fill=pal["shade"], stroke=s, sw=1.2, role="contour"))
        els.append(line(64, 34, 64, 100, stroke=s, sw=0.95, role="detail", dash="2.5 2.5"))
    elif curve == "bifurcation":
        els.append(line(24, 64, 58, 64, stroke=s, sw=1.45, role="contour"))
        els.append(line(58, 64, 104, 64, stroke=s, sw=1.1, role="detail", dash="3 2.5"))
        els.append(path("M 58 64 Q 78 34 104 30", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(path("M 58 64 Q 78 94 104 98", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(circle(58, 64, 4.8, fill=pal["shade"], stroke=s, sw=1.25, role="contour"))
    else:  # schild_shift (parallel rightward EC50 shifts with identical Emax on log-dose axis)
        for idx, u0 in enumerate((-0.85, 0.0, 0.85)):
            pts = []
            for i in range(36):
                t = i / 35.0
                u = -2.2 + 4.4 * t
                x = 24 + t * 80
                val = 1.0 / (1.0 + 10.0 ** (-1.8 * (u - u0)))
                pts.append((x, 94 - val * 64))
            els.append(polyline(pts, stroke=s, sw=1.45 if idx == 0 else 1.15, role="contour" if idx == 0 else "detail", dash=None if idx == 0 else "3 2"))
        els.append(line(48, 62, 79, 62, stroke=s, sw=1.1, role="detail"))
        els += _arrowhead(80, 62, 0, 4.5, pal, "triangle")
    return els


# 24. Allosteric & Enzyme Mechanism Renderer (Batch 46)
def arch_allosteric_enzyme(pal: Dict[str, str], p: Dict[str, Any]) -> List[str]:
    s = pal["stroke"]
    kind = p.get("kind", "allosteric_pam")
    els: List[str] = []

    if kind in ("allosteric_pam", "allosteric_nam"):
        # Large enzyme with orthosteric top cleft and allosteric bottom cleft
        els.append(path("M 26 42 C 26 24, 50 24, 54 38 L 74 38 C 78 24, 102 24, 102 42 L 102 84 C 102 102, 78 102, 74 88 L 54 88 C 50 102, 26 102, 26 84 Z", fill=pal["base"], stroke=s, sw=1.45, role="contour"))
        els.append(line(36, 63, 52, 63, stroke=s, sw=0.95, role="detail"))
        els.append(line(76, 63, 92, 63, stroke=s, sw=0.95, role="detail"))
        els.append(circle(44, 52, 3.2, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(ellipse(64, 30, 10, 6, fill=pal["tint"], stroke=s, sw=1.3, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 96, 8, 6, 0), fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(line(64, 84, 64, 46, stroke=s, sw=1.25, role="detail", dash="2.5 2"))
        els += _arrowhead(64, 45, -90, 5.0, pal, "triangle" if kind == "allosteric_pam" else "tbar")
    elif kind == "cooperativity_ring":
        # 4-subunit oligomer (T-state squares vs R-state circles)
        r_count = p.get("r_count", 2)
        pos = [(44, 44), (84, 44), (44, 84), (84, 84)]
        for (x1, y1, x2, y2) in [(58, 44, 70, 44), (58, 84, 70, 84), (44, 58, 44, 70), (84, 58, 84, 70)]:
            els.append(line(x1, y1, x2, y2, stroke=s, sw=1.1, role="detail"))
        for i, (cx, cy) in enumerate(pos):
            if i < r_count:
                els.append(circle(cx, cy, 15, fill=pal["shade"], stroke=s, sw=1.4, role="contour"))
                els.append(circle(cx, cy, 5, fill=pal["tint"], stroke=s, sw=1.0, role="detail"))
            else:
                els.append(rect(cx - 14, cy - 14, 28, 28, rx=4, fill=pal["tint"], stroke=s, sw=1.35, role="contour"))
    elif kind == "competitive_block":
        els.append(circle(64, 66, 26, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(line(48, 76, 80, 76, stroke=s, sw=0.95, role="detail"))
        els.append(polygon([(64, 66), (48, 38), (80, 38)], fill=WHITE_LUMEN, stroke=s, sw=1.25, role="contour", data_role="cutout"))
        els.append(polygon([(64, 58), (52, 34), (76, 34)], fill=pal["shade"], stroke=s, sw=1.3, role="contour"))
        els.append(circle(98, 32, 8, fill=pal["tint"], stroke=s, sw=1.25, role="contour"))
        els.append(line(88, 36, 78, 42, stroke=s, sw=1.1, role="detail"))
        els += _arrowhead(77, 43, 150, 4.5, pal, "tbar")
    else:  # ternary_complex / covalent
        els.append(ellipse(46, 66, 22, 18, fill=pal["base"], stroke=s, sw=1.4, role="contour"))
        els.append(ellipse(82, 66, 22, 18, fill=pal["tint"], stroke=s, sw=1.4, role="contour"))
        els.append(line(36, 66, 54, 66, stroke=s, sw=0.95, role="detail"))
        els.append(line(74, 66, 92, 66, stroke=s, sw=0.95, role="detail"))
        els.append(circle(64, 46, 10, fill=pal["shade"], stroke=s, sw=1.35, role="contour"))
        els.append(circle(64, 46, 3.8, fill=pal["tint"], stroke=s, sw=0.95, role="detail"))
        els.append(line(56, 54, 64, 46, stroke=s, sw=1.2, role="detail"))
        els.append(line(72, 54, 64, 46, stroke=s, sw=1.2, role="detail"))
    return els


ARCHETYPES = {
    "pathway_arrow": arch_pathway_arrow,
    "network_motif": arch_network_motif,
    "gradient_wave": arch_gradient_wave,
    "gpcr_complex": arch_gpcr_complex,
    "rtk_dimer": arch_rtk_dimer,
    "second_messenger": arch_second_messenger,
    "kinase_cascade": arch_kinase_cascade,
    "lipid_kinase_pip": arch_lipid_kinase_pip,
    "mtor_hub": arch_mtor_hub,
    "jak_stat": arch_jak_stat,
    "nfkb_pathway": arch_nfkb_pathway,
    "innate_sensor": arch_innate_sensor,
    "wnt_destruction": arch_wnt_destruction,
    "notch_cleavage": arch_notch_cleavage,
    "hh_tgfb_hippo": arch_hh_tgfb_hippo,
    "ion_channel": arch_ion_channel,
    "transporter_pump": arch_transporter_pump,
    "ptm_tag": arch_ptm_tag,
    "cell_comm": arch_cell_comm,
    "immune_receptor": arch_immune_receptor,
    "complement_inflammasome": arch_complement_inflammasome,
    "biosensor": arch_biosensor,
    "kinetics_plot": arch_kinetics_plot,
    "allosteric_enzyme": arch_allosteric_enzyme,
}


# ---------------------------------------------------------------------------
# Distinct structural accent decorator (ensures every icon in a batch has
# unmistakable domain-specific structural detail, never a bare recolor)
# ---------------------------------------------------------------------------

def _structural_accent(pal: Dict[str, str], accent: str | None) -> List[str]:
    if not accent:
        return []
    s = pal["stroke"]
    if accent == "corner_tag_hex":
        return [polygon(regular_polygon_pts(104, 24, 5.5, 6, 0), fill=pal["tint"], stroke=s, sw=1.05, role="detail")]
    if accent == "corner_tag_tri":
        return [polygon(regular_polygon_pts(104, 24, 6.0, 3, -90), fill=pal["shade"], stroke=s, sw=1.05, role="detail")]
    if accent == "corner_tag_diamond":
        return [polygon([(104, 18), (110, 24), (104, 30), (98, 24)], fill=pal["base"], stroke=s, sw=1.05, role="detail")]
    if accent == "corner_tag_ring":
        return [
            circle(104, 24, 5.5, fill=pal["tint"], stroke=s, sw=1.05, role="detail"),
            circle(104, 24, 2.2, fill=pal["shade"], stroke="none"),
        ]
    if accent == "top_left_hex":
        return [polygon(regular_polygon_pts(24, 24, 5.5, 6, 0), fill=pal["base"], stroke=s, sw=1.05, role="detail")]
    if accent == "top_left_tri":
        return [polygon(regular_polygon_pts(24, 24, 5.8, 3, -90), fill=pal["shade"], stroke=s, sw=1.05, role="detail")]
    if accent == "top_left_ring":
        return [circle(24, 24, 5.2, fill=pal["tint"], stroke=s, sw=1.05, role="detail")]
    if accent == "bottom_bar":
        return [line(38, 110, 90, 110, stroke=s, sw=1.1, role="detail", dash="4 3")]
    if accent == "top_bar":
        return [line(38, 17, 90, 17, stroke=s, sw=1.1, role="detail", dash="4 3")]
    if accent == "twin_dots_top":
        return [
            circle(22, 22, 3.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"),
            circle(106, 22, 3.2, fill=pal["shade"], stroke=s, sw=1.0, role="detail"),
        ]
    if accent == "twin_dots_bot":
        return [
            circle(22, 106, 3.2, fill=pal["base"], stroke=s, sw=1.0, role="detail"),
            circle(106, 106, 3.2, fill=pal["base"], stroke=s, sw=1.0, role="detail"),
        ]
    if accent == "triple_dots_right":
        return [
            circle(108, 48, 2.6, fill=pal["shade"], stroke=s, sw=0.95, role="detail"),
            circle(108, 64, 2.6, fill=pal["base"], stroke=s, sw=0.95, role="detail"),
            circle(108, 80, 2.6, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    if accent == "triple_dots_left":
        return [
            circle(20, 48, 2.6, fill=pal["shade"], stroke=s, sw=0.95, role="detail"),
            circle(20, 64, 2.6, fill=pal["base"], stroke=s, sw=0.95, role="detail"),
            circle(20, 80, 2.6, fill=pal["tint"], stroke=s, sw=0.95, role="detail"),
        ]
    if accent == "bracket_left":
        return [polyline([(22, 40), (17, 40), (17, 88), (22, 88)], stroke=s, sw=1.05, role="detail")]
    if accent == "bracket_right":
        return [polyline([(106, 40), (111, 40), (111, 88), (106, 88)], stroke=s, sw=1.05, role="detail")]
    if accent == "brackets_both":
        return [
            polyline([(22, 42), (17, 42), (17, 86), (22, 86)], stroke=s, sw=1.0, role="detail"),
            polyline([(106, 42), (111, 42), (111, 86), (106, 86)], stroke=s, sw=1.0, role="detail"),
        ]
    if accent == "bottom_left_sq":
        return [rect(19, 101, 9, 9, rx=2, fill=pal["tint"], stroke=s, sw=1.05, role="detail")]
    if accent == "bottom_right_sq":
        return [rect(100, 101, 9, 9, rx=2, fill=pal["shade"], stroke=s, sw=1.05, role="detail")]
    if accent == "side_ticks":
        return [
            line(18, 56, 23, 56, stroke=s, sw=1.0, role="detail"),
            line(18, 72, 23, 72, stroke=s, sw=1.0, role="detail"),
            line(105, 56, 110, 56, stroke=s, sw=1.0, role="detail"),
            line(105, 72, 110, 72, stroke=s, sw=1.0, role="detail"),
        ]
    return []


# ---------------------------------------------------------------------------
# 10 Batches x 50 Icons = 500 Curated Scientific Specifications
# Tuple format: (slug, title, category, palette, arch_name, params, tags)
# ---------------------------------------------------------------------------

IconSpec = Tuple[str, str, str, str, str, Dict[str, Any], List[str]]


def _batch_37() -> Tuple[str, str, List[IconSpec]]:
    cat = "signaling-arrows"
    specs: List[IconSpec] = [
        ("activation_arrow", "Direct activation arrow", cat, "terracotta", "pathway_arrow", {"style": "straight", "head": "triangle", "shape": "circle"}, ["activation", "arrow", "pathway"]),
        ("inhibition_tbar", "Direct inhibition T-bar", cat, "terracotta", "pathway_arrow", {"style": "straight", "head": "tbar", "shape": "circle"}, ["inhibition", "t-bar", "repression"]),
        ("indirect_activation", "Indirect dashed activation", cat, "slate_blue", "pathway_arrow", {"style": "straight", "head": "triangle", "dash": "4 3", "shape": "pill"}, ["indirect", "activation", "dashed"]),
        ("indirect_inhibition", "Indirect dashed inhibition", cat, "slate_blue", "pathway_arrow", {"style": "straight", "head": "tbar", "dash": "4 3", "shape": "pill"}, ["indirect", "inhibition", "dashed"]),
        ("catalysis_arrow", "Enzyme-catalyzed reaction arrow", cat, "muted_ochre", "pathway_arrow", {"style": "catalytic", "head": "triangle", "enz_shape": "hex", "enz_head": "circle"}, ["catalysis", "enzyme", "reaction"]),
        ("catalytic_inhibition", "Enzyme-inhibited reaction arrow", cat, "muted_ochre", "pathway_arrow", {"style": "catalytic", "head": "triangle", "enz_shape": "diamond", "enz_head": "tbar"}, ["inhibition", "enzyme", "catalysis"]),
        ("reversible_equilibrium", "Reversible chemical equilibrium", cat, "sage_teal", "pathway_arrow", {"style": "reversible", "head": "triangle", "shape": "circle"}, ["reversible", "equilibrium", "kinetics"]),
        ("forward_biased_eq", "Forward-biased equilibrium", cat, "sage_teal", "pathway_arrow", {"style": "reversible", "head": "triangle", "bias": "right", "shape": "hex"}, ["equilibrium", "forward", "flux"]),
        ("reverse_biased_eq", "Reverse-biased equilibrium", cat, "dusty_plum", "pathway_arrow", {"style": "reversible", "head": "triangle", "bias": "left", "shape": "hex"}, ["equilibrium", "reverse", "flux"]),
        ("mutual_antagonism", "Reciprocal antagonistic arrows", cat, "terracotta", "pathway_arrow", {"style": "reversible", "head": "tbar", "shape": "square"}, ["antagonism", "mutual", "inhibition"]),
        ("bifurcation_fork", "Pathway bifurcation fork", cat, "slate_blue", "pathway_arrow", {"style": "fork", "head": "triangle", "head2": "triangle", "shape": "circle"}, ["bifurcation", "branching", "fork"]),
        ("mixed_fork_act_inh", "Split activation-inhibition fork", cat, "terracotta", "pathway_arrow", {"style": "fork", "head": "triangle", "head2": "tbar", "shape": "diamond"}, ["branching", "activation", "inhibition"]),
        ("signal_convergence", "Dual-input signal convergence", cat, "sage_teal", "pathway_arrow", {"style": "converge", "head": "triangle", "out_shape": "hex"}, ["convergence", "integration", "and-gate"]),
        ("converge_inhibitory", "Convergent inhibitory gate", cat, "dusty_plum", "pathway_arrow", {"style": "converge", "head": "tbar", "out_shape": "square"}, ["convergence", "inhibition", "gate"]),
        ("orthogonal_elbow_act", "Orthogonal pathway elbow", cat, "lab_graphite", "pathway_arrow", {"style": "elbow", "head": "triangle", "shape": "square"}, ["elbow", "orthogonal", "wiring"]),
        ("orthogonal_elbow_inh", "Orthogonal inhibitory elbow", cat, "lab_graphite", "pathway_arrow", {"style": "elbow", "head": "tbar", "shape": "pill"}, ["elbow", "inhibition", "wiring"]),
        ("curved_activation", "Curved long-range activation", cat, "terracotta", "pathway_arrow", {"style": "curved_arc", "head": "triangle", "shape": "circle"}, ["curved", "long-range", "activation"]),
        ("curved_inhibition", "Curved long-range inhibition", cat, "dusty_plum", "pathway_arrow", {"style": "curved_arc", "head": "tbar", "dash": "4 3", "shape": "hex"}, ["curved", "long-range", "inhibition"]),
        ("membrane_translocation", "Transmembrane translocation arrow", cat, "sage_teal", "pathway_arrow", {"style": "translocate", "head": "triangle", "shape": "circle"}, ["translocation", "membrane", "transport"]),
        ("blocked_translocation", "Blocked membrane translocation", cat, "terracotta", "pathway_arrow", {"style": "translocate", "head": "tbar", "dash": "3 2.5", "shape": "diamond"}, ["translocation", "block", "membrane"]),
        ("threshold_step_switch", "Sharp threshold switch arrow", cat, "muted_ochre", "pathway_arrow", {"style": "threshold", "head": "triangle"}, ["threshold", "switch", "ultrasensitivity"]),
        ("multi_step_cascade", "Four-step linear signaling relay", cat, "slate_blue", "pathway_arrow", {"style": "multi_step", "head": "triangle", "shape": "circle"}, ["cascade", "relay", "linear"]),
        ("multi_step_double_arrow", "Amplified multi-step cascade", cat, "terracotta", "pathway_arrow", {"style": "multi_step", "head": "double_arrow", "shape": "hex"}, ["amplification", "cascade", "relay"]),
        ("allosteric_mod_arrow", "Modulated signaling arrow", cat, "muted_ochre", "pathway_arrow", {"style": "straight", "head": "triangle", "mod": "circle", "shape": "square"}, ["modulation", "allosteric", "pathway"]),
        ("chevron_flux_arrow", "Open-chevron metabolic flux", cat, "sage_teal", "pathway_arrow", {"style": "straight", "head": "chevron", "shape": "hex"}, ["flux", "chevron", "pathway"]),
        ("diamond_binding_arrow", "Binding association arrow", cat, "dusty_plum", "pathway_arrow", {"style": "straight", "head": "diamond", "shape": "pill"}, ["binding", "association", "complex"]),
        ("positive_feedback_loop", "Positive feedback loop", cat, "terracotta", "network_motif", {"motif": "pos_fb", "shape": "circle"}, ["positive-feedback", "loop", "motif"]),
        ("negative_feedback_loop", "Negative feedback loop", cat, "slate_blue", "network_motif", {"motif": "neg_fb", "shape": "circle"}, ["negative-feedback", "homeostasis", "motif"]),
        ("toggle_switch_motif", "Double-negative toggle switch", cat, "dusty_plum", "network_motif", {"motif": "toggle", "shape": "square"}, ["toggle-switch", "bistability", "motif"]),
        ("mutual_activation_loop", "Mutual activation bistable loop", cat, "sage_teal", "network_motif", {"motif": "mutual_act", "shape": "hex"}, ["bistable", "mutual-activation", "motif"]),
        ("coherent_ffl", "Coherent feedforward loop", cat, "slate_blue", "network_motif", {"motif": "ffl_coh", "shape": "circle"}, ["feedforward", "coherent", "motif"]),
        ("incoherent_ffl", "Incoherent feedforward loop", cat, "terracotta", "network_motif", {"motif": "ffl_inc", "shape": "circle"}, ["feedforward", "incoherent", "adaptation"]),
        ("inverted_ffl", "Inverted repressive feedforward loop", cat, "dusty_plum", "network_motif", {"motif": "ffl_inv", "shape": "diamond"}, ["feedforward", "repression", "motif"]),
        ("repressilator_ring", "Three-node repressilator ring", cat, "terracotta", "network_motif", {"motif": "repressilator", "shape": "circle"}, ["repressilator", "oscillator", "ring"]),
        ("positive_ring_3node", "Three-node positive cycle", cat, "sage_teal", "network_motif", {"motif": "ring3_pos", "shape": "hex"}, ["cycle", "positive", "three-node"]),
        ("mixed_feedback_ring", "Three-node mixed feedback ring", cat, "muted_ochre", "network_motif", {"motif": "ring3_mix", "shape": "square"}, ["mixed-feedback", "ring", "motif"]),
        ("positive_autoregulation", "Positive autoregulatory self-loop", cat, "terracotta", "network_motif", {"motif": "autoreg_pos", "shape": "circle"}, ["autoregulation", "self-loop", "positive"]),
        ("negative_autoregulation", "Negative autoregulatory self-loop", cat, "slate_blue", "network_motif", {"motif": "autoreg_neg", "shape": "square"}, ["autoregulation", "self-loop", "negative"]),
        ("diamond_network_motif", "Four-node diamond motif", cat, "sage_teal", "network_motif", {"motif": "diamond", "shape": "circle"}, ["diamond", "parallel", "motif"]),
        ("bowtie_hub_motif", "Bow-tie signaling hub motif", cat, "dusty_plum", "network_motif", {"motif": "bowtie", "shape": "hex"}, ["bow-tie", "hub", "integration"]),
        ("fan_out_regulator", "Master regulator fan-out hub", cat, "slate_blue", "network_motif", {"motif": "hub_fanout", "shape": "circle"}, ["fan-out", "pleiotropy", "hub"]),
        ("fan_in_integrator", "Multi-input fan-in integrator", cat, "muted_ochre", "network_motif", {"motif": "hub_fanin", "shape": "pill"}, ["fan-in", "integration", "hub"]),
        ("morphogen_gradient", "Spatial morphogen gradient bars", cat, "sage_teal", "gradient_wave", {"kind": "gradient", "cols": 6}, ["gradient", "morphogen", "spatial"]),
        ("steep_concentration_grad", "Steep concentration gradient", cat, "terracotta", "gradient_wave", {"kind": "gradient", "cols": 5}, ["gradient", "concentration", "steep"]),
        ("radial_diffusion_plume", "Radial isotropic diffusion plume", cat, "slate_blue", "gradient_wave", {"kind": "diffusion"}, ["diffusion", "radial", "plume"]),
        ("sustained_oscillator", "Sustained signaling oscillator", cat, "dusty_plum", "gradient_wave", {"kind": "oscillator"}, ["oscillator", "periodic", "dynamics"]),
        ("damped_oscillation", "Damped transient oscillation", cat, "muted_ochre", "gradient_wave", {"kind": "damped_osc"}, ["damped", "oscillation", "transient"]),
        ("pulse_generator_spike", "Single-pulse response spike", cat, "terracotta", "gradient_wave", {"kind": "pulse"}, ["pulse", "spike", "transient"]),
        ("bistable_potential_well", "Bistable double-well landscape", cat, "slate_blue", "gradient_wave", {"kind": "bistable_well"}, ["bistable", "landscape", "attractor"]),
        ("phase_limit_cycle", "Phase-plane limit cycle", cat, "sage_teal", "gradient_wave", {"kind": "limit_cycle"}, ["limit-cycle", "phase-plane", "oscillator"]),
    ]
    return ("eb37_pathway_arrows_motifs", "Pathway Arrows & Network Motifs", specs)


def _batch_38() -> Tuple[str, str, List[IconSpec]]:
    rm, pm = "receptors-membranes", "proteins-molecules"
    specs: List[IconSpec] = [
        ("gpcr_gs_heterotrimer", "GPCR coupled to Gs heterotrimer", rm, "slate_blue", "gpcr_complex", {"variant": "heterotrimer", "ligand": "oval"}, ["GPCR", "Gs", "G-protein"]),
        ("gpcr_gi_inhibitory", "GPCR coupled to Gi heterotrimer", rm, "dusty_plum", "gpcr_complex", {"variant": "heterotrimer", "ligand": "diamond"}, ["GPCR", "Gi", "inhibitory"]),
        ("gpcr_gq_coupled", "GPCR coupled to Gq heterotrimer", rm, "sage_teal", "gpcr_complex", {"variant": "heterotrimer", "ligand": "peptide"}, ["GPCR", "Gq", "PLC"]),
        ("gpcr_g12_13_coupled", "GPCR coupled to G12/13 module", rm, "terracotta", "gpcr_complex", {"variant": "heterotrimer", "ligand": "dimer_lig"}, ["GPCR", "G12", "G13"]),
        ("gpcr_galpha_dissociation", "G-alpha-GTP and G-beta-gamma dissociation", rm, "slate_blue", "gpcr_complex", {"variant": "dissociated", "ligand": "oval"}, ["GPCR", "dissociation", "GTP"]),
        ("gpcr_beta_arrestin", "GPCR beta-arrestin recruitment", rm, "terracotta", "gpcr_complex", {"variant": "arrestin", "ligand": "oval"}, ["GPCR", "arrestin", "desensitization"]),
        ("gpcr_grk_phosphorylation", "GRK-mediated GPCR tail phosphorylation", rm, "dusty_plum", "gpcr_complex", {"variant": "grk", "ligand": "peptide"}, ["GRK", "GPCR", "phosphorylation"]),
        ("gpcr_rgs_gap_control", "RGS GTPase-activating attenuation", rm, "muted_ochre", "gpcr_complex", {"variant": "rgs", "ligand": "diamond"}, ["RGS", "GAP", "GPCR"]),
        ("gpcr_endocytic_pit", "GPCR clathrin-pit internalization", rm, "sage_teal", "gpcr_complex", {"variant": "endocytosis", "ligand": "oval"}, ["GPCR", "endocytosis", "internalization"]),
        ("gpcr_allosteric_site", "GPCR orthosteric and allosteric binding", rm, "muted_ochre", "gpcr_complex", {"variant": "heterotrimer", "ligand": "allosteric"}, ["GPCR", "allosteric", "modulator"]),
        ("gpcr_biased_agonism", "GPCR biased G-protein vs arrestin", rm, "terracotta", "gpcr_complex", {"variant": "biased", "ligand": "diamond"}, ["GPCR", "biased-agonism", "signaling"]),
        ("gpcr_class_b_secretin", "Class B peptide-binding GPCR", rm, "slate_blue", "gpcr_complex", {"variant": "dissociated", "ligand": "peptide", "ecto": "class_b"}, ["GPCR", "class-B", "peptide"]),
        ("gpcr_class_c_dimer", "Class C metabotropic GPCR", rm, "sage_teal", "gpcr_complex", {"variant": "biased", "ligand": "dimer_lig", "ecto": "class_c"}, ["GPCR", "class-C", "metabotropic"]),
        ("gpcr_chemokine_rec", "Chemokine receptor GPCR complex", rm, "terracotta", "gpcr_complex", {"variant": "dissociated", "ligand": "allosteric"}, ["chemokine", "GPCR", "migration"]),
        ("gpcr_adrenergic_beta", "Beta-adrenergic GPCR signaling", rm, "slate_blue", "gpcr_complex", {"variant": "grk", "ligand": "diamond"}, ["adrenergic", "GPCR", "cAMP"]),
        ("gpcr_muscarinic_m1", "Muscarinic GPCR receptor module", rm, "dusty_plum", "gpcr_complex", {"variant": "rgs", "ligand": "oval"}, ["muscarinic", "GPCR", "acetylcholine"]),
        ("gpcr_opioid_arrestin", "Opioid-like GPCR arrestin switch", rm, "muted_ochre", "gpcr_complex", {"variant": "arrestin", "ligand": "peptide"}, ["GPCR", "arrestin", "biased"]),
        ("rtk_egfr_homodimer", "EGFR homodimer trans-phosphorylation", rm, "slate_blue", "rtk_dimer", {"ecto": "lobes", "lig": "oval", "adaptor": "phospho"}, ["RTK", "EGFR", "dimer"]),
        ("rtk_her2_heterodimer", "HER2 ligand-independent heterodimer", rm, "terracotta", "rtk_dimer", {"ecto": "lobes", "lig": "none", "adaptor": "trans_arrow"}, ["RTK", "HER2", "ERBB2"]),
        ("rtk_fgfr_heparin", "FGFR heparin-bridged receptor dimer", rm, "sage_teal", "rtk_dimer", {"ecto": "ig_repeats", "lig": "heparin", "adaptor": "phospho"}, ["RTK", "FGFR", "heparin"]),
        ("rtk_vegfr_dimer", "VEGFR immunoglobulin-repeat dimer", rm, "terracotta", "rtk_dimer", {"ecto": "ig_repeats", "lig": "dimer", "adaptor": "sh2_dock"}, ["RTK", "VEGFR", "angiogenesis"]),
        ("rtk_pdgfr_dimer", "PDGFR homodimer with SH2 docking", rm, "dusty_plum", "rtk_dimer", {"ecto": "ig_repeats", "lig": "dimer", "adaptor": "trans_arrow"}, ["RTK", "PDGFR", "SH2"]),
        ("rtk_insulin_receptor", "Insulin receptor alpha2-beta2 tetramer", rm, "slate_blue", "rtk_dimer", {"ecto": "insulin_tetramer", "lig": "oval", "adaptor": "irs"}, ["RTK", "insulin-receptor", "IRS"]),
        ("rtk_igf1r_module", "IGF-1R metabolic kinase receptor", rm, "sage_teal", "rtk_dimer", {"ecto": "insulin_tetramer", "lig": "dimer", "adaptor": "phospho"}, ["RTK", "IGF1R", "metabolic"]),
        ("rtk_met_hgf_rec", "MET hepatocyte growth factor receptor", rm, "muted_ochre", "rtk_dimer", {"ecto": "kringle", "lig": "oval", "adaptor": "sh2_dock"}, ["RTK", "MET", "HGF"]),
        ("rtk_ret_gdnf_rec", "RET neurotrophic receptor dimer", rm, "dusty_plum", "rtk_dimer", {"ecto": "cr_fork", "lig": "dimer", "adaptor": "phospho"}, ["RTK", "RET", "neurotrophic"]),
        ("rtk_trk_neurotrophin", "TRK neurotrophin receptor dimer", rm, "sage_teal", "rtk_dimer", {"ecto": "cr_fork", "lig": "oval", "adaptor": "trans_arrow"}, ["RTK", "TRK", "neurotrophin"]),
        ("rtk_axl_tam_rec", "AXL TAM-family receptor dimer", rm, "slate_blue", "rtk_dimer", {"ecto": "kringle", "lig": "dimer", "adaptor": "phospho"}, ["RTK", "AXL", "TAM"]),
        ("rtk_kit_scf_dimer", "KIT stem-cell factor receptor", rm, "terracotta", "rtk_dimer", {"ecto": "ig_repeats", "lig": "oval", "adaptor": "phospho"}, ["RTK", "KIT", "hematopoiesis"]),
        ("rtk_flt3_dimer", "FLT3 hematopoietic receptor dimer", rm, "dusty_plum", "rtk_dimer", {"ecto": "ig_repeats", "lig": "dimer", "adaptor": "inhibited"}, ["RTK", "FLT3", "kinase"]),
        ("rtk_ephrin_eph", "Eph receptor juxtacrine dimer", rm, "muted_ochre", "rtk_dimer", {"ecto": "cr_fork", "lig": "heparin", "adaptor": "sh2_dock"}, ["RTK", "Eph", "ephrin"]),
        ("rtk_grb2_sos_dock", "RTK Grb2-SOS SH2 adaptor docking", rm, "slate_blue", "rtk_dimer", {"ecto": "lobes", "lig": "oval", "adaptor": "sh2_dock"}, ["Grb2", "SOS", "RTK"]),
        ("rtk_tki_blocked", "Small-molecule TKI inhibited RTK", rm, "lab_graphite", "rtk_dimer", {"ecto": "lobes", "lig": "oval", "adaptor": "inhibited"}, ["TKI", "RTK", "inhibitor"]),
        ("rtk_alk_dimer", "ALK receptor tyrosine kinase dimer", rm, "terracotta", "rtk_dimer", {"ecto": "kringle", "lig": "heparin", "adaptor": "trans_arrow"}, ["RTK", "ALK", "kinase"]),
        ("rtk_ddr_collagen", "DDR collagen-activated RTK", rm, "sage_teal", "rtk_dimer", {"ecto": "kringle", "lig": "none", "adaptor": "irs"}, ["RTK", "DDR", "collagen"]),
        ("rtk_tie2_angiopoietin", "TIE2 vascular stability receptor", rm, "slate_blue", "rtk_dimer", {"ecto": "cr_fork", "lig": "dimer", "adaptor": "irs"}, ["RTK", "TIE2", "vascular"]),
        ("adenylyl_cyclase_camp", "Adenylyl cyclase cAMP synthesis", pm, "muted_ochre", "second_messenger", {"kind": "ac_camp"}, ["adenylyl-cyclase", "cAMP", "second-messenger"]),
        ("guanylyl_cyclase_cgmp", "Guanylyl cyclase cGMP synthesis", pm, "sage_teal", "second_messenger", {"kind": "ac_camp", "accent": "corner_tag_hex"}, ["guanylyl-cyclase", "cGMP", "second-messenger"]),
        ("pka_holoenzyme_act", "PKA R2C2 holoenzyme activation", pm, "dusty_plum", "second_messenger", {"kind": "pka_holoenzyme"}, ["PKA", "cAMP", "kinase"]),
        ("pkg_cgmp_kinase", "PKG cGMP-dependent kinase", pm, "slate_blue", "second_messenger", {"kind": "pka_holoenzyme", "accent": "corner_tag_ring"}, ["PKG", "cGMP", "kinase"]),
        ("plc_beta_pip2_cleave", "PLC-beta PIP2 to IP3 and DAG", pm, "terracotta", "second_messenger", {"kind": "plc_ip3_dag"}, ["PLC", "IP3", "DAG"]),
        ("plc_gamma_rtk_link", "PLC-gamma RTK lipid cleavage", pm, "muted_ochre", "second_messenger", {"kind": "plc_ip3_dag", "accent": "corner_tag_diamond"}, ["PLC-gamma", "PIP2", "DAG"]),
        ("calmodulin_ca_complex", "Calcium-calmodulin target binding", pm, "sage_teal", "second_messenger", {"kind": "calmodulin"}, ["calmodulin", "calcium", "CaM"]),
        ("camkii_activation", "CaMKII calcium-calmodulin switch", pm, "slate_blue", "second_messenger", {"kind": "calmodulin", "accent": "corner_tag_tri"}, ["CaMKII", "calcium", "kinase"]),
        ("pde_camp_hydrolysis", "Phosphodiesterase cAMP breakdown", pm, "lab_graphite", "second_messenger", {"kind": "pde_hydrolysis"}, ["PDE", "cAMP", "hydrolysis"]),
        ("pde5_cgmp_hydrolysis", "PDE5 cGMP degradation enzyme", pm, "dusty_plum", "second_messenger", {"kind": "pde_hydrolysis", "accent": "top_left_hex"}, ["PDE5", "cGMP", "hydrolysis"]),
        ("pkc_membrane_recruit", "PKC membrane translocation switch", pm, "terracotta", "second_messenger", {"kind": "pkc_translocation"}, ["PKC", "DAG", "translocation"]),
        ("epac_camp_gef", "EPAC cAMP-activated Rap GEF", pm, "muted_ochre", "second_messenger", {"kind": "pkc_translocation", "accent": "top_left_ring"}, ["EPAC", "cAMP", "GEF"]),
        ("akap_scaffold_pka", "AKAP anchored PKA microdomain", pm, "slate_blue", "second_messenger", {"kind": "pka_holoenzyme", "accent": "bottom_bar"}, ["AKAP", "PKA", "scaffold"]),
        ("calcineurin_phosphatase", "Calcineurin CaM-activated phosphatase", pm, "sage_teal", "second_messenger", {"kind": "calmodulin", "accent": "bottom_bar"}, ["calcineurin", "NFAT", "phosphatase"]),
    ]
    return ("eb38_gpcr_rtk_signaling", "GPCR & RTK Signaling Modules", specs)


def _batch_39() -> Tuple[str, str, List[IconSpec]]:
    pm, sa = "proteins-molecules", "signaling-arrows"
    specs: List[IconSpec] = [
        ("ras_gtp_gdp_switch", "RAS GTPase nucleotide switch", pm, "terracotta", "lipid_kinase_pip", {"kind": "gtpase_cycle"}, ["RAS", "GTPase", "switch"]),
        ("sos_ras_gef", "SOS guanine nucleotide exchange", pm, "slate_blue", "lipid_kinase_pip", {"kind": "gtpase_cycle", "accent": "top_left_tri"}, ["SOS", "GEF", "RAS"]),
        ("nf1_ras_gap", "NF1 RAS-GAP hydrolysis brake", pm, "lab_graphite", "lipid_kinase_pip", {"kind": "gtpase_cycle", "accent": "corner_tag_hex"}, ["NF1", "GAP", "RAS"]),
        ("raf_mek_erk_cascade", "RAF-MEK-ERK three-tier cascade", sa, "terracotta", "kinase_cascade", {"variant": "tier3"}, ["RAF", "MEK", "ERK"]),
        ("ksr_mapk_scaffold", "KSR scaffolded MAPK signaling", pm, "slate_blue", "kinase_cascade", {"variant": "scaffold"}, ["KSR", "scaffold", "MAPK"]),
        ("erk_nuclear_import", "Phospho-ERK nuclear translocation", sa, "terracotta", "kinase_cascade", {"variant": "nuclear_import"}, ["ERK", "nucleus", "transcription"]),
        ("dusp_mapk_phosphatase", "DUSP dual-specificity phosphatase", pm, "sage_teal", "kinase_cascade", {"variant": "phosphatase"}, ["DUSP", "MKP", "phosphatase"]),
        ("jnk_p38_stress_branch", "JNK and p38 stress MAPK branches", sa, "dusty_plum", "kinase_cascade", {"variant": "stress_branch"}, ["JNK", "p38", "stress"]),
        ("jip_jnk_scaffold", "JIP scaffolded JNK stress relay", pm, "dusty_plum", "kinase_cascade", {"variant": "scaffold", "accent": "top_left_hex"}, ["JIP", "JNK", "scaffold"]),
        ("p38_mk2_export", "p38 MAPK-MK2 nuclear export", sa, "muted_ochre", "kinase_cascade", {"variant": "nuclear_export"}, ["p38", "MK2", "export"]),
        ("erk5_big_mapk", "MEK5-ERK5 pathway cascade", sa, "sage_teal", "kinase_cascade", {"variant": "tier3", "accent": "corner_tag_ring"}, ["ERK5", "MEK5", "MAPK"]),
        ("braf_dimer_relay", "RAF dimer activation relay", pm, "terracotta", "kinase_cascade", {"variant": "tier3", "accent": "twin_dots_top"}, ["BRAF", "RAF", "kinase"]),
        ("rsk_erk_substrate", "RSK downstream ERK kinase", pm, "slate_blue", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "triangle", "sub_shape": "circle"}, ["RSK", "ERK", "substrate"]),
        ("elk1_transcription_act", "ELK1 ERK-driven transcription", sa, "dusty_plum", "kinase_cascade", {"variant": "nuclear_import", "accent": "corner_tag_tri"}, ["ELK1", "ERK", "transcription"]),
        ("mek_allosteric_block", "Allosteric MEK kinase blockade", pm, "lab_graphite", "kinase_cascade", {"variant": "phosphatase", "accent": "bottom_bar"}, ["MEK", "inhibitor", "MAPK"]),
        ("pi3k_pip2_to_pip3", "PI3K p85/p110 PIP2 to PIP3", pm, "slate_blue", "lipid_kinase_pip", {"kind": "pi3k_pip3"}, ["PI3K", "PIP3", "lipid-kinase"]),
        ("pten_pip3_phosphatase", "PTEN tumor-suppressor PIP3 brake", pm, "sage_teal", "lipid_kinase_pip", {"kind": "pten_rev"}, ["PTEN", "PIP3", "phosphatase"]),
        ("ship1_inositol_phosp", "SHIP1 5-phosphatase PIP3 switch", pm, "muted_ochre", "lipid_kinase_pip", {"kind": "pten_rev", "accent": "corner_tag_diamond"}, ["SHIP1", "PIP3", "phosphatase"]),
        ("pdk1_akt_membrane", "PDK1-AKT PH-domain recruitment", pm, "terracotta", "lipid_kinase_pip", {"kind": "akt_recruit"}, ["PDK1", "AKT", "PH-domain"]),
        ("akt_gsk3_inhibition", "AKT phosphorylation inhibiting GSK3", sa, "dusty_plum", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "tbar", "sub_shape": "square"}, ["AKT", "GSK3", "inhibition"]),
        ("akt_bad_survival", "AKT inhibition of pro-apoptotic BAD", sa, "sage_teal", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "tbar", "sub_shape": "diamond"}, ["AKT", "BAD", "survival"]),
        ("akt_mdm2_activation", "AKT activation of MDM2 ligase", sa, "terracotta", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "triangle", "sub_shape": "hex"}, ["AKT", "MDM2", "p53"]),
        ("akt_tsc2_inhibition", "AKT inhibitory phosphorylation of TSC2", sa, "muted_ochre", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "tbar", "sub_shape": "pill"}, ["AKT", "TSC2", "mTOR"]),
        ("foxo_nuclear_export", "FOXO 14-3-3 cytoplasmic export", sa, "slate_blue", "kinase_cascade", {"variant": "nuclear_export", "accent": "corner_tag_hex"}, ["FOXO", "14-3-3", "export"]),
        ("sgk1_pdk1_kinase", "SGK1 PI3K-activated kinase", pm, "dusty_plum", "lipid_kinase_pip", {"kind": "akt_recruit", "accent": "top_left_ring"}, ["SGK1", "PDK1", "PI3K"]),
        ("mtorc1_raptor_complex", "mTORC1 Raptor-mLST8 complex", pm, "slate_blue", "mtor_hub", {"kind": "mtorc1"}, ["mTORC1", "Raptor", "lysosome"]),
        ("mtorc2_rictor_complex", "mTORC2 Rictor-mSIN1 complex", pm, "dusty_plum", "mtor_hub", {"kind": "mtorc2"}, ["mTORC2", "Rictor", "AKT"]),
        ("tsc1_tsc2_rheb_gap", "TSC1-TSC2 GAP inhibiting Rheb", pm, "terracotta", "mtor_hub", {"kind": "tsc_rheb"}, ["TSC1", "TSC2", "Rheb"]),
        ("ragulator_rag_lysosome", "Lysosomal Ragulator-Rag amino acid hub", pm, "sage_teal", "mtor_hub", {"kind": "ragulator_lysosome"}, ["Ragulator", "Rag", "lysosome"]),
        ("ampk_energy_sensor", "AMPK alpha-beta-gamma energy sensor", pm, "muted_ochre", "mtor_hub", {"kind": "ampk"}, ["AMPK", "ATP", "energy-sensing"]),
        ("lkb1_ampk_activation", "LKB1 activating AMPK energy axis", sa, "muted_ochre", "kinase_cascade", {"variant": "tier3", "accent": "top_left_tri"}, ["LKB1", "AMPK", "metabolism"]),
        ("ampk_raptor_brake", "AMPK inhibitory phosphorylation of Raptor", sa, "sage_teal", "mtor_hub", {"kind": "tsc_rheb", "accent": "corner_tag_ring"}, ["AMPK", "Raptor", "mTORC1"]),
        ("s6k1_translation_act", "S6K1 ribosomal translation kinase", pm, "slate_blue", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "triangle", "sub_shape": "pill"}, ["S6K1", "mTORC1", "translation"]),
        ("4ebp1_eif4e_release", "4E-BP1 phosphorylation releasing eIF4E", sa, "terracotta", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "tbar", "sub_shape": "tri"}, ["4E-BP1", "eIF4E", "translation"]),
        ("ulk1_autophagy_init", "ULK1 autophagy initiation complex", pm, "sage_teal", "mtor_hub", {"kind": "ragulator_lysosome", "accent": "bottom_bar"}, ["ULK1", "autophagy", "mTORC1"]),
        ("tfeb_lysosome_export", "TFEB mTORC1-regulated nuclear retention", sa, "dusty_plum", "kinase_cascade", {"variant": "nuclear_export", "accent": "bottom_bar"}, ["TFEB", "lysosome", "mTORC1"]),
        ("gator1_rag_gap", "GATOR1 amino-acid sensing GAP", pm, "lab_graphite", "mtor_hub", {"kind": "tsc_rheb", "accent": "top_left_hex"}, ["GATOR1", "Rag", "sensing"]),
        ("sestrin2_leucine_sensor", "Sestrin2 leucine-binding sensor", pm, "muted_ochre", "mtor_hub", {"kind": "ampk", "accent": "corner_tag_diamond"}, ["Sestrin2", "leucine", "mTORC1"]),
        ("rheb_gtp_activation", "Rheb-GTP lysosomal mTORC1 activator", pm, "terracotta", "lipid_kinase_pip", {"kind": "gtpase_cycle", "accent": "bottom_bar"}, ["Rheb", "GTPase", "mTORC1"]),
        ("rapamycin_fkbp12_block", "Allosteric mTORC1 macrolide inhibition", pm, "lab_graphite", "mtor_hub", {"kind": "mtorc1", "accent": "brackets_both"}, ["mTORC1", "inhibition", "allosteric"]),
        ("deptor_mtor_brake", "DEPTOR endogenous mTOR inhibitor", pm, "dusty_plum", "mtor_hub", {"kind": "mtorc2", "accent": "brackets_both"}, ["DEPTOR", "mTOR", "inhibitor"]),
        ("pras40_mtorc1_clamp", "PRAS40 insulin-sensitive mTORC1 clamp", pm, "slate_blue", "mtor_hub", {"kind": "mtorc1", "accent": "corner_tag_tri"}, ["PRAS40", "AKT", "mTORC1"]),
        ("pi3k_class3_vps34", "Class III PI3K VPS34 PI3P complex", pm, "sage_teal", "lipid_kinase_pip", {"kind": "pi3k_pip3", "accent": "top_left_hex"}, ["VPS34", "PI3P", "autophagy"]),
        ("ask1_stress_map3k", "ASK1 redox-sensitive stress MAP3K", sa, "terracotta", "kinase_cascade", {"variant": "stress_branch", "accent": "top_left_ring"}, ["ASK1", "MAP3K", "redox"]),
        ("tak1_tab_complex", "TAK1-TAB inflammatory MAP3K hub", pm, "muted_ochre", "kinase_cascade", {"variant": "scaffold", "accent": "corner_tag_diamond"}, ["TAK1", "TAB", "MAP3K"]),
        ("pp2a_akt_phosphatase", "PP2A holoenzyme AKT dephosphorylation", pm, "sage_teal", "kinase_cascade", {"variant": "phosphatase", "accent": "corner_tag_ring"}, ["PP2A", "AKT", "phosphatase"]),
        ("phlpp_ser473_brake", "PHLPP hydrophobic-motif phosphatase", pm, "lab_graphite", "kinase_cascade", {"variant": "phosphatase", "accent": "top_left_tri"}, ["PHLPP", "AKT", "phosphatase"]),
        ("camkk2_ampk_axis", "CaMKK2 calcium-activated AMPK", pm, "sage_teal", "mtor_hub", {"kind": "ampk", "accent": "twin_dots_top"}, ["CaMKK2", "AMPK", "calcium"]),
        ("acc_ampk_lipogenesis", "AMPK inhibition of ACC lipogenesis", sa, "muted_ochre", "lipid_kinase_pip", {"kind": "downstream_substrate", "head": "tbar", "sub_shape": "circle"}, ["ACC", "AMPK", "lipogenesis"]),
        ("srebp_mtor_lipid", "mTORC1-driven SREBP nuclear import", sa, "slate_blue", "kinase_cascade", {"variant": "nuclear_import", "accent": "bottom_bar"}, ["SREBP", "mTORC1", "lipids"]),
    ]
    return ("eb39_mapk_pi3k_mtor", "MAPK, PI3K-AKT & mTOR Cascades", specs)


def _batch_40() -> Tuple[str, str, List[IconSpec]]:
    rm, pm, sa = "receptors-membranes", "proteins-molecules", "signaling-arrows"
    specs: List[IconSpec] = [
        ("cytokine_rec_jak_dimer", "Cytokine receptor JAK kinase dimer", rm, "slate_blue", "jak_stat", {"stage": "receptor_jak"}, ["cytokine", "JAK", "receptor"]),
        ("stat_sh2_dimer_dna", "Phospho-STAT parallel dimer on DNA", sa, "dusty_plum", "jak_stat", {"stage": "stat_dimer"}, ["STAT", "SH2", "transcription"]),
        ("ifnar_jak1_tyk2", "Type I interferon IFNAR-JAK1-TYK2", rm, "sage_teal", "jak_stat", {"stage": "receptor_jak", "accent": "corner_tag_hex"}, ["IFNAR", "TYK2", "interferon"]),
        ("ifngr_stat1_axis", "IFN-gamma receptor STAT1 homodimer", sa, "terracotta", "jak_stat", {"stage": "stat_dimer", "accent": "corner_tag_tri"}, ["IFNGR", "STAT1", "GAS"]),
        ("gp130_il6_stat3", "gp130 IL-6 receptor STAT3 module", rm, "slate_blue", "jak_stat", {"stage": "trimer_rec"}, ["gp130", "IL-6", "STAT3"]),
        ("il2r_common_gamma", "IL-2R alpha-beta-gamma trimeric complex", rm, "sage_teal", "jak_stat", {"stage": "trimer_rec", "accent": "corner_tag_ring"}, ["IL-2R", "JAK3", "STAT5"]),
        ("epor_jak2_dimer", "Erythropoietin receptor JAK2 dimer", rm, "terracotta", "jak_stat", {"stage": "receptor_jak", "accent": "top_left_ring"}, ["EPOR", "JAK2", "hematopoiesis"]),
        ("il4r_stat6_dimer", "IL-4 receptor STAT6 signaling", sa, "dusty_plum", "jak_stat", {"stage": "stat_dimer", "accent": "top_left_hex"}, ["IL-4R", "STAT6", "Th2"]),
        ("isgf3_stat1_stat2_irf9", "ISGF3 STAT1-STAT2-IRF9 complex", pm, "sage_teal", "jak_stat", {"stage": "stat_dimer", "accent": "twin_dots_top"}, ["ISGF3", "IRF9", "interferon"]),
        ("socs_jak_inhibition", "SOCS negative feedback JAK brake", pm, "lab_graphite", "jak_stat", {"stage": "socs_inhib"}, ["SOCS", "JAK", "feedback"]),
        ("pias_stat_inhibition", "PIAS nuclear STAT transcriptional brake", pm, "dusty_plum", "jak_stat", {"stage": "socs_inhib", "accent": "bottom_bar"}, ["PIAS", "STAT", "inhibition"]),
        ("shp1_cytokine_brake", "SHP1 phosphatase JAK attenuation", pm, "muted_ochre", "jak_stat", {"stage": "socs_inhib", "accent": "top_left_tri"}, ["SHP1", "JAK", "phosphatase"]),
        ("jak_kinase_inhibitor", "ATP-competitive JAK blockade", pm, "lab_graphite", "jak_stat", {"stage": "receptor_jak", "accent": "brackets_both"}, ["JAK", "inhibitor", "cytokine"]),
        ("ikk_nemo_complex", "IKK-alpha/beta-NEMO trimeric complex", pm, "terracotta", "nfkb_pathway", {"kind": "ikk"}, ["IKK", "NEMO", "NF-kB"]),
        ("ikb_nfkb_sequestration", "IkB ankyrin cradle sequestering p50-p65", pm, "slate_blue", "nfkb_pathway", {"kind": "ikb_seq"}, ["IkB", "p50", "p65"]),
        ("ikb_proteasome_degrade", "Ubiquitinated IkB proteasomal degradation", sa, "muted_ochre", "nfkb_pathway", {"kind": "ikb_degrade"}, ["IkB", "proteasome", "K48"]),
        ("nfkb_canonical_nuclear", "Canonical p50-p65 nuclear translocation", sa, "terracotta", "kinase_cascade", {"variant": "nuclear_import", "accent": "top_left_hex"}, ["NF-kB", "p65", "nucleus"]),
        ("nfkb_noncanonical_p100", "Non-canonical p100 to p52/RelB processing", sa, "dusty_plum", "nfkb_pathway", {"kind": "noncanonical"}, ["NF-kB", "p100", "RelB"]),
        ("nik_ikka_activation", "NIK-IKK-alpha non-canonical kinase", pm, "dusty_plum", "nfkb_pathway", {"kind": "ikk", "accent": "corner_tag_diamond"}, ["NIK", "IKKa", "non-canonical"]),
        ("tnfr1_tradd_ripk1", "TNFR1-TRADD-TRAF2-RIPK1 signalosome", rm, "terracotta", "nfkb_pathway", {"kind": "tnfr_signalosome"}, ["TNFR1", "RIPK1", "TRADD"]),
        ("lubac_m1_linear_ub", "LUBAC linear ubiquitin NF-kB scaffold", pm, "muted_ochre", "nfkb_pathway", {"kind": "tnfr_signalosome", "accent": "corner_tag_ring"}, ["LUBAC", "M1-Ub", "NF-kB"]),
        ("a20_nfkb_terminator", "A20 ubiquitin-editing NF-kB brake", pm, "sage_teal", "nfkb_pathway", {"kind": "ikb_degrade", "accent": "brackets_both"}, ["A20", "TNFAIP3", "feedback"]),
        ("cyld_deubiquitinase", "CYLD K63/M1 deubiquitinase brake", pm, "lab_graphite", "nfkb_pathway", {"kind": "ikk", "accent": "brackets_both"}, ["CYLD", "DUB", "NF-kB"]),
        ("cd40_traf_noncanon", "CD40 TRAF2/3 non-canonical receptor", rm, "slate_blue", "nfkb_pathway", {"kind": "tnfr_signalosome", "accent": "top_left_tri"}, ["CD40", "TRAF", "NF-kB"]),
        ("baffr_nik_stabilize", "BAFFR-mediated NIK stabilization", rm, "sage_teal", "nfkb_pathway", {"kind": "noncanonical", "accent": "corner_tag_hex"}, ["BAFFR", "NIK", "B-cell"]),
        ("tlr4_lps_myddosome", "TLR4-MD2 LPS myddosome tower", rm, "terracotta", "innate_sensor", {"kind": "tlr"}, ["TLR4", "MyD88", "LPS"]),
        ("tlr3_dsrna_trif", "Endosomal TLR3 dsRNA-TRIF complex", rm, "dusty_plum", "innate_sensor", {"kind": "tlr", "accent": "corner_tag_diamond"}, ["TLR3", "TRIF", "dsRNA"]),
        ("tlr2_tlr1_heterodimer", "TLR2-TLR1 lipopeptide heterodimer", rm, "sage_teal", "innate_sensor", {"kind": "tlr", "accent": "top_left_hex"}, ["TLR2", "TLR1", "MyD88"]),
        ("tlr7_tlr8_ssrna", "Endosomal TLR7/8 ssRNA sensor", rm, "slate_blue", "innate_sensor", {"kind": "tlr", "accent": "twin_dots_top"}, ["TLR7", "ssRNA", "endosome"]),
        ("tlr9_cpg_dna", "Endosomal TLR9 CpG DNA sensor", rm, "muted_ochre", "innate_sensor", {"kind": "tlr", "accent": "bottom_bar"}, ["TLR9", "CpG", "MyD88"]),
        ("tlr5_flagellin_dimer", "TLR5 flagellin homodimer sensor", rm, "sage_teal", "innate_sensor", {"kind": "tlr", "accent": "top_left_ring"}, ["TLR5", "flagellin", "TLR"]),
        ("irak4_irak1_traf6", "MyD88-IRAK4-IRAK1-TRAF6 cascade", sa, "terracotta", "kinase_cascade", {"variant": "tier3", "accent": "corner_tag_diamond"}, ["IRAK4", "TRAF6", "MyD88"]),
        ("cgas_dsdna_cgamp", "cGAS dsDNA binding and STING activation", pm, "slate_blue", "innate_sensor", {"kind": "cgas_sting"}, ["cGAS", "STING", "cGAMP"]),
        ("sting_er_golgi_dimer", "STING ER-to-Golgi oligomerization", rm, "dusty_plum", "innate_sensor", {"kind": "cgas_sting", "accent": "corner_tag_ring"}, ["STING", "ER", "Golgi"]),
        ("tbk1_irf3_dimer", "TBK1 phosphorylation of IRF3 dimer", pm, "sage_teal", "innate_sensor", {"kind": "tbk1_irf3"}, ["TBK1", "IRF3", "interferon"]),
        ("ikke_irf7_activation", "IKK-epsilon IRF7 antiviral kinase", pm, "slate_blue", "innate_sensor", {"kind": "tbk1_irf3", "accent": "top_left_tri"}, ["IKKe", "IRF7", "antiviral"]),
        ("rigi_dsrna_mavs", "RIG-I dsRNA sensing to MAVS filament", pm, "terracotta", "innate_sensor", {"kind": "rigi_mavs"}, ["RIG-I", "MAVS", "dsRNA"]),
        ("mda5_long_dsrna", "MDA5 long-dsRNA filament sensor", pm, "dusty_plum", "innate_sensor", {"kind": "rigi_mavs", "accent": "corner_tag_hex"}, ["MDA5", "MAVS", "RNA"]),
        ("mavs_prion_filament", "Mitochondrial MAVS prion-like polymer", pm, "muted_ochre", "innate_sensor", {"kind": "rigi_mavs", "accent": "bottom_bar"}, ["MAVS", "mitochondria", "polymer"]),
        ("nod1_nod2_ripk2", "NOD1/NOD2 cytosolic peptidoglycan hub", pm, "sage_teal", "nfkb_pathway", {"kind": "ikb_seq", "accent": "corner_tag_tri"}, ["NOD2", "RIPK2", "innate"]),
        ("dectin1_syk_card9", "Dectin-1 fungal beta-glucan CARD9", rm, "muted_ochre", "jak_stat", {"stage": "receptor_jak", "accent": "bottom_bar"}, ["Dectin-1", "SYK", "CARD9"]),
        ("il1r_myd88_tir", "IL-1R accessory protein MyD88 complex", rm, "terracotta", "innate_sensor", {"kind": "tlr", "accent": "corner_tag_tri"}, ["IL-1R", "MyD88", "inflammation"]),
        ("trex1_dna_clearance", "TREX1 cytosolic DNA exonuclease brake", pm, "lab_graphite", "innate_sensor", {"kind": "cgas_sting", "accent": "brackets_both"}, ["TREX1", "cGAS", "homeostasis"]),
        ("enpp1_cgamp_hydrolysis", "ENPP1 extracellular cGAMP hydrolase", pm, "muted_ochre", "second_messenger", {"kind": "pde_hydrolysis", "accent": "bottom_bar"}, ["ENPP1", "cGAMP", "STING"]),
        ("irf3_ifnb_promoter", "IRF3 dimer binding IFN-beta promoter", sa, "sage_teal", "jak_stat", {"stage": "stat_dimer", "accent": "bottom_bar"}, ["IRF3", "IFN-beta", "promoter"]),
        ("trif_tbk1_branch", "TRIF-dependent TBK1-IRF3 branch", sa, "slate_blue", "innate_sensor", {"kind": "tbk1_irf3", "accent": "corner_tag_diamond"}, ["TRIF", "TBK1", "TLR3"]),
        ("trim25_rigi_k63", "TRIM25 K63 ubiquitination of RIG-I", pm, "terracotta", "innate_sensor", {"kind": "rigi_mavs", "accent": "top_left_ring"}, ["TRIM25", "RIG-I", "K63"]),
        ("ripk1_ripk3_necrosome", "RIPK1-RIPK3-MLKL necrosome switch", pm, "dusty_plum", "nfkb_pathway", {"kind": "ikk", "accent": "bottom_bar"}, ["RIPK1", "RIPK3", "necroptosis"]),
        ("casp8_fadd_disc", "FADD-Caspase-8 death-inducing complex", pm, "terracotta", "nfkb_pathway", {"kind": "noncanonical", "accent": "top_left_tri"}, ["FADD", "caspase-8", "DISC"]),
        ("nfkb_ikba_feedback", "NF-kB transcriptional IkBa feedback", sa, "slate_blue", "network_motif", {"motif": "neg_fb", "shape": "pill", "accent": "bottom_bar"}, ["NF-kB", "IkBa", "oscillation"]),
    ]
    return ("eb40_jak_stat_nfkb", "JAK-STAT, NF-kB & Innate Sensing", specs)


def _batch_41() -> Tuple[str, str, List[IconSpec]]:
    rm, pm, sa = "receptors-membranes", "proteins-molecules", "signaling-arrows"
    specs: List[IconSpec] = [
        ("wnt_fzd_lrp_complex", "Wnt-Frizzled-LRP5/6 receptor complex", rm, "slate_blue", "wnt_destruction", {"kind": "fzd_lrp"}, ["Wnt", "Frizzled", "LRP6"]),
        ("beta_catenin_destruction", "Axin-APC-GSK3 destruction complex", pm, "terracotta", "wnt_destruction", {"kind": "destruction"}, ["beta-catenin", "Axin", "APC"]),
        ("beta_catenin_tcf_lef", "Nuclear beta-catenin-TCF/LEF complex", sa, "slate_blue", "wnt_destruction", {"kind": "bcat_tcf"}, ["beta-catenin", "TCF", "LEF"]),
        ("wnt_dvl_signalosome", "Dishevelled puncta Wnt signalosome", rm, "sage_teal", "wnt_destruction", {"kind": "fzd_lrp", "accent": "corner_tag_hex"}, ["Dishevelled", "Wnt", "signalosome"]),
        ("r_spondin_lgr5_znrf3", "R-spondin LGR5 Wnt potentiation", rm, "muted_ochre", "wnt_destruction", {"kind": "fzd_lrp", "accent": "corner_tag_tri"}, ["R-spondin", "LGR5", "Wnt"]),
        ("dkk1_lrp6_antagonist", "DKK1 extracellular Wnt antagonist", rm, "lab_graphite", "wnt_destruction", {"kind": "fzd_lrp", "accent": "brackets_both"}, ["DKK1", "LRP6", "antagonist"]),
        ("porcupine_wnt_palmitoyl", "Porcupine Wnt acyltransferase export", pm, "muted_ochre", "wnt_destruction", {"kind": "destruction", "accent": "top_left_ring"}, ["Porcupine", "Wnt", "secretion"]),
        ("tankyrase_axin_control", "Tankyrase Axin stability regulator", pm, "dusty_plum", "wnt_destruction", {"kind": "destruction", "accent": "corner_tag_diamond"}, ["Tankyrase", "Axin", "Wnt"]),
        ("wnt_pcp_vangl_celsr", "Planar cell polarity Vangl-Celsr junction", sa, "sage_teal", "wnt_destruction", {"kind": "pcp_polarity"}, ["PCP", "Vangl", "polarity"]),
        ("wnt_pcp_prickle_fzd", "Asymmetric Frizzled-Prickle PCP boundary", sa, "slate_blue", "wnt_destruction", {"kind": "pcp_polarity", "accent": "bottom_bar"}, ["PCP", "Prickle", "Frizzled"]),
        ("wnt_ca2_noncanonical", "Non-canonical Wnt-calcium pathway", rm, "terracotta", "wnt_destruction", {"kind": "fzd_lrp", "accent": "twin_dots_bot"}, ["Wnt", "calcium", "non-canonical"]),
        ("groucho_tcf_repression", "Groucho-TLE TCF transcriptional repression", sa, "lab_graphite", "wnt_destruction", {"kind": "bcat_tcf", "accent": "brackets_both"}, ["Groucho", "TCF", "repression"]),
        ("notch_delta_juxtacrine", "Delta-Notch juxtacrine cell contact", rm, "sage_teal", "notch_cleavage", {"kind": "juxtacrine"}, ["Notch", "Delta", "juxtacrine"]),
        ("notch_jagged_contact", "Jagged-Notch ligand engagement", rm, "muted_ochre", "notch_cleavage", {"kind": "juxtacrine", "accent": "corner_tag_hex"}, ["Notch", "Jagged", "juxtacrine"]),
        ("notch_adam10_s2_cleave", "ADAM10 S2 extracellular Notch cleavage", sa, "terracotta", "notch_cleavage", {"kind": "juxtacrine", "cleave": True}, ["Notch", "ADAM10", "cleavage"]),
        ("notch_gamma_secretase", "Gamma-secretase S3 intramembrane cleavage", rm, "dusty_plum", "notch_cleavage", {"kind": "gamma_sec"}, ["gamma-secretase", "Notch", "NICD"]),
        ("nicd_rbpj_maml_dna", "NICD-RBPJ-MAML transcriptional complex", sa, "slate_blue", "notch_cleavage", {"kind": "nicd_rbpj"}, ["NICD", "RBPJ", "MAML"]),
        ("fringe_notch_glycan", "Fringe O-fucose Notch glycosylation", rm, "sage_teal", "notch_cleavage", {"kind": "juxtacrine", "cleave": True, "accent": "top_left_ring"}, ["Fringe", "Notch", "glycosylation"]),
        ("notch_lateral_inhibition", "Delta-Notch lateral inhibition switch", sa, "terracotta", "network_motif", {"motif": "toggle", "shape": "hex", "accent": "bottom_bar"}, ["lateral-inhibition", "Notch", "Delta"]),
        ("hes_hey_oscillator", "HES/HEY somitogenesis clock oscillator", sa, "dusty_plum", "network_motif", {"motif": "autoreg_neg", "shape": "hex"}, ["HES1", "somitogenesis", "oscillator"]),
        ("hh_patched_cilium", "Primary cilium Patched-Smoothened hub", rm, "slate_blue", "hh_tgfb_hippo", {"kind": "cilium_hh"}, ["Hedgehog", "Patched", "cilium"]),
        ("shh_smo_translocation", "Sonic hedgehog Smoothened ciliary entry", rm, "terracotta", "hh_tgfb_hippo", {"kind": "cilium_hh", "accent": "corner_tag_tri"}, ["Shh", "Smoothened", "cilium"]),
        ("sufu_gli_processing", "SUFU-Gli repressor to activator switch", pm, "dusty_plum", "hh_tgfb_hippo", {"kind": "hippo_on", "accent": "top_left_hex"}, ["SUFU", "Gli", "Hedgehog"]),
        ("gli_activator_dna", "GliA nuclear Hedgehog transcription", sa, "slate_blue", "hh_tgfb_hippo", {"kind": "hippo_off_yap_tead", "accent": "corner_tag_hex"}, ["Gli", "Hedgehog", "transcription"]),
        ("kif7_cilium_tip", "KIF7 ciliary tip Hedgehog compartment", rm, "sage_teal", "hh_tgfb_hippo", {"kind": "cilium_hh", "accent": "top_bar"}, ["KIF7", "cilium", "Hedgehog"]),
        ("gpr161_ciliary_camp", "GPR161 ciliary cAMP Hedgehog brake", rm, "muted_ochre", "hh_tgfb_hippo", {"kind": "cilium_hh", "accent": "bottom_bar"}, ["GPR161", "cAMP", "Hedgehog"]),
        ("tgfb_receptor_smad23", "TGF-beta Type I/II receptor SMAD2/3", rm, "sage_teal", "hh_tgfb_hippo", {"kind": "tgfb_smad"}, ["TGF-beta", "SMAD2", "SMAD3"]),
        ("bmp_receptor_smad158", "BMP receptor tetramer SMAD1/5/8", rm, "slate_blue", "hh_tgfb_hippo", {"kind": "tgfb_smad", "accent": "corner_tag_diamond"}, ["BMP", "SMAD1", "SMAD5"]),
        ("activin_nodal_smad", "Activin-Nodal SMAD2/3 morphogen axis", rm, "dusty_plum", "hh_tgfb_hippo", {"kind": "tgfb_smad", "accent": "top_left_ring"}, ["Activin", "Nodal", "SMAD"]),
        ("smad_trimer_nuclear", "R-SMAD and SMAD4 nuclear heterotrimer", sa, "sage_teal", "wnt_destruction", {"kind": "bcat_tcf", "accent": "corner_tag_ring"}, ["SMAD4", "trimer", "nucleus"]),
        ("smad6_smad7_inhib", "Inhibitory SMAD6/7 receptor feedback", rm, "lab_graphite", "hh_tgfb_hippo", {"kind": "tgfb_smad", "accent": "brackets_both"}, ["SMAD7", "TGF-beta", "feedback"]),
        ("smurf_tgfb_ubiquitin", "SMURF E3 ligase TGF-beta turnover", pm, "muted_ochre", "hh_tgfb_hippo", {"kind": "tgfb_smad", "accent": "bottom_right_sq"}, ["SMURF", "ubiquitin", "TGF-beta"]),
        ("tgfb_non_smad_tak1", "Non-canonical TGF-beta TAK1 branch", sa, "terracotta", "hh_tgfb_hippo", {"kind": "tgfb_smad", "accent": "twin_dots_bot"}, ["TGF-beta", "TAK1", "non-SMAD"]),
        ("noggin_bmp_trap", "Extracellular BMP antagonist ligand trap", pm, "lab_graphite", "notch_cleavage", {"kind": "gamma_sec", "accent": "top_left_hex"}, ["Noggin", "BMP", "antagonist"]),
        ("hippo_mst_lats_on", "Hippo ON MST1/2-LATS1/2 YAP arrest", sa, "terracotta", "hh_tgfb_hippo", {"kind": "hippo_on"}, ["Hippo", "MST1", "LATS1"]),
        ("hippo_off_yap_tead", "Hippo OFF nuclear YAP/TAZ-TEAD", sa, "sage_teal", "hh_tgfb_hippo", {"kind": "hippo_off_yap_tead"}, ["YAP", "TAZ", "TEAD"]),
        ("sav1_mob1_hippo_scaff", "SAV1-MOB1 Hippo kinase cofactors", pm, "slate_blue", "hh_tgfb_hippo", {"kind": "hippo_on", "accent": "corner_tag_ring"}, ["SAV1", "MOB1", "Hippo"]),
        ("nf2_merlin_hippo", "Merlin-NF2 cortical Hippo activator", rm, "dusty_plum", "hh_tgfb_hippo", {"kind": "hippo_on", "accent": "top_bar"}, ["Merlin", "NF2", "Hippo"]),
        ("yap_1433_retention", "Phospho-YAP 14-3-3 cytoplasmic retention", sa, "muted_ochre", "kinase_cascade", {"variant": "nuclear_export", "accent": "twin_dots_top"}, ["YAP", "14-3-3", "cytoplasm"]),
        ("mechano_yap_nuclear", "ECM stiffness YAP nuclear entry", sa, "terracotta", "hh_tgfb_hippo", {"kind": "hippo_off_yap_tead", "accent": "top_bar"}, ["mechanotransduction", "YAP", "ECM"]),
        ("vgll4_tead_repressor", "VGLL4 competitive TEAD repressor", sa, "lab_graphite", "hh_tgfb_hippo", {"kind": "hippo_off_yap_tead", "accent": "brackets_both"}, ["VGLL4", "TEAD", "repression"]),
        ("fat_dachsous_pcp", "Fat-Dachsous atypical cadherin PCP", rm, "muted_ochre", "wnt_destruction", {"kind": "pcp_polarity", "accent": "top_left_tri"}, ["Fat", "Dachsous", "PCP"]),
        ("scribble_apical_basal", "Scribble-Dlg-Lgl polarity complex", rm, "dusty_plum", "wnt_destruction", {"kind": "pcp_polarity", "accent": "corner_tag_diamond"}, ["Scribble", "polarity", "epithelium"]),
        ("par3_par6_apkc", "PAR3-PAR6-aPKC apical polarity hub", rm, "sage_teal", "wnt_destruction", {"kind": "pcp_polarity", "accent": "top_bar"}, ["PAR3", "PAR6", "aPKC"]),
        ("fgf_erk_somite_wave", "FGF-ERK developmental wavefront", sa, "terracotta", "gradient_wave", {"kind": "gradient", "cols": 6, "accent": "bottom_bar"}, ["FGF", "wavefront", "somite"]),
        ("retinoic_acid_rar_rxr", "Retinoic acid RAR-RXR nuclear dimer", sa, "muted_ochre", "notch_cleavage", {"kind": "nicd_rbpj", "accent": "corner_tag_diamond"}, ["retinoic-acid", "RAR", "RXR"]),
        ("turing_morphogen_spots", "Reaction-diffusion Turing spot pattern", sa, "sage_teal", "gradient_wave", {"kind": "turing_spots"}, ["Turing", "patterning", "morphogen"]),
        ("french_flag_threshold", "Morphogen threshold fate boundaries", sa, "slate_blue", "gradient_wave", {"kind": "adaptation"}, ["morphogen", "threshold", "patterning"]),
        ("slit_robo_axon_repul", "Slit-Robo axon guidance repulsion", rm, "terracotta", "notch_cleavage", {"kind": "juxtacrine", "accent": "bottom_right_sq"}, ["Slit", "Robo", "guidance"]),
        ("netrin_dcc_attraction", "Netrin-DCC chemoattractant receptor", rm, "slate_blue", "notch_cleavage", {"kind": "nicd_rbpj", "accent": "top_left_ring"}, ["Netrin", "DCC", "guidance"]),
    ]
    return ("eb41_developmental_pathways", "Developmental Signaling Pathways", specs)


def _batch_42() -> Tuple[str, str, List[IconSpec]]:
    rm = "receptors-membranes"
    specs: List[IconSpec] = [
        ("nav_voltage_sodium", "Voltage-gated sodium channel Nav", rm, "slate_blue", "ion_channel", {"kind": "voltage_gated", "dir": "in"}, ["Nav", "sodium", "voltage-gated"]),
        ("nav_inactivated_ball", "Nav fast ball-and-chain inactivation", rm, "terracotta", "ion_channel", {"kind": "voltage_gated", "dir": "in", "ball_gate": True}, ["Nav", "inactivation", "gate"]),
        ("kv_voltage_potassium", "Voltage-gated potassium channel Kv", rm, "sage_teal", "ion_channel", {"kind": "voltage_gated", "dir": "out"}, ["Kv", "potassium", "repolarization"]),
        ("kv_shaker_n_type", "Kv N-type inactivated potassium pore", rm, "dusty_plum", "ion_channel", {"kind": "voltage_gated", "dir": "out", "ball_gate": True}, ["Kv", "N-type", "inactivation"]),
        ("cav_voltage_calcium", "Voltage-gated calcium channel Cav", rm, "muted_ochre", "ion_channel", {"kind": "voltage_gated", "dir": "in", "accent": "corner_tag_hex"}, ["Cav", "calcium", "voltage-gated"]),
        ("hcn_pacemaker_channel", "HCN hyperpolarization-activated channel", rm, "slate_blue", "ion_channel", {"kind": "voltage_gated", "dir": "in", "accent": "bottom_bar"}, ["HCN", "pacemaker", "cAMP"]),
        ("bk_ca_potassium", "BK calcium-activated potassium channel", rm, "sage_teal", "ion_channel", {"kind": "voltage_gated", "dir": "out", "accent": "twin_dots_bot"}, ["BK", "potassium", "calcium"]),
        ("kir_inward_rectifier", "Kir inward-rectifier potassium channel", rm, "dusty_plum", "ion_channel", {"kind": "voltage_gated", "dir": "in", "accent": "top_left_tri"}, ["Kir", "potassium", "rectifier"]),
        ("k2p_leak_channel", "K2P two-pore leak potassium channel", rm, "lab_graphite", "ion_channel", {"kind": "voltage_gated", "dir": "out", "accent": "side_ticks"}, ["K2P", "leak", "potassium"]),
        ("nachr_pentamer_pore", "Nicotinic acetylcholine receptor nAChR", rm, "terracotta", "ion_channel", {"kind": "ligand_gated"}, ["nAChR", "ligand-gated", "pentamer"]),
        ("gabaa_chloride_channel", "GABAA inhibitory chloride channel", rm, "slate_blue", "ion_channel", {"kind": "ligand_gated", "dash": "3 2"}, ["GABAA", "chloride", "inhibitory"]),
        ("glycine_receptor_pore", "Glycine receptor chloride channel", rm, "sage_teal", "ion_channel", {"kind": "ligand_gated", "accent": "corner_tag_ring"}, ["GlyR", "chloride", "synapse"]),
        ("nmda_mg_blocked", "NMDA receptor with Mg2+ pore plug", rm, "dusty_plum", "ion_channel", {"kind": "ligand_gated", "subunits": 4, "mg_plug": True}, ["NMDA", "glutamate", "magnesium"]),
        ("ampa_glutamate_channel", "AMPA fast excitatory glutamate pore", rm, "terracotta", "ion_channel", {"kind": "ligand_gated", "subunits": 4, "accent": "top_left_hex"}, ["AMPA", "glutamate", "excitatory"]),
        ("kainate_receptor_pore", "Kainate ionotropic glutamate channel", rm, "muted_ochre", "ion_channel", {"kind": "ligand_gated", "subunits": 4, "accent": "corner_tag_diamond"}, ["kainate", "glutamate", "channel"]),
        ("p2x_atp_trimeric", "P2X ATP-gated purinergic channel", rm, "muted_ochre", "ion_channel", {"kind": "top_down_pentamer", "subunits": 3}, ["P2X", "ATP", "purinergic"]),
        ("serotonin_5ht3_pore", "5-HT3 pentameric cation channel", rm, "dusty_plum", "ion_channel", {"kind": "top_down_pentamer", "subunits": 5}, ["5-HT3", "serotonin", "pentamer"]),
        ("piezo1_mechano_dome", "Piezo1 mechanosensitive propeller dome", rm, "sage_teal", "ion_channel", {"kind": "piezo_dome"}, ["Piezo1", "mechanosensitive", "dome"]),
        ("piezo2_touch_channel", "Piezo2 tactile mechanotransduction pore", rm, "slate_blue", "ion_channel", {"kind": "piezo_dome", "accent": "top_bar"}, ["Piezo2", "touch", "mechanosensitive"]),
        ("trpv1_heat_channel", "TRPV1 thermosensitive cation tetramer", rm, "terracotta", "ion_channel", {"kind": "top_down_pentamer", "subunits": 4}, ["TRPV1", "TRP", "heat"]),
        ("trpm8_cold_channel", "TRPM8 cold-sensing cation channel", rm, "slate_blue", "ion_channel", {"kind": "top_down_pentamer", "subunits": 4, "accent": "corner_tag_hex"}, ["TRPM8", "TRP", "cold"]),
        ("trpa1_irritant_pore", "TRPA1 chemosensory TRP channel", rm, "muted_ochre", "ion_channel", {"kind": "piezo_dome", "accent": "bottom_bar"}, ["TRPA1", "TRP", "channel"]),
        ("asic_proton_channel", "ASIC acid-sensing sodium channel", rm, "terracotta", "ion_channel", {"kind": "ligand_gated", "subunits": 3, "accent": "bottom_bar"}, ["ASIC", "proton", "acid-sensing"]),
        ("enac_epithelial_na", "ENaC epithelial sodium channel", rm, "slate_blue", "ion_channel", {"kind": "top_down_pentamer", "subunits": 3, "accent": "bottom_bar"}, ["ENaC", "sodium", "epithelium"]),
        ("cftr_chloride_channel", "CFTR phosphorylated chloride channel", rm, "sage_teal", "ion_channel", {"kind": "cftr"}, ["CFTR", "chloride", "ABC"]),
        ("aquaporin_water_pore", "Aquaporin hourglass water channel", rm, "slate_blue", "ion_channel", {"kind": "aquaporin"}, ["aquaporin", "water", "channel"]),
        ("aqp2_vasopressin_pore", "AQP2 regulated collecting-duct pore", rm, "sage_teal", "ion_channel", {"kind": "aquaporin", "accent": "corner_tag_ring"}, ["AQP2", "water", "kidney"]),
        ("orai1_stim1_crac", "STIM1-ORAI1 store-operated CRAC channel", rm, "muted_ochre", "transporter_pump", {"kind": "stim_orai"}, ["STIM1", "ORAI1", "CRAC"]),
        ("ryr_sarcoplasmic_ca", "Ryanodine receptor ER calcium release", rm, "terracotta", "transporter_pump", {"kind": "stim_orai", "accent": "top_left_hex"}, ["RyR", "calcium", "SR"]),
        ("ip3r_er_calcium", "IP3R ER calcium release tetramer", rm, "dusty_plum", "transporter_pump", {"kind": "stim_orai", "accent": "corner_tag_diamond"}, ["IP3R", "calcium", "ER"]),
        ("connexon_gap_hexamer", "Gap junction connexon hexamer pore", rm, "sage_teal", "ion_channel", {"kind": "top_down_pentamer", "subunits": 6}, ["connexon", "gap-junction", "hexamer"]),
        ("pannexin_atp_channel", "Pannexin heptameric ATP release pore", rm, "muted_ochre", "ion_channel", {"kind": "top_down_pentamer", "subunits": 7}, ["pannexin", "ATP", "heptamer"]),
        ("abc_inward_facing", "ABC transporter inward-facing state", rm, "slate_blue", "transporter_pump", {"kind": "abc_inward"}, ["ABC", "transporter", "inward"]),
        ("abc_outward_facing", "ABC transporter outward-facing efflux", rm, "terracotta", "transporter_pump", {"kind": "abc_outward"}, ["ABC", "transporter", "outward"]),
        ("mdr1_pglycoprotein", "Multidrug efflux ABCB1 transporter", rm, "dusty_plum", "transporter_pump", {"kind": "abc_outward", "accent": "corner_tag_tri"}, ["ABCB1", "efflux", "MDR"]),
        ("tap1_tap2_peptide", "TAP1-TAP2 ER peptide ABC transporter", rm, "sage_teal", "transporter_pump", {"kind": "abc_inward", "accent": "top_left_hex"}, ["TAP", "MHC-I", "ABC"]),
        ("na_k_atpase_pump", "Na+/K+-ATPase electrogenic P-type pump", rm, "slate_blue", "transporter_pump", {"kind": "p_type_atpase", "out_count": 3, "in_count": 2}, ["Na-K-ATPase", "P-type", "pump"]),
        ("serca_ca_atpase", "SERCA ER calcium P-type ATPase", rm, "muted_ochre", "transporter_pump", {"kind": "p_type_atpase", "out_count": 2, "in_count": 0, "accent": "corner_tag_hex"}, ["SERCA", "calcium", "ATPase"]),
        ("h_k_atpase_gastric", "H+/K+-ATPase gastric proton pump", rm, "terracotta", "transporter_pump", {"kind": "p_type_atpase", "out_count": 1, "in_count": 1, "accent": "bottom_bar"}, ["H-K-ATPase", "proton", "pump"]),
        ("v_type_proton_pump", "V-ATPase lysosomal rotary proton pump", rm, "dusty_plum", "transporter_pump", {"kind": "v_f_atpase"}, ["V-ATPase", "lysosome", "proton"]),
        ("f_type_atp_synthase", "F-type mitochondrial ATP synthase", rm, "muted_ochre", "transporter_pump", {"kind": "v_f_atpase", "accent": "corner_tag_ring"}, ["ATP-synthase", "mitochondria", "rotary"]),
        ("sglt_na_glucose_symp", "SGLT Na+-glucose coupled symporter", rm, "sage_teal", "transporter_pump", {"kind": "symporter"}, ["SGLT", "symporter", "glucose"]),
        ("nkcc_cotransporter", "NKCC Na-K-2Cl electroneutral symporter", rm, "slate_blue", "transporter_pump", {"kind": "symporter", "accent": "corner_tag_tri"}, ["NKCC", "symporter", "chloride"]),
        ("eaat_glutamate_symp", "EAAT glial glutamate uptake symporter", rm, "dusty_plum", "transporter_pump", {"kind": "symporter", "accent": "top_left_ring"}, ["EAAT", "glutamate", "uptake"]),
        ("ncx_na_ca_antiporter", "NCX Na+/Ca2+ membrane antiporter", rm, "terracotta", "transporter_pump", {"kind": "antiporter"}, ["NCX", "antiporter", "calcium"]),
        ("nhe_na_h_exchanger", "NHE Na+/H+ pH-regulating exchanger", rm, "muted_ochre", "transporter_pump", {"kind": "antiporter", "accent": "corner_tag_hex"}, ["NHE", "antiporter", "pH"]),
        ("ae1_band3_exchanger", "Band 3 Cl-/HCO3- anion antiporter", rm, "sage_teal", "transporter_pump", {"kind": "antiporter", "accent": "bottom_bar"}, ["AE1", "bicarbonate", "exchanger"]),
        ("glut_glucose_uniporter", "GLUT facilitative glucose uniporter", rm, "slate_blue", "transporter_pump", {"kind": "uniporter"}, ["GLUT", "uniporter", "glucose"]),
        ("lat1_amino_acid_exch", "LAT1 neutral amino-acid exchanger", rm, "dusty_plum", "transporter_pump", {"kind": "uniporter", "accent": "corner_tag_diamond"}, ["LAT1", "SLC7A5", "amino-acid"]),
        ("mcu_mito_calcium", "MCU mitochondrial calcium uniporter", rm, "terracotta", "transporter_pump", {"kind": "uniporter", "accent": "twin_dots_top"}, ["MCU", "mitochondria", "calcium"]),
    ]
    return ("eb42_ion_channels_transporters", "Ion Channels & Membrane Transporters", specs)


def _batch_43() -> Tuple[str, str, List[IconSpec]]:
    pm, sa = "proteins-molecules", "signaling-arrows"
    specs: List[IconSpec] = [
        ("ser_thr_phosphorylation", "Single-site Ser/Thr phosphorylation", pm, "terracotta", "ptm_tag", {"ptm": "phospho", "count": 1}, ["phosphorylation", "PTM", "serine"]),
        ("tyr_dual_phosphorylation", "Dual-site tyrosine phosphorylation", pm, "terracotta", "ptm_tag", {"ptm": "phospho", "count": 2}, ["tyrosine", "phosphorylation", "PTM"]),
        ("multisite_phospho_cluster", "Multisite hyperphosphorylation cluster", pm, "dusty_plum", "ptm_tag", {"ptm": "phospho", "count": 3}, ["hyperphosphorylation", "cluster", "PTM"]),
        ("histidine_phosphorelay", "Two-component histidine phosphorylation", pm, "slate_blue", "ptm_tag", {"ptm": "phospho", "count": 1, "accent": "top_left_hex"}, ["histidine", "phosphorelay", "PTM"]),
        ("dephosphorylation_switch", "Phosphatase-mediated dephosphorylation", sa, "sage_teal", "ptm_tag", {"ptm": "phospho", "count": 2, "accent": "brackets_both"}, ["dephosphorylation", "phosphatase", "PTM"]),
        ("k48_polyubiquitin_chain", "K48-linked degradative polyubiquitin", pm, "terracotta", "ptm_tag", {"ptm": "ub_k48"}, ["K48", "ubiquitin", "proteasome"]),
        ("k63_polyubiquitin_chain", "K63-linked signaling polyubiquitin", pm, "slate_blue", "ptm_tag", {"ptm": "ub_k63"}, ["K63", "ubiquitin", "signaling"]),
        ("m1_linear_ubiquitin", "M1 head-to-tail linear ubiquitin", pm, "muted_ochre", "ptm_tag", {"ptm": "ub_m1"}, ["M1", "linear-ubiquitin", "LUBAC"]),
        ("branched_k11_k48_ub", "Branched K11/K48 polyubiquitin signal", pm, "dusty_plum", "ptm_tag", {"ptm": "ub_branch"}, ["branched-ubiquitin", "K11", "K48"]),
        ("monoubiquitination_tag", "Single-site monoubiquitination tag", pm, "sage_teal", "ptm_tag", {"ptm": "ub_k63", "accent": "bottom_bar"}, ["monoubiquitin", "endocytosis", "PTM"]),
        ("e1_e2_e3_ub_cascade", "E1-E2-E3 ubiquitin conjugation cascade", sa, "muted_ochre", "ptm_tag", {"ptm": "e1e2e3"}, ["E1", "E2", "E3-ligase"]),
        ("ring_e3_ligase_transfer", "RING E3 ligase ubiquitin transfer", pm, "slate_blue", "ptm_tag", {"ptm": "e1e2e3", "accent": "corner_tag_hex"}, ["RING", "E3-ligase", "ubiquitin"]),
        ("hect_e3_thioester", "HECT E3 catalytic ubiquitin relay", pm, "terracotta", "ptm_tag", {"ptm": "e1e2e3", "accent": "corner_tag_tri"}, ["HECT", "E3-ligase", "ubiquitin"]),
        ("dub_deubiquitination", "Deubiquitinase chain trimming", sa, "sage_teal", "ptm_tag", {"ptm": "ub_k48", "accent": "brackets_both"}, ["DUB", "deubiquitinase", "PTM"]),
        ("sumo1_conjugation", "SUMO1 covalent protein conjugation", pm, "dusty_plum", "ptm_tag", {"ptm": "sumo"}, ["SUMO1", "SUMOylation", "PTM"]),
        ("polysumo23_chain", "Poly-SUMO2/3 stress response chain", pm, "slate_blue", "ptm_tag", {"ptm": "sumo", "accent": "twin_dots_top"}, ["SUMO2", "SUMO3", "stress"]),
        ("nedd8_cullin_neddylation", "NEDD8 cullin-RING neddylation", pm, "muted_ochre", "ptm_tag", {"ptm": "sumo", "accent": "corner_tag_diamond"}, ["NEDD8", "cullin", "neddylation"]),
        ("isg15_antiviral_tag", "ISG15 interferon-induced ISGylation", pm, "sage_teal", "ptm_tag", {"ptm": "sumo", "accent": "top_left_ring"}, ["ISG15", "ISGylation", "interferon"]),
        ("lysine_acetylation", "Lysine N-epsilon acetylation", pm, "muted_ochre", "ptm_tag", {"ptm": "acetyl"}, ["acetylation", "lysine", "HAT"]),
        ("histone_deacetylation", "HDAC/Sirtuin lysine deacetylation", sa, "lab_graphite", "ptm_tag", {"ptm": "acetyl", "accent": "brackets_both"}, ["HDAC", "sirtuin", "deacetylation"]),
        ("lysine_lactylation", "Metabolic lysine lactylation", pm, "terracotta", "ptm_tag", {"ptm": "acetyl", "accent": "corner_tag_ring"}, ["lactylation", "metabolism", "PTM"]),
        ("lysine_succinylation", "Mitochondrial lysine succinylation", pm, "sage_teal", "ptm_tag", {"ptm": "acetyl", "accent": "bottom_bar"}, ["succinylation", "mitochondria", "PTM"]),
        ("lysine_monomethylation", "Lysine monomethylation (Kme1)", pm, "slate_blue", "ptm_tag", {"ptm": "methyl", "degree": 1}, ["methylation", "Kme1", "PTM"]),
        ("lysine_dimethylation", "Lysine dimethylation (Kme2)", pm, "dusty_plum", "ptm_tag", {"ptm": "methyl", "degree": 2}, ["methylation", "Kme2", "PTM"]),
        ("lysine_trimethylation", "Lysine trimethylation (Kme3)", pm, "terracotta", "ptm_tag", {"ptm": "methyl", "degree": 3}, ["methylation", "Kme3", "epigenetics"]),
        ("arginine_methylation", "Arginine asymmetric dimethylation", pm, "sage_teal", "ptm_tag", {"ptm": "methyl", "degree": 2, "accent": "top_left_hex"}, ["arginine", "PRMT", "methylation"]),
        ("o_glcnacylation_switch", "Nutrient-sensing O-GlcNAcylation", pm, "sage_teal", "ptm_tag", {"ptm": "oglcnac"}, ["O-GlcNAc", "OGT", "nutrient"]),
        ("oga_oglcnac_removal", "OGA O-GlcNAcase hydrolase switch", sa, "lab_graphite", "ptm_tag", {"ptm": "oglcnac", "accent": "brackets_both"}, ["OGA", "O-GlcNAc", "PTM"]),
        ("n_linked_glycosylation", "Branched N-linked glycosylation tree", pm, "slate_blue", "ptm_tag", {"ptm": "nglycan"}, ["N-glycosylation", "glycan", "ER"]),
        ("sialylated_complex_glycan", "Complex sialylated N-glycan cap", pm, "dusty_plum", "ptm_tag", {"ptm": "nglycan", "accent": "top_left_tri"}, ["sialic-acid", "N-glycan", "Golgi"]),
        ("o_linked_mucin_glycan", "O-linked mucin-type glycosylation", pm, "muted_ochre", "ptm_tag", {"ptm": "nglycan", "accent": "bottom_bar"}, ["O-glycosylation", "mucin", "glycan"]),
        ("s_palmitoylation_anchor", "S-palmitoylation reversible lipid anchor", pm, "muted_ochre", "ptm_tag", {"ptm": "palmitoyl"}, ["palmitoylation", "lipid-anchor", "membrane"]),
        ("n_myristoylation_anchor", "N-myristoylation N-terminal acyl anchor", pm, "sage_teal", "ptm_tag", {"ptm": "palmitoyl", "accent": "corner_tag_hex"}, ["myristoylation", "acyl", "membrane"]),
        ("farnesylation_caax", "C-terminal farnesylation isoprenoid tail", pm, "terracotta", "ptm_tag", {"ptm": "prenyl"}, ["farnesylation", "prenylation", "RAS"]),
        ("geranylgeranylation", "Geranylgeranylation 20-carbon anchor", pm, "dusty_plum", "ptm_tag", {"ptm": "prenyl", "accent": "corner_tag_diamond"}, ["geranylgeranylation", "Rho", "Rab"]),
        ("gpi_membrane_anchor", "GPI glycophosphatidylinositol anchor", pm, "slate_blue", "ptm_tag", {"ptm": "prenyl", "accent": "top_left_ring"}, ["GPI-anchor", "membrane", "lipid"]),
        ("poly_adp_ribosylation", "PARP branched poly-ADP-ribosylation", pm, "dusty_plum", "ptm_tag", {"ptm": "parp"}, ["PARylation", "PARP", "DNA-repair"]),
        ("mono_adp_ribosylation", "Mono-ADP-ribosylation MARylation", pm, "muted_ochre", "ptm_tag", {"ptm": "parp", "accent": "bottom_bar"}, ["MARylation", "ADP-ribose", "PTM"]),
        ("s_nitrosylation_redox", "Cysteine S-nitrosylation redox switch", pm, "terracotta", "ptm_tag", {"ptm": "nitrosyl"}, ["S-nitrosylation", "NO", "redox"]),
        ("s_glutathionylation", "Oxidative S-glutathionylation shield", pm, "sage_teal", "ptm_tag", {"ptm": "nitrosyl", "accent": "corner_tag_hex"}, ["glutathionylation", "redox", "ROS"]),
        ("proline_hydroxylation", "PHD oxygen-sensing proline hydroxylation", pm, "slate_blue", "ptm_tag", {"ptm": "nitrosyl", "accent": "top_left_tri"}, ["hydroxylation", "HIF", "oxygen"]),
        ("arginine_citrullination", "PADI-mediated arginine citrullination", pm, "dusty_plum", "ptm_tag", {"ptm": "nitrosyl", "accent": "bottom_bar"}, ["citrullination", "PADI4", "NETosis"]),
        ("disulfide_redox_switch", "Reversible disulfide bond redox switch", pm, "muted_ochre", "ptm_tag", {"ptm": "disulfide"}, ["disulfide", "cysteine", "redox"]),
        ("thioredoxin_reduction", "Thioredoxin disulfide reduction", sa, "sage_teal", "ptm_tag", {"ptm": "disulfide", "accent": "brackets_both"}, ["thioredoxin", "reduction", "redox"]),
        ("caspase_proteolysis", "Caspase site-specific proteolytic cleavage", sa, "terracotta", "ptm_tag", {"ptm": "cleavage"}, ["caspase", "proteolysis", "apoptosis"]),
        ("mmp_ectodomain_shed", "MMP/ADAM ectodomain shedding cleavage", sa, "slate_blue", "ptm_tag", {"ptm": "cleavage", "accent": "top_bar"}, ["MMP", "shedding", "protease"]),
        ("furin_proprotein_cleave", "Furin proprotein convertase maturation", sa, "muted_ochre", "ptm_tag", {"ptm": "cleavage", "accent": "bottom_bar"}, ["furin", "maturation", "protease"]),
        ("calpain_ca_cleavage", "Calpain calcium-dependent proteolysis", sa, "dusty_plum", "ptm_tag", {"ptm": "cleavage", "accent": "corner_tag_ring"}, ["calpain", "calcium", "cleavage"]),
        ("sh2_phosphotyrosine_read", "SH2 domain reading phosphotyrosine", pm, "slate_blue", "ptm_tag", {"ptm": "phospho", "count": 1, "accent": "bottom_right_sq"}, ["SH2", "reader", "phosphotyrosine"]),
        ("bromodomain_acetyl_read", "Bromodomain reading acetyl-lysine", pm, "muted_ochre", "ptm_tag", {"ptm": "acetyl", "accent": "top_left_tri"}, ["bromodomain", "reader", "acetylation"]),
    ]
    return ("eb43_ptm_protein_switches", "PTMs & Protein Modification Switches", specs)


def _batch_44() -> Tuple[str, str, List[IconSpec]]:
    sa, ci = "signaling-arrows", "cells-immune"
    specs: List[IconSpec] = [
        ("autocrine_self_loop", "Autocrine self-stimulation loop", sa, "terracotta", "cell_comm", {"mode": "autocrine"}, ["autocrine", "self-loop", "secretion"]),
        ("autocrine_inhibitory", "Autocrine negative feedback secretion", sa, "slate_blue", "cell_comm", {"mode": "autocrine", "accent": "brackets_both"}, ["autocrine", "negative-feedback", "cell"]),
        ("intracrine_nuclear", "Intracrine intracellular ligand signaling", sa, "dusty_plum", "cell_comm", {"mode": "autocrine", "accent": "bottom_bar"}, ["intracrine", "intracellular", "ligand"]),
        ("paracrine_diffusion", "Paracrine local diffusion signaling", sa, "sage_teal", "cell_comm", {"mode": "paracrine"}, ["paracrine", "diffusion", "cytokine"]),
        ("paracrine_cytokine_burst", "Paracrine inflammatory cytokine burst", ci, "terracotta", "cell_comm", {"mode": "paracrine", "accent": "top_left_tri"}, ["paracrine", "cytokine", "immune"]),
        ("paracrine_growth_factor", "Paracrine trophic growth factor cue", sa, "slate_blue", "cell_comm", {"mode": "paracrine", "accent": "corner_tag_hex"}, ["paracrine", "growth-factor", "niche"]),
        ("paracrine_reciprocal", "Bidirectional reciprocal paracrine loop", sa, "muted_ochre", "cell_comm", {"mode": "paracrine", "accent": "twin_dots_top"}, ["paracrine", "reciprocal", "crosstalk"]),
        ("endocrine_bloodstream", "Endocrine vascular hormone transport", sa, "terracotta", "cell_comm", {"mode": "endocrine"}, ["endocrine", "hormone", "bloodstream"]),
        ("neuroendocrine_release", "Neuroendocrine portal hormone release", sa, "dusty_plum", "cell_comm", {"mode": "endocrine", "accent": "corner_tag_ring"}, ["neuroendocrine", "pituitary", "hormone"]),
        ("endocrine_feedback_axis", "Endocrine long-range feedback axis", sa, "slate_blue", "cell_comm", {"mode": "endocrine", "accent": "bottom_bar"}, ["endocrine", "feedback", "axis"]),
        ("juxtacrine_direct_contact", "Juxtacrine membrane-bound cell contact", sa, "sage_teal", "cell_comm", {"mode": "juxtacrine"}, ["juxtacrine", "contact", "membrane"]),
        ("juxtacrine_bidirectional", "Bidirectional Eph-ephrin juxtacrine", sa, "muted_ochre", "cell_comm", {"mode": "juxtacrine", "accent": "top_bar"}, ["juxtacrine", "Eph", "bidirectional"]),
        ("juxtacrine_immune_apc", "APC-to-T-cell juxtacrine engagement", ci, "slate_blue", "cell_comm", {"mode": "juxtacrine", "accent": "corner_tag_diamond"}, ["juxtacrine", "APC", "T-cell"]),
        ("synaptic_chemical_cleft", "Chemical synaptic vesicle transmission", sa, "slate_blue", "cell_comm", {"mode": "synaptic"}, ["synapse", "neurotransmitter", "vesicle"]),
        ("synaptic_inhibitory_gaba", "Inhibitory GABAergic synaptic cleft", sa, "dusty_plum", "cell_comm", {"mode": "synaptic", "accent": "brackets_both"}, ["synapse", "GABA", "inhibitory"]),
        ("synaptic_retrograde_ecb", "Retrograde endocannabinoid synaptic cue", sa, "sage_teal", "cell_comm", {"mode": "synaptic", "accent": "top_left_tri"}, ["retrograde", "synapse", "endocannabinoid"]),
        ("neuromuscular_junction", "Neuromuscular motor endplate synapse", sa, "terracotta", "cell_comm", {"mode": "synaptic", "accent": "bottom_bar"}, ["NMJ", "synapse", "acetylcholine"]),
        ("tunneling_nanotube_tnt", "Tunneling nanotube cytoplasmic bridge", sa, "sage_teal", "cell_comm", {"mode": "nanotube"}, ["nanotube", "TNT", "cargo"]),
        ("tnt_mitochondria_transfer", "Nanotube organelle and vesicle transfer", sa, "muted_ochre", "cell_comm", {"mode": "nanotube", "accent": "top_bar"}, ["nanotube", "mitochondria", "transfer"]),
        ("cytoneme_filopodia", "Cytoneme morphogen delivery filopodium", sa, "slate_blue", "cell_comm", {"mode": "nanotube", "accent": "corner_tag_hex"}, ["cytoneme", "filopodia", "morphogen"]),
        ("gap_junction_ca_wave", "Gap-junction coupled calcium wave", sa, "terracotta", "cell_comm", {"mode": "nanotube", "accent": "twin_dots_bot"}, ["gap-junction", "calcium-wave", "syncytium"]),
        ("exosome_mvb_transfer", "Exosome extracellular vesicle transfer", sa, "slate_blue", "cell_comm", {"mode": "exosome"}, ["exosome", "EV", "vesicle"]),
        ("microvesicle_shedding", "Plasma-membrane microvesicle shedding", sa, "dusty_plum", "cell_comm", {"mode": "exosome", "accent": "top_left_ring"}, ["microvesicle", "ectosome", "EV"]),
        ("exosome_mirna_cargo", "Exosomal microRNA paracrine delivery", sa, "sage_teal", "cell_comm", {"mode": "exosome", "accent": "corner_tag_diamond"}, ["exosome", "miRNA", "cargo"]),
        ("apoptotic_body_clearance", "Apoptotic body efferocytosis signal", ci, "muted_ochre", "cell_comm", {"mode": "exosome", "accent": "bottom_bar"}, ["apoptotic-body", "efferocytosis", "find-me"]),
        ("chemotaxis_gradient_mig", "Chemotaxis polarized cell migration", sa, "terracotta", "cell_comm", {"mode": "chemotaxis"}, ["chemotaxis", "gradient", "migration"]),
        ("haptotaxis_ecm_cue", "Haptotaxis surface-bound ECM guidance", sa, "muted_ochre", "cell_comm", {"mode": "chemotaxis", "accent": "bottom_bar"}, ["haptotaxis", "ECM", "migration"]),
        ("durotaxis_stiffness_mig", "Durotaxis stiffness-gradient migration", sa, "lab_graphite", "cell_comm", {"mode": "chemotaxis", "accent": "top_left_hex"}, ["durotaxis", "mechanosensing", "stiffness"]),
        ("chemorepulsion_escape", "Chemorepulsion away from repellent cue", sa, "dusty_plum", "cell_comm", {"mode": "chemotaxis", "accent": "brackets_both"}, ["chemorepulsion", "guidance", "migration"]),
        ("neutrophil_swarming", "Neutrophil LTB4 chemotactic swarming", ci, "terracotta", "cell_comm", {"mode": "chemotaxis", "accent": "corner_tag_tri"}, ["neutrophil", "LTB4", "swarming"]),
        ("contact_inhibition_prolif", "Confluent contact inhibition of growth", sa, "sage_teal", "cell_comm", {"mode": "contact_inhib"}, ["contact-inhibition", "confluence", "epithelium"]),
        ("cadherin_adherens_stop", "E-cadherin adherens junction signaling", sa, "slate_blue", "cell_comm", {"mode": "contact_inhib", "accent": "top_bar"}, ["E-cadherin", "adherens", "junction"]),
        ("loss_contact_inhibition", "Loss of contact inhibition overgrowth", sa, "terracotta", "cell_comm", {"mode": "contact_inhib", "accent": "corner_tag_tri"}, ["overgrowth", "cancer", "contact-inhibition"]),
        ("cell_competition_fitness", "Neighbor fitness cell competition", sa, "dusty_plum", "cell_comm", {"mode": "contact_inhib", "accent": "bottom_bar"}, ["cell-competition", "fitness", "epithelium"]),
        ("quorum_sensing_density", "Population quorum-sensing threshold", sa, "sage_teal", "cell_comm", {"mode": "quorum"}, ["quorum-sensing", "density", "autoinducer"]),
        ("collective_cell_migration", "Leader-follower collective migration", sa, "slate_blue", "cell_comm", {"mode": "quorum", "accent": "top_bar"}, ["collective-migration", "leader-cell", "sheet"]),
        ("bystander_paracrine_wave", "Stress-induced bystander signaling wave", sa, "terracotta", "cell_comm", {"mode": "quorum", "accent": "corner_tag_ring"}, ["bystander", "paracrine", "wave"]),
        ("senescence_sasp_field", "Senescent SASP inflammatory field", ci, "muted_ochre", "cell_comm", {"mode": "quorum", "accent": "bottom_bar"}, ["SASP", "senescence", "paracrine"]),
        ("stem_cell_niche_support", "Stem-cell niche asymmetric support", sa, "sage_teal", "cell_comm", {"mode": "juxtacrine", "accent": "bottom_bar"}, ["stem-cell", "niche", "asymmetric"]),
        ("trogocytosis_membrane", "Immune trogocytosis membrane nibbling", ci, "dusty_plum", "cell_comm", {"mode": "juxtacrine", "accent": "top_left_tri"}, ["trogocytosis", "membrane", "immune"]),
        ("transcytosis_epithelial", "Epithelial receptor-mediated transcytosis", sa, "slate_blue", "cell_comm", {"mode": "endocrine", "accent": "top_left_hex"}, ["transcytosis", "barrier", "transport"]),
        ("diapedesis_extravasation", "Leukocyte transendothelial migration", ci, "terracotta", "cell_comm", {"mode": "endocrine", "accent": "corner_tag_tri"}, ["diapedesis", "extravasation", "leukocyte"]),
        ("metabolic_lactate_shuttle", "Astrocyte-neuron metabolic coupling", sa, "muted_ochre", "cell_comm", {"mode": "paracrine", "accent": "bottom_bar"}, ["metabolic-coupling", "shuttle", "paracrine"]),
        ("microglia_neuron_prune", "Microglia-synapse complement pruning", ci, "dusty_plum", "cell_comm", {"mode": "synaptic", "accent": "corner_tag_hex"}, ["microglia", "pruning", "synapse"]),
        ("macrophage_fibroblast_loop", "Macrophage-fibroblast reciprocal circuit", ci, "sage_teal", "cell_comm", {"mode": "paracrine", "accent": "brackets_both"}, ["macrophage", "fibroblast", "circuit"]),
        ("vascular_pericyte_cross", "Endothelial-pericyte PDGFB crosstalk", sa, "slate_blue", "cell_comm", {"mode": "juxtacrine", "accent": "twin_dots_top"}, ["pericyte", "endothelium", "crosstalk"]),
        ("tumor_stroma_paracrine", "Tumor-stroma reciprocal signaling", sa, "terracotta", "cell_comm", {"mode": "exosome", "accent": "corner_tag_tri"}, ["TME", "stroma", "paracrine"]),
        ("biofilm_quorum_matrix", "Microbial biofilm quorum coordination", sa, "muted_ochre", "cell_comm", {"mode": "quorum", "accent": "brackets_both"}, ["biofilm", "quorum", "microbe"]),
        ("electric_synapse_gap", "Electrical synapse bidirectional gap", sa, "slate_blue", "cell_comm", {"mode": "nanotube", "accent": "brackets_both"}, ["electrical-synapse", "connexin", "coupling"]),
        ("mechano_junction_tension", "Intercellular mechanical force relay", sa, "lab_graphite", "cell_comm", {"mode": "contact_inhib", "accent": "side_ticks"}, ["mechanotransduction", "tension", "junction"]),
    ]
    return ("eb44_cell_cell_communication", "Cell-Cell Communication Modes", specs)


def _batch_45() -> Tuple[str, str, List[IconSpec]]:
    rm, ci, pm = "receptors-membranes", "cells-immune", "proteins-molecules"
    specs: List[IconSpec] = [
        ("tcr_cd3_itam_complex", "TCR-CD3 octameric ITAM complex", rm, "slate_blue", "immune_receptor", {"kind": "tcr_cd3"}, ["TCR", "CD3", "ITAM"]),
        ("tcr_pmhc_lck_zap70", "pMHC-TCR LCK-ZAP70 activation", ci, "terracotta", "immune_receptor", {"kind": "tcr_cd3", "accent": "top_bar"}, ["pMHC", "LCK", "ZAP70"]),
        ("lat_slp76_signalosome", "LAT-SLP76 membrane signalosome", pm, "sage_teal", "immune_receptor", {"kind": "lat_signalosome"}, ["LAT", "SLP76", "T-cell"]),
        ("cd4_coreceptor_lck", "CD4 MHC-II coreceptor with LCK", rm, "slate_blue", "immune_receptor", {"kind": "tcr_cd3", "accent": "corner_tag_hex"}, ["CD4", "MHC-II", "LCK"]),
        ("cd8_coreceptor_lck", "CD8 alpha-beta MHC-I coreceptor", rm, "dusty_plum", "immune_receptor", {"kind": "tcr_cd3", "accent": "corner_tag_tri"}, ["CD8", "MHC-I", "LCK"]),
        ("car_chimeric_receptor", "Chimeric antigen receptor signaling", rm, "terracotta", "immune_receptor", {"kind": "fcr", "accent": "corner_tag_diamond"}, ["CAR-T", "ITAM", "receptor"]),
        ("bcr_igalpha_igbeta", "BCR mIg with Ig-alpha/Ig-beta ITAM", rm, "slate_blue", "immune_receptor", {"kind": "bcr"}, ["BCR", "Ig-alpha", "B-cell"]),
        ("bcr_syk_btk_blnk", "BCR SYK-BTK-BLNK activation hub", pm, "dusty_plum", "immune_receptor", {"kind": "lat_signalosome", "accent": "corner_tag_hex"}, ["SYK", "BTK", "BLNK"]),
        ("cd19_cd21_bcr_corec", "CD19-CD21 complement BCR coreceptor", rm, "sage_teal", "immune_receptor", {"kind": "bcr", "accent": "top_left_ring"}, ["CD19", "CD21", "BCR"]),
        ("fcgr1_high_affinity", "Fc-gamma-RI ITAM activating receptor", rm, "terracotta", "immune_receptor", {"kind": "fcr"}, ["FcR", "IgG", "ITAM"]),
        ("fcgr2b_itim_inhibitory", "Fc-gamma-RIIb ITIM inhibitory receptor", rm, "lab_graphite", "immune_receptor", {"kind": "fcr", "accent": "brackets_both"}, ["FcRIIb", "ITIM", "SHIP1"]),
        ("fcgr3a_adcc_nk", "Fc-gamma-RIIIa NK ADCC receptor", ci, "sage_teal", "immune_receptor", {"kind": "fcr", "accent": "corner_tag_tri"}, ["CD16", "ADCC", "NK-cell"]),
        ("fcer1_mast_degran", "Fc-epsilon-RI IgE mast-cell receptor", rm, "muted_ochre", "immune_receptor", {"kind": "fcr", "accent": "twin_dots_bot"}, ["Fc-epsilon-RI", "IgE", "mast-cell"]),
        ("fcrn_igg_salvage", "Neonatal FcRn IgG recycling receptor", rm, "slate_blue", "immune_receptor", {"kind": "fcr", "accent": "bottom_bar"}, ["FcRn", "IgG", "recycling"]),
        ("cd28_b7_costimulation", "CD28-CD80/86 T-cell costimulation", ci, "sage_teal", "immune_receptor", {"kind": "costim"}, ["CD28", "B7", "costimulation"]),
        ("41bb_tnfr_costim", "4-1BB (CD137) TRAF costimulation", ci, "terracotta", "immune_receptor", {"kind": "costim", "accent": "corner_tag_hex"}, ["4-1BB", "CD137", "costimulation"]),
        ("ox40_ox40l_costim", "OX40-OX40L T-cell survival signal", ci, "muted_ochre", "immune_receptor", {"kind": "costim", "accent": "corner_tag_diamond"}, ["OX40", "TNFR", "costimulation"]),
        ("icos_icosl_tfh", "ICOS-ICOSL follicular helper signal", ci, "slate_blue", "immune_receptor", {"kind": "costim", "accent": "top_left_ring"}, ["ICOS", "Tfh", "costimulation"]),
        ("cd40_cd40l_licensing", "CD40-CD40L DC and B-cell licensing", ci, "dusty_plum", "immune_receptor", {"kind": "costim", "accent": "twin_dots_top"}, ["CD40", "CD40L", "licensing"]),
        ("cd27_cd70_memory", "CD27-CD70 memory T-cell expansion", ci, "sage_teal", "immune_receptor", {"kind": "costim", "accent": "bottom_bar"}, ["CD27", "CD70", "memory"]),
        ("pd1_pdl1_checkpoint", "PD-1/PD-L1 SHP2 checkpoint brake", ci, "terracotta", "immune_receptor", {"kind": "checkpoint"}, ["PD-1", "PD-L1", "checkpoint"]),
        ("ctla4_b7_checkpoint", "CTLA-4 competitive CD80/86 brake", ci, "dusty_plum", "immune_receptor", {"kind": "checkpoint", "accent": "corner_tag_hex"}, ["CTLA-4", "B7", "checkpoint"]),
        ("lag3_mhcii_checkpoint", "LAG-3 MHC-II inhibitory checkpoint", ci, "slate_blue", "immune_receptor", {"kind": "checkpoint", "accent": "top_left_tri"}, ["LAG-3", "MHC-II", "checkpoint"]),
        ("tim3_gal9_checkpoint", "TIM-3 Galectin-9 exhaustion brake", ci, "muted_ochre", "immune_receptor", {"kind": "checkpoint", "accent": "corner_tag_diamond"}, ["TIM-3", "exhaustion", "checkpoint"]),
        ("tigit_cd155_checkpoint", "TIGIT-CD155 inhibitory NK/T brake", ci, "lab_graphite", "immune_receptor", {"kind": "checkpoint", "accent": "bottom_bar"}, ["TIGIT", "CD155", "checkpoint"]),
        ("sirpa_cd47_dont_eat", "SIRP-alpha/CD47 macrophage checkpoint", ci, "terracotta", "immune_receptor", {"kind": "checkpoint", "accent": "twin_dots_top"}, ["CD47", "SIRPa", "macrophage"]),
        ("nkg2a_hlae_nk_brake", "NKG2A-HLA-E NK inhibitory receptor", ci, "dusty_plum", "immune_receptor", {"kind": "checkpoint", "accent": "top_left_ring"}, ["NKG2A", "HLA-E", "NK-cell"]),
        ("nkg2d_mica_nk_act", "NKG2D stress-ligand NK activation", ci, "sage_teal", "immune_receptor", {"kind": "costim", "accent": "top_left_tri"}, ["NKG2D", "NK-cell", "activation"]),
        ("kir_mhci_missing_self", "KIR MHC-I missing-self recognition", ci, "slate_blue", "immune_receptor", {"kind": "checkpoint", "accent": "side_ticks"}, ["KIR", "NK-cell", "MHC-I"]),
        ("checkpoint_blockade_ab", "Antibody checkpoint blockade release", ci, "sage_teal", "immune_receptor", {"kind": "checkpoint", "accent": "brackets_both"}, ["ICB", "PD-1", "immunotherapy"]),
        ("classical_complement_c1q", "Classical C1q-C3 convertase cascade", pm, "slate_blue", "complement_inflammasome", {"kind": "complement_cascade"}, ["complement", "C1q", "C3"]),
        ("lectin_mbl_complement", "Mannose-binding lectin complement", pm, "sage_teal", "complement_inflammasome", {"kind": "complement_cascade", "accent": "corner_tag_hex"}, ["MBL", "lectin", "complement"]),
        ("alternative_c3b_loop", "Alternative C3bBb amplification loop", pm, "muted_ochre", "complement_inflammasome", {"kind": "complement_cascade", "accent": "top_left_ring"}, ["C3b", "alternative", "complement"]),
        ("c3a_c5a_anaphylatoxin", "C3a/C5a anaphylatoxin chemotaxis", ci, "terracotta", "complement_inflammasome", {"kind": "complement_cascade", "accent": "bottom_bar"}, ["C3a", "C5a", "anaphylatoxin"]),
        ("mac_c5b9_lytic_pore", "C5b-9 membrane attack complex pore", rm, "terracotta", "complement_inflammasome", {"kind": "mac_pore"}, ["MAC", "C5b-9", "lysis"]),
        ("cd59_mac_protection", "CD59 host protection blocking MAC", rm, "lab_graphite", "complement_inflammasome", {"kind": "mac_pore", "accent": "brackets_both"}, ["CD59", "complement", "protection"]),
        ("nlrp3_inflammasome_hub", "NLRP3-ASC-Caspase-1 inflammasome", ci, "terracotta", "complement_inflammasome", {"kind": "inflammasome", "spokes": 7}, ["NLRP3", "inflammasome", "caspase-1"]),
        ("nlrc4_naip_inflammasome", "NAIP-NLRC4 bacterial inflammasome", ci, "dusty_plum", "complement_inflammasome", {"kind": "inflammasome", "spokes": 9}, ["NLRC4", "NAIP", "inflammasome"]),
        ("aim2_dna_inflammasome", "AIM2 cytosolic DNA inflammasome", ci, "slate_blue", "complement_inflammasome", {"kind": "inflammasome", "spokes": 6}, ["AIM2", "dsDNA", "inflammasome"]),
        ("pyrin_inflammasome", "Pyrin Rho-inactivation inflammasome", ci, "muted_ochre", "complement_inflammasome", {"kind": "inflammasome", "spokes": 5}, ["Pyrin", "inflammasome", "ASC"]),
        ("noncanonical_casp4_5", "Caspase-4/5/11 cytosolic LPS sensor", ci, "terracotta", "complement_inflammasome", {"kind": "inflammasome", "spokes": 8}, ["caspase-11", "LPS", "pyroptosis"]),
        ("gasdermin_d_pyroptosis", "Gasdermin-D N-terminal pyroptotic pore", rm, "terracotta", "complement_inflammasome", {"kind": "mac_pore", "efflux": True, "accent": "corner_tag_tri"}, ["GSDMD", "pyroptosis", "pore"]),
        ("gasdermin_e_pore", "Gasdermin-E caspase-3 lytic pore", rm, "dusty_plum", "complement_inflammasome", {"kind": "mac_pore", "efflux": True, "accent": "top_left_hex"}, ["GSDME", "pyroptosis", "caspase-3"]),
        ("perforin_granzyme_pore", "Perforin pore delivering granzyme B", ci, "slate_blue", "complement_inflammasome", {"kind": "mac_pore", "accent": "bottom_bar"}, ["perforin", "granzyme", "CTL"]),
        ("mlkl_necroptosis_pore", "Phospho-MLKL necroptotic membrane pore", rm, "muted_ochre", "complement_inflammasome", {"kind": "mac_pore", "accent": "corner_tag_diamond"}, ["MLKL", "necroptosis", "pore"]),
        ("immunological_synapse", "Bullseye cSMAC/pSMAC immune synapse", ci, "slate_blue", "complement_inflammasome", {"kind": "immune_synapse_bullseye"}, ["immune-synapse", "cSMAC", "pSMAC"]),
        ("csmac_tcr_cluster", "Central cSMAC TCR microcluster", ci, "terracotta", "complement_inflammasome", {"kind": "immune_synapse_bullseye", "accent": "corner_tag_tri"}, ["cSMAC", "TCR", "synapse"]),
        ("lfa1_icam1_psmac", "Peripheral pSMAC LFA-1/ICAM-1 ring", ci, "sage_teal", "complement_inflammasome", {"kind": "immune_synapse_bullseye", "accent": "top_bar"}, ["LFA-1", "ICAM-1", "pSMAC"]),
        ("calcineurin_nfat_tcell", "TCR calcium-calcineurin-NFAT axis", ci, "dusty_plum", "immune_receptor", {"kind": "lat_signalosome", "accent": "bottom_bar"}, ["NFAT", "calcineurin", "T-cell"]),
        ("cbm_card11_bcl10_malt1", "CARD11-BCL10-MALT1 antigen hub", pm, "muted_ochre", "immune_receptor", {"kind": "lat_signalosome", "accent": "top_left_tri"}, ["CBM", "CARD11", "MALT1"]),
    ]
    return ("eb45_immune_signaling_cascades", "Immune Signaling & Effector Cascades", specs)


def _batch_46() -> Tuple[str, str, List[IconSpec]]:
    la, sa, pm = "labware-assays", "signaling-arrows", "proteins-molecules"
    specs: List[IconSpec] = [
        ("fret_biosensor_closed", "FRET biosensor closed high-transfer state", la, "sage_teal", "biosensor", {"kind": "fret_closed"}, ["FRET", "biosensor", "fluorescence"]),
        ("fret_biosensor_open", "FRET biosensor open low-transfer state", la, "slate_blue", "biosensor", {"kind": "fret_open"}, ["FRET", "open", "biosensor"]),
        ("bret_bioluminescence", "BRET luciferase-acceptor energy transfer", la, "muted_ochre", "biosensor", {"kind": "fret_closed", "accent": "corner_tag_ring"}, ["BRET", "luciferase", "biosensor"]),
        ("kinase_activity_reporter", "FRET kinase activity biosensor", la, "terracotta", "biosensor", {"kind": "fret_closed", "accent": "top_left_hex"}, ["KAR", "FRET", "kinase"]),
        ("calcium_gcamp_sensor", "Genetically encoded calcium biosensor", la, "sage_teal", "biosensor", {"kind": "fret_open", "accent": "corner_tag_diamond"}, ["calcium", "biosensor", "indicator"]),
        ("camp_epac_fret", "Intramolecular cAMP FRET sensor", la, "dusty_plum", "biosensor", {"kind": "fret_open", "accent": "bottom_bar"}, ["cAMP", "FRET", "biosensor"]),
        ("split_luciferase_comp", "Split-luciferase complementation assay", la, "muted_ochre", "biosensor", {"kind": "split_comp"}, ["split-luciferase", "complementation", "PPI"]),
        ("bifc_split_fluorophore", "BiFC bimolecular fluorescence assembly", la, "sage_teal", "biosensor", {"kind": "split_comp", "accent": "corner_tag_hex"}, ["BiFC", "split-FP", "PPI"]),
        ("split_tev_protease", "Split-TEV protease proximity reporter", la, "terracotta", "biosensor", {"kind": "split_comp", "accent": "top_left_tri"}, ["split-TEV", "protease", "reporter"]),
        ("split_ubiquitin_sensor", "Split-ubiquitin membrane PPI sensor", la, "slate_blue", "biosensor", {"kind": "split_comp", "accent": "bottom_bar"}, ["split-ubiquitin", "membrane", "PPI"]),
        ("optogenetic_lov2_switch", "Blue-light LOV2 optogenetic switch", la, "slate_blue", "biosensor", {"kind": "optogenetic"}, ["optogenetics", "LOV2", "light-switch"]),
        ("optogenetic_cry2_cib1", "CRY2-CIB1 light-induced dimerizer", la, "dusty_plum", "biosensor", {"kind": "optogenetic", "accent": "corner_tag_hex"}, ["CRY2", "CIB1", "optogenetics"]),
        ("optogenetic_phyb_pif", "Red/far-red PhyB-PIF reversible switch", la, "terracotta", "biosensor", {"kind": "optogenetic", "accent": "corner_tag_tri"}, ["PhyB", "PIF", "optogenetics"]),
        ("channelrhodopsin_opto", "Light-gated opsin depolarization switch", la, "muted_ochre", "biosensor", {"kind": "optogenetic", "accent": "bottom_bar"}, ["opsin", "optogenetics", "cation"]),
        ("chemogenetic_dreadd", "Chemogenetic designer receptor switch", la, "sage_teal", "gpcr_complex", {"variant": "biased", "ligand": "allosteric"}, ["DREADD", "chemogenetics", "GPCR"]),
        ("proximity_ligation_pla", "Proximity ligation dual-antibody assay", la, "dusty_plum", "biosensor", {"kind": "pla"}, ["PLA", "proximity", "rolling-circle"]),
        ("proximity_biotin_label", "Enzyme-catalyzed proximity biotinylation", la, "muted_ochre", "biosensor", {"kind": "pla", "accent": "corner_tag_diamond"}, ["proximity-labeling", "biotin", "interactome"]),
        ("spr_biosensor_chip", "Surface plasmon resonance sensor chip", la, "lab_graphite", "biosensor", {"kind": "spr_chip"}, ["SPR", "binding", "kinetics"]),
        ("bli_interferometry_tip", "Biolayer interferometry optical sensor", la, "slate_blue", "biosensor", {"kind": "spr_chip", "accent": "top_left_ring"}, ["BLI", "interferometry", "affinity"]),
        ("voltage_gevi_sensor", "Genetically encoded voltage indicator", la, "terracotta", "biosensor", {"kind": "spr_chip", "accent": "corner_tag_tri"}, ["GEVI", "voltage", "biosensor"]),
        ("dose_response_ec50", "Agonist dose-response sigmoid EC50", sa, "slate_blue", "kinetics_plot", {"curve": "sigmoid"}, ["EC50", "dose-response", "sigmoid"]),
        ("inhibition_curve_ic50", "Antagonist inhibition sigmoid IC50", sa, "terracotta", "kinetics_plot", {"curve": "ic50"}, ["IC50", "inhibition", "dose-response"]),
        ("hill_cooperativity_fam", "Hill cooperativity curve family", sa, "dusty_plum", "kinetics_plot", {"curve": "hill_family"}, ["Hill", "cooperativity", "ultrasensitivity"]),
        ("michaelis_menten_curve", "Michaelis-Menten saturation hyperbola", sa, "sage_teal", "kinetics_plot", {"curve": "mm"}, ["Michaelis-Menten", "Km", "Vmax"]),
        ("mm_inhibited_shift", "Inhibited Michaelis-Menten kinetics", sa, "terracotta", "kinetics_plot", {"curve": "mm_inhibited"}, ["Michaelis-Menten", "inhibition", "kinetics"]),
        ("lineweaver_burk_plot", "Lineweaver-Burk double-reciprocal plot", sa, "lab_graphite", "kinetics_plot", {"curve": "lineweaver"}, ["Lineweaver-Burk", "reciprocal", "kinetics"]),
        ("assoc_dissoc_sensorgram", "Association and dissociation sensorgram", sa, "slate_blue", "kinetics_plot", {"curve": "assoc_dissoc"}, ["kon", "koff", "sensorgram"]),
        ("bell_shaped_hormesis", "Bell-shaped biphasic hook response", sa, "muted_ochre", "kinetics_plot", {"curve": "bell_hook"}, ["biphasic", "hook-effect", "PROTAC"]),
        ("pitchfork_bifurcation", "Bistable pitchfork bifurcation diagram", sa, "dusty_plum", "kinetics_plot", {"curve": "bifurcation"}, ["bifurcation", "bistability", "dynamics"]),
        ("schild_regression_shift", "Schild competitive antagonist EC50 shift", sa, "sage_teal", "kinetics_plot", {"curve": "schild_shift"}, ["Schild", "antagonist", "pharmacology"]),
        ("partial_agonist_curve", "Partial vs full agonist efficacy curve", sa, "muted_ochre", "kinetics_plot", {"curve": "mm_inhibited", "accent": "top_left_hex"}, ["partial-agonist", "efficacy", "pharmacology"]),
        ("inverse_agonist_curve", "Inverse agonist basal-activity suppression", sa, "dusty_plum", "kinetics_plot", {"curve": "ic50", "accent": "corner_tag_ring"}, ["inverse-agonist", "constitutive", "GPCR"]),
        ("scatchard_binding_plot", "Scatchard receptor-ligand binding plot", sa, "lab_graphite", "kinetics_plot", {"curve": "lineweaver", "accent": "corner_tag_diamond"}, ["Scatchard", "Kd", "Bmax"]),
        ("progress_curve_burst", "Pre-steady-state enzyme burst kinetics", sa, "sage_teal", "kinetics_plot", {"curve": "mm", "accent": "top_left_tri"}, ["burst-kinetics", "enzyme", "pre-steady-state"]),
        ("hysteresis_memory_loop", "Hysteretic bistable memory response", sa, "terracotta", "kinetics_plot", {"curve": "bifurcation", "accent": "top_left_ring"}, ["hysteresis", "memory", "bistability"]),
        ("allosteric_pam_mod", "Positive allosteric modulator (PAM)", pm, "sage_teal", "allosteric_enzyme", {"kind": "allosteric_pam"}, ["PAM", "allosteric", "modulation"]),
        ("allosteric_nam_mod", "Negative allosteric modulator (NAM)", pm, "terracotta", "allosteric_enzyme", {"kind": "allosteric_nam"}, ["NAM", "allosteric", "inhibition"]),
        ("mwc_t_state_oligomer", "MWC concerted T-state tense oligomer", pm, "lab_graphite", "allosteric_enzyme", {"kind": "cooperativity_ring", "r_count": 0}, ["MWC", "T-state", "cooperativity"]),
        ("knf_sequential_mixed", "KNF sequential mixed R/T oligomer", pm, "slate_blue", "allosteric_enzyme", {"kind": "cooperativity_ring", "r_count": 2}, ["KNF", "sequential", "cooperativity"]),
        ("mwc_r_state_relaxed", "MWC concerted R-state relaxed oligomer", pm, "sage_teal", "allosteric_enzyme", {"kind": "cooperativity_ring", "r_count": 4}, ["MWC", "R-state", "cooperativity"]),
        ("competitive_orthosteric", "Competitive orthosteric active-site block", pm, "terracotta", "allosteric_enzyme", {"kind": "competitive_block"}, ["competitive", "orthosteric", "inhibitor"]),
        ("covalent_irreversible", "Covalent irreversible warhead adduct", pm, "dusty_plum", "allosteric_enzyme", {"kind": "competitive_block", "accent": "corner_tag_tri"}, ["covalent", "irreversible", "inhibitor"]),
        ("uncompetitive_es_lock", "Uncompetitive enzyme-substrate lock", pm, "muted_ochre", "allosteric_enzyme", {"kind": "ternary_complex"}, ["uncompetitive", "ternary", "kinetics"]),
        ("molecular_glue_ternary", "Molecular glue ternary cooperativity", pm, "sage_teal", "allosteric_enzyme", {"kind": "ternary_complex", "accent": "corner_tag_hex"}, ["molecular-glue", "ternary", "cooperativity"]),
        ("protac_ternary_bridge", "Heterobifunctional degrader ternary bridge", pm, "slate_blue", "allosteric_enzyme", {"kind": "ternary_complex", "accent": "top_bar"}, ["degrader", "ternary", "proximity"]),
        ("induced_fit_conform", "Induced-fit conformational selection", pm, "muted_ochre", "allosteric_enzyme", {"kind": "allosteric_pam", "accent": "top_left_ring"}, ["induced-fit", "conformation", "binding"]),
        ("substrate_inhibition_hk", "Excess-substrate enzyme inhibition", sa, "terracotta", "kinetics_plot", {"curve": "bell_hook", "accent": "corner_tag_hex"}, ["substrate-inhibition", "kinetics", "enzyme"]),
        ("residence_time_koff", "Slow off-rate drug residence kinetics", sa, "dusty_plum", "kinetics_plot", {"curve": "assoc_dissoc", "accent": "bottom_bar"}, ["residence-time", "koff", "pharmacology"]),
        ("synergy_bliss_shift", "Drug-pair synergistic potency shift", sa, "sage_teal", "kinetics_plot", {"curve": "schild_shift", "accent": "top_left_tri"}, ["synergy", "combination", "EC50"]),
        ("zero_order_ultrasens", "Goldbeter-Koshland ultrasensitive switch", sa, "slate_blue", "kinetics_plot", {"curve": "hill_family", "accent": "bottom_bar"}, ["ultrasensitivity", "zero-order", "switch"]),
    ]
    return ("eb46_biosensors_kinetics", "Biosensors, Switches & Quantitative Kinetics", specs)


ALL_BATCHES = [
    _batch_37,
    _batch_38,
    _batch_39,
    _batch_40,
    _batch_41,
    _batch_42,
    _batch_43,
    _batch_44,
    _batch_45,
    _batch_46,
]


def _verify_svg_strict(iid: str, svg_text: str) -> None:
    if "transform=" in svg_text:
        raise AssertionError(f"{iid}: forbidden transform attribute detected")
    root = ET.fromstring(svg_text)
    prims = [
        e for e in root.iter()
        if e.tag.split("}")[-1].lower() in {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
    ]
    if not (8 <= len(prims) <= 52):
        raise AssertionError(f"{iid}: primitive count {len(prims)} outside [8, 52]")
    roles = {e.attrib.get("data-stroke-role") for e in prims if e.attrib.get("data-stroke-role")}
    if "contour" not in roles or "detail" not in roles:
        raise AssertionError(f"{iid}: missing contour or detail stroke role ({roles})")


def build_all() -> Dict[str, Any]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}

    for batch_fn in ALL_BATCHES:
        batch_id, batch_title, specs = batch_fn()
        icons_json: List[Dict[str, Any]] = []
        for slug, title, category, palette, arch_name, params, tags in specs:
            iid = f"fs_ed_sig_{slug}"
            pal = PALETTES[palette]
            renderer = ARCHETYPES[arch_name]
            els = renderer(pal, params)
            els += _structural_accent(pal, params.get("accent"))

            svg_text = svg_doc(f"{title} ({iid})", els)
            _verify_svg_strict(iid, svg_text)
            svg_map[iid] = svg_text

            icons_json.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": palette,
                    "colors": palette_colors(palette),
                    "tags": tags,
                    "brief": f"Editorial flat schematic of {title.lower()} using {arch_name.replace('_', ' ')} geometry.",
                }
            )
        batches_data.append(
            {
                "batch_id": batch_id,
                "title": batch_title,
                "icons": icons_json,
            }
        )

    return write_shard(
        shard_index=3,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_sig_",
        expected_start_batch=37,
        expected_batch_count=10,
        expected_per_batch=50,
    )


if __name__ == "__main__":
    summary = build_all()
    print(summary)
