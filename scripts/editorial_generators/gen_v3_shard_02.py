#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 02:
Protein & DNA Foundation Models / Computational Structural Biology.

Generates and strictly validates exactly 1,000 net-new CC0-1.0 Editorial Flat-Scientific
icons (`fs_ed_ai3_*`) across 40 mathematically exact, scientifically accurate geometric
archetype renderers (25 structurally distinct variants per archetype), writing:
  corpus/editorial_scientific/expansion_v3/shard_v3_02.jsonl.zst

Quality gates enforced prior to write:
  - Exact 1,000 icons, prefix `fs_ed_ai3_`, valid IDs, 0 collisions with existing corpus
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - Strict primitive count in [8, 50] and exact painted bounds inside [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry hashes (zero palette-only swaps)
  - 0 trademark leaks (`ingest_common.check_trademark`) and 100% valid visual categories
  - Compressed with `zstd -11` and verified via round-trip `zstd -dc`
"""
from __future__ import annotations

import hashlib
import json
import math
import random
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

import svg_kit as sk
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from svg_kit import (
    COMMENT_RE,
    EDITORIAL_DIR,
    PALETTES,
    PRIMITIVE_TAGS,
    VALID_ID_RE,
    WHITE_LUMEN,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lint_svg_str,
    local_name,
    path,
    polygon,
    polyline,
    rect,
    svg_doc,
)

EXPANSION_V3_DIR = EDITORIAL_DIR / "expansion_v3"
SHARD_OUT_PATH = EXPANSION_V3_DIR / "shard_v3_02.jsonl.zst"
EXPECTED_PREFIX = "fs_ed_ai3_"
EXPECTED_COUNT = 1000
DOMAIN_TITLE = "Protein & DNA Foundation Models / Computational Structural Bio"

PALETTE_NAMES = (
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
    "lab_graphite": "slate_blue",
}

TERTIARY_MAP: Dict[str, str] = {
    "slate_blue": "sage_teal",
    "sage_teal": "dusty_plum",
    "terracotta": "muted_ochre",
    "muted_ochre": "sage_teal",
    "dusty_plum": "terracotta",
    "lab_graphite": "terracotta",
}

QUATERNARY_MAP: Dict[str, str] = {
    "slate_blue": "muted_ochre",
    "sage_teal": "terracotta",
    "terracotta": "sage_teal",
    "muted_ochre": "slate_blue",
    "dusty_plum": "muted_ochre",
    "lab_graphite": "sage_teal",
}


# ---------------------------------------------------------------------------
# Mathematical & Geometric SVG Primitives (strictly clamped inside [16, 112])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def rng_for(key: str) -> random.Random:
    seed = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def curve_d(
    pts: Sequence[Tuple[float, float]],
    *,
    close_y: float | None = None,
    close: bool = False,
) -> str:
    if not pts:
        return ""
    cpts = [(clamp(x), clamp(y)) for x, y in pts]
    parts = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    parts.extend(f"L {fmt(x)} {fmt(y)}" for x, y in cpts[1:])
    if close_y is not None:
        cy = clamp(close_y)
        parts.append(f"L {fmt(cpts[-1][0])} {fmt(cy)}")
        parts.append(f"L {fmt(cpts[0][0])} {fmt(cy)} Z")
    elif close:
        parts.append("Z")
    return " ".join(parts)


def smooth_curve_d(
    pts: Sequence[Tuple[float, float]],
    *,
    close: bool = False,
    tension: float = 0.25,
) -> str:
    """Smooth Catmull-Rom spline converted to clamped cubic Beziers."""
    n = len(pts)
    if n < 2:
        return ""
    if n == 2:
        return curve_d(pts, close=close)
    cpts = [(clamp(x), clamp(y)) for x, y in pts]
    cmds = [f"M {fmt(cpts[0][0])} {fmt(cpts[0][1])}"]
    seg_count = n if close else n - 1
    for i in range(seg_count):
        p0 = cpts[(i - 1) % n] if close else cpts[max(0, i - 1)]
        p1 = cpts[i % n]
        p2 = cpts[(i + 1) % n]
        p3 = cpts[(i + 2) % n] if close else cpts[min(n - 1, i + 2)]
        cp1x = clamp(p1[0] + (p2[0] - p0[0]) * tension)
        cp1y = clamp(p1[1] + (p2[1] - p0[1]) * tension)
        cp2x = clamp(p2[0] - (p3[0] - p1[0]) * tension)
        cp2y = clamp(p2[1] - (p3[1] - p1[1]) * tension)
        cmds.append(
            f"C {fmt(cp1x)} {fmt(cp1y)} {fmt(cp2x)} {fmt(cp2y)} {fmt(p2[0])} {fmt(p2[1])}"
        )
    if close:
        cmds.append("Z")
    return " ".join(cmds)


def arrow_d(x1: float, y1: float, x2: float, y2: float, head: float = 3.6) -> str:
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return ""
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = x2 - head * ux, y2 - head * uy
    h1x, h1y = clamp(bx + 0.55 * head * px), clamp(by + 0.55 * head * py)
    h2x, h2y = clamp(bx - 0.55 * head * px), clamp(by - 0.55 * head * py)
    return (
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
        f"M {fmt(h1x)} {fmt(h1y)} L {fmt(x2)} {fmt(y2)} L {fmt(h2x)} {fmt(h2y)}"
    )


def curved_arrow_d(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    head: float = 3.4,
) -> str:
    x1, y1 = clamp(x1), clamp(y1)
    cx, cy = clamp(cx), clamp(cy)
    x2, y2 = clamp(x2), clamp(y2)
    dx, dy = x2 - cx, y2 - cy
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return arrow_d(x1, y1, x2, y2, head=head)
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = x2 - head * ux, y2 - head * uy
    h1x, h1y = clamp(bx + 0.52 * head * px), clamp(by + 0.52 * head * py)
    h2x, h2y = clamp(bx - 0.52 * head * px), clamp(by - 0.52 * head * py)
    return (
        f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)} "
        f"M {fmt(h1x)} {fmt(h1y)} L {fmt(x2)} {fmt(y2)} L {fmt(h2x)} {fmt(h2y)}"
    )


def blunt_arrow_d(x1: float, y1: float, x2: float, y2: float, bar: float = 3.0) -> str:
    x1, y1, x2, y2 = clamp(x1), clamp(y1), clamp(x2), clamp(y2)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return ""
    px, py = -dy / L, dx / L
    b1x, b1y = clamp(x2 + bar * px), clamp(y2 + bar * py)
    b2x, b2y = clamp(x2 - bar * px), clamp(y2 - bar * py)
    return (
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} "
        f"M {fmt(b1x)} {fmt(b1y)} L {fmt(b2x)} {fmt(b2y)}"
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


def batch_rects_d(rects: Sequence[Tuple[float, float, float, float]]) -> str:
    cmds = []
    for x, y, w, h in rects:
        x1 = clamp(x)
        y1 = clamp(y)
        x2 = clamp(x + w)
        y2 = clamp(y + h)
        if x2 - x1 < 0.2 or y2 - y1 < 0.2:
            continue
        cmds.append(
            f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y1)} L {fmt(x2)} {fmt(y2)} L {fmt(x1)} {fmt(y2)} Z"
        )
    return " ".join(cmds)


def batch_segments_d(segs: Sequence[Tuple[float, float, float, float]]) -> str:
    return " ".join(
        f"M {fmt(clamp(x1))} {fmt(clamp(y1))} L {fmt(clamp(x2))} {fmt(clamp(y2))}"
        for x1, y1, x2, y2 in segs
    )


def regular_ring_pts(
    cx: float, cy: float, r: float, n: int, rot_deg: float = -90.0
) -> List[Tuple[float, float]]:
    pts = []
    for i in range(n):
        ang = math.radians(rot_deg + 360.0 * i / n)
        pts.append((clamp(cx + r * math.cos(ang)), clamp(cy + r * math.sin(ang))))
    return pts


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
) -> List[str]:
    els: List[str] = []
    if grid:
        gsegs = []
        for i in range(1, n_yticks + 1):
            gy = y1 - (y1 - y0) * i / (n_yticks + 1)
            gsegs.append((x0 + 0.8, gy, x1, gy))
        els.append(path(batch_segments_d(gsegs), fill="none", stroke=p["tint"], sw=0.9, role="detail"))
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
        tsegs.append((tx, y1, tx, min(112.0, y1 + 2.4)))
    for i in range(1, n_yticks + 1):
        ty = y1 - (y1 - y0) * i / (n_yticks + 1)
        tsegs.append((max(16.0, x0 - 2.4), ty, x0, ty))
    if tsegs:
        els.append(path(batch_segments_d(tsegs), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def helix_ribbon_pts(
    x1: float, y1: float, x2: float, y2: float, amp: float, coils: float, n_pts: int = 28
) -> List[Tuple[float, float]]:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    pts = []
    for i in range(n_pts + 1):
        u = i / n_pts
        env = math.sin(math.pi * u) ** 0.35
        off = amp * env * math.sin(2.0 * math.pi * coils * u)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return pts


def beta_strand_poly(
    x1: float, y1: float, x2: float, y2: float, half_w: float = 2.8, head_l: float = 6.5
) -> List[Tuple[float, float]]:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    hl = min(head_l, L * 0.45)
    bx, by = x2 - hl * ux, y2 - hl * uy
    return [
        (clamp(x1 + half_w * px), clamp(y1 + half_w * py)),
        (clamp(bx + half_w * px), clamp(by + half_w * py)),
        (clamp(bx + 1.65 * half_w * px), clamp(by + 1.65 * half_w * py)),
        (clamp(x2), clamp(y2)),
        (clamp(bx - 1.65 * half_w * px), clamp(by - 1.65 * half_w * py)),
        (clamp(bx - half_w * px), clamp(by - half_w * py)),
        (clamp(x1 - half_w * px), clamp(y1 - half_w * py)),
    ]


# ---------------------------------------------------------------------------
# 40 Mathematically Exact Geometric Archetype Renderers (Archetypes 1–20)
# ---------------------------------------------------------------------------

def arch_transformer_attention_matrix(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """1. Transformer 2D attention weight matrix with marginal Q/K tokens & softmax inset."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"attn_mat_{idx}")
    n = int(params.get("n", 7))
    pattern = params.get("pattern", "full")
    mx0, my0, msize = 28.0, 28.0, 62.0
    cell = msize / n

    t_low, t_mid, t_hi, t_acc = [], [], [], []
    focus_cells: List[Tuple[int, int]] = []
    band_w = int(params.get("band", 2))
    sink_col = int(params.get("sink", 0))
    for row in range(n):
        for col in range(n):
            if pattern == "causal" and col > row:
                continue
            x = mx0 + col * cell + 0.65
            y = my0 + row * cell + 0.65
            w = cell - 1.3
            score = 0.15 + 0.2 * r.random()
            if pattern == "diagonal_band":
                d = abs(row - col)
                score = 0.92 if d == 0 else (0.66 if d <= band_w else 0.12)
            elif pattern == "causal":
                d = row - col
                score = 0.92 if d == 0 else (0.68 if col == 0 or d == 1 else 0.25 + 0.25 * r.random())
            elif pattern == "global_sink":
                score = 0.94 if (col == sink_col or row == sink_col) else (0.72 if abs(row - col) <= 1 else 0.18 + 0.15 * r.random())
            elif pattern == "block_sparse":
                blk = max(2, n // 3)
                same = (row // blk) == (col // blk)
                score = 0.88 if (same and abs(row - col) <= 1) else (0.60 if same else 0.10)
            elif pattern == "dilated":
                d = abs(row - col)
                score = 0.90 if d == 0 else (0.74 if d % 2 == 0 and d <= 4 else 0.14)
            elif pattern == "long_range_loop":
                d = abs(row - col)
                score = 0.85 if d == 0 else (0.95 if (row in (1, 2) and col in (n - 2, n - 1)) or (col in (1, 2) and row in (n - 2, n - 1)) else 0.16 + 0.15 * r.random())
            elif pattern == "cross_attn":
                peak_c = int((row * 0.7 + idx * 0.3) % n)
                score = 0.94 if col == peak_c else (0.58 if abs(col - peak_c) == 1 else 0.14 + 0.15 * r.random())
            elif pattern == "strided":
                score = 0.90 if (row == col or (row + col) % 3 == 0) else 0.16 + 0.12 * r.random()
            else:
                score = 0.92 if (row == col or (row + 2 * col + idx) % (n + 1) == 0) else (0.55 if abs(row - col) <= 1 else 0.18 + 0.25 * r.random())

            if score >= 0.86:
                t_acc.append((x, y, w, w))
                if len(focus_cells) < 3:
                    focus_cells.append((row, col))
            elif score >= 0.62:
                t_hi.append((x, y, w, w))
            elif score >= 0.32:
                t_mid.append((x, y, w, w))
            else:
                t_low.append((x, y, w, w))

    els: List[str] = [
        rect(mx0 - 1.2, my0 - 1.2, msize + 2.4, msize + 2.4, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour")
    ]
    if t_low:
        els.append(path(batch_rects_d(t_low), fill=p["tint"], stroke="none"))
    if t_mid:
        els.append(path(batch_rects_d(t_mid), fill=p["base"], stroke="none"))
    if t_hi:
        els.append(path(batch_rects_d(t_hi), fill=p["shade"], stroke="none"))
    if t_acc:
        els.append(path(batch_rects_d(t_acc), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))

    # Marginal Query (left) and Key (top) token pills
    q_rects, k_rects = [], []
    for i in range(n):
        qh = 4.2 + 1.8 * ((i + idx) % 3) * 0.45
        q_rects.append((mx0 - 4.0 - qh, my0 + i * cell + 1.1, qh, cell - 2.2))
        kh = 4.0 + 1.8 * ((i * 2 + idx) % 3) * 0.45
        k_rects.append((mx0 + i * cell + 1.1, my0 - 4.0 - kh, cell - 2.2, kh))
    els.append(path(batch_rects_d(q_rects), fill=ter["tint"], stroke=ter["stroke"], sw=0.95, role="detail"))
    els.append(path(batch_rects_d(k_rects), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Right-side softmax row probability bars
    sx0 = mx0 + msize + 5.5
    s_bars = []
    for row in range(n):
        bw = 4.0 + 12.0 * (0.25 + 0.75 * r.random())
        s_bars.append((sx0, my0 + row * cell + 1.4, bw, cell - 2.8))
    els.append(path(batch_rects_d(s_bars), fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(line(sx0, my0, sx0, my0 + msize, stroke=p["stroke"], sw=1.1, role="detail"))

    # Bottom entropy / head summary sparkline
    sp_pts = [(mx0 + (i / (n - 1)) * msize, 106.0 - 9.0 * (0.2 + 0.8 * r.random())) for i in range(n)]
    els.append(path(smooth_curve_d(sp_pts), fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(path(batch_circles_d(sp_pts, 1.6), fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    if pattern == "causal":
        els.append(line(mx0, my0, mx0 + msize, my0 + msize, stroke=p["stroke"], sw=1.1, role="detail", dash="2.5,2"))
    return els


def arch_multihead_token_stream(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """2. Multi-head transformer token stream: token embeddings -> H heads -> concat + residual."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"mh_stream_{idx}")
    n_tok = int(params.get("n_tok", 6))
    n_heads = int(params.get("n_heads", 3))
    residual_side = params.get("res_side", "right")

    tx0, tx1 = 20.0, 96.0
    tok_y = 96.0
    tw = (tx1 - tx0) / n_tok
    tok_centers = []
    tok_rects = []
    for i in range(n_tok):
        x = tx0 + i * tw + 1.1
        h = 9.0 + 3.0 * ((i + idx) % 3) * 0.5
        tok_rects.append((x, tok_y - h + 11.0, tw - 2.2, h))
        tok_centers.append((x + (tw - 2.2) * 0.5, tok_y - h + 11.0))

    # Parallel attention heads in middle
    hy = 58.0
    hw = (tx1 - tx0 - (n_heads - 1) * 5.0) / n_heads
    head_pals = [p, acc, ter, p]
    head_centers = []

    els: List[str] = []
    # Routing curves from tokens to heads
    route_main, route_acc = [], []
    for hi in range(n_heads):
        hx = tx0 + hi * (hw + 5.0)
        hcx = hx + hw * 0.5
        head_centers.append((hcx, hy))
        for ti, (tcx, tcy) in enumerate(tok_centers):
            w_on = ((ti + hi + idx) % 2 == 0) or (ti == hi)
            if w_on:
                mid_x = 0.5 * (tcx + hcx) + (r.uniform(-3.0, 3.0))
                mid_y = 0.5 * (tcy + hy + 9.0)
                seg = f"M {fmt(tcx)} {fmt(tcy)} Q {fmt(mid_x)} {fmt(mid_y)} {fmt(hcx)} {fmt(hy + 10.0)}"
                (route_acc if hi == (idx % n_heads) else route_main).append(seg)

    if route_main:
        els.append(path(" ".join(route_main), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    if route_acc:
        els.append(path(" ".join(route_acc), fill="none", stroke=acc["shade"], sw=1.1, role="detail"))

    # Draw token strip
    els.append(path(batch_rects_d(tok_rects), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    # Highlight one active query token
    q_i = idx % n_tok
    qx, qy, qw, qh = tok_rects[q_i]
    els.append(rect(qx, qy, qw, qh, rx=1.2, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))

    # Draw head boxes with internal QKV mini-bars
    for hi in range(n_heads):
        hx = tx0 + hi * (hw + 5.0)
        hp = head_pals[hi % len(head_pals)]
        els.append(rect(hx, hy - 8.0, hw, 18.0, rx=3.2, fill=hp["tint"], stroke=hp["stroke"], sw=1.35, role="contour"))
        bar_w = (hw - 6.0) / 3.0
        for bi in range(3):
            bh = 4.0 + 7.5 * (0.25 + 0.75 * r.random())
            els.append(rect(hx + 3.0 + bi * bar_w + 0.4, hy + 8.0 - bh, bar_w - 0.8, bh, rx=0.6, fill=hp["base"], stroke="none"))

    # Top Concat + Linear Projection block
    py_top = 22.0
    els.append(rect(tx0 + 4.0, py_top, tx1 - tx0 - 8.0, 14.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Arrows from heads to concat projection
    up_cmds = [arrow_d(hcx, hy - 8.0, tx0 + 12.0 + (tx1 - tx0 - 24.0) * hi / max(1, n_heads - 1), py_top + 15.0, 3.2) for hi, (hcx, _) in enumerate(head_centers)]
    els.append(path(" ".join(up_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Residual skip connection on right (or left) to + node
    rx = 105.0 if residual_side == "right" else 104.0
    els.append(
        path(
            f"M {fmt(tx1)} {fmt(tok_y + 4.0)} L {fmt(rx)} {fmt(tok_y + 4.0)} L {fmt(rx)} {fmt(py_top + 7.0)} L {fmt(tx1 - 3.5)} {fmt(py_top + 7.0)}",
            fill="none",
            stroke=ter["stroke"],
            sw=1.3,
            role="contour",
            dash="3.2,2.2",
        )
    )
    els.append(circle(rx, py_top + 7.0, 4.2, fill=WHITE_LUMEN, stroke=ter["stroke"], sw=1.25, role="contour"))
    els.append(path(f"M {fmt(rx - 2.1)} {fmt(py_top + 7.0)} L {fmt(rx + 2.1)} {fmt(py_top + 7.0)} M {fmt(rx)} {fmt(py_top + 4.9)} L {fmt(rx)} {fmt(py_top + 9.1)}", fill="none", stroke=ter["stroke"], sw=1.1, role="detail"))
    return els


def arch_rotary_pos_encoding(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """3. Rotary Positional Encoding (RoPE) / ALiBi / Harmonic phase dials & wave tracks."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    mode = params.get("mode", "rope")
    n_dials = int(params.get("n_dials", 4))
    base_freq = float(params.get("freq", 1.2))
    phase_shift = float(params.get("phase", 0.35)) + (idx % 7) * 0.22

    els: List[str] = []
    # Top row: Rotary phase circles (complex-plane rotation vectors m*theta_k)
    dial_y = 33.0
    dr = 10.5 if n_dials == 3 else 8.8
    dx_span = 80.0
    dx0 = 64.0 - dx_span * 0.5 + dr
    dx1 = 64.0 + dx_span * 0.5 - dr
    dial_pals = [p, acc, ter, p]
    for di in range(n_dials):
        cx = dx0 + (dx1 - dx0) * di / max(1, n_dials - 1)
        dp = dial_pals[di % len(dial_pals)]
        els.append(circle(cx, dial_y, dr, fill=dp["tint"], stroke=dp["stroke"], sw=1.3, role="contour"))
        ang = phase_shift + (di + 1) * base_freq * 1.15
        ang0 = phase_shift
        # Reference vector + rotated vector
        vx0, vy0 = cx + (dr - 2.2) * math.cos(ang0), dial_y + (dr - 2.2) * math.sin(ang0)
        vx1, vy1 = cx + (dr - 1.8) * math.cos(ang), dial_y + (dr - 1.8) * math.sin(ang)
        els.append(line(cx, dial_y, vx0, vy0, stroke=dp["shade"], sw=0.95, role="detail", dash="2,1.5"))
        els.append(path(arrow_d(cx, dial_y, vx1, vy1, 2.7), fill="none", stroke=dp["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, dial_y, 1.7, fill=dp["base"], stroke="none"))

    # Bottom panel: Harmonic wave tracks (RoPE multi-scale freqs or ALiBi linear bias decay)
    x0, y0, x1, y1 = 20.0, 56.0, 108.0, 104.0
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=3, grid=True))

    freqs = [1.0 * base_freq, 2.3 * base_freq, 4.1 * base_freq]
    wave_pals = [p, acc, ter]
    for wi, (fr, wp) in enumerate(zip(freqs, wave_pals)):
        pts = []
        for s in range(45):
            u = s / 44.0
            px = x0 + 2.0 + u * (x1 - x0 - 4.0)
            if mode == "alibi":
                val = math.exp(-fr * 1.4 * abs(u - 0.15 - wi * 0.25))
                py = y1 - 4.0 - val * (y1 - y0 - 10.0)
            else:
                val = 0.5 + 0.42 * math.sin(2.0 * math.pi * fr * u + phase_shift + wi * 0.8)
                py = y1 - 3.0 - val * (y1 - y0 - 6.0)
            pts.append((px, py))
        els.append(
            path(
                curve_d(pts),
                fill="none",
                stroke=wp["stroke"],
                sw=1.45 if wi == 0 else 1.15,
                role="contour" if wi == 0 else "detail",
                dash=None if wi < 2 else "3,2",
            )
        )
    # Sampled token positions along waves
    sample_pts = []
    for k in range(6):
        u = (k + 0.5) / 6.0
        px = x0 + 2.0 + u * (x1 - x0 - 4.0)
        val = 0.5 + 0.42 * math.sin(2.0 * math.pi * freqs[0] * u + phase_shift)
        py = y1 - 3.0 - val * (y1 - y0 - 6.0)
        sample_pts.append((px, py))
    els.append(path(batch_circles_d(sample_pts, 2.0), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_masked_lm_pretraining(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """4. Masked Language Modeling (ESM-style MLM / span infilling) with bidirectional arcs."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"mlm_{idx}")
    n_tok = int(params.get("n_tok", 8))
    mask_positions = list(params.get("masks", [2, 5]))

    x0, x1 = 18.0, 110.0
    tw = (x1 - x0) / n_tok
    seq_y = 88.0
    th = 13.0

    els: List[str] = []
    tok_centers: List[Tuple[float, float]] = []
    unmasked_rects = []
    for i in range(n_tok):
        x = x0 + i * tw + 0.9
        w = tw - 1.8
        cx = x + w * 0.5
        tok_centers.append((cx, seq_y))
        if i not in mask_positions:
            unmasked_rects.append((x, seq_y, w, th))

    # Bidirectional context attention arcs flowing into masked slots
    arc_cmds = []
    for m_i in mask_positions:
        mx = tok_centers[m_i][0]
        for j in range(n_tok):
            if j in mask_positions:
                continue
            if abs(j - m_i) <= 3 or (j + idx) % 3 == 0:
                jx = tok_centers[j][0]
                h_arc = 14.0 + 5.2 * abs(j - m_i)
                cy = clamp(seq_y - h_arc, 46.0, 84.0)
                arc_cmds.append(f"M {fmt(jx)} {fmt(seq_y)} Q {fmt(0.5 * (jx + mx))} {fmt(cy)} {fmt(mx)} {fmt(seq_y)}")
    if arc_cmds:
        els.append(path(" ".join(arc_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    # Sequence strip: unmasked solid, masked dashed accent
    els.append(path(batch_rects_d(unmasked_rects), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Bottom sequence property ticks
    bar_rects = []
    for i in range(n_tok):
        x = x0 + i * tw + 2.0
        bh = 3.0 + 4.5 * r.random()
        bar_rects.append((x, seq_y + th + 2.5, tw - 4.0, bh))
    els.append(path(batch_rects_d(bar_rects), fill=ter["tint"], stroke=ter["stroke"], sw=0.85, role="detail"))

    # Masked boxes + top probability distribution recovery histograms
    for m_i in mask_positions:
        mx = x0 + m_i * tw + 0.9
        mw = tw - 1.8
        mcx = mx + mw * 0.5
        els.append(rect(mx, seq_y, mw, th, rx=1.8, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(line(mx + 2.2, seq_y + th * 0.5, mx + mw - 2.2, seq_y + th * 0.5, stroke=acc["shade"], sw=1.1, role="detail", dash="2,1.5"))

        # Vertical prediction arrow to softmax logit cluster at top
        box_w = 22.0
        bx = clamp(mcx - box_w * 0.5, 18.0, 110.0 - box_w)
        by = 19.0
        bh = 22.0
        els.append(path(arrow_d(mcx, 54.0, bx + box_w * 0.5, by + bh + 1.5, 3.2), fill="none", stroke=acc["stroke"], sw=1.25, role="contour"))
        els.append(rect(bx, by, box_w, bh, rx=2.4, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
        # 5 amino-acid logit probability bars inside box
        n_aa = 5
        bw = (box_w - 4.0) / n_aa
        peak_k = (m_i + idx) % n_aa
        for k in range(n_aa):
            prob = 0.85 if k == peak_k else (0.18 + 0.30 * r.random())
            pbh = prob * (bh - 5.0)
            els.append(
                rect(
                    bx + 2.0 + k * bw + 0.5,
                    by + bh - 2.0 - pbh,
                    bw - 1.0,
                    pbh,
                    rx=0.5,
                    fill=acc["base"] if k == peak_k else p["base"],
                    stroke="none",
                )
            )
    return els


def arch_autoregressive_seq_gen(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """5. Autoregressive causal sequence generation with KV-cache, prefix-LM & sampling modes."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"ar_gen_{idx}")
    n_steps = int(params.get("steps", 6))
    temp = float(params.get("temp", 0.8))
    variant = idx % 5  # 0=standard causal, 1=prefix_lm, 2=sliding_win, 3=beam_branch, 4=draft_verify

    # Top-left: Causal lower-triangular mask grid (size/mode varies structurally)
    gx0, gy0 = 18.0, 18.0
    gsize = 42.0 + (idx % 3) * 2.5
    gc = gsize / n_steps
    low_c, hi_c = [], []
    win = max(2, n_steps // 2)
    for row in range(n_steps):
        for col in range(n_steps):
            if variant == 1:
                # Prefix-LM: first 2 tokens bidirectional, rest causal
                if col > row and col >= 2:
                    continue
            elif variant == 2:
                # Sliding-window causal
                if col > row or (row - col) > win:
                    continue
            else:
                if col > row:
                    continue
            x = gx0 + col * gc + 0.55
            y = gy0 + row * gc + 0.55
            w = gc - 1.1
            if col == row or (variant == 1 and row < 2 and col < 2) or (row - col == 1 and (row + idx) % 2 == 0):
                hi_c.append((x, y, w, w))
            else:
                low_c.append((x, y, w, w))

    els: List[str] = [
        rect(gx0 - 1.0, gy0 - 1.0, gsize + 2.0, gsize + 2.0, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour")
    ]
    if low_c:
        els.append(path(batch_rects_d(low_c), fill=p["tint"], stroke="none"))
    if hi_c:
        els.append(path(batch_rects_d(hi_c), fill=p["base"], stroke="none"))
    els.append(line(gx0, gy0, gx0 + gsize, gy0 + gsize, stroke=p["stroke"], sw=1.05, role="detail", dash="2.5,2"))

    # Top-right: KV-cache stacked memory tensor & top-p/top-k sampling distribution
    kx0 = gx0 + gsize + 9.0
    kw = 110.0 - kx0
    ky0, kh = 18.0, gsize
    els.append(rect(kx0, ky0, kw, kh, rx=2.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
    n_kv = 3 + (idx % 3)  # 3, 4, or 5 KV cache layers
    kv_bars = []
    kv_step = 18.0 / n_kv
    for li in range(n_kv):
        lw = 9.0 + (li + 1) * ((kw - 13.0) / n_kv) + r.uniform(-2.0, 2.0)
        kv_bars.append((kx0 + 3.0, ky0 + 3.2 + li * kv_step, clamp(lw, 7.0, kw - 6.5), max(2.2, kv_step - 1.8)))
    els.append(path(batch_rects_d(kv_bars), fill=ter["base"], stroke=ter["stroke"], sw=0.85, role="detail"))

    # Top-p / Top-k nucleus sampling bars in lower half of right box
    n_cand = 5 + (idx % 3)  # 5, 6, or 7 candidate bars
    cbw = (kw - 7.0) / n_cand
    probs = sorted([math.exp(-temp * (k * 0.65 + r.uniform(0.0, 0.35))) for k in range(n_cand)], reverse=True)
    pmax = max(probs) or 1.0
    nuc_cut = max(2, min(n_cand - 1, int(round(3.6 / max(0.45, temp)))))
    for k, pr in enumerate(probs):
        bh = 2.5 + (pr / pmax) * (kh * 0.32)
        in_nuc = k < nuc_cut
        els.append(
            rect(
                kx0 + 3.5 + k * cbw + 0.4,
                ky0 + kh - 3.0 - bh,
                cbw - 0.8,
                bh,
                rx=0.4,
                fill=acc["base"] if in_nuc else p["tint"],
                stroke=acc["stroke"] if in_nuc else p["shade"],
                sw=0.85,
                role="detail",
            )
        )
    # Cutoff line separating nucleus / top-k from truncated tail
    cut_x = kx0 + 3.5 + nuc_cut * cbw
    els.append(line(cut_x, ky0 + kh * 0.56, cut_x, ky0 + kh - 2.0, stroke=acc["stroke"], sw=1.0, role="detail", dash="2,1.5"))

    # Connector arrow between causal mask and sampling head
    els.append(path(arrow_d(gx0 + gsize + 1.5, gy0 + kh * 0.5, kx0 - 1.5, ky0 + kh * 0.5, 3.2), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Bottom autoregressive token sequence stream (5..7 tokens, prompt vs generated split)
    n_tok_bot = 5 + (idx % 3)
    n_gen = 1 + ((idx // 3) % 2)  # 1 or 2 newly generated accent tokens
    sy = 85.0 + (idx % 3 - 1) * 2.5
    gap = 3.0
    tw = (92.0 - gap * (n_tok_bot - 1)) / n_tok_bot
    gen_rects = []
    step_arrows = []
    for i in range(n_tok_bot):
        tx = 18.0 + i * (tw + gap)
        th_i = 15.0 if i < n_tok_bot - n_gen else 17.5
        ty_i = sy + (17.5 - th_i) * 0.5
        if i < n_tok_bot - 1:
            arc_h = 9.0 + ((i + idx) % 3) * 3.8
            step_arrows.append(curved_arrow_d(tx + tw * 0.5, ty_i - 1.0, tx + tw + gap * 0.5, ty_i - arc_h, tx + tw + gap + tw * 0.5, ty_i - 1.5, 2.7))
        if i < n_tok_bot - n_gen:
            gen_rects.append((tx, ty_i, tw, th_i))
        else:
            els.append(rect(tx, ty_i, tw, th_i, rx=2.2, fill=acc["base"], stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(path(batch_rects_d(gen_rects), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path(" ".join(step_arrows), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
    # Feedback loop arrow from sampled token up to KV-cache
    last_cx = 18.0 + (n_tok_bot - 1) * (tw + gap) + tw * 0.5
    els.append(path(curved_arrow_d(last_cx, sy, 109.0, 70.0, kx0 + kw * 0.65, ky0 + kh + 1.5, 3.0), fill="none", stroke=ter["stroke"], sw=1.2, role="detail", dash="2.8,2"))
    return els


def arch_lora_adapter_finetune(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """6. Foundation Model LoRA / DoRA / QLoRA / Prefix Adapter Low-Rank Fine-Tuning."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    rank_w = float(params.get("rank_w", 9.0))
    n_heads = int(params.get("heads", 3))
    adapter_style = params.get("style", "lora")
    sub_mode = idx % 5  # distinct structural motifs across variants

    els: List[str] = []
    # Frozen pretrained weight matrix W_0 (left block with varied quantization / hatch pattern)
    wx = 19.0 + (idx % 3) * 1.5
    wy = 37.0 + ((idx // 3) % 3) * 1.5
    ww = 33.0 - (idx % 2) * 2.0
    wh = 46.0 - ((idx // 2) % 2) * 2.5
    els.append(rect(wx, wy, ww, wh, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    if sub_mode == 2:
        # 4-bit quantized block grid inside W_0 (QLoRA)
        q_cells = []
        for qr in range(4):
            for qc in range(3):
                if (qr + qc + idx) % 2 == 0:
                    q_cells.append((wx + 3.5 + qc * 8.5, wy + 4.5 + qr * 9.5, 6.8, 7.2))
        els.append(path(batch_rects_d(q_cells), fill=p["base"], stroke=p["shade"], sw=0.8, role="detail"))
    else:
        n_hatch = 4 + (idx % 3)
        hatch = []
        for k in range(n_hatch):
            off = 5.5 + k * ((wh - 11.0) / max(1, n_hatch - 1))
            if sub_mode == 3:
                hatch.append((wx + 3.0, wy + off, wx + ww - 3.0, clamp(wy + off - 4.0, wy + 2.0, wy + wh - 2.0)))
            else:
                hatch.append((wx + 3.0, wy + off, wx + ww - 3.0, wy + off))
        els.append(path(batch_segments_d(hatch), fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3,2"))
    # Frozen lock glyph inside W0 (shifted by sub_mode)
    lx = wx + ww * 0.5 - 5.0
    ly = wy + wh * (0.42 if sub_mode != 4 else 0.30)
    els.append(rect(lx, ly, 10.0, 9.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(path(f"M {fmt(lx + 2.2)} {fmt(ly)} C {fmt(lx + 2.2)} {fmt(ly - 5.5)} {fmt(lx + 7.8)} {fmt(ly - 5.5)} {fmt(lx + 7.8)} {fmt(ly)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    # Right parallel Low-Rank Adapter (LoRA hourglass, Prefix strips, Dual Q/V bottleneck, or DoRA norm-dir)
    ax_c = 85.0 - (idx % 3) * 1.5
    a_top = wy + 1.0
    a_mid = wy + wh * 0.5
    a_bot = wy + wh - 1.0
    hw_out = 15.5 + (idx % 3) * 1.5
    hw_in = clamp(rank_w * 0.62, 3.0, 10.2)
    if adapter_style == "prefix":
        n_strips = 3 + (idx % 2)
        sh = (wh - 4.0 - (n_strips - 1) * 3.0) / n_strips
        for si in range(n_strips):
            sy_s = a_top + si * (sh + 3.0)
            sw_s = (hw_out * 2.0) if si % 2 == 0 else ((hw_in + 4.0) * 2.0)
            els.append(rect(ax_c - sw_s * 0.5, sy_s, sw_s, sh, rx=2.2, fill=acc["base"] if si == 1 else acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
    elif sub_mode == 1:
        # Dual parallel low-rank bottleneck columns (e.g. W_Q + W_V adapters)
        for dx_col, cp in ((-9.0, acc), (9.0, ter)):
            cx_c = ax_c + dx_col
            poly_b = [(cx_c - 7.5, a_top), (cx_c + 7.5, a_top), (cx_c + 3.2, a_mid - 1.8), (cx_c - 3.2, a_mid - 1.8)]
            poly_a = [(cx_c - 3.2, a_mid + 1.8), (cx_c + 3.2, a_mid + 1.8), (cx_c + 7.5, a_bot), (cx_c - 7.5, a_bot)]
            els.append(polygon(poly_b, fill=cp["tint"], stroke=cp["stroke"], sw=1.25, role="contour"))
            els.append(polygon(poly_a, fill=cp["base"], stroke=cp["stroke"], sw=1.25, role="contour"))
    else:
        # Standard LoRA B (top trapezoid) & A (bottom trapezoid) + rank core + optional DoRA magnitude bar
        poly_b = [
            (ax_c - hw_out, a_top),
            (ax_c + hw_out, a_top),
            (ax_c + hw_in, a_mid - 2.2),
            (ax_c - hw_in, a_mid - 2.2),
        ]
        poly_a = [
            (ax_c - hw_in, a_mid + 2.2),
            (ax_c + hw_in, a_mid + 2.2),
            (ax_c + hw_out, a_bot),
            (ax_c - hw_out, a_bot),
        ]
        els.append(polygon(poly_b, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(polygon(poly_a, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(rect(ax_c - hw_in, a_mid - 2.2, hw_in * 2.0, 4.4, rx=1.0, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        if sub_mode == 4:
            # Magnitude scaling side vector (DoRA / rsLoRA)
            els.append(rect(clamp(ax_c + hw_out + 2.5, 96.0, 106.0), a_top + 4.0, 4.5, wh - 10.0, rx=1.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))

    # Bottom input representation bar splitting to W0 and Adapter A
    in_w = 54.0 + (idx % 4) * 5.0
    in_x = 64.0 - in_w * 0.5
    els.append(rect(in_x, 96.0, in_w, 10.5, rx=2.8, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    split_d = (
        arrow_d(in_x + in_w * 0.28, 96.0, wx + ww * 0.5, wy + wh + 1.2, 3.2)
        + " "
        + arrow_d(in_x + in_w * 0.72, 96.0, ax_c, a_bot + 1.2, 3.2)
    )
    els.append(path(split_d, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    # Top fusion (+) node feeding into N downstream task heads
    fy = 24.0
    fx = 58.0 + (idx % 3) * 3.0
    merge_d = (
        arrow_d(wx + ww * 0.5, wy - 1.0, fx - 5.5, fy + 3.0, 3.0)
        + " "
        + arrow_d(ax_c, a_top - 1.0, fx + 5.5, fy + 3.0, 3.0)
    )
    els.append(path(merge_d, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(fx, fy, 5.2, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(fx - 2.4)} {fmt(fy)} L {fmt(fx + 2.4)} {fmt(fy)} M {fmt(fx)} {fmt(fy - 2.4)} L {fmt(fx)} {fmt(fy + 2.4)}", fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))

    # Downstream task head capsules at top-left / top-right (distinct positions per n_heads & idx)
    slot_pool = [18.0, 34.0, 74.0, 92.0]
    chosen = slot_pool[:n_heads] if (idx % 2 == 0) else list(reversed(slot_pool))[:n_heads]
    for hi, hx in enumerate(chosen):
        hp = [p, acc, ter, p][hi % 4]
        hw_h = 14.0 + ((idx + hi) % 2) * 3.0
        els.append(rect(clamp(hx, 18.0, 110.0 - hw_h), 17.5 + (hi % 2) * 2.0, hw_h, 9.5, rx=2.2, fill=hp["tint"], stroke=hp["stroke"], sw=1.15, role="detail"))
    return els


def arch_msa_coevolution_arcs(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """7. Multiple Sequence Alignment (MSA) stacked homologous rows & co-evolutionary coupling arcs."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"msa_coev_{idx}")
    n_rows = int(params.get("rows", 5))
    n_cols = int(params.get("cols", 10))
    couplings = list(params.get("couplings", [(1, 7), (2, 8), (4, 9)]))

    x0, y0, x1 = 18.0, 52.0, 110.0
    cw = (x1 - x0) / n_cols
    rh = 7.8

    coupled_cols = {c for pair in couplings for c in pair}
    t_cons, t_var, t_acc = [], [], []
    gap_segs = []
    for ri in range(n_rows):
        ry = y0 + ri * (rh + 1.4)
        for ci in range(n_cols):
            cx = x0 + ci * cw + 0.7
            w = cw - 1.4
            is_gap = (ri > 0) and (ci not in coupled_cols) and (r.random() < 0.14)
            if is_gap:
                gap_segs.append((cx + 1.0, ry + rh * 0.5, cx + w - 1.0, ry + rh * 0.5))
            elif ci in coupled_cols:
                t_acc.append((cx, ry, w, rh))
            elif (ci + idx) % 3 == 0 or (ri == 0 and ci % 2 == 0):
                t_cons.append((cx, ry, w, rh))
            else:
                t_var.append((cx, ry, w, rh))

    els: List[str] = []
    # Co-evolutionary DCA coupling arcs above the MSA
    for k, (c1, c2) in enumerate(couplings):
        c1 = c1 % n_cols
        c2 = c2 % n_cols
        if c1 == c2:
            c2 = (c1 + 3) % n_cols
        xa = x0 + (c1 + 0.5) * cw
        xb = x0 + (c2 + 0.5) * cw
        span = abs(xb - xa)
        peak_y = clamp(y0 - 12.0 - span * 0.42 - k * 3.2, 18.0, y0 - 8.0)
        ap = acc if k == 0 else (ter if k == 1 else p)
        els.append(
            path(
                f"M {fmt(xa)} {fmt(y0 - 1.0)} Q {fmt(0.5 * (xa + xb))} {fmt(peak_y)} {fmt(xb)} {fmt(y0 - 1.0)}",
                fill="none",
                stroke=ap["stroke"],
                sw=1.55 if k == 0 else 1.25,
                role="contour" if k == 0 else "detail",
            )
        )
        els.append(circle(xa, y0 - 1.5, 2.0, fill=ap["base"], stroke=ap["stroke"], sw=0.9, role="detail"))
        els.append(circle(xb, y0 - 1.5, 2.0, fill=ap["base"], stroke=ap["stroke"], sw=0.9, role="detail"))

    # MSA cells
    if t_var:
        els.append(path(batch_rects_d(t_var), fill=p["tint"], stroke=p["shade"], sw=0.8, role="detail"))
    if t_cons:
        els.append(path(batch_rects_d(t_cons), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    if t_acc:
        els.append(path(batch_rects_d(t_acc), fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
    if gap_segs:
        els.append(path(batch_segments_d(gap_segs), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    # Conservation / column entropy bars below MSA
    by_base = y0 + n_rows * (rh + 1.4) + 12.0
    by_base = clamp(by_base, 98.0, 110.0)
    cons_bars = []
    for ci in range(n_cols):
        h = (9.5 if ci in coupled_cols else (6.5 if (ci + idx) % 3 == 0 else 3.2 + 3.0 * r.random()))
        cons_bars.append((x0 + ci * cw + 1.3, by_base - h, cw - 2.6, h))
    els.append(path(batch_rects_d(cons_bars), fill=ter["base"], stroke=ter["stroke"], sw=0.85, role="detail"))
    els.append(line(x0, by_base, x1, by_base, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def arch_contact_distogram_map(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """8. 2D residue contact & distogram heatmap with secondary-structure streaks & distance histogram."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"contact_{idx}")
    n = int(params.get("n", 9))
    fold = params.get("fold", "alpha_beta")

    mx0, my0, msize = 18.0, 22.0, 68.0
    cell = msize / n
    c_far, c_med, c_near, c_contact = [], [], [], []
    focal = (1, n - 2)

    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            x = mx0 + j * cell + 0.55
            y = my0 + i * cell + 0.55
            w = cell - 1.1
            is_c = False
            is_n = False
            is_m = False
            if d == 0:
                is_n = True
            elif fold == "all_alpha":
                is_c = d <= 2 or (abs(i - (n - 1 - j)) <= 1 and i in (1, 2, n - 3, n - 2))
                is_m = d == 3
            elif fold == "antiparallel_beta":
                is_c = abs(i + j - (n - 1)) <= 0 and d >= 2
                is_n = d == 1 or abs(i + j - (n - 1)) == 1
                is_m = d == 2
            elif fold == "parallel_beta":
                off = n // 2
                is_c = abs(abs(i - j) - off) == 0
                is_n = d == 1 or abs(abs(i - j) - off) == 1
                is_m = d == 2
            elif fold == "two_domain":
                half = n // 2
                same = (i < half) == (j < half)
                is_c = same and (d <= 2 or abs(i + j - (half - 1 if i < half else n + half - 1)) == 0)
                is_n = same and d <= 3
                is_m = not same and r.random() < 0.15
            else:  # alpha_beta mixed
                is_c = (d <= 1 and i < n // 2) or (abs(i + j - (n - 1)) == 0 and d >= 3) or (i == 1 and j == n - 2) or (j == 1 and i == n - 2)
                is_n = d == 2 or (abs(i + j - (n - 1)) == 1 and d >= 3)
                is_m = d == 3 or (r.random() < 0.14)

            if is_c:
                c_contact.append((x, y, w, w))
                if i < j and d >= 3:
                    focal = (i, j)
            elif is_n:
                c_near.append((x, y, w, w))
            elif is_m:
                c_med.append((x, y, w, w))
            else:
                c_far.append((x, y, w, w))

    els: List[str] = [
        rect(mx0 - 1.2, my0 - 1.2, msize + 2.4, msize + 2.4, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour")
    ]
    if c_far:
        els.append(path(batch_rects_d(c_far), fill=p["tint"], stroke="none"))
    if c_med:
        els.append(path(batch_rects_d(c_med), fill=p["base"], stroke="none"))
    if c_near:
        els.append(path(batch_rects_d(c_near), fill=p["shade"], stroke="none"))
    if c_contact:
        els.append(path(batch_rects_d(c_contact), fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))

    # Diagonal line
    els.append(line(mx0, my0, mx0 + msize, my0 + msize, stroke=p["stroke"], sw=1.05, role="detail", dash="2.5,2"))

    # Focal cell callout linking to right-side distogram probability bars
    fi, fj = focal
    # Shift focal residue pair meaningfully across variants sharing a fold
    if (idx % 3) == 1 and n >= 6:
        fi, fj = max(0, min(n - 2, 1 + (idx % (n - 3)))), min(n - 1, n - 1 - (idx % 2))
    fx = mx0 + (fj + 0.5) * cell
    fy = my0 + (fi + 0.5) * cell
    els.append(circle(fx, fy, 2.8, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.2, role="detail"))

    dx0, dy0, dw, dh = 92.0, 24.0 + (idx % 3) * 3.0, 18.0, 60.0 - (idx % 3) * 4.0
    els.append(line(fx + 2.8, fy, dx0, dy0 + dh * 0.32, stroke=acc["stroke"], sw=1.05, role="detail", dash="2.5,1.8"))
    els.append(rect(dx0, dy0, dw, dh, rx=2.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    n_bins = 7 + (idx % 3)  # 7, 8, or 9 distogram bins
    peak_bin = 1 + (idx % (n_bins - 2))
    bimodal = (idx % 4 == 2)
    b_rects = []
    for bi in range(n_bins):
        val = math.exp(-0.65 * ((bi - peak_bin) ** 2))
        if bimodal:
            val = max(val, 0.75 * math.exp(-0.75 * ((bi - (n_bins - 2)) ** 2)))
        bw = 2.4 + val * (dw - 5.0)
        by = dy0 + 3.0 + bi * ((dh - 6.0) / n_bins)
        b_rects.append((dx0 + 2.0, by + 0.6, bw, (dh - 6.0) / n_bins - 1.2))
    els.append(path(batch_rects_d(b_rects), fill=ter["base"], stroke=ter["stroke"], sw=0.8, role="detail"))

    # Bottom secondary-structure strip tailored to fold + variant
    split_f = 0.34 + (idx % 4) * 0.08
    if fold == "all_alpha":
        els.append(rect(mx0, 96.0, msize * split_f, 7.0, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(mx0 + msize * (split_f + 0.12), 96.0, msize * (0.88 - split_f), 7.0, rx=3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    elif fold in ("antiparallel_beta", "parallel_beta"):
        els.append(polygon(beta_strand_poly(mx0, 99.5, mx0 + msize * split_f, 99.5, 2.4, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        if fold == "antiparallel_beta":
            els.append(polygon(beta_strand_poly(mx0 + msize * 0.96, 99.5, mx0 + msize * (split_f + 0.10), 99.5, 2.4, 5.5), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        else:
            els.append(polygon(beta_strand_poly(mx0 + msize * (split_f + 0.10), 99.5, mx0 + msize * 0.96, 99.5, 2.4, 5.5), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    else:
        els.append(rect(mx0, 96.0, msize * split_f, 7.0, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon(beta_strand_poly(mx0 + msize * (split_f + 0.09), 99.5, mx0 + msize * 0.96, 99.5, 2.4, 5.5), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    return els


def arch_evoformer_triangle_block(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """9. Evoformer dual MSA + Pair representation block with triangular multiplicative update."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    tri_mode = params.get("tri_mode", "outgoing")
    r = rng_for(f"evof_{idx}")
    layout_v = idx % 5  # distinct structural proportions & block geometries

    els: List[str] = []
    # Left track: MSA Representation stack (varying rows/cols and dimensions)
    mx = 18.0
    mw = 28.0 + (idx % 3) * 3.5
    mh = 52.0 + ((idx // 3) % 3) * 4.0
    my = 64.0 - mh * 0.5
    els.append(rect(mx, my, mw, mh, rx=3.2, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    msa_rows = 4 + (idx % 3)  # 4, 5, or 6 MSA rows
    msa_cols = 3 + ((idx // 3) % 3)  # 3, 4, or 5 residue columns
    cw_m = (mw - 6.0) / msa_cols
    rh_m = (mh - 8.0) / msa_rows
    msa_cells = []
    for ri in range(msa_rows):
        for ci in range(msa_cols):
            if (ri * 3 + ci * 2 + idx) % 3 != 0:
                msa_cells.append((mx + 3.0 + ci * cw_m + 0.5, my + 4.0 + ri * rh_m + 0.5, cw_m - 1.0, rh_m - 1.4))
    els.append(path(batch_rects_d(msa_cells), fill=p["base"], stroke="none"))

    # Right track: Pair Representation z_ij matrix with explicit triangle update (i, k, j)
    ps = 44.0 + ((idx + 1) % 3) * 2.5
    px = 110.0 - ps
    py = 64.0 - ps * 0.5
    els.append(rect(px, py, ps, ps, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    gn = 4 + (idx % 3)  # 4x4, 5x5, or 6x6 pair grid
    gc = (ps - 4.0) / gn
    g_cells = []
    for ri in range(gn):
        for ci in range(gn):
            if abs(ri - ci) <= 1 or (ri * 2 + ci + idx) % 4 == 0:
                g_cells.append((px + 2.0 + ci * gc + 0.5, py + 2.0 + ri * gc + 0.5, gc - 1.0, gc - 1.0))
    els.append(path(batch_rects_d(g_cells), fill=p["tint"], stroke="none"))

    # Explicit Triangle Update vertices (i, j, k) with genuine angular/vertex variation
    ang0 = math.radians(-135.0 + (idx % 7) * 24.0)
    cx_t, cy_t = px + ps * 0.5, py + ps * 0.5
    rad_t = ps * 0.34
    if tri_mode == "outgoing":
        vi = (cx_t + rad_t * math.cos(ang0), cy_t + rad_t * math.sin(ang0))
        vj = (cx_t + rad_t * math.cos(ang0 + 2.15), cy_t + rad_t * math.sin(ang0 + 2.15))
        vk = (cx_t + rad_t * math.cos(ang0 + 4.25), cy_t + rad_t * math.sin(ang0 + 4.25))
        tri_d = arrow_d(vi[0], vi[1], vk[0], vk[1], 3.2) + " " + arrow_d(vj[0], vj[1], vk[0], vk[1], 3.2)
    elif tri_mode == "incoming":
        vi = (cx_t + rad_t * math.cos(ang0 + 0.4), cy_t + rad_t * math.sin(ang0 + 0.4))
        vj = (cx_t + rad_t * math.cos(ang0 + 2.5), cy_t + rad_t * math.sin(ang0 + 2.5))
        vk = (cx_t + rad_t * math.cos(ang0 + 4.6), cy_t + rad_t * math.sin(ang0 + 4.6))
        tri_d = arrow_d(vk[0], vk[1], vi[0], vi[1], 3.2) + " " + arrow_d(vk[0], vk[1], vj[0], vj[1], 3.2)
    else:
        vi = (cx_t + rad_t * math.cos(ang0 + 0.8), cy_t + rad_t * math.sin(ang0 + 0.8))
        vj = (cx_t + rad_t * math.cos(ang0 + 2.9), cy_t + rad_t * math.sin(ang0 + 2.9))
        vk = (cx_t + rad_t * math.cos(ang0 + 5.0), cy_t + rad_t * math.sin(ang0 + 5.0))
        tri_d = arrow_d(vi[0], vi[1], vk[0], vk[1], 3.2) + " " + arrow_d(vk[0], vk[1], vj[0], vj[1], 3.2)

    els.append(polygon([vi, vj, vk], fill=acc["tint"], stroke="none"))
    els.append(path(tri_d, fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(path(arrow_d(vi[0], vi[1], vj[0], vj[1], 3.2), fill="none", stroke=ter["stroke"], sw=1.45, role="contour", dash="2.8,1.8"))
    for vx, vy, vp in ((vi[0], vi[1], p), (vj[0], vj[1], ter), (vk[0], vk[1], acc)):
        els.append(circle(vx, vy, 2.7, fill=vp["base"], stroke=vp["stroke"], sw=1.05, role="detail"))

    # Top Outer-Product-Mean bridge (MSA -> Pair) and Bottom Pair-Bias bridge (Pair -> MSA)
    bridge_x = 0.5 * (mx + mw + px) + (layout_v - 2) * 3.2
    els.append(path(curved_arrow_d(mx + mw * 0.5, my - 1.5, bridge_x, 17.5, px + ps * 0.45, py - 1.5, 3.4), fill="none", stroke=acc["stroke"], sw=1.4, role="contour"))
    els.append(path(curved_arrow_d(px + ps * 0.45, py + ps + 1.5, bridge_x, 108.5, mx + mw * 0.5, my + mh + 1.5, 3.4), fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
    # Outer-product / recycling nodes with count varying by layout_v
    if layout_v in (0, 2, 4):
        els.append(circle(bridge_x, 22.0, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(circle(bridge_x, 104.0, 3.2, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    else:
        els.append(rect(bridge_x - 4.5, 19.0, 9.0, 6.0, rx=1.8, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(rect(bridge_x - 4.5, 101.0, 9.0, 6.0, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    return els


def arch_axial_msa_attention(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """10. Axial Row-Wise (intra-sequence) and Column-Wise (phylogenetic) MSA attention."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"axial_{idx}")
    n_rows = int(params.get("rows", 5))
    n_cols = int(params.get("cols", 7))
    f_row = int(params.get("f_row", 2)) % n_rows
    f_col = int(params.get("f_col", 3)) % n_cols

    gx0, gy0, gw, gh = 24.0, 34.0, 74.0, 56.0
    cw, ch = gw / n_cols, gh / n_rows

    bg_cells, row_cells, col_cells = [], [], []
    for ri in range(n_rows):
        for ci in range(n_cols):
            x = gx0 + ci * cw + 0.8
            y = gy0 + ri * ch + 0.8
            w, h = cw - 1.6, ch - 1.6
            if ri == f_row and ci == f_col:
                continue
            elif ri == f_row:
                row_cells.append((x, y, w, h))
            elif ci == f_col:
                col_cells.append((x, y, w, h))
            else:
                bg_cells.append((x, y, w, h))

    els: List[str] = [
        rect(gx0 - 1.2, gy0 - 1.2, gw + 2.4, gh + 2.4, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour")
    ]
    if bg_cells:
        els.append(path(batch_rects_d(bg_cells), fill=p["tint"], stroke="none"))
    if row_cells:
        els.append(path(batch_rects_d(row_cells), fill=acc["tint"], stroke=acc["shade"], sw=0.9, role="detail"))
    if col_cells:
        els.append(path(batch_rects_d(col_cells), fill=ter["tint"], stroke=ter["shade"], sw=0.9, role="detail"))

    # Focal intersecting token cell
    fx = gx0 + f_col * cw + 0.6
    fy = gy0 + f_row * ch + 0.6
    els.append(rect(fx, fy, cw - 1.2, ch - 1.2, rx=1.4, fill=acc["base"], stroke=acc["stroke"], sw=1.45, role="contour"))

    # Top row-attention arcs radiating from focal column
    fcx = gx0 + (f_col + 0.5) * cw
    top_arcs = []
    for ci in range(n_cols):
        if ci == f_col:
            continue
        tx = gx0 + (ci + 0.5) * cw
        h_a = 7.0 + 3.2 * abs(ci - f_col)
        top_arcs.append(f"M {fmt(fcx)} {fmt(gy0 - 1.5)} Q {fmt(0.5 * (fcx + tx))} {fmt(clamp(gy0 - h_a, 18.0, gy0 - 5.0))} {fmt(tx)} {fmt(gy0 - 1.5)}")
    els.append(path(" ".join(top_arcs), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))

    # Right column-attention arcs radiating from focal row
    fcy = gy0 + (f_row + 0.5) * ch
    side_arcs = []
    for ri in range(n_rows):
        if ri == f_row:
            continue
        ty = gy0 + (ri + 0.5) * ch
        w_a = 6.0 + 2.8 * abs(ri - f_row)
        side_arcs.append(f"M {fmt(gx0 + gw + 1.5)} {fmt(fcy)} Q {fmt(clamp(gx0 + gw + w_a, gx0 + gw + 4.0, 111.0))} {fmt(0.5 * (fcy + ty))} {fmt(gx0 + gw + 1.5)} {fmt(ty)}")
    els.append(path(" ".join(side_arcs), fill="none", stroke=ter["stroke"], sw=1.15, role="detail"))

    # Bottom conservation summary bars
    bot_bars = []
    for ci in range(n_cols):
        bh = 9.0 if ci == f_col else 3.5 + 5.5 * r.random()
        bot_bars.append((gx0 + ci * cw + 1.6, 108.0 - bh, cw - 3.2, bh))
    els.append(path(batch_rects_d(bot_bars), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


def arch_phylogenetic_fitness_tree(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """11. Rooted evolutionary phylogenetic tree feeding into PLM sequence fitness bars."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"phylo_{idx}")
    n_leaves = int(params.get("leaves", 6))
    y_top, y_bot = 22.0, 104.0
    leaf_ys = [y_top + (y_bot - y_top) * i / (n_leaves - 1) for i in range(n_leaves)]
    x_root, x_leaf = 18.0, 68.0

    # Build clean binary cladogram recursively
    segs: List[Tuple[float, float, float, float]] = []
    internal_nodes: List[Tuple[float, float]] = []

    def build_node(ys: List[float], depth: int, x_par: float) -> float:
        if len(ys) == 1:
            segs.append((x_par, ys[0], x_leaf, ys[0]))
            return ys[0]
        split = max(1, min(len(ys) - 1, len(ys) // 2 + ((idx + depth) % 2 if len(ys) > 3 else 0)))
        x_cur = clamp(x_root + (x_leaf - x_root) * (depth / 4.2) + r.uniform(-2.5, 2.5), x_par + 6.0, x_leaf - 8.0)
        y_l = build_node(ys[:split], depth + 1, x_cur)
        y_r = build_node(ys[split:], depth + 1, x_cur)
        y_mid = 0.5 * (y_l + y_r)
        segs.append((x_par, y_mid, x_cur, y_mid))
        segs.append((x_cur, y_l, x_cur, y_r))
        internal_nodes.append((x_cur, y_mid))
        return y_mid

    y_root = build_node(leaf_ys, 1, x_root)
    els: List[str] = [
        path(batch_segments_d(segs), fill="none", stroke=p["stroke"], sw=1.4, role="contour"),
        circle(x_root, y_root, 2.6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"),
        path(batch_circles_d(internal_nodes, 2.0), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"),
    ]

    # Leaf nodes + aligned evolutionary fitness / log-likelihood ratio bars (zero-centered at x_zero)
    x_zero = 88.0
    els.append(line(x_zero, y_top - 3.0, x_zero, y_bot + 3.0, stroke=p["shade"], sw=1.05, role="detail", dash="2.5,2"))
    pos_bars, neg_bars = [], []
    leaf_pts_pos, leaf_pts_neg = [], []
    bh = max(4.2, (y_bot - y_top) / n_leaves * 0.52)
    for li, ly in enumerate(leaf_ys):
        val = r.uniform(-14.0, 19.0)
        if li == (idx % n_leaves):
            val = abs(val) + 5.0
        if val >= 0:
            w = clamp(val, 4.0, 20.0)
            pos_bars.append((x_zero, ly - bh * 0.5, w, bh))
            leaf_pts_pos.append((x_leaf, ly))
        else:
            w = clamp(-val, 4.0, 15.0)
            neg_bars.append((x_zero - w, ly - bh * 0.5, w, bh))
            leaf_pts_neg.append((x_leaf, ly))

    if pos_bars:
        els.append(path(batch_rects_d(pos_bars), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    if neg_bars:
        els.append(path(batch_rects_d(neg_bars), fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
    if leaf_pts_pos:
        els.append(path(batch_circles_d(leaf_pts_pos, 2.3), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    if leaf_pts_neg:
        els.append(path(batch_circles_d(leaf_pts_neg, 2.3), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_se3_diffusion_trajectory(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """12. SE(3)-Equivariant Diffusion Denoising Trajectory: noise cloud -> proto-fold -> folded backbone."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"se3_diff_{idx}")
    fold_type = params.get("fold", "helix_bundle")

    # 3 crisp stage cards left -> right
    cards = [(17.0, 30.0, 26.0, 62.0), (51.0, 30.0, 26.0, 62.0), (85.0, 30.0, 26.0, 62.0)]
    els: List[str] = []
    for ci, (cx, cy, cw, ch) in enumerate(cards):
        els.append(
            rect(
                cx, cy, cw, ch, rx=3.5,
                fill=p["tint"] if ci < 2 else WHITE_LUMEN,
                stroke=p["shade"] if ci < 2 else p["stroke"],
                sw=1.2 if ci < 2 else 1.45,
                role="contour",
            )
        )

    # Reverse denoising score arrows between frames
    els.append(path(arrow_d(43.5, 61.0, 50.5, 61.0, 3.2) + " " + arrow_d(77.5, 61.0, 84.5, 61.0, 3.2), fill="none", stroke=acc["stroke"], sw=1.4, role="contour"))

    # Stage 1 (t = T): isotropic 3D Gaussian residue noise cloud + random orientation ticks
    n_pts = 9
    noise_pts = [(clamp(30.0 + r.gauss(0.0, 6.2), 20.5, 39.5), clamp(61.0 + r.gauss(0.0, 15.0), 35.0, 86.0)) for _ in range(n_pts)]
    noise_vecs = []
    for nx, ny in noise_pts[:5]:
        ang = r.uniform(0.0, 2.0 * math.pi)
        noise_vecs.append((nx, ny, nx + 4.2 * math.cos(ang), ny + 4.2 * math.sin(ang)))
    els.append(path(batch_segments_d(noise_vecs), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    els.append(path(batch_circles_d(noise_pts, 1.9), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Stage 2 (t = T/2): coalescing proto-fold backbone with residual score noise arrows
    mid_pts = []
    for k in range(8):
        u = k / 7.0
        mx = 64.0 + 7.5 * math.sin(2.4 * math.pi * u + idx * 0.4) + r.uniform(-1.5, 1.5)
        my = 37.0 + u * 48.0
        mid_pts.append((clamp(mx, 54.0, 74.0), clamp(my, 35.0, 87.0)))
    els.append(path(smooth_curve_d(mid_pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour", dash="3,1.8"))
    els.append(path(batch_circles_d(mid_pts, 1.8), fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))

    # Stage 3 (t = 0): crisp folded secondary-structure backbone
    if fold_type == "beta_hairpin":
        els.append(polygon(beta_strand_poly(92.0, 42.0, 92.0, 82.0, 2.4, 5.2), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(polygon(beta_strand_poly(104.0, 82.0, 104.0, 42.0, 2.4, 5.2), fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
        els.append(path(f"M 92 42 Q 98 33 104 42", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    elif fold_type == "tim_ring":
        h1 = helix_ribbon_pts(91.0, 40.0, 91.0, 82.0, 3.0, 2.5)
        els.append(path(curve_d(h1), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(beta_strand_poly(103.0, 42.0, 103.0, 82.0, 2.3, 5.0), fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
        els.append(path("M 91 40 Q 97 34 103 42", fill="none", stroke=ter["stroke"], sw=1.25, role="detail"))
    else:  # helix_bundle
        h1 = helix_ribbon_pts(92.0, 38.0, 92.0, 83.0, 3.2, 2.8 + (idx % 2) * 0.4)
        h2 = helix_ribbon_pts(104.0, 83.0, 104.0, 40.0, 3.0, 2.5)
        els.append(path(curve_d(h1), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(curve_d(h2), fill="none", stroke=acc["stroke"], sw=1.55, role="contour"))
        els.append(path("M 92 83 Q 98 89 104 83", fill="none", stroke=ter["stroke"], sw=1.25, role="detail"))

    # Bottom reverse-time denoising schedule progress bar (T -> 0)
    els.append(path(arrow_d(20.0, 103.0, 108.0, 103.0, 3.6), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    t_dots = [(30.0, 103.0), (64.0, 103.0), (98.0, 103.0)]
    els.append(path(batch_circles_d(t_dots, 2.5), fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    return els


def arch_ipa_rigid_frame_update(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """13. Invariant Point Attention (IPA) & Residue N-Ca-C rigid SE(3) frames with local triads."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"ipa_{idx}")
    n_frames = int(params.get("n_frames", 3))
    arc_curve = float(params.get("curve", 1.0))

    raw_cys: List[float] = []
    raw_xs: List[float] = []
    raw_angs: List[float] = []
    for i in range(n_frames):
        u = i / max(1, n_frames - 1)
        cx = 29.0 + u * 70.0
        cy = 60.0 - arc_curve * 22.0 * math.sin(math.pi * u) + r.uniform(-4.0, 4.0)
        ang = -0.5 + u * 1.1 + (idx % 5) * 0.16
        raw_xs.append(cx)
        raw_cys.append(cy)
        raw_angs.append(ang)
    # Dynamically center vertical span around y=58 so negative arc_curve stays balanced
    mid_y = 0.5 * (min(raw_cys) + max(raw_cys))
    y_shift = 56.0 - mid_y
    centers: List[Tuple[float, float, float]] = [
        (clamp(cx, 26.0, 102.0), clamp(cy + y_shift, 30.0, 82.0), ang)
        for cx, cy, ang in zip(raw_xs, raw_cys, raw_angs)
    ]

    els: List[str] = []
    # Smooth C-alpha backbone spline connecting rigid frames
    bb_pts = [(c[0], c[1]) for c in centers]
    els.append(path(smooth_curve_d(bb_pts), fill="none", stroke=p["shade"], sw=1.55, role="contour"))

    # Pairwise invariant 3D distance attention struts between frame query points
    q_pts: List[Tuple[float, float]] = []
    for cx, cy, ang in centers:
        q_pts.append((clamp(cx + 12.0 * math.cos(ang - 1.2)), clamp(cy + 12.0 * math.sin(ang - 1.2))))
    inv_segs = []
    for i in range(len(q_pts)):
        for j in range(i + 1, len(q_pts)):
            inv_segs.append((q_pts[i][0], q_pts[i][1], q_pts[j][0], q_pts[j][1]))
    if inv_segs:
        els.append(path(batch_segments_d(inv_segs), fill="none", stroke=ter["stroke"], sw=1.05, role="detail", dash="2.8,2"))

    # Draw N-Ca-C peptide plane triangles + orthogonal SE(3) rotation triads
    for fi, (cx, cy, ang) in enumerate(centers):
        fp = [p, acc, ter, p][fi % 4]
        v_ca = (cx, cy)
        v_n = (clamp(cx - 10.0 * math.cos(ang) - 4.0 * math.sin(ang)), clamp(cy - 10.0 * math.sin(ang) + 4.0 * math.cos(ang)))
        v_c = (clamp(cx + 10.0 * math.cos(ang) - 4.0 * math.sin(ang)), clamp(cy + 10.0 * math.sin(ang) + 4.0 * math.cos(ang)))
        els.append(polygon([v_n, v_ca, v_c], fill=fp["tint"], stroke=fp["stroke"], sw=1.35, role="contour"))
        ax1 = (cx + 13.0 * math.cos(ang), cy + 13.0 * math.sin(ang))
        ax2 = (cx - 13.0 * math.sin(ang), cy + 13.0 * math.cos(ang))
        triad = arrow_d(cx, cy, ax1[0], ax1[1], 2.9) + " " + arrow_d(cx, cy, ax2[0], ax2[1], 2.9)
        els.append(path(triad, fill="none", stroke=acc["stroke"] if fi == 1 else p["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, 2.5, fill=fp["base"], stroke=fp["stroke"], sw=1.0, role="detail"))

    # Invariant query points
    els.append(path(batch_circles_d(q_pts, 2.1), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    # Bottom SE(3) update residual arc
    els.append(path(curved_arrow_d(28.0, 96.0, 64.0, 106.0, 100.0, 96.0, 3.5), fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))
    return els


def arch_denovo_binder_docking(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """14. De novo designed miniprotein binder docking onto sculpted target receptor surface."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"binder_{idx}")
    binder_fold = params.get("fold", "miniprotein_3h")
    groove_depth = float(params.get("depth", 14.0)) + ((idx % 4) - 1.5) * 3.0
    tilt = float(params.get("tilt", 0.0)) + ((idx % 5) - 2) * 3.8
    surf_mode = idx % 3  # 0=central cleft, 1=asymmetric pocket, 2=broad saddle

    els: List[str] = []
    # Bottom sculpted target protein surface with varied concave binding groove
    cleft_x = clamp(64.0 + tilt * 0.7 + (8.0 if surf_mode == 1 else (-6.0 if surf_mode == 2 else 0.0)), 48.0, 80.0)
    y_rim_l = 70.0 + (4.0 if surf_mode == 1 else -2.0)
    y_rim_r = 70.0 + (-3.0 if surf_mode == 1 else 3.0)
    g_pts = [
        (18.0, 106.0),
        (18.0, y_rim_l),
        (34.0, y_rim_l - 4.0),
        (cleft_x - 16.0, 73.0 + groove_depth * 0.55),
        (cleft_x, clamp(75.0 + groove_depth, 80.0, 96.0)),
        (cleft_x + 16.0, 73.0 + groove_depth * 0.5),
        (94.0, y_rim_r - 3.0),
        (110.0, y_rim_r),
        (110.0, 106.0),
    ]
    els.append(path(smooth_curve_d(g_pts, close=True, tension=0.22), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Internal target receptor secondary-structure contours
    th1 = helix_ribbon_pts(24.0 + (idx % 3) * 2.0, 80.0, 42.0, 98.0, 2.5, 2.2 + (idx % 2) * 0.5)
    th2 = helix_ribbon_pts(104.0 - (idx % 3) * 2.0, 80.0, 86.0, 98.0, 2.5, 2.2 + ((idx + 1) % 2) * 0.5)
    els.append(path(curve_d(th1), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
    els.append(path(curve_d(th2), fill="none", stroke=p["shade"], sw=1.15, role="detail"))

    # Epitope hotspot patches lining the target groove (3 or 4 hotspots)
    hotspots = [
        (cleft_x - 15.0, 74.5 + groove_depth * 0.45),
        (cleft_x, clamp(76.0 + groove_depth * 0.88, 80.0, 95.0)),
        (cleft_x + 15.0, 74.5 + groove_depth * 0.42),
    ]
    if idx % 2 == 1:
        hotspots.append((cleft_x + (7.5 if surf_mode != 1 else -7.5), clamp(75.5 + groove_depth * 0.70, 79.0, 93.0)))
    els.append(path(batch_circles_d(hotspots, 2.9), fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    # Upper de novo designed binder silhouette + internal helices/strands
    bx = clamp(cleft_x + ((idx % 3) - 1) * 3.0, 46.0, 82.0)
    by = 39.0 + ((idx // 3) % 3) * 2.5
    if binder_fold == "nanobody_cdr":
        b_pts = [
            (bx - 18.0, by - 15.0), (bx + 18.0, by - 15.0),
            (bx + 21.0, by + 8.0), (bx + 8.0, by + 18.0),
            (bx, by + 26.0), (bx - 9.0, by + 17.0), (bx - 21.0, by + 8.0),
        ]
        els.append(path(smooth_curve_d(b_pts, close=True, tension=0.2), fill=acc["tint"], stroke=acc["stroke"], sw=1.5, role="contour"))
        n_str = 2 + (idx % 2)
        for si in range(n_str):
            sx = bx - 9.0 + si * (18.0 / max(1, n_str - 1))
            y_a, y_b = (by - 10.0, by + 10.0) if si % 2 == 0 else (by + 10.0, by - 10.0)
            els.append(polygon(beta_strand_poly(sx, y_a, sx, y_b, 2.1, 4.4), fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
    elif binder_fold == "cyclic_peptide":
        n_gon = 5 + (idx % 3)  # 5, 6, or 7-residue macrocycle
        els.append(ellipse(bx, by + 4.0, 21.0 + (idx % 3) * 1.5, 14.5 + (idx % 2) * 1.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.5, role="contour"))
        ring_p = regular_ring_pts(bx, by + 4.0, 11.0 + (idx % 2) * 1.2, n_gon, rot_deg=10.0 + idx * 17.0)
        els.append(polygon(ring_p, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.25, role="detail"))
        els.append(path(batch_circles_d(ring_p, 2.1), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:  # miniprotein 2-, 3-, or 4-helix bundle
        n_hel = 2 + (idx % 3)
        bw = 20.0 + n_hel * 1.8
        b_pts = [
            (bx - bw, by - 12.0), (bx, by - 17.0), (bx + bw, by - 12.0),
            (bx + bw - 1.0, by + 12.0), (bx, by + 18.5), (bx - bw + 1.0, by + 12.0),
        ]
        els.append(path(smooth_curve_d(b_pts, close=True, tension=0.24), fill=acc["tint"], stroke=acc["stroke"], sw=1.5, role="contour"))
        for hi in range(n_hel):
            u_h = (hi / max(1, n_hel - 1)) - 0.5
            hx = bx + u_h * (bw * 1.25)
            h_pts = helix_ribbon_pts(hx, by - 10.0, hx + u_h * -3.0, by + 12.0, 2.6, 2.3 + (hi % 2) * 0.4)
            els.append(path(curve_d(h_pts), fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))

    # Interfacial H-bond / salt-bridge contact dashes + docking approach arrows
    hbonds = [
        (bx - 11.0, by + 17.0, hotspots[0][0], hotspots[0][1] - 3.0),
        (bx, by + 19.5, hotspots[1][0], hotspots[1][1] - 3.0),
        (bx + 11.0, by + 17.0, hotspots[2][0], hotspots[2][1] - 3.0),
    ]
    els.append(path(batch_segments_d(hbonds), fill="none", stroke=ter["stroke"], sw=1.15, role="detail", dash="2.2,2"))
    arr_y0 = 26.0 + (idx % 3) * 4.0
    els.append(path(arrow_d(22.0, arr_y0, 22.0, arr_y0 + 24.0, 3.4) + " " + arrow_d(106.0, arr_y0, 106.0, arr_y0 + 24.0, 3.4), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    return els


def arch_inverse_folding_graph(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """15. Inverse folding (ProteinMPNN-style) fixed 3D backbone k-NN graph -> sequence recovery bars."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"invfold_{idx}")
    n_res = int(params.get("n_res", 9))
    topology = params.get("topo", "fold_arc")

    nodes: List[Tuple[float, float]] = []
    for i in range(n_res):
        u = i / max(1, n_res - 1)
        if topology == "ring":
            ang = -math.pi * 0.85 + u * 1.7 * math.pi
            nx = 64.0 + 34.0 * math.cos(ang) + r.uniform(-2.5, 2.5)
            ny = 46.0 + 21.0 * math.sin(ang) + r.uniform(-2.0, 2.0)
        elif topology == "zigzag":
            nx = 22.0 + u * 84.0
            ny = 45.0 + (15.0 if i % 2 == 0 else -15.0) + r.uniform(-3.0, 3.0)
        else:
            nx = 22.0 + u * 84.0
            ny = 46.0 - 18.0 * math.sin(2.0 * math.pi * u + idx * 0.25) + r.uniform(-2.5, 2.5)
        nodes.append((clamp(nx, 20.0, 108.0), clamp(ny, 21.0, 68.0)))

    els: List[str] = []
    # k-NN spatial edges (dashed) between close non-adjacent residues
    knn_segs = []
    for i in range(n_res):
        dists = sorted([(math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1]), j) for j in range(n_res) if abs(i - j) > 1])
        for _, j in dists[:2]:
            if i < j:
                knn_segs.append((nodes[i][0], nodes[i][1], nodes[j][0], nodes[j][1]))
    if knn_segs:
        els.append(path(batch_segments_d(knn_segs), fill="none", stroke=ter["shade"], sw=1.0, role="detail", dash="2.4,2"))

    # Fixed 3D C-alpha backbone spline
    els.append(path(smooth_curve_d(nodes), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(batch_circles_d(nodes, 3.2), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    # Highlight core buried designable residue
    core_i = (idx + 3) % n_res
    els.append(circle(nodes[core_i][0], nodes[core_i][1], 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))

    # Decoding arrows down to sequence recovery probability track
    els.append(path(arrow_d(44.0, 69.0, 44.0, 78.0, 3.0) + " " + arrow_d(84.0, 69.0, 84.0, 78.0, 3.0), fill="none", stroke=acc["stroke"], sw=1.25, role="contour"))

    # Bottom per-residue sequence recovery bar chart
    bx0, bx1, by_base = 20.0, 108.0, 108.0
    bw = (bx1 - bx0) / n_res
    hi_bars, lo_bars = [], []
    for i in range(n_res):
        rec = 0.88 if i == core_i else (0.35 + 0.58 * r.random())
        bh = rec * 22.0
        rect_t = (bx0 + i * bw + 1.2, by_base - bh, bw - 2.4, bh)
        (hi_bars if rec > 0.65 else lo_bars).append(rect_t)
    if lo_bars:
        els.append(path(batch_rects_d(lo_bars), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    if hi_bars:
        els.append(path(batch_rects_d(hi_bars), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(line(bx0, by_base, bx1, by_base, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(bx0, by_base - 14.5, bx1, by_base - 14.5, stroke=ter["stroke"], sw=0.95, role="detail", dash="2.5,2"))
    return els


def arch_motif_scaffolding_inpaint(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """16. Functional Motif Scaffolding & Conditional 3D Inpainting."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"motif_scaf_{idx}")
    motif_kind = params.get("motif", "catalytic_helix")
    span = float(params.get("span", 1.0))
    scaf_topo = idx % 4  # 0=2-helix cradle, 1=beta-sheet flank, 2=alpha-beta hybrid, 3=3-helix core

    els: List[str] = []
    # Dashed diffusion generation envelope with varied silhouette per scaffold topology
    dx_e = (idx % 3 - 1) * 3.5
    env_pts = [
        (21.0 + (2.0 if scaf_topo == 1 else 0.0), 56.0 + dx_e),
        (30.0, 25.0 + (3.0 if scaf_topo == 2 else 0.0)),
        (64.0 + dx_e * 0.5, 19.5),
        (98.0, 25.0 + (3.0 if scaf_topo == 1 else 0.0)),
        (107.0 - (2.0 if scaf_topo == 2 else 0.0), 58.0 - dx_e),
        (95.0, 96.0),
        (64.0 - dx_e * 0.5, 105.0 - span * 2.5),
        (33.0, 96.0),
    ]
    els.append(path(smooth_curve_d(env_pts, close=True, tension=0.26), fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail", dash="3.5,2.5"))

    # Newly diffused flanking scaffold segments (genuinely distinct secondary structure topologies)
    y_l0 = 35.0 + (idx % 3) * 4.5
    y_r0 = 35.0 + ((idx + 1) % 3) * 4.5
    if scaf_topo == 1:
        # Beta-strand flanking walls
        els.append(polygon(beta_strand_poly(32.0, y_l0, 35.0, 86.0, 2.8, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon(beta_strand_poly(93.0, 86.0, 96.0, y_r0, 2.8, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon(beta_strand_poly(46.0, 88.0, 82.0, 88.0, 2.5, 5.2), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        l_anchor, r_anchor = (32.0, y_l0), (96.0, y_r0)
    elif scaf_topo == 2:
        # Alpha-beta asymmetric scaffold (helix left, beta strand right)
        left_h = helix_ribbon_pts(31.0, y_l0, 36.0, 86.0, 3.6, 2.6 + (idx % 2) * 0.5)
        els.append(path(curve_d(left_h), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(beta_strand_poly(96.0, y_r0, 92.0, 86.0, 2.8, 5.5), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(f"M 36 86 Q 64 {fmt(104.0 - span * 5.0)} 92 86", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        l_anchor, r_anchor = left_h[0], (96.0, y_r0)
    elif scaf_topo == 3:
        # 3-helix cradle (left, bottom-horizontal, right)
        left_h = helix_ribbon_pts(30.0, y_l0, 35.0, 82.0, 3.4, 2.5)
        right_h = helix_ribbon_pts(98.0, y_r0, 93.0, 82.0, 3.4, 2.5)
        bot_h = helix_ribbon_pts(42.0, 88.0, 86.0, 88.0, 3.4, 2.4)
        els.append(path(curve_d(left_h), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(curve_d(right_h), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(curve_d(bot_h), fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        l_anchor, r_anchor = left_h[0], right_h[0]
    else:
        left_h = helix_ribbon_pts(31.0, y_l0, 37.0, 86.0, 3.6, 2.8 + (idx % 2) * 0.4)
        right_h = helix_ribbon_pts(97.0, y_r0, 91.0, 86.0, 3.6, 2.6 + ((idx + 1) % 2) * 0.4)
        els.append(path(curve_d(left_h), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(curve_d(right_h), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(f"M 37 86 Q 64 {fmt(105.0 - span * 6.0)} 91 86", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        l_anchor, r_anchor = left_h[0], right_h[0]

    # Highlighted anchored functional motif in center-top (varied height/width by span & idx)
    my_off = ((idx // 4) % 5 - 2) * 3.8
    if motif_kind == "epitope_loop":
        peak_y = clamp(30.0 + my_off - (span - 1.0) * 6.0, 23.0, 42.0)
        m_pts = [(44.0, 58.0 + my_off), (52.0, peak_y + 6.0), (64.0, peak_y), (76.0, peak_y + 6.0), (84.0, 58.0 + my_off)]
        els.append(path(smooth_curve_d(m_pts), fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))
        els.append(path(batch_circles_d(m_pts[1:4], 3.2), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        a_l, a_r = m_pts[0], m_pts[-1]
    elif motif_kind == "metal_triad":
        cy_m = 53.0 + my_off
        a_l, a_r = (46.0, cy_m + 3.0), (82.0, cy_m + 3.0)
        rot_m = (idx % 5) * 14.0
        tri = regular_ring_pts(64.0, cy_m, 14.0 + (span - 1.0) * 3.0, 3, rot_deg=-90.0 + rot_m)
        els.append(circle(64.0, cy_m, 5.2, fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
        segs = [(64.0, cy_m, tx, ty) for tx, ty in tri]
        els.append(path(batch_segments_d(segs), fill="none", stroke=acc["stroke"], sw=1.25, role="detail", dash="2.2,1.8"))
        els.append(path(batch_circles_d(tri, 3.1), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    else:  # catalytic_helix
        cy_m = 45.0 + my_off
        hw_m = 16.0 + clamp(span * 3.5, 2.0, 6.0)
        a_l, a_r = (64.0 - hw_m, cy_m), (64.0 + hw_m, cy_m)
        mh = helix_ribbon_pts(a_l[0] + 1.0, cy_m, a_r[0] - 1.0, cy_m, 4.8, 2.2 + (idx % 3) * 0.45)
        els.append(rect(a_l[0] - 2.0, cy_m - 9.5, hw_m * 2.0 + 4.0, 19.0, rx=5.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="detail"))
        els.append(path(curve_d(mh), fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))

    # Bridging loops from motif anchor pins to diffused scaffold termini
    els.append(path(f"M {fmt(l_anchor[0])} {fmt(l_anchor[1])} Q 38 {fmt(clamp(min(l_anchor[1], a_l[1]) - 8.0, 20.0, 60.0))} {fmt(a_l[0])} {fmt(a_l[1])}", fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(r_anchor[0])} {fmt(r_anchor[1])} Q 90 {fmt(clamp(min(r_anchor[1], a_r[1]) - 8.0, 20.0, 60.0))} {fmt(a_r[0])} {fmt(a_r[1])}", fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(circle(a_l[0], a_l[1], 2.8, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.25, role="detail"))
    els.append(circle(a_r[0], a_r[1], 2.8, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.25, role="detail"))
    return els


def arch_all_atom_cofolding(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """17. All-Atom Protein-Ligand-Nucleic/Ion Co-Folding Complex."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"cofold_{idx}")
    partner = params.get("partner", "small_mol")

    els: List[str] = []
    # Protein receptor pocket shell embracing the partner
    pocket_pts = [
        (22.0, 32.0), (36.0, 20.0), (90.0, 20.0), (106.0, 34.0),
        (108.0, 74.0), (94.0, 102.0), (76.0, 106.0), (78.0, 82.0),
        (88.0, 62.0), (84.0, 38.0), (44.0, 38.0), (38.0, 62.0),
        (48.0, 84.0), (50.0, 106.0), (32.0, 100.0), (20.0, 72.0),
    ]
    els.append(path(smooth_curve_d(pocket_pts, close=True, tension=0.22), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Pocket backbone helix on left & beta strand on right
    lh = helix_ribbon_pts(27.0, 38.0, 28.0, 86.0, 2.8, 3.0)
    els.append(path(curve_d(lh), fill="none", stroke=p["shade"], sw=1.35, role="detail"))
    els.append(polygon(beta_strand_poly(99.0, 38.0, 99.0, 84.0, 2.3, 5.2), fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))

    # Central co-folded entity
    cx, cy = 64.0, 61.0 + r.uniform(-2.0, 2.0)
    anchors = [(43.0, 54.0), (85.0, 54.0), (64.0, 38.0)]
    if partner == "dna_duplex":
        dna_phase = (idx % 12) * 28.0 + r.uniform(0.0, 12.0)
        dna_turns = 1.50 + (idx % 4) * 0.18
        dna_amp = 7.4 + (idx % 3) * 0.85
        dna_y0 = 43.0 + r.uniform(-1.5, 2.0)
        els.extend(bdna_helix(cx, dna_y0, cx, 102.0, dna_amp, dna_turns, acc, phase0_deg=dna_phase, n_rungs=6 + (idx % 3), sw=1.35))
        c_segs = [
            (anchors[0][0], anchors[0][1], cx - dna_amp * 0.85, 57.0 + r.uniform(-2, 2)),
            (anchors[1][0], anchors[1][1], cx + dna_amp * 0.85, 63.0 + r.uniform(-2, 2)),
            (anchors[2][0], anchors[2][1], cx, dna_y0 + 3.0),
        ]
        els.append(path(batch_segments_d(c_segs), fill="none", stroke=ter["stroke"], sw=1.1, role="detail", dash="2.4,2"))
        els.append(circle(cx - dna_amp * 0.85, 57.0, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        els.append(circle(cx + dna_amp * 0.85, 63.0, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    elif partner == "metal_cofactor":
        # Octahedral / tetrahedral metal ion coordination + nucleotide ring + phosphate stem
        ring = regular_ring_pts(cx, cy + 16.0, 11.0, 5, rot_deg=-90.0 + idx * 7.0)
        els.append(polygon(ring, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy + 16.0, 4.2, fill="none", stroke=acc["shade"], sw=0.95, role="detail"))
        els.append(circle(cx, cy - 4.0, 5.5, fill=ter["base"], stroke=ter["stroke"], sw=1.4, role="contour"))
        els.append(circle(cx, cy - 4.0, 2.0, fill=WHITE_LUMEN, stroke="none"))
        c_segs = [(cx, cy - 4.0, ax, ay) for ax, ay in anchors] + [(cx, cy - 4.0, ring[0][0], ring[0][1])]
        els.append(path(batch_segments_d(c_segs), fill="none", stroke=ter["stroke"], sw=1.15, role="detail", dash="2.2,1.8"))
        els.append(path(batch_circles_d([ring[1], ring[4]], 2.1), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:  # small_mol all-atom ligand
        n_ring = 6 if (idx % 2 == 0) else 5
        ring = regular_ring_pts(cx - 4.0, cy, 12.0, n_ring, rot_deg=idx * 11.0)
        els.append(polygon(ring, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        # Fused / branched substituent tail
        tail1 = (clamp(ring[1][0] + 11.0), clamp(ring[1][1] - 5.0))
        tail2 = (clamp(ring[2][0] + 10.0), clamp(ring[2][1] + 9.0))
        els.append(path(batch_segments_d([(ring[1][0], ring[1][1], tail1[0], tail1[1]), (ring[2][0], ring[2][1], tail2[0], tail2[1])]), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(path(batch_circles_d([ring[0], tail1, tail2], 2.5), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        c_segs = [(anchors[0][0], anchors[0][1], ring[3][0], ring[3][1]), (anchors[1][0], anchors[1][1], tail1[0], tail1[1]), (anchors[2][0], anchors[2][1], ring[0][0], ring[0][1])]
        els.append(path(batch_segments_d(c_segs), fill="none", stroke=ter["stroke"], sw=1.1, role="detail", dash="2.2,1.8"))

    els.append(path(batch_circles_d(anchors, 2.4), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    return els


def arch_symmetry_oligomer_design(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """18. Symmetric de novo protein oligomer & nanoparticle assembly (C3/C4/C5/C6/D2/D3)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    n_sub = int(params.get("n_sub", 4))
    dihedral = bool(params.get("dihedral", False))
    rot0 = float(params.get("rot", 0.0)) + (idx % 11) * 3.7

    cx, cy = 64.0, 64.0
    r_ring = 28.5 if n_sub <= 4 else 31.0
    sub_r = 14.5 if n_sub <= 4 else (12.0 if n_sub == 5 else 10.5)
    sub_pals = [p, acc, ter, p, acc, ter]

    els: List[str] = []
    # Outer dashed symmetry scaffold circle
    els.append(circle(cx, cy, r_ring + sub_r * 0.45, fill="none", stroke=p["tint"], sw=1.1, role="detail"))
    if dihedral:
        # Dihedral 2-fold mirror axes
        axes_segs = []
        for k in range(n_sub):
            ang = math.radians(rot0 + 360.0 * k / n_sub)
            axes_segs.append((cx - 42.0 * math.cos(ang), cy - 42.0 * math.sin(ang), cx + 42.0 * math.cos(ang), cy + 42.0 * math.sin(ang)))
        els.append(path(batch_segments_d(axes_segs), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3,2.5"))

    # Draw symmetric protein subunits around the axis
    clasp_pts = []
    for k in range(n_sub):
        ang = math.radians(rot0 + 360.0 * k / n_sub)
        ang_next = math.radians(rot0 + 360.0 * (k + 0.5) / n_sub)
        sx = cx + r_ring * math.cos(ang)
        sy = cy + r_ring * math.sin(ang)
        sp = sub_pals[k % len(sub_pals)]
        # Stylized folded lobe polygon oriented radially
        tx, ty = -math.sin(ang), math.cos(ang)
        rx, ry = math.cos(ang), math.sin(ang)
        lobe = [
            (sx + sub_r * 0.85 * rx, sy + sub_r * 0.85 * ry),
            (sx + sub_r * 0.45 * rx + sub_r * 0.88 * tx, sy + sub_r * 0.45 * ry + sub_r * 0.88 * ty),
            (sx - sub_r * 0.65 * rx + sub_r * 0.52 * tx, sy - sub_r * 0.65 * ry + sub_r * 0.52 * ty),
            (sx - sub_r * 0.85 * rx, sy - sub_r * 0.85 * ry),
            (sx - sub_r * 0.65 * rx - sub_r * 0.52 * tx, sy - sub_r * 0.65 * ry - sub_r * 0.52 * ty),
            (sx + sub_r * 0.45 * rx - sub_r * 0.88 * tx, sy + sub_r * 0.45 * ry - sub_r * 0.88 * ty),
        ]
        els.append(path(smooth_curve_d(lobe, close=True, tension=0.25), fill=sp["tint"], stroke=sp["stroke"], sw=1.4, role="contour"))
        # Internal helical core circle inside each subunit
        els.append(circle(sx, sy, sub_r * 0.36, fill=sp["base"], stroke=sp["stroke"], sw=0.95, role="detail"))
        # Interface clasp dot midway between adjacent subunits
        clasp_pts.append((cx + r_ring * 0.92 * math.cos(ang_next), cy + r_ring * 0.92 * math.sin(ang_next)))

    els.append(path(batch_circles_d(clasp_pts, 2.3), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    # Central cyclic symmetry axis polygon (triangle for C3, square for C4, etc.)
    axis_poly = regular_ring_pts(cx, cy, 7.2, max(3, n_sub), rot_deg=rot0)
    els.append(polygon(axis_poly, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(cx, cy, 2.2, fill=p["shade"], stroke="none"))
    return els


def arch_plddt_confidence_track(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """19. Per-residue pLDDT structural confidence curve across 4 confidence bands + domain bar."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"plddt_{idx}")
    profile = params.get("profile", "two_domain")

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 88.0
    h = y1 - y0
    # 4 tiered horizontal confidence zones: >90, 70-90, 50-70, <50
    y90 = y1 - 0.90 * h
    y70 = y1 - 0.70 * h
    y50 = y1 - 0.50 * h

    els: List[str] = [
        rect(x0, y0, x1 - x0, y90 - y0, fill=p["tint"], stroke="none"),
        rect(x0, y90, x1 - x0, y70 - y90, fill=ter["tint"], stroke="none"),
        rect(x0, y70, x1 - x0, y50 - y70, fill=acc["tint"], stroke="none"),
        path(batch_segments_d([(x0, y90, x1, y90), (x0, y70, x1, y70), (x0, y50, x1, y50)]), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="2.8,2"),
    ]

    # Generate realistic per-residue pLDDT score curve (0..100)
    n_pts = 44
    pts = []
    dip_pts = []
    for i in range(n_pts):
        u = i / (n_pts - 1)
        if profile == "idr_tail":
            sc = 93.0 if u < 0.62 else (93.0 - 58.0 * ((u - 0.62) / 0.38) ** 1.3)
        elif profile == "idr_nterm":
            sc = 38.0 + 55.0 * (u / 0.32) if u < 0.32 else 92.0 - 8.0 * math.sin(8.0 * u) ** 2
        elif profile == "three_domain":
            sc = 91.0 - 38.0 * math.exp(-((u - 0.33) / 0.06) ** 2) - 42.0 * math.exp(-((u - 0.68) / 0.06) ** 2)
        elif profile == "high_denovo":
            sc = 94.0 - 6.0 * math.sin(10.0 * u + idx) ** 2
        else:  # two_domain with flexible linker
            c_dip = 0.45 + ((idx % 5) - 2) * 0.05
            sc = 92.0 - 48.0 * math.exp(-((u - c_dip) / 0.085) ** 2) - 18.0 * math.exp(-((u - 0.94) / 0.06) ** 2)
        sc = clamp(sc + r.uniform(-3.0, 3.0), 18.0, 98.5)
        px = x0 + 1.5 + u * (x1 - x0 - 3.0)
        py = y1 - (sc / 100.0) * h
        pts.append((px, py))
        if sc < 55.0 and i % 3 == 0:
            dip_pts.append((px, py))

    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    if dip_pts:
        els.append(path(batch_circles_d(dip_pts[:4], 2.1), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=5, n_yticks=4))

    # Synchronized domain-architecture bar below x-axis
    dy = 98.0
    els.append(line(x0, dy + 3.5, x1, dy + 3.5, stroke=p["stroke"], sw=1.2, role="detail"))
    if profile == "idr_tail":
        els.append(rect(x0 + 2.0, dy, 52.0, 7.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif profile == "three_domain":
        for dx in (x0 + 2.0, x0 + 33.0, x0 + 64.0):
            els.append(rect(dx, dy, 22.0, 7.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    else:
        els.append(rect(x0 + 2.0, dy, 34.0, 7.0, rx=2.4, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(x0 + 48.0, dy, 35.0, 7.0, rx=2.4, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    return els


def arch_pae_domain_matrix(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """20. Predicted Aligned Error (PAE) 2D block-diagonal domain & multimer interface matrix."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"pae_{idx}")
    n = int(params.get("n", 10))
    splits = list(params.get("splits", [5]))
    interface = bool(params.get("interface", False))

    mx0, my0, msize = 20.0, 20.0, 72.0
    cell = msize / n

    def dom_of(k: int) -> int:
        d = 0
        for s in splits:
            if k >= s:
                d += 1
        return d

    t_low, t_mid, t_hi, t_iface = [], [], [], []
    for i in range(n):
        for j in range(n):
            x = mx0 + j * cell + 0.5
            y = my0 + i * cell + 0.5
            w = cell - 1.0
            di, dj = dom_of(i), dom_of(j)
            if di == dj:
                err = 0.1 + 0.18 * (abs(i - j) / n) + r.uniform(0.0, 0.1)
                (t_low if err < 0.22 else t_mid).append((x, y, w, w))
            else:
                if interface and ((i + j + idx) % 3 != 0) and (abs(i - splits[0]) <= 2 or abs(j - splits[0]) <= 2):
                    t_iface.append((x, y, w, w))
                else:
                    t_hi.append((x, y, w, w))

    els: List[str] = [
        rect(mx0 - 1.2, my0 - 1.2, msize + 2.4, msize + 2.4, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour")
    ]
    if t_hi:
        els.append(path(batch_rects_d(t_hi), fill=p["tint"], stroke="none"))
    if t_mid:
        els.append(path(batch_rects_d(t_mid), fill=ter["base"], stroke="none"))
    if t_low:
        els.append(path(batch_rects_d(t_low), fill=p["shade"], stroke="none"))
    if t_iface:
        els.append(path(batch_rects_d(t_iface), fill=acc["base"], stroke="none"))

    # Domain / chain boundary dashed crosshairs
    b_segs = []
    for s in splits:
        pos = s * cell
        b_segs.append((mx0 + pos, my0, mx0 + pos, my0 + msize))
        b_segs.append((mx0, my0 + pos, mx0 + msize, my0 + pos))
    if b_segs:
        els.append(path(batch_segments_d(b_segs), fill="none", stroke=acc["stroke"], sw=1.15, role="detail", dash="3,2"))

    # Right-side PAE scale bar (0 A low error -> 30 A high error)
    cbx, cby, cbw, cbh = 98.0, 22.0, 9.0, 68.0
    els.append(rect(cbx, cby, cbw, cbh * 0.34, fill=p["shade"], stroke="none"))
    els.append(rect(cbx, cby + cbh * 0.34, cbw, cbh * 0.33, fill=ter["base"], stroke="none"))
    els.append(rect(cbx, cby + cbh * 0.67, cbw, cbh * 0.33, fill=p["tint"], stroke="none"))
    els.append(rect(cbx, cby, cbw, cbh, rx=1.8, fill="none", stroke=p["stroke"], sw=1.2, role="contour"))

    # Bottom chain/domain indicator bars
    bounds = [0] + splits + [n]
    for bi in range(len(bounds) - 1):
        bx = mx0 + bounds[bi] * cell + 1.0
        bw = (bounds[bi + 1] - bounds[bi]) * cell - 2.0
        bp = [p, acc, ter][bi % 3]
        els.append(rect(bx, 98.0, bw, 7.5, rx=2.2, fill=bp["base"], stroke=bp["stroke"], sw=1.15, role="contour"))
    return els


# ---------------------------------------------------------------------------
# Archetypes 21–40
# ---------------------------------------------------------------------------

def arch_ramachandran_contours(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """21. Ramachandran phi/psi dihedral angle contour map with favored/allowed islands."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"rama_{idx}")
    res_class = params.get("res_class", "general")

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 108.0
    xm, ym = 64.0, 64.0

    def deg_to_xy(phi: float, psi: float) -> Tuple[float, float]:
        px = xm + (phi / 180.0) * (x1 - xm)
        py = ym - (psi / 180.0) * (ym - y0)
        return (clamp(px, x0 + 2.0, x1 - 2.0), clamp(py, y0 + 2.0, y1 - 2.0))

    def blob(phi0: float, psi0: float, rphi: float, rpsi: float, skew: float = 0.0) -> List[Tuple[float, float]]:
        pts = []
        for k in range(10):
            ang = 2.0 * math.pi * k / 10.0
            dphi = rphi * math.cos(ang) + skew * math.sin(ang)
            dpsi = rpsi * math.sin(ang)
            pts.append(deg_to_xy(phi0 + dphi, psi0 + dpsi))
        return pts

    els: List[str] = [
        rect(x0, y0, x1 - x0, y1 - y0, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"),
        path(batch_segments_d([(xm, y0, xm, y1), (x0, ym, x1, ym)]), fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3,2.2"),
    ]

    # Scientifically accurate Ramachandran allowed & favored basins
    if res_class == "glycine":
        basins = [
            (-75.0, -35.0, 42.0, 36.0, -8.0),
            (75.0, 35.0, 42.0, 36.0, 8.0),
            (-90.0, 135.0, 50.0, 32.0, 10.0),
            (90.0, -135.0, 50.0, 32.0, -10.0),
        ]
    elif res_class == "proline":
        basins = [
            (-64.0, -36.0, 22.0, 26.0, -4.0),
            (-66.0, 142.0, 22.0, 32.0, 4.0),
        ]
    else:  # general / pre-pro / alpha_beta / helix_rich
        basins = [
            (-64.0, -41.0, 36.0, 28.0, -10.0),  # right-handed alpha helix
            (-112.0, 132.0, 48.0, 34.0, 12.0),  # beta sheet
            (58.0, 42.0, 24.0, 26.0, 4.0),      # left-handed alpha_L
        ]

    # Outer allowed contour & inner favored contour
    for bi, (phi0, psi0, rp, rs, skw) in enumerate(basins):
        bp = p if bi < 2 else ter
        outer = blob(phi0, psi0, rp * 1.25, rs * 1.22, skw)
        inner = blob(phi0, psi0, rp * 0.72, rs * 0.68, skw * 0.6)
        els.append(path(smooth_curve_d(outer, close=True, tension=0.22), fill=bp["tint"], stroke=bp["shade"], sw=1.05, role="detail"))
        els.append(path(smooth_curve_d(inner, close=True, tension=0.22), fill=bp["base"], stroke=bp["stroke"], sw=1.25, role="contour"))

    # Plotted residue conformations inside favored basins + outlier markers
    in_pts = []
    for k in range(18):
        phi0, psi0, rp, rs, _ = basins[k % len(basins)]
        in_pts.append(deg_to_xy(phi0 + r.gauss(0.0, rp * 0.42), psi0 + r.gauss(0.0, rs * 0.42)))
    els.append(path(batch_circles_d(in_pts, 1.7), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))

    # Highlighted steric outlier residues in forbidden quadrant
    n_out = int(params.get("outliers", 2))
    out_pts = [deg_to_xy(r.uniform(35.0, 145.0), r.uniform(-140.0, -35.0)) for _ in range(n_out)]
    els.append(path(batch_circles_d(out_pts, 2.5), fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
    return els


def arch_docking_energy_funnel(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """22. Rugged protein folding & docking free-energy funnel (Delta-G vs conformational RMSD)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"funnel_{idx}")
    rugged = float(params.get("rugged", 1.0))
    skew = float(params.get("skew", 0.0))

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    xc = 64.0 + skew * 8.0

    # Compute rugged 1D cross-section of funnel energy landscape F(q)
    n_s = 64
    pts: List[Tuple[float, float]] = []
    min_pt = (xc, y1 - 8.0)
    max_py = -1.0
    trap_pt = (x0 + 22.0, 62.0)
    for i in range(n_s + 1):
        u = i / n_s
        q = (u - 0.5) * 2.0 - skew * 0.16
        # Funnel envelope + kinetic-trap ripples
        base_e = 1.0 - math.exp(-3.4 * q * q)
        ripple = 0.14 * rugged * math.sin(11.0 * q + idx * 0.7) * (0.35 + 0.65 * abs(q))
        trap = -0.22 * rugged * math.exp(-((q + 0.48) / 0.12) ** 2)
        e_val = clamp(base_e + ripple + trap, 0.02, 1.04)
        px = x0 + 3.0 + u * (x1 - x0 - 6.0)
        py = y1 - 6.0 - e_val * (y1 - y0 - 16.0)
        pts.append((px, py))
        if py > max_py:
            max_py = py
            min_pt = (px, py)
        if abs(q + 0.48) < 0.03:
            trap_pt = (px, py)

    els: List[str] = []
    # Shaded energy surface interior below curve down to y1
    els.append(path(curve_d(pts, close_y=y1), fill=p["tint"], stroke="none"))
    # Upper 3D elliptical funnel rim evoking conformational entropy width
    els.append(ellipse(xc, y0 + 9.0, 38.0, 6.2, fill=ter["tint"], stroke=ter["shade"], sw=1.05, role="detail"))
    # Funnel contour curve
    els.append(path(curve_d(pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Descending conformational folding trajectory arrow into global native minimum
    els.append(
        path(
            curved_arrow_d(xc + 24.0, y0 + 18.0, xc + 16.0, 60.0, min_pt[0] + 4.0, min_pt[1] - 5.0, 3.6),
            fill="none",
            stroke=acc["stroke"],
            sw=1.4,
            role="contour",
        )
    )
    # Decoy ensemble conformations on upper funnel rim
    decoys = [(clamp(xc + r.uniform(-30.0, 30.0), 26.0, 102.0), clamp(y0 + 9.0 + r.uniform(-3.0, 3.0), 22.0, 36.0)) for _ in range(7)]
    els.append(path(batch_circles_d(decoys, 1.8), fill=ter["base"], stroke=ter["stroke"], sw=0.85, role="detail"))
    # Kinetic trap local minimum marker
    els.append(circle(trap_pt[0], trap_pt[1] - 2.0, 2.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Native global minimum basin dot & horizontal delta-G marker
    els.append(line(x0, min_pt[1], min_pt[0] - 4.0, min_pt[1], stroke=acc["stroke"], sw=1.0, role="detail", dash="2.5,2"))
    els.append(circle(min_pt[0], min_pt[1] - 1.5, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_cryoem_density_fit(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """23. Cryo-EM 3D density map contour isosurfaces enclosing fitted atomic backbone & side chains."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"cryoem_{idx}")
    motif = params.get("motif", "helix_tube")
    res_tight = float(params.get("res_tight", 1.0))  # smaller -> tighter high-res 2.2A map

    # Backbone spine points across canvas
    n_bb = 10
    bb_pts: List[Tuple[float, float]] = []
    for i in range(n_bb):
        u = i / (n_bb - 1)
        if motif == "beta_arch":
            bx = 24.0 + u * 80.0
            by = 82.0 - 44.0 * math.sin(math.pi * u) + r.uniform(-2.0, 2.0)
        elif motif == "s_curve":
            bx = 24.0 + u * 80.0
            by = 64.0 + 22.0 * math.sin(2.0 * math.pi * u + idx * 0.3)
        else:  # helix_tube diagonal
            bx = 24.0 + u * 80.0
            by = 86.0 - u * 44.0 + 8.0 * math.sin(3.5 * math.pi * u)
        bb_pts.append((clamp(bx, 24.0, 104.0), clamp(by, 26.0, 100.0)))

    # Build smooth outer (low-threshold) and inner (high-threshold) density contour envelopes around backbone
    def envelope_poly(offset: float) -> List[Tuple[float, float]]:
        upper, lower = [], []
        for i in range(n_bb):
            x, y = bb_pts[i]
            x_prev, y_prev = bb_pts[max(0, i - 1)]
            x_next, y_next = bb_pts[min(n_bb - 1, i + 1)]
            dx, dy = x_next - x_prev, y_next - y_prev
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            bulge = offset * (1.0 + 0.25 * math.sin(i * 1.9 + idx))
            upper.append((clamp(x + bulge * nx, 17.0, 111.0), clamp(y + bulge * ny, 17.0, 111.0)))
            lower.append((clamp(x - bulge * nx, 17.0, 111.0), clamp(y - bulge * ny, 17.0, 111.0)))
        return upper + list(reversed(lower))

    outer_env = envelope_poly(14.5 * res_tight)
    inner_env = envelope_poly(8.8 * res_tight)

    els: List[str] = [
        path(smooth_curve_d(outer_env, close=True, tension=0.22), fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail", dash="3.2,2.2"),
        path(smooth_curve_d(inner_env, close=True, tension=0.22), fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="detail"),
    ]

    # Protruding side-chain sticks fitting into density bulges
    sc_segs = []
    sc_tips = []
    for i in range(1, n_bb - 1):
        x, y = bb_pts[i]
        sgn = 1.0 if (i % 2 == 0) else -1.0
        ang = math.atan2(bb_pts[i + 1][1] - bb_pts[i - 1][1], bb_pts[i + 1][0] - bb_pts[i - 1][0]) + sgn * 1.45
        slen = 7.5 + 3.5 * ((i + idx) % 2)
        tx, ty = clamp(x + slen * math.cos(ang), 19.0, 109.0), clamp(y + slen * math.sin(ang), 19.0, 109.0)
        sc_segs.append((x, y, tx, ty))
        sc_tips.append((tx, ty))

    els.append(path(batch_segments_d(sc_segs), fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
    # Fitted atomic backbone trace
    els.append(path(smooth_curve_d(bb_pts), fill="none", stroke=acc["stroke"], sw=1.65, role="contour"))
    els.append(path(batch_circles_d(bb_pts, 2.3), fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.05, role="detail"))
    els.append(path(batch_circles_d(sc_tips, 2.1), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    # Resolution scale bar & focal map cross-section indicator
    els.append(line(82.0, 107.0, 106.0, 107.0, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(batch_segments_d([(82.0, 104.5, 82.0, 109.5), (106.0, 104.5, 106.0, 109.5)]), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(bb_pts[4][0], bb_pts[4][1], 5.5 * res_tight, fill="none", stroke=ter["stroke"], sw=0.95, role="detail"))
    return els


def arch_md_conformational_ensemble(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """24. Conformational dynamics ensemble (open/closed states + hinge arrows + 2-basin free energy)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"md_ens_{idx}")
    n_states = int(params.get("states", 4))
    open_amp = float(params.get("amp", 18.0))

    els: List[str] = []
    # Upper panel: superimposed conformational backbone ensemble (hinge/loop opening)
    hinge = (34.0, 54.0)
    tip_pts = []
    for si in range(n_states):
        frac = si / max(1, n_states - 1)
        pts = []
        for k in range(8):
            u = k / 7.0
            bx = 22.0 + u * 82.0
            lift = (u ** 1.4) * (frac - 0.5) * 2.0 * open_amp
            by = 48.0 + 8.0 * math.sin(2.5 * math.pi * u + idx * 0.2) - lift
            pts.append((clamp(bx, 20.0, 106.0), clamp(by, 20.0, 72.0)))
        tip_pts.append(pts[-1])
        is_end = si in (0, n_states - 1)
        col = p["stroke"] if si == 0 else (acc["stroke"] if si == n_states - 1 else p["shade"])
        els.append(
            path(
                smooth_curve_d(pts),
                fill="none",
                stroke=col,
                sw=1.55 if is_end else 1.05,
                role="contour" if is_end else "detail",
                dash=None if is_end else "3,2",
            )
        )
    # Hinge pivot & principal-mode displacement curved arrow
    els.append(circle(hinge[0], hinge[1], 3.2, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="detail"))
    els.append(
        path(
            curved_arrow_d(tip_pts[0][0] - 2.0, tip_pts[0][1] - 3.0, 109.0, 48.0, tip_pts[-1][0] - 2.0, tip_pts[-1][1] + 3.0, 3.4),
            fill="none",
            stroke=ter["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    els.append(circle(tip_pts[0][0], tip_pts[0][1], 2.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(tip_pts[-1][0], tip_pts[-1][1], 2.5, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))

    # Lower panel: Double-well Boltzmann free-energy landscape F(q)
    x0, y0, x1, y1 = 20.0, 76.0, 108.0, 108.0
    bias = (idx % 5 - 2) * 0.12
    fpts = []
    for k in range(45):
        u = k / 44.0
        q = (u - 0.5) * 2.6
        val = 0.55 * (q * q - 0.85) ** 2 + bias * q + 0.12
        val = clamp(val, 0.05, 1.0)
        fpts.append((x0 + 2.0 + u * (x1 - x0 - 4.0), y1 - 3.0 - val * (y1 - y0 - 7.0)))
    els.append(path(curve_d(fpts, close_y=y1), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(fpts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    # State A and State B basin markers
    w_a = fpts[10]
    w_b = fpts[34]
    els.append(circle(w_a[0], w_a[1], 2.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(w_b[0], w_b[1], 2.4, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(line(x0, y1, x1, y1, stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def arch_dna_token_regulatory_track(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """25. DNA sequence tokenization & long-context regulatory tracks (ATAC + motif saliency)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"dna_reg_{idx}")
    n_tok = int(params.get("n_tok", 8))
    peaks = list(params.get("peaks", [0.28, 0.68]))

    x0, x1 = 18.0, 110.0
    # Top strip: DNA k-mer / BPE nucleotide token blocks
    tw = (x1 - x0) / n_tok
    t_a, t_b, t_c = [], [], []
    for i in range(n_tok):
        tx = x0 + i * tw + 0.8
        w = tw - 1.6
        cls = (i * 3 + idx) % 3
        (t_a if cls == 0 else (t_b if cls == 1 else t_c)).append((tx, 19.0, w, 9.5))

    els: List[str] = []
    if t_a:
        els.append(path(batch_rects_d(t_a), fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    if t_b:
        els.append(path(batch_rects_d(t_b), fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
    if t_c:
        els.append(path(batch_rects_d(t_c), fill=acc["tint"], stroke=acc["stroke"], sw=1.0, role="detail"))

    # Connecting strand line
    els.append(line(x0, 32.0, x1, 32.0, stroke=p["shade"], sw=1.0, role="detail", dash="2.5,2"))

    # Track 1: Chromatin accessibility (ATAC-seq / DNase) smooth peak signal
    y1_base = 64.0
    atac_pts = []
    for k in range(52):
        u = k / 51.0
        val = 0.06
        for pk in peaks:
            val += 0.86 * math.exp(-((u - pk) / 0.085) ** 2)
        val = clamp(val + r.uniform(-0.03, 0.03), 0.04, 1.0)
        atac_pts.append((x0 + u * (x1 - x0), y1_base - val * 26.0))
    els.append(path(curve_d(atac_pts, close_y=y1_base), fill=p["tint"], stroke="none"))
    els.append(path(curve_d(atac_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(line(x0, y1_base, x1, y1_base, stroke=p["stroke"], sw=1.15, role="contour"))

    # Track 2: Histone / TF binding ChIP signal track
    y2_base = 88.0
    chip_pts = []
    for k in range(52):
        u = k / 51.0
        val = 0.05
        for pi, pk in enumerate(peaks):
            shift = 0.04 if pi == 0 else -0.03
            val += (0.78 if pi == 0 else 0.55) * math.exp(-((u - (pk + shift)) / 0.07) ** 2)
        val = clamp(val + r.uniform(-0.02, 0.03), 0.04, 1.0)
        chip_pts.append((x0 + u * (x1 - x0), y2_base - val * 18.0))
    els.append(path(curve_d(chip_pts, close_y=y2_base), fill=ter["tint"], stroke="none"))
    els.append(path(curve_d(chip_pts), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
    els.append(line(x0, y2_base, x1, y2_base, stroke=p["stroke"], sw=1.1, role="detail"))

    # Track 3: Base-pair motif saliency importance spikes at bottom
    y3_base = 108.0
    spike_segs = []
    spike_tops = []
    for k in range(18):
        u = (k + 0.5) / 18.0
        sx = x0 + u * (x1 - x0)
        near = min(abs(u - pk) for pk in peaks)
        sh = 14.0 if near < 0.07 else (4.0 + 4.5 * r.random())
        spike_segs.append((sx, y3_base, sx, y3_base - sh))
        if near < 0.07:
            spike_tops.append((sx, y3_base - sh))
    els.append(path(batch_segments_d(spike_segs), fill="none", stroke=acc["stroke"], sw=1.25, role="contour"))
    if spike_tops:
        els.append(path(batch_circles_d(spike_tops, 1.9), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    els.append(line(x0, y3_base, x1, y3_base, stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def arch_enhancer_promoter_loop(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """26. Long-context 3D chromatin enhancer-promoter attention arcs & CTCF anchors."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"enh_loop_{idx}")
    tss_u = float(params.get("tss", 0.72))
    enh_us = list(params.get("enh", [0.16, 0.38]))

    x0, x1, y_chr = 18.0, 110.0, 82.0
    tss_x = x0 + tss_u * (x1 - x0)

    els: List[str] = []
    # Long-context enhancer-promoter chromatin interaction arcs
    for ei, eu in enumerate(enh_us):
        ex = x0 + eu * (x1 - x0)
        span = abs(tss_x - ex)
        cy = clamp(y_chr - 18.0 - span * 0.62 - ei * 5.0, 18.0, y_chr - 14.0)
        ep = acc if ei == 0 else ter
        els.append(
            path(
                f"M {fmt(ex)} {fmt(y_chr - 4.0)} Q {fmt(0.5 * (ex + tss_x))} {fmt(cy)} {fmt(tss_x)} {fmt(y_chr - 4.0)}",
                fill="none",
                stroke=ep["stroke"],
                sw=1.55 if ei == 0 else 1.3,
                role="contour",
            )
        )
        # Enhancer regulatory pill box on chromatin baseline
        els.append(rect(clamp(ex - 6.5, x0, x1 - 13.0), y_chr - 4.5, 13.0, 9.0, rx=2.2, fill=ep["base"], stroke=ep["stroke"], sw=1.2, role="contour"))

    # TAD boundary CTCF convergent insulator triangles + outer boundary loop
    ctcf_l = x0 + 4.0
    ctcf_r = x1 - 4.0
    els.append(path(f"M {fmt(ctcf_l)} {fmt(y_chr - 5.0)} Q 64 16 {fmt(ctcf_r)} {fmt(y_chr - 5.0)}", fill="none", stroke=p["shade"], sw=1.05, role="detail", dash="3.2,2.4"))
    els.append(polygon([(ctcf_l - 3.0, y_chr - 4.0), (ctcf_l + 4.0, y_chr), (ctcf_l - 3.0, y_chr + 4.0)], fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(polygon([(ctcf_r + 3.0, y_chr - 4.0), (ctcf_r - 4.0, y_chr), (ctcf_r + 3.0, y_chr + 4.0)], fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Chromatin DNA axis baseline
    els.append(line(x0, y_chr, x1, y_chr, stroke=p["stroke"], sw=1.45, role="contour"))
    # Bent TSS transcription start site arrow + gene body exon block
    els.append(
        path(
            f"M {fmt(tss_x)} {fmt(y_chr)} L {fmt(tss_x)} {fmt(y_chr - 13.0)} L {fmt(clamp(tss_x + 11.0, x0, 108.0))} {fmt(y_chr - 13.0)}",
            fill="none",
            stroke=p["stroke"],
            sw=1.45,
            role="contour",
        )
    )
    els.append(path(arrow_d(tss_x + 4.0, y_chr - 13.0, clamp(tss_x + 12.0, x0, 108.0), y_chr - 13.0, 3.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(clamp(tss_x + 2.0, x0, 96.0), y_chr - 4.0, 13.0, 8.0, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Bottom Hi-C / attention contact strength bar track
    b_rects = []
    for k in range(12):
        u = (k + 0.5) / 12.0
        bx = x0 + k * ((x1 - x0) / 12.0) + 1.0
        near = min([abs(u - eu) for eu in enh_us] + [abs(u - tss_u)])
        bh = 12.0 if near < 0.08 else (3.5 + 5.0 * r.random())
        b_rects.append((bx, 108.0 - bh, (x1 - x0) / 12.0 - 2.0, bh))
    els.append(path(batch_rects_d(b_rects), fill=p["tint"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(line(x0, 108.0, x1, 108.0, stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def arch_motif_saliency_logo(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """27. Geometric TF-binding motif information-content logo + nucleotide attribution saliency."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    quat = PALETTES[QUATERNARY_MAP[pal]]
    r = rng_for(f"motif_sal_{idx}")
    n_pos = int(params.get("n_pos", 9))
    core_start = int(params.get("core", 2))

    x0, x1 = 18.0, 110.0
    cw = (x1 - x0) / n_pos
    y_logo = 62.0

    # Upper geometric motif logo (zero <text>: stacked proportional nucleotide-class blocks)
    # 4 nucleotide palettes: A=p, C=ter, G=acc, T=quat
    b_p, b_ter, b_acc, b_q = [], [], [], []
    for i in range(n_pos):
        in_core = core_start <= i < core_start + 5
        ic_tot = (34.0 + r.uniform(-4.0, 5.0)) if in_core else (8.0 + r.uniform(0.0, 10.0))
        # Split column height into dominant + minor stacked nucleotide blocks
        h1 = ic_tot * (0.76 if in_core else 0.55)
        h2 = ic_tot * (0.24 if in_core else 0.45)
        x = x0 + i * cw + 1.1
        w = cw - 2.2
        dom = (i * 5 + idx) % 4
        sec = (dom + 1 + (idx % 3)) % 4
        buckets = [b_p, b_ter, b_acc, b_q]
        buckets[sec].append((x, y_logo - h2, w, h2))
        buckets[dom].append((x, y_logo - h2 - h1 - 0.8, w, h1))

    els: List[str] = [
        # Core motif highlight backdrop frame
        rect(x0 + core_start * cw - 0.5, 20.0, min(5, n_pos - core_start) * cw + 1.0, 44.0, rx=2.4, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"),
    ]
    if b_p:
        els.append(path(batch_rects_d(b_p), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if b_ter:
        els.append(path(batch_rects_d(b_ter), fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    if b_acc:
        els.append(path(batch_rects_d(b_acc), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    if b_q:
        els.append(path(batch_rects_d(b_q), fill=quat["base"], stroke=quat["stroke"], sw=0.9, role="detail"))
    els.append(line(x0, y_logo, x1, y_logo, stroke=p["stroke"], sw=1.35, role="contour"))

    # Lower zero-centered signed nucleotide attribution / Integrated Gradients lollipop track
    y_zero = 89.0
    els.append(line(x0, y_zero, x1, y_zero, stroke=p["stroke"], sw=1.15, role="contour"))
    pos_segs, neg_segs = [], []
    pos_dots, neg_dots = [], []
    for i in range(n_pos):
        cx = x0 + (i + 0.5) * cw
        in_core = core_start <= i < core_start + 5
        val = r.uniform(9.0, 17.0) if in_core else r.uniform(-14.0, 7.0)
        if i == core_start + 2 and idx % 3 == 0:
            val = -15.5
        if val >= 0:
            pos_segs.append((cx, y_zero, cx, y_zero - val))
            pos_dots.append((cx, y_zero - val))
        else:
            neg_segs.append((cx, y_zero, cx, y_zero - val))
            neg_dots.append((cx, y_zero - val))
    if pos_segs:
        els.append(path(batch_segments_d(pos_segs), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(path(batch_circles_d(pos_dots, 2.2), fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    if neg_segs:
        els.append(path(batch_segments_d(neg_segs), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(path(batch_circles_d(neg_dots, 2.2), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def arch_splice_variant_track(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """28. Deep splicing & cryptic isoform prediction track (exons + splice arcs + variant delta)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"splice_{idx}")
    event = params.get("event", "exon_skip")

    x0, x1, y_gene = 18.0, 110.0, 62.0
    exons = [(20.0, 16.0), (45.0, 15.0), (70.0, 14.0), (93.0, 15.0)]
    if event == "three_exon":
        exons = [(20.0, 19.0), (54.0, 19.0), (88.0, 19.0)]

    els: List[str] = [
        line(x0, y_gene, x1, y_gene, stroke=p["stroke"], sw=1.3, role="contour")
    ]
    # Canonical upper splice junction arcs
    for i in range(len(exons) - 1):
        xa = exons[i][0] + exons[i][1]
        xb = exons[i + 1][0]
        cy = 38.0 - (i % 2) * 5.0
        els.append(path(f"M {fmt(xa)} {fmt(y_gene - 5.5)} Q {fmt(0.5 * (xa + xb))} {fmt(cy)} {fmt(xb)} {fmt(y_gene - 5.5)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Exon boxes (highlight cassette / skipped exon in accent tint)
    cassette = 1 if len(exons) >= 3 else 0
    for ei, (ex, ew) in enumerate(exons):
        is_alt = (ei == cassette and event in ("exon_skip", "cryptic_acceptor", "three_exon"))
        ep = acc if is_alt else p
        els.append(rect(ex, y_gene - 6.0, ew, 12.0, rx=1.8, fill=ep["base"] if not is_alt else ep["tint"], stroke=ep["stroke"], sw=1.35, role="contour"))

    # Cryptic or exon-skipping aberrant lower splice arc + causal variant diamond
    if event == "cryptic_acceptor":
        xa = exons[0][0] + exons[0][1]
        xb = exons[1][0] + 6.0
        vx = xb - 2.0
        els.append(path(f"M {fmt(xa)} {fmt(y_gene + 6.0)} Q {fmt(0.5 * (xa + xb))} 86 {fmt(xb)} {fmt(y_gene + 6.0)}", fill="none", stroke=acc["stroke"], sw=1.45, role="contour", dash="3,2"))
    elif event == "intron_retention":
        xa = exons[1][0] + exons[1][1]
        xb = exons[2][0]
        vx = 0.5 * (xa + xb)
        els.append(rect(xa, y_gene - 3.5, xb - xa, 7.0, rx=1.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="detail"))
    else:  # exon_skip / alt_donor
        xa = exons[0][0] + exons[0][1]
        xb = exons[min(2, len(exons) - 1)][0]
        vx = exons[1][0] - 2.0
        els.append(path(f"M {fmt(xa)} {fmt(y_gene + 6.0)} Q {fmt(0.5 * (xa + xb))} 90 {fmt(xb)} {fmt(y_gene + 6.0)}", fill="none", stroke=acc["stroke"], sw=1.5, role="contour", dash="3.2,2"))

    # Variant diamond marker
    vy = y_gene - 14.0
    els.append(polygon([(vx, vy - 4.0), (vx + 3.5, vy), (vx, vy + 4.0), (vx - 3.5, vy)], fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))

    # Top splice-site donor/acceptor probability spikes
    sp_segs = []
    for ex, ew in exons:
        h_a = 12.0 + r.uniform(-2.0, 3.0)
        h_d = 12.0 + r.uniform(-2.0, 3.0)
        sp_segs.append((ex, 30.0, ex, 30.0 - h_a))
        sp_segs.append((ex + ew, 30.0, ex + ew, 30.0 - h_d))
    els.append(path(batch_segments_d(sp_segs), fill="none", stroke=ter["stroke"], sw=1.2, role="detail"))
    els.append(line(x0, 30.0, x1, 30.0, stroke=p["shade"], sw=0.95, role="detail"))

    # Bottom isoform PSI abundance bar pair
    psi = 0.25 + 0.55 * r.random()
    els.append(rect(20.0, 97.0, 86.0 * psi, 7.5, rx=1.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(rect(20.0 + 86.0 * psi + 2.0, 97.0, 84.0 * (1.0 - psi), 7.5, rx=1.6, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="contour"))
    return els


def arch_scfm_masked_gene_pretrain(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """29. Single-cell foundation model masked-gene pretraining & rank-value expression recovery."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"scfm_{idx}")
    n_genes = int(params.get("genes", 8))
    masks = list(params.get("masks", [2, 6]))

    # Left-top: Cell emblem feeding into ranked gene-expression tokens
    els: List[str] = [
        circle(26.0, 32.0, 9.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"),
        circle(25.0, 31.5, 4.0, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"),
        path(arrow_d(36.0, 32.0, 44.0, 32.0, 3.0), fill="none", stroke=p["stroke"], sw=1.25, role="contour"),
    ]

    # Top-right: Cell latent embedding barcode pills
    emb_rects = []
    for k in range(8):
        eh = 5.0 + 11.0 * r.random()
        emb_rects.append((46.0 + k * 7.6, 39.0 - eh, 5.8, eh))
    els.append(path(batch_rects_d(emb_rects), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(line(45.0, 39.0, 108.0, 39.0, stroke=p["stroke"], sw=1.1, role="detail"))

    # Middle: Gene expression rank-token strip with masked gene slots
    gx0, gx1, gy = 18.0, 110.0, 62.0
    gw = (gx1 - gx0) / n_genes
    vis_rects = []
    g_centers = []
    for i in range(n_genes):
        x = gx0 + i * gw + 0.9
        w = gw - 1.8
        g_centers.append((x + w * 0.5, gy))
        if i not in masks:
            vis_rects.append((x, gy, w, 12.0))
    els.append(path(batch_rects_d(vis_rects), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Gene-gene attention arcs linking context genes to masked gene slots
    arc_cmds = []
    for mi in masks:
        mi = mi % n_genes
        mx = g_centers[mi][0]
        els.append(rect(gx0 + mi * gw + 0.9, gy, gw - 1.8, 12.0, rx=1.8, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.45, role="contour"))
        for j in range(n_genes):
            if j in masks:
                continue
            if abs(j - mi) <= 2 or (j + idx) % 3 == 0:
                jx = g_centers[j][0]
                cy = clamp(gy - 10.0 - 2.6 * abs(j - mi), 43.0, gy - 6.0)
                arc_cmds.append(f"M {fmt(jx)} {fmt(gy)} Q {fmt(0.5 * (jx + mx))} {fmt(cy)} {fmt(mx)} {fmt(gy)}")
    if arc_cmds:
        els.append(path(" ".join(arc_cmds), fill="none", stroke=acc["shade"], sw=1.0, role="detail"))

    # Bottom reconstructed vs observed gene expression bars
    y_bot = 107.0
    obs_bars, pred_bars = [], []
    for i in range(n_genes):
        x = gx0 + i * gw + 1.2
        bh = 6.0 + 18.0 * (0.2 + 0.8 * r.random())
        if i in masks:
            pred_bars.append((x, y_bot - bh, gw - 2.4, bh))
            els.append(path(arrow_d(x + (gw - 2.4) * 0.5, gy + 13.0, x + (gw - 2.4) * 0.5, y_bot - bh - 2.0, 2.7), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
        else:
            obs_bars.append((x, y_bot - bh, gw - 2.4, bh))
    if obs_bars:
        els.append(path(batch_rects_d(obs_bars), fill=p["tint"], stroke=p["shade"], sw=0.9, role="detail"))
    if pred_bars:
        els.append(path(batch_rects_d(pred_bars), fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))
    els.append(line(gx0, y_bot, gx1, y_bot, stroke=p["stroke"], sw=1.25, role="contour"))
    return els


def arch_perturb_latent_vector_shift(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """30. Single-cell perturbation latent-space vector shifts (control -> perturbed clusters)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"perturb_{idx}")
    mode = params.get("mode", "single_ko")

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    c_ctrl = (42.0 + r.uniform(-3.0, 3.0), 76.0 + r.uniform(-4.0, 4.0))
    c_pert = (84.0 + r.uniform(-4.0, 4.0), 40.0 + r.uniform(-4.0, 4.0))
    c_alt = (86.0 + r.uniform(-3.0, 3.0), 82.0 + r.uniform(-3.0, 3.0))

    els: List[str] = []
    # Cluster confidence ellipses
    els.append(ellipse(c_ctrl[0], c_ctrl[1], 16.0, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(ellipse(c_pert[0], c_pert[1], 16.0, 13.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
    if mode in ("combinatorial", "bifurcation"):
        els.append(ellipse(c_alt[0], c_alt[1], 14.0, 11.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))

    # Batched single-cell dots inside clusters
    pts_c = [(c_ctrl[0] + r.gauss(0.0, 6.2), c_ctrl[1] + r.gauss(0.0, 5.0)) for _ in range(9)]
    pts_p = [(c_pert[0] + r.gauss(0.0, 6.2), c_pert[1] + r.gauss(0.0, 5.0)) for _ in range(9)]
    els.append(path(batch_circles_d(pts_c, 1.8), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(path(batch_circles_d(pts_p, 1.8), fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))

    # Coherent perturbation shift vector bundle (Delta-z arrows)
    vec_cmds = []
    for k in range(4):
        off = (k - 1.5) * 4.5
        sx, sy = c_ctrl[0] + 6.0 + off * 0.4, c_ctrl[1] - 5.0 + off * 0.5
        ex, ey = c_pert[0] - 6.0 + off * 0.4, c_pert[1] + 5.0 + off * 0.5
        vec_cmds.append(curved_arrow_d(sx, sy, 0.5 * (sx + ex) - 5.0, 0.5 * (sy + ey) - 6.0, ex, ey, 3.2))
    els.append(path(" ".join(vec_cmds), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    if mode in ("combinatorial", "bifurcation"):
        pts_a = [(c_alt[0] + r.gauss(0.0, 5.2), c_alt[1] + r.gauss(0.0, 4.2)) for _ in range(7)]
        els.append(path(batch_circles_d(pts_a, 1.8), fill=ter["base"], stroke=ter["stroke"], sw=0.85, role="detail"))
        if mode == "combinatorial":
            # Vector addition: Ctrl -> Alt + Alt -> Pert
            els.append(path(arrow_d(c_ctrl[0] + 10.0, c_ctrl[1] + 2.0, c_alt[0] - 10.0, c_alt[1], 3.3), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))
            els.append(path(arrow_d(c_alt[0], c_alt[1] - 9.0, c_pert[0] + 1.0, c_pert[1] + 10.0, 3.3), fill="none", stroke=ter["stroke"], sw=1.35, role="contour", dash="3,2"))
        else:
            els.append(path(curved_arrow_d(c_ctrl[0] + 10.0, c_ctrl[1] + 2.0, 64.0, 86.0, c_alt[0] - 10.0, c_alt[1], 3.3), fill="none", stroke=ter["stroke"], sw=1.35, role="contour"))

    # Centroid stars/markers
    els.append(circle(c_ctrl[0], c_ctrl[1], 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(circle(c_pert[0], c_pert[1], 3.0, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.2, role="detail"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_gene_regulatory_attn_graph(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """31. Learned Gene Regulatory Network (GRN) attention graph with activating & repressing edges."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"grn_{idx}")
    n_tf = int(params.get("n_tf", 2))
    n_tgt = int(params.get("n_tgt", 6))

    # Top master transcription factor hubs (hexagons)
    tfs = []
    for i in range(n_tf):
        tx = 64.0 if n_tf == 1 else (38.0 + i * (52.0 / (n_tf - 1)))
        ty = 29.0 + (i % 2) * 5.0 + r.uniform(-2.0, 2.0)
        tfs.append((tx, ty))

    # Middle intermediate regulators + bottom target gene modules
    mids = [(32.0 + r.uniform(-2, 2), 62.0), (64.0 + r.uniform(-3, 3), 59.0), (96.0 + r.uniform(-2, 2), 62.0)]
    tgts = [(21.0 + i * (86.0 / max(1, n_tgt - 1)), 96.0 + (i % 2) * 5.0) for i in range(n_tgt)]

    act_cmds, rep_cmds = [], []
    # TF -> Mid edges
    for ti, (tx, ty) in enumerate(tfs):
        for mi, (mx, my) in enumerate(mids):
            if (ti + mi + idx) % 3 == 2:
                rep_cmds.append(blunt_arrow_d(tx, ty + 7.5, mx, my - 6.5, 3.0))
            else:
                act_cmds.append(arrow_d(tx, ty + 7.5, mx, my - 6.5, 3.1))

    # Mid -> Target gene edges
    for mi, (mx, my) in enumerate(mids):
        for gi, (gx, gy) in enumerate(tgts):
            if abs(gi - mi * (n_tgt / 3.0)) <= 1.6:
                if (mi + gi + idx) % 4 == 0:
                    rep_cmds.append(blunt_arrow_d(mx, my + 6.0, gx, gy - 5.5, 2.8))
                else:
                    act_cmds.append(arrow_d(mx, my + 6.0, gx, gy - 5.5, 2.9))

    els: List[str] = []
    # Mutual feedback / cross-regulation arc between TFs
    if n_tf >= 2:
        els.append(path(curved_arrow_d(tfs[0][0] + 7.0, tfs[0][1] - 3.0, 64.0, 17.0, tfs[-1][0] - 7.0, tfs[-1][1] - 3.0, 2.9), fill="none", stroke=ter["stroke"], sw=1.15, role="detail", dash="2.8,1.8"))
    if act_cmds:
        els.append(path(" ".join(act_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    if rep_cmds:
        els.append(path(" ".join(rep_cmds), fill="none", stroke=acc["stroke"], sw=1.25, role="contour"))

    # Draw TF hub hexagons
    for ti, (tx, ty) in enumerate(tfs):
        tp = acc if ti == 0 else ter
        els.append(polygon(regular_ring_pts(tx, ty, 7.5, 6, rot_deg=0.0), fill=tp["base"], stroke=tp["stroke"], sw=1.35, role="contour"))

    # Intermediate regulator circles
    for mx, my in mids:
        els.append(circle(mx, my, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(mx, my, 2.0, fill=p["base"], stroke="none"))

    # Target gene module nodes
    els.append(path(batch_circles_d(tgts, 4.0), fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.append(path(batch_circles_d(tgts[::2], 1.7), fill=ter["base"], stroke="none"))
    return els


def arch_multimodal_omic_alignment(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """32. Multimodal single-cell foundation model alignment (RNA + ATAC + Protein -> shared manifold)."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"mm_align_{idx}")
    n_mod = int(params.get("n_mod", 3))

    els: List[str] = []
    # Left stack of modality encoder cards
    ys = [22.0, 54.0, 86.0] if n_mod == 3 else [30.0, 74.0]
    mpals = [p, ter, acc]
    m_out_pts = []
    for mi, my in enumerate(ys):
        mp = mpals[mi % 3]
        els.append(rect(18.0, my, 28.0, 20.0, rx=3.2, fill=mp["tint"], stroke=mp["stroke"], sw=1.35, role="contour"))
        m_out_pts.append((46.5, my + 10.0))
        if mi == 0:
            # RNA mini wave
            wpts = [(21.0 + k * 4.4, my + 10.0 + 4.5 * math.sin(k * 1.3 + idx)) for k in range(6)]
            els.append(path(curve_d(wpts), fill="none", stroke=mp["stroke"], sw=1.2, role="detail"))
        elif mi == 1:
            # ATAC mini peak bars
            bars = [(22.0 + k * 4.5, my + 16.0 - (4.0 + 7.5 * ((k + idx) % 3) * 0.5), 3.0, 4.0 + 7.5 * ((k + idx) % 3) * 0.5) for k in range(5)]
            els.append(path(batch_rects_d(bars), fill=mp["base"], stroke="none"))
        else:
            # Surface protein dot constellation
            dots = [(23.0 + (k % 3) * 7.5, my + 6.5 + (k // 3) * 7.0) for k in range(6)]
            els.append(path(batch_circles_d(dots, 1.8), fill=mp["base"], stroke=mp["stroke"], sw=0.8, role="detail"))

    # Right shared circular latent manifold
    mcx, mcy, mr = 86.0, 64.0, 23.0
    els.append(circle(mcx, mcy, mr, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(mcx, mcy, mr - 5.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))

    # Co-embedded multi-omic aligned anchor pairs inside manifold
    anchors = []
    for k in range(3):
        ang = math.radians(30.0 + k * 120.0 + idx * 14.0)
        ax, ay = mcx + 11.5 * math.cos(ang), mcy + 11.5 * math.sin(ang)
        anchors.append((ax, ay))
        ap = mpals[k % 3]
        els.append(circle(ax - 2.2, ay, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(ax + 2.2, ay + 1.5, 2.5, fill=ap["base"], stroke=ap["stroke"], sw=0.9, role="detail"))

    # Converging projection arrows from each modality into shared manifold
    arrs = []
    for mi, (ox, oy) in enumerate(m_out_pts):
        ty = clamp(mcy + (mi - (len(m_out_pts) - 1) * 0.5) * 12.0, mcy - 14.0, mcy + 14.0)
        arrs.append(curved_arrow_d(ox, oy, 55.0, 0.5 * (oy + ty), mcx - mr - 1.5, ty, 3.2))
    els.append(path(" ".join(arrs), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    # Contrastive cross-modal alignment dashed bridge on left
    els.append(line(32.0, ys[0] + 20.5, 32.0, ys[-1] - 0.5, stroke=acc["stroke"], sw=1.1, role="detail", dash="2.5,2"))
    return els


def arch_gnn_message_passing(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """33. Molecular Graph Neural Network message passing with k-hop receptive halo & node update."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"gnn_mp_{idx}")
    ring_n = int(params.get("ring_n", 6))
    rot = float(params.get("rot", 0.0)) + (idx % 6) * 12.0

    cx, cy = 56.0, 64.0
    ring_pts = regular_ring_pts(cx, cy, 17.5, ring_n, rot_deg=rot)
    # Focal updated atom on ring
    focal_i = idx % ring_n
    fx, fy = ring_pts[focal_i]

    # Branched substituent atoms radiating from ring
    subs: List[Tuple[int, Tuple[float, float]]] = []
    for k in range(3):
        vi = (focal_i + k * 2) % ring_n
        vx, vy = ring_pts[vi]
        ang = math.atan2(vy - cy, vx - cx) + r.uniform(-0.2, 0.2)
        sx, sy = clamp(vx + 15.5 * math.cos(ang), 20.0, 91.0), clamp(vy + 15.5 * math.sin(ang), 20.0, 108.0)
        subs.append((vi, (sx, sy)))

    r_halo = min(24.0, fx - 16.5, 94.0 - fx, fy - 16.5, 111.5 - fy)
    r_inner = min(13.5, r_halo * 0.58)
    els: List[str] = [
        # k-hop message-passing receptive-field halo around focal atom
        circle(fx, fy, r_halo, fill=acc["tint"], stroke=acc["shade"], sw=1.05, role="detail"),
        circle(fx, fy, r_inner, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.0, role="detail"),
    ]

    # Chemical bond graph edges
    bond_segs = []
    for i in range(ring_n):
        a, b = ring_pts[i], ring_pts[(i + 1) % ring_n]
        bond_segs.append((a[0], a[1], b[0], b[1]))
    for vi, sp in subs:
        bond_segs.append((ring_pts[vi][0], ring_pts[vi][1], sp[0], sp[1]))
    els.append(path(batch_segments_d(bond_segs), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Directed neighbor -> focal message-passing arrows
    nb_pts = [ring_pts[(focal_i - 1) % ring_n], ring_pts[(focal_i + 1) % ring_n]]
    for vi, sp in subs:
        if vi == focal_i:
            nb_pts.append(sp)
    msg_cmds = []
    for nx, ny in nb_pts:
        dx, dy = fx - nx, fy - ny
        L = math.hypot(dx, dy) or 1.0
        msg_cmds.append(curved_arrow_d(nx + 4.5 * dx / L, ny + 4.5 * dy / L, 0.5 * (nx + fx) - 4.0 * dy / L, 0.5 * (ny + fy) + 4.0 * dx / L, fx - 5.2 * dx / L, fy - 5.2 * dy / L, 2.9))
    els.append(path(" ".join(msg_cmds), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    # Atom nodes
    other_pts = [pt for i, pt in enumerate(ring_pts) if i != focal_i] + [sp for _, sp in subs]
    els.append(path(batch_circles_d(other_pts, 3.8), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(circle(fx, fy, 5.2, fill=acc["base"], stroke=acc["stroke"], sw=1.45, role="contour"))

    # Right-side updated hidden state vector bar glyph h_v^(t+1)
    vx0, vy0 = 96.0, 34.0
    els.append(rect(vx0, vy0, 13.0, 58.0, rx=2.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    h_bars = []
    for k in range(5):
        bw = 3.5 + 6.5 * r.random()
        h_bars.append((vx0 + 2.0, vy0 + 4.0 + k * 10.6, bw, 7.2))
    els.append(path(batch_rects_d(h_bars), fill=ter["base"], stroke="none"))
    els.append(path(arrow_d(clamp(fx + 6.0, 30.0, 92.0), fy, vx0 - 1.5, 63.0, 3.0), fill="none", stroke=ter["stroke"], sw=1.2, role="detail", dash="2.6,1.8"))
    return els


def arch_equivariant_force_field(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """34. SE(3)-Equivariant Neural Interatomic Force Field with radial cutoff & force vectors."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"eq_ff_{idx}")
    n_atoms = int(params.get("n_atoms", 7))

    cx, cy = 58.0, 64.0
    r_cut = 35.0
    atoms: List[Tuple[float, float, float]] = [(cx, cy, 5.0)]
    for k in range(n_atoms - 1):
        ang = math.radians(k * (360.0 / (n_atoms - 1)) + (idx % 7) * 13.0 + r.uniform(-12.0, 12.0))
        rad = r.uniform(17.0, 31.0)
        ax, ay = clamp(cx + rad * math.cos(ang), 22.0, 92.0), clamp(cy + rad * math.sin(ang), 22.0, 104.0)
        atoms.append((ax, ay, 3.4 + (k % 3) * 0.6))

    els: List[str] = [
        # Spherical radial interaction cutoff boundary r_cut
        circle(cx, cy, r_cut, fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"),
        circle(cx, cy, r_cut * 0.56, fill="none", stroke=p["base"], sw=0.95, role="detail"),
    ]

    # Pairwise radial edges within cutoff
    edge_segs = []
    for i in range(len(atoms)):
        for j in range(i + 1, len(atoms)):
            d = math.hypot(atoms[i][0] - atoms[j][0], atoms[i][1] - atoms[j][1])
            if d <= 35.0:
                edge_segs.append((atoms[i][0], atoms[i][1], atoms[j][0], atoms[j][1]))
    if edge_segs:
        els.append(path(batch_segments_d(edge_segs), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    # Equivariant predicted force vectors F_i = -grad E_i on atoms
    f_cmds = []
    for ai, (ax, ay, ar) in enumerate(atoms):
        ang = math.atan2(ay - cy, ax - cx) + (0.45 if ai > 0 else (idx % 6) * 0.9)
        flen = 11.5 if ai == 0 else (9.0 + r.uniform(-2.0, 3.0))
        ex, ey = clamp(ax + flen * math.cos(ang), 18.0, 95.0), clamp(ay + flen * math.sin(ang), 18.0, 110.0)
        f_cmds.append(arrow_d(ax, ay, ex, ey, 3.0))
    els.append(path(" ".join(f_cmds), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))

    # Draw atoms with depth-varied radii
    for ai, (ax, ay, ar) in enumerate(atoms):
        ap = acc if ai == 0 else (ter if ai % 2 == 0 else p)
        els.append(circle(ax, ay, ar, fill=ap["base"], stroke=ap["stroke"], sw=1.25, role="contour"))

    # Right scalar potential energy gauge bar
    ex0, ey0, ew, eh = 99.0, 26.0, 10.0, 76.0
    fill_h = 26.0 + 38.0 * r.random()
    els.append(rect(ex0, ey0, ew, eh, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(ex0 + 1.5, ey0 + eh - fill_h, ew - 3.0, fill_h - 1.5, rx=1.2, fill=ter["base"], stroke="none"))
    return els


def arch_vep_pathogenicity_matrix(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """35. Variant Effect Prediction (VEP) Deep Mutational Scanning pathogenicity heatmap."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"vep_{idx}")
    n_rows = int(params.get("rows", 6))
    n_cols = int(params.get("cols", 10))
    hot_cols = set(params.get("hot", [2, 3, 7]))

    mx0, my0, mw, mh = 18.0, 42.0, 92.0, 62.0
    cw, ch = mw / n_cols, mh / n_rows

    t_benign, t_vus, t_path = [], [], []
    wt_dots = []
    for ci in range(n_cols):
        is_hot = ci in hot_cols
        wt_r = (ci + idx) % n_rows
        for ri in range(n_rows):
            x = mx0 + ci * cw + 0.6
            y = my0 + ri * ch + 0.6
            w, h = cw - 1.2, ch - 1.2
            if ri == wt_r:
                t_benign.append((x, y, w, h))
                wt_dots.append((x + w * 0.5, y + h * 0.5))
            else:
                sc = (0.78 if is_hot else 0.25) + r.uniform(-0.22, 0.25)
                if sc >= 0.64:
                    t_path.append((x, y, w, h))
                elif sc >= 0.40:
                    t_vus.append((x, y, w, h))
                else:
                    t_benign.append((x, y, w, h))

    els: List[str] = [
        rect(mx0 - 1.0, my0 - 1.0, mw + 2.0, mh + 2.0, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour")
    ]
    if t_benign:
        els.append(path(batch_rects_d(t_benign), fill=p["tint"], stroke="none"))
    if t_vus:
        els.append(path(batch_rects_d(t_vus), fill=ter["base"], stroke="none"))
    if t_path:
        els.append(path(batch_rects_d(t_path), fill=acc["base"], stroke="none"))

    # Wild-type residue dots inside matrix
    els.append(path(batch_circles_d(wt_dots, 1.5), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85, role="detail"))

    # Highlighted clinical missense variant callout cell
    hc = sorted(hot_cols)[0] % n_cols
    hr = (hc + 2) % n_rows
    els.append(rect(mx0 + hc * cw + 0.4, my0 + hr * ch + 0.4, cw - 0.8, ch - 0.8, rx=1.0, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Top aligned mean pathogenicity / constraint profile curve
    tr_pts = []
    for ci in range(n_cols):
        cx = mx0 + (ci + 0.5) * cw
        val = 0.85 if ci in hot_cols else (0.20 + 0.35 * r.random())
        tr_pts.append((cx, 37.0 - val * 17.0))
    els.append(path(curve_d(tr_pts, close_y=37.0), fill=acc["tint"], stroke="none"))
    els.append(path(curve_d(tr_pts), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(line(mx0, 37.0, mx0 + mw, 37.0, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def arch_viral_escape_landscape(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """36. Viral immune escape (semantic shift) vs evolutionary fitness Pareto frontier landscape."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"escape_{idx}")
    n_bg = int(params.get("n_bg", 18))
    frontier_bow = float(params.get("bow", 1.0))

    x0, y0, x1, y1 = 20.0, 20.0, 108.0, 104.0
    # Upper-right high-escape + high-fitness quadrant shaded zone
    qx = x0 + 0.56 * (x1 - x0)
    qy = y0 + 0.44 * (y1 - y0)

    els: List[str] = [
        rect(qx, y0, x1 - qx, qy - y0, fill=acc["tint"], stroke="none"),
        path(batch_segments_d([(qx, y0, qx, y1), (x0, qy, x1, qy)]), fill="none", stroke=acc["shade"], sw=1.0, role="detail", dash="2.8,2.2"),
    ]

    # Neutral evolutionary drift cloud in lower-left / middle
    bg_pts = []
    for _ in range(n_bg):
        u = clamp(r.gauss(0.42, 0.18), 0.08, 0.84)
        v = clamp(r.gauss(0.36, 0.17), 0.08, 0.80)
        bg_pts.append((x0 + u * (x1 - x0), y1 - v * (y1 - y0)))
    els.append(path(batch_circles_d(bg_pts, 2.0), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Pareto-optimal escape frontier curve
    f_pts = []
    for k in range(25):
        u = 0.25 + 0.70 * (k / 24.0)
        v = clamp(0.92 - 0.58 * ((u - 0.25) / 0.70) ** (1.3 * frontier_bow), 0.22, 0.94)
        f_pts.append((x0 + u * (x1 - x0), y1 - v * (y1 - y0)))
    els.append(path(curve_d(f_pts), fill="none", stroke=ter["stroke"], sw=1.45, role="contour", dash="3.5,2"))

    # Highlighted high-escape variants along the Pareto frontier (diamonds)
    esc_indices = [8, 13, 18]
    for ei in esc_indices:
        ex, ey = f_pts[ei]
        ex = clamp(ex + r.uniform(-2.0, 2.0), qx - 6.0, x1 - 4.0)
        ey = clamp(ey + r.uniform(-2.0, 2.0), y0 + 4.0, qy + 6.0)
        els.append(polygon([(ex, ey - 3.6), (ex + 3.6, ey), (ex, ey + 3.6), (ex - 3.6, ey)], fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))

    # Wild-type strain origin marker + escape trajectory arrow
    wt = (x0 + 0.34 * (x1 - x0), y1 - 0.24 * (y1 - y0))
    els.append(circle(wt[0], wt[1], 3.2, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.append(path(curved_arrow_d(wt[0] + 3.0, wt[1] - 3.0, 62.0, 56.0, f_pts[13][0] - 4.5, f_pts[13][1] + 4.5, 3.4), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
    els.extend(axes_frame(x0, y0, x1, y1, p, n_xticks=4, n_yticks=4))
    return els


def arch_ligand_scaffold_hopping(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """37. Generative ligand scaffold hopping: seed core -> bioisostere novel core preserving pharmacophores."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    seed_n = int(params.get("seed_n", 6))
    hop_kind = params.get("hop", "bicyclic")
    rot = (idx % 5) * 9.0

    # Left seed molecule centered at (35, 64)
    lcx, lcy = 34.0, 64.0
    l_ring = regular_ring_pts(lcx, lcy, 13.5, seed_n, rot_deg=rot)
    # Conserved pharmacophore R-group anchors (top and bottom)
    la1 = (lcx - 3.0, 32.0)
    la2 = (lcx + 4.0, 96.0)

    # Right hopped novel bioisostere core centered at (93, 64)
    rcx, rcy = 93.0, 64.0
    ra1 = (rcx - 3.0, 32.0)
    ra2 = (rcx + 4.0, 96.0)

    els: List[str] = [
        # Dashed pharmacophore alignment lines linking conserved anchors across hop
        path(batch_segments_d([(la1[0] + 4.5, la1[1], ra1[0] - 4.5, ra1[1]), (la2[0] + 4.5, la2[1], ra2[0] - 4.5, ra2[1])]), fill="none", stroke=ter["shade"], sw=1.0, role="detail", dash="2.8,2.2"),
        # Seed core & linker stems
        polygon(l_ring, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"),
        circle(lcx, lcy, 6.2, fill="none", stroke=p["shade"], sw=1.0, role="detail"),
        path(batch_segments_d([(l_ring[0][0], l_ring[0][1], la1[0], la1[1]), (l_ring[seed_n // 2][0], l_ring[seed_n // 2][1], la2[0], la2[1])]), fill="none", stroke=p["stroke"], sw=1.35, role="contour"),
    ]

    # Hopped novel core geometry on right
    if hop_kind == "bicyclic":
        r1 = regular_ring_pts(rcx - 5.5, rcy, 10.5, 5, rot_deg=-90.0 + rot)
        r2 = regular_ring_pts(rcx + 6.5, rcy, 10.5, 6, rot_deg=30.0)
        els.append(polygon(r1, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(polygon(r2, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        t_top, t_bot = r1[0], r2[3]
    elif hop_kind == "spiro":
        r1 = regular_ring_pts(rcx, rcy - 8.5, 9.5, 5, rot_deg=-90.0)
        r2 = regular_ring_pts(rcx, rcy + 8.5, 9.5, 5, rot_deg=90.0)
        els.append(polygon(r1, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(polygon(r2, fill=acc["tint"], stroke=acc["stroke"], sw=1.4, role="contour"))
        els.append(circle(rcx, rcy, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        t_top, t_bot = r1[0], r2[0]
    else:  # bridged / macrocycle
        r_ring = regular_ring_pts(rcx, rcy, 14.0, 7 if hop_kind == "macrocycle" else 5, rot_deg=-90.0 + rot)
        els.append(polygon(r_ring, fill=acc["tint"], stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(line(r_ring[1][0], r_ring[1][1], r_ring[-1][0], r_ring[-1][1], stroke=acc["stroke"], sw=1.2, role="detail"))
        t_top, t_bot = r_ring[0], r_ring[len(r_ring) // 2]

    els.append(path(batch_segments_d([(t_top[0], t_top[1], ra1[0], ra1[1]), (t_bot[0], t_bot[1], ra2[0], ra2[1])]), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    # Conserved pharmacophore anchor spheres (matching colors on left & right)
    els.append(path(batch_circles_d([la1, ra1], 4.2), fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
    els.append(path(batch_circles_d([la2, ra2], 4.2), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Central generative scaffold-hop transformation arrow + latent sparkles
    els.append(path(arrow_d(52.0, 64.0, 74.0, 64.0, 3.8), fill="none", stroke=acc["stroke"], sw=1.55, role="contour"))
    els.append(circle(63.0, 54.0, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    els.append(circle(63.0, 74.0, 2.2, fill=ter["base"], stroke=ter["stroke"], sw=0.9, role="detail"))
    return els


def arch_pocket_pharmacophore_3d(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """38. Structure-based binding pocket cavity with 3D pharmacophore features & generated ligand."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"pocket_{idx}")
    pocket_shape = params.get("shape", "deep_cleft")

    # Sculpted concave protein receptor pocket wall
    if pocket_shape == "shallow_groove":
        wall = [(18.0, 92.0), (18.0, 60.0), (34.0, 72.0), (64.0, 82.0), (94.0, 72.0), (110.0, 58.0), (110.0, 96.0), (88.0, 108.0), (40.0, 108.0)]
        l_cx, l_cy = 64.0, 52.0
    else:  # deep_cleft / allosteric_tunnel
        wall = [(20.0, 24.0), (36.0, 22.0), (42.0, 50.0), (50.0, 78.0), (64.0, 86.0), (80.0, 78.0), (88.0, 50.0), (94.0, 22.0), (108.0, 26.0), (108.0, 86.0), (88.0, 108.0), (40.0, 108.0), (20.0, 86.0)]
        l_cx, l_cy = 64.0, 55.0

    els: List[str] = [
        path(smooth_curve_d(wall, close=True, tension=0.2), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour")
    ]

    # 3D Pharmacophore feature spheres inside binding site (HBD, HBA, Hydrophobic aromatic)
    ph1 = (clamp(l_cx - 16.0 + r.uniform(-2, 2), 34.0, 54.0), clamp(l_cy - 10.0 + r.uniform(-2, 2), 32.0, 58.0))
    ph2 = (clamp(l_cx + 16.0 + r.uniform(-2, 2), 74.0, 94.0), clamp(l_cy - 8.0 + r.uniform(-2, 2), 32.0, 58.0))
    ph3 = (l_cx + r.uniform(-3, 3), clamp(l_cy + 16.0, 62.0, 78.0))

    els.append(circle(ph1[0], ph1[1], 7.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
    els.append(circle(ph2[0], ph2[1], 7.5, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="detail"))
    els.append(circle(ph3[0], ph3[1], 8.2, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    # Generated ligand skeleton matching pharmacophore points
    ring = regular_ring_pts(l_cx, l_cy, 10.5, 6 if idx % 2 == 0 else 5, rot_deg=idx * 12.0)
    els.append(polygon(ring, fill=WHITE_LUMEN, stroke=acc["stroke"], sw=1.45, role="contour"))
    lig_segs = [(ring[0][0], ring[0][1], ph1[0], ph1[1]), (ring[1][0], ring[1][1], ph2[0], ph2[1]), (ring[3][0], ring[3][1], ph3[0], ph3[1])]
    els.append(path(batch_segments_d(lig_segs), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
    els.append(circle(ph1[0], ph1[1], 3.0, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    els.append(circle(ph2[0], ph2[1], 3.0, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(circle(ph3[0], ph3[1], 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # H-bond dashed struts to receptor pocket wall residues
    hb = [(ph1[0] - 5.0, ph1[1] + 2.0, 39.0, ph1[1] + 5.0), (ph2[0] + 5.0, ph2[1] + 2.0, 89.0, ph2[1] + 5.0), (ph3[0], ph3[1] + 4.0, l_cx, 85.0)]
    els.append(path(batch_segments_d(hb), fill="none", stroke=p["stroke"], sw=1.1, role="detail", dash="2.2,1.8"))
    return els


def arch_active_learning_dbtl_loop(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """39. Active-learning DBTL (Design-Build-Test-Learn) closed-loop autonomous bio-design cycle."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    quat = PALETTES[QUATERNARY_MAP[pal]]
    rot_offset = int(params.get("rot", 0))
    n_iter = int(params.get("iters", 3))

    # 4 quadrant stage cards: Top=Design, Right=Build, Bottom=Test, Left=Learn
    stages = [
        (64.0, 28.0, acc, "design"),
        (98.0, 64.0, ter, "build"),
        (64.0, 100.0, p, "test"),
        (30.0, 64.0, quat, "learn"),
    ]
    # Rotate stage order slightly for geometric diversity when specified
    if rot_offset:
        stages = stages[rot_offset % 4:] + stages[:rot_offset % 4]

    els: List[str] = []
    # Curved clockwise directional cycle arrows between the 4 quadrants
    arc_specs = [
        (78.0, 30.0, 96.0, 34.0, 98.0, 52.0),
        (98.0, 76.0, 96.0, 94.0, 78.0, 98.0),
        (50.0, 98.0, 32.0, 94.0, 30.0, 76.0),
        (30.0, 52.0, 32.0, 34.0, 50.0, 30.0),
    ]
    for k, (x1, y1, cx, cy, x2, y2) in enumerate(arc_specs):
        ap = acc if k == (idx % 4) else p
        els.append(path(curved_arrow_d(x1, y1, cx, cy, x2, y2, 3.6), fill="none", stroke=ap["stroke"], sw=1.45, role="contour"))

    # Draw 4 DBTL stage cards with domain-specific miniature vector glyphs inside
    for sx, sy, sp, kind in stages:
        els.append(rect(sx - 13.5, sy - 10.5, 27.0, 21.0, rx=4.2, fill=sp["tint"], stroke=sp["stroke"], sw=1.4, role="contour"))
        if kind == "design":
            # Mini molecular ring / folded helix
            ring = regular_ring_pts(sx, sy, 5.5, 6, rot_deg=idx * 15.0)
            els.append(polygon(ring, fill=sp["base"], stroke=sp["stroke"], sw=1.0, role="detail"))
        elif kind == "build":
            # Mini DNA plasmid / synthesis bars
            els.append(circle(sx, sy, 5.6, fill="none", stroke=sp["stroke"], sw=1.25, role="detail"))
            els.append(path(f"M {fmt(sx - 5.6)} {fmt(sy)} A 5.6 5.6 0 0 1 {fmt(sx + 2.0)} {fmt(sy - 5.2)}", fill="none", stroke=acc["stroke"], sw=1.6, role="detail"))
        elif kind == "test":
            # Mini 2x3 assay microplate wells
            wells = [(sx - 6.0 + c * 6.0, sy - 3.0 + rr * 6.0) for rr in range(2) for c in range(3)]
            els.append(path(batch_circles_d(wells, 1.8), fill=sp["base"], stroke=sp["stroke"], sw=0.85, role="detail"))
        else:  # learn
            # Mini 2-layer surrogate neural network
            nn_segs = [(sx - 6.5, sy - 4.0, sx + 6.5, sy - 3.0), (sx - 6.5, sy - 4.0, sx + 6.5, sy + 3.0), (sx - 6.5, sy + 4.0, sx + 6.5, sy - 3.0), (sx - 6.5, sy + 4.0, sx + 6.5, sy + 3.0)]
            els.append(path(batch_segments_d(nn_segs), fill="none", stroke=sp["stroke"], sw=0.95, role="detail"))
            els.append(path(batch_circles_d([(sx - 6.5, sy - 4.0), (sx - 6.5, sy + 4.0), (sx + 6.5, sy - 3.0), (sx + 6.5, sy + 3.0)], 1.9), fill=sp["base"], stroke=sp["stroke"], sw=0.85, role="detail"))

    # Center iterative fitness improvement sparkline badge
    els.append(circle(64.0, 64.0, 14.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    sp_pts = [(54.0 + k * (20.0 / max(2, n_iter)), 71.0 - (k + 1) * (13.0 / (n_iter + 1)) - (k % 2) * 1.4) for k in range(n_iter + 1)]
    els.append(path(curve_d(sp_pts), fill="none", stroke=acc["stroke"], sw=1.4, role="contour"))
    els.append(circle(sp_pts[-1][0], sp_pts[-1][1], 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


def arch_bayesian_opt_protein_fitness(idx: int, pal: str, params: Dict[str, Any]) -> List[str]:
    """40. Bayesian Optimization GP surrogate mean + uncertainty ribbon & acquisition peak selection."""
    p = PALETTES[pal]
    acc = PALETTES[ACCENT_MAP[pal]]
    ter = PALETTES[TERTIARY_MAP[pal]]
    r = rng_for(f"bo_gp_{idx}")
    obs_us = sorted(params.get("obs", [0.14, 0.36, 0.62, 0.88]))
    best_u = float(params.get("next_u", 0.74))

    x0, x1 = 20.0, 108.0
    # Upper GP posterior panel: y in [18, 68]
    yu0, yu1 = 18.0, 68.0
    # Lower Acquisition (EI/UCB) panel: y in [78, 106]
    yl0, yl1 = 78.0, 106.0

    def mu_fn(u: float) -> float:
        return 0.48 + 0.28 * math.sin(2.4 * math.pi * u + idx * 0.35) + 0.14 * math.cos(4.2 * math.pi * u)

    def sig_fn(u: float) -> float:
        d = min(abs(u - ou) for ou in obs_us)
        return clamp(0.03 + 0.92 * d, 0.03, 0.24)

    n_s = 48
    upper_pts, lower_pts, mean_pts, acq_pts = [], [], [], []
    acq_peak = (x0 + best_u * (x1 - x0), yl0 + 4.0)
    max_acq = -1.0
    for i in range(n_s + 1):
        u = i / n_s
        px = x0 + 2.0 + u * (x1 - x0 - 4.0)
        m = mu_fn(u)
        s = sig_fn(u)
        mean_pts.append((px, clamp(yu1 - 4.0 - m * (yu1 - yu0 - 10.0), yu0 + 3.0, yu1 - 3.0)))
        upper_pts.append((px, clamp(yu1 - 4.0 - (m + s) * (yu1 - yu0 - 10.0), yu0 + 2.0, yu1 - 2.0)))
        lower_pts.append((px, clamp(yu1 - 4.0 - (m - s) * (yu1 - yu0 - 10.0), yu0 + 2.0, yu1 - 2.0)))

        # Acquisition score (UCB / EI peak at high mean + high uncertainty near best_u)
        aq = 0.12 + 0.84 * math.exp(-((u - best_u) / 0.095) ** 2) + 0.32 * math.exp(-((u - 0.25) / 0.08) ** 2)
        aq = clamp(aq, 0.08, 0.98)
        apy = yl1 - 2.0 - aq * (yl1 - yl0 - 5.0)
        acq_pts.append((px, apy))
        if aq > max_acq:
            max_acq = aq
            acq_peak = (px, apy)

    ribbon_poly = upper_pts + list(reversed(lower_pts))
    els: List[str] = [
        # GP +/-2sigma uncertainty ribbon
        path(curve_d(ribbon_poly, close=True), fill=p["tint"], stroke="none"),
        path(curve_d(upper_pts), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="2.5,2"),
        path(curve_d(lower_pts), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="2.5,2"),
        path(curve_d(mean_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"),
    ]

    # Observed wet-lab assay dots where uncertainty pinches to zero
    obs_pts = [(x0 + 2.0 + ou * (x1 - x0 - 4.0), clamp(yu1 - 4.0 - mu_fn(ou) * (yu1 - yu0 - 10.0), yu0 + 3.0, yu1 - 3.0)) for ou in obs_us]
    els.append(path(batch_circles_d(obs_pts, 2.5), fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))

    # Lower acquisition panel (EI / UCB)
    els.append(path(curve_d(acq_pts, close_y=yl1), fill=acc["tint"], stroke="none"))
    els.append(path(curve_d(acq_pts), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))

    # Vertical dashed selection line from acquisition peak up into GP surrogate
    els.append(line(acq_peak[0], yu0 + 3.0, acq_peak[0], yl1, stroke=acc["stroke"], sw=1.15, role="detail", dash="3,2"))
    els.append(circle(acq_peak[0], acq_peak[1], 2.8, fill=acc["base"], stroke=acc["stroke"], sw=1.15, role="contour"))

    els.extend(axes_frame(x0, yu0, x1, yu1, p, n_xticks=4, n_yticks=3))
    els.extend(axes_frame(x0, yl0, x1, yl1, p, n_xticks=4, n_yticks=2))
    return els


ARCHETYPES: Dict[str, Callable[[int, str, Dict[str, Any]], List[str]]] = {
    "transformer_attention_matrix": arch_transformer_attention_matrix,
    "multihead_token_stream": arch_multihead_token_stream,
    "rotary_pos_encoding": arch_rotary_pos_encoding,
    "masked_lm_pretraining": arch_masked_lm_pretraining,
    "autoregressive_seq_gen": arch_autoregressive_seq_gen,
    "lora_adapter_finetune": arch_lora_adapter_finetune,
    "msa_coevolution_arcs": arch_msa_coevolution_arcs,
    "contact_distogram_map": arch_contact_distogram_map,
    "evoformer_triangle_block": arch_evoformer_triangle_block,
    "axial_msa_attention": arch_axial_msa_attention,
    "phylogenetic_fitness_tree": arch_phylogenetic_fitness_tree,
    "se3_diffusion_trajectory": arch_se3_diffusion_trajectory,
    "ipa_rigid_frame_update": arch_ipa_rigid_frame_update,
    "denovo_binder_docking": arch_denovo_binder_docking,
    "inverse_folding_graph": arch_inverse_folding_graph,
    "motif_scaffolding_inpaint": arch_motif_scaffolding_inpaint,
    "all_atom_cofolding": arch_all_atom_cofolding,
    "symmetry_oligomer_design": arch_symmetry_oligomer_design,
    "plddt_confidence_track": arch_plddt_confidence_track,
    "pae_domain_matrix": arch_pae_domain_matrix,
    "ramachandran_contours": arch_ramachandran_contours,
    "docking_energy_funnel": arch_docking_energy_funnel,
    "cryoem_density_fit": arch_cryoem_density_fit,
    "md_conformational_ensemble": arch_md_conformational_ensemble,
    "dna_token_regulatory_track": arch_dna_token_regulatory_track,
    "enhancer_promoter_loop": arch_enhancer_promoter_loop,
    "motif_saliency_logo": arch_motif_saliency_logo,
    "splice_variant_track": arch_splice_variant_track,
    "scfm_masked_gene_pretrain": arch_scfm_masked_gene_pretrain,
    "perturb_latent_vector_shift": arch_perturb_latent_vector_shift,
    "gene_regulatory_attn_graph": arch_gene_regulatory_attn_graph,
    "multimodal_omic_alignment": arch_multimodal_omic_alignment,
    "gnn_message_passing": arch_gnn_message_passing,
    "equivariant_force_field": arch_equivariant_force_field,
    "vep_pathogenicity_matrix": arch_vep_pathogenicity_matrix,
    "viral_escape_landscape": arch_viral_escape_landscape,
    "ligand_scaffold_hopping": arch_ligand_scaffold_hopping,
    "pocket_pharmacophore_3d": arch_pocket_pharmacophore_3d,
    "active_learning_dbtl_loop": arch_active_learning_dbtl_loop,
    "bayesian_opt_protein_fitness": arch_bayesian_opt_protein_fitness,
}


# ---------------------------------------------------------------------------
# 1,000 Scientifically Distinct Icon Specifications (40 Archetypes x 25 each)
# ---------------------------------------------------------------------------

def _build_specs() -> List[Dict[str, Any]]:
    """Build exactly 1,000 unique, scientifically grounded icon specs across all 40 archetypes."""
    specs: List[Dict[str, Any]] = []

    def add_group(
        arch: str,
        category: str,
        collection: str,
        ontology: List[str],
        items: Sequence[Tuple[str, str, str, Dict[str, Any], List[str]]],
    ) -> None:
        assert len(items) == 25, f"Archetype {arch} has {len(items)} items != 25"
        for slug, title, pal, params, tags in items:
            specs.append(
                {
                    "id": f"{EXPECTED_PREFIX}{slug}",
                    "title": title,
                    "category": category,
                    "collection": collection,
                    "palette": pal,
                    "arch": arch,
                    "params": params,
                    "tags": tags,
                    "ontology": ontology,
                }
            )

    # 1. Transformer Attention Matrices (25)
    add_group(
        "transformer_attention_matrix", "signaling-arrows", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474", "EDAM:topic_0080"],
        [
            ("attn_full_plm_6x6", "Full Bidirectional Protein LM Attention Matrix", "slate_blue", {"n": 6, "pattern": "full"}, ["transformer", "attention", "protein-lm"]),
            ("attn_full_plm_8x8", "High-Resolution Residue Self-Attention Matrix", "sage_teal", {"n": 8, "pattern": "full"}, ["self-attention", "residue-map"]),
            ("attn_causal_dna_7x7", "Causal Autoregressive DNA Attention Matrix", "terracotta", {"n": 7, "pattern": "causal"}, ["causal-attention", "dna-lm"]),
            ("attn_causal_protein_9x9", "Causal Protein Sequence Generation Attention", "dusty_plum", {"n": 9, "pattern": "causal"}, ["autoregressive", "protein-design"]),
            ("attn_sliding_win_8x8", "Sliding-Window Local Context Attention Matrix", "muted_ochre", {"n": 8, "pattern": "diagonal_band", "band": 1}, ["sliding-window", "local-attention"]),
            ("attn_banded_helix_9x9", "Banded Secondary-Structure Attention Matrix", "slate_blue", {"n": 9, "pattern": "diagonal_band", "band": 2}, ["banded-attention", "secondary-structure"]),
            ("attn_global_sink_7x7", "Attention Sink CLS Token Matrix", "terracotta", {"n": 7, "pattern": "global_sink", "sink": 0}, ["attention-sink", "cls-token"]),
            ("attn_global_center_8x8", "Active-Site Anchor Global Attention Matrix", "sage_teal", {"n": 8, "pattern": "global_sink", "sink": 3}, ["global-attention", "active-site"]),
            ("attn_block_sparse_9x9", "Block-Sparse Domain-Partitioned Attention", "lab_graphite", {"n": 9, "pattern": "block_sparse"}, ["block-sparse", "long-context"]),
            ("attn_block_sparse_6x6", "TAD-Block Chromatin Attention Matrix", "dusty_plum", {"n": 6, "pattern": "block_sparse"}, ["chromatin-domain", "block-attention"]),
            ("attn_dilated_long_8x8", "Dilated Long-Range Genomic Attention Matrix", "slate_blue", {"n": 8, "pattern": "dilated"}, ["dilated-attention", "genomics"]),
            ("attn_dilated_enhancer_9x9", "Dilated Regulatory Element Attention Matrix", "muted_ochre", {"n": 9, "pattern": "dilated"}, ["regulatory-dna", "dilated"]),
            ("attn_long_range_contact_8x8", "Long-Range Tertiary Contact Attention Head", "terracotta", {"n": 8, "pattern": "long_range_loop"}, ["tertiary-contact", "attention-head"]),
            ("attn_disulfide_bridge_7x7", "Cysteine-Bridge Attention Weight Matrix", "sage_teal", {"n": 7, "pattern": "long_range_loop"}, ["disulfide", "protein-attention"]),
            ("attn_cross_ligand_7x7", "Protein-Ligand Cross-Attention Weight Matrix", "dusty_plum", {"n": 7, "pattern": "cross_attn"}, ["cross-attention", "multimodal"]),
            ("attn_cross_dna_prot_8x8", "DNA-Protein Interface Cross-Attention Map", "slate_blue", {"n": 8, "pattern": "cross_attn"}, ["protein-dna", "cross-attention"]),
            ("attn_strided_exon_8x8", "Strided Multi-Exon Genomic Attention Matrix", "muted_ochre", {"n": 8, "pattern": "strided"}, ["strided-attention", "splicing"]),
            ("attn_strided_period_9x9", "Periodic Coiled-Coil Strided Attention Map", "lab_graphite", {"n": 9, "pattern": "strided"}, ["coiled-coil", "periodic-attention"]),
            ("attn_flash_tiled_6x6", "Memory-Efficient Tiled Softmax Attention", "sage_teal", {"n": 6, "pattern": "causal"}, ["tiled-attention", "softmax"]),
            ("attn_rna_basepair_8x8", "RNA Base-Pairing Structural Attention Matrix", "terracotta", {"n": 8, "pattern": "long_range_loop"}, ["rna-lm", "base-pairing"]),
            ("attn_antibody_cdr_7x7", "Antibody CDR Loop Self-Attention Matrix", "dusty_plum", {"n": 7, "pattern": "global_sink", "sink": 4}, ["antibody-lm", "cdr-loop"]),
            ("attn_enzyme_pocket_9x9", "Catalytic Pocket Attention Weight Heatmap", "slate_blue", {"n": 9, "pattern": "full"}, ["enzyme-ai", "attention-heatmap"]),
            ("attn_promoter_window_7x7", "Promoter Window Local Banded Attention", "muted_ochre", {"n": 7, "pattern": "diagonal_band", "band": 1}, ["promoter", "local-attention"]),
            ("attn_multimer_chain_8x8", "Inter-Chain Multimer Cross-Attention Matrix", "lab_graphite", {"n": 8, "pattern": "block_sparse"}, ["multimer", "inter-chain"]),
            ("attn_single_cell_gene_6x6", "Single-Cell Gene-Gene Self-Attention Matrix", "sage_teal", {"n": 6, "pattern": "cross_attn"}, ["single-cell-fm", "gene-attention"]),
        ],
    )

    # 2. Multi-Head Token Streams (25)
    add_group(
        "multihead_token_stream", "signaling-arrows", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474", "EDAM:topic_0080"],
        [
            ("mh_stream_3head_protein", "Three-Head Protein Residue Token Stream", "slate_blue", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["multi-head", "token-stream", "protein-lm"]),
            ("mh_stream_4head_genomic", "Four-Head Genomic Sequence Token Stream", "sage_teal", {"n_tok": 7, "n_heads": 4, "res_side": "right"}, ["multi-head", "genomic-lm"]),
            ("mh_stream_qkv_proj_5tok", "Query-Key-Value Multi-Head Projection Stream", "terracotta", {"n_tok": 5, "n_heads": 3, "res_side": "right"}, ["qkv", "attention-heads"]),
            ("mh_stream_grouped_query", "Grouped-Query Attention Bio-Token Stream", "dusty_plum", {"n_tok": 6, "n_heads": 4, "res_side": "right"}, ["gqa", "efficient-transformer"]),
            ("mh_stream_multi_query", "Multi-Query Shared-KV Sequence Stream", "muted_ochre", {"n_tok": 7, "n_heads": 3, "res_side": "right"}, ["mqa", "sequence-model"]),
            ("mh_stream_residual_norm", "Pre-LayerNorm Residual Attention Stream", "lab_graphite", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["residual-stream", "layernorm"]),
            ("mh_stream_cross_modal", "Multimodal Bio-Token Routing Head Stream", "slate_blue", {"n_tok": 5, "n_heads": 4, "res_side": "right"}, ["multimodal", "token-routing"]),
            ("mh_stream_codon_tokens", "Codon-Triplet Multi-Head Encoder Stream", "sage_teal", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["codon-model", "dna-lm"]),
            ("mh_stream_aa_embedding", "Amino Acid Token Multi-Head Aggregation", "terracotta", {"n_tok": 7, "n_heads": 4, "res_side": "right"}, ["amino-acid", "embedding"]),
            ("mh_stream_kmer_dna", "DNA k-mer Multi-Head Contextualization", "dusty_plum", {"n_tok": 5, "n_heads": 3, "res_side": "right"}, ["k-mer", "dna-tokens"]),
            ("mh_stream_bpe_genome", "Byte-Pair Encoded Genome Token Stream", "muted_ochre", {"n_tok": 6, "n_heads": 4, "res_side": "right"}, ["bpe", "genomic-tokenization"]),
            ("mh_stream_struct_tokens", "3D Structural Alphabet Token Head Stream", "slate_blue", {"n_tok": 7, "n_heads": 3, "res_side": "right"}, ["structure-tokens", "foldseek"]),
            ("mh_stream_plm_layer", "Deep Protein Encoder Multi-Head Layer", "lab_graphite", {"n_tok": 6, "n_heads": 4, "res_side": "right"}, ["protein-encoder", "transformer-layer"]),
            ("mh_stream_gene_rank", "Single-Cell Ranked Gene Token Stream", "sage_teal", {"n_tok": 5, "n_heads": 3, "res_side": "right"}, ["single-cell", "gene-tokens"]),
            ("mh_stream_smiles_chem", "Molecular Token Multi-Head Attention Stream", "terracotta", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["chemical-lm", "multi-head"]),
            ("mh_stream_antibody_vhvl", "Paired Heavy-Light Chain Token Head Stream", "dusty_plum", {"n_tok": 7, "n_heads": 4, "res_side": "right"}, ["antibody", "paired-chains"]),
            ("mh_stream_rna_nuc", "RNA Nucleotide Multi-Head Folding Stream", "muted_ochre", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["rna-lm", "nucleotide-tokens"]),
            ("mh_stream_glycan_seq", "Glycan Branch Token Multi-Head Stream", "slate_blue", {"n_tok": 5, "n_heads": 4, "res_side": "right"}, ["glycomics", "token-stream"]),
            ("mh_stream_peptide_mhc", "Peptide-MHC Binding Multi-Head Stream", "sage_teal", {"n_tok": 7, "n_heads": 3, "res_side": "right"}, ["immunopeptidomics", "mhc"]),
            ("mh_stream_promoter_motif", "Promoter Element Multi-Head Feature Stream", "terracotta", {"n_tok": 6, "n_heads": 4, "res_side": "right"}, ["promoter-ai", "multi-head"]),
            ("mh_stream_splice_context", "Splice-Junction Multi-Head Context Stream", "lab_graphite", {"n_tok": 5, "n_heads": 3, "res_side": "right"}, ["splice-ai", "context-stream"]),
            ("mh_stream_crispr_guide", "Guide-RNA Target Scoring Head Stream", "dusty_plum", {"n_tok": 7, "n_heads": 4, "res_side": "right"}, ["crispr-ai", "guide-design"]),
            ("mh_stream_enzyme_ec", "Enzyme Function Multi-Head Classifier Stream", "muted_ochre", {"n_tok": 6, "n_heads": 3, "res_side": "right"}, ["enzyme-classification", "plm"]),
            ("mh_stream_epigenome_bin", "Epigenomic Bin Token Multi-Head Stream", "slate_blue", {"n_tok": 5, "n_heads": 4, "res_side": "right"}, ["epigenomics", "transformer"]),
            ("mh_stream_long_stripe", "Ring-Parallel Long-Context Token Stream", "sage_teal", {"n_tok": 7, "n_heads": 3, "res_side": "right"}, ["ring-attention", "long-context"]),
        ],
    )

    # 3. Rotary Positional Encoding & Harmonic Phase (25)
    add_group(
        "rotary_pos_encoding", "signaling-arrows", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474", "EDAM:topic_0080"],
        [
            ("rope_rotary_phase_4dial", "Rotary Positional Embedding (RoPE) Phase Dials", "slate_blue", {"mode": "rope", "n_dials": 4, "freq": 1.1, "phase": 0.2}, ["rope", "positional-encoding"]),
            ("rope_long_context_ntk", "NTK-Scaled Long-Context RoPE Extension", "sage_teal", {"mode": "rope", "n_dials": 4, "freq": 0.75, "phase": 0.5}, ["ntk-scaling", "long-context"]),
            ("rope_yarn_interpolation", "YaRN Context-Window Rotary Interpolation", "terracotta", {"mode": "rope", "n_dials": 3, "freq": 0.9, "phase": 0.8}, ["yarn", "rope"]),
            ("rope_protein_residue_pos", "Protein Residue Relative Rotary Embedding", "dusty_plum", {"mode": "rope", "n_dials": 4, "freq": 1.35, "phase": 0.1}, ["protein-lm", "rope"]),
            ("rope_megabase_dna_pos", "Megabase DNA Rotary Frequency Spectrum", "muted_ochre", {"mode": "rope", "n_dials": 3, "freq": 0.65, "phase": 1.1}, ["megabase-dna", "rope"]),
            ("alibi_linear_bias_decay", "ALiBi Distance-Penalized Attention Bias", "slate_blue", {"mode": "alibi", "n_dials": 4, "freq": 1.2, "phase": 0.3}, ["alibi", "distance-bias"]),
            ("alibi_genomic_horizon", "ALiBi Genomic Horizon Attention Decay", "sage_teal", {"mode": "alibi", "n_dials": 3, "freq": 0.85, "phase": 0.7}, ["alibi", "genomics"]),
            ("alibi_steep_local_head", "Steep-Slope Local Head ALiBi Bias Profile", "terracotta", {"mode": "alibi", "n_dials": 4, "freq": 1.75, "phase": 0.4}, ["alibi", "local-head"]),
            ("alibi_flat_global_head", "Gentle-Slope Global Head ALiBi Profile", "lab_graphite", {"mode": "alibi", "n_dials": 3, "freq": 0.55, "phase": 0.9}, ["alibi", "global-head"]),
            ("sinusoid_harmonic_3band", "Multi-Frequency Sinusoidal Positional Encoding", "dusty_plum", {"mode": "rope", "n_dials": 3, "freq": 1.5, "phase": 0.0}, ["sinusoidal", "harmonics"]),
            ("rope_3d_spatial_axial", "3D Spatial Axial Rotary Coordinate Encoding", "muted_ochre", {"mode": "rope", "n_dials": 4, "freq": 1.25, "phase": 1.3}, ["3d-rope", "spatial-encoding"]),
            ("rope_helix_36_period", "Alpha-Helix 3.6-Residue Harmonic Encoding", "slate_blue", {"mode": "rope", "n_dials": 4, "freq": 1.65, "phase": 0.6}, ["alpha-helix", "periodicity"]),
            ("rope_dna_105_bp_phase", "B-DNA 10.5-bp Helical Phase Encoding", "sage_teal", {"mode": "rope", "n_dials": 3, "freq": 1.4, "phase": 0.25}, ["dna-periodicity", "phase"]),
            ("rope_nucleosome_147bp", "Nucleosome Repeat Periodic Positional Phase", "terracotta", {"mode": "rope", "n_dials": 4, "freq": 0.95, "phase": 1.0}, ["nucleosome", "chromatin"]),
            ("rope_relative_seq_sep", "Relative Sequence-Separation Phase Shift", "dusty_plum", {"mode": "rope", "n_dials": 3, "freq": 1.15, "phase": 0.45}, ["relative-position", "protein"]),
            ("alibi_multichain_gap", "Multi-Chain Offset Position Bias Profile", "muted_ochre", {"mode": "alibi", "n_dials": 4, "freq": 1.45, "phase": 0.15}, ["multimer", "chain-offset"]),
            ("rope_codon_frame_3nt", "Reading-Frame 3-Nucleotide Phase Encoding", "lab_graphite", {"mode": "rope", "n_dials": 3, "freq": 1.85, "phase": 0.55}, ["codon-frame", "periodicity"]),
            ("rope_circular_plasmid", "Circular Plasmid Wrap-Around Rotary Phase", "slate_blue", {"mode": "rope", "n_dials": 4, "freq": 1.05, "phase": 1.5}, ["plasmid", "circular-dna"]),
            ("rope_cyclic_peptide_pos", "Cyclic Peptide Periodic Boundary Encoding", "sage_teal", {"mode": "rope", "n_dials": 3, "freq": 1.3, "phase": 0.85}, ["cyclic-peptide", "periodic"]),
            ("alibi_enhancer_decay", "Distance-Decaying Enhancer Attention Bias", "terracotta", {"mode": "alibi", "n_dials": 4, "freq": 1.0, "phase": 0.6}, ["enhancer-distance", "alibi"]),
            ("rope_complex_pair_rot", "Complex-Plane Query-Key Rotation Pairs", "dusty_plum", {"mode": "rope", "n_dials": 4, "freq": 1.55, "phase": 0.35}, ["complex-rotation", "rope"]),
            ("rope_long_conv_filter", "Implicit Long-Convolution Frequency Filter", "muted_ochre", {"mode": "rope", "n_dials": 3, "freq": 0.72, "phase": 1.25}, ["long-convolution", "state-space"]),
            ("alibi_ssm_exp_decay", "State-Space Exponential Memory Decay Kernel", "lab_graphite", {"mode": "alibi", "n_dials": 3, "freq": 1.35, "phase": 0.2}, ["state-space", "selective-ssm"]),
            ("rope_fourier_distance", "Fourier Feature 3D Distance Encoding", "slate_blue", {"mode": "rope", "n_dials": 4, "freq": 1.7, "phase": 0.95}, ["fourier-features", "3d-geometry"]),
            ("rope_reverse_complement", "Reverse-Complement Equivariant DNA Phase", "sage_teal", {"mode": "rope", "n_dials": 4, "freq": 1.02, "phase": 1.4}, ["reverse-complement", "dna-lm"]),
        ],
    )

    # 4. Masked Language Modeling Pretraining (25)
    add_group(
        "masked_lm_pretraining", "proteins-molecules", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474", "EDAM:topic_0078"],
        [
            ("mlm_protein_15pct_mask", "Masked Protein Language Modeling (15% Mask)", "slate_blue", {"n_tok": 8, "masks": [2, 5]}, ["mlm", "protein-lm", "self-supervised"]),
            ("mlm_plm_bidirectional", "Bidirectional Residue Masked Reconstruction", "sage_teal", {"n_tok": 9, "masks": [3, 6]}, ["bidirectional", "residue-recovery"]),
            ("mlm_span_infilling_loop", "CDR Loop Span-Infilling Masked Modeling", "terracotta", {"n_tok": 8, "masks": [3, 4]}, ["span-infilling", "antibody"]),
            ("mlm_active_site_mask", "Catalytic Triad Masked-Residue Inference", "dusty_plum", {"n_tok": 9, "masks": [2, 7]}, ["active-site", "zero-shot"]),
            ("mlm_zero_shot_mutant", "Zero-Shot Single-Site Mutation Logit Scoring", "muted_ochre", {"n_tok": 8, "masks": [4]}, ["zero-shot", "variant-scoring"]),
            ("mlm_multimodal_seq_str", "Joint Sequence-Structure Masked Objective", "slate_blue", {"n_tok": 9, "masks": [1, 5]}, ["multimodal-plm", "masked-modeling"]),
            ("mlm_dna_promoter_mask", "Masked Nucleotide Promoter Self-Supervision", "sage_teal", {"n_tok": 10, "masks": [3, 7]}, ["dna-lm", "masked-nucleotide"]),
            ("mlm_codon_synonymous", "Masked Codon-Level Self-Supervised Objective", "terracotta", {"n_tok": 8, "masks": [1, 6]}, ["codon-lm", "self-supervised"]),
            ("mlm_rna_stem_infill", "RNA Stem-Loop Masked Base Reconstruction", "dusty_plum", {"n_tok": 9, "masks": [2, 6]}, ["rna-lm", "stem-loop"]),
            ("mlm_discrete_diffusion", "Absorbing-State Discrete Masked Diffusion", "lab_graphite", {"n_tok": 8, "masks": [1, 4, 7]}, ["masked-diffusion", "discrete-diffusion"]),
            ("mlm_msa_column_mask", "MSA Masked Homolog Column Reconstruction", "muted_ochre", {"n_tok": 9, "masks": [4, 8]}, ["msa-transformer", "mlm"]),
            ("mlm_epistasis_double", "Double-Mutant Epistasis Dual-Mask Scoring", "slate_blue", {"n_tok": 8, "masks": [2, 6]}, ["epistasis", "double-mutant"]),
            ("mlm_pseudo_likelihood", "Pseudo-Log-Likelihood Sequence Scoring", "sage_teal", {"n_tok": 10, "masks": [4, 6]}, ["pll", "protein-fitness"]),
            ("mlm_antibody_paratope", "Antibody Paratope Masked Affinity Maturation", "terracotta", {"n_tok": 8, "masks": [3, 5]}, ["affinity-maturation", "antibody"]),
            ("mlm_peptide_cleavage", "Protease Cleavage Site Masked Prediction", "dusty_plum", {"n_tok": 9, "masks": [4]}, ["protease", "masked-prediction"]),
            ("mlm_signal_peptide", "N-Terminal Signal Peptide Masked Modeling", "muted_ochre", {"n_tok": 8, "masks": [0, 2]}, ["signal-peptide", "protein-lm"]),
            ("mlm_transmembrane_span", "Transmembrane Helix Masked Residue Recovery", "lab_graphite", {"n_tok": 9, "masks": [3, 5]}, ["transmembrane", "mlm"]),
            ("mlm_disordered_region", "Intrinsically Disordered Region Masked LM", "slate_blue", {"n_tok": 10, "masks": [2, 8]}, ["idr", "protein-lm"]),
            ("mlm_glyco_sequon", "Glycosylation Sequon Masked Context Model", "sage_teal", {"n_tok": 8, "masks": [5, 7]}, ["glycosylation", "context"]),
            ("mlm_enzyme_cofactor", "Cofactor-Binding Motif Masked Reconstruction", "terracotta", {"n_tok": 9, "masks": [1, 4]}, ["cofactor", "enzyme-lm"]),
            ("mlm_de_novo_inpaint", "Iterative Gibbs Masked Sequence Inpainting", "dusty_plum", {"n_tok": 8, "masks": [2, 4, 6]}, ["inpainting", "gibbs-sampling"]),
            ("mlm_viral_antigen_scan", "Viral Antigenic Site Masked Likelihood Scan", "muted_ochre", {"n_tok": 10, "masks": [1, 5]}, ["viral-lm", "antigen"]),
            ("mlm_metagenome_contig", "Metagenomic Protein Family Masked Objective", "lab_graphite", {"n_tok": 9, "masks": [2, 5]}, ["metagenomics", "plm"]),
            ("mlm_enhancer_kmer_mask", "Enhancer k-mer Masked Token Reconstruction", "slate_blue", {"n_tok": 8, "masks": [3, 6]}, ["enhancer", "kmer-mlm"]),
            ("mlm_phosphosite_mask", "Phosphorylation Motif Masked Residue Model", "sage_teal", {"n_tok": 9, "masks": [5, 7]}, ["phosphosite", "ptm"]),
        ],
    )

    # 5. Autoregressive Sequence Generation (25)
    add_group(
        "autoregressive_seq_gen", "dna-rna-crispr", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474", "EDAM:topic_0080"],
        [
            ("ar_gen_protein_causal", "Autoregressive De Novo Protein Generation", "slate_blue", {"steps": 6, "temp": 0.75}, ["autoregressive", "protein-generation"]),
            ("ar_gen_genome_evo", "Long-Context Genome Autoregressive Synthesis", "sage_teal", {"steps": 7, "temp": 0.85}, ["genome-lm", "autoregressive"]),
            ("ar_gen_nucleus_topp", "Nucleus Top-p Bio-Sequence Sampling", "terracotta", {"steps": 6, "temp": 0.6}, ["nucleus-sampling", "top-p"]),
            ("ar_gen_low_temp_greedy", "Low-Temperature High-Confidence Generation", "dusty_plum", {"steps": 5, "temp": 1.25}, ["temperature-sampling", "greedy"]),
            ("ar_gen_high_temp_div", "High-Diversity Exploratory Sequence Sampling", "muted_ochre", {"steps": 6, "temp": 0.45}, ["sequence-diversity", "sampling"]),
            ("ar_gen_kv_cache_long", "KV-Cache Accelerated Long-Genome Decoding", "lab_graphite", {"steps": 7, "temp": 0.9}, ["kv-cache", "long-context"]),
            ("ar_gen_operon_design", "Synthetic Bacterial Operon Causal Generation", "slate_blue", {"steps": 6, "temp": 0.8}, ["operon-design", "synthetic-biology"]),
            ("ar_gen_crispr_cas_gen", "Generative CRISPR-Cas System Sequence Design", "sage_teal", {"steps": 7, "temp": 0.7}, ["crispr-design", "generative-bio"]),
            ("ar_gen_phage_genome", "Bacteriophage Genome Autoregressive Design", "terracotta", {"steps": 6, "temp": 0.95}, ["phage-design", "genome-generation"]),
            ("ar_gen_enzyme_family", "Control-Tag Conditioned Enzyme Generation", "dusty_plum", {"steps": 5, "temp": 0.82}, ["conditional-generation", "enzyme"]),
            ("ar_gen_antibody_cdr3", "Autoregressive Antibody CDR-H3 Generation", "muted_ochre", {"steps": 6, "temp": 0.68}, ["antibody-design", "cdr-h3"]),
            ("ar_gen_amp_peptide", "Antimicrobial Peptide Causal Generator", "slate_blue", {"steps": 5, "temp": 0.9}, ["amp", "peptide-design"]),
            ("ar_gen_promoter_synth", "Synthetic Tissue-Specific Promoter Generator", "sage_teal", {"steps": 7, "temp": 0.78}, ["promoter-design", "regulatory-dna"]),
            ("ar_gen_mrna_utr_opt", "mRNA UTR Stability Autoregressive Design", "terracotta", {"steps": 6, "temp": 0.88}, ["mrna-design", "utr"]),
            ("ar_gen_codon_opt_ar", "Host-Conditioned Codon Sequence Generation", "lab_graphite", {"steps": 5, "temp": 1.1}, ["codon-optimization", "autoregressive"]),
            ("ar_gen_smiles_mol", "Autoregressive Small-Molecule Token Generator", "dusty_plum", {"steps": 6, "temp": 0.72}, ["molecular-generation", "causal-lm"]),
            ("ar_gen_speculative_dec", "Speculative Draft-Verify Bio-Sequence Decoding", "muted_ochre", {"steps": 7, "temp": 0.65}, ["speculative-decoding", "inference"]),
            ("ar_gen_beam_search_seq", "Beam-Search High-Likelihood Sequence Decoding", "slate_blue", {"steps": 6, "temp": 1.05}, ["beam-search", "sequence-decoding"]),
            ("ar_gen_rlhf_dpo_align", "Preference-Aligned Fitness Sequence Generator", "sage_teal", {"steps": 5, "temp": 0.76}, ["dpo", "alignment", "protein-fitness"]),
            ("ar_gen_prompt_homolog", "Homolog-Prompted Few-Shot Sequence Synthesis", "terracotta", {"steps": 7, "temp": 0.84}, ["in-context-learning", "homologs"]),
            ("ar_gen_riboswitch_rna", "Generative RNA Riboswitch Causal Design", "dusty_plum", {"steps": 6, "temp": 0.79}, ["riboswitch", "rna-design"]),
            ("ar_gen_transposon_elem", "Mobile Genetic Element Generative Modeling", "muted_ochre", {"steps": 5, "temp": 0.92}, ["transposon", "genomics"]),
            ("ar_gen_classifier_free", "Classifier-Free Guided Protein Sequence Gen", "lab_graphite", {"steps": 7, "temp": 0.62}, ["cfg", "guided-generation"]),
            ("ar_gen_state_space_dna", "Hybrid State-Space Causal DNA Generator", "slate_blue", {"steps": 6, "temp": 0.86}, ["ssm", "dna-generation"]),
            ("ar_gen_tcr_repertoire", "Generative T-Cell Receptor Repertoire Model", "sage_teal", {"steps": 5, "temp": 0.74}, ["tcr-repertoire", "immunology-ai"]),
        ],
    )

    # 6. LoRA & Adapter Foundation Fine-Tuning (25)
    add_group(
        "lora_adapter_finetune", "signaling-arrows", "Transformer & Sequence Foundation Models",
        ["EDAM:topic_3474"],
        [
            ("lora_rank4_plm_tune", "Low-Rank LoRA (r=4) Protein LM Fine-Tuning", "slate_blue", {"rank_w": 6.0, "heads": 2, "style": "lora"}, ["lora", "peft", "protein-lm"]),
            ("lora_rank8_thermostab", "LoRA (r=8) Thermostability Head Adaptation", "sage_teal", {"rank_w": 7.4, "heads": 3, "style": "lora"}, ["thermostability", "lora"]),
            ("lora_rank16_binding", "LoRA (r=16) Binding-Affinity Adapter Tuning", "terracotta", {"rank_w": 9.2, "heads": 3, "style": "lora"}, ["binding-affinity", "adapter"]),
            ("lora_rank32_high_cap", "High-Rank LoRA (r=32) Structural Adaptation", "dusty_plum", {"rank_w": 12.0, "heads": 2, "style": "lora"}, ["high-rank-lora", "structure"]),
            ("lora_dna_chromatin", "LoRA DNA Foundation Chromatin Fine-Tuning", "muted_ochre", {"rank_w": 8.0, "heads": 4, "style": "lora"}, ["dna-fm", "chromatin"]),
            ("lora_scfm_celltype", "LoRA Single-Cell FM Cell-Type Annotation", "lab_graphite", {"rank_w": 6.8, "heads": 4, "style": "lora"}, ["single-cell-fm", "annotation"]),
            ("lora_antibody_develop", "LoRA Antibody Developability Fine-Tuning", "slate_blue", {"rank_w": 8.6, "heads": 2, "style": "lora"}, ["antibody", "developability"]),
            ("lora_enzyme_kcat", "LoRA Enzyme Kinetics (kcat/Km) Adaptation", "sage_teal", {"rank_w": 10.2, "heads": 3, "style": "lora"}, ["enzyme-kinetics", "lora"]),
            ("lora_solubility_head", "LoRA Protein Expression & Solubility Head", "terracotta", {"rank_w": 7.0, "heads": 2, "style": "lora"}, ["solubility", "peft"]),
            ("lora_vep_clinical", "LoRA Clinical Variant Pathogenicity Tuning", "dusty_plum", {"rank_w": 9.8, "heads": 4, "style": "lora"}, ["clinical-vep", "lora"]),
            ("lora_qlora_quantized", "Quantized Low-Rank Foundation Model Adapter", "muted_ochre", {"rank_w": 6.4, "heads": 3, "style": "lora"}, ["quantization", "peft"]),
            ("lora_dora_decomposed", "Weight-Decomposed Magnitude-Direction Adapter", "slate_blue", {"rank_w": 11.0, "heads": 3, "style": "lora"}, ["dora", "weight-decomposition"]),
            ("lora_multitask_admet", "Multi-Task ADMET Parallel LoRA Adapters", "sage_teal", {"rank_w": 8.2, "heads": 4, "style": "lora"}, ["admet", "multi-task"]),
            ("lora_prefix_prompt_bio", "Prefix-Tuning Frozen Biological Foundation", "terracotta", {"rank_w": 7.5, "heads": 2, "style": "prefix"}, ["prefix-tuning", "prompt-tuning"]),
            ("lora_soft_prompt_dna", "Soft-Prompt Conditioning for Genomic LM", "dusty_plum", {"rank_w": 9.5, "heads": 3, "style": "prefix"}, ["soft-prompt", "genomic-lm"]),
            ("lora_prefix_cell_cond", "Cell-State Conditioned Prefix Adapter", "muted_ochre", {"rank_w": 11.5, "heads": 3, "style": "prefix"}, ["cell-state", "prefix-tuning"]),
            ("lora_prefix_species", "Species-Conditioned Taxonomic Prefix Module", "lab_graphite", {"rank_w": 8.5, "heads": 4, "style": "prefix"}, ["taxonomy", "prefix-adapter"]),
            ("lora_prefix_tissue", "Tissue-Specific Regulatory Prefix Adapter", "slate_blue", {"rank_w": 10.5, "heads": 4, "style": "prefix"}, ["tissue-specific", "regulatory-ai"]),
            ("lora_prefix_ph_temp", "Assay-Condition Prefix Embedding Adapter", "sage_teal", {"rank_w": 6.5, "heads": 2, "style": "prefix"}, ["assay-condition", "prefix"]),
            ("lora_prefix_mhc_allele", "HLA-Allele Conditioned Prefix Adapter", "terracotta", {"rank_w": 12.5, "heads": 2, "style": "prefix"}, ["hla-binding", "prefix"]),
            ("lora_bottleneck_houlsby", "Bottleneck Residual Adapter Fine-Tuning", "dusty_plum", {"rank_w": 11.6, "heads": 2, "style": "lora"}, ["bottleneck-adapter", "transfer"]),
            ("lora_immunogenicity", "LoRA T-Cell Epitope Immunogenicity Tuning", "muted_ochre", {"rank_w": 9.0, "heads": 2, "style": "lora"}, ["immunogenicity", "lora"]),
            ("lora_subcell_loc", "LoRA Subcellular Localization Transfer Head", "lab_graphite", {"rank_w": 7.8, "heads": 3, "style": "lora"}, ["localization", "protein-lm"]),
            ("lora_drug_perturb_sc", "LoRA Drug-Response Single-Cell Adaptation", "slate_blue", {"rank_w": 10.6, "heads": 4, "style": "lora"}, ["drug-response", "scfm"]),
            ("lora_splice_tissue_ad", "LoRA Tissue-Specific Splicing Adapter Head", "sage_teal", {"rank_w": 12.8, "heads": 3, "style": "lora"}, ["splicing", "adapter"]),
        ],
    )

    # 7. MSA & Co-Evolutionary Coupling Arcs (25)
    add_group(
        "msa_coevolution_arcs", "proteins-molecules", "Protein Evolution & MSA Modeling",
        ["EDAM:topic_0080", "EDAM:topic_0160"],
        [
            ("msa_dca_coevolution", "MSA Direct Coupling Analysis (DCA) Arcs", "slate_blue", {"rows": 5, "cols": 10, "couplings": [(1, 7), (2, 8), (4, 9)]}, ["msa", "dca", "coevolution"]),
            ("msa_potts_model_coupl", "Potts Model Pairwise Residue Couplings", "sage_teal", {"rows": 6, "cols": 10, "couplings": [(0, 6), (2, 9), (3, 7)]}, ["potts-model", "epistasis"]),
            ("msa_disulfide_covar", "Co-Evolving Disulfide Cysteine Pair Arcs", "terracotta", {"rows": 5, "cols": 9, "couplings": [(1, 6), (3, 8)]}, ["disulfide-bond", "covariation"]),
            ("msa_salt_bridge_pair", "Compensatory Salt-Bridge Co-Evolution MSA", "dusty_plum", {"rows": 5, "cols": 11, "couplings": [(2, 8), (4, 10), (1, 5)]}, ["salt-bridge", "msa"]),
            ("msa_interchain_paired", "Paired-Species Inter-Chain Complex MSA", "muted_ochre", {"rows": 6, "cols": 12, "couplings": [(1, 9), (3, 10), (4, 8)]}, ["paired-msa", "protein-complex"]),
            ("msa_deep_homolog_stack", "Deep Metagenomic Homolog Alignment Stack", "lab_graphite", {"rows": 6, "cols": 11, "couplings": [(0, 8), (2, 6), (5, 10)]}, ["homologs", "metagenomics"]),
            ("msa_shallow_orphan", "Shallow Low-Depth MSA Co-Evolution Signal", "slate_blue", {"rows": 4, "cols": 9, "couplings": [(1, 7), (3, 6)]}, ["orphan-protein", "msa"]),
            ("msa_conservation_active", "Catalytic Site Conservation & Coupling MSA", "sage_teal", {"rows": 5, "cols": 10, "couplings": [(2, 5), (2, 8), (5, 8)]}, ["conservation", "catalytic-triad"]),
            ("msa_allosteric_sector", "Allosteric Protein Sector Co-Evolution Arcs", "terracotta", {"rows": 6, "cols": 10, "couplings": [(1, 8), (1, 5), (5, 9)]}, ["protein-sector", "allostery"]),
            ("msa_rna_covar_stem", "RNA Base-Pair Covariation Alignment Arcs", "dusty_plum", {"rows": 5, "cols": 10, "couplings": [(1, 8), (2, 7), (3, 6)]}, ["rna-covariation", "stem-loop"]),
            ("msa_pseudoknot_arcs", "RNA Crossing Pseudoknot Covariation Arcs", "muted_ochre", {"rows": 5, "cols": 11, "couplings": [(1, 6), (3, 9), (2, 7)]}, ["pseudoknot", "rna-msa"]),
            ("msa_gapped_indel_fam", "Indel-Rich Loop Alignment & Conservation", "lab_graphite", {"rows": 6, "cols": 10, "couplings": [(0, 7), (4, 9)]}, ["indels", "loop-alignment"]),
            ("msa_beta_hairpin_cov", "Antiparallel Beta-Hairpin Coupling Arcs", "slate_blue", {"rows": 5, "cols": 10, "couplings": [(0, 9), (1, 8), (2, 7)]}, ["beta-hairpin", "coevolution"]),
            ("msa_helix_packing_cov", "Helix-Helix Packing Interface Couplings", "sage_teal", {"rows": 5, "cols": 11, "couplings": [(1, 7), (2, 8), (4, 10)]}, ["helix-packing", "msa"]),
            ("msa_transmembrane_cov", "Transmembrane Helix Co-Evolution Contacts", "terracotta", {"rows": 6, "cols": 10, "couplings": [(1, 6), (2, 7), (4, 9)]}, ["membrane-protein", "coevolution"]),
            ("msa_kinase_dfg_motif", "Kinase Conserved Motif & Regulatory Arcs", "dusty_plum", {"rows": 5, "cols": 10, "couplings": [(1, 5), (3, 8), (5, 9)]}, ["kinase", "motif-conservation"]),
            ("msa_gpcr_microswitch", "GPCR Allosteric Microswitch Coupling MSA", "muted_ochre", {"rows": 6, "cols": 11, "couplings": [(2, 9), (3, 7), (6, 10)]}, ["gpcr", "microswitch"]),
            ("msa_antibody_germline", "Antibody Germline Alignment & Somatic SHM", "slate_blue", {"rows": 5, "cols": 10, "couplings": [(2, 6), (4, 8)]}, ["germline", "somatic-hypermutation"]),
            ("msa_crispr_repeat_cov", "CRISPR Direct-Repeat Covariation MSA", "sage_teal", {"rows": 5, "cols": 9, "couplings": [(0, 8), (1, 7), (2, 6)]}, ["crispr-repeat", "covariation"]),
            ("msa_profile_hmm_align", "Profile-HMM Homology Search Alignment", "lab_graphite", {"rows": 6, "cols": 12, "couplings": [(2, 8), (5, 11)]}, ["profile-hmm", "homology"]),
            ("msa_subfamily_spec", "Subfamily Specificity-Determining Columns", "terracotta", {"rows": 6, "cols": 10, "couplings": [(1, 4), (4, 8), (6, 9)]}, ["subfamily", "specificity"]),
            ("msa_epistatic_ep_net", "Higher-Order Epistatic Network Couplings", "dusty_plum", {"rows": 5, "cols": 11, "couplings": [(1, 5), (5, 9), (1, 9)]}, ["epistasis", "coevolution"]),
            ("msa_viral_surface_cov", "Viral Surface Glycoprotein Covariation MSA", "muted_ochre", {"rows": 5, "cols": 10, "couplings": [(0, 5), (3, 7), (6, 9)]}, ["viral-evolution", "msa"]),
            ("msa_domain_boundary", "Multi-Domain MSA Boundary Coupling Clusters", "slate_blue", {"rows": 6, "cols": 12, "couplings": [(1, 4), (7, 10), (2, 5)]}, ["domain-boundary", "msa"]),
            ("msa_mutual_info_apc", "APC-Corrected Mutual Information MSA Arcs", "sage_teal", {"rows": 5, "cols": 10, "couplings": [(2, 7), (3, 9), (0, 6)]}, ["mutual-information", "apc"]),
        ],
    )

    # 8. 2D Contact Maps & Distograms (25)
    add_group(
        "contact_distogram_map", "proteins-molecules", "Protein Structure & Pairwise Geometry",
        ["EDAM:topic_0082", "EDAM:topic_2814"],
        [
            ("contact_alpha_beta_dist", "Alpha-Beta Fold Contact Map & Distogram", "slate_blue", {"n": 9, "fold": "alpha_beta"}, ["contact-map", "distogram", "alpha-beta"]),
            ("contact_all_alpha_bund", "All-Alpha Helical Bundle Contact Distogram", "sage_teal", {"n": 9, "fold": "all_alpha"}, ["alpha-helix", "contact-map"]),
            ("contact_antipar_beta", "Antiparallel Beta-Sheet Contact Distogram", "terracotta", {"n": 9, "fold": "antiparallel_beta"}, ["antiparallel-beta", "contact-map"]),
            ("contact_parallel_beta", "Parallel Beta-Sheet Contact Distogram", "dusty_plum", {"n": 10, "fold": "parallel_beta"}, ["parallel-beta", "distogram"]),
            ("contact_two_domain_map", "Two-Domain Modular Contact Map & Distogram", "muted_ochre", {"n": 10, "fold": "two_domain"}, ["two-domain", "contact-map"]),
            ("contact_cb_8angstrom", "C-Beta 8-Angstrom Binary Contact Map", "lab_graphite", {"n": 8, "fold": "alpha_beta"}, ["c-beta", "contact-prediction"]),
            ("contact_64bin_distogram", "64-Bin Softmax Pairwise Distogram Head", "slate_blue", {"n": 10, "fold": "alpha_beta"}, ["distogram", "distance-bins"]),
            ("contact_ig_fold_sheet", "Immunoglobulin Beta-Sandwich Contact Map", "sage_teal", {"n": 8, "fold": "antiparallel_beta"}, ["ig-fold", "beta-sandwich"]),
            ("contact_tim_barrel", "TIM-Barrel Parallel Beta-Alpha Contact Map", "terracotta", {"n": 10, "fold": "parallel_beta"}, ["tim-barrel", "contact-map"]),
            ("contact_coiled_coil", "Coiled-Coil Helical Interface Contact Map", "dusty_plum", {"n": 8, "fold": "all_alpha"}, ["coiled-coil", "distogram"]),
            ("contact_homodimer_if", "Homodimer Inter-Chain Contact Distogram", "muted_ochre", {"n": 10, "fold": "two_domain"}, ["homodimer", "interface-contacts"]),
            ("contact_heterodimer_if", "Heterodimer Complex Inter-Chain Contact Map", "slate_blue", {"n": 8, "fold": "two_domain"}, ["heterodimer", "ppi-contacts"]),
            ("contact_rossmann_fold", "Rossmann Fold Parallel Beta Contact Map", "sage_teal", {"n": 9, "fold": "parallel_beta"}, ["rossmann-fold", "contact-map"]),
            ("contact_beta_barrel", "Transmembrane Beta-Barrel Contact Map", "terracotta", {"n": 10, "fold": "antiparallel_beta"}, ["beta-barrel", "membrane-protein"]),
            ("contact_gpcr_7tm_map", "7-TM Helical Bundle Contact Distogram", "lab_graphite", {"n": 10, "fold": "all_alpha"}, ["gpcr", "7tm-contacts"]),
            ("contact_antibody_cdr", "Antibody Paratope-Epitope Contact Map", "dusty_plum", {"n": 8, "fold": "alpha_beta"}, ["paratope-epitope", "contacts"]),
            ("contact_enzyme_cleft", "Active-Site Cleft Residue Distance Map", "muted_ochre", {"n": 9, "fold": "two_domain"}, ["active-site", "distogram"]),
            ("contact_rna_3d_map", "RNA 3D Tertiary Base-Pair Distance Map", "slate_blue", {"n": 9, "fold": "antiparallel_beta"}, ["rna-3d", "contact-map"]),
            ("contact_orientation_6d", "6D Inter-Residue Distance & Orientation Map", "sage_teal", {"n": 8, "fold": "parallel_beta"}, ["6d-orientation", "inter-residue-angles"]),
            ("contact_allosteric_path", "Allosteric Communication Contact Distogram", "terracotta", {"n": 10, "fold": "alpha_beta"}, ["allostery", "contact-network"]),
            ("contact_multistate_diff", "Conformational State Difference Distance Map", "dusty_plum", {"n": 9, "fold": "two_domain"}, ["difference-map", "conformational-change"]),
            ("contact_template_dist", "Structural Template Pairwise Distogram", "lab_graphite", {"n": 8, "fold": "all_alpha"}, ["template", "distogram"]),
            ("contact_ligand_pocket", "Pocket-to-Ligand Pairwise Distance Matrix", "muted_ochre", {"n": 9, "fold": "alpha_beta"}, ["ligand-pocket", "distance-map"]),
            ("contact_nmr_noe_restraint", "NMR NOE Distance Restraint Contact Map", "slate_blue", {"n": 8, "fold": "antiparallel_beta"}, ["nmr-noe", "distance-restraints"]),
            ("contact_crosslink_ms", "Cross-Linking Mass Spec Distance Map", "sage_teal", {"n": 10, "fold": "all_alpha"}, ["xl-ms", "crosslink-restraints"]),
        ],
    )

    # 9. Pairwise Triangle-Update / Evoformer Blocks (25)
    add_group(
        "evoformer_triangle_block", "proteins-molecules", "Protein Structure & Pairwise Geometry",
        ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("evoformer_tri_outgoing", "Evoformer Triangular Multiplicative Outgoing", "slate_blue", {"tri_mode": "outgoing"}, ["evoformer", "triangle-update"]),
            ("evoformer_tri_incoming", "Evoformer Triangular Multiplicative Incoming", "sage_teal", {"tri_mode": "incoming"}, ["evoformer", "triangle-incoming"]),
            ("evoformer_tri_start", "Triangle Self-Attention Around Starting Node", "terracotta", {"tri_mode": "starting"}, ["triangle-attention", "starting-node"]),
            ("evoformer_outer_prod", "Evoformer Outer-Product Mean MSA-to-Pair", "dusty_plum", {"tri_mode": "outgoing"}, ["outer-product-mean", "msa-pair"]),
            ("evoformer_pair_bias", "Pair-Biased MSA Row Attention Evoformer", "muted_ochre", {"tri_mode": "incoming"}, ["pair-bias", "evoformer"]),
            ("evoformer_pairformer", "MSA-Free Pairformer Single-Pair Block", "lab_graphite", {"tri_mode": "starting"}, ["pairformer", "single-sequence"]),
            ("evoformer_recycle_pass", "Iterative Structural Recycling Evoformer", "slate_blue", {"tri_mode": "outgoing"}, ["recycling", "evoformer"]),
            ("evoformer_triangle_ineq", "Metric Triangle-Inequality Pairwise Update", "sage_teal", {"tri_mode": "incoming"}, ["triangle-inequality", "3d-consistency"]),
            ("evoformer_multimer_blk", "Multimer Inter-Chain Evoformer Pair Block", "terracotta", {"tri_mode": "starting"}, ["multimer", "evoformer"]),
            ("evoformer_template_fuse", "Template-Fused Pair Representation Block", "dusty_plum", {"tri_mode": "outgoing"}, ["template-fusion", "pair-rep"]),
            ("evoformer_plm_trunk", "PLM-Seeded Folding Trunk Pairwise Block", "muted_ochre", {"tri_mode": "incoming"}, ["folding-trunk", "plm"]),
            ("evoformer_ligand_pair", "All-Atom Protein-Ligand Pairformer Block", "slate_blue", {"tri_mode": "starting"}, ["all-atom", "pairformer"]),
            ("evoformer_rna_pair_tri", "RNA 3D Pairwise Triangle-Update Block", "sage_teal", {"tri_mode": "outgoing"}, ["rna-folding", "triangle-update"]),
            ("evoformer_antibody_pair", "Antibody CDR Pairwise Geometric Trunk", "terracotta", {"tri_mode": "incoming"}, ["antibody-folding", "pair-trunk"]),
            ("evoformer_dna_complex", "Protein-DNA Complex Pairwise Triangle Block", "lab_graphite", {"tri_mode": "starting"}, ["protein-dna", "pairformer"]),
            ("evoformer_gated_tri", "Gated Triangular Multiplicative Pair Layer", "dusty_plum", {"tri_mode": "outgoing"}, ["gated-triangle", "evoformer"]),
            ("evoformer_transition_ff", "Pair Representation Transition Feedforward", "muted_ochre", {"tri_mode": "incoming"}, ["pair-transition", "evoformer"]),
            ("evoformer_msa_subsampl", "Stochastic MSA-Subsampled Evoformer Block", "slate_blue", {"tri_mode": "starting"}, ["msa-subsampling", "ensemble"]),
            ("evoformer_dist_recycle", "Distogram-Recycled Pair Representation", "sage_teal", {"tri_mode": "outgoing"}, ["distogram-recycling", "pair-rep"]),
            ("evoformer_crosslink_bio", "Experimental Restraint Pair-Bias Block", "terracotta", {"tri_mode": "incoming"}, ["restraints", "pair-bias"]),
            ("evoformer_ion_coord_blk", "Metal-Ion Coordinated Pairformer Layer", "dusty_plum", {"tri_mode": "starting"}, ["metal-coordination", "pairformer"]),
            ("evoformer_covalent_mod", "PTM & Covalent-Ligand Pairformer Block", "muted_ochre", {"tri_mode": "outgoing"}, ["ptm", "covalent-ligand"]),
            ("evoformer_axial_pair", "Axial Triangle Attention Pair Refinement", "lab_graphite", {"tri_mode": "incoming"}, ["axial-pair", "refinement"]),
            ("evoformer_latent_pair", "Compressed Latent Pair Representation", "slate_blue", {"tri_mode": "starting"}, ["latent-pair", "efficient-folding"]),
            ("evoformer_multi_state", "Multi-Conformation Pairwise Conditioning", "sage_teal", {"tri_mode": "outgoing"}, ["multi-state", "conformational-ai"]),
        ],
    )

    # 10. Axial MSA Attention (25)
    add_group(
        "axial_msa_attention", "proteins-molecules", "Protein Evolution & MSA Modeling",
        ["EDAM:topic_3474", "EDAM:topic_0080"],
        [
            ("axial_msa_row_col", "Axial Row-Wise & Column-Wise MSA Attention", "slate_blue", {"rows": 5, "cols": 7, "f_row": 2, "f_col": 3}, ["axial-attention", "msa-transformer"]),
            ("axial_msa_tied_row", "Tied Row-Attention Shared Across Homologs", "sage_teal", {"rows": 5, "cols": 8, "f_row": 1, "f_col": 4}, ["tied-attention", "msa"]),
            ("axial_msa_phylo_col", "Phylogenetic Column-Wise Homology Attention", "terracotta", {"rows": 6, "cols": 7, "f_row": 3, "f_col": 2}, ["column-attention", "phylogeny"]),
            ("axial_msa_query_row", "Query-Sequence Focal Row Attention Grid", "dusty_plum", {"rows": 5, "cols": 7, "f_row": 0, "f_col": 3}, ["query-row", "msa-attention"]),
            ("axial_msa_active_col", "Conserved Active-Site Column Attention", "muted_ochre", {"rows": 6, "cols": 8, "f_row": 2, "f_col": 5}, ["active-site", "column-attention"]),
            ("axial_msa_global_col", "Global Column-Gated MSA Transformer Layer", "lab_graphite", {"rows": 5, "cols": 6, "f_row": 2, "f_col": 2}, ["global-column", "msa"]),
            ("axial_msa_cluster_rep", "Clustered MSA Representative Row Attention", "slate_blue", {"rows": 6, "cols": 7, "f_row": 1, "f_col": 5}, ["msa-clustering", "axial"]),
            ("axial_msa_extra_stack", "Extra-MSA Deep Stack Axial Attention", "sage_teal", {"rows": 6, "cols": 8, "f_row": 4, "f_col": 3}, ["extra-msa", "evoformer"]),
            ("axial_msa_rna_family", "RNA Rfam Homology Axial Attention Tensor", "terracotta", {"rows": 5, "cols": 7, "f_row": 3, "f_col": 4}, ["rna-msa", "axial-attention"]),
            ("axial_msa_paired_ppi", "Paired Ortholog Complex Axial Attention", "dusty_plum", {"rows": 6, "cols": 8, "f_row": 2, "f_col": 1}, ["ortholog-pairing", "ppi"]),
            ("axial_msa_variant_site", "Missense Variant Column Axial Attribution", "muted_ochre", {"rows": 5, "cols": 7, "f_row": 0, "f_col": 5}, ["variant-effect", "msa-column"]),
            ("axial_msa_indel_bridge", "Indel-Bridging Row-Wise MSA Attention", "lab_graphite", {"rows": 5, "cols": 8, "f_row": 3, "f_col": 6}, ["indel-handling", "row-attention"]),
            ("axial_msa_taxonomic", "Cross-Kingdom Taxonomic Column Attention", "slate_blue", {"rows": 6, "cols": 7, "f_row": 4, "f_col": 2}, ["taxonomy", "column-attention"]),
            ("axial_msa_epistasis", "Pairwise Epistasis Row-Column Cross-Focus", "sage_teal", {"rows": 5, "cols": 8, "f_row": 2, "f_col": 4}, ["epistasis", "axial-msa"]),
            ("axial_msa_contact_head", "Unsupervised Contact-Map Axial Head", "terracotta", {"rows": 5, "cols": 7, "f_row": 1, "f_col": 1}, ["unsupervised-contacts", "msa"]),
            ("axial_msa_dna_multispec", "Multi-Species Genomic Alignment Axial Grid", "dusty_plum", {"rows": 6, "cols": 8, "f_row": 1, "f_col": 6}, ["multispecies-dna", "phylo-lm"]),
            ("axial_msa_promoter_aln", "Comparative Promoter Alignment Axial Layer", "muted_ochre", {"rows": 5, "cols": 7, "f_row": 4, "f_col": 3}, ["comparative-genomics", "promoter"]),
            ("axial_msa_ultraconserv", "Ultraconserved Element Column Attention", "slate_blue", {"rows": 6, "cols": 6, "f_row": 2, "f_col": 3}, ["ultraconserved", "genomics"]),
            ("axial_msa_antibody_clon", "B-Cell Clonal Lineage Axial Attention", "sage_teal", {"rows": 5, "cols": 8, "f_row": 0, "f_col": 2}, ["clonal-lineage", "antibody-msa"]),
            ("axial_msa_viral_clade", "Viral Clade Sequence Alignment Axial Grid", "terracotta", {"rows": 6, "cols": 7, "f_row": 3, "f_col": 5}, ["viral-clade", "axial-attention"]),
            ("axial_msa_mem_efficient", "Chunked Memory-Efficient Axial MSA Layer", "lab_graphite", {"rows": 5, "cols": 6, "f_row": 3, "f_col": 4}, ["chunked-attention", "msa"]),
            ("axial_msa_subfamily_col", "Paralog vs Ortholog Column Disentangling", "dusty_plum", {"rows": 6, "cols": 8, "f_row": 5, "f_col": 4}, ["paralog", "ortholog"]),
            ("axial_msa_enzyme_fam", "Enzyme Superfamily Axial Representation", "muted_ochre", {"rows": 5, "cols": 7, "f_row": 2, "f_col": 6}, ["enzyme-superfamily", "msa"]),
            ("axial_msa_sc_cell_gene", "Cell-by-Gene Dual-Axis Axial Attention", "slate_blue", {"rows": 6, "cols": 7, "f_row": 1, "f_col": 3}, ["cell-gene-axial", "single-cell"]),
            ("axial_msa_spatial_grid", "2D Spatial-Patch Axial Transformer Grid", "sage_teal", {"rows": 5, "cols": 6, "f_row": 4, "f_col": 1}, ["spatial-axial", "transformer"]),
        ],
    )

    # 11. Phylogenetic Fitness Tree (25)
    add_group(
        "phylogenetic_fitness_tree", "proteins-molecules", "Protein Evolution & MSA Modeling",
        ["EDAM:topic_3293", "EDAM:topic_0080"],
        [
            ("phylo_fitness_plm_6", "Phylogenetic Tree & PLM Fitness Log-Likelihood", "slate_blue", {"leaves": 6}, ["phylogenetics", "fitness-landscape"]),
            ("phylo_ancestral_recon", "Ancestral Sequence Reconstruction Tree", "sage_teal", {"leaves": 7}, ["ancestral-reconstruction", "asr"]),
            ("phylo_zero_shot_vep", "Evolutionary Tree-Guided Variant Scoring", "terracotta", {"leaves": 6}, ["variant-scoring", "evolution"]),
            ("phylo_viral_clade_fit", "Viral Lineage Fitness Advantage Cladogram", "dusty_plum", {"leaves": 8}, ["viral-fitness", "cladogram"]),
            ("phylo_enzyme_divergence", "Enzyme Functional Divergence Tree & Activity", "muted_ochre", {"leaves": 6}, ["enzyme-evolution", "activity"]),
            ("phylo_antibody_affinity", "B-Cell Affinity Maturation Phylogeny Tree", "slate_blue", {"leaves": 7}, ["affinity-maturation", "b-cell-tree"]),
            ("phylo_ortholog_conserv", "Vertebrate Ortholog Constraint Phylogeny", "sage_teal", {"leaves": 5}, ["orthologs", "constraint"]),
            ("phylo_paralog_neofunc", "Gene Duplication & Neofunctionalization Tree", "terracotta", {"leaves": 7}, ["neofunctionalization", "paralogs"]),
            ("phylo_thermostable_asr", "Thermophilic Ancestral Enzyme Fitness Tree", "lab_graphite", {"leaves": 6}, ["thermostability", "asr"]),
            ("phylo_selection_dnds", "Positive Selection Branch Fitness Profile", "dusty_plum", {"leaves": 8}, ["positive-selection", "dn-ds"]),
            ("phylo_crispr_cas_fam", "CRISPR-Cas Effector Family Phylogeny", "muted_ochre", {"leaves": 6}, ["crispr-evolution", "phylogeny"]),
            ("phylo_gpcr_subtypes", "GPCR Receptor Subtype Evolutionary Tree", "slate_blue", {"leaves": 7}, ["gpcr-family", "phylogeny"]),
            ("phylo_kinase_kinome", "Kinome Catalytic Domain Phylogeny & Score", "sage_teal", {"leaves": 8}, ["kinome", "phylogeny"]),
            ("phylo_promoter_evol", "Cis-Regulatory Promoter Turnover Phylogeny", "terracotta", {"leaves": 5}, ["regulatory-evolution", "promoter"]),
            ("phylo_enhancer_conserv", "Ultraconserved Enhancer Phylogenetic Profile", "dusty_plum", {"leaves": 6}, ["enhancer-evolution", "conservation"]),
            ("phylo_protein_fold_tree", "Structural Fold-Space Phylogeny Dendrogram", "lab_graphite", {"leaves": 7}, ["structural-phylogeny", "fold-space"]),
            ("phylo_drug_resistance", "Antimicrobial Resistance Mutation Phylogeny", "muted_ochre", {"leaves": 6}, ["amr", "resistance-evolution"]),
            ("phylo_cancer_subclone", "Tumor Clonal Evolution & Driver Fitness Tree", "slate_blue", {"leaves": 5}, ["clonal-evolution", "cancer"]),
            ("phylo_synthetic_lib", "Directed Evolution Variant Lineage Tree", "sage_teal", {"leaves": 7}, ["directed-evolution", "lineage"]),
            ("phylo_deep_mut_tree", "DMS-Annotated Homolog Phylogeny Bars", "terracotta", {"leaves": 6}, ["dms", "homolog-fitness"]),
            ("phylo_latent_phylo_em", "Hyperbolic Embedding Phylogenetic Tree", "dusty_plum", {"leaves": 8}, ["hyperbolic-embedding", "tree"]),
            ("phylo_microbiome_taxa", "Microbial Strain Functional Trait Tree", "muted_ochre", {"leaves": 7}, ["microbiome", "trait-phylogeny"]),
            ("phylo_rna_ribozyme", "Ribozyme Structural Family Evolution Tree", "slate_blue", {"leaves": 5}, ["ribozyme", "rna-evolution"]),
            ("phylo_epistatic_path", "Epistatic Evolutionary Accessibility Tree", "sage_teal", {"leaves": 6}, ["epistatic-path", "evolution"]),
            ("phylo_phastcons_genom", "Multi-Species Genomic Conservation Score Tree", "lab_graphite", {"leaves": 8}, ["genomic-conservation", "phylogeny"]),
        ],
    )

    # 12. SE(3)-Equivariant Diffusion Denoising Trajectory (25)
    add_group(
        "se3_diffusion_trajectory", "proteins-molecules", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("se3_diff_helix_bundle", "SE(3) Diffusion Denoising to Helical Bundle", "slate_blue", {"fold": "helix_bundle"}, ["se3-diffusion", "protein-design"]),
            ("se3_diff_beta_hairpin", "SE(3) Diffusion Denoising to Beta-Hairpin", "sage_teal", {"fold": "beta_hairpin"}, ["beta-hairpin", "diffusion"]),
            ("se3_diff_alpha_beta", "SE(3) Backbone Diffusion to Alpha-Beta Fold", "terracotta", {"fold": "tim_ring"}, ["alpha-beta", "backbone-diffusion"]),
            ("se3_diff_frame_flow", "SE(3) Frame Flow-Matching Generative Trajectory", "dusty_plum", {"fold": "helix_bundle"}, ["flow-matching", "se3"]),
            ("se3_diff_so3_rotation", "SO(3) Orientation & R3 Translation Denoising", "muted_ochre", {"fold": "tim_ring"}, ["so3-diffusion", "rigid-frames"]),
            ("se3_diff_miniprotein", "De Novo Miniprotein Backbone Diffusion", "lab_graphite", {"fold": "helix_bundle"}, ["miniprotein", "denovo-design"]),
            ("se3_diff_antibody_cdr", "Antibody CDR Loop 3D Score Denoising", "slate_blue", {"fold": "beta_hairpin"}, ["antibody-cdr", "diffusion"]),
            ("se3_diff_symmetric_sub", "Symmetric Subunit Backbone Diffusion Path", "sage_teal", {"fold": "helix_bundle"}, ["symmetric-design", "diffusion"]),
            ("se3_diff_all_atom_gen", "All-Atom Coordinate Denoising Trajectory", "terracotta", {"fold": "tim_ring"}, ["all-atom-diffusion", "folding"]),
            ("se3_diff_cyclic_pep", "Macrocyclic Peptide SE(3) Diffusion Steps", "dusty_plum", {"fold": "beta_hairpin"}, ["cyclic-peptide", "diffusion"]),
            ("se3_diff_enzyme_fold", "Catalytic Scaffold SE(3) Backbone Diffusion", "muted_ochre", {"fold": "tim_ring"}, ["enzyme-design", "diffusion"]),
            ("se3_diff_binder_gen", "Target-Conditioned Binder Denoising Process", "slate_blue", {"fold": "helix_bundle"}, ["binder-design", "conditional-diffusion"]),
            ("se3_diff_latent_fold", "Latent-Space Protein Structure Diffusion", "sage_teal", {"fold": "beta_hairpin"}, ["latent-diffusion", "protein-fold"]),
            ("se3_diff_rna_3d_gen", "RNA 3D Backbone Denoising Diffusion Steps", "terracotta", {"fold": "tim_ring"}, ["rna-3d-design", "diffusion"]),
            ("se3_diff_conformer_3d", "Equivariant Ensemble Conformer Diffusion", "lab_graphite", {"fold": "helix_bundle"}, ["conformers", "boltzmann-generator"]),
            ("se3_diff_motif_cond", "Motif-Conditioned Reverse SDE Folding Path", "dusty_plum", {"fold": "beta_hairpin"}, ["reverse-sde", "motif-scaffolding"]),
            ("se3_diff_torsion_diff", "Internal Torsion-Angle Diffusion Trajectory", "muted_ochre", {"fold": "tim_ring"}, ["torsion-diffusion", "dihedral"]),
            ("se3_diff_ode_prob_flow", "Deterministic Probability-Flow ODE Folding", "slate_blue", {"fold": "helix_bundle"}, ["probability-flow", "ode"]),
            ("se3_diff_sidechain_pack", "Joint Backbone & Side-Chain Score Diffusion", "sage_teal", {"fold": "tim_ring"}, ["sidechain-diffusion", "all-atom"]),
            ("se3_diff_multimer_gen", "Multi-Chain Complex SE(3) Diffusion Steps", "terracotta", {"fold": "beta_hairpin"}, ["multimer-design", "diffusion"]),
            ("se3_diff_membrane_pore", "Transmembrane Pore Backbone Denoising", "dusty_plum", {"fold": "helix_bundle"}, ["membrane-design", "pore"]),
            ("se3_diff_guidance_cls", "Classifier-Guided Stability Diffusion Path", "muted_ochre", {"fold": "tim_ring"}, ["guided-diffusion", "stability"]),
            ("se3_diff_self_cond", "Self-Conditioned Iterative Denoising Steps", "lab_graphite", {"fold": "helix_bundle"}, ["self-conditioning", "diffusion"]),
            ("se3_diff_beta_barrel", "De Novo Beta-Barrel Folding Diffusion", "slate_blue", {"fold": "beta_hairpin"}, ["beta-barrel", "denovo-design"]),
            ("se3_diff_switch_fold", "Allosteric Switch Dual-Target Diffusion", "sage_teal", {"fold": "tim_ring"}, ["protein-switch", "multi-state"]),
        ],
    )

    # 13. Invariant Point Attention & Rigid Frames (25)
    add_group(
        "ipa_rigid_frame_update", "proteins-molecules", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("ipa_rigid_3frame_std", "Invariant Point Attention (IPA) Rigid Frames", "slate_blue", {"n_frames": 3, "curve": 1.0}, ["ipa", "rigid-frames", "se3"]),
            ("ipa_rigid_4frame_helix", "Four-Residue Helical Rigid Frame Update", "sage_teal", {"n_frames": 4, "curve": 1.2}, ["residue-frames", "helix"]),
            ("ipa_rigid_beta_ext", "Extended Beta-Strand N-Ca-C Rigid Frames", "terracotta", {"n_frames": 4, "curve": 0.2}, ["beta-strand", "peptide-plane"]),
            ("ipa_rigid_turn_loop", "Tight Beta-Turn Rigid Frame Transformation", "dusty_plum", {"n_frames": 3, "curve": 1.5}, ["beta-turn", "frame-update"]),
            ("ipa_fape_aligned_loss", "Frame-Aligned Point Error (FAPE) Geometry", "muted_ochre", {"n_frames": 3, "curve": 0.8}, ["fape", "structure-loss"]),
            ("ipa_quaternion_rot", "Quaternion Backbone Rotation Update Module", "lab_graphite", {"n_frames": 4, "curve": 0.9}, ["quaternion", "so3-rotation"]),
            ("ipa_structure_module", "Structure Module Iterative Frame Refinement", "slate_blue", {"n_frames": 3, "curve": 1.1}, ["structure-module", "refinement"]),
            ("ipa_chi_sidechain_fr", "Side-Chain Chi-Angle Rigid Frame Cascade", "sage_teal", {"n_frames": 4, "curve": 0.6}, ["chi-angles", "sidechain-frames"]),
            ("ipa_multimer_frame", "Inter-Chain Relative Rigid-Body Frame IPA", "terracotta", {"n_frames": 3, "curve": -0.7}, ["multimer-ipa", "rigid-body"]),
            ("ipa_ligand_atom_frame", "Ligand Local-Frame All-Atom Point Attention", "dusty_plum", {"n_frames": 4, "curve": -0.9}, ["ligand-frame", "all-atom"]),
            ("ipa_nucleic_base_fr", "Nucleic Acid Base-Plane Rigid Frame Update", "muted_ochre", {"n_frames": 3, "curve": 0.5}, ["nucleic-frames", "rna-3d"]),
            ("ipa_se3_equiv_layer", "SE(3)-Equivariant Point Cloud Attention", "slate_blue", {"n_frames": 4, "curve": 1.3}, ["se3-equivariant", "point-attention"]),
            ("ipa_translation_vec", "Local-to-Global Coordinate Frame Projection", "sage_teal", {"n_frames": 3, "curve": -1.1}, ["local-global", "frame-projection"]),
            ("ipa_pair_weighted_ipa", "Pair-Representation Biased Point Attention", "terracotta", {"n_frames": 4, "curve": 0.4}, ["pair-biased-ipa", "folding"]),
            ("ipa_backbone_init_zero", "Black-Hole Origin to Folded Frame Unfolding", "lab_graphite", {"n_frames": 3, "curve": 1.4}, ["frame-initialization", "folding"]),
            ("ipa_antibody_fv_frame", "Antibody Variable-Domain Rigid Frame IPA", "dusty_plum", {"n_frames": 4, "curve": -0.5}, ["antibody-ipa", "fv-domain"]),
            ("ipa_cdr_loop_anchor", "Anchored CDR Loop Rigid-Frame Refinement", "muted_ochre", {"n_frames": 3, "curve": 1.25}, ["cdr-refinement", "ipa"]),
            ("ipa_flow_velocity_fr", "SE(3) Tangent-Space Velocity Frame Field", "slate_blue", {"n_frames": 4, "curve": 0.75}, ["tangent-space", "se3-flow"]),
            ("ipa_torsion_head_pred", "Backbone & Side-Chain Torsion Prediction IPA", "sage_teal", {"n_frames": 3, "curve": -0.4}, ["torsion-head", "ipa"]),
            ("ipa_cryoem_guided_fr", "Density-Guided Rigid Frame Alignment IPA", "terracotta", {"n_frames": 4, "curve": 1.05}, ["cryo-em", "frame-fitting"]),
            ("ipa_cyclic_closure", "Cyclic Backbone Closure Rigid-Frame Update", "dusty_plum", {"n_frames": 4, "curve": 1.45}, ["cyclic-closure", "peptide"]),
            ("ipa_hinge_domain_fr", "Domain-Level Rigid-Body Hinge Frame Motion", "muted_ochre", {"n_frames": 3, "curve": -1.25}, ["domain-hinge", "rigid-body"]),
            ("ipa_metal_site_frame", "Coordinated Active-Site Rigid Frame Triad", "lab_graphite", {"n_frames": 3, "curve": 0.95}, ["active-site-frame", "enzyme"]),
            ("ipa_disulfide_geom", "Disulfide-Constrained Frame Geometry Update", "slate_blue", {"n_frames": 4, "curve": -0.8}, ["disulfide-geometry", "ipa"]),
            ("ipa_confidence_lddt", "Frame-Aligned Per-Residue Accuracy Module", "sage_teal", {"n_frames": 3, "curve": 0.35}, ["lddt-frame", "structure-qc"]),
        ],
    )

    # 14. De Novo Protein Binder Docking (25)
    add_group(
        "denovo_binder_docking", "receptors-membranes", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_0128", "EDAM:topic_2275"],
        [
            ("binder_3helix_target", "De Novo Three-Helix Miniprotein Binder", "slate_blue", {"fold": "miniprotein_3h", "depth": 14.0, "tilt": 0.0}, ["denovo-binder", "miniprotein"]),
            ("binder_nanobody_cdr3", "De Novo Nanobody CDR3 Loop Epitope Docking", "sage_teal", {"fold": "nanobody_cdr", "depth": 16.0, "tilt": 1.5}, ["nanobody", "cdr3-docking"]),
            ("binder_cyclic_pep_dock", "De Novo Macrocyclic Peptide Target Docking", "terracotta", {"fold": "cyclic_peptide", "depth": 13.0, "tilt": -2.0}, ["cyclic-peptide", "target-docking"]),
            ("binder_cytokine_recep", "Cytokine Receptor Antagonist Binder Design", "dusty_plum", {"fold": "miniprotein_3h", "depth": 15.5, "tilt": 3.0}, ["cytokine-receptor", "antagonist"]),
            ("binder_checkpoint_pd1", "Immune Checkpoint Interface Binder Docking", "muted_ochre", {"fold": "nanobody_cdr", "depth": 12.0, "tilt": -3.0}, ["checkpoint", "immuno-oncology"]),
            ("binder_viral_rbd_neut", "Viral Receptor-Binding Neutralizing Binder", "slate_blue", {"fold": "miniprotein_3h", "depth": 16.5, "tilt": -1.5}, ["neutralizing-binder", "viral-rbd"]),
            ("binder_gpcr_extracell", "GPCR Extracellular Orthosteric Binder", "sage_teal", {"fold": "cyclic_peptide", "depth": 17.0, "tilt": 2.0}, ["gpcr-binder", "peptide"]),
            ("binder_ion_channel_blk", "Ion Channel Pore-Blocking Miniprotein", "terracotta", {"fold": "miniprotein_3h", "depth": 18.0, "tilt": 0.5}, ["ion-channel", "pore-blocker"]),
            ("binder_flat_ppi_patch", "Flat Protein-Protein Interface Binder Design", "lab_graphite", {"fold": "miniprotein_3h", "depth": 9.5, "tilt": -2.5}, ["flat-ppi", "hotspot-binding"]),
            ("binder_vhh_camelid", "AI-Designed VHH Single-Domain Antibody", "dusty_plum", {"fold": "nanobody_cdr", "depth": 14.5, "tilt": 2.5}, ["vhh", "antibody-design"]),
            ("binder_mhc_pmhc_tcr", "Peptide-MHC Specific De Novo Binder", "muted_ochre", {"fold": "nanobody_cdr", "depth": 13.5, "tilt": -1.0}, ["pmhc", "tcr-mimic"]),
            ("binder_amyloid_fibril", "Amyloid Fibril Cap-Binding Miniprotein", "slate_blue", {"fold": "miniprotein_3h", "depth": 11.5, "tilt": 3.5}, ["amyloid", "fibril-binder"]),
            ("binder_toxin_antidote", "Venom Toxin Neutralizing De Novo Binder", "sage_teal", {"fold": "miniprotein_3h", "depth": 15.0, "tilt": -3.5}, ["antitoxin", "binder-design"]),
            ("binder_allosteric_site", "Allosteric Cryptic-Pocket Binder Docking", "terracotta", {"fold": "cyclic_peptide", "depth": 15.0, "tilt": 0.0}, ["cryptic-pocket", "allosteric"]),
            ("binder_hotspot_hbond", "Hydrogen-Bond Network Hotspot Binder", "dusty_plum", {"fold": "miniprotein_3h", "depth": 13.0, "tilt": 1.0}, ["hbond-network", "interface"]),
            ("binder_bispecific_arm", "Bispecific Target-Bridging Miniprotein Arm", "muted_ochre", {"fold": "nanobody_cdr", "depth": 15.5, "tilt": -2.5}, ["bispecific", "binder"]),
            ("binder_protac_ternary", "Molecular-Glue Ternary Interface Binder", "lab_graphite", {"fold": "cyclic_peptide", "depth": 14.0, "tilt": 3.0}, ["molecular-glue", "degrader"]),
            ("binder_rtk_agonist", "Receptor Tyrosine Kinase Dimerizing Binder", "slate_blue", {"fold": "miniprotein_3h", "depth": 12.5, "tilt": -0.5}, ["rtk-agonist", "signaling"]),
            ("binder_scfv_epitope", "Epitope-Specific Designed scFv Interface", "sage_teal", {"fold": "nanobody_cdr", "depth": 16.5, "tilt": 1.0}, ["scfv", "epitope-targeting"]),
            ("binder_idr_peptide_cap", "Disordered Peptide Sequence-Specific Binder", "terracotta", {"fold": "miniprotein_3h", "depth": 17.5, "tilt": 2.0}, ["idr-binder", "peptide-recognition"]),
            ("binder_protease_inhib", "Active-Site Loop Protease Inhibitor Binder", "dusty_plum", {"fold": "cyclic_peptide", "depth": 16.0, "tilt": -1.5}, ["protease-inhibitor", "cyclic"]),
            ("binder_surface_comp", "Shape-Complementary Electrostatic Binder", "muted_ochre", {"fold": "miniprotein_3h", "depth": 14.5, "tilt": -2.0}, ["shape-complementarity", "electrostatics"]),
            ("binder_ph_conditional", "pH-Switchable Histidine-Interface Binder", "lab_graphite", {"fold": "nanobody_cdr", "depth": 13.0, "tilt": 3.5}, ["ph-switch", "conditional-binder"]),
            ("binder_membrane_car", "CAR-T Extracellular Antigen Binder Domain", "slate_blue", {"fold": "nanobody_cdr", "depth": 15.0, "tilt": 0.0}, ["car-t", "antigen-binder"]),
            ("binder_de_novo_lure", "Decoy Receptor Trap De Novo Binder", "sage_teal", {"fold": "cyclic_peptide", "depth": 12.0, "tilt": -3.0}, ["decoy-trap", "therapeutics"]),
        ],
    )

    # 15. Inverse Folding Sequence Recovery Graphs (25)
    add_group(
        "inverse_folding_graph", "proteins-molecules", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("invfold_mpnn_knn_arc", "Fixed-Backbone Inverse Folding k-NN Graph", "slate_blue", {"n_res": 9, "topo": "fold_arc"}, ["inverse-folding", "backbone-graph"]),
            ("invfold_ring_barrel", "Beta-Barrel Backbone Sequence Recovery Graph", "sage_teal", {"n_res": 10, "topo": "ring"}, ["beta-barrel", "sequence-recovery"]),
            ("invfold_zigzag_sheet", "Beta-Sheet Backbone Inverse Folding Graph", "terracotta", {"n_res": 8, "topo": "zigzag"}, ["beta-sheet", "inverse-folding"]),
            ("invfold_buried_core", "Hydrophobic Core Packing Sequence Recovery", "dusty_plum", {"n_res": 9, "topo": "fold_arc"}, ["core-packing", "hydrophobic"]),
            ("invfold_solubility_mpnn", "Surface-Solubilizing Soluble Inverse Folding", "muted_ochre", {"n_res": 10, "topo": "fold_arc"}, ["soluble-design", "surface-residues"]),
            ("invfold_ligand_mpnn", "Ligand-Aware Pocket Inverse Sequence Design", "lab_graphite", {"n_res": 9, "topo": "ring"}, ["ligand-aware", "pocket-design"]),
            ("invfold_multistate_des", "Multi-State Tied-Position Inverse Folding", "slate_blue", {"n_res": 8, "topo": "fold_arc"}, ["multi-state-design", "tied-weights"]),
            ("invfold_homooligomer", "Symmetry-Tied Oligomer Sequence Recovery", "sage_teal", {"n_res": 10, "topo": "ring"}, ["symmetry-tied", "oligomer"]),
            ("invfold_interface_des", "Protein Interface Hotspot Inverse Folding", "terracotta", {"n_res": 9, "topo": "zigzag"}, ["interface-design", "inverse-folding"]),
            ("invfold_thermo_bias", "Thermostability-Biased Sequence Recovery", "dusty_plum", {"n_res": 8, "topo": "fold_arc"}, ["thermostability", "sequence-design"]),
            ("invfold_antibody_fr", "Antibody Framework-Fixed CDR Sequence Design", "muted_ochre", {"n_res": 9, "topo": "ring"}, ["antibody-design", "cdr-sequence"]),
            ("invfold_enzyme_fix_cat", "Fixed Catalytic-Residue Scaffold Redesign", "slate_blue", {"n_res": 10, "topo": "fold_arc"}, ["enzyme-redesign", "fixed-motif"]),
            ("invfold_dna_binding", "DNA-Contacting Backbone Inverse Folding", "sage_teal", {"n_res": 9, "topo": "zigzag"}, ["dna-binding", "inverse-folding"]),
            ("invfold_membrane_lip", "Lipid-Facing Membrane Protein Sequence Design", "terracotta", {"n_res": 8, "topo": "ring"}, ["membrane-protein", "lipid-facing"]),
            ("invfold_gvp_graph", "GVP-Transformer Structural Inverse Folding", "lab_graphite", {"n_res": 10, "topo": "fold_arc"}, ["gvp-transformer", "inverse-folding"]),
            ("invfold_autoregr_order", "Random-Order Autoregressive Residue Decoding", "dusty_plum", {"n_res": 9, "topo": "fold_arc"}, ["autoregressive-decoding", "mpnn"]),
            ("invfold_sidechain_rot", "Joint Sequence & Rotamer Packing Recovery", "muted_ochre", {"n_res": 8, "topo": "zigzag"}, ["rotamer-packing", "sidechain"]),
            ("invfold_rna_3d_seq", "RNA 3D Backbone Inverse Sequence Design", "slate_blue", {"n_res": 9, "topo": "ring"}, ["rna-inverse-folding", "rna-3d"]),
            ("invfold_metal_coord", "Metal-Binding Shell Inverse Sequence Design", "sage_teal", {"n_res": 10, "topo": "fold_arc"}, ["metalloprotein", "inverse-folding"]),
            ("invfold_noncanonical", "Non-Canonical Amino Acid Inverse Folding", "terracotta", {"n_res": 8, "topo": "fold_arc"}, ["ncaa", "expanded-alphabet"]),
            ("invfold_deimmunize", "De-Immunized Low-Epitope Sequence Redesign", "dusty_plum", {"n_res": 9, "topo": "zigzag"}, ["deimmunization", "biologics"]),
            ("invfold_zero_shot_ddg", "Inverse-Folding Stability Delta-Delta-G Score", "muted_ochre", {"n_res": 10, "topo": "ring"}, ["ddg-prediction", "stability"]),
            ("invfold_backbone_noise", "Gaussian-Noised Backbone Robust MPNN", "lab_graphite", {"n_res": 9, "topo": "fold_arc"}, ["noise-robust", "backbone"]),
            ("invfold_high_perplex", "High-Entropy Flexible Loop Sequence Profile", "slate_blue", {"n_res": 8, "topo": "zigzag"}, ["sequence-entropy", "loop-design"]),
            ("invfold_crystal_pack", "Self-Assembling Crystal Lattice MPNN Design", "sage_teal", {"n_res": 10, "topo": "ring"}, ["protein-crystal", "inverse-folding"]),
        ],
    )

    # 16. Motif Scaffolding & Conditional Inpainting (25)
    add_group(
        "motif_scaffolding_inpaint", "proteins-molecules", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_3474", "EDAM:topic_0082"],
        [
            ("motif_scaf_catalytic_h", "Catalytic Helix Motif Scaffolding Diffusion", "slate_blue", {"motif": "catalytic_helix", "span": 1.0}, ["motif-scaffolding", "enzyme-design"]),
            ("motif_scaf_epitope_lp", "Viral Neutralizing Epitope Loop Scaffolding", "sage_teal", {"motif": "epitope_loop", "span": 1.1}, ["epitope-scaffolding", "vaccine-design"]),
            ("motif_scaf_metal_tri", "Catalytic Metal-Triad Active-Site Scaffold", "terracotta", {"motif": "metal_triad", "span": 0.9}, ["metalloprotein", "catalytic-triad"]),
            ("motif_scaf_rsv_site", "Immunogen Epitope-Focused Vaccine Scaffold", "dusty_plum", {"motif": "epitope_loop", "span": 1.3}, ["immunogen", "epitope-focusing"]),
            ("motif_scaf_serine_hyd", "Serine Hydrolase Triad De Novo Scaffold", "muted_ochre", {"motif": "metal_triad", "span": 1.2}, ["hydrolase", "enzyme-scaffold"]),
            ("motif_scaf_heme_pocket", "Heme-Coordinating Helix Motif Scaffold", "lab_graphite", {"motif": "catalytic_helix", "span": 0.8}, ["heme-protein", "scaffolding"]),
            ("motif_scaf_discont_2", "Discontinuous Two-Segment Motif Scaffolding", "slate_blue", {"motif": "epitope_loop", "span": 0.7}, ["discontinuous-motif", "inpainting"]),
            ("motif_scaf_zinc_finger", "Zinc-Finger Coordination Motif Scaffolding", "sage_teal", {"motif": "metal_triad", "span": 1.0}, ["zinc-finger", "metal-motif"]),
            ("motif_scaf_ef_hand_ca", "Calcium-Binding EF-Hand Loop Scaffolding", "terracotta", {"motif": "epitope_loop", "span": 1.4}, ["ef-hand", "calcium-binding"]),
            ("motif_scaf_pd1_iface", "Interface-Helix Grafting Motif Scaffold", "dusty_plum", {"motif": "catalytic_helix", "span": 1.3}, ["motif-grafting", "interface"]),
            ("motif_scaf_inpaint_gap", "Missing-Segment Backbone Loop Inpainting", "muted_ochre", {"motif": "epitope_loop", "span": 0.85}, ["backbone-inpainting", "loop-closure"]),
            ("motif_scaf_luciferase", "De Novo Luciferase Oxyanion Hole Scaffold", "slate_blue", {"motif": "metal_triad", "span": 1.35}, ["luciferase", "de-novo-enzyme"]),
            ("motif_scaf_retro_aldol", "Retro-Aldolase Catalytic Lysine Scaffold", "sage_teal", {"motif": "catalytic_helix", "span": 1.15}, ["retro-aldolase", "biocatalysis"]),
            ("motif_scaf_lanthanide", "Lanthanide-Binding Chelator Motif Scaffold", "terracotta", {"motif": "metal_triad", "span": 0.75}, ["lanthanide", "biosensor"]),
            ("motif_scaf_dna_recog", "DNA-Recognition Helix Motif Scaffolding", "lab_graphite", {"motif": "catalytic_helix", "span": 1.45}, ["dna-recognition", "tf-design"]),
            ("motif_scaf_p53_helix", "Peptide-Helix Mimetic Grafted Scaffold", "dusty_plum", {"motif": "catalytic_helix", "span": 0.95}, ["helix-mimetic", "grafting"]),
            ("motif_scaf_bcell_epi", "B-Cell Conformational Epitope Scaffold", "muted_ochre", {"motif": "epitope_loop", "span": 1.2}, ["b-cell-epitope", "vaccine"]),
            ("motif_scaf_fluorophore", "Fluorogen-Activating Pocket Motif Scaffold", "slate_blue", {"motif": "metal_triad", "span": 1.1}, ["biosensor", "fluorogen"]),
            ("motif_scaf_allosteric", "Allosteric Effector-Site Grafted Scaffold", "sage_teal", {"motif": "catalytic_helix", "span": 1.25}, ["allosteric-design", "scaffold"]),
            ("motif_scaf_cdr_graft", "Antibody CDR-Loop Framework Scaffolding", "terracotta", {"motif": "epitope_loop", "span": 1.0}, ["cdr-grafting", "humanization"]),
            ("motif_scaf_phosphatase", "Phosphatase Active-Site Loop Scaffolding", "dusty_plum", {"motif": "metal_triad", "span": 0.85}, ["phosphatase", "active-site"]),
            ("motif_scaf_linker_opt", "Domain-Bridging De Novo Linker Inpainting", "muted_ochre", {"motif": "epitope_loop", "span": 0.65}, ["linker-design", "fusion-protein"]),
            ("motif_scaf_photorecep", "Chromophore-Binding Motif Scaffold Design", "lab_graphite", {"motif": "catalytic_helix", "span": 1.05}, ["optogenetics", "chromophore"]),
            ("motif_scaf_covalent_c", "Cysteine-Nucleophile Motif Scaffolding", "slate_blue", {"motif": "metal_triad", "span": 1.25}, ["covalent-catalysis", "enzyme"]),
            ("motif_scaf_multi_copy", "Multi-Valency Epitope Display Scaffold", "sage_teal", {"motif": "epitope_loop", "span": 1.5}, ["multivalent", "nanoparticle"]),
        ],
    )

    # 17. All-Atom Co-Folding Complexes (25)
    add_group(
        "all_atom_cofolding", "proteins-molecules", "Protein Structure & Pairwise Geometry",
        ["EDAM:topic_0128", "EDAM:topic_2275"],
        [
            ("cofold_prot_small_mol", "All-Atom Protein-Ligand Co-Folding Complex", "slate_blue", {"partner": "small_mol"}, ["co-folding", "protein-ligand"]),
            ("cofold_prot_dna_dup", "All-Atom Protein-DNA Duplex Co-Folding", "sage_teal", {"partner": "dna_duplex"}, ["protein-dna", "co-folding"]),
            ("cofold_metal_cofactor", "Protein-Metal-Nucleotide Co-Folding Complex", "terracotta", {"partner": "metal_cofactor"}, ["metalloprotein", "cofactor"]),
            ("cofold_kinase_inhib", "Kinase ATP-Pocket Inhibitor Co-Folding", "dusty_plum", {"partner": "small_mol"}, ["kinase-inhibitor", "docking"]),
            ("cofold_tf_dna_motif", "Transcription Factor DNA-Motif Co-Folding", "muted_ochre", {"partner": "dna_duplex"}, ["transcription-factor", "dna-complex"]),
            ("cofold_crispr_rnp", "Cas-Nucleic Acid Ribonucleoprotein Co-Fold", "lab_graphite", {"partner": "dna_duplex"}, ["crispr-rnp", "co-folding"]),
            ("cofold_atp_mg_enzyme", "ATP-Mg2+ Enzyme Active-Site Co-Folding", "slate_blue", {"partner": "metal_cofactor"}, ["atp-binding", "magnesium"]),
            ("cofold_heme_p450", "Cytochrome Heme-Iron Co-Folding Complex", "sage_teal", {"partner": "metal_cofactor"}, ["heme", "cytochrome"]),
            ("cofold_covalent_warhd", "Covalent-Inhibitor All-Atom Co-Folding", "terracotta", {"partner": "small_mol"}, ["covalent-docking", "all-atom"]),
            ("cofold_gpcr_agonist", "GPCR Small-Molecule Agonist Co-Folding", "dusty_plum", {"partner": "small_mol"}, ["gpcr-ligand", "co-folding"]),
            ("cofold_zinc_hydrolase", "Zinc-Metalloprotease Substrate Co-Folding", "muted_ochre", {"partner": "metal_cofactor"}, ["zinc-enzyme", "co-folding"]),
            ("cofold_rna_small_mol", "Riboswitch Small-Molecule Co-Folding", "slate_blue", {"partner": "dna_duplex"}, ["rna-ligand", "riboswitch"]),
            ("cofold_nad_dehydrog", "NAD/FAD Dinucleotide Cofactor Co-Folding", "sage_teal", {"partner": "metal_cofactor"}, ["nad-cofactor", "oxidoreductase"]),
            ("cofold_allosteric_drug", "Allosteric Modulator Induced-Fit Co-Fold", "terracotta", {"partner": "small_mol"}, ["induced-fit", "allosteric"]),
            ("cofold_nucleosome_dna", "Histone-DNA Chromatin Wrapping Co-Fold", "lab_graphite", {"partner": "dna_duplex"}, ["nucleosome", "chromatin-ai"]),
            ("cofold_protac_bridge", "Bifunctional Degrader Ternary Co-Folding", "dusty_plum", {"partner": "small_mol"}, ["protac", "ternary-complex"]),
            ("cofold_glycan_lectin", "Glycan-Lectin Post-Translational Co-Fold", "muted_ochre", {"partner": "small_mol"}, ["glycoprotein", "lectin"]),
            ("cofold_polymerase_nt", "Polymerase Incoming-Nucleotide Co-Folding", "slate_blue", {"partner": "dna_duplex"}, ["polymerase", "replication"]),
            ("cofold_fe_s_cluster", "Iron-Sulfur Cluster Redox Co-Folding", "sage_teal", {"partner": "metal_cofactor"}, ["iron-sulfur", "redox"]),
            ("cofold_fragment_hit", "Fragment-Based Screening Pocket Co-Folding", "terracotta", {"partner": "small_mol"}, ["fbdd", "fragment-docking"]),
            ("cofold_macrocycle_ppi", "Macrocyclic Drug Induced-Pocket Co-Folding", "dusty_plum", {"partner": "small_mol"}, ["macrocycle", "co-folding"]),
            ("cofold_splicing_rna", "RNA-Binding Protein Motif Co-Folding", "muted_ochre", {"partner": "dna_duplex"}, ["rbp", "rna-protein"]),
            ("cofold_ca_calmodulin", "Calcium-Sensor Ion-Induced Co-Folding", "lab_graphite", {"partner": "metal_cofactor"}, ["calcium-sensor", "conformational"]),
            ("cofold_water_mediated", "Explicit Water-Mediated Ligand Co-Folding", "slate_blue", {"partner": "small_mol"}, ["water-network", "docking"]),
            ("cofold_antibody_hapten", "Antibody-Hapten Small-Molecule Co-Fold", "sage_teal", {"partner": "small_mol"}, ["hapten", "antibody-ligand"]),
        ],
    )

    # 18. Symmetric Oligomer & Nanoparticle Design (25)
    add_group(
        "symmetry_oligomer_design", "proteins-molecules", "SE(3) Diffusion & De Novo Protein Design",
        ["EDAM:topic_0082", "EDAM:topic_3474"],
        [
            ("sym_c3_trimer_ring", "C3 Cyclic Symmetric Protein Trimer Design", "slate_blue", {"n_sub": 3, "dihedral": False, "rot": 0.0}, ["c3-symmetry", "trimer", "oligomer"]),
            ("sym_c4_tetramer_pore", "C4 Cyclic Symmetric Tetramer Membrane Pore", "sage_teal", {"n_sub": 4, "dihedral": False, "rot": 4.0}, ["c4-symmetry", "tetramer", "protein-pore"]),
            ("sym_c5_pentamer_ring", "C5 Cyclic Pentameric Protein Assembly", "terracotta", {"n_sub": 5, "dihedral": False, "rot": 2.0}, ["c5-symmetry", "pentamer"]),
            ("sym_c6_hexamer_wheel", "C6 Hexagonal Protein Nanoring Assembly", "dusty_plum", {"n_sub": 6, "dihedral": False, "rot": 6.0}, ["c6-symmetry", "hexamer"]),
            ("sym_d2_dihedral_4mer", "D2 Dihedral Symmetric Protein Tetramer", "muted_ochre", {"n_sub": 4, "dihedral": True, "rot": 10.0}, ["d2-symmetry", "dihedral"]),
            ("sym_d3_dihedral_6mer", "D3 Dihedral Double-Ring Hexamer Design", "lab_graphite", {"n_sub": 6, "dihedral": True, "rot": 12.0}, ["d3-symmetry", "hexamer"]),
            ("sym_d4_dihedral_cage", "D4 Dihedral Stacked Octamer Nanocage", "slate_blue", {"n_sub": 4, "dihedral": True, "rot": 22.0}, ["d4-symmetry", "nanocage"]),
            ("sym_c3_vaccine_trim", "C3 Trimeric Viral Antigen Display Scaffold", "sage_teal", {"n_sub": 3, "dihedral": False, "rot": 18.0}, ["trimer-vaccine", "antigen-display"]),
            ("sym_c5_icosa_vertex", "Icosahedral C5 Vertex Protein Subassembly", "terracotta", {"n_sub": 5, "dihedral": False, "rot": 16.0}, ["icosahedral", "nanoparticle"]),
            ("sym_c6_2d_lattice", "C6 Self-Assembling 2D Protein Sheet Node", "dusty_plum", {"n_sub": 6, "dihedral": False, "rot": 20.0}, ["2d-lattice", "self-assembly"]),
            ("sym_d3_enzyme_barrel", "D3 Symmetric Allosteric Enzyme Complex", "muted_ochre", {"n_sub": 3, "dihedral": True, "rot": 8.0}, ["allosteric-enzyme", "d3"]),
            ("sym_c4_channel_gate", "C4 Gated Transmembrane Ion Channel Design", "slate_blue", {"n_sub": 4, "dihedral": False, "rot": 28.0}, ["transmembrane-channel", "c4"]),
            ("sym_c3_coiled_hub", "C3 Three-Way Coiled-Coil Protein Hub", "sage_teal", {"n_sub": 3, "dihedral": False, "rot": 35.0}, ["coiled-coil", "hub"]),
            ("sym_d5_pentamer_cage", "D5 Dihedral Decameric Protein Nanocage", "terracotta", {"n_sub": 5, "dihedral": True, "rot": 14.0}, ["d5-symmetry", "decamer"]),
            ("sym_c6_capsid_hexon", "De Novo Capsid Hexon Structural Building Block", "lab_graphite", {"n_sub": 6, "dihedral": False, "rot": 32.0}, ["capsid-design", "hexon"]),
            ("sym_c4_rotor_motor", "C4 Rotary Protein Nanomachine Axle Assembly", "dusty_plum", {"n_sub": 4, "dihedral": False, "rot": 42.0}, ["nanomachine", "protein-rotor"]),
            ("sym_c5_receptor_clus", "C5 Multivalent Receptor-Clustering Ring", "muted_ochre", {"n_sub": 5, "dihedral": False, "rot": 38.0}, ["multivalent", "signaling-ring"]),
            ("sym_d6_stacked_tube", "D6 Symmetric Protein Nanotube Cross-Section", "slate_blue", {"n_sub": 6, "dihedral": True, "rot": 26.0}, ["nanotube", "protein-fiber"]),
            ("sym_c3_tetrahedral", "Tetrahedral T-Symmetry C3 Apex Assembly", "sage_teal", {"n_sub": 3, "dihedral": True, "rot": 24.0}, ["tetrahedral-cage", "c3"]),
            ("sym_c4_octahedral", "Octahedral O-Symmetry C4 Cage Face Assembly", "terracotta", {"n_sub": 4, "dihedral": True, "rot": 36.0}, ["octahedral-cage", "c4"]),
            ("sym_c5_pore_sensor", "C5 De Novo Beta-Barrel Sensing Pore", "dusty_plum", {"n_sub": 5, "dihedral": False, "rot": 50.0}, ["biosensor-pore", "c5"]),
            ("sym_c6_ferritin_like", "Symmetric Cargo-Encapsulating Protein Shell", "muted_ochre", {"n_sub": 6, "dihedral": True, "rot": 40.0}, ["cargo-delivery", "nanocage"]),
            ("sym_c3_hetero_ab", "Pseudo-Symmetric A3B3 Hetero-Hexamer Ring", "lab_graphite", {"n_sub": 6, "dihedral": False, "rot": 46.0}, ["hetero-oligomer", "c3"]),
            ("sym_d2_bispecific", "D2 Symmetric Quad-Valency Antibody Cage", "slate_blue", {"n_sub": 4, "dihedral": True, "rot": 52.0}, ["antibody-cage", "d2"]),
            ("sym_c5_viral_display", "C5 Pentameric Nanoparticle Antigen Array", "sage_teal", {"n_sub": 5, "dihedral": True, "rot": 44.0}, ["nanoparticle-vaccine", "c5"]),
        ],
    )

    # 19. pLDDT Per-Residue Structural Confidence Tracks (25)
    add_group(
        "plddt_confidence_track", "labware-assays", "Structure Confidence & Biophysics",
        ["EDAM:topic_0082", "EDAM:topic_2814"],
        [
            ("plddt_two_domain_link", "pLDDT Track Two Folded Domains + Linker", "slate_blue", {"profile": "two_domain"}, ["plddt", "confidence", "linker"]),
            ("plddt_idr_cterm_tail", "pLDDT Confidence Drop in C-Terminal IDR", "terracotta", {"profile": "idr_tail"}, ["plddt", "disordered-tail"]),
            ("plddt_idr_nterm_sig", "pLDDT Low-Confidence N-Terminal IDR", "sage_teal", {"profile": "idr_nterm"}, ["plddt", "n-terminal-idr"]),
            ("plddt_three_dom_kin", "pLDDT Three-Domain Modular Protein Track", "dusty_plum", {"profile": "three_domain"}, ["plddt", "multi-domain"]),
            ("plddt_high_denovo_95", "De Novo Design High-pLDDT (>90) Validation", "muted_ochre", {"profile": "high_denovo"}, ["plddt-90", "design-qc"]),
            ("plddt_antibody_cdr_dip", "Antibody pLDDT Track with CDR-H3 Loop Dip", "slate_blue", {"profile": "two_domain"}, ["antibody-qc", "cdr-h3"]),
            ("plddt_gpcr_icl3_loop", "GPCR pLDDT Profile with Flexible ICL3 Loop", "sage_teal", {"profile": "two_domain"}, ["gpcr", "flexible-loop"]),
            ("plddt_kinase_act_loop", "Kinase Activation-Loop pLDDT Confidence Dip", "terracotta", {"profile": "three_domain"}, ["kinase", "activation-loop"]),
            ("plddt_tf_dna_bind_idr", "Transcription Factor Folded DBD + IDR Tail", "dusty_plum", {"profile": "idr_tail"}, ["transcription-factor", "idr"]),
            ("plddt_signal_cleavage", "Pre-Protein N-Terminal Signal Peptide pLDDT", "lab_graphite", {"profile": "idr_nterm"}, ["signal-peptide", "plddt"]),
            ("plddt_scaffold_qc_pass", "Self-Consistency Design pLDDT QC Profile", "muted_ochre", {"profile": "high_denovo"}, ["self-consistency", "design-filter"]),
            ("plddt_cryptic_loop", "Allosteric Flexible Loop Confidence Track", "slate_blue", {"profile": "two_domain"}, ["allostery", "plddt"]),
            ("plddt_binder_interface", "Miniprotein Binder High-pLDDT Backbone QC", "sage_teal", {"profile": "high_denovo"}, ["binder-qc", "plddt"]),
            ("plddt_phase_sep_idr", "Phase-Separating Prion-Like IDR pLDDT Track", "terracotta", {"profile": "idr_tail"}, ["llps", "disordered-protein"]),
            ("plddt_orphan_low_msa", "Orphan Protein Shallow-MSA pLDDT Profile", "lab_graphite", {"profile": "three_domain"}, ["orphan-protein", "uncertainty"]),
            ("plddt_multimer_chain", "Multimer Complex Concatenated pLDDT Track", "dusty_plum", {"profile": "two_domain"}, ["multimer-qc", "plddt"]),
            ("plddt_rna_3d_conf", "RNA 3D Structure Per-Nucleotide pLDDT Track", "muted_ochre", {"profile": "three_domain"}, ["rna-3d", "plddt"]),
            ("plddt_membrane_ec_lp", "Membrane Protein Transmembrane vs Loop pLDDT", "slate_blue", {"profile": "three_domain"}, ["membrane-protein", "plddt"]),
            ("plddt_enzyme_lid_flex", "Enzyme Catalytic Lid Conformational pLDDT", "sage_teal", {"profile": "two_domain"}, ["enzyme-lid", "flexibility"]),
            ("plddt_histone_tail_idr", "Histone Core Fold + Disordered Tail pLDDT", "terracotta", {"profile": "idr_nterm"}, ["histone-tail", "epigenetics"]),
            ("plddt_fusion_protein", "Engineered Fusion Protein Linker pLDDT", "dusty_plum", {"profile": "two_domain"}, ["fusion-protein", "linker"]),
            ("plddt_single_seq_fold", "Single-Sequence Folding Model pLDDT Track", "lab_graphite", {"profile": "high_denovo"}, ["single-sequence", "plddt"]),
            ("plddt_proteome_screen", "Proteome-Scale Structural Coverage pLDDT", "muted_ochre", {"profile": "three_domain"}, ["proteome-qc", "plddt"]),
            ("plddt_de_novo_nanocage", "Symmetric Oligomer Monomer pLDDT Validation", "slate_blue", {"profile": "high_denovo"}, ["oligomer-qc", "plddt"]),
            ("plddt_mutation_destab", "Destabilizing Missense Local pLDDT Drop", "terracotta", {"profile": "idr_nterm"}, ["missense-qc", "plddt"]),
        ],
    )

    # 20. PAE Predicted Aligned Error Matrices (25)
    add_group(
        "pae_domain_matrix", "labware-assays", "Structure Confidence & Biophysics",
        ["EDAM:topic_0082", "EDAM:topic_2814"],
        [
            ("pae_two_domain_flex", "Two-Domain Flexible-Linker PAE Matrix", "slate_blue", {"n": 10, "splits": [5], "interface": False}, ["pae", "domain-packing"]),
            ("pae_multimer_bound", "High-Confidence Heterodimer Interface PAE", "sage_teal", {"n": 10, "splits": [5], "interface": True}, ["ipae", "multimer-interface"]),
            ("pae_three_domain_mod", "Three-Domain Modular Architecture PAE Matrix", "terracotta", {"n": 12, "splits": [4, 8], "interface": False}, ["three-domain", "pae"]),
            ("pae_binder_target_ok", "De Novo Binder-Target Low-iPAE Validation", "dusty_plum", {"n": 10, "splits": [7], "interface": True}, ["binder-ipae", "design-filter"]),
            ("pae_antibody_antigen", "Antibody Heavy-Light-Antigen Tri-Chain PAE", "muted_ochre", {"n": 12, "splits": [4, 8], "interface": True}, ["antibody-antigen", "pae"]),
            ("pae_non_interacting", "Decoy Non-Interacting Chain Pair High PAE", "lab_graphite", {"n": 10, "splits": [6], "interface": False}, ["decoy-filter", "high-pae"]),
            ("pae_homotrimer_3chain", "Symmetric Homotrimer 3-Chain PAE Matrix", "slate_blue", {"n": 9, "splits": [3, 6], "interface": True}, ["homotrimer", "pae"]),
            ("pae_domain_swapped", "Inter-Domain Rigidly Packed Low-PAE Matrix", "sage_teal", {"n": 10, "splits": [4], "interface": True}, ["rigid-packing", "pae"]),
            ("pae_idr_tail_high", "Folded Domain + Disordered Tail PAE Matrix", "terracotta", {"n": 10, "splits": [7], "interface": False}, ["idr-pae", "disorder"]),
            ("pae_prot_dna_complex", "Protein-DNA Complex Inter-Entity PAE Matrix", "dusty_plum", {"n": 11, "splits": [7], "interface": True}, ["protein-dna", "pae"]),
            ("pae_prot_ligand_pae", "Protein-Small-Molecule Pocket PAE Matrix", "muted_ochre", {"n": 10, "splits": [8], "interface": True}, ["ligand-pae", "co-folding"]),
            ("pae_ternary_protac", "Ternary E3-Degrader-Target Complex PAE", "lab_graphite", {"n": 12, "splits": [4, 7], "interface": True}, ["ternary-complex", "pae"]),
            ("pae_kinase_sh2_sh3", "Kinase SH3-SH2-Catalytic 3-Domain PAE", "slate_blue", {"n": 12, "splits": [3, 7], "interface": False}, ["kinase-domains", "pae"]),
            ("pae_tcr_pmhc_complex", "TCR-Peptide-MHC Multi-Chain PAE Matrix", "sage_teal", {"n": 11, "splits": [4, 6], "interface": True}, ["tcr-pmhc", "pae"]),
            ("pae_tetramer_4chain", "Homotetramer 4-Subunit Interface PAE", "terracotta", {"n": 12, "splits": [3, 6, 9], "interface": True}, ["tetramer", "pae"]),
            ("pae_single_domain_ok", "Single Compact Globular Domain PAE Matrix", "dusty_plum", {"n": 9, "splits": [], "interface": False}, ["single-domain", "low-pae"]),
            ("pae_asymmetric_dimer", "Asymmetric Large-Small Subunit PAE Matrix", "muted_ochre", {"n": 11, "splits": [8], "interface": True}, ["asymmetric-dimer", "pae"]),
            ("pae_hinge_flex_dom", "Hinge-Connected Two-Lobe PAE Matrix", "slate_blue", {"n": 11, "splits": [6], "interface": False}, ["hinge-motion", "pae"]),
            ("pae_fusion_linker_qc", "Engineered Fusion Construct Inter-Domain PAE", "sage_teal", {"n": 9, "splits": [4], "interface": False}, ["fusion-qc", "pae"]),
            ("pae_ppi_screen_hit", "Proteome-Wide PPI Screen Positive iPAE Hit", "terracotta", {"n": 10, "splits": [5], "interface": True}, ["ppi-screen", "ipae"]),
            ("pae_peptide_groove", "Peptide-in-Groove Docking Low-PAE Matrix", "lab_graphite", {"n": 10, "splits": [8], "interface": True}, ["peptide-docking", "pae"]),
            ("pae_rna_protein_rnp", "RNP Protein-RNA Interface PAE Matrix", "dusty_plum", {"n": 11, "splits": [6], "interface": True}, ["rnp-complex", "pae"]),
            ("pae_multi_subunit_ch", "Transmembrane Hetero-Oligomer PAE Matrix", "muted_ochre", {"n": 12, "splits": [4, 8], "interface": True}, ["membrane-complex", "pae"]),
            ("pae_nanobody_target", "Nanobody-Receptor High-Affinity PAE Matrix", "slate_blue", {"n": 11, "splits": [7], "interface": True}, ["nanobody-pae", "interface"]),
            ("pae_uncertain_loop", "Flexible Internal Loop High-PAE Cross Strip", "sage_teal", {"n": 11, "splits": [4, 6], "interface": False}, ["flexible-loop", "pae"]),
        ],
    )

    # 21. Ramachandran Phi/Psi Dihedral Contours (25)
    add_group(
        "ramachandran_contours", "proteins-molecules", "Structure Confidence & Biophysics",
        ["EDAM:topic_0082", "EDAM:topic_2814"],
        [
            ("rama_general_favored", "General-Residue Ramachandran Phi/Psi Contours", "slate_blue", {"res_class": "general", "outliers": 2}, ["ramachandran", "dihedral-angles"]),
            ("rama_glycine_symmetric", "Glycine Symmetric Four-Quadrant Ramachandran", "sage_teal", {"res_class": "glycine", "outliers": 1}, ["glycine", "ramachandran"]),
            ("rama_proline_restricted", "Proline Restricted Phi=-63 Ramachandran Map", "terracotta", {"res_class": "proline", "outliers": 2}, ["proline", "ramachandran"]),
            ("rama_preproline_map", "Pre-Proline Steric Ramachandran Contour Map", "dusty_plum", {"res_class": "general", "outliers": 3}, ["pre-proline", "steric-clash"]),
            ("rama_alpha_helix_core", "Right-Handed Alpha-Helix Basin Ramachandran", "muted_ochre", {"res_class": "general", "outliers": 1}, ["alpha-helix", "phi-psi"]),
            ("rama_beta_sheet_basin", "Antiparallel Beta-Sheet Basin Ramachandran", "lab_graphite", {"res_class": "general", "outliers": 2}, ["beta-sheet", "ramachandran"]),
            ("rama_left_handed_al", "Left-Handed Alpha-L Turn Ramachandran Map", "slate_blue", {"res_class": "general", "outliers": 2}, ["left-handed-helix", "ramachandran"]),
            ("rama_cryoem_model_qc", "Cryo-EM Atomic Model Ramachandran Validation", "sage_teal", {"res_class": "general", "outliers": 3}, ["cryo-em-qc", "validation"]),
            ("rama_xray_high_res", "High-Resolution Crystal Structure Ramachandran", "terracotta", {"res_class": "general", "outliers": 1}, ["crystallography", "ramachandran"]),
            ("rama_diffusion_design", "De Novo Diffused Backbone Ramachandran QC", "dusty_plum", {"res_class": "general", "outliers": 1}, ["design-qc", "ramachandran"]),
            ("rama_md_trajectory", "MD Trajectory Phi/Psi Sampling Distribution", "muted_ochre", {"res_class": "general", "outliers": 2}, ["md-sampling", "dihedrals"]),
            ("rama_loop_flexibility", "Flexible CDR Loop Dihedral Ramachandran Map", "slate_blue", {"res_class": "glycine", "outliers": 2}, ["cdr-loop", "ramachandran"]),
            ("rama_cis_proline_iso", "Cis-Proline Peptide Isomerization Contours", "sage_teal", {"res_class": "proline", "outliers": 1}, ["cis-proline", "isomerization"]),
            ("rama_polyproline_ii", "Polyproline-II Left-Handed Helix Contours", "terracotta", {"res_class": "proline", "outliers": 2}, ["polyproline-ii", "idr"]),
            ("rama_d_amino_acid", "Mirror-Image D-Amino Acid Ramachandran Map", "dusty_plum", {"res_class": "glycine", "outliers": 2}, ["d-peptide", "mirror-protein"]),
            ("rama_cyclic_peptide", "Macrocyclic Peptide Constrained Phi/Psi Map", "lab_graphite", {"res_class": "proline", "outliers": 3}, ["cyclic-peptide", "backbone-strain"]),
            ("rama_strained_active", "Strained Catalytic-Site Outlier Ramachandran", "muted_ochre", {"res_class": "general", "outliers": 3}, ["strained-residue", "active-site"]),
            ("rama_idr_ensemble_map", "Disordered Protein Broad Ramachandran Cloud", "slate_blue", {"res_class": "glycine", "outliers": 3}, ["idr-ensemble", "ramachandran"]),
            ("rama_forcefield_cmap", "CMAP Backbone Torsion Correction Contours", "sage_teal", {"res_class": "general", "outliers": 2}, ["force-field", "cmap"]),
            ("rama_molprobity_audit", "Backbone Geometry Outlier Audit Ramachandran", "terracotta", {"res_class": "general", "outliers": 3}, ["geometry-audit", "validation"]),
            ("rama_collagen_triple", "Collagen Triple-Helix Ramachandran Basin", "dusty_plum", {"res_class": "proline", "outliers": 1}, ["collagen", "triple-helix"]),
            ("rama_beta_turn_type2", "Type-II Beta-Turn Glycine Ramachandran Map", "muted_ochre", {"res_class": "glycine", "outliers": 1}, ["beta-turn", "glycine"]),
            ("rama_torsion_diff_pr", "Torsion-Diffusion Generated Phi/Psi Density", "lab_graphite", {"res_class": "general", "outliers": 1}, ["torsion-diffusion", "dihedral"]),
            ("rama_allosteric_flip", "Peptide-Plane Flip Ramachandran Transition", "slate_blue", {"res_class": "general", "outliers": 2}, ["peptide-flip", "allostery"]),
            ("rama_membrane_helix", "Transmembrane Helix Tight Ramachandran Map", "sage_teal", {"res_class": "proline", "outliers": 2}, ["transmembrane", "ramachandran"]),
        ],
    )

    # 22. Docking Energy Funnels & Conformational Landscapes (25)
    add_group(
        "docking_energy_funnel", "proteins-molecules", "Structure Confidence & Biophysics",
        ["EDAM:topic_2275", "EDAM:topic_0082"],
        [
            ("funnel_protein_folding", "Rugged Protein Folding Free-Energy Funnel", "slate_blue", {"rugged": 1.0, "skew": 0.0}, ["energy-funnel", "protein-folding"]),
            ("funnel_smooth_denovo", "Smooth Minimal-Frustration De Novo Funnel", "sage_teal", {"rugged": 0.3, "skew": 0.0}, ["minimal-frustration", "denovo-fold"]),
            ("funnel_ligand_docking", "Protein-Ligand Docking Free-Energy Funnel", "terracotta", {"rugged": 1.15, "skew": 0.35}, ["docking-funnel", "binding-energy"]),
            ("funnel_kinetic_trap", "Misfolded Kinetic-Trap Rugged Energy Funnel", "dusty_plum", {"rugged": 1.55, "skew": -0.35}, ["kinetic-trap", "misfolding"]),
            ("funnel_binder_ppi", "Protein-Protein Interface Docking Funnel", "muted_ochre", {"rugged": 0.85, "skew": 0.25}, ["ppi-docking", "energy-landscape"]),
            ("funnel_glassy_frust", "High-Frustration Glassy Folding Landscape", "lab_graphite", {"rugged": 1.7, "skew": 0.1}, ["frustration", "glassy-landscape"]),
            ("funnel_amyloid_prion", "Native vs Amyloid-Fibril Competing Funnel", "terracotta", {"rugged": 1.45, "skew": -0.6}, ["amyloid", "aggregation"]),
            ("funnel_chaperone_aid", "Chaperone-Smoothed Folding Energy Funnel", "sage_teal", {"rugged": 0.45, "skew": 0.2}, ["chaperone", "folding-funnel"]),
            ("funnel_antibody_dock", "Antibody-Antigen Rigid-Body Docking Funnel", "slate_blue", {"rugged": 0.9, "skew": -0.2}, ["antibody-docking", "funnel"]),
            ("funnel_induced_fit", "Induced-Fit Conformational Docking Funnel", "dusty_plum", {"rugged": 1.25, "skew": 0.5}, ["induced-fit", "docking"]),
            ("funnel_molten_globule", "Molten-Globule Intermediate Folding Funnel", "muted_ochre", {"rugged": 1.1, "skew": -0.45}, ["molten-globule", "intermediate"]),
            ("funnel_rna_folding", "RNA Hierarchical Rugged Folding Funnel", "slate_blue", {"rugged": 1.6, "skew": 0.4}, ["rna-folding", "kinetic-traps"]),
            ("funnel_peptide_dock", "Flexible Peptide-in-Groove Docking Funnel", "sage_teal", {"rugged": 1.3, "skew": -0.25}, ["peptide-docking", "rmsd"]),
            ("funnel_allosteric_dual", "Bistable Dual-Basin Switch Energy Funnel", "terracotta", {"rugged": 1.35, "skew": 0.65}, ["fold-switching", "metamorphic"]),
            ("funnel_thermophilic", "Hyper-Thermostable Deep Native Energy Funnel", "lab_graphite", {"rugged": 0.55, "skew": -0.1}, ["thermostable", "delta-g"]),
            ("funnel_fep_binding", "Free-Energy Perturbation Binding Funnel", "dusty_plum", {"rugged": 0.75, "skew": 0.3}, ["fep", "binding-affinity"]),
            ("funnel_score_vs_rmsd", "Interface Score vs I-RMSD Docking Funnel", "muted_ochre", {"rugged": 0.95, "skew": -0.5}, ["i-rmsd", "docking-score"]),
            ("funnel_decoy_discrim", "Native-vs-Decoy Discriminative Energy Funnel", "slate_blue", {"rugged": 0.65, "skew": 0.15}, ["decoy-scoring", "funnel"]),
            ("funnel_cryo_refinement", "Density-Restrained Refinement Energy Funnel", "sage_teal", {"rugged": 0.5, "skew": -0.3}, ["refinement", "energy-minimization"]),
            ("funnel_covalent_dock", "Covalent Adduct Reaction-Coordinate Funnel", "terracotta", {"rugged": 1.2, "skew": 0.55}, ["covalent-docking", "barrier"]),
            ("funnel_macrocycle_conf", "Macrocycle Ring-Strain Conformational Funnel", "dusty_plum", {"rugged": 1.4, "skew": -0.15}, ["macrocycle", "conformational-search"]),
            ("funnel_membrane_insert", "Membrane Insertion Folding Energy Funnel", "muted_ochre", {"rugged": 0.8, "skew": 0.45}, ["membrane-folding", "funnel"]),
            ("funnel_neural_pot", "Neural Force-Field Learned Energy Funnel", "lab_graphite", {"rugged": 0.4, "skew": -0.4}, ["neural-potential", "energy-landscape"]),
            ("funnel_oligomer_assem", "Symmetric Oligomer Self-Assembly Funnel", "slate_blue", {"rugged": 0.7, "skew": 0.6}, ["self-assembly", "oligomer"]),
            ("funnel_entropy_barrier", "Entropic Bottleneck Folding Funnel Profile", "sage_teal", {"rugged": 1.05, "skew": -0.55}, ["conformational-entropy", "funnel"]),
        ],
    )

    # 23. Cryo-EM Density-to-Backbone Fitting (25)
    add_group(
        "cryoem_density_fit", "labware-assays", "Structure Confidence & Biophysics",
        ["EDAM:topic_0611", "EDAM:topic_0082"],
        [
            ("cryoem_helix_25a_fit", "High-Res 2.5A Cryo-EM Alpha-Helix Fit", "slate_blue", {"motif": "helix_tube", "res_tight": 0.85}, ["cryo-em", "density-fitting", "alpha-helix"]),
            ("cryoem_beta_arch_fit", "Cryo-EM Beta-Arch Density Backbone Fit", "sage_teal", {"motif": "beta_arch", "res_tight": 0.95}, ["cryo-em", "beta-strand"]),
            ("cryoem_scurve_loop", "Cryo-EM Flexible Loop Contour Map Fit", "terracotta", {"motif": "s_curve", "res_tight": 1.1}, ["cryo-em", "loop-fitting"]),
            ("cryoem_sidechain_bulge", "Atomic Side-Chain Density Bulge Fitting", "dusty_plum", {"motif": "helix_tube", "res_tight": 0.78}, ["sidechain-density", "high-res"]),
            ("cryoem_lowres_45a", "Medium-Res 4.5A Cryo-EM Tube Envelope Fit", "muted_ochre", {"motif": "helix_tube", "res_tight": 1.25}, ["medium-res", "cryo-em"]),
            ("cryoem_modelangelo_ai", "Deep Learning De Novo Cryo-EM Model Building", "lab_graphite", {"motif": "s_curve", "res_tight": 0.92}, ["automated-building", "cryo-em-ai"]),
            ("cryoem_ligand_blob", "Cryo-EM Bound-Ligand Difference Density Fit", "slate_blue", {"motif": "beta_arch", "res_tight": 0.82}, ["ligand-density", "cryo-em"]),
            ("cryoem_gpcr_tm_fit", "GPCR Transmembrane Helix Cryo-EM Fit", "sage_teal", {"motif": "helix_tube", "res_tight": 0.90}, ["gpcr", "cryo-em"]),
            ("cryoem_amyloid_core", "Amyloid Fibril Cross-Beta Cryo-EM Fit", "terracotta", {"motif": "beta_arch", "res_tight": 0.80}, ["amyloid-fibril", "cryo-em"]),
            ("cryoem_ion_channel_p", "Ion Channel Selectivity-Filter Density Fit", "dusty_plum", {"motif": "s_curve", "res_tight": 0.88}, ["ion-channel", "cryo-em"]),
            ("cryoem_ribosome_rna", "Ribosomal RNA-Protein Cryo-EM Density Fit", "muted_ochre", {"motif": "s_curve", "res_tight": 1.02}, ["ribosome", "cryo-em"]),
            ("cryoem_cryodrgn_het", "Heterogeneous Cryo-EM Continuous Map Fit", "slate_blue", {"motif": "beta_arch", "res_tight": 1.15}, ["heterogeneity", "cryo-em"]),
            ("cryoem_sharpened_map", "B-Factor Sharpened High-Contrast Map Fit", "sage_teal", {"motif": "helix_tube", "res_tight": 0.74}, ["map-sharpening", "cryo-em"]),
            ("cryoem_subtomo_cet", "Cryo-ET Subtomogram Averaged Backbone Fit", "terracotta", {"motif": "beta_arch", "res_tight": 1.30}, ["cryo-et", "subtomogram"]),
            ("cryoem_realspace_ref", "Real-Space Cryo-EM Torsion Refinement", "lab_graphite", {"motif": "s_curve", "res_tight": 0.84}, ["real-space-refinement", "cryo-em"]),
            ("cryoem_glycan_branch", "N-Glycan Density Stalk Cryo-EM Fitting", "dusty_plum", {"motif": "beta_arch", "res_tight": 1.08}, ["glycan-density", "cryo-em"]),
            ("cryoem_water_peaks", "Sub-2A Cryo-EM Ordered Water Density Fit", "muted_ochre", {"motif": "helix_tube", "res_tight": 0.72}, ["sub-2a", "cryo-em"]),
            ("cryoem_flexible_mdff", "MD Flexible Fitting into Cryo-EM Map", "slate_blue", {"motif": "s_curve", "res_tight": 1.05}, ["mdff", "flexible-fitting"]),
            ("cryoem_spike_trimer", "Viral Glycoprotein Apex Cryo-EM Density", "sage_teal", {"motif": "beta_arch", "res_tight": 0.96}, ["viral-spike", "cryo-em"]),
            ("cryoem_antibody_fab", "Fab-Antigen Interface Cryo-EM Map Fit", "terracotta", {"motif": "s_curve", "res_tight": 0.90}, ["fab-interface", "cryo-em"]),
            ("cryoem_local_res_var", "Variable Local-Resolution Cryo-EM Contour", "dusty_plum", {"motif": "helix_tube", "res_tight": 1.18}, ["local-resolution", "cryo-em"]),
            ("cryoem_c_alpha_trace", "Automated C-Alpha Backbone Tracing in Map", "muted_ochre", {"motif": "s_curve", "res_tight": 0.98}, ["backbone-tracing", "cryo-em-ai"]),
            ("cryoem_proteasome_ch", "26S Proteasome Core Subunit Density Fit", "lab_graphite", {"motif": "beta_arch", "res_tight": 0.86}, ["proteasome", "cryo-em"]),
            ("cryoem_spliceosome", "Spliceosome Active-Core Cryo-EM Fit", "slate_blue", {"motif": "s_curve", "res_tight": 1.12}, ["spliceosome", "cryo-em"]),
            ("cryoem_af_docked_map", "Predicted-Model Docked into Cryo-EM Map", "sage_teal", {"motif": "helix_tube", "res_tight": 0.94}, ["hybrid-modeling", "cryo-em"]),
        ],
    )

    # 24. Conformational Dynamics Ensemble & Boltzmann Sampling (25)
    add_group(
        "md_conformational_ensemble", "proteins-molecules", "Structure Confidence & Biophysics",
        ["EDAM:topic_0176", "EDAM:topic_0082"],
        [
            ("md_ens_open_closed", "Open-to-Closed Allosteric Hinge Ensemble", "slate_blue", {"states": 4, "amp": 18.0}, ["conformational-ensemble", "allostery"]),
            ("md_ens_boltzmann_gen", "Boltzmann Generator Equilibrium Sampling", "sage_teal", {"states": 5, "amp": 16.0}, ["boltzmann-generator", "sampling"]),
            ("md_ens_kinase_dfg", "Kinase DFG-In to DFG-Out State Ensemble", "terracotta", {"states": 4, "amp": 20.0}, ["dfg-flip", "kinase-dynamics"]),
            ("md_ens_gpcr_active", "GPCR Inactive-to-Active TM6 Outward Swing", "dusty_plum", {"states": 4, "amp": 19.0}, ["gpcr-activation", "ensemble"]),
            ("md_ens_cryptic_pocket", "Cryptic Pocket Opening Dynamics Ensemble", "muted_ochre", {"states": 5, "amp": 15.0}, ["cryptic-pocket", "md-ensemble"]),
            ("md_ens_pca_essential", "Essential Dynamics Principal Motion Mode", "lab_graphite", {"states": 4, "amp": 17.0}, ["essential-dynamics", "pca-mode"]),
            ("md_ens_markov_state", "Markov State Model Two-Basin Transition", "slate_blue", {"states": 3, "amp": 19.5}, ["msm", "kinetics"]),
            ("md_ens_enzyme_lid", "Enzyme Catalytic-Lid Gating Ensemble", "sage_teal", {"states": 4, "amp": 21.0}, ["catalytic-lid", "gating"]),
            ("md_ens_fold_switch", "Metamorphic Fold-Switching Two-Well States", "terracotta", {"states": 3, "amp": 22.0}, ["metamorphic-protein", "fold-switch"]),
            ("md_ens_idr_coil", "Intrinsically Disordered Conformational Cloud", "dusty_plum", {"states": 5, "amp": 21.5}, ["idr-ensemble", "polymer-physics"]),
            ("md_ens_msa_cluster", "MSA-Clustered Alternate-State Prediction", "muted_ochre", {"states": 4, "amp": 16.5}, ["af-cluster", "alt-conformation"]),
            ("md_ens_diffusion_ens", "Flow-Matched Structural Ensemble Sampling", "slate_blue", {"states": 5, "amp": 17.5}, ["structural-ensemble", "generative-md"]),
            ("md_ens_ion_gate_open", "Ion Channel Activation Gate Transition", "sage_teal", {"states": 4, "amp": 18.5}, ["channel-gating", "conformational"]),
            ("md_ens_antibody_cdr3", "Antibody CDR-H3 Loop Conformational Ensemble", "terracotta", {"states": 5, "amp": 14.5}, ["cdr-dynamics", "antibody"]),
            ("md_ens_transporter_alt", "Alternating-Access Transporter Conformers", "lab_graphite", {"states": 3, "amp": 20.5}, ["alternating-access", "transporter"]),
            ("md_ens_umbrella_pmf", "Umbrella-Sampling Potential of Mean Force", "dusty_plum", {"states": 4, "amp": 15.5}, ["pmf", "umbrella-sampling"]),
            ("md_ens_metadynamics", "Metadynamics Free-Energy Basin Exploration", "muted_ochre", {"states": 5, "amp": 19.0}, ["metadynamics", "enhanced-sampling"]),
            ("md_ens_rna_ribosw", "Riboswitch Ligand-Gated Conformational Shift", "slate_blue", {"states": 3, "amp": 18.0}, ["riboswitch", "rna-dynamics"]),
            ("md_ens_allosteric_eff", "Allosteric Effector Population-Shift Curve", "sage_teal", {"states": 4, "amp": 17.0}, ["population-shift", "allostery"]),
            ("md_ens_normal_mode", "Elastic Network Normal-Mode Deformation", "terracotta", {"states": 4, "amp": 16.0}, ["normal-mode", "enm"]),
            ("md_ens_unbinding_path", "Ligand Unbinding Transition-State Ensemble", "dusty_plum", {"states": 5, "amp": 18.5}, ["unbinding", "residence-time"]),
            ("md_ens_nmr_order_s2", "NMR Backbone Dynamics Ensemble & States", "muted_ochre", {"states": 4, "amp": 13.5}, ["nmr-dynamics", "order-parameter"]),
            ("md_ens_cryo_continuum", "Continuous Conformational Variability Motion", "lab_graphite", {"states": 5, "amp": 16.5}, ["continuous-motion", "heterogeneity"]),
            ("md_ens_coarse_grain", "Neural Coarse-Grained MD Ensemble Trajectory", "slate_blue", {"states": 4, "amp": 19.5}, ["coarse-grained-md", "neural-cg"]),
            ("md_ens_chaperone_cyc", "ATP-Driven Conformational Cycle Two-Well", "sage_teal", {"states": 3, "amp": 21.0}, ["atp-cycle", "molecular-motor"]),
        ],
    )

    # 25. DNA Tokenization & Long-Context Regulatory Tracks (25)
    add_group(
        "dna_token_regulatory_track", "dna-rna-crispr", "DNA Foundation Models & Regulatory Genomics",
        ["EDAM:topic_0203", "EDAM:topic_3173"],
        [
            ("dna_reg_atac_chip", "DNA Tokens -> ATAC Chromatin & Motif Saliency", "slate_blue", {"n_tok": 8, "peaks": [0.28, 0.68]}, ["dna-fm", "atac-seq", "saliency"]),
            ("dna_reg_longctx_100k", "Long-Context Epigenomic Track Predictor", "sage_teal", {"n_tok": 9, "peaks": [0.22, 0.55, 0.82]}, ["long-context", "epigenomics"]),
            ("dna_reg_bpe_promoter", "BPE DNA Tokenization & Promoter CAGE Peak", "terracotta", {"n_tok": 7, "peaks": [0.48]}, ["bpe-dna", "cage-seq", "promoter"]),
            ("dna_reg_kmer_enhancer", "6-mer DNA Tokens & Active Enhancer Track", "dusty_plum", {"n_tok": 8, "peaks": [0.35, 0.74]}, ["kmer-dna", "enhancer-track"]),
            ("dna_reg_single_nt_bp", "Base-Pair Resolution Regulatory Track Model", "muted_ochre", {"n_tok": 10, "peaks": [0.30, 0.65]}, ["base-resolution", "chromatin"]),
            ("dna_reg_h3k27ac_mark", "H3K27ac Active-Enhancer Multi-Track Profile", "lab_graphite", {"n_tok": 8, "peaks": [0.24, 0.72]}, ["h3k27ac", "histone-marks"]),
            ("dna_reg_h3k4me3_tss", "H3K4me3 Promoter Peak & Motif Importance", "slate_blue", {"n_tok": 9, "peaks": [0.42, 0.78]}, ["h3k4me3", "tss"]),
            ("dna_reg_ctcf_insul", "CTCF Insulator Binding Peak & Saliency", "sage_teal", {"n_tok": 8, "peaks": [0.18, 0.84]}, ["ctcf", "insulator"]),
            ("dna_reg_dnase_footpr", "DNase-I Hypersensitivity Footprint Profile", "terracotta", {"n_tok": 10, "peaks": [0.38, 0.62]}, ["dnase-seq", "footprinting"]),
            ("dna_reg_pioneer_tf", "Pioneer TF Chromatin-Opening Signal Track", "dusty_plum", {"n_tok": 7, "peaks": [0.52]}, ["pioneer-tf", "accessibility"]),
            ("dna_reg_super_enhanc", "Super-Enhancer Broad Multi-Peak Regulatory Map", "muted_ochre", {"n_tok": 9, "peaks": [0.25, 0.48, 0.71]}, ["super-enhancer", "chromatin"]),
            ("dna_reg_methyl_cpg", "CpG Island Methylation & Accessibility Track", "slate_blue", {"n_tok": 8, "peaks": [0.45, 0.76]}, ["cpg-island", "dna-methylation"]),
            ("dna_reg_rnapol2_paus", "RNA Pol II Promoter-Proximal Pausing Track", "sage_teal", {"n_tok": 9, "peaks": [0.32, 0.60]}, ["pol2-pausing", "transcription"]),
            ("dna_reg_eqtl_noncod", "Non-Coding eQTL Regulatory Effect Track", "terracotta", {"n_tok": 8, "peaks": [0.26, 0.66]}, ["noncoding-eqtl", "variant-effect"]),
            ("dna_reg_gwas_finemap", "GWAS Credible-Set Regulatory Signal Track", "lab_graphite", {"n_tok": 10, "peaks": [0.40, 0.80]}, ["gwas-finemapping", "regulatory-ai"]),
            ("dna_reg_mpra_activity", "MPRA Synthetic Enhancer Activity Predictor", "dusty_plum", {"n_tok": 7, "peaks": [0.34, 0.68]}, ["mpra", "enhancer-design"]),
            ("dna_reg_tissue_spec", "Cell-Type Specific Chromatin Track Prediction", "muted_ochre", {"n_tok": 9, "peaks": [0.20, 0.58, 0.85]}, ["cell-type-specific", "atac"]),
            ("dna_reg_polycomb_rep", "H3K27me3 Polycomb Repressive Domain Track", "slate_blue", {"n_tok": 8, "peaks": [0.50, 0.75]}, ["h3k27me3", "polycomb"]),
            ("dna_reg_bivalent_prm", "Bivalent Stem-Cell Promoter Dual-Mark Track", "sage_teal", {"n_tok": 9, "peaks": [0.36, 0.64]}, ["bivalent-promoter", "epigenetics"]),
            ("dna_reg_crispri_pert", "CRISPRi Enhancer Silencing Signal Track", "terracotta", {"n_tok": 8, "peaks": [0.29, 0.70]}, ["crispri", "enhancer-validation"]),
            ("dna_reg_rloop_quadr", "G-Quadruplex & R-Loop Epigenomic Track", "dusty_plum", {"n_tok": 10, "peaks": [0.44, 0.79]}, ["g-quadruplex", "dna-structure"]),
            ("dna_reg_origin_repl", "Replication-Timing Genomic Signal Track", "muted_ochre", {"n_tok": 7, "peaks": [0.22, 0.62]}, ["replication-timing", "genomics"]),
            ("dna_reg_proseq_nasct", "Nascent RNA Bidirectional eRNA Track", "lab_graphite", {"n_tok": 9, "peaks": [0.33, 0.67]}, ["pro-seq", "erna"]),
            ("dna_reg_plant_cis", "Plant Cis-Regulatory Element DNA-LM Track", "slate_blue", {"n_tok": 8, "peaks": [0.27, 0.73]}, ["plant-genomics", "cis-regulatory"]),
            ("dna_reg_multi_sp_aln", "Cross-Species Conserved Regulatory Track", "sage_teal", {"n_tok": 10, "peaks": [0.31, 0.59, 0.84]}, ["cross-species", "dna-fm"]),
        ],
    )

    # 26. Enhancer-Promoter 3D Chromatin Loops (25)
    add_group(
        "enhancer_promoter_loop", "dna-rna-crispr", "DNA Foundation Models & Regulatory Genomics",
        ["EDAM:topic_3173", "EDAM:topic_0203"],
        [
            ("enh_loop_distal_tss", "Distal Enhancer-Promoter 3D Contact Arcs", "slate_blue", {"tss": 0.72, "enh": [0.16, 0.38]}, ["enhancer-promoter", "3d-genome"]),
            ("enh_loop_ctcf_tad", "CTCF-Bounded TAD Chromatin Loop Attention", "sage_teal", {"tss": 0.68, "enh": [0.20, 0.44]}, ["tad-loop", "ctcf-anchors"]),
            ("enh_loop_multi_enh", "Multi-Enhancer Shadow-Hub Promoter Looping", "terracotta", {"tss": 0.78, "enh": [0.14, 0.32, 0.50]}, ["shadow-enhancer", "chromatin-loop"]),
            ("enh_loop_upstream_dn", "Bidirectional Upstream & Downstream Enhancers", "dusty_plum", {"tss": 0.48, "enh": [0.16, 0.82]}, ["bidirectional-enhancer", "loop"]),
            ("enh_loop_hic_microc", "Micro-C High-Res Promoter Contact Arcs", "muted_ochre", {"tss": 0.64, "enh": [0.18, 0.40]}, ["micro-c", "hi-c"]),
            ("enh_loop_abc_model", "Activity-by-Contact (ABC) Enhancer Score", "lab_graphite", {"tss": 0.74, "enh": [0.22, 0.46]}, ["abc-model", "enhancer-gene"]),
            ("enh_loop_eqtl_causal", "Long-Range Causal Variant Enhancer Loop", "slate_blue", {"tss": 0.70, "enh": [0.15, 0.35]}, ["causal-variant", "long-range"]),
            ("enh_loop_silencer_r", "Distal Silencer-Promoter Repressive Loop", "terracotta", {"tss": 0.66, "enh": [0.24, 0.42]}, ["silencer", "chromatin-repression"]),
            ("enh_loop_super_hub", "Super-Enhancer Condensate Promoter Hub", "sage_teal", {"tss": 0.80, "enh": [0.16, 0.30, 0.46]}, ["super-enhancer", "transcriptional-hub"]),
            ("enh_loop_cohesin_ext", "Cohesin Loop-Extrusion Contact Trajectory", "dusty_plum", {"tss": 0.62, "enh": [0.14, 0.36]}, ["loop-extrusion", "cohesin"]),
            ("enh_loop_akita_3d", "Sequence-to-3D Chromatin Contact Predictor", "muted_ochre", {"tss": 0.76, "enh": [0.20, 0.48]}, ["3d-chromatin-ai", "contact-arcs"]),
            ("enh_loop_locus_ctrl", "Locus Control Region Long-Range Looping", "slate_blue", {"tss": 0.72, "enh": [0.12, 0.28, 0.44]}, ["lcr", "globin-locus"]),
            ("enh_loop_bivalent_sw", "Developmental Enhancer Switching Loop Map", "sage_teal", {"tss": 0.54, "enh": [0.18, 0.84]}, ["enhancer-switching", "development"]),
            ("enh_loop_oncogene_hj", "TAD-Boundary Disruption Enhancer Hijacking", "terracotta", {"tss": 0.75, "enh": [0.15, 0.39]}, ["enhancer-hijacking", "cancer-genomics"]),
            ("enh_loop_immune_il", "Cytokine Cluster Long-Range Enhancer Loop", "dusty_plum", {"tss": 0.60, "enh": [0.16, 0.34, 0.84]}, ["immune-locus", "enhancer-loop"]),
            ("enh_loop_neural_arc", "Activity-Dependent Neuronal Enhancer Loop", "muted_ochre", {"tss": 0.69, "enh": [0.21, 0.45]}, ["neurogenomics", "enhancer-arc"]),
            ("enh_loop_promoter_p", "Promoter-Promoter Co-Transcribed Gene Loop", "lab_graphite", {"tss": 0.56, "enh": [0.22, 0.80]}, ["promoter-promoter", "co-regulation"]),
            ("enh_loop_trans_inter", "Inter-Domain Regulatory Attention Bridge", "slate_blue", {"tss": 0.77, "enh": [0.18, 0.42]}, ["long-context-attn", "chromatin"]),
            ("enh_loop_pchic_net", "Promoter-Capture Hi-C Interaction Arcs", "sage_teal", {"tss": 0.65, "enh": [0.14, 0.33, 0.86]}, ["pchic", "promoter-capture"]),
            ("enh_loop_chip_loop", "HiChIP H3K27ac Active Loop Contact Map", "terracotta", {"tss": 0.71, "enh": [0.19, 0.43]}, ["hichip", "active-loops"]),
            ("enh_loop_sc_coaccess", "Single-Cell Cicero Co-Accessibility Arcs", "dusty_plum", {"tss": 0.63, "enh": [0.17, 0.37]}, ["co-accessibility", "scatac"]),
            ("enh_loop_crispr_del", "Enhancer Deletion Target-Gene Loop Assay", "muted_ochre", {"tss": 0.73, "enh": [0.23, 0.47]}, ["crispr-screen", "enhancer-target"]),
            ("enh_loop_imprinting", "Imprinted CTCF Allele-Specific Loop Map", "lab_graphite", {"tss": 0.52, "enh": [0.16, 0.78]}, ["imprinting", "allele-specific"]),
            ("enh_loop_polycomb_pc", "Polycomb-Mediated Repressive Loop Anchor", "slate_blue", {"tss": 0.67, "enh": [0.13, 0.36]}, ["polycomb-loop", "silencing"]),
            ("enh_loop_synteny_con", "Evolutionarily Conserved Enhancer-Gene Arc", "sage_teal", {"tss": 0.79, "enh": [0.17, 0.41]}, ["conserved-loop", "regulatory"]),
        ],
    )

    # 27. Motif Saliency & Nucleotide Attribution Logo (25)
    add_group(
        "motif_saliency_logo", "dna-rna-crispr", "DNA Foundation Models & Regulatory Genomics",
        ["EDAM:topic_0204", "EDAM:topic_3474"],
        [
            ("motif_sal_tf_core", "TF Binding Motif Logo & Attribution Saliency", "slate_blue", {"n_pos": 9, "core": 2}, ["motif-logo", "saliency", "tfbs"]),
            ("motif_sal_integrated_g", "Integrated Gradients Nucleotide Attribution", "sage_teal", {"n_pos": 10, "core": 3}, ["integrated-gradients", "attribution"]),
            ("motif_sal_deeplift", "DeepLIFT Contribution-Score Motif Saliency", "terracotta", {"n_pos": 9, "core": 1}, ["deeplift", "motif-discovery"]),
            ("motif_sal_ism_mutate", "In-Silico Saturation Mutagenesis Motif Map", "dusty_plum", {"n_pos": 8, "core": 2}, ["ism", "mutagenesis"]),
            ("motif_sal_ctcf_11bp", "CTCF Extended Core Motif Information Logo", "muted_ochre", {"n_pos": 10, "core": 2}, ["ctcf-motif", "pwm"]),
            ("motif_sal_tata_box", "Core Promoter TATA-Box Motif Saliency", "lab_graphite", {"n_pos": 8, "core": 1}, ["tata-box", "core-promoter"]),
            ("motif_sal_bipartite", "Composite Co-Binding Motif Saliency Profile", "slate_blue", {"n_pos": 10, "core": 1}, ["composite-motif", "co-binding"]),
            ("motif_sal_repressor", "Negative-Attribution Repressor Motif Logo", "terracotta", {"n_pos": 9, "core": 3}, ["repressor-motif", "negative-saliency"]),
            ("motif_sal_splice_don", "5-Prime Splice-Donor Consensus Motif Logo", "sage_teal", {"n_pos": 8, "core": 2}, ["splice-donor", "motif-logo"]),
            ("motif_sal_splice_acc", "3-Prime Polypyrimidine Acceptor Motif Logo", "dusty_plum", {"n_pos": 9, "core": 2}, ["splice-acceptor", "motif"]),
            ("motif_sal_kozak_seq", "Translation Initiation Kozak Motif Saliency", "muted_ochre", {"n_pos": 8, "core": 3}, ["kozak-motif", "translation"]),
            ("motif_sal_poly_a_sig", "Cleavage & Polyadenylation Signal Motif", "slate_blue", {"n_pos": 9, "core": 1}, ["polya-signal", "rna-processing"]),
            ("motif_sal_rbp_kmer", "RNA-Binding Protein Motif Attribution Map", "sage_teal", {"n_pos": 8, "core": 2}, ["rbp-motif", "rna-lm"]),
            ("motif_sal_ap1_enh", "AP-1 Enhancer Grammar Motif Saliency Logo", "terracotta", {"n_pos": 9, "core": 2}, ["ap1-motif", "enhancer-grammar"]),
            ("motif_sal_p53_palin", "Palindromic Tumor-Suppressor Motif Saliency", "dusty_plum", {"n_pos": 10, "core": 2}, ["palindromic-motif", "tfbs"]),
            ("motif_sal_nfkb_infl", "Inflammatory NF-kB Binding Motif Saliency", "muted_ochre", {"n_pos": 9, "core": 3}, ["nfkb", "immune-motif"]),
            ("motif_sal_sox_oct_sy", "Pluripotency Cooperative Motif Synergy Logo", "lab_graphite", {"n_pos": 10, "core": 3}, ["motif-synergy", "pluripotency"]),
            ("motif_sal_pam_crispr", "CRISPR Protospacer PAM-Preference Logo", "slate_blue", {"n_pos": 8, "core": 3}, ["pam-motif", "crispr"]),
            ("motif_sal_methyl_sens", "Methylation-Sensitive TF Motif Attribution", "sage_teal", {"n_pos": 9, "core": 2}, ["methyl-sensitive", "epigenetics"]),
            ("motif_sal_gwas_disr", "Variant Motif-Disruption Delta-Saliency Map", "terracotta", {"n_pos": 10, "core": 2}, ["motif-disruption", "noncoding-vep"]),
            ("motif_sal_m6a_drach", "m6A RNA Modification DRACH Motif Saliency", "dusty_plum", {"n_pos": 8, "core": 1}, ["m6a", "epitranscriptomics"]),
            ("motif_sal_micro_seed", "miRNA 3-UTR Seed-Match Attribution Logo", "muted_ochre", {"n_pos": 9, "core": 1}, ["mirna-seed", "post-transcriptional"]),
            ("motif_sal_shinedalg", "Prokaryotic Ribosome-Binding Site Motif", "lab_graphite", {"n_pos": 8, "core": 2}, ["rbs", "synthetic-biology"]),
            ("motif_sal_tfmodisco", "Clustered Seqlet Motif Discovery Summary", "slate_blue", {"n_pos": 10, "core": 1}, ["seqlet", "motif-discovery"]),
            ("motif_sal_protein_dom", "Conserved Short Linear Peptide Motif Logo", "sage_teal", {"n_pos": 9, "core": 3}, ["slim-motif", "protein-motif"]),
        ],
    )

    # 28. Deep Splicing & Isoform Prediction Track (25)
    add_group(
        "splice_variant_track", "dna-rna-crispr", "DNA Foundation Models & Regulatory Genomics",
        ["EDAM:topic_3320", "EDAM:topic_3474"],
        [
            ("splice_exon_skipping", "Deep Splicing Exon-Skipping Variant Track", "slate_blue", {"event": "exon_skip"}, ["splicing", "exon-skipping", "splice-ai"]),
            ("splice_cryptic_acc", "Cryptic Splice-Acceptor Activation Predictor", "terracotta", {"event": "cryptic_acceptor"}, ["cryptic-splice", "acceptor"]),
            ("splice_intron_retain", "Intron-Retention Pathogenic Splice Track", "sage_teal", {"event": "intron_retention"}, ["intron-retention", "rna-splicing"]),
            ("splice_three_exon_ca", "Cassette-Exon Inclusion PSI Prediction", "dusty_plum", {"event": "three_exon"}, ["cassette-exon", "psi"]),
            ("splice_deep_intronic", "Deep-Intronic Pseudoexon Activation Track", "muted_ochre", {"event": "cryptic_acceptor"}, ["pseudoexon", "deep-intronic"]),
            ("splice_branchpoint", "Branchpoint Mutation Splice-Loss Profile", "lab_graphite", {"event": "exon_skip"}, ["branchpoint", "splice-variant"]),
            ("splice_donor_loss", "Canonical 5-Prime Donor-Loss Splice Track", "slate_blue", {"event": "intron_retention"}, ["donor-loss", "clinical-genetics"]),
            ("splice_alt_3prime", "Alternative 3-Prime Splice-Site Usage Map", "sage_teal", {"event": "cryptic_acceptor"}, ["alt-3ss", "isoforms"]),
            ("splice_mut_exclusive", "Mutually Exclusive Exon Splicing Switch", "terracotta", {"event": "exon_skip"}, ["mutually-exclusive", "isoform"]),
            ("splice_tissue_neural", "Brain-Specific Microexon Splicing Track", "dusty_plum", {"event": "three_exon"}, ["microexon", "neuro-splicing"]),
            ("splice_aso_rescue", "Antisense Oligonucleotide Splice-Rescue Map", "muted_ochre", {"event": "exon_skip"}, ["aso-therapy", "exon-inclusion"]),
            ("splice_nmd_poison", "Poison-Exon NMD-Coupled Splicing Predictor", "slate_blue", {"event": "three_exon"}, ["poison-exon", "nmd"]),
            ("splice_synonymous_ex", "Exonic Splicing Enhancer Synonymous Variant", "sage_teal", {"event": "cryptic_acceptor"}, ["ese-disruption", "synonymous"]),
            ("splice_splicing_qtl", "sQTL Genetic Splice-Ratio Prediction Track", "terracotta", {"event": "intron_retention"}, ["sqtl", "rna-seq"]),
            ("splice_cancer_sf3b1", "Spliceosome-Mutant Aberrant Junction Track", "lab_graphite", {"event": "cryptic_acceptor"}, ["sf3b1", "cancer-splicing"]),
            ("splice_long_read_iso", "Full-Length Isoform Junction Quantification", "dusty_plum", {"event": "exon_skip"}, ["isoform-quant", "long-read"]),
            ("splice_rbfox_reg", "RBP-Regulated Alternative Splicing Model", "muted_ochre", {"event": "three_exon"}, ["rbp-splicing", "cis-elements"]),
            ("splice_u12_minor", "Minor U12-Type Intron Splicing Track", "slate_blue", {"event": "intron_retention"}, ["u12-intron", "splicing"]),
            ("splice_circrna_back", "Back-Splicing Circular RNA Junction Track", "sage_teal", {"event": "three_exon"}, ["circrna", "back-splicing"]),
            ("splice_trans_splicing", "Chimeric Fusion Trans-Splicing Junction Map", "terracotta", {"event": "exon_skip"}, ["fusion-transcript", "splicing"]),
            ("splice_poly_tract", "Polypyrimidine-Tract Weakening Variant Track", "dusty_plum", {"event": "cryptic_acceptor"}, ["polypyrimidine", "splice-site"]),
            ("splice_co_transcript", "Co-Transcriptional Pol-II Splicing Kinetics", "muted_ochre", {"event": "intron_retention"}, ["co-transcriptional", "splicing"]),
            ("splice_rare_disease", "Rare-Disease Clinical Splice-Delta Report", "lab_graphite", {"event": "exon_skip"}, ["rare-disease", "diagnostics"]),
            ("splice_small_mol_mod", "Small-Molecule Splice-Modulator Track", "slate_blue", {"event": "three_exon"}, ["splice-modulator", "rna-drug"]),
            ("splice_utr_isoform", "5-Prime UTR Alternative Splicing Track", "sage_teal", {"event": "cryptic_acceptor"}, ["utr-splicing", "isoforms"]),
        ],
    )

    # 29. Single-Cell Foundation Model Masked-Gene Pretraining (25)
    add_group(
        "scfm_masked_gene_pretrain", "cells-immune", "Single-Cell Foundation Models & Perturbation AI",
        ["EDAM:topic_3474", "EDAM:topic_3308"],
        [
            ("scfm_masked_gene_8", "Single-Cell FM Masked-Gene Self-Supervision", "slate_blue", {"genes": 8, "masks": [2, 6]}, ["single-cell-fm", "masked-gene"]),
            ("scfm_rank_value_enc", "Rank-Value Gene-Token Transformer Encoding", "sage_teal", {"genes": 9, "masks": [3, 7]}, ["rank-value", "single-cell-fm"]),
            ("scfm_binned_expr_mlm", "Binned Expression-Token Masked Objective", "terracotta", {"genes": 8, "masks": [1, 5]}, ["single-cell-fm", "expression-bins"]),
            ("scfm_zero_shot_annot", "Zero-Shot Cell-Type Reference Embedding", "dusty_plum", {"genes": 9, "masks": [2, 5]}, ["cell-annotation", "zero-shot"]),
            ("scfm_dropout_impute", "Single-Cell Technical Dropout Imputation FM", "muted_ochre", {"genes": 8, "masks": [3, 6]}, ["imputation", "scrna-seq"]),
            ("scfm_batch_invariant", "Batch-Invariant Atlas-Scale Cell Foundation", "lab_graphite", {"genes": 10, "masks": [2, 7]}, ["batch-correction", "cell-atlas"]),
            ("scfm_immune_tcell_fm", "T-Cell State Masked-Transcriptome Model", "slate_blue", {"genes": 8, "masks": [2, 4]}, ["t-cell-states", "immunology-ai"]),
            ("scfm_tumor_microenv", "Tumor Microenvironment Single-Cell FM", "terracotta", {"genes": 9, "masks": [1, 6]}, ["tme", "oncology-ai"]),
            ("scfm_spatial_niche_m", "Spatial Niche Context Masked-Gene Model", "sage_teal", {"genes": 8, "masks": [3, 7]}, ["spatial-fm", "masked-gene"]),
            ("scfm_gene_dosage_sen", "In-Silico Gene Dosage Sensitivity Probing", "dusty_plum", {"genes": 9, "masks": [4]}, ["dosage-sensitivity", "in-silico"]),
            ("scfm_pathway_module", "Co-Expressed Pathway Gene-Attention FM", "muted_ochre", {"genes": 10, "masks": [3, 6]}, ["pathway-attention", "scfm"]),
            ("scfm_cross_species", "Cross-Species Ortholog Cell Foundation Model", "slate_blue", {"genes": 8, "masks": [1, 6]}, ["cross-species", "cell-atlas"]),
            ("scfm_developmental", "Embryonic Lineage Trajectory Cell-FM Token", "sage_teal", {"genes": 9, "masks": [2, 8]}, ["development", "lineage-fm"]),
            ("scfm_neuron_subtype", "Cortical Neuron Subtype Masked-Gene FM", "terracotta", {"genes": 8, "masks": [4, 7]}, ["neuro-atlas", "single-cell-fm"]),
            ("scfm_stem_differ", "Pluripotent-to-Differentiated Cell-FM", "dusty_plum", {"genes": 9, "masks": [1, 4]}, ["differentiation", "stem-cells"]),
            ("scfm_clinical_cohort", "Patient-Level Cell-Embedding Aggregation FM", "lab_graphite", {"genes": 10, "masks": [4, 8]}, ["patient-level", "clinical-sc"]),
            ("scfm_multi_tissue", "Pan-Tissue 50M-Cell Foundation Self-Supervision", "muted_ochre", {"genes": 8, "masks": [0, 5]}, ["pan-tissue", "cell-census"]),
            ("scfm_atac_peak_mask", "scATAC-seq Masked Chromatin-Peak Modeling", "slate_blue", {"genes": 9, "masks": [3, 6]}, ["scatac-fm", "masked-peak"]),
            ("scfm_cell_cycle_reg", "Cell-Cycle Phase Disentangled Cell-FM", "sage_teal", {"genes": 8, "masks": [2, 5]}, ["cell-cycle", "disentanglement"]),
            ("scfm_cytokine_resp", "Cytokine Stimulation Gene-Recovery Model", "terracotta", {"genes": 9, "masks": [5, 7]}, ["cytokine-response", "immune"]),
            ("scfm_rare_cell_det", "Rare Cell-Population Latent Detection FM", "dusty_plum", {"genes": 8, "masks": [1, 7]}, ["rare-cells", "foundation-model"]),
            ("scfm_drug_target_id", "In-Silico Therapeutic Target Discovery FM", "muted_ochre", {"genes": 10, "masks": [2, 5]}, ["target-discovery", "scfm"]),
            ("scfm_organoid_fid", "Organoid-to-Primary Tissue Fidelity FM", "lab_graphite", {"genes": 9, "masks": [0, 4]}, ["organoid", "reference-mapping"]),
            ("scfm_aging_clock_sc", "Single-Cell Transcriptomic Aging Clock FM", "slate_blue", {"genes": 8, "masks": [3, 5]}, ["aging-clock", "single-cell"]),
            ("scfm_virtual_cell", "Virtual-Cell Universal State Representation", "sage_teal", {"genes": 10, "masks": [1, 6, 8]}, ["virtual-cell", "foundation-model"]),
        ],
    )

    # 30. Perturbation Latent-Space Vector Shifts (25)
    add_group(
        "perturb_latent_vector_shift", "cells-immune", "Single-Cell Foundation Models & Perturbation AI",
        ["EDAM:topic_3474", "EDAM:topic_3308"],
        [
            ("perturb_single_crispr", "CRISPR Knockout Perturbation Latent Shift", "slate_blue", {"mode": "single_ko"}, ["perturb-seq", "latent-shift"]),
            ("perturb_combo_double", "Combinatorial Double-Gene Perturbation Shift", "sage_teal", {"mode": "combinatorial"}, ["combinatorial-ko", "epistasis"]),
            ("perturb_fate_bifurc", "Perturbation-Induced Lineage Bifurcation", "terracotta", {"mode": "bifurcation"}, ["fate-bifurcation", "reprogramming"]),
            ("perturb_drug_dose_vec", "Small-Molecule Dose-Response Latent Vector", "dusty_plum", {"mode": "single_ko"}, ["chemical-perturb", "drug-shift"]),
            ("perturb_disease_rev", "Disease-to-Healthy Transcriptomic Reversal", "muted_ochre", {"mode": "single_ko"}, ["disease-reversal", "therapeutics"]),
            ("perturb_synergy_add", "Non-Linear Genetic Synergy Vector Addition", "lab_graphite", {"mode": "combinatorial"}, ["genetic-interaction", "synergy"]),
            ("perturb_tcell_exhaust", "T-Cell Exhaustion Reversal Latent Shift", "slate_blue", {"mode": "single_ko"}, ["t-cell-rejuvenation", "immuno-ai"]),
            ("perturb_macrophage_m", "Macrophage Polarization Latent Vector Field", "sage_teal", {"mode": "bifurcation"}, ["macrophage", "polarization"]),
            ("perturb_tf_reprogram", "Transcription-Factor Direct Reprogramming", "terracotta", {"mode": "combinatorial"}, ["reprogramming", "tf-overexpression"]),
            ("perturb_cytokine_sh", "Interferon Cytokine Stimulation Latent Shift", "dusty_plum", {"mode": "single_ko"}, ["interferon", "immune-shift"]),
            ("perturb_unseen_gene", "Zero-Shot Unseen-Gene Perturbation Prediction", "muted_ochre", {"mode": "single_ko"}, ["zero-shot-perturb", "gears"]),
            ("perturb_ot_transport", "Optimal-Transport Cell-State Trajectory Shift", "slate_blue", {"mode": "single_ko"}, ["optimal-transport", "cell-ot"]),
            ("perturb_cpa_disentang", "Compositional Perturbation Latent Arithmetic", "sage_teal", {"mode": "combinatorial"}, ["compositional-ai", "latent-arithmetic"]),
            ("perturb_cancer_resist", "Drug-Resistance Escape Subclone Shift", "terracotta", {"mode": "bifurcation"}, ["drug-resistance", "tumor-evolution"]),
            ("perturb_senescence", "Cellular Senescence Induction Latent Vector", "lab_graphite", {"mode": "single_ko"}, ["senescence", "aging"]),
            ("perturb_crispri_enh", "Non-Coding Enhancer Perturbation Shift", "dusty_plum", {"mode": "single_ko"}, ["enhancer-perturb", "crispri"]),
            ("perturb_rna_velocity", "Perturbation-Coupled RNA Velocity Vector", "muted_ochre", {"mode": "bifurcation"}, ["rna-velocity", "dynamics"]),
            ("perturb_flow_match", "Flow-Matching Single-Cell Perturbation Field", "slate_blue", {"mode": "single_ko"}, ["flow-matching", "single-cell"]),
            ("perturb_cross_donor", "Cross-Donor Patient Perturbation Transfer", "sage_teal", {"mode": "combinatorial"}, ["cross-donor", "personalized-ai"]),
            ("perturb_morpho_paint", "Cell-Painting Morphological Latent Shift", "terracotta", {"mode": "single_ko"}, ["cell-painting", "morphology"]),
            ("perturb_metabolic_sh", "Metabolic Stress Transcriptome Vector Shift", "dusty_plum", {"mode": "bifurcation"}, ["metabolism", "stress-response"]),
            ("perturb_glial_reactiv", "Astrocyte Reactivity Perturbation Trajectory", "muted_ochre", {"mode": "single_ko"}, ["neuroinflammation", "astrocyte"]),
            ("perturb_beta_cell_reg", "Pancreatic Beta-Cell Dedifferentiation Shift", "lab_graphite", {"mode": "bifurcation"}, ["beta-cell", "diabetes-ai"]),
            ("perturb_in_silico_ko", "In-Silico Foundation-Model Knockout Screen", "slate_blue", {"mode": "combinatorial"}, ["in-silico-ko", "virtual-screen"]),
            ("perturb_spatial_niche", "Spatial Microenvironment Perturbation Shift", "sage_teal", {"mode": "single_ko"}, ["spatial-perturb", "niche-shift"]),
        ],
    )

    # 31. Learned Gene Regulatory Network Attention Graph (25)
    add_group(
        "gene_regulatory_attn_graph", "cells-immune", "Single-Cell Foundation Models & Perturbation AI",
        ["EDAM:topic_0602", "EDAM:topic_3474"],
        [
            ("grn_attn_tf_regulon", "Learned TF-Target Gene Regulatory Attention", "slate_blue", {"n_tf": 2, "n_tgt": 6}, ["grn", "regulon", "tf-targets"]),
            ("grn_attn_master_hub", "Master Transcription-Factor Single-Hub GRN", "sage_teal", {"n_tf": 1, "n_tgt": 7}, ["master-regulator", "grn"]),
            ("grn_attn_tri_tf_net", "Tri-TF Cooperative Regulatory Attention Graph", "terracotta", {"n_tf": 3, "n_tgt": 6}, ["cooperative-tf", "grn"]),
            ("grn_attn_ffl_motif", "Coherent Feed-Forward Loop Regulatory Graph", "dusty_plum", {"n_tf": 2, "n_tgt": 5}, ["feed-forward-loop", "network-motif"]),
            ("grn_attn_toggle_rep", "Mutual-Repression Lineage Switch GRN Graph", "muted_ochre", {"n_tf": 2, "n_tgt": 6}, ["toggle-switch", "lineage-decision"]),
            ("grn_attn_scenic_plus", "Enhancer-Driven eRegulon Multi-Omic GRN", "lab_graphite", {"n_tf": 3, "n_tgt": 7}, ["eregulon", "multi-omic-grn"]),
            ("grn_attn_immune_ifn", "Interferon-Response Regulatory Network Graph", "slate_blue", {"n_tf": 2, "n_tgt": 7}, ["immune-grn", "interferon"]),
            ("grn_attn_pluripotency", "Core Pluripotency Auto-Regulatory GRN", "sage_teal", {"n_tf": 3, "n_tgt": 5}, ["pluripotency-grn", "stem-cells"]),
            ("grn_attn_emt_cascade", "EMT Epithelial-Mesenchymal Regulatory Graph", "terracotta", {"n_tf": 2, "n_tgt": 6}, ["emt-grn", "metastasis"]),
            ("grn_attn_cell_cycle", "E2F-RB Cell-Cycle Checkpoint GRN Graph", "dusty_plum", {"n_tf": 2, "n_tgt": 5}, ["cell-cycle-grn", "checkpoint"]),
            ("grn_attn_causal_pert", "Perturbation-Inferred Causal GRN Graph", "muted_ochre", {"n_tf": 3, "n_tgt": 6}, ["causal-grn", "perturb-seq"]),
            ("grn_attn_hematopoiesis", "Hematopoietic Lineage Decision GRN Graph", "slate_blue", {"n_tf": 2, "n_tgt": 7}, ["hematopoiesis", "grn"]),
            ("grn_attn_neural_spec", "Neural Fate-Specification Regulatory Graph", "sage_teal", {"n_tf": 3, "n_tgt": 6}, ["neurodevelopment", "grn"]),
            ("grn_attn_metabolic_tf", "Nutrient-Sensing Metabolic TF Network Graph", "terracotta", {"n_tf": 1, "n_tgt": 6}, ["metabolic-grn", "homeostasis"]),
            ("grn_attn_circadian", "Circadian Transcriptional Feedback Loop GRN", "lab_graphite", {"n_tf": 2, "n_tgt": 5}, ["circadian-clock", "feedback-loop"]),
            ("grn_attn_stress_upr", "Unfolded-Protein Stress Response GRN Graph", "dusty_plum", {"n_tf": 3, "n_tgt": 6}, ["upr-pathway", "stress-grn"]),
            ("grn_attn_oncogenic_m", "MYC-Driven Oncogenic Transcriptional GRN", "muted_ochre", {"n_tf": 1, "n_tgt": 7}, ["oncogene-grn", "cancer"]),
            ("grn_attn_treg_foxp3", "Regulatory T-Cell FOXP3 Repressive GRN", "slate_blue", {"n_tf": 2, "n_tgt": 6}, ["treg", "immune-tolerance"]),
            ("grn_attn_cardiac_dev", "Cardiomyocyte Differentiation TF Network", "sage_teal", {"n_tf": 3, "n_tgt": 5}, ["cardiac-grn", "development"]),
            ("grn_attn_liver_hnf", "Hepatocyte Metabolic Identity GRN Graph", "terracotta", {"n_tf": 2, "n_tgt": 6}, ["hepatocyte", "liver-grn"]),
            ("grn_attn_microglia", "Microglial Homeostatic-to-DAM GRN Graph", "dusty_plum", {"n_tf": 2, "n_tgt": 7}, ["microglia", "neurodegeneration"]),
            ("grn_attn_synthetic_c", "Synthetic Genetic Logic-Gate Circuit GRN", "muted_ochre", {"n_tf": 3, "n_tgt": 5}, ["gene-circuit", "synthetic-biology"]),
            ("grn_attn_spatial_cc", "Ligand-Receptor to Downstream TF GRN", "lab_graphite", {"n_tf": 2, "n_tgt": 6}, ["cell-communication", "ligand-receptor-grn"]),
            ("grn_attn_epigen_prim", "Epigenetically Primed Chromatin-TF GRN", "slate_blue", {"n_tf": 3, "n_tgt": 7}, ["chromatin-priming", "grn"]),
            ("grn_attn_plant_horm", "Phytohormone Signaling Transcriptional GRN", "sage_teal", {"n_tf": 2, "n_tgt": 5}, ["plant-grn", "signaling"]),
        ],
    )

    # 32. Multimodal Omics Alignment (25)
    add_group(
        "multimodal_omic_alignment", "cells-immune", "Single-Cell Foundation Models & Perturbation AI",
        ["EDAM:topic_3474", "EDAM:topic_3308"],
        [
            ("mm_align_tri_omic", "Tri-Modal RNA + ATAC + Protein Latent Fusion", "slate_blue", {"n_mod": 3}, ["multi-omics", "latent-alignment"]),
            ("mm_align_rna_atac", "Paired scRNA + scATAC Dual-Modality Alignment", "sage_teal", {"n_mod": 2}, ["rna-atac", "multiome"]),
            ("mm_align_citeseq_adt", "CITE-seq RNA + Surface-Protein Alignment", "terracotta", {"n_mod": 2}, ["cite-seq", "totalvi"]),
            ("mm_align_spatial_he", "Histopathology + Spatial Transcriptomics AI", "dusty_plum", {"n_mod": 3}, ["spatial-multiomics", "pathology-ai"]),
            ("mm_align_seq_struct", "Protein Sequence + 3D Structure + Function FM", "muted_ochre", {"n_mod": 3}, ["multimodal-protein", "alignment"]),
            ("mm_align_mol_transcr", "Molecular Structure + Transcriptome Contrastive", "lab_graphite", {"n_mod": 2}, ["drug-transcriptome", "contrastive"]),
            ("mm_align_methyl_rna", "Single-Cell DNA Methylation + RNA Alignment", "slate_blue", {"n_mod": 2}, ["methyl-rna", "epigenomics"]),
            ("mm_align_tcr_rna_surf", "TCR Repertoire + RNA + Epitope Alignment", "sage_teal", {"n_mod": 3}, ["tcr-multiome", "immunology"]),
            ("mm_align_img_omics", "Cell-Painting + Perturb-seq Cross-Modal AI", "terracotta", {"n_mod": 2}, ["cell-painting", "cross-modal"]),
            ("mm_align_proteo_metab", "Proteomics + Metabolomics + Transcriptomics", "dusty_plum", {"n_mod": 3}, ["systems-biology", "multi-omics"]),
            ("mm_align_unpaired_ot", "Unpaired Cross-Modality Optimal Transport", "muted_ochre", {"n_mod": 2}, ["unpaired-alignment", "optimal-transport"]),
            ("mm_align_bridge_int", "Bridge-Dataset Multi-Omic Anchor Integration", "slate_blue", {"n_mod": 3}, ["bridge-integration", "anchors"]),
            ("mm_align_clinical_ehr", "Genomics + Pathology + Clinical EHR Fusion", "sage_teal", {"n_mod": 3}, ["clinical-multimodal", "precision-medicine"]),
            ("mm_align_dna_3d_hic", "DNA Sequence + ATAC + 3D Hi-C Multi-Modal", "terracotta", {"n_mod": 3}, ["3d-genomics", "multimodal-dna"]),
            ("mm_align_cryo_ms_af", "Cryo-EM + XL-MS + Sequence Integrative AI", "lab_graphite", {"n_mod": 3}, ["integrative-structural", "multimodal"]),
            ("mm_align_ligand_pock", "Ligand Graph + Pocket Surface Contrastive", "dusty_plum", {"n_mod": 2}, ["pocket-ligand", "contrastive"]),
            ("mm_align_text_protein", "Biomedical Literature + Protein Sequence FM", "muted_ochre", {"n_mod": 2}, ["text-protein", "multimodal-ai"]),
            ("mm_align_text_mol", "Chemical Language + Molecular Graph Fusion", "slate_blue", {"n_mod": 2}, ["text-molecule", "cheminformatics"]),
            ("mm_align_spatial_prot", "Spatial Proteomics + Spatial RNA Alignment", "sage_teal", {"n_mod": 2}, ["spatial-proteomics", "alignment"]),
            ("mm_align_microb_host", "Microbiome Metagenome + Host Transcriptome", "terracotta", {"n_mod": 2}, ["host-microbiome", "multi-omics"]),
            ("mm_align_long_short", "Isoform Long-Read + Single-Cell Integration", "dusty_plum", {"n_mod": 2}, ["isoform-sc", "integration"]),
            ("mm_align_patch_seq", "Patch-seq Electrophysiology + RNA + Morph", "muted_ochre", {"n_mod": 3}, ["patch-seq", "neuroscience"]),
            ("mm_align_radiogenom", "Radiology MRI + Bulk Genomics Fusion AI", "lab_graphite", {"n_mod": 2}, ["radiogenomics", "multimodal"]),
            ("mm_align_sc_spatial", "Single-Cell Reference to Spatial Deconvolution", "slate_blue", {"n_mod": 2}, ["deconvolution", "spatial-omics"]),
            ("mm_align_universal_b", "Universal Multi-Scale Biological Embedding", "sage_teal", {"n_mod": 3}, ["universal-embedding", "foundation-model"]),
        ],
    )

    # 33. Molecular Graph Neural Network Message Passing (25)
    add_group(
        "gnn_message_passing", "proteins-molecules", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_3474", "EDAM:topic_2258"],
        [
            ("gnn_mp_aromatic_6", "Molecular GNN 6-Ring Neighbor Message Passing", "slate_blue", {"ring_n": 6, "rot": 0.0}, ["gnn", "message-passing", "mpnn"]),
            ("gnn_mp_heterocycle_5", "5-Membered Heterocycle GNN Node Aggregation", "sage_teal", {"ring_n": 5, "rot": 10.0}, ["heterocycle", "molecular-gnn"]),
            ("gnn_mp_admet_tox", "ADMET Pharmacokinetics Molecular GNN Update", "terracotta", {"ring_n": 6, "rot": 18.0}, ["admet", "property-prediction"]),
            ("gnn_mp_solubility", "Aqueous Solubility LogS Molecular MPNN", "dusty_plum", {"ring_n": 6, "rot": 26.0}, ["solubility", "cheminformatics"]),
            ("gnn_mp_bbb_perm", "Blood-Brain Barrier Permeability Drug GNN", "muted_ochre", {"ring_n": 5, "rot": 20.0}, ["bbb-permeability", "gnn"]),
            ("gnn_mp_herg_safety", "Cardiotoxicity Safety-Profile Molecular GNN", "lab_graphite", {"ring_n": 6, "rot": 32.0}, ["drug-safety", "gnn"]),
            ("gnn_mp_antibiotic", "Deep-Learning Antibiotic Discovery GNN", "slate_blue", {"ring_n": 5, "rot": 35.0}, ["antibiotic-discovery", "chemprop"]),
            ("gnn_mp_quantum_dft", "Quantum-Property HOMO-LUMO Molecular GNN", "sage_teal", {"ring_n": 6, "rot": 40.0}, ["quantum-ml", "dft-surrogate"]),
            ("gnn_mp_retrosynth", "Retrosynthesis Reaction-Center GNN Predictor", "terracotta", {"ring_n": 6, "rot": 48.0}, ["retrosynthesis", "reaction-gnn"]),
            ("gnn_mp_pka_predict", "Micro-pKa Ionization-State Molecular GNN", "dusty_plum", {"ring_n": 5, "rot": 42.0}, ["pka-prediction", "gnn"]),
            ("gnn_mp_gat_bond", "Edge-Conditioned Graph Attention Molecular Net", "muted_ochre", {"ring_n": 6, "rot": 55.0}, ["gat", "edge-attention"]),
            ("gnn_mp_gin_isomorph", "Graph Isomorphism Network Substructure Readout", "slate_blue", {"ring_n": 5, "rot": 50.0}, ["gin", "substructure"]),
            ("gnn_mp_cyp_metab", "Metabolic Site-of-Oxidation Atom-Level GNN", "sage_teal", {"ring_n": 6, "rot": 64.0}, ["site-of-metabolism", "cyp450"]),
            ("gnn_mp_bond_order", "Conjugated Bond-Order Graph Message Passing", "terracotta", {"ring_n": 6, "rot": 72.0}, ["bond-order", "molecular-graph"]),
            ("gnn_mp_khop_subgr", "2-Hop Subgraph Receptive-Field Molecular GNN", "lab_graphite", {"ring_n": 5, "rot": 60.0}, ["k-hop", "receptive-field"]),
            ("gnn_mp_chirality_3d", "Stereochemistry-Aware Chiral Molecular GNN", "dusty_plum", {"ring_n": 6, "rot": 80.0}, ["chirality", "stereochemistry"]),
            ("gnn_mp_drug_synergy", "Drug-Pair Synergy Bipartite Graph Network", "muted_ochre", {"ring_n": 5, "rot": 70.0}, ["drug-synergy", "gnn"]),
            ("gnn_mp_metabolite_id", "Mass-Spec Metabolite Structure-Graph GNN", "slate_blue", {"ring_n": 6, "rot": 88.0}, ["metabolomics-ai", "gnn"]),
            ("gnn_mp_polymer_rep", "Polymer Repeat-Unit Periodic Graph GNN", "sage_teal", {"ring_n": 6, "rot": 96.0}, ["polymer-ai", "gnn"]),
            ("gnn_mp_lipid_lnp", "Ionizable Lipid Nanoparticle Delivery GNN", "terracotta", {"ring_n": 5, "rot": 82.0}, ["lnp-design", "gnn"]),
            ("gnn_mp_catalyst_lig", "Organometallic Catalyst Ligand-Graph GNN", "dusty_plum", {"ring_n": 6, "rot": 104.0}, ["catalysis", "gnn"]),
            ("gnn_mp_peptoid_cyc", "Peptidomimetic Macrocycle Graph Neural Net", "muted_ochre", {"ring_n": 7, "rot": 15.0}, ["macrocycle-gnn", "peptidomimetic"]),
            ("gnn_mp_glycan_tree", "Branched Glycan Topology Graph Neural Net", "lab_graphite", {"ring_n": 6, "rot": 112.0}, ["glycan-gnn", "carbohydrates"]),
            ("gnn_mp_protein_surf", "Protein-Surface Mesh Patch Message Passing", "slate_blue", {"ring_n": 7, "rot": 28.0}, ["surface-gnn", "masif"]),
            ("gnn_mp_contrast_ssl", "Self-Supervised Masked-Atom Molecular GNN", "sage_teal", {"ring_n": 5, "rot": 92.0}, ["graph-ssl", "molecular-ssl"]),
        ],
    )

    # 34. Equivariant Neural Force Fields (25)
    add_group(
        "equivariant_force_field", "proteins-molecules", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_0176", "EDAM:topic_3474"],
        [
            ("eqff_higher_order_ia", "E(3)-Equivariant Neural Interatomic Potential", "slate_blue", {"n_atoms": 7}, ["neural-force-field", "equivariant"]),
            ("eqff_nequip_tensor", "Tensor-Product Spherical Harmonic Force Field", "sage_teal", {"n_atoms": 8}, ["spherical-harmonics", "e3nn"]),
            ("eqff_egnn_3d_coord", "E(n)-Equivariant 3D Atomic Force Predictor", "terracotta", {"n_atoms": 6}, ["egnn", "atomic-forces"]),
            ("eqff_ani_organic", "Organic Small-Molecule Neural Force Field", "dusty_plum", {"n_atoms": 7}, ["organic-ff", "dft-accuracy"]),
            ("eqff_protein_mlmm", "Hybrid ML/MM Enzyme Active-Site Force Field", "muted_ochre", {"n_atoms": 8}, ["ml-mm", "enzyme-catalysis"]),
            ("eqff_water_explicit", "Explicit Solvent Water-Cluster Neural Potential", "lab_graphite", {"n_atoms": 6}, ["water-potential", "solvation"]),
            ("eqff_reactive_ts", "Transition-State Reactive Neural Force Field", "slate_blue", {"n_atoms": 7}, ["transition-state", "reactive-md"]),
            ("eqff_long_range_es", "Long-Range Electrostatic Equivariant Potential", "sage_teal", {"n_atoms": 8}, ["electrostatics", "force-field"]),
            ("eqff_dispersion_vdw", "Dispersion-Corrected van der Waals Neural FF", "terracotta", {"n_atoms": 7}, ["vdw-dispersion", "force-field"]),
            ("eqff_ligand_strain", "Bound-Ligand Strain-Energy Neural Potential", "dusty_plum", {"n_atoms": 6}, ["ligand-strain", "docking"]),
            ("eqff_coarse_grain", "Coarse-Grained Protein Backbone Neural FF", "muted_ochre", {"n_atoms": 8}, ["coarse-grained", "protein-md"]),
            ("eqff_metal_complex", "Metalloprotein Coordination Equivariant FF", "slate_blue", {"n_atoms": 7}, ["metalloprotein", "force-field"]),
            ("eqff_covalent_rxn", "Covalent-Inhibitor Warhead Reaction Potential", "sage_teal", {"n_atoms": 6}, ["covalent-reaction", "qm-ml"]),
            ("eqff_crystal_polym", "Molecular Crystal Polymorph Lattice Energy FF", "terracotta", {"n_atoms": 8}, ["crystal-polymorph", "formulation"]),
            ("eqff_rna_ion_ff", "RNA-Magnesium Electrostatic Neural Potential", "lab_graphite", {"n_atoms": 7}, ["rna-ions", "force-field"]),
            ("eqff_energy_conserv", "Energy-Conserving Conservative Gradient FF", "dusty_plum", {"n_atoms": 6}, ["conservative-forces", "md"]),
            ("eqff_active_qm_al", "Active-Learning DFT-to-ML Force-Field Loop", "muted_ochre", {"n_atoms": 8}, ["dft-active-learning", "ff"]),
            ("eqff_polarizable", "Induced-Dipole Polarizable Neural Potential", "slate_blue", {"n_atoms": 7}, ["polarizable-ff", "dipoles"]),
            ("eqff_proton_trans", "Grotthuss Proton-Transfer Reactive Neural FF", "sage_teal", {"n_atoms": 6}, ["proton-transfer", "reactive"]),
            ("eqff_lipid_bilayer", "Phospholipid Membrane Equivariant Potential", "terracotta", {"n_atoms": 8}, ["membrane-ff", "biophysics"]),
            ("eqff_nanoparticle", "Biomimetic Nanoparticle Surface Force Field", "dusty_plum", {"n_atoms": 7}, ["nanoparticle", "interatomic"]),
            ("eqff_torsion_scan", "Dihedral Torsion-Profile Quantum Neural FF", "muted_ochre", {"n_atoms": 6}, ["torsion-scan", "conformers"]),
            ("eqff_fep_alchem", "Alchemical Free-Energy Neural Potential", "lab_graphite", {"n_atoms": 8}, ["alchemical-fep", "binding"]),
            ("eqff_foundation_u", "Universal Multi-Element Foundation Potential", "slate_blue", {"n_atoms": 7}, ["universal-potential", "mlip"]),
            ("eqff_cryo_minimize", "Neural Force-Field Structure Energy Minimization", "sage_teal", {"n_atoms": 6}, ["energy-minimization", "refinement"]),
        ],
    )

    # 35. Variant Effect Prediction (VEP) Pathogenicity Matrices (25)
    add_group(
        "vep_pathogenicity_matrix", "dna-rna-crispr", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_0199", "EDAM:topic_3474"],
        [
            ("vep_dms_missense_mat", "Deep Mutational Scanning VEP Pathogenicity Map", "slate_blue", {"rows": 6, "cols": 10, "hot": [2, 3, 7]}, ["vep", "dms", "pathogenicity"]),
            ("vep_alphamissense_m", "Structural-Context Missense Pathogenicity Grid", "terracotta", {"rows": 6, "cols": 11, "hot": [1, 5, 8]}, ["missense-vep", "clinical-genetics"]),
            ("vep_plm_zeroshot_llr", "Zero-Shot PLM Log-Likelihood Variant Matrix", "sage_teal", {"rows": 7, "cols": 10, "hot": [3, 4, 8]}, ["zero-shot-vep", "protein-lm"]),
            ("vep_brca1_ring_dms", "BRCA1 RING-Domain Saturation Mutagenesis Map", "dusty_plum", {"rows": 6, "cols": 10, "hot": [1, 2, 6, 7]}, ["brca1", "saturation-mutagenesis"]),
            ("vep_tp53_dbd_hot", "Tumor-Suppressor DNA-Binding Hotspot Matrix", "muted_ochre", {"rows": 7, "cols": 11, "hot": [2, 5, 6, 9]}, ["tp53", "cancer-hotspots"]),
            ("vep_ion_channel_ch", "Cardiac Ion-Channel Clinical VUS Matrix", "lab_graphite", {"rows": 6, "cols": 10, "hot": [0, 4, 7]}, ["vus-reclassification", "channelopathy"]),
            ("vep_kinase_active", "Kinase Catalytic-Loop Gain/Loss Variant Map", "slate_blue", {"rows": 6, "cols": 11, "hot": [3, 4, 5]}, ["kinase-variants", "vep"]),
            ("vep_stability_ddg", "Thermodynamic Folding Stability ddG Matrix", "sage_teal", {"rows": 7, "cols": 10, "hot": [1, 6, 8]}, ["folding-ddg", "mega-scale"]),
            ("vep_binding_inter", "Interface Binding-Affinity Disruption Matrix", "terracotta", {"rows": 6, "cols": 10, "hot": [2, 7, 8]}, ["interface-vep", "ppi-disruption"]),
            ("vep_enzyme_catalys", "Active-Site Catalytic-Efficiency DMS Matrix", "dusty_plum", {"rows": 7, "cols": 11, "hot": [4, 5, 6]}, ["enzyme-dms", "catalysis"]),
            ("vep_indel_frameshf", "In-Frame Indel Pathogenicity Matrix Profile", "muted_ochre", {"rows": 6, "cols": 10, "hot": [2, 5, 9]}, ["indel-vep", "clinical"]),
            ("vep_allosteric_sit", "Distal Allosteric Sensitivity DMS Matrix", "slate_blue", {"rows": 6, "cols": 11, "hot": [1, 3, 9]}, ["allosteric-dms", "vep"]),
            ("vep_gpcr_signaling", "GPCR Biased-Signaling Mutational Matrix", "sage_teal", {"rows": 7, "cols": 10, "hot": [2, 4, 7]}, ["gpcr-dms", "pharmacology"]),
            ("vep_antibody_aff", "Antibody CDR Affinity-Maturation DMS Matrix", "terracotta", {"rows": 6, "cols": 10, "hot": [3, 6, 7]}, ["antibody-dms", "affinity"]),
            ("vep_splicing_miss", "Splicing-Coupled Missense Pathogenicity Grid", "lab_graphite", {"rows": 6, "cols": 11, "hot": [0, 1, 9]}, ["splice-vep", "exonic"]),
            ("vep_rare_disease_c", "Rare Mendelian Disorder Clinical VEP Grid", "dusty_plum", {"rows": 7, "cols": 10, "hot": [2, 3, 6]}, ["rare-disease", "acmg"]),
            ("vep_pharmacogenom", "Pharmacogenomic CYP-Enzyme Variant Matrix", "muted_ochre", {"rows": 6, "cols": 10, "hot": [1, 5, 7]}, ["pharmacogenomics", "vep"]),
            ("vep_transmembrane", "Transmembrane Charge-Insertion VEP Matrix", "slate_blue", {"rows": 6, "cols": 11, "hot": [3, 5, 8]}, ["membrane-vep", "hydropathy"]),
            ("vep_ptm_phospho", "Phosphorylation-Site Loss Variant Matrix", "sage_teal", {"rows": 7, "cols": 10, "hot": [4, 7, 8]}, ["ptm-disruption", "vep"]),
            ("vep_expression_ab", "Protein Abundance & Degradation VAMP-seq Map", "terracotta", {"rows": 6, "cols": 10, "hot": [1, 3, 5]}, ["vamp-seq", "abundance"]),
            ("vep_amr_resistance", "Antimicrobial Target Resistance Variant Map", "dusty_plum", {"rows": 6, "cols": 11, "hot": [2, 6, 9]}, ["drug-resistance", "dms"]),
            ("vep_eve_variational", "Evolutionary Latent-Model Pathogenicity Map", "muted_ochre", {"rows": 7, "cols": 10, "hot": [0, 3, 6]}, ["eve-model", "unsupervised-vep"]),
            ("vep_multimer_dom", "Dominant-Negative Oligomer Interface VEP", "lab_graphite", {"rows": 6, "cols": 10, "hot": [4, 5, 8]}, ["dominant-negative", "oligomer"]),
            ("vep_promoter_sat", "Promoter Nucleotide Saturation Mutagenesis", "slate_blue", {"rows": 5, "cols": 11, "hot": [2, 4, 7]}, ["promoter-dms", "noncoding-vep"]),
            ("vep_crispr_base_ed", "Base-Editor Tiling Functional-Score Matrix", "sage_teal", {"rows": 6, "cols": 10, "hot": [1, 4, 8]}, ["base-editing", "tiling-screen"]),
        ],
    )

    # 36. Viral Immune Escape vs Fitness Landscapes (25)
    add_group(
        "viral_escape_landscape", "viruses-microbes", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_0781", "EDAM:topic_3474"],
        [
            ("escape_fitness_pareto", "Viral Immune Escape vs Fitness Pareto Front", "slate_blue", {"n_bg": 18, "bow": 1.0}, ["viral-escape", "evolutionary-escape", "pareto"]),
            ("escape_semantic_gr", "PLM Semantic-Change vs Grammaticality Plot", "terracotta", {"n_bg": 20, "bow": 1.15}, ["semantic-change", "grammaticality"]),
            ("escape_sarscov2_rbd", "Coronavirus RBD Antibody-Escape Landscape", "sage_teal", {"n_bg": 17, "bow": 0.85}, ["rbd-escape", "antigenic-drift"]),
            ("escape_influenza_ha", "Influenza Hemagglutinin Antigenic Drift Map", "dusty_plum", {"n_bg": 19, "bow": 1.25}, ["hemagglutinin", "antigenic-shift"]),
            ("escape_hiv_env_glyc", "HIV Envelope Glycan-Shield Escape Landscape", "muted_ochre", {"n_bg": 18, "bow": 0.95}, ["hiv-escape", "glycan-shield"]),
            ("escape_broad_neut", "Broadly Neutralizing Antibody Escape Frontier", "lab_graphite", {"n_bg": 16, "bow": 1.1}, ["bnab", "vaccine-design"]),
            ("escape_epistatic_j", "Multi-Mutation Epistatic Escape Jump Map", "slate_blue", {"n_bg": 20, "bow": 0.8}, ["epistatic-escape", "variants"]),
            ("escape_tcell_hla", "CD8 T-Cell HLA-Presentation Escape Plot", "sage_teal", {"n_bg": 17, "bow": 1.2}, ["t-cell-escape", "hla"]),
            ("escape_antiviral_pr", "Viral Protease Drug-Resistance Fitness Map", "terracotta", {"n_bg": 19, "bow": 0.9}, ["antiviral-resistance", "protease"]),
            ("escape_polyclonal", "Polyclonal Serum Escape vs Infectivity Plot", "dusty_plum", {"n_bg": 18, "bow": 1.3}, ["polyclonal-serum", "neutralization"]),
            ("escape_ace2_binding", "Receptor-Affinity vs Antibody-Escape Tradeoff", "muted_ochre", {"n_bg": 16, "bow": 1.05}, ["receptor-affinity", "tradeoff"]),
            ("escape_prepandemic", "Early-Surveillance Pre-Pandemic Escape Risk", "slate_blue", {"n_bg": 21, "bow": 0.88}, ["surveillance", "variant-forecast"]),
            ("escape_rsv_fusion", "RSV Fusion-Protein Antigenic Escape Space", "sage_teal", {"n_bg": 17, "bow": 1.18}, ["rsv-f", "antigenic-site"]),
            ("escape_dengue_sero", "Flavivirus Serotype Cross-Escape Landscape", "terracotta", {"n_bg": 19, "bow": 0.92}, ["flavivirus", "serotype-escape"]),
            ("escape_ebola_gp", "Filovirus Glycoprotein Antibody-Escape Plot", "lab_graphite", {"n_bg": 18, "bow": 1.08}, ["filovirus", "glycoprotein"]),
            ("escape_lassa_gpc", "Arenavirus Surface Complex Escape Frontier", "dusty_plum", {"n_bg": 16, "bow": 1.22}, ["arenavirus", "escape"]),
            ("escape_phage_recep", "Bacteriophage Host-Range Escape Landscape", "muted_ochre", {"n_bg": 20, "bow": 0.86}, ["phage-evolution", "host-range"]),
            ("escape_cancer_neo", "Tumor Neoantigen Immune-Editing Escape Map", "slate_blue", {"n_bg": 18, "bow": 1.12}, ["immune-editing", "neoantigen"]),
            ("escape_cocktail_ab", "Antibody-Cocktail Escape-Resistance Barrier", "sage_teal", {"n_bg": 17, "bow": 1.35}, ["antibody-cocktail", "resistance"]),
            ("escape_structural_a", "Surface-Accessibility Weighted Escape Space", "terracotta", {"n_bg": 19, "bow": 0.96}, ["surface-accessibility", "escape"]),
            ("escape_deep_dms_ab", "Deep Mutational Scanning Antibody Escape Plot", "dusty_plum", {"n_bg": 21, "bow": 1.02}, ["dms-escape", "virology"]),
            ("escape_vaccine_imm", "Escape-Proof Universal Immunogen Pareto Map", "muted_ochre", {"n_bg": 16, "bow": 1.28}, ["universal-vaccine", "immunogen"]),
            ("escape_zoonotic_sp", "Zoonotic Spillover Host-Adaptation Frontier", "lab_graphite", {"n_bg": 18, "bow": 0.84}, ["zoonotic-spillover", "adaptation"]),
            ("escape_polymerase_r", "Viral RdRp Inhibitor Escape vs Fitness Plot", "slate_blue", {"n_bg": 17, "bow": 1.14}, ["rdrp", "antiviral"]),
            ("escape_glycan_mask", "Epitope-Masking Glycosylation Escape Frontier", "sage_teal", {"n_bg": 20, "bow": 0.98}, ["glycan-masking", "immune-evasion"]),
        ],
    )

    # 37. Generative Ligand Scaffold Hopping (25)
    # 25 unique (seed_n, hop, idx%5) tuples via cycling 8 (seed_n, hop) combos (gcd(8,5)=1 -> 40 unique!)
    add_group(
        "ligand_scaffold_hopping", "proteins-molecules", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_2258", "EDAM:topic_3474"],
        [
            ("scaf_hop_6_to_bicyc", "Generative Ligand Scaffold Hop (6-Ring -> Bicyclic)", "slate_blue", {"seed_n": 6, "hop": "bicyclic"}, ["scaffold-hopping", "drug-design"]),
            ("scaf_hop_5_to_spiro", "Bioisostere Scaffold Hop (5-Ring -> Spiro Core)", "sage_teal", {"seed_n": 5, "hop": "spiro"}, ["bioisostere", "spiro-ring"]),
            ("scaf_hop_6_to_macro", "Ring-Expansion Macrocyclization Scaffold Hop", "terracotta", {"seed_n": 6, "hop": "macrocycle"}, ["macrocyclization", "scaffold-hop"]),
            ("scaf_hop_5_to_bridg", "3D Bridged-Bicyclo Bioisostere Scaffold Hop", "dusty_plum", {"seed_n": 5, "hop": "bridged"}, ["3d-bioisostere", "escape-flatland"]),
            ("scaf_hop_6_to_spiro", "Phenyl-to-Spirocycle Bioisosteric Replacement", "muted_ochre", {"seed_n": 6, "hop": "spiro"}, ["spirocycle", "medchem"]),
            ("scaf_hop_5_to_bicyc", "Azole-to-Fused-Heterocycle Scaffold Hopping", "lab_graphite", {"seed_n": 5, "hop": "bicyclic"}, ["heterocycle", "scaffold-hop"]),
            ("scaf_hop_6_to_bridg", "Aromatic-to-Bridged Cage Bioisostere Hop", "slate_blue", {"seed_n": 6, "hop": "bridged"}, ["bicyclopentane", "bioisostere"]),
            ("scaf_hop_5_to_macro", "Fragment-to-Macrocycle Generative Ring Hop", "sage_teal", {"seed_n": 5, "hop": "macrocycle"}, ["macrocycle", "generative-chem"]),
            ("scaf_hop_kinase_hing", "Kinase Hinge-Binder Core Scaffold Hopping", "terracotta", {"seed_n": 6, "hop": "bicyclic"}, ["kinase-hinge", "scaffold-hop"]),
            ("scaf_hop_patent_ip", "Novel-IP Core-Swapping Generative Diffusion", "dusty_plum", {"seed_n": 5, "hop": "spiro"}, ["novel-scaffold", "lead-optimization"]),
            ("scaf_hop_linker_des", "Fragment-Linking Generative Core Bridge", "muted_ochre", {"seed_n": 6, "hop": "macrocycle"}, ["fragment-linking", "sbdd"]),
            ("scaf_hop_bbb_opt", "CNS-Penetrant Core Optimization Scaffold Hop", "slate_blue", {"seed_n": 5, "hop": "bridged"}, ["cns-drug", "scaffold-hop"]),
            ("scaf_hop_solub_sp3", "Fsp3-Enriched Solubility Scaffold Hopping", "sage_teal", {"seed_n": 6, "hop": "spiro"}, ["fsp3", "solubility"]),
            ("scaf_hop_metab_stab", "Metabolic-Softspot Core Replacement Hop", "terracotta", {"seed_n": 5, "hop": "bicyclic"}, ["metabolic-stability", "medchem"]),
            ("scaf_hop_protac_lnk", "Degrader Rigid-Core Linker Scaffold Hop", "lab_graphite", {"seed_n": 6, "hop": "bridged"}, ["protac-linker", "scaffold-hop"]),
            ("scaf_hop_covalent_c", "Covalent-Inhibitor Core Scaffold Hopping", "dusty_plum", {"seed_n": 5, "hop": "macrocycle"}, ["covalent-drug", "scaffold-hop"]),
            ("scaf_hop_gpcr_ortho", "GPCR Orthosteric Pharmacophore Scaffold Hop", "muted_ochre", {"seed_n": 6, "hop": "bicyclic"}, ["gpcr-ligand", "pharmacophore"]),
            ("scaf_hop_allosteric", "Allosteric Modulator Core Bioisostere Hop", "slate_blue", {"seed_n": 5, "hop": "spiro"}, ["allosteric-drug", "scaffold-hop"]),
            ("scaf_hop_nat_prod", "Natural-Product Simplification Scaffold Hop", "sage_teal", {"seed_n": 6, "hop": "macrocycle"}, ["natural-product", "simplification"]),
            ("scaf_hop_shape_3d", "3D Shape-Matched Generative Scaffold Hop", "terracotta", {"seed_n": 5, "hop": "bridged"}, ["3d-shape", "generative-sbdd"]),
            ("scaf_hop_electrost", "Electrostatic-Matched Bioisostere Core Hop", "dusty_plum", {"seed_n": 6, "hop": "spiro"}, ["electrostatic-match", "bioisostere"]),
            ("scaf_hop_diffhop", "Pocket-Conditioned SE(3) Scaffold Inpainting", "muted_ochre", {"seed_n": 5, "hop": "bicyclic"}, ["scaffold-inpainting", "diffusion"]),
            ("scaf_hop_multi_obj", "Multi-Objective Pareto Lead Scaffold Hop", "lab_graphite", {"seed_n": 6, "hop": "bridged"}, ["mpo", "lead-optimization"]),
            ("scaf_hop_selectiv", "Isoform-Selectivity Core Morphing Scaffold Hop", "slate_blue", {"seed_n": 5, "hop": "macrocycle"}, ["selectivity", "core-morphing"]),
            ("scaf_hop_peptidomim", "Peptide-to-Small-Molecule Peptidomimetic Hop", "sage_teal", {"seed_n": 6, "hop": "bicyclic"}, ["peptidomimetic", "scaffold-hop"]),
        ],
    )

    # 38. Structure-Based Binding Pocket & 3D Pharmacophore Generation (25)
    add_group(
        "pocket_pharmacophore_3d", "receptors-membranes", "Molecular GNNs, VEP & Generative Drug Design",
        ["EDAM:topic_2275", "EDAM:topic_2258"],
        [
            ("pocket_3d_deep_cleft", "Deep Binding-Cleft 3D Pharmacophore Design", "slate_blue", {"shape": "deep_cleft"}, ["binding-pocket", "pharmacophore", "sbdd"]),
            ("pocket_3d_shallow", "Shallow PPI-Groove 3D Pharmacophore Model", "sage_teal", {"shape": "shallow_groove"}, ["shallow-groove", "ppi-inhibitor"]),
            ("pocket_3d_sbdd_diff", "Pocket-Conditioned 3D Ligand Diffusion", "terracotta", {"shape": "deep_cleft"}, ["sbdd-diffusion", "3d-generation"]),
            ("pocket_3d_hbond_net", "Donor-Acceptor H-Bond Network Pocket Map", "dusty_plum", {"shape": "deep_cleft"}, ["h-bond-network", "pharmacophore"]),
            ("pocket_3d_allosteric", "Cryptic Allosteric Pocket Pharmacophore Fit", "muted_ochre", {"shape": "shallow_groove"}, ["cryptic-pocket", "allosteric"]),
            ("pocket_3d_kinase_atp", "Kinase ATP-Site Hinge Pharmacophore Pocket", "lab_graphite", {"shape": "deep_cleft"}, ["kinase-pocket", "atp-site"]),
            ("pocket_3d_protease", "Protease S1-S2 Subpocket Ligand Generation", "slate_blue", {"shape": "shallow_groove"}, ["protease-pocket", "subpockets"]),
            ("pocket_3d_gpcr_cav", "GPCR Transmembrane Orthosteric Cavity Fit", "sage_teal", {"shape": "deep_cleft"}, ["gpcr-cavity", "ligand-fit"]),
            ("pocket_3d_fragment", "Fragment-Growing 3D Pocket Pharmacophore", "terracotta", {"shape": "deep_cleft"}, ["fragment-growing", "sbdd"]),
            ("pocket_3d_water_disp", "High-Energy Water Displacement Pocket Site", "dusty_plum", {"shape": "shallow_groove"}, ["water-displacement", "binding-pocket"]),
            ("pocket_3d_metal_chel", "Metalloenzyme Zinc-Binding Pocket Feature", "muted_ochre", {"shape": "deep_cleft"}, ["zinc-binding", "chelator"]),
            ("pocket_3d_covalent", "Covalent-Cysteine Targeting Pocket Model", "slate_blue", {"shape": "deep_cleft"}, ["covalent-pocket", "warhead"]),
            ("pocket_3d_pi_stack", "Aromatic Pi-Stacking Hydrophobic Subpocket", "sage_teal", {"shape": "shallow_groove"}, ["pi-stacking", "hydrophobic-core"]),
            ("pocket_3d_salt_bridg", "Charged Salt-Bridge Anchor Pocket Feature", "terracotta", {"shape": "deep_cleft"}, ["salt-bridge", "electrostatics"]),
            ("pocket_3d_rna_cavity", "RNA Tertiary-Fold Ligand-Binding Pocket", "lab_graphite", {"shape": "shallow_groove"}, ["rna-pocket", "rna-targeting"]),
            ("pocket_3d_halogen_b", "Sigma-Hole Halogen-Bond Pocket Interaction", "dusty_plum", {"shape": "deep_cleft"}, ["halogen-bond", "medchem"]),
            ("pocket_3d_selectiv", "Gatekeeper-Residue Selectivity Subpocket", "muted_ochre", {"shape": "deep_cleft"}, ["gatekeeper", "selectivity-pocket"]),
            ("pocket_3d_glue_if", "Molecular-Glue Composite Interface Pocket", "slate_blue", {"shape": "shallow_groove"}, ["molecular-glue", "interface-pocket"]),
            ("pocket_3d_nuclear_r", "Nuclear-Receptor Buried Hydrophobic Cavity", "sage_teal", {"shape": "deep_cleft"}, ["nuclear-receptor", "buried-pocket"]),
            ("pocket_3d_epigen_br", "Bromodomain Acetyl-Lysine Pocket Model", "terracotta", {"shape": "deep_cleft"}, ["bromodomain", "epigenetic-drug"]),
            ("pocket_3d_ion_pore", "Ion-Channel Central-Cavity Blocker Pocket", "dusty_plum", {"shape": "shallow_groove"}, ["ion-channel-cavity", "blocker"]),
            ("pocket_3d_bivalent", "Bitopic Dual-Pocket Ligand Pharmacophore", "muted_ochre", {"shape": "shallow_groove"}, ["bitopic-ligand", "dual-pocket"]),
            ("pocket_3d_voxel_cnn", "3D Voxelized Binding-Site Feature Grid", "lab_graphite", {"shape": "deep_cleft"}, ["3d-voxel", "pocket-scoring"]),
            ("pocket_3d_surface_p", "Molecular-Surface Druggability Pocket Scan", "slate_blue", {"shape": "shallow_groove"}, ["druggability", "pocket-detection"]),
            ("pocket_3d_ens_flex", "Ensemble-Docking Flexible Pocket Fit", "sage_teal", {"shape": "deep_cleft"}, ["ensemble-docking", "flexibility"]),
        ],
    )

    # 39. Active-Learning DBTL Closed-Loop Cycles (25)
    # 25 unique (rot, iters) combinations from rot in 0..3 and iters in 2..8 (4*7 = 28 >= 25)
    add_group(
        "active_learning_dbtl_loop", "signaling-arrows", "Active Learning & Closed-Loop Bio-Design",
        ["EDAM:topic_3474", "EDAM:topic_3895"],
        [
            ("dbtl_cycle_protein", "Active-Learning DBTL Protein Engineering Cycle", "slate_blue", {"rot": 0, "iters": 2}, ["dbtl", "active-learning", "closed-loop"]),
            ("dbtl_cycle_enzyme", "Autonomous DBTL Directed-Evolution Enzyme Loop", "sage_teal", {"rot": 1, "iters": 2}, ["enzyme-engineering", "dbtl"]),
            ("dbtl_cycle_antibody", "Closed-Loop DBTL Antibody Affinity Maturation", "terracotta", {"rot": 2, "iters": 2}, ["antibody-optimization", "dbtl"]),
            ("dbtl_cycle_dmta_drug", "DMTA Small-Molecule Generative Discovery Loop", "dusty_plum", {"rot": 3, "iters": 2}, ["dmta", "drug-discovery"]),
            ("dbtl_cycle_pathway", "Metabolic-Pathway Strain Engineering DBTL", "muted_ochre", {"rot": 0, "iters": 3}, ["metabolic-engineering", "dbtl"]),
            ("dbtl_cycle_promoter", "Synthetic Promoter Design-Build-Test-Learn", "lab_graphite", {"rot": 1, "iters": 3}, ["promoter-engineering", "dbtl"]),
            ("dbtl_cycle_crispr", "CRISPR Perturbation Active-Design DBTL Loop", "slate_blue", {"rot": 2, "iters": 3}, ["crispr-screen", "active-learning"]),
            ("dbtl_cycle_binder", "De Novo Binder Iterative Screening DBTL Loop", "sage_teal", {"rot": 3, "iters": 3}, ["binder-screen", "closed-loop"]),
            ("dbtl_cycle_lnp_form", "Lipid-Nanoparticle Formulation DBTL Cycle", "terracotta", {"rot": 0, "iters": 4}, ["lnp-optimization", "dbtl"]),
            ("dbtl_cycle_mrna_des", "mRNA Sequence-Stability Closed-Loop DBTL", "dusty_plum", {"rot": 1, "iters": 4}, ["mrna-optimization", "dbtl"]),
            ("dbtl_cycle_cell_free", "Cell-Free Biofoundry Rapid DBTL Iteration", "muted_ochre", {"rot": 2, "iters": 4}, ["biofoundry", "cell-free"]),
            ("dbtl_cycle_aav_cap", "AAV Capsid Tropism Engineering DBTL Cycle", "slate_blue", {"rot": 3, "iters": 4}, ["aav-capsid", "gene-therapy"]),
            ("dbtl_cycle_bio_robot", "Self-Driving Robotic Wet-Lab DBTL Loop", "sage_teal", {"rot": 0, "iters": 5}, ["self-driving-lab", "automation"]),
            ("dbtl_cycle_assay_hi", "High-Throughput Microplate Assay DBTL Loop", "terracotta", {"rot": 1, "iters": 5}, ["hts", "dbtl"]),
            ("dbtl_cycle_pareto_m", "Multi-Objective Pareto-Front DBTL Cycle", "lab_graphite", {"rot": 2, "iters": 5}, ["pareto-optimization", "dbtl"]),
            ("dbtl_cycle_peptide", "Cyclic-Peptide Permeability DBTL Cycle", "dusty_plum", {"rot": 3, "iters": 5}, ["peptide-optimization", "dbtl"]),
            ("dbtl_cycle_biosens", "Allosteric Biosensor Tuning DBTL Cycle", "muted_ochre", {"rot": 0, "iters": 6}, ["biosensor", "dbtl"]),
            ("dbtl_cycle_plastic", "PETase Plastic-Degrading Enzyme DBTL Loop", "slate_blue", {"rot": 1, "iters": 6}, ["biocatalysis", "sustainability"]),
            ("dbtl_cycle_thermo", "Thermostability & Activity Co-Optimization DBTL", "sage_teal", {"rot": 2, "iters": 6}, ["thermostability", "dbtl"]),
            ("dbtl_cycle_tcr_eng", "T-Cell Receptor Specificity DBTL Cycle", "terracotta", {"rot": 3, "iters": 6}, ["tcr-engineering", "dbtl"]),
            ("dbtl_cycle_vaccine", "Immunogen Stability & Yield DBTL Loop", "dusty_plum", {"rot": 0, "iters": 7}, ["vaccine-engineering", "dbtl"]),
            ("dbtl_cycle_organoid", "Organoid Media-Formulation Active DBTL Loop", "muted_ochre", {"rot": 1, "iters": 7}, ["organoid-culture", "dbtl"]),
            ("dbtl_cycle_media_op", "Bioprocess Fermentation Media DBTL Cycle", "lab_graphite", {"rot": 2, "iters": 7}, ["bioprocess", "dbtl"]),
            ("dbtl_cycle_ribozyme", "Catalytic RNA Ribozyme Evolution DBTL Loop", "slate_blue", {"rot": 3, "iters": 7}, ["rna-engineering", "dbtl"]),
            ("dbtl_cycle_batch_al", "Batch-Diverse Acquisition DBTL Lab Cycle", "sage_teal", {"rot": 0, "iters": 8}, ["batch-active-learning", "dbtl"]),
        ],
    )

    # 40. Bayesian Optimization & GP Acquisition for Protein/DNA Engineering (25)
    add_group(
        "bayesian_opt_protein_fitness", "labware-assays", "Active Learning & Closed-Loop Bio-Design",
        ["EDAM:topic_3474", "STATO:0000440"],
        [
            ("bo_gp_protein_ucb", "Gaussian-Process UCB Protein Fitness BO", "slate_blue", {"obs": [0.14, 0.36, 0.62, 0.88], "next_u": 0.74}, ["bayesian-optimization", "gp-surrogate"]),
            ("bo_gp_expected_imp", "Expected-Improvement (EI) Variant Acquisition", "sage_teal", {"obs": [0.12, 0.42, 0.78], "next_u": 0.60}, ["expected-improvement", "protein-bo"]),
            ("bo_gp_thompson_samp", "Thompson-Sampling Batch Sequence Acquisition", "terracotta", {"obs": [0.18, 0.34, 0.56, 0.84], "next_u": 0.70}, ["thompson-sampling", "batch-bo"]),
            ("bo_gp_plm_kernel", "PLM-Embedding Kernel GP Fitness Surrogate", "dusty_plum", {"obs": [0.10, 0.30, 0.52, 0.86], "next_u": 0.68}, ["plm-kernel", "gp"]),
            ("bo_gp_multi_fidel", "Multi-Fidelity In-Silico + Wet-Lab BO", "muted_ochre", {"obs": [0.15, 0.45, 0.72, 0.90], "next_u": 0.30}, ["multi-fidelity", "bayesian-opt"]),
            ("bo_gp_antibody_kd", "Antibody Affinity (Kd) Bayesian Optimization", "lab_graphite", {"obs": [0.20, 0.48, 0.82], "next_u": 0.65}, ["affinity-bo", "antibody"]),
            ("bo_gp_enzyme_kcat", "Enzyme Turnover-Rate Surrogate Acquisition", "slate_blue", {"obs": [0.14, 0.38, 0.66, 0.85], "next_u": 0.52}, ["enzyme-bo", "surrogate"]),
            ("bo_gp_enhancer_act", "Synthetic Enhancer Activity GP Optimization", "sage_teal", {"obs": [0.16, 0.50, 0.76], "next_u": 0.33}, ["enhancer-bo", "dna-design"]),
            ("bo_gp_constrained", "Stability-Constrained Safe Bayesian Opt", "terracotta", {"obs": [0.12, 0.35, 0.60, 0.82], "next_u": 0.47}, ["constrained-bo", "safe-opt"]),
            ("bo_gp_pareto_ehvi", "Multi-Objective EHVI Pareto Acquisition", "dusty_plum", {"obs": [0.22, 0.44, 0.70, 0.89], "next_u": 0.57}, ["ehvi", "multi-objective-bo"]),
            ("bo_gp_latent_vae", "Latent-Space VAE Molecular Bayesian Opt", "muted_ochre", {"obs": [0.11, 0.39, 0.68, 0.87], "next_u": 0.25}, ["latent-bo", "molecular-opt"]),
            ("bo_gp_combinatorial", "Combinatorial Mutational Library BO Search", "slate_blue", {"obs": [0.19, 0.41, 0.64, 0.83], "next_u": 0.73}, ["combinatorial-bo", "library-design"]),
            ("bo_gp_epistemic_unc", "Epistemic Uncertainty Active-Exploration Curve", "sage_teal", {"obs": [0.13, 0.28, 0.74, 0.89], "next_u": 0.51}, ["epistemic-uncertainty", "exploration"]),
            ("bo_gp_deep_ensemble", "Deep-Ensemble Uncertainty Surrogate BO", "terracotta", {"obs": [0.15, 0.46, 0.71], "next_u": 0.31}, ["deep-ensemble", "surrogate"]),
            ("bo_gp_aav_package", "AAV Capsid Packaging-Fitness Bayesian Opt", "lab_graphite", {"obs": [0.17, 0.37, 0.61, 0.84], "next_u": 0.49}, ["aav-bo", "capsid-fitness"]),
            ("bo_gp_crispr_eff", "CRISPR Guide-Efficiency GP Acquisition", "dusty_plum", {"obs": [0.12, 0.43, 0.67, 0.86], "next_u": 0.27}, ["crispr-bo", "guide-opt"]),
            ("bo_gp_mrna_expr", "mRNA Codon & UTR Expression Surrogate BO", "muted_ochre", {"obs": [0.21, 0.49, 0.79], "next_u": 0.64}, ["mrna-bo", "translation"]),
            ("bo_gp_ligand_ic50", "Small-Molecule Potency (pIC50) GP Acquisition", "slate_blue", {"obs": [0.14, 0.33, 0.58, 0.88], "next_u": 0.72}, ["potency-bo", "medchem"]),
            ("bo_gp_assay_noise", "Heteroscedastic Assay-Noise Robust GP BO", "sage_teal", {"obs": [0.18, 0.40, 0.69, 0.85], "next_u": 0.54}, ["noisy-bo", "robust-gp"]),
            ("bo_gp_trust_region", "Local Trust-Region (TuRBO) Sequence Opt", "terracotta", {"obs": [0.16, 0.32, 0.55, 0.81], "next_u": 0.68}, ["turbo", "trust-region"]),
            ("bo_gp_zeroshot_pri", "Zero-Shot PLM Prior-Mean Guided GP BO", "dusty_plum", {"obs": [0.13, 0.47, 0.75], "next_u": 0.61}, ["plm-prior", "few-shot-bo"]),
            ("bo_gp_solubility_t", "Protein Expression-Yield GP Optimization", "muted_ochre", {"obs": [0.15, 0.36, 0.63, 0.87], "next_u": 0.48}, ["yield-bo", "biologics"]),
            ("bo_gp_peptide_amp", "Antimicrobial Peptide Selectivity GP BO", "lab_graphite", {"obs": [0.20, 0.45, 0.73], "next_u": 0.59}, ["amp-bo", "peptide"]),
            ("bo_gp_reaction_yld", "Biocatalytic Reaction-Condition GP Opt", "slate_blue", {"obs": [0.11, 0.34, 0.65, 0.89], "next_u": 0.50}, ["reaction-opt", "catalysis"]),
            ("bo_gp_perturb_pick", "Optimal Perturbation-Experiment Selection BO", "sage_teal", {"obs": [0.17, 0.44, 0.70, 0.86], "next_u": 0.30}, ["optimal-experiment", "perturb-bo"]),
        ],
    )

    assert len(specs) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} specs, got {len(specs)}"
    return specs


# ---------------------------------------------------------------------------
# Strict Bounds, Primitive Count, Colorless Geometry & Corpus Collision Gates
# ---------------------------------------------------------------------------

_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
_COLOR_ATTR_RE = re.compile(r'\s+(?:fill|stroke|stroke-width|data-stroke-role|data-role)="[^"]*"')


def _check_point(x: float, y: float, iid: str, ctx: str) -> None:
    if not (14.0 <= x <= 114.0 and 14.0 <= y <= 114.0):
        raise AssertionError(f"{iid}: {ctx} point ({x:.2f}, {y:.2f}) out of [14, 114] bounds")


def _check_path_bounds(d: str, iid: str) -> None:
    tokens = _PATH_TOKEN_RE.findall(d)
    i = 0
    cmd = ""
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
                continue
        if cmd in ("M", "L", "T"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            _check_point(x, y, iid, f"path {cmd}")
            cx, cy = x, y
            if cmd == "M":
                sx, sy = cx, cy
                cmd = "L"
        elif cmd in ("m", "l", "t"):
            x, y = cx + float(tokens[i]), cy + float(tokens[i + 1])
            i += 2
            _check_point(x, y, iid, f"path {cmd}")
            cx, cy = x, y
            if cmd == "m":
                sx, sy = cx, cy
                cmd = "l"
        elif cmd == "H":
            x = float(tokens[i])
            i += 1
            _check_point(x, cy, iid, "path H")
            cx = x
        elif cmd == "h":
            x = cx + float(tokens[i])
            i += 1
            _check_point(x, cy, iid, "path h")
            cx = x
        elif cmd == "V":
            y = float(tokens[i])
            i += 1
            _check_point(cx, y, iid, "path V")
            cy = y
        elif cmd == "v":
            y = cy + float(tokens[i])
            i += 1
            _check_point(cx, y, iid, "path v")
            cy = y
        elif cmd in ("Q", "S"):
            x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            i += 4
            _check_point(x1, y1, iid, f"path {cmd} ctrl")
            _check_point(x2, y2, iid, f"path {cmd} end")
            cx, cy = x2, y2
        elif cmd in ("q", "s"):
            x1, y1 = cx + float(tokens[i]), cy + float(tokens[i + 1])
            x2, y2 = cx + float(tokens[i + 2]), cy + float(tokens[i + 3])
            i += 4
            _check_point(x1, y1, iid, f"path {cmd} ctrl")
            _check_point(x2, y2, iid, f"path {cmd} end")
            cx, cy = x2, y2
        elif cmd == "C":
            for k in (0, 2, 4):
                _check_point(float(tokens[i + k]), float(tokens[i + k + 1]), iid, "path C")
            cx, cy = float(tokens[i + 4]), float(tokens[i + 5])
            i += 6
        elif cmd == "c":
            for k in (0, 2, 4):
                _check_point(cx + float(tokens[i + k]), cy + float(tokens[i + k + 1]), iid, "path c")
            cx, cy = cx + float(tokens[i + 4]), cy + float(tokens[i + 5])
            i += 6
        elif cmd in ("A", "a"):
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            ex, ey = float(tokens[i + 5]), float(tokens[i + 6])
            if cmd == "a":
                ex, ey = cx + ex, cy + ey
            i += 7
            _check_point(ex, ey, iid, f"path {cmd} end")
            # For horizontal semicircular circle subpaths, verify vertical extent too
            if abs(ey - cy) < 1e-4 and abs(abs(ex - cx) - 2.0 * rx) < 1e-2:
                _check_point(0.5 * (cx + ex), cy - ry, iid, f"path {cmd} top")
                _check_point(0.5 * (cx + ex), cy + ry, iid, f"path {cmd} bot")
            cx, cy = ex, ey
        else:
            raise AssertionError(f"{iid}: unhandled path command '{cmd}' in d='{d[:60]}'")


def _verify_bounds_and_primitives(svg_text: str, iid: str) -> int:
    root = ET.fromstring(svg_text)
    prim_count = 0
    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag in PRIMITIVE_TAGS:
            prim_count += 1
        if tag == "circle":
            cx, cy, r = float(elem.attrib["cx"]), float(elem.attrib["cy"]), float(elem.attrib["r"])
            _check_point(cx - r, cy - r, iid, "circle min")
            _check_point(cx + r, cy + r, iid, "circle max")
        elif tag == "ellipse":
            cx, cy = float(elem.attrib["cx"]), float(elem.attrib["cy"])
            rx, ry = float(elem.attrib["rx"]), float(elem.attrib["ry"])
            _check_point(cx - rx, cy - ry, iid, "ellipse min")
            _check_point(cx + rx, cy + ry, iid, "ellipse max")
        elif tag == "rect":
            x, y = float(elem.attrib["x"]), float(elem.attrib["y"])
            w, h = float(elem.attrib["width"]), float(elem.attrib["height"])
            _check_point(x, y, iid, "rect min")
            _check_point(x + w, y + h, iid, "rect max")
        elif tag == "line":
            _check_point(float(elem.attrib["x1"]), float(elem.attrib["y1"]), iid, "line p1")
            _check_point(float(elem.attrib["x2"]), float(elem.attrib["y2"]), iid, "line p2")
        elif tag in ("polygon", "polyline"):
            for pair in elem.attrib["points"].strip().split():
                xs, ys = pair.split(",")
                _check_point(float(xs), float(ys), iid, tag)
        elif tag == "path":
            _check_path_bounds(elem.attrib["d"], iid)

    if not (8 <= prim_count <= 50):
        raise AssertionError(f"{iid}: primitive count {prim_count} not in [8, 50]")
    return prim_count


def _load_existing_corpus_ids() -> set[str]:
    """Load all existing editorial icon IDs across bible, expansion_50k, and other v3 shards."""
    ids: set[str] = set()
    bible_path = EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
    if bible_path.exists():
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        for b in bible.get("batches", []):
            for ic in b.get("icons", []):
                ids.add(ic["id"])

    exp50 = EDITORIAL_DIR / "expansion_50k"
    if exp50.exists():
        for zf in sorted(exp50.glob("*.jsonl.zst")):
            raw = subprocess.run(["zstd", "-dc", str(zf)], check=True, capture_output=True).stdout.decode("utf-8")
            for ln in raw.splitlines():
                if ln.strip():
                    ids.add(json.loads(ln)["id"])

    if EXPANSION_V3_DIR.exists():
        for zf in sorted(EXPANSION_V3_DIR.glob("*.jsonl.zst")):
            if zf.resolve() == SHARD_OUT_PATH.resolve():
                continue
            raw = subprocess.run(["zstd", "-dc", str(zf)], check=True, capture_output=True).stdout.decode("utf-8")
            for ln in raw.splitlines():
                if ln.strip():
                    ids.add(json.loads(ln)["id"])
    return ids


def _colorless_hex_svg(svg_no_comment: str) -> str:
    return _HEX_COLOR_RE.sub("#C", svg_no_comment)


def _colorless_pure_geom_svg(svg_no_comment: str) -> str:
    return _COLOR_ATTR_RE.sub("", svg_no_comment)


def write_and_verify_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run all strict quality gates, compress via `zstd -11`, and verify round-trip `zstd -dc`."""
    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} records, got {len(records)}"
    assert len(ARCHETYPES) >= 36, f"Expected >= 36 archetypes, got {len(ARCHETYPES)}"

    existing_ids = _load_existing_corpus_ids()
    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless_hex: Dict[str, str] = {}
    seen_colorless_pure: Dict[str, str] = {}

    id_errors: List[str] = []
    collision_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_counts: List[int] = []
    cat_counts: Counter = Counter()
    pal_counts: Counter = Counter()
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(EXPECTED_PREFIX) or not VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"duplicate internal id '{iid}'")
        seen_ids.add(iid)
        if iid in existing_ids:
            collision_errors.append(f"corpus collision '{iid}'")

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[rec["palette"]] += 1

        tm = check_trademark(iid, f"{rec['title']} {' '.join(rec['tags'])}", "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")
        m_brand = re.search(
            r"(?:^|[^a-z0-9])(10x|visium|xenium|chromium|cosmx|geomx|nanostring|merscope|vizgen|"
            r"illumina|pacbio|nanopore|alphafold|rosettafold|trrosetta|esmfold|esm1v|esm_if1|esm|"
            r"biorender|openeye|schrodinger|nvidia|openai|anthropic|deepmind|progen|enformer|"
            r"geneformer|scgpt|hyena|mamba|nichenet|rfdiffusion|proteinmpnn|colabfold|boltz)(?:$|[^a-z0-9])",
            f"{iid} {rec['title']} {' '.join(rec['tags'])}",
            re.IGNORECASE,
        )
        if m_brand:
            tm_errors.append(f"{iid} ({rec['title']}): V3 brand/model leak '{m_brand.group(1)}'")

        svg_text = rec["svg"]
        errs = lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")
            continue

        pc = _verify_bounds_and_primitives(svg_text, iid)
        prim_counts.append(pc)

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        h_chex = hashlib.sha256(_colorless_hex_svg(geom_only).encode("utf-8")).hexdigest()
        h_cpure = hashlib.sha256(_colorless_pure_geom_svg(geom_only).encode("utf-8")).hexdigest()

        if h_full in seen_full:
            lint_errors.append(f"dup full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            lint_errors.append(f"dup comment-stripped SVG: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_chex in seen_colorless_hex:
            lint_errors.append(f"dup colorless-hex SVG: {iid} == {seen_colorless_hex[h_chex]}")
        else:
            seen_colorless_hex[h_chex] = iid
        if h_cpure in seen_colorless_pure:
            lint_errors.append(f"dup pure-geometry SVG: {iid} == {seen_colorless_pure[h_cpure]}")
        else:
            seen_colorless_pure[h_cpure] = iid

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

    if id_errors or collision_errors or cat_errors or tm_errors or lint_errors:
        parts = []
        if id_errors:
            parts.append(f"ID errors ({len(id_errors)}): {id_errors[:5]}")
        if collision_errors:
            parts.append(f"Corpus collisions ({len(collision_errors)}): {collision_errors[:5]}")
        if cat_errors:
            parts.append(f"Category errors ({len(cat_errors)}): {cat_errors[:5]}")
        if tm_errors:
            parts.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:5]}")
        if lint_errors:
            parts.append(f"Lint/uniqueness errors ({len(lint_errors)}): {lint_errors[:12]}")
        raise AssertionError("\n".join(parts))

    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    raw_sha = hashlib.sha256(raw_jsonl).hexdigest()

    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(SHARD_OUT_PATH)],
        input=raw_jsonl,
        check=True,
    )

    # Round-trip verification via `zstd -dc`
    rt_bytes = subprocess.run(
        ["zstd", "-dc", str(SHARD_OUT_PATH)],
        check=True,
        capture_output=True,
    ).stdout
    assert hashlib.sha256(rt_bytes).hexdigest() == raw_sha, "Round-trip zstd SHA-256 mismatch!"
    rt_lines = [ln for ln in rt_bytes.decode("utf-8").splitlines() if ln.strip()]
    assert len(rt_lines) == EXPECTED_COUNT, f"Round-trip line count {len(rt_lines)} != {EXPECTED_COUNT}"
    # Spot-parse first and last JSON records
    first_rec = json.loads(rt_lines[0])
    last_rec = json.loads(rt_lines[-1])
    assert first_rec["id"].startswith(EXPECTED_PREFIX) and last_rec["id"].startswith(EXPECTED_PREFIX)

    return {
        "shard": str(SHARD_OUT_PATH),
        "domain": DOMAIN_TITLE,
        "prefix": EXPECTED_PREFIX,
        "archetypes": len(ARCHETYPES),
        "icons": len(records),
        "existing_corpus_checked": len(existing_ids),
        "id_collisions": 0,
        "lint_errors": 0,
        "trademark_leaks": 0,
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hex_hashes": len(seen_colorless_hex),
        "unique_pure_geometry_hashes": len(seen_colorless_pure),
        "primitives_min": min(prim_counts),
        "primitives_median": sorted(prim_counts)[len(prim_counts) // 2],
        "primitives_max": max(prim_counts),
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(SHARD_OUT_PATH.stat().st_size / 1024.0, 1),
        "roundtrip_zstd_dc_ok": True,
        "categories": dict(sorted(cat_counts.items())),
        "palettes": dict(sorted(pal_counts.items())),
    }


def main() -> int:
    specs = _build_specs()
    records: List[Dict[str, Any]] = []
    for idx, sp in enumerate(specs):
        arch_fn = ARCHETYPES[sp["arch"]]
        els = arch_fn(idx, sp["palette"], sp["params"])
        svg_text = svg_doc(f"{sp['id']} — {sp['title']}", els)
        records.append(
            {
                "id": sp["id"],
                "title": sp["title"],
                "category": sp["category"],
                "collection": sp["collection"],
                "palette": sp["palette"],
                "tags": sp["tags"],
                "ontology": sp["ontology"],
                "svg": svg_text,
            }
        )

    summary = write_and_verify_v3_shard(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
