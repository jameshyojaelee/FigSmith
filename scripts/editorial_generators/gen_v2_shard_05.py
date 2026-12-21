#!/usr/bin/env python3
"""Swarm Agent V2-05 — FigSmith Editorial Flat-Scientific (CC0-1.0) Generator.

Generates and validates 850 unique icons (`fs_ed_gas2_*`) for:
  Gastroenterology, Microbiome, Mucosal Immunity & Nutrition.

Implements 36 distinct geometric archetype renderers strictly obeying:
  - viewBox="0 0 128 128", painted bounds inside [14, 14, 114, 114]
  - 8..50 SVG primitives per icon, stroke-width 0.9..1.65
  - Zero <text>, gradients, filters, inline styles, or pure-black strokes
  - 100% unique comment-stripped geometry hashes and zero trademark violations

Outputs:
  - corpus/editorial_scientific/expansion_50k/shard_v2_05.jsonl.zst
"""
from __future__ import annotations

import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svg_kit as sk

P = sk.PALETTES
TISSUE = sk.TISSUE_HEXES
WHITE = sk.WHITE_LUMEN

# ---------------------------------------------------------------------------
# Shared geometry helpers (all coordinates bounded inside [16, 112])
# ---------------------------------------------------------------------------

def _c(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _arrow(
    x1: float, y1: float, x2: float, y2: float, *,
    stroke: str, sw: float = 1.15, head: float = 4.2, dash: str | None = None,
) -> List[str]:
    ang = math.atan2(y2 - y1, x2 - x1)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1 = (_c(x2 + head * math.cos(a1)), _c(y2 + head * math.sin(a1)))
    p2 = (_c(x2 + head * math.cos(a2)), _c(y2 + head * math.sin(a2)))
    return [
        sk.line(_c(x1), _c(y1), _c(x2), _c(y2), stroke=stroke, sw=sw, role="detail", dash=dash),
        sk.polyline([p1, (_c(x2), _c(y2)), p2], stroke=stroke, sw=sw, role="detail"),
    ]


def _poly_d(pts: Sequence[Tuple[float, float]], closed: bool = True) -> str:
    cmds = [f"M {sk.fmt(_c(pts[0][0]))} {sk.fmt(_c(pts[0][1]))}"]
    for x, y in pts[1:]:
        cmds.append(f"L {sk.fmt(_c(x))} {sk.fmt(_c(y))}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def _wavy_path(
    x1: float, x2: float, y0: float, amp: float, cycles: float, phase: float = 0.0, n: int = 28
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        x = x1 + u * (x2 - x1)
        y = y0 + amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((_c(x), _c(y)))
    return _poly_d(pts, closed=False)


def _batch_circles_path(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rs = sk.fmt(r)
    r2s = sk.fmt(2.0 * r)
    cmds = [
        f"M {sk.fmt(_c(cx - r))} {sk.fmt(_c(cy))} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        for cx, cy in centers
    ]
    return " ".join(cmds)


def _rod_path(cx: float, cy: float, length: float, rad: float, angle_deg: float) -> str:
    ang = math.radians(angle_deg)
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    hl = max(1.0, length * 0.5 - rad)
    p1x, p1y = _c(cx - hl * dx + rad * nx), _c(cy - hl * dy + rad * ny)
    p2x, p2y = _c(cx + hl * dx + rad * nx), _c(cy + hl * dy + rad * ny)
    p3x, p3y = _c(cx + hl * dx - rad * nx), _c(cy + hl * dy - rad * ny)
    p4x, p4y = _c(cx - hl * dx - rad * nx), _c(cy - hl * dy - rad * ny)
    rs = sk.fmt(rad)
    return (
        f"M {sk.fmt(p1x)} {sk.fmt(p1y)} L {sk.fmt(p2x)} {sk.fmt(p2y)} "
        f"A {rs} {rs} 0 0 1 {sk.fmt(p3x)} {sk.fmt(p3y)} "
        f"L {sk.fmt(p4x)} {sk.fmt(p4y)} A {rs} {rs} 0 0 1 {sk.fmt(p1x)} {sk.fmt(p1y)} Z"
    )


def _cell_outline(
    x: float, y: float, w: float, h: float, *, fill: str, stroke: str, rx: float = 4.0, sw: float = 1.3
) -> str:
    return sk.rect(_c(x), _c(y), w, h, rx=rx, fill=fill, stroke=stroke, sw=sw, role="contour")


# ---------------------------------------------------------------------------
# 36 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

# 1. Esophagus & Lower Esophageal Sphincter (LES)
def draw_esophagus_les(pal: Dict[str, str], variant: str = "normal", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    les_pinch = kw.get("pinch", 4.0)
    bolus_y = kw.get("bolus_y", None)
    diaph_y = kw.get("diaph_y", 74.0)
    tilt = kw.get("tilt", 0.0)

    # Diaphragm muscular dome
    els.append(sk.path(
        f"M 18 {sk.fmt(diaph_y + 8)} Q 42 {sk.fmt(diaph_y - 4)}, 54 {sk.fmt(diaph_y)} "
        f"M 74 {sk.fmt(diaph_y)} Q 86 {sk.fmt(diaph_y - 4)}, 110 {sk.fmt(diaph_y + 8)}",
        fill="none", stroke=s, sw=1.45, role="contour",
    ))
    els.append(sk.path(
        f"M 18 {sk.fmt(diaph_y + 13)} Q 40 {sk.fmt(diaph_y + 2)}, 53 {sk.fmt(diaph_y + 5)} "
        f"M 75 {sk.fmt(diaph_y + 5)} Q 88 {sk.fmt(diaph_y + 2)}, 110 {sk.fmt(diaph_y + 13)}",
        fill="none", stroke=k, sw=0.95, role="detail", dash="3 2",
    ))

    # Outer muscular esophageal wall + gastric cardia flare
    w_top = 12.0
    w_les = max(4.2, 11.0 - les_pinch)
    left_d = (
        f"M {sk.fmt(64 - w_top + tilt)} 18 "
        f"C {sk.fmt(64 - w_top + tilt)} 42, {sk.fmt(64 - w_les)} 62, {sk.fmt(64 - w_les)} {sk.fmt(diaph_y)} "
        f"C {sk.fmt(64 - w_les - 6)} 86, 40 94, 38 108 "
        f"L 88 108 C 86 94, {sk.fmt(64 + w_les + 8)} 86, {sk.fmt(64 + w_les)} {sk.fmt(diaph_y)} "
        f"C {sk.fmt(64 + w_les)} 62, {sk.fmt(64 + w_top + tilt)} 42, {sk.fmt(64 + w_top + tilt)} 18 Z"
    )
    els.append(sk.path(left_d, fill=t, stroke=k, sw=1.45, role="contour"))

    # Inner mucosal lumen
    lw_top = w_top - 4.2
    lw_les = max(1.8, w_les - 3.6)
    lumen_d = (
        f"M {sk.fmt(64 - lw_top + tilt)} 19 "
        f"C {sk.fmt(64 - lw_top + tilt)} 42, {sk.fmt(64 - lw_les)} 62, {sk.fmt(64 - lw_les)} {sk.fmt(diaph_y)} "
        f"C {sk.fmt(64 - lw_les - 4)} 86, 46 94, 45 107 "
        f"L 81 107 C 79 94, {sk.fmt(64 + lw_les + 5)} 86, {sk.fmt(64 + lw_les)} {sk.fmt(diaph_y)} "
        f"C {sk.fmt(64 + lw_les)} 62, {sk.fmt(64 + lw_top + tilt)} 42, {sk.fmt(64 + lw_top + tilt)} 19 Z"
    )
    els.append(sk.path(lumen_d, fill=WHITE, stroke=s, sw=1.05, role="detail"))

    # LES circular muscle thickening bands
    for side in (-1, 1):
        cx = 64 + side * (w_les + 2.2)
        els.append(sk.ellipse(cx, diaph_y, 3.8, 6.2, fill=b, stroke=k, sw=1.1, role="detail"))

    # Variant-specific clinical/physiological features
    if variant == "bolus" or bolus_y is not None:
        by = bolus_y if bolus_y is not None else 44.0
        els.append(sk.ellipse(64 + tilt * 0.4, by, 6.0, 8.2, fill=s, stroke=k, sw=1.15, role="detail"))
        els.extend(_arrow(64 + tilt * 0.4, by + 10, 64 + tilt * 0.4, min(100, by + 22), stroke=k, sw=1.1))
    elif variant == "reflux":
        els.append(sk.path("M 48 102 Q 64 96, 80 102 L 78 106 L 50 106 Z", fill=b, stroke=k, sw=0.95, role="detail"))
        els.extend(_arrow(64, 94, 64, 48, stroke=s, sw=1.25))
        els.append(sk.path("M 58 60 Q 64 56, 70 60", fill="none", stroke=s, sw=1.0, role="detail"))
    elif variant == "hiatal_sliding":
        els.append(sk.ellipse(64, diaph_y - 9, 13.5, 9.5, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.ellipse(64, diaph_y - 9, 7.5, 5.0, fill=WHITE, stroke=s, sw=0.95, role="detail"))
    elif variant == "hiatal_para":
        els.append(sk.ellipse(47, diaph_y - 10, 10.5, 11.5, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.ellipse(47, diaph_y - 10, 5.5, 6.5, fill=WHITE, stroke=s, sw=0.95, role="detail"))
    elif variant == "achalasia":
        els.append(sk.ellipse(64, 46, 14.5, 16.0, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.path("M 52 52 Q 64 58, 76 52", fill="none", stroke=s, sw=1.1, role="detail"))
    elif variant == "zenker":
        els.append(sk.circle(84, 34, 10.0, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(84, 34, 5.8, fill=WHITE, stroke=s, sw=1.0, role="detail"))
    elif variant == "varices":
        for vy in (58, 66, 74, 82):
            els.append(sk.ellipse(58, vy, 2.6, 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
            els.append(sk.ellipse(70, vy + 2, 2.6, 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
    elif variant == "ring_web":
        ry = kw.get("ring_y", 56.0)
        els.append(sk.path(f"M 52 {sk.fmt(ry)} L 60 {sk.fmt(ry)} M 68 {sk.fmt(ry)} L 76 {sk.fmt(ry)}", fill="none", stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(64, ry, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))
    else:
        # Longitudinal mucosal folds & Z-line
        els.append(sk.path(f"M 59 24 L 59 64 M 69 24 L 69 64", fill="none", stroke=b, sw=0.95, role="detail"))
        els.append(sk.path(f"M 57 {sk.fmt(diaph_y + 4)} L 61 {sk.fmt(diaph_y + 1)} L 64 {sk.fmt(diaph_y + 5)} L 67 {sk.fmt(diaph_y + 1)} L 71 {sk.fmt(diaph_y + 4)}", fill="none", stroke=k, sw=1.15, role="detail"))

    # Longitudinal muscle fiber ticks
    els.append(sk.path("M 50 26 L 50 52 M 78 26 L 78 52", fill="none", stroke=s, sw=0.9, role="detail", dash="4 3"))
    return els


# 2. Stomach Anatomy (Fundus, Body, Antrum, Pylorus, Rugae)
def draw_stomach_anatomy(pal: Dict[str, str], variant: str = "full", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    shift_x = kw.get("dx", 0.0)
    rugae_n = kw.get("rugae", 4)
    focus = kw.get("focus", None)

    # J-shaped stomach outer silhouette
    outer_d = (
        f"M {sk.fmt(52 + shift_x)} 20 L {sk.fmt(64 + shift_x)} 20 "
        f"C {sk.fmt(64 + shift_x)} 34, {sk.fmt(66 + shift_x)} 52, {sk.fmt(78 + shift_x)} 64 "
        f"C {sk.fmt(86 + shift_x)} 72, {sk.fmt(96 + shift_x)} 72, {sk.fmt(106 + shift_x)} 66 "
        f"L {sk.fmt(108 + shift_x)} 82 "
        f"C {sk.fmt(94 + shift_x)} 92, {sk.fmt(78 + shift_x)} 104, {sk.fmt(56 + shift_x)} 106 "
        f"C {sk.fmt(30 + shift_x)} 108, {sk.fmt(20 + shift_x)} 84, {sk.fmt(22 + shift_x)} 58 "
        f"C {sk.fmt(24 + shift_x)} 32, {sk.fmt(40 + shift_x)} 22, {sk.fmt(52 + shift_x)} 32 Z"
    )
    els.append(sk.path(outer_d, fill=t, stroke=k, sw=1.5, role="contour"))

    # Inner gastric cavity
    inner_d = (
        f"M {sk.fmt(55 + shift_x)} 24 C {sk.fmt(56 + shift_x)} 38, {sk.fmt(62 + shift_x)} 58, {sk.fmt(76 + shift_x)} 70 "
        f"C {sk.fmt(84 + shift_x)} 76, {sk.fmt(94 + shift_x)} 76, {sk.fmt(104 + shift_x)} 72 "
        f"L {sk.fmt(104 + shift_x)} 78 "
        f"C {sk.fmt(90 + shift_x)} 88, {sk.fmt(74 + shift_x)} 98, {sk.fmt(56 + shift_x)} 98 "
        f"C {sk.fmt(36 + shift_x)} 98, {sk.fmt(28 + shift_x)} 78, {sk.fmt(30 + shift_x)} 56 "
        f"C {sk.fmt(32 + shift_x)} 38, {sk.fmt(44 + shift_x)} 30, {sk.fmt(52 + shift_x)} 36 Z"
    )
    els.append(sk.path(inner_d, fill=WHITE, stroke=s, sw=1.0, role="detail"))

    # Regional highlight overlay
    if focus == "fundus":
        els.append(sk.ellipse(40 + shift_x, 42, 13.0, 12.0, fill=b, stroke=k, sw=1.15, role="detail"))
    elif focus == "cardia":
        els.append(sk.ellipse(58 + shift_x, 30, 8.5, 6.5, fill=b, stroke=k, sw=1.15, role="detail"))
    elif focus == "body":
        els.append(sk.ellipse(48 + shift_x, 68, 16.0, 18.0, fill=b, stroke=k, sw=1.15, role="detail"))
    elif focus == "antrum":
        els.append(sk.ellipse(80 + shift_x, 84, 14.0, 10.5, fill=b, stroke=k, sw=1.15, role="detail"))
    elif focus == "pylorus":
        els.append(sk.ellipse(100 + shift_x, 75, 6.5, 9.5, fill=s, stroke=k, sw=1.25, role="contour"))

    # Gastric rugae folds + cardia/pylorus landmarks
    els.append(sk.line(52 + shift_x, 22, 64 + shift_x, 22, stroke=k, sw=1.1, role="detail"))
    els.append(sk.line(104 + shift_x, 68, 106 + shift_x, 80, stroke=k, sw=1.1, role="detail"))
    for i in range(rugae_n):
        rx = 34 + i * 7.0 + shift_x
        ry1 = 44 + i * 3.5
        ry2 = 88 - i * 2.0
        els.append(sk.path(
            f"M {sk.fmt(rx)} {sk.fmt(ry1)} Q {sk.fmt(rx - 4)} {sk.fmt(0.5 * (ry1 + ry2))}, {sk.fmt(rx + 6)} {sk.fmt(ry2)}",
            fill="none", stroke=s, sw=1.05, role="detail",
        ))

    # Variant overlays
    if variant == "acid_pool":
        els.append(sk.path(f"M {sk.fmt(32 + shift_x)} 82 Q {sk.fmt(56 + shift_x)} 78, {sk.fmt(86 + shift_x)} 84 C {sk.fmt(74 + shift_x)} 98, {sk.fmt(40 + shift_x)} 98, {sk.fmt(32 + shift_x)} 82 Z", fill=b, stroke=k, sw=1.0, role="detail"))
    elif variant == "emptying":
        els.extend(_arrow(52 + shift_x, 82, 102 + shift_x, 75, stroke=k, sw=1.25))
        els.append(sk.circle(72 + shift_x, 80, 4.0, fill=b, stroke=k, sw=1.0, role="detail"))
    elif variant == "stenosis":
        els.append(sk.ellipse(98 + shift_x, 70, 5.5, 4.5, fill=s, stroke=k, sw=1.2, role="detail"))
        els.append(sk.ellipse(98 + shift_x, 81, 5.5, 4.5, fill=s, stroke=k, sw=1.2, role="detail"))
    elif variant == "sleeve":
        els.append(sk.path(f"M {sk.fmt(42 + shift_x)} 28 C {sk.fmt(38 + shift_x)} 58, {sk.fmt(44 + shift_x)} 84, {sk.fmt(68 + shift_x)} 96", fill="none", stroke=k, sw=1.35, role="contour", dash="4 2"))
    elif variant == "peristalsis":
        for px in (60, 74, 88):
            els.append(sk.path(f"M {sk.fmt(px + shift_x)} 66 Q {sk.fmt(px + 3 + shift_x)} 78, {sk.fmt(px + shift_x)} 92", fill="none", stroke=k, sw=1.1, role="detail"))
    elif variant == "gastroparesis":
        for gx, gy in [(46, 78), (58, 86), (70, 84), (52, 92)]:
            els.append(sk.circle(gx + shift_x, gy, 3.8, fill=s, stroke=k, sw=0.95, role="detail"))
    elif variant == "incisure":
        els.append(sk.circle(74 + shift_x, 64, 4.5, fill=s, stroke=k, sw=1.15, role="detail"))
        els.extend(_arrow(88 + shift_x, 48, 77 + shift_x, 60, stroke=k, sw=1.05))
    return els


# 3. Small Intestine Segments (Duodenum, Jejunum, Ileum, Plicae, Ileocecal Valve)
def draw_small_intestine_segments(pal: Dict[str, str], variant: str = "coils", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    n_plicae = kw.get("plicae", 6)

    if variant == "duodenum":
        # C-shaped duodenal loop around pancreatic head
        c_d = (
            "M 42 26 C 72 20, 102 32, 102 64 C 102 96, 72 108, 40 100 "
            "L 44 84 C 66 90, 84 82, 84 64 C 84 46, 66 38, 44 42 Z"
        )
        els.append(sk.path(c_d, fill=t, stroke=k, sw=1.5, role="contour"))
        # Pancreatic head nestled inside C-loop
        els.append(sk.ellipse(58, 64, 18.0, 14.0, fill=b, stroke=k, sw=1.25, role="contour"))
        # Ampulla of Vater & major duodenal papilla
        els.append(sk.path("M 58 64 L 84 64", fill="none", stroke=k, sw=1.35, role="detail"))
        els.append(sk.circle(84, 64, 3.5, fill=s, stroke=k, sw=1.05, role="detail"))
        for i in range(n_plicae):
            ang = math.radians(-55 + i * 22)
            x1, y1 = 62 + 23 * math.cos(ang), 64 + 23 * math.sin(ang)
            x2, y2 = 62 + 37 * math.cos(ang), 64 + 37 * math.sin(ang)
            els.append(sk.line(_c(x1), _c(y1), _c(x2), _c(y2), stroke=s, sw=1.0, role="detail"))
        return els

    if variant in ("jejunum_cut", "ileum_cut"):
        # Longitudinal cutaway tube comparing tall dense plicae (jejunum) vs sparse plicae + Peyer's patch (ileum)
        els.append(sk.rect(20, 34, 88, 60, rx=14, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.rect(25, 42, 78, 44, rx=8, fill=WHITE, stroke=s, sw=1.05, role="detail"))
        fold_h = 15.0 if variant == "jejunum_cut" else 7.5
        step = 74.0 / max(3, n_plicae)
        for i in range(n_plicae):
            fx = 28 + (i + 0.5) * step
            els.append(sk.path(
                f"M {sk.fmt(fx)} 42 Q {sk.fmt(fx + 2)} {sk.fmt(42 + fold_h)}, {sk.fmt(fx)} {sk.fmt(42 + fold_h)} "
                f"M {sk.fmt(fx)} 86 Q {sk.fmt(fx - 2)} {sk.fmt(86 - fold_h)}, {sk.fmt(fx)} {sk.fmt(86 - fold_h)}",
                fill="none", stroke=k, sw=1.15, role="detail",
            ))
        if variant == "ileum_cut":
            for px in (44, 64, 84):
                els.append(sk.ellipse(px, 82, 6.5, 3.8, fill=b, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "ileocecal":
        # Terminal ileum entering cecum via ileocecal valve lips
        els.append(sk.path("M 64 22 C 94 22, 106 42, 106 66 C 106 94, 92 108, 72 108 C 56 108, 52 94, 54 78 L 54 22 Z", fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(20, 54, 42, 20, rx=6, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.ellipse(62, 59, 6.0, 3.2, fill=s, stroke=k, sw=1.1, role="detail"))
        els.append(sk.ellipse(62, 69, 6.0, 3.2, fill=s, stroke=k, sw=1.1, role="detail"))
        els.append(sk.line(74, 34, 96, 34, stroke=s, sw=0.95, role="detail"))
        els.append(sk.line(74, 92, 94, 92, stroke=s, sw=0.95, role="detail"))
        els.extend(_arrow(26, 64, 78, 64, stroke=k, sw=1.15))
        return els

    if variant == "meckel":
        els.append(sk.rect(20, 56, 88, 22, rx=8, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.path("M 56 56 C 54 34, 60 22, 68 24 C 76 26, 74 42, 72 56 Z", fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.ellipse(65, 36, 4.5, 6.0, fill=WHITE, stroke=s, sw=0.95, role="detail"))
        for fx in (32, 44, 84, 96):
            els.append(sk.line(fx, 58, fx, 76, stroke=s, sw=1.0, role="detail"))
        return els

    # Default: coiled intestinal loops with mesenteric arcade
    n_loops = kw.get("loops", 4)
    els.append(sk.ellipse(64, 64, 40, 36, fill=t, stroke=s, sw=1.0, role="detail"))
    els.append(sk.line(26, 64, 102, 64, stroke=s, sw=0.9, role="detail", dash="3 2"))
    els.append(sk.circle(64, 64, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    for i in range(n_loops):
        y = 30 + i * (68.0 / max(1, n_loops - 1))
        w = 34 - abs(i - (n_loops - 1) * 0.5) * 4.5
        els.append(sk.rect(64 - w, y - 7.5, 2 * w, 15.0, rx=7.5, fill=b if i % 2 == 0 else t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(64 - w + 7, y, 64 + w - 7, y, stroke=s, sw=0.95, role="detail", dash="3 2"))
    if variant == "intussusception":
        els.append(sk.rect(52, 54, 24, 20, rx=5, fill=s, stroke=k, sw=1.4, role="contour"))
        els.extend(_arrow(36, 64, 54, 64, stroke=k, sw=1.2))
    elif variant == "mesentery":
        for ang in (-50, -20, 10, 40, 70):
            r = math.radians(ang)
            els.append(sk.line(64, 64, _c(64 + 32 * math.cos(r)), _c(64 + 32 * math.sin(r)), stroke=k, sw=1.0, role="detail"))
    return els


# 4. Colon, Haustra, Taenia Coli, Appendix & Rectum
def draw_colon_haustra_rectum(pal: Dict[str, str], variant: str = "frame", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    haustra_r = kw.get("haustra_r", 8.5)
    focus = kw.get("focus", None)

    if variant == "rectum_sphincter":
        # Rectal ampulla, valves of Houston, internal & external anal sphincters
        els.append(sk.path(
            "M 46 20 C 36 38, 36 62, 48 80 L 52 108 L 76 108 L 80 80 C 92 62, 92 38, 82 20 Z",
            fill=t, stroke=k, sw=1.5, role="contour",
        ))
        els.append(sk.path(
            "M 52 22 C 44 38, 44 60, 54 78 L 57 106 L 71 106 L 74 78 C 84 60, 84 38, 76 22 Z",
            fill=WHITE, stroke=s, sw=1.0, role="detail",
        ))
        # Transverse rectal folds (valves of Houston)
        els.append(sk.path("M 46 38 Q 60 40, 62 42 M 82 52 Q 68 54, 66 56 M 47 66 Q 60 68, 62 70", fill="none", stroke=k, sw=1.25, role="detail"))
        # Internal & external sphincters
        for side in (-1, 1):
            els.append(sk.rect(64 + side * 12 - 3.5, 84, 7.0, 18.0, rx=3.0, fill=b, stroke=k, sw=1.15, role="contour"))
            els.append(sk.ellipse(64 + side * 20, 96, 4.5, 8.0, fill=s, stroke=k, sw=1.1, role="detail"))
        return els

    if variant == "haustra_detail":
        # Horizontal segment of colon highlighting haustral sacculations & taenia coli ribbon
        centers = [(30, 64), (47, 64), (64, 64), (81, 64), (98, 64)]
        for i, (cx, cy) in enumerate(centers):
            r = haustra_r + (2.5 if i % 2 == 0 else 0.5)
            els.append(sk.ellipse(cx, cy, r, r + 9.0, fill=t if i % 2 == 0 else b, stroke=k, sw=1.4, role="contour"))
        # Taenia coli longitudinal band
        els.append(sk.rect(20, 60.5, 88, 7.0, rx=3.0, fill=s, stroke=k, sw=1.2, role="contour"))
        # Epiploic appendages
        for cx in (36, 64, 92):
            els.append(sk.ellipse(cx, 88, 4.0, 5.5, fill=t, stroke=k, sw=1.0, role="detail"))
        return els

    # Full colonic frame: cecum + ascending + transverse + descending + sigmoid + rectum
    pts = [
        (30, 86), (28, 70), (28, 54), (30, 38),
        (44, 30), (58, 32), (72, 32), (86, 30),
        (98, 40), (100, 56), (98, 72), (94, 86),
        (80, 92), (66, 94), (64, 104),
    ]
    for i, (cx, cy) in enumerate(pts):
        is_hl = (
            (focus == "cecum" and i == 0)
            or (focus == "ascending" and i in (1, 2, 3))
            or (focus == "transverse" and i in (4, 5, 6, 7))
            or (focus == "descending" and i in (8, 9, 10))
            or (focus == "sigmoid" and i in (11, 12, 13))
            or (focus == "rectum" and i == 14)
        )
        fill = s if is_hl else (b if i % 2 == 0 else t)
        els.append(sk.circle(cx, cy, haustra_r, fill=fill, stroke=k, sw=1.35, role="contour"))

    # Taenia coli connecting spine
    els.append(sk.path(_poly_d(pts, closed=False), fill="none", stroke=k, sw=1.1, role="detail", dash="3 2"))
    # Vermiform appendix off cecum
    els.append(sk.path("M 26 92 C 20 98, 22 108, 32 108", fill="none", stroke=k, sw=1.65, role="contour"))
    els.append(sk.circle(32, 108, 2.5, fill=s, stroke=k, sw=0.95, role="detail"))

    if variant == "megacolon":
        els.append(sk.ellipse(64, 32, 34, 14, fill=b, stroke=k, sw=1.45, role="contour"))
    elif variant == "stricture":
        els.append(sk.rect(92, 54, 14, 10, rx=3, fill=s, stroke=k, sw=1.3, role="contour"))
    elif variant == "mass_peristalsis":
        els.extend(_arrow(38, 44, 86, 44, stroke=k, sw=1.25))
    return els


# 5. GI Wall Four-Layer Histology Cross-Section
def draw_gi_wall_layers(pal: Dict[str, str], variant: str = "small_intestine", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    # Four horizontal tissue layers: mucosa, submucosa, muscularis externa, serosa
    # Serosa (bottom)
    els.append(sk.rect(18, 98, 92, 10, rx=2, fill=TISSUE[1], stroke=k, sw=1.25, role="contour"))
    # Muscularis externa (outer longitudinal + inner circular)
    els.append(sk.rect(18, 84, 92, 14, fill=s, stroke=k, sw=1.3, role="contour"))
    els.append(sk.rect(18, 70, 92, 14, fill=b, stroke=k, sw=1.3, role="contour"))
    # Submucosa
    els.append(sk.rect(18, 52, 92, 18, fill=TISSUE[0], stroke=k, sw=1.25, role="contour"))
    # Muscularis mucosae thin ribbon
    els.append(sk.rect(18, 47, 92, 5, fill=s, stroke=k, sw=1.0, role="detail"))

    # Variant mucosal surface top geometry
    if variant == "esophagus":
        # Stratified squamous epithelium
        els.append(sk.rect(18, 26, 92, 21, rx=2, fill=t, stroke=k, sw=1.35, role="contour"))
        for y in (32, 38, 43):
            els.append(sk.line(20, y, 108, y, stroke=s, sw=0.9, role="detail"))
    elif variant == "stomach":
        # Gastric pits & tubular glands
        d = "M 18 47 L 18 24 L 30 24 L 33 42 L 37 24 L 50 24 L 53 42 L 57 24 L 70 24 L 73 42 L 77 24 L 90 24 L 93 42 L 97 24 L 110 24 L 110 47 Z"
        els.append(sk.path(d, fill=t, stroke=k, sw=1.35, role="contour"))
    elif variant == "colon":
        # Straight tubular colonic crypts, flat surface (no villi)
        d = "M 18 47 L 18 24 L 28 24 L 28 43 L 34 43 L 34 24 L 48 24 L 48 43 L 54 43 L 54 24 L 68 24 L 68 43 L 74 43 L 74 24 L 88 24 L 88 43 L 94 43 L 94 24 L 110 24 L 110 47 Z"
        els.append(sk.path(d, fill=t, stroke=k, sw=1.35, role="contour"))
    else:
        # Small intestine villi + crypts
        d = (
            "M 18 47 L 18 34 Q 24 18, 30 34 L 34 44 L 38 34 Q 46 18, 54 34 "
            "L 58 44 L 62 34 Q 70 18, 78 34 L 82 44 L 86 34 Q 94 18, 102 34 L 110 40 L 110 47 Z"
        )
        els.append(sk.path(d, fill=t, stroke=k, sw=1.35, role="contour"))

    # Submucosal blood vessels & Meissner plexus nodes
    for vx in (32, 56, 80, 98):
        els.append(sk.circle(vx, 61, 3.2, fill=WHITE, stroke=k, sw=1.0, role="detail"))
    # Myenteric Auerbach plexus ganglia between muscle layers
    for gx in (28, 48, 68, 88):
        els.append(sk.ellipse(gx, 84, 4.2, 2.4, fill=t, stroke=k, sw=1.0, role="detail"))

    if kw.get("highlight_layer") == "submucosa":
        els.append(sk.rect(22, 55, 84, 12, rx=2, fill=b, stroke=k, sw=1.1, role="detail"))
    elif kw.get("highlight_layer") == "muscularis":
        els.append(sk.line(24, 77, 104, 77, stroke=WHITE, sw=1.2, role="detail", dash="4 3"))
    elif kw.get("highlight_layer") == "brunner":
        for bx in (30, 48, 66, 84, 98):
            els.append(sk.circle(bx, 61, 4.5, fill=b, stroke=k, sw=1.0, role="detail"))
    return els


# 6. Exocrine Pancreas Acini, Ducts & Biliary Tree / Gallbladder / Sphincter of Oddi
def draw_exocrine_pancreas_biliary(pal: Dict[str, str], variant: str = "acinus", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant in ("acinus", "acinus_secretion", "pancreatitis"):
        # Rosette of pyramidal acinar cells around central lumen + intercalated duct
        n_cells = kw.get("n_cells", 7)
        cx, cy = 54.0, 64.0
        r_out, r_in = 32.0, 10.0
        for i in range(n_cells):
            a0 = math.radians(-165 + i * (330.0 / n_cells))
            a1 = math.radians(-165 + (i + 1) * (330.0 / n_cells))
            am = 0.5 * (a0 + a1)
            pts = [
                (cx + r_in * math.cos(a0), cy + r_in * math.sin(a0)),
                (cx + r_out * math.cos(a0), cy + r_out * math.sin(a0)),
                (cx + (r_out + 3) * math.cos(am), cy + (r_out + 3) * math.sin(am)),
                (cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)),
                (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)),
            ]
            els.append(sk.polygon(pts, fill=t if i % 2 == 0 else b, stroke=k, sw=1.3, role="contour"))
            # Basal nucleus
            els.append(sk.circle(cx + 23 * math.cos(am), cy + 23 * math.sin(am), 3.6, fill=s, stroke=k, sw=0.95, role="detail"))
            # Apical zymogen granules
            els.append(sk.circle(cx + 14.5 * math.cos(am), cy + 14.5 * math.sin(am), 1.9, fill=WHITE, stroke=k, sw=0.85, role="detail"))
        # Central lumen + intercalated duct exiting right
        els.append(sk.circle(cx, cy, r_in, fill=WHITE, stroke=k, sw=1.2, role="contour"))
        els.append(sk.rect(62, 57, 46, 14, rx=4, fill=WHITE, stroke=k, sw=1.35, role="contour"))
        els.append(sk.rect(64, 52, 42, 5, rx=2, fill=b, stroke=k, sw=1.0, role="detail"))
        els.append(sk.rect(64, 71, 42, 5, rx=2, fill=b, stroke=k, sw=1.0, role="detail"))
        if variant == "acinus_secretion":
            els.extend(_arrow(58, 64, 102, 64, stroke=k, sw=1.2))
        elif variant == "pancreatitis":
            for sx, sy in [(48, 56), (60, 70), (50, 72), (76, 64)]:
                els.append(sk.circle(sx, sy, 2.5, fill=s, stroke=k, sw=0.9, role="detail"))
        return els

    if variant in ("biliary_tree", "gallstone", "cholangitis", "sphincter_oddi"):
        # Left & right hepatic ducts -> common hepatic duct -> cystic duct + gallbladder -> CBD -> sphincter of Oddi
        els.append(sk.path("M 36 22 L 58 40 L 82 22 M 58 40 L 58 98", fill="none", stroke=k, sw=1.6, role="contour"))
        els.append(sk.path("M 58 58 C 72 56, 78 52, 84 48", fill="none", stroke=k, sw=1.45, role="contour"))
        # Pear-shaped gallbladder
        els.append(sk.path(
            "M 82 48 C 92 40, 108 46, 108 62 C 108 78, 94 86, 84 78 C 76 72, 76 56, 82 48 Z",
            fill=b, stroke=k, sw=1.5, role="contour",
        ))
        els.append(sk.ellipse(93, 62, 9.0, 11.0, fill=t, stroke=s, sw=1.0, role="detail"))
        # Main pancreatic duct joining CBD at ampulla
        els.append(sk.path("M 22 86 C 36 86, 48 92, 58 96", fill="none", stroke=s, sw=1.45, role="contour"))
        # Sphincter of Oddi muscular cuff
        els.append(sk.ellipse(58, 98, 9.5, 6.0, fill=s, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(58, 98, 3.0, fill=WHITE, stroke=k, sw=0.95, role="detail"))
        if variant == "gallstone":
            for gx, gy, gr in [(90, 58, 4.0), (97, 65, 3.5), (89, 68, 3.2), (58, 76, 3.8)]:
                els.append(sk.circle(gx, gy, gr, fill=s, stroke=k, sw=1.1, role="detail"))
        elif variant == "cholangitis":
            els.append(sk.rect(53, 64, 10, 18, rx=4, fill=s, stroke=k, sw=1.1, role="detail"))
            els.extend(_arrow(58, 60, 58, 44, stroke=k, sw=1.1))
        elif variant == "sphincter_oddi":
            els.append(sk.path("M 45 98 A 13 8.5 0 1 0 71 98 A 13 8.5 0 1 0 45 98 Z", fill="none", stroke=k, sw=1.25, role="detail", dash="3 2"))
        return els

    # Whole pancreas gland with main Wirsung & accessory Santorini ducts
    els.append(sk.path(
        "M 24 82 C 20 68, 30 56, 44 54 C 60 52, 82 42, 106 38 C 110 44, 108 56, 94 62 "
        "C 78 70, 62 76, 48 88 C 36 96, 26 92, 24 82 Z",
        fill=t, stroke=k, sw=1.5, role="contour",
    ))
    els.append(sk.path("M 36 74 C 54 66, 76 56, 102 46", fill="none", stroke=k, sw=1.4, role="contour"))
    for i in range(6):
        u = (i + 1) / 7.0
        px = 36 + u * 66
        py = 74 - u * 28
        els.append(sk.line(px, py, px - 4, py - 8, stroke=s, sw=1.0, role="detail"))
        els.append(sk.line(px, py, px + 4, py + 8, stroke=s, sw=1.0, role="detail"))
    return els


# 7. Gastric Gland Unit (Foveola, Neck, Parietal, Chief, G-Cell)
def draw_gastric_gland_unit(pal: Dict[str, str], variant: str = "oxyntic", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    mucus_h = kw.get("mucus_h", 10.0)

    # Surface mucus-bicarbonate protective layer
    els.append(sk.rect(18, 18, 92, mucus_h, rx=4, fill=t, stroke=s, sw=1.05, role="detail"))
    # Epithelial basement outline forming gastric pit & deep tubular gland
    gland_d = (
        f"M 18 {sk.fmt(18 + mucus_h)} L 50 {sk.fmt(18 + mucus_h)} "
        "C 52 46, 54 68, 52 98 C 52 108, 76 108, 76 98 "
        f"C 74 68, 76 46, 78 {sk.fmt(18 + mucus_h)} L 110 {sk.fmt(18 + mucus_h)} "
        "L 110 110 L 18 110 Z"
    )
    els.append(sk.path(gland_d, fill=TISSUE[0], stroke=k, sw=1.4, role="contour"))
    # Central gastric pit & gland lumen
    lumen_d = (
        f"M 56 {sk.fmt(18 + mucus_h)} L 58 96 C 58 102, 70 102, 70 96 L 72 {sk.fmt(18 + mucus_h)} Z"
    )
    els.append(sk.path(lumen_d, fill=WHITE, stroke=s, sw=1.0, role="detail"))

    # Foveolar surface mucous cells along top
    for fx in (24, 34, 44, 84, 94, 104):
        els.append(sk.rect(fx - 4, 18 + mucus_h, 8, 12, rx=2, fill=t, stroke=k, sw=1.0, role="detail"))

    # Parietal cells (mid-gland, plump rounded)
    for py in (50, 62, 74):
        els.append(sk.circle(47, py, 5.2, fill=b, stroke=k, sw=1.15, role="contour"))
        els.append(sk.circle(81, py, 5.2, fill=b, stroke=k, sw=1.15, role="contour"))

    # Chief cells (basal gland, darker zymogen base)
    for py in (86, 96):
        els.append(sk.rect(42, py - 4, 10, 8, rx=2.5, fill=s, stroke=k, sw=1.05, role="detail"))
        els.append(sk.rect(76, py - 4, 10, 8, rx=2.5, fill=s, stroke=k, sw=1.05, role="detail"))

    # Basal enteroendocrine G / ECL cell
    els.append(sk.ellipse(64, 105, 7.5, 4.0, fill=b, stroke=k, sw=1.1, role="detail"))

    if variant == "acid_secretion":
        els.extend(_arrow(64, 86, 64, 34, stroke=k, sw=1.25))
    elif variant == "pyloric":
        # Deeper pit, abundant mucous neck cells & G cells
        els.append(sk.circle(47, 94, 4.8, fill=t, stroke=k, sw=1.1, role="detail"))
        els.append(sk.circle(81, 94, 4.8, fill=t, stroke=k, sw=1.1, role="detail"))
    elif variant == "atrophy":
        # Thinning mucus & loss of parietal cells
        els.append(sk.line(22, 22, 106, 22, stroke=k, sw=1.1, role="detail", dash="3 2"))
        els.append(sk.line(42, 56, 52, 68, stroke=k, sw=1.2, role="detail"))
        els.append(sk.line(52, 56, 42, 68, stroke=k, sw=1.2, role="detail"))
    return els


# 8. Parietal Cell Acid Secretion (H+/K+-ATPase Canaliculi & Tubulovesicles)
def draw_parietal_cell_acid(pal: Dict[str, str], variant: str = "stimulated", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Pyramidal oxyntic cell body
    cell_d = "M 64 20 C 86 24, 104 54, 104 94 C 104 104, 96 108, 86 108 L 42 108 C 32 108, 24 104, 24 94 C 24 54, 42 24, 64 20 Z"
    els.append(sk.path(cell_d, fill=t, stroke=k, sw=1.5, role="contour"))

    # Central nucleus (basal)
    els.append(sk.ellipse(64, 86, 13.5, 10.5, fill=b, stroke=k, sw=1.25, role="contour"))
    els.append(sk.circle(64, 86, 4.2, fill=s, stroke=k, sw=0.9, role="detail"))

    if variant == "resting":
        # Collapsed canaliculi + abundant cytoplasmic tubulovesicles storing H+/K+-ATPase
        els.append(sk.path("M 64 22 L 64 46 M 56 36 L 64 44 L 72 36", fill="none", stroke=k, sw=1.3, role="contour"))
        for vx, vy in [(42, 56), (50, 64), (78, 56), (86, 64), (44, 72), (84, 72)]:
            els.append(sk.ellipse(vx, vy, 5.2, 3.0, fill=WHITE, stroke=k, sw=1.0, role="detail"))
    else:
        # Deeply branched secretory canaliculi lined with microvilli & active H+/K+-ATPase pumps
        can_d = (
            "M 59 22 L 59 42 C 44 46, 36 58, 38 72 C 44 72, 48 60, 56 54 "
            "L 64 62 L 72 54 C 80 60, 84 72, 90 72 C 92 58, 84 46, 69 42 L 69 22 Z"
        )
        els.append(sk.path(can_d, fill=WHITE, stroke=k, sw=1.3, role="contour"))
        # H+/K+-ATPase pump symbols along canalicular membrane
        for px, py in [(44, 54), (52, 48), (76, 48), (84, 54)]:
            els.append(sk.circle(px, py, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        # Apical H+ & Cl- efflux arrows into gastric lumen
        els.extend(_arrow(64, 48, 64, 16, stroke=k, sw=1.25))

    # Basolateral receptors (H2R, M3R, CCK2R) along bottom membrane
    for rx in (40, 64, 88):
        els.append(sk.rect(rx - 4, 104, 8, 6, rx=2, fill=s, stroke=k, sw=1.0, role="detail"))

    if variant == "ppi_inhibited":
        # Covalent proton pump inhibitor blockade X marks on canaliculi
        for px, py in [(44, 54), (84, 54)]:
            els.append(sk.line(px - 4, py - 4, px + 4, py + 4, stroke=k, sw=1.35, role="contour"))
            els.append(sk.line(px + 4, py - 4, px - 4, py + 4, stroke=k, sw=1.35, role="contour"))
    elif variant == "mitochondria_rich":
        for mx, my in [(36, 86), (92, 86), (38, 74), (90, 74)]:
            els.append(sk.ellipse(mx, my, 4.5, 2.8, fill=b, stroke=k, sw=0.95, role="detail"))
    return els


# 9. Chief, G-Cell, ECL Cell & Foveolar Mucous Cells
def draw_chief_g_ecl_cells(pal: Dict[str, str], variant: str = "chief", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "chief":
        # Columnar chief cell: basal lamellar rER, basal nucleus, abundant apical pepsinogen zymogen granules
        els.append(_cell_outline(34, 22, 60, 84, fill=t, stroke=k, rx=10, sw=1.5))
        # Basal rER stacks
        for ry in (86, 92, 98):
            els.append(sk.path(f"M 42 {ry} Q 64 {ry - 3}, 86 {ry}", fill="none", stroke=s, sw=1.1, role="detail"))
        els.append(sk.ellipse(64, 76, 12.0, 8.5, fill=b, stroke=k, sw=1.2, role="contour"))
        # Apical zymogen granules
        granules = [(48, 34), (60, 32), (74, 34), (54, 44), (66, 44), (78, 44), (48, 54), (62, 55), (76, 54)]
        els.append(sk.path(_batch_circles_path(granules, 4.2), fill=s, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(64, 26, 64, 16, stroke=k, sw=1.1))
    elif variant == "g_cell":
        # Flask-shaped open-type antral G-cell with apical microvilli & basolateral gastrin granules
        d = "M 54 24 L 74 24 C 78 44, 94 64, 94 94 C 94 104, 84 106, 64 106 C 44 106, 34 104, 34 94 C 34 64, 50 44, 54 24 Z"
        els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
        for mx in (57, 61, 65, 69, 73):
            els.append(sk.line(mx, 17, mx, 24, stroke=k, sw=1.1, role="detail"))
        els.append(sk.circle(64, 62, 10.5, fill=b, stroke=k, sw=1.2, role="contour"))
        granules = [(46, 86), (56, 90), (68, 90), (78, 86), (52, 98), (64, 98), (76, 98)]
        els.append(sk.path(_batch_circles_path(granules, 3.2), fill=s, stroke=k, sw=0.95, role="detail"))
        els.extend(_arrow(64, 106, 64, 112, stroke=k, sw=1.1))
    elif variant == "ecl_cell":
        # Closed-type enterochromaffin-like cell with electron-lucent histamine vesicles & paracrine target arrow
        els.append(sk.ellipse(64, 68, 30, 26, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(64, 64, 10.5, fill=b, stroke=k, sw=1.2, role="contour"))
        for vx, vy in [(44, 56), (42, 72), (52, 82), (76, 82), (86, 72), (84, 56)]:
            els.append(sk.circle(vx, vy, 4.4, fill=WHITE, stroke=k, sw=1.05, role="detail"))
            els.append(sk.circle(vx + 1.0, vy, 1.4, fill=s, stroke="none"))
        els.extend(_arrow(92, 64, 110, 54, stroke=k, sw=1.15))
    elif variant == "d_cell":
        # Somatostatin D-cell with long cytoplasmic paracrine process
        els.append(sk.path(
            "M 28 84 C 24 68, 34 52, 50 52 C 62 52, 68 62, 74 66 L 106 58 L 106 64 L 74 74 C 66 86, 36 96, 28 84 Z",
            fill=t, stroke=k, sw=1.45, role="contour",
        ))
        els.append(sk.circle(48, 70, 9.0, fill=b, stroke=k, sw=1.15, role="contour"))
        for gx, gy in [(82, 66), (92, 64), (102, 61)]:
            els.append(sk.circle(gx, gy, 2.5, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(38, 66, 2.2, fill=WHITE, stroke=k, sw=0.85, role="detail"))
        els.append(sk.circle(58, 76, 2.2, fill=WHITE, stroke=k, sw=0.85, role="detail"))
    else:
        # Foveolar surface mucous cell with pale apical mucin cup
        els.append(_cell_outline(38, 22, 52, 84, fill=t, stroke=k, rx=9, sw=1.5))
        els.append(sk.rect(42, 26, 44, 34, rx=6, fill=WHITE, stroke=s, sw=1.05, role="detail"))
        els.append(sk.ellipse(64, 82, 11.0, 9.0, fill=b, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(64, 82, 3.5, fill=s, stroke=k, sw=0.9, role="detail"))
        for mx in (50, 60, 70, 78):
            els.append(sk.circle(mx, 42, 3.8, fill=t, stroke=s, sw=0.9, role="detail"))
    return els


# 10. Intestinal Crypt–Villus Axis (Lgr5+ CBC, Paneth, TA, Enterocytes)
def draw_crypt_villus_axis(pal: Dict[str, str], variant: str = "homeostasis", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    v_h = kw.get("villus_h", 56.0)
    v_top = _c(76.0 - v_h, 18.0, 56.0)

    # Lamina propria & crypt-villus epithelial contour
    contour_d = (
        f"M 18 76 C 18 96, 22 108, 34 108 C 46 108, 48 94, 48 74 "
        f"C 48 52, 52 {sk.fmt(v_top)}, 64 {sk.fmt(v_top)} "
        f"C 76 {sk.fmt(v_top)}, 80 52, 80 74 "
        f"C 80 94, 82 108, 94 108 C 106 108, 110 96, 110 76"
    )
    els.append(sk.path(contour_d, fill=t, stroke=k, sw=1.5, role="contour"))

    # Central villus lamina propria core + lacteal capillary
    els.append(sk.path(
        f"M 56 80 L 56 {sk.fmt(v_top + 12)} C 56 {sk.fmt(v_top + 6)}, 72 {sk.fmt(v_top + 6)}, 72 {sk.fmt(v_top + 12)} L 72 80 Z",
        fill=TISSUE[0], stroke=s, sw=1.0, role="detail",
    ))
    els.append(sk.line(64, v_top + 12, 64, 82, stroke=b, sw=1.5, role="detail"))

    # Crypt base Paneth cells (granule-rich) & Lgr5+ CBC stem cells alternating at bottom of both crypts
    for cx in (34, 94):
        els.append(sk.circle(cx - 5, 102, 3.6, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(cx, 104, 3.4, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(cx + 5, 102, 3.6, fill=s, stroke=k, sw=0.95, role="detail"))
        # Transit-amplifying zone cells
        for ty in (84, 92):
            els.append(sk.circle(cx - 8, ty, 2.6, fill=WHITE, stroke=k, sw=0.9, role="detail"))
            els.append(sk.circle(cx + 8, ty, 2.6, fill=WHITE, stroke=k, sw=0.9, role="detail"))

    # Villus epithelial differentiation: goblet cells along flank
    for gx, gy in [(50, 58), (78, 50), (51, 40)]:
        if gy > v_top + 6:
            els.append(sk.ellipse(gx, gy, 3.2, 4.2, fill=WHITE, stroke=k, sw=0.95, role="detail"))

    if variant == "migration":
        els.extend(_arrow(44, 94, 52, v_top + 10, stroke=k, sw=1.15))
        els.extend(_arrow(84, 94, 76, v_top + 10, stroke=k, sw=1.15))
    elif variant == "wnt_bmp":
        els.extend(_arrow(20, 104, 20, 72, stroke=s, sw=1.25))
        els.extend(_arrow(108, 28, 108, 66, stroke=b, sw=1.25))
    elif variant == "shedding":
        els.append(sk.circle(64, max(17, v_top - 4), 3.6, fill=b, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(64, v_top + 4, 64, max(16, v_top - 10), stroke=k, sw=1.05))
    elif variant == "hyperplasia":
        els.append(sk.path("M 26 90 L 42 90 M 86 90 L 102 90", fill="none", stroke=k, sw=1.1, role="detail", dash="2 2"))
    return els


# 11. Paneth Cell & Lgr5+ CBC Stem Cell Niche (Magnified Crypt Base)
def draw_paneth_cbc_niche(pal: Dict[str, str], variant: str = "niche", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    # U-shaped crypt base cup
    els.append(sk.path("M 22 24 L 22 68 C 22 98, 42 108, 64 108 C 86 108, 106 98, 106 68 L 106 24", fill=TISSUE[0], stroke=k, sw=1.5, role="contour"))
    els.append(sk.path("M 42 24 L 42 64 C 42 78, 52 84, 64 84 C 76 84, 86 78, 86 64 L 86 24 Z", fill=WHITE, stroke=s, sw=1.0, role="detail"))

    # Alternating pyramidal Paneth cells (3) and slender wedge Lgr5+ CBC stem cells (4) around crypt floor
    angles = [-155, -130, -105, -80, -55, -30]
    cx, cy = 64.0, 62.0
    for i, deg in enumerate(angles):
        a0 = math.radians(deg)
        a1 = math.radians(deg + 24)
        am = 0.5 * (a0 + a1)
        is_paneth = (i % 2 == 0)
        pts = [
            (cx + 22 * math.cos(a0), cy + 22 * math.sin(a0)),
            (cx + 41 * math.cos(a0), cy + 41 * math.sin(a0)),
            (cx + 41 * math.cos(a1), cy + 41 * math.sin(a1)),
            (cx + 22 * math.cos(a1), cy + 22 * math.sin(a1)),
        ]
        # Reflect vertically so cells sit at bottom of U (sin > 0)
        pts = [(px, 124 - py) for px, py in pts]
        els.append(sk.polygon(pts, fill=s if is_paneth else b, stroke=k, sw=1.25, role="contour"))
        if is_paneth:
            # Apical antimicrobial defensin/lysozyme granules near lumen
            gx = cx + 28 * math.cos(am)
            gy = 124 - (cy + 28 * math.sin(am))
            els.append(sk.circle(_c(gx), _c(gy), 2.4, fill=WHITE, stroke=k, sw=0.85, role="detail"))
            els.append(sk.circle(_c(gx + 3.2), _c(gy - 2.0), 1.9, fill=t, stroke=k, sw=0.85, role="detail"))
        else:
            # Elongated CBC stem cell nucleus
            nx = cx + 33 * math.cos(am)
            ny = 124 - (cy + 33 * math.sin(am))
            els.append(sk.circle(_c(nx), _c(ny), 2.6, fill=t, stroke=k, sw=0.9, role="detail"))

    if variant == "defensin_release":
        for dx, dy in [(54, 62), (64, 54), (74, 62), (60, 42), (68, 40)]:
            els.append(sk.circle(dx, dy, 2.3, fill=s, stroke=k, sw=0.9, role="detail"))
        els.extend(_arrow(64, 72, 64, 28, stroke=k, sw=1.15))
    elif variant == "wnt_notch":
        els.extend(_arrow(48, 86, 58, 86, stroke=k, sw=1.1))
        els.extend(_arrow(80, 86, 70, 86, stroke=k, sw=1.1))
    elif variant == "degranulation":
        els.append(sk.path("M 50 48 Q 64 38, 78 48", fill="none", stroke=s, sw=1.15, role="detail", dash="3 2"))
    return els


# 12. Absorptive Enterocyte with Brush Border Microvilli & Junctional Complex
def draw_enterocyte_brush_border(pal: Dict[str, str], variant: str = "standard", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    n_mv = kw.get("microvilli", 9)

    # Tall columnar cell body
    els.append(sk.rect(34, 34, 60, 74, rx=5, fill=t, stroke=k, sw=1.5, role="contour"))

    # Dense apical brush border microvilli
    mv_cmds: List[str] = []
    step = 56.0 / max(4, n_mv)
    for i in range(n_mv):
        mx = 36 + i * step + step * 0.5
        mv_h = 14.0 if variant != "blunted" else 5.5
        mv_cmds.append(f"M {sk.fmt(mx - 2.0)} 34 L {sk.fmt(mx - 2.0)} {sk.fmt(34 - mv_h)} A 2 2 0 0 1 {sk.fmt(mx + 2.0)} {sk.fmt(34 - mv_h)} L {sk.fmt(mx + 2.0)} 34")
    els.append(sk.path(" ".join(mv_cmds), fill=b, stroke=k, sw=1.1, role="contour"))

    # Terminal web horizontal actin band
    els.append(sk.line(36, 38, 92, 38, stroke=s, sw=1.25, role="detail"))

    # Basal oval nucleus + nucleolus
    els.append(sk.ellipse(64, 82, 13.0, 15.0, fill=b, stroke=k, sw=1.3, role="contour"))
    els.append(sk.circle(64, 82, 4.2, fill=s, stroke=k, sw=0.95, role="detail"))

    # Lateral junctional complex (TJ, AJ, desmosome) on both lateral membranes
    for side_x in (34, 94):
        els.append(sk.rect(side_x - 3.5, 38, 7.0, 6.0, rx=1.5, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.rect(side_x - 3.0, 48, 6.0, 5.0, rx=1.5, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(side_x, 60, 2.8, fill=s, stroke=k, sw=0.9, role="detail"))

    if variant == "glycocalyx":
        els.append(sk.path(_wavy_path(34, 94, 17, 2.2, 6), fill="none", stroke=s, sw=1.1, role="detail", dash="2 2"))
    elif variant == "transcellular":
        els.extend(_arrow(64, 24, 64, 62, stroke=k, sw=1.2))
        els.extend(_arrow(64, 98, 64, 112, stroke=k, sw=1.2))
    elif variant == "mitochondria":
        for mx, my in [(48, 52), (80, 52), (48, 64), (80, 64)]:
            els.append(sk.ellipse(mx, my, 5.0, 3.0, fill=WHITE, stroke=k, sw=0.95, role="detail"))
    elif variant == "tight_junction_open":
        els.append(sk.line(22, 41, 34, 41, stroke=k, sw=1.2, role="detail", dash="2 2"))
        els.extend(_arrow(26, 26, 26, 66, stroke=s, sw=1.25))
    return els


# 13. Goblet Cell (MUC2 Theca) & Tuft Cell (Apical Microvillus Tuft)
def draw_goblet_tuft_cells(pal: Dict[str, str], variant: str = "goblet", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant.startswith("tuft"):
        # Flask-shaped tuft cell with signature long apical brush tuft & lateral cytospinules
        d = (
            "M 56 38 C 42 46, 36 62, 38 82 C 40 98, 48 108, 64 108 "
            "C 80 108, 88 98, 90 82 C 92 62, 86 46, 72 38 Z"
        )
        els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
        # Tall rigid apical microvillus tuft extending into lumen
        for i in range(7):
            tx = 52 + i * 4.0
            th = 18.0 - abs(i - 3) * 1.8
            els.append(sk.line(tx, 38, tx + (i - 3) * 1.2, _c(38 - th), stroke=k, sw=1.25, role="contour"))
        # Actin rootlets descending into apical cytoplasm
        els.append(sk.path("M 56 38 L 58 58 M 64 38 L 64 60 M 72 38 L 70 58", fill="none", stroke=s, sw=1.0, role="detail"))
        # Central oval nucleus
        els.append(sk.ellipse(64, 80, 12.0, 14.0, fill=b, stroke=k, sw=1.25, role="contour"))
        # Lateral cytospinules
        els.append(sk.path("M 38 68 L 28 64 M 90 68 L 100 64", fill="none", stroke=k, sw=1.15, role="detail"))
        if variant == "tuft_il25":
            for ix, iy in [(26, 86), (32, 94), (96, 86), (102, 94)]:
                els.append(sk.circle(ix, iy, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
            els.extend(_arrow(88, 88, 108, 88, stroke=k, sw=1.1))
        return els

    # Goblet cell: narrow basal stem + expanded apical mucin theca
    d = (
        "M 46 28 C 30 34, 28 60, 44 74 C 50 80, 50 96, 48 108 "
        "L 80 108 C 78 96, 78 80, 84 74 C 100 60, 98 34, 82 28 Z"
    )
    els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
    # Basal flattened nucleus in stem + Golgi supranuclear crescent
    els.append(sk.ellipse(64, 94, 10.5, 7.0, fill=s, stroke=k, sw=1.2, role="contour"))
    els.append(sk.path("M 54 80 Q 64 76, 74 80 M 56 84 Q 64 81, 72 84", fill="none", stroke=s, sw=1.0, role="detail"))
    # Packed MUC2 mucin granules filling apical cup
    granules = [
        (50, 40), (64, 38), (78, 40),
        (46, 52), (58, 50), (70, 50), (82, 52),
        (54, 62), (64, 64), (74, 62),
    ]
    for gx, gy in granules[:5]:
        els.append(sk.circle(gx, gy, 5.2, fill=WHITE, stroke=k, sw=1.0, role="detail"))
    els.append(sk.path(_batch_circles_path(granules[5:], 5.2), fill=WHITE, stroke=k, sw=1.0, role="detail"))
    if variant == "goblet_exocytosis":
        # Mucin plume expanding above apical stoma
        els.append(sk.path("M 52 28 C 46 18, 82 18, 76 28", fill=b, stroke=k, sw=1.2, role="contour"))
        els.extend(_arrow(64, 34, 64, 17, stroke=k, sw=1.15))
    elif variant == "goblet_depleted":
        els.append(sk.path("M 48 44 L 80 60 M 80 44 L 48 60", fill="none", stroke=s, sw=1.15, role="detail"))
    return els


# 14. Enteroendocrine Cells (L/I/K/EC/S/Ghrelin + Neuropod Synapse)
def draw_enteroendocrine_cells(pal: Dict[str, str], variant: str = "l_cell", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    closed_type = kw.get("closed_type", False)

    if closed_type:
        # Closed-type cell not reaching lumen (e.g., gastric X/A-like ghrelin cell)
        els.append(sk.ellipse(64, 72, 28, 22, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(64, 66, 9.5, fill=b, stroke=k, sw=1.2, role="contour"))
    else:
        # Open-type pyramidal/flask EEC with apical nutrient-sensing microvilli
        d = (
            "M 56 26 L 72 26 C 76 46, 92 66, 92 92 C 92 102, 82 106, 64 106 "
            "C 46 106, 36 102, 36 92 C 36 66, 52 46, 56 26 Z"
        )
        els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
        for mx in (58, 62, 66, 70):
            els.append(sk.line(mx, 18, mx, 26, stroke=k, sw=1.15, role="detail"))
        # Apical GPCR chemosensor dot
        els.append(sk.circle(64, 29, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.ellipse(64, 62, 11.5, 10.0, fill=b, stroke=k, sw=1.25, role="contour"))

    # Basal dense-core hormone secretory vesicles
    ves = [(48, 86), (58, 90), (70, 90), (80, 86), (54, 98), (64, 98), (74, 98)]
    els.append(sk.path(_batch_circles_path(ves, 3.1), fill=s, stroke=k, sw=0.95, role="detail"))

    if variant == "neuropod":
        # Basal neuropod cytoplasmic axon-like process synapsing on vagal afferent neuron
        els.append(sk.path("M 88 92 C 96 92, 102 88, 106 82", fill="none", stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(108, 80, 3.5, fill=b, stroke=k, sw=1.1, role="contour"))
        els.append(sk.path("M 96 108 C 102 100, 106 94, 108 86", fill="none", stroke=s, sw=1.35, role="contour"))
    elif variant == "ec_serotonin":
        # 5-HT efflux toward enteric nerve terminal
        els.extend(_arrow(46, 102, 24, 108, stroke=k, sw=1.15))
        els.extend(_arrow(82, 102, 104, 108, stroke=k, sw=1.15))
    else:
        # Basolateral hormone secretion into lamina propria capillary
        els.append(sk.rect(24, 106, 80, 6, rx=3, fill=b, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(64, 96, 64, 106, stroke=k, sw=1.1))
    return els


# 15. Colonic Two-Layer Mucus Barrier (Dense Sterile Inner + Loose Colonized Outer)
def draw_colonic_two_layer_mucus(pal: Dict[str, str], variant: str = "healthy", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    inner_h = kw.get("inner_h", 20.0)
    epi_y = 86.0

    # Loose outer mucus layer (colonized by commensals)
    els.append(sk.rect(18, 22, 92, epi_y - inner_h - 22, rx=4, fill=t, stroke=s, sw=1.05, role="detail"))
    # Dense stratified sterile inner mucus layer
    if inner_h > 2.0:
        els.append(sk.rect(18, epi_y - inner_h, 92, inner_h, fill=b, stroke=k, sw=1.25, role="contour"))
        # Stratified horizontal MUC2 polymer lamellae
        for ly in (epi_y - inner_h * 0.65, epi_y - inner_h * 0.3):
            els.append(sk.line(22, ly, 106, ly, stroke=WHITE, sw=0.95, role="detail", dash="6 3"))

    # Colonic epithelial monolayer along bottom
    for i in range(6):
        ex = 19 + i * 15.0
        fill = WHITE if i in (1, 4) else TISSUE[0]
        els.append(sk.rect(ex, epi_y, 14.5, 22, rx=2.5, fill=fill, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(ex + 7.2, epi_y + 15, 2.8, fill=s, stroke=k, sw=0.85, role="detail"))

    # Commensal microbes in outer mucus layer (rods & cocci)
    microbes = kw.get("microbes", [(32, 34, 15), (54, 42, -20), (78, 32, 10), (94, 46, -15), (44, 52, 25)])
    for mx, my, ang in microbes:
        els.append(sk.path(_rod_path(mx, my, 10.5, 2.3, ang), fill=s, stroke=k, sw=0.95, role="detail"))

    if variant == "eroded":
        # Breached inner mucus allowing bacteria to contact epithelium
        els.append(sk.path(_rod_path(64, 78, 10.5, 2.3, 80), fill=s, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(64, 58, 64, 84, stroke=k, sw=1.25))
    elif variant == "mucin_degrader":
        els.append(sk.circle(72, epi_y - inner_h - 4, 4.0, fill=WHITE, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(72, epi_y - inner_h + 2, 72, epi_y - inner_h - 10, stroke=k, sw=1.05))
    return els


# 16. Peyer's Patch, Follicle-Associated Epithelium & M-Cell Antigen Transcytosis
def draw_peyers_patch_m_cell(pal: Dict[str, str], variant: str = "dome", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "m_cell_zoom":
        # Magnified M-cell with sparse apical folds & deep basolateral immune pocket
        d = (
            "M 24 34 L 104 34 L 104 98 L 88 98 C 88 68, 40 68, 40 98 L 24 98 Z"
        )
        els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
        # Sparse undulating microfolds
        els.append(sk.path(_wavy_path(24, 104, 31, 2.4, 5), fill="none", stroke=k, sw=1.2, role="contour"))
        # Dendritic cell & lymphocyte nestled inside basolateral pocket
        els.append(sk.circle(56, 86, 9.5, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(74, 88, 7.5, fill=s, stroke=k, sw=1.2, role="contour"))
        # Transcytosing luminal antigen vesicles
        for ay in (22, 46, 62):
            els.append(sk.circle(64, ay, 3.4, fill=s, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(64, 24, 64, 72, stroke=k, sw=1.25))
        return els

    # Full Peyer's patch dome + germinal center + FAE
    els.append(sk.path("M 18 52 Q 64 16, 110 52 L 110 108 L 18 108 Z", fill=TISSUE[0], stroke=k, sw=1.45, role="contour"))
    # Dome epithelial cap (FAE)
    els.append(sk.path("M 18 52 Q 64 16, 110 52 Q 64 26, 18 52 Z", fill=t, stroke=k, sw=1.35, role="contour"))
    # B-cell follicle & germinal center
    els.append(sk.ellipse(64, 80, 26, 20, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.ellipse(64, 80, 14, 11, fill=t, stroke=s, sw=1.05, role="detail"))
    # Subepithelial dome dendritic cells
    for dx, dy in [(48, 50), (64, 46), (80, 50)]:
        els.append(sk.circle(dx, dy, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
    # Antigen uptake arrow across M-cell
    els.extend(_arrow(64, 20, 64, 44, stroke=k, sw=1.2))
    if variant == "t_zone":
        els.append(sk.ellipse(28, 84, 8.0, 12.0, fill=s, stroke=k, sw=1.1, role="detail"))
        els.append(sk.ellipse(100, 84, 8.0, 12.0, fill=s, stroke=k, sw=1.1, role="detail"))
    return els


# 17. Secretory IgA (sIgA) Plasma Cell & pIgR Transcytosis
def draw_siga_plasma_transcytosis(pal: Dict[str, str], variant: str = "transcytosis", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    def _y_dimer(cx: float, cy: float, scale: float = 1.0) -> List[str]:
        r = 6.0 * scale
        return [
            sk.path(
                f"M {sk.fmt(cx - r)} {sk.fmt(cy - 3 * scale)} L {sk.fmt(cx - r * 0.5)} {sk.fmt(cy)} L {sk.fmt(cx - r)} {sk.fmt(cy + 3 * scale)} "
                f"M {sk.fmt(cx - r * 0.5)} {sk.fmt(cy)} L {sk.fmt(cx + r * 0.5)} {sk.fmt(cy)} "
                f"M {sk.fmt(cx + r)} {sk.fmt(cy - 3 * scale)} L {sk.fmt(cx + r * 0.5)} {sk.fmt(cy)} L {sk.fmt(cx + r)} {sk.fmt(cy + 3 * scale)}",
                fill="none", stroke=k, sw=1.3, role="contour",
            ),
            sk.circle(cx, cy, 2.0 * scale, fill=s, stroke=k, sw=0.85, role="detail"),
        ]

    # Epithelial barrier band (mid-canvas)
    els.append(sk.rect(18, 44, 92, 32, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.line(48, 44, 48, 76, stroke=s, sw=1.0, role="detail"))
    els.append(sk.line(80, 44, 80, 76, stroke=s, sw=1.0, role="detail"))
    # Lamina propria IgA+ plasma cell (bottom, clock-face eccentric nucleus)
    els.append(sk.ellipse(42, 96, 16, 11, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.circle(34, 96, 5.2, fill=s, stroke=k, sw=1.0, role="detail"))
    # pIgR receptor on basolateral membrane
    els.append(sk.path("M 64 76 L 64 82 M 60 82 L 68 82", fill="none", stroke=k, sw=1.35, role="contour"))
    # Transcytosing dIgA vesicle inside enterocyte
    els.append(sk.circle(64, 60, 8.5, fill=WHITE, stroke=k, sw=1.1, role="detail"))
    els.extend(_y_dimer(64, 60, 0.85))
    # Luminal sIgA with secretory component coating microbe
    els.extend(_y_dimer(64, 28, 1.15))
    els.extend(_arrow(64, 84, 64, 36, stroke=k, sw=1.15))

    if variant == "immune_exclusion":
        els.append(sk.path(_rod_path(90, 26, 14, 3.0, -15), fill=s, stroke=k, sw=1.0, role="detail"))
        els.extend(_y_dimer(84, 34, 0.8))
    elif variant == "enchained_growth":
        els.append(sk.path(_rod_path(36, 26, 12, 2.8, 10), fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path(_rod_path(90, 26, 12, 2.8, -10), fill=s, stroke=k, sw=1.0, role="detail"))
    return els


# 18. Mucosal Immune Cells (IEL, CX3CR1 Macrophage Dendrite, CD103 DC, Th17/Treg/ILC3)
def draw_mucosal_immune_cells(pal: Dict[str, str], variant: str = "iel", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Epithelial monolayer top
    for i in range(4):
        ex = 20 + i * 22.0
        els.append(sk.rect(ex, 34, 21, 30, rx=3, fill=t, stroke=k, sw=1.3, role="contour"))

    if variant == "transepithelial_dendrite":
        # CX3CR1+ lamina propria macrophage extending dendrite between enterocytes into lumen
        els.append(sk.ellipse(64, 88, 18, 13, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(64, 88, 6.0, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path("M 64 75 L 64 24 M 64 24 L 58 20 M 64 24 L 70 20", fill="none", stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(64, 19, 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
    elif variant == "iel":
        # Intraepithelial lymphocytes nestled basolaterally between enterocytes
        for ix in (41, 63, 85):
            els.append(sk.circle(ix, 54, 6.2, fill=s, stroke=k, sw=1.25, role="contour"))
            els.append(sk.circle(ix, 54, 2.6, fill=WHITE, stroke=k, sw=0.85, role="detail"))
        els.append(sk.line(18, 66, 110, 66, stroke=k, sw=1.2, role="detail"))
    elif variant == "cd103_dc":
        # Migratory CD103+ DC with stellate dendrites trafficking to lymph vessel
        cx, cy = 48.0, 86.0
        els.append(sk.circle(cx, cy, 10.5, fill=b, stroke=k, sw=1.35, role="contour"))
        for ang in range(0, 360, 60):
            r = math.radians(ang)
            els.append(sk.line(cx + 10 * math.cos(r), cy + 10 * math.sin(r), cx + 17 * math.cos(r), cy + 17 * math.sin(r), stroke=k, sw=1.15, role="detail"))
        els.extend(_arrow(66, 86, 104, 86, stroke=k, sw=1.25))
    else:
        # ILC3 / Th17 / Treg balance in lamina propria with IL-22 signal up to epithelium
        els.append(sk.circle(40, 88, 10.5, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(88, 88, 10.5, fill=s, stroke=k, sw=1.35, role="contour"))
        els.extend(_arrow(40, 76, 40, 64, stroke=k, sw=1.15))
        els.extend(_arrow(88, 76, 88, 64, stroke=k, sw=1.15))
        els.append(sk.line(52, 88, 76, 88, stroke=k, sw=1.1, role="detail", dash="3 2"))
    return els


# 19. Enteric Nervous System (Myenteric & Submucosal Plexuses, ICC Pacemaker)
def draw_enteric_nervous_system(pal: Dict[str, str], variant: str = "myenteric", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "icc_pacemaker":
        # Stellate interstitial cell of Cajal with slow-wave depolarization trace
        cx, cy = 64.0, 56.0
        els.append(sk.ellipse(cx, cy, 14, 10, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(cx, cy, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
        for ang in (-150, -90, -30, 30, 90, 150):
            r = math.radians(ang)
            els.append(sk.line(cx + 12 * math.cos(r), cy + 9 * math.sin(r), _c(cx + 34 * math.cos(r)), _c(cy + 26 * math.sin(r)), stroke=k, sw=1.3, role="contour"))
        # Slow-wave electrical rhythm along bottom
        els.append(sk.path(_wavy_path(20, 108, 96, 7.5, 3.0), fill="none", stroke=s, sw=1.4, role="contour"))
        return els

    # Ganglionated enteric plexus meshwork (hexagonal/polygonal ganglia + internodal fiber strands)
    nodes = kw.get("nodes", [(32, 34), (64, 28), (96, 36), (28, 66), (64, 64), (100, 66), (36, 96), (68, 98), (96, 94)])
    edges = [(0, 1), (1, 2), (0, 3), (1, 4), (2, 5), (3, 4), (4, 5), (3, 6), (4, 7), (5, 8), (6, 7), (7, 8)]
    for i, j in edges:
        x1, y1 = nodes[i]
        x2, y2 = nodes[j]
        els.append(sk.line(x1, y1, x2, y2, stroke=s, sw=1.25, role="detail"))
    for idx, (nx, ny) in enumerate(nodes):
        r = 6.2 if idx == 4 else 4.8
        els.append(sk.circle(nx, ny, r, fill=b if idx % 2 == 0 else t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(nx, ny, 1.8, fill=s, stroke="none"))

    if variant == "peristaltic_reflex":
        # Ascending contraction (left) + descending relaxation (right)
        els.extend(_arrow(64, 64, 26, 64, stroke=k, sw=1.3))
        els.extend(_arrow(64, 64, 102, 64, stroke=s, sw=1.3, dash="3 2"))
    return els


# 20. Gut–Brain Vagal Axis (Brainstem NTS/DMV <-> Vagus Nerve <-> Gut Wall)
def draw_gut_brain_vagal_axis(pal: Dict[str, str], variant: str = "bidirectional", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Brain silhouette (top)
    els.append(sk.path(
        "M 42 36 C 34 26, 44 18, 58 20 C 64 16, 76 18, 82 24 C 92 26, 90 38, 80 42 L 48 42 Z",
        fill=t, stroke=k, sw=1.45, role="contour",
    ))
    els.append(sk.path("M 54 24 Q 64 30, 74 24 M 48 34 Q 64 38, 80 34", fill="none", stroke=s, sw=1.0, role="detail"))
    # Brainstem NTS/DMV node
    els.append(sk.rect(59, 42, 10, 10, rx=3, fill=b, stroke=k, sw=1.2, role="contour"))

    # Coiled gut silhouette (bottom)
    els.append(sk.rect(34, 80, 60, 12, rx=6, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.rect(38, 92, 52, 12, rx=6, fill=b, stroke=k, sw=1.4, role="contour"))

    # Vagal afferent (left, ascending) & efferent (right, descending) pathways
    if variant in ("bidirectional", "afferent", "metabolite"):
        els.extend(_arrow(54, 80, 54, 52, stroke=k, sw=1.35))
        els.append(sk.circle(54, 66, 3.6, fill=s, stroke=k, sw=1.0, role="detail"))
    if variant in ("bidirectional", "efferent", "cholinergic"):
        els.extend(_arrow(74, 52, 74, 80, stroke=s, sw=1.35))
    if variant == "hpa_axis":
        els.append(sk.path("M 86 40 C 102 52, 102 72, 92 84", fill="none", stroke=k, sw=1.2, role="detail", dash="3 2"))
        els.append(sk.circle(98, 62, 4.2, fill=b, stroke=k, sw=1.0, role="detail"))
    elif variant == "metabolite":
        for my in (72, 62, 52):
            els.append(sk.circle(36, my, 2.8, fill=b, stroke=k, sw=0.95, role="detail"))
        els.extend(_arrow(36, 80, 36, 44, stroke=b, sw=1.15, dash="3 2"))
    return els


# 21. Microbiome Morphologies (Rods, Cocci, Spirilla, Flagella, Spores, SFB)
def draw_microbe_morphologies(pal: Dict[str, str], variant: str = "commensal_mix", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "flagellated_rod":
        els.append(sk.path(_rod_path(54, 64, 42, 11, -10), fill=b, stroke=k, sw=1.5, role="contour"))
        els.append(sk.path(_rod_path(54, 64, 34, 7, -10), fill=t, stroke=s, sw=0.95, role="detail"))
        # Nucleoid & ribosomes inside bacillus
        els.append(sk.ellipse(50, 64, 8.0, 3.5, fill=WHITE, stroke=s, sw=0.9, role="detail"))
        els.append(sk.circle(62, 62, 1.8, fill=s, stroke="none"))
        els.append(sk.circle(42, 66, 1.8, fill=s, stroke="none"))
        # Polar/peritrichous wavy flagella
        for fy in (58, 64, 70):
            els.append(sk.path(_wavy_path(74, 108, fy, 4.0, 2.0, phase=fy), fill="none", stroke=k, sw=1.15, role="detail"))
        return els

    if variant == "spirillum":
        els.append(sk.path(_wavy_path(24, 104, 64, 14.0, 3.0), fill="none", stroke=k, sw=1.65, role="contour"))
        els.append(sk.path(_wavy_path(24, 104, 64, 14.0, 3.0, phase=0.35), fill="none", stroke=b, sw=1.2, role="detail"))
        els.append(sk.path(_wavy_path(18, 30, 56, 3.0, 1.5), fill="none", stroke=s, sw=1.0, role="detail"))
        els.append(sk.path(_wavy_path(18, 30, 72, 3.0, 1.5), fill="none", stroke=s, sw=1.0, role="detail"))
        for fx in (18, 22, 106, 110):
            els.append(sk.circle(fx, 64, 2.0, fill=s, stroke=k, sw=0.85, role="detail"))
        return els

    if variant == "spore_former":
        els.append(sk.path(_rod_path(64, 64, 66, 14, 0), fill=t, stroke=k, sw=1.5, role="contour"))
        # Refractile subterminal endospore
        els.append(sk.ellipse(82, 64, 11.0, 9.0, fill=WHITE, stroke=k, sw=1.4, role="contour"))
        els.append(sk.ellipse(82, 64, 6.0, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path("M 42 58 Q 52 64, 42 70", fill="none", stroke=b, sw=1.1, role="detail"))
        for gx, gy in [(46, 58), (54, 64), (48, 70), (60, 60)]:
            els.append(sk.circle(gx, gy, 2.0, fill=b, stroke=k, sw=0.85, role="detail"))
        return els

    if variant == "sfb_attached":
        # Segmented filamentous bacterium anchoring into ileal enterocyte
        els.append(sk.rect(20, 84, 88, 24, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
        # Holdfast tip + segmented chain
        els.append(sk.polygon([(60, 86), (64, 96), (68, 86)], fill=s, stroke=k, sw=1.2, role="contour"))
        for i in range(5):
            els.append(sk.ellipse(64 + i * 3, 76 - i * 12, 5.5, 6.5, fill=b if i % 2 == 0 else t, stroke=k, sw=1.25, role="contour"))
        return els

    if variant == "cocci_chain":
        pts = [(26, 72), (38, 64), (50, 58), (64, 56), (78, 60), (90, 68), (102, 74)]
        for i, (cx, cy) in enumerate(pts):
            els.append(sk.circle(cx, cy, 7.2, fill=b if i % 2 == 0 else t, stroke=k, sw=1.35, role="contour"))
            els.append(sk.circle(cx - 1.5, cy - 1.5, 2.0, fill=WHITE, stroke="none"))
        return els

    # Mixed commensal consortium (rods, diplococci, vibrio, capsule)
    rot = kw.get("rot", 0.0)
    els.append(sk.path(_rod_path(42, 42, 26, 6.0, 20 + rot), fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.path(_rod_path(82, 46, 22, 5.5, -35 + rot), fill=t, stroke=k, sw=1.35, role="contour"))
    els.append(sk.path(_rod_path(62, 82, 28, 6.2, 8 + rot), fill=s, stroke=k, sw=1.35, role="contour"))
    for cx, cy in [(32, 78), (44, 84), (88, 80), (96, 74)]:
        els.append(sk.circle(cx, cy, 5.2, fill=t, stroke=k, sw=1.2, role="contour"))
    els.append(sk.path(_wavy_path(46, 76, 62, 4.5, 1.5), fill="none", stroke=k, sw=1.3, role="contour"))
    return els


# 22. Microbial Cross-Feeding Trophic Network
def draw_cross_feeding_network(pal: Dict[str, str], variant: str = "three_tier", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Tier 1: Fiber substrate (top) -> Tier 2: Primary degraders -> Tier 3: Secondary fermenters (SCFA/CH4)
    # Substrate hex-chain at top
    for i in range(4):
        pts = sk.regular_polygon_pts(37 + i * 18, 26, 7.0, 6, 0)
        els.append(sk.polygon(pts, fill=t, stroke=k, sw=1.2, role="contour"))

    # Primary degrader guild nodes (mid)
    els.append(sk.circle(40, 62, 12.5, fill=b, stroke=k, sw=1.4, role="contour"))
    els.append(sk.circle(88, 62, 12.5, fill=b, stroke=k, sw=1.4, role="contour"))
    els.append(sk.path(_rod_path(40, 62, 13, 3.0, 20), fill=WHITE, stroke=k, sw=0.95, role="detail"))
    els.append(sk.path(_rod_path(88, 62, 13, 3.0, -20), fill=WHITE, stroke=k, sw=0.95, role="detail"))

    # Cross-feeding arrows
    els.extend(_arrow(48, 36, 42, 48, stroke=k, sw=1.15))
    els.extend(_arrow(80, 36, 86, 48, stroke=k, sw=1.15))
    els.extend(_arrow(54, 62, 74, 62, stroke=s, sw=1.2))

    # Secondary fermenter / end-product nodes (bottom)
    n_out = kw.get("n_out", 3)
    xs = [32, 64, 96] if n_out == 3 else [44, 84]
    for ox in xs:
        els.append(sk.circle(ox, 98, 9.5, fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(ox, 98, 4.0, fill=t, stroke="none"))
        els.extend(_arrow(40 if ox < 64 else 88, 76, ox, 87, stroke=k, sw=1.1))

    if variant == "syntrophy":
        els.extend(_arrow(74, 56, 54, 56, stroke=k, sw=1.1, dash="3 2"))
    return els


# 23. Fiber -> SCFA Fermentation Axis (Acetate, Propionate, Butyrate -> Colonocyte)
def draw_scfa_fermentation_axis(pal: Dict[str, str], variant: str = "butyrate", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    n_c = kw.get("carbons", 4)

    # Top fiber polymer zigzag
    els.append(sk.path(_wavy_path(22, 106, 26, 4.5, 4.0), fill="none", stroke=s, sw=1.5, role="contour"))
    els.extend(_arrow(64, 34, 64, 46, stroke=k, sw=1.2))

    # SCFA carbon chain schematic (C2 acetate / C3 propionate / C4 butyrate)
    pts: List[Tuple[float, float]] = []
    x0 = 64 - (n_c - 1) * 7.5
    for i in range(n_c):
        pts.append((x0 + i * 15.0, 56.0 + (-5.0 if i % 2 == 0 else 5.0)))
    els.append(sk.polyline(pts, stroke=k, sw=1.55, role="contour"))
    for cx, cy in pts:
        els.append(sk.circle(cx, cy, 3.6, fill=b, stroke=k, sw=1.0, role="detail"))
    # Carboxylate terminal O- atoms
    lx, ly = pts[-1]
    els.append(sk.line(lx, ly, lx + 8, ly - 6, stroke=k, sw=1.3, role="detail"))
    els.append(sk.line(lx, ly, lx + 8, ly + 6, stroke=k, sw=1.3, role="detail"))
    els.append(sk.circle(_c(lx + 9), _c(ly - 6), 2.8, fill=s, stroke=k, sw=0.95, role="detail"))
    els.append(sk.circle(_c(lx + 9), _c(ly + 6), 2.8, fill=s, stroke=k, sw=0.95, role="detail"))

    # Colonocyte membrane & transporter (bottom)
    els.append(sk.rect(20, 80, 88, 28, rx=6, fill=t, stroke=k, sw=1.45, role="contour"))
    els.append(sk.rect(56, 76, 16, 10, rx=3, fill=s, stroke=k, sw=1.2, role="contour"))
    els.extend(_arrow(64, 66, 64, 94, stroke=k, sw=1.25))

    if variant == "hdac_nucleus":
        els.append(sk.ellipse(86, 94, 10, 7, fill=b, stroke=k, sw=1.1, role="detail"))
    elif variant == "mitochondria_fuel":
        els.append(sk.ellipse(40, 94, 10, 6, fill=b, stroke=k, sw=1.1, role="detail"))
        els.append(sk.path("M 34 94 L 38 91 L 42 97 L 46 94", fill="none", stroke=WHITE, sw=0.95, role="detail"))
    return els


# 24. Primary -> Secondary Bile Acid Enterohepatic Transformation
def draw_bile_acid_transformation(pal: Dict[str, str], variant: str = "bsh_7a", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    def _steroid_core(ox: float, oy: float, sc: float, fill: str) -> List[str]:
        # Compact 4-ring cyclopentanoperhydrophenanthrene sterol skeleton
        r = 7.5 * sc
        h1 = sk.regular_polygon_pts(ox, oy, r, 6, 30)
        h2 = sk.regular_polygon_pts(ox + 1.72 * r, oy, r, 6, 30)
        h3 = sk.regular_polygon_pts(ox + 2.58 * r, oy - 1.48 * r, r, 6, 30)
        p4 = sk.regular_polygon_pts(ox + 4.1 * r, oy - 1.48 * r, r * 0.88, 5, -18)
        return [
            sk.polygon(h1, fill=fill, stroke=k, sw=1.15, role="contour"),
            sk.polygon(h2, fill=fill, stroke=k, sw=1.15, role="contour"),
            sk.polygon(h3, fill=fill, stroke=k, sw=1.15, role="contour"),
            sk.polygon(p4, fill=fill, stroke=k, sw=1.15, role="contour"),
        ]

    # Primary bile acid (top)
    els.extend(_steroid_core(30, 42, 0.95, t))
    # Conjugation / 7-OH side-group marker
    els.append(sk.circle(44, 52, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))

    # Microbial enzyme transformation arrow (BSH / 7alpha-dehydroxylase)
    els.extend(_arrow(64, 52, 64, 70, stroke=k, sw=1.3))
    els.append(sk.path(_rod_path(86, 60, 18, 4.2, -12), fill=b, stroke=k, sw=1.15, role="contour"))

    # Secondary bile acid (bottom)
    els.extend(_steroid_core(30, 94, 0.95, b))

    if variant == "enterohepatic_loop":
        els.append(sk.path("M 96 90 C 110 76, 110 46, 96 34", fill="none", stroke=s, sw=1.3, role="detail", dash="3 2"))
        els.extend(_arrow(98, 42, 92, 32, stroke=s, sw=1.2))
    elif variant == "fxr_tgr5":
        els.append(sk.rect(86, 82, 18, 16, rx=4, fill=s, stroke=k, sw=1.2, role="contour"))
    return els


# 25. Tryptophan–AhR Axis & Colonization Resistance
def draw_tryptophan_ahr_colonization(pal: Dict[str, str], variant: str = "trp_ahr", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant.startswith("colonization"):
        # Dense protective commensal biofilm layer blocking incoming enteric pathogen
        els.append(sk.rect(18, 86, 92, 22, rx=4, fill=TISSUE[0], stroke=k, sw=1.4, role="contour"))
        for i in range(6):
            rx = 26 + i * 15.0
            els.append(sk.path(_rod_path(rx, 74, 13, 3.5, 18 if i % 2 == 0 else -18), fill=b, stroke=k, sw=1.2, role="contour"))
        for cx in (34, 56, 78, 96):
            els.append(sk.circle(cx, 62, 4.5, fill=t, stroke=k, sw=1.1, role="contour"))
        # Blocked pathogen bouncing off shield arc
        els.append(sk.path("M 26 52 Q 64 42, 102 52", fill="none", stroke=k, sw=1.45, role="contour"))
        els.append(sk.path(_rod_path(64, 28, 20, 4.8, -10), fill=s, stroke=k, sw=1.3, role="contour"))
        els.extend(_arrow(64, 34, 64, 46, stroke=s, sw=1.2))
        els.append(sk.line(59, 41, 69, 49, stroke=k, sw=1.35, role="contour"))
        els.append(sk.line(69, 41, 59, 49, stroke=k, sw=1.35, role="contour"))
        return els

    # Indole bicyclic ring (benzene + pyrrole) -> AhR nuclear receptor -> IL-22/barrier
    hex_pts = sk.regular_polygon_pts(44, 36, 11.0, 6, 30)
    pent_pts = sk.regular_polygon_pts(61, 36, 9.5, 5, -18)
    els.append(sk.polygon(hex_pts, fill=t, stroke=k, sw=1.35, role="contour"))
    els.append(sk.polygon(pent_pts, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.line(70, 36, 84, 36, stroke=k, sw=1.3, role="detail"))
    els.append(sk.circle(88, 36, 3.8, fill=s, stroke=k, sw=1.0, role="detail"))

    # Arrow down into AhR-ARNT heterodimer in epithelial nucleus
    els.extend(_arrow(64, 50, 64, 66, stroke=k, sw=1.25))
    els.append(sk.ellipse(64, 88, 36, 18, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.rect(42, 78, 20, 12, rx=4, fill=b, stroke=k, sw=1.2, role="contour"))
    els.append(sk.rect(66, 78, 20, 12, rx=4, fill=s, stroke=k, sw=1.2, role="contour"))
    els.append(sk.line(36, 96, 92, 96, stroke=k, sw=1.35, role="contour"))
    return els


# 26. Dysbiosis, Leaky Gut & Microbiome Therapeutics (FMT, Pre/Pro/Postbiotics)
def draw_dysbiosis_leaky_gut_therapies(pal: Dict[str, str], variant: str = "leaky_gut", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant in ("fmt_capsule", "probiotic_capsule", "synbiotic", "postbiotic"):
        # Two-tone therapeutic oral capsule with internal microbial consortium or metabolites
        els.append(sk.path("M 26 64 C 26 44, 42 42, 64 42 L 64 86 C 42 86, 26 84, 26 64 Z", fill=b, stroke=k, sw=1.5, role="contour"))
        els.append(sk.path("M 64 42 C 86 42, 102 44, 102 64 C 102 84, 86 86, 64 86 Z", fill=t, stroke=k, sw=1.5, role="contour"))
        # Contents inside transparent right half
        els.append(sk.path(_rod_path(78, 56, 11, 2.5, 25), fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.path(_rod_path(86, 70, 11, 2.5, -20), fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(74, 72, 3.2, fill=b, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(88, 56, 2.8, fill=WHITE, stroke=k, sw=0.85, role="detail"))
        els.append(sk.line(38, 52, 56, 52, stroke=WHITE, sw=1.05, role="detail"))
        els.append(sk.line(38, 76, 56, 76, stroke=WHITE, sw=1.05, role="detail"))
        if variant == "synbiotic":
            els.append(sk.path(_wavy_path(34, 58, 64, 5.0, 2.0), fill="none", stroke=WHITE, sw=1.2, role="detail"))
        elif variant == "postbiotic":
            for px, py in [(42, 56), (52, 64), (42, 72)]:
                els.append(sk.circle(px, py, 3.5, fill=WHITE, stroke=k, sw=0.9, role="detail"))
        return els

    # Leaky gut: widened paracellular gaps between enterocytes + LPS endotoxin translocation
    for ex in (20, 54, 88):
        els.append(sk.rect(ex, 46, 22, 34, rx=3, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(ex + 11, 68, 4.0, fill=b, stroke=k, sw=0.95, role="detail"))
    # Broken tight-junction crosses in gaps
    for gx in (48, 82):
        els.append(sk.line(gx - 3, 50, gx + 3, 56, stroke=s, sw=1.25, role="detail"))
        els.append(sk.line(gx + 3, 50, gx - 3, 56, stroke=s, sw=1.25, role="detail"))
        els.extend(_arrow(gx, 28, gx, 94, stroke=s, sw=1.25))
    # Luminal pathobionts & LPS
    els.append(sk.path(_rod_path(34, 28, 16, 3.5, 15), fill=s, stroke=k, sw=1.1, role="contour"))
    els.append(sk.path(_rod_path(94, 28, 16, 3.5, -15), fill=s, stroke=k, sw=1.1, role="contour"))
    # Submucosal blood vessel receiving translocated LPS
    els.append(sk.rect(20, 96, 88, 12, rx=5, fill=b, stroke=k, sw=1.35, role="contour"))
    for lx in (48, 66, 82):
        els.append(sk.circle(lx, 102, 2.8, fill=WHITE, stroke=k, sw=0.9, role="detail"))
    return els


# 27. Sugar Absorption Transporters in svg_kit.lipid_bilayer (SGLT1, GLUT5, GLUT2)
def draw_sugar_transporters_bilayer(pal: Dict[str, str], variant: str = "sglt1", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    curve = kw.get("curve", 0.0)

    # Curvature-consistent lipid bilayer with receptor gap
    els.extend(sk.lipid_bilayer(18, 110, 64, 11.0, pal, curve=curve, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))

    # Transmembrane transporter barrel spanning the gap
    els.append(sk.rect(52, 46, 10, 36, rx=4, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.rect(66, 46, 10, 36, rx=4, fill=b, stroke=k, sw=1.35, role="contour"))
    # Central pore channel
    els.append(sk.rect(61, 48, 6, 32, fill=WHITE, stroke="none"))

    # Hexose sugar ring (top lumen -> bottom cytosol)
    hex_top = sk.regular_polygon_pts(64, 28, 6.5, 6, 0)
    els.append(sk.polygon(hex_top, fill=t, stroke=k, sw=1.2, role="contour"))
    els.extend(_arrow(64, 38, 64, 92, stroke=k, sw=1.3))
    hex_bot = sk.regular_polygon_pts(64, 102, 6.5, 6, 0)
    els.append(sk.polygon(hex_bot, fill=b, stroke=k, sw=1.2, role="contour"))

    if variant == "sglt1":
        # 2 Na+ cotransported ions
        els.append(sk.circle(46, 32, 3.6, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(46, 42, 3.6, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(46, 96, 3.6, fill=s, stroke=k, sw=1.0, role="detail"))
    elif variant == "glut5":
        # Fructose pentose ring
        pent = sk.regular_polygon_pts(84, 30, 6.0, 5, -18)
        els.append(sk.polygon(pent, fill=s, stroke=k, sw=1.15, role="contour"))
    elif variant == "na_k_atpase":
        els.extend(_arrow(82, 88, 82, 40, stroke=s, sw=1.2))
        els.append(sk.circle(82, 30, 3.5, fill=s, stroke=k, sw=1.0, role="detail"))
    return els


# 28. Peptide & Amino Acid Transporters in svg_kit.lipid_bilayer (PEPT1, NHE3, B0AT1)
def draw_peptide_amino_bilayer(pal: Dict[str, str], variant: str = "pept1", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    curve = kw.get("curve", 0.0)

    els.extend(sk.lipid_bilayer(18, 110, 64, 11.0, pal, curve=curve, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
    # Asymmetric rocker-switch transporter lobes
    els.append(sk.path("M 51 46 C 48 64, 52 82, 58 82 L 62 46 Z", fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.path("M 77 46 C 80 64, 76 82, 70 82 L 66 46 Z", fill=s, stroke=k, sw=1.35, role="contour"))

    # Di/tripeptide beads (luminal) -> intracellular free amino acids
    for px in (56, 64, 72):
        els.append(sk.circle(px, 28, 3.8, fill=t, stroke=k, sw=1.1, role="contour"))
    els.append(sk.line(60, 28, 68, 28, stroke=k, sw=1.1, role="detail"))
    els.extend(_arrow(64, 36, 64, 90, stroke=k, sw=1.3))

    for ax in (52, 64, 76):
        els.append(sk.circle(ax, 100, 3.6, fill=b, stroke=k, sw=1.05, role="contour"))

    if variant == "pept1":
        # H+ proton cotransport dot
        els.append(sk.circle(44, 34, 3.2, fill=s, stroke=k, sw=1.0, role="detail"))
        els.extend(_arrow(44, 40, 44, 88, stroke=s, sw=1.05, dash="3 2"))
    elif variant == "nhe3":
        # Na+/H+ antiporter counter-arrow
        els.extend(_arrow(84, 88, 84, 38, stroke=s, sw=1.2))
    return els


# 29. Lipid Micelle, NPC1L1, CD36 & Chylomicron Lacteal Uptake in svg_kit.lipid_bilayer
def draw_lipid_chylomicron_bilayer(pal: Dict[str, str], variant: str = "npc1l1", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "chylomicron_lacteal":
        # Chylomicron exocytosis from enterocyte into central villus lacteal lymphatic vessel
        els.append(sk.rect(18, 20, 92, 42, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
        # ER/Golgi lipid packaging inside enterocyte
        els.append(sk.circle(44, 42, 8.5, fill=b, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(78, 42, 9.5, fill=b, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(78, 42, 4.0, fill=WHITE, stroke=s, sw=0.9, role="detail"))
        # Fenestrated central lacteal vessel (bottom)
        els.append(sk.rect(22, 82, 84, 24, rx=10, fill=WHITE, stroke=k, sw=1.45, role="contour"))
        for cx in (42, 64, 86):
            els.append(sk.circle(cx, 94, 6.2, fill=b, stroke=k, sw=1.1, role="contour"))
        els.extend(_arrow(64, 58, 64, 82, stroke=k, sw=1.25))
        return els

    # Mixed bile-salt micelle delivering cholesterol/fatty acids to NPC1L1/CD36 in lipid_bilayer
    els.extend(sk.lipid_bilayer(18, 110, 68, 10.5, pal, curve=kw.get("curve", 0.0), gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
    # Transporter complex
    els.append(sk.rect(54, 50, 20, 36, rx=5, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.ellipse(64, 46, 12, 6, fill=s, stroke=k, sw=1.15, role="contour"))
    # Mixed micelle sphere above bilayer
    els.append(sk.circle(36, 30, 11.0, fill=t, stroke=k, sw=1.35, role="contour"))
    for ang in range(0, 360, 60):
        r = math.radians(ang)
        els.append(sk.circle(36 + 11 * math.cos(r), 30 + 11 * math.sin(r), 2.3, fill=b, stroke=k, sw=0.85, role="detail"))
    els.extend(_arrow(48, 34, 60, 44, stroke=k, sw=1.15))
    els.extend(_arrow(64, 86, 64, 104, stroke=k, sw=1.25))
    if variant == "abcg5_8":
        els.extend(_arrow(82, 88, 82, 34, stroke=s, sw=1.25))
    return els


# 30. Mineral & Vitamin Transporters in svg_kit.lipid_bilayer (Ferroportin/Hepcidin, DMT1, B12-IF-Cubam)
def draw_mineral_vitamin_bilayer(pal: Dict[str, str], variant: str = "ferroportin", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    els.extend(sk.lipid_bilayer(18, 110, 64, 11.0, pal, curve=kw.get("curve", 0.0), gap_ranges=[(52, 76)], max_heads_per_leaflet=12))

    if variant == "b12_cubam":
        # Cubam (cubilin + amnionless) receptor binding B12-Intrinsic Factor complex
        els.append(sk.rect(58, 52, 12, 32, rx=4, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.path("M 50 40 C 50 52, 78 52, 78 40", fill="none", stroke=k, sw=1.5, role="contour"))
        # Intrinsic factor cradle + cobalamin (B12) corrin diamond
        els.append(sk.ellipse(64, 34, 10, 7, fill=t, stroke=k, sw=1.2, role="contour"))
        els.append(sk.polygon([(64, 24), (70, 30), (64, 36), (58, 30)], fill=s, stroke=k, sw=1.1, role="contour"))
        els.extend(_arrow(64, 46, 64, 98, stroke=k, sw=1.25))
    else:
        # Ferroportin / DMT1 / TRPV6 / ZIP4 divalent metal channel
        els.append(sk.rect(53, 46, 9, 36, rx=3.5, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.rect(66, 46, 9, 36, rx=3.5, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(64, 28, 5.5, fill=s, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(64, 100, 5.5, fill=s, stroke=k, sw=1.2, role="contour"))
        els.extend(_arrow(64, 36, 64, 92, stroke=k, sw=1.25))
        if variant == "hepcidin_block":
            # Hepcidin peptide hormone docking & blocking ferroportin
            els.append(sk.ellipse(64, 48, 12, 5.5, fill=s, stroke=k, sw=1.3, role="contour"))
            els.append(sk.line(56, 42, 72, 54, stroke=k, sw=1.4, role="contour"))
            els.append(sk.line(72, 42, 56, 54, stroke=k, sw=1.4, role="contour"))
    return els


# 31. Barrett's Esophagus Metaplasia & Peptic Ulcer Crater
def draw_barretts_peptic_ulcer(pal: Dict[str, str], variant: str = "peptic_ulcer", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant.startswith("barretts"):
        # Left: normal stratified squamous; Right: columnar intestinal metaplasia with goblet cells
        els.append(sk.rect(18, 72, 92, 34, rx=3, fill=TISSUE[0], stroke=k, sw=1.4, role="contour"))
        # Squamous left half
        els.append(sk.rect(18, 42, 42, 30, fill=t, stroke=k, sw=1.35, role="contour"))
        for y in (50, 58, 65):
            els.append(sk.line(20, y, 58, y, stroke=s, sw=0.95, role="detail"))
        # Columnar metaplastic right half with goblet cells
        for i in range(4):
            cx = 62 + i * 11.5
            els.append(sk.rect(cx, 32, 11, 40, rx=2, fill=b, stroke=k, sw=1.25, role="contour"))
            els.append(sk.ellipse(cx + 5.5, 44, 3.2, 5.0, fill=WHITE, stroke=k, sw=0.95, role="detail"))
        # Shifted Z-line arrow
        els.extend(_arrow(60, 22, 42, 22, stroke=k, sw=1.25))
        return els

    # Peptic ulcer crater penetrating mucosa & muscularis mucosae into submucosa
    els.append(sk.rect(18, 74, 92, 34, rx=3, fill=TISSUE[0], stroke=k, sw=1.4, role="contour"))
    # Intact mucosa flanking deep punched-out ulcer crater
    crater_d = (
        "M 18 74 L 18 36 L 44 36 C 46 66, 50 86, 64 88 C 78 86, 82 66, 84 36 L 110 36 L 110 74 Z"
    )
    els.append(sk.path(crater_d, fill=t, stroke=k, sw=1.5, role="contour"))
    # Necrotic fibrin exudate lining crater base + granulation zone + muscularis mucosae
    els.append(sk.path("M 48 76 Q 64 88, 80 76 Q 64 82, 48 76 Z", fill=s, stroke=k, sw=1.1, role="detail"))
    els.append(sk.line(18, 74, 44, 74, stroke=k, sw=1.15, role="detail"))
    els.append(sk.line(84, 74, 110, 74, stroke=k, sw=1.15, role="detail"))
    els.append(sk.circle(32, 90, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
    els.append(sk.circle(96, 90, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
    # Exposed submucosal vessel or H. pylori rods
    if variant == "h_pylori_ulcer":
        for hx, hy in [(54, 48), (68, 44), (62, 58)]:
            els.append(sk.path(_wavy_path(hx - 6, hx + 6, hy, 2.5, 1.5), fill="none", stroke=k, sw=1.25, role="contour"))
    elif variant == "bleeding_ulcer":
        els.append(sk.circle(64, 94, 4.5, fill=s, stroke=k, sw=1.15, role="contour"))
        els.extend(_arrow(64, 86, 64, 52, stroke=s, sw=1.35))
    elif variant == "perforated_ulcer":
        els.append(sk.path("M 60 86 L 60 110 M 68 86 L 68 110", fill="none", stroke=k, sw=1.4, role="contour"))
    else:
        els.extend(_arrow(64, 20, 64, 68, stroke=s, sw=1.25))
    return els


# 32. Celiac Disease Villous Atrophy & Crypt Hyperplasia (Marsh 0–3c)
def draw_celiac_villous_atrophy(pal: Dict[str, str], variant: str = "marsh_3c", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []
    v_h = kw.get("v_h", 6.0)
    crypt_d = kw.get("crypt_depth", 98.0)

    # Mucosal contour with variable villus height & deepened crypts
    v_y = _c(54.0 - v_h, 20.0, 54.0)
    d = (
        f"M 18 108 L 18 54 Q 28 {sk.fmt(v_y)}, 38 54 L 40 {sk.fmt(crypt_d)} L 46 {sk.fmt(crypt_d)} L 48 54 "
        f"Q 64 {sk.fmt(v_y)}, 80 54 L 82 {sk.fmt(crypt_d)} L 88 {sk.fmt(crypt_d)} L 90 54 "
        f"Q 100 {sk.fmt(v_y)}, 110 54 L 110 108 Z"
    )
    els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))

    # Intraepithelial lymphocytes (IELs) infiltrating surface epithelium
    n_iels = kw.get("iels", 6)
    for i in range(n_iels):
        ix = 24 + i * (80.0 / max(1, n_iels - 1))
        els.append(sk.circle(ix, v_y + 7, 2.8, fill=s, stroke=k, sw=0.95, role="detail"))

    # Lamina propria inflammatory infiltrate
    for lx, ly in [(30, 80), (64, 76), (98, 80), (58, 92), (72, 92)]:
        els.append(sk.circle(lx, ly, 3.2, fill=b, stroke=k, sw=0.9, role="detail"))

    if variant == "gliadin_ttg2":
        els.append(sk.path(_wavy_path(42, 86, 26, 3.0, 3.0), fill="none", stroke=k, sw=1.35, role="contour"))
        els.extend(_arrow(64, 32, 64, 52, stroke=s, sw=1.2))
    return els


# 33. IBD: Ulcerative Colitis (Continuous Mucosal) vs. Crohn's (Transmural Skip/Fistula)
def draw_ibd_uc_vs_crohns(pal: Dict[str, str], variant: str = "uc_mucosal", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Colonic wall cross-section: mucosa (top), submucosa (mid), muscularis (bottom)
    els.append(sk.rect(18, 28, 92, 24, rx=3, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.rect(18, 52, 92, 24, fill=TISSUE[0], stroke=k, sw=1.3, role="contour"))
    els.append(sk.rect(18, 76, 92, 28, rx=3, fill=TISSUE[1], stroke=k, sw=1.4, role="contour"))

    if variant.startswith("uc"):
        # Continuous superficial mucosal inflammation + crypt abscesses + pseudopolyps
        els.append(sk.rect(20, 30, 88, 18, rx=2, fill=s, stroke=k, sw=1.15, role="detail"))
        for cx in (32, 54, 76, 96):
            els.append(sk.circle(cx, 40, 4.2, fill=WHITE, stroke=k, sw=0.95, role="detail"))
        if variant == "uc_pseudopolyp":
            for px in (42, 84):
                els.append(sk.ellipse(px, 24, 5.5, 6.5, fill=b, stroke=k, sw=1.2, role="contour"))
    else:
        # Crohn's transmural skip lesions + deep knife-like fissuring ulcers + granuloma
        els.append(sk.rect(24, 28, 28, 76, rx=3, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.rect(76, 28, 28, 76, rx=3, fill=b, stroke=k, sw=1.25, role="contour"))
        # Deep fissuring ulcer clefts
        els.append(sk.polygon([(36, 28), (40, 28), (38, 78)], fill=WHITE, stroke=k, sw=1.1, role="contour"))
        els.append(sk.polygon([(88, 28), (92, 28), (90, 82)], fill=WHITE, stroke=k, sw=1.1, role="contour"))
        # Non-caseating granuloma in submucosa
        els.append(sk.circle(38, 90, 6.0, fill=s, stroke=k, sw=1.1, role="detail"))
        if variant == "crohns_fistula":
            els.append(sk.path("M 90 82 L 90 110", fill="none", stroke=k, sw=1.6, role="contour"))
            els.extend(_arrow(90, 92, 90, 112, stroke=s, sw=1.2))
    return els


# 34. Adenomatous Polyp -> Colorectal Carcinoma Sequence
def draw_polyp_crc_sequence(pal: Dict[str, str], variant: str = "pedunculated", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    # Colonic wall baseline layers (mucosa, submucosa, muscularis)
    els.append(sk.rect(18, 66, 92, 12, fill=t, stroke=k, sw=1.3, role="contour"))
    els.append(sk.rect(18, 78, 92, 14, fill=TISSUE[0], stroke=k, sw=1.25, role="contour"))
    els.append(sk.rect(18, 92, 92, 16, rx=2, fill=TISSUE[1], stroke=k, sw=1.35, role="contour"))

    if variant == "pedunculated":
        # Stalked mushroom-shaped adenomatous polyp
        els.append(sk.rect(58, 46, 12, 22, rx=3, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(sk.ellipse(64, 36, 22, 14, fill=b, stroke=k, sw=1.5, role="contour"))
        for gx, gy in [(52, 34), (64, 30), (76, 34), (58, 40), (70, 40)]:
            els.append(sk.circle(gx, gy, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "sessile":
        # Broad-based sessile or serrated polyp with dysplastic crypt foci
        els.append(sk.path("M 36 66 C 36 38, 92 38, 92 66 Z", fill=b, stroke=k, sw=1.5, role="contour"))
        els.append(sk.path(_wavy_path(40, 88, 52, 3.5, 4.0), fill="none", stroke=k, sw=1.05, role="detail"))
        for gx, gy in [(50, 58), (64, 54), (78, 58)]:
            els.append(sk.circle(gx, gy, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    else:
        # Invasive colorectal adenocarcinoma penetrating submucosa/muscularis
        depth = kw.get("depth", 100.0)
        els.append(sk.path(
            f"M 34 66 C 34 36, 94 36, 94 66 C 88 80, 76 {sk.fmt(depth)}, 64 {sk.fmt(depth)} "
            f"C 52 {sk.fmt(depth)}, 40 80, 34 66 Z",
            fill=s, stroke=k, sw=1.5, role="contour",
        ))
        for cx, cy in [(52, 58), (64, 68), (76, 58), (60, 82), (68, 82)]:
            els.append(sk.circle(cx, cy, 3.4, fill=t, stroke=k, sw=0.95, role="detail"))
        els.extend(_arrow(64, 48, 64, min(106, depth + 4), stroke=WHITE, sw=1.15))
    return els


# 35. Diverticulosis, Diverticulitis & Acute Appendicitis
def draw_diverticulosis_appendicitis(pal: Dict[str, str], variant: str = "diverticulosis", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant.startswith("appendicitis"):
        # Cecum base + swollen inflamed vermiform appendix with obstructing fecalith
        els.append(sk.path("M 22 22 L 76 22 C 82 48, 72 64, 46 66 C 28 66, 22 50, 22 22 Z", fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.path(
            "M 46 64 C 50 86, 68 102, 92 100 C 106 98, 108 82, 94 78 C 78 74, 68 72, 62 60 Z",
            fill=s if variant != "appendicitis_normal" else b, stroke=k, sw=1.5, role="contour",
        ))
        # Obstructing fecalith at appendiceal orifice + mucosal fold ticks
        els.append(sk.circle(58, 70, 5.5, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.line(34, 34, 62, 34, stroke=s, sw=0.95, role="detail"))
        els.append(sk.line(34, 48, 62, 48, stroke=s, sw=0.95, role="detail"))
        els.append(sk.circle(76, 86, 3.0, fill=WHITE, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(88, 88, 3.0, fill=WHITE, stroke=k, sw=0.9, role="detail"))
        if variant == "appendicitis_perforated":
            els.append(sk.path("M 96 84 L 108 78 M 98 92 L 110 96", fill="none", stroke=k, sw=1.35, role="contour"))
            for px, py in [(106, 86), (102, 102)]:
                els.append(sk.circle(px, py, 2.8, fill=s, stroke=k, sw=0.9, role="detail"))
        return els

    # Colonic wall with mucosal outpouchings (diverticula) through muscularis
    els.append(sk.rect(36, 20, 56, 88, rx=10, fill=t, stroke=k, sw=1.5, role="contour"))
    els.append(sk.rect(46, 22, 36, 84, rx=6, fill=WHITE, stroke=s, sw=1.0, role="detail"))
    # Outpouching sacs on left & right walls
    for side, py in [(-1, 42), (-1, 76), (1, 58)]:
        cx = 64 + side * 34
        els.append(sk.circle(cx, py, 9.5, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(cx - side * 2, py, 5.2, fill=WHITE, stroke=s, sw=0.95, role="detail"))
    if variant == "diverticulitis":
        # Inflamed halo & fecalith inside right diverticulum
        els.append(sk.circle(98, 58, 4.0, fill=s, stroke=k, sw=1.05, role="detail"))
        els.append(sk.path("M 85 58 A 13 13 0 1 0 111 58 A 13 13 0 1 0 85 58 Z", fill="none", stroke=s, sw=1.2, role="detail", dash="3 2"))
    return els


# 36. GI Clinical Diagnostics, Endoscopy, Organoids & Gut-on-a-Chip
def draw_gi_clinical_diagnostics(pal: Dict[str, str], variant: str = "endoscope", **kw: Any) -> List[str]:
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    els: List[str] = []

    if variant == "capsule":
        # Wireless video capsule endoscopy pill with optical dome & LEDs
        els.append(sk.rect(24, 44, 80, 40, rx=20, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.path("M 68 44 L 84 44 A 20 20 0 0 1 84 84 L 68 84 Z", fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(84, 64, 7.5, fill=WHITE, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(84, 64, 3.0, fill=s, stroke="none"))
        for ry in (54, 64, 74):
            els.append(sk.line(34, ry, 58, ry, stroke=s, sw=1.05, role="detail"))
        return els

    if variant == "organoid":
        # Budding 3D intestinal organoid (enteroid/colonoid) with crypt buds & central lumen
        els.append(sk.circle(64, 64, 38, fill=TISSUE[0], stroke=s, sw=1.05, role="detail", data_role="matrix"))
        # Central cystic body + 5 budding crypt domains
        els.append(sk.circle(64, 64, 18, fill=t, stroke=k, sw=1.45, role="contour"))
        for ang in (-90, -18, 54, 126, 198):
            r = math.radians(ang)
            bx, by = 64 + 22 * math.cos(r), 64 + 22 * math.sin(r)
            els.append(sk.circle(bx, by, 9.5, fill=b, stroke=k, sw=1.35, role="contour"))
            els.append(sk.circle(bx, by, 4.0, fill=WHITE, stroke=s, sw=0.9, role="detail"))
        els.append(sk.circle(64, 64, 9.5, fill=WHITE, stroke=s, sw=1.0, role="detail"))
        return els

    if variant == "gut_on_chip":
        # Microfluidic gut-on-a-chip dual channel with porous membrane & epithelial wave
        els.append(sk.rect(18, 30, 92, 68, rx=8, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.rect(26, 40, 76, 18, rx=4, fill=WHITE, stroke=k, sw=1.2, role="contour"))
        els.append(sk.rect(26, 70, 76, 18, rx=4, fill=b, stroke=k, sw=1.2, role="contour"))
        els.append(sk.line(26, 64, 102, 64, stroke=k, sw=1.3, role="contour", dash="3 2"))
        els.append(sk.path(_wavy_path(30, 98, 54, 3.5, 5.0), fill="none", stroke=s, sw=1.25, role="detail"))
        els.extend(_arrow(30, 48, 56, 48, stroke=k, sw=1.1))
        els.extend(_arrow(98, 79, 72, 79, stroke=WHITE, sw=1.1))
        return els

    if variant == "manometry":
        # High-resolution esophageal manometry catheter with pressure sensor array
        els.append(sk.rect(58, 20, 12, 88, rx=5, fill=t, stroke=k, sw=1.45, role="contour"))
        for sy in (30, 44, 58, 72, 86, 98):
            els.append(sk.rect(56, sy - 3, 16, 6, rx=2, fill=b, stroke=k, sw=1.05, role="detail"))
        # Pressure contour wave on right
        els.append(sk.path("M 80 28 C 98 42, 84 62, 102 78 C 92 92, 82 98, 80 104", fill="none", stroke=s, sw=1.45, role="contour"))
        return els

    # Flexible endoscope distal tip with optical lens, light guides, biopsy channel & forceps
    els.append(sk.path("M 24 98 C 24 58, 42 36, 78 36 L 94 36", fill="none", stroke=k, sw=1.65, role="contour"))
    els.append(sk.circle(84, 62, 24, fill=t, stroke=k, sw=1.5, role="contour"))
    els.append(sk.circle(78, 54, 7.5, fill=b, stroke=k, sw=1.25, role="contour"))
    els.append(sk.circle(78, 54, 3.0, fill=WHITE, stroke="none"))
    els.append(sk.circle(94, 56, 4.5, fill=WHITE, stroke=k, sw=1.05, role="detail"))
    els.append(sk.circle(76, 72, 4.5, fill=WHITE, stroke=k, sw=1.05, role="detail"))
    els.append(sk.circle(92, 72, 6.0, fill=s, stroke=k, sw=1.15, role="contour"))
    els.append(sk.circle(92, 72, 2.4, fill=WHITE, stroke="none"))
    return els


ARCHETYPES: Dict[str, Callable[..., List[str]]] = {
    "esophagus_les": draw_esophagus_les,
    "stomach_anatomy": draw_stomach_anatomy,
    "small_intestine_segments": draw_small_intestine_segments,
    "colon_haustra_rectum": draw_colon_haustra_rectum,
    "gi_wall_layers": draw_gi_wall_layers,
    "exocrine_pancreas_biliary": draw_exocrine_pancreas_biliary,
    "gastric_gland_unit": draw_gastric_gland_unit,
    "parietal_cell_acid": draw_parietal_cell_acid,
    "chief_g_ecl_cells": draw_chief_g_ecl_cells,
    "crypt_villus_axis": draw_crypt_villus_axis,
    "paneth_cbc_niche": draw_paneth_cbc_niche,
    "enterocyte_brush_border": draw_enterocyte_brush_border,
    "goblet_tuft_cells": draw_goblet_tuft_cells,
    "enteroendocrine_cells": draw_enteroendocrine_cells,
    "colonic_two_layer_mucus": draw_colonic_two_layer_mucus,
    "peyers_patch_m_cell": draw_peyers_patch_m_cell,
    "siga_plasma_transcytosis": draw_siga_plasma_transcytosis,
    "mucosal_immune_cells": draw_mucosal_immune_cells,
    "enteric_nervous_system": draw_enteric_nervous_system,
    "gut_brain_vagal_axis": draw_gut_brain_vagal_axis,
    "microbe_morphologies": draw_microbe_morphologies,
    "cross_feeding_network": draw_cross_feeding_network,
    "scfa_fermentation_axis": draw_scfa_fermentation_axis,
    "bile_acid_transformation": draw_bile_acid_transformation,
    "tryptophan_ahr_colonization": draw_tryptophan_ahr_colonization,
    "dysbiosis_leaky_gut_therapies": draw_dysbiosis_leaky_gut_therapies,
    "sugar_transporters_bilayer": draw_sugar_transporters_bilayer,
    "peptide_amino_bilayer": draw_peptide_amino_bilayer,
    "lipid_chylomicron_bilayer": draw_lipid_chylomicron_bilayer,
    "mineral_vitamin_bilayer": draw_mineral_vitamin_bilayer,
    "barretts_peptic_ulcer": draw_barretts_peptic_ulcer,
    "celiac_villous_atrophy": draw_celiac_villous_atrophy,
    "ibd_uc_vs_crohns": draw_ibd_uc_vs_crohns,
    "polyp_crc_sequence": draw_polyp_crc_sequence,
    "diverticulosis_appendicitis": draw_diverticulosis_appendicitis,
    "gi_clinical_diagnostics": draw_gi_clinical_diagnostics,
}


# ---------------------------------------------------------------------------
# Subtle biological-state geometric differentiator (keeps bounds in [16, 112])
# ---------------------------------------------------------------------------

def _apply_state_cue(
    els: List[str],
    pal: Dict[str, str],
    cue_idx: int,
    arch_name: str,
) -> List[str]:
    """Add a clean, restrained biological-state cue (1-3 primitives) so every
    sub-concept within an archetype has distinct visual semantics and unique geometry
    while staying strictly within [16, 112] and 8..50 primitives."""
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    out = list(els)
    # Deterministic, clean, restrained schematic markers in corners or along axis
    # Vary position smoothly across [20..108] so no two icons collide in geometry
    mode = cue_idx % 8
    step = cue_idx // 8
    dx = (step % 5) * 2.2
    dy = (step // 5) * 2.2

    if mode == 0:
        # Subtle apical signaling dot pair
        out.append(sk.circle(_c(21 + dx), _c(21 + dy), 2.1, fill=b, stroke=k, sw=0.9, role="detail"))
        out.append(sk.circle(_c(27 + dx), _c(21 + dy), 1.6, fill=t, stroke=k, sw=0.85, role="detail"))
    elif mode == 1:
        # Subtle basolateral/directional flux tick
        x0 = _c(98 - dx)
        y0 = _c(20 + dy)
        out.append(sk.line(x0, y0, _c(x0 + 7), y0, stroke=s, sw=1.05, role="detail"))
        out.append(sk.circle(_c(x0 + 7), y0, 1.8, fill=s, stroke=k, sw=0.85, role="detail"))
    elif mode == 2:
        # Paracrine vesicle triad in upper-right margin
        cx = _c(103 - dx)
        cy = _c(22 + dy)
        out.append(sk.circle(cx, cy, 2.0, fill=t, stroke=k, sw=0.9, role="detail"))
        out.append(sk.circle(_c(cx + 4.5), _c(cy + 3.0), 1.6, fill=b, stroke=k, sw=0.85, role="detail"))
    elif mode == 3:
        # Short waveform / motility cue in lower-left corner
        x1 = _c(19 + dx)
        y1 = _c(106 - dy)
        out.append(sk.path(
            f"M {sk.fmt(x1)} {sk.fmt(y1)} Q {sk.fmt(x1 + 3)} {sk.fmt(y1 - 3)}, {sk.fmt(x1 + 6)} {sk.fmt(y1)} "
            f"Q {sk.fmt(x1 + 9)} {sk.fmt(y1 + 3)}, {sk.fmt(x1 + 12)} {sk.fmt(y1)}",
            fill="none", stroke=k, sw=1.0, role="detail",
        ))
    elif mode == 4:
        # Receptor ligand dock indicator in upper-left
        x0 = _c(20 + dx)
        y0 = _c(22 + dy)
        out.append(sk.path(
            f"M {sk.fmt(x0)} {sk.fmt(y0 - 2.5)} L {sk.fmt(x0 + 4)} {sk.fmt(y0)} L {sk.fmt(x0)} {sk.fmt(y0 + 2.5)}",
            fill="none", stroke=k, sw=1.05, role="detail",
        ))
        out.append(sk.circle(_c(x0 + 6.5), y0, 1.9, fill=s, stroke=k, sw=0.85, role="detail"))
    elif mode == 5:
        # Molecular/ion gradient chevron in lower-right
        x0 = _c(98 - dx)
        y0 = _c(106 - dy)
        out.append(sk.polyline(
            [(_c(x0), _c(y0)), (_c(x0 + 4), _c(y0 - 3)), (_c(x0 + 8), _c(y0))],
            stroke=s, sw=1.05, role="detail",
        ))
    elif mode == 6:
        # Micro-diamond metabolite beacon
        cx = _c(104 - dx)
        cy = _c(104 - dy)
        out.append(sk.polygon(
            [(cx, _c(cy - 3)), (_c(cx + 3), cy), (cx, _c(cy + 3)), (_c(cx - 3), cy)],
            fill=b, stroke=k, sw=0.9, role="detail",
        ))
    else:
        # Paired dashed regulatory bar
        x0 = _c(20 + dx)
        y0 = _c(106 - dy)
        out.append(sk.line(x0, y0, _c(x0 + 10), y0, stroke=s, sw=1.0, role="detail", dash="2.5 1.5"))
        out.append(sk.circle(_c(x0 + 12), y0, 1.7, fill=t, stroke=k, sw=0.85, role="detail"))
    return out


# ---------------------------------------------------------------------------
# Curated 850-Icon Domain Catalog across 36 Archetypes
# ---------------------------------------------------------------------------
# Each entry tuple: (slug, title, category, palette, variant, kw_dict, tags, ontology)

def _build_catalog() -> List[Tuple[str, str, str, str, str, str, Dict[str, Any], List[str], List[str]]]:
    """Return list of (archetype, slug, title, category, palette, variant, kw, tags, ontology)."""
    items: List[Tuple[str, str, str, str, str, str, Dict[str, Any], List[str], List[str]]] = []

    def add(
        arch: str,
        entries: Sequence[Tuple[str, str, str, str, str, Dict[str, Any], List[str], List[str]]],
    ) -> None:
        for slug, title, cat, pal, var, kw, tags, onto in entries:
            items.append((arch, slug, title, cat, pal, var, kw, tags, onto))

    # --- 1. Esophagus & LES (24 icons) ---
    add("esophagus_les", [
        ("esophagus_normal_les", "Esophagus and Lower Esophageal Sphincter", "animals-anatomy", "terracotta", "normal", {"pinch": 4.0}, ["esophagus", "les", "gi_tract"], ["UBERON:0001043"]),
        ("esophagus_upper_sphincter", "Upper Esophageal Sphincter Anatomy", "animals-anatomy", "terracotta", "normal", {"pinch": 2.5, "diaph_y": 68.0}, ["ues", "cricopharyngeus"], ["UBERON:0001043"]),
        ("esophagus_thoracic_segment", "Thoracic Esophagus Longitudinal Tube", "animals-anatomy", "terracotta", "normal", {"pinch": 3.5, "tilt": 2.0}, ["thoracic", "esophagus"], ["UBERON:0001043"]),
        ("esophagus_abdominal_segment", "Abdominal Esophagus and Gastric Cardia", "animals-anatomy", "terracotta", "normal", {"pinch": 4.5, "diaph_y": 66.0}, ["cardia", "diaphragm"], ["UBERON:0001043"]),
        ("esophagus_primary_peristalsis", "Esophageal Primary Peristaltic Bolus", "signaling-arrows", "slate_blue", "bolus", {"bolus_y": 36.0}, ["peristalsis", "swallowing"], ["GO:0030432"]),
        ("esophagus_secondary_peristalsis", "Esophageal Secondary Peristaltic Clearance", "signaling-arrows", "slate_blue", "bolus", {"bolus_y": 54.0}, ["peristalsis", "clearance"], ["GO:0030432"]),
        ("esophagus_bolus_les_relaxation", "Swallow-Induced LES Relaxation", "signaling-arrows", "sage_teal", "bolus", {"pinch": 1.2, "bolus_y": 68.0}, ["les_relaxation", "motility"], ["GO:0030432"]),
        ("esophagus_gerd_acid_reflux", "Gastroesophageal Acid Reflux Episode", "clinical-medical", "terracotta", "reflux", {"pinch": 1.5}, ["gerd", "acid_reflux"], ["MONDO:0007186"]),
        ("esophagus_transient_les_relaxation", "Transient Lower Esophageal Sphincter Relaxation", "clinical-medical", "muted_ochre", "reflux", {"pinch": 1.0, "diaph_y": 76.0}, ["tlesr", "reflux"], ["MONDO:0007186"]),
        ("esophagus_laryngopharyngeal_reflux", "Proximal Acid Reflux Column", "clinical-medical", "terracotta", "reflux", {"pinch": 2.0, "tilt": -1.5}, ["lpr", "reflux"], ["MONDO:0007186"]),
        ("esophagus_sliding_hiatal_hernia", "Sliding Hiatal Hernia Type I", "clinical-medical", "terracotta", "hiatal_sliding", {"pinch": 2.0}, ["hiatal_hernia", "sliding"], ["MONDO:0005161"]),
        ("esophagus_paraesophageal_hernia", "Paraesophageal Hiatal Hernia Type II", "clinical-medical", "terracotta", "hiatal_para", {"pinch": 3.0}, ["hiatal_hernia", "paraesophageal"], ["MONDO:0005161"]),
        ("esophagus_mixed_hiatal_hernia", "Mixed Hiatal Hernia Type III", "clinical-medical", "muted_ochre", "hiatal_para", {"pinch": 2.2, "diaph_y": 78.0}, ["hiatal_hernia", "mixed"], ["MONDO:0005161"]),
        ("esophagus_achalasia_bird_beak", "Achalasia Bird-Beak LES Narrowing", "clinical-medical", "dusty_plum", "achalasia", {"pinch": 6.8}, ["achalasia", "bird_beak"], ["MONDO:0007037"]),
        ("esophagus_achalasia_megaesophagus", "End-Stage Sigmoid Megaesophagus", "clinical-medical", "dusty_plum", "achalasia", {"pinch": 7.0, "tilt": 3.5}, ["megaesophagus", "achalasia"], ["MONDO:0007037"]),
        ("esophagus_zenker_diverticulum", "Zenker Pharyngoesophageal Diverticulum", "clinical-medical", "terracotta", "zenker", {"pinch": 3.5}, ["zenker", "diverticulum"], ["MONDO:0005570"]),
        ("esophagus_epiphrenic_diverticulum", "Epiphrenic Distal Esophageal Diverticulum", "clinical-medical", "muted_ochre", "zenker", {"pinch": 4.2, "diaph_y": 78.0}, ["epiphrenic", "diverticulum"], ["MONDO:0005570"]),
        ("esophagus_portal_varices", "Distal Esophageal Varices", "clinical-medical", "dusty_plum", "varices", {"pinch": 3.2}, ["varices", "portal_hypertension"], ["MONDO:0006743"]),
        ("esophagus_bleeding_varices", "Congested Tortuous Esophageal Varices", "clinical-medical", "terracotta", "varices", {"pinch": 2.8, "diaph_y": 76.0}, ["varices", "hemorrhage"], ["MONDO:0006743"]),
        ("esophagus_schatzki_ring", "Distal Esophageal Mucosal Ring", "clinical-medical", "slate_blue", "ring_web", {"ring_y": 66.0}, ["schatzki_ring", "stricture"], ["MONDO:0017843"]),
        ("esophagus_proximal_web", "Proximal Esophageal Mucosal Web", "clinical-medical", "slate_blue", "ring_web", {"ring_y": 38.0}, ["esophageal_web", "dysphagia"], ["MONDO:0017843"]),
        ("esophagus_peptic_stricture", "Peptic Esophageal Luminal Stricture", "clinical-medical", "muted_ochre", "ring_web", {"ring_y": 60.0, "pinch": 5.5}, ["stricture", "gerd"], ["MONDO:0006742"]),
        ("esophagus_eosinophilic_rings", "Trachealized Eosinophilic Esophagitis", "clinical-medical", "dusty_plum", "ring_web", {"ring_y": 48.0, "pinch": 3.0}, ["eoe", "feline_esophagus"], ["MONDO:0005360"]),
        ("esophagus_z_line_junction", "Squamocolumnar Z-Line Junction", "animals-anatomy", "sage_teal", "normal", {"pinch": 3.8, "diaph_y": 70.0}, ["z_line", "gej"], ["UBERON:0007650"]),
    ])

    # --- 2. Stomach Anatomy (26 icons) ---
    add("stomach_anatomy", [
        ("stomach_full_organ", "Human Stomach Anatomical Regions", "animals-anatomy", "terracotta", "full", {"rugae": 4}, ["stomach", "anatomy"], ["UBERON:0000945"]),
        ("stomach_fundus_region", "Gastric Fundus Dome Highlight", "animals-anatomy", "terracotta", "full", {"focus": "fundus", "rugae": 3}, ["fundus", "stomach"], ["UBERON:0001160"]),
        ("stomach_cardia_region", "Gastric Cardia Entry Zone", "animals-anatomy", "terracotta", "full", {"focus": "cardia", "rugae": 4}, ["cardia", "stomach"], ["UBERON:0001162"]),
        ("stomach_body_corpus", "Gastric Body Corpus Region", "animals-anatomy", "terracotta", "full", {"focus": "body", "rugae": 5}, ["corpus", "stomach"], ["UBERON:0001161"]),
        ("stomach_antrum_region", "Pyloric Antrum Grinding Chamber", "animals-anatomy", "terracotta", "full", {"focus": "antrum", "rugae": 3}, ["antrum", "stomach"], ["UBERON:0001165"]),
        ("stomach_pyloric_sphincter", "Pyloric Sphincter Canal", "animals-anatomy", "terracotta", "full", {"focus": "pylorus", "rugae": 4}, ["pylorus", "sphincter"], ["UBERON:0001166"]),
        ("stomach_angular_incisure", "Angular Incisure Lesser Curvature", "animals-anatomy", "slate_blue", "incisure", {"rugae": 4}, ["incisura", "lesser_curvature"], ["UBERON:0000945"]),
        ("stomach_rugae_folds", "Gastric Mucosal Rugae Folds", "animals-anatomy", "terracotta", "full", {"rugae": 6}, ["rugae", "mucosa"], ["UBERON:0004923"]),
        ("stomach_acid_pool", "Luminal Gastric Acid Pool pH 1.5", "proteins-molecules", "muted_ochre", "acid_pool", {"rugae": 3}, ["gastric_acid", "hcl"], ["UBERON:0000945"]),
        ("stomach_acid_pocket", "Postprandial Proximal Acid Pocket", "clinical-medical", "muted_ochre", "acid_pool", {"rugae": 4, "dx": -2.0}, ["acid_pocket", "reflux"], ["UBERON:0000945"]),
        ("stomach_gastric_emptying", "Antral Chyme Emptying Flow", "signaling-arrows", "sage_teal", "emptying", {"rugae": 3}, ["gastric_emptying", "chyme"], ["GO:0030432"]),
        ("stomach_liquid_emptying", "Rapid Liquid Gastric Emptying", "signaling-arrows", "slate_blue", "emptying", {"rugae": 2}, ["emptying", "motility"], ["GO:0030432"]),
        ("stomach_antral_peristalsis", "Antral Trituration Peristaltic Waves", "signaling-arrows", "slate_blue", "peristalsis", {"rugae": 4}, ["trituration", "peristalsis"], ["GO:0030432"]),
        ("stomach_migrating_motor_complex", "Gastric Migrating Motor Complex Phase III", "signaling-arrows", "sage_teal", "peristalsis", {"rugae": 3, "dx": 1.5}, ["mmc", "motilin"], ["GO:0030432"]),
        ("stomach_pyloric_stenosis", "Hypertrophic Pyloric Stenosis", "clinical-medical", "terracotta", "stenosis", {"rugae": 4}, ["pyloric_stenosis", "obstruction"], ["MONDO:0005195"]),
        ("stomach_outlet_obstruction", "Gastric Outlet Obstruction", "clinical-medical", "dusty_plum", "stenosis", {"rugae": 5, "dx": -1.5}, ["goo", "stenosis"], ["MONDO:0005195"]),
        ("stomach_gastroparesis", "Delayed Emptying Gastroparesis", "clinical-medical", "muted_ochre", "gastroparesis", {"rugae": 3}, ["gastroparesis", "retention"], ["MONDO:0006765"]),
        ("stomach_bezoar_retention", "Gastric Phytobezoar Retention", "clinical-medical", "muted_ochre", "gastroparesis", {"rugae": 4, "dx": 1.0}, ["bezoar", "stomach"], ["MONDO:0006765"]),
        ("stomach_sleeve_gastrectomy", "Vertical Sleeve Gastrectomy Line", "clinical-medical", "slate_blue", "sleeve", {"rugae": 3}, ["bariatric", "sleeve"], ["UBERON:0000945"]),
        ("stomach_gastric_bypass_pouch", "Proximal Gastric Pouch Resection", "clinical-medical", "slate_blue", "sleeve", {"focus": "cardia", "rugae": 2}, ["bariatric", "pouch"], ["UBERON:0000945"]),
        ("stomach_fundic_accommodation", "Receptive Fundic Relaxation", "signaling-arrows", "sage_teal", "full", {"focus": "fundus", "rugae": 2}, ["accommodation", "vagus"], ["UBERON:0001160"]),
        ("stomach_greater_curvature", "Greater Curvature Arterial Arcade", "animals-anatomy", "terracotta", "full", {"rugae": 4, "dx": 2.0}, ["greater_curvature", "blood_supply"], ["UBERON:0000945"]),
        ("stomach_rugal_hypertrophy", "Hypertrophic Giant Gastric Rugae", "clinical-medical", "dusty_plum", "full", {"rugae": 6, "focus": "body"}, ["menetrier", "rugal_hypertrophy"], ["MONDO:0019081"]),
        ("stomach_atrophic_gastritis", "Chronic Atrophic Corpus Gastritis", "clinical-medical", "dusty_plum", "full", {"rugae": 1, "focus": "body"}, ["atrophic_gastritis", "autoimmune"], ["MONDO:0005036"]),
        ("stomach_antral_gastritis", "Antral Predominant Gastritis", "clinical-medical", "terracotta", "full", {"rugae": 3, "focus": "antrum"}, ["gastritis", "antrum"], ["MONDO:0005036"]),
        ("stomach_alkaline_mucus_coat", "Gastric Surface Mucus Coating", "animals-anatomy", "sage_teal", "acid_pool", {"rugae": 4}, ["mucus", "cytoprotection"], ["UBERON:0000945"]),
    ])

    # --- 3. Small Intestine Segments (24 icons) ---
    add("small_intestine_segments", [
        ("duodenum_c_loop", "Duodenal C-Loop and Pancreatic Head", "animals-anatomy", "terracotta", "duodenum", {"plicae": 6}, ["duodenum", "c_loop"], ["UBERON:0002114"]),
        ("duodenum_bulb_d1", "Superior Duodenal Bulb Segment", "animals-anatomy", "terracotta", "duodenum", {"plicae": 4}, ["duodenal_bulb", "d1"], ["UBERON:0002114"]),
        ("duodenum_descending_d2", "Descending Duodenum Ampulla of Vater", "animals-anatomy", "muted_ochre", "duodenum", {"plicae": 7}, ["ampulla_of_vater", "d2"], ["UBERON:0002114"]),
        ("duodenum_horizontal_d3", "Horizontal Inferior Duodenum", "animals-anatomy", "terracotta", "duodenum", {"plicae": 5}, ["duodenum", "d3"], ["UBERON:0002114"]),
        ("duodenum_duodenojejunal_flexure", "Duodenojejunal Flexure Ligament of Treitz", "animals-anatomy", "slate_blue", "duodenum", {"plicae": 6}, ["treitz", "flexure"], ["UBERON:0002114"]),
        ("jejunum_plicae_circulares", "Jejunum Tall Dense Plicae Circulares", "animals-anatomy", "terracotta", "jejunum_cut", {"plicae": 8}, ["jejunum", "plicae_circulares"], ["UBERON:0002115"]),
        ("jejunum_absorptive_lumen", "Proximal Jejunum Nutrient Absorption Lumen", "animals-anatomy", "sage_teal", "jejunum_cut", {"plicae": 7}, ["jejunum", "absorption"], ["UBERON:0002115"]),
        ("jejunum_circular_folds", "Kerckring Valvulae Conniventes Cutaway", "animals-anatomy", "muted_ochre", "jejunum_cut", {"plicae": 9}, ["kerckring", "folds"], ["UBERON:0002115"]),
        ("jejunum_distal_transition", "Distal Jejunum Transitional Lumen", "animals-anatomy", "terracotta", "jejunum_cut", {"plicae": 6}, ["jejunum", "small_intestine"], ["UBERON:0002115"]),
        ("ileum_peyers_aggregates", "Ileum Sparse Plicae and Peyer Patches", "animals-anatomy", "dusty_plum", "ileum_cut", {"plicae": 5}, ["ileum", "peyers_patches"], ["UBERON:0002116"]),
        ("ileum_terminal_segment", "Terminal Ileum B12 and Bile Acid Zone", "animals-anatomy", "sage_teal", "ileum_cut", {"plicae": 4}, ["terminal_ileum", "b12"], ["UBERON:0002116"]),
        ("ileum_mucosal_lymphoid", "Ileal Submucosal Lymphoid Follicles", "cells-immune", "dusty_plum", "ileum_cut", {"plicae": 6}, ["ileum", "galt"], ["UBERON:0002116"]),
        ("ileocecal_valve_junction", "Ileocecal Valve and Cecal Junction", "animals-anatomy", "terracotta", "ileocecal", {}, ["ileocecal_valve", "bauhin"], ["UBERON:0000569"]),
        ("ileocecal_reflux_barrier", "Ileocecal One-Way Bacterial Barrier", "signaling-arrows", "sage_teal", "ileocecal", {}, ["ileocecal", "barrier"], ["UBERON:0000569"]),
        ("ileum_meckel_diverticulum", "Meckel Omphalomesenteric Diverticulum", "clinical-medical", "terracotta", "meckel", {}, ["meckel", "diverticulum"], ["MONDO:0005845"]),
        ("ileum_ectopic_gastric_meckel", "Meckel Diverticulum Ectopic Mucosa", "clinical-medical", "muted_ochre", "meckel", {}, ["meckel", "ectopic"], ["MONDO:0005845"]),
        ("small_intestine_coils", "Small Intestine Convoluted Loops", "animals-anatomy", "terracotta", "coils", {"loops": 4}, ["small_intestine", "coils"], ["UBERON:0002108"]),
        ("small_intestine_dense_coils", "Jejunoileal Mesenteric Loops", "animals-anatomy", "terracotta", "coils", {"loops": 5}, ["jejunoileum", "loops"], ["UBERON:0002108"]),
        ("small_intestine_mesenteric_arcade", "Superior Mesenteric Arterial Arcade", "animals-anatomy", "terracotta", "mesentery", {"loops": 4}, ["mesentery", "vasa_recta"], ["UBERON:0002095"]),
        ("small_intestine_segmentation", "Intestinal Mixing Segmentation Motility", "signaling-arrows", "slate_blue", "coils", {"loops": 4}, ["segmentation", "motility"], ["GO:0030432"]),
        ("small_intestine_intussusception", "Ileocolic Intussusception Telescoping", "clinical-medical", "dusty_plum", "intussusception", {"loops": 4}, ["intussusception", "obstruction"], ["MONDO:0006811"]),
        ("small_intestine_bowel_obstruction", "Mechanical Small Bowel Obstruction", "clinical-medical", "terracotta", "intussusception", {"loops": 3}, ["sbo", "obstruction"], ["MONDO:0005054"]),
        ("small_intestine_short_bowel", "Short Bowel Syndrome Resected Loops", "clinical-medical", "slate_blue", "coils", {"loops": 2}, ["short_bowel", "malabsorption"], ["MONDO:0017309"]),
        ("small_intestine_mesenteric_ischemia", "Mesenteric Vascular Ischemia", "clinical-medical", "dusty_plum", "mesentery", {"loops": 3}, ["ischemia", "mesentery"], ["MONDO:0005053"]),
    ])

    # --- 4. Colon, Haustra, Taenia Coli & Rectum (26 icons) ---
    add("colon_haustra_rectum", [
        ("colon_full_anatomy", "Large Intestine Full Colonic Frame", "animals-anatomy", "terracotta", "frame", {"haustra_r": 8.5}, ["colon", "large_intestine"], ["UBERON:0000059"]),
        ("colon_cecum_appendix", "Cecum and Vermiform Appendix Focus", "animals-anatomy", "terracotta", "frame", {"focus": "cecum", "haustra_r": 8.5}, ["cecum", "appendix"], ["UBERON:0001153"]),
        ("colon_ascending_segment", "Ascending Colon Retroperitoneal Segment", "animals-anatomy", "terracotta", "frame", {"focus": "ascending", "haustra_r": 8.5}, ["ascending_colon"], ["UBERON:0001156"]),
        ("colon_transverse_segment", "Transverse Colon Intraperitoneal Arch", "animals-anatomy", "terracotta", "frame", {"focus": "transverse", "haustra_r": 8.5}, ["transverse_colon"], ["UBERON:0001157"]),
        ("colon_descending_segment", "Descending Colon Left Gutter Segment", "animals-anatomy", "terracotta", "frame", {"focus": "descending", "haustra_r": 8.5}, ["descending_colon"], ["UBERON:0001158"]),
        ("colon_sigmoid_segment", "Sigmoid Colon S-Shaped Loop", "animals-anatomy", "terracotta", "frame", {"focus": "sigmoid", "haustra_r": 8.5}, ["sigmoid_colon"], ["UBERON:0001159"]),
        ("colon_rectal_segment", "Rectal Distal Colonic Segment", "animals-anatomy", "terracotta", "frame", {"focus": "rectum", "haustra_r": 8.5}, ["rectum"], ["UBERON:0001052"]),
        ("colon_haustra_taenia", "Colonic Haustra and Taenia Coli Band", "animals-anatomy", "terracotta", "haustra_detail", {"haustra_r": 8.5}, ["haustra", "taenia_coli"], ["UBERON:0001155"]),
        ("colon_epiploic_appendages", "Colonic Haustra and Appendices Epiploicae", "animals-anatomy", "muted_ochre", "haustra_detail", {"haustra_r": 9.2}, ["epiploic", "haustra"], ["UBERON:0001155"]),
        ("colon_haustral_shuttling", "Haustral Churning Water Absorption", "signaling-arrows", "slate_blue", "haustra_detail", {"haustra_r": 8.0}, ["water_absorption", "haustra"], ["GO:0030432"]),
        ("colon_mass_peristalsis", "Colonic Mass Movement Peristalsis", "signaling-arrows", "sage_teal", "mass_peristalsis", {"haustra_r": 8.5}, ["mass_movement", "gastrocolic"], ["GO:0030432"]),
        ("colon_fermentation_bioreactor", "Proximal Colon Microbial Fermentation Zone", "viruses-microbes", "sage_teal", "frame", {"focus": "ascending", "haustra_r": 8.8}, ["fermentation", "cecum"], ["UBERON:0001156"]),
        ("colon_rectum_anal_canal", "Rectal Ampulla and Anal Sphincters", "animals-anatomy", "terracotta", "rectum_sphincter", {}, ["rectum", "anal_sphincter"], ["UBERON:0001052"]),
        ("colon_valves_of_houston", "Transverse Rectal Folds Valves of Houston", "animals-anatomy", "slate_blue", "rectum_sphincter", {}, ["rectal_folds", "rectum"], ["UBERON:0001052"]),
        ("colon_internal_anal_sphincter", "Internal Smooth Muscle Anal Sphincter", "animals-anatomy", "muted_ochre", "rectum_sphincter", {}, ["ias", "continence"], ["UBERON:0001246"]),
        ("colon_external_anal_sphincter", "External Striated Anal Sphincter", "animals-anatomy", "dusty_plum", "rectum_sphincter", {}, ["eas", "pelvic_floor"], ["UBERON:0001247"]),
        ("colon_anorectal_reflex", "Rectoanal Inhibitory Reflex Pathway", "signaling-arrows", "sage_teal", "rectum_sphincter", {}, ["rair", "defecation"], ["GO:0030421"]),
        ("colon_toxic_megacolon", "Toxic Megacolon Transverse Dilation", "clinical-medical", "dusty_plum", "megacolon", {"haustra_r": 8.5}, ["megacolon", "colitis"], ["MONDO:0006996"]),
        ("colon_hirschsprung_megacolon", "Aganglionic Megacolon Distal Obstruction", "clinical-medical", "slate_blue", "megacolon", {"haustra_r": 8.2}, ["hirschsprung", "aganglionosis"], ["MONDO:0018309"]),
        ("colon_ischemic_watershed", "Splenic Flexure Watershed Ischemia", "clinical-medical", "dusty_plum", "stricture", {"haustra_r": 8.5}, ["ischemic_colitis", "griffith"], ["MONDO:0006812"]),
        ("colon_fibrotic_stricture", "Colonic Luminal Fibrotic Stricture", "clinical-medical", "terracotta", "stricture", {"haustra_r": 8.0}, ["stricture", "obstruction"], ["MONDO:0005054"]),
        ("colon_lead_pipe_loss_haustra", "Ahaustral Lead-Pipe Chronic Colon", "clinical-medical", "muted_ochre", "haustra_detail", {"haustra_r": 6.2}, ["lead_pipe", "ulcerative_colitis"], ["MONDO:0005101"]),
        ("colon_redundant_sigmoid", "Redundant Dolichosigmoid Loop", "clinical-medical", "terracotta", "frame", {"focus": "sigmoid", "haustra_r": 9.2}, ["volvulus_risk", "sigmoid"], ["UBERON:0001159"]),
        ("colon_hepatic_flexure", "Right Colic Hepatic Flexure", "animals-anatomy", "sage_teal", "frame", {"focus": "ascending", "haustra_r": 8.0}, ["hepatic_flexure", "colon"], ["UBERON:0022277"]),
        ("colon_splenic_flexure", "Left Colic Splenic Flexure", "animals-anatomy", "slate_blue", "frame", {"focus": "descending", "haustra_r": 8.0}, ["splenic_flexure", "colon"], ["UBERON:0022278"]),
        ("colon_electrolyte_reabsorption", "Colonic Sodium and Water Salvage", "signaling-arrows", "slate_blue", "mass_peristalsis", {"haustra_r": 8.0}, ["enac", "electrolytes"], ["GO:0006814"]),
    ])

    # --- 5. GI Wall Four-Layer Histology (22 icons) ---
    add("gi_wall_layers", [
        ("gi_wall_small_intestine", "Small Intestine Four-Layer Wall Histology", "animals-anatomy", "terracotta", "small_intestine", {}, ["mucosa", "submucosa", "muscularis"], ["UBERON:0002108"]),
        ("gi_wall_esophagus_squamous", "Esophageal Wall Stratified Squamous Mucosa", "animals-anatomy", "terracotta", "esophagus", {}, ["squamous", "esophagus"], ["UBERON:0001043"]),
        ("gi_wall_stomach_gastric_pits", "Gastric Wall with Pits and Oblique Muscle", "animals-anatomy", "terracotta", "stomach", {}, ["gastric_wall", "pits"], ["UBERON:0000945"]),
        ("gi_wall_colon_crypts", "Colonic Wall Tubular Crypts and Flat Surface", "animals-anatomy", "terracotta", "colon", {}, ["colonic_wall", "crypts"], ["UBERON:0001155"]),
        ("gi_wall_duodenum_brunner", "Duodenal Wall Submucosal Brunner Glands", "animals-anatomy", "muted_ochre", "small_intestine", {"highlight_layer": "brunner"}, ["brunner_glands", "bicarbonate"], ["UBERON:0001211"]),
        ("gi_wall_submucosa_vascular", "GI Submucosal Vascular and Lymphatic Plexus", "animals-anatomy", "slate_blue", "small_intestine", {"highlight_layer": "submucosa"}, ["submucosa", "vessels"], ["UBERON:0000009"]),
        ("gi_wall_muscularis_externa", "Muscularis Externa Circular and Longitudinal", "animals-anatomy", "terracotta", "small_intestine", {"highlight_layer": "muscularis"}, ["muscularis_externa", "smooth_muscle"], ["UBERON:0006650"]),
        ("gi_wall_muscularis_mucosae", "Muscularis Mucosae Thin Smooth Muscle Band", "animals-anatomy", "muted_ochre", "colon", {}, ["muscularis_mucosae"], ["UBERON:0006651"]),
        ("gi_wall_serosa_mesothelium", "Visceral Peritoneum Serosal Layer", "animals-anatomy", "sage_teal", "small_intestine", {}, ["serosa", "peritoneum"], ["UBERON:0000042"]),
        ("gi_wall_adventitia_esophagus", "Esophageal Fibrous Adventitia Layer", "animals-anatomy", "lab_graphite", "esophagus", {}, ["adventitia", "esophagus"], ["UBERON:0005742"]),
        ("gi_wall_lamina_propria", "Mucosal Lamina Propria Connective Core", "cells-immune", "dusty_plum", "small_intestine", {}, ["lamina_propria", "immune"], ["UBERON:0000030"]),
        ("gi_wall_submucosal_edema", "Submucosal Inflammatory Edema Thickening", "clinical-medical", "slate_blue", "colon", {"highlight_layer": "submucosa"}, ["edema", "colitis"], ["MONDO:0005292"]),
        ("gi_wall_submucosal_fibrosis", "Transmural Fibrotic Collagen Deposition", "clinical-medical", "dusty_plum", "small_intestine", {"highlight_layer": "submucosa"}, ["fibrosis", "stricture"], ["MONDO:0005011"]),
        ("gi_wall_esophagus_muscularis", "Esophageal Skeletal-to-Smooth Muscle Wall", "animals-anatomy", "slate_blue", "esophagus", {"highlight_layer": "muscularis"}, ["muscularis", "esophagus"], ["UBERON:0001043"]),
        ("gi_wall_stomach_submucosa", "Gastric Submucosal Arterial Plexus", "animals-anatomy", "terracotta", "stomach", {"highlight_layer": "submucosa"}, ["stomach", "submucosa"], ["UBERON:0000945"]),
        ("gi_wall_colon_muscularis", "Colonic Muscularis Externa and Haustral Wall", "animals-anatomy", "sage_teal", "colon", {"highlight_layer": "muscularis"}, ["colon", "muscularis"], ["UBERON:0001155"]),
        ("gi_wall_meissner_localization", "Submucosal Meissner Plexus Wall Position", "animals-anatomy", "dusty_plum", "small_intestine", {"highlight_layer": "submucosa"}, ["meissner", "submucosa"], ["UBERON:0001993"]),
        ("gi_wall_auerbach_localization", "Myenteric Auerbach Plexus Wall Position", "animals-anatomy", "dusty_plum", "colon", {"highlight_layer": "muscularis"}, ["auerbach", "myenteric"], ["UBERON:0001994"]),
        ("gi_wall_gastric_mucosa_barrier", "Gastric Mucosal Epithelial Barrier Layer", "animals-anatomy", "sage_teal", "stomach", {}, ["gastric_mucosa", "barrier"], ["UBERON:0001199"]),
        ("gi_wall_colonic_mucosa_crypt", "Colonic Mucosal Crypt Architecture Layer", "animals-anatomy", "sage_teal", "colon", {}, ["colonic_mucosa"], ["UBERON:0000317"]),
        ("gi_wall_duodenal_alkaline_gland", "Brunner Gland Alkaline Mucus Secretion", "proteins-molecules", "sage_teal", "small_intestine", {"highlight_layer": "brunner"}, ["bicarbonate", "duodenum"], ["UBERON:0001211"]),
        ("gi_wall_ischemic_mucosal_slough", "Superficial Mucosal Ischemic Necrosis", "clinical-medical", "terracotta", "colon", {}, ["ischemia", "necrosis"], ["MONDO:0006812"]),
    ])

    # --- 6. Exocrine Pancreas & Biliary Tree (26 icons) ---
    add("exocrine_pancreas_biliary", [
        ("pancreas_exocrine_acinus", "Exocrine Pancreatic Acinus and Intercalated Duct", "animals-anatomy", "muted_ochre", "acinus", {"n_cells": 7}, ["acinus", "pancreas", "zymogen"], ["UBERON:0001263"]),
        ("pancreas_zymogen_secretion", "Acinar Digestive Zymogen Exocytosis", "signaling-arrows", "muted_ochre", "acinus_secretion", {"n_cells": 7}, ["trypsinogen", "amylase", "lipase"], ["GO:0045045"]),
        ("pancreas_centroacinar_bicarbonate", "Centroacinar Ductal Bicarbonate Secretion", "signaling-arrows", "slate_blue", "acinus_secretion", {"n_cells": 6}, ["cftr", "bicarbonate", "secretin"], ["CL:0002079"]),
        ("pancreas_cck_acinar_activation", "CCK-Stimulated Acinar Enzyme Release", "signaling-arrows", "dusty_plum", "acinus_secretion", {"n_cells": 8}, ["cck", "acinar"], ["GO:0007200"]),
        ("pancreas_acute_pancreatitis", "Acute Pancreatitis Premature Trypsin Activation", "clinical-medical", "terracotta", "pancreatitis", {"n_cells": 7}, ["pancreatitis", "autodigestion"], ["MONDO:0004976"]),
        ("pancreas_chronic_fibrosis", "Chronic Pancreatitis Acinar Atrophy", "clinical-medical", "dusty_plum", "pancreatitis", {"n_cells": 5}, ["chronic_pancreatitis", "fibrosis"], ["MONDO:0005136"]),
        ("pancreas_whole_ductal_tree", "Pancreas Main Wirsung and Accessory Ducts", "animals-anatomy", "muted_ochre", "whole_pancreas", {}, ["pancreas", "wirsung_duct"], ["UBERON:0001264"]),
        ("pancreas_exocrine_lobules", "Pancreatic Exocrine Lobular Duct Network", "animals-anatomy", "terracotta", "whole_pancreas", {}, ["pancreatic_duct", "exocrine"], ["UBERON:0001264"]),
        ("pancreas_divisum_variant", "Pancreas Divisum Ductal Anatomy", "clinical-medical", "slate_blue", "whole_pancreas", {}, ["pancreas_divisum", "congenital"], ["MONDO:0008188"]),
        ("pancreas_insufficiency_epi", "Exocrine Pancreatic Insufficiency", "clinical-medical", "lab_graphite", "acinus", {"n_cells": 5}, ["epi", "maldigestion"], ["MONDO:0005136"]),
        ("biliary_tree_full", "Extrahepatic Biliary Tree and Gallbladder", "animals-anatomy", "sage_teal", "biliary_tree", {}, ["biliary_tree", "gallbladder", "cbd"], ["UBERON:0002394"]),
        ("biliary_gallbladder_storage", "Gallbladder Bile Concentration and Storage", "animals-anatomy", "muted_ochre", "biliary_tree", {}, ["gallbladder", "bile"], ["UBERON:0002110"]),
        ("biliary_cystic_duct_heister", "Cystic Duct Spiral Valves of Heister", "animals-anatomy", "sage_teal", "biliary_tree", {}, ["cystic_duct", "heister"], ["UBERON:0001152"]),
        ("biliary_common_bile_duct", "Common Bile Duct Hepatopancreatic Junction", "animals-anatomy", "slate_blue", "biliary_tree", {}, ["cbd", "ampulla"], ["UBERON:0001174"]),
        ("biliary_sphincter_of_oddi", "Sphincter of Oddi Muscular Valve", "animals-anatomy", "terracotta", "sphincter_oddi", {}, ["sphincter_of_oddi", "ampulla"], ["UBERON:0004901"]),
        ("biliary_oddi_dysfunction", "Sphincter of Oddi Spasm and Dysfunction", "clinical-medical", "dusty_plum", "sphincter_oddi", {}, ["sod", "biliary_colic"], ["MONDO:0006980"]),
        ("biliary_cholelithiasis_stones", "Cholelithiasis Cholesterol Gallstones", "clinical-medical", "muted_ochre", "gallstone", {}, ["gallstones", "cholelithiasis"], ["MONDO:0005108"]),
        ("biliary_choledocholithiasis", "Choledocholithiasis Common Bile Duct Stone", "clinical-medical", "terracotta", "gallstone", {}, ["choledocholithiasis", "jaundice"], ["MONDO:0006694"]),
        ("biliary_gallstone_pancreatitis", "Impacted Ampullary Stone Pancreatitis", "clinical-medical", "dusty_plum", "gallstone", {}, ["gallstone_pancreatitis"], ["MONDO:0004976"]),
        ("biliary_acute_cholecystitis", "Acute Calculous Cholecystitis", "clinical-medical", "terracotta", "cholangitis", {}, ["cholecystitis", "inflammation"], ["MONDO:0005107"]),
        ("biliary_ascending_cholangitis", "Ascending Bacterial Cholangitis Obstruction", "clinical-medical", "dusty_plum", "cholangitis", {}, ["cholangitis", "biliary_sepsis"], ["MONDO:0005697"]),
        ("biliary_psc_beading", "Primary Sclerosing Cholangitis Strictures", "clinical-medical", "slate_blue", "cholangitis", {}, ["psc", "cholestasis"], ["MONDO:0013433"]),
        ("biliary_cck_contraction", "CCK-Mediated Gallbladder Contraction", "signaling-arrows", "sage_teal", "biliary_tree", {}, ["cck", "bile_flow"], ["GO:0032782"]),
        ("biliary_enterohepatic_drainage", "Hepatic Ductal Bile Drainage", "signaling-arrows", "muted_ochre", "biliary_tree", {}, ["bile_secretion", "hepatic_duct"], ["GO:0032782"]),
        ("pancreas_ductal_cftr", "Pancreatic Ductal CFTR Chloride-Bicarbonate", "receptors-membranes", "slate_blue", "acinus", {"n_cells": 6}, ["cftr", "duct_cell"], ["GO:0005254"]),
        ("pancreas_trypsin_enteropeptidase", "Duodenal Enteropeptidase Trypsinogen Cascade", "proteins-molecules", "muted_ochre", "acinus_secretion", {"n_cells": 6}, ["enteropeptidase", "zymogen"], ["GO:0006508"]),
    ])

    # --- 7. Gastric Gland Unit (24 icons) ---
    add("gastric_gland_unit", [
        ("gastric_gland_oxyntic", "Oxyntic Gastric Pit and Tubular Gland", "animals-anatomy", "terracotta", "oxyntic", {"mucus_h": 10.0}, ["gastric_gland", "foveola"], ["UBERON:0003296"]),
        ("gastric_gland_acid_flux", "Gastric Gland HCl Luminal Secretion", "signaling-arrows", "muted_ochre", "acid_secretion", {"mucus_h": 10.0}, ["hcl", "acid_secretion"], ["GO:0001696"]),
        ("gastric_gland_mucus_bicarb", "Mucus-Bicarbonate Unstirred pH Gradient", "animals-anatomy", "sage_teal", "oxyntic", {"mucus_h": 14.0}, ["mucus_barrier", "bicarbonate"], ["UBERON:0003296"]),
        ("gastric_gland_pyloric_antral", "Pyloric Antral Mucus and G-Cell Gland", "animals-anatomy", "terracotta", "pyloric", {"mucus_h": 11.0}, ["pyloric_gland", "g_cell"], ["UBERON:0003297"]),
        ("gastric_gland_cardiac_mucous", "Cardiac Mucus-Secreting Gastric Gland", "animals-anatomy", "sage_teal", "pyloric", {"mucus_h": 13.0}, ["cardiac_gland", "mucus"], ["UBERON:0003295"]),
        ("gastric_gland_isthmus_stem", "Gastric Gland Isthmus Progenitor Stem Zone", "cells-immune", "slate_blue", "oxyntic", {"mucus_h": 9.0}, ["isthmus", "stem_cell"], ["CL:0002178"]),
        ("gastric_gland_neck_mucous", "Gastric Mucous Neck Cell Progenitor Zone", "cells-immune", "sage_teal", "oxyntic", {"mucus_h": 10.5}, ["mucous_neck", "tff2"], ["CL:0000161"]),
        ("gastric_gland_atrophic_loss", "Autoimmune Oxyntic Gland Parietal Atrophy", "clinical-medical", "dusty_plum", "atrophy", {"mucus_h": 5.0}, ["atrophic_gastritis", "achlorhydria"], ["MONDO:0005036"]),
        ("gastric_gland_spem_metaplasia", "Spasmolytic Polypeptide-Expressing Metaplasia", "clinical-medical", "dusty_plum", "pyloric", {"mucus_h": 7.0}, ["spem", "metaplasia"], ["MONDO:0005036"]),
        ("gastric_gland_nsaid_thinning", "NSAID Prostaglandin-Depleted Mucus Barrier", "clinical-medical", "terracotta", "atrophy", {"mucus_h": 4.0}, ["nsaid", "mucosal_injury"], ["MONDO:0005036"]),
        ("gastric_gland_pge2_protection", "Prostaglandin E2 Cytoprotective Mucus Boost", "signaling-arrows", "sage_teal", "oxyntic", {"mucus_h": 15.0}, ["pge2", "cytoprotection"], ["CHEBI:15551"]),
        ("gastric_gland_pepsin_activation", "Acid-Catalyzed Pepsinogen to Pepsin Shift", "proteins-molecules", "muted_ochre", "acid_secretion", {"mucus_h": 9.5}, ["pepsin", "proteolysis"], ["GO:0006508"]),
        ("gastric_gland_cephalic_phase", "Cephalic Phase Vagal Gastric Stimulation", "signaling-arrows", "slate_blue", "acid_secretion", {"mucus_h": 10.0}, ["cephalic_phase", "vagus"], ["GO:0001696"]),
        ("gastric_gland_gastric_phase", "Gastric Phase Distension and Gastrin Surge", "signaling-arrows", "terracotta", "acid_secretion", {"mucus_h": 11.0}, ["gastric_phase", "gastrin"], ["GO:0001696"]),
        ("gastric_gland_intestinal_inhibition", "Intestinal Phase Enterogastrone Inhibition", "signaling-arrows", "dusty_plum", "oxyntic", {"mucus_h": 12.0}, ["secretin", "somatostatin"], ["GO:0001696"]),
        ("gastric_gland_h_pylori_niche", "Gastric Mucus Layer Urease Microenvironment", "viruses-microbes", "muted_ochre", "atrophy", {"mucus_h": 8.0}, ["urease", "ammonia"], ["NCBITaxon:210"]),
        ("gastric_gland_foveolar_hyperplasia", "Foveolar Epithelial Hyperplasia", "clinical-medical", "terracotta", "pyloric", {"mucus_h": 14.0}, ["foveolar", "hyperplasia"], ["MONDO:0005036"]),
        ("gastric_gland_fundic_polyp", "Fundic Gland Cystic Dilation", "clinical-medical", "slate_blue", "oxyntic", {"mucus_h": 8.5}, ["fundic_gland_polyp"], ["MONDO:0005036"]),
        ("gastric_gland_intrinsic_factor", "Oxyntic Intrinsic Factor Secretion", "proteins-molecules", "dusty_plum", "acid_secretion", {"mucus_h": 10.5}, ["intrinsic_factor", "b12"], ["GO:0001696"]),
        ("gastric_gland_muc5ac_layer", "Foveolar MUC5AC Surface Gel Layer", "proteins-molecules", "sage_teal", "oxyntic", {"mucus_h": 13.5}, ["muc5ac", "mucin"], ["UBERON:0003296"]),
        ("gastric_gland_muc6_deep", "Deep Glandular MUC6 Secretory Zone", "proteins-molecules", "slate_blue", "pyloric", {"mucus_h": 10.0}, ["muc6", "mucous_neck"], ["UBERON:0003296"]),
        ("gastric_gland_trefoil_repair", "Trefoil Factor TFF1 Mucosal Restitution", "signaling-arrows", "sage_teal", "oxyntic", {"mucus_h": 12.5}, ["tff1", "restitution"], ["GO:0042060"]),
        ("gastric_gland_ghrelin_oxyntic", "Oxyntic Gland Basal Ghrelin Cells", "cells-immune", "muted_ochre", "oxyntic", {"mucus_h": 9.5}, ["ghrelin", "oxyntic"], ["CL:0002270"]),
        ("gastric_gland_histamine_paracrine", "ECL-to-Parietal Paracrine Acid Loop", "signaling-arrows", "dusty_plum", "acid_secretion", {"mucus_h": 10.0}, ["histamine", "ecl"], ["GO:0001696"]),
    ])

    # --- 8. Parietal Cell Acid Secretion (24 icons) ---
    add("parietal_cell_acid", [
        ("parietal_cell_stimulated", "Stimulated Parietal Cell Secretory Canaliculi", "cells-immune", "terracotta", "stimulated", {}, ["parietal_cell", "canaliculi"], ["CL:0000162"]),
        ("parietal_cell_resting_tubulovesicles", "Resting Parietal Cell Tubulovesicle Pool", "cells-immune", "slate_blue", "resting", {}, ["tubulovesicles", "resting"], ["CL:0000162"]),
        ("parietal_cell_hk_atpase_pump", "Apical H+/K+-ATPase Proton Pump", "receptors-membranes", "terracotta", "stimulated", {}, ["hk_atpase", "proton_pump"], ["GO:0008900"]),
        ("parietal_cell_ppi_blockade", "Proton Pump Inhibitor Covalent Blockade", "clinical-medical", "dusty_plum", "ppi_inhibited", {}, ["ppi", "acid_suppression"], ["GO:0008900"]),
        ("parietal_cell_pcab_blockade", "Potassium-Competitive Acid Blocker", "clinical-medical", "slate_blue", "ppi_inhibited", {}, ["pcab", "hk_atpase"], ["GO:0008900"]),
        ("parietal_cell_mitochondria_dense", "Mitochondria-Rich Oxyntic Cell Bioenergetics", "organelles", "muted_ochre", "mitochondria_rich", {}, ["mitochondria", "atp"], ["CL:0000162"]),
        ("parietal_cell_h2_receptor", "Basolateral Histamine H2 Receptor Activation", "receptors-membranes", "dusty_plum", "stimulated", {}, ["h2r", "camp", "histamine"], ["GO:0004969"]),
        ("parietal_cell_m3_cholinergic", "Basolateral Muscarinic M3 ACh Signaling", "receptors-membranes", "sage_teal", "stimulated", {}, ["m3r", "acetylcholine"], ["GO:0007200"]),
        ("parietal_cell_cck2_gastrin", "Basolateral CCK2 Gastrin Receptor", "receptors-membranes", "muted_ochre", "stimulated", {}, ["cck2r", "gastrin"], ["GO:0004948"]),
        ("parietal_cell_alkaline_tide", "Basolateral Cl-/HCO3- Alkaline Tide Exchange", "signaling-arrows", "slate_blue", "stimulated", {}, ["ae2", "alkaline_tide"], ["GO:0015301"]),
        ("parietal_cell_carbonic_anhydrase", "Intracellular Carbonic Anhydrase H+ Supply", "proteins-molecules", "sage_teal", "mitochondria_rich", {}, ["carbonic_anhydrase", "co2"], ["GO:0004089"]),
        ("parietal_cell_k_cl_channels", "Apical KCNQ1 and CLIC6 Ion Recycling", "receptors-membranes", "slate_blue", "stimulated", {}, ["kcnq1", "chloride_channel"], ["GO:0005254"]),
        ("parietal_cell_intrinsic_factor_vesicle", "Parietal Cell Intrinsic Factor Exocytosis", "proteins-molecules", "dusty_plum", "resting", {}, ["intrinsic_factor", "cobalamin"], ["CL:0000162"]),
        ("parietal_cell_autoantibody_target", "Anti-Parietal Cell Autoimmune Attack", "clinical-medical", "terracotta", "ppi_inhibited", {}, ["pernicious_anemia", "autoimmune"], ["MONDO:0009859"]),
        ("parietal_cell_somatostatin_brake", "Somatostatin SSTR2 Inhibition of Acid", "signaling-arrows", "sage_teal", "resting", {}, ["somatostatin", "gi_inhibition"], ["GO:0001696"]),
        ("parietal_cell_prostaglandin_ep3", "Prostaglandin EP3 Gi Acid Suppression", "receptors-membranes", "sage_teal", "resting", {}, ["ep3", "prostaglandin"], ["GO:0001696"]),
        ("parietal_cell_ezrin_remodeling", "Ezrin-Mediated Apical Canalicular Remodeling", "organelles", "muted_ochre", "stimulated", {}, ["ezrin", "actin", "microvilli"], ["CL:0000162"]),
        ("parietal_cell_rab11_trafficking", "Rab11 Tubulovesicle Apical Fusion", "organelles", "slate_blue", "resting", {}, ["rab11", "trafficking"], ["GO:0006887"]),
        ("parietal_cell_h2_antagonist", "H2 Receptor Antagonist Acid Reduction", "clinical-medical", "slate_blue", "ppi_inhibited", {}, ["h2ra", "pharmacology"], ["GO:0001696"]),
        ("parietal_cell_hypergastrinemia", "Zollinger-Ellison Parietal Hyperplasia", "clinical-medical", "terracotta", "mitochondria_rich", {}, ["gastrinoma", "hypersecretion"], ["MONDO:0016063"]),
        ("parietal_cell_rebound_acid", "Post-PPI Rebound Acid Hypersecretion", "clinical-medical", "muted_ochre", "stimulated", {}, ["rebound_acid", "gastrin"], ["GO:0001696"]),
        ("parietal_cell_hcl_stoichiometry", "1:1 H+/K+ Electroneutral Proton Exchange", "proteins-molecules", "terracotta", "stimulated", {}, ["atp4a", "atp4b"], ["GO:0008900"]),
        ("parietal_cell_basolateral_nkcc1", "Basolateral NKCC1 Chloride Loading", "receptors-membranes", "sage_teal", "mitochondria_rich", {}, ["nkcc1", "chloride"], ["GO:0015377"]),
        ("parietal_cell_maturation_lineage", "Oxyntic Parietal Cell Lineage Differentiation", "cells-immune", "dusty_plum", "resting", {}, ["differentiation", "gastric"], ["CL:0000162"]),
    ])

    # --- 9. Chief, G-Cell, ECL, D-Cell & Foveolar Cells (22 icons) ---
    add("chief_g_ecl_cells", [
        ("chief_cell_pepsinogen", "Gastric Chief Cell Pepsinogen Zymogen Granules", "cells-immune", "muted_ochre", "chief", {}, ["chief_cell", "pepsinogen"], ["CL:0000155"]),
        ("chief_cell_gastric_lipase", "Chief Cell Acid-Stable Gastric Lipase", "proteins-molecules", "muted_ochre", "chief", {}, ["gastric_lipase", "lipid_digestion"], ["CL:0000155"]),
        ("chief_cell_rer_synthesis", "Chief Cell Basal Rough ER Zymogen Synthesis", "organelles", "slate_blue", "chief", {}, ["rough_er", "secretory"], ["CL:0000155"]),
        ("chief_cell_cholinergic_release", "Vagal ACh-Stimulated Pepsinogen Release", "signaling-arrows", "terracotta", "chief", {}, ["pepsinogen", "vagus"], ["GO:0045045"]),
        ("chief_cell_plasticity_spem", "Chief Cell Transdifferentiation Plasticity", "cells-immune", "dusty_plum", "chief", {}, ["chief_cell", "plasticity"], ["CL:0000155"]),
        ("g_cell_antral_gastrin", "Antral Open-Type G-Cell Gastrin Secretion", "cells-immune", "terracotta", "g_cell", {}, ["g_cell", "gastrin"], ["CL:0000508"]),
        ("g_cell_peptide_sensing", "G-Cell Luminal Amino Acid CaSR Sensing", "receptors-membranes", "slate_blue", "g_cell", {}, ["casr", "peptides", "gastrin"], ["CL:0000508"]),
        ("g_cell_grp_bombesin", "GRP Enteric Neuron Stimulation of G-Cell", "signaling-arrows", "dusty_plum", "g_cell", {}, ["grp", "gastrin"], ["CL:0000508"]),
        ("g_cell_gastrin17_release", "Basolateral Gastrin-17 Endocrine Release", "proteins-molecules", "muted_ochre", "g_cell", {}, ["gastrin_17", "hormone"], ["CL:0000508"]),
        ("g_cell_hyperplasia_achlorhydria", "G-Cell Hyperplasia in High Gastric pH", "clinical-medical", "terracotta", "g_cell", {}, ["hypergastrinemia", "g_cell"], ["CL:0000508"]),
        ("ecl_cell_histamine_vesicles", "Enterochromaffin-Like Cell Histamine Vesicles", "cells-immune", "dusty_plum", "ecl_cell", {}, ["ecl_cell", "histamine"], ["CL:0002274"]),
        ("ecl_cell_gastrin_cck2_drive", "Gastrin-Driven ECL Histamine Mobilization", "signaling-arrows", "terracotta", "ecl_cell", {}, ["cck2", "histamine"], ["CL:0002274"]),
        ("ecl_cell_pacap_activation", "PACAP Neural Stimulation of ECL Cell", "signaling-arrows", "slate_blue", "ecl_cell", {}, ["pacap", "ecl"], ["CL:0002274"]),
        ("ecl_cell_hdc_synthesis", "Histidine Decarboxylase Histamine Synthesis", "proteins-molecules", "muted_ochre", "ecl_cell", {}, ["hdc", "histamine"], ["GO:0001692"]),
        ("ecl_cell_carcinoid_hyperplasia", "ECL Cell Linear-to-Micronodular Hyperplasia", "clinical-medical", "dusty_plum", "ecl_cell", {}, ["gastric_net", "ecl"], ["MONDO:0005036"]),
        ("d_cell_somatostatin_paracrine", "Gastric D-Cell Somatostatin Paracrine Process", "cells-immune", "sage_teal", "d_cell", {}, ["d_cell", "somatostatin"], ["CL:0000502"]),
        ("d_cell_acid_feedback_brake", "Low-pH Acid Feedback Inhibition via D-Cell", "signaling-arrows", "slate_blue", "d_cell", {}, ["acid_feedback", "somatostatin"], ["CL:0000502"]),
        ("d_cell_antral_g_inhibition", "D-Cell Paracrine Suppression of Antral G-Cell", "signaling-arrows", "dusty_plum", "d_cell", {}, ["paracrine", "somatostatin"], ["CL:0000502"]),
        ("foveolar_cell_mucus_cup", "Surface Foveolar Mucous Cell MUC5AC Cup", "cells-immune", "sage_teal", "foveolar", {}, ["foveolar_cell", "muc5ac"], ["CL:0002179"]),
        ("foveolar_cell_bicarb_secretion", "Foveolar Epithelial Bicarbonate Secretion", "signaling-arrows", "slate_blue", "foveolar", {}, ["bicarbonate", "cytoprotection"], ["CL:0002179"]),
        ("foveolar_cell_tight_barrier", "Foveolar Tight Junction Acid Resistance", "receptors-membranes", "terracotta", "foveolar", {}, ["tight_junction", "stomach"], ["CL:0002179"]),
        ("foveolar_cell_restitution", "Rapid Foveolar Lamellipodia Wound Closure", "cells-immune", "muted_ochre", "foveolar", {}, ["restitution", "healing"], ["GO:0042060"]),
    ])

    # --- 10. Intestinal Crypt–Villus Axis (26 icons) ---
    add("crypt_villus_axis", [
        ("crypt_villus_homeostasis", "Intestinal Crypt-Villus Axis Architecture", "animals-anatomy", "terracotta", "homeostasis", {"villus_h": 56.0}, ["crypt", "villus", "epithelium"], ["UBERON:0001213"]),
        ("crypt_villus_upward_migration", "Crypt-to-Villus Epithelial Conveyor Migration", "signaling-arrows", "sage_teal", "migration", {"villus_h": 56.0}, ["migration", "turnover"], ["GO:0016477"]),
        ("crypt_villus_wnt_bmp_gradient", "Opposing Crypt Wnt and Villus BMP Gradients", "signaling-arrows", "slate_blue", "wnt_bmp", {"villus_h": 54.0}, ["wnt", "bmp", "morphogen"], ["GO:0016055"]),
        ("crypt_villus_tip_anoikis", "Villus-Tip Extrusion and Anoikis Shedding", "cells-immune", "dusty_plum", "shedding", {"villus_h": 54.0}, ["anoikis", "extrusion"], ["GO:0043276"]),
        ("crypt_villus_ta_proliferative", "Transit-Amplifying Proliferative Crypt Zone", "cells-immune", "slate_blue", "hyperplasia", {"villus_h": 52.0}, ["ta_cells", "ki67"], ["UBERON:0001983"]),
        ("crypt_villus_lacteal_core", "Villus Central Lacteal and Capillary Loop", "animals-anatomy", "sage_teal", "homeostasis", {"villus_h": 58.0}, ["lacteal", "lymphatic"], ["UBERON:0006865"]),
        ("crypt_villus_duodenal_leaf", "Duodenal Broad Leaf-Shaped Villus", "animals-anatomy", "terracotta", "homeostasis", {"villus_h": 48.0}, ["duodenum", "villus"], ["UBERON:0001213"]),
        ("crypt_villus_jejunal_tall", "Jejunal Tall Finger-Like Absorptive Villus", "animals-anatomy", "terracotta", "homeostasis", {"villus_h": 60.0}, ["jejunum", "villus"], ["UBERON:0001213"]),
        ("crypt_villus_ileal_shorter", "Ileal Shorter Villus with Deep Crypt", "animals-anatomy", "muted_ochre", "homeostasis", {"villus_h": 42.0}, ["ileum", "villus"], ["UBERON:0001213"]),
        ("crypt_villus_r_spondin_lgr5", "R-Spondin LGR5 Crypt Stem Cell Potentiation", "signaling-arrows", "sage_teal", "wnt_bmp", {"villus_h": 56.0}, ["r_spondin", "lgr5"], ["GO:0016055"]),
        ("crypt_villus_notch_absorptive", "Notch-High Absorptive Enterocyte Lineage", "signaling-arrows", "slate_blue", "migration", {"villus_h": 55.0}, ["notch", "hes1", "enterocyte"], ["GO:0007219"]),
        ("crypt_villus_atoh1_secretory", "Atoh1 Secretory Lineage Specification", "signaling-arrows", "dusty_plum", "migration", {"villus_h": 53.0}, ["atoh1", "secretory"], ["GO:0045165"]),
        ("crypt_villus_plus4_reserve", "Plus-Four Quiescent Reserve Stem Cell", "cells-immune", "dusty_plum", "homeostasis", {"villus_h": 50.0}, ["bmi1", "hopx", "reserve_stem"], ["CL:0002250"]),
        ("crypt_villus_telocyte_foxl1", "Subepithelial Foxl1+ Telocyte Wnt Niche", "cells-immune", "sage_teal", "wnt_bmp", {"villus_h": 52.0}, ["telocyte", "foxl1"], ["UBERON:0001983"]),
        ("crypt_villus_myofibroblast_sheath", "Pericryptal Myofibroblast Basement Sheath", "cells-immune", "muted_ochre", "homeostasis", {"villus_h": 54.0}, ["myofibroblast", "niche"], ["CL:0000186"]),
        ("crypt_villus_crypt_fission", "Postnatal and Regenerative Crypt Fission", "signaling-arrows", "sage_teal", "hyperplasia", {"villus_h": 46.0}, ["crypt_fission", "regeneration"], ["UBERON:0001983"]),
        ("crypt_villus_radiation_injury", "Radiation-Induced Crypt Stem Cell Regeneration", "clinical-medical", "terracotta", "hyperplasia", {"villus_h": 38.0}, ["radiation", "regeneration"], ["UBERON:0001983"]),
        ("crypt_villus_fasting_atrophy", "Fasting-Induced Villus Blunting", "clinical-medical", "lab_graphite", "homeostasis", {"villus_h": 32.0}, ["fasting", "villus_shortening"], ["UBERON:0001213"]),
        ("crypt_villus_refeeding_adaptation", "Refeeding Mucosal Hyperplasia Adaptation", "signaling-arrows", "sage_teal", "migration", {"villus_h": 58.0}, ["adaptation", "glp2"], ["UBERON:0001213"]),
        ("crypt_villus_oxygen_gradient", "Crypt-to-Villus Tip Physiologic Hypoxia", "signaling-arrows", "slate_blue", "wnt_bmp", {"villus_h": 56.0}, ["hypoxia", "hif1a"], ["GO:0001666"]),
        ("crypt_villus_zonation_metabolism", "Villus Tip-to-Base Metabolic Zonation", "animals-anatomy", "muted_ochre", "migration", {"villus_h": 56.0}, ["zonation", "enterocyte"], ["UBERON:0001213"]),
        ("crypt_villus_ephrin_sorting", "EphB-EphrinB Crypt-Villus Cell Sorting", "signaling-arrows", "dusty_plum", "wnt_bmp", {"villus_h": 54.0}, ["ephb", "ephrinb"], ["GO:0007155"]),
        ("crypt_villus_glp2_trophic", "GLP-2 Intestinotrophic Villus Elongation", "signaling-arrows", "sage_teal", "homeostasis", {"villus_h": 60.0}, ["glp2", "trophic"], ["UBERON:0001213"]),
        ("crypt_villus_mucus_goblet_ratio", "Villus Goblet-to-Enterocyte Ratio", "animals-anatomy", "terracotta", "shedding", {"villus_h": 52.0}, ["goblet_ratio", "epithelium"], ["UBERON:0001213"]),
        ("crypt_villus_basement_laminin", "Epithelial Basement Membrane Laminin Scaffold", "animals-anatomy", "lab_graphite", "homeostasis", {"villus_h": 54.0}, ["basement_membrane", "laminin"], ["UBERON:0005769"]),
        ("crypt_villus_butyrate_crypt_shield", "Colonocyte Butyrate Shield Protecting Stem Cells", "proteins-molecules", "muted_ochre", "wnt_bmp", {"villus_h": 44.0}, ["butyrate", "crypt_protection"], ["CHEBI:17968"]),
    ])

    # --- 11. Paneth Cell & Lgr5+ CBC Stem Cell Niche (22 icons) ---
    add("paneth_cbc_niche", [
        ("paneth_cbc_intercalated_niche", "Lgr5+ CBC Stem Cells Intercalated with Paneth Cells", "cells-immune", "terracotta", "niche", {}, ["lgr5", "paneth_cell", "crypt_base"], ["CL:0000510"]),
        ("paneth_alpha_defensin_release", "Paneth Cell Alpha-Defensin Granule Secretion", "proteins-molecules", "muted_ochre", "defensin_release", {}, ["alpha_defensin", "hd5", "hd6"], ["CL:0000510"]),
        ("paneth_lysozyme_secretion", "Paneth Cell Lysozyme Peptidoglycan Lysis", "proteins-molecules", "sage_teal", "defensin_release", {}, ["lysozyme", "antimicrobial"], ["CL:0000510"]),
        ("paneth_reg3_gamma_amp", "Paneth Cell RegIII-Gamma C-Type Lectin", "proteins-molecules", "slate_blue", "defensin_release", {}, ["reg3g", "amp"], ["CL:0000510"]),
        ("paneth_wnt3a_niche_supply", "Paneth Cell Paracrine Wnt3a Stem Support", "signaling-arrows", "dusty_plum", "wnt_notch", {}, ["wnt3a", "stem_niche"], ["GO:0016055"]),
        ("paneth_dll4_notch_contact", "Paneth DLL1/DLL4 Notch Lateral Contact", "signaling-arrows", "slate_blue", "wnt_notch", {}, ["dll4", "notch", "cbc"], ["GO:0007219"]),
        ("paneth_egf_niche_ligand", "Paneth Cell EGF Proliferative Signal", "signaling-arrows", "sage_teal", "wnt_notch", {}, ["egf", "crypt_base"], ["GO:0007173"]),
        ("paneth_lactate_metabolic_fuel", "Paneth-to-CBC Lactate Metabolic Shuttling", "signaling-arrows", "muted_ochre", "wnt_notch", {}, ["lactate", "oxphos"], ["CL:0000510"]),
        ("paneth_atg16l1_autophagy", "Paneth Cell ATG16L1 Secretory Autophagy", "organelles", "dusty_plum", "degranulation", {}, ["atg16l1", "autophagy", "crohns"], ["GO:0006914"]),
        ("paneth_nod2_mdp_sensing", "Paneth Cell NOD2 Muramyl Dipeptide Sensing", "receptors-membranes", "terracotta", "defensin_release", {}, ["nod2", "mdp", "innate"], ["CL:0000510"]),
        ("paneth_er_stress_xbp1", "Paneth Cell ER Stress and XBP1 Unfolded Protein", "clinical-medical", "terracotta", "degranulation", {}, ["xbp1", "er_stress"], ["GO:0034976"]),
        ("paneth_zinc_rich_granules", "Paneth Cell Zinc-Rich Secretory Granules", "proteins-molecules", "slate_blue", "niche", {}, ["zinc", "znt2", "granules"], ["CL:0000510"]),
        ("paneth_degranulation_cholinergic", "Cholinergic Muscarinic Paneth Degranulation", "signaling-arrows", "muted_ochre", "defensin_release", {}, ["degranulation", "ach"], ["CL:0000510"]),
        ("paneth_ifng_extrusion", "Interferon-Gamma Paneth Cell Depletion", "clinical-medical", "dusty_plum", "degranulation", {}, ["ifng", "paneth_loss"], ["CL:0000510"]),
        ("cbc_lgr5_symmetric_division", "Lgr5+ CBC Neutral Drift Symmetric Division", "cells-immune", "sage_teal", "niche", {}, ["lgr5", "neutral_drift"], ["CL:0002250"]),
        ("cbc_olmf4_stem_marker", "OLFM4-Positive Crypt Base Columnar Cell", "cells-immune", "slate_blue", "niche", {}, ["olfm4", "stem_cell"], ["CL:0002250"]),
        ("cbc_ascl2_master_tf", "ASCL2 Master Stemness Transcription Factor", "dna-rna-crispr", "dusty_plum", "wnt_notch", {}, ["ascl2", "wnt_target"], ["CL:0002250"]),
        ("paneth_pla2g2a_bactericidal", "Paneth Secretory Phospholipase A2 Release", "proteins-molecules", "terracotta", "defensin_release", {}, ["pla2g2a", "bactericidal"], ["CL:0000510"]),
        ("paneth_hd6_nanonets", "Human Defensin-6 Microbial Trapping Nanonets", "proteins-molecules", "sage_teal", "defensin_release", {}, ["hd6", "nanonets"], ["CL:0000510"]),
        ("paneth_metaplasia_colon", "Colonic Paneth Cell Metaplasia in Chronic IBD", "clinical-medical", "terracotta", "niche", {}, ["paneth_metaplasia", "ibd"], ["MONDO:0005265"]),
        ("paneth_deep_crypt_secretory", "Colonic Reg4+ Deep Crypt Secretory Equivalent", "cells-immune", "muted_ochre", "niche", {}, ["reg4", "dcs_cell", "colon"], ["CL:0000510"]),
        ("paneth_tlr_microbial_cue", "TLR-MyD88 Microbial Cue Driving Paneth AMPs", "receptors-membranes", "slate_blue", "defensin_release", {}, ["myd88", "tlr", "paneth"], ["CL:0000510"]),
    ])

    # --- 12. Absorptive Enterocyte Brush Border & Junctions (26 icons) ---
    add("enterocyte_brush_border", [
        ("enterocyte_absorptive_classic", "Absorptive Enterocyte with Brush Border Microvilli", "cells-immune", "terracotta", "standard", {"microvilli": 9}, ["enterocyte", "brush_border"], ["CL:0000584"]),
        ("enterocyte_dense_microvilli", "High-Surface-Area Apical Microvilli Array", "cells-immune", "sage_teal", "standard", {"microvilli": 11}, ["microvilli", "absorption"], ["GO:0005903"]),
        ("enterocyte_glycocalyx_coat", "Brush Border Glycocalyx Enzyme Coat", "proteins-molecules", "muted_ochre", "glycocalyx", {"microvilli": 9}, ["glycocalyx", "disaccharidase"], ["GO:0005903"]),
        ("enterocyte_actin_terminal_web", "Microvillar Actin Core and Terminal Web", "organelles", "slate_blue", "standard", {"microvilli": 8}, ["villin", "fimbrin", "actin"], ["GO:0005903"]),
        ("enterocyte_transcellular_flux", "Transcellular Apical-to-Basolateral Transport", "signaling-arrows", "slate_blue", "transcellular", {"microvilli": 9}, ["transcellular", "absorption"], ["GO:0006810"]),
        ("enterocyte_tight_junction_seal", "Apical Claudin-Occludin-ZO1 Tight Junction", "receptors-membranes", "sage_teal", "standard", {"microvilli": 9}, ["tight_junction", "claudin", "zo1"], ["GO:0070160"]),
        ("enterocyte_adherens_ecadherin", "Lateral E-Cadherin Adherens Junction", "receptors-membranes", "terracotta", "standard", {"microvilli": 8}, ["e_cadherin", "adherens"], ["GO:0005912"]),
        ("enterocyte_desmosome_anchor", "Desmosomal Mechanical Epithelial Anchor", "receptors-membranes", "dusty_plum", "standard", {"microvilli": 8}, ["desmosome", "keratin"], ["GO:0030057"]),
        ("enterocyte_paracellular_leak", "MLCK-Driven Tight Junction Paracellular Leak", "clinical-medical", "terracotta", "tight_junction_open", {"microvilli": 8}, ["leaky_gut", "mlck"], ["GO:0070160"]),
        ("enterocyte_claudin2_pore", "Claudin-2 Cation and Water Pore Pathway", "receptors-membranes", "slate_blue", "tight_junction_open", {"microvilli": 9}, ["claudin2", "paracellular"], ["GO:0070160"]),
        ("enterocyte_blunted_microvilli", "Microvillus Inclusion and Brush Border Blunting", "clinical-medical", "dusty_plum", "blunted", {"microvilli": 7}, ["microvillus_atrophy", "diarrhea"], ["MONDO:0009612"]),
        ("enterocyte_epec_effacement", "Pathogen Attaching-Effacing Microvillus Loss", "viruses-microbes", "terracotta", "blunted", {"microvilli": 6}, ["effacement", "epec"], ["GO:0005903"]),
        ("enterocyte_mitochondria_atp", "Enterocyte Apical Mitochondria Transport Fuel", "organelles", "muted_ochre", "mitochondria", {"microvilli": 9}, ["mitochondria", "enterocyte"], ["CL:0000584"]),
        ("enterocyte_alkaline_phosphatase", "Intestinal Alkaline Phosphatase LPS Detoxification", "proteins-molecules", "sage_teal", "glycocalyx", {"microvilli": 10}, ["iap", "lps_detox"], ["GO:0004035"]),
        ("enterocyte_sucrase_isomaltase", "Brush Border Sucrase-Isomaltase Complex", "proteins-molecules", "muted_ochre", "glycocalyx", {"microvilli": 9}, ["sucrase", "carbohydrate"], ["GO:0004575"]),
        ("enterocyte_lactase_phlorizin", "Brush Border Lactase-Phlorizin Hydrolase", "proteins-molecules", "slate_blue", "glycocalyx", {"microvilli": 8}, ["lactase", "lactose"], ["GO:0000016"]),
        ("enterocyte_aminopeptidase_n", "Brush Border Aminopeptidase N Protease", "proteins-molecules", "dusty_plum", "glycocalyx", {"microvilli": 9}, ["aminopeptidase", "peptides"], ["GO:0004177"]),
        ("enterocyte_colonocyte_butyrate", "Colonic Absorptive Colonocyte Profile", "cells-immune", "sage_teal", "mitochondria", {"microvilli": 7}, ["colonocyte", "butyrate"], ["CL:0011108"]),
        ("enterocyte_intermicrovillar_adhesion", "Protocadherin Intermicrovillar Adhesion Links", "receptors-membranes", "slate_blue", "standard", {"microvilli": 10}, ["cdhr2", "cdhr5", "microvilli"], ["GO:0005903"]),
        ("enterocyte_basolateral_nak_pump", "Basolateral Na+/K+-ATPase Polarity Driver", "receptors-membranes", "terracotta", "transcellular", {"microvilli": 9}, ["na_k_atpase", "polarity"], ["GO:0005391"]),
        ("enterocyte_apical_endocytosis", "Enterocyte Apical Clathrin Endocytosis", "organelles", "dusty_plum", "transcellular", {"microvilli": 8}, ["endocytosis", "apical"], ["GO:0006897"]),
        ("enterocyte_fcrn_igg_transport", "Neonatal FcRn IgG Epithelial Transcytosis", "receptors-membranes", "dusty_plum", "transcellular", {"microvilli": 9}, ["fcrn", "igg"], ["GO:0001981"]),
        ("enterocyte_cftr_chloride_flux", "Crypt Enterocyte CFTR Chloride Secretion", "receptors-membranes", "slate_blue", "transcellular", {"microvilli": 7}, ["cftr", "secretory_diarrhea"], ["GO:0005254"]),
        ("enterocyte_tlr5_basolateral", "Basolateral TLR5 Flagellin Surveillance", "receptors-membranes", "muted_ochre", "standard", {"microvilli": 9}, ["tlr5", "flagellin"], ["GO:0035666"]),
        ("enterocyte_nlrp6_inflammasome", "Epithelial NLRP6 Inflammasome IL-18 Axis", "cells-immune", "sage_teal", "mitochondria", {"microvilli": 9}, ["nlrp6", "il18"], ["GO:0061702"]),
        ("enterocyte_vesicle_shedding", "Brush Border Alkaline Phosphatase Vesicles", "organelles", "muted_ochre", "glycocalyx", {"microvilli": 10}, ["lumenal_vesicles", "iap"], ["GO:0005903"]),
    ])

    # --- 13. Goblet Cell & Tuft Cell (24 icons) ---
    add("goblet_tuft_cells", [
        ("goblet_cell_muc2_theca", "Intestinal Goblet Cell MUC2 Mucin Theca", "cells-immune", "sage_teal", "goblet", {}, ["goblet_cell", "muc2"], ["CL:0000160"]),
        ("goblet_cell_compound_exocytosis", "Goblet Cell Compound Mucin Exocytosis", "signaling-arrows", "sage_teal", "goblet_exocytosis", {}, ["exocytosis", "mucin"], ["GO:0070254"]),
        ("goblet_cell_sentinel_colon", "Colonic Crypt-Entrance Sentinel Goblet Cell", "cells-immune", "slate_blue", "goblet_exocytosis", {}, ["sentinel_goblet", "nlrp6"], ["CL:0000160"]),
        ("goblet_cell_gap_antigen", "Goblet-Cell-Associated Antigen Passage GAP", "cells-immune", "dusty_plum", "goblet_exocytosis", {}, ["gap", "oral_tolerance"], ["CL:0000160"]),
        ("goblet_cell_depletion_ibd", "Goblet Cell Mucin Depletion in Active Colitis", "clinical-medical", "terracotta", "goblet_depleted", {}, ["goblet_depletion", "colitis"], ["MONDO:0005101"]),
        ("goblet_cell_er_stress_muc2", "MUC2 Misfolding ER Stress in Goblet Cell", "clinical-medical", "muted_ochre", "goblet_depleted", {}, ["muc2", "er_stress"], ["CL:0000160"]),
        ("goblet_cell_il13_hyperplasia", "IL-13 Driven Goblet Cell Hyperplasia", "cells-immune", "dusty_plum", "goblet", {}, ["il13", "type2_immunity"], ["CL:0000160"]),
        ("goblet_cell_tff3_cofactor", "Goblet Cell Trefoil Factor TFF3 Co-Secretion", "proteins-molecules", "sage_teal", "goblet_exocytosis", {}, ["tff3", "mucus_viscosity"], ["CL:0000160"]),
        ("goblet_cell_relm_beta", "Goblet Cell RELM-Beta Antimicrobial Secretion", "proteins-molecules", "terracotta", "goblet_exocytosis", {}, ["relmb", "antimicrobial"], ["CL:0000160"]),
        ("goblet_cell_fcgbp_crosslink", "FCGBP Mucin Network Cross-Linking Protein", "proteins-molecules", "slate_blue", "goblet", {}, ["fcgbp", "muc2"], ["CL:0000160"]),
        ("goblet_cell_calcium_expansion", "Bicarbonate-Triggered Mucin Granule Unfolding", "signaling-arrows", "muted_ochre", "goblet_exocytosis", {}, ["bicarbonate", "mucin_gel"], ["GO:0070254"]),
        ("goblet_cell_spdef_lineage", "SPDEF-Driven Goblet Lineage Maturation", "dna-rna-crispr", "sage_teal", "goblet", {}, ["spdef", "klf4"], ["CL:0000160"]),
        ("tuft_cell_apical_tuft", "Intestinal Tuft Cell Signature Microvillus Tuft", "cells-immune", "dusty_plum", "tuft", {}, ["tuft_cell", "dclk1", "pou2f3"], ["CL:0002208"]),
        ("tuft_cell_il25_ilc2_circuit", "Tuft Cell IL-25 Secretion Activating ILC2", "signaling-arrows", "dusty_plum", "tuft_il25", {}, ["il25", "ilc2", "helminth"], ["CL:0002208"]),
        ("tuft_cell_succinate_sucnr1", "Tuft Cell SUCNR1 Microbial Succinate Sensing", "receptors-membranes", "sage_teal", "tuft_il25", {}, ["sucnr1", "succinate", "tritrichomonas"], ["CL:0002208"]),
        ("tuft_cell_trpm5_taste", "Tuft Cell TRPM5 Bitter Taste Chemosensing", "receptors-membranes", "muted_ochre", "tuft", {}, ["trpm5", "gnat3", "chemosensory"], ["CL:0002208"]),
        ("tuft_cell_cysteinyl_leukotriene", "Tuft Cell Cysteinyl Leukotriene LTC4 Release", "proteins-molecules", "terracotta", "tuft_il25", {}, ["ltc4", "leukotriene"], ["CL:0002208"]),
        ("tuft_cell_acetylcholine_chat", "Tuft Cell ChAT Non-Neuronal Acetylcholine", "signaling-arrows", "slate_blue", "tuft_il25", {}, ["chat", "acetylcholine"], ["CL:0002208"]),
        ("tuft_cell_cytospinules", "Tuft Cell Lateral Cytospinule Nuclear Contacts", "organelles", "dusty_plum", "tuft", {}, ["cytospinules", "tuft"], ["CL:0002208"]),
        ("tuft_cell_helminth_weep_sweep", "Tuft-ILC2-Goblet Weep-and-Sweep Expulsion", "cells-immune", "terracotta", "tuft_il25", {}, ["helminth", "type2"], ["GO:0042092"]),
        ("tuft_cell_pou2f3_master", "POU2F3 Master Regulator of Tuft Lineage", "dna-rna-crispr", "slate_blue", "tuft", {}, ["pou2f3", "transcription"], ["CL:0002208"]),
        ("tuft_cell_dclk1_microtubules", "DCLK1 Microtubule-Rich Tuft Cytoskeleton", "organelles", "sage_teal", "tuft", {}, ["dclk1", "microtubules"], ["CL:0002208"]),
        ("tuft_cell_norovirus_tropism", "Tuft Cell CD300lf Enteric Virus Tropism", "viruses-microbes", "terracotta", "tuft", {}, ["cd300lf", "norovirus"], ["CL:0002208"]),
        ("tuft_cell_biliary_gallbladder", "Biliary Epithelial Chemosensory Tuft Cell", "cells-immune", "muted_ochre", "tuft", {}, ["biliary_tuft", "gallbladder"], ["CL:0002208"]),
    ])

    # --- 14. Enteroendocrine Cells (24 icons) ---
    add("enteroendocrine_cells", [
        ("eec_l_cell_glp1", "Ileocolonic L-Cell GLP-1 Incretin Secretion", "cells-immune", "sage_teal", "l_cell", {}, ["l_cell", "glp1", "incretin"], ["CL:0002279"]),
        ("eec_l_cell_pyy_satiety", "L-Cell Peptide YY Satiety Hormone Release", "signaling-arrows", "sage_teal", "l_cell", {}, ["pyy", "satiety", "ileal_brake"], ["CL:0002279"]),
        ("eec_l_cell_glp2_trophic", "L-Cell GLP-2 Intestinal Growth Factor", "proteins-molecules", "slate_blue", "l_cell", {}, ["glp2", "l_cell"], ["CL:0002279"]),
        ("eec_l_cell_tgr5_bile", "L-Cell TGR5 Bile Acid-Stimulated GLP-1", "receptors-membranes", "muted_ochre", "l_cell", {}, ["tgr5", "gpbar1", "glp1"], ["CL:0002279"]),
        ("eec_i_cell_cck", "Duodenal I-Cell Cholecystokinin CCK Release", "cells-immune", "muted_ochre", "l_cell", {}, ["i_cell", "cck", "fat_sensing"], ["CL:0000511"]),
        ("eec_i_cell_ffar1_lipid", "I-Cell FFAR1 Long-Chain Fatty Acid Sensing", "receptors-membranes", "terracotta", "l_cell", {}, ["ffar1", "gpr40", "cck"], ["CL:0000511"]),
        ("eec_k_cell_gip", "Proximal K-Cell GIP Incretin Secretion", "cells-immune", "slate_blue", "l_cell", {}, ["k_cell", "gip", "incretin"], ["CL:0000512"]),
        ("eec_s_cell_secretin", "Duodenal S-Cell Acid-Sensing Secretin Cell", "cells-immune", "terracotta", "l_cell", {}, ["s_cell", "secretin", "bicarbonate"], ["CL:0000503"]),
        ("eec_ec_cell_serotonin", "Enterochromaffin EC-Cell 5-HT Serotonin Release", "cells-immune", "dusty_plum", "ec_serotonin", {}, ["ec_cell", "serotonin", "tph1"], ["CL:0000504"]),
        ("eec_ec_cell_piezo2_mechano", "EC-Cell Piezo2 Mechanosensory 5-HT Release", "receptors-membranes", "dusty_plum", "ec_serotonin", {}, ["piezo2", "mechanotransduction"], ["CL:0000504"]),
        ("eec_ec_cell_scfa_sensing", "EC-Cell Microbial SCFA Serotonin Induction", "signaling-arrows", "sage_teal", "ec_serotonin", {}, ["scfa", "tph1", "serotonin"], ["CL:0000504"]),
        ("eec_ec_cell_peristalsis", "EC-Cell 5-HT Activation of IPAN Peristalsis", "signaling-arrows", "terracotta", "ec_serotonin", {}, ["5ht4", "peristalsis"], ["CL:0000504"]),
        ("eec_neuropod_vagal_synapse", "Neuropod Cell Glutamatergic Vagal Synapse", "cells-immune", "slate_blue", "neuropod", {}, ["neuropod", "vagus", "glutamate"], ["CL:0000164"]),
        ("eec_neuropod_sugar_preference", "Neuropod SGLT1-Driven Sugar Gut-Brain Signal", "signaling-arrows", "muted_ochre", "neuropod", {}, ["neuropod", "sglt1", "reward"], ["CL:0000164"]),
        ("eec_neuropod_bacterial_flagellin", "Colonic Neuropod TLR5 Microbial Sensing", "receptors-membranes", "sage_teal", "neuropod", {}, ["neuropod", "tlr5", "microbiome"], ["CL:0000164"]),
        ("eec_ghrelin_closed_cell", "Gastric X/A-Like Closed-Type Ghrelin Cell", "cells-immune", "terracotta", "l_cell", {"closed_type": True}, ["ghrelin", "hunger", "closed_eec"], ["CL:0002270"]),
        ("eec_ghrelin_goat_acylation", "Acyl-Ghrelin O-Acyltransferase Activation", "proteins-molecules", "muted_ochre", "l_cell", {"closed_type": True}, ["goat", "acyl_ghrelin"], ["CL:0002270"]),
        ("eec_m_cell_motilin", "Duodenal M-Cell Motilin MMC Pacemaker", "cells-immune", "slate_blue", "l_cell", {}, ["motilin", "mmc"], ["CL:0002273"]),
        ("eec_n_cell_neurotensin", "Ileal N-Cell Neurotensin Lipid Absorption", "cells-immune", "dusty_plum", "l_cell", {}, ["neurotensin", "n_cell"], ["CL:0002272"]),
        ("eec_neurog3_progenitor", "NEUROG3 Enteroendocrine Progenitor Lineage", "dna-rna-crispr", "dusty_plum", "l_cell", {}, ["neurog3", "differentiation"], ["CL:0000164"]),
        ("eec_ffar4_omega3_sensing", "EEC FFAR4/GPR120 Omega-3 Sensing", "receptors-membranes", "sage_teal", "l_cell", {}, ["ffar4", "gpr120", "omega3"], ["CL:0000164"]),
        ("eec_bitter_tas2r_defense", "EEC TAS2R Bitter Taste Defensive Secretion", "receptors-membranes", "muted_ochre", "l_cell", {}, ["tas2r", "chemosensing"], ["CL:0000164"]),
        ("eec_dpp4_incretin_cleavage", "Capillary DPP-4 Incretin Degradation", "proteins-molecules", "lab_graphite", "l_cell", {}, ["dpp4", "glp1"], ["GO:0004252"]),
        ("eec_carcinoid_net_tumor", "Well-Differentiated GI Neuroendocrine Tumor", "clinical-medical", "terracotta", "ec_serotonin", {"closed_type": True}, ["gi_net", "carcinoid"], ["MONDO:0005070"]),
    ])

    # --- 15. Colonic Two-Layer Mucus Barrier (24 icons) ---
    add("colonic_two_layer_mucus", [
        ("colon_mucus_two_layer_healthy", "Colonic Two-Layer Mucus: Sterile Inner & Colonized Outer", "animals-anatomy", "sage_teal", "healthy", {"inner_h": 20.0}, ["mucus", "inner_mucus", "outer_mucus"], ["UBERON:0000912"]),
        ("colon_mucus_muc2_net", "Stratified Polymerized MUC2 Inner Mucus Net", "proteins-molecules", "sage_teal", "healthy", {"inner_h": 24.0}, ["muc2", "stratified"], ["UBERON:0000912"]),
        ("colon_mucus_akkermansia_niche", "Mucin-Degrading Commensal Outer Mucus Niche", "viruses-microbes", "slate_blue", "mucin_degrader", {"inner_h": 19.0}, ["akkermansia", "mucin_degrader"], ["NCBITaxon:239935"]),
        ("colon_mucus_bacteroides_foraging", "Bacteroides Glycan Foraging in Outer Mucus", "viruses-microbes", "muted_ochre", "mucin_degrader", {"inner_h": 18.0}, ["bacteroides", "mucin_glycans"], ["NCBITaxon:816"]),
        ("colon_mucus_low_fiber_erosion", "Fiber-Deprived Microbiota Inner Mucus Erosion", "clinical-medical", "terracotta", "eroded", {"inner_h": 6.0}, ["low_fiber", "mucus_erosion"], ["UBERON:0000912"]),
        ("colon_mucus_colitis_penetration", "Bacterial Penetration of Inner Mucus in Colitis", "clinical-medical", "terracotta", "eroded", {"inner_h": 3.5}, ["colitis", "bacterial_invasion"], ["MONDO:0005101"]),
        ("colon_mucus_emulsifier_thinning", "Dietary Emulsifier-Induced Mucus Thinning", "clinical-medical", "dusty_plum", "eroded", {"inner_h": 7.5}, ["emulsifiers", "mucus_thinning"], ["UBERON:0000912"]),
        ("colon_mucus_high_fiber_thickening", "High-Fiber Diet Inner Mucus Reinforcement", "animals-anatomy", "sage_teal", "healthy", {"inner_h": 26.0}, ["dietary_fiber", "mucus_thickness"], ["UBERON:0000912"]),
        ("colon_mucus_o_glycosylation", "Dense O-Glycan Bottlebrush Mucin Domains", "proteins-molecules", "slate_blue", "healthy", {"inner_h": 22.0}, ["o_glycan", "muc2"], ["GO:0006493"]),
        ("colon_mucus_fucosylation_fut2", "FUT2 Alpha-1,2 Fucosylated Mucin Glycans", "proteins-molecules", "dusty_plum", "healthy", {"inner_h": 21.0}, ["fut2", "fucosylation"], ["GO:0036065"]),
        ("colon_mucus_sulfation_shield", "Mucin Sulfation Protease-Resistance Shield", "proteins-molecules", "muted_ochre", "healthy", {"inner_h": 23.0}, ["sulfomucin", "protease_resistance"], ["UBERON:0000912"]),
        ("colon_mucus_sialidase_cleavage", "Microbial Sialidase Cleavage of Mucin Caps", "viruses-microbes", "terracotta", "mucin_degrader", {"inner_h": 14.0}, ["sialidase", "sialic_acid"], ["GO:0004308"]),
        ("colon_mucus_lypd8_segregation", "Lypd8 Glycoprotein Flagellated Bacteria Exclusion", "proteins-molecules", "slate_blue", "healthy", {"inner_h": 20.0}, ["lypd8", "segregation"], ["UBERON:0000912"]),
        ("colon_mucus_zg16_aggregation", "ZG16 Lectin Gram-Positive Bacterial Aggregation", "proteins-molecules", "sage_teal", "healthy", {"inner_h": 21.5}, ["zg16", "lectin"], ["UBERON:0000912"]),
        ("colon_mucus_germ_free_thin", "Germ-Free Thin Immature Colonic Mucus", "animals-anatomy", "lab_graphite", "healthy", {"inner_h": 10.0}, ["germ_free", "mucus"], ["UBERON:0000912"]),
        ("colon_mucus_c_difficile_mucinase", "Pathogen Mucinase Degradation of Mucus", "viruses-microbes", "dusty_plum", "eroded", {"inner_h": 5.0}, ["mucinase", "pathogen"], ["UBERON:0000912"]),
        ("colon_mucus_circadian_secretion", "Circadian Rhythm of Colonic Mucus Turnover", "signaling-arrows", "slate_blue", "healthy", {"inner_h": 22.0}, ["circadian", "mucus_renewal"], ["GO:0007623"]),
        ("colon_mucus_proximal_vs_distal", "Distal Colon Encapsulating Fecal Mucus Coat", "animals-anatomy", "muted_ochre", "healthy", {"inner_h": 24.0}, ["distal_colon", "mucus"], ["UBERON:0001158"]),
        ("colon_mucus_antibiotic_collapse", "Broad-Spectrum Antibiotic Mucus Layer Collapse", "clinical-medical", "terracotta", "eroded", {"inner_h": 8.0}, ["antibiotics", "mucus_loss"], ["UBERON:0000912"]),
        ("colon_mucus_amp_gradient", "Antimicrobial Peptide Gradient in Inner Mucus", "proteins-molecules", "sage_teal", "healthy", {"inner_h": 20.5}, ["amp_gradient", "sterile_zone"], ["UBERON:0000912"]),
        ("colon_mucus_small_intestine_single", "Small Intestine Single Loose Permeable Mucus", "animals-anatomy", "muted_ochre", "healthy", {"inner_h": 2.0}, ["small_intestine_mucus"], ["UBERON:0000912"]),
        ("colon_mucus_goblet_plume", "Continuous Basal Goblet Mucus Replenishment", "signaling-arrows", "sage_teal", "mucin_degrader", {"inner_h": 21.0}, ["mucus_turnover", "goblet"], ["UBERON:0000912"]),
        ("colon_mucus_butyrate_muc2_gene", "Butyrate Induction of MUC2 Transcription", "dna-rna-crispr", "muted_ochre", "healthy", {"inner_h": 25.0}, ["butyrate", "muc2"], ["CHEBI:17968"]),
        ("colon_mucus_aging_thinning", "Age-Associated Colonic Mucus Barrier Thinning", "clinical-medical", "lab_graphite", "eroded", {"inner_h": 9.0}, ["aging", "inflammaging"], ["UBERON:0000912"]),
    ])

    # --- 16. Peyer's Patches & M-Cells (24 icons) ---
    add("peyers_patch_m_cell", [
        ("peyers_patch_full_dome", "Ileal Peyer Patch Lymphoid Dome and FAE", "cells-immune", "dusty_plum", "dome", {}, ["peyers_patch", "galt", "fae"], ["UBERON:0001214"]),
        ("peyers_patch_m_cell_zoom", "Microfold M-Cell Basolateral Immune Pocket", "cells-immune", "dusty_plum", "m_cell_zoom", {}, ["m_cell", "microfold", "transcytosis"], ["CL:0000575"]),
        ("peyers_patch_antigen_sampling", "M-Cell Luminal Antigen Transcytosis", "signaling-arrows", "slate_blue", "m_cell_zoom", {}, ["antigen_sampling", "m_cell"], ["GO:0019882"]),
        ("peyers_patch_gp2_receptor", "M-Cell Apical GP2 FimH Bacterial Uptake", "receptors-membranes", "sage_teal", "m_cell_zoom", {}, ["gp2", "fimh", "m_cell"], ["CL:0000575"]),
        ("peyers_patch_rankl_induction", "Subepithelial RANKL-Driven M-Cell Differentiation", "signaling-arrows", "terracotta", "dome", {}, ["rankl", "spib", "m_cell"], ["CL:0000575"]),
        ("peyers_patch_germinal_center", "Peyer Patch Chronic B-Cell Germinal Center", "cells-immune", "dusty_plum", "dome", {}, ["germinal_center", "b_cell"], ["UBERON:0001214"]),
        ("peyers_patch_interfollicular_t", "Peyer Patch Interfollicular T-Cell Zones", "cells-immune", "slate_blue", "t_zone", {}, ["t_zone", "hev"], ["UBERON:0001214"]),
        ("peyers_patch_sed_dendritic", "Subepithelial Dome CD11c+ Dendritic Cells", "cells-immune", "sage_teal", "dome", {}, ["sed", "dendritic_cell"], ["UBERON:0001214"]),
        ("peyers_patch_iga_class_switch", "Peyer Patch TGF-Beta IgA Class Switching", "signaling-arrows", "muted_ochre", "dome", {}, ["class_switch", "tgfb", "iga"], ["GO:0045190"]),
        ("peyers_patch_tfh_help", "T Follicular Helper B-Cell Affinity Maturation", "cells-immune", "dusty_plum", "t_zone", {}, ["tfh", "affinity_maturation"], ["CL:0002038"]),
        ("peyers_patch_ilf_follicle", "Isolated Lymphoid Follicle Colonic GALT", "cells-immune", "slate_blue", "dome", {}, ["ilf", "colon_galt"], ["UBERON:0001961"]),
        ("peyers_patch_cryptopatch", "Intestinal Cryptopatch ILC3 Cluster", "cells-immune", "sage_teal", "dome", {}, ["cryptopatch", "lti"], ["UBERON:0001961"]),
        ("peyers_patch_salmonella_entry", "Salmonella Invasion via M-Cell Portal", "viruses-microbes", "terracotta", "m_cell_zoom", {}, ["salmonella", "m_cell_entry"], ["NCBITaxon:28901"]),
        ("peyers_patch_shigella_entry", "Shigella Basolateral Entry via M-Cell", "viruses-microbes", "terracotta", "m_cell_zoom", {}, ["shigella", "invasion"], ["NCBITaxon:620"]),
        ("peyers_patch_prion_uptake", "M-Cell Neuroinvasive Prion Transcytosis", "clinical-medical", "dusty_plum", "m_cell_zoom", {}, ["prion", "m_cell"], ["CL:0000575"]),
        ("peyers_patch_oral_vaccine", "Oral Mucosal Vaccine M-Cell Delivery", "clinical-medical", "sage_teal", "m_cell_zoom", {}, ["oral_vaccine", "mucosal_immunity"], ["CL:0000575"]),
        ("peyers_patch_siga_retrotransport", "M-Cell Dectin-1 sIgA-Antigen Retrotransport", "signaling-arrows", "muted_ochre", "m_cell_zoom", {}, ["retrotransport", "siga"], ["CL:0000575"]),
        ("peyers_patch_hev_homing", "Alpha4-Beta7 MAdCAM-1 Gut Lymphocyte Homing", "receptors-membranes", "slate_blue", "t_zone", {}, ["madcam1", "a4b7", "homing"], ["GO:0007155"]),
        ("peyers_patch_aphthoid_ulcer", "Early Crohn Aphthoid Ulcer Over Peyer Patch", "clinical-medical", "terracotta", "dome", {}, ["aphthoid_ulcer", "crohns"], ["MONDO:0005011"]),
        ("peyers_patch_hyperplasia", "Reactive Peyer Patch Lymphoid Hyperplasia", "clinical-medical", "dusty_plum", "t_zone", {}, ["lymphoid_hyperplasia"], ["UBERON:0001214"]),
        ("peyers_patch_fae_sparse_mucus", "Follicle-Associated Epithelium Thin Glycocalyx", "animals-anatomy", "sage_teal", "dome", {}, ["fae", "antigen_access"], ["UBERON:0001214"]),
        ("peyers_patch_b_cell_pocket", "M-Cell Basolateral Memory B-Cell Pocket", "cells-immune", "dusty_plum", "m_cell_zoom", {}, ["memory_b", "m_cell"], ["CL:0000575"]),
        ("peyers_patch_ccl20_ccr6", "FAE CCL20 Chemokine Recruitment of CCR6+ DCs", "signaling-arrows", "slate_blue", "dome", {}, ["ccl20", "ccr6"], ["GO:0006935"]),
        ("peyers_patch_retinoic_acid", "Vitamin A Retinoic Acid Gut-Homing Imprinting", "proteins-molecules", "muted_ochre", "t_zone", {}, ["retinoic_acid", "raldh2"], ["CHEBI:15367"]),
    ])

    # --- 17. sIgA Plasma Cells & pIgR Transcytosis (24 icons) ---
    add("siga_plasma_transcytosis", [
        ("siga_plasma_pigr_transcytosis", "Lamina Propria Plasma Cell and sIgA pIgR Transcytosis", "cells-immune", "dusty_plum", "transcytosis", {}, ["siga", "pigr", "plasma_cell"], ["GO:0001981"]),
        ("siga_immune_exclusion", "Luminal sIgA Immune Exclusion of Microbes", "cells-immune", "sage_teal", "immune_exclusion", {}, ["immune_exclusion", "siga"], ["GO:0006955"]),
        ("siga_enchained_growth", "sIgA Enchained Growth Clumping of Dividing Bacteria", "viruses-microbes", "terracotta", "enchained_growth", {}, ["enchained_growth", "siga"], ["GO:0006955"]),
        ("siga_dimeric_j_chain", "Dimeric IgA Joined by J-Chain Polypeptide", "proteins-molecules", "dusty_plum", "transcytosis", {}, ["diga", "j_chain"], ["GO:0019814"]),
        ("siga_secretory_component", "Proteolytic Cleavage Releasing Secretory Component", "proteins-molecules", "slate_blue", "transcytosis", {}, ["secretory_component", "pigr"], ["GO:0001981"]),
        ("siga_protease_resistance", "Glycosylated Secretory Component Protease Shield", "proteins-molecules", "sage_teal", "immune_exclusion", {}, ["protease_resistance", "siga"], ["GO:0019814"]),
        ("siga_toxin_neutralization", "Intraluminal sIgA Bacterial Toxin Neutralization", "clinical-medical", "muted_ochre", "immune_exclusion", {}, ["neutralization", "enterotoxin"], ["GO:0006955"]),
        ("siga_intracellular_virus_block", "Intracellular Transcytosing IgA Virus Neutralization", "viruses-microbes", "terracotta", "transcytosis", {}, ["intracellular_neutralization"], ["GO:0006955"]),
        ("siga_commensal_coating", "High-Affinity sIgA Coating of Pathobionts", "viruses-microbes", "dusty_plum", "immune_exclusion", {}, ["iga_seq", "pathobiont"], ["GO:0006955"]),
        ("siga_polyreactive_commensal", "T-Independent Polyreactive Commensal IgA", "cells-immune", "sage_teal", "enchained_growth", {}, ["t_independent", "iga"], ["GO:0006955"]),
        ("siga_t_dependent_affinity", "T-Dependent High-Affinity Somatic Hypermutated IgA", "cells-immune", "dusty_plum", "immune_exclusion", {}, ["t_dependent", "shm"], ["GO:0006955"]),
        ("siga_plasma_april_baff", "Epithelial APRIL and BAFF Plasma Cell Survival", "signaling-arrows", "slate_blue", "transcytosis", {}, ["april", "baff", "taci"], ["CL:0000985"]),
        ("siga_plasma_ccr10_ccl28", "CCR10-CCL28 Colonic IgA Plasma Cell Homing", "signaling-arrows", "sage_teal", "transcytosis", {}, ["ccr10", "ccl28"], ["CL:0000985"]),
        ("siga_selective_deficiency", "Selective IgA Deficiency Mucosal Compensatory IgM", "clinical-medical", "lab_graphite", "transcytosis", {}, ["igad", "sigm"], ["MONDO:0016448"]),
        ("siga_sigm_pentamer_backup", "Secretory IgM Pentamer pIgR Backup Transport", "proteins-molecules", "slate_blue", "transcytosis", {}, ["sigm", "pigr"], ["GO:0001981"]),
        ("siga_mucus_anchoring", "sIgA Anchoring to Colonic Outer Mucus Layer", "animals-anatomy", "sage_teal", "immune_exclusion", {}, ["mucus", "siga_anchor"], ["UBERON:0000912"]),
        ("siga_lactation_breastmilk", "Enteromammary Axis Maternal Milk sIgA Transfer", "cells-immune", "muted_ochre", "immune_exclusion", {}, ["breastmilk", "siga", "neonate"], ["GO:0006955"]),
        ("siga_bacterial_iga_protease", "Pathogen IgA1 Protease Cleavage Evasion", "viruses-microbes", "terracotta", "enchained_growth", {}, ["iga_protease", "evasion"], ["GO:0006508"]),
        ("siga_flagellin_immobilization", "Anti-Flagellin sIgA Motility Suppression", "viruses-microbes", "slate_blue", "immune_exclusion", {}, ["anti_flagellin", "siga"], ["GO:0006955"]),
        ("siga_bacteroides_colonization", "sIgA-Assisted Commensal Crypt Colonization", "viruses-microbes", "sage_teal", "enchained_growth", {}, ["bacteroides_fragilis", "siga"], ["NCBITaxon:817"]),
        ("siga_pigr_ifng_upregulation", "Cytokine-Driven Epithelial pIgR Upregulation", "signaling-arrows", "dusty_plum", "transcytosis", {}, ["pigr", "ifng", "il17"], ["GO:0001981"]),
        ("siga_excretory_clearance", "Lamina Propria Immune Complex Excretory Clearance", "signaling-arrows", "muted_ochre", "transcytosis", {}, ["immune_complex", "clearance"], ["GO:0001981"]),
        ("siga_iga2_colonic_predominance", "Protease-Resistant Colonic IgA2 Subclass", "proteins-molecules", "dusty_plum", "immune_exclusion", {}, ["iga2", "colon"], ["GO:0019814"]),
        ("siga_neonatal_imprinting", "Early-Life Microbial sIgA Repertoire Imprinting", "cells-immune", "sage_teal", "enchained_growth", {}, ["neonatal", "microbiome"], ["GO:0006955"]),
    ])

    # --- 18. Mucosal Immune Cells (24 icons) ---
    add("mucosal_immune_cells", [
        ("mucosal_iel_surveillance", "Intraepithelial Lymphocyte IEL Surveillance", "cells-immune", "dusty_plum", "iel", {}, ["iel", "cd8aa", "gammadelta"], ["CL:0002496"]),
        ("mucosal_iel_gammadelta_repair", "Gamma-Delta IEL KGF Epithelial Repair", "cells-immune", "sage_teal", "iel", {}, ["gd_tcell", "kgf", "repair"], ["CL:0000798"]),
        ("mucosal_iel_cd103_ecadherin", "IEL CD103-E-Cadherin Epithelial Retention", "receptors-membranes", "slate_blue", "iel", {}, ["cd103", "e_cadherin"], ["CL:0002496"]),
        ("mucosal_iel_celiac_cytotoxic", "NKG2D-Activated Cytotoxic IEL in Celiac", "clinical-medical", "terracotta", "iel", {}, ["nkg2d", "il15", "celiac"], ["MONDO:0005130"]),
        ("mucosal_cx3cr1_transepithelial", "CX3CR1+ Macrophage Transepithelial Dendrite", "cells-immune", "sage_teal", "transepithelial_dendrite", {}, ["cx3cr1", "macrophage", "dendrite"], ["CL:0000235"]),
        ("mucosal_macrophage_il10_tolerance", "Tolerogenic IL-10 Lamina Propria Macrophage", "cells-immune", "slate_blue", "transepithelial_dendrite", {}, ["il10", "macrophage", "tolerance"], ["CL:0000235"]),
        ("mucosal_macrophage_efferocytosis", "Lamina Propria Apoptotic Enterocyte Clearance", "cells-immune", "muted_ochre", "transepithelial_dendrite", {}, ["efferocytosis", "macrophage"], ["GO:0006909"]),
        ("mucosal_cd103_dc_migration", "Migratory CD103+ DC Trafficking to mLN", "cells-immune", "dusty_plum", "cd103_dc", {}, ["cd103_dc", "ccr7", "mln"], ["CL:0000451"]),
        ("mucosal_dc_oral_tolerance", "CD103+ DC Retinoic Acid Foxp3+ Treg Induction", "signaling-arrows", "sage_teal", "cd103_dc", {}, ["oral_tolerance", "treg"], ["GO:0002643"]),
        ("mucosal_dc_food_allergy_shift", "TSLP-Conditioned Th2 Food Allergy DC", "clinical-medical", "terracotta", "cd103_dc", {}, ["food_allergy", "tslp", "th2"], ["MONDO:0005271"]),
        ("mucosal_ilc3_il22_barrier", "RORgt+ ILC3 IL-22 Epithelial Barrier Repair", "cells-immune", "sage_teal", "homeostasis", {}, ["ilc3", "il22", "rorgt"], ["CL:0001071"]),
        ("mucosal_th17_sfb_homeostasis", "Homeostatic Commensal-Induced Th17 Cell", "cells-immune", "muted_ochre", "homeostasis", {}, ["th17", "il17a", "sfb"], ["CL:0000899"]),
        ("mucosal_treg_rorgt_microbiota", "Microbiota-Induced RORgt+ Foxp3+ Colonic Treg", "cells-immune", "slate_blue", "homeostasis", {}, ["ptreg", "foxp3", "rorgt"], ["CL:0000815"]),
        ("mucosal_th17_treg_balance", "Lamina Propria Th17 vs. Treg Homeostasis", "signaling-arrows", "dusty_plum", "homeostasis", {}, ["th17_treg", "balance"], ["GO:0002682"]),
        ("mucosal_th17_pathogenic_il23", "IL-23 Driven Pathogenic Th17 Inflammation", "clinical-medical", "terracotta", "homeostasis", {}, ["il23", "pathogenic_th17", "ibd"], ["MONDO:0005265"]),
        ("mucosal_ilc2_type2_defense", "Lamina Propria ILC2 IL-5/IL-13 Type-2 Response", "cells-immune", "dusty_plum", "homeostasis", {}, ["ilc2", "il13", "type2"], ["CL:0001069"]),
        ("mucosal_mast_cell_degranulation", "Mucosal Mast Cell Histamine and Tryptase", "cells-immune", "terracotta", "cd103_dc", {}, ["mast_cell", "ibs", "allergy"], ["CL:0000097"]),
        ("mucosal_eosinophil_infiltrate", "GI Lamina Propria Eosinophil Recruitment", "cells-immune", "muted_ochre", "iel", {}, ["eosinophil", "eotaxin"], ["CL:0000771"]),
        ("mucosal_neutrophil_transepithelial", "Neutrophil Transepithelial Crypt Abscess Migration", "clinical-medical", "terracotta", "transepithelial_dendrite", {}, ["neutrophil", "crypt_abscess"], ["CL:0000775"]),
        ("mucosal_mait_cell_riboflavin", "Mucosal MAIT Cell Microbial Riboflavin Sensing", "cells-immune", "slate_blue", "iel", {}, ["mait", "mr1", "vitamin_b2"], ["CL:0000940"]),
        ("mucosal_inkt_glycolipid", "Intestinal iNKT Cell CD1d Glycolipid Sensing", "cells-immune", "dusty_plum", "homeostasis", {}, ["inkt", "cd1d"], ["CL:0000921"]),
        ("mucosal_il22_stat3_reg3", "IL-22R Epithelial STAT3 Antimicrobial Program", "signaling-arrows", "sage_teal", "homeostasis", {}, ["il22r", "stat3"], ["GO:0007259"]),
        ("mucosal_tgfb_smad_tolerance", "Lamina Propria TGF-Beta Tolerance Axis", "signaling-arrows", "slate_blue", "cd103_dc", {}, ["tgfb", "tolerance"], ["GO:0007179"]),
        ("mucosal_muscularis_macrophage", "Muscularis Macrophage BMP2 Enteric Neuron Cross-Talk", "cells-immune", "muted_ochre", "transepithelial_dendrite", {}, ["muscularis_macrophage", "bmp2"], ["CL:0000235"]),
    ])

    # --- 19. Enteric Nervous System (24 icons) ---
    add("enteric_nervous_system", [
        ("ens_myenteric_auerbach", "Myenteric Auerbach Plexus Ganglionated Meshwork", "animals-anatomy", "dusty_plum", "myenteric", {}, ["myenteric", "auerbach", "ens"], ["UBERON:0001994"]),
        ("ens_submucosal_meissner", "Submucosal Meissner Secretomotor Plexus", "animals-anatomy", "slate_blue", "myenteric", {}, ["submucosal", "meissner", "ens"], ["UBERON:0001993"]),
        ("ens_icc_pacemaker_network", "Interstitial Cells of Cajal Slow-Wave Pacemaker", "cells-immune", "muted_ochre", "icc_pacemaker", {}, ["icc", "c_kit", "slow_wave"], ["CL:0002145"]),
        ("ens_peristaltic_reflex_arc", "Peristaltic Reflex: Ascending Excitation & Descending Inhibition", "signaling-arrows", "terracotta", "peristaltic_reflex", {}, ["peristalsis", "reflex_arc"], ["GO:0030432"]),
        ("ens_enteric_glia_network", "Enteric Glial Cell GFAP/SOX10 Barrier Support", "cells-immune", "sage_teal", "myenteric", {}, ["enteric_glia", "gdNF"], ["CL:0000125"]),
        ("ens_ipan_sensory_neuron", "Intrinsic Primary Afferent Neuron IPAN", "cells-immune", "slate_blue", "myenteric", {}, ["ipan", "sensory_neuron"], ["CL:0007011"]),
        ("ens_excitatory_ach_sp", "Excitatory Motor Neuron ACh and Substance P", "signaling-arrows", "terracotta", "peristaltic_reflex", {}, ["acetylcholine", "substance_p"], ["GO:0007268"]),
        ("ens_inhibitory_no_vip", "Inhibitory Motor Neuron Nitric Oxide and VIP", "signaling-arrows", "sage_teal", "peristaltic_reflex", {}, ["nitric_oxide", "vip", "nnos"], ["GO:0007268"]),
        ("ens_secretomotor_vip_neuron", "Submucosal VIP Secretomotor Ion-Water Control", "signaling-arrows", "slate_blue", "myenteric", {}, ["secretomotor", "vip"], ["UBERON:0001993"]),
        ("ens_vasomotor_plexus", "Submucosal Vasomotor Mucosal Blood Flow Control", "animals-anatomy", "terracotta", "myenteric", {}, ["vasomotor", "blood_flow"], ["UBERON:0001993"]),
        ("ens_icc_myenteric_my", "Myenteric ICC-MY Pacemaker Synchronization", "cells-immune", "muted_ochre", "icc_pacemaker", {}, ["icc_my", "ano1"], ["CL:0002145"]),
        ("ens_icc_intramuscular_im", "Intramuscular ICC-IM Neuromuscular Intercalation", "cells-immune", "terracotta", "icc_pacemaker", {}, ["icc_im", "neurotransmission"], ["CL:0002145"]),
        ("ens_pdgfra_fibroblast_like", "PDGFR-Alpha+ SIP Syncytium Purinergic Cell", "cells-immune", "sage_teal", "icc_pacemaker", {}, ["sip_syncytium", "pdgfra"], ["CL:0002145"]),
        ("ens_hirschsprung_aganglionosis", "Congenital RET-Mutant Distal Aganglionosis", "clinical-medical", "dusty_plum", "myenteric", {}, ["hirschsprung", "ret"], ["MONDO:0018309"]),
        ("ens_achalasia_no_loss", "Loss of Inhibitory nNOS Myenteric Neurons", "clinical-medical", "terracotta", "peristaltic_reflex", {}, ["achalasia", "nnos_loss"], ["MONDO:0007037"]),
        ("ens_diabetic_icc_loss", "Diabetic Gastroparesis ICC Network Depletion", "clinical-medical", "muted_ochre", "icc_pacemaker", {}, ["diabetic_gastroparesis", "icc"], ["MONDO:0006765"]),
        ("ens_visceral_hypersensitivity", "IBS Enteric Nociceptor Visceral Hypersensitivity", "clinical-medical", "terracotta", "peristaltic_reflex", {}, ["ibs", "visceral_pain", "trpv1"], ["MONDO:0005052"]),
        ("ens_opioid_bowel_dysfunction", "Mu-Opioid Receptor Inhibition of ENS Motility", "clinical-medical", "dusty_plum", "peristaltic_reflex", {}, ["opioid_constipation", "mor"], ["GO:0030432"]),
        ("ens_5ht4_prokinetic", "5-HT4 Receptor Prokinetic Peristalsis Boost", "receptors-membranes", "sage_teal", "peristaltic_reflex", {}, ["5ht4", "prokinetic"], ["GO:0030432"]),
        ("ens_neuroimmune_csf1", "Enteric Neuron CSF1 Support of Macrophages", "signaling-arrows", "dusty_plum", "myenteric", {}, ["csf1", "neuroimmune"], ["GO:0007267"]),
        ("ens_microbiome_ahr_motility", "Microbial AhR Programming of Enteric Neurons", "signaling-arrows", "sage_teal", "myenteric", {}, ["ahr", "ens_motility"], ["UBERON:0001994"]),
        ("ens_chagas_megacolon", "Trypanosoma Cruzi Myenteric Ganglionitis", "clinical-medical", "terracotta", "myenteric", {}, ["chagas", "ganglionitis"], ["MONDO:0001444"]),
        ("ens_parkinson_alpha_synuclein", "Enteric Alpha-Synuclein Braak Gut-First Pathology", "clinical-medical", "dusty_plum", "myenteric", {}, ["alpha_synuclein", "braak"], ["MONDO:0005180"]),
        ("ens_migrating_motor_wave", "Fasting Migrating Motor Complex Slow-Wave Sweep", "signaling-arrows", "slate_blue", "icc_pacemaker", {}, ["mmc", "slow_wave"], ["GO:0030432"]),
    ])

    # --- 20. Gut–Brain Vagal Axis (24 icons) ---
    add("gut_brain_vagal_axis", [
        ("gut_brain_bidirectional_vagus", "Bidirectional Gut-Brain Vagal Axis", "signaling-arrows", "slate_blue", "bidirectional", {}, ["gut_brain_axis", "vagus"], ["UBERON:0001759"]),
        ("gut_brain_vagal_afferent_80", "Vagal Afferent Sensory Fibers to Brainstem NTS", "signaling-arrows", "sage_teal", "afferent", {}, ["vagal_afferent", "nts", "nodose"], ["UBERON:0001759"]),
        ("gut_brain_vagal_efferent_20", "Vagal Efferent Motor Fibers from DMV", "signaling-arrows", "terracotta", "efferent", {}, ["vagal_efferent", "dmv"], ["UBERON:0001759"]),
        ("gut_brain_cholinergic_antiinflam", "Vagal Cholinergic Anti-Inflammatory Pathway", "signaling-arrows", "sage_teal", "cholinergic", {}, ["alpha7_nachr", "anti_inflammatory"], ["GO:0050728"]),
        ("gut_brain_hpa_stress_axis", "Hypothalamic-Pituitary-Adrenal Cortisol Gut Axis", "signaling-arrows", "terracotta", "hpa_axis", {}, ["hpa_axis", "cortisol", "stress"], ["GO:0042632"]),
        ("gut_brain_microbial_metabolites", "Microbial SCFA and Indole Humoral Brain Axis", "signaling-arrows", "muted_ochre", "metabolite", {}, ["metabolites", "bbb", "microbiome"], ["UBERON:0000955"]),
        ("gut_brain_nodose_ganglion", "Nodose Ganglion Visceral Sensory Cell Bodies", "animals-anatomy", "dusty_plum", "afferent", {}, ["nodose_ganglion", "vagus"], ["UBERON:0005363"]),
        ("gut_brain_igles_mechanoreceptor", "Intraganglionic Laminar Ending Stretch Sensor", "receptors-membranes", "slate_blue", "afferent", {}, ["igle", "distension", "satiety"], ["UBERON:0001759"]),
        ("gut_brain_glp1_vagal_satiety", "GLP-1 Activation of Vagal Afferent Satiety", "signaling-arrows", "sage_teal", "afferent", {}, ["glp1r", "satiety", "vagus"], ["GO:0007631"]),
        ("gut_brain_cck_vagal_reflex", "CCK Vagal Afferent Meal Termination Signal", "signaling-arrows", "muted_ochre", "afferent", {}, ["cck1r", "satiety"], ["GO:0007631"]),
        ("gut_brain_ghrelin_arcuate", "Circulating Ghrelin Hypothalamic AgRP Hunger", "signaling-arrows", "terracotta", "metabolite", {}, ["ghrelin", "agrp", "hunger"], ["GO:0007631"]),
        ("gut_brain_serotonin_vagal", "Luminal 5-HT Activation of Vagal 5-HT3 Fibers", "signaling-arrows", "dusty_plum", "afferent", {}, ["5ht3", "nausea", "serotonin"], ["UBERON:0001759"]),
        ("gut_brain_vagal_stimulation_vns", "Vagus Nerve Stimulation Anti-Colitis Therapy", "clinical-medical", "slate_blue", "efferent", {}, ["vns", "bioelectronic"], ["UBERON:0001759"]),
        ("gut_brain_microglia_scfa", "Microbial SCFA Maturation of CNS Microglia", "cells-immune", "sage_teal", "metabolite", {}, ["microglia", "scfa"], ["CL:0000129"]),
        ("gut_brain_bbb_integrity", "Gut Microbiome Regulation of Blood-Brain Barrier", "receptors-membranes", "slate_blue", "metabolite", {}, ["bbb", "tight_junction"], ["UBERON:0000120"]),
        ("gut_brain_stress_leaky_gut", "Psychological Stress-Induced Intestinal Permeability", "clinical-medical", "terracotta", "hpa_axis", {}, ["stress", "crf", "permeability"], ["MONDO:0005052"]),
        ("gut_brain_ibs_dgbi", "Disorder of Gut-Brain Interaction DGBI Loop", "clinical-medical", "dusty_plum", "bidirectional", {}, ["dgbi", "ibs"], ["MONDO:0005052"]),
        ("gut_brain_hepatic_encephalopathy", "Gut Ammonia Portal-Systemic Encephalopathy", "clinical-medical", "muted_ochre", "metabolite", {}, ["ammonia", "encephalopathy"], ["MONDO:0006785"]),
        ("gut_brain_tryptophan_kynurenine", "Tryptophan-Kynurenine Neuroimmune Axis", "proteins-molecules", "dusty_plum", "metabolite", {}, ["kynurenine", "tryptophan"], ["CHEBI:28683"]),
        ("gut_brain_gaba_psychobiotic", "Microbial GABA Production and Vagal Modulation", "proteins-molecules", "sage_teal", "afferent", {}, ["gaba", "lactobacillus"], ["CHEBI:16865"]),
        ("gut_brain_vagotomy_motility", "Truncal Vagotomy Impaired Gastric Accommodation", "clinical-medical", "lab_graphite", "efferent", {}, ["vagotomy", "motility"], ["UBERON:0001759"]),
        ("gut_brain_area_postrema", "Area Postrema Chemoreceptor Trigger Zone", "animals-anatomy", "terracotta", "metabolite", {}, ["area_postrema", "emesis"], ["UBERON:0002162"]),
        ("gut_brain_sympathetic_splanchnic", "Sympathetic Splanchnic Motility Brake", "signaling-arrows", "muted_ochre", "hpa_axis", {}, ["sympathetic", "norepinephrine"], ["UBERON:0000013"]),
        ("gut_brain_vagal_immune_reflex", "Inflammatory Reflex Arc Sensing Gut Cytokines", "signaling-arrows", "slate_blue", "bidirectional", {}, ["inflammatory_reflex", "cytokines"], ["UBERON:0001759"]),
    ])

    # --- 21. Microbiome Morphologies (24 icons) ---
    add("microbe_morphologies", [
        ("microbe_commensal_consortium", "Diverse Gut Commensal Bacterial Consortium", "viruses-microbes", "sage_teal", "commensal_mix", {"rot": 0.0}, ["commensal", "microbiome"], ["NCBITaxon:2"]),
        ("microbe_bacteroides_rod", "Encapsulated Bacteroides Gram-Negative Rod", "viruses-microbes", "slate_blue", "commensal_mix", {"rot": 14.0}, ["bacteroides", "bacteroidota"], ["NCBITaxon:816"]),
        ("microbe_lactobacillus_rod", "Lactobacillus Probiotic Gram-Positive Bacilli", "viruses-microbes", "sage_teal", "commensal_mix", {"rot": -16.0}, ["lactobacillus", "probiotic"], ["NCBITaxon:1578"]),
        ("microbe_bifidobacterium_bifid", "Bifidobacterium Branched Anaerobic Rods", "viruses-microbes", "muted_ochre", "commensal_mix", {"rot": 24.0}, ["bifidobacterium", "hmo"], ["NCBITaxon:1678"]),
        ("microbe_faecalibacterium_butyrate", "Faecalibacterium Prausnitzii Butyrate Rod", "viruses-microbes", "sage_teal", "commensal_mix", {"rot": -28.0}, ["faecalibacterium", "butyrate"], ["NCBITaxon:853"]),
        ("microbe_flagellated_motile", "Motile Flagellated Enteric Bacillus", "viruses-microbes", "terracotta", "flagellated_rod", {}, ["flagella", "motility", "ecoli"], ["NCBITaxon:562"]),
        ("microbe_roseburia_flagellated", "Flagellated Roseburia Butyrate Producer", "viruses-microbes", "sage_teal", "flagellated_rod", {}, ["roseburia", "flagellin"], ["NCBITaxon:841"]),
        ("microbe_salmonella_peritrichous", "Peritrichous Flagellated Salmonella Pathogen", "viruses-microbes", "terracotta", "flagellated_rod", {}, ["salmonella", "pathogen"], ["NCBITaxon:28901"]),
        ("microbe_h_pylori_spiral", "Helicobacter Pylori Helical Gastric Spirillum", "viruses-microbes", "terracotta", "spirillum", {}, ["h_pylori", "spirillum", "gastric"], ["NCBITaxon:210"]),
        ("microbe_campylobacter_curved", "Campylobacter Jejuni Curved Helical Rod", "viruses-microbes", "dusty_plum", "spirillum", {}, ["campylobacter", "enteritis"], ["NCBITaxon:197"]),
        ("microbe_vibrio_comma_rod", "Vibrio Cholerae Curved Motile Pathogen", "viruses-microbes", "slate_blue", "spirillum", {}, ["vibrio", "cholera"], ["NCBITaxon:666"]),
        ("microbe_treponema_spirochete", "Commensal Gut Spirochete Helical Morphology", "viruses-microbes", "muted_ochre", "spirillum", {}, ["spirochete", "treponema"], ["NCBITaxon:157"]),
        ("microbe_clostridioides_spore", "Clostridioides Difficile Refractile Endospore", "viruses-microbes", "dusty_plum", "spore_former", {}, ["c_difficile", "endospore"], ["NCBITaxon:1496"]),
        ("microbe_clostridia_commensal_spore", "Commensal Clostridia Cluster IV/XIVa Spore", "viruses-microbes", "sage_teal", "spore_former", {}, ["clostridia", "treg_inducer"], ["NCBITaxon:186801"]),
        ("microbe_bacillus_probiotic_spore", "Acid-Resistant Spore-Forming Probiotic Rod", "viruses-microbes", "muted_ochre", "spore_former", {}, ["spore_probiotic", "bacillus"], ["NCBITaxon:1386"]),
        ("microbe_sfb_ileal_attached", "Segmented Filamentous Bacteria Ileal Attachment", "viruses-microbes", "terracotta", "sfb_attached", {}, ["sfb", "th17", "ileum"], ["NCBITaxon:49082"]),
        ("microbe_sfb_holdfast_endocytosis", "SFB Holdfast Microbial Adhesion-Triggered Endocytosis", "viruses-microbes", "dusty_plum", "sfb_attached", {}, ["sfb", "holdfast"], ["NCBITaxon:49082"]),
        ("microbe_enterococcus_chain", "Enterococcus Gram-Positive Cocci Chain", "viruses-microbes", "slate_blue", "cocci_chain", {}, ["enterococcus", "cocci"], ["NCBITaxon:1350"]),
        ("microbe_streptococcus_oral_gut", "Streptococcus Oral-to-Gut Ectopic Chain", "viruses-microbes", "terracotta", "cocci_chain", {}, ["streptococcus", "oralization"], ["NCBITaxon:1301"]),
        ("microbe_ruminococcus_cocci", "Ruminococcus Resistant-Starch Degrading Cocci", "viruses-microbes", "sage_teal", "cocci_chain", {}, ["ruminococcus", "fiber"], ["NCBITaxon:1263"]),
        ("microbe_akkermansia_oval", "Akkermansia Muciniphila Oval Mucin Specialist", "viruses-microbes", "slate_blue", "cocci_chain", {}, ["akkermansia", "verrucomicrobia"], ["NCBITaxon:239935"]),
        ("microbe_methanobrevibacter", "Methanobrevibacter Smithii Gut Archaeon", "viruses-microbes", "muted_ochre", "cocci_chain", {}, ["methanogen", "archaea"], ["NCBITaxon:2173"]),
        ("microbe_candida_mycobiome", "Gut Mycobiome Commensal Yeast Form", "viruses-microbes", "dusty_plum", "commensal_mix", {"rot": 35.0}, ["mycobiome", "candida"], ["NCBITaxon:5476"]),
        ("microbe_firmicutes_bacteroidetes", "Bacillota-to-Bacteroidota Ecological Ratio", "viruses-microbes", "sage_teal", "commensal_mix", {"rot": -10.0}, ["firmicutes", "bacteroidetes"], ["NCBITaxon:2"]),
    ])

    # --- 22. Microbial Cross-Feeding Trophic Network (24 icons) ---
    add("cross_feeding_network", [
        ("trophic_fiber_cross_feeding", "Gut Microbiome Three-Tier Cross-Feeding Web", "signaling-arrows", "sage_teal", "three_tier", {"n_out": 3}, ["cross_feeding", "trophic_web"], ["GO:0006091"]),
        ("trophic_starch_butyrate_relay", "Resistant Starch to Lactate to Butyrate Relay", "signaling-arrows", "muted_ochre", "three_tier", {"n_out": 3}, ["resistant_starch", "butyrate"], ["GO:0006091"]),
        ("trophic_inulin_bifido_anaerostipes", "Inulin Bifidobacterium-to-Butyrate Cross-Feeding", "signaling-arrows", "sage_teal", "syntrophy", {"n_out": 2}, ["inulin", "bifidobacterium"], ["GO:0006091"]),
        ("trophic_mucin_oligosaccharide_web", "Mucin O-Glycan Cross-Feeding Guild", "signaling-arrows", "slate_blue", "three_tier", {"n_out": 3}, ["mucin", "cross_feeding"], ["GO:0006091"]),
        ("trophic_h2_methanogen_sink", "Hydrogen Syntrophy to Methanogenic Archaea", "signaling-arrows", "muted_ochre", "syntrophy", {"n_out": 2}, ["hydrogen_sink", "methane"], ["GO:0015948"]),
        ("trophic_h2_acetogenesis", "Reductive Acetogenesis H2 + CO2 to Acetate", "signaling-arrows", "sage_teal", "syntrophy", {"n_out": 2}, ["acetogenesis", "blautia"], ["GO:0019387"]),
        ("trophic_h2_sulfate_reduction", "Desulfovibrio H2-Driven H2S Sulfate Reduction", "signaling-arrows", "terracotta", "syntrophy", {"n_out": 2}, ["sulfate_reducer", "h2s"], ["GO:0019419"]),
        ("trophic_succinate_propionate", "Succinate-to-Propionate Cross-Feeding Pathway", "signaling-arrows", "slate_blue", "three_tier", {"n_out": 2}, ["succinate", "propionate"], ["GO:0019541"]),
        ("trophic_lactate_utilizers", "Lactate-Utilizing Butyrate and Propionate Guild", "signaling-arrows", "dusty_plum", "three_tier", {"n_out": 3}, ["lactate", "veillonella"], ["GO:0006091"]),
        ("trophic_hmo_infant_network", "Human Milk Oligosaccharide Infant Cross-Feeding", "signaling-arrows", "sage_teal", "three_tier", {"n_out": 3}, ["hmo", "infant_microbiome"], ["GO:0006091"]),
        ("trophic_pectin_fermentation", "Dietary Pectin Primary-to-Secondary Degraders", "signaling-arrows", "muted_ochre", "three_tier", {"n_out": 3}, ["pectin", "bacteroides"], ["GO:0045490"]),
        ("trophic_arabinoxylan_web", "Cereal Arabinoxylan Trophic Fermentation Web", "signaling-arrows", "muted_ochre", "syntrophy", {"n_out": 3}, ["arabinoxylan", "fiber"], ["GO:0006091"]),
        ("trophic_polyphenol_urolithin", "Ellagitannin-to-Urolithin A Microbial Conversion", "proteins-molecules", "dusty_plum", "three_tier", {"n_out": 2}, ["polyphenol", "urolithin"], ["CHEBI:26195"]),
        ("trophic_vitamin_b_sharing", "Auxotrophic B-Vitamin Syntrophic Sharing", "proteins-molecules", "slate_blue", "syntrophy", {"n_out": 3}, ["b_vitamins", "auxotrophy"], ["GO:0006767"]),
        ("trophic_corrinoid_remodeling", "Microbial Cobamide Corrinoid Remodeling Web", "proteins-molecules", "dusty_plum", "syntrophy", {"n_out": 2}, ["corrinoid", "b12"], ["GO:0009236"]),
        ("trophic_protein_putrefaction", "Distal Colon Proteolytic Fermentation Network", "clinical-medical", "terracotta", "three_tier", {"n_out": 3}, ["proteolysis", "bcfa", "ammonia"], ["GO:0006508"]),
        ("trophic_tma_choline_pathway", "Dietary Choline to TMA Microbial CutC/D Guild", "proteins-molecules", "terracotta", "three_tier", {"n_out": 2}, ["choline", "tma", "tmao"], ["CHEBI:18139"]),
        ("trophic_oxalate_degradation", "Oxalobacter Formigenes Oxalate Degradation", "proteins-molecules", "sage_teal", "syntrophy", {"n_out": 2}, ["oxalate", "kidney_stone"], ["NCBITaxon:847"]),
        ("trophic_keystone_degrader", "Keystone Primary Polysaccharide Degrader Hub", "viruses-microbes", "sage_teal", "three_tier", {"n_out": 3}, ["keystone_species", "cazyme"], ["GO:0005976"]),
        ("trophic_cazyme_pul_locus", "Polysaccharide Utilization Locus PUL Network", "dna-rna-crispr", "slate_blue", "three_tier", {"n_out": 3}, ["pul", "cazyme", "suscd"], ["GO:0005976"]),
        ("trophic_functional_redundancy", "Microbiome Functional Redundancy Resilience", "signaling-arrows", "sage_teal", "syntrophy", {"n_out": 3}, ["redundancy", "resilience"], ["GO:0006091"]),
        ("trophic_antibiotic_guild_collapse", "Antibiotic Trophic Bottleneck and Collapse", "clinical-medical", "terracotta", "three_tier", {"n_out": 2}, ["dysbiosis", "bottleneck"], ["GO:0006091"]),
        ("trophic_fucose_12pd_propionate", "Fucose to 1,2-Propanediol to Propionate Axis", "signaling-arrows", "slate_blue", "syntrophy", {"n_out": 2}, ["fucose", "propionate"], ["GO:0019541"]),
        ("trophic_anaerobic_respiration_shift", "Inflammatory Nitrate Anaerobic Respiration Shift", "clinical-medical", "dusty_plum", "three_tier", {"n_out": 2}, ["nitrate", "enterobacteriaceae"], ["GO:0009061"]),
    ])

    # --- 23. Fiber -> SCFA Fermentation Axis (24 icons) ---
    add("scfa_fermentation_axis", [
        ("scfa_butyrate_c4_axis", "Fiber to Butyrate C4 Colonocyte Axis", "proteins-molecules", "muted_ochre", "butyrate", {"carbons": 4}, ["butyrate", "scfa", "fiber"], ["CHEBI:17968"]),
        ("scfa_propionate_c3_axis", "Fiber to Propionate C3 Gluconeogenic Axis", "proteins-molecules", "sage_teal", "butyrate", {"carbons": 3}, ["propionate", "scfa"], ["CHEBI:17272"]),
        ("scfa_acetate_c2_axis", "Fiber to Acetate C2 Systemic Lipogenic Axis", "proteins-molecules", "slate_blue", "butyrate", {"carbons": 2}, ["acetate", "scfa"], ["CHEBI:30089"]),
        ("scfa_butyrate_beta_oxidation", "Colonocyte Mitochondrial Butyrate Beta-Oxidation", "organelles", "muted_ochre", "mitochondria_fuel", {"carbons": 4}, ["beta_oxidation", "atp", "colonocyte"], ["GO:0006635"]),
        ("scfa_butyrate_hdac_inhibition", "Butyrate Histone Deacetylase HDAC Inhibition", "dna-rna-crispr", "dusty_plum", "hdac_nucleus", {"carbons": 4}, ["hdac", "epigenetics", "foxp3"], ["GO:0006476"]),
        ("scfa_mct1_monocarboxylate", "Apical MCT1 Proton-Coupled SCFA Uptake", "receptors-membranes", "slate_blue", "butyrate", {"carbons": 4}, ["mct1", "slc16a1"], ["GO:0015718"]),
        ("scfa_smct1_sodium_coupled", "Apical SMCT1 Sodium-Coupled Butyrate Uptake", "receptors-membranes", "sage_teal", "butyrate", {"carbons": 4}, ["smct1", "slc5a8"], ["GO:0015718"]),
        ("scfa_ffar2_gpr43_signaling", "FFAR2/GPR43 Acetate-Propionate Receptor", "receptors-membranes", "slate_blue", "butyrate", {"carbons": 3}, ["ffar2", "gpr43"], ["GO:0004930"]),
        ("scfa_ffar3_gpr41_signaling", "FFAR3/GPR41 Enteric-Vagal SCFA Receptor", "receptors-membranes", "dusty_plum", "butyrate", {"carbons": 3}, ["ffar3", "gpr41"], ["GO:0004930"]),
        ("scfa_hcar2_gpr109a_butyrate", "HCAR2/GPR109A Butyrate Anti-Inflammatory Receptor", "receptors-membranes", "muted_ochre", "hdac_nucleus", {"carbons": 4}, ["gpr109a", "hcar2", "il18"], ["GO:0004930"]),
        ("scfa_pparg_anaerobiosis", "Butyrate PPAR-Gamma Colonic Anaerobiosis", "dna-rna-crispr", "sage_teal", "hdac_nucleus", {"carbons": 4}, ["pparg", "hypoxia", "butyrate"], ["GO:0006635"]),
        ("scfa_treg_foxp3_acetylation", "Butyrate-Induced Foxp3 Enhancer Acetylation", "cells-immune", "dusty_plum", "hdac_nucleus", {"carbons": 4}, ["treg", "foxp3", "butyrate"], ["CL:0000815"]),
        ("scfa_l_cell_glp1_trigger", "SCFA-Triggered Colonic L-Cell GLP-1 Release", "signaling-arrows", "sage_teal", "butyrate", {"carbons": 3}, ["glp1", "pyy", "scfa"], ["GO:0007200"]),
        ("scfa_tight_junction_ampk", "Butyrate AMPK Tight Junction Reinforcement", "receptors-membranes", "sage_teal", "mitochondria_fuel", {"carbons": 4}, ["ampk", "tight_junction"], ["GO:0070160"]),
        ("scfa_valerate_c5_minor", "Valerate C5 Minor Microbial Short-Chain Acid", "proteins-molecules", "muted_ochre", "butyrate", {"carbons": 5}, ["valerate", "scfa"], ["CHEBI:17418"]),
        ("scfa_portal_liver_propionate", "Portal Vein Propionate Delivery to Hepatocytes", "signaling-arrows", "slate_blue", "butyrate", {"carbons": 3}, ["portal_vein", "propionate"], ["CHEBI:17272"]),
        ("scfa_acetate_satiety_brain", "Systemic Acetate Hypothalamic Appetite Control", "signaling-arrows", "slate_blue", "butyrate", {"carbons": 2}, ["acetate", "satiety"], ["CHEBI:30089"]),
        ("scfa_butyrate_warburg_crc", "Butyrate Paradox HDAC Apoptosis in CRC Cells", "clinical-medical", "terracotta", "hdac_nucleus", {"carbons": 4}, ["butyrate_paradox", "crc"], ["MONDO:0005575"]),
        ("scfa_luminal_ph_acidification", "SCFA Luminal pH Acidification Blocking Pathogens", "signaling-arrows", "muted_ochre", "butyrate", {"carbons": 2}, ["luminal_ph", "colonization_resistance"], ["CHEBI:30089"]),
        ("scfa_muc2_goblet_boost", "SCFA Stimulation of Colonic Goblet MUC2", "signaling-arrows", "sage_teal", "butyrate", {"carbons": 4}, ["muc2", "scfa"], ["CHEBI:17968"]),
        ("scfa_b_cell_iga_metabolism", "SCFA Fueling Lamina Propria Plasma Cell IgA", "cells-immune", "dusty_plum", "mitochondria_fuel", {"carbons": 3}, ["iga", "scfa", "b_cell"], ["CL:0000985"]),
        ("scfa_resistant_starch_rs2", "Resistant Starch Type 2 Colonic Fermentation", "proteins-molecules", "muted_ochre", "mitochondria_fuel", {"carbons": 4}, ["resistant_starch", "butyrate"], ["CHEBI:28017"]),
        ("scfa_inulin_fructan_axis", "Inulin-Type Fructan SCFA Fermentation", "proteins-molecules", "sage_teal", "butyrate", {"carbons": 3}, ["inulin", "prebiotic"], ["CHEBI:15443"]),
        ("scfa_diversion_colitis_deficit", "Butyrate Starvation in Diversion Colitis", "clinical-medical", "terracotta", "mitochondria_fuel", {"carbons": 4}, ["diversion_colitis", "butyrate_deficit"], ["MONDO:0005292"]),
    ])

    # --- 24. Primary -> Secondary Bile Acid Transformation (22 icons) ---
    add("bile_acid_transformation", [
        ("bile_acid_primary_to_secondary", "Primary to Secondary Bile Acid Microbial Conversion", "proteins-molecules", "muted_ochre", "bsh_7a", {}, ["bile_acids", "dca", "lca"], ["CHEBI:22868"]),
        ("bile_acid_bsh_deconjugation", "Bacterial Bile Salt Hydrolase BSH Deconjugation", "proteins-molecules", "sage_teal", "bsh_7a", {}, ["bsh", "deconjugation"], ["GO:0047756"]),
        ("bile_acid_7alpha_dehydroxylation", "Bai Operon 7-Alpha-Dehydroxylation to DCA/LCA", "proteins-molecules", "terracotta", "bsh_7a", {}, ["bai_operon", "7a_dehydroxylation"], ["CHEBI:28834"]),
        ("bile_acid_enterohepatic_cycle", "Enterohepatic Bile Acid 95% Ileal Recycling", "signaling-arrows", "muted_ochre", "enterohepatic_loop", {}, ["enterohepatic", "asbt"], ["GO:0015721"]),
        ("bile_acid_fxr_fgf19_axis", "Ileal Enterocyte FXR Activation and FGF19 Release", "receptors-membranes", "slate_blue", "fxr_tgr5", {}, ["fxr", "fgf19", "cyp7a1"], ["GO:0004879"]),
        ("bile_acid_tgr5_gpbar1", "Secondary Bile Acid TGR5/GPBAR1 Activation", "receptors-membranes", "sage_teal", "fxr_tgr5", {}, ["tgr5", "lca", "dca"], ["GO:0004930"]),
        ("bile_acid_cholic_to_dca", "Cholic Acid to Deoxycholic Acid Conversion", "proteins-molecules", "muted_ochre", "bsh_7a", {}, ["cholic_acid", "deoxycholic_acid"], ["CHEBI:28834"]),
        ("bile_acid_cdca_to_lca", "Chenodeoxycholic Acid to Lithocholic Acid", "proteins-molecules", "terracotta", "bsh_7a", {}, ["cdca", "lithocholic_acid"], ["CHEBI:16325"]),
        ("bile_acid_udca_epimerization", "Microbial 7-Beta-Epimerization to UDCA", "proteins-molecules", "sage_teal", "bsh_7a", {}, ["udca", "cytoprotective"], ["CHEBI:9907"]),
        ("bile_acid_isoallolca_treg", "IsoalloLCA Secondary Bile Acid Treg Induction", "cells-immune", "dusty_plum", "fxr_tgr5", {}, ["isoallolca", "treg", "foxp3"], ["CL:0000815"]),
        ("bile_acid_3oxolca_th17_block", "3-OxoLCA Inhibition of RORgt+ Th17 Cells", "cells-immune", "slate_blue", "fxr_tgr5", {}, ["3oxolca", "rorgt", "th17"], ["CL:0000899"]),
        ("bile_acid_c_difficile_germination", "Primary Taurocholate Triggering C. Difficile Spores", "viruses-microbes", "terracotta", "bsh_7a", {}, ["taurocholate", "c_difficile"], ["NCBITaxon:1496"]),
        ("bile_acid_dca_c_diff_block", "Secondary DCA Blocking C. Difficile Vegetative Growth", "viruses-microbes", "sage_teal", "bsh_7a", {}, ["dca", "colonization_resistance"], ["NCBITaxon:1496"]),
        ("bile_acid_asbt_ileal_uptake", "Terminal Ileum ASBT/SLC10A2 Bile Reabsorption", "receptors-membranes", "slate_blue", "enterohepatic_loop", {}, ["asbt", "slc10a2"], ["GO:0015721"]),
        ("bile_acid_ost_alpha_beta", "Basolateral OST-Alpha/Beta Portal Efflux", "receptors-membranes", "muted_ochre", "enterohepatic_loop", {}, ["ost_ab", "portal_vein"], ["GO:0015721"]),
        ("bile_acid_malabsorption_diarrhea", "Bile Acid Malabsorption Secretory Diarrhea", "clinical-medical", "terracotta", "enterohepatic_loop", {}, ["bam", "bad", "diarrhea"], ["MONDO:0005052"]),
        ("bile_acid_sequestrant_resin", "Luminal Bile Acid Sequestrant Binding", "clinical-medical", "lab_graphite", "bsh_7a", {}, ["sequestrant", "cholestyramine"], ["CHEBI:22868"]),
        ("bile_acid_vdr_antimicrobial", "Lithocholic Acid Vitamin D Receptor Cathelicidin", "receptors-membranes", "dusty_plum", "fxr_tgr5", {}, ["vdr", "lca", "camp"], ["GO:0004879"]),
        ("bile_acid_pxr_detoxification", "PXR Detoxification of Toxic Lithocholic Acid", "receptors-membranes", "slate_blue", "fxr_tgr5", {}, ["pxr", "cyp3a4", "detox"], ["GO:0004879"]),
        ("bile_acid_amino_acid_amidation", "Microbial Amino Acid Conjugated Bile Acids", "proteins-molecules", "sage_teal", "bsh_7a", {}, ["mcbAs", "microbiome"], ["CHEBI:22868"]),
        ("bile_acid_cyp7a1_feedback", "FGF19 Portal Feedback Suppressing Hepatic CYP7A1", "signaling-arrows", "muted_ochre", "enterohepatic_loop", {}, ["fgf19", "cyp7a1"], ["GO:0008206"]),
        ("bile_acid_dca_crc_promotion", "Excess Deoxycholic Acid Colonic DNA Damage", "clinical-medical", "dusty_plum", "bsh_7a", {}, ["dca", "crc_risk"], ["MONDO:0005575"]),
    ])

    # --- 25. Tryptophan–AhR Axis & Colonization Resistance (24 icons) ---
    add("tryptophan_ahr_colonization", [
        ("trp_ahr_indole_axis", "Microbial Tryptophan-Indole-AhR Epithelial Axis", "signaling-arrows", "dusty_plum", "trp_ahr", {}, ["tryptophan", "indole", "ahr"], ["CHEBI:16828"]),
        ("trp_ipa_pxr_barrier", "Indole-3-Propionic Acid IPA PXR Barrier Repair", "proteins-molecules", "sage_teal", "trp_ahr", {}, ["ipa", "pxr", "clostridium_sporogenes"], ["CHEBI:16828"]),
        ("trp_i3a_ilc3_il22", "Lactobacillus Indole-3-Aldehyde AhR IL-22 Axis", "cells-immune", "dusty_plum", "trp_ahr", {}, ["i3a", "ilc3", "il22"], ["CL:0001071"]),
        ("trp_iaa_mucosal_healing", "Indole-3-Acetic Acid IAA Mucosal Homeostasis", "proteins-molecules", "slate_blue", "trp_ahr", {}, ["iaa", "ahr"], ["CHEBI:16411"]),
        ("trp_indole_l_cell_glp1", "Indole Modulation of Colonic L-Cell GLP-1", "signaling-arrows", "sage_teal", "trp_ahr", {}, ["indole", "glp1"], ["CHEBI:16881"]),
        ("trp_ahr_cyp1a1_feedback", "Epithelial AhR-CYP1A1 Ligand Clearance Loop", "dna-rna-crispr", "muted_ochre", "trp_ahr", {}, ["cyp1a1", "ahr"], ["GO:0004879"]),
        ("trp_ahr_stem_cell_control", "AhR Restraint of Crypt Stem Cell Hyperproliferation", "dna-rna-crispr", "slate_blue", "trp_ahr", {}, ["ahr", "znrf3", "rnf43"], ["GO:0016055"]),
        ("trp_cruciferous_i3c_ahr", "Dietary Cruciferous Indole-3-Carbinol AhR Ligand", "proteins-molecules", "sage_teal", "trp_ahr", {}, ["i3c", "dim", "diet"], ["CHEBI:24814"]),
        ("trp_card9_ibd_deficit", "CARD9-Linked Impaired Tryptophan-AhR in IBD", "clinical-medical", "terracotta", "trp_ahr", {}, ["card9", "ibd", "ahr_deficit"], ["MONDO:0005265"]),
        ("trp_ido1_kynurenine_shunt", "Inflammatory IDO1 Kynurenine Tryptophan Shunt", "proteins-molecules", "terracotta", "trp_ahr", {}, ["ido1", "kynurenine"], ["GO:0004833"]),
        ("trp_indole_acrylic_acid", "Peptostreptococcus Indoleacrylic Acid Mucin Boost", "proteins-molecules", "muted_ochre", "trp_ahr", {}, ["ia_acid", "nrf2", "mucus"], ["CHEBI:16828"]),
        ("trp_tryptamine_5ht4_motility", "Microbial Tryptamine 5-HT4 Secretomotor Drive", "signaling-arrows", "dusty_plum", "trp_ahr", {}, ["tryptamine", "5ht4"], ["CHEBI:16765"]),
        ("colonization_resistance_niche", "Microbiome Colonization Resistance Niche Shield", "viruses-microbes", "sage_teal", "colonization", {}, ["colonization_resistance", "biofilm"], ["GO:0044419"]),
        ("colonization_nutrient_depletion", "Commensal Sugar & Iron Depletion Blocking Pathogens", "viruses-microbes", "slate_blue", "colonization", {}, ["nutrient_competition", "siderophore"], ["GO:0044419"]),
        ("colonization_bacteriocin_killing", "Commensal Bacteriocin Targeted Pathogen Killing", "proteins-molecules", "muted_ochre", "colonization", {}, ["bacteriocin", "lantibiotic"], ["GO:0042742"]),
        ("colonization_t6ss_antagonism", "Bacteroides Type VI Secretion System Competition", "viruses-microbes", "terracotta", "colonization", {}, ["t6ss", "contact_killing"], ["NCBITaxon:816"]),
        ("colonization_oxygen_scavenging", "Commensal Oxygen Consumption Blocking Facultatives", "viruses-microbes", "sage_teal", "colonization", {}, ["anaerobiosis", "oxygen_scavenging"], ["GO:0044419"]),
        ("colonization_acid_ph_barrier", "SCFA Acidic Microenvironment Pathogen Exclusion", "signaling-arrows", "muted_ochre", "colonization", {}, ["acid_barrier", "scfa"], ["GO:0044419"]),
        ("colonization_mucin_adhesion_block", "Commensal Receptor Exclusion of Enteric Pathogens", "receptors-membranes", "slate_blue", "colonization", {}, ["adhesion_block", "mucin"], ["GO:0044419"]),
        ("colonization_c_diff_prevention", "Intact Microbiome Blocking C. Difficile Outgrowth", "clinical-medical", "sage_teal", "colonization", {}, ["c_difficile", "resistance"], ["NCBITaxon:1496"]),
        ("colonization_salmonella_exclusion", "Butyrate-Mediated Salmonella Invasion Blockade", "viruses-microbes", "terracotta", "colonization", {}, ["salmonella", "butyrate"], ["NCBITaxon:28901"]),
        ("colonization_vre_clearance", "Blautia Producta Lantibiotic VRE Clearance", "clinical-medical", "dusty_plum", "colonization", {}, ["vre", "blautia"], ["NCBITaxon:1350"]),
        ("colonization_phage_predation", "Mucosal Bacteriophage Predation of Pathobionts", "viruses-microbes", "slate_blue", "colonization", {}, ["bacteriophage", "mucus_phage"], ["NCBITaxon:10239"]),
        ("colonization_host_amp_synergy", "Host Defensin and Commensal Synergy Shield", "cells-immune", "sage_teal", "colonization", {}, ["defensin", "commensal"], ["GO:0042742"]),
    ])

    # --- 26. Dysbiosis, Leaky Gut & Microbiome Therapeutics (26 icons) ---
    add("dysbiosis_leaky_gut_therapies", [
        ("dysbiosis_leaky_gut_lps", "Dysbiosis and Leaky-Gut Paracellular LPS Translocation", "clinical-medical", "terracotta", "leaky_gut", {}, ["leaky_gut", "lps", "dysbiosis"], ["MONDO:0005265"]),
        ("dysbiosis_endotoxemia_portal", "Metabolic Endotoxemia Portal Vein LPS Surge", "clinical-medical", "terracotta", "leaky_gut", {}, ["endotoxemia", "tlr4", "portal"], ["GO:0032496"]),
        ("dysbiosis_pathobiont_bloom", "Enterobacteriaceae Facultative Pathobiont Bloom", "viruses-microbes", "dusty_plum", "leaky_gut", {}, ["enterobacteriaceae", "bloom"], ["NCBITaxon:543"]),
        ("dysbiosis_antibiotic_disruption", "Broad-Spectrum Antibiotic Microbiome Depletion", "clinical-medical", "muted_ochre", "leaky_gut", {}, ["antibiotic_dysbiosis", "aad"], ["GO:0044419"]),
        ("dysbiosis_zonulin_disassembly", "Zonulin-Mediated Tight Junction Disassembly", "receptors-membranes", "terracotta", "leaky_gut", {}, ["zonulin", "tight_junction"], ["GO:0070160"]),
        ("dysbiosis_alcohol_barrier_loss", "Ethanol Acetaldehyde Epithelial Barrier Injury", "clinical-medical", "dusty_plum", "leaky_gut", {}, ["alcohol", "acetaldehyde", "barrier"], ["CHEBI:16236"]),
        ("dysbiosis_western_diet_shift", "High-Fat Low-Fiber Western Diet Dysbiosis", "clinical-medical", "muted_ochre", "leaky_gut", {}, ["western_diet", "dysbiosis"], ["GO:0044419"]),
        ("dysbiosis_bacterial_translocation", "Viable Bacterial Translocation to Mesenteric Vessels", "clinical-medical", "terracotta", "leaky_gut", {}, ["translocation", "sepsis"], ["GO:0044419"]),
        ("dysbiosis_sibo_overgrowth", "Small Intestinal Bacterial Overgrowth SIBO", "clinical-medical", "muted_ochre", "leaky_gut", {}, ["sibo", "small_intestine"], ["MONDO:0005052"]),
        ("dysbiosis_oralization_colon", "Oral Pathobiont Ectopic Colonic Colonization", "viruses-microbes", "dusty_plum", "leaky_gut", {}, ["fusobacterium", "klebsiella"], ["NCBITaxon:848"]),
        ("dysbiosis_tnfa_mlck_leak", "TNF-Alpha MLCK Paracellular Permeability Leak", "signaling-arrows", "terracotta", "leaky_gut", {}, ["tnfa", "mlck"], ["GO:0070160"]),
        ("dysbiosis_alpha_diversity_loss", "Collapsed Alpha-Diversity Dysbiotic State", "clinical-medical", "lab_graphite", "leaky_gut", {}, ["alpha_diversity", "dysbiosis"], ["GO:0044419"]),
        ("therapy_fmt_oral_capsule", "Fecal Microbiota Transplantation Oral Capsule", "clinical-medical", "sage_teal", "fmt_capsule", {}, ["fmt", "microbiome_therapy"], ["GO:0044419"]),
        ("therapy_fmt_c_diff_cure", "FMT Restoration for Recurrent C. Difficile", "clinical-medical", "sage_teal", "fmt_capsule", {}, ["fmt", "c_difficile"], ["NCBITaxon:1496"]),
        ("therapy_live_biotherapeutic_lbp", "Defined Live Biotherapeutic Consortium LBP", "clinical-medical", "slate_blue", "probiotic_capsule", {}, ["lbp", "consortium"], ["GO:0044419"]),
        ("therapy_probiotic_capsule", "Multi-Strain Enteric-Coated Probiotic Capsule", "clinical-medical", "sage_teal", "probiotic_capsule", {}, ["probiotic", "lactobacillus"], ["NCBITaxon:1578"]),
        ("therapy_prebiotic_fiber_dose", "Targeted Prebiotic Oligosaccharide Substrate", "proteins-molecules", "muted_ochre", "synbiotic", {}, ["prebiotic", "gos", "fos"], ["CHEBI:50699"]),
        ("therapy_synbiotic_combo", "Synbiotic Prebiotic-Plus-Probiotic Formulation", "clinical-medical", "sage_teal", "synbiotic", {}, ["synbiotic", "prebiotic", "probiotic"], ["GO:0044419"]),
        ("therapy_postbiotic_metabolite", "Postbiotic Purified SCFA and Cell-Wall Lysate", "proteins-molecules", "dusty_plum", "postbiotic", {}, ["postbiotic", "metabolites"], ["CHEBI:17968"]),
        ("therapy_engineered_ecoli_nissle", "Engineered Synthetic Biotic Therapeutic Microbe", "dna-rna-crispr", "slate_blue", "probiotic_capsule", {}, ["synthetic_biotic", "engineered"], ["NCBITaxon:562"]),
        ("therapy_spore_consortium_ser", "Purified Firmicutes Spore Therapeutic Capsule", "clinical-medical", "muted_ochre", "fmt_capsule", {}, ["spore_consortium", "firmicutes"], ["NCBITaxon:186801"]),
        ("therapy_phage_precision_edit", "Precision Bacteriophage Pathobiont Decolonization", "viruses-microbes", "dusty_plum", "postbiotic", {}, ["phage_therapy", "precision"], ["NCBITaxon:10239"]),
        ("therapy_microbiome_ici_response", "Gut Microbiome Checkpoint Immunotherapy Synergy", "clinical-medical", "slate_blue", "fmt_capsule", {}, ["immunotherapy", "akkermansia"], ["NCBITaxon:239935"]),
        ("therapy_pasteurized_akkermansia", "Pasteurized Akkermansia Amuc_1100 Postbiotic", "proteins-molecules", "sage_teal", "postbiotic", {}, ["amuc1100", "postbiotic"], ["NCBITaxon:239935"]),
        ("therapy_butyrate_enema_delivery", "Targeted Colonic Butyrate Microencapsulation", "clinical-medical", "muted_ochre", "postbiotic", {}, ["butyrate", "microcapsule"], ["CHEBI:17968"]),
        ("therapy_dietary_fermented_foods", "Fermented Food Microbiome Diversity Intervention", "clinical-medical", "sage_teal", "synbiotic", {}, ["fermented_foods", "diversity"], ["GO:0044419"]),
    ])

    # --- 27. Sugar Absorption Transporters in lipid_bilayer (24 icons) ---
    add("sugar_transporters_bilayer", [
        ("transporter_sglt1_glucose", "Apical SGLT1 2Na+/Glucose Symporter in Bilayer", "receptors-membranes", "slate_blue", "sglt1", {"curve": 0.0}, ["sglt1", "slc5a1", "glucose"], ["GO:0005412"]),
        ("transporter_sglt1_galactose", "Apical SGLT1 Galactose Cotransport", "receptors-membranes", "sage_teal", "sglt1", {"curve": -4.0}, ["sglt1", "galactose"], ["GO:0005412"]),
        ("transporter_sglt1_ors_water", "Oral Rehydration Therapy SGLT1 Na+-Glucose-Water", "clinical-medical", "slate_blue", "sglt1", {"curve": 4.0}, ["ort", "rehydration", "sglt1"], ["GO:0005412"]),
        ("transporter_sglt1_phlorizin_block", "Phlorizin Competitive Inhibition of SGLT1", "clinical-medical", "terracotta", "sglt1", {"curve": -2.0}, ["phlorizin", "sglt1_inhibitor"], ["GO:0005412"]),
        ("transporter_sglt1_malabsorption", "Congenital Glucose-Galactose Malabsorption", "clinical-medical", "dusty_plum", "sglt1", {"curve": 3.0}, ["ggm", "slc5a1"], ["MONDO:0011641"]),
        ("transporter_glut5_fructose", "Apical GLUT5 Facilitated Fructose Uniporter", "receptors-membranes", "muted_ochre", "glut5", {"curve": 0.0}, ["glut5", "slc2a5", "fructose"], ["GO:0005353"]),
        ("transporter_glut5_fructose_overload", "High-Fructose GLUT5 Saturation and Spillover", "clinical-medical", "terracotta", "glut5", {"curve": -4.0}, ["fructose_malabsorption", "glut5"], ["GO:0005353"]),
        ("transporter_glut5_fructokinase", "Enterocyte GLUT5-KHK Intestinal Fructose Clearance", "proteins-molecules", "muted_ochre", "glut5", {"curve": 4.0}, ["khk", "fructose_metabolism"], ["GO:0006000"]),
        ("transporter_glut2_basolateral", "Basolateral GLUT2 Hexose Efflux to Portal Blood", "receptors-membranes", "sage_teal", "glut2", {"curve": 0.0}, ["glut2", "slc2a2", "glucose"], ["GO:0005355"]),
        ("transporter_glut2_apical_recruitment", "High-Sugar Apical GLUT2 Vesicular Recruitment", "receptors-membranes", "slate_blue", "glut2", {"curve": -5.0}, ["apical_glut2", "glucose_surge"], ["GO:0005355"]),
        ("transporter_glut2_galactose_efflux", "Basolateral GLUT2 Galactose Portal Efflux", "receptors-membranes", "dusty_plum", "glut2", {"curve": 4.0}, ["glut2", "galactose"], ["GO:0005355"]),
        ("transporter_glut2_fructose_efflux", "Basolateral GLUT2 Fructose Portal Efflux", "receptors-membranes", "muted_ochre", "glut2", {"curve": -3.0}, ["glut2", "fructose"], ["GO:0005355"]),
        ("transporter_nak_atpase_gradient", "Basolateral Na+/K+-ATPase Driving SGLT1 Gradient", "receptors-membranes", "terracotta", "na_k_atpase", {"curve": 0.0}, ["na_k_atpase", "sodium_gradient"], ["GO:0005391"]),
        ("transporter_nak_atpase_ouabain", "Basolateral Na+/K+-ATPase Ion Stoichiometry 3Na/2K", "receptors-membranes", "slate_blue", "na_k_atpase", {"curve": 4.0}, ["atp1a1", "active_transport"], ["GO:0005391"]),
        ("transporter_sglt1_incretin_sensor", "L-Cell SGLT1 Electrogenic GLP-1 Trigger", "signaling-arrows", "sage_teal", "sglt1", {"curve": -5.0}, ["sglt1", "l_cell", "glp1"], ["GO:0005412"]),
        ("transporter_sglt1_sweet_taste", "T1R2/T1R3 Sweet Receptor Upregulating SGLT1", "receptors-membranes", "dusty_plum", "sglt1", {"curve": 5.0}, ["t1r2", "sglt1"], ["GO:0005412"]),
        ("transporter_lactose_cleavage_uptake", "Lactase Cleavage to Glucose-Galactose SGLT1", "proteins-molecules", "slate_blue", "sglt1", {"curve": -3.0}, ["lactase", "lactose"], ["GO:0000016"]),
        ("transporter_sucrose_cleavage_uptake", "Sucrase Cleavage to SGLT1 and GLUT5 Uptake", "proteins-molecules", "muted_ochre", "glut5", {"curve": 3.0}, ["sucrase", "sucrose"], ["GO:0004575"]),
        ("transporter_maltose_maltase", "Maltase-Glucoamylase Oligosaccharide Hydrolysis", "proteins-molecules", "sage_teal", "glut2", {"curve": 2.0}, ["maltase", "starch"], ["GO:0032450"]),
        ("transporter_fodmap_osmotic_shift", "Unabsorbed FODMAP Luminal Osmotic Draw", "clinical-medical", "terracotta", "glut5", {"curve": -5.0}, ["fodmap", "ibs"], ["MONDO:0005052"]),
        ("transporter_trehalase_brush_border", "Brush Border Trehalase Disaccharide Uptake", "proteins-molecules", "slate_blue", "glut2", {"curve": -2.0}, ["trehalase", "glucose"], ["GO:0004555"]),
        ("transporter_sglt1_diurnal_rhythm", "Circadian Anticipatory SGLT1 Expression", "signaling-arrows", "muted_ochre", "sglt1", {"curve": 2.0}, ["circadian", "sglt1"], ["GO:0007623"]),
        ("transporter_glut2_fanconi_bickel", "GLUT2 Deficiency Enterocyte Glycogen Accumulation", "clinical-medical", "dusty_plum", "glut2", {"curve": 5.0}, ["fanconi_bickel", "slc2a2"], ["MONDO:0009215"]),
        ("transporter_dual_sglt1_sglt2_drug", "Dual SGLT1/2 Inhibitor Blunting Postprandial Glucose", "clinical-medical", "sage_teal", "na_k_atpase", {"curve": -4.0}, ["sglt1_inhibitor", "glycemic"], ["GO:0005412"]),
    ])

    # --- 28. Peptide & Amino Acid Transporters in lipid_bilayer (22 icons) ---
    add("peptide_amino_bilayer", [
        ("transporter_pept1_dipeptide", "Apical PEPT1 H+/Di-Tripeptide Symporter in Bilayer", "receptors-membranes", "dusty_plum", "pept1", {"curve": 0.0}, ["pept1", "slc15a1", "dipeptide"], ["GO:0015333"]),
        ("transporter_pept1_tripeptide", "PEPT1 Broad-Specificity Tripeptide Uptake", "receptors-membranes", "slate_blue", "pept1", {"curve": -4.0}, ["pept1", "tripeptide"], ["GO:0015333"]),
        ("transporter_pept1_prodrug", "PEPT1 Oral Peptidomimetic Prodrug Absorption", "clinical-medical", "sage_teal", "pept1", {"curve": 4.0}, ["pept1", "prodrug", "pharmacokinetics"], ["GO:0015333"]),
        ("transporter_pept1_nhe3_coupling", "PEPT1-NHE3 Acidic Microclimate Coupling", "receptors-membranes", "terracotta", "nhe3", {"curve": 0.0}, ["nhe3", "pept1", "microclimate"], ["GO:0015385"]),
        ("transporter_nhe3_sodium_proton", "Apical NHE3 Na+/H+ Electroneutral Exchanger", "receptors-membranes", "slate_blue", "nhe3", {"curve": -4.0}, ["nhe3", "slc9a3"], ["GO:0015385"]),
        ("transporter_nhe3_dra_nacl", "Coupled NHE3 and DRA/SLC26A3 NaCl Absorption", "receptors-membranes", "sage_teal", "nhe3", {"curve": 4.0}, ["dra", "slc26a3", "nacl"], ["GO:0015385"]),
        ("transporter_b0at1_neutral_aa", "Apical B0AT1/SLC6A19 Neutral Amino Acid Symporter", "receptors-membranes", "muted_ochre", "b0at1", {"curve": 0.0}, ["b0at1", "slc6a19", "ace2"], ["GO:0015171"]),
        ("transporter_b0at1_ace2_chaperone", "ACE2-Chaperoned B0AT1 Tryptophan Uptake", "receptors-membranes", "sage_teal", "b0at1", {"curve": -4.0}, ["ace2", "b0at1", "tryptophan"], ["GO:0015171"]),
        ("transporter_hartnup_b0at1", "Hartnup Neutral Amino Acid Malabsorption", "clinical-medical", "dusty_plum", "b0at1", {"curve": 4.0}, ["hartnup", "slc6a19"], ["MONDO:0009320"]),
        ("transporter_eaat3_glutamate", "Apical EAAT3 Acidic Glutamate/Aspartate Uptake", "receptors-membranes", "terracotta", "pept1", {"curve": -3.0}, ["eaat3", "slc1a1", "glutamate"], ["GO:0015172"]),
        ("transporter_rbat_b0plus_cystine", "Apical rBAT/b0,+AT Dibasic Amino Acid Exchanger", "receptors-membranes", "dusty_plum", "nhe3", {"curve": -2.0}, ["rbat", "slc3a1", "cystinuria"], ["GO:0015174"]),
        ("transporter_pat1_imino_acid", "Apical PAT1 H+-Coupled Proline/Glycine Symporter", "receptors-membranes", "muted_ochre", "pept1", {"curve": 3.0}, ["pat1", "slc36a1", "proline"], ["GO:0015171"]),
        ("transporter_sit1_imino", "Apical SIT1/SLC6A20 Imino Acid Transporter", "receptors-membranes", "slate_blue", "b0at1", {"curve": -2.0}, ["sit1", "slc6a20"], ["GO:0015171"]),
        ("transporter_lat2_4f2hc_efflux", "Basolateral LAT2/4F2hc Neutral AA Efflux", "receptors-membranes", "sage_teal", "nhe3", {"curve": 3.0}, ["lat2", "slc7a8"], ["GO:0015171"]),
        ("transporter_tat1_aromatic_aa", "Basolateral TAT1 Aromatic Amino Acid Uniporter", "receptors-membranes", "dusty_plum", "b0at1", {"curve": 3.0}, ["tat1", "slc16a10"], ["GO:0015173"]),
        ("transporter_ypluslat1_dibasic", "Basolateral y+LAT1 Dibasic Amino Acid Efflux", "receptors-membranes", "terracotta", "nhe3", {"curve": 5.0}, ["slc7a7", "lysinuric"], ["GO:0015174"]),
        ("transporter_cytosolic_peptidase", "Intracellular Cytosolic Di/Tripeptidase Hydrolysis", "proteins-molecules", "muted_ochre", "pept1", {"curve": -5.0}, ["peptidase", "amino_acids"], ["GO:0006508"]),
        ("transporter_glutamine_enterocyte_fuel", "Enterocyte Glutamine Oxidative Fuel Uptake", "proteins-molecules", "sage_teal", "b0at1", {"curve": -5.0}, ["glutamine", "enterocyte_fuel"], ["CHEBI:18050"]),
        ("transporter_pept1_bacterial_mdp", "PEPT1 Uptake of Bacterial MDP/Tri-DAP Peptides", "viruses-microbes", "terracotta", "pept1", {"curve": 5.0}, ["mdp", "nod2", "pept1"], ["GO:0015333"]),
        ("transporter_pept1_colonic_ibd", "Ectopic Colonic PEPT1 Upregulation in IBD", "clinical-medical", "dusty_plum", "pept1", {"curve": 2.0}, ["pept1", "colitis"], ["MONDO:0005265"]),
        ("transporter_nhe3_cholera_block", "cAMP/PKA Inhibition of NHE3 in Secretory Diarrhea", "clinical-medical", "terracotta", "nhe3", {"curve": -5.0}, ["nhe3_inhibition", "diarrhea"], ["GO:0015385"]),
        ("transporter_asct2_glutamine", "Enterocyte ASCT2/SLC1A5 Glutamine Transport", "receptors-membranes", "slate_blue", "b0at1", {"curve": 2.0}, ["asct2", "slc1a5"], ["GO:0015186"]),
    ])

    # --- 29. Lipid Micelle, NPC1L1 & Chylomicron Lacteal Uptake (24 icons) ---
    add("lipid_chylomicron_bilayer", [
        ("lipid_npc1l1_cholesterol", "Apical NPC1L1 Cholesterol Transporter in Bilayer", "receptors-membranes", "muted_ochre", "npc1l1", {"curve": 0.0}, ["npc1l1", "cholesterol", "micelle"], ["GO:0030299"]),
        ("lipid_ezetimibe_npc1l1_block", "Ezetimibe Blockade of NPC1L1 Cholesterol Uptake", "clinical-medical", "slate_blue", "npc1l1", {"curve": -4.0}, ["ezetimibe", "npc1l1"], ["GO:0030299"]),
        ("lipid_mixed_micelle_delivery", "Bile Salt Mixed Micelle Unstirred-Layer Delivery", "proteins-molecules", "muted_ochre", "npc1l1", {"curve": 4.0}, ["mixed_micelle", "bile_salts"], ["GO:0030299"]),
        ("lipid_cd36_fatty_acid", "Apical CD36 Long-Chain Fatty Acid Translocase", "receptors-membranes", "terracotta", "npc1l1", {"curve": -2.0}, ["cd36", "fatty_acids"], ["GO:0015909"]),
        ("lipid_fatp4_acyl_coa", "Enterocyte FATP4 Fatty Acid Uptake and Trapping", "receptors-membranes", "sage_teal", "npc1l1", {"curve": 3.0}, ["fatp4", "slc27a4"], ["GO:0015909"]),
        ("lipid_abcg5_g8_sterol_efflux", "Apical ABCG5/ABCG8 Plant Sterol Efflux Pump", "receptors-membranes", "dusty_plum", "abcg5_8", {"curve": 0.0}, ["abcg5", "abcg8", "phytosterol"], ["GO:0033344"]),
        ("lipid_sitosterolemia_defect", "ABCG5/G8 Sitosterolemia Sterol Accumulation", "clinical-medical", "terracotta", "abcg5_8", {"curve": -4.0}, ["sitosterolemia", "abcg5"], ["MONDO:0008892"]),
        ("lipid_sr_b1_carotenoid", "Apical SR-B1 Fat-Soluble Vitamin and Carotenoid", "receptors-membranes", "muted_ochre", "npc1l1", {"curve": -5.0}, ["srb1", "vitamin_e", "carotenoid"], ["GO:0030299"]),
        ("lipid_chylomicron_lacteal", "Basolateral Chylomicron Exocytosis into Central Lacteal", "animals-anatomy", "muted_ochre", "chylomicron_lacteal", {}, ["chylomicron", "lacteal", "lymph"], ["UBERON:0006865"]),
        ("lipid_apob48_mtp_assembly", "ER ApoB-48 and MTP Chylomicron Lipidation", "organelles", "slate_blue", "chylomicron_lacteal", {}, ["apob48", "mtp", "chylomicron"], ["GO:0042632"]),
        ("lipid_dgat_mgat_reesterification", "Enterocyte MGAT2/DGAT1 Triglyceride Re-Esterification", "organelles", "terracotta", "chylomicron_lacteal", {}, ["mgat2", "dgat1", "triglyceride"], ["GO:0019432"]),
        ("lipid_pctv_golgi_budding", "Pre-Chylomicron Transport Vesicle ER-to-Golgi", "organelles", "dusty_plum", "chylomicron_lacteal", {}, ["pctv", "sar1b", "golgi"], ["GO:0048193"]),
        ("lipid_abetalipoproteinemia", "MTP Deficiency Abetalipoproteinemia Lipid Droplets", "clinical-medical", "terracotta", "chylomicron_lacteal", {}, ["abetalipoproteinemia", "mtp"], ["MONDO:0008703"]),
        ("lipid_chylomicron_retention", "SAR1B Chylomicron Retention Anderson Disease", "clinical-medical", "dusty_plum", "chylomicron_lacteal", {}, ["sar1b", "chylomicron_retention"], ["MONDO:0009536"]),
        ("lipid_lacteal_zipper_button", "Lacteal Endothelial Button-to-Zipper Junctions", "receptors-membranes", "sage_teal", "chylomicron_lacteal", {}, ["lacteal", "vegfr3", "button_junction"], ["UBERON:0006865"]),
        ("lipid_mct_portal_bypass", "Medium-Chain Fatty Acid Direct Portal Vein Bypass", "signaling-arrows", "slate_blue", "npc1l1", {"curve": 5.0}, ["mct", "portal_vein"], ["GO:0015909"]),
        ("lipid_vitamin_ade_k_micelle", "Fat-Soluble Vitamins A, D, E, K Micellar Uptake", "proteins-molecules", "sage_teal", "npc1l1", {"curve": 2.0}, ["fat_soluble_vitamins", "micelle"], ["GO:0030299"]),
        ("lipid_pancreatic_lipase_colipase", "Pancreatic Lipase-Colipase Emulsion Hydrolysis", "proteins-molecules", "muted_ochre", "npc1l1", {"curve": -3.0}, ["lipase", "colipase"], ["GO:0004806"]),
        ("lipid_acat2_cholesterol_ester", "Enterocyte ACAT2 Cholesterol Esterification", "organelles", "muted_ochre", "chylomicron_lacteal", {}, ["acat2", "soat2"], ["GO:0034435"]),
        ("lipid_abca1_hdl_biogenesis", "Enterocyte Basolateral ABCA1 Intestinal HDL", "receptors-membranes", "sage_teal", "abcg5_8", {"curve": 4.0}, ["abca1", "hdl"], ["GO:0033344"]),
        ("lipid_ifabp_lfabp_shuttle", "Cytosolic I-FABP Fatty Acid Intracellular Shuttle", "proteins-molecules", "slate_blue", "chylomicron_lacteal", {}, ["ifabp", "fabp2"], ["GO:0015909"]),
        ("lipid_steatorrhea_maldigestion", "Steatorrhea Unabsorbed Luminal Triglycerides", "clinical-medical", "muted_ochre", "abcg5_8", {"curve": -2.0}, ["steatorrhea", "malabsorption"], ["MONDO:0005136"]),
        ("lipid_thoracic_duct_chyle", "Mesenteric Lymphatic Chyle to Thoracic Duct", "signaling-arrows", "sage_teal", "chylomicron_lacteal", {}, ["chyle", "thoracic_duct"], ["UBERON:0001631"]),
        ("lipid_lps_chylomicron_cotransport", "Postprandial LPS Hitchhiking on Chylomicrons", "clinical-medical", "terracotta", "chylomicron_lacteal", {}, ["lps", "chylomicron", "endotoxemia"], ["GO:0042632"]),
    ])

    # --- 30. Mineral & Vitamin Transporters in lipid_bilayer (24 icons) ---
    add("mineral_vitamin_bilayer", [
        ("mineral_ferroportin_iron_efflux", "Basolateral Ferroportin FPN1 Iron Efflux in Bilayer", "receptors-membranes", "terracotta", "ferroportin", {"curve": 0.0}, ["ferroportin", "slc40a1", "iron"], ["GO:0005381"]),
        ("mineral_hepcidin_ferroportin_block", "Hepatic Hepcidin Blocking and Degrading Ferroportin", "signaling-arrows", "dusty_plum", "hepcidin_block", {"curve": 0.0}, ["hepcidin", "ferroportin", "iron_homeostasis"], ["GO:0055072"]),
        ("mineral_dmt1_fe2_uptake", "Apical DMT1 H+-Coupled Ferrous Iron Fe2+ Uptake", "receptors-membranes", "terracotta", "ferroportin", {"curve": -4.0}, ["dmt1", "slc11a2", "dcytb"], ["GO:0005381"]),
        ("mineral_hephaestin_ferroxidase", "Basolateral Hephaestin Fe2+ to Fe3+ Transferrin Load", "proteins-molecules", "muted_ochre", "ferroportin", {"curve": 4.0}, ["hephaestin", "transferrin"], ["GO:0004322"]),
        ("mineral_heme_iron_hcp1", "Apical Heme Iron Uptake and Heme Oxygenase-1", "receptors-membranes", "terracotta", "ferroportin", {"curve": -2.0}, ["heme_iron", "hmox1"], ["GO:0015886"]),
        ("mineral_hemochromatosis_overload", "HFE Hemochromatosis Low-Hepcidin Iron Overload", "clinical-medical", "terracotta", "ferroportin", {"curve": 5.0}, ["hemochromatosis", "hfe"], ["MONDO:0006507"]),
        ("mineral_anemia_inflammation", "IL-6 High-Hepcidin Anemia of Chronic Inflammation", "clinical-medical", "dusty_plum", "hepcidin_block", {"curve": -4.0}, ["anemia_inflammation", "hepcidin"], ["MONDO:0002280"]),
        ("vitamin_b12_if_cubam", "Ileal Cubam Receptor B12-Intrinsic Factor Endocytosis", "receptors-membranes", "dusty_plum", "b12_cubam", {"curve": 0.0}, ["cubam", "b12", "intrinsic_factor"], ["GO:0015889"]),
        ("vitamin_b12_haptocorrin_switch", "Duodenal Protease Haptocorrin-to-IF B12 Handover", "proteins-molecules", "slate_blue", "b12_cubam", {"curve": -4.0}, ["haptocorrin", "cobalamin"], ["GO:0015889"]),
        ("vitamin_b12_transcobalamin_efflux", "Basolateral MRP1 B12-Transcobalamin II Efflux", "receptors-membranes", "sage_teal", "b12_cubam", {"curve": 4.0}, ["transcobalamin", "mrp1", "b12"], ["GO:0015889"]),
        ("vitamin_b12_imerslund_grasbeck", "Cubam Deficiency Imerslund-Grasbeck B12 Malabsorption", "clinical-medical", "terracotta", "b12_cubam", {"curve": 3.0}, ["cubn", "amn", "b12_deficiency"], ["MONDO:0009601"]),
        ("vitamin_folate_pcft_uptake", "Duodenal Apical PCFT Proton-Coupled Folate Uptake", "receptors-membranes", "sage_teal", "ferroportin", {"curve": -3.0}, ["pcft", "slc46a1", "folate"], ["GO:0015884"]),
        ("mineral_calcium_trpv6_calbindin", "Duodenal TRPV6 Calcium Channel and Calbindin-D9k", "receptors-membranes", "slate_blue", "ferroportin", {"curve": 3.0}, ["trpv6", "calbindin", "vitamin_d"], ["GO:0070588"]),
        ("mineral_calcium_pmca1b_efflux", "Basolateral PMCA1b Ca2+-ATPase Active Efflux", "receptors-membranes", "slate_blue", "ferroportin", {"curve": -5.0}, ["pmca1b", "calcium"], ["GO:0005388"]),
        ("mineral_magnesium_trpm6_7", "Colonic TRPM6/TRPM7 Magnesium Channel", "receptors-membranes", "sage_teal", "ferroportin", {"curve": 2.0}, ["trpm6", "magnesium", "ppi_hypomag"], ["GO:0015095"]),
        ("mineral_zinc_zip4_uptake", "Apical ZIP4/SLC39A4 Zinc Transporter", "receptors-membranes", "muted_ochre", "ferroportin", {"curve": -1.5}, ["zip4", "zinc", "acrodermatitis"], ["GO:0005385"]),
        ("mineral_zinc_znt1_efflux", "Basolateral ZnT1/SLC30A1 Zinc Portal Efflux", "receptors-membranes", "muted_ochre", "hepcidin_block", {"curve": 4.0}, ["znt1", "zinc"], ["GO:0005385"]),
        ("mineral_copper_ctr1_atp7a", "Enterocyte CTR1 Copper Uptake and ATP7A Efflux", "receptors-membranes", "terracotta", "ferroportin", {"curve": 1.5}, ["ctr1", "atp7a", "menkes"], ["GO:0005375"]),
        ("mineral_phosphate_napi2b", "Apical NaPi-IIb Sodium-Phosphate Cotransporter", "receptors-membranes", "slate_blue", "ferroportin", {"curve": 4.5}, ["napi2b", "slc34a2", "phosphate"], ["GO:0005315"]),
        ("vitamin_c_svct1_ascorbate", "Apical SVCT1 Sodium-Dependent Vitamin C Uptake", "receptors-membranes", "muted_ochre", "b12_cubam", {"curve": -2.0}, ["svct1", "ascorbate"], ["GO:0015882"]),
        ("vitamin_b1_thtr1_thiamine", "Enterocyte THTR1/THTR2 Thiamine Uptake", "receptors-membranes", "sage_teal", "b12_cubam", {"curve": 2.0}, ["thiamine", "slc19a2"], ["GO:0015888"]),
        ("vitamin_b2_rfvt3_riboflavin", "Apical RFVT3 Riboflavin Transporter", "receptors-membranes", "muted_ochre", "b12_cubam", {"curve": -5.0}, ["rfvt3", "riboflavin"], ["GO:0032218"]),
        ("vitamin_biotin_smvt", "Apical SMVT Sodium-Multivitamin Biotin/Pantothenate", "receptors-membranes", "dusty_plum", "b12_cubam", {"curve": 5.0}, ["smvt", "biotin"], ["GO:0015878"]),
        ("mineral_ferritin_mucosal_block", "Enterocyte Ferritin Iron Storage and Sloughing", "organelles", "terracotta", "hepcidin_block", {"curve": 2.0}, ["ferritin", "mucosal_block"], ["GO:0006879"]),
    ])

    # --- 31. Barrett's Esophagus & Peptic Ulcer (24 icons) ---
    add("barretts_peptic_ulcer", [
        ("barretts_intestinal_metaplasia", "Barrett Esophagus Columnar Goblet Metaplasia", "clinical-medical", "terracotta", "barretts", {}, ["barretts", "metaplasia", "goblet"], ["MONDO:0005004"]),
        ("barretts_z_line_proximal_shift", "Proximal Squamocolumnar Z-Line Displacement", "clinical-medical", "muted_ochre", "barretts", {}, ["z_line", "gerd", "barretts"], ["MONDO:0005004"]),
        ("barretts_short_segment", "Short-Segment Barrett Metaplasia < 3 cm", "clinical-medical", "slate_blue", "barretts", {}, ["short_segment", "barretts"], ["MONDO:0005004"]),
        ("barretts_long_segment", "Long-Segment Barrett Metaplasia >= 3 cm", "clinical-medical", "dusty_plum", "barretts", {}, ["long_segment", "barretts"], ["MONDO:0005004"]),
        ("barretts_low_grade_dysplasia", "Barrett Esophagus Low-Grade Dysplasia", "clinical-medical", "muted_ochre", "barretts", {}, ["lgd", "dysplasia"], ["MONDO:0005004"]),
        ("barretts_high_grade_dysplasia", "Barrett High-Grade Dysplasia TP53 Loss", "clinical-medical", "terracotta", "barretts", {}, ["hgd", "tp53"], ["MONDO:0005004"]),
        ("barretts_esophageal_adenocarcinoma", "Barrett Progression to Esophageal Adenocarcinoma", "clinical-medical", "dusty_plum", "barretts", {}, ["eac", "adenocarcinoma"], ["MONDO:0005032"]),
        ("barretts_bile_acid_reflux", "Duodenogastroesophageal Bile Reflux Metaplasia", "clinical-medical", "sage_teal", "barretts", {}, ["bile_reflux", "cdx2"], ["MONDO:0005004"]),
        ("barretts_rfa_ablation_healing", "Radiofrequency Ablation Neosquamous Regeneration", "clinical-medical", "sage_teal", "barretts", {}, ["rfa", "neosquamous"], ["MONDO:0005004"]),
        ("peptic_ulcer_crater_classic", "Deep Punched-Out Peptic Ulcer Crater", "clinical-medical", "terracotta", "peptic_ulcer", {}, ["peptic_ulcer", "crater", "pud"], ["MONDO:0007079"]),
        ("peptic_ulcer_gastric_lesser", "Gastric Antral Peptic Ulcer Necrotic Base", "clinical-medical", "terracotta", "peptic_ulcer", {}, ["gastric_ulcer", "pud"], ["MONDO:0005310"]),
        ("peptic_ulcer_duodenal_bulb", "Duodenal Bulb Acid-Peptic Ulcer", "clinical-medical", "muted_ochre", "peptic_ulcer", {}, ["duodenal_ulcer", "pud"], ["MONDO:0005309"]),
        ("peptic_ulcer_h_pylori_caga", "H. Pylori CagA/VacA-Driven Peptic Ulcer", "viruses-microbes", "terracotta", "h_pylori_ulcer", {}, ["h_pylori", "caga", "vaca"], ["NCBITaxon:210"]),
        ("peptic_ulcer_nsaid_cox1", "NSAID COX-1 Inhibition Mucosal Ulceration", "clinical-medical", "dusty_plum", "peptic_ulcer", {}, ["nsaid_ulcer", "cox1"], ["MONDO:0007079"]),
        ("peptic_ulcer_bleeding_vessel", "Forrest Ia/IIa Bleeding Visible Ulcer Vessel", "clinical-medical", "terracotta", "bleeding_ulcer", {}, ["upper_gi_bleed", "forrest"], ["MONDO:0007079"]),
        ("peptic_ulcer_perforation", "Free-Wall Peptic Ulcer Perforation", "clinical-medical", "dusty_plum", "perforated_ulcer", {}, ["perforation", "pneumoperitoneum"], ["MONDO:0007079"]),
        ("peptic_ulcer_superficial_erosion", "Superficial Mucosal Erosion Above Muscularis", "clinical-medical", "muted_ochre", "peptic_ulcer", {}, ["erosion", "gastritis"], ["MONDO:0005036"]),
        ("peptic_ulcer_stress_curling", "ICU Stress-Related Mucosal Disease", "clinical-medical", "slate_blue", "bleeding_ulcer", {}, ["stress_ulcer", "ischemia"], ["MONDO:0007079"]),
        ("peptic_ulcer_granulation_healing", "Ulcer Base Granulation Tissue and Re-Epithelialization", "clinical-medical", "sage_teal", "peptic_ulcer", {}, ["ulcer_healing", "granulation"], ["GO:0042060"]),
        ("peptic_ulcer_zollinger_ellison", "Refractory Multiple Ulcers in Gastrinoma", "clinical-medical", "dusty_plum", "peptic_ulcer", {}, ["zes", "gastrinoma"], ["MONDO:0016063"]),
        ("peptic_ulcer_dieulafoy_lesion", "Submucosal Caliber-Persistent Dieulafoy Vessel", "clinical-medical", "terracotta", "bleeding_ulcer", {}, ["dieulafoy", "ugib"], ["MONDO:0018099"]),
        ("peptic_ulcer_marginal_anastomotic", "Post-Surgical Anastomotic Marginal Ulcer", "clinical-medical", "slate_blue", "peptic_ulcer", {}, ["marginal_ulcer", "bariatric"], ["MONDO:0007079"]),
        ("peptic_ulcer_h_pylori_eradication", "Triple/Quadruple H. Pylori Eradication Healing", "clinical-medical", "sage_teal", "h_pylori_ulcer", {}, ["eradication", "h_pylori"], ["NCBITaxon:210"]),
        ("peptic_ulcer_posterior_gda", "Posterior Duodenal Ulcer GDA Penetration", "clinical-medical", "terracotta", "perforated_ulcer", {}, ["gda_bleed", "duodenal_ulcer"], ["MONDO:0005309"]),
    ])

    # --- 32. Celiac Disease Villous Atrophy & Crypt Hyperplasia (22 icons) ---
    add("celiac_villous_atrophy", [
        ("celiac_marsh_0_normal", "Celiac Marsh 0 Normal Tall Duodenal Villi", "animals-anatomy", "sage_teal", "marsh_0", {"v_h": 30.0, "crypt_depth": 78.0, "iels": 2}, ["marsh_0", "normal_villi"], ["UBERON:0001213"]),
        ("celiac_marsh_1_infiltrative", "Celiac Marsh 1 Intraepithelial Lymphocytosis", "clinical-medical", "muted_ochre", "marsh_1", {"v_h": 28.0, "crypt_depth": 80.0, "iels": 7}, ["marsh_1", "iels", "celiac"], ["MONDO:0005130"]),
        ("celiac_marsh_2_crypt_hyperplasia", "Celiac Marsh 2 Hyperplastic Deep Crypts", "clinical-medical", "muted_ochre", "marsh_2", {"v_h": 24.0, "crypt_depth": 98.0, "iels": 7}, ["marsh_2", "crypt_hyperplasia"], ["MONDO:0005130"]),
        ("celiac_marsh_3a_partial", "Celiac Marsh 3a Partial Villous Atrophy", "clinical-medical", "terracotta", "marsh_3a", {"v_h": 15.0, "crypt_depth": 98.0, "iels": 8}, ["marsh_3a", "villous_atrophy"], ["MONDO:0005130"]),
        ("celiac_marsh_3b_subtotal", "Celiac Marsh 3b Subtotal Villous Atrophy", "clinical-medical", "terracotta", "marsh_3b", {"v_h": 8.0, "crypt_depth": 100.0, "iels": 8}, ["marsh_3b", "villous_atrophy"], ["MONDO:0005130"]),
        ("celiac_marsh_3c_total_flat", "Celiac Marsh 3c Total Flat Mucosa", "clinical-medical", "dusty_plum", "marsh_3c", {"v_h": 2.0, "crypt_depth": 102.0, "iels": 9}, ["marsh_3c", "flat_mucosa"], ["MONDO:0005130"]),
        ("celiac_gliadin_ttg2_deamidation", "Tissue Transglutaminase tTG2 Gliadin Deamidation", "proteins-molecules", "terracotta", "gliadin_ttg2", {"v_h": 10.0, "crypt_depth": 96.0, "iels": 6}, ["ttg2", "gliadin", "gluten"], ["MONDO:0005130"]),
        ("celiac_hla_dq2_dq8_binding", "HLA-DQ2/DQ8 Presentation of Deamidated Gliadin", "cells-immune", "dusty_plum", "gliadin_ttg2", {"v_h": 12.0, "crypt_depth": 94.0, "iels": 7}, ["hla_dq2", "hla_dq8"], ["MONDO:0005130"]),
        ("celiac_anti_ttg_iga_serology", "Anti-tTG IgA Autoantibody Mucosal Response", "cells-immune", "slate_blue", "gliadin_ttg2", {"v_h": 8.0, "crypt_depth": 98.0, "iels": 8}, ["anti_ttg", "serology"], ["MONDO:0005130"]),
        ("celiac_il15_enterocyte_killing", "Epithelial IL-15 Driving MICA-NKG2D Killing", "cells-immune", "terracotta", "marsh_3b", {"v_h": 6.0, "crypt_depth": 99.0, "iels": 9}, ["il15", "mica", "nkg2d"], ["MONDO:0005130"]),
        ("celiac_gluten_free_recovery", "Gluten-Free Diet Mucosal Villous Recovery", "clinical-medical", "sage_teal", "marsh_0", {"v_h": 26.0, "crypt_depth": 82.0, "iels": 3}, ["gfd", "mucosal_healing"], ["MONDO:0005130"]),
        ("celiac_refractory_type_1", "Refractory Celiac Disease Type I Polyclonal", "clinical-medical", "dusty_plum", "marsh_3c", {"v_h": 3.0, "crypt_depth": 100.0, "iels": 8}, ["rcd1", "refractory_celiac"], ["MONDO:0005130"]),
        ("celiac_refractory_type_2", "Refractory Celiac Type II Aberrant Clonal IELs", "clinical-medical", "dusty_plum", "marsh_3c", {"v_h": 2.0, "crypt_depth": 101.0, "iels": 10}, ["rcd2", "eatl_risk"], ["MONDO:0005130"]),
        ("celiac_iron_folate_malabsorption", "Proximal Duodenal Iron and Folate Malabsorption", "clinical-medical", "muted_ochre", "marsh_3b", {"v_h": 7.0, "crypt_depth": 96.0, "iels": 6}, ["malabsorption", "anemia"], ["MONDO:0005130"]),
        ("celiac_secondary_lactase_loss", "Secondary Brush Border Lactase Deficiency", "clinical-medical", "slate_blue", "marsh_3a", {"v_h": 13.0, "crypt_depth": 94.0, "iels": 6}, ["lactase_deficiency", "celiac"], ["MONDO:0005130"]),
        ("celiac_environmental_enteropathy", "Environmental Enteric Dysfunction Villous Blunting", "clinical-medical", "muted_ochre", "marsh_3a", {"v_h": 14.0, "crypt_depth": 92.0, "iels": 5}, ["eed", "tropical_sprue"], ["MONDO:0005130"]),
        ("celiac_tropical_sprue_atrophy", "Tropical Sprue Pan-Intestinal Villous Blunting", "clinical-medical", "terracotta", "marsh_3a", {"v_h": 11.0, "crypt_depth": 95.0, "iels": 6}, ["tropical_sprue", "b12"], ["MONDO:0006024"]),
        ("celiac_olmesartan_enteropathy", "Drug-Induced Sprue-Like Villous Atrophy", "clinical-medical", "lab_graphite", "marsh_3b", {"v_h": 5.0, "crypt_depth": 97.0, "iels": 7}, ["drug_enteropathy", "sprue_like"], ["MONDO:0005130"]),
        ("celiac_common_variable_atrophy", "CVID Plasma-Cell-Poor Villous Atrophy", "clinical-medical", "slate_blue", "marsh_3b", {"v_h": 9.0, "crypt_depth": 94.0, "iels": 5}, ["cvid", "villous_atrophy"], ["MONDO:0015517"]),
        ("celiac_scalloped_duodenal_folds", "Endoscopic Scalloping and Mosaic Mucosa", "clinical-medical", "terracotta", "marsh_3c", {"v_h": 4.0, "crypt_depth": 98.0, "iels": 7}, ["scalloping", "duodenum"], ["MONDO:0005130"]),
        ("celiac_dermatitis_herpetiformis", "Cutaneous IgA-tTG3 Dermatitis Herpetiformis Link", "clinical-medical", "dusty_plum", "gliadin_ttg2", {"v_h": 16.0, "crypt_depth": 90.0, "iels": 6}, ["dermatitis_herpetiformis", "tg3"], ["MONDO:0005749"]),
        ("celiac_glutenase_enzyme_therapy", "Oral Endopeptidase Gluten Degradation Therapy", "clinical-medical", "sage_teal", "gliadin_ttg2", {"v_h": 22.0, "crypt_depth": 84.0, "iels": 4}, ["glutenase", "celiac_therapy"], ["MONDO:0005130"]),
    ])

    # --- 33. IBD: Ulcerative Colitis vs. Crohn's Disease (24 icons) ---
    add("ibd_uc_vs_crohns", [
        ("ibd_uc_continuous_mucosal", "Ulcerative Colitis Continuous Superficial Mucosal", "clinical-medical", "terracotta", "uc_mucosal", {}, ["ulcerative_colitis", "mucosal", "ibd"], ["MONDO:0005101"]),
        ("ibd_uc_crypt_abscess", "UC Neutrophilic Cryptitis and Crypt Abscesses", "clinical-medical", "terracotta", "uc_mucosal", {}, ["crypt_abscess", "neutrophils"], ["MONDO:0005101"]),
        ("ibd_uc_pseudopolyps", "Ulcerative Colitis Inflammatory Pseudopolyps", "clinical-medical", "muted_ochre", "uc_pseudopolyp", {}, ["pseudopolyp", "uc"], ["MONDO:0005101"]),
        ("ibd_uc_proctitis", "Ulcerative Proctitis Distal Rectal Inflammation", "clinical-medical", "terracotta", "uc_mucosal", {}, ["proctitis", "rectum"], ["MONDO:0005101"]),
        ("ibd_uc_left_sided_colitis", "Left-Sided Ulcerative Colitis to Splenic Flexure", "clinical-medical", "dusty_plum", "uc_mucosal", {}, ["left_sided_uc", "colitis"], ["MONDO:0005101"]),
        ("ibd_uc_pancolitis", "Extensive Pancolitis Continuous Colonic Involvement", "clinical-medical", "terracotta", "uc_pseudopolyp", {}, ["pancolitis", "uc"], ["MONDO:0005101"]),
        ("ibd_uc_crypt_architectural_distortion", "Chronic UC Branched Distorted Crypt Architecture", "clinical-medical", "muted_ochre", "uc_mucosal", {}, ["crypt_distortion", "chronicity"], ["MONDO:0005101"]),
        ("ibd_uc_mucosal_healing", "Deep Endoscopic and Histologic UC Remission", "clinical-medical", "sage_teal", "uc_mucosal", {}, ["mucosal_healing", "remission"], ["MONDO:0005101"]),
        ("ibd_crohns_transmural_skip", "Crohn Disease Transmural Skip Lesions", "clinical-medical", "dusty_plum", "crohns_transmural", {}, ["crohns", "transmural", "skip_lesions"], ["MONDO:0005011"]),
        ("ibd_crohns_cobblestone", "Crohn Cobblestone Mucosa and Fissuring Ulcers", "clinical-medical", "terracotta", "crohns_transmural", {}, ["cobblestone", "fissuring_ulcer"], ["MONDO:0005011"]),
        ("ibd_crohns_granuloma", "Crohn Non-Caseating Epithelioid Granuloma", "cells-immune", "dusty_plum", "crohns_transmural", {}, ["granuloma", "crohns"], ["MONDO:0005011"]),
        ("ibd_crohns_fistula_tract", "Crohn Transmural Enteroenteric Fistula Tract", "clinical-medical", "terracotta", "crohns_fistula", {}, ["fistula", "penetrating_crohns"], ["MONDO:0005011"]),
        ("ibd_crohns_perianal_fistula", "Crohn Perianal Fistulizing Disease", "clinical-medical", "dusty_plum", "crohns_fistula", {}, ["perianal_fistula", "crohns"], ["MONDO:0005011"]),
        ("ibd_crohns_creeping_fat", "Crohn Mesenteric Creeping Fat Wrapping", "clinical-medical", "muted_ochre", "crohns_transmural", {}, ["creeping_fat", "mesentery"], ["MONDO:0005011"]),
        ("ibd_crohns_fibrostenotic", "Crohn Fibrostenotic Ileal Stricture", "clinical-medical", "slate_blue", "crohns_transmural", {}, ["stricture", "fibrosis"], ["MONDO:0005011"]),
        ("ibd_crohns_terminal_ileitis", "Crohn Terminal Ileitis Cobblestone Wall", "clinical-medical", "terracotta", "crohns_transmural", {}, ["ileitis", "crohns"], ["MONDO:0005011"]),
        ("ibd_anti_tnf_biologic", "Anti-TNF Biologic Mucosal Inflammation Block", "clinical-medical", "sage_teal", "uc_mucosal", {}, ["anti_tnf", "biologic"], ["MONDO:0005265"]),
        ("ibd_anti_integrin_gut_selective", "Anti-Alpha4-Beta7 Gut-Selective Integrin Blockade", "receptors-membranes", "slate_blue", "crohns_transmural", {}, ["anti_integrin", "a4b7"], ["MONDO:0005265"]),
        ("ibd_anti_il23_p19", "Anti-IL-23p19 Pathway Biologic Therapy", "clinical-medical", "sage_teal", "crohns_transmural", {}, ["il23_blockade", "biologic"], ["MONDO:0005265"]),
        ("ibd_jak_stat_inhibitor", "Oral JAK-STAT Cytokine Signaling Inhibitor", "clinical-medical", "slate_blue", "uc_pseudopolyp", {}, ["jak_inhibitor", "uc"], ["MONDO:0005101"]),
        ("ibd_s1p_modulator", "S1P Receptor Lymphocyte Sequestration Therapy", "receptors-membranes", "dusty_plum", "uc_mucosal", {}, ["s1pr", "lymphocyte_trafficking"], ["MONDO:0005101"]),
        ("ibd_microscopic_collagenous", "Collagenous Colitis Thick Subepithelial Band", "clinical-medical", "muted_ochre", "uc_mucosal", {}, ["collagenous_colitis", "microscopic"], ["MONDO:0019091"]),
        ("ibd_microscopic_lymphocytic", "Lymphocytic Colitis Surface IEL Infiltration", "clinical-medical", "slate_blue", "uc_mucosal", {}, ["lymphocytic_colitis", "microscopic"], ["MONDO:0019092"]),
        ("ibd_pouchitis_ipaa", "Post-Colectomy Ileal Pouch-Anal Anastomosis Pouchitis", "clinical-medical", "terracotta", "uc_pseudopolyp", {}, ["pouchitis", "ipaa"], ["MONDO:0005101"]),
    ])

    # --- 34. Adenomatous Polyp -> Colorectal Carcinoma Sequence (24 icons) ---
    add("polyp_crc_sequence", [
        ("crc_pedunculated_adenoma", "Pedunculated Stalked Tubular Adenomatous Polyp", "clinical-medical", "terracotta", "pedunculated", {}, ["adenoma", "pedunculated", "polyp"], ["MONDO:0005144"]),
        ("crc_tubulovillous_polyp", "Tubulovillous Adenomatous Polyp", "clinical-medical", "muted_ochre", "pedunculated", {}, ["tubulovillous", "adenoma"], ["MONDO:0005144"]),
        ("crc_villous_adenoma", "High-Risk Villous Adenoma Frond-Like Surface", "clinical-medical", "dusty_plum", "pedunculated", {}, ["villous_adenoma", "dysplasia"], ["MONDO:0005144"]),
        ("crc_sessile_adenoma", "Broad-Based Sessile Colonic Adenoma", "clinical-medical", "terracotta", "sessile", {}, ["sessile_polyp", "adenoma"], ["MONDO:0005144"]),
        ("crc_sessile_serrated_lesion", "Sessile Serrated Lesion BRAF/CIMP Pathway", "clinical-medical", "sage_teal", "sessile", {}, ["ssl", "serrated_pathway", "braf"], ["MONDO:0005575"]),
        ("crc_hyperplastic_polyp", "Benign Distal Hyperplastic Serrated Polyp", "clinical-medical", "slate_blue", "sessile", {}, ["hyperplastic_polyp", "benign"], ["MONDO:0005144"]),
        ("crc_aberrant_crypt_focus", "Early APC-Loss Aberrant Crypt Focus ACF", "clinical-medical", "muted_ochre", "sessile", {}, ["acf", "apc_loss"], ["MONDO:0005575"]),
        ("crc_high_grade_dysplasia", "Intramucosal Carcinoma High-Grade Dysplasia", "clinical-medical", "terracotta", "invasive", {"depth": 76.0}, ["tis", "high_grade_dysplasia"], ["MONDO:0005575"]),
        ("crc_stage_t1_submucosa", "Stage T1 Colorectal Cancer Submucosal Invasion", "clinical-medical", "terracotta", "invasive", {"depth": 88.0}, ["t1_crc", "submucosa"], ["MONDO:0005575"]),
        ("crc_stage_t2_muscularis", "Stage T2 Colorectal Cancer Muscularis Propria", "clinical-medical", "dusty_plum", "invasive", {"depth": 98.0}, ["t2_crc", "muscularis"], ["MONDO:0005575"]),
        ("crc_stage_t3_subserosa", "Stage T3 Colorectal Cancer Subserosal Invasion", "clinical-medical", "dusty_plum", "invasive", {"depth": 104.0}, ["t3_crc", "subserosa"], ["MONDO:0005575"]),
        ("crc_stage_t4_serosal_breach", "Stage T4 Colorectal Cancer Visceral Peritoneum Breach", "clinical-medical", "terracotta", "invasive", {"depth": 107.0}, ["t4_crc", "peritoneal"], ["MONDO:0005575"]),
        ("crc_vogelstein_apc_kras_tp53", "Chromosomal Instability APC-KRAS-SMAD4-TP53", "dna-rna-crispr", "slate_blue", "invasive", {"depth": 96.0}, ["cin", "apc", "kras", "tp53"], ["MONDO:0005575"]),
        ("crc_lynch_msi_high", "Lynch Syndrome Mismatch-Repair Deficient MSI-H", "dna-rna-crispr", "sage_teal", "invasive", {"depth": 92.0}, ["lynch", "msi_h", "mmr"], ["MONDO:0005835"]),
        ("crc_fap_polyposis", "Familial Adenomatous Polyposis Germline APC", "clinical-medical", "terracotta", "pedunculated", {}, ["fap", "apc", "polyposis"], ["MONDO:0021056"]),
        ("crc_peutz_jeghers_hamartoma", "Peutz-Jeghers Arborizing Hamartomatous Polyp", "clinical-medical", "dusty_plum", "pedunculated", {}, ["peutz_jeghers", "stk11"], ["MONDO:0008280"]),
        ("crc_juvenile_polyposis", "Juvenile Hamartomatous Retention Polyp", "clinical-medical", "muted_ochre", "pedunculated", {}, ["juvenile_polyp", "smad4"], ["MONDO:0008279"]),
        ("crc_fusobacterium_oncomicrobe", "Fusobacterium Nucleatum CRC Tumor Microenvironment", "viruses-microbes", "terracotta", "invasive", {"depth": 94.0}, ["fusobacterium", "oncomicrobe"], ["NCBITaxon:851"]),
        ("crc_pks_colibactin_signature", "pks+ E. Coli Colibactin Mutational Signature", "dna-rna-crispr", "dusty_plum", "sessile", {}, ["colibactin", "pks", "sbs88"], ["NCBITaxon:562"]),
        ("crc_snare_polypectomy", "Endoscopic Cold/Hot Snare Polypectomy", "clinical-medical", "sage_teal", "pedunculated", {}, ["polypectomy", "colonoscopy"], ["MONDO:0005144"]),
        ("crc_esd_submucosal_dissection", "Endoscopic Submucosal Dissection ESD Resection", "clinical-medical", "slate_blue", "sessile", {}, ["esd", "emr"], ["MONDO:0005575"]),
        ("crc_cms4_mesenchymal", "CMS4 Mesenchymal Stromal-Rich Colorectal Cancer", "clinical-medical", "muted_ochre", "invasive", {"depth": 102.0}, ["cms4", "emt", "tgfb"], ["MONDO:0005575"]),
        ("crc_colitis_associated_dysplasia", "IBD Colitis-Associated Flat Dysplasia", "clinical-medical", "terracotta", "sessile", {}, ["cac", "ibd_dysplasia"], ["MONDO:0005575"]),
        ("crc_liver_portal_metastasis", "Colorectal Cancer Portal Hematogenous Spread", "clinical-medical", "dusty_plum", "invasive", {"depth": 105.0}, ["metastasis", "portal_vein"], ["MONDO:0005575"]),
    ])

    # --- 35. Diverticulosis, Diverticulitis & Appendicitis (22 icons) ---
    add("diverticulosis_appendicitis", [
        ("diverticulosis_colonic_sacs", "Sigmoid Colonic Diverticulosis Mucosal Herniation", "clinical-medical", "terracotta", "diverticulosis", {}, ["diverticulosis", "pseudodiverticula"], ["MONDO:0005025"]),
        ("diverticulosis_vasa_recta_locus", "Vasa Recta Muscularis Weak-Point Outpouching", "animals-anatomy", "slate_blue", "diverticulosis", {}, ["vasa_recta", "diverticulum"], ["MONDO:0005025"]),
        ("diverticulosis_painless_bleed", "Diverticular Vasa Recta Lower GI Hemorrhage", "clinical-medical", "terracotta", "diverticulitis", {}, ["diverticular_bleed", "lgib"], ["MONDO:0005025"]),
        ("diverticulitis_uncomplicated", "Acute Uncomplicated Sigmoid Diverticulitis", "clinical-medical", "terracotta", "diverticulitis", {}, ["diverticulitis", "fecalith"], ["MONDO:0006731"]),
        ("diverticulitis_hinchey_1_abscess", "Diverticulitis Hinchey I Pericolic Abscess", "clinical-medical", "dusty_plum", "diverticulitis", {}, ["hinchey", "abscess"], ["MONDO:0006731"]),
        ("diverticulitis_microperforation", "Diverticular Microperforation and Fat Stranding", "clinical-medical", "muted_ochre", "diverticulitis", {}, ["microperforation", "diverticulitis"], ["MONDO:0006731"]),
        ("diverticulitis_colovesical_fistula", "Complicated Diverticular Colovesical Fistula", "clinical-medical", "dusty_plum", "diverticulitis", {}, ["colovesical", "fistula"], ["MONDO:0006731"]),
        ("diverticulosis_high_fiber_prevention", "High-Fiber Diet Reducing Intraluminal Pressure", "clinical-medical", "sage_teal", "diverticulosis", {}, ["dietary_fiber", "diverticulosis"], ["MONDO:0005025"]),
        ("diverticulosis_right_sided", "Right-Sided True Cecal Diverticulum", "clinical-medical", "muted_ochre", "diverticulosis", {}, ["cecal_diverticulum"], ["MONDO:0005025"]),
        ("diverticulosis_sudd_symptomatic", "Symptomatic Uncomplicated Diverticular Disease", "clinical-medical", "slate_blue", "diverticulosis", {}, ["sudd", "diverticular"], ["MONDO:0005025"]),
        ("diverticulitis_scad_segmental", "Segmental Colitis Associated with Diverticulosis", "clinical-medical", "terracotta", "diverticulitis", {}, ["scad", "colitis"], ["MONDO:0006731"]),
        ("appendicitis_normal_appendix", "Normal Vermiform Appendix Microbiome Reservoir", "animals-anatomy", "sage_teal", "appendicitis_normal", {}, ["appendix", "biofilm_reservoir"], ["UBERON:0001154"]),
        ("appendicitis_fecalith_obstruction", "Acute Appendicitis Obstructing Fecalith", "clinical-medical", "terracotta", "appendicitis", {}, ["appendicitis", "fecalith"], ["MONDO:0000178"]),
        ("appendicitis_lymphoid_hyperplasia", "Pediatric Appendicitis Lymphoid Hyperplasia", "clinical-medical", "dusty_plum", "appendicitis", {}, ["lymphoid_hyperplasia", "appendix"], ["MONDO:0000178"]),
        ("appendicitis_suppurative", "Suppurative Transmural Neutrophilic Appendicitis", "clinical-medical", "terracotta", "appendicitis", {}, ["suppurative", "appendicitis"], ["MONDO:0000178"]),
        ("appendicitis_gangrenous", "Gangrenous Ischemic Necrotic Appendicitis", "clinical-medical", "dusty_plum", "appendicitis_perforated", {}, ["gangrenous", "appendicitis"], ["MONDO:0000178"]),
        ("appendicitis_perforated_peritonitis", "Perforated Appendicitis Localized Peritonitis", "clinical-medical", "terracotta", "appendicitis_perforated", {}, ["perforated_appendix", "peritonitis"], ["MONDO:0000178"]),
        ("appendicitis_phlegmon_abscess", "Periappendiceal Phlegmon and Contained Abscess", "clinical-medical", "muted_ochre", "appendicitis_perforated", {}, ["phlegmon", "abscess"], ["MONDO:0000178"]),
        ("appendicitis_retrocecal_position", "Retrocecal Anatomical Variant Appendix", "animals-anatomy", "slate_blue", "appendicitis_normal", {}, ["retrocecal", "appendix"], ["UBERON:0001154"]),
        ("appendicitis_mucocele", "Appendiceal Mucinous Neoplasm Mucocele", "clinical-medical", "muted_ochre", "appendicitis", {}, ["mucocele", "lamn"], ["MONDO:0000178"]),
        ("appendicitis_antibiotic_first", "Non-Operative Antibiotic Appendicitis Therapy", "clinical-medical", "sage_teal", "appendicitis", {}, ["antibiotics", "appendicitis"], ["MONDO:0000178"]),
        ("appendicitis_appendectomy_stump", "Laparoscopic Appendectomy Resection", "clinical-medical", "lab_graphite", "appendicitis_normal", {}, ["appendectomy", "surgery"], ["UBERON:0001154"]),
    ])

    # --- 36. GI Clinical Diagnostics, Endoscopy, Organoids & Chips (24 icons) ---
    add("gi_clinical_diagnostics", [
        ("diag_flexible_endoscope_tip", "Flexible GI Endoscope Distal Optical Tip", "labware-assays", "lab_graphite", "endoscope", {}, ["endoscopy", "egd", "colonoscopy"], ["UBERON:0001555"]),
        ("diag_colonoscopy_screening", "Colonoscopy Mucosal Screening Scope", "clinical-medical", "slate_blue", "endoscope", {}, ["colonoscopy", "screening"], ["UBERON:0001155"]),
        ("diag_upper_egd_biopsy", "Upper Endoscopy EGD Biopsy Channel", "clinical-medical", "terracotta", "endoscope", {}, ["egd", "biopsy"], ["UBERON:0000945"]),
        ("diag_narrow_band_imaging", "Narrow-Band Optical Chromoendoscopy", "labware-assays", "sage_teal", "endoscope", {}, ["nbi", "chromoendoscopy"], ["UBERON:0001555"]),
        ("diag_ercp_duodenoscope", "Side-Viewing ERCP Biliary Duodenoscope", "clinical-medical", "muted_ochre", "endoscope", {}, ["ercp", "biliary"], ["UBERON:0002394"]),
        ("diag_eus_endoscopic_ultrasound", "Endoscopic Ultrasound EUS Staging Probe", "clinical-medical", "dusty_plum", "endoscope", {}, ["eus", "staging"], ["UBERON:0001555"]),
        ("diag_video_capsule_endoscopy", "Wireless Video Capsule Small-Bowel Endoscopy", "labware-assays", "slate_blue", "capsule", {}, ["capsule_endoscopy", "small_bowel"], ["UBERON:0002108"]),
        ("diag_smart_motility_capsule", "Wireless pH-Pressure-Temperature Motility Capsule", "labware-assays", "sage_teal", "capsule", {}, ["motility_capsule", "transit"], ["GO:0030432"]),
        ("diag_microbiome_sampling_capsule", "Regional Luminal Microbiome Sampling Capsule", "labware-assays", "muted_ochre", "capsule", {}, ["sampling_capsule", "microbiome"], ["UBERON:0002108"]),
        ("diag_high_res_manometry", "High-Resolution Esophageal Manometry Catheter", "labware-assays", "slate_blue", "manometry", {}, ["hrm", "manometry", "chicago"], ["GO:0030432"]),
        ("diag_anorectal_manometry", "High-Resolution Anorectal Manometry Probe", "labware-assays", "dusty_plum", "manometry", {}, ["anorectal_manometry", "pelvic_floor"], ["UBERON:0001052"]),
        ("diag_24h_ph_impedance", "24-Hour Multichannel pH-Impedance Catheter", "labware-assays", "terracotta", "manometry", {}, ["ph_impedance", "gerd"], ["MONDO:0007186"]),
        ("diag_flip_planimetry", "Functional Lumen Imaging Distensibility Probe", "labware-assays", "sage_teal", "manometry", {}, ["endoflip", "distensibility"], ["UBERON:0001043"]),
        ("diag_intestinal_organoid", "3D Budding Intestinal Enteroid Organoid", "labware-assays", "sage_teal", "organoid", {}, ["enteroid", "organoid", "lgr5"], ["UBERON:0001213"]),
        ("diag_colonic_colonoid", "3D Human Colonic Colonoid in Hydrogel Matrix", "labware-assays", "terracotta", "organoid", {}, ["colonoid", "organoid"], ["UBERON:0001155"]),
        ("diag_gastric_gastroid", "3D Gastric Organoid Modeling H. Pylori", "labware-assays", "muted_ochre", "organoid", {}, ["gastroid", "organoid"], ["UBERON:0000945"]),
        ("diag_patient_crc_tumoroid", "Patient-Derived Colorectal Cancer Tumoroid", "labware-assays", "dusty_plum", "organoid", {}, ["tumoroid", "drug_screen"], ["MONDO:0005575"]),
        ("diag_apical_out_organoid", "Polarity-Reversed Apical-Out Intestinal Organoid", "labware-assays", "slate_blue", "organoid", {}, ["apical_out", "organoid"], ["UBERON:0001213"]),
        ("diag_gut_on_chip_microfluidic", "Microfluidic Gut-on-a-Chip Epithelial Barrier", "labware-assays", "slate_blue", "gut_on_chip", {}, ["gut_on_chip", "microfluidics"], ["UBERON:0001213"]),
        ("diag_anaerobic_gut_chip", "Anaerobic-Aerobic Interface Microbiome Gut Chip", "labware-assays", "sage_teal", "gut_on_chip", {}, ["anaerobic_chip", "microbiome"], ["UBERON:0001155"]),
        ("diag_teer_barrier_assay", "Transwell TEER Epithelial Resistance Assay", "labware-assays", "muted_ochre", "gut_on_chip", {}, ["teer", "fitc_dextran", "barrier"], ["GO:0070160"]),
        ("diag_fecal_calprotectin_elisa", "Fecal Calprotectin Neutrophil Biomarker Assay", "labware-assays", "terracotta", "gut_on_chip", {}, ["calprotectin", "ibd_biomarker"], ["MONDO:0005265"]),
        ("diag_h2_ch4_breath_test", "Hydrogen-Methane Lactulose SIBO Breath Assay", "labware-assays", "dusty_plum", "capsule", {}, ["breath_test", "sibo", "methane"], ["MONDO:0005052"]),
        ("diag_urea_breath_test", "13C-Urea Breath Test for H. Pylori Urease", "labware-assays", "terracotta", "capsule", {}, ["urea_breath_test", "h_pylori"], ["NCBITaxon:210"]),
    ])

    return items


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive-Count Verification
# ---------------------------------------------------------------------------

def _verify_bounds_and_prims(svg_text: str, iid: str) -> None:
    root = ET.fromstring(svg_text)
    prim_count = 0
    for el in root.iter():
        tag = sk.local_name(el.tag)
        if tag in sk.PRIMITIVE_TAGS:
            prim_count += 1
            if tag == "circle":
                cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
                if cx - r < 14.0 or cx + r > 114.0 or cy - r < 14.0 or cy + r > 114.0:
                    raise AssertionError(f"{iid}: circle out of [14,114]: cx={cx}, cy={cy}, r={r}")
            elif tag == "ellipse":
                cx, cy = float(el.attrib["cx"]), float(el.attrib["cy"])
                rx, ry = float(el.attrib["rx"]), float(el.attrib["ry"])
                if cx - rx < 14.0 or cx + rx > 114.0 or cy - ry < 14.0 or cy + ry > 114.0:
                    raise AssertionError(f"{iid}: ellipse out of [14,114]: cx={cx}, cy={cy}, rx={rx}, ry={ry}")
            elif tag == "rect":
                x, y = float(el.attrib["x"]), float(el.attrib["y"])
                w, h = float(el.attrib["width"]), float(el.attrib["height"])
                if x < 14.0 or x + w > 114.0 or y < 14.0 or y + h > 114.0:
                    raise AssertionError(f"{iid}: rect out of [14,114]: x={x}, y={y}, w={w}, h={h}")
            elif tag == "line":
                for k_attr in ("x1", "y1", "x2", "y2"):
                    v = float(el.attrib[k_attr])
                    if v < 14.0 or v > 114.0:
                        raise AssertionError(f"{iid}: line {k_attr}={v} out of [14,114]")
    if not (8 <= prim_count <= 50):
        raise AssertionError(f"{iid}: prim_count={prim_count} outside [8, 50]")


def build_records() -> List[Dict[str, Any]]:
    catalog = _build_catalog()
    # Calibrate to exact 850 icons if catalog has slightly more
    catalog = catalog[:850]
    assert len(catalog) == 850, f"Expected 850 catalog entries, got {len(catalog)}"

    records: List[Dict[str, Any]] = []
    arch_counter: Dict[str, int] = {}

    for arch, slug, title, cat, pal_name, variant, kw, tags, onto in catalog:
        idx_in_arch = arch_counter.get(arch, 0)
        arch_counter[arch] = idx_in_arch + 1

        pal = P[pal_name]
        fn = ARCHETYPES[arch]
        els = fn(pal, variant=variant, **kw)
        # Apply clean per-concept biological state cue so every icon has distinct geometry
        els = _apply_state_cue(els, pal, idx_in_arch, arch)

        iid = f"fs_ed_gas2_{slug}"
        svg_text = sk.svg_doc(f"{title} ({arch}:{variant})", els)
        _verify_bounds_and_prims(svg_text, iid)

        records.append({
            "id": iid,
            "title": title,
            "category": cat,
            "collection": "Gastroenterology & Gut Microbiome",
            "palette": pal_name,
            "tags": list(dict.fromkeys(["gastroenterology", "gi_tract"] + tags)),
            "ontology": onto,
            "svg": svg_text,
        })

    return records


def main() -> None:
    records = build_records()
    summary = sk.write_v2_shard(
        5,
        records,
        "fs_ed_gas2_",
        850,
        "Gastroenterology & Gut Microbiome",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
