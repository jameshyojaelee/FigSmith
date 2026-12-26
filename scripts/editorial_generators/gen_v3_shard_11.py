#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 11: Clinical Trials, Digital Health, Diagnostics & Regulatory.

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific icons
(`fs_ed_cl3_*`) across 42 genuinely distinct, scientifically accurate geometric archetype
renderers, writing:
  corpus/editorial_scientific/expansion_v3/shard_v3_11.jsonl.zst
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

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(SCRIPT_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as sk
from svg_kit import (
    PALETTES,
    TISSUE_HEXES,
    WHITE_LUMEN,
    circle,
    ellipse,
    fmt,
    line,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
)

PREFIX = "fs_ed_cl3_"
DOMAIN_TITLE = "Clinical Trials, Digital Health, Diagnostics & Regulatory"
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_11.jsonl.zst"
EXPECTED_COUNT = 1000

PALETTE_ORDER = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

ACCENT_MAP: Dict[str, str] = {
    "slate_blue": "terracotta",
    "sage_teal": "muted_ochre",
    "terracotta": "slate_blue",
    "muted_ochre": "dusty_plum",
    "dusty_plum": "sage_teal",
    "lab_graphite": "terracotta",
}

TERTIARY_MAP: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "sage_teal",
    "dusty_plum": "terracotta",
    "lab_graphite": "slate_blue",
}


# ---------------------------------------------------------------------------
# Shared Geometric & Mathematical Primitives (strictly inside [15, 113])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def curve_d(pts: Sequence[Tuple[float, float]], close_y: float | None = None) -> str:
    if not pts:
        return ""
    parts = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    if close_y is not None:
        parts.append(f"L {fmt(pts[-1][0])} {fmt(close_y)}")
        parts.append(f"L {fmt(pts[0][0])} {fmt(close_y)} Z")
    return " ".join(parts)


def closed_band_d(
    upper: Sequence[Tuple[float, float]],
    lower: Sequence[Tuple[float, float]],
) -> str:
    if not upper or not lower:
        return ""
    parts = [f"M {fmt(upper[0][0])} {fmt(upper[0][1])}"]
    parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in upper[1:])
    parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in reversed(lower))
    parts.append("Z")
    return " ".join(parts)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.8) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return ""
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = x2 - head * ux, y2 - head * uy
    h1x, h1y = bx + 0.52 * head * px, by + 0.52 * head * py
    h2x, h2y = bx - 0.52 * head * px, by - 0.52 * head * py
    return (
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
        f"M {fmt(h1x)} {fmt(h1y)} L {fmt(x2)} {fmt(y2)} L {fmt(h2x)} {fmt(h2y)}"
    )


def arrow_head_poly(
    x: float,
    y: float,
    angle_deg: float,
    size: float,
    fill: str,
    stroke: str,
) -> str:
    rad = math.radians(angle_deg)
    a1 = rad + math.radians(150.0)
    a2 = rad - math.radians(150.0)
    pts = [
        (clamp(x), clamp(y)),
        (clamp(x + size * math.cos(a1)), clamp(y + size * math.sin(a1))),
        (clamp(x + size * math.cos(a2)), clamp(y + size * math.sin(a2))),
    ]
    return polygon(pts, fill=fill, stroke=stroke, sw=0.95, role="detail")


def batch_segments_d(segs: Sequence[Tuple[float, float, float, float]]) -> str:
    return " ".join(
        f"M {fmt(clamp(x1))} {fmt(clamp(y1))} L {fmt(clamp(x2))} {fmt(clamp(y2))}"
        for x1, y1, x2, y2 in segs
    )


def batch_circles_d(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rs = fmt(r)
    r2s = fmt(2.0 * r)
    cmds = []
    for cx, cy in centers:
        cx = clamp(cx, 16.0 + r, 112.0 - r)
        cy = clamp(cy, 16.0 + r, 112.0 - r)
        cmds.append(
            f"M {fmt(cx - r)} {fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        )
    return " ".join(cmds)


def batch_crosses_d(centers: Sequence[Tuple[float, float]], half: float = 2.0) -> str:
    cmds = []
    for cx, cy in centers:
        cx = clamp(cx, 16.0 + half, 112.0 - half)
        cy = clamp(cy, 16.0 + half, 112.0 - half)
        cmds.append(
            f"M {fmt(cx - half)} {fmt(cy)} L {fmt(cx + half)} {fmt(cy)} "
            f"M {fmt(cx)} {fmt(cy - half)} L {fmt(cx)} {fmt(cy + half)}"
        )
    return " ".join(cmds)


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p: Dict[str, str],
    *,
    n_xticks: int = 4,
    n_yticks: int = 4,
    grid: bool = False,
    boxed: bool = False,
) -> List[str]:
    els: List[str] = []
    if grid:
        gsegs = []
        for i in range(1, n_yticks + 1):
            gy = y1 - (y1 - y0) * i / (n_yticks + 1)
            gsegs.append((x0 + 1.0, gy, x1 - 0.5, gy))
        els.append(path(batch_segments_d(gsegs), fill="none", stroke=p["tint"], sw=0.9, role="detail"))
    if boxed:
        els.append(rect(x0, y0, x1 - x0, y1 - y0, rx=1.2, fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        els.append(
            path(
                f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}",
                fill="none",
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    tsegs = []
    for i in range(1, n_xticks + 1):
        tx = x0 + (x1 - x0) * i / (n_xticks + 1)
        tsegs.append((tx, y1, tx, min(112.0, y1 + 2.5)))
    for i in range(1, n_yticks + 1):
        ty = y1 - (y1 - y0) * i / (n_yticks + 1)
        tsegs.append((max(16.0, x0 - 2.5), ty, x0, ty))
    if tsegs:
        els.append(path(batch_segments_d(tsegs), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def normal_pdf(x: float, mu: float = 0.0, sigma: float = 1.0) -> float:
    z = (x - mu) / max(1e-6, sigma)
    return math.exp(-0.5 * z * z) / (sigma * math.sqrt(2.0 * math.pi))


def hill_fn(x: float, ec50: float, nh: float, emin: float = 0.0, emax: float = 1.0) -> float:
    x = max(1e-6, x)
    ec50 = max(1e-6, ec50)
    r = (ec50 / x) ** nh
    return emin + (emax - emin) / (1.0 + r)


def bateman_fn(t: float, ka: float, ke: float) -> float:
    if t <= 0.0:
        return 0.0
    if abs(ka - ke) < 1e-4:
        return t * math.exp(-ke * t)
    return max(0.0, (ka / (ka - ke)) * (math.exp(-ke * t) - math.exp(-ka * t)))


# ===========================================================================
# SECTION I: CLINICAL TRIAL DESIGN & ARCHITECTURE (Archetypes 1–7)
# ===========================================================================

def arch_consort_flow(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """1. CONSORT patient enrollment, exclusion, randomization, allocation & follow-up flow."""
    els: List[str] = []
    arms = sp.get("arms", 2)
    excl_side = sp.get("excl_side", "right")
    dropout = sp.get("dropout", True)
    crossover = sp.get("crossover", False)
    run_in = sp.get("run_in", False)
    top_w = sp.get("top_w", 46.0)
    box_h = 11.5

    # Enrollment top box
    els.append(rect(64 - top_w / 2, 16, top_w, box_h, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Patient dots inside enrollment box
    n_dots = 3 + (v % 4)
    dc = [(64 - (n_dots - 1) * 3.0 + i * 6.0, 21.75) for i in range(n_dots)]
    els.append(path(batch_circles_d(dc, 1.45), fill=p["shade"], stroke="none"))

    # Optional screening/run-in tier or exclusion stub
    rand_y = 44.0 if run_in else 39.0
    excl_y = 31.0 if run_in else 29.0
    if excl_side == "right":
        els.append(path(arrow_d(64, 27.5, 64, rand_y - 6.5, 3.0), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(arrow_d(64, excl_y, 82, excl_y, 2.8), fill="none", stroke=acc["stroke"], sw=1.05, role="detail"))
        els.append(rect(83, excl_y - 5.0, 26, 10.0, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.15, role="contour"))
        els.append(line(87, excl_y, 105, excl_y, stroke=acc["shade"], sw=1.0, role="detail"))
    elif excl_side == "left":
        els.append(path(arrow_d(64, 27.5, 64, rand_y - 6.5, 3.0), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(arrow_d(64, excl_y, 46, excl_y, 2.8), fill="none", stroke=acc["stroke"], sw=1.05, role="detail"))
        els.append(rect(19, excl_y - 5.0, 26, 10.0, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.15, role="contour"))
        els.append(line(23, excl_y, 41, excl_y, stroke=acc["shade"], sw=1.0, role="detail"))
    else:
        # Dual exclusions (screen failure + declined)
        els.append(path(arrow_d(64, 27.5, 64, rand_y - 6.5, 3.0), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(arrow_d(64, excl_y, 84, excl_y, 2.5) + " " + arrow_d(64, excl_y, 44, excl_y, 2.5), fill="none", stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(rect(85, excl_y - 4.5, 24, 9.0, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="contour"))
        els.append(rect(19, excl_y - 4.5, 24, 9.0, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="contour"))

    # Randomization diamond
    d_sz = 6.8 + (v % 3) * 0.5
    els.append(
        polygon(
            [(64, rand_y - d_sz), (64 + d_sz * 1.45, rand_y), (64, rand_y + d_sz), (64 - d_sz * 1.45, rand_y)],
            fill=p["base"],
            stroke=p["stroke"],
            sw=1.3,
            role="contour",
        )
    )
    els.append(circle(64, rand_y, 1.8, fill=WHITE_LUMEN, stroke="none"))

    # Allocation arms
    arm_w = 34.0 if arms == 2 else (25.0 if arms == 3 else 19.0)
    if arms == 2:
        xs = [38.0, 90.0]
    elif arms == 3:
        xs = [30.0, 64.0, 98.0]
    else:
        xs = [26.0, 51.3, 76.7, 102.0]

    alloc_y = rand_y + 16.0
    fu_y = alloc_y + 19.0
    ana_y = 98.0

    # Distribution rail from randomization to arms
    rail_y = rand_y + 10.5
    rail_cmds = [f"M 64 {fmt(rand_y + d_sz)} L 64 {fmt(rail_y)} M {fmt(xs[0])} {fmt(rail_y)} L {fmt(xs[-1])} {fmt(rail_y)}"]
    for ax in xs:
        rail_cmds.append(arrow_d(ax, rail_y, ax, alloc_y, 2.7))
    els.append(path(" ".join(rail_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    arm_pals = [p, acc, tert, p]
    for idx_a, ax in enumerate(xs):
        ap = arm_pals[idx_a % len(arm_pals)]
        # Allocation box
        els.append(rect(ax - arm_w / 2, alloc_y, arm_w, 11.0, rx=2.2, fill=ap["base"], stroke=ap["stroke"], sw=1.25, role="contour"))
        els.append(line(ax - arm_w * 0.3, alloc_y + 5.5, ax + arm_w * 0.3, alloc_y + 5.5, stroke=WHITE_LUMEN, sw=1.1, role="detail"))
        # Follow-up box
        els.append(path(arrow_d(ax, alloc_y + 11.0, ax, fu_y, 2.5), fill="none", stroke=ap["stroke"], sw=1.1, role="detail"))
        els.append(rect(ax - arm_w / 2, fu_y, arm_w, 10.0, rx=2.0, fill=ap["tint"], stroke=ap["stroke"], sw=1.15, role="contour"))
        # Analysis box
        els.append(path(arrow_d(ax, fu_y + 10.0, ax, ana_y, 2.5), fill="none", stroke=ap["stroke"], sw=1.1, role="detail"))
        els.append(rect(ax - arm_w / 2, ana_y, arm_w, 11.0, rx=2.2, fill=ap["shade"], stroke=ap["stroke"], sw=1.25, role="contour"))
        els.append(circle(ax, ana_y + 5.5, 1.7, fill=WHITE_LUMEN, stroke="none"))

    if dropout and arms == 2:
        # Lost-to-follow-up lateral ticks
        els.append(
            path(
                arrow_d(xs[0] + arm_w / 2, fu_y + 5.0, 61.5, fu_y + 5.0, 2.3)
                + " "
                + arrow_d(xs[1] - arm_w / 2, fu_y + 5.0, 66.5, fu_y + 5.0, 2.3),
                fill="none",
                stroke=p["shade"],
                sw=0.95,
                role="detail",
                dash="2,1.8",
            )
        )
    if crossover and arms == 2:
        els.append(
            path(
                f"M {fmt(xs[0] + arm_w / 2)} {fmt(alloc_y + 9.0)} L {fmt(xs[1] - arm_w / 2)} {fmt(fu_y + 2.0)} "
                f"M {fmt(xs[1] - arm_w / 2)} {fmt(alloc_y + 9.0)} L {fmt(xs[0] + arm_w / 2)} {fmt(fu_y + 2.0)}",
                fill="none",
                stroke=tert["stroke"],
                sw=1.0,
                role="detail",
                dash="2.4,1.8",
            )
        )
    return els


def arch_phase1_dose_escalation(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """2. Phase I dose escalation (3+3, BOIN, CRM, mTPI, accelerated titration & expansion)."""
    els: List[str] = []
    tiers = sp.get("tiers", 4)
    cohort_sizes = sp.get("cohort_sizes", [3, 3, 6, 3])
    dlts = sp.get("dlts", [0, 0, 1, 2])
    mtd_tier = sp.get("mtd_tier", 2)
    deesc = sp.get("deesc", True)
    expansion = sp.get("expansion", False)

    x0, y0, x1, y1 = 19.0, 20.0, 108.0, 105.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=tiers, n_yticks=tiers, grid=True))

    step_x = (x1 - x0 - 10.0) / tiers
    step_y = (y1 - y0 - 14.0) / tiers
    r = 2.5 if max(cohort_sizes) <= 4 else 2.0

    # Escalation staircase connectors
    stair_cmds = []
    centers_ok = []
    centers_dlt = []
    prev_xy = None
    for i in range(tiers):
        cx = x0 + 10.0 + i * step_x + step_x * 0.35
        cy = y1 - 11.0 - i * step_y
        csize = cohort_sizes[i % len(cohort_sizes)]
        ndlt = dlts[i % len(dlts)]
        # Dose tier horizontal platform bar
        bw = max(12.0, min(step_x * 0.85, csize * (2 * r + 1.4) + 3.0))
        fill_bar = tert["tint"] if i == mtd_tier else p["tint"]
        els.append(rect(cx - bw / 2, cy - 5.2, bw, 10.4, rx=2.5, fill=fill_bar, stroke=p["stroke"], sw=1.15, role="contour"))
        for j in range(csize):
            px = cx - (csize - 1) * (r * 1.15) + j * (r * 2.3)
            if csize > 4:
                row = j // 3
                col = j % 3
                px = cx - 2.3 * r + col * 2.3 * r
                py = cy - 2.2 + row * 4.4
            else:
                py = cy
            if j >= csize - ndlt:
                centers_dlt.append((px, py))
            else:
                centers_ok.append((px, py))
        if prev_xy is not None:
            stair_cmds.append(arrow_d(prev_xy[0] + 6.0, prev_xy[1] - 4.0, cx - bw / 2 + 1.0, cy + 2.0, 2.8))
        prev_xy = (cx, cy)

    if stair_cmds:
        els.append(path(" ".join(stair_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    if centers_ok:
        els.append(path(batch_circles_d(centers_ok, r), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if centers_dlt:
        els.append(path(batch_circles_d(centers_dlt, r), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # MTD horizontal reference line & optional de-escalation arc
    mtd_y = y1 - 11.0 - mtd_tier * step_y
    els.append(line(x0 + 1.5, mtd_y, x1 - 2.0, mtd_y, stroke=tert["stroke"], sw=1.1, role="detail", dash="3,2"))
    if deesc and tiers >= 3:
        top_x = x0 + 10.0 + (tiers - 1) * step_x + step_x * 0.35
        top_y = y1 - 11.0 - (tiers - 1) * step_y
        mx = x0 + 10.0 + mtd_tier * step_x + step_x * 0.35
        els.append(
            path(
                f"M {fmt(top_x)} {fmt(top_y + 6.0)} Q {fmt(top_x + 4.0)} {fmt(mtd_y + 4.0)} {fmt(mx + 8.0)} {fmt(mtd_y + 5.5)}",
                fill="none",
                stroke=acc["stroke"],
                sw=1.15,
                role="detail",
                dash="2.2,1.8",
            )
        )
    if expansion:
        # RP2D expansion bar on far right
        els.append(rect(x1 - 14.0, mtd_y - 6.0, 12.0, 12.0, rx=2.2, fill=tert["base"], stroke=tert["stroke"], sw=1.2, role="contour"))
        els.append(circle(x1 - 8.0, mtd_y, 2.0, fill=WHITE_LUMEN, stroke="none"))
    return els


def arch_phase_pipeline_stages(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """3. Phase I / II / III / IV clinical trial pipeline & seamless adaptive stage architecture."""
    els: List[str] = []
    stages = sp.get("stages", 4)
    style = sp.get("style", "chevron")  # chevron, funnel, seamless, postmarket
    gate_idx = sp.get("gate_idx", 1)
    heights = sp.get("heights", [20, 32, 46, 56])

    if style == "funnel":
        # Expanding patient cohort / narrowing candidate funnel across Phase I-IV
        x_start = 18.0
        w_tot = 92.0
        sw_s = w_tot / stages
        pals = [p, tert, acc, p]
        for i in range(stages):
            xa = x_start + i * sw_s + 1.5
            xb = x_start + (i + 1) * sw_s - 2.0
            ha = heights[i % len(heights)] * 0.5
            hb = heights[min(i + 1, len(heights) - 1)] * 0.5
            ap = pals[i % len(pals)]
            pts = [(xa, 62 - ha), (xb, 62 - hb), (xb, 62 + hb), (xa, 62 + ha)]
            els.append(polygon(pts, fill=ap["tint"] if i % 2 == 0 else ap["base"], stroke=ap["stroke"], sw=1.25, role="contour"))
            # Patient dots inside stage scaled to cohort size
            n_d = min(6, 2 + i)
            dc = [(0.5 * (xa + xb), 62 - (n_d - 1) * 3.2 + k * 6.4) for k in range(n_d)]
            els.append(path(batch_circles_d(dc, 1.5), fill=ap["stroke"], stroke="none"))
        # Top regulatory timeline bar
        els.append(path(arrow_d(20, 22, 108, 22, 3.5), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        # Decision gate diamond
        gx = x_start + (gate_idx + 1) * sw_s
        els.append(polygon([(gx, 16), (gx + 5, 22), (gx, 28), (gx - 5, 22)], fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
        return els

    # Horizontal chevron / seamless / postmarket stage cards
    gap = 3.2
    w_s = (92.0 - gap * (stages - 1)) / stages
    pals = [p, tert, acc, p]
    cy = 60.0
    for i in range(stages):
        x = 18.0 + i * (w_s + gap)
        h = heights[i % len(heights)]
        y = cy - h / 2.0
        ap = pals[i % len(pals)]
        if style == "chevron":
            tip = 4.5
            pts = [
                (x, y),
                (x + w_s - tip, y),
                (x + w_s, cy),
                (x + w_s - tip, y + h),
                (x, y + h),
                (x + tip * 0.7 if i > 0 else x, cy),
            ]
            els.append(polygon(pts, fill=ap["tint"] if i < stages - 1 else ap["base"], stroke=ap["stroke"], sw=1.3, role="contour"))
        else:
            els.append(rect(x, y, w_s, h, rx=3.2, fill=ap["tint"] if i != gate_idx else ap["base"], stroke=ap["stroke"], sw=1.3, role="contour"))
        # Cohort dots grid inside box
        cols = 2 if i >= 1 else 1
        rows = min(4, i + 2)
        dc = []
        for r_i in range(rows):
            for c_i in range(cols):
                dx = x + w_s * (0.35 + 0.30 * c_i) if cols == 2 else x + w_s * 0.5
                dy = cy - (rows - 1) * 3.4 + r_i * 6.8
                dc.append((dx, dy))
        els.append(path(batch_circles_d(dc, 1.45), fill=WHITE_LUMEN if i == gate_idx and style != "chevron" else ap["shade"], stroke="none"))
        if i < stages - 1 and style != "chevron":
            els.append(path(arrow_d(x + w_s, cy, x + w_s + gap, cy, 2.4), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    if style == "seamless":
        # Seamless Phase II/III adaptive bridge bracket overhead
        bx1 = 18.0 + (w_s + gap)
        bx2 = bx1 + 2 * w_s + gap
        els.append(path(f"M {fmt(bx1)} 28 L {fmt(bx1)} 22 L {fmt(bx2)} 22 L {fmt(bx2)} 28", fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(circle(0.5 * (bx1 + bx2), 22, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    elif style == "postmarket":
        # Pharmacovigilance feedback loop from Phase IV back to safety monitor
        els.append(path("M 100 94 Q 64 110 28 94", fill="none", stroke=acc["stroke"], sw=1.25, role="detail", dash="3,2"))
        els.append(arrow_head_poly(28, 94, -155, 3.6, acc["base"], acc["stroke"]))
    else:
        # Bottom milestone bar with stage gate diamonds
        els.append(line(20, 102, 108, 102, stroke=p["stroke"], sw=1.2, role="detail"))
        for i in range(stages):
            gx = 18.0 + i * (w_s + gap) + w_s * 0.5
            fill_g = acc["base"] if i == gate_idx else p["tint"]
            els.append(polygon([(gx, 98), (gx + 3.8, 102), (gx, 106), (gx - 3.8, 102)], fill=fill_g, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def arch_master_protocol_design(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """4. Master protocols: Basket, Umbrella, and Platform clinical trial architectures."""
    els: List[str] = []
    kind = sp.get("kind", "umbrella")  # umbrella, basket, platform
    n_sub = sp.get("n_sub", 4)
    shared_ctrl = sp.get("shared_ctrl", True)
    graduated = sp.get("graduated", 1)

    if kind == "umbrella":
        # Single tumor histology box -> genomic biomarker screening hub -> n_sub targeted sub-trials
        els.append(rect(18, 48, 19, 32, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(27.5, 64, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Screening hexagon
        els.append(polygon(regular_polygon_pts(50, 64, 8.5, 6, 0), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(arrow_d(37, 64, 41.5, 64, 2.8), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Targeted biomarker sub-arms on right
        pals = [p, acc, tert, p]
        y_top, y_bot = 22.0, 106.0
        step = (y_bot - y_top) / max(1, n_sub - 1) if n_sub > 1 else 0
        for i in range(n_sub):
            yi = y_top + i * step
            ap = pals[i % len(pals)]
            bw = 30.0 + ((i + v) % 3) * 1.5
            els.append(path(f"M 58.5 64 C 67 64 67 {fmt(yi)} 76 {fmt(yi)}", fill="none", stroke=ap["stroke"], sw=1.2, role="detail"))
            els.append(rect(76, yi - 6.0, bw, 12.0, rx=2.5, fill=ap["tint"] if i != graduated else ap["base"], stroke=ap["stroke"], sw=1.2, role="contour"))
            els.append(circle(83, yi, 2.5 if i == graduated else 1.8, fill=WHITE_LUMEN if i == graduated else ap["shade"], stroke="none"))
            els.append(line(88, yi, 76 + bw - 4.0, yi, stroke=WHITE_LUMEN if i == graduated else ap["stroke"], sw=1.1, role="detail"))
        return els

    if kind == "basket":
        # Multiple histologies (different shapes) on left -> shared biomarker hub -> single therapy arm
        pals = [p, acc, tert, p]
        y_top, y_bot = 22.0, 106.0
        step = (y_bot - y_top) / max(1, n_sub - 1) if n_sub > 1 else 0
        hub_r = 8.0 + (v % 4) * 0.65
        for i in range(n_sub):
            yi = y_top + i * step
            ap = pals[i % len(pals)]
            sh_idx = (i + v) % 3
            if sh_idx == 0:
                els.append(circle(26, yi, 6.0 + (i % 2) * 0.6, fill=ap["tint"], stroke=ap["stroke"], sw=1.25, role="contour"))
            elif sh_idx == 1:
                els.append(rect(19.8, yi - 5.8, 12.4, 11.6, rx=2.2, fill=ap["tint"], stroke=ap["stroke"], sw=1.25, role="contour"))
            else:
                els.append(polygon(regular_polygon_pts(26, yi, 6.6, 6, 30 + (v % 3) * 10), fill=ap["tint"], stroke=ap["stroke"], sw=1.25, role="contour"))
            # Shared biomarker dot inside every histology
            els.append(circle(26, yi, 2.0, fill=acc["shade"], stroke="none"))
            els.append(path(f"M 33 {fmt(yi)} C 45 {fmt(yi)} 46 64 {fmt(65 - hub_r + 1.0)} 64", fill="none", stroke=ap["stroke"], sw=1.2, role="detail"))
        # Shared biomarker convergence hub
        els.append(circle(65, 64, hub_r, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(circle(65, 64, 3.0, fill=WHITE_LUMEN, stroke="none"))
        # Single targeted therapy basket box
        els.append(path(arrow_d(65 + hub_r, 64, 82.0, 64, 3.2), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        bh = 34.0 + (v % 4) * 2.5
        els.append(rect(83, 64 - bh / 2, 26, bh, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        dc = [(91, 56), (101, 56), (91, 64), (101, 64), (96, 72)]
        els.append(path(batch_circles_d(dc, 1.8 + (v % 3) * 0.2), fill=WHITE_LUMEN, stroke="none"))
        return els

    # Platform trial: perpetual shared control backbone at bottom + staggered entering/exiting experimental arms
    els.append(rect(18, 88, 92, 16, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(24, 96, 102, 96, stroke=WHITE_LUMEN, sw=1.15, role="detail", dash="4,2.5"))
    pals = [acc, tert, p, acc]
    for i in range(n_sub):
        yi = 22.0 + i * (58.0 / max(1, n_sub))
        x_in = 19.0 + i * 9.5 + ((v + i) % 3) * 2.0
        x_out = min(108.0, x_in + 42.0 + ((i + v) % 4) * 6.5)
        ap = pals[i % len(pals)]
        els.append(rect(x_in, yi, x_out - x_in, 10.5, rx=2.5, fill=ap["tint"], stroke=ap["stroke"], sw=1.2, role="contour"))
        # Link to shared control backbone
        if shared_ctrl:
            els.append(line(x_in + 6.0, yi + 10.5, x_in + 6.0, 88.0, stroke=p["shade"], sw=0.95, role="detail", dash="2,2"))
        # Terminal status: graduated (arrow/check diamond) or futility stop (bar)
        if i == graduated % n_sub:
            els.append(polygon([(x_out, yi + 5.25), (x_out - 5.0, yi + 1.5), (x_out - 5.0, yi + 9.0)], fill=ap["stroke"], stroke="none"))
        else:
            els.append(line(x_out - 3.5, yi + 2.0, x_out - 3.5, yi + 8.5, stroke=ap["stroke"], sw=1.3, role="detail"))
    return els


def arch_adaptive_crossover_design(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """5. Crossover (AB/BA, Williams), Stepped-Wedge Cluster RCT, and Response-Adaptive trials."""
    els: List[str] = []
    mode = sp.get("mode", "crossover")  # crossover, stepped_wedge, rar, factorial
    n_seq = sp.get("n_seq", 2)
    washout = sp.get("washout", True)

    if mode == "stepped_wedge":
        # Staggered cluster rollout grid (clusters x time steps)
        rows = sp.get("rows", 4)
        cols = sp.get("cols", 5)
        x0, y0, w, h = 20.0, 24.0, 88.0, 76.0
        cw, ch = w / cols, h / rows
        for r_i in range(rows):
            for c_i in range(cols):
                treated = c_i > r_i
                fill_c = p["base"] if treated else p["tint"]
                els.append(rect(x0 + c_i * cw + 1.0, y0 + r_i * ch + 1.0, cw - 2.0, ch - 2.0, rx=1.8, fill=fill_c, stroke=p["stroke"], sw=1.05, role="contour"))
        # Staggered step boundary highlight line
        pts = [(x0 + cw, y0)]
        for r_i in range(rows):
            pts.append((x0 + (r_i + 1) * cw, y0 + (r_i + 1) * ch))
            if r_i + 1 < rows:
                pts.append((x0 + (r_i + 2) * cw, y0 + (r_i + 1) * ch))
        els.append(polyline(pts, stroke=acc["stroke"], sw=1.6, role="contour"))
        els.append(path(arrow_d(20, 106, 108, 106, 3.2), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    if mode == "rar":
        # Response-adaptive randomization: shifting arm proportions across 4 interim stages
        stages = sp.get("stages", 4)
        ratios = sp.get("ratios", [0.50, 0.62, 0.74, 0.84])
        x0, y0, w, h = 20.0, 24.0, 88.0, 68.0
        bw = (w - (stages - 1) * 6.0) / stages
        for i in range(stages):
            r_top = ratios[i % len(ratios)]
            x = x0 + i * (bw + 6.0)
            h_top = h * r_top
            h_bot = h - h_top
            els.append(rect(x, y0, bw, h_top - 1.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(rect(x, y0 + h_top + 1.0, bw, h_bot - 1.0, rx=2.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="contour"))
            if i < stages - 1:
                els.append(path(arrow_d(x + bw, y0 + h_top, x + bw + 6.0, y0 + h * ratios[(i + 1) % len(ratios)], 2.4), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        # Outcome feedback loop below
        els.append(path("M 96 98 Q 64 111 32 98", fill="none", stroke=tert["stroke"], sw=1.25, role="detail"))
        els.append(arrow_head_poly(32, 98, -160, 3.4, tert["base"], tert["stroke"]))
        return els

    if mode == "factorial":
        # 2x2 Factorial treatment interaction grid (distinct cell sizing & marker radii per variant)
        labels = [(p["tint"], p["stroke"]), (p["base"], p["stroke"]), (acc["tint"], acc["stroke"]), (tert["base"], tert["stroke"])]
        pad = 21.5 + (v % 7) * 0.7
        cell = (128.0 - 2.0 * pad - 6.0) * 0.5
        for idx_q, (fc, sc) in enumerate(labels):
            r_i, c_i = divmod(idx_q, 2)
            x = pad + c_i * (cell + 6.0)
            y = pad + r_i * (cell + 6.0)
            els.append(rect(x, y, cell, cell, rx=4.0, fill=fc, stroke=sc, sw=1.35, role="contour"))
            # Inner factor tokens
            if c_i == 1:
                els.append(circle(x + cell * 0.34, y + cell * 0.5, 3.8 + (v % 5) * 0.35, fill=WHITE_LUMEN, stroke=sc, sw=1.0, role="detail"))
            if r_i == 1:
                sq = 7.5 + (v % 4) * 0.6
                els.append(rect(x + cell * 0.54, y + cell * 0.5 - sq * 0.5, sq, sq, rx=1.8, fill=WHITE_LUMEN, stroke=sc, sw=1.0, role="detail"))
            if c_i == 0 and r_i == 0:
                els.append(line(x + 10, y + cell * 0.5, x + cell - 10, y + cell * 0.5, stroke=sc, sw=1.1, role="detail", dash="2.5,2"))
        # Interaction cross arrows
        els.append(circle(64, 64, 5.0 + (v % 4) * 0.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path(batch_crosses_d([(64, 64)], 2.4), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    # Crossover AB/BA or 3x3 Williams sequence blocks with washout band
    periods = 2 if n_seq == 2 else 3
    x0, x1 = 18.0, 110.0
    gap = (11.5 + (v % 6) * 0.8) if washout else (4.5 + (v % 4) * 0.6)
    pw = (x1 - x0 - gap * (periods - 1)) / periods
    row_h = (20.5 + (v % 5) * 0.9) if n_seq == 2 else (16.0 + (v % 4) * 0.6)
    y_start = 32.0 if n_seq == 2 else 24.0
    row_step = 34.0 if n_seq == 2 else 26.0
    pals = [p, acc, tert]

    for s_i in range(n_seq):
        ry = y_start + s_i * row_step
        for pr_i in range(periods):
            rx = x0 + pr_i * (pw + gap)
            ap = pals[(s_i + pr_i) % len(pals)]
            els.append(rect(rx, ry, pw, row_h, rx=3.2, fill=ap["base"] if (s_i + pr_i) % 2 == 0 else ap["tint"], stroke=ap["stroke"], sw=1.3, role="contour"))
            els.append(circle(rx + pw * 0.5, ry + row_h * 0.5, 2.4, fill=WHITE_LUMEN if (s_i + pr_i) % 2 == 0 else ap["shade"], stroke="none"))
            if pr_i < periods - 1:
                els.append(path(arrow_d(rx + pw + 1.0, ry + row_h * 0.5, rx + pw + gap - 1.0, ry + row_h * 0.5, 2.6), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    if washout:
        # Shaded washout period vertical stripe(s)
        for pr_i in range(periods - 1):
            wx = x0 + (pr_i + 1) * pw + pr_i * gap + 2.0
            els.append(rect(wx, y_start - 6.0, gap - 4.0, row_step * (n_seq - 1) + row_h + 12.0, rx=1.8, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
    return els


def arch_randomization_blinding(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """6. Stratified block randomization, allocation concealment & double/triple blinding."""
    els: List[str] = []
    mode = sp.get("mode", "block_grid")  # block_grid, blind_shield, urn_minimization
    n_strata = sp.get("n_strata", 3)
    block_len = sp.get("block_len", 4)

    if mode == "blind_shield":
        # Central blinding barrier shield separating matched active/placebo capsules & observer eyes
        shield_pts = [(64, 20), (84, 28), (82, 66), (64, 86), (46, 66), (44, 28)]
        els.append(polygon(shield_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Masked eye motif inside shield
        els.append(path("M 51 50 Q 64 40 77 50 Q 64 60 51 50 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 50, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Slash line for blinding (1=single, 2=double, 3=triple)
        level = sp.get("level", 2)
        els.append(line(52, 60, 76, 40, stroke=acc["stroke"], sw=1.45, role="contour"))
        if level >= 2:
            els.append(circle(58, 70, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(circle(70, 70, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        if level >= 3:
            els.append(circle(64, 76, 2.5, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        # Matched identical capsules flanking left (Active) and right (Placebo)
        cap_h = 26.0 + (v % 4) * 2.5
        cap_y = 56.0 - cap_h * 0.5
        for cx, ap in ((27, p), (101, acc)):
            els.append(rect(cx - 8, cap_y, 16, cap_h, rx=8, fill=ap["tint"], stroke=ap["stroke"], sw=1.3, role="contour"))
            els.append(rect(cx - 8, cap_y, 16, cap_h * 0.5, rx=6, fill=ap["base"], stroke=ap["stroke"], sw=1.2, role="contour"))
            els.append(line(cx - 8, 56, cx + 8, 56, stroke=ap["stroke"], sw=1.1, role="detail"))
        # Bottom concealment code envelope
        env_w = 40.0 + (v % 5) * 2.5
        els.append(rect(64 - env_w / 2, 92, env_w, 16, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polyline([(65 - env_w / 2, 93), (64, 102), (63 + env_w / 2, 93)], stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        return els

    if mode == "urn_minimization":
        # Adaptive urn / minimization balancing scale
        els.append(path("M 42 30 L 86 30 L 94 74 Q 94 94 64 94 Q 34 94 34 74 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 30, 22, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Balanced mixed balls inside urn
        n_balls = 7 + (v % 4)
        c1, c2 = [], []
        for k in range(n_balls):
            ang = k * 1.45 + v * 0.25
            rad = 7.0 + (k % 3) * 6.5
            bx = clamp(64 + rad * math.cos(ang), 43, 85)
            by = clamp(66 + rad * 0.65 * math.sin(ang), 46, 86)
            if k % 2 == 0:
                c1.append((bx, by))
            else:
                c2.append((bx, by))
        els.append(path(batch_circles_d(c1, 3.3), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path(batch_circles_d(c2, 3.3), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        # Extraction arrow upward + two output slots with balanced cohort tokens
        els.append(path(arrow_d(64, 30, 64, 18, 3.2), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(22, 99, 34, 9, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(72, 99, 34, 9, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="contour"))
        els.append(line(29, 103.5, 49, 103.5, stroke=WHITE_LUMEN, sw=1.1, role="detail"))
        els.append(line(79, 103.5, 99, 103.5, stroke=WHITE_LUMEN, sw=1.1, role="detail"))
        return els

    # Stratified permuted-block randomization matrix (batched tokens to stay well <= 50 primitives)
    x0, y0, w, h = 20.0, 22.0, 88.0, 82.0
    row_h = (h - (n_strata - 1) * 7.0) / n_strata
    a_dots: List[Tuple[float, float]] = []
    b_bars: List[Tuple[float, float, float, float]] = []
    s_dots: List[Tuple[float, float]] = []
    for s_i in range(n_strata):
        ry = y0 + s_i * (row_h + 7.0)
        # Stratum badge on left
        sw_badge = 15.0 + (v % 4) * 0.8
        els.append(rect(x0, ry, sw_badge, row_h, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        s_dots.append((x0 + sw_badge * 0.5, ry + row_h * 0.5))
        # Permuted block cells
        bx0 = x0 + sw_badge + 4.5
        cw = (w - sw_badge - 4.5 - (block_len - 1) * 2.4) / block_len
        ratio_2to1 = sp.get("ratio_2to1", False)
        for c_i in range(block_len):
            cx = bx0 + c_i * (cw + 2.4)
            is_a = (((c_i + s_i) % 3) != 2) if ratio_2to1 else (((c_i + s_i * 2 + v) % 2) == 0)
            ap = p if is_a else acc
            els.append(rect(cx, ry + 1.5, cw, row_h - 3.0, rx=2.2, fill=ap["base"] if is_a else ap["tint"], stroke=ap["stroke"], sw=1.15, role="contour"))
            mx, my = cx + cw * 0.5, ry + row_h * 0.5
            if is_a:
                a_dots.append((mx, my))
            else:
                b_bars.append((mx - 2.0, my, mx + 2.0, my))
    if s_dots:
        els.append(path(batch_circles_d(s_dots, 2.5), fill=p["shade"], stroke="none"))
    if a_dots:
        els.append(path(batch_circles_d(a_dots, 1.9), fill=WHITE_LUMEN, stroke="none"))
    if b_bars:
        els.append(path(batch_segments_d(b_bars), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
    return els


def arch_interim_stopping_dsmb(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """7. Group-sequential interim monitoring, O'Brien-Fleming/Pocock stopping boundaries & DSMB."""
    els: List[str] = []
    boundary = sp.get("boundary", "obf")  # obf, pocock, haybittle, asymmetric
    looks = sp.get("looks", 4)
    cross = sp.get("cross", "efficacy")  # efficacy, futility, continue
    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    ymid = 66.0

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=looks, n_yticks=4, grid=True))
    els.append(line(x0 + 1.0, ymid, x1 - 1.0, ymid, stroke=p["shade"], sw=0.95, role="detail", dash="2.5,2"))

    # Upper efficacy & lower futility boundary curves
    upper_pts: List[Tuple[float, float]] = []
    lower_pts: List[Tuple[float, float]] = []
    n_s = 36
    for i in range(n_s + 1):
        u = max(0.18, 0.18 + 0.82 * (i / n_s))
        px = x0 + 4.0 + (x1 - x0 - 8.0) * (i / n_s)
        if boundary == "obf":
            z_up = 1.96 / math.sqrt(u)
            z_lo = -1.2 / math.sqrt(u) + 0.9 * u
        elif boundary == "pocock":
            z_up = 2.41
            z_lo = -1.6 + 0.4 * u
        elif boundary == "haybittle":
            z_up = 3.0 if u < 0.92 else 1.96
            z_lo = -1.5
        else:
            z_up = 2.1 / (u ** 0.35)
            z_lo = -0.3 + 1.4 * u
        py_up = clamp(ymid - z_up * 9.5, y0 + 2.5, ymid - 6.0)
        py_lo = clamp(ymid - z_lo * 9.5, ymid + 4.0, y1 - 3.0)
        upper_pts.append((px, py_up))
        lower_pts.append((px, py_lo))

    # Shaded efficacy rejection zone above upper boundary
    els.append(path(curve_d(upper_pts, close_y=y0 + 1.0), fill=tert["tint"], stroke="none"))
    # Shaded futility zone below lower boundary
    els.append(path(curve_d(lower_pts, close_y=y1 - 1.0), fill=acc["tint"], stroke="none"))

    els.append(path(curve_d(upper_pts), fill="none", stroke=tert["stroke"], sw=1.4, role="contour"))
    els.append(path(curve_d(lower_pts), fill="none", stroke=acc["stroke"], sw=1.3, role="contour", dash="3.2,2"))

    # Interim look Z-statistic trajectory
    traj: List[Tuple[float, float]] = []
    for k in range(looks):
        frac = (k + 0.5) / looks
        lx = x0 + 4.0 + (x1 - x0 - 8.0) * frac
        if cross == "efficacy":
            z = 0.8 + 2.3 * frac + 0.18 * math.sin(v + k)
        elif cross == "futility":
            z = 0.3 - 2.1 * frac + 0.12 * math.cos(v + k)
        else:
            z = 0.5 + 1.1 * frac + 0.25 * math.sin(v + k * 1.4)
        ly = clamp(ymid - z * 9.5, y0 + 5.0, y1 - 5.0)
        traj.append((lx, ly))

    els.append(polyline(traj, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(batch_circles_d(traj[:-1], 2.3), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    # Highlight terminal interim look node
    tx, ty = traj[-1]
    tcol = tert if cross == "efficacy" else (acc if cross == "futility" else p)
    els.append(circle(tx, ty, 3.2, fill=tcol["base"], stroke=tcol["stroke"], sw=1.2, role="contour"))
    return els


# ===========================================================================
# SECTION II: CLINICAL BIOSTATISTICS & ONCOLOGY PLOTS (Archetypes 8–14)
# ===========================================================================

def arch_kaplan_meier_survival(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """8. Kaplan-Meier survival step curves with censoring ticks, CI bands & median drop-line."""
    els: List[str] = []
    n_arms = sp.get("n_arms", 2)
    pattern = sp.get("pattern", "proportional")  # proportional, delayed_io, crossing, plateau, cif
    ci_band = sp.get("ci_band", True)
    median_line = sp.get("median_line", True)
    landmark = sp.get("landmark", False)
    n_steps = sp.get("n_steps", 9)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 98.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))

    def make_step_curve(rate: float, shift: float, phase: float, delay: float = 0.0, floor: float = 0.06, invert: bool = False):
        step_pts: List[Tuple[float, float]] = []
        upper_pts: List[Tuple[float, float]] = []
        lower_pts: List[Tuple[float, float]] = []
        censor_pts: List[Tuple[float, float]] = []
        s_val = 0.0 if invert else 1.0
        for i in range(n_steps + 1):
            u = i / n_steps
            px = x0 + (x1 - x0 - 2.0) * u
            if i > 0:
                eff_u = max(0.0, u - delay)
                if invert:
                    target = (1.0 - floor) * (1.0 - math.exp(-rate * (eff_u ** shift)))
                    s_val = max(s_val, min(0.95, target))
                else:
                    target = floor + (1.0 - floor) * math.exp(-rate * (eff_u ** shift))
                    s_val = min(s_val, max(floor, target))
            py = y1 - s_val * (y1 - y0 - 4.0)
            if step_pts:
                # Right-continuous horizontal step first
                prev_y = step_pts[-1][1]
                step_pts.append((px, prev_y))
                upper_pts.append((px, max(y0 + 1.5, prev_y - 4.2 * (0.3 + 0.7 * u))))
                lower_pts.append((px, min(y1 - 1.5, prev_y + 4.2 * (0.3 + 0.7 * u))))
                if (i + int(phase)) % 2 == 0 and i < n_steps:
                    censor_pts.append((0.5 * (step_pts[-2][0] + px), prev_y))
            step_pts.append((px, py))
            upper_pts.append((px, max(y0 + 1.5, py - 4.2 * (0.3 + 0.7 * u))))
            lower_pts.append((px, min(y1 - 1.5, py + 4.2 * (0.3 + 0.7 * u))))
        return step_pts, upper_pts, lower_pts, censor_pts

    invert = pattern == "cif"
    arm_specs = []
    if pattern == "delayed_io":
        arm_specs = [(0.55, 1.35, 0, 0.25, 0.34, False, p), (1.75, 1.05, 1, 0.0, 0.12, False, acc)]
    elif pattern == "crossing":
        arm_specs = [(1.35, 0.55, 0, 0.0, 0.36, False, p), (1.55, 2.2, 1, 0.12, 0.10, False, acc)]
    elif pattern == "plateau":
        arm_specs = [(0.90, 0.9, 0, 0.0, 0.45, False, p), (1.80, 1.0, 1, 0.0, 0.12, False, acc)]
    elif pattern == "cif":
        arm_specs = [(1.45, 1.1, 0, 0.0, 0.15, True, p), (0.65, 1.2, 1, 0.05, 0.20, True, acc)]
    else:
        r1 = 0.65 + (v % 4) * 0.08
        r2 = 1.65 + (v % 3) * 0.18
        arm_specs = [(r1, 1.05, v, 0.0, 0.18, False, p), (r2, 1.0, v + 1, 0.0, 0.08, False, acc)]
    if n_arms == 3:
        arm_specs.append((1.15 + (v % 3) * 0.1, 1.0, v + 2, 0.0, 0.14, invert, tert))

    # Draw CI bands first, then curves and censoring ticks
    built = [make_step_curve(r, sh, ph, dl, fl, inv) + (ap,) for r, sh, ph, dl, fl, inv, ap in arm_specs]
    if ci_band:
        for _, up, lo, _, ap in built:
            els.append(path(closed_band_d(up, lo), fill=ap["tint"], stroke="none"))
    for st, _, _, cens, ap in built:
        els.append(path(curve_d(st), fill="none", stroke=ap["stroke"], sw=1.45, role="contour"))
        if cens:
            c_segs = [(cx, cy - 2.3, cx, cy + 2.3) for cx, cy in cens]
            els.append(path(batch_segments_d(c_segs), fill="none", stroke=ap["stroke"], sw=1.0, role="detail"))

    if median_line and not invert:
        ym = y1 - 0.5 * (y1 - y0 - 4.0)
        els.append(line(x0 + 1.0, ym, x1 - 4.0, ym, stroke=p["shade"], sw=0.95, role="detail", dash="2.8,2.2"))
    if landmark:
        lx = x0 + (x1 - x0) * 0.32
        els.append(line(lx, y0 + 2.0, lx, y1, stroke=tert["stroke"], sw=1.05, role="detail", dash="3,2"))

    # At-risk number strip ticks below x-axis
    r_segs = [(x0 + 6 + i * 16, 105.5, x0 + 14 + i * 16, 105.5) for i in range(5)]
    els.append(path(batch_segments_d(r_segs), fill="none", stroke=p["base"], sw=1.5, role="detail"))
    return els


def arch_forest_meta_analysis(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """9. Meta-analysis & subgroup forest plot with weight-scaled squares & pooled diamond."""
    els: List[str] = []
    n_studies = sp.get("n_studies", 6)
    null_x = sp.get("null_x", 64.0)
    pooled_shift = sp.get("pooled_shift", -14.0)
    subgroups = sp.get("subgroups", False)
    pred_interval = sp.get("pred_interval", False)

    x0, x1 = 22.0, 108.0
    y_top, y_bot = 20.0, 96.0
    # Horizontal bottom axis
    els.append(line(x0, 104, x1, 104, stroke=p["stroke"], sw=1.35, role="contour"))
    # Vertical line of no effect
    els.append(line(null_x, y_top - 2, null_x, 104, stroke=p["shade"], sw=1.1, role="detail", dash="3,2.2"))

    # Study rows
    row_zone = 62.0 if not subgroups else 58.0
    step = row_zone / max(1, n_studies)
    w_segs = []
    for i in range(n_studies):
        ry = y_top + 4.0 + i * step
        if subgroups and i >= n_studies // 2:
            ry += 5.0
        # Deterministic effect & CI span per study
        shift = pooled_shift + 10.5 * math.sin(i * 1.4 + v * 0.7)
        half_ci = 8.5 + (i % 3) * 4.5 + (v % 2) * 2.0
        cx = clamp(null_x + shift, x0 + 6.0, x1 - 6.0)
        lx = clamp(cx - half_ci, x0 + 1.5, cx - 2.0)
        rx = clamp(cx + half_ci, cx + 2.0, x1 - 1.5)
        w_segs.append((lx, ry, rx, ry))
        # Study label bar on far left
        els.append(line(16.0, ry, 20.5, ry, stroke=p["base"], sw=1.35, role="detail"))
        # Weight-scaled square
        sz = 3.2 + (2.6 if half_ci < 11.0 else (1.4 if half_ci < 14.0 else 0.5))
        ap = acc if (subgroups and i >= n_studies // 2) else p
        els.append(rect(cx - sz / 2, ry - sz / 2, sz, sz, rx=0.5, fill=ap["base"], stroke=ap["stroke"], sw=0.95, role="detail"))

    els.append(path(batch_segments_d(w_segs), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    if subgroups:
        div_y = y_top + 4.0 + (n_studies // 2) * step + 0.5
        els.append(line(x0, div_y, x1, div_y, stroke=p["tint"], sw=1.1, role="detail"))

    # Pooled summary diamond
    dy = 91.0
    dx = clamp(null_x + pooled_shift, x0 + 10.0, x1 - 10.0)
    dw = 8.0 + (v % 3) * 1.8
    dh = 5.2
    els.append(
        polygon(
            [(dx - dw, dy), (dx, dy - dh), (dx + dw, dy), (dx, dy + dh)],
            fill=acc["base"],
            stroke=acc["stroke"],
            sw=1.3,
            role="contour",
        )
    )
    if pred_interval:
        els.append(line(clamp(dx - dw * 1.8, x0 + 2, dx - dw), dy, clamp(dx + dw * 1.8, dx + dw, x1 - 2), dy, stroke=acc["stroke"], sw=1.05, role="detail", dash="2,1.6"))
    # Axis ticks
    tsegs = [(x0 + i * (x1 - x0) / 4.0, 104.0, x0 + i * (x1 - x0) / 4.0, 107.0) for i in range(5)]
    els.append(path(batch_segments_d(tsegs), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def arch_oncology_waterfall(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """10. Oncology RECIST waterfall plot (sorted best percentage tumor shrinkage bars)."""
    els: List[str] = []
    n_bars = sp.get("n_bars", 13)
    resp_frac = sp.get("resp_frac", 0.65)
    biomarker_dots = sp.get("biomarker_dots", True)
    thresholds = sp.get("thresholds", True)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    y_zero = 48.0 + (v % 3) * 2.0
    els.append(line(x0, y0, x0, y1, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(x0, y_zero, x1, y_zero, stroke=p["stroke"], sw=1.3, role="contour"))

    if thresholds:
        y_pd = y_zero - 14.0  # +20% PD
        y_pr = y_zero + 18.0  # -30% PR
        els.append(line(x0 + 1.0, y_pd, x1 - 1.0, y_pd, stroke=acc["shade"], sw=0.95, role="detail", dash="2.8,2"))
        els.append(line(x0 + 1.0, y_pr, x1 - 1.0, y_pr, stroke=tert["shade"], sw=0.95, role="detail", dash="2.8,2"))

    # Generate sorted monotonic bar values from +45% down to -100%
    bw = (x1 - x0 - 6.0) / n_bars
    gap = max(1.1, bw * 0.2)
    n_pos = max(2, int(round(n_bars * (1.0 - resp_frac))))
    dot_pts = []
    for i in range(n_bars):
        bx = x0 + 3.0 + i * bw
        if i < n_pos:
            frac = 1.0 - (i / max(1, n_pos))
            val = 0.12 + 0.88 * (frac ** (1.2 + (v % 3) * 0.25))
            bh = val * (y_zero - y0 - 4.0)
            by = y_zero - bh
            fill_c = acc["base"] if bh > 14.0 else acc["tint"]
            sc = acc["stroke"]
        else:
            frac = (i - n_pos + 1) / max(1, n_bars - n_pos)
            val = 0.08 + 0.92 * (frac ** (0.85 + (v % 4) * 0.18))
            bh = val * (y1 - y_zero - 4.0)
            by = y_zero
            fill_c = p["shade"] if bh > 32.0 else (p["base"] if bh > 18.0 else p["tint"])
            sc = p["stroke"]
            if biomarker_dots and (i % 3 == v % 3):
                dot_pts.append((bx + (bw - gap) * 0.5, min(109.0, y_zero + bh + 3.2)))
        els.append(rect(bx, by, max(2.2, bw - gap), max(2.0, bh), rx=0.8, fill=fill_c, stroke=sc, sw=0.95, role="detail"))

    if dot_pts:
        els.append(path(batch_circles_d(dot_pts, 1.5), fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))
    return els


def arch_oncology_spider_plot(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """11. Oncology longitudinal spider plot (individual tumor burden % trajectories over cycles)."""
    els: List[str] = []
    n_lines = sp.get("n_lines", 7)
    pseudo = sp.get("pseudo", False)
    rebound = sp.get("rebound", False)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    y_zero = 52.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=4, grid=False))
    els.append(line(x0 + 1.0, y_zero, x1 - 1.0, y_zero, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(line(x0 + 1.0, y_zero - 14.0, x1 - 1.0, y_zero - 14.0, stroke=acc["base"], sw=0.9, role="detail", dash="2.8,2"))
    els.append(line(x0 + 1.0, y_zero + 18.0, x1 - 1.0, y_zero + 18.0, stroke=tert["base"], sw=0.9, role="detail", dash="2.8,2"))

    term_resp = []
    term_prog = []
    for k in range(n_lines):
        n_pts = 5 + (k % 3)
        is_prog = k < max(2, n_lines // 3)
        pts = [(x0 + 1.0, y_zero)]
        for j in range(1, n_pts):
            u = j / (n_pts - 1) * (0.68 + 0.30 * ((k + v) % 3) / 2.0)
            px = x0 + 1.0 + (x1 - x0 - 4.0) * u
            if is_prog:
                dy = -(10.0 + k * 7.5) * (u ** 0.9) - 5.0 * math.sin(u * 3.0 + v)
            elif pseudo and k == n_lines // 3:
                # Pseudoprogression: rises above +20% then drops deeply
                dy = -16.0 * math.sin(u * math.pi * 1.1) if u < 0.38 else 32.0 * (u - 0.32)
            elif rebound and k == n_lines - 1:
                # Initial response followed by acquired resistance rebound
                dy = 28.0 * math.sin(u * math.pi * 0.9) if u < 0.6 else 12.0 - 44.0 * (u - 0.55)
            else:
                depth = 20.0 + (k % 4) * 7.5 + (v % 3) * 2.0
                dy = depth * (1.0 - math.exp(-3.2 * u)) + 2.5 * math.sin(k + j + v)
            py = clamp(y_zero + dy, y0 + 3.0, y1 - 3.0)
            pts.append((px, py))
        ap = acc if is_prog else (tert if (pseudo and k == n_lines // 3) else p)
        els.append(polyline(pts, stroke=ap["stroke"], sw=1.25, role="contour"))
        if is_prog:
            term_prog.append(pts[-1])
        else:
            term_resp.append(pts[-1])

    if term_resp:
        els.append(path(batch_circles_d(term_resp, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if term_prog:
        els.append(path(batch_circles_d(term_prog, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


def arch_oncology_swimmer_plot(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """12. Oncology swimmer plot (horizontal duration lanes, PR/CR/PD milestones & ongoing arrows)."""
    els: List[str] = []
    n_lanes = sp.get("n_lanes", 7)
    ongoing_n = sp.get("ongoing_n", 3)
    x0, y0, x1, y1 = 20.0, 20.0, 106.0, 102.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0, grid=False))

    step = (y1 - y0 - 6.0) / n_lanes
    bar_h = min(7.2, step * 0.62)
    pr_dots = []
    pd_cross = []
    for i in range(n_lanes):
        ry = y0 + 4.0 + i * step
        # Sorted descending duration top-to-bottom
        frac = 0.92 - (i / max(1, n_lanes)) * 0.62 + 0.04 * math.sin(v + i)
        bw = max(16.0, (x1 - x0 - 8.0) * min(0.95, frac))
        is_ongoing = i < ongoing_n
        ap = p if is_ongoing else (tert if i < ongoing_n + 2 else acc)
        els.append(rect(x0 + 1.0, ry, bw, bar_h, rx=1.8, fill=ap["tint"] if not is_ongoing else ap["base"], stroke=ap["stroke"], sw=1.1, role="contour"))
        ym = ry + bar_h * 0.5
        # PR onset circle
        if bw > 26.0:
            pr_dots.append((x0 + 1.0 + bw * (0.28 + (i % 3) * 0.06), ym))
        # CR diamond on top responders
        if i < max(1, ongoing_n - 1) and bw > 45.0:
            cx = x0 + 1.0 + bw * 0.62
            els.append(polygon([(cx, ym - 2.6), (cx + 2.6, ym), (cx, ym + 2.6), (cx - 2.6, ym)], fill=WHITE_LUMEN, stroke=ap["stroke"], sw=0.95, role="detail"))
        # Ongoing arrowhead OR progression cross
        if is_ongoing:
            els.append(arrow_head_poly(x0 + 1.0 + bw + 4.2, ym, 0, 3.6, ap["base"], ap["stroke"]))
        else:
            pd_cross.append((x0 + 1.0 + bw - 3.5, ym))

    if pr_dots:
        els.append(path(batch_circles_d(pr_dots, 1.9), fill=tert["base"], stroke=tert["stroke"], sw=0.9, role="detail"))
    if pd_cross:
        els.append(path(batch_crosses_d(pd_cross, 2.1), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
    return els


def arch_adverse_event_ctcae(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """13. CTCAE adverse event Grade 1–5 severity stacked bars or arm-vs-arm tornado plot."""
    els: List[str] = []
    mode = sp.get("mode", "stacked")  # stacked, tornado
    n_rows = sp.get("n_rows", 6)

    if mode == "tornado":
        # Mirrored treatment vs control adverse event bars
        mid_x = 64.0
        y0, y1 = 22.0, 102.0
        els.append(line(mid_x, y0 - 2, mid_x, y1 + 2, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(20, y1 + 2, 108, y1 + 2, stroke=p["stroke"], sw=1.2, role="contour"))
        step = (y1 - y0) / n_rows
        bh = min(8.0, step * 0.62)
        for i in range(n_rows):
            ry = y0 + i * step + 1.5
            wl = 12.0 + (n_rows - i) * 4.5 + 3.6 * abs(math.sin(v * 0.7 + i * 0.9))
            wr = 8.0 + (n_rows - i) * 3.1 + 3.4 * abs(math.cos(v * 0.8 + i * 1.1))
            wl = min(41.0, wl)
            wr = min(41.0, wr)
            # Left arm (high grade inner + mild outer)
            els.append(rect(mid_x - wl, ry, wl, bh, rx=1.4, fill=acc["tint"], stroke=acc["stroke"], sw=1.05, role="contour"))
            els.append(rect(mid_x - wl * 0.42, ry, wl * 0.42, bh, rx=1.0, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
            # Right arm (control)
            els.append(rect(mid_x, ry, wr, bh, rx=1.4, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
            els.append(rect(mid_x, ry, wr * 0.35, bh, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Stacked horizontal CTCAE Grade 1 / 2 / 3 / 4 bars
    x0, y0, x1, y1 = 22.0, 22.0, 108.0, 100.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0, grid=False))
    step = (y1 - y0 - 4.0) / n_rows
    bh = min(8.2, step * 0.65)
    grade_fills = [p["tint"], p["base"], acc["tint"], acc["base"]]
    grade_strokes = [p["stroke"], p["stroke"], acc["stroke"], acc["stroke"]]
    for i in range(n_rows):
        ry = y0 + 2.5 + i * step
        tot = (x1 - x0 - 8.0) * (0.92 - i * 0.10 + 0.03 * math.sin(v + i))
        # Split into 4 CTCAE grade segments
        w1 = tot * (0.36 + 0.04 * ((i + v) % 3))
        w2 = tot * 0.28
        w3 = tot * (0.24 - 0.03 * (i % 3))
        w4 = max(3.0, tot - w1 - w2 - w3)
        cx = x0 + 1.0
        for g_idx, gw in enumerate((w1, w2, w3, w4)):
            els.append(rect(cx, ry, gw, bh, rx=0.8, fill=grade_fills[g_idx], stroke=grade_strokes[g_idx], sw=0.95, role="detail"))
            cx += gw
    # Severity alert threshold vertical dashed line
    els.append(line(x0 + 54.0, y0, x0 + 54.0, y1, stroke=acc["stroke"], sw=1.0, role="detail", dash="2.8,2"))
    return els


def arch_diagnostic_roc_funnel(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """14. Clinical diagnostic ROC/AUC curves, calibration belt & meta-analysis funnel plots."""
    els: List[str] = []
    mode = sp.get("mode", "roc")  # roc, funnel, calibration
    x0, y0, x1, y1 = 20.0, 20.0, 106.0, 104.0

    if mode == "funnel":
        # Meta-analysis publication-bias funnel plot (SE inverted y-axis vs effect size x-axis)
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=False))
        apex_x = 64.0 + (v % 3 - 1) * 4.0
        apex_y = 24.0
        spread = 32.0 + (v % 3) * 3.0
        # 95% pseudo-CI triangle cone
        cone = [(apex_x, apex_y), (clamp(apex_x - spread, x0 + 2, apex_x - 10), y1 - 2), (clamp(apex_x + spread, apex_x + 10, x1 - 2), y1 - 2)]
        els.append(polygon(cone, fill=p["tint"], stroke="none"))
        els.append(line(apex_x, apex_y, cone[1][0], cone[1][1], stroke=p["shade"], sw=1.1, role="detail", dash="2.8,2"))
        els.append(line(apex_x, apex_y, cone[2][0], cone[2][1], stroke=p["shade"], sw=1.1, role="detail", dash="2.8,2"))
        els.append(line(apex_x, apex_y, apex_x, y1 - 2, stroke=p["stroke"], sw=1.15, role="detail"))
        # Study scatter points (asymmetric bias if sp["asym"])
        asym = sp.get("asym", False)
        pts_in, pts_out = [], []
        for k in range(11 + (v % 4)):
            frac = 0.12 + 0.80 * ((k * 0.618 + v * 0.13) % 1.0)
            sy = apex_y + frac * (y1 - apex_y - 6.0)
            max_dx = spread * frac
            off = (0.25 + 0.65 * math.sin(k * 2.1 + v)) if asym else (0.95 * math.sin(k * 2.3 + v))
            sx = clamp(apex_x + off * max_dx * (1.25 if k % 5 == 0 else 0.82), x0 + 4, x1 - 4)
            if abs(sx - apex_x) > max_dx * 0.96:
                pts_out.append((sx, sy))
            else:
                pts_in.append((sx, sy))
        if pts_in:
            els.append(path(batch_circles_d(pts_in, 2.1), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        if pts_out:
            els.append(path(batch_circles_d(pts_out, 2.2), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        # Pooled-effect summary diamond at funnel apex & baseline precision rail
        els.append(polygon([(apex_x, apex_y - 3.2), (apex_x + 4.2, apex_y), (apex_x, apex_y + 3.2), (apex_x - 4.2, apex_y)], fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(line(cone[1][0], y1 - 2.0, cone[2][0], y1 - 2.0, stroke=p["shade"], sw=0.95, role="detail"))
        return els

    if mode == "calibration":
        # Clinical prediction model calibration curve + confidence belt
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))
        els.append(line(x0, y1, x1, y0, stroke=p["shade"], sw=1.05, role="detail", dash="3,2.2"))
        bow = sp.get("bow", 0.18)
        mid_pts, up_pts, lo_pts = [], [], []
        for i in range(25):
            u = i / 24.0
            px = x0 + (x1 - x0) * u
            cal = clamp(u + bow * math.sin(math.pi * u) * (1.0 - 0.5 * u), 0.02, 0.98)
            py = y1 - cal * (y1 - y0)
            mid_pts.append((px, py))
            w_ci = 4.5 + 3.0 * (u * (1.0 - u) * 4.0)
            up_pts.append((px, clamp(py - w_ci, y0 + 2, y1 - 2)))
            lo_pts.append((px, clamp(py + w_ci, y0 + 2, y1 - 2)))
        els.append(path(closed_band_d(up_pts, lo_pts), fill=p["tint"], stroke="none"))
        els.append(path(curve_d(mid_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Decile calibration dots + predicted-risk rug ticks along x-axis
        dec = [mid_pts[i] for i in range(2, 23, 3)]
        els.append(path(batch_circles_d(dec, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        rug_segs = [(px, y1 - 3.5, px, y1) for px, _ in dec]
        els.append(path(batch_segments_d(rug_segs), fill="none", stroke=tert["stroke"], sw=1.0, role="detail"))
        return els

    # Diagnostic ROC curve (1 or 2 biomarkers) with AUC shading & Youden optimal point
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))
    els.append(line(x0, y1, x1, y0, stroke=p["shade"], sw=1.0, role="detail", dash="2.8,2.2"))
    k1 = sp.get("k1", 0.22)
    k2 = sp.get("k2", 0.48)
    dual = sp.get("dual", True)

    pts1 = [(x0 + (x1 - x0) * (i / 32.0), y1 - ((i / 32.0) ** k1) * (y1 - y0)) for i in range(33)]
    els.append(path(curve_d(pts1, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(pts1), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    if dual:
        pts2 = [(x0 + (x1 - x0) * (i / 32.0), y1 - ((i / 32.0) ** k2) * (y1 - y0)) for i in range(33)]
        els.append(path(curve_d(pts2), fill="none", stroke=acc["stroke"], sw=1.35, role="contour", dash="3.2,2"))
    # Optimal Youden operating point & crosshair
    youden_i = max(2, min(14, int(round(6 + k1 * 12))))
    yx, yy = pts1[youden_i]
    els.append(line(x0, yy, yx, yy, stroke=acc["shade"], sw=0.9, role="detail", dash="2,1.8"))
    els.append(line(yx, yy, yx, y1, stroke=acc["shade"], sw=0.9, role="detail", dash="2,1.8"))
    els.append(circle(yx, yy, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
    return els


# ===========================================================================
# SECTION III: PHARMACOKINETICS, PHARMACODYNAMICS & DOSE-RESPONSE (Archetypes 15–18)
# ===========================================================================

def arch_pk_concentration_time(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """15. Pharmacokinetic plasma concentration-time curves (Cmax, Tmax, AUC, t1/2, IV/oral/multi-dose)."""
    els: List[str] = []
    route = sp.get("route", "oral")  # oral, iv_bolus, iv_infusion, multidose, enterohepatic
    ka = sp.get("ka", 2.2)
    ke = sp.get("ke", 0.35)
    shade_auc = sp.get("shade_auc", True)
    show_half = sp.get("show_half", True)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=4, grid=True))

    n_s = 64
    raw_vals: List[Tuple[float, float]] = []
    for i in range(n_s + 1):
        u = i / n_s
        t = u * 10.0
        if route == "iv_bolus":
            c = 0.68 * math.exp(-ka * 0.45 * t) + 0.32 * math.exp(-ke * 0.4 * t)
        elif route == "iv_infusion":
            t_stop = 4.2 + (v % 3) * 0.5
            if t <= t_stop:
                c = 1.0 - math.exp(-ke * 1.4 * t)
            else:
                c = (1.0 - math.exp(-ke * 1.4 * t_stop)) * math.exp(-ke * 1.4 * (t - t_stop))
        elif route == "multidose":
            tau = 2.0
            c = 0.0
            for d_k in range(5):
                dt = t - d_k * tau
                if dt > 0:
                    c += bateman_fn(dt, ka, ke)
        elif route == "enterohepatic":
            c = bateman_fn(t, ka, ke) + 0.42 * bateman_fn(max(0.0, t - 3.6), ka * 1.2, ke * 1.1)
        else:
            c = bateman_fn(t, ka, ke)
        raw_vals.append((u, c))

    c_max = max(c for _, c in raw_vals) or 1.0
    pts = [(x0 + (x1 - x0 - 2.0) * u, y1 - (c / c_max) * (y1 - y0 - 8.0)) for u, c in raw_vals]

    if shade_auc:
        els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Find Cmax / Tmax point (handle IV bolus C0 at t=0 cleanly with no zero-length line)
    peak_i = max(range(len(raw_vals)), key=lambda i: raw_vals[i][1])
    px_max, py_max = pts[peak_i]
    if px_max > x0 + 2.0:
        els.append(line(x0, py_max, px_max, py_max, stroke=acc["stroke"], sw=1.0, role="detail", dash="2.8,2"))
        els.append(line(px_max, py_max, px_max, y1, stroke=acc["stroke"], sw=1.0, role="detail", dash="2.8,2"))
    else:
        # IV bolus C0 intercept indicator bracket
        els.append(line(x0, py_max, x0 + 12.0, py_max, stroke=acc["stroke"], sw=1.05, role="detail", dash="2.8,2"))
        els.append(line(x0 + 12.0, py_max - 2.5, x0 + 12.0, py_max + 2.5, stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(px_max, py_max, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="contour"))

    # Half-life (t1/2) marker on descending elimination limb
    if show_half:
        half_target = c_max * 0.5
        half_i = None
        for i in range(peak_i + 1, len(raw_vals)):
            if raw_vals[i][1] <= half_target:
                half_i = i
                break
        if half_i is not None:
            hx, hy = pts[half_i]
            if hx > px_max + 2.0:
                els.append(line(px_max, hy, hx, hy, stroke=tert["stroke"], sw=1.15, role="detail"))
            els.append(line(hx, hy, hx, y1, stroke=tert["stroke"], sw=0.95, role="detail", dash="2.4,2"))
            els.append(circle(hx, hy, 2.3, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
    else:
        # Terminal elimination trough marker dot & baseline indicator
        tx_end, ty_end = pts[-4]
        els.append(circle(tx_end, ty_end, 2.2, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(line(tx_end, ty_end, tx_end, y1, stroke=tert["stroke"], sw=0.95, role="detail", dash="2.4,2"))
    return els


def arch_pkpd_hysteresis(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """16. PK/PD hysteresis loops (counter-clockwise effect-compartment delay & clockwise tolerance)."""
    els: List[str] = []
    direction = sp.get("direction", "ccw")  # ccw (delay), cw (tolerance), open_loop, indirect
    width = sp.get("width", 14.0)
    tilt = sp.get("tilt", 0.0)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))

    # Parametric loop in Concentration (x) vs Effect (y)
    # Spine follows Emax Michaelis-Menten curve; loop splits above/below spine
    n_s = 48
    loop_pts: List[Tuple[float, float]] = []
    spine_pts: List[Tuple[float, float]] = []
    sgn = 1.0 if direction == "ccw" else -1.0
    for i in range(n_s + 1):
        theta = 2.0 * math.pi * (i / n_s)
        # Concentration u goes 0 -> 1 -> 0 smoothly
        u = 0.5 * (1.0 - math.cos(theta))
        u_eff = min(1.0, max(0.0, u))
        # Emax spine height
        emax = (u_eff ** 0.72) / (0.28 + (u_eff ** 0.72))
        loop_off = sgn * math.sin(theta) * (width / 74.0) * (0.75 + 0.25 * math.sin(theta + tilt))
        if direction == "open_loop":
            loop_off += 0.10 * (theta / (2.0 * math.pi))
        px = x0 + 6.0 + (x1 - x0 - 12.0) * u_eff
        py = clamp(y1 - 6.0 - (y1 - y0 - 14.0) * (emax + loop_off), y0 + 4.0, y1 - 4.0)
        loop_pts.append((px, py))
        if i <= n_s // 2:
            sy = clamp(y1 - 6.0 - (y1 - y0 - 14.0) * emax, y0 + 4.0, y1 - 4.0)
            spine_pts.append((px, sy))

    # Fill hysteresis loop interior lightly
    els.append(path(curve_d(loop_pts) + " Z", fill=p["tint"], stroke="none"))
    # Equilibrium Emax reference spine
    els.append(path(curve_d(spine_pts), fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.8,2"))
    # Loop contour
    els.append(path(curve_d(loop_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Directional arrows along ascending (first half) and descending (second half) limbs
    for idx_a, ap in ((n_s // 4, acc), (3 * n_s // 4, tert)):
        ax1, ay1 = loop_pts[idx_a - 1]
        ax2, ay2 = loop_pts[idx_a + 1]
        ang = math.degrees(math.atan2(ay2 - ay1, ax2 - ax1))
        els.append(arrow_head_poly(ax2, ay2, ang, 4.4, ap["base"], ap["stroke"]))

    # Sampled sequential timepoint markers
    t_nodes = [loop_pts[i] for i in range(0, n_s, 6)]
    els.append(path(batch_circles_d(t_nodes, 2.0), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def arch_therapeutic_window(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """17. Therapeutic window with MEC/MTC boundaries, toxic/subtherapeutic zones & steady-state dosing."""
    els: List[str] = []
    n_doses = sp.get("n_doses", 5)
    mtc_y = sp.get("mtc_y", 36.0)
    mec_y = sp.get("mec_y", 72.0)
    profile = sp.get("profile", "ideal")  # ideal, toxic_spike, subtherapeutic, loading, sustained

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    # Shaded zones: toxic (top), therapeutic window (mid), subtherapeutic (bottom)
    els.append(rect(x0 + 0.5, y0, x1 - x0 - 1.0, mtc_y - y0, fill=acc["tint"], stroke="none"))
    els.append(rect(x0 + 0.5, mtc_y, x1 - x0 - 1.0, mec_y - mtc_y, fill=tert["tint"], stroke="none"))

    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=n_doses, n_yticks=4, grid=False))
    # MTC & MEC horizontal dashed bounds
    els.append(line(x0 + 1.0, mtc_y, x1 - 1.0, mtc_y, stroke=acc["stroke"], sw=1.2, role="detail", dash="3.2,2"))
    els.append(line(x0 + 1.0, mec_y, x1 - 1.0, mec_y, stroke=tert["stroke"], sw=1.2, role="detail", dash="3.2,2"))

    # Multi-dose plasma concentration wave
    n_s = 72
    pts: List[Tuple[float, float]] = []
    tau = 1.0 / n_doses
    for i in range(n_s + 1):
        u = i / n_s
        px = x0 + 1.5 + (x1 - x0 - 3.0) * u
        if profile == "sustained":
            # Smooth extended-release plateau inside window
            val = 0.58 * (1.0 - math.exp(-8.0 * u)) * (1.0 - 0.15 * max(0.0, u - 0.78))
            py = y1 - val * (y1 - y0 - 8.0)
        else:
            c = 0.0
            for k in range(n_doses):
                dt = u - k * tau
                if dt >= 0:
                    amp = 1.55 if (profile == "loading" and k == 0) else 1.0
                    c += amp * bateman_fn(dt * 12.0, 3.8, 0.55)
            # Scale into appropriate regime
            if profile == "toxic_spike":
                scale = 0.92
            elif profile == "subtherapeutic":
                scale = 0.42
            else:
                scale = 0.68
            norm_c = min(1.0, (c / 1.45) * scale)
            py = clamp(y1 - 3.0 - norm_c * (y1 - y0 - 6.0), y0 + 2.5, y1 - 2.5)
        pts.append((px, py))

    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Window double-headed vertical bracket on right
    bx = x1 - 5.5
    els.append(line(bx, mtc_y + 2.0, bx, mec_y - 2.0, stroke=tert["stroke"], sw=1.2, role="detail"))
    els.append(arrow_head_poly(bx, mtc_y + 2.0, -90, 3.0, tert["base"], tert["stroke"]))
    els.append(arrow_head_poly(bx, mec_y - 2.0, 90, 3.0, tert["base"], tert["stroke"]))
    return els


def arch_dose_response_sigmoid(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """18. Dose-response Hill sigmoid curves (EC50/IC50, competitive Schild shift, partial agonist)."""
    els: List[str] = []
    mode = sp.get("mode", "ec50")  # ec50, ic50, schild, noncomp, partial, hormesis
    nh = sp.get("nh", 1.5)
    ec50 = sp.get("ec50", 0.48)

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=4, grid=True))

    def build_hill(ec: float, slope: float, emin: float, emax: float, invert: bool = False) -> List[Tuple[float, float]]:
        pts = []
        for i in range(41):
            u = i / 40.0
            # Log-dose space mapped cleanly
            val = emin + (emax - emin) / (1.0 + math.exp((-1.0 if not invert else 1.0) * (slope * 9.5) * (u - ec)))
            px = x0 + 2.0 + (x1 - x0 - 4.0) * u
            py = clamp(y1 - 4.0 - val * (y1 - y0 - 10.0), y0 + 3.0, y1 - 3.0)
            pts.append((px, py))
        return pts

    if mode == "hormesis":
        # Biphasic bell-shaped dose-response
        pts = []
        for i in range(41):
            u = i / 40.0
            val = 0.15 + 0.78 * math.exp(-((u - ec50) / 0.21) ** 2) - 0.12 * u
            px = x0 + 2.0 + (x1 - x0 - 4.0) * u
            py = clamp(y1 - 4.0 - max(0.02, val) * (y1 - y0 - 10.0), y0 + 3.0, y1 - 3.0)
            pts.append((px, py))
        els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
        els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        pk = min(pts, key=lambda pt: pt[1])
        els.append(line(x0, pk[1], pk[0], pk[1], stroke=acc["shade"], sw=0.95, role="detail", dash="2.5,2"))
        els.append(line(pk[0], pk[1], pk[0], y1, stroke=acc["shade"], sw=0.95, role="detail", dash="2.5,2"))
        els.append(circle(pk[0], pk[1], 3.0, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="contour"))
        return els

    invert = mode == "ic50"
    curves = [(ec50, nh, 0.05, 0.94, invert, p)]
    if mode == "schild":
        curves.append((min(0.76, ec50 + 0.18), nh, 0.05, 0.94, False, acc))
        curves.append((min(0.88, ec50 + 0.34), nh, 0.05, 0.94, False, tert))
    elif mode == "noncomp":
        curves.append((ec50 + 0.04, nh, 0.05, 0.62, False, acc))
        curves.append((ec50 + 0.08, nh, 0.05, 0.36, False, tert))
    elif mode == "partial":
        curves.append((ec50 + 0.06, nh * 0.9, 0.05, 0.55, False, acc))
    elif mode in ("ec50", "ic50") and sp.get("compare", True):
        curves.append((min(0.82, ec50 + 0.22), nh * 0.85, 0.05, 0.94, invert, acc))

    # Upper Emax asymptote reference line
    emax_y = y1 - 4.0 - 0.94 * (y1 - y0 - 10.0)
    els.append(line(x0 + 2.0, emax_y, x1 - 2.0, emax_y, stroke=p["shade"], sw=0.9, role="detail", dash="2.4,2.2"))

    for idx_c, (ec, sl, lo, hi, inv, ap) in enumerate(curves):
        pts = build_hill(ec, sl, lo, hi, inv)
        els.append(path(curve_d(pts), fill="none", stroke=ap["stroke"], sw=1.55 if idx_c == 0 else 1.35, role="contour", dash=None if idx_c < 2 else "3,2"))
        # Inflection point (EC50 / IC50)
        ix = x0 + 2.0 + (x1 - x0 - 4.0) * ec
        iy = y1 - 4.0 - 0.5 * (lo + hi) * (y1 - y0 - 10.0)
        if idx_c == 0:
            els.append(line(x0, iy, ix, iy, stroke=ap["shade"], sw=0.95, role="detail", dash="2.5,2"))
            els.append(line(ix, iy, ix, y1, stroke=ap["shade"], sw=0.95, role="detail", dash="2.5,2"))
        els.append(circle(ix, iy, 2.7, fill=ap["base"], stroke=ap["stroke"], sw=1.05, role="detail"))

    if mode == "schild":
        # Rightward shift arrow at EC50 level
        iy = y1 - 4.0 - 0.5 * 0.99 * (y1 - y0 - 10.0)
        ax1 = x0 + 2.0 + (x1 - x0 - 4.0) * (ec50 + 0.04)
        ax2 = x0 + 2.0 + (x1 - x0 - 4.0) * (min(0.88, ec50 + 0.30))
        els.append(path(arrow_d(ax1, iy - 7.0, ax2, iy - 7.0, 3.2), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
    return els


# ===========================================================================
# SECTION IV: POINT-OF-CARE & MOLECULAR DIAGNOSTICS (Archetypes 19–22)
# ===========================================================================

def arch_lateral_flow_assay(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """19. Lateral-flow immunochromatographic rapid diagnostic strip/cassette (C/T/multiplex lines)."""
    els: List[str] = []
    orient = sp.get("orient", "horiz")  # horiz, vert, dual_cassette
    bands = sp.get("bands", ["C", "T1"])  # subset of C, T1, T2, T3
    droplet = sp.get("droplet", True)

    if orient == "vert":
        # Vertical dipstick / cassette
        els.append(rect(42, 18, 44, 92, rx=7.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Readout window & top absorbent wicking pad strip
        els.append(rect(53, 28, 22, 42, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(54, 21.5, 20, 4.2, rx=1.2, fill=p["base"], stroke="none"))
        # Sample well at bottom
        els.append(ellipse(64, 88, 10.5, 7.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(64, 88, 6.2, 4.2, fill=p["base"], stroke="none"))
        band_ys = {"C": 35.5 + (v % 5) * 0.5, "T1": 47.0 + (v % 6) * 0.8, "T2": 57.5 + (v % 4) * 0.6, "T3": 64.0}
        for b in bands:
            by = band_ys[b]
            col = p["stroke"] if b == "C" else (acc["base"] if b == "T1" else tert["base"])
            els.append(rect(55, by - 1.8, 18, 3.6, rx=1.0, fill=col, stroke="none"))
        if droplet:
            dx_d = 64.0 + (v % 5 - 2) * 1.2
            els.append(path(f"M {fmt(dx_d)} 98 Q {fmt(dx_d + 5)} 104 {fmt(dx_d)} 108 Q {fmt(dx_d - 5)} 104 {fmt(dx_d)} 98 Z", fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        # Side grip grooves
        els.append(line(45, 42, 45, 62, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(line(83, 42, 83, 62, stroke=p["shade"], sw=1.0, role="detail"))
        return els

    if orient == "dual_cassette":
        # Dual-channel multiplex cassette (e.g., Flu A/B + SARS)
        els.append(rect(18, 32, 92, 64, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for ry, row_b in ((44.0, ["C", "T1"]), (70.0, bands)):
            els.append(circle(31, ry + 6, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(31, ry + 6, 3.5, fill=p["base"], stroke="none"))
            els.append(rect(46, ry, 54, 12, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
            bx_map = {"C": 88.0, "T1": 72.0, "T2": 58.0, "T3": 52.0}
            for b in row_b:
                bx = bx_map[b]
                col = p["stroke"] if b == "C" else (acc["base"] if b == "T1" else tert["base"])
                els.append(rect(bx - 1.8, ry + 1.5, 3.6, 9.0, rx=0.9, fill=col, stroke="none"))
        return els

    # Standard horizontal cassette with conjugate flow & optional sample droplet
    cw_h = 36.0 + (v % 4) * 2.0
    els.append(rect(16, 64 - cw_h / 2, 96, cw_h, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Sample well on left
    els.append(ellipse(30, 64, 7.2, 8.8 + (v % 3) * 0.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(ellipse(30, 64, 4.0, 5.2, fill=p["base"], stroke="none"))
    # Nitrocellulose readout window
    els.append(rect(46, 52, 54, 24, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    # Conjugate release pad strip between sample well and nitrocellulose membrane
    els.append(rect(39.5, 55, 4.0, 18, rx=1.0, fill=tert["tint"], stroke=tert["stroke"], sw=0.9, role="detail"))
    # Absorbent wicking pad detail on right
    els.append(rect(103, 52, 4.5, 24, rx=1.2, fill=p["base"], stroke="none"))
    # Immunochromatographic test/control bands
    b_shift = (v % 5 - 2) * 1.1
    bx_map = {"C": 88.0 + b_shift * 0.5, "T1": 74.0 + b_shift, "T2": 62.0 + b_shift, "T3": 53.0 + b_shift * 0.5}
    for b in bands:
        bx = bx_map[b]
        bw_b = 3.4 + (0.8 if b == "C" else (v % 3) * 0.5)
        col = p["stroke"] if b == "C" else (acc["base"] if b == "T1" else tert["base"])
        els.append(rect(bx - bw_b / 2, 54.0, bw_b, 20.0, rx=1.0, fill=col, stroke="none"))
    # Capillary flow arrow underneath cassette
    els.append(path(arrow_d(30, 94, 88 + (v % 4) * 3.0, 94, 3.4), fill="none", stroke=p["shade"], sw=1.2, role="detail"))
    if droplet:
        dy_d = 20.0 + (v % 4) * 1.8
        els.append(path(f"M 30 {fmt(dy_d)} Q 35 {fmt(dy_d + 8.5)} 30 {fmt(dy_d + 14.5)} Q 25 {fmt(dy_d + 8.5)} 30 {fmt(dy_d)} Z", fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
    return els


def arch_poc_microfluidic_cartridge(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """20. Point-of-care microfluidic diagnostic cartridge (card, centrifugal disc, blister pouch)."""
    els: List[str] = []
    form = sp.get("form", "card")  # card, disc, blister
    turns = sp.get("turns", 4)
    n_chambers = sp.get("n_chambers", 3)

    if form == "disc":
        # Centrifugal lab-on-a-disc microfluidic rotor
        els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 10, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        n_sec = max(3, min(6, n_chambers + 1))
        for k in range(n_sec):
            ang = math.radians(-90 + 360.0 * k / n_sec + v * 11.0)
            ang2 = ang + math.radians(16.0 + (v % 5) * 1.5)
            x1, y1 = 64 + 13 * math.cos(ang), 64 + 13 * math.sin(ang)
            x2, y2 = 64 + 26 * math.cos(ang), 64 + 26 * math.sin(ang)
            x3, y3 = 64 + 34 * math.cos(ang2), 64 + 34 * math.sin(ang2)
            els.append(path(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} L {fmt(x3)} {fmt(y3)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
            ap = acc if k % 2 == 0 else tert
            els.append(circle(x3, y3, 3.8 + (v % 4) * 0.25, fill=ap["base"], stroke=ap["stroke"], sw=1.0, role="detail"))
            els.append(circle(x2, y2, 2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if form == "blister":
        # Integrated sample-to-answer PCR blister cartridge
        els.append(rect(20, 22, 88, 84, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Top reagent blister domes
        bx_step = 70.0 / max(1, n_chambers)
        for k in range(n_chambers):
            bx = 29.0 + k * bx_step + bx_step * 0.35
            ap = [p, acc, tert][k % 3]
            els.append(ellipse(bx, 36 + ((v + k) % 3) * 1.1, 7.6 + (v % 5) * 0.35, 5.6 + (v % 4) * 0.3, fill=ap["base"], stroke=ap["stroke"], sw=1.15, role="contour"))
            els.append(line(bx, 43.2, bx, 62.0, stroke=p["stroke"], sw=1.1, role="detail"))
        # Horizontal fluidic manifold + PCR optical reaction array at bottom
        els.append(line(28, 62, 100, 62, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(30, 74, 68, 22, rx=3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        n_w = 5 + (v % 3)
        wells = [(36 + i * (56.0 / max(1, n_w - 1)), 85) for i in range(n_w)]
        n_pos = max(1, min(n_w - 1, 2 + (v % 4)))
        els.append(path(batch_circles_d(wells[:n_pos], 2.5 + (v % 3) * 0.18), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(path(batch_circles_d(wells[n_pos:], 2.5 + (v % 3) * 0.18), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Sample-loading inlet port & pneumatic valve notch on manifold
        els.append(circle(26, 62, 2.8, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(circle(102, 62, 2.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    # Credit-card microfluidic chip with serpentine mixer, valves & optical detection zone
    els.append(rect(16, 30, 96, 68, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Sample inlet + reagent inlet ports on left
    in_off = (v % 5) * 1.4
    els.append(circle(27, 44 + in_off, 4.3 + (v % 3) * 0.25, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
    els.append(circle(27, 84 - in_off, 4.3 + (v % 3) * 0.25, fill=tert["base"], stroke=tert["stroke"], sw=1.2, role="contour"))
    # Y-junction into serpentine mixing channel
    serp = [f"M 31.5 {fmt(44 + in_off)} L 40 64 M 31.5 {fmt(84 - in_off)} L 40 64 L 46 64"]
    sx = 46.0
    step_x = 30.0 / max(2, turns)
    amp_s = 20.0 + (v % 4) * 1.2
    for k in range(turns):
        y_hi = (64.0 - amp_s) if k % 2 == 0 else (64.0 + amp_s)
        serp.append(f"L {fmt(sx)} {fmt(y_hi)} L {fmt(sx + step_x)} {fmt(y_hi)}")
        sx += step_x
    serp.append(f"L {fmt(sx)} 64 L 84 64")
    els.append(path(" ".join(serp), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    # Optical detection chamber + waste outlet port
    els.append(rect(84, 52, 16, 24, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(92, 64, 4.0 + (v % 5) * 0.3, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(105.5, 64, 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Pneumatic valve nodes along channel
    v_nodes = [(40, 64), (80, 64)]
    els.append(path(batch_circles_d(v_nodes, 2.2), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def arch_isothermal_lamp_crispr_dx(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """21. Isothermal LAMP/RPA amplification & CRISPR-Dx (Cas12/Cas13) collateral cleavage readout."""
    els: List[str] = []
    mode = sp.get("mode", "lamp_curve")  # lamp_curve, crispr_cleavage, colorimetric_tubes
    n_curves = sp.get("n_curves", 3)

    if mode == "crispr_cleavage":
        # Cas12/Cas13 ribonucleoprotein bilobed body + collateral ssDNA/ssRNA FQ-reporter cleavage
        els.append(ellipse(46, 56, 22, 16, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(54, 46, 15, 11, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Target nucleic acid strand threading active cleft
        els.append(path("M 20 58 Q 45 50 70 58", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 24 62 Q 46 56 66 62", fill="none", stroke=tert["stroke"], sw=1.15, role="detail", dash="2.5,1.8"))
        # Intact quenched reporter (F--Q) entering bottom -> cleaved glowing fluorophore (F*) & quencher (Q)
        els.append(line(30, 88, 52, 88, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(circle(27, 88, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(55, 88, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Collateral cleavage arrow
        els.append(path(arrow_d(62, 72, 78, 78, 3.2), fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
        # Released glowing fluorophore starburst on right
        fx, fy = 91.0 - (v % 3) * 1.5, 44.0 + (v % 5) * 4.5
        els.append(circle(fx, fy, 5.5 + (v % 3) * 0.6, fill=acc["base"], stroke=acc["stroke"], sw=1.25, role="contour"))
        rays = []
        n_rays = 6 + (v % 4)
        for k in range(n_rays):
            a = math.radians(k * 360.0 / n_rays + v * 7.0)
            rays.append((fx + 8.0 * math.cos(a), fy + 8.0 * math.sin(a), fx + 12.2 * math.cos(a), fy + 12.2 * math.sin(a)))
        els.append(path(batch_segments_d(rays), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
        # Separated quencher dot below
        els.append(circle(92, 88, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        return els

    if mode == "colorimetric_tubes":
        # 4-tube or 5-tube isothermal colorimetric LAMP reaction strip (positive vs negative)
        n_t = sp.get("n_tubes", 4)
        pos_mask = sp.get("pos_mask", [1, 1, 0, 1])
        x0 = 22.0
        step = 84.0 / n_t
        # Top cap strip bridge
        els.append(rect(x0 - 2, 26, 88, 7, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for i in range(n_t):
            cx = x0 + (i + 0.5) * step
            is_pos = pos_mask[i % len(pos_mask)]
            ap = acc if is_pos else p
            men_y = (56.0 if is_pos else 63.0) + ((v + i) % 3) * 1.2
            # Conical microtube silhouette
            els.append(path(f"M {fmt(cx - 6.5)} 33 L {fmt(cx - 6.5)} 74 L {fmt(cx - 2.0)} 96 Q {fmt(cx)} 100 {fmt(cx + 2.0)} 96 L {fmt(cx + 6.5)} 74 L {fmt(cx + 6.5)} 33 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
            # Reaction liquid meniscus
            els.append(path(f"M {fmt(cx - 5.5)} {fmt(men_y)} L {fmt(cx - 5.5)} 74 L {fmt(cx - 1.8)} 94 Q {fmt(cx)} 97 {fmt(cx + 1.8)} 94 L {fmt(cx + 5.5)} 74 L {fmt(cx + 5.5)} {fmt(men_y)} Z", fill=ap["base"] if is_pos else p["tint"], stroke="none"))
            els.append(line(cx - 5.5, men_y, cx + 5.5, men_y, stroke=ap["stroke"], sw=1.0, role="detail"))
            if is_pos:
                els.append(circle(cx, men_y + 10.0, 1.8, fill=WHITE_LUMEN, stroke="none"))
        # Constant isothermal temperature wave underneath (65 C)
        els.append(line(20, 106, 108, 106, stroke=acc["stroke"], sw=1.3, role="contour", dash="4,2"))
        return els

    # Real-time isothermal amplification fluorescence readout curves + threshold line + NTC flatline
    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 102.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))
    y_thr = 79.0 - (v % 7) * 1.4
    els.append(line(x0 + 1.0, y_thr, x1 - 1.0, y_thr, stroke=acc["stroke"], sw=1.05, role="detail", dash="3,2"))

    pals = [p, acc, tert]
    for k in range(n_curves):
        t0 = 0.24 + k * 0.15 + (v % 8) * 0.022
        ap = pals[k % len(pals)]
        pts = []
        for i in range(41):
            u = i / 40.0
            val = 0.06 + (0.86 - k * 0.06) / (1.0 + math.exp(-16.0 * (u - t0)))
            px = x0 + 2.0 + (x1 - x0 - 4.0) * u
            py = clamp(y1 - 3.0 - val * (y1 - y0 - 8.0), y0 + 3.0, y1 - 3.0)
            pts.append((px, py))
        els.append(path(curve_d(pts), fill="none", stroke=ap["stroke"], sw=1.45, role="contour"))
        # Tt threshold crossing dot
        tx = x0 + 2.0 + (x1 - x0 - 4.0) * max(0.08, t0 - 0.07)
        els.append(circle(tx, y_thr, 2.3, fill=ap["base"], stroke=ap["stroke"], sw=0.95, role="detail"))
    # No-template control (NTC) baseline flatline
    els.append(line(x0 + 2.0, y1 - 6.0, x1 - 3.0, y1 - 6.0, stroke=p["shade"], sw=1.05, role="detail", dash="2,2"))
    return els


def arch_poc_analyzer_reader(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """22. Point-of-care clinical blood-gas / immunoassay / hematology cartridge reader."""
    els: List[str] = []
    style = sp.get("style", "handheld")  # handheld, benchtop, rotor_unit
    screen_mode = sp.get("screen_mode", "bars")  # bars, wave, gauge

    if style == "benchtop":
        # Compact angled benchtop blood-gas / HbA1c clinical analyzer
        els.append(polygon([(22, 30), (96, 30), (108, 98), (18, 98)], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(28, 38, 44, 28, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        # Cartridge bay on right
        els.append(rect(78, 44, 18, 36, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(82, 54, 10, 18, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Bottom feet & front status LED indicators
        els.append(rect(24, 98, 12, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(90, 98, 12, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(32, 78, 2.4, fill=tert["base"], stroke=tert["stroke"], sw=0.9, role="detail"))
        els.append(line(38, 78, 66, 78, stroke=p["shade"], sw=1.1, role="detail"))
        sx, sy, sw, sh = 31.0, 41.0, 38.0, 22.0
    elif style == "rotor_unit":
        # Desktop rotary disc immunoassay analyzer
        els.append(rect(22, 24, 84, 80, rx=7.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Top circular rotor lid + lid latch + status LED
        els.append(circle(64, 52, 21, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 52, 7, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        dc = [(64 + 13.5 * math.cos(math.radians(k * 60 + v * 15)), 52 + 13.5 * math.sin(math.radians(k * 60 + v * 15))) for k in range(6)]
        els.append(path(batch_circles_d(dc, 2.4), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        els.append(circle(32, 34, 2.4, fill=tert["base"], stroke=tert["stroke"], sw=0.9, role="detail"))
        els.append(circle(96, 34, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        # Front status readout strip
        els.append(rect(32, 80, 64, 16, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        sx, sy, sw, sh = 35.0, 82.5, 58.0, 11.0
    else:
        # Handheld clinical POC cartridge meter
        els.append(rect(36, 18, 56, 82, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(44, 26, 40, 34, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        # Keypad button grid + status indicator LED
        btns = [(50 + c * 14, 72 + r * 11) for r in range(2) for c in range(3)]
        els.append(path(batch_circles_d(btns, 2.6), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(84, 22, 1.9, fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))
        # Bottom cartridge inserted into slot with slot bezel
        els.append(line(48, 96, 80, 96, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(rect(52, 96, 24, 14, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 104, 2.5, fill=acc["base"], stroke="none"))
        sx, sy, sw, sh = 47.0, 29.0, 34.0, 28.0

    # Screen readout content
    if screen_mode == "bars":
        n_b = 4 + (v % 3)
        bw = (sw - (n_b - 1) * 2.0) / n_b
        for k in range(n_b):
            bh = sh * (0.35 + 0.55 * ((k * 0.37 + v * 0.19) % 1.0))
            els.append(rect(sx + k * (bw + 2.0), sy + sh - bh, bw, bh, rx=0.8, fill=acc["base"] if k == n_b - 1 else p["base"], stroke="none"))
    elif screen_mode == "wave":
        pts = [(sx + sw * i / 16.0, sy + sh * 0.5 - sh * 0.34 * math.sin(i * 0.8 + v)) for i in range(17)]
        els.append(polyline(pts, stroke=acc["stroke"], sw=1.25, role="detail"))
    else:
        # Semi-circular clinical status gauge
        cx, cy = sx + sw * 0.5, sy + sh * 0.85
        r_g = min(sw * 0.38, sh * 0.72)
        els.append(path(f"M {fmt(cx - r_g)} {fmt(cy)} A {fmt(r_g)} {fmt(r_g)} 0 0 1 {fmt(cx + r_g)} {fmt(cy)}", fill="none", stroke=p["base"], sw=1.5, role="contour"))
        ang = math.radians(-150 + (v % 11) * 11.5)
        els.append(line(cx, cy, cx + r_g * 0.82 * math.cos(ang), cy + r_g * 0.82 * math.sin(ang), stroke=acc["stroke"], sw=1.35, role="detail"))
        els.append(circle(cx, cy, 2.0, fill=p["stroke"], stroke="none"))
    return els


# ===========================================================================
# SECTION V: WEARABLES & DIGITAL HEALTH BIOMARKERS (Archetypes 23–27)
# ===========================================================================

def arch_wearable_ecg_patch(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """23. Wearable adhesive ECG patch with snap electrodes, P-QRS-T waveform & wireless arcs."""
    els: List[str] = []
    shape = sp.get("shape", "hourglass")  # hourglass, oval, hex_wing, diagonal
    rhythm = sp.get("rhythm", "sinus")  # sinus, tachy, afib, st_elev
    wireless = sp.get("wireless", True)

    if shape == "hourglass":
        els.append(
            path(
                "M 24 44 C 24 34 38 34 48 40 Q 64 46 80 40 C 90 34 104 34 104 44 "
                "L 104 84 C 104 94 90 94 80 88 Q 64 82 48 88 C 38 94 24 94 24 84 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
    elif shape == "hex_wing":
        els.append(
            polygon(
                [(20, 56), (34, 40), (94, 40), (108, 56), (108, 72), (94, 88), (34, 88), (20, 72)],
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
    elif shape == "diagonal":
        els.append(rect(22, 46, 84, 36, rx=16.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour", transform="rotate(-18 64 64)"))
    else:
        els.append(rect(18, 40, 92, 48, rx=22.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Flanking Ag/AgCl snap electrodes
    for ex in (33.0, 95.0):
        els.append(circle(ex, 64, 6.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(ex, 64, 2.8, fill=p["shade"], stroke="none"))

    # Central waterproof electronics pod + status LED indicator
    els.append(rect(45, 48, 38, 32, rx=6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(78, 53, 1.8, fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))

    # Crisp P-QRS-T ECG trace inside central pod (parameterized amplitude/phase per variant)
    amp_d = (v % 4) * 1.1
    if rhythm == "tachy":
        ecg_pts = [(48, 66), (52, 66), (54, 68), (56, 54 - amp_d * 0.5), (58, 72 + amp_d * 0.4), (60, 66), (64, 66), (66, 68), (68, 54 - amp_d * 0.5), (70, 72), (72, 66), (76, 66), (79, 64)]
    elif rhythm == "st_elev":
        ecg_pts = [(48, 68), (53, 68), (55, 65), (57, 68), (59, 71), (62, 53 - amp_d * 0.5), (65, 60 - amp_d * 0.4), (70, 58 - amp_d * 0.3), (74, 65), (80, 68)]
    elif rhythm == "afib":
        ecg_pts = [(48, 67), (50, 65), (52, 68), (54, 66), (56, 55 - amp_d * 0.5), (58, 72), (60, 66), (63, 68), (66, 65), (69, 67), (72, 56 - amp_d * 0.4), (74, 71), (77, 66), (80, 67)]
    else:
        ecg_pts = [(48, 66), (52, 66), (54, 63 - amp_d * 0.3), (56, 66), (59, 69), (62, 53 - amp_d * 0.6), (65, 73 + amp_d * 0.4), (68, 66), (72, 62 - amp_d * 0.3), (76, 66), (80, 66)]
    els.append(polyline(ecg_pts, stroke=acc["stroke"], sw=1.35, role="contour"))

    # Wireless telemetry signal arcs above patch
    if wireless:
        n_arcs = 2 + (v % 2)
        for k in range(n_arcs):
            r_arc = 8.0 + k * 5.2 + (v % 3) * 0.6
            ax1 = 64 - r_arc * 0.72
            ax2 = 64 + r_arc * 0.72
            ay = 34.0 - (r_arc - 8.0) * 0.55
            els.append(path(f"M {fmt(ax1)} {fmt(ay)} Q 64 {fmt(ay - r_arc * 0.48)} {fmt(ax2)} {fmt(ay)}", fill="none", stroke=tert["stroke"], sw=1.15, role="detail"))
    return els


def arch_continuous_glucose_monitor(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """24. Continuous glucose monitor (CGM) on-body sensor, subcutaneous filament & AGP TIR trace."""
    els: List[str] = []
    view = sp.get("view", "dermal_cutaway")  # dermal_cutaway, coin_top, agp_combo
    angle = sp.get("angle", 90.0)  # filament insertion angle

    if view == "coin_top":
        # Top-down circular adhesive patch + low-profile CGM transmitter disc + wireless waves
        r_out = 31.5 + (v % 8) * 0.9
        els.append(circle(64, 68, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Breathable adhesive flange micro-perforations around perimeter
        n_perf = 8 + (v % 5)
        perf_pts = [(64 + (r_out - 4.2) * math.cos(math.radians(k * 360.0 / n_perf + v * 9.0)), 68 + (r_out - 4.2) * math.sin(math.radians(k * 360.0 / n_perf + v * 9.0))) for k in range(n_perf)]
        els.append(path(batch_circles_d(perf_pts, 1.35), fill=WHITE_LUMEN, stroke=p["shade"], sw=0.85, role="detail"))
        els.append(circle(64, 68, r_out - 9.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 68, r_out - 16.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Transmitter alignment tab & status LED
        els.append(circle(64 + (r_out - 12.8) * math.cos(math.radians(-45 + v * 15)), 68 + (r_out - 12.8) * math.sin(math.radians(-45 + v * 15)), 2.0, fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))
        # Glucose drop glyph inside center
        els.append(path("M 64 58 Q 71 67 64 76 Q 57 67 64 58 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Wireless arcs top (strictly >= y=16.5)
        for k_a in range(2):
            r_a = 9.0 + k_a * 6.0 + (v % 5) * 1.1
            ay_e = 28.5 - k_a * 4.0
            ay_c = max(16.5, ay_e - 6.0)
            els.append(path(f"M {fmt(64 - r_a)} {fmt(ay_e)} Q 64 {fmt(ay_c)} {fmt(64 + r_a)} {fmt(ay_e)}", fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))
        return els

    if view == "agp_combo":
        # Top compact CGM transmitter dome + bottom Ambulatory Glucose Profile (AGP) Time-in-Range band
        els.append(path("M 42 40 Q 42 24 64 24 Q 86 24 86 40 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(34, 38, 60, 5, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(64, 43, 64, 54, stroke=acc["stroke"], sw=1.35, role="detail"))
        # AGP plot box below
        x0, y0, x1, y1 = 20.0, 58.0, 108.0, 104.0
        els.append(rect(x0, 70, x1 - x0, 20, fill=tert["tint"], stroke="none"))  # 70-180 mg/dL TIR band
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3, grid=False))
        els.append(line(x0 + 1, 70, x1 - 1, 70, stroke=tert["stroke"], sw=0.95, role="detail", dash="2.5,2"))
        els.append(line(x0 + 1, 90, x1 - 1, 90, stroke=tert["stroke"], sw=0.95, role="detail", dash="2.5,2"))
        pts = [(x0 + 2 + (x1 - x0 - 4) * i / 20.0, clamp(80 - 11 * math.sin(i * 0.55 + v * 0.6) - 4 * math.cos(i * 0.25), y0 + 3, y1 - 3)) for i in range(21)]
        els.append(path(curve_d(pts), fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))
        return els

    # Dermal cross-section: epidermis/dermis/subcutaneous tissue + on-body dome + enzymatic filament
    # Subcutaneous tissue band
    els.append(rect(18, 58, 92, 12, rx=1.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(18, 70, 92, 34, rx=2.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.2, role="contour"))
    # Adhesive flange + transmitter dome on skin surface
    els.append(rect(30, 52, 68, 6.5, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path("M 40 52 C 40 34 88 34 88 52 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(56, 40, 16, 6, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    # Flexible enzymatic interstitial filament at specified angle
    rad = math.radians(angle)
    fx2 = clamp(64.0 + 32.0 * math.cos(rad), 28.0, 100.0)
    fy2 = clamp(58.0 + 32.0 * math.sin(rad), 68.0, 98.0)
    els.append(line(64.0, 52.0, fx2, fy2, stroke=acc["stroke"], sw=1.5, role="contour"))
    # Interstitial glucose molecules around sensing tip
    mol_pts = [(fx2 + 9 * math.cos(a), fy2 + 7 * math.sin(a)) for a in (0.4, 1.8, 3.0, 4.4, 5.5)]
    els.append(path(batch_circles_d(mol_pts, 1.8), fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))
    # Telemetry signal waves above dome
    for r_a in (9.0, 15.0):
        els.append(path(f"M {fmt(64 - r_a)} {fmt(29 - (r_a - 9) * 0.6)} Q 64 {fmt(22 - (r_a - 9) * 0.7)} {fmt(64 + r_a)} {fmt(29 - (r_a - 9) * 0.6)}", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
    return els


def arch_ppg_optical_smartwatch(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """25. PPG optical clinical smartwatch (front biometric display & rear dual-LED sensor array)."""
    els: List[str] = []
    view = sp.get("view", "front_ppg")  # front_ppg, rear_optical, wrist_side
    case_shape = sp.get("case_shape", "rounded_sq")  # rounded_sq, round

    if view == "rear_optical":
        # Underside of optical smartwatch showing central photodiode flanked by green/red/IR LEDs
        els.append(rect(50, 16, 28, 18, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(50, 94, 28, 18, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 30, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 21, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        # Central square photodiode detector
        els.append(rect(58, 58, 12, 12, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Flanking green & red/IR LED emitters (4, 6, or 8)
        n_led = sp.get("n_led", 4)
        rot_l = (v % 11) * 7.5
        for k in range(n_led):
            ang = math.radians(45 + rot_l + 360.0 * k / n_led)
            lx, ly = 64 + 14.5 * math.cos(ang), 64 + 14.5 * math.sin(ang)
            ap = tert if k % 2 == 0 else acc
            els.append(circle(lx, ly, 2.9 + (k % 2) * 0.4, fill=ap["base"], stroke=ap["stroke"], sw=1.0, role="detail"))
        return els

    if view == "wrist_side":
        # Side optical cross-section: watch casing emitting optical cones into arterial capillary bed
        els.append(rect(34, 24, 60, 22, rx=5.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(18, 31, 16, 9, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(94, 31, 16, 9, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Optical light cone down to dermal tissue & arterial vessel
        sp_c = 10.0 + (v % 4) * 2.2
        els.append(polygon([(52, 46), (52 - sp_c, 74), (52 + sp_c, 74)], fill=tert["tint"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(polygon([(76, 46), (76 - sp_c, 74), (76 + sp_c, 74)], fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
        # Dermal layer + pulsatile artery
        els.append(rect(20, 74, 88, 28, rx=4.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25, role="contour"))
        ay_off = 5.0 + (v % 3) * 1.5
        els.append(path(f"M 22 88 Q 42 {fmt(88 - ay_off)} 64 88 Q 86 {fmt(88 + ay_off)} 106 88", fill="none", stroke=acc["stroke"], sw=1.6, role="contour"))
        els.append(circle(52, 46, 2.5, fill=tert["base"], stroke=tert["stroke"], sw=0.9, role="detail"))
        els.append(circle(76, 46, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        els.append(circle(64, 46, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Front clinical smartwatch face with PPG dicrotic-notch waveform + side crown
    els.append(rect(48, 16, 32, 20, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(48, 92, 32, 20, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    if case_shape == "round":
        els.append(circle(64, 64, 29, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 22, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(93, 58, 4.5, 12, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        els.append(rect(36, 34, 56, 60, rx=12.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(43, 41, 42, 46, rx=7.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(92, 54, 4.5, 14, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    # PPG pulse wave with dicrotic notch inside watch display
    pk_h = 52.0 + (v % 5) * 1.4
    ppg_pts = [(46, 70), (50, 70), (54, pk_h), (58, 63), (61, 59 + (v % 3)), (66, 70), (70, pk_h + 1.5), (74, 64), (77, 60 + (v % 3)), (82, 70)]
    els.append(polyline(ppg_pts, stroke=acc["stroke"], sw=1.4, role="contour"))
    # SpO2 / HR status indicator dots at top of screen
    els.append(circle(53, 49, 2.2, fill=acc["base"], stroke="none"))
    els.append(line(58, 49, 71 + (v % 4) * 2.0, 49, stroke=tert["stroke"], sw=1.35, role="detail"))
    return els


def arch_actigraphy_smart_ring(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """26. Smart ring optical/temperature wearable & circadian actigraphy / sleep hypnogram."""
    els: List[str] = []
    mode = sp.get("mode", "ring_sensors")  # ring_sensors, circadian_ring, sleep_hypnogram

    if mode == "circadian_ring":
        # 24-hour polar actigraphy activity ring around bevelled smart-ring core
        els.append(circle(64, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 15, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # 3 inner optical/temp sensor bumps
        for ang_d in (45, 90, 135):
            a = math.radians(ang_d)
            els.append(circle(64 + 13.0 * math.cos(a), 64 + 13.0 * math.sin(a), 2.1, fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
        # Radial 24-hour actigraphy activity bars (batched into 2 paths: active day vs rest night)
        day_segs, night_segs = [], []
        for h in range(24):
            a = math.radians(-90 + h * 15.0)
            is_day = 6 <= h <= 20
            amp = (9.0 + 11.0 * abs(math.sin(h * 0.45 + v * 0.4))) if is_day else (3.0 + 3.0 * ((h + v) % 2))
            r0, r1 = 27.0, min(46.0, 27.0 + amp)
            seg = (64 + r0 * math.cos(a), 64 + r0 * math.sin(a), 64 + r1 * math.cos(a), 64 + r1 * math.sin(a))
            if is_day:
                day_segs.append(seg)
            else:
                night_segs.append(seg)
        els.append(path(batch_segments_d(day_segs), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(batch_segments_d(night_segs), fill="none", stroke=tert["stroke"], sw=1.3, role="detail"))
        # 24-hour cardinal clock tick marks & circadian phase dot
        card_segs = [(64 + 17 * math.cos(math.radians(a)), 64 + 17 * math.sin(math.radians(a)), 64 + 22 * math.cos(math.radians(a)), 64 + 22 * math.sin(math.radians(a))) for a in (0, 90, 180, 270)]
        els.append(path(batch_segments_d(card_segs), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        return els

    if mode == "sleep_hypnogram":
        # Top smart-ring silhouette + bottom nocturnal sleep-stage hypnogram (Wake/REM/Light/Deep)
        els.append(ellipse(64, 34, 24, 14, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 34, 14, 7.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(58, 41, 2.0, fill=acc["base"], stroke="none"))
        els.append(circle(64, 42, 2.0, fill=tert["base"], stroke="none"))
        els.append(circle(70, 41, 2.0, fill=acc["base"], stroke="none"))
        # Hypnogram step trace
        x0, y0, x1, y1 = 20.0, 56.0, 108.0, 104.0
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=3, grid=True))
        stages = [0, 2, 3, 3, 2, 1, 2, 3, 2, 1, 2, 1, 0]
        pts = []
        for i, st in enumerate(stages):
            # Vary sleep architecture per clinical condition (insomnia, REM, slow-wave, apnea)
            st_v = (st + ((v + i) % 3 == 0 and i in (3, 5, 7, 9))) % 4
            px = x0 + 2.0 + (x1 - x0 - 4.0) * (i / (len(stages) - 1))
            py = y0 + 6.0 + st_v * 11.2 + (v % 7) * 0.25
            if pts:
                pts.append((px, pts[-1][1]))
            pts.append((px, py))
        els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # REM sleep highlight blocks
        els.append(rect(51 + (v % 6) * 1.3, y0 + 14.5, 9, 5.5, rx=1.0, fill=acc["base"], stroke="none"))
        els.append(rect(79 + (v % 5) * 1.4, y0 + 14.5, 11, 5.5, rx=1.0, fill=acc["base"], stroke="none"))
        return els

    # Precision bevelled smart-ring oblique view with internal optical/NTC temperature domes
    rx_r = 34.0 + (v % 4) * 1.2
    els.append(ellipse(64, 62, rx_r, 25.0 + (v % 3) * 1.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(ellipse(64, 57, rx_r - 2.0, 21.0 + (v % 3) * 0.8, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(64, 57, rx_r - 14.0, 13.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    # Inner optical PPG + skin-temperature sensor bumps along lower inner rim
    for bx, by, ap in ((52, 67, tert), (64, 70, acc), (76, 67, tert)):
        els.append(circle(bx, by, 2.8 + (v % 2) * 0.4, fill=ap["base"], stroke=ap["stroke"], sw=1.0, role="detail"))
    # Triaxial accelerometer motion arcs flanking ring
    els.append(path("M 20 52 Q 16 62 20 72", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
    els.append(path("M 108 52 Q 112 62 108 72", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
    # Bottom pulse telemetry indicator line
    pk_r = 90.0 + (v % 4) * 1.2
    els.append(polyline([(34, 98), (48, 98), (53, pk_r), (58, 102), (63, 98), (78, 98), (83, pk_r + 2.0), (88, 98), (94, 98)], stroke=acc["stroke"], sw=1.3, role="contour"))
    return els


def arch_digital_biomarker_telemetry(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """27. Multi-channel digital biomarker telemetry streams (ECG, PPG, respiration, gait, HRV)."""
    els: List[str] = []
    n_ch = sp.get("n_ch", 3)
    kind = sp.get("kind", "cardiopulm")  # cardiopulm, gait_neuro, sleep_spo2
    alert_box = sp.get("alert_box", True)

    # Outer monitor telemetry frame
    els.append(rect(18, 22, 92, 84, rx=5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    # Top telemetry header strip
    els.append(rect(18, 22, 92, 11, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(26, 27.5, 2.1, fill=acc["base"], stroke="none"))
    els.append(circle(33, 27.5, 2.1, fill=tert["base"], stroke="none"))
    els.append(circle(40, 27.5, 2.1, fill=p["base"], stroke="none"))
    # Wireless indicator on top right of header
    els.append(path("M 96 29 Q 100 24 104 29", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    y_top, y_bot = 38.0, 100.0
    ch_h = (y_bot - y_top) / n_ch
    pals = [acc, p, tert, p]
    for c_i in range(n_ch):
        yc = y_top + (c_i + 0.5) * ch_h
        ap = pals[c_i % len(pals)]
        if c_i > 0:
            els.append(line(21, y_top + c_i * ch_h, 107, y_top + c_i * ch_h, stroke=p["tint"], sw=0.95, role="detail"))
        pts: List[Tuple[float, float]] = []
        n_s = 36
        for i in range(n_s + 1):
            u = i / n_s
            px = 22.0 + 84.0 * u
            if c_i == 0 and kind == "cardiopulm":
                # Sharp periodic ECG QRS spikes
                ph = (u * (3.0 + (v % 2)) + 0.15) % 1.0
                if 0.42 < ph < 0.48:
                    dy = -ch_h * 0.38
                elif 0.48 <= ph < 0.52:
                    dy = ch_h * 0.22
                elif 0.62 < ph < 0.72:
                    dy = -ch_h * 0.14
                else:
                    dy = 0.0
            elif c_i == 1 and kind == "gait_neuro":
                # High-frequency tremor / accelerometer burst
                dy = ch_h * 0.30 * math.sin(u * 38.0 + v) * (0.4 + 0.6 * math.sin(u * math.pi))
            elif c_i == 2:
                # Smooth respiratory / SpO2 slow wave
                dy = ch_h * 0.26 * math.sin(u * 2.0 * math.pi * (1.5 + 0.5 * (v % 2)) + v * 0.4)
            else:
                # Dicrotic-notch PPG / cadence oscillation
                dy = -ch_h * 0.26 * (math.sin(u * 14.0 + v) + 0.35 * math.sin(u * 28.0 + v))
            pts.append((px, clamp(yc + dy, 35.0, 103.0)))
        els.append(path(curve_d(pts), fill="none", stroke=ap["stroke"], sw=1.35, role="contour"))

    if alert_box:
        # Anomaly / arrhythmia event detection window overlay
        ax = 54.0 + (v % 4) * 7.0
        els.append(rect(ax, 36, 18, 66, rx=2.0, fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
        els.append(circle(ax + 9.0, 36.0, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# SECTION VI: CLINICAL IMAGING & RADIATION MODALITIES (Archetypes 28–33)
# ===========================================================================

def arch_mri_scanner(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """28. Superconducting MRI bore scanner, RF coils & open-MRI magnet gantry."""
    els: List[str] = []
    style = sp.get("style", "front_bore")  # front_bore, oblique_couch, open_mri, rf_coil
    bore_r = sp.get("bore_r", 17.0)

    if style == "open_mri":
        # Open C-arm permanent/superconducting MRI magnet with twin horizontal poles
        els.append(rect(22, 22, 84, 18, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(22, 86, 84, 18, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(88, 36, 18, 54, rx=4.0, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Patient table sliding into open gap + table support pedestal & cryocooler vents
        els.append(rect(18, 66, 68, 7.5, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(28, 73.5, 16, 12.5, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(32, 31, 76, 31, stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        # Vertical B0 magnetic field flux arrows between poles
        n_flux = 3 + (v % 3)
        segs = [(28 + i * (48.0 / max(1, n_flux - 1)), 43, 28 + i * (48.0 / max(1, n_flux - 1)), 62) for i in range(n_flux)]
        els.append(path(batch_segments_d(segs), fill="none", stroke=acc["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        # Imaging FOV target ring
        els.append(circle(50 + (v % 4) * 3.0, 56, 6.8 + (v % 3) * 0.9, fill="none", stroke=tert["stroke"], sw=1.2, role="detail"))
        return els

    if style == "rf_coil":
        # Birdcage head / knee RF phased-array coil schematic
        els.append(rect(34, 24, 60, 80, rx=16.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Top and bottom end-rings
        els.append(ellipse(64, 34, 24, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64, 94, 24, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Longitudinal birdcage rungs + end-ring tuning capacitor nodes
        n_r = 4 + (v % 5)
        r_segs = []
        cap_pts = []
        for k in range(n_r):
            rx = 43.0 + 42.0 * k / max(1, n_r - 1)
            r_segs.append((rx, 39.0, rx, 89.0))
            cap_pts.append((rx, 39.0))
            cap_pts.append((rx, 89.0))
        els.append(path(batch_segments_d(r_segs), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(batch_circles_d(cap_pts, 1.65), fill=tert["base"], stroke=tert["stroke"], sw=0.85, role="detail"))
        # RF feed cable stub at base
        els.append(rect(58, 104, 12, 6, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Central RF excitation pulse ring + phantom/head silhouette
        els.append(circle(64, 64, 11.2 + (v % 6) * 0.45, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 64, 4.6 + (v % 4) * 0.35, fill=acc["tint"], stroke=acc["stroke"], sw=1.0, role="detail"))
        return els

    if style == "oblique_couch":
        # Side/3-4 MRI gantry housing + extended motorized patient couch + gradient coils
        els.append(rect(56, 20, 48, 72, rx=10.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(68, 54, 15, 22, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(68, 54, 9.5 + (v % 4) * 0.4, 15, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        # Gantry control bezel & cryogen vent detail
        els.append(rect(86, 30, 12, 16, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Motorized sliding table entering bore
        els.append(rect(18, 58, 58, 8.5, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(28, 66.5, 22, 34, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Base plinth
        els.append(rect(20, 92, 88, 12, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Slice plane laser alignment indicator
        lx_m = 30.0 + (v % 9) * 2.8
        els.append(line(lx_m, 40, lx_m, 66, stroke=acc["stroke"], sw=1.15, role="detail", dash="2.6,2"))
        return els

    # Front-axial superconducting MRI toroidal gantry + sliding table
    r_outer = 35.5 + (v % 7) * 0.85
    els.append(rect(24, 88, 80, 18, rx=4.0, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(64, 58, r_outer, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(64, 58, r_outer - 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(64, 58, bore_r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    # Patient couch inside bore + pedestal
    els.append(rect(52, 64, 24, 6.5, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
    els.append(rect(56, 70.5, 16, 33, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Gradient / slice excitation crosshairs inside bore
    y_sl = 53.0 + (v % 4) * 1.5
    els.append(line(64 - bore_r + 3, y_sl, 64 + bore_r - 3, y_sl, stroke=tert["stroke"], sw=1.0, role="detail", dash="2.2,2"))
    els.append(line(64, 58 - bore_r + 3, 64, 64, stroke=tert["stroke"], sw=1.0, role="detail", dash="2.2,2"))
    return els


def arch_ct_pet_scanner(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """29. Multislice CT fan-beam gantry & hybrid PET-CT 511 keV coincidence annihilation ring."""
    els: List[str] = []
    mode = sp.get("mode", "pet_coincidence")  # pet_coincidence, ct_fan, dual_ring_petct, spect

    if mode == "dual_ring_petct":
        # Tandem side-view hybrid PET-CT dual-gantry scanner + shared sliding bed
        els.append(rect(56, 22, 20, 68, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(82, 22, 24, 68, rx=4.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        # Bore cutouts
        els.append(rect(56, 42, 20, 22, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(rect(82, 42, 24, 22, rx=2.0, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.15, role="detail"))
        # Shared robotic patient couch passing through both CT & PET rings
        els.append(rect(18, 56, 90, 7.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(24, 63, 18, 36, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(20, 90, 88, 12, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # CT fan beam in first ring + PET hotspot dot in second ring
        els.append(polygon([(66, 43), (59, 56), (73, 56)], fill=p["base"], stroke="none"))
        els.append(circle(92 + (v % 4) * 1.5, 48 + (v % 3) * 2.2, 3.2 + (v % 3) * 0.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        return els

    if mode == "spect":
        # Dual-head rotating gamma camera SPECT gantry
        els.append(path(batch_circles_d([(64, 60)], 34), fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="3.5,2.5"))
        ang = math.radians(sp.get("angle", 30.0))
        for sgn in (-1, 1):
            cx = 64 + sgn * 28 * math.cos(ang)
            cy = 60 + sgn * 28 * math.sin(ang)
            deg = math.degrees(ang) + 90
            els.append(rect(cx - 14, cy - 5.5, 28, 11, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour", transform=f"rotate({fmt(deg)} {fmt(cx)} {fmt(cy)})"))
        # Central patient phantom, gamma emission rays & rotating gantry pedestal
        els.append(ellipse(64, 60, 12, 9, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 60, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        # Parallel-hole collimator gamma photon rays from patient to opposing camera heads
        els.append(line(64 - 22 * math.cos(ang), 60 - 22 * math.sin(ang), 64 + 22 * math.cos(ang), 60 + 22 * math.sin(ang), stroke=acc["stroke"], sw=1.0, role="detail", dash="2.4,2"))
        els.append(rect(52, 92, 24, 14, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(42, 102, 44, 6, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    if mode == "ct_fan":
        # Axial CT gantry showing rotating X-ray tube, fan beam & opposing curved detector arc
        els.append(rect(34, 96, 60, 12, rx=3.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 62, 42, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 62, 31, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # X-ray tube source at top (rotated by angle)
        ang = math.radians(-90 + sp.get("tube_deg", 0.0))
        sx, sy = 64 + 27 * math.cos(ang), 62 + 27 * math.sin(ang)
        dx1, dy1 = 64 + 27 * math.cos(ang + math.radians(145)), 62 + 27 * math.sin(ang + math.radians(145))
        dx2, dy2 = 64 + 27 * math.cos(ang - math.radians(145)), 62 + 27 * math.sin(ang - math.radians(145))
        # Fan beam cone
        els.append(polygon([(sx, sy), (dx1, dy1), (dx2, dy2)], fill=acc["tint"], stroke=acc["stroke"], sw=1.05, role="detail"))
        # Patient cross-section + couch in center
        els.append(ellipse(64, 64, 12, 9, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(53, 74, 22, 4.5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # X-ray tube emitter badge
        els.append(circle(sx, sy, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
        # Curved opposing detector array arc
        els.append(path(f"M {fmt(dx1)} {fmt(dy1)} A 27 27 0 0 1 {fmt(dx2)} {fmt(dy2)}", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        return els

    # PET annihilation detector ring with 511 keV 180-degree coincidence lines-of-response
    els.append(circle(64, 64, 42, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, 64, 31, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    # Segmented scintillation crystal detector ring blocks
    n_blk = 12
    c_dots = [(64 + 36.5 * math.cos(math.radians(k * 360 / n_blk)), 64 + 36.5 * math.sin(math.radians(k * 360 / n_blk))) for k in range(n_blk)]
    els.append(path(batch_circles_d(c_dots, 2.3), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Positron annihilation center inside body oval & patient table support
    els.append(ellipse(64, 66, 13, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(52, 76.5, 24, 4.2, rx=1.4, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    hx, hy = 64 + (v % 3 - 1) * 3.5, 64 + ((v // 3) % 2 - 0.5) * 3.0
    # Two 180-degree opposite coincidence photon lines-of-response (LOR)
    n_lor = sp.get("n_lor", 2)
    for k in range(n_lor):
        a = math.radians(25 + k * 65 + (v % 4) * 10)
        x1, y1 = clamp(hx + 30 * math.cos(a), 24, 104), clamp(hy + 30 * math.sin(a), 24, 104)
        x2, y2 = clamp(hx - 30 * math.cos(a), 24, 104), clamp(hy - 30 * math.sin(a), 24, 104)
        ap = acc if k == 0 else tert
        els.append(path(arrow_d(hx, hy, x1, y1, 3.2) + " " + arrow_d(hx, hy, x2, y2, 3.2), fill="none", stroke=ap["stroke"], sw=1.25, role="detail"))
    els.append(circle(hx, hy, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="contour"))
    return els


def arch_ultrasound_transducer(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """30. Clinical ultrasound transducer (curvilinear, linear, phased-array) + acoustic Doppler sector."""
    els: List[str] = []
    probe = sp.get("probe", "curvilinear")  # curvilinear, linear, phased, doppler
    n_arcs = sp.get("n_arcs", 4)

    # Cable entering top of transducer
    els.append(path("M 64 16 L 64 24", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    # Ergonomic transducer handle
    els.append(path("M 56 24 L 72 24 L 75 44 L 82 54 L 46 54 L 53 44 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(59, 30, 10, 12, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    if probe == "linear":
        # Flat linear vascular acoustic head + rectangular beam with parallel wavefronts & vessel
        els.append(rect(40, 52, 48, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(42, 60, 44, 48, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        w_segs = [(44, 68 + k * 9.5, 84, 68 + k * 9.5) for k in range(min(4, n_arcs))]
        els.append(path(batch_segments_d(w_segs), fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))
        # Cross-sectional vascular lumen target
        vx = 60.0 + (v % 5) * 2.2
        vy = 82.0 + (v % 3) * 3.5
        els.append(ellipse(vx, vy, 11.0 + (v % 3) * 1.2, 7.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(vx, vy, 6.0, 3.8, fill=acc["base"], stroke="none"))
        return els

    # Acoustic face + diverging ultrasound sector fan
    if probe == "phased":
        els.append(rect(52, 52, 24, 6, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        fan_pts = [(56, 58), (72, 58), (104, 102), (24, 102)]
    else:
        els.append(path("M 44 53 Q 64 62 84 53 L 82 58 Q 64 66 46 58 Z", fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        fan_pts = [(46, 58), (82, 58), (106, 102), (22, 102)]

    # Shaded acoustic sector cone
    els.append(polygon(fan_pts, fill=p["tint"], stroke="none"))
    els.append(line(fan_pts[0][0], fan_pts[0][1], fan_pts[3][0], fan_pts[3][1], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(fan_pts[1][0], fan_pts[1][1], fan_pts[2][0], fan_pts[2][1], stroke=p["stroke"], sw=1.25, role="contour"))

    # Concentric acoustic wave arcs across sector
    for k in range(1, n_arcs + 1):
        r_a = 12.0 + k * 9.5
        a_l = math.radians(130.0)
        a_r = math.radians(50.0)
        x1, y1 = clamp(64 + r_a * math.cos(a_l), 20, 108), clamp(56 + r_a * math.sin(a_l), 60, 108)
        x2, y2 = clamp(64 + r_a * math.cos(a_r), 20, 108), clamp(56 + r_a * math.sin(a_r), 60, 108)
        els.append(path(f"M {fmt(x1)} {fmt(y1)} Q 64 {fmt(min(110, 56 + r_a * 1.05))} {fmt(x2)} {fmt(y2)}", fill="none", stroke=p["stroke"], sw=1.05, role="detail"))

    if probe == "doppler":
        # Color-Doppler bidirectional blood-flow box & arrows inside sector
        dx_b = 46.0 + (v % 8) * 1.8
        dy_b = 73.0 + (v % 4) * 1.5
        els.append(rect(dx_b, dy_b, 24, 16, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="contour"))
        els.append(path(arrow_d(dx_b + 3, dy_b + 5, dx_b + 21, dy_b + 5, 2.8), fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
        els.append(path(arrow_d(dx_b + 21, dy_b + 11, dx_b + 3, dy_b + 11, 2.8), fill="none", stroke=tert["stroke"], sw=1.25, role="detail"))
    else:
        # Target focal lesion & caliper tick inside sector
        tx = 54.0 + (v % 9) * 2.6
        ty = 78.0 + (v % 5) * 2.6
        els.append(ellipse(tx, ty, 6.4 + (v % 4) * 0.6, 4.6 + (v % 3) * 0.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
    return els


def arch_mammography_carm_xray(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """31. Digital mammography / tomosynthesis unit & surgical C-arm fluoroscopy / DEXA X-ray."""
    els: List[str] = []
    modality = sp.get("modality", "mammography")  # mammography, carm, dexa

    if modality == "carm":
        # Surgical C-arm fluoroscopy unit with opposing X-ray source & flat-panel detector
        tilt = sp.get("tilt", 0.0)
        # Mobile wheeled base column on right
        els.append(rect(86, 46, 18, 50, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(80, 96, 28, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(86, 106, 3.2, fill=p["stroke"], stroke="none"))
        els.append(circle(102, 106, 3.2, fill=p["stroke"], stroke="none"))
        # Curved C-arm arc
        els.append(path("M 48 24 C 86 24 88 94 48 94", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path("M 48 30 C 80 30 82 88 48 88", fill="none", stroke=p["tint"], sw=1.35, role="detail"))
        # Top flat-panel detector & bottom X-ray tube (shifted by variant angle)
        t_sh = (v % 9 - 4) * 1.6
        els.append(rect(34 + t_sh, 20, 22, 11, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(36 - t_sh, 86, 18, 12, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
        # X-ray beam cone & operating table plane
        els.append(polygon([(45 - t_sh, 86), (36 + t_sh, 31), (54 + t_sh, 31)], fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(rect(18, 53 + (v % 7) * 1.1, 48, 6.5, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    if modality == "dexa":
        # DEXA bone densitometry scanner table with overhead scanning arm & lumbar/femur ROI
        els.append(rect(18, 68, 92, 10, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(22, 78, 84, 22, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Scanning rail track & base casters
        els.append(line(26, 89, 102, 89, stroke=WHITE_LUMEN, sw=1.15, role="detail"))
        els.append(circle(32, 103, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(96, 103, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Overhead moving C-bridge scanning arm
        ax = 32.0 + (v % 9) * 4.6
        els.append(path(f"M {fmt(ax)} 68 L {fmt(ax)} 24 L {fmt(ax + 18)} 24 L {fmt(ax + 18)} 36", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(rect(ax + 8, 32, 20, 8, rx=2.0, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
        # Dual-energy fan beam onto table + bone-density ROI box
        els.append(polygon([(ax + 18, 40), (ax + 4, 68), (ax + 32, 68)], fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(rect(ax + 10, 62, 16, 6, rx=1.5, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        return els

    # Digital mammography / 3D breast tomosynthesis vertical column + compression paddle + detector bucky
    tomo = sp.get("tomo", True)
    els.append(rect(24, 18, 18, 86, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(18, 98, 34, 8, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Vertical positioning guide rail on column
    els.append(line(33, 28, 33, 92, stroke=WHITE_LUMEN, sw=1.1, role="detail", dash="3,2"))
    # X-ray tube head extending right at top
    els.append(rect(42, 24, 44, 14, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(74, 31, 4.0, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
    # Tomosynthesis sweep arc above head
    if tomo:
        els.append(path("M 52 20 Q 74 14 96 20", fill="none", stroke=acc["stroke"], sw=1.2, role="detail", dash="2.8,2"))
        els.append(circle(52, 20, 2.0, fill=acc["base"], stroke="none"))
        els.append(circle(96, 20, 2.0, fill=acc["base"], stroke="none"))
    # Compression paddle & lower digital flat-panel bucky
    paddle_y = 57.0 + (v % 9) * 1.45
    els.append(path(f"M 42 {fmt(paddle_y)} L 94 {fmt(paddle_y)} L 94 {fmt(paddle_y - 6)}", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(42, 76, 56, 10, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # X-ray beam fan from tube head down through compression zone to detector
    els.append(polygon([(74, 38), (52, 76), (94, 76)], fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_radiation_linac(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """32. Medical linear accelerator (LINAC), IMRT/VMAT multi-leaf collimator & proton beam gantry."""
    els: List[str] = []
    mode = sp.get("mode", "linac_gantry")  # linac_gantry, mlc_leaves, proton_bragg

    if mode == "mlc_leaves":
        # Beam's-eye-view Multi-Leaf Collimator (MLC) shaping irregular IMRT tumor aperture
        els.append(rect(20, 20, 88, 88, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Central target tumor silhouette inside aperture
        els.append(ellipse(64, 64, 15, 19, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 64, 4.0, fill=acc["base"], stroke="none"))
        # Opposing tungsten MLC leaf banks shaping conformal field
        n_leaves = 7
        lh = 76.0 / n_leaves
        for i in range(n_leaves):
            ly = 26.0 + i * lh
            # Conformal gap widens near middle (unique leaf aperture contour per variant)
            dist = abs(i - (n_leaves - 1) / 2.0) / ((n_leaves - 1) / 2.0)
            gap = 18.0 - 10.5 * (dist ** 1.35) + (v % 9) * 0.65 + 1.4 * math.sin(v + i * 0.9)
            lw = max(8.0, min(35.0, 40.0 - gap))
            rw = max(8.0, min(35.0, 40.0 - gap + (v % 5 - 2) * 0.8))
            els.append(rect(22, ly + 0.8, lw, lh - 1.6, rx=0.9, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(rect(106 - rw, ly + 0.8, rw, lh - 1.6, rx=0.9, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    if mode == "proton_bragg":
        # Proton pencil-beam nozzle + Bragg-peak depth-dose curve vs photon exponential falloff
        x0, y0, x1, y1 = 20.0, 22.0, 108.0, 102.0
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4, grid=True))
        # Target tumor depth zone
        tx0 = 56.0 + (v % 9) * 3.1
        els.append(rect(tx0, y0 + 2, 16, y1 - y0 - 3, fill=acc["tint"], stroke="none"))
        # Photon depth-dose curve (dashed exponential decay)
        ph_pts = [(x0 + 2 + (x1 - x0 - 4) * i / 30.0, clamp(y1 - (y1 - y0 - 10) * (0.85 * math.exp(-1.5 * i / 30.0) * (1.0 - math.exp(-14.0 * (i + 0.5) / 30.0))), y0 + 4, y1 - 3)) for i in range(31)]
        els.append(path(curve_d(ph_pts), fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="3,2"))
        # Sharp Proton Bragg Peak (or Spread-Out Bragg Peak)
        sobp = sp.get("sobp", False)
        pr_pts = []
        pk_u = (tx0 + 8.0 - x0) / (x1 - x0)
        for i in range(45):
            u = i / 44.0
            px = x0 + 2 + (x1 - x0 - 4) * u
            if sobp:
                if u < pk_u - 0.12:
                    val = 0.34 + 0.18 * (u / max(0.05, pk_u - 0.12))
                elif u <= pk_u + 0.08:
                    val = 0.88
                else:
                    val = 0.88 * math.exp(-((u - pk_u - 0.08) / 0.04) ** 2)
            else:
                if u <= pk_u:
                    val = 0.25 + 0.68 * math.exp(-((pk_u - u) / 0.085) ** 1.6)
                else:
                    val = 0.93 * math.exp(-((u - pk_u) / 0.032) ** 2)
            py = clamp(y1 - 3.0 - val * (y1 - y0 - 8.0), y0 + 3, y1 - 3)
            pr_pts.append((px, py))
        els.append(path(curve_d(pr_pts), fill="none", stroke=acc["stroke"], sw=1.55, role="contour"))
        # Bragg-peak target marker + depth drop line + distal zero-exit indicator
        pk_pt = min(pr_pts, key=lambda pt: pt[1])
        els.append(line(pk_pt[0], pk_pt[1], pk_pt[0], y1, stroke=acc["shade"], sw=0.95, role="detail", dash="2.4,2"))
        els.append(circle(pk_pt[0], pk_pt[1], 2.9, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="contour"))
        return els

    # Rotating C-arm medical LINAC gantry + collimated beam converging on isocenter tumor + 6-DOF couch
    els.append(rect(82, 22, 24, 80, rx=4.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(34, 22, 52, 16, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Treatment head & multi-leaf collimator jaw assembly
    g_shift = (v % 9) * 1.65
    hx_lin = 34.0 + g_shift
    els.append(rect(hx_lin, 38, 22, 12, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Converging radiation beam fan onto isocenter
    iso_x = hx_lin + 11.0
    els.append(polygon([(iso_x - 5, 50), (iso_x + 5, 50), (iso_x + 9, 72), (iso_x - 9, 72)], fill=acc["tint"], stroke=acc["stroke"], sw=1.05, role="detail"))
    # Isocenter crosshair & tumor target
    els.append(circle(iso_x, 72, 4.8 + (v % 3) * 0.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
    els.append(path(batch_crosses_d([(iso_x, 72)], 8.5), fill="none", stroke=acc["stroke"], sw=0.95, role="detail"))
    # Robotic patient treatment couch & pedestal
    els.append(rect(18, 76, 54, 7.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(30, 83, 14, 19, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(22, 98, 86, 7.0, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    # VMAT rotational arc indicator
    if sp.get("vmat", True):
        els.append(path(f"M {fmt(max(20, iso_x - 23))} 52 A 28 28 0 0 1 {fmt(min(82, iso_x + 21))} 46", fill="none", stroke=tert["stroke"], sw=1.2, role="detail", dash="3,2"))
    return els


def arch_clinical_imaging_slice(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """33. Cross-sectional diagnostic imaging slices (Brain MRI, Chest CT, Cardiac CMR, PET SUV)."""
    els: List[str] = []
    organ = sp.get("organ", "brain_axial")  # brain_axial, chest_ct, cardiac_cmr, liver_slice

    # Dark-bordered clinical DICOM viewport frame
    els.append(rect(18, 18, 92, 92, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Corner DICOM orientation ticks
    c_segs = [(22, 26, 22, 22), (22, 22, 26, 22), (102, 22, 106, 22), (106, 22, 106, 26)]
    els.append(path(batch_segments_d(c_segs), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    if organ == "chest_ct":
        # Axial thorax contour with bilateral lung fields, central mediastinum/heart & focal nodule
        els.append(ellipse(64, 64, 37, 29, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        # Left & right lung silhouettes
        els.append(path("M 58 42 C 42 40 32 52 33 68 C 34 80 46 84 57 78 C 59 68 59 54 58 42 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 70 42 C 86 40 96 52 95 68 C 94 80 82 84 71 78 C 69 68 69 54 70 42 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Central spine vertebral body
        els.append(circle(64, 82, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Pulmonary nodule + ROI measurement crosshair
        nx, ny = 81.0 + (v % 3 - 1) * 3.0, 58.0 + ((v // 3) % 2) * 8.0
        els.append(circle(nx, ny, 4.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
        els.append(path(batch_crosses_d([(nx, ny)], 8.0), fill="none", stroke=acc["stroke"], sw=0.95, role="detail"))
        return els

    if organ == "cardiac_cmr":
        # Short-axis cardiac MRI: thick concentric LV myocardium ring + crescent RV + LGE scar arc
        els.append(ellipse(64, 64, 34, 30, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        # Crescent right ventricle on left
        els.append(path("M 48 44 C 33 52 33 76 48 84 C 44 74 44 54 48 44 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Left ventricular myocardium donut
        els.append(circle(68, 64, 19, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(68, 64, 10.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        # Late gadolinium enhancement (LGE) focal scar highlight along inferior/lateral wall
        scar_r = 14.5 + (v % 3) * 0.6
        a_s = math.radians(-40 + (v % 5) * 18.0)
        sx_c = 68 + scar_r * math.cos(a_s)
        sy_c = 64 + scar_r * math.sin(a_s)
        els.append(path("M 78 52 A 15 15 0 0 1 78 76", fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))
        els.append(circle(sx_c, sy_c, 2.8 + (v % 3) * 0.4, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        return els

    if organ == "liver_slice":
        # Axial abdominal slice: right-sided liver wedge, spleen, spine & focal lesion / elastography ROI
        els.append(ellipse(64, 64, 37, 29, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 31 64 C 31 44 50 38 68 42 C 62 56 58 68 42 78 C 34 76 31 70 31 64 Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(86, 70, 8.5, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(64, 78, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Lesion / elastography ROI box inside liver
        rx_l = 37.0 + (v % 4) * 2.5
        ry_l = 46.0 + (v % 3) * 3.0
        els.append(rect(rx_l, ry_l, 14, 14, rx=2.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.15, role="contour"))
        els.append(circle(rx_l + 7, ry_l + 7, 3.0 + (v % 2) * 0.6, fill=acc["base"], stroke="none"))
        return els

    # Axial brain MRI slice: outer skull/cortex oval, midline falx, butterfly lateral ventricles, focal lesion + ROI
    els.append(ellipse(64, 64, 31, 37, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(ellipse(64, 64, 26, 32, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(line(64, 33, 64, 95, stroke=p["stroke"], sw=1.05, role="detail"))
    # Butterfly lateral ventricles
    els.append(path("M 62 52 C 55 48 53 56 58 64 C 53 72 55 80 62 76 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(path("M 66 52 C 73 48 75 56 70 64 C 75 72 73 80 66 76 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    # Focal tumor / stroke / PET-SUV lesion + caliper ROI
    lx = 77.0 if (v % 2 == 0) else 51.0
    ly = 52.0 + (v % 3) * 10.0
    els.append(circle(lx, ly, 6.2, fill=acc["tint"], stroke=acc["stroke"], sw=1.15, role="contour"))
    els.append(circle(lx, ly, 3.2, fill=acc["base"], stroke="none"))
    els.append(path(batch_crosses_d([(lx, ly)], 8.5), fill="none", stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


# ===========================================================================
# SECTION VII: SURGICAL, INTERVENTIONAL & DRUG DELIVERY DEVICES (Archetypes 34–38)
# ===========================================================================

def arch_surgical_endoscopy(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """34. Flexible endoscope, rigid laparoscope & endoscopic biopsy/snare tip."""
    els: List[str] = []
    kind = sp.get("kind", "flexible")  # flexible, laparoscope, biopsy_tip

    if kind == "laparoscope":
        # Rigid angled surgical laparoscope + trocar sleeve + LED light cone onto target
        els.append(rect(22, 24, 18, 22, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour", transform="rotate(35 31 35)"))
        els.append(circle(27, 29, 3.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Light-guide post
        els.append(line(36, 26, 48, 18, stroke=p["shade"], sw=1.4, role="contour"))
        # Rigid stainless optical shaft passing through trocar cannula
        els.append(line(38, 42, 86, 86, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(41, 39, 89, 83, stroke=p["base"], sw=1.2, role="detail"))
        # Trocar collar around mid-shaft & surgical target lesion
        t_off = (v % 9) * 1.25
        els.append(rect(49 + t_off, 49 + t_off, 18, 12, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour", transform=f"rotate(42 {fmt(58 + t_off)} {fmt(55 + t_off)})"))
        # 30-degree illumination cone & surgical target lesion
        els.append(polygon([(87, 85), (108, 76), (102, 108)], fill=tert["tint"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(circle(96 + (v % 6) * 0.9, 92 + (v % 5) * 1.1, 4.2 + (v % 4) * 0.45, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
        return els

    if kind == "biopsy_tip":
        # Magnified distal endoscope tip face with working channel, LEDs & open biopsy forceps jaws
        els.append(circle(44, 64, 24, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(44, 64, 18, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Objective camera lens + twin illumination LEDs + biopsy channel
        els.append(circle(38, 56, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(38, 56, 2.5, fill=p["shade"], stroke="none"))
        els.append(circle(52, 55, 3.2, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        els.append(circle(37, 72, 3.2, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
        # Biopsy forceps shaft emerging to right with articulated crocodile jaws grasping polyp
        jaw_sp = 6.5 + (v % 9) * 1.05
        els.append(line(52, 70, 82, 70, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(82, 70), (96, 70 - jaw_sp), (98, 70 - jaw_sp * 0.55), (87, 70)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(polygon([(82, 70), (96, 70 + jaw_sp), (98, 70 + jaw_sp * 0.55), (87, 70)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(100, 70, 4.4 + (v % 6) * 0.5, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
        return els

    # Flexible video gastroscope / colonoscope / bronchoscope with control handle & curved insertion tube
    # Ergonomic control handle on left
    els.append(rect(22, 22, 18, 38, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Up/down & left/right angulation control dials
    els.append(circle(31, 34, 6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(31, 34, 2.5, fill=acc["base"], stroke="none"))
    # Suction / air-water valve buttons
    els.append(rect(18, 44, 4.5, 5.0, rx=1.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(rect(18, 51, 4.5, 5.0, rx=1.2, fill=tert["base"], stroke=tert["stroke"], sw=0.95, role="detail"))
    # Smoothly looping flexible insertion shaft -> articulated bending distal tip
    bend = sp.get("bend", 0)
    tip_x = 96.0 - (bend % 3) * 3.0 - (v % 8) * 0.9
    tip_y = 32.0 + (bend % 3) * 5.0 + (v % 8) * 2.0
    els.append(
        path(
            f"M 31 60 C 31 102 74 106 86 78 C 94 60 88 46 {fmt(tip_x)} {fmt(tip_y)}",
            fill="none",
            stroke=p["stroke"],
            sw=1.65,
            role="contour",
        )
    )
    els.append(circle(tip_x, tip_y, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    # Distal LED illumination fan cone
    els.append(polygon([(tip_x, tip_y), (min(110, tip_x + 14), max(18, tip_y - 12)), (min(110, tip_x + 14), min(106, tip_y + 6))], fill=tert["tint"], stroke=tert["stroke"], sw=0.95, role="detail"))
    return els


def arch_robotic_surgery_arm(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """35. Multi-joint surgical robotic arm, remote-center-of-motion trocar & articulated wrist."""
    els: List[str] = []
    dual = sp.get("dual", False)
    effector = sp.get("effector", "forceps")  # forceps, scissors, cautery

    # Overhead ceiling/pedestal robotic boom rail
    els.append(rect(24, 18, 80, 10, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Tissue / abdominal wall entry plane with RCM trocar port
    els.append(rect(18, 72, 92, 8, rx=2.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.15, role="contour"))

    def draw_arm(jx0: float, jx1: float, jy1: float, tx: float, side: float):
        # Upper boom link & forearm link
        els.append(line(jx0, 28, jx1, jy1, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(jx1, jy1, tx, 72, stroke=p["stroke"], sw=1.6, role="contour"))
        # Precision actuator joints
        els.append(circle(jx0, 28, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(jx1, jy1, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(jx1, jy1, 2.0, fill=WHITE_LUMEN, stroke="none"))
        # Remote-center-of-motion (RCM) trocar cannula collar
        els.append(rect(tx - 4.5, 67, 9.0, 16, rx=2.0, fill=tert["base"], stroke=tert["stroke"], sw=1.15, role="contour"))
        # Intra-corporeal instrument shaft extending below tissue plane
        ex = clamp(tx - side * 12.0, 24, 104)
        ey = 98.0
        els.append(line(tx, 83, ex, ey, stroke=p["stroke"], sw=1.35, role="contour"))
        # Articulated wrist & micro-effector tip
        els.append(circle(ex, ey - 3.5, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        if effector == "cautery":
            els.append(path(f"M {fmt(ex)} {fmt(ey - 1)} L {fmt(ex + 3)} {fmt(ey + 5)} L {fmt(ex - 2)} {fmt(ey + 6)}", fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))
        else:
            els.append(line(ex, ey - 1, ex - 4.5, ey + 6.5, stroke=acc["stroke"], sw=1.2, role="contour"))
            els.append(line(ex, ey - 1, ex + 4.5, ey + 6.5, stroke=acc["stroke"], sw=1.2, role="contour"))

    if dual:
        dy_j = 43.0 + (v % 11) * 1.4
        dx_t = 44.0 + (v % 7) * 1.3
        draw_arm(40, 28, dy_j, dx_t, -1.0)
        draw_arm(88, 100, dy_j, 128 - dx_t, 1.0)
        # Converging surgical target at bottom center
        els.append(circle(64, 102, 4.4 + (v % 5) * 0.45, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="contour"))
    else:
        shift = (v % 9 - 4) * 2.2
        draw_arm(74 + shift * 0.4, 92 + shift * 0.5, 44 + (v % 7) * 1.8, 64 + shift * 0.5, 0.7)
        els.append(circle(54 + shift * 0.4, 102, 4.8 + (v % 3) * 0.6, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="contour"))
        # RCM pivot arc indicator
        els.append(path(f"M {fmt(52 + shift * 0.5)} 64 Q {fmt(64 + shift * 0.5)} 56 {fmt(76 + shift * 0.5)} 64", fill="none", stroke=acc["stroke"], sw=1.05, role="detail", dash="2.4,1.8"))
    return els


def arch_iv_infusion_pump(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """36. Volumetric IV infusion pump, hanging drip bag & smart programmable syringe driver."""
    els: List[str] = []
    mode = sp.get("mode", "volumetric_bag")  # volumetric_bag, syringe_driver, dual_tower

    if mode == "syringe_driver":
        # Horizontal programmable PCA / ICU syringe infusion pump
        els.append(rect(18, 44, 92, 52, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Clamped syringe barrel along top recess
        els.append(rect(34, 26, 48, 16, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        fill_w = 13.0 + (v % 9) * 3.2
        els.append(rect(35, 27.5, fill_w, 13.0, rx=1.5, fill=acc["tint"], stroke="none"))
        # Plunger pusher block & leadscrew
        px = 35.0 + fill_w
        els.append(rect(px, 24, 5.5, 20, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(px + 5.5, 34, 96, 34, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(rect(95, 26, 7, 16, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Distal IV extension tubing on left
        els.append(path("M 34 34 L 22 34 L 22 20", fill="none", stroke=acc["stroke"], sw=1.25, role="contour"))
        # Pump status display + keypad buttons
        els.append(rect(26, 54, 42, 28, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        pk_iv = 60.0 + (v % 6) * 1.4
        els.append(polyline([(30, 72), (38, 72), (43, pk_iv), (50, pk_iv), (55, 72), (64, 72)], stroke=tert["stroke"], sw=1.3, role="contour"))
        btns = [(78 + c * 12, 59 + r * 11) for r in range(2) for c in range(2)]
        els.append(path(batch_circles_d(btns, 3.0), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    # Vertical IV pole + hanging saline/drug bag + drip chamber + peristaltic pump unit
    els.append(line(32, 16, 32, 108, stroke=p["shade"], sw=1.5, role="contour"))
    els.append(line(32, 20, 62, 20, stroke=p["shade"], sw=1.35, role="contour"))
    # Hanging IV bag
    els.append(rect(46, 24, 28, 30, rx=5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    lvl = 10.0 + (v % 9) * 1.85
    els.append(rect(47.5, 53 - lvl, 25, lvl, rx=3.0, fill=p["tint"], stroke="none"))
    els.append(line(48, 53 - lvl, 72, 53 - lvl, stroke=p["base"], sw=1.1, role="detail"))
    # Drip chamber & falling droplet
    els.append(rect(57, 56, 6, 12, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(60, 59 + (v % 5) * 1.3, 1.4, fill=acc["base"], stroke="none"))
    # Programmable infusion pump module mounted on pole
    els.append(rect(68, 58, 38, 42, rx=5.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(74, 64, 26, 16, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
    # Flow-rate bar inside display
    els.append(line(77, 74, 96, 74, stroke=tert["stroke"], sw=1.35, role="detail"))
    els.append(circle(79 + (v % 8) * 2.1, 70, 2.0, fill=acc["base"], stroke="none"))
    # Buttons below display
    els.append(path(batch_circles_d([(79, 89), (87, 89), (95, 89)], 2.3), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    # Tubing routed from drip chamber through pump to patient Luer outlet
    els.append(path("M 60 68 L 60 82 L 68 82 M 87 100 L 87 108 L 54 108", fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))
    if mode == "dual_tower":
        # Second stacked channel bar
        els.append(rect(18, 66, 36, 26, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(23, 72, 26, 12, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def arch_autoinjector_microneedle(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """37. Subcutaneous spring autoinjector pen & transdermal microneedle array patch."""
    els: List[str] = []
    device = sp.get("device", "autoinjector")  # autoinjector, microneedle, onbody_bolus

    if device == "microneedle":
        # Transdermal dissolving/hollow microneedle array patch penetrating stratum corneum
        n_needles = sp.get("n_needles", 5)
        # Skin strata: epidermis (top) + dermis (bottom)
        els.append(rect(18, 62, 92, 13, rx=1.5, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(18, 75, 92, 29, rx=2.5, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.25, role="contour"))
        # Adhesive patch backing & drug reservoir
        els.append(rect(24, 34, 80, 12, rx=4.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(34, 46, 60, 8, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Pyramidal microneedle array penetrating cleanly into dermis
        step = 52.0 / max(1, n_needles)
        tip_y = 81.0 + (v % 9) * 1.4
        for i in range(n_needles):
            nx = 38.0 + (i + 0.5) * step
            pts = [(nx - 3.6, 54.0), (nx + 3.6, 54.0), (nx, tip_y)]
            els.append(polygon(pts, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="contour"))
        # Diffusing drug payload micro-particles below needle tips
        diff_pts = [(38.0 + (i + 0.5) * step, min(99.0, tip_y + 6.5)) for i in range(n_needles)]
        els.append(path(batch_circles_d(diff_pts, 1.8), fill=tert["base"], stroke="none"))
        # Downward application force arrow above patch
        els.append(path(arrow_d(64, 18, 64, 31, 3.2), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        return els

    if device == "onbody_bolus":
        # Wearable subcutaneous on-body biologic bolus injector pod
        els.append(rect(18, 72, 92, 28, rx=3.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(22, 68, 84, 5.5, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(26, 36, 76, 34, rx=14.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(36, 44, 38, 16, rx=4.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        fill_b = 11.0 + (v % 9) * 2.6
        els.append(rect(38, 46, fill_b, 12, rx=2.5, fill=acc["base"], stroke="none"))
        # Start button & wireless telemetry status arc
        els.append(circle(86, 52, 5.4 + (v % 5) * 0.35, fill=tert["base"], stroke=tert["stroke"], sw=1.2, role="contour"))
        els.append(path("M 79 29 Q 86 23 93 29", fill="none", stroke=tert["stroke"], sw=1.15, role="detail"))
        # Subcutaneous soft cannula entering tissue
        cx_n = 42.0 + (v % 8) * 2.6
        els.append(line(cx_n, 72, cx_n, 92, stroke=acc["stroke"], sw=1.55, role="contour"))
        els.append(circle(cx_n, 92, 4.0 + (v % 4) * 0.4, fill=acc["tint"], stroke=acc["stroke"], sw=1.0, role="detail"))
        return els

    # Spring-loaded subcutaneous autoinjector pen pressing against skin layer
    # Top activation cap + coiled spring chamber + barrel + drug viewing window + needle guard
    els.append(rect(52, 16, 24, 10, rx=3.0, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
    els.append(rect(48, 26, 32, 54, rx=5.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Internal spring zigzag in upper half
    els.append(polyline([(56, 30), (72, 34), (56, 38), (72, 42), (56, 46), (72, 49)], stroke=p["shade"], sw=1.1, role="detail"))
    # Viewing window showing clear biologic drug & plunger level
    els.append(rect(55, 53, 18, 20, rx=4.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
    plunge_h = 5.5 + (v % 9) * 1.45
    els.append(rect(56.5, 72 - plunge_h, 15, plunge_h, rx=2.0, fill=p["base"], stroke="none"))
    # Retractable needle shield & subcutaneous needle entering skin layer
    els.append(rect(54, 80, 20, 8, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(22, 88, 84, 18, rx=3.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.2, role="contour"))
    n_depth = 97.0 + (v % 5) * 1.3
    els.append(line(64, 88, 64, n_depth, stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, n_depth, 3.0, fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_inhaler_nebulizer(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """38. Dry-powder inhaler (DPI), pressurized metered-dose inhaler (pMDI) & mesh nebulizer."""
    els: List[str] = []
    kind = sp.get("kind", "pmdi")  # pmdi, disc_dpi, nebulizer

    if kind == "disc_dpi":
        # Circular multi-dose blister dry-powder inhaler (DPI) with mouthpiece & inspiratory particle cloud
        r_dpi = 30.0 + (v % 7) * 0.7
        els.append(circle(52, 64, r_dpi, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(52, 64, r_dpi - 13.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Dose counter window + thumb grip lever notch
        els.append(rect(44, 58, 16, 12, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(47, 64, 57, 64, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(rect(42, 64 + r_dpi - 4.0, 20, 5.5, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Mouthpiece nozzle on right
        els.append(polygon([(79, 54), (94, 57), (94, 71), (79, 74)], fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Dispersed micronized dry-powder aerosol plume emerging rightward
        dx_p = (v % 7) * 0.9
        dots = [(98 + dx_p * 0.4, 64), (103, 56 - dx_p), (104, 64), (103, 72 + dx_p), (108, 53 - dx_p * 0.4), (108, 62), (108, 71 + dx_p * 0.4)]
        els.append(path(batch_circles_d(dots, 1.5 + (v % 4) * 0.18), fill=acc["base"], stroke="none"))
        # Internal blister track dots
        n_blist = 5 + (v % 3)
        b_pts = [(52 + (r_dpi - 6.5) * math.cos(math.radians(115 + k * (140.0 / max(1, n_blist - 1)) + (v % 5) * 3)), 64 + (r_dpi - 6.5) * math.sin(math.radians(115 + k * (140.0 / max(1, n_blist - 1)) + (v % 5) * 3))) for k in range(n_blist)]
        els.append(path(batch_circles_d(b_pts, 2.2), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if kind == "nebulizer":
        # Vibrating-mesh handheld nebulizer cup + ergonomic base + fine mist plume
        els.append(rect(24, 56, 36, 48, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(42, 76, 6.2 + (v % 5) * 0.35, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(42, 76, 2.5, fill=tert["base"], stroke="none"))
        # Top medication reservoir cup + hinged cap lip
        els.append(polygon([(28, 56), (56, 56), (52, 28), (32, 28)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(30, 23, 24, 5.5, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        liq_h = 8.0 + (v % 8) * 2.1
        els.append(rect(31, 55 - liq_h, 22, liq_h, rx=1.5, fill=tert["base"], stroke="none"))
        # Side mouthpiece & vibrating mesh grid
        els.append(rect(56, 36, 20, 14, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(62, 37, 62, 49, stroke=p["shade"], sw=1.0, role="detail", dash="1.8,1.5"))
        # Fine aerosol mist droplet plume
        sp_m = (v % 7) * 1.15
        mist = [(82, 43), (88, 37 - sp_m), (89, 44), (88, 50 + sp_m), (96, 33 - sp_m * 0.5), (97, 42), (96, 51 + sp_m * 0.5), (104, 38 - sp_m * 0.5), (104, 47 + sp_m * 0.5)]
        els.append(path(batch_circles_d(mist, 1.55 + (v % 4) * 0.18), fill=acc["base"], stroke="none"))
        return els

    # L-shaped pressurized metered-dose inhaler (pMDI) + canister + optional spacer & aerosol plume
    spacer = sp.get("spacer", False)
    # Pressurized aluminum canister protruding top
    can_y = 18.0 + (v % 7) * 1.4
    els.append(rect(28, can_y, 22, 52 - can_y, rx=4.0, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(32, can_y + 6, 46, can_y + 6, stroke=WHITE_LUMEN, sw=1.1, role="detail"))
    # L-shaped actuator boot + dose counter window + mouthpiece lip
    els.append(
        path(
            "M 24 44 L 54 44 L 54 72 L 74 72 L 74 96 L 34 96 Q 24 96 24 86 Z",
            fill=p["base"],
            stroke=p["stroke"],
            sw=1.45,
            role="contour",
        )
    )
    els.append(rect(30, 50, 18, 22, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(rect(33, 78, 12, 8, rx=1.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(line(71, 74, 71, 94, stroke=WHITE_LUMEN, sw=1.05, role="detail"))
    sp_p = (v % 7) * 1.15
    if spacer:
        # Valved holding chamber spacer attached to mouthpiece
        els.append(rect(74, 68, 26, 30, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(94, 71, 94, 95, stroke=p["stroke"], sw=1.1, role="detail", dash="2,2"))
        plume = [(80, 83), (86, 78 - sp_p * 0.5), (86, 88 + sp_p * 0.5), (104, 79 - sp_p), (106, 84), (104, 89 + sp_p)]
    else:
        plume = [(80, 84), (87, 78 - sp_p), (87, 90 + sp_p), (95, 74 - sp_p), (96, 84), (95, 94 + sp_p), (104, 78 - sp_p * 0.5), (105, 89 + sp_p * 0.5)]
    els.append(path(batch_circles_d(plume, 1.6 + (v % 4) * 0.18), fill=acc["base"], stroke="none"))
    # Actuation downward press arrow above canister
    els.append(path(arrow_d(39, 16, 39, max(16.5, can_y - 0.5), 2.5), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
    return els


# ===========================================================================
# SECTION VIII: EHR COHORTS, FEDERATED LEARNING, BIOBANK & REGULATORY (Archetypes 39–42)
# ===========================================================================

def arch_ehr_cohort_stratification(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """39. Electronic Health Record (EHR) cohort stratification funnel, patient timeline & PS balance."""
    els: List[str] = []
    mode = sp.get("mode", "funnel")  # funnel, timeline, love_plot

    if mode == "timeline":
        # Longitudinal EHR patient event timeline (index date, labs, Dx, Rx episodes)
        els.append(rect(18, 20, 92, 88, rx=5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(18, 20, 92, 13, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Index date vertical dashed line
        ix = 46.0 + (v % 9) * 2.1
        els.append(line(ix, 35, ix, 102, stroke=acc["stroke"], sw=1.2, role="detail", dash="3,2"))
        # 4 patient longitudinal tracks
        for r_i in range(4):
            ry = 44.0 + r_i * 16.0
            els.append(line(24, ry, 102, ry, stroke=p["shade"], sw=1.15, role="detail"))
            # Baseline washout bar + post-index exposure bar
            els.append(rect(28, ry - 3.0, ix - 31.0, 6.0, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
            ex_w = 18.0 + ((r_i * 3 + v) % 7) * 3.5
            els.append(rect(ix + 2.0, ry - 3.0, min(42.0, ex_w), 6.0, rx=1.5, fill=p["base"] if r_i % 2 == 0 else tert["base"], stroke=p["stroke"], sw=0.95, role="detail"))
            # Clinical outcome event dot
            els.append(circle(min(102.0, ix + 4.0 + ex_w), ry, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        return els

    if mode == "love_plot":
        # Propensity-score matching covariate balance Love plot (Unmatched vs Matched SMD < 0.1)
        x0, y0, x1, y1 = 22.0, 22.0, 106.0, 102.0
        # Shaded acceptable balance band (SMD <= 0.1) drawn behind axes and dots
        els.append(rect(x0 + 0.8, y0, 42.0 - x0 - 0.8, y1 - y0 - 0.8, fill=tert["tint"], stroke="none"))
        els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=0, grid=False))
        # SMD = 0.1 balance threshold dashed vertical line
        els.append(line(42, y0, 42, y1, stroke=tert["stroke"], sw=1.15, role="detail", dash="3,2"))
        unm_pts, mat_pts, c_segs = [], [], []
        n_cov = 6
        for i in range(n_cov):
            ry = y0 + 8.0 + i * 12.5
            ux = clamp(62.0 + 28.0 * abs(math.sin(i * 1.3 + v * 0.7)), 48, 102)
            mx = clamp(26.0 + 12.0 * abs(math.cos(i * 1.7 + v * 0.5)), 24, 40)
            c_segs.append((mx, ry, ux, ry))
            unm_pts.append((ux, ry))
            mat_pts.append((mx, ry))
        els.append(path(batch_segments_d(c_segs), fill="none", stroke=p["tint"], sw=1.2, role="detail"))
        els.append(path(batch_circles_d(unm_pts, 2.7), fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(path(batch_circles_d(mat_pts, 2.7), fill=tert["base"], stroke=tert["stroke"], sw=1.0, role="detail"))
        # Unmatched vs Matched legend swatch dots
        els.append(circle(86, 25, 2.3, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        els.append(circle(98, 25, 2.3, fill=tert["base"], stroke=tert["stroke"], sw=0.9, role="detail"))
        return els

    # Tiered EHR phenotype cohort inclusion/exclusion stratification funnel
    tiers = sp.get("tiers", 4)
    w_sh = (v % 4) * 2.5
    widths = [84.0 - w_sh, 66.0 - w_sh * 0.7, 48.0 - w_sh * 0.4, 32.0]
    pals = [p, tert, acc, p]
    y_cur = 20.0
    th = 14.0 + (v % 3) * 0.6
    for i in range(tiers):
        w1 = widths[i % len(widths)]
        w2 = widths[min(i + 1, len(widths) - 1)] if i < tiers - 1 else w1 * 0.85
        ap = pals[i % len(pals)]
        pts = [(64 - w1 / 2, y_cur), (64 + w1 / 2, y_cur), (64 + w2 / 2, y_cur + th), (64 - w2 / 2, y_cur + th)]
        els.append(polygon(pts, fill=ap["tint"] if i % 2 == 0 else ap["base"], stroke=ap["stroke"], sw=1.3, role="contour"))
        # Record dots inside tier
        n_d = max(2, 6 - i + (v % 2 if i == 0 else 0))
        dc = [(64 - (n_d - 1) * 4.5 + k * 9.0, y_cur + th * 0.5) for k in range(n_d)]
        els.append(path(batch_circles_d(dc, 1.7 + (v % 3) * 0.15), fill=WHITE_LUMEN if i % 2 == 1 else ap["shade"], stroke="none"))
        y_cur += th + 3.8
    # Final stratified cohort split boxes at bottom
    split_w = 32.0 + (v % 4) * 2.0
    els.append(rect(22, 96, split_w, 12, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(106 - split_w, 96, split_w, 12, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
    els.append(path(arrow_d(54, y_cur - 3, 22 + split_w / 2, 96, 2.6) + " " + arrow_d(74, y_cur - 3, 106 - split_w / 2, 96, 2.6), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


def arch_federated_clinical_learning(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """40. Federated clinical learning network (multi-hospital nodes, encrypted gradient aggregation)."""
    els: List[str] = []
    n_sites = sp.get("n_sites", 5)
    topology = sp.get("topology", "hub_spoke")  # hub_spoke, ring_p2p, hierarchical
    rot = sp.get("rot", -90.0) + (v % 6) * 6.0

    cx, cy = 64.0, 64.0
    rad = 32.5 + (v % 4) * 1.1
    site_pts = [(cx + rad * math.cos(math.radians(rot + 360.0 * k / n_sites)), cy + rad * math.sin(math.radians(rot + 360.0 * k / n_sites))) for k in range(n_sites)]

    if topology == "ring_p2p":
        # Decentralized peer-to-peer clinical federation ring
        els.append(path(batch_circles_d([(cx, cy)], rad), fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="3,2"))
        for k in range(n_sites):
            x1, y1 = site_pts[k]
            x2, y2 = site_pts[(k + 1) % n_sites]
            mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
            els.append(path(arrow_d(x1, y1, mx, my, 2.8), fill="none", stroke=tert["stroke"], sw=1.2, role="detail"))
    else:
        # Bidirectional encrypted gradient links between each hospital site & central aggregator
        for k, (sx, sy) in enumerate(site_pts):
            dx, dy = sx - cx, sy - cy
            L = math.hypot(dx, dy) or 1.0
            ux, uy = dx / L, dy / L
            els.append(line(cx + 12 * ux, cy + 12 * uy, sx - 10 * ux, sy - 10 * uy, stroke=p["stroke"], sw=1.2, role="detail", dash="2.8,2"))
            # Encrypted gradient packet bead mid-link
            mx, my = cx + 22 * ux, cy + 22 * uy
            els.append(circle(mx, my, 2.3, fill=acc["base"] if k % 2 == 0 else tert["base"], stroke="none"))

    # Central global model aggregator node with privacy shield
    els.append(polygon(regular_polygon_pts(cx, cy, 13.0, 6, 0), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))

    # Peripheral hospital / clinical site nodes (local data stays behind site wall)
    pals = [p, tert, acc]
    for k, (sx, sy) in enumerate(site_pts):
        ap = pals[k % len(pals)]
        els.append(rect(sx - 9.5, sy - 8.5, 19.0, 17.0, rx=3.5, fill=ap["tint"], stroke=ap["stroke"], sw=1.3, role="contour"))
        # Hospital clinical cross inside each site
        els.append(path(batch_crosses_d([(sx, sy)], 3.5), fill="none", stroke=ap["stroke"], sw=1.4, role="detail"))
    return els


def arch_biobank_cryostorage(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """41. Biobank LN2 cryostorage tank, barcoded cryobox vial grid & chain-of-custody tracking."""
    els: List[str] = []
    mode = sp.get("mode", "cryotank")  # cryotank, cryobox, custody_vial

    if mode == "cryobox":
        # Barcoded cryogenic storage box (5x5 or 6x6 vial matrix with color-coded aliquots)
        grid_n = sp.get("grid_n", 5)
        els.append(rect(20, 20, 88, 72, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        step_x = 76.0 / grid_n
        step_y = 60.0 / grid_n
        r = min(step_x, step_y) * 0.34
        c_p, c_a, c_e = [], [], []
        for r_i in range(grid_n):
            for c_i in range(grid_n):
                vx = 26.0 + (c_i + 0.5) * step_x
                vy = 26.0 + (r_i + 0.5) * step_y
                h = (r_i * 7 + c_i * 3 + v) % 5
                if h == 0:
                    c_e.append((vx, vy))
                elif h in (1, 2):
                    c_a.append((vx, vy))
                else:
                    c_p.append((vx, vy))
        if c_p:
            els.append(path(batch_circles_d(c_p, r), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        if c_a:
            els.append(path(batch_circles_d(c_a, r), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        if c_e:
            els.append(path(batch_circles_d(c_e, r), fill=WHITE_LUMEN, stroke=p["shade"], sw=0.85, role="detail"))
        # Chain-of-custody linear barcode strip along bottom of cryobox + top lid latch clips
        els.append(rect(34, 17, 14, 3.5, rx=1.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(80, 17, 14, 3.5, rx=1.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(26, 96, 76, 12, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        b_segs = [(32 + k * 4.5, 98.5, 32 + k * 4.5, 105.5) for k in range(15) if (k + v) % 4 != 0]
        els.append(path(batch_segments_d(b_segs), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        return els

    if mode == "custody_vial":
        # Cryovial specimen + 2D barcode tag + continuous cold-chain temperature trace
        # Cryovial on left
        els.append(rect(22, 22, 22, 10, rx=2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(rect(24, 32, 18, 66, rx=5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(25.5, 58, 15, 38, rx=3.5, fill=p["tint"], stroke="none"))
        # Label lines on cryovial
        els.append(rect(26, 40, 14, 14, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Right top: chain-of-custody barcode card
        els.append(rect(54, 24, 54, 28, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        b_segs = [(60 + k * 4.0, 30, 60 + k * 4.0, 46) for k in range(11) if (k + v) % 3 != 0]
        els.append(path(batch_segments_d(b_segs), fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        # Right bottom: -80 C / -196 C cold-chain temperature logger trace
        els.append(rect(54, 60, 54, 38, rx=3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(57, 70, 105, 70, stroke=acc["stroke"], sw=0.95, role="detail", dash="2.4,1.8"))
        tpts = [(58 + i * 5.2, clamp(82 + 4 * math.sin(i * 0.9 + v), 64, 94)) for i in range(10)]
        els.append(polyline(tpts, stroke=tert["stroke"], sw=1.35, role="contour"))
        return els

    # Liquid-nitrogen (LN2) vapor-phase biobank stainless cryotank with internal canister racks
    els.append(rect(34, 34, 60, 70, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Insulated neck & lid
    els.append(rect(46, 20, 36, 14, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(42, 18, 44, 5, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Internal LN2 liquid pool at bottom
    ln2_h = 16.0 + (v % 4) * 2.5
    els.append(rect(36, 102 - ln2_h, 56, ln2_h, rx=4.0, fill=p["base"], stroke="none"))
    # Stacked sample cryobox tower racks inside vapor phase
    n_racks = 3 + (v % 2)
    for col_x in (44.0, 66.0):
        for r_i in range(n_racks):
            els.append(rect(col_x, 41 + r_i * 10.0, 18, 7.5, rx=1.4, fill=WHITE_LUMEN if r_i % 2 == 0 else acc["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Cold vapor / cryogenic snowflake indicator on side
    v_off = (v % 4) * 2.0
    els.append(path(f"M 22 {fmt(42 + v_off)} Q 18 {fmt(50 + v_off)} 22 {fmt(58 + v_off)} M 106 {fmt(42 + v_off)} Q 110 {fmt(50 + v_off)} 106 {fmt(58 + v_off)}", fill="none", stroke=tert["stroke"], sw=1.2, role="detail"))
    els.append(circle(64, 92 - (v % 3) * 1.5, 3.0 + (v % 3) * 0.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def arch_regulatory_dossier_track(p: Dict[str, str], acc: Dict[str, str], tert: Dict[str, str], sp: Dict[str, Any], v: int) -> List[str]:
    """42. FDA/EMA regulatory dossier milestone tracks, eCTD 5-module pyramid & accelerated pathways."""
    els: List[str] = []
    mode = sp.get("mode", "milestone_track")  # milestone_track, ectd_pyramid, accelerated_bypass, dual_agency

    if mode == "ectd_pyramid":
        # ICH eCTD 5-Module regulatory dossier pyramid (M1 admin, M2 summaries, M3 CMC, M4 nonclinical, M5 clinical)
        # Top Module 1 regional admin crown
        crown_w = 13.5 + (v % 7) * 0.9
        els.append(polygon([(64, 18), (64 + crown_w, 36), (64 - crown_w, 36)], fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        # Module 2 CTD Summaries trapezoid
        els.append(polygon([(46, 39), (82, 39), (92, 60), (36, 60)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Bottom 3 pillars: Module 3 Quality (CMC), Module 4 Nonclinical, Module 5 Clinical Study Reports
        els.append(rect(18, 64, 28, 38, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(50, 64, 28, 38, rx=3.0, fill=tert["tint"], stroke=tert["stroke"], sw=1.3, role="contour"))
        els.append(rect(82, 64, 28, 38, rx=3.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
        # Document lines inside pillars (length modulated by variant)
        for idx_b, bx in enumerate((23, 55, 87)):
            lw1 = 13.0 + ((v + idx_b * 2) % 7) * 0.9
            lw2 = 11.0 + ((v + idx_b * 3) % 7) * 1.1
            els.append(line(bx, 74, bx + lw1, 74, stroke=p["stroke"], sw=1.05, role="detail"))
            els.append(line(bx, 82, bx + lw2, 82, stroke=p["shade"], sw=1.0, role="detail"))
            els.append(line(bx, 90, bx + 16, 90, stroke=p["shade"], sw=1.0, role="detail"))
        # Checkmark badge inside Module 2
        els.append(polyline([(58, 50), (62.5, 54.5), (71, 45.5)], stroke=WHITE_LUMEN, sw=1.45, role="detail"))
        return els

    if mode == "dual_agency":
        # Parallel FDA / EMA harmonized regulatory review lanes converging at marketing authorization
        n_nodes = 3 + (v % 2)
        for lane_y, ap in ((38.0, p), (84.0, tert)):
            els.append(line(20, lane_y, 88, lane_y, stroke=ap["stroke"], sw=1.45, role="contour"))
            for k in range(n_nodes):
                nx = 26.0 + k * (54.0 / max(1, n_nodes - 1))
                els.append(circle(nx, lane_y, 4.8 + (v % 6) * 0.25, fill=ap["tint"] if k < n_nodes - 1 else ap["base"], stroke=ap["stroke"], sw=1.25, role="contour"))
                els.append(circle(nx, lane_y, 2.0, fill=WHITE_LUMEN if k == n_nodes - 1 else ap["stroke"], stroke="none"))
            els.append(path(f"M 88 {fmt(lane_y)} L 98 61", fill="none", stroke=ap["stroke"], sw=1.25, role="detail"))
        # Harmonization sync arrows between agencies
        sx_h = 42.0 + (v % 7) * 3.8
        els.append(line(sx_h, 46, sx_h, 76, stroke=acc["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        # Final approval seal hexagon on far right
        els.append(polygon(regular_polygon_pts(100, 61, 9.5 + (v % 5) * 0.3, 6, 0), fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(polyline([(95.5, 61.5), (99, 65), (105, 57.5)], stroke=WHITE_LUMEN, sw=1.4, role="detail"))
        return els

    # Horizontal IND/CTA -> Review Gates -> NDA/BLA -> Approval milestone track (with optional accelerated bypass arc)
    n_gates = sp.get("n_gates", 5)
    accel = mode == "accelerated_bypass"
    y_track = (68.0 if accel else 64.0) + (v % 7 - 3) * 0.9
    els.append(line(20, y_track, 106, y_track, stroke=p["stroke"], sw=1.5, role="contour"))
    step = 80.0 / max(1, n_gates - 1)
    for k in range(n_gates):
        gx = 22.0 + k * step
        is_last = k == n_gates - 1
        ap = acc if is_last else (tert if k == 0 else p)
        if is_last:
            # Final approval seal shield/hexagon
            els.append(polygon(regular_polygon_pts(gx, y_track, 8.6 + (v % 5) * 0.3, 6, 0), fill=ap["base"], stroke=ap["stroke"], sw=1.35, role="contour"))
            els.append(polyline([(gx - 3.8, y_track + 0.5), (gx - 0.8, y_track + 3.5), (gx + 4.2, y_track - 2.8)], stroke=WHITE_LUMEN, sw=1.35, role="detail"))
        elif k % 2 == 1:
            # Regulatory gate diamond
            els.append(polygon([(gx, y_track - 7.5), (gx + 7.5, y_track), (gx, y_track + 7.5), (gx - 7.5, y_track)], fill=ap["tint"], stroke=ap["stroke"], sw=1.25, role="contour"))
            els.append(circle(gx, y_track, 2.2, fill=ap["shade"], stroke="none"))
        else:
            els.append(circle(gx, y_track, 6.2, fill=ap["base"], stroke=ap["stroke"], sw=1.3, role="contour"))
            els.append(circle(gx, y_track, 2.3, fill=WHITE_LUMEN, stroke="none"))
        # Alternating dossier document cards anchored to milestones
        if k < n_gates - 1:
            cy_card = y_track + 20.0 if (k % 2 == 0 or accel) else y_track - 24.0
            els.append(line(gx, y_track + (7.0 if cy_card > y_track else -7.0), gx, cy_card + (-6.0 if cy_card > y_track else 6.0), stroke=p["shade"], sw=0.95, role="detail"))
            els.append(rect(gx - 7.0, cy_card - 6.0, 14.0, 12.0, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(line(gx - 4.0, cy_card - 1.5, gx + 4.0, cy_card - 1.5, stroke=p["shade"], sw=0.95, role="detail"))
            els.append(line(gx - 4.0, cy_card + 2.0, gx + 1.0 + ((v + k) % 5) * 0.7, cy_card + 2.0, stroke=p["base"], sw=0.95, role="detail"))

    if accel:
        # Breakthrough / Accelerated Approval fast-track bypass arc overhead
        arc_y = 21.0 + (v % 7) * 2.1
        els.append(path(f"M 42 {fmt(y_track - 9)} Q 72 {fmt(arc_y)} 100 {fmt(y_track - 11)}", fill="none", stroke=acc["stroke"], sw=1.5, role="contour", dash="3.5,2"))
        els.append(arrow_head_poly(100, y_track - 11, 55, 4.0, acc["base"], acc["stroke"]))
    return els


ARCHETYPES: Dict[str, Callable[..., List[str]]] = {
    "consort_flow": arch_consort_flow,
    "phase1_dose_escalation": arch_phase1_dose_escalation,
    "phase_pipeline_stages": arch_phase_pipeline_stages,
    "master_protocol_design": arch_master_protocol_design,
    "adaptive_crossover_design": arch_adaptive_crossover_design,
    "randomization_blinding": arch_randomization_blinding,
    "interim_stopping_dsmb": arch_interim_stopping_dsmb,
    "kaplan_meier_survival": arch_kaplan_meier_survival,
    "forest_meta_analysis": arch_forest_meta_analysis,
    "oncology_waterfall": arch_oncology_waterfall,
    "oncology_spider_plot": arch_oncology_spider_plot,
    "oncology_swimmer_plot": arch_oncology_swimmer_plot,
    "adverse_event_ctcae": arch_adverse_event_ctcae,
    "diagnostic_roc_funnel": arch_diagnostic_roc_funnel,
    "pk_concentration_time": arch_pk_concentration_time,
    "pkpd_hysteresis": arch_pkpd_hysteresis,
    "therapeutic_window": arch_therapeutic_window,
    "dose_response_sigmoid": arch_dose_response_sigmoid,
    "lateral_flow_assay": arch_lateral_flow_assay,
    "poc_microfluidic_cartridge": arch_poc_microfluidic_cartridge,
    "isothermal_lamp_crispr_dx": arch_isothermal_lamp_crispr_dx,
    "poc_analyzer_reader": arch_poc_analyzer_reader,
    "wearable_ecg_patch": arch_wearable_ecg_patch,
    "continuous_glucose_monitor": arch_continuous_glucose_monitor,
    "ppg_optical_smartwatch": arch_ppg_optical_smartwatch,
    "actigraphy_smart_ring": arch_actigraphy_smart_ring,
    "digital_biomarker_telemetry": arch_digital_biomarker_telemetry,
    "mri_scanner": arch_mri_scanner,
    "ct_pet_scanner": arch_ct_pet_scanner,
    "ultrasound_transducer": arch_ultrasound_transducer,
    "mammography_carm_xray": arch_mammography_carm_xray,
    "radiation_linac": arch_radiation_linac,
    "clinical_imaging_slice": arch_clinical_imaging_slice,
    "surgical_endoscopy": arch_surgical_endoscopy,
    "robotic_surgery_arm": arch_robotic_surgery_arm,
    "iv_infusion_pump": arch_iv_infusion_pump,
    "autoinjector_microneedle": arch_autoinjector_microneedle,
    "inhaler_nebulizer": arch_inhaler_nebulizer,
    "ehr_cohort_stratification": arch_ehr_cohort_stratification,
    "federated_clinical_learning": arch_federated_clinical_learning,
    "biobank_cryostorage": arch_biobank_cryostorage,
    "regulatory_dossier_track": arch_regulatory_dossier_track,
}


# ===========================================================================
# 1,000-ICON DOMAIN CATALOG (42 Archetypes: 34x24 + 8x23 = 1,000 Exact)
# ===========================================================================

def _build_specs() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []

    def add_group(
        arch: str,
        category: str,
        collection: str,
        ontology: List[str],
        items: Sequence[Tuple[str, str, str, Dict[str, Any], List[str]]],
    ) -> None:
        for slug, title, pal, params, tags in items:
            specs.append({
                "id": f"{PREFIX}{slug}",
                "arch": arch,
                "title": title,
                "category": category,
                "collection": collection,
                "palette": pal,
                "params": params,
                "tags": list(dict.fromkeys([*tags, arch.replace("_", "-"), "clinical-trials"])),
                "ontology": ontology,
            })

    # 1. CONSORT Enrollment, Randomization & Follow-Up Flow Diagrams (24)
    add_group(
        "consort_flow", "signaling-arrows", "Clinical Trial Design & Architecture", ["NCIT:C15207", "OBI:0500000"],
        [
            ("consort_2arm_rct_standard", "CONSORT Two-Arm Parallel RCT Flow Diagram", "slate_blue", {"arms": 2, "excl_side": "right", "dropout": True, "top_w": 46}, ["consort", "rct", "enrollment", "allocation"]),
            ("consort_3arm_dose_ranging", "CONSORT Three-Arm Dose-Ranging Flow", "sage_teal", {"arms": 3, "excl_side": "right", "dropout": False, "top_w": 50}, ["consort", "three-arm", "dose-ranging"]),
            ("consort_4arm_factorial_flow", "CONSORT Four-Arm Factorial Allocation Flow", "dusty_plum", {"arms": 4, "excl_side": "right", "dropout": False, "top_w": 54}, ["consort", "four-arm", "factorial"]),
            ("consort_2arm_crossover_flow", "CONSORT Two-Arm Crossover Trial Flow", "terracotta", {"arms": 2, "excl_side": "right", "dropout": False, "crossover": True, "top_w": 44}, ["consort", "crossover", "allocation"]),
            ("consort_2arm_runin_screen", "CONSORT Placebo Run-In Screening Flow", "muted_ochre", {"arms": 2, "excl_side": "both", "dropout": True, "run_in": True, "top_w": 48}, ["consort", "run-in", "screening"]),
            ("consort_left_exclusion_rct", "CONSORT Left-Branch Screen Failure Flow", "lab_graphite", {"arms": 2, "excl_side": "left", "dropout": True, "top_w": 42}, ["consort", "screen-failure", "exclusion"]),
            ("consort_dual_exclusion_itt", "CONSORT Dual-Exclusion Intention-to-Treat Flow", "slate_blue", {"arms": 2, "excl_side": "both", "dropout": True, "top_w": 52}, ["consort", "itt", "exclusion"]),
            ("consort_3arm_active_ctrl", "CONSORT Three-Arm Active-Control Flow", "sage_teal", {"arms": 3, "excl_side": "left", "dropout": False, "run_in": True, "top_w": 46}, ["consort", "active-control", "three-arm"]),
            ("consort_2arm_per_protocol", "CONSORT Per-Protocol Attrition Flow", "terracotta", {"arms": 2, "excl_side": "right", "dropout": True, "run_in": True, "top_w": 40}, ["consort", "per-protocol", "attrition"]),
            ("consort_cluster_rct_flow", "CONSORT Cluster-Randomized Enrollment Flow", "dusty_plum", {"arms": 2, "excl_side": "both", "dropout": False, "top_w": 56}, ["consort", "cluster-rct", "randomization"]),
            ("consort_pragmatic_trial", "CONSORT Pragmatic Real-World Trial Flow", "muted_ochre", {"arms": 2, "excl_side": "left", "dropout": False, "run_in": True, "top_w": 50}, ["consort", "pragmatic-trial", "rwe"]),
            ("consort_noninferiority_rct", "CONSORT Non-Inferiority Two-Arm Flow", "slate_blue", {"arms": 2, "excl_side": "right", "dropout": True, "crossover": True, "top_w": 48}, ["consort", "non-inferiority", "rct"]),
            ("consort_equivalence_3arm", "CONSORT Three-Arm Bioequivalence Flow", "sage_teal", {"arms": 3, "excl_side": "both", "dropout": False, "top_w": 44}, ["consort", "equivalence", "three-arm"]),
            ("consort_4arm_biomarker_flow", "CONSORT Four-Arm Biomarker-Stratified Flow", "terracotta", {"arms": 4, "excl_side": "left", "dropout": False, "top_w": 48}, ["consort", "biomarker", "stratified"]),
            ("consort_vaccine_efficacy_flow", "CONSORT Phase III Vaccine Efficacy Flow", "dusty_plum", {"arms": 2, "excl_side": "right", "dropout": True, "top_w": 58}, ["consort", "vaccine-trial", "phase-3"]),
            ("consort_oncology_open_label", "CONSORT Open-Label Oncology Crossover Flow", "muted_ochre", {"arms": 2, "excl_side": "left", "dropout": True, "crossover": True, "top_w": 45}, ["consort", "oncology", "open-label"]),
            ("consort_device_pivotal_flow", "CONSORT Pivotal Medical Device Trial Flow", "lab_graphite", {"arms": 2, "excl_side": "right", "dropout": False, "run_in": True, "top_w": 43}, ["consort", "medical-device", "pivotal"]),
            ("consort_surgical_sham_flow", "CONSORT Surgical Sham-Controlled Flow", "slate_blue", {"arms": 2, "excl_side": "both", "dropout": False, "run_in": True, "top_w": 47}, ["consort", "surgical-trial", "sham-control"]),
            ("consort_3arm_add_on_therapy", "CONSORT Three-Arm Add-On Therapy Flow", "sage_teal", {"arms": 3, "excl_side": "right", "dropout": False, "run_in": True, "top_w": 52}, ["consort", "add-on-therapy", "three-arm"]),
            ("consort_4arm_combination_rct", "CONSORT Four-Arm Combination Regimen Flow", "terracotta", {"arms": 4, "excl_side": "both", "dropout": False, "top_w": 50}, ["consort", "combination-therapy", "four-arm"]),
            ("consort_pediatric_assent_flow", "CONSORT Pediatric Enrollment & Follow-Up Flow", "dusty_plum", {"arms": 2, "excl_side": "left", "dropout": True, "run_in": True, "top_w": 49}, ["consort", "pediatric-trial", "follow-up"]),
            ("consort_decentralized_dct", "CONSORT Decentralized Remote Trial Flow", "muted_ochre", {"arms": 2, "excl_side": "right", "dropout": True, "top_w": 53}, ["consort", "decentralized-trial", "digital-health"]),
            ("consort_3arm_placebo_ref", "CONSORT Three-Arm Reference-Placebo Flow", "lab_graphite", {"arms": 3, "excl_side": "left", "dropout": False, "top_w": 42}, ["consort", "placebo-control", "reference-arm"]),
            ("consort_4arm_dose_titration", "CONSORT Four-Arm Dose Titration Flow", "slate_blue", {"arms": 4, "excl_side": "right", "dropout": False, "run_in": True, "top_w": 46}, ["consort", "dose-titration", "consort"]),
        ],
    )

    # 2. Phase I Dose Escalation (3+3, BOIN, CRM, mTPI, Accelerated Titration) (24)
    add_group(
        "phase1_dose_escalation", "clinical-medical", "Clinical Trial Design & Architecture", ["NCIT:C15600", "NCIT:C158283"],
        [
            ("phase1_3plus3_classic_mtd", "Phase I Classic 3+3 Dose Escalation to MTD", "slate_blue", {"tiers": 4, "cohort_sizes": [3, 3, 6, 3], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True}, ["phase-1", "3+3", "dose-escalation", "mtd"]),
            ("phase1_boin_bayesian_opt", "BOIN Bayesian Optimal Interval Dose Escalation", "sage_teal", {"tiers": 5, "cohort_sizes": [3, 3, 3, 6, 3], "dlts": [0, 0, 0, 1, 2], "mtd_tier": 3, "deesc": True}, ["boin", "bayesian", "dose-escalation"]),
            ("phase1_crm_continual_reass", "CRM Continual Reassessment Method Escalation", "terracotta", {"tiers": 4, "cohort_sizes": [3, 3, 4, 6], "dlts": [0, 0, 1, 1], "mtd_tier": 2, "deesc": False, "expansion": True}, ["crm", "phase-1", "dlt"]),
            ("phase1_mtpi2_interval_design", "mTPI-2 Modified Toxicity Probability Interval", "dusty_plum", {"tiers": 4, "cohort_sizes": [3, 4, 6, 3], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True, "expansion": True}, ["mtpi", "toxicity-interval", "phase-1"]),
            ("phase1_accel_titration_1to3", "Accelerated Titration Single-Patient to 3+3", "muted_ochre", {"tiers": 5, "cohort_sizes": [1, 1, 3, 6, 3], "dlts": [0, 0, 0, 1, 2], "mtd_tier": 3, "deesc": True}, ["accelerated-titration", "first-in-human"]),
            ("phase1_fih_sad_escalation", "First-in-Human Single Ascending Dose (SAD)", "lab_graphite", {"tiers": 5, "cohort_sizes": [4, 4, 4, 4, 4], "dlts": [0, 0, 0, 0, 1], "mtd_tier": 3, "deesc": False}, ["sad", "first-in-human", "healthy-volunteer"]),
            ("phase1_fih_mad_escalation", "First-in-Human Multiple Ascending Dose (MAD)", "slate_blue", {"tiers": 4, "cohort_sizes": [4, 4, 4, 4], "dlts": [0, 0, 0, 2], "mtd_tier": 2, "deesc": True}, ["mad", "ascending-dose", "phase-1"]),
            ("phase1_rp2d_dose_expansion", "Phase I Escalation with RP2D Expansion Cohort", "sage_teal", {"tiers": 3, "cohort_sizes": [3, 3, 6], "dlts": [0, 0, 1], "mtd_tier": 2, "deesc": False, "expansion": True}, ["rp2d", "dose-expansion", "oncology"]),
            ("phase1_backfill_cohort_opt", "Phase I Dose-Optimization Backfill Escalation", "terracotta", {"tiers": 4, "cohort_sizes": [3, 6, 6, 3], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True, "expansion": True}, ["backfill", "project-optimus", "dose-optimization"]),
            ("phase1_i3plus3_design", "i3+3 Interval-Based Dose Escalation", "dusty_plum", {"tiers": 4, "cohort_sizes": [3, 3, 3, 6], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True}, ["i3+3", "dlt", "dose-finding"]),
            ("phase1_ewoc_overdose_ctrl", "EWOC Escalation with Overdose Control", "muted_ochre", {"tiers": 5, "cohort_sizes": [2, 3, 3, 4, 3], "dlts": [0, 0, 0, 1, 1], "mtd_tier": 3, "deesc": False}, ["ewoc", "overdose-control", "bayesian"]),
            ("phase1_tite_crm_delayed_dlt", "TITE-CRM Time-to-Event Late-Onset DLT Design", "slate_blue", {"tiers": 4, "cohort_sizes": [3, 4, 4, 6], "dlts": [0, 1, 1, 2], "mtd_tier": 1, "deesc": True}, ["tite-crm", "late-dlt", "radiotherapy"]),
            ("phase1_tite_boin_immuno", "TITE-BOIN Delayed Immune Toxicity Escalation", "sage_teal", {"tiers": 4, "cohort_sizes": [3, 3, 6, 6], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True}, ["tite-boin", "immunotherapy", "phase-1"]),
            ("phase1_dual_agent_combo", "Phase I Dual-Agent Combination Escalation", "terracotta", {"tiers": 3, "cohort_sizes": [3, 6, 6], "dlts": [0, 1, 2], "mtd_tier": 1, "deesc": True, "expansion": True}, ["combination", "dose-escalation", "dlt"]),
            ("phase1_cart_cell_dose_step", "CAR-T Cell Therapy Dose-Level Escalation", "dusty_plum", {"tiers": 4, "cohort_sizes": [3, 3, 3, 3], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True}, ["cell-therapy", "crs", "dose-escalation"]),
            ("phase1_step_up_bispecific", "Bispecific Antibody Step-Up Dosing Escalation", "muted_ochre", {"tiers": 5, "cohort_sizes": [2, 3, 3, 6, 3], "dlts": [0, 0, 0, 1, 2], "mtd_tier": 3, "deesc": True, "expansion": True}, ["step-up-dosing", "bispecific", "phase-1"]),
            ("phase1_pediatric_rolling6", "Pediatric Rolling-Six Phase I Dose Finding", "lab_graphite", {"tiers": 4, "cohort_sizes": [6, 6, 6, 3], "dlts": [0, 0, 1, 2], "mtd_tier": 2, "deesc": True}, ["rolling-six", "pediatric", "phase-1"]),
            ("phase1_brm_logistic_2param", "BLRM Two-Parameter Bayesian Logistic Escalation", "slate_blue", {"tiers": 5, "cohort_sizes": [3, 3, 4, 6, 3], "dlts": [0, 0, 1, 1, 2], "mtd_tier": 3, "deesc": True}, ["blrm", "bayesian", "dose-finding"]),
            ("phase1_efftox_phase12", "EffTox Phase I/II Efficacy-Toxicity Trade-Off", "sage_teal", {"tiers": 4, "cohort_sizes": [3, 4, 6, 4], "dlts": [0, 0, 1, 1], "mtd_tier": 2, "deesc": False, "expansion": True}, ["efftox", "phase-1-2", "optimal-biological-dose"]),
            ("phase1_obd_boin12_design", "BOIN12 Optimal Biological Dose Escalation", "terracotta", {"tiers": 4, "cohort_sizes": [3, 3, 6, 4], "dlts": [0, 0, 0, 1], "mtd_tier": 2, "deesc": False, "expansion": True}, ["boin12", "obd", "phase-1-2"]),
            ("phase1_keyboard_design", "Keyboard Interval Phase I Dose Escalation", "dusty_plum", {"tiers": 5, "cohort_sizes": [3, 3, 3, 3, 6], "dlts": [0, 0, 0, 1, 2], "mtd_tier": 3, "deesc": True}, ["keyboard-design", "dose-escalation", "phase-1"]),
            ("phase1_no_dlt_top_dose", "Phase I Clean Escalation Without MTD Reached", "muted_ochre", {"tiers": 5, "cohort_sizes": [3, 3, 3, 3, 6], "dlts": [0, 0, 0, 0, 0], "mtd_tier": 4, "deesc": False, "expansion": True}, ["phase-1", "max-administered-dose", "safety"]),
            ("phase1_early_deescalation", "Phase I Early De-Escalation to Dose Level -1", "lab_graphite", {"tiers": 3, "cohort_sizes": [3, 6, 3], "dlts": [0, 1, 2], "mtd_tier": 1, "deesc": True}, ["de-escalation", "dlt", "safety"]),
            ("phase1_sentinel_dosing_fih", "First-in-Human Sentinel Patient Cohort Escalation", "slate_blue", {"tiers": 4, "cohort_sizes": [2, 4, 4, 6], "dlts": [0, 0, 0, 1], "mtd_tier": 2, "deesc": False, "expansion": True}, ["sentinel-dosing", "first-in-human", "phase-1"]),
        ],
    )

    # 3. Phase I / II / III / IV Clinical Trial Pipeline Architecture (24)
    add_group(
        "phase_pipeline_stages", "signaling-arrows", "Clinical Trial Design & Architecture", ["NCIT:C15207", "NCIT:C48281"],
        [
            ("pipeline_ph1_to_ph4_chevron", "Phase I to IV Clinical Development Pipeline", "slate_blue", {"stages": 4, "style": "chevron", "gate_idx": 2, "heights": [26, 36, 46, 54]}, ["phase-1", "phase-2", "phase-3", "phase-4"]),
            ("pipeline_ph1_to_ph3_pivotal", "Phase I-II-III Pivotal Clinical Pipeline", "sage_teal", {"stages": 3, "style": "chevron", "gate_idx": 1, "heights": [30, 42, 56]}, ["pivotal-trial", "phase-3", "development"]),
            ("pipeline_cohort_expansion_funnel", "Phase I-IV Expanding Patient Cohort Funnel", "terracotta", {"stages": 4, "style": "funnel", "gate_idx": 2, "heights": [18, 30, 46, 62]}, ["cohort-scale", "funnel", "clinical-phases"]),
            ("pipeline_attrition_narrow_funnel", "Clinical Candidate Attrition Funnel Phase I-IV", "dusty_plum", {"stages": 4, "style": "funnel", "gate_idx": 1, "heights": [62, 46, 30, 18]}, ["attrition", "probability-of-success", "funnel"]),
            ("pipeline_seamless_ph2_ph3", "Seamless Adaptive Phase II/III Pipeline", "muted_ochre", {"stages": 4, "style": "seamless", "gate_idx": 2, "heights": [28, 38, 48, 40]}, ["seamless-trial", "phase-2-3", "adaptive"]),
            ("pipeline_seamless_ph1_ph2", "Seamless Phase I/II Oncology Expansion Pipeline", "lab_graphite", {"stages": 3, "style": "seamless", "gate_idx": 1, "heights": [30, 46, 54]}, ["phase-1-2", "seamless", "oncology"]),
            ("pipeline_ph4_pharmacovig_loop", "Phase IV Post-Marketing Pharmacovigilance Loop", "slate_blue", {"stages": 4, "style": "postmarket", "gate_idx": 3, "heights": [24, 34, 46, 52]}, ["phase-4", "pharmacovigilance", "post-marketing"]),
            ("pipeline_ph0_microdosing_5st", "Phase 0 Microdosing to Phase III Track", "sage_teal", {"stages": 4, "style": "chevron", "gate_idx": 0, "heights": [18, 28, 40, 52]}, ["phase-0", "microdosing", "exploratory-ind"]),
            ("pipeline_ph2a_ph2b_split", "Phase IIa Proof-of-Concept to Phase IIb Dose-Ranging", "terracotta", {"stages": 4, "style": "chevron", "gate_idx": 1, "heights": [26, 34, 44, 52]}, ["phase-2a", "phase-2b", "poc"]),
            ("pipeline_go_nogo_gate_ph2", "Phase II Go/No-Go Decision Gate Pipeline", "dusty_plum", {"stages": 4, "style": "funnel", "gate_idx": 1, "heights": [22, 34, 48, 56]}, ["go-no-go", "decision-gate", "phase-2"]),
            ("pipeline_vaccine_ph1_ph4", "Vaccine Clinical Development Phases I-IV", "muted_ochre", {"stages": 4, "style": "chevron", "gate_idx": 2, "heights": [22, 34, 56, 48]}, ["vaccine", "phase-3", "clinical-pipeline"]),
            ("pipeline_gene_therapy_ltfu", "Gene Therapy Pivotal & Long-Term Follow-Up", "slate_blue", {"stages": 4, "style": "postmarket", "gate_idx": 2, "heights": [26, 36, 44, 56]}, ["gene-therapy", "long-term-follow-up", "phase-4"]),
            ("pipeline_rare_disease_3stage", "Rare Disease Accelerated 3-Stage Clinical Track", "sage_teal", {"stages": 3, "style": "chevron", "gate_idx": 2, "heights": [24, 38, 48]}, ["rare-disease", "orphan-drug", "clinical-track"]),
            ("pipeline_biosimilar_stepwise", "Biosimilar Stepwise PK/PD to Phase III Equivalence", "terracotta", {"stages": 3, "style": "funnel", "gate_idx": 1, "heights": [28, 40, 54]}, ["biosimilar", "equivalence", "clinical-pipeline"]),
            ("pipeline_device_feas_pivotal", "Medical Device Feasibility to Pivotal & Post-Market", "dusty_plum", {"stages": 3, "style": "postmarket", "gate_idx": 1, "heights": [26, 44, 52]}, ["medical-device", "feasibility", "pivotal"]),
            ("pipeline_repurposing_ph2_start", "Drug Repurposing Direct-to-Phase II Pipeline", "muted_ochre", {"stages": 3, "style": "seamless", "gate_idx": 0, "heights": [34, 48, 56]}, ["drug-repurposing", "phase-2", "clinical-track"]),
            ("pipeline_biomarker_enrichment", "Biomarker-Enriched Phase I-III Funnel", "lab_graphite", {"stages": 4, "style": "funnel", "gate_idx": 0, "heights": [56, 42, 32, 24]}, ["enrichment", "biomarker", "precision-medicine"]),
            ("pipeline_real_world_registry", "Phase III to Real-World Registry Extension", "slate_blue", {"stages": 4, "style": "postmarket", "gate_idx": 3, "heights": [22, 32, 42, 58]}, ["registry", "real-world-evidence", "phase-4"]),
            ("pipeline_pediatric_pip_track", "Pediatric Investigation Plan Staged Track", "sage_teal", {"stages": 4, "style": "chevron", "gate_idx": 3, "heights": [20, 30, 42, 46]}, ["pediatric", "pip", "clinical-development"]),
            ("pipeline_companion_dx_codev", "Companion Diagnostic Co-Development Stages", "terracotta", {"stages": 4, "style": "seamless", "gate_idx": 1, "heights": [24, 36, 46, 54]}, ["companion-diagnostic", "co-development", "precision-oncology"]),
            ("pipeline_cell_therapy_ph1_3", "Cell Therapy Manufacturing to Pivotal Phase III", "dusty_plum", {"stages": 3, "style": "chevron", "gate_idx": 1, "heights": [32, 44, 52]}, ["cell-therapy", "cmc", "pivotal"]),
            ("pipeline_dose_confirm_ph2b_3", "Phase IIb Dose-Confirmation to Phase III Bridge", "muted_ochre", {"stages": 4, "style": "seamless", "gate_idx": 2, "heights": [22, 40, 52, 44]}, ["dose-confirmation", "bridge", "phase-2b"]),
            ("pipeline_safety_surveillance", "Post-Authorization Safety Study (PASS) Pipeline", "lab_graphite", {"stages": 4, "style": "postmarket", "gate_idx": 2, "heights": [28, 38, 48, 48]}, ["pass", "safety-surveillance", "phase-4"]),
            ("pipeline_multiregional_mrct", "Multi-Regional Clinical Trial (MRCT) Stages", "slate_blue", {"stages": 4, "style": "funnel", "gate_idx": 2, "heights": [24, 38, 58, 44]}, ["mrct", "global-trial", "ich-e17"]),
        ],
    )

    # 4. Master Protocol Designs: Basket, Umbrella & Platform Trials (24)
    add_group(
        "master_protocol_design", "signaling-arrows", "Clinical Trial Design & Architecture", ["NCIT:C158283", "OBI:0500000"],
        [
            ("master_umbrella_4arm_nsclc", "Umbrella Trial Single-Histology Four-Biomarker Arms", "slate_blue", {"kind": "umbrella", "n_sub": 4, "graduated": 1}, ["umbrella-trial", "master-protocol", "precision-oncology"]),
            ("master_umbrella_3arm_genomic", "Umbrella Trial Three-Target Genomic Stratification", "sage_teal", {"kind": "umbrella", "n_sub": 3, "graduated": 0}, ["umbrella-trial", "genomic-screening"]),
            ("master_umbrella_5arm_targeted", "Umbrella Trial Five-Biomarker Sub-Studies", "terracotta", {"kind": "umbrella", "n_sub": 5, "graduated": 2}, ["umbrella-trial", "targeted-therapy"]),
            ("master_umbrella_lung_map", "Biomarker-Matched Lung Umbrella Sub-Protocols", "dusty_plum", {"kind": "umbrella", "n_sub": 4, "graduated": 3}, ["umbrella-trial", "nsclc", "biomarker"]),
            ("master_umbrella_breast_sub", "Molecular Subtype Breast Umbrella Protocol", "muted_ochre", {"kind": "umbrella", "n_sub": 3, "graduated": 2}, ["umbrella-trial", "molecular-subtype"]),
            ("master_umbrella_liquid_bx", "ctDNA-Guided Umbrella Screening Architecture", "lab_graphite", {"kind": "umbrella", "n_sub": 4, "graduated": 0}, ["umbrella-trial", "ctdna", "liquid-biopsy"]),
            ("master_umbrella_aml_beat", "Genomic-Directed Leukemia Umbrella Design", "slate_blue", {"kind": "umbrella", "n_sub": 5, "graduated": 1}, ["umbrella-trial", "hematology", "aml"]),
            ("master_umbrella_gbm_biomark", "Neuro-Oncology Biomarker Umbrella Trial", "sage_teal", {"kind": "umbrella", "n_sub": 3, "graduated": 1}, ["umbrella-trial", "neuro-oncology"]),
            ("master_basket_4tumor_ntrk", "Basket Trial Four-Histology Tumor-Agnostic Target", "terracotta", {"kind": "basket", "n_sub": 4, "graduated": 1}, ["basket-trial", "tumor-agnostic", "master-protocol"]),
            ("master_basket_3tumor_braf", "Basket Trial Three-Organ Shared Mutation Hub", "dusty_plum", {"kind": "basket", "n_sub": 3, "graduated": 0}, ["basket-trial", "shared-biomarker"]),
            ("master_basket_5tumor_msi", "Basket Trial Five-Histology MSI-High Cohort", "muted_ochre", {"kind": "basket", "n_sub": 5, "graduated": 2}, ["basket-trial", "msi-high", "immunotherapy"]),
            ("master_basket_her2_pan", "Pan-Tumor Receptor-Overexpression Basket Trial", "slate_blue", {"kind": "basket", "n_sub": 4, "graduated": 2}, ["basket-trial", "pan-tumor", "adc"]),
            ("master_basket_rare_cancer", "Rare-Tumor Shared-Pathway Basket Protocol", "sage_teal", {"kind": "basket", "n_sub": 5, "graduated": 0}, ["basket-trial", "rare-cancer"]),
            ("master_basket_bayesian_borrow", "Bayesian Hierarchical Borrowing Basket Trial", "terracotta", {"kind": "basket", "n_sub": 4, "graduated": 3}, ["basket-trial", "bayesian-borrowing"]),
            ("master_basket_pediatric_match", "Pediatric Molecular-Match Basket Protocol", "dusty_plum", {"kind": "basket", "n_sub": 3, "graduated": 2}, ["basket-trial", "pediatric-oncology"]),
            ("master_basket_tmb_high_io", "High-TMB Multi-Histology Immunotherapy Basket", "lab_graphite", {"kind": "basket", "n_sub": 4, "graduated": 0}, ["basket-trial", "tmb", "checkpoint-inhibitor"]),
            ("master_platform_4arm_shared", "Platform Trial Perpetual Shared-Control Backbone", "slate_blue", {"kind": "platform", "n_sub": 4, "shared_ctrl": True, "graduated": 1}, ["platform-trial", "shared-control", "perpetual"]),
            ("master_platform_3arm_grad", "Platform Trial Arm Graduation & Futility Exit", "sage_teal", {"kind": "platform", "n_sub": 3, "shared_ctrl": True, "graduated": 0}, ["platform-trial", "graduation", "futility"]),
            ("master_platform_5arm_pandemic", "Adaptive Multi-Arm Pandemic Platform Trial", "terracotta", {"kind": "platform", "n_sub": 5, "shared_ctrl": True, "graduated": 2}, ["platform-trial", "infectious-disease", "adaptive"]),
            ("master_platform_neoadjuvant", "Neoadjuvant Response-Adaptive Platform Trial", "dusty_plum", {"kind": "platform", "n_sub": 4, "shared_ctrl": True, "graduated": 3}, ["platform-trial", "neoadjuvant", "pcr"]),
            ("master_platform_neuro_als", "Neurodegenerative Shared-Placebo Platform Trial", "muted_ochre", {"kind": "platform", "n_sub": 4, "shared_ctrl": True, "graduated": 0}, ["platform-trial", "shared-placebo", "neurology"]),
            ("master_platform_non_conc", "Platform Trial Non-Concurrent Control Backbone", "lab_graphite", {"kind": "platform", "n_sub": 3, "shared_ctrl": False, "graduated": 2}, ["platform-trial", "non-concurrent-control"]),
            ("master_platform_mams_design", "Multi-Arm Multi-Stage (MAMS) Platform Protocol", "slate_blue", {"kind": "platform", "n_sub": 5, "shared_ctrl": True, "graduated": 4}, ["mams", "platform-trial", "multi-stage"]),
            ("master_platform_domain_remap", "Multi-Domain Factorial Platform Trial", "sage_teal", {"kind": "platform", "n_sub": 4, "shared_ctrl": False, "graduated": 1}, ["platform-trial", "domain-randomization", "icu"]),
        ],
    )

    # 5. Adaptive, Crossover, Cluster & Stepped-Wedge Designs (24)
    add_group(
        "adaptive_crossover_design", "signaling-arrows", "Clinical Trial Design & Architecture", ["STATO:0000402", "OBI:0500000"],
        [
            ("design_crossover_2x2_washout", "Two-Period AB/BA Crossover Trial with Washout", "slate_blue", {"mode": "crossover", "n_seq": 2, "washout": True}, ["crossover", "ab-ba", "washout"]),
            ("design_crossover_2x2_direct", "Direct-Switch AB/BA Crossover Without Washout", "sage_teal", {"mode": "crossover", "n_seq": 2, "washout": False}, ["crossover", "direct-switch", "pk-be"]),
            ("design_crossover_3x3_williams", "Three-Period Williams Balanced Crossover Design", "terracotta", {"mode": "crossover", "n_seq": 3, "washout": True}, ["williams-design", "3x3-crossover", "carryover"]),
            ("design_crossover_3x3_nowash", "Three-Sequence Latin-Square Crossover Design", "dusty_plum", {"mode": "crossover", "n_seq": 3, "washout": False}, ["latin-square", "crossover", "bioequivalence"]),
            ("design_crossover_n_of_1", "Personalized N-of-1 Multi-Period Crossover", "muted_ochre", {"mode": "crossover", "n_seq": 3, "washout": True}, ["n-of-1", "personalized-medicine", "crossover"]),
            ("design_crossover_replicate_be", "Replicate Reference-Scaled Bioequivalence Crossover", "lab_graphite", {"mode": "crossover", "n_seq": 2, "washout": True}, ["bioequivalence", "replicate-crossover", "pk"]),
            ("design_stepped_wedge_4x5", "Stepped-Wedge Cluster RCT (4 Clusters x 5 Steps)", "slate_blue", {"mode": "stepped_wedge", "rows": 4, "cols": 5}, ["stepped-wedge", "cluster-rct", "implementation"]),
            ("design_stepped_wedge_5x6", "Stepped-Wedge Hospital Rollout (5 Clusters)", "sage_teal", {"mode": "stepped_wedge", "rows": 5, "cols": 6}, ["stepped-wedge", "health-systems", "cluster"]),
            ("design_stepped_wedge_3x4", "Stepped-Wedge Clinic Implementation (3 Clusters)", "terracotta", {"mode": "stepped_wedge", "rows": 3, "cols": 4}, ["stepped-wedge", "pragmatic-trial"]),
            ("design_stepped_wedge_6x7", "Stepped-Wedge Six-Wave Regional Rollout", "dusty_plum", {"mode": "stepped_wedge", "rows": 6, "cols": 7}, ["stepped-wedge", "public-health", "cluster-rct"]),
            ("design_stepped_wedge_4x6", "Stepped-Wedge Extended Maintenance Period", "muted_ochre", {"mode": "stepped_wedge", "rows": 4, "cols": 6}, ["stepped-wedge", "maintenance", "cluster"]),
            ("design_stepped_wedge_5x5", "Stepped-Wedge Complete-Rollout Staircase", "lab_graphite", {"mode": "stepped_wedge", "rows": 5, "cols": 5}, ["stepped-wedge", "staircase", "cluster-rct"]),
            ("design_rar_bayesian_shift", "Response-Adaptive Randomization (RAR) Allocation Shift", "slate_blue", {"mode": "rar", "stages": 4, "ratios": [0.50, 0.62, 0.74, 0.84]}, ["rar", "response-adaptive", "bayesian"]),
            ("design_rar_3stage_enrichment", "Three-Stage Adaptive Allocation Ratio Update", "sage_teal", {"mode": "rar", "stages": 3, "ratios": [0.50, 0.68, 0.82]}, ["adaptive-randomization", "enrichment"]),
            ("design_rar_5stage_bandit", "Multi-Stage Clinical Bandit Adaptive Allocation", "terracotta", {"mode": "rar", "stages": 5, "ratios": [0.50, 0.58, 0.66, 0.75, 0.85]}, ["bandit", "response-adaptive", "adaptive-trial"]),
            ("design_rar_reverse_control", "Response-Adaptive Control-Arm Rebalancing", "dusty_plum", {"mode": "rar", "stages": 4, "ratios": [0.50, 0.42, 0.34, 0.25]}, ["adaptive-allocation", "rebalancing"]),
            ("design_rar_ssr_reestimate", "Adaptive Sample-Size Re-Estimation Stages", "muted_ochre", {"mode": "rar", "stages": 4, "ratios": [0.50, 0.55, 0.65, 0.72]}, ["sample-size-reestimation", "adaptive-design"]),
            ("design_rar_drop_loser_shift", "Adaptive Drop-the-Loser Allocation Update", "lab_graphite", {"mode": "rar", "stages": 3, "ratios": [0.45, 0.70, 0.88]}, ["drop-the-loser", "seamless-adaptive"]),
            ("design_factorial_2x2_std", "2x2 Factorial Drug-Interaction Trial Matrix", "slate_blue", {"mode": "factorial"}, ["factorial-design", "2x2", "interaction"]),
            ("design_factorial_synergy", "2x2 Combination Synergy Clinical Trial Grid", "sage_teal", {"mode": "factorial"}, ["combination", "synergy", "factorial"]),
            ("design_factorial_biomarker", "2x2 Biomarker-by-Treatment Interaction Design", "terracotta", {"mode": "factorial"}, ["biomarker-interaction", "precision-medicine"]),
            ("design_factorial_prevent", "2x2 Primary Prevention Dual-Intervention RCT", "dusty_plum", {"mode": "factorial"}, ["prevention-trial", "dual-intervention"]),
            ("design_factorial_behavioral", "2x2 Digital Health Behavioral Factorial Design", "muted_ochre", {"mode": "factorial"}, ["most", "digital-health", "factorial"]),
            ("design_factorial_placebo", "2x2 Double-Dummy Factorial Control Matrix", "lab_graphite", {"mode": "factorial"}, ["double-dummy", "placebo", "factorial"]),
        ],
    )

    # 6. Randomization, Stratification & Blinding Schematics (24)
    add_group(
        "randomization_blinding", "clinical-medical", "Clinical Trial Design & Architecture", ["NCIT:C15417", "NCIT:C49068"],
        [
            ("rand_stratified_block_3x4", "Stratified Permuted-Block Randomization (3x4)", "slate_blue", {"mode": "block_grid", "n_strata": 3, "block_len": 4}, ["randomization", "permuted-block", "stratified"]),
            ("rand_stratified_block_4x6", "Stratified Permuted-Block Randomization (4x6)", "sage_teal", {"mode": "block_grid", "n_strata": 4, "block_len": 6}, ["randomization", "stratification", "block-size-6"]),
            ("rand_variable_block_3x6", "Variable-Size Permuted Block Allocation Grid", "terracotta", {"mode": "block_grid", "n_strata": 3, "block_len": 6}, ["variable-block", "allocation-concealment"]),
            ("rand_center_stratified_4x4", "Multicenter Site-Stratified Allocation Matrix", "dusty_plum", {"mode": "block_grid", "n_strata": 4, "block_len": 4}, ["multicenter", "site-stratification"]),
            ("rand_biomarker_strata_2x6", "Biomarker Positive/Negative Stratified Blocks", "muted_ochre", {"mode": "block_grid", "n_strata": 2, "block_len": 6}, ["biomarker-strata", "randomization"]),
            ("rand_age_sex_strata_4x5", "Age-and-Sex Covariate Stratified Blocks", "lab_graphite", {"mode": "block_grid", "n_strata": 4, "block_len": 5}, ["covariate-stratification", "rct"]),
            ("rand_2to1_allocation_grid", "2:1 Active-to-Placebo Stratified Allocation", "slate_blue", {"mode": "block_grid", "n_strata": 3, "block_len": 6, "ratio_2to1": True}, ["unequal-allocation", "2-to-1", "randomization"]),
            ("rand_iwrs_central_matrix", "Centralized IWRS Interactive Randomization Grid", "sage_teal", {"mode": "block_grid", "n_strata": 3, "block_len": 5}, ["iwrs", "irt", "central-randomization"]),
            ("blind_double_blind_shield", "Double-Blind Patient-Investigator Masking Shield", "terracotta", {"mode": "blind_shield", "level": 2}, ["double-blind", "masking", "placebo"]),
            ("blind_triple_blind_shield", "Triple-Blind Patient-Clinician-Analyst Masking", "dusty_plum", {"mode": "blind_shield", "level": 3}, ["triple-blind", "assessor-blinded", "masking"]),
            ("blind_single_blind_shield", "Single-Blind Subject-Masked Trial Shield", "muted_ochre", {"mode": "blind_shield", "level": 1}, ["single-blind", "masking", "rct"]),
            ("blind_allocation_conceal", "Allocation Concealment Sealed Envelope & Capsules", "slate_blue", {"mode": "blind_shield", "level": 2}, ["allocation-concealment", "sealed-code"]),
            ("blind_double_dummy_mask", "Double-Dummy Matched Active-Placebo Masking", "sage_teal", {"mode": "blind_shield", "level": 3}, ["double-dummy", "matched-placebo"]),
            ("blind_emergency_unblind", "Emergency Unblinding Code-Break Protocol", "terracotta", {"mode": "blind_shield", "level": 2}, ["unblinding", "safety-code-break"]),
            ("blind_probe_endpoint_adj", "PROBE Blinded-Endpoint Adjudication Shield", "dusty_plum", {"mode": "blind_shield", "level": 1}, ["probe", "endpoint-adjudication", "blinded"]),
            ("blind_pharmacy_overencap", "Matched Over-Encapsulation Blinding Kit", "lab_graphite", {"mode": "blind_shield", "level": 3}, ["over-encapsulation", "clinical-supply"]),
            ("rand_urn_biased_coin", "Efron Biased-Coin Adaptive Urn Randomization", "slate_blue", {"mode": "urn_minimization"}, ["biased-coin", "urn-randomization"]),
            ("rand_pocock_simon_min", "Pocock-Simon Covariate Minimization Urn", "sage_teal", {"mode": "urn_minimization"}, ["minimization", "pocock-simon", "covariate-balance"]),
            ("rand_wei_urn_adaptive", "Wei Adaptive Urn Allocation Model", "terracotta", {"mode": "urn_minimization"}, ["wei-urn", "adaptive-randomization"]),
            ("rand_play_winner_urn", "Play-the-Winner Randomized Urn Allocation", "dusty_plum", {"mode": "urn_minimization"}, ["play-the-winner", "response-adaptive"]),
            ("rand_simple_unrestricted", "Simple Unrestricted Coin-Toss Randomization Urn", "muted_ochre", {"mode": "urn_minimization"}, ["simple-randomization", "urn"]),
            ("rand_dynamic_allocation", "Dynamic Covariate-Balanced Allocation Engine", "lab_graphite", {"mode": "urn_minimization"}, ["dynamic-allocation", "balance"]),
            ("rand_cluster_constrained", "Constrained Cluster Randomization Balance Urn", "slate_blue", {"mode": "urn_minimization"}, ["constrained-randomization", "cluster-rct"]),
            ("rand_stratified_block_5x4", "Five-Stratum Permuted Block Randomization", "sage_teal", {"mode": "block_grid", "n_strata": 5, "block_len": 4}, ["five-strata", "permuted-block"]),
        ],
    )

    # 7. Group-Sequential Interim Monitoring, Stopping Boundaries & DSMB (24)
    add_group(
        "interim_stopping_dsmb", "signaling-arrows", "Clinical Trial Design & Architecture", ["STATO:0000402", "NCIT:C142488"],
        [
            ("interim_obf_efficacy_cross", "O'Brien-Fleming Efficacy Stopping Boundary Cross", "slate_blue", {"boundary": "obf", "looks": 4, "cross": "efficacy"}, ["obrien-fleming", "group-sequential", "interim-analysis"]),
            ("interim_obf_futility_stop", "O'Brien-Fleming Futility Stopping Boundary Cross", "terracotta", {"boundary": "obf", "looks": 4, "cross": "futility"}, ["futility-stopping", "obrien-fleming", "dsmb"]),
            ("interim_obf_continue_zone", "O'Brien-Fleming Continuation Zone Monitoring", "sage_teal", {"boundary": "obf", "looks": 5, "cross": "continue"}, ["continuation-zone", "interim-monitoring"]),
            ("interim_pocock_constant_eff", "Pocock Constant Z-Boundary Early Efficacy Stop", "dusty_plum", {"boundary": "pocock", "looks": 4, "cross": "efficacy"}, ["pocock-boundary", "group-sequential"]),
            ("interim_pocock_futility", "Pocock Group-Sequential Futility Boundary", "muted_ochre", {"boundary": "pocock", "looks": 5, "cross": "futility"}, ["pocock", "futility", "dsmb"]),
            ("interim_pocock_continue", "Pocock Multi-Look Continuation Trajectory", "lab_graphite", {"boundary": "pocock", "looks": 3, "cross": "continue"}, ["pocock", "interim-look"]),
            ("interim_haybittle_peto_eff", "Haybittle-Peto Extreme Early Stopping Rule", "slate_blue", {"boundary": "haybittle", "looks": 4, "cross": "efficacy"}, ["haybittle-peto", "stopping-rule"]),
            ("interim_haybittle_continue", "Haybittle-Peto Three-Look Safety Monitoring", "sage_teal", {"boundary": "haybittle", "looks": 3, "cross": "continue"}, ["haybittle-peto", "dsmb"]),
            ("interim_lan_demets_spend", "Lan-DeMets Alpha-Spending Function Boundary", "terracotta", {"boundary": "asymmetric", "looks": 5, "cross": "efficacy"}, ["lan-demets", "alpha-spending", "group-sequential"]),
            ("interim_beta_spend_futility", "Beta-Spending Non-Binding Futility Boundary", "dusty_plum", {"boundary": "asymmetric", "looks": 4, "cross": "futility"}, ["beta-spending", "non-binding-futility"]),
            ("interim_dsmb_unblinded_rev", "DSMB Unblinded Interim Efficacy Review", "muted_ochre", {"boundary": "obf", "looks": 3, "cross": "efficacy"}, ["dsmb", "dmc", "interim-review"]),
            ("interim_dsmb_safety_halt", "DSMB Early Safety-Harm Stopping Trigger", "terracotta", {"boundary": "asymmetric", "looks": 3, "cross": "futility"}, ["dsmb", "safety-stopping", "harm-boundary"]),
            ("interim_5look_pivotal_rct", "Five-Look Pivotal RCT Information Fraction Track", "slate_blue", {"boundary": "obf", "looks": 5, "cross": "efficacy"}, ["information-fraction", "pivotal-rct"]),
            ("interim_conditional_power", "Conditional Power Futility Assessment Curve", "sage_teal", {"boundary": "asymmetric", "looks": 4, "cross": "continue"}, ["conditional-power", "stochastic-curtailment"]),
            ("interim_predictive_prob", "Bayesian Predictive Probability Stopping Gate", "dusty_plum", {"boundary": "pocock", "looks": 4, "cross": "continue"}, ["predictive-probability", "bayesian-interim"]),
            ("interim_2look_futility_only", "Two-Look Single-Interim Futility Gate", "muted_ochre", {"boundary": "obf", "looks": 2, "cross": "continue"}, ["two-stage", "simon-design", "futility"]),
            ("interim_3look_event_driven", "Event-Driven Survival Interim Boundary (3 Looks)", "lab_graphite", {"boundary": "obf", "looks": 3, "cross": "continue"}, ["event-driven", "survival-interim"]),
            ("interim_vaccine_case_driven", "Case-Driven Vaccine Efficacy Sequential Monitor", "slate_blue", {"boundary": "haybittle", "looks": 5, "cross": "efficacy"}, ["vaccine-efficacy", "sequential-monitoring"]),
            ("interim_promising_zone_ssr", "Mehta-Pocock Promising-Zone Interim Trajectory", "sage_teal", {"boundary": "asymmetric", "looks": 3, "cross": "continue"}, ["promising-zone", "sample-size-reestimation"]),
            ("interim_binding_futility", "Binding Lower Futility Boundary Crossing", "terracotta", {"boundary": "pocock", "looks": 3, "cross": "futility"}, ["binding-futility", "group-sequential"]),
            ("interim_6look_high_freq", "Six-Look Continuous Sequential Safety Monitor", "dusty_plum", {"boundary": "obf", "looks": 6, "cross": "continue"}, ["sequential-safety", "sprt", "dsmb"]),
            ("interim_wang_tsiatis_delta", "Wang-Tsiatis Power-Family Stopping Boundary", "muted_ochre", {"boundary": "asymmetric", "looks": 5, "cross": "efficacy"}, ["wang-tsiatis", "group-sequential"]),
            ("interim_noninf_sequential", "Non-Inferiority Group-Sequential Boundary", "lab_graphite", {"boundary": "obf", "looks": 4, "cross": "efficacy"}, ["non-inferiority", "sequential-boundary"]),
            ("interim_futility_early_2", "Early Second-Look Futility Termination", "slate_blue", {"boundary": "haybittle", "looks": 4, "cross": "futility"}, ["early-termination", "futility-rule"]),
        ],
    )

    # 8. Kaplan-Meier Survival Step Curves with Censoring Ticks & CI Bands (24)
    add_group(
        "kaplan_meier_survival", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["STATO:0000237", "EDAM:topic_2269"],
        [
            ("km_overall_survival_2arm", "Kaplan-Meier Two-Arm Overall Survival with 95% CI", "slate_blue", {"n_arms": 2, "pattern": "proportional", "ci_band": True, "median_line": True, "n_steps": 10}, ["kaplan-meier", "overall-survival", "censoring"]),
            ("km_pfs_progression_free", "Kaplan-Meier Progression-Free Survival (PFS)", "sage_teal", {"n_arms": 2, "pattern": "proportional", "ci_band": True, "median_line": True, "n_steps": 8}, ["kaplan-meier", "pfs", "oncology"]),
            ("km_delayed_separation_io", "Immunotherapy Delayed-Separation Survival Curve", "terracotta", {"n_arms": 2, "pattern": "delayed_io", "ci_band": True, "median_line": True, "n_steps": 10}, ["delayed-separation", "immunotherapy", "non-proportional-hazards"]),
            ("km_crossing_hazards_2arm", "Kaplan-Meier Crossing-Hazards Survival Curves", "dusty_plum", {"n_arms": 2, "pattern": "crossing", "ci_band": False, "median_line": True, "n_steps": 10}, ["crossing-hazards", "rmst", "survival"]),
            ("km_cure_fraction_plateau", "Long-Term Tail Plateau Cure-Fraction Survival", "muted_ochre", {"n_arms": 2, "pattern": "plateau", "ci_band": True, "median_line": True, "n_steps": 9}, ["cure-fraction", "durable-survival", "io-tail"]),
            ("km_3arm_dose_survival", "Three-Arm Kaplan-Meier Survival Comparison", "slate_blue", {"n_arms": 3, "pattern": "proportional", "ci_band": False, "median_line": True, "n_steps": 9}, ["three-arm", "log-rank", "kaplan-meier"]),
            ("km_landmark_analysis_split", "Landmark Survival Analysis Split Kaplan-Meier", "sage_teal", {"n_arms": 2, "pattern": "delayed_io", "ci_band": True, "landmark": True, "n_steps": 10}, ["landmark-analysis", "immortal-time-bias"]),
            ("km_competing_risks_cif", "Cumulative Incidence Function (CIF) Competing Risks", "terracotta", {"n_arms": 2, "pattern": "cif", "ci_band": True, "median_line": False, "n_steps": 9}, ["competing-risks", "fine-gray", "cif"]),
            ("km_3arm_cif_relapse", "Three-Arm Cumulative Incidence of Relapse", "dusty_plum", {"n_arms": 3, "pattern": "cif", "ci_band": False, "median_line": False, "n_steps": 8}, ["cumulative-incidence", "relapse", "hematology"]),
            ("km_dfs_adjuvant_clean", "Adjuvant Disease-Free Survival (DFS) Step Curve", "muted_ochre", {"n_arms": 2, "pattern": "plateau", "ci_band": False, "median_line": False, "n_steps": 11}, ["dfs", "adjuvant", "kaplan-meier"]),
            ("km_efs_neoadjuvant_ci", "Neoadjuvant Event-Free Survival with CI Band", "lab_graphite", {"n_arms": 2, "pattern": "proportional", "ci_band": True, "median_line": True, "n_steps": 11}, ["efs", "neoadjuvant", "survival"]),
            ("km_biomarker_high_low_3", "Three-Tier Biomarker Tertile Survival Curves", "slate_blue", {"n_arms": 3, "pattern": "plateau", "ci_band": False, "median_line": True, "n_steps": 10}, ["biomarker-stratified", "tertile", "survival"]),
            ("km_mace_cardio_cif", "Cardiovascular MACE Cumulative Event Incidence", "terracotta", {"n_arms": 2, "pattern": "cif", "ci_band": True, "median_line": False, "n_steps": 11}, ["mace", "cardiovascular-outcomes", "cif"]),
            ("km_heavy_censoring_step", "Right-Censored High-Tick Kaplan-Meier Curve", "sage_teal", {"n_arms": 2, "pattern": "proportional", "ci_band": False, "median_line": True, "n_steps": 12}, ["right-censoring", "censoring-ticks", "km"]),
            ("km_crossing_with_landmark", "Crossing-Hazards Landmark Survival Analysis", "dusty_plum", {"n_arms": 2, "pattern": "crossing", "ci_band": True, "landmark": True, "n_steps": 9}, ["crossing-hazards", "landmark", "survival"]),
            ("km_time_to_response_cif", "Cumulative Incidence Time-to-Clinical-Response", "muted_ochre", {"n_arms": 2, "pattern": "cif", "ci_band": False, "median_line": False, "n_steps": 10}, ["time-to-event", "response-incidence"]),
            ("km_3arm_delayed_io", "Three-Arm Immunotherapy Delayed Survival Curves", "slate_blue", {"n_arms": 3, "pattern": "delayed_io", "ci_band": False, "median_line": True, "n_steps": 8}, ["immunotherapy", "three-arm", "survival"]),
            ("km_rfs_recurrence_free", "Recurrence-Free Survival (RFS) Step Function", "sage_teal", {"n_arms": 2, "pattern": "plateau", "ci_band": True, "landmark": True, "n_steps": 10}, ["rfs", "recurrence-free", "oncology"]),
            ("km_duration_of_response", "Kaplan-Meier Duration of Response (DoR) Curve", "terracotta", {"n_arms": 2, "pattern": "proportional", "ci_band": True, "median_line": False, "n_steps": 7}, ["dor", "duration-of-response", "kaplan-meier"]),
            ("km_renal_graft_survival", "Transplant Graft Survival Step Curve with CI", "dusty_plum", {"n_arms": 2, "pattern": "plateau", "ci_band": True, "median_line": False, "n_steps": 8}, ["graft-survival", "transplant", "kaplan-meier"]),
            ("km_3arm_crossing_risk", "Three-Arm Crossing-Risk Survival Comparison", "muted_ochre", {"n_arms": 3, "pattern": "crossing", "ci_band": False, "median_line": False, "n_steps": 9}, ["crossing-hazards", "three-arm", "survival"]),
            ("km_vaccine_infection_cif", "Vaccine Trial Cumulative Infection Incidence", "lab_graphite", {"n_arms": 2, "pattern": "cif", "ci_band": True, "landmark": True, "n_steps": 12}, ["vaccine-efficacy", "cumulative-incidence"]),
            ("km_rmst_landmark_curve", "Restricted Mean Survival Time (RMST) Step Curve", "slate_blue", {"n_arms": 2, "pattern": "proportional", "ci_band": True, "landmark": True, "n_steps": 9}, ["rmst", "landmark", "kaplan-meier"]),
            ("km_time_to_deterioration", "Patient-Reported Time-to-Deterioration Curve", "sage_teal", {"n_arms": 2, "pattern": "delayed_io", "ci_band": False, "median_line": True, "n_steps": 8}, ["pro", "qol", "time-to-deterioration"]),
        ],
    )

    # 9. Meta-Analysis & Subgroup Forest Plots (24)
    add_group(
        "forest_meta_analysis", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["STATO:0000119", "EDAM:topic_2269"],
        [
            ("forest_meta_favors_trt_6", "Meta-Analysis Forest Plot Favoring Treatment (6 Studies)", "slate_blue", {"n_studies": 6, "null_x": 68, "pooled_shift": -16, "subgroups": False, "pred_interval": False}, ["forest-plot", "meta-analysis", "pooled-diamond"]),
            ("forest_meta_random_pred", "Random-Effects Forest Plot with Prediction Interval", "sage_teal", {"n_studies": 6, "null_x": 66, "pooled_shift": -14, "subgroups": False, "pred_interval": True}, ["random-effects", "prediction-interval", "forest-plot"]),
            ("forest_subgroup_split_6", "Subgroup Analysis Forest Plot with Interaction Split", "terracotta", {"n_studies": 6, "null_x": 64, "pooled_shift": -12, "subgroups": True, "pred_interval": False}, ["subgroup-analysis", "interaction", "forest-plot"]),
            ("forest_meta_8studies_hr", "Eight-Study Hazard Ratio Meta-Analysis Forest Plot", "dusty_plum", {"n_studies": 8, "null_x": 70, "pooled_shift": -18, "subgroups": False, "pred_interval": True}, ["hazard-ratio", "meta-analysis", "forest-plot"]),
            ("forest_meta_null_effect", "Null-Effect Crossing Meta-Analysis Forest Plot", "muted_ochre", {"n_studies": 6, "null_x": 64, "pooled_shift": -2, "subgroups": False, "pred_interval": False}, ["null-effect", "inconclusive", "forest-plot"]),
            ("forest_meta_favors_ctrl", "Safety Risk Ratio Forest Plot Above Unity", "terracotta", {"n_studies": 5, "null_x": 54, "pooled_shift": 18, "subgroups": False, "pred_interval": True}, ["risk-ratio", "safety-meta-analysis", "forest-plot"]),
            ("forest_meta_5studies_or", "Five-Study Odds Ratio Case-Control Forest Plot", "lab_graphite", {"n_studies": 5, "null_x": 66, "pooled_shift": -15, "subgroups": False, "pred_interval": False}, ["odds-ratio", "meta-analysis"]),
            ("forest_meta_7studies_smd", "Seven-Study Standardized Mean Difference Forest", "slate_blue", {"n_studies": 7, "null_x": 64, "pooled_shift": -14, "subgroups": False, "pred_interval": True}, ["smd", "continuous-outcome", "forest-plot"]),
            ("forest_subgroup_8rows_bio", "Biomarker Subgroup Forest Plot (8 Strata)", "sage_teal", {"n_studies": 8, "null_x": 68, "pooled_shift": -15, "subgroups": True, "pred_interval": False}, ["biomarker-subgroup", "forest-plot"]),
            ("forest_network_meta_comp", "Network Meta-Analysis Indirect Comparison Forest", "dusty_plum", {"n_studies": 7, "null_x": 66, "pooled_shift": -17, "subgroups": True, "pred_interval": True}, ["network-meta-analysis", "nma", "forest-plot"]),
            ("forest_fixed_effect_tight", "Fixed-Effect Inverse-Variance Weighted Forest", "muted_ochre", {"n_studies": 6, "null_x": 72, "pooled_shift": -20, "subgroups": False, "pred_interval": False}, ["fixed-effect", "inverse-variance", "forest-plot"]),
            ("forest_heterogeneity_high", "High-Heterogeneity I-Squared Subgroup Forest", "terracotta", {"n_studies": 7, "null_x": 62, "pooled_shift": -10, "subgroups": True, "pred_interval": True}, ["heterogeneity", "i-squared", "forest-plot"]),
            ("forest_diagnostic_sens", "Diagnostic Sensitivity Meta-Analysis Forest", "slate_blue", {"n_studies": 6, "null_x": 48, "pooled_shift": 22, "subgroups": False, "pred_interval": False}, ["diagnostic-meta-analysis", "sensitivity"]),
            ("forest_noninf_margin_plot", "Non-Inferiority Margin Forest Comparison", "sage_teal", {"n_studies": 5, "null_x": 74, "pooled_shift": -12, "subgroups": False, "pred_interval": False}, ["non-inferiority", "margin", "forest-plot"]),
            ("forest_sensitivity_leave1", "Leave-One-Out Sensitivity Analysis Forest Plot", "lab_graphite", {"n_studies": 7, "null_x": 68, "pooled_shift": -16, "subgroups": False, "pred_interval": False}, ["leave-one-out", "sensitivity-analysis"]),
            ("forest_cumulative_meta", "Cumulative Chronological Meta-Analysis Forest", "dusty_plum", {"n_studies": 8, "null_x": 70, "pooled_shift": -14, "subgroups": False, "pred_interval": False}, ["cumulative-meta-analysis", "evidence-synthesis"]),
            ("forest_ipd_meta_subgroup", "Individual-Patient-Data (IPD) Subgroup Forest", "muted_ochre", {"n_studies": 6, "null_x": 66, "pooled_shift": -18, "subgroups": True, "pred_interval": True}, ["ipd-meta-analysis", "subgroup"]),
            ("forest_vaccine_ve_pooled", "Pooled Vaccine Efficacy Meta-Analysis Forest", "slate_blue", {"n_studies": 5, "null_x": 76, "pooled_shift": -24, "subgroups": False, "pred_interval": True}, ["vaccine-efficacy", "pooled-effect"]),
            ("forest_cardio_cvot_trials", "Cardiovascular Outcomes Trials (CVOT) Forest", "sage_teal", {"n_studies": 6, "null_x": 68, "pooled_shift": -13, "subgroups": True, "pred_interval": False}, ["cvot", "cardiology", "forest-plot"]),
            ("forest_mr_causal_ivw", "Mendelian Randomization IVW Forest Plot", "terracotta", {"n_studies": 7, "null_x": 58, "pooled_shift": 14, "subgroups": False, "pred_interval": True}, ["mendelian-randomization", "causal-inference"]),
            ("forest_ae_risk_diff", "Adverse Event Risk-Difference Forest Plot", "dusty_plum", {"n_studies": 6, "null_x": 56, "pooled_shift": 12, "subgroups": True, "pred_interval": False}, ["risk-difference", "safety", "forest-plot"]),
            ("forest_regional_mrct", "Regional Consistency MRCT Subgroup Forest", "muted_ochre", {"n_studies": 5, "null_x": 68, "pooled_shift": -17, "subgroups": True, "pred_interval": False}, ["mrct", "regional-subgroup", "forest-plot"]),
            ("forest_multivariable_cox", "Multivariable Cox Regression Hazard Forest", "lab_graphite", {"n_studies": 8, "null_x": 60, "pooled_shift": 10, "subgroups": False, "pred_interval": False}, ["cox-regression", "hazard-ratio", "forest-plot"]),
            ("forest_umbrella_review", "Umbrella Review Evidence-Class Forest Plot", "slate_blue", {"n_studies": 7, "null_x": 68, "pooled_shift": -19, "subgroups": True, "pred_interval": True}, ["umbrella-review", "systematic-review"]),
        ],
    )

    # 10. Oncology Waterfall Plot (RECIST Best Percentage Tumor Change) (24)
    add_group(
        "oncology_waterfall", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["NCIT:C49152", "NCIT:C123626"],
        [
            ("waterfall_recist_high_orr", "Oncology RECIST Waterfall Plot (High ORR 75%)", "slate_blue", {"n_bars": 14, "resp_frac": 0.75, "biomarker_dots": True, "thresholds": True}, ["waterfall-plot", "recist", "orr"]),
            ("waterfall_recist_mod_orr", "Oncology RECIST Waterfall Plot (Moderate ORR 55%)", "sage_teal", {"n_bars": 13, "resp_frac": 0.55, "biomarker_dots": True, "thresholds": True}, ["waterfall-plot", "tumor-shrinkage", "recist"]),
            ("waterfall_recist_low_orr", "Refractory Cohort Waterfall Plot (Low ORR 30%)", "terracotta", {"n_bars": 12, "resp_frac": 0.30, "biomarker_dots": False, "thresholds": True}, ["waterfall-plot", "refractory", "oncology"]),
            ("waterfall_complete_resp_deep", "Deep Complete-Response Targeted Therapy Waterfall", "dusty_plum", {"n_bars": 15, "resp_frac": 0.85, "biomarker_dots": True, "thresholds": True}, ["complete-response", "targeted-therapy", "waterfall"]),
            ("waterfall_biomarker_pos_neg", "Biomarker-Annotated RECIST Waterfall Plot", "muted_ochre", {"n_bars": 14, "resp_frac": 0.65, "biomarker_dots": True, "thresholds": True}, ["biomarker", "waterfall-plot", "precision-oncology"]),
            ("waterfall_phase1_expansion", "Phase Ib Dose-Expansion Cohort Waterfall", "lab_graphite", {"n_bars": 11, "resp_frac": 0.60, "biomarker_dots": False, "thresholds": True}, ["phase-1b", "expansion-cohort", "waterfall"]),
            ("waterfall_io_checkpoint", "Immune-Checkpoint Inhibitor RECIST Waterfall", "slate_blue", {"n_bars": 16, "resp_frac": 0.50, "biomarker_dots": True, "thresholds": True}, ["immunotherapy", "checkpoint", "waterfall"]),
            ("waterfall_adc_payload", "Antibody-Drug Conjugate Best Response Waterfall", "sage_teal", {"n_bars": 15, "resp_frac": 0.72, "biomarker_dots": True, "thresholds": True}, ["adc", "best-overall-response", "waterfall"]),
            ("waterfall_ctdna_clearance", "ctDNA Molecular Response Waterfall Plot", "terracotta", {"n_bars": 13, "resp_frac": 0.68, "biomarker_dots": True, "thresholds": False}, ["ctdna", "molecular-response", "liquid-biopsy"]),
            ("waterfall_psa_reduction", "Prostate PSA50 Biochemical Response Waterfall", "dusty_plum", {"n_bars": 14, "resp_frac": 0.70, "biomarker_dots": False, "thresholds": True}, ["psa50", "prostate-cancer", "waterfall"]),
            ("waterfall_cart_marrow_blast", "CAR-T Bone-Marrow Blast Reduction Waterfall", "muted_ochre", {"n_bars": 12, "resp_frac": 0.82, "biomarker_dots": True, "thresholds": True}, ["car-t", "hematology", "waterfall"]),
            ("waterfall_neoadjuvant_path", "Neoadjuvant Pathologic Tumor Regression Waterfall", "slate_blue", {"n_bars": 15, "resp_frac": 0.78, "biomarker_dots": False, "thresholds": True}, ["neoadjuvant", "mpr", "pcr", "waterfall"]),
            ("waterfall_tki_mutation_sub", "Kinase-Inhibitor Mutation-Matched Waterfall", "sage_teal", {"n_bars": 16, "resp_frac": 0.80, "biomarker_dots": True, "thresholds": True}, ["tki", "driver-mutation", "waterfall"]),
            ("waterfall_placebo_control", "Placebo Control-Arm Minimal-Shrinkage Waterfall", "lab_graphite", {"n_bars": 12, "resp_frac": 0.25, "biomarker_dots": False, "thresholds": True}, ["control-arm", "recist", "waterfall"]),
            ("waterfall_combo_synergy", "Combination Therapy Synergy Waterfall Plot", "terracotta", {"n_bars": 14, "resp_frac": 0.74, "biomarker_dots": True, "thresholds": True}, ["combination-therapy", "orr", "waterfall"]),
            ("waterfall_brain_met_rano", "RANO Brain-Metastasis Intracranial Waterfall", "dusty_plum", {"n_bars": 11, "resp_frac": 0.58, "biomarker_dots": True, "thresholds": True}, ["rano", "intracranial-response", "waterfall"]),
            ("waterfall_basket_pan_tumor", "Pan-Tumor Basket Trial Response Waterfall", "muted_ochre", {"n_bars": 16, "resp_frac": 0.62, "biomarker_dots": True, "thresholds": True}, ["basket-trial", "pan-tumor", "waterfall"]),
            ("waterfall_spleen_volume_mf", "Myelofibrosis Spleen-Volume Reduction Waterfall", "slate_blue", {"n_bars": 13, "resp_frac": 0.66, "biomarker_dots": False, "thresholds": True}, ["svr35", "myelofibrosis", "waterfall"]),
            ("waterfall_pet_suv_metabolic", "PERCIST PET-SUV Metabolic Response Waterfall", "sage_teal", {"n_bars": 12, "resp_frac": 0.70, "biomarker_dots": True, "thresholds": True}, ["percist", "pet-suv", "waterfall"]),
            ("waterfall_radioligand_rx", "Radioligand Therapy Tumor-Volume Waterfall", "terracotta", {"n_bars": 14, "resp_frac": 0.64, "biomarker_dots": False, "thresholds": True}, ["radioligand", "theranostics", "waterfall"]),
            ("waterfall_stable_disease", "Cytostatic Stable-Disease Predominant Waterfall", "dusty_plum", {"n_bars": 13, "resp_frac": 0.45, "biomarker_dots": False, "thresholds": True}, ["stable-disease", "dcr", "waterfall"]),
            ("waterfall_bispecific_mm", "Bispecific Myeloma M-Protein Waterfall Plot", "muted_ochre", {"n_bars": 15, "resp_frac": 0.76, "biomarker_dots": True, "thresholds": False}, ["myeloma", "bispecific", "waterfall"]),
            ("waterfall_high_density_16", "Large-Cohort 16-Bar Clinical Response Waterfall", "lab_graphite", {"n_bars": 16, "resp_frac": 0.56, "biomarker_dots": False, "thresholds": True}, ["phase-2", "recist", "waterfall"]),
            ("waterfall_early_dose_10", "Compact 10-Patient Phase I Waterfall Plot", "slate_blue", {"n_bars": 10, "resp_frac": 0.60, "biomarker_dots": True, "thresholds": True}, ["phase-1", "early-efficacy", "waterfall"]),
        ],
    )

    # 11. Oncology Spider / Spaghetti Longitudinal Tumor Burden Plot (24)
    add_group(
        "oncology_spider_plot", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["NCIT:C49152", "EDAM:topic_2269"],
        [
            ("spider_recist_longitudinal", "Oncology Longitudinal RECIST Spider Plot", "slate_blue", {"n_lines": 7, "pseudo": False, "rebound": False}, ["spider-plot", "longitudinal", "recist"]),
            ("spider_io_pseudoprogression", "Immunotherapy Pseudoprogression Spider Plot", "sage_teal", {"n_lines": 7, "pseudo": True, "rebound": False}, ["pseudoprogression", "irecist", "spider-plot"]),
            ("spider_acquired_resistance", "Targeted Therapy Acquired-Resistance Rebound Spider", "terracotta", {"n_lines": 7, "pseudo": False, "rebound": True}, ["acquired-resistance", "rebound", "spider-plot"]),
            ("spider_pseudo_and_rebound", "Mixed Pseudoprogression & Relapse Spider Plot", "dusty_plum", {"n_lines": 8, "pseudo": True, "rebound": True}, ["irecist", "relapse", "spider-plot"]),
            ("spider_durable_response_6", "Durable Deep-Responder Cohort Spider Plot", "muted_ochre", {"n_lines": 6, "pseudo": False, "rebound": False}, ["durable-response", "oncology", "spider-plot"]),
            ("spider_phase1_5patients", "Compact 5-Patient Phase I Longitudinal Spider", "lab_graphite", {"n_lines": 5, "pseudo": False, "rebound": False}, ["phase-1", "tumor-kinetics", "spider-plot"]),
            ("spider_ctdna_vaf_kinetics", "Longitudinal ctDNA VAF Trajectory Spider Plot", "slate_blue", {"n_lines": 8, "pseudo": False, "rebound": True}, ["ctdna-kinetics", "molecular-relapse", "spider-plot"]),
            ("spider_cart_expansion_drop", "CAR-T Rapid Tumor-Burden Collapse Spider Plot", "sage_teal", {"n_lines": 6, "pseudo": False, "rebound": True}, ["car-t", "tumor-burden", "spider-plot"]),
            ("spider_tki_escape_clones", "Clonal-Escape Secondary Resistance Spider Plot", "terracotta", {"n_lines": 9, "pseudo": False, "rebound": True}, ["clonal-escape", "tki-resistance", "spider-plot"]),
            ("spider_vaccine_late_shrink", "Therapeutic Cancer Vaccine Delayed-Shrinkage Spider", "dusty_plum", {"n_lines": 6, "pseudo": True, "rebound": False}, ["cancer-vaccine", "delayed-response", "spider-plot"]),
            ("spider_adc_cycle_dynamics", "ADC Multi-Cycle Tumor Kinetics Spider Plot", "muted_ochre", {"n_lines": 8, "pseudo": False, "rebound": False}, ["adc", "cycle-kinetics", "spider-plot"]),
            ("spider_high_density_9", "Nine-Patient Biomarker Cohort Spider Plot", "slate_blue", {"n_lines": 9, "pseudo": True, "rebound": False}, ["biomarker-cohort", "spider-plot"]),
            ("spider_brain_met_rano_traj", "Intracranial Lesion Longitudinal Spider Plot", "sage_teal", {"n_lines": 5, "pseudo": True, "rebound": False}, ["rano", "brain-metastasis", "spider-plot"]),
            ("spider_oncolytic_virus", "Oncolytic Virotherapy Flare-and-Shrink Spider", "terracotta", {"n_lines": 7, "pseudo": True, "rebound": False}, ["oncolytic-virus", "tumor-flare", "spider-plot"]),
            ("spider_chemotherapy_rebound", "Cytotoxic Chemo Initial-Response Rebound Spider", "dusty_plum", {"n_lines": 6, "pseudo": False, "rebound": True}, ["chemotherapy", "progression", "spider-plot"]),
            ("spider_radiotherapy_abscopal", "Abscopal Out-of-Field Lesion Response Spider", "muted_ochre", {"n_lines": 5, "pseudo": True, "rebound": True}, ["abscopal", "radiotherapy", "spider-plot"]),
            ("spider_maintenance_stable", "Maintenance-Therapy Disease-Control Spider Plot", "lab_graphite", {"n_lines": 7, "pseudo": False, "rebound": False}, ["maintenance", "stable-disease", "spider-plot"]),
            ("spider_bispecific_durable", "Bispecific T-Cell Engager Durable Spider Plot", "slate_blue", {"n_lines": 8, "pseudo": True, "rebound": True}, ["bispecific", "t-cell-engager", "spider-plot"]),
            ("spider_endocrine_kinetics", "Endocrine Therapy Slow-Regression Spider Plot", "sage_teal", {"n_lines": 6, "pseudo": False, "rebound": False}, ["endocrine-therapy", "breast-cancer", "spider-plot"]),
            ("spider_parp_brca_reversion", "PARP-Inhibitor BRCA-Reversion Escape Spider", "terracotta", {"n_lines": 8, "pseudo": False, "rebound": True}, ["parp-inhibitor", "resistance", "spider-plot"]),
            ("spider_kras_inhibitor_traj", "KRAS-Inhibitor Longitudinal Tumor Spider Plot", "dusty_plum", {"n_lines": 7, "pseudo": False, "rebound": True}, ["kras", "targeted-oncology", "spider-plot"]),
            ("spider_sarcoma_choi_resp", "Sarcoma Longitudinal Diameter Kinetics Spider", "muted_ochre", {"n_lines": 5, "pseudo": False, "rebound": True}, ["sarcoma", "tumor-diameter", "spider-plot"]),
            ("spider_neoadjuvant_window", "Window-of-Opportunity Pre-Surgical Spider Plot", "lab_graphite", {"n_lines": 6, "pseudo": True, "rebound": False}, ["window-of-opportunity", "neoadjuvant"]),
            ("spider_pediatric_solid_9", "Pediatric Solid-Tumor Longitudinal Spider Plot", "slate_blue", {"n_lines": 9, "pseudo": False, "rebound": False}, ["pediatric-oncology", "spider-plot"]),
        ],
    )

    # 12. Oncology Swimmer Plot (Treatment Duration & Response Milestones) (24)
    add_group(
        "oncology_swimmer_plot", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["NCIT:C49152", "NCIT:C123626"],
        [
            ("swimmer_durable_7lanes", "Oncology Swimmer Plot with PR/CR & Ongoing Arrows", "slate_blue", {"n_lanes": 7, "ongoing_n": 3}, ["swimmer-plot", "duration-of-treatment", "recist"]),
            ("swimmer_high_ongoing_8", "Durable Immunotherapy Swimmer Plot (8 Patients)", "sage_teal", {"n_lanes": 8, "ongoing_n": 5}, ["swimmer-plot", "immunotherapy", "ongoing-response"]),
            ("swimmer_phase1_6lanes", "Phase I Escalation Cohort Swimmer Timeline", "terracotta", {"n_lanes": 6, "ongoing_n": 2}, ["swimmer-plot", "phase-1", "milestones"]),
            ("swimmer_dense_9lanes", "Nine-Patient Expansion Cohort Swimmer Plot", "dusty_plum", {"n_lanes": 9, "ongoing_n": 4}, ["swimmer-plot", "expansion-cohort"]),
            ("swimmer_cr_conversion_7", "Partial-to-Complete Response Conversion Swimmer", "muted_ochre", {"n_lanes": 7, "ongoing_n": 4}, ["cr-conversion", "swimmer-plot"]),
            ("swimmer_refractory_6lanes", "Relapsed/Refractory Short-Duration Swimmer Plot", "lab_graphite", {"n_lanes": 6, "ongoing_n": 1}, ["refractory", "progression", "swimmer-plot"]),
            ("swimmer_cart_remission_8", "CAR-T Long-Term Remission Swimmer Plot", "slate_blue", {"n_lanes": 8, "ongoing_n": 6}, ["car-t", "remission", "swimmer-plot"]),
            ("swimmer_treatment_beyond_pd", "Treatment-Beyond-Progression Swimmer Lanes", "sage_teal", {"n_lanes": 7, "ongoing_n": 2}, ["treatment-beyond-progression", "swimmer-plot"]),
            ("swimmer_adc_exposure_9", "ADC Dose-Intensity & Response Swimmer Plot", "terracotta", {"n_lanes": 9, "ongoing_n": 3}, ["adc", "treatment-duration", "swimmer-plot"]),
            ("swimmer_bispecific_8lanes", "Bispecific Step-Up & Durable Response Swimmer", "dusty_plum", {"n_lanes": 8, "ongoing_n": 4}, ["bispecific", "swimmer-plot"]),
            ("swimmer_targeted_tki_7", "Targeted TKI Time-on-Treatment Swimmer Plot", "muted_ochre", {"n_lanes": 7, "ongoing_n": 3}, ["tki", "time-on-treatment", "swimmer-plot"]),
            ("swimmer_bridge_transplant", "Bridge-to-Transplant Clinical Swimmer Timeline", "slate_blue", {"n_lanes": 6, "ongoing_n": 3}, ["transplant-bridge", "hematology", "swimmer-plot"]),
            ("swimmer_neoadjuvant_surg", "Neoadjuvant-to-Surgery Clinical Swimmer Lanes", "sage_teal", {"n_lanes": 8, "ongoing_n": 3}, ["neoadjuvant", "surgery", "swimmer-plot"]),
            ("swimmer_basket_6lanes", "Tumor-Agnostic Basket Cohort Swimmer Plot", "terracotta", {"n_lanes": 6, "ongoing_n": 4}, ["basket-trial", "swimmer-plot"]),
            ("swimmer_dose_holiday_7", "Intermittent Dosing & Drug-Holiday Swimmer", "dusty_plum", {"n_lanes": 7, "ongoing_n": 5}, ["drug-holiday", "intermittent-dosing", "swimmer-plot"]),
            ("swimmer_retreatment_9", "Immune-Checkpoint Rechallenge Swimmer Plot", "muted_ochre", {"n_lanes": 9, "ongoing_n": 5}, ["rechallenge", "immunotherapy", "swimmer-plot"]),
            ("swimmer_mrd_negativity_8", "MRD-Negativity Conversion Hematology Swimmer", "lab_graphite", {"n_lanes": 8, "ongoing_n": 5}, ["mrd-negative", "myeloma", "swimmer-plot"]),
            ("swimmer_crossover_arm_7", "Control-to-Active Crossover Swimmer Timeline", "slate_blue", {"n_lanes": 7, "ongoing_n": 2}, ["crossover", "swimmer-plot"]),
            ("swimmer_gene_therapy_6", "One-Time Gene Therapy Durability Swimmer Plot", "sage_teal", {"n_lanes": 6, "ongoing_n": 5}, ["gene-therapy", "durability", "swimmer-plot"]),
            ("swimmer_rare_disease_8", "Rare-Disease Long-Term Extension Swimmer Plot", "terracotta", {"n_lanes": 8, "ongoing_n": 6}, ["open-label-extension", "rare-disease", "swimmer-plot"]),
            ("swimmer_radioligand_7", "Fixed-Cycle Radioligand Follow-Up Swimmer Plot", "dusty_plum", {"n_lanes": 7, "ongoing_n": 4}, ["radioligand", "follow-up", "swimmer-plot"]),
            ("swimmer_biomarker_high_9", "Biomarker-Selected High-Responder Swimmer Plot", "muted_ochre", {"n_lanes": 9, "ongoing_n": 6}, ["biomarker-selected", "swimmer-plot"]),
            ("swimmer_pediatric_phase2_6", "Pediatric Phase II Cohort Swimmer Timeline", "lab_graphite", {"n_lanes": 6, "ongoing_n": 3}, ["pediatric-oncology", "swimmer-plot"]),
            ("swimmer_early_response_8", "Rapid First-Scan Response Swimmer Plot", "slate_blue", {"n_lanes": 8, "ongoing_n": 4}, ["time-to-response", "swimmer-plot"]),
        ],
    )

    # 13. Adverse Event CTCAE Grade 1–5 Severity Bars (24)
    add_group(
        "adverse_event_ctcae", "clinical-medical", "Clinical Biostatistics & Oncology Plots", ["NCIT:C41331", "NCIT:C143183"],
        [
            ("ctcae_stacked_6rows_std", "CTCAE Grade 1-4 Adverse Event Severity Bars", "slate_blue", {"mode": "stacked", "n_rows": 6}, ["ctcae", "adverse-events", "safety", "grade-3-4"]),
            ("ctcae_stacked_5rows_heme", "Hematologic Cytopenia CTCAE Severity Profile", "terracotta", {"mode": "stacked", "n_rows": 5}, ["ctcae", "neutropenia", "hematologic-toxicity"]),
            ("ctcae_stacked_7rows_irae", "Immune-Related Adverse Event (irAE) CTCAE Bars", "sage_teal", {"mode": "stacked", "n_rows": 7}, ["irae", "immunotherapy-safety", "ctcae"]),
            ("ctcae_tornado_6rows_rct", "Two-Arm Adverse Event Comparison Tornado Plot", "dusty_plum", {"mode": "tornado", "n_rows": 6}, ["tornado-plot", "safety-comparison", "rct"]),
            ("ctcae_tornado_5rows_dose", "High-vs-Low Dose Toxicity Tornado Comparison", "muted_ochre", {"mode": "tornado", "n_rows": 5}, ["dose-toxicity", "tornado-plot", "ctcae"]),
            ("ctcae_tornado_7rows_soc", "MedDRA System-Organ-Class Safety Tornado Bars", "lab_graphite", {"mode": "tornado", "n_rows": 7}, ["meddra", "soc", "safety-profile"]),
            ("ctcae_stacked_crs_icans", "CAR-T CRS & ICANS Severity Grade Distribution", "terracotta", {"mode": "stacked", "n_rows": 5}, ["crs", "icans", "cell-therapy-safety"]),
            ("ctcae_stacked_gi_hepatic", "Gastrointestinal & Hepatic CTCAE Severity Bars", "slate_blue", {"mode": "stacked", "n_rows": 6}, ["hepatotoxicity", "dili", "ctcae"]),
            ("ctcae_tornado_placebo_ae", "Active vs Placebo Treatment-Emergent AE Bars", "sage_teal", {"mode": "tornado", "n_rows": 6}, ["teae", "placebo-comparison", "safety"]),
            ("ctcae_stacked_adc_ild", "ADC Interstitial Lung & Neuropathy CTCAE Bars", "dusty_plum", {"mode": "stacked", "n_rows": 6}, ["adc-safety", "neuropathy", "ctcae"]),
            ("ctcae_tornado_vaccine_react", "Vaccine Local & Systemic Reactogenicity Tornado", "muted_ochre", {"mode": "tornado", "n_rows": 7}, ["reactogenicity", "vaccine-safety", "ctcae"]),
            ("ctcae_stacked_cardiotox", "Cardio-Oncology QTc & LVEF CTCAE Severity", "terracotta", {"mode": "stacked", "n_rows": 5}, ["cardiotoxicity", "qtc", "ctcae"]),
            ("ctcae_stacked_derm_rash", "Dermatologic Rash & Pruritus CTCAE Grades", "slate_blue", {"mode": "stacked", "n_rows": 7}, ["dermatologic-ae", "ctcae", "tki-safety"]),
            ("ctcae_tornado_combo_mono", "Combination vs Monotherapy Safety Tornado Plot", "sage_teal", {"mode": "tornado", "n_rows": 5}, ["combination-safety", "tornado-plot"]),
            ("ctcae_stacked_infusion_rxn", "Infusion-Related Reaction Severity Breakdown", "dusty_plum", {"mode": "stacked", "n_rows": 5}, ["infusion-reaction", "biologic-safety", "ctcae"]),
            ("ctcae_tornado_chemo_io", "Chemotherapy vs Immunotherapy AE Tornado Plot", "muted_ochre", {"mode": "tornado", "n_rows": 6}, ["chemo-vs-io", "safety-profile"]),
            ("ctcae_stacked_renal_aki", "Nephrotoxicity & Electrolyte CTCAE Grade Bars", "lab_graphite", {"mode": "stacked", "n_rows": 6}, ["nephrotoxicity", "ctcae", "safety"]),
            ("ctcae_tornado_age_elderly", "Elderly vs Younger Cohort Safety Tornado Bars", "slate_blue", {"mode": "tornado", "n_rows": 6}, ["geriatric-safety", "subgroup-ae"]),
            ("ctcae_stacked_pro_ctcae", "Patient-Reported PRO-CTCAE Symptom Severity", "sage_teal", {"mode": "stacked", "n_rows": 7}, ["pro-ctcae", "patient-reported", "tolerability"]),
            ("ctcae_tornado_pro_arms", "Two-Arm PRO-CTCAE Tolerability Tornado Plot", "terracotta", {"mode": "tornado", "n_rows": 7}, ["pro-ctcae", "tolerability", "tornado-plot"]),
            ("ctcae_stacked_rt_acute", "Acute Radiation Dermatitis & Mucositis Grades", "dusty_plum", {"mode": "stacked", "n_rows": 5}, ["radiation-toxicity", "ctcae"]),
            ("ctcae_tornado_sae_profile", "Serious Adverse Event (SAE) Arm Comparison", "muted_ochre", {"mode": "tornado", "n_rows": 5}, ["sae", "pharmacovigilance", "safety"]),
            ("ctcae_stacked_ocular_tox", "Ocular Keratopathy & Vision CTCAE Grade Bars", "lab_graphite", {"mode": "stacked", "n_rows": 6}, ["ocular-toxicity", "adc", "ctcae"]),
            ("ctcae_stacked_metabolic_ae", "Hyperglycemia & Lipid CTCAE Severity Profile", "slate_blue", {"mode": "stacked", "n_rows": 7}, ["metabolic-ae", "pi3k-safety", "ctcae"]),
        ],
    )

    # 14. Diagnostic ROC, Calibration & Meta-Analysis Funnel Plots (24)
    add_group(
        "diagnostic_roc_funnel", "signaling-arrows", "Clinical Biostatistics & Oncology Plots", ["STATO:0000274", "EDAM:topic_2269"],
        [
            ("diag_roc_dual_biomarker", "Diagnostic ROC Curve Comparing Two Biomarkers", "slate_blue", {"mode": "roc", "k1": 0.18, "k2": 0.45, "dual": True}, ["roc-curve", "auc", "diagnostic-accuracy"]),
            ("diag_roc_high_auc_youden", "High-AUC Clinical Assay ROC with Youden Cutoff", "sage_teal", {"mode": "roc", "k1": 0.14, "k2": 0.35, "dual": False}, ["youden-index", "sensitivity", "specificity"]),
            ("diag_roc_liquid_biopsy", "Liquid Biopsy vs Standard Imaging ROC Curve", "terracotta", {"mode": "roc", "k1": 0.22, "k2": 0.52, "dual": True}, ["liquid-biopsy", "roc-curve", "screening"]),
            ("diag_roc_ai_radiology", "Clinical AI Radiology Triage ROC Comparison", "dusty_plum", {"mode": "roc", "k1": 0.16, "k2": 0.38, "dual": True}, ["clinical-ai", "radiology-triage", "auc"]),
            ("diag_roc_troponin_ruleout", "High-Sensitivity Cardiac Troponin ROC Curve", "muted_ochre", {"mode": "roc", "k1": 0.12, "k2": 0.30, "dual": True}, ["troponin", "cardiac-biomarker", "roc"]),
            ("diag_roc_sepsis_early", "Early Sepsis Risk-Score ROC Performance", "lab_graphite", {"mode": "roc", "k1": 0.28, "k2": 0.56, "dual": True}, ["sepsis", "clinical-prediction", "roc"]),
            ("diag_roc_companion_cdx", "Companion Diagnostic Cutoff Selection ROC", "slate_blue", {"mode": "roc", "k1": 0.20, "k2": 0.42, "dual": False}, ["companion-diagnostic", "cutoff", "roc"]),
            ("diag_roc_external_valid", "External Validation Cohort Diagnostic ROC", "sage_teal", {"mode": "roc", "k1": 0.25, "k2": 0.48, "dual": True}, ["external-validation", "roc-curve"]),
            ("diag_funnel_symmetric", "Symmetric Meta-Analysis Funnel Plot (No Bias)", "terracotta", {"mode": "funnel", "asym": False}, ["funnel-plot", "publication-bias", "meta-analysis"]),
            ("diag_funnel_egger_asym", "Asymmetric Funnel Plot (Small-Study Bias)", "dusty_plum", {"mode": "funnel", "asym": True}, ["egger-test", "publication-bias", "funnel-plot"]),
            ("diag_funnel_trim_fill", "Trim-and-Fill Imputed Meta-Analysis Funnel", "muted_ochre", {"mode": "funnel", "asym": True}, ["trim-and-fill", "funnel-plot", "bias"]),
            ("diag_funnel_contour_enh", "Contour-Enhanced Publication Bias Funnel Plot", "slate_blue", {"mode": "funnel", "asym": False}, ["contour-funnel", "meta-analysis"]),
            ("diag_funnel_rct_safety", "Safety Meta-Analysis Precision Funnel Plot", "sage_teal", {"mode": "funnel", "asym": False}, ["safety-meta-analysis", "funnel-plot"]),
            ("diag_funnel_biomarker_bias", "Biomarker Discovery Small-Study Bias Funnel", "terracotta", {"mode": "funnel", "asym": True}, ["small-study-effect", "funnel-plot"]),
            ("diag_funnel_diagnostic_dor", "Diagnostic Odds-Ratio Deeks Funnel Plot", "lab_graphite", {"mode": "funnel", "asym": False}, ["deeks-funnel", "diagnostic-meta-analysis"]),
            ("diag_funnel_network_comp", "Comparison-Adjusted Network Funnel Plot", "dusty_plum", {"mode": "funnel", "asym": True}, ["network-meta-analysis", "funnel-plot"]),
            ("diag_calib_well_calibrated", "Clinical Risk-Model Calibration Belt (Ideal)", "slate_blue", {"mode": "calibration", "bow": 0.05}, ["calibration-plot", "brier-score", "clinical-prediction"]),
            ("diag_calib_overpredict", "Over-Predicting Clinical Score Calibration Curve", "terracotta", {"mode": "calibration", "bow": -0.22}, ["calibration", "overfitting", "risk-model"]),
            ("diag_calib_underpredict", "Under-Predicting Risk Score Calibration Belt", "sage_teal", {"mode": "calibration", "bow": 0.22}, ["calibration", "recalibration", "prognostic"]),
            ("diag_calib_external_ehr", "External EHR Validation Calibration Curve", "dusty_plum", {"mode": "calibration", "bow": 0.14}, ["ehr-validation", "calibration-belt"]),
            ("diag_calib_survival_5yr", "5-Year Survival Nomogram Calibration Curve", "muted_ochre", {"mode": "calibration", "bow": -0.10}, ["nomogram", "survival-calibration"]),
            ("diag_calib_ai_posthoc", "Platt-Recalibrated Clinical AI Reliability Curve", "lab_graphite", {"mode": "calibration", "bow": 0.08}, ["reliability-diagram", "clinical-ai"]),
            ("diag_calib_cv_risk_score", "10-Year Cardiovascular Risk Calibration Plot", "slate_blue", {"mode": "calibration", "bow": 0.18}, ["cardiovascular-risk", "calibration"]),
            ("diag_calib_icu_mortality", "ICU Mortality Prediction Calibration Belt", "sage_teal", {"mode": "calibration", "bow": -0.16}, ["icu-score", "calibration-curve"]),
        ],
    )

    # 15. Pharmacokinetic Concentration-Time Curves (Cmax, Tmax, AUC, t1/2) (24)
    add_group(
        "pk_concentration_time", "signaling-arrows", "Pharmacokinetics, PD & Dose-Response", ["NCIT:C15299", "OBI:0001204"],
        [
            ("pk_oral_bateman_cmax_auc", "Oral Single-Dose PK Curve (Cmax, Tmax, AUC, t1/2)", "slate_blue", {"route": "oral", "ka": 2.4, "ke": 0.35, "shade_auc": True, "show_half": True}, ["pharmacokinetics", "cmax", "auc", "half-life"]),
            ("pk_rapid_absorption_oral", "Rapid-Absorption Immediate-Release Oral PK", "sage_teal", {"route": "oral", "ka": 4.2, "ke": 0.42, "shade_auc": True, "show_half": True}, ["immediate-release", "tmax", "pk"]),
            ("pk_extended_release_flat", "Extended-Release Slow-Absorption Oral PK", "terracotta", {"route": "oral", "ka": 0.75, "ke": 0.24, "shade_auc": True, "show_half": True}, ["extended-release", "sustained-pk", "auc"]),
            ("pk_flip_flop_subcutaneous", "Subcutaneous Flip-Flop Depot Absorption PK", "dusty_plum", {"route": "oral", "ka": 0.48, "ke": 0.85, "shade_auc": True, "show_half": True}, ["flip-flop-kinetics", "subcutaneous", "depot"]),
            ("pk_iv_bolus_biexponential", "IV Bolus Two-Compartment Bi-Exponential Decay", "muted_ochre", {"route": "iv_bolus", "ka": 3.0, "ke": 0.35, "shade_auc": True, "show_half": True}, ["iv-bolus", "two-compartment", "alpha-beta-decay"]),
            ("pk_iv_bolus_rapid_clear", "IV Bolus Rapid-Clearance Elimination Profile", "lab_graphite", {"route": "iv_bolus", "ka": 4.5, "ke": 0.72, "shade_auc": False, "show_half": True}, ["clearance", "iv-bolus", "elimination"]),
            ("pk_iv_bolus_long_mab", "Monoclonal Antibody Long Half-Life IV PK", "slate_blue", {"route": "iv_bolus", "ka": 1.8, "ke": 0.16, "shade_auc": True, "show_half": True}, ["monoclonal-antibody", "long-half-life", "pk"]),
            ("pk_iv_infusion_plateau", "Constant-Rate IV Infusion Steady-State Plateau", "sage_teal", {"route": "iv_infusion", "ka": 2.0, "ke": 0.45, "shade_auc": True, "show_half": True}, ["iv-infusion", "steady-state", "css"]),
            ("pk_iv_infusion_short_bolus", "Short 30-Minute IV Infusion Concentration Curve", "terracotta", {"route": "iv_infusion", "ka": 2.0, "ke": 0.65, "shade_auc": True, "show_half": True}, ["short-infusion", "cmax", "pk"]),
            ("pk_iv_infusion_prolonged", "Prolonged Continuous IV Infusion PK Profile", "dusty_plum", {"route": "iv_infusion", "ka": 2.0, "ke": 0.28, "shade_auc": False, "show_half": True}, ["continuous-infusion", "beta-lactam", "pk"]),
            ("pk_multidose_accumulation", "Multiple-Dose Repeated Accumulation to Steady State", "muted_ochre", {"route": "multidose", "ka": 2.8, "ke": 0.32, "shade_auc": True, "show_half": False}, ["multi-dose", "accumulation", "steady-state"]),
            ("pk_multidose_rapid_elim", "Multiple-Dose Minimal-Accumulation Sawtooth PK", "slate_blue", {"route": "multidose", "ka": 3.8, "ke": 0.85, "shade_auc": False, "show_half": False}, ["multi-dose", "dosing-interval", "pk"]),
            ("pk_multidose_high_accum", "Long Half-Life Multi-Dose High Accumulation", "sage_teal", {"route": "multidose", "ka": 2.2, "ke": 0.18, "shade_auc": True, "show_half": False}, ["accumulation-ratio", "trough", "pk"]),
            ("pk_enterohepatic_recirc", "Enterohepatic Recirculation Double-Peak PK", "terracotta", {"route": "enterohepatic", "ka": 2.6, "ke": 0.40, "shade_auc": True, "show_half": True}, ["enterohepatic-recirculation", "secondary-peak", "pk"]),
            ("pk_biliary_double_peak", "Biliary Excretion Secondary-Absorption Peak", "dusty_plum", {"route": "enterohepatic", "ka": 3.4, "ke": 0.55, "shade_auc": False, "show_half": True}, ["double-peak", "biliary", "pk"]),
            ("pk_food_effect_delay", "Fed-State Delayed Tmax Food-Effect PK Curve", "muted_ochre", {"route": "oral", "ka": 1.1, "ke": 0.32, "shade_auc": True, "show_half": True}, ["food-effect", "bioavailability", "tmax"]),
            ("pk_renal_impairment_auc", "Renal Impairment Prolonged Half-Life & Elevated AUC", "lab_graphite", {"route": "oral", "ka": 2.3, "ke": 0.16, "shade_auc": True, "show_half": True}, ["renal-impairment", "auc-elevation", "pk"]),
            ("pk_hepatic_cyp_ddi", "CYP-Inhibition Drug-Drug Interaction Elevated AUC", "slate_blue", {"route": "oral", "ka": 2.8, "ke": 0.22, "shade_auc": True, "show_half": True}, ["ddi", "cyp-inhibition", "pharmacokinetics"]),
            ("pk_bioequivalence_be_auc", "Bioequivalence Oral AUC0-inf & Cmax Reference", "sage_teal", {"route": "oral", "ka": 2.6, "ke": 0.44, "shade_auc": True, "show_half": False}, ["bioequivalence", "generic-drug", "auc"]),
            ("pk_intramuscular_depot", "Intramuscular Long-Acting Injectable PK Curve", "terracotta", {"route": "oral", "ka": 0.62, "ke": 0.20, "shade_auc": True, "show_half": True}, ["long-acting-injectable", "im-depot", "pk"]),
            ("pk_inhaled_pulmonary_abs", "Inhaled Pulmonary Ultra-Fast Absorption PK", "dusty_plum", {"route": "oral", "ka": 5.5, "ke": 0.52, "shade_auc": True, "show_half": True}, ["inhaled-pk", "pulmonary-absorption"]),
            ("pk_transdermal_patch_inf", "Transdermal Patch Zero-Order Input & Washout", "muted_ochre", {"route": "iv_infusion", "ka": 1.5, "ke": 0.36, "shade_auc": True, "show_half": True}, ["transdermal-pk", "zero-order", "patch"]),
            ("pk_pediatric_allometric", "Pediatric Allometric-Scaled Clearance PK Curve", "lab_graphite", {"route": "oral", "ka": 3.1, "ke": 0.58, "shade_auc": False, "show_half": True}, ["pediatric-pk", "allometric-scaling"]),
            ("pk_poppk_typical_curve", "Population-PK Typical Individual Concentration Curve", "slate_blue", {"route": "oral", "ka": 1.9, "ke": 0.30, "shade_auc": True, "show_half": True}, ["poppk", "pharmacometrics", "pk"]),
        ],
    )

    # 16. PK/PD Hysteresis Loops (24)
    add_group(
        "pkpd_hysteresis", "signaling-arrows", "Pharmacokinetics, PD & Dose-Response", ["NCIT:C15720", "NCIT:C15299"],
        [
            ("pkpd_ccw_effect_comp", "Counter-Clockwise PK/PD Effect-Compartment Hysteresis", "slate_blue", {"direction": "ccw", "width": 15, "tilt": 0.0}, ["pk-pd", "hysteresis", "counter-clockwise", "effect-compartment"]),
            ("pkpd_cw_tolerance_loop", "Clockwise PK/PD Acute Tolerance Hysteresis Loop", "terracotta", {"direction": "cw", "width": 15, "tilt": 0.0}, ["pk-pd", "hysteresis", "clockwise", "tolerance"]),
            ("pkpd_ccw_wide_indirect", "Wide Counter-Clockwise Indirect-Response Hysteresis", "sage_teal", {"direction": "ccw", "width": 20, "tilt": 0.3}, ["indirect-response", "turnover-model", "pk-pd"]),
            ("pkpd_cw_tachyphylaxis", "Clockwise Receptor-Desensitization Tachyphylaxis Loop", "dusty_plum", {"direction": "cw", "width": 19, "tilt": -0.2}, ["tachyphylaxis", "desensitization", "pk-pd"]),
            ("pkpd_ccw_narrow_fast", "Narrow Counter-Clockwise Rapid-Equilibration Loop", "muted_ochre", {"direction": "ccw", "width": 9, "tilt": 0.1}, ["equilibration", "ke0", "pk-pd"]),
            ("pkpd_cw_narrow_metabolite", "Narrow Clockwise Antagonistic-Metabolite Loop", "lab_graphite", {"direction": "cw", "width": 10, "tilt": 0.25}, ["metabolite-antagonism", "clockwise-hysteresis"]),
            ("pkpd_open_loop_irrevers", "Open-Loop Irreversible Target-Inhibition PK/PD", "slate_blue", {"direction": "open_loop", "width": 14, "tilt": 0.0}, ["irreversible-inhibitor", "open-hysteresis", "pk-pd"]),
            ("pkpd_ccw_cns_bbb_delay", "CNS Blood-Brain-Barrier Distribution Delay Loop", "sage_teal", {"direction": "ccw", "width": 18, "tilt": 0.5}, ["bbb-penetration", "cns-pkpd", "hysteresis"]),
            ("pkpd_ccw_active_metab", "Active-Metabolite Formation Counter-Clockwise Loop", "terracotta", {"direction": "ccw", "width": 16, "tilt": -0.4}, ["active-metabolite", "prodrug", "pk-pd"]),
            ("pkpd_cw_prodrug_deplete", "Substrate-Depletion Clockwise Proteresis Loop", "dusty_plum", {"direction": "cw", "width": 17, "tilt": 0.4}, ["proteresis", "substrate-depletion", "pk-pd"]),
            ("pkpd_ccw_receptor_occup", "Slow Target-Off-Rate Receptor Occupancy Hysteresis", "muted_ochre", {"direction": "ccw", "width": 21, "tilt": -0.15}, ["receptor-occupancy", "residence-time", "pk-pd"]),
            ("pkpd_open_loop_cytotoxic", "Tumor-Cell-Kill Transit-Compartment Open Loop", "lab_graphite", {"direction": "open_loop", "width": 18, "tilt": 0.35}, ["transit-compartment", "oncology-pkpd"]),
            ("pkpd_ccw_anticoag_inr", "Warfarin Factor-Turnover Delayed INR Hysteresis", "slate_blue", {"direction": "ccw", "width": 22, "tilt": 0.2}, ["indirect-response", "coagulation", "pk-pd"]),
            ("pkpd_cw_opioid_tolerance", "Acute Analgesic Tolerance Clockwise Loop", "terracotta", {"direction": "cw", "width": 16, "tilt": -0.35}, ["acute-tolerance", "analgesia", "pk-pd"]),
            ("pkpd_ccw_biologic_tmdd", "TMDD Biologic Target-Engagement Hysteresis", "sage_teal", {"direction": "ccw", "width": 17, "tilt": 0.6}, ["tmdd", "biologics", "pk-pd"]),
            ("pkpd_cw_beta_agonist", "Beta-Agonist Downregulation Clockwise Loop", "dusty_plum", {"direction": "cw", "width": 14, "tilt": 0.5}, ["receptor-downregulation", "clockwise"]),
            ("pkpd_ccw_insulin_glucose", "Insulin-Glucose Indirect Biomarker Delay Loop", "muted_ochre", {"direction": "ccw", "width": 15, "tilt": -0.5}, ["insulin-pd", "glucose-lowering", "pk-pd"]),
            ("pkpd_open_loop_covalent", "Covalent Kinase-Inhibitor Persistent PD Loop", "slate_blue", {"direction": "open_loop", "width": 12, "tilt": -0.25}, ["covalent-inhibitor", "target-resynthesis"]),
            ("pkpd_ccw_qtc_hysteresis", "Cardiac QTc Prolongation Effect-Delay Loop", "terracotta", {"direction": "ccw", "width": 11, "tilt": 0.45}, ["qtc-prolongation", "cardiac-safety", "pk-pd"]),
            ("pkpd_cw_vasodilator_reflex", "Baroreflex-Compensated Vasodilator Clockwise Loop", "sage_teal", {"direction": "cw", "width": 18, "tilt": -0.45}, ["homeostatic-feedback", "clockwise-hysteresis"]),
            ("pkpd_ccw_cytokine_cascade", "Cytokine-Release Cascade Delayed PD Hysteresis", "dusty_plum", {"direction": "ccw", "width": 19, "tilt": 0.7}, ["cytokine-cascade", "immunology-pkpd"]),
            ("pkpd_open_loop_sirna", "siRNA RISC-Loaded Prolonged Knockdown Open Loop", "muted_ochre", {"direction": "open_loop", "width": 20, "tilt": 0.15}, ["sirna", "rna-therapeutics", "pk-pd"]),
            ("pkpd_ccw_anesthetic_eeg", "Anesthetic Biophase EEG-Suppression Hysteresis", "lab_graphite", {"direction": "ccw", "width": 13, "tilt": -0.3}, ["biophase", "anesthesia", "ke0"]),
            ("pkpd_cw_diuretic_braking", "Loop-Diuretic Natriuretic Braking Clockwise Loop", "slate_blue", {"direction": "cw", "width": 12, "tilt": 0.6}, ["diuretic-braking", "clockwise", "pk-pd"]),
        ],
    )

    # 17. Therapeutic Window (MEC, MTC, Steady-State Trough/Peak Band) (24)
    add_group(
        "therapeutic_window", "signaling-arrows", "Pharmacokinetics, PD & Dose-Response", ["NCIT:C15299", "NCIT:C15720"],
        [
            ("tw_ideal_steady_state", "Ideal Therapeutic Window Steady-State Dosing", "slate_blue", {"n_doses": 5, "mtc_y": 36, "mec_y": 72, "profile": "ideal"}, ["therapeutic-window", "mec", "mtc", "steady-state"]),
            ("tw_narrow_index_nti", "Narrow Therapeutic Index (NTI) Tight Corridor", "terracotta", {"n_doses": 5, "mtc_y": 46, "mec_y": 66, "profile": "ideal"}, ["narrow-therapeutic-index", "tdm", "mec-mtc"]),
            ("tw_wide_safety_margin", "Wide Therapeutic Margin Safe Dosing Window", "sage_teal", {"n_doses": 4, "mtc_y": 28, "mec_y": 80, "profile": "ideal"}, ["wide-therapeutic-index", "safety-margin"]),
            ("tw_supratherapeutic_tox", "Supratherapeutic Peak Toxicity Excursion Above MTC", "terracotta", {"n_doses": 5, "mtc_y": 42, "mec_y": 74, "profile": "toxic_spike"}, ["toxicity", "mtc-excursion", "overdose"]),
            ("tw_subtherapeutic_trough", "Subtherapeutic Trough Failure Below MEC", "muted_ochre", {"n_doses": 5, "mtc_y": 36, "mec_y": 68, "profile": "subtherapeutic"}, ["subtherapeutic", "trough", "underdosing"]),
            ("tw_loading_maintenance", "Loading Dose Rapid Entry into Therapeutic Window", "dusty_plum", {"n_doses": 5, "mtc_y": 34, "mec_y": 70, "profile": "loading"}, ["loading-dose", "maintenance-dose", "therapeutic-window"]),
            ("tw_extended_release_flat", "Extended-Release Flat Plateau Inside Window", "sage_teal", {"n_doses": 4, "mtc_y": 38, "mec_y": 72, "profile": "sustained"}, ["extended-release", "zero-order", "therapeutic-window"]),
            ("tw_tdm_vancomycin_trough", "Therapeutic Drug Monitoring (TDM) Trough-Peak Band", "slate_blue", {"n_doses": 6, "mtc_y": 40, "mec_y": 70, "profile": "ideal"}, ["tdm", "antibiotic-pk", "trough"]),
            ("tw_q12h_bid_fluctuation", "Twice-Daily BID Peak-Trough Corridor", "muted_ochre", {"n_doses": 6, "mtc_y": 34, "mec_y": 74, "profile": "ideal"}, ["bid-dosing", "peak-trough", "therapeutic-window"]),
            ("tw_q24h_qd_wide_swing", "Once-Daily QD Larger Peak-Trough Swing", "dusty_plum", {"n_doses": 3, "mtc_y": 32, "mec_y": 76, "profile": "ideal"}, ["qd-dosing", "fluctuation", "pk"]),
            ("tw_immunosuppressant_nti", "Transplant Immunosuppressant Narrow TDM Band", "terracotta", {"n_doses": 6, "mtc_y": 48, "mec_y": 68, "profile": "ideal"}, ["tacrolimus-tdm", "narrow-index", "transplant"]),
            ("tw_antiepileptic_steady", "Antiepileptic Steady-State Seizure-Control Band", "slate_blue", {"n_doses": 5, "mtc_y": 38, "mec_y": 70, "profile": "loading"}, ["antiepileptic", "steady-state", "window"]),
            ("tw_renal_accum_toxicity", "Renal Clearance Drop Causing MTC Crossing", "terracotta", {"n_doses": 6, "mtc_y": 44, "mec_y": 76, "profile": "toxic_spike"}, ["renal-accumulation", "toxicity", "mtc"]),
            ("tw_cyp_inducer_subther", "CYP-Inducer Accelerated Clearance Below MEC", "lab_graphite", {"n_doses": 4, "mtc_y": 34, "mec_y": 66, "profile": "subtherapeutic"}, ["cyp-induction", "subtherapeutic", "ddi"]),
            ("tw_continuous_iv_corridor", "Continuous IV Infusion Tight Window Control", "sage_teal", {"n_doses": 5, "mtc_y": 44, "mec_y": 68, "profile": "sustained"}, ["continuous-infusion", "icu-pk", "window"]),
            ("tw_chemo_mtd_corridor", "Oncology Cytotoxic Narrow MTD Corridor", "dusty_plum", {"n_doses": 4, "mtc_y": 46, "mec_y": 68, "profile": "toxic_spike"}, ["cytotoxic", "mtd", "therapeutic-index"]),
            ("tw_loading_high_narrow", "Bolus Loading into Narrow Therapeutic Corridor", "muted_ochre", {"n_doses": 4, "mtc_y": 42, "mec_y": 66, "profile": "loading"}, ["bolus-loading", "narrow-window"]),
            ("tw_pediatric_weight_band", "Weight-Adjusted Pediatric Therapeutic Corridor", "slate_blue", {"n_doses": 5, "mtc_y": 36, "mec_y": 74, "profile": "ideal"}, ["pediatric-dosing", "therapeutic-window"]),
            ("tw_biologic_q2w_trough", "Biologic Biweekly Maintenance Above Target MEC", "sage_teal", {"n_doses": 3, "mtc_y": 30, "mec_y": 72, "profile": "loading"}, ["biologic-trough", "target-engagement"]),
            ("tw_subther_missed_dose", "Missed-Dose Non-Adherence Subtherapeutic Dip", "terracotta", {"n_doses": 3, "mtc_y": 38, "mec_y": 70, "profile": "subtherapeutic"}, ["adherence", "missed-dose", "mec"]),
            ("tw_transdermal_steady", "Transdermal Steady-State Therapeutic Band", "dusty_plum", {"n_doses": 3, "mtc_y": 34, "mec_y": 76, "profile": "sustained"}, ["transdermal", "sustained-release", "window"]),
            ("tw_cardiac_antiarrhythmic", "Antiarrhythmic Narrow Safety Window Profile", "lab_graphite", {"n_doses": 5, "mtc_y": 47, "mec_y": 67, "profile": "ideal"}, ["antiarrhythmic", "nti", "cardiology"]),
            ("tw_antimicrobial_ft_mic", "Antimicrobial Time-Above-MIC (fT>MIC) Profile", "muted_ochre", {"n_doses": 4, "mtc_y": 32, "mec_y": 64, "profile": "ideal"}, ["mic", "antimicrobial-pkpd", "mec"]),
            ("tw_overdose_narrow_band", "Narrow-Index Overdose Acute MTC Breach", "slate_blue", {"n_doses": 4, "mtc_y": 48, "mec_y": 72, "profile": "toxic_spike"}, ["acute-toxicity", "narrow-index", "mtc"]),
        ],
    )

    # 18. Dose-Response EC50 / IC50 Hill Sigmoid Curves (23)
    add_group(
        "dose_response_sigmoid", "signaling-arrows", "Pharmacokinetics, PD & Dose-Response", ["OBI:0001195", "STATO:0000402"],
        [
            ("dr_ec50_full_agonist", "Full Agonist Dose-Response Hill Curve (EC50)", "slate_blue", {"mode": "ec50", "nh": 1.5, "ec50": 0.44, "compare": False}, ["dose-response", "ec50", "hill-curve", "agonist"]),
            ("dr_ic50_inhibition_curve", "Inhibitor Concentration-Response Curve (IC50)", "terracotta", {"mode": "ic50", "nh": 1.5, "ec50": 0.46, "compare": False}, ["ic50", "inhibition", "dose-response"]),
            ("dr_ec50_potency_compare", "Potency Shift Comparison (Two Agonist EC50s)", "sage_teal", {"mode": "ec50", "nh": 1.4, "ec50": 0.36, "compare": True}, ["potency", "ec50-shift", "sar"]),
            ("dr_ic50_selectivity_index", "On-Target vs Off-Target IC50 Selectivity Curve", "dusty_plum", {"mode": "ic50", "nh": 1.6, "ec50": 0.34, "compare": True}, ["selectivity-index", "ic50", "pharmacology"]),
            ("dr_schild_competitive", "Competitive Antagonist Rightward Schild Shift", "muted_ochre", {"mode": "schild", "nh": 1.4, "ec50": 0.30}, ["schild-shift", "competitive-antagonist", "kb"]),
            ("dr_noncompetitive_emax", "Non-Competitive Antagonist Emax Depression", "terracotta", {"mode": "noncomp", "nh": 1.4, "ec50": 0.42}, ["non-competitive", "emax-depression", "antagonist"]),
            ("dr_partial_agonist_comp", "Full vs Partial Agonist Intrinsic-Efficacy Curves", "slate_blue", {"mode": "partial", "nh": 1.4, "ec50": 0.44}, ["partial-agonist", "intrinsic-activity", "emax"]),
            ("dr_steep_hill_cooperat", "Steep Positive-Cooperativity Hill Curve (nH=3)", "sage_teal", {"mode": "ec50", "nh": 2.8, "ec50": 0.50, "compare": False}, ["cooperativity", "steep-hill", "ec50"]),
            ("dr_shallow_hill_hetero", "Shallow Negative-Cooperativity Hill Curve (nH=0.7)", "dusty_plum", {"mode": "ec50", "nh": 0.72, "ec50": 0.50, "compare": False}, ["shallow-slope", "hill-coefficient", "ec50"]),
            ("dr_hormesis_biphasic_bell", "Biphasic Bell-Shaped Hormesis Dose-Response", "muted_ochre", {"mode": "hormesis", "nh": 1.2, "ec50": 0.48}, ["hormesis", "biphasic", "hook-effect"]),
            ("dr_protac_hook_effect", "PROTAC Ternary-Complex Hook-Effect Curve", "lab_graphite", {"mode": "hormesis", "nh": 1.5, "ec50": 0.42}, ["hook-effect", "protac", "biphasic"]),
            ("dr_allosteric_pam_shift", "Positive Allosteric Modulator Leftward Shift", "slate_blue", {"mode": "schild", "nh": 1.6, "ec50": 0.28}, ["pam", "allosteric-modulator", "ec50"]),
            ("dr_allosteric_nam_depress", "Negative Allosteric Modulator Emax Suppression", "terracotta", {"mode": "noncomp", "nh": 1.7, "ec50": 0.48}, ["nam", "allosteric", "dose-response"]),
            ("dr_steep_ic50_cytotoxic", "Steep Cytotoxic Cell-Viability IC50 Sigmoid", "sage_teal", {"mode": "ic50", "nh": 2.6, "ec50": 0.52, "compare": False}, ["cytotoxicity", "gi50", "ic50"]),
            ("dr_resistant_ic50_shift", "Drug-Resistant Mutant Rightward IC50 Shift", "dusty_plum", {"mode": "ic50", "nh": 1.5, "ec50": 0.30, "compare": True}, ["drug-resistance", "ic50-shift", "oncology"]),
            ("dr_biased_agonist_dual", "Biased Agonism Pathway-Selective EC50 Curves", "muted_ochre", {"mode": "partial", "nh": 1.6, "ec50": 0.38}, ["biased-agonism", "gpcr", "ec50"]),
            ("dr_receptor_reserve_spare", "Spare-Receptor Reserve Potency Shift Curves", "slate_blue", {"mode": "schild", "nh": 1.2, "ec50": 0.34}, ["spare-receptors", "receptor-reserve", "ec50"]),
            ("dr_irreversible_alkylate", "Irreversible Antagonist Progressive Emax Loss", "terracotta", {"mode": "noncomp", "nh": 1.3, "ec50": 0.38}, ["irreversible-antagonist", "emax"]),
            ("dr_ec90_target_coverage", "EC50 / EC90 Clinical Target-Coverage Sigmoid", "sage_teal", {"mode": "ec50", "nh": 1.9, "ec50": 0.40, "compare": False}, ["ec90", "target-coverage", "pk-pd"]),
            ("dr_neutralizing_nt50", "Viral Neutralization Titer Sigmoid (NT50)", "dusty_plum", {"mode": "ic50", "nh": 1.8, "ec50": 0.48, "compare": True}, ["nt50", "neutralization-assay", "vaccine"]),
            ("dr_herg_safety_margin", "hERG Channel Inhibition Safety-Margin IC50", "lab_graphite", {"mode": "ic50", "nh": 1.2, "ec50": 0.38, "compare": True}, ["herg", "safety-pharmacology", "ic50"]),
            ("dr_biphasic_cytokine_opt", "Biphasic Optimal-Dose Cytokine Activation Curve", "muted_ochre", {"mode": "hormesis", "nh": 1.3, "ec50": 0.56}, ["optimal-biological-dose", "biphasic"]),
            ("dr_dual_partial_potency", "Partial-Agonist Low-Intrinsic-Activity Curve", "slate_blue", {"mode": "partial", "nh": 2.0, "ec50": 0.52}, ["partial-agonist", "pharmacology"]),
        ],
    )

    # 19. Lateral-Flow Rapid Immunochromatographic Test Strips (23)
    add_group(
        "lateral_flow_assay", "labware-assays", "Point-of-Care & Molecular Diagnostics", ["OBI:0001638", "NCIT:C176382"],
        [
            ("lfa_positive_ct_horiz", "Lateral-Flow Rapid Test Positive (C + T Bands)", "slate_blue", {"orient": "horiz", "bands": ["C", "T1"], "droplet": True}, ["lateral-flow", "rapid-test", "positive", "poc"]),
            ("lfa_negative_c_only", "Lateral-Flow Rapid Test Negative (Control Line Only)", "sage_teal", {"orient": "horiz", "bands": ["C"], "droplet": True}, ["lateral-flow", "negative", "control-line"]),
            ("lfa_invalid_no_ctrl", "Lateral-Flow Invalid Result (Missing Control Line)", "terracotta", {"orient": "horiz", "bands": ["T1"], "droplet": False}, ["lateral-flow", "invalid-test", "qc"]),
            ("lfa_multiplex_flu_sars", "Multiplex Respiratory LFA (C + FluA + FluB + SARS)", "dusty_plum", {"orient": "horiz", "bands": ["C", "T1", "T2", "T3"], "droplet": True}, ["multiplex-lfa", "respiratory-panel", "poc"]),
            ("lfa_serology_igm_igg", "Serology Antibody LFA Strip (C + IgM + IgG)", "muted_ochre", {"orient": "horiz", "bands": ["C", "T1", "T2"], "droplet": True}, ["serology", "igm-igg", "lateral-flow"]),
            ("lfa_vertical_dipstick_pos", "Vertical Urine/Saliva Dipstick Positive (C + T)", "slate_blue", {"orient": "vert", "bands": ["C", "T1"], "droplet": True}, ["dipstick", "lateral-flow", "urinalysis"]),
            ("lfa_vertical_dipstick_neg", "Vertical Dipstick Negative Control Band", "sage_teal", {"orient": "vert", "bands": ["C"], "droplet": False}, ["dipstick", "negative", "lateral-flow"]),
            ("lfa_vertical_multiplex", "Vertical Multiplex Three-Line Immunostrip", "terracotta", {"orient": "vert", "bands": ["C", "T1", "T2"], "droplet": True}, ["multiplex-strip", "dipstick", "poc"]),
            ("lfa_dual_channel_combo", "Dual-Channel Multiplex Lateral-Flow Cassette", "dusty_plum", {"orient": "dual_cassette", "bands": ["C", "T1", "T2"], "droplet": False}, ["dual-cassette", "multiplex", "lateral-flow"]),
            ("lfa_dual_channel_neg", "Dual-Channel Cassette Discordant Positive/Negative", "muted_ochre", {"orient": "dual_cassette", "bands": ["C"], "droplet": False}, ["dual-cassette", "differential-dx"]),
            ("lfa_malaria_pf_pan", "Malaria Pf/Pan-LDH Rapid Diagnostic Cassette", "lab_graphite", {"orient": "horiz", "bands": ["C", "T1", "T2"], "droplet": False}, ["malaria-rdt", "global-health", "lateral-flow"]),
            ("lfa_cardiac_troponin_rdt", "Cardiac Troponin-I Rapid Lateral-Flow Cassette", "terracotta", {"orient": "horiz", "bands": ["C", "T1"], "droplet": False}, ["troponin", "cardiac-poc", "lateral-flow"]),
            ("lfa_strep_a_throat_swab", "Group-A Strep Rapid Antigen Immunostrip", "slate_blue", {"orient": "vert", "bands": ["C", "T1"], "droplet": False}, ["strep-a", "rapid-antigen", "poc"]),
            ("lfa_hiv_syphilis_duo", "HIV/Syphilis Dual-Pathogen Rapid Cassette", "sage_teal", {"orient": "dual_cassette", "bands": ["C", "T1"], "droplet": False}, ["dual-rdt", "infectious-disease", "poc"]),
            ("lfa_dengue_ns1_ab", "Dengue NS1 Antigen & Antibody Dual Cassette", "dusty_plum", {"orient": "dual_cassette", "bands": ["C", "T1", "T2", "T3"], "droplet": False}, ["dengue-rdt", "ns1", "lateral-flow"]),
            ("lfa_fecal_fit_occult", "Fecal Immunochemical Test (FIT) Lateral-Flow Strip", "muted_ochre", {"orient": "vert", "bands": ["C", "T1"], "droplet": True}, ["fit-test", "colorectal-screening", "lfa"]),
            ("lfa_hcg_pregnancy_strip", "Beta-hCG Quantitative-Read Lateral-Flow Cassette", "slate_blue", {"orient": "horiz", "bands": ["C", "T1"], "droplet": True}, ["hcg", "lateral-flow", "poc"]),
            ("lfa_crp_pct_sepsis", "CRP/Procalcitonin Dual Sepsis Rapid Cassette", "terracotta", {"orient": "horiz", "bands": ["C", "T1", "T2"], "droplet": True}, ["crp", "procalcitonin", "sepsis-poc"]),
            ("lfa_competitive_toxin", "Competitive-Format Mycotoxin/Drug-Screen Strip", "lab_graphite", {"orient": "vert", "bands": ["C", "T2"], "droplet": True}, ["competitive-lfa", "toxicology-screen"]),
            ("lfa_crispr_paper_readout", "CRISPR-Dx Lateral-Flow Paper Readout Strip", "sage_teal", {"orient": "vert", "bands": ["C", "T1", "T3"], "droplet": True}, ["crispr-lfa", "molecular-poc"]),
            ("lfa_faint_low_titer", "Low-Viral-Load Faint-Line Lateral-Flow Readout", "dusty_plum", {"orient": "horiz", "bands": ["C", "T2"], "droplet": True}, ["low-titer", "limit-of-detection", "lfa"]),
            ("lfa_dual_3line_panel", "Dual-Window Respiratory Antigen Cassette", "muted_ochre", {"orient": "dual_cassette", "bands": ["C", "T1", "T3"], "droplet": False}, ["respiratory-rdt", "dual-cassette"]),
            ("lfa_allergen_ige_strip", "Allergen-Specific IgE Multiplex Rapid Strip", "slate_blue", {"orient": "horiz", "bands": ["C", "T1", "T2", "T3"], "droplet": False}, ["allergy-dx", "multiplex-lfa"]),
        ],
    )

    # 20. Point-of-Care Microfluidic Diagnostic Cartridge (23)
    add_group(
        "poc_microfluidic_cartridge", "labware-assays", "Point-of-Care & Molecular Diagnostics", ["OBI:0001909", "NCIT:C176382"],
        [
            ("mfc_serpentine_mixer_4", "Point-of-Care Microfluidic Serpentine Card (4-Turn)", "slate_blue", {"form": "card", "turns": 4, "n_chambers": 2}, ["microfluidics", "poc-cartridge", "lab-on-a-chip"]),
            ("mfc_serpentine_mixer_6", "High-Efficiency 6-Turn Microfluidic Mixing Chip", "sage_teal", {"form": "card", "turns": 6, "n_chambers": 2}, ["serpentine-channel", "microfluidics", "diagnostics"]),
            ("mfc_serpentine_compact_3", "Rapid 3-Turn Capillary Microfluidic Card", "terracotta", {"form": "card", "turns": 3, "n_chambers": 2}, ["capillary-microfluidics", "poc"]),
            ("mfc_serpentine_long_5", "Five-Turn Blood-Plasma Separation Cartridge", "dusty_plum", {"form": "card", "turns": 5, "n_chambers": 3}, ["plasma-separation", "microfluidics"]),
            ("mfc_serpentine_elisa_4", "Microfluidic Chemiluminescent Immunoassay Card", "muted_ochre", {"form": "card", "turns": 4, "n_chambers": 3}, ["microfluidic-elisa", "immunoassay"]),
            ("mfc_serpentine_coag_3", "Point-of-Care Coagulation INR Microfluidic Chip", "lab_graphite", {"form": "card", "turns": 3, "n_chambers": 2}, ["coagulation", "inr-poc", "microfluidics"]),
            ("mfc_serpentine_sepsis_6", "Whole-Blood Pathogen-Lysis Microfluidic Card", "slate_blue", {"form": "card", "turns": 6, "n_chambers": 3}, ["sample-prep", "sepsis-dx", "microfluidics"]),
            ("mfc_serpentine_ctc_5", "Circulating Tumor Cell Microfluidic Capture Chip", "terracotta", {"form": "card", "turns": 5, "n_chambers": 2}, ["ctc-capture", "liquid-biopsy", "microfluidics"]),
            ("mfc_centrifugal_disc_4", "Centrifugal Lab-on-a-Disc 4-Sector Rotor", "sage_teal", {"form": "disc", "turns": 4, "n_chambers": 3}, ["lab-on-a-disc", "centrifugal-microfluidics"]),
            ("mfc_centrifugal_disc_6", "Centrifugal 6-Panel Clinical Chemistry Disc", "slate_blue", {"form": "disc", "turns": 4, "n_chambers": 5}, ["chemistry-rotor", "lab-on-a-disc", "poc"]),
            ("mfc_centrifugal_disc_5", "Five-Sector Centrifugal Nucleic-Acid Disc", "dusty_plum", {"form": "disc", "turns": 4, "n_chambers": 4}, ["centrifugal-pcr", "lab-on-a-disc"]),
            ("mfc_centrifugal_disc_3", "Three-Chamber Centrifugal Plasma Separation Disc", "muted_ochre", {"form": "disc", "turns": 3, "n_chambers": 2}, ["plasma-rotor", "poc-disc"]),
            ("mfc_centrifugal_elisa_6", "Centrifugal Multiplex Serology Rotor Disc", "terracotta", {"form": "disc", "turns": 5, "n_chambers": 5}, ["serology-disc", "centrifugal-microfluidics"]),
            ("mfc_centrifugal_amr_5", "Antimicrobial Susceptibility Centrifugal Disc", "lab_graphite", {"form": "disc", "turns": 4, "n_chambers": 4}, ["ast-poc", "amr", "lab-on-a-disc"]),
            ("mfc_blister_pcr_3", "Sample-to-Answer 3-Blister Multiplex PCR Cartridge", "slate_blue", {"form": "blister", "turns": 4, "n_chambers": 3}, ["sample-to-answer", "pcr-cartridge", "blister-pack"]),
            ("mfc_blister_pcr_4", "Four-Reagent Blister Respiratory PCR Cartridge", "sage_teal", {"form": "blister", "turns": 4, "n_chambers": 4}, ["respiratory-pcr", "poc-cartridge"]),
            ("mfc_blister_tb_rif", "Tuberculosis Drug-Resistance PCR Blister Cartridge", "terracotta", {"form": "blister", "turns": 4, "n_chambers": 3}, ["tb-diagnostics", "molecular-poc"]),
            ("mfc_blister_sti_panel", "Rapid STI Multiplex Molecular Blister Cartridge", "dusty_plum", {"form": "blister", "turns": 4, "n_chambers": 4}, ["sti-panel", "poc-molecular"]),
            ("mfc_blister_meningitis", "CSF Meningitis/Encephalitis Blister Array", "muted_ochre", {"form": "blister", "turns": 4, "n_chambers": 3}, ["syndromic-panel", "blister-cartridge"]),
            ("mfc_blister_blood_cult", "Positive Blood-Culture ID Blister Cartridge", "lab_graphite", {"form": "blister", "turns": 4, "n_chambers": 4}, ["blood-culture-id", "sepsis-poc"]),
            ("mfc_blister_gi_panel", "Gastrointestinal Pathogen Multiplex Blister Card", "slate_blue", {"form": "blister", "turns": 4, "n_chambers": 2}, ["gi-panel", "syndromic-dx"]),
            ("mfc_blister_viral_load", "Point-of-Care HIV/HCV Viral-Load Blister Cartridge", "sage_teal", {"form": "blister", "turns": 4, "n_chambers": 3}, ["viral-load", "poc-pcr"]),
            ("mfc_serpentine_digital_7", "Seven-Turn Droplet Microfluidic Diagnostic Chip", "terracotta", {"form": "card", "turns": 7, "n_chambers": 3}, ["droplet-microfluidics", "digital-poc"]),
        ],
    )

    # 21. Isothermal LAMP / RPA & CRISPR-Dx Readout (23)
    add_group(
        "isothermal_lamp_crispr_dx", "labware-assays", "Point-of-Care & Molecular Diagnostics", ["OBI:0002771", "NCIT:C176382"],
        [
            ("iso_rt_lamp_3curve_tt", "Real-Time RT-LAMP Fluorescence Amplification Readout", "slate_blue", {"mode": "lamp_curve", "n_curves": 3}, ["rt-lamp", "isothermal", "fluorescence-readout"]),
            ("iso_rpa_2curve_fast", "Ultra-Fast RPA Isothermal Amplification Curves", "sage_teal", {"mode": "lamp_curve", "n_curves": 2}, ["rpa", "isothermal-amplification", "poc"]),
            ("iso_lamp_4curve_serial", "LAMP Serial-Dilution Standard Curve Readout", "terracotta", {"mode": "lamp_curve", "n_curves": 4}, ["lamp", "standard-curve", "lod"]),
            ("iso_nasba_rna_curves", "NASBA Isothermal RNA Amplification Readout", "dusty_plum", {"mode": "lamp_curve", "n_curves": 3}, ["nasba", "rna-diagnostics", "isothermal"]),
            ("iso_hda_amplification", "Helicase-Dependent Amplification (HDA) Curves", "muted_ochre", {"mode": "lamp_curve", "n_curves": 2}, ["hda", "isothermal-dx"]),
            ("iso_rca_rolling_circle", "Rolling-Circle Amplification (RCA) Kinetics", "lab_graphite", {"mode": "lamp_curve", "n_curves": 3}, ["rca", "isothermal", "biosensor"]),
            ("iso_crispr_cas12_kinetics", "CRISPR-Cas12a Collateral Fluorescence Kinetics", "slate_blue", {"mode": "lamp_curve", "n_curves": 3}, ["cas12a", "crispr-dx", "fluorescence"]),
            ("iso_crispr_cas13_rna_kin", "CRISPR-Cas13a RNA-Detection Fluorescence Curves", "sage_teal", {"mode": "lamp_curve", "n_curves": 4}, ["cas13a", "crispr-dx", "rna-detection"]),
            ("iso_crispr_cas12_cleave", "Cas12a dsDNA-Activated Collateral FQ Cleavage", "terracotta", {"mode": "crispr_cleavage"}, ["cas12a", "collateral-cleavage", "fq-reporter"]),
            ("iso_crispr_cas13_cleave", "Cas13a ssRNA-Activated Reporter Cleavage", "dusty_plum", {"mode": "crispr_cleavage"}, ["cas13a", "collateral-cleavage", "crispr-dx"]),
            ("iso_crispr_onepot_lamp", "One-Pot RT-LAMP + Cas12b Collateral Cleavage", "muted_ochre", {"mode": "crispr_cleavage"}, ["one-pot", "rt-lamp", "cas12b"]),
            ("iso_crispr_snp_discrim", "CRISPR-Dx Single-Nucleotide Mutation Cleavage", "slate_blue", {"mode": "crispr_cleavage"}, ["snp-detection", "crispr-dx", "precision-dx"]),
            ("iso_crispr_amr_gene_dx", "CRISPR-Dx Antimicrobial-Resistance Gene Cleavage", "sage_teal", {"mode": "crispr_cleavage"}, ["amr-diagnostics", "crispr-dx"]),
            ("iso_crispr_biotin_fam", "CRISPR FAM-Biotin Lateral-Flow Reporter Cleavage", "terracotta", {"mode": "crispr_cleavage"}, ["fam-biotin", "crispr-lfa"]),
            ("iso_crispr_cas14_ssdna", "Cas14a Ultra-Specific ssDNA Target Cleavage", "lab_graphite", {"mode": "crispr_cleavage"}, ["cas14", "crispr-diagnostics"]),
            ("iso_lamp_color_4tube_pos", "Colorimetric RT-LAMP 4-Tube Strip (3 Pos, 1 NTC)", "terracotta", {"mode": "colorimetric_tubes", "n_tubes": 4, "pos_mask": [1, 1, 0, 1]}, ["colorimetric-lamp", "phenol-red", "poc"]),
            ("iso_lamp_color_5tube_scr", "Colorimetric LAMP 5-Tube Screening Strip", "sage_teal", {"mode": "colorimetric_tubes", "n_tubes": 5, "pos_mask": [1, 0, 1, 1, 0]}, ["colorimetric-lamp", "tube-strip"]),
            ("iso_lamp_color_4tube_neg", "Colorimetric LAMP Negative Control Verification", "slate_blue", {"mode": "colorimetric_tubes", "n_tubes": 4, "pos_mask": [1, 0, 0, 0]}, ["lamp-qc", "ntc", "colorimetric"]),
            ("iso_lamp_color_5tube_all", "Colorimetric LAMP High-Positivity Panel Strip", "dusty_plum", {"mode": "colorimetric_tubes", "n_tubes": 5, "pos_mask": [1, 1, 1, 1, 0]}, ["colorimetric-lamp", "panel"]),
            ("iso_lamp_hnb_metal_ind", "Hydroxy-Naphthol Blue (HNB) LAMP Color Readout", "muted_ochre", {"mode": "colorimetric_tubes", "n_tubes": 4, "pos_mask": [0, 1, 1, 0]}, ["hnb-lamp", "colorimetric"]),
            ("iso_lamp_turbidity_tubes", "Magnesium-Pyrophosphate Turbidity LAMP Tubes", "lab_graphite", {"mode": "colorimetric_tubes", "n_tubes": 5, "pos_mask": [1, 0, 1, 0, 1]}, ["turbidity-lamp", "isothermal"]),
            ("iso_rpa_exo_probe_curve", "RPA-Exo Fluorescent Probe Real-Time Readout", "slate_blue", {"mode": "lamp_curve", "n_curves": 4}, ["rpa-exo", "isothermal", "poc"]),
            ("iso_crispr_multiplex_4", "Multiplex 4-Target CRISPR-Dx Fluorescence Curves", "terracotta", {"mode": "lamp_curve", "n_curves": 4}, ["multiplex-crispr", "diagnostics"]),
        ],
    )

    # 22. Point-of-Care Clinical Analyzer & Cartridge Reader (24)
    add_group(
        "poc_analyzer_reader", "labware-assays", "Point-of-Care & Molecular Diagnostics", ["OBI:0000968", "NCIT:C176382"],
        [
            ("poc_handheld_blood_gas", "Handheld Point-of-Care Blood-Gas Cartridge Meter", "slate_blue", {"style": "handheld", "screen_mode": "bars"}, ["blood-gas", "poc-analyzer", "electrolytes"]),
            ("poc_handheld_lactate_wave", "Handheld Arterial Lactate & pH POC Reader", "terracotta", {"style": "handheld", "screen_mode": "wave"}, ["lactate", "critical-care", "poc-meter"]),
            ("poc_handheld_inr_gauge", "Handheld Coagulation PT/INR Cartridge Meter", "sage_teal", {"style": "handheld", "screen_mode": "gauge"}, ["inr-meter", "anticoagulation", "poc"]),
            ("poc_handheld_ketone_bars", "Handheld Blood Glucose & Ketone Clinical Meter", "dusty_plum", {"style": "handheld", "screen_mode": "bars"}, ["ketone", "glucose-meter", "poc"]),
            ("poc_handheld_troponin_rd", "Handheld High-Sensitivity Troponin POC Reader", "muted_ochre", {"style": "handheld", "screen_mode": "gauge"}, ["troponin", "emergency-poc", "cardiac"]),
            ("poc_handheld_crp_reader", "Handheld Quantitative CRP Lateral-Flow Reader", "lab_graphite", {"style": "handheld", "screen_mode": "bars"}, ["crp-reader", "optical-poc", "diagnostics"]),
            ("poc_handheld_ddimer_wave", "Handheld D-Dimer Thromboembolism POC Meter", "slate_blue", {"style": "handheld", "screen_mode": "wave"}, ["d-dimer", "thrombosis", "poc"]),
            ("poc_handheld_hgb_anemia", "Handheld Hemoglobin & Hematocrit Microcuvette Reader", "terracotta", {"style": "handheld", "screen_mode": "gauge"}, ["hemoglobin", "anemia-screening", "poc"]),
            ("poc_benchtop_bloodgas_bar", "Benchtop Critical-Care Blood-Gas & Electrolyte Unit", "slate_blue", {"style": "benchtop", "screen_mode": "bars"}, ["blood-gas-analyzer", "icu", "benchtop-poc"]),
            ("poc_benchtop_hba1c_gauge", "Benchtop Point-of-Care HbA1c Glycemic Analyzer", "sage_teal", {"style": "benchtop", "screen_mode": "gauge"}, ["hba1c", "diabetes-poc", "benchtop"]),
            ("poc_benchtop_immuno_wave", "Benchtop Chemiluminescent Cardiac Immunoassay Unit", "terracotta", {"style": "benchtop", "screen_mode": "wave"}, ["cardiac-immunoassay", "bnp", "benchtop-poc"]),
            ("poc_benchtop_cbc_hematol", "Compact Point-of-Care 5-Part Hematology Analyzer", "dusty_plum", {"style": "benchtop", "screen_mode": "bars"}, ["cbc", "hematology-poc", "wbc-diff"]),
            ("poc_benchtop_pcr_dock", "Benchtop Sample-to-Answer Rapid PCR Dock", "muted_ochre", {"style": "benchtop", "screen_mode": "wave"}, ["rapid-pcr", "molecular-poc", "cartridge-dock"]),
            ("poc_benchtop_lipid_panel", "Benchtop Lipid Profile & Liver-Enzyme POC Unit", "lab_graphite", {"style": "benchtop", "screen_mode": "bars"}, ["lipid-panel", "clinical-chemistry", "poc"]),
            ("poc_benchtop_urinalysis", "Automated Point-of-Care Strip Urinalysis Reader", "slate_blue", {"style": "benchtop", "screen_mode": "gauge"}, ["urinalysis", "strip-reader", "poc"]),
            ("poc_benchtop_coag_visco", "Viscoelastic Thromboelastography POC Analyzer", "sage_teal", {"style": "benchtop", "screen_mode": "wave"}, ["teg", "rotem", "hemostasis-poc"]),
            ("poc_rotor_chemistry_bars", "Centrifugal Rotor-Disc Clinical Chemistry Analyzer", "terracotta", {"style": "rotor_unit", "screen_mode": "bars"}, ["rotor-analyzer", "comprehensive-metabolic", "poc"]),
            ("poc_rotor_immuno_gauge", "Rotary Disc Multiplex Immunoassay Reader", "dusty_plum", {"style": "rotor_unit", "screen_mode": "gauge"}, ["rotary-immunoassay", "multiplex-poc"]),
            ("poc_rotor_renal_panel", "Centrifugal Renal-Function Creatinine/eGFR Reader", "muted_ochre", {"style": "rotor_unit", "screen_mode": "bars"}, ["renal-panel", "egfr", "poc-rotor"]),
            ("poc_rotor_sepsis_wave", "Rotary Microfluidic Sepsis Biomarker Analyzer", "slate_blue", {"style": "rotor_unit", "screen_mode": "wave"}, ["sepsis-biomarker", "rotor-poc"]),
            ("poc_rotor_liver_metab", "Centrifugal Hepatic ALT/AST/Bilirubin POC Reader", "sage_teal", {"style": "rotor_unit", "screen_mode": "bars"}, ["hepatic-panel", "liver-enzymes", "poc"]),
            ("poc_rotor_vet_onehealth", "One-Health Portable Centrifugal Blood Analyzer", "lab_graphite", {"style": "rotor_unit", "screen_mode": "gauge"}, ["one-health", "portable-chemistry", "poc"]),
            ("poc_rotor_thyroid_tsh", "Rotary Point-of-Care Thyroid TSH/T4 Reader", "terracotta", {"style": "rotor_unit", "screen_mode": "wave"}, ["thyroid-panel", "tsh", "poc"]),
            ("poc_rotor_ferritin_iron", "Centrifugal Micronutrient & Ferritin POC Analyzer", "dusty_plum", {"style": "rotor_unit", "screen_mode": "bars"}, ["ferritin", "micronutrient", "poc"]),
        ],
    )

    # 23. Wearable Single-Lead / Multi-Lead Adhesive ECG Patch (24)
    add_group(
        "wearable_ecg_patch", "clinical-medical", "Wearables & Digital Health Biomarkers", ["NCIT:C38053", "NCIT:C176382"],
        [
            ("ecg_patch_hourglass_sinus", "Adhesive Single-Lead Sinus-Rhythm ECG Patch", "slate_blue", {"shape": "hourglass", "rhythm": "sinus", "wireless": True}, ["ecg-patch", "wearable", "holter", "sinus-rhythm"]),
            ("ecg_patch_hourglass_afib", "Atrial Fibrillation Screening Adhesive ECG Patch", "terracotta", {"shape": "hourglass", "rhythm": "afib", "wireless": True}, ["afib-screening", "ecg-patch", "arrhythmia"]),
            ("ecg_patch_hourglass_tachy", "Ventricular Tachycardia Detection ECG Patch", "sage_teal", {"shape": "hourglass", "rhythm": "tachy", "wireless": True}, ["tachycardia", "cardiac-telemetry", "ecg-patch"]),
            ("ecg_patch_hourglass_st", "ST-Elevation Ischemia Monitoring ECG Patch", "dusty_plum", {"shape": "hourglass", "rhythm": "st_elev", "wireless": True}, ["st-elevation", "ischemia", "ecg-patch"]),
            ("ecg_patch_hourglass_local", "Offline 14-Day Ambulatory Holter ECG Patch", "muted_ochre", {"shape": "hourglass", "rhythm": "sinus", "wireless": False}, ["14-day-holter", "ambulatory-ecg", "wearable"]),
            ("ecg_patch_hourglass_pvc", "Premature Ventricular Contraction Burden Patch", "lab_graphite", {"shape": "hourglass", "rhythm": "afib", "wireless": False}, ["pvc-burden", "holter-patch", "cardiology"]),
            ("ecg_patch_oval_sinus", "Low-Profile Oval Hydrocolloid ECG Chest Patch", "slate_blue", {"shape": "oval", "rhythm": "sinus", "wireless": True}, ["chest-patch", "biometric-wearable", "ecg"]),
            ("ecg_patch_oval_afib", "Post-Stroke Cryptogenic AFib Monitor Patch", "terracotta", {"shape": "oval", "rhythm": "afib", "wireless": True}, ["cryptogenic-stroke", "afib", "ecg-patch"]),
            ("ecg_patch_oval_tachy", "Exercise Stress Telemetry Oval ECG Patch", "sage_teal", {"shape": "oval", "rhythm": "tachy", "wireless": True}, ["exercise-ecg", "telemetry-patch"]),
            ("ecg_patch_oval_st", "Post-PCI Ambulatory ST-Segment ECG Patch", "dusty_plum", {"shape": "oval", "rhythm": "st_elev", "wireless": True}, ["post-pci", "st-monitoring", "wearable"]),
            ("ecg_patch_oval_offline", "Waterproof Shower-Safe Recording ECG Patch", "muted_ochre", {"shape": "oval", "rhythm": "sinus", "wireless": False}, ["waterproof-patch", "holter", "ecg"]),
            ("ecg_patch_oval_qtc", "Clinical Trial QTc-Safety Monitoring ECG Patch", "lab_graphite", {"shape": "oval", "rhythm": "st_elev", "wireless": False}, ["qtc-monitoring", "cardiac-safety", "dct"]),
            ("ecg_patch_hex_sinus", "Hexagonal Multi-Sensor ECG & Respiration Patch", "slate_blue", {"shape": "hex_wing", "rhythm": "sinus", "wireless": True}, ["multi-sensor-patch", "cardiopulmonary", "wearable"]),
            ("ecg_patch_hex_afib", "Hospital-at-Home Continuous Telemetry Hex Patch", "terracotta", {"shape": "hex_wing", "rhythm": "afib", "wireless": True}, ["hospital-at-home", "rpm", "ecg-patch"]),
            ("ecg_patch_hex_tachy", "ICU Step-Down Wireless Cardiac Telemetry Patch", "sage_teal", {"shape": "hex_wing", "rhythm": "tachy", "wireless": True}, ["icu-stepdown", "wireless-ecg"]),
            ("ecg_patch_hex_st", "Acute Chest-Pain Triage Telemetry Hex Patch", "dusty_plum", {"shape": "hex_wing", "rhythm": "st_elev", "wireless": True}, ["triage", "acute-coronary", "ecg-patch"]),
            ("ecg_patch_hex_offline", "Pediatric Low-Adhesion Hexagonal ECG Patch", "muted_ochre", {"shape": "hex_wing", "rhythm": "sinus", "wireless": False}, ["pediatric-cardiology", "ecg-patch"]),
            ("ecg_patch_hex_hrv", "Heart-Rate Variability Autonomic Hex ECG Patch", "lab_graphite", {"shape": "hex_wing", "rhythm": "tachy", "wireless": False}, ["hrv", "autonomic", "digital-biomarker"]),
            ("ecg_patch_diag_sinus", "Diagonal Sternum-Axis Lead-II ECG Patch", "slate_blue", {"shape": "diagonal", "rhythm": "sinus", "wireless": True}, ["lead-ii", "sternum-patch", "ecg"]),
            ("ecg_patch_diag_afib", "Diagonal Pre-Cordial Arrhythmia Patch", "terracotta", {"shape": "diagonal", "rhythm": "afib", "wireless": True}, ["precordial", "arrhythmia", "ecg-patch"]),
            ("ecg_patch_diag_tachy", "Syncope Event-Loop Diagonal ECG Patch", "sage_teal", {"shape": "diagonal", "rhythm": "tachy", "wireless": True}, ["syncope", "event-monitor", "wearable"]),
            ("ecg_patch_diag_st", "Silent-Ischemia Continuous Diagonal ECG Patch", "dusty_plum", {"shape": "diagonal", "rhythm": "st_elev", "wireless": True}, ["silent-ischemia", "ecg-patch"]),
            ("ecg_patch_diag_offline", "Decentralized Trial Baseline Diagonal ECG Patch", "muted_ochre", {"shape": "diagonal", "rhythm": "sinus", "wireless": False}, ["dct", "baseline-ecg", "wearable"]),
            ("ecg_patch_diag_postablat", "Post-Ablation Rhythm-Surveillance ECG Patch", "lab_graphite", {"shape": "diagonal", "rhythm": "afib", "wireless": False}, ["post-ablation", "afib-surveillance", "ecg"]),
        ],
    )

    # 24. Continuous Glucose Monitor (CGM) Sensor & AGP Trace (24)
    add_group(
        "continuous_glucose_monitor", "clinical-medical", "Wearables & Digital Health Biomarkers", ["NCIT:C176382", "SNOMEDCT:708538009"],
        [
            ("cgm_dermal_90deg_std", "Continuous Glucose Monitor Subcutaneous 90-Deg Sensor", "slate_blue", {"view": "dermal_cutaway", "angle": 90.0}, ["cgm", "interstitial-glucose", "wearable"]),
            ("cgm_dermal_60deg_ang", "Angled 60-Deg Subcutaneous Enzymatic CGM Filament", "sage_teal", {"view": "dermal_cutaway", "angle": 62.0}, ["cgm-filament", "glucose-oxidase", "diabetes"]),
            ("cgm_dermal_45deg_low", "Shallow 45-Deg Pediatric CGM Interstitial Sensor", "terracotta", {"view": "dermal_cutaway", "angle": 48.0}, ["pediatric-cgm", "subcutaneous-sensor"]),
            ("cgm_dermal_115deg_rev", "Oblique Dual-Analyte Glucose-Ketone CGM Sensor", "dusty_plum", {"view": "dermal_cutaway", "angle": 112.0}, ["glucose-ketone", "dual-cgm", "biosensor"]),
            ("cgm_dermal_75deg_14d", "14-Day Factory-Calibrated Dermal CGM Sensor", "muted_ochre", {"view": "dermal_cutaway", "angle": 76.0}, ["factory-calibrated", "14-day-cgm", "diabetes"]),
            ("cgm_dermal_105deg_aid", "Automated Insulin Delivery Closed-Loop CGM Sensor", "lab_graphite", {"view": "dermal_cutaway", "angle": 104.0}, ["artificial-pancreas", "closed-loop", "cgm"]),
            ("cgm_dermal_82deg_icu", "Inpatient Hospital Telemetry Dermal CGM Sensor", "slate_blue", {"view": "dermal_cutaway", "angle": 82.0}, ["inpatient-cgm", "glycemic-control"]),
            ("cgm_dermal_55deg_gest", "Gestational Diabetes Subcutaneous CGM Sensor", "sage_teal", {"view": "dermal_cutaway", "angle": 55.0}, ["gestational-diabetes", "cgm"]),
            ("cgm_coin_top_standard", "On-Body Circular Wireless CGM Transmitter Disc", "slate_blue", {"view": "coin_top"}, ["cgm-transmitter", "wearable-patch", "wireless-telemetry"]),
            ("cgm_coin_top_compact", "Ultra-Thin Coin-Profile Integrated CGM Patch", "sage_teal", {"view": "coin_top"}, ["ultra-thin-cgm", "adhesive-sensor"]),
            ("cgm_coin_top_otc", "Over-the-Counter Metabolic Wellness CGM Disc", "terracotta", {"view": "coin_top"}, ["metabolic-health", "otc-cgm", "wearable"]),
            ("cgm_coin_top_nfc", "Flash-Glucose NFC-Scan On-Body Sensor Disc", "dusty_plum", {"view": "coin_top"}, ["flash-glucose", "nfc-sensor", "cgm"]),
            ("cgm_coin_top_t1d", "Type-1 Diabetes Real-Time Alert CGM Transmitter", "muted_ochre", {"view": "coin_top"}, ["type-1-diabetes", "hypoglycemia-alert", "cgm"]),
            ("cgm_coin_top_t2d", "Type-2 Diabetes Basal-Titration CGM Sensor", "lab_graphite", {"view": "coin_top"}, ["type-2-diabetes", "titration", "cgm"]),
            ("cgm_coin_top_trial", "Blinded Clinical-Trial CGM Digital Endpoint Patch", "slate_blue", {"view": "coin_top"}, ["blinded-cgm", "digital-endpoint", "rct"]),
            ("cgm_coin_top_sport", "Endurance Glycemic-Telemetry Wearable Sensor", "sage_teal", {"view": "coin_top"}, ["glycemic-telemetry", "wearable-cgm"]),
            ("cgm_agp_tir_optimal", "CGM Sensor & Ambulatory Glucose Profile (TIR >70%)", "slate_blue", {"view": "agp_combo"}, ["agp", "time-in-range", "cgm"]),
            ("cgm_agp_hypo_dip", "CGM Ambulatory Profile with Nocturnal Hypoglycemia", "terracotta", {"view": "agp_combo"}, ["hypoglycemia", "nocturnal-dip", "agp"]),
            ("cgm_agp_postprandial", "CGM Postprandial Excursion & TIR Corridor", "sage_teal", {"view": "agp_combo"}, ["postprandial", "glycemic-variability", "agp"]),
            ("cgm_agp_closed_loop", "Hybrid Closed-Loop Automated TIR Stabilization", "dusty_plum", {"view": "agp_combo"}, ["hybrid-closed-loop", "tir", "cgm"]),
            ("cgm_agp_glp1_trial", "Incretin Clinical Trial CGM TIR Endpoint Trace", "muted_ochre", {"view": "agp_combo"}, ["glp-1-trial", "cgm-endpoint", "agp"]),
            ("cgm_agp_gmi_report", "Glucose Management Indicator (GMI) AGP Trace", "lab_graphite", {"view": "agp_combo"}, ["gmi", "agp-report", "diabetes"]),
            ("cgm_agp_dawn_phenom", "CGM Dawn-Phenomenon Early-Morning Rise Trace", "slate_blue", {"view": "agp_combo"}, ["dawn-phenomenon", "agp", "cgm"]),
            ("cgm_agp_high_cv", "High Glycemic-Variability Coefficient AGP Trace", "terracotta", {"view": "agp_combo"}, ["glycemic-variability", "cv-percent", "cgm"]),
        ],
    )

    # 25. PPG Optical Smartwatch & Dual-Wavelength Sensor (24)
    add_group(
        "ppg_optical_smartwatch", "clinical-medical", "Wearables & Digital Health Biomarkers", ["NCIT:C176382", "NCIT:C168889"],
        [
            ("ppg_watch_sq_pulse", "Clinical Optical Smartwatch with PPG Pulse Wave", "slate_blue", {"view": "front_ppg", "case_shape": "rounded_sq"}, ["smartwatch", "ppg", "digital-health", "wearable"]),
            ("ppg_watch_sq_spo2", "Wrist Pulse-Oximetry SpO2 Optical Smartwatch", "sage_teal", {"view": "front_ppg", "case_shape": "rounded_sq"}, ["spo2", "pulse-oximetry", "smartwatch"]),
            ("ppg_watch_sq_afib", "Irregular-Pulse AFib Notification Smartwatch", "terracotta", {"view": "front_ppg", "case_shape": "rounded_sq"}, ["afib-detection", "ppg", "smartwatch"]),
            ("ppg_watch_sq_hrv", "Resting Heart-Rate & HRV Clinical Smartwatch", "dusty_plum", {"view": "front_ppg", "case_shape": "rounded_sq"}, ["hrv", "resting-heart-rate", "wearable"]),
            ("ppg_watch_round_ppg", "Circular Medical-Grade PPG Telemetry Watch", "muted_ochre", {"view": "front_ppg", "case_shape": "round"}, ["circular-watch", "ppg", "clinical-wearable"]),
            ("ppg_watch_round_bp", "Cuffless Pulse-Transit-Time BP Smartwatch", "slate_blue", {"view": "front_ppg", "case_shape": "round"}, ["cuffless-bp", "ptt", "ppg-watch"]),
            ("ppg_watch_round_apnea", "Nocturnal Sleep-Apnea Desaturation Watch", "sage_teal", {"view": "front_ppg", "case_shape": "round"}, ["sleep-apnea", "odi", "spo2-watch"]),
            ("ppg_watch_round_dct", "Decentralized Clinical Trial Wrist Biometric Watch", "lab_graphite", {"view": "front_ppg", "case_shape": "round"}, ["dct-wearable", "digital-biomarker", "watch"]),
            ("ppg_rear_4led_green", "Underside Quad-LED Green PPG Optical Array", "sage_teal", {"view": "rear_optical", "n_led": 4}, ["optical-array", "green-led", "photodiode"]),
            ("ppg_rear_6led_multi", "Multi-Wavelength 6-LED Green/Red/IR Sensor Array", "terracotta", {"view": "rear_optical", "n_led": 6}, ["multi-wavelength", "red-ir-led", "spo2-sensor"]),
            ("ppg_rear_8led_highres", "High-Density 8-Emitter Clinical PPG Photodiode Ring", "slate_blue", {"view": "rear_optical", "n_led": 8}, ["high-density-ppg", "optical-sensor"]),
            ("ppg_rear_4led_ecg", "Hybrid Rear Optical PPG & Electrode Contact Ring", "dusty_plum", {"view": "rear_optical", "n_led": 4}, ["hybrid-ppg-ecg", "wrist-sensor"]),
            ("ppg_rear_6led_temp", "Optical PPG + Skin-Temperature Thermistor Backplate", "muted_ochre", {"view": "rear_optical", "n_led": 6}, ["skin-temperature", "ppg-array"]),
            ("ppg_rear_4led_eda", "Electrodermal Activity & Optical PPG Sensor Pod", "lab_graphite", {"view": "rear_optical", "n_led": 4}, ["eda", "stress-biomarker", "optical-array"]),
            ("ppg_rear_6led_perfusion", "Peripheral Perfusion-Index Multi-LED Sensor Array", "slate_blue", {"view": "rear_optical", "n_led": 6}, ["perfusion-index", "ppg-sensor"]),
            ("ppg_rear_8led_motion", "Motion-Compensated 8-LED Ambulatory PPG Array", "sage_teal", {"view": "rear_optical", "n_led": 8}, ["motion-artifact", "ppg-array"]),
            ("ppg_side_dermal_artery", "Reflectance PPG Optical Cones Over Radial Artery", "terracotta", {"view": "wrist_side"}, ["reflectance-ppg", "capillary-bed", "optical-physics"]),
            ("ppg_side_dual_spo2", "Dual-Wavelength Red/IR Dermal Absorption Cross-Section", "slate_blue", {"view": "wrist_side"}, ["beer-lambert", "spo2-physics", "ppg"]),
            ("ppg_side_green_capil", "Green-Light Superficial Capillary PPG Penetration", "sage_teal", {"view": "wrist_side"}, ["green-ppg", "dermal-penetration"]),
            ("ppg_side_ir_deep", "Near-Infrared Deep Arteriolar PPG Sensing Profile", "dusty_plum", {"view": "wrist_side"}, ["near-infrared", "arteriolar-ppg"]),
            ("ppg_side_pulse_wave", "Arterial Pulsatile Volume-Change Optical Detection", "muted_ochre", {"view": "wrist_side"}, ["pulse-wave", "photoplethysmography"]),
            ("ppg_side_skin_tone_cal", "Multi-Wavelength Skin-Pigment Calibrated PPG", "lab_graphite", {"view": "wrist_side"}, ["pigment-calibration", "equity-diagnostics", "ppg"]),
            ("ppg_watch_sq_vo2", "Cardiorespiratory VO2-Max Trend Smartwatch", "terracotta", {"view": "front_ppg", "case_shape": "rounded_sq"}, ["vo2-max", "functional-capacity", "wearable"]),
            ("ppg_watch_round_fall", "Geriatric Fall-Detection & Pulse Alert Watch", "dusty_plum", {"view": "front_ppg", "case_shape": "round"}, ["fall-detection", "geriatric-rpm", "watch"]),
        ],
    )

    # 26. Actigraphy Smart Ring & Circadian Sleep Sensor (24)
    add_group(
        "actigraphy_smart_ring", "clinical-medical", "Wearables & Digital Health Biomarkers", ["NCIT:C176382", "NCIT:C168889"],
        [
            ("ring_oblique_ppg_ntc", "Smart Ring Wearable with Inner Optical & Temp Sensors", "slate_blue", {"mode": "ring_sensors"}, ["smart-ring", "wearable", "digital-biomarker"]),
            ("ring_oblique_hrv_night", "Nocturnal HRV & Resting-Pulse Smart Ring Sensor", "sage_teal", {"mode": "ring_sensors"}, ["nocturnal-hrv", "smart-ring", "recovery"]),
            ("ring_oblique_spo2_ring", "Finger-Artery Continuous SpO2 Smart Ring", "terracotta", {"mode": "ring_sensors"}, ["finger-spo2", "smart-ring", "oximetry"]),
            ("ring_oblique_bbt_cycle", "Basal Skin-Temperature Circadian Smart Ring", "dusty_plum", {"mode": "ring_sensors"}, ["basal-temperature", "circadian", "smart-ring"]),
            ("ring_oblique_febrile", "Early Febrile-Illness Onset Detection Smart Ring", "muted_ochre", {"mode": "ring_sensors"}, ["fever-detection", "infectious-surveillance", "ring"]),
            ("ring_oblique_actig_3d", "Triaxial Accelerometer Finger Actigraphy Ring", "lab_graphite", {"mode": "ring_sensors"}, ["actigraphy", "triaxial-accelerometer", "smart-ring"]),
            ("ring_oblique_cardio_age", "Arterial Stiffness Pulse-Wave-Velocity Smart Ring", "slate_blue", {"mode": "ring_sensors"}, ["pwv", "vascular-health", "smart-ring"]),
            ("ring_oblique_dct_cohort", "Clinical-Trial Passive-Compliance Smart Ring", "sage_teal", {"mode": "ring_sensors"}, ["passive-monitoring", "dct", "smart-ring"]),
            ("ring_circadian_24h_std", "24-Hour Polar Circadian Rest-Activity Ring Profile", "slate_blue", {"mode": "circadian_ring"}, ["circadian-rhythm", "actigraphy", "polar-plot"]),
            ("ring_circadian_shiftwork", "Shift-Work Circadian Misalignment Polar Ring", "terracotta", {"mode": "circadian_ring"}, ["circadian-misalignment", "shift-work", "actigraphy"]),
            ("ring_circadian_elderly", "Frailty & Sedentary-Bout 24-Hour Activity Ring", "sage_teal", {"mode": "circadian_ring"}, ["frailty", "sedentary-time", "actigraphy"]),
            ("ring_circadian_adhd_act", "Pediatric Diurnal Motor-Activity Polar Ring", "dusty_plum", {"mode": "circadian_ring"}, ["motor-activity", "circadian", "actigraphy"]),
            ("ring_circadian_chemo_fat", "Oncology Chemotherapy-Related Fatigue Activity Ring", "muted_ochre", {"mode": "circadian_ring"}, ["cancer-fatigue", "digital-endpoint", "actigraphy"]),
            ("ring_circadian_hf_walk", "Heart-Failure Functional Step-Count Activity Ring", "lab_graphite", {"mode": "circadian_ring"}, ["heart-failure", "physical-activity", "actigraphy"]),
            ("ring_circadian_cosinor", "Cosinor Mesor-Amplitude Circadian Actigraphy Ring", "slate_blue", {"mode": "circadian_ring"}, ["cosinor", "acrophase", "chronobiology"]),
            ("ring_circadian_copd_exac", "COPD Daily Activity Decline Early-Warning Ring", "terracotta", {"mode": "circadian_ring"}, ["copd-exacerbation", "rpm", "actigraphy"]),
            ("ring_sleep_hypno_normal", "Smart Ring Nocturnal Sleep-Stage Hypnogram", "slate_blue", {"mode": "sleep_hypnogram"}, ["hypnogram", "sleep-staging", "rem-deep"]),
            ("ring_sleep_hypno_insom", "Insomnia Sleep-Onset Latency & Fragmentation Trace", "terracotta", {"mode": "sleep_hypnogram"}, ["insomnia", "waso", "sleep-biomarker"]),
            ("ring_sleep_hypno_rem", "REM-Sleep Behavior & Architecture Smart Ring", "dusty_plum", {"mode": "sleep_hypnogram"}, ["rem-sleep", "neurology", "hypnogram"]),
            ("ring_sleep_hypno_sloww", "Slow-Wave Deep-Sleep Recovery Hypnogram Ring", "sage_teal", {"mode": "sleep_hypnogram"}, ["slow-wave-sleep", "n3-sleep", "hypnogram"]),
            ("ring_sleep_hypno_apnea", "Obstructive Sleep-Apnea Arousal Hypnogram", "muted_ochre", {"mode": "sleep_hypnogram"}, ["osa", "sleep-arousal", "hypnogram"]),
            ("ring_sleep_hypno_cns_rx", "CNS Drug Trial Sleep-Architecture Endpoint Ring", "lab_graphite", {"mode": "sleep_hypnogram"}, ["cns-trial", "polysomnography-surrogate", "ring"]),
            ("ring_sleep_hypno_depress", "Major Depression REM-Latency Digital Hypnogram", "slate_blue", {"mode": "sleep_hypnogram"}, ["psychiatry-biomarker", "rem-latency", "hypnogram"]),
            ("ring_sleep_hypno_circad", "Delayed Sleep-Phase Chronotype Ring Hypnogram", "sage_teal", {"mode": "sleep_hypnogram"}, ["chronotype", "sleep-phase", "smart-ring"]),
        ],
    )

    # 27. Digital Biomarker Multi-Channel Telemetry Streams (24)
    add_group(
        "digital_biomarker_telemetry", "signaling-arrows", "Wearables & Digital Health Biomarkers", ["NCIT:C168889", "EDAM:topic_3303"],
        [
            ("telem_cardiopulm_3ch", "Three-Channel Cardiopulmonary ECG/PPG/Resp Telemetry", "slate_blue", {"n_ch": 3, "kind": "cardiopulm", "alert_box": True}, ["telemetry", "ecg-ppg-resp", "remote-patient-monitoring"]),
            ("telem_cardiopulm_4ch", "Four-Channel ICU Multi-Parameter Vital Telemetry", "terracotta", {"n_ch": 4, "kind": "cardiopulm", "alert_box": True}, ["icu-monitor", "vital-signs", "telemetry"]),
            ("telem_cardiopulm_2ch", "Dual-Channel Synchronized ECG & PPG Pulse-Transit", "sage_teal", {"n_ch": 2, "kind": "cardiopulm", "alert_box": False}, ["pulse-transit-time", "ecg-ppg", "telemetry"]),
            ("telem_gait_neuro_3ch", "Parkinson's Gait Cadence, Tremor & Sway Telemetry", "dusty_plum", {"n_ch": 3, "kind": "gait_neuro", "alert_box": True}, ["parkinsons", "gait-biomarker", "tremor"]),
            ("telem_gait_neuro_4ch", "Four-Channel Neuromuscular Stride & Freezing Stream", "muted_ochre", {"n_ch": 4, "kind": "gait_neuro", "alert_box": True}, ["stride-velocity", "sv95c", "neuro-digital-biomarker"]),
            ("telem_gait_neuro_2ch", "Dual-Channel Hand-Tremor Frequency & Amplitude Stream", "lab_graphite", {"n_ch": 2, "kind": "gait_neuro", "alert_box": True}, ["essential-tremor", "accelerometry", "telemetry"]),
            ("telem_sleep_spo2_3ch", "Nocturnal SpO2, Pulse & Effort Apnea Telemetry", "slate_blue", {"n_ch": 3, "kind": "sleep_spo2", "alert_box": True}, ["sleep-telemetry", "spo2-desaturation", "rpm"]),
            ("telem_sleep_spo2_4ch", "Four-Channel Home Sleep-Test Multi-Signal Stream", "sage_teal", {"n_ch": 4, "kind": "sleep_spo2", "alert_box": False}, ["home-sleep-test", "digital-biomarker"]),
            ("telem_cardiopulm_noalert", "Baseline Ambulatory 3-Channel Vital Stream", "muted_ochre", {"n_ch": 3, "kind": "cardiopulm", "alert_box": False}, ["ambulatory-vitals", "baseline-telemetry"]),
            ("telem_arrhythmia_flag", "Automated AI Arrhythmia Event-Detection Window", "terracotta", {"n_ch": 3, "kind": "cardiopulm", "alert_box": True}, ["arrhythmia-detection", "clinical-ai", "telemetry"]),
            ("telem_sepsis_deterior", "Early Clinical-Deterioration Vital-Sign Stream", "dusty_plum", {"n_ch": 4, "kind": "cardiopulm", "alert_box": True}, ["early-warning-score", "sepsis-rpm", "telemetry"]),
            ("telem_cough_acoustic", "Passive Acoustic Cough & Respiratory Rate Stream", "slate_blue", {"n_ch": 3, "kind": "sleep_spo2", "alert_box": True}, ["acoustic-biomarker", "cough-monitoring", "respiratory"]),
            ("telem_dmd_sv95c_stride", "Duchenne 95th-Centile Stride Velocity Telemetry", "sage_teal", {"n_ch": 3, "kind": "gait_neuro", "alert_box": False}, ["sv95c", "ema-qualified-endpoint", "gait"]),
            ("telem_ms_walking_test", "Multiple-Sclerosis 2-Minute Walk Telemetry Stream", "terracotta", {"n_ch": 2, "kind": "gait_neuro", "alert_box": False}, ["multiple-sclerosis", "gait-telemetry"]),
            ("telem_epilepsy_seizure", "Wearable Tonic-Clonic Seizure Detection Stream", "dusty_plum", {"n_ch": 3, "kind": "gait_neuro", "alert_box": True}, ["seizure-detection", "epilepsy-wearable", "telemetry"]),
            ("telem_hf_decompensat", "Heart-Failure Thoracic-Impedance & Pulse Telemetry", "muted_ochre", {"n_ch": 4, "kind": "sleep_spo2", "alert_box": True}, ["heart-failure-rpm", "fluid-overload", "telemetry"]),
            ("telem_postop_ward_rpm", "Post-Operative General-Ward Continuous Vital Stream", "lab_graphite", {"n_ch": 3, "kind": "cardiopulm", "alert_box": True}, ["post-op-monitoring", "ward-telemetry"]),
            ("telem_speech_prosody", "Neurocognitive Vocal Prosody & Pause Telemetry", "slate_blue", {"n_ch": 2, "kind": "sleep_spo2", "alert_box": False}, ["vocal-biomarker", "cognition", "digital-health"]),
            ("telem_fetal_ctg_dual", "Fetal Heart-Rate & Uterine-Contraction Telemetry", "sage_teal", {"n_ch": 2, "kind": "cardiopulm", "alert_box": True}, ["cardiotocography", "maternal-fetal", "telemetry"]),
            ("telem_neonatal_nicu_4", "Wireless NICU Neonatal Vital-Sign Telemetry", "terracotta", {"n_ch": 4, "kind": "cardiopulm", "alert_box": False}, ["nicu", "neonatal-telemetry", "wireless"]),
            ("telem_chemo_home_rpm", "Home Oncology Febrile-Neutropenia RPM Stream", "dusty_plum", {"n_ch": 3, "kind": "sleep_spo2", "alert_box": True}, ["oncology-rpm", "neutropenic-fever", "telemetry"]),
            ("telem_copd_spiro_home", "Home Spirometry & Oximetry Dual Telemetry", "muted_ochre", {"n_ch": 2, "kind": "sleep_spo2", "alert_box": True}, ["home-spirometry", "copd", "rpm"]),
            ("telem_pain_eda_hrv", "Autonomic EDA & HRV Pain-Response Telemetry", "lab_graphite", {"n_ch": 3, "kind": "gait_neuro", "alert_box": True}, ["autonomic-telemetry", "eda-hrv"]),
            ("telem_dct_cloud_sync", "Decentralized Trial Multi-Modal Digital Stream", "slate_blue", {"n_ch": 4, "kind": "gait_neuro", "alert_box": False}, ["dct", "multimodal-biomarker", "telemetry"]),
        ],
    )

    # 28. MRI Superconducting Bore Scanner & RF Coil Modalities (24)
    add_group(
        "mri_scanner", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C16809", "OBI:0002985"],
        [
            ("mri_3t_front_bore_std", "3-Tesla Superconducting MRI Bore Scanner", "slate_blue", {"style": "front_bore", "bore_r": 17.0}, ["mri", "3-tesla", "superconducting", "radiology"]),
            ("mri_7t_ultrahigh_field", "7-Tesla Ultra-High-Field Narrow-Bore MRI", "dusty_plum", {"style": "front_bore", "bore_r": 14.5}, ["7-tesla", "uhf-mri", "neuroimaging"]),
            ("mri_wide_bore_70cm", "70-cm Wide-Bore Claustrophobia-Friendly MRI", "sage_teal", {"style": "front_bore", "bore_r": 19.5}, ["wide-bore-mri", "patient-comfort", "mri"]),
            ("mri_15t_clinical_std", "1.5-Tesla Clinical Whole-Body MRI Gantry", "muted_ochre", {"style": "front_bore", "bore_r": 16.5}, ["1.5-tesla", "clinical-mri", "radiology"]),
            ("mri_cardiac_cmr_bore", "Cardiac Magnetic Resonance (CMR) Gated Bore", "terracotta", {"style": "front_bore", "bore_r": 17.5}, ["cardiac-mri", "cmr", "ecg-gated"]),
            ("mri_fetal_mri_wide", "Wide-Bore Fetal & Pediatric MRI Scanner", "lab_graphite", {"style": "front_bore", "bore_r": 18.8}, ["fetal-mri", "pediatric-imaging", "mri"]),
            ("mri_oblique_sliding_bed", "MRI Superconducting Gantry with Motorized Couch", "slate_blue", {"style": "oblique_couch", "bore_r": 17.0}, ["mri-couch", "laser-alignment", "radiology"]),
            ("mri_fmri_bold_scanner", "Functional MRI (fMRI) Task-Activation Scanner", "sage_teal", {"style": "oblique_couch", "bore_r": 17.0}, ["fmri", "bold-imaging", "neuroscience"]),
            ("mri_dti_tractography", "Diffusion Tensor Imaging (DTI) MRI Scanner", "dusty_plum", {"style": "oblique_couch", "bore_r": 16.0}, ["dti", "diffusion-mri", "tractography"]),
            ("mri_pet_mr_hybrid_bed", "Simultaneous Hybrid PET-MRI Clinical Scanner", "terracotta", {"style": "oblique_couch", "bore_r": 16.5}, ["pet-mri", "hybrid-imaging", "oncology"]),
            ("mri_linac_guided_bore", "MRI-Guided Radiotherapy (MR-LINAC) Bore System", "muted_ochre", {"style": "oblique_couch", "bore_r": 17.5}, ["mr-linac", "adaptive-radiotherapy", "mri"]),
            ("mri_lowfield_portable", "Portable Ultra-Low-Field Bedside Brain MRI", "lab_graphite", {"style": "oblique_couch", "bore_r": 15.0}, ["low-field-mri", "bedside-mri", "icu"]),
            ("mri_open_c_magnet", "Open C-Arm Permanent-Magnet MRI Scanner", "slate_blue", {"style": "open_mri", "bore_r": 17.0}, ["open-mri", "interventional-mri", "radiology"]),
            ("mri_open_interventional", "Interventional Biopsy-Guided Open MRI System", "terracotta", {"style": "open_mri", "bore_r": 17.0}, ["interventional-mri", "mr-guided-biopsy"]),
            ("mri_open_upright_spine", "Weight-Bearing Upright Open-Pole Spine MRI", "sage_teal", {"style": "open_mri", "bore_r": 17.0}, ["upright-mri", "spine-imaging", "open-mri"]),
            ("mri_open_bariatric", "High-Access Open-Gantry Clinical MRI", "dusty_plum", {"style": "open_mri", "bore_r": 17.0}, ["open-gantry", "clinical-mri"]),
            ("mri_open_msk_extrem", "Dedicated Extremity & Joint Open MRI Magnet", "muted_ochre", {"style": "open_mri", "bore_r": 17.0}, ["msk-mri", "extremity-mri", "orthopedics"]),
            ("mri_open_pediatric", "Child-Friendly Open-Gap Pediatric MRI", "lab_graphite", {"style": "open_mri", "bore_r": 17.0}, ["pediatric-mri", "open-mri"]),
            ("mri_rf_birdcage_head", "32-Channel Birdcage Brain MRI RF Head Coil", "slate_blue", {"style": "rf_coil", "bore_r": 17.0}, ["rf-coil", "head-coil", "birdcage-coil"]),
            ("mri_rf_knee_phased", "Dedicated Phased-Array Knee MRI RF Coil", "sage_teal", {"style": "rf_coil", "bore_r": 17.0}, ["knee-coil", "phased-array", "msk-mri"]),
            ("mri_rf_64ch_neuro", "64-Channel High-SNR Neurovascular RF Coil", "dusty_plum", {"style": "rf_coil", "bore_r": 17.0}, ["64-channel-coil", "neuroimaging", "rf-coil"]),
            ("mri_rf_mrs_spectrosc", "Magnetic Resonance Spectroscopy (MRS) RF Coil", "terracotta", {"style": "rf_coil", "bore_r": 17.0}, ["mrs", "metabolite-imaging", "rf-coil"]),
            ("mri_rf_hyperpol_c13", "Hyperpolarized 13C Metabolic MRI Dual-Tune Coil", "muted_ochre", {"style": "rf_coil", "bore_r": 17.0}, ["hyperpolarized-mri", "carbon-13", "rf-coil"]),
            ("mri_rf_breast_biopsy", "Prone Breast MRI Phased-Array Screening Coil", "lab_graphite", {"style": "rf_coil", "bore_r": 17.0}, ["breast-mri", "rf-coil", "screening"]),
        ],
    )

    # 29. CT & Hybrid PET-CT Dual-Ring Annihilation Gantry (24)
    add_group(
        "ct_pet_scanner", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C17204", "NCIT:C17007"],
        [
            ("pet_coincidence_511kev", "PET Scintillation Ring with 511 keV Coincidence LOR", "slate_blue", {"mode": "pet_coincidence", "n_lor": 2}, ["pet-scan", "511-kev", "coincidence-detection"]),
            ("pet_fdg_oncology_ring", "FDG-PET Oncologic Metabolic Annihilation Ring", "terracotta", {"mode": "pet_coincidence", "n_lor": 3}, ["fdg-pet", "oncology-imaging", "annihilation"]),
            ("pet_psma_prostate_ring", "PSMA-PET Targeted Radiotracer Coincidence Ring", "sage_teal", {"mode": "pet_coincidence", "n_lor": 2}, ["psma-pet", "theranostics", "nuclear-medicine"]),
            ("pet_amyloid_brain_ring", "Amyloid/Tau Neuro-PET Detector Ring", "dusty_plum", {"mode": "pet_coincidence", "n_lor": 3}, ["amyloid-pet", "alzheimers", "neuro-pet"]),
            ("pet_tof_high_res_ring", "Time-of-Flight (TOF) Digital SiPM PET Ring", "muted_ochre", {"mode": "pet_coincidence", "n_lor": 2}, ["tof-pet", "sipm", "molecular-imaging"]),
            ("pet_total_body_ring", "Total-Body Ultra-Sensitive PET Coincidence Ring", "lab_graphite", {"mode": "pet_coincidence", "n_lor": 3}, ["total-body-pet", "low-dose-pet"]),
            ("ct_helical_fan_beam", "Multislice Helical CT Rotating Fan-Beam Gantry", "slate_blue", {"mode": "ct_fan", "tube_deg": 0.0}, ["ct-scan", "helical-ct", "fan-beam"]),
            ("ct_photon_counting", "Photon-Counting Detector (PCD) Ultra-High-Res CT", "sage_teal", {"mode": "ct_fan", "tube_deg": 28.0}, ["photon-counting-ct", "spectral-ct", "radiology"]),
            ("ct_dual_energy_spectral", "Dual-Energy Spectral CT Material-Decomposition Ring", "terracotta", {"mode": "ct_fan", "tube_deg": -32.0}, ["dual-energy-ct", "spectral-imaging"]),
            ("ct_coronary_cta_gated", "ECG-Gated Coronary CT Angiography (CCTA) Gantry", "dusty_plum", {"mode": "ct_fan", "tube_deg": 45.0}, ["ccta", "coronary-angiography", "cardiac-ct"]),
            ("ct_lowdose_lung_scr", "Low-Dose Chest CT Lung-Cancer Screening Gantry", "muted_ochre", {"mode": "ct_fan", "tube_deg": -18.0}, ["ldct", "lung-screening", "ct-scan"]),
            ("ct_stroke_perfusion", "Acute Stroke CT-Perfusion Rapid Acquisition Ring", "lab_graphite", {"mode": "ct_fan", "tube_deg": 60.0}, ["ct-perfusion", "stroke-imaging", "emergency"]),
            ("petct_hybrid_tandem", "Hybrid Tandem Dual-Ring PET-CT Scanner & Couch", "slate_blue", {"mode": "dual_ring_petct"}, ["pet-ct", "hybrid-scanner", "staging"]),
            ("petct_staging_oncology", "Whole-Body Oncology Staging PET-CT System", "terracotta", {"mode": "dual_ring_petct"}, ["cancer-staging", "pet-ct", "nuclear-medicine"]),
            ("petct_rt_simulation", "Radiation-Oncology PET-CT Simulation Scanner", "sage_teal", {"mode": "dual_ring_petct"}, ["rt-sim", "pet-ct", "treatment-planning"]),
            ("petct_cardiac_viability", "Cardiac Myocardial Viability & Perfusion PET-CT", "dusty_plum", {"mode": "dual_ring_petct"}, ["cardiac-pet-ct", "myocardial-perfusion"]),
            ("petct_infection_fup", "Fever-of-Unknown-Origin Inflammatory PET-CT", "muted_ochre", {"mode": "dual_ring_petct"}, ["inflammation-imaging", "pet-ct"]),
            ("petct_dotatate_net", "DOTATATE Somatostatin-Receptor NET PET-CT", "lab_graphite", {"mode": "dual_ring_petct"}, ["dotatate", "neuroendocrine", "pet-ct"]),
            ("spect_dual_head_gamma", "Dual-Head Rotating Gamma Camera SPECT System", "slate_blue", {"mode": "spect", "angle": 25.0}, ["spect", "gamma-camera", "nuclear-medicine"]),
            ("spect_cardiac_mpi", "Cardiac Myocardial Perfusion SPECT Camera", "terracotta", {"mode": "spect", "angle": 55.0}, ["cardiac-spect", "mpi", "nuclear-cardiology"]),
            ("spect_datscan_neuro", "Dopamine-Transporter Neuro-SPECT Gamma Camera", "sage_teal", {"mode": "spect", "angle": -20.0}, ["neuro-spect", "parkinsons-imaging"]),
            ("spect_bone_scintig", "Quantitative Bone-Scintigraphy SPECT-CT Camera", "dusty_plum", {"mode": "spect", "angle": 80.0}, ["bone-scan", "spect-ct", "oncology"]),
            ("spect_lu177_dosimetry", "Lutetium-177 Radioligand Dosimetry SPECT System", "muted_ochre", {"mode": "spect", "angle": 12.0}, ["dosimetry", "theranostics", "spect"]),
            ("spect_pulmonary_vq", "Ventilation-Perfusion (V/Q) Lung SPECT Camera", "lab_graphite", {"mode": "spect", "angle": -45.0}, ["vq-scan", "pulmonary-embolism", "spect"]),
        ],
    )

    # 30. Ultrasound Transducer & Doppler Acoustic Sector (24)
    add_group(
        "ultrasound_transducer", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C17230", "NCIT:C168889"],
        [
            ("us_curvilinear_abdom", "Curvilinear Convex Abdominal Ultrasound Probe", "slate_blue", {"probe": "curvilinear", "n_arcs": 4}, ["ultrasound", "curvilinear", "abdominal", "sonography"]),
            ("us_curvilinear_obgyn", "Obstetric Fetal Biometry Curvilinear Ultrasound", "sage_teal", {"probe": "curvilinear", "n_arcs": 5}, ["obstetric-ultrasound", "fetal-imaging", "pocus"]),
            ("us_curvilinear_liver", "Hepatic Steatosis & Elastography Curvilinear Probe", "terracotta", {"probe": "curvilinear", "n_arcs": 4}, ["liver-ultrasound", "elastography", "masld"]),
            ("us_curvilinear_renal", "Renal Hydronephrosis Assessment Convex Probe", "dusty_plum", {"probe": "curvilinear", "n_arcs": 3}, ["renal-ultrasound", "nephrology", "pocus"]),
            ("us_curvilinear_fast", "Trauma eFAST Bedside Emergency Ultrasound Probe", "muted_ochre", {"probe": "curvilinear", "n_arcs": 4}, ["efast", "trauma-pocus", "emergency"]),
            ("us_curvilinear_ceus", "Contrast-Enhanced Microbubble Ultrasound (CEUS)", "lab_graphite", {"probe": "curvilinear", "n_arcs": 5}, ["ceus", "microbubbles", "ultrasound"]),
            ("us_linear_vascular", "High-Frequency Linear Vascular Ultrasound Probe", "slate_blue", {"probe": "linear", "n_arcs": 4}, ["linear-probe", "vascular-ultrasound", "dvt"]),
            ("us_linear_carotid_imt", "Carotid Intima-Media Thickness Linear Probe", "terracotta", {"probe": "linear", "n_arcs": 3}, ["carotid-ultrasound", "atherosclerosis", "linear"]),
            ("us_linear_line_guide", "Ultrasound-Guided Central Venous Access Probe", "sage_teal", {"probe": "linear", "n_arcs": 4}, ["vascular-access", "ultrasound-guided", "icu"]),
            ("us_linear_thyroid_nod", "Thyroid Nodule High-Resolution Linear Probe", "dusty_plum", {"probe": "linear", "n_arcs": 4}, ["thyroid-ultrasound", "tirads", "linear"]),
            ("us_linear_msk_tendon", "Musculoskeletal Tendon & Joint Linear Probe", "muted_ochre", {"probe": "linear", "n_arcs": 3}, ["msk-ultrasound", "rheumatology", "linear"]),
            ("us_linear_breast_dx", "Targeted Diagnostic Breast Linear Ultrasound", "lab_graphite", {"probe": "linear", "n_arcs": 4}, ["breast-ultrasound", "birads", "linear"]),
            ("us_phased_echo_tte", "Phased-Array Transthoracic Echocardiogram Probe", "slate_blue", {"probe": "phased", "n_arcs": 4}, ["echocardiography", "tte", "phased-array"]),
            ("us_phased_cardiac_ef", "Bedside Cardiac Ejection-Fraction Phased Probe", "terracotta", {"probe": "phased", "n_arcs": 5}, ["lvef", "cardiac-pocus", "phased-array"]),
            ("us_phased_lung_blines", "Pulmonary B-Line Interstitial Ultrasound Sector", "sage_teal", {"probe": "phased", "n_arcs": 4}, ["lung-ultrasound", "b-lines", "pocus"]),
            ("us_phased_tcd_brain", "Transcranial Doppler Cerebral-Flow Phased Probe", "dusty_plum", {"probe": "phased", "n_arcs": 3}, ["transcranial-doppler", "neuro-icu", "phased-array"]),
            ("us_phased_pericardial", "Pericardial Effusion Emergency Phased-Array Probe", "muted_ochre", {"probe": "phased", "n_arcs": 4}, ["pericardial-effusion", "cardiac-pocus"]),
            ("us_phased_4d_valve", "3D/4D Structural Heart Valve Phased-Array Probe", "lab_graphite", {"probe": "phased", "n_arcs": 5}, ["structural-heart", "valve-echo", "phased-array"]),
            ("us_doppler_color_flow", "Color-Doppler Bidirectional Blood-Flow Sector", "terracotta", {"probe": "doppler", "n_arcs": 4}, ["color-doppler", "hemodynamics", "ultrasound"]),
            ("us_doppler_spectral_v", "Pulsed-Wave Spectral Doppler Flow Transducer", "slate_blue", {"probe": "doppler", "n_arcs": 3}, ["spectral-doppler", "vascular-flow"]),
            ("us_doppler_umbilical", "Fetal Umbilical-Artery Doppler Resistance Probe", "sage_teal", {"probe": "doppler", "n_arcs": 4}, ["fetal-doppler", "maternal-fetal", "ultrasound"]),
            ("us_doppler_renal_art", "Renal-Artery Stenosis Color-Doppler Transducer", "dusty_plum", {"probe": "doppler", "n_arcs": 5}, ["renal-doppler", "hypertension", "ultrasound"]),
            ("us_doppler_portal_vein", "Hepatic Portal-Vein Flow Color-Doppler Probe", "muted_ochre", {"probe": "doppler", "n_arcs": 4}, ["portal-hypertension", "doppler-ultrasound"]),
            ("us_doppler_handheld", "Handheld Wireless Smartphone POCUS Doppler Probe", "lab_graphite", {"probe": "doppler", "n_arcs": 3}, ["handheld-pocus", "wireless-ultrasound", "doppler"]),
        ],
    )

    # 31. Digital Mammography, 3D Tomosynthesis, C-Arm Fluoroscopy & DEXA (24)
    add_group(
        "mammography_carm_xray", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C16818", "NCIT:C16588"],
        [
            ("mammo_digital_2d_ffdm", "Full-Field Digital Mammography (FFDM) Unit", "slate_blue", {"modality": "mammography", "tomo": False}, ["mammography", "ffdm", "breast-screening"]),
            ("mammo_3d_tomosynthesis", "3D Digital Breast Tomosynthesis (DBT) Sweep Unit", "dusty_plum", {"modality": "mammography", "tomo": True}, ["tomosynthesis", "dbt", "3d-mammography"]),
            ("mammo_contrast_cem", "Contrast-Enhanced Spectral Mammography (CEM)", "terracotta", {"modality": "mammography", "tomo": True}, ["contrast-mammography", "cem", "oncology"]),
            ("mammo_stereotactic_bx", "Stereotactic Vacuum-Assisted Breast Biopsy Unit", "sage_teal", {"modality": "mammography", "tomo": True}, ["stereotactic-biopsy", "mammography"]),
            ("mammo_low_dose_screen", "Low-Dose Population Breast Screening Mammograph", "muted_ochre", {"modality": "mammography", "tomo": False}, ["cancer-screening", "low-dose-xray", "mammography"]),
            ("mammo_dense_breast_ai", "AI-Assisted Dense-Breast Tomosynthesis System", "lab_graphite", {"modality": "mammography", "tomo": True}, ["dense-breast", "ai-mammography", "dbt"]),
            ("mammo_mlo_angled_arm", "Mediolateral-Oblique (MLO) Mammography Gantry", "slate_blue", {"modality": "mammography", "tomo": False}, ["mlo-view", "mammography", "radiology"]),
            ("mammo_specimen_rad", "Intraoperative Surgical-Margin Specimen Mammograph", "sage_teal", {"modality": "mammography", "tomo": False}, ["specimen-radiography", "breast-surgery"]),
            ("carm_surgical_fluoro", "Mobile Surgical C-Arm Fluoroscopy X-Ray System", "slate_blue", {"modality": "carm"}, ["c-arm", "fluoroscopy", "intraoperative-imaging"]),
            ("carm_cath_lab_angio", "Interventional Cardiology Cath-Lab Angiography Arm", "terracotta", {"modality": "carm"}, ["cath-lab", "coronary-angiography", "c-arm"]),
            ("carm_neuro_dsa_biplane", "Neurovascular Digital Subtraction Angiography Arm", "dusty_plum", {"modality": "carm"}, ["dsa", "neuro-intervention", "thrombectomy"]),
            ("carm_ortho_trauma_fix", "Orthopedic Trauma Fracture-Fixation C-Arm Unit", "sage_teal", {"modality": "carm"}, ["orthopedic-fluoroscopy", "c-arm", "surgery"]),
            ("carm_tavr_hybrid_or", "Hybrid-OR Structural Heart TAVR Fluoroscopy Arm", "muted_ochre", {"modality": "carm"}, ["hybrid-or", "tavr", "fluoroscopy"]),
            ("carm_spine_pedicle_3d", "3D Cone-Beam Spine Navigation C-Arm Unit", "lab_graphite", {"modality": "carm"}, ["cone-beam-ct", "spine-surgery", "c-arm"]),
            ("carm_ir_embolization", "Interventional Radiology TACE Embolization C-Arm", "terracotta", {"modality": "carm"}, ["interventional-radiology", "embolization", "c-arm"]),
            ("carm_ercp_biliary", "Endoscopic ERCP Biliary Fluoroscopy C-Arm", "slate_blue", {"modality": "carm"}, ["ercp", "biliary-fluoroscopy", "c-arm"]),
            ("dexa_bone_density_std", "DEXA Dual-Energy Bone Densitometry Scanner", "slate_blue", {"modality": "dexa"}, ["dexa", "bmd", "osteoporosis", "t-score"]),
            ("dexa_body_composition", "Whole-Body DEXA Lean-and-Visceral Composition Scan", "sage_teal", {"modality": "dexa"}, ["body-composition", "sarcopenia", "dexa"]),
            ("dexa_hip_spine_fract", "Femoral-Neck & Lumbar-Spine Fracture Risk DEXA", "terracotta", {"modality": "dexa"}, ["fracture-risk", "osteoporosis", "dexa"]),
            ("dexa_metabolic_trial", "Obesity Clinical-Trial Lean-Mass Preservation DEXA", "dusty_plum", {"modality": "dexa"}, ["obesity-trial", "lean-mass", "dexa"]),
            ("dexa_pediatric_growth", "Pediatric Skeletal-Maturation DEXA Densitometer", "muted_ochre", {"modality": "dexa"}, ["pediatric-dexa", "bone-health"]),
            ("dexa_tbs_trabecular", "Trabecular Bone Score (TBS) Microarchitecture DEXA", "lab_graphite", {"modality": "dexa"}, ["trabecular-bone-score", "dexa", "endocrinology"]),
            ("dexa_vfa_vertebral", "Vertebral Fracture Assessment (VFA) Lateral DEXA", "slate_blue", {"modality": "dexa"}, ["vfa", "vertebral-fracture", "dexa"]),
            ("dexa_oncology_adt_bone", "Androgen-Deprivation Bone-Loss Monitoring DEXA", "sage_teal", {"modality": "dexa"}, ["bone-loss", "oncology-survivorship", "dexa"]),
        ],
    )

    # 32. Medical Linear Accelerator (LINAC), IMRT/VMAT MLC & Proton Bragg Peak (24)
    add_group(
        "radiation_linac", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C15313", "NCIT:C168889"],
        [
            ("linac_vmat_gantry_std", "Medical Linear Accelerator (LINAC) VMAT Gantry", "slate_blue", {"mode": "linac_gantry", "vmat": True}, ["linac", "vmat", "radiation-oncology", "radiotherapy"]),
            ("linac_sbrt_stereotactic", "SBRT Stereotactic Body Radiotherapy LINAC", "terracotta", {"mode": "linac_gantry", "vmat": True}, ["sbrt", "sabr", "hypofractionation", "linac"]),
            ("linac_igrt_cbct_couch", "Image-Guided Radiotherapy (IGRT) 6-DOF LINAC", "sage_teal", {"mode": "linac_gantry", "vmat": True}, ["igrt", "6-dof-couch", "linac"]),
            ("linac_3d_conformal_rt", "3D Conformal External-Beam Photon LINAC", "dusty_plum", {"mode": "linac_gantry", "vmat": False}, ["3d-crt", "external-beam", "linac"]),
            ("linac_flash_ultrahigh", "FLASH Ultra-High-Dose-Rate Radiotherapy LINAC", "muted_ochre", {"mode": "linac_gantry", "vmat": False}, ["flash-rt", "ultra-high-dose-rate", "linac"]),
            ("linac_srs_intracranial", "Stereotactic Radiosurgery (SRS) Cranial LINAC", "lab_graphite", {"mode": "linac_gantry", "vmat": True}, ["srs", "radiosurgery", "brain-metastasis"]),
            ("linac_dibh_breast_rt", "Deep-Inspiration Breath-Hold Cardiac-Sparing LINAC", "slate_blue", {"mode": "linac_gantry", "vmat": True}, ["dibh", "breast-radiotherapy", "linac"]),
            ("linac_biology_guided", "PET-Guided Biology-Adaptive Radiotherapy LINAC", "terracotta", {"mode": "linac_gantry", "vmat": True}, ["bgrt", "adaptive-radiotherapy", "linac"]),
            ("linac_mlc_imrt_aperture", "IMRT Multi-Leaf Collimator (MLC) Conformal Aperture", "slate_blue", {"mode": "mlc_leaves"}, ["mlc", "imrt", "beam-shaping", "radiotherapy"]),
            ("linac_mlc_hd_microleaf", "High-Definition Micro-MLC Radiosurgery Collimator", "sage_teal", {"mode": "mlc_leaves"}, ["micro-mlc", "srs", "collimator"]),
            ("linac_mlc_sliding_win", "Dynamic Sliding-Window Intensity-Modulated MLC", "terracotta", {"mode": "mlc_leaves"}, ["sliding-window", "imrt", "mlc"]),
            ("linac_mlc_step_shoot", "Step-and-Shoot Multi-Segment IMRT Leaf Bank", "dusty_plum", {"mode": "mlc_leaves"}, ["step-and-shoot", "imrt", "mlc"]),
            ("linac_mlc_oar_sparing", "Organ-at-Risk Concave-Sparing MLC Leaf Pattern", "muted_ochre", {"mode": "mlc_leaves"}, ["oar-sparing", "concave-dose", "mlc"]),
            ("linac_mlc_adaptive_plan", "Online Adaptive Daily-Reoptimized MLC Field", "lab_graphite", {"mode": "mlc_leaves"}, ["online-adaptive", "mlc", "radiotherapy"]),
            ("linac_mlc_prostate_sib", "Simultaneous Integrated Boost (SIB) MLC Aperture", "slate_blue", {"mode": "mlc_leaves"}, ["sib", "prostate-rt", "mlc"]),
            ("linac_mlc_spine_cord", "Spinal-Cord-Avoidance SBRT MLC Leaf Aperture", "terracotta", {"mode": "mlc_leaves"}, ["spine-sbrt", "cord-sparing", "mlc"]),
            ("proton_bragg_peak_mono", "Proton Pencil-Beam Monoenergetic Bragg Peak Curve", "sage_teal", {"mode": "proton_bragg", "sobp": False}, ["proton-therapy", "bragg-peak", "depth-dose"]),
            ("proton_sobp_spread_out", "Spread-Out Bragg Peak (SOBP) Conformal Proton Dose", "slate_blue", {"mode": "proton_bragg", "sobp": True}, ["sobp", "proton-therapy", "zero-exit-dose"]),
            ("proton_impt_pediatric", "Pediatric Brain-Sparing IMPT Proton Depth Curve", "dusty_plum", {"mode": "proton_bragg", "sobp": True}, ["pediatric-proton", "impt", "bragg-peak"]),
            ("proton_carbon_ion_rbe", "Heavy Carbon-Ion High-LET Bragg Peak Curve", "terracotta", {"mode": "proton_bragg", "sobp": False}, ["carbon-ion", "hadron-therapy", "bragg-peak"]),
            ("proton_ocular_melanoma", "Shallow Ocular Proton-Beam Bragg Peak Profile", "muted_ochre", {"mode": "proton_bragg", "sobp": True}, ["ocular-proton", "bragg-peak", "radiotherapy"]),
            ("proton_skull_base_chd", "Skull-Base Chordoma Proton SOBP Depth Curve", "lab_graphite", {"mode": "proton_bragg", "sobp": True}, ["skull-base", "proton-sobp", "radiotherapy"]),
            ("proton_flash_bragg", "FLASH Proton Transmission Bragg-Peak Curve", "slate_blue", {"mode": "proton_bragg", "sobp": False}, ["proton-flash", "bragg-peak"]),
            ("proton_range_verify", "In-Vivo Proton Bragg-Peak Range-Verification Curve", "sage_teal", {"mode": "proton_bragg", "sobp": False}, ["range-verification", "prompt-gamma", "proton"]),
        ],
    )

    # 33. Cross-Sectional Diagnostic Imaging Slices (24)
    add_group(
        "clinical_imaging_slice", "clinical-medical", "Clinical Imaging & Radiation Modalities", ["NCIT:C16809", "NCIT:C17204"],
        [
            ("slice_brain_mri_glioma", "Axial Brain MRI Slice with Focal Lesion & ROI", "slate_blue", {"organ": "brain_axial"}, ["brain-mri", "axial-slice", "roi-caliper", "radiology"]),
            ("slice_brain_mri_stroke", "Diffusion-Weighted Acute Ischemic Stroke MRI Slice", "terracotta", {"organ": "brain_axial"}, ["dwi-mri", "ischemic-stroke", "neuroimaging"]),
            ("slice_brain_mri_ms_plq", "FLAIR White-Matter Demyelinating Lesion Brain Slice", "dusty_plum", {"organ": "brain_axial"}, ["flair-mri", "multiple-sclerosis", "brain-slice"]),
            ("slice_brain_mri_rano", "RANO Bidirectional Glioblastoma Measurement Slice", "sage_teal", {"organ": "brain_axial"}, ["rano", "glioblastoma", "tumor-caliper"]),
            ("slice_brain_pet_metab", "Neuro-PET Metabolic Deficit Axial Brain Slice", "muted_ochre", {"organ": "brain_axial"}, ["brain-pet", "suv", "neuroimaging"]),
            ("slice_brain_ct_hemorrh", "Non-Contrast Head CT Intracranial Hemorrhage Slice", "lab_graphite", {"organ": "brain_axial"}, ["head-ct", "hemorrhage", "emergency-radiology"]),
            ("slice_chest_ct_nodule", "Axial Chest CT Slice with Pulmonary Nodule ROI", "slate_blue", {"organ": "chest_ct"}, ["chest-ct", "lung-nodule", "lung-rads"]),
            ("slice_chest_ct_recist", "RECIST Target Lung-Lesion Measurement CT Slice", "terracotta", {"organ": "chest_ct"}, ["recist-measurement", "chest-ct", "oncology"]),
            ("slice_chest_ct_ild_hrct", "High-Resolution Chest CT Interstitial Lung Slice", "sage_teal", {"organ": "chest_ct"}, ["hrct", "ild", "pulmonary-imaging"]),
            ("slice_chest_ct_pe_angio", "CT Pulmonary Angiogram Thorax Cross-Section", "dusty_plum", {"organ": "chest_ct"}, ["ctpa", "pulmonary-embolism", "chest-ct"]),
            ("slice_chest_petct_suv", "Thoracic PET-CT Hypermetabolic Nodule Slice", "muted_ochre", {"organ": "chest_ct"}, ["pet-ct", "suv-max", "lung-cancer"]),
            ("slice_chest_ct_ai_cad", "AI Computer-Aided Detection Lung Nodule CT Slice", "lab_graphite", {"organ": "chest_ct"}, ["cad-ai", "lung-nodule", "chest-ct"]),
            ("slice_cardiac_cmr_lge", "Short-Axis Cardiac MRI with LGE Myocardial Scar", "terracotta", {"organ": "cardiac_cmr"}, ["cardiac-mri", "lge", "myocardial-scar"]),
            ("slice_cardiac_cmr_t1map", "Cardiac MRI Native T1/ECV Myocardial Mapping Slice", "slate_blue", {"organ": "cardiac_cmr"}, ["t1-mapping", "cmr", "cardiomyopathy"]),
            ("slice_cardiac_cmr_hcm", "Hypertrophic Cardiomyopathy Short-Axis CMR Slice", "dusty_plum", {"organ": "cardiac_cmr"}, ["hcm", "lv-hypertrophy", "cardiac-mri"]),
            ("slice_cardiac_cmr_myoc", "Acute Myocarditis Subepicardial LGE CMR Slice", "sage_teal", {"organ": "cardiac_cmr"}, ["myocarditis", "cmr", "cardiology"]),
            ("slice_cardiac_cmr_perf", "Stress Myocardial Perfusion Defect CMR Slice", "muted_ochre", {"organ": "cardiac_cmr"}, ["stress-cmr", "ischemia", "cardiac-imaging"]),
            ("slice_cardiac_cmr_cine", "Cine Left-Ventricular Ejection-Fraction CMR Slice", "lab_graphite", {"organ": "cardiac_cmr"}, ["cine-cmr", "lvef", "cardiac-mri"]),
            ("slice_liver_mri_pdff", "MRI-PDFF Hepatic Fat-Fraction Quantification Slice", "sage_teal", {"organ": "liver_slice"}, ["mri-pdff", "masld", "liver-imaging"]),
            ("slice_liver_mre_stiff", "MR Elastography (MRE) Liver Fibrosis ROI Slice", "slate_blue", {"organ": "liver_slice"}, ["mr-elastography", "liver-fibrosis", "mash"]),
            ("slice_liver_ct_hcc", "Arterial-Phase HCC LI-RADS Lesion Liver CT Slice", "terracotta", {"organ": "liver_slice"}, ["li-rads", "hcc", "liver-ct"]),
            ("slice_liver_mri_metast", "Hepatobiliary-Phase Liver Metastasis MRI Slice", "dusty_plum", {"organ": "liver_slice"}, ["liver-metastasis", "eovist-mri", "oncology"]),
            ("slice_liver_pet_fdg", "Abdominal PET-CT Hepatic Metabolic ROI Slice", "muted_ochre", {"organ": "liver_slice"}, ["hepatic-pet", "suv", "abdominal-imaging"]),
            ("slice_liver_ablation", "Post-Ablation Thermal-Margin Liver CT Slice", "lab_graphite", {"organ": "liver_slice"}, ["rfa-ablation", "interventional-oncology", "liver-ct"]),
        ],
    )

    # 34. Surgical Endoscopy, Laparoscopy & Biopsy Tip (24)
    add_group(
        "surgical_endoscopy", "clinical-medical", "Surgical, Interventional & Drug Delivery", ["NCIT:C16546", "NCIT:C16779"],
        [
            ("endo_flexible_gastro", "Flexible Video Gastroscope with Articulating Tip", "slate_blue", {"kind": "flexible", "bend": 0}, ["endoscopy", "gastroscope", "gi-procedure"]),
            ("endo_flexible_colono", "Flexible Colonoscope Screening Endoscopy System", "sage_teal", {"kind": "flexible", "bend": 1}, ["colonoscopy", "colorectal-screening", "endoscope"]),
            ("endo_flexible_broncho", "Flexible Fiberoptic Bronchoscope Airway Scope", "terracotta", {"kind": "flexible", "bend": 2}, ["bronchoscopy", "pulmonology", "airway"]),
            ("endo_flexible_eus_echo", "Endoscopic Ultrasound (EUS) Distal Probe Scope", "dusty_plum", {"kind": "flexible", "bend": 0}, ["eus", "endoscopic-ultrasound", "gi"]),
            ("endo_flexible_ercp_duo", "Side-Viewing Duodenoscope for Biliary ERCP", "muted_ochre", {"kind": "flexible", "bend": 1}, ["ercp", "duodenoscope", "biliary"]),
            ("endo_flexible_cysto", "Flexible Urologic Cystoscope with LED Cone", "lab_graphite", {"kind": "flexible", "bend": 2}, ["cystoscopy", "urology", "endoscope"]),
            ("endo_flexible_ebus_tbna", "Endobronchial Ultrasound (EBUS) Mediastinal Scope", "slate_blue", {"kind": "flexible", "bend": 1}, ["ebus", "lung-staging", "bronchoscopy"]),
            ("endo_flexible_nbi_opt", "Narrow-Band Imaging (NBI) Mucosal Endoscope", "sage_teal", {"kind": "flexible", "bend": 2}, ["nbi", "optical-biopsy", "endoscopy"]),
            ("endo_laparoscope_30deg", "30-Degree Rigid Surgical Laparoscope & Trocar", "slate_blue", {"kind": "laparoscope"}, ["laparoscopy", "minimally-invasive", "trocar"]),
            ("endo_laparoscope_0deg", "0-Degree High-Definition Optical Laparoscope", "sage_teal", {"kind": "laparoscope"}, ["laparoscope", "general-surgery", "mis"]),
            ("endo_arthroscope_knee", "Orthopedic Joint Arthroscope & Light Cone", "terracotta", {"kind": "laparoscope"}, ["arthroscopy", "orthopedic-surgery", "scope"]),
            ("endo_thoracoscope_vats", "VATS Video-Assisted Thoracoscopic Surgery Scope", "dusty_plum", {"kind": "laparoscope"}, ["vats", "thoracoscopy", "thoracic-surgery"]),
            ("endo_hysteroscope_gyn", "Operative Rigid Gynecologic Hysteroscope", "muted_ochre", {"kind": "laparoscope"}, ["hysteroscopy", "gynecologic-surgery"]),
            ("endo_icg_fluorescence", "Near-Infrared ICG Fluorescence Laparoscope", "lab_graphite", {"kind": "laparoscope"}, ["icg-fluorescence", "sentinel-node", "laparoscopy"]),
            ("endo_sinuscope_ent", "Endoscopic Sinus Surgery (FESS) Rigid Scope", "slate_blue", {"kind": "laparoscope"}, ["fess", "ent-endoscopy", "rigid-scope"]),
            ("endo_neuroendoscope", "Intraventricular Cranial Neuroendoscope & Sheath", "sage_teal", {"kind": "laparoscope"}, ["neuroendoscopy", "neurosurgery"]),
            ("endo_biopsy_forceps_tip", "Distal Endoscope Tip with Biopsy Forceps & Polyp", "terracotta", {"kind": "biopsy_tip"}, ["endoscopic-biopsy", "polypectomy", "forceps"]),
            ("endo_cold_snare_polyp", "Cold-Snare Endoscopic Polypectomy Distal View", "slate_blue", {"kind": "biopsy_tip"}, ["cold-snare", "polypectomy", "colonoscopy"]),
            ("endo_esd_submucosal", "Endoscopic Submucosal Dissection (ESD) Tip View", "sage_teal", {"kind": "biopsy_tip"}, ["esd", "emr", "interventional-gi"]),
            ("endo_hemostatic_clip", "Endoscopic Hemostatic Clip Deployment Distal Tip", "dusty_plum", {"kind": "biopsy_tip"}, ["hemoclip", "gi-bleeding", "endoscopy"]),
            ("endo_ai_polyp_detect", "AI-Assisted Real-Time Polyp Detection Scope Tip", "muted_ochre", {"kind": "biopsy_tip"}, ["cade", "ai-colonoscopy", "polyp"]),
            ("endo_bronchial_cryobx", "Transbronchial Cryobiopsy Distal Endoscope Tip", "lab_graphite", {"kind": "biopsy_tip"}, ["cryobiopsy", "ild-diagnosis", "bronchoscopy"]),
            ("endo_biliary_stone_ext", "Endoscopic Biliary Basket Extraction Distal Tip", "slate_blue", {"kind": "biopsy_tip"}, ["biliary-extraction", "ercp", "endoscopy"]),
            ("endo_gastric_mucosal_bx", "Gastric Mucosal Surveillance Biopsy Forceps Tip", "terracotta", {"kind": "biopsy_tip"}, ["mucosal-biopsy", "gastroscopy", "pathology"]),
        ],
    )

    # 35. Robotic Surgery Multi-Joint Articulated Arm & Trocar (24)
    add_group(
        "robotic_surgery_arm", "clinical-medical", "Surgical, Interventional & Drug Delivery", ["NCIT:C94607", "NCIT:C17173"],
        [
            ("robot_dual_wrist_forceps", "Dual-Arm Robotic Surgery System with RCM Trocars", "slate_blue", {"dual": True, "effector": "forceps"}, ["robotic-surgery", "rcm-trocar", "minimally-invasive"]),
            ("robot_dual_cautery_hook", "Dual-Arm Robotic Monopolar Cautery Dissection", "terracotta", {"dual": True, "effector": "cautery"}, ["robotic-cautery", "electrosurgery", "mis"]),
            ("robot_single_arm_forceps", "Articulated Multi-Joint Surgical Robotic Arm", "sage_teal", {"dual": False, "effector": "forceps"}, ["robotic-arm", "articulated-wrist", "surgery"]),
            ("robot_single_arm_cautery", "Single-Arm Robotic Precision Cautery Manipulator", "dusty_plum", {"dual": False, "effector": "cautery"}, ["robotic-manipulator", "trocar", "surgery"]),
            ("robot_prostatectomy_dual", "Robotic-Assisted Radical Prostatectomy Dual Arms", "muted_ochre", {"dual": True, "effector": "forceps"}, ["prostatectomy", "urologic-robotics", "surgery"]),
            ("robot_colorectal_resect", "Robotic Total Mesorectal Excision Dual Arms", "lab_graphite", {"dual": True, "effector": "cautery"}, ["colorectal-robotics", "tme", "surgery"]),
            ("robot_thoracic_lobectomy", "Robotic Thoracic Lobectomy Multi-Joint Arms", "slate_blue", {"dual": True, "effector": "forceps"}, ["thoracic-robotics", "lobectomy", "mis"]),
            ("robot_cardiac_mitral_rep", "Robotic Mitral-Valve Repair Micro-Forceps Arms", "terracotta", {"dual": True, "effector": "forceps"}, ["cardiac-robotics", "mitral-repair", "surgery"]),
            ("robot_gynecologic_hyst", "Robotic Gynecologic Pelvic Dissection Dual Arms", "sage_teal", {"dual": True, "effector": "cautery"}, ["gynecologic-robotics", "pelvic-surgery"]),
            ("robot_nephrectomy_part", "Robotic Partial Nephrectomy Renal-Sparing Arms", "dusty_plum", {"dual": True, "effector": "forceps"}, ["partial-nephrectomy", "urology-robotics"]),
            ("robot_single_port_sp", "Single-Port Articulated Robotic Cannula Arm", "muted_ochre", {"dual": False, "effector": "forceps"}, ["single-port-robotics", "trocar", "mis"]),
            ("robot_ortho_knee_tka", "Orthopedic Robotic-Assisted Joint Arthroplasty Arm", "lab_graphite", {"dual": False, "effector": "cautery"}, ["orthopedic-robotics", "arthroplasty", "surgery"]),
            ("robot_spine_pedicle_arm", "Stereotactic Spine Pedicle-Screw Robotic Arm", "slate_blue", {"dual": False, "effector": "forceps"}, ["spine-robotics", "navigation", "orthopedics"]),
            ("robot_neuro_stereotact", "Cranial Stereotactic SEEG Neurosurgery Robot Arm", "sage_teal", {"dual": False, "effector": "forceps"}, ["neuro-robotics", "seeg", "stereotactic"]),
            ("robot_bronchoscopy_nav", "Robotic-Assisted Peripheral Bronchoscopy Arm", "terracotta", {"dual": False, "effector": "cautery"}, ["robotic-bronchoscopy", "lung-biopsy"]),
            ("robot_transoral_tors", "Transoral Robotic Surgery (TORS) Articulated Arms", "dusty_plum", {"dual": True, "effector": "cautery"}, ["tors", "head-and-neck", "robotic-surgery"]),
            ("robot_microsurgery_lymph", "Supermicrosurgery Lymphatic Anastomosis Robot", "muted_ochre", {"dual": True, "effector": "forceps"}, ["microsurgery-robot", "tremor-filtration"]),
            ("robot_endovascular_cath", "Robotic Endovascular Catheter Navigation Arm", "lab_graphite", {"dual": False, "effector": "cautery"}, ["endovascular-robotics", "pci", "interventional"]),
            ("robot_hernia_repair_dual", "Robotic Ventral/Inguinal Hernia Suturing Arms", "slate_blue", {"dual": True, "effector": "forceps"}, ["hernia-repair", "robotic-suturing"]),
            ("robot_bariatric_sleeve", "Robotic Bariatric Metabolic Surgery Dual Arms", "sage_teal", {"dual": True, "effector": "cautery"}, ["bariatric-robotics", "general-surgery"]),
            ("robot_hpb_whipple_dual", "Robotic Hepatopancreatobiliary Dissection Arms", "terracotta", {"dual": True, "effector": "forceps"}, ["hpb-robotics", "pancreatic-surgery"]),
            ("robot_ophthalmic_retina", "Ophthalmic Subretinal Precision Micro-Robot Arm", "dusty_plum", {"dual": False, "effector": "forceps"}, ["ophthalmic-robotics", "retinal-surgery"]),
            ("robot_tele_surgery_rcm", "Low-Latency Remote Telesurgery Robotic Arm", "muted_ochre", {"dual": False, "effector": "cautery"}, ["telesurgery", "remote-robotics", "rcm"]),
            ("robot_autonomous_suture", "Vision-Guided Autonomous Soft-Tissue Suture Arm", "lab_graphite", {"dual": True, "effector": "forceps"}, ["autonomous-surgery", "surgical-ai", "robotics"]),
        ],
    )

    # 36. IV Infusion Pump, Syringe Driver & Drip System (24)
    add_group(
        "iv_infusion_pump", "clinical-medical", "Surgical, Interventional & Drug Delivery", ["NCIT:C49987", "NCIT:C15388"],
        [
            ("iv_volumetric_bag_std", "Smart Volumetric IV Infusion Pump & Drip Bag", "slate_blue", {"mode": "volumetric_bag"}, ["iv-infusion", "infusion-pump", "drip-bag"]),
            ("iv_chemo_closed_system", "Oncology Chemotherapy Closed-System IV Infusion", "terracotta", {"mode": "volumetric_bag"}, ["chemotherapy", "cstd", "iv-infusion"]),
            ("iv_mab_biologic_infuse", "Monoclonal Antibody Outpatient IV Infusion Pump", "sage_teal", {"mode": "volumetric_bag"}, ["biologic-infusion", "iv-pump", "oncology"]),
            ("iv_antibiotic_piggyback", "IV Antibiotic Secondary Piggyback Infusion Set", "dusty_plum", {"mode": "volumetric_bag"}, ["iv-antibiotic", "infusion-therapy", "hospital"]),
            ("iv_tpn_parenteral_nutr", "Total Parenteral Nutrition (TPN) Volumetric Pump", "muted_ochre", {"mode": "volumetric_bag"}, ["tpn", "parenteral-nutrition", "iv-pump"]),
            ("iv_crystalloid_resusc", "Emergency Fluid-Resuscitation High-Flow IV Pump", "lab_graphite", {"mode": "volumetric_bag"}, ["fluid-resuscitation", "emergency-iv", "pump"]),
            ("iv_immunoglobulin_ivig", "Intravenous Immunoglobulin (IVIG) Titrated Pump", "slate_blue", {"mode": "volumetric_bag"}, ["ivig", "immunology", "iv-infusion"]),
            ("iv_blood_product_warm", "Blood-Product Controlled-Rate IV Infusion Setup", "terracotta", {"mode": "volumetric_bag"}, ["transfusion", "iv-pump", "hematology"]),
            ("iv_syringe_driver_icu", "Programmable ICU Vasopressor Syringe Driver Pump", "slate_blue", {"mode": "syringe_driver"}, ["syringe-pump", "vasopressor", "icu"]),
            ("iv_syringe_pca_analges", "Patient-Controlled Analgesia (PCA) Syringe Pump", "sage_teal", {"mode": "syringe_driver"}, ["pca-pump", "analgesia", "pain-management"]),
            ("iv_syringe_tiva_anesth", "Target-Controlled TIVA Anesthesia Syringe Driver", "terracotta", {"mode": "syringe_driver"}, ["tiva", "anesthesia", "tci-pump"]),
            ("iv_syringe_nicu_micro", "NICU Micro-Rate Neonatal Syringe Infusion Pump", "dusty_plum", {"mode": "syringe_driver"}, ["nicu", "micro-infusion", "syringe-pump"]),
            ("iv_syringe_insulin_icu", "Inpatient IV Regular-Insulin Titration Syringe Pump", "muted_ochre", {"mode": "syringe_driver"}, ["iv-insulin", "dka", "syringe-driver"]),
            ("iv_syringe_heparin_drip", "Anticoagulation Heparin Protocol Syringe Driver", "lab_graphite", {"mode": "syringe_driver"}, ["heparin-infusion", "anticoagulation", "pump"]),
            ("iv_syringe_epidural_pce", "Epidural Analgesia Locked Syringe Driver Pump", "slate_blue", {"mode": "syringe_driver"}, ["epidural", "pcea", "syringe-pump"]),
            ("iv_syringe_pk_infusion", "Phase I Constant-Rate PK Infusion Syringe Driver", "sage_teal", {"mode": "syringe_driver"}, ["clinical-pharmacology", "constant-infusion", "pump"]),
            ("iv_dual_tower_icu_stack", "Dual-Channel Stacked ICU Smart Infusion Tower", "slate_blue", {"mode": "dual_tower"}, ["multi-channel-pump", "icu-tower", "smart-pump"]),
            ("iv_dual_tower_oncology", "Dual-Channel Chemo & Premedication Infusion Tower", "terracotta", {"mode": "dual_tower"}, ["oncology-infusion", "dual-channel", "iv"]),
            ("iv_dual_tower_dose_err", "DERS Dose-Error-Reduction Interoperable IV Tower", "sage_teal", {"mode": "dual_tower"}, ["ders", "ehr-interoperability", "medication-safety"]),
            ("iv_dual_tower_sepsis", "Sepsis Bundle Fluid & Norepinephrine Dual Tower", "dusty_plum", {"mode": "dual_tower"}, ["sepsis-bundle", "critical-care", "iv-tower"]),
            ("iv_dual_tower_cardiac", "Cardiac ICU Inotrope & Antiarrhythmic Dual Pump", "muted_ochre", {"mode": "dual_tower"}, ["ccu", "inotrope", "dual-infusion"]),
            ("iv_dual_tower_home_inf", "Home-Infusion Dual-Channel Ambulatory IV System", "lab_graphite", {"mode": "dual_tower"}, ["home-infusion", "outpatient-iv", "pump"]),
            ("iv_dual_tower_cart_pre", "Lymphodepletion & Cytokine-Support IV Tower", "slate_blue", {"mode": "dual_tower"}, ["cell-therapy-support", "iv-tower"]),
            ("iv_dual_tower_sedation", "ICU Mechanically-Ventilated Sedation Dual Pump", "sage_teal", {"mode": "dual_tower"}, ["icu-sedation", "multi-channel-iv"]),
        ],
    )

    # 37. Subcutaneous Autoinjector Pen & Transdermal Microneedle Patch (24)
    add_group(
        "autoinjector_microneedle", "clinical-medical", "Surgical, Interventional & Drug Delivery", ["NCIT:C176382", "NCIT:C15388"],
        [
            ("inj_autoinjector_sc_std", "Spring-Loaded Subcutaneous Biologic Autoinjector Pen", "slate_blue", {"device": "autoinjector"}, ["autoinjector", "subcutaneous", "biologic-delivery"]),
            ("inj_autoinjector_glp1", "Once-Weekly Incretin Metabolic Autoinjector Pen", "sage_teal", {"device": "autoinjector"}, ["incretin-pen", "metabolic-delivery", "autoinjector"]),
            ("inj_autoinjector_epi", "Emergency Anaphylaxis Intramuscular Autoinjector", "terracotta", {"device": "autoinjector"}, ["anaphylaxis", "emergency-autoinjector"]),
            ("inj_autoinjector_mab", "High-Viscosity Monoclonal Antibody Autoinjector", "dusty_plum", {"device": "autoinjector"}, ["high-viscosity-mab", "self-injection", "pen"]),
            ("inj_autoinjector_immuno", "Autoimmune Home-Care Subcutaneous Pen Injector", "muted_ochre", {"device": "autoinjector"}, ["autoimmune", "home-injection", "autoinjector"]),
            ("inj_autoinjector_migran", "CGRP Migraine Prophylaxis Autoinjector Pen", "lab_graphite", {"device": "autoinjector"}, ["cgrp", "migraine-pen", "subcutaneous"]),
            ("inj_autoinjector_pcsk9", "Lipid-Lowering PCSK9 Subcutaneous Autoinjector", "slate_blue", {"device": "autoinjector"}, ["pcsk9", "cardiovascular-biologic", "pen"]),
            ("inj_autoinjector_smart", "Wireless Connected Adherence-Tracking Autoinjector", "sage_teal", {"device": "autoinjector"}, ["smart-autoinjector", "adherence", "digital-health"]),
            ("inj_microneedle_5array", "Transdermal Dissolving Microneedle Patch (5-Needle)", "slate_blue", {"device": "microneedle", "n_needles": 5}, ["microneedle-patch", "transdermal", "intradermal"]),
            ("inj_microneedle_7dense", "High-Density 7-Tip Vaccine Microneedle Array Patch", "sage_teal", {"device": "microneedle", "n_needles": 7}, ["vaccine-patch", "microneedle-array", "cold-chain-free"]),
            ("inj_microneedle_4hollow", "Hollow-Bore Intradermal Micro-Infusion Needle Array", "terracotta", {"device": "microneedle", "n_needles": 4}, ["hollow-microneedle", "intradermal-delivery"]),
            ("inj_microneedle_6hydro", "Hydrogel-Swelling Biosensing Microneedle Patch", "dusty_plum", {"device": "microneedle", "n_needles": 6}, ["hydrogel-microneedle", "isf-sampling", "transdermal"]),
            ("inj_microneedle_3deep", "Deep-Dermis Sustained-Release Microneedle Patch", "muted_ochre", {"device": "microneedle", "n_needles": 3}, ["sustained-release", "microneedle", "dermis"]),
            ("inj_microneedle_5mrna", "Thermostable mRNA-LNP Dissolving Microneedle Patch", "lab_graphite", {"device": "microneedle", "n_needles": 5}, ["mrna-patch", "dissolving-microneedle", "vaccine"]),
            ("inj_microneedle_6insul", "Glucose-Responsive Smart Insulin Microneedle Patch", "slate_blue", {"device": "microneedle", "n_needles": 6}, ["smart-insulin-patch", "microneedle", "diabetes"]),
            ("inj_microneedle_4local", "Local-Anesthetic Pain-Free Transdermal Microneedles", "sage_teal", {"device": "microneedle", "n_needles": 4}, ["transdermal-analgesia", "microneedle-patch"]),
            ("inj_onbody_bolus_mab", "Wearable On-Body High-Volume Subcutaneous Injector", "slate_blue", {"device": "onbody_bolus"}, ["on-body-injector", "large-volume-sc", "biologic"]),
            ("inj_onbody_pegfilgrast", "Oncology Timed-Delay On-Body Subcutaneous Bolus Pod", "terracotta", {"device": "onbody_bolus"}, ["oncology-support", "timed-bolus", "wearable-injector"]),
            ("inj_onbody_insulin_pod", "Tubeless Patch Insulin-Delivery On-Body Pod", "sage_teal", {"device": "onbody_bolus"}, ["tubeless-pump", "insulin-pod", "diabetes"]),
            ("inj_onbody_sc_immuno", "Subcutaneous Immunoglobulin On-Body Infuser Pod", "dusty_plum", {"device": "onbody_bolus"}, ["scig", "on-body-infuser", "immunology"]),
            ("inj_onbody_hyaluronid", "Hyaluronidase-Facilitated Rapid SC On-Body Pod", "muted_ochre", {"device": "onbody_bolus"}, ["subcutaneous-oncology", "hyaluronidase", "obi"]),
            ("inj_onbody_parkinsons", "Continuous Subcutaneous Apomorphine/Levodopa Pod", "lab_graphite", {"device": "onbody_bolus"}, ["parkinsons-pump", "continuous-sc", "wearable"]),
            ("inj_onbody_cardiac_diur", "Outpatient Heart-Failure Subcutaneous Diuretic Pod", "slate_blue", {"device": "onbody_bolus"}, ["heart-failure", "outpatient-sc", "on-body-injector"]),
            ("inj_onbody_connected", "Wireless Telemetry Connected On-Body Injector Pod", "terracotta", {"device": "onbody_bolus"}, ["connected-obi", "adherence", "drug-delivery"]),
        ],
    )

    # 38. Dry-Powder Inhaler (DPI), Metered-Dose Inhaler (pMDI) & Nebulizer (24)
    add_group(
        "inhaler_nebulizer", "clinical-medical", "Surgical, Interventional & Drug Delivery", ["NCIT:C16736", "NCIT:C49987"],
        [
            ("inh_pmdi_aerosol_std", "Pressurized Metered-Dose Inhaler (pMDI) with Plume", "slate_blue", {"kind": "pmdi", "spacer": False}, ["pmdi", "inhaler", "pulmonary-delivery", "asthma"]),
            ("inh_pmdi_spacer_vhc", "pMDI Inhaler with Valved Holding-Chamber Spacer", "sage_teal", {"kind": "pmdi", "spacer": True}, ["spacer", "valved-holding-chamber", "pmdi"]),
            ("inh_pmdi_rescue_saba", "Short-Acting Bronchodilator Rescue pMDI Inhaler", "terracotta", {"kind": "pmdi", "spacer": False}, ["bronchodilator", "rescue-inhaler", "copd"]),
            ("inh_pmdi_triple_ics", "Triple-Therapy ICS/LABA/LAMA Metered-Dose Inhaler", "dusty_plum", {"kind": "pmdi", "spacer": False}, ["triple-therapy", "copd", "pmdi"]),
            ("inh_pmdi_pediatric_spc", "Pediatric Valved-Spacer Metered-Dose Inhaler", "muted_ochre", {"kind": "pmdi", "spacer": True}, ["pediatric-asthma", "spacer", "inhaler"]),
            ("inh_pmdi_smart_sensor", "Smart Adherence-Tracking Connected pMDI Inhaler", "lab_graphite", {"kind": "pmdi", "spacer": False}, ["smart-inhaler", "adherence-telemetry", "digital-health"]),
            ("inh_pmdi_low_gwp_prop", "Next-Generation Low-GWP Propellant pMDI Inhaler", "slate_blue", {"kind": "pmdi", "spacer": False}, ["low-gwp", "green-inhaler", "pmdi"]),
            ("inh_pmdi_biologic_spc", "Inhaled Biologic Holding-Chamber Aerosol pMDI", "sage_teal", {"kind": "pmdi", "spacer": True}, ["inhaled-biologic", "spacer", "aerosol"]),
            ("inh_dpi_disc_blister", "Multi-Dose Circular Blister Dry-Powder Inhaler (DPI)", "slate_blue", {"kind": "disc_dpi"}, ["dry-powder-inhaler", "dpi", "blister-strip"]),
            ("inh_dpi_breath_actuat", "Breath-Actuated Micronized Dry-Powder Inhaler", "sage_teal", {"kind": "disc_dpi"}, ["breath-actuated", "dpi", "asthma-copd"]),
            ("inh_dpi_antibiotic_cf", "Cystic-Fibrosis Inhaled Dry-Powder Antibiotic DPI", "terracotta", {"kind": "disc_dpi"}, ["cystic-fibrosis", "inhaled-antibiotic", "dpi"]),
            ("inh_dpi_insulin_rapid", "Rapid-Acting Inhaled Dry-Powder Insulin Inhaler", "dusty_plum", {"kind": "disc_dpi"}, ["inhaled-insulin", "dpi", "pulmonary-pk"]),
            ("inh_dpi_vaccine_mucos", "Mucosal Dry-Powder Vaccine Pulmonary Inhaler", "muted_ochre", {"kind": "disc_dpi"}, ["mucosal-vaccine", "dry-powder", "inhaler"]),
            ("inh_dpi_dose_counter", "Integrated Dose-Counter Maintenance DPI Disc", "lab_graphite", {"kind": "disc_dpi"}, ["dose-counter", "maintenance-dpi", "pulmonology"]),
            ("inh_dpi_pah_prostacyc", "Pulmonary Arterial Hypertension Dry-Powder DPI", "slate_blue", {"kind": "disc_dpi"}, ["pah", "inhaled-prostacyclin", "dpi"]),
            ("inh_dpi_sirna_pulm", "Inhaled Lipid-Powder RNA Therapeutic DPI", "sage_teal", {"kind": "disc_dpi"}, ["inhaled-rna", "pulmonary-delivery", "dpi"]),
            ("inh_neb_vibrating_mesh", "Portable Vibrating-Mesh Aerosol Nebulizer", "slate_blue", {"kind": "nebulizer"}, ["mesh-nebulizer", "aerosol-mist", "pulmonology"]),
            ("inh_neb_icu_vent_in", "In-Line Ventilator Vibrating-Mesh Nebulizer Cup", "terracotta", {"kind": "nebulizer"}, ["ventilator-nebulizer", "icu-aerosol"]),
            ("inh_neb_pediatric_mist", "Silent Pediatric Vibrating-Mesh Mist Nebulizer", "sage_teal", {"kind": "nebulizer"}, ["pediatric-nebulizer", "fine-mist"]),
            ("inh_neb_hypertonic_cf", "Hypertonic-Saline & Mucolytic Mesh Nebulizer", "dusty_plum", {"kind": "nebulizer"}, ["mucolytic", "cystic-fibrosis", "nebulizer"]),
            ("inh_neb_phage_therapy", "Inhaled Bacteriophage Aerosol Mesh Nebulizer", "muted_ochre", {"kind": "nebulizer"}, ["phage-therapy", "inhaled-biologic", "nebulizer"]),
            ("inh_neb_mab_antiviral", "Inhaled Antiviral Monoclonal Antibody Nebulizer", "lab_graphite", {"kind": "nebulizer"}, ["inhaled-mab", "respiratory-antiviral", "nebulizer"]),
            ("inh_neb_adaptive_breath", "Breath-Synchronized Adaptive Aerosol Nebulizer", "slate_blue", {"kind": "nebulizer"}, ["adaptive-aerosol", "smart-nebulizer"]),
            ("inh_neb_lipo_antibiot", "Liposomal Inhaled Antibiotic Mesh Nebulizer", "terracotta", {"kind": "nebulizer"}, ["liposomal-aerosol", "ntm-lung", "nebulizer"]),
        ],
    )

    # 39. Electronic Health Record (EHR) Cohort Stratification (23)
    add_group(
        "ehr_cohort_stratification", "clinical-medical", "EHR, Federated Learning, Biobank & Regulatory", ["NCIT:C142529", "EDAM:topic_3303"],
        [
            ("ehr_funnel_4tier_rwe", "EHR Real-World Evidence 4-Tier Cohort Funnel", "slate_blue", {"mode": "funnel", "tiers": 4}, ["ehr", "cohort-stratification", "rwe", "phenotyping"]),
            ("ehr_funnel_3tier_icd", "ICD/SNOMED Computable Phenotype Cohort Funnel", "sage_teal", {"mode": "funnel", "tiers": 3}, ["computable-phenotype", "icd-10", "ehr-cohort"]),
            ("ehr_funnel_emulation", "Target-Trial Emulation Eligibility Cohort Funnel", "terracotta", {"mode": "funnel", "tiers": 4}, ["target-trial-emulation", "causal-rwe", "ehr"]),
            ("ehr_funnel_external_ctl", "Synthetic External Control-Arm EHR Funnel", "dusty_plum", {"mode": "funnel", "tiers": 4}, ["external-control-arm", "synthetic-control", "rwe"]),
            ("ehr_funnel_rare_finder", "Rare-Disease Undiagnosed Patient-Finder Funnel", "muted_ochre", {"mode": "funnel", "tiers": 4}, ["patient-finding", "rare-disease", "ehr"]),
            ("ehr_funnel_trial_match", "AI Clinical-Trial Eligibility Screening Funnel", "lab_graphite", {"mode": "funnel", "tiers": 3}, ["trial-matching", "eligibility", "ehr"]),
            ("ehr_funnel_nlp_notes", "Clinical-NLP Unstructured Pathology Cohort Funnel", "slate_blue", {"mode": "funnel", "tiers": 4}, ["clinical-nlp", "pathology-extraction", "ehr"]),
            ("ehr_funnel_genomic_link", "Clinico-Genomic Linked Biobank Cohort Funnel", "sage_teal", {"mode": "funnel", "tiers": 4}, ["clinico-genomic", "ehr-biobank", "precision-medicine"]),
            ("ehr_timeline_index_date", "Longitudinal EHR Cohort Timeline with Index Date", "slate_blue", {"mode": "timeline"}, ["longitudinal-ehr", "index-date", "washout-window"]),
            ("ehr_timeline_new_user", "Active-Comparator New-User Pharmacoepi Timeline", "sage_teal", {"mode": "timeline"}, ["new-user-design", "pharmacoepidemiology", "ehr"]),
            ("ehr_timeline_fhir_res", "HL7 FHIR Longitudinal Patient-Record Tracks", "terracotta", {"mode": "timeline"}, ["fhir", "interoperability", "ehr-timeline"]),
            ("ehr_timeline_omop_cdm", "OMOP Common-Data-Model Longitudinal Episodes", "dusty_plum", {"mode": "timeline"}, ["omop-cdm", "ohdsi", "real-world-data"]),
            ("ehr_timeline_onco_lot", "Oncology Line-of-Therapy (LoT) EHR Timeline", "muted_ochre", {"mode": "timeline"}, ["line-of-therapy", "rwe-oncology", "ehr"]),
            ("ehr_timeline_immortal", "Immortal-Time-Bias Alignment Cohort Timeline", "lab_graphite", {"mode": "timeline"}, ["immortal-time-bias", "time-zero", "ehr"]),
            ("ehr_timeline_postmarket", "Post-Market Safety Signal Longitudinal EHR", "slate_blue", {"mode": "timeline"}, ["pharmacovigilance", "sentinel", "ehr-timeline"]),
            ("ehr_love_ps_matching", "Propensity-Score Matching Covariate Balance Love Plot", "slate_blue", {"mode": "love_plot"}, ["propensity-score", "love-plot", "smd", "causal-inference"]),
            ("ehr_love_iptw_balance", "IPTW Inverse-Probability-Weighted Balance Plot", "sage_teal", {"mode": "love_plot"}, ["iptw", "covariate-balance", "love-plot"]),
            ("ehr_love_overlap_wt", "Overlap-Weighting Propensity Balance Love Plot", "terracotta", {"mode": "love_plot"}, ["overlap-weighting", "confounding-control", "rwe"]),
            ("ehr_love_external_arm", "External-Control vs RCT Covariate Balance Plot", "dusty_plum", {"mode": "love_plot"}, ["external-control", "smd-0.1", "love-plot"]),
            ("ehr_love_hdps_adjust", "High-Dimensional Propensity Score Balance Plot", "muted_ochre", {"mode": "love_plot"}, ["hdps", "pharmacoepi", "love-plot"]),
            ("ehr_love_target_trial", "Target-Trial Emulation Baseline Balance Plot", "lab_graphite", {"mode": "love_plot"}, ["target-trial", "balance-diagnostic", "love-plot"]),
            ("ehr_love_registry_match", "Disease-Registry Matched Cohort Balance Plot", "slate_blue", {"mode": "love_plot"}, ["registry-matching", "covariate-balance"]),
            ("ehr_love_subgroup_smd", "Multi-Site Stratified Propensity Balance Plot", "sage_teal", {"mode": "love_plot"}, ["multi-site-rwe", "propensity-balance"]),
        ],
    )

    # 40. Federated Clinical Learning Network (23)
    add_group(
        "federated_clinical_learning", "clinical-medical", "EHR, Federated Learning, Biobank & Regulatory", ["EDAM:topic_3474", "DUO:0000001"],
        [
            ("fed_hub_5hospital_grad", "Federated Clinical Learning 5-Hospital Aggregator", "slate_blue", {"n_sites": 5, "topology": "hub_spoke", "rot": -90}, ["federated-learning", "privacy-preserving", "multi-hospital"]),
            ("fed_hub_4hospital_dp", "Differential-Privacy 4-Site Federated Hub", "sage_teal", {"n_sites": 4, "topology": "hub_spoke", "rot": -45}, ["differential-privacy", "federated-clinical-ai"]),
            ("fed_hub_6hospital_glob", "Global 6-Center Federated Oncology Network", "terracotta", {"n_sites": 6, "topology": "hub_spoke", "rot": -90}, ["multi-center-ai", "federated-oncology"]),
            ("fed_hub_3hospital_rare", "Three-Center Rare-Disease Federated Model Hub", "dusty_plum", {"n_sites": 3, "topology": "hub_spoke", "rot": -90}, ["rare-disease-ai", "federated-learning"]),
            ("fed_hub_5site_radiol", "Federated Radiology Imaging AI 5-Hospital Hub", "muted_ochre", {"n_sites": 5, "topology": "hub_spoke", "rot": -54}, ["federated-radiology", "dicom-ai", "privacy"]),
            ("fed_hub_4site_pathol", "Federated Digital-Pathology WSI Learning Network", "lab_graphite", {"n_sites": 4, "topology": "hub_spoke", "rot": -90}, ["federated-pathology", "wsi", "clinical-ai"]),
            ("fed_hub_6site_genomic", "Federated Multi-Biobank Genomic Learning Hub", "slate_blue", {"n_sites": 6, "topology": "hub_spoke", "rot": -60}, ["federated-genomics", "biobank-network"]),
            ("fed_hub_5site_ehr_omop", "Federated OMOP-EHR Distributed Analytics Hub", "sage_teal", {"n_sites": 5, "topology": "hub_spoke", "rot": -72}, ["distributed-analytics", "omop", "federated"]),
            ("fed_hub_4site_secure", "Secure-Aggregation Encrypted-Gradient Hub", "terracotta", {"n_sites": 4, "topology": "hub_spoke", "rot": -30}, ["secure-aggregation", "homomorphic-encryption"]),
            ("fed_hub_5site_survival", "Federated Cox-Survival Multi-Site Modeling Hub", "dusty_plum", {"n_sites": 5, "topology": "hub_spoke", "rot": -18}, ["federated-survival", "biostatistics"]),
            ("fed_hub_6site_sepsis", "Federated ICU Sepsis Early-Warning AI Hub", "muted_ochre", {"n_sites": 6, "topology": "hub_spoke", "rot": -30}, ["icu-ai", "sepsis", "federated-learning"]),
            ("fed_hub_3site_enclave", "Trusted-Execution-Environment 3-Site Enclave", "lab_graphite", {"n_sites": 3, "topology": "hub_spoke", "rot": -30}, ["tee", "confidential-computing", "clinical-data"]),
            ("fed_ring_5site_swarm", "Decentralized Peer-to-Peer Swarm Learning Ring (5)", "slate_blue", {"n_sites": 5, "topology": "ring_p2p", "rot": -90}, ["swarm-learning", "decentralized-ai", "p2p"]),
            ("fed_ring_4site_gossip", "Peer-to-Peer 4-Hospital Gossip Federated Ring", "sage_teal", {"n_sites": 4, "topology": "ring_p2p", "rot": -45}, ["p2p-federated", "gossip-learning", "clinical"]),
            ("fed_ring_6site_cyclic", "Cyclic Weight-Transfer 6-Hospital Ring Network", "terracotta", {"n_sites": 6, "topology": "ring_p2p", "rot": -90}, ["cyclic-weight-transfer", "federated-ring"]),
            ("fed_ring_3site_consort", "Three-Hospital Peer Federated Consortium Ring", "dusty_plum", {"n_sites": 3, "topology": "ring_p2p", "rot": -90}, ["hospital-consortium", "p2p-learning"]),
            ("fed_ring_5site_audit", "Immutable Audit-Trail Federated Ring Network", "muted_ochre", {"n_sites": 5, "topology": "ring_p2p", "rot": -54}, ["audit-trail", "swarm-learning", "governance"]),
            ("fed_ring_4site_cross", "Cross-Border GDPR/HIPAA Compliant Peer Ring", "lab_graphite", {"n_sites": 4, "topology": "ring_p2p", "rot": -90}, ["data-sovereignty", "hipaa-gdpr", "federated"]),
            ("fed_ring_6site_harm", "Cross-Site Batch-Harmonized Federated Ring", "slate_blue", {"n_sites": 6, "topology": "ring_p2p", "rot": -60}, ["harmonization", "domain-shift", "federated"]),
            ("fed_hub_5site_vertical", "Vertical Federated EHR-Genomics Feature Split", "sage_teal", {"n_sites": 5, "topology": "hub_spoke", "rot": -40}, ["vertical-federated", "psi", "multi-modal"]),
            ("fed_hub_4site_person", "Personalized Site-Adapted Federated Clinical AI", "terracotta", {"n_sites": 4, "topology": "hub_spoke", "rot": -60}, ["personalized-fl", "local-adaptation"]),
            ("fed_ring_5site_eval", "Federated External-Validation Benchmark Ring", "dusty_plum", {"n_sites": 5, "topology": "ring_p2p", "rot": -20}, ["federated-validation", "clinical-ai-qc"]),
            ("fed_hub_6site_trial", "Federated Site-Feasibility & Recruitment Network", "muted_ochre", {"n_sites": 6, "topology": "hub_spoke", "rot": -45}, ["trial-feasibility", "federated-query"]),
        ],
    )

    # 41. Biobank Cryostorage & Chain-of-Custody Sample Tracking (23)
    add_group(
        "biobank_cryostorage", "labware-assays", "EHR, Federated Learning, Biobank & Regulatory", ["OBI:0001898", "NCIT:C176382"],
        [
            ("bio_cryotank_ln2_vapor", "LN2 Vapor-Phase Biobank Stainless Cryostorage Tank", "slate_blue", {"mode": "cryotank"}, ["biobank", "ln2-cryotank", "vapor-phase", "cryostorage"]),
            ("bio_cryotank_pbmc_repo", "Clinical Trial PBMC Cryopreservation LN2 Tank", "sage_teal", {"mode": "cryotank"}, ["pbmc-biobank", "cryostorage", "clinical-specimens"]),
            ("bio_cryotank_cell_bank", "GMP Master Cell-Bank Liquid-Nitrogen Dewar", "terracotta", {"mode": "cryotank"}, ["master-cell-bank", "gmp", "ln2-dewar"]),
            ("bio_cryotank_cord_blood", "Stem-Cell & Cord-Blood Biorepository Cryotank", "dusty_plum", {"mode": "cryotank"}, ["stem-cell-bank", "cryostorage"]),
            ("bio_cryotank_tumor_org", "Patient-Derived Organoid Biobank Cryotank", "muted_ochre", {"mode": "cryotank"}, ["organoid-biobank", "cryopreservation"]),
            ("bio_cryotank_auto_store", "Automated -196C Robotic Biorepository Tank", "lab_graphite", {"mode": "cryotank"}, ["automated-biobank", "minus-196c", "cryotank"]),
            ("bio_cryotank_cart_leuk", "CAR-T Leukapheresis Cryopreserved Tank", "slate_blue", {"mode": "cryotank"}, ["leukapheresis", "cell-therapy-logistics", "ln2"]),
            ("bio_cryotank_plasma_80", "Ultra-Low -80C Plasma & Serum Repository Rack", "sage_teal", {"mode": "cryotank"}, ["minus-80c", "plasma-repository", "biobank"]),
            ("bio_cryobox_5x5_barcode", "Barcoded 5x5 Cryobox Aliquot Grid with Linear Code", "slate_blue", {"mode": "cryobox", "grid_n": 5}, ["cryobox", "sample-tracking", "barcode", "biobank"]),
            ("bio_cryobox_6x6_aliquot", "High-Density 6x6 Clinical-Specimen Cryobox Rack", "sage_teal", {"mode": "cryobox", "grid_n": 6}, ["aliquot-grid", "cryobox", "lims"]),
            ("bio_cryobox_4x4_tissue", "4x4 Snap-Frozen Biopsy Tissue Cryobox Grid", "terracotta", {"mode": "cryobox", "grid_n": 4}, ["frozen-biopsy", "tissue-bank", "cryobox"]),
            ("bio_cryobox_5x5_serum", "Longitudinal Baseline/Follow-Up Serum Cryobox", "dusty_plum", {"mode": "cryobox", "grid_n": 5}, ["serum-aliquots", "longitudinal-biobank"]),
            ("bio_cryobox_6x6_ctdna", "Cell-Free DNA Plasma Aliquot 6x6 Cryobox", "muted_ochre", {"mode": "cryobox", "grid_n": 6}, ["cfdna-biobank", "liquid-biopsy-storage"]),
            ("bio_cryobox_4x4_rna", "RNA-Stabilized Cryovial 4x4 Biobank Box", "lab_graphite", {"mode": "cryobox", "grid_n": 4}, ["rna-biobank", "cryobox", "specimen"]),
            ("bio_cryobox_5x5_lims", "LIMS-Indexed 5x5 Clinical Biobank Inventory Box", "slate_blue", {"mode": "cryobox", "grid_n": 5}, ["lims", "inventory-tracking", "cryobox"]),
            ("bio_custody_vial_cold", "Chain-of-Custody Cryovial, Barcode & Cold-Chain Log", "slate_blue", {"mode": "custody_vial"}, ["chain-of-custody", "cold-chain", "cryovial"]),
            ("bio_custody_temp_excur", "Cold-Chain Temperature-Excursion Audit Cryovial", "terracotta", {"mode": "custody_vial"}, ["temperature-logger", "cold-chain-qc", "biobank"]),
            ("bio_custody_2d_datamat", "Cryovial Sample Identity & Barcode Audit Trail", "sage_teal", {"mode": "custody_vial"}, ["sample-provenance", "2d-barcode", "chain-of-custody"]),
            ("bio_custody_coi_cart", "Cell-Therapy Chain-of-Identity (COI) Cryovial", "dusty_plum", {"mode": "custody_vial"}, ["chain-of-identity", "autologous-cell-therapy", "coc"]),
            ("bio_custody_ship_dryice", "Dry-Ice -78C Clinical-Trial Specimen Shipper Log", "muted_ochre", {"mode": "custody_vial"}, ["dry-ice-shipping", "central-lab", "cold-chain"]),
            ("bio_custody_iso20387", "ISO-20387 Biobanking Quality-Assured Specimen", "lab_graphite", {"mode": "custody_vial"}, ["iso-20387", "biobank-qa", "specimen-tracking"]),
            ("bio_custody_ffpe_block", "De-Identified Clinical Specimen Provenance Log", "slate_blue", {"mode": "custody_vial"}, ["de-identified", "specimen-audit", "biobank"]),
            ("bio_custody_central_lab", "Multicenter Central-Lab Sample Accessioning Log", "sage_teal", {"mode": "custody_vial"}, ["central-lab", "accessioning", "chain-of-custody"]),
        ],
    )

    # 42. FDA/EMA Regulatory Dossier Milestone Tracks (23)
    add_group(
        "regulatory_dossier_track", "clinical-medical", "EHR, Federated Learning, Biobank & Regulatory", ["NCIT:C70880", "NCIT:C142665"],
        [
            ("reg_track_ind_to_nda_5", "IND to NDA/BLA 5-Gate Regulatory Approval Track", "slate_blue", {"mode": "milestone_track", "n_gates": 5}, ["fda-regulatory", "ind", "nda", "bla", "approval"]),
            ("reg_track_cta_to_maa_5", "EU-CTR CTA to EMA MAA Regulatory Milestone Track", "sage_teal", {"mode": "milestone_track", "n_gates": 5}, ["ema-regulatory", "cta", "maa", "eu-ctr"]),
            ("reg_track_510k_4gate", "Medical Device 510(k) Substantial-Equivalence Track", "terracotta", {"mode": "milestone_track", "n_gates": 4}, ["510k", "medical-device", "fda-clearance"]),
            ("reg_track_pma_class3", "Class-III High-Risk Device PMA Approval Track", "dusty_plum", {"mode": "milestone_track", "n_gates": 5}, ["pma", "class-iii-device", "regulatory"]),
            ("reg_track_ivdr_ce_mark", "EU-IVDR In-Vitro Diagnostic Conformity Track", "muted_ochre", {"mode": "milestone_track", "n_gates": 4}, ["ivdr", "ce-mark", "diagnostics-regulatory"]),
            ("reg_track_samd_pccp", "SaMD Clinical-AI Predetermined Change Control Track", "lab_graphite", {"mode": "milestone_track", "n_gates": 4}, ["samd", "pccp", "clinical-ai-regulatory"]),
            ("reg_accel_breakthrough", "Breakthrough Therapy / Priority Review Fast Track", "terracotta", {"mode": "accelerated_bypass", "n_gates": 5}, ["breakthrough-therapy", "accelerated-approval", "fda"]),
            ("reg_accel_prime_ema", "EMA PRIME Accelerated Assessment Bypass Track", "sage_teal", {"mode": "accelerated_bypass", "n_gates": 5}, ["ema-prime", "accelerated-assessment", "regulatory"]),
            ("reg_accel_rmat_cell", "RMAT Regenerative Medicine Advanced Therapy Track", "dusty_plum", {"mode": "accelerated_bypass", "n_gates": 5}, ["rmat", "cell-gene-therapy", "fda"]),
            ("reg_accel_orphan_drug", "Orphan-Drug Surrogate-Endpoint Accelerated Track", "muted_ochre", {"mode": "accelerated_bypass", "n_gates": 4}, ["orphan-drug", "surrogate-endpoint", "accelerated"]),
            ("reg_accel_eua_emerg", "Emergency Use Authorization (EUA) Rapid Bypass", "slate_blue", {"mode": "accelerated_bypass", "n_gates": 4}, ["eua", "pandemic-regulatory", "rapid-review"]),
            ("reg_accel_rtor_onco", "Real-Time Oncology Review (RTOR) Rolling Bypass", "lab_graphite", {"mode": "accelerated_bypass", "n_gates": 5}, ["rtor", "rolling-submission", "oncology-fda"]),
            ("reg_ectd_5module_pyr", "ICH eCTD Five-Module Regulatory Dossier Pyramid", "slate_blue", {"mode": "ectd_pyramid"}, ["ectd", "ich-m4", "regulatory-dossier", "cmc"]),
            ("reg_ectd_cmc_module3", "eCTD Module 3 Quality & CMC Regulatory Dossier", "sage_teal", {"mode": "ectd_pyramid"}, ["cmc", "module-3", "ectd"]),
            ("reg_ectd_nonclin_mod4", "eCTD Module 4 Nonclinical Toxicology Dossier", "terracotta", {"mode": "ectd_pyramid"}, ["glp-toxicology", "module-4", "ectd"]),
            ("reg_ectd_csr_module5", "eCTD Module 5 Clinical Study Reports (CSR) Dossier", "dusty_plum", {"mode": "ectd_pyramid"}, ["csr", "module-5", "ich-e3", "ectd"]),
            ("reg_ectd_cdisc_sdtm", "CDISC SDTM/ADaM Electronic Submission Dossier", "muted_ochre", {"mode": "ectd_pyramid"}, ["cdisc", "sdtm", "adam", "submission-data"]),
            ("reg_ectd_rems_rmp", "REMS / Risk Management Plan Regulatory Dossier", "lab_graphite", {"mode": "ectd_pyramid"}, ["rems", "rmp", "pharmacovigilance-dossier"]),
            ("reg_dual_fda_ema_sync", "Parallel FDA & EMA Harmonized Regulatory Review", "slate_blue", {"mode": "dual_agency"}, ["fda-ema", "project-orbis", "harmonization"]),
            ("reg_dual_orbis_global", "Project Orbis Concurrent Multi-Agency Oncology Review", "terracotta", {"mode": "dual_agency"}, ["project-orbis", "concurrent-review", "global"]),
            ("reg_dual_ich_gcp_e6", "ICH-GCP E6(R3) Dual-Region Compliance Alignment", "sage_teal", {"mode": "dual_agency"}, ["ich-gcp", "e6-r3", "regulatory-harmony"]),
            ("reg_dual_cdx_drug_co", "Drug & Companion Diagnostic Dual-Center Co-Review", "dusty_plum", {"mode": "dual_agency"}, ["cder-cdrh", "companion-diagnostic", "co-review"]),
            ("reg_dual_pmda_global", "Tri-Regional Global Regulatory Mutual Recognition", "muted_ochre", {"mode": "dual_agency"}, ["ich", "global-filing", "marketing-authorization"]),
        ],
    )

    assert len(specs) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} specs, got {len(specs)}"
    return specs


# ===========================================================================
# STRICT QUALITY GATES: BOUNDS, PRIMITIVES, LINT, TRADEMARK, DUAL HASHES, ZSTD
# ===========================================================================

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
_TOKEN_RE = re.compile(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)")
_ROT_RE = re.compile(r"rotate\(\s*([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s*\)")
_COLOR_ATTR_RE = re.compile(r'\s+(?:fill|stroke|data-stroke-role|data-role)="[^"]*"')
_WS_RE = re.compile(r"\s+")


def colorless_geometry_hash(svg_text: str) -> str:
    """Hash pure geometry after stripping comments, colors, and role metadata."""
    no_comments = sk.COMMENT_RE.sub("", svg_text)
    no_colors = _COLOR_ATTR_RE.sub("", no_comments)
    norm = _WS_RE.sub(" ", no_colors).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def comment_stripped_hash(svg_text: str) -> str:
    no_comments = sk.COMMENT_RE.sub("", svg_text).strip()
    return hashlib.sha256(no_comments.encode("utf-8")).hexdigest()


def _rot_pt(x: float, y: float, deg: float, cx: float, cy: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def verify_bounds_and_primitives(svg_text: str, iid: str) -> Tuple[int, Tuple[float, float, float, float]]:
    """Strictly verify 8..50 primitives and exact bounding box inside [14, 14, 114, 114]."""
    root = ET.fromstring(svg_text)
    prims = 0
    min_x, min_y = 1e9, 1e9
    max_x, max_y = -1e9, -1e9

    def upd(x: float, y: float, rot: Tuple[float, float, float] | None = None) -> None:
        nonlocal min_x, min_y, max_x, max_y
        if rot is not None:
            x, y = _rot_pt(x, y, rot[0], rot[1], rot[2])
        if x < min_x:
            min_x = x
        if x > max_x:
            max_x = x
        if y < min_y:
            min_y = y
        if y > max_y:
            max_y = y

    for el in root.iter():
        tag = sk.local_name(el.tag)
        if tag not in sk.PRIMITIVE_TAGS:
            continue
        prims += 1
        a = el.attrib
        rot = None
        if "transform" in a:
            m = _ROT_RE.search(a["transform"])
            if m:
                rot = (float(m.group(1)), float(m.group(2)), float(m.group(3)))

        if tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            for rx, ry in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
                upd(rx, ry, rot)
        elif tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            for px, py in ((cx - r, cy - r), (cx + r, cy + r), (cx - r, cy + r), (cx + r, cy - r)):
                upd(px, py, rot)
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            for px, py in ((cx - rx, cy - ry), (cx + rx, cy + ry), (cx - rx, cy + ry), (cx + rx, cy - ry)):
                upd(px, py, rot)
        elif tag == "line":
            upd(float(a["x1"]), float(a["y1"]), rot)
            upd(float(a["x2"]), float(a["y2"]), rot)
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(a["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1], rot)
        elif tag == "path":
            tokens = _TOKEN_RE.findall(a["d"])
            cmd = ""
            i = 0
            cur_x, cur_y = 0.0, 0.0
            start_x, start_y = 0.0, 0.0
            while i < len(tokens):
                t = tokens[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    if cmd in ("Z", "z"):
                        cur_x, cur_y = start_x, start_y
                    continue
                if cmd in ("M", "L"):
                    cur_x, cur_y = float(tokens[i]), float(tokens[i + 1])
                    if cmd == "M":
                        start_x, start_y = cur_x, cur_y
                        cmd = "L"
                    upd(cur_x, cur_y, rot)
                    i += 2
                elif cmd in ("m", "l"):
                    cur_x += float(tokens[i])
                    cur_y += float(tokens[i + 1])
                    if cmd == "m":
                        start_x, start_y = cur_x, cur_y
                        cmd = "l"
                    upd(cur_x, cur_y, rot)
                    i += 2
                elif cmd == "H":
                    cur_x = float(tokens[i])
                    upd(cur_x, cur_y, rot)
                    i += 1
                elif cmd == "h":
                    cur_x += float(tokens[i])
                    upd(cur_x, cur_y, rot)
                    i += 1
                elif cmd == "V":
                    cur_y = float(tokens[i])
                    upd(cur_x, cur_y, rot)
                    i += 1
                elif cmd == "v":
                    cur_y += float(tokens[i])
                    upd(cur_x, cur_y, rot)
                    i += 1
                elif cmd == "Q":
                    upd(float(tokens[i]), float(tokens[i + 1]), rot)
                    cur_x, cur_y = float(tokens[i + 2]), float(tokens[i + 3])
                    upd(cur_x, cur_y, rot)
                    i += 4
                elif cmd == "C":
                    upd(float(tokens[i]), float(tokens[i + 1]), rot)
                    upd(float(tokens[i + 2]), float(tokens[i + 3]), rot)
                    cur_x, cur_y = float(tokens[i + 4]), float(tokens[i + 5])
                    upd(cur_x, cur_y, rot)
                    i += 6
                elif cmd == "A":
                    rx_a, ry_a = abs(float(tokens[i])), abs(float(tokens[i + 1]))
                    nx, ny = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(nx, ny, rot)
                    # Conservative midpoint arc bulge check
                    mx, my = 0.5 * (cur_x + nx), 0.5 * (cur_y + ny)
                    upd(mx, my, rot)
                    cur_x, cur_y = nx, ny
                    i += 7
                elif cmd == "a":
                    rx_a, ry_a = abs(float(tokens[i])), abs(float(tokens[i + 1]))
                    dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
                    nx, ny = cur_x + dx, cur_y + dy
                    # For full-circle batched arcs (`a r r 0 1 0 2r 0`), include vertical extent
                    if abs(dy) < 1e-3 and abs(abs(dx) - 2.0 * rx_a) < 1e-2:
                        cx_a = 0.5 * (cur_x + nx)
                        upd(cx_a, cur_y - ry_a, rot)
                        upd(cx_a, cur_y + ry_a, rot)
                    upd(nx, ny, rot)
                    cur_x, cur_y = nx, ny
                    i += 7
                else:
                    i += 1

    if not (8 <= prims <= 50):
        raise AssertionError(f"{iid}: primitive count {prims} outside [8, 50]")
    if min_x < 14.0 or min_y < 14.0 or max_x > 114.0 or max_y > 114.0:
        raise AssertionError(
            f"{iid}: bounds [{min_x:.2f}, {min_y:.2f}, {max_x:.2f}, {max_y:.2f}] outside [14, 14, 114, 114]"
        )
    return prims, (min_x, min_y, max_x, max_y)


def generate_and_write_v3_shard() -> Dict[str, Any]:
    assert len(ARCHETYPES) >= 36, f"Need >=36 archetypes, got {len(ARCHETYPES)}"
    specs = _build_specs()
    assert len(specs) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} icons, got {len(specs)}"

    # Load existing editorial IDs if present to guarantee zero cross-corpus ID collisions
    existing_ids: set[str] = set()
    bible_path = sk.EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
    if bible_path.exists():
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        existing_ids = {ic["id"] for b in bible.get("batches", []) for ic in b.get("icons", [])}

    records: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_comment_stripped: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}
    arch_counts: Counter = Counter()
    cat_counts: Counter = Counter()
    prim_min, prim_max = 999, 0
    glob_min_x, glob_min_y = 999.0, 999.0
    glob_max_x, glob_max_y = -999.0, -999.0

    lint_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    id_errors: List[str] = []
    dup_errors: List[str] = []

    arch_variant_idx: Counter = Counter()

    for sp in specs:
        arch = sp["arch"]
        v_idx = arch_variant_idx[arch]
        arch_variant_idx[arch] += 1
        arch_counts[arch] += 1

        iid = sp["id"]
        if not iid.startswith(PREFIX) or not sk.VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids or iid in existing_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = sp["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1

        tm = check_trademark(iid, sp["title"], "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({sp['title']}): trademark '{tm}'")

        pal_name = sp["palette"]
        p = PALETTES[pal_name]
        acc = PALETTES[ACCENT_MAP[pal_name]]
        tert = PALETTES[TERTIARY_MAP[pal_name]]

        els = ARCHETYPES[arch](p, acc, tert, sp["params"], v_idx)

        assert len(els) >= 8, f"{iid} ({arch}): generated only {len(els)} primitives (< 8); no fake padding allowed"

        svg_text = svg_doc(f"{iid} - {sp['title']}", els)

        # Linter check
        lerrs = sk.lint_svg_str(svg_text)
        if lerrs:
            lint_errors.append(f"{iid}: {'; '.join(lerrs)}")

        # Exact bounds & primitive-count check (8..50, [14, 14, 114, 114])
        prims, (bx0, by0, bx1, by1) = verify_bounds_and_primitives(svg_text, iid)
        prim_min = min(prim_min, prims)
        prim_max = max(prim_max, prims)
        glob_min_x = min(glob_min_x, bx0)
        glob_min_y = min(glob_min_y, by0)
        glob_max_x = max(glob_max_x, bx1)
        glob_max_y = max(glob_max_y, by1)

        # Dual uniqueness checks: comment-stripped AND colorless geometry
        h_cs = comment_stripped_hash(svg_text)
        if h_cs in seen_comment_stripped:
            dup_errors.append(f"comment-stripped dup: {iid} == {seen_comment_stripped[h_cs]}")
        else:
            seen_comment_stripped[h_cs] = iid

        h_cl = colorless_geometry_hash(svg_text)
        if h_cl in seen_colorless:
            dup_errors.append(f"colorless-geom dup: {iid} == {seen_colorless[h_cl]}")
        else:
            seen_colorless[h_cl] = iid

        records.append({
            "id": iid,
            "title": sp["title"],
            "category": cat,
            "collection": sp["collection"],
            "palette": pal_name,
            "tags": sp["tags"],
            "ontology": sp["ontology"],
            "license": "CC0-1.0",
            "svg": svg_text,
        })

    if id_errors or cat_errors or tm_errors or lint_errors or dup_errors:
        parts = []
        if id_errors:
            parts.append(f"ID errors ({len(id_errors)}): {id_errors[:8]}")
        if cat_errors:
            parts.append(f"Category errors ({len(cat_errors)}): {cat_errors[:8]}")
        if tm_errors:
            parts.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:8]}")
        if lint_errors:
            parts.append(f"Lint errors ({len(lint_errors)}): {lint_errors[:8]}")
        if dup_errors:
            parts.append(f"Uniqueness errors ({len(dup_errors)}): {dup_errors[:12]}")
        raise AssertionError("\n".join(parts))

    # Assert 100% pass on all quality gates BEFORE writing compressed shard
    assert len(records) == EXPECTED_COUNT
    assert len(seen_ids) == EXPECTED_COUNT
    assert len(seen_comment_stripped) == EXPECTED_COUNT
    assert len(seen_colorless) == EXPECTED_COUNT

    OUT_ZST.parent.mkdir(parents=True, exist_ok=True)
    raw_jsonl = (
        "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records) + "\n"
    ).encode("utf-8")

    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )

    # Round-trip zstd -dc verification
    decompressed = subprocess.run(
        ["zstd", "-dc", str(OUT_ZST)],
        check=True,
        capture_output=True,
    ).stdout
    assert decompressed == raw_jsonl, "Round-trip zstd -dc byte mismatch!"
    rt_lines = [l for l in decompressed.decode("utf-8").splitlines() if l.strip()]
    assert len(rt_lines) == EXPECTED_COUNT, f"Round-trip line count {len(rt_lines)} != {EXPECTED_COUNT}"

    return {
        "shard": str(OUT_ZST),
        "prefix": PREFIX,
        "domain": DOMAIN_TITLE,
        "archetypes": len(ARCHETYPES),
        "icons": len(records),
        "unique_ids": len(seen_ids),
        "unique_comment_stripped_hashes": len(seen_comment_stripped),
        "unique_colorless_geometry_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "primitive_range": [prim_min, prim_max],
        "global_bounds": [round(glob_min_x, 2), round(glob_min_y, 2), round(glob_max_x, 2), round(glob_max_y, 2)],
        "category_counts": dict(sorted(cat_counts.items())),
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(OUT_ZST.stat().st_size / 1024.0, 1),
        "zstd_roundtrip_verified": True,
    }


def main() -> int:
    summary = generate_and_write_v3_shard()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
