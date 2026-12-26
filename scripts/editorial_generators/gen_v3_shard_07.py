#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 07: Cardiology, Pulmonology & Renal Physiology.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (`fs_ed_cv3_*`) across 40 genuinely distinct geometric archetype renderers:
  - Cardiology & Vascular Physiology (16 archetypes x 25 = 400 icons)
  - Pulmonology & Respiratory Physiology (12 archetypes x 25 = 300 icons)
  - Renal Physiology & Nephrology (12 archetypes x 25 = 300 icons)

Quality gates enforced before writing output:
  - Exact 1,000 icons, prefix `fs_ed_cv3_`, zero ID collisions
  - 0 `svg_kit.lint_svg_str` errors (no <text>, gradients, filters, pure-black strokes)
  - Strict primitive count 8..50 and painted bounds inside [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry hashes
  - 0 trademark leaks via `ingest_common.check_trademark`

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_07.jsonl.zst (zstd -11)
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

GEN_DIR = Path(__file__).resolve().parent
REPO_ROOT = GEN_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(GEN_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
import svg_kit as sk

PREFIX = "fs_ed_cv3_"
SHARD_INDEX = 7
TARGET_COUNT = 1000
DOMAIN_TITLE = "Cardiology, Pulmonology & Renal Physiology"
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_07.jsonl.zst"

P = sk.PALETTES
TISSUE_LIGHT, TISSUE_DARK = sk.TISSUE_HEXES
WHITE = sk.WHITE_LUMEN
HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
PATH_TOKEN_RE = re.compile(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)")


# ---------------------------------------------------------------------------
# Geometry & Drawing Helpers (strictly bounded within [16, 112])
# ---------------------------------------------------------------------------

def _c(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, float(v)))


def _fmt(v: float) -> str:
    return sk.fmt(_c(v, 15.0, 113.0))


def _poly_d(pts: Sequence[Tuple[float, float]], closed: bool = True) -> str:
    if not pts:
        return ""
    cmds = [f"M {_fmt(pts[0][0])} {_fmt(pts[0][1])}"]
    for x, y in pts[1:]:
        cmds.append(f"L {_fmt(x)} {_fmt(y)}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def _circles_d(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rr = max(0.7, min(r, 8.0))
    rs = sk.fmt(rr)
    r2s = sk.fmt(2.0 * rr)
    cmds: List[str] = []
    for cx, cy in centers:
        ccx = _c(cx, 16.0 + rr, 112.0 - rr)
        ccy = _c(cy, 16.0 + rr, 112.0 - rr)
        cmds.append(
            f"M {sk.fmt(ccx - rr)} {sk.fmt(ccy)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def _ellipse_ring_d(cx: float, cy: float, rx: float, ry: float, n: int = 24) -> str:
    pts = [
        (cx + rx * math.cos(2.0 * math.pi * k / n), cy + ry * math.sin(2.0 * math.pi * k / n))
        for k in range(n)
    ]
    return _poly_d(pts, closed=True)


def _rect_ring_d(x: float, y: float, w: float, h: float) -> str:
    return _poly_d([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], closed=True)


def _arrow_els(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.15,
    head: float = 4.0,
    dash: str | None = None,
) -> List[str]:
    ax1, ay1, ax2, ay2 = _c(x1), _c(y1), _c(x2), _c(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1 = (_c(ax2 + head * math.cos(a1)), _c(ay2 + head * math.sin(a1)))
    p2 = (_c(ax2 + head * math.cos(a2)), _c(ay2 + head * math.sin(a2)))
    return [
        sk.line(ax1, ay1, ax2, ay2, stroke=stroke, sw=sw, role="detail", dash=dash),
        sk.polyline([p1, (ax2, ay2), p2], stroke=stroke, sw=sw, role="detail"),
    ]


def _arrow_path(
    x1: float, y1: float, x2: float, y2: float, head: float = 3.8
) -> str:
    ax1, ay1, ax2, ay2 = _c(x1), _c(y1), _c(x2), _c(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    a1 = ang + math.radians(148.0)
    a2 = ang - math.radians(148.0)
    p1x, p1y = _c(ax2 + head * math.cos(a1)), _c(ay2 + head * math.sin(a1))
    p2x, p2y = _c(ax2 + head * math.cos(a2)), _c(ay2 + head * math.sin(a2))
    return (
        f"M {sk.fmt(ax1)} {sk.fmt(ay1)} L {sk.fmt(ax2)} {sk.fmt(ay2)} "
        f"M {sk.fmt(p1x)} {sk.fmt(p1y)} L {sk.fmt(ax2)} {sk.fmt(ay2)} L {sk.fmt(p2x)} {sk.fmt(p2y)}"
    )


def _axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    pal_axis: Dict[str, str],
    *,
    grid_x: int = 4,
    grid_y: int = 4,
    ticks: bool = True,
) -> List[str]:
    """Draw a clean editorial scientific plot frame (zero <text>)."""
    x0, y0, x1, y1 = _c(x0), _c(y0), _c(x1), _c(y1)
    els: List[str] = [
        sk.rect(x0, y0, x1 - x0, y1 - y0, rx=1.5, fill=WHITE, stroke="none"),
    ]
    gcmds: List[str] = []
    for i in range(1, grid_x):
        gx = x0 + (x1 - x0) * i / grid_x
        gcmds.append(f"M {sk.fmt(gx)} {sk.fmt(y0)} L {sk.fmt(gx)} {sk.fmt(y1)}")
    for j in range(1, grid_y):
        gy = y0 + (y1 - y0) * j / grid_y
        gcmds.append(f"M {sk.fmt(x0)} {sk.fmt(gy)} L {sk.fmt(x1)} {sk.fmt(gy)}")
    if gcmds:
        els.append(sk.path(" ".join(gcmds), fill="none", stroke=pal_axis["tint"], sw=0.9, role="detail"))
    # Axes lines (left vertical + bottom horizontal)
    els.append(sk.polyline([(x0, y0), (x0, y1), (x1, y1)], stroke=pal_axis["stroke"], sw=1.35, role="contour"))
    if ticks:
        tcmds: List[str] = []
        for i in range(1, grid_x + 1):
            tx = x0 + (x1 - x0) * i / grid_x
            tcmds.append(f"M {sk.fmt(tx)} {sk.fmt(y1)} L {sk.fmt(tx)} {sk.fmt(min(112.0, y1 + 2.6))}")
        for j in range(0, grid_y):
            ty = y0 + (y1 - y0) * j / grid_y
            tcmds.append(f"M {sk.fmt(max(16.0, x0 - 2.6))} {sk.fmt(ty)} L {sk.fmt(x0)} {sk.fmt(ty)}")
        els.append(sk.path(" ".join(tcmds), fill="none", stroke=pal_axis["stroke"], sw=1.0, role="detail"))
    return els


def _tube_pts_to_ribbon(
    pts: Sequence[Tuple[float, float]], half_w: float
) -> str:
    """Convert a centerline polyline into a closed tubular ribbon path."""
    left: List[Tuple[float, float]] = []
    right: List[Tuple[float, float]] = []
    n = len(pts)
    for i, (px, py) in enumerate(pts):
        if i == 0:
            dx, dy = pts[1][0] - px, pts[1][1] - py
        elif i == n - 1:
            dx, dy = px - pts[i - 1][0], py - pts[i - 1][1]
        else:
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        ln = max(1e-5, math.hypot(dx, dy))
        nx, ny = -dy / ln, dx / ln
        left.append((_c(px + half_w * nx), _c(py + half_w * ny)))
        right.append((_c(px - half_w * nx), _c(py - half_w * ny)))
    return _poly_d(left + list(reversed(right)), closed=True)


# ===========================================================================
# PART A: CARDIOLOGY & VASCULAR PHYSIOLOGY RENDERERS (16 Archetypes)
# ===========================================================================

# 1. Four-Chamber Heart Cross-Section (Cardiac Cycle & Valve Hemodynamics)
def draw_heart_4chamber_cycle(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    phase = cfg.get("phase", "diastole")  # diastole | systole | ivc | ivr | atrial_kick
    lv_scale = float(cfg.get("lv_scale", 1.0))
    rv_scale = float(cfg.get("rv_scale", 1.0))
    av_open = float(cfg.get("av_open", 1.0))
    sl_open = float(cfg.get("sl_open", 0.0))
    wall_t = float(cfg.get("wall_t", 4.5))
    apex_dx = float(cfg.get("apex_dx", 5.0))
    flow_mode = cfg.get("flow_mode", "normal")
    aorta_w = float(cfg.get("aorta_w", 9.0))
    pa_w = float(cfg.get("pa_w", 8.0))

    # Superior vena cava (right side = viewer left, deoxygenated p2)
    els.append(sk.path(
        f"M 34 18 L 34 40 L 44 40 L 44 18 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour",
    ))
    # Ascending aorta & arch (oxygenated p)
    ax0 = 60.0
    els.append(sk.path(
        f"M {sk.fmt(ax0)} 46 C {sk.fmt(ax0)} 28, {sk.fmt(ax0 + 6)} 18, {sk.fmt(ax0 + 18)} 19 "
        f"C {sk.fmt(ax0 + 27)} 20, {sk.fmt(ax0 + 30)} 28, {sk.fmt(ax0 + 30)} 38 "
        f"L {sk.fmt(ax0 + 30 - aorta_w * 0.7)} 38 "
        f"C {sk.fmt(ax0 + 22)} 31, {sk.fmt(ax0 + 20)} 27, {sk.fmt(ax0 + 16)} 27 "
        f"C {sk.fmt(ax0 + 11)} 27, {sk.fmt(ax0 + aorta_w)} 33, {sk.fmt(ax0 + aorta_w)} 46 Z",
        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour",
    ))
    # Pulmonary artery bifurcation (deoxygenated p2)
    els.append(sk.path(
        f"M 49 47 C 49 32, 54 25, 68 25 L 78 25 L 78 {sk.fmt(25 + pa_w * 0.85)} "
        f"L 65 {sk.fmt(25 + pa_w * 0.85)} C 60 {sk.fmt(25 + pa_w * 0.85)}, 57 35, 57 47 Z",
        fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour",
    ))
    # Pulmonary veins entering LA (viewer right)
    els.append(sk.path(
        "M 92 43 L 106 39 L 106 46 L 93 49 Z M 93 52 L 107 52 L 107 58 L 93 58 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail",
    ))

    # Outer myocardial silhouette
    lv_bulge = 96.0 + (lv_scale - 1.0) * 8.0
    rv_bulge = 27.0 - (rv_scale - 1.0) * 6.0
    apex_x = _c(64.0 + apex_dx, 56.0, 74.0)
    apex_y = _c(108.0 + (lv_scale - 1.0) * 3.0, 102.0, 111.0)
    outer_d = (
        f"M 34 38 C {sk.fmt(rv_bulge - 3)} 46, {sk.fmt(rv_bulge)} 74, {sk.fmt(apex_x - 16)} {sk.fmt(apex_y - 8)} "
        f"Q {sk.fmt(apex_x)} {sk.fmt(apex_y + 2)}, {sk.fmt(apex_x + 16)} {sk.fmt(apex_y - 7)} "
        f"C {sk.fmt(lv_bulge + 3)} 82, {sk.fmt(lv_bulge)} 49, 89 40 "
        f"C 80 34, 46 34, 34 38 Z"
    )
    els.append(sk.path(outer_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    # Right Atrium (RA)
    els.append(sk.path(
        "M 35 44 C 31 50, 32 59, 41 61 L 57 60 L 57 45 C 50 41, 39 41, 35 44 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail",
    ))
    # Left Atrium (LA)
    els.append(sk.path(
        "M 67 45 L 86 44 C 93 47, 94 58, 86 61 L 67 60 Z",
        fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail",
    ))
    # Right Ventricle (RV)
    rv_in = _c(rv_bulge + wall_t + 3.0, 32.0, 44.0)
    els.append(sk.path(
        f"M 37 64 L 58 64 L 58 95 C 48 93, {sk.fmt(rv_in)} 82, 37 64 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="detail",
    ))
    # Left Ventricle (LV) — thicker muscular wall
    lv_in = _c(lv_bulge - wall_t - 4.0, 74.0, 91.0)
    els.append(sk.path(
        f"M 67 64 L {sk.fmt(lv_in)} 64 C {sk.fmt(lv_in)} 82, 77 97, 67 99 Z",
        fill=WHITE, stroke=p["stroke"], sw=1.25, role="detail",
    ))
    # Interventricular septum muscular band
    els.append(sk.rect(58.5, 62.5, 8.0, 36.5, rx=3.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Tricuspid & Mitral AV valve leaflets
    av_drop = 5.5 * av_open
    els.append(sk.path(
        f"M 39 62 L 46 {sk.fmt(62 + av_drop)} M 56 62 L 50 {sk.fmt(62 + av_drop)} "
        f"M 68 62 L 74 {sk.fmt(62 + av_drop)} M {sk.fmt(lv_in - 1)} 62 L 79 {sk.fmt(62 + av_drop)}",
        fill="none", stroke=p["stroke"], sw=1.35, role="contour",
    ))
    # Semilunar valves (pulmonic & aortic cusps)
    sl_lift = 4.0 * sl_open
    els.append(sk.path(
        f"M 50 47 Q 53 {sk.fmt(46 - sl_lift)}, 56 47 "
        f"M 61 47 Q 64.5 {sk.fmt(46 - sl_lift)}, 68 47",
        fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.25, role="detail",
    ))

    # Hemodynamic flow arrows
    f_cmds: List[str] = []
    if phase in ("diastole", "atrial_kick"):
        f_cmds.append(_arrow_path(47, 52, 47, 75, 3.3))
        f_cmds.append(_arrow_path(76, 52, 76, 77, 3.3))
    elif phase == "systole":
        f_cmds.append(_arrow_path(49, 80, 53, 38, 3.3))
        f_cmds.append(_arrow_path(75, 84, 65, 34, 3.3))
    elif phase == "ivc":
        f_cmds.append(_arrow_path(42, 76, 51, 76, 2.8))
        f_cmds.append(_arrow_path(82, 78, 72, 78, 2.8))
    else:  # ivr
        f_cmds.append(_arrow_path(51, 76, 42, 76, 2.8))
        f_cmds.append(_arrow_path(72, 78, 82, 78, 2.8))
    if flow_mode == "regurg_mitral":
        f_cmds.append(_arrow_path(76, 74, 79, 50, 3.4))
    elif flow_mode == "regurg_aortic":
        f_cmds.append(_arrow_path(65, 36, 73, 72, 3.4))
    elif flow_mode == "regurg_tricuspid":
        f_cmds.append(_arrow_path(47, 74, 44, 50, 3.4))
    els.append(sk.path(" ".join(f_cmds), fill="none", stroke=p2["stroke"], sw=1.2, role="detail"))

    # Optional cycle indicator bar along bottom-left/right
    if cfg.get("pressure_bar", 0.0) > 0:
        pb = float(cfg["pressure_bar"])
        els.append(sk.rect(18, _c(106 - pb, 70, 102), 4.5, _c(pb, 4, 34), rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    if cfg.get("volume_ring", False):
        els.append(sk.circle(104, 96, 6.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(sk.circle(104, 96, 2.8, fill=p2["base"], stroke="none"))
    return els


# 2. Structural Heart Pathology (Septal Defects, Hypertrophy, Cardiomyopathy, Effusion)
def draw_heart_structural_pathology(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "vsd")
    septum_w = float(cfg.get("septum_w", 7.5))
    lv_wall = float(cfg.get("lv_wall", 6.5))
    dilate = float(cfg.get("dilate", 0.0))
    defect_y = float(cfg.get("defect_y", 72.0))
    defect_h = float(cfg.get("defect_h", 8.0))
    pericardial_gap = float(cfg.get("pericardial_gap", 0.0))

    # Optional pericardial effusion sac (strictly bounded inside [15, 113])
    if pericardial_gap > 0.1:
        g = min(pericardial_gap, 5.5)
        els.append(sk.path(
            f"M {_fmt(28 - g)} 44 C {_fmt(21 - g)} 72, 34 {_fmt(103 + g)}, 64 {_fmt(107 + g)} "
            f"C 94 {_fmt(103 + g)}, {_fmt(106 + g)} 72, {_fmt(98 + g)} 44 "
            f"C 88 30, 40 30, {_fmt(28 - g)} 44 Z",
            fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="detail", dash="3 2",
        ))

    # Great vessels
    els.append(sk.path(
        "M 56 42 C 56 26, 63 18, 74 19 C 83 20, 86 28, 86 38 L 78 38 C 77 30, 74 26, 69 26 C 65 26, 64 32, 64 42 Z",
        fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour",
    ))
    els.append(sk.path(
        "M 45 43 C 45 30, 50 24, 62 24 L 66 24 L 66 31 L 55 31 C 52 31, 52 36, 52 43 Z",
        fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour",
    ))
    if mode == "pda":
        # Patent ductus arteriosus connecting aorta arch and pulmonary artery
        els.append(sk.path(
            "M 62 26 L 70 21 L 72 26 L 64 31 Z",
            fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail",
        ))
    elif mode == "coarctation":
        # Narrowed aortic isthmus pinch
        els.append(sk.path(
            "M 79 27 L 85 27 M 79 33 L 85 33",
            fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.4, role="contour",
        ))

    # Outer heart contour with hypertrophy / dilation geometry
    lx = _c(28.0 - dilate, 20.0, 34.0)
    rx = _c(98.0 + dilate, 90.0, 108.0)
    ay = _c(106.0 + dilate * 0.5, 99.0, 110.0)
    els.append(sk.path(
        f"M {sk.fmt(lx + 4)} 40 C {sk.fmt(lx - 2)} 58, {sk.fmt(lx + 4)} 88, 63 {sk.fmt(ay)} "
        f"C {sk.fmt(rx - 4)} 92, {sk.fmt(rx + 2)} 60, {sk.fmt(rx - 4)} 40 "
        f"C 84 34, 44 34, {sk.fmt(lx + 4)} 40 Z",
        fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour",
    ))

    # Chambers
    sx0 = 62.0 - septum_w * 0.5
    sx1 = 62.0 + septum_w * 0.5
    lv_r_in = _c(rx - lv_wall - 3.0, 74.0, 96.0)
    rv_l_in = _c(lx + 6.5, 28.0, 44.0)

    # RA & LA
    els.append(sk.rect(rv_l_in, 43, max(8.0, sx0 - rv_l_in - 1.0), 16, rx=5.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
    els.append(sk.rect(sx1 + 1.0, 43, max(8.0, lv_r_in - sx1 - 1.0), 16, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    # RV & LV cavities
    els.append(sk.path(
        f"M {sk.fmt(rv_l_in)} 63 L {sk.fmt(sx0 - 1)} 63 L {sk.fmt(sx0 - 1)} 92 "
        f"C {sk.fmt(rv_l_in + 6)} 90, {sk.fmt(rv_l_in)} 78, {sk.fmt(rv_l_in)} 63 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail",
    ))
    els.append(sk.path(
        f"M {sk.fmt(sx1 + 1)} 63 L {sk.fmt(lv_r_in)} 63 "
        f"C {sk.fmt(lv_r_in)} 80, {sk.fmt(sx1 + 12)} 95, {sk.fmt(sx1 + 1)} 96 Z",
        fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail",
    ))
    # Tricuspid & mitral AV valve leaflet cusps + aortic/pulmonic semilunar cusps
    els.append(sk.path(
        f"M {sk.fmt(rv_l_in + 1)} 61 L {sk.fmt(0.5 * (rv_l_in + sx0))} 65 "
        f"M {sk.fmt(sx0 - 2)} 61 L {sk.fmt(0.5 * (rv_l_in + sx0) + 2)} 65 "
        f"M {sk.fmt(sx1 + 2)} 61 L {sk.fmt(0.5 * (sx1 + lv_r_in) - 1)} 65 "
        f"M {sk.fmt(lv_r_in - 1)} 61 L {sk.fmt(0.5 * (sx1 + lv_r_in) + 1)} 65",
        fill="none", stroke=p["stroke"], sw=1.15, role="detail",
    ))
    els.append(sk.path(
        "M 47 41 Q 49.5 39, 52 41 M 57 40 Q 60 38, 63 40",
        fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.05, role="detail",
    ))

    # Pathology-specific structural features
    och = P["muted_ochre"]
    if mode in ("asd", "pfo"):
        els.append(sk.rect(sx0 - 1.5, 48.0, septum_w + 3.0, defect_h * 0.75, rx=2.0, fill=och["tint"], stroke=och["stroke"], sw=1.1, role="detail"))
        els.extend(_arrow_els(sx1 + 6, 51, sx0 - 6, 51, stroke=och["stroke"], sw=1.2, head=3.3))
    elif mode in ("vsd", "tof", "avsd"):
        els.append(sk.rect(sx0 - 1.5, defect_y, septum_w + 3.0, defect_h, rx=2.0, fill=och["tint"], stroke=och["stroke"], sw=1.1, role="detail"))
        if mode == "tof":
            els.extend(_arrow_els(sx0 - 6, defect_y + 4, sx1 + 6, defect_y + 4, stroke=och["stroke"], sw=1.25, head=3.3))
        else:
            els.extend(_arrow_els(sx1 + 6, defect_y + 4, sx0 - 6, defect_y + 4, stroke=och["stroke"], sw=1.25, head=3.3))
        if mode == "avsd":
            els.append(sk.rect(sx0 - 1.5, 53.0, septum_w + 3.0, 9.0, rx=2.0, fill=och["tint"], stroke=och["stroke"], sw=1.0, role="detail"))
    elif mode == "hcm":
        # Asymmetric upper septal bulge obstructing LVOT
        els.append(sk.ellipse(sx1 + 2.5, 69.0, 6.5, 9.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.extend(_arrow_els(74, 82, 66, 58, stroke=och["stroke"], sw=1.2, head=3.2))
    elif mode == "infarct":
        # Transmural fibrotic scar / thinning on LV lateral wall or apex
        ix = float(cfg.get("scar_x", 84.0))
        iy = float(cfg.get("scar_y", 82.0))
        els.append(sk.path(
            f"M {sk.fmt(ix - 5)} {sk.fmt(iy - 7)} L {sk.fmt(ix + 6)} {sk.fmt(iy - 3)} "
            f"L {sk.fmt(ix + 4)} {sk.fmt(iy + 8)} L {sk.fmt(ix - 6)} {sk.fmt(iy + 5)} Z",
            fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.2, role="detail",
        ))
    elif mode == "aneurysm":
        # Apical outpouching with mural thrombus
        els.append(sk.circle(72, 100, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(sk.ellipse(73, 102, 5.2, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "noncompaction":
        # Prominent LV trabeculations
        trab = []
        for ty in (69, 75, 81, 87):
            trab.append(f"M {sk.fmt(lv_r_in)} {ty} L {sk.fmt(lv_r_in - 6.5)} {ty + 2}")
        els.append(sk.path(" ".join(trab), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
    elif mode == "amyloid":
        # Speckled interstitial myocardial infiltration dots
        pts = [(33, 66), (35, 76), (89, 68), (90, 77), (87, 86), (62, 70), (62, 82), (62, 91)]
        els.append(sk.path(_circles_d(pts, 1.5), fill=och["base"], stroke=och["stroke"], sw=0.85, role="detail"))
    return els


# 3. Cardiac Conduction System (SA Node -> AV Node -> His -> Bundle Branches -> Purkinje)
def draw_cardiac_conduction(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    block_site = cfg.get("block_site", "none")  # none | sa | av | his | rbb | lbb | lafb | lpfb
    accessory = cfg.get("accessory", "none")  # none | kent_left | kent_right | avnrt_reentry | flutter_loop
    ectopic = cfg.get("ectopic", None)  # (x, y) or None
    sa_r = float(cfg.get("sa_r", 5.2))
    av_r = float(cfg.get("av_r", 4.5))
    purk_density = int(cfg.get("purk_density", 4))

    # Muted heart background silhouette
    els.append(sk.path(
        "M 36 30 C 24 44, 24 78, 52 103 Q 65 112, 79 102 C 102 84, 105 46, 90 32 "
        "C 78 22, 48 22, 36 30 Z",
        fill=TISSUE_LIGHT, stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour",
    ))
    # Subtle chamber divider lines
    els.append(sk.path(
        "M 32 57 L 95 57 M 63 34 L 63 102",
        fill="none", stroke=TISSUE_DARK, sw=1.2, role="detail",
    ))

    # Internodal tracts (anterior, middle, posterior) + Bachmann's bundle to LA
    els.append(sk.path(
        "M 42 39 C 48 37, 56 44, 59 54 "
        "M 42 41 C 46 47, 52 51, 58 55 "
        "M 40 42 C 37 51, 47 58, 58 57 "
        "M 44 38 C 58 32, 74 34, 84 42",
        fill="none", stroke=p["base"], sw=1.2, role="detail",
    ))

    # Bundle of His + Right & Left Bundle Branches
    his_dash = "3 2" if block_site == "his" else None
    rbb_dash = "3 2" if block_site == "rbb" else None
    lbb_dash = "3 2" if block_site == "lbb" else None
    els.append(sk.line(60, 58, 63, 68, stroke=p["stroke"], sw=1.55, role="contour", dash=his_dash))
    # Right bundle branch (down septum to RV apex & free wall)
    els.append(sk.path(
        "M 62 68 C 59 80, 56 91, 48 94 C 40 94, 34 84, 33 70",
        fill="none", stroke=p["stroke"], sw=1.45, role="contour", dash=rbb_dash,
    ))
    # Left bundle branch splitting into anterior and posterior fascicles
    els.append(sk.path(
        "M 64 68 C 68 79, 73 91, 82 93 C 91 91, 95 80, 95 66",
        fill="none", stroke=p["stroke"], sw=1.45, role="contour", dash=lbb_dash,
    ))
    els.append(sk.path(
        "M 66 72 C 74 73, 84 74, 92 70",
        fill="none", stroke=p["base"], sw=1.2, role="detail",
        dash="3 2" if block_site == "lafb" else None,
    ))
    els.append(sk.path(
        "M 67 78 C 75 84, 82 88, 89 86",
        fill="none", stroke=p["base"], sw=1.2, role="detail",
        dash="3 2" if block_site == "lpfb" else None,
    ))

    # Purkinje subendocardial arborization twigs (batched)
    twigs: List[str] = []
    for k in range(purk_density):
        u = k / max(1, purk_density - 1)
        ry = 71 + u * 18
        rx = 33 + u * 6
        twigs.append(f"M {sk.fmt(rx)} {sk.fmt(ry)} L {sk.fmt(rx - 4.5)} {sk.fmt(ry - 2.5)}")
        ly = 68 + u * 20
        lx = 95 - u * 4
        twigs.append(f"M {sk.fmt(lx)} {sk.fmt(ly)} L {sk.fmt(lx + 4.5)} {sk.fmt(ly - 2.5)}")
    els.append(sk.path(" ".join(twigs), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    # SA Node & AV Node markers
    els.append(sk.circle(41, 40, sa_r, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(sk.circle(41, 40, sa_r * 0.42, fill=WHITE, stroke="none"))
    els.append(sk.circle(60, 56, av_r, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(sk.circle(60, 56, av_r * 0.42, fill=WHITE, stroke="none"))

    # Block X-bar or Reentry / Accessory pathway overlay
    blk_coords = {
        "sa": (41, 40),
        "av": (60, 56),
        "his": (61.5, 63),
        "rbb": (57, 81),
        "lbb": (70, 81),
        "lafb": (80, 73),
        "lpfb": (79, 85),
    }
    if block_site in blk_coords:
        bx, by = blk_coords[block_site]
        els.append(sk.path(
            f"M {sk.fmt(bx - 4.5)} {sk.fmt(by - 4.5)} L {sk.fmt(bx + 4.5)} {sk.fmt(by + 4.5)} "
            f"M {sk.fmt(bx + 4.5)} {sk.fmt(by - 4.5)} L {sk.fmt(bx - 4.5)} {sk.fmt(by + 4.5)}",
            fill="none", stroke=p2["stroke"], sw=1.55, role="contour",
        ))
    if accessory == "kent_left":
        els.append(sk.path("M 88 47 Q 98 57, 90 67", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        els.extend(_arrow_els(93, 52, 92, 63, stroke=p2["stroke"], sw=1.1, head=3.0))
    elif accessory == "kent_right":
        els.append(sk.path("M 36 48 Q 27 57, 34 67", fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        els.extend(_arrow_els(31, 52, 32, 63, stroke=p2["stroke"], sw=1.1, head=3.0))
    elif accessory == "avnrt_reentry":
        els.append(sk.ellipse(60, 56, 8.5, 6.0, fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.extend(_arrow_els(66, 52, 68, 57, stroke=p2["stroke"], sw=1.05, head=2.8))
    elif accessory == "flutter_loop":
        els.append(sk.ellipse(47, 48, 10.5, 8.0, fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        els.extend(_arrow_els(47, 40, 54, 42, stroke=p2["stroke"], sw=1.05, head=2.8))
    if ectopic:
        ex, ey = ectopic
        els.append(sk.circle(ex, ey, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
        els.append(sk.circle(ex, ey, 7.2, fill="none", stroke=p2["shade"], sw=1.0, role="detail"))
    return els


# 4. ECG Rhythm Strip (Normal Sinus, AFib, AFlutter, VT, VF, AV Blocks, Pacing)
def draw_ecg_rhythm_strip(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "nsr")
    n_beats = int(cfg.get("n_beats", 3))
    qrs_h = float(cfg.get("qrs_h", 26.0))
    p_h = float(cfg.get("p_h", 5.0))
    t_h = float(cfg.get("t_h", 8.5))
    pr_frac = float(cfg.get("pr_frac", 0.22))
    qrs_w = float(cfg.get("qrs_w", 0.10))
    y_base = float(cfg.get("y_base", 72.0))

    # Clinical ECG grid card
    x0, y0, x1, y1 = 17.0, 26.0, 111.0, 102.0
    els.append(sk.rect(x0, y0, x1 - x0, y1 - y0, rx=3.5, fill=WHITE, stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    # Minor + major ECG paper grid batched in 2 paths
    minor_cmds: List[str] = []
    for gx in range(22, 110, 6):
        minor_cmds.append(f"M {gx} 27 L {gx} 101")
    for gy in range(32, 100, 6):
        minor_cmds.append(f"M 18 {gy} L 110 {gy}")
    els.append(sk.path(" ".join(minor_cmds), fill="none", stroke=p2["tint"], sw=0.75, role="detail"))
    major_cmds: List[str] = []
    for gx in (35, 53, 71, 89):
        major_cmds.append(f"M {gx} 27 L {gx} 101")
    for gy in (44, 62, 80):
        major_cmds.append(f"M 18 {gy} L 110 {gy}")
    els.append(sk.path(" ".join(major_cmds), fill="none", stroke=p2["base"], sw=0.85, role="detail"))
    # Isoelectric baseline dashed
    els.append(sk.line(18, y_base, 110, y_base, stroke=P["lab_graphite"]["base"], sw=0.9, role="detail", dash="2 2"))

    # Generate rhythm waveform samples
    pts: List[Tuple[float, float]] = []
    xs_span = 88.0
    x_start = 20.0
    if mode == "afib":
        n_samp = 72
        r_locs = cfg.get("r_locs", [0.16, 0.44, 0.62, 0.87])
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            y = y_base + 2.2 * math.sin(u * 48.0) + 1.3 * math.cos(u * 77.0)
            for rl in r_locs:
                du = u - rl
                if abs(du) < 0.03:
                    y -= qrs_h * math.exp(-((du / 0.011) ** 2))
                elif 0.03 <= du < 0.06:
                    y += 5.0 * math.exp(-(((du - 0.04) / 0.012) ** 2))
                elif 0.07 <= du < 0.14:
                    y -= t_h * 0.7 * math.exp(-(((du - 0.105) / 0.025) ** 2))
            pts.append((_c(x), _c(y, 29.0, 99.0)))
    elif mode == "aflutter":
        n_samp = 76
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            # Sawtooth flutter F-waves
            saw = ((u * 9.0) % 1.0)
            y = y_base - 6.5 * (1.0 - saw) + 2.5
            for rl in (0.28, 0.72):
                du = u - rl
                if abs(du) < 0.028:
                    y = y_base - qrs_h * math.exp(-((du / 0.011) ** 2))
            pts.append((_c(x), _c(y, 29.0, 99.0)))
    elif mode == "vt":
        n_samp = 72
        cyc = float(cfg.get("cycles", 5.0))
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            ph = 2.0 * math.pi * cyc * u
            y = y_base - qrs_h * 0.75 * math.sin(ph) - 6.0 * math.sin(2.0 * ph)
            pts.append((_c(x), _c(y, 29.0, 99.0)))
    elif mode == "torsades":
        n_samp = 84
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            env = 0.25 + 0.75 * abs(math.sin(math.pi * 2.2 * u + 0.3))
            y = y_base - 22.0 * env * math.sin(2.0 * math.pi * 9.5 * u)
            pts.append((_c(x), _c(y, 29.0, 99.0)))
    elif mode == "vfib":
        n_samp = 84
        seed = float(cfg.get("seed", 1.0))
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            y = y_base + 11.0 * math.sin(u * 37.0 + seed) + 7.0 * math.cos(u * 61.0 + 2 * seed) + 5.0 * math.sin(u * 93.0)
            pts.append((_c(x), _c(y, 30.0, 98.0)))
    elif mode == "asystole":
        n_samp = 48
        for i in range(n_samp + 1):
            u = i / n_samp
            x = x_start + u * xs_span
            y = y_base + 0.9 * math.sin(u * 14.0)
            pts.append((_c(x), _c(y, 30.0, 98.0)))
    else:
        # Beat-by-beat structured P-QRS-T (supports nsr, brady, tachy, avb1, avb2_m1, avb2_m2, avb3, pvc, paced, bigeminy)
        bw = xs_span / max(1, n_beats)
        for b in range(n_beats):
            bx = x_start + b * bw
            is_pvc = (mode == "pvc" and b == n_beats - 1) or (mode == "bigeminy" and b % 2 == 1)
            dropped_qrs = (mode == "avb2_m2" and b == 1) or (mode == "avb2_m1" and b == n_beats - 1)
            pr_b = pr_frac + (0.07 * b if mode == "avb2_m1" else 0.0)
            # P wave (omitted in PVC)
            if not is_pvc and p_h > 0:
                pts.extend([
                    (bx + 0.02 * bw, y_base),
                    (bx + 0.08 * bw, y_base - p_h),
                    (bx + 0.14 * bw, y_base),
                ])
            if mode == "paced":
                # Sharp vertical ventricular pacing spike
                sp_x = bx + pr_b * bw
                pts.extend([(sp_x, y_base), (sp_x + 0.5, y_base - 14.0), (sp_x + 1.0, y_base + 6.0)])
            if not dropped_qrs:
                qx = bx + pr_b * bw
                if is_pvc:
                    # Wide bizarre discordant QRS
                    pts.extend([
                        (qx, y_base),
                        (qx + 0.08 * bw, y_base - qrs_h * 0.95),
                        (qx + 0.24 * bw, y_base + 14.0),
                        (qx + 0.36 * bw, y_base + 9.0),
                        (qx + 0.52 * bw, y_base),
                    ])
                else:
                    pts.extend([
                        (qx, y_base),
                        (qx + qrs_w * 0.25 * bw, y_base + 4.5),
                        (qx + qrs_w * 0.55 * bw, y_base - qrs_h),
                        (qx + qrs_w * 0.85 * bw, y_base + 7.5),
                        (qx + qrs_w * 1.15 * bw, y_base),
                        (qx + (qrs_w + 0.14) * bw, y_base),
                        (qx + (qrs_w + 0.25) * bw, y_base - t_h),
                        (qx + (qrs_w + 0.38) * bw, y_base),
                    ])
            else:
                pts.append((bx + 0.85 * bw, y_base))
        pts.append((x_start + xs_span, y_base))
        if mode == "avb3":
            # Dissociated independent atrial P-wave markers above strip
            p_marks = [(x_start + xs_span * f, y0 + 10.0) for f in (0.12, 0.34, 0.56, 0.78)]
            els.append(sk.path(_circles_d(p_marks, 2.2), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    els.append(sk.path(_poly_d(pts, closed=False), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Standard clinical 1 mV ECG square calibration pulse & lead strip border marks
    els.append(sk.path(
        f"M 18 {sk.fmt(y_base)} L 19.5 {sk.fmt(y_base)} L 19.5 {sk.fmt(y_base - 12)} L 22.5 {sk.fmt(y_base - 12)} L 22.5 {sk.fmt(y_base)}",
        fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.05, role="detail",
    ))
    els.append(sk.line(22, 22, 46, 22, stroke=p["base"], sw=1.35, role="detail"))
    els.append(sk.circle(106, 22, 2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))

    # Interval caliper bracket at bottom or top if specified
    if cfg.get("caliper"):
        cx0, cx1, cy = cfg["caliper"]
        els.append(sk.path(
            f"M {sk.fmt(cx0)} {sk.fmt(cy - 3)} L {sk.fmt(cx0)} {sk.fmt(cy)} "
            f"L {sk.fmt(cx1)} {sk.fmt(cy)} L {sk.fmt(cx1)} {sk.fmt(cy - 3)}",
            fill="none", stroke=p2["stroke"], sw=1.15, role="detail",
        ))
    return els


# 5. ECG Ischemia & Single-Complex Morphology (STEMI, LBBB, RBBB, Long QT, Brugada, HyperK)
def draw_ecg_ischemia_morphology(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st_elev = float(cfg.get("st_elev", 0.0))  # positive = elevation (up), negative = depression (down)
    st_shape = cfg.get("st_shape", "flat")  # flat | convex | concave | coved | downsloping
    q_depth = float(cfg.get("q_depth", 4.0))
    r_height = float(cfg.get("r_height", 30.0))
    s_depth = float(cfg.get("s_depth", 7.0))
    qrs_notch = cfg.get("qrs_notch", "none")  # none | lbbb | rbbb | delta | osborn
    t_amp = float(cfg.get("t_amp", 12.0))  # negative = inverted
    t_biphasic = bool(cfg.get("t_biphasic", False))
    qt_stretch = float(cfg.get("qt_stretch", 0.0))
    u_wave = float(cfg.get("u_wave", 0.0))
    p_amp = float(cfg.get("p_amp", 6.0))
    y0_iso = 68.0

    # Background axes / grid
    els.extend(_axes_frame(18, 22, 110, 104, P["lab_graphite"], grid_x=6, grid_y=5, ticks=False))
    # Isoelectric dashed line
    els.append(sk.line(19, y0_iso, 109, y0_iso, stroke=P["lab_graphite"]["base"], sw=0.95, role="detail", dash="3 2"))

    # Build detailed single P-QRS-ST-T-U complex
    pts: List[Tuple[float, float]] = [(20, y0_iso), (26, y0_iso)]
    # P-wave
    if p_amp > 0:
        pts.extend([(29, y0_iso - p_amp * 0.7), (32, y0_iso - p_amp), (35, y0_iso - p_amp * 0.6), (38, y0_iso)])
    pts.append((44, y0_iso))

    # QRS complex
    if qrs_notch == "delta":
        # WPW slurred upstroke delta wave
        pts.extend([(46, y0_iso - 5), (49, y0_iso - 11), (53, y0_iso - r_height), (57, y0_iso + s_depth), (60, y0_iso)])
    elif qrs_notch == "lbbb":
        # Broad notched monophasic R (M-shaped)
        pts.extend([
            (46, y0_iso - r_height * 0.75), (50, y0_iso - r_height * 0.95),
            (54, y0_iso - r_height * 0.72), (58, y0_iso - r_height * 0.92),
            (63, y0_iso - st_elev),
        ])
    elif qrs_notch == "rbbb":
        # rSR' rabbit-ear pattern
        pts.extend([
            (46, y0_iso - 12), (49, y0_iso + 10), (53, y0_iso - r_height * 0.95),
            (58, y0_iso + 6), (62, y0_iso - st_elev),
        ])
    else:
        pts.append((47, y0_iso + q_depth))
        pts.append((51, y0_iso - r_height))
        if qrs_notch == "osborn":
            pts.extend([(54, y0_iso - 10), (57, y0_iso - 14), (60, y0_iso - 3)])
        else:
            pts.append((55, y0_iso + s_depth))
            pts.append((59, y0_iso - st_elev))

    # ST segment + T wave
    st_end_x = _c(73.0 + qt_stretch, 65.0, 86.0)
    t_peak_x = _c(st_end_x + 9.0, 74.0, 96.0)
    t_end_x = _c(t_peak_x + 9.0, 84.0, 105.0)
    j_x, j_y = pts[-1]
    if st_shape == "convex":
        # Tombstone STEMI
        pts.extend([
            ((j_x + st_end_x) * 0.5, _c(j_y - 6.0, 26, 98)),
            (st_end_x, _c(y0_iso - st_elev - 3.0, 26, 98)),
        ])
    elif st_shape == "concave":
        # Pericarditis / early repol scooped ST
        pts.extend([
            ((j_x + st_end_x) * 0.5, _c(y0_iso - st_elev * 0.55, 26, 98)),
            (st_end_x, _c(y0_iso - st_elev * 0.9, 26, 98)),
        ])
    elif st_shape == "coved":
        # Brugada type-1 coved ST descending into inverted T
        pts.extend([
            (j_x + 4, _c(y0_iso - st_elev - 3.0, 26, 98)),
            (st_end_x, _c(y0_iso - st_elev * 0.25, 26, 98)),
        ])
    elif st_shape == "downsloping":
        pts.extend([
            ((j_x + st_end_x) * 0.5, _c(y0_iso - st_elev * 0.8, 26, 98)),
            (st_end_x, _c(y0_iso - st_elev * 1.25, 26, 98)),
        ])
    else:
        pts.append((st_end_x, _c(y0_iso - st_elev, 26, 98)))

    if t_biphasic:
        pts.extend([
            (st_end_x + 4.5, _c(y0_iso - 9.0, 26, 98)),
            (t_peak_x + 2.0, _c(y0_iso + 12.0, 26, 98)),
            (t_end_x, y0_iso),
        ])
    else:
        pts.extend([
            (t_peak_x, _c(y0_iso - t_amp, 26, 98)),
            (t_end_x, y0_iso),
        ])

    if u_wave > 0.5:
        ux = _c(t_end_x + 3.5, 92, 106)
        pts.extend([(ux, y0_iso - u_wave), (_c(ux + 3.5, 95, 108), y0_iso)])
    pts.append((108.5, y0_iso))

    # Highlight ST-deviation shaded polygon when |st_elev| >= 3
    if abs(st_elev) >= 3.0:
        st_poly = [(j_x, y0_iso), (j_x, j_y), (st_end_x, _c(y0_iso - st_elev, 26, 98)), (st_end_x, y0_iso)]
        els.append(sk.polygon(st_poly, fill=p2["tint"], stroke="none"))
        # J-point vertical measurement arrow
        els.extend(_arrow_els(j_x, y0_iso, j_x, j_y, stroke=p2["stroke"], sw=1.1, head=3.0))

    els.append(sk.path(_poly_d(pts, closed=False), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    # Standard 1 mV ECG square calibration pulse & R-peak / J-point clinical landmark markers
    els.append(sk.path(
        f"M 19 {sk.fmt(y0_iso)} L 20.5 {sk.fmt(y0_iso)} L 20.5 {sk.fmt(y0_iso - 11)} L 23.5 {sk.fmt(y0_iso - 11)} L 23.5 {sk.fmt(y0_iso)}",
        fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.05, role="detail",
    ))
    els.append(sk.line(44, y0_iso + 15, t_end_x, y0_iso + 15, stroke=p2["shade"], sw=0.95, role="detail", dash="2 2"))
    # J-point dot
    els.append(sk.circle(j_x, j_y, 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    return els


# 6. Cardiomyocyte Action Potential (Phases 0-4, Nodal vs Ventricular, Ion Currents)
def draw_cardiomyocyte_ap(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ap_type = cfg.get("ap_type", "ventricular")  # ventricular | nodal | atrial | purkinje
    apd_shift = float(cfg.get("apd_shift", 0.0))
    upstroke_dx = float(cfg.get("upstroke_dx", 2.0))
    notch_depth = float(cfg.get("notch_depth", 5.5))
    plateau_y = float(cfg.get("plateau_y", 38.0))
    afterdepol = cfg.get("afterdepol", "none")  # none | ead | dad
    compare_ghost = bool(cfg.get("compare_ghost", True))
    current_arrow = cfg.get("current_arrow", "none")  # none | ina | ical | ikr | ifunny

    els.extend(_axes_frame(20, 20, 108, 102, P["lab_graphite"], grid_x=4, grid_y=4, ticks=True))
    # 0 mV reference dashed line
    els.append(sk.line(21, 44, 107, 44, stroke=P["lab_graphite"]["base"], sw=0.9, role="detail", dash="3 2"))

    # Optional baseline normal reference ghost trace
    if compare_ghost and ap_type == "ventricular":
        ghost = [(22, 92), (34, 92), (36, 32), (40, 38), (62, 41), (74, 62), (82, 92), (105, 92)]
        els.append(sk.path(_poly_d(ghost, closed=False), fill="none", stroke=P["lab_graphite"]["base"], sw=1.1, role="detail", dash="3 2"))

    if ap_type == "nodal":
        # SA/AV nodal pacemaker spontaneous Phase 4 funny-current slope
        slope_s = float(cfg.get("slope_s", 1.0))
        t1 = _c(46.0 - (slope_s - 1.0) * 8.0, 34.0, 58.0)
        pts = [
            (22, 86), (t1 - 4, 72), (t1 + 4, 38), (t1 + 11, 35), (t1 + 19, 58), (t1 + 26, 86),
            (_c(t1 + 44, 72, 102), 70), (_c(t1 + 52, 80, 106), 38),
        ]
        # Threshold dashed line (-40 mV)
        els.append(sk.line(21, 70, 107, 70, stroke=p2["base"], sw=0.95, role="detail", dash="2 2"))
    elif ap_type == "atrial":
        # Shorter triangular atrial AP without flat plateau
        pts = [
            (22, 91), (34, 91), (34 + upstroke_dx, 32), (40, 42),
            (_c(54 + apd_shift, 44, 72), 62), (_c(68 + apd_shift, 56, 88), 91), (105, 91),
        ]
    else:
        # Ventricular / Purkinje AP with Phases 0, 1, 2, 3, 4
        x_up = 34.0
        x_p0 = _c(x_up + upstroke_dx, 35.0, 44.0)
        x_p2 = _c(64.0 + apd_shift, 50.0, 82.0)
        x_p3 = _c(x_p2 + 16.0, 66.0, 96.0)
        pts = [
            (22, 92), (x_up, 92),
            (x_p0, 30),
            (x_p0 + 3.5, _c(30 + notch_depth, 32, 46)),
            (x_p0 + 7.5, _c(plateau_y, 32, 52)),
            (x_p2, _c(plateau_y + 4.0, 36, 58)),
        ]
        if afterdepol == "ead":
            pts.extend([(x_p2 + 6, plateau_y + 18), (x_p2 + 11, plateau_y + 7), (x_p2 + 16, plateau_y + 24), (x_p3 + 6, 92)])
        else:
            pts.extend([(x_p2 + 9, 64), (x_p3, 92)])
        if afterdepol == "dad":
            pts.extend([(x_p3 + 5, 76), (x_p3 + 10, 92)])
        pts.append((106, 92))

    # Subtle shaded fill under curve
    fill_pts = [(pts[0][0], 101.0)] + pts + [(pts[-1][0], 101.0)]
    els.append(sk.polygon(fill_pts, fill=p["tint"], stroke="none"))
    els.append(sk.path(_poly_d(pts, closed=False), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Phase inflection node dots
    node_pts = [pts[2], pts[min(4, len(pts) - 1)], pts[min(5, len(pts) - 1)]]
    els.append(sk.path(_circles_d(node_pts, 2.2), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # Ion current directional cue arrows
    if current_arrow == "ina":
        els.extend(_arrow_els(35, 80, 35, 42, stroke=p2["stroke"], sw=1.25, head=3.5))
    elif current_arrow == "ical":
        els.extend(_arrow_els(54, 24, 54, 36, stroke=p2["stroke"], sw=1.25, head=3.5))
    elif current_arrow == "ikr":
        els.extend(_arrow_els(76, 68, 76, 52, stroke=p2["stroke"], sw=1.25, head=3.5))
    elif current_arrow == "ifunny":
        els.extend(_arrow_els(26, 86, 40, 74, stroke=p2["stroke"], sw=1.25, head=3.5))
    return els


# 7. T-Tubule & SR Dyad (Ca2+-Induced Ca2+ Release — Cav1.2, RyR2, SERCA2a, NCX)
def draw_ttubule_cicr(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ca_spark = float(cfg.get("ca_spark", 1.0))  # 0.3..1.6
    ryr_open = bool(cfg.get("ryr_open", True))
    serca_active = bool(cfg.get("serca_active", True))
    tt_depth = float(cfg.get("tt_depth", 58.0))
    dyad_gap = float(cfg.get("dyad_gap", 9.0))
    ncx_mode = cfg.get("ncx_mode", "forward")  # forward | reverse | blocked
    pln_phos = bool(cfg.get("pln_phos", False))

    # Sarcolemma + invaginated T-tubule U-shaped membrane
    tt_x0, tt_x1 = 46.0, 62.0
    tt_bot = _c(tt_depth, 48.0, 70.0)
    # Extracellular T-tubule lumen fill
    els.append(sk.path(
        f"M 18 18 L 110 18 L 110 28 L {sk.fmt(tt_x1)} 28 L {sk.fmt(tt_x1)} {sk.fmt(tt_bot)} "
        f"Q 54 {sk.fmt(tt_bot + 7)}, {sk.fmt(tt_x0)} {sk.fmt(tt_bot)} L {sk.fmt(tt_x0)} 28 L 18 28 Z",
        fill=p["tint"], stroke="none",
    ))
    # Sarcolemma double-line contour
    els.append(sk.path(
        f"M 18 28 L {sk.fmt(tt_x0)} 28 L {sk.fmt(tt_x0)} {sk.fmt(tt_bot)} "
        f"Q 54 {sk.fmt(tt_bot + 7)}, {sk.fmt(tt_x1)} {sk.fmt(tt_bot)} L {sk.fmt(tt_x1)} 28 L 110 28",
        fill="none", stroke=p["stroke"], sw=1.5, role="contour",
    ))
    els.append(sk.path(
        f"M 18 32 L {sk.fmt(tt_x0 - 4)} 32 L {sk.fmt(tt_x0 - 4)} {sk.fmt(tt_bot + 1)} "
        f"Q 54 {sk.fmt(tt_bot + 11)}, {sk.fmt(tt_x1 + 4)} {sk.fmt(tt_bot + 1)} L {sk.fmt(tt_x1 + 4)} 32 L 110 32",
        fill="none", stroke=p["base"], sw=1.1, role="detail",
    ))

    # Junctional Sarcoplasmic Reticulum (jSR) cisternae across dyadic cleft
    sr_y = _c(tt_bot + 10.0 + dyad_gap, 68.0, 84.0)
    els.append(sk.path(
        f"M 26 {sk.fmt(sr_y + 12)} C 24 {sk.fmt(sr_y)}, 38 {sk.fmt(sr_y - 4)}, 54 {sk.fmt(sr_y - 3)} "
        f"C 72 {sk.fmt(sr_y - 4)}, 92 {sk.fmt(sr_y)}, 96 {sk.fmt(sr_y + 12)} "
        f"C 98 {sk.fmt(sr_y + 24)}, 78 {sk.fmt(sr_y + 26)}, 58 {sk.fmt(sr_y + 24)} "
        f"C 36 {sk.fmt(sr_y + 26)}, 24 {sk.fmt(sr_y + 22)}, 26 {sk.fmt(sr_y + 12)} Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour",
    ))

    # Cav1.2 L-type Ca2+ channel embedded in T-tubule wall
    els.append(sk.rect(50, tt_bot + 1, 8, 7.5, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    # RyR2 homotetramer release channel on jSR membrane
    ryr_col = P["muted_ochre"] if ryr_open else P["lab_graphite"]
    els.append(sk.rect(47, sr_y - 6.5, 14, 7.0, rx=2.2, fill=ryr_col["base"], stroke=ryr_col["stroke"], sw=1.2, role="contour"))
    els.append(sk.line(54, sr_y - 6.5, 54, sr_y + 0.5, stroke=WHITE, sw=1.2, role="detail"))

    # SERCA2a Ca2+-ATPase pump on longitudinal SR
    els.append(sk.ellipse(84, sr_y - 1.5, 6.0, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    if pln_phos:
        # Phosphorylated phospholamban dissociated P-dot
        els.append(sk.circle(94, sr_y - 8.5, 2.8, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.0, role="detail"))

    # NCX (Na+/Ca2+ exchanger) on surface sarcolemma
    els.append(sk.rect(86, 25, 11, 9, rx=3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
    if ncx_mode == "forward":
        els.extend(_arrow_els(91, 38, 91, 20, stroke=p2["stroke"], sw=1.1, head=3.0))
    elif ncx_mode == "reverse":
        els.extend(_arrow_els(91, 20, 91, 38, stroke=p2["stroke"], sw=1.1, head=3.0))

    # Ca2+ ions & spark plume in dyadic cleft & SR lumen
    n_dots = max(4, min(14, int(round(7 * ca_spark))))
    ca_pts: List[Tuple[float, float]] = []
    for k in range(n_dots):
        ang = -math.pi * 0.85 + (math.pi * 0.7) * k / max(1, n_dots - 1)
        rad = 6.0 + (k % 3) * 3.8 * ca_spark
        ca_pts.append((54 + rad * math.cos(ang), sr_y - 8.0 + rad * 0.45 * math.sin(ang)))
    # Calsequestrin-bound Ca2+ inside SR lumen
    sr_pts = [(38, sr_y + 12), (48, sr_y + 14), (58, sr_y + 11), (69, sr_y + 14), (79, sr_y + 12)]
    els.append(sk.path(_circles_d(ca_pts + sr_pts, 1.8), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.85, role="detail"))

    # Trigger Ca2+ entry arrow + RyR2 release flux + SERCA reuptake arrow
    els.extend(_arrow_els(54, tt_bot - 9, 54, tt_bot + 10, stroke=p["stroke"], sw=1.2, head=3.2))
    if ryr_open:
        els.extend(_arrow_els(54, sr_y + 8, 54, sr_y - 10, stroke=P["muted_ochre"]["stroke"], sw=1.25, head=3.2))
    if serca_active:
        els.extend(_arrow_els(84, sr_y - 14, 84, sr_y + 6, stroke=p["stroke"], sw=1.15, head=3.0))
    return els


# 8. Cardiac Sarcomere (Z-Disc, Actin, Myosin Cross-Bridges, Titin, M-Line)
def draw_sarcomere_crossbridge(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    contraction = float(cfg.get("contraction", 0.35))  # 0.0 (stretched) .. 0.85 (contracted)
    head_angle = float(cfg.get("head_angle", 45.0))  # cross-bridge lever angle deg
    n_rows = int(cfg.get("n_rows", 3))  # 2 or 3 thick filaments
    show_titin = bool(cfg.get("show_titin", True))
    ca_bound = bool(cfg.get("ca_bound", False))
    z_zig = float(cfg.get("z_zig", 2.2))

    # Z-discs move inward with contraction
    z_left = _c(20.0 + contraction * 14.0, 18.0, 36.0)
    z_right = _c(108.0 - contraction * 14.0, 92.0, 110.0)
    y_top, y_bot = 28.0, 100.0

    # Background A-band shading
    els.append(sk.rect(40, y_top, 48, y_bot - y_top, rx=2.0, fill=p["tint"], stroke="none"))
    # M-line center vertical band
    els.append(sk.line(64, y_top, 64, y_bot, stroke=p["shade"], sw=1.5, role="contour"))
    els.append(sk.line(61.5, y_top + 4, 61.5, y_bot - 4, stroke=p["base"], sw=0.9, role="detail"))
    els.append(sk.line(66.5, y_top + 4, 66.5, y_bot - 4, stroke=p["base"], sw=0.9, role="detail"))

    # Zig-zag Z-discs (alpha-actinin lattice)
    for zx in (z_left, z_right):
        zpts = []
        steps = 10
        for i in range(steps + 1):
            yy = y_top + (y_bot - y_top) * i / steps
            xx = zx + (z_zig if i % 2 == 0 else -z_zig)
            zpts.append((xx, yy))
        els.append(sk.path(_poly_d(zpts, closed=False), fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.6, role="contour"))

    # Thin actin filaments projecting inward from Z-discs
    actin_len = 29.0
    actin_ys = [34.0, 54.0, 74.0, 94.0] if n_rows == 3 else [38.0, 64.0, 90.0]
    actin_cmds: List[str] = []
    ca_dots: List[Tuple[float, float]] = []
    for ay in actin_ys:
        lx_end = min(61.5, z_left + actin_len)
        rx_start = max(66.5, z_right - actin_len)
        actin_cmds.append(f"M {sk.fmt(z_left)} {sk.fmt(ay)} L {sk.fmt(lx_end)} {sk.fmt(ay)}")
        actin_cmds.append(f"M {sk.fmt(z_right)} {sk.fmt(ay)} L {sk.fmt(rx_start)} {sk.fmt(ay)}")
        if ca_bound:
            ca_dots.append(((z_left + lx_end) * 0.5, ay))
            ca_dots.append(((z_right + rx_start) * 0.5, ay))
    els.append(sk.path(" ".join(actin_cmds), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))

    # Thick myosin filaments + angled cross-bridge heads
    myo_ys = [44.0, 64.0, 84.0] if n_rows == 3 else [51.0, 77.0]
    rad_a = math.radians(head_angle)
    xb_cmds: List[str] = []
    titin_cmds: List[str] = []
    for my in myo_ys:
        els.append(sk.rect(41, my - 2.3, 46, 4.6, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Cross-bridge heads (4 pairs left, 4 pairs right)
        for hx in (44, 49, 54, 59):
            dx = -4.2 * math.cos(rad_a)
            dy = 4.6 * math.sin(rad_a)
            xb_cmds.append(f"M {hx} {sk.fmt(my - 2.2)} L {sk.fmt(hx + dx)} {sk.fmt(my - 2.2 - dy)}")
            xb_cmds.append(f"M {hx} {sk.fmt(my + 2.2)} L {sk.fmt(hx + dx)} {sk.fmt(my + 2.2 + dy)}")
        for hx in (69, 74, 79, 84):
            dx = 4.2 * math.cos(rad_a)
            dy = 4.6 * math.sin(rad_a)
            xb_cmds.append(f"M {hx} {sk.fmt(my - 2.2)} L {sk.fmt(hx + dx)} {sk.fmt(my - 2.2 - dy)}")
            xb_cmds.append(f"M {hx} {sk.fmt(my + 2.2)} L {sk.fmt(hx + dx)} {sk.fmt(my + 2.2 + dy)}")
        if show_titin:
            # Elastic spring connecting Z-disc to thick filament tips
            for sx0, sx1 in ((z_left + 1.5, 41.0), (87.0, z_right - 1.5)):
                if sx1 - sx0 > 3.5:
                    sp = []
                    for k in range(6):
                        ux = sx0 + (sx1 - sx0) * k / 5.0
                        uy = my + (2.0 if k % 2 == 1 else -2.0) * (0.0 if k in (0, 5) else 1.0)
                        sp.append((ux, uy))
                    titin_cmds.append(_poly_d(sp, closed=False))
    els.append(sk.path(" ".join(xb_cmds), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
    if titin_cmds:
        els.append(sk.path(" ".join(titin_cmds), fill="none", stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    if ca_dots:
        els.append(sk.path(_circles_d(ca_dots, 1.7), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.85, role="detail"))

    # Sliding force arrows along top/bottom
    els.extend(_arrow_els(30, 21, 52, 21, stroke=p2["stroke"], sw=1.1, head=3.2))
    els.extend(_arrow_els(98, 21, 76, 21, stroke=p2["stroke"], sw=1.1, head=3.2))
    return els


# 9. Atherosclerotic Plaque Stages (Arterial Cross-Section)
def draw_atherosclerotic_plaque(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stenosis = float(cfg.get("stenosis", 0.45))  # 0.05..0.88
    cap_thick = float(cfg.get("cap_thick", 3.5))
    ruptured = bool(cfg.get("ruptured", False))
    thrombus = float(cfg.get("thrombus", 0.0))
    calcified = bool(cfg.get("calcified", False))
    hemorrhage = bool(cfg.get("hemorrhage", False))
    eccentric = float(cfg.get("eccentric", 1.0))  # 1.0 = eccentric crescent, 0.0 = concentric
    foam_n = int(cfg.get("foam_n", 6))

    cx, cy = 64.0, 64.0
    r_adv = 44.0
    r_med = 37.5
    r_int = 31.0

    # Tunica adventitia -> tunica media -> internal elastic lamina -> intimal lumen base
    els.append(sk.circle(cx, cy, r_adv, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(sk.circle(cx, cy, r_med, fill=p["tint"], stroke=p["shade"], sw=1.25, role="detail"))
    els.append(sk.path(_ellipse_ring_d(cx, cy, r_int + 3.2, r_int + 3.2), fill="none", stroke=p["base"], sw=0.95, role="detail", dash="3 2"))
    els.append(sk.circle(cx, cy, r_int, fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
    # Vascular smooth muscle cell nuclei in tunica media
    vsmc_pts = [(cx + 34.2 * math.cos(math.radians(k * 45 + 22.5)), cy + 34.2 * math.sin(math.radians(k * 45 + 22.5))) for k in range(8)]
    els.append(sk.path(_circles_d(vsmc_pts, 1.5), fill=p["shade"], stroke="none"))

    # Plaque core & fibrous cap geometry
    if eccentric > 0.5:
        # Eccentric crescent plaque rising from bottom-right
        plaque_top_y = _c(93.0 - stenosis * 54.0, 39.0, 90.0)
        # Lipid-rich necrotic core
        els.append(sk.path(
            f"M 36 74 C 44 {sk.fmt(plaque_top_y + cap_thick)}, 84 {sk.fmt(plaque_top_y + cap_thick)}, 92 74 "
            f"A 30 30 0 0 1 36 74 Z",
            fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="detail",
        ))
        # Fibrous cap arch over core
        if not ruptured:
            els.append(sk.path(
                f"M 35 73 C 44 {sk.fmt(plaque_top_y)}, 84 {sk.fmt(plaque_top_y)}, 93 73",
                fill="none", stroke=p2["stroke"], sw=min(1.75, max(0.95, cap_thick * 0.42)), role="contour",
            ))
        else:
            # Ruptured shoulder gap
            els.append(sk.path(
                f"M 35 73 Q 48 {sk.fmt(plaque_top_y + 2)}, 58 {sk.fmt(plaque_top_y)} "
                f"M 70 {sk.fmt(plaque_top_y)} Q 82 {sk.fmt(plaque_top_y + 2)}, 93 73",
                fill="none", stroke=p2["stroke"], sw=1.45, role="contour",
            ))
        # Foam cells / macrophages inside core
        if foam_n > 0:
            fpts = []
            for k in range(foam_n):
                fx = 44 + (40.0 * k / max(1, foam_n - 1))
                fy = _c(plaque_top_y + cap_thick + 6.0 + (k % 2) * 4.5, 48.0, 88.0)
                fpts.append((fx, fy))
            els.append(sk.path(_circles_d(fpts, 2.3), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.85, role="detail"))
        # Calcification plates
        if calcified:
            els.append(sk.polygon([(46, 82), (58, 76), (63, 84), (50, 89)], fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.1, role="detail"))
            els.append(sk.polygon([(69, 78), (82, 75), (84, 83), (72, 86)], fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.1, role="detail"))
        if hemorrhage:
            els.append(sk.ellipse(64, _c(plaque_top_y + 13, 56, 85), 9.0, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Luminal occlusive thrombus on rupture
        if thrombus > 0.05:
            tr = _c(6.0 + thrombus * 13.0, 6.0, 18.0)
            ty = _c(plaque_top_y - tr * 0.55, 42.0, 66.0)
            els.append(sk.ellipse(64, ty, tr * 1.15, tr * 0.85, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            # Fibrin mesh crosshatch inside thrombus
            els.append(sk.path(
                f"M {sk.fmt(64 - tr * 0.7)} {sk.fmt(ty - 2)} L {sk.fmt(64 + tr * 0.7)} {sk.fmt(ty + 2)} "
                f"M {sk.fmt(64 - tr * 0.5)} {sk.fmt(ty + 4)} L {sk.fmt(64 + tr * 0.5)} {sk.fmt(ty - 4)}",
                fill="none", stroke=WHITE, sw=0.95, role="detail",
            ))
    else:
        # Concentric plaque ring narrowing central lumen
        r_lum = _c(r_int * (1.0 - stenosis * 0.72), 7.5, 27.0)
        els.append(sk.circle(cx, cy, r_int - 1.0, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail"))
        els.append(sk.circle(cx, cy, r_lum, fill=WHITE, stroke=p2["stroke"], sw=1.45, role="contour"))
        if calcified:
            cpts = [(cx + (r_lum + 5) * math.cos(a), cy + (r_lum + 5) * math.sin(a)) for a in (0.4, 1.8, 3.3, 4.9)]
            els.append(sk.path(_circles_d(cpts, 3.0), fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))

    # Residual flowing RBCs in open lumen
    rbc_y = 43.0 if eccentric > 0.5 else 64.0
    els.append(sk.path(_circles_d([(56, rbc_y), (64, rbc_y - 2.5), (72, rbc_y + 1.0)], 2.4), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# 10. Coronary Balloon Angioplasty & Drug-Eluting Stent Deployment
def draw_angioplasty_stent(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = cfg.get("stage", "stent_deployed")  # wire | balloon_inflated | stent_deployed | des_elution | restenosis | bifurcation | atherectomy
    expand = float(cfg.get("expand", 0.85))  # 0.2..1.0
    n_cells = int(cfg.get("n_cells", 5))
    vessel_tilt = float(cfg.get("vessel_tilt", 0.0))

    y_mid = 64.0
    v_h = 22.0
    # Longitudinal arterial outer wall & lumen
    els.append(sk.path(
        f"M 16 {sk.fmt(y_mid - v_h - 6 + vessel_tilt)} L 112 {sk.fmt(y_mid - v_h - 6 - vessel_tilt)} "
        f"L 112 {sk.fmt(y_mid + v_h + 6 - vessel_tilt)} L 16 {sk.fmt(y_mid + v_h + 6 + vessel_tilt)} Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
    ))
    els.append(sk.path(
        f"M 16 {sk.fmt(y_mid - v_h + vessel_tilt)} L 112 {sk.fmt(y_mid - v_h - vessel_tilt)} "
        f"L 112 {sk.fmt(y_mid + v_h - vessel_tilt)} L 16 {sk.fmt(y_mid + v_h + vessel_tilt)} Z",
        fill=WHITE, stroke=p["shade"], sw=1.1, role="detail",
    ))

    # Compressed atherosclerotic plaques along upper and lower walls
    p_depth = _c(14.0 - expand * 8.5, 4.0, 14.5)
    els.append(sk.path(
        f"M 34 {sk.fmt(y_mid - v_h)} Q 64 {sk.fmt(y_mid - v_h + p_depth * 1.6)}, 94 {sk.fmt(y_mid - v_h)} Z",
        fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail",
    ))
    els.append(sk.path(
        f"M 34 {sk.fmt(y_mid + v_h)} Q 64 {sk.fmt(y_mid + v_h - p_depth * 1.6)}, 94 {sk.fmt(y_mid + v_h)} Z",
        fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail",
    ))

    # Guidewire & catheter shaft (except post-deployment bare stent)
    if stage in ("wire", "balloon_inflated", "atherectomy", "bifurcation"):
        els.append(sk.line(16, y_mid, 112, y_mid, stroke=P["lab_graphite"]["stroke"], sw=1.15, role="detail"))
    if stage == "balloon_inflated":
        bh = _c(6.0 + expand * 10.5, 6.0, 16.5)
        els.append(sk.rect(38, y_mid - bh, 52, 2 * bh, rx=6.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Radiopaque marker bands
        els.append(sk.line(43, y_mid - bh + 2, 43, y_mid + bh - 2, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour"))
        els.append(sk.line(85, y_mid - bh + 2, 85, y_mid + bh - 2, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour"))
        # Radial expansion arrows
        els.extend(_arrow_els(64, y_mid - 3, 64, y_mid - bh + 2, stroke=p2["stroke"], sw=1.05, head=2.8))
        els.extend(_arrow_els(64, y_mid + 3, 64, y_mid + bh - 2, stroke=p2["stroke"], sw=1.05, head=2.8))
    elif stage == "atherectomy":
        # Diamond-tipped rotational burr
        els.append(sk.ellipse(62, y_mid, 10.0, 7.5, fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.4, role="contour"))
        els.append(sk.path("M 56 59 L 68 69 M 56 69 L 68 59", fill="none", stroke=WHITE, sw=1.0, role="detail"))

    # Stent diamond strut lattice (deployed, balloon-mounted, DES, restenosis, bifurcation)
    if stage in ("stent_deployed", "balloon_inflated", "des_elution", "restenosis", "bifurcation"):
        sh = _c(8.0 + expand * 10.0, 8.0, 18.0)
        sx0, sx1 = 36.0, 92.0
        cw = (sx1 - sx0) / max(3, n_cells)
        mesh: List[str] = []
        for k in range(n_cells):
            x_a = sx0 + k * cw
            x_m = x_a + cw * 0.5
            x_b = x_a + cw
            mesh.append(
                f"M {sk.fmt(x_a)} {sk.fmt(y_mid)} L {sk.fmt(x_m)} {sk.fmt(y_mid - sh)} "
                f"L {sk.fmt(x_b)} {sk.fmt(y_mid)} L {sk.fmt(x_m)} {sk.fmt(y_mid + sh)} Z"
            )
        els.append(sk.path(" ".join(mesh), fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour"))

    if stage == "des_elution":
        # Drug-eluting antiproliferative diffusion dots into wall
        dpts = [(x, y_mid - 20.5) for x in (42, 53, 64, 75, 86)] + [(x, y_mid + 20.5) for x in (42, 53, 64, 75, 86)]
        els.append(sk.path(_circles_d(dpts, 1.9), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    elif stage == "restenosis":
        # Neointimal hyperplasia growing inward through stent struts
        els.append(sk.path(
            f"M 38 {sk.fmt(y_mid - 16)} Q 64 {sk.fmt(y_mid - 4)}, 90 {sk.fmt(y_mid - 16)} Z "
            f"M 38 {sk.fmt(y_mid + 16)} Q 64 {sk.fmt(y_mid + 4)}, 90 {sk.fmt(y_mid + 16)} Z",
            fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail",
        ))
    elif stage == "bifurcation":
        # Side-branch takeoff vessel
        els.append(sk.path(
            "M 62 42 L 78 18 L 92 18 L 76 42 Z",
            fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour",
        ))
        els.append(sk.line(68, 42, 85, 19, stroke=P["lab_graphite"]["stroke"], sw=1.1, role="detail"))
    # Longitudinal flow arrow & luminal RBCs showing restored patency
    els.extend(_arrow_els(20, y_mid, 32, y_mid, stroke=p["stroke"], sw=1.15, head=3.0))
    els.append(sk.ellipse(102, y_mid - 4, 4.2, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.ellipse(104, y_mid + 5, 4.2, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# 11. Transcatheter Aortic Valve Replacement (TAVR) in Aortic Root
def draw_tavr_prosthesis(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    frame_type = cfg.get("frame_type", "balloon_exp")  # balloon_exp | self_exp | valve_in_valve | delivery
    open_frac = float(cfg.get("open_frac", 0.7))  # 0.0 (closed) .. 1.0 (open systole)
    calc_load = int(cfg.get("calc_load", 4))
    pvl_leak = bool(cfg.get("pvl_leak", False))
    coronary_y = float(cfg.get("coronary_y", 42.0))
    frame_rows = int(cfg.get("frame_rows", 3))

    # Aortic root + sinuses of Valsalva + LVOT longitudinal cross-section
    els.append(sk.path(
        "M 42 18 L 42 36 C 30 42, 28 60, 40 70 L 40 108 L 88 108 L 88 70 "
        "C 100 60, 98 42, 86 36 L 86 18 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
    ))
    # Inner aortic lumen
    els.append(sk.path(
        "M 47 19 L 47 37 C 37 43, 35 58, 45 69 L 45 107 L 83 107 L 83 69 "
        "C 93 58, 91 43, 81 37 L 81 19 Z",
        fill=WHITE, stroke=p["shade"], sw=1.05, role="detail",
    ))
    # Left & Right Coronary Ostia takeoffs above sinuses
    cy = _c(coronary_y, 34.0, 50.0)
    els.append(sk.path(
        f"M 35 {sk.fmt(cy)} L 19 {sk.fmt(cy - 3)} M 35 {sk.fmt(cy + 5)} L 19 {sk.fmt(cy + 2)} "
        f"M 93 {sk.fmt(cy)} L 109 {sk.fmt(cy - 3)} M 93 {sk.fmt(cy + 5)} L 109 {sk.fmt(cy + 2)}",
        fill="none", stroke=p["stroke"], sw=1.35, role="contour",
    ))

    # Native calcified leaflets pushed against aortic wall
    if calc_load > 0:
        cpts = [(42, 62 + i * 3.5) for i in range(min(3, calc_load))] + [(86, 62 + i * 3.5) for i in range(min(3, calc_load))]
        els.append(sk.path(_circles_d(cpts, 2.3), fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))

    # Prosthetic TAVR stent frame (balloon-expandable cylindrical vs self-expanding flared hourglass)
    if frame_type == "self_exp":
        frame_y0, frame_y1 = 36.0, 86.0
        w_top, w_mid, w_bot = 22.0, 15.0, 18.0
    elif frame_type == "delivery":
        frame_y0, frame_y1 = 44.0, 84.0
        w_top, w_mid, w_bot = 10.0, 10.0, 10.0
    else:
        frame_y0, frame_y1 = 50.0, 84.0
        w_top, w_mid, w_bot = 17.0, 17.0, 17.0

    # Diamond stent cage lattice batched in single path
    lattice: List[str] = []
    rh = (frame_y1 - frame_y0) / max(2, frame_rows)
    for r in range(frame_rows):
        ya = frame_y0 + r * rh
        ym = ya + rh * 0.5
        yb = ya + rh
        wa = w_top + (w_bot - w_top) * (r / frame_rows)
        wm = w_mid if r == 1 else (wa + w_bot) * 0.5
        for c in range(3):
            u0 = -1.0 + 2.0 * c / 3.0
            u1 = -1.0 + 2.0 * (c + 1) / 3.0
            um = 0.5 * (u0 + u1)
            lattice.append(
                f"M {sk.fmt(64 + u0 * wa)} {sk.fmt(ym)} L {sk.fmt(64 + um * wm)} {sk.fmt(ya)} "
                f"L {sk.fmt(64 + u1 * wa)} {sk.fmt(ym)} L {sk.fmt(64 + um * wm)} {sk.fmt(yb)} Z"
            )
    els.append(sk.path(" ".join(lattice), fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.3, role="contour"))

    if frame_type == "valve_in_valve":
        # Inner nested second stent ring
        els.append(sk.path(_rect_ring_d(51, 54, 26, 26), fill="none", stroke=p2["stroke"], sw=1.35, role="contour", dash="3 2"))
    elif frame_type == "delivery":
        # Transfemoral delivery catheter + nosecone
        els.append(sk.line(64, 20, 64, 108, stroke=P["lab_graphite"]["stroke"], sw=1.45, role="contour"))
        els.append(sk.polygon([(60, 44), (64, 30), (68, 44)], fill=p2["base"], stroke=p2["stroke"], sw=1.15, role="contour"))

    # Bioprosthetic pericardial valve cusps inside stent frame
    cusp_y = 70.0
    gap = 2.0 + open_frac * 9.0
    els.append(sk.path(
        f"M {sk.fmt(64 - w_mid + 1)} {sk.fmt(cusp_y + 8)} "
        f"Q {sk.fmt(64 - gap * 1.1)} {sk.fmt(cusp_y + 3)}, {sk.fmt(64 - gap)} {sk.fmt(cusp_y - 10 * open_frac)} "
        f"M {sk.fmt(64 + w_mid - 1)} {sk.fmt(cusp_y + 8)} "
        f"Q {sk.fmt(64 + gap * 1.1)} {sk.fmt(cusp_y + 3)}, {sk.fmt(64 + gap)} {sk.fmt(cusp_y - 10 * open_frac)}",
        fill="none", stroke=p2["stroke"], sw=1.55, role="contour",
    ))

    # Sealing skirt band at inflow base & sinotubular junction landmarks
    els.append(sk.rect(64 - w_bot, frame_y1 - 6, 2 * w_bot, 6.0, rx=1.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.05, role="detail"))
    els.append(sk.circle(47, 37, 1.8, fill=p["shade"], stroke="none"))
    els.append(sk.circle(81, 37, 1.8, fill=p["shade"], stroke="none"))

    # Forward transvalvular ejection or paravalvular leak jet
    if open_frac > 0.35:
        els.extend(_arrow_els(64, 96, 64, 46, stroke=p["stroke"], sw=1.25, head=3.5))
    if pvl_leak:
        els.extend(_arrow_els(83, 62, 83, 92, stroke=P["muted_ochre"]["stroke"], sw=1.3, head=3.4, dash="3 2"))
    return els


# 12. Mitral Edge-to-Edge Clip Repair (TEER) & Subvalvular Apparatus
def draw_mitral_clip_repair(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    clip_state = cfg.get("clip_state", "closed")  # open_approach | grasping | closed | dual_clip | annuloplasty | prolapse_jet
    regurg = float(cfg.get("regurg", 0.0))  # 0..1
    annulus_w = float(cfg.get("annulus_w", 64.0))
    leaf_prolapse = float(cfg.get("leaf_prolapse", 0.0))
    catheter = bool(cfg.get("catheter", True))

    x_l = 64.0 - annulus_w * 0.5
    x_r = 64.0 + annulus_w * 0.5
    ay = 48.0

    # LA upper cavity & LV lower cavity framing
    els.append(sk.path(
        f"M {sk.fmt(x_l - 8)} 24 C {sk.fmt(x_l - 12)} 42, {sk.fmt(x_l - 8)} 74, 44 106 "
        f"L 84 106 C {sk.fmt(x_r + 8)} 74, {sk.fmt(x_r + 12)} 42, {sk.fmt(x_r + 8)} 24 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
    ))
    els.append(sk.path(
        f"M {sk.fmt(x_l - 2)} 25 L {sk.fmt(x_r + 2)} 25 L {sk.fmt(x_r + 2)} 104 L {sk.fmt(x_l - 2)} 104 Z",
        fill=WHITE, stroke="none",
    ))

    # Mitral annulus anchor cushions
    els.append(sk.ellipse(x_l, ay, 4.5, 3.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(sk.ellipse(x_r, ay, 4.5, 3.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Papillary muscles + chordae tendineae
    els.append(sk.polygon([(x_l + 4, 104), (x_l + 10, 84), (x_l + 17, 104)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(sk.polygon([(x_r - 17, 104), (x_r - 10, 84), (x_r - 4, 104)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Chordae fan
    coap_y = _c(64.0 - leaf_prolapse * 14.0, 36.0, 68.0)
    els.append(sk.path(
        f"M {sk.fmt(x_l + 10)} 85 L 54 {sk.fmt(coap_y + 2)} M {sk.fmt(x_l + 11)} 85 L 48 61 "
        f"M {sk.fmt(x_r - 10)} 85 L 74 {sk.fmt(coap_y + 2)} M {sk.fmt(x_r - 11)} 85 L 80 61",
        fill="none", stroke=P["lab_graphite"]["shade"], sw=1.0, role="detail",
    ))

    # Anterior (left) & Posterior (right) mitral leaflets
    gap = 1.5 if clip_state in ("closed", "dual_clip") else 5.5
    els.append(sk.path(
        f"M {sk.fmt(x_l + 3)} {sk.fmt(ay)} Q {sk.fmt(x_l + 15)} {sk.fmt(ay + 12)}, {sk.fmt(64 - gap)} {sk.fmt(coap_y)} "
        f"M {sk.fmt(x_r - 3)} {sk.fmt(ay)} Q {sk.fmt(x_r - 15)} {sk.fmt(ay + 12)}, {sk.fmt(64 + gap)} {sk.fmt(coap_y - leaf_prolapse * 8)}",
        fill="none", stroke=p["stroke"], sw=1.6, role="contour",
    ))

    # Transseptal delivery catheter from top
    if catheter:
        els.append(sk.line(64, 18, 64, coap_y - 2, stroke=P["lab_graphite"]["stroke"], sw=1.45, role="contour"))

    # Clip arms & grippers
    if clip_state == "open_approach":
        els.append(sk.path(
            f"M 64 {sk.fmt(coap_y + 10)} L 50 {sk.fmt(coap_y + 2)} M 64 {sk.fmt(coap_y + 10)} L 78 {sk.fmt(coap_y + 2)}",
            fill="none", stroke=p2["stroke"], sw=1.6, role="contour",
        ))
    elif clip_state == "grasping":
        els.append(sk.path(
            f"M 64 {sk.fmt(coap_y + 11)} L 55 {sk.fmt(coap_y - 1)} M 64 {sk.fmt(coap_y + 11)} L 73 {sk.fmt(coap_y - 1)}",
            fill="none", stroke=p2["stroke"], sw=1.6, role="contour",
        ))
        els.append(sk.path(
            f"M 56 {sk.fmt(coap_y - 5)} L 60 {sk.fmt(coap_y + 3)} M 72 {sk.fmt(coap_y - 5)} L 68 {sk.fmt(coap_y + 3)}",
            fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.25, role="detail",
        ))
    elif clip_state == "closed":
        els.append(sk.rect(59.5, coap_y - 4, 9.0, 14.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(sk.line(64, coap_y - 4, 64, coap_y + 10, stroke=WHITE, sw=1.0, role="detail"))
    elif clip_state == "dual_clip":
        els.append(sk.rect(55.0, coap_y - 4, 7.5, 13.5, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(sk.rect(65.5, coap_y - 4, 7.5, 13.5, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif clip_state == "annuloplasty":
        els.append(sk.path(_ellipse_ring_d(64, ay, annulus_w * 0.5, 7.5), fill="none", stroke=p2["stroke"], sw=1.55, role="contour", dash="4 2"))

    # Regurgitant systolic MR jet into LA or double-orifice diastolic inflow arrows
    if regurg > 0.1:
        jet_h = _c(16.0 + regurg * 20.0, 14.0, 34.0)
        els.append(sk.polygon(
            [(62, coap_y - 2), (64 - 8 * regurg, _c(coap_y - jet_h, 22, 46)), (64 + 8 * regurg, _c(coap_y - jet_h, 22, 46)), (66, coap_y - 2)],
            fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail",
        ))
        els.extend(_arrow_els(64, coap_y - 3, 64, _c(coap_y - jet_h + 3, 24, 48), stroke=P["muted_ochre"]["stroke"], sw=1.15, head=3.2))
    else:
        els.extend(_arrow_els(47, 36, 47, 74, stroke=p2["stroke"], sw=1.1, head=3.0))
        els.extend(_arrow_els(81, 36, 81, 74, stroke=p2["stroke"], sw=1.1, head=3.0))
    return els


# 13. Left Ventricular Pressure-Volume (PV) Cardiac Loop
def draw_cardiac_pv_loop(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    # Base reference normal loop coordinates inside plot [22, 20, 108, 102]
    v_es = float(cfg.get("v_es", 46.0))
    v_ed = float(cfg.get("v_ed", 84.0))
    p_edp = float(cfg.get("p_edp", 90.0))  # lower y = higher pressure!
    p_sys = float(cfg.get("p_sys", 42.0))
    p_peak = float(cfg.get("p_peak", 32.0))
    slope_e = float(cfg.get("slope_e", 1.0))  # ESPVR steepness
    show_ghost = bool(cfg.get("show_ghost", True))
    bulge_top = float(cfg.get("bulge_top", 8.0))
    slanted_ivc = float(cfg.get("slanted_ivc", 0.0))  # mitral regurg/aortic regurg non-vertical limbs
    slanted_ivr = float(cfg.get("slanted_ivr", 0.0))

    els.extend(_axes_frame(22, 20, 108, 102, P["lab_graphite"], grid_x=4, grid_y=4, ticks=True))

    # ESPVR straight line from V0=(26,100) through end-systolic corner
    espvr_x1 = _c(26.0 + (100.0 - 22.0) / max(0.55, slope_e * 1.45), 42.0, 96.0)
    els.append(sk.line(26, 100, espvr_x1, 23, stroke=p2["stroke"], sw=1.15, role="detail", dash="4 2"))
    # EDPVR exponential curve along bottom
    els.append(sk.path("M 26 99 Q 68 98, 104 78", fill="none", stroke=P["lab_graphite"]["shade"], sw=1.1, role="detail", dash="3 2"))

    # Ghost normal reference loop for clear clinical comparison
    if show_ghost:
        gd = "M 48 92 L 82 88 L 82 46 Q 65 34, 48 42 Z"
        els.append(sk.path(gd, fill="none", stroke=P["lab_graphite"]["base"], sw=1.1, role="detail", dash="2 2"))

    # Primary PV loop polygon/Bezier (Stroke Work shaded interior)
    ves = _c(v_es, 32.0, 74.0)
    ved = _c(v_ed, ves + 14.0, 103.0)
    py_sys = _c(p_sys, 26.0, 74.0)
    py_pk = _c(p_peak, 22.0, py_sys)
    py_edp = _c(p_edp, 72.0, 96.0)
    loop_d = (
        f"M {sk.fmt(ves)} {sk.fmt(py_edp + 3)} "
        f"Q {sk.fmt((ves + ved) * 0.5)} {sk.fmt(py_edp + 2)}, {sk.fmt(ved)} {sk.fmt(py_edp)} "
        f"L {sk.fmt(ved - slanted_ivc)} {sk.fmt(py_sys + 4)} "
        f"Q {sk.fmt((ves + ved) * 0.5)} {sk.fmt(py_pk - bulge_top * 0.3)}, {sk.fmt(ves + slanted_ivr)} {sk.fmt(py_sys)} "
        f"L {sk.fmt(ves)} {sk.fmt(py_edp + 3)} Z"
    )
    els.append(sk.path(loop_d, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))

    # Four valve-event corner dots (MVC, AVO, AVC, MVO)
    corners = [
        (ved, py_edp),
        (ved - slanted_ivc, py_sys + 4),
        (ves + slanted_ivr, py_sys),
        (ves, py_edp + 3),
    ]
    els.append(sk.path(_circles_d(corners, 2.3), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Counter-clockwise loop direction arrowheads (top ejection left, bottom filling right)
    xm = (ves + ved) * 0.5
    els.extend(_arrow_els(xm + 6, py_pk + 1, xm - 6, py_pk + 1, stroke=p2["stroke"], sw=1.1, head=3.0))
    els.extend(_arrow_els(xm - 6, py_edp + 1, xm + 6, py_edp + 1, stroke=p2["stroke"], sw=1.1, head=3.0))
    return els


# 14. Coronary Arterial Tree & Myocardial Perfusion Territories
def draw_coronary_arterial_tree(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    occlusion = cfg.get("occlusion", "none")  # none | lmca | prox_lad | mid_lad | lcx | rca | pda
    dominance = cfg.get("dominance", "right")  # right | left | codominant
    graft = cfg.get("graft", "none")  # none | lima_lad | svg_rca | dual
    collateral = bool(cfg.get("collateral", False))
    stent_pt = cfg.get("stent_pt", None)

    # Subtle epicardial heart backdrop
    els.append(sk.path(
        "M 36 32 C 22 48, 25 84, 58 107 Q 68 111, 78 104 C 102 86, 105 48, 90 34 "
        "C 78 24, 48 24, 36 32 Z",
        fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.3, role="contour",
    ))
    # Aortic root ring at top center
    els.append(sk.ellipse(62, 29, 11.0, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(sk.ellipse(62, 29, 5.5, 3.0, fill=WHITE, stroke=p["shade"], sw=0.95, role="detail"))

    # Left Main (LMCA) -> LAD + Diagonals (D1, D2) + LCx + Obtuse Marginals (OM1, OM2)
    lad_color = p2["stroke"] if occlusion in ("lmca", "prox_lad") else p["stroke"]
    lcx_color = p2["stroke"] if occlusion in ("lmca", "lcx") else p["stroke"]
    rca_color = p2["stroke"] if occlusion == "rca" else p["stroke"]

    # LMCA stem
    els.append(sk.path("M 70 32 L 77 39", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    # LAD running down anterior interventricular groove to apex
    els.append(sk.path(
        "M 77 39 C 72 52, 68 70, 66 88 L 64 103",
        fill="none", stroke=lad_color, sw=1.55, role="contour",
    ))
    # Diagonal branches D1, D2 + septal perforators
    els.append(sk.path(
        "M 73 50 C 81 56, 86 64, 90 73 M 70 66 C 78 72, 82 80, 85 88 "
        "M 71 58 L 61 62 M 68 74 L 58 78",
        fill="none", stroke=p["base"], sw=1.15, role="detail",
    ))
    # LCx wrapping left lateral wall
    lcx_end = "96 84" if dominance == "left" else "97 68"
    els.append(sk.path(
        f"M 77 39 C 89 42, 97 52, {lcx_end} M 89 48 L 99 58 M 94 59 L 94 77",
        fill="none", stroke=lcx_color, sw=1.4, role="contour",
    ))
    # RCA wrapping right AV groove -> acute marginal -> PDA
    rca_end = "62 96" if dominance in ("right", "codominant") else "44 82"
    els.append(sk.path(
        f"M 53 32 C 39 38, 30 52, 33 70 C 36 84, 48 92, {rca_end}",
        fill="none", stroke=rca_color, sw=1.5, role="contour",
    ))
    els.append(sk.path(
        "M 34 55 L 48 63 M 36 72 L 50 78",
        fill="none", stroke=p["base"], sw=1.15, role="detail",
    ))

    # Occlusion thrombus marker & downstream ischemic territory shading
    occ_map = {
        "lmca": (73.5, 35.5, 82, 68),
        "prox_lad": (74.0, 46.0, 74, 82),
        "mid_lad": (69.0, 68.0, 68, 92),
        "lcx": (89.0, 48.0, 91, 66),
        "rca": (34.0, 56.0, 44, 80),
        "pda": (50.0, 89.0, 56, 94),
    }
    if occlusion in occ_map:
        ox, oy, ix, iy = occ_map[occlusion]
        els.append(sk.ellipse(ix, iy, 11.0, 9.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(sk.circle(ox, oy, 3.6, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour"))

    if collateral:
        # Rentrop collateral bridge between RCA & LAD
        els.append(sk.path(
            "M 46 80 Q 56 76, 66 84 M 48 86 Q 58 83, 65 92",
            fill="none", stroke=P["sage_teal"]["stroke"], sw=1.1, role="detail", dash="2 2",
        ))
    if graft in ("lima_lad", "dual"):
        els.append(sk.path("M 84 18 C 88 30, 84 52, 70 67", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    if graft in ("svg_rca", "dual"):
        els.append(sk.path("M 58 24 C 46 22, 26 42, 35 72", fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    if stent_pt:
        sx, sy = stent_pt
        els.append(sk.rect(sx - 3.5, sy - 5.5, 7.0, 11.0, rx=1.5, fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.15, role="detail"))
    return els


# 15. En-Face Heart Valve Cross-Sectional Leaflet Geometry
def draw_heart_valve_enface(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    vtype = cfg.get("vtype", "tricuspid_aortic")
    # tricuspid_aortic | bicuspid_aortic | quadricuspid | mitral_normal | mitral_stenosis | mechanical_bileaflet | bioprosthetic | vegetation
    open_r = float(cfg.get("open_r", 10.0))  # central orifice opening radius
    calc_n = int(cfg.get("calc_n", 0))
    rot_deg = float(cfg.get("rot_deg", 0.0))

    cx, cy = 64.0, 64.0
    r_outer = 42.0
    r_ann = 35.0
    # Fibrous valve annulus outer ring
    els.append(sk.circle(cx, cy, r_outer, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(sk.circle(cx, cy, r_ann, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    if vtype in ("tricuspid_aortic", "bioprosthetic", "vegetation"):
        # Three semilunar cusps meeting at 120 deg commissures
        n_cusp = 3
        for i in range(n_cusp):
            a0 = math.radians(-90.0 + rot_deg + i * 120.0)
            a1 = math.radians(-90.0 + rot_deg + (i + 1) * 120.0)
            am = 0.5 * (a0 + a1)
            p0 = (cx + r_ann * math.cos(a0), cy + r_ann * math.sin(a0))
            p1 = (cx + r_ann * math.cos(a1), cy + r_ann * math.sin(a1))
            pm = (cx + open_r * math.cos(am), cy + open_r * math.sin(am))
            els.append(sk.path(
                f"M {_fmt(p0[0])} {_fmt(p0[1])} Q {_fmt(pm[0])} {_fmt(pm[1])}, {_fmt(p1[0])} {_fmt(p1[1])}",
                fill="none", stroke=p["stroke"], sw=1.55, role="contour",
            ))
        # Open triangular orifice when open_r > 2
        if open_r > 2.5:
            tri = [(cx + open_r * 1.15 * math.cos(math.radians(-90 + rot_deg + i * 120)),
                    cy + open_r * 1.15 * math.sin(math.radians(-90 + rot_deg + i * 120))) for i in range(3)]
            els.append(sk.polygon(tri, fill=WHITE, stroke=p["shade"], sw=1.15, role="detail"))
        if vtype == "bioprosthetic":
            # Three commissural stent posts
            posts = [(cx + (r_ann + 2) * math.cos(math.radians(-90 + rot_deg + i * 120)),
                      cy + (r_ann + 2) * math.sin(math.radians(-90 + rot_deg + i * 120))) for i in range(3)]
            els.append(sk.path(_circles_d(posts, 3.4), fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.1, role="detail"))
        elif vtype == "vegetation":
            # Infective endocarditis friable vegetation cluster on cusp margin
            vpts = [(64, 56), (68, 59), (60, 60), (65, 63), (71, 63)]
            els.append(sk.path(_circles_d(vpts, 3.2), fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
    elif vtype == "bicuspid_aortic":
        # Two asymmetric cusps + fused raphe ridge
        els.append(sk.ellipse(cx, cy, r_ann * 0.85, max(3.5, open_r), fill=WHITE, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(sk.line(cx, cy + max(3.5, open_r), cx, cy + r_ann, stroke=p2["stroke"], sw=1.5, role="contour", dash="3 2"))
    elif vtype == "quadricuspid":
        for i in range(4):
            a = math.radians(45.0 + rot_deg + i * 90.0)
            els.append(sk.line(cx + open_r * math.cos(a), cy + open_r * math.sin(a),
                               cx + r_ann * math.cos(a), cy + r_ann * math.sin(a),
                               stroke=p["stroke"], sw=1.5, role="contour"))
        if open_r > 2.0:
            els.append(sk.circle(cx, cy, open_r, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
    elif vtype in ("mitral_normal", "mitral_stenosis"):
        # Smiling D-shaped anterior + posterior mitral orifice (fish-mouth in stenosis)
        oh = max(4.5, open_r)
        ow = 24.0 if vtype == "mitral_normal" else 14.0
        els.append(sk.path(
            f"M {sk.fmt(cx - ow)} {sk.fmt(cy - 2)} Q {cx} {sk.fmt(cy - oh)}, {sk.fmt(cx + ow)} {sk.fmt(cy - 2)} "
            f"Q {cx} {sk.fmt(cy + oh + 4)}, {sk.fmt(cx - ow)} {sk.fmt(cy - 2)} Z",
            fill=WHITE, stroke=p["stroke"], sw=1.55, role="contour",
        ))
        # Anterior (A2) and posterior (P1/P2/P3) scallop indentation markers
        els.append(sk.path(
            f"M {sk.fmt(cx - ow * 0.55)} {sk.fmt(cy + oh * 0.5 + 3)} L {sk.fmt(cx - ow * 0.65)} {sk.fmt(cy + r_ann * 0.72)} "
            f"M {sk.fmt(cx + ow * 0.55)} {sk.fmt(cy + oh * 0.5 + 3)} L {sk.fmt(cx + ow * 0.65)} {sk.fmt(cy + r_ann * 0.72)}",
            fill="none", stroke=p["shade"], sw=1.05, role="detail",
        ))
        if vtype == "mitral_stenosis":
            # Fused thickened commissures
            els.append(sk.line(cx - r_ann, cy - 2, cx - ow, cy - 2, stroke=p2["stroke"], sw=1.6, role="contour"))
            els.append(sk.line(cx + ow, cy - 2, cx + r_ann, cy - 2, stroke=p2["stroke"], sw=1.6, role="contour"))
    elif vtype == "mechanical_bileaflet":
        # Pyrolytic carbon sewing ring + twin D-shaped tilting leaflets
        els.append(sk.circle(cx, cy, r_ann - 4, fill=WHITE, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour"))
        gap = max(2.5, open_r * 0.65)
        els.append(sk.rect(cx - 24, cy - gap - 13, 48, 12, rx=4.0, fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.3, role="contour"))
        els.append(sk.rect(cx - 24, cy + gap + 1, 48, 12, rx=4.0, fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.3, role="contour"))
        els.append(sk.circle(cx - 25, cy, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(sk.circle(cx + 25, cy, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    if calc_n > 0:
        cpts = [(cx + 22 * math.cos(math.radians(rot_deg + k * 360.0 / calc_n)),
                 cy + 22 * math.sin(math.radians(rot_deg + k * 360.0 / calc_n))) for k in range(calc_n)]
        els.append(sk.path(_circles_d(cpts, 3.0), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    # Fibrous skeleton trigone/commissure anchor landmarks & annular collagen ring ticks
    els.append(sk.circle(cx - r_outer + 3.5, cy, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.circle(cx + r_outer - 3.5, cy, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.circle(cx, cy - r_outer + 3.5, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.path(_ellipse_ring_d(cx, cy, r_outer - 3.5, r_outer - 3.5), fill="none", stroke=p["base"], sw=0.9, role="detail", dash="3 3"))
    return els


# 16. Microvascular Capillary Bed, Starling Exchange Forces & Venous Valves
def draw_microvascular_starling(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "starling_bed")  # starling_bed | venous_valve | glycocalyx | lymphatic | vasoconstriction
    n_caps = int(cfg.get("n_caps", 3))
    sphincter = float(cfg.get("sphincter", 0.0))  # 0..1 constriction
    edema_level = float(cfg.get("edema_level", 0.0))

    if mode == "venous_valve":
        # Longitudinal vein with bicuspid venous valve cusps + calf muscle pump squeeze
        open_v = float(cfg.get("valve_open", 0.8))
        els.append(sk.rect(44, 18, 40, 92, rx=4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.5, role="contour"))
        els.append(sk.rect(49, 19, 30, 90, rx=2.5, fill=WHITE, stroke=p2["shade"], sw=1.0, role="detail"))
        # Valve pockets & cusps
        g = 1.5 + open_v * 8.0
        els.append(sk.path(
            f"M 49 74 Q 55 58, {sk.fmt(64 - g)} 50 M 79 74 Q 73 58, {sk.fmt(64 + g)} 50",
            fill="none", stroke=p2["stroke"], sw=1.55, role="contour",
        ))
        # Muscle bellies flanking vein + venous sinus RBCs & compressive squeeze chevrons
        els.append(sk.ellipse(29, 64, 10.0, 26.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(sk.ellipse(99, 64, 10.0, 26.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(sk.path(_circles_d([(56, 86), (71, 82), (60, 38)], 2.1), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(sk.path("M 36 60 L 42 64 L 36 68 M 92 60 L 86 64 L 92 68", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        if open_v > 0.35:
            els.extend(_arrow_els(64, 96, 64, 28, stroke=p2["stroke"], sw=1.35, head=3.8))
        else:
            els.extend(_arrow_els(64, 30, 64, 48, stroke=p["stroke"], sw=1.3, head=3.5))
        return els

    if mode == "glycocalyx":
        # Endothelial cell monolayer + brush-like luminal heparan-sulfate glycocalyx
        els.append(sk.rect(18, 72, 92, 22, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Individual endothelial nuclei & tight junctions
        for x in (34, 64, 94):
            els.append(sk.ellipse(x, 83, 7.5, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(sk.path("M 49 72 L 49 94 M 79 72 L 79 94", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Glycocalyx proteoglycan trees rising into lumen
        h_gly = _c(24.0 - edema_level * 14.0, 7.0, 25.0)
        g_cmds: List[str] = []
        for gx in range(24, 106, 8):
            g_cmds.append(f"M {gx} 72 L {gx} {sk.fmt(72 - h_gly)}")
            g_cmds.append(f"M {gx} {sk.fmt(72 - h_gly * 0.6)} L {gx - 3} {sk.fmt(72 - h_gly * 0.85)}")
            g_cmds.append(f"M {gx} {sk.fmt(72 - h_gly * 0.6)} L {gx + 3} {sk.fmt(72 - h_gly * 0.85)}")
        els.append(sk.path(" ".join(g_cmds), fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        # Flowing RBC + albumin spheres above glycocalyx
        els.append(sk.ellipse(42, 34, 9.5, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(sk.path(_circles_d([(68, 36), (78, 31), (90, 37), (58, 28)], 2.4), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.9, role="detail"))
        return els

    # Standard Starling Capillary Bed (arteriole left -> capillary plexus -> venule right)
    # Arteriole trunk
    aw = max(3.0, 7.5 - sphincter * 3.5)
    els.append(sk.rect(18, 64 - aw, 16, 2 * aw, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Venule trunk
    els.append(sk.rect(94, 56, 16, 16, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Parallel arching capillaries
    offsets = [-24.0, 0.0, 24.0] if n_caps == 3 else [-28.0, -10.0, 10.0, 28.0]
    for dy in offsets:
        els.append(sk.path(
            f"M 34 64 C 46 {sk.fmt(64 + dy)}, 82 {sk.fmt(64 + dy)}, 94 64",
            fill="none", stroke=p["stroke"] if dy <= 0 else p2["stroke"], sw=1.4, role="contour",
        ))
    # Precapillary sphincter smooth muscle rings
    if sphincter > 0.05:
        els.append(sk.ellipse(37, 56, 2.5, 4.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.0, role="detail"))
        els.append(sk.ellipse(37, 72, 2.5, 4.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.0, role="detail"))

    # Starling filtration (arterial outward) & reabsorption (venous inward) arrows
    els.extend(_arrow_els(48, 43, 48, 26, stroke=p["stroke"], sw=1.2, head=3.3))
    els.extend(_arrow_els(80, 26, 80, 43, stroke=p2["stroke"], sw=1.2, head=3.3))
    if edema_level > 0.1:
        ed_y = _c(94.0 + edema_level * 12.0, 96.0, 106.0)
        els.extend(_arrow_els(52, 84, 52, ed_y, stroke=P["muted_ochre"]["stroke"], sw=1.25, head=3.3))
        ed_r = _c(1.8 + edema_level * 1.4, 2.0, 3.3)
        epts = [(44, 100), (58, 103), (70, 99), (82, 102)]
        els.append(sk.path(_circles_d(epts, ed_r), fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    if mode == "lymphatic":
        # Blind-ended lymphatic capillary draining interstitial fluid at bottom
        els.append(sk.path("M 48 102 L 88 102 C 94 102, 94 94, 88 94 L 48 94 Z", fill=P["sage_teal"]["tint"], stroke=P["sage_teal"]["stroke"], sw=1.25, role="contour"))
        els.extend(_arrow_els(66, 84, 66, 97, stroke=P["sage_teal"]["stroke"], sw=1.1, head=3.0))
    return els


# ===========================================================================
# PART B: PULMONOLOGY & RESPIRATORY PHYSIOLOGY RENDERERS (12 Archetypes)
# ===========================================================================

# 17. Bronchial Tree & Conducting Airways
def draw_bronchial_tree(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "normal")  # normal | constrict | bronchiectasis | mucus_plug | stent | tumor | foreign_body
    lumen_w = float(cfg.get("lumen_w", 9.0))
    spread = float(cfg.get("spread", 1.0))
    n_rings = int(cfg.get("n_rings", 5))
    show_lungs = bool(cfg.get("show_lungs", True))

    # Optional translucent lung lobe outlines in background
    if show_lungs:
        els.append(sk.path(
            "M 56 36 C 32 38, 18 62, 20 96 C 22 106, 42 106, 54 98 Z",
            fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.15, role="detail",
        ))
        els.append(sk.path(
            "M 72 36 C 96 38, 110 62, 108 96 C 106 106, 86 106, 74 98 Z",
            fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.15, role="detail",
        ))

    # Trachea trunk
    tw = _c(lumen_w, 6.0, 12.0)
    els.append(sk.rect(64 - tw * 0.5, 18, tw, 31, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Hyaline cartilage C-rings batched
    rcmds = [f"M {sk.fmt(64 - tw * 0.5)} {sk.fmt(22 + k * 5.2)} L {sk.fmt(64 + tw * 0.5)} {sk.fmt(22 + k * 5.2)}"
             for k in range(n_rings)]
    els.append(sk.path(" ".join(rcmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    # Main, lobar, and segmental bifurcating airways
    s = spread
    sw_b = 1.6 if mode == "bronchiectasis" else (1.1 if mode == "constrict" else 1.45)
    # Left & right primary bronchi from carina (64, 48)
    els.append(sk.path(
        f"M 64 47 L {sk.fmt(64 - 18 * s)} 62 M 64 47 L {sk.fmt(64 + 18 * s)} 62",
        fill="none", stroke=p["stroke"], sw=sw_b, role="contour",
    ))
    # Lobar & segmental 2nd/3rd generation dichotomous branches
    branches: List[str] = []
    for side in (-1.0, 1.0):
        bx = 64.0 + side * 18.0 * s
        by = 62.0
        # Upper, middle/lingular, lower lobar branches
        targets = [
            (bx + side * 14 * s, 52),
            (bx + side * 18 * s, 72),
            (bx + side * 12 * s, 88),
        ]
        for tx, ty in targets:
            branches.append(f"M {sk.fmt(bx)} {sk.fmt(by)} L {_fmt(tx)} {_fmt(ty)}")
            # Terminal 3rd-gen fork
            branches.append(f"M {_fmt(tx)} {_fmt(ty)} L {_fmt(tx + side * 7 * s)} {_fmt(ty - 6)}")
            branches.append(f"M {_fmt(tx)} {_fmt(ty)} L {_fmt(tx + side * 6 * s)} {_fmt(ty + 7)}")
    els.append(sk.path(" ".join(branches), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Pathology overlays
    if mode == "bronchiectasis":
        # Saccular dilated bronchial terminal pouches
        sacs = [(28, 72), (34, 92), (96, 74), (92, 92)]
        els.append(sk.path(_circles_d(sacs, 4.6), fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif mode == "mucus_plug":
        els.append(sk.ellipse(82, 62, 6.0, 3.8, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.append(sk.ellipse(94, 72, 4.5, 3.2, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.05, role="detail"))
    elif mode == "constrict":
        # Hyperreactive smooth muscle constriction arrows squeezing bronchus
        els.extend(_arrow_els(40, 50, 46, 58, stroke=p2["stroke"], sw=1.15, head=3.0))
        els.extend(_arrow_els(88, 50, 82, 58, stroke=p2["stroke"], sw=1.15, head=3.0))
    elif mode == "stent":
        els.append(sk.path(_rect_ring_d(60, 26, 8, 16), fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour", dash="2 2"))
    elif mode == "tumor":
        els.append(sk.circle(52, 56, 6.2, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif mode == "foreign_body":
        # Aspirated object lodged in right main bronchus (viewer left)
        els.append(sk.circle(49, 59, 4.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.3, role="contour"))
    # Carina ridge node, mucosal lumen centerline & terminal acinar cluster dots at conducting branch tips
    els.append(sk.circle(64, 48, 2.1, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.ellipse(64, 18.5, tw * 0.45, 2.0, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
    tip_pts = [
        (_c(64 - 39 * s), 46), (_c(64 - 42 * s), 78), (_c(64 - 36 * s), 95),
        (_c(64 + 39 * s), 46), (_c(64 + 42 * s), 78), (_c(64 + 36 * s), 95),
    ]
    els.append(sk.path(_circles_d(tip_pts, 2.2), fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(sk.line(64, 19, 64, 46, stroke=p["base"], sw=0.9, role="detail", dash="2 2"))
    return els


# 18. Mucociliary Escalator (Ciliated Columnar, Goblet, Club & Basal Cells)
def draw_mucociliary_escalator(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_cells = int(cfg.get("n_cells", 5))  # 4..6
    goblet_idxs = cfg.get("goblet_idxs", [2])
    club_idxs = cfg.get("club_idxs", [])
    cilia_tilt = float(cfg.get("cilia_tilt", 3.2))  # metachronal wave bend
    cilia_len = float(cfg.get("cilia_len", 10.5))
    mucus_thick = float(cfg.get("mucus_thick", 9.0))
    pathogens = int(cfg.get("pathogens", 3))
    basement_y = 98.0

    # Basement membrane + lamina propria band
    els.append(sk.rect(18, basement_y, 92, 9.0, rx=2.0, fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.25, role="contour"))

    # Periciliary sol layer + overlying gel mucus blanket
    cell_top = 56.0
    muc_bot = _c(cell_top - cilia_len + 1.5, 28.0, 52.0)
    muc_top = _c(muc_bot - mucus_thick, 18.0, muc_bot - 3.0)
    els.append(sk.path(
        f"M 18 {sk.fmt(muc_top)} Q 42 {sk.fmt(muc_top - 2.5)}, 64 {sk.fmt(muc_top + 1.5)} "
        f"Q 86 {sk.fmt(muc_top + 4.0)}, 110 {sk.fmt(muc_top)} "
        f"L 110 {sk.fmt(muc_bot)} L 18 {sk.fmt(muc_bot)} Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour",
    ))

    # Epithelial columnar cells, goblet cells, club cells & basal cells
    cw = 90.0 / max(4, n_cells)
    cilia_cmds: List[str] = []
    mucin_dots: List[Tuple[float, float]] = []
    for i in range(n_cells):
        cx0 = 19.0 + i * cw
        cxm = cx0 + cw * 0.5
        if i in goblet_idxs:
            # Chalice-shaped mucus-secreting goblet cell
            els.append(sk.path(
                f"M {sk.fmt(cx0 + 1.5)} {sk.fmt(basement_y)} L {sk.fmt(cx0 + cw - 1.5)} {sk.fmt(basement_y)} "
                f"C {sk.fmt(cx0 + cw + 1)} 76, {sk.fmt(cx0 + cw - 1)} 60, {sk.fmt(cxm + 4)} {sk.fmt(cell_top)} "
                f"L {sk.fmt(cxm - 4)} {sk.fmt(cell_top)} "
                f"C {sk.fmt(cx0 + 1)} 60, {sk.fmt(cx0 - 1)} 76, {sk.fmt(cx0 + 1.5)} {sk.fmt(basement_y)} Z",
                fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour",
            ))
            # Mucin granules rising to apical pore
            mucin_dots.extend([(cxm, 70), (cxm - 2.8, 63), (cxm + 2.8, 63), (cxm, 53)])
            els.append(sk.ellipse(cxm, 88, 3.5, 4.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        elif i in club_idxs:
            # Dome-shaped non-ciliated bronchiolar club cell
            els.append(sk.path(
                f"M {sk.fmt(cx0 + 1)} {sk.fmt(basement_y)} L {sk.fmt(cx0 + 1)} {sk.fmt(cell_top + 4)} "
                f"Q {sk.fmt(cxm)} {sk.fmt(cell_top - 8)}, {sk.fmt(cx0 + cw - 1)} {sk.fmt(cell_top + 4)} "
                f"L {sk.fmt(cx0 + cw - 1)} {sk.fmt(basement_y)} Z",
                fill=P["sage_teal"]["tint"], stroke=P["sage_teal"]["stroke"], sw=1.35, role="contour",
            ))
            els.append(sk.ellipse(cxm, 82, 4.0, 5.2, fill=P["sage_teal"]["base"], stroke=P["sage_teal"]["stroke"], sw=0.95, role="detail"))
        else:
            # Ciliated pseudostratified columnar cell
            els.append(sk.rect(cx0 + 0.8, cell_top, cw - 1.6, basement_y - cell_top, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(sk.ellipse(cxm, 81 + (i % 2) * 4, 3.6, 5.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            # Apical motile cilia array
            if cilia_len > 1.5:
                for k in range(4):
                    hx = cx0 + 2.8 + (cw - 5.6) * k / 3.0
                    cilia_cmds.append(
                        f"M {sk.fmt(hx)} {sk.fmt(cell_top)} "
                        f"Q {sk.fmt(hx + cilia_tilt * 0.5)} {sk.fmt(cell_top - cilia_len * 0.5)}, "
                        f"{sk.fmt(hx + cilia_tilt)} {sk.fmt(cell_top - cilia_len)}"
                    )
    if cilia_cmds:
        els.append(sk.path(" ".join(cilia_cmds), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    if mucin_dots:
        els.append(sk.path(_circles_d(mucin_dots, 2.0), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))

    # Basal progenitor stem cells nestled on basement membrane
    for bx in (32, 64, 96):
        els.append(sk.polygon([(bx - 5, basement_y), (bx, basement_y - 9), (bx + 5, basement_y)], fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Trapped inhaled particulates/pathogens & directional clearance arrow
    if pathogens > 0:
        ppts = [(28 + k * 22, (muc_top + muc_bot) * 0.5) for k in range(min(4, pathogens))]
        els.append(sk.path(_circles_d(ppts, 2.1), fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=0.9, role="detail"))
    if cilia_len > 2.0:
        els.extend(_arrow_els(28, max(17.5, muc_top - 4.0), 96, max(17.5, muc_top - 4.0), stroke=p2["stroke"], sw=1.15, head=3.3))
    return els


# 19. Alveolar Sac & Pulmonary Capillary Plexus Gas Exchange
def draw_alveolar_sac_capillary(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_lobes = int(cfg.get("n_lobes", 5))  # 4..6 alveolar sacs
    fluid_fill = float(cfg.get("fluid_fill", 0.0))  # pulmonary edema / exudate level
    cap_width = float(cfg.get("cap_width", 1.55))
    show_pores = bool(cfg.get("show_pores", True))
    hyaline = bool(cfg.get("hyaline", False))
    neutrophils = int(cfg.get("neutrophils", 0))

    # Respiratory bronchiole stem entering from top
    els.append(sk.rect(56, 17, 16, 22, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(sk.line(58, 22, 70, 22, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(sk.line(58, 28, 70, 28, stroke=p["shade"], sw=1.0, role="detail"))

    # Grape-like alveolar cluster circles
    centers = [
        (43, 52), (85, 52), (35, 76), (93, 76), (52, 92), (76, 92),
    ][:n_lobes]
    # Base central alveolar duct cavity
    els.append(sk.circle(64, 67, 21.0, fill=p["tint"], stroke="none"))
    for cx, cy in centers:
        els.append(sk.circle(cx, cy, 15.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(sk.circle(cx, cy, 12.2, fill=WHITE, stroke="none"))

    if fluid_fill > 0.1:
        # Alveolar edema fluid meniscus pooling at dependent bottom
        fy = _c(98.0 - fluid_fill * 34.0, 62.0, 96.0)
        els.append(sk.rect(28, fy, 72, 104 - fy, rx=6.0, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail"))
    if hyaline:
        # ARDS eosinophilic hyaline membrane lining alveolar walls
        for cx, cy in centers[:4]:
            els.append(sk.path(_ellipse_ring_d(cx, cy, 11.2, 11.2), fill="none", stroke=P["dusty_plum"]["stroke"], sw=1.55, role="contour", dash="4 2"))

    # Pulmonary arteriole (deoxygenated left) -> capillary mesh -> pulmonary venule (oxygenated right)
    els.append(sk.path(
        "M 20 34 C 24 54, 42 58, 58 66 C 72 74, 96 60, 108 34",
        fill="none", stroke=p2["stroke"], sw=cap_width, role="contour",
    ))
    els.append(sk.path(
        "M 22 46 C 36 72, 54 88, 66 84 C 82 80, 96 72, 106 48",
        fill="none", stroke=P["terracotta"]["stroke"], sw=cap_width, role="contour",
    ))
    # Interalveolar pores of Kohn
    if show_pores:
        els.append(sk.path(_circles_d([(54, 60), (74, 60), (64, 82)], 2.2), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if neutrophils > 0:
        npts = [(48 + k * 10, 74 + (k % 2) * 8) for k in range(min(4, neutrophils))]
        els.append(sk.path(_circles_d(npts, 3.0), fill=P["dusty_plum"]["base"], stroke=P["dusty_plum"]["stroke"], sw=0.95, role="detail"))

    # O2 / CO2 bidirectional diffusion arrows
    els.extend(_arrow_els(64, 34, 64, 54, stroke=P["terracotta"]["stroke"], sw=1.2, head=3.2))
    els.extend(_arrow_els(74, 54, 74, 36, stroke=p2["stroke"], sw=1.1, head=3.0, dash="2 2"))
    return els


# 20. Alveolar-Capillary Blood-Gas Barrier (AT1, AT2 Surfactant Lamellar Bodies, RBC)
def draw_alveolar_barrier_at1_at2(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    bm_thick = float(cfg.get("bm_thick", 4.5))  # fused basement membrane thickness (thickens in fibrosis/edema)
    n_lamellar = int(cfg.get("n_lamellar", 4))
    surfactant = bool(cfg.get("surfactant", True))
    n_rbc = int(cfg.get("n_rbc", 3))
    macrophage = bool(cfg.get("macrophage", False))

    # Top: Alveolar airspace with surfactant monolayer line
    if surfactant:
        els.append(sk.path(
            "M 18 42 Q 36 39, 54 42 Q 72 45, 90 42 Q 100 40, 110 42",
            fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3 2",
        ))
        # Surfactant hydrophilic head dots along air-liquid interface
        s_pts = [(22 + k * 10, 40.5) for k in range(9)]
        els.append(sk.path(_circles_d(s_pts, 1.4), fill=p["base"], stroke="none"))

    # Squamous Type I Pneumocyte (AT1) thin elongated cytoplasmic sheet
    els.append(sk.path(
        "M 18 52 L 72 52 L 72 58 L 18 58 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour",
    ))
    els.append(sk.ellipse(34, 52, 7.5, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Cuboidal Type II Pneumocyte (AT2) on right with lamellar surfactant bodies
    els.append(sk.rect(74, 34, 34, 24, rx=5.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(sk.circle(96, 46, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    # Lamellar body concentric vesicles
    lpts = [(81, 41), (86, 49), (81, 52), (88, 39)][:n_lamellar]
    for lx, ly in lpts:
        els.append(sk.circle(lx, ly, 3.0, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
        els.append(sk.circle(lx, ly, 1.2, fill=P["muted_ochre"]["base"], stroke="none"))
    # Exocytosis arrow from AT2 into surfactant film
    els.extend(_arrow_els(82, 34, 72, 24, stroke=P["muted_ochre"]["stroke"], sw=1.1, head=3.0))

    # Fused Basal Lamina / Interstitium
    bm_h = _c(bm_thick, 3.5, 16.0)
    els.append(sk.rect(18, 59, 92, bm_h, rx=1.5, fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.15, role="detail"))

    # Capillary Endothelial Cell lining + Capillary Lumen below
    cap_y0 = 59.0 + bm_h + 1.0
    els.append(sk.rect(18, cap_y0, 92, 6.0, rx=2.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    lum_y0 = cap_y0 + 7.0
    lum_h = max(14.0, 108.0 - lum_y0)
    els.append(sk.rect(18, lum_y0, 92, lum_h, rx=4.0, fill=WHITE, stroke=p2["stroke"], sw=1.35, role="contour"))

    # Biconcave RBCs flowing through pulmonary capillary
    ry = lum_y0 + lum_h * 0.5
    for k in range(n_rbc):
        rx = 32.0 + k * (64.0 / max(1, n_rbc))
        els.append(sk.ellipse(rx, ry, 8.5, 4.6, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.2, role="contour"))
        els.append(sk.ellipse(rx, ry, 3.5, 1.6, fill=P["terracotta"]["tint"], stroke="none"))

    # O2 diffusion arrow downward & CO2 arrow upward across barrier
    els.extend(_arrow_els(46, 26, 46, lum_y0 + 5, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.2))
    els.extend(_arrow_els(58, lum_y0 + 5, 58, 26, stroke=p2["stroke"], sw=1.15, head=3.2, dash="3 2"))

    if macrophage:
        # Dust / alveolar macrophage patrolling airspace
        els.append(sk.path(
            "M 24 28 C 20 22, 32 18, 38 23 C 44 26, 40 35, 32 34 C 25 35, 22 32, 24 28 Z",
            fill=P["dusty_plum"]["tint"], stroke=P["dusty_plum"]["stroke"], sw=1.2, role="contour",
        ))
        els.append(sk.circle(31, 27, 2.5, fill=P["dusty_plum"]["base"], stroke="none"))
    return els


# 21. Pulmonary Fibrosis, Honeycomb Lung & Interstitial Granuloma
def draw_pulmonary_fibrosis_honeycomb(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pattern = cfg.get("pattern", "honeycomb")  # honeycomb | uip_foci | nsip | granuloma | silicosis | traction
    wall_sw = float(cfg.get("wall_sw", 1.55))
    cyst_r = float(cfg.get("cyst_r", 10.5))
    n_foci = int(cfg.get("n_foci", 3))
    collagen_density = int(cfg.get("collagen_density", 5))

    # Tissue parenchymal bounding field (rounded lobule tile)
    els.append(sk.rect(18, 18, 92, 92, rx=10.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if pattern == "granuloma":
        # Non-caseating (sarcoid) vs caseating (TB) vs berylliosis epithelioid granuloma
        is_caseating = abs(wall_sw - 1.4) < 0.05
        is_berylliosis = abs(cyst_r - 9.5) < 0.2
        r_cuff = 32.0 if is_berylliosis else 35.0
        r_epi = 19.5 if is_berylliosis else 22.0
        els.append(sk.circle(64, 64, r_cuff, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(sk.circle(64, 64, r_epi, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))
        if is_caseating:
            # Central amorphous caseous necrosis core + peripheral epithelioid macrophage ring
            els.append(sk.path(
                "M 53 56 C 58 49, 71 50, 75 58 C 79 66, 72 77, 62 76 C 53 75, 48 64, 53 56 Z",
                fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour", dash="3 2",
            ))
            deb = [(60, 61), (67, 65), (62, 69), (68, 59)]
            els.append(sk.path(_circles_d(deb, 1.5), fill=P["muted_ochre"]["base"], stroke="none"))
            els.append(sk.ellipse(47, 56, 4.2, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(sk.ellipse(81, 72, 4.2, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        else:
            # Horseshoe Langhans multinucleated giant cell
            els.append(sk.circle(64, 64, 11.5 if not is_berylliosis else 9.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            npts = [(64 + 6.5 * math.cos(math.radians(a)), 64 + 6.5 * math.sin(math.radians(a))) for a in (-130, -85, -40, 5, 50)]
            els.append(sk.path(_circles_d(npts, 1.8), fill=WHITE, stroke=p["stroke"], sw=0.8, role="detail"))
            if is_berylliosis:
                # Metallic beryllium particulate inclusions + concentric Schaumann bodies
                els.append(sk.polygon([(61, 64), (64, 60), (67, 64), (64, 68)], fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))
                els.append(sk.circle(49, 64, 3.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
            else:
                # Epithelioid histiocyte collar cells around Langhans giant cell
                els.append(sk.ellipse(48, 58, 3.8, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
                els.append(sk.ellipse(80, 70, 3.8, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Outer fibroblast rim & lymphocyte cuff dots
        els.append(sk.path(_ellipse_ring_d(64, 64, r_cuff + 4.5, r_cuff + 4.5), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="4 2"))
        lpts = [(64 + (r_cuff - 6.0) * math.cos(math.radians(k * 36)), 64 + (r_cuff - 6.0) * math.sin(math.radians(k * 36))) for k in range(10)]
        els.append(sk.path(_circles_d(lpts, 2.4), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        return els

    if pattern == "silicosis":
        is_cwp = abs(wall_sw - 1.6) < 0.05
        if is_cwp:
            # Coal workers pneumoconiosis stellate anthracotic macule around respiratory bronchiole
            star_pts = []
            for k in range(14):
                ang = math.radians(k * (360.0 / 14.0))
                rr = 34.0 if k % 2 == 0 else 21.0
                star_pts.append((64 + rr * math.cos(ang), 64 + rr * math.sin(ang)))
            els.append(sk.polygon(star_pts, fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour"))
            els.append(sk.circle(64, 64, 18.0, fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.2, role="contour"))
            els.append(sk.circle(64, 64, 7.5, fill=WHITE, stroke=p2["stroke"], sw=1.15, role="detail"))
            # Carbon-laden anthracotic dust macrophage clusters
            cpts = [(64 + 13 * math.cos(math.radians(k * 60)), 64 + 13 * math.sin(math.radians(k * 60))) for k in range(6)]
            els.append(sk.path(_circles_d(cpts, 2.2), fill=P["lab_graphite"]["stroke"], stroke="none"))
            els.append(sk.path("M 26 26 L 44 44 M 102 26 L 84 44 M 26 102 L 44 84 M 102 102 L 84 84", fill="none", stroke=p2["shade"], sw=1.0, role="detail", dash="3 2"))
            els.append(sk.circle(44, 44, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
            els.append(sk.circle(84, 84, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        else:
            # Concentric whorled hyalinized collagenous silicotic nodule
            for r, fill_c in ((35, p["tint"]), (27, p2["tint"]), (19, p["base"]), (11, P["lab_graphite"]["base"])):
                els.append(sk.circle(64, 64, r, fill=fill_c, stroke=p["stroke"], sw=1.25, role="contour"))
            # Birefringent silica crystal needles + peripheral histiocyte dust halo
            els.append(sk.path("M 58 60 L 70 68 M 68 58 L 60 70 M 64 56 L 64 72", fill="none", stroke=WHITE, sw=1.1, role="detail"))
            hpts = [(64 + 31 * math.cos(math.radians(k * 45)), 64 + 31 * math.sin(math.radians(k * 45))) for k in range(8)]
            els.append(sk.path(_circles_d(hpts, 1.8), fill=p["shade"], stroke="none"))
            els.append(sk.path(_ellipse_ring_d(64, 64, 40.0, 40.0), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 3"))
        return els

    # Honeycomb / UIP / NSIP / Traction Bronchiolectasis hexagonal cyst lattice
    hex_centers = [
        (44, 42), (68, 42), (90, 44),
        (36, 64), (60, 64), (84, 64),
        (46, 86), (70, 86), (91, 84),
    ]
    for idx, (hx, hy) in enumerate(hex_centers):
        rr = cyst_r * (1.15 if (pattern == "traction" and idx in (3, 4)) else 0.95)
        pts = sk.regular_polygon_pts(hx, hy, rr, 6, rot_deg=30.0)
        els.append(sk.polygon(pts, fill=WHITE, stroke=p["stroke"], sw=wall_sw, role="contour"))
        if pattern == "nsip":
            # Uniform interstitial cellular infiltrate dots along septa
            els.append(sk.circle(hx, hy, rr * 0.48, fill=p2["tint"], stroke=p2["shade"], sw=0.9, role="detail"))

    # Thickened fibrotic collagen bundles weaving between cysts
    fib_cmds: List[str] = []
    for k in range(collagen_density):
        fy = 26 + k * 15.0
        fib_cmds.append(f"M 21 {sk.fmt(fy)} Q 44 {sk.fmt(fy + 5)}, 64 {sk.fmt(fy - 3)} Q 86 {sk.fmt(fy - 7)}, 107 {sk.fmt(fy + 2)}")
    els.append(sk.path(" ".join(fib_cmds), fill="none", stroke=p2["shade"], sw=1.15, role="detail"))

    # Active fibroblastic foci (spindle myofibroblast domes)
    foci_coords = [(48, 53), (76, 75), (34, 82), (82, 34)][:n_foci]
    for fx, fy in foci_coords:
        els.append(sk.ellipse(fx, fy, 7.2, 4.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


# 22. Emphysema Alveolar Wall Destruction & Expiratory Airway Collapse
def draw_emphysema_destruction(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    subtype = cfg.get("subtype", "centrilobular")  # centrilobular | panlobular | paraseptal | bulla | collapse
    ruptures = int(cfg.get("ruptures", 5))
    bulla_r = float(cfg.get("bulla_r", 24.0))
    tether_n = int(cfg.get("tether_n", 4))

    # Secondary pulmonary lobule hexagonal boundary
    outer_hex = sk.regular_polygon_pts(64, 64, 46.0, 6, rot_deg=0.0)
    els.append(sk.polygon(outer_hex, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    if subtype == "collapse":
        # Small bronchiole collapsing on expiration due to lost elastic radial tethers
        els.append(sk.ellipse(64, 64, 22.0, 9.5, fill=WHITE, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(sk.ellipse(64, 64, 16.0, 4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="detail"))
        # Broken radial elastic fibers
        for k in range(6):
            ang = math.radians(k * 60.0 + 15.0)
            x0, y0 = 64 + 24 * math.cos(ang), 64 + 14 * math.sin(ang)
            x1, y1 = 64 + 38 * math.cos(ang), 64 + 34 * math.sin(ang)
            dash = "3 3" if k >= tether_n else None
            els.append(sk.line(x0, y0, x1, y1, stroke=p2["stroke"], sw=1.15, role="detail", dash=dash))
        # External compressive pleural arrows
        els.extend(_arrow_els(64, 26, 64, 47, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.3))
        els.extend(_arrow_els(64, 102, 64, 81, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.3))
        return els

    # Enlarged coalescent emphysematous airspace cavity
    br = _c(bulla_r, 15.0, 32.0)
    if subtype == "paraseptal":
        els.append(sk.circle(80, 48, br * 0.82, fill=WHITE, stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(sk.circle(78, 76, br * 0.65, fill=WHITE, stroke=p2["stroke"], sw=1.35, role="contour"))
    elif subtype == "bulla":
        els.append(sk.circle(64, 64, br, fill=WHITE, stroke=p2["stroke"], sw=1.5, role="contour"))
        els.append(sk.path(_ellipse_ring_d(64, 64, br - 5.5, br - 5.5), fill="none", stroke=p2["base"], sw=0.95, role="detail", dash="4 2"))
    else:
        # Centrilobular or Panlobular coalescent irregular lumen
        els.append(sk.circle(64, 64, br, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))
        if subtype == "panlobular":
            els.append(sk.circle(46, 54, 14.0, fill=WHITE, stroke="none"))
            els.append(sk.circle(82, 74, 14.0, fill=WHITE, stroke="none"))

    # Broken / severed alveolar septal stubs projecting inward
    stub_cmds: List[str] = []
    for k in range(max(3, ruptures)):
        ang = math.radians(k * (360.0 / max(3, ruptures)) + 20.0)
        x0, y0 = 64 + br * math.cos(ang), 64 + br * math.sin(ang)
        x1, y1 = 64 + (br - 9.5) * math.cos(ang), 64 + (br - 9.5) * math.sin(ang)
        stub_cmds.append(f"M {_fmt(x0)} {_fmt(y0)} L {_fmt(x1)} {_fmt(y1)}")
    els.append(sk.path(" ".join(stub_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Neutrophil elastase / macrophage protease dots attacking septum
    dpts = [(64 + (br - 11) * math.cos(math.radians(k * 72)), 64 + (br - 11) * math.sin(math.radians(k * 72))) for k in range(4)]
    els.append(sk.path(_circles_d(dpts, 2.2), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    # Interlobular venule & lymphatic landmarks at lobule corners + centrilobular bronchiole ring
    els.append(sk.path(_circles_d(outer_hex, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(sk.circle(64, 64, 4.5, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    els.append(sk.circle(64, 64, 1.8, fill=WHITE, stroke="none"))
    els.append(sk.path(_ellipse_ring_d(64, 64, 38.5, 38.5), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 3"))
    return els


# 23. Spirometry Flow-Volume Loops (Obstructive, Restrictive, Upper Airway)
def draw_spirometry_flow_volume(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pattern = cfg.get("pattern", "normal")  # normal | copd_scoop | asthma_bd | restrictive | fixed_uao | var_extra | var_intra
    pef_y = float(cfg.get("pef_y", 26.0))
    scoop = float(cfg.get("scoop", 0.0))  # concavity of expiratory limb
    fvc_w = float(cfg.get("fvc_w", 72.0))
    insp_depth = float(cfg.get("insp_depth", 24.0))
    show_normal_ghost = bool(cfg.get("show_normal_ghost", True))

    # Plot frame with horizontal zero-flow midline at y=68
    x0, y0, x1, y1 = 20.0, 18.0, 108.0, 106.0
    y_zero = 68.0
    els.extend(_axes_frame(x0, y0, x1, y1, P["lab_graphite"], grid_x=4, grid_y=4, ticks=True))
    els.append(sk.line(x0, y_zero, x1, y_zero, stroke=P["lab_graphite"]["stroke"], sw=1.25, role="contour"))

    # Ghost predicted normal flow-volume loop (TLC left x=26, RV right x=98)
    if show_normal_ghost and pattern != "normal":
        els.append(sk.path(
            "M 26 68 L 36 24 L 98 68 C 82 96, 42 96, 26 68 Z",
            fill="none", stroke=P["lab_graphite"]["base"], sw=1.1, role="detail", dash="3 2",
        ))

    # Active flow-volume loop
    vx0 = 26.0 if pattern != "restrictive" else 42.0
    vx1 = _c(vx0 + fvc_w, vx0 + 24.0, 103.0)
    pef_x = vx0 + (vx1 - vx0) * 0.16
    py_pk = _c(pef_y, 22.0, 58.0)

    if pattern == "fixed_uao":
        # Flattened plateau on both expiratory AND inspiratory limbs
        exp_d = f"M {_fmt(vx0)} 68 L {_fmt(vx0 + 8)} 46 L {_fmt(vx1 - 8)} 46 L {_fmt(vx1)} 68"
        ins_d = f"L {_fmt(vx1 - 8)} 86 L {_fmt(vx0 + 8)} 86 L {_fmt(vx0)} 68 Z"
    elif pattern == "var_extra":
        # Flattened inspiratory plateau, normal expiratory peak
        exp_d = f"M {_fmt(vx0)} 68 L {_fmt(pef_x)} {_fmt(py_pk)} L {_fmt(vx1)} 68"
        ins_d = f"L {_fmt(vx1 - 8)} 84 L {_fmt(vx0 + 8)} 84 L {_fmt(vx0)} 68 Z"
    elif pattern == "var_intra":
        # Flattened expiratory plateau, normal rounded inspiratory curve
        exp_d = f"M {_fmt(vx0)} 68 L {_fmt(vx0 + 8)} 46 L {_fmt(vx1 - 8)} 46 L {_fmt(vx1)} 68"
        ins_d = f"C {_fmt(vx1 - 12)} {_fmt(68 + insp_depth)}, {_fmt(vx0 + 12)} {_fmt(68 + insp_depth)}, {_fmt(vx0)} 68 Z"
    else:
        # Normal / COPD scooped / Asthma / Restrictive
        mid_x = 0.5 * (pef_x + vx1)
        mid_y = 0.5 * (py_pk + 68.0) + scoop * 18.0
        exp_d = f"M {_fmt(vx0)} 68 L {_fmt(pef_x)} {_fmt(py_pk)} Q {_fmt(mid_x - 4)} {_fmt(mid_y)}, {_fmt(vx1)} 68"
        ins_d = f"C {_fmt(vx1 - 12)} {_fmt(68 + insp_depth)}, {_fmt(vx0 + 12)} {_fmt(68 + insp_depth)}, {_fmt(vx0)} 68 Z"

    els.append(sk.path(exp_d + " " + ins_d, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))

    if pattern == "asthma_bd":
        # Post-bronchodilator improved outer curve
        els.append(sk.path(
            f"M {_fmt(vx0)} 68 L {_fmt(pef_x)} {_fmt(max(22.0, py_pk - 12.0))} "
            f"Q {_fmt(0.5 * (pef_x + vx1))} 46, {_fmt(vx1)} 68",
            fill="none", stroke=p2["stroke"], sw=1.45, role="contour", dash="4 2",
        ))
        els.extend(_arrow_els(pef_x + 16, 56, pef_x + 16, 38, stroke=p2["stroke"], sw=1.15, head=3.0))

    # PEF & FVC marker dots + clockwise flow direction arrows
    els.append(sk.circle(pef_x, py_pk if pattern not in ("fixed_uao", "var_intra") else 46, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    els.extend(_arrow_els(54, 62, 70, 62, stroke=p["stroke"], sw=1.05, head=2.8))
    els.extend(_arrow_els(70, 74, 54, 74, stroke=p2["stroke"], sw=1.05, head=2.8))
    return els


# 24. Mechanical Ventilation Circuit & Lung Delivery
def draw_mechanical_ventilator(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    vent_mode = cfg.get("vent_mode", "vc_cmv")  # vc_cmv | pc_cmv | peep | niv_mask | hfov | prone
    wave_type = cfg.get("wave_type", "square")  # square | decel | sine | biphasic
    peep_h = float(cfg.get("peep_h", 5.0))
    lung_inflate = float(cfg.get("lung_inflate", 1.0))

    # Ventilator console box on left
    els.append(sk.rect(18, 24, 34, 76, rx=4.5, fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.45, role="contour"))
    # Monitor display screen inside console
    els.append(sk.rect(22, 30, 26, 24, rx=2.5, fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
    # Ventilator airway pressure / flow waveform on screen
    if wave_type == "square":
        wf = [(24, 50), (28, 50), (28, 36), (39, 36), (39, 50 - peep_h * 0.5), (46, 50 - peep_h * 0.5)]
    elif wave_type == "decel":
        wf = [(24, 50), (28, 34), (39, 44), (39, 50), (46, 50)]
    elif wave_type == "sine":
        wf = [(24 + k * 2.2, 42 - 7 * math.sin(k * 1.4)) for k in range(11)]
    else:  # biphasic APRV
        wf = [(24, 36), (36, 36), (37, 49), (39, 36), (46, 36)]
    els.append(sk.path(_poly_d(wf, closed=False), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    # Control dials & PEEP valve gauge
    els.append(sk.path(_circles_d([(28, 66), (42, 66), (28, 82), (42, 82)], 3.8), fill=p["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.0, role="detail"))

    # Inspiratory limb (upper) & Expiratory limb (lower) corrugated tubing meeting at Y-piece
    els.append(sk.path("M 52 44 C 62 44, 66 52, 76 58", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(sk.path("M 52 78 C 62 78, 66 68, 76 62", fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
    # Humidifier / HEPA filter cartridge on inspiratory limb
    els.append(sk.rect(58, 38, 9, 12, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Endotracheal tube with inflated cuff OR NIV face mask interface
    if vent_mode == "niv_mask":
        els.append(sk.polygon([(76, 54), (86, 46), (86, 74), (76, 66)], fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    else:
        els.append(sk.path("M 76 60 L 92 60 L 92 70", fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.6, role="contour"))
        # Inflated ETT cuff balloon
        els.append(sk.ellipse(92, 69, 4.8, 3.0, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.05, role="detail"))

    # Bilateral lung compliance bellows on right
    lw = _c(12.0 * lung_inflate, 8.5, 14.5)
    lh = _c(24.0 * lung_inflate, 16.0, 29.0)
    els.append(sk.ellipse(84, 88, lw * 0.72, lh * 0.65, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(sk.ellipse(100, 88, lw * 0.72, lh * 0.65, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Flow direction arrows on inspiratory/expiratory limbs
    els.extend(_arrow_els(56, 33, 68, 33, stroke=p["stroke"], sw=1.05, head=2.8))
    els.extend(_arrow_els(68, 86, 56, 86, stroke=p2["stroke"], sw=1.05, head=2.8))
    return els


# 25. ECMO (Extracorporeal Membrane Oxygenation) Circuit
def draw_ecmo_oxygenator(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    ecmo_mode = cfg.get("ecmo_mode", "vv")  # vv | va | vav | ecco2r | double_lumen
    n_fibers = int(cfg.get("n_fibers", 6))
    sweep_arrows = bool(cfg.get("sweep_arrows", True))
    heat_exch = bool(cfg.get("heat_exch", True))

    # Venous drainage cannula & deoxygenated inflow circuit (bottom-left -> pump)
    els.append(sk.path(
        "M 20 82 L 36 82 C 44 82, 46 76, 46 70",
        fill="none", stroke=p2["stroke"], sw=1.6, role="contour",
    ))
    # Centrifugal blood pump head (bottom center-left)
    els.append(sk.circle(46, 58, 12.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.5, role="contour"))
    # Impeller rotor blades inside pump
    els.append(sk.path(
        "M 46 49 L 46 67 M 37 58 L 55 58 M 40 52 L 52 64 M 52 52 L 40 64",
        fill="none", stroke=p2["stroke"], sw=1.1, role="detail",
    ))
    els.append(sk.circle(46, 58, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Pump outflow -> Hollow-fiber membrane oxygenator housing (right-center)
    els.append(sk.path("M 58 58 L 69 58", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    els.append(sk.rect(69, 34, 34, 48, rx=5.5, fill=WHITE, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour"))
    # Hollow-fiber polymethylpentene membrane cross-grid inside oxygenator
    fcmds: List[str] = []
    for k in range(n_fibers):
        fx = 74 + k * (24.0 / max(1, n_fibers - 1))
        fcmds.append(f"M {sk.fmt(fx)} 38 L {sk.fmt(fx)} 78")
    els.append(sk.path(" ".join(fcmds), fill="none", stroke=P["sage_teal"]["base"], sw=1.1, role="detail"))
    # Oxygenation gradient zone (left half venous p2, right half arterial p)
    els.append(sk.rect(71, 36, 15, 44, rx=2.5, fill=p2["tint"], stroke="none"))
    els.append(sk.rect(86, 36, 15, 44, rx=2.5, fill=p["tint"], stroke="none"))
    els.append(sk.path(" ".join(fcmds), fill="none", stroke=P["sage_teal"]["stroke"], sw=1.0, role="detail"))

    # Sweep gas inlet (top) & CO2 exhaust (bottom) ports
    if sweep_arrows:
        els.extend(_arrow_els(86, 18, 86, 33, stroke=P["sage_teal"]["stroke"], sw=1.25, head=3.3))
        els.extend(_arrow_els(86, 83, 86, 98, stroke=P["lab_graphite"]["stroke"], sw=1.15, head=3.2, dash="3 2"))

    # Oxygenated arterial return cannula looping back to patient (top)
    els.append(sk.path(
        "M 103 48 C 110 48, 110 26, 98 26 L 32 26 C 22 26, 20 34, 20 44",
        fill="none", stroke=p["stroke"], sw=1.6, role="contour",
    ))
    els.extend(_arrow_els(62, 26, 44, 26, stroke=p["stroke"], sw=1.15, head=3.2))

    # Patient vascular target node on far left (VV vs VA vs VAV vs ECCO2R)
    if ecmo_mode == "va":
        els.append(sk.rect(16, 44, 11, 14, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(sk.rect(16, 74, 11, 16, rx=3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif ecmo_mode == "vav":
        els.append(sk.path("M 32 26 L 24 58", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(sk.circle(21, 58, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(sk.circle(21, 82, 5.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))
    elif ecmo_mode == "ecco2r":
        # Low-flow single dual-lumen venous ECCO2R catheter + high-sweep CO2 scrubbing bubbles
        els.append(sk.rect(17, 50, 9, 34, rx=4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(sk.line(21.5, 52, 21.5, 82, stroke=P["sage_teal"]["stroke"], sw=1.2, role="detail", dash="2 2"))
        els.append(sk.path(_circles_d([(80, 92), (92, 95), (86, 102)], 2.1), fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=0.85, role="detail"))
    else:
        # Venous bicaval / dual-lumen cannula box
        els.append(sk.rect(16, 44, 10, 46, rx=4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(sk.line(21, 46, 21, 88, stroke=p["stroke"], sw=1.25, role="detail"))

    if heat_exch:
        els.append(sk.rect(50, 90, 20, 12, rx=3.0, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="detail"))
        els.append(sk.path("M 53 96 Q 57 92, 60 96 Q 63 100, 67 96", fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.05, role="detail"))
    return els


# 26. Pleural Cavity, Diaphragm Mechanics, Pneumothorax & Effusion
def draw_pleural_mechanics(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "inspiration")  # inspiration | expiration | pneumothorax | tension_ptx | effusion | chest_tube | empyema
    diaph_y = float(cfg.get("diaph_y", 94.0))
    collapse = float(cfg.get("collapse", 0.0))  # 0..0.75 right-lung collapse
    effusion_h = float(cfg.get("effusion_h", 0.0))
    shift_x = float(cfg.get("shift_x", 0.0))  # mediastinal shift

    # Thoracic cage rib-arch shell
    els.append(sk.path(
        "M 34 22 C 20 34, 18 76, 22 98 L 106 98 C 110 76, 108 34, 94 22 C 80 17, 48 17, 34 22 Z",
        fill=TISSUE_LIGHT, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour",
    ))
    # Rib cross-section notches on lateral chest walls
    rib_pts = [(19, y) for y in (38, 52, 66, 80)] + [(109, y) for y in (38, 52, 66, 80)]
    els.append(sk.path(_circles_d(rib_pts, 2.2), fill=WHITE, stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))

    # Diaphragm muscular dome (flattens on inspiration, domes up on expiration)
    dy = _c(diaph_y, 82.0, 103.0)
    els.append(sk.path(
        f"M 22 98 Q 44 {sk.fmt(dy - 10)}, 64 {sk.fmt(dy - 4)} Q 84 {sk.fmt(dy - 10)}, 106 98",
        fill="none", stroke=p2["stroke"], sw=1.6, role="contour",
    ))

    # Trachea, main bronchi & mediastinal midline (shifted in tension pneumothorax)
    mx = _c(64.0 + shift_x, 54.0, 74.0)
    els.append(sk.line(mx, 20, mx, 52, stroke=P["lab_graphite"]["stroke"], sw=1.5, role="contour"))
    els.append(sk.path(f"M {sk.fmt(mx)} 50 L {sk.fmt(mx - 8)} 56 M {sk.fmt(mx)} 50 L {sk.fmt(mx + 8)} 56", fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.2, role="detail"))
    # Mediastinal cardiac silhouette anchor
    els.append(sk.ellipse(mx + 2, 74, 5.5, 8.5, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["shade"], sw=1.0, role="detail"))

    # Left lung (viewer right) — normal reference
    els.append(sk.path(
        f"M {sk.fmt(mx + 4)} 34 C {sk.fmt(mx + 22)} 34, 102 52, 100 88 Q 84 {sk.fmt(dy - 10)}, {sk.fmt(mx + 4)} 86 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
    ))

    # Right lung (viewer left) — normal, collapsed (pneumothorax), or displaced by effusion
    if collapse > 0.1:
        r_cx = _c(mx - 12.0, 38.0, 56.0)
        r_rx = _c(16.0 * (1.0 - collapse * 0.65), 6.0, 15.0)
        r_ry = _c(24.0 * (1.0 - collapse * 0.45), 11.0, 22.0)
        els.append(sk.ellipse(r_cx, 58, r_rx, r_ry, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Air pocket pressure arrows in pleural space
        els.extend(_arrow_els(26, 48, r_cx - r_rx - 2, 54, stroke=p2["stroke"], sw=1.2, head=3.2))
        els.extend(_arrow_els(26, 68, r_cx - r_rx - 2, 64, stroke=p2["stroke"], sw=1.2, head=3.2))
        if mode == "tension_ptx":
            els.extend(_arrow_els(mx - 6, 44, mx + 10, 44, stroke=P["terracotta"]["stroke"], sw=1.35, head=3.5))
    else:
        els.append(sk.path(
            f"M {sk.fmt(mx - 4)} 34 C {sk.fmt(mx - 22)} 34, 26 52, 28 88 Q 44 {sk.fmt(dy - 10)}, {sk.fmt(mx - 4)} 86 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
        ))

    # Pleural effusion fluid meniscus or loculated empyema
    if effusion_h > 1.0:
        ey = _c(92.0 - effusion_h, 52.0, 88.0)
        els.append(sk.path(
            f"M 24 {sk.fmt(ey)} Q 38 {sk.fmt(ey + 6)}, {sk.fmt(mx - 4)} {sk.fmt(ey + 4)} "
            f"L {sk.fmt(mx - 4)} 92 L 24 92 Z",
            fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour",
        ))
        if mode == "empyema":
            els.append(sk.line(38, ey + 5, 38, 92, stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail", dash="2 2"))

    # Intercostal chest tube thoracostomy drain
    if mode == "chest_tube":
        els.append(sk.path("M 16 74 L 42 54", fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.6, role="contour"))
        els.append(sk.rect(16, 86, 14, 16, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail"))

    # Diaphragmatic excursion arrows for inspiration/expiration
    if mode == "inspiration":
        els.extend(_arrow_els(44, 84, 44, 98, stroke=p2["stroke"], sw=1.2, head=3.0))
        els.extend(_arrow_els(84, 84, 84, 98, stroke=p2["stroke"], sw=1.2, head=3.0))
    elif mode == "expiration":
        els.extend(_arrow_els(44, 98, 44, 82, stroke=p2["stroke"], sw=1.2, head=3.0))
        els.extend(_arrow_els(84, 98, 84, 82, stroke=p2["stroke"], sw=1.2, head=3.0))
    return els


# 27. Oxygen-Hemoglobin Dissociation Curve & Bohr/Haldane Shifts
def draw_o2_hb_dissociation(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    p50 = float(cfg.get("p50", 27.0))  # normal 27 mmHg; left shift ~18, right shift ~38
    hill_n = float(cfg.get("hill_n", 2.7))  # 2.7 sigmoidal Hb, 1.0 hyperbolic myoglobin
    y_max_frac = float(cfg.get("y_max_frac", 1.0))  # <1.0 for anemia / CO content drop
    show_normal = bool(cfg.get("show_normal", True))
    shift_dir = cfg.get("shift_dir", "none")  # none | right | left | down

    x0, y0, x1, y1 = 22.0, 20.0, 108.0, 102.0
    els.extend(_axes_frame(x0, y0, x1, y1, P["lab_graphite"], grid_x=4, grid_y=4, ticks=True))

    def hill_pts(p50_v: float, n_v: float, ymax: float) -> List[Tuple[float, float]]:
        pts_o: List[Tuple[float, float]] = []
        for i in range(33):
            po2 = 100.0 * i / 32.0
            sat = (po2 ** n_v) / (po2 ** n_v + p50_v ** n_v) if po2 > 0 else 0.0
            xx = x0 + (x1 - x0) * (po2 / 100.0)
            yy = y1 - (y1 - y0 - 4.0) * sat * ymax
            pts_o.append((_c(xx), _c(yy)))
        return pts_o

    # Normal reference curve (P50=27, n=2.7)
    if show_normal:
        norm_pts = hill_pts(27.0, 2.7, 1.0)
        els.append(sk.path(_poly_d(norm_pts, closed=False), fill="none", stroke=P["lab_graphite"]["base"], sw=1.15, role="detail", dash="3 2"))

    # Active curve + subtle area fill
    cur_pts = hill_pts(p50, hill_n, y_max_frac)
    els.append(sk.polygon([(x0, y1)] + cur_pts + [(x1, y1)], fill=p["tint"], stroke="none"))
    els.append(sk.path(_poly_d(cur_pts, closed=False), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # P50 dashed crosshair marker
    p50_x = _c(x0 + (x1 - x0) * (p50 / 100.0), 25.0, 104.0)
    p50_y = _c(y1 - (y1 - y0 - 4.0) * 0.5 * y_max_frac, 24.0, 98.0)
    els.append(sk.path(
        f"M {sk.fmt(x0)} {sk.fmt(p50_y)} L {sk.fmt(p50_x)} {sk.fmt(p50_y)} L {sk.fmt(p50_x)} {sk.fmt(y1)}",
        fill="none", stroke=p2["stroke"], sw=1.05, role="detail", dash="3 2",
    ))
    els.append(sk.circle(p50_x, p50_y, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Shift direction arrow
    if shift_dir == "right":
        els.extend(_arrow_els(44, 62, 64, 62, stroke=p2["stroke"], sw=1.3, head=3.5))
    elif shift_dir == "left":
        els.extend(_arrow_els(62, 62, 42, 62, stroke=p2["stroke"], sw=1.3, head=3.5))
    elif shift_dir == "down":
        els.extend(_arrow_els(78, 30, 78, 52, stroke=p2["stroke"], sw=1.3, head=3.5))
    return els


# 28. Pulmonary Circulation, V/Q Mismatch & Pulmonary Hypertension Remodeling
def draw_vq_pulmonary_vascular(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "vq_normal")  # vq_normal | shunt | dead_space | hpv | pe_embolus | pah_remodel
    v_open = float(cfg.get("v_open", 1.0))
    q_open = float(cfg.get("q_open", 1.0))

    if mode == "pah_remodel":
        # Concentric pulmonary arteriole muscular hypertrophy & plexiform obliteration
        wall = float(cfg.get("wall", 14.0))
        els.append(sk.circle(64, 64, 42.0, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(sk.circle(64, 64, 34.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        r_in = _c(34.0 - wall, 7.0, 26.0)
        els.append(sk.circle(64, 64, r_in, fill=WHITE, stroke=p2["stroke"], sw=1.45, role="contour"))
        # Onion-skin concentric intimal rings
        rr_mid = (34.0 + r_in) * 0.5
        els.append(sk.path(_ellipse_ring_d(64, 64, rr_mid, rr_mid), fill="none", stroke=p["shade"], sw=1.05, role="detail", dash="4 2"))
        # Plexiform endothelial channels if severe
        if wall > 18.0:
            cpts = [(64 + 4 * math.cos(a), 64 + 4 * math.sin(a)) for a in (0, 2.1, 4.2)]
            els.append(sk.path(_circles_d(cpts, 2.2), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        # Smooth muscle cell nuclei in hypertrophied media
        mpts = [(64 + 27 * math.cos(math.radians(k * 45)), 64 + 27 * math.sin(math.radians(k * 45))) for k in range(8)]
        els.append(sk.path(_circles_d(mpts, 2.2), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        # Adventitial fibroblast nuclei, internal elastic lamina & central luminal RBCs
        apts = [(64 + 38 * math.cos(math.radians(k * 60 + 30)), 64 + 38 * math.sin(math.radians(k * 60 + 30))) for k in range(6)]
        els.append(sk.path(_circles_d(apts, 1.8), fill=TISSUE_DARK, stroke=p["stroke"], sw=0.8, role="detail"))
        els.append(sk.path(_ellipse_ring_d(64, 64, min(33.0, r_in + 3.0), min(33.0, r_in + 3.0)), fill="none", stroke=p2["base"], sw=0.9, role="detail", dash="2 2"))
        els.append(sk.circle(64, 64, min(3.2, r_in * 0.45), fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=0.9, role="detail"))
        return els

    # V/Q Functional Alveolar-Capillary Unit (Ventilation airway top, Perfusion vessel bottom)
    # Airway bronchiole leading into alveolus
    aw = _c(4.0 + v_open * 7.0, 3.5, 11.5)
    els.append(sk.rect(64 - aw, 18, 2 * aw, 24, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(sk.circle(64, 58, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(sk.circle(64, 58, 17.5, fill=WHITE, stroke="none"))

    # Capillary arc wrapping beneath alveolus (venous left p2 -> arterial right terracotta)
    cw = _c(3.5 + q_open * 5.0, 3.0, 9.0)
    els.append(sk.path(
        f"M 18 92 L 38 92 Q 64 78, 90 92 L 110 92",
        fill="none", stroke=p2["stroke"], sw=1.55, role="contour",
    ))
    els.append(sk.path(
        f"M 18 {sk.fmt(92 + cw)} L 38 {sk.fmt(92 + cw)} Q 64 {sk.fmt(78 + cw)}, 90 {sk.fmt(92 + cw)} L 110 {sk.fmt(92 + cw)}",
        fill="none", stroke=P["terracotta"]["stroke"] if v_open > 0.3 else p2["stroke"], sw=1.55, role="contour",
    ))

    # Blockages & physiological responses
    if mode == "shunt":
        # Complete airway obstruction plug -> venous blood bypasses unoxygenated
        els.append(sk.rect(56, 26, 16, 9, rx=2.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.2, role="contour"))
        els.extend(_arrow_els(24, 96, 102, 96, stroke=p2["stroke"], sw=1.25, head=3.3))
    elif mode in ("dead_space", "pe_embolus"):
        # Thromboembolus blocking pulmonary arteriole
        els.append(sk.ellipse(34, 95, 7.5, 4.5, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.3, role="contour"))
        els.extend(_arrow_els(64, 20, 64, 52, stroke=p["stroke"], sw=1.25, head=3.2))
    elif mode == "hpv":
        # Hypoxic pulmonary vasoconstriction arrows pinching arteriole
        els.extend(_arrow_els(36, 78, 36, 90, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=3.0))
        els.extend(_arrow_els(36, 110, 36, 100, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=3.0))
        els.append(sk.circle(64, 58, 12.0, fill=p2["tint"], stroke="none"))
    else:
        els.extend(_arrow_els(64, 20, 64, 50, stroke=p["stroke"], sw=1.2, head=3.2))
        els.extend(_arrow_els(24, 96, 52, 90, stroke=p2["stroke"], sw=1.2, head=3.0))
        els.extend(_arrow_els(74, 90, 104, 96, stroke=P["terracotta"]["stroke"], sw=1.2, head=3.0))
    return els


# ===========================================================================
# PART C: RENAL PHYSIOLOGY & NEPHROLOGY RENDERERS (12 Archetypes)
# ===========================================================================

# 29. Whole Kidney Coronal Cross-Section (Cortex, Medulla, Pyramids, Pelvis, Hilum)
def draw_whole_kidney_section(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "normal")  # normal | pkd | hydronephrosis | stone | rcc_mass | atrophy | papillary_necrosis
    n_pyramids = int(cfg.get("n_pyramids", 5))
    cortex_thin = float(cfg.get("cortex_thin", 0.0))
    pelvis_scale = float(cfg.get("pelvis_scale", 1.0))

    # Bean-shaped renal fibrous capsule + outer cortex
    cx_shift = 2.0
    els.append(sk.path(
        f"M 56 20 C 26 20, 18 46, 20 66 C 22 92, 34 108, 60 108 "
        f"C 82 108, 92 94, 90 78 C 88 72, 82 70, 82 64 C 82 58, 88 54, 90 46 "
        f"C 92 30, 78 20, 56 20 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour",
    ))
    # Inner cortical-medullary boundary contour
    c_off = _c(7.5 - cortex_thin * 4.0, 3.0, 8.5)
    els.append(sk.path(
        f"M 55 {sk.fmt(20 + c_off)} C {sk.fmt(26 + c_off)} {sk.fmt(22 + c_off)}, {sk.fmt(22 + c_off)} 48, {sk.fmt(24 + c_off)} 66 "
        f"C {sk.fmt(26 + c_off)} 88, 38 {sk.fmt(106 - c_off)}, 59 {sk.fmt(106 - c_off)} "
        f"C 74 {sk.fmt(106 - c_off)}, 82 94, 80 80 L 74 64 L 80 46 C 82 32, 72 {sk.fmt(20 + c_off)}, 55 {sk.fmt(20 + c_off)} Z",
        fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.0, role="detail",
    ))

    # Renal artery (upper) & renal vein (lower) entering hilum on right
    els.append(sk.path("M 80 54 L 110 50 L 110 56 L 80 60 Z", fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.15, role="contour"))
    els.append(sk.path("M 80 62 L 110 61 L 110 67 L 80 68 Z", fill=P["slate_blue"]["base"], stroke=P["slate_blue"]["stroke"], sw=1.15, role="contour"))

    # Renal pelvis & ureter descending inferiorly from hilum
    ps = _c(pelvis_scale, 0.85, 1.55)
    els.append(sk.path(
        f"M 62 {sk.fmt(64 - 11 * ps)} C 72 {sk.fmt(64 - 12 * ps)}, 84 {sk.fmt(64 - 4 * ps)}, 92 74 "
        f"L 98 110 L 90 110 L 85 78 C 80 73, 70 {sk.fmt(64 + 12 * ps)}, 62 {sk.fmt(64 + 10 * ps)} Z",
        fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.35, role="contour",
    ))

    # Medullary renal pyramids radiating toward minor calyces
    pyr_angles = [-125, -155, 180, 155, 125][:n_pyramids] if n_pyramids <= 5 else [-120, -145, -170, 165, 140, 115]
    for ang_d in pyr_angles:
        a = math.radians(ang_d)
        a1 = math.radians(ang_d - 12.0)
        a2 = math.radians(ang_d + 12.0)
        tip = (64 + 10 * ps * math.cos(a), 64 + 10 * ps * math.sin(a))
        b1 = (60 + 30 * math.cos(a1), 64 + 34 * math.sin(a1))
        b2 = (60 + 30 * math.cos(a2), 64 + 34 * math.sin(a2))
        els.append(sk.polygon([tip, b1, b2], fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))

    # Pathology overlays
    if mode == "pkd":
        # Multiple fluid-filled polycystic kidney cysts distorting parenchyma
        cysts = [(34, 42, 8.5), (56, 32, 7.5), (30, 68, 9.0), (44, 92, 8.0), (70, 88, 7.0), (48, 56, 6.5)]
        for x, y, r in cysts:
            els.append(sk.circle(x, y, r, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    elif mode == "stone":
        # Staghorn / pelvic renal calculus
        els.append(sk.polygon([(64, 58), (74, 54), (78, 66), (72, 74), (62, 68)], fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.3, role="contour"))
    elif mode == "rcc_mass":
        # Upper-pole solid cortical renal cell carcinoma mass
        els.append(sk.circle(54, 30, 12.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(sk.circle(51, 28, 5.0, fill=P["muted_ochre"]["tint"], stroke="none"))
    elif mode == "papillary_necrosis":
        # Sloughed necrotic medullary papillae tips
        ppts = [(54, 52), (50, 64), (54, 76)]
        els.append(sk.path(_circles_d(ppts, 3.0), fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))
    return els


# 30. Complete Functional Nephron (Glomerulus, PCT, Loop of Henle, DCT, Collecting Duct)
def draw_nephron_complete(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    nephron_type = cfg.get("nephron_type", "juxtamedullary")  # cortical | juxtamedullary
    highlight = cfg.get("highlight", "none")  # none | glom | pct | loop | dct | cd
    loop_bot = 106.0 if nephron_type == "juxtamedullary" else 82.0
    show_zone_line = bool(cfg.get("show_zone_line", True))
    pct_amp = float(cfg.get("pct_amp", 7.0))
    dct_amp = float(cfg.get("dct_amp", 6.0))
    vasa_recta = bool(cfg.get("vasa_recta", False))

    # Cortico-medullary junction horizon line
    if show_zone_line:
        els.append(sk.line(16, 62, 112, 62, stroke=TISSUE_DARK, sw=1.05, role="detail", dash="4 3"))

    # Bowman's capsule cup + coiled glomerular capillary tuft (top-left)
    gx, gy = 30.0, 34.0
    els.append(sk.circle(gx, gy, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Glomerular capillary knot inside Bowman's space
    els.append(sk.path(
        f"M {sk.fmt(gx - 12)} {sk.fmt(gy - 4)} C {sk.fmt(gx - 4)} {sk.fmt(gy - 9)}, {sk.fmt(gx + 5)} {sk.fmt(gy - 7)}, {sk.fmt(gx + 4)} {sk.fmt(gy)} "
        f"C {sk.fmt(gx + 3)} {sk.fmt(gy + 7)}, {sk.fmt(gx - 6)} {sk.fmt(gy + 7)}, {sk.fmt(gx - 4)} {sk.fmt(gy + 1)} "
        f"C {sk.fmt(gx - 2)} {sk.fmt(gy - 3)}, {sk.fmt(gx + 6)} {sk.fmt(gy + 5)}, {sk.fmt(gx - 12)} {sk.fmt(gy + 5)}",
        fill="none", stroke=P["terracotta"]["stroke"], sw=1.45, role="contour",
    ))

    # Proximal Convoluted Tubule (PCT) serpentine coils
    pct_col = p2["stroke"] if highlight == "pct" else p["stroke"]
    pct_d = (
        f"M 42 34 C 48 {sk.fmt(24 - pct_amp * 0.4)}, 56 {sk.fmt(24 - pct_amp * 0.4)}, 56 34 "
        f"C 56 {sk.fmt(44 + pct_amp * 0.4)}, 46 {sk.fmt(44 + pct_amp * 0.4)}, 48 52 "
        f"C 50 58, 56 58, 56 64"
    )
    els.append(sk.path(pct_d, fill="none", stroke=pct_col, sw=1.6, role="contour"))

    # Loop of Henle: thin descending limb -> hairpin bend -> thick ascending limb (TAL)
    loop_col = p2["stroke"] if highlight == "loop" else p["stroke"]
    els.append(sk.path(
        f"M 56 64 L 56 {sk.fmt(loop_bot - 5)} Q 62 {sk.fmt(loop_bot + 2)}, 68 {sk.fmt(loop_bot - 5)} L 68 62",
        fill="none", stroke=loop_col, sw=1.35, role="contour",
    ))
    # Thick ascending limb reinforcement from medulla back to cortex
    els.append(sk.line(68, 74 if nephron_type == "juxtamedullary" else 70, 68, 42, stroke=loop_col, sw=1.65, role="contour"))

    # Distal Convoluted Tubule (DCT) coils connecting to collecting duct
    dct_col = p2["stroke"] if highlight == "dct" else p["stroke"]
    dct_d = (
        f"M 68 42 C 68 {sk.fmt(30 - dct_amp * 0.3)}, 78 {sk.fmt(30 - dct_amp * 0.3)}, 78 40 "
        f"C 78 {sk.fmt(48 + dct_amp * 0.3)}, 88 {sk.fmt(48 + dct_amp * 0.3)}, 88 38 L 96 38"
    )
    els.append(sk.path(dct_d, fill="none", stroke=dct_col, sw=1.55, role="contour"))

    # Collecting Duct main vertical trunk + tributary stubs from neighboring nephrons
    cd_col = p2["stroke"] if highlight == "cd" else p["stroke"]
    els.append(sk.rect(95, 22, 7.5, 86, rx=3.2, fill=p["tint"], stroke=cd_col, sw=1.45, role="contour"))
    els.append(sk.path(
        "M 102.5 34 L 110 30 M 102.5 52 L 110 48 M 102.5 72 L 110 68",
        fill="none", stroke=cd_col, sw=1.25, role="detail",
    ))

    # Optional vasa recta peritubular capillary hairpin wrapping Loop of Henle
    if vasa_recta:
        els.append(sk.path(
            f"M 48 64 L 48 {sk.fmt(loop_bot - 8)} Q 62 {sk.fmt(loop_bot + 5)}, 76 {sk.fmt(loop_bot - 8)} L 76 64",
            fill="none", stroke=P["terracotta"]["base"], sw=1.1, role="detail", dash="3 2",
        ))

    # Highlight ring or flow arrows
    hl_map = {
        "glom": (30, 34, 15.0),
        "pct": (51, 38, 12.0),
        "loop": (62, 86, 12.5),
        "dct": (78, 40, 11.5),
        "cd": (98.5, 68, 11.5),
    }
    if highlight in hl_map:
        hx, hy, hr = hl_map[highlight]
        els.append(sk.path(_ellipse_ring_d(hx, hy, hr, hr), fill="none", stroke=p2["stroke"], sw=1.35, role="contour", dash="3 2"))
    els.extend(_arrow_els(98.7, 86, 98.7, 104, stroke=cd_col, sw=1.1, head=3.0))
    return els


# 31. Loop of Henle Countercurrent Multiplier & Medullary Osmotic Gradient
def draw_loop_henle_countercurrent(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gradient_bands = int(cfg.get("gradient_bands", 4))  # 3..5 medullary osmolality strata
    adh_active = bool(cfg.get("adh_active", True))
    loop_diuretic = bool(cfg.get("loop_diuretic", False))
    urea_recycle = bool(cfg.get("urea_recycle", True))
    vasa_recta = bool(cfg.get("vasa_recta", False))

    # Horizontal medullary osmotic gradient bands (300 -> 600 -> 900 -> 1200 mOsm/L)
    band_colors = [WHITE, p["tint"], TISSUE_LIGHT, p2["tint"], TISSUE_DARK]
    bh = 86.0 / max(3, gradient_bands)
    for k in range(gradient_bands):
        by = 20.0 + k * bh
        els.append(sk.rect(18, by, 92, bh, rx=1.5, fill=band_colors[min(k, len(band_colors) - 1)], stroke=TISSUE_DARK, sw=0.85, role="detail"))

    # Descending thin limb (left) -> hairpin -> Thick ascending limb (center)
    els.append(sk.path(
        "M 34 20 L 34 90 C 34 103, 62 103, 62 90 L 62 20",
        fill="none", stroke=p["stroke"], sw=1.6, role="contour",
    ))
    els.append(sk.path(
        "M 42 20 L 42 88 C 42 95, 54 95, 54 88 L 54 20",
        fill="none", stroke=p["stroke"], sw=1.35, role="contour",
    ))
    # Collecting duct column on right
    els.append(sk.rect(86, 20, 12, 86, rx=3.0, fill=WHITE, stroke=p2["stroke"], sw=1.45, role="contour"))

    # Water efflux arrows out of descending limb (leftward)
    for wy in (36, 56, 76):
        els.extend(_arrow_els(34, wy, 22, wy, stroke=P["slate_blue"]["stroke"], sw=1.15, head=2.9))
    # Active NaCl pumping arrows out of thick ascending limb (rightward)
    if not loop_diuretic:
        for ny in (36, 54, 72):
            els.extend(_arrow_els(62, ny, 76, ny, stroke=P["terracotta"]["stroke"], sw=1.2, head=2.9))
    else:
        # Loop diuretic X-blockade on TAL NKCC2
        els.append(sk.path("M 58 46 L 68 56 M 68 46 L 58 56", fill="none", stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))

    # ADH-mediated water reabsorption out of collecting duct
    if adh_active:
        for ay in (44, 66):
            els.extend(_arrow_els(86, ay, 74, ay, stroke=P["slate_blue"]["stroke"], sw=1.15, head=2.9, dash="2 2"))
    # Urea recycling arc from inner medullary collecting duct back into thin ascending limb
    if urea_recycle:
        els.append(sk.path("M 86 90 Q 74 96, 62 88", fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.25, role="detail", dash="3 2"))
        els.append(sk.circle(74, 92, 2.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    if cfg.get("uta_transporter", False):
        # UT-A1/UT-A3 facilitated urea carrier channels on inner medullary collecting duct
        els.append(sk.rect(82, 84, 8, 9, rx=2.2, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.extend(_arrow_els(86, 88, 66, 88, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.8))

    # Countercurrent flow direction indicators inside limbs
    els.extend(_arrow_els(38, 28, 38, 48, stroke=p["stroke"], sw=1.05, head=2.6))
    els.extend(_arrow_els(58, 64, 58, 44, stroke=p["stroke"], sw=1.05, head=2.6))
    if vasa_recta:
        els.append(sk.path("M 26 22 L 26 92 Q 30 98, 32 92", fill="none", stroke=P["terracotta"]["base"], sw=1.1, role="detail"))
    return els


# 32. Glomerular Filtration Barrier (Fenestrated Endothelium + GBM + Podocyte Foot Processes)
def draw_glomerular_filtration_barrier(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "normal")  # normal | effacement | subepithelial | subendothelial | gbm_thick | alport_split | charge_loss
    gbm_h = float(cfg.get("gbm_h", 9.0))
    n_pedicels = int(cfg.get("n_pedicels", 6))
    n_fenestrae = int(cfg.get("n_fenestrae", 5))
    show_albumin = bool(cfg.get("show_albumin", True))

    # Top layer: Podocyte cell body + primary processes + interdigitating foot processes (pedicels)
    pod_y = 56.0
    els.append(sk.path(
        "M 26 24 C 36 17, 92 17, 102 24 C 106 32, 98 40, 86 42 L 42 42 C 30 40, 22 32, 26 24 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
    ))
    els.append(sk.ellipse(64, 30, 10.5, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    if mode == "effacement":
        # Minimal change disease: flattened fused podocyte cytoplasmic sheet
        els.append(sk.rect(20, 42, 88, 15, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        # Interdigitating pedicels (foot processes) & nephrin/podocin slit diaphragm bridges
        pw = 84.0 / max(4, n_pedicels)
        slit_cmds: List[str] = []
        for k in range(n_pedicels):
            px = 22.0 + k * pw
            els.append(sk.rect(px + 1.5, 42, pw - 4.2, 15.0, rx=2.8, fill=p["base"] if k % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            if k + 1 < n_pedicels:
                sx = px + pw - 2.7
                slit_cmds.append(f"M {sk.fmt(sx)} 52 L {sk.fmt(sx + 4.2)} 52")
        if slit_cmds:
            els.append(sk.path(" ".join(slit_cmds), fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.2, role="detail"))

    # Middle layer: Trilaminar Glomerular Basement Membrane (GBM)
    gh = _c(gbm_h, 6.0, 17.0)
    gbm_y = 58.0
    els.append(sk.rect(18, gbm_y, 92, gh, rx=2.0, fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.35, role="contour"))
    # Lamina densa midline (or basket-weave splitting in Alport)
    if mode == "alport_split":
        els.append(sk.path(
            f"M 20 {sk.fmt(gbm_y + 3)} Q 42 {sk.fmt(gbm_y + gh - 2)}, 64 {sk.fmt(gbm_y + 3)} Q 86 {sk.fmt(gbm_y + gh - 2)}, 108 {sk.fmt(gbm_y + 3)} "
            f"M 20 {sk.fmt(gbm_y + gh - 3)} Q 42 {sk.fmt(gbm_y + 2)}, 64 {sk.fmt(gbm_y + gh - 3)} Q 86 {sk.fmt(gbm_y + 2)}, 108 {sk.fmt(gbm_y + gh - 3)}",
            fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.0, role="detail",
        ))
    else:
        els.append(sk.line(20, gbm_y + gh * 0.5, 108, gbm_y + gh * 0.5, stroke=TISSUE_DARK, sw=1.1, role="detail", dash="4 2"))

    # Bottom layer: Fenestrated Glomerular Capillary Endothelium
    endo_y = gbm_y + gh + 2.0
    seg_w = 90.0 / max(4, n_fenestrae + 1)
    for k in range(n_fenestrae + 1):
        ex = 19.0 + k * seg_w
        els.append(sk.rect(ex, endo_y, max(4.0, seg_w - 4.0), 8.0, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="contour"))

    # Immune complex deposits (membranous subepithelial humps or MPGN subendothelial deposits)
    if mode == "subepithelial":
        hpts = [(36, gbm_y - 1), (64, gbm_y - 1), (92, gbm_y - 1)]
        els.append(sk.path(_circles_d(hpts, 4.0), fill=P["dusty_plum"]["base"], stroke=P["dusty_plum"]["stroke"], sw=1.05, role="detail"))
    elif mode == "subendothelial":
        hpts = [(36, gbm_y + gh + 1), (64, gbm_y + gh + 1), (92, gbm_y + gh + 1)]
        els.append(sk.path(_circles_d(hpts, 3.8), fill=P["dusty_plum"]["base"], stroke=P["dusty_plum"]["stroke"], sw=1.05, role="detail"))

    # Capillary blood lumen solutes: water/small solutes filter UP, albumin repelled (or leaks in effacement/charge_loss)
    lum_y = _c(endo_y + 20.0, 92.0, 106.0)
    els.extend(_arrow_els(48, lum_y, 48, 48, stroke=P["sage_teal"]["stroke"], sw=1.2, head=3.2))
    if show_albumin:
        if mode in ("effacement", "charge_loss"):
            # Proteinuria albumin leaking through barrier
            els.append(sk.circle(80, 48, 3.8, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.0, role="detail"))
            els.extend(_arrow_els(80, lum_y, 80, 38, stroke=P["terracotta"]["stroke"], sw=1.15, head=3.0))
        else:
            # Negatively charged albumin bounced back from intact GBM
            els.append(sk.circle(80, lum_y - 2, 4.0, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.05, role="detail"))
            els.append(sk.path(f"M 80 {sk.fmt(lum_y - 7)} Q 80 {sk.fmt(endo_y + 4)}, 92 {sk.fmt(lum_y - 4)}", fill="none", stroke=P["terracotta"]["stroke"], sw=1.1, role="detail"))
    return els


# 33. Juxtaglomerular Apparatus (JGA: Afferent/Efferent Arterioles, Granular Cells, Macula Densa)
def draw_jga_apparatus(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    aff_w = float(cfg.get("aff_w", 9.0))
    eff_w = float(cfg.get("eff_w", 7.0))
    renin_release = float(cfg.get("renin_release", 1.0))
    tgf_active = bool(cfg.get("tgf_active", True))
    md_cells = int(cfg.get("md_cells", 5))

    # Bowman's capsule & glomerular tuft on left side
    els.append(sk.path(
        "M 56 32 C 30 22, 18 42, 18 64 C 18 86, 30 106, 56 96",
        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour",
    ))
    els.append(sk.circle(40, 64, 15.0, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["stroke"], sw=1.35, role="contour"))
    els.append(sk.path(
        "M 32 58 Q 40 50, 48 58 Q 40 66, 32 64 Q 40 74, 48 68",
        fill="none", stroke=P["terracotta"]["stroke"], sw=1.25, role="detail",
    ))

    # Afferent arteriole (top-right entering vascular pole)
    els.append(sk.path(
        f"M 52 54 C 62 44, 72 34, 86 24 L 94 {sk.fmt(24 + aff_w)} C 80 {sk.fmt(34 + aff_w)}, 70 {sk.fmt(46 + aff_w * 0.5)}, 56 60 Z",
        fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.35, role="contour",
    ))
    # Efferent arteriole (bottom-right exiting vascular pole)
    els.append(sk.path(
        f"M 56 70 C 68 78, 78 88, 92 98 L 86 {sk.fmt(98 + eff_w)} C 72 {sk.fmt(88 + eff_w)}, 62 {sk.fmt(78 + eff_w * 0.5)}, 52 76 Z",
        fill=P["terracotta"]["tint"], stroke=P["terracotta"]["stroke"], sw=1.3, role="contour",
    ))

    # Granular Juxtaglomerular (JG) smooth muscle cells lining afferent wall with renin granules
    jg_pts = [(66, 44), (72, 39), (78, 34)]
    for jx, jy in jg_pts:
        els.append(sk.circle(jx, jy, 4.4, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="contour"))
    n_gran = max(3, min(10, int(round(6 * renin_release))))
    gpts = [(65 + k * 2.8, 46 - k * 1.4 + (k % 2) * 3.0) for k in range(n_gran)]
    els.append(sk.path(_circles_d(gpts, 1.4), fill=P["muted_ochre"]["base"], stroke="none"))

    # Extraglomerular mesangial (Lacis) cells filling triangular niche
    els.append(sk.path(_circles_d([(68, 60), (74, 65), (68, 70), (75, 58)], 2.8), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Distal tubule / Macula Densa cross-section nestled between arterioles on right
    els.append(sk.circle(96, 64, 15.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour"))
    els.append(sk.circle(99, 64, 8.0, fill=WHITE, stroke=p2["shade"], sw=1.0, role="detail"))
    # Tall tightly-packed Macula Densa chemoreceptor cells facing arteriolar pole
    md_cmds: List[str] = []
    for k in range(md_cells):
        ang = math.radians(140.0 + k * (80.0 / max(1, md_cells - 1)))
        x0, y0 = 96 + 8.5 * math.cos(ang), 64 + 8.5 * math.sin(ang)
        x1, y1 = 96 + 14.5 * math.cos(ang), 64 + 14.5 * math.sin(ang)
        md_cmds.append(f"M {_fmt(x0)} {_fmt(y0)} L {_fmt(x1)} {_fmt(y1)}")
    els.append(sk.path(" ".join(md_cmds), fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))

    # Paracrine TGF / Renin signaling arrow from Macula Densa -> Lacis -> Afferent JG cells
    if tgf_active:
        els.extend(_arrow_els(82, 58, 71, 49, stroke=p2["stroke"], sw=1.2, head=3.2, dash="2 2"))
    if renin_release > 0.4:
        els.extend(_arrow_els(74, 34, 88, 22, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=3.2))
    return els


# 34. RAAS Hormonal Cascade & Pharmacological Blockade Loop
def draw_raas_hormonal_loop(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    block_step = cfg.get("block_step", "none")  # none | renin | ace | at1r | mra | adh | neprilysin
    feedback_neg = bool(cfg.get("feedback_neg", True))
    node_r = float(cfg.get("node_r", 11.5))
    hub_r = float(cfg.get("hub_r", 13.5))
    alt_axis = bool(cfg.get("alt_axis", False))  # ACE2 / Ang-(1-7) counter-regulatory arm

    # 4 outer endocrine organ nodes arranged around central Angiotensin II hub
    # Top-Left: Kidney (Renin), Top-Right: Liver/Lung (Angiotensinogen -> ACE -> Ang I/II),
    # Bottom-Right: Adrenal/Vasculature (Aldosterone & Vasoconstriction), Bottom-Left: Nephron/BP Homeostasis
    nodes = [
        (32, 32, p["tint"], p["stroke"]),
        (96, 32, p2["tint"], p2["stroke"]),
        (96, 94, P["muted_ochre"]["tint"], P["muted_ochre"]["stroke"]),
        (32, 94, P["sage_teal"]["tint"], P["sage_teal"]["stroke"]),
    ]
    for nx, ny, nf, ns in nodes:
        els.append(sk.circle(nx, ny, node_r, fill=nf, stroke=ns, sw=1.45, role="contour"))
    # Distinct miniature organ glyphs inside the 4 nodes (zero text!)
    # TL: mini kidney bean
    els.append(sk.ellipse(32, 32, 4.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    # TR: mini pulmonary/ACE dual lobes
    els.append(sk.ellipse(93, 32, 3.0, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    els.append(sk.ellipse(99, 32, 3.0, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    # BR: mini adrenal pyramid cap
    els.append(sk.polygon([(90, 98), (96, 87), (102, 98)], fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    # BL: mini vessel ring
    els.append(sk.circle(32, 94, 5.2, fill=WHITE, stroke=P["sage_teal"]["stroke"], sw=1.25, role="detail"))

    # Central Angiotensin II octagon/circle master effector hub
    hub_pts = sk.regular_polygon_pts(64, 63, hub_r, 8, rot_deg=22.5)
    els.append(sk.polygon(hub_pts, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))
    els.append(sk.circle(64, 63, 4.8, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.0, role="detail"))

    # Directed cascade arrows: Kidney -> Liver/Lung -> Central Ang II -> Adrenal -> BP/Kidney
    els.extend(_arrow_els(45, 32, 82, 32, stroke=p["stroke"], sw=1.3, head=3.3))
    els.extend(_arrow_els(88, 41, 74, 53, stroke=p2["stroke"], sw=1.3, head=3.3))
    els.extend(_arrow_els(74, 73, 88, 85, stroke=P["terracotta"]["stroke"], sw=1.3, head=3.3))
    els.extend(_arrow_els(83, 94, 46, 94, stroke=P["muted_ochre"]["stroke"], sw=1.3, head=3.3))
    # Feedback arc from BP/Volume back up to Kidney JGA
    els.extend(_arrow_els(32, 81, 32, 46, stroke=P["sage_teal"]["stroke"], sw=1.25, head=3.3, dash="3 2" if feedback_neg else None))

    if alt_axis:
        # Counter-regulatory ACE2 -> Ang-(1-7) vasodilatory arm branching to bottom-left
        els.extend(_arrow_els(54, 73, 41, 85, stroke=P["sage_teal"]["stroke"], sw=1.3, head=3.2))

    # Pharmacological blockade X-bar marker
    blk_map = {
        "renin": (64, 32),
        "ace": (81, 47),
        "at1r": (81, 79),
        "mra": (64, 94),
        "adh": (32, 64),
        "neprilysin": (47, 79),
    }
    if block_step in blk_map:
        bx, by = blk_map[block_step]
        els.append(sk.circle(bx, by, 6.2, fill=WHITE, stroke=P["terracotta"]["stroke"], sw=1.3, role="contour"))
        els.append(sk.path(
            f"M {sk.fmt(bx - 3.2)} {sk.fmt(by - 3.2)} L {sk.fmt(bx + 3.2)} {sk.fmt(by + 3.2)} "
            f"M {sk.fmt(bx + 3.2)} {sk.fmt(by - 3.2)} L {sk.fmt(bx - 3.2)} {sk.fmt(by + 3.2)}",
            fill="none", stroke=P["terracotta"]["stroke"], sw=1.4, role="contour",
        ))
    return els


# 35. Proximal Tubule & Thick Ascending Limb Epithelial Transporters (SGLT2, NHE3, NKCC2, Na/K-ATPase)
def draw_tubular_transporter_prox_tal(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    segment = cfg.get("segment", "pct_sglt2")  # pct_sglt2 | pct_nhe3 | pct_napi | tal_nkcc2 | tal_paracell
    blocked = bool(cfg.get("blocked", False))
    brush_border = bool(cfg.get("brush_border", True))
    n_ions = int(cfg.get("n_ions", 2))

    # Tubular lumen (left), Polarized epithelial cell (center), Peritubular interstitium/capillary (right)
    els.append(sk.rect(18, 22, 18, 84, rx=3.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    els.append(sk.rect(92, 22, 18, 84, rx=3.0, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["shade"], sw=1.0, role="detail"))

    # Epithelial cell body
    els.append(sk.rect(38, 24, 52, 80, rx=5.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
    # Cell nucleus
    els.append(sk.ellipse(66, 78, 9.0, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Apical microvilli brush border on left cell wall (PCT only)
    if brush_border:
        v_cmds = [f"M 38 {y} Q 31 {y + 2}, 38 {y + 4}" for y in range(28, 96, 8)]
        els.append(sk.path(" ".join(v_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Primary Apical Transporter Protein embedded in left membrane (x=38)
    els.append(sk.ellipse(38, 46, 7.5, 11.5, fill=p2["base"], stroke=p2["stroke"], sw=1.4, role="contour"))
    els.append(sk.line(33, 46, 43, 46, stroke=WHITE, sw=1.1, role="detail"))

    # Secondary Apical Channel (e.g. ROMK K+ recycling in TAL or AQP1 in PCT)
    els.append(sk.ellipse(38, 82, 5.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Basolateral Na+/K+-ATPase pump + GLUT2 / ClC-Kb on right membrane (x=90)
    els.append(sk.circle(90, 44, 7.2, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.35, role="contour"))
    els.append(sk.ellipse(90, 76, 6.2, 8.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))

    # Solute / Ion flux arrows matching transport stoichiometry
    if segment == "pct_nhe3":
        # Antiporter: Na+ in, H+ out
        els.extend(_arrow_els(22, 41, 56, 41, stroke=p2["stroke"], sw=1.25, head=3.1))
        els.extend(_arrow_els(56, 51, 22, 51, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.1))
    elif segment == "tal_nkcc2":
        # Triple cotransporter: Na+, K+, 2Cl- inward + ROMK K+ recycling outward
        els.extend(_arrow_els(21, 39, 56, 39, stroke=p2["stroke"], sw=1.2, head=2.9))
        els.extend(_arrow_els(21, 46, 56, 46, stroke=p["stroke"], sw=1.2, head=2.9))
        els.extend(_arrow_els(21, 53, 56, 53, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=2.9))
        els.extend(_arrow_els(54, 82, 22, 82, stroke=p["stroke"], sw=1.15, head=2.9))
    elif segment == "tal_paracell":
        # Paracellular Ca2+/Mg2+ claudin-16/19 pathway over top tight junction
        els.extend(_arrow_els(24, 21, 102, 21, stroke=P["sage_teal"]["stroke"], sw=1.35, head=3.3))
        els.extend(_arrow_els(22, 46, 54, 46, stroke=p2["stroke"], sw=1.15, head=2.9))
    elif segment == "pct_napi":
        # Na+/Phosphate (NaPi-IIa, 3Na+:HPO4^2-) electrogenic cotransporter: triple inward arrows + phosphate diamond
        els.extend(_arrow_els(21, 39, 56, 39, stroke=p2["stroke"], sw=1.2, head=2.9))
        els.extend(_arrow_els(21, 46, 56, 46, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=2.9))
        els.extend(_arrow_els(21, 53, 56, 53, stroke=p2["stroke"], sw=1.15, head=2.9))
        els.append(sk.polygon([(62, 42), (66, 46), (62, 50), (58, 46)], fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    else:
        # Symporter (SGLT2 Na+/Glucose): parallel inward arrows
        els.extend(_arrow_els(21, 41, 56, 41, stroke=p2["stroke"], sw=1.25, head=3.1))
        els.extend(_arrow_els(21, 51, 56, 51, stroke=P["muted_ochre"]["stroke"], sw=1.25, head=3.1))

    # Basolateral Na+/K+-ATPase counter-arrows
    els.extend(_arrow_els(74, 40, 106, 40, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.9))
    els.extend(_arrow_els(106, 48, 76, 48, stroke=p["stroke"], sw=1.1, head=2.8, dash="2 2"))
    els.extend(_arrow_els(76, 76, 106, 76, stroke=p2["stroke"], sw=1.15, head=2.9))

    # Solute ion spheres in lumen (honoring exact n_ions stoichiometry/load)
    n_dots = max(2, min(6, n_ions + 1))
    spts = [(26, 28 + k * (54.0 / max(1, n_dots - 1))) for k in range(n_dots)]
    els.append(sk.path(_circles_d(spts, 2.0), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))

    if blocked:
        # Pharmacological inhibitor X-mark over primary apical transporter (e.g. SGLT2i / furosemide)
        els.append(sk.path("M 31 39 L 45 53 M 45 39 L 31 53", fill="none", stroke=P["terracotta"]["stroke"], sw=1.6, role="contour"))
    return els


# 36. Distal Convoluted Tubule & Collecting Duct Principal Cell (NCC, ENaC, AQP2 Vesicle Trafficking)
def draw_tubular_transporter_dct_cd(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "cd_aqp2")  # cd_aqp2 | cd_enac | dct_ncc | dct_trpv5 | v2r_block | aldo_mr
    vesicle_docked = bool(cfg.get("vesicle_docked", True))
    blocked = bool(cfg.get("blocked", False))
    n_vesicles = int(cfg.get("n_vesicles", 3))

    # Lumen (left) & Interstitium/Blood (right)
    els.append(sk.rect(18, 22, 18, 84, rx=3.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    els.append(sk.rect(92, 22, 18, 84, rx=3.0, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["shade"], sw=1.0, role="detail"))
    # Principal / DCT epithelial cell
    els.append(sk.rect(38, 24, 52, 80, rx=5.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(sk.ellipse(66, 86, 8.5, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))

    if mode in ("cd_aqp2", "v2r_block"):
        # Basolateral V2R GPCR receptor receiving ADH (vasopressin) or DDAVP agonist
        els.append(sk.rect(85, 34, 10, 14, rx=3.0, fill=P["dusty_plum"]["base"], stroke=P["dusty_plum"]["stroke"], sw=1.25, role="contour"))
        els.append(sk.circle(103, 41, 3.8, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.0, role="detail"))
        if cfg.get("agonist_rescue", False):
            # Synthetic DDAVP peptide agonist diamond bound at V2R + amplified cAMP-PKA signal
            els.append(sk.polygon([(103, 28), (107, 32), (103, 36), (99, 32)], fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # Intracellular AQP2 storage vesicles trafficking toward apical membrane
        vpts = [(68, 44), (56, 48), (52, 60)][:n_vesicles]
        for vx, vy in vpts:
            els.append(sk.circle(vx, vy, 4.8, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="detail"))
            els.append(sk.circle(vx, vy, 1.8, fill=p2["base"], stroke="none"))
        if vesicle_docked and not blocked:
            # Inserted apical AQP2 water channels
            for ay in (38, 58):
                els.append(sk.rect(34, ay - 4, 8, 8, rx=2.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
                els.extend(_arrow_els(21, ay, 50, ay, stroke=p2["stroke"], sw=1.2, head=2.9))
            els.extend(_arrow_els(74, 44, 50, 44, stroke=P["dusty_plum"]["stroke"], sw=1.1, head=2.8, dash="2 2"))
        # Basolateral AQP3/AQP4 water exit channels
        els.append(sk.rect(86, 64, 8, 9, rx=2.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
        els.extend(_arrow_els(78, 68, 106, 68, stroke=p2["stroke"], sw=1.15, head=2.9))
    elif mode == "dct_trpv5":
        # Apical TRPV5 Ca2+ channel -> intracellular calbindin-D28k shuttle -> basolateral NCX1/PMCA1b
        els.append(sk.rect(34, 38, 8, 14, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(sk.circle(64, 52, 6.2, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.15, role="detail"))
        els.append(sk.circle(64, 52, 2.3, fill=P["muted_ochre"]["base"], stroke="none"))
        els.append(sk.ellipse(90, 50, 6.5, 9.0, fill=P["sage_teal"]["base"], stroke=P["sage_teal"]["stroke"], sw=1.3, role="contour"))
        els.extend(_arrow_els(21, 45, 55, 45, stroke=p2["stroke"], sw=1.25, head=3.1))
        els.extend(_arrow_els(72, 52, 106, 52, stroke=P["sage_teal"]["stroke"], sw=1.2, head=3.0))
        els.append(sk.path(_circles_d([(26, 34), (26, 56)], 2.0), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.85, role="detail"))
    else:
        # Apical ENaC / NCC channels + basolateral Na+/K+-ATPase
        els.append(sk.ellipse(38, 44, 7.2, 10.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(sk.ellipse(38, 74, 5.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(sk.circle(90, 48, 7.0, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        els.extend(_arrow_els(21, 44, 56, 44, stroke=p2["stroke"], sw=1.25, head=3.1))
        if mode in ("cd_enac", "aldo_mr"):
            els.extend(_arrow_els(54, 74, 21, 74, stroke=P["terracotta"]["stroke"], sw=1.2, head=3.0))
        if mode == "aldo_mr":
            # Aldosterone steroid diffusing to nuclear mineralocorticoid receptor
            els.append(sk.circle(78, 66, 3.6, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.0, role="detail"))
            els.extend(_arrow_els(98, 66, 72, 82, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.9, dash="2 2"))
            if cfg.get("hsd2_block", False):
                # 11beta-HSD2 deficiency (AME): impaired cortisol-inactivation gate allowing cortisol MR activation
                els.append(sk.rect(79, 55, 8, 7, rx=1.8, fill=P["dusty_plum"]["tint"], stroke=P["dusty_plum"]["stroke"], sw=1.0, role="detail"))
                els.append(sk.path("M 80 56 L 86 61 M 86 56 L 80 61", fill="none", stroke=P["terracotta"]["stroke"], sw=1.15, role="detail"))
        els.extend(_arrow_els(76, 48, 106, 48, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.9))
        # Intracellular channel trafficking / regulatory vesicles reflecting n_vesicles state (e.g. Nedd4-2, WNK, BK)
        n_reg = max(1, min(4, n_vesicles))
        rpts = [(54 + k * 7.5, 32.0 + (k % 2) * 3.5) for k in range(n_reg)]
        els.append(sk.path(_circles_d(rpts, 2.2), fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))

    if blocked:
        bx, by = (90, 41) if mode == "v2r_block" else (38, 44)
        els.append(sk.path(f"M {bx - 6} {by - 6} L {bx + 6} {by + 6} M {bx + 6} {by - 6} L {bx - 6} {by + 6}", fill="none", stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))
    return els


# 37. Hemodialysis & CRRT Extracorporeal Dialyzer Circuit
def draw_hemodialysis_circuit(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "ihd")  # ihd | cvvh | cvvhd | cvvhdf | hdf | avf_access
    n_fibers = int(cfg.get("n_fibers", 5))
    heparin = bool(cfg.get("heparin", True))
    ultrafiltrate = bool(cfg.get("ultrafiltrate", True))

    # Patient vascular access (AV fistula loop or tunneled catheter on left)
    if mode == "avf_access":
        els.append(sk.path("M 18 32 L 18 96 M 28 32 L 28 96 M 18 64 L 28 64", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    else:
        els.append(sk.rect(16, 46, 10, 36, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Arterial blood line -> Peristaltic roller pump (bottom-left) -> Dialyzer top
    els.append(sk.path("M 26 56 L 38 56 C 42 56, 44 52, 44 46", fill="none", stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))
    els.append(sk.circle(44, 34, 11.0, fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.45, role="contour"))
    # Three roller heads inside peristaltic pump
    rpts = [(44 + 5.5 * math.cos(math.radians(a)), 34 + 5.5 * math.sin(math.radians(a))) for a in (-90, 30, 150)]
    els.append(sk.path(_circles_d(rpts, 2.3), fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=0.95, role="detail"))

    # Pump -> Countercurrent Hollow-Fiber Dialyzer Column (center-right)
    els.append(sk.path("M 55 34 L 74 34 L 74 38", fill="none", stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))
    els.append(sk.rect(62, 38, 24, 52, rx=4.5, fill=WHITE, stroke=p2["stroke"], sw=1.5, role="contour"))
    # Vertical semipermeable hollow fibers inside dialyzer
    fcmds = [f"M {sk.fmt(66 + k * (16.0 / max(1, n_fibers - 1)))} 41 L {sk.fmt(66 + k * (16.0 / max(1, n_fibers - 1)))} 87"
             for k in range(n_fibers)]
    els.append(sk.path(" ".join(fcmds), fill="none", stroke=p2["base"], sw=1.0, role="detail"))

    # Countercurrent Dialysate Inlet (bottom-right) & Effluent/Ultrafiltrate Out (top-right)
    els.append(sk.rect(96, 76, 14, 22, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(sk.rect(96, 26, 14, 22, rx=2.5, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour"))
    els.extend(_arrow_els(96, 84, 87, 84, stroke=p2["stroke"], sw=1.2, head=3.0))
    els.extend(_arrow_els(87, 44, 96, 44, stroke=P["muted_ochre"]["stroke"], sw=1.2, head=3.0))

    # Venous return line -> Air-trap drip chamber -> back to patient
    els.append(sk.path("M 74 90 L 74 98 L 46 98 L 46 86", fill="none", stroke=P["slate_blue"]["stroke"], sw=1.55, role="contour"))
    els.append(sk.rect(40, 68, 12, 18, rx=3.5, fill=P["slate_blue"]["tint"], stroke=P["slate_blue"]["stroke"], sw=1.3, role="contour"))
    els.append(sk.path("M 40 76 L 26 76", fill="none", stroke=P["slate_blue"]["stroke"], sw=1.55, role="contour"))

    if heparin:
        # Anticoagulant syringe infusion line pre-dialyzer
        els.append(sk.rect(58, 18, 12, 7, rx=1.5, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=1.05, role="detail"))
        els.append(sk.line(64, 25, 64, 34, stroke=P["muted_ochre"]["stroke"], sw=1.1, role="detail"))
    if mode in ("cvvh", "cvvhdf", "hdf"):
        # Replacement fluid convective infusion bag feeding post-pump blood circuit
        els.append(sk.rect(76, 17, 13, 10, rx=2.0, fill=P["sage_teal"]["tint"], stroke=P["sage_teal"]["stroke"], sw=1.05, role="detail"))
        els.append(sk.line(82, 27, 74, 34, stroke=P["sage_teal"]["stroke"], sw=1.05, role="detail", dash="2 2"))
    if ultrafiltrate:
        # Countercurrent blood-down / dialysate-up direction arrows
        els.extend(_arrow_els(68, 52, 68, 76, stroke=P["terracotta"]["stroke"], sw=1.05, head=2.6))
        els.extend(_arrow_els(80, 76, 80, 52, stroke=p2["stroke"], sw=1.05, head=2.6))
    return els


# 38. Peritoneal Dialysis (CAPD / APD Cycler, Tenckhoff Catheter & Peritoneal Membrane)
def draw_peritoneal_dialysis(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pd_mode = cfg.get("pd_mode", "capd")  # capd | apd | dwell_exchange | ultrafiltration | peritonitis
    fill_level = float(cfg.get("fill_level", 0.65))  # peritoneal cavity dialysate fill 0.2..0.95
    bag_pos = cfg.get("bag_pos", "fill")  # fill | drain | dwell

    if pd_mode == "dwell_exchange":
        # Microscopic peritoneal capillary <-> mesothelium <-> hypertonic dextrose dialysate dwell
        els.append(sk.rect(18, 22, 92, 22, rx=4.0, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["stroke"], sw=1.4, role="contour"))
        els.append(sk.rect(18, 50, 92, 12, rx=2.5, fill=TISSUE_LIGHT, stroke=TISSUE_DARK, sw=1.25, role="contour"))
        els.append(sk.rect(18, 68, 92, 36, rx=4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
        # RBCs in peritoneal capillary
        els.append(sk.ellipse(38, 33, 8.0, 4.2, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.1, role="detail"))
        els.append(sk.ellipse(78, 33, 8.0, 4.2, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.1, role="detail"))
        # Osmotic dextrose/icodextrin spheres in dialysate (size & spacing reflect osmotic agent MW)
        osm_r = _c(1.8 + fill_level * 2.2, 2.0, 4.2)
        dpts = [(32, 86), (48, 90), (64, 84), (80, 91), (94, 85)]
        els.append(sk.path(_circles_d(dpts, osm_r), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.9, role="detail"))
        # Mesothelial cell nuclei along peritoneal barrier
        mpts = [(32, 56), (54, 56), (76, 56), (96, 56)]
        els.append(sk.path(_circles_d(mpts, 2.0), fill=TISSUE_DARK, stroke=p["stroke"], sw=0.8, role="detail"))
        # Solute diffusion & aquaporin-1 water ultrafiltration arrows downward
        els.extend(_arrow_els(42, 44, 42, 78, stroke=p["stroke"], sw=1.25, head=3.2))
        els.extend(_arrow_els(64, 44, 64, 78, stroke=p2["stroke"], sw=1.25, head=3.2))
        els.extend(_arrow_els(86, 78, 86, 44, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=3.0, dash="3 2"))
        return els

    # Macroscopic Abdominal Peritoneal Cavity (left/center) + Dialysate Bags / APD Cycler (right)
    els.append(sk.path(
        "M 24 28 C 18 44, 18 82, 26 98 C 34 108, 62 108, 70 98 C 76 84, 76 44, 70 28 C 62 20, 32 20, 24 28 Z",
        fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour",
    ))
    # Subtle visceral peritoneal bowel-loop contour cues in upper abdomen
    els.append(sk.path("M 31 36 Q 47 31, 63 36 M 33 44 Q 47 40, 61 44", fill="none", stroke=TISSUE_DARK, sw=1.0, role="detail"))
    # Peritoneal cavity dialysate fluid pool
    fy = _c(100.0 - fill_level * 56.0, 40.0, 88.0)
    els.append(sk.path(
        f"M 25 {sk.fmt(fy)} Q 47 {sk.fmt(fy - 3)}, 69 {sk.fmt(fy)} L 68 96 C 60 104, 34 104, 26 96 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.2, role="detail",
    ))

    # Cuffed Tenckhoff catheter entering abdominal wall & coiling in pelvis
    els.append(sk.path(
        "M 84 58 L 62 58 C 52 58, 46 66, 46 76 C 46 88, 56 90, 56 80 C 56 72, 42 72, 38 82",
        fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.6, role="contour",
    ))
    # Dacron subcutaneous cuffs on catheter
    els.append(sk.rect(65, 55, 4.5, 6.0, rx=1.2, fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.95, role="detail"))

    if pd_mode == "apd":
        # Automated peritoneal dialysis bedside cycler machine on right
        els.append(sk.rect(86, 44, 24, 34, rx=3.5, fill=P["lab_graphite"]["tint"], stroke=P["lab_graphite"]["stroke"], sw=1.4, role="contour"))
        els.append(sk.rect(90, 49, 16, 12, rx=1.5, fill=WHITE, stroke=p2["stroke"], sw=1.05, role="detail"))
        els.append(sk.path("M 92 57 L 96 52 L 100 57 L 104 52", fill="none", stroke=p2["stroke"], sw=1.0, role="detail"))
    else:
        # Fresh dialysate inflow bag (top-right) & effluent drainage bag (bottom-right) on Y-set
        els.append(sk.rect(88, 19, 20, 24, rx=3.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(sk.rect(88, 82, 20, 24, rx=3.5, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        els.append(sk.path("M 98 43 L 98 58 L 84 58 M 98 58 L 98 82", fill="none", stroke=P["lab_graphite"]["stroke"], sw=1.3, role="contour"))

    if bag_pos == "fill":
        els.extend(_arrow_els(93, 47, 93, 56, stroke=p2["stroke"], sw=1.15, head=2.8))
        els.extend(_arrow_els(82, 52, 70, 52, stroke=p2["stroke"], sw=1.15, head=2.8))
    elif bag_pos == "drain":
        els.extend(_arrow_els(70, 64, 82, 64, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.8))
        els.extend(_arrow_els(93, 66, 93, 78, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.8))
    if pd_mode == "peritonitis":
        # Cloudy leukocyte infiltrate dots inside peritoneal cavity
        wpts = [(34, 72), (44, 88), (58, 70), (60, 90), (36, 92)]
        els.append(sk.path(_circles_d(wpts, 2.3), fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=0.85, role="detail"))
    return els


# 39. Glomerular Tuft Hemodynamics, Starling GFR & Arteriolar Resistance
def draw_renal_microvasculature_tgf(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    aff_cal = float(cfg.get("aff_cal", 1.0))  # 0.55 (constricted NSAID) .. 1.45 (dilated DM)
    eff_cal = float(cfg.get("eff_cal", 0.85))  # 0.55 (constricted AngII) .. 1.35 (dilated ACEi)
    gfr_scale = float(cfg.get("gfr_scale", 1.0))
    mesangial = bool(cfg.get("mesangial", False))  # mesangial expansion (diabetic/IgA)

    # Bowman's capsule spherical cup opening into PCT on right
    els.append(sk.path(
        "M 34 32 C 18 46, 18 82, 34 96 C 50 108, 82 106, 94 84 L 110 84 "
        "L 110 68 L 94 68 C 94 42, 68 20, 34 32 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
    ))
    els.append(sk.circle(58, 64, 28.0, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))

    # Afferent arteriole (top-left) with dynamic caliber
    aw = _c(5.0 * aff_cal, 2.8, 8.2)
    els.append(sk.path(
        f"M 18 {sk.fmt(38 - aw)} L 46 {sk.fmt(48 - aw * 0.8)} L 46 {sk.fmt(48 + aw * 0.8)} L 18 {sk.fmt(38 + aw)} Z",
        fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.35, role="contour",
    ))
    # Efferent arteriole (bottom-left) with dynamic caliber
    ew = _c(5.0 * eff_cal, 2.8, 8.2)
    els.append(sk.path(
        f"M 18 {sk.fmt(90 - ew)} L 46 {sk.fmt(80 - ew * 0.8)} L 46 {sk.fmt(80 + ew * 0.8)} L 18 {sk.fmt(90 + ew)} Z",
        fill=P["terracotta"]["tint"], stroke=P["terracotta"]["stroke"], sw=1.35, role="contour",
    ))

    # Coiled lobular glomerular capillary tuft inside Bowman's space
    els.append(sk.path(
        "M 46 48 C 60 36, 78 44, 74 58 C 70 68, 52 60, 56 50 "
        "C 62 42, 82 54, 78 72 C 74 86, 52 88, 46 80 "
        "C 56 76, 68 74, 62 64",
        fill="none", stroke=P["terracotta"]["stroke"], sw=1.6, role="contour",
    ))
    # Mesangial stalk & optional diabetic Kimmelstiel-Wilson nodular expansion
    if mesangial:
        els.append(sk.circle(60, 62, 7.8, fill=P["dusty_plum"]["tint"], stroke=P["dusty_plum"]["stroke"], sw=1.25, role="contour"))
        els.append(sk.circle(68, 72, 5.2, fill=P["dusty_plum"]["base"], stroke=P["dusty_plum"]["stroke"], sw=1.0, role="detail"))
    else:
        els.append(sk.circle(58, 64, 4.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Starling GFR net filtration arrows pushing filtrate into Bowman's space -> PCT
    flen = _c(10.0 * gfr_scale, 5.5, 16.0)
    els.extend(_arrow_els(74, 52, 74 + flen * 0.8, 52 - flen * 0.4, stroke=p2["stroke"], sw=1.2, head=3.0))
    els.extend(_arrow_els(76, 76, 98, 76, stroke=p["stroke"], sw=1.25, head=3.3))

    # Arteriolar constriction/dilation indicator chevrons
    if aff_cal < 0.75:
        els.extend(_arrow_els(30, 23, 30, 33, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.8))
    elif aff_cal > 1.2:
        els.extend(_arrow_els(30, 33, 30, 22, stroke=P["sage_teal"]["stroke"], sw=1.15, head=2.8))
    if eff_cal < 0.7:
        els.extend(_arrow_els(30, 106, 30, 94, stroke=P["muted_ochre"]["stroke"], sw=1.15, head=2.8))
    elif eff_cal > 1.15:
        els.extend(_arrow_els(30, 94, 30, 107, stroke=P["sage_teal"]["stroke"], sw=1.15, head=2.8))
    return els


# 40. Acid-Base Intercalated Cells & Ureteral Nephrolithiasis / Obstruction Tract
def draw_acid_base_ureteral_tract(p: Dict[str, str], p2: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sub = cfg.get("sub", "alpha_ic")  # alpha_ic | beta_ic | nh4_buffer | ureter_stone | double_j | hydroneph_tract

    if sub in ("alpha_ic", "beta_ic", "nh4_buffer"):
        # Collecting duct Type-A (acid-secreting) vs Type-B (base-secreting) Intercalated Cell
        els.append(sk.rect(18, 22, 18, 84, rx=3.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        els.append(sk.rect(92, 22, 18, 84, rx=3.0, fill=P["terracotta"]["tint"], stroke=P["terracotta"]["shade"], sw=1.0, role="detail"))
        # Bulging intercalated cell dome
        els.append(sk.rect(38, 24, 52, 80, rx=7.5, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
        # Intracellular Carbonic Anhydrase (CA-II) catalytic circle
        els.append(sk.circle(64, 54, 9.5, fill=P["muted_ochre"]["tint"], stroke=P["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        els.append(sk.circle(64, 54, 3.6, fill=P["muted_ochre"]["base"], stroke="none"))
        els.append(sk.ellipse(64, 84, 8.5, 8.0, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))

        if sub == "beta_ic":
            # Type-B: Apical Pendrin (HCO3- out, Cl- in) & Basolateral H+-ATPase
            els.append(sk.ellipse(38, 48, 7.0, 10.0, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
            els.append(sk.circle(90, 52, 6.8, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.3, role="contour"))
            els.extend(_arrow_els(54, 44, 22, 44, stroke=p2["stroke"], sw=1.25, head=3.1))
            els.extend(_arrow_els(22, 54, 52, 54, stroke=p["stroke"], sw=1.15, head=2.9))
            els.extend(_arrow_els(74, 52, 106, 52, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.1))
            if cfg.get("upregulated", False):
                # Compensatory metabolic alkalosis upregulated apical pendrin HCO3- excretion
                els.extend(_arrow_els(54, 34, 22, 34, stroke=p2["stroke"], sw=1.2, head=2.9, dash="2 2"))
                els.append(sk.path(_circles_d([(26, 30), (26, 66), (26, 78)], 2.3), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        else:
            # Type-A: Apical H+-ATPase & H+/K+-ATPase (H+ into urine) + Basolateral AE1 (HCO3- into blood)
            els.append(sk.circle(38, 42, 6.8, fill=P["terracotta"]["base"], stroke=P["terracotta"]["stroke"], sw=1.35, role="contour"))
            els.append(sk.ellipse(38, 66, 6.2, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(sk.ellipse(90, 54, 7.0, 10.0, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
            els.extend(_arrow_els(54, 42, 22, 42, stroke=P["terracotta"]["stroke"], sw=1.25, head=3.1))
            els.extend(_arrow_els(54, 63, 22, 63, stroke=P["terracotta"]["stroke"], sw=1.15, head=2.9))
            els.extend(_arrow_els(22, 70, 52, 70, stroke=p["stroke"], sw=1.1, head=2.8))
            els.extend(_arrow_els(74, 50, 106, 50, stroke=p2["stroke"], sw=1.25, head=3.1))
            els.extend(_arrow_els(106, 58, 76, 58, stroke=p["stroke"], sw=1.1, head=2.8, dash="2 2"))
            if cfg.get("blocked", False):
                # Distal RTA Type 1: impaired apical H+-ATPase defect X-mark
                els.append(sk.path("M 31 35 L 45 49 M 45 35 L 31 49", fill="none", stroke=P["terracotta"]["stroke"], sw=1.55, role="contour"))
            if sub == "nh4_buffer":
                # Urinary NH3 + H+ -> NH4+ trapping dots in lumen
                nh4_pts = [(26, 30), (26, 52), (26, 82)] + ([(26, 94), (26, 40)] if cfg.get("upregulated", False) else [])
                els.append(sk.path(_circles_d(nh4_pts, 2.5), fill=P["muted_ochre"]["base"], stroke=P["muted_ochre"]["stroke"], sw=0.9, role="detail"))
        return els

    # Ureteropelvic -> Ureter -> Urinary Bladder Trigone Tract (Nephrolithiasis / Stent / Obstruction)
    stone_y = float(cfg.get("stone_y", 58.0))
    hydro = float(cfg.get("hydro", 1.0))
    # Upper renal pelvis funnel
    pw = _c(16.0 * hydro, 14.0, 26.0)
    els.append(sk.path(
        f"M {sk.fmt(64 - pw)} 20 C {sk.fmt(64 - pw)} 34, 56 38, 57 48 L 57 82 "
        f"L 71 82 L 71 48 C 72 38, {sk.fmt(64 + pw)} 34, {sk.fmt(64 + pw)} 20 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour",
    ))
    # Urinary bladder dome at bottom
    els.append(sk.path(
        "M 34 86 C 30 98, 44 109, 64 109 C 84 109, 98 98, 94 86 C 84 78, 44 78, 34 86 Z",
        fill=p2["tint"], stroke=p2["stroke"], sw=1.45, role="contour",
    ))
    # Trigone triangle inside bladder
    els.append(sk.polygon([(52, 87), (76, 87), (64, 101)], fill=WHITE, stroke=p2["shade"], sw=1.05, role="detail"))

    if sub == "double_j":
        # Double-J pigtail ureteral stent spanning renal pelvis to bladder
        els.append(sk.path(
            "M 56 28 C 52 20, 68 20, 64 30 L 64 90 C 64 100, 78 98, 72 90",
            fill="none", stroke=P["muted_ochre"]["stroke"], sw=1.6, role="contour",
        ))
        els.extend(_arrow_els(64, 40, 64, 72, stroke=p2["stroke"], sw=1.05, head=2.8))
    else:
        # Obstructing crystalline urinary calculus (calcium oxalate / uric acid)
        sy = _c(stone_y, 34.0, 82.0)
        els.append(sk.polygon(
            [(58, sy), (63, sy - 6), (70, sy - 2), (68, sy + 6), (60, sy + 5)],
            fill=P["lab_graphite"]["base"], stroke=P["lab_graphite"]["stroke"], sw=1.35, role="contour",
        ))
        # Upstream hydrostatic pressure dilation arrows
        els.extend(_arrow_els(64, 24, 64, max(28, sy - 10), stroke=P["terracotta"]["stroke"], sw=1.2, head=3.0))
    # Renal calyceal upper cup notches & bladder ureteral orifice landmarks
    els.append(sk.circle(55, 89, 1.8, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    els.append(sk.circle(73, 89, 1.8, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    els.append(sk.line(64, 102, 64, 111, stroke=p2["stroke"], sw=1.3, role="contour"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    # Cardiology & Vascular (16)
    "heart_4chamber_cycle": draw_heart_4chamber_cycle,
    "heart_structural_pathology": draw_heart_structural_pathology,
    "cardiac_conduction": draw_cardiac_conduction,
    "ecg_rhythm_strip": draw_ecg_rhythm_strip,
    "ecg_ischemia_morphology": draw_ecg_ischemia_morphology,
    "cardiomyocyte_ap": draw_cardiomyocyte_ap,
    "ttubule_cicr": draw_ttubule_cicr,
    "sarcomere_crossbridge": draw_sarcomere_crossbridge,
    "atherosclerotic_plaque": draw_atherosclerotic_plaque,
    "angioplasty_stent": draw_angioplasty_stent,
    "tavr_prosthesis": draw_tavr_prosthesis,
    "mitral_clip_repair": draw_mitral_clip_repair,
    "cardiac_pv_loop": draw_cardiac_pv_loop,
    "coronary_arterial_tree": draw_coronary_arterial_tree,
    "heart_valve_enface": draw_heart_valve_enface,
    "microvascular_starling": draw_microvascular_starling,
    # Pulmonology & Respiratory (12)
    "bronchial_tree": draw_bronchial_tree,
    "mucociliary_escalator": draw_mucociliary_escalator,
    "alveolar_sac_capillary": draw_alveolar_sac_capillary,
    "alveolar_barrier_at1_at2": draw_alveolar_barrier_at1_at2,
    "pulmonary_fibrosis_honeycomb": draw_pulmonary_fibrosis_honeycomb,
    "emphysema_destruction": draw_emphysema_destruction,
    "spirometry_flow_volume": draw_spirometry_flow_volume,
    "mechanical_ventilator": draw_mechanical_ventilator,
    "ecmo_oxygenator": draw_ecmo_oxygenator,
    "pleural_mechanics": draw_pleural_mechanics,
    "o2_hb_dissociation": draw_o2_hb_dissociation,
    "vq_pulmonary_vascular": draw_vq_pulmonary_vascular,
    # Renal Physiology & Nephrology (12)
    "whole_kidney_section": draw_whole_kidney_section,
    "nephron_complete": draw_nephron_complete,
    "loop_henle_countercurrent": draw_loop_henle_countercurrent,
    "glomerular_filtration_barrier": draw_glomerular_filtration_barrier,
    "jga_apparatus": draw_jga_apparatus,
    "raas_hormonal_loop": draw_raas_hormonal_loop,
    "tubular_transporter_prox_tal": draw_tubular_transporter_prox_tal,
    "tubular_transporter_dct_cd": draw_tubular_transporter_dct_cd,
    "hemodialysis_circuit": draw_hemodialysis_circuit,
    "peritoneal_dialysis": draw_peritoneal_dialysis,
    "renal_microvasculature_tgf": draw_renal_microvasculature_tgf,
    "acid_base_ureteral_tract": draw_acid_base_ureteral_tract,
}


# ===========================================================================
# CURATED 1,000-ICON SCIENTIFIC CATALOG (40 Archetypes x 25 = 1,000 Icons)
# Format per group: (archetype_name, collection_name, [
#   (slug, title, category, pal1, pal2, cfg, tags, ontology), ...
# ])
# ===========================================================================

CATALOG_CARDIOLOGY: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], List[str], List[str]]]]] = [
    ("heart_4chamber_cycle", "Cardiac Cycle & 4-Chamber Hemodynamics", [
        ("heart_diastole_normal", "Four-Chamber Heart Ventricular Diastole", "animals-anatomy", "terracotta", "slate_blue", {"phase": "diastole", "lv_scale": 1.15, "rv_scale": 1.1, "av_open": 1.0, "sl_open": 0.0, "wall_t": 4.5, "apex_dx": 5.0}, ["heart", "diastole", "cardiac_cycle"], ["UBERON:0000948", "GO:0060047"]),
        ("heart_systole_ejection", "Four-Chamber Heart Ventricular Systole Ejection", "animals-anatomy", "terracotta", "slate_blue", {"phase": "systole", "lv_scale": 0.78, "rv_scale": 0.82, "av_open": 0.0, "sl_open": 1.0, "wall_t": 6.2, "apex_dx": 4.0}, ["heart", "systole", "ejection"], ["UBERON:0000948", "GO:0060047"]),
        ("heart_isovolumetric_contraction", "Isovolumetric Ventricular Contraction Phase", "animals-anatomy", "terracotta", "slate_blue", {"phase": "ivc", "lv_scale": 1.05, "rv_scale": 1.0, "av_open": 0.0, "sl_open": 0.0, "wall_t": 5.2, "pressure_bar": 18.0}, ["ivc", "cardiac_cycle", "valves_closed"], ["GO:0060047"]),
        ("heart_isovolumetric_relaxation", "Isovolumetric Ventricular Relaxation Phase", "animals-anatomy", "terracotta", "slate_blue", {"phase": "ivr", "lv_scale": 0.85, "rv_scale": 0.88, "av_open": 0.0, "sl_open": 0.0, "wall_t": 4.8, "pressure_bar": 8.0}, ["ivr", "cardiac_cycle", "lusitropy"], ["GO:0060047"]),
        ("heart_atrial_systole_kick", "Late Diastolic Atrial Systole Kick", "animals-anatomy", "terracotta", "slate_blue", {"phase": "atrial_kick", "lv_scale": 1.22, "rv_scale": 1.15, "av_open": 0.9, "sl_open": 0.0, "wall_t": 4.2, "apex_dx": 6.5}, ["atrial_kick", "preload", "diastole"], ["UBERON:0002081"]),
        ("heart_rapid_passive_filling", "Early Diastolic Rapid Ventricular Filling", "animals-anatomy", "terracotta", "sage_teal", {"phase": "diastole", "lv_scale": 1.02, "rv_scale": 1.0, "av_open": 1.15, "sl_open": 0.0, "wall_t": 4.4, "apex_dx": 3.5}, ["rapid_filling", "e_wave", "diastole"], ["GO:0060047"]),
        ("heart_diastasis_slow_filling", "Mid-Diastolic Diastasis Equilibration", "animals-anatomy", "terracotta", "slate_blue", {"phase": "diastole", "lv_scale": 1.1, "rv_scale": 1.06, "av_open": 0.55, "sl_open": 0.0, "wall_t": 4.6, "volume_ring": True}, ["diastasis", "cardiac_cycle"], ["GO:0060047"]),
        ("heart_reduced_ejection", "Late Systolic Reduced Ejection Phase", "animals-anatomy", "terracotta", "slate_blue", {"phase": "systole", "lv_scale": 0.84, "rv_scale": 0.86, "av_open": 0.0, "sl_open": 0.55, "wall_t": 5.8, "pressure_bar": 22.0}, ["reduced_ejection", "systole"], ["GO:0060047"]),
        ("heart_mitral_regurgitation_jet", "Four-Chamber Mitral Regurgitation Systolic Jet", "clinical-medical", "terracotta", "dusty_plum", {"phase": "systole", "lv_scale": 1.12, "rv_scale": 0.92, "av_open": 0.25, "sl_open": 0.85, "flow_mode": "regurg_mitral", "wall_t": 4.6}, ["mitral_regurgitation", "valvulopathy"], ["MONDO:0005196"]),
        ("heart_aortic_regurgitation_jet", "Four-Chamber Aortic Regurgitation Diastolic Jet", "clinical-medical", "terracotta", "muted_ochre", {"phase": "diastole", "lv_scale": 1.25, "rv_scale": 0.95, "av_open": 0.9, "sl_open": 0.35, "flow_mode": "regurg_aortic", "aorta_w": 11.0}, ["aortic_regurgitation", "volume_overload"], ["MONDO:0004968"]),
        ("heart_tricuspid_regurgitation", "Four-Chamber Tricuspid Regurgitation Jet", "clinical-medical", "slate_blue", "terracotta", {"phase": "systole", "lv_scale": 0.88, "rv_scale": 1.22, "av_open": 0.2, "sl_open": 0.8, "flow_mode": "regurg_tricuspid", "wall_t": 4.4}, ["tricuspid_regurgitation", "right_heart"], ["HP:0005180"]),
        ("heart_aortic_stenosis_afterload", "Aortic Stenosis High-Afterload Systolic Ejection", "clinical-medical", "terracotta", "slate_blue", {"phase": "systole", "lv_scale": 0.82, "rv_scale": 0.9, "av_open": 0.0, "sl_open": 0.25, "wall_t": 8.0, "aorta_w": 6.5, "pressure_bar": 30.0}, ["aortic_stenosis", "pressure_overload"], ["MONDO:0004969"]),
        ("heart_mitral_stenosis_la_dilation", "Mitral Stenosis Impaired Diastolic Filling", "clinical-medical", "terracotta", "slate_blue", {"phase": "diastole", "lv_scale": 0.86, "rv_scale": 1.08, "av_open": 0.28, "sl_open": 0.0, "wall_t": 4.6, "apex_dx": 2.0}, ["mitral_stenosis", "left_atrium"], ["MONDO:0004992"]),
        ("heart_pulmonary_hypertension_rv", "Pulmonary Hypertension Right Ventricular Strain", "clinical-medical", "slate_blue", "terracotta", {"phase": "systole", "lv_scale": 0.85, "rv_scale": 1.32, "av_open": 0.0, "sl_open": 0.65, "wall_t": 5.0, "pa_w": 11.5}, ["pulmonary_hypertension", "cor_pulmonale"], ["MONDO:0005149"]),
        ("heart_high_preload_frank_starling", "Frank-Starling High-Preload Ventricular Stretch", "animals-anatomy", "terracotta", "sage_teal", {"phase": "diastole", "lv_scale": 1.32, "rv_scale": 1.24, "av_open": 1.1, "sl_open": 0.0, "wall_t": 3.8, "volume_ring": True}, ["frank_starling", "preload", "edv"], ["GO:0060047"]),
        ("heart_hyperdynamic_inotropy", "Positive Inotropy Hyperdynamic Systole", "animals-anatomy", "terracotta", "muted_ochre", {"phase": "systole", "lv_scale": 0.68, "rv_scale": 0.72, "av_open": 0.0, "sl_open": 1.2, "wall_t": 6.8, "pressure_bar": 28.0}, ["inotropy", "ejection_fraction", "contractility"], ["GO:0060047"]),
        ("heart_hfref_reduced_ef", "Systolic Heart Failure Reduced Ejection Fraction", "clinical-medical", "terracotta", "slate_blue", {"phase": "systole", "lv_scale": 1.3, "rv_scale": 1.12, "av_open": 0.0, "sl_open": 0.45, "wall_t": 3.2, "apex_dx": 8.0, "volume_ring": True}, ["hfref", "heart_failure", "systolic_dysfunction"], ["MONDO:0005252"]),
        ("heart_hfpef_stiff_diastole", "Diastolic Heart Failure Preserved Ejection Fraction", "clinical-medical", "terracotta", "dusty_plum", {"phase": "diastole", "lv_scale": 0.84, "rv_scale": 0.94, "av_open": 0.75, "sl_open": 0.0, "wall_t": 8.4, "pressure_bar": 15.0}, ["hfpef", "diastolic_dysfunction", "stiff_lv"], ["MONDO:0005252"]),
        ("heart_exercise_cardiac_output", "Exercise-Induced High Cardiac Output Cycle", "animals-anatomy", "terracotta", "sage_teal", {"phase": "systole", "lv_scale": 0.72, "rv_scale": 0.76, "av_open": 0.0, "sl_open": 1.15, "wall_t": 6.0, "apex_dx": 5.5, "volume_ring": True}, ["cardiac_output", "exercise_physiology"], ["GO:0060047"]),
        ("heart_fetal_shunt_circulation", "Four-Chamber Fetal Parallel Circulation", "animals-anatomy", "dusty_plum", "slate_blue", {"phase": "diastole", "lv_scale": 0.95, "rv_scale": 1.15, "av_open": 0.85, "sl_open": 0.25, "wall_t": 4.2, "pa_w": 10.5}, ["fetal_circulation", "shunt"], ["UBERON:0000948"]),
        ("heart_right_heart_failure", "Isolated Right Ventricular Decompensation", "clinical-medical", "slate_blue", "terracotta", {"phase": "diastole", "lv_scale": 0.88, "rv_scale": 1.38, "av_open": 0.95, "sl_open": 0.0, "wall_t": 4.4, "pa_w": 10.0}, ["rv_failure", "venous_congestion"], ["MONDO:0005252"]),
        ("heart_hypovolemic_underfilling", "Hypovolemic Shock Underfilled Four-Chamber Heart", "clinical-medical", "terracotta", "lab_graphite", {"phase": "diastole", "lv_scale": 0.72, "rv_scale": 0.74, "av_open": 0.7, "sl_open": 0.0, "wall_t": 5.2, "pressure_bar": 5.0}, ["hypovolemia", "shock", "low_preload"], ["HP:0011106"]),
        ("heart_aortic_root_dilation", "Aortic Root Aneurysmal Dilation Four-Chamber", "clinical-medical", "terracotta", "muted_ochre", {"phase": "systole", "lv_scale": 1.0, "rv_scale": 0.94, "av_open": 0.0, "sl_open": 0.9, "aorta_w": 13.5, "wall_t": 4.8}, ["aortic_aneurysm", "marfan", "aortopathy"], ["MONDO:0019256"]),
        ("heart_bradycardia_prolonged_fill", "Bradycardic Prolonged Diastolic Filling Heart", "animals-anatomy", "terracotta", "slate_blue", {"phase": "diastole", "lv_scale": 1.28, "rv_scale": 1.18, "av_open": 1.05, "sl_open": 0.0, "wall_t": 4.0, "apex_dx": 7.5}, ["bradycardia", "stroke_volume"], ["HP:0001662"]),
        ("heart_tachycardia_short_diastole", "Tachycardic Abbreviated Diastolic Filling Heart", "clinical-medical", "terracotta", "dusty_plum", {"phase": "systole", "lv_scale": 0.76, "rv_scale": 0.8, "av_open": 0.15, "sl_open": 0.95, "wall_t": 5.6, "pressure_bar": 12.0}, ["tachycardia", "diastolic_time"], ["HP:0001649"]),
    ]),

    ("heart_structural_pathology", "Congenital, Hypertrophic & Structural Cardiomyopathies", [
        ("struct_secundum_asd", "Ostium Secundum Atrial Septal Defect Left-to-Right Shunt", "clinical-medical", "terracotta", "slate_blue", {"mode": "asd", "septum_w": 7.0, "defect_h": 8.0, "dilate": 1.5}, ["asd", "congenital_heart", "shunt"], ["MONDO:0006664"]),
        ("struct_primum_asd", "Ostium Primum Atrial Septal Defect", "clinical-medical", "terracotta", "slate_blue", {"mode": "asd", "septum_w": 6.5, "defect_h": 11.0, "dilate": 2.5}, ["asd", "endocardial_cushion"], ["MONDO:0006664"]),
        ("struct_pfo_tunnel", "Patent Foramen Ovale Interatrial Flap", "clinical-medical", "slate_blue", "terracotta", {"mode": "pfo", "septum_w": 8.0, "defect_h": 5.0, "dilate": 0.0}, ["pfo", "paradoxical_embolism"], ["HP:0001655"]),
        ("struct_membranous_vsd", "Perimembranous Ventricular Septal Defect", "clinical-medical", "terracotta", "slate_blue", {"mode": "vsd", "septum_w": 7.5, "defect_y": 66.0, "defect_h": 8.0}, ["vsd", "congenital_heart", "shunt"], ["MONDO:0002070"]),
        ("struct_muscular_vsd", "Apical Muscular Ventricular Septal Defect", "clinical-medical", "terracotta", "slate_blue", {"mode": "vsd", "septum_w": 8.0, "defect_y": 80.0, "defect_h": 7.0}, ["muscular_vsd", "shunt"], ["MONDO:0002070"]),
        ("struct_eisenmenger_vsd", "Eisenmenger Syndrome Reversed Right-to-Left VSD Shunt", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "tof", "septum_w": 8.5, "defect_y": 70.0, "defect_h": 11.0, "dilate": 3.0}, ["eisenmenger", "cyanotic_chd"], ["MONDO:0015924"]),
        ("struct_tetralogy_fallot", "Tetralogy of Fallot Overriding Aorta and VSD", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "tof", "septum_w": 7.0, "defect_y": 65.0, "defect_h": 9.5, "lv_wall": 5.5, "dilate": 1.0}, ["tetralogy_of_fallot", "cyanotic_chd"], ["MONDO:0008542"]),
        ("struct_avsd_complete", "Complete Atrioventricular Septal Defect Canal", "clinical-medical", "terracotta", "slate_blue", {"mode": "avsd", "septum_w": 7.0, "defect_y": 64.0, "defect_h": 9.5, "dilate": 2.0}, ["avsd", "av_canal"], ["MONDO:0016060"]),
        ("struct_patent_ductus_arteriosus", "Patent Ductus Arteriosus Aortopulmonary Shunt", "clinical-medical", "terracotta", "slate_blue", {"mode": "pda", "septum_w": 7.5, "lv_wall": 6.0, "dilate": 1.5}, ["pda", "congenital_heart"], ["MONDO:0006897"]),
        ("struct_aortic_coarctation", "Juxtaductal Coarctation of the Aorta", "clinical-medical", "terracotta", "slate_blue", {"mode": "coarctation", "septum_w": 8.5, "lv_wall": 10.5, "dilate": 0.0}, ["coarctation", "aorta", "lvh"], ["MONDO:0006704"]),
        ("struct_concentric_lvh", "Concentric Left Ventricular Hypertrophy", "clinical-medical", "terracotta", "slate_blue", {"mode": "hcm", "septum_w": 11.0, "lv_wall": 13.0, "dilate": -1.5}, ["concentric_lvh", "hypertension"], ["HP:0001712"]),
        ("struct_eccentric_lvh", "Eccentric Left Ventricular Volume Hypertrophy", "clinical-medical", "terracotta", "slate_blue", {"mode": "none", "septum_w": 6.5, "lv_wall": 6.0, "dilate": 5.5}, ["eccentric_lvh", "volume_overload"], ["HP:0001712"]),
        ("struct_hcm_asymmetric_septum", "Hypertrophic Obstructive Cardiomyopathy Septal Bulge", "clinical-medical", "terracotta", "dusty_plum", {"mode": "hcm", "septum_w": 12.5, "lv_wall": 11.0, "dilate": -1.0}, ["hcm", "hocm", "lvot_obstruction"], ["MONDO:0005045"]),
        ("struct_hcm_apical", "Apical Hypertrophic Cardiomyopathy Spade Cavity", "clinical-medical", "terracotta", "slate_blue", {"mode": "hcm", "septum_w": 10.0, "lv_wall": 14.5, "dilate": -2.5}, ["apical_hcm", "cardiomyopathy"], ["MONDO:0005045"]),
        ("struct_dilated_cardiomyopathy", "Dilated Cardiomyopathy Biventricular Thinning", "clinical-medical", "terracotta", "slate_blue", {"mode": "none", "septum_w": 4.8, "lv_wall": 3.5, "dilate": 7.0}, ["dcm", "dilated_cardiomyopathy"], ["MONDO:0005021"]),
        ("struct_restrictive_amyloid", "Cardiac Amyloidosis Restrictive Infiltration", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "amyloid", "septum_w": 11.5, "lv_wall": 11.5, "dilate": -1.0}, ["cardiac_amyloidosis", "rcm"], ["MONDO:0019065"]),
        ("struct_lv_noncompaction", "Left Ventricular Noncompaction Trabeculations", "clinical-medical", "terracotta", "dusty_plum", {"mode": "noncompaction", "septum_w": 7.0, "lv_wall": 5.0, "dilate": 3.0}, ["lvnc", "trabeculation", "cardiomyopathy"], ["MONDO:0016107"]),
        ("struct_transmural_lateral_mi", "Transmural Lateral Wall Myocardial Infarction Scar", "clinical-medical", "terracotta", "lab_graphite", {"mode": "infarct", "septum_w": 7.0, "lv_wall": 5.5, "scar_x": 86.0, "scar_y": 79.0}, ["myocardial_infarction", "fibrotic_scar"], ["MONDO:0005068"]),
        ("struct_septal_mi_scar", "Anteroseptal Myocardial Infarction Wall Thinning", "clinical-medical", "terracotta", "lab_graphite", {"mode": "infarct", "septum_w": 5.5, "lv_wall": 6.5, "scar_x": 63.0, "scar_y": 80.0}, ["septal_infarct", "ischemic_heart"], ["MONDO:0005068"]),
        ("struct_apical_aneurysm_thrombus", "Post-Infarction LV Apical Aneurysm with Mural Thrombus", "clinical-medical", "terracotta", "slate_blue", {"mode": "aneurysm", "septum_w": 6.5, "lv_wall": 5.0, "dilate": 2.5}, ["lv_aneurysm", "mural_thrombus"], ["MONDO:0005068"]),
        ("struct_takotsubo_apical_balloon", "Takotsubo Stress Cardiomyopathy Apical Ballooning", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "aneurysm", "septum_w": 7.5, "lv_wall": 6.0, "dilate": 4.5}, ["takotsubo", "stress_cardiomyopathy"], ["MONDO:0017165"]),
        ("struct_pericardial_effusion_mod", "Moderate Circumferential Pericardial Effusion", "clinical-medical", "terracotta", "sage_teal", {"mode": "none", "septum_w": 7.0, "lv_wall": 6.5, "pericardial_gap": 4.5}, ["pericardial_effusion", "pericardium"], ["HP:0001698"]),
        ("struct_cardiac_tamponade", "Cardiac Tamponade Compressive Chamber Collapse", "clinical-medical", "terracotta", "muted_ochre", {"mode": "none", "septum_w": 7.5, "lv_wall": 7.0, "dilate": -3.0, "pericardial_gap": 7.5}, ["cardiac_tamponade", "obstructive_shock"], ["MONDO:0004668"]),
        ("struct_constrictive_pericarditis", "Calcific Constrictive Pericarditis Rigid Shell", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "none", "septum_w": 8.0, "lv_wall": 6.5, "dilate": -2.0, "pericardial_gap": 3.0}, ["constrictive_pericarditis", "diastolic_check"], ["MONDO:0001750"]),
        ("struct_arrhythmogenic_rv_cm", "Arrhythmogenic Right Ventricular Cardiomyopathy", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "infarct", "septum_w": 6.5, "lv_wall": 6.5, "scar_x": 38.0, "scar_y": 78.0, "dilate": 3.5}, ["arvc", "fibrofatty_replacement"], ["MONDO:0016587"]),
    ]),

    ("cardiac_conduction", "Cardiac Electrical Conduction System", [
        ("cond_normal_sinus_pathway", "Intact Cardiac Conduction System SA to Purkinje", "animals-anatomy", "muted_ochre", "terracotta", {"block_site": "none", "sa_r": 5.2, "av_r": 4.5, "purk_density": 4}, ["conduction_system", "sa_node", "purkinje"], ["UBERON:0002350"]),
        ("cond_sa_node_pacemaker", "Sinoatrial Node Dominant Pacemaker Automaticity", "animals-anatomy", "muted_ochre", "slate_blue", {"block_site": "none", "sa_r": 6.8, "av_r": 4.0, "purk_density": 3}, ["sa_node", "pacemaker"], ["UBERON:0002351"]),
        ("cond_av_node_delay", "Atrioventricular Node Physiological Conduction Delay", "animals-anatomy", "muted_ochre", "slate_blue", {"block_site": "none", "sa_r": 4.4, "av_r": 6.4, "purk_density": 4}, ["av_node", "pr_interval"], ["UBERON:0002352"]),
        ("cond_his_purkinje_dense", "Dense Subendocardial His-Purkinje Arborization", "animals-anatomy", "muted_ochre", "sage_teal", {"block_site": "none", "sa_r": 4.8, "av_r": 4.4, "purk_density": 6}, ["bundle_of_his", "purkinje_fibers"], ["UBERON:0002354"]),
        ("cond_sa_exit_block", "Sinoatrial Node Exit Block Sick Sinus Syndrome", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "sa", "sa_r": 5.5, "av_r": 4.5, "purk_density": 4}, ["sick_sinus", "sa_block"], ["MONDO:0005471"]),
        ("cond_av_nodal_block", "Atrioventricular Nodal Conduction Block", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "av", "sa_r": 5.0, "av_r": 5.0, "purk_density": 4}, ["av_block", "heart_block"], ["HP:0001678"]),
        ("cond_infrahisian_his_block", "Infra-Hisian Complete Bundle of His Block", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "his", "sa_r": 5.0, "av_r": 4.4, "purk_density": 4}, ["his_block", "complete_heart_block"], ["HP:0001709"]),
        ("cond_rbbb_right_bundle", "Right Bundle Branch Conduction Block", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "rbb", "sa_r": 5.0, "av_r": 4.5, "purk_density": 4}, ["rbbb", "bundle_branch_block"], ["HP:0011712"]),
        ("cond_lbbb_left_bundle", "Left Bundle Branch Conduction Block", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "lbb", "sa_r": 5.0, "av_r": 4.5, "purk_density": 5}, ["lbbb", "bundle_branch_block"], ["HP:0011713"]),
        ("cond_lafb_anterior_fascicle", "Left Anterior Fascicular Hemiblock", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "lafb", "sa_r": 4.8, "av_r": 4.4, "purk_density": 4}, ["lafb", "fascicular_block"], ["HP:0011714"]),
        ("cond_lpfb_posterior_fascicle", "Left Posterior Fascicular Hemiblock", "clinical-medical", "muted_ochre", "terracotta", {"block_site": "lpfb", "sa_r": 4.8, "av_r": 4.4, "purk_density": 4}, ["lpfb", "fascicular_block"], ["HP:0011715"]),
        ("cond_wpw_left_kent", "Wolff-Parkinson-White Left Lateral Accessory Pathway", "clinical-medical", "muted_ochre", "dusty_plum", {"accessory": "kent_left", "sa_r": 5.0, "av_r": 4.4, "purk_density": 4}, ["wpw", "accessory_pathway", "preexcitation"], ["MONDO:0008681"]),
        ("cond_wpw_right_kent", "Wolff-Parkinson-White Right Free-Wall Accessory Pathway", "clinical-medical", "muted_ochre", "dusty_plum", {"accessory": "kent_right", "sa_r": 5.0, "av_r": 4.4, "purk_density": 4}, ["wpw", "kent_bundle"], ["MONDO:0008681"]),
        ("cond_avnrt_dual_pathway", "AV Nodal Reentrant Tachycardia Slow-Fast Loop", "clinical-medical", "muted_ochre", "terracotta", {"accessory": "avnrt_reentry", "sa_r": 4.6, "av_r": 5.4, "purk_density": 4}, ["avnrt", "svt", "reentry"], ["MONDO:0005302"]),
        ("cond_atrial_flutter_isthmus", "Cavotricuspid Isthmus Atrial Flutter Macro-Reentry", "clinical-medical", "muted_ochre", "terracotta", {"accessory": "flutter_loop", "sa_r": 4.4, "av_r": 4.5, "purk_density": 4}, ["atrial_flutter", "macroreentry"], ["HP:0004749"]),
        ("cond_pulmonary_vein_afib_focus", "Left Atrial Pulmonary Vein Ectopic AFib Trigger", "clinical-medical", "muted_ochre", "dusty_plum", {"ectopic": (86, 44), "sa_r": 4.5, "av_r": 4.5, "purk_density": 4}, ["afib_trigger", "pulmonary_vein"], ["MONDO:0004981"]),
        ("cond_ra_ectopic_pac", "Right Atrial Ectopic Premature Contraction Focus", "clinical-medical", "muted_ochre", "terracotta", {"ectopic": (34, 48), "sa_r": 4.5, "av_r": 4.5, "purk_density": 4}, ["pac", "atrial_tachycardia"], ["HP:0006699"]),
        ("cond_junctional_escape_focus", "AV Junctional Escape Pacemaker Focus", "clinical-medical", "muted_ochre", "sage_teal", {"block_site": "sa", "ectopic": (60, 62), "sa_r": 4.2, "av_r": 5.5, "purk_density": 4}, ["junctional_rhythm", "escape"], ["HP:0004751"]),
        ("cond_rvot_pvc_focus", "Right Ventricular Outflow Tract Ectopic PVC Focus", "clinical-medical", "muted_ochre", "terracotta", {"ectopic": (48, 72), "sa_r": 4.8, "av_r": 4.4, "purk_density": 4}, ["rvot_pvc", "ventricular_ectopy"], ["HP:0006682"]),
        ("cond_lv_apex_scar_vt", "Left Ventricular Apical Scar-Mediated VT Focus", "clinical-medical", "muted_ochre", "terracotta", {"ectopic": (78, 92), "sa_r": 4.6, "av_r": 4.4, "purk_density": 5}, ["scar_vt", "reentry"], ["HP:0004756"]),
        ("cond_lv_freewall_ectopy", "Left Ventricular Lateral Wall Ectopic Focus", "clinical-medical", "muted_ochre", "dusty_plum", {"ectopic": (90, 74), "sa_r": 4.8, "av_r": 4.4, "purk_density": 4}, ["pvc", "ventricular_arrhythmia"], ["HP:0006682"]),
        ("cond_rv_apex_pacing_lead", "Right Ventricular Apical Pacemaker Activation Site", "clinical-medical", "slate_blue", "sage_teal", {"ectopic": (44, 88), "sa_r": 4.4, "av_r": 4.4, "purk_density": 3}, ["rv_pacing", "pacemaker"], ["UBERON:0002350"]),
        ("cond_his_bundle_pacing", "Physiologic His-Bundle Conduction System Pacing", "clinical-medical", "sage_teal", "muted_ochre", {"ectopic": (62, 65), "sa_r": 4.8, "av_r": 4.4, "purk_density": 5}, ["his_pacing", "resynchronization"], ["UBERON:0002354"]),
        ("cond_crt_biventricular_lbbb", "Cardiac Resynchronization Therapy in LBBB", "clinical-medical", "slate_blue", "sage_teal", {"block_site": "lbb", "ectopic": (92, 72), "sa_r": 4.6, "av_r": 4.4, "purk_density": 4}, ["crt", "biventricular_pacing"], ["HP:0011713"]),
        ("cond_fascicular_verapamil_vt", "Left Posterior Fascicular Idiopathic VT Focus", "clinical-medical", "muted_ochre", "dusty_plum", {"ectopic": (82, 85), "sa_r": 4.6, "av_r": 4.4, "purk_density": 5}, ["fascicular_vt", "purkinje_vt"], ["HP:0004756"]),
    ]),

    ("ecg_rhythm_strip", "ECG Rhythm Strips & Arrhythmia Classification", [
        ("ecg_normal_sinus_rhythm", "Normal Sinus Rhythm ECG P-QRS-T Strip", "signaling-arrows", "terracotta", "slate_blue", {"mode": "nsr", "n_beats": 3, "qrs_h": 26.0, "p_h": 5.5, "t_h": 8.5, "pr_frac": 0.22}, ["ecg", "normal_sinus", "pqrst"], ["GO:0086001"]),
        ("ecg_sinus_bradycardia", "Sinus Bradycardia Slow Regular Rhythm ECG", "clinical-medical", "slate_blue", "sage_teal", {"mode": "nsr", "n_beats": 2, "qrs_h": 27.0, "p_h": 5.5, "t_h": 9.0, "pr_frac": 0.20, "caliper": (29, 73, 94)}, ["bradycardia", "ecg"], ["HP:0001662"]),
        ("ecg_sinus_tachycardia", "Sinus Tachycardia Rapid Regular Rhythm ECG", "clinical-medical", "terracotta", "muted_ochre", {"mode": "nsr", "n_beats": 5, "qrs_h": 25.0, "p_h": 5.0, "t_h": 7.5, "pr_frac": 0.20}, ["tachycardia", "ecg"], ["HP:0001649"]),
        ("ecg_atrial_fibrillation_rvr", "Atrial Fibrillation Irregularly Irregular RVR ECG", "clinical-medical", "terracotta", "dusty_plum", {"mode": "afib", "qrs_h": 26.0, "t_h": 7.0, "r_locs": [0.12, 0.31, 0.45, 0.68, 0.85]}, ["afib", "arrhythmia", "ecg"], ["MONDO:0004981"]),
        ("ecg_atrial_fibrillation_controlled", "Rate-Controlled Atrial Fibrillation Fibrillatory Baseline ECG", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "afib", "qrs_h": 25.0, "t_h": 7.5, "r_locs": [0.18, 0.52, 0.82], "caliper": (36, 66, 94)}, ["afib", "rate_control", "ecg"], ["MONDO:0004981"]),
        ("ecg_atrial_flutter_sawtooth", "Typical Atrial Flutter Sawtooth F-Waves ECG", "clinical-medical", "terracotta", "muted_ochre", {"mode": "aflutter", "qrs_h": 26.0, "y_base": 74.0}, ["atrial_flutter", "sawtooth", "ecg"], ["HP:0004749"]),
        ("ecg_svt_narrow_regular", "Supraventricular Tachycardia Narrow-Complex Regular ECG", "clinical-medical", "dusty_plum", "terracotta", {"mode": "nsr", "n_beats": 6, "qrs_h": 26.0, "p_h": 0.0, "t_h": 6.0, "pr_frac": 0.14}, ["svt", "avnrt", "ecg"], ["MONDO:0005302"]),
        ("ecg_av_block_first_degree", "First-Degree AV Block Prolonged PR Interval ECG", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "nsr", "n_beats": 3, "qrs_h": 25.0, "p_h": 5.5, "t_h": 8.0, "pr_frac": 0.36, "caliper": (22, 33, 94)}, ["first_degree_avb", "pr_prolongation"], ["HP:0011705"]),
        ("ecg_av_block_mobitz1", "Second-Degree AV Block Mobitz Type I Wenckebach ECG", "clinical-medical", "terracotta", "muted_ochre", {"mode": "avb2_m1", "n_beats": 4, "qrs_h": 25.0, "p_h": 5.5, "t_h": 8.0, "pr_frac": 0.18}, ["wenckebach", "mobitz_1", "av_block"], ["HP:0011706"]),
        ("ecg_av_block_mobitz2", "Second-Degree AV Block Mobitz Type II Dropped Beat ECG", "clinical-medical", "terracotta", "dusty_plum", {"mode": "avb2_m2", "n_beats": 3, "qrs_h": 26.0, "p_h": 5.5, "t_h": 8.5, "pr_frac": 0.22}, ["mobitz_2", "av_block", "ecg"], ["HP:0011707"]),
        ("ecg_av_block_third_degree", "Third-Degree Complete Heart Block AV Dissociation ECG", "clinical-medical", "terracotta", "slate_blue", {"mode": "avb3", "n_beats": 2, "qrs_h": 24.0, "p_h": 0.0, "t_h": 8.0, "pr_frac": 0.25, "qrs_w": 0.16}, ["complete_heart_block", "av_dissociation"], ["HP:0001709"]),
        ("ecg_isolated_pvc", "Isolated Premature Ventricular Contraction ECG", "clinical-medical", "terracotta", "dusty_plum", {"mode": "pvc", "n_beats": 3, "qrs_h": 26.0, "p_h": 5.0, "t_h": 8.0, "pr_frac": 0.22}, ["pvc", "ventricular_ectopy"], ["HP:0006682"]),
        ("ecg_ventricular_bigeminy", "Ventricular Bigeminy Alternating Normal and PVC Beats ECG", "clinical-medical", "dusty_plum", "terracotta", {"mode": "bigeminy", "n_beats": 4, "qrs_h": 25.0, "p_h": 5.0, "t_h": 7.5, "pr_frac": 0.20}, ["bigeminy", "pvc", "ecg"], ["HP:0006682"]),
        ("ecg_monomorphic_vt_fast", "Monomorphic Ventricular Tachycardia Wide Regular ECG", "clinical-medical", "terracotta", "muted_ochre", {"mode": "vt", "cycles": 5.5, "qrs_h": 27.0, "y_base": 66.0}, ["vt", "ventricular_tachycardia"], ["HP:0004756"]),
        ("ecg_monomorphic_vt_slow", "Slow Monomorphic Ventricular Tachycardia ECG", "clinical-medical", "terracotta", "dusty_plum", {"mode": "vt", "cycles": 3.5, "qrs_h": 28.0, "y_base": 66.0}, ["slow_vt", "wide_complex"], ["HP:0004756"]),
        ("ecg_torsades_de_pointes", "Torsades de Pointes Polymorphic Twisting VT ECG", "clinical-medical", "dusty_plum", "terracotta", {"mode": "torsades", "y_base": 64.0}, ["torsades", "polymorphic_vt", "long_qt"], ["HP:0001664"]),
        ("ecg_coarse_vfib", "Coarse Ventricular Fibrillation Chaotic Waveform ECG", "clinical-medical", "terracotta", "lab_graphite", {"mode": "vfib", "seed": 1.0, "y_base": 64.0}, ["vfib", "cardiac_arrest"], ["HP:0001663"]),
        ("ecg_fine_vfib", "Fine Low-Amplitude Ventricular Fibrillation ECG", "clinical-medical", "lab_graphite", "terracotta", {"mode": "vfib", "seed": 2.7, "y_base": 68.0}, ["fine_vfib", "defibrillation"], ["HP:0001663"]),
        ("ecg_asystole_flatline", "Ventricular Asystole Isoelectric Flatline ECG", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "asystole", "y_base": 66.0}, ["asystole", "cardiac_arrest"], ["HP:0001695"]),
        ("ecg_ventricular_paced", "Ventricular Demand Pacemaker Pacing Spikes ECG", "clinical-medical", "sage_teal", "slate_blue", {"mode": "paced", "n_beats": 3, "qrs_h": 24.0, "p_h": 4.5, "t_h": 7.0, "pr_frac": 0.24, "qrs_w": 0.16}, ["paced_rhythm", "pacemaker_spike"], ["GO:0086001"]),
        ("ecg_junctional_escape", "Junctional Escape Rhythm Absent P-Waves ECG", "clinical-medical", "slate_blue", "sage_teal", {"mode": "nsr", "n_beats": 2, "qrs_h": 24.0, "p_h": 0.0, "t_h": 8.0, "pr_frac": 0.18}, ["junctional_rhythm", "escape"], ["HP:0004751"]),
        ("ecg_accelerated_idiotachy", "Accelerated Idioventricular Reperfusion Rhythm ECG", "clinical-medical", "muted_ochre", "terracotta", {"mode": "vt", "cycles": 2.5, "qrs_h": 22.0, "y_base": 68.0}, ["aivr", "reperfusion_arrhythmia"], ["HP:0004756"]),
        ("ecg_sinus_arrhythmia_resp", "Respiratory Sinus Arrhythmia Normal Beat-to-Beat Variation", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "afib", "qrs_h": 25.0, "t_h": 8.5, "r_locs": [0.16, 0.42, 0.78]}, ["hrv", "sinus_arrhythmia"], ["GO:0086001"]),
        ("ecg_wide_qrs_hyperk_sine", "Severe Hyperkalemia Sine-Wave Pre-Arrest ECG", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "vt", "cycles": 4.0, "qrs_h": 19.0, "y_base": 64.0}, ["hyperkalemia", "sine_wave_ecg"], ["HP:0002153"]),
        ("ecg_low_voltage_tamponade", "Low-Voltage QRS Pericardial Tamponade Strip ECG", "clinical-medical", "slate_blue", "lab_graphite", {"mode": "nsr", "n_beats": 4, "qrs_h": 11.0, "p_h": 2.5, "t_h": 3.5, "pr_frac": 0.22}, ["low_voltage", "electrical_alternans"], ["HP:0001698"]),
    ]),

    ("ecg_ischemia_morphology", "ECG ST-T Ischemia, Infarction & Bundle Morphology", [
        ("morph_normal_pqrst_ref", "Canonical Single P-QRS-T ECG Complex Reference", "signaling-arrows", "slate_blue", "sage_teal", {"st_elev": 0.0, "st_shape": "flat", "r_height": 32.0, "t_amp": 12.0}, ["pqrst", "ecg_morphology"], ["GO:0086001"]),
        ("morph_stemi_tombstone", "Acute Transmural STEMI Convex Tombstone ST Elevation", "clinical-medical", "terracotta", "muted_ochre", {"st_elev": 15.0, "st_shape": "convex", "r_height": 28.0, "t_amp": 17.0}, ["stemi", "st_elevation", "mi"], ["MONDO:0005068"]),
        ("morph_stemi_hyperacute_t", "Hyperacute Peaked Broad T-Wave Early STEMI", "clinical-medical", "terracotta", "dusty_plum", {"st_elev": 6.0, "st_shape": "convex", "r_height": 28.0, "t_amp": 26.0}, ["hyperacute_t", "early_stemi"], ["MONDO:0005068"]),
        ("morph_stemi_pathologic_q", "Subacute STEMI Pathologic Q-Wave and T Inversion", "clinical-medical", "terracotta", "slate_blue", {"st_elev": 7.0, "st_shape": "convex", "q_depth": 18.0, "r_height": 18.0, "t_amp": -14.0}, ["pathologic_q", "transmural_mi"], ["MONDO:0005068"]),
        ("morph_nstemi_horiz_dep", "Subendocardial Ischemia Horizontal ST Depression", "clinical-medical", "terracotta", "slate_blue", {"st_elev": -10.0, "st_shape": "flat", "r_height": 30.0, "t_amp": 8.0}, ["nstemi", "st_depression", "ischemia"], ["MONDO:0005068"]),
        ("morph_nstemi_downsloping", "Severe Demand Ischemia Downsloping ST Depression", "clinical-medical", "terracotta", "dusty_plum", {"st_elev": -9.0, "st_shape": "downsloping", "r_height": 30.0, "t_amp": -12.0}, ["downsloping_st", "lv_strain"], ["MONDO:0005068"]),
        ("morph_wellens_biphasic_t", "Wellens Syndrome Type A Biphasic T-Wave LAD Stenosis", "clinical-medical", "dusty_plum", "terracotta", {"st_elev": 1.0, "st_shape": "flat", "r_height": 30.0, "t_biphasic": True}, ["wellens", "proximal_lad", "biphasic_t"], ["MONDO:0005068"]),
        ("morph_wellens_deep_inv_t", "Wellens Syndrome Type B Deep Symmetric T Inversion", "clinical-medical", "dusty_plum", "slate_blue", {"st_elev": 0.0, "st_shape": "flat", "r_height": 30.0, "t_amp": -20.0}, ["wellens_b", "t_inversion"], ["MONDO:0005068"]),
        ("morph_pericarditis_concave", "Acute Pericarditis Diffuse Concave ST Elevation", "clinical-medical", "sage_teal", "terracotta", {"st_elev": 9.0, "st_shape": "concave", "r_height": 31.0, "t_amp": 14.0}, ["pericarditis", "concave_st"], ["MONDO:0005900"]),
        ("morph_lbbb_notched_r", "Left Bundle Branch Block Broad Notched R-Wave", "clinical-medical", "slate_blue", "terracotta", {"qrs_notch": "lbbb", "st_elev": -4.0, "r_height": 30.0, "t_amp": -11.0}, ["lbbb", "discordant_st"], ["HP:0011713"]),
        ("morph_lbbb_sgarbossa_conc", "LBBB Concordant ST Elevation Sgarbossa Criteria", "clinical-medical", "terracotta", "muted_ochre", {"qrs_notch": "lbbb", "st_elev": 11.0, "r_height": 29.0, "t_amp": 14.0}, ["sgarbossa", "lbbb_mi"], ["MONDO:0005068"]),
        ("morph_rbbb_rsr_prime", "Right Bundle Branch Block rSR-Prime Rabbit Ears", "clinical-medical", "slate_blue", "dusty_plum", {"qrs_notch": "rbbb", "st_elev": -2.0, "r_height": 30.0, "t_amp": -9.0}, ["rbbb", "rsr_prime"], ["HP:0011712"]),
        ("morph_wpw_delta_wave", "WPW Pre-Excitation Short PR and Slurred Delta Wave", "clinical-medical", "muted_ochre", "dusty_plum", {"qrs_notch": "delta", "r_height": 32.0, "t_amp": -7.0, "p_amp": 6.0}, ["delta_wave", "wpw"], ["MONDO:0008681"]),
        ("morph_prolonged_qt_lqt1", "Prolonged QT Interval Broad-Based T-Wave LQT1", "clinical-medical", "dusty_plum", "muted_ochre", {"st_elev": 0.0, "qt_stretch": 11.0, "r_height": 30.0, "t_amp": 14.0}, ["long_qt", "lqt1", "repolarization"], ["MONDO:0002442"]),
        ("morph_prolonged_qt_lqt3", "Prolonged QT Interval Long Isoelectric ST Segment LQT3", "clinical-medical", "dusty_plum", "terracotta", {"st_elev": 0.0, "qt_stretch": 14.0, "r_height": 29.0, "t_amp": 10.0}, ["long_qt", "lqt3", "scn5a"], ["MONDO:0002442"]),
        ("morph_short_qt_syndrome", "Short QT Syndrome Abbreviated Repolarization Peaked T", "clinical-medical", "sage_teal", "dusty_plum", {"st_elev": 0.0, "qt_stretch": -8.0, "r_height": 31.0, "t_amp": 19.0}, ["short_qt", "channelopathy"], ["MONDO:0019002"]),
        ("morph_brugada_type1_coved", "Brugada Syndrome Type 1 Coved ST Elevation", "clinical-medical", "terracotta", "dusty_plum", {"st_elev": 14.0, "st_shape": "coved", "r_height": 29.0, "t_amp": -12.0}, ["brugada", "scn5a", "coved_st"], ["MONDO:0015263"]),
        ("morph_osborn_j_wave", "Hypothermia Prominent Osborn J-Wave Deflection", "clinical-medical", "slate_blue", "sage_teal", {"qrs_notch": "osborn", "r_height": 30.0, "t_amp": 8.0}, ["osborn_wave", "hypothermia"], ["HP:0002045"]),
        ("morph_hyperkalemia_peaked_t", "Hyperkalemia Narrow Tented Peaked T-Wave", "clinical-medical", "muted_ochre", "terracotta", {"st_elev": 0.0, "r_height": 28.0, "t_amp": 29.0, "p_amp": 2.5}, ["hyperkalemia", "peaked_t"], ["HP:0002153"]),
        ("morph_hypokalemia_u_wave", "Hypokalemia Flattened T-Wave and Prominent U-Wave", "clinical-medical", "slate_blue", "muted_ochre", {"st_elev": -4.0, "r_height": 30.0, "t_amp": 4.0, "u_wave": 11.0}, ["hypokalemia", "u_wave"], ["HP:0002900"]),
        ("morph_digoxin_scooped_st", "Digitalis Effect Scooped Sagging ST Segment", "clinical-medical", "sage_teal", "muted_ochre", {"st_elev": -8.0, "st_shape": "concave", "qt_stretch": -5.0, "r_height": 30.0, "t_amp": 5.0}, ["digoxin_effect", "scooped_st"], ["CHEBI:4551"]),
        ("morph_de_winter_st_t", "De Winter Anterior Equivalent Upsloping ST Depression", "clinical-medical", "terracotta", "muted_ochre", {"st_elev": -7.0, "st_shape": "concave", "r_height": 26.0, "t_amp": 24.0}, ["de_winter", "lad_occlusion"], ["MONDO:0005068"]),
        ("morph_early_repol_j_notch", "Benign Early Repolarization Concave J-Point Elevation", "signaling-arrows", "sage_teal", "slate_blue", {"st_elev": 5.0, "st_shape": "concave", "r_height": 33.0, "t_amp": 15.0}, ["early_repolarization", "j_point"], ["GO:0086001"]),
        ("morph_old_q_wave_scar", "Chronic Healed Myocardial Infarction Deep Q-Wave", "clinical-medical", "lab_graphite", "slate_blue", {"st_elev": 0.0, "q_depth": 20.0, "r_height": 14.0, "t_amp": 6.0}, ["chronic_mi", "q_wave"], ["MONDO:0005068"]),
        ("morph_hypercalcemia_short_st", "Hypercalcemia Absent ST Segment Abbreviated QT", "clinical-medical", "muted_ochre", "slate_blue", {"st_elev": 0.0, "qt_stretch": -10.0, "r_height": 30.0, "t_amp": 12.0}, ["hypercalcemia", "short_qt"], ["HP:0003072"]),
    ]),

    ("cardiomyocyte_ap", "Cardiomyocyte Action Potentials & Antiarrhythmic Shifts", [
        ("ap_ventricular_canonical", "Canonical Ventricular Cardiomyocyte Action Potential Phases 0-4", "signaling-arrows", "dusty_plum", "terracotta", {"ap_type": "ventricular", "compare_ghost": False, "notch_depth": 6.0, "plateau_y": 38.0}, ["action_potential", "ventricular", "electrophysiology"], ["GO:0086002"]),
        ("ap_ventricular_phase0_ina", "Phase 0 Rapid Nav1.5 Sodium Influx Upstroke", "signaling-arrows", "dusty_plum", "terracotta", {"ap_type": "ventricular", "compare_ghost": False, "upstroke_dx": 1.5, "current_arrow": "ina"}, ["phase_0", "nav1_5", "depolarization"], ["GO:0086002"]),
        ("ap_ventricular_phase1_ito", "Phase 1 Transient Outward Potassium Ito Notch", "signaling-arrows", "dusty_plum", "sage_teal", {"ap_type": "ventricular", "compare_ghost": False, "notch_depth": 13.0, "plateau_y": 39.0}, ["phase_1", "ito_notch", "epicardial"], ["GO:0086002"]),
        ("ap_ventricular_phase2_ical", "Phase 2 L-Type Calcium Cav1.2 Plateau Balance", "signaling-arrows", "dusty_plum", "muted_ochre", {"ap_type": "ventricular", "compare_ghost": False, "plateau_y": 36.0, "current_arrow": "ical"}, ["phase_2", "cav1_2", "plateau"], ["GO:0086002"]),
        ("ap_ventricular_phase3_ikr", "Phase 3 Rapid Delayed Rectifier hERG IKr Repolarization", "signaling-arrows", "dusty_plum", "slate_blue", {"ap_type": "ventricular", "compare_ghost": False, "apd_shift": 0.0, "current_arrow": "ikr"}, ["phase_3", "herg", "repolarization"], ["GO:0086002"]),
        ("ap_sa_nodal_pacemaker", "SA Nodal Pacemaker Action Potential Spontaneous Phase 4", "signaling-arrows", "muted_ochre", "terracotta", {"ap_type": "nodal", "slope_s": 1.0, "current_arrow": "ifunny"}, ["sa_node", "pacemaker", "funny_current"], ["GO:0086016"]),
        ("ap_sa_sympathetic_accel", "Sympathetic Beta-1 Steepened SA Nodal Pacemaker Slope", "signaling-arrows", "terracotta", "muted_ochre", {"ap_type": "nodal", "slope_s": 1.75, "current_arrow": "ifunny"}, ["sympathetic", "chronotropy", "hcn4"], ["GO:0086016"]),
        ("ap_sa_parasympathetic_vagal", "Vagal M2 Muscarinic Flattened SA Pacemaker Slope", "signaling-arrows", "slate_blue", "sage_teal", {"ap_type": "nodal", "slope_s": 0.45}, ["vagal_tone", "acetylcholine", "ikach"], ["GO:0086016"]),
        ("ap_av_nodal_slow_response", "AV Nodal Slow Calcium-Dependent Action Potential", "signaling-arrows", "muted_ochre", "slate_blue", {"ap_type": "nodal", "slope_s": 0.72}, ["av_node", "slow_response"], ["GO:0086016"]),
        ("ap_atrial_triangular", "Atrial Cardiomyocyte Short Triangular Action Potential", "signaling-arrows", "slate_blue", "sage_teal", {"ap_type": "atrial", "apd_shift": -4.0}, ["atrial_ap", "ikur"], ["GO:0086003"]),
        ("ap_atrial_afib_remodel", "AFib Electrical Remodeling Shortened Atrial APD", "clinical-medical", "slate_blue", "terracotta", {"ap_type": "atrial", "apd_shift": -12.0}, ["afib_remodeling", "short_erp"], ["MONDO:0004981"]),
        ("ap_purkinje_long_plateau", "Purkinje Fiber Prominent Notch and Long Plateau AP", "signaling-arrows", "muted_ochre", "dusty_plum", {"ap_type": "ventricular", "compare_ghost": False, "notch_depth": 10.0, "apd_shift": 10.0, "plateau_y": 40.0}, ["purkinje_ap", "long_apd"], ["UBERON:0002354"]),
        ("ap_class_ia_procainamide", "Class IA Antiarrhythmic Slowed Upstroke and Prolonged APD", "clinical-medical", "dusty_plum", "terracotta", {"ap_type": "ventricular", "upstroke_dx": 6.5, "apd_shift": 10.0}, ["class_ia", "sodium_blocker"], ["GO:0086002"]),
        ("ap_class_ib_lidocaine", "Class IB Antiarrhythmic Shortened Ventricular APD", "clinical-medical", "sage_teal", "dusty_plum", {"ap_type": "ventricular", "upstroke_dx": 3.5, "apd_shift": -11.0}, ["class_ib", "lidocaine", "short_apd"], ["GO:0086002"]),
        ("ap_class_ic_flecainide", "Class IC Antiarrhythmic Markedly Slowed Phase 0 Upstroke", "clinical-medical", "terracotta", "dusty_plum", {"ap_type": "ventricular", "upstroke_dx": 9.0, "apd_shift": 0.0}, ["class_ic", "flecainide", "nav1_5"], ["GO:0086002"]),
        ("ap_class_iii_amiodarone", "Class III Potassium Blocker Prolonged Repolarization APD", "clinical-medical", "dusty_plum", "muted_ochre", {"ap_type": "ventricular", "upstroke_dx": 2.0, "apd_shift": 15.0, "current_arrow": "ikr"}, ["class_iii", "herg_block", "long_apd"], ["GO:0086002"]),
        ("ap_class_iv_verapamil", "Class IV Calcium Blocker Depressed Plateau and Nodal Slope", "clinical-medical", "slate_blue", "muted_ochre", {"ap_type": "ventricular", "plateau_y": 48.0, "apd_shift": -6.0}, ["class_iv", "ccb", "cav1_2"], ["GO:0086002"]),
        ("ap_ead_phase2_torsades", "Early Afterdepolarization Triggering Torsades de Pointes", "clinical-medical", "terracotta", "dusty_plum", {"ap_type": "ventricular", "apd_shift": 10.0, "afterdepol": "ead"}, ["ead", "long_qt", "triggered_activity"], ["HP:0001664"]),
        ("ap_dad_phase4_ca_overload", "Delayed Afterdepolarization from SR Calcium Overload", "clinical-medical", "terracotta", "muted_ochre", {"ap_type": "ventricular", "apd_shift": -4.0, "afterdepol": "dad"}, ["dad", "ca_overload", "ncx"], ["GO:0086002"]),
        ("ap_ischemic_depolarized_rest", "Ischemic Cardiomyocyte Elevated Resting Potential and Short APD", "clinical-medical", "lab_graphite", "terracotta", {"ap_type": "ventricular", "upstroke_dx": 7.5, "plateau_y": 46.0, "apd_shift": -14.0}, ["ischemia", "katp_channel"], ["MONDO:0005068"]),
        ("ap_hyperkalemia_inactivation", "Hyperkalemia Depolarized Phase 4 and Slowed Phase 0", "clinical-medical", "muted_ochre", "terracotta", {"ap_type": "ventricular", "upstroke_dx": 8.0, "apd_shift": -8.0, "notch_depth": 3.0}, ["hyperkalemia", "nav_inactivation"], ["HP:0002153"]),
        ("ap_hypokalemia_prolonged_repol", "Hypokalemia Reduced IKr and Prolonged Phase 3 Tail", "clinical-medical", "slate_blue", "dusty_plum", {"ap_type": "ventricular", "apd_shift": 13.0, "notch_depth": 4.0}, ["hypokalemia", "ikr_reduction"], ["HP:0002900"]),
        ("ap_brugada_loss_of_dome", "Brugada Epicardial Action Potential Loss-of-Dome", "clinical-medical", "terracotta", "dusty_plum", {"ap_type": "atrial", "upstroke_dx": 4.5, "apd_shift": -16.0}, ["brugada", "loss_of_dome", "ito"], ["MONDO:0015263"]),
        ("ap_midmyocardial_m_cell", "Midmyocardial M-Cell Intrinsic Prolonged Action Potential", "signaling-arrows", "dusty_plum", "sage_teal", {"ap_type": "ventricular", "apd_shift": 12.0, "notch_depth": 8.0, "plateau_y": 36.0}, ["m_cell", "transmural_dispersion"], ["GO:0086002"]),
        ("ap_endocardial_no_notch", "Subendocardial Ventricular AP Minimal Phase 1 Notch", "signaling-arrows", "slate_blue", "terracotta", {"ap_type": "ventricular", "compare_ghost": False, "notch_depth": 1.5, "plateau_y": 37.0, "apd_shift": 3.0}, ["endocardial_ap", "ventricular"], ["GO:0086002"]),
    ]),

    ("ttubule_cicr", "T-Tubule & SR Dyad Ca2+-Induced Ca2+ Release", [
        ("cicr_canonical_systolic", "Cardiomyocyte T-Tubule Dyad Ca2+-Induced Ca2+ Release", "receptors-membranes", "slate_blue", "dusty_plum", {"ca_spark": 1.0, "ryr_open": True, "serca_active": True, "tt_depth": 58.0}, ["cicr", "t_tubule", "ryr2", "cav1_2"], ["GO:0060402"]),
        ("cicr_diastolic_rest", "Diastolic Quiescent Dyad Closed RyR2 and SR Reloading", "receptors-membranes", "slate_blue", "sage_teal", {"ca_spark": 0.35, "ryr_open": False, "serca_active": True, "tt_depth": 58.0}, ["diastole", "serca2a", "sr_store"], ["GO:0060402"]),
        ("cicr_beta_adrenergic_pka", "Beta-Adrenergic PKA Phosphorylation Enhanced CICR", "receptors-membranes", "terracotta", "muted_ochre", {"ca_spark": 1.55, "ryr_open": True, "serca_active": True, "pln_phos": True, "tt_depth": 56.0}, ["pka", "phospholamban", "inotropy"], ["GO:0060402"]),
        ("cicr_ca_spark_local", "Elementary Local Ryanodine Receptor Calcium Spark", "receptors-membranes", "dusty_plum", "muted_ochre", {"ca_spark": 1.25, "ryr_open": True, "serca_active": False, "tt_depth": 54.0}, ["ca_spark", "ryr2_cluster"], ["GO:0060402"]),
        ("cicr_diastolic_ryr2_leak", "Heart Failure Leaky RyR2 Diastolic SR Calcium Leak", "clinical-medical", "terracotta", "dusty_plum", {"ca_spark": 1.4, "ryr_open": True, "serca_active": False, "dyad_gap": 13.0, "ncx_mode": "forward"}, ["ryr2_leak", "cpvt", "heart_failure"], ["MONDO:0005252"]),
        ("cicr_ttubule_detubulation", "Heart Failure T-Tubule Remodeling and Widened Dyadic Cleft", "clinical-medical", "slate_blue", "lab_graphite", {"ca_spark": 0.55, "ryr_open": True, "serca_active": True, "tt_depth": 48.0, "dyad_gap": 16.0}, ["detubulation", "orphaned_ryr2"], ["MONDO:0005252"]),
        ("cicr_serca2a_downregulation", "Failing Myocardium Impaired SERCA2a Calcium Reuptake", "clinical-medical", "dusty_plum", "lab_graphite", {"ca_spark": 0.65, "ryr_open": False, "serca_active": False, "tt_depth": 58.0, "dyad_gap": 10.0}, ["serca2a", "lusitropy", "hf"], ["GO:0060402"]),
        ("cicr_ncx_forward_extrusion", "Forward-Mode Na+/Ca2+ Exchanger Diastolic Ca2+ Extrusion", "receptors-membranes", "sage_teal", "slate_blue", {"ca_spark": 0.7, "ryr_open": False, "serca_active": True, "ncx_mode": "forward", "tt_depth": 60.0}, ["ncx1", "ca_extrusion"], ["GO:0060402"]),
        ("cicr_ncx_reverse_digoxin", "Reverse-Mode NCX Calcium Entry via Na/K-ATPase Inhibition", "clinical-medical", "muted_ochre", "terracotta", {"ca_spark": 1.35, "ryr_open": True, "serca_active": True, "ncx_mode": "reverse", "tt_depth": 58.0}, ["digoxin", "reverse_ncx", "inotropy"], ["GO:0060402"]),
        ("cicr_cav12_ccb_blockade", "L-Type Cav1.2 Calcium Channel Antagonist Attenuation", "clinical-medical", "slate_blue", "muted_ochre", {"ca_spark": 0.4, "ryr_open": False, "serca_active": True, "ncx_mode": "blocked", "tt_depth": 56.0}, ["ccb", "cav1_2", "negative_inotropy"], ["GO:0060402"]),
        ("cicr_calsequestrin_buffering", "Junctional SR Calsequestrin High-Capacity Ca2+ Buffering", "receptors-membranes", "dusty_plum", "sage_teal", {"ca_spark": 0.85, "ryr_open": False, "serca_active": True, "tt_depth": 62.0, "dyad_gap": 7.0}, ["calsequestrin", "casq2", "sr_lumen"], ["GO:0060402"]),
        ("cicr_camkii_hyperphos", "CaMKII Hyperphosphorylation Arrhythmogenic Ca2+ Wave", "clinical-medical", "terracotta", "dusty_plum", {"ca_spark": 1.6, "ryr_open": True, "serca_active": True, "pln_phos": True, "dyad_gap": 8.0, "ncx_mode": "forward"}, ["camkii", "ca_wave", "dad"], ["GO:0060402"]),
        ("cicr_cpvt_ryr2_mutation", "CPVT Catecholaminergic RyR2 Gain-of-Function Release", "clinical-medical", "terracotta", "muted_ochre", {"ca_spark": 1.5, "ryr_open": True, "serca_active": True, "tt_depth": 60.0, "dyad_gap": 7.5}, ["cpvt", "ryr2_mutation"], ["MONDO:0017990"]),
        ("cicr_junctophilin2_tether", "Junctophilin-2 Tight Dyadic Coupling Architecture", "receptors-membranes", "sage_teal", "dusty_plum", {"ca_spark": 1.05, "ryr_open": True, "serca_active": True, "tt_depth": 64.0, "dyad_gap": 6.0}, ["junctophilin2", "dyad_coupling"], ["GO:0060402"]),
        ("cicr_deep_ventricular_ttubule", "Deep Axial Ventricular T-Tubule Membrane Invagination", "receptors-membranes", "slate_blue", "terracotta", {"ca_spark": 0.95, "ryr_open": True, "serca_active": True, "tt_depth": 68.0, "dyad_gap": 6.5}, ["t_tubule", "ventricular_myocyte"], ["CL:0000746"]),
        ("cicr_shallow_atrial_coupling", "Atrial Myocyte Shallow Subsarcolemmal SR Coupling", "receptors-membranes", "sage_teal", "slate_blue", {"ca_spark": 0.8, "ryr_open": True, "serca_active": True, "tt_depth": 48.0, "dyad_gap": 8.5}, ["atrial_myocyte", "subsarcolemmal_sr"], ["CL:0002129"]),
        ("cicr_phospholamban_inhibition", "Unphosphorylated Phospholamban Brake on SERCA2a", "receptors-membranes", "lab_graphite", "slate_blue", {"ca_spark": 0.5, "ryr_open": False, "serca_active": False, "pln_phos": False, "tt_depth": 61.0}, ["phospholamban", "serca_brake"], ["GO:0060402"]),
        ("cicr_phospholamban_relief", "PKA Ser16 Phospholamban Relief Accelerating Lusitropy", "receptors-membranes", "sage_teal", "muted_ochre", {"ca_spark": 0.75, "ryr_open": False, "serca_active": True, "pln_phos": True, "tt_depth": 61.0}, ["lusitropy", "pln_ser16"], ["GO:0060402"]),
        ("cicr_ischemic_acidosis_dyad", "Myocardial Acidosis Blunted CICR and NCX Overload", "clinical-medical", "lab_graphite", "terracotta", {"ca_spark": 0.45, "ryr_open": True, "serca_active": False, "ncx_mode": "reverse", "dyad_gap": 11.0}, ["acidosis", "ischemia", "ca_overload"], ["MONDO:0005068"]),
        ("cicr_ryanodine_lock_substate", "Pharmacological Ryanodine Locked Subconductance State", "receptors-membranes", "dusty_plum", "terracotta", {"ca_spark": 1.15, "ryr_open": True, "serca_active": False, "ncx_mode": "blocked", "tt_depth": 57.0}, ["ryanodine", "ryr2_pharmacology"], ["CHEBI:8943"]),
        ("cicr_thapsigargin_serca_block", "SERCA2a Inhibition Depleting Sarcoplasmic Reticulum Store", "receptors-membranes", "muted_ochre", "lab_graphite", {"ca_spark": 0.3, "ryr_open": False, "serca_active": False, "ncx_mode": "forward", "dyad_gap": 9.5}, ["thapsigargin", "sr_depletion"], ["GO:0060402"]),
        ("cicr_caffeine_sr_dump", "Caffeine-Sensitized Total SR Calcium Dump", "receptors-membranes", "muted_ochre", "dusty_plum", {"ca_spark": 1.65, "ryr_open": True, "serca_active": False, "tt_depth": 55.0, "dyad_gap": 8.0}, ["caffeine", "ryr2_agonist"], ["CHEBI:27732"]),
        ("cicr_mitochondrial_ca_sink", "Dyadic Calcium Microdomain Coupling to Mitochondria", "organelles", "sage_teal", "dusty_plum", {"ca_spark": 1.2, "ryr_open": True, "serca_active": True, "tt_depth": 63.0, "dyad_gap": 11.0}, ["mcu", "mito_ca_coupling"], ["GO:0060402"]),
        ("cicr_flecainide_ryr2_stabilize", "RyR2 Open-State Stabilization Suppressing Ca2+ Waves", "clinical-medical", "sage_teal", "slate_blue", {"ca_spark": 0.6, "ryr_open": False, "serca_active": True, "pln_phos": True, "dyad_gap": 8.0}, ["ryr2_stabilizer", "antiarrhythmic"], ["GO:0060402"]),
        ("cicr_calcium_alternans_beat", "Discordant Calcium Alternans Beat-to-Beat SR Release", "clinical-medical", "dusty_plum", "terracotta", {"ca_spark": 1.3, "ryr_open": True, "serca_active": True, "ncx_mode": "reverse", "tt_depth": 52.0, "dyad_gap": 12.0}, ["ca_alternans", "t_wave_alternans"], ["GO:0060402"]),
    ]),

    ("sarcomere_crossbridge", "Cardiac Sarcomere & Actin-Myosin Cross-Bridge Cycle", [
        ("sarc_relaxed_diastolic", "Relaxed Diastolic Cardiac Sarcomere Z-Disc to Z-Disc", "organelles", "dusty_plum", "slate_blue", {"contraction": 0.08, "head_angle": 75.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["sarcomere", "z_disc", "diastole"], ["GO:0030017"]),
        ("sarc_resting_optimal_length", "Optimal Preload 2.2-Micron Sarcomere Overlap", "organelles", "dusty_plum", "sage_teal", {"contraction": 0.30, "head_angle": 60.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["sarcomere", "frank_starling"], ["GO:0030017"]),
        ("sarc_ca_troponin_activation", "Calcium-Bound Troponin-C Cross-Bridge Attachment", "organelles", "dusty_plum", "muted_ochre", {"contraction": 0.38, "head_angle": 55.0, "n_rows": 3, "show_titin": True, "ca_bound": True}, ["troponin_c", "tropomyosin", "ca_activation"], ["GO:0030017"]),
        ("sarc_power_stroke_mid", "Myosin Head Pi-Release Power Stroke Sliding Filaments", "organelles", "terracotta", "slate_blue", {"contraction": 0.56, "head_angle": 35.0, "n_rows": 3, "show_titin": True, "ca_bound": True}, ["power_stroke", "myosin_head", "crossbridge"], ["GO:0030017"]),
        ("sarc_peak_systolic_shortening", "Peak Systolic Contracted Cardiac Sarcomere", "organelles", "terracotta", "dusty_plum", {"contraction": 0.78, "head_angle": 22.0, "n_rows": 3, "show_titin": True, "ca_bound": True}, ["systolic_contraction", "h_zone_narrow"], ["GO:0030017"]),
        ("sarc_rigor_atp_depleted", "ATP-Depleted Rigor Locked Cross-Bridge Complex", "organelles", "lab_graphite", "terracotta", {"contraction": 0.66, "head_angle": 18.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["rigor_state", "atp_depletion"], ["GO:0030017"]),
        ("sarc_atp_binding_detachment", "ATP-Mediated Myosin Head Detachment from Actin", "organelles", "sage_teal", "slate_blue", {"contraction": 0.44, "head_angle": 85.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["atp_detachment", "crossbridge_cycle"], ["GO:0030017"]),
        ("sarc_atp_hydrolysis_cocking", "ATP Hydrolysis Pre-Power-Stroke Cocked Myosin Head", "organelles", "muted_ochre", "dusty_plum", {"contraction": 0.22, "head_angle": 105.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["atp_hydrolysis", "cocked_myosin"], ["GO:0030017"]),
        ("sarc_titin_passive_tension", "Stretched Sarcomere Titin Elastic Restoring Spring", "organelles", "slate_blue", "muted_ochre", {"contraction": 0.0, "head_angle": 70.0, "n_rows": 3, "show_titin": True, "ca_bound": False, "z_zig": 2.8}, ["titin", "passive_stiffness"], ["GO:0030017"]),
        ("sarc_n2b_stiff_titin_hfpef", "Short Stiff N2B Titin Isoform in HFpEF Diastole", "clinical-medical", "dusty_plum", "terracotta", {"contraction": 0.14, "head_angle": 65.0, "n_rows": 2, "show_titin": True, "ca_bound": False, "z_zig": 3.0}, ["titin_n2b", "hfpef"], ["MONDO:0005252"]),
        ("sarc_n2ba_compliant_titin", "Compliant Long N2BA Titin Isoform in Dilated Myocardium", "clinical-medical", "slate_blue", "sage_teal", {"contraction": 0.04, "head_angle": 78.0, "n_rows": 2, "show_titin": True, "ca_bound": False, "z_zig": 1.6}, ["titin_n2ba", "dcm"], ["MONDO:0005021"]),
        ("sarc_super_relaxed_srx", "Myosin Super-Relaxed State Folded Against Thick Filament", "organelles", "slate_blue", "dusty_plum", {"contraction": 0.18, "head_angle": 12.0, "n_rows": 3, "show_titin": False, "ca_bound": False}, ["srx_myosin", "mavacamten_target"], ["GO:0030017"]),
        ("sarc_disordered_relaxed_drx", "Disordered-Relaxed Myosin Heads Primed for HCM Hypercontractility", "clinical-medical", "terracotta", "muted_ochre", {"contraction": 0.48, "head_angle": 82.0, "n_rows": 3, "show_titin": False, "ca_bound": True}, ["drx_myosin", "hcm"], ["MONDO:0005045"]),
        ("sarc_myosin_inhibitor_stabilize", "Allosteric Cardiac Myosin Inhibitor Reducing Cross-Bridges", "clinical-medical", "sage_teal", "dusty_plum", {"contraction": 0.26, "head_angle": 15.0, "n_rows": 3, "show_titin": True, "ca_bound": False}, ["myosin_inhibitor", "hcm_therapy"], ["GO:0030017"]),
        ("sarc_myosin_activator_omecamtiv", "Cardiac Myosin Activator Prolonging Duty Ratio", "clinical-medical", "terracotta", "sage_teal", {"contraction": 0.62, "head_angle": 42.0, "n_rows": 3, "show_titin": True, "ca_bound": True}, ["myosin_activator", "systolic_ejection"], ["GO:0030017"]),
        ("sarc_mybpc3_c_zone_collar", "Myosin-Binding Protein C C-Zone Regulatory Collar", "organelles", "dusty_plum", "muted_ochre", {"contraction": 0.34, "head_angle": 50.0, "n_rows": 2, "show_titin": True, "ca_bound": True}, ["mybpc3", "c_zone"], ["GO:0030017"]),
        ("sarc_hcm_myh7_hypercontractile", "MYH7 Beta-Myosin Mutation Hypercontractile Sarcomere", "clinical-medical", "terracotta", "dusty_plum", {"contraction": 0.84, "head_angle": 28.0, "n_rows": 3, "show_titin": True, "ca_bound": True, "z_zig": 2.6}, ["myh7", "hcm", "hypercontractility"], ["MONDO:0005045"]),
        ("sarc_dcm_hypocontractile", "Dilated Cardiomyopathy Hypocontractile Reduced Overlap", "clinical-medical", "slate_blue", "lab_graphite", {"contraction": 0.10, "head_angle": 48.0, "n_rows": 2, "show_titin": True, "ca_bound": False}, ["dcm", "hypocontractility"], ["MONDO:0005021"]),
        ("sarc_ca_sensitizer_levosimendan", "Troponin-C Calcium Sensitizer Inodilator Binding", "clinical-medical", "sage_teal", "muted_ochre", {"contraction": 0.52, "head_angle": 46.0, "n_rows": 2, "show_titin": True, "ca_bound": True}, ["ca_sensitizer", "troponin_c"], ["GO:0030017"]),
        ("sarc_pka_troponin_i_desensitize", "PKA Troponin-I Phosphorylation Accelerating Relaxation", "organelles", "slate_blue", "terracotta", {"contraction": 0.24, "head_angle": 68.0, "n_rows": 2, "show_titin": True, "ca_bound": False}, ["troponin_i", "lusitropy"], ["GO:0030017"]),
        ("sarc_z_disc_mechanosensor", "Z-Disc Alpha-Actinin and MLP Mechanotransduction Complex", "organelles", "lab_graphite", "dusty_plum", {"contraction": 0.40, "head_angle": 58.0, "n_rows": 3, "show_titin": True, "ca_bound": False, "z_zig": 3.4}, ["z_disc", "mechanotransduction"], ["GO:0030018"]),
        ("sarc_overstretched_descending", "Overstretched Descending-Limb Sarcomere Minimal Overlap", "organelles", "muted_ochre", "slate_blue", {"contraction": 0.02, "head_angle": 88.0, "n_rows": 3, "show_titin": True, "ca_bound": False, "z_zig": 1.5}, ["overstretch", "length_tension"], ["GO:0030017"]),
        ("sarc_isometric_tension_hold", "Isometric Cross-Bridge Cycling at Constant Length", "organelles", "dusty_plum", "terracotta", {"contraction": 0.46, "head_angle": 40.0, "n_rows": 3, "show_titin": False, "ca_bound": True}, ["isometric", "crossbridge_force"], ["GO:0030017"]),
        ("sarc_acidotic_blunted_ca", "Acidosis-Impaired Troponin-C Calcium Affinity Sarcomere", "clinical-medical", "lab_graphite", "slate_blue", {"contraction": 0.20, "head_angle": 62.0, "n_rows": 2, "show_titin": False, "ca_bound": False}, ["acidosis", "contractile_depression"], ["GO:0030017"]),
        ("sarc_skeletal_fast_twitch_comp", "High-Density Parallel Myofibril Cross-Bridge Lattice", "organelles", "terracotta", "sage_teal", {"contraction": 0.70, "head_angle": 30.0, "n_rows": 3, "show_titin": False, "ca_bound": True, "z_zig": 1.8}, ["myofibril", "sliding_filament"], ["GO:0030017"]),
    ]),

    ("atherosclerotic_plaque", "Atherosclerotic Plaque Progression & Vulnerability", [
        ("plaque_healthy_artery", "Healthy Tri-Layer Muscular Coronary Artery Cross-Section", "animals-anatomy", "terracotta", "slate_blue", {"stenosis": 0.02, "cap_thick": 2.0, "foam_n": 0, "eccentric": 0.0}, ["coronary_artery", "intima", "media"], ["UBERON:0001621"]),
        ("plaque_intimal_thickening", "Adaptive Intimal Thickening Pre-Atheroma Artery", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.14, "cap_thick": 3.0, "foam_n": 2, "eccentric": 1.0}, ["intimal_thickening", "endothelium"], ["MONDO:0005311"]),
        ("plaque_fatty_streak_foam", "Early Fatty Streak Macrophage Foam Cell Accumulation", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.24, "cap_thick": 3.2, "foam_n": 5, "eccentric": 1.0}, ["fatty_streak", "foam_cells", "ldl"], ["MONDO:0005311"]),
        ("plaque_intermediate_fibrofatty", "Intermediate Fibrofatty Atheroma Lipid Core", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.38, "cap_thick": 4.2, "foam_n": 6, "eccentric": 1.0}, ["atheroma", "lipid_core"], ["MONDO:0005311"]),
        ("plaque_stable_thick_fibrous", "Stable Fibroatheroma Thick Collagenous Fibrous Cap", "clinical-medical", "terracotta", "sage_teal", {"stenosis": 0.52, "cap_thick": 6.5, "foam_n": 4, "eccentric": 1.0}, ["stable_plaque", "fibrous_cap", "angina"], ["MONDO:0005311"]),
        ("plaque_tcfa_vulnerable", "Vulnerable Thin-Cap Fibroatheroma Large Necrotic Core", "clinical-medical", "terracotta", "dusty_plum", {"stenosis": 0.62, "cap_thick": 1.8, "foam_n": 8, "eccentric": 1.0}, ["tcfa", "vulnerable_plaque", "mmp"], ["MONDO:0005311"]),
        ("plaque_rupture_nonocclusive", "Atherosclerotic Plaque Shoulder Rupture with Mural Thrombus", "clinical-medical", "terracotta", "dusty_plum", {"stenosis": 0.56, "cap_thick": 2.0, "ruptured": True, "thrombus": 0.45, "foam_n": 6}, ["plaque_rupture", "nstemi", "thrombus"], ["MONDO:0005068"]),
        ("plaque_rupture_occlusive_stemi", "Plaque Rupture with Subtotal Occlusive Thrombus STEMI", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.64, "cap_thick": 1.8, "ruptured": True, "thrombus": 0.88, "foam_n": 6}, ["occlusive_thrombus", "stemi"], ["MONDO:0005068"]),
        ("plaque_erosion_white_thrombus", "Superficial Plaque Erosion with Platelet-Rich Thrombus", "clinical-medical", "terracotta", "slate_blue", {"stenosis": 0.42, "cap_thick": 5.0, "ruptured": False, "thrombus": 0.55, "foam_n": 3}, ["plaque_erosion", "acs"], ["MONDO:0005311"]),
        ("plaque_intraplaque_hemorrhage", "Intraplaque Hemorrhage from Fragile Vasa Vasorum", "clinical-medical", "terracotta", "dusty_plum", {"stenosis": 0.60, "cap_thick": 3.0, "hemorrhage": True, "foam_n": 5}, ["intraplaque_hemorrhage", "vasa_vasorum"], ["MONDO:0005311"]),
        ("plaque_calcified_sheet", "Advanced Calcified Atherosclerotic Plaque", "clinical-medical", "terracotta", "lab_graphite", {"stenosis": 0.58, "cap_thick": 5.2, "calcified": True, "foam_n": 3}, ["coronary_calcification", "cac"], ["MONDO:0005311"]),
        ("plaque_calcified_nodule_rupture", "Eruptive Calcified Nodule with Luminal Thrombus", "clinical-medical", "terracotta", "lab_graphite", {"stenosis": 0.54, "cap_thick": 2.4, "calcified": True, "ruptured": True, "thrombus": 0.5, "foam_n": 2}, ["calcified_nodule", "acs"], ["MONDO:0005311"]),
        ("plaque_concentric_moderate", "Concentric Moderate 50-Percent Coronary Stenosis", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.50, "eccentric": 0.0}, ["concentric_stenosis", "cad"], ["MONDO:0005010"]),
        ("plaque_concentric_critical", "Critical 85-Percent Concentric Flow-Limiting Stenosis", "clinical-medical", "terracotta", "dusty_plum", {"stenosis": 0.84, "eccentric": 0.0}, ["critical_stenosis", "ffr_positive"], ["MONDO:0005010"]),
        ("plaque_concentric_calcific", "Circumferential 360-Degree Calcified Coronary Ring", "clinical-medical", "lab_graphite", "terracotta", {"stenosis": 0.72, "eccentric": 0.0, "calcified": True}, ["circumferential_calcium", "cad"], ["MONDO:0005010"]),
        ("plaque_statin_regressed", "Statin-Stabilized Regressed Fibrotic Coronary Plaque", "clinical-medical", "sage_teal", "terracotta", {"stenosis": 0.32, "cap_thick": 7.0, "foam_n": 1, "eccentric": 1.0}, ["plaque_regression", "statin"], ["MONDO:0005311"]),
        ("plaque_healed_layered", "Healed Ruptured Plaque Multi-Layered Fibrous Cap", "clinical-medical", "slate_blue", "terracotta", {"stenosis": 0.68, "cap_thick": 6.0, "foam_n": 4, "hemorrhage": False}, ["healed_plaque", "stepwise_progression"], ["MONDO:0005311"]),
        ("plaque_carotid_ulcerated", "Ulcerated Carotid Artery Atheroma Embolic Source", "clinical-medical", "terracotta", "muted_ochre", {"stenosis": 0.70, "cap_thick": 2.2, "ruptured": True, "thrombus": 0.30, "foam_n": 7}, ["carotid_stenosis", "stroke_risk"], ["MONDO:0005311"]),
        ("plaque_monckeberg_medial", "Medial Arterial Calcification Non-Stenotic Pipe-Stem", "clinical-medical", "lab_graphite", "slate_blue", {"stenosis": 0.18, "eccentric": 0.0, "calcified": True}, ["medial_calcification", "ckd_vascular"], ["MONDO:0005311"]),
        ("plaque_vasospasm_prinzmetal", "Coronary Vasospasm Dynamic Concentric Smooth Muscle Constriction", "clinical-medical", "dusty_plum", "terracotta", {"stenosis": 0.76, "eccentric": 0.0}, ["vasospasm", "prinzmetal"], ["MONDO:0005010"]),
        ("plaque_diabetic_diffuse", "Diabetic Diffuse Lipid-Rich Calcified Atheroma", "clinical-medical", "muted_ochre", "terracotta", {"stenosis": 0.66, "cap_thick": 2.8, "calcified": True, "foam_n": 7}, ["diabetic_cad", "atherosclerosis"], ["MONDO:0005311"]),
        ("plaque_cholesterol_cleft_core", "Advanced Necrotic Core with Cholesterol Crystal Clefts", "clinical-medical", "muted_ochre", "dusty_plum", {"stenosis": 0.58, "cap_thick": 3.4, "foam_n": 9, "hemorrhage": True}, ["cholesterol_crystals", "nlrp3"], ["MONDO:0005311"]),
        ("plaque_graft_vasculopathy", "Cardiac Allograft Vasculopathy Concentric Intimal Hyperplasia", "clinical-medical", "slate_blue", "dusty_plum", {"stenosis": 0.62, "eccentric": 0.0}, ["allograft_vasculopathy", "transplant"], ["MONDO:0005311"]),
        ("plaque_spontaneous_dissection", "Spontaneous Coronary Artery Dissection Intramural Hematoma", "clinical-medical", "terracotta", "dusty_plum", {"stenosis": 0.74, "cap_thick": 3.8, "hemorrhage": True, "foam_n": 0}, ["scad", "intramural_hematoma"], ["MONDO:0019026"]),
        ("plaque_cto_organized_thrombus", "Chronic Total Occlusion Calcified Organized Thrombus", "clinical-medical", "lab_graphite", "terracotta", {"stenosis": 0.80, "cap_thick": 4.5, "calcified": True, "thrombus": 0.75, "foam_n": 2}, ["cto", "chronic_occlusion"], ["MONDO:0005010"]),
    ]),

    ("angioplasty_stent", "Coronary Angioplasty & Drug-Eluting Stent Deployment", [
        ("pci_guidewire_crossing", "Coronary Guidewire Crossing Stenotic Lesion", "clinical-medical", "terracotta", "slate_blue", {"stage": "wire", "expand": 0.15, "vessel_tilt": 0.0}, ["pci", "guidewire", "angioplasty"], ["MONDO:0005010"]),
        ("pci_balloon_predilation", "Semi-Compliant Balloon Angioplasty Predilation", "clinical-medical", "terracotta", "slate_blue", {"stage": "balloon_inflated", "expand": 0.65, "n_cells": 4}, ["balloon_angioplasty", "ptca"], ["MONDO:0005010"]),
        ("pci_balloon_high_pressure", "Non-Compliant High-Pressure Post-Dilation Balloon", "clinical-medical", "terracotta", "sage_teal", {"stage": "balloon_inflated", "expand": 0.95, "n_cells": 5}, ["post_dilation", "high_pressure_balloon"], ["MONDO:0005010"]),
        ("pci_balloon_underexpanded", "Underexpanded Angioplasty Balloon in Rigid Calcific Lesion", "clinical-medical", "terracotta", "muted_ochre", {"stage": "balloon_inflated", "expand": 0.35, "n_cells": 4}, ["underexpansion", "calcified_lesion"], ["MONDO:0005010"]),
        ("pci_bare_metal_stent", "Deployed Bare-Metal Slotted-Tube Coronary Stent", "clinical-medical", "terracotta", "lab_graphite", {"stage": "stent_deployed", "expand": 0.90, "n_cells": 5}, ["bms", "coronary_stent"], ["MONDO:0005010"]),
        ("pci_des_sirolimus_eluting", "Drug-Eluting Stent Antiproliferative Wall Diffusion", "clinical-medical", "terracotta", "sage_teal", {"stage": "des_elution", "expand": 0.92, "n_cells": 5}, ["des", "drug_eluting_stent", "sirolimus"], ["MONDO:0005010"]),
        ("pci_des_everolimus_dense", "High-Density Thin-Strut Drug-Eluting Coronary Stent", "clinical-medical", "terracotta", "slate_blue", {"stage": "des_elution", "expand": 0.96, "n_cells": 7}, ["thin_strut_des", "everolimus"], ["MONDO:0005010"]),
        ("pci_des_biodegradable_polymer", "Biodegradable-Polymer Drug-Eluting Stent Scaffold", "clinical-medical", "sage_teal", "terracotta", {"stage": "des_elution", "expand": 0.86, "n_cells": 6, "vessel_tilt": 2.0}, ["bioresorbable", "des"], ["MONDO:0005010"]),
        ("pci_instent_restenosis_neointima", "In-Stent Restenosis Neointimal Smooth Muscle Hyperplasia", "clinical-medical", "terracotta", "dusty_plum", {"stage": "restenosis", "expand": 0.85, "n_cells": 5}, ["isr", "restenosis", "neointima"], ["MONDO:0005010"]),
        ("pci_instent_restenosis_severe", "Severe Diffuse In-Stent Restenosis Lumen Narrowing", "clinical-medical", "terracotta", "muted_ochre", {"stage": "restenosis", "expand": 0.65, "n_cells": 6}, ["diffuse_isr", "restenosis"], ["MONDO:0005010"]),
        ("pci_bifurcation_provisional", "Coronary Bifurcation Provisional Side-Branch Stenting", "clinical-medical", "terracotta", "slate_blue", {"stage": "bifurcation", "expand": 0.88, "n_cells": 5}, ["bifurcation_pci", "side_branch"], ["MONDO:0005010"]),
        ("pci_bifurcation_dk_crush", "Complex Bifurcation Stent Lattice with Side-Branch Wire", "clinical-medical", "terracotta", "sage_teal", {"stage": "bifurcation", "expand": 0.95, "n_cells": 6}, ["dk_crush", "bifurcation_stent"], ["MONDO:0005010"]),
        ("pci_rotational_atherectomy", "Rotational Atherectomy Diamond Burr Plaque Debulking", "clinical-medical", "terracotta", "lab_graphite", {"stage": "atherectomy", "expand": 0.45}, ["atherectomy", "calcium_modification"], ["MONDO:0005010"]),
        ("pci_orbital_atherectomy", "Orbital Atherectomy Eccentric Calcified Plaque Sanding", "clinical-medical", "terracotta", "muted_ochre", {"stage": "atherectomy", "expand": 0.62, "vessel_tilt": 2.5}, ["orbital_atherectomy", "calcific_cad"], ["MONDO:0005010"]),
        ("pci_cutting_balloon_scoring", "Scoring Balloon Angioplasty Plaque Incision", "clinical-medical", "terracotta", "dusty_plum", {"stage": "balloon_inflated", "expand": 0.78, "n_cells": 6}, ["scoring_balloon", "angioplasty"], ["MONDO:0005010"]),
        ("pci_drug_coated_balloon", "Drug-Coated Balloon Antiproliferative Transfer", "clinical-medical", "sage_teal", "dusty_plum", {"stage": "des_elution", "expand": 0.72, "n_cells": 4}, ["dcb", "drug_coated_balloon"], ["MONDO:0005010"]),
        ("pci_stent_malapposition", "Incomplete Stent Apposition Gap Against Arterial Wall", "clinical-medical", "terracotta", "slate_blue", {"stage": "stent_deployed", "expand": 0.55, "n_cells": 5}, ["malapposition", "oct_finding"], ["MONDO:0005010"]),
        ("pci_long_tandem_stent", "Long Multi-Cell Drug-Eluting Coronary Stent", "clinical-medical", "terracotta", "sage_teal", {"stage": "stent_deployed", "expand": 0.92, "n_cells": 8}, ["long_stent", "diffuse_cad"], ["MONDO:0005010"]),
        ("pci_angled_vessel_stent", "Conforming Stent in Angulated Tortuous Coronary Segment", "clinical-medical", "terracotta", "slate_blue", {"stage": "stent_deployed", "expand": 0.84, "n_cells": 5, "vessel_tilt": 4.5}, ["tortuous_vessel", "stent_conformability"], ["MONDO:0005010"]),
        ("pci_carotid_self_expanding", "Self-Expanding Nitinol Carotid Artery Stent", "clinical-medical", "slate_blue", "sage_teal", {"stage": "stent_deployed", "expand": 0.94, "n_cells": 7, "vessel_tilt": -2.5}, ["carotid_stent", "nitinol"], ["MONDO:0005311"]),
        ("pci_renal_ostial_stent", "Renal Artery Stenosis Balloon-Expandable Stent", "clinical-medical", "terracotta", "muted_ochre", {"stage": "balloon_inflated", "expand": 0.85, "n_cells": 4, "vessel_tilt": -3.0}, ["renal_stent", "renovascular"], ["MONDO:0005311"]),
        ("pci_cto_subintimal_wire", "CTO Antegradely Advancing Hydrophilic Guidewire", "clinical-medical", "lab_graphite", "terracotta", {"stage": "wire", "expand": 0.05, "vessel_tilt": 3.0}, ["cto_pci", "guidewire"], ["MONDO:0005010"]),
        ("pci_intravascular_lithotripsy", "Intravascular Lithotripsy Acoustic Balloon Calcium Fracture", "clinical-medical", "terracotta", "dusty_plum", {"stage": "balloon_inflated", "expand": 0.72, "n_cells": 3}, ["ivl", "lithotripsy", "calcified_cad"], ["MONDO:0005010"]),
        ("pci_covered_stent_perforation", "Covered Polytetrafluoroethylene Stent Sealing Perforation", "clinical-medical", "terracotta", "sage_teal", {"stage": "des_elution", "expand": 0.98, "n_cells": 4}, ["covered_stent", "coronary_perforation"], ["MONDO:0005010"]),
        ("pci_peripheral_iliac_stent", "Peripheral Iliac Artery Balloon-Mounted Stent Deployment", "clinical-medical", "slate_blue", "terracotta", {"stage": "balloon_inflated", "expand": 0.90, "n_cells": 7, "vessel_tilt": 2.0}, ["peripheral_stent", "pad"], ["MONDO:0005311"]),
    ]),

    ("tavr_prosthesis", "Transcatheter Aortic Valve Replacement (TAVR)", [
        ("tavr_balloon_exp_systole", "Balloon-Expandable TAVR Prosthesis Open Systolic Ejection", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "balloon_exp", "open_frac": 0.9, "calc_load": 4, "frame_rows": 3}, ["tavr", "balloon_expandable", "aortic_valve"], ["MONDO:0004969"]),
        ("tavr_balloon_exp_diastole", "Balloon-Expandable TAVR Prosthesis Coapted Diastolic Closure", "clinical-medical", "terracotta", "slate_blue", {"frame_type": "balloon_exp", "open_frac": 0.0, "calc_load": 4, "frame_rows": 3}, ["tavr", "diastolic_coaptation"], ["MONDO:0004969"]),
        ("tavr_self_exp_supraannular", "Self-Expanding Supra-Annular Nitinol TAVR Systole", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "self_exp", "open_frac": 0.85, "calc_load": 4, "frame_rows": 4}, ["self_expanding_tavr", "supra_annular"], ["MONDO:0004969"]),
        ("tavr_self_exp_diastole", "Self-Expanding Hourglass TAVR Prosthesis Closed Diastole", "clinical-medical", "terracotta", "slate_blue", {"frame_type": "self_exp", "open_frac": 0.0, "calc_load": 3, "frame_rows": 4}, ["self_expanding_tavr", "nitinol_frame"], ["MONDO:0004969"]),
        ("tavr_transfemoral_delivery", "Crimped TAVR Prosthesis on Transfemoral Delivery Catheter", "clinical-medical", "terracotta", "dusty_plum", {"frame_type": "delivery", "open_frac": 0.1, "calc_load": 5, "frame_rows": 3}, ["tavr_delivery", "transfemoral"], ["MONDO:0004969"]),
        ("tavr_paravalvular_leak", "TAVR Post-Implant Paravalvular Regurgitant Leak Jet", "clinical-medical", "terracotta", "muted_ochre", {"frame_type": "balloon_exp", "open_frac": 0.0, "calc_load": 6, "pvl_leak": True, "frame_rows": 3}, ["paravalvular_leak", "pvl", "tavr"], ["MONDO:0004969"]),
        ("tavr_self_exp_pvl", "Self-Expanding TAVR Heavy Calcification Paravalvular Leak", "clinical-medical", "terracotta", "muted_ochre", {"frame_type": "self_exp", "open_frac": 0.1, "calc_load": 6, "pvl_leak": True, "frame_rows": 4}, ["pvl", "calcific_annulus"], ["MONDO:0004969"]),
        ("tavr_valve_in_valve", "Valve-in-Valve TAVR Inside Degenerated Surgical Bioprosthesis", "clinical-medical", "terracotta", "dusty_plum", {"frame_type": "valve_in_valve", "open_frac": 0.8, "calc_load": 2, "frame_rows": 3}, ["valve_in_valve", "viv_tavr"], ["MONDO:0004969"]),
        ("tavr_viv_diastole", "Valve-in-Valve TAVR Diastolic Leaflet Closure", "clinical-medical", "terracotta", "slate_blue", {"frame_type": "valve_in_valve", "open_frac": 0.0, "calc_load": 2, "frame_rows": 3}, ["valve_in_valve", "bioprosthesis"], ["MONDO:0004969"]),
        ("tavr_low_coronary_ostia", "TAVR High-Risk Low Coronary Ostia Clearance Geometry", "clinical-medical", "terracotta", "muted_ochre", {"frame_type": "balloon_exp", "open_frac": 0.65, "calc_load": 4, "coronary_y": 50.0, "frame_rows": 3}, ["coronary_obstruction", "tavr_planning"], ["MONDO:0004969"]),
        ("tavr_high_coronary_access", "TAVR High Coronary Ostia Optimal Re-Access Clearance", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "balloon_exp", "open_frac": 0.75, "calc_load": 3, "coronary_y": 34.0, "frame_rows": 3}, ["coronary_access", "tavr"], ["MONDO:0004969"]),
        ("tavr_mid_systole_opening", "TAVR Early Systolic Leaflet Opening Transition", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "balloon_exp", "open_frac": 0.45, "calc_load": 3, "frame_rows": 3}, ["tavr_hemodynamics", "systole"], ["MONDO:0004969"]),
        ("tavr_heavy_calcific_as", "TAVR Anchored in Severely Calcified Native Annulus", "clinical-medical", "terracotta", "lab_graphite", {"frame_type": "balloon_exp", "open_frac": 0.82, "calc_load": 6, "frame_rows": 4}, ["calcific_as", "tavr_anchoring"], ["MONDO:0004969"]),
        ("tavr_bicuspid_as_implant", "Self-Expanding TAVR Deployed in Bicuspid Aortic Stenosis", "clinical-medical", "terracotta", "dusty_plum", {"frame_type": "self_exp", "open_frac": 0.60, "calc_load": 5, "frame_rows": 3}, ["bicuspid_tavr", "aortic_stenosis"], ["MONDO:0004969"]),
        ("tavr_pure_ar_anchor", "TAVR Deployment in Non-Calcific Pure Aortic Regurgitation", "clinical-medical", "terracotta", "slate_blue", {"frame_type": "self_exp", "open_frac": 0.70, "calc_load": 0, "frame_rows": 4}, ["aortic_regurgitation", "tavr"], ["MONDO:0004968"]),
        ("tavr_short_frame_dense", "Compact Low-Profile TAVR Stent Frame Architecture", "clinical-medical", "slate_blue", "sage_teal", {"frame_type": "balloon_exp", "open_frac": 0.78, "calc_load": 2, "frame_rows": 2}, ["low_profile_tavr", "stent_frame"], ["MONDO:0004969"]),
        ("tavr_tall_commissural_align", "Tall Commissurally Aligned Self-Expanding TAVR", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "self_exp", "open_frac": 0.92, "calc_load": 3, "coronary_y": 36.0, "frame_rows": 5}, ["commissural_alignment", "tavr"], ["MONDO:0004969"]),
        ("tavr_delivery_high_pos", "Pre-Release High Annular Positioning TAVR Catheter", "clinical-medical", "slate_blue", "muted_ochre", {"frame_type": "delivery", "open_frac": 0.0, "calc_load": 4, "coronary_y": 38.0, "frame_rows": 4}, ["high_implant", "conduction_sparing"], ["MONDO:0004969"]),
        ("tavr_deep_implant_lbbb_risk", "Deep LVOT TAVR Implantation Conduction Risk", "clinical-medical", "terracotta", "dusty_plum", {"frame_type": "balloon_exp", "open_frac": 0.55, "calc_load": 4, "coronary_y": 48.0, "frame_rows": 4}, ["deep_implant", "tavr_lbbb"], ["HP:0011713"]),
        ("tavr_leaflet_thrombosis_halt", "Subclinical TAVR Leaflet Thickening Restricted Opening", "clinical-medical", "terracotta", "muted_ochre", {"frame_type": "balloon_exp", "open_frac": 0.28, "calc_load": 4, "frame_rows": 3}, ["halt", "leaflet_thrombosis"], ["MONDO:0004969"]),
        ("tavr_self_exp_mid_open", "Self-Expanding TAVR Mid-Systolic Pericardial Excursion", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "self_exp", "open_frac": 0.48, "calc_load": 2, "frame_rows": 3}, ["tavr_leaflets", "systole"], ["MONDO:0004969"]),
        ("tavr_redo_tavr_in_tavr", "Redo TAVR-in-TAVR Stacked Prosthetic Frames", "clinical-medical", "dusty_plum", "sage_teal", {"frame_type": "valve_in_valve", "open_frac": 0.88, "calc_load": 4, "coronary_y": 46.0, "frame_rows": 4}, ["redo_tavr", "lifetime_management"], ["MONDO:0004969"]),
        ("tavr_viv_pvl_sealed", "Valve-in-Valve TAVR Residual Paravalvular Jet", "clinical-medical", "terracotta", "muted_ochre", {"frame_type": "valve_in_valve", "open_frac": 0.0, "calc_load": 3, "pvl_leak": True, "frame_rows": 3}, ["viv_pvl", "tavr"], ["MONDO:0004969"]),
        ("tavr_delivery_coronary_protect", "TAVR Delivery with Low Coronary Ostia Protection", "clinical-medical", "terracotta", "sage_teal", {"frame_type": "delivery", "open_frac": 0.25, "calc_load": 3, "coronary_y": 49.0, "frame_rows": 2}, ["chimney_stent", "tavr_delivery"], ["MONDO:0004969"]),
        ("tavr_balloon_exp_zero_calc", "Balloon-Expandable TAVR Sealing Skirt Hemodynamic Model", "clinical-medical", "slate_blue", "sage_teal", {"frame_type": "balloon_exp", "open_frac": 0.96, "calc_load": 0, "coronary_y": 38.0, "frame_rows": 3}, ["sealing_skirt", "tavr_model"], ["MONDO:0004969"]),
    ]),

    ("mitral_clip_repair", "Mitral Edge-to-Edge Clip (TEER) & Valve Repair", [
        ("teer_clip_approach_open", "Transcatheter Mitral Clip Open-Arm Leaflet Approach", "clinical-medical", "terracotta", "slate_blue", {"clip_state": "open_approach", "regurg": 0.75, "annulus_w": 64.0}, ["teer", "mitral_clip", "mr"], ["MONDO:0005196"]),
        ("teer_clip_leaflet_grasp", "Mitral Edge-to-Edge Clip Gripper Leaflet Capture", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "grasping", "regurg": 0.35, "annulus_w": 64.0}, ["leaflet_grasping", "teer"], ["MONDO:0005196"]),
        ("teer_clip_closed_repaired", "Closed Mitral Edge-to-Edge Clip Double-Orifice Repair", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "closed", "regurg": 0.0, "annulus_w": 62.0, "catheter": False}, ["double_orifice", "mitral_repair"], ["MONDO:0005196"]),
        ("teer_clip_closed_catheter", "Closed Mitral Clip Pre-Release Tension Assessment", "clinical-medical", "terracotta", "slate_blue", {"clip_state": "closed", "regurg": 0.0, "annulus_w": 64.0, "catheter": True}, ["teer_release", "mitral_clip"], ["MONDO:0005196"]),
        ("teer_dual_clip_repair", "Dual-Clip Mitral Edge-to-Edge Repair Wide Regurgitant Jet", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "dual_clip", "regurg": 0.0, "annulus_w": 68.0, "catheter": False}, ["dual_clip", "teer"], ["MONDO:0005196"]),
        ("teer_dual_clip_catheter", "Second Mitral Clip Adjacent Deployment on Catheter", "clinical-medical", "terracotta", "dusty_plum", {"clip_state": "dual_clip", "regurg": 0.15, "annulus_w": 68.0, "catheter": True}, ["second_clip", "teer"], ["MONDO:0005196"]),
        ("teer_degenerative_prolapse_mr", "Degenerative Posterior Mitral Prolapse Severe MR Jet", "clinical-medical", "terracotta", "muted_ochre", {"clip_state": "open_approach", "regurg": 0.95, "leaf_prolapse": 0.9, "catheter": False}, ["mitral_prolapse", "primary_mr"], ["MONDO:0005196"]),
        ("teer_flail_leaflet_grasp", "Flail Posterior Mitral Leaflet Clip Stabilization", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "grasping", "regurg": 0.55, "leaf_prolapse": 0.75, "catheter": True}, ["flail_leaflet", "teer"], ["MONDO:0005196"]),
        ("teer_functional_annular_dil", "Functional Secondary MR Dilated Mitral Annulus Tethering", "clinical-medical", "slate_blue", "terracotta", {"clip_state": "open_approach", "regurg": 0.85, "annulus_w": 74.0, "catheter": False}, ["functional_mr", "annular_dilation"], ["MONDO:0005196"]),
        ("teer_functional_mr_repaired", "Secondary Functional MR Corrected via Edge-to-Edge Clip", "clinical-medical", "slate_blue", "sage_teal", {"clip_state": "closed", "regurg": 0.0, "annulus_w": 72.0, "catheter": False}, ["secondary_mr", "teer_repair"], ["MONDO:0005196"]),
        ("teer_annuloplasty_ring", "Transcatheter Mitral Annuloplasty Ring Cinched Coaptation", "clinical-medical", "terracotta", "slate_blue", {"clip_state": "annuloplasty", "regurg": 0.0, "annulus_w": 58.0, "catheter": False}, ["annuloplasty", "mitral_ring"], ["MONDO:0005196"]),
        ("teer_annuloplasty_residual_mr", "Incomplete Annuloplasty Reduction with Residual Central Jet", "clinical-medical", "terracotta", "muted_ochre", {"clip_state": "annuloplasty", "regurg": 0.45, "annulus_w": 66.0, "catheter": False}, ["annuloplasty", "residual_mr"], ["MONDO:0005196"]),
        ("teer_tricuspid_teer_clip", "Tricuspid Transcatheter Edge-to-Edge Repair Clip", "clinical-medical", "slate_blue", "sage_teal", {"clip_state": "closed", "regurg": 0.0, "annulus_w": 70.0, "catheter": True}, ["t_teer", "tricuspid_repair"], ["HP:0005180"]),
        ("teer_tricuspid_open_grasp", "Tricuspid TEER Open-Arm Septal-Anterior Leaflet Capture", "clinical-medical", "slate_blue", "dusty_plum", {"clip_state": "grasping", "regurg": 0.65, "annulus_w": 72.0, "catheter": True}, ["t_teer", "tricuspid_regurgitation"], ["HP:0005180"]),
        ("teer_residual_mr_post_clip", "Mild Residual Regurgitant Jet Adjacent to Mitral Clip", "clinical-medical", "terracotta", "muted_ochre", {"clip_state": "closed", "regurg": 0.30, "annulus_w": 64.0, "catheter": False}, ["residual_mr", "teer_followup"], ["MONDO:0005196"]),
        ("teer_narrow_annulus_clip", "Compact Annulus Single Mitral Clip Coaptation", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "closed", "regurg": 0.0, "annulus_w": 54.0, "catheter": False}, ["mitral_coaptation", "teer"], ["MONDO:0005196"]),
        ("teer_wide_coaptation_gap", "Wide Coaptation Gap Open Clip Positioning", "clinical-medical", "terracotta", "dusty_plum", {"clip_state": "open_approach", "regurg": 0.90, "annulus_w": 72.0, "catheter": True}, ["coaptation_gap", "severe_mr"], ["MONDO:0005196"]),
        ("teer_barlow_bileaflet_prolapse", "Barlow Bileaflet Mitral Prolapse Dual-Clip Grasp", "clinical-medical", "dusty_plum", "terracotta", {"clip_state": "dual_clip", "regurg": 0.25, "leaf_prolapse": 0.65, "annulus_w": 70.0, "catheter": False}, ["barlow_valve", "prolapse"], ["MONDO:0005196"]),
        ("teer_chordal_rupture_mr", "Acute Papillary Chordal Rupture Flail Mitral Jet", "clinical-medical", "terracotta", "muted_ochre", {"clip_state": "open_approach", "regurg": 1.0, "leaf_prolapse": 1.0, "annulus_w": 60.0, "catheter": False}, ["chordal_rupture", "acute_mr"], ["MONDO:0005196"]),
        ("teer_combined_ring_and_clip", "Surgical Annuloplasty Band Stabilizing Mitral Leaflets", "clinical-medical", "sage_teal", "slate_blue", {"clip_state": "annuloplasty", "regurg": 0.0, "annulus_w": 52.0, "catheter": False}, ["surgical_repair", "annuloplasty_band"], ["MONDO:0005196"]),
        ("teer_moderate_prolapse_closed", "Repaired Mild Mitral Prolapse Single Edge Clip", "clinical-medical", "terracotta", "sage_teal", {"clip_state": "closed", "regurg": 0.0, "leaf_prolapse": 0.4, "annulus_w": 62.0, "catheter": False}, ["prolapse_repair", "teer"], ["MONDO:0005196"]),
        ("teer_grasping_narrow_orifice", "Mitral Clip Fine Leaflet Insertion Verification", "clinical-medical", "terracotta", "slate_blue", {"clip_state": "grasping", "regurg": 0.20, "annulus_w": 56.0, "catheter": True}, ["leaflet_insertion", "tee_guidance"], ["MONDO:0005196"]),
        ("teer_tricuspid_dual_clip", "Dual-Clip Tricuspid Edge-to-Edge Clover Repair", "clinical-medical", "slate_blue", "sage_teal", {"clip_state": "dual_clip", "regurg": 0.0, "annulus_w": 74.0, "catheter": False}, ["tricuspid_clip", "clover_repair"], ["HP:0005180"]),
        ("teer_annuloplasty_dilated_lv", "Dilated Cardiomyopathy Indirect Mitral Annuloplasty", "clinical-medical", "slate_blue", "dusty_plum", {"clip_state": "annuloplasty", "regurg": 0.22, "annulus_w": 74.0, "catheter": True}, ["indirect_annuloplasty", "coronary_sinus"], ["MONDO:0005021"]),
        ("teer_prolapse_catheter_align", "Transseptal Steering Catheter Alignment Above Prolapse", "clinical-medical", "terracotta", "slate_blue", {"clip_state": "open_approach", "regurg": 0.60, "leaf_prolapse": 0.55, "annulus_w": 62.0, "catheter": True}, ["transseptal", "steerable_catheter"], ["MONDO:0005196"]),
    ]),

    ("cardiac_pv_loop", "Left Ventricular Pressure-Volume (PV) Loops", [
        ("pv_normal_canonical", "Normal Left Ventricular Pressure-Volume Loop Reference", "signaling-arrows", "terracotta", "slate_blue", {"v_es": 48, "v_ed": 82, "p_edp": 88, "p_sys": 44, "p_peak": 34, "slope_e": 1.0, "show_ghost": False}, ["pv_loop", "stroke_work", "espvr"], ["GO:0060047"]),
        ("pv_increased_preload", "Increased Preload Wider PV Loop Larger Stroke Volume", "signaling-arrows", "terracotta", "sage_teal", {"v_es": 48, "v_ed": 98, "p_edp": 84, "p_sys": 43, "p_peak": 31, "slope_e": 1.0}, ["preload", "frank_starling", "pv_loop"], ["GO:0060047"]),
        ("pv_decreased_preload", "Decreased Preload Hypovolemia Narrower Shifted PV Loop", "signaling-arrows", "slate_blue", "terracotta", {"v_es": 40, "v_ed": 64, "p_edp": 93, "p_sys": 54, "p_peak": 46, "slope_e": 1.0}, ["hypovolemia", "low_preload", "pv_loop"], ["HP:0011106"]),
        ("pv_increased_afterload", "Increased Afterload Tall Narrow PV Loop Reduced SV", "signaling-arrows", "terracotta", "muted_ochre", {"v_es": 58, "v_ed": 82, "p_edp": 87, "p_sys": 30, "p_peak": 23, "slope_e": 1.0}, ["afterload", "hypertension", "pv_loop"], ["GO:0060047"]),
        ("pv_decreased_afterload", "Vasodilator Reduced Afterload Wide Low-Pressure PV Loop", "signaling-arrows", "sage_teal", "slate_blue", {"v_es": 38, "v_ed": 82, "p_edp": 89, "p_sys": 58, "p_peak": 50, "slope_e": 1.0}, ["vasodilator", "afterload_reduction"], ["GO:0060047"]),
        ("pv_positive_inotropy", "Positive Inotropy Steeper ESPVR Larger Ejection Fraction", "signaling-arrows", "terracotta", "sage_teal", {"v_es": 36, "v_ed": 82, "p_edp": 88, "p_sys": 40, "p_peak": 28, "slope_e": 1.45}, ["inotropy", "espvr", "contractility"], ["GO:0060047"]),
        ("pv_negative_inotropy", "Negative Inotropy Flatter ESPVR Smaller Stroke Volume", "clinical-medical", "slate_blue", "dusty_plum", {"v_es": 62, "v_ed": 84, "p_edp": 86, "p_sys": 56, "p_peak": 48, "slope_e": 0.65}, ["negative_inotropy", "beta_blocker"], ["GO:0060047"]),
        ("pv_hfref_systolic_failure", "HFrEF Systolic Heart Failure Right-Shifted Depressed PV Loop", "clinical-medical", "terracotta", "dusty_plum", {"v_es": 72, "v_ed": 100, "p_edp": 78, "p_sys": 58, "p_peak": 52, "slope_e": 0.58}, ["hfref", "systolic_hf", "pv_loop"], ["MONDO:0005252"]),
        ("pv_hfpef_diastolic_stiff", "HFpEF Diastolic Heart Failure Elevated EDPVR PV Loop", "clinical-medical", "dusty_plum", "terracotta", {"v_es": 46, "v_ed": 72, "p_edp": 74, "p_sys": 40, "p_peak": 30, "slope_e": 1.15}, ["hfpef", "edpvr", "diastolic_hf"], ["MONDO:0005252"]),
        ("pv_aortic_stenosis", "Aortic Stenosis Markedly Elevated Systolic Peak PV Loop", "clinical-medical", "terracotta", "muted_ochre", {"v_es": 52, "v_ed": 82, "p_edp": 84, "p_sys": 32, "p_peak": 22, "bulge_top": 18.0, "slope_e": 1.1}, ["aortic_stenosis", "pressure_overload"], ["MONDO:0004969"]),
        ("pv_aortic_regurgitation", "Aortic Regurgitation Absent IVR Wide High-EDV PV Loop", "clinical-medical", "terracotta", "slate_blue", {"v_es": 46, "v_ed": 100, "p_edp": 82, "p_sys": 40, "p_peak": 28, "slanted_ivr": 10.0, "slope_e": 0.95}, ["aortic_regurgitation", "pv_loop"], ["MONDO:0004968"]),
        ("pv_mitral_regurgitation", "Mitral Regurgitation Absent IVC Early Unloading PV Loop", "clinical-medical", "dusty_plum", "terracotta", {"v_es": 40, "v_ed": 96, "p_edp": 84, "p_sys": 48, "p_peak": 38, "slanted_ivc": 12.0, "slope_e": 1.0}, ["mitral_regurgitation", "pv_loop"], ["MONDO:0005196"]),
        ("pv_mitral_stenosis", "Mitral Stenosis Underfilled Small-Volume Left-Shifted PV Loop", "clinical-medical", "slate_blue", "muted_ochre", {"v_es": 42, "v_ed": 66, "p_edp": 93, "p_sys": 50, "p_peak": 42, "slope_e": 1.05}, ["mitral_stenosis", "underfilled_lv"], ["MONDO:0004992"]),
        ("pv_cardiogenic_shock", "Cardiogenic Shock Severely Collapsed Right-Shifted PV Loop", "clinical-medical", "lab_graphite", "terracotta", {"v_es": 74, "v_ed": 96, "p_edp": 76, "p_sys": 66, "p_peak": 62, "slope_e": 0.55}, ["cardiogenic_shock", "low_sw"], ["MONDO:0005252"]),
        ("pv_mcs_lv_unloading", "Mechanical Circulatory Support Left Ventricular PV Unloading", "clinical-medical", "sage_teal", "slate_blue", {"v_es": 42, "v_ed": 64, "p_edp": 94, "p_sys": 64, "p_peak": 60, "slope_e": 0.72}, ["lv_unloading", "mcs", "pv_loop"], ["GO:0060047"]),
        ("pv_iabp_afterload_assist", "Intra-Aortic Balloon Counterpulsation PV Loop Shift", "clinical-medical", "sage_teal", "terracotta", {"v_es": 52, "v_ed": 86, "p_edp": 86, "p_sys": 54, "p_peak": 46, "slope_e": 0.85}, ["iabp", "afterload_unloading"], ["GO:0060047"]),
        ("pv_va_ecmo_afterload_inc", "VA-ECMO Retrograde Afterload Widening LV PV Loop", "clinical-medical", "terracotta", "dusty_plum", {"v_es": 68, "v_ed": 94, "p_edp": 78, "p_sys": 36, "p_peak": 30, "slope_e": 0.70}, ["va_ecmo", "lv_distension"], ["GO:0060047"]),
        ("pv_right_ventricle_triangular", "Normal Right Ventricular Triangular Low-Pressure PV Loop", "signaling-arrows", "slate_blue", "sage_teal", {"v_es": 46, "v_ed": 86, "p_edp": 94, "p_sys": 72, "p_peak": 64, "slanted_ivc": 8.0, "slanted_ivr": 6.0, "show_ghost": False}, ["rv_pv_loop", "low_resistance"], ["GO:0060047"]),
        ("pv_rv_pulmonary_htn", "Pulmonary Hypertension Rectangular High-Pressure RV PV Loop", "clinical-medical", "slate_blue", "terracotta", {"v_es": 62, "v_ed": 94, "p_edp": 84, "p_sys": 46, "p_peak": 36, "slope_e": 0.90}, ["pah_rv", "rv_afterload"], ["MONDO:0005149"]),
        ("pv_exercise_combined", "Aerobic Exercise Combined High Preload and High Inotropy PV", "signaling-arrows", "terracotta", "sage_teal", {"v_es": 34, "v_ed": 94, "p_edp": 86, "p_sys": 38, "p_peak": 26, "slope_e": 1.50}, ["exercise_pv", "stroke_volume"], ["GO:0060047"]),
        ("pv_anrep_effect", "Anrep Homeometric Autoregulation Afterload Adaptation PV", "signaling-arrows", "muted_ochre", "terracotta", {"v_es": 50, "v_ed": 84, "p_edp": 88, "p_sys": 34, "p_peak": 25, "slope_e": 1.30}, ["anrep_effect", "autoregulation"], ["GO:0060047"]),
        ("pv_constrictive_dip_plateau", "Constrictive Pericarditis Steep Filling-Limited PV Loop", "clinical-medical", "lab_graphite", "slate_blue", {"v_es": 44, "v_ed": 68, "p_edp": 76, "p_sys": 50, "p_peak": 44, "slope_e": 1.0}, ["constrictive_pv", "filling_limit"], ["MONDO:0001750"]),
        ("pv_septic_hyperdynamic", "Early Septic Shock Vasoplegic Hyperdynamic PV Loop", "clinical-medical", "sage_teal", "muted_ochre", {"v_es": 34, "v_ed": 86, "p_edp": 90, "p_sys": 60, "p_peak": 52, "slope_e": 1.35}, ["septic_shock", "vasoplegia"], ["MONDO:0005252"]),
        ("pv_venous_occlusion_espvr", "IVC Occlusion Preload-Reduction Family Determining ESPVR", "signaling-arrows", "dusty_plum", "slate_blue", {"v_es": 42, "v_ed": 70, "p_edp": 91, "p_sys": 48, "p_peak": 40, "slope_e": 1.25}, ["espvr_measurement", "ivc_occlusion"], ["GO:0060047"]),
        ("pv_hcm_hyperdynamic_small", "HCM Small-Cavity Hyperdynamic High-Ejection PV Loop", "clinical-medical", "terracotta", "dusty_plum", {"v_es": 32, "v_ed": 66, "p_edp": 77, "p_sys": 34, "p_peak": 24, "slope_e": 1.60}, ["hcm_pv", "hypercontractile"], ["MONDO:0005045"]),
    ]),

    ("coronary_arterial_tree", "Coronary Arterial Tree & Myocardial Perfusion", [
        ("cor_right_dominant_normal", "Normal Right-Dominant Epicardial Coronary Arterial Tree", "animals-anatomy", "terracotta", "slate_blue", {"dominance": "right", "occlusion": "none"}, ["coronary_tree", "right_dominant"], ["UBERON:0001621"]),
        ("cor_left_dominant_normal", "Normal Left-Dominant Coronary Circulation LCx-PDA", "animals-anatomy", "terracotta", "sage_teal", {"dominance": "left", "occlusion": "none"}, ["left_dominant", "lcx"], ["UBERON:0001621"]),
        ("cor_codominant_normal", "Codominant Balanced Coronary Arterial Circulation", "animals-anatomy", "terracotta", "muted_ochre", {"dominance": "codominant", "occlusion": "none", "collateral": True}, ["codominant", "coronary_anatomy"], ["UBERON:0001621"]),
        ("cor_lmca_occlusion", "Left Main Coronary Artery Occlusion Extensive Ischemia", "clinical-medical", "terracotta", "dusty_plum", {"occlusion": "lmca", "dominance": "right"}, ["lmca", "widowmaker", "acs"], ["MONDO:0005068"]),
        ("cor_prox_lad_stemi", "Proximal LAD Occlusion Anterior Wall STEMI Territory", "clinical-medical", "terracotta", "muted_ochre", {"occlusion": "prox_lad", "dominance": "right"}, ["proximal_lad", "anterior_stemi"], ["MONDO:0005068"]),
        ("cor_mid_lad_apical_mi", "Mid-LAD Occlusion Anteroapical Myocardial Infarction", "clinical-medical", "terracotta", "slate_blue", {"occlusion": "mid_lad", "dominance": "right"}, ["mid_lad", "apical_mi"], ["MONDO:0005068"]),
        ("cor_lcx_lateral_mi", "Left Circumflex Occlusion Lateral Wall Ischemia", "clinical-medical", "terracotta", "dusty_plum", {"occlusion": "lcx", "dominance": "right"}, ["lcx_occlusion", "lateral_mi"], ["MONDO:0005068"]),
        ("cor_lcx_left_dom_mi", "Left-Dominant LCx Occlusion Inferolateral Infarction", "clinical-medical", "terracotta", "muted_ochre", {"occlusion": "lcx", "dominance": "left"}, ["left_dom_lcx", "inferolateral_mi"], ["MONDO:0005068"]),
        ("cor_rca_inferior_mi", "Right Coronary Artery Occlusion Inferior STEMI", "clinical-medical", "terracotta", "slate_blue", {"occlusion": "rca", "dominance": "right"}, ["rca_occlusion", "inferior_stemi"], ["MONDO:0005068"]),
        ("cor_pda_posterior_mi", "Posterior Descending Artery Occlusion Inferior-Posterior MI", "clinical-medical", "terracotta", "dusty_plum", {"occlusion": "pda", "dominance": "right"}, ["pda_occlusion", "posterior_mi"], ["MONDO:0005068"]),
        ("cor_rca_to_lad_collaterals", "Rentrop Grade-3 RCA-to-LAD Collateral Perfusion Bridge", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "prox_lad", "collateral": True, "dominance": "right"}, ["collaterals", "rentrop", "cto"], ["MONDO:0005010"]),
        ("cor_lad_to_rca_collaterals", "LAD-to-RCA Intercoronary Collateral Network", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "rca", "collateral": True, "dominance": "right"}, ["collaterals", "rca_cto"], ["MONDO:0005010"]),
        ("cor_cabg_lima_to_lad", "CABG Left Internal Mammary Artery Graft to Mid-LAD", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "prox_lad", "graft": "lima_lad"}, ["cabg", "lima_lad", "bypass"], ["MONDO:0005010"]),
        ("cor_cabg_svg_to_rca", "CABG Saphenous Vein Graft Bypass to Distal RCA", "clinical-medical", "terracotta", "slate_blue", {"occlusion": "rca", "graft": "svg_rca"}, ["cabg", "svg_graft"], ["MONDO:0005010"]),
        ("cor_cabg_multivessel_dual", "Multi-Vessel CABG LIMA-LAD and SVG-RCA Revascularization", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "lmca", "graft": "dual"}, ["multivessel_cabg", "revascularization"], ["MONDO:0005010"]),
        ("cor_lad_stented_prox", "Proximal LAD Drug-Eluting Stent Revascularization", "clinical-medical", "terracotta", "lab_graphite", {"occlusion": "none", "stent_pt": (74, 48), "dominance": "right"}, ["lad_stent", "pci"], ["MONDO:0005010"]),
        ("cor_rca_stented_mid", "Mid-RCA Stent Restoring Inferior Myocardial Flow", "clinical-medical", "terracotta", "lab_graphite", {"occlusion": "none", "stent_pt": (34, 62), "dominance": "right"}, ["rca_stent", "pci"], ["MONDO:0005010"]),
        ("cor_lcx_stented_om", "LCx Proximal Stent Preserving Lateral Wall Perfusion", "clinical-medical", "terracotta", "lab_graphite", {"occlusion": "none", "stent_pt": (88, 49), "dominance": "left"}, ["lcx_stent", "pci"], ["MONDO:0005010"]),
        ("cor_lmca_stented_ostial", "Unprotected Left Main Coronary Ostial Stent", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "none", "stent_pt": (74, 36), "dominance": "right"}, ["lmca_stent", "complex_pci"], ["MONDO:0005010"]),
        ("cor_mid_lad_collateral_cto", "Mid-LAD CTO Supported by Apical Collateral Bridges", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "mid_lad", "collateral": True, "dominance": "codominant"}, ["mid_lad_cto", "collaterals"], ["MONDO:0005010"]),
        ("cor_lcx_collateral_left_dom", "LCx Occlusion with Compensatory Septal Collaterals", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "lcx", "collateral": True, "dominance": "left"}, ["lcx_cto", "collaterals"], ["MONDO:0005010"]),
        ("cor_hybrid_lima_rca_stent", "Hybrid Revascularization LIMA-LAD Graft and RCA Stent", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "prox_lad", "graft": "lima_lad", "stent_pt": (34, 60)}, ["hybrid_revasc", "lima_lad"], ["MONDO:0005010"]),
        ("cor_svg_rca_plus_lad_stent", "SVG-RCA Bypass with Concomitant Mid-LAD Stent", "clinical-medical", "terracotta", "slate_blue", {"occlusion": "rca", "graft": "svg_rca", "stent_pt": (70, 68)}, ["cabg_pci", "coronary_tree"], ["MONDO:0005010"]),
        ("cor_pda_collateral_rescue", "PDA Occlusion Rescued by Distal Wrap-Around LAD Collaterals", "clinical-medical", "terracotta", "sage_teal", {"occlusion": "pda", "collateral": True, "dominance": "right"}, ["wrap_around_lad", "collaterals"], ["MONDO:0005010"]),
        ("cor_dual_cabg_patent_tree", "Patent Dual-Graft Coronary Tree Without Active Ischemia", "clinical-medical", "sage_teal", "terracotta", {"occlusion": "none", "graft": "dual", "dominance": "right"}, ["patent_cabg", "graft_patency"], ["MONDO:0005010"]),
    ]),

    ("heart_valve_enface", "En-Face Heart Valve Leaflet Geometry & Prostheses", [
        ("valve_aortic_tri_closed", "Normal Tricuspid Aortic Valve Coapted Diastolic Closure", "animals-anatomy", "terracotta", "slate_blue", {"vtype": "tricuspid_aortic", "open_r": 0.0, "rot_deg": 0.0}, ["aortic_valve", "tricuspid_cusps"], ["UBERON:0002137"]),
        ("valve_aortic_tri_open", "Normal Tricuspid Aortic Valve Wide Triangular Systolic Opening", "animals-anatomy", "terracotta", "sage_teal", {"vtype": "tricuspid_aortic", "open_r": 17.0, "rot_deg": 0.0}, ["aortic_valve", "systolic_orifice"], ["UBERON:0002137"]),
        ("valve_aortic_calcific_mod", "Moderate Calcific Aortic Stenosis Restricted Orifice", "clinical-medical", "terracotta", "muted_ochre", {"vtype": "tricuspid_aortic", "open_r": 9.0, "calc_n": 6, "rot_deg": 10.0}, ["aortic_stenosis", "calcification"], ["MONDO:0004969"]),
        ("valve_aortic_calcific_severe", "Severe Calcific Aortic Stenosis Pinpoint Triangular Orifice", "clinical-medical", "terracotta", "lab_graphite", {"vtype": "tricuspid_aortic", "open_r": 4.2, "calc_n": 9, "rot_deg": 20.0}, ["severe_as", "pinpoint_orifice"], ["MONDO:0004969"]),
        ("valve_aortic_regurg_gap", "Aortic Regurgitation Central Non-Coaptation Triangle", "clinical-medical", "terracotta", "dusty_plum", {"vtype": "tricuspid_aortic", "open_r": 7.5, "calc_n": 0, "rot_deg": 30.0}, ["aortic_regurgitation", "malcoaptation"], ["MONDO:0004968"]),
        ("valve_bicuspid_aortic_open", "Congenital Bicuspid Aortic Valve Sievers Type 1 Raphe", "clinical-medical", "terracotta", "dusty_plum", {"vtype": "bicuspid_aortic", "open_r": 12.0}, ["bicuspid_aortic", "bav", "raphe"], ["MONDO:0018151"]),
        ("valve_bicuspid_calcific_as", "Calcific Stenotic Bicuspid Aortic Valve Slit Orifice", "clinical-medical", "terracotta", "muted_ochre", {"vtype": "bicuspid_aortic", "open_r": 4.5, "calc_n": 7}, ["bicuspid_as", "calcification"], ["MONDO:0018151"]),
        ("valve_bicuspid_closed", "Bicuspid Aortic Valve Diastolic Asymmetric Coaptation", "clinical-medical", "slate_blue", "terracotta", {"vtype": "bicuspid_aortic", "open_r": 2.0, "calc_n": 2}, ["bicuspid_aortic", "diastole"], ["MONDO:0018151"]),
        ("valve_quadricuspid_aortic", "Congenital Quadricuspid Aortic Valve Four-Cusp Variant", "clinical-medical", "dusty_plum", "terracotta", {"vtype": "quadricuspid", "open_r": 6.0, "rot_deg": 0.0}, ["quadricuspid_valve", "congenital"], ["UBERON:0002137"]),
        ("valve_quadricuspid_closed", "Quadricuspid Aortic Valve X-Shaped Diastolic Closure", "clinical-medical", "slate_blue", "dusty_plum", {"vtype": "quadricuspid", "open_r": 0.0, "rot_deg": 22.0}, ["quadricuspid_valve", "aortic_regurg"], ["UBERON:0002137"]),
        ("valve_mitral_enface_open", "Normal Mitral Valve En-Face Diastolic Orifice", "animals-anatomy", "terracotta", "slate_blue", {"vtype": "mitral_normal", "open_r": 16.0}, ["mitral_valve", "diastolic_orifice"], ["UBERON:0002135"]),
        ("valve_mitral_enface_closed", "Normal Mitral Valve Coapted Smiling Closure Line", "animals-anatomy", "terracotta", "sage_teal", {"vtype": "mitral_normal", "open_r": 4.5}, ["mitral_valve", "coaptation"], ["UBERON:0002135"]),
        ("valve_mitral_mac_calcified", "Mitral Annular Calcification Circumferential Nodules", "clinical-medical", "terracotta", "lab_graphite", {"vtype": "mitral_normal", "open_r": 11.0, "calc_n": 8}, ["mac", "mitral_calcification"], ["MONDO:0004992"]),
        ("valve_mitral_rheumatic_fishmouth", "Rheumatic Mitral Stenosis Fish-Mouth Commissural Fusion", "clinical-medical", "dusty_plum", "terracotta", {"vtype": "mitral_stenosis", "open_r": 6.5, "calc_n": 4}, ["mitral_stenosis", "rheumatic_valve"], ["MONDO:0004992"]),
        ("valve_mitral_severe_ms", "Critical Rheumatic Mitral Stenosis Sub-1cm2 Orifice", "clinical-medical", "terracotta", "muted_ochre", {"vtype": "mitral_stenosis", "open_r": 4.5, "calc_n": 7}, ["critical_ms", "commissural_fusion"], ["MONDO:0004992"]),
        ("valve_mechanical_bileaflet_open", "Bileaflet Pyrolytic Carbon Mechanical Valve Open", "clinical-medical", "lab_graphite", "sage_teal", {"vtype": "mechanical_bileaflet", "open_r": 10.5}, ["mechanical_valve", "bileaflet"], ["MONDO:0004969"]),
        ("valve_mechanical_bileaflet_closed", "Bileaflet Mechanical Prosthetic Valve Closed Position", "clinical-medical", "lab_graphite", "slate_blue", {"vtype": "mechanical_bileaflet", "open_r": 2.5}, ["mechanical_valve", "anticoagulation"], ["MONDO:0004969"]),
        ("valve_mechanical_pannus", "Mechanical Valve Prosthetic Obstruction with Pannus", "clinical-medical", "lab_graphite", "terracotta", {"vtype": "mechanical_bileaflet", "open_r": 5.5, "calc_n": 4}, ["prosthetic_thrombosis", "pannus"], ["MONDO:0004969"]),
        ("valve_bioprosthetic_open", "Stented Trileaflet Surgical Bioprosthetic Valve Open", "clinical-medical", "sage_teal", "lab_graphite", {"vtype": "bioprosthetic", "open_r": 14.5, "rot_deg": 0.0}, ["bioprosthesis", "pericardial_valve"], ["MONDO:0004969"]),
        ("valve_bioprosthetic_closed", "Stented Trileaflet Bioprosthetic Valve Diastolic Closure", "clinical-medical", "sage_teal", "slate_blue", {"vtype": "bioprosthetic", "open_r": 0.0, "rot_deg": 15.0}, ["bioprosthesis", "surgical_avr"], ["MONDO:0004969"]),
        ("valve_bioprosthetic_svd", "Structural Valve Deterioration Calcified Bioprosthesis", "clinical-medical", "muted_ochre", "lab_graphite", {"vtype": "bioprosthetic", "open_r": 6.0, "calc_n": 6, "rot_deg": 5.0}, ["svd", "bioprosthetic_degeneration"], ["MONDO:0004969"]),
        ("valve_endocarditis_vegetation", "Infective Endocarditis Friable Cusp Vegetation", "clinical-medical", "terracotta", "dusty_plum", {"vtype": "vegetation", "open_r": 5.0, "rot_deg": 0.0}, ["endocarditis", "vegetation"], ["MONDO:0005166"]),
        ("valve_endocarditis_perforated", "Destructive Endocarditis Valve Leaflet Malcoaptation", "clinical-medical", "terracotta", "muted_ochre", {"vtype": "vegetation", "open_r": 11.5, "calc_n": 3, "rot_deg": 25.0}, ["leaflet_perforation", "endocarditis"], ["MONDO:0005166"]),
        ("valve_pulmonic_tri_open", "Normal Pulmonic Semilunar Valve En-Face Systole", "animals-anatomy", "slate_blue", "sage_teal", {"vtype": "tricuspid_aortic", "open_r": 14.0, "rot_deg": 60.0}, ["pulmonic_valve", "semilunar"], ["UBERON:0002146"]),
        ("valve_pulmonic_stenosis_dome", "Congenital Pulmonic Valve Stenosis Restricted Orifice", "clinical-medical", "slate_blue", "muted_ochre", {"vtype": "tricuspid_aortic", "open_r": 5.0, "calc_n": 3, "rot_deg": 45.0}, ["pulmonic_stenosis", "chd"], ["HP:0001642"]),
    ]),

    ("microvascular_starling", "Microvascular Capillary Exchange, Glycocalyx & Venous Valves", [
        ("micro_starling_normal", "Normal Capillary Bed Starling Filtration-Reabsorption Balance", "signaling-arrows", "terracotta", "slate_blue", {"mode": "starling_bed", "n_caps": 3, "sphincter": 0.0, "edema_level": 0.0}, ["starling_forces", "capillary_exchange"], ["GO:0003018"]),
        ("micro_starling_dense_plexus", "High-Density Skeletal Muscle Capillary Exchange Plexus", "animals-anatomy", "terracotta", "slate_blue", {"mode": "starling_bed", "n_caps": 4, "sphincter": 0.0, "edema_level": 0.0}, ["capillary_recruitment", "microcirculation"], ["UBERON:0001982"]),
        ("micro_precapillary_constriction", "Precapillary Sphincter Autoregulatory Vasoconstriction", "signaling-arrows", "terracotta", "slate_blue", {"mode": "starling_bed", "n_caps": 3, "sphincter": 0.85, "edema_level": 0.0}, ["precapillary_sphincter", "myogenic_tone"], ["GO:0003018"]),
        ("micro_precapillary_mod_tone", "Moderate Arteriolar Vasomotor Tone Capillary Bed", "signaling-arrows", "terracotta", "sage_teal", {"mode": "starling_bed", "n_caps": 4, "sphincter": 0.45, "edema_level": 0.0}, ["arteriolar_resistance", "perfusion"], ["GO:0003018"]),
        ("micro_hydrostatic_edema", "Elevated Hydrostatic Pressure Interstitial Edema Filtration", "clinical-medical", "terracotta", "slate_blue", {"mode": "starling_bed", "n_caps": 3, "sphincter": 0.0, "edema_level": 0.75}, ["interstitial_edema", "starling_imbalance"], ["HP:0000969"]),
        ("micro_oncotic_hypoalbumin_edema", "Hypoalbuminemic Low Oncotic Pressure Capillary Leak", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "starling_bed", "n_caps": 4, "sphincter": 0.1, "edema_level": 0.90}, ["hypoalbuminemia", "oncotic_pressure"], ["HP:0000969"]),
        ("micro_lymphatic_drainage", "Capillary Interstitial Drainage via Blind-Ended Lymphatic", "animals-anatomy", "terracotta", "slate_blue", {"mode": "lymphatic", "n_caps": 3, "sphincter": 0.0, "edema_level": 0.35}, ["lymphatic_drainage", "interstitium"], ["UBERON:0001473"]),
        ("micro_lymphatic_overload", "High-Output Edema Overwhelming Interstitial Lymphatic", "clinical-medical", "terracotta", "dusty_plum", {"mode": "lymphatic", "n_caps": 4, "sphincter": 0.25, "edema_level": 0.85}, ["lymphedema", "fluid_overload"], ["HP:0001004"]),
        ("micro_glycocalyx_intact", "Intact Endothelial Heparan-Sulfate Glycocalyx Barrier", "cells-immune", "terracotta", "sage_teal", {"mode": "glycocalyx", "edema_level": 0.0}, ["glycocalyx", "endothelium", "permeability"], ["CL:0000115"]),
        ("micro_glycocalyx_sepsis_shed", "Sepsis-Induced Endothelial Glycocalyx Shedding and Leak", "clinical-medical", "terracotta", "muted_ochre", {"mode": "glycocalyx", "edema_level": 0.88}, ["glycocalyx_shedding", "sepsis", "capillary_leak"], ["CL:0000115"]),
        ("micro_glycocalyx_partial_thin", "Hyperglycemia-Thinned Microvascular Endothelial Glycocalyx", "clinical-medical", "muted_ochre", "sage_teal", {"mode": "glycocalyx", "edema_level": 0.45}, ["diabetic_microangiopathy", "glycocalyx"], ["CL:0000115"]),
        ("micro_glycocalyx_shear_thick", "Laminar Shear-Stress Enriched Endothelial Glycocalyx", "cells-immune", "slate_blue", "sage_teal", {"mode": "glycocalyx", "edema_level": -0.1}, ["shear_stress", "enos", "glycocalyx"], ["CL:0000115"]),
        ("micro_venous_valve_open", "Competent Deep Venous Valve Open Calf-Muscle Pump", "animals-anatomy", "terracotta", "slate_blue", {"mode": "venous_valve", "valve_open": 0.90}, ["venous_valve", "muscle_pump", "venous_return"], ["UBERON:0001638"]),
        ("micro_venous_valve_closed", "Competent Venous Valve Closed Preventing Gravity Reflux", "animals-anatomy", "terracotta", "slate_blue", {"mode": "venous_valve", "valve_open": 0.05}, ["venous_valve", "orthostasis"], ["UBERON:0001638"]),
        ("micro_venous_insufficiency", "Incompetent Varicose Venous Valve Retrograde Reflux", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "venous_valve", "valve_open": 0.30}, ["venous_insufficiency", "varicose_vein"], ["MONDO:0004648"]),
        ("micro_venous_partial_open", "Low-Flow Venous Valve Mid-Opening Transition", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "venous_valve", "valve_open": 0.55}, ["venous_hemodynamics", "valve"], ["UBERON:0001638"]),
        ("micro_septic_vasodilation_leak", "Inflammatory Histamine Capillary Permeability Leak", "clinical-medical", "terracotta", "dusty_plum", {"mode": "starling_bed", "n_caps": 3, "sphincter": 0.0, "edema_level": 0.50}, ["vascular_permeability", "inflammation"], ["GO:0003018"]),
        ("micro_shock_vasoconstriction", "Hemorrhagic Shock Intense Precapillary Sphincter Autotransfusion", "clinical-medical", "slate_blue", "terracotta", {"mode": "starling_bed", "n_caps": 3, "sphincter": 1.0, "edema_level": 0.0}, ["autotransfusion", "hemorrhagic_shock"], ["HP:0011106"]),
        ("micro_exercise_hyperemia", "Active Metabolic Hyperemia Fully Dilated Capillary Network", "signaling-arrows", "terracotta", "sage_teal", {"mode": "starling_bed", "n_caps": 4, "sphincter": 0.0, "edema_level": 0.15}, ["functional_hyperemia", "adenosine"], ["GO:0003018"]),
        ("micro_lymphatic_vasoconstrict", "Vasoconstricted Bed with Active Lymphatic Clearance", "signaling-arrows", "terracotta", "slate_blue", {"mode": "lymphatic", "n_caps": 3, "sphincter": 0.65, "edema_level": 0.20}, ["microcirculation", "lymphatics"], ["UBERON:0001473"]),
        ("micro_glycocalyx_ischemia_reperf", "Ischemia-Reperfusion Damaged Endothelial Glycocalyx", "clinical-medical", "dusty_plum", "terracotta", {"mode": "glycocalyx", "edema_level": 0.68}, ["ischemia_reperfusion", "glycocalyx"], ["CL:0000115"]),
        ("micro_venous_valve_dvt_stasis", "Venous Valve Pocket Stasis Virchow Triad Thrombosis Site", "clinical-medical", "terracotta", "dusty_plum", {"mode": "venous_valve", "valve_open": 0.18}, ["dvt", "venous_stasis", "virchow_triad"], ["MONDO:0005096"]),
        ("micro_starling_mild_sphincter", "Basal Resting Microvascular Tone Capillary Bed", "animals-anatomy", "terracotta", "slate_blue", {"mode": "starling_bed", "n_caps": 3, "sphincter": 0.25, "edema_level": 0.0}, ["basal_tone", "capillary"], ["UBERON:0001982"]),
        ("micro_starling_4cap_sphincter", "Four-Channel Arteriolar-Restricted Microvascular Bed", "animals-anatomy", "terracotta", "muted_ochre", {"mode": "starling_bed", "n_caps": 4, "sphincter": 0.78, "edema_level": 0.0}, ["microvascular_resistance", "capillary"], ["UBERON:0001982"]),
        ("micro_lymphatic_dense_clear", "High-Density Capillary Bed with Lymphatic Return", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "lymphatic", "n_caps": 4, "sphincter": 0.0, "edema_level": 0.0}, ["lymphatic_return", "tissue_homeostasis"], ["UBERON:0001473"]),
    ]),
]


CATALOG_PULMONOLOGY: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], List[str], List[str]]]]] = [
    ("bronchial_tree", "Tracheobronchial Tree & Airway Pathology", [
        ("bronch_normal_tree", "Normal Tracheobronchial Dichotomous Conducting Tree", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "normal", "lumen_w": 9.0, "spread": 1.0, "n_rings": 5, "show_lungs": True}, ["bronchial_tree", "trachea", "carina"], ["UBERON:0002185"]),
        ("bronch_isolated_airways", "Isolated Conducting Airways Without Parenchymal Outline", "animals-anatomy", "sage_teal", "terracotta", {"mode": "normal", "lumen_w": 9.5, "spread": 1.05, "n_rings": 6, "show_lungs": False}, ["conducting_airways", "bronchi"], ["UBERON:0002185"]),
        ("bronch_pediatric_narrow", "Pediatric Narrow-Caliber Tracheobronchial Tree", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "normal", "lumen_w": 6.5, "spread": 0.85, "n_rings": 5, "show_lungs": True}, ["pediatric_airway", "bronchi"], ["UBERON:0002185"]),
        ("bronch_deep_inspiration_dilated", "Deep Inspiratory Bronchodilated Conducting Tree", "animals-anatomy", "sage_teal", "muted_ochre", {"mode": "normal", "lumen_w": 11.5, "spread": 1.12, "n_rings": 5, "show_lungs": True}, ["bronchodilation", "inspiration"], ["UBERON:0002185"]),
        ("bronch_asthma_bronchospasm", "Acute Asthma Smooth-Muscle Bronchoconstriction", "clinical-medical", "sage_teal", "terracotta", {"mode": "constrict", "lumen_w": 7.0, "spread": 0.92, "n_rings": 5, "show_lungs": True}, ["asthma", "bronchoconstriction"], ["MONDO:0004979"]),
        ("bronch_severe_status_asthma", "Status Asthmaticus Severe Airway Narrowing", "clinical-medical", "terracotta", "dusty_plum", {"mode": "constrict", "lumen_w": 6.0, "spread": 0.82, "n_rings": 6, "show_lungs": True}, ["status_asthmaticus", "bronchospasm"], ["MONDO:0004979"]),
        ("bronch_exercise_bronchospasm", "Exercise-Induced Bronchoconstriction Conducting Airways", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "constrict", "lumen_w": 7.8, "spread": 0.98, "n_rings": 4, "show_lungs": False}, ["eib", "bronchoconstriction"], ["MONDO:0004979"]),
        ("bronch_mucus_plug_copd", "Chronic Bronchitis Airway Mucus Plugging Obstruction", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "mucus_plug", "lumen_w": 8.5, "spread": 1.0, "n_rings": 5, "show_lungs": True}, ["mucus_plug", "chronic_bronchitis"], ["MONDO:0005002"]),
        ("bronch_mucus_plug_cf", "Cystic Fibrosis Tenacious Segmental Mucus Impaction", "clinical-medical", "muted_ochre", "terracotta", {"mode": "mucus_plug", "lumen_w": 8.0, "spread": 0.92, "n_rings": 6, "show_lungs": False}, ["cystic_fibrosis", "mucus_impaction"], ["MONDO:0009061"]),
        ("bronch_abpa_central_plug", "Allergic Bronchopulmonary Aspergillosis Central Mucus Plug", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "mucus_plug", "lumen_w": 10.0, "spread": 1.06, "n_rings": 5, "show_lungs": True}, ["abpa", "mucoid_impaction"], ["MONDO:0018150"]),
        ("bronch_saccular_bronchiectasis", "Saccular Cystic Bronchiectasis Irreversible Airway Dilation", "clinical-medical", "sage_teal", "terracotta", {"mode": "bronchiectasis", "lumen_w": 10.5, "spread": 1.04, "n_rings": 5, "show_lungs": True}, ["bronchiectasis", "airway_dilation"], ["MONDO:0004822"]),
        ("bronch_cylindrical_ectasis", "Cylindrical Varicose Bronchiectasis Conducting Tree", "clinical-medical", "slate_blue", "terracotta", {"mode": "bronchiectasis", "lumen_w": 11.2, "spread": 0.96, "n_rings": 4, "show_lungs": False}, ["cylindrical_bronchiectasis", "cf"], ["MONDO:0004822"]),
        ("bronch_kartagener_ectasis", "Primary Ciliary Dyskinesia Lower-Lobe Bronchiectasis", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "bronchiectasis", "lumen_w": 9.8, "spread": 0.88, "n_rings": 5, "show_lungs": True}, ["pcd", "bronchiectasis"], ["MONDO:0016575"]),
        ("bronch_tracheal_stent", "Tracheal Silicone-Metal Airway Stent for Tracheomalacia", "clinical-medical", "sage_teal", "lab_graphite", {"mode": "stent", "lumen_w": 9.5, "spread": 1.0, "n_rings": 5, "show_lungs": True}, ["airway_stent", "tracheomalacia"], ["UBERON:0003126"]),
        ("bronch_subglottic_stent", "Post-Intubation Tracheal Stenosis Stented Lumen", "clinical-medical", "slate_blue", "lab_graphite", {"mode": "stent", "lumen_w": 7.5, "spread": 0.94, "n_rings": 4, "show_lungs": False}, ["tracheal_stenosis", "stent"], ["HP:0002777"]),
        ("bronch_endobronchial_tumor", "Central Endobronchial Lung Carcinoma Main-Stem Obstruction", "clinical-medical", "sage_teal", "terracotta", {"mode": "tumor", "lumen_w": 9.0, "spread": 1.0, "n_rings": 5, "show_lungs": True}, ["lung_cancer", "endobronchial_mass"], ["MONDO:0008903"]),
        ("bronch_carcinoid_obstruct", "Endobronchial Typical Carcinoid Smooth Mainstem Tumor", "clinical-medical", "sage_teal", "dusty_plum", {"mode": "tumor", "lumen_w": 8.5, "spread": 0.92, "n_rings": 4, "show_lungs": False}, ["carcinoid", "airway_obstruction"], ["MONDO:0005369"]),
        ("bronch_foreign_body_rmb", "Aspirated Foreign Body Lodged in Right Main Bronchus", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "foreign_body", "lumen_w": 9.2, "spread": 1.0, "n_rings": 5, "show_lungs": True}, ["aspiration", "foreign_body"], ["UBERON:0002177"]),
        ("bronch_pediatric_aspiration", "Pediatric Mainstem Foreign Body Aspiration Obstruction", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "foreign_body", "lumen_w": 6.8, "spread": 0.88, "n_rings": 4, "show_lungs": True}, ["pediatric_aspiration", "bronchoscopy"], ["UBERON:0002177"]),
        ("bronch_wide_carina_splay", "Splayed Subcarinal Angle from Left Atrial Enlargement", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal", "lumen_w": 9.0, "spread": 1.18, "n_rings": 5, "show_lungs": True}, ["splayed_carina", "la_enlargement"], ["UBERON:0002185"]),
        ("bronch_narrow_tracheomalacia", "Expiratory Dynamic Tracheobronchomalacia Narrowing", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "constrict", "lumen_w": 6.2, "spread": 1.04, "n_rings": 3, "show_lungs": True}, ["tracheomalacia", "edac"], ["HP:0002779"]),
        ("bronch_bronchodilator_beta2", "Beta-2 Agonist Relaxed Conducting Airway Tree", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal", "lumen_w": 11.8, "spread": 1.08, "n_rings": 6, "show_lungs": False}, ["beta2_agonist", "bronchodilation"], ["UBERON:0002185"]),
        ("bronch_cholinergic_tone", "Parasympathetic M3 Vagal Bronchomotor Tone", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "constrict", "lumen_w": 8.2, "spread": 0.90, "n_rings": 5, "show_lungs": True}, ["muscarinic_m3", "airway_tone"], ["UBERON:0002185"]),
        ("bronch_post_lobectomy_shift", "Asymmetric Conducting Tree Segmental Architecture", "animals-anatomy", "sage_teal", "lab_graphite", {"mode": "normal", "lumen_w": 8.4, "spread": 0.78, "n_rings": 4, "show_lungs": True}, ["bronchial_segments", "thoracic_anatomy"], ["UBERON:0002185"]),
        ("bronch_inhalation_aerosol", "Inhaled Aerosol Deposition Along Conducting Bifurcations", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "stent", "lumen_w": 10.6, "spread": 1.06, "n_rings": 6, "show_lungs": True}, ["aerosol_deposition", "inhaler"], ["UBERON:0002185"]),
    ]),

    ("mucociliary_escalator", "Mucociliary Escalator & Airway Epithelium", [
        ("muco_healthy_escalator", "Healthy Pseudostratified Ciliated Mucociliary Escalator", "cells-immune", "sage_teal", "muted_ochre", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 3.5, "cilia_len": 11.0, "mucus_thick": 8.5, "pathogens": 3}, ["mucociliary_escalator", "ciliated_cell", "goblet_cell"], ["CL:0002145"]),
        ("muco_effective_stroke", "Ciliary Metachronal Forward Power-Stroke Clearance", "cells-immune", "sage_teal", "slate_blue", {"n_cells": 5, "goblet_idxs": [1], "cilia_tilt": 5.5, "cilia_len": 11.5, "mucus_thick": 7.5, "pathogens": 2}, ["cilia_beat", "metachronal_wave"], ["CL:0002145"]),
        ("muco_recovery_stroke", "Ciliary Backward Recovery Stroke Inside Sol Layer", "cells-immune", "sage_teal", "slate_blue", {"n_cells": 5, "goblet_idxs": [3], "cilia_tilt": -4.0, "cilia_len": 9.5, "mucus_thick": 8.0, "pathogens": 2}, ["cilia_recovery", "periciliary_sol"], ["CL:0002145"]),
        ("muco_goblet_hyperplasia_copd", "COPD Chronic Bronchitis Goblet Cell Hyperplasia", "clinical-medical", "sage_teal", "muted_ochre", {"n_cells": 5, "goblet_idxs": [1, 3], "cilia_tilt": 2.0, "cilia_len": 8.0, "mucus_thick": 14.5, "pathogens": 4}, ["goblet_hyperplasia", "muc5ac", "copd"], ["MONDO:0005002"]),
        ("muco_asthma_il13_metaplasia", "IL-13 Driven Allergic Asthma Mucus Hypersecretion", "clinical-medical", "dusty_plum", "muted_ochre", {"n_cells": 6, "goblet_idxs": [1, 3, 4], "cilia_tilt": 2.5, "cilia_len": 8.5, "mucus_thick": 15.0, "pathogens": 3}, ["il13", "goblet_metaplasia", "asthma"], ["MONDO:0004979"]),
        ("muco_cf_dehydrated_asl", "Cystic Fibrosis CFTR-Deficient Collapsed Airway Surface Liquid", "clinical-medical", "muted_ochre", "terracotta", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 6.5, "cilia_len": 5.0, "mucus_thick": 18.0, "pathogens": 4}, ["cystic_fibrosis", "cftr", "dehydrated_mucus"], ["MONDO:0009061"]),
        ("muco_pcd_immotile_cilia", "Primary Ciliary Dyskinesia Dynein-Deficient Immotile Cilia", "clinical-medical", "slate_blue", "terracotta", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 0.0, "cilia_len": 11.0, "mucus_thick": 13.0, "pathogens": 4}, ["pcd", "dynein_arm", "kartagener"], ["MONDO:0016575"]),
        ("muco_smoker_cilia_loss", "Tobacco Smoke-Induced Ciliary Denudation and Stasis", "clinical-medical", "lab_graphite", "muted_ochre", {"n_cells": 5, "goblet_idxs": [1, 3], "cilia_tilt": 0.5, "cilia_len": 1.2, "mucus_thick": 14.0, "pathogens": 4}, ["smoking_injury", "cilia_loss"], ["MONDO:0005002"]),
        ("muco_bronchiolar_club_cells", "Small-Airway Bronchiolar Club Cells with CC16 Secretion", "cells-immune", "sage_teal", "slate_blue", {"n_cells": 5, "goblet_idxs": [], "club_idxs": [1, 3], "cilia_tilt": 3.0, "cilia_len": 9.5, "mucus_thick": 6.0, "pathogens": 1}, ["club_cell", "scgb1a1", "bronchiole"], ["CL:0000158"]),
        ("muco_terminal_bronchiole_club", "Terminal Bronchiole Predominant Club Cell Epithelium", "cells-immune", "sage_teal", "muted_ochre", {"n_cells": 4, "goblet_idxs": [], "club_idxs": [0, 2, 3], "cilia_tilt": 2.5, "cilia_len": 8.0, "mucus_thick": 5.0, "pathogens": 0}, ["terminal_bronchiole", "club_cell"], ["CL:0000158"]),
        ("muco_mixed_ciliated_club_goblet", "Transitional Conducting Airway Ciliated-Club-Goblet Mosaic", "cells-immune", "sage_teal", "dusty_plum", {"n_cells": 6, "goblet_idxs": [2], "club_idxs": [4], "cilia_tilt": 3.2, "cilia_len": 10.0, "mucus_thick": 8.0, "pathogens": 2}, ["airway_epithelium", "cellular_mosaic"], ["UBERON:0002031"]),
        ("muco_basal_stem_repair", "Basal Stem Cell Regeneration Post-Epithelial Injury", "cells-immune", "slate_blue", "sage_teal", {"n_cells": 4, "goblet_idxs": [], "club_idxs": [1], "cilia_tilt": 2.0, "cilia_len": 6.5, "mucus_thick": 5.5, "pathogens": 1}, ["basal_stem_cell", "tp63", "repair"], ["CL:0002633"]),
        ("muco_viral_influenza_shedding", "Respiratory Viral Infection Epithelial Ciliary Shedding", "clinical-medical", "terracotta", "dusty_plum", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": -1.5, "cilia_len": 3.8, "mucus_thick": 10.5, "pathogens": 4}, ["viral_bronchitis", "cilia_damage"], ["CL:0002145"]),
        ("muco_mucolytic_hydration", "Hypertonic Saline Hydrated Periciliary Sol Layer", "clinical-medical", "slate_blue", "sage_teal", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 4.2, "cilia_len": 12.5, "mucus_thick": 6.0, "pathogens": 1}, ["mucolytic", "asl_hydration"], ["CL:0002145"]),
        ("muco_cftr_modulator_restored", "CFTR Modulator Restored Ciliary Beat and Mucus Transport", "clinical-medical", "sage_teal", "slate_blue", {"n_cells": 5, "goblet_idxs": [1], "cilia_tilt": 4.8, "cilia_len": 12.0, "mucus_thick": 7.0, "pathogens": 1}, ["cftr_modulator", "mucociliary_clearance"], ["MONDO:0009061"]),
        ("muco_dense_tracheal_epithelium", "High-Density Proximal Tracheal Ciliated Epithelium", "cells-immune", "sage_teal", "muted_ochre", {"n_cells": 6, "goblet_idxs": [2, 5], "cilia_tilt": 3.8, "cilia_len": 11.5, "mucus_thick": 9.5, "pathogens": 3}, ["tracheal_epithelium", "muc5b"], ["UBERON:0001901"]),
        ("muco_nasal_turbinate_cilia", "Nasal Respiratory Epithelium Particulate Filtration", "cells-immune", "slate_blue", "muted_ochre", {"n_cells": 5, "goblet_idxs": [0, 3], "cilia_tilt": 3.0, "cilia_len": 11.0, "mucus_thick": 9.0, "pathogens": 4}, ["nasal_epithelium", "innate_defense"], ["UBERON:0001993"]),
        ("muco_pm25_particulate_trap", "Fine Particulate PM2.5 Entrapment in Mucus Blanket", "cells-immune", "lab_graphite", "terracotta", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 2.8, "cilia_len": 10.0, "mucus_thick": 11.5, "pathogens": 4}, ["pm25", "air_pollution", "mucus"], ["CL:0002145"]),
        ("muco_sterile_clean_airway", "Clean Pathogen-Free Resting Bronchial Epithelium", "cells-immune", "sage_teal", "slate_blue", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 2.2, "cilia_len": 11.0, "mucus_thick": 7.0, "pathogens": 0}, ["healthy_airway", "homeostasis"], ["CL:0002145"]),
        ("muco_club_detox_p450", "Club Cell Xenobiotic Detoxification and Secretoglobin", "cells-immune", "sage_teal", "dusty_plum", {"n_cells": 5, "goblet_idxs": [], "club_idxs": [0, 2, 4], "cilia_tilt": 3.4, "cilia_len": 9.0, "mucus_thick": 6.5, "pathogens": 2}, ["club_cell", "cyp2f2", "detoxification"], ["CL:0000158"]),
        ("muco_eosinophilic_mucus_plug", "Type-2 Eosinophilic Thickened Airway Mucus Gel", "clinical-medical", "dusty_plum", "terracotta", {"n_cells": 4, "goblet_idxs": [1, 2], "cilia_tilt": 1.8, "cilia_len": 7.5, "mucus_thick": 16.5, "pathogens": 3}, ["type2_asthma", "mucus_plug"], ["MONDO:0004979"]),
        ("muco_ionocyte_cftr_rich", "Pulmonary Ionocyte CFTR-Rich Airway Fluid Regulation", "cells-immune", "slate_blue", "sage_teal", {"n_cells": 6, "goblet_idxs": [3], "club_idxs": [1], "cilia_tilt": 4.0, "cilia_len": 10.5, "mucus_thick": 6.5, "pathogens": 1}, ["ionocyte", "foxi1", "cftr"], ["CL:0002145"]),
        ("muco_goblet_degranulation", "Acute Exocytotic Goblet Cell Mucin Degranulation", "cells-immune", "sage_teal", "muted_ochre", {"n_cells": 4, "goblet_idxs": [1, 3], "cilia_tilt": 3.6, "cilia_len": 10.0, "mucus_thick": 12.0, "pathogens": 2}, ["mucin_exocytosis", "goblet_cell"], ["CL:0000160"]),
        ("muco_cold_air_slowed_cilia", "Cold Dry Air Reduced Ciliary Beat Frequency", "cells-immune", "slate_blue", "lab_graphite", {"n_cells": 5, "goblet_idxs": [2], "cilia_tilt": 1.2, "cilia_len": 9.0, "mucus_thick": 10.0, "pathogens": 2}, ["ciliary_beat", "cold_air"], ["CL:0002145"]),
        ("muco_beta2_ciliostimulation", "Beta-Adrenergic cAMP Accelerated Ciliary Escalator", "cells-immune", "sage_teal", "terracotta", {"n_cells": 6, "goblet_idxs": [2], "cilia_tilt": 6.0, "cilia_len": 12.0, "mucus_thick": 7.5, "pathogens": 2}, ["ciliostimulation", "camp"], ["CL:0002145"]),
    ]),

    ("alveolar_sac_capillary", "Alveolar Acinus & Pulmonary Capillary Gas Exchange", [
        ("alv_healthy_acinus_6lobe", "Healthy Alveolar Sac Cluster with Capillary Plexus", "animals-anatomy", "sage_teal", "slate_blue", {"n_lobes": 6, "fluid_fill": 0.0, "cap_width": 1.5, "show_pores": True}, ["alveolar_sac", "gas_exchange", "capillary"], ["UBERON:0002299"]),
        ("alv_healthy_acinus_4lobe", "Compact Four-Alveoli Pulmonary Acinus Unit", "animals-anatomy", "sage_teal", "slate_blue", {"n_lobes": 4, "fluid_fill": 0.0, "cap_width": 1.45, "show_pores": True}, ["alveoli", "acinus"], ["UBERON:0002299"]),
        ("alv_healthy_acinus_5lobe", "Five-Alveoli Respiratory Duct Gas-Exchange Cluster", "animals-anatomy", "sage_teal", "terracotta", {"n_lobes": 5, "fluid_fill": 0.0, "cap_width": 1.55, "show_pores": False}, ["alveolar_duct", "o2_co2"], ["UBERON:0002299"]),
        ("alv_cardiogenic_edema_mild", "Early Hydrostatic Pulmonary Edema Dependent Alveolar Fluid", "clinical-medical", "sage_teal", "slate_blue", {"n_lobes": 6, "fluid_fill": 0.35, "cap_width": 1.65, "show_pores": True}, ["pulmonary_edema", "heart_failure"], ["HP:0100598"]),
        ("alv_cardiogenic_edema_severe", "Severe Cardiogenic Pulmonary Edema Alveolar Flooding", "clinical-medical", "slate_blue", "terracotta", {"n_lobes": 6, "fluid_fill": 0.78, "cap_width": 1.7, "show_pores": False}, ["alveolar_flooding", "flash_edema"], ["HP:0100598"]),
        ("alv_ards_hyaline_membrane", "ARDS Diffuse Alveolar Damage with Hyaline Membranes", "clinical-medical", "dusty_plum", "slate_blue", {"n_lobes": 6, "fluid_fill": 0.55, "hyaline": True, "neutrophils": 3}, ["ards", "hyaline_membrane", "dad"], ["MONDO:0004967"]),
        ("alv_ards_exudative_early", "Early Exudative ARDS Protein-Rich Edema and Neutrophils", "clinical-medical", "terracotta", "dusty_plum", {"n_lobes": 5, "fluid_fill": 0.45, "hyaline": True, "neutrophils": 4}, ["ards", "neutrophil_infiltrate"], ["MONDO:0004967"]),
        ("alv_neonatal_rds_hyaline", "Neonatal Respiratory Distress Surfactant-Deficient Hyaline", "clinical-medical", "dusty_plum", "muted_ochre", {"n_lobes": 4, "fluid_fill": 0.25, "hyaline": True, "show_pores": False}, ["nrds", "surfactant_deficiency"], ["MONDO:0019005"]),
        ("alv_bacterial_pneumonia", "Lobar Bacterial Pneumonia Intra-Alveolar Neutrophil Exudate", "clinical-medical", "muted_ochre", "terracotta", {"n_lobes": 6, "fluid_fill": 0.65, "neutrophils": 4, "show_pores": True}, ["pneumonia", "consolidation", "exudate"], ["MONDO:0005249"]),
        ("alv_early_pneumonia_congestion", "Early Bacterial Pneumonia Capillary Engorgement and Infiltrate", "clinical-medical", "terracotta", "slate_blue", {"n_lobes": 5, "fluid_fill": 0.30, "neutrophils": 2, "cap_width": 1.75}, ["pneumonia", "congestion"], ["MONDO:0005249"]),
        ("alv_viral_interstitial_pneum", "Viral Interstitial Pneumonia Mild Alveolar Exudate", "clinical-medical", "slate_blue", "dusty_plum", {"n_lobes": 6, "fluid_fill": 0.20, "neutrophils": 2, "cap_width": 1.55}, ["viral_pneumonia", "interstitial"], ["MONDO:0005249"]),
        ("alv_diffuse_alveolar_hemorrhage", "Diffuse Alveolar Hemorrhage Capillaritis Blood-Filled Sacs", "clinical-medical", "terracotta", "dusty_plum", {"n_lobes": 6, "fluid_fill": 0.85, "cap_width": 1.7, "neutrophils": 2}, ["dah", "alveolar_hemorrhage", "vasculitis"], ["HP:0025421"]),
        ("alv_pores_of_kohn_collateral", "Interalveolar Pores of Kohn Collateral Ventilation", "animals-anatomy", "sage_teal", "muted_ochre", {"n_lobes": 5, "fluid_fill": 0.0, "cap_width": 1.25, "show_pores": True}, ["pores_of_kohn", "collateral_ventilation"], ["UBERON:0002299"]),
        ("alv_high_altitude_hape", "High-Altitude Pulmonary Edema Uneven Capillary Leak", "clinical-medical", "slate_blue", "muted_ochre", {"n_lobes": 5, "fluid_fill": 0.50, "cap_width": 1.65, "show_pores": True}, ["hape", "high_altitude", "edema"], ["HP:0100598"]),
        ("alv_proteinosis_pap", "Pulmonary Alveolar Proteinosis Surfactant Lipoprotein Fill", "clinical-medical", "muted_ochre", "sage_teal", {"n_lobes": 6, "fluid_fill": 0.90, "show_pores": False, "cap_width": 1.35}, ["pap", "gm_csf", "surfactant_buildup"], ["MONDO:0019162"]),
        ("alv_exercise_cap_recruit", "Exercise Capillary Recruitment Maximized Gas Diffusion", "animals-anatomy", "terracotta", "sage_teal", {"n_lobes": 6, "fluid_fill": 0.0, "cap_width": 1.75, "show_pores": True}, ["dlco", "capillary_recruitment"], ["GO:0015670"]),
        ("alv_atelectasis_microcollapse", "Micro-Atelectasis Reduced Four-Lobe Alveolar Unit", "clinical-medical", "lab_graphite", "slate_blue", {"n_lobes": 4, "fluid_fill": 0.15, "cap_width": 1.4, "show_pores": False}, ["atelectasis", "shunt"], ["HP:0100750"]),
        ("alv_aspiration_pneumonitis", "Chemical Aspiration Pneumonitis Hyaline and Neutrophils", "clinical-medical", "muted_ochre", "dusty_plum", {"n_lobes": 5, "fluid_fill": 0.60, "hyaline": True, "neutrophils": 3}, ["aspiration_pneumonitis", "mendelson"], ["MONDO:0005249"]),
        ("alv_oxygen_toxicity_dad", "Hyperoxic Alveolar Injury Hyaline Membrane Lining", "clinical-medical", "terracotta", "sage_teal", {"n_lobes": 6, "fluid_fill": 0.25, "hyaline": True, "neutrophils": 1}, ["oxygen_toxicity", "ros_injury"], ["MONDO:0004967"]),
        ("alv_eosinophilic_pneumonia", "Acute Eosinophilic Pneumonia Cellular Alveolar Fill", "clinical-medical", "dusty_plum", "terracotta", {"n_lobes": 5, "fluid_fill": 0.42, "neutrophils": 4, "show_pores": False}, ["eosinophilic_pneumonia", "alveolitis"], ["MONDO:0005249"]),
        ("alv_trali_transfusion_injury", "Transfusion-Related Acute Lung Injury Neutrophil Plugging", "clinical-medical", "terracotta", "slate_blue", {"n_lobes": 6, "fluid_fill": 0.58, "neutrophils": 4, "cap_width": 1.7}, ["trali", "noncardiogenic_edema"], ["MONDO:0004967"]),
        ("alv_fat_embolism_acinus", "Pulmonary Fat Embolism Capillary Occlusion and Edema", "clinical-medical", "muted_ochre", "slate_blue", {"n_lobes": 4, "fluid_fill": 0.48, "neutrophils": 2, "cap_width": 1.6}, ["fat_embolism", "capillary_injury"], ["HP:0100598"]),
        ("alv_ventilator_vili_baro", "Ventilator-Induced Lung Injury Overdistended Hyaline Sac", "clinical-medical", "dusty_plum", "terracotta", {"n_lobes": 6, "fluid_fill": 0.35, "hyaline": True, "neutrophils": 2, "cap_width": 1.35}, ["vili", "biotrauma", "barotrauma"], ["MONDO:0004967"]),
        ("alv_resolving_pneumonia", "Resolving Pneumonia Clearing Intra-Alveolar Exudate", "clinical-medical", "sage_teal", "muted_ochre", {"n_lobes": 6, "fluid_fill": 0.18, "neutrophils": 1, "show_pores": True}, ["pneumonia_resolution", "clearance"], ["MONDO:0005249"]),
        ("alv_hypoperfused_acinus", "Hypoperfused Alveolar Sac Narrowed Capillary Plexus", "animals-anatomy", "sage_teal", "lab_graphite", {"n_lobes": 5, "fluid_fill": 0.0, "cap_width": 1.05, "show_pores": True}, ["dead_space", "hypoperfusion"], ["UBERON:0002299"]),
    ]),

    ("alveolar_barrier_at1_at2", "Blood-Gas Barrier, AT1/AT2 Pneumocytes & Surfactant", [
        ("bar_healthy_blood_gas", "Healthy 0.5-Micron Alveolar-Capillary Blood-Gas Barrier", "cells-immune", "sage_teal", "slate_blue", {"bm_thick": 4.5, "n_lamellar": 4, "surfactant": True, "n_rbc": 3}, ["blood_gas_barrier", "at1", "at2", "surfactant"], ["CL:0002062", "CL:0002063"]),
        ("bar_at2_lamellar_secretion", "AT2 Pneumocyte Lamellar Body Surfactant Exocytosis", "organelles", "sage_teal", "muted_ochre", {"bm_thick": 4.5, "n_lamellar": 4, "surfactant": True, "n_rbc": 2}, ["lamellar_body", "dppc", "at2_cell"], ["CL:0002063"]),
        ("bar_surfactant_deficient_rds", "Surfactant-Deficient Premature Alveolar Barrier High Tension", "clinical-medical", "dusty_plum", "slate_blue", {"bm_thick": 5.0, "n_lamellar": 1, "surfactant": False, "n_rbc": 3}, ["nrds", "no_surfactant", "laplace"], ["MONDO:0019005"]),
        ("bar_exogenous_surfactant", "Exogenous Surfactant Replacement Restored Monolayer", "clinical-medical", "sage_teal", "terracotta", {"bm_thick": 4.2, "n_lamellar": 2, "surfactant": True, "n_rbc": 3}, ["surfactant_therapy", "neonatology"], ["CL:0002063"]),
        ("bar_interstitial_fibrosis_thick", "Interstitial Fibrosis Thickened Barrier Impaired DLCO", "clinical-medical", "dusty_plum", "slate_blue", {"bm_thick": 14.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 2}, ["dlco_impairment", "fick_diffusion", "ipf"], ["MONDO:0008345"]),
        ("bar_interstitial_edema_early", "Early Interstitial Pulmonary Edema Widened Basal Lamina", "clinical-medical", "slate_blue", "muted_ochre", {"bm_thick": 10.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 3}, ["interstitial_edema", "blood_gas_barrier"], ["HP:0100598"]),
        ("bar_alveolar_macrophage_patrol", "Alveolar Macrophage Patrolling AT1-AT2 Surfactant Interface", "cells-immune", "sage_teal", "slate_blue", {"bm_thick": 4.5, "n_lamellar": 4, "surfactant": True, "n_rbc": 3, "macrophage": True}, ["alveolar_macrophage", "dust_cell"], ["CL:0000583"]),
        ("bar_macrophage_surfactant_clear", "Alveolar Macrophage GM-CSF Surfactant Catabolism", "cells-immune", "sage_teal", "muted_ochre", {"bm_thick": 4.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 2, "macrophage": True}, ["gm_csf", "surfactant_recycling"], ["CL:0000583"]),
        ("bar_smoke_macrophage_thick", "Smoker Alveolar Macrophage with Thickened Interstitium", "clinical-medical", "lab_graphite", "slate_blue", {"bm_thick": 9.5, "n_lamellar": 2, "surfactant": True, "n_rbc": 2, "macrophage": True}, ["smoker_macrophage", "rb_ild"], ["CL:0000583"]),
        ("bar_anemia_low_rbc_diffusion", "Severe Anemia Low Capillary RBC Density Reducing O2 Uptake", "clinical-medical", "sage_teal", "lab_graphite", {"bm_thick": 4.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 1}, ["anemia", "dlco", "o2_transport"], ["MONDO:0002280"]),
        ("bar_polycythemia_dense_rbc", "Polycythemia High Capillary RBC Density Alveolar Interface", "clinical-medical", "terracotta", "sage_teal", {"bm_thick": 4.5, "n_lamellar": 4, "surfactant": True, "n_rbc": 4}, ["polycythemia", "high_dlco"], ["HP:0001901"]),
        ("bar_at2_stem_progenitor", "AT2 Progenitor Hyperplasia Repairing Injured AT1 Layer", "cells-immune", "sage_teal", "dusty_plum", {"bm_thick": 6.5, "n_lamellar": 4, "surfactant": False, "n_rbc": 2}, ["at2_stem_cell", "alveolar_repair"], ["CL:0002063"]),
        ("bar_goodpasture_anti_gbm", "Goodpasture Anti-Type-IV Collagen Alveolar Basement Injury", "clinical-medical", "terracotta", "dusty_plum", {"bm_thick": 12.0, "n_lamellar": 2, "surfactant": False, "n_rbc": 3}, ["goodpasture", "anti_gbm", "col4a3"], ["MONDO:0019449"]),
        ("bar_co_diffusion_limited", "Carbon Monoxide Diffusion-Limited Gas Transfer Barrier", "signaling-arrows", "muted_ochre", "slate_blue", {"bm_thick": 7.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 3}, ["diffusion_limited", "dlco"], ["GO:0015670"]),
        ("bar_n2o_perfusion_limited", "Perfusion-Limited Rapid Equilibration Thin Blood-Gas Barrier", "signaling-arrows", "sage_teal", "terracotta", {"bm_thick": 3.5, "n_lamellar": 3, "surfactant": True, "n_rbc": 4}, ["perfusion_limited", "gas_exchange"], ["GO:0015670"]),
        ("bar_exercise_o2_transit", "Strenuous Exercise Shortened Capillary RBC Transit Interface", "signaling-arrows", "terracotta", "slate_blue", {"bm_thick": 3.8, "n_lamellar": 4, "surfactant": True, "n_rbc": 4}, ["transit_time", "exercise_hypoxemia"], ["GO:0015670"]),
        ("bar_fibrotic_macrophage", "Profibrotic Macrophage Thickened Alveolar Interstitium", "clinical-medical", "dusty_plum", "terracotta", {"bm_thick": 15.5, "n_lamellar": 2, "surfactant": True, "n_rbc": 2, "macrophage": True}, ["profibrotic_macrophage", "tgf_beta"], ["MONDO:0008345"]),
        ("bar_ards_surfactant_inact", "ARDS Plasma-Protein Inactivated Surfactant Barrier", "clinical-medical", "terracotta", "muted_ochre", {"bm_thick": 11.5, "n_lamellar": 2, "surfactant": False, "n_rbc": 2, "macrophage": True}, ["ards", "surfactant_inactivation"], ["MONDO:0004967"]),
        ("bar_spb_spc_lipoprotein", "Surfactant Protein B and C Amphipathic Monolayer", "proteins-molecules", "sage_teal", "muted_ochre", {"bm_thick": 4.0, "n_lamellar": 4, "surfactant": True, "n_rbc": 1}, ["sftpb", "sftpc", "surfactant"], ["CL:0002063"]),
        ("bar_covid_ace2_at2_tropism", "AT2 Pneumocyte ACE2 Viral Entry and Barrier Inflammation", "clinical-medical", "dusty_plum", "terracotta", {"bm_thick": 8.5, "n_lamellar": 1, "surfactant": False, "n_rbc": 2, "macrophage": True}, ["at2_injury", "ace2", "alveolitis"], ["CL:0002063"]),
        ("bar_hypoxic_thin_barrier", "High-Altitude Adapted Ultra-Thin Alveolar-Capillary Barrier", "animals-anatomy", "sage_teal", "slate_blue", {"bm_thick": 3.5, "n_lamellar": 2, "surfactant": True, "n_rbc": 4, "macrophage": False}, ["altitude_adaptation", "blood_gas"], ["CL:0002062"]),
        ("bar_asbestosis_fibrotic_wall", "Asbestosis Interstitial Collagen Thickening with Macrophage", "clinical-medical", "lab_graphite", "dusty_plum", {"bm_thick": 13.5, "n_lamellar": 1, "surfactant": True, "n_rbc": 1, "macrophage": True}, ["asbestosis", "pneumoconiosis"], ["MONDO:0006662"]),
        ("bar_amiodarone_foamy_at2", "Drug-Induced Phospholipidosis Enlarged AT2 Lamellar Bodies", "clinical-medical", "muted_ochre", "dusty_plum", {"bm_thick": 7.0, "n_lamellar": 4, "surfactant": False, "n_rbc": 2, "macrophage": True}, ["phospholipidosis", "drug_ild"], ["CL:0002063"]),
        ("bar_mitral_stenosis_thick_bm", "Chronic Venous Congestion Thickened Pulmonary Capillary BM", "clinical-medical", "slate_blue", "terracotta", {"bm_thick": 10.0, "n_lamellar": 3, "surfactant": True, "n_rbc": 4}, ["pulmonary_congestion", "hemosiderin"], ["MONDO:0004992"]),
        ("bar_diabetic_microangio_lung", "Diabetic Pulmonary Microangiopathy Mildly Thickened Basal Lamina", "clinical-medical", "muted_ochre", "slate_blue", {"bm_thick": 8.0, "n_lamellar": 3, "surfactant": True, "n_rbc": 2}, ["diabetic_lung", "basement_membrane"], ["CL:0002062"]),
    ]),

    ("pulmonary_fibrosis_honeycomb", "Pulmonary Fibrosis, Honeycomb Lung & Granulomatous ILD", [
        ("fib_ipf_uip_honeycomb", "Idiopathic Pulmonary Fibrosis Subpleural Honeycomb Cysts", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "honeycomb", "wall_sw": 1.6, "cyst_r": 10.5, "n_foci": 3, "collagen_density": 5}, ["ipf", "uip", "honeycombing"], ["MONDO:0008345"]),
        ("fib_early_uip_foci", "Early UIP Fibroblastic Foci and Patchy Septal Fibrosis", "clinical-medical", "dusty_plum", "muted_ochre", {"pattern": "uip_foci", "wall_sw": 1.35, "cyst_r": 9.2, "n_foci": 4, "collagen_density": 4}, ["fibroblastic_foci", "myofibroblast"], ["MONDO:0008345"]),
        ("fib_endstage_honeycomb", "End-Stage Fibrotic Lung Architectural Remodeling", "clinical-medical", "lab_graphite", "dusty_plum", {"pattern": "honeycomb", "wall_sw": 1.75, "cyst_r": 11.5, "n_foci": 2, "collagen_density": 6}, ["endstage_ild", "honeycomb_lung"], ["MONDO:0008345"]),
        ("fib_traction_bronchiolectasis", "Traction Bronchiolectasis Dilated Fibrotic Airspaces", "clinical-medical", "dusty_plum", "slate_blue", {"pattern": "traction", "wall_sw": 1.6, "cyst_r": 10.0, "n_foci": 3, "collagen_density": 5}, ["traction_bronchiectasis", "uip"], ["MONDO:0008345"]),
        ("fib_nsip_cellular", "Cellular Nonspecific Interstitial Pneumonia Uniform Septa", "clinical-medical", "slate_blue", "dusty_plum", {"pattern": "nsip", "wall_sw": 1.35, "cyst_r": 9.5, "n_foci": 1, "collagen_density": 3}, ["nsip", "cellular_ild"], ["MONDO:0018153"]),
        ("fib_nsip_fibrotic", "Fibrotic Nonspecific Interstitial Pneumonia Collagen Bands", "clinical-medical", "dusty_plum", "slate_blue", {"pattern": "nsip", "wall_sw": 1.65, "cyst_r": 9.0, "n_foci": 2, "collagen_density": 5}, ["fibrotic_nsip", "ctd_ild"], ["MONDO:0018153"]),
        ("fib_sarcoid_noncaseating", "Pulmonary Sarcoidosis Non-Caseating Epithelioid Granuloma", "cells-immune", "sage_teal", "dusty_plum", {"pattern": "granuloma"}, ["sarcoidosis", "granuloma", "langhans"], ["MONDO:0019338"]),
        ("fib_tb_caseating_granuloma", "Tuberculosis Caseating Granuloma with Lymphocyte Cuff", "cells-immune", "terracotta", "muted_ochre", {"pattern": "granuloma", "wall_sw": 1.4}, ["tuberculosis", "caseating_granuloma"], ["MONDO:0018076"]),
        ("fib_hp_poorly_formed", "Hypersensitivity Pneumonitis Peribronchiolar Fibrosis", "clinical-medical", "sage_teal", "terracotta", {"pattern": "nsip", "wall_sw": 1.45, "cyst_r": 8.8, "n_foci": 3, "collagen_density": 4}, ["hypersensitivity_pneumonitis", "chp"], ["MONDO:0019339"]),
        ("fib_silicosis_nodule", "Silicosis Concentric Whorled Collagenous Nodule", "clinical-medical", "lab_graphite", "muted_ochre", {"pattern": "silicosis"}, ["silicosis", "pneumoconiosis"], ["MONDO:0015926"]),
        ("fib_coal_worker_macule", "Coal Workers Pneumoconiosis Anthracotic Fibrotic Nodule", "clinical-medical", "lab_graphite", "slate_blue", {"pattern": "silicosis", "wall_sw": 1.6}, ["cwp", "pneumoconiosis"], ["MONDO:0019609"]),
        ("fib_systemic_sclerosis_ild", "Systemic Sclerosis Scleroderma Fibrotic NSIP Pattern", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "nsip", "wall_sw": 1.55, "cyst_r": 8.2, "n_foci": 4, "collagen_density": 6}, ["ssc_ild", "scleroderma_lung"], ["MONDO:0005100"]),
        ("fib_ra_uip_honeycomb", "Rheumatoid Arthritis Associated UIP Honeycomb Fibrosis", "clinical-medical", "terracotta", "dusty_plum", {"pattern": "honeycomb", "wall_sw": 1.5, "cyst_r": 10.0, "n_foci": 4, "collagen_density": 4}, ["ra_ild", "uip"], ["MONDO:0008383"]),
        ("fib_antifibrotic_pirfenidone", "Antifibrotic Attenuated Myofibroblast Collagen Deposition", "clinical-medical", "sage_teal", "slate_blue", {"pattern": "uip_foci", "wall_sw": 1.2, "cyst_r": 10.2, "n_foci": 1, "collagen_density": 2}, ["antifibrotic", "pirfenidone", "nintedanib"], ["MONDO:0008345"]),
        ("fib_radiation_pneumonitis", "Post-Radiation Pulmonary Fibrosis Dense Linear Scarring", "clinical-medical", "muted_ochre", "lab_graphite", {"pattern": "traction", "wall_sw": 1.65, "cyst_r": 8.6, "n_foci": 2, "collagen_density": 6}, ["radiation_fibrosis", "ild"], ["MONDO:0008345"]),
        ("fib_bleomycin_model", "Bleomycin-Induced Experimental Pulmonary Fibrosis Matrix", "clinical-medical", "dusty_plum", "sage_teal", {"pattern": "uip_foci", "wall_sw": 1.5, "cyst_r": 9.6, "n_foci": 3, "collagen_density": 5}, ["bleomycin_model", "preclinical_ipf"], ["MONDO:0008345"]),
        ("fib_cryptogenic_organizing", "Cryptogenic Organizing Pneumonia Masson Body Plugs", "clinical-medical", "sage_teal", "muted_ochre", {"pattern": "nsip", "wall_sw": 1.25, "cyst_r": 10.4, "n_foci": 4, "collagen_density": 2}, ["cop", "masson_body"], ["MONDO:0019091"]),
        ("fib_telomere_short_ipf", "Familial Telomeropathy Accelerated Honeycomb Remodeling", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "honeycomb", "wall_sw": 1.7, "cyst_r": 11.0, "n_foci": 4, "collagen_density": 5}, ["tert_terc", "familial_ipf"], ["MONDO:0008345"]),
        ("fib_muc5b_risk_honeycomb", "MUC5B Promoter Variant Mucin-Filled Honeycomb Cysts", "clinical-medical", "muted_ochre", "dusty_plum", {"pattern": "honeycomb", "wall_sw": 1.55, "cyst_r": 9.8, "n_foci": 2, "collagen_density": 3}, ["muc5b", "ipf_genetics"], ["MONDO:0008345"]),
        ("fib_pleuroparenchymal_ppfe", "Pleuroparenchymal Fibroelastosis Dense Elastotic Bands", "clinical-medical", "lab_graphite", "slate_blue", {"pattern": "traction", "wall_sw": 1.7, "cyst_r": 9.2, "n_foci": 3, "collagen_density": 6}, ["ppfe", "fibroelastosis"], ["MONDO:0008345"]),
        ("fib_berylliosis_granuloma", "Chronic Berylliosis Immune Granulomatous Lung Lesion", "cells-immune", "slate_blue", "sage_teal", {"pattern": "granuloma", "cyst_r": 9.5}, ["berylliosis", "occupational_ild"], ["MONDO:0019338"]),
        ("fib_asbestos_ferruginous", "Asbestosis Subpleural Interstitial Fibrotic Honeycomb", "clinical-medical", "lab_graphite", "terracotta", {"pattern": "honeycomb", "wall_sw": 1.45, "cyst_r": 9.2, "n_foci": 3, "collagen_density": 6}, ["asbestosis", "subpleural_fibrosis"], ["MONDO:0006662"]),
        ("fib_dip_desquamative_ild", "Desquamative Interstitial Pneumonia Pigmented Airspaces", "clinical-medical", "muted_ochre", "slate_blue", {"pattern": "nsip", "wall_sw": 1.3, "cyst_r": 10.0, "n_foci": 2, "collagen_density": 3}, ["dip", "smoking_ild"], ["MONDO:0018153"]),
        ("fib_acute_exacerbation_ipf", "Acute Exacerbation of IPF Superimposed on Honeycomb", "clinical-medical", "terracotta", "dusty_plum", {"pattern": "traction", "wall_sw": 1.75, "cyst_r": 10.8, "n_foci": 4, "collagen_density": 5}, ["ae_ipf", "fibrosis"], ["MONDO:0008345"]),
        ("fib_tgfb_myofibroblast_hub", "TGF-Beta Activated Myofibroblast Extracellular Matrix", "cells-immune", "dusty_plum", "terracotta", {"pattern": "uip_foci", "wall_sw": 1.4, "cyst_r": 8.4, "n_foci": 4, "collagen_density": 6}, ["tgf_beta", "myofibroblast", "ecm"], ["MONDO:0008345"]),
    ]),

    ("emphysema_destruction", "Emphysema Alveolar Wall Destruction & Airway Collapse", [
        ("emph_centrilobular_smoke", "Centrilobular Emphysema Proximal Acinar Wall Destruction", "clinical-medical", "muted_ochre", "terracotta", {"subtype": "centrilobular", "ruptures": 5, "bulla_r": 23.0}, ["centrilobular_emphysema", "copd"], ["MONDO:0004849"]),
        ("emph_centrilobular_severe", "Severe Confluent Centrilobular Emphysema Airspace Loss", "clinical-medical", "muted_ochre", "dusty_plum", {"subtype": "centrilobular", "ruptures": 7, "bulla_r": 29.0}, ["severe_emphysema", "copd"], ["MONDO:0004849"]),
        ("emph_centrilobular_early", "Early Centrilobular Emphysema Septal Micro-Ruptures", "clinical-medical", "sage_teal", "muted_ochre", {"subtype": "centrilobular", "ruptures": 4, "bulla_r": 17.0}, ["early_emphysema", "septal_loss"], ["MONDO:0004849"]),
        ("emph_panlobular_aatd", "Panlobular Emphysema Alpha-1 Antitrypsin Deficiency", "clinical-medical", "dusty_plum", "terracotta", {"subtype": "panlobular", "ruptures": 6, "bulla_r": 26.0}, ["panlobular_emphysema", "aatd", "serpina1"], ["MONDO:0013282"]),
        ("emph_panlobular_severe", "Advanced Panacinar Emphysema Whole-Lobule Destruction", "clinical-medical", "terracotta", "muted_ochre", {"subtype": "panlobular", "ruptures": 8, "bulla_r": 30.0}, ["panacinar", "aatd"], ["MONDO:0013282"]),
        ("emph_paraseptal_subpleural", "Paraseptal Distal Acinar Subpleural Bleb Emphysema", "clinical-medical", "slate_blue", "terracotta", {"subtype": "paraseptal", "ruptures": 4, "bulla_r": 21.0}, ["paraseptal_emphysema", "subpleural_bleb"], ["MONDO:0004849"]),
        ("emph_paraseptal_ptx_risk", "Rupture-Prone Apical Paraseptal Subpleural Blebs", "clinical-medical", "terracotta", "slate_blue", {"subtype": "paraseptal", "ruptures": 6, "bulla_r": 25.0}, ["bleb_rupture", "pneumothorax_risk"], ["MONDO:0004849"]),
        ("emph_giant_bulla", "Giant Emphysematous Bulla Compressing Adjacent Parenchyma", "clinical-medical", "muted_ochre", "lab_graphite", {"subtype": "bulla", "ruptures": 5, "bulla_r": 31.0}, ["bullous_emphysema", "giant_bulla"], ["MONDO:0004849"]),
        ("emph_moderate_bulla", "Thin-Walled Emphysematous Bulla Coalescent Airspace", "clinical-medical", "slate_blue", "muted_ochre", {"subtype": "bulla", "ruptures": 4, "bulla_r": 25.0}, ["bulla", "air_trapping"], ["MONDO:0004849"]),
        ("emph_expiratory_collapse", "Expiratory Small-Airway Collapse from Lost Elastic Tethers", "clinical-medical", "sage_teal", "terracotta", {"subtype": "collapse", "tether_n": 2}, ["airway_collapse", "equal_pressure_point"], ["MONDO:0004849"]),
        ("emph_severe_tether_loss", "Severe Elastic Recoil Loss Complete Bronchiolar Collapse", "clinical-medical", "terracotta", "dusty_plum", {"subtype": "collapse", "tether_n": 0}, ["dynamic_hyperinflation", "copd"], ["MONDO:0004849"]),
        ("emph_preserved_radial_tethers", "Intact Alveolar Radial Elastic Tethers Stenting Bronchiole", "animals-anatomy", "sage_teal", "slate_blue", {"subtype": "collapse", "tether_n": 6}, ["radial_traction", "elastic_recoil"], ["UBERON:0002186"]),
        ("emph_partial_tether_loss", "Partial Radial Elastin Degradation Early Airway Narrowing", "clinical-medical", "muted_ochre", "slate_blue", {"subtype": "collapse", "tether_n": 4}, ["elastin_degradation", "small_airway"], ["MONDO:0004849"]),
        ("emph_neutrophil_elastase", "Neutrophil Elastase Protease-Antiprotease Septal Cleavage", "cells-immune", "terracotta", "dusty_plum", {"subtype": "centrilobular", "ruptures": 6, "bulla_r": 21.0}, ["neutrophil_elastase", "protease_imbalance"], ["MONDO:0004849"]),
        ("emph_mmp12_macrophage", "Macrophage MMP-12 Metalloproteinase Alveolar Matrix Loss", "cells-immune", "dusty_plum", "muted_ochre", {"subtype": "centrilobular", "ruptures": 8, "bulla_r": 24.0}, ["mmp12", "macrophage", "emphysema"], ["MONDO:0004849"]),
        ("emph_cpfe_combined_fibrosis", "Combined Pulmonary Fibrosis and Emphysema Upper-Zone Bulla", "clinical-medical", "dusty_plum", "lab_graphite", {"subtype": "bulla", "ruptures": 7, "bulla_r": 27.0}, ["cpfe", "emphysema_fibrosis"], ["MONDO:0004849"]),
        ("emph_irregular_scar_adjacent", "Irregular Paracicatricial Scar-Adjacent Emphysema", "clinical-medical", "lab_graphite", "terracotta", {"subtype": "paraseptal", "ruptures": 5, "bulla_r": 18.0}, ["irregular_emphysema", "scar"], ["MONDO:0004849"]),
        ("emph_senile_ductectasia", "Age-Related Alveolar Duct Enlargement Loss of Elastin", "animals-anatomy", "slate_blue", "lab_graphite", {"subtype": "centrilobular", "ruptures": 3, "bulla_r": 19.0}, ["aging_lung", "elastin"], ["MONDO:0004849"]),
        ("emph_capillary_bed_rarefaction", "Emphysematous Pulmonary Capillary Bed Rarefaction", "clinical-medical", "slate_blue", "terracotta", {"subtype": "panlobular", "ruptures": 5, "bulla_r": 22.0}, ["capillary_loss", "dlco_drop"], ["MONDO:0004849"]),
        ("emph_oxidative_smoke_stress", "Cigarette Smoke ROS Oxidizing Alpha-1 Antitrypsin", "clinical-medical", "muted_ochre", "lab_graphite", {"subtype": "centrilobular", "ruptures": 5, "bulla_r": 26.0}, ["oxidative_stress", "aat_inactivation"], ["MONDO:0004849"]),
        ("emph_lvrs_target_bulla", "Lung Volume Reduction Target Hyperinflated Apical Bulla", "clinical-medical", "sage_teal", "terracotta", {"subtype": "bulla", "ruptures": 6, "bulla_r": 29.0}, ["lvrs", "endobronchial_valve"], ["MONDO:0004849"]),
        ("emph_endothelial_apoptosis", "VEGF-Deficient Alveolar Endothelial Apoptosis Emphysema", "cells-immune", "dusty_plum", "slate_blue", {"subtype": "panlobular", "ruptures": 4, "bulla_r": 20.0}, ["vegf", "alveolar_apoptosis"], ["MONDO:0004849"]),
        ("emph_moderate_tether_3", "Moderate Small-Airway Expiratory Flow Limitation", "clinical-medical", "muted_ochre", "terracotta", {"subtype": "collapse", "tether_n": 3}, ["flow_limitation", "copd"], ["MONDO:0004849"]),
        ("emph_single_tether_severe", "Critical Air-Trapping Single Residual Elastic Tether", "clinical-medical", "terracotta", "lab_graphite", {"subtype": "collapse", "tether_n": 1}, ["air_trapping", "residual_volume"], ["MONDO:0004849"]),
        ("emph_bulla_rupture_thin", "Ultra-Thin Subpleural Bullous Wall Rupture Precursor", "clinical-medical", "terracotta", "muted_ochre", {"subtype": "bulla", "ruptures": 3, "bulla_r": 22.0}, ["bullous_rupture", "secondary_ptx"], ["MONDO:0004849"]),
    ]),

    ("spirometry_flow_volume", "Spirometry Flow-Volume Loops & Pulmonary Function", [
        ("spiro_normal_loop", "Normal Spirometry Flow-Volume Loop Reference", "signaling-arrows", "sage_teal", "slate_blue", {"pattern": "normal", "pef_y": 24.0, "scoop": 0.0, "fvc_w": 72.0, "insp_depth": 26.0, "show_normal_ghost": False}, ["spirometry", "flow_volume_loop", "pft"], ["GO:0007585"]),
        ("spiro_copd_mild_scoop", "Mild Obstructive COPD Early Scooped Expiratory Limb", "clinical-medical", "muted_ochre", "terracotta", {"pattern": "copd_scoop", "pef_y": 34.0, "scoop": 0.45, "fvc_w": 68.0, "insp_depth": 22.0}, ["copd", "gold_1", "obstructive"], ["MONDO:0005002"]),
        ("spiro_copd_moderate_scoop", "Moderate COPD Concave Coved Expiratory Flow-Volume Loop", "clinical-medical", "terracotta", "muted_ochre", {"pattern": "copd_scoop", "pef_y": 42.0, "scoop": 0.78, "fvc_w": 64.0, "insp_depth": 20.0}, ["copd", "gold_2", "fev1_fvc"], ["MONDO:0005002"]),
        ("spiro_copd_severe_emphysema", "Severe Emphysema Dog-Leg Steeple Expiratory Collapse Loop", "clinical-medical", "terracotta", "dusty_plum", {"pattern": "copd_scoop", "pef_y": 49.0, "scoop": 1.05, "fvc_w": 56.0, "insp_depth": 16.0}, ["severe_copd", "gold_4", "emphysema"], ["MONDO:0005002"]),
        ("spiro_asthma_bronchodilator", "Asthma Reversible Obstruction Post-Bronchodilator Response", "clinical-medical", "sage_teal", "terracotta", {"pattern": "asthma_bd", "pef_y": 44.0, "scoop": 0.65, "fvc_w": 68.0, "insp_depth": 22.0}, ["asthma", "bronchodilator_response"], ["MONDO:0004979"]),
        ("spiro_asthma_mild_bd", "Mild Persistent Asthma Bronchodilator FEV1 Reversibility", "clinical-medical", "sage_teal", "slate_blue", {"pattern": "asthma_bd", "pef_y": 36.0, "scoop": 0.42, "fvc_w": 71.0, "insp_depth": 24.0}, ["asthma_pft", "reversibility"], ["MONDO:0004979"]),
        ("spiro_restrictive_ild", "Restrictive ILD Narrow Tall Witch-Hat Flow-Volume Loop", "clinical-medical", "dusty_plum", "slate_blue", {"pattern": "restrictive", "pef_y": 27.0, "scoop": -0.1, "fvc_w": 42.0, "insp_depth": 22.0}, ["restrictive_lung", "ild", "low_fvc"], ["MONDO:0008345"]),
        ("spiro_restrictive_severe_ipf", "Severe IPF Markedly Reduced Vital Capacity Steep Loop", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "restrictive", "pef_y": 33.0, "scoop": -0.05, "fvc_w": 30.0, "insp_depth": 18.0}, ["severe_ipf", "restrictive_pft"], ["MONDO:0008345"]),
        ("spiro_restrictive_chest_wall", "Kyphoscoliosis Chest-Wall Extrapulmonary Restriction Loop", "clinical-medical", "slate_blue", "dusty_plum", {"pattern": "restrictive", "pef_y": 40.0, "scoop": 0.0, "fvc_w": 38.0, "insp_depth": 16.0}, ["chest_wall_restriction", "pft"], ["HP:0002091"]),
        ("spiro_restrictive_neuromusc", "Neuromuscular Weakness Blunted Peak Restrictive Loop", "clinical-medical", "lab_graphite", "slate_blue", {"pattern": "restrictive", "pef_y": 48.0, "scoop": 0.05, "fvc_w": 34.0, "insp_depth": 13.0}, ["neuromuscular_weakness", "diaphragm"], ["HP:0002091"]),
        ("spiro_fixed_uao_stenosis", "Fixed Upper Airway Obstruction Box-Shaped Dual Plateau", "clinical-medical", "terracotta", "lab_graphite", {"pattern": "fixed_uao", "fvc_w": 66.0}, ["tracheal_stenosis", "fixed_uao"], ["HP:0002777"]),
        ("spiro_fixed_uao_severe", "Critical Tracheal Stenosis Narrow Fixed Plateau Loop", "clinical-medical", "terracotta", "dusty_plum", {"pattern": "fixed_uao", "fvc_w": 52.0}, ["severe_tracheal_stenosis", "uao"], ["HP:0002777"]),
        ("spiro_var_extrathoracic", "Variable Extrathoracic Obstruction Inspiratory Flattening", "clinical-medical", "muted_ochre", "terracotta", {"pattern": "var_extra", "pef_y": 26.0, "fvc_w": 68.0}, ["vocal_cord_dysfunction", "extrathoracic_uao"], ["HP:0001609"]),
        ("spiro_var_extrathoracic_vcd", "Vocal Cord Paralysis Severe Inspiratory Flow Cutoff", "clinical-medical", "dusty_plum", "muted_ochre", {"pattern": "var_extra", "pef_y": 31.0, "fvc_w": 58.0}, ["vcd", "stridor", "inspiratory_plateau"], ["HP:0001609"]),
        ("spiro_var_intrathoracic", "Variable Intrathoracic Obstruction Expiratory Flattening", "clinical-medical", "slate_blue", "terracotta", {"pattern": "var_intra", "fvc_w": 68.0, "insp_depth": 24.0}, ["intrathoracic_uao", "tracheomalacia"], ["HP:0002779"]),
        ("spiro_var_intrathoracic_mass", "Mediastinal Mass Variable Intrathoracic Expiratory Plateau", "clinical-medical", "terracotta", "slate_blue", {"pattern": "var_intra", "fvc_w": 56.0, "insp_depth": 21.0}, ["mediastinal_mass", "tracheal_compression"], ["HP:0002779"]),
        ("spiro_mixed_obst_restrict", "Mixed Obstructive-Restrictive Small Scooped Loop", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "copd_scoop", "pef_y": 46.0, "scoop": 0.65, "fvc_w": 42.0, "insp_depth": 15.0}, ["mixed_defect", "cpfe", "pft"], ["MONDO:0005002"]),
        ("spiro_small_airway_fef2575", "Early Small-Airway Disease Terminal Expiratory Tail Scoop", "clinical-medical", "sage_teal", "muted_ochre", {"pattern": "copd_scoop", "pef_y": 25.0, "scoop": 0.35, "fvc_w": 72.0, "insp_depth": 25.0}, ["small_airway_disease", "fef25_75"], ["MONDO:0005002"]),
        ("spiro_methacholine_positive", "Positive Methacholine Challenge Acute Bronchoconstriction", "clinical-medical", "terracotta", "sage_teal", {"pattern": "copd_scoop", "pef_y": 40.0, "scoop": 0.60, "fvc_w": 62.0, "insp_depth": 20.0}, ["methacholine", "airway_hyperreactivity"], ["MONDO:0004979"]),
        ("spiro_athlete_supranormal", "Endurance Athlete Supranormal High-FVC Flow-Volume Loop", "signaling-arrows", "sage_teal", "slate_blue", {"pattern": "normal", "pef_y": 22.0, "scoop": -0.05, "fvc_w": 76.0, "insp_depth": 29.0, "show_normal_ghost": False}, ["supranormal_pft", "athlete_lung"], ["GO:0007585"]),
        ("spiro_obesity_low_erv", "Obesity Chest-Wall Loading Mild Restrictive Loop", "clinical-medical", "muted_ochre", "slate_blue", {"pattern": "restrictive", "pef_y": 32.0, "scoop": 0.0, "fvc_w": 52.0, "insp_depth": 20.0}, ["obesity_pft", "low_erv"], ["HP:0002091"]),
        ("spiro_submaximal_effort", "Submaximal Expiratory Effort Rounded Low-Peak Loop", "signaling-arrows", "lab_graphite", "muted_ochre", {"pattern": "copd_scoop", "pef_y": 54.0, "scoop": 0.15, "fvc_w": 60.0, "insp_depth": 18.0}, ["spirometry_qc", "effort"], ["GO:0007585"]),
        ("spiro_bronchiolitis_oblit", "Bronchiolitis Obliterans Severe Non-Reversible Scooped Loop", "clinical-medical", "dusty_plum", "terracotta", {"pattern": "copd_scoop", "pef_y": 52.0, "scoop": 1.15, "fvc_w": 48.0, "insp_depth": 17.0}, ["bos", "lung_transplant", "obstruction"], ["MONDO:0019180"]),
        ("spiro_asthma_severe_bd", "Severe Asthma Marked Post-Albuterol Expiratory Recovery", "clinical-medical", "sage_teal", "muted_ochre", {"pattern": "asthma_bd", "pef_y": 48.0, "scoop": 0.85, "fvc_w": 60.0, "insp_depth": 19.0}, ["albuterol_response", "asthma"], ["MONDO:0004979"]),
        ("spiro_cf_obstructive_loop", "Cystic Fibrosis Progressive Obstructive Flow-Volume Loop", "clinical-medical", "muted_ochre", "dusty_plum", {"pattern": "copd_scoop", "pef_y": 45.0, "scoop": 0.90, "fvc_w": 54.0, "insp_depth": 18.0}, ["cf_pft", "fev1_decline"], ["MONDO:0009061"]),
    ]),

    ("mechanical_ventilator", "Mechanical Ventilation Circuits & Modes", [
        ("vent_vc_cmv_square", "Volume-Control Mechanical Ventilation Square-Flow Circuit", "clinical-medical", "slate_blue", "sage_teal", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 5.0, "lung_inflate": 1.0}, ["mechanical_ventilation", "vc_cmv", "icu"], ["MONDO:0004967"]),
        ("vent_pc_cmv_decel", "Pressure-Control Ventilation Decelerating Flow Waveform", "clinical-medical", "sage_teal", "slate_blue", {"vent_mode": "pc_cmv", "wave_type": "decel", "peep_h": 6.0, "lung_inflate": 1.05}, ["pc_cmv", "decelerating_flow"], ["MONDO:0004967"]),
        ("vent_ards_low_vt", "ARDS Lung-Protective Low-Tidal-Volume Ventilation", "clinical-medical", "slate_blue", "dusty_plum", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 12.0, "lung_inflate": 0.78}, ["ardsnet", "low_tidal_volume", "peep"], ["MONDO:0004967"]),
        ("vent_high_peep_recruit", "High-PEEP Alveolar Recruitment Mechanical Ventilation", "clinical-medical", "sage_teal", "terracotta", {"vent_mode": "peep", "wave_type": "decel", "peep_h": 16.0, "lung_inflate": 1.15}, ["high_peep", "recruitment"], ["MONDO:0004967"]),
        ("vent_aprv_biphasic", "Airway Pressure Release Ventilation Biphasic Open-Lung Mode", "clinical-medical", "dusty_plum", "sage_teal", {"vent_mode": "pc_cmv", "wave_type": "biphasic", "peep_h": 8.0, "lung_inflate": 1.18}, ["aprv", "biphasic_ventilation"], ["MONDO:0004967"]),
        ("vent_psv_spontaneous", "Pressure Support Ventilation Spontaneous Weaning Mode", "clinical-medical", "sage_teal", "muted_ochre", {"vent_mode": "vc_cmv", "wave_type": "sine", "peep_h": 5.0, "lung_inflate": 0.95}, ["psv", "weaning", "sbt"], ["GO:0007585"]),
        ("vent_niv_bipap_mask", "Non-Invasive Bi-Level Positive Airway Pressure Mask Circuit", "clinical-medical", "slate_blue", "sage_teal", {"vent_mode": "niv_mask", "wave_type": "decel", "peep_h": 8.0, "lung_inflate": 1.0}, ["niv", "bipap", "copd_exacerbation"], ["MONDO:0005002"]),
        ("vent_niv_cpap_osa", "Continuous Positive Airway Pressure Mask Circuit", "clinical-medical", "sage_teal", "slate_blue", {"vent_mode": "niv_mask", "wave_type": "square", "peep_h": 10.0, "lung_inflate": 1.08}, ["cpap", "sleep_apnea", "niv"], ["MONDO:0007147"]),
        ("vent_niv_acute_edema", "Acute Cardiogenic Pulmonary Edema NIV Mask Support", "clinical-medical", "terracotta", "slate_blue", {"vent_mode": "niv_mask", "wave_type": "biphasic", "peep_h": 12.0, "lung_inflate": 0.92}, ["niv_edema", "afterload_reduction"], ["HP:0100598"]),
        ("vent_niv_spontaneous", "Spontaneous Triggered Non-Invasive Mask Ventilation", "clinical-medical", "dusty_plum", "sage_teal", {"vent_mode": "niv_mask", "wave_type": "sine", "peep_h": 6.0, "lung_inflate": 0.96}, ["niv_psv", "respiratory_support"], ["GO:0007585"]),
        ("vent_hfov_oscillator", "High-Frequency Oscillatory Ventilation Rapid Sine Wave", "clinical-medical", "dusty_plum", "terracotta", {"vent_mode": "hfov", "wave_type": "sine", "peep_h": 14.0, "lung_inflate": 1.10}, ["hfov", "rescue_ventilation"], ["MONDO:0004967"]),
        ("vent_copd_auto_peep", "COPD Exacerbation Auto-PEEP Dynamic Hyperinflation", "clinical-medical", "muted_ochre", "terracotta", {"vent_mode": "vc_cmv", "wave_type": "decel", "peep_h": 14.0, "lung_inflate": 1.24}, ["auto_peep", "breath_stacking", "copd"], ["MONDO:0005002"]),
        ("vent_stiff_compliance_ards", "Severely Reduced Lung Compliance ARDS Ventilator Circuit", "clinical-medical", "terracotta", "lab_graphite", {"vent_mode": "pc_cmv", "wave_type": "square", "peep_h": 10.0, "lung_inflate": 0.72}, ["low_compliance", "driving_pressure"], ["MONDO:0004967"]),
        ("vent_zero_peep_zpeep", "Zero-PEEP Experimental Atelectrauma Ventilation Model", "clinical-medical", "lab_graphite", "terracotta", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 0.0, "lung_inflate": 0.80}, ["zpeep", "atelectrauma"], ["MONDO:0004967"]),
        ("vent_prvc_dual_control", "Pressure-Regulated Volume Control Dual-Feedback Mode", "clinical-medical", "sage_teal", "dusty_plum", {"vent_mode": "pc_cmv", "wave_type": "decel", "peep_h": 8.0, "lung_inflate": 0.96}, ["prvc", "adaptive_ventilation"], ["MONDO:0004967"]),
        ("vent_simv_synchronized", "Synchronized Intermittent Mandatory Ventilation Circuit", "clinical-medical", "slate_blue", "muted_ochre", {"vent_mode": "vc_cmv", "wave_type": "sine", "peep_h": 7.0, "lung_inflate": 1.02}, ["simv", "icu_ventilator"], ["GO:0007585"]),
        ("vent_inverse_ratio_irv", "Inverse-Ratio Pressure Ventilation Prolonged Inspiratory Hold", "clinical-medical", "dusty_plum", "terracotta", {"vent_mode": "pc_cmv", "wave_type": "biphasic", "peep_h": 10.0, "lung_inflate": 1.12}, ["irv", "mean_airway_pressure"], ["MONDO:0004967"]),
        ("vent_transport_portable", "Compact Emergency Transport Mechanical Ventilator Circuit", "clinical-medical", "slate_blue", "terracotta", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 6.0, "lung_inflate": 0.88}, ["transport_ventilator", "emergency"], ["GO:0007585"]),
        ("vent_anesthesia_or_bellows", "Operating Room Anesthesia Mechanical Ventilator Circuit", "clinical-medical", "sage_teal", "lab_graphite", {"vent_mode": "vc_cmv", "wave_type": "decel", "peep_h": 4.0, "lung_inflate": 0.92}, ["anesthesia_ventilator", "or"], ["GO:0007585"]),
        ("vent_pediatric_low_vol", "Pediatric Low-Dead-Space Pressure-Control Ventilator", "clinical-medical", "slate_blue", "sage_teal", {"vent_mode": "pc_cmv", "wave_type": "decel", "peep_h": 5.0, "lung_inflate": 0.76}, ["pediatric_ventilation", "picu"], ["GO:0007585"]),
        ("vent_prone_ards_circuit", "Prone-Positioning ARDS Mechanical Ventilation Recruitment", "clinical-medical", "sage_teal", "terracotta", {"vent_mode": "prone", "wave_type": "biphasic", "peep_h": 14.0, "lung_inflate": 1.06}, ["proning", "ards_ventilation"], ["MONDO:0004967"]),
        ("vent_hypercapnia_permissive", "Permissive Hypercapnia Ultra-Protective Ventilation", "clinical-medical", "muted_ochre", "slate_blue", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 11.0, "lung_inflate": 0.74}, ["permissive_hypercapnia", "ards"], ["MONDO:0004967"]),
        ("vent_niv_neuromusc_nocturnal", "Nocturnal Non-Invasive Mask Support for Neuromuscular Weakness", "clinical-medical", "slate_blue", "dusty_plum", {"vent_mode": "niv_mask", "wave_type": "decel", "peep_h": 4.0, "lung_inflate": 0.84}, ["nocturnal_niv", "als_support"], ["HP:0002091"]),
        ("vent_tracheostomy_chronic", "Chronic Tracheostomy Long-Term Ventilator Circuit", "clinical-medical", "lab_graphite", "sage_teal", {"vent_mode": "vc_cmv", "wave_type": "sine", "peep_h": 6.0, "lung_inflate": 0.90}, ["tracheostomy", "home_ventilation"], ["GO:0007585"]),
        ("vent_high_resistance_asthma", "Status Asthmaticus High-Resistance Low-Rate Ventilation", "clinical-medical", "terracotta", "muted_ochre", {"vent_mode": "vc_cmv", "wave_type": "square", "peep_h": 3.0, "lung_inflate": 1.22}, ["asthma_ventilation", "peak_pressure"], ["MONDO:0004979"]),
    ]),

    ("ecmo_oxygenator", "ECMO & Extracorporeal Gas-Exchange Circuits", [
        ("ecmo_vv_respiratory", "Veno-Venous VV-ECMO Extracorporeal Membrane Oxygenator", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "vv", "n_fibers": 6, "sweep_arrows": True, "heat_exch": True}, ["vv_ecmo", "ards", "oxygenator"], ["MONDO:0004967"]),
        ("ecmo_va_cardiopulmonary", "Veno-Arterial VA-ECMO Cardiopulmonary Support Circuit", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "va", "n_fibers": 6, "sweep_arrows": True, "heat_exch": True}, ["va_ecmo", "cardiogenic_shock"], ["MONDO:0005252"]),
        ("ecmo_vav_hybrid", "Hybrid Veno-Arteriovenous VAV-ECMO Dual-Return Circuit", "clinical-medical", "terracotta", "dusty_plum", {"ecmo_mode": "vav", "n_fibers": 6, "sweep_arrows": True, "heat_exch": True}, ["vav_ecmo", "harlequin_syndrome"], ["MONDO:0004967"]),
        ("ecmo_ecco2r_low_flow", "Low-Flow Extracorporeal CO2 Removal ECCO2R Circuit", "clinical-medical", "sage_teal", "slate_blue", {"ecmo_mode": "ecco2r", "n_fibers": 4, "sweep_arrows": True, "heat_exch": False}, ["ecco2r", "hypercapnia", "copd"], ["MONDO:0005002"]),
        ("ecmo_vv_no_heater", "Compact Transport VV-ECMO Membrane Oxygenator Circuit", "clinical-medical", "terracotta", "sage_teal", {"ecmo_mode": "vv", "n_fibers": 5, "sweep_arrows": True, "heat_exch": False}, ["mobile_ecmo", "transport"], ["MONDO:0004967"]),
        ("ecmo_va_ecpr_arrest", "ECPR Refractory Cardiac Arrest VA-ECMO Resuscitation", "clinical-medical", "terracotta", "muted_ochre", {"ecmo_mode": "va", "n_fibers": 7, "sweep_arrows": True, "heat_exch": False}, ["ecpr", "va_ecmo", "cardiac_arrest"], ["HP:0001695"]),
        ("ecmo_vv_dense_pmp", "High-Surface-Area Polymethylpentene Hollow-Fiber VV-ECMO", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "vv", "n_fibers": 8, "sweep_arrows": True, "heat_exch": True}, ["pmp_oxygenator", "hollow_fiber"], ["MONDO:0004967"]),
        ("ecmo_va_central_postcard", "Post-Cardiotomy Central VA-ECMO Support Circuit", "clinical-medical", "terracotta", "dusty_plum", {"ecmo_mode": "va", "n_fibers": 5, "sweep_arrows": True, "heat_exch": True}, ["central_ecmo", "postcardiotomy"], ["MONDO:0005252"]),
        ("ecmo_va_peripheral_fem", "Peripheral Femoral-Femoral VA-ECMO Support Circuit", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "va", "n_fibers": 4, "sweep_arrows": True, "heat_exch": True}, ["peripheral_va_ecmo", "shock"], ["MONDO:0005252"]),
        ("ecmo_vv_weaning_zero_sweep", "VV-ECMO Sweep-Gas-Off Weaning Readiness Trial", "clinical-medical", "sage_teal", "slate_blue", {"ecmo_mode": "vv", "n_fibers": 6, "sweep_arrows": False, "heat_exch": True}, ["ecmo_weaning", "sweep_off"], ["MONDO:0004967"]),
        ("ecmo_va_weaning_low_flow", "VA-ECMO Low-Flow Bridge-to-Recovery Weaning Circuit", "clinical-medical", "sage_teal", "terracotta", {"ecmo_mode": "va", "n_fibers": 5, "sweep_arrows": False, "heat_exch": True}, ["va_weaning", "myocardial_recovery"], ["MONDO:0005252"]),
        ("ecmo_vav_compact", "Compact VAV-ECMO Differential Hypoxemia Rescue Circuit", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "vav", "n_fibers": 4, "sweep_arrows": True, "heat_exch": False}, ["north_south_syndrome", "vav_ecmo"], ["MONDO:0004967"]),
        ("ecmo_vav_dense_fibers", "High-Capacity VAV-ECMO Dual-Organ Support Circuit", "clinical-medical", "terracotta", "sage_teal", {"ecmo_mode": "vav", "n_fibers": 8, "sweep_arrows": True, "heat_exch": True}, ["vav_ecmo", "multi_organ"], ["MONDO:0004967"]),
        ("ecmo_vv_bridge_transplant", "Ambulatory VV-ECMO Bridge to Lung Transplantation", "clinical-medical", "sage_teal", "terracotta", {"ecmo_mode": "vv", "n_fibers": 7, "sweep_arrows": True, "heat_exch": True}, ["bridge_to_transplant", "awake_ecmo"], ["MONDO:0008345"]),
        ("ecmo_va_bridge_lvad", "VA-ECMO Bridge to Durable Left Ventricular Assist Device", "clinical-medical", "terracotta", "slate_blue", {"ecmo_mode": "va", "n_fibers": 8, "sweep_arrows": True, "heat_exch": True}, ["bridge_to_lvad", "va_ecmo"], ["MONDO:0005252"]),
        ("ecmo_cpb_cardiopulm_bypass", "Cardiopulmonary Bypass Intraoperative Oxygenator Circuit", "clinical-medical", "terracotta", "muted_ochre", {"ecmo_mode": "va", "n_fibers": 6, "sweep_arrows": False, "heat_exch": True}, ["cpb", "cardiac_surgery"], ["MONDO:0005010"]),
        ("ecmo_neonatal_vv_compact", "Neonatal Persistent Pulmonary Hypertension VV-ECMO", "clinical-medical", "sage_teal", "dusty_plum", {"ecmo_mode": "vv", "n_fibers": 4, "sweep_arrows": True, "heat_exch": True}, ["neonatal_ecmo", "pphn"], ["MONDO:0005149"]),
        ("ecmo_oxygenator_clotting", "Oxygenator Membrane Thrombosis Reduced Fiber Patency", "clinical-medical", "muted_ochre", "lab_graphite", {"ecmo_mode": "vv", "n_fibers": 3, "sweep_arrows": True, "heat_exch": True}, ["oxygenator_clot", "ecmo_complication"], ["MONDO:0004967"]),
        ("ecmo_va_pe_massive_rescue", "Massive Pulmonary Embolism VA-ECMO Hemodynamic Rescue", "clinical-medical", "terracotta", "dusty_plum", {"ecmo_mode": "va", "n_fibers": 6, "sweep_arrows": True, "heat_exch": False}, ["massive_pe", "va_ecmo"], ["MONDO:0005279"]),
        ("ecmo_vv_dual_lumen_ij", "Single-Site Dual-Lumen Internal Jugular VV-ECMO", "clinical-medical", "terracotta", "sage_teal", {"ecmo_mode": "double_lumen", "n_fibers": 5, "sweep_arrows": True, "heat_exch": True}, ["dual_lumen_cannula", "vv_ecmo"], ["MONDO:0004967"]),
        ("ecmo_vv_dual_lumen_wean", "Dual-Lumen VV-ECMO Zero-Sweep Decannulation Trial", "clinical-medical", "sage_teal", "slate_blue", {"ecmo_mode": "double_lumen", "n_fibers": 5, "sweep_arrows": False, "heat_exch": False}, ["decannulation", "vv_ecmo"], ["MONDO:0004967"]),
        ("ecmo_va_myocarditis_fulminant", "Fulminant Myocarditis Mechanical VA-ECMO Bridge", "clinical-medical", "terracotta", "dusty_plum", {"ecmo_mode": "va", "n_fibers": 7, "sweep_arrows": True, "heat_exch": True}, ["fulminant_myocarditis", "va_ecmo"], ["MONDO:0004496"]),
        ("ecmo_ecco2r_heated", "Heated Low-Flow ECCO2R Ultra-Protective ARDS Adjunct", "clinical-medical", "sage_teal", "muted_ochre", {"ecmo_mode": "ecco2r", "n_fibers": 3, "sweep_arrows": True, "heat_exch": True}, ["ecco2r", "ards_adjunct"], ["MONDO:0004967"]),
        ("ecmo_vav_sweep_trial", "VAV-ECMO Transitioning to VA-Only Sweep-Off Evaluation", "clinical-medical", "dusty_plum", "slate_blue", {"ecmo_mode": "vav", "n_fibers": 5, "sweep_arrows": False, "heat_exch": True}, ["vav_deescalation", "ecmo"], ["MONDO:0004967"]),
        ("ecmo_va_hypothermic_rewarm", "Accidental Hypothermia VA-ECMO Active Core Rewarming", "clinical-medical", "slate_blue", "muted_ochre", {"ecmo_mode": "va", "n_fibers": 3, "sweep_arrows": True, "heat_exch": True}, ["ecmo_rewarming", "hypothermia"], ["HP:0002045"]),
    ]),

    ("pleural_mechanics", "Pleural Space, Diaphragm Mechanics & Pneumothorax", [
        ("pleura_normal_inspiration", "Active Diaphragmatic Inspiration Negative Pleural Pressure", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "inspiration", "diaph_y": 100.0}, ["inspiration", "diaphragm", "pleura"], ["UBERON:0001103"]),
        ("pleura_normal_expiration", "Passive Elastic Recoil Expiration Domed Diaphragm", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "expiration", "diaph_y": 85.0}, ["expiration", "diaphragm_recoil"], ["UBERON:0001103"]),
        ("pleura_forced_inspiration", "Maximal Total Lung Capacity Flattened Diaphragm", "animals-anatomy", "sage_teal", "terracotta", {"mode": "inspiration", "diaph_y": 103.0}, ["tlc", "maximal_inspiration"], ["UBERON:0001103"]),
        ("pleura_forced_expiration", "Forced Residual Volume High Diaphragmatic Excursion", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "expiration", "diaph_y": 82.0}, ["residual_volume", "expiration"], ["UBERON:0001103"]),
        ("pleura_spontaneous_ptx_small", "Small Primary Spontaneous Pneumothorax Apical Air Rim", "clinical-medical", "sage_teal", "terracotta", {"mode": "pneumothorax", "collapse": 0.35, "diaph_y": 93.0}, ["pneumothorax", "pleural_air"], ["MONDO:0005914"]),
        ("pleura_spontaneous_ptx_large", "Large Spontaneous Pneumothorax Complete Right Lung Collapse", "clinical-medical", "sage_teal", "terracotta", {"mode": "pneumothorax", "collapse": 0.72, "diaph_y": 96.0}, ["large_pneumothorax", "lung_collapse"], ["MONDO:0005914"]),
        ("pleura_tension_ptx", "Tension Pneumothorax Contralateral Mediastinal Shift", "clinical-medical", "terracotta", "dusty_plum", {"mode": "tension_ptx", "collapse": 0.75, "shift_x": 9.0, "diaph_y": 99.0}, ["tension_pneumothorax", "obstructive_shock"], ["MONDO:0005914"]),
        ("pleura_tension_ptx_severe", "Life-Threatening Tension Pneumothorax Extreme Shift", "clinical-medical", "terracotta", "muted_ochre", {"mode": "tension_ptx", "collapse": 0.85, "shift_x": 10.0, "diaph_y": 101.0}, ["tension_ptx", "needle_decompression"], ["MONDO:0005914"]),
        ("pleura_effusion_mild", "Small Blunted Costophrenic Angle Pleural Effusion", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "effusion", "effusion_h": 12.0, "diaph_y": 94.0}, ["pleural_effusion", "transudate"], ["HP:0002202"]),
        ("pleura_effusion_moderate", "Moderate Free-Flowing Pleural Effusion Meniscus Sign", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "effusion", "effusion_h": 24.0, "diaph_y": 96.0}, ["pleural_effusion", "meniscus_sign"], ["HP:0002202"]),
        ("pleura_effusion_massive", "Massive Pleural Effusion Compressive Mediastinal Shift", "clinical-medical", "slate_blue", "terracotta", {"mode": "effusion", "effusion_h": 38.0, "shift_x": 6.5, "diaph_y": 100.0}, ["massive_effusion", "thoracentesis"], ["HP:0002202"]),
        ("pleura_empyema_loculated", "Loculated Parapneumonic Empyema Fibrinous Septations", "clinical-medical", "muted_ochre", "terracotta", {"mode": "empyema", "effusion_h": 28.0, "diaph_y": 95.0}, ["empyema", "exudate", "septations"], ["MONDO:0001815"]),
        ("pleura_hemothorax_trauma", "Traumatic Hemothorax Dependent Blood Collection", "clinical-medical", "terracotta", "dusty_plum", {"mode": "effusion", "effusion_h": 30.0, "shift_x": 4.0, "diaph_y": 97.0}, ["hemothorax", "chest_trauma"], ["HP:0012156"]),
        ("pleura_hydropneumothorax", "Hydropneumothorax Combined Air Collapse and Fluid Level", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "effusion", "collapse": 0.45, "effusion_h": 18.0, "diaph_y": 95.0}, ["hydropneumothorax", "air_fluid_level"], ["MONDO:0005914"]),
        ("pleura_chest_tube_ptx", "Intercostal Tube Thoracostomy Evacuating Pneumothorax", "clinical-medical", "sage_teal", "slate_blue", {"mode": "chest_tube", "collapse": 0.40, "diaph_y": 94.0}, ["chest_tube", "water_seal_drain"], ["MONDO:0005914"]),
        ("pleura_chest_tube_effusion", "Tube Thoracostomy Evacuating Pleural Effusion", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "chest_tube", "effusion_h": 20.0, "diaph_y": 94.0}, ["chest_tube", "pleural_drainage"], ["HP:0002202"]),
        ("pleura_chest_tube_reexpanded", "Re-Expanded Lung Following Chest Tube Evacuation", "clinical-medical", "sage_teal", "slate_blue", {"mode": "chest_tube", "collapse": 0.0, "effusion_h": 4.0, "diaph_y": 92.0}, ["lung_reexpansion", "chest_tube"], ["MONDO:0005914"]),
        ("pleura_trapped_lung", "Trapped Lung Non-Expandable Visceral Pleural Peel", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "pneumothorax", "collapse": 0.55, "effusion_h": 14.0, "diaph_y": 94.0}, ["trapped_lung", "fibrothorax"], ["HP:0002202"]),
        ("pleura_chylothorax_milky", "Chylothorax Thoracic Duct Lymphatic Pleural Leak", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "effusion", "effusion_h": 20.0, "shift_x": 3.0, "diaph_y": 95.0}, ["chylothorax", "thoracic_duct"], ["HP:0010310"]),
        ("pleura_hemidiaphragm_paralysis", "Unilateral Phrenic Nerve Hemidiaphragm Elevation", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "expiration", "diaph_y": 83.0, "shift_x": -3.0}, ["phrenic_nerve", "diaphragm_paralysis"], ["HP:0002203"]),
        ("pleura_copd_barrel_flat", "COPD Hyperinflation Chronically Flattened Diaphragm", "clinical-medical", "muted_ochre", "sage_teal", {"mode": "inspiration", "diaph_y": 102.0, "shift_x": 0.0}, ["hyperinflation", "flat_diaphragm"], ["MONDO:0005002"]),
        ("pleura_catamenial_ptx", "Recurrent Right-Sided Secondary Pneumothorax Collapse", "clinical-medical", "dusty_plum", "terracotta", {"mode": "pneumothorax", "collapse": 0.50, "diaph_y": 94.0}, ["secondary_pneumothorax", "pleura"], ["MONDO:0005914"]),
        ("pleura_empyema_large_shift", "Complex Large Empyema Shifting Mediastinum", "clinical-medical", "terracotta", "muted_ochre", {"mode": "empyema", "effusion_h": 35.0, "shift_x": 5.5, "diaph_y": 98.0}, ["empyema", "decortication"], ["MONDO:0001815"]),
        ("pleura_chest_tube_empyema", "Pigtail Catheter Intrapleural Drainage of Empyema", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "chest_tube", "effusion_h": 26.0, "diaph_y": 96.0}, ["pigtail_drain", "empyema"], ["MONDO:0001815"]),
        ("pleura_bilateral_quiet_frc", "Functional Residual Capacity Equilibrium Pleural Cavity", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "none", "diaph_y": 92.0}, ["frc", "transpulmonary_pressure"], ["UBERON:0001103"]),
    ]),

    ("o2_hb_dissociation", "Oxygen-Hemoglobin Dissociation Curve & Bohr Shifts", [
        ("o2hb_normal_sigmoid", "Normal Adult Hemoglobin-A Cooperative Sigmoidal O2 Curve", "signaling-arrows", "terracotta", "slate_blue", {"p50": 27.0, "hill_n": 2.7, "show_normal": False}, ["o2_hb_curve", "p50", "cooperativity"], ["GO:0015671"]),
        ("o2hb_bohr_acidosis_right", "Bohr Effect Acidosis Right-Shift Facilitating Tissue Unloading", "signaling-arrows", "terracotta", "muted_ochre", {"p50": 39.0, "hill_n": 2.7, "shift_dir": "right"}, ["bohr_effect", "acidosis", "right_shift"], ["GO:0015671"]),
        ("o2hb_hypercapnia_right", "Hypercapnia Carbamino-Hb Rightward Dissociation Shift", "signaling-arrows", "terracotta", "dusty_plum", {"p50": 36.0, "hill_n": 2.7, "shift_dir": "right"}, ["hypercapnia", "co2", "right_shift"], ["GO:0015671"]),
        ("o2hb_23bpg_altitude_right", "High-Altitude Elevated 2,3-BPG Right-Shifted O2 Curve", "signaling-arrows", "muted_ochre", "terracotta", {"p50": 42.0, "hill_n": 2.6, "shift_dir": "right"}, ["2_3_bpg", "high_altitude", "right_shift"], ["GO:0015671"]),
        ("o2hb_fever_hyperthermia", "Hyperthermia Elevated Temperature Right-Shifted O2 Curve", "signaling-arrows", "terracotta", "sage_teal", {"p50": 34.0, "hill_n": 2.7, "shift_dir": "right"}, ["fever", "temperature_shift"], ["GO:0015671"]),
        ("o2hb_exercise_muscle_right", "Exercising Muscle Combined Acidosis-Heat Right Shift", "signaling-arrows", "terracotta", "muted_ochre", {"p50": 45.0, "hill_n": 2.6, "shift_dir": "right"}, ["exercise_unloading", "bohr_effect"], ["GO:0015671"]),
        ("o2hb_fetal_hbf_left", "Fetal Hemoglobin HbF High-Affinity Left-Shifted Curve", "proteins-molecules", "sage_teal", "slate_blue", {"p50": 19.0, "hill_n": 2.6, "shift_dir": "left"}, ["fetal_hemoglobin", "hbf", "left_shift"], ["GO:0015671"]),
        ("o2hb_alkalosis_left", "Respiratory Alkalosis Low H+ Left-Shifted O2 Curve", "signaling-arrows", "slate_blue", "sage_teal", {"p50": 21.0, "hill_n": 2.7, "shift_dir": "left"}, ["alkalosis", "left_shift"], ["GO:0015671"]),
        ("o2hb_hypothermia_left", "Hypothermia High O2 Affinity Left-Shifted Curve", "clinical-medical", "slate_blue", "dusty_plum", {"p50": 16.0, "hill_n": 2.8, "shift_dir": "left"}, ["hypothermia", "left_shift"], ["HP:0002045"]),
        ("o2hb_banked_blood_low_bpg", "Stored Banked RBC Low 2,3-BPG Left-Shifted Curve", "clinical-medical", "dusty_plum", "slate_blue", {"p50": 17.5, "hill_n": 2.7, "shift_dir": "left"}, ["transfusion", "low_23bpg"], ["GO:0015671"]),
        ("o2hb_myoglobin_hyperbolic", "Monomeric Myoglobin Hyperbolic High-Affinity O2 Curve", "proteins-molecules", "dusty_plum", "terracotta", {"p50": 5.0, "hill_n": 1.0, "shift_dir": "left"}, ["myoglobin", "hyperbolic", "muscle_o2"], ["GO:0015671"]),
        ("o2hb_co_poisoning_cohb", "Carbon Monoxide Poisoning Left-Shifted Depressed O2 Content", "clinical-medical", "terracotta", "lab_graphite", {"p50": 15.0, "hill_n": 2.2, "y_max_frac": 0.58, "shift_dir": "down"}, ["co_poisoning", "carboxyhemoglobin"], ["MONDO:0005617"]),
        ("o2hb_methemoglobinemia", "Methemoglobinemia Oxidized Fe3+ Left Shift and Low Capacity", "clinical-medical", "dusty_plum", "slate_blue", {"p50": 18.0, "hill_n": 2.1, "y_max_frac": 0.68, "shift_dir": "down"}, ["methemoglobinemia", "fe3_heme"], ["MONDO:0019165"]),
        ("o2hb_severe_anemia_content", "Severe Anemia Normal P50 Reduced Total O2 Content CaO2", "clinical-medical", "slate_blue", "terracotta", {"p50": 27.0, "hill_n": 2.7, "y_max_frac": 0.52, "shift_dir": "down"}, ["anemia", "cao2", "oxygen_content"], ["MONDO:0002280"]),
        ("o2hb_moderate_anemia", "Moderate Anemia Reduced Arterial Oxygen Carrying Capacity", "clinical-medical", "muted_ochre", "terracotta", {"p50": 28.5, "hill_n": 2.7, "y_max_frac": 0.72, "shift_dir": "down"}, ["moderate_anemia", "cao2"], ["MONDO:0002280"]),
        ("o2hb_sickle_hbs_right", "Sickle Cell Hemoglobin HbS Polymerized Right-Shifted Curve", "clinical-medical", "terracotta", "dusty_plum", {"p50": 35.0, "hill_n": 2.4, "y_max_frac": 0.76, "shift_dir": "right"}, ["sickle_cell", "hbs", "p50_increase"], ["MONDO:0011382"]),
        ("o2hb_voxelotor_hbs_left", "HbS Allosteric Stabilizer Restoring Leftward O2 Affinity", "clinical-medical", "sage_teal", "dusty_plum", {"p50": 22.0, "hill_n": 2.6, "y_max_frac": 0.85, "shift_dir": "left"}, ["hbs_stabilizer", "antisickling"], ["MONDO:0011382"]),
        ("o2hb_polycythemia_high_cao2", "Secondary Polycythemia Compensatory High O2 Content", "clinical-medical", "terracotta", "sage_teal", {"p50": 29.0, "hill_n": 2.7, "y_max_frac": 1.0, "shift_dir": "none"}, ["polycythemia", "cao2"], ["HP:0001901"]),
        ("o2hb_haldane_venous_co2", "Haldane Effect Deoxygenated Venous Hemoglobin CO2 Loading", "signaling-arrows", "slate_blue", "terracotta", {"p50": 32.0, "hill_n": 2.7, "shift_dir": "right"}, ["haldane_effect", "venous_blood"], ["GO:0015671"]),
        ("o2hb_steep_cooperativity", "High Hill-Coefficient Tetrameric T-to-R Allosteric Transition", "proteins-molecules", "terracotta", "muted_ochre", {"p50": 27.0, "hill_n": 3.4, "show_normal": True}, ["allostery", "t_to_r_state", "hill_slope"], ["GO:0015671"]),
        ("o2hb_low_cooperativity", "Impaired Subunit Cooperativity Flattened Hill-Slope Curve", "proteins-molecules", "lab_graphite", "dusty_plum", {"p50": 27.0, "hill_n": 1.6, "show_normal": True}, ["hemoglobinopathy", "cooperativity"], ["GO:0015671"]),
        ("o2hb_severe_co_fatal", "Severe 60-Percent Carboxyhemoglobin Critical Content Loss", "clinical-medical", "lab_graphite", "terracotta", {"p50": 13.0, "hill_n": 2.0, "y_max_frac": 0.40, "shift_dir": "down"}, ["severe_co_toxicity", "hyperbaric_o2"], ["MONDO:0005617"]),
        ("o2hb_sepsis_lactic_acidosis", "Sepsis Lactic Acidosis Extreme Rightward Bohr Shift", "clinical-medical", "terracotta", "muted_ochre", {"p50": 48.0, "hill_n": 2.5, "shift_dir": "right"}, ["lactic_acidosis", "sepsis"], ["GO:0015671"]),
        ("o2hb_hyperventilation_alk", "Acute Hyperventilation Respiratory Alkalosis Left Shift", "signaling-arrows", "sage_teal", "slate_blue", {"p50": 23.0, "hill_n": 2.7, "shift_dir": "left"}, ["hyperventilation", "hypocapnia"], ["GO:0015671"]),
        ("o2hb_chronic_anemia_bpg", "Chronic Anemia 2,3-BPG Compensatory Right Shift with Low CaO2", "clinical-medical", "muted_ochre", "dusty_plum", {"p50": 37.0, "hill_n": 2.6, "y_max_frac": 0.62, "shift_dir": "right"}, ["anemia_compensation", "2_3_bpg"], ["MONDO:0002280"]),
    ]),

    ("vq_pulmonary_vascular", "V/Q Matching, Pulmonary Embolism & PAH Remodeling", [
        ("vq_normal_matched", "Normal Matched Alveolar Ventilation-Perfusion Unit V/Q 0.8", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "vq_normal", "v_open": 1.0, "q_open": 1.0}, ["vq_matching", "gas_exchange"], ["GO:0007585"]),
        ("vq_west_zone1_apex", "West Zone 1 Pulmonary Apex High V/Q Low Capillary Flow", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "vq_normal", "v_open": 1.15, "q_open": 0.35}, ["west_zone_1", "high_vq"], ["GO:0007585"]),
        ("vq_west_zone3_base", "West Zone 3 Pulmonary Base Low V/Q High Perfusion", "signaling-arrows", "sage_teal", "terracotta", {"mode": "vq_normal", "v_open": 0.72, "q_open": 1.25}, ["west_zone_3", "low_vq"], ["GO:0007585"]),
        ("vq_physiologic_shunt", "Intrapulmonary Right-to-Left Shunt V/Q Zero Airway Obstruction", "clinical-medical", "sage_teal", "slate_blue", {"mode": "shunt", "v_open": 0.15, "q_open": 1.0}, ["shunt", "refractory_hypoxemia"], ["HP:0012418"]),
        ("vq_shunt_mucus_atelectasis", "Complete Atelectatic Shunt Unoxygenated Venous Admixture", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "shunt", "v_open": 0.05, "q_open": 1.2}, ["venous_admixture", "atelectasis"], ["HP:0100750"]),
        ("vq_alveolar_dead_space", "Alveolar Dead Space V/Q Infinity Perfused-Absent Unit", "clinical-medical", "sage_teal", "terracotta", {"mode": "dead_space", "v_open": 1.0, "q_open": 0.2}, ["dead_space", "vq_infinity"], ["MONDO:0005279"]),
        ("vq_pulmonary_embolism", "Acute Pulmonary Thromboembolism Arterial Occlusion", "clinical-medical", "terracotta", "slate_blue", {"mode": "pe_embolus", "v_open": 1.1, "q_open": 0.35}, ["pulmonary_embolism", "vte", "dead_space"], ["MONDO:0005279"]),
        ("vq_saddle_pe_severe", "Massive Pulmonary Embolism Severe Perfusion Cutoff", "clinical-medical", "terracotta", "dusty_plum", {"mode": "pe_embolus", "v_open": 1.25, "q_open": 0.1}, ["saddle_pe", "rv_strain"], ["MONDO:0005279"]),
        ("vq_hypoxic_vasoconstriction", "Hypoxic Pulmonary Vasoconstriction Euler-Liljestrand Reflex", "signaling-arrows", "slate_blue", "muted_ochre", {"mode": "hpv", "v_open": 0.45, "q_open": 0.45}, ["hpv", "vasoconstriction", "vq_optimization"], ["GO:0003018"]),
        ("vq_hpv_high_altitude", "Global High-Altitude Hypoxic Pulmonary Vasoconstriction", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "hpv", "v_open": 0.70, "q_open": 0.30}, ["altitude_hpv", "pulmonary_pressure"], ["MONDO:0005149"]),
        ("vq_hpv_copd_blunted", "Chronic Hypoxemic COPD Persistent Pulmonary Vasoconstriction", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "hpv", "v_open": 0.30, "q_open": 0.55}, ["copd_ph", "cor_pulmonale"], ["MONDO:0005002"]),
        ("vq_pah_normal_arteriole", "Normal Thin-Walled Compliant Pulmonary Arteriole", "animals-anatomy", "slate_blue", "terracotta", {"mode": "pah_remodel", "wall": 5.5}, ["pulmonary_arteriole", "low_pvr"], ["UBERON:0002012"]),
        ("vq_pah_medial_hypertrophy", "Early Pulmonary Arterial Hypertension Medial Hypertrophy", "clinical-medical", "terracotta", "slate_blue", {"mode": "pah_remodel", "wall": 12.0}, ["pah", "medial_hypertrophy"], ["MONDO:0005149"]),
        ("vq_pah_intimal_fibrosis", "Progressive PAH Concentric Onion-Skin Intimal Proliferation", "clinical-medical", "terracotta", "dusty_plum", {"mode": "pah_remodel", "wall": 17.0}, ["pah", "intimal_fibrosis"], ["MONDO:0005149"]),
        ("vq_pah_plexiform_lesion", "Severe Group-1 PAH Obliterative Plexiform Arteriopathy", "clinical-medical", "dusty_plum", "terracotta", {"mode": "pah_remodel", "wall": 22.0}, ["plexiform_lesion", "bmpr2", "pah"], ["MONDO:0005149"]),
        ("vq_pah_prostacyclin_dilated", "Vasodilator Therapy Prostacyclin-Relaxed Pulmonary Arteriole", "clinical-medical", "sage_teal", "slate_blue", {"mode": "pah_remodel", "wall": 9.0}, ["prostacyclin", "pde5i", "pah_therapy"], ["MONDO:0005149"]),
        ("vq_cteph_chronic_clot", "Chronic Thromboembolic Pulmonary Hypertension Fibrotic Web", "clinical-medical", "lab_graphite", "terracotta", {"mode": "pah_remodel", "wall": 20.0}, ["cteph", "pulmonary_hypertension"], ["MONDO:0019336"]),
        ("vq_inhaled_no_selective", "Inhaled Nitric Oxide Selective Vasodilation in Ventilated Unit", "clinical-medical", "sage_teal", "terracotta", {"mode": "vq_normal", "v_open": 1.2, "q_open": 1.3}, ["inhaled_no", "selective_vasodilation"], ["MONDO:0004967"]),
        ("vq_hepatopulmonary_shunt", "Hepatopulmonary Syndrome Dilated Precapillary Shunt", "clinical-medical", "terracotta", "slate_blue", {"mode": "vq_normal", "v_open": 0.55, "q_open": 1.45}, ["hps", "intrapulmonary_shunt"], ["MONDO:0018162"]),
        ("vq_bronchospasm_low_vq", "Asthma Bronchoconstriction Low-V/Q Hypoxemic Unit", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "vq_normal", "v_open": 0.35, "q_open": 1.05}, ["low_vq", "asthma_hypoxemia"], ["MONDO:0004979"]),
        ("vq_o2_responsive_low_vq", "Supplemental Oxygen Correcting Low-V/Q Alveolar Unit", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "vq_normal", "v_open": 0.50, "q_open": 0.90}, ["oxygen_therapy", "low_vq"], ["GO:0007585"]),
        ("vq_shunt_o2_refractory", "True Shunt Refractory to 100-Percent Inspired Oxygen", "clinical-medical", "terracotta", "slate_blue", {"mode": "shunt", "v_open": 0.30, "q_open": 0.85}, ["refractory_shunt", "ards"], ["MONDO:0004967"]),
        ("vq_air_embolism_deadspace", "Venous Air Embolism Abrupt Alveolar Dead-Space Block", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "dead_space", "v_open": 0.85, "q_open": 0.45}, ["air_embolism", "dead_space"], ["MONDO:0005279"]),
        ("vq_pv_occlusive_pvod", "Pulmonary Veno-Occlusive Disease Venular Obliteration", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "pah_remodel", "wall": 24.5}, ["pvod", "pulmonary_venule"], ["MONDO:0019337"]),
        ("vq_pah_sotatercept_reverse", "Activin-Signaling Inhibitor Reverse Pulmonary Vascular Remodeling", "clinical-medical", "sage_teal", "dusty_plum", {"mode": "pah_remodel", "wall": 14.5}, ["reverse_remodeling", "bmpr2_tgfb"], ["MONDO:0005149"]),
    ]),
]


CATALOG_RENAL: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], List[str], List[str]]]]] = [
    ("whole_kidney_section", "Whole Kidney Coronal Anatomy & Macroscopic Pathology", [
        ("kid_normal_coronal", "Normal Coronal Whole-Kidney Cross-Section Cortex and Medulla", "animals-anatomy", "terracotta", "slate_blue", {"mode": "normal", "n_pyramids": 5, "cortex_thin": 0.0, "pelvis_scale": 1.0}, ["kidney", "cortex", "medulla", "pyramids"], ["UBERON:0002113"]),
        ("kid_6pyramid_variant", "Multi-Pyramid Six-Lobe Renal Medullary Architecture", "animals-anatomy", "terracotta", "sage_teal", {"mode": "normal", "n_pyramids": 6, "cortex_thin": 0.0, "pelvis_scale": 0.95}, ["renal_pyramids", "columns_of_bertin"], ["UBERON:0001225"]),
        ("kid_4pyramid_compact", "Compact Four-Pyramid Renal Parenchymal Cross-Section", "animals-anatomy", "terracotta", "muted_ochre", {"mode": "normal", "n_pyramids": 4, "cortex_thin": 0.0, "pelvis_scale": 1.05}, ["renal_calyx", "renal_pelvis"], ["UBERON:0002113"]),
        ("kid_compensatory_hypertrophy", "Solitary Kidney Compensatory Cortical Hypertrophy", "animals-anatomy", "terracotta", "sage_teal", {"mode": "normal", "n_pyramids": 5, "cortex_thin": -0.25, "pelvis_scale": 0.90}, ["compensatory_hypertrophy", "nephrectomy"], ["UBERON:0002113"]),
        ("kid_ckd_cortical_thinning", "Chronic Kidney Disease Mild Cortical Thinning and Atrophy", "clinical-medical", "terracotta", "lab_graphite", {"mode": "normal", "n_pyramids": 5, "cortex_thin": 0.55, "pelvis_scale": 1.05}, ["ckd", "cortical_thinning"], ["MONDO:0005300"]),
        ("kid_eskd_severe_atrophy", "End-Stage Renal Disease Severe Cortical Atrophy", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "normal", "n_pyramids": 4, "cortex_thin": 1.05, "pelvis_scale": 1.15}, ["eskd", "renal_atrophy", "fibrosis"], ["MONDO:0004375"]),
        ("kid_adpkd_polycystic", "Autosomal Dominant Polycystic Kidney Disease Parenchymal Cysts", "clinical-medical", "terracotta", "slate_blue", {"mode": "pkd", "n_pyramids": 5, "cortex_thin": 0.2, "pelvis_scale": 0.95}, ["adpkd", "pkd1", "renal_cysts"], ["MONDO:0004691"]),
        ("kid_adpkd_advanced", "Advanced Polycystic Kidney Disease Massive Cystic Replacement", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "pkd", "n_pyramids": 4, "cortex_thin": 0.75, "pelvis_scale": 1.0}, ["polycystic_kidney", "eskd"], ["MONDO:0004691"]),
        ("kid_arpkd_infantile", "Autosomal Recessive Polycystic Kidney Disease Medullary Cysts", "clinical-medical", "slate_blue", "sage_teal", {"mode": "pkd", "n_pyramids": 6, "cortex_thin": 0.1, "pelvis_scale": 0.90}, ["arpkd", "pkhd1", "pediatric_renal"], ["MONDO:0019006"]),
        ("kid_hydronephrosis_mild", "Grade-2 Hydronephrosis Mild Renal Pelvis and Calyceal Dilation", "clinical-medical", "terracotta", "muted_ochre", {"mode": "hydronephrosis", "n_pyramids": 5, "cortex_thin": 0.25, "pelvis_scale": 1.28}, ["hydronephrosis", "pelviectasis"], ["HP:0000126"]),
        ("kid_hydronephrosis_severe", "Grade-4 Severe Hydronephrosis Marked Parenchymal Thinning", "clinical-medical", "terracotta", "muted_ochre", {"mode": "hydronephrosis", "n_pyramids": 4, "cortex_thin": 0.95, "pelvis_scale": 1.52}, ["severe_hydronephrosis", "obstruction"], ["HP:0000126"]),
        ("kid_staghorn_calculus", "Struvite Staghorn Renal Calculus Filling Renal Pelvis", "clinical-medical", "terracotta", "lab_graphite", {"mode": "stone", "n_pyramids": 5, "cortex_thin": 0.15, "pelvis_scale": 1.22}, ["staghorn_stone", "nephrolithiasis", "struvite"], ["MONDO:0004784"]),
        ("kid_calcium_oxalate_pelvis", "Renal Pelvic Calcium Oxalate Stone with Mild Dilation", "clinical-medical", "terracotta", "muted_ochre", {"mode": "stone", "n_pyramids": 6, "cortex_thin": 0.0, "pelvis_scale": 1.12}, ["kidney_stone", "calcium_oxalate"], ["MONDO:0004784"]),
        ("kid_obstructive_stone_hydro", "Obstructing Renal Pelvic Calculus with Severe Hydronephrosis", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "stone", "n_pyramids": 4, "cortex_thin": 0.65, "pelvis_scale": 1.42}, ["obstructive_uropathy", "calculus"], ["MONDO:0004784"]),
        ("kid_rcc_clear_cell_mass", "Clear Cell Renal Cell Carcinoma Upper-Pole Cortical Mass", "clinical-medical", "terracotta", "dusty_plum", {"mode": "rcc_mass", "n_pyramids": 5, "cortex_thin": 0.0, "pelvis_scale": 1.0}, ["rcc", "renal_cell_carcinoma", "vhl"], ["MONDO:0005005"]),
        ("kid_rcc_ckd_background", "Renal Cell Carcinoma Arising in Atrophic CKD Kidney", "clinical-medical", "terracotta", "muted_ochre", {"mode": "rcc_mass", "n_pyramids": 4, "cortex_thin": 0.70, "pelvis_scale": 1.1}, ["rcc", "acquired_cystic_ckd"], ["MONDO:0005005"]),
        ("kid_oncocytoma_mass", "Benign Renal Oncocytoma Well-Circumscribed Cortical Nodule", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "rcc_mass", "n_pyramids": 6, "cortex_thin": 0.0, "pelvis_scale": 0.95}, ["oncocytoma", "renal_mass"], ["MONDO:0005005"]),
        ("kid_papillary_necrosis_nsaid", "Analgesic Nephropathy Bilateral Renal Papillary Necrosis", "clinical-medical", "terracotta", "lab_graphite", {"mode": "papillary_necrosis", "n_pyramids": 5, "cortex_thin": 0.30, "pelvis_scale": 1.12}, ["papillary_necrosis", "nsaid", "sickle_cell"], ["HP:0000112"]),
        ("kid_papillary_necrosis_dm", "Diabetic Pyelonephritis Sloughing Medullary Papillae", "clinical-medical", "muted_ochre", "terracotta", {"mode": "papillary_necrosis", "n_pyramids": 6, "cortex_thin": 0.45, "pelvis_scale": 1.25}, ["papillary_necrosis", "diabetes"], ["HP:0000112"]),
        ("kid_diabetic_nephromegaly", "Early Diabetic Hyperfiltration Mild Nephromegaly Kidney", "clinical-medical", "terracotta", "muted_ochre", {"mode": "normal", "n_pyramids": 6, "cortex_thin": -0.20, "pelvis_scale": 0.88}, ["diabetic_nephropathy", "nephromegaly"], ["MONDO:0005016"]),
        ("kid_hypertensive_nephroscl", "Hypertensive Nephrosclerosis Granular Thinned Renal Cortex", "clinical-medical", "slate_blue", "terracotta", {"mode": "normal", "n_pyramids": 5, "cortex_thin": 0.85, "pelvis_scale": 1.0}, ["nephrosclerosis", "hypertension"], ["MONDO:0005300"]),
        ("kid_pyelonephritis_scar", "Chronic Pyelonephritis Cortical Scarring Over Blunted Calyx", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "hydronephrosis", "n_pyramids": 5, "cortex_thin": 0.72, "pelvis_scale": 1.36}, ["pyelonephritis", "reflux_nephropathy"], ["MONDO:0004622"]),
        ("kid_transplant_allograft", "Transplanted Renal Allograft Iliac Fossa Graft Section", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal", "n_pyramids": 5, "cortex_thin": 0.12, "pelvis_scale": 0.92}, ["kidney_transplant", "allograft"], ["UBERON:0002113"]),
        ("kid_medullary_sponge", "Medullary Sponge Kidney Ectatic Papillary Collecting Ducts", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "papillary_necrosis", "n_pyramids": 4, "cortex_thin": 0.0, "pelvis_scale": 1.04}, ["medullary_sponge_kidney", "nephrocalcinosis"], ["MONDO:0018155"]),
        ("kid_wilms_pediatric_mass", "Pediatric Nephroblastoma Cortical Parenchymal Tumor", "clinical-medical", "dusty_plum", "terracotta", {"mode": "rcc_mass", "n_pyramids": 5, "cortex_thin": 0.35, "pelvis_scale": 1.18}, ["nephroblastoma", "pediatric_oncology"], ["MONDO:0006058"]),
    ]),

    ("nephron_complete", "Complete Functional Nephron & Diuretic Site Map", [
        ("neph_juxtamedullary_complete", "Juxtamedullary Long-Loop Complete Functional Nephron", "animals-anatomy", "slate_blue", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "none", "vasa_recta": False}, ["nephron", "juxtamedullary", "loop_of_henle"], ["UBERON:0001285"]),
        ("neph_cortical_short_loop", "Superficial Cortical Short-Loop Functional Nephron", "animals-anatomy", "slate_blue", "sage_teal", {"nephron_type": "cortical", "highlight": "none", "vasa_recta": False}, ["cortical_nephron", "short_loop"], ["UBERON:0001285"]),
        ("neph_juxtamed_vasa_recta", "Juxtamedullary Nephron with Countercurrent Vasa Recta", "animals-anatomy", "slate_blue", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "none", "vasa_recta": True}, ["vasa_recta", "medullary_perfusion"], ["UBERON:0001285"]),
        ("neph_cortical_vasa_recta", "Cortical Nephron with Peritubular Capillary Network", "animals-anatomy", "sage_teal", "terracotta", {"nephron_type": "cortical", "highlight": "none", "vasa_recta": True}, ["peritubular_capillary", "nephron"], ["UBERON:0001285"]),
        ("neph_highlight_glomerulus", "Nephron Filtration Site Highlighted Renal Corpuscle", "animals-anatomy", "slate_blue", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "glom"}, ["glomerulus", "bowman_capsule", "gfr"], ["UBERON:0000074"]),
        ("neph_highlight_pct_reabsorb", "Proximal Convoluted Tubule Bulk Reabsorption Highlight", "animals-anatomy", "slate_blue", "muted_ochre", {"nephron_type": "juxtamedullary", "highlight": "pct"}, ["pct", "bulk_reabsorption", "sglt2"], ["UBERON:0001287"]),
        ("neph_highlight_loop_henle", "Loop of Henle Countercurrent Concentration Segment", "animals-anatomy", "slate_blue", "sage_teal", {"nephron_type": "juxtamedullary", "highlight": "loop"}, ["loop_of_henle", "furosemide_site"], ["UBERON:0001288"]),
        ("neph_highlight_dct_diluting", "Distal Convoluted Tubule Cortical Diluting Segment", "animals-anatomy", "slate_blue", "dusty_plum", {"nephron_type": "juxtamedullary", "highlight": "dct"}, ["dct", "thiazide_site", "ncc"], ["UBERON:0001292"]),
        ("neph_highlight_collecting_duct", "Collecting Duct Final ADH-Aldosterone Urine Concentration", "animals-anatomy", "slate_blue", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "cd"}, ["collecting_duct", "aqp2", "enac"], ["UBERON:0001232"]),
        ("neph_pct_acetazolamide_site", "Carbonic Anhydrase Inhibitor PCT Site of Action", "clinical-medical", "sage_teal", "terracotta", {"nephron_type": "cortical", "highlight": "pct", "pct_amp": 9.5}, ["acetazolamide", "ca_inhibitor", "pct"], ["UBERON:0001287"]),
        ("neph_pct_sglt2_inhibitor", "SGLT2 Inhibitor Gliflozin Proximal Tubule Action Site", "clinical-medical", "muted_ochre", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "pct", "pct_amp": 10.0, "vasa_recta": True}, ["sglt2i", "glycosuria", "tubuloglomerular"], ["UBERON:0001287"]),
        ("neph_tal_loop_diuretic", "Loop Diuretic Furosemide Thick Ascending Limb Site", "clinical-medical", "slate_blue", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "loop", "vasa_recta": True}, ["loop_diuretic", "nkcc2", "tal"], ["UBERON:0001288"]),
        ("neph_dct_thiazide_site", "Thiazide Diuretic Distal Convoluted Tubule NCC Site", "clinical-medical", "dusty_plum", "sage_teal", {"nephron_type": "cortical", "highlight": "dct", "dct_amp": 9.0}, ["thiazide", "ncc", "dct"], ["UBERON:0001292"]),
        ("neph_cd_spironolactone_site", "Potassium-Sparing MRA and ENaC Blocker Collecting Duct Site", "clinical-medical", "sage_teal", "dusty_plum", {"nephron_type": "cortical", "highlight": "cd", "vasa_recta": True}, ["spironolactone", "amiloride", "collecting_duct"], ["UBERON:0001232"]),
        ("neph_cd_tolvaptan_v2r_site", "V2 Receptor Antagonist Collecting Duct Aquaresis Site", "clinical-medical", "slate_blue", "muted_ochre", {"nephron_type": "juxtamedullary", "highlight": "cd", "vasa_recta": True}, ["vaptan", "aqp2", "siadh"], ["UBERON:0001232"]),
        ("neph_atn_ischemic_pct_tal", "Ischemic Acute Tubular Necrosis Vulnerable S3-PCT and TAL", "clinical-medical", "terracotta", "lab_graphite", {"nephron_type": "juxtamedullary", "highlight": "loop", "pct_amp": 4.5, "show_zone_line": True}, ["atn", "aki", "medullary_hypoxia"], ["MONDO:0002492"]),
        ("neph_fanconi_pct_defect", "Fanconi Syndrome Generalized Proximal Tubule Dysfunction", "clinical-medical", "dusty_plum", "terracotta", {"nephron_type": "juxtamedullary", "highlight": "pct", "pct_amp": 5.0, "show_zone_line": False}, ["fanconi_syndrome", "proximal_rta"], ["MONDO:0018156"]),
        ("neph_bartter_tal_defect", "Bartter Syndrome Genetic Thick Ascending Limb Salt Wasting", "clinical-medical", "terracotta", "muted_ochre", {"nephron_type": "cortical", "highlight": "loop", "show_zone_line": False}, ["bartter_syndrome", "nkcc2"], ["MONDO:0018157"]),
        ("neph_gitelman_dct_defect", "Gitelman Syndrome Genetic DCT Hypomagnesemia Salt Loss", "clinical-medical", "muted_ochre", "dusty_plum", {"nephron_type": "juxtamedullary", "highlight": "dct", "dct_amp": 9.5, "vasa_recta": True}, ["gitelman_syndrome", "slc12a3"], ["MONDO:0009972"]),
        ("neph_liddle_cd_enac_gain", "Liddle Syndrome Gain-of-Function ENaC Collecting Duct", "clinical-medical", "terracotta", "slate_blue", {"nephron_type": "juxtamedullary", "highlight": "cd", "show_zone_line": False}, ["liddle_syndrome", "enac", "hypertension"], ["MONDO:0008340"]),
        ("neph_cortical_glom_focus", "Cortical Nephron Glomerular Hyperfiltration Highlight", "clinical-medical", "sage_teal", "terracotta", {"nephron_type": "cortical", "highlight": "glom", "vasa_recta": True}, ["cortical_glomerulus", "gfr"], ["UBERON:0000074"]),
        ("neph_juxta_glom_vasa", "Juxtamedullary Corpuscle with Medullary Vascular Supply", "animals-anatomy", "slate_blue", "muted_ochre", {"nephron_type": "juxtamedullary", "highlight": "glom", "vasa_recta": True}, ["juxtamedullary_corpuscle", "nephron"], ["UBERON:0001285"]),
        ("neph_minimal_schematic", "Clean Unzoned Complete Nephron Schematic Diagram", "animals-anatomy", "sage_teal", "slate_blue", {"nephron_type": "juxtamedullary", "highlight": "none", "show_zone_line": False, "pct_amp": 9.0, "dct_amp": 8.0}, ["nephron_diagram", "renal_tubule"], ["UBERON:0001285"]),
        ("neph_cortical_minimal", "Unzoned Superficial Cortical Nephron Schematic", "animals-anatomy", "slate_blue", "dusty_plum", {"nephron_type": "cortical", "highlight": "none", "show_zone_line": False, "pct_amp": 5.5, "dct_amp": 4.5}, ["superficial_nephron", "cortex"], ["UBERON:0001285"]),
        ("neph_mannitol_osmotic", "Osmotic Diuretic Proximal and Descending Loop Action", "clinical-medical", "muted_ochre", "sage_teal", {"nephron_type": "cortical", "highlight": "pct", "vasa_recta": True, "pct_amp": 8.5}, ["osmotic_diuretic", "mannitol"], ["UBERON:0001285"]),
    ]),

    ("loop_henle_countercurrent", "Loop of Henle Countercurrent Multiplier & Osmolality", [
        ("cc_normal_antidiuresis", "Antidiuresis Maximal Countercurrent Multiplier 1200 mOsm", "signaling-arrows", "slate_blue", "sage_teal", {"gradient_bands": 4, "adh_active": True, "urea_recycle": True, "loop_diuretic": False}, ["countercurrent", "medullary_gradient", "adh"], ["GO:0003094"]),
        ("cc_water_diuresis_no_adh", "Water Diuresis Absent ADH Dilute Hypotonic Urine", "signaling-arrows", "slate_blue", "sage_teal", {"gradient_bands": 4, "adh_active": False, "urea_recycle": False, "loop_diuretic": False}, ["water_diuresis", "dilute_urine"], ["GO:0003094"]),
        ("cc_deep_5band_gradient", "Steep Five-Stratum Inner Medullary Hyperosmolar Gradient", "signaling-arrows", "slate_blue", "dusty_plum", {"gradient_bands": 5, "adh_active": True, "urea_recycle": True}, ["hyperosmolar_medulla", "urine_concentration"], ["GO:0003094"]),
        ("cc_shallow_3band_washout", "Partial Medullary Washout Three-Stratum Osmotic Gradient", "clinical-medical", "lab_graphite", "slate_blue", {"gradient_bands": 3, "adh_active": True, "urea_recycle": False}, ["medullary_washout", "isosthenuria"], ["GO:0003094"]),
        ("cc_loop_diuretic_block", "Loop Diuretic Furosemide Abolishing Countercurrent Multiplier", "clinical-medical", "terracotta", "slate_blue", {"gradient_bands": 4, "adh_active": True, "loop_diuretic": True, "urea_recycle": False}, ["furosemide", "loop_diuretic", "nkcc2_block"], ["GO:0003094"]),
        ("cc_loop_diuretic_washout", "Chronic Loop Diuretic Blunted Three-Band Medullary Gradient", "clinical-medical", "terracotta", "muted_ochre", {"gradient_bands": 3, "adh_active": False, "loop_diuretic": True, "urea_recycle": False}, ["diuretic_washout", "tal_block"], ["GO:0003094"]),
        ("cc_vasa_recta_exchanger", "Countercurrent Multiplier Coupled with Vasa Recta Exchanger", "animals-anatomy", "slate_blue", "terracotta", {"gradient_bands": 4, "adh_active": True, "urea_recycle": True, "vasa_recta": True}, ["vasa_recta", "countercurrent_exchange"], ["UBERON:0001288"]),
        ("cc_vasa_recta_5band", "Deep Juxtamedullary Vasa Recta Preserving 1200 mOsm Gradient", "animals-anatomy", "slate_blue", "sage_teal", {"gradient_bands": 5, "adh_active": True, "urea_recycle": True, "vasa_recta": True}, ["vasa_recta", "medullary_blood_flow"], ["UBERON:0001288"]),
        ("cc_urea_recycling_uta1", "Inner Medullary Collecting Duct UT-A1 Urea Recycling", "signaling-arrows", "muted_ochre", "slate_blue", {"gradient_bands": 5, "adh_active": True, "urea_recycle": True, "vasa_recta": False, "uta_transporter": True}, ["urea_recycling", "ut_a1", "medulla"], ["GO:0003094"]),
        ("cc_low_protein_low_urea", "Low-Protein Diet Impaired Urea Recycling Concentration Defect", "clinical-medical", "lab_graphite", "muted_ochre", {"gradient_bands": 3, "adh_active": True, "urea_recycle": False, "vasa_recta": True}, ["low_urea", "tea_and_toast"], ["GO:0003094"]),
        ("cc_central_diabetes_insip", "Central Diabetes Insipidus ADH Absence Polyuria", "clinical-medical", "slate_blue", "muted_ochre", {"gradient_bands": 3, "adh_active": False, "urea_recycle": False}, ["central_di", "adh_deficiency", "polyuria"], ["MONDO:0004782"]),
        ("cc_nephrogenic_di_lithium", "Nephrogenic Diabetes Insipidus ADH-Resistant Collecting Duct", "clinical-medical", "dusty_plum", "slate_blue", {"gradient_bands": 4, "adh_active": False, "urea_recycle": True}, ["nephrogenic_di", "lithium_nephrotoxicity"], ["MONDO:0015928"]),
        ("cc_siadh_max_concentrate", "SIADH Unregulated ADH Excessive Medullary Water Reabsorption", "clinical-medical", "dusty_plum", "terracotta", {"gradient_bands": 5, "adh_active": True, "urea_recycle": False}, ["siadh", "hyponatremia", "adh"], ["MONDO:0015929"]),
        ("cc_sickle_cell_vasa_occl", "Sickle Cell Medullary Hypoxia Vasa Recta Occlusion Isosthenuria", "clinical-medical", "terracotta", "dusty_plum", {"gradient_bands": 3, "adh_active": False, "loop_diuretic": True, "vasa_recta": True}, ["sickle_nephropathy", "hyposthenuria"], ["MONDO:0011382"]),
        ("cc_hypercalcemia_casr", "Hypercalcemia CaSR Activation Inhibiting TAL NKCC2 and AQP2", "clinical-medical", "muted_ochre", "terracotta", {"gradient_bands": 4, "adh_active": False, "loop_diuretic": True, "urea_recycle": False}, ["hypercalcemia", "casr", "polyuria"], ["HP:0003072"]),
        ("cc_hypokalemia_aqp2_down", "Chronic Hypokalemia Downregulated Medullary Concentration", "clinical-medical", "slate_blue", "dusty_plum", {"gradient_bands": 3, "adh_active": False, "urea_recycle": True, "vasa_recta": False}, ["hypokalemia", "nephrogenic_di"], ["HP:0002900"]),
        ("cc_bartter_genetic_tal", "Bartter Syndrome Congenital Loop Concentration Loss", "clinical-medical", "terracotta", "sage_teal", {"gradient_bands": 4, "adh_active": True, "loop_diuretic": True, "vasa_recta": True}, ["bartter", "polyuria", "tal"], ["MONDO:0018157"]),
        ("cc_single_effect_200mosm", "Single-Effect 200 mOsm Horizontal TAL Gradient Step", "signaling-arrows", "sage_teal", "slate_blue", {"gradient_bands": 3, "adh_active": True, "urea_recycle": True}, ["single_effect", "countercurrent"], ["GO:0003094"]),
        ("cc_dehydration_vasopressin", "Volume Depletion Maximal Vasopressin Water Conservation", "signaling-arrows", "muted_ochre", "terracotta", {"gradient_bands": 5, "adh_active": True, "urea_recycle": False, "vasa_recta": True}, ["dehydration", "water_conservation"], ["GO:0003094"]),
        ("cc_primary_polydipsia", "Primary Polydipsia High-Flow Medullary Gradient Washout", "clinical-medical", "sage_teal", "lab_graphite", {"gradient_bands": 3, "adh_active": False, "urea_recycle": False, "vasa_recta": True}, ["polydipsia", "medullary_washout"], ["GO:0003094"]),
        ("cc_osmotic_diuresis_dm", "Uncontrolled Glycosuria Osmotic Diuresis Loop Washout", "clinical-medical", "muted_ochre", "dusty_plum", {"gradient_bands": 4, "adh_active": False, "urea_recycle": False, "vasa_recta": True}, ["osmotic_diuresis", "dka"], ["MONDO:0005015"]),
        ("cc_post_obstructive_diuresis", "Post-Obstructive Diuresis Transiently Impaired Gradient", "clinical-medical", "slate_blue", "terracotta", {"gradient_bands": 3, "adh_active": True, "loop_diuretic": True, "urea_recycle": True}, ["post_obstructive_diuresis", "tubular_recovery"], ["HP:0000126"]),
        ("cc_desert_mammal_extreme", "Extreme Countercurrent Multiplication 5-Band Urea-Rich Loop", "animals-anatomy", "muted_ochre", "sage_teal", {"gradient_bands": 5, "adh_active": False, "urea_recycle": True, "vasa_recta": True}, ["comparative_renal", "medulla"], ["UBERON:0001288"]),
        ("cc_bumetanide_tal_block", "Bumetanide High-Ceiling TAL Blockade with Urea Retention", "clinical-medical", "terracotta", "sage_teal", {"gradient_bands": 4, "adh_active": True, "loop_diuretic": True, "urea_recycle": True}, ["bumetanide", "tal_inhibition"], ["GO:0003094"]),
        ("cc_sglt2_medullary_o2", "Loop Countercurrent with Vasa Recta and Intact TAL Pump", "signaling-arrows", "sage_teal", "muted_ochre", {"gradient_bands": 4, "adh_active": False, "urea_recycle": True, "vasa_recta": True}, ["medullary_oxygenation", "countercurrent"], ["GO:0003094"]),
    ]),

    ("glomerular_filtration_barrier", "Glomerular Filtration Barrier & Podocytopathies", [
        ("gfb_healthy_trilayer", "Healthy Tri-Layer Glomerular Filtration Barrier", "cells-immune", "sage_teal", "slate_blue", {"mode": "normal", "gbm_h": 9.0, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["glomerular_barrier", "podocyte", "gbm", "slit_diaphragm"], ["CL:0000653"]),
        ("gfb_pedicel_slit_detail", "Dense Interdigitating Podocyte Pedicels and Nephrin Slits", "cells-immune", "sage_teal", "muted_ochre", {"mode": "normal", "gbm_h": 8.0, "n_pedicels": 8, "n_fenestrae": 6, "show_albumin": True}, ["nephrin", "podocin", "slit_diaphragm"], ["CL:0000653"]),
        ("gfb_minimal_change_efface", "Minimal Change Disease Diffuse Podocyte Foot Process Effacement", "clinical-medical", "sage_teal", "terracotta", {"mode": "effacement", "gbm_h": 8.5, "n_fenestrae": 5, "show_albumin": True}, ["minimal_change_disease", "effacement", "nephrotic"], ["MONDO:0019008"]),
        ("gfb_fsgs_podocyte_loss", "Focal Segmental Glomerulosclerosis Podocyte Effacement and Leak", "clinical-medical", "dusty_plum", "terracotta", {"mode": "effacement", "gbm_h": 11.5, "n_fenestrae": 4, "show_albumin": True}, ["fsgs", "podocytopathy", "proteinuria"], ["MONDO:0005560"]),
        ("gfb_membranous_subepith", "Membranous Nephropathy PLA2R Subepithelial Immune Humps", "clinical-medical", "sage_teal", "dusty_plum", {"mode": "subepithelial", "gbm_h": 11.0, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["membranous_nephropathy", "pla2r", "subepithelial"], ["MONDO:0019007"]),
        ("gfb_psgn_subepith_humps", "Post-Streptococcal Glomerulonephritis Subepithelial Humps", "clinical-medical", "terracotta", "dusty_plum", {"mode": "subepithelial", "gbm_h": 9.5, "n_pedicels": 5, "n_fenestrae": 4, "show_albumin": True}, ["psgn", "immune_complex", "nephritic"], ["MONDO:0004623"]),
        ("gfb_lupus_mpgn_subendo", "Lupus Nephritis Class IV Subendothelial Immune Deposits", "clinical-medical", "dusty_plum", "terracotta", {"mode": "subendothelial", "gbm_h": 10.5, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["lupus_nephritis", "wire_loop", "subendothelial"], ["MONDO:0005556"]),
        ("gfb_mpgn_c3_glomerulo", "C3 Glomerulopathy Dense Subendothelial Complement Deposits", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "subendothelial", "gbm_h": 12.5, "n_pedicels": 5, "n_fenestrae": 5, "show_albumin": False}, ["c3g", "mpgn", "complement"], ["MONDO:0019341"]),
        ("gfb_diabetic_thick_gbm", "Diabetic Nephropathy Markedly Thickened Glomerular Basement Membrane", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "gbm_thick", "gbm_h": 16.5, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["diabetic_nephropathy", "gbm_thickening"], ["MONDO:0005016"]),
        ("gfb_alport_gbm_splitting", "Alport Syndrome COL4A5 Basket-Weave GBM Lamination Splitting", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "alport_split", "gbm_h": 14.0, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["alport_syndrome", "col4a5", "gbm_splitting"], ["MONDO:0018965"]),
        ("gfb_thin_basement_memb", "Thin Basement Membrane Nephropathy Attenuated GBM", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal", "gbm_h": 6.0, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["tbmn", "benign_hematuria", "col4a3"], ["MONDO:0007708"]),
        ("gfb_charge_barrier_loss", "Loss of GBM Heparan-Sulfate Polyanionic Charge Barrier", "clinical-medical", "terracotta", "muted_ochre", {"mode": "charge_loss", "gbm_h": 9.0, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["charge_barrier", "albuminuria", "heparan_sulfate"], ["CL:0000653"]),
        ("gfb_preeclampsia_endotheliosis", "Preeclampsia Glomerular Endotheliosis Swollen Fenestrae Loss", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "charge_loss", "gbm_h": 10.0, "n_pedicels": 5, "n_fenestrae": 3, "show_albumin": True}, ["preeclampsia", "endotheliosis", "sflt1"], ["MONDO:0005081"]),
        ("gfb_finnish_congenital_neph", "Congenital Nephrotic Syndrome NPHS1 Nephrin Slit Defect", "clinical-medical", "terracotta", "dusty_plum", {"mode": "effacement", "gbm_h": 7.0, "n_fenestrae": 6, "show_albumin": True}, ["nphs1", "congenital_nephrotic"], ["MONDO:0009725"]),
        ("gfb_size_selectivity_clean", "Size-Selective Sieving Small Solutes Passing Slit Diaphragm", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "normal", "gbm_h": 9.0, "n_pedicels": 5, "n_fenestrae": 4, "show_albumin": False}, ["size_selectivity", "ultrafiltration"], ["GO:0003094"]),
        ("gfb_goodpasture_linear_igg", "Anti-GBM Linear Autoantibody Binding Along Thickened GBM", "clinical-medical", "terracotta", "slate_blue", {"mode": "gbm_thick", "gbm_h": 13.0, "n_pedicels": 5, "n_fenestrae": 4, "show_albumin": False}, ["anti_gbm", "goodpasture", "rpgn"], ["MONDO:0019449"]),
        ("gfb_amyloid_fibril_gbm", "Renal Amyloidosis Subepithelial and Mesangial Fibril Infiltration", "clinical-medical", "muted_ochre", "dusty_plum", {"mode": "subepithelial", "gbm_h": 14.5, "n_pedicels": 5, "n_fenestrae": 5, "show_albumin": True}, ["renal_amyloidosis", "congo_red"], ["MONDO:0019065"]),
        ("gfb_diabetic_early_microalb", "Early Diabetic Glomerulopathy Mildly Thickened GBM Leak", "clinical-medical", "muted_ochre", "terracotta", {"mode": "charge_loss", "gbm_h": 12.5, "n_pedicels": 6, "n_fenestrae": 5, "show_albumin": True}, ["microalbuminuria", "early_dkd"], ["MONDO:0005016"]),
        ("gfb_steroid_remission_mcd", "Steroid-Responsive Remission Restored Podocyte Foot Processes", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal", "gbm_h": 8.5, "n_pedicels": 7, "n_fenestrae": 5, "show_albumin": True}, ["podocyte_recovery", "mcd_remission"], ["CL:0000653"]),
        ("gfb_alport_early_thin_split", "Early Alport Syndrome Focal GBM Attenuation and Lamination", "clinical-medical", "lab_graphite", "terracotta", {"mode": "alport_split", "gbm_h": 10.0, "n_pedicels": 5, "n_fenestrae": 4, "show_albumin": False}, ["alport_early", "col4a4"], ["MONDO:0018965"]),
        ("gfb_hiv_collapsing_fsgs", "Collapsing Glomerulopathy Severe Podocyte Effacement", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "effacement", "gbm_h": 13.5, "n_fenestrae": 3, "show_albumin": True}, ["collapsing_fsgs", "apol1"], ["MONDO:0005560"]),
        ("gfb_tma_endothelial_injury", "Thrombotic Microangiopathy Subendothelial Widening", "clinical-medical", "terracotta", "lab_graphite", {"mode": "subendothelial", "gbm_h": 14.0, "n_pedicels": 6, "n_fenestrae": 3, "show_albumin": True}, ["tma", "hus", "endothelial_injury"], ["MONDO:0019340"]),
        ("gfb_iga_nephropathy_mild", "IgA Nephropathy Focal Subendothelial Extension", "clinical-medical", "terracotta", "muted_ochre", {"mode": "subendothelial", "gbm_h": 9.0, "n_pedicels": 7, "n_fenestrae": 5, "show_albumin": True}, ["iga_nephropathy", "berger_disease"], ["MONDO:0005559"]),
        ("gfb_dense_deposit_ddd", "Dense Deposit Disease Intramembranous Ribbon-Like GBM", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "gbm_thick", "gbm_h": 15.0, "n_pedicels": 4, "n_fenestrae": 4, "show_albumin": True}, ["dense_deposit_disease", "c3_nephritic"], ["MONDO:0019341"]),
        ("gfb_podocyte_actin_intact", "Synaptopodin-Stabilized Podocyte Pedicel Actin Architecture", "cells-immune", "sage_teal", "dusty_plum", {"mode": "normal", "gbm_h": 9.5, "n_pedicels": 4, "n_fenestrae": 6, "show_albumin": True}, ["synaptopodin", "podocyte_actin"], ["CL:0000653"]),
    ]),

    ("jga_apparatus", "Juxtaglomerular Apparatus & Tubuloglomerular Feedback", [
        ("jga_normal_niche", "Canonical Juxtaglomerular Apparatus Macula Densa and JG Cells", "cells-immune", "sage_teal", "slate_blue", {"aff_w": 9.0, "eff_w": 7.0, "renin_release": 1.0, "tgf_active": True, "md_cells": 5}, ["jga", "macula_densa", "renin", "tgf"], ["UBERON:0002303"]),
        ("jga_low_nacl_renin_surge", "Low Distal NaCl Delivery Triggering Maximal Renin Exocytosis", "signaling-arrows", "muted_ochre", "terracotta", {"aff_w": 11.0, "eff_w": 5.5, "renin_release": 1.65, "tgf_active": True, "md_cells": 5}, ["renin_secretion", "macula_densa", "low_nacl"], ["GO:0003098"]),
        ("jga_high_nacl_tgf_constrict", "High Macula Densa NaCl Adenosine-Mediated Afferent Constriction", "signaling-arrows", "slate_blue", "terracotta", {"aff_w": 5.5, "eff_w": 8.0, "renin_release": 0.3, "tgf_active": True, "md_cells": 6}, ["tgf", "adenosine", "afferent_constriction"], ["GO:0003098"]),
        ("jga_sglt2i_tgf_restore", "SGLT2 Inhibitor Restoring Macula Densa TGF in Diabetes", "clinical-medical", "sage_teal", "muted_ochre", {"aff_w": 6.0, "eff_w": 7.5, "renin_release": 0.45, "tgf_active": True, "md_cells": 6}, ["sglt2i", "tgf_restoration", "dkd"], ["MONDO:0005016"]),
        ("jga_diabetic_hyperfilt", "Diabetic Hyperfiltration Blunted TGF Dilated Afferent Arteriole", "clinical-medical", "terracotta", "muted_ochre", {"aff_w": 12.5, "eff_w": 5.0, "renin_release": 0.6, "tgf_active": False, "md_cells": 4}, ["hyperfiltration", "diabetic_jga"], ["MONDO:0005016"]),
        ("jga_renal_artery_stenosis", "Renal Artery Stenosis Baroreceptor-Driven JG Renin Surge", "clinical-medical", "terracotta", "dusty_plum", {"aff_w": 5.5, "eff_w": 5.0, "renin_release": 1.7, "tgf_active": True, "md_cells": 5}, ["renovascular_htn", "ras", "renin"], ["MONDO:0005311"]),
        ("jga_beta1_sympathetic_renin", "Renal Sympathetic Beta-1 Adrenergic Renin Granule Release", "signaling-arrows", "muted_ochre", "slate_blue", {"aff_w": 7.5, "eff_w": 6.5, "renin_release": 1.5, "tgf_active": False, "md_cells": 5}, ["beta1_receptor", "sympathetic_renin"], ["GO:0003098"]),
        ("jga_beta_blocker_suppress", "Beta-Blocker Attenuated Juxtaglomerular Renin Secretion", "clinical-medical", "slate_blue", "sage_teal", {"aff_w": 9.0, "eff_w": 7.5, "renin_release": 0.25, "tgf_active": False, "md_cells": 5}, ["beta_blocker", "renin_suppression"], ["GO:0003098"]),
        ("jga_nsaid_cox2_block", "NSAID COX-2 Prostaglandin Inhibition Constricting Afferent JGA", "clinical-medical", "dusty_plum", "terracotta", {"aff_w": 4.8, "eff_w": 7.5, "renin_release": 0.35, "tgf_active": True, "md_cells": 4}, ["nsaid_aki", "cox2", "prostaglandin"], ["MONDO:0002492"]),
        ("jga_acei_efferent_dilate", "ACE Inhibitor Dilated Efferent Arteriole with Reactive Renin", "clinical-medical", "sage_teal", "terracotta", {"aff_w": 9.5, "eff_w": 11.0, "renin_release": 1.4, "tgf_active": True, "md_cells": 5}, ["ace_inhibitor", "efferent_dilation"], ["GO:0003098"]),
        ("jga_bartter_jg_hyperplasia", "Bartter Syndrome Juxtaglomerular Apparatus Hyperplasia", "clinical-medical", "muted_ochre", "dusty_plum", {"aff_w": 10.5, "eff_w": 6.0, "renin_release": 1.75, "tgf_active": False, "md_cells": 7}, ["bartter_jga", "jg_hyperplasia"], ["MONDO:0018157"]),
        ("jga_loop_diuretic_md_blind", "Furosemide Blocking Macula Densa NKCC2 Stimulating Renin", "clinical-medical", "terracotta", "sage_teal", {"aff_w": 10.0, "eff_w": 6.5, "renin_release": 1.55, "tgf_active": False, "md_cells": 6}, ["furosemide", "macula_densa_nkcc2"], ["GO:0003098"]),
        ("jga_high_salt_suppression", "High-Sodium Intake Suppressed JG Granules and Active TGF", "signaling-arrows", "slate_blue", "lab_graphite", {"aff_w": 7.0, "eff_w": 8.5, "renin_release": 0.2, "tgf_active": True, "md_cells": 5}, ["high_salt", "renin_suppression"], ["GO:0003098"]),
        ("jga_anp_afferent_dilate", "Atrial Natriuretic Peptide Afferent Dilation Suppressing Renin", "signaling-arrows", "sage_teal", "slate_blue", {"aff_w": 12.0, "eff_w": 6.5, "renin_release": 0.25, "tgf_active": False, "md_cells": 5}, ["anp", "natriuresis", "gfr"], ["GO:0003098"]),
        ("jga_lacis_mesangial_bridge", "Extraglomerular Mesangial Lacis Cell Gap-Junction Coupling", "cells-immune", "sage_teal", "dusty_plum", {"aff_w": 8.5, "eff_w": 7.0, "renin_release": 0.85, "tgf_active": True, "md_cells": 7}, ["lacis_cells", "connexin40", "jga"], ["UBERON:0002303"]),
        ("jga_angii_neg_feedback", "Angiotensin II AT1R Short-Loop Negative Feedback on JG Cells", "signaling-arrows", "terracotta", "slate_blue", {"aff_w": 7.5, "eff_w": 5.0, "renin_release": 0.4, "tgf_active": True, "md_cells": 5}, ["angii_feedback", "at1r"], ["GO:0003098"]),
        ("jga_hypovolemia_barorecept", "Hypovolemic Low Stretch Afferent Baroreceptor Renin Activation", "clinical-medical", "terracotta", "muted_ochre", {"aff_w": 6.5, "eff_w": 5.5, "renin_release": 1.6, "tgf_active": False, "md_cells": 4}, ["renal_baroreceptor", "hypovolemia"], ["HP:0011106"]),
        ("jga_myogenic_autoregulation", "Afferent Arteriole Myogenic Stretch Autoregulation JGA", "signaling-arrows", "slate_blue", "terracotta", {"aff_w": 6.0, "eff_w": 7.0, "renin_release": 0.5, "tgf_active": False, "md_cells": 5}, ["myogenic_reflex", "gfr_autoregulation"], ["GO:0003098"]),
        ("jga_nitric_oxide_nnos_md", "Macula Densa nNOS Nitric Oxide Buffering TGF Constriction", "signaling-arrows", "sage_teal", "muted_ochre", {"aff_w": 10.5, "eff_w": 7.5, "renin_release": 0.9, "tgf_active": True, "md_cells": 6}, ["nnos", "macula_densa", "nitric_oxide"], ["GO:0003098"]),
        ("jga_calcineurin_tox_aff", "Calcineurin Inhibitor Acute Afferent Arteriolar Vasospasm", "clinical-medical", "dusty_plum", "terracotta", {"aff_w": 4.5, "eff_w": 7.0, "renin_release": 1.15, "tgf_active": False, "md_cells": 5}, ["cni_nephrotoxicity", "afferent_spasm"], ["MONDO:0002492"]),
        ("jga_reninoma_jg_tumor", "Juxtaglomerular Cell Tumor Reninoma Excessive Renin Granules", "clinical-medical", "muted_ochre", "terracotta", {"aff_w": 11.5, "eff_w": 6.0, "renin_release": 1.8, "tgf_active": False, "md_cells": 4}, ["reninoma", "secondary_hypertension"], ["UBERON:0002303"]),
        ("jga_primary_aldo_suppressed", "Primary Aldosteronism Volume-Suppressed Quiescent JG Cells", "clinical-medical", "slate_blue", "lab_graphite", {"aff_w": 10.0, "eff_w": 8.0, "renin_release": 0.15, "tgf_active": True, "md_cells": 4}, ["conn_syndrome", "low_renin"], ["MONDO:0019009"]),
        ("jga_pge2_ep4_renin", "Macula Densa COX-2 PGE2 Paracrine Renin Stimulation", "signaling-arrows", "muted_ochre", "sage_teal", {"aff_w": 9.8, "eff_w": 6.8, "renin_release": 1.35, "tgf_active": True, "md_cells": 7}, ["pge2", "cox2", "jga"], ["GO:0003098"]),
        ("jga_atp_p2x1_tgf", "Macula Densa ATP-P2X1 Purinergic Afferent Signaling", "signaling-arrows", "dusty_plum", "sage_teal", {"aff_w": 5.8, "eff_w": 7.8, "renin_release": 0.55, "tgf_active": True, "md_cells": 4}, ["purinergic_tgf", "p2x1"], ["GO:0003098"]),
        ("jga_aging_nephrosclerosis", "Hyalinized Afferent Arteriole Blunted JGA Feedback", "clinical-medical", "lab_graphite", "slate_blue", {"aff_w": 6.8, "eff_w": 6.2, "renin_release": 0.65, "tgf_active": False, "md_cells": 3}, ["arteriolosclerosis", "aging_kidney"], ["MONDO:0005300"]),
    ]),

    ("raas_hormonal_loop", "RAAS Endocrine Cascade & Pharmacological Blockade", [
        ("raas_canonical_loop", "Canonical Renin-Angiotensin-Aldosterone Hormonal Loop", "signaling-arrows", "slate_blue", "sage_teal", {"block_step": "none", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["raas", "renin", "angiotensin_ii", "aldosterone"], ["GO:0003081"]),
        ("raas_direct_renin_inhib", "Direct Renin Inhibitor Aliskiren Blockade of RAAS", "clinical-medical", "slate_blue", "sage_teal", {"block_step": "renin", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.0}, ["renin_inhibitor", "aliskiren", "raas"], ["GO:0003081"]),
        ("raas_ace_inhibitor_block", "ACE Inhibitor Blockade Preventing Ang I to Ang II Conversion", "clinical-medical", "slate_blue", "sage_teal", {"block_step": "ace", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["ace_inhibitor", "lisinopril", "raas"], ["GO:0003081"]),
        ("raas_arb_at1r_block", "Angiotensin Receptor Blocker Selective AT1R Inhibition", "clinical-medical", "slate_blue", "dusty_plum", {"block_step": "at1r", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["arb", "losartan", "at1r_blockade"], ["GO:0003081"]),
        ("raas_mra_aldosterone_block", "Mineralocorticoid Receptor Antagonist Aldosterone Blockade", "clinical-medical", "slate_blue", "muted_ochre", {"block_step": "mra", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["mra", "spironolactone", "finerenone"], ["GO:0003081"]),
        ("raas_adh_v2_antagonist", "Vasopressin V2 Antagonist Downstream Water Conservation Block", "clinical-medical", "slate_blue", "sage_teal", {"block_step": "adh", "feedback_neg": True, "node_r": 11.5, "hub_r": 13.0}, ["v2_antagonist", "tolvaptan", "raas"], ["GO:0003081"]),
        ("raas_arni_neprilysin_block", "ARNI Dual AT1R and Neprilysin Natriuretic Peptide Modulation", "clinical-medical", "sage_teal", "dusty_plum", {"block_step": "neprilysin", "alt_axis": True, "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["arni", "neprilysin", "hfref"], ["MONDO:0005252"]),
        ("raas_ace2_ang17_mas_axis", "Counter-Regulatory ACE2 Angiotensin-(1-7) Mas Vasodilatory Axis", "signaling-arrows", "sage_teal", "slate_blue", {"block_step": "none", "alt_axis": True, "feedback_neg": True, "node_r": 11.5, "hub_r": 13.5}, ["ace2", "ang_1_7", "mas_receptor"], ["GO:0003081"]),
        ("raas_hf_maladaptive_feedfwd", "Heart Failure Unchecked Neurohormonal RAAS Overactivation", "clinical-medical", "terracotta", "dusty_plum", {"block_step": "none", "feedback_neg": False, "node_r": 12.2, "hub_r": 15.0}, ["neurohormonal_activation", "heart_failure"], ["MONDO:0005252"]),
        ("raas_renovascular_htn_surge", "Renovascular Hypertension High-Renin Secondary RAAS Surge", "clinical-medical", "terracotta", "muted_ochre", {"block_step": "none", "feedback_neg": False, "node_r": 12.5, "hub_r": 14.2}, ["renovascular_htn", "secondary_htn"], ["MONDO:0005044"]),
        ("raas_primary_aldosteronism", "Primary Hyperaldosteronism Autonomous Adrenal RAAS Bypass", "clinical-medical", "muted_ochre", "slate_blue", {"block_step": "renin", "feedback_neg": False, "node_r": 12.0, "hub_r": 12.0}, ["primary_aldosteronism", "low_renin"], ["MONDO:0019009"]),
        ("raas_acei_plus_ace2_shift", "ACE Inhibition Shifting Substrate Toward ACE2 Ang-(1-7)", "clinical-medical", "sage_teal", "slate_blue", {"block_step": "ace", "alt_axis": True, "feedback_neg": True, "node_r": 11.0, "hub_r": 12.5}, ["acei_ace2", "bradykinin"], ["GO:0003081"]),
        ("raas_arb_plus_at2r_ace2", "ARB Redirecting Free Ang II to Protective AT2R and ACE2", "clinical-medical", "sage_teal", "dusty_plum", {"block_step": "at1r", "alt_axis": True, "feedback_neg": True, "node_r": 11.0, "hub_r": 13.0}, ["arb", "at2r", "vasodilation"], ["GO:0003081"]),
        ("raas_mra_fibrosis_prevent", "Non-Steroidal MRA Preventing Cardiorenal Fibrosis in DKD", "clinical-medical", "sage_teal", "muted_ochre", {"block_step": "mra", "alt_axis": True, "feedback_neg": True, "node_r": 11.2, "hub_r": 12.8}, ["finerenone", "cardiorenal", "dkd"], ["MONDO:0005016"]),
        ("raas_aldosterone_synthase_i", "Aldosterone Synthase CYP11B2 Inhibitor Selective Suppression", "clinical-medical", "dusty_plum", "muted_ochre", {"block_step": "mra", "feedback_neg": False, "node_r": 10.5, "hub_r": 13.5}, ["cyp11b2", "aldosterone_synthase"], ["MONDO:0005044"]),
        ("raas_hepatic_agt_sirna", "Hepatic Angiotensinogen siRNA Silencing Upstream RAAS", "clinical-medical", "dusty_plum", "sage_teal", {"block_step": "renin", "alt_axis": True, "feedback_neg": True, "node_r": 10.5, "hub_r": 11.5}, ["agt_sirna", "zilebesiran_class", "hypertension"], ["MONDO:0005044"]),
        ("raas_cirrhosis_hepatorenal", "Cirrhosis Splanchnic Vasodilation Extreme RAAS-ADH Activation", "clinical-medical", "muted_ochre", "terracotta", {"block_step": "none", "feedback_neg": False, "node_r": 11.0, "hub_r": 15.5}, ["hepatorenal_syndrome", "ascites"], ["MONDO:0005155"]),
        ("raas_shock_compensatory", "Hypovolemic Shock Compensatory RAAS Pressor Maintenance", "clinical-medical", "terracotta", "slate_blue", {"block_step": "none", "feedback_neg": False, "node_r": 10.2, "hub_r": 14.8}, ["shock_compensation", "vasoconstriction"], ["HP:0011106"]),
        ("raas_intrarenal_paracrine", "Local Intrarenal Tubular-Interstitial Autocrine RAAS Loop", "signaling-arrows", "slate_blue", "terracotta", {"block_step": "none", "feedback_neg": True, "node_r": 9.8, "hub_r": 11.8}, ["intrarenal_raas", "paracrine"], ["GO:0003081"]),
        ("raas_high_salt_downreg", "High Dietary Sodium Physiologic RAAS Negative Feedback", "signaling-arrows", "slate_blue", "lab_graphite", {"block_step": "none", "feedback_neg": True, "node_r": 10.2, "hub_r": 10.5}, ["sodium_homeostasis", "negative_feedback"], ["GO:0003081"]),
        ("raas_pregnancy_progesterone", "Gestational Elevated RAAS with Attenuated Pressor Response", "signaling-arrows", "dusty_plum", "sage_teal", {"block_step": "none", "alt_axis": True, "feedback_neg": False, "node_r": 11.8, "hub_r": 12.2}, ["pregnancy_raas", "gestational_physiology"], ["GO:0003081"]),
        ("raas_acei_non_feedback", "ACE Inhibition Breaking Systemic Pressor Amplification", "clinical-medical", "sage_teal", "terracotta", {"block_step": "ace", "feedback_neg": False, "node_r": 12.0, "hub_r": 13.0}, ["acei", "hypertension"], ["MONDO:0005044"]),
        ("raas_arb_non_feedback", "AT1R Blockade in Chronic Heart Failure Afterload Relief", "clinical-medical", "dusty_plum", "terracotta", {"block_step": "at1r", "feedback_neg": False, "node_r": 12.0, "hub_r": 13.0}, ["arb_hf", "afterload"], ["MONDO:0005252"]),
        ("raas_neprilysin_standalone", "Neprilysin Inhibition Preserving ANP and BNP Counter-Axis", "clinical-medical", "sage_teal", "muted_ochre", {"block_step": "neprilysin", "alt_axis": True, "feedback_neg": False, "node_r": 10.8, "hub_r": 12.5}, ["natriuretic_peptides", "neprilysin"], ["GO:0003081"]),
        ("raas_adh_block_no_neg", "Conivaptan V1a-V2 Dual Antagonism in Hypervolemic Hyponatremia", "clinical-medical", "slate_blue", "dusty_plum", {"block_step": "adh", "alt_axis": True, "feedback_neg": False, "node_r": 10.8, "hub_r": 12.2}, ["v1a_v2_antagonist", "hyponatremia"], ["GO:0003081"]),
    ]),

    ("tubular_transporter_prox_tal", "Proximal Tubule & TAL Ion Transporters (SGLT2, NHE3, NKCC2)", [
        ("tr_pct_sglt2_active", "Proximal Tubule SGLT2 Na+-Glucose Symporter and GLUT2 Exit", "receptors-membranes", "slate_blue", "sage_teal", {"segment": "pct_sglt2", "blocked": False, "brush_border": True, "n_ions": 2}, ["sglt2", "slc5a2", "glut2", "pct"], ["GO:0035725"]),
        ("tr_pct_sglt2_inhibited", "SGLT2 Inhibitor Gliflozin Blocking Proximal Glucose Reuptake", "clinical-medical", "slate_blue", "terracotta", {"segment": "pct_sglt2", "blocked": True, "brush_border": True, "n_ions": 3}, ["sglt2i", "empagliflozin_target", "glycosuria"], ["GO:0035725"]),
        ("tr_pct_sglt1_late_s3", "Late Proximal S3 Segment High-Affinity SGLT1 2Na+-Glucose", "receptors-membranes", "slate_blue", "muted_ochre", {"segment": "pct_sglt2", "blocked": False, "brush_border": True, "n_ions": 3}, ["sglt1", "slc5a1", "s3_pct"], ["GO:0035725"]),
        ("tr_pct_nhe3_active", "Proximal Tubule NHE3 Na+/H+ Antiporter Bicarbonate Recovery", "receptors-membranes", "slate_blue", "terracotta", {"segment": "pct_nhe3", "blocked": False, "brush_border": True, "n_ions": 2}, ["nhe3", "slc9a3", "hco3_reabsorption"], ["GO:0035725"]),
        ("tr_pct_nhe3_inhibited", "NHE3 Inhibition Natriuresis and Proximal Bicarbonate Loss", "clinical-medical", "slate_blue", "dusty_plum", {"segment": "pct_nhe3", "blocked": True, "brush_border": True, "n_ions": 3}, ["nhe3_inhibition", "proximal_rta"], ["GO:0035725"]),
        ("tr_pct_napi2a_pth_reg", "Proximal Tubule NaPi-IIa Phosphate Cotransporter", "receptors-membranes", "dusty_plum", "muted_ochre", {"segment": "pct_napi", "blocked": False, "brush_border": True, "n_ions": 4}, ["napi2a", "slc34a1", "phosphate"], ["GO:0035725"]),
        ("tr_pct_napi2a_pth_block", "PTH and FGF23 Downregulation of Proximal NaPi-IIa Phosphaturia", "clinical-medical", "dusty_plum", "terracotta", {"segment": "pct_napi", "blocked": True, "brush_border": True, "n_ions": 4}, ["pth", "fgf23", "phosphaturia"], ["GO:0035725"]),
        ("tr_pct_amino_acid_symp", "Proximal Tubule Apical Na+-Amino Acid Symporter Recovery", "receptors-membranes", "sage_teal", "muted_ochre", {"segment": "pct_sglt2", "blocked": False, "brush_border": True, "n_ions": 4}, ["amino_acid_transport", "pct"], ["GO:0035725"]),
        ("tr_pct_urat1_uric_acid", "Proximal Tubule URAT1 Urate Reabsorption and Uricosuric Target", "receptors-membranes", "muted_ochre", "slate_blue", {"segment": "pct_nhe3", "blocked": False, "brush_border": True, "n_ions": 4}, ["urat1", "uric_acid", "gout"], ["GO:0035725"]),
        ("tr_pct_urat1_probenecid", "Uricosuric Blockade of Proximal URAT1 Excreting Urate", "clinical-medical", "muted_ochre", "terracotta", {"segment": "pct_nhe3", "blocked": True, "brush_border": True, "n_ions": 4}, ["probenecid", "uricosuric"], ["GO:0035725"]),
        ("tr_tal_nkcc2_active", "Thick Ascending Limb NKCC2 Na+/K+/2Cl- Cotransporter and ROMK", "receptors-membranes", "sage_teal", "slate_blue", {"segment": "tal_nkcc2", "blocked": False, "brush_border": False, "n_ions": 3}, ["nkcc2", "slc12a1", "romk", "tal"], ["GO:0035725"]),
        ("tr_tal_nkcc2_furosemide", "Loop Diuretic Furosemide Direct Blockade of TAL NKCC2", "clinical-medical", "sage_teal", "terracotta", {"segment": "tal_nkcc2", "blocked": True, "brush_border": False, "n_ions": 3}, ["furosemide", "nkcc2_inhibitor", "natriuresis"], ["GO:0035725"]),
        ("tr_tal_paracellular_camg", "TAL Lumen-Positive Paracellular Ca2+ and Mg2+ Reabsorption", "receptors-membranes", "sage_teal", "muted_ochre", {"segment": "tal_paracell", "blocked": False, "brush_border": False, "n_ions": 3}, ["claudin16", "claudin19", "paracellular_ca"], ["GO:0035725"]),
        ("tr_tal_paracell_loop_loss", "Loop Diuretic Abolishing Lumen-Positive Ca2+/Mg2+ Reuptake", "clinical-medical", "terracotta", "sage_teal", {"segment": "tal_paracell", "blocked": True, "brush_border": False, "n_ions": 3}, ["hypercalciuria", "hypomagnesemia", "loop_diuretic"], ["GO:0035725"]),
        ("tr_tal_bartter_type1", "Bartter Syndrome Type 1 Loss-of-Function SLC12A1 NKCC2", "clinical-medical", "dusty_plum", "terracotta", {"segment": "tal_nkcc2", "blocked": True, "brush_border": False, "n_ions": 2}, ["bartter_type_1", "slc12a1"], ["MONDO:0018157"]),
        ("tr_tal_bartter_type2_romk", "Bartter Syndrome Type 2 ROMK K+ Recycling Channel Defect", "clinical-medical", "dusty_plum", "muted_ochre", {"segment": "tal_nkcc2", "blocked": False, "brush_border": False, "n_ions": 2}, ["bartter_type_2", "kcnj1", "romk"], ["MONDO:0018157"]),
        ("tr_tal_fhhnc_claudin16", "Familial Hypomagnesemia Hypercalciuria Claudin-16 Defect", "clinical-medical", "muted_ochre", "dusty_plum", {"segment": "tal_paracell", "blocked": True, "brush_border": False, "n_ions": 2}, ["fhhnc", "cldn16", "nephrocalcinosis"], ["MONDO:0009567"]),
        ("tr_pct_diabetic_sglt2_up", "Diabetic Hyperglycemia Upregulated Proximal SGLT2 Reabsorption", "clinical-medical", "muted_ochre", "terracotta", {"segment": "pct_sglt2", "blocked": False, "brush_border": True, "n_ions": 1}, ["diabetic_sglt2", "hyperfiltration"], ["MONDO:0005016"]),
        ("tr_pct_renal_glucosuria", "Familial Renal Glucosuria Benign SLC5A2 Mutation", "clinical-medical", "sage_teal", "slate_blue", {"segment": "pct_sglt2", "blocked": True, "brush_border": True, "n_ions": 1}, ["renal_glucosuria", "slc5a2"], ["MONDO:0009283"]),
        ("tr_pct_angii_nhe3_stim", "Angiotensin II Stimulating Proximal NHE3 Na+ Retention", "signaling-arrows", "terracotta", "muted_ochre", {"segment": "pct_nhe3", "blocked": False, "brush_border": True, "n_ions": 3}, ["angii_nhe3", "sodium_retention"], ["GO:0035725"]),
        ("tr_pct_oat_oct_secretion", "Proximal Tubule Basolateral OAT1/3 Organic Anion Secretion", "receptors-membranes", "dusty_plum", "sage_teal", {"segment": "pct_nhe3", "blocked": False, "brush_border": True, "n_ions": 1}, ["oat1", "oat3", "drug_clearance"], ["GO:0035725"]),
        ("tr_pct_acetazolamide_ca", "Acetazolamide Proximal Carbonic Anhydrase Bicarbonate Block", "clinical-medical", "sage_teal", "terracotta", {"segment": "pct_nhe3", "blocked": True, "brush_border": True, "n_ions": 2}, ["acetazolamide", "bicarbonate_wasting"], ["GO:0035725"]),
        ("tr_tal_vasopressin_nkcc2", "Vasopressin V2 cAMP Phosphorylation Activating TAL NKCC2", "signaling-arrows", "slate_blue", "dusty_plum", {"segment": "tal_nkcc2", "blocked": False, "brush_border": False, "n_ions": 4}, ["adh_nkcc2", "medullary_tonicity"], ["GO:0035725"]),
        ("tr_tal_casr_paracell_block", "Basolateral CaSR Activation Blocking TAL Paracellular Ca2+", "receptors-membranes", "muted_ochre", "slate_blue", {"segment": "tal_paracell", "blocked": True, "brush_border": False, "n_ions": 4}, ["casr", "calcium_homeostasis"], ["GO:0035725"]),
        ("tr_pct_fanconi_sglt_block", "Drug-Induced Fanconi Syndrome Impaired Proximal Cotransport", "clinical-medical", "terracotta", "lab_graphite", {"segment": "pct_sglt2", "blocked": True, "brush_border": True, "n_ions": 4}, ["tenofovir_fanconi", "proximal_tubulopathy"], ["MONDO:0018156"]),
    ]),

    ("tubular_transporter_dct_cd", "DCT & Collecting Duct Transporters (NCC, ENaC, AQP2)", [
        ("cd_aqp2_adh_docked", "Collecting Duct Principal Cell ADH-V2R-cAMP AQP2 Insertion", "receptors-membranes", "slate_blue", "sage_teal", {"mode": "cd_aqp2", "vesicle_docked": True, "blocked": False, "n_vesicles": 3}, ["aqp2", "vasopressin", "v2r", "principal_cell"], ["CL:0005009"]),
        ("cd_aqp2_no_adh_endocyt", "Low-ADH Principal Cell Internalized AQP2 Storage Vesicles", "receptors-membranes", "slate_blue", "sage_teal", {"mode": "cd_aqp2", "vesicle_docked": False, "blocked": False, "n_vesicles": 3}, ["aqp2_endocytosis", "water_diuresis"], ["CL:0005009"]),
        ("cd_aqp2_tolvaptan_block", "Tolvaptan Selective V2R Antagonist Blocking AQP2 Trafficking", "clinical-medical", "slate_blue", "terracotta", {"mode": "v2r_block", "vesicle_docked": False, "blocked": True, "n_vesicles": 3}, ["tolvaptan", "v2r_antagonist", "siadh"], ["CL:0005009"]),
        ("cd_aqp2_lithium_ndi", "Lithium Entry Inhibiting GSK3-Beta and AQP2 Expression", "clinical-medical", "dusty_plum", "terracotta", {"mode": "cd_aqp2", "vesicle_docked": False, "blocked": True, "n_vesicles": 2}, ["lithium_ndi", "aqp2_downregulation"], ["MONDO:0015928"]),
        ("cd_aqp2_siadh_hyperdock", "SIADH Constitutive V2R Signaling Dense AQP2 Insertion", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "cd_aqp2", "vesicle_docked": True, "blocked": False, "n_vesicles": 2}, ["siadh", "water_retention", "aqp2"], ["MONDO:0015929"]),
        ("cd_aqp2_congenital_xndi", "X-Linked Nephrogenic DI AVPR2 Receptor Mutation", "clinical-medical", "terracotta", "dusty_plum", {"mode": "v2r_block", "vesicle_docked": False, "blocked": True, "n_vesicles": 2}, ["avpr2", "congenital_ndi"], ["MONDO:0015928"]),
        ("cd_enac_principal_active", "Collecting Duct Principal Cell ENaC Na+ Uptake and ROMK K+ Secretion", "receptors-membranes", "slate_blue", "muted_ochre", {"mode": "cd_enac", "blocked": False}, ["enac", "romk", "principal_cell"], ["CL:0005009"]),
        ("cd_enac_amiloride_block", "Amiloride Direct Apical ENaC Channel Potassium-Sparing Block", "clinical-medical", "slate_blue", "terracotta", {"mode": "cd_enac", "blocked": True}, ["amiloride", "triamterene", "enac_blocker"], ["CL:0005009"]),
        ("cd_enac_aldosterone_mr", "Aldosterone Mineralocorticoid Receptor Induction of ENaC and ROMK", "signaling-arrows", "muted_ochre", "slate_blue", {"mode": "aldo_mr", "blocked": False}, ["aldosterone", "nr3c2", "sgk1", "enac"], ["CL:0005009"]),
        ("cd_enac_spironolactone", "Spironolactone MRA Blocking Aldosterone-Driven ENaC Activity", "clinical-medical", "sage_teal", "terracotta", {"mode": "aldo_mr", "blocked": True}, ["spironolactone", "eplerenone", "mra"], ["CL:0005009"]),
        ("cd_dct_ncc_active", "Distal Convoluted Tubule Apical NCC Na+/Cl- Cotransporter", "receptors-membranes", "sage_teal", "slate_blue", {"mode": "dct_ncc", "blocked": False}, ["ncc", "slc12a3", "dct"], ["UBERON:0001292"]),
        ("cd_dct_ncc_thiazide", "Thiazide Diuretic Hydrochlorothiazide Blocking DCT NCC", "clinical-medical", "sage_teal", "terracotta", {"mode": "dct_ncc", "blocked": True}, ["thiazide", "chlorthalidone", "ncc_block"], ["UBERON:0001292"]),
        ("cd_dct_trpv5_pth_ca", "Distal Convoluted Tubule PTH-Regulated TRPV5 Ca2+ Reabsorption", "receptors-membranes", "muted_ochre", "sage_teal", {"mode": "dct_trpv5", "blocked": False}, ["trpv5", "calbindin", "calcium_reabsorption"], ["UBERON:0001292"]),
        ("cd_dct_trpv5_inhibited", "Impaired DCT TRPV5 Calcium Transport Hypercalciuria", "clinical-medical", "muted_ochre", "terracotta", {"mode": "dct_trpv5", "blocked": True}, ["trpv5_defect", "hypercalciuria"], ["UBERON:0001292"]),
        ("cd_liddle_nedd4l_defect", "Liddle Syndrome Defective NEDD4-2 Ubiquitination Constitutive ENaC", "clinical-medical", "terracotta", "dusty_plum", {"mode": "aldo_mr", "blocked": False, "n_vesicles": 1}, ["liddle_syndrome", "scnn1b", "nedd4l"], ["MONDO:0008340"]),
        ("cd_gordon_wnk_ncc_gain", "Gordon Syndrome Pseudohypoaldosteronism II WNK-Activated NCC", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "dct_ncc", "blocked": False, "n_vesicles": 1}, ["gordon_syndrome", "wnk4", "hyperkalemia"], ["MONDO:0018158"]),
        ("cd_gitelman_ncc_loss", "Gitelman Syndrome Biallelic SLC12A3 NCC Loss-of-Function", "clinical-medical", "dusty_plum", "terracotta", {"mode": "dct_ncc", "blocked": True, "n_vesicles": 1}, ["gitelman", "hypokalemia", "hypomagnesemia"], ["MONDO:0009972"]),
        ("cd_trimethoprim_enac", "Trimethoprim Amiloride-Like ENaC Blockade Causing Hyperkalemia", "clinical-medical", "muted_ochre", "terracotta", {"mode": "cd_enac", "blocked": True, "n_vesicles": 2}, ["trimethoprim", "drug_hyperkalemia"], ["HP:0002153"]),
        ("cd_aqp2_single_vesicle", "Early cAMP-PKA AQP2 Vesicle Priming Below Apical Pole", "receptors-membranes", "sage_teal", "slate_blue", {"mode": "cd_aqp2", "vesicle_docked": False, "blocked": False, "n_vesicles": 1}, ["aqp2_trafficking", "pka"], ["CL:0005009"]),
        ("cd_aqp2_docked_1ves", "Maximal Apical AQP2 Deployment Depleted Cytosolic Pool", "receptors-membranes", "sage_teal", "dusty_plum", {"mode": "cd_aqp2", "vesicle_docked": True, "blocked": False, "n_vesicles": 1}, ["aqp2_exocytosis", "antidiuresis"], ["CL:0005009"]),
        ("cd_v2r_block_1ves", "Partial V2R Blockade Residual Cytosolic AQP2 Vesicle", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "v2r_block", "vesicle_docked": False, "blocked": True, "n_vesicles": 1}, ["v2r_inhibition", "aquaresis"], ["CL:0005009"]),
        ("cd_aqp2_ddavp_rescue", "Desmopressin V2 Agonist Restoring Apical AQP2 Insertion", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "cd_aqp2", "vesicle_docked": True, "blocked": False, "n_vesicles": 3, "agonist_rescue": True}, ["ddavp", "desmopressin", "central_di"], ["MONDO:0004782"]),
        ("cd_hyperkalemia_bk_flow", "High Distal Flow BK Maxi-K Channel Kaliuresis Principal Cell", "receptors-membranes", "terracotta", "sage_teal", {"mode": "cd_enac", "blocked": False, "n_vesicles": 2}, ["bk_channel", "kaliuresis", "potassium"], ["CL:0005009"]),
        ("cd_same_11beta_hsd2", "Apparent Mineralocorticoid Excess Cortisol Activating MR", "clinical-medical", "terracotta", "muted_ochre", {"mode": "aldo_mr", "blocked": False, "n_vesicles": 3, "hsd2_block": True}, ["hsd11b2", "licorice", "ame"], ["MONDO:0009026"]),
        ("cd_finerenone_mr_block", "Selective Non-Steroidal MRA Blunting Inflammatory ENaC Axis", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "aldo_mr", "blocked": True, "n_vesicles": 2}, ["finerenone", "mr_antagonist"], ["CL:0005009"]),
    ]),

    ("hemodialysis_circuit", "Hemodialysis, CRRT & Vascular Access Circuits", [
        ("hd_standard_ihd_circuit", "Intermittent Hemodialysis Countercurrent Hollow-Fiber Circuit", "clinical-medical", "terracotta", "sage_teal", {"mode": "ihd", "n_fibers": 5, "heparin": True, "ultrafiltrate": True}, ["hemodialysis", "dialyzer", "eskd"], ["MONDO:0004375"]),
        ("hd_av_fistula_circuit", "Hemodialysis via Mature Radiocephalic Arteriovenous Fistula", "clinical-medical", "terracotta", "slate_blue", {"mode": "avf_access", "n_fibers": 5, "heparin": True, "ultrafiltrate": True}, ["av_fistula", "hemodialysis_access"], ["MONDO:0004375"]),
        ("hd_high_flux_dense", "High-Flux Polysulfone Dialyzer Middle-Molecule Clearance", "clinical-medical", "terracotta", "sage_teal", {"mode": "ihd", "n_fibers": 7, "heparin": True, "ultrafiltrate": True}, ["high_flux_hd", "beta2_microglobulin"], ["MONDO:0004375"]),
        ("hd_heparin_free_bleed", "Heparin-Free Saline-Flush Hemodialysis for High Bleeding Risk", "clinical-medical", "terracotta", "slate_blue", {"mode": "ihd", "n_fibers": 5, "heparin": False, "ultrafiltrate": True}, ["heparin_free_hd", "anticoagulation"], ["MONDO:0004375"]),
        ("hd_cvvh_convection", "Continuous Venovenous Hemofiltration CVVH Convective CRRT", "clinical-medical", "slate_blue", "sage_teal", {"mode": "cvvh", "n_fibers": 4, "heparin": True, "ultrafiltrate": True}, ["cvvh", "crrt", "convection", "icu"], ["MONDO:0002492"]),
        ("hd_cvvhd_diffusion", "Continuous Venovenous Hemodialysis CVVHD Diffusive CRRT", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "cvvhd", "n_fibers": 6, "heparin": True, "ultrafiltrate": True}, ["cvvhd", "crrt", "diffusion"], ["MONDO:0002492"]),
        ("hd_cvvhdf_combined", "Continuous Venovenous Hemodiafiltration CVVHDF Combined CRRT", "clinical-medical", "terracotta", "dusty_plum", {"mode": "cvvhdf", "n_fibers": 8, "heparin": True, "ultrafiltrate": True}, ["cvvhdf", "crrt", "aki"], ["MONDO:0002492"]),
        ("hd_citrate_regional_crrt", "Regional Citrate Anticoagulation CRRT Circuit", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "cvvhdf", "n_fibers": 6, "heparin": True, "ultrafiltrate": False}, ["citrate_crrt", "regional_anticoagulation"], ["MONDO:0002492"]),
        ("hd_scuf_ultrafiltration", "Slow Continuous Ultrafiltration SCUF Refractory Congestion", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "cvvh", "n_fibers": 3, "heparin": False, "ultrafiltrate": True}, ["scuf", "fluid_removal", "cardiorenal"], ["MONDO:0005252"]),
        ("hd_sled_hybrid_icu", "Sustained Low-Efficiency Dialysis SLED Hybrid ICU Circuit", "clinical-medical", "slate_blue", "sage_teal", {"mode": "ihd", "n_fibers": 4, "heparin": False, "ultrafiltrate": True}, ["sled", "pirrt", "icu_dialysis"], ["MONDO:0002492"]),
        ("hd_avf_high_flux_hdf", "Online Hemodiafiltration via Arteriovenous Fistula Access", "clinical-medical", "terracotta", "sage_teal", {"mode": "avf_access", "n_fibers": 7, "heparin": True, "ultrafiltrate": True}, ["hdf", "convective_volume", "avf"], ["MONDO:0004375"]),
        ("hd_avf_heparin_free", "Anticoagulation-Free Arteriovenous Fistula Hemodialysis", "clinical-medical", "terracotta", "dusty_plum", {"mode": "avf_access", "n_fibers": 5, "heparin": False, "ultrafiltrate": True}, ["avf", "heparin_free"], ["MONDO:0004375"]),
        ("hd_nocturnal_home_hd", "Slow Nocturnal Home Hemodialysis Gentle Ultrafiltration", "clinical-medical", "sage_teal", "slate_blue", {"mode": "avf_access", "n_fibers": 6, "heparin": True, "ultrafiltrate": False}, ["home_hd", "nocturnal_dialysis"], ["MONDO:0004375"]),
        ("hd_dialyzer_clotting", "Clotted Hollow-Fiber Dialyzer Reduced Patent Fibers", "clinical-medical", "lab_graphite", "terracotta", {"mode": "ihd", "n_fibers": 3, "heparin": False, "ultrafiltrate": False}, ["filter_clotting", "transmembrane_pressure"], ["MONDO:0004375"]),
        ("hd_toxic_ingestion_clear", "Emergent Hemodialysis for Dialyzable Toxin Clearance", "clinical-medical", "terracotta", "muted_ochre", {"mode": "ihd", "n_fibers": 8, "heparin": False, "ultrafiltrate": True}, ["toxicology_hd", "methanol", "lithium"], ["MONDO:0002492"]),
        ("hd_hyperkalemia_low_k_bath", "Emergent Low-Potassium Bath Hemodialysis for Hyperkalemia", "clinical-medical", "muted_ochre", "terracotta", {"mode": "ihd", "n_fibers": 6, "heparin": True, "ultrafiltrate": False}, ["emergent_hd", "hyperkalemia"], ["HP:0002153"]),
        ("hd_pediatric_low_prime", "Pediatric Low-Extracorporeal-Volume Hemodialysis Circuit", "clinical-medical", "sage_teal", "slate_blue", {"mode": "ihd", "n_fibers": 3, "heparin": True, "ultrafiltrate": True}, ["pediatric_hd", "low_prime"], ["MONDO:0004375"]),
        ("hd_plasmapheresis_tpe", "Therapeutic Plasma Exchange Extracorporeal Membrane Filter", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "cvvh", "n_fibers": 4, "heparin": True, "ultrafiltrate": False}, ["plasmapheresis", "tpe", "anti_gbm"], ["MONDO:0019449"]),
        ("hd_avf_low_fiber_peds", "Pediatric AV Fistula Compact Hollow-Fiber Dialysis", "clinical-medical", "slate_blue", "sage_teal", {"mode": "avf_access", "n_fibers": 4, "heparin": True, "ultrafiltrate": True}, ["pediatric_avf", "dialysis"], ["MONDO:0004375"]),
        ("hd_avf_clot_risk", "High-TMP AV Fistula Dialysis Without Anticoagulation", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "avf_access", "n_fibers": 3, "heparin": False, "ultrafiltrate": False}, ["avf_thrombosis", "dialyzer"], ["MONDO:0004375"]),
        ("hd_av_graft_ptfe", "Arteriovenous PTFE Graft High-Flow Hemodialysis Circuit", "clinical-medical", "terracotta", "muted_ochre", {"mode": "avf_access", "n_fibers": 8, "heparin": True, "ultrafiltrate": True}, ["av_graft", "vascular_access"], ["MONDO:0004375"]),
        ("hd_cvvh_heparin_free", "Heparin-Free Pre-Dilution CVVH Circuit in Coagulopathy", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "cvvh", "n_fibers": 6, "heparin": False, "ultrafiltrate": True}, ["predilution_cvvh", "crrt"], ["MONDO:0002492"]),
        ("hd_cvvhd_citrate_no_uf", "Iso-Volumic CVVHD Pure Diffusive Solute Clearance", "clinical-medical", "sage_teal", "slate_blue", {"mode": "cvvhd", "n_fibers": 5, "heparin": True, "ultrafiltrate": False}, ["isovolumic_crrt", "solute_clearance"], ["MONDO:0002492"]),
        ("hd_medium_cutoff_mco", "Medium-Cutoff Expanded Hemodialysis Membrane Circuit", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "ihd", "n_fibers": 7, "heparin": False, "ultrafiltrate": False}, ["mco_membrane", "expanded_hd"], ["MONDO:0004375"]),
        ("hd_avf_no_uf_pure_diff", "Dry-Weight Achieved AVF Diffusive Dialysis Maintenance", "clinical-medical", "sage_teal", "terracotta", {"mode": "avf_access", "n_fibers": 6, "heparin": False, "ultrafiltrate": False}, ["dry_weight", "maintenance_hd"], ["MONDO:0004375"]),
    ]),

    ("peritoneal_dialysis", "Peritoneal Dialysis (CAPD, APD) & Mesothelial Exchange", [
        ("pd_capd_inflow_fill", "CAPD Continuous Ambulatory Peritoneal Dialysis Inflow Fill", "clinical-medical", "slate_blue", "sage_teal", {"pd_mode": "capd", "fill_level": 0.45, "bag_pos": "fill"}, ["capd", "peritoneal_dialysis", "tenckhoff"], ["MONDO:0004375"]),
        ("pd_capd_full_dwell", "CAPD Full Peritoneal Cavity Osmotic Equilibration Dwell", "clinical-medical", "slate_blue", "sage_teal", {"pd_mode": "capd", "fill_level": 0.85, "bag_pos": "dwell"}, ["pd_dwell", "osmotic_ultrafiltration"], ["MONDO:0004375"]),
        ("pd_capd_effluent_drain", "CAPD Spent Dialysate Gravity Effluent Drainage Phase", "clinical-medical", "slate_blue", "muted_ochre", {"pd_mode": "capd", "fill_level": 0.30, "bag_pos": "drain"}, ["pd_drain", "effluent", "capd"], ["MONDO:0004375"]),
        ("pd_capd_mid_fill", "CAPD Mid-Infusion Peritoneal Fluid Rising Level", "clinical-medical", "terracotta", "sage_teal", {"pd_mode": "capd", "fill_level": 0.65, "bag_pos": "fill"}, ["capd_exchange", "y_set"], ["MONDO:0004375"]),
        ("pd_capd_mid_drain", "CAPD Mid-Drainage Outflow Through Coiled Tenckhoff Catheter", "clinical-medical", "slate_blue", "terracotta", {"pd_mode": "capd", "fill_level": 0.58, "bag_pos": "drain"}, ["tenckhoff_catheter", "pd_drainage"], ["MONDO:0004375"]),
        ("pd_capd_low_volume_start", "Incremental Low-Volume Urgent-Start CAPD Dwell", "clinical-medical", "sage_teal", "slate_blue", {"pd_mode": "capd", "fill_level": 0.35, "bag_pos": "dwell"}, ["urgent_start_pd", "incremental_pd"], ["MONDO:0004375"]),
        ("pd_capd_high_volume_dwell", "High-Volume 2.5L Peritoneal Dialysis Dwell Clearance", "clinical-medical", "dusty_plum", "sage_teal", {"pd_mode": "capd", "fill_level": 0.92, "bag_pos": "dwell"}, ["pd_adequacy", "kt_v"], ["MONDO:0004375"]),
        ("pd_apd_cycler_fill", "Automated Peritoneal Dialysis Bedside Cycler Nocturnal Fill", "clinical-medical", "slate_blue", "sage_teal", {"pd_mode": "apd", "fill_level": 0.55, "bag_pos": "fill"}, ["apd", "ccpd", "pd_cycler"], ["MONDO:0004375"]),
        ("pd_apd_cycler_dwell", "Automated Peritoneal Dialysis Nocturnal Dwell Cycle", "clinical-medical", "slate_blue", "dusty_plum", {"pd_mode": "apd", "fill_level": 0.82, "bag_pos": "dwell"}, ["apd_dwell", "nocturnal_pd"], ["MONDO:0004375"]),
        ("pd_apd_cycler_drain", "Automated Peritoneal Dialysis Active Cycler Drain Phase", "clinical-medical", "slate_blue", "muted_ochre", {"pd_mode": "apd", "fill_level": 0.32, "bag_pos": "drain"}, ["apd_drain", "pd_cycler"], ["MONDO:0004375"]),
        ("pd_apd_tidal_pd", "Tidal Automated Peritoneal Dialysis Partial Reserve Volume", "clinical-medical", "sage_teal", "slate_blue", {"pd_mode": "apd", "fill_level": 0.68, "bag_pos": "drain"}, ["tidal_pd", "drain_pain_relief"], ["MONDO:0004375"]),
        ("pd_apd_nipd_dry_day", "Nocturnal Intermittent PD Low Residual Daytime Volume", "clinical-medical", "sage_teal", "muted_ochre", {"pd_mode": "apd", "fill_level": 0.24, "bag_pos": "dwell"}, ["nipd", "dry_day"], ["MONDO:0004375"]),
        ("pd_apd_high_vol_fill", "APD High-Clearance Rapid Cycling Inflow Phase", "clinical-medical", "terracotta", "sage_teal", {"pd_mode": "apd", "fill_level": 0.78, "bag_pos": "fill"}, ["rapid_cycling_apd", "high_transporter"], ["MONDO:0004375"]),
        ("pd_peritonitis_cloudy", "PD-Associated Peritonitis Cloudy Leukocyte-Rich Effluent", "clinical-medical", "terracotta", "muted_ochre", {"pd_mode": "peritonitis", "fill_level": 0.72, "bag_pos": "drain"}, ["pd_peritonitis", "cloudy_effluent"], ["MONDO:0001164"]),
        ("pd_peritonitis_dwell", "PD Peritonitis Intraperitoneal Antibiotic Dwell Therapy", "clinical-medical", "terracotta", "dusty_plum", {"pd_mode": "peritonitis", "fill_level": 0.62, "bag_pos": "dwell"}, ["ip_antibiotics", "peritonitis"], ["MONDO:0001164"]),
        ("pd_peritonitis_inflow", "PD Peritonitis Lavage Flush Inflow Exchange", "clinical-medical", "terracotta", "sage_teal", {"pd_mode": "peritonitis", "fill_level": 0.44, "bag_pos": "fill"}, ["peritoneal_lavage", "peritonitis"], ["MONDO:0001164"]),
        ("pd_membrane_three_pore", "Peritoneal Membrane Three-Pore Capillary Solute-Water Transport", "receptors-membranes", "slate_blue", "sage_teal", {"pd_mode": "dwell_exchange"}, ["three_pore_model", "aqp1", "peritoneum"], ["UBERON:0002358"]),
        ("pd_membrane_dextrose_uf", "Hypertonic Dextrose Osmotic Crystalloid Ultrafiltration", "receptors-membranes", "muted_ochre", "sage_teal", {"pd_mode": "dwell_exchange", "fill_level": 0.5}, ["dextrose_dialysate", "ultrafiltration"], ["UBERON:0002358"]),
        ("pd_membrane_icodextrin", "Icodextrin Colloid Long-Dwell Peritoneal Ultrafiltration", "receptors-membranes", "dusty_plum", "sage_teal", {"pd_mode": "dwell_exchange", "fill_level": 0.8}, ["icodextrin", "long_dwell"], ["UBERON:0002358"]),
        ("pd_capd_pediatric_low", "Pediatric Small-Volume CAPD Gentle Infusion", "clinical-medical", "sage_teal", "slate_blue", {"pd_mode": "capd", "fill_level": 0.25, "bag_pos": "fill"}, ["pediatric_pd", "capd"], ["MONDO:0004375"]),
        ("pd_capd_icodextrin_day", "CAPD Long Daytime Icodextrin Sustained Dwell Volume", "clinical-medical", "dusty_plum", "muted_ochre", {"pd_mode": "capd", "fill_level": 0.76, "bag_pos": "dwell"}, ["icodextrin_dwell", "capd"], ["MONDO:0004375"]),
        ("pd_capd_complete_drain", "CAPD Near-Complete Empty Peritoneal Cavity Post-Drain", "clinical-medical", "lab_graphite", "muted_ochre", {"pd_mode": "capd", "fill_level": 0.20, "bag_pos": "drain"}, ["empty_cavity", "pd_drain"], ["MONDO:0004375"]),
        ("pd_apd_pediatric_fill", "Pediatric Nocturnal APD Cycler Low-Volume Fill", "clinical-medical", "sage_teal", "dusty_plum", {"pd_mode": "apd", "fill_level": 0.38, "bag_pos": "fill"}, ["pediatric_apd", "cycler"], ["MONDO:0004375"]),
        ("pd_apd_deep_dwell", "APD Deep Full-Capacity Overnight Osmotic Equilibration", "clinical-medical", "dusty_plum", "slate_blue", {"pd_mode": "apd", "fill_level": 0.90, "bag_pos": "dwell"}, ["apd_equilibration", "pet_test"], ["MONDO:0004375"]),
        ("pd_peritonitis_severe", "Severe Refractory PD Peritonitis High-Volume Turbid Fluid", "clinical-medical", "terracotta", "lab_graphite", {"pd_mode": "peritonitis", "fill_level": 0.86, "bag_pos": "drain"}, ["refractory_peritonitis", "catheter_removal"], ["MONDO:0001164"]),
    ]),

    ("renal_microvasculature_tgf", "Glomerular Tuft Hemodynamics & Starling GFR Control", [
        ("gfr_normal_baseline", "Normal Glomerular Capillary Hemodynamics Balanced Starling GFR", "signaling-arrows", "slate_blue", "sage_teal", {"aff_cal": 1.0, "eff_cal": 0.85, "gfr_scale": 1.0}, ["gfr", "glomerular_tuft", "starling_gfr"], ["GO:0003094"]),
        ("gfr_nsaid_aff_constrict", "NSAID Prostaglandin Blockade Afferent Constriction Falling GFR", "clinical-medical", "slate_blue", "terracotta", {"aff_cal": 0.56, "eff_cal": 0.85, "gfr_scale": 0.55}, ["nsaid_aki", "afferent_constriction", "low_gfr"], ["MONDO:0002492"]),
        ("gfr_acei_eff_dilate", "ACEi or ARB Efferent Arteriolar Dilation Lowering Intraglomerular Pressure", "clinical-medical", "sage_teal", "slate_blue", {"aff_cal": 1.0, "eff_cal": 1.32, "gfr_scale": 0.72}, ["acei_renoprotection", "efferent_dilation"], ["GO:0003094"]),
        ("gfr_angii_eff_constrict", "Moderate Angiotensin II Efferent Constriction Preserving GFR", "signaling-arrows", "terracotta", "muted_ochre", {"aff_cal": 0.95, "eff_cal": 0.56, "gfr_scale": 1.32}, ["angii_efferent", "gfr_preservation"], ["GO:0003094"]),
        ("gfr_diabetic_hyperfilt", "Early Diabetic Glomerular Hyperfiltration Dilated Afferent Arteriole", "clinical-medical", "muted_ochre", "terracotta", {"aff_cal": 1.42, "eff_cal": 0.65, "gfr_scale": 1.55}, ["diabetic_hyperfiltration", "high_pgc"], ["MONDO:0005016"]),
        ("gfr_sglt2i_dip_protect", "SGLT2 Inhibitor Afferent Tone Restoration Blunting Hyperfiltration", "clinical-medical", "sage_teal", "muted_ochre", {"aff_cal": 0.72, "eff_cal": 0.82, "gfr_scale": 0.88}, ["sglt2i_gfr_dip", "renoprotection"], ["MONDO:0005016"]),
        ("gfr_double_whammy_aki", "NSAID plus ACEi Dual Hemodynamic Prerenal GFR Collapse", "clinical-medical", "terracotta", "dusty_plum", {"aff_cal": 0.55, "eff_cal": 1.35, "gfr_scale": 0.42}, ["triple_whammy", "prerenal_aki"], ["MONDO:0002492"]),
        ("gfr_kimmelstiel_wilson", "Diabetic Kimmelstiel-Wilson Nodular Mesangial Glomerulosclerosis", "clinical-medical", "dusty_plum", "muted_ochre", {"aff_cal": 1.25, "eff_cal": 0.68, "gfr_scale": 0.90, "mesangial": True}, ["kimmelstiel_wilson", "nodular_sclerosis"], ["MONDO:0005016"]),
        ("gfr_iga_mesangial_prolif", "IgA Nephropathy Mesangial Hypercellularity and Matrix Expansion", "clinical-medical", "terracotta", "dusty_plum", {"aff_cal": 0.95, "eff_cal": 0.88, "gfr_scale": 0.78, "mesangial": True}, ["iga_nephropathy", "mesangial_expansion"], ["MONDO:0005559"]),
        ("gfr_anp_hyperfiltration", "ANP Combined Afferent Dilation and Efferent Constriction High GFR", "signaling-arrows", "sage_teal", "terracotta", {"aff_cal": 1.35, "eff_cal": 0.60, "gfr_scale": 1.50}, ["anp", "filtration_fraction"], ["GO:0003094"]),
        ("gfr_sympathetic_shock", "Severe Catecholamine Shock Dual Afferent-Efferent Vasoconstriction", "clinical-medical", "terracotta", "lab_graphite", {"aff_cal": 0.58, "eff_cal": 0.58, "gfr_scale": 0.48}, ["septic_shock_aki", "renal_vasoconstriction"], ["MONDO:0002492"]),
        ("gfr_high_protein_meal", "Amino Acid Load Tubuloglomerular Afferent Dilation Reserve GFR", "signaling-arrows", "sage_teal", "slate_blue", {"aff_cal": 1.30, "eff_cal": 0.85, "gfr_scale": 1.35}, ["renal_functional_reserve", "protein_load"], ["GO:0003094"]),
        ("gfr_pregnancy_hyperfilt", "Normal Pregnancy 50-Percent Physiologic GFR Hyperfiltration", "signaling-arrows", "dusty_plum", "sage_teal", {"aff_cal": 1.38, "eff_cal": 0.95, "gfr_scale": 1.42}, ["pregnancy_gfr", "relaxin"], ["GO:0003094"]),
        ("gfr_ureteral_obstruction", "Post-Renal Obstruction Elevated Bowman Pressure Opposing GFR", "clinical-medical", "muted_ochre", "slate_blue", {"aff_cal": 0.82, "eff_cal": 0.85, "gfr_scale": 0.45}, ["postrenal_aki", "bowman_pressure"], ["HP:0000126"]),
        ("gfr_hypoalbuminemia_ff", "Nephrotic Hypoalbuminemia Lowered Oncotic Resistance to GFR", "clinical-medical", "slate_blue", "muted_ochre", {"aff_cal": 1.05, "eff_cal": 0.82, "gfr_scale": 1.25}, ["oncotic_pressure", "starling_gfr"], ["GO:0003094"]),
        ("gfr_cni_tacrolimus_spasm", "Tacrolimus Calcineurin Inhibitor Intense Afferent Constriction", "clinical-medical", "dusty_plum", "terracotta", {"aff_cal": 0.52, "eff_cal": 0.78, "gfr_scale": 0.50}, ["tacrolimus", "cni_toxicity"], ["MONDO:0002492"]),
        ("gfr_ras_bilateral_acei", "Bilateral Renal Artery Stenosis ACEi-Precipitated GFR Drop", "clinical-medical", "terracotta", "lab_graphite", {"aff_cal": 0.62, "eff_cal": 1.38, "gfr_scale": 0.38}, ["bilateral_ras", "acei_aki"], ["MONDO:0005311"]),
        ("gfr_ccb_dihydropyridine", "Dihydropyridine CCB Preferential Afferent Arteriolar Dilation", "clinical-medical", "slate_blue", "sage_teal", {"aff_cal": 1.32, "eff_cal": 0.90, "gfr_scale": 1.20}, ["amlodipine", "afferent_dilation"], ["GO:0003094"]),
        ("gfr_ccb_plus_arb_balance", "Combined CCB and ARB Balanced Glomerular Pressure Control", "clinical-medical", "sage_teal", "dusty_plum", {"aff_cal": 1.22, "eff_cal": 1.26, "gfr_scale": 0.96}, ["ccb_arb_combo", "antihypertensive"], ["MONDO:0005044"]),
        ("gfr_hypertensive_nephrosc", "Malignant Hypertension Hyaline Arteriolosclerosis Mesangial Injury", "clinical-medical", "terracotta", "lab_graphite", {"aff_cal": 0.68, "eff_cal": 0.65, "gfr_scale": 0.58, "mesangial": True}, ["hypertensive_aki", "arteriolosclerosis"], ["MONDO:0005300"]),
        ("gfr_amyloid_mesangial", "Glomerular Amyloidosis Acellular Mesangial Expansion", "clinical-medical", "muted_ochre", "dusty_plum", {"aff_cal": 0.88, "eff_cal": 0.88, "gfr_scale": 0.62, "mesangial": True}, ["glomerular_amyloid", "mesangium"], ["MONDO:0019065"]),
        ("gfr_obesity_hyperfilt", "Obesity-Related Glomerulopathy Compensatory Hyperfiltration", "clinical-medical", "muted_ochre", "terracotta", {"aff_cal": 1.44, "eff_cal": 0.72, "gfr_scale": 1.48, "mesangial": True}, ["obesity_glomerulopathy", "hyperfiltration"], ["MONDO:0005560"]),
        ("gfr_sepsis_eff_dilate", "Hyperdynamic Sepsis Efferent Dilation Reducing Filtration Pressure", "clinical-medical", "slate_blue", "dusty_plum", {"aff_cal": 1.15, "eff_cal": 1.40, "gfr_scale": 0.52}, ["septic_aki", "efferent_dilation"], ["MONDO:0002492"]),
        ("gfr_contrast_vasoconstrict", "Iodinated Contrast-Associated Renal Vasoconstriction", "clinical-medical", "lab_graphite", "terracotta", {"aff_cal": 0.60, "eff_cal": 0.72, "gfr_scale": 0.56}, ["contrast_aki", "medullary_ischemia"], ["MONDO:0002492"]),
        ("gfr_single_nephron_ckd", "Remnant Nephron CKD Adaptive Single-Nephron Hyperfiltration", "clinical-medical", "terracotta", "sage_teal", {"aff_cal": 1.36, "eff_cal": 0.62, "gfr_scale": 1.38, "mesangial": True}, ["brenner_hypothesis", "ckd_progression"], ["MONDO:0005300"]),
    ]),

    ("acid_base_ureteral_tract", "Intercalated Acid-Base Handling & Ureteral Tract Obstruction", [
        ("ab_alpha_intercalated", "Type-A Alpha-Intercalated Cell H+-ATPase Acid Secretion", "cells-immune", "slate_blue", "sage_teal", {"sub": "alpha_ic"}, ["alpha_intercalated", "h_atpase", "ae1", "acid_secretion"], ["CL:0005011"]),
        ("ab_beta_intercalated", "Type-B Beta-Intercalated Cell Pendrin Bicarbonate Secretion", "cells-immune", "sage_teal", "muted_ochre", {"sub": "beta_ic"}, ["beta_intercalated", "pendrin", "alkalosis"], ["CL:0005012"]),
        ("ab_ammoniagenesis_nh4", "Urinary Ammonium NH4+ Titratable Acid Trapping in Collecting Duct", "signaling-arrows", "slate_blue", "muted_ochre", {"sub": "nh4_buffer"}, ["nh4_trapping", "ammoniagenesis", "acid_excretion"], ["CL:0005011"]),
        ("ab_metabolic_acidosis_comp", "Metabolic Acidosis Compensatory Alpha-IC H+ Secretion", "clinical-medical", "terracotta", "sage_teal", {"sub": "nh4_buffer", "upregulated": True}, ["metabolic_acidosis", "renal_compensation"], ["HP:0001942"]),
        ("ab_metabolic_alkalosis_comp", "Metabolic Alkalosis Beta-IC Pendrin HCO3- Excretion", "clinical-medical", "sage_teal", "slate_blue", {"sub": "beta_ic", "upregulated": True}, ["metabolic_alkalosis", "pendrin"], ["HP:0200114"]),
        ("ab_distal_rta_type1", "Distal Renal Tubular Acidosis Type 1 Impaired H+-ATPase", "clinical-medical", "dusty_plum", "terracotta", {"sub": "alpha_ic", "blocked": True}, ["distal_rta", "type_1_rta", "nephrocalcinosis"], ["MONDO:0018159"]),
        ("ab_upj_obstruction_stone", "Ureteropelvic Junction Obstructing Renal Calculus", "clinical-medical", "muted_ochre", "slate_blue", {"sub": "ureter_stone", "stone_y": 38.0, "hydro": 1.35}, ["upj_stone", "nephrolithiasis", "hydronephrosis"], ["MONDO:0004784"]),
        ("ab_proximal_ureter_stone", "Proximal Ureteral Calculus with Upstream Pelvic Dilation", "clinical-medical", "muted_ochre", "terracotta", {"sub": "ureter_stone", "stone_y": 48.0, "hydro": 1.25}, ["proximal_ureter_stone", "renal_colic"], ["MONDO:0004784"]),
        ("ab_mid_ureter_iliac_stone", "Mid-Ureteral Stone Impacted at Iliac Vessel Crossing", "clinical-medical", "slate_blue", "muted_ochre", {"sub": "ureter_stone", "stone_y": 58.0, "hydro": 1.18}, ["mid_ureter_stone", "ureterolithiasis"], ["MONDO:0004784"]),
        ("ab_distal_ureter_stone", "Distal Ureteral Calculus Approaching Bladder Wall", "clinical-medical", "terracotta", "slate_blue", {"sub": "ureter_stone", "stone_y": 68.0, "hydro": 1.15}, ["distal_ureter_stone", "tamsulosin"], ["MONDO:0004784"]),
        ("ab_uvj_impacted_stone", "Ureterovesical Junction Impacted Obstructing Stone", "clinical-medical", "terracotta", "muted_ochre", {"sub": "ureter_stone", "stone_y": 78.0, "hydro": 1.30}, ["uvj_stone", "ureterovesical"], ["MONDO:0004784"]),
        ("ab_uvj_severe_hydro", "Severe Hydroureteronephrosis from Impacted UVJ Calculus", "clinical-medical", "dusty_plum", "terracotta", {"sub": "ureter_stone", "stone_y": 80.0, "hydro": 1.55}, ["hydroureteronephrosis", "obstructive_aki"], ["HP:0000126"]),
        ("ab_upj_massive_hydro", "Congenital UPJ Obstruction Massive Pelvic Dilation", "clinical-medical", "slate_blue", "dusty_plum", {"sub": "ureter_stone", "stone_y": 35.0, "hydro": 1.60}, ["upj_obstruction", "pyeloplasty"], ["HP:0000126"]),
        ("ab_double_j_ureteral_stent", "Double-J Pigtail Ureteral Stent Relieving Obstruction", "clinical-medical", "sage_teal", "slate_blue", {"sub": "double_j", "hydro": 1.05}, ["double_j_stent", "ureteral_stent", "decompression"], ["HP:0000126"]),
        ("ab_double_j_post_hydro", "Double-J Stent Decompressing Dilated Renal Pelvis", "clinical-medical", "sage_teal", "muted_ochre", {"sub": "double_j", "hydro": 1.38}, ["stent_decompression", "hydronephrosis"], ["HP:0000126"]),
        ("ab_double_j_narrow_pelvis", "Double-J Pigtail Stent Post-Ureteroscopy Healing", "clinical-medical", "slate_blue", "sage_teal", {"sub": "double_j", "hydro": 0.90}, ["ureteroscopy", "post_op_stent"], ["MONDO:0004784"]),
        ("ab_calcium_oxalate_mid", "Calcium Oxalate Dihydrate Mid-Ureteral Obstruction", "clinical-medical", "muted_ochre", "dusty_plum", {"sub": "ureter_stone", "stone_y": 54.0, "hydro": 1.42}, ["calcium_oxalate", "hypercalciuria"], ["MONDO:0004784"]),
        ("ab_uric_acid_radiolucent", "Radiolucent Uric Acid Ureteral Calculus in Acidic Urine", "clinical-medical", "terracotta", "sage_teal", {"sub": "ureter_stone", "stone_y": 63.0, "hydro": 1.28}, ["uric_acid_stone", "urine_alkalinization"], ["MONDO:0004784"]),
        ("ab_cystine_stone_tract", "Cystinuria Hexagonal Cystine Ureteral Stone", "clinical-medical", "dusty_plum", "sage_teal", {"sub": "ureter_stone", "stone_y": 44.0, "hydro": 1.48}, ["cystinuria", "slc3a1", "cystine_stone"], ["MONDO:0009062"]),
        ("ab_struvite_urease_stone", "Infection-Associated Struvite Ureteral Calculus", "clinical-medical", "lab_graphite", "muted_ochre", {"sub": "ureter_stone", "stone_y": 51.0, "hydro": 1.52}, ["struvite", "proteus", "urease"], ["MONDO:0004784"]),
        ("ab_obstructing_sepsis_stone", "Obstructing Ureteral Stone with Emergent Urosepsis Risk", "clinical-medical", "terracotta", "lab_graphite", {"sub": "ureter_stone", "stone_y": 73.0, "hydro": 1.45}, ["obstructive_pyelonephritis", "urosepsis"], ["MONDO:0004784"]),
        ("ab_double_j_transplant", "Transplant Ureteroneocystostomy Protective Double-J Stent", "clinical-medical", "dusty_plum", "slate_blue", {"sub": "double_j", "hydro": 1.18}, ["transplant_ureter", "double_j"], ["UBERON:0000056"]),
        ("ab_double_j_retroperit_fib", "Retroperitoneal Fibrosis Stented Ureteral Lumen", "clinical-medical", "lab_graphite", "sage_teal", {"sub": "double_j", "hydro": 1.50}, ["retroperitoneal_fibrosis", "ureteral_stent"], ["MONDO:0019342"]),
        ("ab_mild_proximal_passable", "Small Passable 4mm Proximal Ureteral Calculus", "clinical-medical", "sage_teal", "muted_ochre", {"sub": "ureter_stone", "stone_y": 42.0, "hydro": 0.95}, ["spontaneous_passage", "met"], ["MONDO:0004784"]),
        ("ab_distal_mild_passable", "Small Distal Ureteral Calculus Near Vesical Orifice", "clinical-medical", "slate_blue", "sage_teal", {"sub": "ureter_stone", "stone_y": 74.0, "hydro": 0.92}, ["distal_calculus", "bladder_trigone"], ["MONDO:0004784"]),
    ]),
]

ALL_CATALOG_GROUPS = CATALOG_CARDIOLOGY + CATALOG_PULMONOLOGY + CATALOG_RENAL


# ---------------------------------------------------------------------------
# Subtle Per-Icon Physiological Calibration Signature
# ---------------------------------------------------------------------------
# Strict Multi-Gate Verification & Zstd-11 Writer
# ---------------------------------------------------------------------------

def _count_svg_primitives(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    return sum(1 for el in root.iter() if sk.local_name(el.tag) in sk.PRIMITIVE_TAGS)


def verify_records_strict(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Enforce 100% of FigSmith V3 Shard 07 quality gates before writing output."""
    assert len(ARCHETYPE_RENDERERS) >= 36, f"Need >=36 archetypes, got {len(ARCHETYPE_RENDERERS)}"
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    pal_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_errors: List[str] = []
    bounds_errors: List[str] = []
    dup_errors: List[str] = []

    prim_min, prim_max = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 999.0, 999.0, -999.0, -999.0

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not sk.VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in ingest_common.VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")

        pal = rec["palette"]
        if pal not in P:
            pal_errors.append(f"{iid}: invalid palette '{pal}'")
        if rec.get("license") != "CC0-1.0":
            id_errors.append(f"{iid}: license={rec.get('license')!r} != 'CC0-1.0'")

        tm = ingest_common.check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm is not None:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg = rec["svg"]
        l_errs = sk.lint_svg_str(svg)
        if l_errs:
            lint_errors.append(f"{iid}: {'; '.join(l_errs)}")

        # Strict primitive count (8..50) and bounding box ([14, 14, 114, 114])
        root = ET.fromstring(svg)
        prims = 0
        min_x, min_y, max_x, max_y = 999.0, 999.0, -999.0, -999.0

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
            tag = sk.local_name(el.tag)
            if tag not in sk.PRIMITIVE_TAGS:
                continue
            prims += 1
            a = el.attrib
            pad = 0.0
            if (a.get("stroke") or "none").lower() != "none":
                pad = float(a.get("stroke-width", "1.0")) * 0.5
            if tag == "circle":
                cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
                upd(cx - r, cy - r, pad)
                upd(cx + r, cy + r, pad)
            elif tag == "ellipse":
                cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
                rad = max(rx, ry) if "transform" in a else None
                upd(cx - (rad or rx), cy - (rad or ry), pad)
                upd(cx + (rad or rx), cy + (rad or ry), pad)
            elif tag == "rect":
                x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
                upd(x, y, pad)
                upd(x + w, y + h, pad)
            elif tag == "line":
                upd(float(a["x1"]), float(a["y1"]), pad)
                upd(float(a["x2"]), float(a["y2"]), pad)
            elif tag in ("polygon", "polyline"):
                nums = [float(m) for m in NUM_RE.findall(a["points"])]
                for i in range(0, len(nums) - 1, 2):
                    upd(nums[i], nums[i + 1], pad)
            elif tag == "path":
                tokens = PATH_TOKEN_RE.findall(a["d"])
                i = 0
                cmd = ""
                cx_p, cy_p = 0.0, 0.0
                while i < len(tokens):
                    tok = tokens[i]
                    if tok.isalpha():
                        cmd = tok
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
                    elif cmd in ("Q", "S"):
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
                        cx_p, cy_p = float(tokens[i + 5]), float(tokens[i + 6])
                        upd(cx_p, cy_p, pad)
                        i += 7
                    elif cmd == "a":
                        rx_a = float(tokens[i])
                        dx_a, dy_a = float(tokens[i + 5]), float(tokens[i + 6])
                        cx_p += dx_a
                        cy_p += dy_a
                        upd(cx_p, cy_p - rx_a, pad)
                        upd(cx_p, cy_p + rx_a, pad)
                        i += 7
                    else:
                        i += 1

        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        g_min_x = min(g_min_x, min_x)
        g_min_y = min(g_min_y, min_y)
        g_max_x = max(g_max_x, max_x)
        g_max_y = max(g_max_y, max_y)

        if not (8 <= prims <= 50):
            prim_errors.append(f"{iid}: prims={prims} outside [8, 50]")
        if min_x < 14.0 or min_y < 14.0 or max_x > 114.0 or max_y > 114.0:
            bounds_errors.append(f"{iid}: bounds [{min_x:.2f}, {min_y:.2f}, {max_x:.2f}, {max_y:.2f}]")

        # Full, comment-stripped, and colorless geometry hash uniqueness
        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        no_comment = sk.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
        colorless = HEX_COLOR_RE.sub("#COL", no_comment).strip()
        h_col = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            dup_errors.append(f"full dup: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            dup_errors.append(f"geom dup: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_col in seen_colorless:
            dup_errors.append(f"colorless dup: {iid} == {seen_colorless[h_col]}")
        else:
            seen_colorless[h_col] = iid

    all_errs: List[str] = []
    for label, bucket in (
        ("ID errors", id_errors),
        ("Category errors", cat_errors),
        ("Palette errors", pal_errors),
        ("Trademark errors", tm_errors),
        ("Lint errors", lint_errors),
        ("Primitive count errors", prim_errors),
        ("Bounds errors", bounds_errors),
        ("Duplicate geometry errors", dup_errors),
    ):
        if bucket:
            all_errs.append(f"{label} ({len(bucket)}): {bucket[:8]}")
    if all_errs:
        raise AssertionError("\n".join(all_errs))

    return {
        "archetypes": len(ARCHETYPE_RENDERERS),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "prim_min": prim_min,
        "prim_max": prim_max,
        "bounds": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
    }


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for arch, collection, entries in ALL_CATALOG_GROUPS:
        assert arch in ARCHETYPE_RENDERERS, f"Missing renderer for '{arch}'"
        renderer = ARCHETYPE_RENDERERS[arch]
        for idx_in_arch, (slug, title, cat, pal1, pal2, cfg, tags, onto) in enumerate(entries):
            p = P[pal1]
            p2 = P[pal2]
            els = renderer(p, p2, cfg)

            iid = f"{PREFIX}{slug}"
            svg_text = sk.svg_doc(f"{title} ({arch})", els)
            records.append({
                "id": iid,
                "title": title,
                "category": cat,
                "collection": collection,
                "palette": pal1,
                "license": "CC0-1.0",
                "tags": list(dict.fromkeys(["cardiopulmonary_renal", arch] + tags)),
                "ontology": list(onto),
                "svg": svg_text,
            })
    return records


def write_v3_shard(records: List[Dict[str, Any]], stats: Dict[str, Any]) -> Dict[str, Any]:
    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
        for rec in records
    ]
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0

    # Round-trip decompression check via `zstd -dc`
    decomp = subprocess.run(
        ["zstd", "-dc", str(OUT_ZST)],
        check=True,
        capture_output=True,
    ).stdout
    assert decomp == raw_jsonl, "Round-trip zstd -dc payload mismatch"
    rt_rows = [json.loads(ln) for ln in decomp.decode("utf-8").splitlines() if ln.strip()]
    assert len(rt_rows) == TARGET_COUNT, f"Round-trip row count {len(rt_rows)} != {TARGET_COUNT}"

    zst_bytes = OUT_ZST.stat().st_size
    return {
        "shard": str(OUT_ZST),
        "shard_index": SHARD_INDEX,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        **stats,
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024.0, 1),
        "zstd_roundtrip_verified": True,
    }


def main() -> int:
    records = build_records()
    stats = verify_records_strict(records)
    summary = write_v3_shard(records, stats)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
