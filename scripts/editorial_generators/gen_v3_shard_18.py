#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 18:
Synthetic Microbiology, Biomanufacturing, Metabolic Engineering & Bioprocess.

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific
SVG icons (`fs_ed_mb3_*`) across 40 genuinely distinct, scientifically accurate
geometric archetype renderers (25 structurally distinct variants per archetype),
outputting:
  corpus/editorial_scientific/expansion_v3/shard_v3_18.jsonl.zst

Quality gates enforced before writing via `zstd -11`:
  - Exact 1,000 icons, prefix `fs_ed_mb3_`, 0 ID collisions
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - 8..50 primitives per icon, painted bounds strictly within [14, 14, 114, 114]
  - Strictly uses the 6 Editorial Flat palettes (24 hex colors)
  - 1,000/1,000 unique comment-stripped AND colorless geometry hashes
  - 0 trademark leaks (ingest_common + synbio/bioprocess brand denylist)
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
for _p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit
from svg_kit import (
    COMMENT_RE,
    PALETTES,
    VALID_ID_RE,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    lint_svg_str,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)
from lint_editorial_svg import PRIMITIVE_TAGS, local_name, parse_float

DOMAIN_TITLE = "Synthetic Microbiology, Biomanufacturing, Metabolic Engineering & Bioprocess"
PREFIX = "fs_ed_mb3_"
EXPECTED_COUNT = 1000
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_18.jsonl.zst"

PALETTE_ORDER: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

SECONDARY_PALETTE: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "slate_blue",
}

ALLOWED_PALETTE_HEXES = frozenset(
    c.upper() for pal in PALETTES.values() for c in pal.values()
)

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
PATH_TOKEN_RE = re.compile(r"[MmLlHhVvQqCcAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")

# Domain-specific commercial brand / trade-dress firewall (zero trademark leaks)
SYNBIO_TRADEMARK_RE = re.compile(
    r"(?:\bakta\b|äkt|biostat|ambr\b|mobius|wavebag|xcellerex|sartorius|cytiva|"
    r"millipore|merck|eppendorf|bioflo|dasgip|applikon|corning|thermo[\s_-]*fisher|"
    r"gibco|lonza|benchling|twist[\s_-]*bio|ginkgo|zymergen|novozymes|bio-?rad|"
    r"agilent|waters|tecan|hamilton|beckman|labcyte|qpix|illumina|biorender|"
    r"snapgene|geneious|pall[\s_-]*corp|repligen|krosflo|pellicon|mabselect|"
    r"capto|vipro|virosart|planova|infors|new[\s_-]*brunswick|fermac|"
    r"clearcoli|\bshuffle\b|strep[\s_-]*tactin|strep[\s_-]*tag|kapton|nafion|teflon)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Reusable Geometry Helpers (strictly clamped within [16, 16, 112, 112])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def cxy(x: float, y: float, lo: float = 16.0, hi: float = 112.0) -> Tuple[float, float]:
    return (clamp(x, lo, hi), clamp(y, lo, hi))


def third_palette(p: Dict[str, str], sec: Dict[str, str], seed: int) -> Dict[str, str]:
    for off in range(len(PALETTE_ORDER)):
        cand = PALETTES[PALETTE_ORDER[(seed + off) % len(PALETTE_ORDER)]]
        if cand is not p and cand is not sec:
            return cand
    return PALETTES["lab_graphite"]


def poly_d(pts: Sequence[Tuple[float, float]], close: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(clamp(pts[0][0]))} {fmt(clamp(pts[0][1]))}"
    body = " ".join(f"L {fmt(clamp(x))} {fmt(clamp(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if close else ''}".strip()


def dots_path(pts_r: Sequence[Tuple[float, float, float]]) -> str:
    cmds: List[str] = []
    for x, y, r in pts_r:
        cx = clamp(x, 16.5 + r, 111.5 - r)
        cy = clamp(y, 16.5 + r, 111.5 - r)
        rs, r2s = fmt(r), fmt(2.0 * r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def dashed_ring(
    cx: float,
    cy: float,
    r: float,
    *,
    stroke: str,
    fill: str = "none",
    sw: float = 1.05,
    dash: str = "3 2",
) -> str:
    r = max(2.0, min(r, cx - 16.5, 111.5 - cx, cy - 16.5, 111.5 - cy))
    d = (
        f"M {fmt(cx - r)} {fmt(cy)} "
        f"A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx + r)} {fmt(cy)} "
        f"A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx - r)} {fmt(cy)}"
    )
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


def arrow_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 3.6,
    dash: str | None = None,
) -> List[str]:
    x1, y1 = clamp(x1), clamp(y1)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    bx, by = x2 - ux * head, y2 - uy * head
    p1 = cxy(bx + nx * head * 0.55, by + ny * head * 0.55)
    p2 = cxy(bx - nx * head * 0.55, by - ny * head * 0.55)
    if dash:
        return [
            line(x1, y1, x2, y2, stroke=stroke, sw=sw, role="detail", dash=dash),
            path(
                f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
                fill="none",
                stroke=stroke,
                sw=sw,
                role="contour",
            ),
        ]
    d = (
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
        f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}"
    )
    return [path(d, fill="none", stroke=stroke, sw=sw, role="contour")]


def blunt_seg(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.25,
    bar: float = 3.8,
    dash: str | None = None,
) -> List[str]:
    x1, y1 = clamp(x1), clamp(y1)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    nx, ny = -dy / L, dx / L
    p1 = cxy(x2 + nx * bar, y2 + ny * bar)
    p2 = cxy(x2 - nx * bar, y2 - ny * bar)
    if dash:
        return [
            line(x1, y1, x2, y2, stroke=stroke, sw=sw, role="detail", dash=dash),
            line(p1[0], p1[1], p2[0], p2[1], stroke=stroke, sw=sw + 0.15, role="contour"),
        ]
    d = f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2[0])} {fmt(p2[1])}"
    return [path(d, fill="none", stroke=stroke, sw=sw, role="contour")]


def curved_arrow(
    x1: float,
    y1: float,
    qx: float,
    qy: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.2,
    head: float = 3.5,
    dash: str | None = None,
) -> List[str]:
    x1, y1 = clamp(x1), clamp(y1)
    qx, qy = clamp(qx), clamp(qy)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - qx, y2 - qy
    L = math.hypot(dx, dy)
    if L < 1e-4:
        dx, dy = x2 - x1, y2 - y1
        L = max(1e-4, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    bx, by = x2 - ux * head, y2 - uy * head
    p1 = cxy(bx + nx * head * 0.55, by + ny * head * 0.55)
    p2 = cxy(bx - nx * head * 0.55, by - ny * head * 0.55)
    head_d = f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}"
    if dash:
        return [
            path(f"M {fmt(x1)} {fmt(y1)} Q {fmt(qx)} {fmt(qy)} {fmt(x2)} {fmt(y2)}", fill="none", stroke=stroke, sw=sw, role="detail", dash=dash),
            path(head_d, fill="none", stroke=stroke, sw=sw, role="contour"),
        ]
    return [
        path(
            f"M {fmt(x1)} {fmt(y1)} Q {fmt(qx)} {fmt(qy)} {fmt(x2)} {fmt(y2)} {head_d}",
            fill="none",
            stroke=stroke,
            sw=sw,
            role="contour",
        )
    ]


def curved_blunt(
    x1: float,
    y1: float,
    qx: float,
    qy: float,
    x2: float,
    y2: float,
    stroke: str,
    *,
    sw: float = 1.25,
    bar: float = 3.8,
) -> str:
    x1, y1 = clamp(x1), clamp(y1)
    qx, qy = clamp(qx), clamp(qy)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - qx, y2 - qy
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    p1 = cxy(x2 + nx * bar, y2 + ny * bar)
    p2 = cxy(x2 - nx * bar, y2 - ny * bar)
    d = (
        f"M {fmt(x1)} {fmt(y1)} Q {fmt(qx)} {fmt(qy)} {fmt(x2)} {fmt(y2)} "
        f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2[0])} {fmt(p2[1])}"
    )
    return path(d, fill="none", stroke=stroke, sw=sw, role="contour")


def wavy_d(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float = 2.2,
    waves: float = 3.5,
    phase: float = 0.0,
    steps: int = 20,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * waves * u + phase)
        pts.append(cxy(x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    return poly_d(pts, close=False)


def capsule_pts(
    cx: float, cy: float, half_len: float, r: float, rot_deg: float = 0.0, n_arc: int = 8
) -> List[Tuple[float, float]]:
    """Stadium/rod bacterium contour with explicit rotated coordinates (exact bbox)."""
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(lx: float, ly: float) -> Tuple[float, float]:
        return cxy(cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)

    pts: List[Tuple[float, float]] = []
    for i in range(n_arc + 1):
        th = -0.5 * math.pi + math.pi * i / n_arc
        pts.append(xf(half_len + r * math.cos(th), r * math.sin(th)))
    for i in range(n_arc + 1):
        th = 0.5 * math.pi + math.pi * i / n_arc
        pts.append(xf(-half_len + r * math.cos(th), r * math.sin(th)))
    return pts


def closed_blob_d(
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
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        mod = 1.0 + wobble * math.sin(freq * th + phase) + (wobble * 0.35) * math.cos((freq + 2) * th - phase)
        lx, ly = rx * mod * math.cos(th), ry * mod * math.sin(th)
        pts.append(cxy(cx + lx * cr - ly * sr, cy + lx * sr + ly * cr))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % n][0]), 0.5 * (pts[i][1] + pts[(i + 1) % n][1]))
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    return " ".join(cmds)


def sbol_promoter_d(x: float, y: float, h: float = 12.0, w: float = 10.0, direction: int = 1) -> str:
    d_x = direction * w
    ah = 2.8
    x_tip = clamp(x + d_x)
    y_top = clamp(y - h)
    return (
        f"M {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(clamp(x))} {fmt(y_top)} L {fmt(x_tip)} {fmt(y_top)} "
        f"M {fmt(clamp(x_tip - direction * ah))} {fmt(clamp(y_top - ah * 0.75))} "
        f"L {fmt(x_tip)} {fmt(y_top)} "
        f"L {fmt(clamp(x_tip - direction * ah))} {fmt(clamp(y_top + ah * 0.75))}"
    )


def sbol_cds_pts(x: float, y: float, w: float, h: float, tip: float = 5.5, direction: int = 1) -> List[Tuple[float, float]]:
    hh = h * 0.5
    if direction >= 0:
        return [
            cxy(x, y - hh),
            cxy(x + w - tip, y - hh),
            cxy(x + w, y),
            cxy(x + w - tip, y + hh),
            cxy(x, y + hh),
        ]
    return [
        cxy(x + w, y - hh),
        cxy(x + tip, y - hh),
        cxy(x, y),
        cxy(x + tip, y + hh),
        cxy(x + w, y + hh),
    ]


def sbol_terminator_d(x: float, y: float, h: float = 11.0, half_w: float = 4.5) -> str:
    y_top = clamp(y - h)
    return (
        f"M {fmt(clamp(x))} {fmt(clamp(y))} L {fmt(clamp(x))} {fmt(y_top)} "
        f"M {fmt(clamp(x - half_w))} {fmt(y_top)} L {fmt(clamp(x + half_w))} {fmt(y_top)}"
    )


def sbol_rbs_d(cx: float, y: float, r: float = 4.5) -> str:
    return (
        f"M {fmt(clamp(cx - r))} {fmt(clamp(y))} "
        f"A {fmt(r)} {fmt(r)} 0 0 1 {fmt(clamp(cx + r))} {fmt(clamp(y))} Z"
    )


def mini_igg_d(cx: float, cy: float, sc: float = 1.0, rot_deg: float = 0.0) -> str:
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(lx: float, ly: float) -> Tuple[float, float]:
        return cxy(cx + (lx * ca - ly * sa) * sc, cy + (lx * sa + ly * ca) * sc)

    p0, p1, p2, p3 = xf(0, 7.5), xf(0, 0), xf(-5.2, -6.2), xf(5.2, -6.2)
    l1, l2 = xf(-7.0, -4.0), xf(-3.0, -7.5)
    r1, r2 = xf(7.0, -4.0), xf(3.0, -7.5)
    return (
        f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(p1[0])} {fmt(p1[1])} "
        f"L {fmt(p2[0])} {fmt(p2[1])} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p3[0])} {fmt(p3[1])} "
        f"M {fmt(l1[0])} {fmt(l1[1])} L {fmt(l2[0])} {fmt(l2[1])} "
        f"M {fmt(r1[0])} {fmt(r1[1])} L {fmt(r2[0])} {fmt(r2[1])}"
    )


def axes_d(x0: float, y0: float, x1: float, y1: float, n_tx: int = 4, n_ty: int = 3) -> str:
    cmds = [f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}"]
    for i in range(1, n_tx + 1):
        tx = x0 + (x1 - x0) * i / (n_tx + 1)
        cmds.append(f"M {fmt(tx)} {fmt(y1)} L {fmt(tx)} {fmt(y1 + 2.2)}")
    for j in range(1, n_ty + 1):
        ty = y1 - (y1 - y0) * j / (n_ty + 1)
        cmds.append(f"M {fmt(x0 - 2.2)} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    return " ".join(cmds)


def gauss_pts(
    x0: float,
    x1: float,
    y_base: float,
    peaks: Sequence[Tuple[float, float, float]],
    n: int = 36,
    ymin: float = 20.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        h = 0.0
        for mu, amp, sig in peaks:
            h += amp * math.exp(-0.5 * ((x - mu) / max(0.5, sig)) ** 2)
        pts.append((clamp(x), clamp(y_base - h, ymin, y_base)))
    return pts


# ===========================================================================
# 40 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 01. SBOL3 Promoters, RBS Hairpin & CDS Operon Primitives ---
def r01_sbol3_promoters_rbs(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("operon", "inducible", "bicistronic", "rbs_hairpin")[v % 4])
    v_col, v_row = v % 5, v // 5
    y_dna = 76.0 + (v_row - 2) * 1.6

    if mode == "rbs_hairpin":
        # mRNA strand with thermodynamic RBS secondary-structure hairpin + Shine-Dalgarno box + ribosome
        els.append(line(18, 84, 110, 84, stroke=gp["stroke"], sw=1.4, role="contour"))
        stem_h = 25.0 + v_col * 2.8 + (v_row % 3) * 1.2
        hx = 45.0 + v_row * 1.8
        loop_r = 7.2 + (v_col % 3) * 1.0
        hp_d = (
            f"M 20 84 L {fmt(hx - 4.5)} 84 L {fmt(hx - 4.5)} {fmt(84 - stem_h)} "
            f"A {fmt(loop_r)} {fmt(loop_r)} 0 1 1 {fmt(hx + 4.5)} {fmt(84 - stem_h)} "
            f"L {fmt(hx + 4.5)} 84 L 108 84"
        )
        els.append(path(hp_d, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Watson-Crick stem base-pair rungs
        n_bp = 4 + (v_col % 3)
        rungs = [
            f"M {fmt(hx - 4.0)} {fmt(80 - k * (stem_h - 6) / n_bp)} L {fmt(hx + 4.0)} {fmt(80 - k * (stem_h - 6) / n_bp)}"
            for k in range(n_bp)
        ]
        els.append(path(" ".join(rungs), fill="none", stroke=p["base"], sw=1.0, role="detail"))
        # Shine-Dalgarno RBS semicircle + AUG start box + 30S/50S ribosome docking + nascent peptide
        els.append(path(sbol_rbs_d(hx + 18.0, 84.0, 5.0), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(rect(hx + 24.5, 80.5, 6.5, 7.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(hx + 34.0, 72.0, 10.5, 6.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(hx + 34.0, 84.0, 8.5, 5.0, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(path(wavy_d(hx + 34.0, 64.0, hx + 42.0, 44.0, amp=1.9, waves=2.5), fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(polygon(sbol_cds_pts(hx + 22.0, 98.0, 34.0, 9.0, 4.5), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif mode == "inducible":
        # Inducible promoter with operator site, ligand-TF complex, bent promoter, RBS, CDS, terminator + dose-response bar
        els.append(line(18, y_dna, 110, y_dna, stroke=gp["stroke"], sw=1.45, role="contour"))
        op_x = 23.0 + v_col * 1.4
        els.append(rect(op_x, y_dna - 4.5, 11.0, 9.0, rx=1.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        # Transcription factor dimer + inducer ligand docking above operator
        els.append(ellipse(op_x + 5.5, y_dna - 16.0, 8.5, 6.0, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(polygon(regular_polygon_pts(op_x + 5.5, y_dna - 32.0 - (v_row % 3) * 1.6, 5.2, 6, rot_deg=v * 11), fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(op_x + 5.5, y_dna - 26.0, op_x + 5.5, y_dna - 21.0, sec["stroke"], sw=1.1, head=2.8))
        # Bent promoter, RBS dome, CDS pentagon, T-terminator
        els.append(path(sbol_promoter_d(op_x + 15.0, y_dna, 14.0 + (v_col % 3) * 1.8, 11.0), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_rbs_d(op_x + 31.0, y_dna, 4.6), fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        cds_w = 27.0 + (v_row % 3) * 1.5
        els.append(polygon(sbol_cds_pts(op_x + 40.0, y_dna, cds_w, 12.0, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_terminator_d(op_x + 44.0 + cds_w, y_dna, 13.0, 5.0), fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
        # Transcriptional activation curve above + induced mRNA output trace below (centers composition vertically)
        els.extend(curved_arrow(op_x + 13.0, y_dna - 17.0, op_x + 28.0, y_dna - 34.0, op_x + 48.0, y_dna - 12.0, p["stroke"], sw=1.15, dash="3 2"))
        els.append(path(wavy_d(28.0, y_dna + 20.0, 98.0, y_dna + 20.0, amp=2.2, waves=4.0 + (v_col % 3) * 0.5), fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(circle(100.0, y_dna + 20.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "bicistronic":
        # Dual-gene operon with two RBS + two CDS arrows + upstream promoter + downstream terminator + mRNA wave & translated products
        y_op = 62.0 + (v_row - 2) * 1.8
        els.append(line(18, y_op, 110, y_op, stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_promoter_d(22.0, y_op, 14.0, 10.0), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_rbs_d(35.0, y_op, 4.2), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        w1 = 21.0 + v_col * 1.4
        els.append(polygon(sbol_cds_pts(42.0, y_op, w1, 11.0, 4.8), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        rbs2_x = 42.0 + w1 + 5.5
        els.append(path(sbol_rbs_d(rbs2_x, y_op, 4.2), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(polygon(sbol_cds_pts(rbs2_x + 6.5, y_op, 98.0 - (rbs2_x + 6.5), 11.0, 4.8), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(sbol_terminator_d(104.0, y_op, 13.0, 4.5), fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
        # Polycistronic mRNA transcript floating above
        mrna_y = 33.0 + (v_col % 3) * 1.8
        els.append(path(wavy_d(26, mrna_y, 100, mrna_y, amp=2.5, waves=4.5 + (v_row % 3) * 0.5), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(26, mrna_y, 2.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Dual translated protein subunits below DNA strand (scientifically accurate + balanced vertical center)
        els.append(circle(52.0, y_op + 25.0, 7.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon(regular_polygon_pts(84.0, y_op + 25.0, 7.2, 6, rot_deg=v * 10), fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(52.0, y_op + 8.0, 52.0, y_op + 16.5, p["stroke"], sw=1.1, head=2.6, dash="2.2 1.8"))
        els.extend(arrow_seg(84.0, y_op + 8.0, 84.0, y_op + 16.5, sec["stroke"], sw=1.1, head=2.6, dash="2.2 1.8"))
    else:
        # Constitutive Anderson-style promoter library panel (DNA construct + strength bar readout)
        els.append(line(18, 46, 110, 46, stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_promoter_d(23.0, 46.0, 14.0 + (v_col % 3) * 1.2, 11.5), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(sbol_rbs_d(40.0, 46.0, 4.8), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(polygon(sbol_cds_pts(49.0, 46.0, 32.0 + v_col * 1.4 + v_row * 0.9, 12.5, 6.0), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_terminator_d(96.0, 46.0, 13.5, 5.2), fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
        # Bottom promoter-strength calibration bar plot (5 strength tiers)
        els.append(path(axes_d(22, 64, 106, 104, 4, 2), fill="none", stroke=gp["stroke"], sw=1.2, role="contour"))
        hi_idx = v_col
        for i in range(5):
            bx = 28.0 + i * 15.0
            bh = 7.0 + i * 5.8 + ((v_col + v_row + i) % 4) * 1.6 + (2.4 if i == hi_idx else 0.0)
            col = sec if i == hi_idx else p
            els.append(rect(bx, 104.0 - bh, 9.5, bh, rx=1.4, fill=col["base"] if i == hi_idx else col["tint"], stroke=col["stroke"], sw=1.1, role="contour"))
    return els


# --- 02. SBOL3 Terminators, Ribozymes & Genetic Insulators ---
def r02_sbol3_terminators_insulators(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("ribozyme", "terminator", "insulator", "aptazyme")[v % 4])
    v_col, v_row = v % 5, v // 5

    if mode == "ribozyme":
        # Self-cleaving hammerhead / RiboJ insulator ribozyme between promoter and RBS
        els.append(line(18, 86, 110, 86, stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_promoter_d(22, 86, 13, 10), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Ribozyme cloverleaf stem-loop symbol rising from DNA
        rx = 48.0 + v_col * 1.8
        top_r = 7.8 + v_row * 0.55
        els.append(line(rx, 86, rx, 62, stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(rx, 46, top_r, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(rx - 13.0, 56, 5.8 + (v_col % 3) * 0.4, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(rx + 13.0, 56, 5.8 + (v_row % 3) * 0.4, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        # Cleavage scissors/chevron mark at 5'-UTR splice junction
        els.append(path(f"M {fmt(rx - 5)} 74 L {fmt(rx + 5)} 68 M {fmt(rx - 5)} 68 L {fmt(rx + 5)} 74", fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_rbs_d(rx + 23.0, 86, 4.5), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(polygon(sbol_cds_pts(rx + 31.0, 86, max(16.0, 108.0 - (rx + 31.0)), 11.0, 4.8), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "terminator":
        # Intrinsic rho-independent GC-rich stem-loop terminator + poly-U tract + RNAP release
        els.append(line(18, 92, 110, 92, stroke=gp["stroke"], sw=1.45, role="contour"))
        hx = 50.0 + v_col * 2.5
        sh = 32.0 + v_row * 2.4
        hp = (
            f"M 20 92 L {fmt(hx - 4.5)} 92 L {fmt(hx - 4.5)} {fmt(92 - sh)} "
            f"A 7.5 7.5 0 1 1 {fmt(hx + 4.5)} {fmt(92 - sh)} L {fmt(hx + 4.5)} 92 L 106 92"
        )
        els.append(path(hp, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # GC base-pair rungs inside stem
        n_r = 4 + (v_col % 3)
        rungs = [f"M {fmt(hx - 4.2)} {fmt(86 - k * ((sh - 8.0) / n_r))} L {fmt(hx + 4.2)} {fmt(86 - k * ((sh - 8.0) / n_r))}" for k in range(n_r)]
        els.append(path(" ".join(rungs), fill="none", stroke=sec["stroke"], sw=1.1, role="detail"))
        # Poly-U dissociation tract beads
        n_u = 4 + (v_row % 3)
        u_pts = [(hx + 11.0 + k * 6.0, 92.0, 2.2) for k in range(n_u)]
        els.append(path(dots_path(u_pts), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
        # Dissociating RNA polymerase blob lifting off
        els.append(path(closed_blob_d(hx + 25.0, 48.0, 11.5, 8.8, phase=v * 0.4), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(curved_arrow(hx + 10.0, 82.0, hx + 22.0, 70.0, hx + 24.0, 58.0, sec["stroke"], sw=1.2, dash="3 2"))
        # SBOL T-bar terminator badge top-left
        els.append(path(sbol_terminator_d(30.0, 46.0, 16.0, 7.5), fill="none", stroke=gp["stroke"], sw=1.5, role="contour"))
    elif mode == "insulator":
        # Bidirectional transcriptional insulator flanking an expression cassette
        y_ins = 66.0 + (v_row - 2) * 1.8
        els.append(line(18, y_ins, 110, y_ins, stroke=gp["stroke"], sw=1.45, role="contour"))
        # Flanking double-bar insulator shields (left & right)
        ix1 = 26.0 + v_col * 1.4
        ix2 = 102.0 - v_col * 1.4
        for ix in (ix1, ix2):
            els.append(rect(ix - 4.5, y_ins - 22.0, 9.0, 44, rx=2.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
            els.append(line(ix, y_ins - 20.0, ix, y_ins + 20.0, stroke=ter["stroke"], sw=1.1, dash="3 2"))
        # Protected inner transcription unit
        els.append(path(sbol_promoter_d(ix1 + 10.0, y_ins, 14, 9), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(sbol_cds_pts(ix1 + 22.0, y_ins, ix2 - ix1 - 36.0, 13.0, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_terminator_d(ix2 - 10.0, y_ins, 13, 4.0), fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
        # Blocked external read-through arrows bouncing off insulator shields
        els.extend(blunt_seg(18, 30.0 + v_row, ix1 - 6.0, 30.0 + v_row, sec["stroke"], sw=1.25))
        els.extend(blunt_seg(110, 30.0 + v_row, ix2 + 6.0, 30.0 + v_row, sec["stroke"], sw=1.25))
    else:
        # Ligand-responsive riboswitch / aptazyme conformational toggle
        apt_r = 13.8 + v_col * 0.7
        els.append(circle(44, 48, apt_r, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(44, 48, 5.8, 6, rot_deg=v * 14), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        # Expression platform stem switching RBS accessibility
        st_x = 68.0 + v_row * 1.4
        els.append(path(f"M {fmt(44 + apt_r)} 48 Q {fmt(st_x + 8)} 48 {fmt(st_x + 12)} 64 L {fmt(st_x + 12)} 86 L 106 86", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 20 86 L {fmt(st_x)} 86 L {fmt(st_x)} 64 Q {fmt(st_x)} 58 {fmt(st_x + 6)} 58", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(sbol_rbs_d(min(100.0, st_x + 22.0), 86, 5.0), fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(44, 22, 44, 48 - apt_r - 2.0, sec["stroke"], sw=1.2, head=3.2))
        els.append(line(st_x, 72, st_x + 12, 72, stroke=gp["stroke"], sw=1.0))
        els.append(line(st_x, 79, st_x + 12, 79, stroke=gp["stroke"], sw=1.0))
    return els


# --- 03. Bistable Genetic Toggle Switch Topology ---
def r03_toggle_switch_circuit(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("mutual_repression", "phase_plane", "double_well")[v % 3])
    v_col, v_row = v % 5, v // 5
    state_a = (v % 2 == 0)

    if mode == "phase_plane":
        # 2D bistable nullclines (Repressor A vs Repressor B) with 2 stable fixed points & saddle separatrix
        els.append(path(axes_d(22, 22, 106, 104, 4, 4), fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
        els.append(line(24, 102, 102, 24, stroke=gp["shade"], sw=1.05, dash="3 2.5"))
        shift1 = v_col * 1.4
        shift2 = v_row * 1.2
        nc1 = [(24 + i * 2.6, clamp(102 - 72.0 / (1.0 + ((i + 0.5) / (7.5 + shift1 * 0.5)) ** (2.8 + (v_row % 3) * 0.4)), 24, 102)) for i in range(31)]
        nc2 = [(clamp(24 + 72.0 / (1.0 + ((i + 0.5) / (8.8 - shift2 * 0.35)) ** (2.8 + (v_col % 3) * 0.4)), 24, 104), 102 - i * 2.6) for i in range(31)]
        els.append(path(poly_d(nc1), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(poly_d(nc2), fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
        els.append(circle(32, 32, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(96, 94, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(63, 63, 4.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.25, role="contour"))
        els.extend(curved_arrow(90, 88, 72, 46, 38, 34, ter["stroke"], sw=1.2, dash="3 2"))
    elif mode == "double_well":
        # Waddington epigenetic bistable potential energy landscape + rolling state marble + pulse arrow
        els.append(path(axes_d(20, 24, 108, 102, 4, 3), fill="none", stroke=gp["stroke"], sw=1.25, role="contour"))
        bias = (v_col - 2) * 1.6
        scale = 1.45 + v_row * 0.08
        pts: List[Tuple[float, float]] = []
        for i in range(41):
            u = -1.6 + 3.2 * i / 40.0
            x = 24.0 + 80.0 * i / 40.0
            pot = 18.0 * (u * u - 1.0) ** 2 + bias * u
            y = clamp(94.0 - pot * scale, 28.0, 96.0)
            pts.append((x, y))
        els.append(path(poly_d(pts) + " L 104 102 L 24 102 Z", fill=p["tint"], stroke="none"))
        els.append(path(poly_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        mx = 40.0 if state_a else 88.0
        ox = 88.0 if state_a else 40.0
        my = 86.0
        els.append(line(24, 58, 104, 58, stroke=gp["shade"], sw=0.95, dash="3 2"))
        els.append(circle(ox, my, 3.6, fill=gp["tint"], stroke=gp["stroke"], sw=1.1, role="detail"))
        els.append(circle(mx, my, 5.8, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(mx, my, 2.2, fill=sec["tint"], stroke="none"))
        if state_a:
            els.extend(curved_arrow(44, 78, 64, 38, 84, 78, ter["stroke"], sw=1.3, dash="3 2"))
        else:
            els.extend(curved_arrow(84, 78, 64, 38, 44, 78, ter["stroke"], sw=1.3, dash="3 2"))
    else:
        # Canonical Gardner mutual-repression genetic toggle switch circuit diagram
        y1 = 35.0 + v_col * 1.4
        y2 = 93.0 - v_row * 1.4
        cds_w = 37.0 + (v_col % 3) * 2.0
        els.append(line(20, y1, 108, y1, stroke=gp["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_promoter_d(26, y1, 12, 10), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(sbol_cds_pts(44, y1, cds_w, 12, 5.5), fill=p["base"] if state_a else p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_terminator_d(96, y1, 11, 4.5), fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
        els.append(line(20, y2, 108, y2, stroke=gp["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_promoter_d(26, y2, 12, 10), fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(polygon(sbol_cds_pts(44, y2, cds_w, 12, 5.5), fill=sec["tint"] if state_a else sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_terminator_d(96, y2, 11, 4.5), fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
        els.append(curved_blunt(64, y1 + 8, 86, 64, 32, y2 - 14, p["stroke"], sw=1.4))
        els.append(curved_blunt(64, y2 - 8, 42, 64, 32, y1 + 6, sec["stroke"], sw=1.4))
        els.append(polygon(regular_polygon_pts(102, 64, 5.5, 6, rot_deg=v * 15), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.extend(blunt_seg(96, 64, 78, 64, ter["stroke"], sw=1.15, dash="2.5 2"))
    return els


# --- 04. Repressilator 3-Gene Ring Oscillator & Genetic Clock ---
def r04_repressilator_oscillator(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("ring_wave", "ring_plasmid", "dual_feedback")[v % 3])
    v_col, v_row = v % 5, v // 5
    rot0 = -90.0 + v * 9.0

    if mode == "ring_wave":
        cx, cy, r_ring = 64.0, 44.0, 19.5 + (v_col % 4) * 0.8
        nodes = [
            (cx + r_ring * math.cos(math.radians(rot0 + k * 120.0)), cy + r_ring * math.sin(math.radians(rot0 + k * 120.0)))
            for k in range(3)
        ]
        pals = [p, sec, ter]
        for k in range(3):
            x1, y1 = nodes[k]
            x2, y2 = nodes[(k + 1) % 3]
            dx, dy = x2 - x1, y2 - y1
            L = max(1e-4, math.hypot(dx, dy))
            ux, uy = dx / L, dy / L
            mx, my = 0.5 * (x1 + x2) - uy * 8.0, 0.5 * (y1 + y2) + ux * 8.0
            els.append(curved_blunt(x1 + ux * 8.5, y1 + uy * 8.5, mx, my, x2 - ux * 9.5, y2 - uy * 9.5, pals[k]["stroke"], sw=1.35))
        for k, (nx, ny) in enumerate(nodes):
            els.append(circle(nx, ny, 7.2, fill=pals[k]["base"], stroke=pals[k]["stroke"], sw=1.3, role="contour"))
            els.append(circle(nx, ny, 2.9, fill=pals[k]["tint"], stroke="none"))
        els.append(path(axes_d(20, 72, 108, 106, 4, 2), fill="none", stroke=gp["stroke"], sw=1.15, role="contour"))
        cycles = 1.8 + v_row * 0.35
        for k, col in enumerate(pals):
            pts = [
                (22.0 + 84.0 * i / 36.0, clamp(89.0 - 11.5 * math.sin(2.0 * math.pi * cycles * i / 36.0 + k * 2.094 + v * 0.3), 74, 104))
                for i in range(37)
            ]
            els.append(path(poly_d(pts), fill="none", stroke=col["stroke"], sw=1.25 if k < 2 else 1.05, role="contour" if k == 0 else "detail"))
    elif mode == "ring_plasmid":
        cx, cy, R = 64.0, 64.0, 32.0 + v_col * 0.9
        els.append(circle(cx, cy, R, fill="none", stroke=gp["stroke"], sw=1.5, role="contour"))
        els.append(dashed_ring(cx, cy, R - 4.5, stroke=gp["shade"], sw=0.95, dash="3 2.5"))
        pals = [p, sec, ter]
        pts_in: List[Tuple[float, float]] = []
        for k in range(3):
            th = math.radians(rot0 + k * 120.0)
            nx, ny = cx + R * math.cos(th), cy + R * math.sin(th)
            pts_in.append((cx + (R - 11.0) * math.cos(th), cy + (R - 11.0) * math.sin(th)))
            els.append(circle(nx, ny, 8.8, fill=pals[k]["tint"], stroke=pals[k]["stroke"], sw=1.35, role="contour"))
            els.append(polygon(regular_polygon_pts(nx, ny, 4.4, 3, rot_deg=rot0 + k * 120.0 + 90.0), fill=pals[k]["base"], stroke=pals[k]["stroke"], sw=1.0, role="detail"))
        for k in range(3):
            x1, y1 = pts_in[k]
            x2, y2 = pts_in[(k + 1) % 3]
            els.append(curved_blunt(x1, y1, cx, cy, x2, y2, pals[k]["stroke"], sw=1.3))
    else:
        els.append(rect(24, 34, 28, 18, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(76, 34, 28, 18, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(curved_arrow(32, 34, 24, 18, 44, 34, p["stroke"], sw=1.25))
        els.extend(curved_arrow(52, 40, 64, 30, 76, 40, p["stroke"], sw=1.3))
        els.append(curved_blunt(76, 48, 64, 58, 52, 48, sec["stroke"], sw=1.35))
        els.append(curved_blunt(96, 34, 104, 18, 84, 34, sec["stroke"], sw=1.2))
        els.append(path(axes_d(20, 66, 108, 106, 5, 2), fill="none", stroke=gp["stroke"], sw=1.2, role="contour"))
        n_pk = 3 + (v_col % 3)
        sig_pk = 3.2 + v_row * 0.45
        amp_pk = 24.0 + v_col * 1.6
        peaks = [(28.0 + (74.0 * k / max(1, n_pk - 1)), amp_pk - (k % 2) * 3.0, sig_pk) for k in range(n_pk)]
        pts = gauss_pts(21, 107, 105, peaks, n=42, ymin=68)
        els.append(path(poly_d(pts) + " L 107 105 L 21 105 Z", fill=p["tint"], stroke="none"))
        els.append(path(poly_d(pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    return els


# --- 05. Quorum Sensing AHL Autoinducer Cell-to-Cell Signaling ---
def r05_quorum_sensing_ahl(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("sender_receiver", "density_threshold", "biofilm_sync")[v % 3])
    v_col, v_row = v % 5, v // 5

    if mode == "density_threshold":
        cells = [(34, 36), (52, 32), (42, 49), (28, 52), (56, 47)]
        for i, (cx, cy) in enumerate(cells):
            els.append(polygon(capsule_pts(cx, cy, 5.5, 3.4, rot_deg=(i * 33 + v * 13) % 180), fill=p["base"] if i < 3 else p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(dashed_ring(44, 42, 23.0 + (v_row % 3) * 1.2, stroke=sec["stroke"], sw=1.05, dash="3 2"))
        els.append(dashed_ring(44, 42, 31.0 + (v_col % 3) * 1.2, stroke=sec["base"], sw=0.95, dash="2 2.5"))
        els.append(path(axes_d(22, 68, 106, 106, 4, 2), fill="none", stroke=gp["stroke"], sw=1.2, role="contour"))
        x_th = 52.0 + v_col * 4.5 + v_row * 1.2
        k_sl = 0.18 + v_row * 0.03
        pts = [(24 + 80 * i / 32.0, clamp(104 - 30.0 / (1.0 + math.exp(-k_sl * (24 + 80 * i / 32.0 - x_th))), 70, 104)) for i in range(33)]
        els.append(path(poly_d(pts), fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.append(line(x_th, 70, x_th, 105, stroke=ter["stroke"], sw=1.1, dash="2.5 2"))
        els.append(circle(x_th, 89, 3.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    elif mode == "biofilm_sync":
        pos = [(34, 42), (94, 42), (64, 88)]
        pals = [p, sec, ter]
        for idx, (cx, cy) in enumerate(pos):
            els.append(polygon(capsule_pts(cx, cy, 10.5, 6.2, rot_deg=(-20 if idx == 0 else (20 if idx == 1 else 0)) + (v_col - 2) * 5.0), fill=pals[idx]["tint"], stroke=pals[idx]["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, cy, 3.4, fill=pals[idx]["base"], stroke=pals[idx]["stroke"], sw=1.0, role="detail"))
        n_ahl = 5 + (v_row % 4)
        ahl_pts = [(52 + (k % 3) * 10 + v_col, 38 + (k // 3) * 12 + v_row, 2.1) for k in range(n_ahl)]
        els.append(path(dots_path(ahl_pts), fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
        els.extend(curved_arrow(46, 36, 64, 24, 82, 36, p["stroke"], sw=1.2, dash="3 2"))
        els.extend(curved_arrow(86, 52, 84, 72, 74, 82, sec["stroke"], sw=1.2, dash="3 2"))
        els.extend(curved_arrow(54, 82, 44, 72, 42, 52, ter["stroke"], sw=1.2, dash="3 2"))
    else:
        els.append(polygon(capsule_pts(34, 64, 16, 11, rot_deg=90), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(34, 56, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(path(sbol_promoter_d(28, 76, 8, 7), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon(capsule_pts(94, 64, 16, 11, rot_deg=90), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(rect(88, 52, 12, 8, rx=2.2, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
        els.append(polygon(sbol_cds_pts(87, 74, 14, 7, 3.2), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        n_mol = 5 + (v_col % 4)
        mol_pts = [
            (49.0 + (k % 3) * 14.0 + v_row * 1.1, 44.0 + (k * 9.5 + v_col * 3.0) % 40.0, 2.4)
            for k in range(n_mol)
        ]
        els.append(path(dots_path(mol_pts), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
        els.extend(curved_arrow(46, 54, 64, 42 - v_col * 1.8, 82, 54, ter["stroke"], sw=1.25, dash="3 2"))
        els.extend(curved_arrow(46, 74, 64, 86 + v_row * 1.8, 82, 74, p["stroke"], sw=1.2, dash="3 2"))
    return els


# --- 06. Transcriptional Logic Gates (AND / OR / NAND / NOR / XOR / NOT) ---
def r06_transcriptional_logic_gates(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    gate = cfg.get("gate", ("AND", "OR", "NAND", "NOR", "XOR", "NOT")[v % 6])

    # Top: Transcriptional logic gate body + two genetic promoter inputs (or 1 for NOT) + output CDS
    cy = 48.0 + (v % 3 - 1) * 1.5
    if gate in ("AND", "NAND"):
        els.append(path(f"M 46 {fmt(cy - 18)} L 64 {fmt(cy - 18)} A 18 18 0 0 1 64 {fmt(cy + 18)} L 46 {fmt(cy + 18)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    elif gate in ("OR", "NOR", "XOR"):
        els.append(path(f"M 44 {fmt(cy - 18)} Q 52 {fmt(cy)} 44 {fmt(cy + 18)} Q 70 {fmt(cy + 18)} 82 {fmt(cy)} Q 70 {fmt(cy - 18)} 44 {fmt(cy - 18)} Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        if gate == "XOR":
            els.append(path(f"M 39 {fmt(cy - 18)} Q 47 {fmt(cy)} 39 {fmt(cy + 18)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    else:  # NOT inverter triangle
        els.append(polygon([cxy(46, cy - 17), cxy(78, cy), cxy(46, cy + 17)], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Inversion bubble for NAND / NOR / NOT
    out_x = 82.0
    if gate in ("NAND", "NOR", "NOT"):
        bx = 85.0 if gate != "NOT" else 81.5
        els.append(circle(bx, cy, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        out_x = bx + 3.6

    # Input DNA promoter rails on left
    if gate == "NOT":
        els.append(line(20, cy, 46, cy, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_promoter_d(23, cy, 10, 8), fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))
    else:
        els.append(line(20, cy - 10, 46, cy - 10, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(20, cy + 10, 46, cy + 10, stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(24, cy - 10, 3.4, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(24, cy + 10, 3.4, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))

    # Output CDS reporter arrow on right
    els.append(line(out_x, cy, 94, cy, stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(polygon(sbol_cds_pts(93, cy, 17, 10, 4.5), fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))

    # Bottom: 4-state truth table fluorescence bar chart (00, 01, 10, 11)
    truth_map = {
        "AND": (0, 0, 0, 1),
        "OR": (0, 1, 1, 1),
        "NAND": (1, 1, 1, 0),
        "NOR": (1, 0, 0, 0),
        "XOR": (0, 1, 1, 0),
        "NOT": (1, 1, 0, 0),
    }
    vals = truth_map[gate]
    els.append(path(axes_d(22, 74, 106, 106, 4, 2), fill="none", stroke=gp["stroke"], sw=1.15, role="contour"))
    for idx, bit in enumerate(vals):
        bx = 29.0 + idx * 18.5
        bh = (24.0 + (v % 4) * 1.3) if bit else (4.0 + (v % 3) * 0.8)
        col = ter if bit else gp
        els.append(rect(bx, 106.0 - bh, 11.5, bh, rx=1.4, fill=col["base"] if bit else col["tint"], stroke=col["stroke"], sw=1.1, role="contour"))
    return els


# --- 07. dCas9 CRISPRi / CRISPRa Genetic Regulation Circuits ---
def r07_dcas9_crispri_crispra(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("crispri", "crispra", "multiplex")[v % 3])
    y_dna = 78.0 + (v % 3 - 1) * 2.0

    # Target duplex DNA with B-DNA helix flanking the R-loop
    els.extend(bdna_helix(18, y_dna, 42, y_dna, 4.2, 1.3, p, n_rungs=5, sw=1.3))
    els.extend(bdna_helix(86, y_dna, 110, y_dna, 4.2, 1.3, p, n_rungs=5, sw=1.3))
    # Unwound R-loop bubble
    els.append(path(f"M 42 {fmt(y_dna - 3)} Q 64 {fmt(y_dna - 15)} 86 {fmt(y_dna - 3)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M 42 {fmt(y_dna + 3)} Q 64 {fmt(y_dna + 15)} 86 {fmt(y_dna + 3)}", fill="none", stroke=p["base"], sw=1.35, role="contour"))
    # Bilobed catalytically dead dCas9 shell enveloping the R-loop
    els.append(path(closed_blob_d(64, y_dna - 8, 23, 17, n=12, wobble=0.10, phase=v * 0.35), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # sgRNA spacer hybridized inside R-loop + 3' scaffold hairpin rising upward
    els.append(path(f"M 48 {fmt(y_dna + 3)} L 76 {fmt(y_dna + 3)} L 76 {fmt(y_dna - 26)} A 4.8 4.8 0 1 1 85 {fmt(y_dna - 26)} L 85 {fmt(y_dna - 14)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    # PAM box
    els.append(rect(81, y_dna + 4, 7.5, 6.0, rx=1.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    if mode == "crispra":
        # Tethered VP64 / VPR / SoxS transcriptional activator domain recruiting RNAP
        els.append(line(52, y_dna - 22, 42, 34, stroke=ter["stroke"], sw=1.25, dash="2.5 1.8"))
        els.append(circle(38, 30, 8.5, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.extend(curved_arrow(46, 28, 66, 20, 88, 36, ter["stroke"], sw=1.35))
        els.append(path(sbol_promoter_d(92, y_dna - 8, 12, 9), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    elif mode == "multiplex":
        # Multiplexed sgRNA array beads docked above dCas9
        for k in range(3):
            mx = 32.0 + k * 24.0 + (v % 3) * 2.0
            els.append(circle(mx, 30.0, 6.2, fill=sec["tint"] if k != 1 else ter["tint"], stroke=sec["stroke"] if k != 1 else ter["stroke"], sw=1.2, role="contour"))
            els.append(line(mx, 36.2, 54.0 + k * 10.0, y_dna - 24, stroke=gp["stroke"], sw=1.05, dash="2.5 2"))
    else:
        # CRISPRi steric block: RNAP blocked by dCas9 roadblock + KRAB repressor orb
        els.append(ellipse(30, y_dna - 22, 9.5, 7.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.extend(blunt_seg(40, y_dna - 22, 50, y_dna - 22, sec["stroke"], sw=1.45, bar=4.5))
        # Optional KRAB repressor bead on top
        els.append(circle(56, 30 + (v % 3) * 2, 6.5, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(line(56, 37 + (v % 3) * 2, 58, y_dna - 25, stroke=ter["stroke"], sw=1.15))
    return els


# --- 08. Site-Specific Recombinase DNA Memory Inverters (Cre/loxP, Bxb1) ---
def r08_recombinase_dna_memory(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("invert", "excise", "integrase_state")[v % 3])
    v_col, v_row = v % 5, v // 5
    y_top, y_bot = 34.0 + v_col * 1.6, 94.0 - v_row * 1.6
    cds_w = 40.0 + (v_col % 4) * 2.0
    cds_x = 64.0 - cds_w * 0.5

    # Top strand: Initial DNA state before recombination
    els.append(line(18, y_top, 110, y_top, stroke=gp["stroke"], sw=1.4, role="contour"))
    t1 = [cxy(24, y_top - 6), cxy(34, y_top), cxy(24, y_top + 6)]
    if mode == "invert":
        t2 = [cxy(104, y_top - 6), cxy(94, y_top), cxy(104, y_top + 6)]
    else:
        t2 = [cxy(94, y_top - 6), cxy(104, y_top), cxy(94, y_top + 6)]
    els.append(polygon(t1, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(polygon(t2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(polygon(sbol_cds_pts(cds_x, y_top, cds_w, 11, 5.5, direction=1), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Middle recombinase tetramer synapsis complex + curved transition arrows
    tet_r = 5.4 + (v_row % 4) * 0.45
    els.append(circle(64.0 - tet_r, 64, tet_r, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.append(circle(64.0 + tet_r, 64, tet_r, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(36, y_top + 9, 36, y_bot - 9, gp["stroke"], sw=1.2, head=3.2))
    els.extend(arrow_seg(92, y_top + 9, 92, y_bot - 9, gp["stroke"], sw=1.2, head=3.2))

    # Bottom strand: Recombined permanent DNA memory state
    els.append(line(18, y_bot, 110, y_bot, stroke=gp["stroke"], sw=1.4, role="contour"))
    if mode == "excise":
        els.append(polygon([cxy(59, y_bot - 6), cxy(69, y_bot), cxy(59, y_bot + 6)], fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        ep_r = 10.2 + v_col * 0.65
        els.append(circle(92, 64, ep_r, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(92, 64, ep_r * 0.44, fill="none", stroke=p["base"], sw=1.0, role="detail"))
    elif mode == "integrase_state":
        els.append(polygon([cxy(24, y_bot - 6), cxy(34, y_bot), cxy(24, y_bot + 6)], fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(polygon([cxy(104, y_bot - 6), cxy(94, y_bot), cxy(104, y_bot + 6)], fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(polygon(sbol_cds_pts(cds_x, y_bot, cds_w, 11, 5.5, direction=-1), fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_promoter_d(78, y_bot, 10, 8, direction=-1), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        els.append(polygon(t1, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(polygon(t2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(polygon(sbol_cds_pts(cds_x, y_bot, cds_w, 11, 5.5, direction=-1), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# --- 09. Optogenetic Light-Switchable Promoters (CcaS/CcaR, EL222, PhyB) ---
def r09_optogenetic_light_promoters(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("ccas_ccar", "el222_lov", "phyb_pif")[v % 3])
    v_col, v_row = v % 5, v // 5

    if mode == "ccas_ccar":
        els.extend(lipid_bilayer(18, 110, 50.0 + (v_row % 3) * 1.4, 7.0, gp, curve=0.0, head_r=1.9, max_heads_per_leaflet=14, gap_ranges=[(50, 78)]))
        els.append(rect(54, 34, 8, 38, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(66, 34, 8, 38, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(wavy_d(26 + v_col * 1.5, 18, 52, 34, amp=2.2, waves=2.5 + v_col * 0.35), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(path(wavy_d(102 - v_row * 1.5, 18, 76, 34, amp=2.2, waves=2.5 + v_row * 0.35), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 82, 6.2 + (v_col % 3) * 0.4, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(circle(72, 77, 2.8, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(line(20, 102, 108, 102, stroke=gp["stroke"], sw=1.4, role="contour"))
        els.append(path(sbol_promoter_d(54, 102, 11, 9), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(sbol_cds_pts(68, 102, 30, 9.5, 4.5), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    elif mode == "el222_lov":
        for dx in (-12 - (v_row % 3), 0, 12 + (v_row % 3)):
            els.append(path(wavy_d(64 + dx, 18, 64 + dx * 0.7, 38, amp=1.8, waves=2.2 + v_col * 0.35), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(53, 56, 10.5, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(75, 56, 10.5, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(53, 53, 4.5, 6, rot_deg=v * 13), fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
        els.append(polygon(regular_polygon_pts(75, 53, 4.5, 6, rot_deg=-v * 13), fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
        els.append(line(18, 86, 110, 86, stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(rect(46, 81, 36, 10, rx=2.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(path(sbol_promoter_d(86, 86, 12, 9), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(polygon(sbol_cds_pts(60, 102, 42, 9, 4.5), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    else:
        els.append(rect(24, 20, 80, 10, rx=3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))
        n_led = 3 + (v_col % 4)
        for i in range(n_led):
            lx = 32.0 + i * (64.0 / max(1, n_led - 1))
            els.append(circle(lx, 25, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(line(lx, 31, lx, 54, stroke=p["base"], sw=1.0, dash="2.5 2"))
        els.append(polygon(capsule_pts(64, 78, 22, 16, rot_deg=0), fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(circle(50, 78, 6.4 + (v_row % 3) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(58, 78, 72, 78, ter["stroke"], sw=1.3, head=3.5))
        els.append(polygon(regular_polygon_pts(80, 78, 7.2, 5, rot_deg=v * 17), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    return els


# --- 10. Bacterial Microcompartments & Carboxysome Polyhedral Shell ---
def r10_bacterial_microcompartments(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    n_sides = 6 if (v % 3 != 2) else 8
    rot = -90.0 + (v % 4) * 7.5
    cx, cy = 64.0, 64.0
    R_out = 38.0 + (v % 3) * 1.5
    R_in = R_out - 6.5

    # Outer faceted icosahedral BMC protein shell (BMC-H hexamers + BMC-P pentamer vertices)
    outer_pts = regular_polygon_pts(cx, cy, R_out, n_sides, rot_deg=rot)
    inner_pts = regular_polygon_pts(cx, cy, R_in, n_sides, rot_deg=rot)
    els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(polygon(inner_pts, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Facet triangulation struts from shell vertices
    strut_cmds = [f"M {fmt(outer_pts[i][0])} {fmt(outer_pts[i][1])} L {fmt(inner_pts[i][0])} {fmt(inner_pts[i][1])}" for i in range(n_sides)]
    els.append(path(" ".join(strut_cmds), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))

    # Vertex pentamer pore caps
    vert_dots = [(x, y, 2.8) for x, y in outer_pts]
    els.append(path(dots_path(vert_dots), fill=gp["tint"], stroke=gp["stroke"], sw=1.0, role="detail"))

    # Encapsulated enzyme cargo (RuBisCO octamers / metabolosome cascade enzymes) inside lumen
    n_enz = 4 + (v % 4)
    for k in range(n_enz):
        ang = math.radians(k * (360.0 / n_enz) + v * 17)
        rr = 12.5 if n_enz > 4 else 11.0
        ex, ey = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
        col = sec if k % 2 == 0 else ter
        els.append(circle(ex, ey, 5.2, fill=col["tint"], stroke=col["stroke"], sw=1.15, role="contour"))
        els.append(circle(ex, ey, 2.2, fill=col["base"], stroke="none"))

    # Central substrate/product flux pore channel (e.g., HCO3- -> CO2 -> 3-PGA)
    els.extend(arrow_seg(18, 64, cx - R_out + 1, 64, sec["stroke"], sw=1.3, head=3.5))
    els.extend(arrow_seg(cx + R_out - 1, 64, 110, 64, ter["stroke"], sw=1.3, head=3.5))
    return els


# --- 11. Synthetic Protocells / GUVs with Minimal TX-TL Machinery ---
def r11_synthetic_protocell_guv(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("guv_txtl", "bilayer_pore", "dividing_protocell")[v % 3])
    v_col, v_row = v % 5, v // 5

    if mode == "bilayer_pore":
        els.extend(lipid_bilayer(18, 110, 42.0 + (v_row % 3) * 1.5, 6.8, p, curve=-9.0 - (v_col % 3), head_r=2.0, max_heads_per_leaflet=14, gap_ranges=[(55, 73)]))
        els.append(rect(57, 30, 14, 24, rx=3.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(rect(61, 29, 6, 26, rx=1.8, fill=sec["tint"], stroke="none"))
        els.extend(arrow_seg(64, 18, 64, 62, ter["stroke"], sw=1.25, head=3.2))
        els.append(circle(38, 86, 10.5 + v_col * 0.6, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(wavy_d(52, 86, 74, 86, amp=2.2, waves=2.5 + (v_row % 3) * 0.5), fill="none", stroke=sec["stroke"], sw=1.25, role="detail"))
        els.append(ellipse(86, 84, 9.0, 6.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(86, 92, 7.2, 4.5, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    elif mode == "dividing_protocell":
        r_l = 22.0 + (v_row % 3) * 1.0
        r_r = 18.0 + v_col * 1.1
        els.append(circle(44, 64, r_l, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(84, 64, r_r, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(dashed_ring(44, 64, r_l - 4.5, stroke=p["shade"], sw=1.0, dash="3 2"))
        els.append(dashed_ring(84, 64, r_r - 4.5, stroke=p["shade"], sw=1.0, dash="3 2"))
        # Contractile FtsZ division ring + inward constriction force arrows
        els.append(ellipse(65, 64, 4.5, 16.0, fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        els.extend(arrow_seg(65, 34, 65, 46, sec["stroke"], sw=1.2, head=2.8))
        els.extend(arrow_seg(65, 94, 65, 82, sec["stroke"], sw=1.2, head=2.8))
        # Replicated minimal genome rings in both daughters
        els.append(circle(42, 64, 7.8 + (v_col % 3) * 0.5, fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(86, 64, 6.8 + (v_row % 3) * 0.5, fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    else:
        cx, cy = 64.0, 64.0
        R = 38.5 + v_col * 0.9
        els.append(circle(cx, cy, R, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, R - 5.0, fill=gp["tint"], stroke=p["base"], sw=1.15, role="detail"))
        n_hd = 14 + (v_row % 4)
        hd_pts = [(cx + (R - 2.5) * math.cos(2 * math.pi * i / n_hd + v * 0.2), cy + (R - 2.5) * math.sin(2 * math.pi * i / n_hd + v * 0.2), 1.8) for i in range(n_hd)]
        els.append(path(dots_path(hd_pts), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.append(circle(48, 56, 10.5, fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(path(wavy_d(58, 58, 76, 66, amp=2.0, waves=2.5), fill="none", stroke=ter["stroke"], sw=1.25, role="detail"))
        els.append(ellipse(80, 68, 7.5, 5.2, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(polygon(regular_polygon_pts(56, 82, 6.2, 6, rot_deg=v * 15), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(polygon(regular_polygon_pts(74, 84, 5.2, 6, rot_deg=v * 15 + 30), fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="contour"))
    return els


# --- 12. Engineered Yeast (S. cerevisiae / Pichia) Budding Secretory Pathway ---
def r12_engineered_yeast_secretory(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5
    bud_ang = math.radians(-42.0 + v_col * 12.0 + v_row * 3.5)
    mx, my, rx_m, ry_m = 52.0, 68.0, 25.0 + (v_row % 3) * 0.8, 28.0 + (v_col % 3) * 0.8
    bx = clamp(mx + 31.0 * math.cos(bud_ang), 24, 96)
    by = clamp(my + 31.0 * math.sin(bud_ang), 24, 96)
    r_bud = 11.5 + v_row * 0.9

    els.append(ellipse(mx, my, rx_m + 3.5, ry_m + 3.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(circle(bx, by, r_bud + 3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(mx, my, rx_m, ry_m, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(bx, by, r_bud, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))

    els.append(circle(mx - 6.0, my + 8.0, 9.5 + (v_col % 3) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path(f"M {fmt(mx - 14)} {fmt(my - 4)} Q {fmt(mx - 2)} {fmt(my - 14)} {fmt(mx + 12)} {fmt(my - 6)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(mx - 10)} {fmt(my - 10)} Q {fmt(mx)} {fmt(my - 18)} {fmt(mx + 10)} {fmt(my - 12)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))

    els.append(circle(mx + 10.0, my + 11.0, 6.2 + (v_row % 3) * 0.6, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    ves = [(mx + 15, my - 15, 2.6), (bx, by, 3.0), (clamp(bx + 15), clamp(by - 8), 2.5), (clamp(bx + 18), clamp(by + 5), 2.3)]
    els.append(path(dots_path(ves), fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    els.extend(arrow_seg(bx + 6, by - 2, clamp(bx + 20), clamp(by - 6), sec["stroke"], sw=1.2, head=3.0))
    return els


# --- 13. CHO Cell mAb Glycosylation & Golgi Biomanufacturing Factory ---
def r13_cho_mab_golgi_factory(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("cho_factory", "nglycan_mab", "golgi_stack")[v % 3])
    v_col, v_row = v % 5, v // 5

    if mode == "nglycan_mab":
        els.append(path(mini_igg_d(46, 68, sc=3.2, rot_deg=0), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(line(48, 72, 64, 68, stroke=gp["stroke"], sw=1.25, role="detail"))
        els.append(rect(63, 65, 6, 6, rx=0.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(rect(72, 65, 6, 6, rx=0.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        if v % 2 == 0:
            els.append(polygon(regular_polygon_pts(66, 79, 4.0, 3, rot_deg=-90), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="contour"))
            els.append(line(66, 71, 66, 75, stroke=gp["stroke"], sw=1.0))
        els.append(circle(84, 68, 3.6, fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="contour"))
        dy_a = 12.0 + v_col * 1.1
        els.append(path(f"M 78 68 L 80 68 M 87 66 L 94 {fmt(68 - dy_a)} M 87 70 L 94 {fmt(68 + dy_a)}", fill="none", stroke=gp["stroke"], sw=1.1, role="detail"))
        els.append(circle(95, 68 - dy_a - 2.0, 3.4, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(circle(95, 68 + dy_a + 2.0, 3.4, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        els.append(polygon(regular_polygon_pts(104, 68 - dy_a - 9.0, 3.8, 4, rot_deg=v_row * 10), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="contour"))
        els.append(polygon(regular_polygon_pts(104, 68 + dy_a + 9.0, 3.8, 4, rot_deg=v_row * 10), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="contour"))
        els.append(line(98, 68 - dy_a - 4.0, 101, 68 - dy_a - 6.5, stroke=gp["stroke"], sw=1.0))
        els.append(line(98, 68 + dy_a + 4.0, 101, 68 + dy_a + 6.5, stroke=gp["stroke"], sw=1.0))
    else:
        els.append(path(closed_blob_d(54, 64, 34, 34, n=14, wobble=0.07, phase=v * 0.45), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(40, 72, 13.0, 14.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(38, 70, 4.5, fill=p["shade"], stroke="none"))
        for k in range(4):
            gy = 40.0 + k * 6.5
            els.append(path(f"M 46 {fmt(gy)} Q 62 {fmt(gy - 5.5)} 74 {fmt(gy + 2)}", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        n_ab = 3 + (v % 2)
        for k in range(n_ab):
            ay = 34.0 + k * 21.0
            ax = 97.0 + (k % 2) * 5.0
            els.append(path(mini_igg_d(ax, ay, sc=1.15, rot_deg=20 + k * 25 + v * 7), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(74, 56, 88, 56, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 14. Engineered E. coli Rod & Outer-Membrane Vesicles (OMVs) ---
def r14_ecoli_omv_chassis(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    tilt = -18.0 + (v % 5) * 9.0

    # Gram-negative outer membrane + inner cytoplasmic membrane (periplasmic space)
    els.append(polygon(capsule_pts(54, 66, 22, 16, rot_deg=tilt), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(polygon(capsule_pts(54, 66, 19, 12.2, rot_deg=tilt), fill=gp["tint"], stroke=p["base"], sw=1.1, role="detail"))

    # Engineered expression plasmid rings inside cytoplasm
    els.append(circle(44, 66, 6.2, fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(circle(62, 65, 5.2, fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
    # Nucleoid folded loop
    els.append(path(wavy_d(48, 72, 68, 70, amp=2.2, waves=2.5), fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Peritrichous flagella trailing on left
    els.append(path(wavy_d(28, 60, 17, 46, amp=2.5, waves=2.0, phase=v * 0.4), fill="none", stroke=gp["stroke"], sw=1.1, role="detail"))
    els.append(path(wavy_d(26, 72, 17, 86, amp=2.5, waves=2.0, phase=v * 0.4 + 1.0), fill="none", stroke=gp["stroke"], sw=1.1, role="detail"))

    # Budding Outer-Membrane Vesicles (OMVs) carrying surface-displayed heterologous antigens
    omv_coords = [(88, 40, 7.0), (100, 62, 6.2), (90, 86, 6.8), (74, 34, 5.2)]
    n_omv = 3 + (v % 2)
    for idx in range(n_omv):
        ox, oy, orad = omv_coords[idx]
        els.append(circle(ox, oy, orad, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(ox, oy, orad * 0.42, fill=ter["base"], stroke="none"))
        # Surface displayed antigen spikes around OMV
        sp_cmds = []
        for s in range(4):
            a = math.radians(s * 90.0 + v * 15)
            sp_cmds.append(f"M {fmt(ox + orad * math.cos(a))} {fmt(oy + orad * math.sin(a))} L {fmt(ox + (orad + 2.8) * math.cos(a))} {fmt(oy + (orad + 2.8) * math.sin(a))}")
        els.append(path(" ".join(sp_cmds), fill="none", stroke=ter["stroke"], sw=1.05, role="detail"))
    return els


# --- 15. Bacillus Gram-Positive Secretory Chassis & Endospore ---
def r15_bacillus_spore_secretor(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("endospore", "secretor", "germination")[v % 3])
    v_col, v_row = v % 5, v // 5

    if mode == "secretor":
        # Centered Gram-positive Bacillus cell with thick peptidoglycan wall + Sec/Tat translocons secreting enzymes
        cy_c = 77.0 + (v_row % 3) * 1.2
        els.append(polygon(capsule_pts(64, cy_c, 25, 17, rot_deg=0), fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(capsule_pts(64, cy_c, 21, 12.5, rot_deg=0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        # SecYEG / Tat pore channels across thick peptidoglycan wall
        n_pores = 3 + (v_col % 3)
        for k in range(n_pores):
            px = 46.0 + k * (36.0 / max(1, n_pores - 1))
            els.append(rect(px - 2.3, cy_c - 19.0, 4.6, 7.5, rx=1.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
            els.extend(arrow_seg(px, cy_c - 16.0, px, 35.0 + (v_row % 3) * 2.0, sec["stroke"], sw=1.15, head=2.8))
        # Secreted extracellular industrial enzymes (amylases/proteases) floating above cell
        n_enz = 4 + (v_row % 3)
        enz = [(34.0 + k * (60.0 / max(1, n_enz - 1)), 25.0 + ((k + v_col) % 2) * 5.0, 3.6) for k in range(n_enz)]
        els.append(path(dots_path(enz), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
        # Intracellular high-copy expression plasmid & nucleoid wave
        els.append(circle(52.0 + v_col * 1.4, cy_c, 5.8, fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(path(wavy_d(66, cy_c - 2, 82, cy_c + 2, amp=2.2, waves=2.0), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    else:
        # Sporulating Bacillus rod with asymmetric septum, refractile layered endospore & flagellar/thermal resilience halo
        tilt = -12.0 + v_col * 6.0
        els.append(polygon(capsule_pts(64, 64, 27, 18.5, rot_deg=tilt), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(capsule_pts(64, 64, 23, 14.2, rot_deg=tilt), fill=gp["tint"], stroke=p["base"], sw=1.1, role="detail"))
        # Refractile endospore nested at polar end
        sx, sy = 75.0 + (v_row % 3), 64.0 + math.sin(math.radians(tilt)) * 11.0
        els.append(ellipse(sx, sy, 11.5 + (v_row % 3) * 0.6, 9.2 + (v_col % 3) * 0.4, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(sx, sy, 7.8, 5.8, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(sx, sy, 4.0, 3.0, fill=ter["tint"], stroke=ter["stroke"], sw=0.95, role="detail"))
        # Asymmetric sporulation septum dividing mother cell & forespore
        sep_x = 56.0 + (v_row % 3) * 1.2
        els.append(line(sep_x, 48, sep_x, 80, stroke=p["stroke"], sw=1.3, dash="3 2"))
        # Mother cell chromosome & engineering plasmid
        els.append(path(wavy_d(38, 60, 52, 68, amp=3.0, waves=2.5), fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(circle(44, 64, 4.8, fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))
        els.append(dashed_ring(sx, sy, 14.5 + (v_row % 3) * 0.8, stroke=sec["shade"], sw=0.95, dash="2.5 2"))
        # Top & bottom stress/heat-resistance shield arcs (gives balanced vertical height >= 48px)
        els.append(path(wavy_d(40, 36, 88, 36, amp=2.0, waves=3.0), fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))
        els.append(path(wavy_d(40, 92, 88, 92, amp=2.0, waves=3.0), fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))
    return els


# --- 16. Pseudomonas Solvent-Tolerant Chassis & RND Efflux Pump ---
def r16_pseudomonas_solvent_chassis(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("efflux_bilayer", "aromatic_catabolism")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "efflux_bilayer":
        els.extend(lipid_bilayer(18, 110, 42.0 + (v_row % 3) * 1.5, 6.0, p, curve=0.0, head_r=1.8, max_heads_per_leaflet=14, gap_ranges=[(55, 73)]))
        els.extend(lipid_bilayer(18, 110, 82.0 + (v_col % 3) * 1.4, 6.0, gp, curve=0.0, head_r=1.8, max_heads_per_leaflet=14, gap_ranges=[(54, 74)]))
        els.append(rect(58, 32, 12, 26, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(polygon([cxy(56, 58), cxy(72, 58), cxy(75, 74), cxy(53, 74)], fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(rect(55, 74, 18, 18, rx=4.0, fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64, 96, 64, 22, ter["stroke"], sw=1.3, head=3.5))
        els.append(polygon(regular_polygon_pts(40 + v_col * 2.5, 24, 5.2, 6, rot_deg=v * 12), fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(polygon(regular_polygon_pts(88 - v_row * 2.5, 24, 5.2, 6, rot_deg=-v * 12), fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    else:
        els.append(polygon(capsule_pts(62, 64, 24, 16, rot_deg=(v_row - 2) * 3.0), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(wavy_d(22, 60, 16, 48, amp=2.2, waves=2.0), fill="none", stroke=gp["stroke"], sw=1.15, role="detail"))
        els.append(path(wavy_d(22, 68, 16, 80, amp=2.2, waves=2.0), fill="none", stroke=gp["stroke"], sw=1.15, role="detail"))
        els.append(polygon(regular_polygon_pts(40 + v_col * 1.5, 32, 7.0, 6, rot_deg=v * 13), fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(46, 40, 52, 54, ter["stroke"], sw=1.25, head=3.2))
        els.append(circle(58, 64, 7.8 + (v_col % 3) * 0.7, fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(68, 64, 80, 64, p["stroke"], sw=1.25, head=3.0))
        els.append(polygon(regular_polygon_pts(96, 64, 7.5, 5, rot_deg=v * 15), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    return els


# --- 17. Cyanobacterial Photobioreactor Chassis (Thylakoid & Phycobilisome) ---
def r17_cyanobacteria_photo_chassis(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    cx, cy = 64.0, 70.0
    n_rings = 2 + (v % 2)

    # Outer cyanobacterial cell envelope (coccoid Synechocystis or elongated Synechococcus)
    is_rod = (v % 3 == 1)
    if is_rod:
        els.append(polygon(capsule_pts(cx, cy, 20, 24, rot_deg=0), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Concentric thylakoid lamellae inside rod
        for k in range(n_rings):
            els.append(polygon(capsule_pts(cx, cy, 16 - k * 4.5, 19 - k * 5.0, rot_deg=0), fill="none", stroke=p["shade"], sw=1.25, role="contour"))
    else:
        els.append(circle(cx, cy, 34.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for k in range(n_rings):
            els.append(dashed_ring(cx, cy, 28.0 - k * 6.5, stroke=p["shade"], sw=1.25, dash="7 2.5"))

    # Central hexagonal CO2-fixing carboxysome
    els.append(polygon(regular_polygon_pts(cx, cy, 9.5, 6, rot_deg=v * 10), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(circle(cx, cy, 3.8, fill=sec["base"], stroke="none"))

    # Phycobilisome fan antennae docked along outer thylakoid
    pbs = [(cx - 18, cy - 16, 2.8), (cx, cy - 23, 2.8), (cx + 18, cy - 16, 2.8), (cx - 18, cy + 16, 2.8), (cx + 18, cy + 16, 2.8)]
    els.append(path(dots_path(pbs), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))

    # Incoming solar photon waves from top + CO2 uptake -> O2 release
    for dx in (-18, 0, 18):
        els.append(path(wavy_d(cx + dx, 17, cx + dx * 0.7, 34, amp=1.9, waves=2.5), fill="none", stroke=ter["stroke"], sw=1.25, role="contour"))
    els.extend(arrow_seg(18, 70, 30, 70, gp["stroke"], sw=1.2, head=3.0))
    els.extend(arrow_seg(98, 70, 110, 70, sec["stroke"], sw=1.2, head=3.0))
    return els


# --- 18. Methanotroph & Acetogen C1-Gas Fermenter Chassis ---
def r18_methanotroph_acetogen_c1(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("methanotroph", "acetogen_wl")[v % 2])
    v_col, v_row = v % 5, v // 5

    # C1 gas bubbles (CH4 / CO / CO2 + H2) rising from bottom micro-sparger into engineered C1 cell
    els.append(rect(24, 98, 80, 7, rx=2.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.25, role="contour"))
    n_b = 4 + (v_col % 4)
    bubs = [(30 + k * (68.0 / max(1, n_b - 1)), 91 - ((k + v_row) % 2) * 5.0 - v_row * 0.6, 2.3 + (k % 2) * 0.5) for k in range(n_b)]
    els.append(path(dots_path(bubs), fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))

    # Cell envelope
    cy_c = 54.0 + (v_row - 2) * 1.4
    els.append(polygon(capsule_pts(64, cy_c, 24, 20.5, rot_deg=0), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    if mode == "methanotroph":
        n_icm = 3 + (v_col % 4)
        for k in range(n_icm):
            iy = cy_c - 11.0 + k * (22.0 / max(1, n_icm - 1))
            els.append(line(36, iy, 58, iy, stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(62, cy_c, 76, cy_c, sec["stroke"], sw=1.3, head=3.2))
        els.append(polygon(regular_polygon_pts(84, cy_c, 7.2 + (v_row % 3) * 0.4, 6, rot_deg=v * 11), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    else:
        els.extend(arrow_seg(38, cy_c - 10.0, 58, cy_c, p["stroke"], sw=1.25, head=3.0))
        els.extend(arrow_seg(38, cy_c + 10.0, 58, cy_c, sec["stroke"], sw=1.25, head=3.0))
        els.append(circle(64, cy_c, 6.4 + v_col * 0.45, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(72, cy_c, 85, cy_c, ter["stroke"], sw=1.3, head=3.2))
        bw = 10.2 + v_row * 0.85
        els.append(rect(85, cy_c - bw * 0.5, bw, bw, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))

    els.extend(curved_arrow(84, cy_c - 18.0, 94, 24, 108, 24, ter["stroke"], sw=1.3))
    return els


# --- 19. Modular Polyketide Synthase (PKS) & NRPS Assembly Line ---
def r19_modular_pks_nrps_assembly(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    n_mod = cfg.get("modules", 3 if v % 2 == 0 else 4)
    v_col, v_row = v % 5, v // 5

    y_mod = 45.0 + v_row * 1.4
    els.append(line(20, y_mod, 108, y_mod, stroke=gp["stroke"], sw=1.5, role="contour"))
    span = 76.0
    x_start = 26.0
    step = span / max(1, n_mod - 1)

    for m in range(n_mod):
        mx = x_start + m * step
        els.append(circle(mx - 4.5, y_mod, 6.2, fill=p["base"] if m % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(mx + 4.5, y_mod, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        chain_len = 13.0 + m * 6.2 + v_col * 1.0
        els.append(line(mx + 4.5, y_mod + 5.2, mx + 4.5, y_mod + 5.2 + chain_len, stroke=gp["stroke"], sw=1.2, role="detail"))
        beads = [(mx + 4.5, y_mod + 9.0 + k * 5.0, 2.2) for k in range(m + 1)]
        els.append(path(dots_path(beads), fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))

    els.append(polygon(regular_polygon_pts(98, 92, 8.8 + (v_col % 3) * 0.6, 6, rot_deg=v * 15), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.extend(curved_arrow(x_start + (n_mod - 1) * step + 6, y_mod + 24, 96, 74, 98, 82, ter["stroke"], sw=1.25))
    return els


# --- 20. Orthogonal aaRS / Amber-Stop Genetic Code Expansion (ncAA) ---
def r20_orthogonal_aars_ncaa(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)

    # Top-left: Orthogonal aminoacyl-tRNA synthetase (aaRS) charging suppressor tRNA with ncAA star
    els.append(path(closed_blob_d(38, 38, 16, 13, n=10, wobble=0.11, phase=v * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon(regular_polygon_pts(36, 36, 5.2, 5, rot_deg=-90 + v * 10), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))

    # Cloverleaf / L-shaped suppressor tRNA carrying ncAA to ribosome A-site
    tx = 66.0 + (v % 3 - 1) * 2.0
    els.append(path(f"M {fmt(tx)} 30 L {fmt(tx)} 58 M {fmt(tx - 10)} 44 L {fmt(tx + 10)} 44", fill="none", stroke=sec["stroke"], sw=1.5, role="contour"))
    els.append(circle(tx - 12, 44, 4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    els.append(circle(tx + 12, 44, 4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    els.append(circle(tx, 61, 4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    # Charged non-canonical amino acid (ncAA) at 3' CCA stem
    els.append(polygon(regular_polygon_pts(tx, 26, 4.8, 5, rot_deg=-90), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    els.extend(arrow_seg(52, 36, tx - 6, 30, ter["stroke"], sw=1.15, head=2.8))

    # Bottom: Ribosome translating mRNA with highlighted amber UAG stop codon -> site-specific ncAA polypeptide
    els.append(ellipse(68, 82, 24.0, 12.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(line(18, 94, 110, 94, stroke=p["stroke"], sw=1.45, role="contour"))
    # Highlighted UAG amber stop codon triplet box
    els.append(rect(tx - 8, 89, 16, 10, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    # Emerging engineered polypeptide with incorporated ncAA click-chemistry handle
    els.append(path(wavy_d(86, 76, 108, 52, amp=2.2, waves=2.5), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon(regular_polygon_pts(102, 58, 4.6, 5, rot_deg=0), fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
    return els


# --- 21. Continuous Directed Evolution / PACE Phage-Assisted Lagoon ---
def r21_pace_directed_evolution(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    # Left: Host-cell chemostat turbidostat vessel feeding naive E. coli cells into central PACE lagoon
    els.append(rect(18, 36, 26, 48, rx=4.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
    ch_liq = 48.0 + v_col * 2.4
    els.append(rect(19.5, ch_liq, 23, 82.5 - ch_liq, rx=2.5, fill=p["tint"], stroke="none"))
    els.append(polygon(capsule_pts(31, 64, 4.5, 2.5, rot_deg=10 + v_col * 9), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(polygon(capsule_pts(31, 75, 4.5, 2.5, rot_deg=-25 + v_row * 9), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Peristaltic feed transfer tube from chemostat -> lagoon
    els.append(path("M 44 46 L 56 46 L 56 36", fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(44, 46, 55, 46, p["stroke"], sw=1.25, head=3.0))

    # Right-center: Continuous-flow selection lagoon vessel (fixed volume, rapid washout)
    els.append(rect(56, 32, 42, 62, rx=5.5, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
    lag_liq = 44.0 + v_row * 2.2
    els.append(rect(57.5, lag_liq, 39, 92.5 - lag_liq, rx=3.5, fill=sec["tint"], stroke="none"))
    sb_w = 15.0 + (v_col % 4) * 1.4
    els.append(rect(77.0 - sb_w * 0.5, 86, sb_w, 4.2, rx=2.0, fill=gp["shade"], stroke=gp["stroke"], sw=1.0, role="detail"))

    # Filamentous M13 selection phages (wavy filaments + capsid bead) infecting host cells in lagoon
    n_ph = 3 + (v_col % 3)
    for k in range(n_ph):
        px = 62.0 + k * (24.0 / max(1, n_ph - 1))
        py = 52.0 + ((k + v_row) % 2) * 12.0 + v_row * 0.8
        els.append(path(wavy_d(px, py, px + 7.5, py + 10, amp=1.6, waves=2.0), fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(circle(px, py, 2.4, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))

    # Inducer mutagenesis drip on top + continuous waste outflow siphon on far right
    els.extend(arrow_seg(77, 18, 77, 30, ter["stroke"], sw=1.25, head=3.2))
    siph_y = 50.0 + v_row * 2.4
    els.append(path(f"M 98 {fmt(siph_y)} L 108 {fmt(siph_y)} L 108 94", fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
    els.extend(arrow_seg(108, 78, 108, 96, gp["stroke"], sw=1.2, head=3.2))
    return els


# --- 22. Microdroplet FADS/FACS High-Throughput Enzyme Screening ---
def r22_microdroplet_fads_screening(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    ch_d = (
        "M 18 56 L 62 56 L 108 32 "
        "M 18 72 L 62 72 L 108 96 "
        "M 76 64 L 108 48 M 76 64 L 108 80"
    )
    els.append(path(ch_d, fill="none", stroke=gp["stroke"], sw=1.45, role="contour"))

    lx = 42.0 + v_col * 2.6
    els.append(line(lx, 20, lx, 56, stroke=ter["stroke"], sw=1.4, role="contour"))
    els.append(polygon([cxy(lx - 4, 20), cxy(lx + 4, 20), cxy(lx, 28)], fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    dep_dx = (v_row - 2) * 1.8
    els.append(polygon([cxy(56 + dep_dx, 76), cxy(66 + dep_dx, 76), cxy(63 + dep_dx, 98), cxy(53 + dep_dx, 98)], fill=gp["base"], stroke=gp["stroke"], sw=1.2, role="contour"))
    els.append(line(60 + dep_dx, 98, 60 + dep_dx, 108, stroke=gp["stroke"], sw=1.2, dash="2.5 2"))

    dr_s = 4.6 + (v_row % 4) * 0.35
    drops = [
        (25 + v_row * 0.9, 64, dr_s, False),
        (lx, 64, dr_s + 0.4, True),
        (80 + v_col * 0.9, 47 - v_col * 0.4, dr_s, True),
        (98, 38, dr_s, True),
        (82 + v_row * 0.9, 81 + v_row * 0.4, dr_s - 0.2, False),
        (98, 89, dr_s - 0.2, False),
    ]
    for dx, dy, dr, is_hit in drops:
        col = sec if is_hit else p
        els.append(circle(dx, dy, dr, fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))
        els.append(circle(dx, dy, dr * 0.45, fill=ter["base"] if is_hit else col["base"], stroke="none"))

    els.extend(curved_arrow(62, 72, 68, 58 + v_row, 76, 50, sec["stroke"], sw=1.2, dash="2.5 1.8"))
    return els


# --- 23. Metabolic Flux Balance Analysis (FBA) Split-Pathway Network ---
def r23_metabolic_fba_flux_network(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("split_flux", "flux_cone")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "flux_cone":
        els.append(path(axes_d(22, 22, 106, 104, 4, 4), fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
        x_opt = 68.0 + v_col * 4.2
        y_opt = 30.0 + v_row * 3.4
        poly_pts = [cxy(22, 104), cxy(22, 34), cxy(x_opt, y_opt), cxy(98, 72), cxy(98, 104)]
        els.append(polygon(poly_pts, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        inner_x = 50.0 + (v_col % 4) * 3.5
        inner_pts = [cxy(inner_x, 104), cxy(x_opt, y_opt), cxy(98, 72), cxy(98, 104)]
        els.append(polygon(inner_pts, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(line(x_opt, y_opt, x_opt, 104, stroke=ter["shade"], sw=1.0, dash="2.5 2"))
        els.append(line(22, y_opt, x_opt, y_opt, stroke=ter["shade"], sw=1.0, dash="2.5 2"))
        els.append(circle(x_opt, y_opt, 4.5, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(circle(98, 72, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(36, 86, x_opt - 4, y_opt + 4, ter["stroke"], sw=1.3, head=3.5, dash="3 2"))
    else:
        bx = 51.0 + v_col * 1.5
        nodes = [
            (28, 64, 7.2 + (v_row % 3) * 0.4, p),
            (bx, 64, 8.0, p),
            (84, 34 + (v_row % 3) * 1.6, 7.8, sec),
            (84, 64, 6.4 + (v_col % 3) * 0.4, ter),
            (84, 94 - (v_row % 3) * 1.6, 6.5, gp),
        ]
        els.extend(arrow_seg(36, 64, bx - 9.0, 64, p["stroke"], sw=1.6, head=3.6))
        els.extend(arrow_seg(bx + 6.0, 57, 77, 40, sec["stroke"], sw=1.65, head=4.0))
        els.extend(arrow_seg(bx + 9.0, 64, 76, 64, ter["stroke"], sw=1.25, head=3.2))
        els.extend(arrow_seg(bx + 6.0, 71, 77, 88, gp["shade"], sw=0.95, head=2.8, dash="2.5 2"))
        kx = bx + 14.0 + v_row * 0.9
        els.append(path(f"M {fmt(kx - 4)} 76 L {fmt(kx + 4)} 84 M {fmt(kx + 4)} 76 L {fmt(kx - 4)} 84", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        for nx, ny, nr, col in nodes:
            els.append(circle(nx, ny, nr, fill=col["base"] if col is sec else col["tint"], stroke=col["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(93, 34 + (v_row % 3) * 1.6, 108, 34 + (v_row % 3) * 1.6, sec["stroke"], sw=1.4, head=3.5))
    return els


# --- 24. Cofactor (NADH / NADPH / ATP) Redox & Energy Balancing Cycle ---
def r24_cofactor_redox_balancing(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5
    cx, cy = 64.0, 64.0
    r_loop = 18.5 + v_col * 1.0

    els.append(circle(cx, cy, r_loop, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
    nr = 6.8 + (v_row % 4) * 0.45
    els.append(circle(cx, cy - r_loop, nr, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(circle(cx, cy + r_loop, nr, fill=gp["tint"], stroke=gp["stroke"], sw=1.3, role="contour"))
    els.extend(curved_arrow(cx - r_loop + 2, cy + 6, cx - r_loop - 8, cy, cx - r_loop + 2, cy - 8, p["stroke"], sw=1.35))
    els.extend(curved_arrow(cx + r_loop - 2, cy - 8, cx + r_loop + 8, cy, cx + r_loop - 2, cy + 6, sec["stroke"], sw=1.35))

    eh = 28.0 + v_row * 1.8
    ey = 64.0 - eh * 0.5
    els.append(rect(18, ey, 18, eh, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(27, 22, 27, ey - 2.0, p["stroke"], sw=1.25, head=3.2))
    els.extend(arrow_seg(27, ey + eh + 2.0, 27, 106, p["stroke"], sw=1.25, head=3.2))

    els.append(rect(92, ey, 18, eh, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(101, 22, 101, ey - 2.0, sec["stroke"], sw=1.25, head=3.2))
    els.extend(arrow_seg(101, ey + eh + 2.0, 101, 106, sec["stroke"], sw=1.25, head=3.2))

    bal = -12.0 + v * 1.0
    els.append(line(44, 104, 84, 104, stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(polygon([cxy(64 + bal, 98), cxy(60 + bal, 104), cxy(68 + bal, 104)], fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 25. Dynamic Biosensor Feedback-Control Metabolite Valve ---
def r25_dynamic_biosensor_valve(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    # Top pathway: Substrate -> Intermediate Metabolite (sensed) -> Final Product (via valve-controlled enzyme)
    y_top = 34.0 + (v_row - 2) * 1.6
    mx = 60.0 + (v_col - 2) * 2.5
    els.append(circle(26, y_top, 7.2 + (v_col % 3) * 0.4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(polygon(regular_polygon_pts(mx, y_top, 8.2 + (v_row % 3) * 0.4, 6, rot_deg=v * 13), fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(circle(102, y_top, 7.2 + (v_row % 3) * 0.4, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.extend(arrow_seg(35, y_top, mx - 10.0, y_top, p["stroke"], sw=1.35, head=3.4))
    els.extend(arrow_seg(mx + 10.0, y_top, 93, y_top, sec["stroke"], sw=1.35, head=3.4))

    # Dynamic metabolic valve bowtie symbol on downstream reaction arrow
    vx = 0.5 * (mx + 10.0 + 93.0)
    vw = 4.6 + (v_col % 3) * 0.6
    els.append(polygon([cxy(vx - vw, y_top - 6.5), cxy(vx + vw, y_top + 6.5), cxy(vx + vw, y_top - 6.5), cxy(vx - vw, y_top + 6.5)], fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Middle: Allosteric metabolite biosensor transcription factor (FapR / FadR / LysG)
    by = 65.0 + (v_col - 2) * 1.4
    els.append(ellipse(mx, by, 13.0 + (v_row % 3) * 1.2, 8.2 + (v_col % 3) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(mx, y_top + 10.0, mx, by - 9.5, ter["stroke"], sw=1.25, head=3.0, dash="2.5 1.8"))

    # Bottom: Dual-action transcriptional feedback DNA strand (represses upstream overflow + activates downstream sink)
    els.append(line(18, 96, 110, 96, stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(path(sbol_promoter_d(26, 96, 11, 9), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon(sbol_cds_pts(38, 96, 20.0 + v_col * 1.2, 10, 4.5), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(path(sbol_promoter_d(70, 96, 11, 9), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(polygon(sbol_cds_pts(82, 96, 22.0 + (v_row % 3) * 1.4, 10, 4.5), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Feedback wires: negative feedback to upstream (left) + feedforward activation to downstream valve (right)
    els.append(curved_blunt(mx - 14.0, by + 2.0, 32, 72, 30, 82, p["stroke"], sw=1.3))
    els.extend(curved_arrow(mx + 14.0, by + 2.0, 94, 72, vx + 2.0, y_top + 10.0, sec["stroke"], sw=1.3))
    return els


# --- 26. Fed-Batch Stirred-Tank Bioreactor (Rushton Impellers & Sparger) ---
def r26_stirred_tank_bioreactor(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5
    n_imp = cfg.get("impellers", 2 if v % 2 == 0 else 3)

    els.append(path("M 36 28 L 36 86 Q 36 104 64 104 Q 92 104 92 86 L 92 28 Z", fill=gp["tint"], stroke=gp["stroke"], sw=1.5, role="contour"))
    y_liq = 40.0 + v_col * 2.8
    els.append(path(f"M 38 {fmt(y_liq)} L 38 86 Q 38 102 64 102 Q 90 102 90 86 L 90 {fmt(y_liq)} Z", fill=p["tint"], stroke="none"))
    els.append(path(wavy_d(38, y_liq, 90, y_liq, amp=1.6, waves=2.5 + (v_row % 3) * 0.5), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(rect(32, 24, 64, 5.5, rx=1.8, fill=gp["base"], stroke=gp["stroke"], sw=1.3, role="contour"))
    els.append(rect(57, 17, 14, 7.5, rx=2.0, fill=gp["shade"], stroke=gp["stroke"], sw=1.2, role="contour"))
    els.append(line(42, 42, 42, 88, stroke=gp["shade"], sw=1.1, role="detail"))
    els.append(line(86, 42, 86, 88, stroke=gp["shade"], sw=1.1, role="detail"))

    els.append(line(64, 29, 64, 90, stroke=gp["stroke"], sw=1.5, role="contour"))
    imp_ys = [61, 80] if n_imp == 2 else [55, 69, 83]
    imp_hw = 13.5 + (v_row % 4) * 1.1
    for iy in imp_ys:
        els.append(line(64 - imp_hw, iy, 64 + imp_hw, iy, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(64 - imp_hw, iy - 3.0, 5.5, 6.0, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(64 + imp_hw - 5.5, iy - 3.0, 5.5, 6.0, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    els.append(line(52, 95, 76, 95, stroke=sec["stroke"], sw=1.4, role="contour"))
    n_b = 5 + (v_row % 4)
    bubs = [(52 + (k % 4) * 7.5 + (v_col % 2), 91 - (k // 4) * 11.0 - (k % 2) * 3.5, 1.8) for k in range(n_b)]
    els.append(path(dots_path(bubs), fill=sec["tint"], stroke=sec["stroke"], sw=0.85, role="detail"))

    p1_d = 68.0 + v_row * 2.0
    p2_d = 62.0 + v_col * 2.0
    els.append(line(46, 20, 46, p1_d, stroke=ter["stroke"], sw=1.25, role="contour"))
    els.append(circle(46, p1_d, 2.2, fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    els.append(line(81, 20, 81, p2_d, stroke=sec["stroke"], sw=1.25, role="contour"))
    els.append(circle(81, p2_d, 2.2, fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    els.append(path("M 22 44 L 36 44 M 22 86 L 36 86 M 92 44 L 106 44 M 92 86 L 106 86", fill="none", stroke=gp["stroke"], sw=1.25, role="detail"))
    return els


# --- 27. Airlift & Tubular Photobioreactor Loops ---
def r27_airlift_tubular_photobioreactor(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("tubular_loop", "airlift_draft")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "airlift_draft":
        els.append(rect(36, 24, 56, 82, rx=10.0, fill=p["tint"], stroke=gp["stroke"], sw=1.5, role="contour"))
        dt_w = 20.0 + v_col * 1.4
        dt_h = 44.0 + v_row * 1.6
        els.append(rect(64.0 - dt_w * 0.5, 65.0 - dt_h * 0.5, dt_w, dt_h, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        n_b = 5 + (v_col % 4)
        bubs = [(64 + ((k % 3) - 1) * 4.2, 87 - k * (46.0 / max(1, n_b - 1)), 2.0) for k in range(n_b)]
        els.append(path(dots_path(bubs), fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.extend(arrow_seg(64, 78, 64, 48, sec["stroke"], sw=1.35, head=3.5))
        els.extend(arrow_seg(44, 48, 44, 82, p["stroke"], sw=1.3, head=3.2))
        els.extend(arrow_seg(84, 48, 84, 82, p["stroke"], sw=1.3, head=3.2))
        els.append(line(64, 106, 64, 96, stroke=gp["stroke"], sw=1.4, role="contour"))
        els.append(line(56, 96, 72, 96, stroke=sec["stroke"], sw=1.45, role="contour"))
    else:
        n_tubes = 3 + (v_col % 4)
        y_top = 33.0 + (v_col // 2) * 1.4
        dy = 56.0 / max(1, n_tubes - 1) if n_tubes > 3 else 24.0
        tw = 55.0 + v_row * 1.4 + (v_col % 2) * 0.7
        for k in range(n_tubes):
            ty = y_top + k * dy
            els.append(rect(22, ty, tw, 7.2, rx=3.5, fill=p["base"] if k % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        for k in range(n_tubes - 1):
            ty1 = y_top + k * dy + 3.6
            ty2 = ty1 + dy
            if k % 2 == 0:
                els.append(path(f"M {fmt(22 + tw)} {fmt(ty1)} A 6 {fmt(dy * 0.5)} 0 0 1 {fmt(22 + tw)} {fmt(ty2)}", fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
            else:
                els.append(path(f"M 22 {fmt(ty1)} A 6 {fmt(dy * 0.5)} 0 0 0 22 {fmt(ty2)}", fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
        deg_x = 90.0 + (v_row % 3) * 1.2
        els.append(rect(deg_x, 28, 107.0 - deg_x, 72, rx=4.5, fill=sec["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
        y_bot_c = y_top + (n_tubes - 1) * dy + 3.6
        els.append(path(f"M {fmt(22 + tw)} {fmt(y_top + 3.6)} L {fmt(deg_x)} {fmt(y_top + 3.6)} M {fmt(22 + tw)} {fmt(y_bot_c)} L {fmt(deg_x)} {fmt(y_bot_c)}", fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
        n_rays = 3 + (v_row % 2)
        for k in range(n_rays):
            lx = 30.0 + k * (46.0 / max(1, n_rays - 1))
            els.append(path(wavy_d(lx, 18, lx, 31, amp=1.8, waves=2.0 + (v_col % 2) * 0.5), fill="none", stroke=ter["stroke"], sw=1.2, role="contour"))
    return els


# --- 28. Single-Use Rocking Wave Bioreactor ---
def r28_wave_rocking_bioreactor(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    tilt = -9.0 + (v % 5) * 4.5  # rocking angle degrees
    rad = math.radians(tilt)
    ct, st = math.cos(rad), math.sin(rad)

    def rot(x: float, y: float) -> Tuple[float, float]:
        dx, dy = x - 64.0, y - 76.0
        return cxy(64.0 + dx * ct - dy * st, 76.0 + dx * st + dy * ct)

    # Rocking pedestal base & pivot fulcrum
    els.append(rect(34, 96, 60, 10, rx=3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(polygon([cxy(56, 96), cxy(64, 84), cxy(72, 96)], fill=gp["base"], stroke=gp["stroke"], sw=1.3, role="contour"))
    # Tilted heated rocking tray
    tray = [rot(22, 76), rot(106, 76), rot(106, 82), rot(22, 82)]
    els.append(polygon(tray, fill=gp["shade"], stroke=gp["stroke"], sw=1.3, role="contour"))

    # Inflated sterile single-use pillow bag resting on tilted tray
    bag_pts = [rot(24, 76), rot(26, 48), rot(44, 38), rot(84, 38), rot(102, 48), rot(104, 76)]
    els.append(polygon(bag_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Internal undulating wave culture broth inside bag
    wave_pts: List[Tuple[float, float]] = [rot(25, 75)]
    for i in range(17):
        lx = 25.0 + 78.0 * i / 16.0
        ly = 60.0 + 3.2 * math.sin(2.0 * math.pi * 1.5 * i / 16.0 + v * 0.6)
        wave_pts.append(rot(lx, ly))
    wave_pts.append(rot(103, 75))
    els.append(polygon(wave_pts, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))

    # Sterile gas inlet filter (left) and exhaust vent filter (right) on top of bag
    p_in = rot(38, 38)
    p_out = rot(90, 38)
    els.append(line(p_in[0], p_in[1], p_in[0] - 4, clamp(p_in[1] - 12), stroke=sec["stroke"], sw=1.25, role="contour"))
    els.append(circle(p_in[0] - 4, clamp(p_in[1] - 14), 4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
    els.append(line(p_out[0], p_out[1], p_out[0] + 4, clamp(p_out[1] - 12), stroke=ter["stroke"], sw=1.25, role="contour"))
    els.append(circle(p_out[0] + 4, clamp(p_out[1] - 14), 4.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))

    # Bidirectional rocking motion arc arrows beneath tray
    els.extend(curved_arrow(24, 92, 32, 86, 42, 88, ter["stroke"], sw=1.15, head=2.8))
    els.extend(curved_arrow(104, 92, 96, 86, 86, 88, ter["stroke"], sw=1.15, head=2.8))
    return els


# --- 29. Continuous Perfusion ATF (Alternating Tangential Flow) Filter ---
def r29_continuous_perfusion_atf(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    # Left: Perfusion bioreactor vessel with high-density cell suspension
    els.append(rect(18, 28, 34, 68, rx=6.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
    liq_y = 42.0 + v_col * 2.5
    els.append(rect(20, liq_y, 30, 94.0 - liq_y, rx=4.0, fill=p["tint"], stroke="none"))
    els.append(line(35, 22, 35, 84, stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(line(26, 72 + v_row * 1.4, 44, 72 + v_row * 1.4, stroke=p["stroke"], sw=1.4, role="contour"))
    n_c = 4 + (v_row % 4)
    cells = [(25 + (k % 3) * 8.5, 56 + (k // 3) * 14.0 + (k % 2) * 3.0, 2.2) for k in range(n_c)]
    els.append(path(dots_path(cells), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Center-right: Hollow-fiber ATF retention cartridge housing (vertical bundle of 3..6 membrane fibers)
    els.append(rect(68, 28, 20, 52, rx=3.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
    n_fib = 3 + (v_col % 4)
    for k in range(n_fib):
        fx = 71.5 + k * (13.0 / max(1, n_fib - 1))
        els.append(line(fx, 31, fx, 77, stroke=sec["stroke"], sw=1.05, role="detail"))

    # Bottom: Alternating diaphragm pump dome (pressure/exhaust cycle reciprocating flow)
    els.append(circle(78, 96, 10.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M 68 96 Q 78 {fmt(89 + v_row * 3.0)} 88 96", fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(line(78, 80, 78, 85.5, stroke=gp["stroke"], sw=1.4, role="contour"))

    els.append(path("M 52 78 L 62 78 L 62 34 L 68 34", fill="none", stroke=gp["stroke"], sw=1.4, role="contour"))
    els.extend(arrow_seg(56, 52, 56, 40, p["stroke"], sw=1.2, head=2.8))
    els.extend(arrow_seg(62, 42, 62, 54, p["stroke"], sw=1.2, head=2.8))

    hy = 48.0 + v_col * 2.8
    els.extend(arrow_seg(88, hy, 109, hy, sec["stroke"], sw=1.4, head=3.5))
    els.extend(arrow_seg(26, 18, 26, 28, ter["stroke"], sw=1.25, head=3.0))
    return els


# --- 30. Tangential Flow Filtration (TFF) UF/DF Cassette ---
def r30_tff_ufdf_cassette(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5
    n_plates = 3 + (v_col % 4)

    ep_h = 6.2 + (v_row % 3) * 0.7
    els.append(rect(24, 34, 80, ep_h, rx=2.0, fill=gp["base"], stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(rect(24, 91.0 - ep_h, 80, ep_h, rx=2.0, fill=gp["base"], stroke=gp["stroke"], sw=1.35, role="contour"))
    els.append(line(29, 30, 29, 95, stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(line(99, 30, 99, 95, stroke=gp["stroke"], sw=1.45, role="contour"))

    h_tot = 41.0
    dy = h_tot / n_plates
    for k in range(n_plates):
        my = 42.5 + k * dy
        els.append(rect(34, my, 60, dy - 2.2, rx=1.4, fill=p["tint"] if k % 2 == 0 else sec["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(line(36, my + (dy - 2.2) * 0.5, 92, my + (dy - 2.2) * 0.5, stroke=p["shade"], sw=0.95, dash="3 2"))

    fy = 57.0 + v_row * 2.4
    els.extend(arrow_seg(17, fy, 33, fy, p["stroke"], sw=1.4, head=3.4))
    els.extend(arrow_seg(95, fy, 110, fy, p["stroke"], sw=1.4, head=3.4))
    els.append(path(f"M 105 {fmt(fy)} L 105 22 L 22 22 L 22 {fmt(fy - 4)}", fill="none", stroke=p["stroke"], sw=1.2, dash="3.5 2", role="detail"))
    els.append(circle(64, 22, 6.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    n_ang = math.radians(-140.0 + v * 11.0)
    els.append(line(64, 22, 64 + 4.4 * math.cos(n_ang), 22 + 4.4 * math.sin(n_ang), stroke=ter["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(64, 91, 64, 108, sec["stroke"], sw=1.35, head=3.4))
    return els


# --- 31. Protein A Affinity Chromatography Skid & FPLC Chromatogram ---
def r31_protein_a_fplc_skid(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    els.append(rect(20, 26, 24, 68, rx=4.0, fill=p["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(rect(18, 22, 28, 5.5, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.2, role="contour"))
    els.append(rect(18, 92, 28, 5.5, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.2, role="contour"))
    beads = [(27 + (k % 2) * 10, 36 + (k // 2) * 12, 3.0) for k in range(8)]
    els.append(path(dots_path(beads), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(path(mini_igg_d(32, 60, sc=0.95, rot_deg=0), fill="none", stroke=sec["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(32, 16, 32, 22, p["stroke"], sw=1.2, head=2.6))
    els.extend(arrow_seg(32, 98, 32, 109, sec["stroke"], sw=1.2, head=2.8))

    els.append(path(axes_d(52, 22, 109, 102, 4, 3), fill="none", stroke=gp["stroke"], sw=1.3, role="contour"))
    pk_ft = 59.5 + v_row * 1.4
    pk_el = 84.0 + v_col * 3.0
    uv = gauss_pts(53, 108, 101.5, [(pk_ft, 22.0 + v_col * 1.5, 3.4), (pk_el, 58.0 + v_row * 3.5, 3.8 + (v_col % 3) * 0.45)], n=40, ymin=24)
    els.append(path(poly_d(uv) + " L 108 101.5 L 53 101.5 Z", fill=p["tint"], stroke="none"))
    els.append(path(poly_d(uv), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    step_x = pk_el - 8.5
    els.append(path(f"M 53 {fmt(36 + v_row)} L {fmt(step_x)} {fmt(36 + v_row)} L {fmt(step_x + 3)} 86 L 108 86", fill="none", stroke=ter["stroke"], sw=1.25, dash="3 2", role="detail"))
    els.append(path(f"M {fmt(pk_el - 6)} 105 L {fmt(pk_el - 6)} 109 L {fmt(pk_el + 6)} 109 L {fmt(pk_el + 6)} 105", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    return els


# --- 32. Ion-Exchange (AEX/CEX) & Hydrophobic Interaction (HIC) Polishing ---
def r32_iex_hic_polishing_columns(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("iex_resin", "dual_polish")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "dual_polish":
        for idx, (cx, col) in enumerate([(34, p), (84, sec)]):
            els.append(rect(cx - 12, 30, 24, 62, rx=4.0, fill=col["tint"], stroke=col["stroke"], sw=1.4, role="contour"))
            els.append(rect(cx - 14, 26, 28, 5.0, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.15, role="contour"))
            els.append(rect(cx - 14, 91, 28, 5.0, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.15, role="contour"))
            by = 41.0 + idx * 12.0 + v_col * 2.2 + v_row * 1.1
            els.append(rect(cx - 10.5, by, 21, 8.0 + (v_row % 3), rx=1.5, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))
            els.append(rect(cx - 10.5, by + 13.0, 21, 5.5, rx=1.2, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
        els.append(path("M 34 96 L 34 106 L 59 106 L 59 20 L 84 20 L 84 26", fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(59, 68, 59, 50, ter["stroke"], sw=1.3, head=3.2))
        els.extend(arrow_seg(84, 96, 84, 109, sec["stroke"], sw=1.35, head=3.2))
    else:
        br = 32.0 + (v_row % 4) * 0.9
        els.append(circle(64, 68, br, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
        n_lig = 5 + v_col
        for k in range(n_lig):
            th = math.radians(-160.0 + k * (140.0 / max(1, n_lig - 1)))
            x0, y0 = 64.0 + br * math.cos(th), 68.0 + br * math.sin(th)
            x1, y1 = 64.0 + (br + 8.0) * math.cos(th), 68.0 + (br + 8.0) * math.sin(th)
            els.append(line(x0, y0, x1, y1, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(x1, y1, 3.1, fill=p["base"] if k % 2 == 0 else sec["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(64, 58, 12.0, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 80, 7.0, 5, rot_deg=v * 15), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(20, 22, 108, 22, sec["stroke"], sw=1.3, head=3.5))
    return els


# --- 33. Depth Filtration & Viral Inactivation / Nanofiltration Train ---
def r33_depth_viral_nanofiltration(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("nanofilter", "depth_train")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "depth_train":
        els.append(rect(18, 36, 20, 56, rx=3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.35, role="contour"))
        els.append(path("M 21 44 L 35 54 M 35 44 L 21 54 M 21 62 L 35 72 M 35 62 L 21 72 M 21 80 L 35 86", fill="none", stroke=gp["shade"], sw=1.05, role="detail"))
        els.append(rect(52, 40, 24, 48, rx=5.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
        wy = 49.0 + v_col * 2.4
        els.append(path(wavy_d(54, wy, 74, wy, amp=1.6, waves=2.0 + (v_row % 3) * 0.5), fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))
        els.append(rect(90, 36, 20, 56, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        n_l = 3 + (v_row % 4)
        for k in range(n_l):
            ly = 44.0 + k * (40.0 / max(1, n_l - 1))
            els.append(line(92, ly, 108, ly, stroke=p["stroke"], sw=1.05, dash="2.5 1.8"))
        els.extend(arrow_seg(38, 64, 51, 64, gp["stroke"], sw=1.3, head=3.0))
        els.extend(arrow_seg(76, 64, 89, 64, gp["stroke"], sw=1.3, head=3.0))
    else:
        my = 50.0 + (v_row % 4) * 1.4
        els.append(rect(20, my, 88, 22, rx=3.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
        for px in (34, 54, 74, 94):
            els.append(rect(px - 2.2, my, 4.4, 22, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        for vx in (34, 64, 92):
            vy = 32.0 + v_col * 1.4
            els.append(polygon(regular_polygon_pts(vx, vy, 7.8, 6, rot_deg=v * 11), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
            els.append(circle(vx, vy, 3.0, fill=sec["tint"], stroke="none"))
        for mx in (34, 54, 74, 94):
            els.append(path(mini_igg_d(mx, 94, sc=0.95, rot_deg=0), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(24, 22, 24, my - 4.0, gp["stroke"], sw=1.15, head=2.8))
    return els


# --- 34. Continuous Spray-Dryer & Lyophilizer Freeze-Dried Cake Vial ---
def r34_spray_dryer_lyophilizer_vial(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("lyo_vial", "spray_dryer")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "spray_dryer":
        els.append(polygon([cxy(24, 28), cxy(70, 28), cxy(70, 66), cxy(52, 92), cxy(42, 92), cxy(24, 66)], fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(rect(42, 18, 10, 11, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.2, role="contour"))
        cone_hw = 14.0 + v_col * 1.1
        els.append(polygon([cxy(47, 29), cxy(47 - cone_hw, 56), cxy(47 + cone_hw, 56)], fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path("M 70 42 L 94 42", fill="none", stroke=gp["stroke"], sw=1.35, role="contour"))
        els.append(polygon([cxy(84, 34), cxy(106, 34), cxy(106, 56), cxy(99, 78), cxy(91, 78), cxy(84, 56)], fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(rect(88, 78, 14, 22, rx=2.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        fill_h = 8.0 + v_row * 1.8
        els.append(rect(90, 98.0 - fill_h, 10, fill_h, rx=1.2, fill=ter["base"], stroke="none"))
        n_pt = 5 + (v_col % 4)
        pts = [(38 + (k % 3) * 8.0, 62 + (k // 3) * 9.0, 1.8) for k in range(n_pt)]
        els.append(path(dots_path(pts), fill=ter["base"], stroke=ter["stroke"], sw=0.85, role="detail"))
    else:
        els.append(rect(20, 98, 88, 8.0, rx=2.0, fill=gp["base"], stroke=gp["stroke"], sw=1.35, role="contour"))
        vial_d = "M 42 40 L 42 48 Q 36 52 36 60 L 36 96 Q 36 98 40 98 L 88 98 Q 92 98 92 96 L 92 60 Q 92 52 86 48 L 86 40 Z"
        els.append(path(vial_d, fill=gp["tint"], stroke=gp["stroke"], sw=1.5, role="contour"))
        st_y = 26.0 + v_row * 1.1
        els.append(rect(38, st_y, 52, 8.0, rx=2.2, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(rect(46, st_y + 8.0, 12, 10.0, rx=1.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(rect(70, st_y + 8.0, 12, 10.0, rx=1.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
        cake_h = 20.0 + v_col * 2.8
        els.append(rect(38, 96.5 - cake_h, 52, cake_h, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        n_p = 6 + (v_row % 4)
        pores = [(45 + (k % 4) * 12.0, 91 - (k // 4) * 7.5, 1.9) for k in range(n_p)]
        els.append(path(dots_path(pores), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        els.extend(arrow_seg(64, 62, 64, 19, ter["stroke"], sw=1.25, head=3.2, dash="2.5 2"))
    return els


# --- 35. Automated DBTL (Design-Build-Test-Learn) Biofoundry Cycle ---
def r35_dbtl_biofoundry_cycle(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    cx, cy = 64.0, 64.0
    R = 30.0
    rot0 = (v % 4) * 90.0

    # Central circular closed-loop biofoundry ring
    els.append(dashed_ring(cx, cy, R, stroke=gp["stroke"], sw=1.2, dash="4 2.5"))

    # 4 Quadrant Station Badges: Design (DNA helix), Build (Liquid handler/colony plate), Test (Microplate reader), Learn (ML curve)
    quads = [
        (cx, cy - R, p, "design"),
        (cx + R, cy, sec, "build"),
        (cx, cy + R, ter, "test"),
        (cx - R, cy, gp, "learn"),
    ]
    for idx, (qx, qy, col, kind) in enumerate(quads):
        els.append(circle(qx, qy, 13.5, fill=col["tint"], stroke=col["stroke"], sw=1.4, role="contour"))
        if kind == "design":
            # Mini DNA strand glyph
            els.append(path(wavy_d(qx - 7, qy - 2, qx + 7, qy - 2, amp=2.2, waves=1.5), fill="none", stroke=col["stroke"], sw=1.2, role="detail"))
            els.append(path(wavy_d(qx - 7, qy + 2, qx + 7, qy + 2, amp=-2.2, waves=1.5), fill="none", stroke=col["base"], sw=1.2, role="detail"))
        elif kind == "build":
            # Mini 4-channel pipette / 2x2 microwell build grid
            els.append(path(dots_path([(qx - 4, qy - 4, 2.2), (qx + 4, qy - 4, 2.2), (qx - 4, qy + 4, 2.2), (qx + 4, qy + 4, 2.2)]), fill=col["base"], stroke=col["stroke"], sw=0.9, role="detail"))
        elif kind == "test":
            # Mini bar-chart readout
            els.append(rect(qx - 6, qy, 3.2, 6, fill=col["base"], stroke=col["stroke"], sw=0.8, role="detail"))
            els.append(rect(qx - 1.5, qy - 4, 3.2, 10, fill=col["base"], stroke=col["stroke"], sw=0.8, role="detail"))
            els.append(rect(qx + 3, qy - 6, 3.2, 12, fill=col["base"], stroke=col["stroke"], sw=0.8, role="detail"))
        else:
            # Mini ML neural node triad
            els.append(path(f"M {fmt(qx - 5)} {fmt(qy + 4)} L {fmt(qx)} {fmt(qy - 5)} L {fmt(qx + 5)} {fmt(qy + 4)} Z", fill="none", stroke=col["stroke"], sw=1.15, role="detail"))
            els.append(circle(qx, qy - 5, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.8, role="detail"))

    # 4 Clockwise curved transition arrows linking D -> B -> T -> L -> D
    els.extend(curved_arrow(78, 36, 92, 40, 92, 49, p["stroke"], sw=1.35))
    els.extend(curved_arrow(92, 79, 90, 92, 79, 92, sec["stroke"], sw=1.35))
    els.extend(curved_arrow(49, 92, 36, 90, 36, 79, ter["stroke"], sw=1.35))
    els.extend(curved_arrow(36, 49, 38, 36, 49, 36, gp["stroke"], sw=1.35))

    # Central iteration counter hub
    els.append(polygon(regular_polygon_pts(cx, cy, 8.0 + (v % 3), 6, rot_deg=rot0 + v * 7), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    return els


# --- 36. Biosafety Kill-Switch & Auxotrophic Biocontainment ---
def r36_biosafety_kill_switch(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("kill_shield", "auxotroph_gate")[v % 2])

    if mode == "auxotroph_gate":
        # Synthetic auxotrophy containment: Essential non-canonical nutrient (key) inside lab -> viable; outside lab -> cell lysis
        els.append(line(64, 20, 64, 108, stroke=gp["stroke"], sw=1.3, dash="4 2.5"))
        # Left (Bioreactor permissive zone): Intact cell + intracellular essential-gene plasmid + supplied synthetic nutrient hexagons
        els.append(polygon(capsule_pts(38, 68, 13, 10.5, rot_deg=90), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(38, 68, 5.2 + (v % 3) * 0.4, fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon(regular_polygon_pts(38, 32, 6.2, 6, rot_deg=v * 11), fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(38, 40, 38, 52, ter["stroke"], sw=1.2, head=2.8))
        # Containment lock badge on central boundary line
        els.append(circle(64, 68, 4.4, fill=gp["tint"], stroke=gp["stroke"], sw=1.15, role="detail"))
        # Right (Outside escape zone): Missing nutrient -> dashed ruptured cell envelope + lysis fragments
        els.append(dashed_ring(90, 68, 15.0, stroke=sec["stroke"], fill=sec["tint"], sw=1.35, dash="3.5 2.5"))
        els.append(path("M 82 60 L 98 76 M 98 60 L 82 76", fill="none", stroke=sec["stroke"], sw=1.55, role="contour"))
        frags = [(78, 44, 2.2), (102, 48, 2.4), (100, 90, 2.2), (79, 88, 2.0)]
        els.append(path(dots_path(frags), fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    else:
        # Biosafety containment shield enclosing a Toxin-Antitoxin dead-man kill-switch DNA circuit
        shield_d = "M 64 18 L 102 30 L 102 64 Q 102 94 64 109 Q 26 94 26 64 L 26 30 Z"
        els.append(path(shield_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Inner toxin-antitoxin circuit
        els.append(line(36, 56, 92, 56, stroke=gp["stroke"], sw=1.35, role="contour"))
        els.append(path(sbol_promoter_d(40, 56, 11, 8), fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(polygon(sbol_cds_pts(54, 56, 30, 10.5, 4.8), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # Survival ligand repressor blocking toxin (or absent -> trigger)
        els.append(polygon(regular_polygon_pts(44, 82, 7.5, 6, rot_deg=v * 12), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(curved_blunt(52, 80, 62, 72, 46, 62, ter["stroke"], sw=1.3))
        # Warning stop/containment triad badge bottom-right inside shield
        els.append(polygon(regular_polygon_pts(80, 80, 7.2, 3, rot_deg=-90), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(circle(80, 82, 1.8, fill=sec["stroke"], stroke="none"))
    return els


# --- 37. Engineered Probiotic Gut-Colonization Therapeutic Microbe ---
def r37_engineered_probiotic_gut(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    villi_d = "M 18 106 L 18 82 Q 30 62 42 82 Q 54 102 64 82 Q 74 62 86 82 Q 98 102 110 82 L 110 106 Z"
    els.append(path(villi_d, fill=ter["tint"], stroke=ter["stroke"], sw=1.45, role="contour"))
    els.append(circle(30, 92, 4.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    els.append(circle(64, 94, 4.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    els.append(circle(98, 92, 4.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    tilt = -9.0 + v_col * 4.5
    py_c = 38.0 + v_row * 1.8
    els.append(polygon(capsule_pts(64, py_c, 21, 13, rot_deg=tilt), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(54, py_c, 5.6 + (v_col % 3) * 0.5, fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(polygon(sbol_cds_pts(64, py_c, 14.0 + (v_row % 3) * 1.2, 7.5, 3.5), fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))

    els.extend(arrow_seg(36, 70, 44, py_c + 12.0, ter["stroke"], sw=1.25, head=3.2, dash="2.5 1.8"))
    els.extend(arrow_seg(82, py_c + 12.0, 88, 72, sec["stroke"], sw=1.35, head=3.4))
    n_dr = 4 + (v_row % 4)
    drugs = [(72 + (k % 3) * 10.0 + v_col * 0.6, 60 + (k // 3) * 9.0, 2.3) for k in range(n_dr)]
    els.append(path(dots_path(drugs), fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))
    return els


# --- 38. Microbial Fuel Cell (MFC) & Electroactive Biofilm Anode ---
def r38_microbial_fuel_cell_anode(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5

    els.append(rect(18, 44, 44, 62, rx=4.0, fill=p["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(rect(66, 44, 44, 62, rx=4.0, fill=sec["tint"], stroke=gp["stroke"], sw=1.4, role="contour"))
    els.append(rect(62, 50, 4.0, 50, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    py_i = 68.0 + v_row * 3.5
    els.extend(arrow_seg(54, py_i, 74, py_i, ter["stroke"], sw=1.25, head=3.0, dash="2.5 1.8"))

    els.append(rect(28, 52, 8, 46, rx=1.5, fill=gp["shade"], stroke=gp["stroke"], sw=1.3, role="contour"))
    n_bio = 3 + (v_col % 3)
    for k in range(n_bio):
        by = 57.0 + k * (34.0 / max(1, n_bio - 1))
        els.append(polygon(capsule_pts(44, by, 5.5, 3.2, rot_deg=(k - 1) * 10 + v_col * 5), fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(36, by, 39, by, stroke=ter["stroke"], sw=1.15, role="detail"))

    els.append(rect(92, 52, 8, 46, rx=1.5, fill=gp["base"], stroke=gp["stroke"], sw=1.3, role="contour"))
    n_cb = 3 + (v_row % 4)
    bubs = [(77 + (k % 2) * 8.0 + v_col * 0.6, 58 + k * (34.0 / max(1, n_cb - 1)), 2.2) for k in range(n_cb)]
    els.append(path(dots_path(bubs), fill=sec["base"], stroke=sec["stroke"], sw=0.9, role="detail"))

    els.append(path("M 32 52 L 32 24 L 54 24 M 74 24 L 96 24 L 96 52", fill="none", stroke=gp["stroke"], sw=1.45, role="contour"))
    els.append(path("M 54 24 L 57 18 L 61 30 L 65 18 L 69 30 L 72 18 L 74 24", fill="none", stroke=ter["stroke"], sw=1.45, role="contour"))
    els.extend(arrow_seg(38, 24, 50, 24, ter["stroke"], sw=1.25, head=3.0))
    return els


# --- 39. Bioplastic PHA / PHB Granule Accumulation Inside Engineered Bacteria ---
def r39_pha_bioplastic_granules(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    v_col, v_row = v % 5, v // 5
    tilt = -14.0 + v_col * 7.0
    ang = math.radians(tilt)
    ca, sa = math.cos(ang), math.sin(ang)

    els.append(polygon(capsule_pts(64, 64, 28, 20, rot_deg=tilt), fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(polygon(capsule_pts(64, 64, 24, 16, rot_deg=tilt), fill=gp["tint"], stroke=p["base"], sw=1.1, role="detail"))

    n_gran = 4 + (v_row % 4)
    g_scale = 0.88 + v_row * 0.04
    local_grans = [
        (-21, -2, 7.6 * g_scale),
        (-6, 5, 8.2 * g_scale),
        (9, -4, 7.8 * g_scale),
        (23, 2, 7.2 * g_scale),
        (-13, -9, 5.4 * g_scale),
        (16, 8, 5.2 * g_scale),
        (2, -10, 5.0 * g_scale),
    ]
    for idx in range(n_gran):
        lx, ly, lr = local_grans[idx]
        gx = clamp(64.0 + lx * ca - ly * sa, 22, 106)
        gy = clamp(64.0 + lx * sa + ly * ca, 22, 106)
        col = ter if idx % 2 == 0 else sec
        els.append(circle(gx, gy, lr, fill=col["tint"], stroke=col["stroke"], sw=1.35, role="contour"))
        els.append(circle(gx, gy, lr * 0.48, fill=col["base"], stroke="none"))

    els.extend(arrow_seg(20, 24, 38, 40, p["stroke"], sw=1.25, head=3.2))
    els.extend(arrow_seg(90, 88, 108, 104, ter["stroke"], sw=1.3, head=3.2))
    els.append(path(f"M 74 26 L 82 {fmt(21 + (v_col % 3))} L 90 26 L 98 {fmt(21 + (v_row % 3))} L 106 26", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    return els


# --- 40. Cell-Free Freeze-Dried Paper-Based Toehold Biosensor Diagnostics ---
def r40_cell_free_biosensor_paper(p: Dict[str, str], sec: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    gp = PALETTES["lab_graphite"]
    ter = third_palette(p, sec, v)
    mode = cfg.get("mode", ("paper_array", "toehold_switch")[v % 2])
    v_col, v_row = v % 5, v // 5

    if mode == "toehold_switch":
        els.append(line(18, 86, 110, 86, stroke=gp["stroke"], sw=1.4, role="contour"))
        hx = 44.0 + v_col * 2.2
        st_top = 44.0 + v_row * 2.2
        hp = (
            f"M 20 86 L {fmt(hx - 4.5)} 86 L {fmt(hx - 4.5)} {fmt(st_top)} "
            f"A 7.5 7.5 0 1 1 {fmt(hx + 4.5)} {fmt(st_top)} L {fmt(hx + 4.5)} 86 L 106 86"
        )
        els.append(path(hp, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(hx, st_top - 4.0, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(path(wavy_d(18, 30, hx - 8, st_top + 4.0, amp=2.0, waves=2.5), fill="none", stroke=ter["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(hx + 12, 56, hx + 30, 56, sec["stroke"], sw=1.3, head=3.4))
        els.append(polygon(sbol_cds_pts(hx + 22, 86, max(26.0, 106.0 - (hx + 22)), 11, 5.0), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        dr = 10.2 + (v_col % 4) * 0.7
        els.append(circle(94, 46, dr, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(94, 46, dr * 0.48, fill=ter["base"], stroke="none"))
    else:
        els.append(rect(20, 22, 88, 84, rx=5.0, fill=gp["tint"], stroke=gp["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 34, 6.0 + (v_row % 3) * 0.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 64 41 L 64 52 M 38 52 L 90 52 M 38 52 L 38 88 M 64 52 L 64 88 M 90 52 L 90 88", fill="none", stroke=gp["stroke"], sw=1.15, role="detail"))
        # 6 freeze-dried paper biosensor reaction discs with distinct positive bitmask per variant
        mask = (v + 1) * 5 % 63
        if mask == 0:
            mask = 21
        for r_i, sy in enumerate((64.0, 88.0)):
            for c_i, sx in enumerate((38.0, 64.0, 90.0)):
                bit_i = r_i * 3 + c_i
                hit = bool((mask >> bit_i) & 1)
                col = sec if hit else ter
                sr = 7.8 + (v_col % 3) * 0.35
                els.append(circle(sx, sy, sr, fill=col["base"] if hit else col["tint"], stroke=col["stroke"], sw=1.3, role="contour"))
                if hit:
                    els.append(circle(sx, sy, 3.2, fill=col["tint"], stroke="none"))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_sbol3_promoters_rbs": r01_sbol3_promoters_rbs,
    "02_sbol3_terminators_insulators": r02_sbol3_terminators_insulators,
    "03_toggle_switch_circuit": r03_toggle_switch_circuit,
    "04_repressilator_oscillator": r04_repressilator_oscillator,
    "05_quorum_sensing_ahl": r05_quorum_sensing_ahl,
    "06_transcriptional_logic_gates": r06_transcriptional_logic_gates,
    "07_dcas9_crispri_crispra": r07_dcas9_crispri_crispra,
    "08_recombinase_dna_memory": r08_recombinase_dna_memory,
    "09_optogenetic_light_promoters": r09_optogenetic_light_promoters,
    "10_bacterial_microcompartments": r10_bacterial_microcompartments,
    "11_synthetic_protocell_guv": r11_synthetic_protocell_guv,
    "12_engineered_yeast_secretory": r12_engineered_yeast_secretory,
    "13_cho_mab_golgi_factory": r13_cho_mab_golgi_factory,
    "14_ecoli_omv_chassis": r14_ecoli_omv_chassis,
    "15_bacillus_spore_secretor": r15_bacillus_spore_secretor,
    "16_pseudomonas_solvent_chassis": r16_pseudomonas_solvent_chassis,
    "17_cyanobacteria_photo_chassis": r17_cyanobacteria_photo_chassis,
    "18_methanotroph_acetogen_c1": r18_methanotroph_acetogen_c1,
    "19_modular_pks_nrps_assembly": r19_modular_pks_nrps_assembly,
    "20_orthogonal_aars_ncaa": r20_orthogonal_aars_ncaa,
    "21_pace_directed_evolution": r21_pace_directed_evolution,
    "22_microdroplet_fads_screening": r22_microdroplet_fads_screening,
    "23_metabolic_fba_flux_network": r23_metabolic_fba_flux_network,
    "24_cofactor_redox_balancing": r24_cofactor_redox_balancing,
    "25_dynamic_biosensor_valve": r25_dynamic_biosensor_valve,
    "26_stirred_tank_bioreactor": r26_stirred_tank_bioreactor,
    "27_airlift_tubular_photobioreactor": r27_airlift_tubular_photobioreactor,
    "28_wave_rocking_bioreactor": r28_wave_rocking_bioreactor,
    "29_continuous_perfusion_atf": r29_continuous_perfusion_atf,
    "30_tff_ufdf_cassette": r30_tff_ufdf_cassette,
    "31_protein_a_fplc_skid": r31_protein_a_fplc_skid,
    "32_iex_hic_polishing_columns": r32_iex_hic_polishing_columns,
    "33_depth_viral_nanofiltration": r33_depth_viral_nanofiltration,
    "34_spray_dryer_lyophilizer_vial": r34_spray_dryer_lyophilizer_vial,
    "35_dbtl_biofoundry_cycle": r35_dbtl_biofoundry_cycle,
    "36_biosafety_kill_switch": r36_biosafety_kill_switch,
    "37_engineered_probiotic_gut": r37_engineered_probiotic_gut,
    "38_microbial_fuel_cell_anode": r38_microbial_fuel_cell_anode,
    "39_pha_bioplastic_granules": r39_pha_bioplastic_granules,
    "40_cell_free_biosensor_paper": r40_cell_free_biosensor_paper,
}


# ===========================================================================
# 1,000 CURATED DOMAIN SPECIFICATIONS (40 ARCHETYPES x 25 CONCEPTS)
# Tuple format per archetype: (archetype_key, default_category, default_ontology, entries)
# Entry format: (slug, title, palette, tags, cfg_overrides)
# ===========================================================================

CATALOG_SPECS: List[Tuple[str, str, List[str], List[Tuple[str, str, str, List[str], Dict[str, Any]]]]] = [
    (
        "01_sbol3_promoters_rbs",
        "dna-rna-crispr",
        ["SBOL3", "SO:0000167", "SO:0000139"],
        [
            ("sbol3_constitutive_promoter_strong", "SBOL3 Strong Constitutive Promoter Operon", "slate_blue", ["sbol3", "promoter", "constitutive", "operon"], {"mode": "operon"}),
            ("sbol3_constitutive_promoter_medium", "SBOL3 Medium-Strength Constitutive Promoter", "sage_teal", ["sbol3", "promoter", "library", "expression"], {"mode": "operon"}),
            ("sbol3_constitutive_promoter_weak", "SBOL3 Weak Constitutive Promoter Variant", "lab_graphite", ["sbol3", "promoter", "weak", "tuning"], {"mode": "operon"}),
            ("sbol3_t7_polymerase_promoter", "Bacteriophage T7 RNA Polymerase Promoter", "slate_blue", ["t7", "promoter", "rnap", "overexpression"], {"mode": "operon"}),
            ("sbol3_sigma70_anderson_promoter", "Bacterial Sigma-70 Promoter Library Cassette", "dusty_plum", ["sigma70", "promoter", "ecoli", "sbol3"], {"mode": "operon"}),
            ("sbol3_lac_iptg_inducible_promoter", "IPTG-Inducible LacO Promoter Circuit", "slate_blue", ["lac", "iptg", "inducible", "operator"], {"mode": "inducible"}),
            ("sbol3_tet_atc_inducible_promoter", "Anhydrotetracycline-Inducible TetR Promoter", "terracotta", ["tetr", "atc", "inducible", "promoter"], {"mode": "inducible"}),
            ("sbol3_arabad_arabinose_promoter", "Arabinose-Inducible AraBAD Promoter Module", "muted_ochre", ["arabad", "arac", "arabinose", "inducible"], {"mode": "inducible"}),
            ("sbol3_rhabad_rhamnose_promoter", "Rhamnose-Inducible RhaBAD Tunable Promoter", "sage_teal", ["rhamnose", "rhabad", "titratable", "promoter"], {"mode": "inducible"}),
            ("sbol3_cumate_cymr_inducible_promoter", "Cumate-Inducible CymR Operator Promoter", "dusty_plum", ["cumate", "cymr", "inducible", "tight"], {"mode": "inducible"}),
            ("sbol3_vanillic_acid_vanr_promoter", "Vanillic Acid-Inducible VanR Promoter", "muted_ochre", ["vanr", "vanillate", "inducible", "sensor"], {"mode": "inducible"}),
            ("sbol3_salicylate_nahr_promoter", "Salicylate-Inducible NahR Promoter Cassette", "terracotta", ["nahr", "salicylate", "inducible", "sbol3"], {"mode": "inducible"}),
            ("sbol3_bicistronic_dual_cds_operon", "SBOL3 Bicistronic Dual-CDS Synthetic Operon", "slate_blue", ["bicistronic", "operon", "cds", "polycistronic"], {"mode": "bicistronic"}),
            ("sbol3_bicistronic_design_bcd_junction", "Bicistronic Design (BCD) Translational Coupling", "sage_teal", ["bcd", "ribosome", "coupling", "operon"], {"mode": "bicistronic"}),
            ("sbol3_metabolic_pathway_operon", "Multi-Enzyme Metabolic Pathway Operon", "muted_ochre", ["operon", "pathway", "enzyme", "cds"], {"mode": "bicistronic"}),
            ("sbol3_reporter_fusion_operon", "Transcriptional Reporter Fusion Operon", "dusty_plum", ["reporter", "operon", "fluorescence", "cds"], {"mode": "bicistronic"}),
            ("sbol3_chaperone_coexpression_operon", "Chaperone Co-Expression Bicistronic Operon", "slate_blue", ["chaperone", "folding", "coexpression", "operon"], {"mode": "bicistronic"}),
            ("sbol3_bidirectional_divergent_operon", "Divergent Dual-Gene Expression Cassette", "terracotta", ["divergent", "operon", "cds", "sbol3"], {"mode": "bicistronic"}),
            ("sbol3_rbs_shine_dalgarno_hairpin", "Ribosome Binding Site (RBS) Hairpin Structure", "terracotta", ["rbs", "shine-dalgarno", "hairpin", "translation"], {"mode": "rbs_hairpin"}),
            ("sbol3_rbs_thermodynamic_calculator", "Thermodynamic RBS Translation Initiation Tuning", "slate_blue", ["rbs", "translation", "initiation", "mrna"], {"mode": "rbs_hairpin"}),
            ("sbol3_rbs_kozak_eukaryotic_motif", "Eukaryotic Kozak Translation Initiation Motif", "dusty_plum", ["kozak", "rbs", "translation", "eukaryotic"], {"mode": "rbs_hairpin"}),
            ("sbol3_rbs_ribosome_occlusion_stem", "Secondary-Structure Occluded RBS Stem-Loop", "muted_ochre", ["rbs", "occlusion", "stem-loop", "mrna"], {"mode": "rbs_hairpin"}),
            ("sbol3_rbs_anti_sd_unfolding", "Anti-Shine-Dalgarno RBS Unfolding Switch", "sage_teal", ["rbs", "hairpin", "switch", "ribosome"], {"mode": "rbs_hairpin"}),
            ("sbol3_rbs_strong_initiation_rate", "High-TIR Ribosome Binding Site Architecture", "terracotta", ["rbs", "tir", "high-expression", "ribosome"], {"mode": "rbs_hairpin"}),
            ("sbol3_promoter_rbs_combinatorial_lib", "Combinatorial Promoter-RBS Expression Library", "sage_teal", ["library", "promoter", "rbs", "screening"], {"mode": "operon"}),
        ],
    ),
    (
        "02_sbol3_terminators_insulators",
        "dna-rna-crispr",
        ["SBOL3", "SO:0000141", "SO:0000374"],
        [
            ("sbol3_riboj_self_cleaving_insulator", "RiboJ Self-Cleaving Ribozyme Genetic Insulator", "sage_teal", ["riboj", "ribozyme", "insulator", "sbol3"], {"mode": "ribozyme"}),
            ("sbol3_hammerhead_ribozyme_cleavage", "Hammerhead Ribozyme 5-Prime UTR Cleavage", "terracotta", ["hammerhead", "ribozyme", "utr", "cleavage"], {"mode": "ribozyme"}),
            ("sbol3_hdv_ribozyme_3prime_processing", "HDV Ribozyme 3-Prime Transcript Processing", "dusty_plum", ["hdv", "ribozyme", "rna", "processing"], {"mode": "ribozyme"}),
            ("sbol3_twister_ribozyme_insulator", "Twister Ribozyme Standardized UTR Insulator", "slate_blue", ["twister", "ribozyme", "insulator", "rna"], {"mode": "ribozyme"}),
            ("sbol3_sarj_plmj_ribozyme_suite", "Orthogonal Ribozyme Insulator Suite (SarJ/PlmJ)", "muted_ochre", ["ribozyme", "orthogonal", "insulator", "sbol3"], {"mode": "ribozyme"}),
            ("sbol3_self_cleaving_sgrna_processing", "Ribozyme-Flanked Multiplex sgRNA Processing", "sage_teal", ["ribozyme", "sgrna", "multiplex", "cleavage"], {"mode": "ribozyme"}),
            ("sbol3_intrinsic_rho_indep_terminator", "Rho-Independent Intrinsic Stem-Loop Terminator", "slate_blue", ["terminator", "intrinsic", "stem-loop", "sbol3"], {"mode": "terminator"}),
            ("sbol3_double_terminator_b0015", "Tandem Double Transcriptional Terminator", "terracotta", ["double-terminator", "tandem", "sbol3", "transcription"], {"mode": "terminator"}),
            ("sbol3_bidirectional_terminator_pair", "Bidirectional Convergent Transcriptional Terminator", "dusty_plum", ["bidirectional", "terminator", "convergent", "rnap"], {"mode": "terminator"}),
            ("sbol3_t7_phage_terminator_hairpin", "T7 Bacteriophage Intrinsic Terminator Hairpin", "sage_teal", ["t7", "terminator", "hairpin", "poly-u"], {"mode": "terminator"}),
            ("sbol3_synthetic_high_efficiency_term", "High-Efficiency Synthetic GC-Stem Terminator", "muted_ochre", ["terminator", "efficiency", "readthrough", "sbol3"], {"mode": "terminator"}),
            ("sbol3_yeast_cyc1_adh1_terminator", "Yeast Polyadenylation Transcriptional Terminator", "slate_blue", ["yeast", "terminator", "polyadenylation", "mrna"], {"mode": "terminator"}),
            ("sbol3_polyu_tract_rnap_dissociation", "Poly-U Tract RNA Polymerase Dissociation", "terracotta", ["poly-u", "rnap", "dissociation", "terminator"], {"mode": "terminator"}),
            ("sbol3_transcriptional_insulator_flank", "Flanking Transcriptional Read-Through Insulator", "muted_ochre", ["insulator", "readthrough", "isolation", "sbol3"], {"mode": "insulator"}),
            ("sbol3_chromatin_barrier_insulator", "Eukaryotic Chromatin Boundary Insulator Element", "dusty_plum", ["chromatin", "boundary", "insulator", "epigenetics"], {"mode": "insulator"}),
            ("sbol3_up_element_promoter_insulator", "Upstream Context-Buffering Promoter Insulator", "slate_blue", ["context", "insulator", "promoter", "orthogonality"], {"mode": "insulator"}),
            ("sbol3_orthogonal_spacer_insulator", "Neutral DNA Spacer Circuit Insulator", "lab_graphite", ["spacer", "insulator", "circuit", "modularity"], {"mode": "insulator"}),
            ("sbol3_bidirectional_shield_cassette", "Bidirectionally Insulated Expression Cassette", "sage_teal", ["cassette", "insulator", "shield", "sbol3"], {"mode": "insulator"}),
            ("sbol3_plasmid_backbone_insulator", "Plasmid Backbone Transcription Isolation Barrier", "terracotta", ["plasmid", "insulator", "backbone", "sbol3"], {"mode": "insulator"}),
            ("sbol3_theophylline_aptazyme_switch", "Theophylline-Responsive Aptazyme RNA Switch", "terracotta", ["aptazyme", "theophylline", "riboswitch", "rna"], {"mode": "aptazyme"}),
            ("sbol3_tpp_riboswitch_attenuator", "Thiamine Pyrophosphate (TPP) Riboswitch", "muted_ochre", ["riboswitch", "tpp", "aptamer", "attenuator"], {"mode": "aptazyme"}),
            ("sbol3_fluoride_riboswitch_sensor", "Fluoride-Sensing Transcriptional Riboswitch", "sage_teal", ["riboswitch", "fluoride", "biosensor", "rna"], {"mode": "aptazyme"}),
            ("sbol3_purine_aptamer_translation_gate", "Purine-Binding Aptamer Translational Gate", "slate_blue", ["aptamer", "purine", "riboswitch", "translation"], {"mode": "aptazyme"}),
            ("sbol3_tetracycline_aptazyme_off_switch", "Tetracycline-Inducible Aptazyme OFF-Switch", "dusty_plum", ["aptazyme", "tetracycline", "off-switch", "rna"], {"mode": "aptazyme"}),
            ("sbol3_synthetic_allosteric_ribozyme", "Allosteric Ligand-Gated Synthetic Ribozyme", "terracotta", ["allosteric", "ribozyme", "ligand", "switch"], {"mode": "aptazyme"}),
        ],
    ),
    (
        "03_toggle_switch_circuit",
        "signaling-arrows",
        ["SBO:0000169", "GO:0006355", "SBOL3"],
        [
            ("toggle_switch_gardner_laci_tetr", "Bistable LacI-TetR Genetic Toggle Switch", "slate_blue", ["toggle-switch", "bistable", "laci", "tetr"], {"mode": "mutual_repression"}),
            ("toggle_switch_state_high_a", "Genetic Toggle Switch Locked in State A", "sage_teal", ["toggle-switch", "state-a", "memory", "circuit"], {"mode": "mutual_repression"}),
            ("toggle_switch_state_high_b", "Genetic Toggle Switch Locked in State B", "terracotta", ["toggle-switch", "state-b", "memory", "circuit"], {"mode": "mutual_repression"}),
            ("toggle_switch_lambda_ci_cro", "Phage Lambda cI-Cro Mutual Repression Switch", "dusty_plum", ["lambda", "ci-cro", "bistable", "lysis-lysogeny"], {"mode": "mutual_repression"}),
            ("toggle_switch_crispri_mutual_block", "CRISPRi dCas9 Mutual-Repression Toggle Switch", "slate_blue", ["crispri", "toggle-switch", "dcas9", "repression"], {"mode": "mutual_repression"}),
            ("toggle_switch_thermal_inducible", "Temperature-Triggered Genetic Toggle Switch", "terracotta", ["thermal", "toggle-switch", "ci857", "bistable"], {"mode": "mutual_repression"}),
            ("toggle_switch_uv_dna_damage_latch", "SOS DNA-Damage Memory Toggle Latch", "muted_ochre", ["sos", "dna-damage", "toggle-switch", "memory"], {"mode": "mutual_repression"}),
            ("toggle_switch_metabolite_latch", "Metabolite-Triggered Growth-Production Toggle", "sage_teal", ["metabolic", "toggle-switch", "two-stage", "fermentation"], {"mode": "mutual_repression"}),
            ("toggle_switch_yeast_epigenetic_latch", "Eukaryotic Yeast Bistable Toggle Circuit", "dusty_plum", ["yeast", "toggle-switch", "epigenetic", "bistable"], {"mode": "mutual_repression"}),
            ("toggle_switch_nullcline_phase_plane", "Bistable Toggle Switch Nullcline Phase Plane", "slate_blue", ["nullcline", "phase-plane", "bistable", "dynamical"], {"mode": "phase_plane"}),
            ("toggle_switch_saddle_separatrix", "Bistable Separatrix and Saddle Fixed Point", "terracotta", ["separatrix", "saddle", "fixed-point", "bistable"], {"mode": "phase_plane"}),
            ("toggle_switch_hill_cooperativity", "High-Hill-Cooperativity Nullcline Intersections", "sage_teal", ["hill-function", "cooperativity", "nullcline", "toggle"], {"mode": "phase_plane"}),
            ("toggle_switch_hysteresis_basin", "Bistable Basin of Attraction Phase Portrait", "dusty_plum", ["hysteresis", "basin", "attractor", "phase-plane"], {"mode": "phase_plane"}),
            ("toggle_switch_stochastic_transition", "Stochastic Noise-Induced State Transition Path", "muted_ochre", ["stochastic", "noise", "transition", "toggle-switch"], {"mode": "phase_plane"}),
            ("toggle_switch_asymmetric_nullclines", "Asymmetric Promoter-Strength Toggle Nullclines", "slate_blue", ["asymmetric", "nullcline", "bifurcation", "toggle"], {"mode": "phase_plane"}),
            ("toggle_switch_inducer_pulse_trajectory", "Inducer-Pulse Switching Phase Trajectory", "terracotta", ["pulse", "switching", "trajectory", "phase-plane"], {"mode": "phase_plane"}),
            ("toggle_switch_saddle_node_bifurcation", "Saddle-Node Bifurcation Stability Portrait", "lab_graphite", ["bifurcation", "saddle-node", "stability", "bistable"], {"mode": "phase_plane"}),
            ("toggle_switch_double_well_state_left", "Bistable Double-Well Epigenetic Landscape (Left)", "slate_blue", ["double-well", "potential", "attractor", "landscape"], {"mode": "double_well"}),
            ("toggle_switch_double_well_state_right", "Bistable Double-Well Epigenetic Landscape (Right)", "terracotta", ["double-well", "potential", "switching", "landscape"], {"mode": "double_well"}),
            ("toggle_switch_barrier_crossing_pulse", "Transient Pulse Energy-Barrier Crossing", "muted_ochre", ["barrier", "pulse", "activation", "bistable"], {"mode": "double_well"}),
            ("toggle_switch_tilted_asymmetric_well", "Biased Asymmetric Double-Well Stability", "sage_teal", ["asymmetric", "double-well", "bias", "bistable"], {"mode": "double_well"}),
            ("toggle_switch_deep_memory_retention", "High-Barrier Long-Term Cellular Memory Well", "dusty_plum", ["memory", "stability", "epigenetic", "well"], {"mode": "double_well"}),
            ("toggle_switch_mammalian_bistable_well", "Mammalian Synthetic Bistable Fate Switch", "slate_blue", ["mammalian", "cell-fate", "bistable", "toggle"], {"mode": "double_well"}),
            ("toggle_switch_protease_degron_fast", "Degron-Accelerated Rapid Toggle Landscape", "terracotta", ["degron", "proteolysis", "fast-switch", "toggle"], {"mode": "double_well"}),
            ("toggle_switch_two_stage_ferment_well", "Growth-to-Production Bioprocess Toggle Well", "sage_teal", ["two-stage", "bioprocess", "toggle", "yield"], {"mode": "double_well"}),
        ],
    ),
    (
        "04_repressilator_oscillator",
        "signaling-arrows",
        ["SBO:0000169", "GO:0048511", "SBOL3"],
        [
            ("repressilator_3gene_ring_oscillator", "Canonical 3-Gene Repressilator Ring Oscillator", "slate_blue", ["repressilator", "oscillator", "3-gene", "clock"], {"mode": "ring_wave"}),
            ("repressilator_laci_tetr_ci_clock", "LacI-TetR-cI Synthetic Genetic Clock", "sage_teal", ["laci", "tetr", "repressilator", "oscillation"], {"mode": "ring_wave"}),
            ("repressilator_sustained_limit_cycle", "Sustained Limit-Cycle Genetic Oscillation", "terracotta", ["limit-cycle", "oscillator", "periodic", "synbio"], {"mode": "ring_wave"}),
            ("repressilator_low_noise_sponge", "Titration-Sponge Synchronized Repressilator", "dusty_plum", ["sponge", "precision", "repressilator", "phase"], {"mode": "ring_wave"}),
            ("repressilator_damped_ring_dynamics", "Damped 3-Node Negative Feedback Oscillation", "muted_ochre", ["damped", "negative-feedback", "oscillator", "ring"], {"mode": "ring_wave"}),
            ("repressilator_crispri_ring_oscillator", "CRISPRi 3-sgRNA Ring Genetic Oscillator", "slate_blue", ["crispri", "oscillator", "sgrna", "repressilator"], {"mode": "ring_wave"}),
            ("repressilator_cell_free_txtl_clock", "Cell-Free TX-TL Synthetic Repressilator Clock", "sage_teal", ["cell-free", "txtl", "repressilator", "clock"], {"mode": "ring_wave"}),
            ("repressilator_proteolysis_tuned_period", "ClpXP Proteolysis-Tuned Oscillator Period", "terracotta", ["clpxp", "degradation", "period", "oscillator"], {"mode": "ring_wave"}),
            ("repressilator_ultradian_synthetic_wave", "Ultradian Multi-Phase Synthetic Gene Wave", "dusty_plum", ["ultradian", "phase-shift", "waveform", "oscillator"], {"mode": "ring_wave"}),
            ("repressilator_circular_plasmid_ring", "Circular Repressilator Plasmid Architecture", "slate_blue", ["plasmid", "repressilator", "ring", "topology"], {"mode": "ring_plasmid"}),
            ("repressilator_3node_plasmid_cassette", "Tri-Cassette Cyclic Repression Plasmid", "sage_teal", ["tri-cassette", "plasmid", "repression", "cycle"], {"mode": "ring_plasmid"}),
            ("repressilator_5node_extended_ring", "Odd-Numbered Cyclic Repression Ring Plasmid", "terracotta", ["odd-ring", "cyclic", "oscillator", "plasmid"], {"mode": "ring_plasmid"}),
            ("repressilator_low_copy_plasmid_clock", "Low-Copy pSC101 Repressilator Clock Plasmid", "muted_ochre", ["low-copy", "plasmid", "clock", "repressilator"], {"mode": "ring_plasmid"}),
            ("repressilator_chromosomal_ring_circuit", "Chromosomally Integrated Repressilator Ring", "dusty_plum", ["chromosomal", "integrated", "repressilator", "ring"], {"mode": "ring_plasmid"}),
            ("repressilator_reporter_coupled_plasmid", "Fluorescent Reporter-Coupled Repressilator Ring", "slate_blue", ["reporter", "gfp", "repressilator", "plasmid"], {"mode": "ring_plasmid"}),
            ("repressilator_orthogonal_ring_module", "Orthogonal Transcriptional Repressor Ring", "sage_teal", ["orthogonal", "repressor", "ring", "oscillator"], {"mode": "ring_plasmid"}),
            ("repressilator_entrainable_plasmid_clock", "Externally Entrainable Genetic Clock Ring", "terracotta", ["entrainment", "clock", "plasmid", "oscillator"], {"mode": "ring_plasmid"}),
            ("oscillator_dual_feedback_tunable", "Dual-Feedback Activator-Repressor Tunable Clock", "slate_blue", ["dual-feedback", "activator-repressor", "oscillator", "tunable"], {"mode": "dual_feedback"}),
            ("oscillator_goodwin_delayed_feedback", "Goodwin Delayed Negative-Feedback Oscillator", "terracotta", ["goodwin", "delay", "negative-feedback", "oscillator"], {"mode": "dual_feedback"}),
            ("oscillator_arac_laci_pulse_train", "AraC-LacI Synchronized Pulse-Train Clock", "muted_ochre", ["arac", "laci", "pulse-train", "oscillator"], {"mode": "dual_feedback"}),
            ("oscillator_quorum_synchronized_clock", "Quorum-Coupled Population Synchronized Clock", "sage_teal", ["quorum", "synchronized", "population", "oscillator"], {"mode": "dual_feedback"}),
            ("oscillator_mammalian_synthetic_clock", "Mammalian Dual-Feedback Synthetic Oscillator", "dusty_plum", ["mammalian", "synthetic-clock", "oscillator", "feedback"], {"mode": "dual_feedback"}),
            ("oscillator_temperature_compensated", "Temperature-Compensated Genetic Clock Circuit", "slate_blue", ["temperature", "compensated", "circadian", "clock"], {"mode": "dual_feedback"}),
            ("oscillator_metabolic_glycolytic_clock", "Metabolic-Transcriptional Coupled Oscillator", "muted_ochre", ["metabolic", "oscillator", "pulse", "feedback"], {"mode": "dual_feedback"}),
            ("oscillator_drug_delivery_pulsatile", "Pulsatile Therapeutic Release Genetic Clock", "terracotta", ["pulsatile", "therapeutic", "oscillator", "release"], {"mode": "dual_feedback"}),
        ],
    ),
    (
        "05_quorum_sensing_ahl",
        "viruses-microbes",
        ["GO:0009372", "CHEBI:55474", "SBOL3"],
        [
            ("quorum_sensing_luxi_luxr_sender_recv", "LuxI/LuxR AHL Sender-Receiver Cell Signaling", "sage_teal", ["quorum-sensing", "luxi", "luxr", "ahl"], {"mode": "sender_receiver"}),
            ("quorum_sensing_lasi_lasr_3oc12_hsl", "LasI/LasR 3OC12-HSL Quorum Signaling Pair", "slate_blue", ["lasi", "lasr", "ahl", "quorum-sensing"], {"mode": "sender_receiver"}),
            ("quorum_sensing_rhli_rhlr_c4_hsl", "RhlI/RhlR C4-HSL Short-Chain AHL Circuit", "terracotta", ["rhli", "rhlr", "c4-hsl", "autoinducer"], {"mode": "sender_receiver"}),
            ("quorum_sensing_cin_3ohc14_hsl_pair", "CinI/CinR Long-Chain AHL Orthogonal Signaling", "dusty_plum", ["cini", "cinr", "orthogonal", "ahl"], {"mode": "sender_receiver"}),
            ("quorum_sensing_rpa_pcoumaroyl_hsl", "RpaI/RpaR p-Coumaroyl-HSL Plant-Microbe Signal", "muted_ochre", ["rpai", "rpar", "hsl", "quorum-sensing"], {"mode": "sender_receiver"}),
            ("quorum_sensing_trai_trar_3oc8_hsl", "TraI/TraR 3OC8-HSL Intercellular Relay", "sage_teal", ["trai", "trar", "ahl", "intercellular"], {"mode": "sender_receiver"}),
            ("quorum_sensing_ai2_interspecies_relay", "AI-2 Furanosyl Borate Interspecies Signaling", "slate_blue", ["ai-2", "luxs", "interspecies", "quorum"], {"mode": "sender_receiver"}),
            ("quorum_sensing_agr_peptide_aip", "Gram-Positive Agr Autoinducing Peptide Signaling", "terracotta", ["agr", "aip", "peptide", "quorum-sensing"], {"mode": "sender_receiver"}),
            ("quorum_sensing_quenching_lactonase", "Quorum-Quenching AHL Lactonase Degradation", "lab_graphite", ["quorum-quenching", "lactonase", "aiiA", "ahl"], {"mode": "sender_receiver"}),
            ("quorum_sensing_density_threshold_gate", "Cell-Density Threshold Quorum Activation Gate", "sage_teal", ["density", "threshold", "quorum", "autoinducer"], {"mode": "density_threshold"}),
            ("quorum_sensing_autoinduction_curve", "Autonomous High-Density Autoinduction Curve", "slate_blue", ["autoinduction", "bioprocess", "density", "quorum"], {"mode": "density_threshold"}),
            ("quorum_sensing_growth_decoupled_switch", "Inducer-Free Quorum-Triggered Pathway Switch", "muted_ochre", ["inducer-free", "quorum", "pathway", "fermentation"], {"mode": "density_threshold"}),
            ("quorum_sensing_population_control_lysis", "Quorum-Triggered Population-Control Lysis Circuit", "terracotta", ["population-control", "lysis", "quorum", "homeostasis"], {"mode": "density_threshold"}),
            ("quorum_sensing_bullseye_morphogen", "Diffusive AHL Morphogen Band-Pass Patterning", "dusty_plum", ["morphogen", "gradient", "band-pass", "quorum"], {"mode": "density_threshold"}),
            ("quorum_sensing_hill_threshold_tuning", "RBS-Tuned Quorum Sensing Activation Threshold", "sage_teal", ["threshold", "tuning", "quorum", "sigmoidal"], {"mode": "density_threshold"}),
            ("quorum_sensing_high_cell_density_prod", "High-Cell-Density Autoinduced Protein Synthesis", "slate_blue", ["high-density", "autoinduction", "protein", "quorum"], {"mode": "density_threshold"}),
            ("quorum_sensing_colony_wave_front", "Propagating Quorum Activation Wave Front", "terracotta", ["wave-front", "colony", "diffusion", "quorum"], {"mode": "density_threshold"}),
            ("quorum_sensing_consortium_3strain", "Three-Strain Synthetic Microbial Consortium", "sage_teal", ["consortium", "co-culture", "quorum", "division-of-labor"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_orthogonal_crosstalk", "Bidirectional Orthogonal AHL Cross-Talk Network", "slate_blue", ["orthogonal", "crosstalk", "consortium", "ahl"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_predator_prey_coculture", "Synthetic Predator-Prey Quorum Co-Culture", "terracotta", ["predator-prey", "coculture", "quorum", "ecology"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_synchronized_lysis_cycle", "Synchronized Lysis-Release Therapeutic Consortium", "dusty_plum", ["synchronized-lysis", "therapeutic", "quorum", "cycle"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_biofilm_matrix_coord", "Quorum-Coordinated Engineered Biofilm Matrix", "muted_ochre", ["biofilm", "eps", "quorum", "coordination"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_yeast_pheromone_consort", "Yeast Alpha-Factor Pheromone Consortium Relay", "dusty_plum", ["yeast", "pheromone", "consortium", "signaling"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_syntrophic_crossfeed", "Syntrophic Cross-Feeding Quorum Consortium", "sage_teal", ["syntrophy", "cross-feeding", "consortium", "metabolic"], {"mode": "biofilm_sync"}),
            ("quorum_sensing_spatial_turing_spots", "Quorum-Driven Spatial Self-Patterning Colonies", "slate_blue", ["turing", "patterning", "quorum", "colonies"], {"mode": "biofilm_sync"}),
        ],
    ),
    (
        "06_transcriptional_logic_gates",
        "signaling-arrows",
        ["SBOL3", "GO:0006355", "SBO:0000168"],
        [
            ("logic_gate_transcriptional_and", "Transcriptional AND Genetic Logic Gate", "slate_blue", ["and-gate", "logic-gate", "genetic-circuit", "sbol3"], {"gate": "AND"}),
            ("logic_gate_split_t7_and", "Split-T7 RNA Polymerase Genetic AND Gate", "sage_teal", ["split-t7", "and-gate", "coincidence", "circuit"], {"gate": "AND"}),
            ("logic_gate_hrpr_hrps_enhancer_and", "HrpR/HrpS Sigma-54 Enhancer AND Gate", "muted_ochre", ["hrpr", "hrps", "and-gate", "sigma54"], {"gate": "AND"}),
            ("logic_gate_split_intein_and", "Split-Intein Protein Trans-Splicing AND Gate", "dusty_plum", ["intein", "and-gate", "splicing", "logic"], {"gate": "AND"}),
            ("logic_gate_tumor_microenv_and", "Dual-Biomarker Tumor-Targeting AND Gate", "terracotta", ["biomarker", "and-gate", "therapeutic", "logic"], {"gate": "AND"}),
            ("logic_gate_transcriptional_or", "Transcriptional OR Genetic Logic Gate", "sage_teal", ["or-gate", "logic-gate", "tandem-promoter", "circuit"], {"gate": "OR"}),
            ("logic_gate_tandem_promoter_or", "Tandem Dual-Promoter Genetic OR Gate", "slate_blue", ["tandem", "or-gate", "promoter", "sbol3"], {"gate": "OR"}),
            ("logic_gate_riboswitch_dual_or", "Dual-Input Riboswitch Genetic OR Gate", "muted_ochre", ["riboswitch", "or-gate", "rna-logic", "circuit"], {"gate": "OR"}),
            ("logic_gate_multisensor_alarm_or", "Multi-Stress Biosensor Alarm OR Gate", "terracotta", ["biosensor", "or-gate", "stress", "logic"], {"gate": "OR"}),
            ("logic_gate_transcriptional_nand", "Transcriptional NAND Universal Logic Gate", "terracotta", ["nand-gate", "universal", "logic-gate", "repression"], {"gate": "NAND"}),
            ("logic_gate_crispri_nand_circuit", "CRISPRi dCas9 Genetic NAND Gate", "dusty_plum", ["crispri", "nand-gate", "dcas9", "circuit"], {"gate": "NAND"}),
            ("logic_gate_hybrid_operator_nand", "Hybrid Operator Combinatorial NAND Gate", "slate_blue", ["operator", "nand-gate", "repressor", "logic"], {"gate": "NAND"}),
            ("logic_gate_safety_interlock_nand", "Biocontainment Safety Interlock NAND Gate", "muted_ochre", ["interlock", "nand-gate", "safety", "circuit"], {"gate": "NAND"}),
            ("logic_gate_transcriptional_nor", "Transcriptional NOR Universal Logic Gate", "dusty_plum", ["nor-gate", "universal", "cello", "logic-gate"], {"gate": "NOR"}),
            ("logic_gate_layered_nor_inverter", "Layered Repressor NOR Genetic Gate (Cello)", "slate_blue", ["nor-gate", "layered", "repressor", "automation"], {"gate": "NOR"}),
            ("logic_gate_tet_family_nor_module", "TetR-Family Orthogonal Genetic NOR Gate", "sage_teal", ["tetr-family", "nor-gate", "orthogonal", "circuit"], {"gate": "NOR"}),
            ("logic_gate_crispri_nor_cascade", "Multi-Input CRISPRi Genetic NOR Gate", "terracotta", ["crispri", "nor-gate", "cascade", "sgrna"], {"gate": "NOR"}),
            ("logic_gate_transcriptional_xor", "Transcriptional XOR Genetic Logic Gate", "muted_ochre", ["xor-gate", "logic-gate", "exclusive-or", "circuit"], {"gate": "XOR"}),
            ("logic_gate_recombinase_xor_memory", "Recombinase-Encoded Genetic XOR Gate", "dusty_plum", ["recombinase", "xor-gate", "memory", "logic"], {"gate": "XOR"}),
            ("logic_gate_consortium_distributed_xor", "Distributed Multi-Strain Cellular XOR Gate", "sage_teal", ["consortium", "xor-gate", "distributed", "computing"], {"gate": "XOR"}),
            ("logic_gate_half_adder_xor_stage", "Cellular Binary Half-Adder XOR Stage", "slate_blue", ["half-adder", "xor-gate", "biocomputing", "logic"], {"gate": "XOR"}),
            ("logic_gate_transcriptional_not_inverter", "Transcriptional NOT Genetic Inverter Gate", "terracotta", ["not-gate", "inverter", "repressor", "logic"], {"gate": "NOT"}),
            ("logic_gate_phlf_signal_inverter", "PhlF Sharp-Transfer Genetic NOT Inverter", "slate_blue", ["phlf", "not-gate", "transfer-function", "inverter"], {"gate": "NOT"}),
            ("logic_gate_srpa_orthogonal_not", "SrpR Orthogonal Transcriptional NOT Gate", "sage_teal", ["srpr", "not-gate", "orthogonal", "circuit"], {"gate": "NOT"}),
            ("logic_gate_rna_antisense_not", "Antisense Small-RNA Translational NOT Gate", "dusty_plum", ["srna", "antisense", "not-gate", "translation"], {"gate": "NOT"}),
        ],
    ),
    (
        "07_dcas9_crispri_crispra",
        "dna-rna-crispr",
        ["GO:0045892", "GO:0045893", "SO:0001998"],
        [
            ("dcas9_crispri_steric_promoter_block", "dCas9 CRISPRi Steric Promoter Blockade", "slate_blue", ["dcas9", "crispri", "steric-block", "repression"], {"mode": "crispri"}),
            ("dcas9_crispri_elongation_roadblock", "dCas9 Transcription Elongation Roadblock", "terracotta", ["dcas9", "elongation", "roadblock", "crispri"], {"mode": "crispri"}),
            ("dcas9_krab_epigenetic_silencing", "dCas9-KRAB Epigenetic Chromatin Silencing", "dusty_plum", ["dcas9-krab", "silencing", "crispri", "epigenetics"], {"mode": "crispri"}),
            ("dcas9_crispri_metabolic_flux_repress", "CRISPRi Competing Metabolic Branch Knockdown", "sage_teal", ["crispri", "metabolic", "knockdown", "flux"], {"mode": "crispri"}),
            ("dcas9_crispri_essential_gene_titrate", "Mismatch-sgRNA Tunable Essential Gene CRISPRi", "muted_ochre", ["crispri", "mismatch", "titration", "knockdown"], {"mode": "crispri"}),
            ("dcas9_crispri_inducible_atc_circuit", "Inducible dCas9 CRISPRi Genetic Gate", "slate_blue", ["inducible", "dcas9", "crispri", "circuit"], {"mode": "crispri"}),
            ("dcas9_crispri_ddcas12a_repression", "Catalytically Dead dCas12a CRISPRi Block", "terracotta", ["dcas12a", "crispri", "repression", "cpf1"], {"mode": "crispri"}),
            ("dcas9_crispri_yeast_mxi1_repressor", "Yeast dCas9-Mxi1 Transcriptional Repressor", "dusty_plum", ["yeast", "mxi1", "dcas9", "crispri"], {"mode": "crispri"}),
            ("dcas9_crispri_anti_crispr_off_switch", "Anti-CRISPR AcrIIA4 Gated CRISPRi Circuit", "lab_graphite", ["anti-crispr", "acriia4", "dcas9", "control"], {"mode": "crispri"}),
            ("dcas9_crispra_vp64_activation", "dCas9-VP64 CRISPRa Transcriptional Activation", "sage_teal", ["dcas9", "crispra", "vp64", "activation"], {"mode": "crispra"}),
            ("dcas9_crispra_vpr_tripartite", "dCas9-VPR Tripartite Synergistic Activator", "terracotta", ["dcas9-vpr", "crispra", "activator", "transcription"], {"mode": "crispra"}),
            ("dcas9_crispra_bacterial_soxs_scaff", "Bacterial scRNA-SoxS CRISPRa Activator", "muted_ochre", ["bacterial", "crispra", "soxs", "scrna"], {"mode": "crispra"}),
            ("dcas9_crispra_omega_rnap_recruit", "dCas9-Omega Subunit RNAP Recruitment", "slate_blue", ["rnap", "omega", "crispra", "bacterial"], {"mode": "crispra"}),
            ("dcas9_crispra_sam_ms2_aptamer", "Synergistic Activation Mediator (SAM) CRISPRa", "dusty_plum", ["sam", "ms2", "crispra", "activation"], {"mode": "crispra"}),
            ("dcas9_crispra_suntag_recruitment", "dCas9-SunTag Multivalent Activator Array", "sage_teal", ["suntag", "crispra", "multivalent", "dcas9"], {"mode": "crispra"}),
            ("dcas9_crispra_p300_acetyltransferase", "dCas9-p300 Histone Acetylation Enhancer", "terracotta", ["p300", "epigenetic", "crispra", "enhancer"], {"mode": "crispra"}),
            ("dcas9_crispra_silent_bgc_awakening", "CRISPRa Cryptic Biosynthetic Gene Cluster Awakening", "muted_ochre", ["bgc", "crispra", "secondary-metabolite", "awakening"], {"mode": "crispra"}),
            ("dcas9_multiplex_sgrna_array", "Multiplexed CRISPRi/a Polycistronic sgRNA Array", "slate_blue", ["multiplex", "sgrna-array", "crispri", "pathway"], {"mode": "multiplex"}),
            ("dcas9_bifunctional_crispri_crispra", "Simultaneous Bifunctional CRISPRi + CRISPRa", "dusty_plum", ["bifunctional", "crispri", "crispra", "dual-control"], {"mode": "multiplex"}),
            ("dcas9_multiplex_cas12a_crrna_array", "Autonomous dCas12a Multiplex crRNA Processing", "sage_teal", ["dcas12a", "crrna", "multiplex", "regulation"], {"mode": "multiplex"}),
            ("dcas9_multiplex_metabolic_rewiring", "Multiplex CRISPRi Global Metabolic Rewiring", "terracotta", ["metabolic", "rewiring", "multiplex", "crispri"], {"mode": "multiplex"}),
            ("dcas9_multiplex_layered_cascade", "Multi-Layer sgRNA CRISPRi Logic Cascade", "muted_ochre", ["cascade", "logic", "multiplex", "crispri"], {"mode": "multiplex"}),
            ("dcas9_multiplex_trna_flanked_sgrna", "tRNA-Flanked Multiplex sgRNA Expression Array", "slate_blue", ["trna", "multiplex", "sgrna", "yeast"], {"mode": "multiplex"}),
            ("dcas9_multiplex_dynamic_feedback", "Dynamic Feedback-Controlled Multiplex CRISPRi", "sage_teal", ["dynamic", "feedback", "multiplex", "crispri"], {"mode": "multiplex"}),
            ("dcas9_multiplex_genome_scale_pool", "Genome-Scale Pooled CRISPRi Fitness Perturbation", "dusty_plum", ["genome-scale", "pooled", "crispri", "screen"], {"mode": "multiplex"}),
        ],
    ),
    (
        "08_recombinase_dna_memory",
        "dna-rna-crispr",
        ["GO:0006310", "SO:0000342", "SBOL3"],
        [
            ("recombinase_cre_loxp_inversion", "Cre/loxP Inverted-Repeat DNA Cassette Flip", "slate_blue", ["cre", "loxp", "inversion", "recombinase"], {"mode": "invert"}),
            ("recombinase_flp_frt_promoter_flip", "Flp/FRT Reversible Promoter Orientation Flip", "sage_teal", ["flp", "frt", "inversion", "promoter"], {"mode": "invert"}),
            ("recombinase_dre_rox_orthogonal_flip", "Dre/rox Orthogonal DNA Memory Inverter", "dusty_plum", ["dre", "rox", "orthogonal", "recombinase"], {"mode": "invert"}),
            ("recombinase_fim_invertible_promoter", "Bacterial FimB/FimE Phase-Variation Inverter", "muted_ochre", ["phase-variation", "inversion", "promoter", "memory"], {"mode": "invert"}),
            ("recombinase_flex_dio_switch", "Double-Floxed Inverted Open Reading Frame (DIO)", "terracotta", ["flex", "dio", "cre-lox", "inversion"], {"mode": "invert"}),
            ("recombinase_dual_state_promoter_flip", "Two-State Invertible Promoter Toggle Memory", "slate_blue", ["memory", "invertible", "promoter", "state"], {"mode": "invert"}),
            ("recombinase_bidirectional_cds_flip", "Bidirectional Coding-Sequence Memory Flip", "sage_teal", ["cds", "inversion", "memory", "recombinase"], {"mode": "invert"}),
            ("recombinase_nested_lox_multistate", "Nested Heterospecific lox2272/loxP Inverter", "dusty_plum", ["lox2272", "heterospecific", "multistate", "cre"], {"mode": "invert"}),
            ("recombinase_cre_loxp_excision_circle", "Cre/loxP Direct-Repeat DNA Cassette Excision", "terracotta", ["cre", "loxp", "excision", "episome"], {"mode": "excise"}),
            ("recombinase_flp_frt_marker_removal", "Flp/FRT Antibiotic Resistance Marker Excision", "muted_ochre", ["flp", "frt", "marker-excision", "strain-engineering"], {"mode": "excise"}),
            ("recombinase_terminator_excision_on", "Terminator Excision Permanent ON-Memory Gate", "sage_teal", ["terminator", "excision", "permanent", "memory"], {"mode": "excise"}),
            ("recombinase_cre_excision_counter", "Sequential DNA Excision Event Counter", "slate_blue", ["counter", "excision", "memory", "recombinase"], {"mode": "excise"}),
            ("recombinase_vcre_vlox_excision", "VCre/Vlox Orthogonal Cassette Deletion", "dusty_plum", ["vcre", "vlox", "excision", "orthogonal"], {"mode": "excise"}),
            ("recombinase_inducible_plasmid_curing", "Recombinase-Triggered Episome Excision Curing", "lab_graphite", ["curing", "excision", "plasmid", "recombinase"], {"mode": "excise"}),
            ("recombinase_lineage_scar_excision", "Irreversible Excision Lineage-Recording Scar", "terracotta", ["lineage", "recording", "excision", "scar"], {"mode": "excise"}),
            ("recombinase_toxicity_gene_deletion", "Triggered Toxin-Cassette Excision Containment", "muted_ochre", ["containment", "excision", "biosafety", "recombinase"], {"mode": "excise"}),
            ("recombinase_bxb1_attb_attp_memory", "Bxb1 Serine Integrase attB/attP DNA Memory", "slate_blue", ["bxb1", "integrase", "attb", "attp"], {"mode": "integrase_state"}),
            ("recombinase_phic31_irreversible_latch", "PhiC31 Integrase Irreversible DNA State Latch", "terracotta", ["phic31", "integrase", "irreversible", "memory"], {"mode": "integrase_state"}),
            ("recombinase_bxb1_rdf_resettable", "Bxb1 + RDF Excisionase Resettable DNA Bit", "sage_teal", ["bxb1", "rdf", "resettable", "dna-memory"], {"mode": "integrase_state"}),
            ("recombinase_tp901_state_machine", "TP901-1 Integrase Finite-State DNA Machine", "dusty_plum", ["tp901", "state-machine", "integrase", "computing"], {"mode": "integrase_state"}),
            ("recombinase_order_dependent_memory", "Temporal Order-of-Inputs Integrase Recorder", "muted_ochre", ["temporal", "order-dependent", "recorder", "integrase"], {"mode": "integrase_state"}),
            ("recombinase_blad_boolean_memory", "Boolean Logic and Arithmetic Through DNA (BLADE)", "slate_blue", ["blade", "boolean", "integrase", "dna-memory"], {"mode": "integrase_state"}),
            ("recombinase_a118_orthogonal_integrase", "A118 Serine Integrase attL/attR Memory Switch", "sage_teal", ["a118", "integrase", "attl", "attr"], {"mode": "integrase_state"}),
            ("recombinase_landing_pad_integration", "Bxb1 Chromosomal Landing-Pad Cargo Integration", "terracotta", ["landing-pad", "bxb1", "chromosomal", "integration"], {"mode": "integrase_state"}),
            ("recombinase_multi_bit_dna_register", "Multi-Bit Non-Volatile Cellular DNA Register", "dusty_plum", ["register", "non-volatile", "dna-memory", "integrase"], {"mode": "integrase_state"}),
        ],
    ),
    (
        "09_optogenetic_light_promoters",
        "receptors-membranes",
        ["GO:0009416", "GO:0009881", "SBOL3"],
        [
            ("optogenetics_ccas_ccar_green_red", "CcaS/CcaR Green-Red Optogenetic Two-Component Switch", "sage_teal", ["ccas", "ccar", "optogenetics", "green-red"], {"mode": "ccas_ccar"}),
            ("optogenetics_cph8_ompr_red_dark", "Cph8/OmpR Red-Light Repressible Phytochrome", "terracotta", ["cph8", "ompr", "red-light", "optogenetics"], {"mode": "ccas_ccar"}),
            ("optogenetics_ufos_uv_violet_sensor", "UirS/UirR UV-Violet Two-Component Photoreceptor", "dusty_plum", ["uirs", "uirr", "uv-violet", "optogenetics"], {"mode": "ccas_ccar"}),
            ("optogenetics_yf1_fixj_blue_dark", "YF1/FixJ Blue-Light Histidine Kinase Switch", "slate_blue", ["yf1", "fixj", "blue-light", "kinase"], {"mode": "ccas_ccar"}),
            ("optogenetics_rgb_multichromatic_ctrl", "RGB Multichromatic Dual-Wavelength Circuit", "muted_ochre", ["rgb", "multichromatic", "optogenetics", "wavelength"], {"mode": "ccas_ccar"}),
            ("optogenetics_ccas_pwm_duty_cycle", "Pulse-Width Modulated CcaS/CcaR Gene Control", "sage_teal", ["pwm", "duty-cycle", "ccas", "optogenetics"], {"mode": "ccas_ccar"}),
            ("optogenetics_nir_bphp_deep_tissue", "Near-Infrared Bacteriophytochrome Sensor Kinase", "terracotta", ["nir", "phytochrome", "optogenetics", "deep-tissue"], {"mode": "ccas_ccar"}),
            ("optogenetics_dark_reversion_kinetics", "Photoreceptor Dark-Reversion Decay Switch", "lab_graphite", ["dark-reversion", "photoreceptor", "kinetics", "light"], {"mode": "ccas_ccar"}),
            ("optogenetics_el222_blue_lov_dimer", "EL222 Blue-Light LOV-Domain Promoter Switch", "slate_blue", ["el222", "lov-domain", "blue-light", "dimerizer"], {"mode": "el222_lov"}),
            ("optogenetics_el222_yeast_optogen", "Yeast OptoEXP EL222 Light-Inducible Promoter", "sage_teal", ["yeast", "el222", "optoexp", "blue-light"], {"mode": "el222_lov"}),
            ("optogenetics_el222_optoinvrt_dark", "OptoINVRT Dark-Activated Metabolic Production", "dusty_plum", ["optoinvrt", "el222", "dark-phase", "fermentation"], {"mode": "el222_lov"}),
            ("optogenetics_cry2_cib1_dimerizer", "CRY2/CIB1 Blue-Light Heterodimerizer Circuit", "slate_blue", ["cry2", "cib1", "heterodimer", "optogenetics"], {"mode": "el222_lov"}),
            ("optogenetics_vvd_magnet_photo_dimer", "VVD Vivid Light-Switchable Homodimer Regulator", "muted_ochre", ["vvd", "vivid", "lov", "optogenetics"], {"mode": "el222_lov"}),
            ("optogenetics_bluf_camp_photoenzyme", "BLUF-Domain Photoactivated Adenylyl Cyclase", "terracotta", ["bluf", "pac", "blue-light", "camp"], {"mode": "el222_lov"}),
            ("optogenetics_lov2_ipa_degron_tag", "LOV2 Photo-Uncaged Proteolytic Degron Tag", "dusty_plum", ["lov2", "degron", "uncaging", "optogenetics"], {"mode": "el222_lov"}),
            ("optogenetics_phyb_pif6_far_red", "PhyB/PIF6 Red/Far-Red Reversible Transcription", "terracotta", ["phyb", "pif6", "far-red", "optogenetics"], {"mode": "el222_lov"}),
            ("optogenetics_optocrispr_light_dcas9", "Photoactivatable Split-dCas9 Opto-CRISPRa", "sage_teal", ["opto-crispr", "dcas9", "light", "activation"], {"mode": "el222_lov"}),
            ("optogenetics_led_bioreactor_feedback", "Closed-Loop LED Optogenetic Bioreactor Control", "slate_blue", ["led", "closed-loop", "optogenetics", "bioreactor"], {"mode": "phyb_pif"}),
            ("optogenetics_bacterial_photolithography", "Bacterial Lawn Spatial Photopatterning Plate", "sage_teal", ["photopatterning", "lithography", "biofilm", "light"], {"mode": "phyb_pif"}),
            ("optogenetics_growth_phase_light_shift", "Light-Triggered Growth-to-Production Shift", "muted_ochre", ["two-stage", "light-shift", "metabolic", "optogenetics"], {"mode": "phyb_pif"}),
            ("optogenetics_microplate_led_array", "96-Well Optogenetic LED Light-Matrix Array", "slate_blue", ["led-array", "microplate", "optogenetics", "screening"], {"mode": "phyb_pif"}),
            ("optogenetics_cell_cycle_light_arrest", "Blue-Light Arrested Cell-Division Biomanufacturing", "dusty_plum", ["cell-cycle", "arrest", "optogenetics", "yield"], {"mode": "phyb_pif"}),
            ("optogenetics_dynamic_pathway_balance", "Optogenetic Dynamic Flux-Balancing Light Loop", "terracotta", ["dynamic", "flux-balance", "optogenetics", "light"], {"mode": "phyb_pif"}),
            ("optogenetics_coculture_ratio_light", "Light-Controlled Microbial Consortium Ratio", "sage_teal", ["consortium", "ratio", "optogenetics", "coculture"], {"mode": "phyb_pif"}),
            ("optogenetics_cybergenetic_mpc_loop", "Cybergenetic Model-Predictive Light Controller", "slate_blue", ["cybergenetics", "mpc", "feedback", "optogenetics"], {"mode": "phyb_pif"}),
        ],
    ),
    (
        "10_bacterial_microcompartments",
        "organelles",
        ["GO:0031470", "GO:0031469", "GO:0009507"],
        [
            ("bmc_alpha_carboxysome_shell", "Alpha-Carboxysome Polyhedral Protein Shell", "sage_teal", ["carboxysome", "bmc", "rubisco", "polyhedral"], {}),
            ("bmc_beta_carboxysome_cyanobacteria", "Beta-Carboxysome Cyanobacterial CO2 Fixation", "slate_blue", ["beta-carboxysome", "cyanobacteria", "co2", "bmc"], {}),
            ("bmc_pdu_propanediol_metabolosome", "Pdu 1,2-Propanediol Utilization Metabolosome", "terracotta", ["pdu", "metabolosome", "bmc", "propanediol"], {}),
            ("bmc_eut_ethanolamine_metabolosome", "Eut Ethanolamine Utilization Microcompartment", "dusty_plum", ["eut", "metabolosome", "bmc", "ethanolamine"], {}),
            ("bmc_grm_glycyl_radical_shell", "GRM Glycyl-Radical Enzyme Microcompartment", "muted_ochre", ["grm", "metabolosome", "radical", "bmc"], {}),
            ("bmc_synthetic_nanoreactor_shell", "Engineered Synthetic BMC Enzyme Nanoreactor", "slate_blue", ["nanoreactor", "synthetic", "bmc", "compartment"], {}),
            ("bmc_toxic_aldehyde_sequester", "Toxic Aldehyde Intermediate Sequestering BMC", "terracotta", ["aldehyde", "toxicity", "sequestration", "bmc"], {}),
            ("bmc_rubisco_carbonic_anhydrase", "Carboxysome RuBisCO + Carbonic Anhydrase Core", "sage_teal", ["rubisco", "carbonic-anhydrase", "carboxysome", "carbon"], {}),
            ("bmc_hexamer_pentamer_tile_shell", "BMC-H Hexamer & BMC-P Pentamer Faceted Shell", "lab_graphite", ["bmc-h", "bmc-p", "icosahedral", "self-assembly"], {}),
            ("bmc_engineered_pore_selectivity", "Charge-Engineered BMC Shell Pore Selectivity", "dusty_plum", ["pore", "selectivity", "charge", "bmc"], {}),
            ("bmc_encapsulation_peptide_targeting", "Encapsulation-Peptide Cargo Targeting into BMC", "muted_ochre", ["encapsulation-peptide", "cargo", "targeting", "bmc"], {}),
            ("bmc_spytag_spycatcher_loading", "SpyTag/SpyCatcher Covalent BMC Enzyme Loading", "slate_blue", ["spytag", "spycatcher", "loading", "bmc"], {}),
            ("bmc_ethanol_pathway_nanoreactor", "Synthetic Ethanol-Producing BMC Nanoreactor", "sage_teal", ["ethanol", "nanoreactor", "pathway", "bmc"], {}),
            ("bmc_polyphosphate_nanocompartment", "Polyphosphate-Storing Engineered BMC Shell", "dusty_plum", ["polyphosphate", "storage", "bmc", "organelle"], {}),
            ("bmc_encapsulin_iron_nanocage", "Encapsulin Protein Nanocage Biomineralization", "terracotta", ["encapsulin", "nanocage", "ferritin", "compartment"], {}),
            ("bmc_encapsulin_enzyme_cascade", "Encapsulin Two-Enzyme Substrate Channeling", "slate_blue", ["encapsulin", "channeling", "cascade", "nanocage"], {}),
            ("bmc_lumazine_synthase_cage", "Lumazine Synthase Synthetic Protein Nanocage", "muted_ochre", ["lumazine-synthase", "nanocage", "icosahedral", "cargo"], {}),
            ("bmc_heterologous_plant_carboxysome", "Heterologous Carboxysome Expression in Chloroplast", "sage_teal", ["chloroplast", "carboxysome", "c3-crop", "co2"], {}),
            ("bmc_cofactor_recycling_lumen", "Private NAD/NADH Cofactor Pool Inside BMC", "dusty_plum", ["cofactor", "private-pool", "nadh", "bmc"], {}),
            ("bmc_hydrogenase_oxygen_shield", "Oxygen-Shielded [FeFe]-Hydrogenase BMC Shell", "slate_blue", ["hydrogenase", "oxygen-shield", "h2", "bmc"], {}),
            ("bmc_terpene_synthase_compartment", "Terpene Synthase Synthetic Metabolosome", "terracotta", ["terpene", "metabolosome", "biosynthesis", "bmc"], {}),
            ("bmc_cytoskeletal_par_partitioning", "McdA/McdB Active Carboxysome Spatial Positioning", "muted_ochre", ["mcda", "mcdb", "positioning", "carboxysome"], {}),
            ("bmc_yeast_synthetic_peroxisome_bmc", "Heterologous Bacterial Microcompartment in Yeast", "dusty_plum", ["yeast", "heterologous", "bmc", "organelle"], {}),
            ("bmc_in_vitro_cell_free_assembly", "Cell-Free Self-Assembly of Minimal BMC Shells", "lab_graphite", ["cell-free", "self-assembly", "shell", "bmc"], {}),
            ("bmc_multilayer_core_shell_organelle", "Synthetic Core-Shell Multi-Enzyme Organelle", "sage_teal", ["core-shell", "organelle", "cascade", "bmc"], {}),
        ],
    ),
    (
        "11_synthetic_protocell_guv",
        "receptors-membranes",
        ["GO:0005886", "OBI:0000070", "SBOL3"],
        [
            ("protocell_guv_minimal_txtl", "Giant Unilamellar Vesicle (GUV) with Minimal TX-TL", "slate_blue", ["protocell", "guv", "txtl", "minimal-cell"], {"mode": "guv_txtl"}),
            ("protocell_pure_system_liposome", "PURE-System Reconstituted Liposome Protocell", "sage_teal", ["pure-system", "liposome", "protocell", "translation"], {"mode": "guv_txtl"}),
            ("protocell_gfp_synthesizing_vesicle", "Protein-Synthesizing Synthetic Cell Vesicle", "muted_ochre", ["synthetic-cell", "gfp", "vesicle", "txtl"], {"mode": "guv_txtl"}),
            ("protocell_photosynthetic_atp_guv", "Photosynthetic ATP-Generating Artificial Cell", "sage_teal", ["photosynthetic", "atp", "guv", "protocell"], {"mode": "guv_txtl"}),
            ("protocell_dna_replication_phi29", "Phi29 Self-Replicating Genome Inside GUV", "dusty_plum", ["phi29", "dna-replication", "protocell", "guv"], {"mode": "guv_txtl"}),
            ("protocell_polymersome_synthetic_cell", "Block-Copolymer Polymersome Artificial Cell", "lab_graphite", ["polymersome", "artificial-cell", "vesicle", "robust"], {"mode": "guv_txtl"}),
            ("protocell_coacervate_droplet_core", "Membrane-Enclosed Coacervate Protocell", "terracotta", ["coacervate", "llps", "protocell", "crowding"], {"mode": "guv_txtl"}),
            ("protocell_quorum_communicating_guv", "Quorum-Communicating Artificial Protocell", "slate_blue", ["quorum", "communication", "protocell", "guv"], {"mode": "guv_txtl"}),
            ("protocell_minimal_mycoplasma_syn3a", "Minimal Genome Synthetic Cell Chassis (JCVI-syn3)", "dusty_plum", ["minimal-genome", "synthetic-cell", "chassis", "bottom-up"], {"mode": "guv_txtl"}),
            ("protocell_alpha_hemolysin_pore", "Alpha-Hemolysin Nutrient-Feeding Protocell Pore", "terracotta", ["alpha-hemolysin", "membrane-pore", "feeding", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_mechanosensitive_mscl_valve", "MscL Mechanosensitive Osmotic-Relief Protocell", "slate_blue", ["mscl", "mechanosensitive", "bilayer", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_bacteriorhodopsin_pump", "Bacteriorhodopsin Light-Driven Proton Pump GUV", "dusty_plum", ["bacteriorhodopsin", "proton-pump", "bilayer", "atp"], {"mode": "bilayer_pore"}),
            ("protocell_atp_synthase_reconstituted", "Reconstituted F0F1-ATP Synthase Protocell Membrane", "muted_ochre", ["atp-synthase", "membrane", "energy", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_dna_origami_transmembrane", "DNA-Origami Synthetic Transmembrane Pore Channel", "sage_teal", ["dna-origami", "membrane-pore", "bilayer", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_antiporter_exchange_bilayer", "Arginine-Ornithine Antiporter Metabolic Bilayer", "slate_blue", ["antiporter", "metabolism", "bilayer", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_chemotactic_enzyme_vesicle", "Enzyme-Powered Chemotactic Protocell Membrane", "terracotta", ["chemotaxis", "catalase", "bilayer", "protocell"], {"mode": "bilayer_pore"}),
            ("protocell_selective_rna_import_pore", "Nucleic-Acid Gated Synthetic Bilayer Pore", "dusty_plum", ["rna-import", "membrane-pore", "bilayer", "vesicle"], {"mode": "bilayer_pore"}),
            ("protocell_ftsz_contractile_division", "FtsZ Contractile Z-Ring Dividing Protocell", "sage_teal", ["ftsz", "z-ring", "division", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_mincde_oscillating_division", "MinCDE Pole-Finding Dividing Artificial Cell", "slate_blue", ["mincde", "symmetry-breaking", "division", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_lipid_synthesis_budding", "Self-Sustaining Lipid-Synthesis Budding Vesicle", "muted_ochre", ["lipid-synthesis", "budding", "growth", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_osmotic_fission_vesicles", "Osmotically Driven Synthetic Vesicle Fission", "terracotta", ["osmotic", "fission", "division", "guv"], {"mode": "dividing_protocell"}),
            ("protocell_escrt_scission_constriction", "ESCRT-III Reconstituted Membrane Neck Scission", "dusty_plum", ["escrt", "scission", "constriction", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_microfluidic_vesicle_split", "Microfluidic Mechanical Protocell Division", "lab_graphite", ["microfluidic", "division", "guv", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_genome_segregation_twin", "Twin-Daughter Synthetic Genome Partitioning", "slate_blue", ["segregation", "genome", "division", "protocell"], {"mode": "dividing_protocell"}),
            ("protocell_actin_cortex_pinching", "Reconstituted Actin-Myosin Pinching Protocell", "terracotta", ["actin", "myosin", "contractile", "protocell"], {"mode": "dividing_protocell"}),
        ],
    ),
    (
        "12_engineered_yeast_secretory",
        "viruses-microbes",
        ["NCBITaxon:4932", "GO:0046903", "GO:0007114"],
        [
            ("yeast_scerevisiae_budding_secretor", "Engineered S. cerevisiae Budding Secretory Chassis", "muted_ochre", ["yeast", "scerevisiae", "budding", "secretion"], {}),
            ("yeast_pichia_methanol_aox1_factory", "Komagataella phaffii (Pichia) AOX1 Secretory Factory", "sage_teal", ["pichia", "komagataella", "aox1", "secretion"], {}),
            ("yeast_alpha_mating_factor_signal", "Alpha-Mating Factor Pre-Pro Secretion Leader", "slate_blue", ["alpha-factor", "signal-peptide", "secretion", "yeast"], {}),
            ("yeast_insulin_precursor_secretion", "Recombinant Human Insulin Precursor Yeast Secretor", "terracotta", ["insulin", "biopharmaceutical", "secretion", "yeast"], {}),
            ("yeast_yarrowia_oleaginous_lipids", "Oleaginous Yarrowia lipolytica Lipid-Body Chassis", "muted_ochre", ["yarrowia", "oleaginous", "lipids", "yeast"], {}),
            ("yeast_kluyveromyces_lactis_dairy", "Kluyveromyces lactis Precision Dairy Protein Host", "slate_blue", ["kluyveromyces", "casein", "precision-fermentation", "yeast"], {}),
            ("yeast_upr_hac1_folding_boost", "HAC1-Upgraded Unfolded Protein Response (UPR) Yeast", "dusty_plum", ["upr", "hac1", "chaperone", "folding"], {}),
            ("yeast_er_pdi1_kar2_disulfide_fold", "PDI1/BiP Enhanced ER Disulfide-Bond Folding", "sage_teal", ["pdi1", "disulfide", "er", "secretion"], {}),
            ("yeast_humanized_glycoengineered", "Glycoengineered Human-Like N-Glycan Yeast Host", "terracotta", ["glycoengineering", "och1", "n-glycan", "yeast"], {}),
            ("yeast_artemisinic_acid_terpenoid", "Artemisinic Acid Isoprenoid Engineering Yeast", "muted_ochre", ["artemisinic-acid", "mevalonate", "terpenoid", "yeast"], {}),
            ("yeast_opioid_alkaloid_biosynthesis", "Plant Benzylisoquinoline Alkaloid Yeast Factory", "dusty_plum", ["alkaloid", "plant-pathway", "yeast", "biosynthesis"], {}),
            ("yeast_cannabinoid_biosynthesis_host", "Heterologous Cannabinoid Pathway Yeast Chassis", "sage_teal", ["cannabinoid", "polyketide", "yeast", "metabolic"], {}),
            ("yeast_vhh_nanobody_secretion", "Camelid VHH Nanobody Secreting Yeast Strain", "slate_blue", ["nanobody", "vhh", "secretion", "yeast"], {}),
            ("yeast_surface_display_aga1_aga2", "Aga1-Aga2 Yeast Surface Display Library Cell", "terracotta", ["surface-display", "aga2", "directed-evolution", "yeast"], {}),
            ("yeast_peroxisome_compartment_pathway", "Peroxisome-Compartmentalized Yeast Pathway", "muted_ochre", ["peroxisome", "compartmentalization", "yeast", "metabolic"], {}),
            ("yeast_mitochondrial_isobutanol_host", "Mitochondria-Targeted Isobutanol Yeast Factory", "sage_teal", ["mitochondria", "isobutanol", "biofuel", "yeast"], {}),
            ("yeast_golgi_kex2_propeptide_cleave", "Golgi Kex2 Protease Pro-Peptide Maturation", "dusty_plum", ["kex2", "golgi", "secretory", "yeast"], {}),
            ("yeast_copii_er_vesicle_trafficking", "COPII Vesicle ER-to-Golgi Secretory Boost", "slate_blue", ["copii", "vesicle", "trafficking", "yeast"], {}),
            ("yeast_exocyst_bud_tip_exocytosis", "Exocyst-Targeted Bud-Tip Protein Exocytosis", "terracotta", ["exocyst", "exocytosis", "bud", "yeast"], {}),
            ("yeast_lignocellulose_xylose_ferment", "Engineered Xylose-Utilizing Cellulosic Yeast", "muted_ochre", ["xylose", "lignocellulose", "bioethanol", "yeast"], {}),
            ("yeast_synthetic_chromosome_sc2", "Synthetic Sc2.0 SCRaMbLE Genome Yeast Cell", "dusty_plum", ["sc2", "scramble", "synthetic-genome", "yeast"], {}),
            ("yeast_heme_leghemoglobin_factory", "Recombinant Soy Leghemoglobin Yeast Producer", "terracotta", ["leghemoglobin", "heme", "precision-fermentation", "yeast"], {}),
            ("yeast_methanol_free_pichia_derepress", "Methanol-Free Derepressed Pichia Promoter Host", "sage_teal", ["methanol-free", "pichia", "secretion", "biomanufacturing"], {}),
            ("yeast_protease_deficient_pep4_prb1", "Protease-Deficient (pep4/prb1) Secretion Host", "lab_graphite", ["protease-deficient", "stability", "secretion", "yeast"], {}),
            ("yeast_vlp_vaccine_antigen_factory", "Virus-Like Particle (VLP) Vaccine Yeast Host", "slate_blue", ["vlp", "vaccine", "antigen", "yeast"], {}),
        ],
    ),
    (
        "13_cho_mab_golgi_factory",
        "cells-immune",
        ["CLO:0002420", "GO:0005794", "GO:0006487"],
        [
            ("cho_cell_igg_mab_factory", "CHO Cell Monoclonal Antibody (mAb) Factory", "slate_blue", ["cho", "mab", "igg", "biomanufacturing"], {"mode": "cho_factory"}),
            ("cho_dhfr_gs_amplified_clone", "GS/MSX Amplified High-Titer CHO Producer Clone", "sage_teal", ["cho", "gs-system", "high-titer", "clone"], {"mode": "cho_factory"}),
            ("cho_bispecific_antibody_secretion", "Bispecific Knob-into-Hole Antibody CHO Host", "dusty_plum", ["bispecific", "cho", "antibody", "secretion"], {"mode": "cho_factory"}),
            ("cho_fc_fusion_protein_factory", "Fc-Fusion Biologic Secreting CHO Cell", "muted_ochre", ["fc-fusion", "cho", "biologic", "golgi"], {"mode": "cho_factory"}),
            ("cho_suspension_serum_free_adapted", "Serum-Free Suspension-Adapted CHO-K1 Cell", "slate_blue", ["cho-k1", "suspension", "serum-free", "bioreactor"], {"mode": "cho_factory"}),
            ("cho_high_density_perfusion_producer", "High-Density Perfusion CHO Producer Cell", "sage_teal", ["perfusion", "cho", "continuous", "mab"], {"mode": "cho_factory"}),
            ("cho_site_specific_landing_pad", "Targeted Site-Specific Integration CHO Cell", "terracotta", ["targeted-integration", "landing-pad", "cho", "stable"], {"mode": "cho_factory"}),
            ("cho_anti_apoptotic_bcl2_longevity", "Apoptosis-Resistant Prolonged-Viability CHO", "dusty_plum", ["anti-apoptotic", "viability", "cho", "fed-batch"], {"mode": "cho_factory"}),
            ("cho_low_lactate_metabolic_shift", "Low-Lactate Metabolically Engineered CHO Cell", "muted_ochre", ["low-lactate", "metabolism", "cho", "bioprocess"], {"mode": "cho_factory"}),
            ("cho_cis_medial_trans_golgi_stack", "CHO Cis-Medial-Trans Golgi Glycosylation Stack", "terracotta", ["golgi", "cisternae", "glycosylation", "cho"], {"mode": "golgi_stack"}),
            ("cho_er_chaperone_heavy_light_chain", "IgG Heavy-Light Chain ER Assembly in CHO", "slate_blue", ["heavy-chain", "light-chain", "er", "cho"], {"mode": "golgi_stack"}),
            ("cho_secretory_vesicle_exocytosis", "Constitutive mAb Secretory Vesicle Exocytosis", "sage_teal", ["secretory", "exocytosis", "mab", "cho"], {"mode": "golgi_stack"}),
            ("cho_hcp_knockout_clean_secretome", "Host-Cell-Protein (HCP) Knockout Clean CHO", "lab_graphite", ["hcp-knockout", "clean-secretome", "cho", "downstream"], {"mode": "golgi_stack"}),
            ("cho_hek293_viral_vector_aav_host", "Mammalian HEK293 Suspension Biologic Producer", "dusty_plum", ["hek293", "mammalian", "biologic", "secretion"], {"mode": "golgi_stack"}),
            ("cho_transient_pei_transfection", "High-Yield Transient Gene Expression CHO Cell", "muted_ochre", ["transient", "transfection", "cho", "rapid"], {"mode": "golgi_stack"}),
            ("cho_mab_biantennary_g0f_glycan", "mAb Fc Biantennary G0F N-Glycan Profile", "slate_blue", ["g0f", "n-glycan", "mab", "glycosylation"], {"mode": "nglycan_mab"}),
            ("cho_mab_afucosylated_fut8_ko", "Afucosylated FUT8-KO High-ADCC mAb Glycan", "terracotta", ["afucosylated", "fut8", "adcc", "glycoengineering"], {"mode": "nglycan_mab"}),
            ("cho_mab_galactosylated_g2f_glycan", "Terminal Galactosylated G2F mAb N-Glycan", "sage_teal", ["g2f", "galactosylation", "cdc", "mab"], {"mode": "nglycan_mab"}),
            ("cho_mab_sialylated_alpha26_glycan", "Alpha-2,6 Sialylated Anti-Inflammatory mAb", "dusty_plum", ["sialylation", "sialic-acid", "mab", "half-life"], {"mode": "nglycan_mab"}),
            ("cho_mab_high_mannose_cqa_monitor", "High-Mannose (Man5) Glycoform CQA Monitoring", "muted_ochre", ["high-mannose", "man5", "cqa", "glycan"], {"mode": "nglycan_mab"}),
            ("cho_mab_bisecting_glcnac_mgat3", "MGAT3 Bisecting GlcNAc Engineered mAb", "slate_blue", ["mgat3", "bisecting-glcnac", "glycoengineering", "mab"], {"mode": "nglycan_mab"}),
            ("cho_mab_adc_glycan_conjugation", "Fc-Glycan Site-Specific ADC Conjugation", "terracotta", ["adc", "glycan-conjugation", "mab", "linker"], {"mode": "nglycan_mab"}),
            ("cho_mab_mn_gal_feed_modulation", "Manganese/Galactose Feed Glycan Modulation", "sage_teal", ["feed-modulation", "galactose", "glycosylation", "cho"], {"mode": "nglycan_mab"}),
            ("cho_mab_biosimilar_glycan_match", "Biosimilar Reference N-Glycan Fingerprint Match", "lab_graphite", ["biosimilar", "glycan-profile", "cqa", "mab"], {"mode": "nglycan_mab"}),
            ("cho_mab_o_glycosylation_hinge", "Hinge-Region O-Glycosylation Biologic Control", "dusty_plum", ["o-glycosylation", "hinge", "biologic", "cho"], {"mode": "nglycan_mab"}),
        ],
    ),
    (
        "14_ecoli_omv_chassis",
        "viruses-microbes",
        ["NCBITaxon:562", "GO:0043230", "GO:0009279"],
        [
            ("ecoli_engineered_omv_budding", "Engineered E. coli Budding Outer-Membrane Vesicles", "slate_blue", ["ecoli", "omv", "vesicle", "gram-negative"], {}),
            ("ecoli_clya_surface_antigen_omv", "ClyA-Fused Surface Antigen-Displaying OMV Vaccine", "terracotta", ["clya", "omv", "vaccine", "antigen-display"], {}),
            ("ecoli_lpxm_endotoxin_free_omv", "Detoxified Lipid-A (lpxM) Endotoxin-Free OMV", "sage_teal", ["endotoxin-free", "lpxm", "omv", "vaccine"], {}),
            ("ecoli_hypervesiculating_tolr_mutant", "Hypervesiculating tolR-Knockout OMV Producer", "dusty_plum", ["tolr", "hypervesiculation", "omv", "ecoli"], {}),
            ("ecoli_periplasmic_cargo_loaded_omv", "Periplasmic Enzyme-Loaded Therapeutic OMV", "muted_ochre", ["periplasm", "cargo", "omv", "delivery"], {}),
            ("ecoli_spytag_plug_and_display_omv", "SpyTag/SpyCatcher Plug-and-Display OMV Platform", "slate_blue", ["spytag", "plug-and-display", "omv", "vaccine"], {}),
            ("ecoli_bl21_de3_protein_chassis", "E. coli BL21(DE3) Recombinant Expression Rod", "sage_teal", ["bl21", "ecoli", "expression", "chassis"], {}),
            ("ecoli_k12_mg1655_metabolic_chassis", "E. coli K-12 Metabolic Engineering Workhorse", "slate_blue", ["k12", "ecoli", "metabolic-engineering", "chassis"], {}),
            ("ecoli_dsbc_oxidizing_disulfide", "Cytoplasmic Disulfide-Bond Forming E. coli Host", "dusty_plum", ["disulfide", "cytoplasm", "folding", "ecoli"], {}),
            ("ecoli_periplasmic_fab_secretion", "Periplasmic Antibody Fab-Fragment E. coli Host", "terracotta", ["periplasm", "fab", "antibody", "ecoli"], {}),
            ("ecoli_recoded_gro_c321_chassis", "Genomically Recoded UAG-Free E. coli Chassis", "muted_ochre", ["recoded", "gro", "amber-free", "ecoli"], {}),
            ("ecoli_reduced_genome_mds42_chassis", "Genome-Reduced Minimal-Insertion E. coli Host", "lab_graphite", ["genome-reduced", "minimal", "stable", "ecoli"], {}),
            ("ecoli_glycoengineered_pglb_omv", "Glycoconjugate Vaccine-Producing E. coli OMV", "sage_teal", ["glycoconjugate", "pglb", "omv", "vaccine"], {}),
            ("ecoli_tumor_targeting_omv_carrier", "Tumor-Homing Engineered OMV Drug Nanocarrier", "terracotta", ["tumor-homing", "nanocarrier", "omv", "delivery"], {}),
            ("ecoli_biocatalytic_omv_nanoreactor", "Cell-Free Biocatalytic Enzyme-Coated OMV", "muted_ochre", ["biocatalysis", "enzyme", "omv", "nanoreactor"], {}),
            ("ecoli_vibrio_natriegens_fast_rod", "Fast-Growing Vibrio natriegens Gram-Negative Host", "slate_blue", ["vibrio-natriegens", "fast-growing", "chassis", "rod"], {}),
            ("ecoli_curli_fiber_living_material", "Engineered Curli Amyloid Living Material E. coli", "dusty_plum", ["curli", "living-material", "biofilm", "ecoli"], {}),
            ("ecoli_type_iii_secretion_export", "Type-III Secretion Needle Protein Export E. coli", "terracotta", ["t3ss", "secretion", "export", "ecoli"], {}),
            ("ecoli_inclusion_body_refolding", "High-Yield Cytoplasmic Inclusion Body Rod", "lab_graphite", ["inclusion-body", "overexpression", "ecoli", "refolding"], {}),
            ("ecoli_outer_membrane_porin_display", "OmpA Outer-Membrane Loop Enzyme Display", "sage_teal", ["ompa", "surface-display", "outer-membrane", "ecoli"], {}),
            ("ecoli_minicell_chromosome_free_drug", "Chromosome-Free Bacterial Minicell Drug Carrier", "dusty_plum", ["minicell", "drug-delivery", "anucleate", "ecoli"], {}),
            ("ecoli_plasmid_stabilized_hok_sok", "Toxin-Antitoxin Stabilized Plasmid-Free Selection", "muted_ochre", ["antibiotic-free", "plasmid-stability", "ecoli", "chassis"], {}),
            ("ecoli_anaerobic_fermentative_succinate", "Anaerobic Succinate-Fermenting E. coli Rod", "slate_blue", ["anaerobic", "succinate", "fermentation", "ecoli"], {}),
            ("ecoli_autolysis_harvest_strain", "Inducible Autolysis Easy-Harvest E. coli Chassis", "terracotta", ["autolysis", "harvest", "downstream", "ecoli"], {}),
            ("ecoli_cold_shock_soluble_expression", "Cold-Shock Promoter Soluble Expression E. coli", "sage_teal", ["cold-shock", "soluble", "folding", "ecoli"], {}),
        ],
    ),
    (
        "15_bacillus_spore_secretor",
        "viruses-microbes",
        ["NCBITaxon:1423", "GO:0043934", "GO:0009306"],
        [
            ("bacillus_subtilis_endospore_chassis", "Bacillus subtilis Sporulating Endospore Chassis", "muted_ochre", ["bacillus", "endospore", "gram-positive", "chassis"], {"mode": "endospore"}),
            ("bacillus_spore_coat_vaccine_display", "CotB/CotC Spore-Coat Surface Antigen Display", "terracotta", ["spore-coat", "cotb", "vaccine", "bacillus"], {"mode": "endospore"}),
            ("bacillus_heat_resistant_spore_shelf", "Heat-Stable Shelf-Stable Spore Biocatalyst", "slate_blue", ["heat-stable", "spore", "biocatalyst", "bacillus"], {"mode": "endospore"}),
            ("bacillus_asymmetric_septum_forespore", "Asymmetric Sporulation Septum & Forespore", "dusty_plum", ["forespore", "septum", "sporulation", "bacillus"], {"mode": "endospore"}),
            ("bacillus_self_healing_concrete_spore", "Biomineralizing Self-Healing Concrete Bacillus Spore", "lab_graphite", ["biomineralization", "self-healing", "spore", "bacillus"], {"mode": "endospore"}),
            ("bacillus_spore_germination_biosensor", "Nutrient-Triggered Spore Germination Biosensor", "sage_teal", ["germination", "biosensor", "spore", "bacillus"], {"mode": "endospore"}),
            ("bacillus_spore_immobilized_enzyme", "Spore-Displayed Recyclable Industrial Enzyme", "muted_ochre", ["immobilized", "enzyme", "spore", "recyclable"], {"mode": "endospore"}),
            ("bacillus_sporulation_deficient_sp0a", "Asporogenous spo0A-KO Bioreactor Bacillus Strain", "slate_blue", ["asporogenous", "spo0a", "fermentation", "bacillus"], {"mode": "endospore"}),
            ("bacillus_space_radiation_resilient", "Desiccation & Radiation-Resistant Spore Chassis", "terracotta", ["desiccation", "resilient", "spore", "bacillus"], {"mode": "endospore"}),
            ("bacillus_dipicolinic_acid_core", "Calcium-Dipicolinate Dehydrated Endospore Core", "dusty_plum", ["dipicolinate", "core", "cortex", "endospore"], {"mode": "endospore"}),
            ("bacillus_probiotic_spore_delivery", "Acid-Tolerant Oral Probiotic Bacillus Spore", "sage_teal", ["probiotic", "oral", "spore", "bacillus"], {"mode": "endospore"}),
            ("bacillus_cry_insecticidal_crystal", "Bacillus thuringiensis Cry Biopesticide Spore", "muted_ochre", ["biopesticide", "cry-crystal", "bacillus", "agriculture"], {"mode": "endospore"}),
            ("bacillus_subtilis_sec_secretor_host", "Bacillus subtilis SecYEG Extracellular Secretor", "sage_teal", ["bacillus", "sec-pathway", "secretion", "gras"], {"mode": "secretor"}),
            ("bacillus_licheniformis_amylase_host", "Bacillus licheniformis Industrial Amylase Factory", "muted_ochre", ["amylase", "industrial-enzyme", "bacillus", "secretion"], {"mode": "secretor"}),
            ("bacillus_subtilisin_protease_factory", "Alkaline Subtilisin Protease Secretory Bacillus", "slate_blue", ["subtilisin", "protease", "detergent-enzyme", "bacillus"], {"mode": "secretor"}),
            ("bacillus_tat_folded_protein_export", "Twin-Arginine Translocation (Tat) Folded Export", "dusty_plum", ["tat-pathway", "folded-export", "secretion", "bacillus"], {"mode": "secretor"}),
            ("bacillus_gras_endotoxin_free_host", "GRAS Endotoxin-Free Gram-Positive Secretion Host", "sage_teal", ["gras", "endotoxin-free", "gram-positive", "secretion"], {"mode": "secretor"}),
            ("bacillus_protease_ko_wb800_host", "Eight-Protease-Deficient High-Yield Bacillus Host", "terracotta", ["protease-ko", "secretion", "bacillus", "stability"], {"mode": "secretor"}),
            ("bacillus_megaterium_giant_secretor", "Bacillus megaterium Xylose-Inducible Secretor", "slate_blue", ["bmegaterium", "secretion", "xylose", "bacillus"], {"mode": "secretor"}),
            ("bacillus_riboflavin_vitamin_factory", "Engineered Riboflavin (Vitamin B2) Bacillus Host", "muted_ochre", ["riboflavin", "vitamin-b2", "fermentation", "bacillus"], {"mode": "secretor"}),
            ("bacillus_surfactin_biosurfactant", "Lipopeptide Surfactin Biosurfactant Producer", "terracotta", ["surfactin", "biosurfactant", "nrps", "bacillus"], {"mode": "secretor"}),
            ("bacillus_poly_gamma_glutamate_host", "Poly-Gamma-Glutamic Acid (PGA) Secretory Host", "dusty_plum", ["gamma-pga", "biopolymer", "secretion", "bacillus"], {"mode": "secretor"}),
            ("bacillus_hyaluronic_acid_secretor", "Biofermented Hyaluronic Acid Bacillus Chassis", "slate_blue", ["hyaluronic-acid", "biopolymer", "gras", "bacillus"], {"mode": "secretor"}),
            ("bacillus_corynebacterium_glutamate", "Corynebacterium glutamicum Amino-Acid Secretor", "sage_teal", ["corynebacterium", "glutamate", "lysine", "gram-positive"], {"mode": "secretor"}),
            ("bacillus_signal_peptide_library", "Combinatorial Signal-Peptide Secretion Screen", "muted_ochre", ["signal-peptide", "library", "secretion", "bacillus"], {"mode": "secretor"}),
        ],
    ),
    (
        "16_pseudomonas_solvent_chassis",
        "viruses-microbes",
        ["NCBITaxon:303", "GO:0015562", "GO:0019439"],
        [
            ("pseudomonas_putida_rnd_efflux_pump", "Pseudomonas putida RND Solvent-Efflux Pump", "slate_blue", ["pseudomonas", "rnd-efflux", "solvent-tolerant", "bilayer"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_ttgabc_toluene_efflux", "TtgABC Tripartite Toluene/Styrene Efflux Pump", "terracotta", ["ttgabc", "toluene", "efflux", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_cis_trans_membrane_armor", "Cis-Trans Fatty-Acid Isomerase Membrane Armor", "sage_teal", ["cis-trans", "membrane", "solvent-stress", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_butanol_tolerant_efflux", "Engineered Bio-Butanol Tolerant Efflux Chassis", "muted_ochre", ["butanol", "tolerance", "efflux", "biofuel"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_biphasic_organic_ferment", "Two-Phase Organic-Aqueous Extractive Fermentation", "dusty_plum", ["biphasic", "extractive", "solvent", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_proton_motive_antiporter", "Proton-Motive-Force Coupled RND Xenobiotic Pump", "slate_blue", ["pmf", "antiporter", "xenobiotic", "efflux"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_terpene_secretion_efflux", "Active Monoterpene/Limonene Efflux Transport", "sage_teal", ["monoterpene", "limonene", "efflux", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_phenol_resistance_pump", "Lignin-Derived Phenol Tolerant Efflux Membrane", "terracotta", ["phenol", "lignin", "tolerance", "efflux"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_outer_porin_remodeling", "Solvent-Adapted Outer-Membrane Porin Remodeling", "lab_graphite", ["porin", "outer-membrane", "remodeling", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_cardiolipin_stress_patch", "Cardiolipin-Enriched Solvent-Resistant Bilayer", "muted_ochre", ["cardiolipin", "bilayer", "stress", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_srg_efflux_biosensor", "Solvent-Inducible TtgR Efflux Regulation Loop", "dusty_plum", ["ttgr", "biosensor", "efflux", "pseudomonas"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_ionic_liquid_tolerant", "Ionic-Liquid Tolerant Biorefinery Membrane Host", "slate_blue", ["ionic-liquid", "biorefinery", "tolerance", "efflux"], {"mode": "efflux_bilayer"}),
            ("pseudomonas_kt2440_aromatic_upcycle", "Pseudomonas putida KT2440 Aromatic Upcycling", "sage_teal", ["kt2440", "pseudomonas", "aromatic", "upcycling"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_pet_plastic_bioupcycling", "PET Plastic Monomer (TPA/EG) Upcycling Chassis", "terracotta", ["pet-plastic", "terephthalate", "upcycling", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_lignin_beta_ketoadipate", "Lignin Valorization via Beta-Ketoadipate Pathway", "muted_ochre", ["lignin", "beta-ketoadipate", "muconate", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_catechol_ortho_cleavage", "Catechol 1,2-Dioxygenase Aromatic Ring Cleavage", "slate_blue", ["catechol", "dioxygenase", "aromatic", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_muconic_acid_nylon_pre", "Cis,cis-Muconic Acid Bio-Nylon Precursor Host", "dusty_plum", ["muconic-acid", "adipic-acid", "bio-nylon", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_mcl_pha_elastomer_host", "Medium-Chain-Length (mcl-PHA) Producer Strain", "sage_teal", ["mcl-pha", "bioplastic", "elastomer", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_rhamnolipid_biosurfactant", "Non-Pathogenic Rhamnolipid Biosurfactant Host", "terracotta", ["rhamnolipid", "biosurfactant", "kt2440", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_ed_emp_nadph_cycle", "Entner-Doudoroff High-NADPH Redox Chassis", "muted_ochre", ["entner-doudoroff", "nadph", "redox", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_em42_streamlined_genome", "Genome-Streamlined Flagella-Free P. putida EM42", "lab_graphite", ["em42", "streamlined", "atp-saving", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_p450_oxyfunctionalization", "Cytochrome P450 Regioselective Biocatalyst Host", "dusty_plum", ["p450", "biocatalysis", "hydroxylation", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_bioremediation_pah_degrade", "Polycyclic Aromatic Hydrocarbon Bioremediation", "slate_blue", ["bioremediation", "pah", "degradation", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_vanillin_bioconversion", "Ferulic-Acid-to-Vanillin Bioconversion Chassis", "muted_ochre", ["vanillin", "ferulic-acid", "flavor", "pseudomonas"], {"mode": "aromatic_catabolism"}),
            ("pseudomonas_styrene_oxide_epoxidation", "Enantioselective Styrene Epoxidation Whole-Cell", "sage_teal", ["epoxidation", "styrene", "chiral", "pseudomonas"], {"mode": "aromatic_catabolism"}),
        ],
    ),
    (
        "17_cyanobacteria_photo_chassis",
        "viruses-microbes",
        ["NCBITaxon:1117", "GO:0015979", "GO:0009579"],
        [
            ("cyanobacteria_synechocystis_photo_host", "Synechocystis sp. PCC 6803 Phototrophic Chassis", "sage_teal", ["cyanobacteria", "synechocystis", "phototrophic", "co2"], {}),
            ("cyanobacteria_synechococcus_2973_fast", "Fast-Growing Synechococcus UTEX 2973 Chassis", "slate_blue", ["synechococcus", "fast-growing", "cyanobacteria", "rod"], {}),
            ("cyanobacteria_synechococcus_7942_circ", "Synechococcus elongatus PCC 7942 Clock Chassis", "muted_ochre", ["synechococcus", "circadian", "cyanobacteria", "photosynthesis"], {}),
            ("cyanobacteria_thylakoid_phycobilisome", "Thylakoid Membrane & Phycobilisome Light Harvest", "sage_teal", ["thylakoid", "phycobilisome", "light-harvesting", "cyanobacteria"], {}),
            ("cyanobacteria_co2_to_sucrose_export", "Photosynthetic CO2-to-Sucrose CscB Exporter", "terracotta", ["sucrose", "cscb", "co2-capture", "cyanobacteria"], {}),
            ("cyanobacteria_co2_to_isobutanol_fuel", "Solar-Driven CO2-to-Isobutanol Biofuel Host", "muted_ochre", ["isobutanol", "solar-fuel", "co2", "cyanobacteria"], {}),
            ("cyanobacteria_co2_to_ethylene_efe", "Direct Photosynthetic Ethylene Production Host", "slate_blue", ["ethylene", "efe", "co2", "cyanobacteria"], {}),
            ("cyanobacteria_co2_to_isoprene_terpene", "Solar Isoprene & Terpenoid Cyanobacterial Host", "dusty_plum", ["isoprene", "terpene", "solar", "cyanobacteria"], {}),
            ("cyanobacteria_co2_to_phb_bioplastic", "Phototrophic CO2-to-PHB Bioplastic Producer", "sage_teal", ["phb", "bioplastic", "co2", "cyanobacteria"], {}),
            ("cyanobacteria_nitrogen_fixing_anabaena", "Diazotrophic Nitrogen-Fixing Cyanobacterial Host", "terracotta", ["nitrogen-fixation", "heterocyst", "anabaena", "cyanobacteria"], {}),
            ("cyanobacteria_solar_biohydrogen_h2", "Photobiological Solar Biohydrogen (H2) Producer", "slate_blue", ["biohydrogen", "hydrogenase", "solar", "cyanobacteria"], {}),
            ("cyanobacteria_phycocyanin_pigment_host", "High-Yield Phycocyanin Blue Pigment Producer", "slate_blue", ["phycocyanin", "spirulina", "pigment", "cyanobacteria"], {}),
            ("cyanobacteria_astaxanthin_carotenoid", "Photosynthetic Astaxanthin Carotenoid Chassis", "terracotta", ["astaxanthin", "carotenoid", "photobioreactor", "cyanobacteria"], {}),
            ("cyanobacteria_ccm_carbon_concentrating", "Carbon-Concentrating Mechanism (CCM) Bicarbonate", "sage_teal", ["ccm", "bicarbonate", "carboxysome", "cyanobacteria"], {}),
            ("cyanobacteria_electron_sink_p450", "Photosystem-I Driven Light-Powered P450 Enzyme", "dusty_plum", ["photosystem-i", "ferredoxin", "p450", "cyanobacteria"], {}),
            ("cyanobacteria_synthetic_consortium_feed", "Phototroph-Heterotroph Sucrose-Feeding Consortium", "muted_ochre", ["phototroph", "consortium", "sucrose", "cyanobacteria"], {}),
            ("cyanobacteria_saline_marine_7002_host", "Seawater-Grown Synechococcus PCC 7002 Chassis", "slate_blue", ["marine", "seawater", "pcc7002", "cyanobacteria"], {}),
            ("cyanobacteria_flue_gas_co2_capture", "Industrial Flue-Gas Direct CO2 Bioconversion", "lab_graphite", ["flue-gas", "ccus", "co2-capture", "cyanobacteria"], {}),
            ("cyanobacteria_truncated_antenna_pbr", "Truncated-Antenna High-Light Photobioreactor Strain", "muted_ochre", ["truncated-antenna", "light-penetration", "pbr", "cyanobacteria"], {}),
            ("cyanobacteria_23_butanediol_solar", "Photosynthetic 2,3-Butanediol Production Strain", "sage_teal", ["butanediol", "co2", "solar-chemical", "cyanobacteria"], {}),
            ("cyanobacteria_omega3_epa_dha_microalgae", "Photosynthetic Omega-3 Fatty Acid Microalgal Host", "terracotta", ["omega-3", "microalgae", "pufa", "phototrophic"], {}),
            ("cyanobacteria_lactic_acid_secretor", "Photosynthetic D-Lactate Secreting Cyanobacterium", "dusty_plum", ["lactate", "pla-precursor", "co2", "cyanobacteria"], {}),
            ("cyanobacteria_biofertilizer_ammonia", "Ammonia-Excreting Photosynthetic Biofertilizer", "sage_teal", ["biofertilizer", "ammonia", "nitrogen", "cyanobacteria"], {}),
            ("cyanobacteria_high_temp_thermosynech", "Thermophilic High-Temperature Phototrophic Host", "terracotta", ["thermophilic", "high-temp", "cyanobacteria", "pbr"], {}),
            ("cyanobacteria_living_photosynthetic_ink", "3D-Bioprinted Photosynthetic Living Hydrogel Cell", "slate_blue", ["living-material", "hydrogel", "photosynthetic", "cyanobacteria"], {}),
        ],
    ),
    (
        "18_methanotroph_acetogen_c1",
        "viruses-microbes",
        ["GO:0015947", "GO:0019388", "CHEBI:16183"],
        [
            ("methanotroph_ch4_gas_fermenter", "Methanotroph CH4-to-Bioproduct Gas Fermenter", "sage_teal", ["methanotroph", "methane", "c1-gas", "fermentation"], {"mode": "methanotroph"}),
            ("methanotroph_pmmo_icm_membrane", "Particulate Methane Monooxygenase (pMMO) Stacks", "slate_blue", ["pmmo", "methane", "icm", "methanotroph"], {"mode": "methanotroph"}),
            ("methanotroph_single_cell_protein_scp", "Methane-Derived Single-Cell Protein (SCP) Host", "muted_ochre", ["single-cell-protein", "methane", "feed", "methanotroph"], {"mode": "methanotroph"}),
            ("methanotroph_ch4_to_phb_bioplastic", "Biogas CH4-to-PHB Bioplastic Methanotroph", "terracotta", ["biogas", "methane", "phb", "methanotroph"], {"mode": "methanotroph"}),
            ("methanotroph_methylomicrobium_buryat", "Methylotuvimicrobium buryatense Fast C1 Host", "sage_teal", ["methylotuvimicrobium", "c1", "methane", "chassis"], {"mode": "methanotroph"}),
            ("methanotroph_ch4_to_lactate_chassis", "Methane-to-Lactic Acid Engineered Methanotroph", "dusty_plum", ["lactate", "methane", "c1-biomanufacturing", "methanotroph"], {"mode": "methanotroph"}),
            ("methanotroph_methanol_methylotroph", "Methylobacterium extorquens Methanol C1 Chassis", "slate_blue", ["methylotroph", "methanol", "c1", "bioconversion"], {"mode": "methanotroph"}),
            ("methanotroph_ecoli_synthetic_methylo", "Synthetic Methylotrophic Methanol-Utilizing E. coli", "terracotta", ["synthetic-methylotrophy", "methanol", "rump", "c1"], {"mode": "methanotroph"}),
            ("methanotroph_ch4_to_23_butanediol", "Methane-to-2,3-Butanediol Gas Bioreactor Host", "muted_ochre", ["butanediol", "methane", "methanotroph", "c1"], {"mode": "methanotroph"}),
            ("methanotroph_ch4_to_astaxanthin", "Methane-Fed Carotenoid Astaxanthin Producer", "terracotta", ["astaxanthin", "methane", "methanotroph", "pigment"], {"mode": "methanotroph"}),
            ("methanotroph_landfill_biogas_capture", "Landfill Biogas Methane Abatement Fermenter", "lab_graphite", ["landfill-gas", "methane", "abatement", "biogas"], {"mode": "methanotroph"}),
            ("methanotroph_formate_assimilation_host", "Electro-Formate Assimilating Synthetic C1 Host", "sage_teal", ["formate", "electrobiomanufacturing", "c1", "rgl"], {"mode": "methanotroph"}),
            ("acetogen_wood_ljungdahl_c1_fermenter", "Acetogen Wood-Ljungdahl Syngas C1 Fermenter", "slate_blue", ["acetogen", "wood-ljungdahl", "syngas", "c1-gas"], {"mode": "acetogen_wl"}),
            ("acetogen_clostridium_autoethanogenum", "Clostridium autoethanogenum CO-to-Ethanol Host", "muted_ochre", ["clostridium", "ethanol", "syngas", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_co2_h2_to_acetate_chassis", "Autotrophic CO2 + H2 to Acetate Acetogen", "sage_teal", ["co2", "hydrogen", "acetate", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_syngas_to_acetone_ipa", "Carbon-Negative Syngas-to-Acetone & Isopropanol", "terracotta", ["acetone", "isopropanol", "carbon-negative", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_codh_acs_enzyme_core", "CODH/ACS Bifunctional Carbon-Fixation Core", "dusty_plum", ["codh", "acs", "acetyl-coa", "wood-ljungdahl"], {"mode": "acetogen_wl"}),
            ("acetogen_syngas_to_3hb_monomer", "Steel-Mill Off-Gas to 3-Hydroxybutyrate Host", "lab_graphite", ["off-gas", "3hb", "acetogen", "ccus"], {"mode": "acetogen_wl"}),
            ("acetogen_chain_elongation_caproate", "Reverse Beta-Oxidation Caproate Chain Elongation", "muted_ochre", ["chain-elongation", "caproate", "mcca", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_two_stage_acetate_upgrade", "Two-Stage Syngas-to-Acetate-to-Lipid Process", "slate_blue", ["two-stage", "acetate", "syngas", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_cupriavidus_knallgas_h2", "Knallgas H2/O2/CO2 Autotrophic Cupriavidus Host", "sage_teal", ["knallgas", "cupriavidus", "co2", "h2"], {"mode": "acetogen_wl"}),
            ("acetogen_electromethanogenesis_cathode", "Microbial Electrosynthesis CO2-to-Acetate Host", "dusty_plum", ["electrosynthesis", "mes", "co2", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_syngas_to_butanol_hexanol", "Anaerobic Syngas-to-Butanol & Hexanol Producer", "terracotta", ["butanol", "hexanol", "syngas", "acetogen"], {"mode": "acetogen_wl"}),
            ("acetogen_monoethylene_glycol_c1", "Engineered C1-to-Monoethylene Glycol Pathway", "slate_blue", ["meg", "c1", "acetogen", "biomanufacturing"], {"mode": "acetogen_wl"}),
            ("acetogen_cell_free_syngas_biocatalysis", "Hybrid Chem-Bio CO2-to-Fuel Gas Fermenter", "muted_ochre", ["hybrid", "co2-to-fuel", "gas-fermentation", "c1"], {"mode": "acetogen_wl"}),
        ],
    ),
    (
        "19_modular_pks_nrps_assembly",
        "proteins-molecules",
        ["GO:0030639", "GO:0019184", "CHEBI:26188"],
        [
            ("pks_type1_modular_assembly_line", "Type-I Modular Polyketide Synthase (PKS) Line", "slate_blue", ["pks", "polyketide", "modular", "assembly-line"], {"modules": 3}),
            ("pks_debs_erythromycin_megasynthetase", "DEBS 6-Deoxyerythronolide B Synthase Assembly", "terracotta", ["debs", "erythromycin", "macrolide", "pks"], {"modules": 4}),
            ("pks_ks_at_acp_elongation_module", "KS-AT-ACP Polyketide Chain-Elongation Module", "sage_teal", ["ks", "at", "acp", "pks"], {"modules": 3}),
            ("pks_kr_dh_er_reductive_loop", "KR-DH-ER Beta-Carbon Reductive Loop Module", "dusty_plum", ["ketoreductase", "dehydratase", "enoylreductase", "pks"], {"modules": 4}),
            ("pks_at_domain_swap_engineering", "Acyltransferase (AT) Domain-Swap Extender Edit", "muted_ochre", ["at-swap", "malonyl-coa", "engineering", "pks"], {"modules": 3}),
            ("pks_thioesterase_macrolactonization", "Terminal Thioesterase (TE) Macrolactonization", "terracotta", ["thioesterase", "cyclization", "macrolide", "pks"], {"modules": 4}),
            ("pks_trans_at_polyketide_assembly", "Trans-AT Modular Polyketide Synthase Complex", "slate_blue", ["trans-at", "pks", "polyketide", "biosynthesis"], {"modules": 3}),
            ("pks_iterative_type2_aromatic", "Aromatic Polyketide Minimal Synthase Assembly", "muted_ochre", ["aromatic-pks", "tetracycline", "polyketide", "synthase"], {"modules": 3}),
            ("pks_fungal_hr_pks_lovastatin", "Fungal Highly Reducing PKS Assembly Line", "dusty_plum", ["hr-pks", "lovastatin", "fungal", "polyketide"], {"modules": 4}),
            ("pks_fluorinated_extender_incorporation", "Fluoro-Malonyl-CoA Engineered Polyketide Line", "sage_teal", ["fluorinated", "extender-unit", "pks", "medicinal"], {"modules": 3}),
            ("pks_short_chain_lactone_biofuel", "Engineered Truncated PKS Triacetic Acid Lactone", "terracotta", ["tal", "truncated-pks", "biochemical", "pks"], {"modules": 3}),
            ("pks_chimeric_docking_domain_pair", "Engineered Inter-Subunit PKS Docking Domains", "slate_blue", ["docking-domain", "chimeric", "pks", "combinatorial"], {"modules": 4}),
            ("nrps_c_a_t_condensation_assembly", "Non-Ribosomal Peptide Synthetase (NRPS) Line", "dusty_plum", ["nrps", "c-a-t", "peptide", "assembly-line"], {"modules": 3}),
            ("nrps_adenylation_domain_specificity", "Adenylation (A) Domain Stachelhaus Code Swap", "slate_blue", ["adenylation", "stachelhaus", "nrps", "reprogramming"], {"modules": 4}),
            ("nrps_ppant_swinging_arm_carrier", "Phosphopantetheine (Ppant) Swinging Tether Arm", "muted_ochre", ["ppant", "thiolation", "tether", "nrps"], {"modules": 3}),
            ("nrps_epimerization_d_amino_acid", "NRPS Epimerization (E) Domain D-Amino Acid", "terracotta", ["epimerization", "d-amino-acid", "nrps", "peptide"], {"modules": 4}),
            ("nrps_vancomycin_glycopeptide_line", "Glycopeptide Antibiotic NRPS Assembly Line", "sage_teal", ["glycopeptide", "antibiotic", "nrps", "biosynthesis"], {"modules": 4}),
            ("nrps_cyclosporine_n_methylation", "N-Methyltransferase Modified Cyclic Peptide NRPS", "dusty_plum", ["n-methylation", "cyclic-peptide", "nrps", "immunosuppressant"], {"modules": 3}),
            ("nrps_xut_exchange_unit_engineering", "XUT Exchange-Unit Chimeric NRPS Reprogramming", "slate_blue", ["xut", "exchange-unit", "chimeric", "nrps"], {"modules": 4}),
            ("nrps_siderophore_enterobactin_line", "Iterative Siderophore NRPS Iron-Chelator Line", "muted_ochre", ["siderophore", "enterobactin", "nrps", "chelator"], {"modules": 3}),
            ("pks_nrps_hybrid_rapamycin_line", "Hybrid PKS-NRPS Megasynthetase Assembly Line", "terracotta", ["pks-nrps", "hybrid", "rapamycin", "assembly-line"], {"modules": 4}),
            ("pks_nrps_epothilone_anticancer", "Hybrid PKS-NRPS Epothilone Natural Product Line", "dusty_plum", ["epothilone", "pks-nrps", "anticancer", "hybrid"], {"modules": 4}),
            ("pks_nrps_bleomycin_heterocycle", "Thiazole-Forming Hybrid PKS-NRPS Module", "sage_teal", ["heterocycle", "thiazole", "pks-nrps", "hybrid"], {"modules": 3}),
            ("pks_nrps_streptomyces_heterologous", "Heterologous Streptomyces BGC Expression Line", "slate_blue", ["streptomyces", "bgc", "heterologous", "pks-nrps"], {"modules": 4}),
            ("pks_nrps_combinatorial_library_gen", "Combinatorial Module-Shuffled Natural Product", "muted_ochre", ["combinatorial", "module-shuffling", "pks", "nrps"], {"modules": 3}),
        ],
    ),
    (
        "20_orthogonal_aars_ncaa",
        "dna-rna-crispr",
        ["GO:0004812", "GO:0006412", "SO:0000319"],
        [
            ("gce_orthogonal_aars_amber_uag", "Orthogonal aaRS/tRNA Amber (UAG) Code Expansion", "slate_blue", ["aars", "amber-stop", "uag", "ncaa"], {}),
            ("gce_pylrs_trnapyl_pyrrolysine", "PylRS/tRNAPyl Orthogonal Pyrrolysine System", "dusty_plum", ["pylrs", "pyrrolysine", "orthogonal", "ncaa"], {}),
            ("gce_mjtyrrs_paf_azidophenylalanine", "MjTyrRS p-Azidophenylalanine (pAzF) Click System", "terracotta", ["pazf", "azide", "click-chemistry", "aars"], {}),
            ("gce_pbpa_photo_crosslinker_ncaa", "p-Benzoyl-L-Phenylalanine (pBpa) Photo-Crosslinker", "muted_ochre", ["pbpa", "photocrosslinker", "ncaa", "aars"], {}),
            ("gce_bcn_tco_strain_promoted_click", "BCN/TCO Bioorthogonal Tetrazine-Click ncAA", "sage_teal", ["tco", "tetrazine", "bioorthogonal", "ncaa"], {}),
            ("gce_photocaged_lysine_optocontrol", "Photocaged o-Nitrobenzyl-Lysine Enzyme Switch", "dusty_plum", ["photocaged", "optogenetics", "ncaa", "lysine"], {}),
            ("gce_adc_site_specific_ncaa_drug", "Site-Specific ncAA Antibody-Drug Conjugate (ADC)", "terracotta", ["adc", "site-specific", "ncaa", "conjugation"], {}),
            ("gce_phosphoserine_seprs_ptm", "Engineered SepRS Site-Specific Phosphoserine", "slate_blue", ["phosphoserine", "seprs", "ptm", "ncaa"], {}),
            ("gce_acetyllysine_epigenetic_histone", "Genetic Encoding of N-Epsilon-Acetyllysine", "muted_ochre", ["acetyllysine", "histone", "ptm", "ncaa"], {}),
            ("gce_quadruplet_codon_4base_decode", "Quadruplet 4-Base Codon Orthogonal Ribosome", "sage_teal", ["quadruplet", "4-base-codon", "ribo-q", "gce"], {}),
            ("gce_sense_codon_reassignment_syn61", "Compressed-Code Sense Codon Reassignment (Syn61)", "slate_blue", ["syn61", "sense-codon", "reassignment", "recoded"], {}),
            ("gce_dual_amber_ochre_two_ncaa", "Dual UAG/UAA Orthogonal Two-ncAA Encoding", "dusty_plum", ["dual-ncaa", "amber", "ochre", "orthogonal"], {}),
            ("gce_rf1_deletion_high_suppression", "RF1-Deleted High-Efficiency Amber Suppression", "terracotta", ["rf1-deletion", "suppression", "amber", "ecoli"], {}),
            ("gce_unnatural_base_pair_ubp_codon", "Unnatural Base Pair (dNaM-dTPT3) Semi-Synthetic", "muted_ochre", ["ubp", "semi-synthetic", "codon", "gce"], {}),
            ("gce_fluorescent_anap_probe_ncaa", "Environment-Sensitive Fluorescent ANAP ncAA", "sage_teal", ["anap", "fluorescent-ncaa", "probe", "spectroscopy"], {}),
            ("gce_metal_chelating_bpyala_enzyme", "Bipyridyl-Alanine Artificial Metalloenzyme ncAA", "slate_blue", ["metalloenzyme", "bpyala", "catalysis", "ncaa"], {}),
            ("gce_pegylation_half_life_biologic", "Site-Specific ncAA PEGylated Therapeutic Protein", "terracotta", ["pegylation", "half-life", "biologic", "ncaa"], {}),
            ("gce_mammalian_cho_ncaa_production", "CHO-Cell Orthogonal ncAA Biomanufacturing Line", "dusty_plum", ["cho", "mammalian", "ncaa", "biomanufacturing"], {}),
            ("gce_cell_free_txtl_ncaa_synthesis", "Cell-Free TX-TL High-Yield ncAA Protein Synthesis", "sage_teal", ["cell-free", "txtl", "ncaa", "aars"], {}),
            ("gce_synthetic_auxotroph_biocontain", "ncAA-Dependent Synthetic Auxotroph Biocontainment", "muted_ochre", ["auxotrophy", "biocontainment", "ncaa", "biosafety"], {}),
            ("gce_virus_resistant_recoded_host", "Virus-Resistant Genomically Recoded Chassis", "lab_graphite", ["virus-resistant", "recoded", "gce", "chassis"], {}),
            ("gce_selenocysteine_secis_recoding", "Engineered Selenocysteine (Sec) UGA Recoding", "slate_blue", ["selenocysteine", "uga", "redox", "recoding"], {}),
            ("gce_beta_amino_acid_ribosome", "Engineered Ribosome Beta-Amino Acid Translation", "dusty_plum", ["beta-amino-acid", "ribosome-engineering", "gce", "foldamer"], {}),
            ("gce_fluorotyrosine_nmr_probe", "19F-Fluorotyrosine Protein NMR Probe Encoding", "sage_teal", ["fluorotyrosine", "19f-nmr", "ncaa", "probe"], {}),
            ("gce_mutually_orthogonal_pylrs_pair", "Mutually Orthogonal Delta-NPylRS Multi-ncAA Pair", "terracotta", ["mutually-orthogonal", "pylrs", "multi-ncaa", "gce"], {}),
        ],
    ),
]


CATALOG_SPECS.extend([
    (
        "21_pace_directed_evolution",
        "labware-assays",
        ["OBI:0000070", "GO:0040029", "EDAM:topic_3895"],
        [
            ("pace_phage_assisted_lagoon", "PACE Phage-Assisted Continuous Evolution Lagoon", "slate_blue", ["pace", "directed-evolution", "lagoon", "m13-phage"], {}),
            ("pace_chemostat_host_turbidostat", "Host-Cell Turbidostat Feeding PACE Lagoon", "sage_teal", ["turbidostat", "chemostat", "pace", "continuous"], {}),
            ("pace_mutagenesis_plasmid_mp6", "Arabinose-Inducible Mutagenesis Plasmid (MP6)", "terracotta", ["mutagenesis", "mp6", "hypermutation", "pace"], {}),
            ("pace_accessory_plasmid_giii_select", "Accessory Plasmid Gene-III Stringency Selection", "dusty_plum", ["accessory-plasmid", "giii", "selection", "pace"], {}),
            ("pace_negative_selection_giii_neg", "Counter-Selection Dominant-Negative gIII-neg PACE", "muted_ochre", ["negative-selection", "specificity", "giii-neg", "pace"], {}),
            ("pace_prance_automated_robot_array", "Automated Parallel Multi-Lagoon Evolution (PRANCE)", "slate_blue", ["prance", "automated", "parallel", "directed-evolution"], {}),
            ("pace_t7_rnap_promoter_evolution", "T7 RNA Polymerase Promoter-Specificity PACE", "sage_teal", ["t7-rnap", "promoter", "evolution", "pace"], {}),
            ("pace_base_editor_abe_cbe_evolve", "CRISPR Base-Editor Catalytic Activity PACE", "dusty_plum", ["base-editor", "crispr", "evolution", "pace"], {}),
            ("pace_protease_substrate_reprogram", "Site-Specific Protease Reprogramming via PACE", "terracotta", ["protease", "specificity", "reprogramming", "pace"], {}),
            ("pace_cas9_broad_pam_evolution", "Expanded-PAM Cas9 Variant Continuous Evolution", "slate_blue", ["cas9", "pam", "evolution", "pace"], {}),
            ("pace_aars_orthogonal_evolution", "Orthogonal aaRS High-Efficiency PACE Evolution", "muted_ochre", ["aars", "orthogonal", "evolution", "pace"], {}),
            ("pace_pance_non_continuous_passage", "Phage-Assisted Non-Continuous Evolution (PANCE)", "sage_teal", ["pance", "passage", "phage", "evolution"], {}),
            ("pace_orthorep_yeast_continuous", "Yeast OrthoRep Orthogonal Plasmid Evolution", "dusty_plum", ["orthorep", "yeast", "continuous-evolution", "dnap"], {}),
            ("pace_evolvr_crispr_targeted_mut", "EvolvR Targeted Nickase-Polymerase Evolution", "terracotta", ["evolvr", "targeted-mutagenesis", "evolution", "crispr"], {}),
            ("pace_muter_t7_deaminase_hypermut", "T7-Deaminase Locus-Specific Continuous Evolution", "muted_ochre", ["deaminase", "t7", "locus-specific", "evolution"], {}),
            ("pace_morbidostat_adaptive_drug", "Morbidostat Feedback-Controlled Adaptive Evolution", "lab_graphite", ["morbidostat", "ale", "adaptive-evolution", "continuous"], {}),
            ("pace_ale_serial_transfer_chemostat", "Adaptive Laboratory Evolution (ALE) Chemostat", "sage_teal", ["ale", "chemostat", "fitness", "evolution"], {}),
            ("pace_dilution_rate_washout_tuning", "Lagoon Flow-Rate Washout Stringency Tuning", "slate_blue", ["washout", "dilution-rate", "stringency", "pace"], {}),
            ("pace_phage_titer_bioluminescence", "Real-Time Bioluminescence Phage-Titer Monitor", "muted_ochre", ["bioluminescence", "titer", "monitor", "pace"], {}),
            ("pace_protein_protein_binding_evolve", "Two-Hybrid Protein-Binding Affinity PACE", "dusty_plum", ["two-hybrid", "affinity", "binding", "pace"], {}),
            ("pace_biosensor_tf_ligand_reprogram", "Allosteric Biosensor Ligand-Specificity PACE", "terracotta", ["biosensor", "allosteric", "evolution", "pace"], {}),
            ("pace_enzyme_thermostability_lagoon", "Elevated-Temperature Enzyme Stability Lagoon", "muted_ochre", ["thermostability", "enzyme", "evolution", "lagoon"], {}),
            ("pace_molecular_glue_degrader_pace", "Molecular-Glue Ternary Complex PACE Selection", "dusty_plum", ["molecular-glue", "ternary", "evolution", "pace"], {}),
            ("pace_antibody_scfv_affinity_evolve", "Soluble scFv Antibody Affinity-Maturation PACE", "slate_blue", ["scfv", "antibody", "affinity-maturation", "pace"], {}),
            ("pace_chaperone_folding_evolution", "Chaperone-Assisted Soluble-Folding PACE Lagoon", "sage_teal", ["chaperone", "solubility", "evolution", "pace"], {}),
        ],
    ),
    (
        "22_microdroplet_fads_screening",
        "labware-assays",
        ["OBI:0000916", "CHMO:0002820", "EDAM:topic_3361"],
        [
            ("microdroplet_fads_dep_sorter", "Microdroplet FADS Dielectrophoretic Enzyme Sorter", "slate_blue", ["fads", "microdroplet", "dep-sorting", "enzyme-screening"], {}),
            ("microdroplet_water_in_oil_emulsion", "Monodisperse Water-in-Oil Picoliter Emulsion", "sage_teal", ["emulsion", "picoliter", "droplet", "microfluidics"], {}),
            ("microdroplet_fluorogenic_enzyme_hit", "Fluorogenic Substrate Turnover Droplet Hit", "terracotta", ["fluorogenic", "enzyme-hit", "droplet", "fads"], {}),
            ("microdroplet_double_emulsion_facs", "Water-in-Oil-in-Water Double Emulsion FACS", "dusty_plum", ["double-emulsion", "facs", "droplet", "sorting"], {}),
            ("microdroplet_picoinjection_reagent", "Electro-Coalescence Droplet Picoinjection Module", "muted_ochre", ["picoinjection", "microfluidics", "droplet", "assay"], {}),
            ("microdroplet_absorbance_aads_sorter", "Absorbance-Activated Droplet Sorting (AADS)", "slate_blue", ["aads", "absorbance", "label-free", "droplet"], {}),
            ("microdroplet_mass_spec_mads_screen", "Mass-Spectrometry Activated Droplet Sorting", "lab_graphite", ["mads", "mass-spec", "label-free", "droplet"], {}),
            ("microdroplet_single_cell_secretion", "Single-Cell Secreted-Enzyme Droplet Capture", "sage_teal", ["single-cell", "secretion", "droplet", "screening"], {}),
            ("microdroplet_yeast_library_sort", "Mutant Yeast Library Ultrahigh-Throughput FADS", "muted_ochre", ["yeast", "library", "uhts", "fads"], {}),
            ("microdroplet_cell_free_ivc_droplet", "In Vitro Compartmentalization (IVC) TX-TL Droplet", "dusty_plum", ["ivc", "cell-free", "txtl", "droplet"], {}),
            ("microdroplet_directed_evolution_loop", "Million-Variant Directed Evolution Droplet Screen", "terracotta", ["directed-evolution", "library", "uhts", "droplet"], {}),
            ("microdroplet_petase_plastic_screen", "PETase Plastic-Degrading Hydrolase FADS Screen", "sage_teal", ["petase", "hydrolase", "fads", "screening"], {}),
            ("microdroplet_droplet_fusion_assay", "Paired Droplet Electro-Fusion Co-Culture Assay", "slate_blue", ["droplet-fusion", "coculture", "microfluidics", "fads"], {}),
            ("microdroplet_biosensor_strain_sort", "Whole-Cell Biosensor Metabolite-Titer Droplet Sort", "muted_ochre", ["biosensor", "metabolite", "titer", "droplet"], {}),
            ("microdroplet_agarose_gel_microbead", "Hydrogel Microbead FACS Secretion Assay", "dusty_plum", ["hydrogel-bead", "facs", "secretion", "microfluidics"], {}),
            ("microdroplet_raman_rads_sorting", "Raman-Activated Droplet Sorting (RADS)", "terracotta", ["raman", "rads", "label-free", "droplet"], {}),
            ("microdroplet_antibiotic_discovery", "Environmental Soil-Microbe Droplet Discovery", "sage_teal", ["antibiotic-discovery", "microbiome", "droplet", "screening"], {}),
            ("microdroplet_barcoded_droplet_seq", "Sequence-Function Linked Droplet Barcoding", "slate_blue", ["barcoding", "sequence-function", "droplet", "dms"], {}),
            ("microdroplet_delay_line_incubation", "On-Chip Serpentine Droplet Incubation Delay Line", "lab_graphite", ["incubation", "delay-line", "microfluidics", "droplet"], {}),
            ("microdroplet_multi_color_dual_sort", "Dual-Color Ratiometric Enantioselectivity FADS", "dusty_plum", ["ratiometric", "enantioselective", "fads", "dual-color"], {}),
            ("microdroplet_mab_secreting_bcell", "Single Antibody-Secreting Cell Droplet Assay", "terracotta", ["antibody", "b-cell", "cho", "droplet"], {}),
            ("microdroplet_surface_acoustic_saw", "Surface Acoustic Wave (SAW) Droplet Deflection", "slate_blue", ["saw", "acoustic", "droplet-sorting", "microfluidics"], {}),
            ("microdroplet_alginate_microcapsule", "Semi-Permeable Alginate Microcapsule Screening", "sage_teal", ["alginate", "microcapsule", "sorting", "screening"], {}),
            ("microdroplet_high_speed_camera_sort", "Image-Activated Morphological Droplet Sorting", "muted_ochre", ["image-activated", "morphology", "droplet", "sorting"], {}),
            ("microdroplet_syntrophic_pair_screen", "Pairwise Syntrophic Microbial Co-Culture Droplet", "dusty_plum", ["syntrophy", "coculture", "microdroplet", "screening"], {}),
        ],
    ),
    (
        "23_metabolic_fba_flux_network",
        "signaling-arrows",
        ["EDAM:operation_3660", "SBO:0000624", "GO:0008152"],
        [
            ("fba_split_pathway_stoichiometry", "Metabolic FBA Split-Pathway Stoichiometry", "slate_blue", ["fba", "stoichiometry", "metabolic-flux", "pathway"], {"mode": "split_flux"}),
            ("fba_competing_branch_knockout", "Competing Overflow-Byproduct Gene Knockout", "terracotta", ["knockout", "byproduct", "overflow", "fba"], {"mode": "split_flux"}),
            ("fba_central_carbon_pyruvate_node", "Pyruvate Node Metabolic Flux Redirection", "sage_teal", ["pyruvate", "central-carbon", "flux", "metabolic"], {"mode": "split_flux"}),
            ("fba_acetyl_coa_pull_push_block", "Push-Pull-Block Acetyl-CoA Pathway Engineering", "muted_ochre", ["acetyl-coa", "push-pull-block", "flux", "engineering"], {"mode": "split_flux"}),
            ("fba_malonyl_coa_flux_diversion", "Malonyl-CoA Flux Diversion to Polyketides", "dusty_plum", ["malonyl-coa", "polyketide", "flux", "metabolic"], {"mode": "split_flux"}),
            ("fba_shikimate_aromatic_branch", "Shikimate Pathway Aromatic Amino-Acid Flux", "slate_blue", ["shikimate", "aromatic", "flux", "metabolic"], {"mode": "split_flux"}),
            ("fba_mevalonate_terpene_flux_pull", "Mevalonate/MEP Isoprenoid Precursor Flux Pull", "sage_teal", ["mevalonate", "mep", "terpenoid", "flux"], {"mode": "split_flux"}),
            ("fba_pentose_phosphate_branch_split", "Glycolysis vs Pentose Phosphate Pathway Split", "muted_ochre", ["ppp", "glycolysis", "nadph", "flux-split"], {"mode": "split_flux"}),
            ("fba_13c_mfa_isotope_flux_tracing", "13C Metabolic Flux Analysis (13C-MFA) Tracing", "terracotta", ["13c-mfa", "isotope", "fluxomics", "pathway"], {"mode": "split_flux"}),
            ("fba_tca_cycle_anaplerotic_shunt", "Anaplerotic Glyoxylate Shunt Flux Rewiring", "dusty_plum", ["tca-cycle", "glyoxylate", "anaplerotic", "flux"], {"mode": "split_flux"}),
            ("fba_acetate_overflow_elimination", "Crabtree/Acetate Overflow Metabolism Elimination", "lab_graphite", ["acetate-overflow", "crabtree", "flux", "knockout"], {"mode": "split_flux"}),
            ("fba_cofactor_swap_flux_routing", "Engineered Pathway Carbon-Conserving Routing", "sage_teal", ["carbon-yield", "conserving", "flux", "fba"], {"mode": "split_flux"}),
            ("fba_non_oxidative_glycolysis_nog", "Non-Oxidative Glycolysis (NOG) 100% Carbon Yield", "slate_blue", ["nog", "carbon-efficiency", "acetyl-coa", "fba"], {"mode": "split_flux"}),
            ("fba_steady_state_flux_cone", "FBA Steady-State Flux Polytope Cone (Sv = 0)", "slate_blue", ["fba", "flux-cone", "polytope", "steady-state"], {"mode": "flux_cone"}),
            ("fba_optknock_growth_coupled_cone", "OptKnock Growth-Coupled Production Envelope", "sage_teal", ["optknock", "growth-coupled", "pareto", "fba"], {"mode": "flux_cone"}),
            ("fba_flux_variability_analysis_fva", "Flux Variability Analysis (FVA) Feasible Bounds", "dusty_plum", ["fva", "bounds", "constraint-based", "fba"], {"mode": "flux_cone"}),
            ("fba_moma_knockout_projection", "MOMA Minimization of Metabolic Adjustment", "terracotta", ["moma", "knockout", "projection", "fba"], {"mode": "flux_cone"}),
            ("fba_pfba_parsimonious_enzyme_cost", "Parsimonious FBA (pFBA) Minimal Total Flux", "muted_ochre", ["pfba", "parsimonious", "proteome", "fba"], {"mode": "flux_cone"}),
            ("fba_ecmodel_enzyme_constrained", "Enzyme-Constrained GEM (ecGEM) Allocation Cone", "slate_blue", ["ecgem", "enzyme-constrained", "proteome", "fba"], {"mode": "flux_cone"}),
            ("fba_dynamic_dfba_fedbatch_trajectory", "Dynamic FBA (dFBA) Fed-Batch Flux Envelope", "sage_teal", ["dfba", "dynamic", "fed-batch", "modeling"], {"mode": "flux_cone"}),
            ("fba_elementary_flux_modes_efm", "Elementary Flux Modes (EFM) Convex Decomposition", "dusty_plum", ["efm", "convex", "stoichiometry", "fba"], {"mode": "flux_cone"}),
            ("fba_thermodynamic_tfa_gibbs_cone", "Thermodynamic Flux Analysis (TFA) Gibbs Cone", "terracotta", ["tfa", "thermodynamics", "gibbs", "fba"], {"mode": "flux_cone"}),
            ("fba_pareto_biomass_vs_titer", "Biomass-vs-Product Pareto Optimality Frontier", "muted_ochre", ["pareto", "biomass", "yield", "fba"], {"mode": "flux_cone"}),
            ("fba_community_steadycom_consortium", "Community FBA (SteadyCom) Consortium Flux Cone", "lab_graphite", ["steadycom", "community-fba", "consortium", "modeling"], {"mode": "flux_cone"}),
            ("fba_optforce_up_down_targets", "OptForce Flux-Interventions Target Envelope", "slate_blue", ["optforce", "targets", "strain-design", "fba"], {"mode": "flux_cone"}),
        ],
    ),
    (
        "24_cofactor_redox_balancing",
        "proteins-molecules",
        ["CHEBI:16474", "CHEBI:15422", "GO:0055114"],
        [
            ("cofactor_nadph_nadp_regeneration", "NADPH / NADP+ Enzymatic Redox Regeneration Loop", "sage_teal", ["nadph", "redox", "cofactor", "regeneration"], {}),
            ("cofactor_nadh_nad_balance_cycle", "NADH / NAD+ Fermentative Redox Balancing Cycle", "slate_blue", ["nadh", "nad", "redox-balance", "fermentation"], {}),
            ("cofactor_atp_adp_energy_shuttle", "ATP / ADP Bioenergetic Phosphorylation Shuttle", "muted_ochre", ["atp", "adp", "energy", "phosphorylation"], {}),
            ("cofactor_pntab_transhydrogenase", "Membrane PntAB NADH-to-NADPH Transhydrogenase", "dusty_plum", ["pntab", "transhydrogenase", "nadph", "redox"], {}),
            ("cofactor_g6pdh_zwf_nadph_engine", "G6PDH (Zwf) Pentose-Phosphate NADPH Generator", "sage_teal", ["g6pdh", "zwf", "nadph", "ppp"], {}),
            ("cofactor_formate_dehydrogenase_fdh", "Formate Dehydrogenase (FDH) Irreversible NADH Loop", "slate_blue", ["fdh", "formate", "nadh", "biocatalysis"], {}),
            ("cofactor_phosphite_dehydrogenase", "Phosphite Dehydrogenase (PTDH) NADPH Recycling", "terracotta", ["ptdh", "phosphite", "nadph", "recycling"], {}),
            ("cofactor_gapn_non_phosphorylating", "Non-Phosphorylating GapN NADPH-Generating Glycolysis", "muted_ochre", ["gapn", "nadph", "glycolysis", "cofactor"], {}),
            ("cofactor_enzyme_specificity_swap", "Dehydrogenase NADH-to-NADPH Cofactor Swap", "dusty_plum", ["cofactor-swap", "protein-engineering", "nadph", "nadh"], {}),
            ("cofactor_polyphosphate_kinase_ppk", "Polyphosphate Kinase (PPK) Cell-Free ATP Recycling", "muted_ochre", ["ppk", "polyphosphate", "atp-regeneration", "cell-free"], {}),
            ("cofactor_creatine_kinase_atp_cycle", "Phosphocreatine / Acetate Kinase ATP Regeneration", "slate_blue", ["acetate-kinase", "atp", "regeneration", "txtl"], {}),
            ("cofactor_acetyl_coa_coa_sh_shuttle", "Coenzyme-A (CoA-SH / Acetyl-CoA) Acyl Shuttle", "terracotta", ["acetyl-coa", "coenzyme-a", "acyl-shuttle", "metabolic"], {}),
            ("cofactor_sam_methylation_cycle", "S-Adenosylmethionine (SAM) Methyl-Donor Cycle", "dusty_plum", ["sam", "methylation", "cofactor-cycle", "biosynthesis"], {}),
            ("cofactor_fadh2_flavin_redox_loop", "FAD / FADH2 Flavoenzyme Monooxygenase Loop", "muted_ochre", ["flavin", "fadh2", "monooxygenase", "redox"], {}),
            ("cofactor_ferredoxin_redox_relay", "Ferredoxin / FNR Photosynthetic Electron Relay", "sage_teal", ["ferredoxin", "fnr", "electron-transfer", "redox"], {}),
            ("cofactor_nmn_biomimetic_orthogonal", "Orthogonal NMN+ Biomimetic Non-Natural Cofactor", "dusty_plum", ["nmn", "biomimetic", "orthogonal-cofactor", "redox"], {}),
            ("cofactor_water_forming_nox_sink", "Water-Forming NADH Oxidase (NoxE) Electron Sink", "slate_blue", ["noxe", "electron-sink", "nadh", "oxidation"], {}),
            ("cofactor_anaerobic_redox_neutral", "Anaerobic Redox-Neutral Stoichiometric Pathway", "sage_teal", ["anaerobic", "redox-neutral", "stoichiometry", "yield"], {}),
            ("cofactor_p450_nadph_coupling_loop", "Cytochrome P450-CPR NADPH Electron Coupling", "terracotta", ["p450", "cpr", "nadph", "biocatalysis"], {}),
            ("cofactor_electrochemical_cathode_nad", "Electro-Enzymatic Direct NADH Regeneration Loop", "slate_blue", ["electro-enzymatic", "nadh", "cathode", "regeneration"], {}),
            ("cofactor_photocatalytic_nadph_regen", "Light-Driven Photocatalytic NADPH Regeneration", "muted_ochre", ["photocatalysis", "nadph", "solar", "cofactor"], {}),
            ("cofactor_glutathione_gsh_oxidative", "Glutathione (GSH / GSSG) Oxidative-Stress Buffer", "sage_teal", ["glutathione", "gsh", "oxidative-stress", "redox"], {}),
            ("cofactor_heme_biosynthesis_balance", "Rate-Limiting Heme-Cofactor Supply Balancing", "terracotta", ["heme", "prosthetic-group", "cofactor", "balance"], {}),
            ("cofactor_thiamine_plp_catalytic", "PLP / TPP Coenzyme Transaminase Recycling Loop", "dusty_plum", ["plp", "transaminase", "cofactor", "biocatalysis"], {}),
            ("cofactor_cell_free_purge_valve", "Cell-Free Molecular Purge-Valve NADPH Balance", "lab_graphite", ["purge-valve", "cell-free", "nadph", "balance"], {}),
        ],
    ),
    (
        "25_dynamic_biosensor_valve",
        "signaling-arrows",
        ["GO:0019220", "SBO:0000170", "SBOL3"],
        [
            ("valve_dynamic_biosensor_feedback", "Dynamic Biosensor Feedback-Control Metabolite Valve", "slate_blue", ["dynamic-control", "biosensor", "metabolite-valve", "feedback"], {}),
            ("valve_fapr_malonyl_coa_oscillator", "FapR Malonyl-CoA Dynamic Pathway Controller", "terracotta", ["fapr", "malonyl-coa", "dynamic-control", "biosensor"], {}),
            ("valve_fadr_acyl_coa_fatty_acid", "FadR Acyl-CoA Dynamic Fatty-Acid Production Valve", "muted_ochre", ["fadr", "acyl-coa", "fatty-acid", "valve"], {}),
            ("valve_lysg_lysine_export_valve", "LysG/LysE L-Lysine Dynamic Export Feedback Valve", "sage_teal", ["lysg", "lysine", "amino-acid", "biosensor"], {}),
            ("valve_fpp_toxic_intermediate_valve", "FPP-Sensing Toxic Intermediate Dynamic Valve", "dusty_plum", ["fpp", "terpenoid", "toxicity", "dynamic-valve"], {}),
            ("valve_glns_nitrogen_starvation", "Nitrogen-Depletion Autonomous Production Valve", "slate_blue", ["nitrogen", "starvation", "two-stage", "valve"], {}),
            ("valve_phosphate_depletion_switch", "Phosphate-Depletion Two-Stage Metabolic Valve", "sage_teal", ["phosphate", "depletion", "two-stage", "valve"], {}),
            ("valve_crispri_dynamic_growth_valve", "Biosensor-Driven CRISPRi Dynamic Metabolic Valve", "terracotta", ["crispri", "dynamic-valve", "growth-switch", "metabolic"], {}),
            ("valve_degron_proteolytic_valve", "Inducible ClpXP Proteolytic Enzyme-Degradation Valve", "dusty_plum", ["degron", "proteolysis", "metabolic-valve", "fast"], {}),
            ("valve_dual_negative_feedforward", "Negative-Feedback + Feedforward Metabolite Valve", "slate_blue", ["feedforward", "negative-feedback", "homeostasis", "valve"], {}),
            ("valve_muconate_catm_biosensor", "CatM cis,cis-Muconate Allosteric Feedback Valve", "muted_ochre", ["catm", "muconate", "biosensor", "valve"], {}),
            ("valve_naringenin_fder_flavonoid", "FdeR Naringenin Flavonoid Biosensor Controller", "sage_teal", ["fder", "naringenin", "flavonoid", "biosensor"], {}),
            ("valve_shikimate_aromatics_sensor", "Shikimate-Responsive Aromatic Pathway Valve", "terracotta", ["shikimate", "aromatics", "biosensor", "valve"], {}),
            ("valve_citrate_tca_throttle_valve", "TCA-Cycle Citrate Synthase Dynamic Throttle Valve", "dusty_plum", ["citrate-synthase", "glta", "throttle", "valve"], {}),
            ("valve_pfka_glycolysis_dynamic_gate", "PFK-1 Glycolytic Flux Dynamic Control Valve", "slate_blue", ["pfka", "glycolysis", "dynamic-control", "valve"], {}),
            ("valve_pyruvate_pdh_bypass_valve", "Pyruvate-Sensing PdhR Dynamic Flux Valve", "muted_ochre", ["pdhr", "pyruvate", "flux", "valve"], {}),
            ("valve_burden_feedback_controller", "Host Cellular-Burden Feedback Rescue Controller", "terracotta", ["burden", "ribosome-load", "feedback", "controller"], {}),
            ("valve_antithetic_integral_control", "Antithetic Integral Feedback Homeostasis Circuit", "dusty_plum", ["antithetic", "integral-control", "robust", "homeostasis"], {}),
            ("valve_quorum_metabolic_valve", "Quorum-Sensing Autonomous Metabolic Valve", "sage_teal", ["quorum", "autonomous", "metabolic-valve", "titer"], {}),
            ("valve_temperature_dynamic_valve", "Cold-Shift Thermal Bioprocess Metabolic Valve", "slate_blue", ["thermal-shift", "two-stage", "metabolic-valve", "bioprocess"], {}),
            ("valve_oxygen_fnr_microaerobic_valve", "FNR Dissolved-Oxygen Microaerobic Pathway Valve", "lab_graphite", ["fnr", "oxygen", "microaerobic", "valve"], {}),
            ("valve_ph_acid_stress_homeostasis", "Acid-Stress Responsive pH-Protection Valve", "terracotta", ["ph-stress", "acid-tolerance", "biosensor", "valve"], {}),
            ("valve_yeast_gal_glucose_valve", "Glucose-Depletion Yeast GAL Dynamic Valve", "muted_ochre", ["yeast", "glucose-depletion", "gal-promoter", "valve"], {}),
            ("valve_population_quality_control", "Biosensor-Coupled Addiction Quality-Control Valve", "sage_teal", ["population-qc", "cheater-suppression", "biosensor", "valve"], {}),
            ("valve_riboswitch_metabolic_throttle", "Ligand-Binding Riboswitch Metabolic Throttle", "dusty_plum", ["riboswitch", "metabolite", "throttle", "valve"], {}),
        ],
    ),
    (
        "26_stirred_tank_bioreactor",
        "labware-assays",
        ["OBI:0000402", "CHMO:0002804", "EDAM:topic_3307"],
        [
            ("bioreactor_fedbatch_stirred_tank", "Fed-Batch Stirred-Tank Bioreactor (Rushton Impellers)", "slate_blue", ["bioreactor", "stirred-tank", "fed-batch", "rushton"], {"impellers": 2}),
            ("bioreactor_triple_rushton_microbial", "High-kLa Triple-Rushton Microbial Fermenter", "sage_teal", ["fermenter", "triple-impeller", "kla", "microbial"], {"impellers": 3}),
            ("bioreactor_pitched_blade_mammalian", "Low-Shear Pitched-Blade Mammalian Bioreactor", "dusty_plum", ["mammalian", "low-shear", "cho", "bioreactor"], {"impellers": 2}),
            ("bioreactor_benchtop_glass_vessel", "Benchtop Autoclavable Glass Stirred Bioreactor", "slate_blue", ["benchtop", "glass", "bioreactor", "process-dev"], {"impellers": 2}),
            ("bioreactor_single_use_sub_2000l", "2,000 L Single-Use Stirred-Tank Bioreactor (SUB)", "sage_teal", ["single-use", "sub", "2000l", "biomanufacturing"], {"impellers": 2}),
            ("bioreactor_stainless_steel_sip_cip", "Stainless-Steel SIP/CIP GMP Production Fermenter", "lab_graphite", ["stainless-steel", "sip", "cip", "gmp"], {"impellers": 3}),
            ("bioreactor_exponential_fedbatch", "Exponential Glucose-Feed Fed-Batch Bioreactor", "muted_ochre", ["exponential-feed", "fed-batch", "high-density", "bioreactor"], {"impellers": 2}),
            ("bioreactor_do_stat_oxygen_cascade", "DO-Stat Dissolved-Oxygen Cascade Controller", "terracotta", ["do-stat", "dissolved-oxygen", "cascade", "bioreactor"], {"impellers": 2}),
            ("bioreactor_ph_stat_acid_base_loop", "pH-Stat Automated Acid/Base Titration Fermenter", "slate_blue", ["ph-stat", "titration", "probe", "bioreactor"], {"impellers": 2}),
            ("bioreactor_chemostat_continuous_str", "Continuous Stirred-Tank Chemostat Bioreactor", "sage_teal", ["chemostat", "continuous", "steady-state", "bioreactor"], {"impellers": 2}),
            ("bioreactor_parallel_microbioreactor", "Automated High-Throughput Parallel Microbioreactor", "dusty_plum", ["microbioreactor", "parallel", "scale-down", "doe"], {"impellers": 2}),
            ("bioreactor_seed_train_n_minus_1", "High-Density N-1 Intensified Seed-Train Vessel", "muted_ochre", ["seed-train", "n-1", "intensified", "bioreactor"], {"impellers": 2}),
            ("bioreactor_scale_down_two_compart", "Industrial Scale-Down Gradient Simulator Vessel", "lab_graphite", ["scale-down", "mixing-time", "gradient", "bioreactor"], {"impellers": 3}),
            ("bioreactor_microsparger_oxygen_mass", "Sintered Micro-Sparger High-OTR Bioreactor", "slate_blue", ["microsparger", "otr", "aeration", "bioreactor"], {"impellers": 3}),
            ("bioreactor_baffle_jacket_thermal", "Jacketed Baffled Heat-Transfer Fermenter", "terracotta", ["cooling-jacket", "baffles", "thermal", "bioreactor"], {"impellers": 3}),
            ("bioreactor_offgas_ms_rq_monitor", "Off-Gas Mass-Spec Respiratory Quotient (RQ) Vessel", "dusty_plum", ["off-gas", "rq", "pat", "bioreactor"], {"impellers": 2}),
            ("bioreactor_raman_pat_inline_probe", "Inline Raman Spectroscopy PAT Bioreactor Probe", "sage_teal", ["raman", "pat", "inline-probe", "bioreactor"], {"impellers": 2}),
            ("bioreactor_capacitance_biomass_probe", "Dielectric Capacitance Viable-Biomass Probe Vessel", "muted_ochre", ["capacitance", "biomass-probe", "pat", "bioreactor"], {"impellers": 2}),
            ("bioreactor_antifoam_mechanical_break", "Antifoam-Controlled High-Aeration Fermenter", "lab_graphite", ["antifoam", "foam-breaker", "aeration", "bioreactor"], {"impellers": 3}),
            ("bioreactor_anaerobic_n2_sparged", "Anaerobic Nitrogen-Sparged Clostridium Fermenter", "slate_blue", ["anaerobic", "nitrogen-sparge", "fermenter", "bioreactor"], {"impellers": 2}),
            ("bioreactor_pressurized_gas_ferment", "Elevated-Pressure High-Gas-Solubility Fermenter", "terracotta", ["pressurized", "gas-fermentation", "kla", "bioreactor"], {"impellers": 3}),
            ("bioreactor_methanol_fed_pichia_str", "Methanol-Sensor Controlled Pichia Fermenter", "sage_teal", ["pichia", "methanol-probe", "fed-batch", "bioreactor"], {"impellers": 3}),
            ("bioreactor_microcarrier_adherent_str", "Microcarrier Suspension Adherent-Cell Bioreactor", "dusty_plum", ["microcarrier", "adherent", "viral-vector", "bioreactor"], {"impellers": 2}),
            ("bioreactor_magnetic_levitating_imp", "Bottom-Driven Magnetic-Coupled Impeller Vessel", "lab_graphite", ["magnetic-impeller", "aseptic", "low-shear", "bioreactor"], {"impellers": 2}),
            ("bioreactor_digital_twin_mpc_vessel", "Digital-Twin Model-Predictive Bioreactor Control", "slate_blue", ["digital-twin", "mpc", "soft-sensor", "bioreactor"], {"impellers": 2}),
        ],
    ),
    (
        "27_airlift_tubular_photobioreactor",
        "labware-assays",
        ["OBI:0000402", "GO:0015979", "EDAM:topic_3307"],
        [
            ("pbr_tubular_serpentine_solar_loop", "Serpentine Tubular Glass Photobioreactor Loop", "sage_teal", ["photobioreactor", "tubular", "solar", "microalgae"], {"mode": "tubular_loop"}),
            ("pbr_degasser_o2_stripping_loop", "Tubular Photobioreactor with O2 Degasser Column", "slate_blue", ["degasser", "o2-stripping", "tubular", "photobioreactor"], {"mode": "tubular_loop"}),
            ("pbr_led_artificial_lit_tubular", "LED-Lit Indoor Tubular Photobioreactor Loop", "muted_ochre", ["led", "tubular", "photobioreactor", "cyanobacteria"], {"mode": "tubular_loop"}),
            ("pbr_helical_coil_photobioreactor", "Helical-Coil Compact Tubular Photobioreactor", "sage_teal", ["helical", "coil", "photobioreactor", "light"], {"mode": "tubular_loop"}),
            ("pbr_flat_panel_alveolar_reactor", "High-Surface-Area Multi-Channel Photobioreactor", "slate_blue", ["flat-panel", "light-path", "photobioreactor", "algae"], {"mode": "tubular_loop"}),
            ("pbr_flue_gas_co2_sparged_loop", "Flue-Gas CO2-Fed Industrial Photobioreactor", "lab_graphite", ["flue-gas", "co2-capture", "photobioreactor", "ccus"], {"mode": "tubular_loop"}),
            ("pbr_astaxanthin_red_phase_tubular", "Two-Stage Carotenoid Stress Photobioreactor", "terracotta", ["astaxanthin", "stress-phase", "tubular", "pbr"], {"mode": "tubular_loop"}),
            ("pbr_biohydrogen_anaerobic_loop", "Sulfur-Deprived Biohydrogen Photobioreactor", "dusty_plum", ["biohydrogen", "h2", "photobioreactor", "anaerobic"], {"mode": "tubular_loop"}),
            ("pbr_wastewater_phycoremediation", "Nutrient-Recovery Wastewater Photobioreactor", "sage_teal", ["phycoremediation", "wastewater", "nitrogen", "pbr"], {"mode": "tubular_loop"}),
            ("pbr_pulsed_flashing_light_loop", "Flashing-Light High-Efficiency Photobioreactor", "muted_ochre", ["flashing-light", "photosynthesis", "tubular", "pbr"], {"mode": "tubular_loop"}),
            ("pbr_temperature_controlled_fence", "Manifold Fence-Array Outdoor Photobioreactor", "slate_blue", ["manifold", "outdoor", "tubular", "photobioreactor"], {"mode": "tubular_loop"}),
            ("pbr_self_cleaning_bead_tubular", "Biofouling-Resistant Scoured Tubular Reactor", "lab_graphite", ["anti-fouling", "tubular", "continuous", "pbr"], {"mode": "tubular_loop"}),
            ("pbr_space_life_support_eclss", "Closed-Loop Space Life-Support Photobioreactor", "dusty_plum", ["eclss", "o2-generation", "space", "photobioreactor"], {"mode": "tubular_loop"}),
            ("airlift_internal_draft_tube_reactor", "Internal-Loop Draft-Tube Airlift Bioreactor", "slate_blue", ["airlift", "draft-tube", "riser", "downcomer"], {"mode": "airlift_draft"}),
            ("airlift_low_shear_filamentous_fungi", "Low-Shear Airlift Bioreactor for Mycelial Fungi", "muted_ochre", ["airlift", "fungi", "mycelium", "low-shear"], {"mode": "airlift_draft"}),
            ("airlift_bubble_column_gas_ferment", "Tall Bubble-Column Syngas Airlift Fermenter", "sage_teal", ["bubble-column", "syngas", "airlift", "gas-fermentation"], {"mode": "airlift_draft"}),
            ("airlift_plant_cell_suspension_vessel", "Shear-Sensitive Plant-Cell Airlift Bioreactor", "sage_teal", ["plant-cell", "taxol", "airlift", "low-shear"], {"mode": "airlift_draft"}),
            ("airlift_mammalian_bubble_free", "Airlift Hydrodynamic-Circulation Bioreactor", "dusty_plum", ["airlift", "circulation", "low-shear", "bioreactor"], {"mode": "airlift_draft"}),
            ("airlift_ch4_u_loop_methanotroph", "High-Mass-Transfer Loop Gas-Lift Bioreactor", "terracotta", ["u-loop", "methanotroph", "gas-lift", "airlift"], {"mode": "airlift_draft"}),
            ("airlift_phototrophic_column_pbr", "Light-Driven Annular Airlift Photobioreactor", "sage_teal", ["annular", "airlift", "photobioreactor", "algae"], {"mode": "airlift_draft"}),
            ("airlift_external_loop_recirculation", "External-Loop Hydrostatic Airlift Bioreactor", "slate_blue", ["external-loop", "airlift", "hydrostatic", "mixing"], {"mode": "airlift_draft"}),
            ("airlift_solid_liquid_three_phase", "Three-Phase Immobilized-Bead Airlift Reactor", "lab_graphite", ["three-phase", "immobilized", "fluidized", "airlift"], {"mode": "airlift_draft"}),
            ("airlift_single_cell_protein_tower", "Continuous Single-Cell Protein Airlift Tower", "muted_ochre", ["scp", "airlift-tower", "continuous", "protein"], {"mode": "airlift_draft"}),
            ("airlift_nitrification_wastewater", "Aerobic Biofilm-Carrier Airlift Bioreactor", "slate_blue", ["biofilm", "airlift", "wastewater", "aeration"], {"mode": "airlift_draft"}),
            ("airlift_sparger_gas_holdup_control", "Fine-Bubble Gas-Holdup Optimized Airlift Vessel", "terracotta", ["gas-holdup", "sparger", "kla", "airlift"], {"mode": "airlift_draft"}),
        ],
    ),
    (
        "28_wave_rocking_bioreactor",
        "labware-assays",
        ["OBI:0000402", "CLO:0000031", "EDAM:topic_3307"],
        [
            ("wave_single_use_rocking_bioreactor", "Single-Use Rocking Wave Bioreactor Pillow Bag", "slate_blue", ["wave-bioreactor", "single-use", "rocking", "pillow-bag"], {}),
            ("wave_seed_expansion_cho_bag", "CHO Seed-Train Expansion Rocking Wave Bag", "sage_teal", ["seed-train", "cho", "wave-bioreactor", "expansion"], {}),
            ("wave_car_t_cell_therapy_rocker", "Closed-System CAR-T Cell Therapy Wave Bioreactor", "terracotta", ["car-t", "cell-therapy", "closed-system", "wave"], {}),
            ("wave_perfusion_floating_filter_bag", "Internal Perfusion-Filter Rocking Wave Bag", "dusty_plum", ["perfusion", "filter-bag", "wave-bioreactor", "continuous"], {}),
            ("wave_optical_do_ph_patch_bag", "Non-Invasive Optical DO/pH Patch Wave Bioreactor", "muted_ochre", ["optical-sensor", "do-ph-patch", "single-use", "wave"], {}),
            ("wave_dual_bag_parallel_rocker", "Dual-Chamber Parallel Rocking Bioreactor Platform", "slate_blue", ["parallel", "dual-bag", "rocking", "bioreactor"], {}),
            ("wave_low_shear_stem_cell_aggregate", "Low-Shear iPSC Spheroid Rocking Wave Bioreactor", "dusty_plum", ["ipsc", "spheroid", "low-shear", "wave-bioreactor"], {}),
            ("wave_insect_sf9_baculovirus_bag", "Insect Sf9/Baculovirus Expression Wave Bioreactor", "sage_teal", ["sf9", "baculovirus", "wave-bioreactor", "protein"], {}),
            ("wave_high_tilt_angle_oxygenation", "High-Tilt-Angle Surface-Aeration Wave Mixing", "terracotta", ["tilt-angle", "oxygenation", "wave-mixing", "kla"], {}),
            ("wave_heated_baseplate_thermal_bag", "Heated-Tray PID Temperature-Controlled Wave Bag", "muted_ochre", ["heated-tray", "temperature", "wave-bioreactor", "single-use"], {}),
            ("wave_load_cell_gravimetric_feed", "Gravimetric Load-Cell Automated Wave Feed", "lab_graphite", ["load-cell", "gravimetric", "fed-batch", "wave"], {}),
            ("wave_sterile_tube_weld_manifold", "Aseptic Tube-Welded Single-Use Wave Manifold", "slate_blue", ["aseptic", "tube-weld", "closed-process", "wave"], {}),
            ("wave_2d_rocking_orbital_hybrid", "2D-Rocking Bi-Axial Wave Mixing Bioreactor", "sage_teal", ["2d-rocking", "mixing", "wave-bioreactor", "single-use"], {}),
            ("wave_autologous_til_expansion", "Autologous TIL Expansion Closed Wave Bioreactor", "terracotta", ["til", "autologous", "immunotherapy", "wave"], {}),
            ("wave_nk_cell_allogeneic_wave_bag", "Allogeneic NK-Cell Expansion Rocking Bioreactor", "dusty_plum", ["nk-cell", "allogeneic", "cell-therapy", "wave"], {}),
            ("wave_hek293_lentivirus_production", "HEK293 Viral-Vector Production Wave Bioreactor", "slate_blue", ["hek293", "lentivirus", "viral-vector", "wave"], {}),
            ("wave_microcarrier_vaccine_rocker", "Microcarrier Adherent-Cell Rocking Wave Bag", "muted_ochre", ["microcarrier", "vaccine", "vero", "wave-bioreactor"], {}),
            ("wave_exhaust_condenser_filter_bag", "Heated Exhaust-Vent Condenser Wave Bioreactor", "lab_graphite", ["exhaust-filter", "vent", "sterile", "wave-bioreactor"], {}),
            ("wave_co2_overlay_gas_mixer_bag", "CO2/O2 Headspace Overlay-Gas Wave Bioreactor", "sage_teal", ["headspace", "co2-overlay", "gas-mixer", "wave"], {}),
            ("wave_plant_hairy_root_rocker", "Plant Hairy-Root Secondary-Metabolite Wave Bag", "sage_teal", ["hairy-root", "plant-biotech", "wave-bioreactor", "low-shear"], {}),
            ("wave_hybridoma_mab_benchtop_bag", "Hybridoma Monoclonal Antibody Rocking Wave Bag", "slate_blue", ["hybridoma", "mab", "single-use", "wave"], {}),
            ("wave_needleless_sampling_port_bag", "Aseptic Needleless Sampling-Port Wave Bag", "terracotta", ["sampling-port", "aseptic", "qc", "wave-bioreactor"], {}),
            ("wave_scale_up_50l_200l_pillow", "200 L Pilot-Scale Rocking Wave Bioreactor", "dusty_plum", ["pilot-scale", "200l", "wave-bioreactor", "single-use"], {}),
            ("wave_bubble_free_surface_transfer", "Bubble-Free Foam-Free Surface-Mass-Transfer Bag", "muted_ochre", ["bubble-free", "foam-free", "mass-transfer", "wave"], {}),
            ("wave_gmp_gamma_irradiated_film", "Gamma-Irradiated Low-Extractable Wave Film Bag", "lab_graphite", ["gamma-irradiated", "gmp", "single-use", "wave"], {}),
        ],
    ),
    (
        "29_continuous_perfusion_atf",
        "labware-assays",
        ["OBI:0000402", "CHMO:0001640", "EDAM:topic_3307"],
        [
            ("perfusion_atf_hollow_fiber_retention", "Continuous Perfusion ATF Cell-Retention Filter", "slate_blue", ["atf", "perfusion", "hollow-fiber", "cell-retention"], {}),
            ("perfusion_atf_diaphragm_pump_cycle", "Alternating Diaphragm-Pump Backflush ATF Cycle", "terracotta", ["diaphragm-pump", "backflush", "atf", "anti-fouling"], {}),
            ("perfusion_high_density_100m_cells", "Ultra-High-Density (>100M cells/mL) ATF Perfusion", "sage_teal", ["high-density", "perfusion", "cho", "atf"], {}),
            ("perfusion_steady_state_cell_bleed", "Steady-State Continuous Cell-Bleed Perfusion Loop", "dusty_plum", ["cell-bleed", "steady-state", "continuous", "perfusion"], {}),
            ("perfusion_n_minus_1_intensified", "N-1 Perfusion Intensified Seed-Train Bioreactor", "muted_ochre", ["n-1-perfusion", "intensified", "seed-train", "atf"], {}),
            ("perfusion_tff_recirculation_retention", "Unidirectional TFF Hollow-Fiber Cell Retention", "slate_blue", ["tff-perfusion", "hollow-fiber", "retention", "continuous"], {}),
            ("perfusion_microfiltration_02um_sieving", "0.2 um Microfiltration High-Sieving ATF Module", "sage_teal", ["microfiltration", "sieving", "protein-passage", "atf"], {}),
            ("perfusion_ultrafiltration_concentrate", "Ultrafiltration In-Vessel Product-Retention ATF", "terracotta", ["ultrafiltration", "concentration", "perfusion", "atf"], {}),
            ("perfusion_labile_enzyme_low_rt", "Low-Residence-Time Labile-Biologic Perfusion", "dusty_plum", ["labile-protein", "low-residence-time", "perfusion", "atf"], {}),
            ("perfusion_single_use_atf_assembly", "Gamma-Sterilized Single-Use ATF Perfusion Module", "lab_graphite", ["single-use", "atf", "disposable", "perfusion"], {}),
            ("perfusion_integrated_capture_pcc", "Perfusion-Coupled Periodic Counter-Current Capture", "slate_blue", ["pcc", "integrated-continuous", "perfusion", "atf"], {}),
            ("perfusion_cspr_media_optimization", "Cell-Specific Perfusion Rate (CSPR) Control Loop", "muted_ochre", ["cspr", "vvd", "media-feed", "perfusion"], {}),
            ("perfusion_tmp_fouling_monitor", "Transmembrane-Pressure (TMP) ATF Fouling Monitor", "terracotta", ["tmp", "fouling", "monitoring", "atf"], {}),
            ("perfusion_acoustic_cell_retention", "Standing-Wave Acoustic Perfusion Cell Retention", "dusty_plum", ["acoustic-filter", "cell-retention", "perfusion", "membrane-free"], {}),
            ("perfusion_inclined_settler_lamella", "Gravity Inclined-Settler Perfusion Cell Retention", "lab_graphite", ["inclined-settler", "gravity", "perfusion", "retention"], {}),
            ("perfusion_spin_filter_internal", "Internal Rotating Spin-Filter Perfusion Vessel", "sage_teal", ["spin-filter", "perfusion", "retention", "bioreactor"], {}),
            ("perfusion_dynamic_vvd_ramping", "Dynamic Biomass-Proportional VVD Perfusion Ramp", "slate_blue", ["vvd", "capacitance", "dynamic-perfusion", "atf"], {}),
            ("perfusion_dual_redundant_atf_skid", "Redundant Dual-ATFs Continuous 60-Day Perfusion", "sage_teal", ["redundant", "long-duration", "continuous", "atf"], {}),
            ("perfusion_bispecific_low_aggregate", "Low-Aggregate Continuous Perfusion Bispecific", "dusty_plum", ["bispecific", "low-aggregate", "cqa", "perfusion"], {}),
            ("perfusion_viral_vector_aav_harvest", "Continuous AAV Viral-Vector Perfusion Harvest", "terracotta", ["aav", "viral-vector", "perfusion", "harvest"], {}),
            ("perfusion_concentrated_fed_batch", "Concentrated Fed-Batch (CFB) Hybrid Perfusion", "muted_ochre", ["cfb", "hybrid", "perfusion", "intensified"], {}),
            ("perfusion_yeast_high_biomass_atf", "High-Biomass Yeast Continuous Perfusion Filter", "sage_teal", ["yeast", "perfusion", "atf", "secretion"], {}),
            ("perfusion_clarified_harvest_surge", "Cell-Free Clarified Permeate Surge Tank Loop", "slate_blue", ["permeate", "surge-tank", "clarified", "perfusion"], {}),
            ("perfusion_low_shear_maglev_pump", "Low-Shear Bearingless Perfusion Recirculation", "lab_graphite", ["low-shear", "maglev-pump", "perfusion", "viability"], {}),
            ("perfusion_continuous_biomanufacturing", "End-to-End Continuous Biomanufacturing Upstream", "terracotta", ["continuous-biomanufacturing", "upstream", "atf", "icb"], {}),
        ],
    ),
    (
        "30_tff_ufdf_cassette",
        "labware-assays",
        ["CHMO:0001640", "OBI:0000070", "EDAM:topic_3307"],
        [
            ("tff_ufdf_flat_sheet_cassette", "Tangential Flow Filtration (TFF) UF/DF Cassette", "slate_blue", ["tff", "ufdf", "cassette", "ultrafiltration"], {}),
            ("tff_diafiltration_buffer_exchange", "Constant-Volume Diafiltration Buffer Exchange", "sage_teal", ["diafiltration", "buffer-exchange", "tff", "ufdf"], {}),
            ("tff_high_concentration_mab_uf", "High-Concentration Subcutaneous mAb UF Cassette", "dusty_plum", ["high-concentration", "mab", "ultrafiltration", "tff"], {}),
            ("tff_single_pass_sptff_inline", "Single-Pass Tangential Flow Filtration (SPTFF)", "terracotta", ["sptff", "single-pass", "continuous", "tff"], {}),
            ("tff_30kda_mwco_regenerated_cell", "30 kDa MWCO Regenerated-Cellulose TFF Membrane", "muted_ochre", ["30kda", "mwco", "membrane", "tff"], {}),
            ("tff_pes_polyethersulfone_cassette", "High-Flux PES Polyethersulfone TFF Cassette", "slate_blue", ["pes", "high-flux", "cassette", "tff"], {}),
            ("tff_tmp_excursion_optimization", "TMP-Controlled Flux-Excursion TFF Process", "terracotta", ["tmp", "flux", "gel-layer", "tff"], {}),
            ("tff_crossflow_shear_sweeping", "Cross-Flow Shear-Sweeping Anti-Fouling Membrane", "sage_teal", ["cross-flow", "anti-fouling", "retentate", "tff"], {}),
            ("tff_lnp_mrna_encapsulation_ufdf", "mRNA-LNP Nanoparticle TFF Buffer Exchange", "dusty_plum", ["mrna-lnp", "nanoparticle", "ufdf", "tff"], {}),
            ("tff_aav_vector_concentration", "AAV Gene-Therapy Vector TFF Concentration", "slate_blue", ["aav", "gene-therapy", "concentration", "tff"], {}),
            ("tff_exosome_ev_purification_tff", "Extracellular Vesicle / Exosome TFF Isolation", "sage_teal", ["exosome", "ev", "isolation", "tff"], {}),
            ("tff_plasmid_dna_open_channel", "Open-Channel High-Viscosity Plasmid DNA TFF", "muted_ochre", ["plasmid-dna", "open-channel", "viscosity", "tff"], {}),
            ("tff_cell_harvest_microfiltration", "0.45 um Cell-Harvest Clarification TFF Skid", "lab_graphite", ["cell-harvest", "clarification", "microfiltration", "tff"], {}),
            ("tff_donnan_effect_excipient_shift", "Donnan-Effect Formulation Excipient Control TFF", "dusty_plum", ["donnan-effect", "formulation", "excipient", "ufdf"], {}),
            ("tff_single_use_flowpath_skid", "Single-Use Closed-Flowpath TFF Formulation Skid", "slate_blue", ["single-use", "formulation", "skid", "tff"], {}),
            ("tff_cip_naoh_sanitization_loop", "CIP Sodium-Hydroxide Membrane Sanitization Loop", "terracotta", ["cip", "sanitization", "cleaning", "tff"], {}),
            ("tff_integrity_air_diffusion_test", "Pre-Use Air-Diffusion Membrane Integrity Test", "lab_graphite", ["integrity-test", "air-diffusion", "gmp", "tff"], {}),
            ("tff_hollow_fiber_low_shear_uf", "Hollow-Fiber Low-Shear Biologic UF/DF Module", "sage_teal", ["hollow-fiber", "low-shear", "ufdf", "tff"], {}),
            ("tff_adc_free_payload_removal", "ADC Unconjugated-Payload Diafiltration Removal", "terracotta", ["adc", "payload-removal", "diafiltration", "tff"], {}),
            ("tff_continuous_inline_diafiltration", "Counter-Current Continuous Inline Diafiltration", "dusty_plum", ["counter-current", "continuous", "diafiltration", "tff"], {}),
            ("tff_viscosity_controlled_retentate", "High-Viscosity Retentate Pressure-Drop Control", "muted_ochre", ["viscosity", "retentate", "pressure-drop", "tff"], {}),
            ("tff_endotoxin_depyrogenation_uf", "10 kDa Endotoxin Depyrogenation Ultrafilter", "slate_blue", ["endotoxin", "depyrogenation", "10kda", "tff"], {}),
            ("tff_vaccine_vlp_diafiltration", "Vaccine Virus-Like Particle (VLP) TFF Polishing", "sage_teal", ["vlp", "vaccine", "diafiltration", "tff"], {}),
            ("tff_permeate_flux_control_pump", "Permeate-Controlled Constant-Flux TFF System", "lab_graphite", ["permeate-control", "constant-flux", "tff", "ufdf"], {}),
            ("tff_final_drug_substance_bulk", "Final Drug-Substance Formulation UF/DF Step", "slate_blue", ["drug-substance", "formulation", "ufdf", "downstream"], {}),
        ],
    ),
    (
        "31_protein_a_fplc_skid",
        "labware-assays",
        ["CHMO:0001003", "OBI:0000070", "EDAM:topic_3307"],
        [
            ("fplc_protein_a_affinity_capture", "Protein A Affinity Chromatography & FPLC Trace", "slate_blue", ["protein-a", "affinity", "fplc", "mab-capture"], {}),
            ("fplc_low_ph_acid_elution_peak", "Low-pH Acid Step-Elution mAb Chromatogram", "terracotta", ["acid-elution", "uv280", "chromatogram", "protein-a"], {}),
            ("fplc_alkali_stable_protein_a_resin", "Alkali-Stable Engineered Protein A Capture Column", "sage_teal", ["alkali-stable", "cip", "protein-a", "resin"], {}),
            ("fplc_protein_l_kappa_light_chain", "Protein L Kappa-Light-Chain Fab/scFv Affinity", "dusty_plum", ["protein-l", "fab", "scfv", "affinity"], {}),
            ("fplc_protein_g_fc_capture_skid", "Protein G IgG Subclass Affinity Chromatography", "slate_blue", ["protein-g", "igg", "affinity", "fplc"], {}),
            ("fplc_imac_his_tag_ni_nta_column", "IMAC Ni-NTA His-Tag Affinity FPLC Purification", "muted_ochre", ["imac", "his-tag", "ni-nta", "fplc"], {}),
            ("fplc_streptavidin_peptide_affinity", "Streptavidin-Binding Peptide Affinity Chromatography Purification", "sage_teal", ["streptavidin", "peptide-tag", "affinity", "fplc"], {}),
            ("fplc_gst_glutathione_affinity", "GST-Tag Glutathione Affinity Column & UV Trace", "terracotta", ["gst-tag", "affinity", "fplc", "chromatography"], {}),
            ("fplc_continuous_multi_column_pcc", "Multi-Column Periodic Counter-Current (PCC) Capture", "dusty_plum", ["pcc", "multi-column", "continuous", "protein-a"], {}),
            ("fplc_simulated_moving_bed_smb", "Simulated Moving Bed (SMB) Continuous Capture", "slate_blue", ["smb", "continuous", "chromatography", "fplc"], {}),
            ("fplc_dynamic_binding_capacity_dbc", "Dynamic Binding Capacity (DBC10) Breakthrough Curve", "muted_ochre", ["dbc", "breakthrough", "residence-time", "protein-a"], {}),
            ("fplc_uv280_conductivity_dual_trace", "Dual-Channel UV280 & Conductivity FPLC Trace", "slate_blue", ["uv280", "conductivity", "fplc", "chromatogram"], {}),
            ("fplc_ph_gradient_bispecific_sep", "pH-Gradient Protein A Bispecific Homodimer Split", "terracotta", ["ph-gradient", "bispecific", "protein-a", "fplc"], {}),
            ("fplc_high_salt_hcp_wash_step", "Intermediate High-Salt HCP Wash Step Protein A", "sage_teal", ["hcp-wash", "protein-a", "impurity", "fplc"], {}),
            ("fplc_monolith_convective_affinity", "Convective Monolith High-Speed Affinity Column", "dusty_plum", ["monolith", "convective", "fast-flow", "fplc"], {}),
            ("fplc_membrane_absorber_affinity", "Fibrous Membrane-Absorber Rapid Protein A Capture", "lab_graphite", ["membrane-absorber", "rapid-cycling", "protein-a", "fplc"], {}),
            ("fplc_aav_serotype_affinity_column", "AAV Capsid Affinity Chromatography & UV Trace", "slate_blue", ["aav", "capsid", "affinity", "fplc"], {}),
            ("fplc_mrna_oligo_dt_affinity_fplc", "Oligo-dT Poly-A mRNA Affinity Chromatography", "sage_teal", ["oligo-dt", "mrna", "affinity", "fplc"], {}),
            ("fplc_camelid_vhh_ligand_resin", "Single-Domain VHH Affinity-Ligand Capture Resin", "muted_ochre", ["vhh-ligand", "affinity-resin", "custom", "fplc"], {}),
            ("fplc_fraction_collector_peak_cut", "Automated UV-Triggered Peak-Cutting Fractionation", "terracotta", ["peak-cutting", "fractionation", "fplc", "automation"], {}),
            ("fplc_process_scale_gmp_skid", "Process-Scale GMP Chromatography Skid & Column", "lab_graphite", ["gmp-skid", "process-scale", "downstream", "fplc"], {}),
            ("fplc_inline_buffer_dilution_skid", "Inline Buffer-Conditioning Chromatography Skid", "slate_blue", ["inline-dilution", "buffer-conditioning", "fplc", "skid"], {}),
            ("fplc_protein_a_leachate_control", "Low-Leachate Stabilized Protein A Elution Pool", "dusty_plum", ["leachate", "protein-a", "cqa", "downstream"], {}),
            ("fplc_sec_preparative_polishing", "Preparative Size-Exclusion FPLC Monomer Peak", "sage_teal", ["sec", "preparative", "monomer", "fplc"], {}),
            ("fplc_variable_pathlength_uv_pat", "Inline Variable-Pathlength UV Concentration PAT", "muted_ochre", ["pat", "uv-slope", "inline-concentration", "fplc"], {}),
        ],
    ),
    (
        "32_iex_hic_polishing_columns",
        "labware-assays",
        ["CHMO:0001007", "CHMO:0001008", "EDAM:topic_3307"],
        [
            ("polish_cex_bind_elute_column", "Cation-Exchange (CEX) Bind-and-Elute Polishing", "slate_blue", ["cex", "cation-exchange", "polishing", "aggregate-removal"], {"mode": "dual_polish"}),
            ("polish_aex_flowthrough_hcp_dna", "Anion-Exchange (AEX) Flow-Through HCP/DNA Polish", "sage_teal", ["aex", "flow-through", "hcp", "dna-clearance"], {"mode": "dual_polish"}),
            ("polish_two_column_cex_aex_train", "Connected CEX-to-AEX Two-Column Polishing Train", "dusty_plum", ["cex", "aex", "polishing-train", "downstream"], {"mode": "dual_polish"}),
            ("polish_hic_aggregate_clearance", "Hydrophobic Interaction (HIC) Aggregate Polishing", "terracotta", ["hic", "hydrophobic", "aggregates", "polishing"], {"mode": "dual_polish"}),
            ("polish_multimodal_mixed_mode_col", "Multimodal Mixed-Mode (IEX + HIC) Polishing Column", "muted_ochre", ["mixed-mode", "multimodal", "salt-tolerant", "polishing"], {"mode": "dual_polish"}),
            ("polish_aex_full_empty_aav_sep", "AEX Full-vs-Empty AAV Capsid Charge Separation", "slate_blue", ["aav", "full-empty", "aex", "charge-separation"], {"mode": "dual_polish"}),
            ("polish_cex_charge_variant_split", "CEX Acidic/Basic mAb Charge-Variant Polishing", "dusty_plum", ["charge-variant", "cex", "cqa", "polishing"], {"mode": "dual_polish"}),
            ("polish_hic_adc_dar_fractionation", "HIC Antibody-Drug Conjugate DAR Fractionation", "terracotta", ["adc", "dar", "hic", "polishing"], {"mode": "dual_polish"}),
            ("polish_aex_membrane_absorber_ft", "High-Speed AEX Membrane-Absorber Polishing", "sage_teal", ["aex-membrane", "flow-through", "viral-clearance", "polishing"], {"mode": "dual_polish"}),
            ("polish_hydroxyapatite_cht_column", "Ceramic Hydroxyapatite (CHT) Mixed-Mode Polish", "lab_graphite", ["hydroxyapatite", "cht", "mixed-mode", "polishing"], {"mode": "dual_polish"}),
            ("polish_salt_gradient_elution_train", "Linear Salt-Gradient IEX Polishing Train", "slate_blue", ["salt-gradient", "iex", "elution", "polishing"], {"mode": "dual_polish"}),
            ("polish_connected_continuous_polish", "Straight-Through Connected Continuous Polishing", "sage_teal", ["straight-through", "continuous", "polishing", "downstream"], {"mode": "dual_polish"}),
            ("polish_plasmid_supercoiled_aex", "Supercoiled Plasmid DNA AEX + HIC Polishing", "muted_ochre", ["plasmid-dna", "supercoiled", "aex", "hic"], {"mode": "dual_polish"}),
            ("polish_iex_charged_resin_bead", "Ion-Exchange Charged Resin Bead Counter-Ion Swap", "slate_blue", ["iex-resin", "counter-ion", "electrostatic", "bead"], {"mode": "iex_resin"}),
            ("polish_strong_anion_quaternary_q", "Strong Anion-Exchanger Quaternary-Amine (Q) Bead", "sage_teal", ["q-resin", "strong-anion", "aex", "bead"], {"mode": "iex_resin"}),
            ("polish_strong_cation_sulfopropyl_sp", "Strong Cation-Exchanger Sulfopropyl (SP) Bead", "terracotta", ["sp-resin", "strong-cation", "cex", "bead"], {"mode": "iex_resin"}),
            ("polish_weak_iex_deae_cm_bead", "Weak Ion-Exchanger (DEAE / CM) pH-Tunable Bead", "dusty_plum", ["deae", "cm-resin", "weak-iex", "bead"], {"mode": "iex_resin"}),
            ("polish_hic_phenyl_butyl_alkyl_bead", "HIC Phenyl/Butyl Hydrophobic-Ligand Resin Bead", "muted_ochre", ["phenyl-hic", "butyl-hic", "hydrophobic", "bead"], {"mode": "iex_resin"}),
            ("polish_salt_tolerant_primary_amine", "Salt-Tolerant Primary-Amine AEX Ligand Surface", "sage_teal", ["salt-tolerant", "aex", "ligand", "resin"], {"mode": "iex_resin"}),
            ("polish_grafted_tentacle_polymer_iex", "Polymer-Tentacle High-Capacity IEX Resin Surface", "slate_blue", ["tentacle-resin", "high-capacity", "iex", "bead"], {"mode": "iex_resin"}),
            ("polish_core_shell_size_exclusion_iex", "Core-Shell Multimodal Impurity-Trapping Bead", "lab_graphite", ["core-shell", "impurity-trap", "multimodal", "bead"], {"mode": "iex_resin"}),
            ("polish_endotoxin_clearance_aex_bead", "Negatively-Charged Endotoxin Capture AEX Surface", "terracotta", ["endotoxin", "lps", "aex", "clearance"], {"mode": "iex_resin"}),
            ("polish_host_dna_electrostatic_bind", "Host-Cell DNA Electrostatic Capture on Q-Resin", "dusty_plum", ["host-dna", "q-resin", "clearance", "polishing"], {"mode": "iex_resin"}),
            ("polish_retro_virus_aex_log_reduction", "Retrovirus Electrostatic Binding on AEX Resin", "sage_teal", ["viral-clearance", "lrv", "aex", "polishing"], {"mode": "iex_resin"}),
            ("polish_kosmotropic_salt_hic_binding", "Ammonium-Sulfate Kosmotropic HIC Binding Surface", "muted_ochre", ["kosmotropic", "ammonium-sulfate", "hic", "bead"], {"mode": "iex_resin"}),
        ],
    ),
    (
        "33_depth_viral_nanofiltration",
        "labware-assays",
        ["CHMO:0001640", "OBI:0000070", "GO:0019028"],
        [
            ("viral_20nm_parvovirus_nanofilter", "20 nm Parvovirus-Retentive Viral Nanofiltration", "slate_blue", ["nanofiltration", "20nm", "parvovirus", "viral-clearance"], {"mode": "nanofilter"}),
            ("viral_size_exclusion_hollow_fiber", "Hollow-Fiber Size-Exclusion Virus Retentive Filter", "sage_teal", ["hollow-fiber", "size-exclusion", "viral-filter", "downstream"], {"mode": "nanofilter"}),
            ("viral_flat_sheet_pes_nanofilter", "Asymmetric PES Multilayer Viral Nanofilter Sheet", "dusty_plum", ["pes", "asymmetric", "nanofilter", "viral-clearance"], {"mode": "nanofilter"}),
            ("viral_prefilter_aggregate_guard", "Adsorptive Pre-Filter Protecting Viral Nanofilter", "muted_ochre", ["prefilter", "aggregate-guard", "nanofiltration", "capacity"], {"mode": "nanofilter"}),
            ("viral_4log_lrv_clearance_validation", "4-Log Viral Clearance (LRV) Size-Exclusion Gate", "terracotta", ["lrv", "viral-clearance", "validation", "gmp"], {"mode": "nanofilter"}),
            ("viral_pressure_pause_integrity", "Constant-Pressure Zero-Breakthrough Viral Filter", "slate_blue", ["pressure-control", "viral-safety", "nanofilter", "gmp"], {"mode": "nanofilter"}),
            ("viral_gold_nanoparticle_integrity", "Post-Use Gold-Nanoparticle Filter Integrity Test", "muted_ochre", ["integrity-test", "nanoparticle", "viral-filter", "qc"], {"mode": "nanofilter"}),
            ("viral_retrovirus_50nm_large_filter", "50 nm Retrovirus-Retentive Biologic Nanofilter", "sage_teal", ["retrovirus", "50nm", "viral-filter", "biologic"], {"mode": "nanofilter"}),
            ("viral_continuous_dual_nanofilter", "Continuous Parallel Switching Viral Nanofilters", "dusty_plum", ["continuous", "parallel", "nanofilter", "viral-clearance"], {"mode": "nanofilter"}),
            ("viral_plasma_derived_ig_nanofilter", "Plasma-Derived Immunoglobulin Viral Nanofilter", "slate_blue", ["plasma", "immunoglobulin", "nanofiltration", "safety"], {"mode": "nanofilter"}),
            ("viral_sterilizing_02um_final_filter", "0.22 um Sterilizing-Grade Final Bioburden Filter", "lab_graphite", ["sterilizing-filter", "022um", "bioburden", "aseptic"], {"mode": "nanofilter"}),
            ("viral_mycoplasma_01um_media_filter", "0.1 um Mycoplasma-Retentive Media Sterilization", "terracotta", ["mycoplasma", "01um", "media-filter", "upstream"], {"mode": "nanofilter"}),
            ("viral_depth_lowph_nanofilter_train", "Depth Filter -> Low-pH Inactivation -> Nanofilter", "slate_blue", ["depth-filtration", "low-ph", "nanofiltration", "downstream"], {"mode": "depth_train"}),
            ("viral_primary_depth_cell_harvest", "Primary Graded-Density Depth Harvest Clarification", "lab_graphite", ["depth-filter", "clarification", "harvest", "cellulose"], {"mode": "depth_train"}),
            ("viral_secondary_charged_depth_hcp", "Positively-Charged Secondary Depth DNA/HCP Filter", "sage_teal", ["charged-depth", "hcp", "dna-removal", "clarification"], {"mode": "depth_train"}),
            ("viral_low_ph_hold_enveloped_inact", "Low-pH (pH 3.5) Enveloped-Virus Inactivation Hold", "terracotta", ["low-ph", "viral-inactivation", "enveloped-virus", "hold-tank"], {"mode": "depth_train"}),
            ("viral_continuous_coiled_lowph_loop", "Continuous Coiled-Flow-Inverter Low-pH Inactivator", "dusty_plum", ["continuous-vi", "low-ph", "cfi", "viral-inactivation"], {"mode": "depth_train"}),
            ("viral_solvent_detergent_inact", "Solvent/Detergent Enveloped-Virus Inactivation", "muted_ochre", ["solvent-detergent", "viral-inactivation", "lipid-envelope", "downstream"], {"mode": "depth_train"}),
            ("viral_uv_c_inactivation_reactor", "Flow-Through UV-C Non-Enveloped Viral Inactivation", "dusty_plum", ["uv-c", "viral-inactivation", "non-enveloped", "reactor"], {"mode": "depth_train"}),
            ("viral_diatomaceous_earth_bodyfeed", "Diatomaceous-Earth Body-Feed Depth Clarification", "lab_graphite", ["body-feed", "clarification", "depth-filter", "high-density"], {"mode": "depth_train"}),
            ("viral_flocculation_depth_harvest", "Acid/Polymer Flocculation + Depth Harvest Train", "sage_teal", ["flocculation", "depth-filter", "harvest", "clarification"], {"mode": "depth_train"}),
            ("viral_synthetic_silica_depth_pad", "Synthetic Low-Extractable Depth Clarification Pad", "slate_blue", ["synthetic-depth", "low-extractable", "clarification", "gmp"], {"mode": "depth_train"}),
            ("viral_orthogonal_two_step_safety", "Orthogonal Two-Mechanism Viral Safety Clearance", "terracotta", ["orthogonal", "ich-q5a", "viral-safety", "train"], {"mode": "depth_train"}),
            ("viral_neutralization_post_lowph", "Post-Low-pH Inline Neutralization & Depth Guard", "muted_ochre", ["neutralization", "low-ph", "turbidity", "depth-filter"], {"mode": "depth_train"}),
            ("viral_single_use_enclosed_train", "Closed Single-Use Clarification & Viral Safety Train", "sage_teal", ["single-use", "closed-train", "clarification", "viral-safety"], {"mode": "depth_train"}),
        ],
    ),
    (
        "34_spray_dryer_lyophilizer_vial",
        "labware-assays",
        ["CHMO:0001574", "OBI:0000402", "EDAM:topic_3307"],
        [
            ("lyo_freeze_dried_cake_vial", "Lyophilizer Freeze-Dried Porous Cake Glass Vial", "slate_blue", ["lyophilization", "freeze-drying", "cake-vial", "formulation"], {"mode": "lyo_vial"}),
            ("lyo_primary_ice_sublimation_vial", "Primary-Drying Ice Sublimation Vacuum Vial", "sage_teal", ["sublimation", "primary-drying", "vacuum", "lyophilizer"], {"mode": "lyo_vial"}),
            ("lyo_secondary_desorption_drying", "Secondary-Drying Bound-Water Desorption Vial", "muted_ochre", ["secondary-drying", "desorption", "residual-moisture", "lyo"], {"mode": "lyo_vial"}),
            ("lyo_trehalose_sucrose_lyoprotect", "Trehalose/Sucrose Amorphous Lyoprotectant Cake", "dusty_plum", ["trehalose", "sucrose", "lyoprotectant", "glass-transition"], {"mode": "lyo_vial"}),
            ("lyo_controlled_ice_nucleation", "Controlled Ice-Nucleation Uniform Pore Cake", "slate_blue", ["controlled-nucleation", "uniform-pores", "lyophilization", "cake"], {"mode": "lyo_vial"}),
            ("lyo_split_leg_butyl_stopper", "Split-Leg Butyl Stopper Vacuum-Sealing Vial", "terracotta", ["lyo-stopper", "vacuum-seal", "vial", "fill-finish"], {"mode": "lyo_vial"}),
            ("lyo_mrna_vaccine_thermostable", "Thermostable Lyophilized mRNA-LNP Vaccine Vial", "sage_teal", ["mrna-lnp", "thermostable", "lyophilized", "vaccine"], {"mode": "lyo_vial"}),
            ("lyo_adc_cytotoxic_lyo_vial", "Lyophilized Antibody-Drug Conjugate (ADC) Vial", "dusty_plum", ["adc", "lyophilized", "fill-finish", "drug-product"], {"mode": "lyo_vial"}),
            ("lyo_live_probiotic_freeze_dried", "Freeze-Dried High-Viability Live Probiotic Vial", "muted_ochre", ["probiotic", "freeze-dried", "viability", "lyophilization"], {"mode": "lyo_vial"}),
            ("lyo_cell_free_txtl_pellet_vial", "Shelf-Stable Lyophilized Cell-Free TX-TL Vial", "slate_blue", ["cell-free", "txtl", "lyophilized", "cold-chain-free"], {"mode": "lyo_vial"}),
            ("lyo_reconstitution_cake_stability", "Rapid-Reconstitution Non-Collapsed Lyo Cake", "sage_teal", ["reconstitution", "cake-elegance", "collapse-temp", "lyo"], {"mode": "lyo_vial"}),
            ("lyo_continuous_spin_freeze_vial", "Continuous Spin-Freeze Vacuum Lyophilization Vial", "terracotta", ["spin-freeze", "continuous-lyo", "vial", "fill-finish"], {"mode": "lyo_vial"}),
            ("lyo_dual_chamber_reconst_vial", "Vacuum-Shelf Condenser Lyophilization Batch Vial", "lab_graphite", ["vacuum-shelf", "condenser", "gmp", "lyophilizer"], {"mode": "lyo_vial"}),
            ("spray_dryer_continuous_cyclone", "Continuous Spray-Dryer Atomizer & Cyclone Unit", "slate_blue", ["spray-dryer", "atomizer", "cyclone", "powder"], {"mode": "spray_dryer"}),
            ("spray_dryer_biologic_inhalable", "Spray-Dried Inhalable Biologic Dry-Powder Unit", "sage_teal", ["inhalable", "dry-powder", "biologic", "spray-drying"], {"mode": "spray_dryer"}),
            ("spray_dryer_industrial_enzyme_gran", "Dust-Free Industrial Enzyme Spray-Drying Tower", "muted_ochre", ["enzyme-powder", "granulation", "spray-dryer", "biomanufacturing"], {"mode": "spray_dryer"}),
            ("spray_dryer_two_fluid_nozzle_mist", "Two-Fluid Pneumatic Nozzle Spray-Drying Chamber", "terracotta", ["two-fluid-nozzle", "atomization", "droplet", "spray-dryer"], {"mode": "spray_dryer"}),
            ("spray_dryer_rotary_wheel_atomizer", "High-Throughput Rotary-Disk Atomizer Spray Dryer", "lab_graphite", ["rotary-atomizer", "high-throughput", "spray-dryer", "scale-up"], {"mode": "spray_dryer"}),
            ("spray_dryer_probiotic_microencap", "Microencapsulated Live-Probiotic Spray Drying", "sage_teal", ["microencapsulation", "probiotic", "spray-drying", "stability"], {"mode": "spray_dryer"}),
            ("spray_dryer_spray_freeze_drying", "Spray-Freeze-Drying Cryogenic Nanoparticle Tower", "dusty_plum", ["spray-freeze-drying", "cryogenic", "porous-powder", "biologics"], {"mode": "spray_dryer"}),
            ("spray_dryer_closed_loop_n2_inert", "Closed-Loop Nitrogen-Inert Organic Spray Dryer", "slate_blue", ["closed-loop", "nitrogen", "inert", "spray-dryer"], {"mode": "spray_dryer"}),
            ("spray_dryer_vaccine_thermostable", "Thermostable Dry-Powder Vaccine Spray Dryer", "terracotta", ["vaccine-powder", "thermostable", "spray-dryer", "cold-chain"], {"mode": "spray_dryer"}),
            ("spray_dryer_single_cell_protein", "Single-Cell Protein Biomass Spray-Drying Cyclone", "muted_ochre", ["single-cell-protein", "biomass", "spray-dryer", "food-biotech"], {"mode": "spray_dryer"}),
            ("spray_dryer_low_temp_biologic", "Low-Outlet-Temperature Gentle Protein Spray Dryer", "dusty_plum", ["low-temp", "gentle-drying", "protein-stability", "spray-dryer"], {"mode": "spray_dryer"}),
            ("spray_dryer_fluid_bed_agglomerate", "Integrated Spray-Dryer & Fluid-Bed Agglomerator", "lab_graphite", ["fluid-bed", "agglomeration", "powder", "spray-dryer"], {"mode": "spray_dryer"}),
        ],
    ),
    (
        "35_dbtl_biofoundry_cycle",
        "signaling-arrows",
        ["EDAM:topic_3895", "OBI:0000070", "SBOL3"],
        [
            ("dbtl_closed_loop_biofoundry", "Automated DBTL (Design-Build-Test-Learn) Biofoundry", "slate_blue", ["dbtl", "biofoundry", "closed-loop", "automation"], {}),
            ("dbtl_colony_to_fermenter_loop", "Colony-to-Fermenter Closed-Loop Strain Foundry", "sage_teal", ["colony-to-fermenter", "dbtl", "strain-engineering", "foundry"], {}),
            ("dbtl_sbol_dna_cad_design_stage", "SBOL3 Combinatorial DNA-Library CAD Design Loop", "dusty_plum", ["sbol3", "dna-cad", "design", "dbtl"], {}),
            ("dbtl_golden_gate_robotic_build", "Robotic Golden-Gate / Gibson DNA Assembly Build", "terracotta", ["golden-gate", "robotic-build", "dna-assembly", "dbtl"], {}),
            ("dbtl_acoustic_liquid_handling", "Nanoliter Acoustic Liquid-Handling Biofoundry", "slate_blue", ["acoustic-dispensing", "nanoliter", "automation", "dbtl"], {}),
            ("dbtl_automated_colony_picker_loop", "Automated High-Throughput Colony Picking Loop", "muted_ochre", ["colony-picker", "plating", "automation", "dbtl"], {}),
            ("dbtl_rapid_lcms_test_analytics", "Rapid High-Throughput LC-MS Metabolite Test Loop", "sage_teal", ["lc-ms", "analytics", "test-stage", "dbtl"], {}),
            ("dbtl_active_learning_bayesian_opt", "Bayesian Active-Learning Strain Optimization Loop", "dusty_plum", ["active-learning", "bayesian-opt", "ml", "dbtl"], {}),
            ("dbtl_protein_ml_directed_design", "ML-Guided Enzyme Engineering DBTL Iteration", "terracotta", ["protein-ml", "enzyme-engineering", "dbtl", "learn"], {}),
            ("dbtl_promoter_rbs_tuning_cycle", "Automated Promoter-RBS Pathway-Balancing DBTL", "slate_blue", ["pathway-balancing", "promoter", "rbs", "dbtl"], {}),
            ("dbtl_self_driving_autonomous_lab", "Self-Driving Autonomous Synthetic Biology Lab", "sage_teal", ["self-driving-lab", "autonomous", "robotics", "dbtl"], {}),
            ("dbtl_microfermenter_scale_down_loop", "Automated Microbioreactor Validation DBTL Loop", "muted_ochre", ["microfermenter", "scale-down", "validation", "dbtl"], {}),
            ("dbtl_crispr_multiplex_edit_foundry", "Automated Multiplex CRISPR Genome-Edit Foundry", "dusty_plum", ["crispr", "genome-editing", "multiplex", "dbtl"], {}),
            ("dbtl_cell_free_rapid_prototyping", "Cell-Free TX-TL Rapid Pathway Prototyping DBTL", "terracotta", ["cell-free", "prototyping", "rapid", "dbtl"], {}),
            ("dbtl_lims_provenance_data_loop", "LIMS-Integrated Fair-Data Biofoundry Cycle", "lab_graphite", ["lims", "provenance", "fair-data", "biofoundry"], {}),
            ("dbtl_whole_genome_seq_qc_stage", "Automated Whole-Plasmid Long-Read QC Build Stage", "slate_blue", ["plasmid-qc", "sequencing", "verification", "dbtl"], {}),
            ("dbtl_media_doe_optimization_loop", "Automated Bioprocess Media-DOE Optimization Loop", "sage_teal", ["media-doe", "bioprocess", "optimization", "dbtl"], {}),
            ("dbtl_multi_objective_pareto_learn", "Multi-Objective Titer-Rate-Yield (TRY) ML Learn", "muted_ochre", ["try-metrics", "pareto", "multi-objective", "dbtl"], {}),
            ("dbtl_biosensor_hts_test_cycle", "Biosensor-Coupled Ultrafast Test-Stage DBTL", "terracotta", ["biosensor", "hts", "test-stage", "dbtl"], {}),
            ("dbtl_yeast_chassis_foundry_loop", "Automated Yeast Pathway-Assembly Biofoundry", "dusty_plum", ["yeast", "biofoundry", "assembly", "dbtl"], {}),
            ("dbtl_cho_clone_selection_loop", "Automated CHO Producer-Clone Screening DBTL", "slate_blue", ["cho", "clone-selection", "automation", "dbtl"], {}),
            ("dbtl_non_model_chassis_onboarding", "Non-Model Microbe Rapid-Onboarding DBTL Cycle", "sage_teal", ["non-model", "chassis", "onboarding", "dbtl"], {}),
            ("dbtl_cloud_lab_remote_execution", "Cloud-Laboratory Remote Protocol Execution Loop", "lab_graphite", ["cloud-lab", "remote", "protocol", "biofoundry"], {}),
            ("dbtl_digital_twin_bioprocess_loop", "Bioprocess Digital-Twin Iterative Learning Cycle", "muted_ochre", ["digital-twin", "bioprocess", "iterative", "dbtl"], {}),
            ("dbtl_multi_omics_proteome_learn", "Multi-Omics Proteomics-Guided Metabolic DBTL", "dusty_plum", ["multi-omics", "proteomics", "metabolic", "dbtl"], {}),
        ],
    ),
    (
        "36_biosafety_kill_switch",
        "clinical-medical",
        ["GO:0009636", "SBOL3", "SBO:0000169"],
        [
            ("biosafety_deadman_kill_switch", "Dead-Man Toxin-Antitoxin Biosafety Kill-Switch", "terracotta", ["kill-switch", "dead-man", "biosafety", "biocontainment"], {"mode": "kill_shield"}),
            ("biosafety_passcode_multi_input_kill", "Multi-Input Passcode Conditional Kill-Switch", "slate_blue", ["passcode", "kill-switch", "and-gate", "biocontainment"], {"mode": "kill_shield"}),
            ("biosafety_temperature_escape_kill", "Ambient-Temperature Escape Triggered Kill-Switch", "muted_ochre", ["temperature", "escape-trigger", "kill-switch", "biosafety"], {"mode": "kill_shield"}),
            ("biosafety_crispr_self_shred_genome", "CRISPR Self-Targeting Genome-Shredding Kill-Switch", "dusty_plum", ["crispr-kill", "genome-shredding", "biosafety", "containment"], {"mode": "kill_shield"}),
            ("biosafety_ccdb_ccda_toxin_antitoxin", "CcdB/CcdA Toxin-Antitoxin Containment Shield", "terracotta", ["ccdb", "toxin-antitoxin", "biosafety", "circuit"], {"mode": "kill_shield"}),
            ("biosafety_maza_mazf_mrna_cleave", "MazE/MazF Endoribonuclease Containment Circuit", "slate_blue", ["mazf", "toxin-antitoxin", "kill-switch", "biosafety"], {"mode": "kill_shield"}),
            ("biosafety_lysis_e_phix174_kill", "Phage Lysis-E Membrane-Rupture Kill-Switch", "sage_teal", ["lysis-e", "membrane-rupture", "kill-switch", "biosafety"], {"mode": "kill_shield"}),
            ("biosafety_probiotic_gut_exit_kill", "O2/Temp-Triggered Post-Gut Probiotic Kill-Switch", "terracotta", ["probiotic", "gut-exit", "kill-switch", "biocontainment"], {"mode": "kill_shield"}),
            ("biosafety_layered_redundant_kill", "Dual-Layered Redundant Low-Escape Kill-Switch", "dusty_plum", ["redundant", "low-escape", "layered", "kill-switch"], {"mode": "kill_shield"}),
            ("biosafety_plasmid_hgt_firewall", "Horizontal Gene Transfer (HGT) Containment Firewall", "lab_graphite", ["hgt-firewall", "conjugation-block", "biosafety", "containment"], {"mode": "kill_shield"}),
            ("biosafety_dna_watermark_barcoding", "Cryptographic Genomic DNA Watermark Attribution", "slate_blue", ["watermark", "attribution", "biosafety", "genomic"], {"mode": "kill_shield"}),
            ("biosafety_riboswitch_kill_circuit", "Small-Molecule Riboswitch Biocontainment Switch", "muted_ochre", ["riboswitch", "kill-switch", "biocontainment", "rna"], {"mode": "kill_shield"}),
            ("biosafety_auxotrophic_ncaa_contain", "Non-Canonical Amino Acid Synthetic Auxotrophy", "sage_teal", ["auxotrophy", "ncaa", "biocontainment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_dap_cell_wall_auxotroph", "Diaminopimelic Acid (DAP) Cell-Wall Auxotroph", "slate_blue", ["dap", "auxotroph", "cell-wall", "biocontainment"], {"mode": "auxotroph_gate"}),
            ("biosafety_thymidine_thya_auxotroph", "Thymidine (thyA-KO) Clinical Probiotic Auxotroph", "terracotta", ["thya", "thymidine", "auxotroph", "clinical-safety"], {"mode": "auxotroph_gate"}),
            ("biosafety_phosphite_ptx_xenotroph", "Xenobiotic Phosphite-Dependent Containment Strain", "dusty_plum", ["phosphite", "xenotroph", "containment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_essential_gene_recoded", "Recoded Essential-Enzyme Synthetic Dependency", "muted_ochre", ["recoded", "essential-gene", "dependency", "biocontainment"], {"mode": "auxotroph_gate"}),
            ("biosafety_xna_genetic_firewall", "Xenonucleic Acid (XNA) Semantic Genetic Firewall", "slate_blue", ["xna", "genetic-firewall", "semantic-containment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_bioreactor_escape_lysis", "Out-of-Bioreactor Nutrient-Depletion Lysis Gate", "terracotta", ["bioreactor", "escape-lysis", "auxotrophy", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_split_intein_auxotrophy", "Split-Intein Essential-Protein Containment Gate", "dusty_plum", ["split-intein", "auxotrophy", "containment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_yeast_uracil_auxotroph", "Multi-Locus Engineered Yeast Auxotrophic Containment", "muted_ochre", ["yeast", "auxotrophy", "containment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_agricultural_soil_contain", "Rhizosphere-Restricted Engineered Microbe Gate", "sage_teal", ["agriculture", "rhizosphere", "biocontainment", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_phage_resistant_firewall", "Recoded Genetic-Code Phage-Resistance Firewall", "lab_graphite", ["phage-resistance", "recoded", "firewall", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_conditional_origin_rep", "Conditional Origin-of-Replication Plasmid Lock", "slate_blue", ["conditional-ori", "plasmid-lock", "hgt", "biosafety"], {"mode": "auxotroph_gate"}),
            ("biosafety_bsl1_containment_audit", "Escapee-Frequency (<10^-11) Containment Assay", "sage_teal", ["escape-frequency", "containment", "validation", "biosafety"], {"mode": "auxotroph_gate"}),
        ],
    ),
    (
        "37_engineered_probiotic_gut",
        "clinical-medical",
        ["NCBITaxon:562", "UBERON:0000160", "GO:0044419"],
        [
            ("probiotic_ecoli_nissle_gut_therapy", "Engineered E. coli Nissle 1917 Gut Therapeutic", "sage_teal", ["probiotic", "ecoli-nissle", "gut", "living-medicine"], {}),
            ("probiotic_ibd_nitric_oxide_sensor", "Inflammation-Sensing (NO/Thiosulfate) IBD Probiotic", "terracotta", ["ibd", "thiosulfate", "biosensor", "probiotic"], {}),
            ("probiotic_il10_cytokine_secretion", "Mucosal Anti-Inflammatory IL-10 Secreting Probiotic", "slate_blue", ["il-10", "cytokine", "mucosal", "probiotic"], {}),
            ("probiotic_pku_phenylalanine_degrade", "Phenylketonuria (PKU) PAL-Enzyme Gut Probiotic", "muted_ochre", ["pku", "phenylalanine", "metabolic-disease", "probiotic"], {}),
            ("probiotic_hyperammonemia_arginine", "Ammonia-Consuming Urea-Cycle Gut Probiotic", "dusty_plum", ["hyperammonemia", "ammonia", "gut", "probiotic"], {}),
            ("probiotic_oxalate_degrading_gut", "Enteric Hyperoxaluria Oxalate-Degrading Probiotic", "sage_teal", ["oxalate", "kidney-stone", "gut", "probiotic"], {}),
            ("probiotic_pathogen_antimicrobial", "Pathogen-Sensing Bacteriocin-Secreting Probiotic", "terracotta", ["bacteriocin", "antimicrobial", "pathogen-sensing", "probiotic"], {}),
            ("probiotic_cdiff_bile_salt_guard", "C. difficile Colonization-Resistance Probiotic", "slate_blue", ["cdiff", "bile-acid", "colonization-resistance", "probiotic"], {}),
            ("probiotic_lactobacillus_mucosal", "Engineered Lactobacillus Vaginal/Gut Biotherapeutic", "dusty_plum", ["lactobacillus", "lactic-acid", "mucosal", "probiotic"], {}),
            ("probiotic_bacteroides_polysaccharide", "Engineered Bacteroides Commensal Gut Colonizer", "muted_ochre", ["bacteroides", "commensal", "colonization", "probiotic"], {}),
            ("probiotic_saccharomyces_boulardii", "Engineered Saccharomyces boulardii Probiotic Yeast", "terracotta", ["sboulardii", "yeast-probiotic", "gut", "therapeutic"], {}),
            ("probiotic_glp1_metabolic_secretor", "Gut-Localized GLP-1 Peptide Secreting Probiotic", "sage_teal", ["glp-1", "incretin", "metabolic", "probiotic"], {}),
            ("probiotic_nanobody_tnfa_neutralize", "Anti-TNF-Alpha Nanobody Secreting Gut Microbe", "slate_blue", ["nanobody", "anti-tnf", "ibd", "probiotic"], {}),
            ("probiotic_gut_bleed_heme_biosensor", "Heme-Sensing Gastrointestinal Bleeding Probiotic", "terracotta", ["heme-sensor", "gi-bleeding", "diagnostic", "probiotic"], {}),
            ("probiotic_curli_mucosal_healing", "Trefoil-Factor Curli-Matrix Mucosal Healing Patch", "muted_ochre", ["trefoil-factor", "curli", "mucosal-healing", "probiotic"], {}),
            ("probiotic_tumor_colonizing_bacteria", "Hypoxic Tumor-Colonizing Checkpoint-Block Microbe", "dusty_plum", ["tumor-colonizing", "oncology", "living-medicine", "bacteria"], {}),
            ("probiotic_mucin_adhesin_engraftment", "Mucin-Binding Engineered Adhesin Gut Engraftment", "sage_teal", ["mucin", "adhesin", "engraftment", "probiotic"], {}),
            ("probiotic_porphyran_orthogonal_niche", "Porphyran Prebiotic Exclusive-Niche Probiotic", "slate_blue", ["porphyran", "prebiotic", "orthogonal-niche", "probiotic"], {}),
            ("probiotic_butyrate_scfa_enhancer", "Short-Chain Fatty Acid (Butyrate) Gut Producer", "muted_ochre", ["butyrate", "scfa", "microbiome", "probiotic"], {}),
            ("probiotic_mucosal_vaccine_carrier", "Oral Mucosal Antigen-Delivering Live Probiotic", "terracotta", ["oral-vaccine", "mucosal-iga", "antigen", "probiotic"], {}),
            ("probiotic_enteric_capsule_delivery", "Enteric-Coated Live Biotherapeutic Delivery", "lab_graphite", ["enteric", "lbp", "delivery", "probiotic"], {}),
            ("probiotic_skin_microbiome_staph", "Engineered Skin-Commensal Topical Biotherapeutic", "dusty_plum", ["skin-microbiome", "commensal", "topical", "lbp"], {}),
            ("probiotic_crispr_antimicrobial_phage", "Probiotic-Delivered CRISPR Pathogen-Clearing Payload", "slate_blue", ["crispr-antimicrobial", "gut", "precision", "probiotic"], {}),
            ("probiotic_memory_gut_inflammation", "Recombinase Gut-Inflammation History Recorder", "sage_teal", ["memory-recorder", "gut", "diagnostic", "probiotic"], {}),
            ("probiotic_bile_acid_fxr_modulator", "Engineered Bile-Salt Hydrolase Gut Modulator", "muted_ochre", ["bile-acid", "bsh", "metabolism", "probiotic"], {}),
        ],
    ),
    (
        "38_microbial_fuel_cell_anode",
        "labware-assays",
        ["GO:0019645", "OBI:0000402", "EDAM:topic_3307"],
        [
            ("mfc_dual_chamber_biofilm_anode", "Microbial Fuel Cell (MFC) & Electroactive Biofilm", "slate_blue", ["mfc", "microbial-fuel-cell", "biofilm", "anode"], {}),
            ("mfc_geobacter_conductive_nanowires", "Geobacter sulfurreducens Conductive e-Pili Anode", "terracotta", ["geobacter", "nanowires", "e-pili", "biofilm"], {}),
            ("mfc_shewanella_flavin_shuttle", "Shewanella oneidensis Flavin-Mediated Electron Anode", "muted_ochre", ["shewanella", "flavin-shuttle", "mtr", "anode"], {}),
            ("mfc_proton_exchange_membrane_hcell", "Proton-Exchange Membrane (PEM) Dual-Chamber MFC", "sage_teal", ["pem", "proton-exchange", "h-cell", "mfc"], {}),
            ("mfc_air_cathode_single_chamber", "Oxygen-Reducing Cathode Bioelectrochemical Cell", "slate_blue", ["air-cathode", "oxygen-reduction", "mfc", "bioelectrochemistry"], {}),
            ("mfc_wastewater_cod_power_harvest", "Wastewater COD-Removal Electricity-Generating MFC", "lab_graphite", ["wastewater", "cod-removal", "bioelectricity", "mfc"], {}),
            ("mfc_microbial_electrolysis_h2_mec", "Microbial Electrolysis Cell (MEC) Biohydrogen", "dusty_plum", ["mec", "biohydrogen", "electrolysis", "biofilm"], {}),
            ("mfc_microbial_electrosynthesis_mes", "Microbial Electrosynthesis (MES) CO2-to-Chemicals", "sage_teal", ["mes", "electrosynthesis", "co2", "cathode"], {}),
            ("mfc_engineered_ecoli_mtrcab_eet", "Engineered E. coli MtrCAB Heterologous EET Anode", "terracotta", ["mtrcab", "ecoli", "eet", "synthetic-biology"], {}),
            ("mfc_3d_porous_carbon_felt_anode", "3D Porous Carbon-Felt Biofilm Anode Architecture", "lab_graphite", ["carbon-felt", "porous-anode", "biofilm", "mfc"], {}),
            ("mfc_cytochrome_omcs_omcz_wire", "Multi-Heme Cytochrome OmcS/OmcZ Electron Conduit", "terracotta", ["cytochrome", "omcs", "electron-transfer", "geobacter"], {}),
            ("mfc_benthic_sediment_sensor_power", "Benthic Sediment Self-Powered Biosensor MFC", "muted_ochre", ["sediment-mfc", "self-powered", "sensor", "environmental"], {}),
            ("mfc_biosensor_bod_toxicity_anode", "Real-Time BOD / Water-Toxicity Biofilm Biosensor", "slate_blue", ["bod-sensor", "toxicity", "biofilm", "mfc"], {}),
            ("mfc_desalination_mdc_three_chamber", "Microbial Desalination Cell (MDC) Ion-Removal", "sage_teal", ["mdc", "desalination", "ion-exchange", "bioelectrochemistry"], {}),
            ("mfc_phototrophic_pmfc_biophotovolt", "Biophotovoltaic (BPV) Cyanobacterial Bio-Anode", "sage_teal", ["biophotovoltaic", "bpv", "cyanobacteria", "anode"], {}),
            ("mfc_electrofermentation_redox_ctrl", "Anode-Poised Electro-Fermentation Redox Control", "dusty_plum", ["electro-fermentation", "redox", "anode", "bioprocess"], {}),
            ("mfc_stacked_series_voltage_mfc", "Series-Stacked High-Voltage Microbial Fuel Cell", "slate_blue", ["stacked-mfc", "voltage", "power-density", "bioelectrochemistry"], {}),
            ("mfc_graphene_modified_bioanode", "Graphene-Coated High-Current Biofilm Anode", "lab_graphite", ["graphene", "bioanode", "conductivity", "mfc"], {}),
            ("mfc_mediator_phenazine_pyocyanin", "Phenazine Electron-Shuttle Mediated Biofilm Anode", "muted_ochre", ["phenazine", "mediator", "electron-shuttle", "mfc"], {}),
            ("mfc_living_electronic_biofilm_gate", "Electrically-Gated Living Biofilm Biosensor", "dusty_plum", ["bioelectronics", "living-sensor", "biofilm", "anode"], {}),
            ("mfc_reverse_eet_biocathode_fix", "Autotrophic Biocathode Direct Electron Uptake", "sage_teal", ["biocathode", "direct-uptake", "co2-fixation", "mes"], {}),
            ("mfc_paper_microfluidic_mfc_chip", "Disposable Paper-Based Micro-MFC Power Cell", "terracotta", ["paper-mfc", "microfluidic", "disposable", "sensor"], {}),
            ("mfc_heavy_metal_biorecovery_cathode", "Cathodic Heavy-Metal Biorecovery Fuel Cell", "lab_graphite", ["metal-recovery", "bioremediation", "cathode", "mfc"], {}),
            ("mfc_cyclic_voltammetry_biofilm", "Bioelectrochemical Anode Redox Electron Transfer", "slate_blue", ["voltammetry", "redox-potential", "biofilm", "eet"], {}),
            ("mfc_syntrophic_diet_granular_anode", "Direct Interspecies Electron Transfer (DIET) Anode", "muted_ochre", ["diet", "syntrophy", "biofilm", "mfc"], {}),
        ],
    ),
    (
        "39_pha_bioplastic_granules",
        "viruses-microbes",
        ["CHEBI:26191", "GO:0042618", "NCBITaxon:381666"],
        [
            ("pha_phb_granule_cupriavidus", "Bioplastic PHB Granule Accumulation in Bacteria", "muted_ochre", ["pha", "phb", "bioplastic", "granules"], {}),
            ("pha_halomonas_seawater_open_ferment", "Halophilic Halomonas Open-Unsterile PHA Chassis", "slate_blue", ["halomonas", "seawater", "open-fermentation", "pha"], {}),
            ("pha_phac_synthase_polymerization", "PhaC PHA-Synthase Granule Surface Polymerization", "terracotta", ["phac", "synthase", "polymerization", "pha"], {}),
            ("pha_phasin_phap_granule_coat", "Phasin (PhaP) Amphiphilic Granule-Size Regulator", "sage_teal", ["phasin", "phap", "granule-coat", "pha"], {}),
            ("pha_phbv_copolymer_flexible", "Flexible Poly(3HB-co-3HV) (PHBV) Bioplastic Cell", "dusty_plum", ["phbv", "copolymer", "bioplastic", "granules"], {}),
            ("pha_phbhhx_elastomer_granules", "Elastomeric PHBHHx Copolymer Inclusion Granules", "muted_ochre", ["phbhhx", "elastomer", "biodegradable", "pha"], {}),
            ("pha_mcl_pha_fatty_acid_granules", "Medium-Chain-Length (mcl-PHA) Biopolymer Cell", "sage_teal", ["mcl-pha", "pseudomonas", "biopolymer", "granules"], {}),
            ("pha_p4hb_medical_suture_polymer", "Medical-Grade Poly(4-Hydroxybutyrate) Bioplastic", "slate_blue", ["p4hb", "biomedical", "suture", "pha"], {}),
            ("pha_large_cell_morphology_ftsz", "Morphology-Engineered Enlarged High-PHA Rod Cell", "terracotta", ["morphology-engineering", "ftsz", "high-pha", "cell-size"], {}),
            ("pha_90_percent_dcw_hyperaccumulator", "Hyper-Accumulating (>85% DCW) PHA Producer", "muted_ochre", ["hyper-accumulator", "dcw", "phb", "bioplastic"], {}),
            ("pha_co2_knallgas_autotrophic_phb", "CO2 + H2 Autotrophic Carbon-Negative PHB Cell", "sage_teal", ["autotrophic", "co2-to-phb", "cupriavidus", "pha"], {}),
            ("pha_methane_biogas_phb_granules", "Methane-Derived Biodegradable PHB Inclusion Cell", "slate_blue", ["biogas", "methane", "phb", "bioplastic"], {}),
            ("pha_waste_cooking_oil_pha_host", "Waste-Lipid / Cooking-Oil Upcycled PHA Producer", "muted_ochre", ["waste-oil", "circular-economy", "pha", "upcycling"], {}),
            ("pha_plastic_pet_to_pha_upcycling", "Upcycled PET-Monomer to Biodegradable PHA Cell", "terracotta", ["pet-upcycling", "circular-plastics", "pha", "bioplastic"], {}),
            ("pha_marine_biodegradable_polymer", "Marine-Biodegradable PHA Polymer Granule Host", "sage_teal", ["marine-biodegradable", "compostable", "pha", "bioplastic"], {}),
            ("pha_autolysis_solvent_free_harvest", "Inducible Cell-Lysis Solvent-Free PHA Recovery", "dusty_plum", ["autolysis", "downstream", "pha-recovery", "green"], {}),
            ("pha_granule_surface_enzyme_display", "PHA-Bead Phasin-Fused Enzyme Immobilization", "slate_blue", ["pha-beads", "immobilization", "phasin", "biocatalyst"], {}),
            ("pha_granule_vaccine_antigen_bead", "Engineered PHA Biobead Particulate Vaccine", "terracotta", ["pha-biobead", "vaccine", "antigen-display", "granule"], {}),
            ("pha_affinity_tag_protein_purify", "Phasin-Intein Self-Cleaving PHA Affinity Matrix", "dusty_plum", ["phasin-intein", "purification", "pha-bead", "matrix"], {}),
            ("pha_pla_lactate_copolymer_host", "Engineered Poly(Lactate-co-3HB) Bioplastic Cell", "muted_ochre", ["pla-phb", "copolymer", "bioplastic", "metabolic"], {}),
            ("pha_nitrogen_limitation_trigger", "Nitrogen-Limitation Triggered PHA Overflow Storage", "lab_graphite", ["nitrogen-limitation", "storage-polymer", "pha", "fermentation"], {}),
            ("pha_cyanobacteria_solar_phb_cell", "Photosynthetic Solar-Driven PHB Granule Storage", "sage_teal", ["photosynthetic", "solar-phb", "cyanobacteria", "pha"], {}),
            ("pha_lignocellulose_sugar_pha", "Lignocellulosic Hydrolysate-Fed PHA Producer", "terracotta", ["lignocellulose", "biorefinery", "pha", "bioplastic"], {}),
            ("pha_continuous_two_stage_pha", "Continuous Two-Stage Growth-Accumulation PHA", "slate_blue", ["continuous", "two-stage", "pha", "bioprocess"], {}),
            ("pha_synthetic_polythioester_pte", "Non-Natural Polythioester (PTE) Inclusion Granules", "dusty_plum", ["polythioester", "non-natural", "biopolymer", "granules"], {}),
        ],
    ),
    (
        "40_cell_free_biosensor_paper",
        "labware-assays",
        ["OBI:0000070", "SO:0000234", "EDAM:topic_3895"],
        [
            ("cellfree_paper_biosensor_card", "Freeze-Dried Paper-Based Cell-Free Biosensor Card", "slate_blue", ["cell-free", "paper-biosensor", "freeze-dried", "diagnostics"], {"mode": "paper_array"}),
            ("cellfree_wax_printed_microfluidic", "Wax-Printed Cellulose Microfluidic TX-TL Assay", "sage_teal", ["wax-printed", "microfluidic", "paper", "txtl"], {"mode": "paper_array"}),
            ("cellfree_colorimetric_lacz_cprg", "Colorimetric LacZ/CPRG Paper-Spot Pathogen Test", "terracotta", ["colorimetric", "lacz", "cprg", "paper-biosensor"], {"mode": "paper_array"}),
            ("cellfree_heavy_metal_lead_water", "Field-Deployable Water Lead/Arsenic Paper Sensor", "muted_ochre", ["water-quality", "heavy-metal", "lead", "cell-free"], {"mode": "paper_array"}),
            ("cellfree_fluoride_rosalind_water", "ROSALIND Cell-Free RNA-Aptamer Water Diagnostic", "sage_teal", ["rosalind", "water-sensor", "fluoride", "cell-free"], {"mode": "paper_array"}),
            ("cellfree_wearable_mask_biosensor", "Wearable Freeze-Dried Textile Pathogen Biosensor", "dusty_plum", ["wearable", "textile", "freeze-dried", "biosensor"], {"mode": "paper_array"}),
            ("cellfree_multiplex_6spot_viral", "Multiplex 6-Spot Viral-RNA Paper Diagnostic Card", "slate_blue", ["multiplex", "viral-rna", "paper-card", "point-of-care"], {"mode": "paper_array"}),
            ("cellfree_electrochemical_glucose_cf", "Glucose-Meter Readout Cell-Free Paper Diagnostic", "terracotta", ["electrochemical", "glucometer", "cell-free", "poc"], {"mode": "paper_array"}),
            ("cellfree_cold_chain_free_poc_kit", "Cold-Chain-Free Point-of-Care Cell-Free Diagnostic", "muted_ochre", ["cold-chain-free", "point-of-care", "lyophilized", "cell-free"], {"mode": "paper_array"}),
            ("cellfree_on_demand_biomanufacturing", "On-Demand Portable Cell-Free Biologic Synthesis", "dusty_plum", ["on-demand", "portable", "txtl", "biomanufacturing"], {"mode": "paper_array"}),
            ("cellfree_antibiotic_residue_spot", "Food-Safety Tetracycline Residue Paper Biosensor", "sage_teal", ["food-safety", "antibiotic-residue", "paper", "cell-free"], {"mode": "paper_array"}),
            ("cellfree_smartphone_optical_card", "Smartphone-Readable Colorimetric TX-TL Spot Array", "lab_graphite", ["smartphone", "optical", "spot-array", "cell-free"], {"mode": "paper_array"}),
            ("cellfree_toehold_switch_rna_sensor", "Toehold-Switch RNA Hairpin Trigger Biosensor", "slate_blue", ["toehold-switch", "rna-sensor", "hairpin", "cell-free"], {"mode": "toehold_switch"}),
            ("cellfree_nasba_toehold_zika_test", "Isothermal NASBA-Coupled Toehold Viral Sensor", "terracotta", ["nasba", "toehold", "isothermal", "diagnostics"], {"mode": "toehold_switch"}),
            ("cellfree_snp_single_base_toehold", "Single-Nucleotide-Specific SNIPR Toehold Switch", "dusty_plum", ["snp", "snipr", "toehold-switch", "rna"], {"mode": "toehold_switch"}),
            ("cellfree_cas13_sherlock_paper_read", "Cas13a Collateral-Cleavage RNA Biosensor Switch", "sage_teal", ["cas13a", "collateral-cleavage", "rna-sensor", "diagnostics"], {"mode": "toehold_switch"}),
            ("cellfree_ribocomputing_logic_rna", "RNA Ribocomputing Multi-Input Toehold Logic Gate", "muted_ochre", ["ribocomputing", "rna-logic", "toehold", "synbio"], {"mode": "toehold_switch"}),
            ("cellfree_broccoli_aptamer_fluor", "Fluorescent RNA-Aptamer Transcription Biosensor", "sage_teal", ["rna-aptamer", "broccoli", "fluorescent", "cell-free"], {"mode": "toehold_switch"}),
            ("cellfree_allosteric_tf_txtl_sensor", "Allosteric Transcription-Factor Cell-Free Sensor", "slate_blue", ["allosteric-tf", "cell-free", "biosensor", "small-molecule"], {"mode": "toehold_switch"}),
            ("cellfree_zinc_micronutrient_sensor", "Nutritional Zinc-Deficiency Cell-Free Biosensor", "muted_ochre", ["zinc", "micronutrient", "biosensor", "cell-free"], {"mode": "toehold_switch"}),
            ("cellfree_quorum_ahl_pathogen_test", "Pseudomonas AHL Biomarker Cell-Free Diagnostic", "terracotta", ["ahl", "pathogen", "biomarker", "cell-free"], {"mode": "toehold_switch"}),
            ("cellfree_three_way_junction_rna", "3WJ-Repressor Translational RNA Switch Sensor", "dusty_plum", ["3wj", "rna-switch", "translation", "synbio"], {"mode": "toehold_switch"}),
            ("cellfree_eukaryotic_toehold_e_toe", "Eukaryotic IRES-Gated eToehold RNA Sensor", "slate_blue", ["etoehold", "ires", "eukaryotic", "rna-switch"], {"mode": "toehold_switch"}),
            ("cellfree_amplified_feedback_sensor", "Autocatalytic Positive-Feedback Cell-Free Sensor", "terracotta", ["autocatalytic", "signal-amplification", "biosensor", "cell-free"], {"mode": "toehold_switch"}),
            ("cellfree_linear_dna_gams_express", "GamS-Protected Linear PCR-Template TX-TL Sensor", "lab_graphite", ["gams", "linear-dna", "txtl", "cell-free"], {"mode": "toehold_switch"}),
        ],
    ),
])


# ===========================================================================
# EXACT SVG BOUNDING-BOX PARSER & STRICT V3 QUALITY-GATE VALIDATOR
# ===========================================================================

def _update_bbox(box: List[float], x: float, y: float, pad: float = 0.0) -> None:
    if x - pad < box[0]:
        box[0] = x - pad
    if y - pad < box[1]:
        box[1] = y - pad
    if x + pad > box[2]:
        box[2] = x + pad
    if y + pad > box[3]:
        box[3] = y + pad


def _path_bbox(d: str, box: List[float], pad: float) -> None:
    tokens = PATH_TOKEN_RE.findall(d)
    i = 0
    n = len(tokens)
    cmd = ""
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0

    def is_cmd(tok: str) -> bool:
        return len(tok) == 1 and tok.isalpha()

    while i < n:
        if is_cmd(tokens[i]):
            cmd = tokens[i]
            i += 1
        if cmd in ("Z", "z"):
            cx, cy = sx, sy
            continue
        if cmd in ("M", "m"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            if cmd == "m":
                cx += x
                cy += y
            else:
                cx, cy = x, y
            sx, sy = cx, cy
            _update_bbox(box, cx, cy, pad)
            cmd = "l" if cmd == "m" else "L"
        elif cmd in ("L", "l"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            if cmd == "l":
                cx += x
                cy += y
            else:
                cx, cy = x, y
            _update_bbox(box, cx, cy, pad)
        elif cmd in ("H", "h"):
            x = float(tokens[i])
            i += 1
            cx = (cx + x) if cmd == "h" else x
            _update_bbox(box, cx, cy, pad)
        elif cmd in ("V", "v"):
            y = float(tokens[i])
            i += 1
            cy = (cy + y) if cmd == "v" else y
            _update_bbox(box, cx, cy, pad)
        elif cmd in ("Q", "q"):
            qx, qy, x, y = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            i += 4
            if cmd == "q":
                qx += cx
                qy += cy
                x += cx
                y += cy
            # Exact quadratic Bezier extremum check + endpoints
            _update_bbox(box, cx, cy, pad)
            _update_bbox(box, x, y, pad)
            for p0, p1, p2, is_x in ((cx, qx, x, True), (cy, qy, y, False)):
                denom = p0 - 2.0 * p1 + p2
                if abs(denom) > 1e-9:
                    t = (p0 - p1) / denom
                    if 0.0 < t < 1.0:
                        val = (1 - t) * (1 - t) * p0 + 2 * (1 - t) * t * p1 + t * t * p2
                        if is_x:
                            _update_bbox(box, val, cy, pad)
                        else:
                            _update_bbox(box, cx, val, pad)
            cx, cy = x, y
        elif cmd in ("C", "c"):
            x1, y1, x2, y2, x, y = (float(tokens[i + k]) for k in range(6))
            i += 6
            if cmd == "c":
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
                x += cx
                y += cy
            for px, py in ((cx, cy), (x1, y1), (x2, y2), (x, y)):
                _update_bbox(box, px, py, pad)
            cx, cy = x, y
        elif cmd in ("A", "a"):
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            # rot, large_arc, sweep
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            i += 7
            x0, y0 = cx, cy
            if cmd == "a":
                x += cx
                y += cy
            _update_bbox(box, x0, y0, pad)
            _update_bbox(box, x, y, pad)
            # Conservative circle/arc extent around midpoint for half/full arcs (exact for our axis-aligned arcs)
            mx, my = 0.5 * (x0 + x), 0.5 * (y0 + y)
            if abs(y - y0) < 1e-3 and abs(abs(x - x0) - 2.0 * rx) < 1e-2:
                _update_bbox(box, mx - rx, my - ry, pad)
                _update_bbox(box, mx + rx, my + ry, pad)
            elif abs(x - x0) < 1e-3 and abs(abs(y - y0) - 2.0 * ry) < 1e-2:
                _update_bbox(box, mx - rx, my - ry, pad)
                _update_bbox(box, mx + rx, my + ry, pad)
            else:
                _update_bbox(box, mx, my, pad)
            cx, cy = x, y
        else:
            break


def compute_svg_stats(svg_text: str) -> Tuple[int, Tuple[float, float, float, float], List[str]]:
    """Return (primitive_count, (min_x, min_y, max_x, max_y), extra_errors)."""
    root = ET.fromstring(svg_text)
    prim_count = 0
    box = [999.0, 999.0, -999.0, -999.0]
    errs: List[str] = []

    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag not in PRIMITIVE_TAGS:
            continue
        prim_count += 1
        stroke = (elem.attrib.get("stroke") or "none").strip().lower()
        sw = parse_float(elem.attrib.get("stroke-width")) or 0.0
        pad = 0.5 * sw if stroke != "none" else 0.0

        # Verify only approved Editorial Flat hex colors are used
        for attr in ("fill", "stroke"):
            val = (elem.attrib.get(attr) or "").strip()
            if val.startswith("#") and val.upper() not in ALLOWED_PALETTE_HEXES:
                errs.append(f"unapproved hex color {val} on {attr}")

        if tag == "circle":
            cx = float(elem.attrib["cx"])
            cy = float(elem.attrib["cy"])
            r = float(elem.attrib["r"])
            _update_bbox(box, cx - r, cy - r, pad)
            _update_bbox(box, cx + r, cy + r, pad)
        elif tag == "ellipse":
            cx = float(elem.attrib["cx"])
            cy = float(elem.attrib["cy"])
            rx = float(elem.attrib["rx"])
            ry = float(elem.attrib["ry"])
            _update_bbox(box, cx - rx, cy - ry, pad)
            _update_bbox(box, cx + rx, cy + ry, pad)
        elif tag == "rect":
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            _update_bbox(box, x, y, pad)
            _update_bbox(box, x + w, y + h, pad)
        elif tag == "line":
            x1 = float(elem.attrib["x1"])
            y1 = float(elem.attrib["y1"])
            x2 = float(elem.attrib["x2"])
            y2 = float(elem.attrib["y2"])
            _update_bbox(box, x1, y1, pad)
            _update_bbox(box, x2, y2, pad)
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(elem.attrib.get("points", ""))]
            for j in range(0, len(nums) - 1, 2):
                _update_bbox(box, nums[j], nums[j + 1], pad)
        elif tag == "path":
            _path_bbox(elem.attrib.get("d", ""), box, pad)

    return prim_count, (box[0], box[1], box[2], box[3]), errs


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    assert len(CATALOG_SPECS) == 40, f"Expected 40 archetypes, got {len(CATALOG_SPECS)}"

    for arch_key, default_cat, default_ont, entries in CATALOG_SPECS:
        renderer = ARCHETYPE_RENDERERS[arch_key]
        assert len(entries) == 25, f"Archetype {arch_key}: expected 25 entries, got {len(entries)}"
        for v, (slug, title, pal_name, tags, cfg) in enumerate(entries):
            iid = f"{PREFIX}{slug}"
            p = PALETTES[pal_name]
            sec = PALETTES[SECONDARY_PALETTE[pal_name]]
            els = renderer(p, sec, v, cfg)
            comment = f"{iid} | {title} | {arch_key}"
            svg_text = svg_doc(comment, els)
            records.append(
                {
                    "id": iid,
                    "title": title,
                    "category": cfg.get("category", default_cat),
                    "collection": DOMAIN_TITLE,
                    "palette": pal_name,
                    "license": "CC0-1.0",
                    "tags": list(tags),
                    "ontology": list(default_ont),
                    "svg": svg_text,
                }
            )
    return records


def validate_and_write(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} icons, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}
    errors: List[str] = []
    cat_counts: Counter[str] = Counter()
    pal_counts: Counter[str] = Counter()
    prim_min, prim_max = 999, 0
    global_bbox = [999.0, 999.0, -999.0, -999.0]

    lines: List[str] = []
    for rec in records:
        iid = rec["id"]
        title = rec["title"]
        cat = rec["category"]
        svg = rec["svg"]

        if not iid.startswith(PREFIX) or not VALID_ID_RE.match(iid):
            errors.append(f"invalid id: {iid}")
        if rec.get("license") != "CC0-1.0":
            errors.append(f"{iid}: invalid license '{rec.get('license')}'")
        if iid in seen_ids:
            errors.append(f"duplicate id: {iid}")
        seen_ids.add(iid)

        if cat not in VALID_VISUAL_CATEGORIES:
            errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[rec["palette"]] += 1

        # Trademark firewalls (ingest_common + domain regex on id, title, tags, svg)
        tm = check_trademark(iid, title, "FigSmith Editorial")
        if tm:
            errors.append(f"{iid}: ingest_common trademark '{tm}'")
        tm_haystack = f"{iid} {title} {' '.join(rec['tags'])}"
        m_tm = SYNBIO_TRADEMARK_RE.search(tm_haystack)
        if m_tm:
            errors.append(f"{iid}: domain trademark '{m_tm.group(0)}'")

        # Official SVG linter
        l_errs = lint_svg_str(svg)
        if l_errs:
            errors.append(f"{iid}: lint_svg_str: {'; '.join(l_errs)}")

        # Strict V3 primitive count (8..50), palette check, and painted bounds [14, 14, 114, 114]
        p_cnt, bbox, extra_errs = compute_svg_stats(svg)
        prim_min = min(prim_min, p_cnt)
        prim_max = max(prim_max, p_cnt)
        global_bbox[0] = min(global_bbox[0], bbox[0])
        global_bbox[1] = min(global_bbox[1], bbox[1])
        global_bbox[2] = max(global_bbox[2], bbox[2])
        global_bbox[3] = max(global_bbox[3], bbox[3])

        if not (8 <= p_cnt <= 50):
            errors.append(f"{iid}: primitive count {p_cnt} outside [8, 50]")
        if bbox[0] < 14.0 or bbox[1] < 14.0 or bbox[2] > 114.0 or bbox[3] > 114.0:
            errors.append(
                f"{iid}: bbox [{bbox[0]:.2f}, {bbox[1]:.2f}, {bbox[2]:.2f}, {bbox[3]:.2f}] exceeds [14, 14, 114, 114]"
            )
        for ee in extra_errs:
            errors.append(f"{iid}: {ee}")

        # Full, comment-stripped, and colorless geometry uniqueness hashes
        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        colorless = HEX_COLOR_RE.sub("#HEX", geom_only)
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            errors.append(f"duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            errors.append(f"duplicate comment-stripped geometry: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless in seen_colorless:
            errors.append(f"duplicate colorless geometry: {iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))

    if errors:
        raise AssertionError(
            f"Validation failed with {len(errors)} error(s). First 15:\n  - "
            + "\n  - ".join(errors[:15])
        )

    assert len(seen_ids) == EXPECTED_COUNT
    assert len(seen_geom) == EXPECTED_COUNT
    assert len(seen_colorless) == EXPECTED_COUNT

    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )

    # Round-trip verification with zstd -dc
    decoded = subprocess.run(
        ["zstd", "-dc", str(OUT_ZST)],
        check=True,
        capture_output=True,
    ).stdout
    assert decoded == raw_jsonl, "zstd -dc round-trip byte mismatch"
    rt_rows = [json.loads(line) for line in decoded.decode("utf-8").splitlines() if line.strip()]
    assert len(rt_rows) == EXPECTED_COUNT, f"Round-trip row count {len(rt_rows)} != {EXPECTED_COUNT}"

    return {
        "shard_path": str(OUT_ZST),
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "archetypes": len(ARCHETYPE_RENDERERS),
        "icon_count": len(rt_rows),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_geometry_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "primitive_range": [prim_min, prim_max],
        "global_painted_bbox": [round(x, 2) for x in global_bbox],
        "raw_jsonl_kb": round(len(raw_jsonl) / 1024.0, 2),
        "zst_size_kb": round(OUT_ZST.stat().st_size / 1024.0, 2),
        "zstd_roundtrip_verified": True,
        "category_counts": dict(sorted(cat_counts.items())),
        "palette_counts": dict(sorted(pal_counts.items())),
    }


def main() -> int:
    records = build_records()
    report = validate_and_write(records)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
