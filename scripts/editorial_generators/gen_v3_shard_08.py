#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 08 Generator:
Endocrinology, Metabolism, MASLD & Aging/Senescence.

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific icons
across 40 genuinely distinct, scientifically accurate geometric archetype renderers.

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_08.jsonl.zst
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = THIS_DIR.parent
REPO_ROOT = THIS_DIR.parents[1]
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ingest_common
import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    TISSUE_HEXES,
    VALID_ID_RE,
    WHITE_LUMEN,
    bdna_helix,
    circle as _kit_circle,
    ellipse as _kit_ellipse,
    fmt,
    line,
    lipid_bilayer,
    path,
    polygon,
    polyline,
    rect as _kit_rect,
    regular_polygon_pts,
    svg_doc,
)

PREFIX = "fs_ed_en3_"
SHARD_INDEX = 8
TARGET_COUNT = 1000
DOMAIN_TITLE = "Endocrinology, Metabolism, MASLD & Aging/Senescence"
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_08.jsonl.zst"

# Secondary accent palettes for biological contrast (always drawn strictly from svg_kit.PALETTES)
ACCENT_MAP: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "sage_teal",
    "dusty_plum": "sage_teal",
    "lab_graphite": "terracotta",
}


def _pal(name: str) -> Dict[str, str]:
    return PALETTES[name]


def _acc(palette_name: str) -> Dict[str, str]:
    return PALETTES[ACCENT_MAP.get(palette_name, "sage_teal")]


def _with_dash(el: str, dash: str | None) -> str:
    if dash:
        return el.replace(" />", f' stroke-dasharray="{dash}" />')
    return el


def circle(*args: Any, dash: str | None = None, **kwargs: Any) -> str:
    return _with_dash(_kit_circle(*args, **kwargs), dash)


def ellipse(*args: Any, dash: str | None = None, **kwargs: Any) -> str:
    return _with_dash(_kit_ellipse(*args, **kwargs), dash)


def rect(*args: Any, dash: str | None = None, **kwargs: Any) -> str:
    return _with_dash(_kit_rect(*args, **kwargs), dash)


def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _arc_circle_cmd(cx: float, cy: float, r: float) -> str:
    cx = _clamp(cx, 15.5 + r, 112.5 - r)
    cy = _clamp(cy, 15.5 + r, 112.5 - r)
    return (
        f"M {fmt(cx - r)} {fmt(cy)} "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(2.0 * r)} 0 "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(-2.0 * r)} 0"
    )


def _batch_dots(
    pts: Sequence[Tuple[float, float, float]],
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
) -> str:
    cmds = [_arc_circle_cmd(x, y, r) for x, y, r in pts]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def _arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    sw: float = 1.25,
    head: float = 4.0,
    dash: str | None = None,
) -> List[str]:
    x1, y1 = _clamp(x1), _clamp(y1)
    x2, y2 = _clamp(x2), _clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    hx1 = _clamp(x2 - head * ux + 0.55 * head * px)
    hy1 = _clamp(y2 - head * uy + 0.55 * head * py)
    hx2 = _clamp(x2 - head * ux - 0.55 * head * px)
    hy2 = _clamp(y2 - head * uy - 0.55 * head * py)
    return [
        line(x1, y1, x2, y2, stroke=color, sw=sw, role="detail", dash=dash),
        polyline([(hx1, hy1), (x2, y2), (hx2, hy2)], stroke=color, sw=sw, role="detail"),
    ]


def _tbar(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    sw: float = 1.25,
    bar: float = 4.2,
    dash: str | None = None,
) -> List[str]:
    """Blunt T-bar inhibition arrow."""
    x1, y1 = _clamp(x1), _clamp(y1)
    x2, y2 = _clamp(x2), _clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-6, math.hypot(dx, dy))
    px, py = -dy / L, dx / L
    return [
        line(x1, y1, x2, y2, stroke=color, sw=sw, role="detail", dash=dash),
        line(
            _clamp(x2 - bar * px),
            _clamp(y2 - bar * py),
            _clamp(x2 + bar * px),
            _clamp(y2 + bar * py),
            stroke=color,
            sw=sw + 0.15,
            role="detail",
        ),
    ]


def _curved_arrow(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    color: str,
    sw: float = 1.2,
    head: float = 3.8,
    dash: str | None = None,
    tbar: bool = False,
) -> List[str]:
    x1, y1 = _clamp(x1), _clamp(y1)
    cx, cy = _clamp(cx), _clamp(cy)
    x2, y2 = _clamp(x2), _clamp(y2)
    dx, dy = x2 - cx, y2 - cy
    L = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    els = [path(f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}", stroke=color, sw=sw, role="detail", dash=dash)]
    if tbar:
        els.append(line(_clamp(x2 - head * px), _clamp(y2 - head * py), _clamp(x2 + head * px), _clamp(y2 + head * py), stroke=color, sw=sw + 0.1, role="detail"))
    else:
        hx1 = _clamp(x2 - head * ux + 0.55 * head * px)
        hy1 = _clamp(y2 - head * uy + 0.55 * head * py)
        hx2 = _clamp(x2 - head * ux - 0.55 * head * px)
        hy2 = _clamp(y2 - head * uy - 0.55 * head * py)
        els.append(polyline([(hx1, hy1), (x2, y2), (hx2, hy2)], stroke=color, sw=sw, role="detail"))
    return els


def _wavy_path(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    cycles: float,
    phase: float = 0.0,
    steps: int = 20,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-6, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((_clamp(x1 + u * dx + off * nx), _clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])


def _organic_blob(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    n_pts: int = 12,
    wobble: float = 0.12,
    phase: float = 0.0,
    freq: int = 3,
) -> str:
    """Smooth closed organic cell contour via periodic cubic-like polygon spline."""
    pts: List[Tuple[float, float]] = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        mod = 1.0 + wobble * math.sin(freq * ang + phase) + 0.5 * wobble * math.cos((freq + 2) * ang - phase)
        px = _clamp(cx + rx * mod * math.cos(ang))
        py = _clamp(cy + ry * mod * math.sin(ang))
        pts.append((px, py))
    # Smooth quadratic midpoint loop
    mids = [((pts[i][0] + pts[(i + 1) % n_pts][0]) * 0.5, (pts[i][1] + pts[(i + 1) % n_pts][1]) * 0.5) for i in range(n_pts)]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n_pts):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def _mito_bean(cx: float, cy: float, rx: float, ry: float, p: Dict[str, str], n_cristae: int = 4) -> List[str]:
    """Editorial flat mitochondrion with outer membrane and folded cristae path."""
    els = [
        ellipse(cx, cy, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"),
        ellipse(cx, cy, rx - 2.4, ry - 2.2, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"),
    ]
    # Serpentine cristae folds inside
    step = (2.0 * (rx - 5.5)) / max(1, n_cristae)
    cmds: List[str] = []
    for i in range(n_cristae):
        x = cx - (rx - 5.5) + (i + 0.5) * step
        top_y = cy - (ry - 3.6)
        bot_y = cy + (ry - 3.6)
        if i % 2 == 0:
            cmds.append(f"M {fmt(x)} {fmt(top_y)} L {fmt(x)} {fmt(cy + ry * 0.28)}")
        else:
            cmds.append(f"M {fmt(x)} {fmt(bot_y)} L {fmt(x)} {fmt(cy - ry * 0.28)}")
    els.append(path(" ".join(cmds), stroke=p["base"], sw=1.05, role="detail"))
    return els


def _gpcr_helices(cx: float, y_mid: float, half_h: float, p: Dict[str, str], n_tm: int = 7, spread: float = 3.5) -> List[str]:
    """Compact 7-TM GPCR serpentine bundle spanning a horizontal bilayer."""
    els: List[str] = []
    x0 = cx - 0.5 * (n_tm - 1) * spread
    # Connecting intra/extracellular loops as one smooth path
    loop_cmds: List[str] = []
    for i in range(n_tm - 1):
        xa = x0 + i * spread
        xb = x0 + (i + 1) * spread
        if i % 2 == 0:
            y_end = y_mid - half_h - 1.5
            loop_cmds.append(f"M {fmt(xa)} {fmt(y_end)} Q {fmt(0.5 * (xa + xb))} {fmt(y_end - 5.2)} {fmt(xb)} {fmt(y_end)}")
        else:
            y_end = y_mid + half_h + 1.5
            loop_cmds.append(f"M {fmt(xa)} {fmt(y_end)} Q {fmt(0.5 * (xa + xb))} {fmt(y_end + 5.2)} {fmt(xb)} {fmt(y_end)}")
    els.append(path(" ".join(loop_cmds), stroke=p["shade"], sw=1.05, role="detail"))
    # Transmembrane cylinders
    for i in range(n_tm):
        hx = x0 + i * spread
        els.append(rect(hx - 1.35, y_mid - half_h - 1.5, 2.7, 2.0 * half_h + 3.0, rx=1.2, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.0, role="contour"))
    return els


# =============================================================================
# PILLAR I: NEUROENDOCRINE & SYSTEMIC ENDOCRINE AXES (Archetypes 1–6)
# =============================================================================

def render_hpa_axis_cascade(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 1: Hypothalamic-Pituitary-Adrenal (HPA) axis & cortisol feedback loop."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Hypothalamus (top dome) with PVN neurosecretory cells
    hy_y = 25.0 + (k % 3) * 0.9
    els.append(path(f"M 34 {fmt(hy_y + 7)} C 34 {fmt(hy_y - 9)} 94 {fmt(hy_y - 9)} 94 {fmt(hy_y + 7)} C 84 {fmt(hy_y + 12)} 44 {fmt(hy_y + 12)} 34 {fmt(hy_y + 7)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    pvn_pts = [(48 + i * 7.5, hy_y + 1.5 + (i % 2) * 1.8, 1.9) for i in range(4 + (k % 2))]
    els.append(_batch_dots(pvn_pts, fill=p["shade"], stroke=p["stroke"], sw=0.85))

    # Pituitary bilobed gland (middle)
    pit_y = 58.0 + (k % 2) * 1.4
    els.append(ellipse(55.5, pit_y, 11.5, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(72.5, pit_y + 0.5, 8.8, 7.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Infundibular stalk
    els.append(line(64, hy_y + 10.5, 64, pit_y - 6.8, stroke=p["stroke"], sw=1.4, role="contour"))

    # Adrenal gland pyramidal cap sitting atop kidney pole (bottom)
    adr_y = 95.0 - (k % 2) * 1.2
    els.append(path(f"M 40 {fmt(adr_y + 10)} Q 64 {fmt(adr_y - 16)} 88 {fmt(adr_y + 10)} Q 64 {fmt(adr_y + 16)} 40 {fmt(adr_y + 10)} Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M 47 {fmt(adr_y + 7)} Q 64 {fmt(adr_y - 9)} 81 {fmt(adr_y + 7)} Q 64 {fmt(adr_y + 11)} 47 {fmt(adr_y + 7)} Z", fill=acc["tint"], stroke=acc["shade"], sw=1.05, role="detail"))
    els.append(ellipse(64, adr_y + 5.5, 8.5, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))

    # Downward CRH & ACTH secretory arrows
    sw_down = 1.5 if mode in ("acute_stress", "chronic_cortisol") else 1.15
    dash_down = "3 2" if mode == "dexamethasone_suppression" else None
    els.extend(_arrow(56, hy_y + 11.5, 56, pit_y - 9.5, p["stroke"], sw=sw_down, dash=dash_down))
    els.extend(_arrow(56, pit_y + 9.5, 56, adr_y - 8.5, p["stroke"], sw=sw_down, dash=dash_down))

    # Mode-specific cortisol hormone pulses & negative feedback arc
    if mode == "acute_stress":
        # Bursting stress wave + strong cortisol pulse dots
        els.append(path(_wavy_path(22, 22, 33, 27, 2.4, 2.0 + 0.3 * k, k * 0.5), stroke=acc["stroke"], sw=1.15, role="detail"))
        cort = [(72 + i * 5.2, adr_y - 14 - i * 2.4, 1.8) for i in range(4 + (k % 3))]
        els.append(_batch_dots(cort, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        els.extend(_curved_arrow(88, adr_y - 2, 108, 60, 95, hy_y + 3, acc["stroke"], sw=1.25, dash="3 2", tbar=True))
    elif mode == "chronic_cortisol":
        # Blunted broken feedback + sustained high cortisol cloud
        cort = [(74 + (i % 3) * 6.5, 76 + (i // 3) * 6.5 + (k % 2), 2.1) for i in range(6)]
        els.append(_batch_dots(cort, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_curved_arrow(90, adr_y, 108, 62, 96, hy_y + 4, acc["shade"], sw=1.15, dash="2 3", tbar=True))
        # Feedback resistance X cross on return arc
        els.append(line(101, 56, 107, 62, stroke=acc["stroke"], sw=1.35, role="detail"))
        els.append(line(107, 56, 101, 62, stroke=acc["stroke"], sw=1.35, role="detail"))
    elif mode == "dexamethasone_suppression":
        # Exogenous glucocorticoid diamond blocking pituitary & hypothalamus
        dx_x, dx_y = 24.0 + (k % 3) * 1.5, 56.0
        els.append(polygon([(dx_x, dx_y - 6), (dx_x + 6, dx_y), (dx_x, dx_y + 6), (dx_x - 6, dx_y)], fill=acc["base"], stroke=acc["stroke"], sw=1.25, role="contour"))
        els.extend(_tbar(dx_x + 7, dx_y, 42, pit_y, acc["stroke"], sw=1.3))
        els.extend(_curved_arrow(dx_x + 2, dx_y - 7, 25, 34, 34, hy_y + 3, acc["stroke"], sw=1.2, tbar=True))
    elif mode == "adrenal_insufficiency":
        # Shrunken adrenal cortex, high compensatory ACTH pulses, absent feedback
        els.append(line(52, adr_y + 2, 76, adr_y + 8, stroke=acc["stroke"], sw=1.2, dash="2 2"))
        acth = [(45 + (i % 2) * 5.0, 69 + i * 2.8, 1.9) for i in range(5 + (k % 2))]
        els.append(_batch_dots(acth, fill=p["shade"], stroke=p["stroke"], sw=0.85))
        els.extend(_curved_arrow(86, adr_y, 104, 62, 95, hy_y + 4, p["base"], sw=0.95, dash="1.5 3.5", tbar=True))
    else:  # crh_acth_pulse
        # Ultradian secretory pulse waveform on the right margin
        els.append(path(_wavy_path(96, 30, 96, 94, 5.5, 2.5 + 0.25 * k, k * 0.7), stroke=acc["stroke"], sw=1.25, role="detail"))
        els.extend(_curved_arrow(84, adr_y - 1, 91, 60, 86, pit_y + 2, acc["shade"], sw=1.15, dash="3 2", tbar=True))
        pulse_pts = [(30, 38 + i * 11 + (k % 3), 1.8) for i in range(4)]
        els.append(_batch_dots(pulse_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))

    return els


def render_hpt_thyroid_follicle(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 2: HPT axis & thyroid follicle colloid/thyrocyte architecture."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode in ("follicle_colloid", "thyrotoxicosis_hyper", "hypothyroid_flat"):
        # Ring of follicular thyrocytes surrounding thyroglobulin colloid lumen
        r_out = 38.0 + (k % 3) * 1.2
        cell_h = 12.5 if mode == "thyrotoxicosis_hyper" else (5.8 if mode == "hypothyroid_flat" else 9.5)
        r_in = r_out - cell_h
        n_cells = 10 + (k % 3) * 2
        rot0 = (k * 11.0) % 36.0

        # Outer basement membrane & colloid fill
        els.append(circle(64, 64, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, r_in, fill=acc["tint"] if mode != "thyrotoxicosis_hyper" else WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))

        # Radial cell borders + nuclei batched cleanly
        rad_cmds: List[str] = []
        nuc_pts: List[Tuple[float, float, float]] = []
        for i in range(n_cells):
            a = math.radians(rot0 + 360.0 * i / n_cells)
            rad_cmds.append(f"M {fmt(64 + r_in * math.cos(a))} {fmt(64 + r_in * math.sin(a))} L {fmt(64 + r_out * math.cos(a))} {fmt(64 + r_out * math.sin(a))}")
            am = math.radians(rot0 + 360.0 * (i + 0.5) / n_cells)
            rn = 0.5 * (r_in + r_out)
            nuc_pts.append((64 + rn * math.cos(am), 64 + rn * math.sin(am), 2.1 if mode != "hypothyroid_flat" else 1.45))
        els.append(path(" ".join(rad_cmds), stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(_batch_dots(nuc_pts, fill=p["shade"], stroke=p["stroke"], sw=0.85))

        if mode == "thyrotoxicosis_hyper":
            # Scalloped resorption lacunae at colloid edge + dense T3/T4 export
            lac = [(64 + (r_in - 3.2) * math.cos(math.radians(rot0 + i * 45)), 64 + (r_in - 3.2) * math.sin(math.radians(rot0 + i * 45)), 2.8) for i in range(8)]
            els.append(_batch_dots(lac, fill=WHITE_LUMEN, stroke=acc["shade"], sw=0.9))
            els.extend(_arrow(98, 52, 111, 44, acc["stroke"], sw=1.25))
            els.extend(_arrow(98, 76, 111, 84, acc["stroke"], sw=1.25))
        elif mode == "hypothyroid_flat":
            # Distended static colloid with sparse peripheral capillaries & fibrotic capsule arcs
            els.append(circle(64, 64, r_in - 6.0, fill="none", stroke=acc["base"], sw=1.0, dash="3 3"))
            els.append(circle(64, 64, r_in - 13.0, fill="none", stroke=p["base"], sw=0.9, dash="2 4"))
            els.append(circle(22, 24 + (k % 3) * 3, 3.8, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.0))
            els.append(circle(106, 102 - (k % 3) * 3, 3.8, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.0))
        else:
            # Thyroglobulin molecules inside colloid + parafollicular C-cells outside + basal capillary
            tg_pts = [(64 + (9 + (i % 2) * 7) * math.cos(math.radians(i * 60 + k * 14)), 64 + (9 + (i % 2) * 7) * math.sin(math.radians(i * 60 + k * 14)), 2.2) for i in range(6)]
            els.append(_batch_dots(tg_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
            els.append(circle(64, 64, r_in - 4.5, fill="none", stroke=acc["base"], sw=0.9, dash="3 3"))
            els.append(ellipse(23, 94 - k * 1.5, 6.0, 4.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
            els.append(ellipse(105, 34 + k * 1.5, 6.0, 4.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
    elif mode == "hpt_feedback":
        # Butterfly thyroid gland at bottom + hypothalamus/pituitary cascade above
        els.append(ellipse(64, 24, 18, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(ellipse(64, 51, 11.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
        # Butterfly bilobed thyroid + isthmus
        ty = 87.0 + (k % 3) * 1.2
        els.append(path(
            f"M 56 {fmt(ty - 3)} C 48 {fmt(ty - 16)} 32 {fmt(ty - 11)} 34 {fmt(ty + 4)} "
            f"C 36 {fmt(ty + 17)} 50 {fmt(ty + 17)} 56 {fmt(ty + 5)} "
            f"L 72 {fmt(ty + 5)} C 78 {fmt(ty + 17)} 92 {fmt(ty + 17)} 94 {fmt(ty + 4)} "
            f"C 96 {fmt(ty - 11)} 80 {fmt(ty - 16)} 72 {fmt(ty - 3)} Z",
            fill=acc["tint"], stroke=acc["stroke"], sw=1.45, role="contour",
        ))
        els.append(rect(59, ty - 14, 10, 28, rx=3, fill="none", stroke=p["shade"], sw=1.0, dash="2 2"))
        els.extend(_arrow(64, 33, 64, 42, p["stroke"], sw=1.25))
        els.extend(_arrow(64, 60, 64, ty - 10, p["stroke"], sw=1.25))
        els.extend(_curved_arrow(96, ty, 110, 56, 84, 26, acc["stroke"], sw=1.25, dash="3 2", tbar=True))
        els.extend(_curved_arrow(32, ty, 20, 66, 51, 52, acc["shade"], sw=1.15, dash="2 2", tbar=True))
        iod = [(42 + i * 2.5, ty + 1 + (i % 2) * 3, 1.5) for i in range(3 + (k % 2))]
        els.append(_batch_dots(iod, fill=acc["base"]))
    else:  # thyroid_hormone_synthesis
        # Polarized thyrocyte between basal capillary (left) and apical colloid (right)
        els.append(rect(18, 26, 16, 76, rx=5, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        els.append(rect(38, 28, 44, 72, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(rect(86, 26, 24, 76, rx=6, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.25))
        # Nucleus inside thyrocyte
        els.append(ellipse(58, 64 + (k % 3) * 2.0 - 2.0, 10, 12, fill=p["base"], stroke=p["stroke"], sw=1.2))
        # NIS symporter on basolateral side & Pendrin on apical side
        els.append(rect(34, 42 + k * 2.0, 8, 12, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(rect(78, 44 + k * 2.0, 8, 12, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.1))
        # Iodide uptake arrow & T3/T4 release arrow
        els.extend(_arrow(26, 48 + k * 2.0, 46, 48 + k * 2.0, acc["stroke"], sw=1.2))
        els.extend(_arrow(74, 50 + k * 2.0, 96, 50 + k * 2.0, p["stroke"], sw=1.2))
        els.extend(_arrow(94, 82, 28, 82, acc["stroke"], sw=1.2, dash="3 2"))
        # Colloid iodination granules
        gran = [(96 + (i % 2) * 6, 36 + i * 9, 1.8) for i in range(4 + (k % 2))]
        els.append(_batch_dots(gran, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    return els


def render_hpg_gonadal_steroid(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 3: HPG axis, GnRH pulsatility, two-cell steroidogenesis & nuclear receptor."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "gnrh_pulse":
        # Arcuate kisspeptin -> GnRH neuron -> LH/FSH dual pituitary -> pulsatile waveform
        els.append(circle(32, 34, 11.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(circle(32, 34, 4.5, fill=p["base"], stroke="none"))
        els.append(ellipse(32, 74, 13.5, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.extend(_arrow(32, 47, 32, 62, p["stroke"], sw=1.25))
        # Pulsatile GnRH / LH oscilloscope trace on right
        els.append(line(52, 96, 110, 96, stroke=p["shade"], sw=1.1))
        els.append(line(52, 24, 52, 96, stroke=p["shade"], sw=1.1))
        n_peaks = 3 + (k % 3)
        pts = [(54.0, 88.0)]
        step = 52.0 / n_peaks
        for i in range(n_peaks):
            x0 = 54.0 + i * step
            h_pk = 34.0 + ((i + k) % 3) * 10.0
            pts.extend([(x0 + step * 0.25, 88.0), (x0 + step * 0.45, 88.0 - h_pk), (x0 + step * 0.72, 88.0)])
        els.append(polyline(pts, stroke=acc["stroke"], sw=1.4, role="contour"))
        # Lower FSH slower wave
        els.append(path(_wavy_path(54, 78, 108, 78, 6.0, 1.5 + 0.25 * k, k * 0.5), stroke=p["stroke"], sw=1.15, dash="3 2"))
        els.extend(_arrow(46, 74, 53, 74, acc["stroke"], sw=1.15))
    elif mode == "ovarian_two_cell":
        # Two-cell two-gonadotropin: theca cell (left) -> androstenedione -> granulosa aromatase (right) -> estradiol
        els.append(path(_organic_blob(38, 66, 20, 26, 12, 0.08, k * 0.6), fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(path(_organic_blob(90, 66, 20, 26, 12, 0.08, k * 0.6 + 1.0), fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(36, 70, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(92, 70, 7.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        # LH receptor & FSH receptor on top rims
        els.append(rect(33, 35, 10, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.05))
        els.append(rect(85, 35, 10, 8, rx=2.5, fill=acc["shade"], stroke=acc["stroke"], sw=1.05))
        els.extend(_arrow(38, 20, 38, 33, p["stroke"], sw=1.2))
        els.extend(_arrow(90, 20, 90, 33, acc["stroke"], sw=1.2))
        # Steroid shuttle across basement membrane
        els.append(line(64, 34, 64, 100, stroke=p["shade"], sw=1.1, dash="3 3"))
        els.extend(_arrow(52, 62 + (k % 3) * 3, 76, 62 + (k % 3) * 3, p["stroke"], sw=1.35))
        # Estradiol ring cluster exported right
        els.append(polygon(regular_polygon_pts(90, 103, 5.2, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(polygon(regular_polygon_pts(38, 103, 5.2, 6, rot_deg=k * 15), fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif mode == "testicular_leydig":
        # Seminiferous tubule cross-section + interstitial Leydig cluster
        els.append(circle(52, 64, 33, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45))
        els.append(circle(52, 64, 15, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1))
        # Sertoli radial columns
        s_cmds = []
        for i in range(6 + (k % 2)):
            a = math.radians(i * (360.0 / (6 + (k % 2))) + k * 9)
            s_cmds.append(f"M {fmt(52 + 15.5 * math.cos(a))} {fmt(64 + 15.5 * math.sin(a))} L {fmt(52 + 32.5 * math.cos(a))} {fmt(64 + 32.5 * math.sin(a))}")
        els.append(path(" ".join(s_cmds), stroke=p["shade"], sw=1.0))
        # Leydig cluster outside tubule
        for dy in (-14, 0, 14):
            els.append(circle(98, 64 + dy, 8.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
            els.append(circle(98, 64 + dy, 3.0, fill=acc["base"], stroke="none"))
        els.extend(_arrow(89, 64, 78, 64, acc["stroke"], sw=1.25))
        # Lumen spermatid dots
        sp = [(52 + 7 * math.cos(math.radians(i * 72 + k * 18)), 64 + 7 * math.sin(math.radians(i * 72 + k * 18)), 1.7) for i in range(5)]
        els.append(_batch_dots(sp, fill=p["base"]))
    elif mode == "nuclear_steroid_rec":
        # Lipophilic steroid crossing bilayer -> nuclear hormone receptor homodimer on HRE DNA
        els.extend(lipid_bilayer(18, 110, 34, 7.5, p, curve=(k - 2) * 1.4, head_r=1.8, max_heads_per_leaflet=14))
        # Nuclear envelope arc
        els.append(path("M 22 68 Q 64 56 106 68", stroke=p["stroke"], sw=1.4, dash="6 3"))
        # Steroid hexagon diffusing in
        els.append(polygon(regular_polygon_pts(64, 21, 5.0, 6, rot_deg=k * 12), fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.extend(_arrow(64, 27, 64, 52, acc["stroke"], sw=1.25))
        # Receptor homodimer bound to DNA helix
        els.append(ellipse(54, 80, 10, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(ellipse(74, 80, 10, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(circle(54, 78, 2.8, fill=acc["base"], stroke="none"))
        els.append(circle(74, 78, 2.8, fill=acc["base"], stroke="none"))
        els.extend(bdna_helix(24, 98, 104, 98, 5.0, 2.2 + 0.15 * k, p, phase0_deg=k * 20, sw=1.25))
    else:  # inhibin_feedback
        # Closed three-node endocrine feedback triangle (Hypothalamus - Pituitary - Gonad)
        nodes = [(64, 30), (32, 86), (96, 86)]
        for i, (nx, ny) in enumerate(nodes):
            c_pal = acc if i == 2 else p
            els.append(circle(nx, ny, 12.5 + (k % 2) * 0.8, fill=c_pal["tint"], stroke=c_pal["stroke"], sw=1.4))
            els.append(circle(nx, ny, 5.0, fill=c_pal["base"], stroke="none"))
        els.extend(_curved_arrow(52, 34, 34, 52, 32, 72, p["stroke"], sw=1.25))
        els.extend(_arrow(46, 86, 81, 86, p["stroke"], sw=1.3))
        els.extend(_curved_arrow(95, 72, 92, 50, 77, 33, acc["stroke"], sw=1.25, dash="3 2", tbar=True))
        # Center hormone feedback ring
        els.append(circle(64, 66, 9.0 + k * 0.6, fill="none", stroke=acc["shade"], sw=1.0, dash="2 2"))
    return els


def render_posterior_pituitary_pineal(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 4: ADH/AQP2 water reabsorption, oxytocin, pineal melatonin, PTH-calcium, RAAS."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "adh_aqp2_insert":
        # Collecting duct apical bilayer with V2R-cAMP triggered AQP2 water channel vesicle exocytosis
        els.extend(lipid_bilayer(18, 110, 44, 7.5, p, curve=0.0, head_r=1.8, gap_ranges=[(56, 72)], max_heads_per_leaflet=14))
        # Inserted AQP2 homotetramer pore in gap
        els.append(rect(58, 34, 12, 20, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.3))
        els.append(line(64, 34, 64, 54, stroke=WHITE_LUMEN, sw=1.5))
        # Water molecules rushing down through AQP2
        els.extend(_arrow(64, 19, 64, 32, acc["stroke"], sw=1.3))
        w_pts = [(57 + i * 3.5, 22 + (i % 2) * 3, 1.6) for i in range(4 + (k % 2))]
        els.append(_batch_dots(w_pts, fill=acc["tint"], stroke=acc["stroke"], sw=0.85))
        # Subapical AQP2 storage vesicles docking upward
        for vx, vy in [(36, 78 + k * 1.5), (64, 86 - k * 1.5), (92, 78 + k * 1.5)]:
            els.append(circle(vx, vy, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.25))
            els.append(rect(vx - 3.5, vy - 10.5, 7, 4, rx=1.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_arrow(64, 74, 64, 57, p["stroke"], sw=1.25, dash="2 2"))
    elif mode == "oxytocin_neurosecretion":
        # Magnocellular neuron soma -> long beaded axon -> neurohypophysis capillary release
        els.append(path(_organic_blob(32, 34, 14, 12, 10, 0.14, k * 0.8, 4), fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(32, 34, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(path(f"M 42 42 C 56 54 62 64 76 {fmt(74 + (k % 3) * 2)}", stroke=p["stroke"], sw=1.5, role="contour"))
        # Herring bodies along axon
        hb = [(52, 51, 3.0), (63, 62, 3.3), (75, 74 + (k % 3) * 2, 4.8)]
        els.append(_batch_dots(hb, fill=acc["base"], stroke=acc["stroke"], sw=0.95))
        # Fenestrated capillary loop at bottom-right
        els.append(path("M 66 96 Q 88 86 108 98", stroke=acc["stroke"], sw=1.4))
        els.append(path("M 66 104 Q 88 94 108 106", stroke=acc["stroke"], sw=1.4))
        rel = [(82 + i * 5.2, 84 + (i % 2) * 3, 1.7) for i in range(4 + (k % 2))]
        els.append(_batch_dots(rel, fill=acc["base"]))
        els.extend(_arrow(78, 79, 86, 89, acc["stroke"], sw=1.15))
    elif mode == "pineal_melatonin":
        # Dark/light retina -> SCN -> pineal gland crescent moon + melatonin surge
        els.append(path("M 32 24 A 11 11 0 1 0 32 46 A 8.5 8.5 0 1 1 32 24 Z", fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        # Pineal pinecone-shaped gland
        els.append(ellipse(76, 46, 15, 11, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        pine_cells = [(70 + (i % 3) * 6, 42 + (i // 3) * 7, 2.2) for i in range(6)]
        els.append(_batch_dots(pine_cells, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.extend(_curved_arrow(43, 35, 55, 28, 61, 41, p["stroke"], sw=1.2, dash="3 2"))
        # Nocturnal melatonin curve below with baseline grid & peak marker
        els.append(line(20, 102, 108, 102, stroke=p["shade"], sw=1.1))
        els.append(line(20, 66, 20, 102, stroke=p["shade"], sw=1.0))
        peak_x = 64.0 + (k - 2) * 4.5
        els.append(path(f"M 22 98 C 40 98 {fmt(peak_x - 14)} 68 {fmt(peak_x)} 68 C {fmt(peak_x + 14)} 68 88 98 106 98", fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(peak_x, 68, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.95))
    elif mode == "pth_calcium_bone":
        # Parathyroid (top) regulating Bone osteoclast Ca2+ release (left) & Kidney reabsorption (right)
        els.append(ellipse(64, 26, 16, 8, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(_batch_dots([(55, 26, 2.2), (64, 24, 2.2), (73, 26, 2.2), (64, 29, 2.0)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Bone shaft (left)
        els.append(path("M 26 62 C 20 58 20 70 26 70 L 26 94 C 20 94 20 106 26 102 L 38 102 C 44 106 44 94 38 94 L 38 70 C 44 70 44 58 38 62 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
        # Kidney bean (right)
        els.append(path("M 92 60 C 108 60 110 104 92 104 C 82 104 82 90 86 82 C 82 74 82 60 92 60 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.extend(_arrow(54, 35, 36, 56, p["stroke"], sw=1.25))
        els.extend(_arrow(74, 35, 90, 56, p["stroke"], sw=1.25))
        # Central Ca2+ serum pool circle
        els.append(circle(64, 82, 10.5 + k * 0.7, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.extend(_arrow(42, 82, 51, 82, acc["stroke"], sw=1.2))
        els.extend(_arrow(82, 82, 76, 82, acc["stroke"], sw=1.2))
    else:  # raas_aldosterone
        # Renin -> Ang I -> ACE/Ang II -> Adrenal aldosterone circular vascular cascade
        pts = [(64, 26), (100, 62), (64, 98), (28, 62)]
        for i, (nx, ny) in enumerate(pts):
            cp = acc if i in (1, 3) else p
            els.append(rect(nx - 12, ny - 8.5, 24, 17, rx=5, fill=cp["tint"], stroke=cp["stroke"], sw=1.3))
            els.append(circle(nx, ny, 3.0 + (i == k % 4) * 1.1 + (k // 4) * 0.6, fill=cp["base"], stroke="none"))
        els.extend(_curved_arrow(78, 28, 96, 34, 99, 51, p["stroke"], sw=1.25))
        els.extend(_curved_arrow(99, 73, 96, 90, 78, 96, acc["stroke"], sw=1.25))
        els.extend(_curved_arrow(50, 96, 32, 90, 29, 73, p["stroke"], sw=1.25))
        els.extend(_curved_arrow(29, 51, 32, 34, 50, 28, acc["stroke"], sw=1.25, dash="3 2", tbar=True))
    return els


def render_adrenal_medulla_chromaffin(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 5: Adrenal cortex-medulla zonation, chromaffin vesicle release & beta-AR cAMP."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "adrenal_zonation":
        # Wedge histological cross-section of adrenal layers: Capsule, ZG, ZF, ZR, Medulla
        y_bands = [20, 32, 48, 68, 86, 106]
        fills = [p["shade"], p["tint"], TISSUE_HEXES[0], acc["tint"], acc["base"]]
        for i in range(5):
            w_top = 52 + i * 7 + k * 1.2
            x0 = 64 - w_top * 0.5
            els.append(rect(x0, y_bands[i], w_top, y_bands[i + 1] - y_bands[i] - 1.5, rx=3.5, fill=fills[i], stroke=p["stroke"], sw=1.25))
        # Characteristic cellular textures: ZG clusters, ZF parallel cords, medulla chromaffin dots
        els.append(_batch_dots([(52 + i * 8, 39, 2.2) for i in range(4)], fill=p["base"]))
        for i in range(5):
            lx = 42 + i * 11
            els.append(line(lx, 50, lx, 65, stroke=p["shade"], sw=1.0))
        els.append(_batch_dots([(44 + i * 8, 96, 2.4) for i in range(5 + (k % 2))], fill=WHITE_LUMEN, stroke=acc["stroke"], sw=0.85))
    elif mode in ("chromaffin_exocytosis", "pheochromocytoma_surge"):
        # Chromaffin cell membrane + dense-core catecholamine granules fusing to release Epi/NE
        els.extend(lipid_bilayer(18, 110, 62, 7.2, p, curve=3.0 + (k % 3) * 1.5, head_r=1.8, gap_ranges=[(56, 72)], max_heads_per_leaflet=14))
        # Preganglionic sympathetic terminal arriving from bottom
        els.append(path("M 64 108 L 64 90 Q 64 82 54 78", stroke=p["stroke"], sw=1.35))
        els.append(circle(51, 77, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Fusing omega-pore granule at gap
        els.append(circle(64, 64, 7.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        els.append(circle(64, 64, 3.2, fill=acc["base"], stroke="none"))
        # Reserve dense-core granules inside cytoplasm (below bilayer)
        n_res = 6 if mode == "pheochromocytoma_surge" else 4
        for i in range(n_res):
            gx = 28 + (i % 3) * 18 + (i // 3) * 12
            gy = 82 + (i // 3) * 14 + (k % 2) * 1.5
            els.append(circle(gx, gy, 5.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.1))
            els.append(circle(gx, gy, 2.4, fill=acc["base"], stroke="none"))
        # Released catecholamine spray above membrane
        n_rel = 8 if mode == "pheochromocytoma_surge" else 5
        rel_pts = [(36 + i * (56.0 / max(1, n_rel - 1)), 28 + ((i + k) % 3) * 7.5, 2.1) for i in range(n_rel)]
        els.append(_batch_dots(rel_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        els.extend(_arrow(64, 52, 64, 36, acc["stroke"], sw=1.3))
    else:  # beta_adrenergic_camp or sympathetic_lipolysis
        # Beta-AR 7-TM -> Gs -> Adenylyl cyclase -> cAMP -> PKA -> HSL phosphorylation
        els.extend(lipid_bilayer(18, 110, 44, 7.2, p, curve=(k - 2) * 1.0, head_r=1.8, gap_ranges=[(34, 58)], max_heads_per_leaflet=14))
        els.extend(_gpcr_helices(46, 44, 7.2, p, n_tm=5, spread=4.0))
        # Epinephrine ligand docked at top
        els.append(polygon(regular_polygon_pts(46, 25, 5.0, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        # Adenylyl cyclase on right of membrane
        els.append(rect(80, 34, 14, 22, rx=4, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        # G-alpha-s coupling arrow
        els.append(ellipse(66, 62, 8.5, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.extend(_arrow(50, 58, 57, 62, p["stroke"], sw=1.15))
        els.extend(_arrow(74, 62, 84, 58, acc["stroke"], sw=1.15))
        # cAMP -> PKA -> target lipid droplet or glycogen
        els.append(circle(86, 78, 7.0, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(86, 58, 86, 69, acc["stroke"], sw=1.2))
        els.append(rect(30, 76, 28, 18, rx=5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        els.extend(_arrow(78, 82, 60, 84, p["stroke"], sw=1.25))
        if mode == "sympathetic_lipolysis":
            els.append(circle(44, 85, 6.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.1))
            els.extend(_arrow(44, 96, 44, 108, acc["stroke"], sw=1.2))
    return els


def render_adipokine_gut_endocrine(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 6: Arcuate leptin/ghrelin appetite balance, adiponectin, FGF21, GDF15, L-cell."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "arcuate_leptin_ghrelin":
        # Third ventricle V-cleft flanked by POMC/CART (anorexigenic) & NPY/AgRP (orexigenic) neurons
        els.append(path("M 64 20 L 58 64 L 64 106 L 70 64 Z", fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2))
        # POMC neuron (left) & NPY/AgRP neuron (right)
        els.append(circle(36, 44 + k * 1.4, 13, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(36, 44 + k * 1.4, 5.2, fill=p["base"], stroke="none"))
        els.append(circle(92, 44 + (4 - k) * 1.4, 13, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(92, 44 + (4 - k) * 1.4, 5.2, fill=acc["base"], stroke="none"))
        # Mutual inhibition & peripheral leptin/ghrelin input arrows from bottom
        els.extend(_arrow(36, 94, 36, 62, p["stroke"], sw=1.3))
        els.extend(_tbar(36, 94, 82, 58, p["shade"], sw=1.15, dash="3 2"))
        els.extend(_arrow(92, 94, 92, 62, acc["stroke"], sw=1.3))
        # Peripheral adipocyte (left bottom) and stomach (right bottom) badges
        els.append(circle(36, 102, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(ellipse(92, 102, 9.5, 6.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
    elif mode in ("adiponectin_signaling", "fgf21_crosstalk", "gdf15_gfral"):
        # Multi-organ endocrine axis: donor organ (left) -> bloodstream hormone -> receptor organ (right)
        els.append(path(_organic_blob(32, 64, 15, 22, 10, 0.1, k * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(path(_organic_blob(96, 64, 15, 22, 10, 0.1, k * 0.7 + 1.5), fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        # Vascular corridor in middle
        els.append(line(48, 52, 80, 52, stroke=p["shade"], sw=1.15))
        els.append(line(48, 76, 80, 76, stroke=p["shade"], sw=1.15))
        # Multimeric hormone complexes (HMW adiponectin trimer/hexamer, FGF21+beta-Klotho, or GDF15 dimer)
        if mode == "adiponectin_signaling":
            for i in range(3):
                hx = 56 + i * 8
                hy = 64 + ((i + k) % 2) * 4 - 2
                els.append(polygon(regular_polygon_pts(hx, hy, 4.0, 6, rot_deg=k * 12), fill=p["base"], stroke=p["stroke"], sw=0.95))
        elif mode == "fgf21_crosstalk":
            els.append(circle(64, 64, 6.0, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
            els.append(rect(76, 56, 6, 16, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1))
            els.extend(_arrow(48, 64, 56, 64, p["stroke"], sw=1.2))
            els.extend(_arrow(71, 64, 75, 64, acc["stroke"], sw=1.2))
        else:
            # GDF15 homodimer binding GFRAL-RET receptor on brainstem
            els.append(circle(58, 61, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
            els.append(circle(66, 67, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
            els.append(line(61, 63, 63, 65, stroke=acc["stroke"], sw=1.3))
            els.append(path("M 79 54 L 74 64 L 79 74", stroke=p["stroke"], sw=1.4))
        # Intracellular effector nuclei
        els.append(circle(32, 64, 5.5, fill=p["base"], stroke="none"))
        els.append(circle(96, 64, 5.5, fill=acc["base"], stroke="none"))
        els.extend(_curved_arrow(36, 40, 64, 24 - (k % 3), 92, 40, p["shade"], sw=1.15, dash="3 2"))
    else:  # enteroendocrine_l_cell
        # Polarized pyramidal gut L-cell amidst enterocytes sensing luminal nutrients -> basolateral GLP-1/PYY granules
        # Neighboring enterocytes
        els.append(rect(20, 32, 24, 54, rx=3, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.2))
        els.append(rect(84, 32, 24, 54, rx=3, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.2))
        # Central flask-shaped L-cell
        els.append(path("M 56 30 L 72 30 L 82 86 L 46 86 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 54, 7.5, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Apical microvilli & luminal nutrient ligands
        mv = " ".join(f"M {fmt(57 + i * 3.5)} 30 L {fmt(57 + i * 3.5)} 24" for i in range(5))
        els.append(path(mv, stroke=p["stroke"], sw=1.0))
        nut = [(51 + i * 5.0 + k * 0.9, 19 + ((i + k) % 3) * 2.0, 1.8) for i in range(5)]
        els.append(_batch_dots(nut, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Basolateral secretory granules & capillary vessel below
        gran = [(50 + i * 6.0 + k * 0.7, 75 + ((i + k) % 3) * 2.4, 2.2) for i in range(5)]
        els.append(_batch_dots(gran, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        els.append(rect(20, 95, 88, 12, rx=5, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(64, 87, 64, 96, acc["stroke"], sw=1.25))
    return els


# =============================================================================
# PILLAR II: PANCREATIC ISLET, BETA-CELL & INCRETIN SIGNALING (Archetypes 7–12)
# =============================================================================

def render_pancreatic_islet_architecture(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 7: Pancreatic Islet of Langerhans (alpha/beta/delta cell microanatomy)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_delta = PALETTES["dusty_plum"] if cfg["palette"] != "dusty_plum" else PALETTES["sage_teal"]
    els: List[str] = []

    # Outer islet capsule + peri-islet basement lamina + vascular feeding arterioles
    r_iso = 39.5 + (k % 3) * 1.1
    els.append(circle(64, 64, r_iso, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, 64, r_iso - 3.2, fill="none", stroke=TISSUE_HEXES[1], sw=0.95, dash="4 3"))
    els.append(line(17, 64, 64 - r_iso, 64, stroke=acc["stroke"], sw=1.3))
    els.append(line(64 + r_iso, 64, 111, 64, stroke=p["stroke"], sw=1.3))

    # Tortuous intra-islet fenestrated capillary loop
    els.append(path(f"M {fmt(64 - r_iso + 4)} 64 C 48 {fmt(46 + k * 2)} 78 {fmt(82 - k * 2)} {fmt(64 + r_iso - 4)} 64", stroke=acc["stroke"], sw=1.4, dash="4 2"))

    rot0 = k * 14.0
    if mode == "rodent_mantle_islet":
        # Central dense beta-cell core + peripheral alpha/delta mantle
        beta_pts = [(64, 64, 6.2)] + [
            (64 + 14.5 * math.cos(math.radians(rot0 + i * 60)), 64 + 14.5 * math.sin(math.radians(rot0 + i * 60)), 5.8)
            for i in range(6)
        ]
        els.append(_batch_dots(beta_pts, fill=p["base"], stroke=p["stroke"], sw=1.05))
        alpha_pts = [
            (64 + 30.0 * math.cos(math.radians(rot0 + i * 45)), 64 + 30.0 * math.sin(math.radians(rot0 + i * 45)), 4.6)
            for i in range(8)
        ]
        els.append(_batch_dots(alpha_pts, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        delta_pts = [
            (64 + 29.0 * math.cos(math.radians(rot0 + 22.5 + i * 120)), 64 + 29.0 * math.sin(math.radians(rot0 + 22.5 + i * 120)), 3.6)
            for i in range(3)
        ]
        els.append(_batch_dots(delta_pts, fill=p_delta["base"], stroke=p_delta["stroke"], sw=0.95))
    elif mode == "human_mosaic_islet":
        # Intermingled human islet mosaic of beta, alpha, and delta cells along capillaries
        beta_pts, alpha_pts, delta_pts = [], [], []
        rings = [(12.0, 5), (26.5, 10)]
        idx_c = 0
        for rr, nn in rings:
            for i in range(nn):
                a = math.radians(rot0 + i * (360.0 / nn) + rr * 2.0)
                pt = (64 + rr * math.cos(a), 64 + rr * math.sin(a), 5.2 if idx_c % 3 == 0 else 4.5)
                if (idx_c + k) % 5 in (0, 1, 2):
                    beta_pts.append(pt)
                elif (idx_c + k) % 5 == 3:
                    alpha_pts.append(pt)
                else:
                    delta_pts.append(pt)
                idx_c += 1
        els.append(_batch_dots(beta_pts, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(_batch_dots(alpha_pts, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(_batch_dots(delta_pts, fill=p_delta["base"], stroke=p_delta["stroke"], sw=0.95))
    elif mode == "paracrine_delta_loop":
        # Enlarged beta, alpha, and filopodial delta cell paracrine crosstalk triad
        els.append(circle(44, 52, 13, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(circle(84, 52, 12, fill=acc["base"], stroke=acc["stroke"], sw=1.35))
        # Somatostatin delta cell with long dendritic filopodia
        els.append(circle(64, 84, 10, fill=p_delta["base"], stroke=p_delta["stroke"], sw=1.35))
        els.append(path("M 58 76 L 48 64 M 70 76 L 80 64", stroke=p_delta["stroke"], sw=1.3))
        els.extend(_tbar(56, 75, 49, 65, p_delta["stroke"], sw=1.2))
        els.extend(_tbar(72, 75, 79, 65, p_delta["stroke"], sw=1.2))
        els.extend(_curved_arrow(56, 45, 64, 38 - (k % 3), 72, 45, p["stroke"], sw=1.15, dash="2 2", tbar=True))
    elif mode == "t1d_insulitis_infiltrate":
        # Autoimmune CD8+ T-cell insulitis invading islet and depleting beta cells
        beta_pts = [(58 + (i % 2) * 11, 56 + (i // 2) * 12, 4.8) for i in range(4)]
        els.append(_batch_dots(beta_pts, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        # Infiltrating immune lymphocytes clustering from one pole
        imm_pts = [
            (28 + (i % 3) * 11, 30 + (i // 3) * 10 + (k % 3), 4.0) for i in range(6 + (k % 2))
        ]
        els.append(_batch_dots(imm_pts, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
        els.extend(_arrow(32, 34, 52, 52, acc["stroke"], sw=1.3))
        els.append(line(54, 52, 62, 60, stroke=acc["stroke"], sw=1.2))
        els.append(line(62, 52, 54, 60, stroke=acc["stroke"], sw=1.2))
    else:  # t2d_islet_amyloid
        # IAPP / amylin extracellular amyloid plaque deposits crowding stressed beta cells
        els.append(path(_organic_blob(68, 66, 17 + k * 0.8, 13, 10, 0.16, k * 0.7, 4), fill=p_delta["tint"], stroke=p_delta["stroke"], sw=1.35))
        # Cross-hatched fibril texture inside amyloid deposit
        for i in range(4):
            els.append(line(56 + i * 7, 58, 62 + i * 7, 74, stroke=p_delta["shade"], sw=0.95))
        rem = [
            (64 + 28 * math.cos(math.radians(rot0 + i * 51.4)), 64 + 28 * math.sin(math.radians(rot0 + i * 51.4)), 4.6)
            for i in range(7)
        ]
        els.append(_batch_dots(rem, fill=p["base"], stroke=p["stroke"], sw=1.0))
    return els


def render_beta_cell_glut2_exocytosis(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 8: Beta-cell GLUT2 -> ATP -> K_ATP closure -> CaV Ca2+ -> insulin granule exocytosis."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Plasma membrane horizontal bilayer across upper-middle with 3 channel gaps
    y_mem = 44.0
    els.extend(lipid_bilayer(18, 110, y_mem, 6.8, p, curve=0.0, head_r=1.7, gap_ranges=[(28, 40), (58, 70), (88, 100)], max_heads_per_leaflet=14))

    # 1. GLUT2 glucose transporter (left)
    els.append(rect(29, y_mem - 9, 10, 18, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25))
    # Glucose hexagon entering from top
    els.append(polygon(regular_polygon_pts(34, 23 + (k % 2) * 1.5, 4.6, 6, rot_deg=k * 10), fill=acc["base"], stroke=acc["stroke"], sw=1.05))
    els.extend(_arrow(34, 29, 34, 57, acc["stroke"], sw=1.2))

    # 2. K_ATP channel (center) — closed (bar) in high glucose / sulfonylurea, open (arrow out) in low glucose
    els.append(rect(59, y_mem - 9, 10, 18, rx=3, fill=p["tint"] if mode == "low_glucose_katp_open" else p["shade"], stroke=p["stroke"], sw=1.25))
    if mode == "low_glucose_katp_open":
        els.extend(_arrow(64, 56, 64, 24, p["stroke"], sw=1.25))
    else:
        els.append(line(58, y_mem - 4, 70, y_mem + 4, stroke=acc["stroke"], sw=1.45))
        els.append(line(70, y_mem - 4, 58, y_mem + 4, stroke=acc["stroke"], sw=1.45))

    # 3. Voltage-gated Ca2+ channel CaV (right)
    els.append(rect(89, y_mem - 9, 10, 18, rx=3, fill=acc["base"] if mode != "low_glucose_katp_open" else p["tint"], stroke=acc["stroke"], sw=1.25))
    if mode != "low_glucose_katp_open":
        els.extend(_arrow(94, 23, 94, 60, acc["stroke"], sw=1.3))
        els.append(_batch_dots([(90, 22, 1.5), (98, 25, 1.5)], fill=acc["base"]))

    # Intracellular mitochondrion (ATP generator) at bottom-left
    els.extend(_mito_bean(38, 80, 16, 9.5, p, n_cristae=3 + (k % 2)))
    els.extend(_arrow(52, 74, 61, 58, p["stroke"], sw=1.2, dash="2 2" if mode == "glucotoxicity_exhaustion" else None))

    # Insulin secretory granules (dense zinc-insulin crystalline cores) at bottom-right
    if mode == "sulfonylurea_closure":
        # Sulfonylurea drug diamond docked on SUR1 subunit of K_ATP
        els.append(polygon([(64, 21), (70, 26), (64, 31), (58, 26)], fill=acc["base"], stroke=acc["stroke"], sw=1.15))
    n_gran = 2 if mode == "glucotoxicity_exhaustion" else (5 if mode == "first_second_phase" else 4)
    for i in range(n_gran):
        gx = 72 + (i % 3) * 14
        gy = 78 + (i // 3) * 15 + ((i + k) % 2) * 2
        els.append(circle(gx, gy, 5.6, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
        els.append(circle(gx, gy, 2.5, fill=acc["base"], stroke="none"))

    # Exocytosis trajectory arrow
    if mode != "low_glucose_katp_open":
        els.extend(_curved_arrow(86, 72, 104, 66, 106, 30, acc["stroke"], sw=1.2, dash="3 2"))
    return els


def render_incretin_glp1_gip_receptors(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 9: GLP-1R / GIPR / GCGR Class B GPCR ECD clasp & cAMP/arrestin signaling."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    y_mem = 60.0
    els.extend(lipid_bilayer(18, 110, y_mem, 7.0, p, curve=(k - 2) * 0.9, head_r=1.75, gap_ranges=[(46, 82)], max_heads_per_leaflet=14))
    # 7-TM helical core
    els.extend(_gpcr_helices(64, y_mem, 7.0, p, n_tm=7, spread=4.4))

    # Class B GPCR hallmark: large N-terminal Extracellular Domain (ECD) alpha-beta-beta-alpha clasp
    els.append(ellipse(55, 34, 11, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    els.append(path("M 55 43 Q 56 49 52 52", stroke=p["stroke"], sw=1.3))

    # Alpha-helical incretin peptide ligand inserted into orthosteric TM pocket & clasped by ECD
    if mode == "dpp4_cleavage_inact":
        # Cleaved N-terminal dipeptide clipped off by DPP-4 scissor lines
        els.append(rect(63, 21, 5.5, 11, rx=2.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, dash="2 2"))
        els.append(rect(63, 37, 5.5, 17, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(line(58, 34, 73, 34, stroke=acc["stroke"], sw=1.3, dash="2 2"))
        els.append(circle(86, 32, 7.5, fill=TISSUE_HEXES[0], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(78, 33, 71, 34, acc["stroke"], sw=1.15))
    else:
        els.append(rect(63, 22 + (k % 2), 6.0, 29, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        if mode in ("dual_gip_glp1", "triple_gcgr_agonist"):
            # Twin/triple receptor engagement badges flanking the ECD
            els.append(circle(84, 30, 5.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
            els.extend(_arrow(71, 31, 77, 30, acc["stroke"], sw=1.15))
        if mode == "triple_gcgr_agonist":
            els.append(circle(36, 30, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
            els.extend(_arrow(48, 31, 43, 30, p["stroke"], sw=1.15))

    # Intracellular effector coupling below bilayer
    if mode == "biased_arrestin_recycle":
        # Beta-arrestin-2 crescent recruited vs G-protein, endosomal recycling arc
        els.append(path("M 48 80 Q 64 95 80 80 Q 64 86 48 80 Z", fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.extend(_curved_arrow(82, 86, 100, 96, 94, 74, acc["stroke"], sw=1.2, dash="3 2"))
        els.append(circle(40, 94, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, dash="2 2"))
    else:
        # Heterotrimeric Gs (alpha, beta, gamma) -> cAMP -> PKA/Epac2
        els.append(ellipse(54, 83, 10, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(circle(72, 84, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        els.append(circle(81, 88, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.extend(_arrow(56, 91, 46, 102, acc["stroke"], sw=1.25))
        els.extend(_arrow(68, 91, 82, 102, p["stroke"], sw=1.25))
        els.append(circle(42, 104, 4.5 + (k % 2) * 0.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(circle(86, 104, 4.5 + (k % 2) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.0))
    return els


def render_incretin_multiorgan_axis(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 10: Multi-organ incretin network (gut, brain, stomach, pancreas, liver, heart/kidney)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Central systemic incretin hub circle
    els.append(circle(64, 64, 13.5, fill=acc["base"], stroke=acc["stroke"], sw=1.45))
    els.append(circle(64, 64, 6.5, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.0))

    # 5 peripheral organ stations radially arranged around center
    angles = [-90, -18, 54, 126, 198]
    active_idx = {
        "gut_brain_satiety": (0, 2),
        "pancreas_liver_axis": (1, 4),
        "gastric_emptying_brake": (2, 3),
        "cardiorenal_incretin": (3, 4),
        "bariatric_incretin_surge": (0, 1),
    }[mode]
    rot_off = (k - 2) * 4.0

    for i, base_ang in enumerate(angles):
        a = math.radians(base_ang + rot_off)
        ox = _clamp(64 + 36.5 * math.cos(a), 24, 104)
        oy = _clamp(64 + 36.5 * math.sin(a), 24, 104)
        is_act = i in active_idx
        cp = acc if is_act else p
        r_node = 11.5 if is_act else 9.5
        if i == 0:
            # Brain dome
            els.append(ellipse(ox, oy, r_node + 1.5, r_node - 1.5, fill=cp["tint"], stroke=cp["stroke"], sw=1.35))
        elif i == 1:
            # Liver wedge
            els.append(polygon([(ox - r_node, oy + 5), (ox - r_node + 3, oy - 7), (ox + r_node, oy - 3), (ox + r_node - 4, oy + 7)], fill=cp["tint"], stroke=cp["stroke"], sw=1.35))
        elif i == 2:
            # Gut loop rounded rect
            els.append(rect(ox - r_node, oy - 7, 2 * r_node, 14, rx=5, fill=cp["tint"], stroke=cp["stroke"], sw=1.35))
        elif i == 3:
            # Pancreas tapered organ
            els.append(ellipse(ox, oy, r_node + 2.0, 6.5, fill=cp["tint"], stroke=cp["stroke"], sw=1.35))
        else:
            # Heart/kidney twin emblem
            els.append(circle(ox, oy, r_node, fill=cp["tint"], stroke=cp["stroke"], sw=1.35))
        # Radial arrow from hub to organ
        x1 = 64 + 15.0 * math.cos(a)
        y1 = 64 + 15.0 * math.sin(a)
        x2 = 64 + (36.5 - r_node - 2.0) * math.cos(a)
        y2 = 64 + (36.5 - r_node - 2.0) * math.sin(a)
        if mode == "gastric_emptying_brake" and i == 2:
            els.extend(_tbar(x1, y1, x2, y2, acc["stroke"], sw=1.3))
        else:
            els.extend(_arrow(x1, y1, x2, y2, cp["stroke"], sw=1.25 if is_act else 1.0, dash=None if is_act else "2 2"))
    return els


def render_insulin_receptor_pi3k_akt(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 11: Insulin Receptor alpha2-beta2 RTK -> IRS1 -> PI3K -> Akt / insulin resistance."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    y_mem = 44.0
    els.extend(lipid_bilayer(18, 110, y_mem, 6.5, p, curve=0.0, head_r=1.7, gap_ranges=[(52, 76)], max_heads_per_leaflet=14))

    # Insulin receptor alpha2-beta2 heterotetramer (disulfide-linked extracellular alpha wings + beta TM kinase legs)
    els.append(path("M 42 24 C 46 34 54 34 58 34 L 58 60 M 86 24 C 82 34 74 34 70 34 L 70 60", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(line(58, 31, 70, 31, stroke=p["shade"], sw=1.2))
    els.append(line(58, 35, 70, 35, stroke=p["shade"], sw=1.2))
    # Insulin dimer ligand bound in cleft
    els.append(circle(64, 22 + k * 1.1, 5.2, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
    # Tyrosine kinase domains + autophosphorylation pips
    els.append(ellipse(55, 62, 6.2, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.2))
    els.append(ellipse(73, 62, 6.2, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.2))

    # IRS1/2 scaffold & downstream nodes
    els.append(rect(48, 76, 32, 9, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    if mode == "lipotoxic_ir_block":
        # Inhibitory Ser-pIRS1 via DAG/ceramide/PKC-epsilon blocking PI3K
        els.append(circle(28, 63 + k * 1.6, 7.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.extend(_tbar(36, 68 + k * 1.2, 47, 79, acc["stroke"], sw=1.35))
        els.append(line(60, 88, 68, 96, stroke=acc["stroke"], sw=1.4))
        els.append(line(68, 88, 60, 96, stroke=acc["stroke"], sw=1.4))
        els.append(ellipse(64, 104, 14, 6.2, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.1, dash="3 2"))
    elif mode == "foxo1_nuclear_export":
        # Akt phosphorylating FoxO1 and exporting it out of nucleus
        els.extend(_arrow(64, 86, 64, 94, p["stroke"], sw=1.2))
        els.append(ellipse(38, 100, 14, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, dash="4 2"))
        els.append(circle(84 + k * 1.8, 100, 7.2, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(53, 100, 75 + k * 1.6, 100, acc["stroke"], sw=1.3))
    elif mode == "glycogen_synthase_on":
        # Akt -| GSK3beta -| Glycogen Synthase -> branched glycogen polymer
        els.append(circle(38 + k * 1.2, 98, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.extend(_tbar(47 + k * 1.2, 98, 61, 98, acc["stroke"], sw=1.25))
        els.append(circle(69, 98, 6.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
        # Branched glycogen tree on right
        els.append(path("M 86 106 L 94 98 L 104 98 M 94 98 L 94 88 L 103 84 M 94 88 L 85 84", stroke=p["stroke"], sw=1.3))
        els.append(_batch_dots([(104, 98, 2.0), (103, 84, 2.0), (85, 84, 2.0), (86, 106, 2.0)], fill=acc["base"]))
    elif mode == "mapk_mitogenic_branch":
        # Shc -> Grb2/SOS -> Ras -> Raf -> MEK -> ERK mitogenic cascade
        els.extend(_arrow(76, 80, 92, 80, acc["stroke"], sw=1.2))
        nodes = [(94, 80), (94, 94), (74, 102), (46, 102)]
        for i, (nx, ny) in enumerate(nodes):
            els.append(circle(nx, ny, 5.0 + (i == k % 4) * 0.9 + (k // 4) * 0.6, fill=acc["base"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.05))
        els.extend(_arrow(88, 96, 80, 100, acc["stroke"], sw=1.15))
        els.extend(_arrow(68, 102, 53, 102, p["stroke"], sw=1.15))
    else:  # canonical_pi3k_akt
        # PI3K -> PIP3 at membrane -> PDK1/Akt activation
        els.append(circle(34, 98, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(circle(64, 98, 8.5, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.append(circle(94, 98, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.extend(_arrow(56, 85, 41, 93, p["stroke"], sw=1.2))
        els.extend(_arrow(44, 98, 54, 98, acc["stroke"], sw=1.25))
        els.extend(_arrow(74, 98, 84, 98, p["stroke"], sw=1.25))
        # Phosphorylation pips
        pips = [(50, 56 + k * 0.8, 2.0), (78, 56 + k * 0.8, 2.0), (64, 89, 2.0)]
        els.append(_batch_dots(pips, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    return els


def render_glucagon_counterregulation(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 12: Glucagon counter-regulation, hepatic gluconeogenesis, glycogenolysis & Cori cycle."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode in ("hepatic_gluconeogenesis", "glycogenolysis_cascade"):
        # Hepatocyte hexagonal outline containing glycogen/mitochondria and glucose export
        hex_pts = regular_polygon_pts(64, 66, 39.0, 6, rot_deg=30.0)
        els.append(polygon(hex_pts, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45))
        # GCGR receptor on top edge
        els.append(rect(57, 23, 14, 9, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(64, 34, 64, 48, acc["stroke"], sw=1.25))
        if mode == "hepatic_gluconeogenesis":
            # Pyruvate/lactate -> Mito OAA -> PEPCK -> G6Pase -> Glucose export
            els.extend(_mito_bean(46, 74, 13, 8.0, p, n_cristae=3))
            els.append(rect(68, 56, 20, 12, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.15))
            els.extend(_arrow(56, 70, 67, 63, p["stroke"], sw=1.2))
            els.extend(_arrow(88, 62, 108, 52 + (k % 3) * 4, acc["stroke"], sw=1.3))
            els.append(polygon(regular_polygon_pts(105, 38 + k * 2, 4.5, 6), fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        else:
            # Branched glycogen granule undergoing phosphorylase cleavage into G1P -> Glucose
            els.append(circle(52, 72, 12, fill=p["tint"], stroke=p["stroke"], sw=1.25))
            els.append(path("M 44 72 L 60 72 M 52 64 L 52 80 M 46 66 L 58 78", stroke=p["shade"], sw=1.1))
            els.extend(_arrow(65, 72, 86, 72, acc["stroke"], sw=1.3))
            g_pts = [(93 + (i % 2) * 8, 53 + i * 7 + k * 1.4, 2.5) for i in range(4)]
            els.append(_batch_dots(g_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "cori_lactate_cycle":
        # Muscle (left) <-> Bloodstream <-> Liver (right) closed lactate-glucose cycle
        els.append(rect(18, 42, 26, 44, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        for i in range(3):
            els.append(line(24 + i * 6, 48, 24 + i * 6, 80, stroke=p["shade"], sw=1.0))
        # Liver wedge on right
        els.append(polygon([(80, 44), (110, 40), (108, 86), (82, 80)], fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        # Top glucose arrow (Liver -> Muscle) & bottom lactate arrow (Muscle -> Liver)
        els.extend(_curved_arrow(82, 40, 64, 22 - (k % 3), 42, 40, acc["stroke"], sw=1.35))
        els.extend(_curved_arrow(42, 88, 64, 106 + (k % 3), 82, 88, p["stroke"], sw=1.35))
        els.append(polygon(regular_polygon_pts(64, 28, 4.8, 6, rot_deg=k * 12), fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(polygon(regular_polygon_pts(64, 100, 4.6, 3, rot_deg=k * 15), fill=p["base"], stroke=p["stroke"], sw=1.0))
    else:  # alpha_cell_hyperglucagon or hypoglycemia_rescue
        # Alpha cell secreting glucagon granules -> blood glucose rescue curve
        els.append(circle(36, 46, 17, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(36, 46, 6.2, fill=acc["base"], stroke="none"))
        els.extend(_arrow(53, 46, 66, 46, acc["stroke"], sw=1.15))
        g_pts = [(58 + i * 7.5, 34 + ((i + k) % 3) * 5.0 + k * 0.8, 2.3) for i in range(5 + (k % 2))]
        els.append(_batch_dots(g_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Glycemic trajectory below with y-axis & nadir/peak marker
        els.append(line(20, 102, 108, 102, stroke=p["shade"], sw=1.1))
        els.append(line(20, 66, 20, 102, stroke=p["shade"], sw=1.05))
        els.append(line(20, 74, 108, 74, stroke=p["base"], sw=0.95, dash="3 3"))
        if mode == "hypoglycemia_rescue":
            dip = 98.0 - k * 1.4
            els.append(path(f"M 22 78 C 36 80 44 {fmt(dip)} 56 {fmt(dip)} C 70 {fmt(dip)} 80 74 106 72", stroke=p["stroke"], sw=1.5))
            els.append(circle(56, dip, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9))
        else:
            top_y = 65.0 - k * 1.4
            els.append(path(f"M 22 84 C 44 76 74 68 106 {fmt(top_y)}", stroke=acc["stroke"], sw=1.5))
            els.append(circle(104, top_y + 0.5, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
    return els


# =============================================================================
# PILLAR III: ADIPOSE TISSUE, THERMOGENESIS & SKELETAL MUSCLE (Archetypes 13–17)
# =============================================================================

def render_adipocyte_white_beige_brown(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 13: White unilocular vs beige inducible vs brown multilocular adipocyte."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lip = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["terracotta"]
    els: List[str] = []

    if mode in ("white_unilocular", "hypertrophic_obese"):
        r_cell = 42.0 if mode == "hypertrophic_obese" else 36.0
        els.append(circle(64, 64, r_cell, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        # Giant central unilocular TAG droplet occupying ~85% of cell volume + perilipin monolayer dashed rim
        els.append(circle(62, 65, r_cell - 5.5, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.25))
        els.append(circle(62, 65, r_cell - 9.5, fill="none", stroke=p_lip["base"], sw=0.9, dash="4 3"))
        # Flattened crescent nucleus pushed to perimeter rim
        ang = math.radians(-35.0 + k * 24.0)
        nx = 64 + (r_cell - 3.6) * math.cos(ang)
        ny = 64 + (r_cell - 3.6) * math.sin(ang)
        els.append(ellipse(nx, ny, 7.2, 2.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, transform=f"rotate({fmt(-35.0 + k * 24.0 + 90.0)} {fmt(nx)} {fmt(ny)})"))
        # Sparse thin mitochondria & caveolae vesicles at cytoplasmic rim
        for m_off in (90.0, 175.0, 260.0):
            ma = ang + math.radians(m_off)
            els.append(circle(64 + (r_cell - 3.0) * math.cos(ma), 64 + (r_cell - 3.0) * math.sin(ma), 2.1, fill=acc["base"], stroke="none"))
        # Adjacent stromal capillary arc
        els.append(path("M 20 96 Q 32 106 48 108", stroke=acc["stroke"], sw=1.2))
        if mode == "hypertrophic_obese":
            # Mechanical wall stress dashed halo
            els.append(circle(64, 64, r_cell + 3.2, fill="none", stroke=acc["stroke"], sw=1.05, dash="3 3"))
    elif mode == "beige_browning":
        # Polygonal beige/brite adipocyte with medium multilocular droplets + expanding mitochondria
        els.append(path(_organic_blob(64, 64, 38, 36, 10, 0.08, k * 0.7, 3), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(64, 64, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
        rot0 = k * 15.0
        for i in range(5):
            a = math.radians(rot0 + i * 72.0)
            r_d = 7.2 if i % 2 == 0 else 5.6
            els.append(circle(64 + 21.5 * math.cos(a), 64 + 21.5 * math.sin(a), r_d, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.1))
        mito_pts = [(64 + 18.0 * math.cos(math.radians(rot0 + 36 + i * 72)), 64 + 18.0 * math.sin(math.radians(rot0 + 36 + i * 72)), 3.2) for i in range(5)]
        els.append(_batch_dots(mito_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
    elif mode == "brown_multilocular":
        # Dense polygonal brown adipocyte packed with small droplets and rich mitochondria + heat waves
        pts = regular_polygon_pts(64, 64, 39.0, 6, rot_deg=k * 10.0)
        els.append(polygon(pts, fill=acc["tint"], stroke=acc["stroke"], sw=1.45))
        els.append(circle(64, 64, 8.8, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        els.append(circle(64, 64, 3.2, fill=p["tint"], stroke="none"))
        # Ring of small lipid droplets
        drops = [(64 + 19.0 * math.cos(math.radians(i * 45 + k * 12)), 64 + 19.0 * math.sin(math.radians(i * 45 + k * 12)), 4.2) for i in range(8)]
        els.append(_batch_dots(drops, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=0.95))
        # Dense inner & outer mitochondria dots
        mitos = [(64 + 28.0 * math.cos(math.radians(i * 40 + 20 + k * 12)), 64 + 28.0 * math.sin(math.radians(i * 40 + 20 + k * 12)), 2.9) for i in range(9)]
        els.append(_batch_dots(mitos, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Wavy heat dissipation lines at top
        els.append(path(_wavy_path(46, 22, 46, 16, 1.8, 1.5), stroke=acc["stroke"], sw=1.1))
        els.append(path(_wavy_path(64, 21, 64, 15.5, 1.8, 1.5), stroke=acc["stroke"], sw=1.1))
        els.append(path(_wavy_path(82, 22, 82, 16, 1.8, 1.5), stroke=acc["stroke"], sw=1.1))
    else:  # lipolysis_atgl_hsl
        # Lipid droplet coated by PLIN1 with ATGL/HSL enzymes hydrolyzing TAG -> FFA + glycerol export
        els.append(circle(56, 64, 26, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.45))
        # Perilipin rim dashes
        els.append(circle(56, 64, 28.5, fill="none", stroke=p["shade"], sw=1.1, dash="4 3"))
        # ATGL & HSL lipase complexes docked on droplet surface
        els.append(circle(79, 48 + k * 1.2, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(circle(81, 76 - k * 1.2, 6.2, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        # Released wavy FFA chains flying right
        for i in range(3):
            yy = 48 + i * 16
            els.append(path(_wavy_path(88, yy, 110, yy, 2.2, 2.5, k * 0.6 + i), stroke=p_lip["stroke"], sw=1.25))
            els.append(circle(88, yy, 2.1, fill=p_lip["base"], stroke="none"))
    return els


def render_ucp1_thermogenesis_mito(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 14: UCP1 inner mitochondrial membrane proton leak & futile thermogenic cycles."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Inner mitochondrial membrane bilayer across middle
    y_mem = 58.0
    els.extend(lipid_bilayer(18, 110, y_mem, 7.0, p, curve=0.0, head_r=1.75, gap_ranges=[(28, 42), (56, 72), (86, 100)], max_heads_per_leaflet=14))

    # ETC complexes (I/III/IV) pumping H+ up into intermembrane space (left & middle-left)
    els.append(rect(29, y_mem - 10, 12, 20, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
    els.extend(_arrow(35, 76, 35, 34, p["stroke"], sw=1.3))
    # Proton gradient H+ dots in intermembrane space (top)
    h_pts = [(24 + i * 11 + k * 1.1, 22 + ((i + k) % 3) * 3.5, 2.0) for i in range(7)]
    els.append(_batch_dots(h_pts, fill=p["shade"], stroke=p["stroke"], sw=0.8))

    if mode == "ucp1_proton_leak" or mode == "cold_beta3_activation":
        # UCP1 uncoupling carrier (center) short-circuiting H+ down into matrix -> heat burst
        els.append(rect(57, y_mem - 10, 14, 20, rx=4, fill=acc["base"], stroke=acc["stroke"], sw=1.35))
        els.extend(_arrow(64, 36, 64, 80, acc["stroke"], sw=1.45))
        # Wavy heat dissipation plume in matrix (bottom)
        for dx in (-12, 0, 12):
            els.append(path(_wavy_path(64 + dx, 84, 64 + dx, 106, 2.3, 2.0, k * 0.7 + dx * 0.1), stroke=acc["stroke"], sw=1.25))
        # Inactive ATP synthase on right
        els.append(rect(89, y_mem - 8, 8, 16, rx=2.5, fill=p["tint"], stroke=p["shade"], sw=1.1))
        els.append(circle(93, y_mem + 15, 6.0, fill=p["tint"], stroke=p["shade"], sw=1.1, dash="2 2"))
        if mode == "cold_beta3_activation":
            # Wavy FFA activator binding UCP1 from right
            els.append(path(_wavy_path(72, 44, 86, 36, 2.0, 2.0, k * 0.4), stroke=acc["shade"], sw=1.2))
    elif mode == "atp_synthase_coupled":
        # Coupled F0F1 ATP synthase spinning H+ -> ATP synthesis (UCP1 closed)
        els.append(rect(58, y_mem - 9, 12, 18, rx=3, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.1, dash="2 2"))
        els.append(rect(88, y_mem - 9, 10, 18, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.append(circle(93, y_mem + 17, 7.6 + k * 0.35, fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.extend(_arrow(93, 36, 93, 88, acc["stroke"], sw=1.35))
        els.extend(_curved_arrow(78, 92, 93, 106, 106, 92, p["stroke"], sw=1.25))
    elif mode == "creatine_futile_cycle":
        # UCP1-independent futile creatine kinase / TNAP phosphorylation cycle in mitochondrial IMS/matrix
        els.append(rect(57, y_mem - 9, 14, 18, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(rect(88, y_mem - 9, 10, 18, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        # Circular futile creatine <-> phosphocreatine cycle loop in matrix
        els.append(circle(64, 90, 11.5 + k * 0.7, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, dash="4 2"))
        els.extend(_curved_arrow(52, 84, 64, 72, 76, 84, acc["stroke"], sw=1.25))
        els.extend(_curved_arrow(76, 96, 64, 108, 52, 96, p["stroke"], sw=1.25))
    else:  # serca_ca_thermogenesis
        # SERCA2b-RyR2 futile Ca2+ ATPase cycling at ER-mitochondria contact (MAM) generating heat
        els.append(rect(57, y_mem - 9, 14, 18, rx=3.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        els.append(rect(88, y_mem - 9, 10, 18, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25))
        # Rectangular ER-SR Ca2+ cycling reservoir below with bidirectional Ca2+ flux arrows
        els.append(rect(42, 80, 44, 22, rx=7, fill=TISSUE_HEXES[0], stroke=acc["stroke"], sw=1.3))
        els.extend(_arrow(54, 72, 54, 88, acc["stroke"], sw=1.25))
        els.extend(_arrow(74, 88, 74, 72, p["stroke"], sw=1.25))
        els.append(_batch_dots([(49 + i * 7 + k * 0.8, 92, 2.0) for i in range(4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    return els


def render_adipose_crown_macrophage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 15: Adipose crown-like structure (CLS), M1/M2 remodeling & ECM fibrosis."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lip = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["sage_teal"]
    els: List[str] = []

    if mode == "crown_like_structure":
        # Central dying hypertrophic adipocyte encircled by 6-8 foamy M1 macrophages
        els.append(circle(64, 64, 22.0, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.35, dash="4 2"))
        n_mac = 6 + (k % 3)
        rot0 = k * 14.0
        for i in range(n_mac):
            a = math.radians(rot0 + i * (360.0 / n_mac))
            mx, my = 64 + 32.5 * math.cos(a), 64 + 32.5 * math.sin(a)
            els.append(circle(mx, my, 7.6, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
            els.append(circle(mx + 1.5 * math.cos(a), my + 1.5 * math.sin(a), 2.8, fill=acc["base"], stroke="none"))
        # Cytokine efflux pips
        cyt = [(64 + 44.0 * math.cos(math.radians(rot0 + 25 + i * 90)), 64 + 44.0 * math.sin(math.radians(rot0 + 25 + i * 90)), 1.9) for i in range(4)]
        els.append(_batch_dots(cyt, fill=acc["stroke"]))
    elif mode == "lean_m2_homeostasis":
        # Compact uniform adipocytes with interspersed M2 macrophages and smooth capillary
        centers = [(42, 44), (84, 44), (42, 84), (84, 84)]
        for cx, cy in centers:
            els.append(circle(cx, cy, 17.5, fill=p_lip["tint"], stroke=p["stroke"], sw=1.3))
            els.append(circle(cx + 12, cy - 10, 2.4, fill=p["shade"], stroke="none"))
        # Central M2 anti-inflammatory macrophage + vessel
        els.append(path(_organic_blob(64, 64, 11, 9.5, 10, 0.14, k * 0.7, 3), fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(path("M 18 64 Q 44 58 64 64 Q 84 70 110 64", stroke=acc["stroke"], sw=1.3))
    elif mode == "adipose_fibrosis_ecm":
        # Adipocytes trapped inside thick pericellular collagen VI/I fiber mesh
        for cx, cy, r in [(44, 46, 16), (84, 52, 15), (54, 84, 17)]:
            els.append(circle(cx, cy, r, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.25))
        # Thick wavy pericellular collagen bundles
        for i in range(4):
            els.append(path(_wavy_path(20, 26 + i * 24, 108, 30 + i * 22, 4.0, 2.5, k * 0.5 + i), stroke=acc["stroke"], sw=1.45))
        els.append(ellipse(92, 88, 12, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
    elif mode == "lipid_spillover_ffa":
        # Rupturing obese adipocyte spilling free fatty acids into systemic vessel
        els.append(path("M 64 26 A 30 30 0 1 0 92 64", fill=p_lip["tint"], stroke=p["stroke"], sw=1.45))
        els.append(path("M 64 26 Q 74 44 92 64", stroke=acc["stroke"], sw=1.2, dash="3 2"))
        for i in range(4):
            els.append(path(_wavy_path(72, 34 + i * 10, 106, 22 + i * 13 + k * 1.2, 2.2, 2.2, i + k * 0.5), stroke=acc["stroke"], sw=1.25))
        els.append(rect(22, 92, 84, 13, rx=5, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        els.append(_batch_dots([(38 + i * 16, 98.5, 2.1) for i in range(4)], fill=acc["base"]))
    else:  # beige_vascular_niche
        # Dense capillary plexus wrapping thermogenic beige cluster
        els.append(path("M 20 38 C 44 22 84 22 108 38 M 20 90 C 44 106 84 106 108 90", stroke=acc["stroke"], sw=1.45))
        els.append(path("M 36 30 L 36 98 M 92 30 L 92 98", stroke=acc["shade"], sw=1.15, dash="3 2"))
        for idx_c, (cx, cy) in enumerate([(64, 48), (50, 74), (78, 74)]):
            els.append(circle(cx, cy, 12.8 + (k * 0.35 if idx_c == 0 else 0.0), fill=p["tint"], stroke=p["stroke"], sw=1.35))
            els.append(_batch_dots([(cx - 4 + k * 0.4, cy - 3, 2.6), (cx + 4, cy + 3, 2.6), (cx + 3, cy - 4, 2.0)], fill=p_lip["base"]))
    return els


def render_muscle_glut4_translocation(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 16: Skeletal muscle sarcolemma GLUT4 vesicle translocation (Insulin & Exercise AMPK)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    y_mem = 42.0
    els.extend(lipid_bilayer(18, 110, y_mem, 6.8, p, curve=0.0, head_r=1.75, gap_ranges=[(54, 74)] if mode != "basal_gsv_retention" else (), max_heads_per_leaflet=14))

    # Underlying sarcomere Z-disc myofibril stripes at bottom
    els.append(rect(20, 92, 88, 16, rx=4, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.2))
    for i in range(5):
        els.append(line(32 + i * 16, 93, 32 + i * 16, 107, stroke=p["stroke"], sw=1.15))

    if mode in ("insulin_glut4_fusion", "exercise_ampk_glut4"):
        # Fused GLUT4 channel in sarcolemma transporting glucose in
        els.append(rect(57, y_mem - 10, 14, 20, rx=3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3))
        els.append(line(64, y_mem - 9, 64, y_mem + 9, stroke=WHITE_LUMEN, sw=1.4))
        els.extend(_arrow(64, 18, 64, 31, acc["stroke"], sw=1.3))
        els.append(polygon(regular_polygon_pts(50 + k * 1.4, 22 + (k % 2) * 1.5, 4.2, 6, rot_deg=k * 12), fill=acc["tint"], stroke=acc["stroke"], sw=1.0))
        # Docking GLUT4 storage vesicle rising along microtubule track
        els.append(circle(64, 73 - k * 1.2, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(rect(60, 62 - k * 1.2, 8, 4, rx=1.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_arrow(64, 60, 64, 52, p["stroke"], sw=1.2))
        # Left signaling cue: RTK (insulin) vs contracting sarcomere AMPK (exercise)
        if mode == "insulin_glut4_fusion":
            els.append(ellipse(32, 66, 9, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
            els.extend(_arrow(42, 68, 53, 71, p["stroke"], sw=1.2))
        else:
            els.append(polygon(regular_polygon_pts(32, 72, 8.5, 6, rot_deg=k * 12), fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
            els.extend(_arrow(41, 72, 53, 72, acc["stroke"], sw=1.25))
            els.extend(_arrow(32, 90, 32, 82, acc["stroke"], sw=1.2))
    elif mode == "basal_gsv_retention":
        # GLUT4 vesicles sequestered in perinuclear/intracellular GSV pool (AS160 brake active)
        for vx, vy in [(40, 70), (64, 72 + k * 1.3), (88, 70)]:
            els.append(circle(vx, vy, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25))
            els.append(rect(vx - 3.5, vy - 10, 7, 3.5, rx=1.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_tbar(64, 62, 64, 52, p["shade"], sw=1.25))
        # Extracellular glucose waiting outside
        els.append(_batch_dots([(42 + k * 1.2, 24, 2.4), (64, 22, 2.4), (86 - k * 1.2, 24, 2.4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "intramyocellular_lipid":
        # IMCL droplets accumulating alongside myofibrils + blunted GLUT4 vesicle trafficking
        els.append(circle(64, 68, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, dash="3 2"))
        lip = [(34, 72, 6.8 + k * 0.4), (94, 72, 6.8 + k * 0.4), (46, 80, 5.2), (82, 80, 5.2)]
        els.append(_batch_dots(lip, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15))
        els.extend(_tbar(44, 68, 54, 68, acc["stroke"], sw=1.25))
        els.extend(_tbar(84, 68, 74, 68, acc["stroke"], sw=1.25))
    else:  # sarcopenia_atrophy
        # Thinned myocyte cross-section with ubiquitin-proteasome atrophy arrows & fewer mitochondria
        els.append(rect(24, 56, 80, 26, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.35, dash="4 2"))
        els.extend(_arrow(34, 52, 34, 62, acc["stroke"], sw=1.2))
        els.extend(_arrow(94, 52, 94, 62, acc["stroke"], sw=1.2))
        els.append(_batch_dots([(48, 69, 3.2), (64, 66 + k * 1.5, 3.2), (80, 69, 3.2)], fill=acc["base"], stroke=acc["stroke"], sw=0.9))
    return els


def render_myokine_exerkine_crosstalk(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 17: Contracting skeletal muscle myokine/exerkine secretion to adipose, brain, liver, bone."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Spindle-shaped contracting skeletal muscle belly on left
    els.append(path("M 20 64 C 24 38 46 34 52 64 C 46 94 24 90 20 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Striation lines inside muscle belly
    for i in range(4):
        yy = 48 + i * 10
        els.append(line(26, yy, 46, yy, stroke=p["shade"], sw=1.0))

    # Target organ on right depending on mode
    if mode == "muscle_to_adipose_irisin":
        # Beige browning adipocyte target
        els.append(circle(94, 64, 17, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(_batch_dots([(88, 58, 3.6), (100, 60, 3.2), (94, 71, 3.6)], fill=PALETTES["muted_ochre"]["base"]))
        els.extend(_arrow(55, 64, 74, 64, acc["stroke"], sw=1.35))
        els.append(_batch_dots([(58 + i * 4.5 + k * 0.8, 50 + ((i + k) % 3) * 3.0, 2.0) for i in range(4)], fill=acc["base"]))
    elif mode == "muscle_to_brain_bdnf":
        # Hippocampal brain dome + dendritic neuron sprout
        els.append(path("M 78 68 C 76 44 110 42 110 66 C 110 80 86 84 78 68 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(94, 62, 5.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(path("M 94 56 L 90 48 M 94 56 L 101 50 M 99 64 L 106 66", stroke=acc["stroke"], sw=1.1))
        els.extend(_curved_arrow(50, 50, 64, 36 - k * 2.0, 80, 48, acc["stroke"], sw=1.3))
    elif mode == "myostatin_actriib_block":
        # Autocrine/paracrine myostatin (GDF8) negative brake on muscle growth
        els.append(circle(86, 44 + k * 1.2, 9.2, fill=acc["base"], stroke=acc["stroke"], sw=1.3))
        els.append(circle(86, 84 - k * 1.2, 9.2, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.extend(_curved_arrow(52, 54, 66, 42, 75, 45, p["stroke"], sw=1.2))
        els.extend(_curved_arrow(76, 52, 68, 70, 54, 74, acc["stroke"], sw=1.35, tbar=True))
    elif mode == "muscle_to_liver_il6":
        # Liver wedge receiving IL-6 to mobilize hepatic glucose/oxidation
        els.append(polygon([(76, 50), (110, 44), (106, 84), (78, 76)], fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.extend(_arrow(55, 64, 74, 64, acc["stroke"], sw=1.35))
        els.append(_batch_dots([(61, 53 + k * 1.6, 2.2), (69, 73 - k * 1.6, 2.2)], fill=acc["base"]))
        els.extend(_curved_arrow(86, 82, 64, 98, 42, 86, p["stroke"], sw=1.2, dash="3 2"))
    else:  # endurance_pgc1a_mito
        # PGC-1alpha nuclear transcription driving mitochondrial biogenesis inside myofiber
        els.append(circle(84, 42, 13, fill=p["tint"], stroke=p["stroke"], sw=1.35, dash="4 2"))
        els.extend(bdna_helix(75, 42, 93, 42, 3.2, 1.3 + k * 0.12, p, phase0_deg=k * 18, sw=1.1))
        els.extend(_arrow(84, 57, 84, 70, acc["stroke"], sw=1.25))
        els.extend(_mito_bean(88, 84, 14, 8.5, acc, n_cristae=3 + (k % 2)))
        els.extend(_arrow(54, 56, 70, 46, p["stroke"], sw=1.25))
    return els


# =============================================================================
# PILLAR IV: LIVER LOBULE ZONATION, MASLD/MASH, HSC/KUPFFER & BILE ACIDS (18–25)
# =============================================================================

def render_liver_lobule_zonation(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 18: Hexagonal hepatic lobule zonation (Zones 1–3, portal triads, central vein)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_bile = PALETTES["sage_teal"] if cfg["palette"] != "sage_teal" else PALETTES["muted_ochre"]
    els: List[str] = []

    if mode in ("hex_zonation_full", "periportal_zone1_focus", "pericentral_zone3_focus"):
        rot = 30.0 + (k - 2) * 3.0 + (0.0 if mode == "hex_zonation_full" else (1.4 if mode == "periportal_zone1_focus" else -1.4))
        # Concentric Zone 1 (outer), Zone 2 (mid), Zone 3 (inner pericentral) hexagons
        els.append(polygon(regular_polygon_pts(64, 64, 41.0, 6, rot_deg=rot), fill=p["tint"] if mode != "periportal_zone1_focus" else acc["tint"], stroke=p["stroke"], sw=1.45))
        els.append(polygon(regular_polygon_pts(64, 64, 28.5, 6, rot_deg=rot), fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.05))
        els.append(polygon(regular_polygon_pts(64, 64, 16.5, 6, rot_deg=rot), fill=acc["tint"] if mode == "pericentral_zone3_focus" else p["base"], stroke=p["stroke"], sw=1.1))
        # Central vein lumen at exact center
        els.append(circle(64, 64, 6.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        # Mode-specific zonal emphasis ring (outer Zone 1 ring vs inner Zone 3 pericentral ring)
        if mode == "periportal_zone1_focus":
            els.append(_with_dash(polygon(regular_polygon_pts(64, 64, 34.5, 6, rot_deg=rot), fill="none", stroke=acc["stroke"], sw=1.15), "4 2"))
        elif mode == "pericentral_zone3_focus":
            els.append(_with_dash(polygon(regular_polygon_pts(64, 64, 11.5, 6, rot_deg=rot), fill="none", stroke=acc["stroke"], sw=1.15), "3 2"))
        # 6 radial sinusoidal cords from portal vertices toward central vein
        sin_cmds: List[str] = []
        triad_pv, triad_ha, triad_bd = [], [], []
        for vx, vy in regular_polygon_pts(64, 64, 41.0, 6, rot_deg=rot):
            ux, uy = (64 - vx) / 41.0, (64 - vy) / 41.0
            sin_cmds.append(f"M {fmt(vx + 5 * ux)} {fmt(vy + 5 * uy)} L {fmt(64 - 7.5 * ux)} {fmt(64 - 7.5 * uy)}")
            # Portal triad cluster at each vertex: portal vein, hepatic artery, bile duct
            triad_pv.append((vx, vy, 3.0))
            triad_ha.append((vx - 2.6 * uy, vy + 2.6 * ux, 1.8))
            triad_bd.append((vx + 2.6 * uy, vy - 2.6 * ux, 1.8))
        els.append(path(" ".join(sin_cmds), stroke=p["shade"], sw=0.95, dash="3 2"))
        els.append(_batch_dots(triad_pv, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(_batch_dots(triad_ha, fill=acc["base"], stroke=acc["stroke"], sw=0.8))
        els.append(_batch_dots(triad_bd, fill=p_bile["base"], stroke=p_bile["stroke"], sw=0.8))
    elif mode == "oxygen_wnt_gradient":
        # Linear portal-to-central hepatocyte cord showing opposing O2 (high Z1) vs Wnt/beta-catenin (high Z3) gradients
        # Portal triad on left, central vein on right
        els.append(circle(24, 64, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(circle(24, 52, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(circle(24, 76, 3.6, fill=p_bile["base"], stroke=p_bile["stroke"], sw=1.0))
        els.append(circle(104, 64, 7.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        # Row of 5 hexagonal hepatocytes bridging Zone 1 -> Zone 3
        for i in range(5):
            hx = 39 + i * 12.5
            els.append(polygon(regular_polygon_pts(hx, 64, 6.4, 6, rot_deg=0), fill=TISSUE_HEXES[0] if i == 2 else (p["tint"] if i < 2 else acc["tint"]), stroke=p["stroke"], sw=1.1))
            els.append(circle(hx, 64, 2.0, fill=p["shade"], stroke="none"))
        # Opposing gradient wedges top (O2 descending) and bottom (Wnt ascending)
        els.append(polygon([(30, 25), (98, 39 - k * 1.4), (30, 42)], fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(polygon([(30, 96), (98, 85 + k * 1.4), (98, 103)], fill=acc["tint"], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(32, 48, 96, 48, p["stroke"], sw=1.15))
    else:  # sinusoidal_fenestrae
        # Fenestrated LSEC endothelium separating sinusoidal lumen from Space of Disse & hepatocyte microvilli
        els.append(rect(18, 22, 92, 22, rx=4, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        # Fenestrated LSEC sieve plate with open pores
        for i in range(4):
            x0 = 20 + i * 23
            els.append(rect(x0, 50, 16.5 - k * 0.7, 6.5, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Space of Disse with stellate process
        els.append(path(f"M 22 65 Q 64 {fmt(60 + k * 1.8)} 106 65", stroke=p_bile["stroke"], sw=1.2, dash="3 2"))
        # Hepatocyte basolateral membrane with microvilli brush border below
        els.append(rect(18, 76, 92, 30, rx=5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        mv = " ".join(f"M {fmt(24 + i * 7)} 76 L {fmt(24 + i * 7)} 70" for i in range(12))
        els.append(path(mv, stroke=p["stroke"], sw=1.0))
        els.append(circle(64, 91, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
    return els


def render_masld_mash_progression(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 19: MASLD -> MASH -> Fibrosis -> Cirrhosis (steatosis, ballooning, Mallory-Denk)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lip = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["terracotta"]
    els: List[str] = []

    if mode == "healthy_hepatocyte_plate":
        # Clean polygonal tessellated hepatocyte plate with central round nuclei & narrow sinusoids
        coords = [(42, 42), (76, 42), (59, 64), (42, 86), (76, 86), (92, 64)]
        for i, (cx, cy) in enumerate(coords):
            els.append(polygon(regular_polygon_pts(cx, cy, 15.5, 6, rot_deg=k * 5.0), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
            els.append(circle(cx, cy, 4.4, fill=p["base"], stroke=p["stroke"], sw=0.95))
            if i == 2:
                # Binucleated hepatocyte hallmark
                els.append(circle(cx + 5.5, cy - 2.0, 3.4, fill=p["base"], stroke=p["stroke"], sw=0.9))
    elif mode == "simple_steatosis_masl":
        # Hepatocytes distended with macrovesicular (>5% -> >60%) lipid vacuoles displacing nuclei
        coords = [(44, 46), (84, 46), (44, 84), (84, 84)]
        for i, (cx, cy) in enumerate(coords):
            els.append(polygon(regular_polygon_pts(cx, cy, 20.5, 6, rot_deg=15 + k * 4), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
            r_vac = 10.5 + ((i + k) % 3) * 1.4
            els.append(circle(cx - 2.5, cy + 1.5, r_vac, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.2))
            els.append(circle(cx + 10.5, cy - 8.5, 3.2, fill=p["shade"], stroke="none"))
        # Microvesicular accessory droplets
        els.append(_batch_dots([(64, 64, 4.2), (64, 34, 3.2), (64, 94, 3.2)], fill=p_lip["base"], stroke=p_lip["stroke"], sw=0.85))
    elif mode == "ballooning_mallory_denk":
        # Swollen pale rounded ballooned hepatocyte with rarefied cytoplasm & ropey Mallory-Denk K8/K18 tangles
        els.append(path(_organic_blob(64, 64, 34 + (k % 2) * 1.5, 32, 12, 0.09, k * 0.7, 3), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.5))
        # Pale rarefied inner ring + eccentric stressed nucleus
        els.append(circle(64, 64, 27, fill=p["tint"], stroke=p["shade"], sw=0.95, dash="3 3"))
        # Pale rarefied inner ring + eccentric stressed nucleus + Mallory-Denk K8/K18 tangles
        els.append(circle(64, 64, 23.0, fill="none", stroke=p["tint"], sw=1.1, dash="4 3"))
        els.append(circle(48, 56, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(circle(48, 56, 2.6, fill=WHITE_LUMEN, stroke="none"))
        # Ropey Mallory-Denk ubiquitinated keratin inclusion body (tangled squiggle)
        els.append(path(
            f"M 60 54 C 72 44 82 58 70 66 C 58 74 78 82 84 68 C 88 58 74 52 66 {fmt(62 + (k % 3))}",
            stroke=acc["stroke"], sw=1.6, role="contour",
        ))
        els.append(path("M 64 58 C 72 62 76 74 66 76", stroke=acc["base"], sw=1.3))
        # Surrounding infiltrating lobular neutrophils/macrophages
        infl = [(24, 32, 4.2), (104, 34, 4.2), (24, 96, 4.2), (104, 94, 4.2)]
        els.append(_batch_dots(infl, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
    elif mode == "bridging_fibrosis_f3":
        # Perisinusoidal chicken-wire collagen network bridging portal-to-central septa (F3)
        for cx, cy in [(38, 42), (88, 42), (64, 64), (38, 88), (88, 88)]:
            els.append(circle(cx, cy, 13.5, fill=p_lip["tint"], stroke=p["shade"], sw=1.15))
            els.append(circle(cx - 3, cy, 6.2, fill=WHITE_LUMEN, stroke=p_lip["stroke"], sw=0.95))
        # Thick fibrous collagen bridges crossing diagonally and horizontally
        els.append(path(f"M 18 24 C 44 {fmt(52 + k * 2)} 84 {fmt(74 - k * 2)} 110 104", stroke=acc["stroke"], sw=1.65))
        els.append(path(f"M 18 104 C 46 {fmt(74 - k * 2)} 82 {fmt(52 + k * 2)} 110 24", stroke=acc["stroke"], sw=1.65))
        els.append(path("M 20 64 Q 64 58 108 64", stroke=acc["base"], sw=1.35))
        els.append(path("M 64 20 Q 58 64 64 108", stroke=acc["base"], sw=1.35))
    else:  # cirrhosis_nodules_f4
        # Cirrhotic liver parenchymal islands (regenerative nodules) encased in dense fibrous scar bands
        els.append(rect(18, 18, 92, 92, rx=14, fill=acc["tint"], stroke=acc["stroke"], sw=1.45))
        nods = [(42, 42, 16), (84, 40, 14), (62, 70, 17), (36, 84, 12), (90, 82, 13)]
        for i, (nx, ny, nr) in enumerate(nods):
            els.append(path(_organic_blob(nx, ny, nr, nr * 0.88, 10, 0.1, k * 0.6 + i), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
            els.append(_batch_dots([(nx - 4, ny - 2, 2.0), (nx + 4, ny + 3, 2.0)], fill=p_lip["base"]))
        # Fibrous septum cross-strands
        els.append(path("M 58 22 Q 64 46 80 56 M 24 62 Q 46 66 50 96", stroke=acc["stroke"], sw=1.4))
    return els


def render_hepatocyte_lipotoxicity_dnl(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 20: Hepatocyte de novo lipogenesis (DNL), VLDL export, PNPLA3 & THR-beta clearance."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lip = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["terracotta"]
    els: List[str] = []

    # Hepatocyte polygonal outer boundary
    els.append(polygon(regular_polygon_pts(64, 64, 42.0, 6, rot_deg=0), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45))

    if mode == "dnl_srebp1c_lipogenesis":
        # Glucose/Fructose influx -> SREBP-1c/ChREBP nucleus -> ACC/FASN -> growing TAG lipid droplet
        els.append(polygon(regular_polygon_pts(22, 46, 4.8, 5, rot_deg=k * 12), fill=acc["base"], stroke=acc["stroke"], sw=1.05))
        els.extend(_arrow(28, 48, 44, 54, acc["stroke"], sw=1.25))
        els.append(circle(50, 72, 11, fill=p["tint"], stroke=p["stroke"], sw=1.25, dash="3 2"))
        els.extend(_arrow(58, 64, 72, 56, p["stroke"], sw=1.25))
        els.append(circle(80, 56, 13.5 + (k % 3) * 0.9, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.35))
        els.append(circle(74, 80, 7.5, fill=p_lip["base"], stroke=p_lip["stroke"], sw=1.1))
    elif mode == "vldl_export_block":
        # ER ApoB100/MTP packaging VLDL particles exporting out vs retained droplet under block
        els.append(circle(50, 64, 14.0 + k * 0.6, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.3))
        els.append(circle(50, 64, 5.5, fill=p_lip["base"], stroke="none"))
        els.append(rect(68, 52, 14, 24, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(line(72, 57, 78, 57, stroke=p["shade"], sw=1.0))
        els.append(line(72, 69, 78, 69, stroke=p["shade"], sw=1.0))
        els.extend(_arrow(65, 64, 94, 64, p["stroke"], sw=1.3, dash="3 2" if k % 2 else None))
        # Exported VLDL spheres coated by ApoB ribbon
        vldl = [(104, 46 + i * 14 + k * 0.8, 4.6) for i in range(3)]
        els.append(_batch_dots(vldl, fill=p_lip["base"], stroke=p["stroke"], sw=1.0))
    elif mode == "beta_oxidation_ros":
        # Overloaded mitochondria burning excess FFA -> ROS starburst injury & lipid peroxidation
        els.extend(_mito_bean(56, 68, 17, 10.5, p, n_cristae=4))
        els.append(path(_wavy_path(34, 42, 48, 56, 2.0, 2.0, k * 0.5), stroke=p_lip["stroke"], sw=1.25))
        # ROS jagged spark burst emerging from ETC
        sp_pts = []
        for i in range(10):
            a = math.radians(i * 36 + k * 9)
            r = 10.5 if i % 2 == 0 else 4.8
            sp_pts.append((82 + r * math.cos(a), 48 + r * math.sin(a)))
        els.append(polygon(sp_pts, fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(69, 60, 75, 53, acc["stroke"], sw=1.2))
    elif mode == "pnpla3_droplet_trap":
        # PNPLA3 I148M mutant protein stuck on lipid droplet surface trapping CGI-58/ATGL
        els.append(circle(64, 64, 21.0, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.45))
        # Mutant PNPLA3 plaques studded around droplet perimeter
        n_mut = 5 + (k % 3)
        for i in range(n_mut):
            a = math.radians(i * (360.0 / n_mut) + k * 15)
            mx, my = 64 + 21.5 * math.cos(a), 64 + 21.5 * math.sin(a)
            els.append(rect(mx - 3.5, my - 3.5, 7, 7, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
        els.extend(_tbar(64, 34, 64, 42, acc["stroke"], sw=1.3))
    else:  # thr_beta_resmetirom_clear
        # Selective THR-beta agonist activating nuclear receptor -> mitochondrial beta-oxidation & droplet shrinkage
        els.append(circle(46, 52, 11, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.append(polygon(regular_polygon_pts(46, 52, 4.5, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.extend(_arrow(56, 58, 70, 68, p["stroke"], sw=1.25))
        els.extend(_mito_bean(78, 74, 13, 8.0, acc, n_cristae=3))
        # Shrinking concentric lipid droplet circles (dashed outer -> small solid inner)
        els.append(circle(78, 44, 11.5, fill="none", stroke=p_lip["shade"], sw=1.0, dash="3 2"))
        els.append(circle(78, 44, 5.5, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.2))
    return els


def render_hepatic_stellate_activation(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 21: Hepatic Stellate Cell (HSC) quiescent vitamin-A reservoir -> myofibroblast activation."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_vit = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["sage_teal"]
    els: List[str] = []

    if mode == "quiescent_vitamin_a_hsc":
        # Star-shaped quiescent HSC with delicate dendritic processes & abundant retinyl-ester (Vitamin A) droplets
        pts = []
        n_arms = 6 + (k % 2)
        rot0 = k * 10.0
        for i in range(n_arms * 2):
            a = math.radians(rot0 + i * (180.0 / n_arms))
            r = 39.0 if i % 2 == 0 else 16.5
            pts.append((_clamp(64 + r * math.cos(a)), _clamp(64 + r * math.sin(a))))
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(circle(64, 64, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Individual retinyl-ester (Vitamin A) droplets packed around perinuclear soma (6 crisp circles)
        for i in range(6):
            da = math.radians(rot0 + i * 60.0)
            els.append(circle(64 + 12.2 * math.cos(da), 64 + 12.2 * math.sin(da), 3.4, fill=p_vit["base"], stroke=p_vit["stroke"], sw=0.95))
    elif mode == "activated_myofibroblast":
        # Elongated spindle-shaped alpha-SMA+ contractile myofibroblast devoid of VitA, secreting collagen fibers
        els.append(path(f"M 18 {fmt(66 - k)} C 38 42 90 42 110 {fmt(62 + k)} C 90 86 38 86 18 {fmt(66 - k)} Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.45))
        els.append(ellipse(64, 64, 11.5, 5.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        # Longitudinal alpha-SMA stress fibers spanning cell body
        for dy in (-10, -4, 4, 10):
            els.append(path(f"M 28 {fmt(64 + dy * 0.5)} Q 64 {fmt(64 + dy)} 100 {fmt(64 + dy * 0.5)}", stroke=acc["stroke"], sw=1.0))
        # Secreted extracellular Type I/III collagen fibrils above & below
        els.append(path(_wavy_path(22, 28, 106, 28, 2.6, 3.0, k * 0.5), stroke=p["stroke"], sw=1.35))
        els.append(path(_wavy_path(22, 98, 106, 98, 2.6, 3.0, k * 0.5 + 1.0), stroke=p["stroke"], sw=1.35))
        els.extend(_arrow(64, 44, 64, 32, p["stroke"], sw=1.15))
        els.extend(_arrow(64, 84, 64, 94, p["stroke"], sw=1.15))
    elif mode == "space_of_disse_capillarization":
        # Loss of LSEC fenestrae + basement membrane deposition + stellate constriction narrowing sinusoid
        els.append(rect(18, 22, 92, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(line(18, 42, 110, 42, stroke=acc["stroke"], sw=1.6))
        # Activated HSC wedged in Space of Disse depositing collagen
        els.append(path("M 26 60 Q 64 46 102 60 Q 64 74 26 60 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(ellipse(64, 60, 8.5, 4.0, fill=acc["base"], stroke="none"))
        els.append(path(_wavy_path(20, 76, 108, 76, 2.5, 3.5, k * 0.7), stroke=acc["stroke"], sw=1.35))
        els.append(rect(18, 86, 92, 20, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        # LSEC tight junction caps & hepatocyte nucleus below
        els.append(circle(64, 96, 5.2, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(_batch_dots([(36, 30, 2.2), (64, 30, 2.2), (92, 30, 2.2)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85))
    elif mode == "tgfb_smad_collagen":
        # TGF-beta dimer -> TbetaR1/2 -> SMAD2/3/4 nuclear translocation -> COL1A1 gene transcription
        els.extend(lipid_bilayer(18, 110, 42, 6.5, p, curve=0.0, head_r=1.7, gap_ranges=[(54, 74)], max_heads_per_leaflet=14))
        els.append(rect(56, 32, 6.5, 22, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        els.append(rect(65.5, 32, 6.5, 22, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(circle(64, 24 + (k % 2), 4.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
        # SMAD2/3-SMAD4 trimer moving to nucleus
        els.append(_batch_dots([(59, 68, 4.2), (69, 68, 4.2), (64, 75, 4.2)], fill=acc["base"], stroke=acc["stroke"], sw=0.95))
        els.extend(_arrow(64, 55, 64, 62, p["stroke"], sw=1.2))
        els.extend(_arrow(64, 81, 64, 92, acc["stroke"], sw=1.2))
        els.extend(bdna_helix(28, 100, 100, 100, 4.5, 2.0 + 0.1 * k, p, sw=1.2))
    else:  # hsc_reversion_resolution
        # Fibrosis resolution: myofibroblast reverting/undergoing apoptosis + MMP collagen cleavage
        els.append(path("M 20 44 Q 44 36 56 44 Q 44 52 20 44 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.25, dash="3 2"))
        els.extend(_arrow(58, 44, 74, 44, p["stroke"], sw=1.35))
        # Reverted quiescent-like star cell on right with re-accumulating retinoids
        pts = [(90 + (15 if i % 2 == 0 else 7.5) * math.cos(math.radians(i * 36 + k * 12)), 44 + (15 if i % 2 == 0 else 7.5) * math.sin(math.radians(i * 36 + k * 12))) for i in range(10)]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(_batch_dots([(88, 42, 2.2), (93, 46, 2.2)], fill=p_vit["base"]))
        # Fragmented dashed collagen fibers below being digested by macrophage MMPs
        for i in range(3):
            els.append(line(24 + i * 28, 86 + (i % 2) * 5, 44 + i * 28, 86 + (i % 2) * 5, stroke=acc["shade"], sw=1.35, dash="4 3"))
        els.append(circle(64, 98, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
    return els


def render_kupffer_hepatic_crown(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 22: Hepatic crown-like structure (hCLS), Kupffer patrol, TLR4 inflammasome, NETs, CD8+."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lip = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["sage_teal"]
    els: List[str] = []

    if mode == "hepatic_cls_trem2":
        # Dead steatotic hepatocyte lipid remnant encircled by TREM2+ lipid-associated macrophages (hCLS)
        els.append(circle(64, 64, 19.5, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.35, dash="3 2"))
        els.append(circle(64, 64, 9.5, fill=p_lip["base"], stroke=p_lip["stroke"], sw=1.0))
        n_lam = 5 + (k % 3)
        rot0 = k * 16.0
        for i in range(n_lam):
            a = math.radians(rot0 + i * (360.0 / n_lam))
            mx, my = 64 + 31.0 * math.cos(a), 64 + 31.0 * math.sin(a)
            els.append(path(_organic_blob(mx, my, 9.2, 7.2, 8, 0.14, a, 3), fill=p["tint"], stroke=p["stroke"], sw=1.25))
            els.append(circle(mx, my, 2.8, fill=acc["base"], stroke="none"))
    elif mode == "kupffer_sinusoid_patrol":
        # Amoeba-like resident Kupffer cell spanning lumen of hepatic sinusoid capturing gut microbes
        els.append(line(18, 34, 110, 34, stroke=p["shade"], sw=1.3))
        els.append(line(18, 94, 110, 94, stroke=p["shade"], sw=1.3))
        els.append(path(_organic_blob(62, 64, 24, 18, 12, 0.22, k * 0.8, 4), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(ellipse(58, 64, 8.5, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Incoming PAMPs/bacteria engulfed on left & sinusoidal RBC
        pamps = [(26, 56 + (k % 2) * 4, 2.8), (32, 70, 2.6), (48, 62, 2.4)]
        els.append(_batch_dots(pamps, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.append(ellipse(98, 64, 5.2, 3.0, fill=acc["tint"], stroke=acc["stroke"], sw=0.95))
        els.extend(_arrow(24, 46, 42, 54, acc["stroke"], sw=1.2))
    elif mode == "lps_tlr4_inflammasome":
        # LPS -> TLR4/MD2 on Kupffer membrane -> NLRP3 inflammasome wheel -> IL-1beta/IL-18 release
        els.extend(lipid_bilayer(18, 110, 42, 6.5, p, curve=0.0, head_r=1.7, gap_ranges=[(54, 74)], max_heads_per_leaflet=14))
        els.append(path("M 58 26 C 58 38 62 42 62 52 M 70 26 C 70 38 66 42 66 52", stroke=p["stroke"], sw=1.5))
        els.append(circle(64, 23 + (k % 2), 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
        # NLRP3 spoked inflammasome wheel in cytoplasm
        els.append(circle(64, 82, 16.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        spokes = []
        for i in range(7 + (k % 2)):
            a = math.radians(i * (360.0 / (7 + (k % 2))) + k * 10)
            spokes.append(f"M 64 82 L {fmt(64 + 14.5 * math.cos(a))} {fmt(82 + 14.5 * math.sin(a))}")
        els.append(path(" ".join(spokes), stroke=acc["stroke"], sw=1.05))
        els.append(circle(64, 82, 4.8, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.extend(_arrow(64, 54, 64, 64, p["stroke"], sw=1.25))
    elif mode == "neutrophil_nets_mash":
        # Polymorphonuclear neutrophil extruding chromatin NETs web trapping hepatic sinusoid
        els.append(circle(38, 66, 16, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        # Multilobed neutrophil nucleus (3 connected lobes)
        els.append(circle(33, 62, 4.2, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(circle(43, 62, 4.2, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(circle(38, 72, 4.2, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Chromatin NETs mesh fanning rightward
        for i in range(4):
            els.append(path(_wavy_path(52, 54 + i * 7, 108, 30 + i * 22 + (k % 3), 3.0, 2.5, k * 0.6 + i), stroke=acc["stroke"], sw=1.15, dash="3 2"))
        els.append(_batch_dots([(74, 48, 2.3), (88, 66, 2.3), (96, 82, 2.3), (78, 80, 2.3)], fill=acc["base"]))
    else:  # cd8_autoaggressive_t
        # CXCR6+ auto-aggressive CD8+ T cell killing steatotic hepatocyte via FasL/perforin
        els.append(circle(38, 64, 15, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(38, 64, 9.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(polygon(regular_polygon_pts(88, 64, 19, 6, rot_deg=k * 8), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        els.append(circle(86, 64, 7.5, fill=p_lip["tint"], stroke=p_lip["stroke"], sw=1.05))
        # Cytotoxic synapse lytic granules crossing gap + hepatocyte nucleus
        els.append(circle(96, 56, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.extend(_arrow(55, 64, 68, 64, acc["stroke"], sw=1.35))
        els.append(_batch_dots([(59, 57, 2.0), (63, 71, 2.0), (61, 64, 1.8)], fill=acc["stroke"]))
    return els


def render_bile_acid_enterohepatic_fxr(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 23: Enterohepatic bile acid circulation, ileal FXR-FGF19, BSEP & TGR5."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_bile = PALETTES["sage_teal"] if cfg["palette"] != "sage_teal" else PALETTES["muted_ochre"]
    els: List[str] = []

    if mode == "enterohepatic_full_loop":
        # Liver (top) -> Gallbladder/Bile duct (right) -> Terminal Ileum (bottom) -> Portal Vein return (left)
        els.append(polygon([(36, 36), (62, 20), (94, 24), (86, 44), (38, 44)], fill=p["tint"], stroke=p["stroke"], sw=1.4))
        # Pear-shaped gallbladder tucked below liver
        els.append(ellipse(86, 54, 7.5, 10.5, fill=p_bile["base"], stroke=p_bile["stroke"], sw=1.25))
        # Terminal ileum loop at bottom
        els.append(rect(34, 86, 60, 18, rx=8, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        # Downward biliary tract arrow (right) and upward portal return arrow (left)
        els.extend(_curved_arrow(90, 65, 98, 78, 94, 86, p_bile["stroke"], sw=1.35))
        els.extend(_curved_arrow(34, 88, 22, 64, 38, 45, acc["stroke"], sw=1.35))
        # Circulating bile acid & FGF19 beads along portal return
        beads = [(23 + (i % 2) * 3, 52 + i * 7 + k * 1.1, 2.1) for i in range(4)]
        els.append(_batch_dots(beads, fill=p_bile["base"], stroke=p_bile["stroke"], sw=0.85))
        # Central FXR feedback badge
        els.append(circle(64, 65, 8.0 + k * 0.65, fill=acc["tint"], stroke=acc["stroke"], sw=1.2))
    elif mode == "ileal_fxr_fgf19":
        # Enterocyte with apical ASBT uptake -> nuclear FXR-RXR -> basolateral FGF19 secretion
        els.append(rect(24, 34, 80, 56, rx=7, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        # Apical ASBT transporter on top
        els.append(rect(56, 28, 16, 11, rx=3, fill=p_bile["base"], stroke=p_bile["stroke"], sw=1.2))
        els.extend(_arrow(64, 18, 64, 46, p_bile["stroke"], sw=1.3))
        # Nuclear FXR-RXR heterodimer
        els.append(ellipse(54, 64, 17, 13, fill=p["tint"], stroke=p["stroke"], sw=1.25, dash="3 2"))
        els.append(circle(48, 64, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(60, 64, 5.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        # FGF19 exported from basolateral side
        els.extend(_arrow(72, 68, 96, 98, acc["stroke"], sw=1.3))
        els.append(_batch_dots([(86 + i * 5 + k * 0.7, 102 - (i % 2) * 3 - k * 0.6, 2.2) for i in range(4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "hepatic_canalicular_bsep":
        # Two adjacent hepatocytes forming a bile canaliculus sealed by tight junctions + BSEP ABC pump
        els.append(rect(18, 30, 38, 68, rx=6, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        els.append(rect(72, 30, 38, 68, rx=6, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        # Central bile canaliculus lumen
        els.append(ellipse(64, 64, 9.5, 16, fill=p_bile["tint"], stroke=p_bile["stroke"], sw=1.35))
        # Tight junction seals above & below canaliculus
        els.append(rect(54, 42, 20, 5, rx=2, fill=p["shade"], stroke="none"))
        els.append(rect(54, 81, 20, 5, rx=2, fill=p["shade"], stroke="none"))
        # BSEP pumps on canalicular walls pumping bile salts in
        els.append(rect(51, 59, 6, 10, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(rect(71, 59, 6, 10, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.extend(_arrow(38, 64, 58, 64, p_bile["stroke"], sw=1.25))
        els.extend(_arrow(90, 64, 70, 64, p_bile["stroke"], sw=1.25))
        els.append(_batch_dots([(64, 55 + k * 1.4, 2.0), (64, 73 - k * 1.4, 2.0)], fill=p_bile["base"]))
    elif mode == "tgr5_gpcr_signaling":
        # Secondary bile acid activating cell-surface TGR5 (GPBAR1) 7-TM GPCR -> cAMP -> GLP-1/DIO2
        els.extend(lipid_bilayer(18, 110, 54, 6.8, p, curve=(k - 2) * 1.2, head_r=1.75, gap_ranges=[(48, 80)], max_heads_per_leaflet=14))
        els.extend(_gpcr_helices(64, 54, 6.8, p_bile, n_tm=7, spread=4.0))
        # Steroid bile acid polycyclic ligand docking on top
        els.append(polygon(regular_polygon_pts(64, 28, 6.2, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        els.extend(_arrow(64, 36, 64, 44, acc["stroke"], sw=1.2))
        els.extend(_arrow(64, 68, 64, 86, p_bile["stroke"], sw=1.3))
        els.append(circle(64, 96, 9.0, fill=p_bile["tint"], stroke=p_bile["stroke"], sw=1.3))
    else:  # cholestasis_bile_buildup
        # Obstructed bile duct with retained toxic hydrophobic bile salts & hepatocyte necrosis cues
        els.append(path("M 42 22 L 42 106 M 86 22 L 86 106", stroke=p["stroke"], sw=1.5))
        # Obstructing gallstone / stricture plug in middle
        els.append(path(_organic_blob(64, 64, 20, 12, 10, 0.14, k * 0.8), fill=acc["base"], stroke=acc["stroke"], sw=1.4))
        # Backed-up bile pool above plug
        back = [(50 + (i % 3) * 14, 29 + (i // 3) * 10 + k * 0.9, 3.4) for i in range(6)]
        els.append(_batch_dots(back, fill=p_bile["base"], stroke=p_bile["stroke"], sw=0.95))
        els.extend(_tbar(64, 48, 64, 52, acc["stroke"], sw=1.3))
        els.extend(_curved_arrow(44, 40, 26, 48, 24, 72, p_bile["stroke"], sw=1.25, dash="3 2"))
        els.append(circle(64, 92, 4.5, fill=p["tint"], stroke=p["shade"], sw=1.0, dash="2 2"))
    return els


def render_gut_liver_barrier_axis(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 24: Gut-liver axis (tight junctions, leaky gut LPS portal translocation, SCFAs)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_mic = PALETTES["sage_teal"] if cfg["palette"] != "sage_teal" else PALETTES["dusty_plum"]
    els: List[str] = []

    is_leaky = mode in ("leaky_gut_lps_portal", "endogenous_ethanol_mash")
    # Row of 3 intestinal epithelial enterocytes cleanly bounded in [19, 109]
    gap = 8.5 if is_leaky else 2.5
    w_cell = (90.0 - 2.0 * gap) / 3.0
    xs = [19.0 + i * (w_cell + gap) for i in range(3)]
    for cx0 in xs:
        els.append(rect(cx0, 44, w_cell, 34, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
        els.append(circle(cx0 + w_cell * 0.5, 64, 4.2, fill=p["base"], stroke=p["stroke"], sw=0.95))

    # Tight junction zippers between enterocytes (intact solid vs disrupted dashed)
    for i in range(2):
        jx = xs[i] + w_cell
        if not is_leaky:
            els.append(rect(jx - 1.5, 48, gap + 3.0, 7, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=0.9))
        else:
            els.append(line(jx, 50, jx + gap, 54, stroke=acc["stroke"], sw=1.1, dash="2 2"))

    # Mucus layer wave & luminal microbiota above enterocytes
    els.append(path(_wavy_path(18, 34, 110, 34, 2.2, 4.0, k * 0.75), stroke=p_mic["shade"], sw=1.15, dash="3 2" if is_leaky else None))
    # Rod/cocci microbes in gut lumen (top) with distinct k-parameterized microbial colony layout
    els.append(rect(24 + k * 2.4, 20, 12, 5.5, rx=2.7, fill=p_mic["base"], stroke=p_mic["stroke"], sw=1.0))
    els.append(rect(80 - k * 2.2, 20, 12, 5.5, rx=2.7, fill=acc["base"] if is_leaky else p_mic["base"], stroke=p["stroke"], sw=1.0))
    els.append(circle(56 + (k - 2) * 1.8, 23, 3.2, fill=p_mic["tint"], stroke=p_mic["stroke"], sw=1.0))

    # Portal vein blood vessel carrying metabolites/LPS to liver at bottom
    els.append(rect(18, 88, 92, 16, rx=6, fill=acc["tint"] if is_leaky else p["tint"], stroke=acc["stroke"] if is_leaky else p["stroke"], sw=1.3))
    if mode == "leaky_gut_lps_portal":
        # Paracellular LPS/endotoxin translocation arrows passing through widened gaps into portal vein
        els.extend(_arrow(xs[0] + w_cell + gap * 0.5, 28, xs[0] + w_cell + gap * 0.5, 92, acc["stroke"], sw=1.3))
        els.extend(_arrow(xs[1] + w_cell + gap * 0.5, 28, xs[1] + w_cell + gap * 0.5, 92, acc["stroke"], sw=1.3))
        els.append(_batch_dots([(38, 96, 2.2), (64, 96, 2.2), (90, 96, 2.2)], fill=acc["base"]))
    elif mode == "endogenous_ethanol_mash":
        # Auto-brewery microbial ethanol/acetaldehyde droplets crossing widened barrier + hepatic ROS flare
        els.extend(_arrow(xs[0] + w_cell + gap * 0.5, 28, xs[0] + w_cell + gap * 0.5, 92, acc["stroke"], sw=1.3, dash="3 2"))
        els.extend(_arrow(xs[1] + w_cell + gap * 0.5, 28, xs[1] + w_cell + gap * 0.5, 92, acc["stroke"], sw=1.3, dash="3 2"))
        els.append(polygon(regular_polygon_pts(64, 96, 4.4, 6, rot_deg=k * 12), fill=acc["base"], stroke=acc["stroke"], sw=0.95))
        els.append(_batch_dots([(34, 96, 2.4), (94, 96, 2.4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "scfa_butyrate_protect":
        # Commensal SCFA butyrate nourishing colonocytes & reinforcing apical mucus barrier
        els.extend(_arrow(34, 28, 34, 42, p_mic["stroke"], sw=1.2))
        els.extend(_arrow(64, 28, 64, 42, p_mic["stroke"], sw=1.2))
        els.extend(_arrow(94, 28, 94, 42, p_mic["stroke"], sw=1.2))
        els.append(_batch_dots([(44 + i * 14, 96, 2.2) for i in range(4)], fill=p_mic["base"]))
    elif mode == "microbiome_secondary_ba":
        # Microbial 7alpha-dehydroxylation converting primary -> secondary bile acids entering portal circulation
        els.append(polygon(regular_polygon_pts(64, 23, 4.2, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=0.95))
        els.extend(_arrow(64, 29, 64, 43, acc["stroke"], sw=1.2))
        els.extend(_arrow(34, 96, 94, 96, acc["stroke"], sw=1.25))
        els.append(_batch_dots([(42 + i * 16, 96, 2.4) for i in range(4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    else:  # intact_gut_barrier
        # Intact tight-junction brush border & healthy portal blood flow
        els.extend(_arrow(64, 28, 64, 42, p_mic["stroke"], sw=1.2))
        els.extend(_arrow(34, 96, 94, 96, p["stroke"], sw=1.25))
        els.append(_batch_dots([(44 + i * 14, 96, 2.2) for i in range(4)], fill=p_mic["base"]))
    return els


def render_ketogenesis_fasting_switch(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 25: Fed-to-fasted metabolic switch, hepatic ketogenesis (BHB) & caloric restriction."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_ket = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["sage_teal"]
    els: List[str] = []

    if mode in ("fed_glycolysis_lipogenesis", "fasted_ketogenesis_bhb", "caloric_restriction_switch"):
        # Toggle switch dial at top + metabolic flux split below
        is_fast = mode != "fed_glycolysis_lipogenesis"
        # Pill toggle track
        els.append(rect(34, 20, 60, 18, rx=9, fill=p["tint"] if not is_fast else acc["tint"], stroke=p["stroke"], sw=1.4))
        knob_x = 45.0 if not is_fast else 83.0
        els.append(circle(knob_x, 29, 7.2, fill=p["base"] if not is_fast else acc["base"], stroke=p["stroke"], sw=1.25))
        # Left fed node (Glycolysis/Insulin) vs Right fasted node (Beta-Ox/Ketogenesis)
        els.append(circle(36, 72, 16, fill=p["tint"], stroke=p["stroke"], sw=1.45 if not is_fast else 1.05))
        els.append(circle(92, 72, 16, fill=acc["tint"], stroke=acc["stroke"], sw=1.45 if is_fast else 1.05))
        els.append(polygon(regular_polygon_pts(36, 72, 6.2, 6, rot_deg=k * 12), fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(polygon(regular_polygon_pts(92, 72, 6.2, 4, rot_deg=45 + k * 10), fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        # Curved flux arrows
        if mode == "caloric_restriction_switch":
            els.extend(_curved_arrow(82, 40, 92, 46, 92, 54, acc["stroke"], sw=1.35))
            els.extend(_curved_arrow(46, 40, 36, 46, 36, 54, p["shade"], sw=1.0, dash="2 2", tbar=True))
            # Caloric restriction AMPK/sirtuin longevity feedback ring linking nodes
            els.append(circle(64, 72, 9.0 + k * 0.4, fill="none", stroke=p_ket["stroke"], sw=1.15, dash="3 2"))
            els.append(_batch_dots([(74 + i * 9, 98 + ((i + k) % 2) * 3, 2.6) for i in range(4)], fill=p_ket["base"], stroke=p_ket["stroke"], sw=0.9))
        elif is_fast:
            els.extend(_curved_arrow(82, 40, 92, 46, 92, 54, acc["stroke"], sw=1.35))
            els.extend(_curved_arrow(46, 40, 36, 46, 36, 54, p["shade"], sw=1.0, dash="2 2", tbar=True))
            # Exported BHB ketone bodies streaming below right
            els.append(_batch_dots([(74 + i * 9, 98 + ((i + k) % 2) * 3, 2.6) for i in range(4)], fill=p_ket["base"], stroke=p_ket["stroke"], sw=0.9))
        else:
            els.extend(_curved_arrow(46, 40, 36, 46, 36, 54, p["stroke"], sw=1.35))
            els.extend(_curved_arrow(82, 40, 92, 46, 92, 54, acc["shade"], sw=1.0, dash="2 2", tbar=True))
            els.append(_batch_dots([(24 + i * 9, 98 + ((i + k) % 2) * 3, 2.6) for i in range(4)], fill=p["base"], stroke=p["stroke"], sw=0.9))
    elif mode == "ketone_brain_oxidation":
        # Hepatic mitochondrion synthesizing BHB/AcAc -> MCT1 transport -> Brain/Heart TCA oxidation
        els.extend(_mito_bean(36, 68, 17, 11, p, n_cristae=3))
        els.append(path("M 78 54 C 76 30 110 30 110 54 C 110 70 86 72 78 54 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.extend(_curved_arrow(48, 54, 62, 36 - k * 1.8, 76, 46, p_ket["stroke"], sw=1.35))
        # Ketone body diamonds crossing BBB
        for i in range(3):
            kx, ky = 54 + i * 8, 42 + (i % 2) * 4
            els.append(polygon([(kx, ky - 3.5), (kx + 3.5, ky), (kx, ky + 3.5), (kx - 3.5, ky)], fill=p_ket["base"], stroke=p_ket["stroke"], sw=0.95))
        # TCA cycle ring inside brain
        els.append(circle(94, 52, 7.5, fill="none", stroke=acc["stroke"], sw=1.25, dash="3 2"))
        els.extend(_mito_bean(86, 88, 15, 9.0, acc, n_cristae=3))
        els.extend(_arrow(54, 78, 70, 86, p_ket["stroke"], sw=1.2))
    else:  # metabolic_inflexibility
        # Flat blunted RQ (respiratory quotient) trace stuck mid-range vs healthy dynamic oscillation
        els.append(line(20, 96, 108, 96, stroke=p["stroke"], sw=1.2))
        els.append(line(20, 24, 20, 96, stroke=p["stroke"], sw=1.2))
        # RQ 0.7 (fat) and 1.0 (carb) reference bands
        els.append(line(20, 38, 108, 38, stroke=p["tint"], sw=0.95, dash="2 3"))
        els.append(line(20, 82, 108, 82, stroke=p["tint"], sw=0.95, dash="2 3"))
        # Healthy flexible dashed sine wave (RQ 0.7 <-> 1.0)
        els.append(path(_wavy_path(22, 60, 106, 60, 22.0, 1.5, k * 0.4), stroke=p["base"], sw=1.15, dash="3 3"))
        # Rigid blunted inflexible solid wave stuck near middle
        els.append(path(_wavy_path(22, 58, 106, 58, 4.0 + k * 0.9, 1.5, k * 0.4), stroke=acc["stroke"], sw=1.55))
        els.append(circle(64, 58, 4.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(circle(94, 58, 2.5, fill=acc["tint"], stroke=acc["stroke"], sw=0.95))
    return els


# =============================================================================
# PILLAR V: CELLULAR SENESCENCE, TELOMERES & EPIGENETIC/SYSTEMIC AGING (26–33)
# =============================================================================

def render_senescent_cell_morphology(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 26: Senescent cell flattened morphology, SAHF chromatin, SA-beta-gal & CCF."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_gal = PALETTES["sage_teal"] if cfg["palette"] != "sage_teal" else PALETTES["slate_blue"]
    els: List[str] = []

    # Large, flattened, irregular "fried-egg" senescent cell silhouette
    els.append(path(_organic_blob(64, 64, 44, 34, 14, 0.14, k * 0.65, 3), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Prominent actin stress fibers across flattened cytoplasm
    els.append(line(26, 54, 100, 74, stroke=p["shade"], sw=0.95))
    els.append(line(28, 76, 98, 50, stroke=p["shade"], sw=0.95))

    # Enlarged deformed senescent nucleus
    n_dash = "4 2" if mode == "nuclear_lamin_b1_loss" else None
    els.append(path(_organic_blob(62, 62, 18.5, 14.5, 10, 0.10, k * 0.9, 4), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, dash=n_dash))

    if mode == "flattened_sahf_sabgal":
        # SAHF (Senescence-Associated Heterochromatin Foci) dense clumps inside nucleus
        sahf = [(54, 59, 3.3), (66, 57, 3.6), (62, 68, 3.4), (71, 65, 2.8)]
        els.append(_batch_dots(sahf, fill=p["stroke"]))
        # Expanded SA-beta-gal+ lysosomes (blue-teal vesicles) packed in perinuclear cytoplasm
        for gx, gy, gr in [(36, 54, 4.6), (40, 74, 5.2), (88, 56, 5.0), (86, 74, 4.4), (54, 86, 4.2), (76, 42 + k * 0.8, 4.0)]:
            els.append(circle(gx, gy, gr, fill=p_gal["base"], stroke=p_gal["stroke"], sw=1.0))
    elif mode == "dna_damage_p53_p21":
        # Persistent nuclear gamma-H2AX / 53BP1 DNA damage foci (bright terracotta pips) + p53->p21 arrest bar
        foci = [(54, 57, 2.6), (66, 56, 2.6), (60, 67, 2.6), (70, 64, 2.4)]
        els.append(_batch_dots(foci, fill=acc["base"], stroke=acc["stroke"], sw=0.95))
        els.extend(_tbar(82, 62, 98, 62, acc["stroke"], sw=1.45))
        els.append(circle(36, 68, 5.5, fill=p_gal["tint"], stroke=p_gal["stroke"], sw=1.05))
    elif mode == "p16_rb_cell_cycle_arrest":
        # Broken cell-cycle ring arrested at G1/S by p16INK4a -> hypophosphorylated RB block
        els.append(circle(62, 62, 10.5, fill="none", stroke=acc["stroke"], sw=1.35, dash="5 3"))
        els.extend(_tbar(34, 62, 50, 62, acc["stroke"], sw=1.45))
        els.append(rect(22, 56, 12, 12, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(_batch_dots([(86, 54, 4.2), (88, 72, 4.2)], fill=p_gal["base"], stroke=p_gal["stroke"], sw=0.95))
    elif mode == "nuclear_lamin_b1_loss":
        # Blebbing nuclear envelope with missing Lamin B1 rim and extruding chromatin herniation
        els.append(circle(82, 52 + k * 1.4, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.15, dash="2 2"))
        els.append(_batch_dots([(58, 60, 3.0), (66, 66, 3.0), (82, 52 + k * 1.4, 2.5)], fill=p["stroke"]))
        els.append(circle(36, 66, 4.5, fill=p_gal["base"], stroke=p_gal["stroke"], sw=0.95))
        els.append(circle(44, 82, 4.0, fill=p_gal["base"], stroke=p_gal["stroke"], sw=0.95))
        els.append(circle(84, 78, 3.8, fill=p_gal["tint"], stroke=p_gal["stroke"], sw=0.95))
    else:  # cytoplasmic_ccf_cgas
        # Cytoplasmic chromatin fragments (CCF) budded out of nucleus activating cGAS -> STING -> IFN/SASP
        ccf = [(84, 52, 3.8), (88, 68, 3.4), (36, 52, 3.6)]
        els.append(_batch_dots(ccf, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(circle(86, 60, 10.5, fill="none", stroke=acc["stroke"], sw=1.1, dash="2 2"))
        els.extend(_arrow(78, 56, 84, 53, acc["stroke"], sw=1.15))
        els.append(_batch_dots([(40, 74, 4.4), (74, 84, 4.2)], fill=p_gal["base"], stroke=p_gal["stroke"], sw=0.95))
    return els


def render_sasp_paracrine_secretome(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 27: SASP cytokine waves, bystander paracrine senescence & NK/macrophage clearance."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "sasp_cytokine_burst":
        # Central senescent cell radiating concentric SASP secretome waves (IL-6, IL-1beta, CCL2, MMPs)
        els.append(path(_organic_blob(64, 64, 21, 17, 10, 0.14, k * 0.7, 3), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(64, 64, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Concentric secretory shockwave rings
        els.append(circle(64, 64, 28.0 + k * 0.9, fill="none", stroke=acc["shade"], sw=1.05, dash="4 3"))
        els.append(circle(64, 64, 39.5, fill="none", stroke=acc["base"], sw=0.95, dash="2 3"))
        # Radial secretory emission arrows (4 cardinal) + cytokine/MMP particles
        for ang in (0, 90, 180, 270):
            a = math.radians(ang + k * 14)
            els.append(line(64 + 21 * math.cos(a), 64 + 21 * math.sin(a), 64 + 34 * math.cos(a), 64 + 34 * math.sin(a), stroke=acc["shade"], sw=1.0))
        cyt = [(64 + (32 + (i % 2) * 8) * math.cos(math.radians(i * 45 + k * 14)), 64 + (32 + (i % 2) * 8) * math.sin(math.radians(i * 45 + k * 14)), 2.5) for i in range(8)]
        els.append(_batch_dots(cyt, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "paracrine_bystander_spread":
        # Primary senescent cell (left) inducing secondary bystander senescence in healthy neighbor (right)
        els.append(path(_organic_blob(36, 64, 18, 22, 10, 0.14, k * 0.6), fill=acc["tint"], stroke=acc["stroke"], sw=1.45))
        els.append(circle(36, 64, 6.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
        els.append(path(_organic_blob(92, 64, 17, 20, 10, 0.08, k * 0.6 + 1.0), fill=p["tint"], stroke=p["stroke"], sw=1.4, dash="4 2"))
        els.append(circle(92, 64, 5.8, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # Paracrine SASP cytokine wave arrows crossing gap
        els.extend(_arrow(56, 52, 73, 52, acc["stroke"], sw=1.25))
        els.extend(_arrow(56, 64, 73, 64, acc["stroke"], sw=1.35))
        els.extend(_arrow(56, 76, 73, 76, acc["stroke"], sw=1.25))
        els.append(_batch_dots([(64, 46 + (k % 3), 2.0), (64, 82 - (k % 3), 2.0)], fill=acc["base"]))
    elif mode in ("nk_immune_clearance", "immune_evasion_hla_e"):
        # Senescent target cell (left) interacting with NK cell (right) via NKG2D/MICA or blocked by HLA-E
        els.append(path(_organic_blob(40, 64, 20, 18, 10, 0.14, k * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(38, 64, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(92, 64, 16, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(94, 64, 7.5, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        if mode == "nk_immune_clearance":
            # Activating NKG2D engagement + perforin/granzyme killing arrow
            els.append(rect(59, 59, 10, 10, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.05))
            els.extend(_arrow(74, 64, 52, 64, acc["stroke"], sw=1.35))
            els.append(_batch_dots([(68, 52, 2.0), (68, 76, 2.0)], fill=acc["stroke"]))
        else:
            # Inhibitory HLA-E / NKG2A shield blocking NK lysis + checkpoint ligand markers
            els.append(path("M 66 44 Q 72 64 66 84", stroke=p["stroke"], sw=1.6))
            els.append(rect(59, 58, 6, 12, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0))
            els.extend(_tbar(78, 64, 68, 64, p["stroke"], sw=1.35))
    else:  # wound_healing_acute_sasp
        # Beneficial transient acute SASP PDGF-AA recruiting myofibroblast to close epithelial gap
        els.append(rect(18, 28, 34, 20, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        els.append(rect(76, 28, 34, 20, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        els.extend(_arrow(53, 38, 62, 38, p["stroke"], sw=1.25))
        els.extend(_arrow(75, 38, 66, 38, p["stroke"], sw=1.25))
        # Acute senescent fibroblast below secreting pro-repair PDGF-AA upward
        els.append(path(_organic_blob(64, 84, 24, 13, 10, 0.12, k * 0.8), fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(64, 84, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.extend(_arrow(64, 69, 64, 50, acc["stroke"], sw=1.3))
        els.append(_batch_dots([(54, 60, 2.1), (74, 60, 2.1)], fill=acc["base"]))
    return els


def render_senolytic_vs_senomorphic(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 28: Senolytic SCAP-targeted apoptosis vs senomorphic SASP suppression."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "senolytic_scap_apoptosis":
        # Senolytic drug capsule inhibiting BCL-2/BCL-xL -> apoptotic blebbing fragmentation of senescent cell
        els.append(rect(22, 22, 24, 11, rx=5.5, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(48, 30, 62, 44, acc["stroke"], sw=1.35))
        # Fragmenting apoptotic senescent cell (dashed broken rim + blebs)
        els.append(path(_organic_blob(68, 72, 24, 19, 12, 0.18, k * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.35, dash="5 3"))
        blebs = [(36, 78, 5.5), (96, 56, 5.8), (94, 86, 5.2), (52, 98, 4.8)]
        els.append(_batch_dots(blebs, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # MOMP mitochondrial cytochrome c release X
        els.extend(_mito_bean(68, 72, 11, 6.5, acc, n_cristae=2))
    elif mode == "senomorphic_sasp_block":
        # Senomorphic compound preserving intact senescent cell while T-bar blocking SASP wave release
        els.append(path(_organic_blob(56, 66, 26, 20, 10, 0.12, k * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(56, 66, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Senomorphic small-molecule hexagon entering & halting outgoing SASP arrows
        els.append(polygon(regular_polygon_pts(30, 30, 6.2, 6, rot_deg=k * 15), fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        els.extend(_arrow(36, 36, 48, 48, acc["stroke"], sw=1.2))
        els.extend(_tbar(84, 52, 104, 44, acc["stroke"], sw=1.35))
        els.extend(_tbar(86, 66, 106, 66, acc["stroke"], sw=1.35))
        els.extend(_tbar(84, 80, 104, 88, acc["stroke"], sw=1.35))
    elif mode == "upar_cart_senolytic":
        # uPAR-targeted CAR-T cell engaging surface uPAR receptor on senescent cell
        els.append(circle(34, 64, 15, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(34, 64, 8.0, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        # Y-shaped CAR scFv bridge + signaling CD3zeta intracellular tail
        els.append(path("M 49 64 L 62 64 M 62 64 L 68 57 M 62 64 L 68 71", stroke=acc["stroke"], sw=1.5))
        els.append(line(42, 64, 49, 64, stroke=acc["shade"], sw=1.2))
        els.append(_batch_dots([(63, 52, 1.9), (63, 76, 1.9)], fill=acc["base"]))
        # Senescent cell expressing uPAR dome on right
        els.append(path(_organic_blob(90, 64, 18, 22, 10, 0.14, k * 0.7), fill=p["tint"], stroke=p["stroke"], sw=1.4, dash="4 2"))
        els.append(circle(72, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(92, 64, 6.2, fill=p["shade"], stroke="none"))
    elif mode == "gal_prodrug_activation":
        # Galactose-caged senolytic prodrug cleaved selectively by lysosomal SA-beta-gal
        els.append(circle(64, 64, 35, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(circle(64, 64, 30, fill="none", stroke=p["shade"], sw=0.95, dash="4 3"))
        # Intact caged prodrug (left) -> enzymatic scissor cleavage -> active free senolytic (right)
        els.append(polygon(regular_polygon_pts(44, 64, 6.5, 6, rot_deg=k * 12), fill=PALETTES["sage_teal"]["base"], stroke=p["stroke"], sw=1.1))
        els.append(rect(51, 59, 8, 10, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.extend(_arrow(62, 64, 76, 64, acc["stroke"], sw=1.3))
        els.append(rect(80, 58, 10, 12, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.append(circle(64, 36 + k * 1.8, 5.5, fill=PALETTES["sage_teal"]["tint"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.15))
        els.append(line(64, 43 + k * 1.4, 64, 57, stroke=PALETTES["sage_teal"]["stroke"], sw=1.05, dash="2 2"))
    else:  # tissue_rejuvenation_clear
        # Before/after tissue mosaic: left panel burdened with senescent cells -> arrow -> right clean rejuvenated tissue
        els.append(rect(18, 28, 36, 72, rx=6, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        for sx, sy, sr in [(30, 44 + k * 0.8, 5.8), (44, 64 - k * 0.8, 6.2), (32, 84, 5.6)]:
            els.append(circle(sx, sy, sr, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.extend(_arrow(57, 64, 71, 64, p["stroke"], sw=1.45))
        els.append(rect(74, 28, 36, 72, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(_batch_dots([(86, 44, 5.2), (98, 44, 5.2), (86, 64, 5.2), (98, 64, 5.2), (86, 84, 5.2), (98, 84, 5.2)], fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(circle(64, 42 + k * 2.0, 3.8, fill=p["base"], stroke=p["stroke"], sw=0.95))
    return els


def render_telomere_shelterin_attrition(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 29: Telomere T-loop/D-loop Shelterin complex, attrition, telomerase & DDR crisis."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "tloop_shelterin_capped":
        # Linear dsDNA telomeric repeats curving into a protective T-loop bound by 6-subunit Shelterin
        els.extend(bdna_helix(18, 64, 58, 64, 5.2, 1.8 + 0.1 * k, p, phase0_deg=k * 18, sw=1.3))
        # Protective circular T-loop + D-loop invasion at right
        els.append(circle(82, 64, 22.0, fill="none", stroke=p["stroke"], sw=1.55))
        els.append(circle(82, 64, 18.0, fill="none", stroke=p["base"], sw=1.1, dash="4 2"))
        # 6 Shelterin subunit beads (TRF1, TRF2, RAP1, TIN2, TPP1, POT1) capping the T-loop junction
        shelt = [
            (60, 56, 3.8), (60, 72, 3.8), (74, 44, 3.8),
            (92, 46, 3.8), (94, 82, 3.8), (74, 84, 3.8),
        ]
        els.append(_batch_dots(shelt, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(circle(82, 64, 5.5, fill=acc["tint"], stroke=acc["stroke"], sw=0.95, dash="2 2"))
    elif mode == "progressive_attrition":
        # Stacked X-chromosome arms showing progressive telomere cap shortening across replicative divisions
        lengths = [78, 62, 46, 30]
        for i, L in enumerate(lengths):
            yy = 26 + i * 24
            x0 = 20.0
            els.append(rect(x0, yy - 4.5, L, 9, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
            # Terminal TTAGGG telomere cap shrinking from right
            cap_w = max(4.0, 18.0 - i * 4.5)
            els.append(rect(x0 + L - cap_w, yy - 4.5, cap_w, 9, rx=3.5, fill=acc["base"] if i < 3 else acc["tint"], stroke=acc["stroke"], sw=1.15))
            if i == 3:
                # Critical Hayflick limit uncapped alarm dot
                els.append(circle(x0 + L + 8 + k * 2.2, yy, 4.0, fill=acc["stroke"], stroke="none"))
        els.extend(_arrow(102, 26, 102, 98, p["shade"], sw=1.25))
    elif mode == "telomerase_tert_extend":
        # Telomerase ribonucleoprotein (TERT reverse transcriptase + TERC RNA template) extending 3' G-overhang
        els.extend(bdna_helix(18, 66, 62, 66, 5.0, 1.8, p, sw=1.25))
        # 3' single-strand G-rich overhang extending right
        els.append(line(62, 71, 106, 71, stroke=p["stroke"], sw=1.55))
        # TERT catalytic globe + TERC RNA template arc
        els.append(path(_organic_blob(80, 54, 18, 15, 10, 0.1, k * 0.7), fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(path("M 66 58 Q 80 48 94 58", stroke=acc["stroke"], sw=1.45))
        # Newly added telomeric repeat blocks
        for i in range(4):
            els.append(line(70 + i * 7, 71, 70 + i * 7, 65, stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(68, 86, 100, 86, acc["stroke"], sw=1.25))
    elif mode == "uncapped_ddr_crisis":
        # Uncapped linear telomere end triggering ATM/ATR DNA damage response + end-to-end chromosome fusion
        els.extend(bdna_helix(18, 48, 56, 48, 4.8, 1.4 + k * 0.08, p, phase0_deg=k * 16, sw=1.25))
        els.extend(bdna_helix(72, 48, 110, 48, 4.8, 1.4 + k * 0.08, acc, phase0_deg=k * 16, sw=1.25))
        # Uncapped break spark & dicentric bridge below
        els.append(circle(64, 48, 5.6 + k * 0.35, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.extend(_arrow(64, 56, 64, 74, acc["stroke"], sw=1.3))
        els.append(rect(24, 80, 80, 14, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(44, 87, 3.8, fill=p["shade"], stroke="none"))
        els.append(circle(84, 87, 3.8, fill=acc["base"], stroke="none"))
        els.append(line(64, 78, 64, 96, stroke=acc["stroke"], sw=1.4, dash="2 2"))
    else:  # alt_recombination_telomere
        # Alternative Lengthening of Telomeres (ALT): APB nuclear body with extrachromosomal C-circles
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.4, dash="5 2"))
        els.extend(bdna_helix(36, 60, 92, 60, 4.5, 1.9 + k * 0.08, p, phase0_deg=k * 14, sw=1.2))
        els.extend(bdna_helix(36, 74, 92, 74, 4.5, 1.9 + k * 0.08, acc, phase0_deg=k * 14, sw=1.2))
        # Extrachromosomal telomeric C-circles
        for cx, cy, r in [(48, 42, 6.2), (80, 42, 5.4), (64, 90, 5.8)]:
            els.append(circle(cx, cy, r, fill="none", stroke=acc["stroke"], sw=1.35))
        els.extend(_arrow(64, 64, 64, 71, acc["stroke"], sw=1.2))
    return els


def render_epigenetic_aging_clock(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 30: Epigenetic DNA methylation CpG tracks, biological clock gauge & OSKM reprogramming."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "cpg_methylation_drift":
        # Top youthful sharp CpG track vs bottom aged eroded/drifted CpG methylation lollipop track
        for row_idx, yy in enumerate((42.0, 86.0)):
            els.append(line(18, yy, 110, yy, stroke=p["stroke"], sw=1.45))
            n_cpg = 9
            stems = []
            meth_pts, unmeth_pts = [], []
            for i in range(n_cpg):
                cx = 24.0 + i * 10.0
                h = 11.5 + ((i + k) % 3) * 2.4 + (0.6 * k if i == k else 0.0)
                stems.append(f"M {fmt(cx)} {fmt(yy)} L {fmt(cx)} {fmt(yy - h)}")
                is_meth = (i < 4) if row_idx == 0 else ((i + k) % 2 == 0)
                if is_meth:
                    meth_pts.append((cx, yy - h, 3.0))
                else:
                    unmeth_pts.append((cx, yy - h, 3.0))
            els.append(path(" ".join(stems), stroke=p["shade"], sw=1.0))
            if meth_pts:
                els.append(_batch_dots(meth_pts, fill=acc["base"] if row_idx == 1 else p["base"], stroke=p["stroke"], sw=0.95))
            if unmeth_pts:
                els.append(_batch_dots(unmeth_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))
        els.extend(_arrow(64, 49, 64, 65, acc["stroke"], sw=1.25))
    elif mode == "bio_vs_chrono_clock":
        # Circular Horvath/GrimAge/DunedinPACE epigenetic clock dial with dual hands (chronological vs biological)
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(circle(64, 64, 31, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, dash="3 3"))
        els.append(circle(64, 64, 18, fill="none", stroke=p["tint"], sw=0.95))
        # 12 CpG clock tick pips
        ticks = [(64 + 34.5 * math.cos(math.radians(i * 30)), 64 + 34.5 * math.sin(math.radians(i * 30)), 1.6) for i in range(12)]
        els.append(_batch_dots(ticks, fill=p["stroke"]))
        # Chronological hand (solid) & Biological age acceleration/deceleration hand (accent)
        ang_c = math.radians(-60.0 + k * 14.0)
        ang_b = math.radians(-10.0 + k * 24.0)
        els.append(line(64, 64, 64 + 23 * math.cos(ang_c), 64 + 23 * math.sin(ang_c), stroke=p["stroke"], sw=1.6))
        els.append(line(64, 64, 64 + 27 * math.cos(ang_b), 64 + 27 * math.sin(ang_b), stroke=acc["stroke"], sw=1.45))
        els.append(circle(64, 64, 4.0, fill=acc["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(64 + 27 * math.cos(ang_b), 64 + 27 * math.sin(ang_b), 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "heterochromatin_loss":
        # Youthful compact nucleosome bead stack (left) unwinding into decondensed aged chromatin (right)
        for i in range(4):
            els.append(circle(32 + (i % 2) * 11, 36 + i * 16, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Right loose unwound beads-on-a-string with retrotransposon activation wave
        els.append(path(_wavy_path(68, 30, 102, 98, 7.0, 2.0, k * 0.5), stroke=acc["stroke"], sw=1.25))
        els.append(_batch_dots([(74, 38, 4.8), (94, 58, 4.8), (78, 82, 4.8)], fill=acc["tint"], stroke=acc["stroke"], sw=1.1))
        els.extend(_arrow(48, 64, 66, 64, acc["stroke"], sw=1.35))
    elif mode == "oskm_partial_reprogram":
        # Cyclic epigenetic rejuvenation arc (4 Yamanaka OSKM factor orbs rewinding clock counterclockwise)
        els.append(circle(64, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(64, 64, 6.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0))
        els.extend(_curved_arrow(92, 44, 64, 16, 36, 44, acc["stroke"], sw=1.4))
        els.extend(_curved_arrow(36, 84, 64, 112, 92, 84, p["stroke"], sw=1.3, dash="3 2"))
        # 4 individual OSKM factor beads around inner ring
        for i in range(4):
            oa = math.radians(45 + i * 90 + k * 12)
            els.append(circle(64 + 14 * math.cos(oa), 64 + 14 * math.sin(oa), 4.4, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
    else:  # histone_acetylation_shift
        # Octamer nucleosome core cylinder wrapped by DNA with protruding H3/H4 histone tails & PTM marks
        els.append(ellipse(64, 66, 22, 17, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(path("M 42 60 Q 64 46 86 60 M 42 72 Q 64 86 86 72", stroke=p["stroke"], sw=1.55))
        # Protruding histone tails carrying acetyl/methyl marks (varying tail reach cleanly with k)
        tails = [(46, 52, 26 + k * 1.2, 34), (82, 52, 102 - k * 1.2, 34), (46, 80, 26 + k * 1.0, 96), (82, 80, 102 - k * 1.0, 96)]
        for i, (x1, y1, x2, y2) in enumerate(tails):
            els.append(path(f"M {x1} {y1} Q {fmt(0.5 * (x1 + x2))} {fmt(y1 - 6 if i < 2 else y1 + 6)} {fmt(x2)} {fmt(y2)}", stroke=p["shade"], sw=1.2))
            cp = acc if (i + k) % 2 == 0 else p
            els.append(circle(x2, y2, 4.2, fill=cp["base"], stroke=cp["stroke"], sw=1.05))
    return els


def render_parabiosis_plasma_exchange(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 31: Heterochronic parabiosis anastomosis, neutral plasma exchange & young EVs."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode in ("heterochronic_anastomosis", "isochronic_control"):
        # Two schematic paired host silhouettes (Young left, Aged right) joined by vascular anastomosis bridge
        right_pal = p if mode == "isochronic_control" else acc
        els.append(rect(20, 30, 28, 68, rx=13, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(rect(80, 30, 28, 68, rx=13, fill=right_pal["tint"], stroke=right_pal["stroke"], sw=1.45))
        # Vascular anastomosis bridge channels
        els.append(rect(46, 48, 36, 10, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(rect(46, 70, 36, 10, rx=4, fill=right_pal["base"], stroke=right_pal["stroke"], sw=1.2))
        # Bidirectional exchange arrows
        els.extend(_arrow(50, 53, 76, 53, WHITE_LUMEN, sw=1.25))
        els.extend(_arrow(78, 75, 52, 75, WHITE_LUMEN, sw=1.25))
        # Systemic factor dots inside each host (distinct symmetry for isochronic control vs asymmetric age gradient)
        els.append(_batch_dots([(34, 42 + k * 1.4, 3.0), (34, 86 - k * 1.4, 3.0)], fill=p["base"], stroke=p["stroke"], sw=0.9))
        if mode == "isochronic_control":
            els.append(_batch_dots([(94, 42 + k * 1.4, 3.0), (94, 86 - k * 1.4, 3.0)], fill=right_pal["base"], stroke=right_pal["stroke"], sw=0.9))
            els.append(line(58, 64, 70, 64, stroke=p["shade"], sw=1.1, dash="2 2"))
        else:
            els.append(_batch_dots([(94, 42 + k * 1.4, 3.6), (94, 64, 2.8), (94, 86 - k * 1.4, 3.6)], fill=right_pal["base"], stroke=right_pal["stroke"], sw=0.9))
    elif mode == "plasma_exchange_dilution":
        # Therapeutic neutral blood exchange (NBE): aged pro-inflammatory plasma filtered & replaced with saline/albumin
        els.append(rect(20, 34, 26, 60, rx=6, fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.append(rect(82, 34, 26, 60, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # Central apheresis filter diamond
        els.append(polygon([(64, 44), (76, 64), (64, 84), (52, 64)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        els.extend(_arrow(47, 52, 56, 52, acc["stroke"], sw=1.25))
        els.extend(_arrow(72, 76, 81, 76, p["stroke"], sw=1.25))
        # Dense pro-aging factors left vs diluted clean right
        els.append(_batch_dots([(28 + (i % 2) * 10, 42 + (i // 2) * 12 + k * 1.2, 2.5) for i in range(6)], fill=acc["base"]))
        els.append(_batch_dots([(95, 52 + k * 1.2, 2.2), (95, 78 - k * 1.2, 2.2)], fill=p["base"]))
    elif mode == "young_ev_rejuvenation":
        # Young stem-cell extracellular vesicles (exosomes) carrying miRNA/NAMPT fusing into aged recipient cell
        els.append(circle(34, 64, 15, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(34, 64, 5.5, fill=p["base"], stroke="none"))
        els.append(circle(92, 64, 18, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(92, 64, 7.0, fill=acc["base"], stroke="none"))
        # Exosome vesicles streaming across with internal cargo dots
        for i in range(3):
            ex, ey = 54 + i * 8 + k * 0.8, 49 + ((i + k) % 3) * 9 + k * 0.7
            els.append(circle(ex, ey, 4.6, fill=p["tint"], stroke=p["stroke"], sw=1.1))
            els.append(circle(ex, ey, 1.8, fill=p["stroke"], stroke="none"))
        els.extend(_curved_arrow(48, 44, 64, 30, 80, 44, p["stroke"], sw=1.25))
    else:  # blood_brain_barrier_aging
        # Aged leaky BBB endothelium allowing pro-aging plasma proteins (VCAM1/beta2M) to activate microglia
        els.append(rect(18, 22, 92, 20, rx=5, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        for i in range(3):
            els.append(rect(20 + i * 31, 48, 24, 10, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.extend(_arrow(48, 36, 48, 72, acc["stroke"], sw=1.25, dash="3 2"))
        els.extend(_arrow(79, 36, 79, 72, acc["stroke"], sw=1.25, dash="3 2"))
        # Reactive microglial star in brain parenchyma below
        pts = [(64 + (16 if i % 2 == 0 else 7) * math.cos(math.radians(i * 36 + k * 10)), 88 + (14 if i % 2 == 0 else 6) * math.sin(math.radians(i * 36 + k * 10))) for i in range(10)]
        els.append(polygon(pts, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
    return els


def render_stem_cell_niche_exhaustion(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 32: Adult stem cell niche aging, asymmetric division, CHIP myeloid bias & crypt/satellite."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "asymmetric_youthful_niche":
        # Intact niche cradle at base -> stem cell dividing asymmetrically into 1 self-renewing SC + 1 progenitor
        els.append(path("M 26 92 Q 64 108 102 92 L 102 103 Q 64 112 26 103 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
        els.append(circle(64, 76, 13.5, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.extend(_arrow(56, 62, 42, 42, p["stroke"], sw=1.3))
        els.extend(_arrow(72, 62, 86, 42, acc["stroke"], sw=1.3))
        els.append(circle(38, 29 + k * 1.4, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(circle(90, 29 + k * 1.4, 10.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        els.append(circle(90, 29 + k * 1.4, 4.2, fill=acc["base"], stroke="none"))
    elif mode == "aged_myeloid_bias_chip":
        # Clonal hematopoiesis (CHIP): dominant mutated HSC clone expanding myeloid progeny at expense of lymphoid
        els.append(circle(32, 64, 14, fill=acc["base"], stroke=acc["stroke"], sw=1.45))
        els.append(circle(32, 64, 5.2, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.0))
        # Thick expansion to myeloid cluster (top-right) vs dwindled lymphoid (bottom-right)
        els.extend(_arrow(48, 56, 74, 38, acc["stroke"], sw=1.5))
        els.extend(_arrow(48, 74, 74, 88, p["shade"], sw=1.0, dash="3 2"))
        myel = [(84, 30, 6.2), (100, 36, 6.2), (86, 46, 6.2), (100, 50 + k * 1.4, 5.8)]
        els.append(_batch_dots(myel, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
        els.append(circle(88, 92, 6.0, fill=p["tint"], stroke=p["shade"], sw=1.1, dash="2 2"))
    elif mode == "muscle_satellite_exhaust":
        # Myofiber basal lamina hosting quiescent Pax7+ satellite cell (reduced/senescent in aging)
        els.append(rect(18, 48, 92, 34, rx=8, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
        for i in range(4):
            els.append(line(32 + i * 20, 50, 32 + i * 20, 80, stroke=p["shade"], sw=0.95))
        # Basal lamina roof arching over satellite cell pocket
        els.append(path("M 22 44 Q 64 26 106 44", stroke=p["stroke"], sw=1.35))
        els.append(ellipse(64, 41, 12.2 + k * 0.5, 6.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.append(circle(64, 41, 2.8 + k * 0.35, fill=acc["base"], stroke="none"))
        els.extend(_arrow(64, 24, 64, 33, acc["stroke"], sw=1.2, dash="2 2"))
    elif mode == "intestinal_crypt_aging":
        # U-shaped intestinal crypt with alternating Lgr5+ stem cells and Paneth niche cells at base
        els.append(path("M 30 22 L 30 78 C 30 106 98 106 98 78 L 98 22", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.5))
        els.append(path("M 46 22 L 46 74 C 46 88 82 88 82 74 L 82 22", fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15))
        # Alternating Paneth (accent) and Lgr5+ stem cells (primary) lining crypt base
        base_pts = [
            (40, 84, True), (51, 93, False), (64, 96, True), (77, 93, False), (88, 84, True)
        ]
        for i, (bx, by, is_sc) in enumerate(base_pts):
            cp = p if (is_sc ^ (k % 2 == 1 and i == 2)) else acc
            els.append(circle(bx, by, 4.4 + (0.6 if i == k else 0.0), fill=cp["base"], stroke=cp["stroke"], sw=1.0))
        els.extend(_arrow(38, 66, 38, 36, p["stroke"], sw=1.2))
        els.extend(_arrow(90, 66, 90, 36, p["stroke"], sw=1.2))
    else:  # senescent_niche_stiff
        # Stiffened cross-linked ECM matrix compressing stem cell with YAP/TAZ mechano-stress arrows
        for i in range(4):
            els.append(line(20, 26 + i * 24, 108, 26 + i * 24, stroke=acc["shade"], sw=1.15))
            els.append(line(26 + i * 24, 20, 26 + i * 24, 108, stroke=acc["shade"], sw=1.15))
        els.append(circle(64, 64, 17, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(circle(64, 64, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        for ang in (0, 90, 180, 270):
            a = math.radians(ang + k * 8)
            els.extend(_arrow(64 + 34 * math.cos(a), 64 + 34 * math.sin(a), 64 + 21 * math.cos(a), 64 + 21 * math.sin(a), acc["stroke"], sw=1.25))
    return els


def render_inflammaging_hallmarks_wheel(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 33: 12 Hallmarks of Aging wheel, inflammaging trajectory & healthspan vs lifespan."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_3 = PALETTES["sage_teal"] if cfg["palette"] != "sage_teal" else PALETTES["dusty_plum"]
    els: List[str] = []

    if mode in ("twelve_hallmarks_ring", "primary_antag_integrative"):
        # 12-sector concentric wheel representing the 12 Hallmarks of Aging (Lopez-Otin 2023)
        els.append(circle(64, 64, 41, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(64, 64, 27, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.05))
        els.append(circle(64, 64, 13, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
        els.append(circle(64, 64, 5.2, fill=acc["tint"], stroke=acc["stroke"], sw=0.95))
        rot0 = k * 7.5 + (0.0 if mode == "twelve_hallmarks_ring" else 3.75)
        spokes = []
        primary_pts, antag_pts, integ_pts = [], [], []
        for i in range(12):
            a = math.radians(rot0 + i * 30.0)
            spokes.append(f"M {fmt(64 + 13.5 * math.cos(a))} {fmt(64 + 13.5 * math.sin(a))} L {fmt(64 + 40.5 * math.cos(a))} {fmt(64 + 40.5 * math.sin(a))}")
            am = math.radians(rot0 + (i + 0.5) * 30.0)
            if i < 5:
                primary_pts.append((64 + 34.0 * math.cos(am), 64 + 34.0 * math.sin(am), 3.1))
            elif i < 8:
                antag_pts.append((64 + 34.0 * math.cos(am), 64 + 34.0 * math.sin(am), 3.1))
            else:
                integ_pts.append((64 + 34.0 * math.cos(am), 64 + 34.0 * math.sin(am), 3.1))
        els.append(path(" ".join(spokes), stroke=p["shade"], sw=0.9))
        els.append(_batch_dots(primary_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(_batch_dots(antag_pts, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        els.append(_batch_dots(integ_pts, fill=p_3["base"], stroke=p_3["stroke"], sw=0.85))
        if mode == "primary_antag_integrative":
            # Hierarchical 3-tier causal arc linking Primary -> Antagonistic -> Integrative rings
            els.append(circle(64, 64, 20.0, fill="none", stroke=acc["stroke"], sw=1.1, dash="4 2"))
    elif mode == "inflammaging_trajectory":
        # Rising exponential chronic sterile inflammation (IL-6/CRP/TNF) curve with age
        els.append(line(20, 100, 108, 100, stroke=p["stroke"], sw=1.25))
        els.append(line(20, 22, 20, 100, stroke=p["stroke"], sw=1.25))
        els.append(line(20, 62, 108, 62, stroke=p["tint"], sw=0.95, dash="2 3"))
        els.append(line(64, 22, 64, 100, stroke=p["tint"], sw=0.95, dash="2 3"))
        els.append(path(f"M 22 94 C 52 92 76 {fmt(74 - k * 2.2)} 104 28", stroke=acc["stroke"], sw=1.6))
        els.append(path("M 22 96 C 58 95 80 88 104 72", stroke=p["base"], sw=1.2, dash="3 2"))
        els.append(circle(104, 28, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        # Rising inflammatory cytokine burst dots above curve
        els.append(_batch_dots([(74, 56, 2.5), (86, 42, 3.0), (96, 30, 3.4), (102, 46, 2.4)], fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "healthspan_vs_lifespan":
        # Survival / compression-of-morbidity Kaplan-Meier squaring curves
        els.append(line(20, 100, 108, 100, stroke=p["stroke"], sw=1.25))
        els.append(line(20, 22, 20, 100, stroke=p["stroke"], sw=1.25))
        els.append(line(20, 64, 108, 64, stroke=p["tint"], sw=0.95, dash="2 3"))
        # Baseline decaying curve (dashed) vs squared extended healthspan curve (solid)
        els.append(path("M 22 30 C 46 32 64 56 88 98", stroke=p["shade"], sw=1.2, dash="3 3"))
        els.append(path(f"M 22 30 L {fmt(64 + k * 2.2)} 30 C 86 30 94 56 104 98", stroke=acc["stroke"], sw=1.6))
        els.append(circle(64 + k * 2.2, 30, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_arrow(56, 54, 78, 42, acc["stroke"], sw=1.25))
    else:  # geroprotector_intervention
        # Shield emblem intercepting aging stress arrows to preserve cellular homeostasis
        els.append(path("M 64 22 L 96 34 L 92 72 C 90 90 76 102 64 108 C 52 102 38 90 36 72 L 32 34 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(64, 62, 12.0 + k * 0.9, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
        els.append(circle(64, 62, 5.2, fill=acc["base"], stroke="none"))
        els.append(line(64, 30, 64, 44, stroke=p["shade"], sw=1.0))
        els.extend(_tbar(18, 48, 31, 52, acc["stroke"], sw=1.25))
        els.extend(_tbar(110, 48, 97, 52, acc["stroke"], sw=1.25))
    return els


# =============================================================================
# PILLAR VI: NUTRIENT SENSING, AUTOPHAGY, PROTEOSTASIS & CIRCADIAN (34–40)
# =============================================================================

def render_mtorc1_ampk_lysosome_switch(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 34: mTORC1 / AMPK / Ragulator-Rag lysosomal nutrient-sensing switch."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Curved lysosomal membrane bilayer at lower half
    els.extend(lipid_bilayer(18, 110, 74, 6.5, p, curve=-10.0, head_r=1.7, gap_ranges=[(50, 78)], max_heads_per_leaflet=14))
    # v-ATPase + Ragulator dock embedded in lysosomal membrane
    els.append(rect(56, 62, 16, 16, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
    # RagA/B - RagC/D GTPase heterodimer sitting on Ragulator
    els.append(circle(57, 52, 5.8, fill=p["tint"], stroke=p["stroke"], sw=1.15))
    els.append(circle(71, 52, 5.8, fill=p["tint"], stroke=p["stroke"], sw=1.15))

    if mode == "fed_mtorc1_lysosome_on" or mode == "ragulator_amino_acid_sense":
        # Active dimeric mTORC1-Raptor docked atop Rag heterodimer + Rheb-GTP activator
        els.append(ellipse(64, 34, 21, 10, fill=acc["tint"], stroke=acc["stroke"], sw=1.45))
        els.append(circle(53, 34, 4.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        els.append(circle(75, 34, 4.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
        # Rheb-GTP on right
        els.append(circle(92, 54, 6.2, fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        els.extend(_arrow(86, 48, 80, 41, acc["stroke"], sw=1.2))
        if mode == "ragulator_amino_acid_sense":
            # Sestrin2/CASTOR1 cytosolic amino-acid sensor dome feeding GATOR2 -> Ragulator
            els.append(polygon(regular_polygon_pts(32, 52, 7.2, 6, rot_deg=k * 12), fill=p["base"], stroke=p["stroke"], sw=1.1))
            els.extend(_arrow(40, 52, 50, 52, p["stroke"], sw=1.2))
        # Amino acids inside lysosomal lumen
        aa = [(53 + i * 5.2 + k * 0.9, 91 + ((i + k) % 3) * 2.4, 2.0) for i in range(4)]
        els.append(_batch_dots(aa, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Downstream anabolic S6K1 activation (left) & ULK1 autophagy inhibition (right)
        els.extend(_arrow(44, 30, 26, 22, acc["stroke"], sw=1.25))
        els.extend(_tbar(84, 30, 102, 22, p["stroke"], sw=1.25))
    elif mode == "fasted_ampk_switch_on":
        # Energy stress: LKB1-AMPK heterotrimer (left) inhibits mTORC1 & activates ULK1 autophagy (top-right)
        els.append(polygon(regular_polygon_pts(32, 34, 11.5, 6, rot_deg=k * 10), fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(ellipse(76, 36, 15, 8.5, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.15, dash="3 2"))
        els.extend(_tbar(45, 35, 59, 36, acc["stroke"], sw=1.4))
        els.extend(_curved_arrow(36, 22, 64, 16, 94, 24, p["stroke"], sw=1.3))
        els.append(circle(100, 28, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    elif mode == "rapamycin_fkbp12_block":
        # Rapamycin-FKBP12 allosteric wedge slotted directly into mTORC1 FRB domain
        els.append(ellipse(64, 36, 20, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(polygon([(64, 17 + k * 0.8), (72, 24 + k * 0.8), (64, 31 + k * 0.8), (56, 24 + k * 0.8)], fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.extend(_tbar(64, 33, 64, 42, acc["stroke"], sw=1.4))
        els.append(circle(32 + k * 2.2, 94, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, dash="2 2"))
    else:  # tsc_rheb_gtpase_toggle
        # TSC1/TSC2 GAP complex converting Rheb-GTP -> Rheb-GDP
        els.append(rect(24, 24, 26, 14, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(circle(74, 30, 7.4 + k * 0.4, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.append(circle(98, 30, 7.2, fill=p["tint"], stroke=p["shade"], sw=1.15, dash="3 2"))
        els.extend(_tbar(52, 30, 64, 30, p["stroke"], sw=1.3))
        els.extend(_arrow(83, 30, 89, 30, acc["stroke"], sw=1.2))
    return els


def render_sirtuin_nad_salvage_cycle(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 35: NAD+ NAMPT salvage cycle, sirtuin deacetylation & CD38/PARP1 NAD+ drain."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    # Core salvage cycle 3 nodes: NAD+ (top), NAM (bottom-right), NMN (bottom-left)
    r_hub = 12.0 if mode != "cd38_parp_nad_drain" else 9.0
    els.append(circle(64, 30, r_hub, fill=p["base"], stroke=p["stroke"], sw=1.45))
    els.append(circle(94, 82, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
    els.append(circle(34, 82, 10.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.3))
    # Cycle arrows: NAD+ -> NAM -> NMN -> NAD+
    els.extend(_curved_arrow(76, 36, 94, 50, 94, 70, p["stroke"], sw=1.3))
    els.extend(_arrow(82, 82, 46, 82, acc["stroke"], sw=1.35))
    els.extend(_curved_arrow(34, 70, 34, 50, 52, 36, p["stroke"], sw=1.3))

    if mode == "nampt_nad_salvage":
        # Central NAMPT rate-limiting enzyme diamond catalyzing NAM -> NMN
        els.append(polygon([(64, 73), (72, 82), (64, 91), (56, 82)], fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(circle(64, 58, 5.6 + k * 0.65, fill=p["tint"], stroke=p["shade"], sw=1.1, dash="2 2"))
    elif mode == "sirt1_deacetylation":
        # SIRT1 removing acetyl group from PGC-1alpha/histone substrate at right-top
        els.append(rect(86, 22, 22, 16, rx=4, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(77, 30, 85, 30, p["stroke"], sw=1.2))
        els.append(circle(64, 58, 6.8 + k * 0.55, fill=acc["tint"], stroke=acc["stroke"], sw=1.2))
        els.append(_batch_dots([(58, 55 + k * 0.8, 1.8), (70, 61 - k * 0.8, 1.8)], fill=acc["stroke"]))
    elif mode == "cd38_parp_nad_drain":
        # Age-elevated CD38 / PARP1 siphoning NAD+ away down a steep drain arrow
        els.append(rect(52, 54, 24, 12, rx=3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3))
        els.extend(_arrow(64, 41, 64, 52, acc["stroke"], sw=1.5))
        els.extend(_arrow(64, 67, 64, 100, acc["stroke"], sw=1.5))
        els.append(_batch_dots([(54 + k * 1.1, 104, 2.2), (64, 106, 2.2), (74 - k * 1.1, 104, 2.2)], fill=acc["base"]))
    elif mode == "mitochondrial_sirt3":
        # Mitochondrion nestled inside cycle fueled by NAD+/SIRT3 deacetylation
        els.extend(_mito_bean(64, 62, 15.0 + k * 0.5, 9.5, acc, n_cristae=3 + (k % 2)))
    else:  # nad_precursor_boost
        # NR / NMN exogenous precursor supplementation feeding into bottom-left NMN node
        els.append(polygon(regular_polygon_pts(22, 104, 5.5, 6, rot_deg=k * 12), fill=acc["base"], stroke=acc["stroke"], sw=1.15))
        els.extend(_arrow(26, 98, 31, 93, acc["stroke"], sw=1.3))
        els.append(circle(64, 30, 15.0, fill="none", stroke=acc["stroke"], sw=1.15, dash="3 2"))
    return els


def render_macroautophagy_flux_stages(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 36: Macroautophagy flux (phagophore -> autophagosome -> autolysosome)."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_lys = PALETTES["dusty_plum"] if cfg["palette"] != "dusty_plum" else PALETTES["terracotta"]
    els: List[str] = []

    if mode == "phagophore_nucleation":
        # C-shaped double-membrane isolation phagophore crescent studded with LC3-II engulfing p62+ cargo
        els.append(path("M 86 38 A 30 30 0 1 0 86 90", fill="none", stroke=p["stroke"], sw=1.65))
        els.append(path("M 81 43 A 23 23 0 1 0 81 85", fill="none", stroke=p["base"], sw=1.35))
        # Individual LC3-II lipidated pips decorating phagophore rim
        for a in (90, 135, 180, 225, 270):
            els.append(circle(64 + 30 * math.cos(math.radians(a)), 64 + 30 * math.sin(math.radians(a)), 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Damaged cargo / protein aggregate being captured via p62 bridge
        els.append(path(_organic_blob(76, 64, 11, 9, 8, 0.18, k * 0.8), fill=acc["tint"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(96, 64, 88, 64, acc["stroke"], sw=1.25))
    elif mode == "autophagosome_closure":
        # Sealed concentric double-membrane autophagosome containing sequestered organelle & aggregate cargo
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(circle(64, 64, 27, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.25))
        # LC3-II markers around inner & outer membranes
        lc3 = [(64 + 34 * math.cos(math.radians(i * 60 + k * 12)), 64 + 34 * math.sin(math.radians(i * 60 + k * 12)), 2.4) for i in range(6)]
        els.append(_batch_dots(lc3, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
        # Engulfed mitochondrion + p62 cargo aggregate inside lumen
        els.extend(_mito_bean(58, 58, 11, 6.5, acc, n_cristae=2))
        els.append(circle(74, 74, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.05))
        els.append(circle(74, 74, 2.4, fill=acc["base"], stroke="none"))
    elif mode == "autolysosome_fusion":
        # Peanut/figure-8 fusion of autophagosome (left) with acidic cathepsin-rich lysosome (right)
        els.append(path("M 42 40 C 22 40 22 88 42 88 C 56 88 60 76 68 76 C 76 76 80 86 92 86 C 110 86 110 42 92 42 C 80 42 76 52 68 52 C 60 52 56 40 42 40 Z", fill=p_lys["tint"], stroke=p_lys["stroke"], sw=1.45))
        # Dissolving dashed inner membrane & individual acidic cathepsin hydrolase granules + SNARE tether
        els.append(circle(44, 64, 15, fill="none", stroke=p["stroke"], sw=1.1, dash="3 3"))
        for hx, hy, hr in [(86, 56, 3.0), (96, 64, 3.0), (88, 74, 3.0), (66, 61 + k * 1.4, 2.6)]:
            els.append(circle(hx, hy, hr, fill=p_lys["base"], stroke=p_lys["stroke"], sw=0.9))
        els.extend(_arrow(78, 64, 56, 64, p_lys["stroke"], sw=1.25))
    elif mode == "full_flux_pipeline":
        # Horizontal 3-stage pipeline: Phagophore (left) -> Autophagosome (mid) -> Autolysosome (right)
        els.append(path("M 36 52 A 13 13 0 1 0 36 76", fill="none", stroke=p["stroke"], sw=1.5))
        els.append(circle(32, 64, 4.2, fill=acc["base"], stroke="none"))
        els.extend(_arrow(40, 64, 48, 64, p["stroke"], sw=1.25))
        els.append(circle(64, 64, 14, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(circle(64, 64, 10, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0))
        els.append(circle(64, 64, 4.0, fill=acc["base"], stroke="none"))
        els.extend(_arrow(80, 64, 88, 64, p["stroke"], sw=1.25))
        els.append(circle(100, 64, 12.5, fill=p_lys["tint"], stroke=p_lys["stroke"], sw=1.35))
        els.append(_batch_dots([(96, 60, 2.0), (104, 62, 2.0), (100, 67 + k * 1.1, 2.0)], fill=p_lys["base"]))
        els.extend(_curved_arrow(100, 79, 64, 104, 28, 79, p["shade"], sw=1.15, dash="3 2"))
    else:  # blocked_flux_accumulation
        # Stalled autophagosomes piling up behind T-bar fusion block (aging / bafilomycin / chloroquine)
        for idx_b, (cx, cy) in enumerate([(34, 44 + k * 1.0), (52, 68), (34, 86 - k * 0.8)]):
            els.append(circle(cx, cy, 11.5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
            els.append(circle(cx, cy, 7.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95))
            els.append(circle(cx, cy, 3.0, fill=acc["base"], stroke="none"))
        els.extend(_tbar(65, 64, 80, 64, acc["stroke"], sw=1.5))
        els.append(circle(96, 64, 13.5, fill=p_lys["tint"], stroke=p_lys["stroke"], sw=1.35, dash="3 2"))
    return els


def render_mitophagy_pink1_parkin(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 37: PINK1-Parkin mitophagy, depolarized ubiquitin coat & DRP1/MFN fission-fusion."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "pink1_parkin_ubiquitin":
        # Depolarized mitochondrion with outer-membrane PINK1 anchors recruiting Parkin & phospho-Ub chains
        els.extend(_mito_bean(64, 68, 30, 17, p, n_cristae=4))
        # PINK1 kinase anchors on outer rim + poly-Ub chain beads
        for i in range(4):
            ux = 42 + i * 14.5
            els.append(rect(ux - 2.5, 46, 5, 7, rx=1.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
            els.append(_batch_dots([(ux, 41, 2.2), (ux, 35, 2.2), (ux, 27 + k * 1.1, 2.2)], fill=acc["tint"], stroke=acc["stroke"], sw=0.85))
        # Parkin E3 ligase orb docking at bottom-right
        els.append(circle(94, 90, 9.0, fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.extend(_arrow(88, 82, 82, 76, acc["stroke"], sw=1.25))
    elif mode == "phagophore_mito_engulf":
        # LC3+ mitophagophore crescent engulfing ubiquitinated damaged mitochondrion
        els.append(path("M 92 34 A 34 34 0 1 0 92 94", fill="none", stroke=p["stroke"], sw=1.65))
        els.append(path("M 86 40 A 27 27 0 1 0 86 88", fill="none", stroke=p["base"], sw=1.3))
        els.extend(_mito_bean(65 + k * 0.9, 64, 19, 11, acc, n_cristae=3))
        # Individual OPTN / NDP52 autophagy receptor bridges linking Ub to LC3
        for rx, ry in [(48, 56), (48, 72), (64, 48), (64, 80)]:
            els.append(circle(rx, ry, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.85))
    elif mode == "healthy_pink1_cleavage":
        # Polarized healthy mitochondrion importing PINK1 via TOM/TIM -> PARL protease cleavage
        els.extend(_mito_bean(64, 64, 32, 18, p, n_cristae=5))
        els.append(rect(58, 42, 12, 8, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.extend(_arrow(64, 24, 64, 52, p["stroke"], sw=1.3))
        # Cleaved PINK1 fragments exiting right to proteasome
        els.append(_batch_dots([(94, 39, 2.3), (102, 43 + k * 1.6, 2.3)], fill=p["shade"], stroke=p["stroke"], sw=0.85))
        els.extend(_curved_arrow(72, 54, 84, 46, 91, 42, p["shade"], sw=1.15, dash="3 2"))
    elif mode == "drp1_fission_clip":
        # Pinched dumbbell mitochondrion encircled by constricting DRP1 helical oligomer ring
        els.append(ellipse(38, 64, 18, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(ellipse(90, 64, 18, 12, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        # Constricted neck + DRP1 GTPase collar rings
        els.append(rect(55, 59, 18, 10, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.15))
        for dx in (-4, 0, 4):
            els.append(ellipse(64 + dx, 64, 2.4, 14.5 + k * 0.6, fill="none", stroke=acc["stroke"], sw=1.3))
        els.extend(_arrow(64, 34, 64, 46, acc["stroke"], sw=1.25))
        els.extend(_arrow(64, 94, 64, 82, acc["stroke"], sw=1.25))
    else:  # mfn_opa1_fusion
        # Two healthy mitochondria tethering via MFN1/2 outer-membrane bridges + OPA1 inner-membrane fusion
        els.extend(_mito_bean(38, 64, 17, 11, p, n_cristae=3))
        els.extend(_mito_bean(90, 64, 17, 11, p, n_cristae=3))
        # MFN1/2 coiled-coil tether bars
        els.append(line(55, 59, 73, 59, stroke=acc["stroke"], sw=1.45))
        els.append(line(55, 69, 73, 69, stroke=acc["stroke"], sw=1.45))
        els.extend(_arrow(46, 44, 58, 44, acc["stroke"], sw=1.2))
        els.extend(_arrow(82, 44, 70, 44, acc["stroke"], sw=1.2))
        # Symmetric lower OPA1 fusion cues keeping visual center of mass cleanly at y=64
        els.extend(_arrow(46, 84, 58, 84, p["stroke"], sw=1.2))
        els.extend(_arrow(82, 84, 70, 84, p["stroke"], sw=1.2))
        els.append(circle(64, 64, 3.2 + k * 0.45, fill=acc["base"], stroke=acc["stroke"], sw=1.0))
    return els


def render_upr_er_stress_sensors(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 38: Unfolded Protein Response (UPR) ER membrane sensors: IRE1alpha, PERK & ATF6."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_3 = PALETTES["dusty_plum"] if cfg["palette"] != "dusty_plum" else PALETTES["sage_teal"]
    els: List[str] = []

    # ER membrane horizontal bilayer across upper-middle (ER lumen above, cytosol below)
    y_mem = 48.0
    els.extend(lipid_bilayer(18, 110, y_mem, 6.5, p, curve=0.0, head_r=1.7, gap_ranges=[(28, 42), (57, 71), (86, 100)], max_heads_per_leaflet=14))

    # Misfolded unfolded polypeptide squiggles in ER lumen (top) sequestering BiP/GRP78
    els.append(path(_wavy_path(24, 24, 52, 24, 3.2, 3.0, k * 0.6), stroke=acc["stroke"], sw=1.25))
    els.append(path(_wavy_path(74, 24, 102, 24, 3.2, 3.0, k * 0.6 + 1.2), stroke=acc["stroke"], sw=1.25))
    els.append(circle(64, 24, 4.5, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.05))

    if mode == "three_branch_upr_overview":
        # IRE1alpha dimer (left), PERK dimer (center), ATF6 monomer (right)
        els.append(rect(30, 36, 4.5, 24, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(rect(36, 36, 4.5, 24, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(rect(59, 36, 4.5, 24, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(rect(65, 36, 4.5, 24, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.1))
        els.append(rect(90, 36, 6.5, 24, rx=2.5, fill=p_3["base"], stroke=p_3["stroke"], sw=1.1))
        # Three downstream signaling arrows to XBP1s, ATF4, ATF6n
        els.extend(_arrow(35, 64, 35, 86, p["stroke"], sw=1.2))
        els.extend(_arrow(64, 64, 64, 86, acc["stroke"], sw=1.2))
        els.extend(_arrow(93, 64, 93, 86, p_3["stroke"], sw=1.2))
        els.append(circle(35, 96, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(circle(64, 96, 6.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.15))
        els.append(circle(93, 96, 6.5, fill=p_3["tint"], stroke=p_3["stroke"], sw=1.15))
    elif mode == "ire1a_xbp1_splicing":
        # IRE1alpha homodimer RNase domain excising 26-nt intron from XBP1 mRNA hairpin
        els.append(rect(57, 34, 5.5, 28, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(rect(65.5, 34, 5.5, 28, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        # XBP1 mRNA stem-loop intron below being cleaved
        els.append(path("M 26 84 L 54 84 C 54 68 74 68 74 84 L 102 84", stroke=acc["stroke"], sw=1.4))
        els.append(line(56, 74, 72, 74, stroke=p["stroke"], sw=1.2, dash="2 2"))
        els.extend(_arrow(64, 88, 64, 102, p["stroke"], sw=1.25))
        els.append(line(36, 104, 92, 104, stroke=p["stroke"], sw=1.5))
    elif mode == "perk_eif2a_atf4":
        # PERK autophosphorylation -> eIF2alpha phosphorylation halting global ribosome translation
        els.append(rect(57, 34, 5.5, 28, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(rect(65.5, 34, 5.5, 28, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(circle(44, 78, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.append(circle(52, 72, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_arrow(60, 64, 50, 72, acc["stroke"], sw=1.2))
        # Ribosome polysome inhibited (left) vs ATF4 selective translation (right)
        els.extend(_tbar(34, 82, 24, 92, acc["stroke"], sw=1.3))
        els.extend(_arrow(54, 82, 82, 94, p["stroke"], sw=1.25))
        els.append(rect(84, 88, 18, 12, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
    elif mode == "atf6_golgi_cleavage":
        # ATF6 budding in COPII vesicle -> Golgi S1P/S2P proteolytic cleavage -> nuclear ATF6n
        els.append(rect(32, 36, 7, 24, rx=2.5, fill=p_3["base"], stroke=p_3["stroke"], sw=1.2))
        # Stacked Golgi cisternae in lower-center
        for i in range(3):
            els.append(path(f"M 46 {fmt(74 + i * 7)} Q 64 {fmt(68 + i * 7)} 82 {fmt(74 + i * 7)}", stroke=p["stroke"], sw=1.45))
        els.extend(_curved_arrow(36, 62, 42, 76, 50, 76, p_3["stroke"], sw=1.25))
        els.extend(_arrow(84, 82, 98, 92, acc["stroke"], sw=1.3))
        els.append(circle(100, 98, 7.5, fill=p_3["tint"], stroke=p_3["stroke"], sw=1.25))
    else:  # chronic_chop_apoptosis
        # Unresolved chronic ER stress tipping balance to CHOP/BIM apoptosis
        els.append(rect(57, 34, 14, 26, rx=3.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3))
        els.extend(_arrow(64, 62, 64, 74, acc["stroke"], sw=1.4))
        els.append(polygon(regular_polygon_pts(64, 86, 11.5, 8, rot_deg=22.5 + k * 5), fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(line(58, 80, 70, 92, stroke=acc["stroke"], sw=1.4))
        els.append(line(70, 80, 58, 92, stroke=acc["stroke"], sw=1.4))
    return els


def render_proteostasis_chaperone_ups(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 39: Proteostasis chaperones (HSP70/90/TRiC), 26S proteasome UPS & aggresomes."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    els: List[str] = []

    if mode == "hsp70_hsp90_folding":
        # Nascent unfolded chain (left) entering barrel chaperonin/HSP clamp -> folded native globular protein (right)
        els.append(path(_wavy_path(20, 64, 42, 64, 5.5, 2.5, k * 0.6), stroke=acc["stroke"], sw=1.4))
        # Chaperonin folding chamber (top & bottom clamshell arcs) + ATP hydrolysis cofactor beads
        els.append(path("M 48 54 C 48 34 80 34 80 54 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(path("M 48 74 C 48 94 80 94 80 74 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(64, 64, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(64, 28, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_arrow(82, 64, 92, 64, p["stroke"], sw=1.3))
        # Native folded compact globular domain on right
        els.append(path(_organic_blob(101, 64, 9.5, 11, 8, 0.14, k * 0.8), fill=p["base"], stroke=p["stroke"], sw=1.35))
    elif mode == "26s_proteasome_degrade":
        # 26S Proteasome: 19S regulatory caps flanking 4-ring 20S catalytic core barrel cleaving poly-Ub substrate
        # 4 stacked 20S alpha-beta-beta-alpha rings
        for i in range(4):
            yy = 46 + i * 9
            els.append(rect(48, yy, 32, 7.5, rx=3, fill=p["base"] if i in (1, 2) else p["tint"], stroke=p["stroke"], sw=1.25))
        # Top & bottom 19S regulatory particle caps
        els.append(path("M 44 43 C 46 28 82 28 84 43 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.append(path("M 44 85 C 46 100 82 100 84 85 Z", fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        # Poly-Ub substrate feeding into top cap & short peptide fragments emerging bottom
        els.append(path(_wavy_path(34, 22, 56, 30, 2.2, 2.0, k * 0.5), stroke=acc["stroke"], sw=1.3))
        els.append(_batch_dots([(32, 22, 2.2), (38, 19, 2.2), (44, 22, 2.2)], fill=acc["base"]))
        els.append(_batch_dots([(54, 104, 2.1), (64, 106, 2.1), (74, 104, 2.1)], fill=p["shade"]))
    elif mode == "e1_e2_e3_ubiquitin_chain":
        # E1 activating -> E2 conjugating -> E3 RING ligase transferring K48 poly-ubiquitin chain onto target
        els.append(circle(30, 44, 10, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(circle(64, 44, 10, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(rect(86, 34, 20, 20, rx=4, fill=acc["tint"], stroke=acc["stroke"], sw=1.35))
        els.extend(_arrow(41, 44, 52, 44, p["stroke"], sw=1.25))
        els.extend(_arrow(75, 44, 85, 44, acc["stroke"], sw=1.25))
        # Substrate below E3 receiving growing K48-Ub chain
        els.append(ellipse(76, 90, 16, 10, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
        ub = [(76, 75, 3.0), (76, 68, 3.0), (76, 59 + k * 0.9, 3.0)]
        els.append(_batch_dots(ub, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
        els.extend(_curved_arrow(96, 56, 96, 76, 84, 72, acc["stroke"], sw=1.25))
    elif mode == "aggresome_inclusion_age":
        # Perinuclear insoluble misfolded protein aggresome / Lewy-like tangle caged by vimentin ring
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.35, dash="5 2"))
        els.append(circle(64, 64, 28, fill="none", stroke=p["shade"], sw=0.95, dash="3 3"))
        # Dense tangled fibrillar core
        for i in range(5):
            a = math.radians(i * 36 + k * 14)
            els.append(path(_wavy_path(64 - 22 * math.cos(a), 64 - 22 * math.sin(a), 64 + 22 * math.cos(a), 64 + 22 * math.sin(a), 3.5, 2.5, i), stroke=acc["stroke"], sw=1.3))
        els.append(_batch_dots([(54, 58, 3.0), (72, 62, 3.2), (62, 74, 3.0)], fill=acc["base"], stroke=acc["stroke"], sw=0.9))
    else:  # cma_lamp2a_lysosome
        # Chaperone-mediated autophagy (CMA): HSC70 delivering KFERQ protein through multimeric LAMP2A channel
        els.extend(lipid_bilayer(18, 110, 62, 6.5, p, curve=0.0, head_r=1.7, gap_ranges=[(54, 74)], max_heads_per_leaflet=14))
        # LAMP2A translocation channel
        els.append(rect(56, 50, 5.5, 24, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(rect(66.5, 50, 5.5, 24, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        # HSC70 chaperone orb + threaded unfolded KFERQ polypeptide passing straight through pore
        els.append(circle(44, 36, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(path(_wavy_path(64, 24, 64, 96, 2.2, 3.0, k * 0.6), stroke=acc["stroke"], sw=1.4))
        els.extend(_arrow(78, 42, 78, 84, p["stroke"], sw=1.2))
    return els


def render_circadian_ttfl_clock(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 40: Molecular circadian CLOCK:BMAL1 - PER/CRY TTFL, REV-ERB/ROR & SCN zeitgeber."""
    mode, k = cfg["mode"], cfg["v"]
    acc = _acc(cfg["palette"])
    p_day = PALETTES["muted_ochre"] if cfg["palette"] != "muted_ochre" else PALETTES["terracotta"]
    els: List[str] = []

    if mode == "core_ttfl_24h_loop":
        # 24h nuclear/cytoplasmic Transcription-Translation Feedback Loop: CLOCK:BMAL1 -> E-box -> PER/CRY -| CLOCK:BMAL1
        # Nuclear envelope divider arc across lower half
        els.append(path("M 20 68 Q 64 54 108 68", stroke=p["stroke"], sw=1.35, dash="5 3"))
        # E-box DNA promoter at bottom
        els.extend(bdna_helix(28, 96, 100, 96, 4.5, 2.0 + 0.1 * k, p, sw=1.2))
        # CLOCK:BMAL1 heterodimer bound on E-box
        els.append(ellipse(54, 80, 10, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(ellipse(72, 80, 10, 6.5, fill=p_day["base"], stroke=p_day["stroke"], sw=1.2))
        # Cytoplasmic PER/CRY heterodimer at top-right phosphorylated by CK1
        els.append(ellipse(74, 32, 10, 6.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2))
        els.append(ellipse(92, 32, 9.5, 6.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.2))
        # Transcriptional activation arc (up-right) & negative feedback inhibition arc (down-left)
        els.extend(_curved_arrow(84, 84, 106, 62, 94, 42, p["stroke"], sw=1.3))
        els.extend(_curved_arrow(62, 32, 24, 42, 42, 76, acc["stroke"], sw=1.35, tbar=True))
    elif mode == "reverb_ror_bmal1_loop":
        # Stabilizing secondary feedback loop: RORalpha activates & REV-ERBalpha represses RORE element of BMAL1
        els.extend(bdna_helix(22, 88, 106, 88, 4.8, 2.2, p, sw=1.25))
        els.append(rect(54, 82, 20, 12, rx=3, fill=p_day["tint"], stroke=p_day["stroke"], sw=1.2))
        # ROR activator (left) & REV-ERB repressor (right)
        els.append(circle(36, 40, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(36, 40, 5.0, fill=p["base"], stroke="none"))
        els.append(circle(92, 40, 12, fill=acc["tint"], stroke=acc["stroke"], sw=1.4))
        els.append(circle(92, 40, 5.0, fill=acc["base"], stroke="none"))
        els.extend(_curved_arrow(40, 54, 46, 70, 56, 80, p["stroke"], sw=1.35))
        els.extend(_curved_arrow(88, 54, 82, 70, 72, 80, acc["stroke"], sw=1.35, tbar=True))
        # 24h oscillation badge at top-center
        els.append(circle(64, 30, 7.2 + k * 0.65, fill="none", stroke=p_day["stroke"], sw=1.2, dash="3 2"))
    elif mode == "scn_light_entrain":
        # Sun/light zeitgeber -> retina RHT -> hypothalamic SCN master pacemaker -> peripheral rhythm wave
        # Sun burst at top-left
        els.append(circle(30, 30, 8.0, fill=p_day["base"], stroke=p_day["stroke"], sw=1.25))
        rays = []
        for i in range(8):
            a = math.radians(i * 45 + k * 10)
            rays.append(f"M {fmt(30 + 10.5 * math.cos(a))} {fmt(30 + 10.5 * math.sin(a))} L {fmt(30 + 14.0 * math.cos(a))} {fmt(30 + 14.0 * math.sin(a))}")
        els.append(path(" ".join(rays), stroke=p_day["stroke"], sw=1.15))
        # SCN pacemaker paired nuclei at center
        els.append(ellipse(76, 36, 16, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(70, 36, 4.2, fill=p["base"], stroke="none"))
        els.append(circle(82, 36, 4.2, fill=p["base"], stroke="none"))
        els.extend(_arrow(44, 32, 58, 35, p_day["stroke"], sw=1.3))
        # Synchronized 24h sinusoidal rhythm wave below
        els.append(line(20, 84, 108, 84, stroke=p["shade"], sw=1.0, dash="2 2"))
        els.append(path(_wavy_path(22, 84, 106, 84, 15.0, 2.0, k * 0.5), stroke=acc["stroke"], sw=1.55))
        els.extend(_arrow(76, 48, 76, 66, p["stroke"], sw=1.25))
    elif mode == "peripheral_liver_feeding":
        # Time-restricted feeding window entraining peripheral hepatic metabolic clock
        els.append(circle(64, 58, 34, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(64, 58, 28, fill="none", stroke=p["shade"], sw=0.95, dash="3 3"))
        # Active feeding arc sector (solid heavy) vs fasting arc (dashed)
        a0 = math.radians(-110 + k * 12)
        a1 = math.radians(10 + k * 12)
        x0, y0 = 64 + 34 * math.cos(a0), 58 + 34 * math.sin(a0)
        x1, y1 = 64 + 34 * math.cos(a1), 58 + 34 * math.sin(a1)
        els.append(path(f"M 64 58 L {fmt(x0)} {fmt(y0)} A 34 34 0 0 1 {fmt(x1)} {fmt(y1)} Z", fill=p_day["tint"], stroke=p_day["stroke"], sw=1.35))
        # Liver wedge emblem in lower center + 12h/24h clock cardinal pips
        els.append(polygon([(48, 62), (62, 48), (82, 52), (76, 68), (50, 68)], fill=acc["base"], stroke=acc["stroke"], sw=1.25))
        els.append(_batch_dots([(64, 24, 1.8), (98, 58, 1.8), (64, 92, 1.8), (30, 58, 1.8)], fill=p["stroke"]))
        els.append(line(24, 104, 104, 104, stroke=p["stroke"], sw=1.25))
        els.append(rect(34 + k * 4, 99, 32, 10, rx=4, fill=p_day["base"], stroke=p_day["stroke"], sw=1.1))
        els.append(circle(50 + k * 4, 104, 2.2, fill=WHITE_LUMEN, stroke="none"))
    else:  # circadian_dampened_aging
        # Robust high-amplitude youthful circadian oscillation vs flattened/phase-shifted aged circadian rhythm
        els.append(line(20, 64, 108, 64, stroke=p["shade"], sw=1.0, dash="2 2"))
        els.append(line(20, 24, 20, 104, stroke=p["stroke"], sw=1.2))
        els.append(line(64, 24, 64, 104, stroke=p["tint"], sw=0.95, dash="2 3"))
        # High-amplitude young rhythm
        els.append(path(_wavy_path(22, 64, 106, 64, 26.0, 2.0, 0.0), stroke=p["stroke"], sw=1.45))
        # Dampened phase-shifted aged rhythm
        els.append(path(_wavy_path(22, 64, 106, 64, 9.0 - k * 0.9, 2.0, 0.7 + k * 0.25), stroke=acc["stroke"], sw=1.45, dash="4 2"))
        els.extend(_arrow(42, 40, 42, 54, acc["stroke"], sw=1.2))
        els.append(circle(84, 64, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9))
    return els


ARCHETYPES: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    # Pillar I: Neuroendocrine & Systemic Endocrine Axes (1-6)
    "hpa_axis_cascade": render_hpa_axis_cascade,
    "hpt_thyroid_follicle": render_hpt_thyroid_follicle,
    "hpg_gonadal_steroid": render_hpg_gonadal_steroid,
    "posterior_pituitary_pineal": render_posterior_pituitary_pineal,
    "adrenal_medulla_chromaffin": render_adrenal_medulla_chromaffin,
    "adipokine_gut_endocrine": render_adipokine_gut_endocrine,
    # Pillar II: Pancreatic Islet, Beta-Cell & Incretin Signaling (7-12)
    "pancreatic_islet_architecture": render_pancreatic_islet_architecture,
    "beta_cell_glut2_exocytosis": render_beta_cell_glut2_exocytosis,
    "incretin_glp1_gip_receptors": render_incretin_glp1_gip_receptors,
    "incretin_multiorgan_axis": render_incretin_multiorgan_axis,
    "insulin_receptor_pi3k_akt": render_insulin_receptor_pi3k_akt,
    "glucagon_counterregulation": render_glucagon_counterregulation,
    # Pillar III: Adipose Tissue, Thermogenesis & Skeletal Muscle (13-17)
    "adipocyte_white_beige_brown": render_adipocyte_white_beige_brown,
    "ucp1_thermogenesis_mito": render_ucp1_thermogenesis_mito,
    "adipose_crown_macrophage": render_adipose_crown_macrophage,
    "muscle_glut4_translocation": render_muscle_glut4_translocation,
    "myokine_exerkine_crosstalk": render_myokine_exerkine_crosstalk,
    # Pillar IV: Liver Lobule Zonation, MASLD/MASH, HSC/Kupffer & Bile Acids (18-25)
    "liver_lobule_zonation": render_liver_lobule_zonation,
    "masld_mash_progression": render_masld_mash_progression,
    "hepatocyte_lipotoxicity_dnl": render_hepatocyte_lipotoxicity_dnl,
    "hepatic_stellate_activation": render_hepatic_stellate_activation,
    "kupffer_hepatic_crown": render_kupffer_hepatic_crown,
    "bile_acid_enterohepatic_fxr": render_bile_acid_enterohepatic_fxr,
    "gut_liver_barrier_axis": render_gut_liver_barrier_axis,
    "ketogenesis_fasting_switch": render_ketogenesis_fasting_switch,
    # Pillar V: Cellular Senescence, Telomeres & Epigenetic/Systemic Aging (26-33)
    "senescent_cell_morphology": render_senescent_cell_morphology,
    "sasp_paracrine_secretome": render_sasp_paracrine_secretome,
    "senolytic_vs_senomorphic": render_senolytic_vs_senomorphic,
    "telomere_shelterin_attrition": render_telomere_shelterin_attrition,
    "epigenetic_aging_clock": render_epigenetic_aging_clock,
    "parabiosis_plasma_exchange": render_parabiosis_plasma_exchange,
    "stem_cell_niche_exhaustion": render_stem_cell_niche_exhaustion,
    "inflammaging_hallmarks_wheel": render_inflammaging_hallmarks_wheel,
    # Pillar VI: Nutrient Sensing, Autophagy, Proteostasis & Circadian (34-40)
    "mtorc1_ampk_lysosome_switch": render_mtorc1_ampk_lysosome_switch,
    "sirtuin_nad_salvage_cycle": render_sirtuin_nad_salvage_cycle,
    "macroautophagy_flux_stages": render_macroautophagy_flux_stages,
    "mitophagy_pink1_parkin": render_mitophagy_pink1_parkin,
    "upr_er_stress_sensors": render_upr_er_stress_sensors,
    "proteostasis_chaperone_ups": render_proteostasis_chaperone_ups,
    "circadian_ttfl_clock": render_circadian_ttfl_clock,
}


# =============================================================================
# CURATED 1,000-ICON SCIENTIFIC CATALOG (40 Archetypes x 25 Icons = 1,000)
# =============================================================================

def _make_entries(
    archetype: str,
    category: str,
    collection: str,
    specs: Sequence[Tuple[str, str, str, str, List[str], List[str]]],
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    mode_counters: Dict[str, int] = {}
    for slug, title, palette, mode, tags, ontology in specs:
        v = mode_counters.get(mode, 0)
        mode_counters[mode] = v + 1
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "category": category,
            "collection": collection,
            "palette": palette,
            "archetype": archetype,
            "cfg": {"mode": mode, "v": v, "palette": palette},
            "tags": tags,
            "ontology": ontology,
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []

    # 1. hpa_axis_cascade (25)
    entries.extend(_make_entries(
        "hpa_axis_cascade", "signaling-arrows", "Neuroendocrine HPA Axis",
        [
            ("hpa_acute_stress_axis", "HPA Axis Acute Stress CRH-ACTH-Cortisol Cascade", "slate_blue", "acute_stress", ["hpa_axis", "crh", "acth", "cortisol"], ["GO:0032870"]),
            ("hpa_pvn_crh_release", "Hypothalamic PVN Parvocellular CRH Portal Release", "terracotta", "acute_stress", ["pvn", "crh", "hypothalamus"], ["UBERON:0001930"]),
            ("hpa_avp_synergy_acth", "Arginine Vasopressin and CRH Synergistic ACTH Surge", "sage_teal", "acute_stress", ["avp", "crh", "corticotroph"], ["GO:0032870"]),
            ("hpa_fight_flight_cortisol", "Acute Psychosocial Stress Glucocorticoid Mobilization", "muted_ochre", "acute_stress", ["stress_response", "cortisol", "adrenal"], ["GO:0032870"]),
            ("hpa_surgical_stress_hpa", "Perioperative Systemic Stress HPA Activation", "dusty_plum", "acute_stress", ["stress", "hpa_axis", "cortisol"], ["GO:0032870"]),
            ("hpa_chronic_allostatic", "Chronic Stress Allostatic Load HPA Hyperactivation", "terracotta", "chronic_cortisol", ["chronic_stress", "allostatic_load", "cortisol"], ["MONDO:0005148"]),
            ("hpa_gr_feedback_resist", "Glucocorticoid Receptor Resistance Impaired HPA Feedback", "dusty_plum", "chronic_cortisol", ["gr_resistance", "cortisol", "feedback"], ["GO:0031960"]),
            ("hpa_cushing_pituitary", "Pituitary Corticotroph Adenoma Cushing Hypercortisolism", "muted_ochre", "chronic_cortisol", ["cushing_disease", "acth", "hypercortisolism"], ["DOID:11056"]),
            ("hpa_ectopic_acth_surge", "Ectopic ACTH Syndrome Unregulated Adrenal Cortisol", "slate_blue", "chronic_cortisol", ["ectopic_acth", "hypercortisolism"], ["DOID:11056"]),
            ("hpa_visceral_cortisol_link", "Chronic Hypercortisolism Visceral Adiposity Axis", "lab_graphite", "chronic_cortisol", ["cortisol", "visceral_fat", "metabolic"], ["GO:0032870"]),
            ("hpa_dexamethasone_suppress", "Low-Dose Dexamethasone HPA Negative Feedback Suppression", "sage_teal", "dexamethasone_suppression", ["dexamethasone", "negative_feedback", "hpa"], ["CHEBI:41879"]),
            ("hpa_high_dose_dex_test", "High-Dose Dexamethasone Pituitary ACTH Suppression", "slate_blue", "dexamethasone_suppression", ["dexamethasone", "pituitary", "acth"], ["CHEBI:41879"]),
            ("hpa_exogenous_steroid_block", "Exogenous Glucocorticoid Iatrogenic HPA Suppression", "dusty_plum", "dexamethasone_suppression", ["glucocorticoid", "iatrogenic", "adrenal_suppression"], ["GO:0032870"]),
            ("hpa_hippocampal_gr_brake", "Hippocampal GR-MR Dual Negative Feedback Brake on PVN", "muted_ochre", "dexamethasone_suppression", ["hippocampus", "glucocorticoid_receptor", "hpa"], ["UBERON:0001954"]),
            ("hpa_mifepristone_gr_block", "Glucocorticoid Receptor Antagonist Feedback Modulation", "terracotta", "dexamethasone_suppression", ["gr_antagonist", "cortisol", "hpa"], ["GO:0032870"]),
            ("hpa_primary_addison_insuff", "Primary Adrenal Insufficiency High ACTH Low Cortisol", "terracotta", "adrenal_insufficiency", ["addison_disease", "adrenal_insufficiency", "acth"], ["DOID:10493"]),
            ("hpa_secondary_pituitary_fail", "Secondary Central Adrenal Insufficiency ACTH Deficit", "slate_blue", "adrenal_insufficiency", ["hypopituitarism", "acth_deficiency"], ["DOID:10493"]),
            ("hpa_cah_21hydroxylase", "Congenital Adrenal Hyperplasia 21-Hydroxylase Cortisol Loss", "muted_ochre", "adrenal_insufficiency", ["cah", "cyp21a2", "adrenal"], ["DOID:0050811"]),
            ("hpa_autoimmune_adrenalitis", "Autoimmune Adrenalitis Cortex Destruction HPA Imbalance", "dusty_plum", "adrenal_insufficiency", ["autoimmune_adrenalitis", "cortisol"], ["DOID:10493"]),
            ("hpa_adrenal_crisis_collapse", "Acute Adrenal Crisis Cortisol Depletion Cascade", "lab_graphite", "adrenal_insufficiency", ["adrenal_crisis", "hypocortisolism"], ["DOID:10493"]),
            ("hpa_cortisol_awakening_car", "Cortisol Awakening Response (CAR) Diurnal HPA Peak", "muted_ochre", "crh_acth_pulse", ["cortisol_awakening", "diurnal", "hpa"], ["GO:0007623"]),
            ("hpa_ultradian_cortisol_pulse", "Hourly Ultradian Cortisol Pulsatility Dynamic GR Binding", "slate_blue", "crh_acth_pulse", ["ultradian", "pulsatility", "cortisol"], ["GO:0032870"]),
            ("hpa_pomc_prohormone_cleave", "Anterior Pituitary POMC Cleavage to ACTH and Beta-Endorphin", "sage_teal", "crh_acth_pulse", ["pomc", "acth", "pcsk1"], ["PR:000013004"]),
            ("hpa_mc2r_mrap_adrenal", "Adrenal Fasciculata MC2R-MRAP ACTH Receptor Activation", "terracotta", "crh_acth_pulse", ["mc2r", "mrap", "acth"], ["GO:0032870"]),
            ("hpa_11beta_hsd1_reactivate", "Tissue 11beta-HSD1 Cortisone-to-Cortisol Amplification", "dusty_plum", "crh_acth_pulse", ["hsd11b1", "cortisone", "cortisol"], ["GO:0006704"]),
        ],
    ))

    # 2. hpt_thyroid_follicle (25)
    entries.extend(_make_entries(
        "hpt_thyroid_follicle", "animals-anatomy", "HPT Axis & Thyroid Follicle Biology",
        [
            ("hpt_thyroid_follicle_norm", "Euthyroid Thyroid Follicle Cuboidal Thyrocytes and Colloid", "slate_blue", "follicle_colloid", ["thyroid_follicle", "thyrocyte", "colloid"], ["UBERON:0005305"]),
            ("hpt_thyroglobulin_storage", "Thyroglobulin Colloid Iodoprotein Storage Lumen", "muted_ochre", "follicle_colloid", ["thyroglobulin", "colloid", "thyroid"], ["UBERON:0005305"]),
            ("hpt_parafollicular_c_cell", "Thyroid Follicle with Parafollicular Calcitonin C-Cells", "sage_teal", "follicle_colloid", ["c_cell", "calcitonin", "thyroid"], ["CL:0000573"]),
            ("hpt_tsh_receptor_follicle", "TSH-Stimulated Follicular Epithelial Activation", "dusty_plum", "follicle_colloid", ["tshr", "thyrocyte", "follicle"], ["UBERON:0005305"]),
            ("hpt_colloid_endocytosis", "Apical Colloid Pinocytosis and Lysosomal Proteolysis", "terracotta", "follicle_colloid", ["colloid_resorption", "t3", "t4"], ["GO:0006590"]),
            ("hpt_trh_tsh_t4_axis", "Hypothalamic-Pituitary-Thyroid (HPT) Negative Feedback Axis", "slate_blue", "hpt_feedback", ["hpt_axis", "trh", "tsh", "t4"], ["GO:0006590"]),
            ("hpt_t3_pituitary_brake", "Deiodinase-2 Local T3 Feedback Brake on Pituitary Thyrotroph", "sage_teal", "hpt_feedback", ["dio2", "t3", "tsh_suppression"], ["GO:0006590"]),
            ("hpt_cold_trh_thermogenesis", "Cold-Induced Hypothalamic TRH Thyroid Axis Activation", "terracotta", "hpt_feedback", ["trh", "thermogenesis", "thyroid"], ["GO:0006590"]),
            ("hpt_central_hypothyroid", "Central Secondary Hypothyroidism TRH-TSH Signaling Failure", "lab_graphite", "hpt_feedback", ["central_hypothyroidism", "tsh"], ["DOID:1459"]),
            ("hpt_nonthyroidal_illness", "Non-Thyroidal Illness Syndrome Low T3 Euthyroid Sick Axis", "dusty_plum", "hpt_feedback", ["euthyroid_sick", "reverse_t3", "dio3"], ["GO:0006590"]),
            ("hpt_nis_iodide_symport", "Thyrocyte Basolateral Na+/I- Symporter (NIS) Iodide Uptake", "slate_blue", "thyroid_hormone_synthesis", ["nis", "slc5a5", "iodide"], ["GO:0015705"]),
            ("hpt_pendrin_tpo_organify", "Apical Pendrin Efflux and TPO Iodide Organification", "muted_ochre", "thyroid_hormone_synthesis", ["pendrin", "tpo", "duox2"], ["GO:0006590"]),
            ("hpt_mit_dit_coupling", "Thyroid Peroxidase MIT-DIT Coupling to T4 and T3", "sage_teal", "thyroid_hormone_synthesis", ["tpo", "mit", "dit", "thyroxine"], ["GO:0006590"]),
            ("hpt_mct8_thyroid_export", "Basolateral MCT8 Thyroid Hormone Secretion to Capillary", "terracotta", "thyroid_hormone_synthesis", ["mct8", "slc16a2", "t4_export"], ["GO:0006590"]),
            ("hpt_dio1_dio2_t4_to_t3", "Peripheral Deiodinase T4-to-T3 Activation and DIO3 Inactivation", "dusty_plum", "thyroid_hormone_synthesis", ["deiodinase", "dio1", "dio2", "t3"], ["GO:0006590"]),
            ("hpt_graves_hyperthyroid", "Graves Disease TSI-Stimulated Hyperplastic Columnar Follicle", "terracotta", "thyrotoxicosis_hyper", ["graves_disease", "hyperthyroidism", "tsi"], ["DOID:12361"]),
            ("hpt_scalloped_colloid", "Hyperactive Thyroid Follicle Scalloped Resorption Lacunae", "muted_ochre", "thyrotoxicosis_hyper", ["thyrotoxicosis", "scalloping", "colloid"], ["DOID:7998"]),
            ("hpt_toxic_nodule_auton", "Autonomous Toxic Thyroid Adenoma Constitutive TSHR", "dusty_plum", "thyrotoxicosis_hyper", ["toxic_adenoma", "tshr", "hyperthyroidism"], ["DOID:7998"]),
            ("hpt_thyroid_storm_surge", "Thyroid Storm Excessive T3/T4 Systemic Metabolic Surge", "slate_blue", "thyrotoxicosis_hyper", ["thyroid_storm", "thyrotoxicosis"], ["DOID:7998"]),
            ("hpt_methimazole_tpo_block", "Thionamide Antithyroid TPO Inhibition in Hyperthyroid Follicle", "sage_teal", "thyrotoxicosis_hyper", ["methimazole", "tpo_inhibitor", "thyroid"], ["CHEBI:50673"]),
            ("hpt_hypothyroid_flat_epi", "Hypothyroid Inactive Follicle Flattened Squamous Thyrocytes", "slate_blue", "hypothyroid_flat", ["hypothyroidism", "flattened_epithelium"], ["DOID:1459"]),
            ("hpt_hashimoto_follicle", "Hashimoto Thyroiditis Atrophic Follicle and Lymphoid Infiltrate", "dusty_plum", "hypothyroid_flat", ["hashimoto", "autoimmune_thyroiditis"], ["DOID:7188"]),
            ("hpt_iodine_deficiency_goiter", "Iodine-Deficiency Colloid Goiter Distended Follicle", "muted_ochre", "hypothyroid_flat", ["goiter", "iodine_deficiency", "thyroid"], ["DOID:10952"]),
            ("hpt_wolff_chaikoff_block", "Wolff-Chaikoff Excess Iodide Organification Autoregulation", "lab_graphite", "hypothyroid_flat", ["wolff_chaikoff", "iodide", "thyroid"], ["GO:0006590"]),
            ("hpt_subclinical_tsh_rise", "Subclinical Hypothyroidism Compensatory TSH Elevation", "sage_teal", "hypothyroid_flat", ["subclinical_hypothyroidism", "tsh"], ["DOID:1459"]),
        ],
    ))

    # 3. hpg_gonadal_steroid (25)
    entries.extend(_make_entries(
        "hpg_gonadal_steroid", "signaling-arrows", "HPG Axis & Gonadal Steroidogenesis",
        [
            ("hpg_kisspeptin_gnrh_pulse", "Arcuate KNDy Kisspeptin Neuron Driving GnRH Pulsatility", "dusty_plum", "gnrh_pulse", ["kisspeptin", "kndy", "gnrh", "hpg"], ["GO:0032274"]),
            ("hpg_fast_pulse_lh_bias", "High-Frequency GnRH Pulsatility Favoring Pituitary LH Surge", "terracotta", "gnrh_pulse", ["gnrh_pulse", "lh", "gonadotroph"], ["GO:0032274"]),
            ("hpg_slow_pulse_fsh_bias", "Low-Frequency GnRH Pulsatility Favoring Pituitary FSH Secretion", "slate_blue", "gnrh_pulse", ["gnrh_pulse", "fsh", "gonadotroph"], ["GO:0032274"]),
            ("hpg_continuous_gnrh_desens", "Continuous GnRH Agonist Pituitary Receptor Desensitization", "lab_graphite", "gnrh_pulse", ["gnrh_agonist", "desensitization", "hpg"], ["GO:0032274"]),
            ("hpg_pubertal_gnrh_awakening", "Pubertal Reactivation of Nocturnal GnRH-LH Pulsatile Axis", "sage_teal", "gnrh_pulse", ["puberty", "gnrh", "hpg_axis"], ["GO:0032274"]),
            ("hpg_two_cell_estradiol", "Ovarian Two-Cell Two-Gonadotropin Theca-Granulosa Estradiol", "terracotta", "ovarian_two_cell", ["theca", "granulosa", "aromatase", "estradiol"], ["GO:0006703"]),
            ("hpg_cyp19a1_aromatase", "Granulosa CYP19A1 Aromatase Androgen-to-Estrogen Conversion", "dusty_plum", "ovarian_two_cell", ["cyp19a1", "aromatase", "estradiol"], ["GO:0006703"]),
            ("hpg_corpus_luteum_prog", "Luteinized Granulosa Corpus Luteum Progesterone Biosynthesis", "muted_ochre", "ovarian_two_cell", ["corpus_luteum", "progesterone", "lh"], ["UBERON:0002512"]),
            ("hpg_pcos_theca_androgen", "PCOS Hyperinsulinemic Theca Cell Hyperandrogenism", "slate_blue", "ovarian_two_cell", ["pcos", "theca", "hyperandrogenism"], ["DOID:11612"]),
            ("hpg_follicular_amh_brake", "Granulosa Anti-Mullerian Hormone (AMH) Follicular Reserve", "sage_teal", "ovarian_two_cell", ["amh", "ovarian_reserve", "granulosa"], ["GO:0001541"]),
            ("hpg_leydig_testosterone", "Testicular Interstitial Leydig Cell LH-Driven Testosterone", "slate_blue", "testicular_leydig", ["leydig_cell", "testosterone", "lh"], ["CL:0000178"]),
            ("hpg_sertoli_fsh_abp", "Seminiferous Tubule Sertoli Cell FSH Androgen-Binding Protein", "sage_teal", "testicular_leydig", ["sertoli_cell", "fsh", "spermatogenesis"], ["CL:0000216"]),
            ("hpg_star_cholesterol_mito", "StAR Mitochondrial Cholesterol Import for Steroidogenesis", "muted_ochre", "testicular_leydig", ["star", "cyp11a1", "pregnenolone"], ["GO:0006694"]),
            ("hpg_5alpha_reductase_dht", "5-Alpha-Reductase Testosterone to Dihydrotestosterone (DHT)", "terracotta", "testicular_leydig", ["dht", "srd5a2", "androgen"], ["GO:0006702"]),
            ("hpg_late_onset_hypogonad", "Aging Male Late-Onset Hypogonadism Leydig Steroid Decline", "lab_graphite", "testicular_leydig", ["hypogonadism", "testosterone", "aging"], ["DOID:1924"]),
            ("hpg_er_alpha_ere_dimer", "Estrogen Receptor Alpha Ligand Homodimerization on ERE DNA", "dusty_plum", "nuclear_steroid_rec", ["er_alpha", "esr1", "nuclear_receptor"], ["GO:0030520"]),
            ("hpg_androgen_rec_hsp90", "Androgen Receptor Dissociation from HSP90 and ARE Binding", "slate_blue", "nuclear_steroid_rec", ["androgen_receptor", "are", "transcription"], ["GO:0030521"]),
            ("hpg_progesterone_rec_pre", "Progesterone Receptor Isoform A/B Nuclear DNA Transactivation", "muted_ochre", "nuclear_steroid_rec", ["progesterone_receptor", "nuclear_receptor"], ["GO:0030518"]),
            ("hpg_serm_coactivator_shift", "Selective Estrogen Receptor Modulator (SERM) Cofactor Switch", "sage_teal", "nuclear_steroid_rec", ["serm", "er_alpha", "coactivator"], ["GO:0030520"]),
            ("hpg_gper1_rapid_estrogen", "Membrane-Associated Estrogen Rapid Non-Genomic Signaling", "terracotta", "nuclear_steroid_rec", ["gper1", "estrogen", "nongenomic"], ["GO:0030520"]),
            ("hpg_inhibin_b_fsh_brake", "Gonadal Inhibin-B Selective Pituitary FSH Negative Feedback", "sage_teal", "inhibin_feedback", ["inhibin", "fsh", "hpg_feedback"], ["GO:0032274"]),
            ("hpg_activin_follistatin", "Pituitary Activin-Follistatin Paracrine FSH Regulation", "slate_blue", "inhibin_feedback", ["activin", "follistatin", "fsh"], ["GO:0032274"]),
            ("hpg_midcycle_positive_e2", "Preovulatory High-Estradiol Positive Feedback LH Surge", "terracotta", "inhibin_feedback", ["ovulation", "lh_surge", "estradiol"], ["GO:0001542"]),
            ("hpg_menopause_fsh_rise", "Menopausal Ovarian Follicle Depletion Loss of HPG Feedback", "dusty_plum", "inhibin_feedback", ["menopause", "fsh", "estradiol"], ["UBERON:0000992"]),
            ("hpg_energy_deficit_fha", "Functional Hypothalamic Amenorrhea Leptin-Low HPG Brake", "lab_graphite", "inhibin_feedback", ["fha", "gnrh", "energy_deficit"], ["GO:0032274"]),
        ],
    ))

    # 4. posterior_pituitary_pineal (25)
    entries.extend(_make_entries(
        "posterior_pituitary_pineal", "receptors-membranes", "Neurohypophysis, Pineal & Calcium/RAAS Endocrinology",
        [
            ("pp_adh_v2r_aqp2_insert", "Vasopressin (ADH) V2R-cAMP Apical Aquaporin-2 Insertion", "slate_blue", "adh_aqp2_insert", ["adh", "vasopressin", "aqp2", "collecting_duct"], ["GO:0003092"]),
            ("pp_siadh_water_retention", "SIADH Excess Vasopressin Constitutive AQP2 Water Retention", "terracotta", "adh_aqp2_insert", ["siadh", "hyponatremia", "aqp2"], ["DOID:0050709"]),
            ("pp_nephrogenic_di_aqp2", "Nephrogenic Diabetes Insipidus Impaired AQP2 Trafficking", "muted_ochre", "adh_aqp2_insert", ["diabetes_insipidus", "v2r", "aqp2"], ["DOID:9409"]),
            ("pp_vaptan_v2r_antagonist", "V2 Receptor Antagonist Blocking Collecting Duct AQP2", "sage_teal", "adh_aqp2_insert", ["vaptan", "avpr2", "aquaresis"], ["GO:0003092"]),
            ("pp_osmoreceptor_thirst_adh", "Hypothalamic OVLT Osmoreceptor Hyperosmolar ADH Trigger", "dusty_plum", "adh_aqp2_insert", ["osmoreceptor", "vasopressin", "water_balance"], ["GO:0003092"]),
            ("pp_oxytocin_magnocellular", "Supraoptic-PVN Magnocellular Oxytocin Axonal Neurosecretion", "dusty_plum", "oxytocin_neurosecretion", ["oxytocin", "neurohypophysis", "herring_body"], ["GO:0042445"]),
            ("pp_oxytocin_milk_letdown", "Suckling Neuroendocrine Reflex Oxytocin Myoepithelial Ejection", "sage_teal", "oxytocin_neurosecretion", ["oxytocin", "lactation", "reflex"], ["GO:0007595"]),
            ("pp_oxytocin_uterine_oxtr", "Parturition Positive-Feedback Oxytocin Uterine Contraction", "terracotta", "oxytocin_neurosecretion", ["oxytocin", "parturition", "oxtr"], ["GO:0007567"]),
            ("pp_prolactin_dopamine_brake", "Tuberoinfundibular Dopamine Tonic Inhibition of Prolactin", "slate_blue", "oxytocin_neurosecretion", ["prolactin", "dopamine", "pituitary"], ["GO:0042445"]),
            ("pp_copeptin_avp_surrogate", "Prepro-Vasopressin Neurophysin-II and Copeptin Co-Secretion", "lab_graphite", "oxytocin_neurosecretion", ["copeptin", "neurophysin", "avp"], ["GO:0042445"]),
            ("pp_pineal_nocturnal_melat", "Dark-Driven SCN-to-Pinealocyte Nocturnal Melatonin Surge", "dusty_plum", "pineal_melatonin", ["melatonin", "pineal", "scn"], ["UBERON:0001905"]),
            ("pp_aanat_serotonin_melat", "Pineal AANAT-ASMT Serotonin to Melatonin Enzymatic Synthesis", "slate_blue", "pineal_melatonin", ["aanat", "melatonin", "tryptophan"], ["GO:0030187"]),
            ("pp_blue_light_melat_block", "Blue-Light Melanopsin ipRGC Acute Melatonin Suppression", "muted_ochre", "pineal_melatonin", ["melanopsin", "blue_light", "melatonin"], ["GO:0007623"]),
            ("pp_mt1_mt2_gpcr_sleep", "MT1 and MT2 Melatonin Receptor Circadian Phase Shifting", "sage_teal", "pineal_melatonin", ["mt1", "mt2", "melatonin_receptor"], ["GO:0007623"]),
            ("pp_aging_pineal_calcify", "Age-Related Pineal Calcification Blunted Nocturnal Melatonin", "lab_graphite", "pineal_melatonin", ["pineal_aging", "melatonin", "sleep"], ["UBERON:0001905"]),
            ("pp_pth_bone_kidney_ca", "Parathyroid Hormone (PTH) Bone-Kidney Calcium Homeostasis", "muted_ochre", "pth_calcium_bone", ["pth", "calcium", "bone", "kidney"], ["GO:0055074"]),
            ("pp_casr_parathyroid_sense", "Parathyroid Chief Cell Calcium-Sensing Receptor (CaSR) Brake", "slate_blue", "pth_calcium_bone", ["casr", "parathyroid", "pth"], ["GO:0055074"]),
            ("pp_calcitriol_vitd_axis", "Renal 1alpha-Hydroxylase Calcitriol Active Vitamin D Axis", "sage_teal", "pth_calcium_bone", ["vitamin_d", "calcitriol", "cyp27b1"], ["CHEBI:17823"]),
            ("pp_fgf23_klotho_phosphate", "Osteocyte FGF23-Alpha-Klotho Renal Phosphate Excretion Axis", "terracotta", "pth_calcium_bone", ["fgf23", "klotho", "phosphate"], ["GO:0030643"]),
            ("pp_hyperparathyroid_resorb", "Primary Hyperparathyroidism Accelerated Osteoclast Resorption", "dusty_plum", "pth_calcium_bone", ["hyperparathyroidism", "pth", "osteoclast"], ["DOID:11198"]),
            ("pp_raas_angii_aldosterone", "Renin-Angiotensin-Aldosterone System (RAAS) Volume Axis", "terracotta", "raas_aldosterone", ["raas", "renin", "angiotensin", "aldosterone"], ["GO:0003081"]),
            ("pp_ace2_ang17_counter", "Protective ACE2 / Angiotensin-(1-7) / Mas Counter-Regulatory Axis", "sage_teal", "raas_aldosterone", ["ace2", "ang1_7", "mas_receptor"], ["GO:0003081"]),
            ("pp_aldosterone_enac_mr", "Mineralocorticoid Receptor Aldosterone Renal ENaC Retention", "slate_blue", "raas_aldosterone", ["aldosterone", "enac", "mr"], ["GO:0003081"]),
            ("pp_anp_bnp_natriuretic", "Cardiac ANP/BNP Natriuretic Peptide Counter-RAAS Signaling", "muted_ochre", "raas_aldosterone", ["anp", "bnp", "natriuretic"], ["GO:0003081"]),
            ("pp_primary_aldosteronism", "Primary Aldosteronism Conn Adenoma Suppressed Renin", "dusty_plum", "raas_aldosterone", ["hyperaldosteronism", "aldosterone", "renin"], ["DOID:0050763"]),
        ],
    ))

    # 5. adrenal_medulla_chromaffin (25)
    entries.extend(_make_entries(
        "adrenal_medulla_chromaffin", "animals-anatomy", "Adrenal Gland Zonation & Catecholamine Signaling",
        [
            ("adr_cortex_medulla_layers", "Adrenal Gland Zonation: Capsule, ZG, ZF, ZR, and Medulla", "muted_ochre", "adrenal_zonation", ["adrenal_zonation", "glomerulosa", "fasciculata", "medulla"], ["UBERON:0002369"]),
            ("adr_zona_glomerulosa_aldo", "Zona Glomerulosa CYP11B2 Aldosterone Synthase Layer", "slate_blue", "adrenal_zonation", ["zona_glomerulosa", "cyp11b2", "aldosterone"], ["UBERON:0001236"]),
            ("adr_zona_fasciculata_cort", "Zona Fasciculata Spongiocyte Cortisol Biosynthesis Cords", "terracotta", "adrenal_zonation", ["zona_fasciculata", "cortisol", "cyp11b1"], ["UBERON:0001237"]),
            ("adr_zona_reticularis_dhea", "Zona Reticularis DHEA-S Adrenarche Androgen Layer", "dusty_plum", "adrenal_zonation", ["zona_reticularis", "dhea_s", "adrenarche"], ["UBERON:0001238"]),
            ("adr_centripetal_blood_pnmt", "Cortisol-Rich Adrenal Portal Blood Inducing Medullary PNMT", "sage_teal", "adrenal_zonation", ["pnmt", "adrenal_medulla", "epinephrine"], ["UBERON:0001239"]),
            ("adr_chromaffin_exocytosis", "Sympathetic ACh-Triggered Chromaffin Catecholamine Exocytosis", "terracotta", "chromaffin_exocytosis", ["chromaffin", "epinephrine", "exocytosis"], ["CL:0000166"]),
            ("adr_vmat2_dense_core", "Chromaffin VMAT2 Monoamine Packing in Dense-Core Granules", "slate_blue", "chromaffin_exocytosis", ["vmat2", "chromogranin", "catecholamine"], ["CL:0000166"]),
            ("adr_tyrosine_hydroxylase", "Rate-Limiting Tyrosine Hydroxylase Catecholamine Synthesis", "sage_teal", "chromaffin_exocytosis", ["tyrosine_hydroxylase", "dopamine", "norepinephrine"], ["GO:0042423"]),
            ("adr_splanchnic_nicotinic", "Preganglionic Splanchnic Nicotinic Receptor Chromaffin Firing", "muted_ochre", "chromaffin_exocytosis", ["splanchnic", "nachr", "sympathetic"], ["CL:0000166"]),
            ("adr_kiss_and_run_granule", "Chromaffin Kiss-and-Run vs Full-Collapse Vesicle Fusion", "dusty_plum", "chromaffin_exocytosis", ["kiss_and_run", "snare", "chromaffin"], ["GO:0006887"]),
            ("adr_pheochromocytoma_burst", "Pheochromocytoma Paroxysmal Catecholamine Hypersecretion", "terracotta", "pheochromocytoma_surge", ["pheochromocytoma", "catecholamine", "metanephrine"], ["DOID:0050771"]),
            ("adr_paraganglioma_sdhb", "Sympathetic Paraganglioma Hypoxia-Driven Catecholamine Surge", "dusty_plum", "pheochromocytoma_surge", ["paraganglioma", "sdhb", "catecholamine"], ["DOID:0050773"]),
            ("adr_metanephrine_comt", "COMT and MAO Catecholamine Breakdown to Metanephrines", "lab_graphite", "pheochromocytoma_surge", ["comt", "metanephrine", "vma"], ["GO:0042424"]),
            ("adr_hypoglycemia_epi_surge", "Hypoglycemia-Triggered Adrenal Medulla Epinephrine Rescue", "muted_ochre", "pheochromocytoma_surge", ["hypoglycemia", "epinephrine", "counterregulation"], ["GO:0042423"]),
            ("adr_acute_exercise_catechol", "High-Intensity Exercise Sympathoadrenal Epinephrine Burst", "slate_blue", "pheochromocytoma_surge", ["exercise", "epinephrine", "sympathetic"], ["GO:0042423"]),
            ("adr_beta2_gs_camp_pka", "Beta-2 Adrenergic Receptor Gs-Adenylyl Cyclase-cAMP-PKA", "slate_blue", "beta_adrenergic_camp", ["beta2_ar", "camp", "pka", "gpcr"], ["GO:0071880"]),
            ("adr_beta1_cardiac_inotropy", "Cardiac Beta-1 Adrenergic cAMP-PKA Calcium Chronotropy", "terracotta", "beta_adrenergic_camp", ["beta1_ar", "epinephrine", "camp"], ["GO:0071880"]),
            ("adr_alpha1_gq_ip3_vaso", "Vascular Alpha-1 Adrenergic Gq-PLC-IP3 Vasoconstriction", "dusty_plum", "beta_adrenergic_camp", ["alpha1_ar", "norepinephrine", "gq"], ["GO:0071880"]),
            ("adr_grk_beta_desensitize", "Chronic Catecholamine Beta-AR GRK Phosphorylation Desensitization", "lab_graphite", "beta_adrenergic_camp", ["grk2", "desensitization", "beta_ar"], ["GO:0071880"]),
            ("adr_pde4_camp_termination", "Phosphodiesterase PDE4 cAMP Hydrolysis Signal Termination", "sage_teal", "beta_adrenergic_camp", ["pde4", "camp", "adrenergic"], ["GO:0071880"]),
            ("adr_beta3_adipose_lipolysis", "Sympathetic Beta-3 Adrenergic PKA-HSL Adipose Lipolysis", "muted_ochre", "sympathetic_lipolysis", ["beta3_ar", "hsl", "lipolysis"], ["GO:0019915"]),
            ("adr_hepatic_epi_glycogen", "Epinephrine Hepatic Glycogenolysis via Beta-2 and Alpha-1 AR", "terracotta", "sympathetic_lipolysis", ["epinephrine", "glycogenolysis", "liver"], ["GO:0005980"]),
            ("adr_muscle_epi_lactate", "Skeletal Muscle Epinephrine cAMP Glycogen Mobilization", "slate_blue", "sympathetic_lipolysis", ["epinephrine", "muscle", "glycogen"], ["GO:0005980"]),
            ("adr_cold_noradren_bat", "Sympathetic Norepinephrine Innervation of Brown Adipose", "sage_teal", "sympathetic_lipolysis", ["norepinephrine", "bat", "thermogenesis"], ["GO:0050873"]),
            ("adr_insulin_pde3b_antilip", "Insulin-PDE3B Antilipolytic Brake on Adrenergic cAMP", "dusty_plum", "sympathetic_lipolysis", ["pde3b", "antilipolysis", "insulin"], ["GO:0019915"]),
        ],
    ))

    # 6. adipokine_gut_endocrine (25)
    entries.extend(_make_entries(
        "adipokine_gut_endocrine", "signaling-arrows", "Adipokines, Appetite Neuroendocrinology & Organokines",
        [
            ("adk_arcuate_pomc_agrp", "Hypothalamic Arcuate POMC/CART vs NPY/AgRP Energy Balance", "slate_blue", "arcuate_leptin_ghrelin", ["arcuate_nucleus", "pomc", "agrp", "appetite"], ["UBERON:0001936"]),
            ("adk_leptin_jak2_stat3", "Adipose Leptin Activation of Arcuate POMC and AgRP Brake", "sage_teal", "arcuate_leptin_ghrelin", ["leptin", "lepr", "satiety"], ["GO:0044321"]),
            ("adk_ghrelin_ghsr_hunger", "Gastric Acylated Ghrelin Activation of Orexigenic NPY/AgRP", "terracotta", "arcuate_leptin_ghrelin", ["ghrelin", "ghsr", "hunger"], ["GO:0042755"]),
            ("adk_leptin_resistance_socs3", "Diet-Induced Hypothalamic Leptin Resistance SOCS3 Block", "dusty_plum", "arcuate_leptin_ghrelin", ["leptin_resistance", "socs3", "obesity"], ["MONDO:0011122"]),
            ("adk_mc4r_alpha_msh_satiety", "PVN Melanocortin-4 Receptor (MC4R) Alpha-MSH Satiety Circuit", "muted_ochre", "arcuate_leptin_ghrelin", ["mc4r", "alpha_msh", "satiety"], ["GO:0042755"]),
            ("adk_adiponectin_hmw_ampk", "HMW Adiponectin AdipoR1/2 Activation of Hepatic AMPK-PPARa", "sage_teal", "adiponectin_signaling", ["adiponectin", "adipor1", "ampk"], ["GO:0033211"]),
            ("adk_adiponectin_ceramidase", "AdipoR Intrinsic Ceramidase Clearing Lipotoxic Ceramides", "slate_blue", "adiponectin_signaling", ["adiponectin", "ceramidase", "insulin_sensitivity"], ["GO:0033211"]),
            ("adk_resistin_proinflam", "Macrophage-Adipose Resistin Insulin-Resistance Crosstalk", "terracotta", "adiponectin_signaling", ["resistin", "adipokine", "inflammation"], ["GO:0033211"]),
            ("adk_asprosin_fasting_liver", "Fasting White-Adipose Asprosin Hepatic Glucose Release", "muted_ochre", "adiponectin_signaling", ["asprosin", "adipokine", "gluconeogenesis"], ["GO:0033211"]),
            ("adk_visfatin_enampt_blood", "Adipose Extracellular NAMPT (eNAMPT) Systemic NAD+ Endocrine", "dusty_plum", "adiponectin_signaling", ["enampt", "visfatin", "adipokine"], ["GO:0033211"]),
            ("adk_fgf21_klotho_liver", "Hepatic Fasting FGF21 Acting on Adipose FGFR1c-Beta-Klotho", "muted_ochre", "fgf21_crosstalk", ["fgf21", "beta_klotho", "hepatokine"], ["PR:000007500"]),
            ("adk_fgf21_sweet_aversion", "FGF21 Liver-to-Brain Sugar Preference Suppression Axis", "slate_blue", "fgf21_crosstalk", ["fgf21", "hypothalamus", "sugar_intake"], ["PR:000007500"]),
            ("adk_fgf21_mash_antifibrot", "FGF21 Analog Therapy Reducing Hepatic Steatosis and Fibrosis", "sage_teal", "fgf21_crosstalk", ["fgf21", "mash", "antifibrotic"], ["PR:000007500"]),
            ("adk_fetuin_a_tlr4_ir", "Steatotic Hepatokine Fetuin-A Driving Adipose Insulin Resistance", "terracotta", "fgf21_crosstalk", ["fetuin_a", "hepatokine", "tlr4"], ["GO:0032868"]),
            ("adk_angptl3_lpl_lipids", "Hepatic ANGPTL3/8 Endocrine Inhibition of Peripheral LPL", "dusty_plum", "fgf21_crosstalk", ["angptl3", "lpl", "triglycerides"], ["GO:0006629"]),
            ("adk_gdf15_gfral_hindbrain", "Stress-Induced GDF15 Acting on Area Postrema GFRAL-RET", "terracotta", "gdf15_gfral", ["gdf15", "gfral", "area_postrema"], ["PR:000007918"]),
            ("adk_metformin_gut_gdf15", "Metformin-Induced Intestinal GDF15 Weight-Loss Axis", "sage_teal", "gdf15_gfral", ["metformin", "gdf15", "weight_loss"], ["CHEBI:6801"]),
            ("adk_gdf15_cachexia_anorex", "Cancer and Aging Elevated GDF15-GFRAL Anorexia-Cachexia", "dusty_plum", "gdf15_gfral", ["gdf15", "cachexia", "aging"], ["PR:000007918"]),
            ("adk_gdf15_mito_isr_stress", "Mitochondrial Integrated Stress Response ATF4-GDF15 Mitokine", "slate_blue", "gdf15_gfral", ["mitokine", "gdf15", "atf4"], ["PR:000007918"]),
            ("adk_amylin_area_postrema", "Beta-Cell Amylin Hindbrain Calcitonin-RAMP Satiety Axis", "muted_ochre", "gdf15_gfral", ["amylin", "area_postrema", "satiety"], ["GO:0042755"]),
            ("adk_enteroendocrine_l_cell", "Ileal Enteroendocrine L-Cell Nutrient Sensing and GLP-1/PYY", "sage_teal", "enteroendocrine_l_cell", ["l_cell", "glp1", "pyy", "enteroendocrine"], ["CL:0002279"]),
            ("adk_duodenal_k_cell_gip", "Duodenal Enteroendocrine K-Cell Lipid-Triggered GIP Secretion", "muted_ochre", "enteroendocrine_l_cell", ["k_cell", "gip", "incretin"], ["CL:0002280"]),
            ("adk_i_cell_cck_gallbladder", "Duodenal I-Cell Fat-Sensing CCK Gallbladder and Satiety Axis", "terracotta", "enteroendocrine_l_cell", ["cck", "i_cell", "gallbladder"], ["CL:0002278"]),
            ("adk_l_cell_tgr5_scfa_ffar2", "Microbial SCFA FFAR2/3 and Bile Acid TGR5 L-Cell GLP-1 Trigger", "slate_blue", "enteroendocrine_l_cell", ["ffar2", "tgr5", "scfa", "l_cell"], ["CL:0002279"]),
            ("adk_oxyntomodulin_glicentin", "L-Cell Proglucagon Processing to GLP-1, GLP-2, and Oxyntomodulin", "dusty_plum", "enteroendocrine_l_cell", ["oxyntomodulin", "glp2", "proglucagon"], ["CL:0002279"]),
        ],
    ))

    # 7. pancreatic_islet_architecture (25)
    entries.extend(_make_entries(
        "pancreatic_islet_architecture", "cells-immune", "Pancreatic Islet of Langerhans Architecture",
        [
            ("isl_human_mosaic_langerhans", "Human Pancreatic Islet Intermingled Alpha, Beta, Delta Mosaic", "slate_blue", "human_mosaic_islet", ["islet_of_langerhans", "beta_cell", "alpha_cell", "delta_cell"], ["UBERON:0000006"]),
            ("isl_capillary_fenestrated", "Intra-Islet Fenestrated Capillary Microvascular Architecture", "terracotta", "human_mosaic_islet", ["islet_vasculature", "pericyte", "endothelium"], ["UBERON:0000006"]),
            ("isl_beta_hub_pacemaker", "Electrically Coupled Connexin-36 Beta-Cell Hub Pacemaker Network", "sage_teal", "human_mosaic_islet", ["cx36", "beta_cell_hub", "calcium_wave"], ["CL:0000169"]),
            ("isl_pp_gamma_epsilon_cells", "Pancreatic Islet Minority PP-Gamma and Ghrelin-Epsilon Cells", "dusty_plum", "human_mosaic_islet", ["pp_cell", "epsilon_cell", "islet"], ["UBERON:0000006"]),
            ("isl_stem_derived_sc_islet", "Pluripotent Stem-Cell-Derived SC-Islet Organoid Architecture", "muted_ochre", "human_mosaic_islet", ["sc_islet", "organoid", "beta_cell"], ["UBERON:0000006"]),
            ("isl_rodent_core_mantle", "Murine Pancreatic Islet Central Beta Core and Peripheral Alpha Mantle", "slate_blue", "rodent_mantle_islet", ["rodent_islet", "beta_core", "alpha_mantle"], ["UBERON:0000006"]),
            ("isl_mantle_to_core_flow", "Core-to-Mantle Islet Microvascular Perfusion Directionality", "terracotta", "rodent_mantle_islet", ["islet_perfusion", "microcirculation"], ["UBERON:0000006"]),
            ("isl_pregnancy_beta_expand", "Gestational Prolactin-Driven Beta-Cell Mass Expansion Islet", "sage_teal", "rodent_mantle_islet", ["beta_proliferation", "pregnancy", "islet"], ["CL:0000169"]),
            ("isl_obesity_islet_hypertrophy", "Compensatory Insulin-Resistant Islet Hyperplasia", "muted_ochre", "rodent_mantle_islet", ["islet_hyperplasia", "insulin_resistance"], ["UBERON:0000006"]),
            ("isl_peri_islet_schwann", "Peri-Islet Autonomic Innervation and Schwann Cell Glial Sheath", "dusty_plum", "rodent_mantle_islet", ["islet_innervation", "schwann_cell"], ["UBERON:0000006"]),
            ("isl_delta_somatostatin_loop", "Delta-Cell Filopodial Somatostatin Paracrine Brake on Alpha and Beta", "dusty_plum", "paracrine_delta_loop", ["delta_cell", "somatostatin", "paracrine"], ["CL:0000173"]),
            ("isl_urocortin3_beta_delta", "Beta-Cell Urocortin-3 Activating Delta-Cell Somatostatin Feedback", "sage_teal", "paracrine_delta_loop", ["urocortin3", "delta_cell", "feedback"], ["CL:0000173"]),
            ("isl_alpha_glp1_paracrine", "Intra-Islet Alpha-Cell Glucagon/GLP-1 Priming of Beta-Cell cAMP", "terracotta", "paracrine_delta_loop", ["alpha_to_beta", "paracrine", "glucagon"], ["CL:0000171"]),
            ("isl_beta_gaba_alpha_brake", "Beta-Cell Co-Secreted GABA and Zn2+ Inhibiting Alpha-Cell Glucagon", "slate_blue", "paracrine_delta_loop", ["gaba", "zinc", "paracrine_inhibition"], ["CL:0000169"]),
            ("isl_insulin_auto_paracrine", "Intra-Islet Insulin Suppression of Neighboring Alpha Cells", "muted_ochre", "paracrine_delta_loop", ["insulin", "alpha_cell", "paracrine"], ["CL:0000169"]),
            ("isl_t1d_cd8_insulitis", "Type 1 Diabetes Autoimmune CD8+ T-Cell Peri- and Intra-Insulitis", "terracotta", "t1d_insulitis_infiltrate", ["t1d", "insulitis", "cd8_t_cell", "autoimmunity"], ["DOID:9744"]),
            ("isl_t1d_beta_depletion", "Advanced T1D Pseudo-Atrophic Islet Selective Beta-Cell Loss", "dusty_plum", "t1d_insulitis_infiltrate", ["t1d", "beta_loss", "autoimmune"], ["DOID:9744"]),
            ("isl_t1d_islet_autoantibody", "Preclinical Stage 1 T1D GAD65/IA-2/ZnT8 Autoimmune Attack", "slate_blue", "t1d_insulitis_infiltrate", ["autoantibody", "gad65", "znt8", "t1d"], ["DOID:9744"]),
            ("isl_t1d_macrophage_il1b", "Islet-Resident Macrophage IL-1beta and IFN-gamma Cytokine Stress", "muted_ochre", "t1d_insulitis_infiltrate", ["islet_macrophage", "il1b", "insulitis"], ["DOID:9744"]),
            ("isl_teplizumab_cd3_protect", "Anti-CD3 Immunomodulation Preserving Residual Islet Beta Cells", "sage_teal", "t1d_insulitis_infiltrate", ["anti_cd3", "t1d_prevention", "beta_cell"], ["DOID:9744"]),
            ("isl_t2d_iapp_amyloid", "Type 2 Diabetes Extracellular IAPP (Amylin) Islet Amyloidosis", "dusty_plum", "t2d_islet_amyloid", ["iapp", "islet_amyloid", "t2d"], ["DOID:9352"]),
            ("isl_t2d_beta_dediff", "Metabolic Stress Beta-Cell Dedifferentiation Loss of MafA/Nkx6.1", "muted_ochre", "t2d_islet_amyloid", ["dedifferentiation", "mafa", "beta_cell", "t2d"], ["DOID:9352"]),
            ("isl_t2d_senescent_beta", "Aged and T2D p16INK4a+ Senescent Beta-Cell Accumulation", "terracotta", "t2d_islet_amyloid", ["senescent_beta", "p16", "t2d", "aging"], ["DOID:9352"]),
            ("isl_t2d_islet_fibrosis", "Chronic T2D Perivascular Islet Fibrosis and Stellate Activation", "lab_graphite", "t2d_islet_amyloid", ["islet_fibrosis", "t2d", "ecm"], ["DOID:9352"]),
            ("isl_t2d_alpha_beta_transdiff", "Chronic Hyperglycemia Beta-to-Alpha Lineage Plasticity", "slate_blue", "t2d_islet_amyloid", ["transdifferentiation", "beta_cell", "alpha_cell"], ["DOID:9352"]),
        ],
    ))

    # 8. beta_cell_glut2_exocytosis (25)
    entries.extend(_make_entries(
        "beta_cell_glut2_exocytosis", "receptors-membranes", "Beta-Cell Stimulus-Secretion Coupling",
        [
            ("bet_gsis_canonical_couple", "Beta-Cell GSIS: GLUT2 -> ATP -> KATP Closure -> CaV -> Insulin", "slate_blue", "high_glucose_exocytosis", ["gsis", "glut2", "katp", "insulin_secretion"], ["GO:0030073"]),
            ("bet_glucokinase_sensor", "Glucokinase (GCK) Glucose Sensor Driving Mitochondrial ATP/ADP", "sage_teal", "high_glucose_exocytosis", ["glucokinase", "gck", "glucose_sensing"], ["GO:0030073"]),
            ("bet_mito_pyruvate_shuttle", "Beta-Cell Mitochondrial Malate-Aspartate and Citrate-PEP Shuttle", "muted_ochre", "high_glucose_exocytosis", ["mitochondria", "atp", "anaplerosis"], ["GO:0030073"]),
            ("bet_snare_syntaxin_dock", "Ca2+-Synaptotagmin-7 SNARE Insulin Granule Exocytosis", "terracotta", "high_glucose_exocytosis", ["snare", "synaptotagmin", "exocytosis"], ["GO:0030073"]),
            ("bet_zinc_insulin_hexamer", "ZnT8 Zinc-Insulin Crystalline Hexamer Dense-Core Granule", "dusty_plum", "high_glucose_exocytosis", ["znt8", "insulin_hexamer", "c_peptide"], ["GO:0030073"]),
            ("bet_fasting_katp_open", "Fasting Low-Glucose Open KATP Channel Hyperpolarized Beta Cell", "slate_blue", "low_glucose_katp_open", ["katp_open", "fasting", "hyperpolarization"], ["GO:0030073"]),
            ("bet_diazoxide_katp_opener", "Diazoxide Pharmacologic KATP Opening Suppressing Insulin", "lab_graphite", "low_glucose_katp_open", ["diazoxide", "katp", "hyperinsulinism"], ["GO:0030073"]),
            ("bet_kir62_neonatal_dm", "Activating Kir6.2 (KCNJ11) Mutation Neonatal Diabetes KATP", "terracotta", "low_glucose_katp_open", ["kcnj11", "neonatal_diabetes", "katp"], ["MONDO:0016391"]),
            ("bet_somatostatin_girks", "Somatostatin SSTR-Activated K+ Efflux Hyperpolarizing Beta Cell", "dusty_plum", "low_glucose_katp_open", ["somatostatin", "girk", "beta_cell"], ["GO:0030073"]),
            ("bet_epinephrine_alpha2_stop", "Adrenergic Alpha-2A Gi Suppression of Beta-Cell Exocytosis", "muted_ochre", "low_glucose_katp_open", ["alpha2a_ar", "epinephrine", "insulin_brake"], ["GO:0030073"]),
            ("bet_sulfonylurea_sur1_bind", "Sulfonylurea Binding SUR1 Subunit Closing KATP Independently", "muted_ochre", "sulfonylurea_closure", ["sulfonylurea", "sur1", "abcc8", "katp"], ["GO:0030073"]),
            ("bet_meglitinide_rapid_close", "Rapid-Acting Meglitinide SUR1 Closure for Prandial Insulin", "sage_teal", "sulfonylurea_closure", ["meglitinide", "sur1", "prandial"], ["GO:0030073"]),
            ("bet_congenital_hi_sur1_loss", "Loss-of-Function ABCC8/SUR1 Congenital Hyperinsulinism", "terracotta", "sulfonylurea_closure", ["hyperinsulinism", "abcc8", "katp"], ["MONDO:0015900"]),
            ("bet_gck_activator_sensitize", "Allosteric Glucokinase Activator Lowering Glucose Threshold", "slate_blue", "sulfonylurea_closure", ["gck_activator", "gsis", "t2d"], ["GO:0030073"]),
            ("bet_ffar1_gpr40_amplify", "Free Fatty Acid GPR40/FFAR1 Gq Amplification of Ca2+ Exocytosis", "dusty_plum", "sulfonylurea_closure", ["gpr40", "ffar1", "insulin_secretion"], ["GO:0030073"]),
            ("bet_first_phase_rrp_burst", "First-Phase Biphasic Insulin Release Readily Releasable Pool", "terracotta", "first_second_phase", ["first_phase", "rrp", "biphasic_insulin"], ["GO:0030073"]),
            ("bet_second_phase_actin", "Second-Phase Sustained Insulin Reserve Pool Actin Remodeling", "slate_blue", "first_second_phase", ["second_phase", "actin", "reserve_pool"], ["GO:0030073"]),
            ("bet_glut1_human_beta_entry", "Human Beta-Cell GLUT1/GLUT3 Facilitated Glucose Entry", "sage_teal", "first_second_phase", ["glut1", "human_beta_cell", "glucose"], ["GO:0030073"]),
            ("bet_cav12_ltype_microdomain", "L-Type CaV1.2 Channel Nanodomain Coupled to Docked Granules", "muted_ochre", "first_second_phase", ["cav1_2", "calcium_nanodomain", "exocytosis"], ["GO:0030073"]),
            ("bet_proinsulin_pc1_pc2", "Secretory Granule PC1/3-PC2 Proinsulin Cleavage to Insulin + C-Peptide", "dusty_plum", "first_second_phase", ["proinsulin", "c_peptide", "pcsk1"], ["GO:0030073"]),
            ("bet_glucotoxicity_mito_fail", "Chronic Hyperglycemia Glucotoxicity Blunted Mitochondrial ATP", "terracotta", "glucotoxicity_exhaustion", ["glucotoxicity", "beta_exhaustion", "t2d"], ["DOID:9352"]),
            ("bet_glucolipotoxicity_er", "Glucolipotoxicity Palmitate-Induced Beta-Cell ER Exhaustion", "dusty_plum", "glucotoxicity_exhaustion", ["glucolipotoxicity", "er_stress", "beta_cell"], ["DOID:9352"]),
            ("bet_first_phase_loss_t2d", "Early T2D Selective Loss of First-Phase Insulin Secretion", "lab_graphite", "glucotoxicity_exhaustion", ["first_phase_loss", "prediabetes", "t2d"], ["DOID:9352"]),
            ("bet_proinsulin_misfold_mody", "INS Gene Proinsulin Misfolding ER-Associated Beta-Cell Failure", "muted_ochre", "glucotoxicity_exhaustion", ["mody", "proinsulin_misfolding", "upr"], ["MONDO:0018911"]),
            ("bet_glut2_internalized_t2d", "Metabolic Stress Downregulation of Beta-Cell Surface GLUT2", "slate_blue", "glucotoxicity_exhaustion", ["glut2_loss", "t2d", "beta_cell"], ["DOID:9352"]),
        ],
    ))

    # 9. incretin_glp1_gip_receptors (25)
    entries.extend(_make_entries(
        "incretin_glp1_gip_receptors", "receptors-membranes", "GLP-1, GIP & Glucagon Incretin Receptors",
        [
            ("inc_glp1r_classb_gpcr", "GLP-1R Class B GPCR Extracellular Domain Clasp and Gs-cAMP", "sage_teal", "glp1r_gas_camp", ["glp1r", "class_b_gpcr", "camp", "incretin"], ["GO:0007186"]),
            ("inc_glp1r_epac2_pka_amp", "GLP-1R cAMP Dual PKA and Epac2-Rap1 Insulin Amplification", "slate_blue", "glp1r_gas_camp", ["epac2", "pka", "glp1r", "insulin"], ["GO:0007186"]),
            ("inc_glp1_acylated_albumin", "Fatty-Acylated Long-Acting GLP-1 Receptor Agonist Binding", "muted_ochre", "glp1r_gas_camp", ["glp1_agonist", "acylated_peptide", "gpcr"], ["GO:0007186"]),
            ("inc_oral_small_mol_glp1r", "Non-Peptide Small-Molecule Oral GLP-1R Orthosteric Agonist", "dusty_plum", "glp1r_gas_camp", ["small_molecule_glp1r", "oral_incretin"], ["GO:0007186"]),
            ("inc_glp1r_creb_beta_survive", "GLP-1R cAMP-PKA-CREB Beta-Cell Pro-Survival Transcription", "terracotta", "glp1r_gas_camp", ["creb", "glp1r", "beta_survival"], ["GO:0007186"]),
            ("inc_dual_gip_glp1_twincretin", "Dual GIP/GLP-1 Unimolecular Twincretin Co-Agonist Signaling", "dusty_plum", "dual_gip_glp1", ["gipr", "glp1r", "dual_agonist", "twincretin"], ["GO:0007186"]),
            ("inc_gipr_adipose_buffer", "Adipocyte GIPR Signaling Enhancing Lipid Buffering and Sensitivity", "muted_ochre", "dual_gip_glp1", ["gipr", "adipose", "insulin_sensitivity"], ["GO:0007186"]),
            ("inc_gip_cns_antiemetic", "Hindbrain GIPR Engagement Attenuating GLP-1R Nausea Circuit", "sage_teal", "dual_gip_glp1", ["gipr", "area_postrema", "tolerability"], ["GO:0007186"]),
            ("inc_dual_glp1_glucagon", "Dual GLP-1R/GCGR Co-Agonist Driving Hepatic Lipid Oxidation", "terracotta", "dual_gip_glp1", ["glp1r", "gcgr", "mash", "steatosis"], ["GO:0007186"]),
            ("inc_gipr_antag_glp1_conj", "GIPR-Antagonist Antibody Conjugated to GLP-1R Agonist", "slate_blue", "dual_gip_glp1", ["gipr_antagonist", "glp1_conjugate"], ["GO:0007186"]),
            ("inc_triple_glp1_gip_gcgr", "Triple GLP-1R / GIPR / GCGR Tri-Agonist Metabolic Synergy", "terracotta", "triple_gcgr_agonist", ["tri_agonist", "glp1r", "gipr", "gcgr"], ["GO:0007186"]),
            ("inc_gcgr_hepatic_energy_exp", "Tri-Agonist GCGR Component Increasing Energy Expenditure and FAO", "muted_ochre", "triple_gcgr_agonist", ["gcgr", "energy_expenditure", "fao"], ["GO:0007186"]),
            ("inc_glp1_amylin_coagonist", "Combined GLP-1R Agonist and Long-Acting Amylin Receptor Axis", "dusty_plum", "triple_gcgr_agonist", ["glp1r", "amylin", "satiety"], ["GO:0007186"]),
            ("inc_glp1_fgf21_fusion", "Bifunctional GLP-1R and FGF21 Endocrine Fusion Agonist", "sage_teal", "triple_gcgr_agonist", ["glp1r", "fgf21", "mash"], ["GO:0007186"]),
            ("inc_classb_ramp_modulate", "Class B GPCR RAMP Co-Receptor Ligand Selectivity Modulation", "slate_blue", "triple_gcgr_agonist", ["ramp", "class_b_gpcr", "amylin"], ["GO:0007186"]),
            ("inc_dpp4_cleave_glp1_936", "DPP-4 Dipeptidyl Peptidase Cleavage of Active GLP-1(7-36)", "terracotta", "dpp4_cleavage_inact", ["dpp4", "glp1_inactivation", "proteolysis"], ["GO:0006508"]),
            ("inc_dpp4_inhibitor_shield", "DPP-4 Inhibitor Preserving Endogenous Intact GLP-1 and GIP", "sage_teal", "dpp4_cleavage_inact", ["dpp4_inhibitor", "incretin_effect"], ["GO:0006508"]),
            ("inc_dpp4_resistant_ala8", "Position-8 Aib/Gly Substitution Conferring DPP-4 Resistance", "slate_blue", "dpp4_cleavage_inact", ["dpp4_resistant", "peptide_engineering"], ["GO:0007186"]),
            ("inc_nep2411_incretin_clear", "Neutral Endopeptidase NEP 24.11 Renal Incretin Clearance", "lab_graphite", "dpp4_cleavage_inact", ["nep", "incretin_clearance"], ["GO:0006508"]),
            ("inc_blunted_incretin_t2d", "Type 2 Diabetes Blunted GIP-Beta-Cell Incretin Effect", "muted_ochre", "dpp4_cleavage_inact", ["incretin_effect", "gip_resistance", "t2d"], ["DOID:9352"]),
            ("inc_biased_gs_low_arrestin", "G-Protein-Biased GLP-1R Agonist Minimizing Beta-Arrestin-2", "sage_teal", "biased_arrestin_recycle", ["biased_agonism", "beta_arrestin", "glp1r"], ["GO:0007186"]),
            ("inc_glp1r_endosomal_camp", "Internalized Endosomal GLP-1R Sustained Intracellular cAMP", "dusty_plum", "biased_arrestin_recycle", ["endosomal_signaling", "glp1r", "camp"], ["GO:0007186"]),
            ("inc_glp1r_resensitize_recyc", "Rapid GLP-1R Endocytic Recycling Restoring Surface Density", "slate_blue", "biased_arrestin_recycle", ["receptor_recycling", "glp1r"], ["GO:0007186"]),
            ("inc_glp1r_lysosomal_down", "Full-Arrestin GLP-1R Lysosomal Degradation Desensitization", "terracotta", "biased_arrestin_recycle", ["receptor_degradation", "beta_arrestin"], ["GO:0007186"]),
            ("inc_gipr_rapid_desensitize", "Sustained Agonist GIPR Internalization Functional Antagonism", "muted_ochre", "biased_arrestin_recycle", ["gipr", "internalization", "desensitization"], ["GO:0007186"]),
        ],
    ))

    # 10. incretin_multiorgan_axis (25)
    entries.extend(_make_entries(
        "incretin_multiorgan_axis", "animals-anatomy", "Multi-Organ Incretin Physiology",
        [
            ("imo_gut_brain_vagal_satiety", "Gut-to-Brain Vagal Afferent and Arcuate GLP-1 Satiety Axis", "slate_blue", "gut_brain_satiety", ["gut_brain_axis", "glp1", "satiety", "vagus"], ["GO:0042755"]),
            ("imo_nts_preproglucagon", "Brainstem NTS Preproglucagon (PPG) Central GLP-1 Circuit", "dusty_plum", "gut_brain_satiety", ["nts", "ppg_neuron", "glp1"], ["UBERON:0002298"]),
            ("imo_mesolimbic_reward_damp", "GLP-1R Modulation of VTA-NAc Mesolimbic Food Reward Craving", "sage_teal", "gut_brain_satiety", ["reward_circuit", "glp1r", "vta"], ["GO:0042755"]),
            ("imo_circumventricular_ap", "Area Postrema Circumventricular Window Sensing Circulating GLP-1", "terracotta", "gut_brain_satiety", ["area_postrema", "cvo", "glp1"], ["UBERON:0002162"]),
            ("imo_neuroinflam_glp1_shield", "CNS Microglial GLP-1R Anti-Neuroinflammatory Protection", "muted_ochre", "gut_brain_satiety", ["neuroprotection", "glp1r", "microglia"], ["GO:0042755"]),
            ("imo_pancreas_liver_incretin", "Incretin Pancreas-to-Liver Portal Insulin/Glucagon Ratio Reset", "sage_teal", "pancreas_liver_axis", ["pancreas_liver", "incretin", "hgp"], ["GO:0042593"]),
            ("imo_incretin_mash_resolve", "Incretin Therapy Indirect and Direct Hepatic Steatosis Resolution", "muted_ochre", "pancreas_liver_axis", ["mash", "glp1", "steatosis_resolution"], ["MONDO:0013209"]),
            ("imo_portal_glp1_sensor", "Hepatic Portal Vein GLP-1R Neural Glucose Sensing", "slate_blue", "pancreas_liver_axis", ["portal_vein", "glp1r", "glucose_sensing"], ["GO:0042593"]),
            ("imo_glucagon_suppression", "Glucose-Dependent GLP-1 Suppression of Postprandial Glucagon", "terracotta", "pancreas_liver_axis", ["glucagon_suppression", "postprandial", "glp1"], ["GO:0042593"]),
            ("imo_adipose_remodeled_loss", "Incretin-Driven Visceral and Ectopic Lipid Depot Reduction", "dusty_plum", "pancreas_liver_axis", ["visceral_fat", "incretin", "weight_loss"], ["GO:0042593"]),
            ("imo_ileal_brake_gastric", "Ileal Brake GLP-1 and PYY Delayed Gastric Emptying", "terracotta", "gastric_emptying_brake", ["ileal_brake", "gastric_emptying", "glp1"], ["GO:0030421"]),
            ("imo_postprandial_excursion", "Blunted Postprandial Glucose Excursion via Gastric Slowing", "slate_blue", "gastric_emptying_brake", ["postprandial_glucose", "gastric_emptying"], ["GO:0042593"]),
            ("imo_tachyphylaxis_vagal", "Long-Acting GLP-1R Vagal Gastric-Emptying Tachyphylaxis", "lab_graphite", "gastric_emptying_brake", ["tachyphylaxis", "gastric_emptying", "glp1"], ["GO:0030421"]),
            ("imo_chylomicron_apob48_drop", "Enterocyte GLP-1R Reduction of Postprandial Chylomicron ApoB48", "muted_ochre", "gastric_emptying_brake", ["chylomicron", "apob48", "enterocyte"], ["GO:0006629"]),
            ("imo_glp2_mucosal_trophic", "Intestinal GLP-2R Crypt Proliferation and Barrier Trophic Effect", "sage_teal", "gastric_emptying_brake", ["glp2", "intestinal_barrier", "trophic"], ["GO:0030421"]),
            ("imo_cardiorenal_glp1_protect", "Cardiorenal GLP-1R Protection: Endothelium, Heart, and Kidney", "terracotta", "cardiorenal_incretin", ["cardiorenal", "glp1r", "mace_reduction"], ["GO:0003013"]),
            ("imo_renal_nhe3_natriuresis", "Proximal Tubule GLP-1R NHE3 Inhibition Promoting Natriuresis", "slate_blue", "cardiorenal_incretin", ["nhe3", "natriuresis", "kidney", "glp1r"], ["GO:0003092"]),
            ("imo_atherosclerosis_plaque", "Vascular Macrophage GLP-1R Attenuation of Atherosclerotic Plaque", "dusty_plum", "cardiorenal_incretin", ["atherosclerosis", "glp1r", "anti_inflammatory"], ["DOID:1936"]),
            ("imo_hfpef_epicardial_fat", "Incretin Reduction of Epicardial Adipose Tissue in HFpEF", "sage_teal", "cardiorenal_incretin", ["hfpef", "epicardial_fat", "incretin"], ["GO:0003013"]),
            ("imo_glomerular_hyperfilt", "Diabetic Kidney Disease GLP-1R Albuminuria Reduction", "muted_ochre", "cardiorenal_incretin", ["dkd", "albuminuria", "glp1r"], ["DOID:557"]),
            ("imo_rygb_incretin_surge", "Roux-en-Y Gastric Bypass Accelerated Distal L-Cell GLP-1 Surge", "sage_teal", "bariatric_incretin_surge", ["rygb", "bariatric_surgery", "glp1_surge"], ["GO:0042593"]),
            ("imo_sleeve_gastrectomy_ba", "Vertical Sleeve Gastrectomy Bile Acid-FXR-GLP-1 Remission", "slate_blue", "bariatric_incretin_surge", ["vsg", "bariatric", "fxr", "glp1"], ["GO:0042593"]),
            ("imo_post_bariatric_hypo", "Post-Bariatric Exaggerated GLP-1 Reactive Hypoglycemia", "terracotta", "bariatric_incretin_surge", ["pbh", "glp1", "hypoglycemia"], ["GO:0042593"]),
            ("imo_nutrient_bypass_k_l", "Proximal-to-Distal Nutrient Rerouting Amplifying Incretin Tone", "muted_ochre", "bariatric_incretin_surge", ["nutrient_sensing", "l_cell", "bariatric"], ["GO:0042593"]),
            ("imo_t2d_metabolic_remission", "Metabolic Surgery Rapid Weight-Independent Glycemic Remission", "dusty_plum", "bariatric_incretin_surge", ["t2d_remission", "incretin", "beta_cell"], ["DOID:9352"]),
        ],
    ))

    # 11. insulin_receptor_pi3k_akt (25)
    entries.extend(_make_entries(
        "insulin_receptor_pi3k_akt", "receptors-membranes", "Insulin Receptor Signaling & Insulin Resistance",
        [
            ("ins_rtk_pi3k_akt_core", "Insulin Receptor Alpha2-Beta2 RTK -> IRS1 -> PI3K -> Akt", "slate_blue", "canonical_pi3k_akt", ["insulin_receptor", "irs1", "pi3k", "akt"], ["GO:0008286"]),
            ("ins_pdk1_mtorc2_akt_dual", "Dual Akt Phosphorylation by PDK1 (T308) and mTORC2 (S473)", "sage_teal", "canonical_pi3k_akt", ["pdk1", "mtorc2", "akt"], ["GO:0008286"]),
            ("ins_pip2_to_pip3_pten", "PI3K PIP2-to-PIP3 Conversion Counter-Regulated by PTEN", "muted_ochre", "canonical_pi3k_akt", ["pip3", "pten", "pi3k"], ["GO:0008286"]),
            ("ins_ptp1b_rtk_dephos", "ER-Anchored PTP1B Tyrosine Phosphatase Turning Off INSR", "lab_graphite", "canonical_pi3k_akt", ["ptp1b", "insr", "dephosphorylation"], ["GO:0008286"]),
            ("ins_igf1r_hybrid_dimer", "Insulin / IGF-1 Hybrid Heterotetrameric Receptor Signaling", "dusty_plum", "canonical_pi3k_akt", ["igf1r", "insr", "hybrid_receptor"], ["GO:0048009"]),
            ("ins_akt_foxo1_export", "Akt Phosphorylation Driving FoxO1 Nuclear Exclusion (14-3-3)", "sage_teal", "foxo1_nuclear_export", ["foxo1", "akt", "gluconeogenesis_brake"], ["GO:0008286"]),
            ("ins_pepck_g6pase_repress", "FoxO1 Nuclear Export Repressing Hepatic PEPCK and G6Pase", "slate_blue", "foxo1_nuclear_export", ["pepck", "g6pase", "foxo1"], ["GO:0006094"]),
            ("ins_selective_hep_ir_foxo", "Selective Hepatic Insulin Resistance: Active SREBP-1c + Unchecked FoxO1", "terracotta", "foxo1_nuclear_export", ["selective_ir", "foxo1", "srebp1c"], ["DOID:9352"]),
            ("ins_akt_tsc2_mtorc1_on", "Insulin-Akt Phosphorylation of TSC2 Activating Anabolic mTORC1", "muted_ochre", "foxo1_nuclear_export", ["tsc2", "mtorc1", "insulin"], ["GO:0008286"]),
            ("ins_srebp1c_scap_lipogen", "Insulin-mTORC1-Driven SREBP-1c Hepatic Lipogenic Program", "dusty_plum", "foxo1_nuclear_export", ["srebp1c", "lipogenesis", "insulin"], ["GO:0008286"]),
            ("ins_akt_gsk3b_glycogen", "Akt Inhibition of GSK3beta Activating Glycogen Synthase", "muted_ochre", "glycogen_synthase_on", ["gsk3b", "glycogen_synthase", "glycogenesis"], ["GO:0005978"]),
            ("ins_pp1_glycogen_target", "Protein Phosphatase-1 (PP1) Dephosphorylating Glycogen Synthase", "sage_teal", "glycogen_synthase_on", ["pp1", "glycogen", "insulin"], ["GO:0005978"]),
            ("ins_hepatic_glycogen_store", "Postprandial Hepatic Glycogen Branching Storage Pool", "slate_blue", "glycogen_synthase_on", ["hepatic_glycogen", "postprandial"], ["GO:0005978"]),
            ("ins_muscle_glycogen_synth", "Insulin-Stimulated Skeletal Muscle Glycogen Repletion", "dusty_plum", "glycogen_synthase_on", ["muscle_glycogen", "gys1"], ["GO:0005978"]),
            ("ins_g6p_allosteric_gys", "Glucose-6-Phosphate Allosteric Activation of Glycogen Synthase", "terracotta", "glycogen_synthase_on", ["g6p", "glycogen_synthase"], ["GO:0005978"]),
            ("ins_dag_pkce_thr1160", "sn-1,2-DAG Activation of PKC-Epsilon Phosphorylating INSR Thr1160", "terracotta", "lipotoxic_ir_block", ["dag", "pkc_epsilon", "insulin_resistance"], ["DOID:9352"]),
            ("ins_ceramide_pp2a_akt", "C16:0 Ceramide Activating PP2A and PKC-Zeta Blocking Akt", "dusty_plum", "lipotoxic_ir_block", ["ceramide", "pp2a", "akt_block"], ["DOID:9352"]),
            ("ins_jnk_ikkb_ser_irs1", "Inflammatory TNF-JNK/IKKbeta Inhibitory Ser307-IRS1 Block", "muted_ochre", "lipotoxic_ir_block", ["jnk", "ikkb", "irs1_serine", "inflammation"], ["DOID:9352"]),
            ("ins_s6k1_negative_irs1", "Chronic Hyperinsulinemia mTORC1-S6K1 Feedback Block on IRS1", "slate_blue", "lipotoxic_ir_block", ["s6k1", "irs1", "hyperinsulinemia"], ["GO:0008286"]),
            ("ins_bcaa_mtorc1_ir_link", "Elevated Branched-Chain Amino Acids Driving IRS1 Desensitization", "lab_graphite", "lipotoxic_ir_block", ["bcaa", "insulin_resistance", "mtorc1"], ["DOID:9352"]),
            ("ins_shc_grb2_ras_erk", "Insulin Receptor Mitogenic Shc-Grb2-SOS-Ras-RAF-MEK-ERK Branch", "dusty_plum", "mapk_mitogenic_branch", ["mapk", "erk", "insulin_mitogenic"], ["GO:0008286"]),
            ("ins_hyperins_pathway_bias", "Insulin Resistance Pathway-Selective Preserved MAPK Mitogenesis", "terracotta", "mapk_mitogenic_branch", ["hyperinsulinemia", "mapk", "cancer_link"], ["GO:0008286"]),
            ("ins_endothelial_enos_et1", "Vascular Endothelial Insulin eNOS (PI3K) vs ET-1 (MAPK) Balance", "slate_blue", "mapk_mitogenic_branch", ["enos", "endothelin_1", "vascular_ir"], ["GO:0008286"]),
            ("ins_insra_fetal_mitogen", "Insulin Receptor Isoform A (INSR-A) IGF-2 Mitogenic Signaling", "sage_teal", "mapk_mitogenic_branch", ["insr_a", "igf2", "mitogenic"], ["GO:0008286"]),
            ("ins_cbl_cap_tc10_branch", "CAP-Cbl-TC10 Lipid-Raft Insulin Signaling Microdomain", "muted_ochre", "mapk_mitogenic_branch", ["cbl", "tc10", "insulin_signaling"], ["GO:0008286"]),
        ],
    ))

    # 12. glucagon_counterregulation (25)
    entries.extend(_make_entries(
        "glucagon_counterregulation", "signaling-arrows", "Glucagon & Counter-Regulatory Glucose Production",
        [
            ("glc_hepatic_gluconeogen", "Glucagon GCGR-cAMP-PKA-CREB Hepatic Gluconeogenesis", "terracotta", "hepatic_gluconeogenesis", ["glucagon", "gluconeogenesis", "pepck", "liver"], ["GO:0006094"]),
            ("glc_crtc2_creb_pgc1a", "Fasting Glucagon CRTC2 Nuclear Entry Activating PGC-1alpha", "muted_ochre", "hepatic_gluconeogenesis", ["crtc2", "creb", "pgc1a"], ["GO:0006094"]),
            ("glc_amino_acid_urea_cycle", "Liver-Alpha-Cell Axis: Glucagon Driving Ureagenesis and Amino Acid Catabolism", "sage_teal", "hepatic_gluconeogenesis", ["urea_cycle", "amino_acids", "glucagon"], ["GO:0000050"]),
            ("glc_pyruvate_carboxylase", "Acetyl-CoA Allosteric Activation of Mitochondrial Pyruvate Carboxylase", "slate_blue", "hepatic_gluconeogenesis", ["pyruvate_carboxylase", "acetyl_coa", "gluconeogenesis"], ["GO:0006094"]),
            ("glc_metformin_mito_gpd2", "Metformin Redox Inhibition of Mitochondrial GPD2 Gluconeogenesis", "dusty_plum", "hepatic_gluconeogenesis", ["metformin", "gpd2", "gluconeogenesis_block"], ["CHEBI:6801"]),
            ("glc_glycogenolysis_pka", "Glucagon cAMP-PKA-Phosphorylase Kinase Hepatic Glycogenolysis", "terracotta", "glycogenolysis_cascade", ["glycogenolysis", "pygl", "glucagon"], ["GO:0005980"]),
            ("glc_pfk2_fbpase2_switch", "PKA Phosphorylation of PFK-2/FBPase-2 Lowering Fructose-2,6-BP", "slate_blue", "glycogenolysis_cascade", ["pfk2", "fbpase2", "f26bp"], ["GO:0006094"]),
            ("glc_g6pase_er_export", "Hepatic ER Glucose-6-Phosphatase Free Glucose Export via GLUT2", "muted_ochre", "glycogenolysis_cascade", ["g6pase", "glut2", "glucose_output"], ["GO:0006094"]),
            ("glc_ip3r1_ca_camkii", "Glucagon-Activated Hepatic IP3R1 Calcium-CaMKII Glucose Output", "dusty_plum", "glycogenolysis_cascade", ["ip3r1", "camkii", "glucagon"], ["GO:0005980"]),
            ("glc_glycogen_storage_gsd1", "Glucose-6-Phosphatase Deficiency Fasting Hypoglycemia Block", "lab_graphite", "glycogenolysis_cascade", ["gsd1", "g6pc", "glycogen"], ["MONDO:0009282"]),
            ("glc_cori_lactate_cycle", "Cori Cycle: Skeletal Muscle Lactate to Hepatic Gluconeogenesis", "slate_blue", "cori_lactate_cycle", ["cori_cycle", "lactate", "gluconeogenesis"], ["GO:0006094"]),
            ("glc_cahill_alanine_cycle", "Cahill Glucose-Alanine Cycle Muscle Proteolysis to Liver", "sage_teal", "cori_lactate_cycle", ["cahill_cycle", "alanine", "muscle_liver"], ["GO:0006094"]),
            ("glc_glycerol_adipose_liver", "Adipose Lipolytic Glycerol Flux into Hepatic Gluconeogenesis", "muted_ochre", "cori_lactate_cycle", ["glycerol", "aqp9", "gluconeogenesis"], ["GO:0006094"]),
            ("glc_renal_gluconeogenesis", "Renal Proximal Tubule Glutamine-Derived Fasting Gluconeogenesis", "dusty_plum", "cori_lactate_cycle", ["renal_gluconeogenesis", "glutamine", "fasting"], ["GO:0006094"]),
            ("glc_lactate_shuttle_mct", "Systemic MCT1/MCT4 Inter-Organ Lactate Fuel Shuttle", "terracotta", "cori_lactate_cycle", ["lactate_shuttle", "mct1", "mct4"], ["GO:0006096"]),
            ("glc_t2d_hyperglucagonemia", "Type 2 Diabetes Paradoxical Postprandial Alpha-Cell Hyperglucagonemia", "terracotta", "alpha_cell_hyperglucagon", ["hyperglucagonemia", "alpha_cell", "t2d"], ["DOID:9352"]),
            ("glc_hepatic_glucagon_res", "MASLD Hepatic Glucagon Resistance Driving Alpha-Cell Hyperplasia", "muted_ochre", "alpha_cell_hyperglucagon", ["glucagon_resistance", "masld", "alpha_cell"], ["MONDO:0013209"]),
            ("glc_dawn_phenomenon_hgp", "Early Morning Dawn Phenomenon GH/Cortisol-Driven Hepatic Glucose", "dusty_plum", "alpha_cell_hyperglucagon", ["dawn_phenomenon", "cortisol", "hgp"], ["GO:0042593"]),
            ("glc_sglt2i_glucagon_shift", "SGLT2 Inhibitor Glycosuria Shifting Insulin-to-Glucagon Ratio", "sage_teal", "alpha_cell_hyperglucagon", ["sglt2i", "glucagon", "ketogenesis"], ["GO:0042593"]),
            ("glc_gcgr_antagonist_block", "Glucagon Receptor Antagonist Lowering Fasting Hepatic Output", "slate_blue", "alpha_cell_hyperglucagon", ["gcgr_antagonist", "fasting_glucose"], ["GO:0042593"]),
            ("glc_hypoglycemia_rescue", "Multi-Hormone Hypoglycemia Counter-Regulation (Glucagon + Epi)", "sage_teal", "hypoglycemia_rescue", ["hypoglycemia", "counterregulation", "rescue"], ["GO:0042593"]),
            ("glc_haaf_impaired_awareness", "Hypoglycemia-Associated Autonomic Failure (HAAF) Blunted Rescue", "lab_graphite", "hypoglycemia_rescue", ["haaf", "hypoglycemia", "t1d"], ["DOID:9744"]),
            ("glc_vmh_glucose_sensing", "Ventromedial Hypothalamus Glucose-Inhibited Counter-Regulatory Neuron", "slate_blue", "hypoglycemia_rescue", ["vmh", "glucose_sensing", "hypoglycemia"], ["UBERON:0001935"]),
            ("glc_gh_cortisol_late_rescue", "Late-Phase Growth Hormone and Cortisol Prolonged Hypoglycemia Rescue", "muted_ochre", "hypoglycemia_rescue", ["growth_hormone", "cortisol", "counterregulation"], ["GO:0042593"]),
            ("glc_exogenous_glucagon_pen", "Emergency Exogenous Glucagon Rapid Hepatic Glycogen Release", "terracotta", "hypoglycemia_rescue", ["glucagon_rescue", "glycogenolysis", "emergency"], ["GO:0042593"]),
        ],
    ))

    # 13. adipocyte_white_beige_brown (25)
    entries.extend(_make_entries(
        "adipocyte_white_beige_brown", "cells-immune", "White, Beige & Brown Adipocyte Biology",
        [
            ("adp_white_unilocular_wat", "White Adipocyte Unilocular TAG Droplet and Flattened Peripheral Nucleus", "muted_ochre", "white_unilocular", ["white_adipocyte", "wat", "unilocular", "lipid_droplet"], ["CL:0000448"]),
            ("adp_subcutaneous_wat", "Insulin-Sensitive Subcutaneous White Adipocyte Lipid Sink", "sage_teal", "white_unilocular", ["subcutaneous_wat", "adipocyte"], ["CL:0000448"]),
            ("adp_visceral_omental_wat", "Metabolically Active Visceral Omental White Adipocyte", "terracotta", "white_unilocular", ["visceral_wat", "omental", "adipocyte"], ["CL:0000448"]),
            ("adp_bone_marrow_mat", "Bone Marrow Adipose Tissue (BMAT) Niche Unilocular Adipocyte", "slate_blue", "white_unilocular", ["bmat", "marrow_adipocyte", "bone"], ["CL:0000448"]),
            ("adp_pparg_adipogenesis", "PPAR-Gamma and C/EBP-Alpha Driven Preadipocyte Differentiation", "dusty_plum", "white_unilocular", ["pparg", "adipogenesis", "preadipocyte"], ["GO:0045444"]),
            ("adp_beige_brite_inducible", "Inducible Beige (Brite) Adipocyte Multilocular Browning Phenotype", "sage_teal", "beige_browning", ["beige_adipocyte", "browning", "multilocular"], ["CL:0017005"]),
            ("adp_prdm16_beige_switch", "PRDM16-PGC-1alpha Transcriptional White-to-Beige Conversion", "muted_ochre", "beige_browning", ["prdm16", "pgc1a", "beige_fat"], ["CL:0017005"]),
            ("adp_cold_browning_wat", "Cold-Acclimation Sympathetic Recruitment of Beige Adipocytes", "slate_blue", "beige_browning", ["cold_exposure", "browning", "beige"], ["GO:0050873"]),
            ("adp_whitening_reversion", "Thermoneutrality-Driven Beige-to-White Autophagic Mitophagy Reversion", "lab_graphite", "beige_browning", ["whitening", "beige_reversion", "mitophagy"], ["CL:0017005"]),
            ("adp_tzd_pparg_browning", "Thiazolidinedione PPAR-Gamma Stabilization of PRDM16 Browning", "dusty_plum", "beige_browning", ["tzd", "pparg", "browning"], ["CL:0017005"]),
            ("adp_brown_bat_classic", "Classical Brown Adipocyte Multilocular Droplets and Dense Mitochondria", "terracotta", "brown_multilocular", ["brown_adipocyte", "bat", "ucp1", "thermogenesis"], ["CL:0000449"]),
            ("adp_supraclavicular_bat", "Adult Human Supraclavicular Cold-Activated Brown Adipose Depot", "muted_ochre", "brown_multilocular", ["human_bat", "supraclavicular", "thermogenesis"], ["UBERON:0001348"]),
            ("adp_myf5_bat_lineage", "Myf5+ Dermomyotomal Origin of Classical Brown Adipocytes", "slate_blue", "brown_multilocular", ["myf5", "bat_lineage", "brown_fat"], ["CL:0000449"]),
            ("adp_bat_glucose_lipid_sink", "Active Brown Adipocyte High-Flux Glucose and Triglyceride Sink", "sage_teal", "brown_multilocular", ["bat", "metabolic_sink", "thermogenesis"], ["CL:0000449"]),
            ("adp_bat_aging_involution", "Age-Related Brown Adipose Involution and Thermogenic Loss", "lab_graphite", "brown_multilocular", ["bat_aging", "thermogenesis", "aging"], ["CL:0000449"]),
            ("adp_hypertrophic_obese", "Hypertrophic Obese White Adipocyte Mechanical and Hypoxic Stress", "terracotta", "hypertrophic_obese", ["adipocyte_hypertrophy", "obesity", "hypoxia"], ["MONDO:0011122"]),
            ("adp_hif1a_adipose_hypoxia", "Enlarged Adipocyte Diffusion-Limited HIF-1alpha Hypoxic Stress", "dusty_plum", "hypertrophic_obese", ["hif1a", "adipose_hypoxia", "obesity"], ["MONDO:0011122"]),
            ("adp_senescent_preadipocyte", "Obese and Aged Senescent Preadipocyte Impaired Hyperplasia", "lab_graphite", "hypertrophic_obese", ["senescent_preadipocyte", "adipose_aging"], ["CL:0000448"]),
            ("adp_healthy_hyperplasia", "Metabolically Healthy Adipose Hyperplastic Expansion", "sage_teal", "hypertrophic_obese", ["adipose_hyperplasia", "insulin_sensitivity"], ["CL:0000448"]),
            ("adp_lipodystrophy_spill", "Lipodystrophy Deficient Adipocyte Lipid Storage Capacity", "slate_blue", "hypertrophic_obese", ["lipodystrophy", "ectopic_lipid"], ["DOID:811"]),
            ("adp_atgl_hsl_mgl_lipolysis", "Sequential Adipocyte Lipolysis: ATGL -> HSL -> MGL TAG Hydrolysis", "muted_ochre", "lipolysis_atgl_hsl", ["atgl", "hsl", "mgl", "lipolysis"], ["GO:0019915"]),
            ("adp_plin1_cgi58_release", "PKA Phosphorylation of Perilipin-1 Releasing CGI-58 to Activate ATGL", "terracotta", "lipolysis_atgl_hsl", ["perilipin_1", "cgi58", "atgl"], ["GO:0019915"]),
            ("adp_lipophagy_droplet", "Selective Lipophagy Lysosomal Lipid Droplet Turnover", "dusty_plum", "lipolysis_atgl_hsl", ["lipophagy", "lipid_droplet", "autophagy"], ["GO:0061724"]),
            ("adp_de_novo_chrebp_wat", "Adipocyte ChREBP-Beta Driven De Novo Lipogenesis (PAHSA Lipids)", "sage_teal", "lipolysis_atgl_hsl", ["chrebp", "pahsa", "wat_dnl"], ["GO:0006633"]),
            ("adp_g0s2_atgl_brake", "G0S2 Endogenous Inhibitor Braking Adipose ATGL Lipolysis", "slate_blue", "lipolysis_atgl_hsl", ["g0s2", "atgl", "lipolysis_brake"], ["GO:0019915"]),
        ],
    ))

    # 14. ucp1_thermogenesis_mito (25)
    entries.extend(_make_entries(
        "ucp1_thermogenesis_mito", "organelles", "UCP1 Mitochondrial Thermogenesis & Futile Cycles",
        [
            ("ucp_proton_leak_heat", "UCP1 Inner Mitochondrial Membrane Proton Leak Non-Shivering Heat", "terracotta", "ucp1_proton_leak", ["ucp1", "thermogenesis", "proton_leak", "mitochondria"], ["GO:0050873"]),
            ("ucp_ffa_symport_gate", "Long-Chain Fatty Acid Activation of UCP1 Proton Conductance", "muted_ochre", "ucp1_proton_leak", ["ucp1", "fatty_acid", "uncoupling"], ["GO:0050873"]),
            ("ucp_purine_nucleotide_inh", "Purine Nucleotide (ATP/GDP) Constitutive Inhibition of UCP1", "slate_blue", "ucp1_proton_leak", ["ucp1", "gdp_inhibition", "thermogenesis"], ["GO:0050873"]),
            ("ucp_succinate_bat_fuel", "Circulating Succinate Fueling UCP1 ROS-Activated Thermogenesis", "sage_teal", "ucp1_proton_leak", ["succinate", "sdh", "bat_thermogenesis"], ["GO:0050873"]),
            ("ucp_cys253_sulfenylation", "Mitochondrial ROS UCP1 Cys253 Sulfenylation Sensitizing Heat", "dusty_plum", "ucp1_proton_leak", ["ucp1", "ros", "sulfenylation"], ["GO:0050873"]),
            ("ucp_cold_beta3_activation", "Cold-Induced Beta-3-AR Lipolysis Triggering UCP1 Thermogenesis", "terracotta", "cold_beta3_activation", ["cold_thermogenesis", "beta3_ar", "ucp1"], ["GO:0050873"]),
            ("ucp_t3_dio2_ucp1_synergy", "Local DIO2 T3 Activation Synergizing with NE for UCP1 Expression", "muted_ochre", "cold_beta3_activation", ["dio2", "t3", "ucp1"], ["GO:0050873"]),
            ("ucp_diet_induced_thermo", "Diet-Induced Thermogenesis Postprandial BAT UCP1 Activation", "sage_teal", "cold_beta3_activation", ["diet_induced_thermogenesis", "bat"], ["GO:0050873"]),
            ("ucp_chemical_uncoupler_dnp", "Liver-Targeted Mitochondrial Protonophore Mild Uncoupling", "dusty_plum", "cold_beta3_activation", ["mitochondrial_uncoupler", "protonophore", "masld"], ["GO:0050873"]),
            ("ucp_bcaa_slc25a44_bat", "Mitochondrial SLC25A44 BCAA Catabolism Fueling BAT Thermogenesis", "slate_blue", "cold_beta3_activation", ["slc25a44", "bcaa", "bat"], ["GO:0050873"]),
            ("ucp_oxphos_coupled_atp", "Coupled Oxidative Phosphorylation F0F1 ATP Synthase (No Leak)", "slate_blue", "atp_synthase_coupled", ["oxphos", "atp_synthase", "coupled_respiration"], ["GO:0006119"]),
            ("ucp_proton_motive_force", "Inner Membrane Electrochemical Proton-Motive Force (Delta-Psi-m)", "sage_teal", "atp_synthase_coupled", ["proton_motive_force", "etc", "mitochondria"], ["GO:0006119"]),
            ("ucp_etc_supercomplex", "Respiratory Chain Supercomplexes I-III-IV Maximizing ATP Efficiency", "dusty_plum", "atp_synthase_coupled", ["supercomplex", "etc", "oxphos"], ["GO:0006119"]),
            ("ucp_ant_basal_proton_leak", "Adenine Nucleotide Translocase (ANT) Basal Proton Leak", "muted_ochre", "atp_synthase_coupled", ["ant", "slc25a4", "proton_leak"], ["GO:0006119"]),
            ("ucp_aging_oxphos_decline", "Aged Skeletal Muscle Impaired ETC Coupling and ATP Deficit", "lab_graphite", "atp_synthase_coupled", ["mitochondrial_aging", "oxphos", "atp"], ["GO:0006119"]),
            ("ucp_futile_creatine_cycle", "UCP1-Independent Futile Creatine Cycling (CKB/TNAP) Thermogenesis", "muted_ochre", "creatine_futile_cycle", ["creatine_cycle", "ckb", "tnap", "thermogenesis"], ["GO:0050873"]),
            ("ucp_beige_ckb_phosphocreat", "Beige Adipocyte Mitochondrial Creatine Kinase B ATP Hydrolysis", "sage_teal", "creatine_futile_cycle", ["ckb", "beige_fat", "futile_cycle"], ["GO:0050873"]),
            ("ucp_lipid_futile_reesterify", "Futile TAG Lipolysis-Re-Esterification Thermogenic Cycle", "terracotta", "creatine_futile_cycle", ["lipid_cycling", "futile_cycle", "thermogenesis"], ["GO:0050873"]),
            ("ucp_pm20d1_n_acyl_aa", "Secreted PM20D1 N-Acyl Amino Acid Endogenous Mitochondrial Uncoupler", "dusty_plum", "creatine_futile_cycle", ["pm20d1", "n_acyl_amino_acid", "uncoupling"], ["GO:0050873"]),
            ("ucp_glycolytic_substrate_cyc", "Fructose-6-P / Fructose-1,6-BP Futile Substrate Cycle Dissipation", "slate_blue", "creatine_futile_cycle", ["substrate_cycle", "thermogenesis"], ["GO:0050873"]),
            ("ucp_serca2b_ca_futile", "Beige Fat SERCA2b-RyR2 ATP-Dependent Calcium Futile Cycling", "slate_blue", "serca_ca_thermogenesis", ["serca2b", "ryr2", "calcium_cycling"], ["GO:0050873"]),
            ("ucp_sarcolipin_muscle_heat", "Skeletal Muscle Sarcolipin Uncoupling SERCA1a for Thermogenesis", "terracotta", "serca_ca_thermogenesis", ["sarcolipin", "serca1a", "muscle_thermogenesis"], ["GO:0050873"]),
            ("ucp_mam_er_mito_ca_flux", "ER-Mitochondria MAM Contact Calcium Tunneling Energy Sensing", "dusty_plum", "serca_ca_thermogenesis", ["mam", "er_mitochondria", "calcium"], ["GO:0050873"]),
            ("ucp_mcu_mito_ca_uptake", "Mitochondrial Calcium Uniporter (MCU) Activating TCA Dehydrogenases", "sage_teal", "serca_ca_thermogenesis", ["mcu", "tca_cycle", "mitochondria"], ["GO:0006851"]),
            ("ucp_shivering_vs_nonshiver", "Shivering Muscle ATPase vs Non-Shivering BAT Heat Partitioning", "muted_ochre", "serca_ca_thermogenesis", ["shivering", "nonshivering", "thermogenesis"], ["GO:0050873"]),
        ],
    ))

    # 15. adipose_crown_macrophage (25)
    entries.extend(_make_entries(
        "adipose_crown_macrophage", "cells-immune", "Adipose Tissue Immunometabolism & Remodeling",
        [
            ("acm_wat_crown_like_cls", "Obese Adipose Crown-Like Structure (CLS) M1 Macrophages Ringing Dead Adipocyte", "terracotta", "crown_like_structure", ["crown_like_structure", "cls", "m1_macrophage", "obesity"], ["MONDO:0011122"]),
            ("acm_trem2_lam_adipose", "TREM2+ Lipid-Associated Macrophages (LAMs) Clearing Adipose Debris", "muted_ochre", "crown_like_structure", ["trem2", "lam", "adipose_macrophage"], ["CL:0000235"]),
            ("acm_cls_tnfa_il1b_ir", "Crown-Like Structure TNF-alpha and IL-1beta Driving Local IR", "dusty_plum", "crown_like_structure", ["tnfa", "il1b", "metaflammation"], ["MONDO:0011122"]),
            ("acm_ccl2_ccr2_monocyte", "Adipocyte CCL2 (MCP-1) Recruiting CCR2+ Inflammatory Monocytes", "slate_blue", "crown_like_structure", ["ccl2", "ccr2", "monocyte_recruitment"], ["GO:0006954"]),
            ("acm_cls_pyroptosis_nlrp3", "Adipocyte Pyroptosis Triggering NLRP3 Inflammasome CLS Assembly", "lab_graphite", "crown_like_structure", ["pyroptosis", "nlrp3", "cls"], ["MONDO:0011122"]),
            ("acm_lean_m2_treg_ilc2", "Lean Adipose Homeostasis: M2 Macrophages, ILC2, Eosinophils, and Tregs", "sage_teal", "lean_m2_homeostasis", ["m2_macrophage", "adipose_treg", "ilc2", "lean"], ["CL:0000235"]),
            ("acm_vat_pparg_treg_niche", "Visceral Adipose PPAR-Gamma+ Regulatory T-Cell Anti-Inflammatory Niche", "slate_blue", "lean_m2_homeostasis", ["treg", "pparg", "vat"], ["CL:0000815"]),
            ("acm_il4_il13_m2_polarize", "Eosinophil IL-4/IL-13 Sustaining Insulin-Sensitizing M2 Macrophages", "muted_ochre", "lean_m2_homeostasis", ["eosinophil", "il4", "m2_macrophage"], ["GO:0042116"]),
            ("acm_il33_st2_adipose_calm", "Stromal IL-33/ST2 Signaling Supporting Adipose Tregs and Beiging", "dusty_plum", "lean_m2_homeostasis", ["il33", "st2", "adipose_stroma"], ["CL:0000235"]),
            ("acm_sympathetic_sam_mac", "Sympathetic Neuron-Associated Macrophages (SAMs) Clearing NE", "terracotta", "lean_m2_homeostasis", ["sam", "norepinephrine", "adipose_macrophage"], ["CL:0000235"]),
            ("acm_col6_pericellular_fib", "Obese Adipose Collagen VI Pericellular ECM Fibrosis Cage", "terracotta", "adipose_fibrosis_ecm", ["collagen_vi", "adipose_fibrosis", "ecm"], ["MONDO:0011122"]),
            ("acm_pdgfra_myofibroblast", "PDGFR-Alpha+ Adipose Progenitor Shift to Profibrotic Myofibroblast", "dusty_plum", "adipose_fibrosis_ecm", ["pdgfra", "fibrosis", "adipose"], ["MONDO:0011122"]),
            ("acm_mmp14_ecm_remodel", "MMP14 Extracellular Matrix Remodeling Enabling Healthy Expansion", "sage_teal", "adipose_fibrosis_ecm", ["mmp14", "ecm_remodeling", "adipose"], ["GO:0030198"]),
            ("acm_hif1a_lox_crosslink", "Hypoxia-Induced Lysyl Oxidase (LOX) Stiffening Adipose Collagen", "lab_graphite", "adipose_fibrosis_ecm", ["lox", "hypoxia", "adipose_fibrosis"], ["MONDO:0011122"]),
            ("acm_endotrophin_col6a3", "Collagen VI Alpha-3 Cleavage Fragment Endotrophin Driving Fibrosis", "muted_ochre", "adipose_fibrosis_ecm", ["endotrophin", "col6a3", "fibrosis"], ["MONDO:0011122"]),
            ("acm_ectopic_ffa_spillover", "Adipose Expandability Limit Free Fatty Acid Spillover to Liver/Muscle", "muted_ochre", "lipid_spillover_ffa", ["lipid_spillover", "ffa", "ectopic_fat"], ["MONDO:0011122"]),
            ("acm_portal_vat_liver_flux", "Visceral Adipose Portal Vein FFA Delivery Driving Hepatic Steatosis", "terracotta", "lipid_spillover_ffa", ["portal_hypothesis", "vat", "masld"], ["MONDO:0013209"]),
            ("acm_adipocyte_exosome_mir", "Obese Adipocyte Exosomal miRNA-155 Inducing Systemic IR", "dusty_plum", "lipid_spillover_ffa", ["adipose_exosome", "mirna", "insulin_resistance"], ["GO:0070062"]),
            ("acm_post_weight_memory", "Epigenetic Obesogenic Memory Persisting in Adipocytes After Weight Loss", "slate_blue", "lipid_spillover_ffa", ["obesogenic_memory", "epigenetics", "adipose"], ["MONDO:0011122"]),
            ("acm_sfa_tlr4_fetuin_fire", "Saturated Fatty Acid Palmitate-Fetuin-A Activating Macrophage TLR4", "lab_graphite", "lipid_spillover_ffa", ["palmitate", "tlr4", "metaflammation"], ["GO:0006954"]),
            ("acm_vegfa_beige_angio", "VEGF-A Adipose Angiogenesis Supporting Dense Thermogenic Beige Niche", "sage_teal", "beige_vascular_niche", ["vegfa", "angiogenesis", "beige_fat"], ["GO:0001525"]),
            ("acm_perivascular_apc_niche", "Perivascular Mural Adipose Progenitor Stem Cell Niche", "slate_blue", "beige_vascular_niche", ["perivascular", "apc", "adipogenesis"], ["CL:0000448"]),
            ("acm_lymphatic_wat_drain", "Adipose Tissue Lymphatic Drainage Clearing Interstitial Lipids", "muted_ochre", "beige_vascular_niche", ["lymphatics", "adipose", "drainage"], ["UBERON:0001013"]),
            ("acm_bat_cold_capillary", "Cold-Induced BAT Microvascular Proliferation and O2 Delivery", "terracotta", "beige_vascular_niche", ["bat_vasculature", "cold", "angiogenesis"], ["GO:0050873"]),
            ("acm_aging_capillary_raref", "Age-Associated Adipose Capillary Rarefaction and Tissue Hypoxia", "lab_graphite", "beige_vascular_niche", ["capillary_rarefaction", "adipose_aging"], ["UBERON:0001013"]),
        ],
    ))

    # 16. muscle_glut4_translocation (25)
    entries.extend(_make_entries(
        "muscle_glut4_translocation", "receptors-membranes", "Skeletal Muscle GLUT4 Translocation & Metabolism",
        [
            ("msk_insulin_akt_as160_g4", "Insulin-Akt-AS160 (TBC1D4) Triggered Sarcolemmal GLUT4 Fusion", "slate_blue", "insulin_glut4_fusion", ["glut4", "as160", "tbc1d4", "skeletal_muscle"], ["GO:0046326"]),
            ("msk_rab10_gsv_docking", "Rab10-Exocyst-VAMP2 Docking of GLUT4 Storage Vesicles at T-Tubule", "sage_teal", "insulin_glut4_fusion", ["rab10", "vamp2", "glut4", "t_tubule"], ["GO:0046326"]),
            ("msk_rac1_actin_glut4", "Insulin-PI3K-Rac1 Cortical Actin Remodeling for GLUT4 Insertion", "dusty_plum", "insulin_glut4_fusion", ["rac1", "actin", "glut4"], ["GO:0046326"]),
            ("msk_postprandial_80pct_sink", "Postprandial Skeletal Muscle Primary Systemic Glucose Disposal Sink", "muted_ochre", "insulin_glut4_fusion", ["glucose_disposal", "skeletal_muscle", "glut4"], ["GO:0046326"]),
            ("msk_hexokinase2_trapping", "Muscle Hexokinase-II Phosphorylation Trapping Imported Glucose", "terracotta", "insulin_glut4_fusion", ["hexokinase_2", "glucose_6_phosphate", "muscle"], ["GO:0006096"]),
            ("msk_exercise_ampk_tbc1d1", "Contraction-Induced AMPK-TBC1D1 Insulin-Independent GLUT4 Fusion", "sage_teal", "exercise_ampk_glut4", ["exercise", "ampk", "tbc1d1", "glut4"], ["GO:0046326"]),
            ("msk_camkii_ca_contraction", "Sarcoplasmic Ca2+-CaMKII Contraction-Coupled GLUT4 Translocation", "terracotta", "exercise_ampk_glut4", ["camkii", "calcium", "exercise_glut4"], ["GO:0046326"]),
            ("msk_nos_ros_exercise_g4", "Exercise-Generated Nitric Oxide and ROS Sensitizing Muscle GLUT4", "slate_blue", "exercise_ampk_glut4", ["nitric_oxide", "exercise", "insulin_sensitivity"], ["GO:0046326"]),
            ("msk_post_exercise_sensitize", "Post-Exercise Prolonged Muscle Insulin Sensitivity Window", "muted_ochre", "exercise_ampk_glut4", ["post_exercise", "as160", "glycogen"], ["GO:0046326"]),
            ("msk_hiit_glut4_biogenesis", "Endurance/HIIT Conditioning Increasing Total Skeletal Muscle GLUT4 Pool", "dusty_plum", "exercise_ampk_glut4", ["hiit", "mef2", "glut4_expression"], ["GO:0046326"]),
            ("msk_basal_gsv_retention", "Basal Unstimulated Intracellular GLUT4 Storage Vesicle Retention", "slate_blue", "basal_gsv_retention", ["gsv", "basal_state", "glut4"], ["GO:0046326"]),
            ("msk_clathrin_glut4_endocy", "Post-Insulin Clathrin-Mediated GLUT4 Endocytosis and Recycling", "lab_graphite", "basal_gsv_retention", ["glut4_endocytosis", "clathrin", "recycling"], ["GO:0046326"]),
            ("msk_tug_gsv_tether", "TUG Tether Retaining GLUT4 Vesicles at Golgi-Perinuclear Matrix", "dusty_plum", "basal_gsv_retention", ["tug", "aspscr1", "glut4"], ["GO:0046326"]),
            ("msk_sedentary_gsv_inertia", "Physical Inactivity Blunted Basal-to-Active GLUT4 Trafficking", "muted_ochre", "basal_gsv_retention", ["sedentary", "insulin_resistance", "muscle"], ["GO:0046326"]),
            ("msk_fasting_randle_cycle", "Randle Glucose-Fatty Acid Cycle Sparing Muscle Glucose During Fasting", "sage_teal", "basal_gsv_retention", ["randle_cycle", "pdk4", "fasting"], ["GO:0042593"]),
            ("msk_imcl_dag_pkctheta", "Intramyocellular Lipid (IMCL) DAG-PKC-Theta Blocking Muscle GLUT4", "terracotta", "intramyocellular_lipid", ["imcl", "pkc_theta", "muscle_ir"], ["DOID:9352"]),
            ("msk_athlete_paradox_imcl", "Endurance Athlete Paradox: High IMCL Droplets Adjacent to Mitochondria", "muted_ochre", "intramyocellular_lipid", ["athlete_paradox", "imcl", "plin5"], ["GO:0019915"]),
            ("msk_incomplete_fao_acylcarn", "Mitochondrial Overload Incomplete Beta-Oxidation Acylcarnitine Stress", "dusty_plum", "intramyocellular_lipid", ["acylcarnitine", "mito_overload", "muscle_ir"], ["DOID:9352"]),
            ("msk_ceramide_muscle_ir", "Skeletal Muscle Ceramide Accumulation Impairing Akt-GLUT4 Axis", "slate_blue", "intramyocellular_lipid", ["ceramide", "skeletal_muscle", "ir"], ["DOID:9352"]),
            ("msk_myosteatosis_aging", "Aging Intermuscular and Intramyocellular Fat Infiltration (Myosteatosis)", "lab_graphite", "intramyocellular_lipid", ["myosteatosis", "sarcopenia", "aging"], ["MONDO:0019391"]),
            ("msk_sarcopenia_foxo_atrogin", "Aging Sarcopenia FoxO3-Atrogin-1/MuRF1 Ubiquitin Muscle Atrophy", "terracotta", "sarcopenia_atrophy", ["sarcopenia", "atrogin1", "murf1", "aging"], ["MONDO:0019391"]),
            ("msk_anabolic_resistance_age", "Age-Related Anabolic Resistance Blunted Leucine-mTORC1 Synthesis", "lab_graphite", "sarcopenia_atrophy", ["anabolic_resistance", "leucine", "sarcopenia"], ["MONDO:0019391"]),
            ("msk_denervation_nmj_loss", "Aging Neuromuscular Junction Fragmentation and Type II Fiber Atrophy", "dusty_plum", "sarcopenia_atrophy", ["nmj", "type_ii_fiber", "sarcopenia"], ["MONDO:0019391"]),
            ("msk_glucocorticoid_myopathy", "Excess Cortisol-Induced Skeletal Muscle Catabolic Atrophy", "muted_ochre", "sarcopenia_atrophy", ["cortisol_myopathy", "redd1", "atrophy"], ["MONDO:0019391"]),
            ("msk_sarcopenic_obesity", "Sarcopenic Obesity Combined Muscle Mass Loss and Visceral Adiposity", "slate_blue", "sarcopenia_atrophy", ["sarcopenic_obesity", "aging", "metabolic"], ["MONDO:0019391"]),
        ],
    ))

    # 17. myokine_exerkine_crosstalk (25)
    entries.extend(_make_entries(
        "myokine_exerkine_crosstalk", "signaling-arrows", "Myokine & Exerkine Organ Crosstalk",
        [
            ("myo_irisin_fndc5_browning", "Exercise Muscle FNDC5/Irisin Driving White Adipose Beige Browning", "sage_teal", "muscle_to_adipose_irisin", ["irisin", "fndc5", "myokine", "browning"], ["GO:0050873"]),
            ("myo_baiba_valine_browning", "PGC-1alpha-Induced Myometabolite BAIBA Activating Adipose PPAR-Alpha", "muted_ochre", "muscle_to_adipose_irisin", ["baiba", "exerkine", "ppara"], ["GO:0050873"]),
            ("myo_meteorin_like_eosin", "Exercise Meteorin-Like (Metrnl) Recruiting Adipose Eosinophils and M2", "slate_blue", "muscle_to_adipose_irisin", ["metrnl", "myokine", "browning"], ["GO:0050873"]),
            ("myo_lactate_gpr81_adipose", "Exercise Lactate Acting on Adipocyte GPR81 (HCAR1) Antilipolytic Loop", "dusty_plum", "muscle_to_adipose_irisin", ["lactate", "gpr81", "exerkine"], ["GO:0019915"]),
            ("myo_12_13_dihome_bat_fuel", "Exercise-Induced Lipokine 12,13-diHOME Boosting Muscle Fatty Acid Uptake", "terracotta", "muscle_to_adipose_irisin", ["12_13_dihome", "lipokine", "exerkine"], ["GO:0006629"]),
            ("myo_cathepsin_b_bdnf_brain", "Exercise Muscle Cathepsin-B and Irisin Upregulating Hippocampal BDNF", "dusty_plum", "muscle_to_brain_bdnf", ["cathepsin_b", "bdnf", "hippocampus", "exerkine"], ["GO:0007420"]),
            ("myo_gpld1_liver_brain_exer", "Exercise-Induced Hepatic GPLD1 Enhancing Aged Neurogenesis", "sage_teal", "muscle_to_brain_bdnf", ["gpld1", "exerkine", "neurogenesis"], ["GO:0007420"]),
            ("myo_kynurenine_kat_detox", "Trained Muscle PGC-1alpha-KAT Clearing Neurotoxic Kynurenine", "slate_blue", "muscle_to_brain_bdnf", ["kynurenine", "kat", "muscle_brain"], ["GO:0007420"]),
            ("myo_pf4_platelet_exerkine", "Exercise-Released Platelet Factor 4 (PF4) Rejuvenating Aged Brain", "muted_ochre", "muscle_to_brain_bdnf", ["pf4", "exerkine", "brain_aging"], ["GO:0007420"]),
            ("myo_lac_phe_appetite_brake", "Vigorous Exercise Metabolite Lac-Phe Suppressing Hypothalamic Feeding", "terracotta", "muscle_to_brain_bdnf", ["lac_phe", "exerkine", "appetite"], ["GO:0042755"]),
            ("myo_myostatin_actriib_smad", "Myostatin (GDF8) ActRIIB-SMAD2/3 Negative Brake on Muscle Hypertrophy", "terracotta", "myostatin_actriib_block", ["myostatin", "gdf8", "actriib", "atrophy"], ["GO:0014706"]),
            ("myo_follistatin_myo_trap", "Exercise-Induced Hepatic Follistatin Neutralizing Myostatin", "sage_teal", "myostatin_actriib_block", ["follistatin", "myostatin_block", "hypertrophy"], ["GO:0014706"]),
            ("myo_activin_a_muscle_waste", "Inflammatory Activin-A ActRIIB Signaling Driving Muscle Wasting", "dusty_plum", "myostatin_actriib_block", ["activin_a", "cachexia", "actriib"], ["GO:0014706"]),
            ("myo_bimagrumab_actriib_blk", "ActRIIB Blockade Preserving Lean Muscle Mass During Weight Loss", "slate_blue", "myostatin_actriib_block", ["actriib_blockade", "lean_mass", "obesity"], ["GO:0014706"]),
            ("myo_apelin_apj_anti_sarcop", "Exercise Myokine Apelin-APJ Reversing Age-Related Sarcopenia", "muted_ochre", "myostatin_actriib_block", ["apelin", "apj", "sarcopenia", "myokine"], ["MONDO:0019391"]),
            ("myo_il6_acute_exerkine", "Contracting Muscle Acute IL-6 Mobilizing Hepatic Glucose and Fat", "muted_ochre", "muscle_to_liver_il6", ["il6_myokine", "exercise", "hepatic_glucose"], ["GO:0042593"]),
            ("myo_il6_anti_inflam_il10", "Exercise Myokine IL-6 Inducing Anti-Inflammatory IL-1ra and IL-10", "sage_teal", "muscle_to_liver_il6", ["il6", "il10", "anti_inflammatory"], ["GO:0006954"]),
            ("myo_il6_lcell_glp1_boost", "Exercise-Released Muscle IL-6 Stimulating Intestinal L-Cell GLP-1", "slate_blue", "muscle_to_liver_il6", ["il6", "glp1", "l_cell", "exercise"], ["GO:0042593"]),
            ("myo_myonectin_lipid_clear", "Exercise Myonectin (CTRP15) Accelerating Hepatic and Adipose FFA Uptake", "terracotta", "muscle_to_liver_il6", ["myonectin", "ctrp15", "lipid_clearance"], ["GO:0006629"]),
            ("myo_sparc_osteocalcin_bone", "Muscle-Bone Crosstalk: Irisin and Osteocalcin Reciprocal Axis", "dusty_plum", "muscle_to_liver_il6", ["osteocalcin", "sparc", "muscle_bone"], ["GO:0001501"]),
            ("myo_pgc1a_tfam_biogenesis", "Endurance Exercise AMPK-PGC-1alpha-NRF1-TFAM Mitochondrial Biogenesis", "sage_teal", "endurance_pgc1a_mito", ["pgc1a", "tfam", "mito_biogenesis", "exercise"], ["GO:0007005"]),
            ("myo_slow_oxidative_switch", "PGC-1alpha Driven Type IIb-to-Type I Oxidative Myofiber Shift", "slate_blue", "endurance_pgc1a_mito", ["type_i_fiber", "oxidative_muscle", "pgc1a"], ["GO:0014706"]),
            ("myo_resistance_igf1_mtorc1", "Resistance Exercise Mechanosensing IGF-1-mTORC1 Ribosomal Hypertrophy", "terracotta", "endurance_pgc1a_mito", ["resistance_exercise", "mtorc1", "hypertrophy"], ["GO:0014706"]),
            ("myo_nad_sirt1_exercise", "Exercise-Elevated NAD+/SIRT1 Deacetylating Muscle PGC-1alpha", "muted_ochre", "endurance_pgc1a_mito", ["sirt1", "nad", "pgc1a", "exercise"], ["GO:0007005"]),
            ("myo_mitohormesis_ros_adapt", "Exercise Mitohormesis Transient ROS Triggering Nrf2 Antioxidant Shield", "dusty_plum", "endurance_pgc1a_mito", ["mitohormesis", "nrf2", "exercise"], ["GO:0006979"]),
        ],
    ))

    # 18. liver_lobule_zonation (25)
    entries.extend(_make_entries(
        "liver_lobule_zonation", "animals-anatomy", "Hepatic Lobule Zonation & Microanatomy",
        [
            ("liv_hex_lobule_zones123", "Classic Hexagonal Hepatic Lobule: Zones 1–3, Portal Triads, Central Vein", "slate_blue", "hex_zonation_full", ["liver_lobule", "zonation", "portal_triad", "central_vein"], ["UBERON:0004647"]),
            ("liv_hepatic_acinus_rapp", "Rappaport Metabolic Acinus Diamond Microcirculatory Zonation", "sage_teal", "hex_zonation_full", ["hepatic_acinus", "rappaport", "zonation"], ["UBERON:0004647"]),
            ("liv_zone2_midlobular_stem", "Midlobular Zone 2 IGFBP2-mTOR Hepatocyte Regenerative Reservoir", "muted_ochre", "hex_zonation_full", ["zone_2", "liver_regeneration", "hepatocyte"], ["UBERON:0004647"]),
            ("liv_portal_triad_micro", "Portal Triad Microanatomy: Portal Vein, Hepatic Artery, and Bile Duct", "terracotta", "hex_zonation_full", ["portal_triad", "bile_duct", "portal_vein"], ["UBERON:0001281"]),
            ("liv_spatial_transcriptome", "Single-Cell Spatial Transcriptomics Zonal Landmark Gene Map", "dusty_plum", "hex_zonation_full", ["spatial_zonation", "liver_atlas", "zonation"], ["UBERON:0004647"]),
            ("liv_o2_vs_wnt_morphogen", "Opposing Periportal O2 and Pericentral RSPO3-Wnt Morphogen Gradients", "slate_blue", "oxygen_wnt_gradient", ["wnt_gradient", "oxygen_gradient", "liver_zonation"], ["UBERON:0004647"]),
            ("liv_endothelial_rspo3_wnt", "Central Vein Endothelial Wnt2/Wnt9b/R-Spondin-3 Instructing Zone 3", "sage_teal", "oxygen_wnt_gradient", ["rspo3", "wnt2", "central_vein"], ["GO:0016055"]),
            ("liv_apc_beta_catenin_gate", "Hepatocyte APC Gatekeeper Confining Beta-Catenin to Pericentral Zone", "dusty_plum", "oxygen_wnt_gradient", ["apc", "beta_catenin", "zonation"], ["GO:0016055"]),
            ("liv_ammonia_urea_gs_split", "Zonal Ammonia Detoxification: Periportal Urea Cycle vs Pericentral GS", "muted_ochre", "oxygen_wnt_gradient", ["urea_cycle", "glul", "glutamine_synthetase"], ["GO:0000050"]),
            ("liv_zonal_metabolic_drift", "MASLD Disruption and Flattening of Hepatic Metabolic Zonation", "terracotta", "oxygen_wnt_gradient", ["zonation_loss", "masld", "steatosis"], ["MONDO:0013209"]),
            ("liv_zone1_periportal_fao", "Zone 1 Periportal High-O2 Beta-Oxidation and Gluconeogenesis", "sage_teal", "periportal_zone1_focus", ["zone_1", "periportal", "beta_oxidation", "gluconeogenesis"], ["UBERON:0004647"]),
            ("liv_zone1_cps1_urea", "Zone 1 Periportal CPS1/ASS1 High-Capacity Urea Synthesis", "slate_blue", "periportal_zone1_focus", ["cps1", "urea_cycle", "zone_1"], ["GO:0000050"]),
            ("liv_zone1_cholesterol_bile", "Zone 1 Periportal Cholesterol Biosynthesis and Bile Salt Uptake", "muted_ochre", "periportal_zone1_focus", ["cholesterol", "ntcp", "zone_1"], ["UBERON:0004647"]),
            ("liv_zone1_ductular_react", "Periportal Ductular Reaction Cholangiocyte Expansion in Chronic Injury", "terracotta", "periportal_zone1_focus", ["ductular_reaction", "periportal", "fibrosis"], ["UBERON:0004647"]),
            ("liv_zone1_pediatric_mash", "Pediatric Zone 1 Periportal-Predominant MASLD Steatosis Pattern", "dusty_plum", "periportal_zone1_focus", ["pediatric_masld", "zone_1_steatosis"], ["MONDO:0013209"]),
            ("liv_zone3_pericentral_dnl", "Zone 3 Pericentral Glycolysis, Lipogenesis, and Initial MASLD Steatosis", "terracotta", "pericentral_zone3_focus", ["zone_3", "pericentral", "lipogenesis", "masld"], ["MONDO:0013209"]),
            ("liv_zone3_cyp2e1_xenobio", "Zone 3 Pericentral CYP2E1/CYP3A4 Xenobiotic Detoxification and ROS", "dusty_plum", "pericentral_zone3_focus", ["cyp2e1", "xenobiotic", "zone_3"], ["GO:0006805"]),
            ("liv_zone3_glul_scavenger", "Pericentral Layer-1 Glutamine Synthetase (GLUL) Ammonia Scavenger", "slate_blue", "pericentral_zone3_focus", ["glul", "pericentral", "ammonia"], ["UBERON:0004647"]),
            ("liv_zone3_ketogenesis_hub", "Pericentral HMGCS2 Fasting Ketogenesis and Bile Acid Synthesis (CYP7A1)", "muted_ochre", "pericentral_zone3_focus", ["hmgcs2", "cyp7a1", "zone_3"], ["GO:0046951"]),
            ("liv_zone3_ischemic_injury", "Pericentral Low-O2 Vulnerability to Ischemic and Acetaminophen Necrosis", "lab_graphite", "pericentral_zone3_focus", ["zone_3_necrosis", "hypoxia", "dili"], ["UBERON:0004647"]),
            ("liv_lsec_fenestrae_sieve", "Healthy LSEC Sieve-Plate Fenestrae Enabling Chylomicron Remnant Passage", "sage_teal", "sinusoidal_fenestrae", ["lsec", "fenestrae", "space_of_disse"], ["CL:1000398"]),
            ("liv_space_of_disse_niche", "Perisinusoidal Space of Disse Microvilli, HSC, and Plasma Filtrate", "slate_blue", "sinusoidal_fenestrae", ["space_of_disse", "sinusoid", "hepatocyte"], ["UBERON:0004647"]),
            ("liv_lsec_capillarization", "MASLD and Aging LSEC Defenestration (Pseudocapillarization) Barrier", "terracotta", "sinusoidal_fenestrae", ["defenestration", "capillarization", "lsec", "aging"], ["CL:1000398"]),
            ("liv_lsec_scavenger_stab2", "LSEC Stabilin-2 and Fc-Gamma-RIIb Endocytic Blood Clearance", "dusty_plum", "sinusoidal_fenestrae", ["stabilin_2", "lsec", "clearance"], ["CL:1000398"]),
            ("liv_sinusoidal_shear_enos", "Sinusoidal Laminar Shear Stress Sustaining LSEC eNOS-KLF2 Quiescence", "muted_ochre", "sinusoidal_fenestrae", ["klf2", "enos", "lsec", "portal_pressure"], ["CL:1000398"]),
        ],
    ))

    # 19. masld_mash_progression (25)
    entries.extend(_make_entries(
        "masld_mash_progression", "clinical-medical", "MASLD -> MASH -> Fibrosis -> Cirrhosis Histopathology",
        [
            ("msl_healthy_liver_plate", "Healthy Polygonal Hepatocyte Plates and Binucleated Parenchyma (F0)", "sage_teal", "healthy_hepatocyte_plate", ["healthy_liver", "hepatocyte", "f0"], ["CL:0000182"]),
            ("msl_polyploid_hepatocyte", "Adult Hepatocyte Physiological Polyploidy (4n/8n) Genome Buffer", "slate_blue", "healthy_hepatocyte_plate", ["polyploidy", "hepatocyte", "liver"], ["CL:0000182"]),
            ("msl_canalicular_polarity", "Hepatocyte Apical-Basolateral Polarity and Bile Canaliculi Network", "muted_ochre", "healthy_hepatocyte_plate", ["hepatocyte_polarity", "canaliculus"], ["CL:0000182"]),
            ("msl_regenerative_mitosis", "Compensatory Hepatocyte Proliferation After Partial Hepatectomy", "dusty_plum", "healthy_hepatocyte_plate", ["liver_regeneration", "hepatocyte"], ["GO:0097421"]),
            ("msl_mash_remission_norm", "Post-Intervention Histological Resolution Back to Healthy Plates", "lab_graphite", "healthy_hepatocyte_plate", ["mash_resolution", "histology", "recovery"], ["MONDO:0013209"]),
            ("msl_masl_simple_steatosis", "MASLD Simple Macrovesicular Steatosis (>5% Lipid Vacuoles)", "muted_ochre", "simple_steatosis_masl", ["masld", "steatosis", "macrovesicular"], ["MONDO:0013209"]),
            ("msl_grade3_severe_steat", "Severe Grade-3 Panlobular Macrovesicular Hepatic Steatosis (>66%)", "terracotta", "simple_steatosis_masl", ["severe_steatosis", "masld", "nas_score"], ["MONDO:0013209"]),
            ("msl_microvesicular_steat", "Foamy Microvesicular Steatosis Mitochondrial Beta-Oxidation Defect", "dusty_plum", "simple_steatosis_masl", ["microvesicular_steatosis", "mitochondria"], ["MONDO:0013209"]),
            ("msl_metald_overlap", "MetALD Combined Metabolic Dysfunction and Alcohol Steatosis", "slate_blue", "simple_steatosis_masl", ["metald", "steatosis", "masld"], ["MONDO:0013209"]),
            ("msl_mri_pdff_fat_fraction", "Liver MRI-PDFF Quantitative Hepatic Fat Fraction Steatosis", "sage_teal", "simple_steatosis_masl", ["mri_pdff", "steatosis", "biomarker"], ["MONDO:0013209"]),
            ("msl_mash_ballooning_md", "MASH Hepatocyte Ballooning Degeneration with Mallory-Denk Bodies", "terracotta", "ballooning_mallory_denk", ["mash", "ballooning", "mallory_denk", "k8_k18"], ["MONDO:0013209"]),
            ("msl_keratin8_18_collapse", "Cytokeratin-8/18 Intermediate Filament Collapse in Ballooned Hepatocyte", "dusty_plum", "ballooning_mallory_denk", ["k8_k18", "ballooning", "mash"], ["MONDO:0013209"]),
            ("msl_lobular_inflammation", "MASH Active Lobular Inflammatory Foci Around Steatotic Hepatocytes", "muted_ochre", "ballooning_mallory_denk", ["lobular_inflammation", "mash", "nas_score"], ["MONDO:0013209"]),
            ("msl_sonic_hedgehog_balloon", "Ballooned Hepatocyte Sonic Hedgehog (SHH) Driving Fibrogenesis", "slate_blue", "ballooning_mallory_denk", ["shh", "ballooning", "stellate_activation"], ["MONDO:0013209"]),
            ("msl_acidophil_councilman", "Apoptotic Acidophil Body and Caspase-3 Cleaved CK-18 M30 Release", "lab_graphite", "ballooning_mallory_denk", ["ck18", "apoptosis", "mash"], ["MONDO:0013209"]),
            ("msl_f1_perisinusoidal_f2", "MASH Zone 3 Perisinusoidal Chicken-Wire Fibrosis (Stage F1-F2)", "muted_ochre", "bridging_fibrosis_f3", ["chicken_wire_fibrosis", "f2", "mash"], ["MONDO:0013209"]),
            ("msl_f3_bridging_septa", "Advanced MASH Portal-to-Central Bridging Fibrosis (Stage F3)", "terracotta", "bridging_fibrosis_f3", ["bridging_fibrosis", "f3", "mash"], ["MONDO:0013209"]),
            ("msl_elastography_stiffness", "Vibration-Controlled Transient Elastography Liver Stiffness (kPa)", "slate_blue", "bridging_fibrosis_f3", ["elastography", "liver_stiffness", "fibrosis"], ["MONDO:0013209"]),
            ("msl_fib4_elf_noninvasive", "Non-Invasive Fibrosis Risk Stratification (FIB-4 and ELF Collagen)", "sage_teal", "bridging_fibrosis_f3", ["fib4", "elf_score", "nit"], ["MONDO:0013209"]),
            ("msl_at_risk_mash_f2f3", "At-Risk MASH (NAS >= 4, F2-F3) Clinical Trial Target Phenotype", "dusty_plum", "bridging_fibrosis_f3", ["at_risk_mash", "nas", "fibrosis"], ["MONDO:0013209"]),
            ("msl_f4_cirrhosis_nodules", "MASH Cirrhosis (Stage F4) Regenerative Nodules in Dense Scar Septa", "terracotta", "cirrhosis_nodules_f4", ["cirrhosis", "f4", "regenerative_nodules"], ["DOID:5082"]),
            ("msl_portal_hypertension", "Cirrhotic Sinusoidal Resistance Driving Portal Hypertension", "dusty_plum", "cirrhosis_nodules_f4", ["portal_hypertension", "cirrhosis"], ["DOID:5082"]),
            ("msl_burnout_mash_cirrhos", "Burned-Out MASH Cirrhosis Loss of Steatosis with Persistent Scar", "lab_graphite", "cirrhosis_nodules_f4", ["burned_out_mash", "cirrhosis"], ["DOID:5082"]),
            ("msl_mash_hcc_dysplastic", "MASH-Cirrhosis Dysplastic Nodule Progression to Hepatocellular Carcinoma", "muted_ochre", "cirrhosis_nodules_f4", ["hcc", "mash_cancer", "cirrhosis"], ["DOID:684"]),
            ("msl_decompensated_ascites", "Decompensated Cirrhosis Synthetic Failure and Hepatic Encephalopathy", "slate_blue", "cirrhosis_nodules_f4", ["decompensated_cirrhosis", "liver_failure"], ["DOID:5082"]),
        ],
    ))

    # 20. hepatocyte_lipotoxicity_dnl (25)
    entries.extend(_make_entries(
        "hepatocyte_lipotoxicity_dnl", "organelles", "Hepatocyte De Novo Lipogenesis & Lipotoxicity",
        [
            ("lip_fructose_khk_dnl", "Fructose Ketohexokinase (KHK) ATP-Depleting Hepatic Lipogenesis", "terracotta", "dnl_srebp1c_lipogenesis", ["fructose", "khk", "dnl", "masld"], ["GO:0006633"]),
            ("lip_srebp1c_acc_fasn", "Insulin-Activated SREBP-1c Driving ACC1, FASN, and SCD1 Lipogenesis", "muted_ochre", "dnl_srebp1c_lipogenesis", ["srebp1c", "acc1", "fasn", "scd1"], ["GO:0006633"]),
            ("lip_chrebp_glucose_dnl", "Carbohydrate-Responsive ChREBP Glycolytic-to-Lipogenic Flux", "slate_blue", "dnl_srebp1c_lipogenesis", ["chrebp", "mlxipl", "dnl"], ["GO:0006633"]),
            ("lip_acly_citrate_acetyl", "ATP-Citrate Lyase (ACLY) Exporting Mitochondrial Citrate for DNL", "sage_teal", "dnl_srebp1c_lipogenesis", ["acly", "citrate", "malonyl_coa"], ["GO:0006633"]),
            ("lip_dgat2_tag_packaging", "ER DGAT1/DGAT2 Esterifying Diacylglycerol into Neutral TAG Droplets", "dusty_plum", "dnl_srebp1c_lipogenesis", ["dgat2", "triglyceride", "lipid_droplet"], ["GO:0019432"]),
            ("lip_vldl_apob100_mtp", "Hepatocyte ER MTP-ApoB100 Assembly and VLDL Triglyceride Export", "slate_blue", "vldl_export_block", ["vldl", "apob100", "mtp", "lipid_export"], ["GO:0034370"]),
            ("lip_tm6sf2_e167k_trap", "TM6SF2 E167K Variant Impairing VLDL Lipidation and Trapping Liver Fat", "terracotta", "vldl_export_block", ["tm6sf2", "vldl_block", "masld_genetics"], ["MONDO:0013209"]),
            ("lip_choline_pc_vldl_fail", "Phosphatidylcholine/PEMT Deficit Blocking Hepatic VLDL Secretion", "muted_ochre", "vldl_export_block", ["pemt", "choline", "vldl"], ["MONDO:0013209"]),
            ("lip_mboat7_pi_remodel", "MBOAT7 Variant Disrupting Phosphatidylinositol Remodeling in MASLD", "dusty_plum", "vldl_export_block", ["mboat7", "phospholipid", "masld"], ["MONDO:0013209"]),
            ("lip_atherogenic_vldl_surge", "Insulin-Resistant VLDL1 Overproduction Driving Dyslipidemia", "lab_graphite", "vldl_export_block", ["vldl1", "dyslipidemia", "apob"], ["GO:0034370"]),
            ("lip_cpt1a_malonyl_block", "Malonyl-CoA Inhibition of Mitochondrial CPT1A Blocking Beta-Oxidation", "terracotta", "beta_oxidation_ros", ["cpt1a", "malonyl_coa", "beta_oxidation"], ["GO:0006635"]),
            ("lip_peroxisome_vlcfa_ros", "Overloaded Peroxisomal Beta-Oxidation Generating H2O2 Oxidative Stress", "dusty_plum", "beta_oxidation_ros", ["peroxisome", "ros", "lipotoxicity"], ["GO:0006635"]),
            ("lip_free_cholesterol_cryst", "Hepatocyte Free Cholesterol Crystals Triggering Kupffer NLRP3", "muted_ochre", "beta_oxidation_ros", ["cholesterol_crystals", "lipotoxicity", "mash"], ["MONDO:0013209"]),
            ("lip_ferroptosis_4hne_mash", "Iron-Dependent Lipid Peroxidation (4-HNE/MDA) Hepatocyte Ferroptosis", "slate_blue", "beta_oxidation_ros", ["ferroptosis", "gpx4", "lipid_peroxidation"], ["GO:0097707"]),
            ("lip_mitochondrial_adapt_fail", "Loss of Hepatic Mitochondrial Flexibility from MASL to MASH", "lab_graphite", "beta_oxidation_ros", ["mitochondrial_dysfunction", "mash", "ros"], ["MONDO:0013209"]),
            ("lip_pnpla3_i148m_droplet", "PNPLA3 I148M Ubiquitin-Resistant Retention on Lipid Droplets (CGI-58 Trap)", "terracotta", "pnpla3_droplet_trap", ["pnpla3", "i148m", "masld_genetics"], ["MONDO:0013209"]),
            ("lip_hsd17b13_protective", "Protective HSD17B13 Loss-of-Function Lipid Droplet Retinol Dehydrogenase", "sage_teal", "pnpla3_droplet_trap", ["hsd17b13", "protective_variant", "mash"], ["MONDO:0013209"]),
            ("lip_marc1_protective_var", "Protective MARC1 Variant Reducing Hepatic Steatosis and Fibrosis", "slate_blue", "pnpla3_droplet_trap", ["marc1", "masld_genetics"], ["MONDO:0013209"]),
            ("lip_cideb_droplet_fusion", "CIDEB-Mediated Lipid Droplet Fusion Blocked by Protective LOF Variants", "muted_ochre", "pnpla3_droplet_trap", ["cideb", "lipid_droplet", "mash"], ["MONDO:0013209"]),
            ("lip_pnpla3_sirna_silence", "GalNAc-siRNA Targeting Hepatocyte PNPLA3 I148M to Clear Steatosis", "dusty_plum", "pnpla3_droplet_trap", ["galnac_sirna", "pnpla3", "precision_mash"], ["MONDO:0013209"]),
            ("lip_thr_beta_resmetirom", "Liver-Directed THR-Beta Agonist Clearing Steatosis via Beta-Oxidation", "sage_teal", "thr_beta_resmetirom_clear", ["thr_beta", "resmetirom", "mash_therapy"], ["MONDO:0013209"]),
            ("lip_thr_beta_mitophagy", "THR-Beta Stimulation of Hepatic Mitophagy and LDL Receptor Clearance", "slate_blue", "thr_beta_resmetirom_clear", ["thr_beta", "ldlr", "mitophagy"], ["MONDO:0013209"]),
            ("lip_ppar_pan_lanifibranor", "Pan-PPAR (Alpha/Delta/Gamma) Agonist Coordinating FAO and Antifibrosis", "muted_ochre", "thr_beta_resmetirom_clear", ["pan_ppar", "ppara", "pparg", "mash"], ["MONDO:0013209"]),
            ("lip_acc_fasn_inhibitor", "Small-Molecule ACC / FASN Inhibitor Halting Hepatic De Novo Lipogenesis", "dusty_plum", "thr_beta_resmetirom_clear", ["fasn_inhibitor", "acc_inhibitor", "dnl"], ["MONDO:0013209"]),
            ("lip_glp1_fgf21_steat_clear", "Endocrine Lipid-Burning Convergence Clearing Hepatocyte Droplets", "terracotta", "thr_beta_resmetirom_clear", ["steatosis_clearance", "beta_oxidation", "mash"], ["MONDO:0013209"]),
        ],
    ))


    # 21. hepatic_stellate_activation (25)
    entries.extend(_make_entries(
        "hepatic_stellate_activation", "cells-immune", "Hepatic Stellate Cell Activation & Liver Fibrosis",
        [
            ("hsc_quiescent_vit_a_store", "Quiescent Hepatic Stellate Cell (HSC) Vitamin A Retinyl-Ester Reservoir", "muted_ochre", "quiescent_vitamin_a_hsc", ["hsc", "quiescent", "vitamin_a", "space_of_disse"], ["CL:0000632"]),
            ("hsc_lrat_retinyl_droplets", "LRAT-Synthesized Perinuclear Retinyl Ester Droplets in Healthy HSC", "sage_teal", "quiescent_vitamin_a_hsc", ["lrat", "retinoid", "hsc"], ["CL:0000632"]),
            ("hsc_pparg_quiescence_keep", "PPAR-Gamma and LXR Sustaining Hepatic Stellate Cell Quiescence", "slate_blue", "quiescent_vitamin_a_hsc", ["pparg", "hsc_quiescence", "liver"], ["CL:0000632"]),
            ("hsc_pericyte_sinusoid_wrap", "Perivascular HSC Dendritic Processes Regulating Sinusoidal Tone", "dusty_plum", "quiescent_vitamin_a_hsc", ["hsc", "sinusoidal_pericyte", "liver"], ["CL:0000632"]),
            ("hsc_zone_specific_niche", "Periportal vs Pericentral Heterogeneity of Quiescent HSCs", "lab_graphite", "quiescent_vitamin_a_hsc", ["hsc_zonation", "single_cell", "liver"], ["CL:0000632"]),
            ("hsc_activated_myofibro", "Activated Alpha-SMA+ Contractile Hepatic Myofibroblast Secreting Collagen", "terracotta", "activated_myofibroblast", ["myofibroblast", "alpha_sma", "collagen_i", "fibrosis"], ["CL:0000632"]),
            ("hsc_vit_a_lipophagy_fuel", "Autophagic Lipophagy of Retinyl Droplets Fueling HSC Activation", "muted_ochre", "activated_myofibroblast", ["lipophagy", "hsc_activation", "autophagy"], ["CL:0000632"]),
            ("hsc_pdgf_bb_proliferate", "PDGF-BB/PDGFR-Beta Mitogenic Proliferation and Chemotaxis of HSCs", "dusty_plum", "activated_myofibroblast", ["pdgf", "pdgfrb", "hsc_proliferation"], ["CL:0000632"]),
            ("hsc_timp1_mmp_imbalance", "Activated HSC TIMP-1 Overexpression Blocking Collagen Degradation", "slate_blue", "activated_myofibroblast", ["timp1", "mmp", "liver_fibrosis"], ["GO:0030198"]),
            ("hsc_yap_taz_stiffness_loop", "Matrix Stiffness YAP/TAZ Mechanotransduction Positive Feedback in HSC", "lab_graphite", "activated_myofibroblast", ["yap_taz", "mechanotransduction", "fibrosis"], ["CL:0000632"]),
            ("hsc_disse_capillarization", "Space of Disse Fibrillar Collagen Deposition and LSEC Capillarization", "terracotta", "space_of_disse_capillarization", ["space_of_disse", "capillarization", "fibrosis"], ["MONDO:0013209"]),
            ("hsc_endothelin1_constric", "Endothelin-1 Driven HSC Contraction Elevating Portal Resistance", "dusty_plum", "space_of_disse_capillarization", ["endothelin_1", "portal_hypertension", "hsc"], ["CL:0000632"]),
            ("hsc_loxl2_collagen_xlink", "LOXL2 Enzymatic Cross-Linking Stabilizing Irreversible Scar Septa", "muted_ochre", "space_of_disse_capillarization", ["loxl2", "collagen_crosslink", "fibrosis"], ["GO:0030198"]),
            ("hsc_portal_fibroblast_bili", "Portal Fibroblast Activation in Cholestatic Biliary Fibrosis", "slate_blue", "space_of_disse_capillarization", ["portal_fibroblast", "biliary_fibrosis"], ["CL:0000632"]),
            ("hsc_ctgf_ccn2_matrix", "Connective Tissue Growth Factor (CCN2/CTGF) Amplifying ECM Scar", "sage_teal", "space_of_disse_capillarization", ["ctgf", "ccn2", "ecm"], ["GO:0030198"]),
            ("hsc_tgfb_smad23_col1a1", "TGF-Beta1 -> TbetaRI/II -> SMAD2/3/4 Transcriptional COL1A1 Drive", "terracotta", "tgfb_smad_collagen", ["tgfb", "smad2_3", "col1a1", "fibrogenesis"], ["GO:0007179"]),
            ("hsc_integrin_avb6_latent", "Integrin Alpha-v-Beta-1/6 Mechanical Activation of Latent TGF-Beta", "dusty_plum", "tgfb_smad_collagen", ["integrin_av", "latent_tgfb", "fibrosis"], ["GO:0007179"]),
            ("hsc_galectin3_profibrotic", "Macrophage Galectin-3 Sustaining HSC TGF-Beta Receptor Signaling", "muted_ochre", "tgfb_smad_collagen", ["galectin_3", "mash", "fibrosis"], ["GO:0007179"]),
            ("hsc_smad7_inhibitory_brake", "Inhibitory SMAD7 Negative Feedback Braking TGF-Beta Fibrosis", "sage_teal", "tgfb_smad_collagen", ["smad7", "tgfb_brake", "antifibrotic"], ["GO:0007179"]),
            ("hsc_nox1_nox4_ros_fibro", "HSC NADPH Oxidase NOX1/NOX4 ROS Amplifying Collagen Expression", "slate_blue", "tgfb_smad_collagen", ["nox4", "ros", "hsc", "fibrosis"], ["GO:0006979"]),
            ("hsc_inactivation_reversion", "Fibrosis Resolution: Activated Myofibroblast Reversion to Inactive HSC", "sage_teal", "hsc_reversion_resolution", ["fibrosis_reversal", "hsc_inactivation"], ["CL:0000632"]),
            ("hsc_senescence_nk_clear", "Senescent Activated HSCs Cleared by NK Cells Limiting Scar Extent", "slate_blue", "hsc_reversion_resolution", ["hsc_senescence", "nk_clearance", "fibrosis"], ["CL:0000632"]),
            ("hsc_ly6c_lo_restorative", "Restorative Ly6C-Low Macrophages Secreting MMP9/MMP12 Scar Collagenases", "muted_ochre", "hsc_reversion_resolution", ["restorative_macrophage", "mmp12", "resolution"], ["CL:0000235"]),
            ("hsc_fxr_antifibrotic_brake", "HSC FXR Activation Repressing Collagen and TIMP-1 Transcription", "dusty_plum", "hsc_reversion_resolution", ["fxr", "antifibrotic", "hsc"], ["CL:0000632"]),
            ("hsc_tcf21_quiescence_reset", "TCF21 Transcriptional Reprogramming Restoring HSC Quiescence", "lab_graphite", "hsc_reversion_resolution", ["tcf21", "hsc_reprogramming", "antifibrotic"], ["CL:0000632"]),
        ],
    ))

    # 22. kupffer_hepatic_crown (25)
    entries.extend(_make_entries(
        "kupffer_hepatic_crown", "cells-immune", "Kupffer Cells, Hepatic CLS & MASH Immunopathology",
        [
            ("kup_hepatic_cls_trem2", "Hepatic Crown-Like Structure (hCLS): TREM2+ LAMs Ringing Steatotic Remnant", "terracotta", "hepatic_cls_trem2", ["hcls", "trem2", "lam", "mash"], ["MONDO:0013209"]),
            ("kup_sam_cd9_spp1_scar", "Scar-Associated Macrophages (SAMs: TREM2+ CD9+ SPP1+) in Fibrotic Niche", "dusty_plum", "hepatic_cls_trem2", ["sam", "spp1", "osteopontin", "fibrosis"], ["CL:0000235"]),
            ("kup_momf_ccr2_replace", "Bone-Marrow CCR2+ Monocyte-Derived Macrophages Replacing Dying Kupffer Cells", "muted_ochre", "hepatic_cls_trem2", ["momf", "ccr2", "kupffer_depletion"], ["CL:0000235"]),
            ("kup_hcls_fibrosis_hotspot", "hCLS Microenvironment Directly Nucleating Perisinusoidal HSC Collagen", "slate_blue", "hepatic_cls_trem2", ["hcls", "hsc_crosstalk", "mash"], ["MONDO:0013209"]),
            ("kup_efferocytosis_mertk", "Macrophage MerTK Efferocytosis Clearing Apoptotic Steatotic Hepatocytes", "sage_teal", "hepatic_cls_trem2", ["mertk", "efferocytosis", "mash"], ["GO:0006909"]),
            ("kup_resident_clec4f_patrol", "Embryonic Resident CLEC4F+ TIM4+ Kupffer Cell Intrasinusoidal Patrol", "sage_teal", "kupffer_sinusoid_patrol", ["kupffer_cell", "clec4f", "tim4", "sinusoid"], ["CL:0000091"]),
            ("kup_crig_bacterial_capture", "Kupffer CRIg Complement Receptor Capturing Portal Blood Bacteria", "slate_blue", "kupffer_sinusoid_patrol", ["crig", "vsig4", "kupffer_cell"], ["CL:0000091"]),
            ("kup_iron_heme_recycling", "Kupffer Cell Erythrophagocytosis and Hepatic Iron Homeostasis", "muted_ochre", "kupffer_sinusoid_patrol", ["kupffer_cell", "iron_recycling", "ferritin"], ["CL:0000091"]),
            ("kup_lxr_id3_niche_identity", "Hepatocyte/LSEC Notch-BMP9-LXR Niche Imprinting Kupffer Identity", "dusty_plum", "kupffer_sinusoid_patrol", ["lxr", "id3", "kupffer_niche"], ["CL:0000091"]),
            ("kup_tolerogenic_il10_tgfb", "Steady-State Tolerogenic Kupffer Cell Portal Antigen Suppression", "lab_graphite", "kupffer_sinusoid_patrol", ["immune_tolerance", "il10", "kupffer_cell"], ["CL:0000091"]),
            ("kup_lps_tlr4_nlrp3_fire", "Portal LPS-TLR4-NF-kB Priming and NLRP3 Inflammasome Activation in MASH", "terracotta", "lps_tlr4_inflammasome", ["tlr4", "nlrp3", "lps", "mash"], ["GO:0072559"]),
            ("kup_caspase1_il1b_gsdmd", "NLRP3-Caspase-1 Maturation of IL-1beta and Gasdermin-D Pyroptosis", "dusty_plum", "lps_tlr4_inflammasome", ["caspase_1", "il1b", "pyroptosis"], ["GO:0072559"]),
            ("kup_mtdna_tlr9_sting", "Hepatocyte-Released Oxidized mtDNA Activating Kupffer TLR9 and STING", "muted_ochre", "lps_tlr4_inflammasome", ["mtdna", "tlr9", "cgas_sting", "mash"], ["MONDO:0013209"]),
            ("kup_cholesterol_nlrp3_trig", "Phagocytosed Free Cholesterol Crystals Rupturing Kupffer Lysosomes", "slate_blue", "lps_tlr4_inflammasome", ["cholesterol_crystals", "nlrp3", "kupffer"], ["MONDO:0013209"]),
            ("kup_tnfa_hepatocyte_death", "Kupffer TNF-alpha Driving Hepatocyte RIPK1/Caspase-8 Cell Death", "lab_graphite", "lps_tlr4_inflammasome", ["tnfa", "kupffer", "hepatocyte_injury"], ["MONDO:0013209"]),
            ("kup_neutrophil_nets_mash", "Infiltrating Neutrophil Extracellular Traps (NETs) Promoting MASH-HCC", "terracotta", "neutrophil_nets_mash", ["nets", "neutrophil", "mash_hcc"], ["GO:0006954"]),
            ("kup_mpo_oxidative_mash", "Neutrophil Myeloperoxidase (MPO) Amplifying Hepatic Oxidative Fibrosis", "muted_ochre", "neutrophil_nets_mash", ["mpo", "neutrophil", "mash"], ["MONDO:0013209"]),
            ("kup_platelet_gpi_mash", "Intrahepatic Platelet GPIb-Alpha Cargo Recruiting Kupffer and Neutrophils", "dusty_plum", "neutrophil_nets_mash", ["platelets", "gpiba", "mash"], ["MONDO:0013209"]),
            ("kup_cxcl1_neutrophil_homing", "Hepatocyte CXCL1/IL-8 Driving Early Neutrophilic Lobular Infiltration", "slate_blue", "neutrophil_nets_mash", ["cxcl1", "cxcr2", "neutrophil"], ["GO:0030593"]),
            ("kup_il17_th17_neutrophil", "Hepatic Th17 IL-17A Axis Amplifying Neutrophil and HSC Fibrogenesis", "sage_teal", "neutrophil_nets_mash", ["th17", "il17a", "mash"], ["MONDO:0013209"]),
            ("kup_cxcr6_cd8_autoaggr", "Metabolically Activated CXCR6+ PD1+ Auto-Aggressive CD8+ T Cells in MASH", "terracotta", "cd8_autoaggressive_t", ["cxcr6", "cd8_t_cell", "autoaggression", "mash"], ["CL:0000625"]),
            ("kup_acetate_il15_cd8_kill", "Acetate and IL-15 Triggering Antigen-Independent P2RX7 Hepatocyte Killing", "dusty_plum", "cd8_autoaggressive_t", ["p2rx7", "il15", "cd8_mash"], ["CL:0000625"]),
            ("kup_pd1_checkpoint_mash_hcc", "Impaired Anti-PD1 Immunotherapy Efficacy in MASH-Driven HCC", "lab_graphite", "cd8_autoaggressive_t", ["pd1", "mash_hcc", "immunotherapy"], ["DOID:684"]),
            ("kup_iga_plasma_cell_mash", "Mucosal-Derived IgA+ PD-L1+ Plasma Cells Suppressing HCC Surveillance", "muted_ochre", "cd8_autoaggressive_t", ["iga_plasma_cell", "mash_hcc", "immune_evasion"], ["DOID:684"]),
            ("kup_dc_cdc1_cross_present", "Hepatic Conventional Dendritic Cell cDC1 Priming MASH T-Cell Injury", "slate_blue", "cd8_autoaggressive_t", ["cdc1", "dendritic_cell", "mash"], ["CL:0000990"]),
        ],
    ))

    # 23. bile_acid_enterohepatic_fxr (25)
    entries.extend(_make_entries(
        "bile_acid_enterohepatic_fxr", "signaling-arrows", "Bile Acid Enterohepatic Circulation & FXR/FGF19",
        [
            ("ba_enterohepatic_95pct_loop", "Enterohepatic Bile Acid Circulation: Liver -> Gallbladder -> Ileum -> Portal", "sage_teal", "enterohepatic_full_loop", ["enterohepatic", "bile_acid", "portal_vein"], ["GO:0015721"]),
            ("ba_cyp7a1_classic_synth", "Hepatic Classic CYP7A1 Bile Acid Synthesis (Cholic & CDCA)", "slate_blue", "enterohepatic_full_loop", ["cyp7a1", "primary_bile_acid", "liver"], ["GO:0006699"]),
            ("ba_cyp27a1_alternative_ba", "Alternative Acidic CYP27A1/CYP7B1 Bile Acid Biosynthetic Pathway", "muted_ochre", "enterohepatic_full_loop", ["cyp27a1", "bile_acid_synthesis"], ["GO:0006699"]),
            ("ba_gallbladder_cck_empty", "Postprandial CCK Gallbladder Contraction Releasing Micellar Bile", "terracotta", "enterohepatic_full_loop", ["gallbladder", "cck", "bile_release"], ["UBERON:0002110"]),
            ("ba_ntcp_oatp_hepatic_reup", "Sinusoidal Basolateral NTCP (SLC10A1) Portal Bile Acid Reuptake", "dusty_plum", "enterohepatic_full_loop", ["ntcp", "slc10a1", "hepatic_uptake"], ["GO:0015721"]),
            ("ba_ileal_asbt_fxr_fgf19", "Terminal Ileum ASBT Uptake -> Nuclear FXR-RXR -> Portal FGF19 Secretion", "sage_teal", "ileal_fxr_fgf19", ["asbt", "fxr", "fgf19", "ileum"], ["GO:0015721"]),
            ("ba_fgf19_fgfr4_klotho_brk", "Portal FGF19 Binding Hepatic FGFR4/Beta-Klotho Repressing CYP7A1", "slate_blue", "ileal_fxr_fgf19", ["fgf19", "fgfr4", "beta_klotho", "cyp7a1"], ["GO:0006699"]),
            ("ba_hepatic_fxr_shp_rep", "Hepatocyte FXR-SHP (NR0B2) Feedback Repression of CYP7A1 and SREBP-1c", "muted_ochre", "ileal_fxr_fgf19", ["fxr", "shp", "nr1h4", "mash"], ["GO:0006699"]),
            ("ba_ost_alpha_beta_export", "Enterocyte Basolateral OST-Alpha/Beta Heterodimer Portal Bile Export", "dusty_plum", "ileal_fxr_fgf19", ["ost_alpha_beta", "enterocyte", "bile_acid"], ["GO:0015721"]),
            ("ba_obeticholic_fxr_agonist", "Semi-Synthetic FXR Agonist Modulating Bile Pool and Antifibrotic Genes", "terracotta", "ileal_fxr_fgf19", ["fxr_agonist", "pbc", "mash"], ["GO:0015721"]),
            ("ba_bsep_abcb11_canalicular", "Canalicular BSEP (ABCB11) ATP-Dependent Bile Salt Secretion", "sage_teal", "hepatic_canalicular_bsep", ["bsep", "abcb11", "canaliculus"], ["GO:0015721"]),
            ("ba_mdr3_abcb4_micelle", "Canalicular MDR3 (ABCB4) Phosphatidylcholine Floppase Mixed Micelle", "slate_blue", "hepatic_canalicular_bsep", ["mdr3", "abcb4", "phosphatidylcholine"], ["GO:0015721"]),
            ("ba_abcg5_g8_cholesterol", "Canalicular ABCG5/ABCG8 Heterodimer Biliary Cholesterol Efflux", "muted_ochre", "hepatic_canalicular_bsep", ["abcg5_g8", "cholesterol_efflux", "bile"], ["GO:0015721"]),
            ("ba_mrp2_bilirubin_export", "Canalicular MRP2 (ABCC2) Conjugated Bilirubin and Glutathione Export", "dusty_plum", "hepatic_canalicular_bsep", ["mrp2", "bilirubin", "canaliculus"], ["GO:0015721"]),
            ("ba_cholangiocyte_bicarb", "Cholangiocyte CFTR-AE2 Bicarbonate Umbrella Protecting Biliary Epithelium", "terracotta", "hepatic_canalicular_bsep", ["bicarbonate_umbrella", "cholangiocyte", "ae2"], ["CL:1000488"]),
            ("ba_tgr5_gpbar1_lcell_glp1", "Secondary Bile Acid (LCA/DCA) Activating TGR5 (GPBAR1) L-Cell GLP-1", "sage_teal", "tgr5_gpcr_signaling", ["tgr5", "gpbar1", "secondary_bile_acid", "glp1"], ["GO:0007186"]),
            ("ba_tgr5_bat_dio2_thermo", "Bile Acid TGR5-cAMP-DIO2 Induction of Brown Adipose Thermogenesis", "terracotta", "tgr5_gpcr_signaling", ["tgr5", "dio2", "thermogenesis"], ["GO:0050873"]),
            ("ba_tgr5_kupffer_anti_inf", "Kupffer Cell TGR5 cAMP Suppression of NF-kB and NLRP3 Inflammasome", "slate_blue", "tgr5_gpcr_signaling", ["tgr5", "kupffer", "anti_inflammatory"], ["GO:0007186"]),
            ("ba_pxr_vdr_lca_detox", "Intestinal/Hepatic PXR and VDR Detoxification of Lithocholic Acid", "dusty_plum", "tgr5_gpcr_signaling", ["pxr", "vdr", "lca", "detoxification"], ["GO:0006805"]),
            ("ba_udca_cytoprotective", "Hydrophilic Ursodeoxycholic Acid (UDCA) Choleretic Cytoprotection", "muted_ochre", "tgr5_gpcr_signaling", ["udca", "cytoprotection", "cholestasis"], ["CHEBI:9907"]),
            ("ba_cholestasis_duct_block", "Obstructive Cholestasis Toxic Hydrophobic Bile Salt Accumulation", "terracotta", "cholestasis_bile_buildup", ["cholestasis", "bile_obstruction", "toxicity"], ["DOID:13580"]),
            ("ba_pbc_autoimmune_ama", "Primary Biliary Cholangitis (PBC) Small Bile Duct Destruction", "dusty_plum", "cholestasis_bile_buildup", ["pbc", "cholangitis", "autoimmune"], ["DOID:12236"]),
            ("ba_psc_onion_skin_fibro", "Primary Sclerosing Cholangitis (PSC) Concentric Periductal Fibrosis", "lab_graphite", "cholestasis_bile_buildup", ["psc", "biliary_fibrosis", "cholestasis"], ["DOID:13580"]),
            ("ba_pfic_bsep_deficiency", "Progressive Familial Intrahepatic Cholestasis (PFIC-2) BSEP Loss", "muted_ochre", "cholestasis_bile_buildup", ["pfic2", "bsep", "cholestasis"], ["MONDO:0011220"]),
            ("ba_asbt_inhibitor_pruritus", "Ileal ASBT Inhibitor Diverting Bile Acids to Fecal Excretion", "sage_teal", "cholestasis_bile_buildup", ["asbt_inhibitor", "cholestasis", "pruritus"], ["DOID:13580"]),
        ],
    ))

    # 24. gut_liver_barrier_axis (25)
    entries.extend(_make_entries(
        "gut_liver_barrier_axis", "receptors-membranes", "Gut-Liver Axis, Microbiome & Epithelial Barrier",
        [
            ("gut_intact_tight_junction", "Intact Intestinal Epithelial Tight Junctions (Claudin/Occludin/ZO-1)", "sage_teal", "intact_gut_barrier", ["tight_junction", "zo1", "gut_barrier"], ["GO:0070160"]),
            ("gut_muc2_mucin_bilayer", "Colonic Inner Sterile and Outer Colonized MUC2 Mucin Barrier", "slate_blue", "intact_gut_barrier", ["muc2", "mucus_layer", "gut_barrier"], ["UBERON:0001155"]),
            ("gut_vascular_barrier_gvb", "Intestinal Gut-Vascular Barrier (GVB) Endothelial PV1 Gatekeeper", "dusty_plum", "intact_gut_barrier", ["gvb", "pv1", "portal_axis"], ["UBERON:0001155"]),
            ("gut_akkermansia_mucin_fit", "Commensal Akkermansia muciniphila Fortifying Intestinal Tight Junctions", "muted_ochre", "intact_gut_barrier", ["akkermansia", "microbiome", "gut_barrier"], ["NCBITaxon:239935"]),
            ("gut_secretory_iga_shield", "Mucosal Secretory IgA (sIgA) Immune Exclusion of Pathobionts", "lab_graphite", "intact_gut_barrier", ["siga", "mucosal_immunity", "microbiome"], ["GO:0002385"]),
            ("gut_leaky_lps_portal_mash", "Intestinal Hyperpermeability (Leaky Gut) Portal LPS Translocation to Liver", "terracotta", "leaky_gut_lps_portal", ["leaky_gut", "lps", "portal_vein", "mash"], ["MONDO:0013209"]),
            ("gut_zonulin_tj_disassembly", "Zonulin-Mediated Tight Junction Disassembly and Paracellular Leak", "dusty_plum", "leaky_gut_lps_portal", ["zonulin", "tight_junction", "permeability"], ["GO:0070160"]),
            ("gut_metabolic_endotoxemia", "High-Fat-Diet Metabolic Endotoxemia Chylomicron-LPS Co-Transport", "muted_ochre", "leaky_gut_lps_portal", ["endotoxemia", "lps", "high_fat_diet"], ["MONDO:0011122"]),
            ("gut_dysbiosis_proteobact", "MASH-Associated Gut Dysbiosis Proteobacteria and Enterobacteriaceae Bloom", "slate_blue", "leaky_gut_lps_portal", ["dysbiosis", "proteobacteria", "mash"], ["MONDO:0013209"]),
            ("gut_aging_barrier_inflamm", "Age-Associated Gut Barrier Erosion Fueling Systemic Inflammaging", "lab_graphite", "leaky_gut_lps_portal", ["aging_gut", "inflammaging", "dysbiosis"], ["GO:0007568"]),
            ("gut_scfa_butyrate_colon", "Microbial Fiber Fermentation Butyrate Fueling Colonocyte Beta-Oxidation", "sage_teal", "scfa_butyrate_protect", ["butyrate", "scfa", "colonocyte", "microbiome"], ["CHEBI:17968"]),
            ("gut_scfa_hdac_treg_calm", "Butyrate and Propionate HDAC Inhibition Expanding Colonic Tregs", "slate_blue", "scfa_butyrate_protect", ["scfa", "hdac", "treg", "gut"], ["CHEBI:17968"]),
            ("gut_propionate_portal_glu", "Microbial Propionate Intestinal Gluconeogenesis and Satiety Signaling", "muted_ochre", "scfa_butyrate_protect", ["propionate", "scfa", "gut_brain"], ["CHEBI:30768"]),
            ("gut_indole_ahr_il22_seal", "Microbial Tryptophan Indoles Activating AhR-IL-22 Mucosal Repair", "dusty_plum", "scfa_butyrate_protect", ["indole", "ahr", "il22", "barrier"], ["GO:0070160"]),
            ("gut_prebiotic_inulin_axis", "Prebiotic Soluble Fiber Restoring SCFA-Producing Bifidobacterium/Faecalibacterium", "terracotta", "scfa_butyrate_protect", ["prebiotic", "fiber", "microbiome"], ["GO:0044419"]),
            ("gut_bsh_7alpha_dehydrox", "Microbial BSH Deconjugation and 7-Alpha-Dehydroxylation to DCA/LCA", "sage_teal", "microbiome_secondary_ba", ["bsh", "secondary_bile_acid", "dca", "lca"], ["GO:0006699"]),
            ("gut_isoallolca_treg_axis", "Microbial Secondary Bile Acid isoalloLCA Promoting Anti-Inflammatory Tregs", "dusty_plum", "microbiome_secondary_ba", ["isoallolca", "bile_acid", "treg"], ["GO:0006699"]),
            ("gut_tmao_choline_fmo3", "Microbial Choline-to-TMA Conversion and Hepatic FMO3 Oxidation to TMAO", "terracotta", "microbiome_secondary_ba", ["tmao", "fmo3", "cardiometabolic"], ["GO:0006805"]),
            ("gut_imidazol_propionate", "Microbial Histidine Metabolite Imidazole Propionate Impairing Insulin-mTOR", "muted_ochre", "microbiome_secondary_ba", ["imidazole_propionate", "t2d", "microbiome"], ["DOID:9352"]),
            ("gut_centenarian_bile_sig", "Centenarian Longevity Microbiome Enriched in Protective Secondary Bile Acids", "slate_blue", "microbiome_secondary_ba", ["centenarian", "longevity_microbiome", "bile_acid"], ["GO:0007568"]),
            ("gut_klebsiella_ethanol_mash", "High-Alcohol-Producing Klebsiella pneumoniae Endogenous Ethanol MASH", "terracotta", "endogenous_ethanol_mash", ["endogenous_ethanol", "klebsiella", "mash"], ["MONDO:0013209"]),
            ("gut_acetaldehyde_tj_break", "Microbial Ethanol-to-Acetaldehyde Disruption of Colonic Tight Junctions", "dusty_plum", "endogenous_ethanol_mash", ["acetaldehyde", "leaky_gut", "ald"], ["MONDO:0013209"]),
            ("gut_fructose_microbe_acet", "Intestinal Microbial Fructose-to-Acetate Fueling Hepatic Lipogenesis", "muted_ochre", "endogenous_ethanol_mash", ["fructose", "microbial_acetate", "dnl"], ["GO:0006633"]),
            ("gut_fungal_mycobiome_mash", "Gut Mycobiome Candida Overgrowth Driving Portal Beta-Glucan Liver Injury", "lab_graphite", "endogenous_ethanol_mash", ["mycobiome", "candida", "gut_liver"], ["MONDO:0013209"]),
            ("gut_bacteriophage_cytolysin", "Targeted Phage Therapy Clearing Hepatotoxic Gut Pathobionts", "sage_teal", "endogenous_ethanol_mash", ["phage_therapy", "gut_liver", "microbiome"], ["MONDO:0013209"]),
        ],
    ))

    # 25. ketogenesis_fasting_switch (25)
    entries.extend(_make_entries(
        "ketogenesis_fasting_switch", "signaling-arrows", "Caloric Restriction, Fasting & Ketogenesis Switches",
        [
            ("ket_fed_insulin_anabolic", "Fed Postprandial Switch: High Insulin -> Glycolysis, Glycogen, and DNL", "slate_blue", "fed_glycolysis_lipogenesis", ["fed_state", "glycolysis", "lipogenesis", "insulin"], ["GO:0042593"]),
            ("ket_malonyl_coa_fao_brake", "Fed-State ACC Malonyl-CoA Inhibition of CPT1A Halting Ketogenesis", "terracotta", "fed_glycolysis_lipogenesis", ["malonyl_coa", "cpt1a", "fed_switch"], ["GO:0006635"]),
            ("ket_pdh_pyruvate_entry", "Insulin-Activated PDH Channeling Glucose into Mitochondrial TCA", "sage_teal", "fed_glycolysis_lipogenesis", ["pdh", "glycolysis", "fed_state"], ["GO:0006096"]),
            ("ket_overnutrition_overflow", "Chronic Continuous Feeding Locking Metabolic Switch in Anabolic Mode", "dusty_plum", "fed_glycolysis_lipogenesis", ["overnutrition", "metabolic_syndrome"], ["MONDO:0011122"]),
            ("ket_high_carb_rq_1_0", "Postprandial Carbohydrate Oxidation High Respiratory Quotient (RQ ~ 1.0)", "muted_ochre", "fed_glycolysis_lipogenesis", ["respiratory_quotient", "carbohydrate_oxidation"], ["GO:0042593"]),
            ("ket_fasted_hmgcs2_bhb", "Fasting Metabolic Switch: PPAR-Alpha/HMGCS2 Hepatic Ketogenesis (BHB)", "muted_ochre", "fasted_ketogenesis_bhb", ["ketogenesis", "hmgcs2", "beta_hydroxybutyrate", "fasting"], ["GO:0046951"]),
            ("ket_bdh1_acac_to_bhb", "Mitochondrial BDH1 Converting Acetoacetate to Beta-Hydroxybutyrate", "sage_teal", "fasted_ketogenesis_bhb", ["bdh1", "acetoacetate", "bhb"], ["GO:0046951"]),
            ("ket_bhb_hdac_nlrp3_signal", "Beta-Hydroxybutyrate Signaling: Class I HDAC and NLRP3 Inflammasome Block", "dusty_plum", "fasted_ketogenesis_bhb", ["bhb_signaling", "hdac_inhibitor", "nlrp3"], ["GO:0046951"]),
            ("ket_bhb_hcar2_gpr109a", "Ketone Body BHB Activation of Adipocyte HCAR2 (GPR109A) Antilipolytic Loop", "slate_blue", "fasted_ketogenesis_bhb", ["hcar2", "gpr109a", "bhb"], ["GO:0046951"]),
            ("ket_dka_uncontrolled_keto", "Insulin-Deficient Diabetic Ketoacidosis Unchecked Lipolysis and Ketosis", "terracotta", "fasted_ketogenesis_bhb", ["dka", "ketoacidosis", "t1d"], ["DOID:9744"]),
            ("ket_brain_mct1_scot_fuel", "Fasting Ketone Body MCT1 Crossing BBB and Neuronal SCOT (OXCT1) Oxidation", "slate_blue", "ketone_brain_oxidation", ["scot", "oxct1", "brain_ketones", "mct1"], ["GO:0046952"]),
            ("ket_failing_heart_bhb_fuel", "Failing Myocardium Adaptive Shift to Efficient Beta-Hydroxybutyrate Fuel", "terracotta", "ketone_brain_oxidation", ["cardiac_ketones", "heart_failure", "bhb"], ["GO:0046952"]),
            ("ket_skeletal_muscle_ketoly", "Endurance Muscle Ketolysis Sparing Glycogen via OXCT1/ACAT1", "sage_teal", "ketone_brain_oxidation", ["ketolysis", "muscle", "oxct1"], ["GO:0046952"]),
            ("ket_ketone_ester_exogenous", "Exogenous Ketone Monoester Elevating Systemic BHB Without Fasting", "muted_ochre", "ketone_brain_oxidation", ["ketone_ester", "bhb", "metabolic"], ["GO:0046952"]),
            ("ket_bhb_histone_bhbyl", "Fasting BHB Histone Lysine Beta-Hydroxybutyrylation (Kbhb) Epigenetics", "dusty_plum", "ketone_brain_oxidation", ["kbhb", "epigenetics", "fasting"], ["GO:0046951"]),
            ("ket_caloric_restriction_cr", "Caloric Restriction (20-30% CR) Longevity Switch: AMPK/SIRT1 Up, mTOR Down", "sage_teal", "caloric_restriction_switch", ["caloric_restriction", "longevity", "ampk", "mtor"], ["GO:0007568"]),
            ("ket_intermittent_fasting", "Intermittent Fasting / Time-Restricted Eating Repeated Flip-Flop Switch", "slate_blue", "caloric_restriction_switch", ["intermittent_fasting", "trf", "metabolic_switch"], ["GO:0042593"]),
            ("ket_methionine_restrict", "Dietary Methionine and BCAA Restriction Extending Healthspan via FGF21", "muted_ochre", "caloric_restriction_switch", ["methionine_restriction", "fgf21", "longevity"], ["GO:0007568"]),
            ("ket_fasting_mimicking_fmd", "Fasting-Mimicking Diet Periodic Autophagy and Stem Cell Regeneration", "dusty_plum", "caloric_restriction_switch", ["fmd", "autophagy", "regeneration"], ["GO:0007568"]),
            ("ket_cr_mimetic_metformin", "Caloric Restriction Mimetics (Metformin, Spermidine, Acarbose, Rapamycin)", "terracotta", "caloric_restriction_switch", ["cr_mimetic", "geroprotector", "longevity"], ["GO:0007568"]),
            ("ket_metabolic_inflexibility", "Obesity and T2D Metabolic Inflexibility: Blunted Fed-to-Fasted RQ Shift", "terracotta", "metabolic_inflexibility", ["metabolic_inflexibility", "rq", "insulin_resistance"], ["DOID:9352"]),
            ("ket_impaired_ketogenesis", "Advanced MASH Impaired Hepatic Ketogenesis Diverting Acetyl-CoA to TCA", "dusty_plum", "metabolic_inflexibility", ["ketogenesis_impairment", "mash", "hmgcs2"], ["MONDO:0013209"]),
            ("ket_fasting_hyperinsulin", "Fasting Hyperinsulinemia Locking Out Lipolysis and Lipid Oxidation", "lab_graphite", "metabolic_inflexibility", ["hyperinsulinemia", "metabolic_inflexibility"], ["DOID:9352"]),
            ("ket_aging_substrate_rigid", "Aged Mitochondrial Substrate Rigidity and Reduced Fasting Flexibility", "muted_ochre", "metabolic_inflexibility", ["aging_metabolism", "substrate_flexibility"], ["GO:0007568"]),
            ("ket_rebound_weight_adapt", "Metabolic Adaptation Reduced Energy Expenditure After Severe Restriction", "slate_blue", "metabolic_inflexibility", ["metabolic_adaptation", "thermogenesis"], ["GO:0042593"]),
        ],
    ))

    # 26. senescent_cell_morphology (25)
    entries.extend(_make_entries(
        "senescent_cell_morphology", "cells-immune", "Cellular Senescence Morphology & Markers",
        [
            ("sen_flattened_sahf_sabgal", "Canonical Senescent Cell: Flattened Morphology, SAHF, and SA-Beta-Gal+", "sage_teal", "flattened_sahf_sabgal", ["senescence", "sahf", "sa_beta_gal", "lysosome"], ["GO:0090398"]),
            ("sen_replicative_hayflick", "Replicative Senescence at Hayflick Limit with Enlarged Lysosomal Mass", "slate_blue", "flattened_sahf_sabgal", ["hayflick_limit", "replicative_senescence"], ["GO:0090399"]),
            ("sen_oncogene_induced_ois", "Oncogene-Induced Senescence (RAS/BRAF) Dense SAHF Heterochromatin", "dusty_plum", "flattened_sahf_sabgal", ["ois", "ras_senescence", "sahf"], ["GO:0090402"]),
            ("sen_therapy_induced_tis", "Chemotherapy/Radiation Therapy-Induced Senescence (TIS) Giant Cell", "terracotta", "flattened_sahf_sabgal", ["tis", "therapy_senescence", "dna_damage"], ["GO:0090398"]),
            ("sen_lipofuscin_gl13_accum", "Senescent Lysosomal Lipofuscin Autofluorescent Pigment Accumulation", "muted_ochre", "flattened_sahf_sabgal", ["lipofuscin", "glb1", "senescence_marker"], ["GO:0090398"]),
            ("sen_ddr_gh2ax_53bp1_p53", "Persistent DNA Damage Foci (gamma-H2AX / 53BP1) Activating p53-p21", "terracotta", "dna_damage_p53_p21", ["gamma_h2ax", "53bp1", "p53", "p21"], ["GO:0090398"]),
            ("sen_telomere_taf_foci", "Telomere-Associated DNA Damage Foci (TAFs) Driving Post-Mitotic Senescence", "dusty_plum", "dna_damage_p53_p21", ["taf", "telomere_damage", "senescence"], ["GO:0090398"]),
            ("sen_p21cip1_cdk2_arrest", "CDKN1A (p21Cip1) Inhibiting CDK2-Cyclin E to Enforce Cell-Cycle Arrest", "slate_blue", "dna_damage_p53_p21", ["p21", "cdkn1a", "cdk2", "cell_cycle_arrest"], ["GO:0090398"]),
            ("sen_atm_atr_chk2_axis", "Chronic ATM/ATR-CHK2 Kinase Signaling Stabilizing Nuclear p53", "muted_ochre", "dna_damage_p53_p21", ["atm", "chk2", "ddr", "senescence"], ["GO:0006974"]),
            ("sen_oxidative_stress_sips", "Stress-Induced Premature Senescence (SIPS) from Mitochondrial ROS", "sage_teal", "dna_damage_p53_p21", ["sips", "ros", "oxidative_senescence"], ["GO:0090398"]),
            ("sen_p16ink4a_rb_lock", "CDKN2A (p16INK4a) CDK4/6 Block Locking Hypophosphorylated RB Arrest", "terracotta", "p16_rb_cell_cycle_arrest", ["p16ink4a", "cdkn2a", "rb", "e2f"], ["GO:0090398"]),
            ("sen_e2f_silencing_sahf", "RB-Mediated Silencing of E2F Proliferative Genes inside SAHF", "dusty_plum", "p16_rb_cell_cycle_arrest", ["e2f", "rb", "sahf", "arrest"], ["GO:0090398"]),
            ("sen_deep_late_senescence", "Deep Late-Stage Senescence Irreversible p16 High / L1 Retrotransposon", "lab_graphite", "p16_rb_cell_cycle_arrest", ["deep_senescence", "line1", "p16"], ["GO:0090398"]),
            ("sen_hepatocyte_p21_masld", "Steatotic Senescent Hepatocyte p21+/p16+ Driving MASLD Progression", "muted_ochre", "p16_rb_cell_cycle_arrest", ["senescent_hepatocyte", "masld", "p21"], ["MONDO:0013209"]),
            ("sen_postmitotic_neuron_sen", "Post-Mitotic Neuronal and Cardiomyocyte Senescence-Like Phenotype", "slate_blue", "p16_rb_cell_cycle_arrest", ["postmitotic_senescence", "neuron", "aging"], ["GO:0090398"]),
            ("sen_lamin_b1_loss_bleb", "Loss of Nuclear Lamin B1 Causing Envelope Blebbing and Chromatin Loss", "dusty_plum", "nuclear_lamin_b1_loss", ["lamin_b1", "nuclear_bleb", "senescence"], ["GO:0090398"]),
            ("sen_progerin_hutchinson", "Hutchinson-Gilford Progeria Lamin A (Progerin) Nuclear Lobulation", "terracotta", "nuclear_lamin_b1_loss", ["progerin", "lmna", "progeria", "aging"], ["MONDO:0008310"]),
            ("sen_hmgb1_nuclear_export", "Nuclear HMGB1 Alarmin Loss and Extracellular Release in Early Senescence", "muted_ochre", "nuclear_lamin_b1_loss", ["hmgb1", "alarmin", "senescence"], ["GO:0090398"]),
            ("sen_lad_detachment_chrom", "Lamina-Associated Domain (LAD) Detachment and Heterochromatin Rearrangement", "slate_blue", "nuclear_lamin_b1_loss", ["lad", "chromatin", "lamin_b1"], ["GO:0090398"]),
            ("sen_nucleolar_enlargement", "Senescent Enlarged Fused Nucleolus Elevated Ribosome Biogenesis", "sage_teal", "nuclear_lamin_b1_loss", ["nucleolus", "senescence", "aging"], ["GO:0090398"]),
            ("sen_ccf_cgas_sting_sasp", "Cytoplasmic Chromatin Fragments (CCF) Activating cGAS-STING-SASP", "terracotta", "cytoplasmic_ccf_cgas", ["ccf", "cgas", "sting", "sasp"], ["GO:0090398"]),
            ("sen_line1_cdna_ifn1", "Derepressed LINE-1 Retrotransposon Cytoplasmic cDNA Triggering IFN-I", "dusty_plum", "cytoplasmic_ccf_cgas", ["line1", "retrotransposon", "ifn1", "aging"], ["GO:0090398"]),
            ("sen_mtdna_leak_cgas", "Minority MOMP Mitochondrial DNA Leakage Activating Senescent cGAS", "muted_ochre", "cytoplasmic_ccf_cgas", ["mtdna", "momp", "cgas_sting", "senescence"], ["GO:0090398"]),
            ("sen_micronuclei_rupture", "Mitotic Stress Ruptured Micronucleus Triggering Senescent cGAS-STING", "slate_blue", "cytoplasmic_ccf_cgas", ["micronucleus", "cgas", "genomic_instability"], ["GO:0090398"]),
            ("sen_gata4_autophagy_escape", "GATA4 Stabilization Escaping p62 Autophagy to Drive NF-kB SASP", "sage_teal", "cytoplasmic_ccf_cgas", ["gata4", "nfkb", "sasp"], ["GO:0090398"]),
        ],
    ))

    # 27. sasp_paracrine_secretome (25)
    entries.extend(_make_entries(
        "sasp_paracrine_secretome", "signaling-arrows", "SASP Secretome, Bystander Spread & Immune Surveillance",
        [
            ("sasp_proinflam_cytokine", "SASP Secretory Wave: IL-6, IL-1alpha/beta, IL-8, CCL2, MMP-1/3, PAI-1", "terracotta", "sasp_cytokine_burst", ["sasp", "il6", "il1b", "mmp", "senescence"], ["GO:0090398"]),
            ("sasp_nfkb_cebpb_master", "NF-kB and C/EBP-Beta Transcriptional Amplification of SASP Secretome", "dusty_plum", "sasp_cytokine_burst", ["nfkb", "cebpb", "sasp"], ["GO:0090398"]),
            ("sasp_il1a_membrane_loop", "Cell-Surface IL-1alpha Autocrine Feed-Forward Loop Sustaining SASP", "muted_ochre", "sasp_cytokine_burst", ["il1a", "sasp_loop", "senescence"], ["GO:0090398"]),
            ("sasp_ev_exosome_secretome", "Senescent Extracellular Vesicle (eSASP) Cargo Spreading Tissue Aging", "slate_blue", "sasp_cytokine_burst", ["esasp", "exosome", "senescence"], ["GO:0070062"]),
            ("sasp_pai1_serpine1_fibro", "SASP PAI-1 (SERPINE1) Driving Vascular Thrombosis and Organ Fibrosis", "lab_graphite", "sasp_cytokine_burst", ["pai1", "serpine1", "sasp", "aging"], ["GO:0090398"]),
            ("sasp_paracrine_bystander", "Paracrine Bystander Senescence Spreading via TGF-Beta and ROS Waves", "terracotta", "paracrine_bystander_spread", ["bystander_senescence", "paracrine", "tgfb"], ["GO:0090398"]),
            ("sasp_notch1_juxtacrine", "NOTCH1-JAG1 Juxtacrine Lateral Induction of Secondary TGF-Beta SASP", "dusty_plum", "paracrine_bystander_spread", ["notch1", "juxtacrine", "secondary_senescence"], ["GO:0090398"]),
            ("sasp_gap_junction_ros", "Connexin-43 Gap Junction ROS Propagation Inducing Neighbor Senescence", "muted_ochre", "paracrine_bystander_spread", ["cx43", "ros", "bystander_senescence"], ["GO:0090398"]),
            ("sasp_tumor_microenv_feed", "Senescent Stromal Fibroblast SASP Fueling Neighboring Tumor Invasion", "slate_blue", "paracrine_bystander_spread", ["caf", "sasp", "tumor_microenvironment"], ["GO:0090398"]),
            ("sasp_systemic_distant_age", "Circulating SASP Factors Transmitting Systemic Multi-Organ Senescence", "lab_graphite", "paracrine_bystander_spread", ["systemic_sasp", "aging", "senescence"], ["GO:0007568"]),
            ("sasp_nk_nkg2d_clearance", "NK-Cell NKG2D Recognition of MICA/ULBP2 Clearing Senescent Cells", "sage_teal", "nk_immune_clearance", ["nk_cell", "nkg2d", "senescence_clearance"], ["GO:0002228"]),
            ("sasp_macrophage_ccl2_clear", "SASP CCL2 Recruiting Macrophages for Phagocytic Senescent Removal", "slate_blue", "nk_immune_clearance", ["macrophage", "ccl2", "immune_surveillance"], ["GO:0006909"]),
            ("sasp_cd4_th1_surveillance", "CD4+ Th1 T-Cell MHC-II Surveillance Clearing Premalignant Senescent Cells", "muted_ochre", "nk_immune_clearance", ["cd4_t_cell", "senescence_surveillance"], ["CL:0000624"]),
            ("sasp_perforin_granzyme_sen", "Cytotoxic Perforin/Granzyme Exocytosis Eliminating Senescent Targets", "terracotta", "nk_immune_clearance", ["perforin", "granzyme", "nk_lysis"], ["GO:0001909"]),
            ("sasp_inkt_lipid_clearance", "Invariant NKT Cell CD1d-Mediated Clearance of Aged Senescent Cells", "dusty_plum", "nk_immune_clearance", ["inkt", "senescence_clearance"], ["GO:0002228"]),
            ("sasp_hla_e_nkg2a_evasion", "Senescent HLA-E Upregulation Engaging Inhibitory NKG2A to Evade NK Lysis", "terracotta", "immune_evasion_hla_e", ["hla_e", "nkg2a", "immune_evasion"], ["GO:0090398"]),
            ("sasp_pdl1_pd1_sen_shield", "PD-L1+ Senescent Cells Evading T-Cell Surveillance During Aging", "dusty_plum", "immune_evasion_hla_e", ["pdl1", "pd1", "senescence_evasion"], ["GO:0090398"]),
            ("sasp_mmp_mica_shedding", "SASP MMP Proteolytic Shedding of NKG2D Ligands Blocking NK Recognition", "muted_ochre", "immune_evasion_hla_e", ["mica_shedding", "mmp", "nk_evasion"], ["GO:0090398"]),
            ("sasp_cd47_dont_eat_me", "Aged Senescent CD47-SIRPalpha Signal Blocking Macrophage Clearance", "lab_graphite", "immune_evasion_hla_e", ["cd47", "sirpa", "immune_evasion"], ["GO:0090398"]),
            ("sasp_immunosenescence_pile", "Aged Immunosenescence Failure to Clear Accumulating Senescent Burden", "slate_blue", "immune_evasion_hla_e", ["immunosenescence", "senescent_burden"], ["GO:0007568"]),
            ("sasp_acute_pdgfaa_wound", "Beneficial Transient Acute SASP PDGF-AA Accelerating Cutaneous Wound Closure", "sage_teal", "wound_healing_acute_sasp", ["wound_healing", "pdgf_aa", "acute_sasp"], ["GO:0042060"]),
            ("sasp_embryonic_patterning", "Programmed Developmental Senescence Sculpting Embryonic Structures", "slate_blue", "wound_healing_acute_sasp", ["developmental_senescence", "embryogenesis"], ["GO:0090398"]),
            ("sasp_liver_regeneration", "Transient Hepatocyte/HSC Senescence Limiting Acute Fibrotic Scarring", "muted_ochre", "wound_healing_acute_sasp", ["acute_senescence", "liver_repair"], ["GO:0097421"]),
            ("sasp_tissue_plasticity_il6", "Short-Term SASP IL-6 Promoting Local Stem Cell Tissue Reprogramming", "dusty_plum", "wound_healing_acute_sasp", ["tissue_plasticity", "il6", "repair"], ["GO:0090398"]),
            ("sasp_placental_syncytium", "Physiological Placental Syncytiotrophoblast Fusion Senescence", "terracotta", "wound_healing_acute_sasp", ["placenta", "syncytiotrophoblast", "senescence"], ["GO:0090398"]),
        ],
    ))

    # 28. senolytic_vs_senomorphic (25)
    entries.extend(_make_entries(
        "senolytic_vs_senomorphic", "clinical-medical", "Senolytics, Senomorphics & Senotherapeutics",
        [
            ("sly_dasatinib_quercetin", "Senolytic Dasatinib + Quercetin (D+Q) Disrupting SCAP Survival Networks", "terracotta", "senolytic_scap_apoptosis", ["senolytic", "dasatinib_quercetin", "scap", "apoptosis"], ["GO:0090398"]),
            ("sly_navitoclax_bclxl_momp", "BH3-Mimetic BCL-2/BCL-xL Inhibitor Triggering Senescent Mitochondrial MOMP", "dusty_plum", "senolytic_scap_apoptosis", ["navitoclax", "bcl_xl", "senolytic", "momp"], ["GO:0006915"]),
            ("sly_fisetin_flavonoid", "Natural Flavonoid Fisetin PI3K-Akt-BCLxL Senolytic Clearance", "muted_ochre", "senolytic_scap_apoptosis", ["fisetin", "senolytic", "geroprotector"], ["CHEBI:5063"]),
            ("sly_foxo4_dri_p53_release", "FOXO4-DRI Peptide Disrupting FOXO4-p53 Complex for Senescent Apoptosis", "slate_blue", "senolytic_scap_apoptosis", ["foxo4_dri", "p53", "senolytic"], ["GO:0006915"]),
            ("sly_gls1_glutaminase_acid", "GLS1 Glutaminase Inhibition Collapsing Senescent Lysosomal pH Survival", "sage_teal", "senolytic_scap_apoptosis", ["gls1", "glutaminolysis", "senolytic"], ["GO:0090398"]),
            ("sly_rapamycin_senomorphic", "Senomorphic Rapamycin Inhibiting mTORC1-IL1A-NFkB SASP Translation", "sage_teal", "senomorphic_sasp_block", ["senomorphic", "rapamycin", "sasp_suppression"], ["CHEBI:9168"]),
            ("sly_ruxolitinib_jak_stat", "JAK1/2 Inhibitor Senomorphic Blunting Pro-Inflammatory SASP Cascade", "slate_blue", "senomorphic_sasp_block", ["jak_inhibitor", "senomorphic", "sasp"], ["GO:0090398"]),
            ("sly_metformin_ikb_sasp", "Metformin Senomorphic Suppression of IKK/NF-kB SASP Secretome", "muted_ochre", "senomorphic_sasp_block", ["metformin", "senomorphic", "nfkb"], ["CHEBI:6801"]),
            ("sly_sting_inhibitor_sasp", "Small-Molecule cGAS/STING Antagonist Quieting Late SASP Inflammation", "dusty_plum", "senomorphic_sasp_block", ["sting_inhibitor", "senomorphic", "inflammaging"], ["GO:0090398"]),
            ("sly_nrti_line1_sasp_block", "Reverse Transcriptase Inhibitor Blocking LINE-1-Driven Age Inflammation", "terracotta", "senomorphic_sasp_block", ["line1", "nrti", "senomorphic"], ["GO:0090398"]),
            ("sly_upar_cart_senolytic", "uPAR-Targeted Senolytic CAR-T Cell Eliminating Aged Metabolic/Liver Cells", "terracotta", "upar_cart_senolytic", ["upar_cart", "car_t", "senolytic", "fibrosis"], ["GO:0090398"]),
            ("sly_nkg2d_cart_senolytic", "NKG2D-CAR T Cell Targeting Stress-Ligand-Bearing Senescent Tissues", "dusty_plum", "upar_cart_senolytic", ["nkg2d_cart", "senolytic", "immunotherapy"], ["GO:0090398"]),
            ("sly_gpnmb_seno_vaccine", "Anti-GPNMB Senolytic Peptide Vaccine Clearing Senescent Endothelium", "slate_blue", "upar_cart_senolytic", ["gpnmb", "senolytic_vaccine", "atherosclerosis"], ["GO:0090398"]),
            ("sly_dpp4_adcc_antibody", "Anti-DPP4 Antibody Mediating NK-Cell ADCC Against Senescent Cells", "sage_teal", "upar_cart_senolytic", ["dpp4", "adcc", "senolytic_antibody"], ["GO:0090398"]),
            ("sly_pd1_blockade_sen_clear", "Immune Checkpoint Blockade Reinvigorating CD8 Clearance of PD-L1+ Senescent", "muted_ochre", "upar_cart_senolytic", ["checkpoint_blockade", "pdl1", "senescence"], ["GO:0090398"]),
            ("sly_gal_navitoclax_prodrug", "Galactose-Conjugated Nav-Gal Prodrug Selectively Activated by SA-Beta-Gal", "sage_teal", "gal_prodrug_activation", ["gal_prodrug", "nav_gal", "sa_beta_gal", "senolytic"], ["GO:0090398"]),
            ("sly_ssk1_gemcitabine_gal", "SSK1 Beta-Galactosidase-Activated Prodrug Clearing Macrophage/Fibroblast", "slate_blue", "gal_prodrug_activation", ["ssk1", "prodrug", "senolytic"], ["GO:0090398"]),
            ("sly_bclxl_protac_pz15227", "VHL-Recruiting BCL-xL PROTAC Sparing Platelets While Killing Senescent Cells", "dusty_plum", "gal_prodrug_activation", ["protac", "bcl_xl", "platelet_sparing", "senolytic"], ["GO:0090398"]),
            ("sly_gal_nanoparticle_cage", "Galacto-Oligosaccharide Capped Mesoporous Nanoparticle Senolytic Delivery", "muted_ochre", "gal_prodrug_activation", ["nanoparticle", "sa_beta_gal", "senolytic"], ["GO:0090398"]),
            ("sly_cardiac_glycoside_sen", "Na+/K+-ATPase Inhibitor Exploiting Senescent Membrane Depolarization", "terracotta", "gal_prodrug_activation", ["cardiac_glycoside", "senolytic"], ["GO:0090398"]),
            ("sly_hit_and_run_rejuvenate", "Intermittent Hit-and-Run Senolytic Dosing Restoring Tissue Function", "sage_teal", "tissue_rejuvenation_clear", ["hit_and_run", "senolytic", "rejuvenation"], ["GO:0007568"]),
            ("sly_ink_attac_ablation", "Inducible p16-Driven Genetic Senescent Cell Clearance Extending Healthspan", "slate_blue", "tissue_rejuvenation_clear", ["p16_ablation", "healthspan", "aging"], ["GO:0007568"]),
            ("sly_liver_steatosis_clear", "Senolytic Clearance of Senescent Hepatocytes Reducing MASLD Steatosis", "muted_ochre", "tissue_rejuvenation_clear", ["masld", "senolytic", "steatosis"], ["MONDO:0013209"]),
            ("sly_adipose_ir_rescue", "Senolytic Elimination of Senescent Adipose Cells Restoring Insulin Sensitivity", "dusty_plum", "tissue_rejuvenation_clear", ["adipose_senescence", "insulin_sensitivity"], ["DOID:9352"]),
            ("sly_osteo_ipf_seno_trial", "Translational Senolytic Clearance in Idiopathic Pulmonary Fibrosis and Frailty", "terracotta", "tissue_rejuvenation_clear", ["frailty", "ipf", "clinical_senolytic"], ["GO:0007568"]),
        ],
    ))

    # 29. telomere_shelterin_attrition (25)
    entries.extend(_make_entries(
        "telomere_shelterin_attrition", "dna-rna-crispr", "Telomere Structure, Shelterin & Replicative Attrition",
        [
            ("tel_tloop_shelterin_6sub", "Telomeric T-Loop and D-Loop Capped by 6-Subunit Shelterin Complex", "slate_blue", "tloop_shelterin_capped", ["telomere", "t_loop", "shelterin", "trf2"], ["GO:0000781"]),
            ("tel_trf2_atm_suppression", "TRF2 Mediating T-Loop Folding to Suppress ATM Kinase Activation", "sage_teal", "tloop_shelterin_capped", ["trf2", "t_loop", "atm_block"], ["GO:0000781"]),
            ("tel_pot1_tpp1_ssdna_cap", "POT1-TPP1 Heterodimer Shielding 3' Single-Strand G-Overhang from ATR", "dusty_plum", "tloop_shelterin_capped", ["pot1", "tpp1", "shelterin", "atr_block"], ["GO:0000781"]),
            ("tel_trf1_replication_fork", "TRF1 Facilitating Smooth Replication Fork Progression Through TTAGGG", "muted_ochre", "tloop_shelterin_capped", ["trf1", "telomere_replication", "shelterin"], ["GO:0000781"]),
            ("tel_g_quadruplex_overhang", "Telomeric 3' G-Quadruplex Secondary Fold Stabilizing Chromosome End", "terracotta", "tloop_shelterin_capped", ["g_quadruplex", "telomere", "ssdna"], ["GO:0000781"]),
            ("tel_end_replication_short", "End-Replication Problem Progressive Telomere Shortening Across Divisions", "terracotta", "progressive_attrition", ["telomere_attrition", "end_replication", "aging"], ["GO:0007568"]),
            ("tel_hayflick_critical_len", "Critically Short Telomere Triggering Hayflick Replicative Senescence", "dusty_plum", "progressive_attrition", ["hayflick_limit", "critical_telomere", "senescence"], ["GO:0090399"]),
            ("tel_oxidative_ggg_break", "Oxidative 8-oxoG Lesions in GGG Repeats Accelerating Telomere Loss", "muted_ochre", "progressive_attrition", ["oxidative_stress", "8_oxog", "telomere_shortening"], ["GO:0000781"]),
            ("tel_leukocyte_ltl_biomark", "Leukocyte Telomere Length (LTL) Population Biological Aging Biomarker", "slate_blue", "progressive_attrition", ["ltl", "aging_biomarker", "telomere"], ["GO:0007568"]),
            ("tel_short_telomere_synd", "Telomeropathy (Dyskeratosis Congenita / Pulmonary Fibrosis) Premature Loss", "lab_graphite", "progressive_attrition", ["telomeropathy", "dkc", "ipf"], ["MONDO:0015780"]),
            ("tel_telomerase_tert_terc", "Telomerase Holoenzyme (TERT + TERC RNA Template) Extending TTAGGG", "sage_teal", "telomerase_tert_extend", ["telomerase", "tert", "terc", "telomere_extension"], ["GO:0000723"]),
            ("tel_tpp1_tel_patch_recruit", "Shelterin TPP1 TEL-Patch Recruiting Telomerase to 3' Chromosome End", "slate_blue", "telomerase_tert_extend", ["tpp1", "tel_patch", "telomerase"], ["GO:0000723"]),
            ("tel_cst_c_strand_fillin", "CST Complex (CTC1-STN1-TEN1) Pol-Alpha Primase C-Strand Fill-In", "muted_ochre", "telomerase_tert_extend", ["cst_complex", "c_strand", "telomere"], ["GO:0000723"]),
            ("tel_tert_gene_therapy", "AAV-TERT Telomerase Gene Therapy Rescuing Critically Short Telomeres", "dusty_plum", "telomerase_tert_extend", ["aav_tert", "telomere_rejuvenation", "gene_therapy"], ["GO:0000723"]),
            ("tel_germline_stem_maint", "Germline and Pluripotent Stem Cell Constitutive Telomerase Maintenance", "terracotta", "telomerase_tert_extend", ["stem_cell", "telomerase", "immortality"], ["GO:0000723"]),
            ("tel_uncapped_ddr_fusion", "Uncapped Deprotected Telomere Triggering NHEJ End-to-End Dicentric Fusion", "terracotta", "uncapped_ddr_crisis", ["telomere_crisis", "nhej", "dicentric_chromosome"], ["GO:0000781"]),
            ("tel_breakage_fusion_bridge", "Breakage-Fusion-Bridge (BFB) Cycles Driving Chromothripsis in Crisis", "dusty_plum", "uncapped_ddr_crisis", ["bfb_cycle", "chromothripsis", "crisis"], ["GO:0000781"]),
            ("tel_autophagic_crisis_death", "Telomere Crisis Massive Autophagic Cell Death Tumor Barrier", "lab_graphite", "uncapped_ddr_crisis", ["telomere_crisis", "autophagy", "tumor_suppression"], ["GO:0000781"]),
            ("tel_t_loop_excision_circle", "Aberrant Homologous Recombination T-Loop Deletion Forming T-Circles", "muted_ochre", "uncapped_ddr_crisis", ["t_circle", "telomere_deletion", "rtel1"], ["GO:0000781"]),
            ("tel_terra_rloop_damage", "Telomeric Repeat-Containing RNA (TERRA) R-Loop Replication Stress", "slate_blue", "uncapped_ddr_crisis", ["terra", "r_loop", "telomere"], ["GO:0000781"]),
            ("tel_alt_apb_recombination", "Alternative Lengthening of Telomeres (ALT) Break-Induced Replication in APB", "dusty_plum", "alt_recombination_telomere", ["alt", "apb", "bir", "telomere"], ["GO:0000723"]),
            ("tel_atrx_daxx_loss_alt", "ATRX/DAXX Histone H3.3 Chaperone Loss Permitting ALT Telomere Recombination", "terracotta", "alt_recombination_telomere", ["atrx", "daxx", "alt"], ["GO:0000723"]),
            ("tel_c_circle_biomarker", "Extrachromosomal Partially Single-Stranded Telomeric C-Circle Assay", "slate_blue", "alt_recombination_telomere", ["c_circle", "alt_biomarker"], ["GO:0000723"]),
            ("tel_pml_body_clustering", "PML Nuclear Body Clustering of Recombining ALT Telomeres", "sage_teal", "alt_recombination_telomere", ["pml_body", "apb", "alt"], ["GO:0000723"]),
            ("tel_blm_rad52_alt_elong", "BLM Helicase and POLD3/RAD52 Driving Telomerase-Independent Elongation", "muted_ochre", "alt_recombination_telomere", ["blm", "pold3", "alt"], ["GO:0000723"]),
        ],
    ))

    # 30. epigenetic_aging_clock (25)
    entries.extend(_make_entries(
        "epigenetic_aging_clock", "dna-rna-crispr", "Epigenetic Methylation Clocks & Chromatin Aging",
        [
            ("epi_cpg_methylation_drift", "Epigenetic Drift: Global CpG Hypomethylation + Focal Promoter Hypermethylation", "slate_blue", "cpg_methylation_drift", ["epigenetic_drift", "cpg_methylation", "aging"], ["GO:0006306"]),
            ("epi_prc2_bivalent_hyper", "Age-Associated Hypermethylation of Polycomb PRC2 Target CpG Islands", "dusty_plum", "cpg_methylation_drift", ["prc2", "cpg_island", "aging_clock"], ["GO:0006306"]),
            ("epi_dnmt3a_tet2_balance", "DNMT3A/3B Methylation Writers vs TET2 5hmC Demethylation Balance", "sage_teal", "cpg_methylation_drift", ["dnmt3a", "tet2", "5hmc"], ["GO:0006306"]),
            ("epi_stochastic_noise_age", "Stochastic Maintenance Methylation Errors Driving Epigenetic Clock Ticks", "muted_ochre", "cpg_methylation_drift", ["stochastic_drift", "dnmt1", "epigenetic_clock"], ["GO:0006306"]),
            ("epi_sc_methylation_mosaic", "Single-Cell DNA Methylation Entropy and Tissue Epigenetic Mosaicism", "terracotta", "cpg_methylation_drift", ["single_cell_methylation", "entropy", "aging"], ["GO:0006306"]),
            ("epi_horvath_pan_tissue", "First-Generation Multi-Tissue Epigenetic Age Clock (Biological vs Chronological)", "slate_blue", "bio_vs_chrono_clock", ["epigenetic_clock", "biological_age", "methylation"], ["GO:0007568"]),
            ("epi_grimage_phenoage_mort", "Second-Generation Mortality & Healthspan Clock (Age Acceleration Gap)", "terracotta", "bio_vs_chrono_clock", ["grimage", "phenoage", "age_acceleration"], ["GO:0007568"]),
            ("epi_dunedin_pace_rate", "Third-Generation Pace-of-Aging Methylation Velocity Gauge", "sage_teal", "bio_vs_chrono_clock", ["pace_of_aging", "epigenetic_clock", "biomarker"], ["GO:0007568"]),
            ("epi_organ_proteomic_clock", "Organ-Specific Plasma Proteomic Aging Clocks (Liver, Brain, Immune)", "dusty_plum", "bio_vs_chrono_clock", ["organ_clock", "proteomic_aging", "biomarker"], ["GO:0007568"]),
            ("epi_age_deceleration_inter", "Geroprotective Lifestyle and Metabolic Intervention Reversing Clock Gap", "muted_ochre", "bio_vs_chrono_clock", ["age_deceleration", "epigenetic_clock", "longevity"], ["GO:0007568"]),
            ("epi_h3k9me3_hetero_loss", "Aging Loss of Constitutive H3K9me3 Heterochromatin and Nucleosome Depletion", "terracotta", "heterochromatin_loss", ["h3k9me3", "heterochromatin_loss", "aging"], ["GO:0006325"]),
            ("epi_retrotransposon_derep", "Aged Chromatin Decondensation Reactivating Endogenous Retroviruses (ERV/L1)", "dusty_plum", "heterochromatin_loss", ["erv", "line1", "chromatin_aging"], ["GO:0006325"]),
            ("epi_hp1_suv39h1_decline", "Declining HP1-Alpha and SUV39H1 Eroding Pericentromeric Compaction", "lab_graphite", "heterochromatin_loss", ["hp1", "suv39h1", "heterochromatin"], ["GO:0006325"]),
            ("epi_h3k27me3_polycomb_ero", "Polycomb H3K27me3 Facultative Heterochromatin Redistribution in Aging", "slate_blue", "heterochromatin_loss", ["h3k27me3", "polycomb", "aging"], ["GO:0006325"]),
            ("epi_rdna_chromatin_instab", "Ribosomal DNA (rDNA) Repeat Instability and Nucleolar Epigenetic Clock", "muted_ochre", "heterochromatin_loss", ["rdna", "epigenetic_clock", "aging"], ["GO:0006325"]),
            ("epi_oskm_cyclic_partial", "Cyclic Transient OSKM Partial Reprogramming Resetting Epigenetic Age", "sage_teal", "oskm_partial_reprogram", ["oskm", "partial_reprogramming", "rejuvenation"], ["GO:0007568"]),
            ("epi_osk_tet_optic_nerve", "OSK (Myc-Free) TET1/2-Dependent Epigenetic Information Restoration", "slate_blue", "oskm_partial_reprogram", ["osk", "tet1", "epigenetic_reset"], ["GO:0007568"]),
            ("epi_chemical_reprogram", "Small-Molecule Chemical Cocktail Partial Epigenetic Rejuvenation", "muted_ochre", "oskm_partial_reprogram", ["chemical_reprogramming", "epigenetic_age"], ["GO:0007568"]),
            ("epi_identity_preservation", "Safe Partial Reprogramming Window Preserving Somatic Cell Identity", "dusty_plum", "oskm_partial_reprogram", ["cell_identity", "partial_reprogramming"], ["GO:0007568"]),
            ("epi_info_theory_dsb_noise", "Relocalization of Chromatin Modifiers (RCM) After DNA Double-Strand Breaks", "terracotta", "oskm_partial_reprogram", ["rcm", "epigenetic_noise", "sirt1"], ["GO:0006325"]),
            ("epi_h4k16ac_h3k56ac_shift", "Aging Histone Acetylation Shift (H4K16ac, H3K9ac, H3K56ac) and Sirtuins", "muted_ochre", "histone_acetylation_shift", ["h4k16ac", "histone_acetylation", "aging"], ["GO:0016573"]),
            ("epi_h3k4me3_longevity_mod", "H3K4me3 COMPASS Methyltransferase Modulation of Transcriptional Fidelity", "sage_teal", "histone_acetylation_shift", ["h3k4me3", "histone_methylation", "longevity"], ["GO:0016571"]),
            ("epi_h3k36me3_cryptic_tx", "Loss of Gene-Body H3K36me3 Permitting Cryptic Intragenic Transcription", "terracotta", "histone_acetylation_shift", ["h3k36me3", "cryptic_transcription", "aging"], ["GO:0016571"]),
            ("epi_acetyl_coa_acss2_hist", "Metabolic Acetyl-CoA and Alpha-Ketoglutarate Coupling to Chromatin Marks", "slate_blue", "histone_acetylation_shift", ["alpha_kg", "acetyl_coa", "metaboloepigenetics"], ["GO:0016573"]),
            ("epi_histone_h33_turnover", "Replication-Independent Histone Variant H3.3 Replacement in Aged Post-Mitotic", "dusty_plum", "histone_acetylation_shift", ["histone_h3_3", "chromatin_aging"], ["GO:0006325"]),
        ],
    ))

    # 31. parabiosis_plasma_exchange (25)
    entries.extend(_make_entries(
        "parabiosis_plasma_exchange", "clinical-medical", "Parabiosis, Plasma Exchange & Systemic Aging Factors",
        [
            ("par_heterochronic_anastom", "Heterochronic Parabiosis: Young-Old Shared Circulatory Anastomosis", "slate_blue", "heterochronic_anastomosis", ["parabiosis", "heterochronic", "systemic_aging"], ["GO:0007568"]),
            ("par_young_factors_rejuv", "Youthful Blood Factors (TIMP2, GDF11, Oxytocin, PF4) Rejuvenating Old", "sage_teal", "heterochronic_anastomosis", ["timp2", "pf4", "oxytocin", "rejuvenation"], ["GO:0007568"]),
            ("par_proaging_ccl11_b2m", "Aged Systemic Pro-Aging Factors (CCL11/Eotaxin, Beta-2M) Impairing Young", "terracotta", "heterochronic_anastomosis", ["ccl11", "beta2m", "pro_aging_factors"], ["GO:0007568"]),
            ("par_detachment_sustained", "Long-Term Heterochronic Parabiosis Sustained Epigenetic Age Reduction", "dusty_plum", "heterochronic_anastomosis", ["parabiosis", "epigenetic_rejuvenation"], ["GO:0007568"]),
            ("par_multi_organ_remodel", "Heterochronic Rejuvenation Across Aged Muscle, Liver, Heart, and Brain", "muted_ochre", "heterochronic_anastomosis", ["multi_organ_rejuvenation", "parabiosis"], ["GO:0007568"]),
            ("par_isochronic_young_ctrl", "Isochronic Young-Young Parabiosis Baseline Surgical Control", "sage_teal", "isochronic_control", ["isochronic", "parabiosis_control"], ["GO:0007568"]),
            ("par_isochronic_old_ctrl", "Isochronic Aged-Aged Parabiosis Systemic Aging Control", "lab_graphite", "isochronic_control", ["isochronic_aged", "parabiosis_control"], ["GO:0007568"]),
            ("par_heterochronic_single", "Single Heterochronic Blood Exchange Without Permanent Anastomosis", "slate_blue", "isochronic_control", ["blood_exchange", "heterochronic"], ["GO:0007568"]),
            ("par_csf_young_infusion", "Young Cerebrospinal Fluid (CSF) FGF17 Infusion Restoring Aged Memory", "dusty_plum", "isochronic_control", ["young_csf", "fgf17", "oligodendrocyte"], ["GO:0007568"]),
            ("par_microbiome_fecal_trans", "Heterochronic Young-to-Old Fecal Microbiota Transplant Rejuvenation", "muted_ochre", "isochronic_control", ["fmt", "heterochronic_microbiome", "aging"], ["GO:0007568"]),
            ("par_nbe_plasma_dilution", "Neutral Blood Exchange (NBE) Diluting Aged Pro-Inflammatory Plasma", "sage_teal", "plasma_exchange_dilution", ["plasma_exchange", "nbe", "dilution", "rejuvenation"], ["GO:0007568"]),
            ("par_albumin_saline_reset", "Therapeutic Plasmapheresis with Albumin-Saline Resetting Proteome", "slate_blue", "plasma_exchange_dilution", ["plasmapheresis", "albumin", "aging_proteome"], ["GO:0007568"]),
            ("par_tgfb_dilution_myogen", "Plasma Exchange Lowering Excess Aged TGF-Beta to Unlock Regeneration", "muted_ochre", "plasma_exchange_dilution", ["tgfb_dilution", "muscle_regeneration", "nbe"], ["GO:0007568"]),
            ("par_cytokine_apheresis", "Targeted Senescent Cytokine and Autoantibody Extracorporeal Filtration", "dusty_plum", "plasma_exchange_dilution", ["apheresis", "inflammaging", "plasma"], ["GO:0007568"]),
            ("par_liver_fibrosis_nbe", "Neutral Plasma Dilution Attenuating Aged Hepatic Steatosis and Fibrosis", "terracotta", "plasma_exchange_dilution", ["nbe", "aged_liver", "fibrosis"], ["GO:0007568"]),
            ("par_young_ev_enampt_cargo", "Young Plasma Extracellular Vesicles Delivering eNAMPT to Boost Aged NAD+", "sage_teal", "young_ev_rejuvenation", ["young_ev", "enampt", "exosome", "nad"], ["GO:0070062"]),
            ("par_young_ev_mito_rescue", "Young Circulating EVs Delivering miRNAs Enhancing Aged PGC-1alpha/OXPHOS", "slate_blue", "young_ev_rejuvenation", ["young_ev", "mitochondria", "rejuvenation"], ["GO:0070062"]),
            ("par_msc_exosome_repair", "Mesenchymal Stem Cell Exosomes Attenuating Tissue Senescence and SASP", "dusty_plum", "young_ev_rejuvenation", ["msc_exosome", "ev_therapy", "aging"], ["GO:0070062"]),
            ("par_aged_ev_prosenescent", "Aged Plasma Pro-Senescent EVs Transmitting Ceramides and Inflammaging", "terracotta", "young_ev_rejuvenation", ["aged_ev", "pro_senescent", "exosome"], ["GO:0070062"]),
            ("par_platelet_klotho_ev", "Exercise-Stimulated Klotho-Induced Platelet Factors Enhancing Cognition", "muted_ochre", "young_ev_rejuvenation", ["klotho", "pf4", "cognition", "aging"], ["GO:0007568"]),
            ("par_bbb_vcam1_microglia", "Aged Brain Endothelial VCAM1 Shedding Activating Microglial Neuroinflammation", "terracotta", "blood_brain_barrier_aging", ["vcam1", "bbb_aging", "microglia"], ["UBERON:0000120"]),
            ("par_bbb_transcytosis_shift", "Aging Shift from Ligand-Specific Receptor Transcytosis to Non-Specific Leak", "dusty_plum", "blood_brain_barrier_aging", ["bbb_leak", "caveolin", "aging_brain"], ["UBERON:0000120"]),
            ("par_pericyte_loss_bbb", "Aged Neurovascular Pericyte Degeneration Compromising BBB Integrity", "lab_graphite", "blood_brain_barrier_aging", ["pericyte", "bbb", "neurovascular_aging"], ["UBERON:0000120"]),
            ("par_glymphatic_aqp4_age", "Aged Perivascular AQP4 Depolarization Slowing Glymphatic Waste Clearance", "slate_blue", "blood_brain_barrier_aging", ["glymphatic", "aqp4", "brain_aging"], ["UBERON:0000120"]),
            ("par_choroid_plexus_ifn1", "Aged Choroid Plexus Type-I Interferon Signature Impairing Brain Plasticity", "muted_ochre", "blood_brain_barrier_aging", ["choroid_plexus", "ifn1", "brain_aging"], ["UBERON:0001886"]),
        ],
    ))

    # 32. stem_cell_niche_exhaustion (25)
    entries.extend(_make_entries(
        "stem_cell_niche_exhaustion", "cells-immune", "Adult Stem Cell Niche Exhaustion & Aging",
        [
            ("stc_asymmetric_self_renew", "Youthful Stem Cell Niche: Asymmetric Self-Renewal + Committed Progenitor", "sage_teal", "asymmetric_youthful_niche", ["asymmetric_division", "stem_cell_niche", "self_renewal"], ["GO:0008356"]),
            ("stc_cdc42_polarity_young", "Youthful Polarized Cdc42-H4K16ac Segregation in Quiescent HSCs", "slate_blue", "asymmetric_youthful_niche", ["cdc42", "hsc_polarity", "asymmetric"], ["CL:0000037"]),
            ("stc_autophagy_quiescence", "High Basal Autophagy Protecting Quiescent Stem Cell Mitochondrial Fitness", "muted_ochre", "asymmetric_youthful_niche", ["stem_autophagy", "quiescence", "hsc"], ["GO:0006914"]),
            ("stc_hypoxic_niche_glycol", "Low-O2 Endosteal/Perivascular Stem Niche Favoring Glycolytic Quiescence", "dusty_plum", "asymmetric_youthful_niche", ["hypoxic_niche", "glycolysis", "stem_cell"], ["CL:0000037"]),
            ("stc_wnt_notch_niche_cue", "Balanced Stromal Wnt and Notch Signals Sustaining Adult Stem Pool", "terracotta", "asymmetric_youthful_niche", ["niche_signaling", "notch", "wnt"], ["GO:0016055"]),
            ("stc_chip_dnmt3a_tet2", "Clonal Hematopoiesis (CHIP: DNMT3A/TET2/ASXL1) Myeloid-Biased HSC Clone", "terracotta", "aged_myeloid_bias_chip", ["chip", "dnmt3a", "tet2", "myeloid_bias"], ["CL:0000037"]),
            ("stc_aged_hsc_lymphoid_drop", "Aged Hematopoietic Stem Cell Myeloid Skewing and Lymphoid Exhaustion", "dusty_plum", "aged_myeloid_bias_chip", ["hsc_aging", "myeloid_skew", "immunosenescence"], ["CL:0000037"]),
            ("stc_chip_cvd_il1b_link", "CHIP TET2-Mutant Macrophage NLRP3-IL1beta Driving Cardiometabolic Risk", "muted_ochre", "aged_myeloid_bias_chip", ["chip", "tet2", "atherosclerosis", "il1b"], ["DOID:1936"]),
            ("stc_antibody_deplete_myel", "Targeted Depletion of Myeloid-Biased Aged HSCs Rebalancing Immunity", "sage_teal", "aged_myeloid_bias_chip", ["hsc_rejuvenation", "myeloid_depletion"], ["CL:0000037"]),
            ("stc_replicative_hsc_stress", "Chronic Inflammatory Cytokine (IL-1/IFN) Driving Aged HSC Exhaustion", "lab_graphite", "aged_myeloid_bias_chip", ["inflammaging", "hsc_exhaustion"], ["CL:0000037"]),
            ("stc_satellite_pax7_exhaust", "Aged Skeletal Muscle Pax7+ Satellite Cell Quiescence Exit and Depletion", "terracotta", "muscle_satellite_exhaust", ["satellite_cell", "pax7", "muscle_aging"], ["CL:0000594"]),
            ("stc_geroconversion_p16_sat", "Geriatric Muscle Satellite Cell p16INK4a Switch from Quiescence to Senescence", "dusty_plum", "muscle_satellite_exhaust", ["geroconversion", "satellite_cell", "p16"], ["CL:0000594"]),
            ("stc_fgf2_p38_mapk_sat", "Aged Niche Excess FGF2 and p38-MAPK Disrupting Satellite Asymmetric Division", "muted_ochre", "muscle_satellite_exhaust", ["fgf2", "p38_mapk", "satellite_cell"], ["CL:0000594"]),
            ("stc_notch_delta_sat_loss", "Loss of Aged Myofiber Delta-Notch Signaling Blunting Muscle Repair", "slate_blue", "muscle_satellite_exhaust", ["notch", "muscle_regeneration", "aging"], ["CL:0000594"]),
            ("stc_pge2_15pgdh_sat_revive", "15-PGDH Inhibition Restoring PGE2 to Rejuvenate Aged Muscle Regeneration", "sage_teal", "muscle_satellite_exhaust", ["15_pgdh", "pge2", "muscle_rejuvenation"], ["CL:0000594"]),
            ("stc_intestinal_lgr5_crypt", "Intestinal Crypt Lgr5+ Stem Cell and Paneth Niche Age-Related Wnt Decline", "sage_teal", "intestinal_crypt_aging", ["lgr5", "paneth_cell", "intestinal_crypt", "aging"], ["CL:0002250"]),
            ("stc_notum_paneth_wnt_inh", "Aged Paneth Cell Secreted Notum Deacylating Wnt and Blunting Crypt Repair", "terracotta", "intestinal_crypt_aging", ["notum", "paneth_cell", "wnt_inhibition"], ["CL:0000510"]),
            ("stc_fasting_ppard_isc", "Fasting-Activated PPAR-Delta FAO Enhancing Aged Intestinal Stem Regeneration", "muted_ochre", "intestinal_crypt_aging", ["ppar_delta", "isc", "fasting_regeneration"], ["CL:0002250"]),
            ("stc_goblet_skew_aged_gut", "Aged Intestinal Crypt Lineage Skewing and Reduced Epithelial Turnover", "dusty_plum", "intestinal_crypt_aging", ["intestinal_aging", "crypt", "stem_cell"], ["UBERON:0001983"]),
            ("stc_hair_follicle_col17a1", "Hair Follicle Stem Cell COL17A1 Proteolysis Driving Miniaturization", "lab_graphite", "intestinal_crypt_aging", ["hfsc", "col17a1", "stem_exhaustion"], ["CL:0002559"]),
            ("stc_niche_ecm_stiff_age", "Aged Cross-Linked Collagen Matrix Stiffness Impairing Stem Cell Plasticity", "terracotta", "senescent_niche_stiff", ["ecm_stiffness", "stem_niche", "aging"], ["GO:0030198"]),
            ("stc_age_glycation_cross", "Advanced Glycation End-Products (AGEs) Stiffening Tissue Stem Niches", "muted_ochre", "senescent_niche_stiff", ["ages", "glycation", "collagen_stiffness"], ["GO:0030198"]),
            ("stc_nsc_svz_quiescence", "Aged Subventricular Neural Stem Cell Deep Quiescence and Neurogenesis Drop", "slate_blue", "senescent_niche_stiff", ["nsc", "neurogenesis", "brain_aging"], ["CL:0000047"]),
            ("stc_marrow_adipose_crowd", "Aged Bone Marrow Adipogenesis Crowding Osteoblast and HSC Niches", "dusty_plum", "senescent_niche_stiff", ["marrow_adipogenesis", "osteoporosis", "hsc"], ["UBERON:0002371"]),
            ("stc_piezo1_mechano_aging", "Piezo1 Mechanosensing of Aged Brain Stiffness Inducing OPC Senescence", "lab_graphite", "senescent_niche_stiff", ["piezo1", "opc", "stiffness_aging"], ["GO:0050982"]),
        ],
    ))

    # 33. inflammaging_hallmarks_wheel (25)
    entries.extend(_make_entries(
        "inflammaging_hallmarks_wheel", "signaling-arrows", "12 Hallmarks of Aging & Inflammaging",
        [
            ("hal_twelve_hallmarks_2023", "Integrated 12 Hallmarks of Aging Wheel (Primary, Antagonistic, Integrative)", "slate_blue", "twelve_hallmarks_ring", ["hallmarks_of_aging", "geroscience", "longevity"], ["GO:0007568"]),
            ("hal_primary_damage_hub", "Primary Hallmarks: Genomic, Telomere, Epigenetic, Proteostasis, Autophagy", "sage_teal", "twelve_hallmarks_ring", ["primary_hallmarks", "aging_damage"], ["GO:0007568"]),
            ("hal_antagonistic_triad", "Antagonistic Hallmarks: Nutrient Sensing, Mitochondria, and Senescence", "muted_ochre", "twelve_hallmarks_ring", ["antagonistic_hallmarks", "senescence", "mtor"], ["GO:0007568"]),
            ("hal_integrative_quartet", "Integrative Hallmarks: Stem Cells, Intercellular Comm, Inflammation, Dysbiosis", "terracotta", "twelve_hallmarks_ring", ["integrative_hallmarks", "inflammaging", "dysbiosis"], ["GO:0007568"]),
            ("hal_meta_hallmarks_cancer", "Shared Hallmarks Network Linking Biological Aging and Chronic Disease", "dusty_plum", "twelve_hallmarks_ring", ["geroscience", "multimorbidity", "aging"], ["GO:0007568"]),
            ("hal_primary_to_integrative", "Hierarchical Cascade from Primary Molecular Damage to Integrative Decline", "slate_blue", "primary_antag_integrative", ["hallmarks_cascade", "geroscience"], ["GO:0007568"]),
            ("hal_geroscience_hypothesis", "Geroscience Hypothesis: Targeting Root Aging Biology Delays Multimorbidity", "sage_teal", "primary_antag_integrative", ["geroscience_hypothesis", "healthspan"], ["GO:0007568"]),
            ("hal_nonlinear_aging_waves", "Multi-Omics Nonlinear Biological Aging Crests (Mid-40s and Early-60s)", "dusty_plum", "primary_antag_integrative", ["aging_waves", "multiomics", "proteomics"], ["GO:0007568"]),
            ("hal_crosstalk_mito_sen", "Mitochondrial Dysfunction <-> Cellular Senescence Feed-Forward Axis", "terracotta", "primary_antag_integrative", ["mitochondria", "senescence", "crosstalk"], ["GO:0007568"]),
            ("hal_resilience_loss_frag", "Loss of Physiological Resilience (DOSI) Preceding Clinical Frailty", "lab_graphite", "primary_antag_integrative", ["resilience", "frailty", "aging"], ["GO:0007568"]),
            ("hal_inflammaging_il6_crp", "Sterile Chronic Inflammaging Trajectory: Rising Basal IL-6, TNF-a, and CRP", "terracotta", "inflammaging_trajectory", ["inflammaging", "il6", "crp", "sterile_inflammation"], ["GO:0006954"]),
            ("hal_garb_aging_damps", "Garb-Aging: Accumulating DAMPs, Cell-Free DNA, and Debris Fueling Inflammaging", "dusty_plum", "inflammaging_trajectory", ["garb_aging", "damps", "inflammaging"], ["GO:0006954"]),
            ("hal_thymic_involution_t", "Age-Related Thymic Involution Shrinking Naive T-Cell Repertoire", "slate_blue", "inflammaging_trajectory", ["thymic_involution", "immunosenescence"], ["UBERON:0002370"]),
            ("hal_metaflammation_overlap", "Convergence of Obesity Metaflammation and Chronological Inflammaging", "muted_ochre", "inflammaging_trajectory", ["metaflammation", "inflammaging", "obesity"], ["GO:0006954"]),
            ("hal_il11_proaging_cytokine", "Age-Elevated IL-11 Driving ERK-mTOR Metabolic Decline and Fibrosis", "lab_graphite", "inflammaging_trajectory", ["il11", "inflammaging", "longevity"], ["GO:0007568"]),
            ("hal_healthspan_squaring", "Compression of Morbidity: Squaring the Healthspan Survival Curve", "sage_teal", "healthspan_vs_lifespan", ["healthspan", "compression_of_morbidity", "longevity"], ["GO:0007568"]),
            ("hal_lifespan_vs_healthspan", "Divergence Between Lifespan Extension and Disease-Free Healthspan", "slate_blue", "healthspan_vs_lifespan", ["lifespan", "healthspan", "survival_curve"], ["GO:0007568"]),
            ("hal_centenarian_resilience", "Supercentenarian Compressed Morbidity and Exceptional Protective Genetics", "muted_ochre", "healthspan_vs_lifespan", ["centenarian", "longevity_genetics", "foxo3"], ["GO:0007568"]),
            ("hal_itp_lifespan_winners", "NIA Interventions Testing Program (ITP) Validated Lifespan Extension Curves", "dusty_plum", "healthspan_vs_lifespan", ["itp", "rapamycin", "acarbose", "lifespan"], ["GO:0007568"]),
            ("hal_accelerated_metab_age", "Metabolic Syndrome and MASLD Shifting Survival Curve Leftward", "terracotta", "healthspan_vs_lifespan", ["accelerated_aging", "metabolic_syndrome"], ["MONDO:0011122"]),
            ("hal_geroprotector_shield", "Multimodal Geroprotector Shield Intercepting Cellular Aging Stressors", "sage_teal", "geroprotector_intervention", ["geroprotector", "longevity_therapy"], ["GO:0007568"]),
            ("hal_tame_metformin_trial", "Translational Geroscience Trial Concept Targeting Multi-Disease Aging", "slate_blue", "geroprotector_intervention", ["metformin", "geroscience_trial"], ["CHEBI:6801"]),
            ("hal_taurine_deficiency_age", "Age-Related Systemic Taurine Decline and Longevity Supplementation", "muted_ochre", "geroprotector_intervention", ["taurine", "geroprotector", "aging"], ["CHEBI:15891"]),
            ("hal_spermidine_autophagy", "Dietary Polyamine Spermidine Inducing eIF5A Hypusination and Autophagy", "dusty_plum", "geroprotector_intervention", ["spermidine", "autophagy", "geroprotector"], ["CHEBI:16610"]),
            ("hal_akg_calcium_healthspan", "Alpha-Ketoglutarate (AKG) Supporting TET Demethylases and Healthspan", "terracotta", "geroprotector_intervention", ["alpha_ketoglutarate", "healthspan", "geroprotector"], ["CHEBI:30915"]),
        ],
    ))

    # 34. mtorc1_ampk_lysosome_switch (25)
    entries.extend(_make_entries(
        "mtorc1_ampk_lysosome_switch", "receptors-membranes", "mTORC1 & AMPK Lysosomal Nutrient Sensing",
        [
            ("mtr_lysosome_mtorc1_on", "Nutrient-Replete Lysosomal mTORC1-Raptor Activation by Rag and Rheb-GTP", "terracotta", "fed_mtorc1_lysosome_on", ["mtorc1", "raptor", "rheb", "lysosome"], ["GO:0031929"]),
            ("mtr_s6k1_4ebp1_anabolism", "Active mTORC1 Driving S6K1/4E-BP1 Translation While Blocking ULK1", "muted_ochre", "fed_mtorc1_lysosome_on", ["s6k1", "4ebp1", "ulk1", "mtorc1"], ["GO:0031929"]),
            ("mtr_tfeb_lysosome_retain", "mTORC1 Phosphorylation Retaining TFEB in Cytoplasm (Autophagy Off)", "dusty_plum", "fed_mtorc1_lysosome_on", ["tfeb", "mtorc1", "lysosome_biogenesis"], ["GO:0031929"]),
            ("mtr_srebp_lipin1_anabolic", "mTORC1-Lipin1-SREBP Axis Promoting Anabolic Lipid and Nucleotide Synthesis", "slate_blue", "fed_mtorc1_lysosome_on", ["lipin1", "srebp", "mtorc1"], ["GO:0031929"]),
            ("mtr_hyperactive_aging_mtor", "Chronically Elevated Aged mTORC1 Driving Hypertrophy and Proteostasis Loss", "lab_graphite", "fed_mtorc1_lysosome_on", ["mtor_aging", "hyperfunction", "senescence"], ["GO:0007568"]),
            ("mtr_ragulator_sestrin2_leu", "Sestrin2 Leucine Sensor Releasing GATOR2 -> GATOR1 -> RagA/B-GTP Dock", "sage_teal", "ragulator_amino_acid_sense", ["sestrin2", "leucine", "ragulator", "gator"], ["GO:0031929"]),
            ("mtr_castor1_slc38a9_arg", "CASTOR1 and Lysosomal SLC38A9 Arginine Sensing for mTORC1 Recruitment", "slate_blue", "ragulator_amino_acid_sense", ["castor1", "slc38a9", "arginine", "mtorc1"], ["GO:0031929"]),
            ("mtr_samtor_methionine_sam", "SAMTOR Sensing S-Adenosylmethionine (SAM) to Couple Methionine to mTORC1", "dusty_plum", "ragulator_amino_acid_sense", ["samtor", "methionine", "sam", "mtorc1"], ["GO:0031929"]),
            ("mtr_vatpase_lumen_amino", "Lysosomal v-ATPase Inside-Out Amino Acid Sensing Complex with Ragulator", "muted_ochre", "ragulator_amino_acid_sense", ["v_atpase", "ragulator", "lysosome"], ["GO:0031929"]),
            ("mtr_flcn_ragcd_tfeb_axis", "Folliculin (FLCN) RagC/D GAP Selectively Controlling TFEB Recruitment", "terracotta", "ragulator_amino_acid_sense", ["folliculin", "ragc", "tfeb", "mtorc1"], ["GO:0031929"]),
            ("mtr_ampk_lkb1_energy_low", "Energy Stress High AMP/ATP Activating LKB1-AMPK: mTORC1 Off, ULK1 On", "sage_teal", "fasted_ampk_switch_on", ["ampk", "lkb1", "ulk1", "energy_sensing"], ["GO:0031667"]),
            ("mtr_lysosomal_ampk_axin", "Aldolase Glucose-Starvation Sensing Assembling Lysosomal AXIN-LKB1-AMPK", "slate_blue", "fasted_ampk_switch_on", ["aldolase", "axin", "lysosomal_ampk"], ["GO:0031667"]),
            ("mtr_ampk_acc_cpt1a_fao", "AMPK Phosphorylation of ACC1/ACC2 Unlocking CPT1A Fatty Acid Oxidation", "muted_ochre", "fasted_ampk_switch_on", ["ampk", "acc", "beta_oxidation"], ["GO:0006635"]),
            ("mtr_ampk_raptor_tsc2_dual", "Dual AMPK Braking of mTORC1 via TSC2 Activation and Raptor Phosphorylation", "dusty_plum", "fasted_ampk_switch_on", ["ampk", "raptor", "tsc2", "mtorc1_block"], ["GO:0031929"]),
            ("mtr_camkk2_ampk_calcium", "CaMKK2 Calcium-Triggered AMP-Independent AMPK Activation", "terracotta", "fasted_ampk_switch_on", ["camkk2", "ampk", "calcium"], ["GO:0031667"]),
            ("mtr_rapamycin_fkbp12_frb", "Rapamycin-FKBP12 Allosteric Inhibition of mTORC1 Extending Lifespan", "terracotta", "rapamycin_fkbp12_block", ["rapamycin", "fkbp12", "mtorc1", "longevity"], ["CHEBI:9168"]),
            ("mtr_mtorc1_vs_mtorc2_split", "Selective Acute mTORC1 Inhibition Sparing Insulin-Sensitive mTORC2", "sage_teal", "rapamycin_fkbp12_block", ["mtorc1", "mtorc2", "rapalog"], ["GO:0031929"]),
            ("mtr_chronic_rapa_mtorc2", "Chronic High-Dose Rapamycin mTORC2 Disruption Causing Glucose Intolerance", "lab_graphite", "rapamycin_fkbp12_block", ["mtorc2", "rapamycin", "glucose_intolerance"], ["GO:0031929"]),
            ("mtr_intermittent_rapalog", "Intermittent Low-Dose Rapalog Regimen Boosting Aged Vaccine Immunity", "slate_blue", "rapamycin_fkbp12_block", ["rapalog", "immunosenescence", "longevity"], ["GO:0007568"]),
            ("mtr_dl001_selective_c1", "Next-Generation mTORC1-Selective Allosteric Inhibitor Without mTORC2 Side", "dusty_plum", "rapamycin_fkbp12_block", ["mtorc1_selective", "geroprotector"], ["GO:0031929"]),
            ("mtr_tsc1_tsc2_rheb_gap", "TSC1/TSC2-TBC1D7 Complex Converting Rheb-GTP to Inactive Rheb-GDP", "slate_blue", "tsc_rheb_gtpase_toggle", ["tsc1", "tsc2", "rheb", "gtpase"], ["GO:0031929"]),
            ("mtr_hypoxia_redd1_tsc2", "Hypoxia HIF-1alpha-REDD1 Releasing TSC2 to Suppress Anabolic mTORC1", "dusty_plum", "tsc_rheb_gtpase_toggle", ["redd1", "hypoxia", "tsc2", "mtorc1"], ["GO:0031929"]),
            ("mtr_igf1_akt_tsc2_release", "Insulin/IGF-1 Akt Phosphorylating TSC2 Off the Lysosome to Free Rheb", "muted_ochre", "tsc_rheb_gtpase_toggle", ["igf1", "akt", "tsc2", "rheb"], ["GO:0031929"]),
            ("mtr_gsk3_wnt_tsc2_tune", "Wnt-GSK3beta Cross-Regulation of TSC2-mTORC1 Growth Signaling", "sage_teal", "tsc_rheb_gtpase_toggle", ["wnt", "gsk3", "tsc2"], ["GO:0031929"]),
            ("mtr_mtor_s6k_longevity_ko", "Reduced IGF-1 / mTORC1 / S6K1 Axis Conserved Longevity Pathway", "terracotta", "tsc_rheb_gtpase_toggle", ["s6k1", "igf1", "longevity"], ["GO:0007568"]),
        ],
    ))

    # 35. sirtuin_nad_salvage_cycle (25)
    entries.extend(_make_entries(
        "sirtuin_nad_salvage_cycle", "proteins-molecules", "NAD+ Salvage Metabolism & Sirtuin Signaling",
        [
            ("nad_nampt_salvage_cycle", "Core NAD+ Salvage Pathway: NAD+ -> NAM -> NAMPT -> NMN -> NMNAT -> NAD+", "slate_blue", "nampt_nad_salvage", ["nad_plus", "nampt", "nmn", "salvage_pathway"], ["GO:0019357"]),
            ("nad_circadian_nampt_loop", "CLOCK:BMAL1-Driven Circadian NAMPT Oscillation Coupled to SIRT1", "muted_ochre", "nampt_nad_salvage", ["nampt", "circadian", "nad_oscillation"], ["GO:0019357"]),
            ("nad_kynurenine_de_novo", "Hepatic Tryptophan-Kynurenine-QPRT De Novo NAD+ Biosynthesis", "sage_teal", "nampt_nad_salvage", ["de_novo_nad", "kynurenine", "qprt"], ["GO:0019363"]),
            ("nad_preiss_handler_niacin", "Preiss-Handler Nicotinic Acid (NAPRT) NAD+ Biosynthetic Route", "dusty_plum", "nampt_nad_salvage", ["preiss_handler", "niacin", "naprt"], ["GO:0019357"]),
            ("nad_compartmental_nmnat", "Compartmentalized NAD+ Pools: Nuclear NMNAT1, Golgi NMNAT2, Mito NMNAT3", "terracotta", "nampt_nad_salvage", ["nmnat1", "nmnat2", "nmnat3", "nad"], ["GO:0019357"]),
            ("nad_sirt1_pgc1a_foxo", "Nuclear SIRT1 NAD+-Dependent Deacetylation of PGC-1alpha, FOXO3, and p53", "sage_teal", "sirt1_deacetylation", ["sirt1", "pgc1a", "foxo3", "deacetylation"], ["GO:0006476"]),
            ("nad_sirt6_dna_repair_line1", "Nuclear SIRT6 Chromatin Deacetylation (H3K9ac/H3K56ac), Repair & L1 Silence", "slate_blue", "sirt1_deacetylation", ["sirt6", "longevity", "dna_repair", "h3k9ac"], ["GO:0006476"]),
            ("nad_sirt1_nfkb_anti_inf", "SIRT1 Deacetylation of RelA/p65 Suppressing Metabolic NF-kB Inflammation", "dusty_plum", "sirt1_deacetylation", ["sirt1", "nfkb", "anti_inflammatory"], ["GO:0006476"]),
            ("nad_sirt7_nucleolar_upr", "Nucleolar SIRT7 Repressing ER Stress and Mitochondrial Ribosome Aging", "muted_ochre", "sirt1_deacetylation", ["sirt7", "nucleolus", "proteostasis"], ["GO:0006476"]),
            ("nad_sirt2_nlrp3_deacetyl", "Cytosolic SIRT2 Deacetylating NLRP3 to Prevent Aged Inflammaging", "terracotta", "sirt1_deacetylation", ["sirt2", "nlrp3", "inflammaging"], ["GO:0006476"]),
            ("nad_cd38_senescent_drain", "SASP-Induced Macrophage CD38 Ectoenzyme Driving Age-Related NAD+ Collapse", "terracotta", "cd38_parp_nad_drain", ["cd38", "nad_decline", "inflammaging", "aging"], ["GO:0019357"]),
            ("nad_parp1_dna_damage_sink", "Chronic DNA Damage PARP1 Hyperactivation Depleting Nuclear NAD+ Pool", "dusty_plum", "cd38_parp_nad_drain", ["parp1", "dna_damage", "nad_depletion"], ["GO:0006281"]),
            ("nad_sarm1_axon_nadase", "Axonal Injury SARM1 NADase Triggering Wallerian Neurodegeneration", "lab_graphite", "cd38_parp_nad_drain", ["sarm1", "nadase", "axon_degeneration"], ["GO:0019357"]),
            ("nad_cd38_inhibitor_78c", "Small-Molecule CD38 Inhibitor (78c) Preserving Youthful Tissue NAD+ Levels", "sage_teal", "cd38_parp_nad_drain", ["cd38_inhibitor", "nad_rescue", "longevity"], ["GO:0019357"]),
            ("nad_nnmt_methyl_sink", "Overexpressed Adipose/Hepatic NNMT Depleting NAM and SAM Methyl Pools", "muted_ochre", "cd38_parp_nad_drain", ["nnmt", "methyl_sink", "nad", "obesity"], ["GO:0019357"]),
            ("nad_sirt3_mito_sod2_fao", "Mitochondrial SIRT3 Deacetylating SOD2, LCAD, and ETC Complexes", "sage_teal", "mitochondrial_sirt3", ["sirt3", "sod2", "mitochondria", "beta_oxidation"], ["GO:0006476"]),
            ("nad_slc25a51_mito_import", "SLC25A51 Mammalian Mitochondrial NAD+ Carrier Sustaining Matrix Redox", "slate_blue", "mitochondrial_sirt3", ["slc25a51", "mito_nad", "oxphos"], ["GO:0019357"]),
            ("nad_sirt5_desuccinylation", "Mitochondrial SIRT5 Desuccinylation and Demalonylation of Urea/Ketone Enzymes", "dusty_plum", "mitochondrial_sirt3", ["sirt5", "desuccinylation", "hmgcs2"], ["GO:0006476"]),
            ("nad_pseudohypoxia_hif1a", "Age-Related Nuclear NAD+ Loss Triggering SIRT1-VHL-HIF1alpha Pseudohypoxia", "terracotta", "mitochondrial_sirt3", ["pseudohypoxia", "hif1a", "nad_aging"], ["GO:0007568"]),
            ("nad_sirt4_glutamine_gate", "Mitochondrial SIRT4 Regulating GDH Glutaminolysis and Insulin Secretion", "muted_ochre", "mitochondrial_sirt3", ["sirt4", "gdh", "mitochondria"], ["GO:0006476"]),
            ("nad_nr_nrk1_precursor", "Nicotinamide Riboside (NR) NRK1/2 Salvage Boosting Cellular NAD+", "muted_ochre", "nad_precursor_boost", ["nicotinamide_riboside", "nr", "nrk1", "nad_booster"], ["CHEBI:15927"]),
            ("nad_nmn_slc12a8_precursor", "Nicotinamide Mononucleotide (NMN) Supplementation Restoring Aged NAD+", "sage_teal", "nad_precursor_boost", ["nmn", "nad_precursor", "aging"], ["CHEBI:50383"]),
            ("nad_nrh_reduced_booster", "Reduced Dihydronicotinamide Riboside (NRH) Adenosine-Kinase Potent Booster", "slate_blue", "nad_precursor_boost", ["nrh", "nad_booster", "adenosine_kinase"], ["GO:0019357"]),
            ("nad_stac_sirt1_activator", "Allosteric Sirtuin-Activating Compound (STAC) Sensitizing SIRT1 Binding", "dusty_plum", "nad_precursor_boost", ["stac", "sirt1_activator", "longevity"], ["GO:0006476"]),
            ("nad_nampt_activator_p7c3", "Small-Molecule NAMPT Activator Enhancing Endogenous NAD+ Flux", "terracotta", "nad_precursor_boost", ["nampt_activator", "nad_salvage"], ["GO:0019357"]),
        ],
    ))

    # 36. macroautophagy_flux_stages (25)
    entries.extend(_make_entries(
        "macroautophagy_flux_stages", "organelles", "Macroautophagy Flux & Lysosomal Recycling",
        [
            ("aut_phagophore_ulk1_pi3k", "Phagophore Nucleation: ULK1-Beclin1-VPS34 PI3P Omegasome Crescent", "slate_blue", "phagophore_nucleation", ["phagophore", "ulk1", "beclin1", "vps34"], ["GO:0006914"]),
            ("aut_atg5_atg12_lc3_lipid", "ATG7-ATG3-ATG16L1 Lipidation of LC3-I to Membrane-Bound LC3-II", "sage_teal", "phagophore_nucleation", ["lc3_ii", "atg5", "atg7", "autophagy"], ["GO:0006914"]),
            ("aut_p62_sqstm1_cargo_teth", "Selective Autophagy Adaptor p62/SQSTM1 Bridging Ub-Cargo to LC3-II", "muted_ochre", "phagophore_nucleation", ["p62", "sqstm1", "selective_autophagy"], ["GO:0061912"]),
            ("aut_atg9_atg2_lipid_feed", "ATG2 Lipid Transfer and ATG9 Vesicle Supply Expanding Phagophore Rim", "dusty_plum", "phagophore_nucleation", ["atg2", "atg9", "phagophore_expansion"], ["GO:0006914"]),
            ("aut_rubicon_beclin_brake", "Age-Elevated Rubicon Inhibiting VPS34/Beclin1 Autophagy Initiation", "terracotta", "phagophore_nucleation", ["rubicon", "beclin1", "autophagy_aging"], ["GO:0007568"]),
            ("aut_autophagosome_double", "Sealed Double-Membrane Autophagosome Sequestering Damaged Organelles", "slate_blue", "autophagosome_closure", ["autophagosome", "double_membrane", "lc3"], ["GO:0005776"]),
            ("aut_escrt_chmp2a_scission", "ESCRT-III Membrane Scission Sealing Mature Autophagosome Rim", "sage_teal", "autophagosome_closure", ["escrt_iii", "autophagosome_closure"], ["GO:0006914"]),
            ("aut_er_phagy_fam134b", "Selective ER-Phagy via FAM134B/TEX264 Clearing Misfolded ER Domains", "dusty_plum", "autophagosome_closure", ["er_phagy", "fam134b", "selective_autophagy"], ["GO:0061709"]),
            ("aut_aggrephagy_nbr1_cargo", "Selective Aggrephagy Clearing Ubiquitinated Protein Aggregates", "muted_ochre", "autophagosome_closure", ["aggrephagy", "nbr1", "proteostasis"], ["GO:0035973"]),
            ("aut_dynein_retrograde_trk", "Dynein-Mediated Retrograde Transport of Autophagosomes Toward Lysosomes", "terracotta", "autophagosome_closure", ["dynein", "microtubule", "autophagosome"], ["GO:0006914"]),
            ("aut_stx17_hops_lys_fusion", "STX17-SNAP29-VAMP8 SNARE and HOPS Tethering Autolysosome Fusion", "dusty_plum", "autolysosome_fusion", ["autolysosome", "stx17", "hops", "lysosome_fusion"], ["GO:0097352"]),
            ("aut_cathepsin_acid_digest", "Acidic Autolysosome (pH 4.5) Cathepsin B/D/L Cargo Degradation", "terracotta", "autolysosome_fusion", ["cathepsin", "autolysosome", "v_atpase"], ["GO:0097352"]),
            ("aut_rab7_plekhm1_tether", "Rab7-PLEKHM1 Bridging LC3 Autophagosome and Lysosomal Membrane", "slate_blue", "autolysosome_fusion", ["rab7", "plekhm1", "autolysosome"], ["GO:0097352"]),
            ("aut_alr_lysosome_reform", "Autophagic Lysosome Reformation (ALR) Regenerating Proto-Lysosomes", "sage_teal", "autolysosome_fusion", ["alr", "lysosome_reformation", "autophagy"], ["GO:0006914"]),
            ("aut_tfeb_clear_network", "Starvation TFEB Nuclear Translocation Driving CLEAR Autophagy-Lysosome Genes", "muted_ochre", "autolysosome_fusion", ["tfeb", "clear_network", "lysosome"], ["GO:0006914"]),
            ("aut_full_flux_recycling", "Complete Macroautophagy Flux: Phagophore -> Autophagosome -> Autolysosome", "sage_teal", "full_flux_pipeline", ["autophagy_flux", "recycling", "macroautophagy"], ["GO:0006914"]),
            ("aut_fasting_flux_surge", "Fasting and Exercise Accelerating Hepatic and Muscle Autophagic Flux", "slate_blue", "full_flux_pipeline", ["fasting_autophagy", "autophagy_flux"], ["GO:0006914"]),
            ("aut_tandem_gfp_rfp_lc3", "Tandem mRFP-GFP-LC3 Ratiometric Assay Distinguishing Acidic Flux", "muted_ochre", "full_flux_pipeline", ["gfp_rfp_lc3", "autophagy_assay", "flux"], ["GO:0006914"]),
            ("aut_lipophagy_liver_clear", "Hepatic Lipophagy Flux Degrading Steatotic Triglyceride Droplets", "terracotta", "full_flux_pipeline", ["lipophagy", "masld", "autophagy"], ["GO:0061724"]),
            ("aut_bec1_f121a_longevity", "Constitutive Beclin-1 (F121A) Enhanced Basal Autophagy Extending Lifespan", "dusty_plum", "full_flux_pipeline", ["beclin1", "longevity", "autophagy"], ["GO:0007568"]),
            ("aut_blocked_flux_p62_pile", "Impaired Aging/MASLD Autophagic Flux: Stalled Autophagosomes + p62 Buildup", "terracotta", "blocked_flux_accumulation", ["blocked_autophagy", "p62_accumulation", "aging"], ["GO:0006914"]),
            ("aut_bafilomycin_cq_block", "Bafilomycin A1 / Chloroquine v-ATPase Block Preventing Acidic Fusion", "lab_graphite", "blocked_flux_accumulation", ["bafilomycin", "chloroquine", "flux_block"], ["GO:0006914"]),
            ("aut_lysosome_lipofuscin", "Aged Lipofuscin-Laden Lysosomal Alkalinization Stalling Autophagic Clearance", "muted_ochre", "blocked_flux_accumulation", ["lysosomal_aging", "lipofuscin", "flux_block"], ["GO:0007568"]),
            ("aut_rubicon_mash_block", "High-Fat-Diet Hepatic Rubicon Suppressing Lipophagy in MASLD", "dusty_plum", "blocked_flux_accumulation", ["rubicon", "masld", "lipophagy_block"], ["MONDO:0013209"]),
            ("aut_lsd_storage_block", "Lysosomal Storage Disorder Secondary Autophagosome Traffic Jam", "slate_blue", "blocked_flux_accumulation", ["lysosomal_storage", "autophagy_block"], ["DOID:3211"]),
        ],
    ))

    # 37. mitophagy_pink1_parkin (25)
    entries.extend(_make_entries(
        "mitophagy_pink1_parkin", "organelles", "Mitophagy & Mitochondrial Dynamics Quality Control",
        [
            ("mit_pink1_parkin_pub", "Depolarized Mitochondrion: Outer-Membrane PINK1 -> Parkin -> Phospho-Ub Coat", "terracotta", "pink1_parkin_ubiquitin", ["pink1", "parkin", "mitophagy", "phospho_ub"], ["GO:0000422"]),
            ("mit_pser65_ub_feedforward", "PINK1 Ser65-Phosphorylated Ubiquitin Feed-Forward Parkin E3 Amplification", "dusty_plum", "pink1_parkin_ubiquitin", ["pser65_ub", "parkin", "mitophagy"], ["GO:0000422"]),
            ("mit_usp30_deubiquitinase", "Outer-Membrane USP30 Deubiquitinase Opposing Parkin Mitophagy Initiation", "slate_blue", "pink1_parkin_ubiquitin", ["usp30", "deubiquitinase", "mitophagy"], ["GO:0000422"]),
            ("mit_mfn2_miro_parkin_deg", "Parkin Ubiquitinating MFN2 and Miro1 to Isolate and Arrest Damaged Mito", "muted_ochre", "pink1_parkin_ubiquitin", ["miro1", "mfn2", "mitophagy"], ["GO:0000422"]),
            ("mit_parkinson_pink1_loss", "Loss-of-Function PINK1/PRKN Accumulating Damaged ROS-Leaking Mitochondria", "lab_graphite", "pink1_parkin_ubiquitin", ["prkn", "pink1", "parkinson", "mitophagy"], ["DOID:14330"]),
            ("mit_optn_ndp52_phagophore", "OPTN and NDP52 Receptors Recruiting LC3+ Phagophore Around Tagged Mito", "sage_teal", "phagophore_mito_engulf", ["optn", "ndp52", "tbk1", "mitophagy"], ["GO:0000422"]),
            ("mit_bnip3_nix_receptor", "Hypoxia/Differentiation BNIP3 and NIX (BNIP3L) Direct LC3 Mitophagy", "slate_blue", "phagophore_mito_engulf", ["bnip3", "nix", "receptor_mitophagy"], ["GO:0000422"]),
            ("mit_fundc1_hypoxia_mito", "Hypoxia-Dephosphorylated FUNDC1 Direct LIR Binding to Mitophagophore", "dusty_plum", "phagophore_mito_engulf", ["fundc1", "hypoxia", "mitophagy"], ["GO:0000422"]),
            ("mit_urolithin_a_mitophagy", "Microbial Postbiotic Urolithin A Inducing Aged Muscle Mitophagy", "muted_ochre", "phagophore_mito_engulf", ["urolithin_a", "mitophagy", "sarcopenia"], ["GO:0000422"]),
            ("mit_cardiolipin_external", "Externalized Inner-Membrane Cardiolipin Eat-Me Signal for LC3 Mitophagy", "terracotta", "phagophore_mito_engulf", ["cardiolipin", "mitophagy", "lc3"], ["GO:0000422"]),
            ("mit_healthy_pink1_parl", "Healthy Polarized Mitochondrion: TOM/TIM PINK1 Import and PARL Cleavage", "sage_teal", "healthy_pink1_cleavage", ["parl", "pink1_import", "polarized_mito"], ["GO:0000422"]),
            ("mit_n_end_rule_pink1_deg", "Proteasomal N-End Rule Degradation of PARL-Cleaved PINK1 in Healthy Cells", "slate_blue", "healthy_pink1_cleavage", ["n_end_rule", "pink1", "mitochondria"], ["GO:0000422"]),
            ("mit_mdv_vesicle_triage", "Mitochondrial-Derived Vesicles (MDVs) Budding Oxidized Cargo to Lysosome", "dusty_plum", "healthy_pink1_cleavage", ["mdv", "mitochondrial_qc", "lysosome"], ["GO:0007005"]),
            ("mit_uprmt_atfs1_clpp", "Mitochondrial Unfolded Protein Response (UPRmt: ATF5/HSP60/ClpP) Repair", "muted_ochre", "healthy_pink1_cleavage", ["uprmt", "atf5", "clpp", "mitochondria"], ["GO:0034514"]),
            ("mit_lonp1_matrix_protease", "Matrix LONP1 Protease Clearing Oxidized Mitochondrial Polypeptides", "lab_graphite", "healthy_pink1_cleavage", ["lonp1", "matrix_protease", "mitochondria"], ["GO:0007005"]),
            ("mit_drp1_mff_fis1_clip", "DRP1-MFF/FIS1 Helical Collar Pinched Mitochondrial Fission Segregating Damage", "terracotta", "drp1_fission_clip", ["drp1", "mff", "mitochondrial_fission"], ["GO:0000266"]),
            ("mit_er_tubule_constriction", "ER-Mitochondria Contact Tubule Pre-Constricting Site of DRP1 Fission", "slate_blue", "drp1_fission_clip", ["er_fission", "drp1", "inf2"], ["GO:0000266"]),
            ("mit_peripheral_vs_midzone", "Peripheral Asymmetric Fission Isolating Depolarized Tip for Mitophagy", "dusty_plum", "drp1_fission_clip", ["peripheral_fission", "fis1", "mitophagy"], ["GO:0000266"]),
            ("mit_ampk_mff_fission_on", "Energy-Stress AMPK Phosphorylating MFF to Trigger Mitophagic Fission", "sage_teal", "drp1_fission_clip", ["ampk", "mff", "fission"], ["GO:0000266"]),
            ("mit_hyper_fragmented_t2d", "Hyperglycemia/Lipotoxicity Excessive DRP1 Mitochondrial Fragmentation", "muted_ochre", "drp1_fission_clip", ["fragmentation", "drp1", "glucotoxicity"], ["DOID:9352"]),
            ("mit_mfn1_mfn2_opa1_fuse", "Outer-Membrane MFN1/MFN2 and Inner-Membrane OPA1 Mitochondrial Fusion", "sage_teal", "mfn_opa1_fusion", ["mfn1", "mfn2", "opa1", "mitochondrial_fusion"], ["GO:0008053"]),
            ("mit_starvation_tubular_net", "Starvation PKA-Inhibited DRP1 Elongating Fusion Network to Escape Autophagy", "slate_blue", "mfn_opa1_fusion", ["mitochondrial_elongation", "fasting", "fusion"], ["GO:0008053"]),
            ("mit_oma1_opa1_cristae", "Stress-Activated OMA1 Cleaving Long-OPA1 Remodeling Cristae Architecture", "terracotta", "mfn_opa1_fusion", ["oma1", "opa1", "cristae"], ["GO:0008053"]),
            ("mit_mtdna_complementation", "Mitochondrial Fusion Enabling Trans-Complementation of Mutant mtDNA", "dusty_plum", "mfn_opa1_fusion", ["mtdna", "heteroplasmy", "fusion"], ["GO:0008053"]),
            ("mit_giant_senescent_mito", "Enlarged Hypertubular Senescent Mitochondria Resistant to Mitophagy", "lab_graphite", "mfn_opa1_fusion", ["senescent_mitochondria", "aging"], ["GO:0007568"]),
        ],
    ))

    # 38. upr_er_stress_sensors (25)
    entries.extend(_make_entries(
        "upr_er_stress_sensors", "receptors-membranes", "Unfolded Protein Response (UPR) & ER Stress",
        [
            ("upr_three_branch_overview", "Canonical 3-Branch ER Unfolded Protein Response: IRE1alpha, PERK, ATF6", "slate_blue", "three_branch_upr_overview", ["upr", "ire1a", "perk", "atf6", "er_stress"], ["GO:0030968"]),
            ("upr_bip_grp78_dissociate", "Misfolded Polypeptides Sequestering BiP/GRP78 to Unleash UPR Sensors", "sage_teal", "three_branch_upr_overview", ["bip", "grp78", "er_stress", "upr"], ["GO:0030968"]),
            ("upr_lipid_bilayer_stress", "Saturated Lipid Bilayer Perturbation Directly Activating IRE1a and PERK", "muted_ochre", "three_branch_upr_overview", ["lipid_er_stress", "lipotoxicity", "upr"], ["GO:0030968"]),
            ("upr_erad_retrotranslocate", "ER-Associated Degradation (ERAD) Retrotranslocating Misfolded Cargo to UPS", "dusty_plum", "three_branch_upr_overview", ["erad", "hrd1", "p97", "proteostasis"], ["GO:0036503"]),
            ("upr_aging_adaptive_decline", "Age-Related Blunting of Adaptive UPR Chaperone Induction (XBP1s/BiP)", "lab_graphite", "three_branch_upr_overview", ["upr_aging", "proteostasis_collapse"], ["GO:0007568"]),
            ("upr_ire1a_xbp1_splice", "IRE1alpha Oligomerization Excising 26-nt Intron from XBP1 mRNA", "slate_blue", "ire1a_xbp1_splicing", ["ire1a", "xbp1s", "unconventional_splicing"], ["GO:0036498"]),
            ("upr_xbp1s_er_biogenesis", "Spliced XBP1s Expanding ER Membrane Phospholipids and Chaperones", "sage_teal", "ire1a_xbp1_splicing", ["xbp1s", "er_expansion", "beta_cell"], ["GO:0036498"]),
            ("upr_ridd_mrna_decay", "Chronic IRE1alpha Regulated IRE1-Dependent Decay (RIDD) of ER mRNAs", "terracotta", "ire1a_xbp1_splicing", ["ridd", "ire1a", "er_stress"], ["GO:0036498"]),
            ("upr_ire1_traf2_jnk_ir", "IRE1alpha-TRAF2-ASK1-JNK Cascade Linking Hepatic ER Stress to IR", "dusty_plum", "ire1a_xbp1_splicing", ["ire1a", "jnk", "insulin_resistance", "mash"], ["MONDO:0013209"]),
            ("upr_xbp1s_hepatic_lipogen", "Hepatic XBP1s Coordination of Lipogenic Enzymes and VLDL Secretion", "muted_ochre", "ire1a_xbp1_splicing", ["xbp1s", "liver_lipids", "upr"], ["GO:0036498"]),
            ("upr_perk_eif2a_atf4_isr", "PERK Phosphorylating eIF2alpha: Global Translation Pause + Selective ATF4", "terracotta", "perk_eif2a_atf4", ["perk", "eif2a", "atf4", "isr"], ["GO:0036499"]),
            ("upr_isr_four_kinases", "Integrated Stress Response (ISR: PERK, GCN2, PKR, HRI) Converging on eIF2a", "dusty_plum", "perk_eif2a_atf4", ["isr", "gcn2", "pkr", "eif2a"], ["GO:0036499"]),
            ("upr_isrib_eif2b_rescue", "Small-Molecule ISRIB Stabilizing eIF2B to Reverse Aged Cognitive ISR Block", "sage_teal", "perk_eif2a_atf4", ["isrib", "eif2b", "isr_inhibitor", "aging"], ["GO:0036499"]),
            ("upr_gadd34_pp1_recovery", "ATF4-Induced GADD34-PP1 Dephosphorylating eIF2alpha for Recovery", "slate_blue", "perk_eif2a_atf4", ["gadd34", "pp1", "eif2a_recovery"], ["GO:0036499"]),
            ("upr_perk_nrf2_antioxidant", "PERK Direct Phosphorylation of Nrf2 Inducing Glutathione Antioxidant Genes", "muted_ochre", "perk_eif2a_atf4", ["perk", "nrf2", "oxidative_stress"], ["GO:0036499"]),
            ("upr_atf6_golgi_s1p_s2p", "ATF6 COPII Export to Golgi for S1P/S2P Cleavage Releasing Nuclear ATF6n", "dusty_plum", "atf6_golgi_cleavage", ["atf6", "s1p", "s2p", "golgi", "upr"], ["GO:0036500"]),
            ("upr_atf6_chaperone_boost", "Nuclear ATF6n Driving BiP, GRP94, and PDI Protein-Folding Capacity", "sage_teal", "atf6_golgi_cleavage", ["atf6", "grp94", "pdi", "chaperone"], ["GO:0036500"]),
            ("upr_crebh_hepatic_lipid", "Liver-Specific ER Sensor CREBH Cleaved at Golgi Regulating FGF21 and Lipids", "muted_ochre", "atf6_golgi_cleavage", ["crebh", "creb3l3", "liver_er"], ["GO:0036500"]),
            ("upr_srebp_golgi_parallel", "ER Cholesterol-Depletion SCAP-SREBP Golgi S1P/S2P Cleavage Paradigm", "slate_blue", "atf6_golgi_cleavage", ["scap", "srebp2", "s1p_s2p"], ["GO:0006695"]),
            ("upr_atf6_cardioprotection", "Adaptive ATF6 Activation Protecting Ischemic and Aging Myocardium", "terracotta", "atf6_golgi_cleavage", ["atf6", "cardioprotection", "proteostasis"], ["GO:0036500"]),
            ("upr_chronic_chop_bim_kill", "Terminal Unresolved ER Stress: ATF4-CHOP-BIM/DR5 Triggering Apoptosis", "terracotta", "chronic_chop_apoptosis", ["chop", "ddit3", "er_apoptosis", "terminal_upr"], ["GO:0070059"]),
            ("upr_beta_cell_chop_death", "Proinsulin Overload Chronic ER Stress Driving Beta-Cell CHOP Apoptosis", "dusty_plum", "chronic_chop_apoptosis", ["beta_cell_er_stress", "chop", "diabetes"], ["DOID:9352"]),
            ("upr_mash_chop_lipotoxic", "Hepatocyte Saturated-Fat CHOP-DR5 Lipoapoptosis in MASH", "muted_ochre", "chronic_chop_apoptosis", ["lipoapoptosis", "chop", "dr5", "mash"], ["MONDO:0013209"]),
            ("upr_ero1a_ip3r_ca_leak", "CHOP-ERO1alpha Hyperoxidizing ER and Leaking IP3R Calcium to Mitochondria", "lab_graphite", "chronic_chop_apoptosis", ["ero1a", "ip3r", "calcium_overload"], ["GO:0070059"]),
            ("upr_tudca_4pba_chaperone", "Chemical Chaperones (TUDCA / 4-PBA) Relieving Chronic ER Stress", "sage_teal", "chronic_chop_apoptosis", ["tudca", "chemical_chaperone", "er_stress"], ["GO:0030968"]),
        ],
    ))

    # 39. proteostasis_chaperone_ups (25)
    entries.extend(_make_entries(
        "proteostasis_chaperone_ups", "proteins-molecules", "Proteostasis Network, Chaperones & 26S Proteasome",
        [
            ("pro_hsp70_hsp90_chaperone", "HSP70-HSP40 and HSP90-TRiC/CCT ATP-Driven Protein Folding Cycle", "slate_blue", "hsp70_hsp90_folding", ["hsp70", "hsp90", "tric", "protein_folding"], ["GO:0006457"]),
            ("pro_hsf1_heat_shock_resp", "HSF1 Trimerization Activating Cytosolic Heat-Shock Chaperone Network", "sage_teal", "hsp70_hsp90_folding", ["hsf1", "heat_shock_response", "proteostasis"], ["GO:0009408"]),
            ("pro_small_hsp_holdase", "Small Heat-Shock Proteins (sHSP/HSP27) Holdase Buffering Misfolded Clients", "muted_ochre", "hsp70_hsp90_folding", ["shsp", "hsp27", "holdase"], ["GO:0006457"]),
            ("pro_ribosome_rac_nac_fold", "Co-Translational Ribosome-Associated NAC/RAC Nascent Chain Chaperoning", "dusty_plum", "hsp70_hsp90_folding", ["nac", "ribosome_folding", "proteostasis"], ["GO:0006457"]),
            ("pro_hsp104_disaggregase", "HSP70-HSP110-DNAJB1 Metazoan Disaggregase Unwinding Amyloid Tangles", "terracotta", "hsp70_hsp90_folding", ["disaggregase", "hsp110", "proteostasis"], ["GO:0006457"]),
            ("pro_26s_proteasome_core", "26S Proteasome (19S Regulatory Caps + 20S Alpha/Beta Barrel) Degradation", "slate_blue", "26s_proteasome_degrade", ["26s_proteasome", "19s", "20s", "ups"], ["GO:0000502"]),
            ("pro_immunoproteasome_age", "IFN-Induced Immunoproteasome (LMP2/LMP7) Switching Peptide Cleavage", "dusty_plum", "26s_proteasome_degrade", ["immunoproteasome", "ups", "aging"], ["GO:0000502"]),
            ("pro_pa28_20s_oxidized", "PA28/11S-Activated 20S Proteasome Clearing Oxidized Proteins Without ATP", "sage_teal", "26s_proteasome_degrade", ["20s_proteasome", "pa28", "oxidative_stress"], ["GO:0000502"]),
            ("pro_proteasome_aging_drop", "Age-Related Decline in 26S Proteasome Assembly and Chymotrypsin Activity", "terracotta", "26s_proteasome_degrade", ["proteasome_aging", "proteostasis_loss"], ["GO:0007568"]),
            ("pro_usp14_dub_editing", "19S-Associated Deubiquitinases (USP14/RPN11) Recycling Ubiquitin Chains", "muted_ochre", "26s_proteasome_degrade", ["usp14", "rpn11", "deubiquitinase"], ["GO:0000502"]),
            ("pro_e1_e2_e3_k48_ubiq", "E1-E2-E3 Ubiquitin Cascade Assembling K48-Linked Proteasomal Degron", "muted_ochre", "e1_e2_e3_ubiquitin_chain", ["e1_e2_e3", "k48_ubiquitin", "ups"], ["GO:0016567"]),
            ("pro_chip_hsp70_triage", "CHIP (STUB1) E3 Ligase Triaging Chronically Unfolded HSP70 Clients to UPS", "terracotta", "e1_e2_e3_ubiquitin_chain", ["chip", "stub1", "protein_triage"], ["GO:0016567"]),
            ("pro_k63_autophagy_tag", "K63-Linked Polyubiquitin Chain Routing Aggregates to p62 Aggrephagy", "dusty_plum", "e1_e2_e3_ubiquitin_chain", ["k63_ubiquitin", "aggrephagy", "p62"], ["GO:0016567"]),
            ("pro_p97_vcp_segregase", "p97/VCP AAA+ ATPase Segregase Extracting Ubiquitinated Proteins from Membranes", "slate_blue", "e1_e2_e3_ubiquitin_chain", ["p97", "vcp", "segregase", "ups"], ["GO:0016567"]),
            ("pro_molecular_glue_degrad", "Targeted Protein Degradation Recruiting E3 Ligase to Pathogenic Protein", "sage_teal", "e1_e2_e3_ubiquitin_chain", ["tpd", "e3_ligase", "ubiquitination"], ["GO:0016567"]),
            ("pro_aggresome_vimentin", "Perinuclear Insoluble Aggresome Caged by Vimentin in Proteostasis Collapse", "terracotta", "aggresome_inclusion_age", ["aggresome", "vimentin", "proteostasis_collapse"], ["GO:0016235"]),
            ("pro_llps_stress_granule", "Aberrant Liquid-to-Solid Phase Transition of Stress Granules into Fibrils", "dusty_plum", "aggresome_inclusion_age", ["llps", "stress_granule", "amyloid", "aging"], ["GO:0010494"]),
            ("pro_ribosome_pausing_age", "Age-Associated Ribosome Pausing Driving Nascent Polypeptide Aggregation", "lab_graphite", "aggresome_inclusion_age", ["ribosome_stalling", "rqc", "aging"], ["GO:0007568"]),
            ("pro_amyloid_oligomer_tox", "Soluble Proteotoxic Amyloid Oligomers Saturating Aged Chaperone Capacity", "muted_ochre", "aggresome_inclusion_age", ["amyloid_oligomer", "proteotoxicity", "aging"], ["GO:0007568"]),
            ("pro_asymmetric_agg_retain", "Asymmetric Retention of Damaged Protein Aggregates During Cell Division", "slate_blue", "aggresome_inclusion_age", ["aggregate_asymmetry", "rejuvenation"], ["GO:0007568"]),
            ("pro_cma_hsc70_lamp2a", "Chaperone-Mediated Autophagy (CMA): HSC70 Delivering KFERQ via LAMP2A", "sage_teal", "cma_lamp2a_lysosome", ["cma", "lamp2a", "hsc70", "kferq"], ["GO:0061684"]),
            ("pro_cma_aging_lamp2a_drop", "Age-Related Decline in Lysosomal LAMP2A Driving Hepatic and Neural Aging", "terracotta", "cma_lamp2a_lysosome", ["cma_aging", "lamp2a", "proteostasis"], ["GO:0007568"]),
            ("pro_cma_plin2_lipolysis", "CMA Degradation of Lipid-Droplet PLIN2/PLIN3 Enabling Hepatic Lipolysis", "muted_ochre", "cma_lamp2a_lysosome", ["cma", "plin2", "masld", "lipolysis"], ["GO:0061684"]),
            ("pro_cma_rara_activator", "Small-Molecule RAR-Alpha Antagonist Boosting CMA LAMP2A in Aged Tissues", "slate_blue", "cma_lamp2a_lysosome", ["cma_activator", "lamp2a", "geroprotector"], ["GO:0061684"]),
            ("pro_endosomal_microauto", "Endosomal Microautophagy (eMI) HSC70-ESCRT Selective Protein Turnover", "dusty_plum", "cma_lamp2a_lysosome", ["microautophagy", "hsc70", "proteostasis"], ["GO:0016237"]),
        ],
    ))

    # 40. circadian_ttfl_clock (25)
    entries.extend(_make_entries(
        "circadian_ttfl_clock", "dna-rna-crispr", "Circadian Molecular Clock & Chronometabolism",
        [
            ("cir_clock_bmal1_per_cry", "Core 24h Circadian TTFL: CLOCK:BMAL1 -> E-Box -> PER/CRY Negative Feedback", "slate_blue", "core_ttfl_24h_loop", ["circadian_clock", "clock_bmal1", "per_cry", "ttfl"], ["GO:0032922"]),
            ("cir_ck1_per_phospho_timer", "CK1-Delta/Epsilon Phosphorylation Switch Timing 24h PER/CRY Stability", "muted_ochre", "core_ttfl_24h_loop", ["ck1", "per2", "circadian_period"], ["GO:0032922"]),
            ("cir_fbxl3_cry_proteasome", "SCF-FBXL3 Ubiquitin-Proteasome Clearance of Nuclear CRY Resetting Cycle", "dusty_plum", "core_ttfl_24h_loop", ["fbxl3", "cry1", "proteasome", "circadian"], ["GO:0032922"]),
            ("cir_sirt1_clock_acetylate", "NAD+-SIRT1 Deacetylating BMAL1/PER2 Coupling Metabolism to Core TTFL", "sage_teal", "core_ttfl_24h_loop", ["sirt1", "bmal1", "nad_clock"], ["GO:0032922"]),
            ("cir_ampk_cry1_destabilize", "Nutrient-Sensing AMPK Phosphorylating CRY1 to Tune Circadian Period", "terracotta", "core_ttfl_24h_loop", ["ampk", "cry1", "chronometabolism"], ["GO:0032922"]),
            ("cir_reverb_ror_bmal1_loop", "Secondary Stabilizing Loop: RORalpha Activation vs REV-ERBalpha Repression", "terracotta", "reverb_ror_bmal1_loop", ["rev_erb", "ror_alpha", "bmal1", "rore"], ["GO:0032922"]),
            ("cir_reverb_heme_lipogen", "Heme-Sensing REV-ERBalpha-NCoR-HDAC3 Repressing Hepatic Lipogenesis", "muted_ochre", "reverb_ror_bmal1_loop", ["rev_erb_alpha", "hdac3", "hepatic_lipids"], ["GO:0032922"]),
            ("cir_dbp_nfil3_parbzip", "Third Interlocking Circadian Loop: DBP Activator vs E4BP4 (NFIL3) Repressor", "slate_blue", "reverb_ror_bmal1_loop", ["dbp", "nfil3", "circadian_output"], ["GO:0032922"]),
            ("cir_dec1_dec2_ebox_brake", "DEC1/DEC2 (BHLHE40/41) Auxiliary E-Box Repressors Tuning Phase Delay", "dusty_plum", "reverb_ror_bmal1_loop", ["dec1", "dec2", "e_box", "circadian"], ["GO:0032922"]),
            ("cir_reverb_agonist_sr9009", "Pharmacologic REV-ERB Modulation of Mitochondrial and Metabolic Rhythms", "sage_teal", "reverb_ror_bmal1_loop", ["rev_erb_agonist", "chronopharmacology"], ["GO:0032922"]),
            ("cir_scn_rht_light_entrain", "Light Zeitgeber -> Melanopsin ipRGC -> RHT -> SCN Master Pacemaker", "muted_ochre", "scn_light_entrain", ["scn", "zeitgeber", "melanopsin", "entrainment"], ["GO:0009649"]),
            ("cir_scn_vip_avp_coupling", "SCN Intercellular VIP and AVP Neuropeptide Synchronization Network", "slate_blue", "scn_light_entrain", ["scn", "vip", "avp", "pacemaker"], ["UBERON:0002034"]),
            ("cir_scn_cortisol_temp_out", "SCN Humoral and Autonomic Cortisol/Temperature Alignment of Organ Clocks", "sage_teal", "scn_light_entrain", ["scn", "cortisol_rhythm", "peripheral_clocks"], ["GO:0007623"]),
            ("cir_jetlag_shift_work", "Chronic Shift-Work Desynchrony Between Central SCN and Peripheral Clocks", "terracotta", "scn_light_entrain", ["circadian_misalignment", "shift_work", "metabolic"], ["GO:0007623"]),
            ("cir_chronotherapy_timing", "Circadian Chronotherapy Aligning Drug Administration to Target Peak", "dusty_plum", "scn_light_entrain", ["chronotherapy", "circadian_medicine"], ["GO:0007623"]),
            ("cir_trf_liver_clock_sync", "Time-Restricted Feeding (8-10h Window) Synchronizing Hepatic Metabolic Clock", "sage_teal", "peripheral_liver_feeding", ["trf", "liver_clock", "chrononutrition"], ["GO:0007623"]),
            ("cir_hepatic_bile_cyp7a1", "Circadian Rhythmicity of Hepatic CYP7A1 Bile Synthesis and Lipogenesis", "muted_ochre", "peripheral_liver_feeding", ["cyp7a1_rhythm", "liver_clock", "bile_acid"], ["GO:0007623"]),
            ("cir_islet_beta_clock_gsis", "Pancreatic Beta-Cell Autonomous Clock Gating Diurnal Insulin Secretion", "slate_blue", "peripheral_liver_feeding", ["beta_cell_clock", "gsis", "circadian"], ["GO:0030073"]),
            ("cir_muscle_bmal1_glut4", "Skeletal Muscle BMAL1 Clock Driving Diurnal GLUT4 and Lipid Oxidation", "dusty_plum", "peripheral_liver_feeding", ["muscle_clock", "bmal1", "glut4"], ["GO:0007623"]),
            ("cir_adipose_clock_lipolys", "Adipose Autonomous Clock Gating Nocturnal Lipolysis and Leptin Rhythm", "terracotta", "peripheral_liver_feeding", ["adipose_clock", "lipolysis", "leptin"], ["GO:0007623"]),
            ("cir_aging_dampened_amp", "Age-Related Circadian Dampening: Reduced Amplitude and Phase Advance", "terracotta", "circadian_dampened_aging", ["circadian_aging", "dampened_rhythm", "sleep"], ["GO:0007568"]),
            ("cir_bmal1_ko_premature", "BMAL1 Loss Causing Accelerated Systemic Aging, Sarcopenia, and ROS", "dusty_plum", "circadian_dampened_aging", ["bmal1", "premature_aging", "circadian"], ["GO:0007568"]),
            ("cir_aged_liver_rewiring", "Aging Epigenetic Rewiring of Hepatic Circadian Transcriptome (CR Rescue)", "slate_blue", "circadian_dampened_aging", ["circadian_rewiring", "aged_liver", "cr"], ["GO:0007568"]),
            ("cir_nobiletin_amp_restore", "Clock-Enhancing Polymethoxylated Flavone Nobiletin Restoring Aged Amplitude", "sage_teal", "circadian_dampened_aging", ["nobiletin", "ror_agonist", "clock_amplitude"], ["GO:0032922"]),
            ("cir_sleep_fragment_metab", "Aged Sleep Fragmentation Disrupting Nocturnal Autophagy and Glycemia", "lab_graphite", "circadian_dampened_aging", ["sleep_aging", "glycemic_control", "circadian"], ["GO:0007568"]),
        ],
    ))

    return entries


# =============================================================================
# DETERMINISTIC GEOMETRIC DIFFERENTIATION + STRICT QUALITY GATES
# =============================================================================

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
_COLOR_ATTR_RE = re.compile(r'\s(?:fill|stroke|opacity|fill-opacity|stroke-opacity)="[^"]*"')


def _check_bounds_and_prims(svg_text: str, iid: str) -> Tuple[int, float, float, float, float]:
    """Strict verification of primitive count [8, 50] and painted bounds [14, 14, 114, 114]."""
    root = ET.fromstring(svg_text)
    prims = 0
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0

    def upd(x: float, y: float, pad: float = 0.0) -> None:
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
        tag = el.tag.split("}", 1)[-1].lower()
        if tag not in ("path", "rect", "circle", "ellipse", "line", "polygon", "polyline"):
            continue
        prims += 1
        pad = 0.0
        if (el.attrib.get("stroke") or "none").lower() != "none":
            pad = float(el.attrib.get("stroke-width", "1.0")) * 0.5
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            upd(cx - r, cy - r, pad)
            upd(cx + r, cy + r, pad)
        elif tag == "ellipse":
            cx, cy = float(el.attrib["cx"]), float(el.attrib["cy"])
            rx, ry = float(el.attrib["rx"]), float(el.attrib["ry"])
            rmax = max(rx, ry) if "transform" in el.attrib else rx
            rmay = max(rx, ry) if "transform" in el.attrib else ry
            upd(cx - rmax, cy - rmay, pad)
            upd(cx + rmax, cy + rmay, pad)
        elif tag == "rect":
            x, y = float(el.attrib["x"]), float(el.attrib["y"])
            w, h = float(el.attrib["width"]), float(el.attrib["height"])
            upd(x, y, pad)
            upd(x + w, y + h, pad)
        elif tag == "line":
            upd(float(el.attrib["x1"]), float(el.attrib["y1"]), pad)
            upd(float(el.attrib["x2"]), float(el.attrib["y2"]), pad)
        elif tag in ("polygon", "polyline"):
            nums = [float(m) for m in _NUM_RE.findall(el.attrib["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1], pad)
        elif tag == "path":
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", el.attrib["d"])
            i = 0
            cmd = ""
            cx_p, cy_p = 64.0, 64.0
            while i < len(tokens):
                t = tokens[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    continue
                if cmd in ("M", "L", "T"):
                    cx_p, cy_p = float(tokens[i]), float(tokens[i + 1])
                    upd(cx_p, cy_p, pad)
                    i += 2
                elif cmd == "H":
                    cx_p = float(tokens[i])
                    upd(cx_p, cy_p, pad)
                    i += 1
                elif cmd == "V":
                    cy_p = float(tokens[i])
                    upd(cx_p, cy_p, pad)
                    i += 1
                elif cmd == "Q":
                    upd(float(tokens[i]), float(tokens[i + 1]), pad)
                    cx_p, cy_p = float(tokens[i + 2]), float(tokens[i + 3])
                    upd(cx_p, cy_p, pad)
                    i += 4
                elif cmd == "C":
                    upd(float(tokens[i]), float(tokens[i + 1]), pad)
                    upd(float(tokens[i + 2]), float(tokens[i + 3]), pad)
                    cx_p, cy_p = float(tokens[i + 4]), float(tokens[i + 5])
                    upd(cx_p, cy_p, pad)
                    i += 6
                elif cmd == "A":
                    rx_a, ry_a = float(tokens[i]), float(tokens[i + 1])
                    nx_a, ny_a = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(nx_a, ny_a, pad)
                    mx_a, my_a = 0.5 * (cx_p + nx_a), 0.5 * (cy_p + ny_a)
                    upd(mx_a, my_a, pad)
                    cx_p, cy_p = nx_a, ny_a
                    i += 7
                elif cmd == "a":
                    rx_a, ry_a = float(tokens[i]), float(tokens[i + 1])
                    dx_a, dy_a = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(cx_p, cy_p - ry_a, pad)
                    upd(cx_p + dx_a, cy_p + ry_a, pad)
                    cx_p += dx_a
                    cy_p += dy_a
                    i += 7
                else:
                    i += 1

    if not (8 <= prims <= 50):
        raise AssertionError(f"{iid}: primitive count {prims} outside [8, 50]")
    if min_x < 14.0 or min_y < 14.0 or max_x > 114.0 or max_y > 114.0:
        raise AssertionError(
            f"{iid}: bounds ({min_x:.1f}, {min_y:.1f}, {max_x:.1f}, {max_y:.1f}) exceed [14, 14, 114, 114]"
        )
    return prims, min_x, min_y, max_x, max_y


def _colorless_hashes(svg_text: str) -> Tuple[str, str, str]:
    """Return (comment_stripped_hash, hex_stripped_colorless_hash, attr_stripped_colorless_hash)."""
    geom = COMMENT_RE.sub("", svg_text).strip()
    h_geom = hashlib.sha256(geom.encode("utf-8")).hexdigest()
    h_hex = hashlib.sha256(_HEX_RE.sub("#X", geom).encode("utf-8")).hexdigest()
    h_attr = hashlib.sha256(_COLOR_ATTR_RE.sub("", geom).encode("utf-8")).hexdigest()
    return h_geom, h_hex, h_attr


def write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Assert 100% quality-gate compliance before writing shard_v3_08.jsonl.zst via zstd -11."""
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless_hex: Dict[str, str] = {}
    seen_colorless_attr: Dict[str, str] = {}
    cat_counts: Counter = Counter()
    pal_counts: Counter = Counter()

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    bound_errors: List[str] = []
    dup_errors: List[str] = []

    min_prims, max_prims = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in ingest_common.VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[rec["palette"]] += 1

        tm = ingest_common.check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm is not None:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        lerrs = kit.lint_svg_str(svg_text)
        if lerrs:
            lint_errors.append(f"{iid}: {'; '.join(lerrs)}")

        try:
            prims, bx0, by0, bx1, by1 = _check_bounds_and_prims(svg_text, iid)
            min_prims = min(min_prims, prims)
            max_prims = max(max_prims, prims)
            g_min_x = min(g_min_x, bx0)
            g_min_y = min(g_min_y, by0)
            g_max_x = max(g_max_x, bx1)
            g_max_y = max(g_max_y, by1)
        except AssertionError as exc:
            bound_errors.append(str(exc))

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        h_geom, h_hex, h_attr = _colorless_hashes(svg_text)
        if h_full in seen_full:
            dup_errors.append(f"dup full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            dup_errors.append(f"dup geom SVG: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_hex in seen_colorless_hex:
            dup_errors.append(f"dup colorless-hex SVG: {iid} == {seen_colorless_hex[h_hex]}")
        else:
            seen_colorless_hex[h_hex] = iid
        if h_attr in seen_colorless_attr:
            dup_errors.append(f"dup colorless-attr SVG: {iid} == {seen_colorless_attr[h_attr]}")
        else:
            seen_colorless_attr[h_attr] = iid

        if rec.get("license") != "CC0-1.0":
            id_errors.append(f"{iid}: license={rec.get('license')!r} != 'CC0-1.0'")
        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec["collection"],
            "palette": rec["palette"],
            "license": "CC0-1.0",
            "tags": list(rec["tags"]),
            "ontology": list(rec["ontology"]),
            "svg": svg_text,
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    if id_errors or cat_errors or tm_errors or lint_errors or bound_errors or dup_errors:
        parts = []
        if id_errors:
            parts.append(f"ID errors ({len(id_errors)}): {id_errors[:10]}")
        if cat_errors:
            parts.append(f"Category errors ({len(cat_errors)}): {cat_errors[:10]}")
        if tm_errors:
            parts.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:10]}")
        if lint_errors:
            parts.append(f"Lint errors ({len(lint_errors)}): {lint_errors[:10]}")
        if bound_errors:
            parts.append(f"Bounds/prim errors ({len(bound_errors)}): {bound_errors[:10]}")
        if dup_errors:
            parts.append(f"Uniqueness errors ({len(dup_errors)}): {dup_errors[:10]}")
        raise AssertionError("\n".join(parts))

    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    zst_bytes = OUT_ZST.stat().st_size
    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "prefix": PREFIX,
        "domain": DOMAIN_TITLE,
        "archetypes": len(ARCHETYPES),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "unique_colorless_hex_hashes": len(seen_colorless_hex),
        "unique_colorless_attr_hashes": len(seen_colorless_attr),
        "lint_failures": 0,
        "trademark_leaks": 0,
        "prims_min": min_prims,
        "prims_max": max_prims,
        "bounds": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024.0, 1),
        "categories": dict(sorted(cat_counts.items())),
        "palettes": dict(sorted(pal_counts.items())),
    }


def main() -> None:
    catalog = build_catalog()
    assert len(ARCHETYPES) >= 36, f"Expected >= 36 archetypes, got {len(ARCHETYPES)}"
    assert len(catalog) == TARGET_COUNT, f"Expected {TARGET_COUNT} entries, got {len(catalog)}"

    records: List[Dict[str, Any]] = []
    for idx, item in enumerate(catalog):
        p = _pal(item["palette"])
        renderer = ARCHETYPES[item["archetype"]]
        els = renderer(p, item["cfg"])
        svg_text = svg_doc(f"{item['title']} ({item['archetype']})", els)
        records.append({
            "id": item["id"],
            "title": item["title"],
            "category": item["category"],
            "collection": item["collection"],
            "palette": item["palette"],
            "license": "CC0-1.0",
            "tags": item["tags"],
            "ontology": item["ontology"],
            "svg": svg_text,
        })

    report = write_v3_shard(records)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
