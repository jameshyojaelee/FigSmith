#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 06:
Precision Oncology, Liquid Biopsy & TME Spatial Architecture (1,000 icons).

Generates 1,000 net-new, scientifically authentic CC0-1.0 Editorial Flat-Scientific
SVG icons across 40 genuinely distinct geometric archetype renderers (prefix
`fs_ed_oc3_`) and writes:
    corpus/editorial_scientific/expansion_v3/shard_v3_06.jsonl.zst

Strict quality gates enforced before writing:
  - Exact 1,000 icons, prefix `fs_ed_oc3_`, zero ID collisions
  - 0 `lint_svg_str` errors (viewBox="0 0 128 128", zero <text>/gradients/filters/black strokes)
  - Strictly 8..50 primitives per icon, painted bounds inside [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped geometry hashes AND 1,000/1,000 unique colorless hashes
  - 0 trademark leaks and 100% valid visual categories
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

THIS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = THIS_DIR.parent
REPO_ROOT = THIS_DIR.parents[1]
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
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

DOMAIN_TITLE = "Precision Oncology, Liquid Biopsy & TME Spatial Architecture"
PREFIX = "fs_ed_oc3_"
TARGET_COUNT = 1000
EXPANSION_V3_DIR = kit.EDITORIAL_DIR / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_06.jsonl.zst"

EXTRA_ONCO_TRADEMARKS: Tuple[str, ...] = (
    r"\bkeytruda\b",
    r"\bopdivo\b",
    r"\byervoy\b",
    r"\btecentriq\b",
    r"\bimfinzi\b",
    r"\bbavencio\b",
    r"\benhertu\b",
    r"\bkadcyla\b",
    r"\btrodelvy\b",
    r"\bpadcev\b",
    r"\badcetris\b",
    r"\bkymriah\b",
    r"\byescarta\b",
    r"\btecartus\b",
    r"\bbreyanzi\b",
    r"\babecma\b",
    r"\bcarvykti\b",
    r"\bguardant\w*\b",
    r"\bfoundationone\b",
    r"\bsignatera\b",
    r"\bcellsearch\b",
    r"\bgalleri\b",
    r"\boncotype\b",
    r"\bmammaprint\b",
    r"\bherceptin\b",
    r"\bavastin\b",
    r"\brituxan\b",
    r"\bgleevec\b",
    r"\btagrisso\b",
    r"\blynparza\b",
    r"\bvisium\b",
    r"\bxenium\b",
    r"\bcosmx\b",
    r"\bgeomx\b",
    r"\bphenocycler\b",
    r"\bakoya\b",
    r"\bnanostring\b",
    r"\bbiorender\b",
)

# ---------------------------------------------------------------------------
# Reusable Clamped Vector Geometry Helpers (safe margin inside [16, 112])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def safe_circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "detail",
) -> str:
    rr = max(0.8, min(r, 44.0))
    return circle(
        clamp(cx, 16.0 + rr, 112.0 - rr),
        clamp(cy, 16.0 + rr, 112.0 - rr),
        rr,
        fill=fill,
        stroke=stroke,
        sw=sw,
        role=role,
    )


def safe_ellipse(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    rot_deg: float = 0.0,
) -> str:
    rm = max(rx, ry) if abs(rot_deg) > 0.1 else rx
    rym = max(rx, ry) if abs(rot_deg) > 0.1 else ry
    ccx = clamp(cx, 16.0 + rm, 112.0 - rm)
    ccy = clamp(cy, 16.0 + rym, 112.0 - rym)
    tf = f"rotate({fmt(rot_deg)} {fmt(ccx)} {fmt(ccy)})" if abs(rot_deg) > 0.1 else None
    return ellipse(ccx, ccy, rx, ry, fill=fill, stroke=stroke, sw=sw, role=role, transform=tf)


def safe_rect(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    rx: float = 0.0,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
) -> str:
    x0 = clamp(x, 16.0, 110.0)
    y0 = clamp(y, 16.0, 110.0)
    ww = max(1.5, min(w, 112.0 - x0))
    hh = max(1.5, min(h, 112.0 - y0))
    return rect(x0, y0, ww, hh, rx=rx, fill=fill, stroke=stroke, sw=sw, role=role)


def dashed_circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.1,
    dash: str = "3 2",
) -> str:
    rr = max(1.5, min(r, 44.0))
    ccx = clamp(cx, 16.0 + rr, 112.0 - rr)
    ccy = clamp(cy, 16.0 + rr, 112.0 - rr)
    d = (
        f"M {fmt(ccx - rr)} {fmt(ccy)} "
        f"A {fmt(rr)} {fmt(rr)} 0 1 0 {fmt(ccx + rr)} {fmt(ccy)} "
        f"A {fmt(rr)} {fmt(rr)} 0 1 0 {fmt(ccx - rr)} {fmt(ccy)}"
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
    head: float = 3.8,
    dash: str | None = None,
    inhib: bool = False,
) -> List[str]:
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    els = [line(x1, y1, x2, y2, stroke=stroke, sw=sw, role="detail", dash=dash)]
    if inhib:
        els.append(
            line(
                clamp(x2 - nx * head * 0.9),
                clamp(y2 - ny * head * 0.9),
                clamp(x2 + nx * head * 0.9),
                clamp(y2 + ny * head * 0.9),
                stroke=stroke,
                sw=min(1.6, sw + 0.15),
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (clamp(bx + nx * head * 0.56), clamp(by + ny * head * 0.56))
        p2 = (clamp(bx - nx * head * 0.56), clamp(by - ny * head * 0.56))
        els.append(
            path(
                f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
                fill="none",
                stroke=stroke,
                sw=sw,
                role="contour",
            )
        )
    return els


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
    head: float = 3.6,
    dash: str | None = None,
    inhib: bool = False,
) -> List[str]:
    x1, y1 = clamp(x1), clamp(y1)
    cx, cy = clamp(cx), clamp(cy)
    x2, y2 = clamp(x2), clamp(y2)
    d = f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}"
    els = [path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash)]
    dx, dy = x2 - cx, y2 - cy
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return els
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    if inhib:
        els.append(
            line(
                clamp(x2 - nx * head * 0.85),
                clamp(y2 - ny * head * 0.85),
                clamp(x2 + nx * head * 0.85),
                clamp(y2 + ny * head * 0.85),
                stroke=stroke,
                sw=min(1.6, sw + 0.15),
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (clamp(bx + nx * head * 0.56), clamp(by + ny * head * 0.56))
        p2 = (clamp(bx - nx * head * 0.56), clamp(by - ny * head * 0.56))
        els.append(
            path(
                f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x2)} {fmt(y2)} L {fmt(p2[0])} {fmt(p2[1])}",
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
    wobble: float = 0.09,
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


def dot_cloud_path(pts: Sequence[Tuple[float, float]], r: float, fill: str, stroke: str) -> str:
    rr = max(0.8, min(r, 6.0))
    rs, r2s = fmt(rr), fmt(2.0 * rr)
    cmds = []
    for x, y in pts:
        xx = clamp(x, 16.0 + rr, 112.0 - rr)
        yy = clamp(y, 16.0 + rr, 112.0 - rr)
        cmds.append(
            f"M {fmt(xx - rr)} {fmt(yy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=0.9, role="detail")


def mini_igg(cx: float, cy: float, sc: float, rot_deg: float, p: Dict[str, str], sw: float = 1.3) -> str:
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
    return path(d, fill="none", stroke=p["stroke"], sw=sw, role="contour")


def mini_cell(
    cx: float,
    cy: float,
    r: float,
    p: Dict[str, str],
    *,
    nuc_scale: float = 0.52,
    nuc_dx: float = 0.0,
    nuc_dy: float = 0.0,
) -> List[str]:
    rr = max(2.8, min(r, 24.0))
    ccx = clamp(cx, 16.0 + rr, 112.0 - rr)
    ccy = clamp(cy, 16.0 + rr, 112.0 - rr)
    return [
        circle(ccx, ccy, rr, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"),
        circle(ccx + nuc_dx, ccy + nuc_dy, rr * nuc_scale, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"),
    ]


def wavy_fiber(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    waves: float,
    phase: float = 0.0,
    n_pts: int = 16,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(n_pts + 1):
        u = i / n_pts
        off = amp * math.sin(2.0 * math.pi * waves * u + phase)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])


# ===========================================================================
# 40 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 1. Immune-Inflamed vs Immune-Excluded vs Immune-Desert TME ------------
def arch_tme_immune_phenotypes(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pheno = sp.get("pheno", "inflamed")  # inflamed, excluded, desert, perivascular, suppressed
    k = int(sp.get("k", 0))
    ang0 = (k % 7) * 0.42
    r_outer = 43.0 - (k % 3) * 1.4
    r_nest = 25.0 + (k % 4) * 1.1

    # Outer TME stroma boundary
    els.append(path(closed_blob(64, 64, r_outer, r_outer * 0.94, n=14, wobble=0.05, phase=ang0, freq=4),
                    fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    # Central tumor cell nest
    els.append(path(closed_blob(64, 64, r_nest, r_nest * 0.92, n=12, wobble=0.10, phase=ang0 + 0.9, freq=3),
                    fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Individual tumor cells packed inside the nest (batched nuclei + contours)
    t_centers = []
    n_tc = 5 + (k % 3)
    for i in range(n_tc):
        th = ang0 + 2.0 * math.pi * i / n_tc
        rad = 11.5 + (i % 2) * 3.2
        t_centers.append((64.0 + rad * math.cos(th), 64.0 + rad * math.sin(th)))
    t_centers.append((64.0 + (k % 3 - 1) * 1.8, 64.0 + ((k // 3) % 3 - 1) * 1.6))
    els.append(dot_cloud_path(t_centers, 5.2, p["base"], p["stroke"]))
    els.append(dot_cloud_path([(x + 0.8, y - 0.6) for x, y in t_centers], 2.1, p["shade"], p["stroke"]))

    if pheno == "inflamed":
        # Abundant CTLs infiltrating deep inside the tumor parenchyma
        tcell_pts = []
        for i in range(9):
            th = ang0 + 0.35 + 2.0 * math.pi * i / 9.0
            rad = (8.0 + (i % 3) * 7.5) if i < 6 else 31.0
            tcell_pts.append((64.0 + rad * math.cos(th), 64.0 + rad * math.sin(th)))
        els.append(dot_cloud_path(tcell_pts, 3.3, sec["base"], sec["stroke"]))
        # Cytolytic attack arrows inward
        for i in range(3):
            th = ang0 + 2.0 * math.pi * i / 3.0
            els.extend(arrow_seg(64 + 34 * math.cos(th), 64 + 34 * math.sin(th),
                                 64 + 21 * math.cos(th), 64 + 21 * math.sin(th), sec["stroke"], sw=1.15, head=3.0))
    elif pheno == "excluded":
        # Dense fibrotic CAF stromal ring trapping T cells at the outer rim
        els.append(dashed_circle(64, 64, r_nest + 4.5, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, dash="5 2.5"))
        els.append(dashed_circle(64, 64, r_nest + 7.5, stroke=PALETTES["muted_ochre"]["base"], sw=1.15, dash="4 3"))
        rim_pts = []
        for i in range(10):
            th = ang0 + 2.0 * math.pi * i / 10.0
            rad = r_nest + 11.5 + (i % 2) * 2.2
            rim_pts.append((64.0 + rad * math.cos(th), 64.0 + rad * math.sin(th)))
        els.append(dot_cloud_path(rim_pts, 3.1, sec["base"], sec["stroke"]))
        # Blocked entry T-bars
        for i in range(2):
            th = ang0 + math.pi * i + 0.4
            els.extend(arrow_seg(64 + 38 * math.cos(th), 64 + 38 * math.sin(th),
                                 64 + (r_nest + 6) * math.cos(th), 64 + (r_nest + 6) * math.sin(th),
                                 PALETTES["terracotta"]["stroke"], sw=1.15, head=3.2, inhib=True))
    elif pheno == "desert":
        # Cold acellular stroma, sparse fibrotic dashes, zero infiltrating T cells
        els.append(dashed_circle(64, 64, r_nest + 9.0, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="2 5"))
        els.append(line(26, 28 + (k % 4) * 3, 40, 28 + (k % 4) * 3, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0, dash="3 2"))
        els.append(line(86, 98 - (k % 4) * 3, 102, 98 - (k % 4) * 3, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0, dash="3 2"))
        # Single distant unprimed lymphocyte far outside
        els.append(safe_circle(24 + (k % 3) * 4, 102 - (k % 3) * 3, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.05))
    elif pheno == "perivascular":
        # Vessel cutting edge of tumor with T cells cuffed tightly around vessel
        ang_v = ang0 + k * 0.27
        els.append(path(wavy_fiber(22, 96, 106, 30, 5.5 + (k % 4) * 0.8, 1.3, phase=ang_v), fill="none",
                        stroke=PALETTES["terracotta"]["tint"], sw=1.8, role="detail"))
        els.append(path(wavy_fiber(22, 96, 106, 30, 5.5 + (k % 4) * 0.8, 1.3, phase=ang_v), fill="none",
                        stroke=PALETTES["terracotta"]["stroke"], sw=1.25, role="contour", dash="6 2"))
        cuff = [(32 + i * 10 + (k % 3), 86 - i * 8 + ((i + k) % 2) * 5) for i in range(6)]
        els.append(dot_cloud_path(cuff, 3.0, sec["base"], sec["stroke"]))
        # Perivascular retention barrier & endothelial margin cues
        els.extend(arrow_seg(36 + (k % 4) * 5, 84 - (k % 4) * 4, 48 + (k % 4) * 4, 72 - (k % 4) * 3,
                             PALETTES["terracotta"]["stroke"], sw=1.1, head=3.0, inhib=True))
        els.append(dashed_circle(64, 64, r_nest + 5.5, stroke=sec["shade"], sw=0.95, dash="3 3"))
    else:
        # Altered immunosuppressed: sparse exhausted T cells + myeloid suppressors
        t_pts = [(64 + 19 * math.cos(ang0 + i * 1.5), 64 + 19 * math.sin(ang0 + i * 1.5)) for i in range(4)]
        m_pts = [(64 + 31 * math.cos(ang0 + 0.7 + i * 1.5), 64 + 31 * math.sin(ang0 + 0.7 + i * 1.5)) for i in range(4)]
        els.append(dot_cloud_path(t_pts, 2.8, sec["tint"], sec["stroke"]))
        els.append(dot_cloud_path(m_pts, 4.0, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
        els.extend(arrow_seg(m_pts[0][0], m_pts[0][1], t_pts[0][0], t_pts[0][1], PALETTES["terracotta"]["stroke"], sw=1.1, head=3.0, inhib=True))
    return els


# --- 2. TME Spatial Neighborhood & Invasive Margin -------------------------
def arch_tme_spatial_margin(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    layout = sp.get("layout", "margin")  # margin, graph, niche_ring, gradient
    k = int(sp.get("k", 0))
    shift = ((k % 9) - 4) * 1.9
    ph = k * 0.43

    # Tissue frame
    els.append(safe_rect(18, 20, 92, 88, rx=6, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))

    if layout == "margin":
        # Wavy tumor-stroma invasive boundary separating tumor core (left) and stroma (right)
        bx = 58.0 + shift
        wave = 6.0 + (k % 5) * 1.4
        tumor_d = (
            f"M 18 20 L {fmt(bx)} 20 Q {fmt(bx + wave)} 42 {fmt(bx - wave * 0.7)} 64 "
            f"Q {fmt(bx + wave * 0.9)} 86 {fmt(bx - 2)} 108 L 18 108 Z"
        )
        els.append(path(tumor_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Tumor core nuclei left
        tc = [(28 + (i % 2) * (13 + k % 4), 32 + (i // 2) * 19 + ((i + k) % 4) * 1.5) for i in range(6)]
        els.append(dot_cloud_path(tc, 4.2, p["base"], p["stroke"]))
        # Immune margin infiltrate along wave + stroma cells right
        im = [(bx + 7 + ((i + k) % 3) * 3.5, 29 + i * 13.5) for i in range(6)]
        els.append(dot_cloud_path(im, 3.1, sec["base"], sec["stroke"]))
        # Spatial proximity edges
        edge_cmds = []
        for i in range(len(im) - 1):
            edge_cmds.append(f"M {fmt(im[i][0])} {fmt(im[i][1])} L {fmt(im[i+1][0])} {fmt(im[i+1][1])}")
        for i in range(3):
            edge_cmds.append(f"M {fmt(tc[2*i+1][0])} {fmt(tc[2*i+1][1])} L {fmt(im[2*i][0])} {fmt(im[2*i][1])}")
        els.append(path(" ".join(edge_cmds), fill="none", stroke=sec["shade"], sw=0.95, role="detail", dash="2.5 2"))
        # Stroma fibroblasts far right
        for j, fy in enumerate((35, 63, 89)):
            els.append(safe_ellipse(96 - (k % 3) * 1.2, fy + ((k + j) % 5 - 2) * 1.8, 7.5, 2.4, fill=PALETTES["muted_ochre"]["tint"],
                                    stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, rot_deg=65 + ((k + j) % 5) * 6))
    elif layout == "graph":
        # Spatial cellular neighborhood graph (Delaunay/kNN tissue map)
        nodes = [
            (32, 34), (56, 30), (84, 34), (96, 56),
            (40, 58), (64, 54), (82, 66),
            (30, 84), (56, 86), (86, 92),
        ]
        nodes = [
            (
                clamp(x + 4.2 * math.cos(ph + i * 1.1), 24, 104),
                clamp(y + 3.8 * math.sin(ph + i * 1.3), 26, 102),
            )
            for i, (x, y) in enumerate(nodes)
        ]
        edges = [(0, 1), (1, 2), (2, 3), (0, 4), (1, 4), (1, 5), (2, 5), (2, 6), (3, 6),
                 (4, 5), (5, 6), (4, 7), (4, 8), (5, 8), (6, 9), (7, 8), (8, 9)]
        ecmds = [f"M {fmt(nodes[a][0])} {fmt(nodes[a][1])} L {fmt(nodes[b][0])} {fmt(nodes[b][1])}" for a, b in edges]
        els.append(path(" ".join(ecmds), fill="none", stroke=PALETTES["lab_graphite"]["base"], sw=1.0, role="detail"))
        els.append(dot_cloud_path(nodes[:4], 4.6, p["base"], p["stroke"]))
        els.append(dot_cloud_path(nodes[4:7], 4.0, sec["base"], sec["stroke"]))
        els.append(dot_cloud_path(nodes[7:], 4.2, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
        # Highlighted central hub interaction rings & spatial niche scale ticks
        hub_i = 4 + (k % 3)
        els.append(dashed_circle(nodes[hub_i][0], nodes[hub_i][1], 10.5 + (k % 3), stroke=sec["stroke"], sw=1.0, dash="2.5 2"))
        els.append(safe_circle(nodes[k % 4][0], nodes[k % 4][1], 7.2, fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(24, 102, 44, 102, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2, role="detail"))
        els.append(line(24, 99, 24, 105, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0, role="detail"))
        els.append(line(44, 99, 44, 105, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0, role="detail"))
    else:
        # Concentric spatial ecotype / niche rings with radial interaction rays
        cx_r = 64.0 + shift * 0.6
        cy_r = 64.0 + ((k % 5) - 2) * 1.4
        r_mid = 20.5 + (k % 4) * 1.3
        els.append(safe_circle(cx_r, cy_r, 34, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.append(dashed_circle(cx_r, cy_r, r_mid, stroke=sec["stroke"], sw=1.15, dash="4 2.5"))
        els.append(safe_circle(cx_r, cy_r, 10.0 + (k % 3) * 0.9, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(safe_circle(cx_r, cy_r, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(cx_r - 34, cy_r, cx_r - 12, cy_r, stroke=p["shade"], sw=0.95, dash="2 2"))
        els.append(line(cx_r + 12, cy_r, cx_r + 34, cy_r, stroke=p["shade"], sw=0.95, dash="2 2"))
        n_a = 5 + (k % 4)
        n_b = 7 + (k % 4)
        ring_a = [(cx_r + (r_mid - 4.5) * math.cos(i * 2.0 * math.pi / n_a + ph),
                   cy_r + (r_mid - 4.5) * math.sin(i * 2.0 * math.pi / n_a + ph)) for i in range(n_a)]
        ring_b = [(cx_r + 29 * math.cos(i * 2.0 * math.pi / n_b + ph * 0.7),
                   cy_r + 29 * math.sin(i * 2.0 * math.pi / n_b + ph * 0.7)) for i in range(n_b)]
        els.append(dot_cloud_path(ring_a, 3.0, sec["base"], sec["stroke"]))
        els.append(dot_cloud_path(ring_b, 2.8, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
    return els


# --- 3. Tertiary Lymphoid Structures (TLS: B-Follicle + T-Zone + HEV) ------
def arch_tls_follicle_hev(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "mature_gc")  # mature_gc, primary_follicle, aggregate, peritumoral
    k = int(sp.get("k", 0))
    ang = k * 0.41

    # Outer lymphoid capsule / peritumoral stroma
    els.append(path(closed_blob(64, 64, 44, 39, n=14, wobble=0.06, phase=ang, freq=3),
                    fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))

    # B-cell follicle zone (left/upper)
    bx = 49.0 + ((k % 5) - 2) * 1.8
    by = 57.0 + (((k * 3) % 5) - 2) * 1.6
    r_b = 20.5 + (k % 4) * 0.8
    els.append(safe_circle(bx, by, r_b, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    if stage == "mature_gc":
        # Germinal center light/dark zone inner ring + FDC reticulum mesh
        els.append(dashed_circle(bx, by, 12.8 + (k % 3) * 0.8, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, dash="3 2"))
        n_b = 5 + (k % 3)
        b_pts = [(bx + 8.5 * math.cos(ang + i * 2.0 * math.pi / n_b), by + 8.5 * math.sin(ang + i * 2.0 * math.pi / n_b)) for i in range(n_b)]
        els.append(dot_cloud_path(b_pts, 2.7, p["base"], p["stroke"]))
        # FDC stellate center
        els.append(path(dendritic_star(bx, by, 2.5, 6.0, 5 + (k % 2), phase=ang), fill=PALETTES["muted_ochre"]["base"],
                        stroke=PALETTES["muted_ochre"]["stroke"], sw=0.95, role="detail"))
    else:
        n_b = 5 + (k % 4)
        b_pts = [(bx + 10.0 * math.cos(ang + i * 2.0 * math.pi / n_b), by + 10.0 * math.sin(ang + i * 2.0 * math.pi / n_b)) for i in range(n_b)]
        b_pts.append((bx, by))
        els.append(dot_cloud_path(b_pts, 3.0, p["base"], p["stroke"]))

    # Parafollicular T-cell zone (right/lower)
    tx = 81.0 - ((k % 5) - 2) * 1.4
    ty = 66.0 + (((k + 2) % 5) - 2) * 1.6
    els.append(path(closed_blob(tx, ty, 19.0, 22.0, n=10, wobble=0.08, phase=ang + 1.1, freq=3),
                    fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    n_t = 5 + (k % 3)
    t_pts = [(tx + 9.0 * math.cos(ang + i * 2.0 * math.pi / n_t), ty + 10.5 * math.sin(ang + i * 2.0 * math.pi / n_t)) for i in range(n_t)]
    els.append(dot_cloud_path(t_pts, 2.9, sec["base"], sec["stroke"]))

    # Embedded High Endothelial Venule (HEV) at lower-right junction (plump cuboidal wall + open lumen)
    hx = 73.0 + ((k % 7) - 3) * 1.9
    hy = 90.0 - (k % 4) * 1.5
    els.append(safe_circle(hx, hy, 9.2, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="contour"))
    els.append(safe_circle(hx, hy, 4.4, fill=WHITE_LUMEN, stroke=PALETTES["terracotta"]["shade"], sw=1.0, role="detail"))
    # Cuboidal endothelial cell radial septa around HEV wall
    septa = []
    for i in range(6):
        th = ang + i * math.pi / 3.0
        septa.append(f"M {fmt(hx + 4.4 * math.cos(th))} {fmt(hy + 4.4 * math.sin(th))} L {fmt(hx + 9.1 * math.cos(th))} {fmt(hy + 9.1 * math.sin(th))}")
    els.append(path(" ".join(septa), fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=0.95, role="detail"))

    # Lymphocyte homing arrow from HEV into T/B zones
    els.extend(arrow_seg(hx - 4, hy - 8, bx + 12, by + 12, sec["stroke"], sw=1.15, head=3.2))
    return els


# --- 4. High Endothelial Venule & Lymphocyte Homing/Diapedesis -------------
def arch_hev_lymphocyte_homing(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    step = sp.get("step", "diapedesis")  # rolling, arrest, diapedesis, chemokine_egress
    k = int(sp.get("k", 0))
    y_wall = 64.0 + ((k % 7) - 3) * 1.6

    # Vessel lumen top band & perivascular tissue bottom band
    els.append(safe_rect(18, 22, 92, y_wall - 22, rx=4, fill=PALETTES["terracotta"]["tint"], stroke="none"))
    els.append(safe_rect(18, y_wall + 13, 92, 106 - (y_wall + 13), rx=4, fill=TISSUE_HEXES[0], stroke="none"))

    # Plump cuboidal HEV endothelial cells lining the vessel wall (with transmigration gap if diapedesis)
    gap_idx = (1 + (k % 3)) if step == "diapedesis" else -1
    for i in range(5):
        if i == gap_idx:
            continue
        ex = 20.0 + i * 18.0
        els.append(safe_rect(ex, y_wall - 1, 16.2, 14.0, rx=4.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(safe_circle(ex + 8.1, y_wall + 6.0, 2.5, fill=p["base"], stroke="none"))

    # Blood flow streamlines in lumen
    els.extend(arrow_seg(24, 30 + (k % 3) * 2, 54 + (k % 7) * 4.5, 30 + (k % 3) * 2, PALETTES["terracotta"]["shade"], sw=1.05, head=3.0, dash="4 2.5"))

    if step == "rolling":
        # Tethering & rolling lymphocyte with curved rotation arc + PNAd/L-selectin stalks
        lx = 36.0 + (k % 11) * 4.8
        els.extend(mini_cell(lx, y_wall - 13, 8.8 + (k % 3) * 0.6, sec))
        els.extend(curved_arrow(lx - 14, y_wall - 18, lx, y_wall - 28, lx + 15, y_wall - 16, sec["stroke"], sw=1.15, head=3.2))
        els.append(line(lx - 3, y_wall - 4, lx - 3, y_wall, stroke=p["stroke"], sw=1.15))
        els.append(line(lx + 3, y_wall - 4, lx + 3, y_wall, stroke=p["stroke"], sw=1.15))
    elif step == "arrest":
        # Firm integrin LFA-1/ICAM-1 adhesion flattening lymphocyte on HEV surface
        lx = 46.0 + (k % 7) * 5.8
        els.append(safe_ellipse(lx, y_wall - 9.0, 13.5, 7.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35))
        els.append(safe_ellipse(lx, y_wall - 9.0, 6.2, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        # Multiple high-affinity integrin bridges
        n_br = 4 + (k % 3)
        bridges = [f"M {fmt(lx - 8 + i * (16.0 / max(1, n_br - 1)))} {fmt(y_wall - 2.5)} L {fmt(lx - 8 + i * (16.0 / max(1, n_br - 1)))} {fmt(y_wall + 1.5)}" for i in range(n_br)]
        els.append(path(" ".join(bridges), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
    elif step == "diapedesis":
        # Hourglass squeezing lymphocyte transmigrating through HEV junction
        cx = 28.0 + gap_idx * 18.0
        hg_d = (
            f"M {fmt(cx - 8)} {fmt(y_wall - 16)} C {fmt(cx + 8)} {fmt(y_wall - 16)} {fmt(cx + 9)} {fmt(y_wall - 5)} {fmt(cx + 3.8)} {fmt(y_wall + 4)} "
            f"C {fmt(cx + 11)} {fmt(y_wall + 13)} {fmt(cx + 10)} {fmt(y_wall + 26)} {fmt(cx)} {fmt(y_wall + 26)} "
            f"C {fmt(cx - 10)} {fmt(y_wall + 26)} {fmt(cx - 11)} {fmt(y_wall + 13)} {fmt(cx - 3.8)} {fmt(y_wall + 4)} "
            f"C {fmt(cx - 9)} {fmt(y_wall - 5)} {fmt(cx - 8)} {fmt(y_wall - 16)} {fmt(cx - 8)} {fmt(y_wall - 16)} Z"
        )
        els.append(path(hg_d, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(safe_ellipse(cx, y_wall + 15, 5.0, 4.0, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        ax_side = cx + 16 if cx < 76 else cx - 16
        els.extend(arrow_seg(ax_side, y_wall - 12, ax_side, y_wall + 26, sec["stroke"], sw=1.2, head=3.4))
    else:
        # CCL19/CCL21 chemokine gradient guiding lymphocyte into stromal parenchyma
        els.extend(mini_cell(38 + (k % 5) * 3.5, y_wall - 12, 8.2, sec))
        els.extend(mini_cell(70 + (k % 6) * 4.0, y_wall + 26, 8.5, sec))
        chem_pts = [(84 + (i % 3) * 6, y_wall + 19 + i * 3.8) for i in range(5 + (k % 3))]
        els.append(dot_cloud_path(chem_pts, 1.9, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
        els.extend(curved_arrow(44 + (k % 5) * 3.5, y_wall - 4, 58, y_wall + 18, 63 + (k % 6) * 3.5, y_wall + 25, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 5. Cancer-Associated Fibroblast Subtypes (myCAF / iCAF / apCAF) -------
def arch_caf_subtype_states(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    sub = sp.get("sub", "mycaf")  # mycaf, icaf, apcaf, vcaf
    k = int(sp.get("k", 0))
    tilt = ((k % 9) - 4) * 3.2
    ang = math.radians(tilt)
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(x: float, y: float) -> Tuple[float, float]:
        dx, dy = x - 64.0, y - 64.0
        return (clamp(64.0 + dx * ca - dy * sa), clamp(64.0 + dx * sa + dy * ca))

    # Elongated spindle-shaped CAF soma with tapering bipolar filopodia
    pL, pR = rot(18, 64), rot(110, 64)
    cT1, cT2 = rot(44, 42), rot(84, 42)
    cB1, cB2 = rot(84, 86), rot(44, 86)
    spindle_d = (
        f"M {fmt(pL[0])} {fmt(pL[1])} C {fmt(cT1[0])} {fmt(cT1[1])} {fmt(cT2[0])} {fmt(cT2[1])} {fmt(pR[0])} {fmt(pR[1])} "
        f"C {fmt(cB1[0])} {fmt(cB1[1])} {fmt(cB2[0])} {fmt(cB2[1])} {fmt(pL[0])} {fmt(pL[1])} Z"
    )
    els.append(path(spindle_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Elongated fusiform fibroblast nucleus
    els.append(safe_ellipse(64, 64, 15.5, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail", rot_deg=tilt))

    if sub == "mycaf":
        # Parallel contractile alpha-SMA stress fibers + focal adhesion plaques at poles
        fib_cmds = []
        for dy in (-9.5, -5.5, 5.5, 9.5):
            a1, a2 = rot(27, 64 + dy), rot(101, 64 + dy)
            fib_cmds.append(f"M {fmt(a1[0])} {fmt(a1[1])} L {fmt(a2[0])} {fmt(a2[1])}")
        els.append(path(" ".join(fib_cmds), fill="none", stroke=sec["stroke"], sw=1.05, role="detail"))
        # Contractile inward tension arrows & ECM collagen rim
        els.extend(arrow_seg(28, 34, 48, 34, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(100, 34, 80, 34, sec["stroke"], sw=1.2, head=3.2))
        els.append(path(wavy_fiber(20, 96, 108, 96, 3.2, 2.5, phase=k * 0.6), fill="none", stroke=p["shade"], sw=1.35, role="contour"))
    elif sub == "icaf":
        # Inflammatory secretory phenotype: Golgi/vesicles + radial IL-6/CXCL12/LIF cytokine burst
        n_sec = 9 + (k % 4)
        sec_pts = []
        for i in range(n_sec):
            th = (k * 0.43) + 2.0 * math.pi * i / n_sec
            rad_x, rad_y = 32.0 + (i % 2) * 8.0, 26.0 + (i % 3) * 5.0
            sec_pts.append((64 + rad_x * math.cos(th), 64 + rad_y * math.sin(th)))
        els.append(dot_cloud_path(sec_pts, 2.5, sec["base"], sec["stroke"]))
        # Secretory Golgi cisternal arcs flanking nucleus inside iCAF soma
        els.append(path("M 42 58 Q 37 64 42 70 M 86 58 Q 91 64 86 70", fill="none", stroke=sec["stroke"], sw=1.15, role="detail"))
        els.append(safe_circle(46, 56 + (k % 3), 2.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.9))
        els.extend(arrow_seg(64, 44, 64, 24, sec["stroke"], sw=1.15, head=3.2))
        els.extend(arrow_seg(64, 84, 64, 104, sec["stroke"], sw=1.15, head=3.2))
    elif sub == "apcaf":
        # Antigen-presenting CAF: surface MHC-II cups on dorsal membrane engaging CD4+ T cell
        for mx in (52, 64, 76):
            els.append(path(f"M {fmt(mx - 3)} 52 L {fmt(mx - 3)} 44 L {fmt(mx + 3)} 44 L {fmt(mx + 3)} 52",
                            fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
            els.append(safe_circle(mx, 42.5, 1.8, fill=PALETTES["terracotta"]["base"], stroke="none"))
        # Engaged CD4 T-cell above
        els.extend(mini_cell(64 + (k % 3 - 1) * 4, 26, 9.5, sec))
    else:
        # Vascular/pericyte-like vCAF wrapped along microvessel
        els.append(safe_rect(18, 88, 92, 14, rx=5, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.append(line(20, 85, 108, 85, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, dash="3 2"))
        els.append(line(36, 58, 92, 58, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(line(36, 70, 92, 70, stroke=p["shade"], sw=0.95, role="detail"))
        els.extend(arrow_seg(64, 78, 64, 88, sec["stroke"], sw=1.2, head=3.2))
        els.append(dot_cloud_path([(34, 95), (54, 95), (74, 95), (94, 95)], 2.4, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    return els


# --- 6. CAF-Driven ECM Collagen Alignment & LOX Crosslinking ---------------
def arch_ecm_collagen_remodeling(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "aligned_tacs3")  # aligned_tacs3, crosslinked_lox, random_basket, mechano_stiff
    k = int(sp.get("k", 0))
    ph = k * 0.55

    if mode == "aligned_tacs3":
        # Aligned parallel collagen highway bundles guiding tumor cell migration (TACS-3)
        for i in range(6):
            y0 = 26.0 + i * 15.0
            amp = 2.0 + (i % 2) * 1.1
            els.append(path(wavy_fiber(18, y0, 110, y0 - 8 + (k % 3) * 4, amp, 2.2, phase=ph + i * 0.4),
                            fill="none", stroke=p["stroke"] if i % 2 == 0 else p["base"], sw=1.45, role="contour"))
        # Migrating tumor cell sliding along aligned collagen track
        els.append(safe_ellipse(64 + (k % 5 - 2) * 5, 62, 13.5, 8.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.35))
        els.append(safe_circle(64 + (k % 5 - 2) * 5, 62, 4.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
        els.extend(arrow_seg(82, 60, 102, 58, sec["stroke"], sw=1.25, head=3.5))
    elif mode == "crosslinked_lox":
        # Thick collagen fibrils bridged by LOX/LOXL2 covalent crosslink rungs
        for i in range(5):
            y0 = 26.0 + i * 19.0
            els.append(path(wavy_fiber(18, y0, 110, y0, 2.2 + (k % 3) * 0.5, 2.0, phase=ph + i * 0.5),
                            fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # LOX crosslink bridges + enzyme nodes
        cross_pts = []
        rungs = []
        for row in range(4):
            y1 = 26.0 + row * 19.0
            y2 = y1 + 19.0
            for col in range(3):
                xx = 30.0 + col * 28.0 + ((row + k) % 4) * 3.5
                rungs.append(f"M {fmt(xx)} {fmt(y1)} L {fmt(xx + 4)} {fmt(y2)}")
                cross_pts.append((xx + 2.0, 0.5 * (y1 + y2)))
        els.append(path(" ".join(rungs), fill="none", stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(dot_cloud_path(cross_pts, 2.6, sec["base"], sec["stroke"]))
        # Mechanical tension arrows along stiffened collagen bundle
        els.extend(arrow_seg(20, 18, 42 + (k % 4) * 4, 18, sec["stroke"], sw=1.1, head=3.0))
        els.extend(arrow_seg(108, 110, 86 - (k % 4) * 4, 110, sec["stroke"], sw=1.1, head=3.0))
    elif mode == "random_basket":
        # Isotropic wavy relaxed ECM basketweave (normal / early TACS-1 stroma)
        for i in range(4):
            y = 28.0 + i * 22.0
            els.append(path(wavy_fiber(18, y, 110, y + 6, 4.8, 2.4, phase=ph + i), fill="none", stroke=p["base"], sw=1.3, role="contour"))
        for j in range(4):
            x = 28.0 + j * 22.0
            els.append(path(wavy_fiber(x, 18, x - 4, 110, 4.5, 2.2, phase=ph + j * 0.8), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(safe_circle(64, 64, 12.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3))
        els.append(safe_circle(64, 64, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
    else:
        # Mechanotransduction: stiff ECM -> integrin focal adhesion -> YAP/TAZ nuclear translocation
        els.append(path(wavy_fiber(18, 92, 110, 92, 2.0, 3.0, phase=ph), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(wavy_fiber(18, 100, 110, 100, 2.0, 3.0, phase=ph + 1.0), fill="none", stroke=p["base"], sw=1.35, role="contour"))
        # Cell dome above ECM (centered cleanly around y=62)
        apex_y = 20.0 + (k % 4) * 2.2
        els.append(path(f"M 22 80 Q 64 {fmt(apex_y)} 106 80 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(safe_ellipse(64 + ((k % 5) - 2) * 2.0, 56, 16, 11, fill=WHITE_LUMEN, stroke=sec["shade"], sw=1.15, role="detail"))
        # Integrin stalks coupling ECM to cell base
        for ix in (36 + (k % 3) * 2, 51, 77, 92 - (k % 3) * 2):
            els.append(line(ix, 80, ix, 91, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(64, 78, 64, 58, sec["stroke"], sw=1.3, head=3.5))
        els.append(safe_circle(64 + ((k % 5) - 2) * 1.5, 53, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0))
    return els


# --- 7. Tumor-Associated Macrophages (M1 vs M2 Polarization) ---------------
def arch_tam_m1_m2_polarization(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pol = sp.get("pol", "switch")  # m1_pro, m2_trophic, switch
    k = int(sp.get("k", 0))
    ph = k * 0.45

    if pol == "m1_pro":
        # Spiky amoeboid M1 anti-tumor macrophage with phagolysosomes & IL-12/TNF/NO burst
        els.append(path(dendritic_star(64, 64, 22.0, 34.0, 7 + (k % 3), phase=ph),
                        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Bean/kidney-shaped macrophage nucleus
        els.append(path("M 53 56 C 58 49 74 51 74 62 C 74 74 58 78 52 70 C 49 65 56 64 56 61 C 56 59 51 59 53 56 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Intracellular phagolysosomes / iNOS granules
        els.append(safe_circle(48, 70, 3.0, fill=sec["tint"], stroke=sec["stroke"], sw=0.95))
        els.append(safe_circle(78, 56, 2.8, fill=sec["tint"], stroke=sec["stroke"], sw=0.95))
        els.append(safe_circle(76, 74, 2.6, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9))
        # Cytotoxic ROS/IL-12/IFN secretion burst
        burst = [(64 + 41 * math.cos(ph + i * math.pi / 4), 64 + 41 * math.sin(ph + i * math.pi / 4)) for i in range(8)]
        els.append(dot_cloud_path(burst, 2.3, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(64, 30, 64, 18, sec["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(96, 64, 108, 64, sec["stroke"], sw=1.15, head=3.0))
    elif pol == "m2_trophic":
        # Smooth elongated M2 pro-tumor macrophage expressing CD163/CD206 + VEGF/IL-10/Arg1
        els.append(path(closed_blob(64, 64, 37.0, 22.0, n=12, wobble=0.11, phase=ph, freq=3, rot_deg=(k % 3 - 1) * 8),
                        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(safe_ellipse(56, 64, 10.5, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Surface scavenger receptors (CD206/CD163 Y-stalks)
        for rx, ry, ang in ((44, 42, -25), (64, 40, 0), (84, 42, 25)):
            els.append(mini_igg(rx, ry, 0.95, ang, sec, sw=1.15))
        # Immunosuppressive trophic vesicles
        vpts = [(74, 58), (82, 66), (76, 73), (88, 60)]
        els.append(dot_cloud_path(vpts, 2.6, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(92, 74, 108, 86, sec["stroke"], sw=1.15, head=3.2))
    else:
        # Bidirectional M2 <-> M1 TAM repolarization axis (e.g. CSF1R/CD40/PI3Kg)
        # Left: M1 spiky cell
        els.append(path(dendritic_star(38, 64, 13.0, 19.5, 7, phase=ph), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(safe_circle(38, 64, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Right: M2 elongated smooth cell
        els.append(path(closed_blob(92, 64, 17.0, 12.5, n=10, wobble=0.09, phase=ph, freq=3),
                        fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(safe_ellipse(92, 64, 6.8, 4.6, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Top & bottom repolarization arrows
        els.extend(curved_arrow(54, 48, 65, 34, 76, 48, sec["stroke"], sw=1.25, head=3.4))
        els.extend(curved_arrow(76, 80, 65, 94, 54, 80, p["stroke"], sw=1.25, head=3.4))
        # Modulator drug/cytokine pill at top
        els.append(safe_rect(58, 22, 14, 7, rx=3.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05))
    return els


# --- 8. Macrophage Phagocytosis vs CD47-SIRPα Checkpoint -------------------
def arch_cd47_sirpa_phagocytosis(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = sp.get("state", "blocked")  # blocked (dont_eat_me), antibody_blockade, engulfment
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 1.35
    dx = ((k % 5) - 2) * 1.6

    if state == "engulfment":
        # Active macrophage phagocytic cup wrapping around opsonized tumor cell
        cup_x = 84.0 + dx
        cup_d = (
            f"M {fmt(cup_x)} {fmt(36 + dy)} C 62 {fmt(22 + dy)} 22 {fmt(34 + dy)} 22 {fmt(64 + dy)} "
            f"C 22 {fmt(94 + dy)} 62 {fmt(106 + dy)} {fmt(cup_x)} {fmt(92 + dy)} "
            f"C 66 {fmt(84 + dy)} 58 {fmt(76 + dy)} 58 {fmt(64 + dy)} "
            f"C 58 {fmt(52 + dy)} 66 {fmt(44 + dy)} {fmt(cup_x)} {fmt(36 + dy)} Z"
        )
        els.append(path(cup_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(safe_ellipse(39 + dx * 0.4, 64 + dy, 8.5, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Engulfed tumor cell inside phagocytic cup
        r_t = 16.5 + (k % 3) * 1.1
        els.append(safe_circle(84 + dx, 64 + dy, r_t, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(86 + dx, 64 + dy, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Opsonizing Fc antibodies / calreticulin eat-me signals bridging cup to tumor
        for j, ay in enumerate((51, 64, 77)):
            els.append(mini_igg(64 + dx * 0.5, ay + dy, 0.85, -90 + (j - 1) * (k % 4) * 4, PALETTES["muted_ochre"], sw=1.15))
        # Phagocytic actin cup rim & intracellular lysosomes
        els.append(dot_cloud_path([(34, 46 + dy), (48, 84 + dy), (30, 76 + dy)], 2.3, p["shade"], p["stroke"]))
        els.extend(arrow_seg(52, 64 + dy, 66, 64 + dy, p["stroke"], sw=1.15, head=3.0))
    else:
        # Left: Macrophage membrane; Right: Tumor cell membrane with CD47-SIRPα synapse
        c_off = ((k % 7) - 3) * 1.8
        els.append(path(f"M 18 22 Q {fmt(48 + c_off)} 64 18 106 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(f"M 110 22 Q {fmt(80 + c_off)} 64 110 106 Z", fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        # SIRPα (3 Ig-like domains) projecting right from macrophage
        for idx, sx in enumerate((38 + c_off * 0.5, 47 + c_off * 0.5, 56 + c_off * 0.5)):
            els.append(safe_ellipse(sx, 64 + dy, 4.5, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # CD47 pentaspan + IgV domain projecting left from tumor cell
        els.append(safe_ellipse(76 + c_off * 0.5, 64 + dy, 5.2, 4.0, fill=sec["base"], stroke=sec["stroke"], sw=1.2))
        els.append(line(81 + c_off * 0.5, 64 + dy, 94, 64 + dy, stroke=sec["stroke"], sw=1.4, role="contour"))
        if state == "blocked":
            # Active CD47-SIRPα binding + SHP-1 ITIM inhibitory signal inside macrophage
            els.append(line(61 + c_off * 0.5, 64 + dy, 71 + c_off * 0.5, 64 + dy, stroke=PALETTES["terracotta"]["stroke"], sw=1.5, role="contour"))
            els.extend(arrow_seg(36, 72 + dy, 24, 84 + dy, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.5, inhib=True))
            els.append(safe_circle(27, 48 + dy + (k % 3) * 2.5, 4.2, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.05))
        else:
            # Therapeutic anti-CD47 / SIRPα-Fc blocking antibody wedged in cleft
            els.append(mini_igg(65 + c_off * 0.5, 42 + dy, 1.45, 180 + ((k % 5) - 2) * 6, PALETTES["sage_teal"], sw=1.35))
            els.extend(arrow_seg(65 + c_off * 0.5, 55 + dy, 65 + c_off * 0.5, 76 + dy, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.2, inhib=True))
            els.extend(arrow_seg(46, 88 + (k % 3) * 2, 82, 88 + (k % 3) * 2, p["stroke"], sw=1.2, head=3.4))
    return els


# --- 9. Myeloid-Derived Suppressor Cells (MDSC) Suppression ----------------
def arch_mdsc_suppression(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    subtype = sp.get("subtype", "pmn")  # pmn (polymorphonuclear), mono (monocytic), dual
    k = int(sp.get("k", 0))
    ph = k * 0.48

    # Left MDSC cell body
    mx, my = 44.0, 64.0 + (k % 3 - 1) * 2.0
    els.append(path(closed_blob(mx, my, 23.0, 21.5, n=12, wobble=0.10, phase=ph, freq=4),
                    fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if subtype == "pmn":
        # Polymorphonuclear segmented 3-lobe/ring nucleus
        lobe_pts = [(mx - 7, my - 5), (mx + 7, my - 4), (mx, my + 7)]
        els.append(path(f"M {fmt(lobe_pts[0][0])} {fmt(lobe_pts[0][1])} L {fmt(lobe_pts[1][0])} {fmt(lobe_pts[1][1])} L {fmt(lobe_pts[2][0])} {fmt(lobe_pts[2][1])}",
                        fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        for lx, ly in lobe_pts:
            els.append(safe_circle(lx, ly, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    else:
        # Monocytic M-MDSC kidney-shaped large nucleus
        els.append(path(f"M {fmt(mx - 8)} {fmt(my - 8)} C {fmt(mx + 6)} {fmt(my - 14)} {fmt(mx + 14)} {fmt(my)} {fmt(mx + 6)} {fmt(my + 10)} "
                        f"C {fmt(mx - 4)} {fmt(my + 14)} {fmt(mx - 12)} {fmt(my + 4)} {fmt(mx - 4)} {fmt(my)} C {fmt(mx - 2)} {fmt(my - 3)} {fmt(mx - 10)} {fmt(my - 4)} {fmt(mx - 8)} {fmt(my - 8)} Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Target CD8+ T cell on right being suppressed (TCR nitration / Arg1 starvation)
    tx, ty = 94.0, 64.0 - (k % 3 - 1) * 2.5
    els.extend(mini_cell(tx, ty, 14.5, sec))

    # ROS / ONOO- / Arg1 inhibitory cloud & T-bar suppression arrows
    ros_pts = [(69 + (i % 2) * 5, 48 + i * 7) for i in range(5)]
    els.append(dot_cloud_path(ros_pts, 2.2, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    els.extend(arrow_seg(66, my - 7, tx - 16, ty - 5, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.4, inhib=True))
    els.extend(arrow_seg(66, my + 7, tx - 16, ty + 5, PALETTES["muted_ochre"]["stroke"], sw=1.15, head=3.2, dash="3 2", inhib=True))
    return els


# --- 10. Treg-Mediated TME Suppression -------------------------------------
def arch_treg_tme_suppression(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mech = sp.get("mech", "adenosine")  # adenosine (CD39/CD73), il2_sink, ctla4_strip, tgfb_il10
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 2.0
    dx = ((k % 5) - 2) * 1.5

    # Central/left FOXP3+ Treg cell
    els.extend(mini_cell(42 + dx, 64 + dy, 20.0, p, nuc_scale=0.56))
    # FOXP3 nuclear transcription mark inside Treg nucleus
    els.append(safe_rect(37 + dx, 61 + dy, 10, 6, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))

    # Target effector T cell or APC on right
    els.extend(mini_cell(94 - dx * 0.5, 64 - dy, 14.5, sec))

    if mech == "adenosine":
        # CD39 & CD73 ectoenzymes on Treg surface converting ATP -> AMP -> Adenosine -> A2AR
        els.append(safe_circle(63 + dx, 52 + dy, 4.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        els.append(safe_circle(63 + dx, 76 + dy, 4.2, fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.1))
        els.extend(curved_arrow(67 + dx, 52 + dy, 75, 64, 67 + dx, 76 + dy, PALETTES["muted_ochre"]["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(68 + dx, 76 + dy, 79 - dx * 0.5, 68 - dy, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.4, inhib=True))
        # Adenosine hex-pentagon purine badge
        els.append(polygon(regular_polygon_pts(74 + dx, 33 + (k % 4) * 2, 5.2, 6, rot_deg=k * 17), fill=PALETTES["sage_teal"]["tint"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.1))
    elif mech == "il2_sink":
        # High-affinity trimeric CD25 IL-2R sponge sequestering IL-2 away from Teff
        for ry in (51, 64, 77):
            els.append(path(f"M {fmt(62 + dx)} {fmt(ry + dy)} L {fmt(69 + dx)} {fmt(ry + dy - 3)} M {fmt(62 + dx)} {fmt(ry + dy)} L {fmt(69 + dx)} {fmt(ry + dy + 3)}",
                            fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        n_il = 4 + (k % 4)
        il2_pts = [(72 + (i % 2) * 3.5, 38 + i * (44.0 / max(1, n_il - 1))) for i in range(n_il)]
        els.append(dot_cloud_path(il2_pts, 2.3, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(77, 64, 66 + dx, 64 + dy, p["stroke"], sw=1.25, head=3.4))
    elif mech == "ctla4_strip":
        # CTLA-4 trogocytosis / trans-endocytosis stripping CD80/86 from APC
        els.append(line(62 + dx, 60 + dy, 73 + dx * 0.5, 60 + dy, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(75 + dx * 0.5, 60 + dy, 3.6, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.1))
        els.extend(curved_arrow(78, 56, 66, 36 + (k % 5) * 2.5, 54 + dx, 48 + dy, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(64 + dx, 72 + dy, 79 - dx * 0.5, 72 - dy, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2, inhib=True))
    else:
        # Inhibitory TGF-beta / IL-10 / IL-35 cytokine wave
        n_c = 4 + (k % 4)
        cpts = [(68 + ((i + k) % 2) * 5, 44 + i * (40.0 / max(1, n_c - 1))) for i in range(n_c)]
        els.append(dot_cloud_path(cpts, 2.4, p["base"], p["stroke"]))
        els.extend(arrow_seg(63 + dx, 56 + dy, 79 - dx * 0.5, 58 - dy, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.3, inhib=True))
        els.extend(arrow_seg(63 + dx, 72 + dy, 79 - dx * 0.5, 70 - dy, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.3, inhib=True))
    return els


# --- 11. Hypoxia Gradient, HIF-1α & Necrotic Core --------------------------
def arch_hypoxia_necrotic_core(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = sp.get("view", "spheroid")  # spheroid, hif_axis, vessel_cord
    k = int(sp.get("k", 0))
    ph = k * 0.4

    if view == "spheroid":
        # Concentric tumor spheroid: normoxic proliferating rim -> hypoxic HIF+ shell -> necrotic core
        els.append(path(closed_blob(64, 64, 44, 43, n=14, wobble=0.05, phase=ph, freq=4),
                        fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(closed_blob(64, 64, 30, 29, n=12, wobble=0.07, phase=ph + 0.7, freq=3),
                        fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(closed_blob(64, 64, 15.5, 14.5, n=10, wobble=0.12, phase=ph + 1.5, freq=5),
                        fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25, role="contour"))
        # Pyknotic necrotic debris dots in center
        deb = [(64 + 6 * math.cos(ph + i * 1.3), 64 + 6 * math.sin(ph + i * 1.3)) for i in range(5)]
        els.append(dot_cloud_path(deb, 1.7, WHITE_LUMEN, PALETTES["lab_graphite"]["stroke"]))
        # Proliferating normoxic rim cells
        rim = [(64 + 36.5 * math.cos(ph + i * math.pi / 4), 64 + 36.5 * math.sin(ph + i * math.pi / 4)) for i in range(8)]
        els.append(dot_cloud_path(rim, 3.0, p["base"], p["stroke"]))
        # O2 diffusion gradient inward arrows & hypoxic HIF zone markers
        els.extend(arrow_seg(20, 22, 46, 46, PALETTES["slate_blue"]["stroke"], sw=1.2, head=3.2, dash="3 2"))
        els.extend(arrow_seg(108, 106, 82, 82, PALETTES["slate_blue"]["stroke"], sw=1.2, head=3.2, dash="3 2"))
        els.append(safe_circle(84, 48, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
    elif view == "hif_axis":
        # HIF-1α stabilization under hypoxia -> nuclear translocation -> HIF-1α/HIF-1β dimer on HRE DNA
        els.append(safe_rect(18, 20, 92, 88, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # Nuclear envelope lower half
        els.append(path("M 22 66 Q 64 54 106 66 L 106 104 L 22 104 Z", fill=WHITE_LUMEN, stroke=p["shade"], sw=1.25, role="contour", dash="5 2.5"))
        # Cytoplasmic HIF-1α pill escaping PHD/VHL degradation
        els.append(safe_rect(48, 28, 32, 12, rx=6, fill=sec["base"], stroke=sec["stroke"], sw=1.25))
        els.extend(arrow_seg(64, 42, 64, 66, sec["stroke"], sw=1.3, head=3.5))
        # Nuclear HIF-1α/β heterodimer bound to HRE B-DNA
        els.append(safe_ellipse(56, 75, 9.5, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.2))
        els.append(safe_ellipse(72, 75, 9.5, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.extend(bdna_helix(26, 93, 102, 93, 5.0, 2.2, p, phase0_deg=k * 25, sw=1.25))
    else:
        # Krogh cylinder tumor cord around central capillary: O2 decays radially into necrosis
        vh = 10.0 + (k % 4) * 2.0
        els.append(safe_rect(18, 22, 92, 84, rx=5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3))
        els.append(safe_rect(18, 34, 92, 60, rx=3, fill=sec["tint"], stroke="none"))
        els.append(safe_rect(18, 48, 92, 32, rx=2, fill=p["tint"], stroke="none"))
        # Central blood vessel
        els.append(safe_rect(18, 64 - vh * 0.5, 92, vh, rx=2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        # Radial O2 decay arrows up & down
        ax1 = 32.0 + (k % 7) * 7.5
        ax2 = 96.0 - (k % 7) * 7.5
        els.extend(arrow_seg(ax1, 56, ax1, 25 + (k % 3) * 3, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, dash="3 2"))
        els.extend(arrow_seg(ax2, 72, ax2, 103 - (k % 3) * 3, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, dash="3 2"))
    return els


# --- 12. Warburg Lactate Shuttle & Acidic Metabolic TME --------------------
def arch_warburg_metabolic_tme(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    axis = sp.get("axis", "lactate_shuttle")  # lactate_shuttle, glucose_compete, ido_kynurenine
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 1.35
    dx = ((k % 5) - 2) * 1.6

    if axis == "lactate_shuttle":
        # Left glycolytic tumor cell exporting lactate/H+ via MCT4; right oxidative cell/T cell
        els.append(path(closed_blob(38 + dx, 64 + dy, 20.5, 23.5, n=12, wobble=0.07, phase=k * 0.43),
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # GLUT1 glucose uptake top-left -> glycolysis -> MCT4 export right
        els.append(safe_rect(33 + dx, 36 + dy, 10, 8, rx=2.5, fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.1))
        els.extend(arrow_seg(38 + dx, 22, 38 + dx, 52 + dy, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.2))
        els.append(safe_rect(54 + dx, 59 + dy, 9, 10, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.1))
        # Acidic lactate/H+ cloud in TME cleft
        n_l = 4 + (k % 4)
        lpts = [(70 + ((i + k) % 2) * 6, 44 + i * (36.0 / max(1, n_l - 1))) for i in range(n_l)]
        els.append(dot_cloud_path(lpts, 2.5, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(64 + dx, 64 + dy, 84, 64 - dy, sec["stroke"], sw=1.25, head=3.4))
        # Right suppressed T cell / oxidative partner
        els.extend(mini_cell(96 - dx * 0.4, 64 - dy, 14.0, PALETTES["slate_blue"]))
        els.extend(arrow_seg(77, 74, 86, 72 - dy, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, inhib=True))
    elif axis == "glucose_compete":
        # Nutrient tug-of-war: tumor voraciously consuming glucose hexagon pool, starving T cell
        # Top glucose hexagon cluster
        for j, (gx, gy) in enumerate(((54 + dx, 28), (64 + dx, 35 + (k % 3) * 1.5), (74 + dx, 28))):
            els.append(polygon(regular_polygon_pts(gx, gy, 5.2, 6, rot_deg=k * 15 + j * 10), fill=PALETTES["muted_ochre"]["tint"],
                               stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        # Large metabolically dominant tumor cell (left) vs starved T cell (right)
        els.extend(mini_cell(38 + dx * 0.6, 80 + dy * 0.5, 18.5 + (k % 3) * 0.8, p))
        els.extend(mini_cell(92 - dx * 0.6, 82 - dy * 0.5, 13.0, sec))
        els.extend(curved_arrow(54 + dx, 36, 42, 46 + dy * 0.5, 40 + dx * 0.6, 60 + dy * 0.5, p["stroke"], sw=1.45, head=3.8))
        els.extend(curved_arrow(74 + dx, 36, 86, 48 - dy * 0.5, 90 - dx * 0.6, 67 - dy * 0.5, sec["stroke"], sw=1.0, head=3.0, dash="3 3"))
    else:
        # IDO1 / TDO2 tryptophan -> kynurenine -> AhR immunosuppressive axis
        els.extend(mini_cell(37 + dx, 64 + dy * 0.6, 18.5, p))
        els.append(polygon(regular_polygon_pts(64, 34 + dy, 7.5, 6, rot_deg=k * 17), fill=PALETTES["sage_teal"]["tint"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.2))
        els.extend(arrow_seg(64, 44 + dy, 64, 72 + dy, p["stroke"], sw=1.25, head=3.4))
        els.append(polygon(regular_polygon_pts(64, 84 + dy, 7.5, 5, rot_deg=k * 23), fill=sec["base"], stroke=sec["stroke"], sw=1.2))
        els.extend(mini_cell(94 - dx * 0.5, 64 - dy * 0.6, 14.0, PALETTES["slate_blue"]))
        els.extend(arrow_seg(72, 82 + dy, 83, 72 - dy * 0.5, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2, inhib=True))
    return els


# --- 13. Sprouting Tumor Angiogenesis (Tip/Stalk VEGF & Dll4-Notch) --------
def arch_tumor_angiogenesis_sprout(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "tip_sprout")  # tip_sprout, dll4_notch, vascular_loop
    k = int(sp.get("k", 0))
    dx = ((k % 9) - 4) * 2.4
    dy = ((k % 5) - 2) * 2.2

    # Parent blood vessel horizontal at bottom
    els.append(safe_rect(18, 86, 92, 18, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(18, 95, 110, 95, stroke=p["shade"], sw=0.95, role="detail", dash="5 3"))

    if mode == "tip_sprout":
        # Stalk lumen rising vertically from parent vessel into VEGF-A tumor gradient
        sx = 54.0 + dx
        tip_y = 43.0 + dy
        stalk_d = (
            f"M {fmt(sx - 8)} 86 C {fmt(sx - 7)} 70 {fmt(sx - 6)} 58 {fmt(sx - 4)} {fmt(tip_y + 4)} "
            f"L {fmt(sx + 6)} {fmt(tip_y + 4)} C {fmt(sx + 7)} 58 {fmt(sx + 8)} 70 {fmt(sx + 10)} 86 Z"
        )
        els.append(path(stalk_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Leading Tip cell with radial sensory filopodia reaching toward VEGF dots
        els.append(safe_circle(sx + 1, tip_y, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        n_fil = 4 + (k % 4)
        filo_cmds = []
        for i in range(n_fil):
            ang = math.radians(-155 + i * (130.0 / max(1, n_fil - 1)) + ((k % 5) - 2) * 4)
            x0, y0 = sx + 1 + 7.5 * math.cos(ang), tip_y + 7.5 * math.sin(ang)
            x1, y1 = clamp(sx + 1 + 19.0 * math.cos(ang)), clamp(tip_y + 19.0 * math.sin(ang))
            filo_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
        els.append(path(" ".join(filo_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        # Hypoxic tumor VEGF source cluster at upper right
        vpts = [(84 + (i % 2) * 10 - (k % 3) * 2, 23 + i * 3.5) for i in range(4 + (k % 3))]
        els.append(dot_cloud_path(vpts, 2.3, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(86, 36, sx + 10, tip_y - 1, sec["stroke"], sw=1.15, head=3.0, dash="3 2"))
    elif mode == "dll4_notch":
        # Lateral inhibition: Tip cell (Dll4 high) inhibiting adjacent Stalk cell (Notch1 active)
        tx = 44.0 + dx * 0.6
        sx = 78.0 + dx * 0.6
        ty = 55.0 + dy
        sy = 61.0 - dy * 0.5
        els.append(safe_ellipse(tx, ty, 12.5, 17.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(safe_ellipse(sx, sy, 12.5, 15.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35))
        # Filopodia on tip cell only
        n_f = 3 + (k % 3)
        f_cmds = [f"M {fmt(tx - 6 + i * (12.0 / max(1, n_f - 1)))} {fmt(ty - 17)} L {fmt(clamp(tx - 12 + i * (24.0 / max(1, n_f - 1))))} {fmt(clamp(ty - 32 + (i % 2) * 3))}" for i in range(n_f)]
        els.append(path(" ".join(f_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Dll4 -> Notch1 lateral inhibition bridge + active NICD nucleus
        els.extend(arrow_seg(tx + 13, 58 + dy * 0.4, sx - 13, 58 + dy * 0.4, PALETTES["terracotta"]["stroke"], sw=1.35, head=3.4, inhib=True))
        els.append(safe_circle(sx, sy, 5.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0))
        els.append(safe_circle(tx, ty + 2, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Anastomosing nascent tumor capillary arch loop
        arch_top = 30.0 + (k % 5) * 3.2
        arch_w = 27.0 + (k % 4) * 2.5
        arch_d = (
            f"M {fmt(64 - arch_w)} 86 C {fmt(64 - arch_w)} {fmt(arch_top)} {fmt(64 + arch_w)} {fmt(arch_top)} {fmt(64 + arch_w)} 86 "
            f"L {fmt(64 + arch_w - 11)} 86 C {fmt(64 + arch_w - 11)} {fmt(arch_top + 13)} {fmt(64 - arch_w + 11)} {fmt(arch_top + 13)} {fmt(64 - arch_w + 11)} 86 Z"
        )
        els.append(path(arch_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Proliferating endothelial nuclei along arch
        epts = [(64 - arch_w + 5.5, 64), (64 - arch_w * 0.45, arch_top + 11), (64, arch_top + 7), (64 + arch_w * 0.45, arch_top + 11), (64 + arch_w - 5.5, 64)]
        els.append(dot_cloud_path(epts, 2.6, p["base"], p["stroke"]))
        # Surrounding hypoxic tumor cells & angiogenic flow cues
        els.append(safe_circle(64 + dx * 0.4, 67 + dy * 0.5, 9.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.25))
        els.append(safe_circle(64 + dx * 0.4, 67 + dy * 0.5, 4.0, fill=sec["base"], stroke="none"))
        els.extend(arrow_seg(46, max(19, arch_top - 4), 82, max(19, arch_top - 4), p["stroke"], sw=1.15, head=3.0, dash="3 2"))
        els.append(safe_circle(28 + (k % 4) * 2, 42 + dy, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.0))
        els.append(safe_circle(100 - (k % 4) * 2, 42 - dy, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.0))
    return els


# --- 14. Leaky Tumor Vasculature & Pericyte Detachment ---------------------
def arch_leaky_pericyte_vessel(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    state = sp.get("state", "leaky")  # leaky, normalized, thrombosis
    k = int(sp.get("k", 0))
    y_mid = 64.0 + ((k % 9) - 4) * 1.8
    dx = ((k % 5) - 2) * 2.4

    # Vessel lumen fill
    els.append(safe_rect(18, y_mid - 14, 92, 28, rx=4, fill=p["tint"], stroke="none"))

    if state == "leaky":
        # Discontinuous fenestrated endothelial segments with wide leaky gaps
        g_off = (k % 4) * 2.5
        segs = [(18, 20 + g_off * 0.5), (45 + g_off * 0.4, 20), (73 + g_off * 0.3, 18), (97, 13)]
        for sx, sw in segs:
            els.append(safe_rect(sx, y_mid - 16, sw, 4.2, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
            els.append(safe_rect(sx, y_mid + 12, sw, 4.2, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Loosely detached abnormal pericytes peeling away from vessel wall
        px1 = clamp(46 + dx, 36, 58)
        px2 = clamp(82 - dx, 70, 92)
        els.append(path(f"M {fmt(px1 - 20)} {fmt(y_mid - 22)} Q {fmt(px1)} {fmt(y_mid - 40)} {fmt(px1 + 22)} {fmt(y_mid - 26)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(safe_ellipse(px1, y_mid - 31, 6.5, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05))
        els.append(path(f"M {fmt(px2 - 20)} {fmt(y_mid + 26)} Q {fmt(px2)} {fmt(y_mid + 40)} {fmt(px2 + 20)} {fmt(y_mid + 24)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(safe_ellipse(px2, y_mid + 32, 6.5, 3.2, fill=sec["base"], stroke=sec["stroke"], sw=1.05))
        # Plasma & fluid extravasation arrows leaking out of gaps
        els.extend(arrow_seg(42 + g_off * 0.4, y_mid - 10, 42 + g_off * 0.4, y_mid - 26, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, dash="2.5 2"))
        els.extend(arrow_seg(70 + g_off * 0.3, y_mid + 10, 70 + g_off * 0.3, y_mid + 26, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, dash="2.5 2"))
        els.append(dot_cloud_path([(36 + g_off, y_mid - 24), (48 + g_off, y_mid - 26), (66 + g_off, y_mid + 25), (76 + g_off, y_mid + 24)],
                                  2.0, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    elif state == "normalized":
        # Anti-VEGF normalized vessel: tight intact endothelial wall + tightly wrapped pericytes + continuous BM
        els.append(safe_rect(18, y_mid - 15, 92, 4.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(safe_rect(18, y_mid + 11, 92, 4.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.2))
        # Tightly apposed pericytes hugging top and bottom walls
        for px in (36 + dx, 78 + dx * 0.6):
            els.append(safe_ellipse(px, y_mid - 19, 14, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15))
            els.append(safe_ellipse(px + 10, y_mid + 19, 14, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15))
        # Laminar perfusion flow + drug delivery
        els.extend(arrow_seg(24, y_mid - 3 + (k % 3) * 3, 102, y_mid - 3 + (k % 3) * 3, p["stroke"], sw=1.25, head=3.5))
    else:
        # Microthrombus / fibrin occlusion inside distorted tumor vessel
        els.append(safe_rect(18, y_mid - 15, 92, 3.8, rx=1.6, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(safe_rect(18, y_mid + 11, 92, 3.8, rx=1.6, fill=p["base"], stroke=p["stroke"], sw=1.15))
        tx = 64.0 + dx
        els.append(path(closed_blob(tx, y_mid, 18, 10.5, n=10, wobble=0.14, phase=k * 0.6),
                        fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(line(tx - 14, y_mid - 6, tx + 14, y_mid + 6, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        els.append(line(tx - 14, y_mid + 6, tx + 14, y_mid - 6, stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        # Upstream stalled erythrocytes & blocked perfusion arrow
        els.append(safe_ellipse(29 + (k % 3) * 2, y_mid - 3, 4.5, 2.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.95))
        els.append(safe_ellipse(36 + (k % 3) * 2, y_mid + 4, 4.5, 2.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.95))
        els.extend(arrow_seg(22, y_mid - 26, 54 + dx, y_mid - 26, p["stroke"], sw=1.15, head=3.0, inhib=True))
    return els


# --- 15. Epithelial-to-Mesenchymal Transition (EMT / Partial-EMT / MET) ----
def arch_emt_plasticity_switch(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "emt_continuum")  # emt_continuum, partial_emt, met_revert
    k = int(sp.get("k", 0))
    dy = ((k % 7) - 3) * 1.8
    dx = ((k % 5) - 2) * 1.8

    # Basement membrane rail along bottom (vertically balanced at y=90)
    els.append(line(18, 90 + dy, 110, 90 + dy, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4, role="contour", dash="6 2.5"))

    if stage == "emt_continuum":
        # Left: 2 cobblestone epithelial cells with tight junction bars
        for i in range(2):
            ex = 20.0 + i * 19.0
            els.append(safe_rect(ex, 48 + dy, 17.5, 38, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35))
            els.append(safe_circle(ex + 8.7, 68 + dy, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # E-cadherin junction stitch between epithelial cells
        els.append(line(37.5, 54 + dy, 39.5, 54 + dy, stroke=PALETTES["sage_teal"]["stroke"], sw=1.5))
        els.append(line(37.5, 62 + dy, 39.5, 62 + dy, stroke=PALETTES["sage_teal"]["stroke"], sw=1.5))
        # Center: transitional arrow
        els.extend(arrow_seg(59, 66 + dy, 74, 66 + dy, sec["stroke"], sw=1.3, head=3.5))
        # Right: front-rear polarized spindle mesenchymal cell detaching and migrating
        mes_d = (
            f"M 76 {fmt(66 + dy)} C 84 {fmt(52 + dy)} 98 {fmt(54 + dy)} 110 {fmt(64 + dy)} "
            f"C 98 {fmt(76 + dy)} 84 {fmt(78 + dy)} 76 {fmt(66 + dy)} Z"
        )
        els.append(path(mes_d, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(safe_ellipse(92, 65 + dy, 6.2, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
        # TGF-beta / SNAI1 / ZEB1 driver cue above
        els.append(safe_rect(53 + dx, 24, 22, 10, rx=5, fill=sec["tint"], stroke=sec["stroke"], sw=1.15))
        els.extend(arrow_seg(64 + dx, 36, 64 + dx * 0.5, 54 + dy, sec["stroke"], sw=1.15, head=3.0))
    elif stage == "partial_emt":
        # Hybrid E/M state retaining partial cohesion while extending invasive front lamellipodium
        els.append(safe_rect(22, 48 + dy, 22, 38, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(safe_circle(33, 67 + dy, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Hybrid intermediate cell attached on left, spindle-protruding on right
        tip_x = clamp(104 + dx, 98, 110)
        hyb_d = (
            f"M 46 {fmt(50 + dy)} L 70 {fmt(50 + dy)} Q 92 {fmt(52 + dy)} {fmt(tip_x)} {fmt(66 + dy)} "
            f"Q 90 {fmt(82 + dy)} 70 {fmt(84 + dy)} L 46 {fmt(84 + dy)} Z"
        )
        els.append(path(hyb_d, fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(safe_ellipse(68 + dx * 0.4, 67 + dy, 7.5, 5.0, fill=sec["base"], stroke=sec["stroke"], sw=1.05))
        els.append(line(44, 58 + dy, 46, 58 + dy, stroke=p["stroke"], sw=1.4))
        els.append(line(44, 72 + dy, 46, 72 + dy, stroke=p["stroke"], sw=1.4))
        # Bidirectional E/M transcriptional balance gate (GRHL2/OVOL2 <-> ZEB1) centered above
        els.append(safe_rect(48 + dx, 23, 30, 10, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.extend(arrow_seg(63 + dx, 35, 63 + dx, 47 + dy, sec["stroke"], sw=1.15, head=3.0))
    else:
        # MET: migrating mesenchymal cell re-epithelializing into distal metastatic rosette/sheet
        mes_d = f"M 18 {fmt(64 + dy)} C 28 {fmt(52 + dy)} 40 {fmt(54 + dy)} 50 {fmt(64 + dy)} C 40 {fmt(76 + dy)} 28 {fmt(76 + dy)} 18 {fmt(64 + dy)} Z"
        els.append(path(mes_d, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(52, 64 + dy, 67, 64 + dy, p["stroke"], sw=1.3, head=3.5))
        for i in range(2):
            ex = 70.0 + i * 19.0
            els.append(safe_rect(ex, 48 + dy, 17.5, 38, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35))
            els.append(safe_circle(ex + 8.7, 68 + dy, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Distal niche miR-200 / E-cad reversion signal above
        els.append(safe_rect(54 + dx, 24, 24, 10, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.extend(arrow_seg(66 + dx, 36, 78, 46 + dy, p["stroke"], sw=1.15, head=3.0))
    return els


# --- 16. Collective Invasion Strands, Invadopodia & MMP Breach -------------
def arch_collective_invasion_mmp(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "strand")  # strand, invadopodia, budding
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 2.0
    reach = ((k % 5) - 2) * 2.4

    # Basement membrane vertical wall being breached
    els.append(line(58, 20, 58, 48 + dy, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.55, role="contour"))
    els.append(line(58, 80 + dy, 58, 108, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.55, role="contour"))
    # Proteolytically fragmented BM dashes in breach gap
    els.append(line(58, 52 + dy, 58, 76 + dy, stroke=PALETTES["terracotta"]["base"], sw=1.1, dash="2 4"))

    if mode == "strand":
        # Cohesive collective invasion finger protruding rightward through BM gap
        tip_x = clamp(104 + reach, 98, 109)
        strand_d = (
            f"M 18 32 L 50 32 C 54 32 54 50 64 {fmt(52 + dy)} "
            f"C 82 {fmt(52 + dy)} {fmt(tip_x - 8)} {fmt(58 + dy)} {fmt(tip_x)} {fmt(64 + dy)} "
            f"C {fmt(tip_x - 8)} {fmt(72 + dy)} 82 {fmt(76 + dy)} 64 {fmt(76 + dy)} "
            f"C 54 {fmt(76 + dy)} 54 96 50 96 L 18 96 Z"
        )
        els.append(path(strand_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Follower nuclei + polarized leader cell tip
        fpts = [(32, 46), (34, 64), (32, 82), (50, 64 + dy), (70 + reach * 0.4, 64 + dy)]
        els.append(dot_cloud_path(fpts, 4.2, p["base"], p["stroke"]))
        els.append(safe_ellipse(88 + reach * 0.6, 64 + dy, 7.2, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2))
        # MMP protease dots ahead of leader tip & cleaved stromal ECM fibers
        mmp = [(104, 54 + dy), (108, 64 + dy), (104, 74 + dy), (98, 48 + dy), (98, 80 + dy)]
        els.append(dot_cloud_path(mmp, 2.0, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        els.append(line(74, 32 + (k % 3) * 2, 98, 38 + (k % 3) * 2, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, dash="4 2.5"))
        els.append(line(74, 96 - (k % 3) * 2, 98, 90 - (k % 3) * 2, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.15, dash="4 2.5"))
        els.extend(arrow_seg(74, 64 + dy, 84, 64 + dy, sec["stroke"], sw=1.1, head=2.8))
    elif mode == "invadopodia":
        # Tumor cell on left projecting actin-rich invadopodia spikes through BM degrading ECM
        els.append(path(closed_blob(38, 64 + dy, 18, 24, n=12, wobble=0.08, phase=k * 0.5),
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(36, 64 + dy, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # Three pointed invadopodial protrusions stabbing across BM
        for j, py in enumerate((52, 64, 76)):
            tip_x = clamp(82 + ((j + k) % 4) * 5.0, 78, 104)
            els.append(path(f"M 52 {fmt(py - 4 + dy)} L {fmt(tip_x)} {fmt(py + dy)} L 52 {fmt(py + 4 + dy)} Z",
                            fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        # Cleaved ECM collagen fragments on right
        els.append(line(88, 36 + (k % 3) * 2, 106, 44, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, dash="4 3"))
        els.append(line(90, 84 - (k % 3) * 2, 108, 92, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, dash="4 3"))
    else:
        # Tumor budding: small 1-4 cell detached clusters breaking away from invasive front
        els.append(safe_rect(18, 26, 34, 76, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(dot_cloud_path([(34, 42), (34, 64), (34, 86)], 5.0, p["base"], p["stroke"]))
        # Detached tumor buds in stroma
        for j, (bx, by) in enumerate(((76 + reach, 44 + dy), (92 - reach * 0.5, 66 + dy), (78 + reach * 0.6, 86 + dy))):
            els.extend(mini_cell(bx, by, 7.4 + ((j + k) % 3) * 0.6, sec))
        els.extend(arrow_seg(54, 64, 70, 64 + dy, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 17. Intravasation Across Endothelial Barrier --------------------------
def arch_intravasation_barrier(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "tmem_doorway")  # tmem_doorway, paracellular, transcellular
    k = int(sp.get("k", 0))
    y_wall = 58.0 + ((k % 7) - 3) * 1.6
    cx = 64.0 + ((k % 9) - 4) * 2.0

    # Tissue stroma top, vessel lumen bottom
    els.append(safe_rect(18, 20, 92, y_wall - 20, rx=4, fill=TISSUE_HEXES[0], stroke="none"))
    els.append(safe_rect(18, y_wall + 8, 92, 108 - (y_wall + 8), rx=4, fill=PALETTES["terracotta"]["tint"], stroke="none"))

    # Endothelial cell monolayer wall with intravasation breach in center
    left_w = max(14.0, cx - 32.0)
    right_x = min(94.0, cx + 14.0)
    els.append(safe_rect(18, y_wall, left_w, 7.5, rx=3, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
    els.append(safe_rect(right_x, y_wall, 110.0 - right_x, 7.5, rx=3, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))

    # Squeezing tumor cell entering vessel lumen
    sq_d = (
        f"M {fmt(cx - 11)} {fmt(y_wall - 18)} C {fmt(cx + 11)} {fmt(y_wall - 18)} {fmt(cx + 12)} {fmt(y_wall - 4)} {fmt(cx + 6)} {fmt(y_wall + 4)} "
        f"C {fmt(cx + 12)} {fmt(y_wall + 14)} {fmt(cx + 10)} {fmt(y_wall + 26)} {fmt(cx)} {fmt(y_wall + 26)} "
        f"C {fmt(cx - 10)} {fmt(y_wall + 26)} {fmt(cx - 12)} {fmt(y_wall + 14)} {fmt(cx - 6)} {fmt(y_wall + 4)} "
        f"C {fmt(cx - 12)} {fmt(y_wall - 4)} {fmt(cx - 11)} {fmt(y_wall - 18)} {fmt(cx - 11)} {fmt(y_wall - 18)} Z"
    )
    els.append(path(sq_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(safe_ellipse(cx, y_wall + 14, 5.5, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    if mode == "tmem_doorway":
        # Perivascular TIE2+ macrophage (TMEM triad) flanking the endothelial doorway
        mx = clamp(cx - 28, 28, 44)
        els.append(path(dendritic_star(mx, y_wall - 14, 7.5, 11.5, 6 + (k % 2), phase=k * 0.45),
                        fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(safe_circle(mx, y_wall - 14, 3.6, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
    elif mode == "transcellular":
        # Transcellular endothelial pore ring framing passage
        els.append(dashed_circle(cx, y_wall + 4, 10.0, stroke=sec["stroke"], sw=1.1, dash="3 2"))
    # Bloodstream flow & RBCs in bottom lumen
    els.extend(arrow_seg(24, 96, 56, 96, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2))
    els.extend(arrow_seg(74, 96, 104, 96, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2))
    els.append(safe_ellipse(34 + (k % 4) * 2.5, 84, 5.5, 3.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    els.append(safe_ellipse(94 - (k % 4) * 2.5, 84, 5.5, 3.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    return els


# --- 18. Extravasation & Metastatic Niche Colonization ---------------------
def arch_extravasation_met_niche(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "extravasate")  # arrest, extravasate, micromet
    k = int(sp.get("k", 0))
    dx = ((k % 9) - 4) * 2.4
    dy = ((k % 5) - 2) * 2.0

    # Top vessel lumen, bottom distant organ parenchyma
    els.append(safe_rect(18, 20, 92, 26, rx=4, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
    els.append(safe_rect(18, 54, 92, 54, rx=5, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25))

    if stage == "arrest":
        # CTC wedged in narrowing capillary lumen adhering to E-selectin/VCAM-1
        cx = 64.0 + dx
        els.extend(mini_cell(cx, 33, 10.5, p))
        els.extend(arrow_seg(22, 33, cx - 14, 33, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.2))
        for bx in (cx - 8, cx, cx + 8):
            els.append(line(bx, 44, bx, 54, stroke=sec["stroke"], sw=1.3))
        # Distant organ parenchymal cells waiting below
        els.append(dot_cloud_path([(34 + (k % 3) * 2, 78 + dy), (64, 82 - dy), (94 - (k % 3) * 2, 78 + dy)], 7.0, sec["tint"], sec["stroke"]))
    elif stage == "extravasate":
        # Transmigrating tumor cell crossing vessel floor into distal parenchyma
        cx = 64.0 + dx * 0.8
        els.append(path(f"M {fmt(cx - 10)} 36 C {fmt(cx - 10)} 26 {fmt(cx + 10)} 26 {fmt(cx + 10)} 36 C {fmt(cx + 10)} 44 {fmt(cx + 4)} 48 {fmt(cx + 6)} 56 C {fmt(cx + 12)} 66 {fmt(cx + 10)} 78 {fmt(cx)} 78 C {fmt(cx - 10)} 78 {fmt(cx - 12)} 66 {fmt(cx - 6)} 56 C {fmt(cx - 4)} 48 {fmt(cx - 10)} 44 {fmt(cx - 10)} 36 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(cx, 65, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.extend(arrow_seg(cx + 18, 34, cx + 18, 74, p["stroke"], sw=1.25, head=3.4))
        els.extend(arrow_seg(24, 33, cx - 16, 33, PALETTES["terracotta"]["stroke"], sw=1.1, head=3.0, dash="3 2"))
        els.append(dot_cloud_path([(34, 84 + dy), (94, 84 - dy), (64, 96)], 6.2, sec["tint"], sec["stroke"]))
    else:
        # Outgrowing micrometastatic colony seeded in distal organ stroma with neo-vessel
        cx = 64.0 + dx * 0.6
        els.append(path(closed_blob(cx, 82, 24, 17, n=12, wobble=0.10, phase=k * 0.52),
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        cpts = [(cx - 10, 80), (cx, 76), (cx + 10, 81), (cx - 5, 89), (cx + 5, 88)]
        els.append(dot_cloud_path(cpts, 4.4, p["base"], p["stroke"]))
        els.extend(arrow_seg(cx, 46, cx, 62, p["stroke"], sw=1.2, head=3.2, dash="3 2"))
        # Flanking niche stromal cells & angiogenic vessel bud
        els.append(safe_ellipse(29, 82 + dy, 6.2, 3.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.1))
        els.append(safe_ellipse(99, 82 - dy, 6.2, 3.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.1))
        els.append(safe_circle(34 + (k % 5) * 4, 33, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
    return els


# --- 19. Circulating Tumor Cell (CTC) Clusters with Platelets --------------
def arch_ctc_platelet_cluster(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = sp.get("kind", "platelet_shield")  # platelet_shield, homotypic_cluster, ctc_neutrophil
    k = int(sp.get("k", 0))
    ph = k * 0.45

    # Bloodstream flow rails top and bottom
    els.append(line(18, 26, 110, 26, stroke=PALETTES["terracotta"]["base"], sw=1.15, dash="6 3"))
    els.append(line(18, 102, 110, 102, stroke=PALETTES["terracotta"]["base"], sw=1.15, dash="6 3"))
    els.extend(arrow_seg(20, 34, 42, 34, PALETTES["terracotta"]["shade"], sw=1.1, head=3.0))

    # Core cohesive CTC cluster (3-4 attached tumor cells with junction bars)
    n_ctc = 3 if kind != "homotypic_cluster" else 4
    c_pos = [(56, 58), (72, 56), (64, 72)] if n_ctc == 3 else [(54, 56), (72, 54), (56, 74), (74, 72)]
    c_pos = [(x + (k % 3 - 1) * 1.6, y + ((k // 3) % 3 - 1) * 1.4) for x, y in c_pos]
    for cx, cy in c_pos:
        els.extend(mini_cell(cx, cy, 11.2, p, nuc_scale=0.5))

    if kind == "platelet_shield":
        # Activated platelet cloak (dendritic/discoid platelets) shielding CTCs from shear & NK cells
        p_pts = [
            (42, 52), (46, 72), (56, 44), (76, 42),
            (86, 56), (82, 76), (64, 86),
        ]
        for px, py in p_pts:
            els.append(safe_ellipse(px + math.cos(ph) * 1.5, py + math.sin(ph) * 1.5, 4.4, 2.5,
                                    fill=sec["base"], stroke=sec["stroke"], sw=1.0, rot_deg=(px * 3 + k * 20) % 180))
        # NK cell deflected outside platelet cloak
        els.append(safe_circle(98, 44, 7.5, fill=PALETTES["sage_teal"]["tint"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.2))
        els.extend(arrow_seg(91, 47, 83, 52, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0, inhib=True))
    elif kind == "ctc_neutrophil":
        # CTC-neutrophil escort cluster driving cell-cycle progression in circulation
        nx, ny = 88.0, 66.0
        els.append(safe_circle(nx, ny, 12.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35))
        # Multilobed neutrophil nucleus
        els.append(dot_cloud_path([(nx - 4, ny - 3), (nx + 4, ny - 2), (nx, ny + 4)], 3.0, sec["base"], sec["stroke"]))
        # Cytokine proliferation cue from neutrophil to CTCs
        els.extend(curved_arrow(nx - 6, ny - 12, 78, 40, 68, 46, sec["stroke"], sw=1.2, head=3.2))
    else:
        # Pure homotypic CTC cluster with plakoglobin/desmosome adhesion bridges + high metastatic potential
        bridges = [
            f"M {fmt(c_pos[0][0])} {fmt(c_pos[0][1])} L {fmt(c_pos[1][0])} {fmt(c_pos[1][1])}",
            f"M {fmt(c_pos[0][0])} {fmt(c_pos[0][1])} L {fmt(c_pos[2][0])} {fmt(c_pos[2][1])}",
            f"M {fmt(c_pos[1][0])} {fmt(c_pos[1][1])} L {fmt(c_pos[3][0])} {fmt(c_pos[3][1])}",
        ]
        els.append(path(" ".join(bridges), fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(88, 64, 106, 64, p["stroke"], sw=1.25, head=3.4))
    return els


# --- 20. Microfluidic CTC Isolation & Liquid Biopsy Blood Workflow ---------
def arch_liquid_biopsy_ctc_capture(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    assay = sp.get("assay", "microfluidic")  # microfluidic, blood_tube, immunomagnetic
    k = int(sp.get("k", 0))
    dx = ((k % 9) - 4) * 2.2
    dy = ((k % 5) - 2) * 2.0

    if assay == "microfluidic":
        # Deterministic lateral displacement / affinity micropillar chip capturing large CTCs
        els.append(safe_rect(18, 30, 92, 68, rx=6, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4))
        # Staggered micropillar array (batched into 1 path for lean primitives)
        pillars = []
        stag = 5.0 + (k % 4) * 2.2
        for row in range(3):
            for col in range(4):
                px = 29.0 + col * 20.0 + (row % 2) * stag
                py = 44.0 + row * 20.0
                pillars.append((px, py))
        els.append(dot_cloud_path(pillars, 3.3 + (k % 3) * 0.35, PALETTES["lab_graphite"]["tint"], PALETTES["lab_graphite"]["stroke"]))
        # Captured large CTCs trapped on pillars + flowing small blood cells
        ctc_pts = [(46 + dx, 54 + dy * 0.6), (74 - dx * 0.7, 74 - dy * 0.6)]
        for cx, cy in ctc_pts:
            els.extend(mini_cell(cx, cy, 7.2, p))
        rbc_pts = [(26 + (k % 3) * 2, 56 + dy), (86 - (k % 3) * 2, 48 - dy), (98, 66 + dy * 0.5), (92, 82 - dy * 0.5)]
        els.append(dot_cloud_path(rbc_pts, 2.3, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        els.extend(arrow_seg(22, 22, 106, 22, sec["stroke"], sw=1.2, head=3.4))
    elif assay == "blood_tube":
        # Stratified EDTA/cfDNA liquid biopsy blood collection tube (plasma / buffy coat / RBC layers)
        tx = 46.0 + dx * 0.6
        p_h = 24.0 + (k % 5) * 2.2
        els.append(safe_rect(tx, 22, 36, 10, rx=3, fill=sec["base"], stroke=sec["stroke"], sw=1.3))
        els.append(path(f"M {fmt(tx + 2)} 32 L {fmt(tx + 34)} 32 L {fmt(tx + 34)} 94 A 16 14 0 0 1 {fmt(tx + 2)} 94 Z",
                        fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45, role="contour"))
        # Plasma top layer (ctDNA/EVs), thin buffy coat (CTCs/PBMCs), RBC bottom
        els.append(safe_rect(tx + 3, 40, 30, p_h, rx=1, fill=PALETTES["muted_ochre"]["tint"], stroke="none"))
        els.append(safe_rect(tx + 3, 40 + p_h, 30, 6, rx=1, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(path(f"M {fmt(tx + 3)} {fmt(46 + p_h)} L {fmt(tx + 33)} {fmt(46 + p_h)} L {fmt(tx + 33)} 93 A 15 13 0 0 1 {fmt(tx + 3)} 93 Z",
                        fill=PALETTES["terracotta"]["base"], stroke="none"))
        # Callout extraction arrows from plasma & buffy coat
        els.extend(arrow_seg(tx + 36, 40 + p_h * 0.5, 106, 36 + (k % 5) * 4, p["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(tx + 36, 43 + p_h, 106, 70 + (k % 5) * 3.5, sec["stroke"], sw=1.2, head=3.2))
    else:
        # Immunomagnetic anti-EpCAM ferrofluid bead capture of CTC toward magnet bar
        els.append(safe_rect(86, 28, 18, 72, rx=4, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4))
        els.append(safe_rect(86, 28, 18, 36, rx=3, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        # CTC decorated with anti-EpCAM magnetic beads pulled toward magnet
        cx, cy = 46.0 + dx, 64.0 + dy * 1.4
        els.extend(mini_cell(cx, cy, 13.5 + (k % 3) * 0.7, p))
        n_beads = 4 + (k % 3)
        beads = [(cx + 15.5 * math.cos(-0.9 + i * (1.8 / max(1, n_beads - 1))), cy + 15.5 * math.sin(-0.9 + i * (1.8 / max(1, n_beads - 1)))) for i in range(n_beads)]
        els.append(dot_cloud_path(beads, 2.8, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(cx + 18, cy - 8, 82, cy - 8, sec["stroke"], sw=1.25, head=3.4))
        els.extend(arrow_seg(cx + 18, cy + 8, 82, cy + 8, sec["stroke"], sw=1.25, head=3.4))
    return els


# --- 21. Cell-Free ctDNA Fragmentomics & Nucleosome Protection -------------
def arch_ctdna_fragmentomics(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "size_spectrum")  # size_spectrum, nucleosome_cfdna, end_motifs
    k = int(sp.get("k", 0))

    if mode == "size_spectrum":
        # Clean scientific axes showing cfDNA mononucleosome peak (~167 bp) vs short ctDNA (~135 bp) & 10bp sawtooth
        els.append(line(20, 96, 108, 96, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        els.append(line(20, 96, 20, 26, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        # Healthy 167bp mononucleosomal curve (dashed/tinted)
        h_peak = 34.0 + (k % 5) * 3.0
        hx = 73.0 + ((k % 7) - 3) * 2.0
        healthy_d = (
            f"M 22 95 Q 48 94 {fmt(hx - 12)} 72 Q {fmt(hx)} {fmt(h_peak)} {fmt(hx + 10)} 74 Q 94 94 106 95"
        )
        els.append(path(healthy_d + " L 22 95 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Shorter tumor ctDNA shifted left (~135-145bp) with 10bp helical periodicity ripples
        t_peak = 40.0 + ((k * 3) % 5) * 3.5
        tx = 48.0 + ((k % 5) - 2) * 2.4
        tumor_d = (
            f"M 22 95 Q 32 90 {fmt(tx - 12)} 78 Q {fmt(tx - 6)} 66 {fmt(tx)} {fmt(t_peak)} Q {fmt(tx + 6)} 62 {fmt(tx + 12)} 76 Q 70 92 104 95"
        )
        els.append(path(tumor_d, fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        # Mini dsDNA fragment glyphs floating above peaks
        els.append(line(tx - 10, 28, tx + 8, 28, stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(line(tx - 10, 32, tx + 6, 32, stroke=sec["base"], sw=1.2, role="detail"))
        els.append(line(hx - 6, 24, hx + 22, 24, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(hx - 6, 28, hx + 22, 28, stroke=p["base"], sw=1.2, role="detail"))
        # Size-shift arrow
        els.extend(arrow_seg(hx, 38, tx + 2, 38, sec["stroke"], sw=1.15, head=3.0))
    elif mode == "nucleosome_cfdna":
        # Histone octamer core protecting 147bp cfDNA + linker nuclease cleavage releasing short ctDNA
        els.append(safe_circle(64, 52, 16.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(64, 52, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Wrapped DNA double loops around nucleosome
        els.append(path("M 22 60 Q 44 74 64 70 Q 84 66 106 58", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(path("M 22 50 Q 44 32 64 34 Q 84 36 106 48", fill="none", stroke=sec["shade"], sw=1.3, role="contour"))
        # Endonuclease cleavage scissors marks flanking linker DNA
        for cx in (34, 94):
            els.append(line(cx - 4, 44, cx + 4, 62, stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
            els.append(line(cx + 4, 44, cx - 4, 62, stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
        # Released jagged short ctDNA fragments below
        els.extend(bdna_helix(26, 94, 60, 94, 4.2, 1.4, sec, phase0_deg=k * 20, sw=1.2))
        els.extend(bdna_helix(68, 94, 102, 94, 4.2, 1.4, p, phase0_deg=k * 35, sw=1.2))
    else:
        # 4-mer end-motif / jagged-end ctDNA fragment stack
        for i in range(5):
            y = 28.0 + i * 16.0
            x0 = 22.0 + ((i * 2 + k) % 7) * 3.2
            w = 56.0 - ((i + k) % 4) * 6.5
            ov = 4.0 + ((i + k) % 3) * 2.8
            els.append(line(x0, y, x0 + w, y, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(line(x0 + ov, y + 4.5, x0 + w + ov * 0.7, y + 4.5, stroke=sec["stroke"], sw=1.3, role="detail"))
            # End-motif nucleotide squares at 5' ends
            els.append(safe_rect(x0 - 3.5, y - 2.2, 4.4, 4.4, rx=1, fill=sec["base"], stroke=sec["stroke"], sw=0.9))
            els.append(safe_rect(x0 + w + ov * 0.7 - 1.0, y + 2.3, 4.4, 4.4, rx=1, fill=p["base"], stroke=p["stroke"], sw=0.9))
    return els


# --- 22. ctDNA Methylation Motifs & CpG Island Signatures ------------------
def arch_ctdna_methylation_motifs(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pat = sp.get("pat", "hyper_cpg")  # hyper_cpg, hypo_global, hydroxymethyl_5hmc, dmr_panel
    k = int(sp.get("k", 0))

    # Underlying B-DNA double helix
    els.extend(bdna_helix(18, 78, 110, 78, 7.0, 2.6, p, phase0_deg=k * 22, sw=1.35))

    # CpG lollipop methylation tracks above helix
    n_cpg = 7
    xs = [24.0 + i * 13.3 for i in range(n_cpg)]
    stems = []
    filled_pts = []
    open_pts = []
    hmc_pts = []

    for i, xx in enumerate(xs):
        h_stem = 22.0 + ((i + k) % 2) * 4.5
        y_top = 64.0 - h_stem
        stems.append(f"M {fmt(xx)} 64 L {fmt(xx)} {fmt(y_top + 4.2)}")
        if pat == "hyper_cpg":
            if i in (1, 2, 3, 4, 5) or (i + k) % 3 == 0:
                filled_pts.append((xx, y_top))
            else:
                open_pts.append((xx, y_top))
        elif pat == "hypo_global":
            if i in (0, 6) and (k % 2 == 0):
                filled_pts.append((xx, y_top))
            else:
                open_pts.append((xx, y_top))
        elif pat == "hydroxymethyl_5hmc":
            if i % 2 == 0:
                hmc_pts.append((xx, y_top))
            else:
                filled_pts.append((xx, y_top))
        else:
            # Tumor-of-origin DMR tissue-specific barcode pattern
            if ((i + k) % 2 == 0) or i == 3:
                filled_pts.append((xx, y_top))
            else:
                open_pts.append((xx, y_top))

    els.append(path(" ".join(stems), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    if filled_pts:
        els.append(dot_cloud_path(filled_pts, 4.0, sec["base"], sec["stroke"]))
    if open_pts:
        els.append(dot_cloud_path(open_pts, 4.0, WHITE_LUMEN, p["stroke"]))
    if hmc_pts:
        for hx, hy in hmc_pts:
            els.append(polygon(regular_polygon_pts(hx, hy, 4.4, 4, rot_deg=0),
                               fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.05))
    # DMR CpG-island bracket & promoter TSS transcription arrow
    els.append(path("M 32 96 L 32 102 L 96 102 L 96 96", fill="none", stroke=sec["stroke"], sw=1.25, role="contour"))
    els.append(line(44, 102, 84, 102, stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path("M 24 64 L 24 26 L 36 26", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    els.append(path("M 33 23 L 37 26 L 33 29", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    return els


# --- 23. Tumor-Derived Exosomes & Extracellular Vesicles (EVs) -------------
def arch_tumor_exosome_ev(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    cargo = sp.get("cargo", "mirna_dsdna")  # mirna_dsdna, pdl1_ev, mvb_budding
    k = int(sp.get("k", 0))
    ph = k * 0.45

    if cargo == "mvb_budding":
        # Multivesicular body (MVB) fusing with plasma lipid bilayer to release exosomes
        dx_m = ((k % 7) - 3) * 2.2
        y_m = 44.0 + ((k % 5) - 2) * 1.4
        cx_m = 64.0 + dx_m
        els.extend(lipid_bilayer(18, 110, y_m, 4.8, PALETTES["lab_graphite"], head_r=1.7, gap_ranges=[(cx_m - 12, cx_m + 12)], max_heads_per_leaflet=14))
        # MVB cup below membrane opening upward
        els.append(path(f"M {fmt(cx_m - 14)} {fmt(y_m + 4)} C {fmt(cx_m - 30)} {fmt(y_m + 12)} {fmt(cx_m - 30)} 98 {fmt(cx_m)} 100 C {fmt(cx_m + 30)} 98 {fmt(cx_m + 30)} {fmt(y_m + 12)} {fmt(cx_m + 14)} {fmt(y_m + 4)}",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Intraluminal vesicles inside MVB & escaping into extracellular space above
        ilvs = [(cx_m - 10, 72), (cx_m + 8, 74), (cx_m - 2, 86), (cx_m, 58), (cx_m - 8, 28 + (k % 3) * 2), (cx_m + 8, 25 + (k % 3) * 2), (cx_m, 21)]
        els.append(dot_cloud_path(ilvs, 4.2 + (k % 3) * 0.3, sec["tint"], sec["stroke"]))
        els.append(dot_cloud_path(ilvs, 1.8, sec["base"], "none"))
        els.extend(arrow_seg(cx_m, y_m + 8, cx_m, y_m - 12, sec["stroke"], sw=1.2, head=3.2))
    else:
        # Cross-sectional phospholipid bilayer exosome sphere (double concentric rings + lumen)
        els.append(safe_circle(64, 64, 31.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(safe_circle(64, 64, 25.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))
        # Radial lipid acyl ticks between outer and inner leaflet (batched)
        ticks = []
        for i in range(16):
            th = ph + 2.0 * math.pi * i / 16.0
            ticks.append(f"M {fmt(64 + 25.8 * math.cos(th))} {fmt(64 + 25.8 * math.sin(th))} L {fmt(64 + 30.8 * math.cos(th))} {fmt(64 + 30.8 * math.sin(th))}")
        els.append(path(" ".join(ticks), fill="none", stroke=p["base"], sw=0.95, role="detail"))

        # Surface tetraspanin loops (CD63/CD81/CD9) & integrin/PD-L1 ectodomains around rim
        for i in range(6):
            th = ph + i * math.pi / 3.0
            sx, sy = 64 + 31.0 * math.cos(th), 64 + 31.0 * math.sin(th)
            ex, ey = 64 + 39.5 * math.cos(th), 64 + 39.5 * math.sin(th)
            if cargo == "pdl1_ev" and i % 2 == 0:
                els.append(line(sx, sy, ex, ey, stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
                els.append(safe_circle(ex, ey, 3.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
            else:
                els.append(line(sx, sy, ex, ey, stroke=sec["stroke"], sw=1.25, role="contour"))
                els.append(safe_circle(ex, ey, 2.4, fill=sec["tint"], stroke=sec["stroke"], sw=0.95))

        # Encapsulated cargo: dsDNA helix + miRNA hairpins + TSG101/ALIX proteins
        els.extend(bdna_helix(46, 58, 82, 58, 4.2, 1.5, sec, phase0_deg=k * 30, sw=1.15))
        els.append(path("M 48 74 Q 56 66 64 74 Q 72 82 80 74", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(dot_cloud_path([(54, 79), (66, 70), (74, 78)], 2.2, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
    return els


# --- 24. Exosome Organotropism & Pre-Metastatic Niche Conditioning ---------
def arch_ev_organotropism_niche(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    organ = sp.get("organ", "liver")  # liver, lung, bone, brain
    k = int(sp.get("k", 0))
    dy = (k % 3 - 1) * 2.0

    # Left: Primary tumor shedding integrin-coded exosomes
    els.append(path(closed_blob(32, 64 + dy, 15.5, 19.0, n=10, wobble=0.10, phase=k * 0.5),
                    fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(dot_cloud_path([(28, 58 + dy), (36, 66 + dy), (30, 73 + dy)], 3.4, p["base"], p["stroke"]))

    # Central bloodstream transit arc with travelling EVs
    els.extend(curved_arrow(46, 52 + dy, 64, 32, 82, 50 - dy, sec["stroke"], sw=1.25, head=3.4, dash="4 2"))
    evs = [(54, 44), (64, 40 + (k % 2) * 3), (74, 44)]
    els.append(dot_cloud_path(evs, 3.6, sec["tint"], sec["stroke"]))
    els.append(dot_cloud_path(evs, 1.4, sec["base"], "none"))

    # Right: Target distant organ silhouette conditioned as pre-metastatic niche
    if organ == "liver":
        # Stylized bilobed hepatic wedge
        els.append(path("M 74 74 C 74 54 106 50 108 68 C 108 86 92 94 74 86 Z",
                        fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
    elif organ == "lung":
        # Stylized paired pulmonary lobes
        els.append(safe_ellipse(84, 74, 8.5, 15.0, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.3, rot_deg=-10))
        els.append(safe_ellipse(99, 74, 8.5, 15.0, fill=PALETTES["slate_blue"]["tint"], stroke=PALETTES["slate_blue"]["stroke"], sw=1.3, rot_deg=10))
    elif organ == "bone":
        # Stylized bone epiphysis/marrow niche
        els.append(path("M 80 56 C 76 50 88 48 92 56 L 96 56 C 100 48 110 52 104 60 L 100 84 C 106 90 98 98 92 90 L 88 90 C 82 98 74 90 80 84 Z",
                        fill=TISSUE_HEXES[0], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35, role="contour"))
    else:
        # Stylized cerebral cortex / BBB niche
        els.append(path(closed_blob(92, 72, 16.5, 15.0, n=12, wobble=0.09, phase=k * 0.4, freq=5),
                        fill=PALETTES["dusty_plum"]["tint"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.35, role="contour"))

    # Fibronectin / BMDC recruitment cues inside primed niche
    els.append(dot_cloud_path([(85, 72), (95, 76), (91, 66)], 2.2, sec["base"], sec["stroke"]))
    els.extend(arrow_seg(52, 86, 78, 86, p["stroke"], sw=1.15, head=3.2))
    return els


# --- 25. Ferroptosis (System Xc- / GPX4 & Lipid Peroxidation) --------------
def arch_ferroptosis_lipid_perox(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "gpx4_inhibit")  # gpx4_inhibit, xct_block, fenton_pufa
    k = int(sp.get("k", 0))
    y_mem = 44.0 + ((k % 7) - 3) * 1.6
    dx = ((k % 9) - 4) * 1.8
    ch_x = clamp(43.0 + dx * 0.7, 36.0, 52.0)

    # Plasma membrane phospholipid bilayer with System Xc- (SLC7A11/SLC3A2) channel
    els.extend(lipid_bilayer(18, 110, y_mem, 5.2, PALETTES["lab_graphite"], curve=((k % 3) - 1) * 2.5, head_r=1.7, gap_ranges=[(ch_x - 9, ch_x + 9)], max_heads_per_leaflet=14))
    # System Xc- antiporter heterodimer spanning bilayer
    els.append(safe_rect(ch_x - 7, y_mem - 8, 7, 16, rx=2.8, fill=p["base"], stroke=p["stroke"], sw=1.2))
    els.append(safe_rect(ch_x + 1, y_mem - 8, 6, 16, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.15))

    # Cystine import arrow through System Xc- (blocked if xct_block)
    els.extend(arrow_seg(ch_x, 20, ch_x, y_mem + 18, p["stroke"], sw=1.2, head=3.2, inhib=(mode == "xct_block")))

    # GSH -> GPX4 antioxidant axis (center-left)
    els.append(safe_ellipse(ch_x, 74, 11.0, 6.5, fill=PALETTES["sage_teal"]["tint"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.2))
    els.extend(arrow_seg(ch_x + 12, 74, 70 + dx * 0.4, 74, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.2, inhib=(mode == "gpx4_inhibit")))

    # Fenton iron catalysis Fe2+ -> Fe3+ & PUFA-PL-OOH lipid peroxide bursts damaging bilayer
    fe_x = clamp(84.0 + dx * 0.6, 76.0, 92.0)
    els.append(polygon(regular_polygon_pts(fe_x, 74, 8.5, 6, rot_deg=k * 17), fill=sec["base"], stroke=sec["stroke"], sw=1.3))
    els.extend(arrow_seg(fe_x, 64, fe_x, y_mem + 10, sec["stroke"], sw=1.3, head=3.4))
    # Lipid peroxidation burst sparks embedded in membrane right side
    sparks = [(fe_x - 12, y_mem - 12), (fe_x - 2, y_mem - 16), (fe_x + 10, y_mem - 12), (fe_x - 8, y_mem + 12), (fe_x + 10, y_mem + 12)]
    els.append(dot_cloud_path(sparks, 2.5, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    # Membrane rupture cracks at right
    els.append(path(f"M {fmt(fe_x - 4)} {fmt(y_mem - 5)} L {fmt(fe_x + 2)} {fmt(y_mem)} L {fmt(fe_x - 3)} {fmt(y_mem + 6)}", fill="none",
                    stroke=PALETTES["terracotta"]["stroke"], sw=1.4, role="contour"))
    # Lipid peroxide stress wave at bottom
    els.append(safe_rect(54 + dx * 0.4, 92, 48, 12, rx=4, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
    n_lp = 3 + (k % 3)
    els.append(dot_cloud_path([(60 + dx * 0.4 + i * (34.0 / max(1, n_lp - 1)), 98) for i in range(n_lp)], 2.2, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
    return els


# --- 26. Cuproptosis (Copper Ionophore, FDX1 & Lipoylated TCA Aggregation) -
def arch_cuproptosis_mito_agg(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "dlat_agg")  # dlat_agg, ionophore_influx, fes_loss
    k = int(sp.get("k", 0))
    dy = ((k % 7) - 3) * 1.8
    dx = ((k % 9) - 4) * 1.8

    # Outer & inner mitochondrial membranes with folded cristae
    els.append(safe_ellipse(64, 68 + dy, 44, 28, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    cristae_d = (
        f"M 28 {fmt(68 + dy)} Q 36 {fmt(50 + dy)} 44 {fmt(64 + dy)} Q 50 {fmt(78 + dy)} 56 {fmt(58 + dy)} "
        f"Q 64 {fmt(46 + dy)} 72 {fmt(64 + dy)} Q 80 {fmt(80 + dy)} 88 {fmt(58 + dy)} Q 94 {fmt(48 + dy)} 100 {fmt(68 + dy)} "
        f"Q 92 {fmt(88 + dy)} 64 {fmt(88 + dy)} Q 36 {fmt(88 + dy)} 28 {fmt(68 + dy)} Z"
    )
    els.append(path(cristae_d, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))

    # Copper ionophore (elesclomol-Cu2+) entering across outer membrane from top
    cu_x = clamp(44.0 + dx, 34.0, 56.0)
    els.append(polygon(regular_polygon_pts(cu_x, 26, 6.5, 6, rot_deg=k * 19), fill=sec["tint"], stroke=sec["stroke"], sw=1.25))
    els.append(safe_circle(cu_x, 26, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
    els.extend(arrow_seg(cu_x, 34, 48 + dx * 0.4, 56 + dy, sec["stroke"], sw=1.3, head=3.4))

    # FDX1 reductase node inside matrix converting Cu2+ -> Cu+
    els.append(safe_rect(42 + dx * 0.4, 60 + dy, 16, 12, rx=4, fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.15))

    if mode == "dlat_agg":
        # Copper-bridged toxic oligomerization/aggregation of lipoylated DLAT TCA enzymes
        n_a = 4 + (k % 4)
        agg_pts = [(80 + 7.5 * math.cos(k * 0.45 + i * 2.0 * math.pi / n_a), 66 + dy + 6.5 * math.sin(k * 0.45 + i * 2.0 * math.pi / n_a)) for i in range(n_a)]
        els.append(dot_cloud_path(agg_pts, 4.0, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(59 + dx * 0.4, 66 + dy, 70, 66 + dy, sec["stroke"], sw=1.2, head=3.2))
    elif mode == "fes_loss":
        # Fe-S cluster destabilization & proteotoxic stress explosion
        fx = clamp(80 + dx * 0.5, 72, 88)
        els.append(polygon(regular_polygon_pts(fx, 68 + dy, 7.5, 4, rot_deg=(k % 4) * 12), fill=PALETTES["terracotta"]["tint"],
                           stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        els.append(line(fx - 8, 60 + dy, fx + 8, 76 + dy, stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.append(line(fx + 8, 60 + dy, fx - 8, 76 + dy, stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
    else:
        # SLC31A1/CTR1 copper influx overload + ATP7B export deficit
        px = clamp(78 + dx * 0.6, 68, 86)
        els.append(safe_rect(px - 4, 36 + dy, 9, 10, rx=2.5, fill=sec["base"], stroke=sec["stroke"], sw=1.15))
        els.extend(arrow_seg(px, 22, px, 56 + dy, sec["stroke"], sw=1.25, head=3.2))
        els.append(dot_cloud_path([(68, 70 + dy), (78 + dx * 0.3, 74 + dy), (86, 68 + dy)], 2.8, sec["base"], sec["stroke"]))
    return els


# --- 27. Immunogenic Cell Death (ICD) DAMPs: CRT / ATP / HMGB1 -------------
def arch_icd_damps_release(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    focus = sp.get("focus", "triad")  # triad, crt_eat_me, atp_find_me, hmgb1_dc
    k = int(sp.get("k", 0))
    ph = k * 0.45

    # Stressed/dying tumor cell in center with ruptured/blebbing plasma membrane
    els.append(path(closed_blob(64, 64, 22.0, 21.0, n=12, wobble=0.14, phase=ph, freq=5),
                    fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Fragmenting pyknotic nucleus inside
    els.append(dashed_circle(64, 64, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.1, dash="3 2"))

    # Ecto-calreticulin (CRT) "eat-me" triangles translocated to outer membrane leaflet
    for i in range(4):
        th = ph + i * math.pi / 2.0 + 0.3
        cx, cy = 64 + 24.5 * math.cos(th), 64 + 24.5 * math.sin(th)
        els.append(polygon(regular_polygon_pts(cx, cy, 4.2, 3, rot_deg=math.degrees(th)),
                           fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05))

    if focus in ("triad", "atp_find_me"):
        # Extracellular ATP purinergic "find-me" dots radiating upper-right
        atp = [(84, 34), (94, 28), (98, 40), (88, 22)]
        els.append(dot_cloud_path(atp, 2.6, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(78, 48, 90, 36, sec["stroke"], sw=1.2, head=3.2))

    if focus in ("triad", "hmgb1_dc"):
        # Nuclear HMGB1 alarmin exiting toward TLR4 on recruiting dendritic cell lower-right / left
        els.extend(arrow_seg(54, 64, 28, 36, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.4))
        els.append(polygon(regular_polygon_pts(32, 30, 5.2, 5), fill=PALETTES["terracotta"]["base"],
                           stroke=PALETTES["terracotta"]["stroke"], sw=1.1))
        # Recruited cDC1 dendritic cell approaching from bottom
        els.append(path(dendritic_star(64, 100, 6.5, 11.0, 6, phase=ph), fill=PALETTES["sage_teal"]["tint"],
                        stroke=PALETTES["sage_teal"]["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(64, 88, 64, 83, PALETTES["sage_teal"]["stroke"], sw=1.15, head=3.0))
    else:
        # CRT-heavy ER stress + phagocytic recruitment arc
        els.extend(curved_arrow(64, 64, 88, 72, 102, 54, PALETTES["muted_ochre"]["stroke"], sw=1.2, head=3.2))
        els.append(path(dendritic_star(100, 38, 6.5, 10.5, 6, phase=ph), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    return els


# --- 28. Clonal Evolution Fishplots & Subclonal Sweeps ---------------------
def arch_clonal_evolution_fishplot(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    traj = sp.get("traj", "bottleneck")  # bottleneck, branching, linear_sweep, neutral
    k = int(sp.get("k", 0))
    amp = (k % 7) * 2.0
    t_shift = ((k % 5) - 2) * 3.0

    # Clean axes frame (time / treatment horizontal, clonal fraction vertical)
    els.append(line(18, 22, 18, 106, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    els.append(line(18, 106, 110, 106, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))

    if traj == "bottleneck":
        # Founding clone expands -> therapy bottleneck pinches -> resistant subclone sweeps
        bx = 62.0 + t_shift
        c1_d = (
            f"M 20 64 C 32 34 44 26 {fmt(bx - 6)} {fmt(46 + amp * 0.8)} C {fmt(bx + 2)} 56 {fmt(bx + 10)} 56 80 42 "
            f"C 90 28 100 26 108 26 L 108 102 C 100 102 90 100 80 86 "
            f"C {fmt(bx + 10)} 72 {fmt(bx + 2)} 72 {fmt(bx - 6)} {fmt(82 - amp * 0.8)} C 44 102 32 94 20 64 Z"
        )
        els.append(path(c1_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Sensitive subclone extinct at therapy line bx
        c2_d = f"M 32 54 C 42 42 52 44 {fmt(bx)} 60 C 52 72 42 74 32 54 Z"
        els.append(path(c2_d, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Resistant mutant subclone emerging through bottleneck and dominating relapse
        c3_d = (
            f"M {fmt(bx - 6)} 64 C {fmt(bx + 4)} 58 76 46 86 38 C 94 34 102 34 108 34 "
            f"L 108 94 C 102 94 94 92 86 88 C 76 80 {fmt(bx + 4)} 70 {fmt(bx - 6)} 64 Z"
        )
        els.append(path(c3_d, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        # Vertical therapy bottleneck dashed marker
        els.append(line(bx, 22, bx, 106, stroke=PALETTES["terracotta"]["stroke"], sw=1.2, dash="3 2.5"))
        els.extend(arrow_seg(bx, 18, bx, 30, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.0))
    elif traj == "branching":
        # Trunk expanding into two diverging parallel subclonal branches
        trunk_d = f"M 20 64 C 38 30 72 {fmt(24 + amp * 0.6)} 108 24 L 108 104 C 72 {fmt(104 - amp * 0.6)} 38 98 20 64 Z"
        els.append(path(trunk_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        b_sp = ((k % 9) - 4) * 2.2
        br1_d = f"M {fmt(44 + b_sp)} 52 C 62 34 86 {fmt(30 + amp * 0.7)} 108 30 L 108 60 C 86 58 62 56 {fmt(44 + b_sp)} 52 Z"
        br2_d = f"M {fmt(50 - b_sp * 0.7)} 76 C 68 68 88 68 108 68 L 108 98 C 88 {fmt(98 - amp * 0.7)} 68 92 {fmt(50 - b_sp * 0.7)} 76 Z"
        els.append(path(br1_d, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(path(br2_d, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        # Nested tertiary clone inside branch 1 + longitudinal sampling timepoint ticks
        els.append(path(f"M {fmt(74 + b_sp * 0.6)} 44 C 86 38 98 38 108 38 L 108 52 C 98 52 86 50 {fmt(74 + b_sp * 0.6)} 44 Z",
                        fill=WHITE_LUMEN, stroke=sec["stroke"], sw=1.05, role="detail"))
        els.append(line(48 + b_sp, 22, 48 + b_sp, 106, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="3 2.5"))
        els.append(line(82 + b_sp * 0.5, 22, 82 + b_sp * 0.5, 106, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="3 2.5"))
        els.append(safe_circle(48 + b_sp, 106, 2.6, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
        els.append(safe_circle(82 + b_sp * 0.5, 106, 2.6, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.95))
    elif traj == "linear_sweep":
        # Nested Russian-doll sequential selective sweeps (C1 -> C2 -> C3 -> C4)
        for idx, (x0, h, cp) in enumerate([(20, 40, p), (38 + t_shift * 0.7, 31, sec), (60 + t_shift * 0.8, 22, PALETTES["muted_ochre"]), (82 + t_shift * 0.5, 13, PALETTES["dusty_plum"])]):
            fill_c = cp["tint"] if idx == 0 else cp["base"]
            d = f"M {fmt(x0)} 64 C {fmt(x0 + 14)} {fmt(64 - h + amp * 0.45)} 94 {fmt(64 - h)} 108 {fmt(64 - h)} L 108 {fmt(64 + h)} C 94 {fmt(64 + h)} {fmt(x0 + 14)} {fmt(64 + h - amp * 0.45)} {fmt(x0)} 64 Z"
            els.append(path(d, fill=fill_c, stroke=cp["stroke"], sw=1.25, role="contour"))
        # Longitudinal driver acquisition biopsy markers
        els.append(line(40 + t_shift * 0.6, 22, 40 + t_shift * 0.6, 106, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="3 2.5"))
        els.append(line(72 + t_shift * 0.6, 22, 72 + t_shift * 0.6, 106, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="3 2.5"))
        els.append(safe_circle(40 + t_shift * 0.6, 106, 2.5, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
        els.append(safe_circle(72 + t_shift * 0.6, 106, 2.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.95))
    else:
        # Neutral / Big-Bang polyclonal coexistence (multiple slender ribbons + sampling markers)
        els.append(path("M 20 64 C 42 26 78 24 108 24 L 108 104 C 78 104 42 102 20 64 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for idx, (y_off, cp) in enumerate([(-20, sec), (-4, p), (12, PALETTES["muted_ochre"]), (26, PALETTES["sage_teal"])]):
            x0 = 34 + idx * 8 + t_shift * 0.6
            y_c = 64 + y_off + ((k + idx) % 5 - 2) * 1.4
            d = f"M {fmt(x0)} {fmt(y_c)} Q 76 {fmt(y_c - 6)} 108 {fmt(y_c - 5)} L 108 {fmt(y_c + 5)} Q 76 {fmt(y_c + 6)} {fmt(x0)} {fmt(y_c)} Z"
            els.append(path(d, fill=cp["base"], stroke=cp["stroke"], sw=1.1, role="contour"))
        els.append(line(56 + t_shift, 22, 56 + t_shift, 106, stroke=PALETTES["lab_graphite"]["base"], sw=1.0, dash="3 2.5"))
        els.append(safe_circle(56 + t_shift, 106, 2.5, fill=sec["base"], stroke=sec["stroke"], sw=0.95))
    return els


# --- 29. Drug-Tolerant Persister (DTP) Cells & Dormancy --------------------
def arch_drug_tolerant_persister(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    phase = sp.get("phase", "selection")  # selection, dormancy, relapse
    k = int(sp.get("k", 0))
    ph = k * 0.45
    dx = ((k % 9) - 4) * 2.0
    dy = ((k % 5) - 2) * 1.8

    if phase == "selection":
        # Drug exposure wave lysing bulk sensitive clones while sparing epigenetic DTP survivor
        wy = 31.0 + (k % 4) * 2.0
        els.append(path(f"M 18 {fmt(wy)} Q 42 {fmt(wy - 10)} 64 {fmt(wy)} Q 86 {fmt(wy + 10)} 110 {fmt(wy)}", fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(38 + (k % 3) * 3, wy + 4, 38 + (k % 3) * 3, 49, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(90 - (k % 3) * 3, wy + 4, 90 - (k % 3) * 3, 49, PALETTES["terracotta"]["stroke"], sw=1.15, head=3.0))
        # Dying/fragmenting sensitive cells (dashed outlines + debris)
        for j, (sx, sy) in enumerate(((32, 68), (94, 68), (44, 92), (82, 92))):
            els.append(dashed_circle(sx + ((k + j) % 3 - 1) * 2.2, sy + dy * 0.7, 8.6 + (j % 2) * 0.8, fill=p["tint"], stroke=p["shade"], sw=1.1, dash="2.5 2.5"))
        # Protected quiescent DTP cell in center with chromatin-remodeling shield ring
        els.append(safe_circle(64 + dx * 0.6, 72 + dy * 0.6, 14.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(dashed_circle(64 + dx * 0.6, 72 + dy * 0.6, 18.5, stroke=sec["shade"], sw=1.1, dash="4 2"))
        els.append(safe_circle(64 + dx * 0.6, 72 + dy * 0.6, 6.5, fill=sec["base"], stroke=sec["stroke"], sw=1.05))
    elif phase == "dormancy":
        # Slow-cycling G0 dormant cell resting in protective perivascular/marrow niche
        els.append(path(closed_blob(64, 64, 40, 34, n=12, wobble=0.06, phase=ph),
                        fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3, role="contour"))
        els.append(safe_circle(64 + dx * 0.4, 64 + dy * 0.5, 17.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45))
        els.append(safe_circle(64 + dx * 0.4, 64 + dy * 0.5, 8.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1))
        # Paused cell-cycle double-bar glyph at top-right of cell
        els.append(line(78 + dx * 0.4, 44, 78 + dx * 0.4, 54, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(83 + dx * 0.4, 44, 83 + dx * 0.4, 54, stroke=p["stroke"], sw=1.55, role="contour"))
        # Autophagy/stress vacuoles inside cytoplasm & protective niche stromal flankers
        els.append(dot_cloud_path([(52, 58 + dy), (74, 68 - dy), (58, 76)], 2.2, WHITE_LUMEN, sec["stroke"]))
        els.append(safe_ellipse(34, 64 + dy, 5.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.05))
        els.append(safe_ellipse(94, 64 - dy, 5.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.05))
        els.append(dashed_circle(64 + dx * 0.4, 64 + dy * 0.5, 23.0, stroke=sec["shade"], sw=1.0, dash="3 2.5"))
    else:
        # DTP drug-holiday regrowth / acquired genetic resistance relapse
        els.extend(mini_cell(30 + dx * 0.4, 64 + dy, 11.5, sec))
        els.extend(arrow_seg(44 + dx * 0.4, 64 + dy, 60, 64, p["stroke"], sw=1.3, head=3.5))
        # Relapse expanding cluster on right
        rpts = [(80, 50), (96, 54), (74, 70), (90, 70), (84, 86)]
        for j, (rx, ry) in enumerate(rpts):
            els.extend(mini_cell(rx + 2.6 * math.cos(ph + j), ry + 2.6 * math.sin(ph + j), 7.8 + ((j + k) % 3) * 0.45, p))
    return els


# --- 30. Synthetic Lethality (BRCA1/2 HRD + PARP Trapping) -----------------
def arch_synthetic_lethality_parp(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "parp_trap")  # parp_trap, sl_matrix, fork_collapse
    k = int(sp.get("k", 0))

    if mode == "parp_trap":
        # Replication fork B-DNA with trapped PARP1/2-PARPi clamp causing lethal DSB collapse
        els.extend(bdna_helix(18, 44, 110, 44, 6.2, 2.5, p, phase0_deg=k * 20, sw=1.35))
        # Single-strand nick + trapped PARP1/2 enzyme clamp gripping DNA
        els.append(safe_ellipse(64, 44, 13.5, 11.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(safe_rect(58, 39, 12, 10, rx=3, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        # Downward collapse arrow -> DSB broken duplexes in BRCA1/2-deficient cell
        els.extend(arrow_seg(64, 58, 64, 72, PALETTES["terracotta"]["stroke"], sw=1.3, head=3.5))
        els.extend(bdna_helix(18, 90, 56, 90, 5.2, 1.3, p, phase0_deg=k * 15, sw=1.25))
        els.extend(bdna_helix(72, 90, 110, 90, 5.2, 1.3, p, phase0_deg=k * 35, sw=1.25))
        # DSB lightning/X break between collapsed duplexes
        els.append(line(59, 82, 69, 98, stroke=PALETTES["terracotta"]["stroke"], sw=1.45, role="contour"))
        els.append(line(69, 82, 59, 98, stroke=PALETTES["terracotta"]["stroke"], sw=1.45, role="contour"))
    elif mode == "sl_matrix":
        # 2x2 synthetic lethality genetic interaction grid (WT/WT, MutA, MutB -> viable; MutA+MutB -> lethal)
        r_alive = 7.4 + (k % 5) * 1.1
        x_rot = (k % 7) * 1.6
        cells = [
            (22, 24, p["tint"], p["stroke"], True),
            (68, 24, p["tint"], p["stroke"], True),
            (22, 68, p["tint"], p["stroke"], True),
            (68, 68, PALETTES["terracotta"]["tint"], PALETTES["terracotta"]["stroke"], False),
        ]
        for ci, (x, y, fc, sc, alive) in enumerate(cells):
            els.append(safe_rect(x, y, 38, 36, rx=4 + (k % 4), fill=fc, stroke=sc, sw=1.35))
            if alive:
                els.append(safe_circle(x + 19 + ((ci + k) % 5 - 2) * 2.0, y + 18 + ((ci * 2 + k) % 3 - 1) * 1.8, r_alive, fill=WHITE_LUMEN, stroke=sc, sw=1.2))
                els.append(safe_circle(x + 19 + ((ci + k) % 5 - 2) * 2.0, y + 18 + ((ci * 2 + k) % 3 - 1) * 1.8, 3.4 + (k % 3) * 0.6, fill=p["base"], stroke="none"))
            else:
                # Synthetic lethal lysed cell X
                els.append(dashed_circle(x + 19, y + 18, 9.0 + (k % 5) * 0.9, fill=WHITE_LUMEN, stroke=sc, sw=1.15, dash="3 2"))
                els.append(line(x + 10 + x_rot * 0.5, y + 10, x + 28 - x_rot * 0.5, y + 26, stroke=sc, sw=1.5, role="contour"))
                els.append(line(x + 28 - x_rot * 0.5, y + 10, x + 10 + x_rot * 0.5, y + 26, stroke=sc, sw=1.5, role="contour"))
    else:
        # Replication fork Y-junction collapsing when encountering lesion without BRCA2/RAD51 protection
        els.extend(bdna_helix(18, 64, 58, 64, 5.5, 1.5, p, phase0_deg=k * 20, sw=1.3))
        # Leading & lagging daughter strands diverging right
        els.append(path("M 58 60 Q 78 40 108 32", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 58 68 Q 78 88 108 96", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 66 56 Q 82 46 104 42", fill="none", stroke=sec["stroke"], sw=1.3, role="detail", dash="5 2.5"))
        els.append(path("M 66 72 Q 82 82 104 86", fill="none", stroke=sec["stroke"], sw=1.3, role="detail", dash="5 2.5"))
        # Stalled PARP clamp at fork vertex
        els.append(polygon(regular_polygon_pts(60, 64, 8.5, 6), fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
    return els


# --- 31. DNA Damage Response, Replication Stress & MSI/TMB -----------------
def arch_ddr_replication_stress(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "atr_chk1")  # atr_chk1, msi_slippage, micronucleus_cin
    k = int(sp.get("k", 0))

    if mode == "atr_chk1":
        # Exposed ssDNA bubble coated by RPA heterotrimers -> ATR -> CHK1 -> WEE1 checkpoint cascade
        els.extend(bdna_helix(18, 34, 44, 34, 5.0, 1.1, p, phase0_deg=k * 15, sw=1.25))
        els.extend(bdna_helix(84, 34, 110, 34, 5.0, 1.1, p, phase0_deg=k * 30, sw=1.25))
        # Exposed ssDNA loop in middle
        els.append(path("M 44 30 Q 64 18 84 30", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 44 38 Q 64 50 84 38", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # RPA beads coating top ssDNA
        els.append(dot_cloud_path([(54, 24), (64, 22), (74, 24)], 3.2, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
        # ATR -> CHK1 -> WEE1 kinase signaling cascade below
        els.append(safe_ellipse(64, 56, 15, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25))
        els.extend(arrow_seg(64, 65, 64, 75, sec["stroke"], sw=1.25, head=3.2))
        els.append(safe_rect(48, 77, 32, 11, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.extend(arrow_seg(64, 90, 64, 102, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.2, inhib=True))
    elif mode == "msi_slippage":
        # Microsatellite instability (MSI-H) dinucleotide repeat slippage loop + MMR deficiency
        bx = 64.0 + ((k % 7) - 3) * 3.0
        bulge_h = 26.0 + (k % 4) * 3.0
        els.append(line(18, 68, 110, 68, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 18 54 L {fmt(bx - 14)} 54 C {fmt(bx - 12)} {fmt(bulge_h)} {fmt(bx + 12)} {fmt(bulge_h)} {fmt(bx + 14)} 54 L 110 54", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        # Repeat tick rungs along duplex
        rungs = [f"M {fmt(24 + i * 7)} 54 L {fmt(24 + i * 7)} 68" for i in range(12) if not (bx - 16 <= 24 + i * 7 <= bx + 16)]
        els.append(path(" ".join(rungs), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Unpaired microsatellite bases inside bulge
        els.append(dot_cloud_path([(bx - 7, bulge_h + 13), (bx, bulge_h + 8), (bx + 7, bulge_h + 13)], 2.6, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        # Missing MLH1/MSH2 MMR complex dashed outline & stalled polymerase clamps
        els.append(dashed_circle(bx, 88, 11.5 + (k % 3) * 0.8, fill=p["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.15, dash="3 2.5"))
        els.append(line(bx - 8, 80, bx + 8, 96, stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.append(line(bx + 8, 80, bx - 8, 96, stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.append(safe_ellipse(32 + (k % 3) * 2, 61, 6.2, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.05))
        els.append(safe_ellipse(96 - (k % 3) * 2, 61, 6.2, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    else:
        # Chromosomal instability (CIN) micronucleus rupture & cGAS sensing
        dx_n = ((k % 5) - 2) * 2.0
        els.append(safe_circle(52 + dx_n, 64, 26.5, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        # Chromatin threads & nucleolus inside main nucleus
        els.append(path(f"M {fmt(36 + dx_n)} 56 Q {fmt(52 + dx_n)} 44 {fmt(66 + dx_n)} 58 Q {fmt(52 + dx_n)} 74 {fmt(38 + dx_n)} 68", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(safe_circle(50 + dx_n, 66 + (k % 3 - 1) * 2.5, 5.5, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Lagging acentric chromosome fragment budded off into ruptured micronucleus
        my_mn = 56 + ((k % 7) - 3) * 3.2
        els.append(dashed_circle(96, my_mn, 11.0 + (k % 3) * 0.7, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, dash="4 2"))
        els.append(path(f"M 91 {fmt(my_mn - 4)} L 101 {fmt(my_mn + 4)} M 101 {fmt(my_mn - 4)} L 91 {fmt(my_mn + 4)}",
                        fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(79 + dx_n, 58, 85, my_mn, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.0))
        # Cytosolic cGAS dimer docking onto ruptured micronucleus
        els.append(safe_ellipse(91, clamp(my_mn + 18, 30, 102), 5.5, 3.8, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.05))
        els.append(safe_ellipse(100, clamp(my_mn + 18, 30, 102), 5.5, 3.8, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.05))
    return els


# --- 32. Oncogenic RTK Dimerization & Kinase Modules -----------------------
def arch_oncogenic_rtk_module(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "ligand_dimer")  # ligand_dimer, tki_block, fusion_constitutive
    k = int(sp.get("k", 0))
    y_mem = 58.0 + ((k % 7) - 3) * 1.6
    sep = 10.5 + (k % 5) * 1.4
    dx = ((k % 5) - 2) * 1.8
    cx = 64.0 + dx

    els.extend(lipid_bilayer(18, 110, y_mem, 5.0, PALETTES["lab_graphite"], curve=((k % 3) - 1) * 2.5, head_r=1.7, gap_ranges=[(cx - sep - 9, cx + sep + 9)], max_heads_per_leaflet=14))

    # Left and right RTK protomers spanning plasma membrane
    for idx, rx in enumerate((cx - sep, cx + sep)):
        cp = p if idx == 0 else (sec if mode != "ligand_dimer" else p)
        # Transmembrane stem
        els.append(safe_rect(rx - 2.6, y_mem - 16, 5.2, 34, rx=2.2, fill=cp["shade"], stroke=cp["stroke"], sw=1.2))
        # Extracellular cysteine-rich / Ig-like ectodomains
        els.append(safe_ellipse(rx + (-4 if idx == 0 else 4), y_mem - 24, 6.2, 9.5, fill=cp["tint"], stroke=cp["stroke"], sw=1.25))
        # Intracellular tyrosine kinase bilobed domain
        els.append(safe_ellipse(rx, y_mem + 25, 8.8, 11.2, fill=cp["base"], stroke=cp["stroke"], sw=1.3))

    if mode == "ligand_dimer":
        # Growth factor dimer (EGF/HGF/FGF) bridging ectodomains + trans-autophosphorylation P badges
        els.append(safe_ellipse(cx, y_mem - 29, 8.5, 5.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25))
        # Phosphotyrosine activation dots on kinase tails
        p_pts = [(cx - sep - 12, y_mem + 22), (cx - sep - 10, y_mem + 34), (cx + sep + 12, y_mem + 22), (cx + sep + 10, y_mem + 34)]
        els.append(dot_cloud_path(p_pts, 2.8, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
        els.extend(arrow_seg(cx, y_mem + 38, cx, 108, p["stroke"], sw=1.3, head=3.4))
    elif mode == "tki_block":
        # ATP-competitive / allosteric TKI small-molecule diamond wedged into kinase catalytic cleft
        for rx in (cx - sep, cx + sep):
            els.append(polygon(regular_polygon_pts(rx, y_mem + 25, 4.8, 4, rot_deg=k * 15),
                               fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.1))
        els.extend(arrow_seg(cx, y_mem + 38, cx, 106, PALETTES["terracotta"]["stroke"], sw=1.3, head=3.4, inhib=True))
    else:
        # Constitutive ligand-independent oncogenic RTK fusion / coiled-coil dimerization (ALK/RET/ROS1)
        els.append(path(wavy_fiber(cx - sep, y_mem - 36, cx + sep, y_mem - 36, 3.0, 2.5, phase=k * 0.55), fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(dot_cloud_path([(cx - sep - 11, y_mem + 28), (cx + sep + 11, y_mem + 28)], 3.0, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        els.extend(arrow_seg(cx, y_mem + 38, cx, 108, sec["stroke"], sw=1.3, head=3.4))
    return els


# --- 33. RAS-RAF-MEK-ERK MAPK Cascade --------------------------------------
def arch_ras_raf_mek_erk_cascade(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "cascade")  # cascade, kras_g12c, raf_dimer_paradox
    k = int(sp.get("k", 0))
    dx = ((k % 9) - 4) * 2.4
    dy = ((k % 5) - 2) * 1.3

    # Plasma membrane inner leaflet anchor at top
    els.append(path(f"M 18 {fmt(26 + dy)} Q 64 {fmt(18 + dy)} 110 {fmt(26 + dy)}", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45, role="contour"))
    els.append(path(f"M 18 {fmt(31 + dy)} Q 64 {fmt(23 + dy)} 110 {fmt(31 + dy)}", fill="none", stroke=PALETTES["lab_graphite"]["base"], sw=1.1, role="detail"))

    # Membrane-farnesylated RAS GTPase (top)
    els.append(line(64 + dx, 27 + dy, 64 + dx, 36 + dy, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(safe_ellipse(64 + dx, 42 + dy, 13.5 + (k % 3) * 0.8, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
    # GTP phosphate badge
    els.append(safe_circle(81 + dx, 40 + dy, 3.8, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.05))

    if mode == "kras_g12c":
        # Covalent Switch-II pocket inhibitor locking KRAS G12C in inactive GDP-bound state
        els.append(polygon(regular_polygon_pts(47 + dx, 42 + dy, 5.5, 6, rot_deg=k * 17), fill=PALETTES["terracotta"]["base"],
                           stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        els.extend(arrow_seg(64 + dx, 51 + dy, 64 + dx, 63 + dy, PALETTES["terracotta"]["stroke"], sw=1.3, head=3.4, inhib=True))
    else:
        els.extend(arrow_seg(64 + dx, 51 + dy, 64 + dx, 61 + dy, p["stroke"], sw=1.25, head=3.2))

    # RAF kinase (homodimer/heterodimer BRAF-CRAF)
    if mode == "raf_dimer_paradox":
        els.append(safe_ellipse(54 + dx, 68 + dy, 10.5, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25))
        els.append(safe_ellipse(74 + dx, 68 + dy, 10.5, 6.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.25))
    else:
        els.append(safe_rect(48 + dx, 62 + dy, 32, 11.5, rx=5, fill=sec["tint"], stroke=sec["stroke"], sw=1.25))

    # MEK1/2 -> ERK1/2 phosphorylation relay
    els.extend(arrow_seg(64 + dx, 75 + dy, 64 + dx, 83 + dy, sec["stroke"], sw=1.2, head=3.0))
    els.append(safe_rect(50 + dx, 84 + dy, 28, 10, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    els.extend(arrow_seg(64 + dx, 95 + dy, 64 + dx, 104, p["stroke"], sw=1.2, head=3.0))
    # Nuclear entry dashed arc at bottom
    els.append(path("M 26 108 Q 64 98 102 108", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.15, dash="4 2.5"))
    # Phosphorylation dots along RAF/MEK
    els.append(dot_cloud_path([(85 + dx, 68 + dy), (82 + dx, 89 + dy)], 2.4, PALETTES["muted_ochre"]["base"], PALETTES["muted_ochre"]["stroke"]))
    return els


# --- 34. PI3K-AKT-mTORC1/2 Module & PTEN Brake -----------------------------
def arch_pi3k_akt_mtor_module(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "active_pten_loss")  # active_pten_loss, pten_intact, mtor_inhib
    k = int(sp.get("k", 0))
    dx = ((k % 9) - 4) * 2.0
    dy = ((k % 5) - 2) * 1.4

    # Plasma membrane phospholipid top strip with PIP2 -> PIP3 conversion
    els.append(safe_rect(18, 22, 92, 10, rx=3, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25))
    els.append(safe_circle(34 + dx * 0.5, 27, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    els.append(safe_circle(64 + dx * 0.5, 27, 4.6, fill=sec["base"], stroke=sec["stroke"], sw=1.15))
    els.extend(arrow_seg(40 + dx * 0.5, 27, 57 + dx * 0.5, 27, sec["stroke"], sw=1.2, head=3.0))

    # PI3K p110/p85 heterodimer below PIP2->PIP3
    els.append(safe_ellipse(46 + dx * 0.5, 44 + dy, 11, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.25))

    # PTEN tumor-suppressor phosphatase brake reversing PIP3 -> PIP2
    pten_fill = PALETTES["sage_teal"]["base"] if mode == "pten_intact" else WHITE_LUMEN
    els.append(safe_rect(76 + dx * 0.4, 38 + dy, 22, 11, rx=4, fill=pten_fill, stroke=PALETTES["sage_teal"]["stroke"], sw=1.25))
    if mode == "pten_intact":
        els.extend(curved_arrow(84 + dx * 0.4, 38 + dy, 74, 24, 52 + dx * 0.5, 24, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.0))
    else:
        # Loss-of-function X across PTEN
        els.append(line(79 + dx * 0.4, 40 + dy, 95 + dx * 0.4, 47 + dy, stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.append(line(95 + dx * 0.4, 40 + dy, 79 + dx * 0.4, 47 + dy, stroke=PALETTES["terracotta"]["stroke"], sw=1.35))

    # PIP3 recruits AKT + PDK1/mTORC2 -> inhibits TSC1/2 -> activates mTORC1 growth hub
    els.extend(arrow_seg(64 + dx * 0.5, 33, 64 + dx * 0.5, 54 + dy, sec["stroke"], sw=1.25, head=3.2))
    els.append(safe_ellipse(64 + dx * 0.5, 62 + dy, 14, 7.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.3))
    els.append(safe_circle(44 + dx * 0.5, 62 + dy, 5.2, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
    # TSC1/2 inhibitory relay -> mTORC1 complex
    els.extend(arrow_seg(64 + dx * 0.5, 70 + dy, 64 + dx * 0.5, 82, sec["stroke"], sw=1.25, head=3.2, inhib=(mode == "mtor_inhib")))
    # Dimeric mTORC1 complex (mTOR + Raptor) at bottom
    els.append(safe_rect(36 + dx, 85, 56, 17, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.4))
    els.append(safe_circle(50 + dx, 93.5, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
    els.append(safe_circle(78 + dx, 93.5, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0))
    return els


# --- 35. TIL Extraction, Expansion & Adoptive Reinfusion -------------------
def arch_til_therapy_workflow(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    stage = sp.get("stage", "full_loop")  # full_loop, rep_bioreactor, infusion_homing
    k = int(sp.get("k", 0))

    if stage == "full_loop":
        # 4-quadrant cyclic TIL workflow: Tumor excision -> Fragment digestion -> IL-2 REP -> Reinfusion
        # Q1 Top-Left: Resected tumor fragment
        els.append(path(closed_blob(36, 36, 15, 13, n=10, wobble=0.11, phase=k * 0.4),
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(dot_cloud_path([(32, 34), (40, 38), (36, 30)], 2.2, sec["base"], sec["stroke"]))
        # Q2 Top-Right: Multiwell IL-2 pre-REP isolation
        els.append(safe_rect(76, 24, 28, 24, rx=4, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25))
        els.append(dot_cloud_path([(84, 32), (96, 32), (84, 41), (96, 41)], 2.8, sec["tint"], sec["stroke"]))
        # Q3 Bottom-Right: Massive REP bioreactor bag of expanded TILs
        els.append(safe_rect(74, 72, 32, 28, rx=6, fill=sec["tint"], stroke=sec["stroke"], sw=1.4))
        els.append(dot_cloud_path([(82, 81), (90, 79), (98, 82), (85, 91), (95, 91)], 2.6, sec["base"], sec["stroke"]))
        # Q4 Bottom-Left: IV reinfusion bag/line returning TILs to patient tumor
        els.append(safe_rect(26, 72, 22, 26, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(dot_cloud_path([(33, 82), (41, 82), (37, 89)], 2.2, sec["base"], sec["stroke"]))
        # Workflow clockwise arrows
        els.extend(arrow_seg(54, 36, 72, 36, p["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(90, 52, 90, 68, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(70, 86, 52, 86, sec["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(36, 68, 36, 52, p["stroke"], sw=1.2, head=3.2))
    elif stage == "rep_bioreactor":
        # Rapid Expansion Protocol (REP) flask with feeder cells + anti-CD3 + IL-2 driving clonal TIL burst
        fl_y = 66.0 + (k % 5) * 2.5
        els.append(path("M 52 22 L 76 22 L 76 38 L 102 88 A 12 12 0 0 1 92 104 L 36 104 A 12 12 0 0 1 26 88 L 52 38 Z",
                        fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 36 {fmt(fl_y)} L 92 {fmt(fl_y)} L 100 88 A 10 10 0 0 1 91 102 L 37 102 A 10 10 0 0 1 28 88 Z",
                        fill=sec["tint"], stroke="none"))
        til_pts = [(44 + (i % 4) * 12 + ((i + k) % 3) * 1.6, fl_y + 12 + (i // 4) * 11) for i in range(6 + (k % 3))]
        els.append(dot_cloud_path(til_pts, 3.4, sec["base"], sec["stroke"]))
        # Anti-CD3 Y-antibody, feeder cells & bioreactor volume ticks
        els.append(mini_igg(64 + ((k % 5) - 2) * 2.0, 47, 1.1, ((k % 5) - 2) * 8, p, sw=1.2))
        els.extend(arrow_seg(64, 57, 64, fl_y - 2, p["stroke"], sw=1.2, head=3.0))
        els.append(safe_rect(50, 19, 28, 4.2, rx=1.8, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0))
        els.append(line(36, 78, 42, 78, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0))
        els.append(line(32, 88, 38, 88, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0))
        els.append(safe_circle(84 - (k % 4) * 3, fl_y + 5, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95))
    else:
        # Expanded clonal TILs homing to & lysing autologous solid tumor mass
        els.append(path(closed_blob(84, 64, 22, 25, n=12, wobble=0.10, phase=k * 0.5),
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(dot_cloud_path([(80, 56), (90, 66), (82, 74)], 4.5, p["base"], p["stroke"]))
        for ty in (38, 64, 90):
            els.extend(mini_cell(30, ty, 8.5, sec))
            els.extend(arrow_seg(41, ty, 60, 64 + (ty - 64) * 0.4, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 36. Personalized Neoantigen Vaccine & cDC1 Cross-Priming --------------
def arch_neoantigen_vaccine_priming(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    fmt_kind = sp.get("fmt", "mrna_lnp")  # mrna_lnp, peptide_slp, dc_priming
    k = int(sp.get("k", 0))
    ph = k * 0.45

    if fmt_kind == "mrna_lnp":
        # Lipid nanoparticle encoding concatenated multi-epitope neoantigen mRNA -> cDC1 uptake
        els.append(safe_circle(38, 44, 17.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(dashed_circle(38, 44, 13.5, stroke=p["shade"], sw=1.0, dash="2.5 2"))
        # Concatenated poly-epitope mRNA squiggle inside LNP
        els.append(path(wavy_fiber(28, 44, 48, 44, 4.0, 2.2, phase=ph), fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        # Uptake arrow to cDC1 cross-presenting cell
        els.extend(arrow_seg(56, 52, 70, 62, p["stroke"], sw=1.25, head=3.2))
        els.append(path(dendritic_star(84, 76, 13.5, 22.0, 7, phase=ph), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(safe_circle(84, 76, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0))
        # Primed CD8+ T cell top-right
        els.extend(mini_cell(94, 30, 10.5, PALETTES["sage_teal"]))
        els.extend(arrow_seg(88, 54, 92, 42, PALETTES["sage_teal"]["stroke"], sw=1.2, head=3.2))
    elif fmt_kind == "peptide_slp":
        # Synthetic long peptide (SLP) bead chain with somatic missense neo-epitope + TLR adjuvant
        n_res = 6 + (k % 3)
        mut_i = 1 + (k % (n_res - 2))
        pts = [(22 + i * (74.0 / max(1, n_res - 1)), 35 + ((i + k) % 2) * 8) for i in range(n_res)]
        els.append(polyline(pts, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(dot_cloud_path(pts, 3.6, p["tint"], p["stroke"]))
        # Highlighted somatic mutant neo-residue
        els.append(polygon(regular_polygon_pts(pts[mut_i][0], pts[mut_i][1], 5.0, 4, rot_deg=k * 15),
                           fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.15))
        mx_p = clamp(pts[mut_i][0], 40.0, 88.0)
        els.extend(arrow_seg(mx_p, 49, mx_p, 68, p["stroke"], sw=1.25, head=3.2))
        # Proteasome -> MHC-I presentation cup at bottom
        els.append(safe_rect(mx_p - 14, 72, 28, 12, rx=4, fill=sec["tint"], stroke=sec["stroke"], sw=1.25))
        els.append(path(f"M {fmt(mx_p - 6)} 92 L {fmt(mx_p - 6)} 102 L {fmt(mx_p + 6)} 102 L {fmt(mx_p + 6)} 92", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(mx_p, 97, 3.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    else:
        # cDC1 lymph-node cross-priming immunological synapse with clonal CD8+ T expansion
        els.append(path(dendritic_star(44, 64, 15.0, 23.5, 7, phase=ph), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(44, 64, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # MHC-I / neoantigen / TCR synapse bridge
        els.append(line(64, 64, 78, 64, stroke=PALETTES["terracotta"]["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(71, 64, 3.8, 4, rot_deg=0), fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
        # Expanding daughter effector T cells on right
        els.extend(mini_cell(90, 64, 11.0, sec))
        els.extend(mini_cell(96, 34, 8.2, sec))
        els.extend(mini_cell(96, 94, 8.2, sec))
        els.extend(arrow_seg(92, 52, 95, 44, sec["stroke"], sw=1.15, head=2.8))
        els.extend(arrow_seg(92, 76, 95, 84, sec["stroke"], sw=1.15, head=2.8))
    return els


# --- 37. Radiopharmaceutical Targeted Alpha/Beta Conjugates ----------------
def arch_radiopharma_conjugate(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    emitter = sp.get("emitter", "alpha")  # alpha (Ac-225/Pb-212), beta (Lu-177/Y-90), pet_pair
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 2.0
    dx = ((k % 5) - 2) * 1.5
    cx_c = 82.0 + dx

    # Left: Tumor-targeting ligand/peptidomimetic binding surface receptor (PSMA/SSTR2/FAP)
    els.append(path("M 18 28 Q 34 64 18 100", fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M 24 {fmt(58 + dy)} L 38 {fmt(58 + dy)} C 44 {fmt(58 + dy)} 44 {fmt(70 + dy)} 38 {fmt(70 + dy)} L 24 {fmt(70 + dy)}",
                    fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Targeting ligand head docking into receptor pocket
    els.append(polygon(regular_polygon_pts(44, 64 + dy, 7.2, 6, rot_deg=k * 17), fill=p["base"], stroke=p["stroke"], sw=1.25))

    # Spacer linker bridge -> Macrocyclic DOTA/NOTA chelator ring
    els.append(path(wavy_fiber(51, 64 + dy, cx_c - 13, 64 + dy, 2.5, 2.0, phase=k * 0.5), fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    # Octagonal DOTA chelator cage coordinating radionuclide core
    els.append(polygon(regular_polygon_pts(cx_c, 64 + dy, 13.5, 8, rot_deg=22.5 + (k % 5) * 9), fill=sec["tint"], stroke=sec["stroke"], sw=1.4, role="contour"))
    els.append(safe_circle(cx_c, 64 + dy, 5.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2))

    # Ionizing radiation tracks distinguishing Alpha (short dense high-LET) vs Beta (long cross-fire) vs PET
    if emitter == "alpha":
        # Short bold heavy alpha-particle tracks + clustered DNA DSB hits
        for ang_deg in (-55 + (k % 4) * 5, -15 + (k % 3) * 5, 25 - (k % 3) * 5, 65 - (k % 4) * 5):
            a = math.radians(ang_deg)
            els.extend(arrow_seg(cx_c + 15 * math.cos(a), 64 + dy + 15 * math.sin(a),
                                 cx_c + 26 * math.cos(a), 64 + dy + 26 * math.sin(a),
                                 PALETTES["terracotta"]["stroke"], sw=1.45, head=3.5))
    elif emitter == "beta":
        # Long wavy beta-particle crossfire tracks spanning multi-cell range
        els.append(path(wavy_fiber(cx_c, 48 + dy, 106, 22 + (k % 3) * 3, 3.2, 2.5, phase=k * 0.5), fill="none", stroke=sec["stroke"], sw=1.2, role="detail", dash="4 2"))
        els.append(path(wavy_fiber(cx_c, 80 + dy, 106, 106 - (k % 3) * 3, 3.2, 2.5, phase=k * 0.5 + 1.0), fill="none", stroke=sec["stroke"], sw=1.2, role="detail", dash="4 2"))
        els.append(path(wavy_fiber(cx_c + 14, 64 + dy, 110, 64 + dy, 2.5, 2.0, phase=k * 0.4), fill="none", stroke=sec["stroke"], sw=1.2, role="detail", dash="4 2"))
    else:
        # Theranostic PET positron annihilation 180-deg dual gamma rays (Ga-68 / Cu-64)
        tilt_g = ((k % 5) - 2) * 3.5
        els.extend(arrow_seg(cx_c, 48 + dy, clamp(cx_c + tilt_g, 60, 108), 20, PALETTES["slate_blue"]["stroke"], sw=1.3, head=3.4, dash="3 2"))
        els.extend(arrow_seg(cx_c, 80 + dy, clamp(cx_c - tilt_g, 60, 108), 108, PALETTES["slate_blue"]["stroke"], sw=1.3, head=3.4, dash="3 2"))
    return els


# --- 38. Antibody-Drug Conjugates (ADC) & Bystander Killing ----------------
def arch_adc_bystander_killing(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "adc_dar")  # adc_dar, bystander, lysosomal_release
    k = int(sp.get("k", 0))
    dar = int(sp.get("dar", 4))

    if mode == "adc_dar":
        # Crisp editorial Y-shaped IgG backbone with symmetric linker-payload warheads (DAR 2, 4, or 8)
        # Heavy + light chains
        els.append(path("M 64 102 L 64 60 L 34 30 M 64 60 L 94 30", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path("M 58 98 L 58 63 L 30 35 M 70 98 L 70 63 L 98 35", fill="none", stroke=p["base"], sw=1.3, role="detail"))
        # Hinge disulfide bridges
        els.append(line(58, 66, 70, 66, stroke=p["stroke"], sw=1.2))
        els.append(line(58, 72, 70, 72, stroke=p["stroke"], sw=1.2))
        # Attached cytotoxic payload warhead polygons on cleavable linkers
        anchor_pts = [(44, 40), (84, 40), (54, 78), (74, 78)]
        if dar == 2:
            anchor_pts = [(54, 78), (74, 78)]
        elif dar >= 8:
            anchor_pts = [(38, 34), (90, 34), (48, 48), (80, 48), (54, 74), (74, 74), (54, 88), (74, 88)]
        for idx, (ax, ay) in enumerate(anchor_pts):
            side = -1.0 if ax < 64 else 1.0
            px, py = clamp(ax + side * 12.0), clamp(ay + (idx % 2) * 2.0)
            els.append(line(ax, ay, px, py, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1, dash="2.5 1.5"))
            els.append(polygon(regular_polygon_pts(px, py, 4.2, 5, rot_deg=k * 15),
                               fill=sec["base"], stroke=sec["stroke"], sw=1.05))
    elif mode == "bystander":
        # Ag-positive tumor cell (left) releasing membrane-permeable payload diffusing into Ag-negative neighbor (right)
        dy_b = ((k % 7) - 3) * 2.0
        els.extend(mini_cell(40, 68 + dy_b, 20.0, p))
        els.extend(mini_cell(88, 68 - dy_b, 20.0, PALETTES["lab_graphite"]))
        # ADC docking onto surface antigen on left cell
        els.append(mini_igg(40 + ((k % 5) - 2) * 2.0, 34 + dy_b, 1.35, 180 + ((k % 5) - 2) * 7, sec, sw=1.3))
        # Released payload molecules diffusing across membranes into adjacent Ag-negative tumor cell
        n_pay = 4 + (k % 4)
        p_pts = [(46 + i * (38.0 / max(1, n_pay - 1)), 62 + ((i + k) % 3) * 3.0) for i in range(n_pay)]
        els.append(dot_cloud_path(p_pts, 2.4, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        els.extend(curved_arrow(44, 58 + dy_b, 64, 42 + (k % 4) * 3, 84, 60 - dy_b, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.4))
    else:
        # Endosomal/lysosomal cathepsin-B cleavage releasing payload toward nuclear DNA/microtubules
        els.extend(lipid_bilayer(18, 110, 34.0, 4.5, PALETTES["lab_graphite"], head_r=1.6, max_heads_per_leaflet=14))
        els.append(mini_igg(64, 22, 1.0, 180, p, sw=1.2))
        els.extend(arrow_seg(64, 42, 64, 56, p["stroke"], sw=1.2, head=3.0))
        # Lysosome vesicle cleaving ADC
        els.append(safe_circle(64, 68, 13.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.35))
        els.append(dot_cloud_path([(59, 66), (69, 70), (64, 73)], 2.3, PALETTES["terracotta"]["base"], PALETTES["terracotta"]["stroke"]))
        # Free payload attacking nuclear DNA helix below
        els.extend(arrow_seg(64, 82, 64, 92, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.0))
        els.extend(bdna_helix(28, 100, 100, 100, 4.5, 2.0, p, phase0_deg=k * 20, sw=1.2))
    return els


# --- 39. Patient-Derived Tumoroids (PDO) & Immune Co-Culture ---------------
def arch_patient_derived_tumoroid(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "dome_acinus")  # dome_acinus, immune_coculture, drug_screen
    k = int(sp.get("k", 0))
    ph = k * 0.45

    # Culture plate floor + 3D hydrogel matrix dome
    els.append(line(18, 96, 110, 96, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.5, role="contour"))
    els.append(path("M 22 96 C 22 30 106 30 106 96 Z", fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))

    if mode == "dome_acinus":
        # Polarized hollow-lumen glandular tumoroid + satellite budding acini inside hydrogel dome
        cx_p = 64.0 + ((k % 7) - 3) * 1.8
        cy_p = 67.0 + ((k % 5) - 2) * 1.6
        r_p = 16.5 + (k % 4) * 1.0
        els.append(safe_circle(cx_p, cy_p, r_p, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(safe_circle(cx_p, cy_p, r_p * 0.47, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        # Polarized epithelial cell ring nuclei around lumen
        n_ring = 7 + (k % 3)
        ring = [(cx_p + (r_p - 4.8) * math.cos(ph + i * 2.0 * math.pi / n_ring), cy_p + (r_p - 4.8) * math.sin(ph + i * 2.0 * math.pi / n_ring)) for i in range(n_ring)]
        els.append(dot_cloud_path(ring, 2.5, p["base"], p["stroke"]))
        # Satellite mini-organoids
        els.append(safe_circle(37 + (k % 4) * 1.6, 81 - (k % 3) * 2.2, 6.8, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(safe_circle(37 + (k % 4) * 1.6, 81 - (k % 3) * 2.2, 2.9, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.9))
        els.append(safe_circle(91 - (k % 4) * 1.6, 77 + (k % 3) * 2.2, 6.4, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(safe_circle(91 - (k % 4) * 1.6, 77 + (k % 3) * 2.2, 2.7, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.9))
    elif mode == "immune_coculture":
        # Tumoroid co-cultured with autologous infiltrating TILs & CAFs inside 3D matrix
        cx_p = 64.0 + ((k % 7) - 3) * 1.8
        cy_p = 68.0 + ((k % 5) - 2) * 1.6
        els.append(path(closed_blob(cx_p, cy_p, 16.5 + (k % 3) * 0.8, 15.5, n=12, wobble=0.10, phase=ph),
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(dot_cloud_path([(cx_p - 6, cy_p - 4), (cx_p + 6, cy_p - 2), (cx_p - 1, cy_p + 6)], 3.8, p["base"], p["stroke"]))
        # Swarming autologous T cells engaging tumoroid
        n_t = 5 + (k % 3)
        tpts = [(cx_p + 23.0 * math.cos(ph + i * 2.0 * math.pi / n_t), clamp(cy_p + 19.0 * math.sin(ph + i * 2.0 * math.pi / n_t), 44, 88)) for i in range(n_t)]
        els.append(dot_cloud_path(tpts, 3.3, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(cx_p - 19, cy_p - 4, cx_p - 11, cy_p - 2, sec["stroke"], sw=1.15, head=2.8))
        els.extend(arrow_seg(cx_p + 18, cy_p - 6, cx_p + 10, cy_p - 3, sec["stroke"], sw=1.15, head=2.8))
    else:
        # Functional precision-oncology drug-screening response curve across multiwell PDOs
        for idx, (ox, r_o, alive) in enumerate([(36, 10.5 - (k % 3) * 0.8, True), (64, 8.2 + (k % 3) * 0.7, True), (90, 6.2, False)]):
            oy = 74 + ((k + idx) % 5 - 2) * 1.8
            if alive:
                els.append(safe_circle(ox, oy, r_o, fill=p["tint"], stroke=p["stroke"], sw=1.3))
                els.append(safe_circle(ox, oy, r_o * 0.45, fill=p["base"], stroke="none"))
            else:
                els.append(dashed_circle(ox, oy, r_o + 1.5, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.15, dash="2.5 2"))
        # Escalating drug concentration gradient bar above dome
        els.append(polygon([(28, 30), (100, 20 + (k % 4) * 1.5), (100, 32), (28, 32)], fill=sec["tint"], stroke=sec["stroke"], sw=1.2))
        els.extend(arrow_seg(90 - (k % 3) * 2, 36, 90 - (k % 3) * 2, 60, sec["stroke"], sw=1.2, head=3.2))
    return els


# --- 40. Patient-Derived Xenograft (PDX) & Humanized Mouse Avatar ----------
def arch_pdx_avatar_model(p: Dict[str, str], sec: Dict[str, str], sp: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = sp.get("mode", "subq_pdx")  # subq_pdx, humanized_hcd34, coclinical_passage
    k = int(sp.get("k", 0))
    dy = ((k % 9) - 4) * 1.6
    dx = ((k % 5) - 2) * 1.8

    # Clean minimalist editorial laboratory mouse lateral silhouette
    body_d = (
        f"M 34 {fmt(74 + dy)} C 32 {fmt(50 + dy)} 54 {fmt(42 + dy)} 76 {fmt(48 + dy)} "
        f"C 88 {fmt(51 + dy)} 98 {fmt(58 + dy)} 104 {fmt(66 + dy)} "
        f"C 98 {fmt(75 + dy)} 86 {fmt(78 + dy)} 74 {fmt(78 + dy)} "
        f"L 42 {fmt(78 + dy)} C 36 {fmt(78 + dy)} 34 {fmt(76 + dy)} 34 {fmt(74 + dy)} Z"
    )
    els.append(path(body_d, fill=TISSUE_HEXES[0], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.45, role="contour"))
    # Round mouse ear + eye + curved tail
    els.append(safe_circle(84, 48 + dy, 6.2, fill=TISSUE_HEXES[1], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25))
    els.append(safe_circle(95, 62 + dy, 1.8, fill=PALETTES["lab_graphite"]["stroke"], stroke="none"))
    els.append(path(f"M 34 {fmt(74 + dy)} Q 20 {fmt(76 + dy)} 20 {fmt(60 + dy)} Q 20 {fmt(48 + dy)} 28 {fmt(44 + dy)}",
                    fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    # Feet
    els.append(line(48, 78 + dy, 46, 85 + dy, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))
    els.append(line(74, 78 + dy, 76, 85 + dy, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35))

    if mode == "subq_pdx":
        # Subcutaneous flank engrafted patient tumor nodule + engraftment arrow
        tx = clamp(56 + dx, 46, 68)
        els.append(path(closed_blob(tx, 56 + dy, 11.5, 9.0, n=10, wobble=0.10, phase=k * 0.45),
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(safe_circle(tx, 26, 7.0, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.extend(arrow_seg(tx, 35, tx, 46 + dy, p["stroke"], sw=1.25, head=3.2))
    elif mode == "humanized_hcd34":
        # Humanized CD34+ HSC / PBMC mouse with engrafted tumor + circulating human immune cells
        tx = clamp(56 + dx, 46, 66)
        els.append(safe_circle(tx, 58 + dy, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.3))
        n_h = 4 + (k % 3)
        hpts = [(42 + i * (36.0 / max(1, n_h - 1)), 64 + dy + ((i + k) % 3 - 1) * 4.5) for i in range(n_h)]
        els.append(dot_cloud_path(hpts, 2.5, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(tx + 10, 28, tx + 10, 46 + dy, sec["stroke"], sw=1.2, head=3.2))
        els.append(safe_circle(tx + 10, 23, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15))
    else:
        # Serial PDX passage (P0 -> P1 -> P2) & co-clinical avatar treatment arm comparison
        els.append(safe_circle(58 + dx, 58 + dy, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        # Bottom passage progression nodes P0 -> P1 -> P2
        for idx, px in enumerate((30 + (k % 3) * 2, 64, 98 - (k % 3) * 2)):
            els.append(safe_circle(px, 98, 5.6 + ((idx + k) % 3) * 0.6, fill=p["tint"] if idx < 2 else sec["base"],
                                   stroke=p["stroke"] if idx < 2 else sec["stroke"], sw=1.2))
        els.extend(arrow_seg(40, 98, 56, 98, p["stroke"], sw=1.2, head=3.0))
        els.extend(arrow_seg(72, 98, 88, 98, sec["stroke"], sw=1.2, head=3.0))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "tme_immune_phenotypes": arch_tme_immune_phenotypes,
    "tme_spatial_margin": arch_tme_spatial_margin,
    "tls_follicle_hev": arch_tls_follicle_hev,
    "hev_lymphocyte_homing": arch_hev_lymphocyte_homing,
    "caf_subtype_states": arch_caf_subtype_states,
    "ecm_collagen_remodeling": arch_ecm_collagen_remodeling,
    "tam_m1_m2_polarization": arch_tam_m1_m2_polarization,
    "cd47_sirpa_phagocytosis": arch_cd47_sirpa_phagocytosis,
    "mdsc_suppression": arch_mdsc_suppression,
    "treg_tme_suppression": arch_treg_tme_suppression,
    "hypoxia_necrotic_core": arch_hypoxia_necrotic_core,
    "warburg_metabolic_tme": arch_warburg_metabolic_tme,
    "tumor_angiogenesis_sprout": arch_tumor_angiogenesis_sprout,
    "leaky_pericyte_vessel": arch_leaky_pericyte_vessel,
    "emt_plasticity_switch": arch_emt_plasticity_switch,
    "collective_invasion_mmp": arch_collective_invasion_mmp,
    "intravasation_barrier": arch_intravasation_barrier,
    "extravasation_met_niche": arch_extravasation_met_niche,
    "ctc_platelet_cluster": arch_ctc_platelet_cluster,
    "liquid_biopsy_ctc_capture": arch_liquid_biopsy_ctc_capture,
    "ctdna_fragmentomics": arch_ctdna_fragmentomics,
    "ctdna_methylation_motifs": arch_ctdna_methylation_motifs,
    "tumor_exosome_ev": arch_tumor_exosome_ev,
    "ev_organotropism_niche": arch_ev_organotropism_niche,
    "ferroptosis_lipid_perox": arch_ferroptosis_lipid_perox,
    "cuproptosis_mito_agg": arch_cuproptosis_mito_agg,
    "icd_damps_release": arch_icd_damps_release,
    "clonal_evolution_fishplot": arch_clonal_evolution_fishplot,
    "drug_tolerant_persister": arch_drug_tolerant_persister,
    "synthetic_lethality_parp": arch_synthetic_lethality_parp,
    "ddr_replication_stress": arch_ddr_replication_stress,
    "oncogenic_rtk_module": arch_oncogenic_rtk_module,
    "ras_raf_mek_erk_cascade": arch_ras_raf_mek_erk_cascade,
    "pi3k_akt_mtor_module": arch_pi3k_akt_mtor_module,
    "til_therapy_workflow": arch_til_therapy_workflow,
    "neoantigen_vaccine_priming": arch_neoantigen_vaccine_priming,
    "radiopharma_conjugate": arch_radiopharma_conjugate,
    "adc_bystander_killing": arch_adc_bystander_killing,
    "patient_derived_tumoroid": arch_patient_derived_tumoroid,
    "pdx_avatar_model": arch_pdx_avatar_model,
}


# ===========================================================================
# 1,000-ICON SCIENTIFICALLY CURATED PRECISION ONCOLOGY & TME CATALOG
# (40 Archetypes x 25 Curated Concepts = 1,000 Net-New CC0-1.0 Icons)
# ===========================================================================

def _pack(
    arch: str,
    category: str,
    base_tags: Sequence[str],
    ontology: Sequence[str],
    items: Sequence[Tuple[str, str, str, str, Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, (slug, title, pal, acc, params) in enumerate(items):
        p_copy = dict(params)
        p_copy.setdefault("k", idx)
        p_copy.setdefault("var", idx)
        extra_tags = [w for w in re.split(r"[^a-z0-9]+", slug.lower()) if len(w) >= 3][:4]
        tags = list(dict.fromkeys([*base_tags, *extra_tags]))
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "arch": arch,
            "category": category,
            "palette": pal,
            "accent": acc,
            "tags": tags,
            "ontology": list(ontology),
            "params": p_copy,
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []

    # 1. Immune-Inflamed vs Immune-Excluded vs Immune-Desert TME (25)
    specs.extend(_pack("tme_immune_phenotypes", "cells-immune", ["tme", "immune-phenotype", "oncology", "spatial-immunology"], ["NCIT:C94498", "GO:0002418"], [
        ("tme_immune_inflamed_hot", "Immune-Inflamed (Hot) Tumor Microenvironment", "slate_blue", "sage_teal", {"pheno": "inflamed"}),
        ("tme_inflamed_cd8_cytolytic", "Inflamed TME with Deep CD8+ CTL Infiltration", "terracotta", "sage_teal", {"pheno": "inflamed"}),
        ("tme_inflamed_ifng_signature", "IFN-Gamma High T-Cell-Inflamed Tumor Niche", "slate_blue", "muted_ochre", {"pheno": "inflamed"}),
        ("tme_inflamed_cxcl9_cxcl10", "CXCL9/CXCL10 Chemokine-Recruited Hot TME", "sage_teal", "slate_blue", {"pheno": "inflamed"}),
        ("tme_inflamed_msi_hypermutated", "MSI-High Hypermutated Neoantigen-Rich Hot TME", "dusty_plum", "sage_teal", {"pheno": "inflamed"}),
        ("tme_immune_excluded_stromal", "Immune-Excluded TME with Stromal T-Cell Barrier", "slate_blue", "muted_ochre", {"pheno": "excluded"}),
        ("tme_excluded_tgfb_fibrosis", "TGF-Beta Desmoplastic Ring Blocking CTL Entry", "terracotta", "muted_ochre", {"pheno": "excluded"}),
        ("tme_excluded_collagen_wall", "Peritumoral Collagen Capsule Trapping T Cells", "muted_ochre", "slate_blue", {"pheno": "excluded"}),
        ("tme_excluded_cxcl12_trap", "CAF CXCL12-CXCR4 Stromal T-Cell Sequestration", "dusty_plum", "muted_ochre", {"pheno": "excluded"}),
        ("tme_excluded_ddr1_alignment", "DDR1-Aligned Matrix Enforcing Immune Exclusion", "lab_graphite", "terracotta", {"pheno": "excluded"}),
        ("tme_immune_desert_cold", "Immune-Desert (Cold) Acellular Tumor Core", "lab_graphite", "slate_blue", {"pheno": "desert"}),
        ("tme_desert_wnt_bcat_active", "WNT/Beta-Catenin Active cDC1-Depleted Desert TME", "slate_blue", "lab_graphite", {"pheno": "desert"}),
        ("tme_desert_low_tmb_ignorance", "Low-TMB Immunologically Ignorant Desert Tumor", "dusty_plum", "lab_graphite", {"pheno": "desert"}),
        ("tme_desert_mhc1_loss_b2m", "B2M-Deficient MHC-I Loss Immune-Desert Tumor", "terracotta", "lab_graphite", {"pheno": "desert"}),
        ("tme_desert_pten_loss_cold", "PTEN-Loss PI3K-Driven Immune-Desert Phenotype", "muted_ochre", "lab_graphite", {"pheno": "desert"}),
        ("tme_perivascular_cuff_arrest", "Perivascular T-Cell Cuffing Without Parenchymal Entry", "terracotta", "slate_blue", {"pheno": "perivascular"}),
        ("tme_perivascular_fasl_barrier", "Endothelial FasL Vascular Immune Barrier", "dusty_plum", "terracotta", {"pheno": "perivascular"}),
        ("tme_perivascular_etbr_anergy", "Endothelin-B Receptor Vascular T-Cell Exclusion", "slate_blue", "terracotta", {"pheno": "perivascular"}),
        ("tme_perivascular_icams_low", "Endothelial Anergy with ICAM-1/VCAM-1 Downregulation", "lab_graphite", "sage_teal", {"pheno": "perivascular"}),
        ("tme_perivascular_vegf_shield", "VEGF-Induced Endothelial Barrier Limiting Diapedesis", "muted_ochre", "terracotta", {"pheno": "perivascular"}),
        ("tme_altered_immunosuppressed", "Altered Immunosuppressed TME with Myeloid Dominance", "dusty_plum", "terracotta", {"pheno": "suppressed"}),
        ("tme_suppressed_checkpoint_rich", "PD-L1/TIM-3/LAG-3 Exhausted T-Cell Suppressed TME", "terracotta", "dusty_plum", {"pheno": "suppressed"}),
        ("tme_suppressed_treg_mdsc_ring", "Treg and MDSC Enriched Immunosuppressive Core", "muted_ochre", "dusty_plum", {"pheno": "suppressed"}),
        ("tme_suppressed_adenosine_rich", "Hypoxic Adenosine-Rich Immunosuppressed Niche", "sage_teal", "terracotta", {"pheno": "suppressed"}),
        ("tme_suppressed_cold_to_hot", "Stroma-Targeted Cold-to-Hot TME Reprogramming", "sage_teal", "muted_ochre", {"pheno": "inflamed"}),
    ]))

    # 2. TME Spatial Neighborhood & Invasive Margin (25)
    specs.extend(_pack("tme_spatial_margin", "cells-immune", ["spatial-transcriptomics", "invasive-margin", "tme-architecture", "ecotype"], ["NCIT:C94498", "UBERON:0000479"], [
        ("spatial_invasive_front_margin", "Tumor-Stroma Invasive Margin Spatial Interface", "slate_blue", "sage_teal", {"layout": "margin"}),
        ("spatial_immunoscore_margin", "Invasive-Margin vs Core CD3/CD8 Immunoscore Map", "terracotta", "slate_blue", {"layout": "margin"}),
        ("spatial_pdl1_adaptive_border", "Adaptive IFN-Gamma PD-L1 Expression at Tumor Border", "dusty_plum", "terracotta", {"layout": "margin"}),
        ("spatial_leading_edge_niche", "Leading-Edge EMT and Macrophage Co-Localization", "terracotta", "muted_ochre", {"layout": "margin"}),
        ("spatial_peritumoral_stroma_band", "Peritumoral Fibrotic Stroma and Immune Rim", "muted_ochre", "sage_teal", {"layout": "margin"}),
        ("spatial_tumor_nest_island", "Infiltrative Tumor Island Surrounded by Stroma", "slate_blue", "terracotta", {"layout": "margin"}),
        ("spatial_pushing_vs_infiltrative", "Pushing vs Infiltrative Tumor Growth Border", "lab_graphite", "slate_blue", {"layout": "margin"}),
        ("spatial_necrotic_margin_zone", "Peri-Necrotic Pseudopalisading Spatial Border", "dusty_plum", "lab_graphite", {"layout": "margin"}),
        ("spatial_cellular_neighborhood_knn", "Cellular Neighborhood k-NN Spatial Interaction Graph", "slate_blue", "sage_teal", {"layout": "graph"}),
        ("spatial_delaunay_tme_mesh", "Delaunay Triangulation TME Cell-Cell Contact Mesh", "sage_teal", "terracotta", {"layout": "graph"}),
        ("spatial_ligand_receptor_network", "Spatial Ligand-Receptor Paracrine Communication Graph", "dusty_plum", "sage_teal", {"layout": "graph"}),
        ("spatial_tumor_tcell_proximity", "Tumor-to-CD8+ T-Cell Nearest-Neighbor Proximity", "terracotta", "slate_blue", {"layout": "graph"}),
        ("spatial_caf_tam_cross_talk", "CAF-TAM Spatial Co-Enrichment Micro-Neighborhood", "muted_ochre", "terracotta", {"layout": "graph"}),
        ("spatial_immune_hub_cluster", "Multicellular CXCL13+ Immune Hub Spatial Cluster", "slate_blue", "muted_ochre", {"layout": "graph"}),
        ("spatial_myeloid_niche_graph", "SPP1+ Macrophage Immunosuppressive Spatial Graph", "terracotta", "muted_ochre", {"layout": "graph"}),
        ("spatial_bcell_dc_triad_graph", "B-Cell, cDC1 and Tfh Spatial Triad Network", "sage_teal", "dusty_plum", {"layout": "graph"}),
        ("spatial_ecotype_concentric_ring", "Concentric Tumor Ecotype Zonation Architecture", "slate_blue", "sage_teal", {"layout": "niche_ring"}),
        ("spatial_radial_oxygen_zonation", "Radial Oxygen and Metabolic Zonation Rings", "terracotta", "muted_ochre", {"layout": "niche_ring"}),
        ("spatial_perivascular_stem_niche", "Perivascular Cancer Stem-Cell Spatial Niche", "dusty_plum", "terracotta", {"layout": "niche_ring"}),
        ("spatial_hypoxic_core_rim_map", "Hypoxic Core to Normoxic Rim Transcriptomic Zones", "lab_graphite", "terracotta", {"layout": "niche_ring"}),
        ("spatial_cytokine_diffusion_halo", "Paracrine IFN-Gamma Spatial Diffusion Halo", "sage_teal", "slate_blue", {"layout": "niche_ring"}),
        ("spatial_clone_territory_map", "Subclonal Spatial Territory Segregation Map", "muted_ochre", "slate_blue", {"layout": "niche_ring"}),
        ("spatial_stromal_exclusion_halo", "Fibrotic Stromal Exclusion Concentric Halo", "muted_ochre", "lab_graphite", {"layout": "niche_ring"}),
        ("spatial_multiplex_if_fov", "Multiplex Immunofluorescence TME Field-of-View Map", "dusty_plum", "sage_teal", {"layout": "graph"}),
        ("spatial_subcellular_rna_niche", "High-Resolution Spatial Transcriptomics TME Niche", "slate_blue", "dusty_plum", {"layout": "margin"}),
    ]))

    # 3. Tertiary Lymphoid Structures (TLS) (25)
    specs.extend(_pack("tls_follicle_hev", "cells-immune", ["tls", "tertiary-lymphoid-structure", "b-cell-follicle", "hev"], ["UBERON:0000029", "GO:0002467"], [
        ("tls_mature_germinal_center", "Mature Tertiary Lymphoid Structure with Germinal Center", "slate_blue", "sage_teal", {"stage": "mature_gc"}),
        ("tls_bcell_follicle_fdc_mesh", "TLS B-Cell Follicle with CD21+ FDC Reticulum", "slate_blue", "muted_ochre", {"stage": "mature_gc"}),
        ("tls_tcell_zone_dclamp", "TLS Parafollicular T-Cell Zone with DC-LAMP+ DCs", "sage_teal", "slate_blue", {"stage": "mature_gc"}),
        ("tls_cxcl13_tfh_nucleation", "CXCL13+ Tfh-Nucleated Ectopic Germinal Center", "dusty_plum", "sage_teal", {"stage": "mature_gc"}),
        ("tls_plasma_cell_igg_output", "TLS Class-Switched IgG+ Plasma Cell Differentiation", "slate_blue", "terracotta", {"stage": "mature_gc"}),
        ("tls_icb_responder_signature", "Checkpoint-Responder Mature Intratumoral TLS", "sage_teal", "muted_ochre", {"stage": "mature_gc"}),
        ("tls_aid_somatic_hypermutation", "TLS AID+ Dark-Zone Somatic Hypermutation Center", "dusty_plum", "slate_blue", {"stage": "mature_gc"}),
        ("tls_light_dark_zone_polarity", "TLS Germinal Center Light-Zone / Dark-Zone Polarity", "slate_blue", "dusty_plum", {"stage": "mature_gc"}),
        ("tls_pnad_hev_gateway", "PNAd+ High Endothelial Venule Embedded in TLS", "terracotta", "slate_blue", {"stage": "mature_gc"}),
        ("tls_primary_follicle_stage", "Primary-Follicle Stage TLS (Pre-Germinal Center)", "slate_blue", "sage_teal", {"stage": "primary_follicle"}),
        ("tls_early_lymphoid_aggregate", "Early Unorganized T/B Lymphoid Aggregate", "sage_teal", "lab_graphite", {"stage": "aggregate"}),
        ("tls_peritumoral_margin_niche", "Peritumoral Invasive-Margin Tertiary Lymphoid Structure", "muted_ochre", "slate_blue", {"stage": "mature_gc"}),
        ("tls_intratumoral_core_niche", "Deep Intratumoral Core Tertiary Lymphoid Structure", "terracotta", "sage_teal", {"stage": "mature_gc"}),
        ("tls_ltbr_lta1b2_stromal_org", "LTa1b2-LTbR Fibroblastic Reticular Cell TLS Organizer", "muted_ochre", "dusty_plum", {"stage": "primary_follicle"}),
        ("tls_ccl19_ccl21_frc_network", "CCL19/CCL21-Secreting FRC Conduit Network in TLS", "sage_teal", "muted_ochre", {"stage": "primary_follicle"}),
        ("tls_cd8_stem_like_tcf1_niche", "TLS TCF1+ Stem-Like CD8+ T-Cell Reservoir Niche", "slate_blue", "sage_teal", {"stage": "primary_follicle"}),
        ("tls_treg_infiltrated_suppressed", "FOXP3+ Treg-Infiltrated Immunosuppressed TLS", "dusty_plum", "terracotta", {"stage": "aggregate"}),
        ("tls_breg_il10_inhibitory", "IL-10+ Regulatory B-Cell Enriched Dysfunctional TLS", "lab_graphite", "dusty_plum", {"stage": "aggregate"}),
        ("tls_macrophage_tingible_body", "TLS Germinal-Center Tingible-Body Macrophage", "muted_ochre", "sage_teal", {"stage": "mature_gc"}),
        ("tls_antibody_opsonization_hub", "TLS In-Situ Anti-Tumor Autoantibody Production Hub", "slate_blue", "terracotta", {"stage": "mature_gc"}),
        ("tls_memory_b_clonotype_expand", "TLS Clonal Memory B-Cell Affinity Maturation", "dusty_plum", "muted_ochre", {"stage": "mature_gc"}),
        ("tls_sting_agonist_induced", "STING-Agonist Induced De Novo Intratumoral TLS", "sage_teal", "terracotta", {"stage": "primary_follicle"}),
        ("tls_light_tnfsf14_induced", "LIGHT (TNFSF14) Vascular-Targeted TLS Induction", "terracotta", "muted_ochre", {"stage": "primary_follicle"}),
        ("tls_vaccine_boosted_follicle", "Cancer-Vaccine Boosted Peritumoral TLS Follicle", "slate_blue", "sage_teal", {"stage": "mature_gc"}),
        ("tls_lymphatic_efferent_drain", "TLS Efferent Lymphatic Drainage of Primed T Cells", "sage_teal", "slate_blue", {"stage": "aggregate"}),
    ]))

    # 4. High Endothelial Venules & Lymphocyte Homing (25)
    specs.extend(_pack("hev_lymphocyte_homing", "cells-immune", ["hev", "diapedesis", "lymphocyte-homing", "adhesion-cascade"], ["UBERON:0001972", "GO:0050900"], [
        ("hev_pnad_lselectin_rolling", "HEV PNAd / L-Selectin (CD62L) Lymphocyte Rolling", "terracotta", "slate_blue", {"step": "rolling"}),
        ("hev_meca79_sulfated_glycan", "MECA-79 Sulfated Sialomucin Tethering on HEV", "dusty_plum", "slate_blue", {"step": "rolling"}),
        ("hev_madcam1_a4b7_rolling", "Mucosal MAdCAM-1 / Alpha4-Beta7 T-Cell Rolling", "muted_ochre", "sage_teal", {"step": "rolling"}),
        ("hev_esel_psel_shear_tether", "E-Selectin / P-Selectin Shear-Flow Tethering", "terracotta", "muted_ochre", {"step": "rolling"}),
        ("hev_cd44_hyaluronan_tether", "CD44-Hyaluronan Slow Rolling on Tumor Venule", "slate_blue", "muted_ochre", {"step": "rolling"}),
        ("hev_ccr7_ccl21_inside_out", "HEV CCL21-CCR7 Inside-Out Integrin Activation", "slate_blue", "sage_teal", {"step": "arrest"}),
        ("hev_lfa1_icam1_firm_arrest", "LFA-1 (aLb2) / ICAM-1 Firm Endothelial Arrest", "sage_teal", "slate_blue", {"step": "arrest"}),
        ("hev_vla4_vcam1_firm_adhesion", "VLA-4 (a4b1) / VCAM-1 Tumor-Vessel Adhesion", "dusty_plum", "terracotta", {"step": "arrest"}),
        ("hev_cxcr3_cxcl9_arrest", "CXCR3-CXCL9/10 Effector T-Cell Vascular Arrest", "slate_blue", "terracotta", {"step": "arrest"}),
        ("hev_endothelial_anergy_block", "Tumor-Induced Endothelial ICAM-1/VCAM-1 Loss", "lab_graphite", "terracotta", {"step": "arrest"}),
        ("hev_paracellular_diapedesis", "Paracellular Lymphocyte Diapedesis Through HEV", "terracotta", "sage_teal", {"step": "diapedesis"}),
        ("hev_transcellular_pore_egress", "Transcellular Endothelial-Pore T-Cell Migration", "slate_blue", "sage_teal", {"step": "diapedesis"}),
        ("hev_pecam1_cd99_junction_pass", "PECAM-1 (CD31) & CD99 Junctional Transmigration", "dusty_plum", "sage_teal", {"step": "diapedesis"}),
        ("hev_jam_a_lfa1_squeeze", "JAM-A Guided Lymphocyte Squeeze Across HEV", "muted_ochre", "slate_blue", {"step": "diapedesis"}),
        ("hev_cuboidal_plump_venule", "Plump Cuboidal High Endothelial Venule Wall", "terracotta", "dusty_plum", {"step": "diapedesis"}),
        ("hev_tumor_associated_ta_hev", "Tumor-Associated HEV (TA-HEV) Entry Gateway", "sage_teal", "terracotta", {"step": "diapedesis"}),
        ("hev_anti_vegfr2_hev_induction", "Anti-VEGFR2 + Anti-PD-L1 Induced TA-HEV Formation", "sage_teal", "muted_ochre", {"step": "diapedesis"}),
        ("hev_ccl19_stromal_chemotaxis", "CCL19/CCL21 Chemotactic Egress into TLS T-Zone", "slate_blue", "muted_ochre", {"step": "chemokine_egress"}),
        ("hev_cxcl13_bcell_follicle_homing", "CXCL13-CXCR5 Naive B-Cell Homing via HEV", "dusty_plum", "muted_ochre", {"step": "chemokine_egress"}),
        ("hev_s1pr1_egress_gradient", "Sphingosine-1-Phosphate (S1P) Lymphocyte Egress", "sage_teal", "slate_blue", {"step": "chemokine_egress"}),
        ("hev_pericyte_basement_crawl", "Subendothelial Pericyte-Gap Crawling into Stroma", "muted_ochre", "terracotta", {"step": "chemokine_egress"}),
        ("hev_naive_tcell_entry_route", "Naive T-Cell Entry into Ectopic Tumor TLS", "slate_blue", "sage_teal", {"step": "chemokine_egress"}),
        ("hev_ltbr_maintenance_signal", "Dendritic-Cell LTbR Signaling Maintaining HEV", "dusty_plum", "sage_teal", {"step": "arrest"}),
        ("hev_glycam1_cd34_podocalyxin", "CD34 / Podocalyxin Apical Glycocalyx on HEV", "terracotta", "slate_blue", {"step": "rolling"}),
        ("hev_car_t_homing_enhancement", "Chemokine-Receptor Engineered CAR-T HEV Homing", "sage_teal", "dusty_plum", {"step": "diapedesis"}),
    ]))

    # 5. Cancer-Associated Fibroblast Subtypes (myCAF / iCAF / apCAF) (25)
    specs.extend(_pack("caf_subtype_states", "cells-immune", ["caf", "mycaf", "icaf", "apcaf", "tumor-stroma"], ["CL:0000057", "NCIT:C94498"], [
        ("caf_mycaf_asma_contractile", "Myofibroblastic CAF (myCAF) with Alpha-SMA Fibers", "terracotta", "muted_ochre", {"sub": "mycaf"}),
        ("caf_mycaf_tgfb_smad_driven", "TGF-Beta / SMAD2/3-Driven Contractile myCAF", "terracotta", "slate_blue", {"sub": "mycaf"}),
        ("caf_mycaf_lrrc15_immunosup", "LRRC15+ Immunosuppressive Myofibroblastic myCAF", "dusty_plum", "terracotta", {"sub": "mycaf"}),
        ("caf_mycaf_fap_ecm_remodeler", "FAP+ ECM-Remodeling Peritumoral myCAF", "muted_ochre", "terracotta", {"sub": "mycaf"}),
        ("caf_mycaf_col1a1_desmoplasia", "COL1A1/POSTN-High Desmoplastic PDAC myCAF", "slate_blue", "muted_ochre", {"sub": "mycaf"}),
        ("caf_mycaf_yap_taz_stiff", "YAP/TAZ Mechanosensitive Stiff-Matrix myCAF", "terracotta", "sage_teal", {"sub": "mycaf"}),
        ("caf_mycaf_mmp_track_carver", "MT1-MMP Leading-Track-Carving Invasive myCAF", "lab_graphite", "terracotta", {"sub": "mycaf"}),
        ("caf_icaf_il6_cxcl12_secretor", "Inflammatory CAF (iCAF) Secreting IL-6 & CXCL12", "slate_blue", "terracotta", {"sub": "icaf"}),
        ("caf_icaf_il1_nfkb_jakstat", "IL-1/NF-kB & JAK-STAT3 Induced Secretory iCAF", "dusty_plum", "muted_ochre", {"sub": "icaf"}),
        ("caf_icaf_lif_paracrine_axis", "LIF-Secreting iCAF Driving Tumor Stemness", "sage_teal", "muted_ochre", {"sub": "icaf"}),
        ("caf_icaf_cxcl12_tcell_exclude", "CXCL12-Coated iCAF Mediating T-Cell Exclusion", "slate_blue", "muted_ochre", {"sub": "icaf"}),
        ("caf_icaf_ccl2_monocyte_recruit", "CCL2/CSF1-Secreting iCAF Recruiting TAMs/MDSCs", "muted_ochre", "terracotta", {"sub": "icaf"}),
        ("caf_icaf_complement_c3_c7", "Complement C3/C7-Expressing Inflammatory iCAF", "sage_teal", "slate_blue", {"sub": "icaf"}),
        ("caf_icaf_has1_hyaluronan", "HAS1/HAS2 Hyaluronan-Synthesizing iCAF", "dusty_plum", "sage_teal", {"sub": "icaf"}),
        ("caf_apcaf_mhc2_cd74_present", "Antigen-Presenting CAF (apCAF) with MHC-II/CD74", "sage_teal", "dusty_plum", {"sub": "apcaf"}),
        ("caf_apcaf_treg_induction", "Mesothelial-Derived apCAF Inducing Naive-to-Treg", "dusty_plum", "terracotta", {"sub": "apcaf"}),
        ("caf_apcaf_tcr_decoy_anergy", "Costimulation-Null apCAF Causing CD4+ T-Cell Anergy", "slate_blue", "terracotta", {"sub": "apcaf"}),
        ("caf_apcaf_ifng_induced_mhc2", "IFN-Gamma Induced MHC-II+ Antigen-Presenting CAF", "sage_teal", "muted_ochre", {"sub": "apcaf"}),
        ("caf_apcaf_mesothelin_origin", "Mesothelin+ Mesothelial-to-apCAF Transition", "muted_ochre", "sage_teal", {"sub": "apcaf"}),
        ("caf_vcaf_perivascular_mcad", "Vascular CAF (vCAF) Wrapped Along Tumor Capillary", "terracotta", "sage_teal", {"sub": "vcaf"}),
        ("caf_vcaf_rgs5_notch3_niche", "NOTCH3+/RGS5+ Perivascular-Derived vCAF", "slate_blue", "terracotta", {"sub": "vcaf"}),
        ("caf_vcaf_angpt2_vegfa_sprout", "ANGPT2/VEGFA-Producing Pro-Angiogenic vCAF", "muted_ochre", "terracotta", {"sub": "vcaf"}),
        ("caf_metabolic_reverse_warburg", "Reverse-Warburg Lactate/Alanine-Feeding Metabolic CAF", "sage_teal", "terracotta", {"sub": "icaf"}),
        ("caf_plasticity_mycaf_icaf_shift", "Dynamic myCAF-to-iCAF Phenotypic Plasticity", "dusty_plum", "slate_blue", {"sub": "mycaf"}),
        ("caf_fap_targeted_depletion", "FAP-Targeted Stroma Normalization Therapy", "sage_teal", "slate_blue", {"sub": "vcaf"}),
    ]))

    # 6. CAF-Driven ECM Collagen Alignment & LOX Crosslinking (25)
    specs.extend(_pack("ecm_collagen_remodeling", "animals-anatomy", ["ecm", "collagen", "desmoplasia", "lox", "mechanobiology"], ["GO:0030198", "GO:0030199"], [
        ("ecm_tacs3_radial_highway", "TACS-3 Radially Aligned Collagen Invasion Highway", "muted_ochre", "terracotta", {"mode": "aligned_tacs3"}),
        ("ecm_tacs2_taut_encapsulation", "TACS-2 Taut Parallel Collagen Tumor Boundary", "slate_blue", "muted_ochre", {"mode": "aligned_tacs3"}),
        ("ecm_fibronectin_linear_track", "Linearized Fibronectin-Collagen Migration Track", "sage_teal", "terracotta", {"mode": "aligned_tacs3"}),
        ("ecm_contact_guidance_migrat", "Collagen-Fiber Contact Guidance of Tumor Cells", "terracotta", "slate_blue", {"mode": "aligned_tacs3"}),
        ("ecm_ddr1_fiber_alignment", "DDR1 Ectodomain Mediated Collagen Fiber Alignment", "dusty_plum", "muted_ochre", {"mode": "aligned_tacs3"}),
        ("ecm_tenascin_c_invasion_track", "Tenascin-C Enriched Perivascular Invasion Track", "muted_ochre", "slate_blue", {"mode": "aligned_tacs3"}),
        ("ecm_periostin_metastatic_track", "Periostin-Bundled Collagen Stromal Track", "sage_teal", "muted_ochre", {"mode": "aligned_tacs3"}),
        ("ecm_lox_covalent_crosslink", "Lysyl Oxidase (LOX) Covalent Collagen Crosslinking", "muted_ochre", "terracotta", {"mode": "crosslinked_lox"}),
        ("ecm_loxl2_matrix_stiffening", "LOXL2-Catalyzed Desmoplastic Matrix Stiffening", "terracotta", "muted_ochre", {"mode": "crosslinked_lox"}),
        ("ecm_plod2_hydroxylysine_link", "PLOD2 Hydroxylysine-Aldehyde Stable Collagen Links", "slate_blue", "terracotta", {"mode": "crosslinked_lox"}),
        ("ecm_tg2_transglutaminase_link", "Tissue Transglutaminase (TG2) ECM Crosslinking", "dusty_plum", "muted_ochre", {"mode": "crosslinked_lox"}),
        ("ecm_glycation_age_crosslink", "Non-Enzymatic Glycation AGE Collagen Stiffening", "lab_graphite", "terracotta", {"mode": "crosslinked_lox"}),
        ("ecm_lox_inhibition_softening", "LOX/LOXL2 Inhibition Softening Stiff Tumor ECM", "sage_teal", "slate_blue", {"mode": "crosslinked_lox"}),
        ("ecm_tacs1_curly_normal_mesh", "Normal Relaxed Isotropic Basketweave Collagen (TACS-1)", "sage_teal", "slate_blue", {"mode": "random_basket"}),
        ("ecm_hyaluronan_gel_pressure", "Hyaluronan Hydrogel Mesh Raising Interstitial Pressure", "slate_blue", "dusty_plum", {"mode": "random_basket"}),
        ("ecm_pegph20_hyaluronidase_deg", "Hyaluronidase Degradation Relieving Stromal Pressure", "sage_teal", "terracotta", {"mode": "random_basket"}),
        ("ecm_versican_proteoglycan_net", "Versican-Hyaluronan Immunosuppressive Matrix Net", "dusty_plum", "muted_ochre", {"mode": "random_basket"}),
        ("ecm_laminin332_basement_mesh", "Laminin-332 / Collagen-IV Basement Membrane Mesh", "muted_ochre", "sage_teal", {"mode": "random_basket"}),
        ("ecm_integrin_fak_yap_stiff", "Stiff-ECM Integrin-FAK-RhoA-YAP/TAZ Activation", "terracotta", "slate_blue", {"mode": "mechano_stiff"}),
        ("ecm_piezo1_mechanosensing", "PIEZO1 Mechanosensitive Calcium Channel on Stiff ECM", "slate_blue", "terracotta", {"mode": "mechano_stiff"}),
        ("ecm_focal_adhesion_vinculin", "Vinculin-Talin Focal Adhesion Maturation Under Tension", "muted_ochre", "slate_blue", {"mode": "mechano_stiff"}),
        ("ecm_linc_nuclear_compression", "LINC-Complex Nuclear Deformation by Stiff Stroma", "dusty_plum", "terracotta", {"mode": "mechano_stiff"}),
        ("ecm_tgfb_latent_ltbp_pull", "Integrin alpha-v/beta-6 Pulling Latent TGF-Beta from ECM", "terracotta", "sage_teal", {"mode": "mechano_stiff"}),
        ("ecm_drug_penetration_barrier", "Dense Desmoplastic Stroma Blocking Drug Diffusion", "lab_graphite", "muted_ochre", {"mode": "crosslinked_lox"}),
        ("ecm_mmp14_proteolytic_tunnel", "MT1-MMP Microtrack Tunneling in Dense Collagen", "terracotta", "lab_graphite", {"mode": "aligned_tacs3"}),
    ]))

    # 7. Tumor-Associated Macrophages (M1 vs M2 Polarization) (25)
    specs.extend(_pack("tam_m1_m2_polarization", "cells-immune", ["tam", "macrophage", "m1-m2", "myeloid-plasticity"], ["CL:0000235", "GO:0042116"], [
        ("tam_m1_antitumor_proinflam", "M1 Pro-Inflammatory Anti-Tumor Macrophage", "sage_teal", "slate_blue", {"pol": "m1_pro"}),
        ("tam_m1_ifng_lps_inos_burst", "IFN-Gamma Driven iNOS/NO Cytotoxic M1 Macrophage", "slate_blue", "terracotta", {"pol": "m1_pro"}),
        ("tam_m1_il12_cxcl9_th1_prime", "IL-12 & CXCL9-Secreting Th1-Recruiting M1 TAM", "sage_teal", "muted_ochre", {"pol": "m1_pro"}),
        ("tam_m1_cd80_cd86_mhc2_apc", "CD80/CD86/MHC-II High Antigen-Presenting M1 TAM", "slate_blue", "sage_teal", {"pol": "m1_pro"}),
        ("tam_m1_tnfa_ros_tumoricidal", "TNF-Alpha & ROS-Burst Tumoricidal M1 Macrophage", "terracotta", "muted_ochre", {"pol": "m1_pro"}),
        ("tam_m1_tlr7_8_agonist_act", "TLR7/8 Agonist-Activated M1-Polarized Macrophage", "dusty_plum", "sage_teal", {"pol": "m1_pro"}),
        ("tam_m1_cd40_agonist_licens", "CD40-Agonist Licensed Anti-Tumor M1 Macrophage", "sage_teal", "terracotta", {"pol": "m1_pro"}),
        ("tam_m2_protumor_trophic", "M2 Pro-Tumor Immunosuppressive Macrophage (TAM)", "terracotta", "muted_ochre", {"pol": "m2_trophic"}),
        ("tam_m2_cd163_cd206_scavenger", "CD163+/CD206+ Scavenger-Receptor M2-Like TAM", "dusty_plum", "terracotta", {"pol": "m2_trophic"}),
        ("tam_m2_arg1_il10_tgfb_sup", "Arg1/IL-10/TGF-Beta Secreting M2-Like TAM", "muted_ochre", "terracotta", {"pol": "m2_trophic"}),
        ("tam_m2_vegfa_tie2_angiogen", "TIE2+/VEGF-A Pro-Angiogenic Perivascular TAM", "terracotta", "slate_blue", {"pol": "m2_trophic"}),
        ("tam_m2_spp1_osteopontin_tam", "SPP1+ Fibrotic & Angiogenic Prognostic-Poor TAM", "muted_ochre", "dusty_plum", {"pol": "m2_trophic"}),
        ("tam_m2_trem2_lipid_associated", "TREM2+ Lipid-Associated Immunosuppressive TAM", "dusty_plum", "muted_ochre", {"pol": "m2_trophic"}),
        ("tam_m2_marco_scavenger_tam", "MARCO+ Scavenger-Receptor Immunosuppressive TAM", "lab_graphite", "terracotta", {"pol": "m2_trophic"}),
        ("tam_m2_pdl1_vista_checkpoint", "PD-L1+/VISTA+ Checkpoint-Expressing TAM", "terracotta", "dusty_plum", {"pol": "m2_trophic"}),
        ("tam_m2_lactate_hif1a_polar", "Tumor-Lactate & HIF-1a Driven M2 Polarization", "muted_ochre", "lab_graphite", {"pol": "m2_trophic"}),
        ("tam_m2_to_m1_reprogramming", "M2-to-M1 Macrophage Reprogramming Axis", "sage_teal", "terracotta", {"pol": "switch"}),
        ("tam_csf1r_blockade_switch", "CSF1R-Inhibitor Mediated TAM Reprogramming", "slate_blue", "terracotta", {"pol": "switch"}),
        ("tam_pi3kgamma_inhib_switch", "PI3K-Gamma Inhibition Switching M2 to M1 TAM", "sage_teal", "muted_ochre", {"pol": "switch"}),
        ("tam_hdac_class2a_repolar", "Class-IIa HDAC Inhibition M1 TAM Repolarization", "dusty_plum", "sage_teal", {"pol": "switch"}),
        ("tam_trem2_blockade_remodel", "Anti-TREM2 Remodeling of Myeloid TME Compartment", "sage_teal", "dusty_plum", {"pol": "switch"}),
        ("tam_ccl2_ccr2_monocyte_block", "CCL2-CCR2 Blockade Curbing Monocyte TAM Influx", "slate_blue", "muted_ochre", {"pol": "switch"}),
        ("tam_mer_tyro3_axl_efferocyt", "MERTK/AXL Efferocytosis Driving M2 Tolerance", "muted_ochre", "slate_blue", {"pol": "switch"}),
        ("tam_c1q_complement_tam_state", "C1q+ Complement-Expressing Tissue-Resident TAM", "slate_blue", "dusty_plum", {"pol": "m2_trophic"}),
        ("tam_car_macrophage_m1_lock", "CAR-Macrophage Locked in Pro-Inflammatory M1 State", "sage_teal", "slate_blue", {"pol": "m1_pro"}),
    ]))

    # 8. Macrophage Phagocytosis vs CD47-SIRPα Checkpoint (25)
    specs.extend(_pack("cd47_sirpa_phagocytosis", "receptors-membranes", ["cd47", "sirpa", "phagocytosis", "innate-checkpoint", "adcp"], ["GO:0006909", "NCIT:C17607"], [
        ("cd47_sirpa_dont_eat_me_axis", "CD47-SIRPalpha 'Don't Eat Me' Innate Checkpoint", "slate_blue", "terracotta", {"state": "blocked"}),
        ("cd47_sirpa_itim_shp1_shp2", "SIRPalpha ITIM Phosphorylation Recruiting SHP-1/SHP-2", "dusty_plum", "terracotta", {"state": "blocked"}),
        ("cd47_myosin2a_cup_inhibit", "SHP-1 Dephosphorylation of Myosin-IIA Halting Phagocytosis", "terracotta", "lab_graphite", {"state": "blocked"}),
        ("cd47_myc_transcriptional_up", "MYC-Driven Tumor CD47 Overexpression Immune Evasion", "slate_blue", "muted_ochre", {"state": "blocked"}),
        ("cd47_qpctl_pyroglutamate_mod", "QPCTL Pyroglutamate Modification Stabilizing CD47", "muted_ochre", "terracotta", {"state": "blocked"}),
        ("cd24_siglec10_dont_eat_me", "CD24-Siglec-10 Alternative 'Don't Eat Me' Axis", "dusty_plum", "slate_blue", {"state": "blocked"}),
        ("mhc1_lilrb1_dont_eat_me", "Beta2M/MHC-I to LILRB1 Macrophage Inhibitory Axis", "lab_graphite", "dusty_plum", {"state": "blocked"}),
        ("stc1_calreticulin_trap_block", "Stanniocalcin-1 (STC1) Trapping Calreticulin Intracellularly", "muted_ochre", "lab_graphite", {"state": "blocked"}),
        ("anti_cd47_mab_blockade", "Anti-CD47 Monoclonal Antibody Disrupting SIRPalpha", "sage_teal", "terracotta", {"state": "antibody_blockade"}),
        ("sirpa_fc_decoy_trap_block", "High-Affinity SIRPalpha-Fc Decoy Fusion Trap", "slate_blue", "sage_teal", {"state": "antibody_blockade"}),
        ("anti_sirpa_rbc_sparing_mab", "RBC-Sparing Anti-SIRPalpha Checkpoint Blockade", "sage_teal", "slate_blue", {"state": "antibody_blockade"}),
        ("bispecific_cd47_taa_select", "Tumor-Selective TAA x CD47 Bispecific Antibody", "dusty_plum", "sage_teal", {"state": "antibody_blockade"}),
        ("qpctl_small_mol_inhibitor", "Small-Molecule QPCTL Inhibitor Blocking CD47 Binding", "muted_ochre", "sage_teal", {"state": "antibody_blockade"}),
        ("anti_cd47_ritux_synergy", "Anti-CD47 + Anti-CD20 Fc-Synergistic ADCP Blockade", "slate_blue", "muted_ochre", {"state": "antibody_blockade"}),
        ("anti_cd24_siglec10_block", "Anti-CD24 / Siglec-10 Innate Checkpoint Blockade", "dusty_plum", "muted_ochre", {"state": "antibody_blockade"}),
        ("anti_lilrb1_lilrb2_blockade", "Anti-LILRB1/LILRB2 Innate Myeloid Re-Activation", "sage_teal", "dusty_plum", {"state": "antibody_blockade"}),
        ("macrophage_adcp_engulfment", "Antibody-Dependent Cellular Phagocytosis (ADCP) Cup", "sage_teal", "terracotta", {"state": "engulfment"}),
        ("eat_me_calreticulin_lrp1", "Ecto-Calreticulin / LRP1 (CD91) 'Eat-Me' Engulfment", "muted_ochre", "sage_teal", {"state": "engulfment"}),
        ("slamf7_mac1_phagocytosis", "SLAMF7-Mac-1 Pro-Phagocytic Synapse Signaling", "slate_blue", "sage_teal", {"state": "engulfment"}),
        ("fcgr1_fcgr2a_adcp_opsonize", "Fc-Gamma-RI/RIIA Opsonized Tumor Cell Engulfment", "sage_teal", "slate_blue", {"state": "engulfment"}),
        ("phagosome_cross_priming_cd8", "Post-Phagocytic Tumor Antigen Cross-Presentation", "dusty_plum", "sage_teal", {"state": "engulfment"}),
        ("trogocytosis_membrane_nib", "Macrophage Antibody-Mediated Tumor Trogocytosis", "terracotta", "sage_teal", {"state": "engulfment"}),
        ("ps_tim4_efferocytosis_cup", "Phosphatidylserine / TIM-4 Apoptotic Engulfment", "muted_ochre", "slate_blue", {"state": "engulfment"}),
        ("car_m_phagocytic_synapse", "CAR-Macrophage Engineered Target Engulfment", "slate_blue", "terracotta", {"state": "engulfment"}),
        ("cd47_blockade_cgas_sting", "CD47 Blockade Triggering Macrophage cGAS-STING", "sage_teal", "muted_ochre", {"state": "antibody_blockade"}),
    ]))

    # 9. Myeloid-Derived Suppressor Cells (MDSC) Suppression (25)
    specs.extend(_pack("mdsc_suppression", "cells-immune", ["mdsc", "myeloid-suppression", "ros", "arginase1"], ["CL:0000766", "GO:0002683"], [
        ("mdsc_pmn_ros_peroxynitrite", "PMN-MDSC (G-MDSC) ROS & Peroxynitrite T-Cell Suppression", "muted_ochre", "slate_blue", {"subtype": "pmn"}),
        ("mdsc_pmn_tcr_tyr_nitration", "PMN-MDSC Nitration of CD8+ TCR-CD8 Complex", "terracotta", "slate_blue", {"subtype": "pmn"}),
        ("mdsc_pmn_lox1_er_stress", "LOX-1+ ER-Stress Driven Human PMN-MDSC", "muted_ochre", "terracotta", {"subtype": "pmn"}),
        ("mdsc_pmn_fatp2_pge2_synth", "FATP2+ Arachidonic Acid / PGE2-Producing PMN-MDSC", "dusty_plum", "slate_blue", {"subtype": "pmn"}),
        ("mdsc_pmn_cxcr2_recruitment", "CXCL1/CXCL8-CXCR2 Recruited Intratumoral PMN-MDSC", "slate_blue", "muted_ochre", {"subtype": "pmn"}),
        ("mdsc_pmn_net_shield_tumor", "PMN-MDSC Extracellular Trap Shielding Tumor Cells", "terracotta", "sage_teal", {"subtype": "pmn"}),
        ("mdsc_pmn_ferroptosis_pge2", "Spontaneous PMN-MDSC Ferroptosis Releasing PGE2", "muted_ochre", "dusty_plum", {"subtype": "pmn"}),
        ("mdsc_pmn_cd84_cd15_marker", "CD15+/CD66b+/LOX-1+ Granulocytic MDSC Phenotype", "lab_graphite", "slate_blue", {"subtype": "pmn"}),
        ("mdsc_pmn_adam17_cd62l_shed", "MDSC ADAM17 Cleaving Naive T-Cell L-Selectin (CD62L)", "dusty_plum", "terracotta", {"subtype": "pmn"}),
        ("mdsc_pmn_cystine_sequester", "MDSC Cystine Sequestration Starving Effector T Cells", "sage_teal", "terracotta", {"subtype": "pmn"}),
        ("mdsc_pmn_s100a8_s100a9_loop", "S100A8/S100A9-RAGE Autocrine MDSC Expansion Loop", "terracotta", "muted_ochre", {"subtype": "pmn"}),
        ("mdsc_pmn_g_csf_emergency_myel", "Tumor G-CSF Driven Emergency Myelopoiesis PMN-MDSC", "muted_ochre", "sage_teal", {"subtype": "pmn"}),
        ("mdsc_mono_arg1_inos_axis", "Monocytic M-MDSC Arg1 & iNOS L-Arginine Depletion", "dusty_plum", "slate_blue", {"subtype": "mono"}),
        ("mdsc_mono_cd3zeta_loss", "Arginine Starvation Downregulating T-Cell CD3-Zeta", "terracotta", "slate_blue", {"subtype": "mono"}),
        ("mdsc_mono_no_stat5_inhibit", "M-MDSC Nitric Oxide Inhibiting IL-2R JAK3/STAT5", "slate_blue", "terracotta", {"subtype": "mono"}),
        ("mdsc_mono_pdl1_hif1a_up", "Hypoxic HIF-1a Upregulation of PD-L1 on M-MDSC", "dusty_plum", "terracotta", {"subtype": "mono"}),
        ("mdsc_mono_tgfb_treg_expand", "M-MDSC TGF-Beta/IL-10 Induction of Tumor Tregs", "muted_ochre", "sage_teal", {"subtype": "mono"}),
        ("mdsc_mono_ido1_trp_deplete", "IDO1-Expressing M-MDSC Depleting Tryptophan", "sage_teal", "dusty_plum", {"subtype": "mono"}),
        ("mdsc_mono_cd14_hladr_low", "CD14+/HLA-DR-low Human Monocytic M-MDSC", "lab_graphite", "dusty_plum", {"subtype": "mono"}),
        ("mdsc_mono_nk_nkg2d_suppress", "M-MDSC Membrane TGF-Beta Suppressing NK NKG2D", "terracotta", "sage_teal", {"subtype": "mono"}),
        ("mdsc_mono_tam_differentiation", "Hypoxia-Driven M-MDSC Differentiation into M2 TAM", "muted_ochre", "slate_blue", {"subtype": "mono"}),
        ("mdsc_stat3_cebpb_program", "STAT3 / C/EBP-Beta Master MDSC Transcriptional Program", "slate_blue", "dusty_plum", {"subtype": "mono"}),
        ("mdsc_cxcr2_inhibitor_block", "CXCR1/2 Inhibition Blocking PMN-MDSC Recruitment", "sage_teal", "slate_blue", {"subtype": "pmn"}),
        ("mdsc_atra_differentiation", "ATRA-Driven MDSC Differentiation into Mature DCs", "sage_teal", "muted_ochre", {"subtype": "mono"}),
        ("mdsc_pde5_arg1_reversal", "PDE5/Arginase Inhibition Reversing MDSC Suppression", "slate_blue", "sage_teal", {"subtype": "mono"}),
    ]))

    # 10. Regulatory T Cells (Treg) Suppression in TME (25)
    specs.extend(_pack("treg_tme_suppression", "cells-immune", ["treg", "foxp3", "adenosine", "immunosuppression"], ["CL:0000815", "GO:0045066"], [
        ("treg_cd39_cd73_adenosine", "Treg CD39/CD73 Ectonucleotidase Adenosine Axis", "dusty_plum", "slate_blue", {"mech": "adenosine"}),
        ("treg_a2ar_camp_teff_brake", "Extracellular Adenosine Engaging T-Cell A2AR-cAMP Brake", "terracotta", "slate_blue", {"mech": "adenosine"}),
        ("treg_cd39_atp_hydrolysis", "CD39 Hydrolysis of Pro-Inflammatory eATP to AMP", "muted_ochre", "sage_teal", {"mech": "adenosine"}),
        ("treg_cd73_amp_to_ado", "CD73 Conversion of AMP to Immunosuppressive Adenosine", "sage_teal", "dusty_plum", {"mech": "adenosine"}),
        ("treg_anti_cd73_a2ar_block", "Anti-CD73 / A2AR Antagonist Rescuing Effector T Cells", "sage_teal", "slate_blue", {"mech": "adenosine"}),
        ("treg_cd25_il2_cytokine_sink", "High-Affinity CD25+ Treg IL-2 Cytokine Sink", "slate_blue", "sage_teal", {"mech": "il2_sink"}),
        ("treg_il2_deprivation_apopt", "Treg-Driven IL-2 Deprivation Triggering Teff Bim Apoptosis", "dusty_plum", "terracotta", {"mech": "il2_sink"}),
        ("treg_anti_cd25_adcc_deplete", "Fc-Optimized Anti-CD25 Selective Intratumoral Treg Depletion", "sage_teal", "terracotta", {"mech": "il2_sink"}),
        ("treg_il2_mutein_teff_bias", "CD122-Biased IL-2 Mutein Bypassing Treg CD25 Sink", "slate_blue", "muted_ochre", {"mech": "il2_sink"}),
        ("treg_stat5_foxp3_stabilize", "IL-2/STAT5 Maintenance of Intratumoral FOXP3+ Tregs", "dusty_plum", "slate_blue", {"mech": "il2_sink"}),
        ("treg_ctla4_transendocytosis", "Treg CTLA-4 Trans-Endocytosis Stripping APC CD80/CD86", "terracotta", "slate_blue", {"mech": "ctla4_strip"}),
        ("treg_ctla4_ido_reverse_sig", "Treg CTLA-4 Engaging DC CD80/86 to Induce IDO1", "dusty_plum", "muted_ochre", {"mech": "ctla4_strip"}),
        ("treg_lag3_mhc2_dc_brake", "Treg LAG-3 Binding MHC-II Suppressing DC Maturation", "slate_blue", "terracotta", {"mech": "ctla4_strip"}),
        ("treg_tigit_cd155_il10_dc", "Treg TIGIT-CD155 Ligation Inducing Tolerogenic IL-10+ DC", "muted_ochre", "dusty_plum", {"mech": "ctla4_strip"}),
        ("treg_fc_ctla4_depletion", "Anti-CTLA-4 Fc-Mediated Intratumoral Treg Depletion", "sage_teal", "terracotta", {"mech": "ctla4_strip"}),
        ("treg_tgfb_garp_latent_act", "Treg GARP-Anchored Membrane TGF-Beta Activation", "terracotta", "muted_ochre", {"mech": "tgfb_il10"}),
        ("treg_il10_il35_cytokine_sup", "Treg IL-10 & IL-35 Driven CD8+ T-Cell Exhaustion", "dusty_plum", "slate_blue", {"mech": "tgfb_il10"}),
        ("treg_granzyme_perforin_kill", "Treg Granzyme-B/Perforin Direct Cytolysis of Teff/NK", "terracotta", "dusty_plum", {"mech": "tgfb_il10"}),
        ("treg_ccr8_intratumoral_mark", "CCR8+ Highly Suppressive Intratumoral Effector Treg", "slate_blue", "terracotta", {"mech": "tgfb_il10"}),
        ("treg_ccr4_ccl22_recruitment", "TAM CCL22-CCR4 Recruitment of Tregs into Tumor Bed", "muted_ochre", "terracotta", {"mech": "tgfb_il10"}),
        ("treg_lactate_mct1_metab_fit", "MCT1 Lactate Uptake Sustaining Treg Fitness in Acidic TME", "sage_teal", "muted_ochre", {"mech": "adenosine"}),
        ("treg_cd36_lipid_oxid_survive", "CD36 Fatty-Acid Oxidation Preserving Intratumoral Tregs", "muted_ochre", "slate_blue", {"mech": "il2_sink"}),
        ("treg_nrp1_semaphorin4a_stab", "Neuropilin-1 (NRP1)-Sema4a Stabilizing TME Treg Identity", "dusty_plum", "sage_teal", {"mech": "ctla4_strip"}),
        ("treg_fragility_ifng_reprog", "Induced Treg Fragility Switching to IFN-Gamma Production", "sage_teal", "muted_ochre", {"mech": "tgfb_il10"}),
        ("treg_anti_ccr8_selective_dep", "Anti-CCR8 Selective Intratumoral Treg Depletion", "sage_teal", "slate_blue", {"mech": "ctla4_strip"}),
    ]))

    # 11. Hypoxia Gradient, HIF-1α & Necrotic Core (25)
    specs.extend(_pack("hypoxia_necrotic_core", "clinical-medical", ["hypoxia", "hif1a", "necrotic-core", "oxygen-gradient"], ["GO:0001666", "NCIT:C3890"], [
        ("hypoxia_spheroid_necrotic_core", "Tumor Spheroid Normoxic Rim, Hypoxic Shell & Necrotic Core", "slate_blue", "muted_ochre", {"view": "spheroid"}),
        ("hypoxia_palisading_necrosis", "Glioblastoma Pseudopalisading Hypoxic Necrotic Core", "dusty_plum", "terracotta", {"view": "spheroid"}),
        ("hypoxia_coagulative_core_debris", "Central Coagulative Tumor Necrosis & Pyknotic Debris", "lab_graphite", "terracotta", {"view": "spheroid"}),
        ("hypoxia_pimonidazole_zone", "Hypoxic Adduct-Positive Perinecrotic Tumor Shell", "terracotta", "muted_ochre", {"view": "spheroid"}),
        ("hypoxia_ca9_acidosis_shell", "Carbonic Anhydrase IX (CAIX) Hypoxic Rim Expression", "sage_teal", "muted_ochre", {"view": "spheroid"}),
        ("hypoxia_radioresistance_core", "Hypoxic Oxygen-Enhancement Radioresistance Zone", "slate_blue", "terracotta", {"view": "spheroid"}),
        ("hypoxia_evofosfamide_prodrug", "Hypoxia-Activated Prodrug Targeting Anoxic Core", "dusty_plum", "sage_teal", {"view": "spheroid"}),
        ("hypoxia_quiescent_g0_shell", "Hypoxia-Induced Slow-Cycling Quiescent Tumor Zone", "lab_graphite", "slate_blue", {"view": "spheroid"}),
        ("hypoxia_hif1a_nuclear_hre", "HIF-1alpha/HIF-1beta Dimer Activating HRE Genes", "slate_blue", "terracotta", {"view": "hif_axis"}),
        ("hypoxia_hif2a_epas1_ccrcc", "HIF-2alpha (EPAS1) Stabilization in VHL-Loss Renal Cancer", "terracotta", "muted_ochre", {"view": "hif_axis"}),
        ("hypoxia_phd_vhl_escape", "O2-Dependent PHD2/VHL Ubiquitination Escape", "dusty_plum", "terracotta", {"view": "hif_axis"}),
        ("hypoxia_hif2a_allosteric_inhib", "Allosteric HIF-2alpha PAS-B Dimerization Inhibitor", "sage_teal", "terracotta", {"view": "hif_axis"}),
        ("hypoxia_hif1a_vegfa_transact", "HIF-1alpha Transcriptional Activation of VEGFA & GLUT1", "muted_ochre", "terracotta", {"view": "hif_axis"}),
        ("hypoxia_hif1a_pdl1_hre_bind", "HIF-1alpha Direct Binding to PD-L1 Promoter HRE", "terracotta", "dusty_plum", {"view": "hif_axis"}),
        ("hypoxia_hif1a_pdk1_mito_shut", "HIF-1alpha PDK1 Induction Suppressing Mitochondrial OXPHOS", "slate_blue", "muted_ochre", {"view": "hif_axis"}),
        ("hypoxia_hif1a_bnip3_mitophagy", "HIF-1alpha BNIP3/NIX-Mediated Hypoxic Mitophagy", "sage_teal", "slate_blue", {"view": "hif_axis"}),
        ("hypoxia_krogh_cylinder_cord", "Krogh Diffusion-Limited Perivascular Tumor Cord", "terracotta", "muted_ochre", {"view": "vessel_cord"}),
        ("hypoxia_acute_cycling_perfus", "Acute Cycling Hypoxia from Intermittent Vessel Collapse", "slate_blue", "terracotta", {"view": "vessel_cord"}),
        ("hypoxia_chronic_diffusion_lim", "Chronic Diffusion-Limited Hypoxia (>150 um from Vessel)", "lab_graphite", "muted_ochre", {"view": "vessel_cord"}),
        ("hypoxia_o2_gradient_tcell_dys", "Perivascular O2 Decay Causing T-Cell Mitochondrial Dysfunction", "dusty_plum", "terracotta", {"view": "vessel_cord"}),
        ("hypoxia_atp_release_necrosis", "Necrotic-Core Passive DAMP & Potassium Release", "terracotta", "lab_graphite", {"view": "spheroid"}),
        ("hypoxia_potassium_tcell_stun", "Necrotic High Extracellular K+ Suppressing T-Cell Akt", "muted_ochre", "terracotta", {"view": "vessel_cord"}),
        ("hypoxia_upr_perk_ire1_stress", "Hypoxia-Induced ER Unfolded Protein Response (PERK/IRE1)", "dusty_plum", "muted_ochre", {"view": "hif_axis"}),
        ("hypoxia_epigenetic_tet_inhibit", "Hypoxia Inhibition of O2-Dependent TET/KDM Demethylases", "slate_blue", "dusty_plum", {"view": "hif_axis"}),
        ("hypoxia_reoxygenation_ros", "Intermittent Reoxygenation ROS & Genomic Instability", "terracotta", "slate_blue", {"view": "vessel_cord"}),
    ]))

    # 12. Warburg Lactate Shuttle & Acidic Metabolic TME (25)
    specs.extend(_pack("warburg_metabolic_tme", "signaling-arrows", ["warburg", "lactate-shuttle", "tumor-metabolism", "acidosis"], ["GO:0006096", "NCIT:C94498"], [
        ("metab_warburg_mct4_lactate", "Warburg Glycolysis & MCT4 Lactate/H+ Acidification", "slate_blue", "terracotta", {"axis": "lactate_shuttle"}),
        ("metab_lactate_teff_suppression", "Extracellular Lactic Acidosis Blunting CD8+ T-Cell IFN-g", "terracotta", "slate_blue", {"axis": "lactate_shuttle"}),
        ("metab_reverse_warburg_caf_feed", "Reverse-Warburg CAF Lactate Export Feeding Tumor MCT1", "muted_ochre", "terracotta", {"axis": "lactate_shuttle"}),
        ("metab_ldha_pyruvate_lactate", "LDHA-Driven Pyruvate-to-Lactate Flux & NAD+ Regeneration", "dusty_plum", "terracotta", {"axis": "lactate_shuttle"}),
        ("metab_caix_nhe1_ph_gradient", "CAIX/NHE1 Proton Extrusion Maintaining Alkaline pHi / Acidic pHe", "sage_teal", "terracotta", {"axis": "lactate_shuttle"}),
        ("metab_lactylation_histone_kla", "Lactate-Driven Histone Lysine Lactylation (Kla) in TAMs", "muted_ochre", "dusty_plum", {"axis": "lactate_shuttle"}),
        ("metab_mct1_mct4_symbiosis", "Hypoxic-to-Normoxic Tumor MCT4/MCT1 Metabolic Symbiosis", "slate_blue", "muted_ochre", {"axis": "lactate_shuttle"}),
        ("metab_acidic_tme_nk_inhibit", "Acidic TME pH 6.4 Suppressing NK Cell Perforin/Granzyme", "terracotta", "sage_teal", {"axis": "lactate_shuttle"}),
        ("metab_mct1_inhibitor_block", "MCT1/MCT4 Dual Blockade Trapping Intracellular Lactate", "sage_teal", "slate_blue", {"axis": "lactate_shuttle"}),
        ("metab_glucose_competition_tme", "Tumor vs T-Cell Glucose Competition via GLUT1", "terracotta", "sage_teal", {"axis": "glucose_compete"}),
        ("metab_glut1_upregulation_sink", "MYC/PI3K-Driven GLUT1 Glucose Sink Starving TILs", "slate_blue", "muted_ochre", {"axis": "glucose_compete"}),
        ("metab_glutamine_addiction_gls", "Tumor Glutamine Addiction (ASCT2/GLS1) & T-Cell Exhaustion", "dusty_plum", "sage_teal", {"axis": "glucose_compete"}),
        ("metab_methionine_slc43a2_sink", "Tumor SLC43A2 Methionine Sink Disrupting T-Cell H3K79me2", "muted_ochre", "slate_blue", {"axis": "glucose_compete"}),
        ("metab_arginine_depletion_tme", "Extracellular L-Arginine Depletion Halting T-Cell Proliferation", "terracotta", "dusty_plum", {"axis": "glucose_compete"}),
        ("metab_serine_glycine_phgdh", "PHGDH De Novo Serine/One-Carbon Biosynthesis in Tumors", "sage_teal", "slate_blue", {"axis": "glucose_compete"}),
        ("metab_lipid_scavenging_cd36", "CD36 Oxidized-Lipid Uptake Driving CD8+ T-Cell Dysfunction", "muted_ochre", "terracotta", {"axis": "glucose_compete"}),
        ("metab_cholesterol_ester_acat1", "Cholesterol Microdomain Remodeling & ACAT1 Inhibition", "slate_blue", "sage_teal", {"axis": "glucose_compete"}),
        ("metab_ido1_tdo2_kynurenine", "IDO1/TDO2 Tryptophan-to-Kynurenine Immunosuppressive Axis", "dusty_plum", "terracotta", {"axis": "ido_kynurenine"}),
        ("metab_kynurenine_ahr_treg", "Kynurenine Activation of AhR Driving Treg & PD-1 Expression", "terracotta", "dusty_plum", {"axis": "ido_kynurenine"}),
        ("metab_il4i1_indole_ahr_axis", "IL4I1 Phenylalanine/Tryptophan Indole-AhR Immune Evasion", "muted_ochre", "dusty_plum", {"axis": "ido_kynurenine"}),
        ("metab_2hg_idh_oncometabolite", "Mutant IDH1/2 Oncometabolite D-2-HG Suppressing T Cells", "slate_blue", "terracotta", {"axis": "ido_kynurenine"}),
        ("metab_fumarate_fh_loss_tme", "FH-Deficient Fumarate Accumulation Impairing CD8+ Zap70", "terracotta", "muted_ochre", {"axis": "ido_kynurenine"}),
        ("metab_succinate_sdh_hif_axis", "SDH-Loss Succinate Accumulation Stabilizing HIF-1alpha", "sage_teal", "terracotta", {"axis": "ido_kynurenine"}),
        ("metab_itaconate_acod1_myeloid", "ACOD1/Itaconate Myeloid Metabolic Checkpoint", "dusty_plum", "sage_teal", {"axis": "ido_kynurenine"}),
        ("metab_pgc1a_mito_biogenesis", "PGC-1alpha Rescue of Exhausted TIL Mitochondrial Fitness", "sage_teal", "muted_ochre", {"axis": "glucose_compete"}),
    ]))

    # 13. Sprouting Tumor Angiogenesis (Tip/Stalk VEGF & Dll4-Notch) (25)
    specs.extend(_pack("tumor_angiogenesis_sprout", "animals-anatomy", ["angiogenesis", "vegf", "tip-cell", "dll4-notch"], ["GO:0001525", "NCIT:C19328"], [
        ("angio_vegfa_vegfr2_tip_sprout", "VEGF-A Gradient Guiding Endothelial Tip-Cell Filopodia", "terracotta", "muted_ochre", {"mode": "tip_sprout"}),
        ("angio_hypoxic_tumor_vegf_pull", "Hypoxic Tumor VEGF Secretion Driving Vascular Sprout", "terracotta", "slate_blue", {"mode": "tip_sprout"}),
        ("angio_nrp1_vegfr2_coreceptor", "Neuropilin-1 / VEGFR2 Tip-Cell Guidance Complex", "dusty_plum", "terracotta", {"mode": "tip_sprout"}),
        ("angio_angpt2_tie2_destabilize", "ANGPT2-TIE2 Vessel Destabilization Initiating Sprouting", "muted_ochre", "terracotta", {"mode": "tip_sprout"}),
        ("angio_mmp_ecm_sprout_tunnel", "MT1-MMP Basement-Membrane Digestion Ahead of Tip Cell", "terracotta", "sage_teal", {"mode": "tip_sprout"}),
        ("angio_plgf_vegfr1_myeloid", "PlGF / VEGFR1 Recruitment of Pro-Angiogenic Myeloid Cells", "slate_blue", "terracotta", {"mode": "tip_sprout"}),
        ("angio_fgf2_evasive_resistance", "FGF2-Driven Evasive Angiogenesis Post-VEGF Blockade", "dusty_plum", "muted_ochre", {"mode": "tip_sprout"}),
        ("angio_pfkfb3_glycolytic_tip", "PFKFB3 Glycolytic Lamellipodia Fueling Tip-Cell Migration", "sage_teal", "terracotta", {"mode": "tip_sprout"}),
        ("angio_dll4_notch1_tip_stalk", "Dll4-Notch1 Lateral Inhibition Specifying Tip vs Stalk", "terracotta", "slate_blue", {"mode": "dll4_notch"}),
        ("angio_jagged1_pro_sprouting", "Jagged1 Antagonizing Dll4-Notch1 to Boost Sprout Density", "muted_ochre", "slate_blue", {"mode": "dll4_notch"}),
        ("angio_dll4_blockade_nonprod", "Anti-Dll4 Non-Productive Hyper-Sprouting Vessel Collapse", "dusty_plum", "terracotta", {"mode": "dll4_notch"}),
        ("angio_stalk_cell_lumen_prolif", "Notch1-Active Stalk Cell Proliferation & Lumenogenesis", "slate_blue", "sage_teal", {"mode": "dll4_notch"}),
        ("angio_bmp9_alk1_stalk_stab", "BMP9/ALK1-SMAD1/5 Stalk-Cell Maturation Signal", "sage_teal", "slate_blue", {"mode": "dll4_notch"}),
        ("angio_efnb2_ephb4_arterio_ven", "EphrinB2 / EphB4 Sprouting Endothelial Guidance", "dusty_plum", "sage_teal", {"mode": "dll4_notch"}),
        ("angio_vegfr3_lymphangiogenesis", "VEGF-C / VEGFR3 Peritumoral Lymphangiogenic Sprout", "sage_teal", "muted_ochre", {"mode": "tip_sprout"}),
        ("angio_anastomosis_vessel_loop", "Tip-Cell Fusion & Macrophage-Chaperoned Anastomosis Loop", "terracotta", "sage_teal", {"mode": "vascular_loop"}),
        ("angio_intussusceptive_split", "Intussusceptive Pillar-Splitting Tumor Angiogenesis", "slate_blue", "terracotta", {"mode": "vascular_loop"}),
        ("angio_vessel_cooption_niche", "Non-Angiogenic Tumor Vessel Co-Option Along Host Capillaries", "dusty_plum", "terracotta", {"mode": "vascular_loop"}),
        ("angio_vasculogenic_mimicry", "Tumor-Cell Vasculogenic Mimicry Pseudo-Lumen Channels", "muted_ochre", "terracotta", {"mode": "vascular_loop"}),
        ("angio_epc_bone_marrow_vasc", "Endothelial Progenitor Cell Recruitment into Neovessels", "sage_teal", "slate_blue", {"mode": "vascular_loop"}),
        ("angio_anti_vegf_sprout_prune", "Anti-VEGF Neutralization Pruning Immature Tumor Sprouts", "slate_blue", "sage_teal", {"mode": "tip_sprout"}),
        ("angio_vegfr_tki_multikinase", "VEGFR2/FGFR/PDGFR Multikinase Angiogenesis Blockade", "sage_teal", "dusty_plum", {"mode": "dll4_notch"}),
        ("angio_angpt2_vegfa_bispecific", "Dual Ang-2 / VEGF-A Bispecific Vascular Stabilization", "dusty_plum", "sage_teal", {"mode": "vascular_loop"}),
        ("angio_switch_avascular_to_vasc", "Angiogenic Switch Transitioning Dormant Microtumor", "terracotta", "muted_ochre", {"mode": "vascular_loop"}),
        ("angio_slit_robo_guidance_sprout", "Slit2-Robo4 Endothelial Vascular Stability Guidance", "slate_blue", "muted_ochre", {"mode": "dll4_notch"}),
    ]))

    # 14. Leaky Tumor Vasculature & Pericyte Detachment (25)
    specs.extend(_pack("leaky_pericyte_vessel", "animals-anatomy", ["tumor-vasculature", "pericytes", "vessel-normalization", "epr-effect"], ["UBERON:0001982", "CL:0000669"], [
        ("vasc_leaky_fenestrated_tumor", "Leaky Fenestrated Tumor Capillary with Detached Pericytes", "terracotta", "muted_ochre", {"state": "leaky"}),
        ("vasc_pericyte_pdgfb_detach", "Disrupted PDGF-B/PDGFR-Beta Pericyte Detachment", "terracotta", "slate_blue", {"state": "leaky"}),
        ("vasc_ve_cadherin_junction_gap", "VEGF-Src Phosphorylated VE-Cadherin Inter-Endothelial Gaps", "dusty_plum", "terracotta", {"state": "leaky"}),
        ("vasc_high_ifp_plasma_leak", "Plasma Extravasation Driving High Interstitial Fluid Pressure", "terracotta", "dusty_plum", {"state": "leaky"}),
        ("vasc_epr_nanoparticle_leak", "Enhanced Permeability & Retention (EPR) Nanocarrier Leak", "slate_blue", "terracotta", {"state": "leaky"}),
        ("vasc_fragmented_basement_mem", "Fragmented Loose Endothelial Basement Membrane", "muted_ochre", "terracotta", {"state": "leaky"}),
        ("vasc_tortuous_chaotic_lumen", "Tortuous Dilated Tumor Sinusoid with Sluggish Flow", "terracotta", "lab_graphite", {"state": "leaky"}),
        ("vasc_angpt2_pericyte_dropout", "ANGPT2-Induced Pericyte Dropout & Hemorrhagic Leak", "dusty_plum", "muted_ochre", {"state": "leaky"}),
        ("vasc_metastatic_entry_portal", "Pericyte-Poor Leaky Vessel Facilitating Intravasation", "slate_blue", "muted_ochre", {"state": "leaky"}),
        ("vasc_vessel_normalization_win", "Anti-VEGF Vessel Normalization Restoring Pericyte Coverage", "sage_teal", "slate_blue", {"state": "normalized"}),
        ("vasc_norm_oxygen_perfusion", "Normalized Tumor Vessel Restoring Perfusion & Oxygenation", "slate_blue", "sage_teal", {"state": "normalized"}),
        ("vasc_norm_drug_delivery_boost", "Vessel Normalization Improving Chemotherapy Penetration", "sage_teal", "muted_ochre", {"state": "normalized"}),
        ("vasc_norm_til_infiltration", "Normalized Endothelium Restoring CD8+ T-Cell Trafficking", "sage_teal", "dusty_plum", {"state": "normalized"}),
        ("vasc_angpt1_tie2_pericyte_hug", "ANGPT1-TIE2 Tight Pericyte Apposition & Tight Junctions", "slate_blue", "muted_ochre", {"state": "normalized"}),
        ("vasc_pdgfb_pericyte_recruit", "PDGF-B Guided Pericyte Maturation Around Tumor Vessel", "muted_ochre", "sage_teal", {"state": "normalized"}),
        ("vasc_ifp_drop_edema_relief", "Normalization Lowering Tumor Interstitial Pressure & Edema", "dusty_plum", "sage_teal", {"state": "normalized"}),
        ("vasc_norm_icb_combo_synergy", "Anti-Angiogenic Normalization + Checkpoint Blockade Synergy", "sage_teal", "terracotta", {"state": "normalized"}),
        ("vasc_microthrombus_fibrin_plug", "Tumor-Associated Microthrombus & Fibrin Occlusion", "terracotta", "muted_ochre", {"state": "thrombosis"}),
        ("vasc_tissue_factor_coag_plug", "Tumor Tissue-Factor (F3) Driven Intravascular Clotting", "dusty_plum", "terracotta", {"state": "thrombosis"}),
        ("vasc_net_platelet_occlusion", "NET-Platelet Microvascular Occlusion Causing Necrosis", "slate_blue", "terracotta", {"state": "thrombosis"}),
        ("vasc_solid_stress_collapse", "Desmoplastic Solid-Stress Mechanical Vessel Compression", "lab_graphite", "terracotta", {"state": "thrombosis"}),
        ("vasc_pericyte_to_caf_trans", "Detached Pericyte-to-Myofibroblast (CAF) Transition", "muted_ochre", "dusty_plum", {"state": "leaky"}),
        ("vasc_bbb_btb_brain_met_leak", "Blood-Tumor Barrier (BTB) Heterogeneous Permeability", "dusty_plum", "slate_blue", {"state": "leaky"}),
        ("vasc_rgs5_immature_pericyte", "RGS5+ Immature Abnormal Tumor Pericyte Phenotype", "muted_ochre", "slate_blue", {"state": "leaky"}),
        ("vasc_laminar_shear_remodel", "Restored Laminar Shear Stress Stabilizing Endothelium", "sage_teal", "slate_blue", {"state": "normalized"}),
    ]))

    # 15. Epithelial-to-Mesenchymal Transition (EMT / Partial-EMT / MET) (25)
    specs.extend(_pack("emt_plasticity_switch", "cells-immune", ["emt", "partial-emt", "met", "cellular-plasticity"], ["GO:0001837", "NCIT:C132302"], [
        ("emt_classic_ecad_to_ncad", "Epithelial-to-Mesenchymal Transition (E-Cad to N-Cad Switch)", "slate_blue", "terracotta", {"stage": "emt_continuum"}),
        ("emt_tgfb_smad_snai1_driver", "TGF-Beta/SMAD Induction of SNAI1/SNAI2 EMT Program", "terracotta", "muted_ochre", {"stage": "emt_continuum"}),
        ("emt_zeb1_mir200_feedback", "ZEB1 / miR-200 Bistable EMT Plasticity Toggle", "dusty_plum", "terracotta", {"stage": "emt_continuum"}),
        ("emt_twist1_vimentin_spindle", "TWIST1-Driven Vimentin Cytoskeletal Spindle Remodeling", "slate_blue", "dusty_plum", {"stage": "emt_continuum"}),
        ("emt_apical_basal_to_front_rear", "Loss of Apical-Basal to Front-Rear Migratory Polarity", "sage_teal", "terracotta", {"stage": "emt_continuum"}),
        ("emt_tight_junction_dissolve", "Claudin/Occludin/ZO-1 Tight-Junction Dissolution", "muted_ochre", "terracotta", {"stage": "emt_continuum"}),
        ("emt_pdl1_immune_evasion", "ZEB1-Driven EMT Upregulation of Tumor PD-L1", "terracotta", "dusty_plum", {"stage": "emt_continuum"}),
        ("emt_csc_cd44high_cd24low", "EMT Acquisition of CD44-high/CD24-low Stem-Like State", "dusty_plum", "muted_ochre", {"stage": "emt_continuum"}),
        ("emt_drug_resistance_axl", "AXL/EMT-Driven Targeted-Therapy Cross-Resistance", "lab_graphite", "terracotta", {"stage": "emt_continuum"}),
        ("emt_partial_hybrid_em_state", "Hybrid Partial-EMT (E/M) Metastatic-Competent State", "slate_blue", "muted_ochre", {"stage": "partial_emt"}),
        ("emt_partial_collective_lead", "Partial-EMT Hybrid Cells Driving Collective Invasion", "terracotta", "sage_teal", {"stage": "partial_emt"}),
        ("emt_partial_ovols_grhl2_gate", "GRHL2/OVOL2 Stabilizing Hybrid Partial-EMT Window", "sage_teal", "muted_ochre", {"stage": "partial_emt"}),
        ("emt_partial_ctc_cluster_fit", "Partial-EMT Hybrid CTCs with Peak Anoikis Resistance", "dusty_plum", "sage_teal", {"stage": "partial_emt"}),
        ("emt_partial_plasticity_stem", "Maximal Stemness & Tumor-Initiation in Hybrid E/M", "muted_ochre", "slate_blue", {"stage": "partial_emt"}),
        ("emt_partial_krt14_basal_edge", "KRT14+ Basal-Like Hybrid EMT Invasive Front", "terracotta", "slate_blue", {"stage": "partial_emt"}),
        ("emt_partial_notch_jagged_lock", "Notch-Jagged Signaling Locking Hybrid E/M Clusters", "dusty_plum", "terracotta", {"stage": "partial_emt"}),
        ("emt_met_distal_colonization", "Mesenchymal-to-Epithelial Transition (MET) Colonization", "sage_teal", "slate_blue", {"stage": "met_revert"}),
        ("emt_met_ecadherin_reexpress", "E-Cadherin Re-Expression Forming Distal Macrometastasis", "slate_blue", "sage_teal", {"stage": "met_revert"}),
        ("emt_met_prrx1_loss_outgrowth", "PRRX1 Downregulation Permitting MET Metastatic Growth", "dusty_plum", "sage_teal", {"stage": "met_revert"}),
        ("emt_met_mir200_reepithelial", "miR-200 Family Driving Re-Epithelialization in Niche", "sage_teal", "muted_ochre", {"stage": "met_revert"}),
        ("emt_met_glandular_lumen_form", "Re-Polarized Glandular Acinus Formation Post-MET", "slate_blue", "muted_ochre", {"stage": "met_revert"}),
        ("emt_lineage_plasticity_ne", "Adenocarcinoma-to-Neuroendocrine Lineage Plasticity", "dusty_plum", "lab_graphite", {"stage": "emt_continuum"}),
        ("emt_anoikis_resistance_trkb", "TrkB/Integrin-Switch Anoikis Resistance Post-Detachment", "terracotta", "sage_teal", {"stage": "partial_emt"}),
        ("emt_epigenetic_prc2_bivalent", "PRC2 Bivalent Chromatin Poising Rapid E-M Switching", "muted_ochre", "dusty_plum", {"stage": "partial_emt"}),
        ("emt_netrin1_blockade_revert", "Anti-Netrin-1 Reversing EMT & Restoring Chemosensitivity", "sage_teal", "terracotta", {"stage": "met_revert"}),
    ]))

    # 16. Collective Invasion Strands, Invadopodia & MMP Breach (25)
    specs.extend(_pack("collective_invasion_mmp", "cells-immune", ["collective-invasion", "invadopodia", "mmp", "basement-membrane"], ["GO:0030335", "GO:0071437"], [
        ("inv_collective_strand_leader", "Collective Invasion Strand with Polarized Leader Cell", "slate_blue", "terracotta", {"mode": "strand"}),
        ("inv_krt14_p63_leader_cell", "KRT14+/p63+ Basal Leader Cell Pulling Follower Cohort", "terracotta", "muted_ochre", {"mode": "strand"}),
        ("inv_caf_led_collective_track", "CAF-Led Collective Carcinoma Invasion Cohort", "muted_ochre", "terracotta", {"mode": "strand"}),
        ("inv_ecad_pcad_cohesive_cord", "P-Cadherin / E-Cadherin Mechanically Coupled Invasion Cord", "slate_blue", "sage_teal", {"mode": "strand"}),
        ("inv_mmp2_mmp9_front_cleavage", "MMP-2/MMP-9 Proteolytic Breach of Basement Membrane", "terracotta", "dusty_plum", {"mode": "strand"}),
        ("inv_unjamming_solid_to_fluid", "Epithelial Unjamming Transition to Collective Fluid Flow", "dusty_plum", "slate_blue", {"mode": "strand"}),
        ("inv_perineural_sheath_track", "Collective Perineural Invasion Along Nerve Sheath", "sage_teal", "terracotta", {"mode": "strand"}),
        ("inv_lymphovascular_cord_entry", "Collective Tumor Cord Invading Lymphatic Channel", "slate_blue", "muted_ochre", {"mode": "strand"}),
        ("inv_amoeboid_vs_mesenchymal", "Protease-Driven Mesenchymal Collective Strand Invasion", "muted_ochre", "slate_blue", {"mode": "strand"}),
        ("inv_invadopodia_cortactin_act", "Cortactin/TKS5 Actin-Rich Invadopodia Breaching BM", "terracotta", "muted_ochre", {"mode": "invadopodia"}),
        ("inv_mt1mmp_mmp14_tip_cleave", "MT1-MMP (MMP14) Focused Pericellular Matrix Cleavage", "dusty_plum", "terracotta", {"mode": "invadopodia"}),
        ("inv_src_arp23_protrusion", "Src-N-WASP-Arp2/3 Branched Actin Invadopodia Core", "slate_blue", "terracotta", {"mode": "invadopodia"}),
        ("inv_nhe1_acidic_tip_protease", "Invadopodia-Tip NHE1 Acidification Activating Cathepsins", "muted_ochre", "terracotta", {"mode": "invadopodia"}),
        ("inv_bm_collagen4_laminin_cut", "Collagen-IV & Laminin Basement-Membrane Perforation", "lab_graphite", "terracotta", {"mode": "invadopodia"}),
        ("inv_mechanical_bm_expansion", "Actomyosin Force Expanding Proteolytic BM Perforations", "terracotta", "sage_teal", {"mode": "invadopodia"}),
        ("inv_timp_mmp_imbalance", "MMP/TIMP Stoichiometric Imbalance Driving Invasion", "sage_teal", "terracotta", {"mode": "invadopodia"}),
        ("inv_exosome_mt1mmp_delivery", "Invadopodia Exosome Secretion Delivering MT1-MMP", "dusty_plum", "muted_ochre", {"mode": "invadopodia"}),
        ("inv_tumor_budding_front", "High-Grade Tumor Budding Clusters at Invasive Front", "terracotta", "slate_blue", {"mode": "budding"}),
        ("inv_single_cell_amoeboid_sq", "RhoA-ROCK Amoeboid Blebbing Squeeze Through ECM Pores", "dusty_plum", "slate_blue", {"mode": "budding"}),
        ("inv_detached_micro_clusters", "Detached 2-4 Cell Tumor Buds Entering Peritumoral Stroma", "slate_blue", "terracotta", {"mode": "budding"}),
        ("inv_nuclear_lamin_a_squeeze", "Nuclear Lamin-A/C Deformation Squeezing Through Tight Pores", "muted_ochre", "dusty_plum", {"mode": "budding"}),
        ("inv_cathepsin_b_l_macrophage", "TAM-Derived Cathepsin-B/S Assisting Invasive Front", "sage_teal", "terracotta", {"mode": "budding"}),
        ("inv_heparanase_syndecan_cut", "Heparanase Cleavage of Basement-Membrane HSPGs", "muted_ochre", "slate_blue", {"mode": "invadopodia"}),
        ("inv_urokinase_upa_plasmin", "uPA/uPAR-Plasminogen Cascade Activating Pro-MMPs", "slate_blue", "dusty_plum", {"mode": "strand"}),
        ("inv_mmp_inhibitor_bm_intact", "Selective MT1-MMP Inhibition Preserving Basement Membrane", "sage_teal", "slate_blue", {"mode": "budding"}),
    ]))

    # 17. Intravasation Across Endothelial Barrier (25)
    specs.extend(_pack("intravasation_barrier", "cells-immune", ["intravasation", "tmem", "metastatic-cascade", "endothelium"], ["GO:0001654", "NCIT:C19151"], [
        ("intra_tmem_doorway_triad", "TMEM Doorway (Tumor + Perivascular Macrophage + Endothelium)", "slate_blue", "sage_teal", {"mode": "tmem_doorway"}),
        ("intra_tmem_vegfa_transient_open", "TMEM Macrophage VEGF-A Transient Junction Opening", "terracotta", "sage_teal", {"mode": "tmem_doorway"}),
        ("intra_mena_inv_tmem_entry", "Mena-INV Overexpressing Tumor Cell Intravasation", "dusty_plum", "sage_teal", {"mode": "tmem_doorway"}),
        ("intra_tie2_macrophage_guide", "TIE2+ Perivascular Macrophage Guiding Tumor Entry", "slate_blue", "muted_ochre", {"mode": "tmem_doorway"}),
        ("intra_csf1_egf_paracrine_loop", "Tumor CSF-1 / Macrophage EGF Co-Migration to Vessel", "muted_ochre", "sage_teal", {"mode": "tmem_doorway"}),
        ("intra_rebastinib_tie2_block", "TIE2-Kinase Inhibition Closing TMEM Intravasation Doorway", "sage_teal", "terracotta", {"mode": "tmem_doorway"}),
        ("intra_chemo_induced_tmem_up", "Chemotherapy-Induced TMEM Doorway Density Surge", "terracotta", "dusty_plum", {"mode": "tmem_doorway"}),
        ("intra_notch1_endothelial_open", "Tumor-Endothelial Notch1 Activation Opening Junctions", "dusty_plum", "terracotta", {"mode": "tmem_doorway"}),
        ("intra_paracellular_ec_squeeze", "Paracellular Tumor Squeeze Between Endothelial Cells", "slate_blue", "terracotta", {"mode": "paracellular"}),
        ("intra_ve_cadherin_disrupt", "Tumor-Secreted Angptl4 Disrupting VE-Cadherin Wall", "terracotta", "muted_ochre", {"mode": "paracellular"}),
        ("intra_12s_hete_lymph_entry", "12(S)-HETE Lipoxygenase Opening Lymphatic Endothelium", "sage_teal", "muted_ochre", {"mode": "paracellular"}),
        ("intra_passive_leaky_shedding", "Passive Tumor Shedding Through Fragile Leaky Neovessels", "muted_ochre", "terracotta", {"mode": "paracellular"}),
        ("intra_collective_cluster_entry", "Intact Multi-Cell Cluster Intravasating Wide Sinusoid", "dusty_plum", "slate_blue", {"mode": "paracellular"}),
        ("intra_tgfb_endothelial_retract", "TGF-Beta Mediated Endothelial Retraction for Entry", "slate_blue", "dusty_plum", {"mode": "paracellular"}),
        ("intra_shear_stress_detachment", "Intraluminal Blood-Flow Shear Detaching Intravasated CTC", "terracotta", "slate_blue", {"mode": "paracellular"}),
        ("intra_lymphatic_vegfc_portal", "Peritumoral Lymphatic Capillary Intravasation Portal", "sage_teal", "slate_blue", {"mode": "paracellular"}),
        ("intra_transcellular_pore_cross", "Transcellular Endothelial-Body Tumor Intravasation", "slate_blue", "sage_teal", {"mode": "transcellular"}),
        ("intra_calcium_mlck_ec_pore", "Endothelial Ca2+/MLCK Contraction Opening Entry Pore", "muted_ochre", "slate_blue", {"mode": "transcellular"}),
        ("intra_dr6_necroptosis_ec_gate", "APP-DR6 Induced Endothelial Necroptosis Entry Gate", "terracotta", "lab_graphite", {"mode": "transcellular"}),
        ("intra_pericyte_gap_vulnerability", "Pericyte-Depleted Vessel Segment Permitting Intravasation", "dusty_plum", "muted_ochre", {"mode": "transcellular"}),
        ("intra_hypoxia_hif_intravasate", "Hypoxia-Induced L1CAM & Angptl4 Promoting Intravasation", "lab_graphite", "terracotta", {"mode": "tmem_doorway"}),
        ("intra_circadian_rest_shedding", "Circadian Rest-Phase Surge in CTC Intravasation", "dusty_plum", "sage_teal", {"mode": "paracellular"}),
        ("intra_mmp1_par1_vascular_breach", "MMP-1 / Endothelial PAR-1 Activation Driving Vascular Entry", "terracotta", "sage_teal", {"mode": "paracellular"}),
        ("intra_endothelial_cxcl12_pull", "Perivascular CXCL12 Chemotaxis Guiding Intravasation", "slate_blue", "muted_ochre", {"mode": "tmem_doorway"}),
        ("intra_vessel_norm_entry_block", "Vessel Normalization Blocking Tumor Intravasation", "sage_teal", "slate_blue", {"mode": "transcellular"}),
    ]))

    # 18. Extravasation & Metastatic Niche Colonization (25)
    specs.extend(_pack("extravasation_met_niche", "cells-immune", ["extravasation", "metastatic-niche", "colonization", "micrometastasis"], ["NCIT:C19151", "GO:0001654"], [
        ("extra_capillary_size_arrest", "Physical Size-Restriction Arrest in Narrow Capillary Bed", "slate_blue", "sage_teal", {"stage": "arrest"}),
        ("extra_esel_slex_vascular_adher", "E-Selectin / Sialyl-Lewis-X CTC Endothelial Adhesion", "terracotta", "slate_blue", {"stage": "arrest"}),
        ("extra_integrin_b1_vcam1_lock", "Tumor Integrin-Beta1 / VCAM-1 Firm Capillary Arrest", "dusty_plum", "sage_teal", {"stage": "arrest"}),
        ("extra_platelet_pselectin_dock", "Platelet-Bridged P-Selectin CTC Arrest on Vessel Wall", "muted_ochre", "slate_blue", {"stage": "arrest"}),
        ("extra_neutrophil_net_trapping", "Intravascular Neutrophil Extracellular Trap Capturing CTC", "terracotta", "muted_ochre", {"stage": "arrest"}),
        ("extra_l1cam_perivascular_dock", "L1CAM-Mediated Capillary Arrest in Brain Vasculature", "dusty_plum", "terracotta", {"stage": "arrest"}),
        ("extra_cd44_hyaluronan_bone_dock", "CD44/E-Selectin Arrest in Bone-Marrow Sinusoids", "muted_ochre", "terracotta", {"stage": "arrest"}),
        ("extra_hepatic_sinusoid_arrest", "Hepatic Sinusoid Arrest & Kupffer-Cell Encounter", "terracotta", "sage_teal", {"stage": "arrest"}),
        ("extra_paracellular_transmig", "Paracellular Tumor Extravasation Across Capillary Wall", "slate_blue", "terracotta", {"stage": "extravasate"}),
        ("extra_atp_p2y2_ec_opening", "Platelet-Derived ATP Engaging Endothelial P2Y2 to Open Wall", "muted_ochre", "slate_blue", {"stage": "extravasate"}),
        ("extra_ccl2_macrophage_assist", "Metastasis-Associated Macrophage (MAM) Assisting Extravasation", "sage_teal", "terracotta", {"stage": "extravasate"}),
        ("extra_angptl4_lung_extravas", "ANGPTL4 Disrupting Lung Capillary Tight Junctions", "slate_blue", "muted_ochre", {"stage": "extravasate"}),
        ("extra_bbb_cathepsin_s_breach", "Cathepsin-S Cleaving JAM-B for Brain BBB Extravasation", "dusty_plum", "terracotta", {"stage": "extravasate"}),
        ("extra_cox2_ereg_mmp1_extravas", "COX2/EREG/MMP1 Pulmonary Extravasation Triad", "terracotta", "dusty_plum", {"stage": "extravasate"}),
        ("extra_invadopodia_endothel_pierce", "Tumor Invadopodia Piercing Subendothelial Basement Membrane", "muted_ochre", "dusty_plum", {"stage": "extravasate"}),
        ("extra_metastatic_seeding_colony", "Extravasated Disseminated Tumor Cell Seeding Micrometastasis", "slate_blue", "sage_teal", {"stage": "micromet"}),
        ("extra_perivascular_cooption_grow", "Perivascular Vessel Co-Option & YAP-Driven Outgrowth", "terracotta", "slate_blue", {"stage": "micromet"}),
        ("extra_bone_osteolytic_cycle", "Bone Metastatic Niche PTHrP-RANKL Osteolytic Vicious Cycle", "muted_ochre", "terracotta", {"stage": "micromet"}),
        ("extra_brain_astrocyte_gap_junc", "Brain Metastasis Astrocyte Cx43 Gap-Junction cGAMP Shield", "dusty_plum", "sage_teal", {"stage": "micromet"}),
        ("extra_liver_stellate_fibrosis", "Hepatic Stellate Cell Activation Supporting Liver Metastasis", "terracotta", "muted_ochre", {"stage": "micromet"}),
        ("extra_lung_alveolar_met_niche", "Pulmonary Alveolar Macrophage & Periostin Metastatic Niche", "slate_blue", "muted_ochre", {"stage": "micromet"}),
        ("extra_lymph_node_subcapsular", "Sentinel Lymph-Node Subcapsular Sinus Colonization", "sage_teal", "dusty_plum", {"stage": "micromet"}),
        ("extra_dormant_dtc_awakening", "Inflammation/NET-Driven Awakening of Dormant DTCs", "dusty_plum", "terracotta", {"stage": "micromet"}),
        ("extra_l1cam_regeneration_outgrow", "L1CAM-Mediated Perivascular Spreading & Macrometastasis", "slate_blue", "terracotta", {"stage": "micromet"}),
        ("extra_immune_clearance_nk_met", "NK-Cell Surveillance Eliminating Disseminated Micro-Seeds", "sage_teal", "slate_blue", {"stage": "arrest"}),
    ]))

    # 19. Circulating Tumor Cell (CTC) Clusters with Platelets & Neutrophils (25)
    specs.extend(_pack("ctc_platelet_cluster", "cells-immune", ["ctc", "ctc-cluster", "platelets", "liquid-biopsy"], ["NCIT:C132301", "CL:0000233"], [
        ("ctc_platelet_cloaked_cluster", "Platelet-Cloaked Circulating Tumor Cell (CTC) Cluster", "slate_blue", "muted_ochre", {"kind": "platelet_shield"}),
        ("ctc_platelet_nk_mhci_shield", "Platelet MHC-I Transfer Shielding CTCs from NK Lysis", "terracotta", "muted_ochre", {"kind": "platelet_shield"}),
        ("ctc_platelet_fibrin_shear_armor", "Platelet-Fibrin Micro-Thrombus Shield Against Fluid Shear", "dusty_plum", "muted_ochre", {"kind": "platelet_shield"}),
        ("ctc_platelet_tgfb_emt_priming", "Platelet-Derived TGF-Beta Sustaining CTC EMT in Blood", "slate_blue", "terracotta", {"kind": "platelet_shield"}),
        ("ctc_platelet_podoplanin_clec2", "Tumor Podoplanin / Platelet CLEC-2 Aggregation Cloak", "sage_teal", "muted_ochre", {"kind": "platelet_shield"}),
        ("ctc_platelet_gp6_galectin3", "Platelet GPVI Binding Tumor Galectin-3 in Circulation", "muted_ochre", "terracotta", {"kind": "platelet_shield"}),
        ("ctc_platelet_gitrl_nk_inhibit", "Platelet-Derived GITRL Suppressing NK-Cell Cytotoxicity", "dusty_plum", "terracotta", {"kind": "platelet_shield"}),
        ("ctc_antiplatelet_aspirin_expose", "Antiplatelet Disruption Exposing CTCs to NK Surveillance", "sage_teal", "slate_blue", {"kind": "platelet_shield"}),
        ("ctc_platelet_cd97_lpa_release", "Platelet Lysophosphatidic Acid (LPA) Promoting CTC Survival", "slate_blue", "dusty_plum", {"kind": "platelet_shield"}),
        ("ctc_neutrophil_escort_cluster", "Heterotypic CTC-Neutrophil Escort Cluster in Circulation", "slate_blue", "sage_teal", {"kind": "ctc_neutrophil"}),
        ("ctc_neutrophil_vcam1_tether", "VCAM-1 Mediated CTC-Neutrophil Cell-Cycle Acceleration", "terracotta", "sage_teal", {"kind": "ctc_neutrophil"}),
        ("ctc_neutrophil_il1b_il6_drive", "Companion Neutrophil IL-1b/IL-6 Driving CTC Proliferation", "dusty_plum", "muted_ochre", {"kind": "ctc_neutrophil"}),
        ("ctc_neutrophil_ros_nk_shield", "Neutrophil Escort Blunting Intravascular NK Attack", "muted_ochre", "sage_teal", {"kind": "ctc_neutrophil"}),
        ("ctc_caf_heterotypic_cluster", "Heterotypic CTC-CAF Cluster Carrying Its Own Stroma", "terracotta", "muted_ochre", {"kind": "ctc_neutrophil"}),
        ("ctc_macrophage_hybrid_fusion", "Circulating Tumor-Macrophage Hybrid Fusion Cell", "dusty_plum", "sage_teal", {"kind": "ctc_neutrophil"}),
        ("ctc_homotypic_plakoglobin", "Homotypic Plakoglobin-Linked Multi-Cell CTC Cluster", "slate_blue", "terracotta", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_hypomethyl_stem", "CTC-Cluster OCT4/SOX2/NANOG Hypomethylated Stem State", "dusty_plum", "slate_blue", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_single_file_capil", "Deformable CTC Cluster Unfolding Single-File in Capillary", "sage_teal", "slate_blue", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_na_k_atpase_dissoc", "Na+/K+-ATPase Inhibition Dissociating CTC Clusters", "sage_teal", "terracotta", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_cd44_homophilic", "CD44-CD44 Homophilic Aggregation of Breast CTC Clusters", "terracotta", "dusty_plum", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_icaml_desmosome", "ICAM-1/Desmoglein-2 Cohesive CTC Cluster Junctions", "muted_ochre", "slate_blue", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_polyclonal_seed", "Polyclonal Metastatic Seeding by Multi-Clone CTC Cluster", "slate_blue", "muted_ochre", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_epcam_positive", "EpCAM+/CK+ Epithelial-State CTC Cluster", "sage_teal", "muted_ochre", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_mesenchymal_vim", "EpCAM-Low Vimentin+ Mesenchymal CTC Cluster", "terracotta", "slate_blue", {"kind": "homotypic_cluster"}),
        ("ctc_cluster_pdl1_immune_evade", "PD-L1+ Immune-Evasive Circulating Tumor Cell Cluster", "dusty_plum", "terracotta", {"kind": "platelet_shield"}),
    ]))

    # 20. Microfluidic CTC Isolation & Liquid Biopsy Workflow (25)
    specs.extend(_pack("liquid_biopsy_ctc_capture", "labware-assays", ["liquid-biopsy", "microfluidics", "ctc-isolation", "diagnostics"], ["NCIT:C138950", "NCIT:C132301"], [
        ("lb_microfluidic_dld_pillars", "Deterministic Lateral Displacement (DLD) CTC Pillar Chip", "slate_blue", "sage_teal", {"assay": "microfluidic"}),
        ("lb_herringbone_affinity_chip", "Microfluidic Herringbone Anti-EpCAM CTC Capture Chip", "sage_teal", "slate_blue", {"assay": "microfluidic"}),
        ("lb_inertial_spiral_focusing", "Spiral Inertial Microfluidic Size-Based CTC Sorting", "dusty_plum", "sage_teal", {"assay": "microfluidic"}),
        ("lb_cluster_trap_bifurcation", "Microfluidic Bifurcation Trap for Intact CTC Clusters", "terracotta", "slate_blue", {"assay": "microfluidic"}),
        ("lb_microfilter_size_exclusion", "Precision Micropore Filtration Size-Exclusion CTC Assay", "muted_ochre", "slate_blue", {"assay": "microfluidic"}),
        ("lb_acoustic_standing_wave_ctc", "Acoustophoretic Label-Free Microfluidic CTC Separation", "slate_blue", "dusty_plum", {"assay": "microfluidic"}),
        ("lb_dielectrophoresis_ctc_chip", "Dielectrophoretic (DEP) Microfluidic CTC Sorting", "sage_teal", "muted_ochre", {"assay": "microfluidic"}),
        ("lb_negative_depletion_wbc", "Microfluidic Inertial Negative Depletion of Leukocytes", "lab_graphite", "sage_teal", {"assay": "microfluidic"}),
        ("lb_aptamer_functionalized_chip", "DNA-Aptamer Functionalized Microfluidic CTC Trap", "dusty_plum", "terracotta", {"assay": "microfluidic"}),
        ("lb_edta_cfdna_stabilize_tube", "Cell-Free DNA Stabilizing Liquid Biopsy Blood Tube", "slate_blue", "terracotta", {"assay": "blood_tube"}),
        ("lb_plasma_buffy_stratification", "Centrifuged Plasma (ctDNA/EV) & Buffy-Coat (CTC) Layers", "muted_ochre", "slate_blue", {"assay": "blood_tube"}),
        ("lb_serial_mrd_blood_monitor", "Longitudinal Minimal-Residual-Disease (MRD) Blood Draw", "sage_teal", "terracotta", {"assay": "blood_tube"}),
        ("lb_csf_liquid_biopsy_cns", "Cerebrospinal Fluid (CSF) Liquid Biopsy for CNS Tumors", "dusty_plum", "slate_blue", {"assay": "blood_tube"}),
        ("lb_urine_transrenal_ctdna", "Urine Trans-Renal ctDNA & Exfoliated Cell Liquid Biopsy", "muted_ochre", "sage_teal", {"assay": "blood_tube"}),
        ("lb_pleural_effusion_cytology", "Malignant Pleural/Ascitic Fluid Liquid Biopsy Tube", "slate_blue", "muted_ochre", {"assay": "blood_tube"}),
        ("lb_saliva_oral_ctdna_tube", "Salivary Liquid Biopsy for Head-and-Neck Oncology", "sage_teal", "dusty_plum", {"assay": "blood_tube"}),
        ("lb_multi_analyte_blood_panel", "Multi-Analyte Blood Tube (ctDNA + CTC + Exosome + TEP)", "terracotta", "sage_teal", {"assay": "blood_tube"}),
        ("lb_immunomagnetic_epcam_beads", "Immunomagnetic Anti-EpCAM Ferrofluid CTC Capture", "slate_blue", "terracotta", {"assay": "immunomagnetic"}),
        ("lb_immunomagnetic_her2_capture", "Anti-HER2/EGFR Cocktail Magnetic CTC Enrichment", "dusty_plum", "terracotta", {"assay": "immunomagnetic"}),
        ("lb_immunomagnetic_cd45_deplete", "Anti-CD45 Magnetic Negative Depletion of White Blood Cells", "lab_graphite", "slate_blue", {"assay": "immunomagnetic"}),
        ("lb_magnetic_exosome_cd63_pull", "Anti-CD63/CD81 Immunomagnetic Tumor Exosome Capture", "sage_teal", "muted_ochre", {"assay": "immunomagnetic"}),
        ("lb_magnetic_single_ctc_pick", "Viable CTC Release for Single-Cell RNA/DNA Profiling", "sage_teal", "terracotta", {"assay": "immunomagnetic"}),
        ("lb_ctc_derived_explant_cdx", "Liquid-Biopsy CTC Enrichment for CDX Engraftment", "terracotta", "muted_ochre", {"assay": "immunomagnetic"}),
        ("lb_tumor_educated_platelets", "Tumor-Educated Platelet (TEP) Spliced-RNA Isolation", "muted_ochre", "terracotta", {"assay": "blood_tube"}),
        ("lb_droplet_digital_pcr_ctdna", "High-Sensitivity Liquid Biopsy Mutation Quantification", "slate_blue", "sage_teal", {"assay": "microfluidic"}),
    ]))

    # 21. Cell-Free ctDNA Fragmentomics & Nucleosome Protection (25)
    specs.extend(_pack("ctdna_fragmentomics", "dna-rna-crispr", ["ctdna", "fragmentomics", "cfdna", "liquid-biopsy", "nucleosome"], ["NCIT:C138950", "GO:0000786"], [
        ("ctdna_167bp_vs_135bp_shift", "ctDNA Short Fragment Shift (~135 bp) vs Healthy cfDNA (167 bp)", "slate_blue", "terracotta", {"mode": "size_spectrum"}),
        ("ctdna_10bp_helical_sawtooth", "ctDNA 10-bp Helical Periodicity Cleavage Spectrum", "dusty_plum", "terracotta", {"mode": "size_spectrum"}),
        ("ctdna_dinucleosome_330bp_peak", "Mononucleosome (167 bp) & Dinucleosome (330 bp) cfDNA Peaks", "slate_blue", "sage_teal", {"mode": "size_spectrum"}),
        ("ctdna_short_to_long_ratio_delfi", "Genome-Wide Short-to-Long cfDNA Fragment Ratio Profile", "sage_teal", "terracotta", {"mode": "size_spectrum"}),
        ("ctdna_ultrashort_ssdna_50bp", "Ultrashort Single-Stranded cfDNA (<70 bp) Regulatory Footprint", "dusty_plum", "muted_ochre", {"mode": "size_spectrum"}),
        ("ctdna_mrd_tumor_fraction_drop", "Post-Resection ctDNA Tumor-Fraction Fragmentomics Clearance", "sage_teal", "slate_blue", {"mode": "size_spectrum"}),
        ("ctdna_mrd_molecular_relapse", "Molecular Relapse Lead-Time ctDNA Fragment Surge", "terracotta", "slate_blue", {"mode": "size_spectrum"}),
        ("ctdna_mito_cfmtdna_short_peak", "Short Non-Nucleosomal Cell-Free Mitochondrial DNA (cf-mtDNA)", "muted_ochre", "terracotta", {"mode": "size_spectrum"}),
        ("ctdna_eccdna_circular_plasma", "Extrachromosomal Circular DNA (eccDNA) in Plasma", "dusty_plum", "sage_teal", {"mode": "size_spectrum"}),
        ("ctdna_nucleosome_footprint_tss", "cfDNA Nucleosome-Free Region (NFR) TSS Accessibility Map", "slate_blue", "muted_ochre", {"mode": "nucleosome_cfdna"}),
        ("ctdna_dnase1l3_linker_cut", "DNASE1L3 Apoptotic Inter-Nucleosomal Linker Cleavage", "sage_teal", "terracotta", {"mode": "nucleosome_cfdna"}),
        ("ctdna_dffb_caspase_cfdna_cut", "DFFB/CAD Apoptotic Chromatin Fragmentation into cfDNA", "terracotta", "slate_blue", {"mode": "nucleosome_cfdna"}),
        ("ctdna_tfbs_protection_footprint", "Transcription-Factor Binding-Site (TFBS) cfDNA Footprint", "dusty_plum", "slate_blue", {"mode": "nucleosome_cfdna"}),
        ("ctdna_open_chromatin_tissue_id", "Nucleosome Spacing Tissue-of-Origin Deconvolution", "slate_blue", "sage_teal", {"mode": "nucleosome_cfdna"}),
        ("ctdna_subnucleosomal_trimmed", "Chromatin-Unwrapped Sub-Nucleosomal ctDNA Fragment", "muted_ochre", "slate_blue", {"mode": "nucleosome_cfdna"}),
        ("ctdna_necrosis_long_fragment", "Necrotic High-Molecular-Weight (>1 kb) Tumor DNA Release", "lab_graphite", "terracotta", {"mode": "nucleosome_cfdna"}),
        ("ctdna_chip_clonal_hematop", "Clonal Hematopoiesis (CHIP) Leukocyte cfDNA Confounder", "lab_graphite", "muted_ochre", {"mode": "nucleosome_cfdna"}),
        ("ctdna_4mer_end_motif_ccca", "cfDNA 5-Prime 4-mer End-Motif Signature (CCCA Depletion)", "slate_blue", "terracotta", {"mode": "end_motifs"}),
        ("ctdna_jagged_end_overhang", "ctDNA Single-Stranded 5-Prime Jagged-End Overhangs", "terracotta", "muted_ochre", {"mode": "end_motifs"}),
        ("ctdna_motif_diversity_score", "Fragment End-Motif Diversity Score (MDS) Elevation", "dusty_plum", "sage_teal", {"mode": "end_motifs"}),
        ("ctdna_duplex_umi_error_supp", "Duplex-Strand UMI Consensus Error-Suppressed ctDNA", "sage_teal", "slate_blue", {"mode": "end_motifs"}),
        ("ctdna_tumor_informed_mrd_panel", "Tumor-Informed Bespoke Multi-Variant ctDNA MRD Tracking", "slate_blue", "sage_teal", {"mode": "end_motifs"}),
        ("ctdna_copy_number_aneuploidy", "Low-Pass Whole-Genome ctDNA Copy-Number Instability", "dusty_plum", "terracotta", {"mode": "end_motifs"}),
        ("ctdna_structural_variant_junc", "ctDNA Chromosomal Translocation & Fusion Breakpoint Read", "terracotta", "sage_teal", {"mode": "end_motifs"}),
        ("ctdna_ctdna_vaf_resistance_mut", "Longitudinal ctDNA Variant-Allele-Frequency Resistance Call", "muted_ochre", "terracotta", {"mode": "end_motifs"}),
    ]))

    # 22. ctDNA Methylation Motifs & CpG Island Signatures (25)
    specs.extend(_pack("ctdna_methylation_motifs", "dna-rna-crispr", ["ctdna-methylation", "cpg-island", "5mc", "5hmc", "epigenetics"], ["GO:0006306", "NCIT:C138950"], [
        ("meth_promoter_cpg_hypermethyl", "Tumor-Suppressor Promoter CpG Island Hypermethylation (5mC)", "slate_blue", "terracotta", {"pat": "hyper_cpg"}),
        ("meth_sept9_colorectal_ctdna", "SEPT9 / VIM Hypermethylated Colorectal ctDNA Marker", "terracotta", "slate_blue", {"pat": "hyper_cpg"}),
        ("meth_mlh1_promoter_silencing", "MLH1 Promoter CpG Hypermethylation Driving Sporadic MSI", "dusty_plum", "terracotta", {"pat": "hyper_cpg"}),
        ("meth_mgmt_promoter_glioma", "MGMT Promoter Methylation Predictive of Temozolomide", "sage_teal", "terracotta", {"pat": "hyper_cpg"}),
        ("meth_brca1_epigenetic_silence", "BRCA1 Promoter Hypermethylation Phenocopying HRD", "slate_blue", "dusty_plum", {"pat": "hyper_cpg"}),
        ("meth_cimp_island_methylator", "CpG Island Methylator Phenotype (CIMP-High) Signature", "terracotta", "muted_ochre", {"pat": "hyper_cpg"}),
        ("meth_cdkn2a_p16_hypermethyl", "CDKN2A (p16) CpG Island Epigenetic Silencing in ctDNA", "dusty_plum", "muted_ochre", {"pat": "hyper_cpg"}),
        ("meth_global_pmd_hypomethyl", "Global Partially Methylated Domain (PMD) Hypomethylation", "slate_blue", "sage_teal", {"pat": "hypo_global"}),
        ("meth_line1_repeat_hypomethyl", "LINE-1 / Alu Retrotransposon Global Hypomethylation", "muted_ochre", "slate_blue", {"pat": "hypo_global"}),
        ("meth_oncogene_enhancer_hypo", "Super-Enhancer Hypomethylation Activating Oncogene Locus", "terracotta", "sage_teal", {"pat": "hypo_global"}),
        ("meth_dnmt_inhibitor_demethyl", "Hypomethylating Agent (Azacitidine/Decitabine) Demethylation", "sage_teal", "slate_blue", {"pat": "hypo_global"}),
        ("meth_viral_mimicry_erv_demeth", "Demethylation-Induced Endogenous Retrovirus Viral Mimicry", "dusty_plum", "sage_teal", {"pat": "hypo_global"}),
        ("meth_5hmc_tet_active_enhancer", "5-Hydroxymethylcytosine (5hmC) Plasma Epigenetic Profile", "slate_blue", "sage_teal", {"pat": "hydroxymethyl_5hmc"}),
        ("meth_5hmc_loss_idh_mutant", "Global 5hmC Depletion in IDH1/2-Mutant TET-Inhibited Tumor", "dusty_plum", "terracotta", {"pat": "hydroxymethyl_5hmc"}),
        ("meth_5hmc_nanoseal_enrichment", "Cell-Free 5hmC Hydroxymethylation Biomarker Capture", "sage_teal", "muted_ochre", {"pat": "hydroxymethyl_5hmc"}),
        ("meth_5mc_to_5hmc_tet_oxidize", "TET1/2/3 Enzymatic Oxidation of 5mC to 5hmC on CpG", "muted_ochre", "sage_teal", {"pat": "hydroxymethyl_5hmc"}),
        ("meth_5fc_5cac_active_demeth", "5fC / 5caC Base-Excision Active Demethylation Intermediate", "slate_blue", "muted_ochre", {"pat": "hydroxymethyl_5hmc"}),
        ("meth_mced_multi_cancer_dmr", "Multi-Cancer Early Detection (MCED) Plasma DMR Classifier", "slate_blue", "terracotta", {"pat": "dmr_panel"}),
        ("meth_tissue_of_origin_barcode", "Methylation Haplotype Tissue-of-Origin (TOO) Barcode", "sage_teal", "dusty_plum", {"pat": "dmr_panel"}),
        ("meth_cfmedip_antibody_pull", "Anti-5mC Cell-Free Methylated DNA Immunoprecipitation", "dusty_plum", "slate_blue", {"pat": "dmr_panel"}),
        ("meth_enzymatic_em_conversion", "Gentle Enzymatic Methylation Conversion Preserving cfDNA", "sage_teal", "slate_blue", {"pat": "dmr_panel"}),
        ("meth_bisulfite_c_to_t_motif", "Bisulfite-Converted CpG Methylation Haplotype Block", "muted_ochre", "terracotta", {"pat": "dmr_panel"}),
        ("meth_neuroendocrine_trans_dmr", "ctDNA Methylation Signature of Neuroendocrine Transformation", "terracotta", "dusty_plum", {"pat": "dmr_panel"}),
        ("meth_bivalent_prc2_hyper_mark", "PRC2/H3K27me3 Bivalent Domain Tumor Hypermethylation", "dusty_plum", "terracotta", {"pat": "hyper_cpg"}),
        ("meth_tumor_agnostic_mrd_dmr", "Tumor-Agnostic Methylation-Based Plasma MRD Assay", "sage_teal", "terracotta", {"pat": "dmr_panel"}),
    ]))

    # 23. Tumor-Derived Exosomes & Extracellular Vesicles (EVs) (25)
    specs.extend(_pack("tumor_exosome_ev", "organelles", ["exosome", "extracellular-vesicle", "tetraspanin", "liquid-biopsy"], ["GO:0070062", "NCIT:C138950"], [
        ("ev_classic_tumor_exosome", "Tumor-Derived Exosome (30-150 nm) with Nucleic-Acid Cargo", "slate_blue", "sage_teal", {"cargo": "mirna_dsdna"}),
        ("ev_tetraspanin_cd63_cd81_cd9", "CD63+/CD81+/CD9+ Tetraspanin-Enriched Exosome Membrane", "sage_teal", "slate_blue", {"cargo": "mirna_dsdna"}),
        ("ev_oncomir_mir21_mir1246", "OncomiR (miR-21/miR-1246) Loaded Tumor Exosome", "dusty_plum", "terracotta", {"cargo": "mirna_dsdna"}),
        ("ev_mutant_kras_dsdna_cargo", "Double-Stranded Mutant KRAS/TP53 DNA Cargo in Tumor EV", "slate_blue", "terracotta", {"cargo": "mirna_dsdna"}),
        ("ev_glypican1_pancreatic_ev", "Glypican-1+ (GPC1) Pancreatic Cancer Diagnostic Exosome", "muted_ochre", "slate_blue", {"cargo": "mirna_dsdna"}),
        ("ev_egfrviii_oncosome_transfer", "EGFRvIII Oncoprotein-Bearing Glioblastoma Large Oncosome", "terracotta", "dusty_plum", {"cargo": "mirna_dsdna"}),
        ("ev_circrna_lncrna_biomarker", "Circular RNA & lncRNA Stable Liquid-Biopsy EV Cargo", "dusty_plum", "sage_teal", {"cargo": "mirna_dsdna"}),
        ("ev_tsg101_alix_escrts_core", "ESCRT-Machinery TSG101/ALIX-Positive Intraluminal Exosome", "slate_blue", "muted_ochre", {"cargo": "mirna_dsdna"}),
        ("ev_hsp70_hsp90_chaperone_ev", "HSP70/HSP90 Stress-Chaperone Tumor Extracellular Vesicle", "muted_ochre", "terracotta", {"cargo": "mirna_dsdna"}),
        ("ev_surface_pdl1_tcell_decoy", "Exosomal Surface PD-L1 Systemically Exhausting CD8+ T Cells", "terracotta", "slate_blue", {"cargo": "pdl1_ev"}),
        ("ev_fasl_trail_apoptotic_ev", "FasL/TRAIL-Bearing Tumor EVs Inducing T-Cell Apoptosis", "terracotta", "dusty_plum", {"cargo": "pdl1_ev"}),
        ("ev_cd39_cd73_adenosine_ev", "CD39+/CD73+ Ectonucleotidase Immunosuppressive Exosome", "dusty_plum", "terracotta", {"cargo": "pdl1_ev"}),
        ("ev_mica_micb_nkg2d_decoy", "MICA/MICB-Shedding Tumor EVs Downregulating NK NKG2D", "muted_ochre", "terracotta", {"cargo": "pdl1_ev"}),
        ("ev_tgfb_surface_caf_activate", "Membrane-Tethered TGF-Beta Tumor EV Activating CAFs", "sage_teal", "terracotta", {"cargo": "pdl1_ev"}),
        ("ev_her2_decoy_trastuz_sink", "HER2+ Tumor Exosomes Acting as Therapeutic Antibody Decoys", "slate_blue", "terracotta", {"cargo": "pdl1_ev"}),
        ("ev_mdr1_pgp_drug_efflux_ev", "P-Glycoprotein (MDR1) Transferring Chemoresistance via EVs", "lab_graphite", "terracotta", {"cargo": "pdl1_ev"}),
        ("ev_mvb_rab27a_exocytosis", "Rab27a-Mediated Multivesicular Body (MVB) Exosome Secretion", "slate_blue", "sage_teal", {"cargo": "mvb_budding"}),
        ("ev_nsmase2_ceramide_budding", "nSMase2 Ceramide-Dependent ESCRT-Independent EV Budding", "dusty_plum", "sage_teal", {"cargo": "mvb_budding"}),
        ("ev_hypoxia_hif1a_rab22a_burst", "Hypoxia-Induced Rab22a Hyper-Secretion of Tumor Microvesicles", "terracotta", "muted_ochre", {"cargo": "mvb_budding"}),
        ("ev_microvesicle_ectosome_shed", "Direct Plasma-Membrane Ectosome / Microvesicle Shedding", "muted_ochre", "slate_blue", {"cargo": "mvb_budding"}),
        ("ev_gw4869_secretion_block", "nSMase2/Rab27a Inhibition Blocking Tumor EV PD-L1 Release", "sage_teal", "terracotta", {"cargo": "mvb_budding"}),
        ("ev_apoptotic_body_bleb_cargo", "Apoptotic Tumor Body Carrying Fragmented Chromatin Cargo", "lab_graphite", "dusty_plum", {"cargo": "mvb_budding"}),
        ("ev_engineered_therapeutic_ev", "Engineered Exosome Nanocarrier Delivering siRNA/STING", "sage_teal", "muted_ochre", {"cargo": "mirna_dsdna"}),
        ("ev_nano_flow_single_ev_assay", "Single-Vesicle Multiplex Surface Marker Profiling", "slate_blue", "dusty_plum", {"cargo": "pdl1_ev"}),
        ("ev_exomere_supermere_nanopart", "Non-Membranous Exomere/Supermere Secreted Nanoparticles", "muted_ochre", "sage_teal", {"cargo": "mirna_dsdna"}),
    ]))

    # 24. Exosome Organotropism & Pre-Metastatic Niche Conditioning (25)
    specs.extend(_pack("ev_organotropism_niche", "signaling-arrows", ["organotropism", "pre-metastatic-niche", "exosome-integrin", "metastasis"], ["NCIT:C19151", "GO:0070062"], [
        ("pmn_itgavb5_liver_kupffer", "Exosomal Integrin avb5 Tropism Priming Liver Kupffer Cells", "slate_blue", "terracotta", {"organ": "liver"}),
        ("pmn_pdac_mif_liver_stellate", "PDAC MIF+ Exosomes Activating Hepatic Stellate Fibronectin", "terracotta", "muted_ochre", {"organ": "liver"}),
        ("pmn_liver_bmdc_macrophage_in", "Bone-Marrow-Derived Myeloid Recruitment to Primed Liver Niche", "dusty_plum", "terracotta", {"organ": "liver"}),
        ("pmn_liver_saa_stat3_inflamm", "Hepatic IL-6/STAT3/SAA1 Pro-Metastatic Liver Conditioning", "muted_ochre", "terracotta", {"organ": "liver"}),
        ("pmn_liver_sinusoid_leakiness", "Exosomal miR-25-3p Inducing Hepatic Vascular Leakiness", "sage_teal", "terracotta", {"organ": "liver"}),
        ("pmn_liver_tgfb_fibrosis_bed", "Kupffer TGF-Beta Secretion Building Fibrotic Liver Niche", "slate_blue", "muted_ochre", {"organ": "liver"}),
        ("pmn_itga6b4_lung_fibroblast", "Exosomal Integrin a6b4/a6b1 Tropism Priming Lung Stroma", "slate_blue", "sage_teal", {"organ": "lung"}),
        ("pmn_lung_tlr3_snrna_neutro", "Exosomal snRNA Activating Alveolar TLR3 & Neutrophil Influx", "terracotta", "slate_blue", {"organ": "lung"}),
        ("pmn_lung_s100a8_s100a9_saa3", "Pulmonary S100A8/A9 & MMP-9 Pre-Metastatic Conditioning", "muted_ochre", "slate_blue", {"organ": "lung"}),
        ("pmn_lung_mir105_zo1_leak", "Exosomal miR-105 Destroying Lung Endothelial ZO-1 Junctions", "dusty_plum", "slate_blue", {"organ": "lung"}),
        ("pmn_lung_lox_collagen_cross", "Hypoxic Tumor LOX Crosslinking Lung Pre-Metastatic Collagen", "terracotta", "muted_ochre", {"organ": "lung"}),
        ("pmn_lung_vegfr1_bmdc_cluster", "VEGFR1+ Hematopoietic Progenitor Cluster in Lung Niche", "sage_teal", "slate_blue", {"organ": "lung"}),
        ("pmn_bone_osteoclast_rankl_ev", "Tumor EVs Priming Bone-Marrow Osteoclast Pre-Metastatic Niche", "slate_blue", "muted_ochre", {"organ": "bone"}),
        ("pmn_bone_mir21_osteolytic", "Exosomal miR-21 / Amphiregulin Driving Osteoclastogenesis", "terracotta", "muted_ochre", {"organ": "bone"}),
        ("pmn_bone_cxcl12_osteoblast", "Osteoblast CXCL12 Niche Remodeling Attracting CXCR4+ CTCs", "dusty_plum", "muted_ochre", {"organ": "bone"}),
        ("pmn_bone_cmet_bmdc_educate", "Melanoma c-MET+ Exosomes Educating Bone-Marrow Progenitors", "sage_teal", "muted_ochre", {"organ": "bone"}),
        ("pmn_bone_osteoblastic_prostate", "Prostate Cancer EVs Conditioning Osteoblastic Bone Niche", "slate_blue", "sage_teal", {"organ": "bone"}),
        ("pmn_bone_dormancy_gas6_axl", "Endosteal Niche GAS6/AXL Maintaining Dormant Tumor Seeds", "lab_graphite", "muted_ochre", {"organ": "bone"}),
        ("pmn_brain_cemip_bbb_prime", "CEMIP+ Tumor Exosomes Priming Brain Perivascular Microglia", "slate_blue", "dusty_plum", {"organ": "brain"}),
        ("pmn_brain_mir181c_bbb_open", "Exosomal miR-181c Disrupting Blood-Brain Barrier Tight Junctions", "terracotta", "dusty_plum", {"organ": "brain"}),
        ("pmn_brain_astrocyte_pten_loss", "Astrocyte Exosomal miR-19a Silencing Tumor PTEN in Brain", "dusty_plum", "terracotta", {"organ": "brain"}),
        ("pmn_brain_itgb3_endothelial", "Integrin-Beta3 Exosomes Conditioning Brain Capillary Niche", "sage_teal", "dusty_plum", {"organ": "brain"}),
        ("pmn_lymph_node_vegfc_remodel", "Sentinel Lymph-Node Pre-Metastatic Lymphangiogenic Remodeling", "sage_teal", "terracotta", {"organ": "lung"}),
        ("pmn_integrin_blockade_niche", "Anti-Integrin Exosome Blockade Preventing Organotropic Priming", "sage_teal", "slate_blue", {"organ": "liver"}),
        ("pmn_peritoneal_omental_milky", "Omental Milky-Spot Pre-Metastatic Niche Conditioning", "muted_ochre", "dusty_plum", {"organ": "liver"}),
    ]))

    # 25. Ferroptosis (System Xc- / GPX4 & Lipid Peroxidation) (25)
    specs.extend(_pack("ferroptosis_lipid_perox", "receptors-membranes", ["ferroptosis", "gpx4", "system-xc", "lipid-peroxidation"], ["GO:0097707", "NCIT:C173977"], [
        ("ferro_gpx4_inhibit_rsl3", "GPX4 Covalent Inhibition Triggering Lethal Lipid Peroxidation", "slate_blue", "terracotta", {"mode": "gpx4_inhibit"}),
        ("ferro_gpx4_selenium_selenocys", "Selenocysteine GPX4 Catalytic Reduction of PL-OOH to PL-OH", "sage_teal", "slate_blue", {"mode": "gpx4_inhibit"}),
        ("ferro_fin56_gpx4_degradation", "GPX4 Protein Degradation & CoQ10 Depletion Ferroptosis", "dusty_plum", "terracotta", {"mode": "gpx4_inhibit"}),
        ("ferro_fsp1_coq10_backup_axis", "FSP1-CoQ10H2 GPX4-Independent Plasma-Membrane Shield", "sage_teal", "muted_ochre", {"mode": "gpx4_inhibit"}),
        ("ferro_dhodh_mito_coq10_shield", "Mitochondrial DHODH-CoQ10H2 Anti-Ferroptotic Defense", "slate_blue", "sage_teal", {"mode": "gpx4_inhibit"}),
        ("ferro_gch1_bh4_radical_trap", "GCH1-BH4 Tetrahydrobiopterin Radical-Trapping Defense", "muted_ochre", "sage_teal", {"mode": "gpx4_inhibit"}),
        ("ferro_dtp_mesenchymal_vuln", "Mesenchymal/DTP High-ZEB1 Vulnerability to GPX4 Blockade", "terracotta", "dusty_plum", {"mode": "gpx4_inhibit"}),
        ("ferro_system_xc_slc7a11_block", "System Xc- (SLC7A11/SLC3A2) Cystine Antiporter Blockade", "slate_blue", "terracotta", {"mode": "xct_block"}),
        ("ferro_erastin_gsh_depletion", "Cystine Starvation Depleting Intracellular Glutathione (GSH)", "terracotta", "muted_ochre", {"mode": "xct_block"}),
        ("ferro_ifng_cd8_slc7a11_down", "CD8+ T-Cell IFN-Gamma Suppressing Tumor SLC7A11/SLC3A2", "sage_teal", "terracotta", {"mode": "xct_block"}),
        ("ferro_p53_slc7a11_repression", "Tumor-Suppressor p53 Repressing SLC7A11 to Sensitize Ferroptosis", "dusty_plum", "terracotta", {"mode": "xct_block"}),
        ("ferro_bap1_slc7a11_epigenetic", "BAP1 H2Aub Deubiquitination Repressing System Xc-", "slate_blue", "dusty_plum", {"mode": "xct_block"}),
        ("ferro_nrf2_keap1_antioxidant", "KEAP1-Mutant NRF2 Upregulation of SLC7A11 & GCLC Resistance", "muted_ochre", "sage_teal", {"mode": "xct_block"}),
        ("ferro_cysteinase_enzymatic", "Engineered Cyst(e)inase Depleting Systemic Cystine", "sage_teal", "slate_blue", {"mode": "xct_block"}),
        ("ferro_fenton_fe2_pufa_perox", "Labile Iron (Fe2+) Fenton Reaction Driving PUFA-PL-OOH Burst", "terracotta", "muted_ochre", {"mode": "fenton_pufa"}),
        ("ferro_acsl4_lpcat3_pufa_load", "ACSL4 & LPCAT3 Incorporating Arachidonic PUFA into Bilayer", "slate_blue", "terracotta", {"mode": "fenton_pufa"}),
        ("ferro_tfr1_ferritinophagy_ncoa4", "NCOA4 Ferritinophagy & TFR1 Expanding Labile Fe2+ Pool", "dusty_plum", "terracotta", {"mode": "fenton_pufa"}),
        ("ferro_alox15_por_lipid_rad", "ALOX15 / Cytochrome-P450 POR Initiating Lipid Radicals", "muted_ochre", "terracotta", {"mode": "fenton_pufa"}),
        ("ferro_mufa_acsl3_resistance", "Lymphatic Oleic Acid (MUFA) / ACSL3 Protecting CTCs from Ferroptosis", "sage_teal", "muted_ochre", {"mode": "fenton_pufa"}),
        ("ferro_radiotherapy_ros_pufa", "Radiotherapy-Induced ACSL4 & Lipid Peroxidation Ferroptosis", "terracotta", "slate_blue", {"mode": "fenton_pufa"}),
        ("ferro_cd36_tcell_ferroptosis", "Tumor Cholesterol/Lipid-Induced CD8+ T-Cell Ferroptosis", "dusty_plum", "muted_ochre", {"mode": "fenton_pufa"}),
        ("ferro_mboat1_2_mufa_remodel", "Sex-Hormone MBOAT1/2 Phospholipid Remodeling Suppressing Ferroptosis", "slate_blue", "sage_teal", {"mode": "fenton_pufa"}),
        ("ferro_ferrostatin_rta_rescue", "Radical-Trapping Antioxidant (RTA) Halting Lipid Chain Reaction", "sage_teal", "slate_blue", {"mode": "gpx4_inhibit"}),
        ("ferro_escrts_iii_pore_repair", "ESCRT-III Membrane Shedding Delaying Ferroptotic Rupture", "lab_graphite", "terracotta", {"mode": "fenton_pufa"}),
        ("ferro_immunogenic_damps_crosstalk", "Early Ferroptosis Releasing ATP/HMGB1 Immunogenic Cues", "terracotta", "sage_teal", {"mode": "gpx4_inhibit"}),
    ]))

    # 26. Cuproptosis (Copper Ionophore, FDX1 & TCA Lipoylation) (25)
    specs.extend(_pack("cuproptosis_mito_agg", "organelles", ["cuproptosis", "copper", "fdx1", "dlat", "mitochondria"], ["GO:0005739", "GO:0006099"], [
        ("cupro_fdx1_dlat_oligomer_agg", "Cuproptosis: FDX1 Reduction & Lipoylated DLAT Aggregation", "slate_blue", "terracotta", {"mode": "dlat_agg"}),
        ("cupro_elesclomol_cu2_ionophore", "Elesclomol-Cu2+ Mitochondrial Ionophore Delivery", "sage_teal", "terracotta", {"mode": "dlat_agg"}),
        ("cupro_disulfiram_cu_complex", "Disulfiram-Copper Complex Inducing Mitochondrial Proteotoxicity", "dusty_plum", "terracotta", {"mode": "dlat_agg"}),
        ("cupro_lias_lipoic_acid_synth", "LIAS / LIPT1 Protein Lipoylation Required for Cuproptosis", "muted_ochre", "terracotta", {"mode": "dlat_agg"}),
        ("cupro_pdh_complex_dlat_dld", "Pyruvate Dehydrogenase (DLAT/PDHA1) Copper Crosslinking", "slate_blue", "muted_ochre", {"mode": "dlat_agg"}),
        ("cupro_oxphos_dependent_vuln", "OXPHOS-Dependent Tumor Vulnerability to Cuproptosis", "terracotta", "sage_teal", {"mode": "dlat_agg"}),
        ("cupro_hsp70_proteotoxic_stress", "Acute HSP70 Proteotoxic Stress from Aggregated TCA Enzymes", "terracotta", "dusty_plum", {"mode": "dlat_agg"}),
        ("cupro_glycolytic_shift_resist", "Hypoxia/Glycolysis Shift Conferring Cuproptosis Resistance", "lab_graphite", "slate_blue", {"mode": "dlat_agg"}),
        ("cupro_fes_cluster_destabilize", "Cu+ Destabilization of Mitochondrial Iron-Sulfur (Fe-S) Clusters", "slate_blue", "terracotta", {"mode": "fes_loss"}),
        ("cupro_etc_complex_i_ii_loss", "Loss of Fe-S Containing Respiratory Chain Complexes I/II/III", "dusty_plum", "terracotta", {"mode": "fes_loss"}),
        ("cupro_aconitase_aco2_inact", "Copper Displacement Inactivating Mitochondrial Aconitase", "muted_ochre", "terracotta", {"mode": "fes_loss"}),
        ("cupro_fdx1_cu2_to_cu1_redox", "Ferredoxin-1 (FDX1) Reducing Cu2+ to Toxic Cu+ in Matrix", "sage_teal", "muted_ochre", {"mode": "fes_loss"}),
        ("cupro_mt_swelling_cristae_loss", "Mitochondrial Matrix Swelling & Cristae Collapse in Cuproptosis", "terracotta", "lab_graphite", {"mode": "fes_loss"}),
        ("cupro_gsh_copper_chelation", "Intracellular GSH Buffering Free Cu+ to Blunt Cuproptosis", "sage_teal", "slate_blue", {"mode": "fes_loss"}),
        ("cupro_bso_gsh_deplete_synergy", "GSH Depletion Synergizing with Copper-Ionophore Cuproptosis", "terracotta", "sage_teal", {"mode": "fes_loss"}),
        ("cupro_slc31a1_ctr1_cu_influx", "SLC31A1 (CTR1) High-Affinity Copper Influx Overload", "slate_blue", "muted_ochre", {"mode": "ionophore_influx"}),
        ("cupro_atp7a_atp7b_export_loss", "ATP7A/ATP7B Copper-Efflux Pump Loss Driving Overload", "dusty_plum", "muted_ochre", {"mode": "ionophore_influx"}),
        ("cupro_atox1_ccs_cu_chaperone", "ATOX1 / COX17 Copper Chaperone Trafficking to Mitochondria", "sage_teal", "muted_ochre", {"mode": "ionophore_influx"}),
        ("cupro_slc25a3_inner_mem_trans", "SLC25A3 Mitochondrial Inner-Membrane Copper Importer", "muted_ochre", "slate_blue", {"mode": "ionophore_influx"}),
        ("cupro_metallothionein_buffer", "Metallothionein-1/2 Sequestration Limiting Free Copper", "lab_graphite", "sage_teal", {"mode": "ionophore_influx"}),
        ("cupro_tetrathiomolybdate_chel", "Copper-Chelator Therapy Suppressing Cuproplasia & MEK1", "sage_teal", "dusty_plum", {"mode": "ionophore_influx"}),
        ("cupro_nanoparticle_cu_delivery", "Tumor-Targeted Copper-Ionophore Nanocarrier Payload", "slate_blue", "terracotta", {"mode": "ionophore_influx"}),
        ("cupro_dtp_oxphos_eradication", "Targeting OXPHOS-High Drug-Tolerant Persisters via Cuproptosis", "dusty_plum", "sage_teal", {"mode": "dlat_agg"}),
        ("cupro_icd_antitumor_synergy", "Cuproptosis-Triggered cGAS-STING & Anti-PD-1 Synergy", "terracotta", "slate_blue", {"mode": "fes_loss"}),
        ("cupro_dlst_ogdh_tca_crosslink", "Lipoylated DLST (a-KGDH) Copper-Induced Oligomerization", "muted_ochre", "dusty_plum", {"mode": "dlat_agg"}),
    ]))

    # 27. Immunogenic Cell Death (ICD) DAMPs: CRT / ATP / HMGB1 (25)
    specs.extend(_pack("icd_damps_release", "cells-immune", ["icd", "damps", "calreticulin", "hmgb1", "atp"], ["GO:0002221", "NCIT:C173977"], [
        ("icd_canonical_damp_triad", "Canonical Immunogenic Cell Death (CRT + ATP + HMGB1 Triad)", "slate_blue", "terracotta", {"focus": "triad"}),
        ("icd_oxaliplatin_anthracycline", "Anthracycline/Oxaliplatin-Induced ER-Stress ICD Cascade", "terracotta", "sage_teal", {"focus": "triad"}),
        ("icd_radiotherapy_abscopal_icd", "Stereotactic Radiotherapy-Driven Abscopal ICD Priming", "dusty_plum", "terracotta", {"focus": "triad"}),
        ("icd_oncolytic_virus_lytic_icd", "Oncolytic-Virus Mediated Lytic Immunogenic Cell Death", "sage_teal", "terracotta", {"focus": "triad"}),
        ("icd_photodynamic_ros_icd", "Photodynamic-Therapy ER-Targeted ROS Immunogenic Death", "muted_ochre", "terracotta", {"focus": "triad"}),
        ("icd_adc_topoisomerase_icd", "Topo-I Payload ADC Triggering Tumor ICD & DC Maturation", "slate_blue", "sage_teal", {"focus": "triad"}),
        ("icd_type1_ifn_cxcl10_viral_mim", "ICD Autocrine Type-I IFN & CXCL10 Chemokine Burst", "dusty_plum", "sage_teal", {"focus": "triad"}),
        ("icd_ecto_crt_perk_eif2a", "PERK/eIF2alpha-Phosphorylation Driving Ecto-Calreticulin", "muted_ochre", "slate_blue", {"focus": "crt_eat_me"}),
        ("icd_crt_erp57_membrane_flip", "CRT/ERp57 Co-Translocation 'Eat-Me' Surface Presentation", "terracotta", "muted_ochre", {"focus": "crt_eat_me"}),
        ("icd_crt_cd91_lrp1_dc_uptake", "Ecto-CRT Binding DC LRP1 (CD91) Promoting Tumor Uptake", "sage_teal", "muted_ochre", {"focus": "crt_eat_me"}),
        ("icd_hsp70_hsp90_surface_eat", "Surface HSP70/HSP90 Cross-Priming Tumor Antigen Chaperones", "slate_blue", "muted_ochre", {"focus": "crt_eat_me"}),
        ("icd_anxa1_fpr1_dc_homing", "Annexin-A1 (ANXA1) Engaging DC FPR1 for Stable Synapse", "dusty_plum", "muted_ochre", {"focus": "crt_eat_me"}),
        ("icd_atp_pannexin1_autophagy", "Autophagy-Dependent Pannexin-1 Extracellular ATP Secretion", "slate_blue", "sage_teal", {"focus": "atp_find_me"}),
        ("icd_atp_p2ry2_dc_chemotaxis", "Extracellular ATP Engaging P2RY2 'Find-Me' DC Recruitment", "sage_teal", "muted_ochre", {"focus": "atp_find_me"}),
        ("icd_atp_p2rx7_nlrp3_il1b", "eATP Activating DC P2RX7 -> NLRP3 Inflammasome -> IL-1Beta", "terracotta", "sage_teal", {"focus": "atp_find_me"}),
        ("icd_cd39_cd73_atp_evasion", "Tumor CD39/CD73 Hydrolyzing ICD ATP to Subvert Immunity", "lab_graphite", "terracotta", {"focus": "atp_find_me"}),
        ("icd_hmgb1_nuclear_export", "Passive Nuclear HMGB1 Release Post-Permeabilization", "terracotta", "slate_blue", {"focus": "hmgb1_dc"}),
        ("icd_hmgb1_tlr4_myd88_dc", "Extracellular HMGB1 Engaging DC TLR4-MyD88 Antigen Processing", "dusty_plum", "sage_teal", {"focus": "hmgb1_dc"}),
        ("icd_hmgb1_redox_state_switch", "Reduced vs Disulfide HMGB1 Chemokine vs Cytokine Activity", "muted_ochre", "terracotta", {"focus": "hmgb1_dc"}),
        ("icd_dc_cross_priming_cd8_ctl", "ICD-Matured cDC1 Cross-Priming Tumor-Specific CD8+ CTLs", "sage_teal", "slate_blue", {"focus": "hmgb1_dc"}),
        ("icd_necroptosis_ripk3_mlkl", "RIPK3-MLKL Necroptotic Membrane Rupture & DAMP Flood", "terracotta", "dusty_plum", {"focus": "triad"}),
        ("icd_pyroptosis_gsdme_casp3", "Chemotherapy Caspase-3/GSDME Tumor Pyroptosis ICD", "dusty_plum", "terracotta", {"focus": "atp_find_me"}),
        ("icd_panoptosis_zbp1_complex", "PANoptosis Inflammatory Cell Death Amplifying TME Immunity", "slate_blue", "terracotta", {"focus": "triad"}),
        ("icd_cgas_sting_dsdna_transfer", "Dying Tumor dsDNA Transfer Activating DC cGAS-STING", "sage_teal", "dusty_plum", {"focus": "hmgb1_dc"}),
        ("icd_icb_chemo_immunotherapy", "ICD-Inducing Chemotherapy Sensitizing Anti-PD-1 Blockade", "slate_blue", "sage_teal", {"focus": "triad"}),
    ]))

    # 28. Clonal Evolution Fishplots & Subclonal Selection (25)
    specs.extend(_pack("clonal_evolution_fishplot", "clinical-medical", ["clonal-evolution", "fishplot", "tumor-heterogeneity", "resistance"], ["NCIT:C173977", "GO:0040007"], [
        ("clone_fishplot_bottleneck_sweep", "Therapy-Induced Evolutionary Bottleneck & Resistant Relapse", "slate_blue", "terracotta", {"traj": "bottleneck"}),
        ("clone_preexisting_resistant_mut", "Outgrowth of Pre-Existing Resistant Subclone Under TKI", "terracotta", "dusty_plum", {"traj": "bottleneck"}),
        ("clone_egfr_t790m_c797s_sweep", "Sequential EGFR T790M & C797S Clonal Bottleneck Sweeps", "slate_blue", "muted_ochre", {"traj": "bottleneck"}),
        ("clone_brca_reversion_bottleneck", "BRCA1/2 Secondary Reversion Mutation Escape After PARPi", "dusty_plum", "terracotta", {"traj": "bottleneck"}),
        ("clone_b2m_jak1_icb_escape", "Immune-Edited B2M/JAK1 Loss Subclone Escape on Anti-PD-1", "sage_teal", "terracotta", {"traj": "bottleneck"}),
        ("clone_esr1_ligand_indep_sweep", "ESR1 Mutant Subclone Expansion Under Aromatase Inhibition", "muted_ochre", "terracotta", {"traj": "bottleneck"}),
        ("clone_btk_c481s_relapse_fish", "BTK C481S Covalent-Inhibitor Resistance Clonal Relapse", "slate_blue", "sage_teal", {"traj": "bottleneck"}),
        ("clone_branching_darwinian_tree", "Branched Darwinian Subclonal Diversification Fishplot", "slate_blue", "sage_teal", {"traj": "branching"}),
        ("clone_convergent_parallel_mut", "Parallel Convergent Evolution (Independent PTEN/SETD2 Hits)", "dusty_plum", "terracotta", {"traj": "branching"}),
        ("clone_polyclonal_met_seeding", "Polyclonal Branched Primary-to-Metastasis Seeding", "terracotta", "sage_teal", {"traj": "branching"}),
        ("clone_spatial_subclone_diverge", "Multi-Region Spatial Subclonal Divergence Architecture", "muted_ochre", "slate_blue", {"traj": "branching"}),
        ("clone_immune_editing_branch", "Neoantigen-Depleted vs Neoantigen-Rich Branched Clones", "sage_teal", "dusty_plum", {"traj": "branching"}),
        ("clone_ecdna_non_mendelian_exp", "Extrachromosomal ecDNA Rapid Oncogene Copy-Number Branch", "terracotta", "muted_ochre", {"traj": "branching"}),
        ("clone_linear_sequential_sweep", "Linear Sequential Truncal-to-Subclonal Selective Sweeps", "slate_blue", "terracotta", {"traj": "linear_sweep"}),
        ("clone_apc_kras_tp53_cascade", "Multistep Adenoma-Carcinoma Linear Clonal Sweep", "sage_teal", "muted_ochre", {"traj": "linear_sweep"}),
        ("clone_wgd_whole_genome_doubl", "Whole-Genome Doubling (WGD) Catalytic Clonal Sweep", "dusty_plum", "terracotta", {"traj": "linear_sweep"}),
        ("clone_punctuated_cnv_burst", "Punctuated Macroevolutionary Chromothripsis Clonal Burst", "terracotta", "slate_blue", {"traj": "linear_sweep"}),
        ("clone_clonal_hematopoiesis_aml", "DNMT3A/TET2 CHIP to Secondary AML Linear Sweep", "muted_ochre", "dusty_plum", {"traj": "linear_sweep"}),
        ("clone_neutral_big_bang_model", "Big-Bang Neutral Polyclonal Coexistence Fishplot", "slate_blue", "sage_teal", {"traj": "neutral"}),
        ("clone_adaptive_therapy_cycle", "Evolutionary Adaptive-Therapy Sensitive/Resistant Cycling", "sage_teal", "terracotta", {"traj": "neutral"}),
        ("clone_clonal_cooperation_parac", "Inter-Clonal Paracrine Cooperation Sustaining Diversity", "dusty_plum", "muted_ochre", {"traj": "neutral"}),
        ("clone_ctdna_vaf_clonal_track", "Serial Plasma ctDNA Reconstruction of Clonal Fishplot", "slate_blue", "muted_ochre", {"traj": "branching"}),
        ("clone_truncal_neoantigen_target", "Clonal Truncal vs Subclonal Branch Neoantigen Targeting", "sage_teal", "slate_blue", {"traj": "linear_sweep"}),
        ("clone_apobec3_mutagenesis_wave", "APOBEC3A/B Episodic Mutagenesis Driving Subclonal Branches", "terracotta", "dusty_plum", {"traj": "branching"}),
        ("clone_minimal_residual_trough", "Deep Clinical Remission MRD Trough Preceding Relapse", "lab_graphite", "terracotta", {"traj": "bottleneck"}),
    ]))

    # 29. Drug-Tolerant Persister (DTP) Cells & Dormancy (25)
    specs.extend(_pack("drug_tolerant_persister", "cells-immune", ["dtp", "drug-tolerant-persister", "dormancy", "mrd", "resistance"], ["NCIT:C173977", "GO:0042493"], [
        ("dtp_epigenetic_kdm5a_survivor", "KDM5A/H3K4me3-Remodeled Drug-Tolerant Persister (DTP) Cell", "slate_blue", "muted_ochre", {"phase": "selection"}),
        ("dtp_tki_acute_bulk_collapse", "Acute Targeted-Therapy Collapse Sparing Rare DTP Cells", "terracotta", "sage_teal", {"phase": "selection"}),
        ("dtp_diapause_like_myc_low", "Embryonic Diapause-Like MYC-Low Chemo-Tolerant Persister", "dusty_plum", "sage_teal", {"phase": "selection"}),
        ("dtp_igf1r_survival_signaling", "IGF-1R / AXL Signaling Sustaining Acute DTP Survival", "slate_blue", "terracotta", {"phase": "selection"}),
        ("dtp_gpx4_dependency_dtp", "Lipid-Peroxidation Sensitized GPX4-Dependent DTP Cell", "terracotta", "muted_ochre", {"phase": "selection"}),
        ("dtp_apobec3a_stress_mutator", "Therapy-Induced APOBEC3A Mutagenesis Inside DTP Survivors", "dusty_plum", "terracotta", {"phase": "selection"}),
        ("dtp_atf4_isr_stress_survival", "Integrated Stress Response (ATF4/GCN2) DTP Tolerance", "muted_ochre", "slate_blue", {"phase": "selection"}),
        ("dtp_senescence_like_sasp_dtp", "Therapy-Induced Senescent-Like Reversible DTP State", "lab_graphite", "dusty_plum", {"phase": "selection"}),
        ("dtp_g0_quiescent_marrow_niche", "G0 Quiescent Disseminated Tumor Cell in Marrow Niche", "slate_blue", "sage_teal", {"phase": "dormancy"}),
        ("dtp_nr2f1_p38_erk_low_dorm", "NR2F1+ / p38-High / ERK-Low Cellular Dormancy Program", "dusty_plum", "slate_blue", {"phase": "dormancy"}),
        ("dtp_autophagy_atg5_survival", "Basal Autophagy Flux Sustaining Quiescent DTP Viability", "sage_teal", "muted_ochre", {"phase": "dormancy"}),
        ("dtp_oxphos_fatty_acid_shift", "Mitochondrial OXPHOS & FAO Metabolic Shift in Persisters", "muted_ochre", "sage_teal", {"phase": "dormancy"}),
        ("dtp_nk_immune_evasion_ulbp", "SOX2/SOX9 Dormant Cells Downregulating NK ULBP Ligands", "terracotta", "dusty_plum", {"phase": "dormancy"}),
        ("dtp_perivascular_tsp1_sleep", "Endothelial Thrombospondin-1 Maintaining Perivascular Dormancy", "slate_blue", "muted_ochre", {"phase": "dormancy"}),
        ("dtp_collagen3_dormancy_nest", "Type-III Collagen ECM Nest Enforcing Tumor Cell Dormancy", "sage_teal", "slate_blue", {"phase": "dormancy"}),
        ("dtp_mhc1_low_immune_stealth", "Dormant MRD Cell Evading CD8+ T Cells via Low MHC-I", "lab_graphite", "slate_blue", {"phase": "dormancy"}),
        ("dtp_reversible_drug_holiday", "Reversible Resensitization of DTPs Upon Drug Holiday", "sage_teal", "terracotta", {"phase": "relapse"}),
        ("dtp_de_novo_genetic_relapse", "DTP-Derived De Novo Genetic Resistance Mutants at Relapse", "terracotta", "slate_blue", {"phase": "relapse"}),
        ("dtp_cycling_persister_escape", "Rare Cycling Persister Subpopulation Driving Early Relapse", "dusty_plum", "terracotta", {"phase": "relapse"}),
        ("dtp_transdifferentiation_sclc", "EGFR-Mutant DTP Transdifferentiation to Small-Cell Relapse", "muted_ochre", "terracotta", {"phase": "relapse"}),
        ("dtp_error_prone_tls_polymer", "Error-Prone Translesion DNA Polymerases Fueling DTP Escape", "slate_blue", "terracotta", {"phase": "relapse"}),
        ("dtp_bcl2_mcl1_bh3_mimetic", "BH3-Mimetic (BCL-2/BCL-xL/MCL-1) Eradication of DTPs", "sage_teal", "dusty_plum", {"phase": "selection"}),
        ("dtp_hdac_kdm5_epigenetic_hit", "Epigenetic KDM5/HDAC Inhibitor Collapsing DTP Chromatin", "dusty_plum", "sage_teal", {"phase": "dormancy"}),
        ("dtp_yap_tead_persister_block", "TEAD/YAP Inhibition Preventing DTP Outgrowth & Relapse", "slate_blue", "sage_teal", {"phase": "relapse"}),
        ("dtp_net_awaken_relapse_wave", "Inflammatory Awakening of Dormant Persisters to Relapse", "terracotta", "muted_ochre", {"phase": "relapse"}),
    ]))

    # 30. Synthetic Lethality (BRCA1/2 HRD + PARP Trapping) (25)
    specs.extend(_pack("synthetic_lethality_parp", "dna-rna-crispr", ["synthetic-lethality", "parp-trapping", "brca", "hrd"], ["GO:0000724", "NCIT:C173977"], [
        ("sl_parp1_trapping_fork_dsb", "PARP1/2-Inhibitor Trapping on SSB Causing Fork Collapse", "slate_blue", "terracotta", {"mode": "parp_trap"}),
        ("sl_brca1_hrd_parpi_lethal", "BRCA1-Deficient HRD Synthetic Lethality with PARP Trapping", "terracotta", "slate_blue", {"mode": "parp_trap"}),
        ("sl_brca2_rad51_fork_collapse", "BRCA2/RAD51 Loss Leaving Trapped PARP Forks Unprotected", "dusty_plum", "terracotta", {"mode": "parp_trap"}),
        ("sl_parp1_selective_sparing", "Next-Gen PARP1-Selective Inhibitor Sparing PARP2 Marrow", "sage_teal", "slate_blue", {"mode": "parp_trap"}),
        ("sl_palb2_rad51c_hrd_panel", "PALB2 / RAD51C / RAD51D HRD Synthetic Lethality", "slate_blue", "muted_ochre", {"mode": "parp_trap"}),
        ("sl_ssdna_gap_accumulation", "PARPi-Induced Okazaki/Post-Replicative ssDNA Gap Lethality", "muted_ochre", "terracotta", {"mode": "parp_trap"}),
        ("sl_cgas_sting_parpi_icb", "PARPi Micronuclei Activating cGAS-STING + Anti-PD-L1 Synergy", "sage_teal", "terracotta", {"mode": "parp_trap"}),
        ("sl_polq_microhomology_mmej", "POLQ (Pol-Theta) MMEJ Synthetic Lethality in BRCA-Null Tumors", "dusty_plum", "sage_teal", {"mode": "parp_trap"}),
        ("sl_genetic_2x2_interaction", "Canonical 2x2 Genetic Synthetic Lethality Viability Matrix", "slate_blue", "terracotta", {"mode": "sl_matrix"}),
        ("sl_mtap_del_prmt5_mta_coop", "MTAP-Deletion / MTA-Cooperative PRMT5 Synthetic Lethality", "dusty_plum", "sage_teal", {"mode": "sl_matrix"}),
        ("sl_mtap_del_mat2a_sam_drop", "MTAP-Deletion / MAT2A SAM-Depletion Synthetic Lethality", "muted_ochre", "slate_blue", {"mode": "sl_matrix"}),
        ("sl_wrn_helicase_msi_high", "WRN RecQ-Helicase Synthetic Lethality in MSI-H Cancers", "sage_teal", "terracotta", {"mode": "sl_matrix"}),
        ("sl_smarca4_smarca2_paralog", "SMARCA4-Mutant / SMARCA2 Degrader Paralog Synthetic Lethality", "slate_blue", "dusty_plum", {"mode": "sl_matrix"}),
        ("sl_arid1a_ezh2_atr_lethal", "ARID1A-Deficient Synthetic Lethality with EZH2 / ATR Block", "terracotta", "muted_ochre", {"mode": "sl_matrix"}),
        ("sl_rb1_loss_aurora_a_plk1", "RB1-Loss Synthetic Lethality with Aurora-A / CHK1 Inhibition", "dusty_plum", "muted_ochre", {"mode": "sl_matrix"}),
        ("sl_p53_loss_wee1_g2_abrog", "TP53-Null G1-Loss Synthetic Lethality with WEE1 G2 Override", "terracotta", "slate_blue", {"mode": "sl_matrix"}),
        ("sl_kras_mutant_shoc2_shp2", "KRAS-Mutant Synthetic Lethality with SHP2/SOS1 Co-Target", "sage_teal", "muted_ochre", {"mode": "sl_matrix"}),
        ("sl_vhl_loss_hif2a_cdk4_6", "VHL-Deficient Renal Cancer Synthetic Lethality Axis", "slate_blue", "sage_teal", {"mode": "sl_matrix"}),
        ("sl_fork_degradation_mre11", "MRE11 Nascent-Strand Resection at Unprotected BRCA2 Forks", "terracotta", "slate_blue", {"mode": "fork_collapse"}),
        ("sl_shieldin_53bp1_parpi_res", "53BP1/Shieldin Loss Restoring End-Resection & PARPi Resistance", "lab_graphite", "terracotta", {"mode": "fork_collapse"}),
        ("sl_parg_loss_parpi_resistance", "PARG Loss Preserving PARylation & Blunting PARP Trapping", "muted_ochre", "dusty_plum", {"mode": "fork_collapse"}),
        ("sl_brca_reversion_frame_rest", "In-Frame BRCA1/2 Reversion Restoring Homologous Recombination", "sage_teal", "lab_graphite", {"mode": "fork_collapse"}),
        ("sl_usp1_pcna_ub_brca1_vuln", "USP1 Deubiquitinase Inhibition Synthetic Lethal in BRCA1-Mut", "dusty_plum", "slate_blue", {"mode": "fork_collapse"}),
        ("sl_pkmyt1_ccne1_amp_lethal", "CCNE1-Amplified Synthetic Lethality with PKMYT1 Inhibition", "terracotta", "sage_teal", {"mode": "fork_collapse"}),
        ("sl_hrd_genomic_scar_loh_lst", "HRD Genomic Scar (LOH + TAI + LST) Biomarker Signature", "slate_blue", "terracotta", {"mode": "fork_collapse"}),
    ]))

    # 31. DNA Damage Response, Replication Stress & MSI/TMB (25)
    specs.extend(_pack("ddr_replication_stress", "dna-rna-crispr", ["ddr", "replication-stress", "atr-chk1", "msi", "cin"], ["GO:0006974", "GO:0006281"], [
        ("ddr_rpa_ssdna_atr_chk1_axis", "RPA-Coated ssDNA Activating ATR-CHK1 Replication Checkpoint", "slate_blue", "terracotta", {"mode": "atr_chk1"}),
        ("ddr_wee1_cdk1_g2m_brake", "WEE1 Inhibitory Phosphorylation of CDK1 Enforcing G2/M Arrest", "dusty_plum", "terracotta", {"mode": "atr_chk1"}),
        ("ddr_atr_inhibitor_mitotic_cat", "ATR Inhibition Forcing Premature Mitotic Catastrophe", "terracotta", "sage_teal", {"mode": "atr_chk1"}),
        ("ddr_chk1_inhibitor_origin_fire", "CHK1 Inhibition Causing Unscheduled Origin Firing & RPA Exhaust", "muted_ochre", "terracotta", {"mode": "atr_chk1"}),
        ("ddr_atm_chk2_p53_dsb_axis", "ATM-CHK2-p53 Double-Strand Break Signaling Cascade", "slate_blue", "sage_teal", {"mode": "atr_chk1"}),
        ("ddr_dnapk_nhej_ku70_ku80", "Ku70/Ku80-DNA-PKcs Non-Homologous End Joining (NHEJ)", "sage_teal", "slate_blue", {"mode": "atr_chk1"}),
        ("ddr_ccne1_myc_oncogene_stress", "MYC / Cyclin-E Oncogene-Induced Replication Stress", "terracotta", "muted_ochre", {"mode": "atr_chk1"}),
        ("ddr_rloop_transcription_clash", "R-Loop Transcription-Replication Collision Fork Stalling", "dusty_plum", "muted_ochre", {"mode": "atr_chk1"}),
        ("ddr_rad51_foci_hr_competence", "Functional RAD51 Nuclear Foci Homologous Recombination Assay", "sage_teal", "dusty_plum", {"mode": "atr_chk1"}),
        ("ddr_msi_h_dinucleotide_slip", "Microsatellite Instability (MSI-H) Polymerase Slippage Loop", "slate_blue", "terracotta", {"mode": "msi_slippage"}),
        ("ddr_mmr_mlh1_msh2_deficiency", "Mismatch Repair Deficiency (dMMR: MLH1/MSH2/MSH6/PMS2)", "terracotta", "dusty_plum", {"mode": "msi_slippage"}),
        ("ddr_frameshift_neoantigen_load", "MSI-H Indel Frameshift Generating High-Quality Neoantigens", "sage_teal", "terracotta", {"mode": "msi_slippage"}),
        ("ddr_pole_pold1_ultramutator", "POLE/POLD1 Exonuclease Proofreading Ultramutator Phenotype", "dusty_plum", "sage_teal", {"mode": "msi_slippage"}),
        ("ddr_ta_repeat_wrn_cruciform", "Expanded (TA)n Repeat Cruciforms Requiring WRN Resolution", "muted_ochre", "terracotta", {"mode": "msi_slippage"}),
        ("ddr_tmb_high_mutational_sig", "Tumor Mutational Burden (TMB-High) Hypermutation Profile", "slate_blue", "muted_ochre", {"mode": "msi_slippage"}),
        ("ddr_lynch_syndrome_germline", "Lynch Syndrome Germline dMMR Hereditary Cancer Signature", "dusty_plum", "slate_blue", {"mode": "msi_slippage"}),
        ("ddr_cin_micronucleus_rupture", "Chromosomal Instability (CIN) Ruptured Micronucleus", "slate_blue", "terracotta", {"mode": "micronucleus_cin"}),
        ("ddr_lagging_anaphase_bridge", "Anaphase Lagging Chromosome & Chromatin Bridge Breakage", "terracotta", "dusty_plum", {"mode": "micronucleus_cin"}),
        ("ddr_chromothripsis_shatter", "Micronuclear Chromothripsis Catastrophic Shattering", "dusty_plum", "terracotta", {"mode": "micronucleus_cin"}),
        ("ddr_bfb_telomere_crisis", "Breakage-Fusion-Bridge (BFB) Telomere Crisis Cycle", "muted_ochre", "terracotta", {"mode": "micronucleus_cin"}),
        ("ddr_alt_telomere_atrx_daxx", "ATRX/DAXX-Loss Alternative Lengthening of Telomeres (ALT)", "sage_teal", "dusty_plum", {"mode": "micronucleus_cin"}),
        ("ddr_cin_cgas_nfkb_metastasis", "Chronic CIN cGAS-STING Non-Canonical NF-kB Metastasis", "terracotta", "slate_blue", {"mode": "micronucleus_cin"}),
        ("ddr_enpp1_cin_immune_evasion", "CIN-High Tumor ENPP1 Hydrolyzing cGAMP to Evade Immunity", "lab_graphite", "terracotta", {"mode": "micronucleus_cin"}),
        ("ddr_aneuploidy_spindle_check", "Spindle Assembly Checkpoint (MPS1/KIF18A) Aneuploidy Stress", "slate_blue", "sage_teal", {"mode": "micronucleus_cin"}),
        ("ddr_base_excision_mutyh_sig", "Oxidative 8-oxoG BER Deficiency (MUTYH/NTHL1) Signature", "muted_ochre", "slate_blue", {"mode": "msi_slippage"}),
    ]))

    # 32. Oncogenic RTK Dimerization & Kinase Modules (25)
    specs.extend(_pack("oncogenic_rtk_module", "receptors-membranes", ["rtk", "egfr", "her2", "met", "alk", "tki"], ["GO:0004714", "GO:0007169"], [
        ("rtk_egfr_l858r_ex19del_dimer", "Oncogenic EGFR (L858R / Exon19del) Active Homodimer", "slate_blue", "terracotta", {"mode": "ligand_dimer"}),
        ("rtk_her2_her3_heterodimer", "HER2/HER3 Potent PI3K-Coupled Oncogenic Heterodimer", "dusty_plum", "terracotta", {"mode": "ligand_dimer"}),
        ("rtk_met_exon14_skip_amp", "MET Exon-14 Skipping & Amplification Stabilized Dimer", "sage_teal", "muted_ochre", {"mode": "ligand_dimer"}),
        ("rtk_fgfr2_fgfr3_activating", "FGFR2/FGFR3 Ligand-Independent Oncogenic Dimerization", "muted_ochre", "terracotta", {"mode": "ligand_dimer"}),
        ("rtk_vegfr2_kdr_angiogenic", "VEGFR2 (KDR) Endothelial Angiogenic Receptor Dimer", "terracotta", "muted_ochre", {"mode": "ligand_dimer"}),
        ("rtk_pdgfra_kit_gist_mutant", "KIT / PDGFRA Exon-11/18 Mutant Constitutive Dimer", "slate_blue", "muted_ochre", {"mode": "ligand_dimer"}),
        ("rtk_axl_gas6_emt_bypass", "AXL/GAS6 Bypass RTK Driving EMT & TKI Resistance", "dusty_plum", "sage_teal", {"mode": "ligand_dimer"}),
        ("rtk_flt3_itd_aml_dimer", "FLT3-ITD Juxtamembrane Mutant Dimer in Acute Leukemia", "terracotta", "slate_blue", {"mode": "ligand_dimer"}),
        ("rtk_igf1r_insr_hybrid_dimer", "IGF-1R / Insulin-Receptor Hybrid Metabolic Growth Dimer", "sage_teal", "slate_blue", {"mode": "ligand_dimer"}),
        ("rtk_egfr_3rd_gen_covalent_tki", "3rd-Gen Mutant-Selective Covalent EGFR TKI (C797 Binding)", "sage_teal", "terracotta", {"mode": "tki_block"}),
        ("rtk_egfr_4th_gen_allosteric", "4th-Gen Allosteric EGFR Inhibitor Overcoming C797S", "slate_blue", "terracotta", {"mode": "tki_block"}),
        ("rtk_egfr_ex20ins_selective", "EGFR/HER2 Exon-20 Insertion Selective Kinase Inhibitor", "dusty_plum", "terracotta", {"mode": "tki_block"}),
        ("rtk_her2_reversible_tki_cns", "CNS-Penetrant Selective HER2 Tyrosine Kinase Inhibitor", "sage_teal", "dusty_plum", {"mode": "tki_block"}),
        ("rtk_met_type1b_selective_tki", "Type-Ib Selective MET Kinase Inhibitor Blocking Bypass", "muted_ochre", "terracotta", {"mode": "tki_block"}),
        ("rtk_alk_macrocyclic_lorlat", "Macrocyclic Next-Gen ALK/ROS1 Inhibitor Overcoming G1202R", "slate_blue", "sage_teal", {"mode": "tki_block"}),
        ("rtk_ret_selective_gatekeeper", "Selective RET Kinase Inhibitor Sparing VEGFR2 Toxicity", "dusty_plum", "sage_teal", {"mode": "tki_block"}),
        ("rtk_ntrk_solvent_front_tki", "Next-Gen TRK Inhibitor Overcoming Solvent-Front Mutations", "muted_ochre", "sage_teal", {"mode": "tki_block"}),
        ("rtk_fgfr_covalent_gatekeep", "Covalent FGFR1-4 Inhibitor Blocking Gatekeeper Escape", "terracotta", "slate_blue", {"mode": "tki_block"}),
        ("rtk_eml4_alk_coiled_fusion", "EML4-ALK Coiled-Coil Constitutive Oncogenic Fusion Dimer", "slate_blue", "dusty_plum", {"mode": "fusion_constitutive"}),
        ("rtk_kif5b_ret_fusion_kinase", "KIF5B-RET / CCDC6-RET Constitutive Fusion Kinase", "dusty_plum", "terracotta", {"mode": "fusion_constitutive"}),
        ("rtk_cd74_ros1_fusion_driver", "CD74-ROS1 Oncogenic Fusion Kinase Signaling Module", "sage_teal", "terracotta", {"mode": "fusion_constitutive"}),
        ("rtk_etv6_ntrk3_fusion_driver", "ETV6-NTRK3 Tissue-Agnostic Oncogenic Fusion Kinase", "muted_ochre", "terracotta", {"mode": "fusion_constitutive"}),
        ("rtk_fgfr3_tacc3_fusion_glioma", "FGFR3-TACC3 Coiled-Coil Oncogenic Fusion Dimer", "terracotta", "muted_ochre", {"mode": "fusion_constitutive"}),
        ("rtk_nrg1_fusion_her3_activate", "NRG1 Gene Fusion Constitutively Activating HER2/HER3", "slate_blue", "sage_teal", {"mode": "fusion_constitutive"}),
        ("rtk_bispecific_egfr_met_deg", "EGFR x MET Bispecific Antibody Driving Receptor Degradation", "sage_teal", "muted_ochre", {"mode": "tki_block"}),
    ]))

    # 33. RAS-RAF-MEK-ERK MAPK Cascade (25)
    specs.extend(_pack("ras_raf_mek_erk_cascade", "signaling-arrows", ["ras", "kras", "braf", "mek", "erk", "mapk"], ["GO:0000165", "GO:0070371"], [
        ("mapk_canonical_ras_raf_erk", "Canonical RAS-RAF-MEK-ERK Oncogenic Proliferation Cascade", "slate_blue", "terracotta", {"mode": "cascade"}),
        ("mapk_kras_gtp_on_state_drive", "GTP-Locked Oncogenic KRAS (G12D/G12V/G13D) Hyper-Signaling", "terracotta", "muted_ochre", {"mode": "cascade"}),
        ("mapk_nras_q61r_melanoma_axis", "NRAS Q61R/Q61K Melanoma MAPK Signaling Cascade", "dusty_plum", "terracotta", {"mode": "cascade"}),
        ("mapk_hras_farnesyl_tipifarnib", "HRAS Farnesyltransferase-Dependent Membrane Anchoring", "sage_teal", "terracotta", {"mode": "cascade"}),
        ("mapk_nf1_gap_loss_ras_active", "NF1 RasGAP Tumor-Suppressor Loss Driving Persistent RAS-GTP", "muted_ochre", "terracotta", {"mode": "cascade"}),
        ("mapk_shp2_sos1_gef_exchange", "SHP2/GRB2/SOS1 Guanine-Nucleotide Exchange Activating RAS", "slate_blue", "sage_teal", {"mode": "cascade"}),
        ("mapk_erk_dusp_spry_feedback", "ERK-Induced DUSP/SPRY Negative Feedback Loop & Rebound", "dusty_plum", "slate_blue", {"mode": "cascade"}),
        ("mapk_erk_myc_ccnd1_nucleus", "Nuclear ERK1/2 Stabilizing MYC & Driving Cyclin-D1 Entry", "terracotta", "slate_blue", {"mode": "cascade"}),
        ("mapk_kras_g12c_off_covalent", "KRAS G12C Covalent Switch-II Pocket GDP-Off Inhibitor", "sage_teal", "terracotta", {"mode": "kras_g12c"}),
        ("mapk_kras_g12d_noncovalent", "KRAS G12D Selective Non-Covalent Switch-II Inhibitor", "slate_blue", "terracotta", {"mode": "kras_g12c"}),
        ("mapk_ras_on_tricomplex_cypa", "RAS(ON) Tri-Complex Cyclophilin-A Steric Blocker (Pan-RAS)", "dusty_plum", "sage_teal", {"mode": "kras_g12c"}),
        ("mapk_pan_kras_switch2_inhib", "Pan-KRAS Wild-Type & Mutant Switch-II Pocket Inhibitor", "sage_teal", "slate_blue", {"mode": "kras_g12c"}),
        ("mapk_sos1_kras_ppi_blocker", "SOS1-KRAS Protein-Protein Interaction Inhibitor", "muted_ochre", "sage_teal", {"mode": "kras_g12c"}),
        ("mapk_shp2_allosteric_glue", "Allosteric SHP2 Phosphatase Inhibitor Blunting RTK-to-RAS", "slate_blue", "muted_ochre", {"mode": "kras_g12c"}),
        ("mapk_kras_protac_degrader", "KRAS-Targeted PROTAC Ubiquitin-Proteasome Degrader", "dusty_plum", "terracotta", {"mode": "kras_g12c"}),
        ("mapk_g12c_egfr_rebound_combo", "KRAS G12C + Anti-EGFR Vertical Blockade Suppressing Rebound", "sage_teal", "muted_ochre", {"mode": "kras_g12c"}),
        ("mapk_braf_v600e_monomer_c1", "Class-I BRAF V600E RAS-Independent Constitutive Monomer", "terracotta", "slate_blue", {"mode": "cascade"}),
        ("mapk_braf_class2_const_dimer", "Class-II BRAF Constitutive Oncogenic Homodimer", "dusty_plum", "terracotta", {"mode": "raf_dimer_paradox"}),
        ("mapk_braf_class3_craf_hetero", "Class-III Kinase-Dead BRAF Amplifying RAS-CRAF Heterodimer", "muted_ochre", "terracotta", {"mode": "raf_dimer_paradox"}),
        ("mapk_paradoxical_raf_transact", "Type-I BRAF Inhibitor Paradoxical CRAF Transactivation", "terracotta", "dusty_plum", {"mode": "raf_dimer_paradox"}),
        ("mapk_pan_raf_paradox_breaker", "Type-II Pan-RAF / Paradox-Breaker Dimer Inhibitor", "sage_teal", "dusty_plum", {"mode": "raf_dimer_paradox"}),
        ("mapk_raf_mek_molecular_clamp", "RAF-MEK Molecular Clamp Locking Inactive Complex", "slate_blue", "sage_teal", {"mode": "raf_dimer_paradox"}),
        ("mapk_braf_mek_vertical_combo", "Dual BRAF + MEK1/2 Vertical MAPK Pathway Inhibition", "sage_teal", "slate_blue", {"mode": "raf_dimer_paradox"}),
        ("mapk_erk1_2_direct_inhibitor", "Direct ATP-Competitive ERK1/2 Inhibitor Overcoming MEK Escape", "dusty_plum", "sage_teal", {"mode": "kras_g12c"}),
        ("mapk_kras_g12c_secondary_y96", "Secondary KRAS Y96D/H95Q Switch-II Pocket Resistance", "lab_graphite", "terracotta", {"mode": "raf_dimer_paradox"}),
    ]))

    # 34. PI3K-AKT-mTORC1/2 Module & PTEN Brake (25)
    specs.extend(_pack("pi3k_akt_mtor_module", "signaling-arrows", ["pi3k", "akt", "mtor", "pten", "metabolism"], ["GO:0014065", "GO:0031929"], [
        ("pi3k_pten_loss_pip3_surge", "PTEN Tumor-Suppressor Loss Driving PIP3-AKT-mTORC1 Surge", "slate_blue", "terracotta", {"mode": "active_pten_loss"}),
        ("pi3k_pik3ca_h1047r_e545k", "PIK3CA (E545K / H1047R) Activating p110-Alpha Signaling", "terracotta", "muted_ochre", {"mode": "active_pten_loss"}),
        ("pi3k_pik3r1_p85_disinhibit", "PIK3R1 (p85a) Truncation Releasing p110 Catalytic Brake", "dusty_plum", "terracotta", {"mode": "active_pten_loss"}),
        ("pi3k_akt1_e17k_ph_membrane", "AKT1 E17K PH-Domain Constitutive Membrane Recruitment", "slate_blue", "dusty_plum", {"mode": "active_pten_loss"}),
        ("pi3k_pdk1_mtorc2_dual_akt_p", "PDK1 (T308) & mTORC2 (S473) Dual AKT Phosphorylation", "muted_ochre", "terracotta", {"mode": "active_pten_loss"}),
        ("pi3k_tsc1_tsc2_loss_rheb", "TSC1/TSC2 Loss Constitutively Activating RHEB-mTORC1", "terracotta", "sage_teal", {"mode": "active_pten_loss"}),
        ("pi3k_mtorc1_s6k1_4ebp1_trans", "mTORC1 Phosphorylating S6K1 & 4E-BP1 Driving Translation", "slate_blue", "muted_ochre", {"mode": "active_pten_loss"}),
        ("pi3k_akt_foxo_gsk3b_survival", "AKT Inactivation of FOXO3a/BAD/GSK3b Blocking Apoptosis", "dusty_plum", "muted_ochre", {"mode": "active_pten_loss"}),
        ("pi3k_pten_intact_pip3_brake", "Intact PTEN Lipid Phosphatase Reversing PIP3 to PIP2", "sage_teal", "slate_blue", {"mode": "pten_intact"}),
        ("pi3k_inpp4b_pip2_tumor_brake", "INPP4B Phosphatase Braking PI3K-AKT Membrane Lipid Pool", "slate_blue", "sage_teal", {"mode": "pten_intact"}),
        ("pi3k_lkb1_ampk_tsc2_brake", "LKB1-AMPK Energy-Stress Activation of TSC2 Braking mTORC1", "sage_teal", "muted_ochre", {"mode": "pten_intact"}),
        ("pi3k_s6k1_irs1_feedback_loop", "mTORC1-S6K1 Negative Feedback Downregulating IRS1/RTKs", "dusty_plum", "sage_teal", {"mode": "pten_intact"}),
        ("pi3k_pten_nuclear_genome_stab", "Nuclear PTEN Preserving Chromosomal & RAD51 Stability", "muted_ochre", "sage_teal", {"mode": "pten_intact"}),
        ("pi3k_pik3ca_mutant_selective", "Mutant-Selective Allosteric PI3K-Alpha Inhibitor (Glucose-Sparing)", "sage_teal", "terracotta", {"mode": "mtor_inhib"}),
        ("pi3k_p110a_insulin_feedback", "PI3K-Alpha Inhibition Hyperglycemia & Insulin Feedback Loop", "muted_ochre", "terracotta", {"mode": "mtor_inhib"}),
        ("pi3k_p110b_pten_null_depend", "PTEN-Null Tumor Selective Dependency on PI3K-Beta (p110b)", "slate_blue", "terracotta", {"mode": "mtor_inhib"}),
        ("pi3k_p110d_bcell_malignancy", "PI3K-Delta (p110d) BCR Survival Axis in B-Cell Lymphoma", "dusty_plum", "terracotta", {"mode": "mtor_inhib"}),
        ("pi3k_akt_catalytic_allosteric", "Pan-AKT Kinase Inhibitor Blocking Downstream mTORC1", "sage_teal", "slate_blue", {"mode": "mtor_inhib"}),
        ("pi3k_rapalog_fkbp12_mtorc1", "Allosteric Rapalog-FKBP12 Partial Inhibition of mTORC1", "slate_blue", "sage_teal", {"mode": "mtor_inhib"}),
        ("pi3k_dual_mtorc1_2_atp_inhib", "ATP-Competitive Dual mTORC1/mTORC2 Catalytic Inhibitor", "dusty_plum", "sage_teal", {"mode": "mtor_inhib"}),
        ("pi3k_bisteric_mtorc1_select", "Bi-Steric mTORC1-Selective Inhibitor Blocking 4E-BP1", "sage_teal", "dusty_plum", {"mode": "mtor_inhib"}),
        ("pi3k_rag_gtpase_lysosome_aa", "Lysosomal Amino-Acid Sensing Rag-GTPase Recruiting mTORC1", "muted_ochre", "slate_blue", {"mode": "active_pten_loss"}),
        ("pi3k_srebp1_lipogenesis_mtor", "mTORC1-SREBP1 Driving De Novo Tumor Lipogenesis", "terracotta", "dusty_plum", {"mode": "active_pten_loss"}),
        ("pi3k_pten_loss_icb_resistance", "PTEN-Loss PI3K-AKT Activation Driving Anti-PD-1 Resistance", "terracotta", "lab_graphite", {"mode": "active_pten_loss"}),
        ("pi3k_akt_er_breast_co_target", "AKT/PI3K-Alpha + Endocrine Co-Targeting in HR+ Breast Cancer", "sage_teal", "muted_ochre", {"mode": "mtor_inhib"}),
    ]))

    # 35. TIL Extraction, Ex Vivo Expansion & Adoptive Reinfusion (25)
    specs.extend(_pack("til_therapy_workflow", "clinical-medical", ["til-therapy", "adoptive-cell-therapy", "il-2", "solid-tumor"], ["NCIT:C12543", "CL:0000625"], [
        ("til_autologous_end_to_end", "Autologous TIL Therapy Workflow (Resect -> Expand -> Infuse)", "slate_blue", "sage_teal", {"stage": "full_loop"}),
        ("til_melanoma_fda_paradigm", "Unresectable Melanoma Autologous TIL Adoptive Transfer", "terracotta", "sage_teal", {"stage": "full_loop"}),
        ("til_fragment_digestion_pre_rep", "Tumor Fragment & Enzymatic Digest Pre-REP TIL Isolation", "dusty_plum", "sage_teal", {"stage": "full_loop"}),
        ("til_neoantigen_selected_til", "Neoantigen-Reactive Clonotype-Selected TIL Manufacturing", "slate_blue", "muted_ochre", {"stage": "full_loop"}),
        ("til_cd137_pd1_reactive_sort", "PD-1+/CD137+ (4-1BB) Tumor-Reactive TIL Enrichment", "sage_teal", "terracotta", {"stage": "full_loop"}),
        ("til_lymphodepletion_cy_flu", "Cyclophosphamide/Fludarabine Lymphodepletion Prior to TIL", "muted_ochre", "slate_blue", {"stage": "full_loop"}),
        ("til_high_dose_il2_support", "Post-Infusion Systemic IL-2 Supporting In Vivo TIL Persistence", "slate_blue", "terracotta", {"stage": "full_loop"}),
        ("til_young_til_short_culture", "Short-Culture 'Young TIL' Preserving Telomeres & CD27/CD28", "sage_teal", "slate_blue", {"stage": "full_loop"}),
        ("til_rep_anti_cd3_feeder_flask", "Rapid Expansion Protocol (REP) with OKT3, IL-2 & Feeders", "slate_blue", "sage_teal", {"stage": "rep_bioreactor"}),
        ("til_closed_g_rex_bioreactor", "Closed Gas-Permeable Bioreactor Scaling to 10^10-10^11 TILs", "sage_teal", "muted_ochre", {"stage": "rep_bioreactor"}),
        ("til_il7_il15_il21_stem_exp", "IL-7/IL-15/IL-21 Cytokine Cocktail Enriching Stem-Memory TILs", "dusty_plum", "sage_teal", {"stage": "rep_bioreactor"}),
        ("til_akt_inhibitor_tscm_lock", "Ex Vivo AKT Inhibition Preserving TCF1+ Stem-Like TILs", "slate_blue", "dusty_plum", {"stage": "rep_bioreactor"}),
        ("til_potassium_stemness_cult", "High-Potassium Ex Vivo Conditioning Preserving TIL Stemness", "muted_ochre", "sage_teal", {"stage": "rep_bioreactor"}),
        ("til_crispr_cish_ko_enhanced", "CRISPR CISH-Knockout Hyper-Reactive Neoantigen TILs", "terracotta", "sage_teal", {"stage": "rep_bioreactor"}),
        ("til_membrane_bound_il15_arm", "Membrane-Bound IL-15 Armored IL-2-Independent TILs", "sage_teal", "terracotta", {"stage": "rep_bioreactor"}),
        ("til_tcr_repertoire_qc_release", "Clonality & IFN-Gamma Potency Release QC of TIL Product", "slate_blue", "muted_ochre", {"stage": "rep_bioreactor"}),
        ("til_solid_tumor_homing_lysis", "Reinfused Polyclonal TILs Homing to & Lysing Solid Tumor", "terracotta", "sage_teal", {"stage": "infusion_homing"}),
        ("til_polyclonal_escape_prevent", "Polyclonal Multi-Neoantigen TIL Coverage Preventing Escape", "slate_blue", "sage_teal", {"stage": "infusion_homing"}),
        ("til_nsclc_cervical_solid_act", "Epithelial Solid-Tumor (NSCLC/Cervical/HNSCC) TIL Killing", "dusty_plum", "sage_teal", {"stage": "infusion_homing"}),
        ("til_plus_anti_pd1_combo", "TIL Infusion Combined with Anti-PD-1 Preventing Exhaustion", "sage_teal", "terracotta", {"stage": "infusion_homing"}),
        ("til_cd4_helper_mhc2_killing", "Neoantigen-Specific CD4+ Helper TILs Mediating Regression", "muted_ochre", "sage_teal", {"stage": "infusion_homing"}),
        ("til_peripheral_blood_pbl_tcr", "Circulating Neoantigen-Reactive Blood T-Cell Isolation", "slate_blue", "dusty_plum", {"stage": "infusion_homing"}),
        ("til_tcr_engineered_tcr_t", "Cloned Neoantigen-Specific TCR-T Cell Adoptive Transfer", "dusty_plum", "slate_blue", {"stage": "infusion_homing"}),
        ("til_cryopreserved_vein_to_vein", "Cryopreserved Centralized TIL Manufacturing Logistics", "lab_graphite", "sage_teal", {"stage": "full_loop"}),
        ("til_cd39_neg_cd69_neg_stem", "CD39-/CD69- Stem-Like TIL Subset Driving Durable CR", "sage_teal", "slate_blue", {"stage": "infusion_homing"}),
    ]))

    # 36. Personalized Neoantigen Vaccine & cDC1 Cross-Priming (25)
    specs.extend(_pack("neoantigen_vaccine_priming", "cells-immune", ["neoantigen-vaccine", "mrna-vaccine", "cdc1", "cross-priming"], ["GO:0002474", "NCIT:C132303"], [
        ("neovax_mrna_lnp_polyepitope", "Personalized Multi-Epitope Neoantigen mRNA-LNP Vaccine", "slate_blue", "sage_teal", {"fmt": "mrna_lnp"}),
        ("neovax_wes_rna_hla_pipeline", "Tumor WES/RNA-Seq HLA-Binding Neoantigen Selection to LNP", "dusty_plum", "sage_teal", {"fmt": "mrna_lnp"}),
        ("neovax_adjuvant_melanoma_pd1", "Adjuvant mRNA Neoantigen Vaccine + Anti-PD-1 Recurrence Cut", "sage_teal", "terracotta", {"fmt": "mrna_lnp"}),
        ("neovax_pdac_iv_lipoplex_mrna", "Intravenous Lipoplex mRNA Neoantigen Vaccine in PDAC", "terracotta", "sage_teal", {"fmt": "mrna_lnp"}),
        ("neovax_self_amplifying_sa_rna", "Self-Amplifying RNA (saRNA) Neoantigen Vaccine Construct", "slate_blue", "muted_ochre", {"fmt": "mrna_lnp"}),
        ("neovax_circular_rna_neoant", "Circular RNA (circRNA) Durable Neoantigen Vaccine Payload", "dusty_plum", "muted_ochre", {"fmt": "mrna_lnp"}),
        ("neovax_shared_kras_driver_vax", "Off-the-Shelf Shared KRAS G12D/G12V Driver mRNA Vaccine", "sage_teal", "slate_blue", {"fmt": "mrna_lnp"}),
        ("neovax_frameshift_msi_vax", "Shared MSI-H Frameshift Neoantigen Vaccine Construct", "muted_ochre", "sage_teal", {"fmt": "mrna_lnp"}),
        ("neovax_slp_synthetic_peptide", "Synthetic Long Peptide (SLP) Neoantigen + Poly-ICLC Adjuvant", "slate_blue", "terracotta", {"fmt": "peptide_slp"}),
        ("neovax_amphiphile_albumin_ln", "Lymph-Node-Homing Albumin-Hitchhiking Amphiphile Peptide Vax", "sage_teal", "terracotta", {"fmt": "peptide_slp"}),
        ("neovax_proteasome_tap_mhc1", "Immunoproteasome & TAP Processing of SLP onto MHC-I", "dusty_plum", "terracotta", {"fmt": "peptide_slp"}),
        ("neovax_cryptic_splice_neoant", "Alternative-Splicing & Cryptic-ORF Non-Canonical Neoantigen", "muted_ochre", "terracotta", {"fmt": "peptide_slp"}),
        ("neovax_fusion_junction_pept", "Oncogenic Gene-Fusion Junction Neoantigen Peptide", "terracotta", "slate_blue", {"fmt": "peptide_slp"}),
        ("neovax_erv_dark_genome_pept", "Endogenous Retrovirus (ERV) Shared Tumor Antigen Peptide", "dusty_plum", "slate_blue", {"fmt": "peptide_slp"}),
        ("neovax_tlr3_tlr9_adjuvant_mix", "TLR3/TLR9/STING Adjuvanted Peptide Neoantigen Formulation", "sage_teal", "muted_ochre", {"fmt": "peptide_slp"}),
        ("neovax_cdc1_cross_priming_ln", "Lymph-Node cDC1 (XCR1+/CLEC9A+) Cross-Priming Naive CD8+ T", "slate_blue", "sage_teal", {"fmt": "dc_priming"}),
        ("neovax_cd4_help_cd40_license", "Neoantigen CD4+ T-Cell Help Licensing cDC1 via CD40L-CD40", "sage_teal", "terracotta", {"fmt": "dc_priming"}),
        ("neovax_epitope_spreading_wave", "Vaccine-Triggered Antigen/Epitope Spreading Against Tumor", "dusty_plum", "sage_teal", {"fmt": "dc_priming"}),
        ("neovax_de_novo_tcr_clonotypes", "De Novo Polyfunctional Neoantigen-Specific CD8+ Expansion", "slate_blue", "muted_ochre", {"fmt": "dc_priming"}),
        ("neovax_prime_boost_het_viral", "Heterologous ChAd/saRNA Prime-Boost Neoantigen Regimen", "terracotta", "sage_teal", {"fmt": "dc_priming"}),
        ("neovax_ex_vivo_dc_pulsed_vax", "Autologous Neoantigen-Pulsed Mature Dendritic Cell Vaccine", "muted_ochre", "sage_teal", {"fmt": "dc_priming"}),
        ("neovax_in_situ_flt3l_tlr_vax", "In Situ Vaccination (Flt3L + Radiotherapy + TLR3 Agonist)", "sage_teal", "dusty_plum", {"fmt": "dc_priming"}),
        ("neovax_cold_tumor_priming", "Neoantigen Vaccine Converting Cold Desert TME to Inflamed", "terracotta", "slate_blue", {"fmt": "dc_priming"}),
        ("neovax_memory_tcm_surveil", "Durable Central-Memory Neoantigen T-Cell Surveillance", "slate_blue", "sage_teal", {"fmt": "dc_priming"}),
        ("neovax_personalized_dna_ep", "Electroporated Poly-Neoantigen Plasmid DNA Vaccine", "dusty_plum", "terracotta", {"fmt": "mrna_lnp"}),
    ]))

    # 37. Radiopharmaceutical Targeted Alpha/Beta Conjugates (25)
    specs.extend(_pack("radiopharma_conjugate", "proteins-molecules", ["radiopharmaceutical", "theranostics", "alpha-emitter", "beta-emitter", "dota"], ["NCIT:C1909", "NCIT:C15313"], [
        ("rlt_ac225_psma_alpha_conj", "Targeted Alpha Conjugate (Ac-225 DOTA-PSMA) High-LET Track", "slate_blue", "terracotta", {"emitter": "alpha"}),
        ("rlt_pb212_sstr2_alpha_conj", "Pb-212 Alpha-Emitting SSTR2 Neuroendocrine Radioconjugate", "dusty_plum", "terracotta", {"emitter": "alpha"}),
        ("rlt_ra223_bone_alpha_mimetic", "Bone-Seeking Alpha-Particle Radionuclide (Ra-223) Track", "muted_ochre", "terracotta", {"emitter": "alpha"}),
        ("rlt_at211_antibody_alpha", "At-211 Astatine-Labeled Targeted Alpha Immunoconjugate", "sage_teal", "terracotta", {"emitter": "alpha"}),
        ("rlt_th227_macropa_alpha_mab", "Th-227 Chelator-Conjugated Targeted Alpha Antibody", "slate_blue", "muted_ochre", {"emitter": "alpha"}),
        ("rlt_alpha_clustered_dna_dsb", "High-LET Alpha Particle Inducing Complex Clustered DNA DSBs", "terracotta", "dusty_plum", {"emitter": "alpha"}),
        ("rlt_alpha_micromet_single_hit", "Short-Range Alpha Therapy Eradicating Micrometastases", "dusty_plum", "sage_teal", {"emitter": "alpha"}),
        ("rlt_fap_alpha_stroma_target", "FAP-Targeted Alpha Radioconjugate Ablating Desmoplastic CAFs", "muted_ochre", "sage_teal", {"emitter": "alpha"}),
        ("rlt_lu177_psma_beta_conj", "Lu-177 Beta-Emitting PSMA Radioligand Therapy Conjugate", "slate_blue", "sage_teal", {"emitter": "beta"}),
        ("rlt_lu177_dotatate_sstr2", "Lu-177 DOTA-Peptide SSTR2 Neuroendocrine Radiotherapy", "sage_teal", "slate_blue", {"emitter": "beta"}),
        ("rlt_y90_high_energy_beta", "Y-90 High-Energy Beta Emitter for Bulky Tumor Cross-Fire", "terracotta", "muted_ochre", {"emitter": "beta"}),
        ("rlt_tb161_beta_auger_dual", "Tb-161 Combined Beta + Conversion/Auger-Electron Emitter", "dusty_plum", "sage_teal", {"emitter": "beta"}),
        ("rlt_i131_mibg_beta_neurobl", "I-131 Targeted Beta Radioconjugate for Neuroendocrine Tumor", "muted_ochre", "slate_blue", {"emitter": "beta"}),
        ("rlt_cu67_sartate_beta_ther", "Cu-67 Sarcophagine-Chelated Targeted Beta Conjugate", "sage_teal", "terracotta", {"emitter": "beta"}),
        ("rlt_beta_crossfire_hetero", "Multi-Cell Beta Cross-Fire Killing Antigen-Negative Neighbors", "slate_blue", "terracotta", {"emitter": "beta"}),
        ("rlt_fapi_lu177_pan_tumor", "FAPI-46 / FAPI-2286 Pan-Tumor Stroma Beta Radioligand", "terracotta", "sage_teal", {"emitter": "beta"}),
        ("rlt_her2_nanobody_beta_rlt", "Fast-Clearing HER2 Nanobody Beta Radioconjugate", "dusty_plum", "muted_ochre", {"emitter": "beta"}),
        ("rlt_ga68_psma_pet_theranost", "Ga-68 DOTA-PSMA PET Theranostic Diagnostic Companion Pair", "slate_blue", "sage_teal", {"emitter": "pet_pair"}),
        ("rlt_f18_psma_pet_imaging", "F-18 Targeted PET Radiotracer for Receptor Expression", "sage_teal", "slate_blue", {"emitter": "pet_pair"}),
        ("rlt_cu64_cu67_true_pair", "Cu-64 / Cu-67 True Isotopic Theranostic PET/Therapy Pair", "dusty_plum", "slate_blue", {"emitter": "pet_pair"}),
        ("rlt_zr89_immuno_pet_mab", "Zr-89 Immuno-PET Antibody Biodistribution Dosimetry Pair", "muted_ochre", "slate_blue", {"emitter": "pet_pair"}),
        ("rlt_ga68_fapi_pet_stroma", "Ga-68 FAPI PET Imaging of Pan-Cancer CAF Architecture", "terracotta", "slate_blue", {"emitter": "pet_pair"}),
        ("rlt_pretargeting_tco_tz_click", "Click-Chemistry Pre-Targeted Radioimmunotherapy (TCO-Tz)", "sage_teal", "dusty_plum", {"emitter": "alpha"}),
        ("rlt_albumin_binder_pk_extend", "Albumin-Binding Linker Extending Radioligand Tumor Uptake", "slate_blue", "muted_ochre", {"emitter": "beta"}),
        ("rlt_parpi_radiosensitize_combo", "Radioligand + PARP Inhibitor Synthetic Radiosensitization", "terracotta", "sage_teal", {"emitter": "alpha"}),
    ]))

    # 38. Antibody-Drug Conjugates (ADC) & Bystander Killing (25)
    specs.extend(_pack("adc_bystander_killing", "proteins-molecules", ["adc", "antibody-drug-conjugate", "bystander-effect", "payload"], ["NCIT:C204999", "GO:0003823"], [
        ("adc_dar4_cleavable_valcit", "Canonical DAR-4 Cleavable Val-Cit Linker ADC", "slate_blue", "terracotta", {"mode": "adc_dar", "dar": 4}),
        ("adc_dar8_topoisomerase1_dxd", "High-DAR (DAR-8) Topoisomerase-I Inhibitor Payload ADC", "dusty_plum", "terracotta", {"mode": "adc_dar", "dar": 8}),
        ("adc_dar2_site_specific_pbd", "Site-Specific DAR-2 Ultra-Potent PBD-Dimer DNA Crosslinker ADC", "sage_teal", "terracotta", {"mode": "adc_dar", "dar": 2}),
        ("adc_her2_low_dxd_paradigm", "HER2-Low Targeting High-DAR Topo-I ADC Construct", "slate_blue", "muted_ochre", {"mode": "adc_dar", "dar": 8}),
        ("adc_trop2_sn38_hydrolyzable", "TROP2-Targeted pH-Sensitive Hydrolyzable Topo-I ADC", "terracotta", "sage_teal", {"mode": "adc_dar", "dar": 8}),
        ("adc_nectin4_mmae_tubulin", "Nectin-4 Targeted Microtubule-Disrupting Auristatin ADC", "muted_ochre", "slate_blue", {"mode": "adc_dar", "dar": 4}),
        ("adc_fr_alpha_maytansinoid", "Folate-Receptor-Alpha Maytansinoid Disulfide-Linker ADC", "sage_teal", "dusty_plum", {"mode": "adc_dar", "dar": 4}),
        ("adc_cldn18_2_gastric_adc", "Claudin-18.2 Gastric-Selective Antibody-Drug Conjugate", "dusty_plum", "sage_teal", {"mode": "adc_dar", "dar": 4}),
        ("adc_bispecific_biparatopic", "Biparatopic / Bispecific Internalizing Dual-Target ADC", "slate_blue", "dusty_plum", {"mode": "adc_dar", "dar": 4}),
        ("adc_dual_payload_synergy", "Dual-Payload (Topo-I + ATR/Tubulin) Next-Gen Synergy ADC", "terracotta", "dusty_plum", {"mode": "adc_dar", "dar": 8}),
        ("adc_isac_tlr7_8_sting_conj", "Immune-Stimulating Antibody Conjugate (ISAC: TLR7/8/STING)", "sage_teal", "muted_ochre", {"mode": "adc_dar", "dar": 4}),
        ("adc_degrader_dac_protac", "Degrader-Antibody Conjugate (DAC) Carrying PROTAC Payload", "dusty_plum", "muted_ochre", {"mode": "adc_dar", "dar": 2}),
        ("adc_probody_protease_masked", "TME Protease-Activated Masked Probody-Drug Conjugate", "muted_ochre", "sage_teal", {"mode": "adc_dar", "dar": 4}),
        ("adc_bystander_ag_neg_killing", "Membrane-Permeable Payload Bystander Killing of Ag-Neg Cells", "slate_blue", "terracotta", {"mode": "bystander"}),
        ("adc_heterogeneous_tme_clear", "ADC Bystander Diffusion Overcoming Heterogeneous Antigen TME", "terracotta", "sage_teal", {"mode": "bystander"}),
        ("adc_extracellular_mmp_cleave", "Extracellular TME Cathepsin/MMP Cleavage of Non-Internalizing ADC", "muted_ochre", "terracotta", {"mode": "bystander"}),
        ("adc_bystander_stroma_caf_hit", "Bystander Cytotoxic Spillover Remodeling Peritumoral CAFs", "dusty_plum", "terracotta", {"mode": "bystander"}),
        ("adc_non_bystander_charged_pay", "Membrane-Impermeable Charged Payload Confined to Ag+ Cell", "sage_teal", "slate_blue", {"mode": "bystander"}),
        ("adc_clathrin_endosome_uptake", "Receptor-Mediated Clathrin Endocytosis of Bound ADC", "slate_blue", "sage_teal", {"mode": "lysosomal_release"}),
        ("adc_lysosomal_cathepsin_b_cut", "Lysosomal Cathepsin-B Linker Cleavage Releasing Free Payload", "terracotta", "muted_ochre", {"mode": "lysosomal_release"}),
        ("adc_noncleavable_ab_catab", "Non-Cleavable Linker Lysosomal Proteolysis Payload Release", "dusty_plum", "slate_blue", {"mode": "lysosomal_release"}),
        ("adc_slc46a3_lysosome_export", "SLC46A3 Lysosomal Transporter Exporting Catabolite Payload", "sage_teal", "muted_ochre", {"mode": "lysosomal_release"}),
        ("adc_topo1_dna_cleavage_trap", "Camptothecin-Derivative / SN-38 Payload Trapping Topoisomerase-I", "slate_blue", "terracotta", {"mode": "lysosomal_release"}),
        ("adc_abcb1_efflux_resistance", "MDR1/ABCG2 Drug-Efflux Pump Mediated ADC Resistance", "lab_graphite", "terracotta", {"mode": "lysosomal_release"}),
        ("adc_antigen_loss_downreg_res", "Target-Antigen Downregulation & Impaired Trafficking Escape", "lab_graphite", "dusty_plum", {"mode": "bystander"}),
    ]))

    # 39. Patient-Derived Tumoroids (PDO) & Immune Co-Culture (25)
    specs.extend(_pack("patient_derived_tumoroid", "labware-assays", ["tumoroid", "organoid", "pdo", "co-culture", "functional-precision"], ["NCIT:C172259", "UBERON:0000479"], [
        ("pdo_hollow_glandular_dome", "Patient-Derived Tumoroid (PDO) in 3D Hydrogel Matrix Dome", "slate_blue", "sage_teal", {"mode": "dome_acinus"}),
        ("pdo_colorectal_crypt_budding", "Colorectal Cancer PDO with Crypt-Like Polarized Budding", "terracotta", "sage_teal", {"mode": "dome_acinus"}),
        ("pdo_pancreatic_ductal_acinus", "Pancreatic Ductal Adenocarcinoma (PDAC) Hollow-Lumen PDO", "dusty_plum", "muted_ochre", {"mode": "dome_acinus"}),
        ("pdo_breast_solid_vs_cystic", "Breast Carcinoma Solid & Cystic Morphologic PDO Biobank", "slate_blue", "terracotta", {"mode": "dome_acinus"}),
        ("pdo_lung_airway_ciliated_pdo", "NSCLC Airway-Epithelial Derived Patient Tumoroid Dome", "sage_teal", "slate_blue", {"mode": "dome_acinus"}),
        ("pdo_glioblastoma_gbo_sphere", "Glioblastoma 3D Tumoroid Retaining Parental Heterogeneity", "dusty_plum", "terracotta", {"mode": "dome_acinus"}),
        ("pdo_prostate_organoid_ar", "Castration-Resistant Prostate Cancer AR-Driven Tumoroid", "muted_ochre", "slate_blue", {"mode": "dome_acinus"}),
        ("pdo_synthetic_peg_hydrogel", "Defined Synthetic PEG Hydrogel Replacing Animal Matrix", "sage_teal", "muted_ochre", {"mode": "dome_acinus"}),
        ("pdo_air_liquid_interface_ali", "Air-Liquid Interface (ALI) Native-Stroma Preserving PDO", "slate_blue", "dusty_plum", {"mode": "dome_acinus"}),
        ("pdo_autologous_til_coculture", "PDO Co-Cultured with Autologous Tumor-Reactive TILs", "slate_blue", "sage_teal", {"mode": "immune_coculture"}),
        ("pdo_pbmc_neoantigen_priming", "Patient PBMC + Tumoroid Co-Culture Generating Reactive CTLs", "sage_teal", "terracotta", {"mode": "immune_coculture"}),
        ("pdo_caf_desmoplasia_cocult", "PDAC Tumoroid + Autologous myCAF/iCAF Stromal Co-Culture", "muted_ochre", "terracotta", {"mode": "immune_coculture"}),
        ("pdo_car_t_cytotoxicity_assay", "3D Tumoroid Live-Imaging CAR-T Infiltration & Killing Assay", "dusty_plum", "sage_teal", {"mode": "immune_coculture"}),
        ("pdo_macrophage_tam_coculture", "Tumoroid + Monocyte/TAM Polarization Co-Culture Platform", "terracotta", "muted_ochre", {"mode": "immune_coculture"}),
        ("pdo_vascularized_organoid_chip", "Microfluidic Vascularized Perfusable Tumoroid-on-Chip", "terracotta", "slate_blue", {"mode": "immune_coculture"}),
        ("pdo_icb_ex_vivo_response", "Ex Vivo Patient-Derived Tumor Fragment (PDTF) ICB Assay", "sage_teal", "slate_blue", {"mode": "immune_coculture"}),
        ("pdo_bispecific_tce_killing", "T-Cell Engager Bispecific Cytolysis in 3D PDO Co-Culture", "slate_blue", "terracotta", {"mode": "immune_coculture"}),
        ("pdo_high_throughput_drug_scr", "High-Throughput Functional Precision-Oncology PDO Drug Screen", "slate_blue", "terracotta", {"mode": "drug_screen"}),
        ("pdo_dose_response_ic50_auc", "PDO Viability Dose-Response Profiling Predicting Patient AUC", "sage_teal", "terracotta", {"mode": "drug_screen"}),
        ("pdo_combo_synergy_matrix_pdo", "Combinatorial Targeted-Therapy Synergy Screening on PDOs", "dusty_plum", "sage_teal", {"mode": "drug_screen"}),
        ("pdo_radiosensitivity_assay", "Ex Vivo PDO Chemoradiation Sensitivity & Organ Preservation", "muted_ochre", "terracotta", {"mode": "drug_screen"}),
        ("pdo_crispr_screen_isogenic", "CRISPR-Cas9 Engineered Isogenic Driver-Mutation Organoids", "slate_blue", "dusty_plum", {"mode": "drug_screen"}),
        ("pdo_living_biobank_cryo", "Living Patient-Derived Tumoroid Biobank Cryo-Repository", "lab_graphite", "slate_blue", {"mode": "dome_acinus"}),
        ("pdo_longitudinal_resist_pair", "Pre-Treatment vs Post-Relapse Longitudinal Matched PDO Pair", "terracotta", "dusty_plum", {"mode": "drug_screen"}),
        ("pdo_single_cell_spatial_pdo", "Single-Cell & Spatial Multi-Omic Profiling of Drug-Treated PDO", "dusty_plum", "muted_ochre", {"mode": "immune_coculture"}),
    ]))

    # 40. Patient-Derived Xenograft (PDX) & Humanized Mouse Avatar (25)
    specs.extend(_pack("pdx_avatar_model", "animals-anatomy", ["pdx", "humanized-mouse", "avatar-trial", "preclinical-oncology"], ["NCIT:C122936", "NCBITaxon:10090"], [
        ("pdx_subcutaneous_flank_engraft", "Subcutaneous Flank Patient-Derived Xenograft (PDX) Model", "slate_blue", "terracotta", {"mode": "subq_pdx"}),
        ("pdx_orthotopic_organ_site", "Orthotopic Organ-Site PDX Preserving Native Metastasis", "terracotta", "sage_teal", {"mode": "subq_pdx"}),
        ("pdx_intracranial_gbm_pdx", "Orthotopic Intracranial Glioblastoma PDX Engraftment", "dusty_plum", "terracotta", {"mode": "subq_pdx"}),
        ("pdx_mammary_fat_pad_bc", "Intraductal / Mammary Fat-Pad Breast Cancer PDX Model", "slate_blue", "muted_ochre", {"mode": "subq_pdx"}),
        ("pdx_cdx_ctc_derived_xeno", "Circulating-Tumor-Cell Derived Xenograft (CDX) Model", "sage_teal", "terracotta", {"mode": "subq_pdx"}),
        ("pdx_bioluminescence_imaging", "Luciferase Bioluminescence Longitudinal PDX Tumor Tracking", "muted_ochre", "slate_blue", {"mode": "subq_pdx"}),
        ("pdx_nsg_immunodeficient_host", "Severe Immunodeficient Host Enabling High PDX Take-Rate", "lab_graphite", "slate_blue", {"mode": "subq_pdx"}),
        ("pdx_spontaneous_metastasis", "Spontaneous Lung/Liver Metastasis from Orthotopic PDX", "terracotta", "dusty_plum", {"mode": "subq_pdx"}),
        ("pdx_humanized_cd34_hsc_mouse", "Humanized CD34+ HSC Mouse with Reconstituted Human Immunity", "slate_blue", "sage_teal", {"mode": "humanized_hcd34"}),
        ("pdx_humanized_pbmc_icb_test", "PBMC-Humanized PDX Evaluating Anti-PD-1 / Bispecifics", "sage_teal", "terracotta", {"mode": "humanized_hcd34"}),
        ("pdx_humanized_il15_nk_model", "Human IL-15 Transgenic Mouse Supporting Human NK & CAR-NK", "dusty_plum", "sage_teal", {"mode": "humanized_hcd34"}),
        ("pdx_humanized_myeloid_mistrg", "Human-Cytokine Knock-In Mouse Supporting Human TAMs/MDSCs", "muted_ochre", "sage_teal", {"mode": "humanized_hcd34"}),
        ("pdx_autologous_til_humanized", "Matched Autologous TIL + PDX Humanized Co-Engraftment", "slate_blue", "terracotta", {"mode": "humanized_hcd34"}),
        ("pdx_car_t_crs_toxicity_model", "Humanized PDX Modeling CAR-T Efficacy & Cytokine Release", "terracotta", "muted_ochre", {"mode": "humanized_hcd34"}),
        ("pdx_blt_thymus_humanized", "Thymic-Implanted Humanized Mouse for HLA-Restricted Priming", "dusty_plum", "slate_blue", {"mode": "humanized_hcd34"}),
        ("pdx_syngeneic_gemm_tme_comp", "Immunocompetent GEMM / Syngeneic Mouse for Native TME", "sage_teal", "muted_ochre", {"mode": "humanized_hcd34"}),
        ("pdx_serial_passage_p0_p1_p2", "Serial PDX Passaging (P0 -> P1 -> P2) & Clonal Fidelity QC", "slate_blue", "terracotta", {"mode": "coclinical_passage"}),
        ("pdx_coclinical_avatar_trial", "Co-Clinical Patient Avatar Trial Mirroring Clinical Arms", "sage_teal", "terracotta", {"mode": "coclinical_passage"}),
        ("pdx_1x1x1_population_trial", "1x1x1 Mouse Clinical Trial (MCT) Population Biomarker Screen", "dusty_plum", "sage_teal", {"mode": "coclinical_passage"}),
        ("pdx_acquired_resistance_dev", "In Vivo Continuous-Dosing PDX Acquired Resistance Model", "terracotta", "slate_blue", {"mode": "coclinical_passage"}),
        ("pdx_murine_stroma_replace", "Murine Stromal Replacement Dynamics Across PDX Passages", "muted_ochre", "lab_graphite", {"mode": "coclinical_passage"}),
        ("pdx_ebv_lymphoma_qc_filter", "EBV-Lymphoproliferative Outgrowth QC Filtering in PDX", "lab_graphite", "terracotta", {"mode": "coclinical_passage"}),
        ("pdx_pk_pd_biomarker_sampling", "In Vivo PDX Pharmacokinetic & Target-Engagement Sampling", "slate_blue", "sage_teal", {"mode": "coclinical_passage"}),
        ("pdx_radiopharma_biodistrib", "PDX In Vivo Radiopharmaceutical Biodistribution & Dosimetry", "dusty_plum", "muted_ochre", {"mode": "subq_pdx"}),
        ("pdx_adc_bystander_in_vivo", "Heterogeneous-Antigen PDX Validating ADC Bystander Efficacy", "terracotta", "sage_teal", {"mode": "coclinical_passage"}),
    ]))

    return specs


# ===========================================================================
# STRICT BOUNDS, PRIMITIVES, LINT, TRADEMARK & COLORLESS-UNIQUENESS VERIFIER
# ===========================================================================

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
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
            rym = max(rx, ry) if el.attrib.get("transform") else ry
            bx0, by0, bx1, by1 = cx - rm - sw, cy - rym - sw, cx + rm + sw, cy + rym + sw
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


def generate_and_write_v3_shard() -> Dict[str, Any]:
    specs = build_catalog()
    assert len(specs) == TARGET_COUNT, f"Expected {TARGET_COUNT} specs, got {len(specs)}"
    used_archs = {s["arch"] for s in specs}
    assert len(used_archs) >= 36, f"Expected >= 36 archetypes, got {len(used_archs)}"
    assert len(used_archs) == len(ARCHETYPE_RENDERERS), (
        f"Unused archetypes: {set(ARCHETYPE_RENDERERS) - used_archs}"
    )

    # Cross-check against existing editorial IDs if bible is present
    existing_ids: set[str] = set()
    bible_path = kit.EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
    if bible_path.exists():
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        existing_ids = {ic["id"] for b in bible.get("batches", []) for ic in b.get("icons", [])}

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    geom_errors: List[str] = []
    dup_errors: List[str] = []

    prim_min, prim_max = 999, 0
    global_min_x, global_min_y = 128.0, 128.0
    global_max_x, global_max_y = 0.0, 0.0
    lines: List[str] = []

    for s in specs:
        iid = s["id"]
        if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids or iid in existing_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = s["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")

        tm = check_trademark(iid, s["title"], "FigSmith Editorial")
        if not tm:
            hay = f"{iid} {s['title']} {' '.join(s['tags'])}".lower()
            for pat in EXTRA_ONCO_TRADEMARKS:
                if re.search(pat, hay):
                    tm = f"onco_tm:{pat}"
                    break
        if tm:
            tm_errors.append(f"{iid} ({s['title']}): trademark '{tm}'")

        p = PALETTES[s["palette"]]
        sec = PALETTES[s["accent"]]
        renderer = ARCHETYPE_RENDERERS[s["arch"]]
        els = renderer(p, sec, s["params"])
        svg_text = svg_doc(f"{iid} | {s['title']} ({s['arch']})", els)

        l_errs = kit.lint_svg_str(svg_text)
        if l_errs:
            lint_errors.append(f"{iid}: {'; '.join(l_errs)}")

        prims, (x0, y0, x1, y1) = check_svg_geometry(svg_text)
        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        global_min_x = min(global_min_x, x0)
        global_min_y = min(global_min_y, y0)
        global_max_x = max(global_max_x, x1)
        global_max_y = max(global_max_y, y1)

        if not (8 <= prims <= 50):
            geom_errors.append(f"{iid} ({s['arch']}): prims={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            geom_errors.append(
                f"{iid} ({s['arch']}): bounds=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}) outside [14,14,114,114]"
            )

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        no_comment = kit.COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
        colorless = HEX_COLOR_RE.sub("#COL", no_comment).strip()
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_full in seen_full:
            dup_errors.append(f"full dup: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            dup_errors.append(f"geom dup: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_colorless in seen_colorless:
            dup_errors.append(f"colorless dup: {iid} == {seen_colorless[h_colorless]}")
        else:
            seen_colorless[h_colorless] = iid

        rec = {
            "id": iid,
            "title": s["title"],
            "category": cat,
            "collection": DOMAIN_TITLE,
            "palette": s["palette"],
            "license": "CC0-1.0",
            "tags": list(s["tags"]),
            "ontology": list(s["ontology"]),
            "svg": svg_text,
        }
        lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))

    if any((id_errors, cat_errors, tm_errors, lint_errors, geom_errors, dup_errors)):
        msgs = []
        for label, errs in (
            ("ID errors", id_errors),
            ("Category errors", cat_errors),
            ("Trademark errors", tm_errors),
            ("Lint errors", lint_errors),
            ("Geometry/bounds/primitive errors", geom_errors),
            ("Uniqueness errors", dup_errors),
        ):
            if errs:
                msgs.append(f"{label} ({len(errs)}): {errs[:12]}")
        raise AssertionError("\n".join(msgs))

    assert len(lines) == TARGET_COUNT
    assert len(seen_ids) == TARGET_COUNT
    assert len(seen_geom) == TARGET_COUNT
    assert len(seen_colorless) == TARGET_COUNT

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
        "shard_index": 6,
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "icons": len(lines),
        "archetypes": len(used_archs),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "prim_min": prim_min,
        "prim_max": prim_max,
        "bounds_extrema": [
            round(global_min_x, 2),
            round(global_min_y, 2),
            round(global_max_x, 2),
            round(global_max_y, 2),
        ],
        "lint_failures": 0,
        "trademark_leaks": 0,
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
    }


def main() -> int:
    summary = generate_and_write_v3_shard()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
