#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 05 Generator:
Neuroscience, Connectomics & Brain-Computer Interfaces (`fs_ed_np3_*`).

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific SVG icons
across 40 genuinely distinct geometric archetype renderers, outputting:
  corpus/editorial_scientific/expansion_v3/shard_v3_05.jsonl.zst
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
REPO_ROOT = THIS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit
from svg_kit import PALETTES, TISSUE_HEXES, WHITE_LUMEN, fmt

PREFIX = "fs_ed_np3_"
DOMAIN_TITLE = "Neuroscience, Connectomics & Brain-Computer Interfaces"
EXPECTED_COUNT = 1000
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_05.jsonl.zst"

PALETTE_CYCLE: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "dusty_plum",
    "terracotta",
    "muted_ochre",
    "lab_graphite",
)

SECONDARY_PALETTE: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "dusty_plum",
    "dusty_plum": "sage_teal",
    "terracotta": "slate_blue",
    "muted_ochre": "slate_blue",
    "lab_graphite": "muted_ochre",
}

EXTRA_NEURO_TRADEMARKS: Tuple[str, ...] = (
    r"\bneuropixel\w*\b",
    r"\bneuralink\b",
    r"\binscopix\b",
    r"\bblackrock\b",
    r"\bplexon\b",
    r"\bintan\b",
    r"\bmedtronic\b",
    r"\bstryker\b",
    r"\bboston\s+scientific\b",
    r"\bemotiv\b",
    r"\bopenbci\b",
    r"\bsynchron\b",
    r"\bparadromics\b",
    r"\bprecision\s+neuroscience\b",
    r"\butah\b",
    r"\bstentrode\b",
)

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
ATTR_COLOR_RE = re.compile(r'\b(?:fill|stroke)="[^"]*"')
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")


# ---------------------------------------------------------------------------
# Reusable geometric & neuroscience drawing helpers (strictly inside [15, 113])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 15.5, hi: float = 112.5) -> float:
    return max(lo, min(hi, v))


def path_poly(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(clamp(pts[0][0]))} {fmt(clamp(pts[0][1]))}"
    body = " ".join(f"L {fmt(clamp(x))} {fmt(clamp(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}".strip()


def batched_circles(
    centers: Sequence[Tuple[float, float, float]],
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 0.95,
    role: str = "detail",
) -> str:
    """Pack multiple circles into one crisp `<path>` to stay well under the 50-primitive cap."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        r_c = max(0.8, r)
        cx_c = clamp(cx, 15.5 + r_c, 112.5 - r_c)
        cy_c = clamp(cy, 15.5 + r_c, 112.5 - r_c)
        rs = fmt(r_c)
        r2s = fmt(2.0 * r_c)
        cmds.append(
            f"M {fmt(cx_c - r_c)} {fmt(cy_c)} "
            f"a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return kit.path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role=role)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.15,
    head: float = 3.6,
    dash: str | None = None,
    inhib: bool = False,
) -> str:
    """Single-primitive directional arrow or inhibitory T-bar."""
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return kit.line(x1, y1, x1 + 1.0, y1, stroke=stroke, sw=sw)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    if inhib:
        px1, py1 = clamp(x2 - nx * head * 0.85), clamp(y2 - ny * head * 0.85)
        px2, py2 = clamp(x2 + nx * head * 0.85), clamp(y2 + ny * head * 0.85)
        d = f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} M {fmt(px1)} {fmt(py1)} L {fmt(px2)} {fmt(py2)}"
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1x, p1y = clamp(bx + nx * head * 0.52), clamp(by + ny * head * 0.52)
        p2x, p2y = clamp(bx - nx * head * 0.52), clamp(by - ny * head * 0.52)
        d = (
            f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
            f"M {fmt(p1x)} {fmt(p1y)} L {fmt(x2)} {fmt(y2)} L {fmt(p2x)} {fmt(p2y)}"
        )
    return kit.path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash)


def curved_arrow(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 3.8,
    dash: str | None = None,
    inhib: bool = False,
) -> str:
    """Single-primitive quadratic Bezier arrow with end tangent arrowhead or inhibitory bar."""
    x1, y1 = clamp(x1), clamp(y1)
    cx, cy = clamp(cx), clamp(cy)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - cx, y2 - cy
    L = math.hypot(dx, dy)
    if L < 1e-4:
        dx, dy, L = x2 - x1, y2 - y1, max(1e-4, math.hypot(x2 - x1, y2 - y1))
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    curve = f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}"
    if inhib:
        p1x, p1y = clamp(x2 - nx * head * 0.8), clamp(y2 - ny * head * 0.8)
        p2x, p2y = clamp(x2 + nx * head * 0.8), clamp(y2 + ny * head * 0.8)
        d = f"{curve} M {fmt(p1x)} {fmt(p1y)} L {fmt(p2x)} {fmt(p2y)}"
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1x, p1y = clamp(bx + nx * head * 0.52), clamp(by + ny * head * 0.52)
        p2x, p2y = clamp(bx - nx * head * 0.52), clamp(by - ny * head * 0.52)
        d = f"{curve} M {fmt(p1x)} {fmt(p1y)} L {fmt(x2)} {fmt(y2)} L {fmt(p2x)} {fmt(p2y)}"
    return kit.path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash)


def smooth_blob_d(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    n: int = 12,
    wobble: float = 0.08,
    freq: int = 3,
    phase: float = 0.0,
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase)
        pts.append((clamp(cx + rx * mod * math.cos(th)), clamp(cy + ry * mod * math.sin(th))))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % n][0]), 0.5 * (pts[i][1] + pts[(i + 1) % n][1]))
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p_ax: Dict[str, str],
    nx: int = 4,
    ny: int = 3,
    grid: bool = False,
) -> List[str]:
    els: List[str] = []
    if grid:
        g: List[str] = []
        for i in range(1, nx):
            gx = x0 + (x1 - x0) * i / nx
            g.append(f"M {fmt(gx)} {fmt(y0)} L {fmt(gx)} {fmt(y1)}")
        for j in range(1, ny):
            gy = y1 - (y1 - y0) * j / ny
            g.append(f"M {fmt(x0)} {fmt(gy)} L {fmt(x1)} {fmt(gy)}")
        if g:
            els.append(kit.path(" ".join(g), fill="none", stroke=p_ax["tint"], sw=0.9, role="detail"))
    els.append(
        kit.path(
            f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}",
            fill="none",
            stroke=p_ax["stroke"],
            sw=1.3,
            role="contour",
        )
    )
    t: List[str] = []
    for i in range(1, nx + 1):
        tx = x0 + (x1 - x0) * i / nx
        t.append(f"M {fmt(tx)} {fmt(y1)} L {fmt(tx)} {fmt(clamp(y1 + 2.4))}")
    for j in range(1, ny + 1):
        ty = y1 - (y1 - y0) * j / ny
        t.append(f"M {fmt(clamp(x0 - 2.4))} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    els.append(kit.path(" ".join(t), fill="none", stroke=p_ax["shade"], sw=0.95, role="detail"))
    return els


def pyramidal_soma(
    cx: float, cy: float, w: float, h: float, fill: str, stroke: str, sw: float = 1.35
) -> str:
    pts = [
        (clamp(cx), clamp(cy - h * 0.62)),
        (clamp(cx + w * 0.56), clamp(cy + h * 0.45)),
        (clamp(cx), clamp(cy + h * 0.34)),
        (clamp(cx - w * 0.56), clamp(cy + h * 0.45)),
    ]
    return kit.polygon(pts, fill=fill, stroke=stroke, sw=sw, role="contour")


def build_branch_cmds(
    x: float,
    y: float,
    angle_deg: float,
    length: float,
    depth: int,
    spread_deg: float,
    shrink: float,
    skew_deg: float,
    out_cmds: List[str],
) -> None:
    rad = math.radians(angle_deg)
    ex = clamp(x + length * math.cos(rad))
    ey = clamp(y + length * math.sin(rad))
    out_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(ex)} {fmt(ey)}")
    if depth <= 1 or length < 3.5:
        return
    build_branch_cmds(
        ex, ey, angle_deg - spread_deg + skew_deg, length * shrink, depth - 1, spread_deg * 0.88, shrink, skew_deg, out_cmds
    )
    build_branch_cmds(
        ex, ey, angle_deg + spread_deg + skew_deg * 0.5, length * shrink, depth - 1, spread_deg * 0.88, shrink, -skew_deg * 0.6, out_cmds
    )


def neural_bilayer_safe(
    x1: float,
    x2: float,
    y_mid: float,
    half_t: float,
    p: Dict[str, str],
    *,
    curve: float = 0.0,
    head_r: float = 1.9,
    gap_ranges: Sequence[Tuple[float, float]] = (),
    max_heads: int = 14,
) -> List[str]:
    """Wrapper around `svg_kit.lipid_bilayer` guaranteeing >= 10 heads/leaflet so heads batch cleanly."""
    return kit.lipid_bilayer(
        clamp(x1, 17.5, 110.5),
        clamp(x2, 17.5, 110.5),
        clamp(y_mid, 25.0, 103.0),
        half_t,
        p,
        curve=curve,
        head_r=head_r,
        pitch_factor=1.08,
        draw_tails=True,
        gap_ranges=gap_ranges,
        max_heads_per_leaflet=max_heads,
    )


# ---------------------------------------------------------------------------
# 40 Genuinely Distinct Neuroscience, Connectomics & BCI Archetype Renderers
# ---------------------------------------------------------------------------

def render_01_cortical_column(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """6-layer neocortical column microcircuit (L1-L6 bands, pyramidal/stellate/interneuron wiring)."""
    els: List[str] = []
    mode = cfg.get("mode", "canonical")
    # 6 laminar thickness profiles vary meaningfully by cortical area (motor, visual, prefrontal, barrel)
    if mode == "agranular":
        fracs = [0.10, 0.22, 0.08, 0.34, 0.26]  # thick L5 motor cortex, thin L4
    elif mode == "granular":
        fracs = [0.10, 0.19, 0.27, 0.22, 0.22]  # thick L4 primary sensory / V1
    elif mode == "barrel":
        fracs = [0.10, 0.20, 0.28, 0.21, 0.21]
    else:
        fracs = [0.11, 0.23, 0.16, 0.26, 0.24]

    x0 = 20.0 + (idx % 3) * 1.1
    x1 = 108.0 - (idx % 3) * 1.1
    y_top, y_bot = 17.0, 109.0
    total_h = y_bot - y_top
    ys = [y_top]
    for k, f in enumerate(fracs):
        jitter = ((idx + k * 3) % 5 - 2) * 0.45
        ys.append(ys[-1] + total_h * f + jitter)
    ys[-1] = y_bot

    # Laminar background column frame + alternating muted bands
    els.append(kit.rect(x0, y_top, x1 - x0, total_h, rx=4.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
    # Subtle shaded L2/3 and L5 bands
    els.append(kit.rect(x0 + 1.0, ys[1], x1 - x0 - 2.0, ys[2] - ys[1], fill=p["tint"], stroke="none"))
    els.append(kit.rect(x0 + 1.0, ys[3], x1 - x0 - 2.0, ys[4] - ys[3], fill=p2["tint"], stroke="none"))
    # Laminar dashed dividers (single batched path)
    div_cmds = [f"M {fmt(x0 + 1.5)} {fmt(y)} L {fmt(x1 - 1.5)} {fmt(y)}" for y in ys[1:-1]]
    els.append(kit.path(" ".join(div_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2.5"))

    # L1 horizontal molecular tuft fibers
    l1_y = 0.5 * (ys[0] + ys[1])
    els.append(kit.line(x0 + 6.0, l1_y, x1 - 6.0, l1_y, stroke=p["base"], sw=1.0, dash="4 2"))

    # L2/3 superficial pyramidal neuron (left-center)
    p23_x = 40.0 + (idx % 5) * 1.8
    p23_y = 0.55 * (ys[1] + ys[2])
    els.append(kit.path(
        f"M {fmt(p23_x)} {fmt(p23_y - 4.0)} L {fmt(p23_x)} {fmt(l1_y + 2.0)} "
        f"M {fmt(p23_x)} {fmt(l1_y + 2.0)} L {fmt(p23_x - 7.5)} {fmt(ys[0] + 3.0)} "
        f"M {fmt(p23_x)} {fmt(l1_y + 2.0)} L {fmt(p23_x + 7.5)} {fmt(ys[0] + 3.0)}",
        fill="none", stroke=p["stroke"], sw=1.15, role="detail"
    ))
    els.append(pyramidal_soma(p23_x, p23_y, 9.5, 10.5, p["base"], p["stroke"], sw=1.3))

    # L4 spiny stellate / barrel cluster (center-right)
    l4_x = 69.0 + ((idx % 4) - 1.5) * 2.2
    l4_y = 0.5 * (ys[2] + ys[3])
    if mode == "barrel":
        els.append(kit.ellipse(l4_x, l4_y, 13.5, 6.2, fill=WHITE_LUMEN, stroke=p2["shade"], sw=1.05, role="detail"))
    els.append(kit.circle(l4_x, l4_y, 4.4, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))

    # L5 thick-tufted pyramidal neuron (center)
    p5_x = 56.0 + ((idx % 5) - 2) * 2.0
    p5_y = 0.52 * (ys[3] + ys[4])
    els.append(kit.path(
        f"M {fmt(p5_x)} {fmt(p5_y - 5.0)} L {fmt(p5_x)} {fmt(l1_y + 1.5)} "
        f"M {fmt(p5_x)} {fmt(l1_y + 1.5)} L {fmt(p5_x - 10.0)} {fmt(ys[0] + 2.5)} "
        f"M {fmt(p5_x)} {fmt(l1_y + 1.5)} L {fmt(p5_x + 10.0)} {fmt(ys[0] + 2.5)} "
        f"M {fmt(p5_x)} {fmt(p5_y + 5.0)} L {fmt(p5_x)} {fmt(y_bot + 3.0)}",
        fill="none", stroke=p["stroke"], sw=1.2, role="detail"
    ))
    els.append(pyramidal_soma(p5_x, p5_y, 11.5, 12.5, p["shade"], p["stroke"], sw=1.35))

    # L6 corticothalamic neuron (right)
    p6_x = 87.0 - (idx % 4) * 1.8
    p6_y = 0.52 * (ys[4] + ys[5])
    els.append(pyramidal_soma(p6_x, p6_y, 9.0, 9.5, p["base"], p["stroke"], sw=1.25))

    # Inhibitory PV/SST interneuron node
    in_x = 89.0 - (idx % 3) * 2.2
    in_y = 0.5 * (ys[1] + ys[2]) + (idx % 2) * 18.0
    els.append(kit.circle(in_x, in_y, 4.0, fill=p2["shade"], stroke=p2["stroke"], sw=1.2, role="contour"))

    # Canonical feedforward & feedback microcircuit arrows (Thal -> L4 -> L2/3 -> L5 -> L6)
    els.append(arrow_seg(l4_x, y_bot + 2.5, l4_x, l4_y + 5.2, p2["stroke"], sw=1.15))
    els.append(arrow_seg(l4_x - 3.5, l4_y - 3.2, p23_x + 5.5, p23_y + 1.5, p["stroke"], sw=1.1))
    els.append(arrow_seg(p23_x + 2.5, p23_y + 6.0, p5_x - 4.0, p5_y - 4.0, p["stroke"], sw=1.1))
    els.append(arrow_seg(p5_x + 5.5, p5_y + 3.5, p6_x - 4.5, p6_y - 2.0, p["shade"], sw=1.05))
    els.append(arrow_seg(in_x - 4.5, in_y, p5_x + 7.0, p5_y - 6.0, p2["stroke"], sw=1.1, inhib=True))
    if mode in ("canonical", "feedback"):
        els.append(curved_arrow(p6_x, p6_y - 5.5, x1 - 4.0, l4_y, l4_x + 5.5, l4_y, p["shade"], sw=1.0, dash="2.5 2"))
    return els


def render_02_hippocampal_trisynaptic(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Hippocampal trisynaptic loop: EC -> Perforant path -> DG -> Mossy fibers -> CA3 -> Schaffer -> CA1."""
    els: List[str] = []
    mode = cfg.get("mode", "trisynaptic")
    rot = ((idx % 5) - 2) * 2.5
    s_shift = ((idx // 5) % 5 - 2) * 1.4

    # Outer Ammon's horn C-arch (CA3 -> CA2 -> CA1 -> Subiculum)
    horn_d = (
        f"M {fmt(36 + s_shift)} {fmt(74 + rot)} "
        f"C {fmt(22 + s_shift)} {fmt(50 + rot)}, {fmt(32)} {fmt(20)}, {fmt(66)} {fmt(21 + rot * 0.4)} "
        f"C {fmt(98)} {fmt(22)}, {fmt(110)} {fmt(48)}, {fmt(101 - s_shift * 0.5)} {fmt(76)} "
        f"C {fmt(94)} {fmt(95)}, {fmt(78)} {fmt(104)}, {fmt(58)} {fmt(103)}"
    )
    els.append(kit.path(horn_d, fill="none", stroke=p["tint"], sw=1.6, role="contour"))
    # Thick ribbon envelope of CA pyramidal cell layer
    ca_ribbon = (
        f"M {fmt(41 + s_shift)} {fmt(70)} "
        f"C {fmt(30)} {fmt(48)}, {fmt(40)} {fmt(28)}, {fmt(66)} {fmt(28 + rot * 0.4)} "
        f"C {fmt(91)} {fmt(28)}, {fmt(99)} {fmt(49)}, {fmt(93)} {fmt(72)} "
        f"C {fmt(88)} {fmt(88)}, {fmt(75)} {fmt(96)}, {fmt(58)} {fmt(95)} "
        f"L {fmt(58)} {fmt(87)} "
        f"C {fmt(71)} {fmt(88)}, {fmt(81)} {fmt(82)}, {fmt(85)} {fmt(69)} "
        f"C {fmt(90)} {fmt(51)}, {fmt(84)} {fmt(36)}, {fmt(66)} {fmt(36 + rot * 0.4)} "
        f"C {fmt(46)} {fmt(36)}, {fmt(39)} {fmt(51)}, {fmt(48 + s_shift)} {fmt(67)} Z"
    )
    els.append(kit.path(ca_ribbon, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Interlocking Dentate Gyrus (DG) V/U-shaped granule blade inside hilus
    dg_d = (
        f"M {fmt(22)} {fmt(72 + rot * 0.4)} "
        f"Q {fmt(46)} {fmt(82)} {fmt(66 + s_shift)} {fmt(70)} "
        f"Q {fmt(48)} {fmt(56)} {fmt(23)} {fmt(62 + rot * 0.4)} "
        f"L {fmt(26)} {fmt(56)} Q {fmt(52)} {fmt(50)} {fmt(74 + s_shift)} {fmt(70)} "
        f"Q {fmt(50)} {fmt(90)} {fmt(21)} {fmt(78)} Z"
    )
    els.append(kit.path(dg_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Entorhinal Cortex (EC) input block at bottom-left
    ec_x, ec_y = 20.0 + (idx % 3) * 1.4, 94.0
    els.append(kit.rect(ec_x, ec_y, 26.0, 14.0, rx=4.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))

    # Distinct region nodes: DG granule, CA3 pyramidal, CA1 pyramidal, Subiculum
    dg_pt = (44.0 + s_shift, 70.0)
    ca3_pt = (44.0, 42.0 + rot * 0.3)
    ca1_pt = (86.0, 46.0 - rot * 0.3)
    sub_pt = (78.0, 89.0)
    els.append(kit.circle(dg_pt[0], dg_pt[1], 4.8, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(pyramidal_soma(ca3_pt[0], ca3_pt[1], 10.5, 10.5, p["base"], p["stroke"], sw=1.25))
    els.append(pyramidal_soma(ca1_pt[0], ca1_pt[1], 10.5, 10.5, p["shade"], p["stroke"], sw=1.25))
    els.append(kit.circle(sub_pt[0], sub_pt[1], 4.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # 1. Perforant path: EC -> DG
    els.append(curved_arrow(ec_x + 12.0, ec_y - 1.0, 29.0, 84.0, dg_pt[0] - 4.0, dg_pt[1] + 3.5, p2["stroke"], sw=1.3))
    # 2. Mossy fibers: DG -> CA3
    els.append(curved_arrow(dg_pt[0] + 2.0, dg_pt[1] - 5.0, 56.0, 56.0, ca3_pt[0] + 4.5, ca3_pt[1] + 3.5, p2["shade"], sw=1.35))
    # 3. Schaffer collaterals: CA3 -> CA1
    els.append(curved_arrow(ca3_pt[0] + 5.0, ca3_pt[1] - 3.0, 66.0, 29.0 + rot * 0.5, ca1_pt[0] - 5.5, ca1_pt[1] - 2.0, p["stroke"], sw=1.35))
    # 4. CA1 -> Subiculum -> EC loop closure
    els.append(curved_arrow(ca1_pt[0] + 1.0, ca1_pt[1] + 6.0, 92.0, 70.0, sub_pt[0] + 4.0, sub_pt[1] - 2.0, p["shade"], sw=1.2))
    els.append(curved_arrow(sub_pt[0] - 5.0, sub_pt[1] + 2.5, 62.0, 104.0, ec_x + 26.5, ec_y + 8.0, p["stroke"], sw=1.15, dash="3 2"))

    # Optional mode overlays: CA3 recurrent collateral loop or temporoammonic direct EC->CA1 or place-cell dots
    if mode == "recurrent":
        els.append(curved_arrow(ca3_pt[0] - 5.0, ca3_pt[1] - 2.0, 28.0, 26.0, ca3_pt[0] - 1.5, ca3_pt[1] - 6.0, p["stroke"], sw=1.1))
    elif mode == "temporoammonic":
        els.append(curved_arrow(ec_x + 22.0, ec_y - 1.0, 74.0, 78.0, ca1_pt[0] - 3.0, ca1_pt[1] + 5.0, p2["stroke"], sw=1.1, dash="2.5 2"))
    elif mode == "replay":
        dots = [(60.0 + k * 5.2, 34.0 + (k % 2) * 2.5, 1.5) for k in range(4 + (idx % 3))]
        els.append(batched_circles(dots, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:
        # Subtle synaptic bouton markers along mossy & Schaffer tracts
        dots = [(51.0, 56.0, 1.8), (64.0 + (idx % 4) * 1.4, 33.5, 1.8), (74.0, 36.0, 1.8)]
        els.append(batched_circles(dots, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))
    return els


def render_03_basal_ganglia_loop(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Basal ganglia direct (D1), indirect (D2-GPe-STN), hyperdirect & SNc dopaminergic pathways."""
    els: List[str] = []
    mode = cfg.get("mode", "both")
    dx = ((idx % 5) - 2) * 1.1
    dy = ((idx // 5) % 5 - 2) * 0.9

    # Top: Cortex; Upper-mid: Striatum (D1/D2); Mid: GPe & STN; Lower-mid: GPi/SNr; Bottom-left: Thalamus; Right: SNc
    cx_box = (30.0 + dx, 17.5, 68.0, 13.0)
    str_box = (24.0, 39.0 + dy, 46.0, 14.0)
    snc_c = (94.0, 46.0 + dy, 11.5, 9.0)
    gpe_c = (29.0, 68.0, 12.5, 8.0)
    stn_c = (56.0 + dx, 70.0, 10.5, 7.2)
    gpi_box = (68.0, 82.0 + dy * 0.5, 34.0, 12.5)
    thal_box = (22.0, 95.0, 34.0, 13.0)

    els.append(kit.rect(*cx_box, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    els.append(kit.rect(*str_box, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.35))
    # D1/D2 internal partition inside striatum
    els.append(kit.line(str_box[0] + str_box[2] * 0.5, str_box[1] + 1.5, str_box[0] + str_box[2] * 0.5, str_box[1] + str_box[3] - 1.5, stroke=WHITE_LUMEN, sw=1.05))
    els.append(kit.ellipse(*snc_c, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
    els.append(kit.ellipse(*gpe_c, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))
    els.append(kit.ellipse(*stn_c, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
    els.append(kit.rect(*gpi_box, rx=4.5, fill=p["shade"], stroke=p["stroke"], sw=1.35))
    els.append(kit.rect(*thal_box, rx=5.0, fill=p2["tint"], stroke=p["stroke"], sw=1.35))

    # Cortex -> Striatum (glutamatergic +)
    els.append(arrow_seg(48.0, cx_box[1] + cx_box[3], 46.0, str_box[1] - 1.0, p["stroke"], sw=1.3))
    # Direct pathway: Striatum D1 -> GPi/SNr (GABAergic -)
    dir_sw = 1.55 if mode == "direct" else 1.15
    els.append(curved_arrow(58.0, str_box[1] + str_box[3], 73.0, 62.0, 81.0, gpi_box[1] - 1.0, p["stroke"], sw=dir_sw, inhib=True))
    # Indirect pathway: Striatum D2 -> GPe (-) -> STN (-) -> GPi/SNr (+)
    ind_sw = 1.55 if mode == "indirect" else 1.1
    els.append(arrow_seg(33.0, str_box[1] + str_box[3], gpe_c[0], gpe_c[1] - gpe_c[3] - 0.8, p2["stroke"], sw=ind_sw, inhib=True))
    els.append(arrow_seg(gpe_c[0] + gpe_c[2] + 0.8, gpe_c[1] + 1.0, stn_c[0] - stn_c[2] - 0.8, stn_c[1], p2["stroke"], sw=ind_sw, inhib=True))
    els.append(arrow_seg(stn_c[0] + stn_c[2] * 0.7, stn_c[1] + 5.2, gpi_box[0] + 4.0, gpi_box[1] - 0.5, p2["stroke"], sw=ind_sw))
    # GPi/SNr -> Thalamus (tonic inhibition -)
    els.append(arrow_seg(gpi_box[0] - 1.0, gpi_box[1] + 7.5, thal_box[0] + thal_box[2] + 1.0, thal_box[1] + 5.0, p["stroke"], sw=1.3, inhib=True))
    # Thalamus -> Cortex (excitatory return +)
    els.append(curved_arrow(thal_box[0] + 3.0, thal_box[1] - 1.0, 15.5, 58.0, cx_box[0] + 4.0, cx_box[1] + cx_box[3] + 1.0, p["stroke"], sw=1.3))
    # SNc dopamine modulation -> Striatum (dashed)
    els.append(arrow_seg(snc_c[0] - snc_c[2] - 0.8, snc_c[1], str_box[0] + str_box[2] + 1.2, str_box[1] + 7.0, p2["stroke"], sw=1.2, dash="3 2"))

    if mode == "hyperdirect":
        els.append(curved_arrow(78.0, cx_box[1] + cx_box[3], 82.0, 56.0, stn_c[0] + 6.0, stn_c[1] - 6.0, p2["stroke"], sw=1.45))
    elif mode == "parkinson":
        # Crossed-out degenerated SNc marker
        els.append(kit.line(snc_c[0] - 5.0, snc_c[1] - 4.0, snc_c[0] + 5.0, snc_c[1] + 4.0, stroke=p2["stroke"], sw=1.35))
        els.append(kit.line(snc_c[0] + 5.0, snc_c[1] - 4.0, snc_c[0] - 5.0, snc_c[1] + 4.0, stroke=p2["stroke"], sw=1.35))
    else:
        # Activity indicator dots inside nuclei
        els.append(batched_circles([(35.0, str_box[1] + 7.0, 2.0), (57.0, str_box[1] + 7.0, 2.0), (snc_c[0], snc_c[1], 2.2)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9))
    return els


def render_04_cerebellar_microcircuit(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Cerebellar Purkinje-granule-climbing fiber triad across molecular, Purkinje & granule layers."""
    els: List[str] = []
    mode = cfg.get("mode", "triad")
    px = 62.0 + ((idx % 5) - 2) * 2.2
    py = 65.0 + ((idx // 5) % 3 - 1) * 1.8

    # 3-layer cerebellar cortex backdrop
    els.append(kit.rect(18.0, 17.0, 92.0, 92.0, rx=4.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
    els.append(kit.rect(19.0, 18.0, 90.0, 40.0, fill=p["tint"], stroke="none"))
    els.append(kit.line(19.0, 58.0, 109.0, 58.0, stroke=p["shade"], sw=0.95, dash="3 2.5"))
    els.append(kit.line(19.0, 74.0, 109.0, 74.0, stroke=p["shade"], sw=0.95, dash="3 2.5"))

    # Purkinje cell planar fan dendritic arbor in molecular layer
    tree_cmds: List[str] = []
    spread = 23.0 + (idx % 4) * 2.2
    build_branch_cmds(px, py - 6.0, -90.0, 14.0, 4, spread, 0.72, ((idx % 3) - 1) * 3.0, tree_cmds)
    els.append(kit.path(" ".join(tree_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    # Flask-shaped Purkinje soma + descending inhibitory axon to DCN
    els.append(kit.ellipse(px, py, 6.8, 7.6, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(arrow_seg(px, py + 7.6, px, 103.5, p["stroke"], sw=1.35, inhib=True))
    # Deep cerebellar nucleus (DCN) target box at bottom
    els.append(kit.rect(px - 15.0, 101.0, 30.0, 7.0, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.15))

    # Granule cells in granule layer + ascending T-shaped parallel fibers
    g1x = 30.0 + (idx % 4) * 2.5
    g2x = 94.0 - (idx % 4) * 2.5
    gy = 86.0 + (idx % 3) * 2.2
    els.append(kit.circle(g1x, gy, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
    els.append(kit.circle(g2x, gy + 2.0, 3.8, fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
    pf_y1 = 27.0 + (idx % 4) * 2.0
    pf_y2 = 38.0 + (idx % 3) * 2.0
    pf_d = (
        f"M {fmt(g1x)} {fmt(gy - 4.0)} L {fmt(g1x)} {fmt(pf_y1)} M {fmt(21.0)} {fmt(pf_y1)} L {fmt(106.0)} {fmt(pf_y1)} "
        f"M {fmt(g2x)} {fmt(gy - 2.0)} L {fmt(g2x)} {fmt(pf_y2)} M {fmt(21.0)} {fmt(pf_y2)} L {fmt(106.0)} {fmt(pf_y2)}"
    )
    els.append(kit.path(pf_d, fill="none", stroke=p2["shade"], sw=1.1, role="detail"))

    # Inferior olive climbing fiber wrapping right around Purkinje soma and proximal arbor
    cf_d = (
        f"M {fmt(px + 22.0)} {fmt(105.0)} Q {fmt(px + 14.0)} {fmt(86.0)} {fmt(px + 7.5)} {fmt(py + 2.0)} "
        f"Q {fmt(px - 8.0)} {fmt(py - 5.0)} {fmt(px + 6.0)} {fmt(py - 14.0)} "
        f"Q {fmt(px - 6.0)} {fmt(py - 22.0)} {fmt(px + 4.0)} {fmt(py - 30.0)}"
    )
    els.append(kit.path(cf_d, fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))

    # Mossy fiber input rosette to granule cells
    els.append(arrow_seg(21.0, 102.0, g1x - 2.5, gy + 3.5, p["shade"], sw=1.2))
    if mode == "interneuron":
        # Basket / Golgi inhibitory interneurons
        els.append(kit.circle(px - 18.0, 50.0, 3.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(arrow_seg(px - 14.5, 52.0, px - 6.5, py - 2.0, p2["stroke"], sw=1.05, inhib=True))
    else:
        # Parallel-fiber synaptic varicosity dots on Purkinje arbor
        syn_pts = [(px - 12.0 + k * 6.0, pf_y1 if k % 2 == 0 else pf_y2, 1.55) for k in range(5)]
        els.append(batched_circles(syn_pts, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=0.9))
    return els


def render_05_thalamocortical_oscillator(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Thalamocortical relay neuron + inhibitory TRN shell + cortical feedback + spindle/burst trace."""
    els: List[str] = []
    mode = cfg.get("mode", "spindle")
    cx = 64.0 + ((idx % 3) - 1) * 2.0

    # Top cortical layer arc
    els.append(kit.path(
        f"M 22 30 Q {fmt(cx)} 16 106 30 L 103 41 Q {fmt(cx)} 29 25 41 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"
    ))
    els.append(pyramidal_soma(cx, 31.0, 10.0, 9.0, p["base"], p["stroke"], sw=1.25))

    # Thalamic Reticular Nucleus (TRN) curved inhibitory cap wrapping dorsal thalamus
    trn_d = f"M 32 61 Q {fmt(cx)} 44 96 61 Q {fmt(cx)} 52 32 61 Z"
    els.append(kit.path(trn_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
    els.append(kit.circle(cx - 16.0, 54.0, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    els.append(kit.circle(cx + 16.0, 54.0, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15))

    # Ventral thalamic relay nucleus (TC) oval
    els.append(kit.ellipse(cx, 74.0, 26.0, 13.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35))
    els.append(kit.circle(cx, 74.0, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.25))

    # Reciprocal TC <-> Cortex + collateral excitation of TRN + inhibitory TRN -> TC
    els.append(curved_arrow(cx - 5.0, 69.0, cx - 22.0, 52.0, cx - 6.0, 36.0, p["stroke"], sw=1.3))
    els.append(curved_arrow(cx + 6.0, 36.0, cx + 22.0, 52.0, cx + 5.0, 69.0, p["shade"], sw=1.25))
    els.append(arrow_seg(cx - 14.0, 57.5, cx - 4.0, 70.0, p2["stroke"], sw=1.2, inhib=True))
    els.append(arrow_seg(cx + 14.0, 57.5, cx + 4.0, 70.0, p2["stroke"], sw=1.2, inhib=True))

    # Bottom oscillation inset (spindle waxing-waning wave, tonic spikes, or delta slow wave)
    els.append(kit.rect(20.0, 92.0, 88.0, 18.0, rx=3.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.05))
    pts: List[Tuple[float, float]] = []
    n_pts = 44
    freq = 6.0 + (idx % 5) * 1.1 if mode == "spindle" else (2.0 + (idx % 3) * 0.6 if mode == "slow" else 9.0 + (idx % 4))
    phase = (idx % 7) * 0.45
    for k in range(n_pts + 1):
        u = k / n_pts
        x = 23.0 + u * 82.0
        env = math.sin(math.pi * u) ** 1.4 if mode == "spindle" else (0.85 if mode == "slow" else 0.7)
        y = 101.0 - 6.5 * env * math.sin(2.0 * math.pi * freq * u + phase)
        pts.append((x, y))
    els.append(kit.polyline(pts, stroke=p2["stroke"] if mode == "spindle" else p["stroke"], sw=1.25, role="contour"))
    return els


def render_06_circadian_scn_circuit(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Circadian suprachiasmatic nucleus (SCN) light-entrained core/shell & TTFL clock circuit."""
    els: List[str] = []
    mode = cfg.get("mode", "scn")
    phase_deg = (idx * 23) % 360

    # Top-left: Photic / retinal ipRGC input (sun/light rays -> optic chiasm)
    sun_x, sun_y = 28.0, 29.0
    els.append(kit.circle(sun_x, sun_y, 6.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    ray_cmds: List[str] = []
    n_rays = 6 + (idx % 4)
    for k in range(n_rays):
        ang = math.radians(k * 360.0 / n_rays + phase_deg * 0.2)
        ray_cmds.append(
            f"M {fmt(sun_x + 8.0 * math.cos(ang))} {fmt(sun_y + 8.0 * math.sin(ang))} "
            f"L {fmt(sun_x + 11.2 * math.cos(ang))} {fmt(sun_y + 11.2 * math.sin(ang))}"
        )
    els.append(kit.path(" ".join(ray_cmds), fill="none", stroke=p2["shade"], sw=1.05, role="detail"))

    # Bilateral SCN core + shell paired ovoid nuclei above optic chiasm
    scn_y = 58.0 + ((idx % 3) - 1) * 1.4
    els.append(kit.ellipse(47.0, scn_y, 13.5, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    els.append(kit.ellipse(81.0, scn_y, 13.5, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    # Ventrolateral VIP+ core inside each SCN lobe
    els.append(kit.circle(47.0, scn_y + 4.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
    els.append(kit.circle(81.0, scn_y + 4.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
    # Optic chiasm band below SCN
    els.append(kit.path(
        f"M 24 {fmt(scn_y + 19.0)} Q 64 {fmt(scn_y + 12.0)} 104 {fmt(scn_y + 19.0)} "
        f"L 104 {fmt(scn_y + 24.5)} Q 64 {fmt(scn_y + 18.0)} 24 {fmt(scn_y + 24.5)} Z",
        fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.2, role="contour"
    ))

    # Retinohypothalamic tract (RHT) arrow into SCN core
    els.append(curved_arrow(sun_x + 6.5, sun_y + 5.5, 36.0, 47.0, 43.0, scn_y + 1.0, p2["stroke"], sw=1.3))

    # Top-right: 24h circadian phase dial / TTFL transcriptional-translational feedback loop
    dial_x, dial_y, dial_r = 95.0, 29.0, 12.0
    els.append(kit.circle(dial_x, dial_y, dial_r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    # Half-night shaded arc
    els.append(kit.path(
        f"M {fmt(dial_x)} {fmt(dial_y - dial_r)} A {fmt(dial_r)} {fmt(dial_r)} 0 0 1 {fmt(dial_x)} {fmt(dial_y + dial_r)} Z",
        fill=p["tint"], stroke="none"
    ))
    hand_rad = math.radians(phase_deg)
    els.append(kit.line(
        dial_x, dial_y,
        dial_x + (dial_r - 3.0) * math.cos(hand_rad),
        dial_y + (dial_r - 3.0) * math.sin(hand_rad),
        stroke=p2["stroke"], sw=1.35, role="contour"
    ))
    els.append(kit.circle(dial_x, dial_y, 1.8, fill=p["stroke"], stroke="none"))

    # Coupled SCN oscillator arrows + bottom circadian cosine rhythm wave
    els.append(curved_arrow(56.0, scn_y - 6.0, 64.0, scn_y - 13.0, 72.0, scn_y - 6.0, p["stroke"], sw=1.1))
    els.append(curved_arrow(72.0, scn_y + 6.0, 64.0, scn_y + 13.0, 56.0, scn_y + 6.0, p["stroke"], sw=1.1))

    # Bottom circadian rhythm oscillation (24h gene expression / melatonin / firing rate)
    wpts: List[Tuple[float, float]] = []
    for k in range(37):
        u = k / 36.0
        wx = 20.0 + u * 88.0
        wy = 99.0 - 7.5 * math.sin(2.0 * math.pi * (1.5 + (idx % 2) * 0.5) * u + math.radians(phase_deg))
        wpts.append((wx, wy))
    els.append(kit.polyline(wpts, stroke=p2["stroke"] if mode == "melatonin" else p["stroke"], sw=1.3, role="contour"))
    els.append(kit.line(20.0, 99.0, 108.0, 99.0, stroke=p["shade"], sw=0.9, dash="3 2"))
    return els


def render_07_connectome_wiring_matrix(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Circular connectome chord diagram, modular adjacency matrix, or rich-club hub graph."""
    els: List[str] = []
    mode = cfg.get("mode", "chord")
    if mode == "matrix":
        n = 5 + (idx % 3)  # 5x5, 6x6, or 7x7 modular connectome matrix
        x0, y0, size = 21.5 + (idx % 5) * 0.35, 21.5 + (idx // 5) * 0.35, 82.0 - (idx % 4) * 0.6
        cell = size / n
        els.append(kit.rect(x0, y0, size, size, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        # Highlight block-diagonal cortical communities + off-diagonal hub cells
        strong_cmds: List[str] = []
        mod_cmds: List[str] = []
        split = n // 2
        for r in range(n):
            for c in range(n):
                if r == c:
                    continue
                same_mod = (r < split and c < split) or (r >= split and c >= split)
                hub_link = ((r * 3 + c * 5 + idx) % (n + 2) == 0)
                rx_c = x0 + c * cell + 1.2
                ry_c = y0 + r * cell + 1.2
                cw = cell - 2.4
                rect_d = f"M {fmt(rx_c)} {fmt(ry_c)} L {fmt(rx_c + cw)} {fmt(ry_c)} L {fmt(rx_c + cw)} {fmt(ry_c + cw)} L {fmt(rx_c)} {fmt(ry_c + cw)} Z"
                if same_mod and ((r * 2 + c + idx) % 3 != 0):
                    strong_cmds.append(rect_d)
                elif hub_link:
                    mod_cmds.append(rect_d)
        if strong_cmds:
            els.append(kit.path(" ".join(strong_cmds), fill=p["base"], stroke="none"))
        if mod_cmds:
            els.append(kit.path(" ".join(mod_cmds), fill=p2["base"], stroke="none"))
        # Grid lines in 1 path
        gcmds: List[str] = []
        for k in range(1, n):
            gk = x0 + k * cell
            gcmds.append(f"M {fmt(gk)} {fmt(y0)} L {fmt(gk)} {fmt(y0 + size)}")
            gcmds.append(f"M {fmt(x0)} {fmt(y0 + k * cell)} L {fmt(x0 + size)} {fmt(y0 + k * cell)}")
        els.append(kit.path(" ".join(gcmds), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        # Module boundary boxes
        els.append(kit.rect(x0, y0, split * cell, split * cell, fill="none", stroke=p2["stroke"], sw=1.35))
        els.append(kit.rect(x0 + split * cell, y0 + split * cell, (n - split) * cell, (n - split) * cell, fill="none", stroke=p["stroke"], sw=1.35))
        # Diagonal self-line
        els.append(kit.line(x0, y0, x0 + size, y0 + size, stroke=p["stroke"], sw=1.0, dash="2.5 2"))
        # Colorbar at bottom
        els.append(kit.rect(24.0, 108.0, 28.0, 3.8, rx=1.2, fill=p["tint"], stroke=p["stroke"], sw=0.9))
        els.append(kit.rect(52.0, 108.0, 28.0, 3.8, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.9))
        els.append(kit.rect(80.0, 108.0, 24.0, 3.8, rx=1.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    # Circular connectome chord / rich-club ring
    cx, cy, rad = 64.0, 64.0, 40.0 + (idx % 3) * 0.6
    n_nodes = 10 + (idx % 5) * 2
    rot0 = -90.0 + idx * 11.5
    pts: List[Tuple[float, float]] = []
    for k in range(n_nodes):
        ang = math.radians(rot0 + 360.0 * k / n_nodes)
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))

    # Outer cortical ring guide
    els.append(kit.circle(cx, cy, rad + 3.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(kit.circle(cx, cy, rad - 2.5, fill=WHITE_LUMEN, stroke=p["tint"], sw=1.0, role="detail"))

    # Chord tracts curved through interior
    long_cmds: List[str] = []
    short_cmds: List[str] = []
    hub_set = {0, n_nodes // 3, (2 * n_nodes) // 3}
    for i in range(n_nodes):
        for step in (2, n_nodes // 2 - (idx % 2), n_nodes // 3 + 1):
            j = (i + step) % n_nodes
            if j <= i:
                continue
            if (i + j + idx) % 3 == 0 or (i in hub_set and j in hub_set):
                x1, y1 = pts[i]
                x2, y2 = pts[j]
                pull = 0.20 + (idx % 4) * 0.04 if (i in hub_set or j in hub_set) else 0.45
                mx = cx + pull * (0.5 * (x1 + x2) - cx)
                my = cy + pull * (0.5 * (y1 + y2) - cy)
                seg = f"M {fmt(x1)} {fmt(y1)} Q {fmt(mx)} {fmt(my)} {fmt(x2)} {fmt(y2)}"
                if i in hub_set and j in hub_set:
                    long_cmds.append(seg)
                else:
                    short_cmds.append(seg)
    if short_cmds:
        els.append(kit.path(" ".join(short_cmds), fill="none", stroke=p["base"], sw=1.0, role="detail"))
    if long_cmds:
        els.append(kit.path(" ".join(long_cmds), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))

    # Node circles: peripheral batched + individual rich-club hub circles (raises prim count to 10+)
    per_dots = [(pts[i][0], pts[i][1], 2.5) for i in range(n_nodes) if i not in hub_set]
    els.append(batched_circles(per_dots, fill=p["base"], stroke=p["stroke"], sw=1.0))
    for hi in sorted(hub_set):
        hx, hy = pts[hi]
        els.append(kit.circle(hx, hy, 4.3, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    # Central corpus callosum / hemisphere midline dash + inner reference ring
    els.append(kit.circle(cx, cy, 12.0 + (idx % 4) * 1.2, fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    els.append(kit.line(cx, cy - rad + 5.0, cx, cy + rad - 5.0, stroke=p["shade"], sw=0.9, dash="3 2.5"))
    return els


def render_08_sensory_microcircuit(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Laminar retinal photoreceptor-bipolar-ganglion pathway OR olfactory bulb glomerular circuit."""
    els: List[str] = []
    mode = cfg.get("mode", "retina")
    shift = (idx - 12) * 0.28
    y_jit = ((idx * 3) % 7 - 3) * 0.55

    if mode == "olfactory":
        # Cribriform plate & olfactory epithelium at bottom -> OSN axons -> Glomeruli -> Mitral cells
        els.append(kit.rect(18.0, 91.0, 92.0, 17.0, rx=3.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))
        els.append(kit.line(18.0, 86.0 + y_jit * 0.4, 110.0, 86.0 + y_jit * 0.4, stroke=p["shade"], sw=1.4, dash="6 3"))
        gxs = [34.0 + shift, 64.0 + y_jit * 0.7, 94.0 - shift]
        for k, gx in enumerate(gxs):
            pal = p if k % 2 == 0 else p2
            gy = 62.0 + (k % 2) * 2.5 + y_jit * 0.6
            gr = 10.0 + ((idx + k) % 3) * 0.6
            els.append(kit.circle(gx, gy, gr, fill=pal["tint"], stroke=pal["stroke"], sw=1.35, role="contour"))
            els.append(kit.circle(gx, 99.0, 3.2, fill=pal["base"], stroke=pal["stroke"], sw=1.1))
            els.append(arrow_seg(gx, 95.5, gx, gy + gr + 1.0, pal["stroke"], sw=1.2))
            els.append(pyramidal_soma(gx, 32.0 + y_jit * 0.5, 10.0, 10.0, pal["base"], pal["stroke"], sw=1.25))
            els.append(kit.line(gx, 37.5 + y_jit * 0.5, gx, gy - gr, stroke=pal["stroke"], sw=1.2))
        els.append(arrow_seg(gxs[0] + 8.0, 44.0 + y_jit, gxs[1] - 8.0, 44.0 + y_jit, p2["stroke"], sw=1.1, inhib=True))
        els.append(arrow_seg(gxs[2] - 8.0, 44.0 + y_jit, gxs[1] + 8.0, 44.0 + y_jit, p2["stroke"], sw=1.1, inhib=True))
        els.append(arrow_seg(24.0, 20.0, 104.0, 20.0, p["stroke"], sw=1.35))
        return els

    # Retinal vertical & lateral laminar circuit (Photoreceptors -> ONL -> OPL/Horizontal -> Bipolar/Amacrine -> RGC)
    els.append(kit.rect(18.0, 18.0, 92.0, 92.0, rx=4.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
    for ly in (42.0 + y_jit * 0.4, 66.0 + y_jit * 0.3, 88.0):
        els.append(kit.line(19.0, ly, 109.0, ly, stroke=p["shade"], sw=0.9, dash="3 2.5"))

    cols = [30.0 + shift, 47.0 + shift * 0.4, 64.0, 81.0 - shift * 0.4, 98.0 - shift]
    for k, cx in enumerate(cols):
        if (k + idx) % 2 == 0:
            els.append(kit.rect(cx - 2.6, 21.0, 5.2, 16.0 + (idx % 3) * 0.6, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.15))
        else:
            els.append(kit.polygon([(cx, 21.0), (cx + 4.2, 37.0), (cx - 4.2, 37.0)], fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    els.append(kit.ellipse(64.0 + shift * 0.4, 47.0 + y_jit * 0.4, 31.0, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
    for bx in (38.0 + shift * 0.3, 64.0, 90.0 - shift * 0.3):
        els.append(kit.circle(bx, 60.0 + y_jit * 0.3, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(kit.line(bx, 38.0, bx, 55.5 + y_jit * 0.3, stroke=p["stroke"], sw=1.1))
        els.append(kit.line(bx, 64.5 + y_jit * 0.3, bx, 89.0, stroke=p["stroke"], sw=1.15))
    els.append(kit.circle(51.0 + shift * 0.9, 76.0, 3.8, fill=p2["shade"], stroke=p2["stroke"], sw=1.15))
    els.append(arrow_seg(55.0 + shift * 0.9, 76.0, 64.0, 80.0, p2["stroke"], sw=1.05, inhib=True))
    for gx in (42.0 + shift * 0.4, 84.0 - shift * 0.4):
        els.append(kit.circle(gx, 96.0, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.35))
    els.append(arrow_seg(24.0, 105.0, 104.0, 105.0, p["stroke"], sw=1.35))
    return els


def render_09_pyramidal_neuron(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Detailed neocortical/hippocampal pyramidal neuron morphology: apical tuft, obliques, basal skirt, AIS & axon."""
    els: List[str] = []
    mode = cfg.get("mode", "L5_tufted")
    cx = 64.0 + ((idx % 5) - 2) * 1.6
    sy = 72.0 + ((idx // 5) % 3 - 1) * 2.0
    apical_top = 24.0 if mode in ("L5_tufted", "CA1") else 34.0

    # Apical dendritic trunk & tuft branches (single batched contour path)
    tuft_cmds = [f"M {fmt(cx)} {fmt(sy - 8.0)} L {fmt(cx)} {fmt(apical_top + 10.0)}"]
    spread = 28.0 + (idx % 4) * 3.5
    build_branch_cmds(cx, apical_top + 10.0, -90.0, 12.0, 3, spread, 0.78, ((idx % 3) - 1) * 4.0, tuft_cmds)
    # Oblique collateral branches along apical shaft
    n_oblique = 3 + (idx % 3)
    for k in range(n_oblique):
        oy = sy - 14.0 - k * ((sy - 20.0 - apical_top) / max(1, n_oblique))
        side = -1.0 if (k + idx) % 2 == 0 else 1.0
        olen = 14.0 + (k % 2) * 5.0
        tuft_cmds.append(f"M {fmt(cx)} {fmt(oy)} L {fmt(clamp(cx + side * olen))} {fmt(clamp(oy - 6.0))}")
        tuft_cmds.append(f"M {fmt(clamp(cx + side * olen * 0.6))} {fmt(clamp(oy - 3.6))} L {fmt(clamp(cx + side * (olen + 4.5)))} {fmt(clamp(oy - 1.5))}")
    els.append(kit.path(" ".join(tuft_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Basal dendritic skirt fanning downward-laterally
    basal_cmds: List[str] = []
    for ang_deg in (150.0, 172.0, 200.0, 340.0, 8.0, 30.0):
        a = ang_deg + ((idx % 5) - 2) * 2.5
        build_branch_cmds(cx, sy + 4.0, a, 14.5, 2, 20.0, 0.7, 0.0, basal_cmds)
    els.append(kit.path(" ".join(basal_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))

    # Descending axon + AIS highlight + collateral branch
    axon_d = (
        f"M {fmt(cx)} {fmt(sy + 8.0)} L {fmt(cx)} {fmt(109.0)} "
        f"M {fmt(cx)} {fmt(sy + 21.0)} Q {fmt(cx + 16.0)} {fmt(sy + 23.0)} {fmt(clamp(cx + 28.0))} {fmt(sy + 14.0)}"
    )
    els.append(kit.path(axon_d, fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    # AIS Ankyrin-G collar
    els.append(kit.rect(cx - 2.4, sy + 9.0, 4.8, 8.5, rx=1.8, fill=p2["base"], stroke=p2["stroke"], sw=1.05))

    # Pyramidal triangular soma + nucleus + nucleolus
    els.append(pyramidal_soma(cx, sy, 18.0, 19.0, p["base"], p["stroke"], sw=1.45))
    els.append(kit.circle(cx, sy + 1.5, 4.6, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    els.append(kit.circle(cx + 1.0, sy + 1.0, 1.5, fill=p["stroke"], stroke="none"))

    # Spine dots along apical shaft
    sp_dots = [(cx + (3.2 if k % 2 == 0 else -3.2), sy - 16.0 - k * 5.2, 1.25) for k in range(5 + (idx % 3))]
    els.append(batched_circles(sp_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    return els


def render_10_interneuron_subtypes(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Specialized interneuron & cortical cell morphologies: stellate, chandelier, basket, Martinotti, bipolar, spindle."""
    els: List[str] = []
    subtype = cfg.get("subtype", "stellate")
    cx = 64.0 + (idx - 12) * 0.22
    cy = 60.0 + ((idx * 3) % 7 - 3) * 0.65

    if subtype == "chandelier":
        els.append(kit.circle(cx, 37.0, 8.0 + (idx % 3) * 0.4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(cx, 37.0, 3.4, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        els.append(kit.circle(cx + 0.8, 36.8, 1.3, fill=p["stroke"], stroke="none"))
        d_cmds: List[str] = []
        build_branch_cmds(cx, 29.0, -90.0, 9.0, 2, 32.0 + (idx % 5) * 2.0, 0.78, (idx % 5 - 2) * 2.2, d_cmds)
        els.append(kit.path(" ".join(d_cmds), fill="none", stroke=p["shade"], sw=1.15))
        # Horizontal axonal arcade + vertical candlestick cartridges + target AIS bars
        n_cart = 5 + (idx % 3)
        cart_cmds = [f"M {fmt(cx)} 45.5 L {fmt(cx)} 57.5 M 25 57.5 L 103 57.5"]
        boutons: List[Tuple[float, float, float]] = []
        for k in range(n_cart):
            kx = 27.0 + k * (74.0 / max(1, n_cart - 1))
            cart_cmds.append(f"M {fmt(kx)} 57.5 L {fmt(kx)} 99")
            for b in range(4):
                boutons.append((kx, 68.0 + b * 7.5, 2.0))
        els.append(kit.path(" ".join(cart_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(batched_circles(boutons, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        # Subtle target pyramidal AIS collar rectangles underneath cartridges
        for k in (0, n_cart // 2, n_cart - 1):
            kx = 27.0 + k * (74.0 / max(1, n_cart - 1))
            els.append(kit.rect(kx - 2.6, 99.0, 5.2, 8.5, rx=1.8, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.0))
        return els

    if subtype == "basket":
        els.append(kit.circle(cx, 34.0, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(kit.circle(cx, 34.0, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        d_cmds = []
        for ang in (-140, -100, -60, -25, 200):
            build_branch_cmds(cx, 34.0, ang + idx * 1.4, 12.0, 2, 22.0, 0.72, 0.0, d_cmds)
        els.append(kit.path(" ".join(d_cmds), fill="none", stroke=p["shade"], sw=1.1))
        t1x, t2x = 37.0 + (idx % 5) * 1.3, 91.0 - (idx % 5) * 1.3
        for tx in (t1x, t2x):
            els.append(pyramidal_soma(tx, 84.0, 17.0, 18.0, TISSUE_HEXES[0], p["shade"], sw=1.2))
            els.append(kit.ellipse(tx, 84.0, 12.5, 13.0, fill="none", stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(kit.path(
            f"M {fmt(cx)} 42 L {fmt(cx)} 62 Q {fmt(t1x)} 62 {fmt(t1x)} 71 M {fmt(cx)} 62 Q {fmt(t2x)} 62 {fmt(t2x)} 71",
            fill="none", stroke=p2["stroke"], sw=1.25
        ))
        b_dots = [(tx + 11.5 * math.cos(a + idx * 0.2), 84.0 + 11.5 * math.sin(a + idx * 0.2), 1.8) for tx in (t1x, t2x) for a in (0.4, 1.8, 3.1, 4.6)]
        els.append(batched_circles(b_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    if subtype == "martinotti":
        els.append(kit.rect(20.0, 19.0, 88.0, 16.0, rx=3.5, fill=p["tint"], stroke=p["shade"], sw=1.0))
        els.append(kit.line(20.0, 48.0, 108.0, 48.0, stroke=p["tint"], sw=0.95, dash="3 2.5"))
        els.append(kit.ellipse(cx, 88.0, 7.2, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(kit.circle(cx, 88.0, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        els.append(kit.circle(cx, 88.0, 1.2, fill=p["stroke"], stroke="none"))
        ax_cmds = [f"M {fmt(cx)} 78.5 L {fmt(cx)} 27.0 M 24 27 L 104 27 M 32 22 L 96 32 M 32 32 L 96 22"]
        els.append(kit.path(" ".join(ax_cmds), fill="none", stroke=p2["stroke"], sw=1.25, role="contour"))
        d_cmds = []
        for ang in (145, 175, 205, 335, 5, 35):
            build_branch_cmds(cx, 88.0, ang + idx * 1.5, 13.0, 2, 18.0, 0.72, 0.0, d_cmds)
        els.append(kit.path(" ".join(d_cmds), fill="none", stroke=p["stroke"], sw=1.15))
        l1_dots = [(28.0 + k * 12.0, 27.0 + ((k + idx) % 3 - 1) * 3.0, 1.8) for k in range(7)]
        els.append(batched_circles(l1_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    if subtype == "bipolar":
        els.append(kit.ellipse(cx, cy, 6.2, 12.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.ellipse(cx, cy, 2.8, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        els.append(kit.circle(cx, cy, 1.2, fill=p["stroke"], stroke="none"))
        tuft_cmds: List[str] = []
        build_branch_cmds(cx, cy - 12.5, -90.0, 14.0, 3, 19.0 + (idx % 5) * 2.2, 0.76, 2.0, tuft_cmds)
        build_branch_cmds(cx, cy + 12.5, 90.0, 14.0, 3, 19.0 + (idx % 5) * 2.2, 0.76, -2.0, tuft_cmds)
        els.append(kit.path(" ".join(tuft_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(kit.path(
            f"M {fmt(cx + 6.0)} {fmt(cy + 4.0)} Q {fmt(cx + 15.0)} {fmt(cy + 14.0)} {fmt(cx + 12.0)} 106",
            fill="none", stroke=p2["stroke"], sw=1.2, dash="3 2"
        ))
        els.append(kit.line(22.0, 24.0, 106.0, 24.0, stroke=p["tint"], sw=0.95, dash="3 2.5"))
        els.append(kit.line(22.0, 102.0, 106.0, 102.0, stroke=p["tint"], sw=0.95, dash="3 2.5"))
        var_dots = [(cx + 12.0 + (k % 2) * 1.5, cy + 16.0 + k * 7.5, 1.7) for k in range(4)]
        els.append(batched_circles(var_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    # Default: Spiny Stellate / Multipolar Star Neuron
    n_arms = 6 + (idx % 4)
    rot0 = idx * 17.5
    arm_cmds: List[str] = []
    tips: List[Tuple[float, float, float]] = []
    for k in range(n_arms):
        ang = rot0 + k * (360.0 / n_arms)
        build_branch_cmds(cx, cy, ang, 17.5 + (k % 2) * 3.0, 3, 24.0, 0.68, 2.0, arm_cmds)
        tips.append((cx + 34.0 * math.cos(math.radians(ang)), cy + 34.0 * math.sin(math.radians(ang)), 1.6))
    els.append(kit.circle(cx, cy, 40.0, fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    els.append(kit.path(" ".join(arm_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(kit.polygon(kit.regular_polygon_pts(cx, cy, 10.2, n_arms, rot0), fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.circle(cx, cy, 4.3, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    els.append(kit.circle(cx, cy, 1.5, fill=p["stroke"], stroke="none"))
    els.append(batched_circles(tips, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    els.append(arrow_seg(cx, cy + 10.5, cx, 109.0, p2["stroke"], sw=1.25))
    els.append(kit.rect(cx - 2.2, cy + 12.0, 4.4, 7.0, rx=1.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.0))
    return els


def render_11_purkinje_arbor(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """High-detail cerebellar Purkinje cell dichotomous planar dendritic arbor & flask soma."""
    els: List[str] = []
    cx = 64.0 + (idx - 12) * 0.24
    sy = 89.0 + ((idx * 3) % 7 - 3) * 0.55
    depth = 4 if idx % 3 != 2 else 5
    spread = 21.5 + (idx % 5) * 2.1 + (idx // 5) * 0.35
    skew = ((idx % 7) - 3) * 1.4

    # Primary & secondary thick trunks
    p_cmds: List[str] = [f"M {fmt(cx)} {fmt(sy - 9.0)} L {fmt(cx)} {fmt(sy - 17.0)}"]
    build_branch_cmds(cx, sy - 17.0, -90.0, 15.5, 2, spread + 6.0, 0.82, skew, p_cmds)
    els.append(kit.path(" ".join(p_cmds), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Full dense tertiary/quaternary spiny branchlet fan
    f_cmds: List[str] = []
    build_branch_cmds(cx, sy - 17.0, -90.0, 15.5, depth, spread, 0.76, skew, f_cmds)
    els.append(kit.path(" ".join(f_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Optional parallel-fiber orthogonal crossing guides or climbing fiber wrap
    mode = cfg.get("mode", "planar")
    if mode == "climbing":
        els.append(kit.path(
            f"M {fmt(cx + 18.0)} 110 Q {fmt(cx + 12.0)} 96 {fmt(cx + 6.0)} {fmt(sy - 4.0)} "
            f"Q {fmt(cx - 7.0)} {fmt(sy - 14.0)} {fmt(cx + 5.0)} {fmt(sy - 26.0)} "
            f"Q {fmt(cx - 9.0)} {fmt(sy - 38.0)} {fmt(cx + 8.0)} {fmt(sy - 48.0)}",
            fill="none", stroke=p2["stroke"], sw=1.35, role="contour"
        ))
    elif mode == "sagittal_pf":
        pf_dots = [(24.0 + k * 10.0, 26.0 + (k % 3) * 9.0, 2.0) for k in range(9)]
        els.append(batched_circles(pf_dots, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    else:
        # Spiny dendritic tips canopy halo dots
        tip_dots = [(26.0 + k * 9.5, 24.0 + abs(k - 4) * 3.8 + (idx % 3), 1.5) for k in range(9)]
        els.append(batched_circles(tip_dots, fill=p2["tint"], stroke=p2["shade"], sw=0.9))

    # Flask-shaped Purkinje soma + nucleus + basal descending axon with recurrent collateral
    soma_d = (
        f"M {fmt(cx - 4.0)} {fmt(sy - 10.0)} "
        f"C {fmt(cx - 11.5)} {fmt(sy - 5.0)}, {fmt(cx - 11.5)} {fmt(sy + 9.0)}, {fmt(cx)} {fmt(sy + 10.0)} "
        f"C {fmt(cx + 11.5)} {fmt(sy + 9.0)}, {fmt(cx + 11.5)} {fmt(sy - 5.0)}, {fmt(cx + 4.0)} {fmt(sy - 10.0)} Z"
    )
    els.append(kit.path(soma_d, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(cx, sy + 1.0, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    els.append(kit.circle(cx, sy + 1.0, 1.5, fill=p["stroke"], stroke="none"))
    els.append(kit.line(cx, sy + 10.0, cx, 111.0, stroke=p["stroke"], sw=1.35))
    els.append(kit.path(f"M {fmt(cx)} 105 Q {fmt(cx - 16.0)} 105 {fmt(cx - 22.0)} 96", fill="none", stroke=p["shade"], sw=1.05))
    return els


def render_12_dendritic_spines(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Dendritic spine taxonomy along parent dendrite shaft: mushroom, thin, stubby, filopodia, branched."""
    els: List[str] = []
    mode = cfg.get("mode", "all_subtypes")
    y_shaft = 76.0 + ((idx * 3) % 7 - 3) * 0.75

    # Parent dendritic shaft cylinder + internal microtubule rails
    els.append(kit.rect(17.0, y_shaft, 94.0, 20.0, rx=5.5, fill=p["tint"], stroke=p["stroke"], sw=1.4))
    els.append(kit.line(21.0, y_shaft + 6.5, 107.0, y_shaft + 6.5, stroke=p["base"], sw=1.1))
    els.append(kit.line(21.0, y_shaft + 13.5, 107.0, y_shaft + 13.5, stroke=p["base"], sw=1.1))

    # Choose which spine sequence appears across the shaft
    if mode == "mushroom_focus":
        types = ["thin", "mushroom", "mushroom", "stubby"]
    elif mode == "immature_filopodia":
        types = ["filopodia", "thin", "filopodia", "stubby"]
    elif mode == "branched_cup":
        types = ["mushroom", "branched", "thin", "mushroom"]
    else:
        types = ["stubby", "thin", "mushroom", "filopodia"]
        rot = idx % 4
        types = types[rot:] + types[:rot]

    xs = [31.5, 53.0, 74.5, 95.5]
    psd_cmds: List[str] = []
    actin_cmds: List[str] = []

    for k, (sx, stype) in enumerate(zip(xs, types)):
        sx = sx + ((idx - 12) * 0.14) + ((idx + k) % 3 - 1) * 0.75
        if stype == "mushroom":
            neck_h = 18.0 + (idx % 5) * 1.4
            hr = 9.4 + (idx % 4) * 0.65
            hy = y_shaft - neck_h - hr * 0.6
            d = (
                f"M {fmt(sx - 3.0)} {fmt(y_shaft + 1.0)} "
                f"Q {fmt(sx - 2.6)} {fmt(y_shaft - neck_h * 0.6)} {fmt(sx - 2.4)} {fmt(hy + hr * 0.65)} "
                f"C {fmt(sx - hr * 1.25)} {fmt(hy + hr * 0.35)}, {fmt(sx - hr * 1.2)} {fmt(hy - hr * 0.95)}, {fmt(sx)} {fmt(hy - hr * 0.95)} "
                f"C {fmt(sx + hr * 1.2)} {fmt(hy - hr * 0.95)}, {fmt(sx + hr * 1.25)} {fmt(hy + hr * 0.35)}, {fmt(sx + 2.4)} {fmt(hy + hr * 0.65)} "
                f"Q {fmt(sx + 2.6)} {fmt(y_shaft - neck_h * 0.6)} {fmt(sx + 3.0)} {fmt(y_shaft + 1.0)} Z"
            )
            els.append(kit.path(d, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            # Postsynaptic density (PSD) crescent cap
            psd_cmds.append(f"M {fmt(sx - hr * 0.72)} {fmt(hy - hr * 0.65)} Q {fmt(sx)} {fmt(hy - hr * 1.15)} {fmt(sx + hr * 0.72)} {fmt(hy - hr * 0.65)}")
            # Branched F-actin mesh inside head
            actin_cmds.append(f"M {fmt(sx)} {fmt(y_shaft - 3.0)} L {fmt(sx)} {fmt(hy)} M {fmt(sx)} {fmt(hy)} L {fmt(sx - 5.0)} {fmt(hy - 4.0)} M {fmt(sx)} {fmt(hy)} L {fmt(sx + 5.0)} {fmt(hy - 4.0)}")
        elif stype == "thin":
            neck_h = 22.0 + (idx % 3) * 2.2
            hr = 5.4
            hy = y_shaft - neck_h - hr * 0.5
            d = (
                f"M {fmt(sx - 2.2)} {fmt(y_shaft + 1.0)} L {fmt(sx - 1.6)} {fmt(hy + hr * 0.6)} "
                f"C {fmt(sx - hr * 1.2)} {fmt(hy + 1.0)}, {fmt(sx - hr * 1.1)} {fmt(hy - hr)}, {fmt(sx)} {fmt(hy - hr)} "
                f"C {fmt(sx + hr * 1.1)} {fmt(hy - hr)}, {fmt(sx + hr * 1.2)} {fmt(hy + 1.0)}, {fmt(sx + 1.6)} {fmt(hy + hr * 0.6)} "
                f"L {fmt(sx + 2.2)} {fmt(y_shaft + 1.0)} Z"
            )
            els.append(kit.path(d, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            psd_cmds.append(f"M {fmt(sx - 3.8)} {fmt(hy - hr * 0.75)} Q {fmt(sx)} {fmt(hy - hr * 1.15)} {fmt(sx + 3.8)} {fmt(hy - hr * 0.75)}")
        elif stype == "stubby":
            sh = 13.0 + (idx % 3) * 1.5
            d = (
                f"M {fmt(sx - 6.8)} {fmt(y_shaft + 1.0)} "
                f"Q {fmt(sx - 6.0)} {fmt(y_shaft - sh)} {fmt(sx)} {fmt(y_shaft - sh)} "
                f"Q {fmt(sx + 6.0)} {fmt(y_shaft - sh)} {fmt(sx + 6.8)} {fmt(y_shaft + 1.0)} Z"
            )
            els.append(kit.path(d, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            psd_cmds.append(f"M {fmt(sx - 4.2)} {fmt(y_shaft - sh + 1.5)} Q {fmt(sx)} {fmt(y_shaft - sh - 1.5)} {fmt(sx + 4.2)} {fmt(y_shaft - sh + 1.5)}")
        elif stype == "branched":
            d = (
                f"M {fmt(sx - 2.8)} {fmt(y_shaft + 1.0)} L {fmt(sx - 2.5)} {fmt(y_shaft - 15.0)} "
                f"L {fmt(sx - 8.5)} {fmt(y_shaft - 26.0)} A 5.2 5.2 0 1 1 {fmt(sx - 1.5)} {fmt(y_shaft - 29.0)} "
                f"L {fmt(sx)} {fmt(y_shaft - 19.0)} L {fmt(sx + 2.0)} {fmt(y_shaft - 29.0)} "
                f"A 5.2 5.2 0 1 1 {fmt(sx + 9.0)} {fmt(y_shaft - 26.0)} L {fmt(sx + 2.5)} {fmt(y_shaft - 15.0)} "
                f"L {fmt(sx + 2.8)} {fmt(y_shaft + 1.0)} Z"
            )
            els.append(kit.path(d, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            psd_cmds.append(f"M {fmt(sx - 10.0)} {fmt(y_shaft - 33.0)} L {fmt(sx - 3.0)} {fmt(y_shaft - 35.0)} M {fmt(sx + 3.0)} {fmt(y_shaft - 35.0)} L {fmt(sx + 10.0)} {fmt(y_shaft - 33.0)}")
        else:  # filopodia
            fh = 38.0 + (idx % 5) * 2.8
            lean = ((idx % 5) - 2) * 3.8
            d = (
                f"M {fmt(sx - 2.4)} {fmt(y_shaft + 1.0)} "
                f"Q {fmt(sx - 1.5 + lean * 0.5)} {fmt(y_shaft - fh * 0.5)} {fmt(sx + lean)} {fmt(y_shaft - fh)} "
                f"Q {fmt(sx + 1.8 + lean * 0.5)} {fmt(y_shaft - fh * 0.5)} {fmt(sx + 2.4)} {fmt(y_shaft + 1.0)} Z"
            )
            els.append(kit.path(d, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    if psd_cmds:
        els.append(kit.path(" ".join(psd_cmds), fill="none", stroke=p2["stroke"], sw=1.6, role="contour"))
    if actin_cmds:
        els.append(kit.path(" ".join(actin_cmds), fill="none", stroke=WHITE_LUMEN, sw=1.0, role="detail"))
    return els


def render_13_ltp_ltd_trafficking(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """LTP/LTD synaptic plasticity: AMPA/NMDA receptor trafficking across a real `lipid_bilayer` PSD."""
    els: List[str] = []
    mode = cfg.get("mode", "ltp")
    y_mem = 54.0 + ((idx % 3) - 1) * 1.5
    n_ampa = 3 if mode == "ltp" else (1 if mode == "ltd" else 2)

    # Postsynaptic lipid bilayer with gaps for NMDA & AMPA receptor channels!
    gaps = [(33.0, 45.0), (57.0, 71.0)]
    if n_ampa >= 3:
        gaps.append((82.0, 94.0))
    els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.2, p, curve=((idx % 3) - 1) * 3.0, gap_ranges=gaps, max_heads=14))

    # NMDA receptor (center) with Ca2+ pore & Mg2+ block dot
    els.append(kit.rect(58.0, y_mem - 11.0, 5.2, 22.0, rx=2.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    els.append(kit.rect(64.8, y_mem - 11.0, 5.2, 22.0, rx=2.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    if mode == "ltd":
        # Mg2+ pore plug present
        els.append(kit.circle(64.0, y_mem, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    else:
        # Ca2+ influx arrow through open NMDAR
        els.append(arrow_seg(64.0, 26.0, 64.0, y_mem + 18.0, p2["stroke"], sw=1.3))

    # AMPA receptor(s) flanking NMDAR
    ampa_xs = [39.0] + ([88.0] if n_ampa >= 3 else [])
    for ax in ampa_xs:
        els.append(kit.rect(ax - 5.2, y_mem - 10.0, 4.4, 20.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(kit.rect(ax + 0.8, y_mem - 10.0, 4.4, 20.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2))

    # PSD-95 scaffolding bar directly beneath postsynaptic membrane
    els.append(kit.rect(31.0, y_mem + 11.0, 66.0, 6.2, rx=2.5, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.15))

    # Recycling endosome vesicle trafficking AMPARs UP (LTP exocytosis) or DOWN (LTD endocytosis)
    endo_x = 34.0 + (idx % 5) * 4.5 if mode == "ltp" else 86.0 - (idx % 5) * 4.0
    endo_y = 95.0
    els.append(kit.circle(endo_x, endo_y, 10.0, fill=p["tint"], stroke=p["stroke"], sw=1.3))
    els.append(kit.circle(endo_x, endo_y, 6.4, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0))
    if mode == "ltd":
        els.append(curved_arrow(86.0, y_mem + 19.0, 96.0, 78.0, endo_x + 5.0, endo_y - 10.5, p2["stroke"], sw=1.3))
    else:
        els.append(curved_arrow(endo_x, endo_y - 10.5, 24.0, 76.0, 37.0, y_mem + 12.0, p["stroke"], sw=1.3))
        # Lateral surface diffusion arrow into PSD
        els.append(arrow_seg(21.0, y_mem - 13.0, 32.0, y_mem - 13.0, p["shade"], sw=1.15, dash="2.5 2"))

    # CaMKII holoenzyme dodecamer rosette (LTP) or calcineurin phosphatase (LTD)
    enz_x = 74.0 if mode != "ltd" else 42.0
    enz_y = 93.0
    els.append(kit.circle(enz_x, enz_y, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    petals = [(enz_x + 8.0 * math.cos(k * math.pi / 3.0 + idx * 0.2), enz_y + 8.0 * math.sin(k * math.pi / 3.0 + idx * 0.2), 2.1) for k in range(6)]
    els.append(batched_circles(petals, fill=p2["tint"], stroke=p2["stroke"], sw=0.9))

    # Extracellular glutamate neurotransmitter dots above cleft
    glu = [(36.0 + k * 10.5 + (idx % 3) * 1.2, 24.0 + (k % 2) * 5.0, 2.0) for k in range(6)]
    els.append(batched_circles(glu, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    return els


def render_14_axon_hillock_transport(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Axon initial segment (AIS) Nav/Ankyrin-G scaffold OR microtubule kinesin/dynein axonal transport."""
    els: List[str] = []
    mode = cfg.get("mode", "transport")
    shift = (idx - 12) * 0.65

    # Horizontal axon cylinder outer plasma membrane rails
    els.append(kit.rect(17.0, 30.0, 94.0, 68.0, rx=10.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
    for my in (53.0, 75.0):
        els.append(kit.rect(20.0, my - 2.4, 88.0, 4.8, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.15))

    if mode == "ais":
        n_rings = 6 + (idx % 5)
        ring_cmds: List[str] = []
        for k in range(n_rings):
            rx = clamp(24.0 + k * (78.0 / n_rings) + shift * 0.35, 22.0, 105.0)
            ring_cmds.append(f"M {fmt(rx)} 32 L {fmt(rx)} 96")
        els.append(kit.path(" ".join(ring_cmds), fill="none", stroke=p2["base"], sw=1.1, dash="3 2.5"))
        for k in range(4):
            cx = clamp(31.0 + k * 21.0 + shift * 0.5, 24.0, 102.0)
            els.append(kit.rect(cx - 3.5, 25.0, 7.0, 10.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2))
            els.append(kit.rect(cx - 3.5, 93.0, 7.0, 10.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(arrow_seg(28.0 + shift * 0.3, 64.0, 100.0, 64.0, p2["stroke"], sw=1.5))
        return els

    kx = clamp(48.0 + shift, 28.0, 76.0)
    els.append(kit.circle(kx, 39.5, 5.8 + (idx % 3) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
    els.append(kit.path(
        f"M {fmt(kx)} 45.7 L {fmt(kx - 4.0)} 50.6 M {fmt(kx)} 45.7 L {fmt(kx + 4.5)} 50.6",
        fill="none", stroke=p2["stroke"], sw=1.3
    ))
    els.append(arrow_seg(kx + 10.5, 39.5, clamp(kx + 27.0, 45.0, 106.0), 39.5, p2["stroke"], sw=1.3))

    dx = clamp(78.0 - shift, 52.0, 98.0)
    els.append(kit.ellipse(dx, 87.0, 9.2 + (idx % 3) * 0.4, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.25))
    els.append(kit.path(
        f"M {fmt(dx - 3.0)} 81.8 L {fmt(dx - 5.5)} 77.4 M {fmt(dx + 3.0)} 81.8 L {fmt(dx + 0.5)} 77.4",
        fill="none", stroke=p["stroke"], sw=1.3
    ))
    els.append(arrow_seg(dx - 13.5, 87.0, clamp(dx - 30.0, 22.0, 80.0), 87.0, p["stroke"], sw=1.3))

    tubs = [(26.0 + k * 9.5, 53.0 if k % 2 == 0 else 75.0, 1.3) for k in range(9)]
    els.append(batched_circles(tubs, fill=p["shade"], stroke="none"))
    return els


def render_15_tripartite_synapse(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Tripartite synapse: presynaptic bouton + vesicles + postsynaptic `lipid_bilayer` PSD + astrocytic endfoot."""
    els: List[str] = []
    mode = cfg.get("mode", "glutamatergic")
    shift = ((idx % 5) - 2) * 1.4

    # Presynaptic axon terminal bouton (top-left/center)
    bouton_d = (
        f"M {fmt(44 + shift)} 17 L {fmt(64 + shift)} 17 "
        f"L {fmt(64 + shift)} 28 C {fmt(82 + shift)} 32, {fmt(84 + shift)} 56, {fmt(74 + shift)} 60 "
        f"L {fmt(34 + shift)} 60 C {fmt(24 + shift)} 56, {fmt(26 + shift)} 32, {fmt(44 + shift)} 28 Z"
    )
    els.append(kit.path(bouton_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Active zone electron-dense bar at bouton base
    els.append(kit.rect(38.0 + shift, 56.5, 32.0, 3.2, rx=1.2, fill=p["shade"], stroke=p["stroke"], sw=0.95))

    # Presynaptic vesicles (reserve pool + docked)
    n_ves = 5 + (idx % 4)
    v_pts = [
        (40.0 + shift + (k % 4) * 9.0, 36.0 + (k // 4) * 9.5 + (k % 2) * 2.0, 3.1)
        for k in range(n_ves)
    ]
    els.append(batched_circles(v_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05))
    # Presynaptic mitochondrion
    els.append(kit.ellipse(54.0 + shift, 26.0, 7.5, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.0))

    # Postsynaptic membrane using real `svg_kit.lipid_bilayer` with receptor channel gaps!
    y_post = 81.0 + ((idx % 3) - 1) * 1.2
    els.extend(neural_bilayer_safe(18.0, 88.0, y_post, 4.8, p, curve=3.5, gap_ranges=[(38.0, 47.0), (59.0, 68.0)], max_heads=12))

    # Postsynaptic receptors embedded across bilayer + PSD scaffold
    for rx in (42.5, 63.5):
        els.append(kit.rect(rx - 3.6, y_post - 8.5, 7.2, 17.0, rx=2.4, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    els.append(kit.rect(35.0, y_post + 9.0, 38.0, 5.5, rx=2.2, fill=p["shade"], stroke=p["stroke"], sw=1.1))

    # Neurotransmitter molecules diffusing across synaptic cleft
    nt_pts = [(38.0 + shift + k * 6.5, 66.0 + (k % 2) * 4.5, 1.55) for k in range(6)]
    els.append(batched_circles(nt_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.85))

    # Enveloping Perisynaptic Astrocytic Endfoot cradling the cleft on the right!
    astro_d = (
        f"M 110 24 Q 90 36 86 58 Q 84 72 92 84 Q 98 96 110 104 "
        f"L 110 88 Q 100 78 98 66 Q 98 50 110 38 Z"
    )
    els.append(kit.path(astro_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    # EAAT glutamate reuptake transporter on astrocytic leaflet + reuptake arrow
    els.append(kit.rect(84.0, 62.0, 6.5, 8.5, rx=2.0, fill=p2["shade"], stroke=p2["stroke"], sw=1.1))
    els.append(arrow_seg(74.0, 67.0, 83.0, 66.5, p2["stroke"], sw=1.15))
    if mode == "gliotransmission":
        els.append(curved_arrow(86.0, 55.0, 80.0, 48.0, 74.0, 48.0, p["stroke"], sw=1.1, dash="2.5 2"))
    return els


def render_16_vesicle_snare_exocytosis(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Synaptic vesicle docking, SNARE four-helix zippering & Ca2+-triggered fusion on `lipid_bilayer`."""
    els: List[str] = []
    mode = cfg.get("mode", "zippered")
    y_mem = 84.0 + ((idx % 3) - 1) * 1.4
    vx = 64.0 + ((idx % 5) - 2) * 1.8
    vr = 19.0 + (idx % 3) * 1.0
    vy = 45.0 if mode == "docked" else (53.0 if mode == "zippered" else 61.0)

    # Active zone plasma membrane using `svg_kit.lipid_bilayer`
    gap = [(vx - 7.0, vx + 7.0)] if mode == "fusion_pore" else [(90.0, 99.0)]
    els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.0, p, curve=0.0, gap_ranges=gap, max_heads=14))

    # Synaptic vesicle bilayer sphere (outer + inner membrane rings)
    els.append(kit.circle(vx, vy, vr, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(vx, vy, vr - 4.2, fill=WHITE_LUMEN, stroke=p["base"], sw=1.15, role="detail"))

    # Neurotransmitter cargo molecules inside vesicle lumen
    n_nt = 6 + (idx % 5)
    nt_pts = [
        (vx + (vr - 9.0) * 0.65 * math.cos(2.0 * math.pi * k / n_nt + idx),
         vy + (vr - 9.0) * 0.65 * math.sin(2.0 * math.pi * k / n_nt + idx), 2.0)
        for k in range(n_nt)
    ]
    els.append(batched_circles(nt_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.85))

    # Left & right SNARE coiled-coil 4-helix bundles (VAMP2 + Syntaxin-1 + SNAP-25)
    for side in (-1.0, 1.0):
        sx = vx + side * 14.0
        # Helical coiled-coil braid bridging vesicle to plasma membrane
        snare_d = (
            f"M {fmt(vx + side * 9.0)} {fmt(vy + vr - 3.0)} "
            f"Q {fmt(sx + side * 6.0)} {fmt(0.5 * (vy + vr + y_mem))} {fmt(sx)} {fmt(y_mem - 5.0)}"
        )
        els.append(kit.path(snare_d, fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        snare_d2 = (
            f"M {fmt(vx + side * 11.5)} {fmt(vy + vr - 5.0)} "
            f"Q {fmt(sx - side * 4.0)} {fmt(0.5 * (vy + vr + y_mem))} {fmt(sx + side * 3.0)} {fmt(y_mem - 5.0)}"
        )
        els.append(kit.path(snare_d2, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Synaptotagmin-1 C2A/C2B Ca2+ sensor lobes
    els.append(kit.circle(vx + 22.0, y_mem - 11.0, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
    els.append(kit.circle(vx + 27.5, y_mem - 15.0, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.05))

    # Voltage-gated Ca2+ channel (VGCC) & Ca2+ influx arrow
    if mode != "fusion_pore":
        els.append(kit.rect(91.0, y_mem - 9.0, 7.2, 18.0, rx=2.2, fill=p2["shade"], stroke=p2["stroke"], sw=1.2))
        els.append(arrow_seg(94.6, y_mem + 17.0, 94.6, y_mem - 16.0, p2["stroke"], sw=1.25))
    else:
        # Exocytic omega fusion pore releasing neurotransmitter downward
        els.append(arrow_seg(vx, vy + vr - 4.0, vx, y_mem + 18.0, p2["stroke"], sw=1.35))
        out_nt = [(vx - 7.0 + k * 4.5, y_mem + 15.0 + (k % 2) * 4.5, 1.7) for k in range(4)]
        els.append(batched_circles(out_nt, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    return els


def render_17_ionotropic_channel_bilayer(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Neuronal voltage-gated (Nav/Kv/Cav) & ligand-gated (GABA_A/nAChR/NMDAR) ion channels in `lipid_bilayer`."""
    els: List[str] = []
    mode = cfg.get("mode", "voltage_gated")
    y_mem = 64.0 + (idx - 12) * 0.25
    gap_half = (20.0 if mode == "voltage_gated" else 16.5) + (idx % 4) * 0.45

    els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.6, p, curve=((idx % 5) - 2) * 1.4, gap_ranges=[(64.0 - gap_half, 64.0 + gap_half)], max_heads=14))

    if mode == "voltage_gated":
        h_xs = [45.5 - (idx % 3) * 0.4, 53.5, 74.5, 82.5 + (idx % 3) * 0.4]
        for k, hx in enumerate(h_xs):
            is_pore = k in (1, 2)
            pal = p if is_pore else p2
            els.append(kit.rect(hx - 3.6, y_mem - 19.0, 7.2, 38.0, rx=3.2, fill=pal["base"], stroke=pal["stroke"], sw=1.3))
        els.append(kit.path(
            f"M 57 {fmt(y_mem - 15.0)} Q 61 {fmt(y_mem - 4.0)} 59 {fmt(y_mem + 4.0)} M 71 {fmt(y_mem - 15.0)} Q 67 {fmt(y_mem - 4.0)} 69 {fmt(y_mem + 4.0)}",
            fill="none", stroke=p["stroke"], sw=1.35, role="contour"
        ))
        if idx % 2 == 0:
            els.append(kit.path(f"M 46 {fmt(y_mem + 19.0)} Q 54 {fmt(y_mem + 33.0)} 64 {fmt(y_mem + 27.0)}", fill="none", stroke=p2["stroke"], sw=1.2))
            els.append(kit.circle(64.0, y_mem + 25.0, 4.2 + (idx % 4) * 0.3, fill=p2["shade"], stroke=p2["stroke"], sw=1.2))
        else:
            els.append(kit.rect(50.0, y_mem + 23.0, 28.0, 8.0 + (idx % 3) * 0.6, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    else:
        rx_cl = 10.0 + (idx % 4) * 0.4
        els.append(kit.ellipse(51.0, y_mem - 25.5, rx_cl, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.ellipse(77.0, y_mem - 25.5, rx_cl, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.rect(50.0, y_mem - 13.0, 9.5, 29.0, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(kit.rect(68.5, y_mem - 13.0, 9.5, 29.0, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(kit.circle(43.5, y_mem - 25.5 + (idx % 5 - 2) * 0.6, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.circle(84.5, y_mem - 25.5 + (idx % 5 - 2) * 0.6, 3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15))

    outward = cfg.get("outward", idx % 3 == 1)
    if outward:
        els.append(arrow_seg(64.0, y_mem + 31.0, 64.0, y_mem - 33.0, p2["stroke"], sw=1.45))
    else:
        els.append(arrow_seg(64.0, y_mem - 33.0, 64.0, y_mem + 31.0, p2["stroke"], sw=1.45))

    ion_pts = [(64.0 + ((k + idx) % 5 - 2) * 0.9, y_mem - 21.0 + k * 14.0, 2.15) for k in range(4)]
    els.append(batched_circles(ion_pts, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    return els


def render_18_nmj_gap_junction(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Neuromuscular junction (motor terminal + junctional folds) OR connexin-36 electrical gap junction."""
    els: List[str] = []
    mode = cfg.get("mode", "gap_junction")
    shift = (idx - 12) * 0.42

    if mode == "nmj":
        # Motor axon terminal bulb with ACh vesicles
        bshift = ((idx % 7) - 3) * 2.4
        bulb_w = 24.0 + (idx % 4) * 2.5
        els.append(kit.path(
            f"M {fmt(55 + bshift)} 17 L {fmt(73 + bshift)} 17 L {fmt(73 + bshift)} 28 "
            f"C {fmt(64 + bulb_w + 8)} 30, {fmt(64 + bulb_w + 10)} 52, {fmt(64 + bulb_w - 4)} 56 L {fmt(64 - bulb_w + 4)} 56 C {fmt(64 - bulb_w - 10)} 52, {fmt(64 - bulb_w - 8)} 30, {fmt(55 + bshift)} 28 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.4
        ))
        n_ves = 5 + (idx % 4)
        v_pts = [(43.0 + k * (42.0 / max(1, n_ves - 1)), 36.0 + ((k + idx) % 3) * 5.2, 2.75) for k in range(n_ves)]
        els.append(batched_circles(v_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0))
        # Basal lamina dashed line with acetylcholinesterase (AChE)
        y_bl = 62.0 + (idx % 3) * 1.4
        els.append(kit.line(22.0, y_bl, 106.0, y_bl, stroke=p2["shade"], sw=1.0, dash="3 2.5"))
        # Deeply invaginated sarcolemma junctional folds + nAChR crest clusters
        f_depth = 91.0 + (idx % 4) * 2.8
        f_off = ((idx % 5) - 2) * 2.2
        fold_d = (
            f"M 18 71 L {fmt(33 + f_off)} 71 L {fmt(33 + f_off)} {fmt(f_depth)} Q {fmt(38 + f_off)} {fmt(f_depth + 5)} {fmt(43 + f_off)} {fmt(f_depth)} L {fmt(43 + f_off)} 71 "
            f"L {fmt(58 + f_off * 0.5)} 71 L {fmt(58 + f_off * 0.5)} {fmt(f_depth + 1)} Q {fmt(64 + f_off * 0.5)} {fmt(f_depth + 6)} {fmt(70 + f_off * 0.5)} {fmt(f_depth + 1)} L {fmt(70 + f_off * 0.5)} 71 "
            f"L {fmt(84 + f_off * 0.4)} 71 L {fmt(84 + f_off * 0.4)} {fmt(f_depth)} Q {fmt(89 + f_off * 0.4)} {fmt(f_depth + 5)} {fmt(94 + f_off * 0.4)} {fmt(f_depth)} L {fmt(94 + f_off * 0.4)} 71 L 110 71 "
            "L 110 108 L 18 108 Z"
        )
        els.append(kit.path(fold_d, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
        # Dense nAChR bars along junctional crests
        for cx in (25.5 + f_off * 0.5, 50.5 + f_off * 0.7, 77.0 + f_off * 0.4, 102.0):
            els.append(kit.rect(clamp(cx - 5.5, 19.0, 99.0), 68.0, 11.0, 5.2, rx=1.8, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        # ACh molecules in synaptic gutter
        n_ach = 5 + ((idx + 2) % 4)
        ach = [(38.0 + k * (52.0 / max(1, n_ach - 1)), 59.5 + ((k + idx) % 3) * 2.8, 1.55) for k in range(n_ach)]
        els.append(batched_circles(ach, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
        return els

    # Electrical synapse (Connexin-36 gap junction): dual opposed `lipid_bilayer` membranes + docked connexons!
    n_conn = 2 + (idx % 3)  # 2, 3, or 4 docked connexon channels
    cxs = [64.0 + (k - 0.5 * (n_conn - 1)) * 24.0 for k in range(n_conn)]
    gaps = [(cx - 5.5, cx + 5.5) for cx in cxs]
    els.extend(neural_bilayer_safe(18.0, 110.0, 44.0, 4.6, p, gap_ranges=gaps, max_heads=12))
    els.extend(neural_bilayer_safe(18.0, 110.0, 84.0, 4.6, p, gap_ranges=gaps, max_heads=12))

    # Docked hemichannel connexon barrels spanning the 3.5 nm extracellular gap
    for cx in cxs:
        els.append(kit.rect(cx - 5.0, 36.0, 3.6, 56.0, rx=1.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.rect(cx + 1.4, 36.0, 3.6, 56.0, rx=1.6, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        # Bidirectional electrotonic ionic coupling arrows
        els.append(arrow_seg(cx, 31.0, cx, 97.0, p["stroke"], sw=1.15))
    # Bidirectional phase coupling waves above & below
    w1 = [(26.0 + k * 4.2, 23.0 - 4.0 * math.sin(0.55 * k + idx), ) for k in range(19)]
    w2 = [(26.0 + k * 4.2, 105.0 - 3.6 * math.sin(0.55 * k + idx + 0.25), ) for k in range(19)]
    els.append(kit.polyline(w1, stroke=p["stroke"], sw=1.2))
    els.append(kit.polyline(w2, stroke=p2["stroke"], sw=1.2))
    return els


def render_19_myelin_node_ranvier(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Myelin sheath internodes & Node of Ranvier saltatory conduction with `lipid_bilayer` axonal membrane."""
    els: List[str] = []
    mode = cfg.get("mode", "saltatory")
    gap_w = 13.0 + (idx % 7) * 1.4
    node_cx = 64.0 + (idx - 12) * 0.35
    x_l = node_cx - gap_w * 0.5
    x_r = node_cx + gap_w * 0.5

    # Axoplasm cylinder running horizontally
    els.append(kit.rect(17.0, 52.0, 94.0, 24.0, rx=4.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))
    els.extend(neural_bilayer_safe(x_l - 2.0, x_r + 2.0, 52.0, 3.2, p, head_r=1.55, max_heads=6))
    els.extend(neural_bilayer_safe(x_l - 2.0, x_r + 2.0, 76.0, 3.2, p, head_r=1.55, max_heads=6))

    n_lam = 3 + (idx % 3)
    for sx0, sx1 in ((18.0, x_l - 2.5), (x_r + 2.5, 110.0)):
        w = sx1 - sx0
        els.append(kit.rect(sx0, 35.0, w, 14.5, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(kit.rect(sx0, 78.5, w, 14.5, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.35))
        l_cmds: List[str] = []
        for k in range(1, n_lam):
            dy = 14.5 * k / n_lam
            l_cmds.append(f"M {fmt(sx0 + 3.0)} {fmt(35.0 + dy)} L {fmt(sx1 - 3.0)} {fmt(35.0 + dy)}")
            l_cmds.append(f"M {fmt(sx0 + 3.0)} {fmt(78.5 + dy)} L {fmt(sx1 - 3.0)} {fmt(78.5 + dy)}")
        els.append(kit.path(" ".join(l_cmds), fill="none", stroke=p["tint"], sw=0.95))

    p_loops = [
        (x_l - 3.5, 49.5, 2.2), (x_l - 7.5, 49.5, 2.2),
        (x_r + 3.5, 49.5, 2.2), (x_r + 7.5, 49.5, 2.2),
        (x_l - 3.5, 78.5, 2.2), (x_l - 7.5, 78.5, 2.2),
        (x_r + 3.5, 78.5, 2.2), (x_r + 7.5, 78.5, 2.2),
    ]
    els.append(batched_circles(p_loops, fill=p["tint"], stroke=p["stroke"], sw=0.95))

    els.append(kit.rect(node_cx - 3.0, 47.0, 6.0, 9.5, rx=1.8, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    els.append(kit.rect(node_cx - 3.0, 71.5, 6.0, 9.5, rx=1.8, fill=p2["base"], stroke=p2["stroke"], sw=1.15))

    if mode == "saltatory":
        arc_h = 17.0 + (idx % 4) * 1.4
        els.append(curved_arrow(24.0, 32.0, 0.5 * (24.0 + node_cx), arc_h, node_cx - 3.0, 34.0, p2["stroke"], sw=1.4))
        els.append(curved_arrow(node_cx + 3.0, 34.0, 0.5 * (node_cx + 105.0), arc_h, 105.0, 32.0, p2["stroke"], sw=1.4))
        els.append(arrow_seg(28.0, 64.0, 100.0, 64.0, p["stroke"], sw=1.35))
    else:
        els.append(arrow_seg(node_cx, 25.0, node_cx, 45.0, p2["stroke"], sw=1.35))
        els.append(arrow_seg(node_cx, 103.0, node_cx, 83.0, p2["stroke"], sw=1.35))
        els.append(arrow_seg(30.0, 64.0, 98.0, 64.0, p["stroke"], sw=1.25, dash="3 2"))
    return els


def render_20_oligodendrocyte_myelination(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Oligodendrocyte wrapping multiple axons OR concentric spiral cross-section myelin sheath."""
    els: List[str] = []
    mode = cfg.get("mode", "multi_axon")

    if mode == "cross_section":
        # High-resolution concentric spiral myelin lamellae (g-ratio cross-section, strictly inside [16, 112])
        cx, cy = 64.0, 64.0
        axon_r = 13.0 + (idx % 4) * 1.4
        n_wraps = 4 + (idx % 3)
        outer_r = min(41.0, axon_r + n_wraps * 4.3)
        els.append(kit.circle(cx, cy, outer_r, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(cx, cy, outer_r - 2.6, fill="none", stroke=p["base"], sw=0.95, role="detail"))
        s_pts: List[Tuple[float, float]] = []
        steps = n_wraps * 28
        for k in range(steps + 1):
            t = k / steps
            ang = 2.0 * math.pi * n_wraps * t + idx * 0.42
            rr = axon_r + 1.8 + (outer_r - axon_r - 3.6) * t
            s_pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        els.append(kit.polyline(s_pts, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(kit.circle(cx, cy, axon_r, fill=TISSUE_HEXES[0], stroke=p2["stroke"], sw=1.4, role="contour"))
        # Axoplasmic mitochondrion + neurofilament/microtubule bundle inside axon
        els.append(kit.ellipse(cx - axon_r * 0.25, cy + axon_r * 0.15, 3.6, 2.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.95))
        for k in range(4):
            a_nf = k * 1.55 + idx * 0.35
            els.append(kit.circle(cx + axon_r * 0.52 * math.cos(a_nf), cy + axon_r * 0.52 * math.sin(a_nf), 1.5, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
        # Outer glial cytoplasmic tongue / nucleus (strictly inside [20, 108])
        tx = clamp(cx + (outer_r + 1.2) * math.cos(idx * 0.55), 22.0, 106.0)
        ty = clamp(cy + (outer_r + 1.2) * math.sin(idx * 0.55), 22.0, 106.0)
        els.append(kit.circle(tx, ty, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.25))
        return els

    # Multi-axon oligodendrocyte extending processes to wrap 3 parallel axons
    oligo_x = 64.0 + ((idx % 5) - 2) * 2.4
    oligo_y = 58.0 + ((idx // 5) % 3 - 1) * 1.8
    axon_ys = [28.0, 88.0, 104.0] if idx % 2 == 0 else [25.0, 39.0, 96.0]

    # Parallel axons + myelin internode sleeves
    for k, ay in enumerate(axon_ys):
        els.append(kit.line(18.0, ay, 110.0, ay, stroke=TISSUE_HEXES[1], sw=1.6))
        els.append(kit.line(18.0, ay, 110.0, ay, stroke=p2["stroke"], sw=1.1))
        sx = 26.0 + ((k * 23 + idx * 5) % 30)
        sw_len = 26.0 + (k % 2) * 8.0
        els.append(kit.rect(sx, ay - 5.2, sw_len, 10.4, rx=4.2, fill=p["base"], stroke=p["stroke"], sw=1.3))
        # Process connecting oligodendrocyte soma to this myelin internode
        els.append(kit.path(
            f"M {fmt(oligo_x)} {fmt(oligo_y)} Q {fmt(0.5 * (oligo_x + sx + sw_len * 0.5))} {fmt(0.5 * (oligo_y + ay) + 4.0)} {fmt(sx + sw_len * 0.5)} {fmt(ay)}",
            fill="none", stroke=p["stroke"], sw=1.25, role="contour"
        ))
        # Second internode sleeve on the opposite side of the axon
        sx2 = sx + sw_len + 10.0
        if sx2 + 18.0 <= 109.0:
            els.append(kit.rect(sx2, ay - 5.2, min(24.0, 109.0 - sx2), 10.4, rx=4.2, fill=p["tint"], stroke=p["stroke"], sw=1.2))

    # Central oligodendrocyte soma + round dark nucleus
    els.append(kit.path(smooth_blob_d(oligo_x, oligo_y, 11.0, 9.5, n=10, wobble=0.1, phase=idx * 0.6), fill=p["base"], stroke=p["stroke"], sw=1.45))
    els.append(kit.circle(oligo_x, oligo_y, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    return els


def render_21_bbb_neurovascular_unit(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Blood-brain barrier neurovascular unit: endothelial `lipid_bilayer` + tight junctions + pericyte + astrocyte endfeet."""
    els: List[str] = []
    mode = cfg.get("mode", "cross_section")
    rot = idx * 0.27

    if mode == "bilayer_junction":
        y_mem = 56.0 + ((idx % 5) - 2) * 2.4
        jx = 64.0 + ((idx % 5) - 2) * 3.8
        els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.2, p, curve=((idx % 3) - 1) * 2.8, gap_ranges=[(jx - 8.0, jx + 8.0)], max_heads=14))
        tj_d = (
            f"M {fmt(jx - 6)} {fmt(y_mem - 14.0)} Q {fmt(jx)} {fmt(y_mem - 5.0)} {fmt(jx + 6)} {fmt(y_mem - 14.0)} "
            f"M {fmt(jx - 6)} {fmt(y_mem - 4.0)} Q {fmt(jx)} {fmt(y_mem + 4.0)} {fmt(jx + 6)} {fmt(y_mem - 4.0)} "
            f"M {fmt(jx - 6)} {fmt(y_mem + 6.0)} Q {fmt(jx)} {fmt(y_mem + 14.0)} {fmt(jx + 6)} {fmt(y_mem + 6.0)}"
        )
        els.append(kit.path(tj_d, fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(jx - 7.5, y_mem - 16.0, 3.8, 32.0, rx=1.5, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.rect(jx + 3.7, y_mem - 16.0, 3.8, 32.0, rx=1.5, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.ellipse(29.0 + (idx % 5) * 3.6, 26.0 + (idx % 3) * 3.2, 11.0, 5.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.ellipse(97.0 - (idx % 5) * 3.6, 32.0 - (idx % 3) * 3.0, 10.0, 5.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25))
        els.append(curved_arrow(jx, 22.0, jx + ((idx % 3) - 1) * 5.0, 34.0, jx, y_mem - 17.5, p["stroke"], sw=1.2, inhib=True))
        els.append(kit.rect(18.0, 82.0, 92.0, 8.0, rx=2.5, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.05))
        els.append(kit.rect(20.0, 92.0, 88.0, 16.0, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        n_aqp = 4 + (idx % 4)
        aqp = [(26.0 + k * (76.0 / max(1, n_aqp - 1)), 92.0, 2.2) for k in range(n_aqp)]
        els.append(batched_circles(aqp, fill=p["shade"], stroke=p["stroke"], sw=0.9))
        return els

    # Radial capillary cross-section of Neurovascular Unit (lumen + endothelial ring + tight junctions + pericyte + astrocyte endfeet)
    cx, cy = 64.0, 64.0
    r_lum = 15.0 + (idx % 3) * 1.0
    r_end = r_lum + 8.5
    r_bm = r_end + 5.5
    r_ast = r_bm + 11.0

    # Polarized astrocytic endfoot outer cuff petals
    n_feet = 5 + (idx % 3)
    for k in range(n_feet):
        a0 = rot + 2.0 * math.pi * k / n_feet + 0.08
        a1 = rot + 2.0 * math.pi * (k + 1) / n_feet - 0.08
        x0i, y0i = cx + r_bm * math.cos(a0), cy + r_bm * math.sin(a0)
        x1i, y1i = cx + r_bm * math.cos(a1), cy + r_bm * math.sin(a1)
        x0o, y0o = cx + r_ast * math.cos(a0), cy + r_ast * math.sin(a0)
        x1o, y1o = cx + r_ast * math.cos(a1), cy + r_ast * math.sin(a1)
        am = 0.5 * (a0 + a1)
        xmo, ymo = cx + (r_ast + 4.5) * math.cos(am), cy + (r_ast + 4.5) * math.sin(am)
        d = f"M {fmt(x0i)} {fmt(y0i)} L {fmt(x0o)} {fmt(y0o)} Q {fmt(xmo)} {fmt(ymo)} {fmt(x1o)} {fmt(y1o)} L {fmt(x1i)} {fmt(y1i)} Z"
        els.append(kit.path(d, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Basement membrane ring + embedded crescent Pericyte wrapping capillary
    els.append(kit.circle(cx, cy, r_bm, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.25))
    pa0, pa1 = rot + 0.4, rot + 2.4
    px0, py0 = cx + (r_end + 2.5) * math.cos(pa0), cy + (r_end + 2.5) * math.sin(pa0)
    px1, py1 = cx + (r_end + 2.5) * math.cos(pa1), cy + (r_end + 2.5) * math.sin(pa1)
    els.append(kit.path(
        f"M {fmt(px0)} {fmt(py0)} A {fmt(r_end + 2.5)} {fmt(r_end + 2.5)} 0 0 1 {fmt(px1)} {fmt(py1)}",
        fill="none", stroke=p2["stroke"], sw=1.65, role="contour"
    ))
    pm = 0.5 * (pa0 + pa1)
    els.append(kit.circle(cx + (r_end + 4.0) * math.cos(pm), cy + (r_end + 4.0) * math.sin(pm), 4.6, fill=p2["base"], stroke=p2["stroke"], sw=1.2))

    # Endothelial cell ring + central blood capillary lumen
    els.append(kit.circle(cx, cy, r_end, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.circle(cx, cy, r_lum, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3))
    # Tight junction seam sutures across endothelial wall
    tj_cmds: List[str] = []
    for k in range(3):
        ta = rot + k * (2.0 * math.pi / 3.0) + 0.3
        tj_cmds.append(
            f"M {fmt(cx + r_lum * math.cos(ta))} {fmt(cy + r_lum * math.sin(ta))} "
            f"L {fmt(cx + r_end * math.cos(ta))} {fmt(cy + r_end * math.sin(ta))}"
        )
    els.append(kit.path(" ".join(tj_cmds), fill="none", stroke=p2["stroke"], sw=1.5))
    # Erythrocyte inside lumen
    els.append(kit.ellipse(cx - 2.0, cy + 1.0, 6.2, 4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
    return els


def render_22_microglia_activation_pruning(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Microglia morphological states (ramified surveilling vs reactive vs amoeboid) & C1q/C3 synaptic pruning."""
    els: List[str] = []
    mode = cfg.get("mode", "ramified")
    cx, cy = 64.0 + (idx - 12) * 0.2, 64.0 + ((idx * 3) % 7 - 3) * 0.55

    if mode == "amoeboid":
        els.append(kit.path(smooth_blob_d(cx, cy, 34.0, 29.0, n=14, wobble=0.19, freq=4 + (idx % 3), phase=idx * 0.55), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(kit.ellipse(cx - 8.0, cy - 3.0, 10.5, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(kit.circle(cx - 10.0, cy - 3.5, 2.6, fill=p["stroke"], stroke="none"))
        # Individual phagolysosomes with internalized debris + cytokine halo (9 primitives)
        els.append(kit.circle(cx + 12.0, cy - 7.0, 5.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.circle(cx + 14.0, cy + 9.0, 4.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.circle(cx - 4.0, cy + 14.0, 4.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.circle(cx + 12.0, cy - 7.0, 2.1, fill=p2["base"], stroke="none"))
        els.append(kit.circle(cx + 14.0, cy + 9.0, 1.8, fill=p2["base"], stroke="none"))
        cyto = [(cx + 40.0 * math.cos(k * 1.05 + idx * 0.35), cy + 36.0 * math.sin(k * 1.05 + idx * 0.35), 2.1) for k in range(6)]
        els.append(batched_circles(cyto, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    if mode == "pruning":
        dy_s = (idx - 19) * 1.4
        els.append(kit.rect(18.0, 30.0, 16.0, 68.0, rx=5.0, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.3))
        els.append(kit.line(24.0, 34.0, 24.0, 94.0, stroke=p["base"], sw=1.0))
        els.append(kit.line(28.5, 34.0, 28.5, 94.0, stroke=p["base"], sw=1.0))
        els.append(kit.path(f"M 34 {fmt(60 + dy_s)} L 49 {fmt(60 + dy_s)} A 8.5 8.5 0 1 1 49 {fmt(68 + dy_s)} L 34 {fmt(68 + dy_s)} Z", fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
        tags = [(54.0 + 10.5 * math.cos(a + idx * 0.12), 64.0 + dy_s + 10.5 * math.sin(a + idx * 0.12), 2.2) for a in (-1.3, -0.5, 0.5, 1.3)]
        els.append(batched_circles(tags, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(kit.path(
            f"M 106 {fmt(46 + dy_s * 0.5)} C 98 {fmt(30 + dy_s * 0.5)}, 74 {fmt(36 + dy_s * 0.5)}, 65 {fmt(50 + dy_s)} Q 59 {fmt(56 + dy_s)} 54 {fmt(51 + dy_s)} L 58 {fmt(46 + dy_s)} "
            f"Q 72 {fmt(44 + dy_s)} 74 {fmt(64 + dy_s)} Q 72 {fmt(84 + dy_s)} 58 {fmt(82 + dy_s)} L 54 {fmt(77 + dy_s)} Q 59 {fmt(72 + dy_s)} 65 {fmt(78 + dy_s)} "
            f"C 74 {fmt(92 + dy_s * 0.5)}, 98 {fmt(98 + dy_s * 0.5)}, 106 {fmt(82 + dy_s * 0.5)} Z",
            fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"
        ))
        els.append(kit.circle(91.0, 64.0 + dy_s * 0.5, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(arrow_seg(71.0, 44.0 + dy_s, 60.0, 50.0 + dy_s, p["stroke"], sw=1.15))
        els.append(arrow_seg(71.0, 84.0 + dy_s, 60.0, 78.0 + dy_s, p["stroke"], sw=1.15))
        return els

    # Homeostatic ramified surveilling microglia (10+ primitives via surveillance territory + branch layers)
    n_prim = 5 + (idx % 4)
    rot0 = idx * 19.5
    els.append(kit.circle(cx, cy, 43.0, fill="none", stroke=p["tint"], sw=1.0, role="detail"))
    b_cmds1: List[str] = []
    b_cmds2: List[str] = []
    for k in range(n_prim):
        ang = rot0 + k * (360.0 / n_prim)
        build_branch_cmds(cx, cy, ang, 17.5 + (k % 2) * 2.5, 2, 26.0, 0.74, ((k % 3) - 1) * 3.0, b_cmds1)
        build_branch_cmds(cx, cy, ang, 17.5 + (k % 2) * 2.5, 3, 27.0, 0.72, ((k % 3) - 1) * 3.0, b_cmds2)
    els.append(kit.path(" ".join(b_cmds2), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.path(" ".join(b_cmds1), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(kit.ellipse(cx, cy, 8.8, 6.4, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.ellipse(cx, cy, 4.2, 2.8, fill=p["tint"], stroke=p["stroke"], sw=1.0))
    els.append(kit.circle(cx + 1.0, cy, 1.3, fill=p["stroke"], stroke="none"))
    for k in range(3):
        ang = math.radians(rot0 + k * (360.0 / 3.0))
        els.append(kit.circle(cx + 41.0 * math.cos(ang), cy + 41.0 * math.sin(ang), 2.1, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    return els


def render_23_astrocyte_syncytium(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Protoplasmic star astrocyte, coupled syncytium gap-junction network, lactate shuttle & glymphatic flow."""
    els: List[str] = []
    mode = cfg.get("mode", "star")
    cx, cy = 64.0, 64.0

    if mode == "glymphatic":
        pvs_h = 36.0 + (idx % 4) * 3.5
        y_top_pvs = 64.0 - pvs_h * 0.5
        lum_h = 16.0 + (idx % 3) * 3.0
        els.append(kit.rect(18.0, y_top_pvs, 92.0, pvs_h, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.rect(18.0, 64.0 - lum_h * 0.5, 92.0, lum_h, rx=4.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
        arr_shift = ((idx % 5) - 2) * 3.5
        for fy in (y_top_pvs + 5.0, y_top_pvs + pvs_h - 5.0):
            els.append(arrow_seg(22.0 + arr_shift, fy, 54.0 + arr_shift, fy, p["stroke"], sw=1.2))
            els.append(arrow_seg(62.0 + arr_shift * 0.6, fy, 98.0 + arr_shift * 0.6, fy, p["stroke"], sw=1.2))
        ef_w = 16.0 + (idx % 3) * 3.0
        for ex in (33.0 + (idx % 3) * 2.5, 64.0, 95.0 - (idx % 3) * 2.5):
            els.append(kit.rect(ex - ef_w * 0.5, 22.0, ef_w, 16.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
            els.append(kit.rect(ex - ef_w * 0.5, 90.0, ef_w, 16.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
        n_w = 5 + (idx % 4)
        waste = [(24.0 + k * (78.0 / max(1, n_w - 1)), 19.0 + ((k + idx) % 3) * 2.5, 1.9) for k in range(n_w)]
        els.append(batched_circles(waste, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        return els

    # Protoplasmic star astrocyte arbor with dense feathery perisynaptic cloud + vascular endfoot (10+ primitives)
    n_rays = 7 + (idx % 4)
    rot0 = idx * 15.5
    els.append(kit.path(smooth_blob_d(cx, cy, 42.0, 40.0, n=14, wobble=0.11, freq=n_rays % 5 + 2, phase=idx * 0.45), fill=p["tint"], stroke=p["base"], sw=1.05))
    arbor_cmds: List[str] = []
    for k in range(n_rays):
        ang = rot0 + k * (360.0 / n_rays)
        build_branch_cmds(cx, cy, ang, 17.0, 3, 25.0, 0.72, 1.5, arbor_cmds)
    els.append(kit.path(" ".join(arbor_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(kit.circle(cx, cy, 9.2, fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.circle(cx, cy, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0))
    els.append(kit.circle(cx + 0.8, cy - 0.6, 1.4, fill=p["stroke"], stroke="none"))

    if mode == "syncytium":
        for k in range(6):
            a = math.radians(rot0 + k * 60.0)
            els.append(kit.circle(cx + 38.5 * math.cos(a), cy + 38.5 * math.sin(a), 3.1, fill=p2["base"], stroke=p2["stroke"], sw=1.05))
    else:
        els.append(kit.rect(86.0, 88.0, 22.0, 19.0, rx=6.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.ellipse(97.0, 97.5, 6.2, 4.2, fill=WHITE_LUMEN, stroke=p2["base"], sw=1.0))
        els.append(kit.line(cx + 7.0, cy + 7.0, 87.0, 93.0, stroke=p["stroke"], sw=1.5))
        els.append(kit.circle(86.5, 92.5, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(kit.circle(cx - 26.0, cy - 22.0, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
    return els


def render_24_neuroinflammation_meninges(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Choroid plexus blood-CSF barrier, meningeal lymphatic vessel & CNS border immune surveillance."""
    els: List[str] = []
    mode = cfg.get("mode", "choroid")
    shift = (idx - 12) * 0.55

    if mode == "meninges":
        m_off = ((idx % 5) - 2) * 3.5
        els.append(kit.rect(18.0, 18.0, 92.0, 14.0, rx=3.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.25))
        els.append(kit.rect(18.0, 32.0, 92.0, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(kit.rect(24.0, 37.5, 80.0, 11.0, rx=5.5, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.3))
        for vx in (clamp(44.0 + m_off, 32.0, 58.0), clamp(76.0 + m_off, 64.0, 92.0)):
            els.append(kit.path(f"M {fmt(vx - 4.0)} 38.5 L {fmt(vx + 3.0)} 43.0 L {fmt(vx - 4.0)} 47.5", fill="none", stroke=p2["stroke"], sw=1.2))
        els.append(arrow_seg(28.0, 43.0, 98.0, 43.0, p2["shade"], sw=1.1, dash="3 2"))
        els.append(kit.rect(18.0, 54.0, 92.0, 26.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1))
        n_trab = 4 + (idx % 4)
        tilt_t = ((idx % 5) - 2) * 4.5
        trab = [f"M {fmt(26.0 + k * (74.0 / max(1, n_trab - 1)))} 54 L {fmt(clamp(26.0 + k * (74.0 / max(1, n_trab - 1)) + tilt_t, 20.0, 108.0))} 80" for k in range(n_trab)]
        els.append(kit.path(" ".join(trab), fill="none", stroke=p["base"], sw=1.05))
        cells = [(clamp(34.0 + m_off * 1.4, 24.0, 54.0), 65.0 + (idx % 3) * 3.0, 4.2), (64.0 + m_off * 0.8, 70.0 - (idx % 3) * 3.0, 4.2), (clamp(94.0 - m_off * 1.2, 76.0, 104.0), 64.0 + ((idx + 1) % 3) * 3.0, 4.2)]
        els.append(batched_circles(cells, fill=p2["base"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.rect(18.0, 80.0, 92.0, 28.0, rx=3.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        return els

    # Choroid plexus villus frond (10+ primitives)
    els.append(kit.rect(18.0, 18.0, 92.0, 92.0, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.25))
    els.append(kit.path(f"M 42 106 L 42 {fmt(54 + shift * 0.4)} A 22 22 0 0 1 86 {fmt(54 + shift * 0.4)} L 86 106 Z", fill=TISSUE_HEXES[0], stroke=p2["stroke"], sw=1.25))
    els.append(kit.path(f"M 53 106 L 53 {fmt(56 + shift * 0.4)} A 11 11 0 0 1 75 {fmt(56 + shift * 0.4)} L 75 106", fill="none", stroke=p2["base"], sw=1.45, dash="4 2"))
    n_epi = 7 + (idx % 4)
    epi_centers: List[Tuple[float, float, float]] = []
    epi_nuclei: List[Tuple[float, float, float]] = []
    for k in range(n_epi):
        ang = math.pi + k * (math.pi / max(1, n_epi - 1))
        ex = 64.0 + 30.0 * math.cos(ang)
        ey = 56.0 + shift * 0.4 + 28.0 * math.sin(ang)
        epi_centers.append((ex, ey, 6.0))
        epi_nuclei.append((ex, ey, 2.2))
    els.append(batched_circles(epi_centers, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(batched_circles(epi_nuclei, fill=p["tint"], stroke=p["stroke"], sw=0.85))
    # Apical Kolmer macrophage + CSF secretion arrows
    els.append(kit.circle(64.0 + shift * 0.8, 72.0, 4.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    for ax in (36.0, 64.0, 92.0):
        els.append(arrow_seg(ax, 33.5 + shift * 0.3, ax, 20.5, p["stroke"], sw=1.2))
    return els


def render_25_amyloid_beta_plaque(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Amyloid-beta fibril senile neuritic plaque OR APP beta/gamma-secretase cleavage on `lipid_bilayer`."""
    els: List[str] = []
    mode = cfg.get("mode", "plaque")

    if mode == "app_cleavage":
        y_mem = 64.0 + (idx - 19) * 0.45
        els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.2, p, gap_ranges=[(55.0, 73.0)], max_heads=14))
        els.append(kit.rect(61.0, 31.0 + (idx % 4) * 0.6, 6.0, 56.0, rx=2.6, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.ellipse(64.0, 26.0 + (idx % 4) * 0.6, 12.0, 6.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.path(f"M 42 {fmt(42 + (idx % 3))} L 59 48 M 42 {fmt(54 + (idx % 3))} L 59 48", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(kit.path(f"M 86 {fmt(y_mem - 6.0)} L 69 {fmt(y_mem)} M 86 {fmt(y_mem + 6.0)} L 69 {fmt(y_mem)}", fill="none", stroke=p["stroke"], sw=1.4))
        els.append(curved_arrow(67.0, 44.0, 82.0, 32.0, 96.0, 26.0, p2["stroke"], sw=1.25))
        olig = [(96.0 + k * 4.2, 24.0 + ((k + idx) % 2) * 3.0, 2.0) for k in range(3)]
        els.append(batched_circles(olig, fill=p2["shade"], stroke=p2["stroke"], sw=0.9))
        els.append(arrow_seg(64.0, 90.0, 64.0, 106.0, p["shade"], sw=1.2, dash="2.5 2"))
        return els

    # Dense cored senile neuritic amyloid-beta plaque (10+ primitives)
    cx, cy = 64.0, 64.0
    r_halo = 38.5 + (idx % 5) * 0.7
    els.append(kit.path(smooth_blob_d(cx, cy, r_halo, r_halo - 2.0, n=14, wobble=0.1, freq=5, phase=idx * 0.45), fill=p["tint"], stroke=p["shade"], sw=1.15))

    n_fib = 12 + (idx % 5) * 2
    rot0 = idx * 13.5
    fib_cmds: List[str] = []
    for k in range(n_fib):
        ang = math.radians(rot0 + k * (360.0 / n_fib))
        r1 = 10.0 + (k % 3) * 2.0
        r2 = 29.0 + (k % 3) * 4.8
        fib_cmds.append(
            f"M {fmt(cx + r1 * math.cos(ang))} {fmt(cy + r1 * math.sin(ang))} "
            f"L {fmt(cx + r2 * math.cos(ang))} {fmt(cy + r2 * math.sin(ang))}"
        )
    els.append(kit.path(" ".join(fib_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.path(smooth_blob_d(cx, cy, 16.0, 15.0, n=10, wobble=0.14, freq=4, phase=idx * 0.7), fill=p["base"], stroke=p["stroke"], sw=1.4))
    els.append(kit.circle(cx, cy, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.15))
    # Individual peripheral dystrophic neurites (4-6 circles -> ensures >= 9 primitives)
    n_dys = 4 + (idx % 3)
    for k in range(n_dys):
        a = math.radians(rot0 + 25.0 + k * 360.0 / n_dys)
        els.append(kit.circle(cx + 37.0 * math.cos(a), cy + 37.0 * math.sin(a), 4.4, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
    olig = [(cx + 24.5 * math.cos(k * 1.1 + idx * 0.3), cy + 24.5 * math.sin(k * 1.1 + idx * 0.3), 1.9) for k in range(6)]
    els.append(batched_circles(olig, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=0.9))
    return els


def render_26_tau_neurofibrillary_tangle(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Hyperphosphorylated tau detachment from disassembling microtubules OR flame-shaped PHF neurofibrillary tangle."""
    els: List[str] = []
    mode = cfg.get("mode", "tangle")

    if mode == "mt_disassembly":
        sh = (idx - 19) * 0.85
        for k in range(4):
            my = 48.0 + k * 9.0
            els.append(kit.line(18.0, my, clamp(68.0 + sh, 58.0, 76.0), my, stroke=p["stroke"], sw=1.45))
            curl_y = my + (-14.0 if k < 2 else 14.0) + ((idx + k) % 5 - 2) * 1.1
            els.append(kit.path(f"M {fmt(clamp(68.0 + sh, 58.0, 76.0))} {fmt(my)} Q 88 {fmt(my)} 104 {fmt(curl_y)}", fill="none", stroke=p["base"], sw=1.25, dash="3 2"))
        tau_d = f"M {fmt(62 + sh * 0.5)} 36 Q 74 {fmt(25 + (idx % 3))} 84 36 Q 94 46 104 34 M {fmt(50 + sh * 0.5)} 92 Q 66 82 80 94 Q 94 104 106 90"
        els.append(kit.path(tau_d, fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
        phos = [(68.0 + sh * 0.3, 29.0, 2.3), (82.0, 35.0, 2.3), (95.0, 32.0, 2.3), (62.0 + sh * 0.3, 88.0, 2.3), (78.0, 95.0, 2.3), (96.0, 92.0, 2.3)]
        els.append(batched_circles(phos, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
        els.append(arrow_seg(58.0 + sh * 0.3, 45.0, 68.0 + sh * 0.3, 34.0, p2["stroke"], sw=1.1))
        els.append(arrow_seg(62.0 + sh * 0.3, 79.0, 68.0 + sh * 0.3, 89.0, p2["stroke"], sw=1.1))
        return els

    # Classic flame-shaped intracellular Paired Helical Filament (PHF) Neurofibrillary Tangle (10+ primitives)
    cx = 64.0 + (idx - 6) * 0.35
    soma_d = (
        f"M {fmt(cx)} 18 L {fmt(cx + 8.0)} 46 C {fmt(cx + 28.0)} 62, {fmt(cx + 32.0)} 88, {fmt(cx + 24.0)} 104 "
        f"Q {fmt(cx)} 96 {fmt(cx - 24.0)} 104 C {fmt(cx - 32.0)} 88, {fmt(cx - 28.0)} 62, {fmt(cx - 8.0)} 46 Z"
    )
    els.append(kit.path(soma_d, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.circle(cx - 12.0, 86.0, 6.2, fill=p["tint"], stroke=p["shade"], sw=1.1))
    els.append(kit.circle(cx - 12.0, 86.0, 2.2, fill=p["shade"], stroke="none"))
    # Basal dendrite stubs
    els.append(kit.line(cx - 24.0, 102.0, clamp(cx - 34.0), 109.0, stroke=p["stroke"], sw=1.15))
    els.append(kit.line(cx + 24.0, 102.0, clamp(cx + 34.0), 109.0, stroke=p["stroke"], sw=1.15))

    n_twists = 3 + (idx % 3)
    s1_pts: List[Tuple[float, float]] = []
    s2_pts: List[Tuple[float, float]] = []
    for k in range(33):
        u = k / 32.0
        y = 26.0 + u * 72.0
        amp = 3.5 + u * 11.5
        ang = 2.0 * math.pi * n_twists * u + idx * 0.35
        s1_pts.append((cx + 3.0 + amp * math.sin(ang), y))
        s2_pts.append((cx + 3.0 - amp * math.sin(ang), y))
    els.append(kit.polyline(s1_pts, stroke=p2["stroke"], sw=1.5, role="contour"))
    els.append(kit.polyline(s2_pts, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.path(f"M {fmt(cx - 4.0)} 36 Q {fmt(cx - 10.0)} 66 {fmt(cx - 3.0)} 94 M {fmt(cx + 9.0)} 44 Q {fmt(cx + 18.0)} 72 {fmt(cx + 12.0)} 96", fill="none", stroke=p2["shade"], sw=1.2))
    for k in range(3):
        els.append(kit.circle(cx + 4.0 + (7.5 if k % 2 == 0 else -5.5), 40.0 + k * 22.0, 2.1, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    return els


def render_27_alpha_synuclein_lewy(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Alpha-synuclein concentric Lewy body inclusion inside dopaminergic soma OR trans-synaptic fibril seeding."""
    els: List[str] = []
    mode = cfg.get("mode", "lewy_body")
    cx, cy = 64.0, 64.0

    if mode == "seeding":
        sh = ((idx % 5) - 2) * 3.8
        arc_y = 26.0 + (idx % 4) * 5.2
        r_acc = 4.8 + (idx % 4) * 1.4
        els.append(kit.circle(34.0, 66.0 + sh, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.circle(94.0, 66.0 - sh, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(kit.circle(34.0, 66.0 + sh, 8.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.circle(34.0, 66.0 + sh, 3.8, fill=p2["shade"], stroke="none"))
        els.append(kit.circle(94.0, 66.0 - sh, r_acc, fill=p2["tint"], stroke=p2["stroke"], sw=1.15))
        els.append(curved_arrow(49.0, 54.0 + sh, 64.0, arc_y, 79.0, 54.0 - sh, p2["stroke"], sw=1.35))
        n_rods = 3 + (idx % 4)
        rods = [f"M {fmt(51.0 + k * (24.0 / max(1, n_rods - 1)))} {fmt(arc_y + 11.0 + ((k + idx) % 2) * 4.0)} L {fmt(56.0 + k * (24.0 / max(1, n_rods - 1)))} {fmt(arc_y + 7.0 + ((k + idx) % 2) * 4.0)}" for k in range(n_rods)]
        els.append(kit.path(" ".join(rods), fill="none", stroke=p2["stroke"], sw=1.5))
        n_mons = 3 + ((idx + 1) % 4)
        mons = [(85.0 + k * (16.0 / max(1, n_mons - 1)), 74.0 - sh + ((k + idx) % 2) * 4.5, 1.8) for k in range(n_mons)]
        els.append(batched_circles(mons, fill=p["base"], stroke=p["stroke"], sw=0.9))
        return els

    # Dopaminergic neuron soma housing a classic concentric Lewy Body (dense core + radiating pale halo + neuromelanin granules)
    els.append(kit.path(smooth_blob_d(cx, cy, 42.0, 38.0, n=12, wobble=0.12, freq=3 + (idx % 3), phase=idx * 0.5), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
    # Displaced nucleus on left
    els.append(kit.circle(42.0, 60.0 + ((idx % 3) - 1) * 2.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.25))
    els.append(kit.circle(42.0, 60.0 + ((idx % 3) - 1) * 2.5, 3.0, fill=p["stroke"], stroke="none"))

    # Concentric Lewy body on right-center: outer ubiquitin rim, pale fibrillar halo, dense eosinophilic core
    lx, ly = 72.0, 66.0
    r_outer = 18.0 + (idx % 3) * 1.2
    els.append(kit.circle(lx, ly, r_outer, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    # Radiating alpha-synuclein filaments across halo
    n_spokes = 10 + (idx % 4) * 2
    sp_cmds: List[str] = []
    for k in range(n_spokes):
        a = math.radians(k * 360.0 / n_spokes + idx * 11)
        sp_cmds.append(f"M {fmt(lx + 9.5 * math.cos(a))} {fmt(ly + 9.5 * math.sin(a))} L {fmt(lx + (r_outer - 1.5) * math.cos(a))} {fmt(ly + (r_outer - 1.5) * math.sin(a))}")
    els.append(kit.path(" ".join(sp_cmds), fill="none", stroke=p2["shade"], sw=1.05))
    els.append(kit.circle(lx, ly, 9.2, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
    els.append(kit.circle(lx, ly, 4.2, fill=p2["shade"], stroke="none"))

    # Neuromelanin pigment granules in substantia nigra cytoplasm
    nm = [(48.0 + k * 5.0, 81.0 + (k % 2) * 4.5, 2.0) for k in range(5)]
    els.append(batched_circles(nm, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    return els


def render_28_tdp43_polyq_demyelination(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """TDP-43 nuclear-to-cytoplasmic mislocalization, polyQ nuclear inclusion, OR focal demyelination/Wallerian beading."""
    els: List[str] = []
    mode = cfg.get("mode", "tdp43")
    sh = (idx - 12) * 0.45

    if mode == "demyelination":
        my_w = 22.0 + (idx % 4) * 5.0
        els.append(kit.rect(18.0, 56.0, 92.0, 16.0, rx=4.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))
        els.append(kit.rect(19.0, 44.0, my_w, 11.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(kit.rect(19.0, 73.0, my_w, 11.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(kit.line(22.0, 49.5, 16.0 + my_w, 49.5, stroke=p["tint"], sw=0.95))
        els.append(kit.line(22.0, 78.5, 16.0 + my_w, 78.5, stroke=p["tint"], sw=0.95))
        s_off = ((idx % 5) - 2) * 2.5
        sph = [(56.0 + s_off, 64.0, 9.2 - (idx % 3) * 0.9), (77.0 + s_off * 0.6, 64.0, 7.2 + (idx % 3) * 1.1), (95.5, 64.0, 8.2)]
        for sx, sy, sr in sph:
            els.append(kit.ellipse(clamp(sx, 48.0, 101.0), sy, sr, sr * 0.78, fill=p2["tint"], stroke=p2["stroke"], sw=1.3))
        n_d = 4 + (idx % 4)
        deb = [(48.0 + k * (54.0 / max(1, n_d - 1)), 29.0 + ((k + idx) % 3) * 4.5, 3.0) for k in range(n_d)] + [(52.0 + k * 14.0, 96.0 - ((k + idx) % 3) * 4.5, 3.2) for k in range(4)]
        els.append(batched_circles(deb, fill=p["tint"], stroke=p["shade"], sw=1.0))
        els.append(arrow_seg(23.0, 64.0, 19.0 + my_w, 64.0, p["stroke"], sw=1.2))
        return els

    # Nuclear clearance & cytoplasmic TDP-43 aggregation OR intranuclear polyQ inclusion (10+ primitives)
    cx, cy = 64.0, 64.0
    els.append(kit.path(smooth_blob_d(cx, cy, 41.0, 37.0, n=12, wobble=0.1, freq=4, phase=idx * 0.48), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4))
    els.append(kit.circle(cx - 10.0, cy, 16.0, fill=WHITE_LUMEN if mode == "tdp43" else p["tint"], stroke=p["stroke"], sw=1.35))
    els.append(kit.circle(cx - 10.0, cy, 13.5, fill="none", stroke=p["base"], sw=0.9))
    if mode == "polyq":
        els.append(kit.circle(cx - 10.0, cy, 8.0 + (idx % 4) * 0.4, fill=p2["base"], stroke=p2["stroke"], sw=1.3))
        els.append(kit.path(f"M {fmt(cx - 15.0)} {fmt(cy - 4.0)} L {fmt(cx - 5.0)} {fmt(cy + 4.0)} M {fmt(cx - 5.0)} {fmt(cy - 4.0)} L {fmt(cx - 15.0)} {fmt(cy + 4.0)}", fill="none", stroke=WHITE_LUMEN, sw=1.1))
        els.append(kit.circle(88.0 + sh * 0.3, 54.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(kit.circle(88.0 + sh * 0.3, 54.0, 2.5, fill=WHITE_LUMEN, stroke="none"))
        els.append(kit.circle(86.0 - sh * 0.3, 74.0, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(kit.circle(76.0, 44.0, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.0))
        els.append(arrow_seg(cx - 1.0, cy - 6.0, 81.0, 54.0, p["shade"], sw=1.1, dash="2.5 2"))
    else:
        els.append(arrow_seg(cx - 2.0, cy, cx + 14.0, cy, p2["stroke"], sw=1.35))
        els.append(kit.circle(cx + 22.0, cy - 12.0 + sh * 0.4, 6.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.circle(cx + 25.0, cy + 4.0 + sh * 0.3, 7.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.circle(cx + 16.0, cy + 17.0, 5.2, fill=p2["base"], stroke=p2["stroke"], sw=1.25))
        els.append(kit.circle(cx - 10.0, cy, 2.6, fill=p["tint"], stroke=p["shade"], sw=0.95))
        els.append(kit.path(f"M {fmt(cx + 18.0)} {fmt(cy - 14.0)} Q {fmt(cx + 28.0)} {fmt(cy)} {fmt(cx + 15.0)} {fmt(cy + 16.0)}", fill="none", stroke=WHITE_LUMEN, sw=1.05))
        els.append(kit.circle(cx + 11.0, cy - 19.0, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9))
    return els


def render_29_optogenetic_fiber_cannula(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Optogenetic ferrule & fiber-optic cannula emitting blue (473nm ChR2) or red/amber (Chrimson/NpHR) cone + opsin bilayer."""
    els: List[str] = []
    mode = cfg.get("mode", "blue_cone")
    cx = 64.0 + (idx - 12) * 0.25
    cone_w = 22.0 + (idx % 7) * 1.9
    fiber_bot = 50.0 + (idx % 5) * 1.4

    if mode == "opsin_bilayer":
        y_mem = 68.0 + (idx - 21) * 0.5
        els.extend(neural_bilayer_safe(18.0, 110.0, y_mem, 5.2, p, gap_ranges=[(47.0, 81.0)], max_heads=14))
        for k in range(5):
            hx = 50.0 + k * 6.0
            els.append(kit.rect(hx, y_mem - 16.0, 4.6, 32.0, rx=2.2, fill=p["base"] if k % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(kit.line(54.0, y_mem, 74.0, y_mem - 3.0 + (idx % 3 - 1), stroke=p2["stroke"], sw=1.55))
        wpts = [(23.0 + (idx % 4) * 0.6 + k * 3.1, 22.0 + k * 2.6 + (3.2 if k % 2 == 0 else -3.2)) for k in range(9)]
        els.append(kit.polyline(wpts, stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(arrow_seg(48.0, 44.0, 56.0, 50.0, p2["stroke"], sw=1.3))
        els.append(arrow_seg(64.0, 34.0, 64.0, 102.0, p["stroke"], sw=1.4))
        return els

    # Implanted ceramic ferrule + optical fiber cannula + conical tissue illumination envelope
    beam_pal = p if mode == "blue_cone" else p2
    # Tissue cortical surface arc
    els.append(kit.path("M 18 46 Q 64 38 110 46 L 110 109 L 18 109 Z", fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.15))
    # Conical Gaussian light cone illuminating targeted neuronal subpopulation
    cone_pts = [(cx - 3.6, fiber_bot), (cx + 3.6, fiber_bot), (cx + cone_w, 104.0), (cx - cone_w, 104.0)]
    els.append(kit.polygon(cone_pts, fill=beam_pal["tint"], stroke=beam_pal["base"], sw=1.1, role="detail"))
    # Inner bright core beam
    inner_pts = [(cx - 2.0, fiber_bot), (cx + 2.0, fiber_bot), (cx + cone_w * 0.55, 104.0), (cx - cone_w * 0.55, 104.0)]
    els.append(kit.polygon(inner_pts, fill=beam_pal["base"], stroke="none"))
    # Ferrule sleeve + dental cement cap + glass fiber shaft
    els.append(kit.rect(cx - 8.5, 17.0, 17.0, 14.0, rx=2.5, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3))
    els.append(kit.rect(cx - 12.0, 31.0, 24.0, 8.5, rx=3.0, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
    els.append(kit.rect(cx - 3.4, 39.5, 6.8, fiber_bot - 39.5, rx=1.2, fill=WHITE_LUMEN, stroke=beam_pal["stroke"], sw=1.3))

    # Illuminated opsin-expressing pyramidal neurons firing inside the light cone
    n_cells = 3 + (idx % 3)
    for k in range(n_cells):
        nx = cx - 14.0 + k * (28.0 / max(1, n_cells - 1))
        ny = 74.0 + (k % 2) * 14.0
        els.append(pyramidal_soma(nx, ny, 9.0, 9.5, WHITE_LUMEN, beam_pal["stroke"], sw=1.2))
    # Light-pulse square-wave TTL trigger bar at top-left
    els.append(kit.polyline([(19.0, 29.0), (24.0, 29.0), (24.0, 21.0), (31.0, 21.0), (31.0, 29.0), (36.0, 29.0), (36.0, 21.0), (43.0, 21.0), (43.0, 29.0)], stroke=beam_pal["stroke"], sw=1.2))
    return els


def render_30_gcamp_2p_calcium(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Two-photon (2P) calcium imaging objective + GCaMP somatic ROI field + multi-cell dF/F traces."""
    els: List[str] = []
    mode = cfg.get("mode", "traces")

    if mode == "2p_field":
        sh_x = ((idx % 5) - 2) * 5.2
        sh_y = ((idx // 3) % 3 - 1) * 4.5
        els.append(kit.polygon([(46.0, 17.0), (82.0, 17.0), (74.0, 34.0), (54.0, 34.0)], fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3))
        els.append(kit.rect(52.0, 21.0, 24.0, 4.5, rx=1.2, fill=p["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=0.95))
        els.append(kit.polygon([(55.0, 34.0), (73.0, 34.0), (66.0 + sh_x * 0.3, 50.0), (62.0 + sh_x * 0.3, 50.0)], fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
        els.append(kit.rect(20.0, 50.0, 88.0, 58.0, rx=4.0, fill=p["shade"], stroke=p["stroke"], sw=1.35))
        n_scan = 4 + (idx % 3)
        s_cmds = [f"M 23 {fmt(56.0 + k * (44.0 / max(1, n_scan - 1)))} L 105 {fmt(56.0 + k * (44.0 / max(1, n_scan - 1)))}" for k in range(n_scan)]
        els.append(kit.path(" ".join(s_cmds), fill="none", stroke=p["base"], sw=0.9, dash="4 3"))
        # Active glowing GCaMP somas drawn individually (gives >= 10 primitives)
        active = [(34.0 + sh_x, 63.0 + sh_y, 5.2), (64.0 + sh_x * 0.7, 78.0 - sh_y, 5.8), (88.0 - sh_x, 68.0 + sh_y, 5.0), (48.0 + sh_x * 0.8, 93.0 - sh_y * 0.6, 4.8)]
        quiet = [(29.0, 88.0, 3.6), (76.0, 94.0, 3.8), (54.0, 61.0, 3.6), (94.0, 88.0, 3.6)]
        els.append(batched_circles(quiet, fill=p["tint"], stroke=p["stroke"], sw=0.9))
        for ax, ay, ar in active:
            els.append(kit.circle(clamp(ax, 27.0, 101.0), clamp(ay, 57.0, 101.0), ar, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.35, role="contour"))
        return els

    # Multi-ROI GCaMP dF/F0 fluorescence traces with fast rise & exponential decay transients + small FOV inset
    els.extend(axes_frame(20.0, 20.0, 108.0, 106.0, PALETTES["lab_graphite"], nx=4, ny=4, grid=True))
    n_traces = 3 + (idx % 2)
    for t in range(n_traces):
        y_base = 37.0 + t * (62.0 / max(1, n_traces - 1)) if n_traces > 1 else 64.0
        # 2-3 calcium transient onset times per trace
        onsets = [0.16 + ((t * 0.21 + idx * 0.07) % 0.28), 0.56 + ((t * 0.17 + idx * 0.05) % 0.25)]
        pts: List[Tuple[float, float]] = []
        for k in range(45):
            u = k / 44.0
            val = 0.0
            for t0 in onsets:
                if u >= t0:
                    dt = u - t0
                    val += 13.5 * (1.0 - math.exp(-dt / 0.018)) * math.exp(-dt / (0.095 + (t % 2) * 0.03))
            pts.append((22.0 + u * 84.0, clamp(y_base - min(16.0, val), 22.0, 105.0)))
        pal = p if t % 2 == 0 else p2
        els.append(kit.polyline(pts, stroke=pal["stroke"], sw=1.35, role="contour"))
        # ROI circle indicator on left margin
        els.append(kit.circle(25.0, y_base - 4.0, 2.5, fill=pal["base"], stroke=pal["stroke"], sw=0.9))
    return els


def render_31_patch_clamp_micropipette(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Whole-cell, cell-attached, inside-out & outside-out patch-clamp borosilicate micropipette + `lipid_bilayer`."""
    els: List[str] = []
    mode = cfg.get("mode", "whole_cell")
    tilt = (idx - 12) * 0.42

    pip_d = (
        f"M {fmt(clamp(84 + tilt, 76.0, 90.0))} 17 L {fmt(clamp(106 + tilt, 98.0, 111.0))} 27 "
        f"L 66 63 L 58 56 Z"
    )
    els.append(kit.path(pip_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.line(clamp(95.0 + tilt, 86.0, 102.0), 22.0, 68.0, 52.0, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.55))

    if mode in ("inside_out", "outside_out"):
        els.extend(neural_bilayer_safe(38.0, 82.0, 68.0, 4.6, p2, curve=8.0 if mode == "outside_out" else -8.0, gap_ranges=[(56.0, 64.0)], max_heads=10))
        els.append(kit.rect(57.5, 60.0, 5.0, 16.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.15))
        step_x = 34.0 + (idx % 5) * 2.0
        els.append(kit.polyline([(20.0, 102.0), (step_x, 102.0), (step_x, 91.0), (step_x + 14.0, 91.0), (step_x + 14.0, 102.0), (66.0, 102.0), (66.0, 91.0), (82.0, 91.0), (82.0, 102.0), (106.0, 102.0)], stroke=p["stroke"], sw=1.3))
        return els

    # Whole-cell or cell-attached gigaseal onto neuronal soma (10+ primitives with dendrite/axon stubs + headstage amp)
    sx, sy, sr = 45.0, 74.0, 20.0 + (idx % 5) * 0.55
    els.append(kit.line(sx - sr, sy - 6.0, 18.0, sy - 16.0, stroke=p["stroke"], sw=1.2))
    els.append(kit.line(sx - sr + 2.0, sy + 10.0, 19.0, sy + 24.0, stroke=p["stroke"], sw=1.2))
    els.append(kit.line(sx, sy + sr, sx, 109.0, stroke=p["shade"], sw=1.2))
    els.append(kit.circle(sx, sy, sr, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(sx - 4.0, sy + 3.0, 8.0, fill=p["tint"], stroke=p["shade"], sw=1.1))
    els.append(kit.circle(sx - 4.0, sy + 3.0, 2.5, fill=p["stroke"], stroke="none"))
    els.append(kit.circle(61.5, 59.5, 4.2, fill=WHITE_LUMEN if mode == "whole_cell" else p2["base"], stroke=p2["stroke"], sw=1.3))

    els.append(kit.rect(68.0, 74.0, 41.0, 34.0, rx=3.5, fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1))
    if mode == "voltage_clamp":
        dip = 104.0 - (idx % 4) * 1.4
        tr = [(72.0, 94.0), (79.0, 94.0), (81.0, dip), (85.0, 82.0 + (idx % 3)), (96.0, 82.0 + (idx % 3)), (98.0, 94.0), (106.0, 94.0)]
    else:
        tr = [(72.0, 100.0), (76.0 + (idx % 3), 100.0), (78.0 + (idx % 3), 79.0), (80.5 + (idx % 3), 101.0), (86.0, 99.0), (88.0, 80.0), (90.5, 101.0), (95.0, 99.0), (97.0, 80.0), (99.5, 101.0), (105.0, 100.0)]
    els.append(kit.polyline(tr, stroke=p2["stroke"], sw=1.25))
    return els


def render_32_spike_waveforms_raster(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Spike-sorting overlaid unit waveforms & PCA clusters OR multi-trial spike raster + PSTH histogram."""
    els: List[str] = []
    mode = cfg.get("mode", "waveforms")

    if mode == "raster":
        # Top: Multi-trial spike raster tick rows; Bottom: PSTH peristimulus time histogram
        els.extend(axes_frame(20.0, 18.0, 108.0, 68.0, PALETTES["lab_graphite"], nx=4, ny=3))
        # Stimulus onset vertical dashed line
        stim_x = 46.0 + (idx % 4) * 3.0
        els.append(kit.line(stim_x, 19.0, stim_x, 106.0, stroke=p2["stroke"], sw=1.1, dash="3 2"))
        # Batched raster tick marks across 8 trials
        ticks: List[str] = []
        for tr in range(8):
            ty = 23.0 + tr * 5.6
            for sp in range(7 + (idx % 3)):
                # Higher firing rate right after stimulus onset
                sx = 24.0 + ((sp * 11.3 + tr * 5.7 + idx * 3.1) % 80.0)
                if sp >= 3:
                    sx = clamp(stim_x + 2.0 + ((sp * 7.1 + tr * 4.3 + idx * 2.3) % 34.0), 23.0, 105.0)
                ticks.append(f"M {fmt(sx)} {fmt(ty)} L {fmt(sx)} {fmt(ty + 3.6)}")
        els.append(kit.path(" ".join(ticks), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Bottom PSTH bar histogram
        els.extend(axes_frame(20.0, 74.0, 108.0, 108.0, PALETTES["lab_graphite"], nx=4, ny=2))
        n_bins = 12
        bw = 82.0 / n_bins
        for b in range(n_bins):
            bx = 23.0 + b * bw
            peak = math.exp(-((bx - (stim_x + 12.0)) / 15.0) ** 2)
            bh = 5.0 + 23.0 * peak + ((b + idx) % 3) * 1.6
            els.append(kit.rect(bx + 0.8, 107.0 - bh, bw - 1.6, bh, rx=1.0, fill=p2["base"] if bx >= stim_x else p["base"], stroke=p["stroke"], sw=0.9))
        return els

    # Spike-sorting overlaid biphasic/triphasic single-unit templates + PCA cluster scatter panel
    els.extend(axes_frame(20.0, 18.0, 74.0, 68.0, PALETTES["lab_graphite"], nx=3, ny=3, grid=True))
    # Two sorted single-unit extracellular waveforms (Unit 1 deep negative trough, Unit 2 broader biphasic)
    for unit_i, (pal, amp, width, shift_u) in enumerate([(p, 24.0, 0.11, 0.36), (p2, 16.5, 0.15, 0.45)]):
        # 2 faint individual spike sweeps + 1 bold mean template
        for sw_i, scale in enumerate((0.88, 1.12, 1.0)):
            pts: List[Tuple[float, float]] = []
            for k in range(31):
                u = k / 30.0
                dt = (u - shift_u) / width
                v = -amp * scale * math.exp(-0.5 * dt * dt) + 0.45 * amp * scale * math.exp(-0.5 * ((dt - 1.45) / 1.1) ** 2)
                pts.append((22.0 + u * 50.0, clamp(42.0 - v + ((idx + sw_i) % 3 - 1) * 0.9, 20.0, 66.0)))
            els.append(kit.polyline(pts, stroke=pal["stroke"] if sw_i == 2 else pal["tint"], sw=1.45 if sw_i == 2 else 0.95))

    # Right & bottom PCA spike-sorting feature cluster space (PC1 vs PC2)
    els.extend(axes_frame(20.0, 75.0, 108.0, 108.0, PALETTES["lab_graphite"], nx=4, ny=2))
    c1 = (42.0 + (idx % 4) * 2.0, 88.0)
    c2 = (82.0 - (idx % 4) * 2.0, 95.0)
    els.append(kit.ellipse(c1[0], c1[1], 14.0, 8.0, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    els.append(kit.ellipse(c2[0], c2[1], 15.0, 8.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.2))
    d1 = [(c1[0] + 8.0 * math.cos(k * 1.3 + idx), c1[1] + 4.2 * math.sin(k * 1.3 + idx), 1.5) for k in range(6)]
    d2 = [(c2[0] + 9.0 * math.cos(k * 1.5 + idx), c2[1] + 4.5 * math.sin(k * 1.5 + idx), 1.5) for k in range(6)]
    els.append(batched_circles(d1, fill=p["base"], stroke=p["stroke"], sw=0.85))
    els.append(batched_circles(d2, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    # Top-right ISI refractory period mini-histogram
    els.append(kit.rect(80.0, 20.0, 28.0, 48.0, rx=3.0, fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.05))
    for k in range(5):
        bh = 4.0 if k == 0 else (16.0 + ((k * 7 + idx * 3) % 18))
        els.append(kit.rect(83.0 + k * 4.8, 65.0 - bh, 3.6, bh, fill=p["base"] if k > 0 else p2["tint"], stroke=p["stroke"], sw=0.85))
    return els


def render_33_action_potential_phase(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Hodgkin-Huxley action potential waveform with threshold/AHP/conductance curves OR paired-pulse EPSC/IPSC."""
    els: List[str] = []
    mode = cfg.get("mode", "ap")
    els.extend(axes_frame(20.0, 18.0, 108.0, 106.0, PALETTES["lab_graphite"], nx=4, ny=4, grid=True))

    if mode == "paired_pulse":
        facilitate = (idx % 2 == 0)
        a1 = (26.0 + (idx % 5) * 1.8) if facilitate else (54.0 - (idx % 5) * 1.6)
        a2 = (54.0 - (idx % 5) * 1.6) if facilitate else (24.0 + (idx % 5) * 1.8)
        t1 = 0.20 + (idx - 13) * 0.008
        t2 = t1 + 0.34 + (idx % 4) * 0.018
        pts: List[Tuple[float, float]] = []
        for k in range(51):
            u = k / 50.0
            y = 34.0
            if u > t1:
                y += a1 * math.exp(-(u - t1) / 0.11) * (1.0 - math.exp(-(u - t1) / 0.015))
            if u > t2:
                y += a2 * math.exp(-(u - t2) / 0.11) * (1.0 - math.exp(-(u - t2) / 0.015))
            pts.append((22.0 + u * 84.0, clamp(y, 20.0, 103.0)))
        els.append(kit.polyline(pts, stroke=p["stroke"], sw=1.55, role="contour"))
        for ts in (t1, t2):
            sx = 22.0 + ts * 84.0
            els.append(arrow_seg(sx, 20.0, sx, 31.0, p2["stroke"], sw=1.2))
        els.append(kit.line(22.0, 34.0, 106.0, 34.0, stroke=p["shade"], sw=0.95, dash="3 2"))
        # Peak amplitude measurement markers + horizontal scale bar (gives 10 primitives)
        els.append(kit.circle(22.0 + (t1 + 0.04) * 84.0, clamp(34.0 + a1 * 0.65, 36.0, 102.0), 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(kit.circle(22.0 + (t2 + 0.04) * 84.0, clamp(34.0 + a2 * 0.65, 36.0, 102.0), 2.3, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        els.append(kit.path("M 86 98 L 103 98 L 103 86", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.15))
        return els

    # Canonical Hodgkin-Huxley Action Potential
    y_rest = 84.0
    y_thresh = 74.0
    els.append(kit.line(22.0, y_thresh, 106.0, y_thresh, stroke=p2["shade"], sw=1.0, dash="3 2.5"))
    els.append(kit.line(22.0, y_rest, 106.0, y_rest, stroke=PALETTES["lab_graphite"]["base"], sw=0.9, dash="2 2"))

    peak_u = 0.34 + idx * 0.011
    width = 0.062 + (idx % 4) * 0.009
    ap_pts: List[Tuple[float, float]] = []
    gna_pts: List[Tuple[float, float]] = []
    gk_pts: List[Tuple[float, float]] = []
    for k in range(53):
        u = k / 52.0
        dt = (u - peak_u) / width
        depol = 58.0 * math.exp(-0.5 * dt * dt)
        ahp = -14.0 * math.exp(-0.5 * ((dt - 2.2) / 1.45) ** 2)
        y = clamp(y_rest - depol - ahp, 21.0, 102.0)
        ap_pts.append((22.0 + u * 84.0, y))
        # Underlying gNa and gK conductance envelopes
        gna = 24.0 * math.exp(-0.5 * ((dt + 0.35) / 0.75) ** 2)
        gk = 20.0 * math.exp(-0.5 * ((dt - 1.15) / 1.15) ** 2)
        gna_pts.append((22.0 + u * 84.0, 104.0 - gna))
        gk_pts.append((22.0 + u * 84.0, 104.0 - gk))

    els.append(kit.polyline(gna_pts, stroke=p2["base"], sw=1.1, dash="3 2"))
    els.append(kit.polyline(gk_pts, stroke=p["base"], sw=1.1, dash="2 2"))
    els.append(kit.polyline(ap_pts, stroke=p["stroke"], sw=1.6, role="contour"))
    # Phase milestone dots (threshold, peak, AHP trough)
    dots = [(22.0 + (peak_u - width * 1.4) * 84.0, y_thresh, 2.4), (22.0 + peak_u * 84.0, 26.0, 2.6), (22.0 + (peak_u + width * 2.2) * 84.0, 97.5, 2.4)]
    els.append(batched_circles(dots, fill=p2["base"], stroke=p2["stroke"], sw=1.0))
    return els


def render_34_miniscope_photometry(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Head-mounted miniature fluorescence microendoscope (GRIN lens + dichroic + CMOS) OR dual-wavelength fiber photometry."""
    els: List[str] = []
    mode = cfg.get("mode", "microendoscope")

    if mode == "photometry":
        # Dual-wavelength (470nm signal + 405nm isosbestic) fiber photometry patch cord & demodulated sensor traces
        # Dichroic optical box top-left
        els.append(kit.rect(20.0, 19.0, 38.0, 28.0, rx=4.0, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3))
        els.append(kit.line(26.0, 41.0, 52.0, 25.0, stroke=p["stroke"], sw=1.4))  # 45 deg dichroic mirror
        els.append(arrow_seg(39.0, 47.0, 39.0, 62.0, p["stroke"], sw=1.3))
        # Implanted fiber optic cannula into brain schematic
        els.append(kit.path("M 20 65 Q 39 58 58 65 L 58 106 L 20 106 Z", fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.2))
        els.append(kit.rect(36.0, 56.0, 6.0, 30.0, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
        els.append(kit.polygon([(36.5, 86.0), (41.5, 86.0), (49.0, 103.0), (29.0, 103.0)], fill=p["tint"], stroke=p["base"], sw=1.0))
        # Right: 470 nm neuromodulator signal vs 405 nm flat isosbestic control trace
        els.extend(axes_frame(64.0, 22.0, 108.0, 104.0, PALETTES["lab_graphite"], nx=3, ny=3))
        sig_pts: List[Tuple[float, float]] = []
        iso_pts: List[Tuple[float, float]] = []
        for k in range(29):
            u = k / 28.0
            x = 66.0 + u * 40.0
            peak = 24.0 * math.exp(-((u - (0.35 + (idx % 4) * 0.07)) / 0.14) ** 2) + 14.0 * math.exp(-((u - 0.78) / 0.12) ** 2)
            sig_pts.append((x, clamp(64.0 - peak, 24.0, 72.0)))
            iso_pts.append((x, 89.0 + 2.2 * math.sin(8.0 * u + idx)))
        els.append(kit.polyline(sig_pts, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.polyline(iso_pts, stroke=p2["base"], sw=1.2, dash="3 2"))
        return els

    # Head-mounted miniature 1P fluorescence microendoscope housing + CMOS sensor + dichroic cube + GRIN relay lens
    cx = 64.0 + (idx - 6) * 0.42
    grin_h = 28.0 + (idx % 4) * 1.4
    els.append(kit.rect(cx - 22.0, 18.0, 44.0, 11.0, rx=2.5, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3))
    els.append(kit.rect(cx - 12.0, 22.0, 24.0, 5.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
    els.append(kit.rect(cx - 16.0, 29.0, 32.0, 36.0, rx=3.5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
    els.append(kit.rect(cx + 16.0, 38.0, 18.0, 16.0, rx=2.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.25))
    els.append(kit.line(cx - 11.0, 57.0, cx + 11.0, 35.0, stroke=p["stroke"], sw=1.5))
    els.append(arrow_seg(cx + 31.0, 46.0, cx + 2.0, 46.0, p2["stroke"], sw=1.2))
    els.append(arrow_seg(cx, 66.0, cx, 30.0, p["stroke"], sw=1.25, dash="3 2"))
    els.append(kit.rect(cx - 20.0, 65.0, 40.0, 7.0, rx=2.5, fill=PALETTES["lab_graphite"]["shade"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
    els.append(kit.rect(cx - 5.5, 72.0, 11.0, grin_h, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    els.append(kit.ellipse(cx, 74.0 + grin_h, 18.0, 4.2, fill=p["tint"], stroke=p["base"], sw=1.0))
    cells = [(cx - 10.0 + k * 6.5, 74.0 + grin_h + ((k + idx) % 2 - 0.5) * 2.0, 2.0) for k in range(4)]
    els.append(batched_circles(cells, fill=p2["base"], stroke=p2["stroke"], sw=0.9))
    return els


def render_35_silicon_neural_probe(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """High-density CMOS silicon neural probe (1-shank or 4-shank laminar checkerboard electrode array + headstage ASIC)."""
    els: List[str] = []
    mode = cfg.get("mode", "single_shank")
    n_shanks = 4 if mode == "multi_shank" else (2 if mode == "dual_shank" else 1)

    # Top CMOS headstage amplifier ASIC baseplate + flex ribbon connector
    els.append(kit.rect(34.0, 17.0, 60.0, 17.0, rx=3.5, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
    els.append(kit.rect(44.0, 21.0, 40.0, 9.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
    # Connector pins on top edge
    pins = [f"M {fmt(42.0 + k * 7.2)} 17 L {fmt(42.0 + k * 7.2)} 20.5" for k in range(7)]
    els.append(kit.path(" ".join(pins), fill="none", stroke=WHITE_LUMEN, sw=1.0))

    if n_shanks == 1:
        # High-density single laminar silicon shank with dense checkerboard recording sites + side LFP traces
        sx = 44.0 + (idx % 3) * 2.0
        shank_d = f"M {fmt(sx - 6.0)} 34 L {fmt(sx + 6.0)} 34 L {fmt(sx + 4.5)} 99 L {fmt(sx)} 110 L {fmt(sx - 4.5)} 99 Z"
        els.append(kit.path(shank_d, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        # Checkerboard dense electrode recording pads (batched into 1 path!)
        n_rows = 10 + (idx % 4)
        pads: List[Tuple[float, float, float]] = []
        for r in range(n_rows):
            py = 40.0 + r * (54.0 / max(1, n_rows - 1))
            off = -2.2 if (r + idx) % 2 == 0 else 2.2
            pads.append((sx + off, py, 1.35))
            pads.append((sx - off, py + 1.8, 1.15))
        els.append(batched_circles(pads, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
        # Simultaneous multi-depth LFP / extracellular recording traces on right side
        for c in range(4):
            ty = 46.0 + c * 16.0
            pts = [(62.0 + k * 3.0, ty - (5.5 if k == (5 + (c * 3 + idx) % 7) else 1.6 * math.sin(k * 0.9 + c + idx))) for k in range(16)]
            els.append(kit.polyline(pts, stroke=p["stroke"] if c % 2 == 0 else p2["stroke"], sw=1.2))
        return els

    # Multi-shank (2-shank or 4-shank) high-density silicon probe spanning horizontal cortical columns
    xs = [64.0 + (k - 0.5 * (n_shanks - 1)) * ((50.0 + (idx % 5) * 1.6) / max(1, n_shanks - 1)) for k in range(n_shanks)]
    pads = []
    for k, sx in enumerate(xs):
        tip_y = 109.0 - ((k + idx) % 4) * 1.8
        w = 4.2 if n_shanks == 4 else 6.0
        shank_d = f"M {fmt(sx - w)} 34 L {fmt(sx + w)} 34 L {fmt(sx + w * 0.72)} {fmt(tip_y - 9.0)} L {fmt(sx)} {fmt(tip_y)} L {fmt(sx - w * 0.72)} {fmt(tip_y - 9.0)} Z"
        els.append(kit.path(shank_d, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25))
        n_rows_m = 6 + (idx % 4)
        for r in range(n_rows_m):
            py = 41.0 + r * ((tip_y - 52.0) / max(1, n_rows_m - 1))
            pads.append((sx + (-1.3 if (r + idx) % 2 == 0 else 1.3), py, 1.25))
    els.append(batched_circles(pads, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    for ly in (52.0 + (idx % 3), 74.0, 92.0 - (idx % 3)):
        els.append(kit.line(20.0, ly, 108.0, ly, stroke=p["shade"], sw=0.9, dash="3 2.5"))
    return els


def render_36_planar_microelectrode_array(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """3D isometric planar silicon bed-of-nails microelectrode needle array OR penetrating microwire brush."""
    els: List[str] = []
    mode = cfg.get("mode", "planar")

    if mode == "microwire":
        # Penetrating flexible microwire bundle / polymer thread array (10+ primitives)
        els.append(kit.rect(36.0, 18.0, 56.0, 16.0, rx=3.5, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
        els.append(kit.rect(44.0, 22.0, 40.0, 8.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(kit.path("M 18 54 Q 64 48 110 54 L 110 109 L 18 109 Z", fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.05))
        n_w = 7 + (idx % 4)
        for k in range(n_w):
            x0 = 42.0 + k * (44.0 / max(1, n_w - 1))
            spread = (k - 0.5 * (n_w - 1)) * (4.8 + (idx - 16) * 0.28)
            tx = clamp(x0 + spread, 21.0, 107.0)
            ty = 94.0 + ((k + idx) % 4) * 3.5
            els.append(kit.path(f"M {fmt(x0)} 34 Q {fmt(x0 + spread * 0.4)} 68 {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(kit.circle(tx, ty, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95))
        return els

    # Isometric 3D planar silicon microelectrode substrate + NxN tapered needle array + gold wire bundle (10+ primitives)
    n = 4 if idx % 3 != 2 else 5
    cx, base_y = 64.0, 44.0 + (idx % 4) * 0.8
    dx_u, dy_u = 35.0, 14.5
    top_pts = [(cx, base_y - dy_u), (cx + dx_u, base_y), (cx, base_y + dy_u), (cx - dx_u, base_y)]
    left_side = [(cx - dx_u, base_y), (cx, base_y + dy_u), (cx, base_y + dy_u + 8.0), (cx - dx_u, base_y + 8.0)]
    right_side = [(cx + dx_u, base_y), (cx, base_y + dy_u), (cx, base_y + dy_u + 8.0), (cx + dx_u, base_y + 8.0)]

    needle_len = 25.0 + (idx % 7) * 1.6
    shaft_cmds: List[str] = []
    tips_list: List[Tuple[float, float, float]] = []
    for r in range(n):
        for c in range(n):
            u = (r + 0.5) / n - 0.5
            v = (c + 0.5) / n - 0.5
            nx = cx + (u - v) * (dx_u * 1.65)
            ny = base_y + (u + v) * (dy_u * 1.65) + 6.0
            slen = needle_len * (0.62 + 0.48 * (r / max(1, n - 1))) if mode == "slanted" else needle_len
            shaft_cmds.append(f"M {fmt(nx - 1.6)} {fmt(ny)} L {fmt(nx)} {fmt(clamp(ny + slen, 20.0, 108.0))} L {fmt(nx + 1.6)} {fmt(ny)}")
            tips_list.append((nx, clamp(ny + slen, 20.0, 108.0), 1.45))

    els.append(kit.path(" ".join(shaft_cmds), fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1, role="detail"))
    els.append(batched_circles(tips_list, fill=p2["base"], stroke=p2["stroke"], sw=0.85))
    els.append(kit.polygon(left_side, fill=p["shade"], stroke=p["stroke"], sw=1.2))
    els.append(kit.polygon(right_side, fill=p["base"], stroke=p["stroke"], sw=1.2))
    els.append(kit.polygon(top_pts, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    # Top bond-pad grid lines & silicone encapsulation potting ring on substrate
    els.append(kit.line(cx - 16.0, base_y, cx + 16.0, base_y, stroke=p["shade"], sw=0.95))
    els.append(kit.line(cx, base_y - 7.0, cx, base_y + 7.0, stroke=p["shade"], sw=0.95))
    els.append(kit.circle(cx + 18.0, base_y - 5.0, 3.6, fill=p2["tint"], stroke=p2["stroke"], sw=1.1))
    els.append(kit.path(f"M 84 {fmt(base_y - 7.0)} Q 98 24 109 21", fill="none", stroke=p2["stroke"], sw=1.3))
    els.append(kit.path(f"M 86 {fmt(base_y - 4.0)} Q 99 28 110 26", fill="none", stroke=p["stroke"], sw=1.2))
    return els


def render_37_flexible_ecog_grid(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Flexible conformable cortical ECoG thin-film grid draped over curved gyri/sulci OR endovascular stent-electrode."""
    els: List[str] = []
    mode = cfg.get("mode", "ecog")

    if mode == "stent_electrode":
        sh = (idx - 21) * 0.85
        els.append(kit.rect(18.0, 36.0, 92.0, 56.0, rx=14.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
        els.append(kit.rect(20.0, 44.0, 88.0, 40.0, rx=10.0, fill=WHITE_LUMEN, stroke=p2["base"], sw=1.0))
        n_cells = 4 + (idx % 3)
        stent_cmds: List[str] = []
        dx = 66.0 / n_cells
        for k in range(n_cells):
            x0 = 26.0 + sh * 0.35 + k * dx
            xm = x0 + 0.5 * dx
            x1 = x0 + dx
            stent_cmds.append(f"M {fmt(x0)} 64 L {fmt(xm)} 47 L {fmt(x1)} 64 L {fmt(xm)} 81 Z")
            els.append(kit.circle(xm, 47.0, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.95))
            els.append(kit.circle(xm, 81.0, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(kit.path(" ".join(stent_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(kit.line(94.0, 64.0, 110.0, 64.0, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.6))
        els.append(arrow_seg(24.0, 64.0, 42.0 + sh * 0.4, 64.0, p2["shade"], sw=1.1, dash="3 2"))
        return els

    # Curved cortical hemisphere gyri/sulci backdrop
    els.append(kit.path(
        "M 18 78 C 22 44, 42 28, 66 30 C 92 32, 108 48, 110 78 L 110 106 L 18 106 Z",
        fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.3, role="contour"
    ))
    els.append(kit.path(
        "M 26 96 Q 38 78 52 84 Q 68 92 84 78 Q 96 70 104 86 M 34 62 Q 52 54 68 62 Q 82 68 96 58",
        fill="none", stroke=TISSUE_HEXES[1], sw=1.45
    ))

    n_r = 3 if idx % 3 == 0 else 4
    n_c = 4 if idx % 2 == 0 else 5
    arch = 9.0 + idx * 0.45
    sheet_d = (
        f"M 26 66 Q 64 {fmt(42 - arch)} 102 66 "
        f"L 96 96 Q 64 {fmt(74 - arch * 0.7)} 32 96 Z"
    )
    els.append(kit.path(sheet_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    pads: List[Tuple[float, float, float]] = []
    trace_cmds: List[str] = []
    for r in range(n_r):
        vr = (r + 0.5) / n_r
        for c in range(n_c):
            uc = (c + 0.5) / n_c
            x = 34.0 + uc * 60.0
            dome = arch * math.sin(math.pi * uc)
            y = 58.0 + vr * 28.0 - dome
            pads.append((x, y, 2.45 if n_c == 4 else 2.05))
            trace_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(x)} {fmt(clamp(y - 11.0, 20.0, 96.0))}")
    els.append(kit.path(" ".join(trace_cmds), fill="none", stroke=p["base"], sw=0.9, role="detail"))
    els.append(batched_circles(pads, fill=p2["base"], stroke=p2["stroke"], sw=0.95))

    els.append(kit.rect(57.0 + (idx % 5 - 2) * 0.6, 18.0, 14.0, 26.0, rx=2.5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2))
    els.append(kit.line(61.0 + (idx % 5 - 2) * 0.6, 20.0, 61.0 + (idx % 5 - 2) * 0.6, 42.0, stroke=p["stroke"], sw=0.95))
    els.append(kit.line(67.0 + (idx % 5 - 2) * 0.6, 20.0, 67.0 + (idx % 5 - 2) * 0.6, 42.0, stroke=p["stroke"], sw=0.95))
    return els


def render_38_eeg_10_20_cap(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Top-down EEG 10-20 / high-density montage head cap with nose, ears, scalp topography contours & bands."""
    els: List[str] = []
    mode = cfg.get("mode", "montage")
    cx, cy, r_head = 64.0, 65.0, 36.0

    # Anterior nose triangle + bilateral ear ovals
    els.append(kit.polygon([(cx - 6.0, cy - r_head + 1.0), (cx, cy - r_head - 9.0), (cx + 6.0, cy - r_head + 1.0)], fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
    els.append(kit.ellipse(cx - r_head - 2.5, cy, 4.2, 9.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))
    els.append(kit.ellipse(cx + r_head + 2.5, cy, 4.2, 9.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25))

    # Scalp circle contour
    els.append(kit.circle(cx, cy, r_head, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if mode == "topomap":
        # Dipolar scalp potential isocontour ellipses (e.g., occipital alpha or frontal theta hotspot)
        hot_x = cx + ((idx % 3) - 1) * 10.0
        hot_y = cy + (12.0 if idx % 2 == 0 else -12.0)
        els.append(kit.circle(hot_x, hot_y, 17.0, fill=p2["tint"], stroke=p2["base"], sw=1.05))
        els.append(kit.circle(hot_x, hot_y, 9.5, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        els.append(kit.circle(cx - (hot_x - cx), cy - (hot_y - cy), 12.0, fill=p["base"], stroke=p["stroke"], sw=1.05))

    # 10-20 meridian & coronal measurement dashed guide arcs
    els.append(kit.line(cx, cy - r_head, cx, cy + r_head, stroke=p["shade"], sw=0.9, dash="3 2.5"))
    els.append(kit.line(cx - r_head, cy, cx + r_head, cy, stroke=p["shade"], sw=0.9, dash="3 2.5"))
    els.append(kit.circle(cx, cy, r_head * 0.56, fill="none", stroke=p["shade"], sw=0.9, role="detail"))

    # Standardized 19-channel 10-20 EEG electrode nodes (Fp1/2, F3/z/4/7/8, C3/z/4, T3/4/5/6, P3/z/4, O1/2)
    ring_n = 8 if mode != "hd_eeg" else 12
    nodes: List[Tuple[float, float, float]] = [(cx, cy, 2.7)]  # Cz
    for k in range(ring_n):
        ang = math.radians(-90.0 + (k + 0.5) * 360.0 / ring_n)
        nodes.append((cx + r_head * 0.80 * math.cos(ang), cy + r_head * 0.80 * math.sin(ang), 2.5))
    for dx_i, dy_i in [(-14.0, -14.0), (0.0, -16.0), (14.0, -14.0), (-15.0, 0.0), (15.0, 0.0), (-14.0, 14.0), (0.0, 16.0), (14.0, 14.0)]:
        nodes.append((cx + dx_i, cy + dy_i, 2.4))
    els.append(batched_circles(nodes, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05))

    # Highlighted active channel cluster (varying uniquely with idx; distinct node index per variant)
    act_idx = (idx * 7 + 3) % len(nodes)
    ax, ay, _ = nodes[act_idx]
    els.append(kit.circle(ax, ay, 4.0 + (idx % 4) * 0.45, fill=p2["base"], stroke=p2["stroke"], sw=1.2))
    # Bottom oscillatory wave inset when in band mode
    if mode == "band_wave":
        freq = 2.0 + (idx % 5) * 1.4
        wpts = [(26.0 + k * 3.0, 108.0 - 3.6 * math.sin(freq * k * 0.45 + idx)) for k in range(26)]
        els.append(kit.polyline(wpts, stroke=p2["stroke"], sw=1.3))
    return els


def render_39_bci_closed_loop_decoder(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Closed-loop Brain-Computer Interface (BCI): neural sensing -> latent manifold decoder -> actuator / DBS feedback."""
    els: List[str] = []
    mode = cfg.get("mode", "prosthetic")
    shift = (idx - 12) * 0.42

    els.append(kit.path(
        "M 42 36 C 38 22, 54 17, 64 19 C 74 17, 90 22, 86 36 C 88 45, 76 49, 64 46 C 52 49, 40 45, 42 36 Z",
        fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"
    ))
    els.append(kit.rect(58.0 + shift, 22.0, 12.0, 7.0, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1))

    els.append(kit.rect(18.0, 68.0, 38.0, 34.0, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
    net_cmds: List[str] = []
    l1 = [(26.0, 76.5), (26.0, 85.0), (26.0, 93.5)]
    l2 = [(37.0, 79.5 + (idx % 3) * 0.6), (37.0, 90.5 - (idx % 3) * 0.6)]
    l3 = [(48.0, 85.0)]
    for x1, y1 in l1:
        for x2, y2 in l2:
            net_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
    for x1, y1 in l2:
        for x2, y2 in l3:
            net_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
    els.append(kit.path(" ".join(net_cmds), fill="none", stroke=p["shade"], sw=0.95))
    els.append(batched_circles([(x, y, 2.3) for x, y in l1 + l2 + l3], fill=p["base"], stroke=p["stroke"], sw=0.95))

    els.append(kit.rect(72.0, 68.0, 38.0, 34.0, rx=4.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35))
    if mode == "dbs":
        pw = 2.6 + (idx % 5) * 0.85
        amp = 6.0 + ((idx * 3) % 5) * 1.9
        p_off = (idx % 4) * 1.8
        tr = [(75.0, 85.0), (78.0 + p_off, 85.0), (78.0 + p_off, 85.0 - amp), (78.0 + p_off + pw, 85.0 - amp), (78.0 + p_off + pw, 85.0 + amp), (78.0 + p_off + 2 * pw, 85.0 + amp), (78.0 + p_off + 2 * pw, 85.0), (92.0 + p_off * 0.5, 85.0), (92.0 + p_off * 0.5, 85.0 - amp), (92.0 + p_off * 0.5 + pw, 85.0 - amp), (92.0 + p_off * 0.5 + pw, 85.0 + amp), (92.0 + p_off * 0.5 + 2 * pw, 85.0 + amp), (92.0 + p_off * 0.5 + 2 * pw, 85.0), (107.0, 85.0)]
        els.append(kit.polyline(tr, stroke=p2["stroke"], sw=1.3))
    else:
        tx = 100.0 - (idx % 5) * 1.4
        ty = 75.5 + (idx // 5) * 1.6
        els.append(kit.circle(tx, ty, 4.0, fill=p2["base"], stroke=p2["stroke"], sw=1.15))
        els.append(curved_arrow(78.0, 94.0, 84.0, 82.0, tx - 3.5, ty + 2.0, p2["stroke"], sw=1.35))

    els.append(curved_arrow(44.0, 44.0, 26.0, 52.0, 32.0, 66.5, p["stroke"], sw=1.35))
    els.append(arrow_seg(57.5, 85.0, 70.5, 85.0, p["stroke"], sw=1.4))
    els.append(curved_arrow(94.0, 66.5, 102.0, 52.0, 84.0, 44.0, p2["stroke"], sw=1.35, dash="3 2"))

    for r_arc in (7.8 + (idx % 4) * 0.7, 12.2 + (idx % 4) * 0.7):
        els.append(kit.path(
            f"M {fmt(64.0 - r_arc * 0.6)} {fmt(21.0 - r_arc * 0.25)} Q 64 {fmt(clamp(20.0 - r_arc * 0.65, 15.8, 25.0))} {fmt(64.0 + r_arc * 0.6)} {fmt(21.0 - r_arc * 0.25)}",
            fill="none", stroke=p2["shade"], sw=1.0
        ))
    return els


def render_40_brain_organoid_assembloid(p: Dict[str, str], p2: Dict[str, str], idx: int, cfg: Dict[str, Any]) -> List[str]:
    """Cortical-striatal brain organoid assembloids: fused dual-region spheroids, VZ rosettes & interneuron migration."""
    els: List[str] = []
    mode = cfg.get("mode", "assembloid")

    if mode == "single_organoid":
        # Single dorsal forebrain cortical organoid with stratified VZ/SVZ/CP neural rosettes
        cx, cy, r_org = 64.0, 64.0, 40.0
        els.append(kit.path(smooth_blob_d(cx, cy, r_org, r_org - 1.5, n=16, wobble=0.06, freq=5, phase=idx * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.45))
        # Stratified cortical plate outer rim ring
        r_in = r_org - 7.0
        els.append(kit.path(
            f"M {fmt(cx - r_in)} {fmt(cy)} A {fmt(r_in)} {fmt(r_in)} 0 1 0 {fmt(cx + r_in)} {fmt(cy)} "
            f"A {fmt(r_in)} {fmt(r_in)} 0 1 0 {fmt(cx - r_in)} {fmt(cy)}",
            fill="none", stroke=p["base"], sw=1.1, role="detail", dash="4 2.5"
        ))
        # 3-4 ventricular zone (VZ) neural rosettes with radial glia spokes
        n_ros = 3 + (idx % 2)
        rot0 = (idx * 29) % 360
        for k in range(n_ros):
            ang = math.radians(rot0 + k * 360.0 / n_ros)
            rx = cx + 17.0 * math.cos(ang)
            ry = cy + 17.0 * math.sin(ang)
            els.append(kit.circle(rx, ry, 10.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.2))
            els.append(kit.circle(rx, ry, 4.2, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.1))
        return els

    # Fused Dual-Region Cortical-Striatal / Cortico-Thalamic / Forebrain Assembloid
    sh = (idx - 7) * 0.35
    lx, rx, cy = 44.0, 84.0, 64.0 + sh * 0.4
    r_l = 24.5 + (idx % 5) * 0.55
    r_r = 23.5 + ((idx + 2) % 5) * 0.55
    els.append(kit.circle(lx, cy, r_l, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.circle(rx, cy, r_r, fill=p2["tint"], stroke=p2["stroke"], sw=1.4, role="contour"))
    els.append(kit.ellipse(64.0, cy, 8.5, 16.5, fill=TISSUE_HEXES[0], stroke="none"))
    els.append(kit.line(64.0, cy - 17.0, 64.0, cy + 17.0, stroke=p["shade"], sw=1.0, dash="3 2"))

    els.append(kit.circle(lx - 7.0, cy - 8.0 + sh * 0.3, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.15))
    els.append(kit.circle(lx - 7.0, cy - 8.0 + sh * 0.3, 2.7, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))
    els.append(kit.circle(lx - 5.0, cy + 10.0 - sh * 0.3, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15))
    els.append(kit.circle(lx - 5.0, cy + 10.0 - sh * 0.3, 2.3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))

    msns = [(rx + 7.0, cy - 8.0, 4.0), (rx + 10.0, cy + 5.0, 4.0), (rx + 1.0, cy + 11.0, 3.6)]
    els.append(batched_circles(msns, fill=p2["base"], stroke=p2["stroke"], sw=1.1))

    els.append(curved_arrow(lx + 4.0, cy - 9.0, 64.0, cy - 15.0 - (idx % 4), rx - 2.0, cy - 8.0, p["stroke"], sw=1.35))
    els.append(curved_arrow(lx + 6.0, cy - 1.0, 64.0, cy - 4.0, rx + 2.0, cy + 2.0, p["stroke"], sw=1.2))
    els.append(curved_arrow(rx - 4.0, cy + 10.0, 64.0, cy + 16.0 + (idx % 4), lx + 4.0, cy + 10.0, p2["stroke"], sw=1.35, dash="3 2"))

    mig = [(72.0 - k * 7.0 + sh * 0.3, cy + 12.5 + ((k + idx) % 2) * 2.0, 2.0) for k in range(3)]
    els.append(batched_circles(mig, fill=p2["shade"], stroke=p2["stroke"], sw=0.85))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_cortical_column": render_01_cortical_column,
    "02_hippocampal_trisynaptic": render_02_hippocampal_trisynaptic,
    "03_basal_ganglia_loop": render_03_basal_ganglia_loop,
    "04_cerebellar_microcircuit": render_04_cerebellar_microcircuit,
    "05_thalamocortical_oscillator": render_05_thalamocortical_oscillator,
    "06_circadian_scn_circuit": render_06_circadian_scn_circuit,
    "07_connectome_wiring_matrix": render_07_connectome_wiring_matrix,
    "08_sensory_microcircuit": render_08_sensory_microcircuit,
    "09_pyramidal_neuron": render_09_pyramidal_neuron,
    "10_interneuron_subtypes": render_10_interneuron_subtypes,
    "11_purkinje_arbor": render_11_purkinje_arbor,
    "12_dendritic_spines": render_12_dendritic_spines,
    "13_ltp_ltd_trafficking": render_13_ltp_ltd_trafficking,
    "14_axon_hillock_transport": render_14_axon_hillock_transport,
    "15_tripartite_synapse": render_15_tripartite_synapse,
    "16_vesicle_snare_exocytosis": render_16_vesicle_snare_exocytosis,
    "17_ionotropic_channel_bilayer": render_17_ionotropic_channel_bilayer,
    "18_nmj_gap_junction": render_18_nmj_gap_junction,
    "19_myelin_node_ranvier": render_19_myelin_node_ranvier,
    "20_oligodendrocyte_myelination": render_20_oligodendrocyte_myelination,
    "21_bbb_neurovascular_unit": render_21_bbb_neurovascular_unit,
    "22_microglia_activation_pruning": render_22_microglia_activation_pruning,
    "23_astrocyte_syncytium": render_23_astrocyte_syncytium,
    "24_neuroinflammation_meninges": render_24_neuroinflammation_meninges,
    "25_amyloid_beta_plaque": render_25_amyloid_beta_plaque,
    "26_tau_neurofibrillary_tangle": render_26_tau_neurofibrillary_tangle,
    "27_alpha_synuclein_lewy": render_27_alpha_synuclein_lewy,
    "28_tdp43_polyq_demyelination": render_28_tdp43_polyq_demyelination,
    "29_optogenetic_fiber_cannula": render_29_optogenetic_fiber_cannula,
    "30_gcamp_2p_calcium": render_30_gcamp_2p_calcium,
    "31_patch_clamp_micropipette": render_31_patch_clamp_micropipette,
    "32_spike_waveforms_raster": render_32_spike_waveforms_raster,
    "33_action_potential_phase": render_33_action_potential_phase,
    "34_miniscope_photometry": render_34_miniscope_photometry,
    "35_silicon_neural_probe": render_35_silicon_neural_probe,
    "36_planar_microelectrode_array": render_36_planar_microelectrode_array,
    "37_flexible_ecog_grid": render_37_flexible_ecog_grid,
    "38_eeg_10_20_cap": render_38_eeg_10_20_cap,
    "39_bci_closed_loop_decoder": render_39_bci_closed_loop_decoder,
    "40_brain_organoid_assembloid": render_40_brain_organoid_assembloid,
}


# ---------------------------------------------------------------------------
# Curated 1,000-Icon Neuroscience, Connectomics & BCI Catalog (40 x 25)
# ---------------------------------------------------------------------------

def _mk_group(
    arch: str,
    collection: str,
    category: str,
    base_tags: List[str],
    ontology: List[str],
    entries: Sequence[Tuple[str, str, Dict[str, Any]]],
    group_idx: int,
) -> List[Dict[str, Any]]:
    assert len(entries) == 25, f"Archetype {arch} has {len(entries)} entries != 25"
    out: List[Dict[str, Any]] = []
    for i, (slug, title, cfg) in enumerate(entries):
        pal = PALETTE_CYCLE[(group_idx + i) % len(PALETTE_CYCLE)]
        cat = cfg.get("category", category)
        extra_tags = list(cfg.get("tags", []))
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "category": cat,
            "collection": collection,
            "palette": pal,
            "tags": list(dict.fromkeys(base_tags + extra_tags)),
            "ontology": list(ontology),
            "arch": arch,
            "idx": i,
            "cfg": cfg,
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    g = 0

    # 01. 6-Layer Cortical Column Microcircuit (25)
    items.extend(_mk_group("01_cortical_column", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["cortical column", "neocortex", "L1-L6", "microcircuit", "laminar"], ["UBERON:0001950", "GO:0007268"], [
        ("ctx_col_canonical_l1_l6", "Canonical Six-Layer Cortical Column Microcircuit", {"mode": "canonical"}),
        ("ctx_col_v1_ocular_dom", "Primary Visual Cortex V1 Ocular Dominance Column", {"mode": "granular"}),
        ("ctx_col_v1_orientation", "V1 Orientation Hypercolumn Feedforward Circuit", {"mode": "granular"}),
        ("ctx_col_s1_barrel_column", "Somatosensory S1 Whisker Barrel Cortical Column", {"mode": "barrel"}),
        ("ctx_col_m1_agranular", "Primary Motor Cortex M1 Agranular L5 Output Column", {"mode": "agranular"}),
        ("ctx_col_pfc_working_mem", "Prefrontal Cortex Persistent Delay Microcircuit", {"mode": "feedback"}),
        ("ctx_col_a1_tonotopic", "Primary Auditory Cortex A1 Tonotopic Column", {"mode": "granular"}),
        ("ctx_col_l4_thalamic_input", "Thalamocortical L4 Spiny Stellate Feedforward Relay", {"mode": "granular"}),
        ("ctx_col_l23_horizontal", "Superficial L2/3 Horizontal Recurrent Associative Network", {"mode": "canonical"}),
        ("ctx_col_l5_pt_output", "Layer 5 Pyramidal Tract Subcortical Output Circuit", {"mode": "agranular"}),
        ("ctx_col_l5_it_callosal", "Layer 5 Intratelencephalic Callosal Projection Column", {"mode": "canonical"}),
        ("ctx_col_l6_corticothalamic", "Layer 6 Corticothalamic Feedback Gain Control Column", {"mode": "feedback"}),
        ("ctx_col_l1_topdown_tuft", "Layer 1 Top-Down Feedback Apical Tuft Integration", {"mode": "feedback"}),
        ("ctx_col_vip_sst_disinhib", "VIP-SST-Pyramidal Cortical Disinhibitory Microcircuit", {"mode": "canonical"}),
        ("ctx_col_pv_feedforward_inh", "Parvalbumin Feedforward Perisomatic Inhibition Column", {"mode": "barrel"}),
        ("ctx_col_predictive_coding", "Hierarchical Predictive Coding Superficial Error Column", {"mode": "feedback"}),
        ("ctx_col_gamma_ping_col", "Pyramidal-Interneuron Gamma Rhythm Cortical Column", {"mode": "canonical"}),
        ("ctx_col_beta_deep_layer", "Deep Layer 5/6 Beta Feedback Oscillation Column", {"mode": "agranular"}),
        ("ctx_col_s1_touch_gain", "Somatosensory L4-to-L2/3 Touch Amplification Column", {"mode": "barrel"}),
        ("ctx_col_motor_betz_l5b", "Motor Cortex Giant L5B Corticospinal Column", {"mode": "agranular"}),
        ("ctx_col_association_ppc", "Posterior Parietal Association Cortex Laminar Circuit", {"mode": "canonical"}),
        ("ctx_col_insular_laminar", "Insular Cortex Interoceptive Laminar Column", {"mode": "feedback"}),
        ("ctx_col_retrosplenial_col", "Retrosplenial Cortex Spatial Navigation Column", {"mode": "canonical"}),
        ("ctx_col_entorhinal_grid", "Medial Entorhinal Cortex Laminar Grid Module", {"mode": "granular"}),
        ("ctx_col_epileptic_disinhib", "Disinhibited Epileptiform Cortical Column Spread", {"mode": "barrel"}),
    ], g)); g += 1

    # 02. Hippocampal Trisynaptic Loop (25)
    items.extend(_mk_group("02_hippocampal_trisynaptic", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["hippocampus", "trisynaptic loop", "DG", "CA3", "CA1", "entorhinal"], ["UBERON:0002421", "GO:0007611"], [
        ("hipp_trisynaptic_canonical", "Canonical Hippocampal Trisynaptic Loop EC-DG-CA3-CA1", {"mode": "trisynaptic"}),
        ("hipp_perforant_path_ec_dg", "Entorhinal Perforant Path Projection to Dentate Gyrus", {"mode": "trisynaptic"}),
        ("hipp_mossy_fiber_dg_ca3", "Dentate Granule Mossy Fiber Pathway to CA3", {"mode": "trisynaptic"}),
        ("hipp_schaffer_ca3_ca1", "CA3 Schaffer Collateral Pathway to CA1 Pyramidal Layer", {"mode": "trisynaptic"}),
        ("hipp_ca3_autoassociative", "CA3 Recurrent Autoassociative Pattern Completion Loop", {"mode": "recurrent"}),
        ("hipp_dg_pattern_separation", "Dentate Gyrus Sparse Pattern Separation Microcircuit", {"mode": "trisynaptic"}),
        ("hipp_temporoammonic_direct", "Direct Temporoammonic EC Layer III to CA1 Pathway", {"mode": "temporoammonic"}),
        ("hipp_ca1_subiculum_out", "CA1 to Subiculum and Entorhinal Output Relay", {"mode": "trisynaptic"}),
        ("hipp_ca2_social_memory", "Hippocampal CA2 Social Memory Circuit Bridge", {"mode": "recurrent"}),
        ("hipp_sharp_wave_ripple", "CA3-CA1 Sharp-Wave Ripple Memory Replay Burst", {"mode": "replay"}),
        ("hipp_place_cell_sequence", "CA1 Place-Cell Sequential Trajectory Replay Loop", {"mode": "replay"}),
        ("hipp_theta_phase_precess", "Hippocampal Theta Phase Precession Circuit", {"mode": "replay"}),
        ("hipp_adult_neurogenesis_dg", "Dentate Subgranular Zone Adult Neurogenesis Integration", {"mode": "trisynaptic"}),
        ("hipp_hilar_mossy_cell", "Dentate Hilus Mossy Cell Feedback Circuit", {"mode": "recurrent"}),
        ("hipp_ca1_oriens_lacunosum", "CA1 O-LM Interneuron Distal Dendritic Gate", {"mode": "temporoammonic"}),
        ("hipp_dorsal_spatial_loop", "Dorsal Hippocampal Spatial Navigation Trisynaptic Loop", {"mode": "trisynaptic"}),
        ("hipp_ventral_affective", "Ventral Hippocampal Anxiety and Stress Circuit", {"mode": "temporoammonic"}),
        ("hipp_fornix_mammillary", "Hippocampal Subiculum-Fornix-Mammillary Projection", {"mode": "trisynaptic"}),
        ("hipp_time_cell_sequence", "CA1 Temporal Sequence Time-Cell Assembly Loop", {"mode": "replay"}),
        ("hipp_engram_consolidation", "Hippocampal-Neocortical Systems Memory Consolidation", {"mode": "replay"}),
        ("hipp_mossy_sprouting_tle", "Temporal Lobe Epilepsy Mossy Fiber Sprouting Loop", {"mode": "recurrent"}),
        ("hipp_ca1_vulnerable_isch", "Selective CA1 Pyramidal Ischemic Vulnerability Circuit", {"mode": "trisynaptic"}),
        ("hipp_alzheimer_ec_spread", "Entorhinal-to-CA1 Early Tauopathy Spread Circuit", {"mode": "temporoammonic"}),
        ("hipp_cholinergic_septal", "Medial Septum Cholinergic Theta Pace-Making Input", {"mode": "recurrent"}),
        ("hipp_grid_to_place_conv", "Entorhinal Grid-to-Hippocampal Place Cell Convergence", {"mode": "replay"}),
    ], g)); g += 1

    # 03. Basal Ganglia Direct & Indirect Pathways (25)
    items.extend(_mk_group("03_basal_ganglia_loop", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["basal ganglia", "striatum", "direct pathway", "indirect pathway", "dopamine"], ["UBERON:0010011", "GO:0007268"], [
        ("bg_direct_indirect_full", "Basal Ganglia Direct and Indirect Motor Loop", {"mode": "both"}),
        ("bg_direct_d1_go_pathway", "Striatal D1 Direct Go Movement Facilitation Pathway", {"mode": "direct"}),
        ("bg_indirect_d2_nogo", "Striatal D2 Indirect No-Go Movement Suppression Pathway", {"mode": "indirect"}),
        ("bg_hyperdirect_ctx_stn", "Cortico-Subthalamic Hyperdirect Fast Stop Pathway", {"mode": "hyperdirect"}),
        ("bg_snc_nigrostriatal_da", "Substantia Nigra Pars Compacta Nigrostriatal Dopamine Modulation", {"mode": "both"}),
        ("bg_parkinson_da_depletion", "Parkinsonian Nigrostriatal Dopamine Depletion Imbalance", {"mode": "parkinson"}),
        ("bg_huntington_d2_loss", "Huntington Indirect D2 Striatal MSN Degeneration Loop", {"mode": "indirect"}),
        ("bg_stn_dbs_modulation", "Subthalamic Nucleus Deep Brain Stimulation Circuit", {"mode": "hyperdirect"}),
        ("bg_gpi_pallidal_output", "Globus Pallidus Interna Tonic Thalamic Inhibition", {"mode": "direct"}),
        ("bg_gpe_arkypallidal_fb", "Globus Pallidus Externa Arkypallidal Striatal Feedback", {"mode": "indirect"}),
        ("bg_striosome_matrix", "Striatal Striosome-Matrix Compartmental Loop", {"mode": "both"}),
        ("bg_cholinergic_tan_pause", "Striatal Cholinergic Interneuron Reward Pause Circuit", {"mode": "both"}),
        ("bg_ventral_nacc_reward", "Ventral Striatum Nucleus Accumbens Reward Loop", {"mode": "direct"}),
        ("bg_vta_mesolimbic_da", "VTA Mesolimbic Dopamine Reward Prediction Loop", {"mode": "direct"}),
        ("bg_dorsolateral_habit", "Dorsolateral Striatal Habit Formation Motor Loop", {"mode": "both"}),
        ("bg_dorsomedial_goal", "Dorsomedial Striatal Goal-Directed Action Selection", {"mode": "direct"}),
        ("bg_oculomotor_snr_sc", "Substantia Nigra Pars Reticulata Oculomotor Saccade Gate", {"mode": "direct"}),
        ("bg_beta_oscillation_pd", "Pathological STN-GPe Beta Burst Oscillation Circuit", {"mode": "parkinson"}),
        ("bg_levodopa_dyskinesia", "Levodopa-Induced D1 Overactivation Dyskinesia Loop", {"mode": "direct"}),
        ("bg_hemiballismus_stn", "Subthalamic Lesion Hemiballismus Disinhibition Loop", {"mode": "hyperdirect"}),
        ("bg_prefrontal_associative", "Prefrontal-Caudate Associative Executive Loop", {"mode": "both"}),
        ("bg_orbitofrontal_limbic", "Orbitofrontal-Ventral Pallidal Value Circuit", {"mode": "indirect"}),
        ("bg_pedunculopontine_gait", "Basal Ganglia-Pedunculopontine Locomotor Gait Loop", {"mode": "parkinson"}),
        ("bg_thalamostriatal_pf", "Parafascicular Thalamostriatal Attention Interrupt Loop", {"mode": "hyperdirect"}),
        ("bg_dopamine_rpe_plasticity", "Dopamine Reward-Prediction-Error Corticostriatal Plasticity", {"mode": "both"}),
    ], g)); g += 1

    # 04. Cerebellar Purkinje-Granule-Climbing Fiber Triad (25)
    items.extend(_mk_group("04_cerebellar_microcircuit", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["cerebellum", "Purkinje", "granule cell", "climbing fiber", "parallel fiber"], ["UBERON:0002037", "CL:0000121"], [
        ("cb_canonical_triad", "Cerebellar Purkinje-Granule-Climbing Fiber Microcircuit", {"mode": "triad"}),
        ("cb_mossy_granule_relay", "Mossy Fiber Glomerulus to Granule Cell Relay", {"mode": "triad"}),
        ("cb_parallel_fiber_beam", "Granule T-Axon Parallel Fiber Beam Excitation", {"mode": "triad"}),
        ("cb_inferior_olive_cf", "Inferior Olive Climbing Fiber Complex Spike Error Input", {"mode": "triad"}),
        ("cb_pf_purkinje_ltd", "Parallel Fiber-Purkinje Motor Learning LTD Triad", {"mode": "triad"}),
        ("cb_purkinje_dcn_inhib", "Purkinje Cell Inhibitory Output to Deep Cerebellar Nuclei", {"mode": "triad"}),
        ("cb_basket_pinceau_inh", "Cerebellar Basket Cell Perisomatic Pinceau Inhibition", {"mode": "interneuron"}),
        ("cb_stellate_molecular_inh", "Molecular Layer Stellate Interneuron Feedforward Inhibition", {"mode": "interneuron"}),
        ("cb_golgi_granule_fb", "Golgi Interneuron Granule-Layer Feedback Inhibition", {"mode": "interneuron"}),
        ("cb_lugaro_serotonergic", "Cerebellar Lugaro Interneuron Neuromodulatory Loop", {"mode": "interneuron"}),
        ("cb_unipolar_brush_vestib", "Vestibulocerebellar Unipolar Brush Cell Amplifier", {"mode": "triad"}),
        ("cb_vor_adaptation_floc", "Vestibulo-Ocular Reflex Floccular Adaptation Microcircuit", {"mode": "triad"}),
        ("cb_eyeblink_conditioning", "Delay Eyeblink Conditioning Cerebellar Interpositus Circuit", {"mode": "triad"}),
        ("cb_saccade_vermis_adapt", "Oculomotor Vermis Saccade Gain Adaptation Triad", {"mode": "interneuron"}),
        ("cb_spinocerebellum_posture", "Spinocerebellar Somatotopic Posture Correction Circuit", {"mode": "triad"}),
        ("cb_cerebrocerebellum_plan", "Cerebrocerebellar Internal Forward Model Loop", {"mode": "triad"}),
        ("cb_olivocerebellar_loop", "Nucleo-Olivary Inhibitory Feedback Microzone Loop", {"mode": "interneuron"}),
        ("cb_zebrin_parasagittal", "Zebrin-II Parasagittal Cerebellar Microzone Module", {"mode": "triad"}),
        ("cb_bergmann_glia_wrap", "Bergmann Radial Glia Perisynaptic Cerebellar Triad", {"mode": "interneuron"}),
        ("cb_timing_prediction_ms", "Sub-Second Millisecond Interval Timing Cerebellar Circuit", {"mode": "triad"}),
        ("cb_simple_vs_complex_sp", "Purkinje Simple vs Climbing-Fiber Complex Spike Triad", {"mode": "triad"}),
        ("cb_ataxia_purkinje_loss", "Spinocerebellar Ataxia Purkinje Arbor Degeneration", {"mode": "interneuron"}),
        ("cb_essential_tremor_olive", "Olivocerebellar Rhythmic Tremor Pacemaker Circuit", {"mode": "triad"}),
        ("cb_cognitive_crus_loop", "Lateral Cerebellar Crus-Prefrontal Cognitive Microcircuit", {"mode": "interneuron"}),
        ("cb_granule_sparse_expand", "Granule-Layer High-Dimensional Sparse Expansion Coding", {"mode": "triad"}),
    ], g)); g += 1

    # 05. Thalamocortical Oscillator & Sensory Gating (25)
    items.extend(_mk_group("05_thalamocortical_oscillator", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["thalamocortical", "TRN", "sleep spindle", "sensory gating", "oscillation"], ["UBERON:0001897", "GO:0007268"], [
        ("tc_canonical_trn_loop", "Thalamocortical Relay and Reticular Nucleus Loop", {"mode": "spindle"}),
        ("tc_nrem_sleep_spindle", "NREM Stage 2 Sleep Spindle 12-15 Hz Pacemaker", {"mode": "spindle"}),
        ("tc_slow_wave_delta_n3", "Deep NREM Slow-Wave Delta Thalamocortical Oscillation", {"mode": "slow"}),
        ("tc_alpha_posterior_rhythm", "Occipital Alpha 8-12 Hz Thalamocortical Idling Loop", {"mode": "spindle"}),
        ("tc_tonic_awake_relay", "Awake Tonic-Mode High-Fidelity Sensory Relay", {"mode": "tonic"}),
        ("tc_burst_t_type_ca", "T-Type Calcium Channel Rebound Burst Thalamocortical Mode", {"mode": "spindle"}),
        ("tc_lgn_v1_visual_gate", "Lateral Geniculate Nucleus to V1 Visual Gating Loop", {"mode": "tonic"}),
        ("tc_mgb_a1_auditory_gate", "Medial Geniculate Body to A1 Auditory Gating Loop", {"mode": "tonic"}),
        ("tc_vpm_s1_whisker_relay", "VPM Somatosensory Thalamocortical Whisker Loop", {"mode": "tonic"}),
        ("tc_pulvinar_attention", "Pulvinar Higher-Order Cortico-Thalamo-Cortical Attention", {"mode": "spindle"}),
        ("tc_md_pfc_executive", "Mediodorsal Thalamus-Prefrontal Working Memory Loop", {"mode": "tonic"}),
        ("tc_trn_searchlight_gate", "Thalamic Reticular Nucleus Attentional Searchlight Gate", {"mode": "spindle"}),
        ("tc_absence_spike_wave", "Absence Epilepsy 3 Hz Spike-and-Wave Thalamocortical Loop", {"mode": "slow"}),
        ("tc_anesthesia_alpha_slow", "General Anesthesia Frontal Alpha-Slow Phase Coupling", {"mode": "slow"}),
        ("tc_k_complex_downstate", "Cortical K-Complex Up-Down State Thalamocortical Trigger", {"mode": "slow"}),
        ("tc_vl_motor_cerebellar", "Ventrolateral Thalamus Motor Cortex Relay Loop", {"mode": "tonic"}),
        ("tc_intralaminar_arousal", "Centromedian Intralaminar Thalamic Arousal Loop", {"mode": "tonic"}),
        ("tc_anterior_thal_papez", "Anterior Thalamic Nucleus Papez Memory Circuit", {"mode": "spindle"}),
        ("tc_matrix_calbindin_l1", "Matrix Calbindin Thalamic Diffuse Layer 1 Projection", {"mode": "spindle"}),
        ("tc_core_parvalbumin_l4", "Core Parvalbumin Thalamic Specific Layer 4 Projection", {"mode": "tonic"}),
        ("tc_spindle_ripple_couple", "Sleep Spindle-Hippocampal Ripple Memory Coupling", {"mode": "spindle"}),
        ("tc_schizophrenia_spindle", "Schizophrenia Reduced TRN Sleep Spindle Deficit", {"mode": "slow"}),
        ("tc_neuropathic_dysrhythmia", "Thalamocortical Dysrhythmia Chronic Pain Loop", {"mode": "slow"}),
        ("tc_rem_pgo_wave_loop", "REM Sleep Ponto-Geniculo-Occipital Wave Circuit", {"mode": "tonic"}),
        ("tc_sensory_filtering_ppi", "Prepulse Inhibition Thalamic Sensory Gating Circuit", {"mode": "spindle"}),
    ], g)); g += 1

    # 06. Circadian SCN Clock Circuits (25)
    items.extend(_mk_group("06_circadian_scn_circuit", "Cortical & Subcortical Microcircuits", "signaling-arrows",
        ["circadian", "SCN", "suprachiasmatic nucleus", "melatonin", "clock"], ["UBERON:0002034", "GO:0007623"], [
        ("scn_canonical_rht_clock", "Suprachiasmatic Nucleus Retinohypothalamic Clock Circuit", {"mode": "scn"}),
        ("scn_iprgc_melanopsin_in", "Melanopsin ipRGC Blue-Light Entrainment to SCN Core", {"mode": "scn"}),
        ("scn_vip_core_sync", "SCN Ventrolateral VIP Neuron Intercellular Synchronization", {"mode": "scn"}),
        ("scn_avp_shell_pacemaker", "SCN Dorsomedial AVP Shell Circadian Output Pacemaker", {"mode": "scn"}),
        ("scn_clock_bmal1_ttfl", "CLOCK-BMAL1 and PER-CRY Transcriptional Clock Loop", {"mode": "scn"}),
        ("scn_pineal_melatonin_arc", "SCN-PVN-SCG-Pineal Nocturnal Melatonin Pathway", {"mode": "melatonin"}),
        ("scn_phase_advance_dawn", "Dawn Light-Pulse Circadian Phase Advance Shift", {"mode": "scn"}),
        ("scn_phase_delay_dusk", "Evening Light-Pulse Circadian Phase Delay Shift", {"mode": "melatonin"}),
        ("scn_jet_lag_desync", "Transmeridian Jet-Lag Core-Shell SCN Desynchrony", {"mode": "melatonin"}),
        ("scn_free_running_tau", "Constant Darkness Free-Running Endogenous Tau Rhythm", {"mode": "scn"}),
        ("scn_vlpo_sleep_switch", "SCN-Subparaventricular-VLPO Sleep-Wake Flip-Flop", {"mode": "melatonin"}),
        ("scn_orexin_arousal_gate", "SCN-DMH-Lateral Hypothalamic Orexin Wakefulness Gate", {"mode": "scn"}),
        ("scn_cortisol_hpa_rhythm", "SCN-PVN Corticotropin Morning Awakening Cortisol Pulse", {"mode": "scn"}),
        ("scn_body_temp_rhythm", "SCN-MPOA Core Body Temperature Circadian Oscillator", {"mode": "melatonin"}),
        ("scn_feeding_entrained", "Metabolic Feeding-Entrained Peripheral Clock Coupling", {"mode": "melatonin"}),
        ("scn_seasonal_photoperiod", "Photoperiod Day-Length Encoding in SCN Phase Spread", {"mode": "scn"}),
        ("scn_astrocyte_gaba_clock", "SCN Astrocytic Nocturnal Glutamate Clock Sustainer", {"mode": "melatonin"}),
        ("scn_gaba_coupling_wave", "Bilateral SCN GABAergic Phase-Coupling Oscillator", {"mode": "scn"}),
        ("scn_per2_biolum_rhythm", "PER2 Circadian Reporter Sinusoidal Oscillation Trace", {"mode": "scn"}),
        ("scn_rev_erb_stabilizer", "REV-ERB and ROR Auxiliary Circadian Feedback Loop", {"mode": "melatonin"}),
        ("scn_shift_work_misalign", "Circadian Misalignment Central-Peripheral Phase Drift", {"mode": "melatonin"}),
        ("scn_aging_amplitude_loss", "Age-Related SCN Firing Amplitude Attenuation", {"mode": "melatonin"}),
        ("scn_blue_light_suppress", "Evening Short-Wavelength Melatonin Suppression Circuit", {"mode": "melatonin"}),
        ("scn_ultradian_harmonic", "Ultradian-Circadian Coupled Hypothalamic Rhythm", {"mode": "scn"}),
        ("scn_chronotherapy_window", "Circadian Chronotherapy Optimal Drug Timing Dial", {"mode": "scn"}),
    ], g)); g += 1

    # 07. Brain Connectome & Wiring Matrices (25)
    items.extend(_mk_group("07_connectome_wiring_matrix", "Connectomics & Neural Graphs", "signaling-arrows",
        ["connectome", "graph theory", "adjacency matrix", "rich club", "tractography"], ["EDAM:topic_3304", "GO:0007268"], [
        ("conn_circular_chord_whole", "Whole-Brain Structural Connectome Circular Chord Map", {"mode": "chord"}),
        ("conn_rich_club_hubs", "Cortical Rich-Club High-Degree Hub Subnetwork", {"mode": "chord"}),
        ("conn_default_mode_net", "Default Mode Network Functional Connectome Ring", {"mode": "chord"}),
        ("conn_salience_network", "Anterior Insula-dACC Salience Network Connectome", {"mode": "chord"}),
        ("conn_frontoparietal_ctrl", "Frontoparietal Executive Control Network Graph", {"mode": "chord"}),
        ("conn_dorsal_attention_net", "Dorsal Attention Network Interhemispheric Chord Map", {"mode": "chord"}),
        ("conn_somatomotor_homunc", "Somatomotor Bilateral Interhemispheric Connectome", {"mode": "chord"}),
        ("conn_visual_hierarchy_net", "Ventral and Dorsal Visual Stream Connectome Graph", {"mode": "chord"}),
        ("conn_limbic_affective_net", "Corticolimbic Amygdala-OFC Connectome Ring", {"mode": "chord"}),
        ("conn_small_world_topology", "Small-World High-Clustering Short-Path Brain Graph", {"mode": "chord"}),
        ("conn_callosal_commissure", "Interhemispheric Corpus Callosum Homotopic Chords", {"mode": "chord"}),
        ("conn_dti_tractography_ring", "Diffusion MRI Structural Tractography Connectogram", {"mode": "chord"}),
        ("conn_meg_phase_coherence", "MEG Functional Phase-Locking Connectome Ring", {"mode": "chord"}),
        ("conn_modular_adj_matrix", "Modular Cortical Connectome Adjacency Matrix", {"mode": "matrix"}),
        ("conn_resting_fmri_fc_mat", "Resting-State fMRI Functional Correlation Matrix", {"mode": "matrix"}),
        ("conn_em_synaptic_matrix", "Nanoscale EM Synaptic Connectivity Adjacency Matrix", {"mode": "matrix"}),
        ("conn_drosophila_hemibrain", "Insect Central-Complex Mesoscale Connectome Matrix", {"mode": "matrix"}),
        ("conn_celegans_wiring_mat", "Nematode Complete Chemical-Electrical Wiring Matrix", {"mode": "matrix"}),
        ("conn_mouse_mesoscale_mat", "Mouse Viral-Tracing Mesoscale Projection Matrix", {"mode": "matrix"}),
        ("conn_effective_granger_mat", "Directed Effective Connectivity Causality Matrix", {"mode": "matrix"}),
        ("conn_structural_func_coup", "Structure-Function Connectome Coupling Matrix", {"mode": "matrix"}),
        ("conn_hub_lesion_disconn", "Focal Hub Stroke Diaschisis Disconnectome Matrix", {"mode": "matrix"}),
        ("conn_alzheimer_epicenter", "Neurodegenerative Epicenter Network Spread Matrix", {"mode": "matrix"}),
        ("conn_developmental_pruning", "Adolescent Connectome Modularity Segregation Matrix", {"mode": "matrix"}),
        ("conn_dynamic_fc_states", "Time-Varying Dynamic Functional Connectome Matrix", {"mode": "matrix"}),
    ], g)); g += 1

    # 08. Retinal & Olfactory Sensory Microcircuits (25)
    items.extend(_mk_group("08_sensory_microcircuit", "Cortical & Subcortical Microcircuits", "animals-anatomy",
        ["retina", "olfactory bulb", "sensory circuit", "photoreceptor", "glomerulus"], ["UBERON:0000966", "UBERON:0002264"], [
        ("sens_retina_vertical_path", "Retinal Photoreceptor-Bipolar-Ganglion Vertical Circuit", {"mode": "retina"}),
        ("sens_retina_center_surr", "Retinal Horizontal-Cell Center-Surround Receptive Field", {"mode": "retina"}),
        ("sens_retina_on_off_bipol", "Retinal ON and OFF Cone Bipolar Parallel Channels", {"mode": "retina"}),
        ("sens_retina_rod_a2_path", "Scotopic Rod-Bipolar-AII Amacrine Night-Vision Circuit", {"mode": "retina"}),
        ("sens_retina_dir_selective", "Starburst Amacrine Direction-Selective Ganglion Circuit", {"mode": "retina"}),
        ("sens_retina_foveal_midget", "Foveal Midget Cone-to-Ganglion Private-Line Circuit", {"mode": "retina"}),
        ("sens_retina_color_opponent", "Trichromatic Red-Green Color-Opponent Retinal Circuit", {"mode": "retina"}),
        ("sens_retina_iprgc_nonimg", "Intrinsically Photosensitive RGC Non-Image Circuit", {"mode": "retina"}),
        ("sens_retina_dark_adapt", "Dopaminergic Amacrine Light-Dark Adaptation Circuit", {"mode": "retina"}),
        ("sens_retina_muller_glia", "Retinal Muller Radial Glia Optical Light-Guide Column", {"mode": "retina"}),
        ("sens_retina_rpe_photorecep", "RPE-Photoreceptor Outer Segment Visual Cycle Layer", {"mode": "retina"}),
        ("sens_retina_erg_layers", "Retinal Laminar Circuit Underlying Electroretinogram", {"mode": "retina"}),
        ("sens_retina_glaucoma_rgc", "Glaucomatous Retinal Ganglion Axon Degeneration", {"mode": "retina"}),
        ("sens_olf_glomerular_canon", "Olfactory Bulb OSN-Glomerulus-Mitral Cell Microcircuit", {"mode": "olfactory"}),
        ("sens_olf_combinatorial_or", "Combinatorial Odorant Receptor Glomerular Convergence", {"mode": "olfactory"}),
        ("sens_olf_mitral_granule", "Mitral-Granule Dendrodendritic Reciprocal Inhibition", {"mode": "olfactory"}),
        ("sens_olf_periglomerular", "Periglomerular Interneuron Contrast-Enhancement Gate", {"mode": "olfactory"}),
        ("sens_olf_tufted_fast_path", "Tufted Cell Early Sniff-Phase Odor Coding Circuit", {"mode": "olfactory"}),
        ("sens_olf_piriform_lot", "Lateral Olfactory Tract Projection to Piriform Cortex", {"mode": "olfactory"}),
        ("sens_olf_vomeronasal_aob", "Accessory Olfactory Bulb Pheromone Glomerular Circuit", {"mode": "olfactory"}),
        ("sens_olf_sniff_gamma_osc", "Respiration-Locked Olfactory Bulb Gamma Oscillation", {"mode": "olfactory"}),
        ("sens_olf_centrifugal_fb", "Piriform-to-Granule Cell Centrifugal Feedback Circuit", {"mode": "olfactory"}),
        ("sens_olf_cribriform_axon", "Olfactory Sensory Axon Crossing Cribriform Plate", {"mode": "olfactory"}),
        ("sens_olf_adult_rms_mig", "Rostral Migratory Stream Olfactory Interneuron Renewal", {"mode": "olfactory"}),
        ("sens_olf_anosmia_epith", "Olfactory Epithelium Sustentacular-OSN Barrier Circuit", {"mode": "olfactory"}),
    ], g)); g += 1

    # 09. Pyramidal Neuron Morphologies (25)
    items.extend(_mk_group("09_pyramidal_neuron", "Neuron Morphologies & Compartments", "cells-immune",
        ["pyramidal neuron", "apical dendrite", "basal dendrite", "AIS", "soma"], ["CL:0000598", "GO:0030424"], [
        ("pyr_l5_thick_tufted", "Layer 5 Thick-Tufted Cortical Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_l23_superficial", "Layer 2/3 Superficial Corticocortical Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_l5_slender_it", "Layer 5A Slender-Tufted Intratelencephalic Pyramidal Cell", {"mode": "L23"}),
        ("pyr_l6_corticothalamic", "Layer 6 Short-Apical Corticothalamic Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_hipp_ca1_canonical", "Hippocampal CA1 Pyramidal Neuron with Radiatum Arbor", {"mode": "CA1"}),
        ("pyr_hipp_ca3_thorny", "Hippocampal CA3 Pyramidal Cell with Thorny Excrescences", {"mode": "CA1"}),
        ("pyr_betz_giant_motor", "Primary Motor Cortex Giant Betz Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_subiculum_bursting", "Subicular Intrinsically Bursting Pyramidal Neuron", {"mode": "CA1"}),
        ("pyr_piriform_semilunar", "Piriform Cortex Deep Pyramidal Olfactory Neuron", {"mode": "L23"}),
        ("pyr_amygdala_bla_prin", "Basolateral Amygdala Principal Pyramidal-Like Neuron", {"mode": "L23"}),
        ("pyr_pfc_spinous_human", "Human Prefrontal Highly Spinous L3 Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_apical_ca_spike", "Layer 5 Apical Nexus Dendritic Calcium-Spike Zone", {"mode": "L5_tufted"}),
        ("pyr_backprop_bap", "Somatic-to-Apical Backpropagating Action Potential Neuron", {"mode": "L5_tufted"}),
        ("pyr_nmda_basal_spike", "Basal Dendrite Clustered NMDA-Spike Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_inverted_l6_morph", "Layer 6 Inverted-Apical Cortical Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_star_pyramidal_l4", "Layer 4 Star-Pyramidal Thalamorecipient Neuron", {"mode": "L23"}),
        ("pyr_l2_fan_entorhinal", "Entorhinal Cortex Layer II Pyramidal-Island Neuron", {"mode": "CA1"}),
        ("pyr_ais_plasticity_shift", "Activity-Dependent AIS-Shifted Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_corticospinal_long", "Long-Range Corticospinal Tract Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_callosal_commissural", "Interhemispheric Callosal-Projecting Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_corticostriatal_l5", "Corticostriatal Bifurcating-Axon Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_retinal_v1_simple", "Visual Cortex V1 Orientation-Tuned Pyramidal Cell", {"mode": "L23"}),
        ("pyr_dystrophic_pruned", "Stress-Induced Apical-Retracted Pyramidal Neuron", {"mode": "L23"}),
        ("pyr_human_hcn_dendrite", "Human Supragranular HCN-Rich Pyramidal Neuron", {"mode": "L5_tufted"}),
        ("pyr_engram_fos_active", "Fos-Tagged Memory Engram CA1 Pyramidal Neuron", {"mode": "CA1"}),
    ], g)); g += 1

    # 10. Specialized Interneuron & Cortical Subtypes (25)
    items.extend(_mk_group("10_interneuron_subtypes", "Neuron Morphologies & Compartments", "cells-immune",
        ["interneuron", "stellate", "chandelier", "basket cell", "Martinotti", "GABAergic"], ["CL:0000099", "CL:0000617"], [
        ("int_spiny_stellate_l4", "Layer 4 Excitatory Spiny Stellate Neuron", {"subtype": "stellate"}),
        ("int_aspiny_stellate_mol", "Cerebellar Aspiny Molecular-Layer Stellate Interneuron", {"subtype": "stellate"}),
        ("int_entorhinal_stellate", "Medial Entorhinal Layer II Grid Stellate Cell", {"subtype": "stellate"}),
        ("int_reticular_multipolar", "Brainstem Reticular Multipolar Relay Neuron", {"subtype": "stellate"}),
        ("int_striatal_msn_star", "Striatal Medium Spiny Projection Neuron Morphology", {"subtype": "stellate"}),
        ("int_chandelier_axoaxonic", "Chandelier Axo-Axonic Interneuron with AIS Cartridges", {"subtype": "chandelier"}),
        ("int_chandelier_pfc_pv", "Prefrontal Parvalbumin Chandelier Candlestick Interneuron", {"subtype": "chandelier"}),
        ("int_chandelier_hipp_ca1", "Hippocampal CA1 Axo-Axonic Chandelier Interneuron", {"subtype": "chandelier"}),
        ("int_chandelier_amygdala", "Basolateral Amygdala Chandelier AIS-Targeting Cell", {"subtype": "chandelier"}),
        ("int_chandelier_schiz_alt", "Altered Chandelier Cartridge Density Cortical Cell", {"subtype": "chandelier"}),
        ("int_pv_large_basket", "Fast-Spiking Parvalbumin Large Basket Interneuron", {"subtype": "basket"}),
        ("int_cck_regular_basket", "CCK Cannabinoid-Sensitive Regular-Spiking Basket Cell", {"subtype": "basket"}),
        ("int_nest_basket_l23", "Superficial Layer 2/3 Perisomatic Nest Basket Cell", {"subtype": "basket"}),
        ("int_small_basket_local", "Intralaminar Small Basket Perisomatic Interneuron", {"subtype": "basket"}),
        ("int_cerebellar_basket", "Cerebellar Basket Interneuron Embracing Purkinje Somas", {"subtype": "basket"}),
        ("int_sst_martinotti_l5", "Somatostatin Layer 5 Ascending Martinotti Interneuron", {"subtype": "martinotti"}),
        ("int_sst_martinotti_l23", "Layer 2/3 Fanning-Axon Martinotti Interneuron", {"subtype": "martinotti"}),
        ("int_hipp_olm_cell", "Hippocampal Oriens-Lacunosum Moleculare Interneuron", {"subtype": "martinotti"}),
        ("int_l1_neurogliaform", "Layer 1 Volume-Transmission Neurogliaform Interneuron", {"subtype": "martinotti"}),
        ("int_rosehip_human_l1", "Human Layer 1 Rosehip Inhibitory Interneuron", {"subtype": "martinotti"}),
        ("int_vip_bipolar_disinh", "VIP Vertical Bipolar Disinhibitory Interneuron", {"subtype": "bipolar"}),
        ("int_double_bouquet_vert", "Cortical Double-Bouquet Horsetail Interneuron", {"subtype": "bipolar"}),
        ("int_bitufted_calretinin", "Calretinin Bitufted Translaminar Interneuron", {"subtype": "bipolar"}),
        ("int_von_economo_spindle", "Anterior Insula von Economo Spindle Neuron", {"subtype": "bipolar"}),
        ("int_cajal_retzius_l1", "Developmental Layer 1 Reelin Cajal-Retzius Neuron", {"subtype": "bipolar"}),
    ], g)); g += 1

    # 11. Purkinje Arbor Morphology (25)
    items.extend(_mk_group("11_purkinje_arbor", "Neuron Morphologies & Compartments", "cells-immune",
        ["Purkinje cell", "dendritic arbor", "cerebellum", "spiny branchlets"], ["CL:0000121", "UBERON:0002037"], [
        ("purk_canonical_planar", "Canonical Cerebellar Purkinje Cell Planar Dendritic Fan", {"mode": "planar"}),
        ("purk_dichotomous_tree", "Purkinje Dichotomous Primary-to-Quaternary Arbor", {"mode": "planar"}),
        ("purk_climbing_wrapped", "Purkinje Cell Proximal Trunk Wrapped by Climbing Fiber", {"mode": "climbing"}),
        ("purk_sagittal_pf_pierce", "Purkinje Planar Fan Pierced by Orthogonal Parallel Fibers", {"mode": "sagittal_pf"}),
        ("purk_zebrin_pos_slow", "Zebrin-Positive Aldolase-C Purkinje Cell Morphology", {"mode": "planar"}),
        ("purk_zebrin_neg_fast", "Zebrin-Negative High-Firing Purkinje Cell Morphology", {"mode": "sagittal_pf"}),
        ("purk_recurrent_collat", "Purkinje Cell with Infraganlionic Recurrent Axon Collateral", {"mode": "planar"}),
        ("purk_multi_primary_trunk", "Human Multi-Trunk Broad-Canopy Purkinje Cell", {"mode": "planar"}),
        ("purk_mglur1_spine_canopy", "mGluR1-Enriched Distal Spiny Branchlet Purkinje Arbor", {"mode": "sagittal_pf"}),
        ("purk_cav21_dendritic", "P/Q-Type Calcium-Channel Active Purkinje Dendrite", {"mode": "climbing"}),
        ("purk_pinceau_ais_collar", "Purkinje Axon Initial Segment with Basket Pinceau", {"mode": "climbing"}),
        ("purk_dev_p7_perisomatic", "Postnatal Remodeling Purkinje Dendritic Outgrowth", {"mode": "planar"}),
        ("purk_cf_monoinnervation", "Post-Pruning Monoinnervated Climbing-Fiber Purkinje Cell", {"mode": "climbing"}),
        ("purk_sca1_atrophic_arbor", "Spinocerebellar Ataxia Pruned Purkinje Dendritic Arbor", {"mode": "planar"}),
        ("purk_torpedo_axon_swell", "Purkinje Axonal Torpedo Swelling Neuropathology", {"mode": "climbing"}),
        ("purk_calbindin_d28k", "Calbindin-D28k Calcium-Buffered Purkinje Neuron", {"mode": "sagittal_pf"}),
        ("purk_pacemaker_nav16", "Resurgent-Sodium Autonomous Pacemaker Purkinje Cell", {"mode": "planar"}),
        ("purk_bistable_up_down", "Bistable Up-Down State Firing Purkinje Neuron", {"mode": "sagittal_pf"}),
        ("purk_ip3r1_er_spine", "IP3-Receptor Rich Smooth-ER Purkinje Arbor", {"mode": "planar"}),
        ("purk_vermis_axial_motor", "Cerebellar Vermis Axial-Posture Purkinje Neuron", {"mode": "climbing"}),
        ("purk_hemisphere_dexterity", "Lateral Cerebellar Fine-Motor Purkinje Neuron", {"mode": "sagittal_pf"}),
        ("purk_flocculus_gaze", "Floccular Gaze-Stabilization Purkinje Cell", {"mode": "climbing"}),
        ("purk_bergmann_ensheathed", "Bergmann Glia-Ensheathed Purkinje Spiny Arbor", {"mode": "sagittal_pf"}),
        ("purk_synaptic_ltd_zone", "Purkinje Proximal-Distal Coincidence Detection Arbor", {"mode": "climbing"}),
        ("purk_transplanted_ipsc", "iPSC-Derived Differentiated Cerebellar Purkinje Neuron", {"mode": "planar"}),
    ], g)); g += 1

    # 12. Dendritic Spine Subtypes (25)
    items.extend(_mk_group("12_dendritic_spines", "Synapses, Spines & Plasticity", "cells-immune",
        ["dendritic spine", "mushroom spine", "thin spine", "stubby spine", "filopodia", "PSD"], ["GO:0043197", "GO:0014069"], [
        ("spine_taxonomy_quartet", "Dendritic Spine Morphological Taxonomy Quartet", {"mode": "all_subtypes"}),
        ("spine_mushroom_memory", "Mature Mushroom Memory Spine with Wide PSD Cap", {"mode": "mushroom_focus"}),
        ("spine_thin_learning", "Plastic Thin Learning Spine with Narrow Neck", {"mode": "all_subtypes"}),
        ("spine_stubby_immature", "Neckless Stubby Developmental Dendritic Spine", {"mode": "all_subtypes"}),
        ("spine_filopodia_explore", "Exploratory Actin-Driven Dendritic Filopodia", {"mode": "immature_filopodia"}),
        ("spine_branched_bifurc", "Branched Multi-Headed Perforated Dendritic Spine", {"mode": "branched_cup"}),
        ("spine_perforated_psd", "Large Mushroom Spine with Perforated PSD Architecture", {"mode": "mushroom_focus"}),
        ("spine_actin_arp23_mesh", "Arp2/3 Branched F-Actin Spine Head Cytoskeleton", {"mode": "mushroom_focus"}),
        ("spine_neck_resistance", "High-Resistance Constricted Spine Neck Compartmentalization", {"mode": "all_subtypes"}),
        ("spine_apparatus_ser", "Spine Apparatus Smooth-ER Calcium Store Organelle", {"mode": "mushroom_focus"}),
        ("spine_polyribosome_local", "Local mRNA Translation Polyribosome at Spine Base", {"mode": "all_subtypes"}),
        ("spine_ltp_structural_grow", "Structural LTP Spine Head Enlargement Remodeling", {"mode": "mushroom_focus"}),
        ("spine_ltd_shrinkage", "Activity-Dependent LTD Spine Head Shrinkage", {"mode": "immature_filopodia"}),
        ("spine_fragile_x_filopodia", "Fragile-X Syndrome Hyperdense Immature Filopodia", {"mode": "immature_filopodia"}),
        ("spine_alzheimer_loss", "Synaptotoxic Oligomer-Induced Dendritic Spine Loss", {"mode": "immature_filopodia"}),
        ("spine_autism_pruning_def", "Impaired Developmental Spine Pruning Hyperconnectivity", {"mode": "branched_cup"}),
        ("spine_schiz_l3_reduction", "Prefrontal Layer 3 Dendritic Spine Density Reduction", {"mode": "all_subtypes"}),
        ("spine_cofilin_remodeling", "Cofilin-Severed Dynamic Actin Spine Remodeling", {"mode": "all_subtypes"}),
        ("spine_rac1_head_expand", "Rac1-PAK Signaling Mushroom Spine Expansion", {"mode": "mushroom_focus"}),
        ("spine_rhoa_retraction", "RhoA-ROCK Actomyosin Spine Neck Contraction", {"mode": "immature_filopodia"}),
        ("spine_psd95_nanocolumn", "Trans-Synaptic PSD-95 Nanocolumn Aligned Spine", {"mode": "mushroom_focus"}),
        ("spine_inhibitory_shaft", "Dual Excitatory-Inhibitory Innervated Dendritic Spine", {"mode": "branched_cup"}),
        ("spine_clustered_plasticity", "Clustered Cooperative Neighboring Spine Potentiation", {"mode": "branched_cup"}),
        ("spine_2p_glutamate_uncage", "Two-Photon Glutamate Uncaging Single-Spine Growth", {"mode": "mushroom_focus"}),
        ("spine_extracellular_pnn", "Perineuronal Net Stabilized Mature Dendritic Spines", {"mode": "branched_cup"}),
    ], g)); g += 1

    # 13. LTP/LTD Receptor Trafficking (uses lipid_bilayer!) (25)
    items.extend(_mk_group("13_ltp_ltd_trafficking", "Synapses, Spines & Plasticity", "receptors-membranes",
        ["LTP", "LTD", "AMPA receptor", "NMDA receptor", "trafficking", "lipid bilayer"], ["GO:0060291", "GO:0048167"], [
        ("plast_ltp_ampa_insertion", "Early-LTP GluA1 AMPA Receptor Exocytic Insertion", {"mode": "ltp"}),
        ("plast_ltd_ampa_endocyto", "Low-Frequency LTD Clathrin AMPA Receptor Endocytosis", {"mode": "ltd"}),
        ("plast_nmda_mg_unblock", "Depolarization-Induced NMDA Receptor Mg2+ Unblocking", {"mode": "ltp"}),
        ("plast_camkii_autophos", "CaMKII Thr286 Autophosphorylation Synaptic Tagging", {"mode": "ltp"}),
        ("plast_stargazin_psd95", "TARP Stargazin Trapping of Lateral Diffusing AMPAR", {"mode": "ltp"}),
        ("plast_calcineurin_ltd", "Calcineurin PP2B Phosphatase Activation in LTD", {"mode": "ltd"}),
        ("plast_silent_synapse_unsil", "NMDAR-Only Silent Synapse Unsilencing via AMPAR", {"mode": "ltp"}),
        ("plast_cp_ampar_glua2less", "Calcium-Permeable GluA2-Lacking AMPAR Transient Insertion", {"mode": "ltp"}),
        ("plast_late_ltp_creb_pkzm", "Late-Phase LTP Protein-Synthesis Receptor Stabilization", {"mode": "ltp"}),
        ("plast_mglur_ltd_arc", "mGluR1/5-Arc Mediated Rapid AMPA Receptor Internalization", {"mode": "ltd"}),
        ("plast_homeostatic_upscale", "Homeostatic Synaptic Upscaling Under Activity Blockade", {"mode": "ltp"}),
        ("plast_homeostatic_downsc", "Homeostatic Synaptic Downscaling During Sleep", {"mode": "ltd"}),
        ("plast_stdp_pre_before_post", "Spike-Timing-Dependent Plasticity Pre-Before-Post LTP", {"mode": "ltp"}),
        ("plast_stdp_post_before_pre", "Spike-Timing-Dependent Plasticity Post-Before-Pre LTD", {"mode": "ltd"}),
        ("plast_recycling_endosome", "Rab11 Recycling Endosome AMPAR Reserve Exocytosis", {"mode": "ltp"}),
        ("plast_glun2b_to_glun2a", "Developmental GluN2B-to-GluN2A NMDAR Subunit Switch", {"mode": "balanced"}),
        ("plast_bdnf_trkb_potentiate", "BDNF-TrkB Synaptic Potentiation Receptor Delivery", {"mode": "ltp"}),
        ("plast_pka_glua1_s845", "PKA GluA1 Ser845 Phosphorylation Perisynaptic Priming", {"mode": "ltp"}),
        ("plast_pick1_glua2_intern", "PICK1-BAR Domain GluA2 Endocytic Trafficking in LTD", {"mode": "ltd"}),
        ("plast_shank_homer_scaffold", "PSD-95-Shank-Homer Postsynaptic Scaffold Remodeling", {"mode": "balanced"}),
        ("plast_metaplasticity_bcm", "BCM Sliding-Threshold Metaplasticity Receptor Balance", {"mode": "balanced"}),
        ("plast_retrograde_ecb_ltd", "Endocannabinoid CB1 Retrograde Presynaptic LTD", {"mode": "ltd"}),
        ("plast_ketamine_ampar_syn", "Rapid Antidepressant mTOR-Driven AMPAR Synaptogenesis", {"mode": "ltp"}),
        ("plast_abeta_ampar_loss", "Amyloid-Beta Oligomer Induced AMPAR Surface Depletion", {"mode": "ltd"}),
        ("plast_neuroligin_transsyn", "Neurexin-Neuroligin Trans-Synaptic Nanocolumn Alignment", {"mode": "balanced"}),
    ], g)); g += 1

    # 14. Axon Hillock, AIS & Axonal Transport (25)
    items.extend(_mk_group("14_axon_hillock_transport", "Neuron Morphologies & Compartments", "organelles",
        ["axon", "AIS", "kinesin", "dynein", "microtubule", "axonal transport"], ["GO:0008088", "GO:0043194"], [
        ("ax_bidir_kinesin_dynein", "Bidirectional Axonal Microtubule Kinesin-Dynein Transport", {"mode": "transport"}),
        ("ax_kinesin1_anterograde", "Kinesin-1 Anterograde Fast Synaptic Vesicle Transport", {"mode": "transport"}),
        ("ax_kinesin3_kif1a_svp", "KIF1A Anterograde Synaptic Vesicle Precursor Motor", {"mode": "transport"}),
        ("ax_dynein_dynactin_retro", "Cytoplasmic Dynein-Dynactin Retrograde Signaling Cargo", {"mode": "transport"}),
        ("ax_mito_miro_milton", "Miro-Milton Calcium-Gated Axonal Mitochondrial Docking", {"mode": "transport"}),
        ("ax_ngf_trka_endosome", "Retrograde NGF-TrkA Signaling Endosome Transport", {"mode": "transport"}),
        ("ax_autophagosome_retro", "Distal-to-Soma Axonal Autophagosome Maturation Traffic", {"mode": "transport"}),
        ("ax_slow_comp_a_neurofil", "Slow Axonal Transport Component-A Neurofilament Flow", {"mode": "transport"}),
        ("ax_mrna_granule_zip", "Axonal RNA-Binding Protein Ribonucleoprotein Granule", {"mode": "transport"}),
        ("ax_tau_mt_stabilization", "Microtubule-Associated Tau Spacing and Kinesin Obstacle", {"mode": "transport"}),
        ("ax_spastin_mt_severing", "Spastin Microtubule Severing at Axonal Branch Point", {"mode": "transport"}),
        ("ax_charcot_marie_traffic", "Peripheral Neuropathy Impaired Axonal Transport Block", {"mode": "transport"}),
        ("ax_rabies_retro_hijack", "Viral Retrograde Dynein Axonal Transport Hijacking", {"mode": "transport"}),
        ("ax_ais_ankyrin_g_nav", "Axon Initial Segment Ankyrin-G and Nav1.6 Clustering", {"mode": "ais"}),
        ("ax_ais_periodic_spectrin", "Periodic 190-nm Actin-BetaIV-Spectrin AIS Lattice", {"mode": "ais"}),
        ("ax_ais_diffusion_barrier", "AIS Membrane-Cytoskeleton Polarity Diffusion Barrier", {"mode": "ais"}),
        ("ax_ais_kv7_m_current", "AIS KCNQ2/3 Kv7 M-Current Spike-Threshold Brake", {"mode": "ais"}),
        ("ax_ais_trim46_fascicle", "TRIM46 Parallel Microtubule Fascicle Bundling in AIS", {"mode": "ais"}),
        ("ax_ais_chandelier_gaba", "AIS GABAergic Chandelier Synaptic Brake Zone", {"mode": "ais"}),
        ("ax_ais_ap_initiation_site", "Distal AIS Lowest-Threshold Action Potential Initiation", {"mode": "ais"}),
        ("ax_ais_activity_shortening", "Chronic Depolarization Homeostatic AIS Shortening", {"mode": "ais"}),
        ("ax_ais_neurofascin186", "Neurofascin-186 Extracellular Matrix Anchor at AIS", {"mode": "ais"}),
        ("ax_ais_cisternal_organelle", "AIS Spine-Like Calcium-Storing Cisternal Organelle", {"mode": "ais"}),
        ("ax_ais_calpain_injury", "Ischemic Calpain Proteolysis of AIS Ankyrin-G", {"mode": "ais"}),
        ("ax_growth_cone_mt_pioneer", "Axonal Growth Cone Pioneer Microtubule Extension", {"mode": "transport"}),
    ], g)); g += 1

    # 15. Tripartite Synapse (uses lipid_bilayer!) (25)
    items.extend(_mk_group("15_tripartite_synapse", "Synapses, Spines & Plasticity", "receptors-membranes",
        ["tripartite synapse", "presynaptic bouton", "PSD", "astrocyte endfoot", "lipid bilayer"], ["GO:0045202", "GO:0098978"], [
        ("syn_tripartite_canonical", "Canonical Glutamatergic Tripartite Chemical Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_eaat2_clr", "Astrocytic EAAT2 Glutamate Clearance Tripartite Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_d_serine", "Astrocytic D-Serine NMDAR Co-Agonist Gliotransmission", {"mode": "gliotransmission"}),
        ("syn_tripartite_atp_adeno", "Astrocytic ATP-to-Adenosine Presynaptic A1 Modulation", {"mode": "gliotransmission"}),
        ("syn_tripartite_glu_gln", "Astrocyte-Neuron Glutamate-Glutamine Metabolic Cycle", {"mode": "glutamatergic"}),
        ("syn_tripartite_gaba_gat3", "GABAergic Tripartite Synapse with Astrocytic GAT-3", {"mode": "glutamatergic"}),
        ("syn_tripartite_ca_wave", "mGluR5-Triggered Perisynaptic Astrocytic Ca2+ Microdomain", {"mode": "gliotransmission"}),
        ("syn_tripartite_k_buffering", "Kir4.1 Perisynaptic Potassium Spatial Buffering Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_thrombospon", "Astrocytic Thrombospondin Synaptogenesis Tripartite Unit", {"mode": "gliotransmission"}),
        ("syn_tripartite_hevin_sparc", "Hevin-SPARC Trans-Synaptic Bridge Stabilization", {"mode": "glutamatergic"}),
        ("syn_tripartite_spillover", "Extrasynaptic Glutamate Spillover Crosstalk Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_cholinergic", "Cholinergic Neuromodulatory Tripartite Synapse", {"mode": "gliotransmission"}),
        ("syn_tripartite_dopamine", "Dopaminergic Modulatory Striatal Tripartite Synapse", {"mode": "gliotransmission"}),
        ("syn_tripartite_serotonin", "Serotonergic SERT-Regulated Tripartite Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_glycine", "Brainstem Glycinergic Inhibitory Tripartite Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_endocannab", "Endocannabinoid CB1 Astrocyte-Mediated Potentiation", {"mode": "gliotransmission"}),
        ("syn_tripartite_tnfa_scale", "Glial TNF-Alpha Synaptic Scaling Tripartite Synapse", {"mode": "gliotransmission"}),
        ("syn_tripartite_excitotox", "EAAT2 Failure Glutamate Excitotoxicity Tripartite Synapse", {"mode": "glutamatergic"}),
        ("syn_tripartite_mertk_prune", "Astrocytic MEGF10-MERTK Synapse Remodeling Unit", {"mode": "gliotransmission"}),
        ("syn_tripartite_lactate_sh", "Perisynaptic Astrocyte-to-Bouton Lactate Supply", {"mode": "glutamatergic"}),
        ("syn_tripartite_bdnf_recyc", "Astrocytic Pro-BDNF Uptake and Recycling Synapse", {"mode": "gliotransmission"}),
        ("syn_tripartite_retinal_rib", "Retinal Ribbon-Style Perisynaptic Glial Complex", {"mode": "glutamatergic"}),
        ("syn_tripartite_cleft_ecm", "Brevican-Tenascin Synaptic Cleft ECM Tripartite Unit", {"mode": "glutamatergic"}),
        ("syn_tripartite_sleep_retr", "Sleep-Wake Dynamic Astrocyte Leaflet Coverage Synapse", {"mode": "gliotransmission"}),
        ("syn_tripartite_opioid_mod", "Mu-Opioid Presynaptic Inhibition Tripartite Synapse", {"mode": "glutamatergic"}),
    ], g)); g += 1

    # 16. Presynaptic SNARE Complex & Vesicle Exocytosis (uses lipid_bilayer!) (25)
    items.extend(_mk_group("16_vesicle_snare_exocytosis", "Synapses, Spines & Plasticity", "receptors-membranes",
        ["SNARE", "synaptic vesicle", "exocytosis", "synaptotagmin", "lipid bilayer"], ["GO:0016079", "GO:0031201"], [
        ("ves_snare_zippered_prime", "Primed Trans-SNARE Four-Helix Vesicle Exocytosis", {"mode": "zippered"}),
        ("ves_docked_munc18_munc13", "Munc18-Munc13 Active-Zone Synaptic Vesicle Docking", {"mode": "docked"}),
        ("ves_ca_triggered_fusion", "Synaptotagmin-1 Ca2+-Triggered Fusion Pore Opening", {"mode": "fusion_pore"}),
        ("ves_complexin_clamp", "Complexin Superclamp Arrested Pre-Fusion SNARE", {"mode": "zippered"}),
        ("ves_full_collapse_exo", "Full-Collapse Synaptic Vesicle Neurotransmitter Release", {"mode": "fusion_pore"}),
        ("ves_kiss_and_run_pore", "Transient Kiss-and-Run Fusion Pore Recycling", {"mode": "fusion_pore"}),
        ("ves_vgcc_nanodomain", "Cav2.1/2.2 RIM-Tethered Ca2+ Nanodomain Coupling", {"mode": "zippered"}),
        ("ves_nsf_snap_disassembly", "NSF-AlphaSNAP ATP-Driven Cis-SNARE Disassembly", {"mode": "docked"}),
        ("ves_clathrin_dynamin_endo", "Clathrin-AP2-Dynamin Slow Vesicle Endocytosis", {"mode": "docked"}),
        ("ves_ultrafast_endocytosis", "Sub-100ms Actin-Driven Ultrafast Vesicle Endocytosis", {"mode": "fusion_pore"}),
        ("ves_activity_bulk_endo", "High-Frequency Activity-Dependent Bulk Endocytosis", {"mode": "docked"}),
        ("ves_v_atpase_vglut_fill", "V-ATPase Proton Gradient VGLUT Vesicle Refilling", {"mode": "docked"}),
        ("ves_vgat_gaba_loading", "VGAT Inhibitory GABA Synaptic Vesicle Loading", {"mode": "docked"}),
        ("ves_vmat2_monoamine", "VMAT2 Dopamine and Serotonin Vesicular Loading", {"mode": "docked"}),
        ("ves_synapsin_reserve_pool", "Synapsin Phase-Separated Reserve Vesicle Cluster", {"mode": "docked"}),
        ("ves_rab3_rim_tethering", "Rab3A-RIM1 Active Zone Scaffold Vesicle Tethering", {"mode": "zippered"}),
        ("ves_bassoon_piccolo_az", "Bassoon-Piccolo Cytomatrix Active Zone Guiding", {"mode": "zippered"}),
        ("ves_botulinum_snare_cut", "Botulinum Neurotoxin SNAP-25 Cleavage Blockade", {"mode": "zippered"}),
        ("ves_tetanus_vamp2_cut", "Tetanus Neurotoxin VAMP2 Synaptobrevin Cleavage", {"mode": "zippered"}),
        ("ves_syt7_async_release", "Synaptotagmin-7 Asynchronous Delayed Vesicle Fusion", {"mode": "fusion_pore"}),
        ("ves_dense_core_neuropep", "Large Dense-Core Neuropeptide Vesicle Exocytosis", {"mode": "fusion_pore"}),
        ("ves_spontaneous_mini_exo", "Spontaneous Action-Potential-Independent Mini Release", {"mode": "fusion_pore"}),
        ("ves_multivesicular_rel", "High-Probability Multivesicular Cleft Saturation", {"mode": "fusion_pore"}),
        ("ves_alpha_syn_chaperone", "Alpha-Synuclein Physiological SNARE Assembly Chaperone", {"mode": "zippered"}),
        ("ves_tomosyn_inhib_snare", "Tomosyn Competitive R-SNARE Priming Inhibitor", {"mode": "docked"}),
    ], g)); g += 1

    # 17. Neuronal Ion Channels in Lipid Bilayer (uses lipid_bilayer!) (25)
    items.extend(_mk_group("17_ionotropic_channel_bilayer", "Synapses, Spines & Plasticity", "receptors-membranes",
        ["ion channel", "Nav", "Kv", "AMPA", "NMDA", "GABA_A", "lipid bilayer"], ["GO:0005216", "GO:0034702"], [
        ("ch_nav16_voltage_gated", "Voltage-Gated Sodium Channel Nav1.6 in Lipid Bilayer", {"mode": "voltage_gated", "outward": False}),
        ("ch_nav11_interneuron", "Interneuron Fast-Spiking Nav1.1 Sodium Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_nav17_nociceptor", "Nociceptor Pain-Threshold Nav1.7 Sodium Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_kv12_delayed_rect", "Delayed-Rectifier Potassium Channel Kv1.2 Bilayer", {"mode": "voltage_gated", "outward": True}),
        ("ch_kv31_fast_repol", "Fast-Spiking Kv3.1 Rapid Action-Potential Repolarizer", {"mode": "voltage_gated", "outward": True}),
        ("ch_kv42_a_type_dend", "Dendritic A-Type Transient Potassium Channel Kv4.2", {"mode": "voltage_gated", "outward": True}),
        ("ch_kcnq23_m_channel", "KCNQ2/3 M-Current Subthreshold Potassium Channel", {"mode": "voltage_gated", "outward": True}),
        ("ch_bk_ca_activated_k", "Large-Conductance BK Ca2+-Activated Potassium Channel", {"mode": "voltage_gated", "outward": True}),
        ("ch_cav21_pq_presyn", "Presynaptic P/Q-Type Voltage-Gated Calcium Channel Cav2.1", {"mode": "voltage_gated", "outward": False}),
        ("ch_cav12_l_type_soma", "Somatic L-Type Cav1.2 Excitation-Transcription Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_cav31_t_type_burst", "Low-Threshold T-Type Cav3.1 Thalamic Burst Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_hcn1_pacemaker_ih", "Hyperpolarization-Activated HCN1 Pacemaker Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_kir21_inward_rect", "Inward-Rectifier Kir2.1 Resting-Potential Channel", {"mode": "voltage_gated", "outward": True}),
        ("ch_ampa_glua12_tetramer", "Tetrameric AMPA Glutamate Receptor Channel in Bilayer", {"mode": "ligand_gated", "outward": False}),
        ("ch_nmda_glun1_2b", "NMDA Glutamate-Glycine Coincidence Detector Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_kainate_gluk2_chan", "Presynaptic Kainate GluK2 Ionotropic Glutamate Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_gabaa_pentamer_cl", "Pentameric GABA-A Inhibitory Chloride Channel Bilayer", {"mode": "ligand_gated", "outward": False}),
        ("ch_glycine_receptor_cl", "Spinal Pentameric Glycine Inhibitory Chloride Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_nachr_alpha7_ca", "Homopentameric Alpha-7 Nicotinic Acetylcholine Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_5ht3_serotonin_ion", "Ionotropic 5-HT3 Serotonin Cation Channel in Bilayer", {"mode": "ligand_gated", "outward": False}),
        ("ch_p2x7_atp_purinergic", "Trimeric P2X7 Purinergic ATP-Gated Cation Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_trpv1_capsaicin_heat", "TRPV1 Heat and Capsaicin Nociceptive Cation Channel", {"mode": "voltage_gated", "outward": False}),
        ("ch_piezo2_mechano_touch", "Piezo2 Mechanosensitive Light-Touch Ion Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_asic1a_proton_gated", "ASIC1a Acid-Sensing Synaptic Proton Channel", {"mode": "ligand_gated", "outward": False}),
        ("ch_kcc2_cl_extruder", "Neuronal KCC2 Chloride Extruder Setting GABA Polarity", {"mode": "voltage_gated", "outward": True}),
    ], g)); g += 1

    # 18. Neuromuscular Junction & Connexin-36 Gap Junctions (uses lipid_bilayer!) (25)
    items.extend(_mk_group("18_nmj_gap_junction", "Synapses, Spines & Plasticity", "receptors-membranes",
        ["electrical synapse", "gap junction", "connexin-36", "NMJ", "lipid bilayer"], ["GO:0005921", "UBERON:0001029"], [
        ("ej_cx36_electrical_syn", "Connexin-36 Interneuron Electrical Gap-Junction Synapse", {"mode": "gap_junction"}),
        ("ej_pv_basket_sync_gj", "Parvalbumin Basket-Cell Gamma-Synchronizing Gap Junction", {"mode": "gap_junction"}),
        ("ej_inferior_olive_gj", "Inferior Olive Dendrodendritic Connexin-36 Oscillator", {"mode": "gap_junction"}),
        ("ej_retinal_a2_cone_gj", "Retinal AII Amacrine-to-Cone Bipolar Electrical Synapse", {"mode": "gap_junction"}),
        ("ej_horizontal_cx57_gj", "Retinal Horizontal-Cell Connexin-57 Syncytial Coupling", {"mode": "gap_junction"}),
        ("ej_rectifying_mixed_syn", "Rectifying Mixed Chemical-Electrical Club-Ending Synapse", {"mode": "gap_junction"}),
        ("ej_astrocyte_cx43_cx30", "Astrocytic Connexin-43/30 Intercellular Metabolic Bridge", {"mode": "gap_junction"}),
        ("ej_panglial_oligo_cx47", "Astrocyte-Oligodendrocyte Heterotypic Cx43-Cx47 Junction", {"mode": "gap_junction"}),
        ("ej_pannexin1_hemichan", "Pannexin-1 ATP-Releasing Stress Hemichannel Pore", {"mode": "gap_junction"}),
        ("ej_trns_gap_coupling", "Thalamic Reticular Nucleus Electrical Spindle Synchrony", {"mode": "gap_junction"}),
        ("ej_ca1_axonal_plexus_gj", "Hippocampal High-Frequency Ripple Axo-Axonal Gap Junction", {"mode": "gap_junction"}),
        ("ej_mauthner_escape_gj", "Fast Escape-Reflex Mauthner Mixed Electrical Synapse", {"mode": "gap_junction"}),
        ("ej_ph_calcium_gating_gj", "Intracellular pH and Ca2+ Uncoupling of Gap Junctions", {"mode": "gap_junction"}),
        ("nmj_canonical_motor_end", "Skeletal Neuromuscular Junction Motor Endplate Folds", {"mode": "nmj"}),
        ("nmj_agrin_lrp4_musk", "Agrin-LRP4-MuSK Rapsyn nAChR Crest Clustering NMJ", {"mode": "nmj"}),
        ("nmj_ache_basal_lamina", "Basal Lamina Acetylcholinesterase Rapid ACh Hydrolysis", {"mode": "nmj"}),
        ("nmj_perisynaptic_schwann", "Terminal Schwann Cell Capping Motor Endplate NMJ", {"mode": "nmj"}),
        ("nmj_myasthenia_gravis_ab", "Myasthenia Gravis Autoantibody nAChR Loss at NMJ", {"mode": "nmj"}),
        ("nmj_lambert_eaton_vgcc", "Lambert-Eaton Presynaptic VGCC Autoimmune NMJ Block", {"mode": "nmj"}),
        ("nmj_als_dying_back_nmj", "ALS Early Distal Neuromuscular Junction Denervation", {"mode": "nmj"}),
        ("nmj_curare_competitive", "Competitive Nicotinic Antagonist NMJ Transmission Block", {"mode": "nmj"}),
        ("nmj_quantal_safety_fac", "High Safety-Factor Endplate Potential Quantal Release", {"mode": "nmj"}),
        ("nmj_nav14_trough_amp", "Junctional Fold Trough Nav1.4 Action Potential Trigger", {"mode": "nmj"}),
        ("nmj_fast_twitch_type2", "Fast-Twitch Type-IIb Large Pretzel Motor Endplate", {"mode": "nmj"}),
        ("nmj_reinnervation_sprout", "Post-Injury Collateral Motor Axon NMJ Reinnervation", {"mode": "nmj"}),
    ], g)); g += 1

    # 19. Myelin Sheath & Node of Ranvier (uses lipid_bilayer!) (25)
    items.extend(_mk_group("19_myelin_node_ranvier", "Myelination, Glia & Barriers", "receptors-membranes",
        ["myelin sheath", "Node of Ranvier", "saltatory conduction", "Nav1.6", "lipid bilayer"], ["GO:0033268", "GO:0043209"], [
        ("mye_node_saltatory_canon", "Node of Ranvier Saltatory Action-Potential Conduction", {"mode": "saltatory"}),
        ("mye_nodal_nav16_cluster", "Nodal Nav1.6 and Neurofascin-186 Channel Clustering", {"mode": "channels"}),
        ("mye_paranodal_caspr_nf", "Paranodal Axoglial Septate Junction Caspr-Contactin-NF155", {"mode": "channels"}),
        ("mye_juxtaparanode_kv12", "Juxtaparanodal Kv1.1/1.2 and Caspr2 Potassium Domain", {"mode": "channels"}),
        ("mye_internode_insulation", "Compact Multi-Lamellar Internodal Capacitance Insulation", {"mode": "saltatory"}),
        ("mye_cns_oligodend_node", "CNS Oligodendrocyte-Flanked Node of Ranvier", {"mode": "saltatory"}),
        ("mye_pns_schwann_microvil", "PNS Schwann-Cell Microvilli Covering Nodal Gap", {"mode": "channels"}),
        ("mye_adaptive_plasticity", "Activity-Dependent Adaptive Internode Length Tuning", {"mode": "saltatory"}),
        ("mye_conduction_velocity", "Saltatory Conduction Velocity Optimization Across Nodes", {"mode": "saltatory"}),
        ("mye_ankg_beta4_node", "Nodal Ankyrin-G and Beta-IV-Spectrin Cytoskeleton", {"mode": "channels"}),
        ("mye_mct1_lactate_axon", "Myelin-to-Axon MCT1-MCT2 Metabolic Lactate Support", {"mode": "channels"}),
        ("mye_mbp_major_dense_line", "Myelin Basic Protein Major Dense Line Compaction", {"mode": "saltatory"}),
        ("mye_plp1_intraperiod", "Proteolipid Protein PLP1 Intraperiod Line Adhesion", {"mode": "saltatory"}),
        ("mye_schmidt_lanterman", "Schmidt-Lanterman Cytoplasmic Incisure Channel", {"mode": "channels"}),
        ("mye_conduction_block_ms", "Paranodal Unraveling Saltatory Conduction Block", {"mode": "channels"}),
        ("mye_guillain_barre_nodal", "Autoimmune Anti-GM1 Nodal Channelopathy Conduction Fail", {"mode": "channels"}),
        ("mye_remyelination_short", "Post-Injury Remyelinated Short-Internode Axon Segment", {"mode": "saltatory"}),
        ("mye_perinodal_astrocyte", "Perinodal Astrocytic Process Buffering Nodal K+", {"mode": "channels"}),
        ("mye_heminode_assembly", "Developmental Heminode Clustering Before Fusion", {"mode": "channels"}),
        ("mye_branch_point_node", "Axonal Collateral Bifurcation at Node of Ranvier", {"mode": "saltatory"}),
        ("mye_auditory_itd_timing", "Auditory Brainstem Microsecond-Precision Internodes", {"mode": "saltatory"}),
        ("mye_callosal_sync_delay", "Interhemispheric Callosal Conduction-Delay Tuning", {"mode": "saltatory"}),
        ("mye_charcot_cmt1a_onion", "PMP22 Overexpression Dysmyelinated Internode Segment", {"mode": "channels"}),
        ("mye_potassium_siphon_node", "Nodal-Juxtaparanodal Repolarization Potassium Siphon", {"mode": "channels"}),
        ("mye_unmyelinated_vs_mye", "Accelerated Saltatory Jump Over Insulated Internode", {"mode": "saltatory"}),
    ], g)); g += 1

    # 20. Oligodendrocyte Myelination (25)
    items.extend(_mk_group("20_oligodendrocyte_myelination", "Myelination, Glia & Barriers", "cells-immune",
        ["oligodendrocyte", "myelination", "OPC", "Schwann cell", "g-ratio"], ["CL:0000128", "GO:0042552"], [
        ("oligo_multi_axon_wrap", "Mature Oligodendrocyte Myelinating Multiple CNS Axons", {"mode": "multi_axon"}),
        ("oligo_spiral_lamellae_cs", "Concentric Spiral Myelin Lamellae Cross-Section", {"mode": "cross_section"}),
        ("oligo_optimal_g_ratio", "Optimal 0.77 Axon-to-Fiber Diameter g-Ratio Profile", {"mode": "cross_section"}),
        ("oligo_opc_ng2_progenitor", "NG2+ Oligodendrocyte Precursor Cell Differentiation", {"mode": "multi_axon"}),
        ("oligo_inner_tongue_grow", "Leading-Edge Inner Tongue Spiral Myelin Wrapping", {"mode": "cross_section"}),
        ("oligo_activity_myelin", "Neuronal Firing-Driven Adaptive Myelin Thickening", {"mode": "multi_axon"}),
        ("oligo_opc_neuron_synapse", "Glutamatergic Axon-to-OPC Synaptic Plasticity Input", {"mode": "multi_axon"}),
        ("oligo_schwann_1to1_pns", "Peripheral Schwann Cell Single-Axon Myelination", {"mode": "cross_section"}),
        ("oligo_remak_unmyelinated", "Peripheral Non-Myelinating Remak Bundle Ensheathment", {"mode": "cross_section"}),
        ("oligo_corpus_callosum", "Interfascicular White-Matter Tract Oligodendrocyte", {"mode": "multi_axon"}),
        ("oligo_cortical_grey_mat", "Perineuronal Grey-Matter Cortical Oligodendrocyte", {"mode": "multi_axon"}),
        ("oligo_optic_nerve_tract", "Optic Nerve High-Density Oligodendrocyte Unit", {"mode": "multi_axon"}),
        ("oligo_hypermyelination", "Constitutive AKT/mTOR Hypermyelinated Thick Sheath", {"mode": "cross_section"}),
        ("oligo_hypomyelination", "Pelizaeus-Merzbacher Hypomyelinated Thin g-Ratio", {"mode": "cross_section"}),
        ("oligo_remyelination_opc", "Lesion-Recruited OPC Remyelination Shadow Plaque", {"mode": "multi_axon"}),
        ("oligo_myrf_transcription", "MYRF-SOX10 Master Myelination Program Oligodendrocyte", {"mode": "multi_axon"}),
        ("oligo_cholesterol_lipid", "Cholesterol- and Galactocerebroside-Rich Myelin Spiral", {"mode": "cross_section"}),
        ("oligo_ferritin_iron_load", "Iron-Rich Metabolic Support Oligodendrocyte Soma", {"mode": "multi_axon"}),
        ("oligo_axonal_atp_exosome", "Oligodendrocyte Exosome Trophic Support to Axon", {"mode": "multi_axon"}),
        ("oligo_oligodendroglioma", "Neoplastic Proliferative Oligodendroglial Lineage", {"mode": "multi_axon"}),
        ("oligo_cuprizone_demyel", "Toxic Cuprizone-Induced Oligodendrocyte Depletion", {"mode": "cross_section"}),
        ("oligo_spinal_long_tract", "Spinal Cord Large-Caliber Thick-Myelin Cross-Section", {"mode": "cross_section"}),
        ("oligo_learning_motor_mye", "Motor-Skill Learning De Novo Myelin Internode Addition", {"mode": "multi_axon"}),
        ("oligo_senescent_myelin", "Aging Redundant Myelin Outfolding Cross-Section", {"mode": "cross_section"}),
        ("oligo_ipsc_transplant", "Human iPSC-Derived Remyelinating Oligodendrocyte", {"mode": "multi_axon"}),
    ], g)); g += 1

    # 21. Blood-Brain Barrier Neurovascular Unit (uses lipid_bilayer!) (25)
    items.extend(_mk_group("21_bbb_neurovascular_unit", "Myelination, Glia & Barriers", "receptors-membranes",
        ["blood-brain barrier", "neurovascular unit", "tight junction", "pericyte", "astrocyte"], ["UBERON:0000120", "GO:0070160"], [
        ("bbb_nvu_cross_section", "Blood-Brain Barrier Neurovascular Unit Cross-Section", {"mode": "cross_section"}),
        ("bbb_claudin5_tight_junc", "Endothelial Claudin-5 and Occludin Tight Junction Barrier", {"mode": "bilayer_junction"}),
        ("bbb_pericyte_capillary", "Capillary-Embracing Contractile Pericyte Regulation", {"mode": "cross_section"}),
        ("bbb_aqp4_astrocyte_feet", "Polarized AQP4 Astrocytic Endfoot Perivascular Cuff", {"mode": "cross_section"}),
        ("bbb_zo1_actin_anchor", "ZO-1 Tight-Junction Cytoskeletal Anchoring Complex", {"mode": "bilayer_junction"}),
        ("bbb_glut1_glucose_trans", "GLUT1 Endothelial Facilitated Glucose Transport", {"mode": "bilayer_junction"}),
        ("bbb_pgp_efflux_pump", "P-Glycoprotein ABCB1 Xenobiotic Efflux Pump at BBB", {"mode": "bilayer_junction"}),
        ("bbb_tfr_transcytosis", "Transferrin-Receptor Mediated Antibody BBB Shuttle", {"mode": "bilayer_junction"}),
        ("bbb_mfsd2a_low_transcyto", "MFSD2A Suppression of Endothelial Caveolar Transcytosis", {"mode": "bilayer_junction"}),
        ("bbb_neurovascular_couple", "Functional Hyperemia Neurovascular Capillary Dilation", {"mode": "cross_section"}),
        ("bbb_focused_us_opening", "Focused-Ultrasound Microbubble Reversible BBB Opening", {"mode": "bilayer_junction"}),
        ("bbb_stroke_breakdown", "Ischemic Stroke MMP-9 Tight-Junction BBB Breakdown", {"mode": "bilayer_junction"}),
        ("bbb_pericyte_loss_ad", "Alzheimer Disease Capillary Pericyte Degeneration", {"mode": "cross_section"}),
        ("bbb_basement_laminin", "Endothelial-Astrocytic Laminin and Collagen-IV Matrix", {"mode": "cross_section"}),
        ("bbb_leukocyte_diapedesis", "Neuroinflammatory ICAM-1 Leukocyte Transmigration", {"mode": "bilayer_junction"}),
        ("bbb_lat1_amino_acid", "LAT1 Neutral Amino Acid and L-DOPA BBB Transporter", {"mode": "bilayer_junction"}),
        ("bbb_lrp1_abeta_clearance", "LRP1 Endothelial Vascular Amyloid-Beta Efflux", {"mode": "bilayer_junction"}),
        ("bbb_rage_abeta_influx", "RAGE Receptor Vascular Amyloid-Beta Influx at BBB", {"mode": "bilayer_junction"}),
        ("bbb_circumventricular_win", "Fenestrated Circumventricular Organ Capillary Window", {"mode": "cross_section"}),
        ("bbb_blood_retinal_inner", "Inner Blood-Retinal Barrier Neurovascular Unit", {"mode": "cross_section"}),
        ("bbb_glioblastoma_btb", "Disrupted Blood-Tumor Barrier Leaky Neo-Vessel", {"mode": "cross_section"}),
        ("bbb_wnt_beta_catenin", "Wnt-Beta-Catenin Barriergenesis Induction Program", {"mode": "bilayer_junction"}),
        ("bbb_chip_microfluidic", "Organ-on-Chip Engineered Human BBB Endothelial Interface", {"mode": "bilayer_junction"}),
        ("bbb_lipid_nanoparticle", "Brain-Targeted Lipid Nanoparticle BBB Delivery", {"mode": "bilayer_junction"}),
        ("bbb_arteriole_smc_unit", "Penetrating Cortical Arteriole Smooth-Muscle NVU", {"mode": "cross_section"}),
    ], g)); g += 1

    # 22. Microglia Ramified vs Amoeboid Activation & Complement Pruning (25)
    items.extend(_mk_group("22_microglia_activation_pruning", "Myelination, Glia & Barriers", "cells-immune",
        ["microglia", "ramified", "amoeboid", "synaptic pruning", "complement", "C1q"], ["CL:0000129", "GO:0098883"], [
        ("mg_ramified_homeostatic", "Homeostatic Ramified Surveilling Microglia Morphology", {"mode": "ramified"}),
        ("mg_p2y12_atp_sensing", "P2Y12 Purinergic Microglial Process Chemotaxis", {"mode": "ramified"}),
        ("mg_tmem119_resting", "TMEM119+ Steady-State Parenchymal Microglia", {"mode": "ramified"}),
        ("mg_cx3cr1_neuron_calm", "Fractalkine CX3CL1-CX3CR1 Neuron-Microglia Crosstalk", {"mode": "ramified"}),
        ("mg_cd200_off_signal", "CD200-CD200R Inhibitory Microglial Checkpoint State", {"mode": "ramified"}),
        ("mg_white_matter_tract", "White-Matter Longitudinal Surveilling Microglia", {"mode": "ramified"}),
        ("mg_juxtavascular_patrol", "Juxtavascular Capillary-Associated Microglia Patrol", {"mode": "ramified"}),
        ("mg_amoeboid_phagocytic", "Activated Amoeboid Phagocytic Microglia Morphology", {"mode": "amoeboid"}),
        ("mg_dam_trem2_apoe", "Disease-Associated Microglia TREM2-APOE Phagocytic State", {"mode": "amoeboid"}),
        ("mg_nlrp3_inflammasome", "Pro-Inflammatory NLRP3-IL1beta Activated Microglia", {"mode": "amoeboid"}),
        ("mg_myelin_debris_clear", "Phagocytic Microglia Clearing Demyelinated Lipid Debris", {"mode": "amoeboid"}),
        ("mg_plaque_barrier_ring", "Amyloid-Plaque Compacting Barrier Microglia", {"mode": "amoeboid"}),
        ("mg_lipid_droplet_aging", "Aging Lipid-Droplet-Accumulating Dysfunctional Microglia", {"mode": "amoeboid"}),
        ("mg_interferon_responsive", "Type-I Interferon Responsive Neuroimmune Microglia", {"mode": "amoeboid"}),
        ("mg_proliferative_csf1r", "CSF1R-Dependent Proliferative Repopulating Microglia", {"mode": "amoeboid"}),
        ("mg_c1q_c3_cr3_pruning", "C1q-C3-CR3 Complement-Mediated Synaptic Spine Pruning", {"mode": "pruning"}),
        ("mg_lgn_eye_segregation", "Developmental LGN Retinogeniculate Synapse Elimination", {"mode": "pruning"}),
        ("mg_cd47_dont_eat_me", "CD47-SIRPalpha Synaptic Don't-Eat-Me Protection Signal", {"mode": "pruning"}),
        ("mg_phosphatidylserine", "Externalized Phosphatidylserine Eat-Me Spine Pruning", {"mode": "pruning"}),
        ("mg_trogocytosis_bouton", "Microglial Presynaptic Bouton Nibbling Trogocytosis", {"mode": "pruning"}),
        ("mg_schiz_c4a_overprune", "Complement C4A Excessive Adolescent Cortical Pruning", {"mode": "pruning"}),
        ("mg_ad_early_synapse_loss", "Early Alzheimer Complement-Driven Synapse Elimination", {"mode": "pruning"}),
        ("mg_forgetting_engram", "Complement-Mediated Memory Engram Synapse Forgetting", {"mode": "pruning"}),
        ("mg_trem2_synapse_remodel", "TREM2-Dependent Developmental Spine Refinement", {"mode": "pruning"}),
        ("mg_dark_microglia_stress", "Chronic-Stress Electron-Dense Hyper-Phagocytic Microglia", {"mode": "pruning"}),
    ], g)); g += 1

    # 23. Astrocyte Metabolic Syncytium & Glymphatics (25)
    items.extend(_mk_group("23_astrocyte_syncytium", "Myelination, Glia & Barriers", "cells-immune",
        ["astrocyte", "syncytium", "glymphatic", "lactate shuttle", "GFAP"], ["CL:0000127", "GO:0042063"], [
        ("ast_protoplasmic_grey", "Grey-Matter Protoplasmic Star Astrocyte Domain", {"mode": "star"}),
        ("ast_fibrous_white_mat", "White-Matter Fibrous Long-Process Astrocyte", {"mode": "star"}),
        ("ast_human_interlaminar", "Human Layer 1 Interlaminar Varicose-Projection Astrocyte", {"mode": "star"}),
        ("ast_bergmann_cerebellar", "Cerebellar Bergmann Radial Astroglial Scaffold", {"mode": "star"}),
        ("ast_vascular_endfoot", "Astrocyte Polarized Endfoot Contacting Microvessel", {"mode": "star"}),
        ("ast_lactate_shuttle_anls", "Astrocyte-Neuron Metabolic Lactate Shuttle Supply", {"mode": "star"}),
        ("ast_glycogen_energy_res", "Astrocytic Glycogen Granule Metabolic Reserve", {"mode": "star"}),
        ("ast_reactive_gfap_scar", "Reactive Hypertrophic GFAP+ Glial Scar Astrocyte", {"mode": "star"}),
        ("ast_neurotoxic_c3_state", "Inflammatory C3+ Neurotoxic Reactive Astrocyte", {"mode": "star"}),
        ("ast_neuroprotective_stat3", "STAT3-Driven Neuroprotective Border-Forming Astrocyte", {"mode": "star"}),
        ("ast_cx43_syncytium_net", "Connexin-43 Gap-Junction Coupled Astrocytic Syncytium", {"mode": "syncytium"}),
        ("ast_ca_wave_propagation", "Intercellular IP3-Mediated Astrocytic Calcium Wave", {"mode": "syncytium"}),
        ("ast_k_spatial_siphon", "Kir4.1 Syncytial Potassium Spatial Buffering Network", {"mode": "syncytium"}),
        ("ast_glucose_metab_net", "Gap-Junction Mediated Glucose Redistribution Syncytium", {"mode": "syncytium"}),
        ("ast_domain_tiling_nonov", "Non-Overlapping Territorial Astrocyte Tiling Matrix", {"mode": "syncytium"}),
        ("ast_seizure_syncytium", "Uncoupled Astrocytic Syncytium Hyperexcitable K+ State", {"mode": "syncytium"}),
        ("ast_glymphatic_sleep_clr", "Sleep-Activated Perivascular Glymphatic CSF-ISF Clearance", {"mode": "glymphatic"}),
        ("ast_aqp4_perivascular", "AQP4 Endfoot Polarization Driving Convective Clearance", {"mode": "glymphatic"}),
        ("ast_abeta_glymph_flush", "NREM Slow-Wave Arterial Pulsation Amyloid Flushing", {"mode": "glymphatic"}),
        ("ast_tau_interstitial_clr", "Glymphatic Perivenous Interstitial Tau Waste Drainage", {"mode": "glymphatic"}),
        ("ast_virchow_robin_space", "Perivascular Virchow-Robin CSF Influx Channel", {"mode": "glymphatic"}),
        ("ast_sleep_deprive_stall", "Sleep-Deprivation Impaired Glymphatic Waste Retention", {"mode": "glymphatic"}),
        ("ast_aging_aqp4_depol", "Aging Loss of Perivascular AQP4 Glymphatic Polarity", {"mode": "glymphatic"}),
        ("ast_tbi_glymphatic_fail", "Post-Traumatic Brain Injury Glymphatic Flow Disruption", {"mode": "glymphatic"}),
        ("ast_norepinephrine_vol", "Norepinephrine-Gated Interstitial Space Expansion", {"mode": "glymphatic"}),
    ], g)); g += 1

    # 24. Choroid Plexus, Meningeal Lymphatics & CNS Borders (25)
    items.extend(_mk_group("24_neuroinflammation_meninges", "Myelination, Glia & Barriers", "animals-anatomy",
        ["choroid plexus", "meningeal lymphatics", "CSF", "neuroimmunology", "meninges"], ["UBERON:0001886", "UBERON:0002360"], [
        ("cns_choroid_plexus_bcsf", "Choroid Plexus Villus Blood-CSF Epithelial Barrier", {"mode": "choroid"}),
        ("cns_csf_na_k_secretion", "Choroid Epithelial Na+/K+-ATPase CSF Secretion", {"mode": "choroid"}),
        ("cns_epiplexus_kolmer", "Choroid Plexus Apical Kolmer Epiplexus Macrophage", {"mode": "choroid"}),
        ("cns_fenestrated_stroma", "Choroid Stroma Fenestrated Capillary Immune Gateway", {"mode": "choroid"}),
        ("cns_transthyretin_secr", "Choroid Plexus Transthyretin and Growth-Factor Secretion", {"mode": "choroid"}),
        ("cns_ventricular_cilia", "Ependymal Motile Cilia Directing Ventricular CSF Flow", {"mode": "choroid"}),
        ("cns_hydrocephalus_stasis", "Obstructive CSF Stasis and Choroid Villus Flattening", {"mode": "choroid"}),
        ("cns_choroid_aging_ifn", "Aging Choroid Plexus Type-I Interferon Signature", {"mode": "choroid"}),
        ("cns_choroid_circadian", "Choroid Plexus Autonomous Circadian CSF Secretion", {"mode": "choroid"}),
        ("cns_bcsf_tcell_entry", "Choroid Plexus Th17 Gateway in CNS Surveillance", {"mode": "choroid"}),
        ("cns_dural_lymphatic_vess", "Dural Meningeal Lymphatic Vessel with Luminal Valves", {"mode": "meninges"}),
        ("cns_cervical_ln_drain", "Meningeal Lymphatic Drainage to Deep Cervical Nodes", {"mode": "meninges"}),
        ("cns_arachnoid_granul", "Arachnoid Granulation Venous Sinus CSF Reabsorption", {"mode": "meninges"}),
        ("cns_skull_marrow_channel", "Calvarial Skull Bone-Marrow to Dura Immune Channels", {"mode": "meninges"}),
        ("cns_dural_bam_surveil", "Dural Border-Associated Macrophage Antigen Sampling", {"mode": "meninges"}),
        ("cns_meningeal_treg_il17", "Meningeal Gamma-Delta T-Cell Cytokine Neuromodulation", {"mode": "meninges"}),
        ("cns_arachnoid_cuff_exit", "Arachnoid Cuff Exit Point Bridging Brain to Dura", {"mode": "meninges"}),
        ("cns_vegfc_lymph_rejuv", "VEGF-C Driven Meningeal Lymphatic Clearance Enhancement", {"mode": "meninges"}),
        ("cns_pia_glia_limitans", "Pia Mater and Astrocytic Glia Limitans Superficialis", {"mode": "meninges"}),
        ("cns_subarachnoid_trabec", "Subarachnoid Space Collagenous Trabecular Pillars", {"mode": "meninges"}),
        ("cns_meningitis_infiltr", "Bacterial Meningitis Subarachnoid Neutrophil Infiltrate", {"mode": "meninges"}),
        ("cns_ms_meningeal_follic", "Secondary Progressive MS Meningeal B-Cell Follicle", {"mode": "meninges"}),
        ("cns_subdural_hematoma", "Bridging-Vein Subdural Space Hemorrhage Compression", {"mode": "meninges"}),
        ("cns_dural_sinus_hub", "Superior Sagittal Dural Sinus Neuroimmune Hub", {"mode": "meninges"}),
        ("cns_intrathecal_drug", "Intrathecal Subarachnoid Antisense Oligo Delivery", {"mode": "meninges"}),
    ], g)); g += 1

    # 25. Amyloid-Beta Fibril Plaques & APP Cleavage (uses lipid_bilayer!) (25)
    items.extend(_mk_group("25_amyloid_beta_plaque", "Neurodegeneration & Neuropathology", "proteins-molecules",
        ["amyloid-beta", "plaque", "Alzheimer", "APP", "fibril", "BACE1"], ["MONDO:0004975", "GO:1990000"], [
        ("ab_neuritic_cored_plaque", "Dense-Core Senile Neuritic Amyloid-Beta Plaque", {"mode": "plaque"}),
        ("ab_diffuse_early_plaque", "Early Diffuse Non-Fibrillar Amyloid-Beta Deposit", {"mode": "plaque"}),
        ("ab_cross_beta_protofib", "Cross-Beta Amyloid-Beta42 Protofilament Radial Core", {"mode": "plaque"}),
        ("ab_oligomer_synaptotox", "Soluble Amyloid-Beta Oligomer Halo Synaptotoxicity", {"mode": "plaque"}),
        ("ab_dystrophic_neurites", "Plaque-Associated Swollen Dystrophic Neurite Crown", {"mode": "plaque"}),
        ("ab_caa_vascular_deposit", "Cerebral Amyloid Angiopathy Vessel-Wall A-Beta40 Plaque", {"mode": "plaque"}),
        ("ab_apoe4_seeding_core", "APOE4-Accelerated Amyloid Nucleation Core Plaque", {"mode": "plaque"}),
        ("ab_antibody_opsonized", "Anti-Amyloid Monoclonal Antibody Microglial Clearance", {"mode": "plaque"}),
        ("ab_pyroglutamate_n3pe", "Pyroglutamate-Modified Resistant Amyloid Plaque Core", {"mode": "plaque"}),
        ("ab_cotton_wool_psen1", "PSEN1 Familial Cotton-Wool Amyloid Plaque Variant", {"mode": "plaque"}),
        ("ab_burnt_out_core", "Late-Stage Burnt-Out Dense Amyloid Core Remnant", {"mode": "plaque"}),
        ("ab_pet_tracer_binding", "Amyloid-PET Radiotracer Fibrillar Beta-Sheet Binding", {"mode": "plaque"}),
        ("ab_nucleation_lag_phase", "Secondary Nucleation Surface-Catalyzed Fibril Growth", {"mode": "plaque"}),
        ("ab_app_bace1_gamma_cut", "APP Amyloidogenic BACE1 and Gamma-Secretase Cleavage", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_app_alpha_nonamyloid", "Non-Amyloidogenic ADAM10 Alpha-Secretase APP Processing", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_psen1_gamma_complex", "Presenilin-1 Intramembrane Gamma-Secretase Cleavage", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_swedish_app_mut", "APP Swedish K670N/M671L Hyper-Cleavage BACE1 Site", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_icelandic_a673t_prot", "Protective Icelandic APP A673T BACE1-Resistant Variant", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_c99_ctf_accumul", "Endosomal C99 C-Terminal Fragment Accumulation", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_ab42_ab40_ratio", "Altered Processivity Elevated A-Beta42/40 Bilayer Cut", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_neprilysin_ide_deg", "Neprilysin and IDE Enzymatic Amyloid-Beta Degradation", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_prpc_mglur5_toxic", "A-Beta Oligomer Binding to PrPc-mGluR5 Receptor", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_lipid_raft_bace1", "Cholesterol Lipid-Raft Co-Localization of APP and BACE1", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_bace1_inhibitor_blk", "Small-Molecule BACE1 Active-Site Cleavage Blockade", {"mode": "app_cleavage", "category": "receptors-membranes"}),
        ("ab_gamma_modulator_gsm", "Gamma-Secretase Modulator Shifting Toward Short A-Beta38", {"mode": "app_cleavage", "category": "receptors-membranes"}),
    ], g)); g += 1

    # 26. Tau Neurofibrillary Tangles & Microtubule Detachment (25)
    items.extend(_mk_group("26_tau_neurofibrillary_tangle", "Neurodegeneration & Neuropathology", "proteins-molecules",
        ["tau", "neurofibrillary tangle", "PHF", "microtubule", "tauopathy"], ["MONDO:0004975", "GO:0000226"], [
        ("tau_nft_flame_pyramidal", "Intracellular Flame-Shaped Tau Neurofibrillary Tangle", {"mode": "tangle"}),
        ("tau_phf_paired_helical", "Paired Helical Filament Cross-Beta Tau Cryo-EM Twist", {"mode": "tangle"}),
        ("tau_pretangle_soluble", "Early Pretangle Somatodendritic Phospho-Tau Diffuse", {"mode": "tangle"}),
        ("tau_ghost_tangle_extrac", "Extracellular Tombstone Ghost Tangle Post-Neuron Death", {"mode": "tangle"}),
        ("tau_braak_stage_ec", "Braak Stage I-II Entorhinal Transentorhinal NFT", {"mode": "tangle"}),
        ("tau_braak_stage_neoct", "Braak Stage V-VI Widespread Neocortical NFT Burden", {"mode": "tangle"}),
        ("tau_pick_body_3r", "Pick Disease Round 3R-Tau Intraneuronal Pick Body", {"mode": "tangle"}),
        ("tau_psp_globose_4r", "Progressive Supranuclear Palsy 4R-Tau Globose Tangle", {"mode": "tangle"}),
        ("tau_cbd_astrocytic_plq", "Corticobasal Degeneration 4R-Tau Astrocytic Plaque", {"mode": "tangle"}),
        ("tau_cte_perivascular", "Chronic Traumatic Encephalopathy Sulcal-Depth Tau NFT", {"mode": "tangle"}),
        ("tau_neuropil_threads", "Dystrophic Dendritic Tau Neuropil Thread Inclusions", {"mode": "tangle"}),
        ("tau_p217_biomarker_phos", "Phospho-Tau217 Hyperphosphorylated Epitope Signature", {"mode": "tangle"}),
        ("tau_p181_csf_plasma", "Phospho-Tau181 Diagnostic Neurofibrillary Epitope", {"mode": "tangle"}),
        ("tau_mt_detachment_disas", "Hyperphosphorylated Tau Detachment and MT Disassembly", {"mode": "mt_disassembly"}),
        ("tau_gsk3b_cdk5_kinase", "GSK3-Beta and CDK5 Kinase-Driven Tau Phosphorylation", {"mode": "mt_disassembly"}),
        ("tau_pp2a_dephosph_loss", "Reduced PP2A Phosphatase Activity Promoting p-Tau", {"mode": "mt_disassembly"}),
        ("tau_acetylation_k280", "Lysine-280 Acetylated Tau Impaired Microtubule Binding", {"mode": "mt_disassembly"}),
        ("tau_llps_condensate", "Tau Liquid-Liquid Phase Separation Droplet Nucleation", {"mode": "mt_disassembly"}),
        ("tau_4r_3r_exon10_splice", "MAPT Exon-10 Splicing 4R vs 3R Repeat Imbalance", {"mode": "mt_disassembly"}),
        ("tau_p301l_ftdp17_mut", "MAPT P301L Frontotemporal Dementia Aggregation Mutant", {"mode": "mt_disassembly"}),
        ("tau_lrp1_prion_uptake", "LRP1-Mediated Trans-Synaptic Tau Fibril Endocytosis", {"mode": "mt_disassembly"}),
        ("tau_aso_mapt_knockdown", "MAPT Antisense Oligonucleotide Tau-Lowering Strategy", {"mode": "mt_disassembly"}),
        ("tau_mt_stabilizer_epoth", "Microtubule-Stabilizing Agent Rescuing Axonal Tracks", {"mode": "mt_disassembly"}),
        ("tau_ubiquitin_proteasom", "Ubiquitin-Proteasome and Autophagy p-Tau Clearance", {"mode": "mt_disassembly"}),
        ("tau_caspase_truncation", "Caspase-Cleaved Delta-Tau421 Pro-Aggregation Core", {"mode": "mt_disassembly"}),
    ], g)); g += 1

    # 27. Alpha-Synuclein & Lewy Bodies (25)
    items.extend(_mk_group("27_alpha_synuclein_lewy", "Neurodegeneration & Neuropathology", "proteins-molecules",
        ["alpha-synuclein", "Lewy body", "Parkinson", "synucleinopathy", "dopamine"], ["MONDO:0005180", "GO:1990000"], [
        ("syn_lewy_body_canonical", "Classic Concentric Brainstem Lewy Body Inclusion", {"mode": "lewy_body"}),
        ("syn_snc_dopamine_nm", "Substantia Nigra Neuromelanin Neuron with Lewy Body", {"mode": "lewy_body"}),
        ("syn_cortical_dlb_lewy", "Dementia with Lewy Bodies Cortical Pale Inclusion", {"mode": "lewy_body"}),
        ("syn_p_ser129_halo", "Phospho-Ser129 Alpha-Synuclein Radiating Lewy Halo", {"mode": "lewy_body"}),
        ("syn_ubiquitin_p62_rim", "Ubiquitinated and p62-Positive Lewy Body Outer Rim", {"mode": "lewy_body"}),
        ("syn_lipid_organelle_core", "Lipid-Membrane and Dysmorphic Mitochondria Lewy Core", {"mode": "lewy_body"}),
        ("syn_pale_body_precursor", "Early Pale-Body Precursor Alpha-Synuclein Aggregate", {"mode": "lewy_body"}),
        ("syn_msa_papp_lantos_gci", "Multiple System Atrophy Oligodendroglial Papp-Lantos Body", {"mode": "lewy_body"}),
        ("syn_a53t_familial_mut", "SNCA A53T Accelerated Fibrillization Inclusion", {"mode": "lewy_body"}),
        ("syn_lrrk2_rab_lysosome", "LRRK2-Associated Lysosomal Failure Lewy Pathology", {"mode": "lewy_body"}),
        ("syn_gba1_glucocereb", "GBA1 Glucocerebrosidase Deficiency Synuclein Buildup", {"mode": "lewy_body"}),
        ("syn_pink1_parkin_mito", "Impaired PINK1-Parkin Mitophagy Co-Aggregated Lewy Body", {"mode": "lewy_body"}),
        ("syn_lewy_neurite_swell", "Dystrophic Axonal Lewy Neurite Synuclein Swelling", {"mode": "lewy_body"}),
        ("syn_pff_trans_synaptic", "Alpha-Synuclein Preformed Fibril Trans-Synaptic Seeding", {"mode": "seeding"}),
        ("syn_braak_gut_vagus", "Gut-to-Brain Enteric-Vagal Alpha-Synuclein Propagation", {"mode": "seeding"}),
        ("syn_olfactory_bulb_seed", "Olfactory-Bulb First-Hit Synucleinopathy Spreading", {"mode": "seeding"}),
        ("syn_rt_quic_seed_amp", "CSF Alpha-Synuclein Seed Amplification Assay Cascade", {"mode": "seeding"}),
        ("syn_lag3_fibril_uptake", "Receptor-Mediated Extracellular PFF Neuronal Internalization", {"mode": "seeding"}),
        ("syn_exosome_secretion", "Exosome-Packaged Intercellular Alpha-Synuclein Transfer", {"mode": "seeding"}),
        ("syn_tunneling_nanotube", "Tunneling-Nanotube Lysosomal Synuclein Fibril Bridge", {"mode": "seeding"}),
        ("syn_oligomer_pore_mem", "Annular Alpha-Synuclein Oligomer Membrane Permeation", {"mode": "seeding"}),
        ("syn_strain_pd_vs_msa", "Conformational Polymorph PD vs MSA Fibril Strain", {"mode": "seeding"}),
        ("syn_hsp70_disaggregase", "Hsp70-DNAJB1 Chaperone Fibril Disaggregation Complex", {"mode": "seeding"}),
        ("syn_immunotherapy_clear", "Extracellular Anti-Synuclein Antibody Seeding Block", {"mode": "seeding"}),
        ("syn_cma_lamp2a_block", "Chaperone-Mediated Autophagy LAMP2A Clearance Block", {"mode": "seeding"}),
    ], g)); g += 1

    # 28. TDP-43, PolyQ & Demyelination Pathology (25)
    items.extend(_mk_group("28_tdp43_polyq_demyelination", "Neurodegeneration & Neuropathology", "cells-immune",
        ["TDP-43", "ALS", "FTD", "polyQ", "Huntington", "demyelination"], ["MONDO:0004976", "MONDO:0007739"], [
        ("path_tdp43_nuclear_clear", "ALS-FTD TDP-43 Nuclear Clearance and Cytoplasmic Inclusion", {"mode": "tdp43"}),
        ("path_tdp43_stress_gran", "Persistent Cytoplasmic Stress-Granule TDP-43 Maturation", {"mode": "tdp43"}),
        ("path_tdp43_cryptic_exon", "Loss of Nuclear TDP-43 STMN2 Cryptic-Exon Splicing", {"mode": "tdp43"}),
        ("path_fus_cytoplasm_agg", "FUS-ALS Nuclear-Import Failure Cytoplasmic Aggregate", {"mode": "tdp43"}),
        ("path_c9orf72_dpr_focus", "C9orf72 Hexanucleotide RNA Focus and Dipeptide Repeat", {"mode": "tdp43"}),
        ("path_sod1_misfolded_agg", "SOD1 Familial ALS Misfolded Cytoplasmic Motor Inclusion", {"mode": "tdp43"}),
        ("path_late_limbic_tdp43", "LATE Limbic-Predominant Age-Related TDP-43 Pathology", {"mode": "tdp43"}),
        ("path_tdp43_skein_ubiq", "Ubiquitinated Skein-Like Motor-Neuron TDP-43 Inclusion", {"mode": "tdp43"}),
        ("path_htt_polyq_nuclear", "Huntington Mutant Huntingtin PolyQ Intranuclear Inclusion", {"mode": "polyq"}),
        ("path_sca3_ataxin3_polyq", "Spinocerebellar Ataxia-3 Ataxin-3 PolyQ Nuclear Body", {"mode": "polyq"}),
        ("path_sbma_ar_polyq", "Kennedy Disease Androgen-Receptor PolyQ Motor Inclusion", {"mode": "polyq"}),
        ("path_polyq_cag_expand", "Somatic CAG-Repeat Expansion Driving PolyQ Toxicity", {"mode": "polyq"}),
        ("path_polyq_proteasome", "Ubiquitin-Proteasome Sequestration by PolyQ Aggregates", {"mode": "polyq"}),
        ("path_prion_prpsc_vacuole", "Prion Disease Spongiform Vacuole and PrPSc Plaque", {"mode": "polyq"}),
        ("path_lipofuscin_aging", "Post-Mitotic Neuronal Lysosomal Lipofuscin Buildup", {"mode": "polyq"}),
        ("path_ms_active_demyel", "Multiple Sclerosis Active Focal Demyelination Plaque", {"mode": "demyelination"}),
        ("path_wallerian_sarm1", "SARM1-Driven Wallerian Axonal Fragmentation and Beading", {"mode": "demyelination"}),
        ("path_axonal_spheroid", "Focal Neurofilament-Filled Axonal Transection Spheroid", {"mode": "demyelination"}),
        ("path_diffuse_axonal_tbi", "Traumatic Diffuse Axonal Injury Shear Swelling Lesion", {"mode": "demyelination"}),
        ("path_nmosd_aqp4_lesion", "Neuromyelitis Optica Astrocytopathy Secondary Demyelination", {"mode": "demyelination"}),
        ("path_mogad_myelin_ab", "MOG-Antibody Associated Outer-Myelin Lamellar Stripping", {"mode": "demyelination"}),
        ("path_chronic_smoldering", "Chronic Active Iron-Rim Smoldering MS White-Matter Lesion", {"mode": "demyelination"}),
        ("path_cidp_macrophage", "CIDP Peripheral Macrophage-Mediated Myelin Stripping", {"mode": "demyelination"}),
        ("path_leukodystrophy_ald", "X-Linked Adrenoleukodystrophy VLCFA Myelin Instability", {"mode": "demyelination"}),
        ("path_optic_neuritis_blk", "Optic Neuritis Focal Demyelinating Conduction Delay", {"mode": "demyelination"}),
    ], g)); g += 1

    # 29. Optogenetic Blue/Red Light Fiber Cannula & Opsin Bilayer (uses lipid_bilayer!) (25)
    items.extend(_mk_group("29_optogenetic_fiber_cannula", "Optogenetics, Imaging & Electrophysiology", "labware-assays",
        ["optogenetics", "fiber cannula", "ChR2", "Chrimson", "NpHR", "opsin"], ["OBI:0002631", "GO:0009583"], [
        ("opto_chr2_473nm_blue", "473-nm Blue-Light Fiber Cannula ChR2 Excitation", {"mode": "blue_cone"}),
        ("opto_chrimson_635nm_red", "635-nm Red-Shifted Fiber Cannula ChrimsonR Excitation", {"mode": "red_cone"}),
        ("opto_enphr3_590nm_sil", "590-nm Amber-Light Halorhodopsin eNpHR3.0 Silencing", {"mode": "red_cone"}),
        ("opto_archt_532nm_pump", "532-nm Green-Light Archaerhodopsin Proton-Pump Silencing", {"mode": "blue_cone"}),
        ("opto_gtacr1_anion_inh", "Anion-Conducting GtACR1 Light-Gated Chloride Silencing", {"mode": "blue_cone"}),
        ("opto_jaws_deep_red_inh", "Deep-Red 635-nm Jaws Transcranial Neural Inhibition", {"mode": "red_cone"}),
        ("opto_chronos_ultrafast", "Ultrafast Chronos High-Frequency Spike-Train Driving", {"mode": "blue_cone"}),
        ("opto_ssfo_bistable_step", "Stabilized Step-Function Opsin Bistable Switch Cannula", {"mode": "blue_cone"}),
        ("opto_bilateral_dual_fib", "Dual-Hemisphere Implanted Optogenetic Fiber Cannula", {"mode": "blue_cone"}),
        ("opto_tapered_laminar_fb", "Tapered Depth-Selective Optical Fiber Micro-Light Delivery", {"mode": "red_cone"}),
        ("opto_wireless_muled", "Wireless Subcranial Micro-LED Optogenetic Implant", {"mode": "blue_cone"}),
        ("opto_terminal_proj_stim", "Axon-Terminal Pathway-Specific Optogenetic Photostimulation", {"mode": "red_cone"}),
        ("opto_closed_loop_seizure", "Closed-Loop Real-Time Optogenetic Seizure Abortion", {"mode": "red_cone"}),
        ("opto_2p_holographic_cgh", "Two-Photon Holographic Single-Neuron Optogenetic Spot", {"mode": "red_cone"}),
        ("opto_engram_reactivation", "Fear-Memory Engram Optogenetic Artificial Recall", {"mode": "blue_cone"}),
        ("opto_vta_da_self_stim", "VTA Dopamine Optogenetic Intracranial Self-Stimulation", {"mode": "blue_cone"}),
        ("opto_upconversion_nir", "Near-Infrared Upconversion Nanoparticle Deep Optogenetics", {"mode": "red_cone"}),
        ("opto_chr2_bilayer_pore", "Channelrhodopsin-2 Light-Gated Cation Pore in Bilayer", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_chrimson_bilayer", "Red-Shifted ChrimsonR 7-TM Opsin Channel in Bilayer", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_enphr_cl_pump_mem", "Halorhodopsin Light-Driven Chloride Pump in Bilayer", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_gtacr_bilayer_cl", "GtACR2 Light-Gated Anion Shunting Channel in Bilayer", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_optoxr_gpcr_mem", "Chimeric OptoXR Light-Activated GPCR in Bilayer", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_bistable_parapin", "Parapinopsin Bistable Gi/o Presynaptic Silencing Opsin", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_chrmine_ultrasens", "Ultrasensitive ChRmine High-Photocurrent Bilayer Opsin", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
        ("opto_soma_targeted_st", "Kv2.1 Soma-Targeted Opsin Restricting Axonal Crosstalk", {"mode": "opsin_bilayer", "category": "receptors-membranes"}),
    ], g)); g += 1

    # 30. GCaMP Two-Photon Calcium Imaging Traces (25)
    items.extend(_mk_group("30_gcamp_2p_calcium", "Optogenetics, Imaging & Electrophysiology", "labware-assays",
        ["GCaMP", "two-photon", "calcium imaging", "dF/F", "optical physiology"], ["OBI:0000185", "EDAM:topic_3382"], [
        ("ca2p_gcamp8f_fast_trace", "jGCaMP8f Ultrafast Single-Spike Calcium dF/F Traces", {"mode": "traces"}),
        ("ca2p_gcamp8m_medium", "jGCaMP8m High-SNR Cortical Population Calcium Traces", {"mode": "traces"}),
        ("ca2p_gcamp8s_sensitive", "jGCaMP8s High-Sensitivity Sparse-Firing Calcium Traces", {"mode": "traces"}),
        ("ca2p_jrgeco1a_red_shift", "Red-Shifted jRGECO1a Deep-Layer Calcium dF/F Traces", {"mode": "traces"}),
        ("ca2p_dual_color_exc_inh", "Dual-Color Excitatory-Inhibitory Population Ca2+ Traces", {"mode": "traces"}),
        ("ca2p_spike_deconvolve", "OASIS Calcium-Transient to Spike-Rate Deconvolution", {"mode": "traces"}),
        ("ca2p_dendritic_spine_ca", "Single-Spine NMDAR-Mediated Microdomain Ca2+ Transient", {"mode": "traces"}),
        ("ca2p_astrocyte_microdom", "Astrocytic Membrane-Tethered Lck-GCaMP Ca2+ Traces", {"mode": "traces"}),
        ("ca2p_neuropil_subtract", "Soma-Minus-Neuropil Ring Corrected dF/F0 Trace", {"mode": "traces"}),
        ("ca2p_orientation_tuning", "V1 Drifting-Grating Stimulus-Locked Calcium Responses", {"mode": "traces"}),
        ("ca2p_place_field_lap", "Virtual-Reality Track CA1 Place-Cell Calcium Transients", {"mode": "traces"}),
        ("ca2p_voltage_gevi_voltr", "Ultrafast Genetically Encoded Voltage Indicator Trace", {"mode": "traces"}),
        ("ca2p_iglusnfr_glutamate", "iGluSnFR3 Millisecond Synaptic Glutamate Release Trace", {"mode": "traces"}),
        ("ca2p_grab_da_dopamine", "GRAB-DA Striatal Reward Dopamine Fluorescence Trace", {"mode": "traces"}),
        ("ca2p_mesoscope_wide_fov", "Two-Photon Mesoscope Multi-Area Cortical Imaging FOV", {"mode": "2p_field"}),
        ("ca2p_cranial_window_obj", "Chronic Cranial-Window Water-Immersion 2P Objective", {"mode": "2p_field"}),
        ("ca2p_three_photon_1300", "Three-Photon 1300-nm Deep Subcortical Hippocampal FOV", {"mode": "2p_field"}),
        ("ca2p_resonant_galvo_fov", "30-Hz Resonant-Galvo Raster-Scanned Cortical 2P Field", {"mode": "2p_field"}),
        ("ca2p_adaptive_optics_2p", "Adaptive-Optics Aberration-Corrected Deep 2P Imaging", {"mode": "2p_field"}),
        ("ca2p_bessel_volumetric", "Bessel-Beam Extended-Depth Volumetric 2P Imaging FOV", {"mode": "2p_field"}),
        ("ca2p_all_optical_2p_slm", "All-Optical Simultaneous 2P Imaging and Holography", {"mode": "2p_field"}),
        ("ca2p_light_sheet_zebra", "Whole-Brain Light-Sheet Larval Zebrafish Calcium FOV", {"mode": "2p_field"}),
        ("ca2p_awake_treadmill", "Awake Head-Fixed Locomotion 2P Cortical Calcium Field", {"mode": "2p_field"}),
        ("ca2p_longitudinal_days", "Chronic Multi-Week Longitudinal ROI Tracking 2P FOV", {"mode": "2p_field"}),
        ("ca2p_synaptic_boutons", "Thalamocortical L1 Axonal Bouton 2P Calcium Field", {"mode": "2p_field"}),
    ], g)); g += 1

    # 31. Patch-Clamp Whole-Cell Glass Micropipette (uses lipid_bilayer!) (25)
    items.extend(_mk_group("31_patch_clamp_micropipette", "Optogenetics, Imaging & Electrophysiology", "labware-assays",
        ["patch-clamp", "micropipette", "whole-cell", "gigaseal", "electrophysiology"], ["OBI:0000854", "EDAM:topic_3304"], [
        ("pc_whole_cell_current", "Whole-Cell Current-Clamp Glass Micropipette Recording", {"mode": "whole_cell"}),
        ("pc_whole_cell_voltage", "Whole-Cell Voltage-Clamp Na+/K+ Step Current Trace", {"mode": "voltage_clamp"}),
        ("pc_cell_attached_loose", "Cell-Attached Non-Invasive Single-Unit Spike Patch", {"mode": "cell_attached"}),
        ("pc_perforated_gramicidin", "Gramicidin Perforated-Patch Intact Chloride Recording", {"mode": "whole_cell"}),
        ("pc_inside_out_excised", "Inside-Out Excised Membrane Patch on Lipid Bilayer", {"mode": "inside_out", "category": "receptors-membranes"}),
        ("pc_outside_out_agonist", "Outside-Out Excised Patch Rapid Agonist Application", {"mode": "outside_out", "category": "receptors-membranes"}),
        ("pc_single_channel_open", "Single Ion-Channel Unitary Open-Close Step Recording", {"mode": "inside_out", "category": "receptors-membranes"}),
        ("pc_dual_paired_synapse", "Dual-Pipette Connected Pyramidal-Interneuron Pair Patch", {"mode": "whole_cell"}),
        ("pc_dendritic_patch_l5", "Subcellular Apical Dendrite Patch-Clamp Recording", {"mode": "whole_cell"}),
        ("pc_axonal_bleb_patch", "Cut-Axon Bleb Whole-Cell Patch-Clamp Recording", {"mode": "voltage_clamp"}),
        ("pc_in_vivo_2p_shadow", "In Vivo Two-Photon Shadow-Guided Whole-Cell Patch", {"mode": "whole_cell"}),
        ("pc_patch_seq_transcript", "Patch-Seq Electrophysiology-Transcriptomics Aspiration", {"mode": "whole_cell"}),
        ("pc_automated_autopatcher", "Robotic Blind In Vivo Autopatcher Gigaseal Clamp", {"mode": "voltage_clamp"}),
        ("pc_dynamic_clamp_cond", "Real-Time Dynamic-Clamp Synthetic Conductance Injection", {"mode": "whole_cell"}),
        ("pc_mini_epsc_ttx_clamp", "Voltage-Clamp TTX Miniature EPSC Quantal Analysis", {"mode": "voltage_clamp"}),
        ("pc_ampa_nmda_ratio_vc", "Dual-Holding -70/+40 mV AMPA-to-NMDA Ratio Clamp", {"mode": "voltage_clamp"}),
        ("pc_series_resist_comp", "Whole-Cell Series Resistance and Capacitance Compensation", {"mode": "voltage_clamp"}),
        ("pc_biocytin_fill_morph", "Intracellular Biocytin Dye Filling for 3D Morphology", {"mode": "whole_cell"}),
        ("pc_brain_slice_acsf", "Acute Brain-Slice Submerged Perfused Patch Recording", {"mode": "whole_cell"}),
        ("pc_human_resected_slice", "Human Neurosurgical Resected Cortical Slice Patch", {"mode": "whole_cell"}),
        ("pc_nucleated_patch_fast", "Nucleated Outside-Out Patch Ultrafast Piezo Perfusion", {"mode": "outside_out", "category": "receptors-membranes"}),
        ("pc_calyx_held_presyn", "Presynaptic Calyx of Held Giant Terminal Patch-Clamp", {"mode": "voltage_clamp"}),
        ("pc_planar_automated_chip", "Planar Silicon-Aperture Automated Patch-Clamp Screening", {"mode": "inside_out", "category": "receptors-membranes"}),
        ("pc_iv_curve_rectify", "Voltage-Clamp Step Family Current-Voltage Profiling", {"mode": "voltage_clamp"}),
        ("pc_fi_excitability_ramp", "Current-Clamp Depolarizing Step Firing-Frequency Curve", {"mode": "whole_cell"}),
    ], g)); g += 1

    # 32. Spike-Sorting Waveforms & Raster Plots (25)
    items.extend(_mk_group("32_spike_waveforms_raster", "Optogenetics, Imaging & Electrophysiology", "signaling-arrows",
        ["spike sorting", "raster plot", "PSTH", "single unit", "electrophysiology"], ["EDAM:topic_3304", "OBI:0000070"], [
        ("spk_sorted_biphasic_pca", "Spike-Sorted Single-Unit Waveforms and PCA Clusters", {"mode": "waveforms"}),
        ("spk_regular_vs_fast_wf", "Broad Regular-Spiking vs Narrow Fast-Spiking Waveforms", {"mode": "waveforms"}),
        ("spk_tetrode_triangul", "Four-Channel Tetrode Amplitude-Cluster Spike Sorting", {"mode": "waveforms"}),
        ("spk_template_matching", "Drift-Corrected Dense-Probe Template Matching Sort", {"mode": "waveforms"}),
        ("spk_isi_refractory_qc", "Inter-Spike Interval Refractory-Period Purity QC", {"mode": "waveforms"}),
        ("spk_burst_attenuating", "Complex-Spike Attenuating Burst Waveform Cluster", {"mode": "waveforms"}),
        ("spk_triphasic_axonal", "Triphasic Positive-First Axonal Fiber Spike Waveform", {"mode": "waveforms"}),
        ("spk_crosscorr_monosyn", "Putative Monosynaptic Excitatory Cross-Correlogram", {"mode": "waveforms"}),
        ("spk_drift_tracking_umap", "Chronic Probe Tissue-Drift Spike Waveform Tracking", {"mode": "waveforms"}),
        ("spk_overlapping_deconv", "Synchronous Overlapping-Spike Deconvolution Sorting", {"mode": "waveforms"}),
        ("spk_optotag_wf_match", "Light-Evoked vs Spontaneous Optotagged Waveform Match", {"mode": "waveforms"}),
        ("spk_isolation_distance", "Mahalanobis Cluster Isolation-Distance Quality Metric", {"mode": "waveforms"}),
        ("spk_multiunit_mua_thresh", "High-Pass Threshold-Crossing Multi-Unit Spike Cloud", {"mode": "waveforms"}),
        ("spk_raster_psth_evoked", "Multi-Trial Stimulus-Aligned Spike Raster and PSTH", {"mode": "raster"}),
        ("spk_raster_suppression", "Inhibitory Stimulus-Evoked Firing-Rate Suppression Raster", {"mode": "raster"}),
        ("spk_raster_delay_persist", "Working-Memory Persistent Delay-Period Spike Raster", {"mode": "raster"}),
        ("spk_raster_motor_reach", "Movement-Onset Aligned M1 Directional Tuning Raster", {"mode": "raster"}),
        ("spk_raster_reward_rpe", "Midbrain Dopamine Reward-Cue Phasic Burst Raster", {"mode": "raster"}),
        ("spk_raster_optotag_lat", "Short-Latency 2-ms Optotagging Pulse-Locked Raster", {"mode": "raster"}),
        ("spk_raster_population_ens", "Simultaneous Multi-Neuron Assembly Replay Raster", {"mode": "raster"}),
        ("spk_raster_adaptation", "Sustained-Stimulus Spike-Frequency Adaptation Raster", {"mode": "raster"}),
        ("spk_raster_phase_locked", "Theta-Oscillation Phase-Locked Neuronal Firing Raster", {"mode": "raster"}),
        ("spk_raster_fano_quench", "Stimulus-Induced Trial-to-Trial Fano-Factor Quenching", {"mode": "raster"}),
        ("spk_raster_auditory_click", "Auditory Click-Train Precision Phase-Locked Raster", {"mode": "raster"}),
        ("spk_raster_ramping_decis", "Evidence-Accumulation Ramping Decision-Making PSTH", {"mode": "raster"}),
    ], g)); g += 1

    # 33. Action Potential Hodgkin-Huxley & Postsynaptic Traces (25)
    items.extend(_mk_group("33_action_potential_phase", "Optogenetics, Imaging & Electrophysiology", "signaling-arrows",
        ["action potential", "Hodgkin-Huxley", "EPSC", "paired-pulse", "membrane potential"], ["GO:0019228", "EDAM:topic_3304"], [
        ("ap_hh_canonical_conduct", "Hodgkin-Huxley Action Potential with gNa and gK Curves", {"mode": "ap"}),
        ("ap_threshold_all_none", "All-or-None Depolarization Threshold Action Potential", {"mode": "ap"}),
        ("ap_refractory_abs_rel", "Absolute and Relative Refractory Period Phase Profile", {"mode": "ap"}),
        ("ap_fast_ahp_bk_kv3", "Fast Afterhyperpolarization Mediated by BK and Kv3", {"mode": "ap"}),
        ("ap_medium_slow_ahp_sk", "Slow Calcium-Activated SK-Channel Afterhyperpolarization", {"mode": "ap"}),
        ("ap_cardiac_vs_neuronal", "Broad Calcium-Shoulder vs Sharp Neuronal Action Potential", {"mode": "ap"}),
        ("ap_dendritic_plateau", "Distal Apical Dendritic Calcium-Plateau Action Potential", {"mode": "ap"}),
        ("ap_subthreshold_epsp", "Subthreshold Excitatory Postsynaptic Potential Summation", {"mode": "ap"}),
        ("ap_shunting_ipsp_veto", "Perisomatic GABAergic Shunting Inhibition Waveform", {"mode": "ap"}),
        ("ap_rebound_post_inhib", "Post-Inhibitory Hyperpolarization Sag and Rebound Spike", {"mode": "ap"}),
        ("ap_ttx_nav_blockade", "Tetrodotoxin Nav Blockade Abolishing Upstroke Peak", {"mode": "ap"}),
        ("ap_tea_kv_broadening", "TEA Potassium-Channel Blockade Broadening Repolarization", {"mode": "ap"}),
        ("ap_resurgent_sodium", "Cerebellar Purkinje Resurgent Sodium Tail Current", {"mode": "ap"}),
        ("ap_paired_pulse_facil", "Presynaptic Paired-Pulse Facilitation Low-Pr EPSC Trace", {"mode": "paired_pulse"}),
        ("ap_paired_pulse_depress", "High-Release-Probability Paired-Pulse Depression EPSC", {"mode": "paired_pulse"}),
        ("ap_ampa_fast_nmda_slow", "Dual-Component Fast AMPA and Slow NMDA EPSC Decay", {"mode": "paired_pulse"}),
        ("ap_gaba_ipsc_outward", "GABA-A Inhibitory Postsynaptic Current Decay Kinetics", {"mode": "paired_pulse"}),
        ("ap_short_term_augment", "High-Frequency Tetanus Short-Term Synaptic Augmentation", {"mode": "paired_pulse"}),
        ("ap_vesicle_rrp_deplete", "Readily Releasable Pool Depletion Cumulative EPSC", {"mode": "paired_pulse"}),
        ("ap_cb1_dsi_suppression", "Depolarization-Induced Suppression of Inhibition IPSC", {"mode": "paired_pulse"}),
        ("ap_post_tetanic_potent", "Post-Tetanic Potentiation Residual-Ca2+ EPSC Boost", {"mode": "paired_pulse"}),
        ("ap_field_fepsp_slope", "Hippocampal Stratum Radiatum Field EPSP LTP Slope", {"mode": "paired_pulse"}),
        ("ap_mini_quantal_amp", "Spontaneous Quantal Miniature Postsynaptic Current", {"mode": "paired_pulse"}),
        ("ap_asynch_release_tail", "Delayed Asynchronous Release Post-Train Current Tail", {"mode": "paired_pulse"}),
        ("ap_nmj_endplate_epp", "Neuromuscular Endplate Potential Quantal Content Trace", {"mode": "paired_pulse"}),
    ], g)); g += 1

    # 34. Miniature Microendoscope & Fiber Photometry (25)
    items.extend(_mk_group("34_miniscope_photometry", "Optogenetics, Imaging & Electrophysiology", "labware-assays",
        ["microendoscope", "GRIN lens", "fiber photometry", "isosbestic", "calcium imaging"], ["OBI:0000185", "EDAM:topic_3382"], [
        ("mep_head_mounted_1p", "Head-Mounted Miniature 1P Fluorescence Microendoscope", {"mode": "microendoscope"}),
        ("mep_grin_deep_hipp", "Implanted Deep-Brain GRIN Relay Lens Microendoscope", {"mode": "microendoscope"}),
        ("mep_dual_channel_cmos", "Dual-Color Excitation-Emission Miniature Microendoscope", {"mode": "microendoscope"}),
        ("mep_wireless_logger", "Wire-Free Onboard-Storage Miniature Microendoscope", {"mode": "microendoscope"}),
        ("mep_2p_miniaturized", "Head-Mounted Fiber-Coupled Two-Photon Mini-Microscope", {"mode": "microendoscope"}),
        ("mep_electrotunable_z", "Electrotunable Liquid-Lens Multi-Plane Microendoscope", {"mode": "microendoscope"}),
        ("mep_prism_grin_column", "Microprism-Coupled GRIN Lens Cortical-Column Scope", {"mode": "microendoscope"}),
        ("mep_combined_opto_scope", "Simultaneous Optogenetic-Stimulation Microendoscope", {"mode": "microendoscope"}),
        ("mep_widefield_macro_1p", "Mesoscale Widefield Transcranial Cortex Macro-Imager", {"mode": "microendoscope"}),
        ("mep_striatum_d1_d2_fov", "Deep Striatal D1/D2 MSN GRIN Lens Microendoscope", {"mode": "microendoscope"}),
        ("mep_amygdala_fear_grin", "Basolateral Amygdala Deep GRIN Microendoscope Rig", {"mode": "microendoscope"}),
        ("mep_hypothalamus_social", "Ventromedial Hypothalamus Freely-Moving Scope Rig", {"mode": "microendoscope"}),
        ("mep_ephys_hybrid_scope", "Hybrid Silicon-Probe and Miniature Microendoscope", {"mode": "microendoscope"}),
        ("fp_dual_470_405_iso", "Dual-Wavelength 470/405-nm Isosbestic Fiber Photometry", {"mode": "photometry"}),
        ("fp_grab_da_nacc_reward", "Nucleus Accumbens Dopamine Sensor Fiber Photometry", {"mode": "photometry"}),
        ("fp_grab_5ht_serotonin", "Prefrontal Serotonin Sensor Optical Fiber Photometry", {"mode": "photometry"}),
        ("fp_grab_ach_arousal", "Cortical Acetylcholine State-Transition Fiber Photometry", {"mode": "photometry"}),
        ("fp_grab_ne_locus_coer", "Locus Coeruleus Norepinephrine Release Fiber Photometry", {"mode": "photometry"}),
        ("fp_grab_ecb_endocannab", "Endocannabinoid 2-AG Sensor Dynamic Fiber Photometry", {"mode": "photometry"}),
        ("fp_multi_site_bundle", "Multi-Fiber Simultaneous 4-Region Network Photometry", {"mode": "photometry"}),
        ("fp_gcamp_bulk_axon", "Projection-Specific Axonal Bulk Calcium Photometry", {"mode": "photometry"}),
        ("fp_tdp_red_green_dual", "Simultaneous Green-Red Dual-Sensor Fiber Photometry", {"mode": "photometry"}),
        ("fp_wireless_telemetry", "Wireless Head-Mounted Photometry Telemetry Rig", {"mode": "photometry"}),
        ("fp_motion_artifact_corr", "Isosbestic 405-nm Motion-Artifact Regressed Photometry", {"mode": "photometry"}),
        ("fp_sleep_wake_orexin", "Hypothalamic Orexin Sleep-Wake State Fiber Photometry", {"mode": "photometry"}),
    ], g)); g += 1

    # 35. High-Density Silicon Neural Probes (ZERO trademark leaks!) (25)
    items.extend(_mk_group("35_silicon_neural_probe", "Neural Probes, BCI & Organoids", "labware-assays",
        ["silicon neural probe", "CMOS probe", "laminar recording", "LFP", "extracellular"], ["OBI:0000968", "EDAM:topic_3304"], [
        ("silp_hd_cmos_single", "High-Density Single-Shank CMOS Silicon Neural Probe", {"mode": "single_shank"}),
        ("silp_hd_laminar_l1_l6", "Trans-Laminar L1-to-L6 Silicon Probe Depth Array", {"mode": "single_shank"}),
        ("silp_hd_checkerboard", "Checkerboard Micro-Pad High-Density Silicon Probe", {"mode": "single_shank"}),
        ("silp_hd_chronic_implant", "Chronic Head-Fixed Implantable Silicon Neural Probe", {"mode": "single_shank"}),
        ("silp_hd_optoelectrode", "Integrated Waveguide Opto-Silicon Neural Probe", {"mode": "single_shank"}),
        ("silp_hd_deep_subcort", "10-mm Long-Shank Deep-Subcortical Silicon Probe", {"mode": "single_shank"}),
        ("silp_hd_nhp_reinforced", "Reinforced Primate-Length High-Density Silicon Probe", {"mode": "single_shank"}),
        ("silp_hd_pedot_coated", "Low-Impedance PEDOT-Coated Silicon Neural Probe", {"mode": "single_shank"}),
        ("silp_hd_headstage_asic", "Integrated Multiplexed-ASIC Silicon Probe Headstage", {"mode": "single_shank"}),
        ("silp_hd_csd_lfp_profile", "Current-Source-Density Laminar LFP Silicon Probe", {"mode": "single_shank"}),
        ("silp_hd_dual_shank_syn", "Dual-Shank Simultaneous Dual-Column Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_dual_ca1_ca3", "Dual-Shank Hippocampal CA1-CA3 Paired Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_dual_microfluid", "Dual-Shank Microfluidic Drug-Infusion Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_dual_stim_rec", "Dual-Shank Bidirectional Microstimulation Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_dual_spiro_bus", "Dual-Shank High-Channel Multiplexed Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_four_shank_cmos", "Four-Shank High-Density CMOS Silicon Neural Probe", {"mode": "multi_shank"}),
        ("silp_hd_four_shank_map", "Four-Shank Cortical Somatotopic Mapping Silicon Probe", {"mode": "multi_shank"}),
        ("silp_hd_four_shank_opt", "Four-Shank Micro-LED Optogenetic Silicon Probe Array", {"mode": "multi_shank"}),
        ("silp_hd_four_shank_tet", "Four-Shank Polytrode-Clustered Silicon Neural Probe", {"mode": "multi_shank"}),
        ("silp_hd_four_shank_3d", "Multi-Shank Volumetric 3D Silicon Electrode Comb", {"mode": "multi_shank"}),
        ("silp_hd_flex_polymer", "Ultrathin Flexible Polyimide Multi-Shank Neural Probe", {"mode": "multi_shank"}),
        ("silp_hd_biocompat_mesh", "Syringe-Injectable Ultraflexible Mesh Neural Probe", {"mode": "dual_shank"}),
        ("silp_hd_organoid_shank", "Micro-Scale Silicon Probe for Brain Organoid Recording", {"mode": "single_shank"}),
        ("silp_hd_spinal_probe", "Spinal-Cord Motion-Tolerant High-Density Silicon Probe", {"mode": "dual_shank"}),
        ("silp_hd_brainstem_probe", "Deep Brainstem Autonomic High-Density Silicon Probe", {"mode": "single_shank"}),
    ], g)); g += 1

    # 36. Planar Penetrating Microelectrode Arrays & Microwire Brushes (25)
    items.extend(_mk_group("36_planar_microelectrode_array", "Neural Probes, BCI & Organoids", "clinical-medical",
        ["microelectrode array", "silicon needle array", "intracortical BCI", "microwire", "neural interface"], ["OBI:0000968", "NCIT:C16538"], [
        ("mea_10x10_canonical", "Standard Planar Silicon Bed-of-Nails Microelectrode Array", {"mode": "planar"}),
        ("mea_motor_cortex_bci", "Primary Motor Cortex Intracortical Silicon Needle BCI Array", {"mode": "planar"}),
        ("mea_s1_icms_feedback", "Somatosensory S1 Tactile-Feedback ICMS Needle Array", {"mode": "planar"}),
        ("mea_v1_visual_prosthes", "Visual Cortex V1 Phosphene-Prosthesis Microelectrode Array", {"mode": "planar"}),
        ("mea_speech_ventral_m1", "Ventral Sensorimotor Speech-Decoding Intracortical Array", {"mode": "planar"}),
        ("mea_irox_stim_tips", "Iridium-Oxide Charge-Injection Silicon Electrode Array", {"mode": "planar"}),
        ("mea_pt_black_record", "Low-Impedance Platinum-Tip Recording Microelectrode Array", {"mode": "planar"}),
        ("mea_parylene_insulated", "Parylene-C Insulated Chronic Silicon Microelectrode Array", {"mode": "planar"}),
        ("mea_wireless_pedestal", "Wireless Transcutaneous Telemetry Intracortical BCI Array", {"mode": "planar"}),
        ("mea_high_density_400", "High-Density 200-Micron Pitch Silicon Microelectrode Array", {"mode": "planar"}),
        ("mea_slanted_sciatic", "Slanted-Length Peripheral Nerve Silicon Electrode Array", {"mode": "slanted"}),
        ("mea_slanted_dorsal_root", "Slanted Dorsal-Root-Ganglion Sensory Microelectrode Array", {"mode": "slanted"}),
        ("mea_slanted_laminar_ctx", "Depth-Graded Slanted Cortical Laminar Needle Array", {"mode": "slanted"}),
        ("mea_slanted_median_nv", "Slanted Median-Nerve Bidirectional Prosthetic Array", {"mode": "slanted"}),
        ("mea_slanted_vagus_nv", "Slanted Autonomic Vagus-Nerve Microelectrode Array", {"mode": "slanted"}),
        ("mea_slanted_spinal_int", "Intraspinal Slanted Microstimulation Electrode Array", {"mode": "slanted"}),
        ("mea_microwire_bundle", "Penetrating Flexible Polymer Microwire Thread Array", {"mode": "microwire"}),
        ("mea_carbon_fiber_micro", "Subcellular-Diameter Carbon-Fiber Microwire Array", {"mode": "microwire"}),
        ("mea_tungsten_fixed_arr", "Chronic Stereotaxic Tungsten Microwire Brush Array", {"mode": "microwire"}),
        ("mea_microdrive_tetrode", "Adjustable Hyperdrive Movable Tetrode Microwire Array", {"mode": "microwire"}),
        ("mea_hydrogel_coated_mw", "Anti-Gliosis Hydrogel-Coated Microwire Neural Array", {"mode": "microwire"}),
        ("mea_silicon_carbide_mw", "Amorphous Silicon-Carbide Ultrastable Microwire Array", {"mode": "microwire"}),
        ("mea_cmos_bundle_bond", "CMOS-Bonded High-Channel Microwire Bundle Interface", {"mode": "microwire"}),
        ("mea_shape_memory_mw", "Tissue-Softening Shape-Memory Polymer Thread Array", {"mode": "microwire"}),
        ("mea_glaucoma_optic_mw", "Optic-Nerve Intraneural Penetrating Microwire Array", {"mode": "microwire"}),
    ], g)); g += 1

    # 37. Flexible Cortical ECoG Grids & Endovascular Arrays (25)
    items.extend(_mk_group("37_flexible_ecog_grid", "Neural Probes, BCI & Organoids", "clinical-medical",
        ["ECoG", "electrocorticography", "flexible grid", "subdural", "stent-electrode"], ["NCIT:C16538", "OBI:0000968"], [
        ("ecog_hd_subdural_grid", "High-Density Conformable Subdural Cortical ECoG Grid", {"mode": "ecog"}),
        ("ecog_micro_thin_film", "Ultrathin Polyimide Micro-ECoG Cortical Sheet Array", {"mode": "ecog"}),
        ("ecog_speech_vsmc_grid", "Ventral Sensorimotor Speech-Synthesis Micro-ECoG Grid", {"mode": "ecog"}),
        ("ecog_epilepsy_seizure", "Presurgical Epilepsy Seizure-Focus Mapping ECoG Grid", {"mode": "ecog"}),
        ("ecog_transparent_graphene", "Optically Transparent Graphene-PEDOT Micro-ECoG Grid", {"mode": "ecog"}),
        ("ecog_epidural_chronic", "Chronic Minimally-Invasive Epidural Cortical ECoG Grid", {"mode": "ecog"}),
        ("ecog_interhemispheric", "Dual-Sided Interhemispheric Falx Cortical ECoG Strip", {"mode": "ecog"}),
        ("ecog_motor_imagery_bci", "Sensorimotor Mu-Beta Rhythm Decoding ECoG BCI Grid", {"mode": "ecog"}),
        ("ecog_high_gamma_70_150", "Broadband High-Gamma 70-150 Hz Mapping ECoG Array", {"mode": "ecog"}),
        ("ecog_wireless_cranial", "Fully-Implantable Wireless Cranial-Flush ECoG Array", {"mode": "ecog"}),
        ("ecog_perforated_csf_grid", "Perforated Mesh-Substrate CSF-Permeable ECoG Grid", {"mode": "ecog"}),
        ("ecog_active_mux_transist", "Active Multiplexed Organic-Transistor Micro-ECoG Grid", {"mode": "ecog"}),
        ("ecog_auditory_stg_grid", "Superior Temporal Gyrus Speech-Perception ECoG Grid", {"mode": "ecog"}),
        ("ecog_spinal_epidural", "Flexible Epidural Spinal-Cord Stimulation Paddle Grid", {"mode": "ecog"}),
        ("ecog_awake_language_map", "Intraoperative Awake Language-Mapping Cortical ECoG", {"mode": "ecog"}),
        ("ecog_pedot_pss_organic", "Low-Impedance PEDOT:PSS Conformal Surface ECoG Array", {"mode": "ecog"}),
        ("ecog_biodegradable_temp", "Bioresorbable Transient Post-Surgical ECoG Monitor", {"mode": "ecog"}),
        ("ecog_endovasc_stent_sinus", "Endovascular Superior-Sagittal-Sinus Stent-Electrode", {"mode": "stent_electrode"}),
        ("ecog_endovasc_motor_bci", "Transvenous Endovascular Motor-Intent BCI Stent Array", {"mode": "stent_electrode"}),
        ("ecog_endovasc_endothel", "Endothelialized Chronic Intravascular Electrode Mesh", {"mode": "stent_electrode"}),
        ("ecog_endovasc_stim_lead", "Endovascular Cortical Venous Microstimulation Stent", {"mode": "stent_electrode"}),
        ("ecog_endovasc_deep_vein", "Internal Cerebral Vein Deep-Brain Endovascular Array", {"mode": "stent_electrode"}),
        ("ecog_endovasc_epilepsy", "Minimally-Invasive Endovascular Seizure-Sensing Stent", {"mode": "stent_electrode"}),
        ("ecog_endovasc_catheter", "Microcatheter-Delivered Self-Expanding Neural Stent", {"mode": "stent_electrode"}),
        ("ecog_endovasc_bilateral", "Bilateral Transverse-Sinus Endovascular EEG Stent", {"mode": "stent_electrode"}),
    ], g)); g += 1

    # 38. EEG 10-20 Montage Caps & Scalp Topography (25)
    items.extend(_mk_group("38_eeg_10_20_cap", "Neural Probes, BCI & Organoids", "clinical-medical",
        ["EEG", "10-20 montage", "scalp cap", "topography", "ERP", "oscillations"], ["OBI:0000968", "NCIT:C38054"], [
        ("eeg_10_20_standard_19ch", "International 10-20 Standard 19-Channel EEG Montage", {"mode": "montage"}),
        ("eeg_10_10_64ch_cap", "Extended 10-10 64-Channel High-Density EEG Cap", {"mode": "hd_eeg"}),
        ("eeg_128ch_source_local", "128-Channel High-Density Source-Localization EEG Cap", {"mode": "hd_eeg"}),
        ("eeg_dry_electrode_bci", "Dry-Pin Ambulatory Consumer-Grade Research EEG Cap", {"mode": "montage"}),
        ("eeg_polysomnography_slp", "Clinical Polysomnography Sleep-Staging EEG Montage", {"mode": "montage"}),
        ("eeg_neonatal_aeeg_cap", "Neonatal Reduced-Montage Amplitude-Integrated EEG Cap", {"mode": "montage"}),
        ("eeg_simultaneous_fmri", "MR-Compatible Simultaneous EEG-fMRI Recording Cap", {"mode": "hd_eeg"}),
        ("eeg_fnirs_hybrid_cap", "Hybrid Optical fNIRS and Electrical EEG Scalp Cap", {"mode": "hd_eeg"}),
        ("eeg_tms_compatible_cap", "Low-Profile TMS-Compatible Perturbational EEG Cap", {"mode": "montage"}),
        ("eeg_occipital_alpha_map", "Eyes-Closed Occipital Alpha 10-Hz Scalp Topomap", {"mode": "topomap"}),
        ("eeg_frontal_theta_map", "Frontal-Midline Theta Cognitive-Control Scalp Topomap", {"mode": "topomap"}),
        ("eeg_motor_mu_erd_map", "Sensorimotor Mu-Rhythm Desynchronization Topomap", {"mode": "topomap"}),
        ("eeg_p300_parietal_erp", "Parietal P300 Oddball Attention-BCI Scalp Topomap", {"mode": "topomap"}),
        ("eeg_n400_semantic_map", "Centroparietal N400 Semantic-Mismatch ERP Topomap", {"mode": "topomap"}),
        ("eeg_ern_error_front_map", "Error-Related Negativity Frontocentral Scalp Topomap", {"mode": "topomap"}),
        ("eeg_ssvep_visual_bci", "Occipital SSVEP Frequency-Tagged Visual BCI Topomap", {"mode": "topomap"}),
        ("eeg_focal_epilepsy_map", "Left-Temporal Focal Interictal Spike Dipole Topomap", {"mode": "topomap"}),
        ("eeg_alpha_asymmetry_map", "Frontal Alpha Asymmetry Affective Scalp Topomap", {"mode": "topomap"}),
        ("eeg_delta_05_4hz_band", "Slow-Wave Delta 0.5-4 Hz Sleep EEG Oscillation Cap", {"mode": "band_wave"}),
        ("eeg_theta_4_8hz_band", "Hippocampal-Frontal Theta 4-8 Hz EEG Rhythm Cap", {"mode": "band_wave"}),
        ("eeg_alpha_8_12hz_band", "Posterior Dominant Alpha 8-12 Hz EEG Rhythm Cap", {"mode": "band_wave"}),
        ("eeg_beta_13_30hz_band", "Sensorimotor Beta 13-30 Hz EEG Oscillation Cap", {"mode": "band_wave"}),
        ("eeg_gamma_30_80hz_band", "High-Frequency Gamma 30-80 Hz Binding EEG Cap", {"mode": "band_wave"}),
        ("eeg_laplacian_csd_ref", "Surface-Laplacian Current-Source-Density EEG Montage", {"mode": "hd_eeg"}),
        ("eeg_ear_mobile_bci", "In-Ear Wearable Low-Channel Sleep and BCI EEG Node", {"mode": "band_wave"}),
    ], g)); g += 1

    # 39. Closed-Loop BCI Decoders & Neuromodulation (25)
    items.extend(_mk_group("39_bci_closed_loop_decoder", "Neural Probes, BCI & Organoids", "clinical-medical",
        ["BCI", "closed-loop", "neural decoder", "neuroprosthetics", "DBS"], ["NCIT:C16538", "EDAM:topic_3474"], [
        ("bci_closed_loop_cursor", "Closed-Loop Intracortical 2D Cursor-Control BCI", {"mode": "prosthetic"}),
        ("bci_robotic_arm_reach", "Multi-DOF Robotic Prosthetic Arm Reaching BCI Loop", {"mode": "prosthetic"}),
        ("bci_bidirectional_touch", "Bidirectional Motor-Decode and Tactile-Feedback BCI", {"mode": "prosthetic"}),
        ("bci_speech_phoneme_dec", "Real-Time Neural Speech-to-Text Phoneme BCI Decoder", {"mode": "prosthetic"}),
        ("bci_handwriting_latent", "Attempted-Handwriting RNN Latent-State BCI Decoder", {"mode": "prosthetic"}),
        ("bci_kalman_velocity_dec", "ReFIT Kalman-Filter Continuous Velocity BCI Decoder", {"mode": "prosthetic"}),
        ("bci_manifold_alignment", "Cross-Day Latent Neural Manifold Alignment BCI", {"mode": "prosthetic"}),
        ("bci_spinal_bridge_gait", "Brain-Spine Digital-Bridge Walking Restoration BCI", {"mode": "prosthetic"}),
        ("bci_fes_hand_reanim", "Functional Electrical Stimulation Hand-Grasp BCI", {"mode": "prosthetic"}),
        ("bci_ssvep_speller_loop", "Non-Invasive SSVEP Rapid Matrix-Speller BCI Loop", {"mode": "prosthetic"}),
        ("bci_motor_imagery_rehab", "Post-Stroke Motor-Imagery Exoskeleton Rehab BCI", {"mode": "prosthetic"}),
        ("bci_shared_autonomy_ai", "AI-Assisted Shared-Autonomy Prosthetic Grasping BCI", {"mode": "prosthetic"}),
        ("bci_retinal_visual_enc", "Camera-to-Retinal/V1 Spiking-Encoder Visual BCI", {"mode": "prosthetic"}),
        ("bci_adaptive_dbs_pd", "Adaptive Beta-Sensing Closed-Loop Parkinson DBS", {"mode": "dbs"}),
        ("bci_responsive_epilepsy", "Responsive Cortical-Stimulation Seizure-Aborting BCI", {"mode": "dbs"}),
        ("bci_depression_vc_vs", "Biomarker-Guided Closed-Loop Depression DBS Loop", {"mode": "dbs"}),
        ("bci_essential_tremor_cl", "Cortical-Sensing On-Demand Thalamic Tremor DBS", {"mode": "dbs"}),
        ("bci_cochlear_auditory", "Multi-Channel Tonotopic Cochlear Implant Stimulator", {"mode": "dbs"}),
        ("bci_memory_prosthesis", "CA3-to-CA1 MIMO Hippocampal Memory-Prosthesis Loop", {"mode": "dbs"}),
        ("bci_vagus_closed_loop", "Physiology-Gated Closed-Loop Vagus Nerve Stimulation", {"mode": "dbs"}),
        ("bci_temporal_interf_ti", "Non-Invasive Temporal-Interference Deep-Brain Stim", {"mode": "dbs"}),
        ("bci_sleep_spindle_boost", "Phase-Locked Acoustic/Stim Sleep-Spindle Enhancer", {"mode": "dbs"}),
        ("bci_chronic_pain_acc", "Closed-Loop Orbitofrontal-ACC Chronic Pain DBS", {"mode": "dbs"}),
        ("bci_charge_balanced_bi", "Biphasic Charge-Balanced Safe Neural Microstimulation", {"mode": "dbs"}),
        ("bci_low_power_edge_asic", "On-Chip Ultra-Low-Power Edge Spike-Decoding BCI", {"mode": "dbs"}),
    ], g)); g += 1

    # 40. Cortical-Striatal Brain Organoid Assembloids (25)
    items.extend(_mk_group("40_brain_organoid_assembloid", "Neural Probes, BCI & Organoids", "cells-immune",
        ["brain organoid", "assembloid", "cortical-striatal", "rosette", "iPSC"], ["CL:0000047", "UBERON:0000955"], [
        ("org_cortico_striatal_as", "Fused Human Cortical-Striatal Brain Organoid Assembloid", {"mode": "assembloid"}),
        ("org_pallial_subpallial", "Dorsal-Ventral Forebrain Interneuron-Migration Assembloid", {"mode": "assembloid"}),
        ("org_cortico_thalamic_as", "Reciprocal Cortico-Thalamic Organoid Assembloid Loop", {"mode": "assembloid"}),
        ("org_cortico_motor_spinal", "Cortico-Spinal-Muscle Neuromuscular 3-Part Assembloid", {"mode": "assembloid"}),
        ("org_midbrain_striatal", "Nigrostriatal Dopaminergic-Striatal Organoid Assembloid", {"mode": "assembloid"}),
        ("org_hipp_entorhinal_as", "Entorhinal-Hippocampal Trisynaptic Organoid Assembloid", {"mode": "assembloid"}),
        ("org_retino_thalamic_as", "Retinal-Thalamic Optic-Tract Organoid Assembloid", {"mode": "assembloid"}),
        ("org_timothy_syndrome_as", "Timothy-Syndrome Impaired Interneuron Migration Assembloid", {"mode": "assembloid"}),
        ("org_huntington_cstr_as", "Huntington Patient-iPSC Corticostriatal Assembloid", {"mode": "assembloid"}),
        ("org_phelan_mcdermid_as", "SHANK3-Deficient Corticostriatal Synaptic Assembloid", {"mode": "assembloid"}),
        ("org_neuroimmune_mg_as", "Microglia-Integrated Neuroimmune Cortical Assembloid", {"mode": "assembloid"}),
        ("org_vascularized_bbb_as", "Endothelial-Vascularized Perfused Brain Assembloid", {"mode": "assembloid"}),
        ("org_glioblastoma_invade", "Glioblastoma Tumor-Infiltrated Cortical Assembloid", {"mode": "assembloid"}),
        ("org_callosal_dual_ctx", "Bilateral Cortico-Cortical Commissural Organoid Assembloid", {"mode": "assembloid"}),
        ("org_optogenetic_circuit", "Optogenetically Driven Cortico-Striatal Assembloid", {"mode": "assembloid"}),
        ("org_dorsal_forebrain_vz", "Human Dorsal Forebrain Organoid with VZ Rosettes", {"mode": "single_organoid"}),
        ("org_cerebellar_purkinje", "Human iPSC-Derived Cerebellar Purkinje Organoid", {"mode": "single_organoid"}),
        ("org_midbrain_neuromel", "Substantia Nigra Neuromelanin-Producing Midbrain Organoid", {"mode": "single_organoid"}),
        ("org_choroid_csf_cyst", "CSF-Secreting Choroid Plexus Barrier Brain Organoid", {"mode": "single_organoid"}),
        ("org_myelinating_oligo", "Oligodendrocyte-Enriched Myelinating Cortical Organoid", {"mode": "single_organoid"}),
        ("org_mea_oscillation", "Planar MEA-Coupled Oscillatory Cortical Brain Organoid", {"mode": "single_organoid"}),
        ("org_alzheimer_3d_plaque", "3D Alzheimer Familial-Mutation Amyloid-Tau Organoid", {"mode": "single_organoid"}),
        ("org_microcephaly_zika", "Neurotropic-Infection Progenitor-Depleted Organoid", {"mode": "single_organoid"}),
        ("org_transplanted_in_vivo", "Host-Vascularized Transplanted Human Cortical Organoid", {"mode": "single_organoid"}),
        ("org_air_liquid_interface", "Air-Liquid Interface Long-Tract Sliced Brain Organoid", {"mode": "single_organoid"}),
    ], g)); g += 1

    return items


# ---------------------------------------------------------------------------
# Strict Geometry Bounds, Colorless Uniqueness, Lint & zstd -11 Writer
# ---------------------------------------------------------------------------

def _path_bbox(d: str) -> Tuple[float, float, float, float]:
    tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", d)
    xs: List[float] = []
    ys: List[float] = []
    cx, cy = 0.0, 0.0
    i = 0
    cmd = ""
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in ("Z", "z"):
                continue
            continue
        if cmd in ("M", "L"):
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd in ("m", "l"):
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "H":
            cx = float(tokens[i]); xs.append(cx); i += 1
        elif cmd == "V":
            cy = float(tokens[i]); ys.append(cy); i += 1
        elif cmd == "Q":
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([x1, x2]); ys.extend([y1, y2])
            cx, cy = x2, y2
            i += 4
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([x1, x2, x3]); ys.extend([y1, y2, y3])
            cx, cy = x3, y3
            i += 6
        elif cmd == "A":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            nx, ny = float(tokens[i + 5]), float(tokens[i + 6])
            xs.extend([cx, nx]); ys.extend([cy, ny])
            # Conservative vertical/horizontal bulge check for semicircles
            if abs(ny - cy) < 1e-3 and abs(nx - cx) > 0:
                ys.extend([cy - ry, cy + ry])
            if abs(nx - cx) < 1e-3 and abs(ny - cy) > 0:
                xs.extend([cx - rx, cx + rx])
            cx, cy = nx, ny
            i += 7
        elif cmd == "a":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            nx, ny = cx + dx, cy + dy
            xs.extend([cx, nx])
            ys.extend([cy - ry, cy + ry, ny - ry, ny + ry])
            cx, cy = nx, ny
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
        tag = kit.local_name(el.tag)
        if tag not in kit.PRIMITIVE_TAGS:
            continue
        prims += 1
        a = el.attrib
        sw = float(a.get("stroke-width", "0") or 0.0) * 0.5
        if tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            rm = max(rx, ry) if "transform" in a else rx
            ry_m = max(rx, ry) if "transform" in a else ry
            bx0, by0, bx1, by1 = cx - rm - sw, cy - ry_m - sw, cx + rm + sw, cy + ry_m + sw
        elif tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            bx0, by0, bx1, by1 = x - sw, y - sw, x + w + sw, y + h + sw
        elif tag == "line":
            x1, y1, x2, y2 = float(a["x1"]), float(a["y1"]), float(a["x2"]), float(a["y2"])
            bx0, by0, bx1, by1 = min(x1, x2) - sw, min(y1, y2) - sw, max(x1, x2) + sw, max(y1, y2) + sw
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(a.get("points", ""))]
            xs, ys = nums[0::2], nums[1::2]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
        else:
            bx0, by0, bx1, by1 = _path_bbox(a.get("d", ""))
            bx0 -= sw; by0 -= sw; bx1 += sw; by1 += sw
        min_x = min(min_x, bx0); min_y = min(min_y, by0)
        max_x = max(max_x, bx1); max_y = max(max_y, by1)
    return prims, (min_x, min_y, max_x, max_y)


def _check_extra_trademarks(iid: str, title: str, tags: Sequence[str]) -> str | None:
    tm = check_trademark(iid, title, "FigSmith Editorial")
    if tm:
        return tm
    hay = f"{iid} {title} {' '.join(tags)}".lower()
    for pat in EXTRA_NEURO_TRADEMARKS:
        if re.search(pat, hay):
            return f"neuro_tm:{pat}"
    return None


def verify_and_write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} icons, got {len(records)}"

    # Cross-check against existing editorial bible IDs if present
    existing_ids: set[str] = set()
    bible_path = kit.EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
    if bible_path.exists():
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        existing_ids = {ic["id"] for b in bible.get("batches", []) for ic in b.get("icons", [])}

    seen_ids: set[str] = set()
    seen_geom: Dict[str, str] = {}
    seen_colorless_hex: Dict[str, str] = {}
    seen_colorless_attr: Dict[str, str] = {}

    id_errs: List[str] = []
    cat_errs: List[str] = []
    tm_errs: List[str] = []
    lint_errs: List[str] = []
    prim_errs: List[str] = []
    bbox_errs: List[str] = []
    dup_errs: List[str] = []
    cat_counts: Counter = Counter()

    prim_min, prim_max = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
            id_errs.append(f"invalid id '{iid}'")
        if iid in seen_ids or iid in existing_ids:
            id_errs.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errs.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1

        tm = _check_extra_trademarks(iid, rec["title"], rec["tags"])
        if tm:
            tm_errs.append(f"{iid} ({rec['title']}): {tm}")

        svg = rec["svg"]
        lerrs = kit.lint_svg_str(svg)
        if lerrs:
            lint_errs.append(f"{iid}: {'; '.join(lerrs)}")

        prims, (x0, y0, x1, y1) = check_svg_geometry(svg)
        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        g_min_x = min(g_min_x, x0); g_min_y = min(g_min_y, y0)
        g_max_x = max(g_max_x, x1); g_max_y = max(g_max_y, y1)

        if not (8 <= prims <= 50):
            prim_errs.append(f"{iid}: {prims} primitives (expected 8..50)")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            bbox_errs.append(f"{iid}: bounds [{x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}] outside [14, 14, 114, 114]")

        no_comment = kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
        h_chex = hashlib.sha256(HEX_COLOR_RE.sub("#COL", no_comment).encode("utf-8")).hexdigest()
        h_cattr = hashlib.sha256(ATTR_COLOR_RE.sub("", no_comment).encode("utf-8")).hexdigest()

        if h_geom in seen_geom:
            dup_errs.append(f"geom dup: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_chex in seen_colorless_hex:
            dup_errs.append(f"colorless-hex dup: {iid} == {seen_colorless_hex[h_chex]}")
        else:
            seen_colorless_hex[h_chex] = iid
        if h_cattr in seen_colorless_attr:
            dup_errs.append(f"colorless-attr dup: {iid} == {seen_colorless_attr[h_cattr]}")
        else:
            seen_colorless_attr[h_cattr] = iid

        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec["collection"],
            "palette": rec["palette"],
            "license": "CC0-1.0",
            "tags": list(rec["tags"]),
            "ontology": list(rec["ontology"]),
            "svg": svg,
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    failures: List[str] = []
    if id_errs:
        failures.append(f"ID errors ({len(id_errs)}): {id_errs[:10]}")
    if cat_errs:
        failures.append(f"Category errors ({len(cat_errs)}): {cat_errs[:10]}")
    if tm_errs:
        failures.append(f"Trademark errors ({len(tm_errs)}): {tm_errs[:10]}")
    if lint_errs:
        failures.append(f"Lint errors ({len(lint_errs)}): {lint_errs[:10]}")
    if prim_errs:
        failures.append(f"Primitive errors ({len(prim_errs)}): {prim_errs[:10]}")
    if bbox_errs:
        failures.append(f"BBox errors ({len(bbox_errs)}): {bbox_errs[:10]}")
    if dup_errs:
        failures.append(f"Duplicate geometry errors ({len(dup_errs)}): {dup_errs[:15]}")
    if failures:
        raise AssertionError("\n".join(failures))

    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0

    return {
        "shard": str(OUT_ZST),
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "icons": len(records),
        "archetypes": len(ARCHETYPE_RENDERERS),
        "prim_range": f"{prim_min}..{prim_max}",
        "global_bounds": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hex_hashes": len(seen_colorless_hex),
        "unique_colorless_attr_hashes": len(seen_colorless_attr),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "id_collisions": 0,
        "category_counts": dict(sorted(cat_counts.items())),
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
    }


def main() -> int:
    catalog = build_catalog()
    assert len(catalog) == EXPECTED_COUNT, f"Catalog count {len(catalog)} != {EXPECTED_COUNT}"
    used_archs = {s["arch"] for s in catalog}
    assert len(used_archs) == len(ARCHETYPE_RENDERERS) == 40, (
        f"Expected 40 used archetypes, got {len(used_archs)} / {len(ARCHETYPE_RENDERERS)}"
    )

    records: List[Dict[str, Any]] = []
    for spec in catalog:
        p = PALETTES[spec["palette"]]
        p2 = PALETTES[SECONDARY_PALETTE[spec["palette"]]]
        fn = ARCHETYPE_RENDERERS[spec["arch"]]
        els = fn(p, p2, spec["idx"], spec["cfg"])
        svg_text = kit.svg_doc(f"{spec['id']} | {spec['title']}", els)
        records.append({
            "id": spec["id"],
            "title": spec["title"],
            "category": spec["category"],
            "collection": spec["collection"],
            "palette": spec["palette"],
            "tags": spec["tags"],
            "ontology": spec["ontology"],
            "svg": svg_text,
        })

    summary = verify_and_write_v3_shard(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
