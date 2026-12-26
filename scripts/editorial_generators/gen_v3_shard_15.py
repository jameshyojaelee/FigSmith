#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 15: Organ-on-Chip, 3D Bioprinting, Microfluidics & Lab Automation.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (`fs_ed_sy3_*`) across 40 genuinely distinct geometric archetype renderers
(25 structurally distinct variants per archetype):
  - Group I:   Organ-on-Chip & Microphysiological Systems (10 archetypes x 25 = 250 icons)
  - Group II:  Microfluidics, Cell Sorting & Fluid Control (10 archetypes x 25 = 250 icons)
  - Group III: 3D Bioprinting & Biofabrication (8 archetypes x 25 = 200 icons)
  - Group IV:  Inline Biosensing & Organ-Chip Readouts (4 archetypes x 25 = 100 icons)
  - Group V:   High-Throughput Lab Automation & Bioprocessing (8 archetypes x 25 = 200 icons)

Quality gates asserted 100% pass before writing `shard_v3_15.jsonl.zst` via `zstd -11`:
  - Exact 1,000 icons, prefix `fs_ed_sy3_`, zero ID collisions
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, pure-black strokes)
  - Strict primitive count 8..50 and painted bounds within [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry SHA-256 hashes
  - 0 trademark leaks (`ingest_common.check_trademark`)

Output:
  corpus/editorial_scientific/expansion_v3/shard_v3_15.jsonl.zst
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
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    PRIMITIVE_TAGS,
    TISSUE_HEXES,
    VALID_ID_RE,
    WHITE_LUMEN,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lint_svg_str,
    lipid_bilayer,
    local_name,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)

PREFIX = "fs_ed_sy3_"
SHARD_INDEX = 15
TARGET_COUNT = 1000
DOMAIN_TITLE = "Organ-on-Chip, 3D Bioprinting, Microfluidics & Lab Automation"
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_15.jsonl.zst"

PALETTE_ORDER: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)
TISSUE_LIGHT, TISSUE_DARK = TISSUE_HEXES
WHITE = WHITE_LUMEN

_COLOR_ATTR_RE = re.compile(r'\s(?:fill|stroke)="[^"]*"', re.IGNORECASE)
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_PATH_TOKEN_RE = re.compile(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ROT_RE = re.compile(r"rotate\(\s*([+-]?\d*\.?\d+)(?:[\s,]+([+-]?\d*\.?\d+)[\s,]+([+-]?\d*\.?\d+))?\s*\)")


# ---------------------------------------------------------------------------
# Geometric & Editorial Drawing Helpers (authored inside [16, 112] safe frame)
# ---------------------------------------------------------------------------

def cl(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, float(v)))


def sec_pal(pal_name: str, step: int = 1) -> Dict[str, str]:
    idx = PALETTE_ORDER.index(pal_name)
    return PALETTES[PALETTE_ORDER[(idx + step) % len(PALETTE_ORDER)]]


def poly_d(pts: Sequence[Tuple[float, float]], closed: bool = True) -> str:
    if not pts:
        return ""
    cmds = [f"M {fmt(cl(pts[0][0]))} {fmt(cl(pts[0][1]))}"]
    for x, y in pts[1:]:
        cmds.append(f"L {fmt(cl(x))} {fmt(cl(y))}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def smooth_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if len(pts) < 2:
        return ""
    cpts = [(cl(x), cl(y)) for x, y in pts]
    if len(cpts) == 2:
        return f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])} L {fmt(cpts[1][0])} {fmt(cpts[1][1])}"
    cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    for i in range(1, len(cpts) - 1):
        mx = 0.5 * (cpts[i][0] + cpts[i + 1][0])
        my = 0.5 * (cpts[i][1] + cpts[i + 1][1])
        cmds.append(f"Q {fmt(cpts[i][0])} {fmt(cpts[i][1])} {fmt(mx)} {fmt(my)}")
    cmds.append(f"L {fmt(cpts[-1][0])} {fmt(cpts[-1][1])}")
    if closed:
        cmds.append("Z")
    return " ".join(cmds)


def circles_d(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rr = max(0.75, min(float(r), 8.5))
    rs = fmt(rr)
    r2s = fmt(2.0 * rr)
    cmds: List[str] = []
    for cx, cy in centers:
        ccx = cl(cx, 16.0 + rr, 112.0 - rr)
        ccy = cl(cy, 16.0 + rr, 112.0 - rr)
        cmds.append(
            f"M {fmt(ccx - rr)} {fmt(ccy)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def dots_d(items: Sequence[Tuple[float, float, float]]) -> str:
    cmds: List[str] = []
    for cx, cy, r in items:
        rr = max(0.75, min(float(r), 8.5))
        rs = fmt(rr)
        r2s = fmt(2.0 * rr)
        ccx = cl(cx, 16.0 + rr, 112.0 - rr)
        ccy = cl(cy, 16.0 + rr, 112.0 - rr)
        cmds.append(
            f"M {fmt(ccx - rr)} {fmt(ccy)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.5) -> str:
    ax1, ay1, ax2, ay2 = cl(x1), cl(y1), cl(x2), cl(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    a1 = ang + math.radians(146.0)
    a2 = ang - math.radians(146.0)
    p1x, p1y = cl(ax2 + head * math.cos(a1)), cl(ay2 + head * math.sin(a1))
    p2x, p2y = cl(ax2 + head * math.cos(a2)), cl(ay2 + head * math.sin(a2))
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(p1x)} {fmt(p1y)} L {fmt(ax2)} {fmt(ay2)} L {fmt(p2x)} {fmt(p2y)}"
    )


def double_arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.2) -> str:
    ax1, ay1, ax2, ay2 = cl(x1), cl(y1), cl(x2), cl(y2)
    ang = math.atan2(ay2 - ay1, ax2 - ax1)
    b1, b2 = ang + math.radians(146.0), ang - math.radians(146.0)
    f1, f2 = ang + math.radians(34.0), ang - math.radians(34.0)
    return (
        f"M {fmt(ax1)} {fmt(ay1)} L {fmt(ax2)} {fmt(ay2)} "
        f"M {fmt(cl(ax2 + head * math.cos(b1)))} {fmt(cl(ay2 + head * math.sin(b1)))} "
        f"L {fmt(ax2)} {fmt(ay2)} "
        f"L {fmt(cl(ax2 + head * math.cos(b2)))} {fmt(cl(ay2 + head * math.sin(b2)))} "
        f"M {fmt(cl(ax1 + head * math.cos(f1)))} {fmt(cl(ay1 + head * math.sin(f1)))} "
        f"L {fmt(ax1)} {fmt(ay1)} "
        f"L {fmt(cl(ax1 + head * math.cos(f2)))} {fmt(cl(ay1 + head * math.sin(f2)))}"
    )


def porous_membrane_d(x0: float, x1: float, y: float, n_pores: int, h: float = 2.6) -> str:
    """Segmented porous PDMS membrane strip with crisp micro-pore gaps."""
    x0, x1 = cl(x0), cl(x1)
    n_seg = max(3, n_pores + 1)
    total = x1 - x0
    gap = min(2.2, total / (n_seg * 3.5))
    seg_w = (total - gap * (n_seg - 1)) / n_seg
    cmds: List[str] = []
    for i in range(n_seg):
        sx = x0 + i * (seg_w + gap)
        ex = min(x1, sx + seg_w)
        cmds.append(
            f"M {fmt(sx)} {fmt(cl(y - h * 0.5))} L {fmt(ex)} {fmt(cl(y - h * 0.5))} "
            f"L {fmt(ex)} {fmt(cl(y + h * 0.5))} L {fmt(sx)} {fmt(cl(y + h * 0.5))} Z"
        )
    return " ".join(cmds)


def wave_pts(
    x0: float,
    x1: float,
    y_mid: float,
    amp: float,
    cycles: float,
    n: int = 24,
    phase: float = 0.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        x = x0 + u * (x1 - x0)
        y = y_mid + amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((cl(x), cl(y)))
    return pts


def chip_housing(
    x: float,
    y: float,
    w: float,
    h: float,
    graphite: Dict[str, str],
    *,
    rx: float = 5.5,
    ports: Sequence[Tuple[float, float]] = (),
    port_r: float = 2.3,
) -> List[str]:
    els: List[str] = [
        rect(cl(x), cl(y), w, h, rx=rx, fill=graphite["tint"], stroke=graphite["stroke"], sw=1.45, role="contour"),
    ]
    if ports:
        els.append(path(circles_d(ports, port_r), fill=WHITE, stroke=graphite["stroke"], sw=1.05, role="detail"))
    return els


# ===========================================================================
# GROUP I: ORGAN-ON-CHIP & MICROPHYSIOLOGICAL SYSTEMS (Archetypes 01 - 10)
# ===========================================================================

# 01. Lung-on-Chip (cyclic vacuum side-chambers + porous PDMS membrane + air-liquid interface)
def render_01_lung_on_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:rest_ali, 1:cyclic_stretch, 2:surfactant_secretion, 3:neutrophil_extrav, 4:edema_injury
    sub = idx % 5
    strain = (2.8 + sub * 1.1) if mode == 1 else (0.5 + sub * 0.45)
    n_pores = 6 + sub
    els: List[str] = []

    # PDMS outer chip block
    els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))

    # Left & right cyclic vacuum side chambers (bowing outward during inspiratory vacuum)
    vac_w = 13.0 + strain * 0.65
    l_in = 34.0 - strain * 0.55
    r_in = 94.0 + strain * 0.55
    els.append(path(
        f"M 21 31 L {fmt(l_in)} 31 Q {fmt(l_in - strain * 0.8)} 64 {fmt(l_in)} 97 L 21 97 Z",
        fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour",
    ))
    els.append(path(
        f"M 107 31 L {fmt(r_in)} 31 Q {fmt(r_in + strain * 0.8)} 64 {fmt(r_in)} 97 L 107 97 Z",
        fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour",
    ))

    # Central dual-channel chamber: upper AIR lumen, lower VASCULAR media lumen
    cx0, cx1 = l_in + 4.0, r_in - 4.0
    y_mem = 64.0 + (sub - 2) * 1.1
    els.append(rect(cx0, 31.0, cx1 - cx0, y_mem - 31.0, rx=2.0, fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(rect(cx0, y_mem, cx1 - cx0, 97.0 - y_mem, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))

    # Porous flexible PDMS membrane across center
    els.append(path(porous_membrane_d(cx0 + 1.0, cx1 - 1.0, y_mem, n_pores, h=2.8), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))

    # Upper alveolar epithelial monolayer (cuboidal/squamous cells resting on membrane)
    n_epi = 4 + (sub % 3)
    cw = (cx1 - cx0 - 4.0) / n_epi
    epi_cmds: List[str] = []
    nuc_pts: List[Tuple[float, float]] = []
    for k in range(n_epi):
        ex = cx0 + 2.0 + k * cw
        ch = 7.5 + (1.4 if mode == 2 else 0.0) - (1.8 if mode == 1 else 0.0)
        epi_cmds.append(
            f"M {fmt(ex + 0.7)} {fmt(y_mem - 1.8)} L {fmt(ex + 0.7)} {fmt(y_mem - 1.8 - ch)} "
            f"Q {fmt(ex + cw * 0.5)} {fmt(y_mem - 3.6 - ch)} {fmt(ex + cw - 0.7)} {fmt(y_mem - 1.8 - ch)} "
            f"L {fmt(ex + cw - 0.7)} {fmt(y_mem - 1.8)} Z"
        )
        nuc_pts.append((ex + cw * 0.5, y_mem - 1.8 - ch * 0.45))
    els.append(path(" ".join(epi_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(path(circles_d(nuc_pts, 1.55), fill=p["shade"], stroke="none"))

    # Lower microvascular endothelial monolayer (flattened elongated cells under membrane)
    endo_cmds: List[str] = []
    for k in range(n_epi):
        ex = cx0 + 2.0 + k * cw
        endo_cmds.append(
            f"M {fmt(ex + 0.6)} {fmt(y_mem + 1.8)} L {fmt(ex + cw - 0.6)} {fmt(y_mem + 1.8)} "
            f"Q {fmt(ex + cw * 0.5)} {fmt(y_mem + 7.2)} {fmt(ex + 0.6)} {fmt(y_mem + 1.8)} Z"
        )
    els.append(path(" ".join(endo_cmds), fill=q["base"], stroke=q["stroke"], sw=1.05, role="contour"))

    # Vacuum strain arrows inside side chambers
    if mode in (0, 1):
        arr = double_arrow_d(23.5, 56.0, l_in - 2.0, 56.0, head=2.6) + " " + double_arrow_d(r_in + 2.0, 56.0, 104.5, 56.0, head=2.6)
        arr += " " + double_arrow_d(23.5, 72.0, l_in - 2.0, 72.0, head=2.6) + " " + double_arrow_d(r_in + 2.0, 72.0, 104.5, 72.0, head=2.6)
        els.append(path(arr, fill="none", stroke=g["stroke"], sw=1.05, role="detail"))
    else:
        els.append(path(
            arrow_d(l_in - 2.0, 64.0, 23.0, 64.0, head=2.8) + " " + arrow_d(r_in + 2.0, 64.0, 105.0, 64.0, head=2.8),
            fill="none", stroke=g["shade"], sw=1.05, role="detail",
        ))

    # Mode-specific physiological dynamics
    if mode == 0:
        # Airway O2 laminar streamline arrows + vascular RBCs
        els.append(path(arrow_d(cx0 + 6.0, 39.5, cx1 - 6.0, 39.5, head=3.0), fill="none", stroke=p["base"], sw=1.1, dash="3 2", role="detail"))
        rbcs = [(cx0 + 9.0 + k * 11.0, 86.0 - (k % 2) * 3.0) for k in range(3 + (sub % 2))]
        els.append(path(circles_d(rbcs, 2.3), fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
    elif mode == 1:
        # Bidirectional horizontal membrane stretch indicators
        els.append(path(double_arrow_d(cx0 + 5.0, 41.0, cx1 - 5.0, 41.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(path(double_arrow_d(cx0 + 7.0, 86.0, cx1 - 7.0, 86.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    elif mode == 2:
        # Surfactant lipid film wave + lamellar secretory vesicles at air-liquid interface
        wpts = wave_pts(cx0 + 2.0, cx1 - 2.0, y_mem - 13.5, 1.5, 2.5 + sub * 0.4, n=20)
        els.append(path(smooth_d(wpts), fill="none", stroke=p["base"], sw=1.25, role="detail"))
        vpts = [(cx0 + 9.0 + k * 10.5, 42.0 + (k % 2) * 3.0) for k in range(3 + (sub % 3))]
        els.append(path(circles_d(vpts, 2.0), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    elif mode == 3:
        # Neutrophil diapedesis squeezing upward through membrane pore into alveolar space
        px = 56.0 + sub * 3.8
        els.append(path(arrow_d(px, 88.0, px, 45.0, head=3.0), fill="none", stroke=PALETTES["dusty_plum"]["stroke"], sw=1.15, dash="2.5 2", role="detail"))
        els.append(circle(px, 85.0, 3.6, fill=PALETTES["dusty_plum"]["tint"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.1, role="contour"))
        els.append(ellipse(px, y_mem, 2.6, 4.6, fill=PALETTES["dusty_plum"]["base"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.05, role="contour"))
        els.append(circle(px, 43.0, 3.3, fill=PALETTES["dusty_plum"]["base"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.05, role="detail"))
    else:
        # Alveolar edema fluid flooding upper airway + fibrin/fluid meniscus
        flood_y = 43.0 + sub * 2.2
        els.append(path(
            f"M {fmt(cx0 + 1.0)} {fmt(y_mem - 10.0)} L {fmt(cx0 + 1.0)} {fmt(flood_y)} "
            f"Q 64 {fmt(flood_y + 4.5)} {fmt(cx1 - 1.0)} {fmt(flood_y)} L {fmt(cx1 - 1.0)} {fmt(y_mem - 10.0)} Z",
            fill=q["tint"], stroke=q["shade"], sw=1.0, role="detail",
        ))
        els.append(path(arrow_d(64.0, 84.0, 64.0, flood_y + 4.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))

    # Top/bottom chip port indicators
    els.append(path(circles_d([(44.0, 27.5), (84.0, 27.5), (44.0, 100.5), (84.0, 100.5)], 1.6), fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
    return els


# 02. Gut-on-Chip (peristaltic microvilli + microbiome lumen)
def render_02_gut_on_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:villus_morphogenesis, 1:peristalsis_wave, 2:commensal_microbiome, 3:mucus_goblet, 4:leaky_barrier
    sub = idx % 5
    els: List[str] = []

    # PDMS microfluidic chip body + side peristaltic vacuum ducts
    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(21.5, 29.0, 9.5, 70.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.15, role="detail"))
    els.append(rect(97.0, 29.0, 9.5, 70.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.15, role="detail"))

    cx0, cx1 = 34.5, 93.5
    y_mem = 77.0 + (sub - 2) * 0.9
    # Upper gut lumen & lower capillary channel
    els.append(rect(cx0, 29.0, cx1 - cx0, y_mem - 29.0, rx=2.0, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(rect(cx0, y_mem, cx1 - cx0, 99.0 - y_mem, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))
    els.append(path(porous_membrane_d(cx0 + 1.0, cx1 - 1.0, y_mem, 6 + sub, h=2.5), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))

    # 3D intestinal villus/crypt undulating epithelium
    n_villi = 3 + (sub % 3)
    vh = 21.0 + (3.5 if mode == 0 else 0.0) - (4.5 if mode == 4 else 0.0) + (sub % 2) * 2.2
    vw = (cx1 - cx0 - 4.0) / n_villi
    v_cmds: List[str] = [f"M {fmt(cx0 + 2.0)} {fmt(y_mem - 1.6)}"]
    for k in range(n_villi):
        vx0 = cx0 + 2.0 + k * vw
        vxm = vx0 + vw * 0.5
        vx1 = vx0 + vw
        lean = (2.6 * math.sin(sub + k * 1.2)) if mode == 1 else 0.0
        v_cmds.append(
            f"C {fmt(vx0 + vw * 0.15)} {fmt(y_mem - 2.0)}, {fmt(vxm - vw * 0.28 + lean)} {fmt(y_mem - vh)}, "
            f"{fmt(vxm + lean)} {fmt(y_mem - vh)} "
            f"C {fmt(vxm + vw * 0.28 + lean)} {fmt(y_mem - vh)}, {fmt(vx1 - vw * 0.15)} {fmt(y_mem - 2.0)}, "
            f"{fmt(vx1)} {fmt(y_mem - 1.6)}"
        )
    v_cmds.append(f"L {fmt(cx1 - 2.0)} {fmt(y_mem - 1.6)} L {fmt(cx0 + 2.0)} {fmt(y_mem - 1.6)} Z")
    els.append(path(" ".join(v_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Villus core nuclei/capillary loops inside each finger
    core_cmds: List[str] = []
    for k in range(n_villi):
        vxm = cx0 + 2.0 + (k + 0.5) * vw
        core_cmds.append(f"M {fmt(vxm)} {fmt(y_mem - 2.5)} L {fmt(vxm)} {fmt(y_mem - vh * 0.66)}")
    els.append(path(" ".join(core_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Lower endothelial lining
    els.append(rect(cx0 + 1.5, y_mem + 1.8, cx1 - cx0 - 3.0, 5.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))

    # Peristaltic vacuum indicators in side ducts
    els.append(path(
        double_arrow_d(23.5, 62.0 + sub * 1.5, 29.0, 62.0 + sub * 1.5, head=2.2) + " "
        + double_arrow_d(99.0, 62.0 + sub * 1.5, 104.5, 62.0 + sub * 1.5, head=2.2),
        fill="none", stroke=g["stroke"], sw=1.0, role="detail",
    ))

    # Mode-specific microbiome / mucus / transport overlay
    if mode == 0:
        # Apical lumen shear flow + nutrient absorption arrows
        els.append(path(arrow_d(cx0 + 5.0, 38.0, cx1 - 5.0, 38.0, head=3.0), fill="none", stroke=p["base"], sw=1.15, role="detail"))
        els.append(path(arrow_d(64.0, 44.0, 64.0, 91.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.1, dash="2.5 2", role="detail"))
    elif mode == 1:
        # Peristaltic traveling wave indicator along lumen
        wpts = wave_pts(cx0 + 4.0, cx1 - 4.0, 39.0, 3.0, 2.0 + sub * 0.25, n=22, phase=sub * 0.7)
        els.append(path(smooth_d(wpts), fill="none", stroke=r["stroke"], sw=1.3, role="detail"))
    elif mode == 2:
        # Commensal microbiome bacilli rods + cocci clusters in apical lumen
        rods: List[str] = []
        for k in range(3 + (sub % 3)):
            bx = cx0 + 8.0 + k * 10.5
            by = 36.0 + (k % 2) * 5.0
            rods.append(f"M {fmt(bx - 3.0)} {fmt(by)} L {fmt(bx + 3.0)} {fmt(by + (1.5 if k % 2 else -1.5))}")
        els.append(path(" ".join(rods), fill="none", stroke=r["stroke"], sw=1.7, role="contour"))
        cocci = [(cx0 + 13.0 + k * 12.0, 44.5 - (k % 2) * 3.5) for k in range(3)]
        els.append(path(circles_d(cocci, 1.8), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        # Goblet mucus hydrogel blanket draped above villi tips
        mpts = wave_pts(cx0 + 2.0, cx1 - 2.0, y_mem - vh - 4.5, 2.2, n_villi, n=24, phase=-0.4)
        els.append(path(smooth_d(mpts), fill="none", stroke=r["base"], sw=1.55, role="contour"))
        gpts = [(cx0 + 2.0 + (k + 0.5) * vw, y_mem - vh + 4.5) for k in range(n_villi)]
        els.append(path(circles_d(gpts, 2.1), fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
    else:
        # Barrier disruption / microbial paracellular translocation across leaky tight junctions
        els.append(path(
            arrow_d(52.0, 42.0, 52.0, 92.0, head=3.0) + " " + arrow_d(76.0, 42.0, 76.0, 92.0, head=3.0),
            fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.2, dash="2.5 2", role="detail",
        ))
        els.append(path(circles_d([(52.0, 40.0), (76.0, 40.0), (52.0, 92.0), (76.0, 92.0)], 2.1), fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))

    return els


# 03. Blood-Brain Barrier (BBB) Neurovascular Unit Chip
def render_03_bbb_nv_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:full_nvu, 1:tight_junction_bilayer, 2:pericyte_wrap, 3:transcytosis_shuttle, 4:bbb_disruption
    sub = idx % 5
    els: List[str] = []

    # Chip enclosure
    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))

    y_mem = 65.0 + (sub - 2) * 1.1
    # Upper brain parenchyma chamber (CNS side) & lower blood vessel lumen
    els.append(rect(23.0, 25.0, 82.0, y_mem - 25.0, rx=2.5, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.1, role="detail"))
    els.append(rect(23.0, y_mem, 82.0, 103.0 - y_mem, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))

    if mode == 1:
        # High-resolution lipid bilayer endothelial barrier zoom using svg_kit.lipid_bilayer
        els.extend(lipid_bilayer(25.0, 103.0, y_mem, 5.2, p, curve=(sub - 2) * 1.4, head_r=1.8, max_heads_per_leaflet=12))
        # Tight-junction claudin/occludin zipper cross-links
        tj_cmds: List[str] = []
        for k in range(3):
            tx = 42.0 + k * 22.0
            tj_cmds.append(f"M {fmt(tx - 2.5)} {fmt(y_mem - 6.0)} L {fmt(tx + 2.5)} {fmt(y_mem + 6.0)} M {fmt(tx + 2.5)} {fmt(y_mem - 6.0)} L {fmt(tx - 2.5)} {fmt(y_mem + 6.0)}")
        els.append(path(" ".join(tj_cmds), fill="none", stroke=r["stroke"], sw=1.25, role="contour"))
    else:
        # Porous basal lamina membrane
        els.append(path(porous_membrane_d(25.0, 103.0, y_mem, 7 + sub, h=2.4), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))

        # Tight endothelial monolayer lining lower vascular side
        n_ec = 4 + (sub % 2)
        ew = 76.0 / n_ec
        ec_cmds: List[str] = []
        tj_pts: List[Tuple[float, float]] = []
        for k in range(n_ec):
            ex = 26.0 + k * ew
            gap = 2.6 if mode == 4 else 0.3
            ec_cmds.append(
                f"M {fmt(ex + gap)} {fmt(y_mem + 1.8)} L {fmt(ex + ew - gap)} {fmt(y_mem + 1.8)} "
                f"L {fmt(ex + ew - gap)} {fmt(y_mem + 9.0)} L {fmt(ex + gap)} {fmt(y_mem + 9.0)} Z"
            )
            if k > 0 and mode != 4:
                tj_pts.append((ex, y_mem + 5.4))
        els.append(path(" ".join(ec_cmds), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        if tj_pts:
            els.append(path(circles_d(tj_pts, 1.5), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))

    # Pericyte wrapping basal side of membrane (CNS side)
    n_peri = 2 if mode != 2 else 3
    for k in range(n_peri):
        px = 42.0 + k * (44.0 / max(1, n_peri - 1)) + (sub - 2) * 1.2
        px = cl(px, 34.0, 94.0)
        els.append(path(
            f"M {fmt(px - 10.0)} {fmt(y_mem - 2.0)} Q {fmt(px)} {fmt(y_mem - 10.5)} {fmt(px + 10.0)} {fmt(y_mem - 2.0)} Z",
            fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour",
        ))

    # Star-shaped Astrocytes with endfeet projecting onto porous membrane
    astro_xs = [39.0 + sub * 1.4, 86.0 - sub * 1.4] if mode != 2 else [64.0 + (sub - 2) * 3.0]
    for ax in astro_xs:
        ay = 37.5 + (sub % 2) * 2.5
        # Astrocyte endfoot stalks reaching down to membrane
        els.append(path(
            f"M {fmt(ax)} {fmt(ay + 4.0)} Q {fmt(ax - 4.0)} {fmt(ay + 14.0)} {fmt(ax - 7.0)} {fmt(y_mem - 2.2)} "
            f"M {fmt(ax)} {fmt(ay + 4.0)} Q {fmt(ax + 4.0)} {fmt(ay + 14.0)} {fmt(ax + 7.0)} {fmt(y_mem - 2.2)} "
            f"M {fmt(ax - 4.0)} {fmt(ay)} L {fmt(ax - 10.0)} {fmt(ay - 4.5)} "
            f"M {fmt(ax + 4.0)} {fmt(ay)} L {fmt(ax + 10.0)} {fmt(ay - 4.5)} "
            f"M {fmt(ax)} {fmt(ay - 4.0)} L {fmt(ax)} {fmt(ay - 9.5)}",
            fill="none", stroke=r["stroke"], sw=1.25, role="contour",
        ))
        els.append(circle(ax, ay, 4.6, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        # Endfoot terminal pads hugging the barrier
        els.append(path(
            f"M {fmt(ax - 10.5)} {fmt(y_mem - 2.2)} L {fmt(ax - 3.5)} {fmt(y_mem - 2.2)} "
            f"M {fmt(ax + 3.5)} {fmt(y_mem - 2.2)} L {fmt(ax + 10.5)} {fmt(y_mem - 2.2)}",
            fill="none", stroke=r["stroke"], sw=1.65, role="contour",
        ))

    # Vascular flow / receptor-mediated transcytosis / leakage arrows
    if mode == 3:
        tx = 64.0 + (sub - 2) * 4.0
        els.append(path(arrow_d(tx, 96.0, tx, 42.0, head=3.2), fill="none", stroke=q["stroke"], sw=1.25, dash="2.5 2", role="detail"))
        els.append(path(circles_d([(tx, 92.0), (tx, y_mem + 5.0), (tx, 46.0)], 2.2), fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))
    elif mode == 4:
        els.append(path(
            arrow_d(48.0, 96.0, 48.0, 48.0, head=3.0) + " " + arrow_d(80.0, 96.0, 80.0, 48.0, head=3.0),
            fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.25, role="detail",
        ))
    else:
        els.append(path(arrow_d(30.0, 92.0, 98.0, 92.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    return els


# 04. Liver-on-Chip Sinusoid Zonation (Zone 1 / Zone 2 / Zone 3 O2 gradient)
def render_04_liver_sinusoid_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:o2_zonation_123, 1:kupffer_stellate, 2:bile_canaliculi, 3:drug_metabolism, 4:steatosis_zone3
    sub = idx % 5
    els: List[str] = []

    # Chip substrate
    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))

    # Three longitudinal zonation bands (Zone 1 periportal -> Zone 2 midzonal -> Zone 3 pericentral)
    z_fills = [p["tint"], q["tint"], r["tint"]]
    for z in range(3):
        zx = 23.0 + z * 27.3
        els.append(rect(zx, 27.0, 27.3, 74.0, rx=1.0, fill=z_fills[z], stroke=g["shade"], sw=0.9, role="detail"))

    # Upper vascular sinusoid channel with fenestrated LSEC endothelium
    y_sin = 48.0 + (sub - 2) * 1.0
    els.append(rect(23.0, 29.0, 82.0, y_sin - 29.0, rx=1.5, fill=WHITE, stroke=p["stroke"], sw=1.15, role="contour"))
    # Fenestrated LSEC porous wall + Space of Disse
    els.append(path(porous_membrane_d(24.0, 104.0, y_sin, 8 + sub, h=2.4), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))

    # Oxygen gradient wedge indicator inside sinusoid (high left Zone 1 -> low right Zone 3)
    els.append(polygon(
        [(26.0, 32.0), (102.0, 38.5), (102.0, 41.5), (26.0, 43.0)],
        fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail",
    ))
    els.append(path(arrow_d(29.0, 37.5, 98.0, 39.8, head=3.0), fill="none", stroke=WHITE, sw=1.1, role="detail"))

    # Hepatic cord of hexagonal hepatocytes below Space of Disse
    y_hep = y_sin + 19.0
    n_hep = 5
    hx0 = 31.0
    hstep = 16.5
    for k in range(n_hep):
        hx = hx0 + k * hstep
        hpal = p if k < 2 else (q if k == 2 else r)
        h_r = 7.4 + (0.6 if k == sub else 0.0)
        els.append(polygon(regular_polygon_pts(hx, y_hep, h_r, 6, rot_deg=30.0), fill=hpal["base"], stroke=hpal["stroke"], sw=1.15, role="contour"))
        # Binucleated / mononucleated hepatocyte nuclei
        if k % 2 == 0:
            els.append(path(circles_d([(hx - 2.0, y_hep), (hx + 2.0, y_hep)], 1.45), fill=WHITE, stroke=hpal["stroke"], sw=0.85, role="detail"))
        else:
            els.append(circle(hx, y_hep, 1.8, fill=WHITE, stroke=hpal["stroke"], sw=0.85, role="detail"))

    # Lower bile canaliculus / collecting duct channel
    y_bile = y_hep + 14.5
    els.append(rect(23.0, y_bile, 82.0, 101.0 - y_bile, rx=2.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="detail"))

    if mode == 1:
        # Kupffer macrophage inside sinusoid + hepatic stellate cell in Space of Disse
        kx = 42.0 + sub * 9.0
        els.append(circle(kx, y_sin - 5.5, 3.6, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(path(f"M {fmt(kx - 7.0)} {fmt(y_sin + 5.5)} L {fmt(kx + 7.0)} {fmt(y_sin + 5.5)} M {fmt(kx)} {fmt(y_sin + 2.5)} L {fmt(kx)} {fmt(y_sin + 8.5)}", fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    elif mode == 2:
        # Counter-current bile secretion arrows (right -> left)
        els.append(path(arrow_d(96.0, y_bile + 6.5, 30.0, y_bile + 6.5, head=3.2), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="detail"))
        b_cmds = [f"M {fmt(hx0 + k * hstep + 8.2)} {fmt(y_hep - 4.0)} L {fmt(hx0 + k * hstep + 8.2)} {fmt(y_bile + 2.0)}" for k in range(4)]
        els.append(path(" ".join(b_cmds), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="detail"))
    elif mode == 3:
        # CYP450 drug biotransformation influx & metabolite efflux
        mx = 46.0 + sub * 8.0
        els.append(path(arrow_d(mx, 39.0, mx, y_hep - 6.0, head=2.8) + " " + arrow_d(mx, y_hep + 7.0, mx, y_bile + 7.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.15, dash="2.5 2", role="detail"))
    elif mode == 4:
        # Zone 3 pericentral lipid droplets (steatosis)
        lpts = [(80.0 + (k % 3) * 7.0, y_hep - 3.5 + (k // 3) * 7.0) for k in range(4 + (sub % 3))]
        els.append(path(circles_d(lpts, 2.0), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85, role="detail"))
    else:
        # Three zone ticks along bottom
        els.append(path(arrow_d(30.0, y_bile + 6.5, 96.0, y_bile + 6.5, head=3.0), fill="none", stroke=g["stroke"], sw=1.1, dash="3 2", role="detail"))
    return els


# 05. Kidney Proximal Tubule-on-Chip
def render_05_kidney_tubule_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:brush_border_reabs, 1:glucose_sglt2, 2:organic_anion_secretion, 3:albumin_endocytosis, 4:nephrotoxicity
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    y_mem = 68.0 + (sub - 2) * 1.1
    # Upper urinary filtrate lumen & lower peritubular vascular channel
    els.append(rect(24.0, 28.0, 80.0, y_mem - 28.0, rx=2.5, fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(rect(24.0, y_mem, 80.0, 100.0 - y_mem, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="detail"))
    els.append(path(porous_membrane_d(25.0, 103.0, y_mem, 7 + sub, h=2.4), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))

    # Columnar proximal tubule epithelial cells + dense apical microvilli brush border
    n_cells = 5
    cw = 74.0 / n_cells
    cell_cmds: List[str] = []
    villi_cmds: List[str] = []
    nucs: List[Tuple[float, float]] = []
    for k in range(n_cells):
        cx = 27.0 + k * cw
        ch = 16.5 - (3.5 if mode == 4 and k in (2, 3) else 0.0)
        cell_cmds.append(
            f"M {fmt(cx + 0.7)} {fmt(y_mem - 1.6)} L {fmt(cx + 0.7)} {fmt(y_mem - 1.6 - ch)} "
            f"L {fmt(cx + cw - 0.7)} {fmt(y_mem - 1.6 - ch)} L {fmt(cx + cw - 0.7)} {fmt(y_mem - 1.6)} Z"
        )
        nucs.append((cx + cw * 0.5, y_mem - 6.8))
        # Apical microvilli brush border teeth (absent on injured cells in mode 4)
        if not (mode == 4 and k in (2, 3)):
            for m in range(4):
                mx = cx + 2.2 + m * ((cw - 4.4) / 3.0)
                villi_cmds.append(f"M {fmt(mx)} {fmt(y_mem - 1.6 - ch)} L {fmt(mx)} {fmt(y_mem - 6.2 - ch)}")
    els.append(path(" ".join(cell_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(path(" ".join(villi_cmds), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
    els.append(path(circles_d(nucs, 2.2), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Lower peritubular capillary endothelium
    els.append(rect(26.0, y_mem + 1.8, 76.0, 5.2, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))

    # Filtrate & capillary flow arrows
    els.append(path(arrow_d(29.0, 35.5, 99.0, 35.5, head=3.0), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
    els.append(path(arrow_d(99.0, 91.5, 29.0, 91.5, head=3.0), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))

    # Mode-specific active transport vectors
    if mode in (0, 1):
        # Active reabsorption downward (filtrate -> tubule -> blood)
        xs = [42.0 + sub * 2.0, 64.0, 86.0 - sub * 2.0]
        arrs = " ".join(arrow_d(x, 39.0, x, 85.0, head=2.8) for x in xs)
        els.append(path(arrs, fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 2", role="detail"))
        if mode == 1:
            # Glucose hexagons being reabsorbed
            for x in xs[:2]:
                els.append(polygon(regular_polygon_pts(x, 38.0, 3.0, 6), fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif mode == 2:
        # Active basolateral-to-apical secretion upward (blood -> tubule -> filtrate)
        xs = [44.0 + sub * 2.5, 76.0 - sub * 2.5]
        els.append(path(" ".join(arrow_d(x, 86.0, x, 39.0, head=3.0) for x in xs), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(circles_d([(x, 84.0) for x in xs], 2.1), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 3:
        # Megalin/cubilin albumin receptor-mediated endocytic vesicles
        vpts = [(36.0 + k * 14.0, 42.0 + (k % 2) * 10.0) for k in range(4)]
        els.append(path(circles_d(vpts, 2.3), fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(path(arrow_d(50.0, 39.0, 50.0, 56.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    else:
        # Nephrotoxin sloughing / shed brush-border debris in lumen
        dpts = [(56.0 + k * 5.0, 41.0 + (k % 2) * 3.0) for k in range(4)]
        els.append(path(circles_d(dpts, 1.9), fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.9, role="detail"))
    return els


# 06. Heart-on-Chip Beating Cantilevers & EHT Pillars
def render_06_heart_on_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:eht_pillars_systole, 1:eht_pillars_diastole, 2:mtf_cantilever, 3:biowire_paced, 4:calcium_wave
    sub = idx % 5
    els: List[str] = []

    # Culture well / chip frame
    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(23.0, 28.0, 82.0, 72.0, rx=4.0, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))

    if mode in (0, 1, 3, 4):
        # Engineered Heart Tissue (EHT) band suspended between two flexible elastomeric pillars
        defl = (6.5 + sub * 1.1) if mode == 0 else (1.2 + sub * 0.55)
        l_top_x = 34.0 + defl
        r_top_x = 94.0 - defl
        # Flexible elastomeric vertical posts anchored to bottom (bending inward on systole)
        els.append(path(
            f"M 31 96 L 37 96 Q {fmt(37 + defl * 0.45)} 74 {fmt(l_top_x + 3.0)} 50 L {fmt(l_top_x - 3.0)} 50 Q {fmt(31 + defl * 0.45)} 74 31 96 Z",
            fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour",
        ))
        els.append(path(
            f"M 91 96 L 97 96 Q {fmt(97 - defl * 0.45)} 74 {fmt(r_top_x + 3.0)} 50 L {fmt(r_top_x - 3.0)} 50 Q {fmt(91 - defl * 0.45)} 74 91 96 Z",
            fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour",
        ))
        # Pillar cap beads (optical force tracking markers)
        els.append(circle(l_top_x, 48.0, 3.6, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(circle(r_top_x, 48.0, 3.6, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))

        # Striated cardiomyocyte tissue ribbon wrapped around posts
        y_mid = 63.0
        waist = 6.2 + (2.4 if mode == 0 else 0.0)
        els.append(path(
            f"M {fmt(l_top_x)} {fmt(y_mid - 11.0)} Q 64 {fmt(y_mid - waist)} {fmt(r_top_x)} {fmt(y_mid - 11.0)} "
            f"A 7 11 0 0 1 {fmt(r_top_x)} {fmt(y_mid + 11.0)} "
            f"Q 64 {fmt(y_mid + waist)} {fmt(l_top_x)} {fmt(y_mid + 11.0)} "
            f"A 7 11 0 0 1 {fmt(l_top_x)} {fmt(y_mid - 11.0)} Z",
            fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour",
        ))
        # Sarcomere Z-disc striations along aligned cardiac bundle
        n_str = 7 + sub
        s_cmds: List[str] = []
        for k in range(n_str):
            u = (k + 1) / (n_str + 1)
            sx = l_top_x + u * (r_top_x - l_top_x)
            half_h = waist - 1.5 + 3.8 * abs(u - 0.5)
            s_cmds.append(f"M {fmt(sx)} {fmt(y_mid - half_h)} L {fmt(sx)} {fmt(y_mid + half_h)}")
        els.append(path(" ".join(s_cmds), fill="none", stroke=p["tint"], sw=1.0, role="detail"))

        # Contraction deflection arrows or electrical pacing electrodes or Ca2+ wavefront
        if mode in (0, 1):
            els.append(path(
                arrow_d(27.0, 38.0, l_top_x + 2.0, 38.0, head=2.8) + " " + arrow_d(101.0, 38.0, r_top_x - 2.0, 38.0, head=2.8),
                fill="none", stroke=p["stroke"], sw=1.2, role="detail",
            ))
        elif mode == 3:
            # Carbon pacing electrodes flanking the EHT + biphasic pulse trace
            els.append(rect(25.5, 32.0, 4.0, 56.0, rx=1.2, fill=q["shade"], stroke=q["stroke"], sw=1.0, role="detail"))
            els.append(rect(98.5, 32.0, 4.0, 56.0, rx=1.2, fill=q["shade"], stroke=q["stroke"], sw=1.0, role="detail"))
            els.append(polyline([(44.0, 38.0), (50.0, 38.0), (52.0, 32.0), (56.0, 32.0), (58.0, 42.0), (62.0, 42.0), (64.0, 38.0), (84.0, 38.0)], stroke=q["stroke"], sw=1.25, role="detail"))
        else:
            # Propagating calcium transient wave across EHT
            wpts = wave_pts(l_top_x + 4.0, r_top_x - 4.0, 38.0, 4.5, 1.5 + sub * 0.25, n=20, phase=sub * 0.6)
            els.append(path(smooth_d(wpts), fill="none", stroke=q["stroke"], sw=1.35, role="contour"))
    else:
        # Muscular Thin Film (MTF) beating cantilevers curling upward on contraction
        n_cant = 3
        for k in range(n_cant):
            cy_base = 88.0 - k * 21.0
            curl = 7.0 + sub * 2.2 + k * 1.4
            els.append(rect(27.0, cy_base - 3.5, 9.0, 7.0, rx=1.5, fill=g["shade"], stroke=g["stroke"], sw=1.1, role="contour"))
            els.append(path(
                f"M 36 {fmt(cy_base)} Q 68 {fmt(cy_base - 1.5)} {fmt(94.0 - curl * 0.45)} {fmt(cy_base - curl)}",
                fill="none", stroke=p["stroke"], sw=1.65, role="contour",
            ))
            els.append(path(
                f"M 36 {fmt(cy_base - 2.6)} Q 68 {fmt(cy_base - 4.2)} {fmt(92.0 - curl * 0.45)} {fmt(cy_base - curl - 2.4)}",
                fill="none", stroke=p["base"], sw=1.25, role="detail",
            ))
            els.append(path(arrow_d(96.0, cy_base, 96.0, cy_base - curl + 1.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
    return els


# 07. Tumor-on-Chip Vascularized Spheroid & Immune Extravasation
def render_07_tumor_on_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:vascular_spheroid, 1:tcell_extravasation, 2:angiogenic_sprouting, 3:drug_perfusion, 4:metastatic_intravasation
    sub = idx % 5
    els: List[str] = []

    # 3-lane microfluidic chip (left vessel, central ECM hydrogel tumor lane, right vessel)
    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(23.0, 25.0, 15.0, 78.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
    els.append(rect(90.0, 25.0, 15.0, 78.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
    els.append(rect(41.0, 25.0, 46.0, 78.0, rx=2.5, fill=TISSUE_LIGHT, stroke=g["shade"], sw=1.05, role="detail"))

    # Trapezoidal phase-guide microposts separating vascular lanes from ECM chamber
    post_cmds: List[str] = []
    for k in range(4):
        py = 31.0 + k * 19.5
        post_cmds.append(f"M 38 {fmt(py)} L 41.5 {fmt(py + 1.5)} L 41.5 {fmt(py + 7.5)} L 38 {fmt(py + 9.0)} Z")
        post_cmds.append(f"M 90 {fmt(py)} L 86.5 {fmt(py + 1.5)} L 86.5 {fmt(py + 7.5)} L 90 {fmt(py + 9.0)} Z")
    els.append(path(" ".join(post_cmds), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))

    # Central multicellular tumor spheroid (proliferating rim + hypoxic necrotic core)
    sx = 64.0 + (sub - 2) * 1.8
    sy = 64.0 + ((sub % 3) - 1) * 2.2
    rad = 14.0 + (sub % 3) * 1.4
    els.append(circle(sx, sy, rad, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Packed tumor cells around perimeter
    t_pts = [(sx + (rad - 3.6) * math.cos(2 * math.pi * k / 8 + sub * 0.2), sy + (rad - 3.6) * math.sin(2 * math.pi * k / 8 + sub * 0.2)) for k in range(8)]
    els.append(path(circles_d(t_pts, 3.0), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    # Hypoxic core
    els.append(circle(sx, sy, rad * 0.42, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Angiogenic microvessel sprouts bridging vessels to tumor spheroid
    sp_d = (
        f"M 38 45 C 47 45, 50 {fmt(sy - 8)}, {fmt(sx - rad + 2)} {fmt(sy - 6)} "
        f"M 38 82 C 47 82, 51 {fmt(sy + 9)}, {fmt(sx - rad + 2)} {fmt(sy + 7)} "
        f"M 90 54 C 82 54, 80 {fmt(sy - 4)}, {fmt(sx + rad - 2)} {fmt(sy - 3)}"
    )
    if mode == 2:
        sp_d += f" M 90 78 C 80 78, 78 {fmt(sy + 8)}, {fmt(sx + rad - 2)} {fmt(sy + 6)}"
    els.append(path(sp_d, fill="none", stroke=q["stroke"], sw=1.45, role="contour"))

    # Mode-specific immune extravasation / drug delivery / metastasis
    if mode == 1:
        # Immune T-cells rolling in left vessel, extravasating & infiltrating tumor
        im_pts = [(30.5, 36.0), (30.5, 52.0), (44.0, 56.0 + sub * 1.4), (52.0, sy - 2.0)]
        els.append(path(circles_d(im_pts, 2.7), fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(33.0, 54.0, 50.0, sy - 2.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 2", role="detail"))
    elif mode == 3:
        # Drug/ADC perfusion gradient arrows diffusing from left vessel toward spheroid
        els.append(path(arrow_d(30.5, 30.0, 30.5, 96.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        dpts = [(45.0 + k * 4.5, 42.0 + (k % 3) * 16.0) for k in range(4)]
        els.append(path(circles_d(dpts, 1.8), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 4:
        # Tumor cell detaching & intravasating into right perfused vessel
        els.append(path(arrow_d(sx + rad, sy, 97.5, sy + 6.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.25, dash="2.5 2", role="detail"))
        els.append(path(circles_d([(84.0, sy + 2.0), (97.5, sy + 8.0), (97.5, sy + 22.0)], 2.6), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
    else:
        # Vascular perfusion arrows in flanking channels
        els.append(path(arrow_d(30.5, 30.0, 30.5, 96.0, head=3.0) + " " + arrow_d(97.5, 96.0, 97.5, 30.0, head=3.0), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    return els


# 08. Multi-Organ Body-on-Chip Fluidic Bus
def render_08_body_on_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:4organ_loop, 1:6organ_bus, 2:gut_liver_kidney_adme, 3:heart_lung_brain, 4:modular_manifold
    sub = idx % 5
    els: List[str] = []

    # Motherboard microfluidic chip platform
    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))

    if mode in (0, 2, 3):
        # Closed recirculating rectangular vascular loop connecting 4 organ modules
        lx0, lx1, ly0, ly1 = 30.0, 98.0, 32.0, 96.0
        els.append(rect(lx0, ly0, lx1 - lx0, ly1 - ly0, rx=8.0, fill="none", stroke=g["stroke"], sw=1.55, role="contour"))
        # Central fluidic mixer / pump hub
        hub_r = 7.5 + sub * 0.55
        els.append(circle(64.0, 64.0, hub_r, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(path(f"M {fmt(64 - hub_r + 2)} 64 L {fmt(64 + hub_r - 2)} 64 M 64 {fmt(64 - hub_r + 2)} L 64 {fmt(64 + hub_r - 2)}", fill="none", stroke=g["shade"], sw=1.0, role="detail"))
        # 4 Organ chambers on the loop corners/edges
        organs = [
            (40.0, 36.0, p),
            (88.0, 36.0, q),
            (88.0, 92.0, r),
            (40.0, 92.0, sec_pal(pal, 3)),
        ]
        if mode == 2:
            # ADME bypass shunt from gut (top-left) through liver (top-right) to kidney (bottom-right)
            els.append(path("M 40 46 L 64 64 L 88 82", fill="none", stroke=p["stroke"], sw=1.2, dash="3 2", role="detail"))
        elif mode == 3:
            # Cross-organ neuro-cardiopulmonary coupling channels
            els.append(path("M 40 36 L 64 56 L 88 36 M 64 72 L 64 96", fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        for k, (ox, oy, opal) in enumerate(organs):
            dx = (sub - 2) * (0.9 if k % 2 == 0 else -0.9)
            els.append(rect(ox - 12.0 + dx, oy - 8.5, 24.0, 17.0, rx=4.5, fill=opal["tint"], stroke=opal["stroke"], sw=1.3, role="contour"))
            # Distinct organ-chamber internal micro-motif
            if k == 0:
                els.append(path(smooth_d(wave_pts(ox - 8.0 + dx, ox + 8.0 + dx, oy, 3.0, 2.0, 12)), fill="none", stroke=opal["stroke"], sw=1.15, role="detail"))
            elif k == 1:
                els.append(polygon(regular_polygon_pts(ox + dx, oy, 4.6, 6), fill=opal["base"], stroke=opal["stroke"], sw=0.95, role="detail"))
            elif k == 2:
                els.append(ellipse(ox + dx, oy, 5.5, 3.6, fill=opal["base"], stroke=opal["stroke"], sw=0.95, role="detail"))
            else:
                els.append(path(circles_d([(ox - 3.5 + dx, oy), (ox + 3.5 + dx, oy)], 2.3), fill=opal["base"], stroke=opal["stroke"], sw=0.9, role="detail"))
        # Flow direction arrows along bus
        els.append(path(arrow_d(56.0, 32.0, 72.0, 32.0, head=2.8) + " " + arrow_d(72.0, 96.0, 56.0, 96.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif mode == 1:
        # 6-organ linear fluidic bus (3 top + 3 bottom modules on common vascular spine)
        y_spine = 64.0 + (sub - 2) * 1.2
        els.append(rect(24.0, y_spine - 3.2, 80.0, 6.4, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(28.0, y_spine, 99.0, y_spine, head=3.0), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        for col in range(3):
            ox = 35.0 + col * 29.0
            for row, oy in enumerate((38.0, 90.0)):
                opal = PALETTES[PALETTE_ORDER[(col + row * 2 + PALETTE_ORDER.index(pal)) % 6]]
                els.append(line(ox, y_spine + (-3.2 if row == 0 else 3.2), ox, oy + (9.0 if row == 0 else -9.0), stroke=g["stroke"], sw=1.25, role="detail"))
                els.append(rect(ox - 10.5, oy - 9.0, 21.0, 18.0, rx=4.0, fill=opal["tint"], stroke=opal["stroke"], sw=1.25, role="contour"))
                els.append(circle(ox, oy, 3.8 + (col % 2) * 0.7, fill=opal["base"], stroke=opal["stroke"], sw=0.95, role="detail"))
    else:
        # Modular plug-and-play fluidic manifold with rotary valve switching
        els.append(circle(64.0, 64.0, 14.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 64.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        n_mod = 5 + (sub % 2)
        for k in range(n_mod):
            ang = math.radians(-90.0 + 360.0 * k / n_mod + sub * 10.0)
            mx = cl(64.0 + 32.0 * math.cos(ang), 28.0, 100.0)
            my = cl(64.0 + 32.0 * math.sin(ang), 30.0, 98.0)
            opal = PALETTES[PALETTE_ORDER[(k + PALETTE_ORDER.index(pal)) % 6]]
            els.append(line(64.0 + 14.0 * math.cos(ang), 64.0 + 14.0 * math.sin(ang), mx, my, stroke=g["stroke"], sw=1.3, role="detail"))
            els.append(circle(mx, my, 8.5, fill=opal["tint"], stroke=opal["stroke"], sw=1.25, role="contour"))
            els.append(circle(mx, my, 3.2, fill=opal["base"], stroke=opal["stroke"], sw=0.9, role="detail"))
    return els


# 09. Stratified Skin / Cornea / Placenta Barrier-on-Chip
def render_09_barrier_tissue_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:skin_epidermis_ali, 1:placenta_maternal_fetal, 2:cornea_barrier, 3:lipid_bilayer_permeation, 4:transdermal_delivery
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    y_mem = 68.0 + (sub - 2) * 1.1
    els.append(rect(24.0, 26.0, 80.0, y_mem - 26.0, rx=2.5, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))
    els.append(rect(24.0, y_mem, 80.0, 102.0 - y_mem, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="detail"))

    if mode == 3:
        # Stratified lipid bilayer permeation model using svg_kit.lipid_bilayer
        els.extend(lipid_bilayer(26.0, 102.0, y_mem - 8.0, 4.8, p, curve=(sub - 2) * 1.5, head_r=1.7, max_heads_per_leaflet=12))
        els.append(path(porous_membrane_d(26.0, 102.0, y_mem + 3.0, 7, h=2.2), fill=g["base"], stroke=g["stroke"], sw=0.9, role="contour"))
        els.append(path(arrow_d(46.0, 34.0, 46.0, 92.0, head=3.0) + " " + arrow_d(82.0, 34.0, 82.0, 92.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 2", role="detail"))
    elif mode == 1:
        # Placenta-on-chip: syncytiotrophoblast upper layer + porous ECM + fetal endothelium lower
        els.append(path(porous_membrane_d(25.0, 103.0, y_mem, 6 + sub, h=2.5), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))
        wpts = wave_pts(26.0, 102.0, y_mem - 16.0, 3.2, 4.0 + sub * 0.4, n=26)
        els.append(path(
            smooth_d(wpts) + f" L 102 {fmt(y_mem - 1.8)} L 26 {fmt(y_mem - 1.8)} Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour",
        ))
        nucs = [(34.0 + k * 14.0, y_mem - 8.0) for k in range(5)]
        els.append(path(circles_d(nucs, 2.2), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(rect(26.0, y_mem + 1.8, 76.0, 6.0, rx=1.8, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(30.0, 35.0, 98.0, 35.0, head=3.0) + " " + arrow_d(98.0, 91.0, 30.0, 91.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    else:
        # Stratified squamous epithelium (basal cuboidal -> spinous -> flattened stratum corneum)
        els.append(path(porous_membrane_d(25.0, 103.0, y_mem, 7 + sub, h=2.4), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))
        # Dermal fibroblasts in lower gel
        fibs = [(38.0 + k * 17.0, y_mem + 15.0 + (k % 2) * 5.0) for k in range(4)]
        f_cmds = [f"M {fmt(fx - 5.0)} {fmt(fy)} Q {fmt(fx)} {fmt(fy - 3.5)} {fmt(fx + 5.0)} {fmt(fy)} Q {fmt(fx)} {fmt(fy + 3.5)} {fmt(fx - 5.0)} {fmt(fy)} Z" for fx, fy in fibs]
        els.append(path(" ".join(f_cmds), fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        # 3 stratified epithelial tiers
        tiers = [(y_mem - 11.5, 9.5, p["base"]), (y_mem - 19.5, 7.5, p["tint"]), (y_mem - 25.5, 5.5, TISSUE_DARK)]
        for ty, th, col in tiers:
            els.append(rect(26.0, ty, 76.0, th, rx=1.8, fill=col, stroke=p["stroke"], sw=1.1, role="contour"))
        if mode == 4:
            # Transdermal microneedle / topical droplet flux penetrating stratum corneum
            for mx in (44.0, 64.0, 84.0):
                els.append(polygon([(mx - 3.2, 30.0), (mx + 3.2, 30.0), (mx, y_mem - 12.0)], fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        elif mode == 2:
            # Corneal tear film arc & light transmission ray
            els.append(path(f"M 28 36 Q 64 {fmt(29.0 + sub * 0.8)} 100 36", fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
            els.append(path(arrow_d(64.0, 27.0, 64.0, 95.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.15, dash="3 2", role="detail"))
        else:
            els.append(path(arrow_d(30.0, 33.5, 98.0, 33.5, head=3.0), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    return els


# 10. Hydrodynamic Single-Cell & Cell-Pairing Microfluidic Trap Array
def render_10_single_cell_trap_array(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:u_cup_array, 1:heterotypic_pairing, 2:serpentine_bypass, 3:droplet_docking, 4:clonal_expansion
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(23.0, 28.0, 82.0, 72.0, rx=3.5, fill=WHITE, stroke=g["shade"], sw=1.1, role="detail"))
    # Inlet & outlet microfluidic manifold ports
    els.append(circle(20.5, 64.0, 2.5, fill=p["tint"], stroke=g["stroke"], sw=1.0, role="detail"))
    els.append(circle(107.5, 64.0, 2.5, fill=q["tint"], stroke=g["stroke"], sw=1.0, role="detail"))
    els.append(line(23.0, 34.0, 105.0, 34.0, stroke=g["tint"], sw=0.95, role="detail"))
    els.append(line(23.0, 94.0, 105.0, 94.0, stroke=g["tint"], sw=0.95, role="detail"))

    if mode in (0, 1, 3, 4):
        # Staggered U-shaped hydrodynamic capture cups facing incoming laminar flow
        rows = 3
        cols = 3
        cup_cmds: List[str] = []
        cells_a: List[Tuple[float, float]] = []
        cells_b: List[Tuple[float, float]] = []
        for row in range(rows):
            for col in range(cols):
                cx = 36.0 + col * 24.0 + (6.0 if row % 2 == 1 else 0.0) + (sub - 2) * 1.1
                cy = 42.0 + row * 22.0
                if cx > 96.0:
                    continue
                cup_cmds.append(
                    f"M {fmt(cx - 5.5)} {fmt(cy - 5.8)} L {fmt(cx + 3.0)} {fmt(cy - 5.8)} "
                    f"Q {fmt(cx + 6.5)} {fmt(cy - 5.8)} {fmt(cx + 6.5)} {fmt(cy - 1.5)} "
                    f"M {fmt(cx - 5.5)} {fmt(cy + 5.8)} L {fmt(cx + 3.0)} {fmt(cy + 5.8)} "
                    f"Q {fmt(cx + 6.5)} {fmt(cy + 5.8)} {fmt(cx + 6.5)} {fmt(cy + 1.5)}"
                )
                occ = (row * 3 + col + sub) % 5 != 0
                if occ:
                    cells_a.append((cx + 0.5, cy))
                    if mode == 1:
                        cells_b.append((cx - 4.2, cy))
                    elif mode == 4 and (row + col) % 2 == 0:
                        cells_b.append((cx - 3.5, cy - 2.6))
                        cells_b.append((cx - 3.5, cy + 2.6))
        els.append(path(" ".join(cup_cmds), fill="none", stroke=g["stroke"], sw=1.55, role="contour"))
        if cells_a:
            cr = 3.5 if mode != 3 else 4.2
            els.append(path(circles_d(cells_a, cr), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
            els.append(path(circles_d([(x + 0.8, y - 0.6) for x, y in cells_a], 1.25), fill=p["tint"], stroke="none"))
        if cells_b:
            els.append(path(circles_d(cells_b, 2.2), fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(path(arrow_d(25.0, 53.0, 102.0, 53.0, head=2.8) + " " + arrow_d(25.0, 75.0, 102.0, 75.0, head=2.8), fill="none", stroke=r["base"], sw=1.0, dash="3 2", role="detail"))
    else:
        # Serpentine bypass hydrodynamic trap channel (Tan-Takeuchi single-cell trapper)
        n_loops = 3
        d_cmds = ["M 26 42"]
        trap_pts: List[Tuple[float, float]] = []
        for k in range(n_loops):
            x0 = 26.0 + k * 25.0
            y_hi = 36.0 + sub * 1.4
            y_lo = 88.0 - sub * 1.4
            d_cmds.append(f"L {fmt(x0 + 11.0 + sub * 0.4)} {fmt(y_hi)} L {fmt(x0 + 20.0)} {fmt(y_lo)} L {fmt(x0 + 25.0)} {fmt(y_lo)}")
            trap_pts.append((x0 + 12.5 + sub * 0.3, 64.0 + (k - 1) * (2.6 + sub * 0.45)))
        els.append(path(" ".join(d_cmds), fill="none", stroke=p["tint"], sw=1.7, role="detail"))
        els.append(path(" ".join(d_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        for tx, ty in trap_pts:
            els.append(line(tx - 6.0, ty, tx + 6.0, ty, stroke=g["stroke"], sw=1.3, role="contour"))
            els.append(circle(tx, ty, 3.6, fill=q["base"], stroke=q["stroke"], sw=1.05, role="contour"))
        els.append(path(arrow_d(26.0, 94.0, 100.0, 94.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    return els


# ===========================================================================
# GROUP II: MICROFLUIDICS, CELL SORTING & FLUID CONTROL (Archetypes 11 - 20)
# ===========================================================================

# 11. Microfluidic Droplet Generators (T-junction, Flow-Focusing, Step-Emulsification)
def render_11_droplet_generator(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:t_junction, 1:flow_focusing, 2:step_emulsification, 3:double_emulsion, 4:cell_barcoding
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    # Corner microfluidic alignment fiducials / chip mounting holes
    els.append(circle(24.0, 28.0, 2.0, fill=WHITE, stroke=g["shade"], sw=0.9, role="detail"))
    els.append(circle(104.0, 28.0, 2.0, fill=WHITE, stroke=g["shade"], sw=0.9, role="detail"))
    els.append(circle(24.0, 100.0, 2.0, fill=WHITE, stroke=g["shade"], sw=0.9, role="detail"))
    els.append(circle(104.0, 100.0, 2.0, fill=WHITE, stroke=g["shade"], sw=0.9, role="detail"))

    if mode == 0:
        els.append(path(
            "M 22 54 L 44 54 L 44 27 L 56 27 L 56 54 L 106 54 L 106 72 L 22 72 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour",
        ))
        neck_x = 50.0 + sub * 1.4
        els.append(path(
            f"M 46 28 L 54 28 L 54 55 Q {fmt(neck_x + 7)} 58 {fmt(neck_x + 9)} 63 Q {fmt(neck_x + 6)} 68 48 66 Q 46 61 46 55 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour",
        ))
        dr = 4.2 + sub * 0.35
        dpts = [(70.0 + k * 14.0, 63.0) for k in range(3)]
        els.append(path(circles_d(dpts, dr), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(path(circles_d([(x - 1.1, 61.8) for x, _ in dpts], 1.1), fill=p["tint"], stroke="none"))
        els.append(path(arrow_d(24.0, 63.0, 41.0, 63.0, head=2.8) + " " + arrow_d(50.0, 30.0, 50.0, 48.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    elif mode in (1, 3, 4):
        els.append(path(
            "M 22 57 L 42 57 L 42 28 L 54 28 L 54 54 L 62 59 L 106 59 L 106 69 L 62 69 L 54 74 L 54 100 L 42 100 L 42 71 L 22 71 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour",
        ))
        els.append(path(
            f"M 23 60 L 48 60 L {fmt(57 + sub * 0.6)} 62.5 L {fmt(57 + sub * 0.6)} 65.5 L 48 68 L 23 68 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour",
        ))
        els.append(path(arrow_d(48.0, 31.0, 48.0, 52.0, head=2.6) + " " + arrow_d(48.0, 97.0, 48.0, 76.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
        dr = 3.5 + sub * 0.25
        dpts = [(69.0 + k * 12.0 + sub * 0.8, 64.0) for k in range(3)]
        els.append(path(circles_d(dpts, dr), fill=p["tint"] if mode in (3, 4) else p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        if mode == 3:
            els.append(path(circles_d(dpts, dr * 0.52), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        elif mode == 4:
            els.append(path(circles_d([(x - 1.2, 64.0) for x, _ in dpts], 1.4), fill=q["base"], stroke=q["stroke"], sw=0.8, role="detail"))
            els.append(path(circles_d([(x + 1.4, 64.0) for x, _ in dpts], 1.2), fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
        else:
            els.append(path(arrow_d(24.0, 64.0, 40.0, 64.0, head=2.6), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        els.append(rect(22.0, 56.0, 36.0, 16.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(58.0, 30.0, 46.0, 68.0, rx=4.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(path(
            f"M 24 60 L 58 60 Q {fmt(66 + sub * 1.1)} 60 {fmt(66 + sub * 1.1)} 64 Q {fmt(66 + sub * 1.1)} 68 58 68 L 24 68 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour",
        ))
        cloud = [(77.0 + (k % 3) * 9.5, 40.0 + (k // 3) * 11.0 + (k % 2) * 3.0) for k in range(6 + sub)]
        els.append(path(circles_d(cloud, 3.5), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
        els.append(path(arrow_d(26.0, 64.0, 53.0, 64.0, head=2.8), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


# 12. Deterministic Lateral Displacement (DLD) Pillar Arrays
def render_12_dld_pillar_array(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:circular_posts, 1:triangular_posts, 2:airfoil_posts, 3:i_shaped_posts, 4:dual_outlet_sort
    sub = idx % 5
    els: List[str] = []

    # Microfluidic sorting channel walls + bifurcated collection outlets
    els.append(path(
        "M 18 32 L 94 32 L 110 24 L 110 54 L 94 62 L 110 72 L 110 104 L 94 96 L 18 96 Z",
        fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour",
    ))
    # Inlet pre-filter pillar bar + dual outlet collection reservoirs
    els.append(line(22.0, 35.0, 22.0, 93.0, stroke=g["shade"], sw=1.05, dash="3 2", role="detail"))
    els.append(circle(105.0, 39.0, 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    els.append(circle(105.0, 88.0, 3.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Row-shifted pillar lattice
    cols = 4 if mode != 4 else 5
    rows = 3
    shift = 3.0 + sub * 0.65
    p_cmds: List[str] = []
    for c in range(cols):
        for rw in range(rows):
            px = (30.0 + c * 17.5) if mode != 4 else (29.0 + c * 14.5)
            py = 44.0 + rw * 18.0 + c * shift - 4.0
            if py < 37.0 or py > 91.0:
                continue
            if mode == 0:
                pr = 3.6
                p_cmds.append(
                    f"M {fmt(px - pr)} {fmt(py)} a {fmt(pr)} {fmt(pr)} 0 1 0 {fmt(2*pr)} 0 a {fmt(pr)} {fmt(pr)} 0 1 0 -{fmt(2*pr)} 0"
                )
            elif mode == 4:
                # Dual-stage cascaded DLD: smaller dense circular posts in first half, larger diamond posts in second
                if c < 2:
                    pr = 2.8
                    p_cmds.append(
                        f"M {fmt(px - pr)} {fmt(py)} a {fmt(pr)} {fmt(pr)} 0 1 0 {fmt(2*pr)} 0 a {fmt(pr)} {fmt(pr)} 0 1 0 -{fmt(2*pr)} 0"
                    )
                else:
                    p_cmds.append(poly_d(regular_polygon_pts(px, py, 3.9, 4, rot_deg=0.0), closed=True))
            elif mode == 1:
                pts = regular_polygon_pts(px, py, 4.3, 3, rot_deg=0.0)
                p_cmds.append(poly_d(pts, closed=True))
            elif mode == 2:
                p_cmds.append(f"M {fmt(px - 4.5)} {fmt(py)} Q {fmt(px)} {fmt(py - 4.2)} {fmt(px + 5.0)} {fmt(py)} Q {fmt(px)} {fmt(py + 3.0)} {fmt(px - 4.5)} {fmt(py)} Z")
            else:
                p_cmds.append(
                    f"M {fmt(px - 3.6)} {fmt(py - 3.6)} L {fmt(px + 3.6)} {fmt(py - 3.6)} L {fmt(px + 3.6)} {fmt(py - 1.4)} "
                    f"L {fmt(px + 1.4)} {fmt(py - 1.4)} L {fmt(px + 1.4)} {fmt(py + 1.4)} L {fmt(px + 3.6)} {fmt(py + 1.4)} "
                    f"L {fmt(px + 3.6)} {fmt(py + 3.6)} L {fmt(px - 3.6)} {fmt(py + 3.6)} L {fmt(px - 3.6)} {fmt(py + 1.4)} "
                    f"L {fmt(px - 1.4)} {fmt(py + 1.4)} L {fmt(px - 1.4)} {fmt(py - 1.4)} L {fmt(px - 3.6)} {fmt(py - 1.4)} Z"
                )
    els.append(path(" ".join(p_cmds), fill=g["tint"], stroke=g["stroke"], sw=1.1, role="contour"))

    zig_pts = [(22.0, 44.0), (36.0, 39.0), (50.0, 48.0), (66.0, 41.0), (82.0, 47.0), (101.0, 39.0)]
    els.append(path(smooth_d(zig_pts), fill="none", stroke=q["stroke"], sw=1.25, dash="3 2", role="detail"))
    els.append(path(circles_d([(24.0, 44.0), (50.0, 48.0), (96.0, 40.0)], 2.0), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))

    bump_pts = [(22.0, 56.0), (42.0, 62.0), (62.0, 70.0), (82.0, 80.0), (101.0, 88.0)]
    els.append(path(smooth_d(bump_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(circles_d([(25.0, 57.0), (62.0, 70.0), (96.0, 86.0)], 3.7), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    els.append(path(arrow_d(18.0, 64.0, 26.0, 64.0, head=2.5), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    return els


# 13. Inertial Spiral Dean-Flow Cell Sorters
def render_13_spiral_dean_sorter(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:archimedean_spiral, 1:trapezoidal_dean_inset, 2:bifurcated_ctc_sort, 3:double_spiral, 4:cascaded_sheath
    sub = idx % 5
    els: List[str] = []

    # PDMS square chip substrate frame
    els.append(rect(18.0, 18.0, 92.0, 92.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))

    cx, cy = 62.0, 64.0
    turns = 2.15 + sub * 0.16
    r_in = 10.0 + sub * 0.65
    r_out = 38.0
    n_pts = 56
    outer_pts: List[Tuple[float, float]] = []
    inner_pts: List[Tuple[float, float]] = []
    mid_pts: List[Tuple[float, float]] = []
    for k in range(n_pts):
        u = k / (n_pts - 1)
        th = u * turns * 2.0 * math.pi + (0.4 * sub)
        rm = r_in + u * (r_out - r_in)
        outer_pts.append((cl(cx + (rm + 2.7) * math.cos(th)), cl(cy + (rm + 2.7) * math.sin(th))))
        inner_pts.append((cl(cx + (rm - 2.7) * math.cos(th)), cl(cy + (rm - 2.7) * math.sin(th))))
        mid_pts.append((cl(cx + rm * math.cos(th)), cl(cy + rm * math.sin(th))))

    els.append(path(poly_d(outer_pts + list(reversed(inner_pts)), closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(mid_pts[0][0], mid_pts[0][1], 3.8, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))

    ex, ey = mid_pts[-1]
    o1x, o1y = cl(ex + 9.0, 22.0, 106.0), cl(ey - 8.0, 22.0, 106.0)
    o2x, o2y = cl(ex + 9.0, 22.0, 106.0), cl(ey + 8.0, 22.0, 106.0)
    els.append(path(f"M {fmt(ex)} {fmt(ey)} L {fmt(o1x)} {fmt(o1y)} M {fmt(ex)} {fmt(ey)} L {fmt(o2x)} {fmt(o2y)}", fill="none", stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(circle(o1x, o1y, 2.8, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    els.append(circle(o2x, o2y, 2.8, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))

    lg_pts = [inner_pts[int(n_pts * f)] for f in (0.45, 0.65, 0.85, 0.96)]
    sm_pts = [outer_pts[int(n_pts * f)] for f in (0.48, 0.70, 0.90)]
    els.append(path(circles_d(lg_pts, 2.7), fill=q["base"], stroke=q["stroke"], sw=0.95, role="contour"))
    els.append(path(circles_d(sm_pts, 1.6), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))

    if mode == 1:
        els.append(polygon([(80.0, 20.0), (108.0, 23.0), (108.0, 39.0), (80.0, 42.0)], fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(94.0, 27.5, 8.5, 3.0, fill="none", stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(94.0, 34.5, 8.5, 3.0, fill="none", stroke=q["stroke"], sw=1.0, role="detail"))
    elif mode == 2:
        # 3-way trifurcated CTC / WBC / RBC outlet wedge + zoom badge in lower-left corner
        els.append(line(ex, ey, cl(ex + 10.0, 22.0, 106.0), ey, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(rect(21.0, 84.0, 22.0, 21.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.1, role="contour"))
        els.append(circle(29.0, 94.5, 4.2, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(circle(37.5, 91.0, 2.0, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(circle(37.5, 98.0, 2.0, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        els.append(path(smooth_d(mid_pts[::2]), fill="none", stroke=r["stroke"], sw=1.05, dash="3 2", role="detail"))
    elif mode == 4:
        els.append(circle(cl(mid_pts[0][0] - 8.5, 22.0, 106.0), cl(mid_pts[0][1], 22.0, 106.0), 3.0, fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
        els.append(line(cl(mid_pts[0][0] - 5.5, 22.0, 106.0), mid_pts[0][1], mid_pts[0][0] - 3.5, mid_pts[0][1], stroke=q["stroke"], sw=1.1, role="detail"))
    return els


# 14. Acoustofluidic & Dielectrophoretic (DEP) Traps
def render_14_acoustofluidic_dep_trap(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:saw_idt_focusing, 1:saw_tilted_sorting, 2:dep_quadrupole_trap, 3:dep_interdigitated_array, 4:bulk_acoustic_node
    sub = idx % 5
    els: List[str] = []

    if mode in (0, 1):
        # Surface Acoustic Wave (SAW) microchannel + opposed gold IDT combs
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=5.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(22.0, 46.0, 84.0, 36.0, rx=2.5, fill=WHITE, stroke=p["stroke"], sw=1.25, role="contour"))
        n_fing = 6 + sub
        idt_cmds: List[str] = []
        for k in range(n_fing):
            fx = 32.0 + k * (64.0 / max(1, n_fing - 1))
            tilt = (4.5 if mode == 1 else 0.0)
            idt_cmds.append(f"M {fmt(fx)} 27 L {fmt(fx + tilt)} 42 M {fmt(fx)} 101 L {fmt(fx - tilt)} 86")
        els.append(path(" ".join(idt_cmds), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
        els.append(line(30.0, 27.0, 98.0, 27.0, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        els.append(line(30.0, 101.0, 98.0, 101.0, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))

        w1 = wave_pts(26.0, 102.0, 64.0, 10.5, 2.5 + sub * 0.25, n=26)
        w2 = wave_pts(26.0, 102.0, 64.0, -10.5, 2.5 + sub * 0.25, n=26)
        els.append(path(smooth_d(w1), fill="none", stroke=p["base"], sw=1.05, dash="3 2", role="detail"))
        els.append(path(smooth_d(w2), fill="none", stroke=p["base"], sw=1.05, dash="3 2", role="detail"))
        cpts = [(32.0 + k * 15.0, 56.0 + k * 3.5) for k in range(5)] if mode == 1 else [(32.0 + k * 16.0, 64.0) for k in range(5)]
        els.append(path(circles_d(cpts, 3.0), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
    elif mode == 4:
        # Bulk Acoustic Wave (BAW) silicon-glass microfluidic resonator cross-section + bottom PZT piezo slab
        els.append(rect(18.0, 24.0, 92.0, 14.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))  # Glass reflector lid
        els.append(rect(18.0, 38.0, 92.0, 42.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))  # Etched silicon body
        els.append(rect(34.0, 38.0, 60.0, 30.0, rx=1.5, fill=WHITE, stroke=p["stroke"], sw=1.25, role="contour"))     # Resonant channel cavity
        els.append(rect(24.0, 82.0, 80.0, 18.0, rx=3.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))  # PZT transducer
        # Half-wavelength horizontal pressure node across cavity width
        n_nodes = 1 + (sub % 2)
        for k in range(n_nodes):
            nx = 64.0 if n_nodes == 1 else (49.0 + k * 30.0)
            els.append(line(nx, 39.0, nx, 67.0, stroke=q["stroke"], sw=1.05, dash="2.5 2", role="detail"))
            els.append(path(circles_d([(nx, 46.0 + sub * 1.1), (nx, 56.0 + sub * 0.8)], 3.0), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(40.0, 53.0, 58.0, 53.0, head=2.6) + " " + arrow_d(88.0, 53.0, 70.0, 53.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(path(arrow_d(64.0, 82.0, 64.0, 70.0, head=2.6), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="detail"))
    elif mode == 2:
        # Quadrupole hyperboloid DEP electrode trap
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=7.0, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        gap = 12.0 + sub * 1.4
        quads = [
            [(22.0, 48.0), (64.0 - gap, 60.0), (64.0 - gap, 68.0), (22.0, 80.0)],
            [(106.0, 48.0), (64.0 + gap, 60.0), (64.0 + gap, 68.0), (106.0, 80.0)],
            [(48.0, 22.0), (60.0, 64.0 - gap), (68.0, 64.0 - gap), (80.0, 22.0)],
            [(48.0, 106.0), (60.0, 64.0 + gap), (68.0, 64.0 + gap), (80.0, 106.0)],
        ]
        for idx_q, qpts in enumerate(quads):
            col = PALETTES["muted_ochre"]["base"] if idx_q % 2 == 0 else PALETTES["muted_ochre"]["tint"]
            els.append(polygon(qpts, fill=col, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        rr_eq = gap * 0.72
        els.append(path(
            f"M {fmt(64.0 - rr_eq)} 64 a {fmt(rr_eq)} {fmt(rr_eq)} 0 1 0 {fmt(2*rr_eq)} 0 a {fmt(rr_eq)} {fmt(rr_eq)} 0 1 0 -{fmt(2*rr_eq)} 0",
            fill="none", stroke=p["base"], sw=1.0, dash="2.5 2", role="detail",
        ))
        els.append(circle(64.0, 64.0, 4.6, fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
        # Corner AC phase contact pads (+V / -V)
        els.append(path(circles_d([(26.0, 26.0), (102.0, 26.0), (26.0, 102.0), (102.0, 102.0)], 2.6), fill=g["tint"], stroke=g["stroke"], sw=0.95, role="detail"))
    else:
        # Interdigitated planar DEP electrode array separating pDEP vs nDEP subpopulations
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        # Top & bottom AC collector bus bars
        els.append(rect(24.0, 26.0, 80.0, 4.5, rx=1.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="contour"))
        els.append(rect(24.0, 97.5, 80.0, 4.5, rx=1.2, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="contour"))
        n_bar = 6 + sub
        b_cmds: List[str] = []
        for k in range(n_bar):
            bx = 28.0 + k * (72.0 / max(1, n_bar - 1))
            if k % 2 == 0:
                b_cmds.append(f"M {fmt(bx)} 30.5 L {fmt(bx)} 84")
            else:
                b_cmds.append(f"M {fmt(bx)} 44 L {fmt(bx)} 97.5")
        els.append(path(" ".join(b_cmds), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.55, role="contour"))
        pdep = [(28.0 + k * 15.0, 56.0 + sub * 0.9) for k in range(4)]
        ndep = [(36.0 + k * 15.0, 74.0 - sub * 0.9) for k in range(4)]
        els.append(path(circles_d(pdep, 2.8), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
        els.append(path(circles_d(ndep, 2.3), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(path(arrow_d(23.0, 64.0, 104.0, 64.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.05, dash="3 2", role="detail"))
        els.append(circle(21.0, 64.0, 2.2, fill=p["tint"], stroke=g["stroke"], sw=0.9, role="detail"))
    return els


# 15. Quake Pneumatic Push-Down Microvalves & Peristaltic Micropumps
def render_15_quake_valve_pump(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:pushdown_open, 1:pushdown_closed, 2:pushup_valve, 3:peristaltic_3valve_pump, 4:multiplexer_matrix
    sub = idx % 5
    els: List[str] = []

    if mode in (0, 1, 2):
        # Cross-sectional PDMS dual-layer elastomeric valve schematic
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        # Glass substrate baseplate under PDMS chip
        els.append(rect(18.0, 98.0, 92.0, 8.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        # Pneumatic port fitting on top
        els.append(rect(57.0, 17.0, 14.0, 6.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        y_mem = 61.0 + (sub - 2) * 1.2
        els.append(rect(36.0, 28.0, 56.0, y_mem - 30.0, rx=6.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(path(
            f"M 24 98 L 24 76 Q 24 {fmt(y_mem + 3)} 42 {fmt(y_mem + 3)} L 86 {fmt(y_mem + 3)} Q 104 {fmt(y_mem + 3)} 104 76 L 104 98 Z",
            fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour",
        ))
        defl = 0.0 if mode == 0 else (26.0 + sub * 1.4 if mode == 1 else -14.0 - sub * 1.2)
        els.append(path(
            f"M 36 {fmt(y_mem)} Q 64 {fmt(y_mem + defl)} 92 {fmt(y_mem)}",
            fill=q["base"] if mode == 1 else "none", stroke=g["stroke"], sw=1.55, role="contour",
        ))
        # Left & right flow inlet/outlet port markers
        els.append(circle(21.5, 86.0, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(106.5, 86.0, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        if mode == 1:
            els.append(path(arrow_d(52.0, 34.0, 52.0, 55.0, head=2.8) + " " + arrow_d(76.0, 34.0, 76.0, 55.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        elif mode == 0:
            els.append(path(arrow_d(30.0, 82.0, 98.0, 82.0, head=3.2), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        else:
            els.append(path(arrow_d(64.0, 92.0, 64.0, 66.0, head=3.2), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
    elif mode == 3:
        # 3-valve sequential Quake peristaltic micropump (top view with distinct pinched geometry per phase!)
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(22.0, 57.0, 84.0, 14.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        states = [(1, 0, 0), (1, 1, 0), (0, 1, 1), (0, 0, 1), (1, 0, 1)][sub]
        for k, closed in enumerate(states):
            vx = 40.0 + k * 24.0
            els.append(rect(vx - 5.0, 29.0, 10.0, 70.0, rx=3.0, fill=q["base"] if closed else WHITE, stroke=q["stroke"], sw=1.2, role="contour"))
            els.append(rect(vx - 5.5, 56.5, 11.0, 15.0, rx=2.0, fill=r["base"] if closed else p["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
            if closed:
                # Geometric X-seal on closed valve pad so actuation pattern is structurally unambiguous!
                els.append(path(f"M {fmt(vx - 3.5)} 59 L {fmt(vx + 3.5)} 69 M {fmt(vx + 3.5)} 59 L {fmt(vx - 3.5)} 69", fill="none", stroke=WHITE, sw=1.1, role="detail"))
        els.append(path(arrow_d(25.0, 64.0, 103.0, 64.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    else:
        # Binary microfluidic multiplexer valve array (4 flow rows x 3 control columns)
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        for r_i in range(4):
            ry = 34.0 + r_i * 19.0
            els.append(rect(23.0, ry - 3.0, 82.0, 6.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        mux_addr = [(0, 1, 2), (1, 2, 3), (2, 3, 0), (3, 0, 1), (0, 2, 3)][sub]
        for c_i in range(3):
            cx = 40.0 + c_i * 24.0
            els.append(rect(cx - 3.0, 27.0, 6.0, 74.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.05, role="detail"))
            active_r = mux_addr[c_i]
            ry = 34.0 + active_r * 19.0
            els.append(rect(cx - 4.5, ry - 4.5, 9.0, 9.0, rx=2.0, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
    return els


# 16. Serpentine & Staggered Herringbone Micromixers
def render_16_micromixer(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:serpentine_mixer, 1:staggered_herringbone, 2:tesla_valve_mixer, 3:split_recombine, 4:y_diffusion_h_filter
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        n_turns = 3 + sub  # 3, 4, 5, 6, 7 unique turns!
        y_pts = [30.0 + k * (68.0 / n_turns) for k in range(n_turns + 1)]
        s_cmds = [f"M 28 {fmt(y_pts[0])}"]
        for k, yv in enumerate(y_pts):
            x_end = 98.0 if k % 2 == 0 else 30.0
            s_cmds.append(f"L {fmt(x_end)} {fmt(yv)}")
            if k < len(y_pts) - 1:
                s_cmds.append(f"L {fmt(x_end)} {fmt(y_pts[k + 1])}")
        els.append(path(" ".join(s_cmds), fill="none", stroke=g["stroke"], sw=1.75, role="contour"))
        els.append(path(" ".join(s_cmds), fill="none", stroke=p["base"], sw=1.1, dash="4 2", role="detail"))
        # Y-inlet legs + ports
        els.append(line(24.0, 26.0, 29.0, 30.0, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(24.0, 36.0, 29.0, 30.0, stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(circle(24.0, 26.0, 3.3, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(circle(24.0, 36.0, 3.3, fill=q["base"], stroke=q["stroke"], sw=1.05, role="contour"))
        ox = 98.0 if n_turns % 2 == 0 else 30.0
        els.append(circle(ox, y_pts[-1], 3.8, fill=r["base"], stroke=r["stroke"], sw=1.1, role="contour"))
    elif mode == 1:
        els.append(rect(18.0, 36.0, 92.0, 56.0, rx=5.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(22.0, 44.0, 42.0, 20.0, rx=1.5, fill=p["tint"], stroke="none"))
        els.append(rect(22.0, 64.0, 42.0, 20.0, rx=1.5, fill=q["tint"], stroke="none"))
        els.append(rect(64.0, 44.0, 42.0, 40.0, rx=1.5, fill=r["tint"], stroke="none"))
        els.append(rect(22.0, 44.0, 84.0, 40.0, rx=2.5, fill="none", stroke=g["stroke"], sw=1.35, role="contour"))
        n_chev = 6 + sub
        c_cmds: List[str] = []
        for k in range(n_chev):
            cx = 28.0 + k * (70.0 / max(1, n_chev - 1))
            vy = 56.0 if (k // 3) % 2 == 0 else 72.0
            c_cmds.append(f"M {fmt(cx)} 46 L {fmt(cx + 6.5)} {fmt(vy)} L {fmt(cx)} 82")
        els.append(path(" ".join(c_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(25.0, 64.0, 102.0, 64.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        els.append(circle(21.0, 54.0, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(21.0, 74.0, 2.3, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(107.0, 64.0, 2.5, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 2:
        els.append(rect(18.0, 28.0, 92.0, 72.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(line(23.0, 64.0, 105.0, 64.0, stroke=p["stroke"], sw=1.55, role="contour"))
        n_loops = 3 + (sub // 2)  # 3, 3, 4, 4, 5
        arc_h = 20.0 + (sub % 3) * 3.0
        for k in range(n_loops):
            lx = 30.0 + k * (62.0 / n_loops)
            sign = -1.0 if k % 2 == 0 else 1.0
            els.append(path(
                f"M {fmt(lx)} 64 C {fmt(lx - 3)} {fmt(64 + sign * arc_h)}, {fmt(lx + 15)} {fmt(64 + sign * arc_h)}, {fmt(lx + 14)} 64",
                fill=q["tint"], stroke=q["stroke"], sw=1.3, role="contour",
            ))
        els.append(path(arrow_d(25.0, 64.0, 103.0, 64.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        els.append(circle(22.0, 64.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(106.0, 64.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    elif mode == 3:
        els.append(rect(18.0, 26.0, 92.0, 76.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        n_dia = 3 + (sub // 2)
        dw = 72.0 / n_dia
        h_d = 14.0 + sub * 1.4
        for k in range(n_dia):
            dx0 = 28.0 + k * dw
            dxm = dx0 + dw * 0.5
            dx1 = dx0 + dw
            els.append(polygon([(dx0, 64.0), (dxm, 64.0 - h_d), (dx1, 64.0), (dxm, 64.0 + h_d)], fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(polygon([(dx0 + 4.5, 64.0), (dxm, 64.0 - h_d + 6.0), (dx1 - 4.5, 64.0), (dxm, 64.0 + h_d - 6.0)], fill=g["tint"], stroke=g["stroke"], sw=1.0, role="detail"))
        els.append(circle(24.0, 64.0, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(circle(104.0, 64.0, 3.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
    else:
        # H-filter laminar diffusion extractor
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path(
            "M 24 30 L 38 48 L 90 48 L 104 30 M 24 98 L 38 80 L 90 80 L 104 98",
            fill="none", stroke=g["stroke"], sw=1.45, role="contour",
        ))
        els.append(rect(38.0, 48.0, 52.0, 16.0, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(38.0, 64.0, 52.0, 16.0, rx=1.0, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
        dpts = [(45.0 + k * 9.0, 55.0 + k * (2.2 + sub * 0.25)) for k in range(5)]
        els.append(path(circles_d(dpts, 2.0), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(42.0, 54.0, 86.0, 74.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.1, dash="2.5 2", role="detail"))
        els.append(circle(24.0, 30.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(24.0, 98.0, 2.8, fill=q["base"], stroke=q["stroke"], sw=0.95, role="detail"))
        els.append(circle(104.0, 30.0, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(104.0, 98.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
    return els


# 17. Christmas-Tree Concentration Gradient Generators
def render_17_christmas_tree_gradient(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:linear_2inlet, 1:parabolic_3inlet, 2:drug_dose_cells, 3:dual_opposing, 4:log_dilution_tree
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 18.0, 92.0, 92.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))

    if mode == 3:
        # Opposing morphogen counter-gradient (dual top & bottom trees converging on central cell chamber)
        els.append(rect(24.0, 54.0, 80.0, 20.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        n_b = 4 + (sub % 3)
        bw = 76.0 / n_b
        for k in range(n_b):
            bx = 26.0 + k * bw
            els.append(rect(bx, 55.5, bw, 8.5, rx=0.5, fill=p["base"] if k < n_b // 2 else p["tint"], stroke="none"))
            els.append(rect(bx, 64.0, bw, 8.5, rx=0.5, fill=q["tint"] if k < n_b // 2 else q["base"], stroke="none"))
        # Top & bottom pyramidal distribution lines
        sp_top = 42.0 + sub * 3.0
        els.append(path(
            f"M 46 24 L 46 34 M 82 24 L 82 34 M {fmt(64 - sp_top*0.5)} 34 L {fmt(64 + sp_top*0.5)} 34 "
            f"M 34 34 L 34 54 M 64 34 L 64 54 M 94 34 L 94 54 "
            f"M 46 104 L 46 94 M 82 104 L 82 94 M {fmt(64 - sp_top*0.5)} 94 L {fmt(64 + sp_top*0.5)} 94 "
            f"M 34 74 L 34 94 M 64 74 L 64 94 M 94 74 L 94 94",
            fill="none", stroke=g["stroke"], sw=1.25, role="contour",
        ))
        els.append(circle(46.0, 24.0, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(circle(82.0, 24.0, 3.0, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(circle(46.0, 104.0, 3.0, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(circle(82.0, 104.0, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(30.0, 60.0, 96.0, 60.0, head=2.5) + " " + arrow_d(96.0, 68.0, 30.0, 68.0, head=2.5), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        return els

    n_in = 3 if mode == 1 else 2
    n_tiers = 3 + (sub % 2)
    y_top = 26.0
    y_bot = 82.0
    tier_h = (y_bot - y_top) / n_tiers

    net_cmds: List[str] = []
    prev_xs: List[float] = []
    for t in range(n_tiers + 1):
        n_nodes = n_in + t
        span = min(74.0, 20.0 + t * 17.5 + sub * 1.4)
        xs = [64.0 - span * 0.5 + k * (span / max(1, n_nodes - 1)) for k in range(n_nodes)]
        yt = y_top + t * tier_h
        if t == 0:
            for ix, x in enumerate(xs):
                ip = p if ix == 0 else (q if ix == len(xs) - 1 else r)
                els.append(circle(x, yt - 2.0, 3.2, fill=ip["base"], stroke=ip["stroke"], sw=1.0, role="contour"))
        else:
            y_bar = yt - tier_h * 0.55
            net_cmds.append(f"M {fmt(xs[0])} {fmt(y_bar)} L {fmt(xs[-1])} {fmt(y_bar)}")
            for px in prev_xs:
                net_cmds.append(f"M {fmt(px)} {fmt(yt - tier_h)} L {fmt(px)} {fmt(y_bar)}")
            for nx in xs:
                ym1 = y_bar + tier_h * 0.18
                ym2 = y_bar + tier_h * 0.36
                net_cmds.append(
                    f"M {fmt(nx)} {fmt(y_bar)} L {fmt(nx - 2.2)} {fmt(ym1)} "
                    f"L {fmt(nx + 2.2)} {fmt(ym2)} L {fmt(nx)} {fmt(yt)}"
                )
        prev_xs = xs

    els.append(path(" ".join(net_cmds), fill="none", stroke=g["stroke"], sw=1.25, role="contour"))

    n_bands = len(prev_xs)
    bx0, bx1 = prev_xs[0] - 5.0, prev_xs[-1] + 5.0
    bw = (bx1 - bx0) / n_bands
    band_cols = [p["stroke"], p["shade"], p["base"], p["tint"], WHITE, q["tint"], q["base"]]
    for k in range(n_bands):
        col = band_cols[min(len(band_cols) - 1, int(k * (len(band_cols) - 1) / max(1, n_bands - 1)))]
        els.append(rect(bx0 + k * bw, y_bot, bw, 20.0, rx=0.5, fill=col, stroke="none"))
    els.append(rect(bx0, y_bot, bx1 - bx0, 20.0, rx=2.5, fill="none", stroke=g["stroke"], sw=1.35, role="contour"))

    if mode == 2:
        cpts = [(bx0 + (k + 0.5) * bw, y_bot + 10.0) for k in range(n_bands)]
        els.append(path(circles_d(cpts, 2.2), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 4:
        lpts = [(bx0 + 3.0 + (bx1 - bx0 - 6.0) * (k / 10.0), y_bot + 17.0 - 13.0 * math.exp(-0.35 * k)) for k in range(11)]
        els.append(path(smooth_d(lpts), fill="none", stroke=r["stroke"], sw=1.3, role="contour"))
    return els


# 18. Digital Electrowetting-on-Dielectric (EWOD) Droplet Arrays
def render_18_ewod_digital_microfluidics(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:translate, 1:merge_react, 2:split_dispense, 3:reservoir_routing, 4:cross_section_contact_angle
    sub = idx % 5
    els: List[str] = []

    if mode == 4:
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(22.0, 30.0, 84.0, 6.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.15, role="contour"))
        els.append(rect(22.0, 80.0, 84.0, 6.0, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        act = 1 + (sub % 2)
        for k in range(3):
            ex = 25.0 + k * 27.0
            els.append(rect(ex, 87.0, 24.0, 9.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"] if k == act else g["tint"], stroke=g["stroke"], sw=1.15, role="contour"))
        dx = 52.0 + (sub * 4.5)
        els.append(path(
            f"M {fmt(dx - 16)} 80 Q {fmt(dx - 18)} 48 {fmt(dx)} 46 Q {fmt(dx + 22)} 48 {fmt(dx + 18)} 80 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour",
        ))
        els.append(path(arrow_d(dx - 6.0, 63.0, dx + 13.0, 63.0, head=3.2), fill="none", stroke=WHITE, sw=1.25, role="detail"))
        return els

    # Top-view EWOD electrode array board (5x4 electrode grid)
    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    cols, rows = 5, 4
    pad = 14.5
    x0, y0 = 27.5, 34.5
    if mode == 0:
        tr_pos = [(0, 1), (1, 1), (2, 1), (3, 1), (2, 2)][sub]
        active_set = {tr_pos, (min(4, tr_pos[0] + 1), tr_pos[1])}
    elif mode == 1:
        active_set = {(2, 1 + (sub % 2))}
    elif mode == 2:
        active_set = {(1, sub % 3), (3, sub % 3)}
    else:
        active_set = {(0, 1), (1, 1), (1 + (sub % 3), 1 + (sub // 3))}

    for rw in range(rows):
        for cl_i in range(cols):
            px = x0 + cl_i * pad
            py = y0 + rw * pad
            is_act = (cl_i, rw) in active_set
            els.append(rect(
                px, py, pad - 2.0, pad - 2.0, rx=1.8,
                fill=PALETTES["muted_ochre"]["tint"] if is_act else WHITE,
                stroke=PALETTES["muted_ochre"]["stroke"] if is_act else g["shade"],
                sw=1.2 if is_act else 0.9,
                role="contour" if is_act else "detail",
            ))

    if mode == 0:
        cx1 = x0 + tr_pos[0] * pad + 6.2
        cy1 = y0 + tr_pos[1] * pad + 6.2
        els.append(circle(cx1, cy1, 4.8 + sub * 0.25, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path(arrow_d(cx1 + 3.0, cy1, cl(cx1 + pad, 24.0, 102.0), cy1, head=3.0), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
    elif mode == 1:
        # Two droplets merging progressively closer across sub=0..4
        cy = y0 + (1.2 + (sub % 2) * 0.7) * pad + 5.0
        sep = (1.1 - sub * 0.14) * pad
        cxm = x0 + 2.0 * pad + 6.2
        els.append(circle(cxm - sep, cy, 4.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(cxm + sep, cy, 4.6, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(cxm - sep, cy - 8.0, cxm - 2.0, cy - 8.0, head=2.4) + " " + arrow_d(cxm + sep, cy - 8.0, cxm + 2.0, cy - 8.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    elif mode == 2:
        # Dumbbell droplet neck thinning & splitting across sub=0..4
        cy = y0 + (sub % 3) * pad + 6.2
        neck = 2.6 - sub * 0.42
        els.append(path(
            f"M {fmt(x0 + 1.2 * pad)} {fmt(cy - 4.5)} Q {fmt(x0 + 2.4 * pad)} {fmt(cy - neck)} {fmt(x0 + 3.6 * pad)} {fmt(cy - 4.5)} "
            f"A 4.5 4.5 0 0 1 {fmt(x0 + 3.6 * pad)} {fmt(cy + 4.5)} "
            f"Q {fmt(x0 + 2.4 * pad)} {fmt(cy + neck)} {fmt(x0 + 1.2 * pad)} {fmt(cy + 4.5)} "
            f"A 4.5 4.5 0 0 1 {fmt(x0 + 1.2 * pad)} {fmt(cy - 4.5)} Z",
            fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour",
        ))
        els.append(path(double_arrow_d(x0 + 1.4 * pad, cl(cy + 9.0, 26.0, 102.0), x0 + 3.4 * pad, cl(cy + 9.0, 26.0, 102.0), head=2.8), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    else:
        # Reservoir dispensing droplets at distinct routed coordinates per sub=0..4
        els.append(rect(x0 - 2.0, y0 + pad - 2.0, 16.0, 18.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        dx = x0 + (1 + (sub % 3)) * pad + 6.2
        dy = y0 + (1 + (sub // 3)) * pad + 6.2
        els.append(circle(dx, dy, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(x0 + 3 * pad + 6.2, y0 + (2 + (sub % 2)) * pad + 6.2, 4.0, fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
    return els


# 19. Capillary Paper Microfluidics & Lateral Flow Diagnostic Chip
def render_19_capillary_paper_microfluidics(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:radial_muPAD, 1:branched_colorimetric, 2:lateral_flow_strip, 3:capillary_stop_valve, 4:origami_3d_mupad
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        els.append(circle(64.0, 64.0, 44.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        n_arm = 4 + (sub % 3)
        for k in range(n_arm):
            ang = math.radians(-90.0 + 360.0 * k / n_arm + sub * 10.0)
            tx = cl(64.0 + 30.0 * math.cos(ang), 24.0, 104.0)
            ty = cl(64.0 + 30.0 * math.sin(ang), 24.0, 104.0)
            els.append(line(64.0, 64.0, tx, ty, stroke=WHITE, sw=1.75, role="contour"))
            els.append(line(64.0, 64.0, tx, ty, stroke=p["stroke"], sw=1.05, role="detail"))
            zpal = p if k % 3 == 0 else (q if k % 3 == 1 else r)
            els.append(circle(tx, ty, 7.2, fill=zpal["base"], stroke=zpal["stroke"], sw=1.2, role="contour"))
        els.append(circle(64.0, 64.0, 9.5, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 64.0, 4.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == 1:
        els.append(rect(22.0, 18.0, 84.0, 92.0, rx=5.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path(
            "M 59 102 L 59 68 L 36 52 L 36 38 L 44 38 L 44 50 L 60 60 L 60 38 L 68 38 L 68 60 L 84 50 L 84 38 L 92 38 L 92 52 L 69 68 L 69 102 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour",
        ))
        pads = [(40.0, 33.0, p), (64.0, 33.0, q), (88.0, 33.0, r)]
        for k, (px, py, pp) in enumerate(pads):
            pr = 6.2 + sub * 0.45 + (0.6 if k == 1 else 0.0)
            els.append(circle(px, py, pr, fill=pp["base"], stroke=pp["stroke"], sw=1.15, role="contour"))
            els.append(circle(px, py, pr * 0.42, fill=pp["tint"], stroke="none"))
        els.append(rect(56.0, 94.0, 16.0, 9.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(path(arrow_d(64.0, 92.0, 64.0, 72.0 - sub * 1.4, head=3.0), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    elif mode == 2:
        els.append(rect(18.0, 40.0, 92.0, 48.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(circle(31.0, 64.0, 7.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(31.0, 64.0, 3.0, fill=p["base"], stroke="none"))
        els.append(rect(46.0, 52.0, 44.0, 24.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        t_pos = 56.0 + sub * 1.8
        els.append(rect(t_pos, 54.0, 4.2, 20.0, rx=1.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))
        els.append(rect(78.0, 54.0, 4.2, 20.0, rx=1.0, fill=q["base"], stroke=q["stroke"], sw=0.95, role="contour"))
        els.append(rect(94.0, 50.0, 11.0, 28.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path(arrow_d(35.0, 64.0, 45.0, 64.0, head=2.5), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Grip ribs on cassette housing
        els.append(line(24.0, 46.0, 40.0, 46.0, stroke=g["shade"], sw=1.0, role="detail"))
        els.append(line(24.0, 82.0, 40.0, 82.0, stroke=g["shade"], sw=1.0, role="detail"))
    elif mode == 3:
        els.append(rect(18.0, 28.0, 92.0, 72.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path(
            "M 23 59 L 54 59 L 60 50 L 72 50 L 78 59 L 105 59 L 105 69 L 78 69 L 72 78 L 60 78 L 54 69 L 23 69 Z",
            fill=WHITE, stroke=g["stroke"], sw=1.3, role="contour",
        ))
        men_x = 55.0 + sub * 3.8
        els.append(path(f"M 24 60 L {fmt(men_x)} 60 Q {fmt(men_x + 4.5)} 64 {fmt(men_x)} 68 L 24 68 Z", fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(28.0, 64.0, men_x - 2.0, 64.0, head=2.6), fill="none", stroke=WHITE, sw=1.1, role="detail"))
        # Capillary burst-valve geometric constriction markers & inlet/vent ports
        els.append(circle(24.0, 64.0, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(104.0, 64.0, 2.5, fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(line(66.0, 44.0, 66.0, 49.0, stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(line(66.0, 79.0, 66.0, 84.0, stroke=r["stroke"], sw=1.2, role="detail"))
    else:
        for layer in range(3):
            y_off = 32.0 + layer * 22.0 + (sub - 2) * 0.9
            lpal = p if layer == 0 else (q if layer == 1 else r)
            els.append(polygon(
                [(28.0, y_off + 8.0), (64.0, y_off - 4.0), (100.0, y_off + 8.0), (64.0, y_off + 20.0)],
                fill=lpal["tint"], stroke=lpal["stroke"], sw=1.3, role="contour",
            ))
            els.append(circle(64.0, y_off + 8.0, 4.0, fill=lpal["base"], stroke=lpal["stroke"], sw=0.95, role="detail"))
            els.append(circle(48.0, y_off + 8.0, 2.0, fill=WHITE, stroke=lpal["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(64.0, 42.0, 64.0, 82.0, head=3.0), fill="none", stroke=g["stroke"], sw=1.2, dash="2.5 2", role="detail"))
    return els


# 20. Centrifugal Lab-on-a-Disc (CD) Microfluidic Assay Platform
def render_20_centrifugal_lab_on_disc(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:plasma_separation, 1:siphon_valving, 2:aliquoting_chambers, 3:elisa_disc, 4:spin_lysis
    sub = idx % 5
    els: List[str] = []

    els.append(circle(64.0, 64.0, 45.0, fill=g["tint"], stroke=g["stroke"], sw=1.5, role="contour"))
    els.append(circle(64.0, 64.0, 9.5, fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))

    n_sec = 3 if mode in (0, 1) else (4 if mode in (2, 4) else 5)
    base_rot = sub * 14.0
    for k in range(n_sec):
        ang = math.radians(-90.0 + 360.0 * k / n_sec + base_rot)
        a_next = math.radians(-90.0 + 360.0 * k / n_sec + base_rot + (28.0 if mode == 1 else 20.0))
        ix, iy = cl(64.0 + 18.0 * math.cos(ang)), cl(64.0 + 18.0 * math.sin(ang))
        ox, oy = cl(64.0 + 35.0 * math.cos(a_next)), cl(64.0 + 35.0 * math.sin(a_next))
        if mode == 1:
            # Siphon crest dipping inward toward spindle before draining outward
            cx_c, cy_c = cl(64.0 + 13.0 * math.cos(0.5 * (ang + a_next))), cl(64.0 + 13.0 * math.sin(0.5 * (ang + a_next)))
            els.append(path(f"M {fmt(ix)} {fmt(iy)} Q {fmt(cx_c)} {fmt(cy_c)} {fmt(ox)} {fmt(oy)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        elif mode == 4:
            # Zig-zag high-RPM bead-beating lysis track
            mx, my = cl(64.0 + 27.0 * math.cos(ang + 0.25)), cl(64.0 + 27.0 * math.sin(ang + 0.25))
            els.append(polyline([(ix, iy), (mx, my), (ox, oy)], stroke=r["stroke"], sw=1.4, role="contour"))
        else:
            mx, my = cl(64.0 + 27.0 * math.cos(0.5 * (ang + a_next))), cl(64.0 + 27.0 * math.sin(0.5 * (ang + a_next)))
            els.append(path(f"M {fmt(ix)} {fmt(iy)} Q {fmt(mx)} {fmt(my)} {fmt(ox)} {fmt(oy)}", fill="none", stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(circle(ix, iy, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        opal = q if k % 2 == 0 else r
        els.append(circle(ox, oy, 5.8 if n_sec <= 4 else 4.8, fill=opal["base"], stroke=opal["stroke"], sw=1.15, role="contour"))
        if mode == 0:
            els.append(circle(cl(64.0 + 38.0 * math.cos(a_next)), cl(64.0 + 38.0 * math.sin(a_next)), 2.2, fill=PALETTES["terracotta"]["base"], stroke="none"))
        elif mode == 3:
            # Concentric ELISA wash/substrate inner dot
            els.append(circle(ox, oy, 2.0, fill=WHITE, stroke="none"))

    arc_pts = [(cl(64.0 + 48.0 * math.cos(math.radians(a))), cl(64.0 + 48.0 * math.sin(math.radians(a)))) for a in range(-55, -10, 6)]
    els.append(path(smooth_d(arc_pts), fill="none", stroke=p["stroke"], sw=1.35, role="detail"))
    els.append(path(arrow_d(arc_pts[-2][0], arc_pts[-2][1], arc_pts[-1][0], arc_pts[-1][1], head=3.2), fill="none", stroke=p["stroke"], sw=1.35, role="detail"))
    return els


# ===========================================================================
# GROUP III: 3D BIOPRINTING & BIOFABRICATION (Archetypes 21 - 26)
# ===========================================================================

# 21. Extrusion 3D Bioprinting (Coaxial Core-Shell Nozzle, FRESH Support Bath)
def render_21_extrusion_bioprinter(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:pneumatic_grid, 1:coaxial_core_shell, 2:fresh_support_bath, 3:dual_extruder, 4:shear_thinning_gel
    sub = idx % 5
    els: List[str] = []

    nozzle_x = 58.0 + sub * 3.0
    if mode == 2:
        # FRESH gelatin microgel slurry support bath container
        els.append(rect(22.0, 56.0, 84.0, 50.0, rx=5.0, fill=q["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        slurry = [(29.0 + (k % 7) * 11.5, 64.0 + (k // 7) * 11.0 + (k % 2) * 3.0) for k in range(21)]
        els.append(path(circles_d(slurry, 1.4), fill=WHITE, stroke=q["base"], sw=0.8, role="detail"))
        # Gantry carriage rail & plunged needle
        els.append(rect(20.0, 18.0, 88.0, 5.0, rx=1.8, fill=g["base"], stroke=g["stroke"], sw=1.15, role="contour"))
        els.append(rect(nozzle_x - 5.5, 23.0, 11.0, 19.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(rect(nozzle_x - 2.0, 42.0, 4.0, 33.0, rx=1.0, fill=g["base"], stroke=g["stroke"], sw=1.1, role="contour"))
        els.append(path(
            f"M 34 94 C 34 74, 52 72, {fmt(nozzle_x)} 76 C 78 80, 92 74, 94 94",
            fill="none", stroke=p["stroke"], sw=1.7, role="contour",
        ))
        els.append(path(
            f"M 34 94 C 34 74, 52 72, {fmt(nozzle_x)} 76 C 78 80, 92 74, 94 94",
            fill="none", stroke=p["base"], sw=1.0, role="detail",
        ))
        els.append(line(24.0, 62.0, 104.0, 62.0, stroke=q["stroke"], sw=1.0, dash="3 2", role="detail"))
        els.append(circle(34.0, 94.0, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(94.0, 94.0, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == 1:
        # Coaxial core-shell bioprinting nozzle extruding hollow hydrogel microtube
        els.append(polygon([(44.0, 20.0), (84.0, 20.0), (74.0, 60.0), (54.0, 60.0)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(56.0, 20.0), (72.0, 20.0), (68.0, 62.0), (60.0, 62.0)], fill=q["base"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(rect(24.0, 30.0, 23.0, 9.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(81.0, 30.0, 22.0, 9.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        bend = 84.0 + sub * 2.8
        els.append(path(f"M 64 62 Q 64 88 {fmt(bend)} 94", fill="none", stroke=p["stroke"], sw=1.75, role="contour"))
        els.append(path(f"M 64 62 Q 64 88 {fmt(bend)} 94", fill="none", stroke=WHITE, sw=0.95, role="detail"))
        els.append(rect(20.0, 98.0, 88.0, 8.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        cpts = [(64.0, 74.0), (68.0, 84.0), (77.0, 90.0), (bend - 2.0, 93.5)]
        els.append(path(circles_d(cpts, 1.9), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        els.append(path(arrow_d(26.0, 34.5, 42.0, 34.5, head=2.4) + " " + arrow_d(64.0, 22.0, 64.0, 38.0, head=2.4), fill="none", stroke=WHITE, sw=1.05, role="detail"))
    elif mode == 4:
        # Shear-thinning Alginate-GelMA continuous helical/serpentine vascular bioink print + UV cure LED
        els.append(rect(20.0, 96.0, 88.0, 9.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(nozzle_x - 8.0, 20.0, 16.0, 28.0, rx=2.5, fill=p["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(nozzle_x - 5.5, 48.0), (nozzle_x + 5.5, 48.0), (nozzle_x + 1.6, 62.0), (nozzle_x - 1.6, 62.0)], fill=g["base"], stroke=g["stroke"], sw=1.2, role="contour"))
        # Side-mounted UV in-situ photo-crosslinking LED cone
        els.append(rect(22.0, 32.0, 14.0, 10.0, rx=2.0, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(36.0, 35.0), (36.0, 39.0), (nozzle_x - 2.0, 74.0), (nozzle_x - 10.0, 74.0)], fill=r["tint"], stroke=r["stroke"], sw=0.95, role="detail"))
        # Wavy sinusoidal shear-thinning hydrogel filament ribbon deposited on build plate
        wpts = wave_pts(28.0, 100.0, 84.0, 6.5, 2.0 + sub * 0.35, n=26)
        els.append(path(smooth_d(wpts), fill="none", stroke=p["stroke"], sw=1.75, role="contour"))
        els.append(path(circles_d(wpts[2::4], 1.7), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        els.append(line(nozzle_x, 62.0, nozzle_x, 78.0, stroke=p["stroke"], sw=1.45, role="contour"))
    else:
        els.append(rect(20.0, 96.0, 88.0, 9.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(nozzle_x - 8.5, 22.0, 17.0, 30.0, rx=2.5, fill=p["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(rect(nozzle_x - 10.5, 19.0, 21.0, 4.5, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(nozzle_x - 6.0, 52.0), (nozzle_x + 6.0, 52.0), (nozzle_x + 1.8, 66.0), (nozzle_x - 1.8, 66.0)], fill=g["base"], stroke=g["stroke"], sw=1.2, role="contour"))
        if mode == 3:
            n2 = cl(nozzle_x - 24.0, 26.0, 96.0)
            els.append(rect(n2 - 6.5, 24.0, 13.0, 26.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
            els.append(polygon([(n2 - 4.5, 50.0), (n2 + 4.5, 50.0), (n2 + 1.5, 62.0), (n2 - 1.5, 62.0)], fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        n_layers = 3 + (sub % 3)
        for ly in range(n_layers):
            yy = 92.0 - ly * 6.5
            els.append(rect(30.0, yy - 2.6, 68.0, 5.2, rx=2.5, fill=p["base"] if ly % 2 == 0 else q["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
            pores = [(38.0 + k * 13.0, yy) for k in range(5)]
            els.append(path(circles_d(pores, 1.5), fill=WHITE, stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(line(nozzle_x, 66.0, nozzle_x, 92.0 - (n_layers - 1) * 6.5 - 2.6, stroke=p["stroke"], sw=1.55, role="contour"))
    return els


# 22. DLP/SLA Projection Photopolymerization Bioprinter
def render_22_dlp_sla_bioprinter(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:inverted_dlp_vat, 1:topdown_sla_laser, 2:dmd_pattern_mask, 3:clip_oxygen_deadzone, 4:dual_wavelength
    sub = idx % 5
    els: List[str] = []

    if mode in (0, 2, 3):
        z_lift = 36.0 + sub * 2.2
        els.append(rect(22.0, 20.0, 6.0, 86.0, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(rect(28.0, z_lift, 44.0, 5.5, rx=1.8, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(rect(46.0, z_lift + 5.5, 44.0, 5.5, rx=1.5, fill=g["shade"], stroke=g["stroke"], sw=1.2, role="contour"))
        h_part = 69.0 - (z_lift + 11.0)
        els.append(rect(53.0, z_lift + 11.0, 30.0, max(10.0, h_part), rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(36.0, 58.0, 66.0, 18.0, rx=2.5, fill=p["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(38.0, 76.0, 100.0, 76.0, stroke=q["stroke"], sw=1.5, role="contour"))
        els.append(rect(54.0, 94.0, 28.0, 12.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(polygon([(62.0, 94.0), (74.0, 94.0), (86.0, 76.0), (50.0, 76.0)], fill=r["tint"], stroke=r["stroke"], sw=1.1, role="detail"))
        els.append(path("M 66 94 L 58 76 M 68 94 L 68 76 M 70 94 L 78 76", fill="none", stroke=r["stroke"], sw=0.95, dash="2.5 2", role="detail"))
        if mode == 3:
            els.append(line(40.0, 73.5, 96.0, 73.5, stroke=q["base"], sw=1.4, dash="3 1.5", role="detail"))
        elif mode == 2:
            els.append(path("M 60 97 L 60 103 M 65 97 L 65 103 M 70 97 L 70 103 M 76 97 L 76 103", fill="none", stroke=g["stroke"], sw=0.95, role="detail"))
    else:
        els.append(rect(22.0, 54.0, 84.0, 50.0, rx=4.5, fill=p["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        plat_y = 88.0 - sub * 1.8
        # Elevator piston shaft & build platform
        els.append(rect(61.0, plat_y + 5.5, 6.0, 103.0 - (plat_y + 5.5), rx=1.0, fill=g["shade"], stroke=g["stroke"], sw=1.05, role="detail"))
        els.append(rect(32.0, plat_y, 64.0, 5.5, rx=1.5, fill=g["base"], stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(44.0, plat_y), (84.0, plat_y), (78.0, 62.0), (50.0, 62.0)], fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Resin meniscus wave line
        els.append(line(24.0, 61.5, 104.0, 61.5, stroke=p["stroke"], sw=1.0, dash="3 2", role="detail"))
        els.append(rect(24.0, 20.0, 20.0, 10.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(line(62.0, 19.0, 72.0, 31.0, stroke=g["stroke"], sw=1.6, role="contour"))
        beam_x = 54.0 + sub * 5.0
        els.append(polyline([(44.0, 25.0), (67.0, 25.0), (beam_x, 62.0)], stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(circle(beam_x, 62.0, 3.0, fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        if mode == 4:
            els.append(rect(88.0, 20.0, 16.0, 10.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
            els.append(line(96.0, 30.0, beam_x + 4.0, 62.0, stroke=q["stroke"], sw=1.2, dash="3 2", role="detail"))
    return els


# 23. Volumetric Tomographic Bioprinting
def render_23_volumetric_bioprinter(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:tomographic_side, 1:topdown_sinogram, 2:vascular_construct, 3:xolography_dual_beam, 4:multi_angle_beams
    sub = idx % 5
    els: List[str] = []

    if mode == 1:
        # Top-down Radon/tomographic angular projection view around rotating cylindrical vial
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=8.0, fill=WHITE, stroke=g["shade"], sw=1.1, role="detail"))
        els.append(circle(64.0, 64.0, 38.0, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 64.0, 30.0, fill=p["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        n_ang = 5 + sub
        ray_cmds: List[str] = []
        for k in range(n_ang):
            ang = math.radians(k * (180.0 / n_ang) + sub * 9.0)
            x1, y1 = cl(64.0 - 42.0 * math.cos(ang)), cl(64.0 - 42.0 * math.sin(ang))
            x2, y2 = cl(64.0 + 42.0 * math.cos(ang)), cl(64.0 + 42.0 * math.sin(ang))
            ray_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(ray_cmds), fill="none", stroke=r["base"], sw=1.05, dash="3 2", role="detail"))
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 14.0, 6, rot_deg=sub * 12.0), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 64.0, 5.2, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
        # Corner optical projector lens blocks
        els.append(rect(20.0, 58.0, 7.0, 12.0, rx=1.5, fill=r["base"], stroke=r["stroke"], sw=1.0, role="contour"))
        els.append(rect(58.0, 20.0, 12.0, 7.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
    else:
        els.append(rect(18.0, 48.0, 18.0, 32.0, rx=3.0, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(36.0, 64.0, 3.2, 12.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        beam_spread = 10.0 + sub * 1.4
        els.append(polygon(
            [(39.0, 55.0), (96.0, 64.0 - beam_spread), (96.0, 64.0 + beam_spread), (39.0, 73.0)],
            fill=r["tint"], stroke=r["stroke"], sw=1.05, role="detail",
        ))
        els.append(rect(62.0, 26.0, 38.0, 62.0, rx=5.0, fill=p["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(81.0, 26.0, 19.0, 4.5, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        if mode == 2:
            els.append(path(f"M 72 74 C 72 52, 81 52, 81 {fmt(40 + sub * 1.2)} M 90 74 C 90 52, 81 52, 81 {fmt(40 + sub * 1.2)}", fill="none", stroke=p["stroke"], sw=1.7, role="contour"))
        elif mode == 4:
            # Suspended organoid cluster printed inside bioresin vial
            opts = [(81.0 + 7.5 * math.cos(2 * math.pi * k / 5 + sub * 0.4), 58.0 + 7.5 * math.sin(2 * math.pi * k / 5 + sub * 0.4)) for k in range(5)]
            els.append(path(circles_d(opts, 3.8), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
            els.append(circle(81.0, 58.0, 4.2, fill=q["base"], stroke=q["stroke"], sw=1.05, role="contour"))
        else:
            els.append(polygon(regular_polygon_pts(81.0, 58.0, 12.0 + (sub % 2) * 1.5, 5 + (sub % 3), rot_deg=sub * 15.0), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        if mode == 3:
            els.append(line(81.0, 18.0, 81.0, 82.0, stroke=q["stroke"], sw=1.35, dash="3 2", role="detail"))
        els.append(rect(66.0, 91.0, 30.0, 11.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(path("M 66 106 Q 81 111 96 106", fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(92.0, 107.0, 97.0, 105.5, head=2.8), fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
    return els


# 24. Inkjet Piezoelectric Drop-on-Demand Bioprinter
def render_24_inkjet_bioprinter(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:piezo_squeeze, 1:thermal_bubble, 2:multi_nozzle_array, 3:droplet_cell_landing, 4:acoustic_jet
    sub = idx % 5
    els: List[str] = []

    els.append(rect(20.0, 92.0, 88.0, 13.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))

    if mode == 2:
        els.append(rect(24.0, 22.0, 80.0, 26.0, rx=4.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        n_noz = 4 + (sub % 2)
        for k in range(n_noz):
            nx = 36.0 + k * (56.0 / max(1, n_noz - 1))
            els.append(polygon([(nx - 4.0, 48.0), (nx + 4.0, 48.0), (nx + 1.5, 57.0), (nx - 1.5, 57.0)], fill=g["base"], stroke=g["stroke"], sw=1.1, role="contour"))
            dy = 64.0 + ((k + sub) % 3) * 7.5
            els.append(circle(nx, dy, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
            els.append(path(f"M {fmt(nx - 5.0)} 92 Q {fmt(nx)} 84 {fmt(nx + 5.0)} 92 Z", fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == 4:
        # Nozzle-free open-pool acoustic jet bioprinter (focused ring transducer ejecting bioink jet downward)
        els.append(rect(28.0, 20.0, 72.0, 26.0, rx=4.0, fill=p["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 22 Q 64 34 86 22", fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        els.append(path("M 50 31 Q 64 38 78 31 M 56 38 Q 64 43 72 38", fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
        # Downward pinched droplet jet from open liquid meniscus
        drop_y = 62.0 + sub * 3.0
        els.append(path("M 57 46 Q 64 56 71 46 Z", fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(circle(64.0, drop_y, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(64.0, drop_y, 1.5, fill=r["base"], stroke="none"))
        els.append(path("M 50 92 Q 64 80 78 92 Z", fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(64.0, 88.0, 2.2, fill=WHITE, stroke=p["stroke"], sw=0.85, role="detail"))
    else:
        els.append(path("M 50 20 L 78 20 L 78 52 L 69 64 L 59 64 L 50 52 Z", fill=p["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        if mode in (0, 3):
            sq = 1.5 + sub * 0.65
            els.append(rect(38.0 + sq, 28.0, 10.0, 20.0, rx=2.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="contour"))
            els.append(rect(80.0 - sq, 28.0, 10.0, 20.0, rx=2.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="contour"))
            els.append(path(arrow_d(24.0, 38.0, 37.0, 38.0, head=2.8) + " " + arrow_d(104.0, 38.0, 91.0, 38.0, head=2.8), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2, role="detail"))
        else:
            els.append(rect(51.0, 30.0, 4.5, 16.0, rx=1.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0, role="contour"))
            els.append(circle(61.0, 38.0, 5.2 + sub * 0.6, fill=WHITE, stroke=PALETTES["terracotta"]["stroke"], sw=1.15, role="detail"))

        drop_y = 73.0 + sub * 2.2
        els.append(path(
            f"M 64 {fmt(drop_y - 6.0)} C 68 {fmt(drop_y)}, 69 {fmt(drop_y + 4.5)}, 64 {fmt(drop_y + 4.5)} "
            f"C 59 {fmt(drop_y + 4.5)}, 60 {fmt(drop_y)}, 64 {fmt(drop_y - 6.0)} Z",
            fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour",
        ))
        els.append(circle(64.0, drop_y + 1.0, 1.5, fill=r["base"], stroke="none"))
        if mode == 3:
            # Single-cell droplet impact splash crown + concentric landing halo on hydrogel bed
            els.append(path("M 48 92 Q 52 83 56 88 Q 64 81 72 88 Q 76 83 80 92 Z", fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(path("M 42 95 a 22 3.5 0 1 0 44 0 a 22 3.5 0 1 0 -44 0", fill="none", stroke=r["stroke"], sw=1.0, dash="3 2", role="detail"))
            els.append(circle(64.0, 88.5, 2.2, fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        else:
            for k in range(3):
                dx = 34.0 + k * 30.0
                els.append(path(f"M {fmt(dx - 7.0)} 92 Q {fmt(dx)} 81 {fmt(dx + 7.0)} 92 Z", fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
                els.append(circle(dx, 88.5, 1.8, fill=WHITE, stroke=p["stroke"], sw=0.8, role="detail"))
    return els


# 25. Spheroid / Organoid Hanging-Drop & Microwell Arrays
def render_25_spheroid_microwell_array(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:hanging_drop_array, 1:concave_microwell_grid, 2:pyramid_agrewell, 3:budding_organoid_well, 4:spheroid_fusion
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        els.append(rect(18.0, 22.0, 92.0, 9.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        for k in range(3):
            dx = 34.0 + k * 30.0
            dh = 34.0 + sub * 2.4 + (k % 2) * 3.0
            els.append(path(
                f"M {fmt(dx - 11.0)} 31 C {fmt(dx - 11.0)} {fmt(31 + dh * 0.85)}, {fmt(dx - 5.0)} {fmt(31 + dh)}, {fmt(dx)} {fmt(31 + dh)} "
                f"C {fmt(dx + 5.0)} {fmt(31 + dh)}, {fmt(dx + 11.0)} {fmt(31 + dh * 0.85)}, {fmt(dx + 11.0)} 31 Z",
                fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour",
            ))
            sy = 31.0 + dh - 6.5
            els.append(circle(dx, sy, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(path(circles_d([(dx - 2.0, sy - 1.2), (dx + 2.0, sy - 1.0), (dx, sy + 2.0)], 1.5), fill=p["tint"], stroke="none"))
        els.append(rect(20.0, 94.0, 88.0, 10.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(64.0, 74.0, 64.0, 90.0, head=3.0), fill="none", stroke=g["shade"], sw=1.15, dash="2.5 2", role="detail"))
    elif mode in (1, 2):
        els.append(rect(18.0, 26.0, 92.0, 76.0, rx=5.5, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        n_w = 3 + (sub % 2)
        ww = 84.0 / n_w
        mold_cmds = ["M 22 46"]
        sph_pts: List[Tuple[float, float]] = []
        for k in range(n_w):
            wx0 = 22.0 + k * ww
            wxm = wx0 + ww * 0.5
            wx1 = wx0 + ww
            if mode == 1:
                mold_cmds.append(f"L {fmt(wx0 + 2.0)} 46 L {fmt(wx0 + 2.0)} 74 Q {fmt(wxm)} 92 {fmt(wx1 - 2.0)} 74 L {fmt(wx1 - 2.0)} 46")
            else:
                mold_cmds.append(f"L {fmt(wx0 + 1.5)} 46 L {fmt(wxm)} 88 L {fmt(wx1 - 1.5)} 46")
            sph_pts.append((wxm, 77.0 if mode == 1 else 74.0))
        mold_cmds.append("L 106 46 L 106 100 L 22 100 Z")
        els.append(path(" ".join(mold_cmds), fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(22.0, 38.0 + sub * 0.8, 106.0, 38.0 + sub * 0.8, stroke=q["base"], sw=1.3, role="detail"))
        sr = 5.4 if n_w == 3 else 4.3
        for sx, sy in sph_pts:
            els.append(circle(sx, sy, sr, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(path(circles_d([(sx - 1.8, sy - 1.4), (sx + 1.9, sy + 1.2)], 1.3), fill=p["tint"], stroke="none"))
    elif mode == 3:
        # Budding intestinal/cerebral organoid embedded in Matrigel dome inside well
        els.append(rect(20.0, 26.0, 88.0, 78.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(25.0, 31.0, 78.0, 68.0, rx=3.5, fill=WHITE, stroke=g["shade"], sw=1.0, role="detail"))
        els.append(line(26.0, 38.0, 102.0, 38.0, stroke=q["base"], sw=1.1, dash="3 2", role="detail"))
        els.append(path("M 29 96 Q 29 44 64 42 Q 99 44 99 96 Z", fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        n_buds = 5 + (sub % 3)
        bpts: List[Tuple[float, float]] = []
        for k in range(n_buds * 4):
            a = 2.0 * math.pi * k / (n_buds * 4) + sub * 0.35
            rad = 15.5 + 5.2 * math.cos(n_buds * a)
            bpts.append((cl(64.0 + rad * math.cos(a)), cl(70.0 + rad * math.sin(a))))
        els.append(path(smooth_d(bpts, closed=True), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 70.0, 8.0, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
        # Crypt stem-cell nuclei rings around organoid perimeter
        npts = [(64.0 + 13.5 * math.cos(2 * math.pi * k / n_buds + sub * 0.35), 70.0 + 13.5 * math.sin(2 * math.pi * k / n_buds + sub * 0.35)) for k in range(n_buds)]
        els.append(path(circles_d(npts, 1.8), fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
        els.append(rect(20.0, 21.0, 88.0, 5.0, rx=1.8, fill=g["base"], stroke=g["stroke"], sw=1.1, role="contour"))
    else:
        # Pairwise assembloid / spheroid fusion inside dual-pocket well
        els.append(rect(18.0, 26.0, 92.0, 76.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(24.0, 34.0, 80.0, 60.0, rx=16.0, fill=WHITE, stroke=g["shade"], sw=1.1, role="detail"))
        sep = 14.5 - sub * 2.1
        els.append(circle(64.0 - sep, 64.0, 14.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64.0 + sep, 64.0, 14.5, fill=q["base"], stroke=q["stroke"], sw=1.3, role="contour"))
        els.append(path(circles_d([(64.0 - sep - 3.5, 61.0), (64.0 - sep + 2.0, 68.0)], 2.0), fill=p["tint"], stroke="none"))
        els.append(path(circles_d([(64.0 + sep + 3.5, 61.0), (64.0 + sep - 2.0, 68.0)], 2.0), fill=q["tint"], stroke="none"))
        els.append(path(arrow_d(30.0, 42.0, 56.0, 42.0, head=2.8) + " " + arrow_d(98.0, 42.0, 72.0, 42.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
        els.append(line(64.0, 82.0, 64.0, 90.0, stroke=g["shade"], sw=1.1, dash="2 2", role="detail"))
    return els


# 26. Acoustic Levitation & Magnetic Bioassembly
def render_26_acoustic_levitation_bioassembly(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:vertical_standing_wave, 1:faraday_wave_sheet, 2:magnetic_ring_levitation, 3:multi_node_stack, 4:acoustic_hologram
    sub = idx % 5
    els: List[str] = []

    if mode in (0, 3):
        # Support columns framing acoustic levitation cavity
        els.append(rect(22.0, 24.0, 5.0, 80.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.15, role="detail"))
        els.append(rect(101.0, 24.0, 5.0, 80.0, rx=1.5, fill=g["tint"], stroke=g["stroke"], sw=1.15, role="detail"))
        els.append(path("M 32 20 L 96 20 L 96 28 Q 64 35 32 28 Z", fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path("M 32 108 L 96 108 L 96 98 Q 64 91 32 98 Z", fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        n_nodes = 2 if mode == 0 else (3 + (sub % 2))
        y0, y1 = 33.0, 93.0
        left_w: List[Tuple[float, float]] = []
        right_w: List[Tuple[float, float]] = []
        for k in range(29):
            u = k / 28.0
            yy = y0 + u * (y1 - y0)
            amp = 14.0 * abs(math.cos(n_nodes * math.pi * u)) + 4.0
            left_w.append((64.0 - amp, yy))
            right_w.append((64.0 + amp, yy))
        els.append(path(smooth_d(left_w) + " " + smooth_d(right_w), fill="none", stroke=q["base"], sw=1.15, dash="3 2", role="detail"))
        for k in range(n_nodes):
            ny = y0 + (k + 0.5) * (y1 - y0) / n_nodes + (sub - 2) * 0.7
            rad = 5.4 if mode == 0 else 4.2
            els.append(circle(64.0, ny, rad, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(circles_d([(62.0, ny - 1.0), (66.0, ny + 1.0)], 1.3), fill=p["tint"], stroke="none"))
    elif mode == 1:
        els.append(circle(64.0, 64.0, 46.0, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 64.0, 40.0, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(path(
            "M 35 64 a 29 29 0 1 0 58 0 a 29 29 0 1 0 -58 0 M 49 64 a 15 15 0 1 0 30 0 a 15 15 0 1 0 -30 0",
            fill="none", stroke=q["base"], sw=1.05, dash="3 2", role="detail",
        ))
        n_ring = 8 + sub * 2
        outer = [(64.0 + 29.0 * math.cos(2 * math.pi * k / n_ring), 64.0 + 29.0 * math.sin(2 * math.pi * k / n_ring)) for k in range(n_ring)]
        inner = [(64.0 + 15.0 * math.cos(2 * math.pi * k / 6 + sub * 0.3), 64.0 + 15.0 * math.sin(2 * math.pi * k / 6 + sub * 0.3)) for k in range(6)]
        els.append(path(circles_d(outer, 2.5), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
        els.append(path(circles_d(inner, 2.3), fill=r["base"], stroke=r["stroke"], sw=0.95, role="detail"))
        els.append(circle(64.0, 64.0, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="contour"))
        # 4 radial shaker actuator lugs
        els.append(line(64.0, 18.0, 64.0, 24.0, stroke=g["stroke"], sw=1.35, role="detail"))
        els.append(line(64.0, 104.0, 64.0, 110.0, stroke=g["stroke"], sw=1.35, role="detail"))
    elif mode == 2:
        els.append(rect(22.0, 62.0, 84.0, 40.0, rx=5.0, fill=q["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(34.0, 22.0, 60.0, 13.0, rx=3.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        els.append(rect(52.0, 22.0, 24.0, 13.0, rx=1.0, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        els.append(path("M 42 35 Q 42 54 50 74 M 86 35 Q 86 54 78 74", fill="none", stroke=g["shade"], sw=1.1, dash="3 2", role="detail"))
        ty = 76.0 - sub * 1.8
        els.append(ellipse(64.0, ty, 22.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64.0, ty, 11.0, 2.8, fill=q["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(24.0, 68.0, 104.0, 68.0, stroke=q["base"], sw=1.0, role="detail"))
        els.append(path(arrow_d(64.0, 96.0, 64.0, ty + 8.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    else:
        els.append(rect(24.0, 88.0, 80.0, 14.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(path("M 26 88 L 26 80 L 42 80 L 42 84 L 58 84 L 58 76 L 74 76 L 74 83 L 90 83 L 90 79 L 102 79 L 102 88 Z", fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
        for k in range(3):
            yy = 68.0 - k * 11.0
            els.append(path(f"M {fmt(34 + k * 4)} {fmt(yy)} Q 64 {fmt(yy - 6.0)} {fmt(94 - k * 4)} {fmt(yy)}", fill="none", stroke=q["base"], sw=1.05, dash="3 2", role="detail"))
        pts = regular_polygon_pts(64.0, 38.0, 14.0, 5 + (sub % 3), rot_deg=sub * 15.0)
        els.append(path(circles_d(pts, 2.8), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(rect(22.0, 20.0, 84.0, 58.0, rx=4.0, fill="none", stroke=g["shade"], sw=1.0, role="detail"))
        els.append(circle(64.0, 38.0, 2.6, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# GROUP IV: INLINE BIOSENSING & ORGAN-CHIP READOUTS (Archetypes 27 - 29)
# ===========================================================================

# 27. TEER Trans-Epithelial Electrical Resistance Chopstick / Chip Electrodes
def render_27_teer_electrode(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:stx_chopstick_transwell, 1:planar_4point_chip, 2:endohm_chamber, 3:teer_barrier_drop, 4:teer_nyquist_eis
    sub = idx % 5
    els: List[str] = []

    if mode in (0, 3):
        els.append(path("M 22 46 L 22 104 L 106 104 L 106 46", fill=q["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        y_mem = 80.0 + (sub - 2) * 1.0
        els.append(path(f"M 34 46 L 38 46 L 38 {fmt(y_mem)} L 90 {fmt(y_mem)} L 90 46 L 94 46", fill=WHITE, stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(path(porous_membrane_d(39.0, 89.0, y_mem, 6, h=2.4), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))
        n_c = 5
        cw = 48.0 / n_c
        c_cmds: List[str] = []
        for k in range(n_c):
            cx = 40.0 + k * cw
            gap = 2.0 if mode == 3 else 0.3
            c_cmds.append(f"M {fmt(cx + gap)} {fmt(y_mem - 1.6)} L {fmt(cx + gap)} {fmt(y_mem - 10.0)} L {fmt(cx + cw - gap)} {fmt(y_mem - 10.0)} L {fmt(cx + cw - gap)} {fmt(y_mem - 1.6)} Z")
        els.append(path(" ".join(c_cmds), fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(54.0, 18.0, 26.0, 11.0, rx=3.0, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(path(f"M 60 29 L 60 {fmt(y_mem - 14.0)}", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.65, role="contour"))
        els.append(path("M 74 29 L 97 38 L 97 94", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.65, role="contour"))
        els.append(path(f"M 60 {fmt(y_mem - 12)} Q 64 {fmt(y_mem + 12)} 95 92", fill="none", stroke=r["stroke"], sw=1.25, dash="3 2", role="detail"))
    elif mode == 1:
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(24.0, 34.0, 80.0, 60.0, rx=2.5, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))
        y_mem = 64.0 + (sub - 2) * 1.1
        els.append(path(porous_membrane_d(25.0, 103.0, y_mem, 7, h=2.5), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))
        els.append(rect(26.0, y_mem - 10.5, 76.0, 8.8, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        for ex in (38.0, 74.0):
            els.append(rect(ex, 30.0, 16.0, 4.5, rx=1.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
            els.append(rect(ex, 93.5, 16.0, 4.5, rx=1.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
        els.append(path("M 46 36 L 46 92 M 64 36 L 64 92 M 82 36 L 82 92", fill="none", stroke=r["stroke"], sw=1.1, dash="2.5 2", role="detail"))
    elif mode == 2:
        els.append(rect(24.0, 32.0, 80.0, 70.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(34.0, 36.0, 60.0, 58.0, rx=3.0, fill=WHITE, stroke=g["shade"], sw=1.1, role="detail"))
        els.append(rect(44.0, 20.0, 40.0, 12.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(line(64.0, 32.0, 64.0, 44.0, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(40.0, 44.0, 48.0, 5.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.append(rect(40.0, 86.0, 48.0, 5.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        y_m = 66.0 + (sub - 2) * 1.2
        els.append(rect(36.0, y_m - 5.0, 56.0, 8.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path("M 50 50 L 50 84 M 64 50 L 64 84 M 78 50 L 78 84", fill="none", stroke=r["stroke"], sw=1.15, dash="2.5 2", role="detail"))
        els.append(line(64.0, 91.0, 64.0, 102.0, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="detail"))
    else:
        # TEER Impedance Spectroscopy (EIS) Nyquist semicircle via exact upper-half semicircle polylines
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path("M 28 50 L 102 50 M 28 72 L 102 72 M 52 28 L 52 94 M 77 28 L 77 94", fill="none", stroke=g["tint"], sw=0.9, role="detail"))
        els.append(polyline([(28.0, 28.0), (28.0, 94.0), (102.0, 94.0)], stroke=g["stroke"], sw=1.35, role="contour"))
        r1 = 22.0 + sub * 2.0
        arc1 = [(cl(38.0 + r1 - r1 * math.cos(math.pi * k / 20.0), 28.0, 102.0), cl(94.0 - r1 * math.sin(math.pi * k / 20.0), 30.0, 94.0)) for k in range(21)]
        els.append(path(poly_d(arc1, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        r2 = 12.0 + sub * 1.1
        arc2 = [(cl(38.0 + r2 - r2 * math.cos(math.pi * k / 16.0), 28.0, 102.0), cl(94.0 - r2 * math.sin(math.pi * k / 16.0), 30.0, 94.0)) for k in range(17)]
        els.append(path(poly_d(arc2, closed=False), fill="none", stroke=q["stroke"], sw=1.25, dash="3 2", role="detail"))
        # Randles barrier RC circuit motif at upper right
        els.append(polyline([(64.0, 36.0), (72.0, 36.0), (74.0, 32.0), (78.0, 40.0), (82.0, 32.0), (86.0, 36.0), (96.0, 36.0)], stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(line(79.0, 44.0, 79.0, 50.0, stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(line(83.0, 44.0, 83.0, 50.0, stroke=r["stroke"], sw=1.2, role="detail"))
        els.append(circle(38.0 + r1, 94.0 - r1, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# 28. Inline Optical O2 / pH Luminescence Sensors
def render_28_optical_o2_ph_sensor(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:o2_sensor_spot, 1:ph_flowthrough_cell, 2:lifetime_decay_trace, 3:dual_o2_ph_chip, 4:needle_optode
    sub = idx % 5
    els: List[str] = []

    if mode == 2:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(path("M 28 50 L 102 50 M 28 73 L 102 73 M 52 28 L 52 96 M 77 28 L 77 96", fill="none", stroke=g["tint"], sw=0.9, role="detail"))
        els.append(polyline([(28.0, 28.0), (28.0, 96.0), (102.0, 96.0)], stroke=g["stroke"], sw=1.35, role="contour"))
        c_hi = [(28.0 + k * 7.2, 95.0 - 58.0 * math.exp(-0.14 * k * (0.85 + sub * 0.08))) for k in range(11)]
        c_lo = [(28.0 + k * 7.2, 95.0 - 58.0 * math.exp(-0.36 * k * (0.85 + sub * 0.08))) for k in range(11)]
        els.append(path(smooth_d(c_hi), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(smooth_d(c_lo), fill="none", stroke=r["stroke"], sw=1.35, dash="3.5 2", role="detail"))
        els.append(circle(42.0, 42.0, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(62.0, 74.0, 3.4, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        els.append(rect(76.0, 30.0, 22.0, 14.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.0, role="detail"))
    elif mode == 1:
        # Optical pH flow-through cuvette with opposed top LED emitter & bottom photodiode transmission detector
        els.append(rect(18.0, 48.0, 92.0, 32.0, rx=5.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(22.0, 55.0, 84.0, 18.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        sx = 64.0 + (sub - 2) * 3.5
        els.append(rect(sx - 6.0, 20.0, 12.0, 16.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(sx - 6.0, 92.0, 12.0, 16.0, rx=2.5, fill=r["base"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(sx, 64.0, 9.5, 4.5, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(path(arrow_d(sx, 36.0, sx, 58.0, head=2.8) + " " + arrow_d(sx, 70.0, sx, 91.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(26.0, 64.0, 50.0, 64.0, head=2.6) + " " + arrow_d(78.0, 64.0, 102.0, 64.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
        els.append(circle(21.0, 64.0, 2.2, fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(circle(107.0, 64.0, 2.2, fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
    else:
        els.append(rect(18.0, 56.0, 92.0, 38.0, rx=5.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(22.0, 65.0, 84.0, 20.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(21.0, 75.0, 2.2, fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
        els.append(circle(107.0, 75.0, 2.2, fill=WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
        n_spots = 2 if mode == 3 else 1
        s_xs = [44.0 + (sub - 2) * 2.2, 84.0 - (sub - 2) * 2.2] if n_spots == 2 else [64.0 + (sub - 2) * 3.5]
        for k, sx in enumerate(s_xs):
            spal = r if k == 0 else q
            els.append(ellipse(sx, 66.5, 8.5, 3.0, fill=spal["base"], stroke=spal["stroke"], sw=1.15, role="contour"))
            els.append(rect(sx - 4.5, 20.0, 9.0, 22.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
            els.append(rect(sx - 6.5, 18.0, 13.0, 4.5, rx=1.2, fill=g["tint"], stroke=g["stroke"], sw=1.0, role="detail"))
            els.append(path(arrow_d(sx - 2.4, 42.0, sx - 2.4, 62.5, head=2.6), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(path(arrow_d(sx + 2.4, 62.5, sx + 2.4, 42.0, head=2.6), fill="none", stroke=spal["stroke"], sw=1.25, dash="2.5 1.5", role="detail"))
        els.append(path(arrow_d(27.0, 76.0, 100.0, 76.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        if mode == 4:
            els.append(line(64.0 + (sub - 2) * 3.5, 42.0, 64.0 + (sub - 2) * 3.5, 76.0, stroke=g["stroke"], sw=1.35, role="contour"))
    return els


# 29. Impedance Cell-Index Biosensing Interdigitated Electrodes (IDEs)
def render_29_impedance_ide_biosensor(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:top_ide_comb, 1:side_field_arcs, 2:cell_attachment_growth, 3:cytolysis_drop, 4:circular_ide_well
    sub = idx % 5
    els: List[str] = []

    if mode == 1:
        els.append(rect(18.0, 24.0, 92.0, 80.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(20.0, 84.0, 88.0, 18.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
        for k in range(4):
            ex = 28.0 + k * 21.0
            els.append(rect(ex, 78.0, 12.0, 6.0, rx=1.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
            if k < 3:
                arc_h = 26.0 + sub * 2.5
                els.append(path(
                    f"M {fmt(ex + 6.0)} 78 Q {fmt(ex + 16.5)} {fmt(78 - arc_h)} {fmt(ex + 27.0)} 78 "
                    f"M {fmt(ex + 9.0)} 78 Q {fmt(ex + 16.5)} {fmt(78 - arc_h * 0.55)} {fmt(ex + 24.0)} 78",
                    fill="none", stroke=q["stroke"], sw=1.05, dash="2.5 2", role="detail",
                ))
        for cx in (36.0, 58.0, 82.0):
            els.append(path(f"M {fmt(cx - 10)} 78 Q {fmt(cx)} 63 {fmt(cx + 10)} 78 Z", fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(cx, 73.0, 2.2, fill=p["tint"], stroke="none"))
    elif mode == 4:
        els.append(circle(64.0, 64.0, 44.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        for rad in (34.0, 25.0, 16.0):
            els.append(path(
                f"M {fmt(64.0 - rad)} 64 a {fmt(rad)} {fmt(rad)} 0 1 0 {fmt(2*rad)} 0 a {fmt(rad)} {fmt(rad)} 0 1 0 -{fmt(2*rad)} 0",
                fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.55, dash="18 5", role="contour",
            ))
        els.append(circle(64.0, 64.0, 7.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="contour"))
        cpts = [(64.0 + 25.0 * math.cos(2 * math.pi * k / (5 + sub) + sub * 0.4), 64.0 + 25.0 * math.sin(2 * math.pi * k / (5 + sub) + sub * 0.4)) for k in range(5 + sub)]
        els.append(path(circles_d(cpts, 3.6), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        # Gold contact pad tabs left & right
        els.append(rect(18.0, 59.0, 8.0, 10.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="contour"))
        els.append(rect(102.0, 59.0, 8.0, 10.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="contour"))
    elif mode == 2:
        # Proliferation cell-index real-time growth curve panel + mini IDE icon inset
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(path("M 28 48 L 102 48 M 28 70 L 102 70 M 52 28 L 52 94 M 77 28 L 77 94", fill="none", stroke=g["tint"], sw=0.9, role="detail"))
        els.append(polyline([(28.0, 28.0), (28.0, 94.0), (102.0, 94.0)], stroke=g["stroke"], sw=1.35, role="contour"))
        # Logistic cell-index growth curves (high-seeding vs low-seeding)
        pts1 = [(28.0 + k * 7.4, 92.0 - 54.0 / (1.0 + math.exp(-0.7 * (k - (3.2 + sub * 0.45))))) for k in range(11)]
        pts2 = [(28.0 + k * 7.4, 92.0 - 38.0 / (1.0 + math.exp(-0.6 * (k - (5.0 + sub * 0.35))))) for k in range(11)]
        els.append(path(smooth_d(pts1), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(smooth_d(pts2), fill="none", stroke=q["stroke"], sw=1.3, dash="3 2", role="detail"))
        # Mini IDE comb badge in top-left of plot
        els.append(rect(34.0, 32.0, 22.0, 16.0, rx=2.5, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05, role="contour"))
        els.append(path("M 37 36 L 51 36 M 39 40 L 53 40 M 37 44 L 51 44", fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1, role="detail"))
        els.append(circle(pts1[5][0], pts1[5][1], 2.8, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(24.0, 28.0, 6.0, 56.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        els.append(rect(98.0, 28.0, 6.0, 56.0, rx=1.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, role="contour"))
        # Contact bond pads at top corners
        els.append(circle(27.0, 24.5, 2.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
        els.append(circle(101.0, 24.5, 2.0, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
        n_f = 5 + sub  # 5, 6, 7, 8, 9 unique fingers!
        f_cmds: List[str] = []
        for k in range(n_f):
            fy = 32.0 + k * (48.0 / max(1, n_f - 1))
            if k % 2 == 0:
                f_cmds.append(f"M 30 {fmt(fy)} L 88 {fmt(fy)}")
            else:
                f_cmds.append(f"M 40 {fmt(fy)} L 98 {fmt(fy)}")
        els.append(path(" ".join(f_cmds), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.5, role="contour"))
        n_cells = (3 + (sub % 2)) if mode == 3 else (6 + sub)
        cpts = [(42.0 + (k % 4) * 14.0, 38.0 + (k // 4) * 18.0 + (k % 2) * 4.0) for k in range(n_cells)]
        els.append(path(circles_d(cpts, 3.6 if mode != 3 else 2.4), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        if mode == 3:
            tr = [(28.0, 98.0), (48.0, 89.0), (66.0 + sub * 1.4, 90.0), (84.0, 98.0), (100.0, 101.0)]
        else:
            tr = [(28.0, 101.0), (46.0, 98.0), (66.0, 92.0 - sub * 0.7), (86.0, 89.0), (100.0, 89.0)]
        els.append(path(smooth_d(tr), fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
        els.append(line(26.0, 102.0, 102.0, 102.0, stroke=g["shade"], sw=0.95, role="detail"))
    return els


# ===========================================================================
# GROUP V: HIGH-THROUGHPUT LAB AUTOMATION & BIOPROCESSING (Archetypes 30 - 40)
# ===========================================================================

# 30. Multi-Channel Robotic Liquid Handler Gantry (8 / 96 / 384-channel head)
def render_30_liquid_handler_gantry(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:8ch_span, 1:96ch_head, 2:384ch_head, 3:serial_dilution, 4:dual_arm_deck
    sub = idx % 5
    els: List[str] = []

    # Workdeck frame + XYZ overhead gantry rail
    els.append(rect(18.0, 88.0, 92.0, 16.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(18.0, 20.0, 92.0, 7.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
    # Gantry side pillars
    els.append(rect(20.0, 27.0, 5.5, 61.0, rx=1.2, fill=g["tint"], stroke=g["stroke"], sw=1.15, role="contour"))
    els.append(rect(102.5, 27.0, 5.5, 61.0, rx=1.2, fill=g["tint"], stroke=g["stroke"], sw=1.15, role="contour"))

    # Deck labware stations (tip box left, reagent trough mid, microplate right)
    els.append(rect(28.0, 78.0, 20.0, 10.0, rx=1.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
    els.append(rect(53.0, 78.0, 22.0, 10.0, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(rect(80.0, 78.0, 20.0, 10.0, rx=1.5, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))

    # Moving pipetting head carriage positioned dynamically across deck
    hx = 38.0 + sub * 11.5
    head_w = 24.0 if mode == 0 else (30.0 if mode in (1, 2) else 22.0)
    hx = cl(hx, 30.0 + head_w * 0.5, 98.0 - head_w * 0.5)
    hy = 34.0 + (sub % 2) * 5.0
    # Vertical Z-carriage mast
    els.append(rect(hx - 4.0, 27.0, 8.0, hy - 27.0, rx=1.0, fill=g["shade"], stroke=g["stroke"], sw=1.1, role="contour"))
    # Multi-channel pipette manifold block
    els.append(rect(hx - head_w * 0.5, hy, head_w, 16.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Array of pipette tips (4 visible for 8-ch, 8 dense for 96-ch, 12 ultra-dense for 384-ch)
    n_tips = 4 if mode == 0 else (7 if mode == 1 else (10 if mode == 2 else 5))
    t_cmds: List[str] = []
    d_pts: List[Tuple[float, float]] = []
    for k in range(n_tips):
        tx = (hx - head_w * 0.5 + 3.0) + k * ((head_w - 6.0) / max(1, n_tips - 1))
        t_cmds.append(f"M {fmt(tx)} {fmt(hy + 16.0)} L {fmt(tx)} {fmt(hy + 29.0)}")
        if k % 2 == 0 or n_tips <= 5:
            d_pts.append((tx, hy + 33.5))
    els.append(path(" ".join(t_cmds), fill="none", stroke=g["stroke"], sw=1.25 if n_tips <= 7 else 0.95, role="contour"))
    els.append(path(circles_d(d_pts, 1.35), fill=p["base"], stroke=p["stroke"], sw=0.8, role="detail"))

    if mode == 4:
        # Second gripper arm carriage on opposite side of rail
        gx = 90.0 if hx < 64.0 else 38.0
        els.append(rect(gx - 5.0, 27.0, 10.0, 24.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(path(f"M {fmt(gx - 5)} 51 L {fmt(gx - 8)} 60 M {fmt(gx + 5)} 51 L {fmt(gx + 8)} 60", fill="none", stroke=q["stroke"], sw=1.25, role="contour"))
    else:
        # Horizontal gantry motion indicator arrow
        els.append(path(double_arrow_d(32.0, 31.5, 96.0, 31.5, head=2.6), fill="none", stroke=g["shade"], sw=1.0, dash="2.5 2", role="detail"))
    return els


# 31. Acoustic Nanoliter Liquid Dispenser
def render_31_acoustic_dispenser(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:focused_ejection, 1:cherry_pick_matrix, 2:dose_response_drop, 3:combinatorial_merge, 4:acoustic_coupling_fluid
    sub = idx % 5
    els: List[str] = []

    # Inverted destination assay plate suspended at top
    els.append(rect(22.0, 20.0, 84.0, 13.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
    for k in range(5):
        wx = 29.0 + k * 14.5
        filled = (k == 2) or (mode == 1 and k in (1, 3)) or (mode == 2 and k <= sub)
        els.append(rect(wx, 24.0, 11.0, 9.0, rx=1.2, fill=p["tint"] if filled else WHITE, stroke=g["stroke"], sw=0.95, role="detail"))
        if mode == 2 and k <= sub:
            # Progressive staircase meniscus droplet height inside destination wells
            dh = 2.5 + k * 1.1
            els.append(rect(wx + 1.5, 24.0, 8.0, dh, rx=0.8, fill=p["base"], stroke="none"))

    # Source microplate in middle-lower deck
    els.append(rect(22.0, 68.0, 84.0, 15.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
    for k in range(5):
        wx = 29.0 + k * 14.5
        els.append(rect(wx, 68.0, 11.0, 11.0, rx=1.2, fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))

    # Focused ultrasonic transducer positioned underneath active source well
    tx = 34.5 + ((2 if mode in (0, 3) else sub) * 14.5)
    els.append(rect(tx - 9.0, 94.0, 18.0, 12.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(tx - 8.0)} 94 Q {fmt(tx)} 98 {fmt(tx + 8.0)} 94", fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
    els.append(polygon([(tx - 7.0, 93.0), (tx + 7.0, 93.0), (tx + 3.0, 83.0), (tx - 3.0, 83.0)], fill=r["tint"], stroke=r["stroke"], sw=1.0, role="detail"))
    els.append(path(
        f"M {fmt(tx - 6.0)} 89 Q {fmt(tx)} 85 {fmt(tx + 6.0)} 89 M {fmt(tx - 4.0)} 84 Q {fmt(tx)} 81 {fmt(tx + 4.0)} 84",
        fill="none", stroke=r["stroke"], sw=1.15, role="detail",
    ))

    # Upward ejected nanoliter acoustic droplet stream (mode-specific geometry!)
    els.append(path(f"M {fmt(tx - 4.5)} 68 Q {fmt(tx)} 58 {fmt(tx + 4.5)} 68 Z", fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
    d_ys = [55.0 - sub * 1.4, 44.0 - sub * 1.0]
    els.append(path(circles_d([(tx, d_ys[0]), (tx, d_ys[1])], 2.4 + (sub % 3) * 0.35), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    if mode == 1:
        # Cherry-pick lateral translation rail + second destination target arc
        els.append(path(arrow_d(tx, 46.0, cl(tx + 16.0, 26.0, 98.0), 34.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.15, dash="2.5 2", role="detail"))
    elif mode == 3:
        # Combinatorial dual-reagent converging transfer into same destination well
        els.append(path(arrow_d(49.0, 66.0, 62.0, 34.0, head=2.6) + " " + arrow_d(78.0, 66.0, 66.0, 34.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.15, dash="2.5 2", role="detail"))
        els.append(circle(64.0, 28.0, 3.0 + sub * 0.25, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    elif mode == 4:
        # Acoustic echo meniscus-profiling ping wave reflecting off liquid surface
        els.append(path(f"M {fmt(tx - 5.0)} 74 Q {fmt(tx)} 70 {fmt(tx + 5.0)} 74", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(path(double_arrow_d(tx + 10.0, 82.0, tx + 10.0, 68.0, head=2.4), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    else:
        els.append(path(arrow_d(tx + 9.0, 62.0, tx + 9.0, 38.0, head=3.0), fill="none", stroke=p["stroke"], sw=1.15, dash="2.5 2", role="detail"))
    return els


# 32. Automated Plate Hotel & Robotic Arm Workcell
def render_32_plate_hotel_workcell(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:hotel_transfer, 1:carousel_incubator, 2:workcell_radial, 3:barcode_sealer_loop, 4:dual_hotel_shuttle
    sub = idx % 5
    els: List[str] = []

    if mode == 2:
        els.append(path(
            "M 20 64 a 44 44 0 1 0 88 0 a 44 44 0 1 0 -88 0",
            fill=g["tint"], stroke=g["stroke"], sw=1.35, dash="4 2.5", role="detail",
        ))
        els.append(circle(64.0, 64.0, 10.5, fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))
        n_st = 5
        ang_arm = math.radians(-90.0 + sub * 72.0)
        ex = cl(64.0 + 31.0 * math.cos(ang_arm), 26.0, 102.0)
        ey = cl(64.0 + 31.0 * math.sin(ang_arm), 26.0, 102.0)
        els.append(line(64.0, 64.0, ex, ey, stroke=p["stroke"], sw=1.75, role="contour"))
        for k in range(n_st):
            a = math.radians(-90.0 + k * 72.0)
            sx, sy = cl(64.0 + 34.0 * math.cos(a), 24.0, 104.0), cl(64.0 + 34.0 * math.sin(a), 24.0, 104.0)
            spal = p if k == sub else (q if k % 2 == 0 else r)
            els.append(rect(sx - 9.0, sy - 6.5, 18.0, 13.0, rx=2.5, fill=spal["tint"], stroke=spal["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 64.0, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        els.append(rect(18.0, 96.0, 92.0, 9.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.4, role="contour"))
        if mode == 1:
            # Cylindrical rotating automated CO2 incubator carousel cabinet on left
            els.append(rect(20.0, 22.0, 32.0, 74.0, rx=9.0, fill=q["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
            els.append(ellipse(36.0, 25.0, 14.0, 3.2, fill=WHITE, stroke=g["stroke"], sw=1.1, role="detail"))
        else:
            els.append(rect(22.0, 22.0, 28.0, 74.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
        active_slot = sub
        for s in range(5):
            sy = 31.0 + s * 12.5
            if s != active_slot:
                els.append(rect(26.0, sy, 20.0, 5.8, rx=1.2, fill=p["base"] if s % 2 == 0 else q["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
            else:
                els.append(line(26.0, sy + 5.2, 46.0, sy + 5.2, stroke=g["shade"], sw=1.0, dash="2 2", role="detail"))

        els.append(rect(68.0, 82.0, 14.0, 14.0, rx=2.0, fill=g["shade"], stroke=g["stroke"], sw=1.3, role="contour"))
        arm_y = 32.0 + active_slot * 12.0
        els.append(polyline([(75.0, 82.0), (88.0, 62.0), (68.0, arm_y)], stroke=g["stroke"], sw=1.75, role="contour"))
        els.append(circle(88.0, 62.0, 3.8, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(circle(68.0, arm_y, 3.4, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(rect(53.0, arm_y - 3.0, 15.0, 6.0, rx=1.2, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(path(f"M 52 {fmt(arm_y - 5.0)} L 68 {fmt(arm_y - 5.0)} M 52 {fmt(arm_y + 5.0)} L 68 {fmt(arm_y + 5.0)}", fill="none", stroke=g["stroke"], sw=1.1, role="detail"))

        if mode == 4:
            els.append(rect(92.0, 38.0, 16.0, 58.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
            els.append(path("M 95 48 L 105 48 M 95 60 L 105 60 M 95 72 L 105 72 M 95 84 L 105 84", fill="none", stroke=q["stroke"], sw=1.05, role="detail"))
        elif mode == 3:
            # Barcode laser reader + thermal plate sealer station on right
            els.append(rect(88.0, 64.0, 20.0, 32.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
            els.append(line(88.0, 74.0, 70.0, cl(arm_y + 2.0, 30.0, 88.0), stroke=PALETTES["terracotta"]["stroke"], sw=1.15, dash="2.5 1.5", role="detail"))
            els.append(rect(91.0, 69.0, 14.0, 6.0, rx=1.2, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
        else:
            els.append(rect(88.0, 74.0, 20.0, 22.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
            els.append(line(91.0, 81.0, 105.0, 81.0, stroke=q["stroke"], sw=1.15, role="detail"))
    return els


# 33. Automated Colony Picker
def render_33_colony_picker(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:agar_vision_pick, 1:multipin_head, 2:fluorescence_screen, 3:ipsc_colony_cut, 4:deepwell_inoculation
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 20.0, 92.0, 6.5, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
    els.append(rect(28.0, 26.5, 16.0, 13.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
    els.append(circle(36.0, 33.0, 3.2, fill=q["base"], stroke=q["stroke"], sw=1.0, role="detail"))
    els.append(polygon([(31.0, 39.5), (41.0, 39.5), (52.0, 72.0), (22.0, 72.0)], fill=q["tint"], stroke=q["stroke"], sw=0.95, role="detail"))

    px = 66.0 + (sub - 2) * 5.0
    els.append(rect(px - 11.0, 26.5, 22.0, 16.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    n_pins = 5 if mode == 1 else (1 if mode == 3 else 3)
    pin_cmds: List[str] = []
    for k in range(n_pins):
        kx = px if n_pins == 1 else ((px - 8.0) + k * (16.0 / max(1, n_pins - 1)))
        drop = 77.0 if k == (sub % n_pins) else 61.0
        pin_cmds.append(f"M {fmt(kx)} 42.5 L {fmt(kx)} {fmt(drop)}")
    els.append(path(" ".join(pin_cmds), fill="none", stroke=g["stroke"], sw=1.35, role="contour"))

    if mode == 4:
        # Split deck: Q-tray agar dish on left + 96-deep-well inoculation block on right
        els.append(rect(18.0, 72.0, 52.0, 32.0, rx=4.0, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.4, role="contour"))
        els.append(rect(74.0, 72.0, 36.0, 32.0, rx=3.5, fill=q["tint"], stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(path("M 83 72 L 83 104 M 92 72 L 92 104 M 101 72 L 101 104", fill="none", stroke=q["stroke"], sw=1.0, role="detail"))
        els.append(path(circles_d([(32.0, 84.0), (46.0, 91.0), (58.0, 83.0)], 2.9), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
        els.append(path(arrow_d(52.0, 62.0, 90.0, 62.0, head=3.0), fill="none", stroke=r["stroke"], sw=1.2, dash="2.5 2", role="detail"))
        return els

    els.append(rect(20.0, 72.0, 88.0, 32.0, rx=4.5, fill=TISSUE_LIGHT, stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(25.0, 76.0, 78.0, 24.0, rx=3.0, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))

    pos_cols = [(36.0, 85.0), (54.0, 91.0), (px, 84.0), (86.0, 89.0)]
    neg_cols = [(44.0, 93.0), (74.0, 94.0), (93.0, 82.0)]
    els.append(path(circles_d(pos_cols, 3.1), fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
    els.append(path(circles_d(neg_cols, 2.2), fill=g["tint"], stroke=g["shade"], sw=0.9, role="detail"))
    tx, ty = pos_cols[sub % len(pos_cols)]
    els.append(rect(tx - 5.5, ty - 5.5, 11.0, 11.0, rx=1.2, fill="none", stroke=r["stroke"], sw=1.2, role="contour"))
    if mode == 2:
        # Fluorescence excitation ring halo around GFP+ positive colonies
        els.append(path(circles_d(pos_cols, 5.0), fill="none", stroke=q["stroke"], sw=0.95, dash="2 1.5", role="detail"))
    elif mode == 3:
        # Stem-cell iPSC colony cross-cut grid lines inside target colony
        els.append(path(f"M {fmt(tx - 4.0)} {fmt(ty)} L {fmt(tx + 4.0)} {fmt(ty)} M {fmt(tx)} {fmt(ty - 4.0)} L {fmt(tx)} {fmt(ty + 4.0)}", fill="none", stroke=WHITE, sw=1.1, role="detail"))
    return els


# 34. Automated Magnetic Bead Extraction Deck
def render_34_magbead_extraction_deck(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:mag_capture_sidewall, 1:wash_aspiration, 2:dna_elution_helix, 3:ring_magnet_plate, 4:mag_rod_comb
    sub = idx % 5
    els: List[str] = []

    if mode == 4:
        els.append(rect(22.0, 20.0, 84.0, 9.0, rx=2.5, fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        dip = 62.0 + sub * 4.5
        for k in range(4):
            rx = 32.0 + k * 21.0
            els.append(rect(rx - 3.5, 29.0, 7.0, dip - 29.0, rx=2.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.15, role="contour"))
            els.append(rect(rx - 8.5, 58.0, 17.0, 44.0, rx=2.5, fill=p["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
            bpts = [(rx - 4.5, dip - 5.0), (rx + 4.5, dip - 5.0), (rx, dip + 2.0)]
            els.append(path(circles_d(bpts, 1.8), fill=g["stroke"], stroke="none"))
        return els

    if mode == 3:
        # Top-down concentric ring-magnet plate pulling paramagnetic beads into bottom donut rings
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        for rw in range(2):
            for cl_i in range(3):
                wx = 36.0 + cl_i * 28.0
                wy = 46.0 + rw * 36.0
                els.append(circle(wx, wy, 11.5, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2, role="contour"))
                els.append(circle(wx, wy, 8.2, fill=WHITE, stroke=g["stroke"], sw=1.1, role="contour"))
                # Donut ring of attracted magnetic beads around center clearance
                n_b = 6 + sub
                bpts = [(wx + 5.6 * math.cos(2 * math.pi * j / n_b), wy + 5.6 * math.sin(2 * math.pi * j / n_b)) for j in range(n_b)]
                els.append(path(circles_d(bpts, 1.45), fill=g["stroke"], stroke="none"))
        return els

    els.append(rect(18.0, 88.0, 92.0, 16.0, rx=3.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    for k in range(3):
        wx = 26.0 + k * 27.0
        els.append(rect(wx, 48.0, 22.0, 40.0, rx=3.0, fill=p["tint"], stroke=g["stroke"], sw=1.3, role="contour"))
        liq_y = 58.0 + (10.0 if mode == 1 else 0.0)
        els.append(rect(wx + 1.2, liq_y, 19.6, 87.0 - liq_y, rx=1.5, fill=q["tint"], stroke="none"))
        if mode == 2:
            bpts = [(wx + 6.0 + (j % 3) * 5.0, 72.0 + (j // 3) * 6.0) for j in range(5)]
        else:
            bpts = [(wx + 18.0, 64.0 + j * 4.5) for j in range(4)]
        els.append(path(circles_d(bpts, 1.75), fill=g["stroke"], stroke="none"))

    mag_y = 84.0 if mode == 2 else (60.0 + sub * 1.6)
    for mx in (49.0, 76.0):
        els.append(rect(mx, mag_y, 4.0, 94.0 - mag_y, rx=1.2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.15, role="contour"))

    if mode == 2:
        els.extend(bdna_helix(28.0, 31.0, 100.0, 31.0, 6.2, 2.2 + sub * 0.25, p, n_rungs=10, sw=1.3))
    else:
        for k in range(3):
            tx = 32.0 + k * 27.0
            els.append(polygon([(tx - 3.0, 22.0), (tx + 3.0, 22.0), (tx + 1.2, 54.0 + sub * 2.0), (tx - 1.2, 54.0 + sub * 2.0)], fill=g["tint"], stroke=g["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(64.0, 44.0, 64.0, 24.0, head=2.8), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
    return els


# 35. Microfluidic qPCR / dPCR Nanowell Chip
def render_35_microfluidic_qpcr_dpcr_chip(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:dpcr_nanowell_binary, 1:duplex_2color_dpcr, 2:qpcr_sigmoidal_amp, 3:dna_thermal_cycling, 4:chamber_array_load
    sub = idx % 5
    els: List[str] = []

    if mode == 2:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(path("M 28 48 L 102 48 M 28 70 L 102 70 M 52 28 L 52 94 M 77 28 L 77 94", fill="none", stroke=g["tint"], sw=0.9, role="detail"))
        els.append(polyline([(28.0, 28.0), (28.0, 94.0), (102.0, 94.0)], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(28.0, 74.0, 102.0, 74.0, stroke=g["shade"], sw=1.0, dash="3 2", role="detail"))
        for c_i, cpal in enumerate((p, q, r)):
            ct = 46.0 + c_i * 12.0 + sub * 1.6
            pts = [(28.0 + k * 7.4, 92.0 - 56.0 / (1.0 + math.exp(-0.22 * (28.0 + k * 7.4 - ct)))) for k in range(11)]
            els.append(path(smooth_d(pts), fill="none", stroke=cpal["stroke"], sw=1.45, role="contour"))
            els.append(circle(cl(ct, 32.0, 98.0), 74.0, 2.2, fill=cpal["base"], stroke=cpal["stroke"], sw=0.85, role="detail"))
        return els

    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(rect(24.0, 44.0, 80.0, 56.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    # Heated Peltier thermal block status bars along bottom border
    els.append(line(28.0, 104.0, 100.0, 104.0, stroke=PALETTES["terracotta"]["stroke"], sw=1.45, dash="6 3", role="detail"))

    if mode == 3:
        els.extend(bdna_helix(28.0, 32.0, 100.0, 32.0, 5.2, 2.4 + sub * 0.2, p, n_rungs=10, sw=1.25))
    elif mode == 4:
        # Dead-end vacuum loading manifold with perimeter vacuum suction moat + directional arrows
        els.append(path("M 21.5 41.5 L 106.5 41.5 L 106.5 102.5 L 21.5 102.5 Z", fill="none", stroke=q["stroke"], sw=1.05, dash="3 2", role="detail"))
        els.append(path("M 26 32 L 102 32 M 38 32 L 38 44 M 64 32 L 64 44 M 90 32 L 90 44", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(26.0, 32.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(circle(102.0, 32.0, 3.2, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        els.append(path(arrow_d(32.0, 26.0, 96.0, 26.0, head=2.6), fill="none", stroke=q["stroke"], sw=1.1, role="detail"))
    else:
        els.append(path("M 26 32 L 102 32 M 34 32 L 34 44 M 54 32 L 54 44 M 74 32 L 74 44 M 94 32 L 94 44", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(26.0, 32.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(circle(102.0, 32.0, 3.2, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))

    pos_a: List[Tuple[float, float]] = []
    pos_b: List[Tuple[float, float]] = []
    neg_w: List[Tuple[float, float]] = []
    for rw in range(4):
        for cl_i in range(6):
            wx = 31.5 + cl_i * 13.0
            wy = 51.5 + rw * 13.5
            # Distinct deterministic Poisson occupancy pattern for every (mode, sub)
            hval = (rw * 11 + cl_i * 7 + sub * 5 + mode * 13) % 17
            thresh = 4 + sub if mode == 0 else (5 + (sub % 4))
            if hval < thresh:
                pos_a.append((wx, wy))
            elif mode == 1 and hval < thresh + 5:
                pos_b.append((wx, wy))
            else:
                neg_w.append((wx, wy))
    if neg_w:
        els.append(path(circles_d(neg_w, 3.5), fill=g["tint"], stroke=g["shade"], sw=0.95, role="detail"))
    if pos_a:
        els.append(path(circles_d(pos_a, 3.8), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(path(circles_d(pos_a, 1.4), fill=WHITE, stroke="none"))
    if pos_b:
        els.append(path(circles_d(pos_b, 3.8), fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))
    return els


# 36. High-Content Automated Confocal Plate Imager
def render_36_hcs_confocal_imager(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:spinning_disk_confocal, 1:laser_autofocus_stage, 2:multi_channel_dichroic, 3:z_stack_organoid, 4:well_segmentation_fov
    sub = idx % 5
    els: List[str] = []

    if mode == 4:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        for rw in range(2):
            for cl_i in range(2):
                fx = 24.0 + cl_i * 42.0
                fy = 26.0 + rw * 40.0
                els.append(rect(fx, fy, 38.0, 36.0, rx=3.0, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
                cpts = [(fx + 9.0 + (k % 2) * 15.0 + sub * 1.1, fy + 10.0 + (k // 2) * 14.0 + (sub % 3) * 0.8) for k in range(4)]
                fpal = p if (rw + cl_i) % 2 == 0 else q
                els.append(path(circles_d(cpts, 4.4 + (sub % 3) * 0.3), fill=fpal["tint"], stroke=fpal["stroke"], sw=1.05, role="contour"))
                els.append(path(circles_d(cpts, 1.9), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
        return els

    sx = 22.0 + (sub - 2) * 2.2
    els.append(rect(sx, 22.0, 84.0, 12.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.4, role="contour"))
    w_cmds = [f"M {fmt(sx + 8 + k * 11)} 23 L {fmt(sx + 8 + k * 11)} 33" for k in range(7)]
    els.append(path(" ".join(w_cmds), fill="none", stroke=g["shade"], sw=0.95, role="detail"))
    els.append(circle(64.0, 28.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    els.append(polygon([(55.0, 42.0), (73.0, 42.0), (77.0, 56.0), (51.0, 56.0)], fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
    els.append(polygon([(61.0, 34.0), (67.0, 34.0), (72.0, 42.0), (56.0, 42.0)], fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))

    els.append(rect(54.0, 62.0, 20.0, 20.0, rx=2.0, fill=WHITE, stroke=g["stroke"], sw=1.25, role="contour"))
    els.append(line(55.0, 81.0, 73.0, 63.0, stroke=q["stroke"], sw=1.4, role="contour"))

    if mode == 2:
        # 4-laser multi-channel combiner box with 3 parallel beam paths entering dichroic cube
        els.append(rect(18.0, 58.0, 16.0, 28.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(line(34.0, 64.0, 54.0, 64.0, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(34.0, 72.0, 64.0, 72.0, stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(line(34.0, 80.0, 54.0, 80.0, stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(line(64.0, 72.0, 64.0, 34.0, stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        els.append(rect(18.0, 66.0, 16.0, 12.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(34.0, 72.0, 64.0, 72.0, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(64.0, 72.0, 64.0, 34.0, stroke=p["stroke"], sw=1.3, role="contour"))

    if mode in (0, 2):
        els.append(ellipse(64.0, 88.0, 18.0, 4.2, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(path(circles_d([(54.0, 88.0), (60.0, 88.0), (68.0, 88.0), (74.0, 88.0)], 1.2), fill=WHITE, stroke=q["stroke"], sw=0.8, role="detail"))
    els.append(rect(52.0, 95.0, 24.0, 11.0, rx=2.5, fill=g["tint"], stroke=g["stroke"], sw=1.35, role="contour"))
    els.append(line(64.0, 72.0, 64.0, 95.0, stroke=r["stroke"], sw=1.35, dash="3 1.5", role="detail"))

    if mode == 3:
        els.append(path("M 86 24 L 96 24 M 86 28 L 96 28 M 86 32 L 96 32", fill="none", stroke=r["stroke"], sw=1.15, role="detail"))
    elif mode == 1:
        els.append(path(double_arrow_d(24.0, 18.0, 104.0, 18.0, head=2.6), fill="none", stroke=g["shade"], sw=1.05, role="detail"))
    return els


# 37. Perfusion Bioreactor (Hollow-Fiber, Stirred-Tank, Wave Bag)
def render_37_perfusion_bioreactor(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:hollow_fiber_cartridge, 1:stirred_tank_atf, 2:wave_bag_rocking, 3:packed_bed_perfusion, 4:single_use_sparger
    sub = idx % 5
    els: List[str] = []

    if mode == 0:
        els.append(rect(24.0, 38.0, 80.0, 52.0, rx=9.0, fill=p["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(18.0, 56.0, 8.0, 16.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(rect(102.0, 56.0, 8.0, 16.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.25, role="contour"))
        els.append(rect(40.0, 26.0, 10.0, 12.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(rect(78.0, 90.0, 10.0, 12.0, rx=2.0, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        n_fib = 3 + sub  # 3, 4, 5, 6, 7 unique capillary fibers!
        for k in range(n_fib):
            fy = 46.0 + k * (36.0 / max(1, n_fib - 1))
            els.append(rect(28.0, fy - 1.8, 72.0, 3.6, rx=1.6, fill=WHITE, stroke=p["stroke"], sw=1.0, role="contour"))
        cpts = [(40.0 + (k % 4) * 14.0 + sub * 0.9, 51.0 + (k // 4) * 19.0) for k in range(8)]
        els.append(path(circles_d(cpts, 1.9), fill=r["base"], stroke=r["stroke"], sw=0.8, role="detail"))
    elif mode == 2:
        tilt = -9.0 + sub * 4.5
        dy = math.tan(math.radians(tilt)) * 38.0
        els.append(rect(44.0, 101.0, 40.0, 6.0, rx=2.0, fill=g["tint"], stroke=g["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(56.0, 101.0), (72.0, 101.0), (64.0, 85.0)], fill=g["base"], stroke=g["stroke"], sw=1.35, role="contour"))
        els.append(line(22.0, cl(83.0 - dy, 68.0, 95.0), 106.0, cl(83.0 + dy, 68.0, 95.0), stroke=g["stroke"], sw=1.65, role="contour"))
        y_l = cl(81.0 - dy, 66.0, 93.0)
        y_r = cl(81.0 + dy, 66.0, 93.0)
        els.append(path(
            f"M 24 {fmt(y_l)} Q 24 {fmt(y_l - 34)} 64 {fmt(0.5*(y_l + y_r) - 38)} Q 104 {fmt(y_r - 34)} 104 {fmt(y_r)} Z",
            fill=WHITE, stroke=g["stroke"], sw=1.4, role="contour",
        ))
        wpts = wave_pts(27.0, 101.0, 0.5 * (y_l + y_r) - 14.0, 4.5, 1.4, n=18, phase=sub * 0.8)
        els.append(path(smooth_d(wpts) + f" L 101 {fmt(y_r - 2)} L 27 {fmt(y_l - 2)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 44 46 L 44 30 L 30 30 M 84 46 L 84 30 L 98 30", fill="none", stroke=q["stroke"], sw=1.25, role="detail"))
        els.append(circle(30.0, 30.0, 2.5, fill=q["base"], stroke=q["stroke"], sw=0.9, role="detail"))
        els.append(circle(98.0, 30.0, 2.5, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
        els.append(path(double_arrow_d(30.0, 96.0, 98.0, 96.0, head=2.6), fill="none", stroke=r["stroke"], sw=1.1, role="detail"))
    elif mode == 4:
        # Microsparged high-density single-use conical-bottom suspension bioreactor (no external ATF loop)
        els.append(path("M 32 26 L 96 26 L 96 78 L 64 104 L 32 78 Z", fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(path("M 34 46 L 94 46 L 94 77 L 64 101 L 34 77 Z", fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(28.0, 21.0, 72.0, 6.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(line(64.0, 27.0, 64.0, 82.0, stroke=g["stroke"], sw=1.5, role="contour"))
        bw = 14.0 + sub * 1.2
        els.append(rect(64.0 - bw, 68.0, bw * 2.0, 5.0, rx=1.2, fill=g["base"], stroke=g["stroke"], sw=1.15, role="contour"))
        # Micro-sparger ring at conical bottom emitting dense O2 bubble plume
        els.append(rect(52.0, 86.0, 24.0, 4.0, rx=1.5, fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
        bpts = [(48.0 + (k % 4) * 10.5, 81.0 - (k // 4) * 11.0 - sub * 1.4) for k in range(8)]
        els.append(path(circles_d(bpts, 1.7), fill=WHITE, stroke=q["stroke"], sw=0.85, role="detail"))
        # Sidewall mixing baffles + inline DO sensor probe + headplate exhaust vent
        els.append(line(36.0, 48.0, 36.0, 74.0, stroke=g["shade"], sw=1.15, role="detail"))
        els.append(line(92.0, 48.0, 92.0, 74.0, stroke=g["shade"], sw=1.15, role="detail"))
        els.append(line(80.0, 27.0, 80.0, 62.0, stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(circle(80.0, 63.0, 2.2, fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
    else:
        els.append(rect(28.0, 26.0, 56.0, 76.0, rx=10.0, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(30.0, 44.0, 52.0, 56.0, rx=7.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(24.0, 22.0, 64.0, 6.0, rx=2.0, fill=g["base"], stroke=g["stroke"], sw=1.3, role="contour"))
        els.append(line(56.0, 28.0, 56.0, 88.0, stroke=g["stroke"], sw=1.5, role="contour"))
        for iy in (64.0, 82.0):
            bw = 13.0 + sub * 0.9
            els.append(rect(56.0 - bw, iy - 2.5, bw * 2.0, 5.0, rx=1.2, fill=g["base"], stroke=g["stroke"], sw=1.15, role="contour"))
        bpts = [(42.0 + (k % 3) * 14.0, 92.0 - (k // 3) * 14.0 - sub * 1.2) for k in range(6)]
        els.append(path(circles_d(bpts, 1.8), fill=WHITE, stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(path("M 84 62 L 99 62 L 99 88 L 84 88", fill="none", stroke=q["stroke"], sw=1.35, role="contour"))
        els.append(rect(93.0, 67.0, 12.0, 16.0, rx=3.0, fill=q["base"], stroke=q["stroke"], sw=1.2, role="contour"))
        if mode == 3:
            els.append(path("M 34 74 L 78 74 L 78 92 L 34 92 Z", fill=r["tint"], stroke=r["stroke"], sw=1.1, dash="3 1.5", role="detail"))
    return els


# 38. Benchtop Cell-Free Synthesis Microreactor (TX-TL)
def render_38_cell_free_microreactor(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:dialysis_cecf, 1:feed_refresh_pump, 2:synthetic_vesicle_txtl, 3:paper_lyophilized_txtl, 4:poc_purify_cartridge
    sub = idx % 5
    els: List[str] = []

    if mode == 2:
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(24.0, 26.0, 80.0, 76.0, rx=4.0, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))
        els.extend(lipid_bilayer(27.0, 101.0, 44.0, 4.5, q, curve=-(3.5 + sub * 0.9), head_r=1.6, max_heads_per_leaflet=11))
        els.extend(bdna_helix(32.0, 70.0, 74.0, 70.0, 5.2, 2.0 + sub * 0.2, p, n_rungs=8, sw=1.25))
        els.append(ellipse(86.0, 68.0, 6.5, 4.5, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(86.0, 74.5, 4.8, 3.4, fill=r["tint"], stroke=r["stroke"], sw=1.05, role="contour"))
        els.append(path(smooth_d(wave_pts(42.0, 96.0, 88.0, 3.2, 2.5, 16)), fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
        return els

    if mode == 3:
        # Freeze-dried lyophilized paper-disc TX-TL reaction card + rehydration water droplet
        els.append(rect(18.0, 48.0, 92.0, 56.0, rx=6.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        # Pipette rehydration droplet falling onto lyophilized paper disc
        drop_y = 26.0 + sub * 2.2
        els.append(path(f"M 64 {fmt(drop_y - 5.5)} C 68 {fmt(drop_y)}, 68 {fmt(drop_y + 4.0)}, 64 {fmt(drop_y + 4.0)} C 60 {fmt(drop_y + 4.0)}, 60 {fmt(drop_y)}, 64 {fmt(drop_y - 5.5)} Z", fill=q["base"], stroke=q["stroke"], sw=1.1, role="contour"))
        els.append(circle(64.0, 76.0, 21.0, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(bdna_helix(48.0, 76.0, 80.0, 76.0, 4.4, 1.5 + sub * 0.2, p, n_rungs=6, sw=1.15))
        els.append(circle(31.0, 76.0, 6.5, fill=r["tint"], stroke=r["stroke"], sw=1.1, role="contour"))
        els.append(circle(97.0, 76.0, 6.5, fill=q["tint"], stroke=q["stroke"], sw=1.1, role="contour"))
        return els

    if mode == 4:
        # Point-of-care benchtop biologics cartridge: TX-TL synthesis chamber -> affinity purification column -> dose vial
        els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(rect(24.0, 30.0, 40.0, 50.0, rx=3.5, fill=WHITE, stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(bdna_helix(27.0, 54.0, 61.0, 54.0, 4.6, 1.6 + sub * 0.2, p, n_rungs=6, sw=1.15))
        # Affinity capture resin column in middle-right
        els.append(rect(72.0, 32.0, 14.0, 46.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(path(circles_d([(79.0, 42.0), (79.0, 52.0), (79.0, 62.0), (79.0, 71.0)], 2.6), fill=q["base"], stroke=q["stroke"], sw=0.85, role="detail"))
        # Purified biologic dose vial on far right
        els.append(rect(92.0, 44.0, 13.0, 34.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.2, role="contour"))
        els.append(path(arrow_d(64.0, 54.0, 72.0, 54.0, head=2.4) + " " + arrow_d(86.0, 54.0, 92.0, 54.0, head=2.4), fill="none", stroke=g["stroke"], sw=1.15, role="detail"))
        els.append(rect(24.0, 86.0, 81.0, 12.0, rx=2.5, fill=WHITE, stroke=g["shade"], sw=1.05, role="detail"))
        return els

    # Mode 0 (dialysis CECF) & Mode 1 (pumped continuous nutrient-refresh TX-TL)
    els.append(rect(18.0, 22.0, 92.0, 84.0, rx=6.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    y_dial = 68.0 + (sub - 2) * 1.1
    els.append(rect(24.0, 28.0, 80.0, y_dial - 28.0, rx=3.0, fill=WHITE, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(24.0, y_dial, 80.0, 100.0 - y_dial, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.2, role="contour"))
    els.append(path(porous_membrane_d(25.0, 103.0, y_dial, 8 + sub, h=2.5), fill=g["base"], stroke=g["stroke"], sw=0.95, role="contour"))
    els.extend(bdna_helix(29.0, 44.0, 68.0, 44.0, 4.8, 1.8 + sub * 0.2, p, n_rungs=8, sw=1.2))
    els.append(path(arrow_d(70.0, 44.0, 80.0, 44.0, head=2.8), fill="none", stroke=g["stroke"], sw=1.2, role="detail"))
    els.append(circle(88.0, 42.0, 5.2, fill=r["base"], stroke=r["stroke"], sw=1.15, role="contour"))
    els.append(circle(88.0, 49.0, 3.6, fill=r["tint"], stroke=r["stroke"], sw=1.0, role="contour"))
    els.append(polygon(regular_polygon_pts(97.0, 54.0, 4.2, 5), fill=q["base"], stroke=q["stroke"], sw=1.0, role="contour"))
    els.append(path(
        arrow_d(42.0, 92.0, 42.0, y_dial - 5.0, head=2.8) + " " + arrow_d(84.0, y_dial - 5.0, 84.0, 92.0, head=2.8),
        fill="none", stroke=q["stroke"], sw=1.2, dash="2.5 2", role="detail",
    ))
    els.append(path(arrow_d(28.0, 91.0, 100.0, 91.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.15, role="detail"))
    if mode == 1:
        # Rotary peristaltic feed-refresh pump rotor icon in lower center
        els.append(circle(64.0, 84.0, 7.0, fill=WHITE, stroke=q["stroke"], sw=1.2, role="contour"))
        els.append(path(circles_d([(64.0, 80.2), (60.7, 86.0), (67.3, 86.0)], 1.5), fill=q["base"], stroke=q["stroke"], sw=0.8, role="detail"))
    return els


# 39. Closed-System Automated CAR-T Cell Processor
def render_39_cart_cell_processor(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:full_closed_cart, 1:centrifuge_cultivation_chamber, 2:viral_transduction, 3:magnetic_cd4_cd8_select, 4:harvest_formulation
    sub = idx % 5
    els: List[str] = []

    if mode == 1:
        # Magnified closed-system centrifugal wash & cultivation drum chamber
        els.append(rect(18.0, 20.0, 92.0, 88.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
        els.append(circle(64.0, 64.0, 31.0, fill=WHITE, stroke=g["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 64.0, 23.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64.0, 64.0, 8.5, fill=g["base"], stroke=g["stroke"], sw=1.2, role="contour"))
        # Centrifugal cell pellet arc & spinning T-cells
        n_t = 6 + sub
        tpts = [(64.0 + 16.0 * math.cos(2 * math.pi * k / n_t + sub * 0.35), 64.0 + 16.0 * math.sin(2 * math.pi * k / n_t + sub * 0.35)) for k in range(n_t)]
        els.append(path(circles_d(tpts, 2.8), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
        # Top feed tubing & side supernatant waste port
        els.append(line(64.0, 20.0, 64.0, 33.0, stroke=q["stroke"], sw=1.4, role="contour"))
        els.append(line(95.0, 64.0, 108.0, 64.0, stroke=r["stroke"], sw=1.4, role="contour"))
        els.append(path(arrow_d(28.0, 30.0, 44.0, 26.0, head=2.8) + " " + arrow_d(100.0, 98.0, 84.0, 102.0, head=2.8), fill="none", stroke=q["stroke"], sw=1.2, role="detail"))
        return els

    els.append(rect(18.0, 20.0, 92.0, 88.0, rx=7.0, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))
    bag_pals = (p, q, r)
    for k in range(3):
        bx = 26.0 + k * 27.0
        bp = bag_pals[k]
        els.append(rect(bx, 25.0, 18.0, 16.0, rx=3.5, fill=bp["tint"], stroke=bp["stroke"], sw=1.2, role="contour"))
        els.append(line(bx + 9.0, 41.0, bx + 9.0, 50.0, stroke=g["stroke"], sw=1.25, role="detail"))

    els.append(rect(24.0, 50.0, 80.0, 6.0, rx=2.5, fill=WHITE, stroke=g["stroke"], sw=1.2, role="contour"))
    els.append(path(circles_d([(35.0, 53.0), (54.0, 53.0), (74.0, 53.0), (93.0, 53.0)], 2.1), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    cx, cy = 52.0, 81.0
    rad = 17.5 + (sub % 2) * 1.2
    els.append(circle(cx, cy, rad, fill=WHITE, stroke=g["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, rad - 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
    n_t = 4 + sub  # 4, 5, 6, 7, 8 unique T-cell counts!
    tpts = [(cx + 8.0 * math.cos(2 * math.pi * k / n_t + sub * 0.4), cy + 8.0 * math.sin(2 * math.pi * k / n_t + sub * 0.4)) for k in range(n_t)]
    els.append(path(circles_d(tpts, 2.5), fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
    if mode == 2:
        for k in range(3):
            vx, vy = cx - 6.0 + k * 6.0, cy - 2.0 + (k % 2) * 4.0
            els.append(polygon(regular_polygon_pts(vx, vy, 2.3, 6), fill=r["base"], stroke=r["stroke"], sw=0.85, role="detail"))
    elif mode == 3:
        els.append(rect(82.0, 63.0, 12.0, 34.0, rx=3.5, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.25, role="contour"))
        els.append(path("M 84 72 L 92 72 M 84 80 L 92 80 M 84 88 L 92 88", fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.1, role="detail"))
    elif mode == 4:
        # Dual sterile final harvest & cryopreservation cassette bags + heat-weld line
        els.append(rect(78.0, 63.0, 12.0, 34.0, rx=3.0, fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
        els.append(rect(93.0, 63.0, 12.0, 34.0, rx=3.0, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(cx + rad, cy, 77.0, cy, head=2.5), fill="none", stroke=r["stroke"], sw=1.2, role="detail"))
    else:
        els.append(rect(82.0, 68.0, 20.0, 28.0, rx=4.0, fill=r["tint"], stroke=r["stroke"], sw=1.3, role="contour"))
        els.append(path(arrow_d(cx + rad, cy, 81.0, cy, head=2.8), fill="none", stroke=r["stroke"], sw=1.25, role="detail"))
        els.append(circle(92.0, 82.0, 4.0, fill=r["base"], stroke=r["stroke"], sw=1.0, role="detail"))
    els.append(line(52.0, 56.0, 52.0, cy - rad, stroke=g["stroke"], sw=1.35, role="contour"))
    return els


# 40. Continuous-Flow Microchemical Synthesizer
def render_40_continuous_flow_synthesizer(pal: str, idx: int, sp: Dict[str, Any]) -> List[str]:
    p = PALETTES[pal]
    q = sec_pal(pal, 1)
    r = sec_pal(pal, 2)
    g = PALETTES["lab_graphite"]
    mode = idx // 5  # 0:coil_microreactor, 1:photoredox_flow_led, 2:packed_catalyst_cartridge, 3:multistep_telescope, 4:inline_ir_bpr
    sub = idx % 5
    els: List[str] = []

    els.append(rect(18.0, 28.0, 16.0, 22.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(18.0, 74.0, 16.0, 22.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.25, role="contour"))
    els.append(path("M 34 39 L 44 39 L 44 85 L 34 85 M 44 62 L 52 62", fill="none", stroke=g["stroke"], sw=1.4, role="contour"))
    els.append(circle(44.0, 62.0, 3.5, fill=r["base"], stroke=r["stroke"], sw=1.05, role="contour"))

    els.append(rect(52.0, 24.0, 42.0, 76.0, rx=5.5, fill=g["tint"], stroke=g["stroke"], sw=1.45, role="contour"))

    if mode == 2:
        # Packed-bed catalyst cartridge with distinct bed height & particle count per sub=0..4
        bed_w = 20.0 + sub * 1.2
        els.append(rect(73.0 - bed_w * 0.5, 32.0, bed_w, 60.0, rx=4.0, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
        n_rows = 4 + sub  # 4, 5, 6, 7, 8 catalyst rows!
        beads = [(68.0 + (k % 2) * 10.0, 37.0 + (k // 2) * (50.0 / max(1, n_rows - 1))) for k in range(n_rows * 2)]
        els.append(path(circles_d(beads, 2.5), fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9, role="detail"))
    else:
        n_coils = 3 + sub  # 3, 4, 5, 6, 7 unique coil turns!
        c_cmds: List[str] = []
        for k in range(n_coils):
            yy = 34.0 + k * (56.0 / max(1, n_coils - 1))
            if k == 0:
                c_cmds = [f"M 52 {fmt(yy)}"]
            x_end = 88.0 if k % 2 == 0 else 58.0
            c_cmds.append(f"L {fmt(x_end)} {fmt(yy)}")
            if k < n_coils - 1:
                y_next = 34.0 + (k + 1) * (56.0 / max(1, n_coils - 1))
                c_cmds.append(f"L {fmt(x_end)} {fmt(y_next)}")
        els.append(path(" ".join(c_cmds), fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        if mode == 1:
            leds = [(60.0 + k * 8.5, 29.0) for k in range(4)]
            els.append(path(circles_d(leds, 2.2), fill=r["base"], stroke=r["stroke"], sw=0.9, role="detail"))
            els.append(path("M 60 32 L 60 44 M 77 32 L 77 44", fill="none", stroke=r["stroke"], sw=1.0, dash="2 2", role="detail"))
        elif mode == 3:
            els.append(path("M 73 18 L 73 34", fill="none", stroke=r["stroke"], sw=1.35, role="contour"))
            els.append(circle(73.0, 20.0, 2.8, fill=r["base"], stroke=r["stroke"], sw=0.95, role="contour"))

    els.append(line(94.0, 62.0, 102.0, 62.0, stroke=g["stroke"], sw=1.4, role="contour"))
    els.append(circle(98.0, 62.0, 3.6, fill=WHITE, stroke=g["stroke"], sw=1.15, role="contour"))
    els.append(polygon([(98.0, 86.0), (110.0, 86.0), (107.0, 68.0), (101.0, 68.0)], fill=r["tint"], stroke=r["stroke"], sw=1.25, role="contour"))
    if mode == 4:
        els.append(rect(96.0, 38.0, 14.0, 14.0, rx=2.5, fill=q["tint"], stroke=q["stroke"], sw=1.15, role="contour"))
        els.append(polyline([(98.0, 48.0), (101.0, 42.0), (104.0, 47.0), (108.0, 41.0)], stroke=q["stroke"], sw=1.05, role="detail"))
    return els


# ===========================================================================
# SVG BOUNDING-BOX & GEOMETRY HASH INSPECTOR (Zero External Dependencies)
# ===========================================================================

def _rotate_pt(x: float, y: float, deg: float, ox: float, oy: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = x - ox, y - oy
    return ox + dx * c - dy * s, oy + dx * s + dy * c


def _path_bbox(d: str) -> Tuple[float, float, float, float]:
    """Conservative tight bounding box over SVG path commands (M/L/H/V/C/S/Q/T/A/Z)."""
    tokens = _PATH_TOKEN_RE.findall(d)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    cmd = ""
    i = 0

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

    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
                continue
        if cmd in ("M", "m", "L", "l", "T", "t"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            if cmd.islower():
                x += cx
                y += cy
            cx, cy = x, y
            if cmd in ("M", "m"):
                sx, sy = cx, cy
                cmd = "l" if cmd == "m" else "L"
            upd(cx, cy)
        elif cmd in ("H", "h"):
            x = float(tokens[i])
            i += 1
            cx = (cx + x) if cmd == "h" else x
            upd(cx, cy)
        elif cmd in ("V", "v"):
            y = float(tokens[i])
            i += 1
            cy = (cy + y) if cmd == "v" else y
            upd(cx, cy)
        elif cmd in ("Q", "q", "S", "s"):
            x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            i += 4
            if cmd.islower():
                x1 += cx; y1 += cy; x2 += cx; y2 += cy
            upd(x1, y1); upd(x2, y2)
            cx, cy = x2, y2
        elif cmd in ("C", "c"):
            x1, y1 = float(tokens[i]), float(tokens[i + 1])
            x2, y2 = float(tokens[i + 2]), float(tokens[i + 3])
            x3, y3 = float(tokens[i + 4]), float(tokens[i + 5])
            i += 6
            if cmd.islower():
                x1 += cx; y1 += cy; x2 += cx; y2 += cy; x3 += cx; y3 += cy
            upd(x1, y1); upd(x2, y2); upd(x3, y3)
            cx, cy = x3, y3
        elif cmd in ("A", "a"):
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            # xrot, large, sweep = tokens[i+2..i+4]
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            i += 7
            if cmd == "a":
                x += cx; y += cy
            # Exact circle/arc extrema safe envelope around midpoint
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            upd(cx, cy); upd(x, y)
            if abs(rx - ry) < 1e-3 and abs(y - cy) < 1e-3 and abs(abs(x - cx) - 2.0 * rx) < 1e-2:
                # Exact horizontal semicircle (batched circle arc)
                upd(mx, cy - ry); upd(mx, cy + ry)
            else:
                upd(mx - min(rx, abs(x - cx) * 0.5 + rx * 0.25), my - ry)
                upd(mx + min(rx, abs(x - cx) * 0.5 + rx * 0.25), my + ry)
            cx, cy = x, y
        else:
            i += 1
    return min_x, min_y, max_x, max_y


def inspect_svg_geometry(svg_text: str) -> Tuple[int, Tuple[float, float, float, float]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    for el in root.iter():
        tag = local_name(el.tag)
        if tag not in PRIMITIVE_TAGS:
            continue
        prims += 1
        stroke = (el.attrib.get("stroke") or "none").strip().lower()
        sw = (float(el.attrib.get("stroke-width", "0") or 0.0) * 0.5) if stroke != "none" else 0.0
        tf = el.attrib.get("transform", "")
        rot_m = _ROT_RE.search(tf) if tf else None
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["rx"]), float(el.attrib["ry"])
            if rot_m:
                deg = float(rot_m.group(1))
                ox = float(rot_m.group(2)) if rot_m.group(2) else 0.0
                oy = float(rot_m.group(3)) if rot_m.group(3) else 0.0
                rcx, rcy = _rotate_pt(cx, cy, deg, ox, oy)
                ang = math.radians(deg)
                ex = math.hypot(rx * math.cos(ang), ry * math.sin(ang))
                ey = math.hypot(rx * math.sin(ang), ry * math.cos(ang))
                bx0, by0, bx1, by1 = rcx - ex - sw, rcy - ey - sw, rcx + ex + sw, rcy + ey + sw
            else:
                bx0, by0, bx1, by1 = cx - rx - sw, cy - ry - sw, cx + rx + sw, cy + ry + sw
        elif tag == "rect":
            x, y, w, h = float(el.attrib["x"]), float(el.attrib["y"]), float(el.attrib["width"]), float(el.attrib["height"])
            corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            if rot_m:
                deg = float(rot_m.group(1))
                ox = float(rot_m.group(2)) if rot_m.group(2) else 0.0
                oy = float(rot_m.group(3)) if rot_m.group(3) else 0.0
                corners = [_rotate_pt(px, py, deg, ox, oy) for px, py in corners]
            xs = [c[0] for c in corners]
            ys = [c[1] for c in corners]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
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
        min_x = min(min_x, bx0)
        min_y = min(min_y, by0)
        max_x = max(max_x, bx1)
        max_y = max(max_y, by1)
    return prims, (min_x, min_y, max_x, max_y)


def compute_geometry_hashes(svg_text: str) -> Tuple[str, str]:
    """Return (comment_stripped_sha256, colorless_geometry_sha256)."""
    no_comment = COMMENT_RE.sub("", svg_text).strip()
    h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
    colorless = _COLOR_ATTR_RE.sub("", no_comment)
    colorless = _HEX_RE.sub("", colorless).strip()
    h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()
    return h_geom, h_colorless


# ===========================================================================
# 40-ARCHETYPE SCIENTIFIC CATALOG (40 x 25 = 1,000 Curated Icons)
# ===========================================================================

ARCHETYPE_SPECS: List[Dict[str, Any]] = [
    {
        "slug": "lung_chip",
        "name": "Lung-on-Chip",
        "fn": render_01_lung_on_chip,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["organ-on-chip", "lung-on-chip", "air-liquid-interface", "pdms", "microfluidics"],
        "ontology": ["UBERON:0002048", "OBI:0001876", "CL:0002062"],
        "modes": [
            ("ali_baseline", "Air-Liquid Interface Alveolar-Capillary"),
            ("cyclic_strain", "Cyclic Vacuum Breathing Strain"),
            ("surfactant_film", "Alveolar Surfactant Lamellar Interface"),
            ("neutrophil_diapedesis", "Neutrophil Endothelial Transmigration"),
            ("pulmonary_edema", "Vascular-Leak Pulmonary Edema Model"),
        ],
        "states": [
            ("5pct_low_freq", "5% Strain 0.2 Hz"),
            ("8pct_physio", "8% Physiological Breathing"),
            ("10pct_tidal", "10% Tidal Inspiration"),
            ("12pct_deep", "12% Deep Stretch"),
            ("15pct_vent", "15% Mechanical Ventilation"),
        ],
    },
    {
        "slug": "gut_chip",
        "name": "Gut-on-Chip",
        "fn": render_02_gut_on_chip,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["organ-on-chip", "gut-on-chip", "microvilli", "peristalsis", "microbiome"],
        "ontology": ["UBERON:0002108", "CL:0000584", "OBI:0001876"],
        "modes": [
            ("villus_morphogenesis", "3D Crypt-Villus Morphogenesis"),
            ("peristaltic_wave", "Cyclic Peristaltic Shear Motion"),
            ("commensal_lumen", "Anaerobic Microbiome Commensal Lumen"),
            ("goblet_mucus", "Goblet Cell Mucin Hydrogel Layer"),
            ("leaky_gut", "Inflammatory Paracellular Barrier Leak"),
        ],
        "states": [
            ("duodenal", "Duodenal Segment"),
            ("jejunal", "Jejunal Absorptive"),
            ("ileal", "Ileal Mucosal"),
            ("colonic", "Colonic Crypt"),
            ("synbiotic", "Probiotic Co-Culture"),
        ],
    },
    {
        "slug": "bbb_chip",
        "name": "Blood-Brain Barrier Chip",
        "fn": render_03_bbb_nv_chip,
        "category": "receptors-membranes",
        "palette_base": "dusty_plum",
        "tags": ["organ-on-chip", "blood-brain-barrier", "neurovascular-unit", "astrocyte", "pericyte"],
        "ontology": ["UBERON:0000120", "CL:0000127", "CL:0000669"],
        "modes": [
            ("nvu_tri_culture", "Neurovascular Unit Endothelial-Pericyte-Astrocyte"),
            ("tight_junction_bilayer", "Claudin-5 Tight-Junction Lipid Bilayer"),
            ("pericyte_ensheathment", "Basal Lamina Pericyte Ensheathment"),
            ("receptor_transcytosis", "Transferrin Receptor-Mediated Transcytosis"),
            ("barrier_disruption", "Cytokine-Induced BBB Permeability Opening"),
        ],
        "states": [
            ("cortical", "Cortical Microvessel"),
            ("hippocampal", "Hippocampal Capillary"),
            ("low_shear", "Low Venular Shear"),
            ("arteriolar", "Arteriolar High Shear"),
            ("hypoxic", "Hypoxic-Ischemic Stress"),
        ],
    },
    {
        "slug": "liver_chip",
        "name": "Liver Sinusoid Chip",
        "fn": render_04_liver_sinusoid_chip,
        "category": "labware-assays",
        "palette_base": "terracotta",
        "tags": ["organ-on-chip", "liver-on-chip", "sinusoid", "zonation", "hepatocyte"],
        "ontology": ["UBERON:0001281", "CL:0000182", "OBI:0001876"],
        "modes": [
            ("o2_zonation_123", "Zone 1-2-3 Oxygen Gradient Sinusoid"),
            ("kupffer_stellate", "Kupffer & Stellate Space-of-Disse Niche"),
            ("bile_canaliculi", "Counter-Current Bile Canalicular Efflux"),
            ("cyp450_clearance", "Hepatic CYP450 Biotransformation Assay"),
            ("zone3_steatosis", "Pericentral Zone 3 Lipid Steatosis"),
        ],
        "states": [
            ("periportal_hi_o2", "Periportal High-O2"),
            ("midzonal_grad", "Midzonal Gradient"),
            ("pericentral_lo_o2", "Pericentral Low-O2"),
            ("fed_insulin", "Fed-State Metabolic"),
            ("dili_screen", "Hepatotoxicity Screen"),
        ],
    },
    {
        "slug": "kidney_chip",
        "name": "Kidney Proximal Tubule Chip",
        "fn": render_05_kidney_tubule_chip,
        "category": "labware-assays",
        "palette_base": "muted_ochre",
        "tags": ["organ-on-chip", "kidney-on-chip", "proximal-tubule", "brush-border", "nephron"],
        "ontology": ["UBERON:0004134", "CL:0002306", "GO:0070293"],
        "modes": [
            ("brush_border_reabs", "Polarized Brush-Border Solute Reabsorption"),
            ("sglt2_glucose", "SGLT2 Apical Glucose Transport"),
            ("oat_secretion", "Basolateral Organic Anion Secretion"),
            ("albumin_endocytosis", "Megalin Albumin Endocytosis Assay"),
            ("nephrotoxin_injury", "Cisplatin Brush-Border Injury Model"),
        ],
        "states": [
            ("s1_segment", "S1 Early Convoluted"),
            ("s2_segment", "S2 Mid Convoluted"),
            ("s3_segment", "S3 Straight Pars Recta"),
            ("fluid_shear", "Physiological Filtrate Shear"),
            ("osmotic_load", "Hyperosmotic Load"),
        ],
    },
    {
        "slug": "heart_chip",
        "name": "Heart-on-Chip",
        "fn": render_06_heart_on_chip,
        "category": "labware-assays",
        "palette_base": "terracotta",
        "tags": ["organ-on-chip", "heart-on-chip", "eht-pillars", "cantilever", "cardiomyocyte"],
        "ontology": ["UBERON:0000948", "CL:0000746", "GO:0060047"],
        "modes": [
            ("eht_systole", "Engineered Heart Tissue Systolic Pillar Deflection"),
            ("eht_diastole", "Engineered Heart Tissue Diastolic Relaxation"),
            ("mtf_cantilever", "Muscular Thin-Film Beating Cantilevers"),
            ("electrical_pacing", "Biphasic Carbon-Electrode Field Pacing"),
            ("calcium_transient", "Propagating Intracellular Calcium Wavefront"),
        ],
        "states": [
            ("1hz_baseline", "1 Hz Baseline Beat"),
            ("2hz_paced", "2 Hz Force-Frequency"),
            ("inotropic", "Positive Inotropic Response"),
            ("chronotropic", "Beta-Adrenergic Stimulation"),
            ("arrhythmia_screen", "Cardiotoxicity QT Screen"),
        ],
    },
    {
        "slug": "tumor_chip",
        "name": "Tumor-on-Chip",
        "fn": render_07_tumor_on_chip,
        "category": "cells-immune",
        "palette_base": "dusty_plum",
        "tags": ["organ-on-chip", "tumor-on-chip", "spheroid", "angiogenesis", "immune-extravasation"],
        "ontology": ["NCIT:C192884", "GO:0001525", "CL:0000084"],
        "modes": [
            ("vascular_spheroid", "Vascularized Hypoxic-Core Tumor Spheroid"),
            ("immune_extravasation", "T-Cell Vascular Extravasation & Infiltration"),
            ("angiogenic_sprout", "VEGF-Driven Microvascular Sprouting"),
            ("adc_perfusion", "Antibody-Drug Conjugate Vascular Perfusion"),
            ("metastatic_intravas", "Cancer Cell Endothelial Intravasation"),
        ],
        "states": [
            ("ecm_collagen", "Collagen-I Matrix"),
            ("ecm_fibrin", "Fibrin Angiogenic Gel"),
            ("hypoxic_core", "Hypoxic Necrotic Core"),
            ("car_t_infiltrate", "Effector Lymphocyte Flux"),
            ("checkpoint_blockade", "Immunotherapy Perfusion"),
        ],
    },
    {
        "slug": "body_chip",
        "name": "Multi-Organ Body-on-Chip",
        "fn": render_08_body_on_chip,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["organ-on-chip", "body-on-chip", "microphysiological", "fluidic-bus", "pk-pd"],
        "ontology": ["OBI:0001876", "EFO:0000001", "NCIT:C17005"],
        "modes": [
            ("quad_organ_loop", "4-Organ Recirculating Vascular Loop"),
            ("six_organ_bus", "6-Organ Linear Fluidic Bus Architecture"),
            ("gut_liver_kidney_adme", "Gut-Liver-Kidney First-Pass ADME Circuit"),
            ("cardiopulm_neuro", "Heart-Lung-Brain Coupled Microsystem"),
            ("rotary_modular_hub", "Modular Plug-and-Play Rotary Fluidic Hub"),
        ],
        "states": [
            ("serial_flow", "Serial Perfusion Mode"),
            ("parallel_shunt", "Parallel Shunt Flow"),
            ("pk_sampling", "Inline PK Sampling"),
            ("recirculating", "Closed Recirculation"),
            ("chronic_28d", "28-Day Chronic Dosing"),
        ],
    },
    {
        "slug": "barrier_chip",
        "name": "Epithelial Barrier-on-Chip",
        "fn": render_09_barrier_tissue_chip,
        "category": "receptors-membranes",
        "palette_base": "muted_ochre",
        "tags": ["organ-on-chip", "skin-on-chip", "placenta-on-chip", "cornea-on-chip", "barrier"],
        "ontology": ["UBERON:0001003", "UBERON:0001987", "UBERON:0000964"],
        "modes": [
            ("skin_epidermis_ali", "Full-Thickness Skin-on-Chip Air-Liquid Interface"),
            ("placenta_maternal_fetal", "Placenta-on-Chip Syncytiotrophoblast Barrier"),
            ("cornea_tear_film", "Cornea-on-Chip Blinking Tear-Film Interface"),
            ("lipid_bilayer_flux", "Stratum Corneum Lipid-Bilayer Permeation"),
            ("microneedle_transderm", "Microneedle Transdermal Delivery Chip"),
        ],
        "states": [
            ("basal_intact", "Intact Tight Barrier"),
            ("permeation_assay", "Solute Flux Assay"),
            ("uv_challenge", "Phototoxicity Stress"),
            ("topical_dose", "Topical Formulation"),
            ("maternal_transfer", "Trans-Barrier Transfer"),
        ],
    },
    {
        "slug": "cell_trap_chip",
        "name": "Hydrodynamic Cell-Trap Chip",
        "fn": render_10_single_cell_trap_array,
        "category": "cells-immune",
        "palette_base": "sage_teal",
        "tags": ["microfluidics", "single-cell", "hydrodynamic-trap", "cell-pairing", "microarray"],
        "ontology": ["OBI:0000916", "CL:0000000", "BAO:0000516"],
        "modes": [
            ("ucup_single_cell", "Staggered U-Cup Single-Cell Capture Array"),
            ("immune_target_pair", "Heterotypic Effector-Target Cell Pairing"),
            ("serpentine_bypass", "Serpentine Hydrodynamic Bypass Trapper"),
            ("droplet_docking", "Deterministic Droplet-Docking Microarray"),
            ("clonal_proliferation", "On-Chip Single-Cell Clonal Expansion"),
        ],
        "states": [
            ("low_reynolds", "Laminar Capture Flow"),
            ("high_occupancy", "High-Occupancy Loading"),
            ("sequential_pair", "Two-Step Cell Pairing"),
            ("cytolysis_watch", "Live Cytotoxicity Array"),
            ("release_backflow", "Backflow Cell Retrieval"),
        ],
    },
    {
        "slug": "droplet_gen",
        "name": "Microfluidic Droplet Generator",
        "fn": render_11_droplet_generator,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["microfluidics", "droplet-microfluidics", "t-junction", "flow-focusing", "emulsion"],
        "ontology": ["OBI:0001876", "CHMO:0002820", "BAO:0002084"],
        "modes": [
            ("t_junction_shear", "T-Junction Cross-Flow Shear Breakup"),
            ("flow_focusing_cross", "Symmetric Flow-Focusing Cross-Junction"),
            ("step_emulsification", "Step-Emulsification Laplace Terrace"),
            ("double_emulsion_wow", "Double-Emulsion Core-Shell W/O/W Generator"),
            ("single_cell_barcode", "Single-Cell Hydrogel Bead Co-Encapsulation"),
        ],
        "states": [
            ("squeezing", "Squeezing Regime"),
            ("dripping", "Monodisperse Dripping"),
            ("jetting", "High-Ca Jetting"),
            ("25um_pico", "25 um Picoliter Drops"),
            ("80um_nano", "80 um Nanoliter Drops"),
        ],
    },
    {
        "slug": "dld_array",
        "name": "DLD Pillar Cell Sorter",
        "fn": render_12_dld_pillar_array,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["microfluidics", "dld", "deterministic-lateral-displacement", "cell-sorting", "pillar-array"],
        "ontology": ["OBI:0000916", "CHMO:0002820", "NCIT:C16403"],
        "modes": [
            ("circular_pillars", "Circular Micropillar DLD Lattice"),
            ("triangular_pillars", "Triangular Sharp-Edge DLD Pillars"),
            ("airfoil_pillars", "Streamlined Airfoil Low-Shear DLD Array"),
            ("i_shaped_pillars", "I-Shaped Rotational Discoid-RBC DLD Array"),
            ("dual_outlet_ctc", "Bifurcated CTC Enrichment DLD Chip"),
        ],
        "states": [
            ("dc_5um", "Critical Diameter 5 um"),
            ("dc_8um", "Critical Diameter 8 um"),
            ("dc_12um", "Critical Diameter 12 um"),
            ("dc_16um", "Critical Diameter 16 um"),
            ("cascaded_stage", "Multi-Cutoff Cascaded"),
        ],
    },
    {
        "slug": "spiral_dean",
        "name": "Inertial Spiral Dean-Flow Sorter",
        "fn": render_13_spiral_dean_sorter,
        "category": "labware-assays",
        "palette_base": "dusty_plum",
        "tags": ["microfluidics", "inertial-focusing", "dean-flow", "spiral-sorter", "label-free"],
        "ontology": ["OBI:0000916", "CHMO:0002820", "NCIT:C16403"],
        "modes": [
            ("archimedean_spiral", "Archimedean Spiral Inertial Microchannel"),
            ("trapezoidal_dean", "Trapezoidal Cross-Section Dean Vortex Sorter"),
            ("bifurcated_ctc", "Label-Free CTC Inner-Wall Bifurcation"),
            ("double_spiral", "Dual-Loop Recirculating Spiral Separator"),
            ("sheath_assisted", "Sheath-Assisted Pinched Spiral Focusing"),
        ],
        "states": [
            ("3loop_lo_re", "3-Loop Moderate Dean"),
            ("4loop_mid_re", "4-Loop High Throughput"),
            ("5loop_hi_re", "5-Loop Tight Focus"),
            ("wbc_deplete", "Leukocyte Depletion"),
            ("exosome_split", "Sub-Micron Debris Split"),
        ],
    },
    {
        "slug": "acousto_dep",
        "name": "Acoustofluidic & DEP Trap",
        "fn": render_14_acoustofluidic_dep_trap,
        "category": "labware-assays",
        "palette_base": "muted_ochre",
        "tags": ["microfluidics", "acoustofluidics", "saw", "dielectrophoresis", "cell-trap"],
        "ontology": ["OBI:0000916", "CHMO:0002820", "BAO:0000516"],
        "modes": [
            ("saw_standing_focus", "Standing Surface Acoustic Wave IDT Focusing"),
            ("ta_ssaw_sort", "Tilted-Angle SSAW Continuous Cell Sorting"),
            ("dep_quadrupole", "Quadrupole Hyperboloid nDEP Cell Cage"),
            ("dep_interdigitated", "Interdigitated Planar pDEP/nDEP Separator"),
            ("baw_bulk_node", "Bulk Acoustic Standing-Wave Pressure Node"),
        ],
        "states": [
            ("10mhz_mode", "10 MHz Half-Wave"),
            ("20mhz_mode", "20 MHz High-Resolution"),
            ("40mhz_mode", "40 MHz Nanoparticle"),
            ("low_cond_buf", "Low-Conductivity Buffer"),
            ("high_viability", "Contactless Viable Sort"),
        ],
    },
    {
        "slug": "quake_valve",
        "name": "Quake Microvalve & Micropump",
        "fn": render_15_quake_valve_pump,
        "category": "labware-assays",
        "palette_base": "terracotta",
        "tags": ["microfluidics", "quake-valve", "pneumatic-microvalve", "peristaltic-pump", "pdms"],
        "ontology": ["OBI:0001876", "CHMO:0002820", "NCIT:C50249"],
        "modes": [
            ("pushdown_open", "Pneumatic Push-Down Microvalve Open State"),
            ("pushdown_closed", "Pneumatic Push-Down Microvalve Sealed State"),
            ("pushup_actuated", "Bottom-Control Push-Up Membrane Valve"),
            ("peristaltic_3valve", "3-Valve Sequential Peristaltic Micropump"),
            ("binary_multiplexer", "Binary Pneumatic Microfluidic Multiplexer"),
        ],
        "states": [
            ("phase_1", "Actuation Phase 1"),
            ("phase_2", "Actuation Phase 2"),
            ("phase_3", "Actuation Phase 3"),
            ("phase_4", "Actuation Phase 4"),
            ("phase_5", "Actuation Phase 5"),
        ],
    },
    {
        "slug": "micromixer",
        "name": "Microfluidic Micromixer",
        "fn": render_16_micromixer,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["microfluidics", "micromixer", "serpentine", "herringbone", "laminar-mixing"],
        "ontology": ["OBI:0001876", "CHMO:0002820", "NCIT:C49974"],
        "modes": [
            ("serpentine_advect", "Serpentine Chaotic-Advection Micromixer"),
            ("staggered_herringbone", "Staggered Herringbone Grooved Micromixer"),
            ("tesla_coanda_loop", "Tesla-Loop Coanda Passive Micromixer"),
            ("split_recombine", "Split-and-Recombine Diamond Micromixer"),
            ("h_filter_diffusion", "H-Filter Laminar Diffusion Extractor"),
        ],
        "states": [
            ("lnp_formulation", "Lipid Nanoparticle Mixing"),
            ("rapid_quench", "Millisecond Rapid Quench"),
            ("reagent_blend", "1:1 Reagent Blending"),
            ("high_peclet", "High-Peclet Chaotic Fold"),
            ("buffer_exchange", "Continuous Buffer Exchange"),
        ],
    },
    {
        "slug": "xmas_gradient",
        "name": "Christmas-Tree Gradient Chip",
        "fn": render_17_christmas_tree_gradient,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["microfluidics", "concentration-gradient", "christmas-tree", "chemotaxis", "dose-response"],
        "ontology": ["OBI:0001876", "GO:0006935", "BAO:0000186"],
        "modes": [
            ("linear_2inlet", "Linear 2-Inlet Concentration Gradient Tree"),
            ("parabolic_3inlet", "Parabolic 3-Inlet Combinatorial Gradient Tree"),
            ("chemotaxis_chamber", "Cell-Assay Dose-Response Gradient Chamber"),
            ("dual_opposing", "Opposing Morphogen Counter-Gradient Network"),
            ("log_dilution", "Logarithmic Serial-Dilution Gradient Tree"),
        ],
        "states": [
            ("4tier_5ch", "5-Level Stepwise"),
            ("5tier_6ch", "6-Level Fine Step"),
            ("6tier_7ch", "7-Level Continuous"),
            ("low_flow", "Low-Shear Chemotaxis"),
            ("drug_ic50", "On-Chip IC50 Screening"),
        ],
    },
    {
        "slug": "ewod_dmf",
        "name": "Digital EWOD Microfluidics",
        "fn": render_18_ewod_digital_microfluidics,
        "category": "labware-assays",
        "palette_base": "muted_ochre",
        "tags": ["microfluidics", "ewod", "digital-microfluidics", "electrowetting", "droplet-array"],
        "ontology": ["OBI:0001876", "CHMO:0002820", "BAO:0002084"],
        "modes": [
            ("droplet_translate", "EWOD Electrode-Grid Droplet Translation"),
            ("droplet_merge", "EWOD Two-Reagent Droplet Coalescence"),
            ("droplet_split", "EWOD Neck-Pinch Droplet Splitting"),
            ("reservoir_dispense", "EWOD On-Demand Reservoir Dispensing"),
            ("contact_angle_xsec", "EWOD Young-Lippmann Contact-Angle Wetting"),
        ],
        "states": [
            ("step_a", "Actuation Step A"),
            ("step_b", "Actuation Step B"),
            ("step_c", "Actuation Step C"),
            ("step_d", "Actuation Step D"),
            ("step_e", "Actuation Step E"),
        ],
    },
    {
        "slug": "paper_mupad",
        "name": "Capillary Paper Microfluidics",
        "fn": render_19_capillary_paper_microfluidics,
        "category": "clinical-medical",
        "palette_base": "terracotta",
        "tags": ["microfluidics", "paper-microfluidics", "mupad", "lateral-flow", "point-of-care"],
        "ontology": ["OBI:0001876", "NCIT:C17103", "BAO:0000516"],
        "modes": [
            ("radial_mupad", "Radial Wax-Patterned Multiplex muPAD"),
            ("branched_colorimetric", "Tree-Branched Colorimetric Paper Assay"),
            ("lateral_flow_strip", "Lateral Flow Immunochromatographic Cassette"),
            ("capillary_stop_valve", "Geometric Capillary Burst-Stop Valve"),
            ("origami_3d_mupad", "3D Folded Origami Paper Microfluidic Stack"),
        ],
        "states": [
            ("4zone_panel", "4-Analyte Panel"),
            ("5zone_panel", "5-Analyte Panel"),
            ("6zone_panel", "6-Analyte Panel"),
            ("positive_read", "Positive Signal Band"),
            ("timed_wick", "Timed Capillary Delay"),
        ],
    },
    {
        "slug": "lab_on_disc",
        "name": "Centrifugal Lab-on-a-Disc",
        "fn": render_20_centrifugal_lab_on_disc,
        "category": "labware-assays",
        "palette_base": "dusty_plum",
        "tags": ["microfluidics", "centrifugal-microfluidics", "lab-on-a-disc", "siphon-valve", "diagnostics"],
        "ontology": ["OBI:0001876", "CHMO:0002820", "NCIT:C16403"],
        "modes": [
            ("plasma_separation", "Whole-Blood Centrifugal Plasma Separation Disc"),
            ("siphon_valving", "Capillary Siphon-Valve Metering Disc"),
            ("aliquoting_array", "Parallel Radial Aliquoting Chamber Disc"),
            ("automated_elisa_disc", "Automated Multi-Wash Immunoassay Disc"),
            ("high_rpm_lysis", "High-RPM Mechanical Cell-Lysis Disc"),
        ],
        "states": [
            ("spin_600rpm", "600 RPM Metering"),
            ("spin_1200rpm", "1200 RPM Valving"),
            ("spin_2400rpm", "2400 RPM Separation"),
            ("spin_3600rpm", "3600 RPM Pelleting"),
            ("spin_readout", "Optical Stop-Readout"),
        ],
    },
    {
        "slug": "extrusion_bioprint",
        "name": "Extrusion 3D Bioprinter",
        "fn": render_21_extrusion_bioprinter,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["3d-bioprinting", "extrusion-bioprinting", "coaxial-nozzle", "fresh-bioprinting", "bioink"],
        "ontology": ["OBI:0001876", "NCIT:C123960", "EFO:0007061"],
        "modes": [
            ("pneumatic_lattice", "Pneumatic Cell-Laden Hydrogel Grid Extrusion"),
            ("coaxial_core_shell", "Coaxial Core-Shell Hollow Vascular Nozzle"),
            ("fresh_support_bath", "FRESH Gelatin Microgel Support-Bath Printing"),
            ("dual_head_bioink", "Dual-Extruder Multi-Material Tissue Printing"),
            ("shear_thinning_gel", "Shear-Thinning Alginate-GelMA Filament"),
        ],
        "states": [
            ("layer_3", "3-Layer Scaffold"),
            ("layer_4", "4-Layer Scaffold"),
            ("layer_5", "5-Layer Construct"),
            ("fine_200um", "200 um Fine Nozzle"),
            ("core_perfuse", "Perfusable Lumen"),
        ],
    },
    {
        "slug": "dlp_sla_bioprint",
        "name": "DLP/SLA Projection Bioprinter",
        "fn": render_22_dlp_sla_bioprinter,
        "category": "labware-assays",
        "palette_base": "dusty_plum",
        "tags": ["3d-bioprinting", "dlp-bioprinting", "sla", "photopolymerization", "hydrogel"],
        "ontology": ["OBI:0001876", "NCIT:C123960", "CHMO:0001476"],
        "modes": [
            ("inverted_dlp_vat", "Inverted Bottom-Up DLP Bioresin Vat Printer"),
            ("topdown_sla_laser", "Top-Down Galvo-Scanning Laser SLA Bioprinter"),
            ("dmd_micromirror", "DMD Digital Micromirror Patterned Projection"),
            ("o2_deadzone", "Oxygen-Inhibited Continuous Interface Photopolymerization"),
            ("dual_wavelength", "Dual-Wavelength Photo-Inhibition Lithography"),
        ],
        "states": [
            ("405nm_lap", "405 nm Visible LAP Cure"),
            ("365nm_uv", "365 nm High-Resolution"),
            ("25um_zstep", "25 um Layer Pitch"),
            ("50um_zstep", "50 um Rapid Build"),
            ("microvascular", "Microvascular Scaffold"),
        ],
    },
    {
        "slug": "volumetric_bioprint",
        "name": "Volumetric Tomographic Bioprinter",
        "fn": render_23_volumetric_bioprinter,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["3d-bioprinting", "volumetric-bioprinting", "tomographic", "computed-axial-lithography", "bioresin"],
        "ontology": ["OBI:0001876", "NCIT:C123960", "CHMO:0001476"],
        "modes": [
            ("cal_rotating_vial", "Computed Axial Lithography Rotating Bioresin Vial"),
            ("radon_sinogram", "Top-Down Radon Multi-Angle Projection Dose"),
            ("supportless_vessel", "Supportless Suspended Vascular Arch Print"),
            ("dual_lightsheet", "Dual-Color Intersecting Light-Sheet Volumetric"),
            ("rapid_organoid", "Multi-Angle High-Viability Organoid Construct"),
        ],
        "states": [
            ("deg_0", "0-Deg Projection Slice"),
            ("deg_45", "45-Deg Rotation Exposure"),
            ("deg_90", "90-Deg Orthogonal Slice"),
            ("deg_135", "135-Deg Dose Convergence"),
            ("deg_180", "Full 360-Deg Cure"),
        ],
    },
    {
        "slug": "inkjet_bioprint",
        "name": "Inkjet Piezo Bioprinter",
        "fn": render_24_inkjet_bioprinter,
        "category": "labware-assays",
        "palette_base": "muted_ochre",
        "tags": ["3d-bioprinting", "inkjet-bioprinting", "piezoelectric", "drop-on-demand", "picoliter"],
        "ontology": ["OBI:0001876", "NCIT:C123960", "BAO:0002084"],
        "modes": [
            ("piezo_squeeze", "Piezoelectric Squeeze-Mode Drop-on-Demand"),
            ("thermal_bubble", "Thermal Micro-Bubble Inkjet Printhead"),
            ("multi_nozzle_bar", "Multi-Nozzle Parallel Cell-Patterning Array"),
            ("single_cell_drop", "Single-Cell Picoliter Droplet Landing"),
            ("acoustic_ejection", "Nozzle-Free Acoustic Jet Bioprinting"),
        ],
        "states": [
            ("10pl_drop", "10 pL Fine Droplet"),
            ("25pl_drop", "25 pL Cell Droplet"),
            ("50pl_drop", "50 pL Bioink Bead"),
            ("high_freq", "1 kHz Jetting Pulse"),
            ("layered_dot", "Layer-by-Layer Matrix"),
        ],
    },
    {
        "slug": "spheroid_array",
        "name": "Spheroid & Organoid Array",
        "fn": render_25_spheroid_microwell_array,
        "category": "cells-immune",
        "palette_base": "terracotta",
        "tags": ["organoids", "spheroids", "hanging-drop", "microwell-array", "3d-culture"],
        "ontology": ["NCIT:C172259", "CL:0000000", "OBI:0001876"],
        "modes": [
            ("hanging_drop", "Inverted Hanging-Drop Gravity Spheroid Plate"),
            ("concave_agarose", "Concave Non-Adhesive Agarose Microwell Array"),
            ("pyramid_microwell", "Inverted-Pyramid High-Density Microwell Array"),
            ("budding_organoid", "ECM-Hydrogel-Embedded Budding Crypt Organoid"),
            ("assembloid_fusion", "Dual-Lineage Assembloid Spheroid Fusion"),
        ],
        "states": [
            ("day1_seed", "Day-1 Cell Aggregation"),
            ("day3_compact", "Day-3 Compaction"),
            ("day7_mature", "Day-7 Uniform Spheroid"),
            ("day14_organoid", "Day-14 Lumen Organoid"),
            ("hts_384", "384-Well HTS Format"),
        ],
    },
    {
        "slug": "acoustic_bioassembly",
        "name": "Acoustic Levitation Bioassembly",
        "fn": render_26_acoustic_levitation_bioassembly,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["bioassembly", "acoustic-levitation", "faraday-wave", "magnetic-levitation", "3d-tissue"],
        "ontology": ["OBI:0001876", "NCIT:C123960", "CHMO:0002820"],
        "modes": [
            ("standing_levitation", "Opposed-Transducer Standing-Wave Levitation"),
            ("faraday_wave_rings", "Faraday-Wave Concentric Tissue Ring Assembly"),
            ("magnetic_ring_lev", "Magnetic Ring Levitation Toroid Bioassembly"),
            ("multi_node_stack", "Multi-Node Stacked Spheroid Column"),
            ("acoustic_hologram", "Acoustic Hologram Phase-Plate Cell Patterning"),
        ],
        "states": [
            ("node_2", "Dual Pressure Node"),
            ("node_3", "Triple Pressure Node"),
            ("ring_sym", "Symmetric Ring Pattern"),
            ("contactless", "Scaffold-Free Assembly"),
            ("fibrin_lock", "In-Situ Gel Crosslinking"),
        ],
    },
    {
        "slug": "teer_sensor",
        "name": "TEER Barrier Electrode",
        "fn": render_27_teer_electrode,
        "category": "labware-assays",
        "palette_base": "muted_ochre",
        "tags": ["biosensor", "teer", "permeable-insert", "barrier-integrity", "electrodes"],
        "ontology": ["OBI:0001876", "CHMO:0000016", "GO:0061028"],
        "modes": [
            ("chopstick_fork", "Dual-Prong Chopstick Electrode Permeable-Insert Assay"),
            ("planar_4point_chip", "Integrated 4-Point Planar Chip TEER Electrodes"),
            ("planar_cup", "Concentric Planar-Disk TEER Cup Chamber"),
            ("barrier_drop", "Disrupted Monolayer Low-TEER Permeability"),
            ("eis_nyquist", "Impedance Spectroscopy TEER Nyquist Readout"),
        ],
        "states": [
            ("12_5hz_ac", "12.5 Hz Square-Wave AC"),
            ("100ohm_cm2", "Low-Resistance Leaky"),
            ("500ohm_cm2", "Moderate Epithelial"),
            ("1500ohm_cm2", "High-Tightness BBB"),
            ("realtime_log", "Continuous Inline TEER"),
        ],
    },
    {
        "slug": "optical_o2_ph",
        "name": "Optical O2 & pH Luminescence Sensor",
        "fn": render_28_optical_o2_ph_sensor,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["biosensor", "optical-sensor", "luminescence", "dissolved-oxygen", "ph-sensor"],
        "ontology": ["OBI:0001876", "CHMO:0000087", "BAO:0000516"],
        "modes": [
            ("o2_sensor_spot", "Inline Luminescent Dissolved-O2 Sensor Spot"),
            ("ph_flow_cell", "Microfluidic Optical pH Indicator Flow-Cell"),
            ("lifetime_decay", "Stern-Volmer Phosphorescence Lifetime Decay"),
            ("dual_o2_ph_chip", "Dual Inline O2 & pH Multiplexed Optical Chip"),
            ("needle_microoptode", "Retractable Fiber-Optic Needle Micro-Optode"),
        ],
        "states": [
            ("normoxic_21", "21% O2 Normoxia"),
            ("physioxia_5", "5% O2 Physioxia"),
            ("hypoxic_1", "1% O2 Hypoxia"),
            ("ph_7_4", "pH 7.4 Physiological"),
            ("acidosis_6_6", "pH 6.6 Acidotic Shift"),
        ],
    },
    {
        "slug": "impedance_ide",
        "name": "Impedance IDE Cell Biosensor",
        "fn": render_29_impedance_ide_biosensor,
        "category": "labware-assays",
        "palette_base": "dusty_plum",
        "tags": ["biosensor", "impedance", "interdigitated-electrode", "cell-index", "label-free"],
        "ontology": ["OBI:0001876", "CHMO:0000016", "BAO:0000516"],
        "modes": [
            ("planar_ide_comb", "Planar Gold Interdigitated Microelectrode Comb"),
            ("field_arc_xsec", "Trans-Monolayer Electric Field Arc Cross-Section"),
            ("proliferation_ci", "Label-Free Cell Adhesion & Proliferation Index"),
            ("cytolysis_assay", "Immune-Mediated Target Cytolysis Impedance Drop"),
            ("concentric_well_ide", "Concentric Ring-Electrode Well Biosensor"),
        ],
        "states": [
            ("10khz_scan", "10 kHz High-Sensitivity"),
            ("25khz_scan", "25 kHz Adhesion Read"),
            ("50khz_scan", "50 kHz Tightness Scan"),
            ("confluent_max", "Confluent Monolayer Peak"),
            ("kinetic_48h", "48-Hour Kinetic Trace"),
        ],
    },
    {
        "slug": "liquid_handler",
        "name": "Robotic Liquid Handler Gantry",
        "fn": render_30_liquid_handler_gantry,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["lab-automation", "liquid-handler", "gantry", "pipetting-robot", "high-throughput"],
        "ontology": ["OBI:0000968", "OBI:0001876", "BAO:0000516"],
        "modes": [
            ("8ch_span_head", "8-Channel Variable-Span Robotic Pipetting Head"),
            ("96ch_stamp_head", "96-Channel High-Throughput Plate Stamping Head"),
            ("384ch_dense_head", "384-Channel Ultra-Dense Microplate Head"),
            ("serial_dilution", "Automated Multi-Step Serial Dilution Deck"),
            ("dual_arm_gripper", "Dual-Arm Pipette & Plate-Gripper Gantry"),
        ],
        "states": [
            ("tip_pickup", "Tip Rack Pickup"),
            ("aspirate_src", "Source Aspiration"),
            ("dispense_dst", "Plate Dispensing"),
            ("mix_cycle", "Automated Mix Cycle"),
            ("tip_eject", "Waste Tip Ejection"),
        ],
    },
    {
        "slug": "acoustic_dispenser",
        "name": "Acoustic Nanoliter Dispenser",
        "fn": render_31_acoustic_dispenser,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["lab-automation", "acoustic-dispensing", "nanoliter", "tipless", "high-throughput"],
        "ontology": ["OBI:0000968", "BAO:0002084", "CHMO:0002820"],
        "modes": [
            ("focused_ejection", "Focused Ultrasonic Tipless Droplet Ejection"),
            ("cherry_pick", "Random-Access Cherry-Picking Matrix Transfer"),
            ("dose_response", "Direct Nanoliter Dose-Response Titration"),
            ("combinatorial_pair", "Combinatorial Drug-Pair Acoustic Pooling"),
            ("coupling_fluid", "Acoustic Lens Coupling-Fluid Meniscus Scan"),
        ],
        "states": [
            ("2_5nl_pulse", "2.5 nL Single Pulse"),
            ("5nl_burst", "5 nL Precision Burst"),
            ("25nl_transfer", "25 nL Assay Ready"),
            ("dmso_compound", "DMSO Library Transfer"),
            ("aqueous_enzyme", "Aqueous Master-Mix"),
        ],
    },
    {
        "slug": "plate_workcell",
        "name": "Automated Plate Hotel Workcell",
        "fn": render_32_plate_hotel_workcell,
        "category": "labware-assays",
        "palette_base": "lab_graphite",
        "tags": ["lab-automation", "plate-hotel", "robotic-arm", "workcell", "sbs-microplate"],
        "ontology": ["OBI:0000968", "OBI:0001876", "NCIT:C50249"],
        "modes": [
            ("hotel_arm_pick", "Vertical Plate Hotel & Articulated Arm Gripper"),
            ("incubator_carousel", "Automated CO2 Incubator Carousel Retrieval"),
            ("radial_workcell", "Radial 360-Degree SCARA Robotic Workcell"),
            ("barcode_sealer", "Barcode Scan & Thermal Plate-Sealer Transfer"),
            ("dual_hotel_shuttle", "Dual-Tower High-Capacity Plate Shuttle"),
        ],
        "states": [
            ("slot_1", "Shelf Position 1"),
            ("slot_2", "Shelf Position 2"),
            ("slot_3", "Shelf Position 3"),
            ("slot_4", "Shelf Position 4"),
            ("slot_5", "Shelf Position 5"),
        ],
    },
    {
        "slug": "colony_picker",
        "name": "Automated Colony Picker",
        "fn": render_33_colony_picker,
        "category": "viruses-microbes",
        "palette_base": "terracotta",
        "tags": ["lab-automation", "colony-picker", "agar-tray", "microbiology", "synthetic-biology"],
        "ontology": ["OBI:0000968", "OBI:0001876", "NCIT:C17103"],
        "modes": [
            ("vision_agar_pick", "Machine-Vision Backlit Multi-Lane Agar Tray Colony Picker"),
            ("multipin_head", "Multi-Pin Tungsten High-Speed Picking Head"),
            ("gfp_fluorescence", "Fluorescence-Guided Positive Colony Selection"),
            ("ipsc_colony_cut", "Automated Stem-Cell iPSC Colony Isolation"),
            ("deepwell_inoc", "96-Deep-Well Liquid Culture Inoculation"),
        ],
        "states": [
            ("ecoli_clone", "Bacterial Clone Pick"),
            ("yeast_screen", "Yeast Mutant Library"),
            ("blue_white", "Colorimetric Blue-White"),
            ("sterile_wash", "Halogen Pin Sterilize"),
            ("high_density", "High-Density Agar Scan"),
        ],
    },
    {
        "slug": "magbead_deck",
        "name": "Magnetic Bead Extraction Deck",
        "fn": render_34_magbead_extraction_deck,
        "category": "dna-rna-crispr",
        "palette_base": "dusty_plum",
        "tags": ["lab-automation", "magnetic-beads", "nucleic-acid-extraction", "spri", "purification"],
        "ontology": ["OBI:0000968", "CHMO:0001575", "SO:0000352"],
        "modes": [
            ("sidewall_capture", "96-Well Sidewall Paramagnetic Bead Capture"),
            ("wash_aspirate", "Automated Ethanol-Wash Supernatant Aspiration"),
            ("dna_helix_elute", "Disengaged-Magnet Purified dsDNA Elution"),
            ("ring_magnet_plate", "Concentric Ring-Magnet Pellet Separation"),
            ("mag_rod_comb", "Overhead Magnetic Rod-Comb Bead Transfer"),
        ],
        "states": [
            ("bind_lysate", "Lysate Nucleic Binding"),
            ("wash_1", "First Wash Cycle"),
            ("wash_2", "Second Wash Cycle"),
            ("spri_size_sel", "SPRI Size Selection"),
            ("elute_buffer", "Low-Salt Elution"),
        ],
    },
    {
        "slug": "qpcr_dpcr_chip",
        "name": "Microfluidic qPCR & dPCR Chip",
        "fn": render_35_microfluidic_qpcr_dpcr_chip,
        "category": "dna-rna-crispr",
        "palette_base": "slate_blue",
        "tags": ["microfluidics", "dpcr", "qpcr", "nanowell-chip", "nucleic-acid-amplification"],
        "ontology": ["OBI:0000415", "OBI:0002657", "SO:0000352"],
        "modes": [
            ("dpcr_binary_grid", "Digital PCR Partitioned Binary Nanowell Array"),
            ("duplex_2color_dpcr", "Duplex 2-Color Mutation Detection dPCR Chip"),
            ("qpcr_ct_curves", "Real-Time Microfluidic qPCR Sigmoidal Curves"),
            ("thermal_dna_amp", "On-Chip Thermal-Cycled dsDNA Amplification"),
            ("high_partition_load", "Dead-End Vacuum Partition Loading Matrix"),
        ],
        "states": [
            ("low_copy", "Rare-Allele Low Copy"),
            ("mid_poisson", "Poisson Mid-Occupancy"),
            ("high_load", "High-Copy Quantitation"),
            ("cnv_ratio", "Copy-Number Ratio"),
            ("viral_load", "Absolute Viral Titer"),
        ],
    },
    {
        "slug": "hcs_imager",
        "name": "High-Content Confocal Plate Imager",
        "fn": render_36_hcs_confocal_imager,
        "category": "labware-assays",
        "palette_base": "sage_teal",
        "tags": ["lab-automation", "high-content-screening", "confocal", "spinning-disk", "plate-imager"],
        "ontology": ["OBI:0000968", "CHMO:0000102", "BAO:0000516"],
        "modes": [
            ("spinning_disk", "Spinning-Disk Nipkow Confocal Plate Imager"),
            ("laser_autofocus", "Motorized XY Stage with Laser Autofocus"),
            ("multilaser_dichroic", "4-Laser Dichroic Multiplex Fluorescence Path"),
            ("organoid_zstack", "3D Organoid Automated Z-Stack Confocal"),
            ("fov_segmentation", "Multi-Well Cell Painting FOV Segmentation"),
        ],
        "states": [
            ("obj_10x", "10x Whole-Well Scan"),
            ("obj_20x_water", "20x Water-Immersion"),
            ("obj_40x_water", "40x High-NA Confocal"),
            ("live_env_co2", "Live-Cell 37C CO2"),
            ("cell_painting", "5-Channel Cell Painting"),
        ],
    },
    {
        "slug": "perfusion_bioreactor",
        "name": "Perfusion Bioreactor",
        "fn": render_37_perfusion_bioreactor,
        "category": "labware-assays",
        "palette_base": "slate_blue",
        "tags": ["bioprocessing", "perfusion-bioreactor", "hollow-fiber", "stirred-tank", "rocking-bag"],
        "ontology": ["OBI:0001876", "NCIT:C17005", "EFO:0007061"],
        "modes": [
            ("hollow_fiber", "Hollow-Fiber Capillary Perfusion Cartridge"),
            ("stirred_tank_atf", "Stirred-Tank ATF Cell-Retention Bioreactor"),
            ("rocking_bag", "Single-Use Rocking-Bag Perfusion Bioreactor"),
            ("packed_bed_matrix", "Fixed Packed-Bed Adherent Viral-Vector Tank"),
            ("sparged_suspension", "Microsparged High-Density Suspension Vessel"),
        ],
        "states": [
            ("seed_train", "Seed-Train Inoculation"),
            ("steady_1vvd", "1 VVD Steady Perfusion"),
            ("high_3vvd", "3 VVD Intensified"),
            ("mab_harvest", "Continuous Harvest Bleed"),
            ("lenti_prod", "Viral Vector Production"),
        ],
    },
    {
        "slug": "cell_free_reactor",
        "name": "Cell-Free TX-TL Microreactor",
        "fn": render_38_cell_free_microreactor,
        "category": "dna-rna-crispr",
        "palette_base": "muted_ochre",
        "tags": ["synthetic-biology", "cell-free", "tx-tl", "microreactor", "protein-synthesis"],
        "ontology": ["GO:0006412", "OBI:0001876", "SO:0000352"],
        "modes": [
            ("dialysis_cecf", "Continuous-Exchange Dialysis TX-TL Microreactor"),
            ("feed_refresh", "Membrane ATP/NTP Nutrient Refresh Chamber"),
            ("liposome_syn_cell", "Lipid-Bilayer Synthetic-Cell TX-TL Vesicle"),
            ("freeze_dried_paper", "Lyophilized On-Demand Cell-Free Bioreactor"),
            ("biologics_point", "Point-of-Care Therapeutic Protein Microreactor"),
        ],
        "states": [
            ("ecoli_extract", "Bacterial S30 Extract"),
            ("pure_system", "Reconstituted PURE Mix"),
            ("eukaryotic_lys", "Eukaryotic Glyco-Extract"),
            ("biosensor_out", "Riboswitch Output"),
            ("enzyme_cascade", "Multi-Enzyme Cascade"),
        ],
    },
    {
        "slug": "cart_processor",
        "name": "Closed-System CAR-T Processor",
        "fn": render_39_cart_cell_processor,
        "category": "cells-immune",
        "palette_base": "terracotta",
        "tags": ["cell-therapy", "car-t", "closed-system", "gmp-bioprocessing", "lab-automation"],
        "ontology": ["NCIT:C137999", "CL:0000084", "OBI:0000968"],
        "modes": [
            ("gmp_closed_train", "Closed-System Automated GMP CAR-T Tubing Train"),
            ("centrifugal_cult", "Centrifugal Wash & Expansion Culture Chamber"),
            ("viral_transduction", "Automated Lentiviral Vector Transduction Step"),
            ("cd4_cd8_mag_select", "Closed Magnetic CD4/CD8 T-Cell Enrichment"),
            ("final_cryo_bag", "Automated Harvest & Cryopreservation Formulation"),
        ],
        "states": [
            ("apheresis_in", "Leukapheresis Inlet"),
            ("bead_activate", "CD3/CD28 Activation"),
            ("vector_spinoc", "Spinoculation Transduce"),
            ("il2_expand", "Cytokine Expansion"),
            ("release_dose", "Clinical Infusion Dose"),
        ],
    },
    {
        "slug": "flow_synthesizer",
        "name": "Continuous-Flow Microsynthesizer",
        "fn": render_40_continuous_flow_synthesizer,
        "category": "labware-assays",
        "palette_base": "dusty_plum",
        "tags": ["flow-chemistry", "microreactor", "continuous-flow", "photoredox", "lab-automation"],
        "ontology": ["CHMO:0002820", "OBI:0001876", "NCIT:C49974"],
        "modes": [
            ("thermal_coil", "Heated Capillary-Coil Continuous Microreactor"),
            ("photoredox_led", "LED-Irradiated Photoredox Flow Microreactor"),
            ("packed_catalyst", "Packed-Bed Heterogeneous Catalyst Cartridge"),
            ("telescoped_multi", "Telescoped Multi-Step Inline Quench Flow"),
            ("inline_pat_bpr", "Back-Pressure Regulated Inline PAT Flow System"),
        ],
        "states": [
            ("rapid_10s", "10 s Residence Time"),
            ("mid_2min", "2 min Thermal Flow"),
            ("high_pressure", "High-Pressure BPR"),
            ("cryo_lith", "Sub-Ambient Organometallic"),
            ("self_opt", "Closed-Loop Self-Optimizing"),
        ],
    },
]


def build_records() -> List[Dict[str, Any]]:
    assert len(ARCHETYPE_SPECS) == 40, f"Expected 40 archetypes, got {len(ARCHETYPE_SPECS)}"
    records: List[Dict[str, Any]] = []
    for a_idx, spec in enumerate(ARCHETYPE_SPECS):
        fn: Callable[[str, int, Dict[str, Any]], List[str]] = spec["fn"]
        base_pal_idx = PALETTE_ORDER.index(spec["palette_base"])
        slug = spec["slug"]
        cat = spec["category"]
        assert cat in VALID_VISUAL_CATEGORIES, f"Invalid category {cat}"

        for v_idx in range(25):
            m_idx = v_idx // 5
            s_idx = v_idx % 5
            mode_slug, mode_title = spec["modes"][m_idx]
            state_slug, state_title = spec["states"][s_idx]
            pal = PALETTE_ORDER[(base_pal_idx + m_idx + (s_idx // 2)) % len(PALETTE_ORDER)]

            icon_id = f"{PREFIX}{slug}_{mode_slug}_{state_slug}"
            title = f"{spec['name']}: {mode_title} ({state_title})"
            comment = f"{icon_id} | {title} | palette={pal}"

            elements = fn(pal, v_idx, spec)
            svg_text = svg_doc(comment, elements)

            tags = list(dict.fromkeys(spec["tags"] + [mode_slug.replace("_", "-"), state_slug.replace("_", "-")]))
            records.append({
                "id": icon_id,
                "title": title,
                "category": cat,
                "collection": DOMAIN_TITLE,
                "license": "CC0-1.0",
                "palette": pal,
                "tags": tags,
                "ontology": list(spec["ontology"]),
                "svg": svg_text,
            })
    return records


def validate_and_write(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_errors: List[str] = []
    bound_errors: List[str] = []
    dup_geom: List[str] = []
    dup_colorless: List[str] = []

    min_prims, max_prims = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0
    cat_counts: Dict[str, int] = {}
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not VALID_ID_RE.match(iid):
            id_errors.append(f"bad id: {iid}")
        if iid in seen_ids:
            id_errors.append(f"duplicate id: {iid}")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category {cat}")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

        if rec.get("license") != "CC0-1.0":
            cat_errors.append(f"{iid}: invalid license {rec.get('license')}")

        tm = check_trademark(iid, rec["title"] + " " + " ".join(rec.get("tags", ())), "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        l_errs = lint_svg_str(svg_text)
        if l_errs:
            lint_errors.append(f"{iid}: {'; '.join(l_errs)}")

        prims, (bx0, by0, bx1, by1) = inspect_svg_geometry(svg_text)
        min_prims = min(min_prims, prims)
        max_prims = max(max_prims, prims)
        g_min_x = min(g_min_x, bx0)
        g_min_y = min(g_min_y, by0)
        g_max_x = max(g_max_x, bx1)
        g_max_y = max(g_max_y, by1)

        if not (8 <= prims <= 50):
            prim_errors.append(f"{iid}: prims={prims} outside [8, 50]")
        if bx0 < 14.0 or by0 < 14.0 or bx1 > 114.0 or by1 > 114.0:
            bound_errors.append(f"{iid}: bounds=({bx0:.2f},{by0:.2f},{bx1:.2f},{by1:.2f}) outside [14,14,114,114]")

        h_geom, h_colorless = compute_geometry_hashes(svg_text)
        if h_geom in seen_geom:
            dup_geom.append(f"{iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless in seen_colorless:
            dup_colorless.append(f"{iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))

    failures: List[str] = []
    if id_errors:
        failures.append(f"ID errors ({len(id_errors)}): {id_errors[:10]}")
    if cat_errors:
        failures.append(f"Category errors ({len(cat_errors)}): {cat_errors[:10]}")
    if tm_errors:
        failures.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:10]}")
    if lint_errors:
        failures.append(f"Lint errors ({len(lint_errors)}): {lint_errors[:10]}")
    if prim_errors:
        failures.append(f"Primitive count errors ({len(prim_errors)}): {prim_errors[:10]}")
    if bound_errors:
        failures.append(f"Bounds errors ({len(bound_errors)}): {bound_errors[:10]}")
    if dup_geom:
        failures.append(f"Duplicate comment-stripped geometry ({len(dup_geom)}): {dup_geom[:10]}")
    if dup_colorless:
        failures.append(f"Duplicate colorless geometry ({len(dup_colorless)}): {dup_colorless[:10]}")
    if failures:
        raise AssertionError("QUALITY GATE FAILURE:\n" + "\n".join(failures))

    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    raw_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_bytes,
        check=True,
    )
    zst_bytes = OUT_ZST.stat().st_size

    return {
        "shard_index": SHARD_INDEX,
        "output": str(OUT_ZST),
        "prefix": PREFIX,
        "domain": DOMAIN_TITLE,
        "archetypes": len(ARCHETYPE_SPECS),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "primitive_range": [min_prims, max_prims],
        "global_bounds": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "category_counts": dict(sorted(cat_counts.items())),
        "raw_kb": round(len(raw_bytes) / 1024.0, 1),
        "zst_kb": round(zst_bytes / 1024.0, 1),
    }


def main() -> int:
    records = build_records()
    report = validate_and_write(records)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
